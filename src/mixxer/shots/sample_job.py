"""Machine Shots sampler: builds Machine Shot Lab shots round a box and records what the camera does.

Runs in a background Blender started by Mixxer (shots/sampler.py), never in your open file:

    Blender -b --factory-startup --enable-autoexec --python sample_job.py -- job.json

job.json  {"shots": [{"code": "O1", "size": [L, W, H], "out": "/abs/path/O1_<key>.json"}, ...],
           "steps": 8, "status": "/abs/path/status.json"}

Each shot is built exactly as the Machine Shots add-on builds it (the bundled kit, msk_kit/): in an empty scene, round
a box the size of the subject (scaled to the machine the shot was made on), facing +X, its floor centre at the origin.
The camera is then sampled `steps` times a frame from frame 1 to one frame past the end: position, rotation, lens /
orthographic scale, shift and focus. Cuts (a set-up jumping to the next one inside one camera) are found and timed
to 1/1000 of a frame; a shot whose frame n + 1 is its frame 1 again is a seamless loop. Nothing else is kept: Mixxer
re-times the samples to the song's bars and keys its own camera with them.
"""
import json
import math
import os
import sys
import time
import traceback

import bpy
from mathutils import Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

FORMAT = 2


def _argv():
    a = sys.argv
    return a[a.index('--') + 1:] if '--' in a else []


def _write(path, data):
    tmp = path + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(data, f, separators=(',', ':'))
    os.replace(tmp, path)


def _active_camera(sc, f):
    """The camera a frame renders with: the latest camera marker at or before it, else the scene's camera."""
    best = None
    for m in sc.timeline_markers:
        if m.camera is not None and m.frame <= f and (best is None or m.frame >= best.frame):
            best = m
    return best.camera if best is not None else sc.camera


def state(sc, t):
    """The camera at shot time t (frames, float): [x, y, z, qw, qx, qy, qz, lens, ortho_scale, shift_x, shift_y,
    focus distance (0 = no depth of field), f-stop], plus the camera object and its kind."""
    f = int(math.floor(t))
    sub = t - f
    sc.frame_set(f, subframe=sub)
    cam = _active_camera(sc, f)
    dg = bpy.context.evaluated_depsgraph_get()
    ev = cam.evaluated_get(dg)
    mw = ev.matrix_world.copy()
    loc, rot, _scl = mw.decompose()
    cd = ev.data
    fd = 0.0
    if cd.dof.use_dof:
        if cd.dof.focus_object is not None:
            fo = cd.dof.focus_object.evaluated_get(dg)
            fwd = -Vector(mw.col[2][:3]).normalized()
            fd = max(0.01, (fo.matrix_world.translation - loc).dot(fwd))
        else:
            fd = max(0.01, float(cd.dof.focus_distance))
    row = [loc.x, loc.y, loc.z, rot.w, rot.x, rot.y, rot.z, float(cd.lens), float(cd.ortho_scale),
           float(cd.shift_x), float(cd.shift_y), fd, float(cd.dof.aperture_fstop)]
    return row, cam, cd.type


def _qang(a, b):
    qa = Quaternion(a[3:7])
    qb = Quaternion(b[3:7])
    d = abs(qa.dot(qb)) / max(qa.magnitude * qb.magnitude, 1e-9)
    return math.degrees(2.0 * math.acos(min(1.0, d)))


def jump(a, b, R):
    """How far the camera moves between two samples, in units where a cut scores about 1 or more: position in box
    radii, view angle in 15 deg steps, lens / scale changes as log ratios."""
    dp = math.dist(a[0:3], b[0:3]) / max(R, 1e-6)
    da = _qang(a, b)
    dl = abs(math.log(max(b[7], 1e-3) / max(a[7], 1e-3)))
    do = abs(math.log(max(b[8], 1e-3) / max(a[8], 1e-3)))
    return 4.0 * dp + da / 15.0 + 4.0 * (dl + do)


def find_cuts(sc, rows, ts, R, cams):
    """Times (frames) where the camera jumps from one set-up to the next: a step that moves far more than both
    its neighbours, refined by bisection. A camera switch (a marker) is a cut too."""
    m = [jump(rows[k], rows[k + 1], R) for k in range(len(rows) - 1)]
    out = []
    for k in range(len(m)):
        nb = max(m[k - 1] if k > 0 else 0.0, m[k + 1] if k + 1 < len(m) else 0.0, 0.02)
        if (m[k] > 0.5 and m[k] > 4.0 * nb) or cams[k] != cams[k + 1]:
            a, b = ts[k], ts[k + 1]
            for _ in range(12):
                mid = 0.5 * (a + b)
                rm, cm, _ = state(sc, mid)
                old_side = cm == cams[k] if cams[k] != cams[k + 1] else \
                    jump(rows[k], rm, R) < jump(rm, rows[k + 1], R)
                if old_side:
                    a = mid
                else:
                    b = mid
            out.append(round(b, 4))
    return out


def blend(a, b, u):
    """Row a .. b at u (0..1): position, lens and the rest straight, rotation along the shortest arc."""
    qa, qb = Quaternion(a[3:7]), Quaternion(b[3:7])
    if qa.dot(qb) < 0.0:
        qb.negate()
    q = qa.slerp(qb, u)
    out = [x + (y - x) * u for x, y in zip(a, b)]
    out[3:7] = [q.w, q.x, q.y, q.z]
    return out


def is_loop(rows, steps, n, R):
    """A seamless loop: frame n + 1 is frame 1 again (a Cycles loop), or the step from frame n into frame 1 is the
    same size as the step into frame n and goes the same way (a loop keyed frame by frame, whip speed included)."""
    r1, rn, rp = rows[0], rows[(n - 1) * steps], rows[(n - 2) * steps]
    rn1 = rows[n * steps]
    if (math.dist(r1[0:3], rn1[0:3]) < 0.01 * R and _qang(r1, rn1) < 0.6 and
            abs(math.log(max(rn1[7], 1e-3) / max(r1[7], 1e-3))) < 0.01 and
            abs(math.log(max(rn1[8], 1e-3) / max(r1[8], 1e-3))) < 0.01):
        return True
    v, w = jump(rp, rn, R), jump(rn, r1, R)
    if w > 1.6 * v + 0.02:
        return False
    d1 = Vector(rn[0:3]) - Vector(rp[0:3])
    d2 = Vector(r1[0:3]) - Vector(rn[0:3])
    return d1.length < 1e-4 * R or d2.length < 1e-4 * R or d1.dot(d2) > 0.0


def build(code, size):
    """Build one catalog shot round a box of `size` in a fresh empty scene; returns (scene, kit spec, machine)."""
    import msk_kit.shotlab as SL
    import msk_kit.catalog as CAT
    spec = CAT.SHOTS[code]
    n = int(spec.get('frames', 90))
    SL.reset()
    sc = bpy.context.scene
    sc.render.fps, sc.render.fps_base = 24, 1.0
    SL.F_START, SL.F_END = 1, n
    SL.POI_FROM = None
    M = SL.Box(tuple(size), label='Subject', poi_from=spec['machine'])
    for p in spec.get('props', ()):
        SL.add_prop(M, *p)
    spec['fn'](M)
    SL.F_START, SL.F_END = 1, 90
    if sc.camera is None:
        cams = [o for o in sc.objects if o.type == 'CAMERA']
        if not cams:
            raise RuntimeError('the shot made no camera')
        sc.camera = cams[0]
    return sc, spec, M, n


def sample(code, size, steps=8):
    t0 = time.time()
    sc, spec, M, n = build(code, size)
    tb = time.time() - t0
    ts = [1.0 + k / float(steps) for k in range(n * steps + 1)]          # frame 1 .. n + 1
    rows, cams, kinds = [], [], set()
    for t in ts:
        r, cam, kind = state(sc, t)
        rows.append(r)
        cams.append(cam)
        kinds.add(kind)
    R = M.radius
    cuts = find_cuts(sc, rows, ts, R, cams)
    loop = is_loop(rows, steps, n, R)
    if loop:
        cuts = [c for c in cuts if c < n + 0.05]
        if jump(rows[-1], rows[0], R) > 0.02:
            # a loop keyed frame by frame (no Cycles): past its last frame the camera holds; frame n + 1 is frame 1,
            # so the step from frame n wraps round into frame 1 at the same speed
            i_n = (n - 1) * steps
            for j in range(1, steps + 1):
                rows[i_n + j] = blend(rows[i_n], rows[0], j / float(steps))
    cd = sc.camera.data
    r = sc.render
    out = dict(format=FORMAT, code=code, n=n, steps=steps, size=list(size), radius=R, loop=bool(loop), cuts=cuts,
               ortho='ORTHO' in kinds, dof=any(row[11] > 0 for row in rows),
               sensor=float(cd.sensor_width), fit=cd.sensor_fit, clip=[float(cd.clip_start), float(cd.clip_end)],
               mb=dict(on=bool(r.use_motion_blur), shutter=float(r.motion_blur_shutter),
                       pos=r.motion_blur_position, steps=int(getattr(sc.eevee, 'motion_blur_steps', 1)),
                       max=int(getattr(sc.eevee, 'motion_blur_max', 32))),
               machine=spec['machine'], build_s=round(tb, 2), sample_s=round(time.time() - t0 - tb, 2),
               rows=[[round(v, 5) for v in row] for row in rows])
    return out


def main():
    args = _argv()
    job = json.load(open(args[0]))
    steps = int(job.get('steps', 8))
    status = job.get('status')
    todo = job.get('shots', [])
    st = dict(total=len(todo), done=0, current='', errors={}, finished=False, pid=os.getpid())
    if status:
        _write(status, st)
    for i, s in enumerate(todo):
        st['current'] = s['code']
        if status:
            _write(status, st)
        try:
            res = sample(s['code'], s['size'], steps)
            res['key'] = s.get('key', '')
            _write(s['out'], res)
            print('SHOT %s n=%d loop=%s cuts=%d build %.2f s sample %.2f s' % (
                s['code'], res['n'], res['loop'], len(res['cuts']), res['build_s'], res['sample_s']), flush=True)
        except Exception as e:
            traceback.print_exc()
            st['errors'][s['code']] = '%s: %s' % (type(e).__name__, e)
            print('SHOT %s FAILED %s' % (s['code'], e), flush=True)
        st['done'] = i + 1
        if status:
            _write(status, st)
    st['finished'] = True
    st['current'] = ''
    if status:
        _write(status, st)
    print('SAMPLER_DONE %d shots, %d errors' % (len(todo), len(st['errors'])), flush=True)


if __name__ == '__main__':
    main()
