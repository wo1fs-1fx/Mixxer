"""Background test of BPM Cameras on a real song (Wraith, 174 BPM): the library's BPM Cameras section (35 by group,
the search, stars kept in a test favourites file as 'BPM:<code>'), a BPM camera from + with its code, keyed on
CAM_MX_Shot every half frame from the song's beats for its bars (its frames as the other cameras', the camera exactly
the plan's: position to 1 mm, view and roll to 0.1 degrees, lens the plan's), clean cuts (the old set-up held to a
quarter frame before the cut frame, the new one from there: with motion blur Center no frame shows two), Energy and
Mirror, a camera covering part of it (the BPM camera keyed where it shows, on its own frames), a Machine Shot's keys
untouched by it, Shift-click (another of its group), a Machine Shot and back, an Empty Camera and back, Drum Cam over
it, Fit Shots to the Look (heights only: its timing and lens stay), a new tempo and bar 1 a beat later (it follows
the beats), the fisheye ones (refused in EEVEE; in Cycles their own panoramic camera, Equisolid 14.6 mm 180 degrees,
rendered), The Camera's Hits for the lights, Auto Shots with BPM Cameras and with both, saving and opening the file.

Blender -b --factory-startup --python bl_bpmcams.py -- <src> <analysis_dir> <out_dir>
"""
import json
import math
import os
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
os.makedirs(OUT, exist_ok=True)
FAV = os.path.join(OUT, 'favourite_shots.json')
if os.path.exists(FAV):
    os.remove(FAV)
os.environ['MX_FAV_FILE'] = FAV                 # (never the user's own favourites)
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix, Quaternion, Vector  # noqa: E402

AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', '_camstrip'))
SHOTCACHE = os.path.join(OUT, 'shotcache')
res = {'errors': [], 'checks': {}}


def log(*a):
    print('MXBPM', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, bpmcams as BC, sectioncams as SCM, shotlib, transport
    from mixxer.lights import build as LBUILD
    from mixxer.shots import favourites, is_favourite, sampler
    from mixxer.viz import groups, layers, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    sc.mixxer.cache_dir = SHOTCACHE
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    layers.apply_look('RIBBONS')
    SCM.sync(sc)
    SCM.fit_subject(sc)
    st = sc.mixxer_shots
    sui = bpy.context.window_manager.mixxer_shot_ui
    sf, fps = transport.start_frame(sc), transport.fps(sc)
    lo, hi = SCM.song_bars(sc)
    base, heading, size = SCM.subject(sc)
    log('song', (info.get('beats') or {}).get('bpm'), 'bars', round(lo, 2), round(hi, 2), 'fps', fps, 'engine',
        BC.ENGINE_VERSION, 'subject', [round(v, 2) for v in size], sc.render.engine)

    def fcurves(idb):
        ad = getattr(idb, 'animation_data', None)
        if ad is None or ad.action is None:
            return []
        return list(bake._fcurves(idb))

    def key_times(obj, path='location', index=0):
        fc = next((f for f in fcurves(obj) if f.data_path == path and f.array_index == index), None)
        if fc is None:
            return np.zeros(0)
        co = np.empty(2 * len(fc.keyframe_points), np.float64)
        fc.keyframe_points.foreach_get('co', co)
        return co[0::2]

    def bpm_blocks():
        return [it for it in st.blocks if SCM.is_bpm(it)]

    def at(t):
        """The scene at song frame t (fractional: a subframe)."""
        f = int(math.floor(t + 1e-9))
        sc.frame_set(f, subframe=float(t - f))

    def expect(p, pf, mirror=False):
        """Where the plan puts the camera at plan frame pf, in the world: (position, view, up, lens)."""
        pos, look, roll, lens = p.state(pf)
        q, _u = BC.view_quat(look, roll)
        Q = Quaternion(q)
        v = Q @ Vector((0.0, 0.0, -1.0))
        u = Q @ Vector((0.0, 1.0, 0.0))
        P = Vector(pos)
        if mirror:                                  # (a reflection across the subject's front-up plane)
            P.y, v.y, u.y = -P.y, -v.y, -u.y
        R = Matrix.Rotation(heading, 3, 'Z')
        w = Vector(base) + R @ P
        fl = SCM._floor()
        if fl is not None:
            w.z = max(w.z, fl)
        return w, (R @ v).normalized(), (R @ u).normalized(), float(lens)

    def cam_now(cam):
        m = cam.matrix_world
        return (m.translation.copy(), (m.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized(),
                (m.to_3x3() @ Vector((0.0, 1.0, 0.0))).normalized(), float(cam.data.lens))

    def ang(a, b):
        return math.degrees(a.angle(b, 0.0)) if a.length > 1e-9 and b.length > 1e-9 else 180.0

    def compare(p, F0b, frames, cam, mirror=False, up=True):
        """The worst position (m), view and up (deg) and lens (mm) difference between the camera and its plan."""
        worst = [0.0, 0.0, 0.0, 0.0]
        for f in frames:
            at(f)
            w, v, u, ln = expect(p, f - F0b + 1.0, mirror)
            cw, cv, cu, cl = cam_now(cam)
            worst[0] = max(worst[0], (cw - w).length)
            worst[1] = max(worst[1], ang(cv, v))
            if up and not mirror:
                worst[2] = max(worst[2], ang(cu, u))
            worst[3] = max(worst[3], abs(cl - ln))
        return worst

    # ------------------------------------------------------------------ the library
    sui.section = 'BPMCAMS'
    sui.bpm_cat = 'ALL'
    items = [s['code'] for s in shotlib.bpm_items(sui)]
    check('the library\'s BPM Cameras: all 35 of the Music Catalogue', len(items) == 35 and items == BC.codes(),
          len(items))
    got = {}
    for k in ('BEST', 'BEAT', 'CALM', 'CRAZY', 'FISHEYE'):
        sui.bpm_cat = k
        got[k] = len(shotlib.bpm_items(sui))
    check('...by group: best 6, beat 6, calm 3, crazy 6, fisheye 14', got == {
        'BEST': 6, 'BEAT': 6, 'CALM': 3, 'CRAZY': 6, 'FISHEYE': 14}, got)
    sui.bpm_cat = 'ALL'
    sui.search = 'slingshot'
    found = [s['code'] for s in shotlib.bpm_items(sui)]
    sui.search = ''
    check('...the search: "slingshot" finds MB15 and MF11', found == ['MB15', 'MF11'], found)
    m_star = is_favourite('M240-3')
    r1 = bpy.ops.mixxer.bpm_fav(code='MB15')
    r2 = bpy.ops.mixxer.bpm_fav(code='BPM:M240-3')
    check('stars: MB15 and the BPM M240-3 starred, kept as "BPM:<code>" in the favourites file (the Machine Shot '
          'M240-3\'s own star as it was)', r1 == r2 == {'FINISHED'} and shotlib.bpm_favourites() == ['MB15', 'M240-3']
          and 'BPM:MB15' in json.load(open(FAV))['codes'] and is_favourite('M240-3') == m_star, favourites())
    sui.bpm_cat = 'FAV'
    fav_items = [s['code'] for s in shotlib.bpm_items(sui)]
    bpy.ops.mixxer.bpm_fav(code='M240-3')
    check('...Favourites shows them; a star again unstars', fav_items == ['MB15', 'M240-3'] and
          shotlib.bpm_favourites() == ['MB15'], fav_items, shotlib.bpm_favourites())
    sui.bpm_cat = 'ALL'
    sui.section = 'CAMERAS'

    # ------------------------------------------------------------------ a BPM camera
    st.fit_look = False
    B0, B1 = 8.0, 16.0
    r = bpy.ops.mixxer.cam_add(bar=B0, length=B1 - B0, code='BPM:MB15')
    bb = bpm_blocks()
    it = bb[0] if bb else None
    check('+ with a BPM camera\'s code: a camera on bars 9-16, MB15 at Energy 1, no Machine Shot, on a line of its own',
          r == {'FINISHED'} and len(bb) == 1 and (it.b0, it.b1) == (B0, B1) and it.bpmcam == 'MB15' and
          it.shot == '' and abs(it.energy - 1.0) < 1e-9 and not it.drum and not it.empty and it.line > 0,
          r, it and (it.b0, it.b1, it.bpmcam, it.shot))
    uid = it.uid
    G = SCM.grid(sc)
    p, F0, F1 = SCM.bpm_plan(sc, it)
    times, downs = SCM.block_beats(sc, it.b0, it.b1)
    fs, org, nn = BC.engine().section_frames(times[0], float(G.time_at_bar(B1)), fps, first_frame=sf, t_song=0.0)
    check('its plan: built from the song\'s beats for its bars, plan frame 1 on its first frame (as section_frames)',
          p is not None and p.code == 'MB15' and (fs, nn) == (F0, F1 - F0 + 1) and p.n == F1 - F0 + 1 and
          abs(times[0] - float(G.time_at_bar(B0))) < 1e-6 and downs[:3] == [0, 4, 8], (F0, F1, p and p.n), (fs, nn),
          downs[:4])
    cam = bpy.data.objects.get(SCM.CAM)
    ts = key_times(cam)
    inside = ts[(ts >= F0 - 0.25 - 1e-6) & (ts <= F1 + 0.5 + 1e-6)]
    check('CAM_MX_Shot keyed (location, rotation, lens) every half frame through it', cam is not None and
          len([f for f in fcurves(cam) if f.data_path in ('location', 'rotation_quaternion')]) == 7 and
          any(f.data_path == 'lens' for f in fcurves(cam.data)) and len(inside) >= 2 * (F1 - F0) + 2 and
          np.allclose(np.diff(inside[inside >= F0])[:2 * (F1 - F0)], 0.5), len(inside))
    mk = [(m.frame, m.camera.name) for m in sc.timeline_markers if m.camera]
    check('...a marker switches to it on its first frame', (F0, SCM.CAM) in mk, mk[:6])
    frames = list(range(F0, F1 + 1, 3)) + [F1]
    w = compare(p, F0, frames, cam)
    check('the camera is the plan\'s on every frame (worst: %.2f mm, view %.3f deg, roll %.3f deg, lens %.4f mm)' % (
        w[0] * 1000, w[1], w[2], w[3]), w[0] < 1e-3 and w[1] < 0.1 and w[2] < 0.1 and w[3] < 1e-3, w)
    hit_f = [h + F0 - 1 for h, _k in BC.hits(p)]
    bt = [float(t) for t in times]
    near = max(min(abs((f - sf) / fps - t) for t in bt) for f in hit_f) if hit_f else 9.0
    check('its hits on the song\'s beats (each within half a frame of one): %d hits' % len(hit_f), hit_f and
          near <= 0.5 / fps + 1e-6, round(near * fps, 3))

    # ------------------------------------------------------------------ clean cuts (a cut shot)
    r = bpy.ops.mixxer.bpm_set(uid=uid, code='M240-3')
    it = SCM.by_uid(sc, uid)[1]
    p, F0, F1 = SCM.bpm_plan(sc, it)
    cuts = [c + F0 - 1 for c in p.cuts if 1 < c <= p.n]
    check('Make it M240-3 (Half-Bar Cuts, BPM): a cut on every beat at 174 (or every second: %d cuts in 8 bars)' %
          len(cuts), r == {'FINISHED'} and it.bpmcam == 'M240-3' and it.shot == '' and 14 <= len(cuts) <= 32, r,
          len(cuts))
    bt = [float(t) for t in SCM.block_beats(sc, it.b0, it.b1)[0]]
    off = max(min(abs((C - sf) / fps - t) for t in bt) for C in cuts)
    check('...every cut on the frame nearest its beat (at most half a frame off)', off <= 0.5 / fps + 1e-6,
          round(off * fps, 3))
    bad = []
    n_real = 0
    for C in cuts:
        c = C - F0 + 1
        old, new = expect(p, c - 0.5), expect(p, c)
        if (old[0] - new[0]).length < 0.05 and ang(old[1], new[1]) < 2.0:
            continue
        n_real += 1
        got = {}
        for tag, t in (('C-0.75', C - 0.75), ('C-0.5', C - 0.5), ('C-0.26', C - 0.26), ('C-0.25', C - 0.25),
                       ('C-0.1', C - 0.1), ('C', C), ('C+0.25', C + 0.25)):
            at(t)
            got[tag] = cam_now(cam)
        ok = ((got['C-0.5'][0] - old[0]).length < 1e-3 and (got['C-0.26'][0] - got['C-0.5'][0]).length < 1e-6 and
              (got['C-0.25'][0] - new[0]).length < 1e-3 and (got['C-0.1'][0] - new[0]).length < 1e-3 and
              (got['C'][0] - new[0]).length < 1e-3 and
              (got['C-0.75'][0] - old[0]).length < (got['C-0.75'][0] - new[0]).length and
              (got['C+0.25'][0] - new[0]).length < (got['C+0.25'][0] - old[0]).length)
        if not ok:
            bad.append((C, {k: tuple(round(x, 3) for x in v[0]) for k, v in got.items()}))
    check('clean cuts: the old set-up held to a quarter frame before each cut frame, the new one from there (Center '
          'shutter: frame C-1 sees only the old, frame C only the new; %d set-up changes)' % n_real,
          not bad and n_real >= 10, bad[:2])
    check('...motion blur on, Center, half a frame (as the other cameras)', sc.render.use_motion_blur and
          abs(sc.render.motion_blur_shutter - 0.5) < 1e-6 and
          getattr(sc.render, 'motion_blur_position', 'CENTER') == 'CENTER', sc.render.motion_blur_shutter)
    w = compare(p, F0, list(range(F0, F1 + 1, 2)), cam)
    check('...and the camera the plan\'s on every frame (worst %.2f mm, %.3f deg)' % (w[0] * 1000, w[1]),
          w[0] < 1e-3 and w[1] < 0.1 and w[3] < 1e-3, w)

    # ------------------------------------------------------------------ Energy, Mirror
    n1 = len(p.hits)
    it.energy = 0.5
    p05, _a, _b = SCM.bpm_plan(sc, it)
    k05 = key_times(cam)
    check('Energy 0.5: calmer, its hits aimed twice as far apart and snapped to the beats (%d hits, %d at 0.5: at 174 '
          'bpm a cut a bar instead of a cut a beat), keyed again' % (n1, len(p05.hits)),
          0.15 <= len(p05.hits) / float(n1) <= 0.65 and len(k05) > 0, len(p05.hits))
    w = compare(p05, F0, list(range(F0, F1 + 1, 4)), cam)
    check('...the camera the new plan\'s', w[0] < 1e-3 and w[1] < 0.1, w)
    it.energy = 1.0
    it.mirror = True
    w = compare(p, F0, list(range(F0, F1 + 1, 4)), cam, mirror=True)
    check('Mirror: the same move the other way round (left and right swapped)', w[0] < 1e-3 and w[1] < 0.1, w)
    it.mirror = False

    # ------------------------------------------------------------------ another camera over part of it
    ue = SCM.add_empty(sc, 10.0, length=2.0)
    SCM.apply(sc)
    on = SCM.visible(sc, uid)
    fa = transport.frame_at(sc, float(G.time_at_bar(12.0)))
    fe = transport.frame_at(sc, float(G.time_at_bar(10.0)))
    ts = key_times(cam)
    gap = ts[(ts > fe + 0.6) & (ts < fa - 0.6)]
    w = compare(p, F0, list(range(fa, F1 + 1, 3)), cam)
    mk = sorted((m.frame, m.camera.name) for m in sc.timeline_markers if m.camera)
    ecam = SCM.by_uid(sc, ue)[1].cam
    check('an Empty Camera over bars 11-12: the BPM camera shows before and after it, keyed only there, on its own '
          'frames (not started again after it)', on == [(8.0, 10.0), (12.0, 16.0)] and len(gap) == 0 and
          w[0] < 1e-3 and w[1] < 0.1 and (fe, ecam.name) in mk and (fa, SCM.CAM) in mk, on, len(gap), w, mk[:6])
    SCM.remove_block(sc, ue)
    SCM.apply(sc)

    # ------------------------------------------------------------------ a Machine Shot next to it
    uo = SCM.add_block(sc, 20.0, 24.0, dict(shot='O1', lap_auto=False, lap=4.0), select_it=False)
    t0 = time.time()
    SCM.apply(sc, wait=True)
    Fo0, Fo1 = SCM._seg_frames(sc, G, 20.0, 24.0)
    ts = key_times(cam)
    sel = (ts >= Fo0 - 0.3) & (ts <= Fo1 + 0.6)
    fc = [f for f in fcurves(cam) if f.data_path in ('location', 'rotation_quaternion')]

    def shot_keys():
        out = []
        for f in fc:
            co = np.empty(2 * len(f.keyframe_points), np.float64)
            f.keyframe_points.foreach_get('co', co)
            k = co.reshape(-1, 2)
            out.append(k[(k[:, 0] >= Fo0 - 0.3) & (k[:, 0] <= Fo1 + 0.6)])
        return out
    with_bpm = shot_keys()
    log('O1 recorded and keyed in %.1f s' % (time.time() - t0), int(sel.sum()), 'keys')
    SCM.remove_block(sc, uid)
    SCM.apply(sc, wait=True)
    fc = [f for f in fcurves(cam) if f.data_path in ('location', 'rotation_quaternion')]
    without = shot_keys()
    check('a Machine Shot (O1) on the same camera: its keys exactly the same with the BPM camera there or not',
          len(with_bpm) == len(without) == 7 and all(a.shape == b.shape and np.allclose(a, b, atol=1e-7) for a, b in
                                                     zip(with_bpm, without)) and len(with_bpm[0]) > 10,
          [len(a) for a in with_bpm], [len(b) for b in without])
    uid = SCM.add_here(sc, B0, length=B1 - B0, code='BPM:MB15')
    SCM.apply(sc, wait=True)
    it = SCM.by_uid(sc, uid)[1]

    # ------------------------------------------------------------------ Shift-click, Machine Shot, Empty, Drum Cam
    nxt = SCM.swap(sc, uid)
    check('Shift-click: the next BPM camera of its group (crazy), never the same', it.bpmcam == nxt and
          nxt != 'MB15' and BC.group_of(nxt) == 'CRAZY' and SCM.is_bpm(it), nxt)
    r = bpy.ops.mixxer.cam_swap(uid=uid)
    it = SCM.by_uid(sc, uid)[1]
    check('...the operator too', r == {'FINISHED'} and BC.group_of(it.bpmcam) == 'CRAZY' and it.bpmcam != nxt,
          it.bpmcam)
    r = bpy.ops.mixxer.shot_set(uid=uid, code='O1')
    it = SCM.by_uid(sc, uid)[1]
    check('a Machine Shot given to it (O1): a Machine Shot again, its bars kept', r == {'FINISHED'} and
          it.shot == 'O1' and it.bpmcam == '' and not SCM.is_bpm(it) and (it.b0, it.b1) == (B0, B1))
    r = bpy.ops.mixxer.bpm_set(uid=uid, code='MB15')
    it = SCM.by_uid(sc, uid)[1]
    check('...and a BPM camera again (MB15): no Machine Shot, no laps', r == {'FINISHED'} and it.bpmcam == 'MB15' and
          it.shot == '' and not it.lap_auto and SCM.is_bpm(it))
    r = bpy.ops.mixxer.cam_empty(action='MAKE', uid=uid)
    it = SCM.by_uid(sc, uid)[1]
    check('Make It an Empty Camera: no BPM camera left on it', r == {'FINISHED'} and it.empty and it.bpmcam == '')
    r = bpy.ops.mixxer.bpm_set(uid=uid, code='MB15')
    it = SCM.by_uid(sc, uid)[1]
    check('...a BPM camera again: its Empty Camera gone', r == {'FINISHED'} and not it.empty and it.cam is None and
          it.bpmcam == 'MB15' and not [o for o in bpy.data.objects if o.get(SCM.EMPTY_TAG)])
    g0 = SCM._GUARD['on']
    SCM._GUARD['on'] = True
    it.drum = True
    is_d = SCM.is_bpm(it)
    it.drum = False
    SCM._GUARD['on'] = g0
    check('Drum Cam over it takes over; off again: the BPM camera is back', not is_d and SCM.is_bpm(it) and
          SCM.has_camera(it))
    made = SCM.make_shot(sc, uid)                    # (the first that suits it there; not keyed: no recording)
    it = SCM.by_uid(sc, uid)[1]
    ok1 = bool(made) and it.shot == made and it.bpmcam == '' and not SCM.is_bpm(it)
    SCM.make_bpm(sc, uid, 'MB15')
    r = bpy.ops.mixxer.bpm_shot(uid=uid, code='O1')
    it = SCM.by_uid(sc, uid)[1]
    check('Make It a Machine Shot: the first that suits it there (%s), or the one given' % made, ok1 and
          r == {'FINISHED'} and it.shot == 'O1' and it.bpmcam == '' and not SCM.is_bpm(it), made)
    bpy.ops.mixxer.bpm_set(uid=uid, code='MB15')
    it = SCM.by_uid(sc, uid)[1]
    SCM.apply(sc, wait=True)

    # ------------------------------------------------------------------ Fit Shots to the Look
    p, F0, F1 = SCM.bpm_plan(sc, it)
    ts0 = key_times(cam)
    ts0 = ts0[(ts0 >= F0 - 0.3) & (ts0 <= F1 + 0.6)]
    lens0 = []
    az0 = []
    for f in range(F0, F1 + 1, 2):
        at(f)
        lens0.append(cam.data.lens)
        tr = cam.matrix_world.translation
        az0.append(math.atan2(tr.y - base[1], tr.x - base[0]))
    st.fit_look = True
    ts1 = key_times(cam)
    ts1 = ts1[(ts1 >= F0 - 0.3) & (ts1 <= F1 + 0.6)]
    lens1 = []
    az1 = []
    for f in range(F0, F1 + 1, 2):
        at(f)
        lens1.append(cam.data.lens)
        tr = cam.matrix_world.translation
        az1.append(math.atan2(tr.y - base[1], tr.x - base[0]))
    daz = max(abs(math.degrees(math.atan2(math.sin(a - b), math.cos(a - b)))) for a, b in zip(az0, az1))
    check('Fit Shots to the Look (Ribbons: seen from 12 to 45 degrees up): never its timing or lens (keys at the same '
          'times, the lens the plan\'s; the angle round the subject within %.2f deg)' % daz,
          len(ts0) == len(ts1) and np.allclose(ts0, ts1) and np.allclose(lens0, lens1, atol=1e-4),
          len(ts0), len(ts1), round(daz, 4))
    st.fit_look = False

    # ------------------------------------------------------------------ a new tempo, bar 1 a beat later
    keep = sc['mixxer_beats'].to_dict()
    keep = {k: (list(v) if hasattr(v, '__len__') and not isinstance(v, str) else v) for k, v in keep.items()}
    tb = [float(x) for x in keep['t']]
    k0 = int(np.searchsorted(np.asarray(tb), float(G.time_at_bar(B0)) - 1e-4))
    new_t = tb[:k0] + [tb[k0] + (x - tb[k0]) * 0.9 for x in tb[k0:]]      # 10 % faster from bar 9 on
    sc['mixxer_beats'] = dict(keep, t=new_t, stamp=time.time())
    SCM.apply(sc)
    G2 = SCM.grid(sc)
    it = SCM.by_uid(sc, uid)[1]
    p2, F02, F12 = SCM.bpm_plan(sc, it)
    bt2 = [float(t) for t in SCM.block_beats(sc, it.b0, it.b1)[0]]
    hf = [h + F02 - 1 for h, _k in BC.hits(p2)]
    near = max(min(abs((f - sf) / fps - t) for t in bt2) for f in hf)
    w = compare(p2, F02, list(range(F02, F12 + 1, 4)), cam)
    check('a new tempo (10 %% faster from bar 9): the BPM camera follows the new beats (its hits on them, %d frames '
          'now, were %d)' % (F12 - F02 + 1, F1 - F0 + 1), F12 - F02 < F1 - F0 and near <= 0.5 / fps + 1e-6 and
          w[0] < 1e-3 and w[1] < 0.1 and abs(bt2[0] - tb[k0]) < 1e-6, round(near * fps, 3), w)
    d2 = [int(x) + 1 for x in keep['d'] if int(x) + 1 < len(tb)] if keep.get('d') else []
    sc['mixxer_beats'] = dict(keep, b0=int(keep['b0']) + 1, d=d2, stamp=time.time())
    SCM.apply(sc)
    it = SCM.by_uid(sc, uid)[1]
    p3, F03, F13 = SCM.bpm_plan(sc, it)
    t3 = float(SCM.grid(sc).time_at_bar(B0))
    check('bar 1 a beat later: the BPM camera starts a beat later, on its bar\'s new downbeat',
          F03 > F0 and abs(F03 - transport.frame_at(sc, t3)) == 0 and abs(t3 - float(tb[k0 + 1])) < 1e-6,
          F0, F03)
    sc['mixxer_beats'] = dict(keep, stamp=time.time())
    SCM.apply(sc)
    it = SCM.by_uid(sc, uid)[1]
    p, F0, F1 = SCM.bpm_plan(sc, it)

    # ------------------------------------------------------------------ the lights: The Camera's Hits
    ev = LBUILD.camera_events(sc)
    evt = [t for t, _s in ev]
    hit_t = [(math.floor(h + F0 - 1 + 1e-6) - sf) / fps for h, _k in BC.hits(p)]
    miss = [t for t in hit_t if not evt or min(abs(t - e) for e in evt) > 1e-3]
    sbe = SCM.shot_beat_events(sc, it)
    late = [f for (f, _w), (h, _k) in zip(sbe, BC.hits(p)) if f > h + F0 - 1 + 1e-6 or f < h + F0 - 2]
    check('The Camera\'s Hits (for the lights): the BPM camera\'s hits among them (%d), each on the frame at or '
          'before it (never late; a cut on its own frame)' % len(hit_t), hit_t and not miss and not late and
          len(sbe) == len(hit_t), miss[:4], late[:4])

    # ------------------------------------------------------------------ the fisheye ones
    eng0 = sc.render.engine
    n0 = len(st.blocks)
    r = bpy.ops.mixxer.cam_add(bar=24.0, length=4.0, code='BPM:MF4')
    check('a fisheye one in %s: refused (renders in Cycles only), nothing added' % eng0, r == {'CANCELLED'} and
          len(st.blocks) == n0 and not SCM.bpm_usable(sc, 'MF4') and SCM.bpm_usable(sc, 'MB15'))
    sc.render.engine = 'CYCLES'
    r = bpy.ops.mixxer.cam_add(bar=24.0, length=4.0, code='BPM:MF4')
    fi = next((x for x in st.blocks if x.bpmcam == 'MF4'), None)
    fish = bpy.data.objects.get(SCM.CAM_FISH)
    cd = fish.data if fish is not None else None
    pf_, Ff0, Ff1 = SCM.bpm_plan(sc, fi) if fi is not None else (None, 0, 0)
    mk = sorted((m.frame, m.camera.name) for m in sc.timeline_markers if m.camera)
    check('in Cycles: MF4 on a camera of its own, panoramic Fisheye Equisolid 14.6 mm, 180 degrees, a marker to it',
          r == {'FINISHED'} and fi is not None and cd is not None and cd.type == 'PANO' and
          cd.panorama_type == 'FISHEYE_EQUISOLID' and abs(cd.fisheye_lens - 14.6) < 1e-4 and
          abs(math.degrees(cd.fisheye_fov) - 180.0) < 1e-3 and (Ff0, SCM.CAM_FISH) in mk and
          SCM.camera_at(sc, Ff0 + 2) == fish, r, cd and (cd.type, cd.panorama_type), mk[-4:])
    w = compare(pf_, Ff0, list(range(Ff0, Ff1 + 1, 3)), fish, up=False)
    check('...keyed from its plan (no Fit: as reviewed)', w[0] < 1e-3 and w[1] < 0.1, w)
    st_ = sc.render
    ims = st_.image_settings
    keep_r = (st_.resolution_x, st_.resolution_y, st_.resolution_percentage, st_.filepath, sc.cycles.samples,
              st_.use_motion_blur, sc.frame_current)
    keep_i = (getattr(ims, 'media_type', None), ims.file_format)
    st_.resolution_x, st_.resolution_y, st_.resolution_percentage = 160, 90, 100
    sc.cycles.samples = 4
    sc.cycles.device = 'CPU'
    st_.use_motion_blur = False
    png = os.path.join(OUT, 'fisheye_MF4.png')
    st_.filepath = png
    if hasattr(ims, 'media_type'):
        ims.media_type = 'IMAGE'
    ims.file_format = 'PNG'
    sc.frame_set(Ff0 + 10)
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(png) if os.path.exists(png) else None
    lit, sd = 0.0, 0.0
    if img is not None:
        px = np.empty(img.size[0] * img.size[1] * 4, np.float32)
        img.pixels.foreach_get(px)
        rgb = px.reshape(-1, 4)[:, :3]
        lit = float((rgb.max(axis=1) > 0.02).mean())
        sd = float(rgb.std())
    check('...renders in Cycles through the fisheye (%.1f s, %d %% of the picture lit)' % (time.time() - t0,
                                                                                            lit * 100),
          img is not None and lit > 0.05 and sd > 0.003, png, round(sd, 4))
    (st_.resolution_x, st_.resolution_y, st_.resolution_percentage, st_.filepath, sc.cycles.samples,
     st_.use_motion_blur, _f) = keep_r
    try:
        if keep_i[0] is not None:
            ims.media_type = keep_i[0]
        ims.file_format = keep_i[1]
    except Exception as e:
        log('output format back:', e)
    sc.render.engine = eng0
    SCM.apply(sc)
    check('back in %s: nothing switches on its own (the fisheye camera stays keyed; new ones are refused)' % eng0,
          sc.render.engine == eng0 and bpy.data.objects.get(SCM.CAM_FISH) is not None and
          not SCM.bpm_usable(sc, 'MF4'))
    SCM.remove_block(sc, fi.uid)
    SCM.apply(sc)
    check('...removed: its camera goes', bpy.data.objects.get(SCM.CAM_FISH) is None)

    # ------------------------------------------------------------------ Auto Shots
    t0 = time.time()
    n = SCM.auto_fill(sc, overwrite=True, kind='BPM', wait=True)
    autos = sorted([x for x in st.blocks if SCM.line_by_uid(sc, x.line)[1] is not None and
                    SCM.group_by_uid(sc, SCM.line_by_uid(sc, x.line)[1].group)[1] is not None and
                    SCM.group_by_uid(sc, SCM.line_by_uid(sc, x.line)[1].group)[1].kind == 'AUTO'],
                   key=lambda x: x.b0)
    kinds = [SCM.is_bpm(x) for x in autos]
    bpms_ = [x.bpmcam for x in autos]
    tempo = [SCM.bpm_tempo(sc, x) for x in autos]
    again = [i for i in range(1, len(bpms_)) if bpms_[i] in bpms_[max(0, i - 2):i]]
    labs = [SCM.section_at(sc, x.b0 + SCM.EPS).get('label', '') for x in autos]
    first = {}
    for c, lab in zip(bpms_, labs):
        first.setdefault(lab, c)
    check('Auto Shots with BPM Cameras: every stretch a BPM camera (%d, %.1f s), no fisheye in %s, none turned down '
          'at its tempo, none again within two stretches, a drop starting on the drop\'s own (MB15, MB16b, M240-3)' % (
              len(autos), time.time() - t0, eng0),
          autos and all(kinds) and not any(BC.is_fisheye(c) for c in bpms_) and
          not any(BC.dropped(c, b) for c, b in zip(bpms_, tempo)) and not again and n > 0 and
          first.get('Drop') in ('MB15', 'MB16b', 'M240-3'), list(zip(labs, bpms_)), again)
    check('...your own BPM camera stays', SCM.by_uid(sc, uid)[1] is not None and SCM.is_bpm(SCM.by_uid(sc, uid)[1]))
    check('...no shots to record (nothing running in the background)', not sampler.running())
    t0 = time.time()
    st.auto_kind = 'BOTH'
    n = SCM.auto_fill(sc, overwrite=True, wait=True)
    autos = sorted([x for x in st.blocks if SCM.line_by_uid(sc, x.line)[1] is not None and
                    SCM.group_by_uid(sc, SCM.line_by_uid(sc, x.line)[1].group)[1] is not None and
                    SCM.group_by_uid(sc, SCM.line_by_uid(sc, x.line)[1].group)[1].kind == 'AUTO'],
                   key=lambda x: x.b0)
    pat = ''.join('B' if SCM.is_bpm(x) else 'M' if x.shot else '-' for x in autos)
    check('Auto Shots with both (Auto Shots With: Both, it remembers it): Machine Shots and BPM Cameras in turn '
          '(%.1f s)' % (time.time() - t0), pat and set(pat) == {'M', 'B'} and 'BB' not in pat and
          pat.count('B') >= len(pat) // 2 - 1, pat)
    st.auto_kind = 'MACHINE'
    n = SCM.auto_fill(sc, overwrite=True, wait=True)
    autos = [x for x in st.blocks if SCM.line_by_uid(sc, x.line)[1] is not None and
             SCM.group_by_uid(sc, SCM.line_by_uid(sc, x.line)[1].group)[1] is not None and
             SCM.group_by_uid(sc, SCM.line_by_uid(sc, x.line)[1].group)[1].kind == 'AUTO']
    check('Auto Shots as before (Machine): no BPM cameras', autos and not any(x.bpmcam for x in autos))

    # ------------------------------------------------------------------ save and open again
    it = SCM.by_uid(sc, uid)[1]
    it.energy = 0.8
    snap = [(x.uid, x.b0, x.b1, x.bpmcam, round(x.energy, 4), x.mirror) for x in st.blocks if x.bpmcam]
    at(F0 + 7)
    pos0 = cam.matrix_world.translation.copy()
    pth = os.path.join(OUT, 'bpmcams.blend')
    bpy.ops.wm.save_as_mainfile(filepath=pth, copy=True)
    bpy.ops.wm.open_mainfile(filepath=pth)
    sc = bpy.context.scene
    st = sc.mixxer_shots
    snap2 = [(x.uid, x.b0, x.b1, x.bpmcam, round(x.energy, 4), x.mirror) for x in st.blocks if x.bpmcam]
    SCM.apply(sc, wait=True)
    cam = bpy.data.objects.get(SCM.CAM)
    at(F0 + 7)
    check('saved and opened again: the BPM cameras as they were (code, energy), keyed the same',
          snap == snap2 and snap and (cam.matrix_world.translation - pos0).length < 1e-4, snap2[:3])
    r = bpy.ops.mixxer.shots_clear()
    check('Remove Every Camera: no blocks, no shot cameras', r == {'FINISHED'} and not len(st.blocks) and
          bpy.data.objects.get(SCM.CAM) is None and bpy.data.objects.get(SCM.CAM_FISH) is None)
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())

n_ok = sum(1 for v in res['checks'].values() if v)
log('RESULT pass %d fail %d errors %d' % (n_ok, len(res['checks']) - n_ok, len(res['errors'])))
with open(os.path.join(OUT, 'results.json'), 'w') as f:
    json.dump(res, f, indent=1)
