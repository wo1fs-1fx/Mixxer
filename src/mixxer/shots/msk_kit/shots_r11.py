"""
shots_r11.py - round 11 of Machine Shot Lab.

Your round-10 picks are locked (the catalog has 131). Iterations on the shots you left notes on (A18b, A32, A37, A42,
A47, A51, A54), the batches you asked for in your notes (spin loops, cut loops, snaps, push-pasts, Inverse S yo-yo cuts,
slingshots, light chase, flashlight and strobe shots), and sixteen W moves on O2b-4's timing for cutting two scenes
together. The 270- and 360-frame shots are in shots_r11b.py. Shots with frames=N run N frames.
"""
import math
from mathutils import Vector, Matrix
import bpy
from . import shotlab as SL
from . import presets as PR
from .shotlab import K, LOG, LERP
from . import shots_r2 as R2
from . import shots_r5 as R5
from . import shots_r6 as R6
from . import shots_r7 as R7
from . import shots_r8 as R8
from . import shots_r9 as R9
from . import shots_r10 as R10

ROUND = 11
SHOTS = {}
tz = R6.tz
TWO_PI = 2.0 * math.pi
sstep = R9.sstep
BANK = R9.BANK
FPV_NAMES = R9.FPV_NAMES
LEAN = {('CAM', 'rotation_euler', 2): ('Lean', 'deg')}
A_ = R10.A_
loop_progress = R10.loop_progress
WARM = (1.0, 0.86, 0.7)


def shot(sid, title, machine, base, note, family='A', props=(), mb_pos='CENTER', kind='iteration', frames=90, batch=None):
    """base: the code this iterates on (None for a new shot); note: one line on what it does; frames: shot length;
    batch: which group of the review page it belongs to."""
    def deco(fn):
        SHOTS[sid] = dict(id=sid, fn=fn, title=title, machine=machine, family=family, res=(1280, 720), group=None,
                          panel=None, props=props, mb_pos=mb_pos, was=base, status=kind, base=base, note=note, frames=frames,
                          batch=batch)
        return fn
    return deco


# =============================================================================== timing helpers for any length
def s_land_n(n, end=0.2):
    """Progress 0 -> 1 over n frames: slow start, still moving at `end` x average speed on the last frame."""
    return SL.progress([K(1, 0.0, out=0.62), K(n, 1.0, vin=end / (n - 1), inn=0.55)])


def key_path_n(cam, tgt, path, p, aim, n):
    """Camera along `path` at the arc length set by Progress p, Track To target at aim(fraction); keyed per frame."""
    keys, tkeys = {0: [], 1: [], 2: []}, {0: [], 1: [], 2: []}
    for f, fr in R9.fracs(p, 1, n):
        q, tq = path.at(fr), aim(fr)
        for i in range(3):
            keys[i].append(K(f, q[i], interp='LINEAR'))
            tkeys[i].append(K(f, tq[i], interp='LINEAR'))
    for i in range(3):
        SL.anim(cam, 'location', i, keys[i], deg=False)
        SL.anim(tgt, 'location', i, tkeys[i], deg=False)


# =============================================================================== drone pose with a natural bank
def bank_profile2(pos, tan, k, max_bank, closed, sigma=4.0):
    """Speed (m/s) and drone bank (deg) per frame, -k x atan(speed x turn rate / g), saturating softly at max_bank
    (tanh), so a long hard turn never flattens against a hard limit."""
    n = len(pos)
    spd, om = [], []
    for i in range(n):
        if closed:
            a, b, gap = (i - 1) % n, (i + 1) % n, 2
        else:
            a, b = max(i - 1, 0), min(i + 1, n - 1)
            gap = max(b - a, 1)
        spd.append((pos[b] - pos[a]).length / gap * SL.FPS)
        ha, hb = math.atan2(tan[a].y, tan[a].x), math.atan2(tan[b].y, tan[b].x)
        dh = (hb - ha + math.pi) % TWO_PI - math.pi
        om.append(Vector((dh / gap * SL.FPS * math.hypot(tan[i].x, tan[i].y), 0, 0)))
    om = [v.x for v in (R10.pgauss(om, sigma) if closed else R9.gauss(om, sigma))]
    raw = [-k * math.degrees(math.atan(spd[i] * om[i] / 9.81)) for i in range(n)]
    bank = [max_bank * math.tanh(b / max_bank) for b in raw]
    return spd, bank


def key_pose2(r, F, pos, dirs, bank, tans, roll=None, natural=True, lens=None):
    """Key a free camera on every frame from positions and view directions, horizon level. natural=True treats the
    bank as the drone rolling about its direction of travel: the picture rolls by bank x cos(view vs travel), fully when
    looking ahead, not at all when looking sideways (a sideways drone banks into the view, not across it), reversed when
    looking back."""
    Z = Vector((0, 0, 1))
    prev_up, prev_eul = None, None
    lk, rk, fk = {0: [], 1: [], 2: []}, {0: [], 1: [], 2: []}, []
    for i, f in enumerate(F):
        fwd = dirs[i]
        up0 = Z - fwd * Z.dot(fwd)
        if up0.length < 0.25 and prev_up is not None:
            up0 = prev_up - fwd * prev_up.dot(fwd)
        up0.normalize()
        right0 = fwd.cross(up0)
        b = bank[i]
        if natural:
            # cos(view vs travel), weighted by how horizontal both are: no roll from a vertical climb or a straight-down look
            th = Vector((tans[i].x, tans[i].y, 0.0))
            b *= Vector((fwd.x, fwd.y, 0.0)).dot(th)
        phi = math.radians(b + (roll[i] if roll else 0.0))
        up = (up0 * math.cos(phi) + right0 * math.sin(phi)).normalized()
        right = fwd.cross(up).normalized()
        R = Matrix((right, up, -fwd)).transposed()
        eul = R.to_euler('XYZ', prev_eul) if prev_eul is not None else R.to_euler('XYZ')
        prev_up, prev_eul = up0, eul
        for k in range(3):
            lk[k].append(K(f, pos[i][k], interp='LINEAR'))
            rk[k].append(K(f, eul[k], interp='LINEAR'))
        if lens:
            fk.append(K(f, lens[i], interp='LINEAR'))
    for k in range(3):
        SL.anim(r.cam, 'location', k, lk[k], deg=False)
        SL.anim(r.cam, 'rotation_euler', k, rk[k], deg=False)
    if lens:
        SL.anim(r.cam.data, 'lens', 0, fk, deg=False)


def steady_view(dirs, closed, sigma=9.0, pitch0=50.0, pitch_max=68.0):
    """View directions -> yaw and pitch. The yaw is unwrapped and smoothed, so passing right over the subject becomes a
    smooth yaw round instead of a flip (averaging the vectors would swing them through straight down); the downward
    pitch is limited softly (unchanged up to pitch0, never past pitch_max), so the camera never looks straight down."""
    n = len(dirs)
    psi, th = [], []
    for d in dirs:
        h = math.hypot(d.x, d.y)
        th.append(math.atan2(d.z, h))
        psi.append(math.atan2(d.y, d.x) if h > 1e-6 else (psi[-1] if psi else 0.0))
    wrap = lambda a: (a + math.pi) % TWO_PI - math.pi
    u = [psi[0]]
    for i in range(1, n):
        u.append(u[-1] + wrap(psi[i] - psi[i - 1]))
    if closed:
        total = u[-1] - u[0] + wrap(psi[0] - psi[-1])           # whole turns round the loop
        ramp = [u[0] + total * i / n for i in range(n)]
        dev = R10.pgauss([u[i] - ramp[i] for i in range(n)], sigma)
    else:
        ramp = [u[0] + (u[-1] - u[0]) * i / max(n - 1, 1) for i in range(n)]
        dev = R9.gauss([u[i] - ramp[i] for i in range(n)], sigma)
    p0, pm = math.radians(pitch0), math.radians(pitch_max)
    out = []
    for i in range(n):
        a = -th[i]
        if a > p0:
            a = p0 + (pm - p0) * math.tanh((a - p0) / (pm - p0))
        y = ramp[i] + dev[i]
        out.append(Vector((math.cos(a) * math.cos(y), math.cos(a) * math.sin(y), -math.sin(a))))
    return out


def fpv_open2(M, pts, pkeys, aim_fn, n=90, lens=20.0, bank_k=0.5, max_bank=28.0, dir_sigma=1.5, roll_fn=None, natural=True,
              bank_sigma=4.0, lens_fn=None):
    """Drone camera on a curvature-smooth open path at the arc length set by one Progress curve, natural bank."""
    r = R10.free_rig(M, lens)
    p = SL.progress(pkeys)
    path = R9.SmoothPath(pts)
    FR = R9.fracs(p, 1, n)
    F = [f for f, _ in FR]
    frs = [fr for _, fr in FR]
    pos = [path.at(fr) for fr in frs]
    tan = []
    for fr in frs:
        d = path.at(fr + 0.0015) - path.at(fr - 0.0015)
        tan.append(d.normalized() if d.length > 1e-9 else Vector((1, 0, 0)))
    dirs = [(Vector(aim_fn(frs[i], pos[i], tan[i])) - pos[i]).normalized() for i in range(len(F))]
    if getattr(aim_fn, 'steady', None):
        dirs = steady_view(dirs, False, *aim_fn.steady)
    dirs = [d.normalized() for d in R9.gauss(dirs, dir_sigma)]
    spd, bank = bank_profile2(pos, tan, bank_k, max_bank, closed=False, sigma=bank_sigma)
    roll = [roll_fn(fr) for fr in frs] if roll_fn else None
    lensv = [lens_fn(fr) for fr in frs] if lens_fn else None
    key_pose2(r, F, pos, dirs, bank, tan, roll, natural, lensv)
    core = [i for i, f in enumerate(F) if 1 <= f <= n]
    r.path_length, r.peak_speed = path.total, max(spd[i] for i in core)
    r.max_bank, r.end_speed = max(abs(bank[i]) for i in core), spd[core[-1]]
    r.min_speed = min(spd[i] for i in core)
    r.pos_at = {f: pos[i] for i, f in enumerate(F)}
    r.frac_at = {f: frs[i] for i, f in enumerate(F)}
    r.dir_at = {f: dirs[i] for i, f in enumerate(F)}
    return r


def fpv_loop2(M, pts, n, aim_fn, lens=20.0, bank_k=0.5, max_bank=28.0, dir_sigma=1.5, corner=0.5, roll_fn=None, natural=True,
              bank_sigma=4.0, laps=1, lens_fn=None, s_of=None):
    """Drone camera on a closed path: `laps` laps in n frames, everything periodic, so frame n runs into frame 1.
    Slower through tight turns (corner). roll_fn and lens_fn take the loop time 0..1."""
    r = R10.free_rig(M, lens)
    path = R10.LoopPath(pts)
    s_lap = s_of or R10.loop_timing(path, corner)
    core = list(range(1, n + 1))
    ts = [(f - 1) / n for f in core]
    frs = [s_lap((t * laps) % 1.0) for t in ts]
    pos = [path.at(fr) for fr in frs]
    tan = [(path.at(fr + 0.0008) - path.at(fr - 0.0008)).normalized() for fr in frs]
    dirs = [(Vector(aim_fn(frs[i], pos[i], tan[i])) - pos[i]).normalized() for i in range(n)]
    if getattr(aim_fn, 'steady', None):
        dirs = steady_view(dirs, True, *aim_fn.steady)
    dirs = [d.normalized() for d in R10.pgauss(dirs, dir_sigma)]
    spd, bank = bank_profile2(pos, tan, bank_k, max_bank, closed=True, sigma=bank_sigma)
    roll = [roll_fn(t) for t in ts] if roll_fn else [0.0] * n
    lensv = [lens_fn(t) for t in ts] if lens_fn else None
    ext = lambda L: [L[-1]] + list(L) + [L[0]]
    key_pose2(r, [0] + core + [n + 1], ext(pos), ext(dirs), ext(bank), ext(tan), ext(roll), natural, ext(lensv) if lensv else None)
    r.path_length, r.peak_speed, r.min_speed = path.total, max(spd), min(spd)
    r.max_bank = max(abs(b) for b in bank)
    r.pos_at = {f: pos[i] for i, f in enumerate(core)}
    r.dir_at = {f: dirs[i] for i, f in enumerate(core)}
    r.path = path
    return r


def over_aim(target, *unused, sigma=11.0, pitch0=50.0, pitch_max=68.0):
    """Aim at the machine with a steady view (steady_view): for drone paths that pass over it. Right over the machine the
    camera yaws smoothly round instead of flipping, and never looks more than pitch_max down."""
    T = tuple(target)

    def aim(fr, pos, tan):
        return T
    aim.steady = (sigma, pitch0, pitch_max)
    return aim


def frames_dirs(r, n):
    """Camera azimuth (deg, machine frame) per frame for a keyed free camera."""
    return {f: math.degrees(math.atan2(r.pos_at[f].y, r.pos_at[f].x)) for f in range(1, n + 1)}


# =============================================================================== light pillars
def pillar_mesh(name, radius=0.035, segs=12):
    """A unit-height closed tube with its origin at the bottom, so scale Z is its height."""
    me = bpy.data.meshes.new(name)
    verts, faces = [], []
    for k in range(segs):
        a = TWO_PI * k / segs
        verts += [(radius * math.cos(a), radius * math.sin(a), 0.0), (radius * math.cos(a), radius * math.sin(a), 1.0)]
    for k in range(segs):
        a0, a1 = 2 * k, 2 * ((k + 1) % segs)
        faces.append((a0, a1, a1 + 1, a0 + 1))
    verts.append((0.0, 0.0, 1.0))
    top = len(verts) - 1
    for k in range(segs):
        faces.append((2 * k + 1, 2 * ((k + 1) % segs) + 1, top))
    me.from_pydata(verts, [], faces)
    o = bpy.data.objects.new(name, me)
    SL.coll('STAGE').objects.link(o)
    return o


def grow_keys(f0, f1, v1, v0=0.0):
    """Quick rise that lands softly (a light shooting up and settling at full height)."""
    avg = (v1 - v0) / float(f1 - f0)
    return [K(f0, v0, vout=2.3 * avg, out=0.25), K(f1, v1, vel=0.0, inn=0.55)]


def drop_keys(f0, f1, v0, v1=0.0):
    """Retract: starts slowly and drops away fast (a light sinking back into the floor)."""
    avg = (v1 - v0) / float(f1 - f0)
    return [K(f0, v0, vel=0.0, out=0.5), K(f1, v1, vin=2.0 * avg, inn=0.25)]


def light_pillar(M, name, x, y, f_up, h=2.8, rise=7, energy=260.0, color=WARM, glow=11.0, f_down=None, fall=6, face=(0.0, 0.0)):
    """A floor lamp that shoots up into a tall light: a thin glowing tube grows to height h, and a vertical strip light
    of the same height (facing the machine) grows with it, so the light climbs the machine from the floor up."""
    tube = pillar_mesh(name + '_Tube')
    tube.location = M.to_world((x, y, 0.0))
    tube.data.materials.append(R6.emission_material(name + '_Glow', glow, color))
    tube.visible_shadow = False
    L = SL.area_light(name, M.to_world((x, y, h / 2.0)), M.to_world((face[0], face[1], h / 2.0)), 0.0, 0.12, color=color, shape='RECTANGLE')
    L.data.size_y = h
    up = grow_keys(f_up, f_up + rise, 1.0)
    ks_s, ks_e, ks_z, ks_t = [], [], [], []
    for k in up:
        s = k.v
        ks_s.append(K(k.f, max(0.001, h * s), vin=None if k.vin is None else h * k.vin, vout=None if k.vout is None else h * k.vout, inn=k.inn, out=k.out))
        ks_t.append(K(k.f, max(0.001, h * s), vin=None if k.vin is None else h * k.vin, vout=None if k.vout is None else h * k.vout, inn=k.inn, out=k.out))
        ks_e.append(K(k.f, energy * s, vin=None if k.vin is None else energy * k.vin, vout=None if k.vout is None else energy * k.vout, inn=k.inn, out=k.out))
        ks_z.append(K(k.f, max(0.005, h * s / 2.0), vin=None if k.vin is None else h * k.vin / 2.0, vout=None if k.vout is None else h * k.vout / 2.0, inn=k.inn, out=k.out))
    if f_down is not None:
        dn = drop_keys(f_down, f_down + fall, 1.0)
        for k in dn:
            s = k.v
            ks_s.append(K(k.f, max(0.001, h * s), vin=None if k.vin is None else h * k.vin, vout=None if k.vout is None else h * k.vout, inn=k.inn, out=k.out))
            ks_t.append(K(k.f, max(0.001, h * s), vin=None if k.vin is None else h * k.vin, vout=None if k.vout is None else h * k.vout, inn=k.inn, out=k.out))
            ks_e.append(K(k.f, energy * s, vin=None if k.vin is None else energy * k.vin, vout=None if k.vout is None else energy * k.vout, inn=k.inn, out=k.out))
            ks_z.append(K(k.f, max(0.005, h * s / 2.0), vin=None if k.vin is None else h * k.vin / 2.0, vout=None if k.vout is None else h * k.vout / 2.0, inn=k.inn, out=k.out))
    SL.anim(tube, 'scale', 2, ks_t, deg=False)
    SL.anim(L.data, 'size_y', 0, ks_s, deg=False)
    SL.anim(L.data, 'energy', 0, ks_e, deg=False)
    base_z = M.to_world((x, y, 0.0)).z
    SL.anim(L, 'location', 2, [K(k.f, base_z + k.v, vin=k.vin, vout=k.vout, inn=k.inn, out=k.out) for k in ks_z], deg=False)
    return L, tube


def pool(M, name, x, y, f_on, energy=140.0, f_off=None):
    """A18b-1's light-only floor lamp (warm point light 12 cm up, no fixture)."""
    return R10.floor_light(M, name, x, y, f_on, f_off=f_off, energy=energy)


# =============================================================================== flashlight on the drone
def flashlight(cam, energy=2400.0, cone=64.0, spill=0.12, bounce=14.0, color=(1.0, 0.95, 0.88)):
    """A torch in a dark room, fixed to the camera: a soft-edged beam (blend 1, so it fades from the hot centre with no
    hard rim), a wide dim spill round it, and a faint bounce glow that lights whatever is close to the lens."""
    main = R6.spot('L_Torch', (0, 0, 0), energy, cone, blend=1.0, color=color, soft=0.02)
    main.parent = cam
    main.location = (0.0, -0.06, 0.0)
    main.rotation_euler = (0.0, 0.0, 0.0)
    sp = R6.spot('L_TorchSpill', (0, 0, 0), energy * spill, 120.0, blend=1.0, color=color, soft=0.05)
    sp.parent = cam
    sp.location = (0.0, -0.06, 0.0)
    sp.rotation_euler = (0.0, 0.0, 0.0)
    if bounce:
        R7.point_light('L_TorchBounce', (0.0, 0.0, 0.4), cam, bounce, radius=1.2, color=color)
    return main


# =============================================================================== A18b: the floor lights climb up into pillars
def ring_camera(M):
    t = (0, 0, 1.0)
    d = SL.fit_orbit(M, 24, [30, 70], 1.3, t, fill=0.7)
    r = SL.orbit_rig(M, az=30, dist=d, height=1.3, target=t, lens=24)
    p = R6.s_land()
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(30.0, 70.0, rad=True), p)
    return r


def ring_pillars(M, up_fn, h=2.8, energy=50.0):
    R8.runway_stage()
    n, rad = 12, 3.4
    for i in range(n):
        a = math.radians(180.0 + i * 360.0 / n)
        x, y = rad * math.cos(a), rad * math.sin(a)
        pool(M, f'L_Ring{i}', x, y, 6 + 3 * i)
        light_pillar(M, f'L_Pillar{i}', x, y, up_fn(i), h=h, energy=energy)
    return ring_camera(M)


@shot('A18b-10', 'Lights On, Ring, Pillars', 'KX033', 'A18b', 'A18b-7 without the top light: at f50 every floor light shoots straight up into a tall pillar of light.')
def A18b_10(M):
    ring_pillars(M, lambda i: 50)
    return dict(what='The ring of floor lamps comes on one after another as before, but instead of a light banging on overhead, at f50 every lamp shoots straight up into a 2.8 m pillar of light, so the same lights climb up the excavator and light it from all round. Nothing else comes on.',
                recipe=['Twelve light-only floor lamps on a 3.4 m circle, on every 3 frames from f6 to f39 (as A18b-7)',
                        'f50-f57: each lamp grows into a glowing 2.8 m tube with a vertical strip light of the same height facing the excavator; quick rise, soft landing',
                        'No top light and no key: the pillars are the full lighting', 'Camera 1.3 m up orbits 30 -> 70 deg, still drifting at the end; 24 mm'])


@shot('A18b-11', 'Lights On, Ring, Pillar Ripple', 'KX033', 'A18b', 'The pillars rise one after another round the ring, in the order the lamps came on.')
def A18b_11(M):
    ring_pillars(M, lambda i: 45 + i)
    return dict(what='The same ring, but the pillars rise in turn, one per frame, in the order the lamps came on, so a wave of light climbs up and runs round the excavator before it is fully lit.',
                recipe=['Twelve floor lamps on a 3.4 m circle, on f6-f39', 'Pillars rise one per frame from f45 to f56, each 2.8 m tall', 'Camera orbits 30 -> 70 deg, 1.3 m up; 24 mm'])


@shot('A18b-12', 'Lights On, Converge, Pillars', 'KX033', 'A18b', 'A18b-9\'s four pairs: when the camera has craned down they climb up into pillars, outer pairs first.')
def A18b_12(M):
    R8.runway_stage()
    for i, (x, f_on, f_up) in enumerate([(3.6, 8, 48), (-3.6, 8, 48), (1.2, 18, 52), (-1.2, 18, 52)]):
        for side, y in (('L', 2.0), ('R', -2.0)):
            pool(M, f'L_Cv{side}{i}', x, y, f_on)
            light_pillar(M, f'L_Pl{side}{i}', x, y, f_up, h=3.0, energy=70.0)
    t = (0, 0, 0.9)
    k0 = R6.fit_arc(M, 24, 60, 58, t, fill=0.42)
    k1 = R6.fit_arc(M, 24, 35, 16, t, fill=0.72)
    r = SL.orbit_rig(M, az=60, dist=k0, target=t, lens=24, elev=58)
    p = R6.s_land()
    SL.progress_driver(r.elev, 'rotation_euler', 1, LERP(58.0, 16.0, rad=True), p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(60.0, 35.0, rad=True), p)
    SL.progress_driver(r.mover, 'location', 0, LOG(-k0, -k1), p)
    return dict(what='A18b-9 with the new finish: the four pairs of floor lights come on while the camera cranes down from above, and then, instead of a top light, they climb straight up into 3 m pillars, the outer pairs first and the inner pairs four frames later, lighting the excavator from both sides.',
                recipe=['Four pairs of light-only floor lamps 2 m either side: outer pairs on at f8, inner at f18',
                        'Pillars: outer pairs rise at f48, inner pairs at f52, 3 m tall, each a glowing tube with a strip light facing the excavator',
                        f'Camera swings from 58 to 16 deg above the floor, orbits 60 -> 35 deg and closes {k0:.1f} -> {k1:.1f} m; 24 mm'])


# =============================================================================== A51: flashlight look
A51_PTS = [(-4.5, 3.2, 1.0), (0, 3.3, 0.9), (4.5, 3.2, 1.0), (7.4, 1.8, 1.4), (7.8, -1.2, 1.6), (5.4, -3.5, 1.5), (0, -3.7, 1.2),
           (-5.0, -3.4, 1.3), (-7.6, -1.0, 1.8), (-7.2, 1.8, 2.4),
           (-4.5, 3.6, 3.0), (0, 3.8, 3.4), (4.5, 3.6, 3.6), (7.8, 2.0, 3.8), (8.4, -1.4, 3.6), (5.8, -3.8, 3.0), (0, -4.0, 2.4),
           (-5.2, -3.6, 1.8), (-7.8, -1.2, 1.4), (-7.4, 1.6, 1.1)]


@shot('A51-1', 'Headlight Lap, Flashlight', 'KX033', 'A51', 'A51 with a torch instead of a hard spot: a soft-edged beam, a dim spill round it and a faint bounce, in a fully dark room.', frames=180)
def A51_1(M):
    R6.dark_world()
    R6.stage_off()
    r = R10.fpv_loop(M, A51_PTS, 180, lambda fr, pos, tan: (0.0, 0.0, 1.0), lens=20, bank_k=0.45, max_bank=26.0, corner=0.5)
    flashlight(r.cam)
    return dict(what='Your Headlight Lap with the light reworked to look like a torch in a pitch-dark room: the beam has no hard edge, it is brightest in the middle and fades out softly, a wide dim spill catches the floor round it, and a faint bounce lights whatever comes close to the lens. Same two laps, so it still loops.',
                recipe=['Torch on the camera: a 64 deg spot with blend 1 (fully soft edge), small source so the shadows stay crisp; A51 was a 48 deg spot with a hard rim',
                        'Spill: a 120 deg soft spot at 12 % of the beam; bounce: a faint point light at the lens',
                        f'Same closed path as A51, {r.path_length:.0f} m, {r.min_speed:.0f}-{r.peak_speed:.0f} m/s; 20 mm, 180 frames'],
                _names=FPV_NAMES)


# =============================================================================== A54: a more natural full-on
A54_PTS = [(-45, 0.4, 0.9), (-36, 0.3, 0.8), (-24, 0.3, 0.8), (-13, 0.2, 0.9), (-7.5, -0.2, 1.9), (-3.6, -1.4, 4.0), (0.4, -2.4, 4.8),
           (4.0, -2.8, 3.8), (5.8, -3.8, 2.6), (5.4, -5.8, 1.9), (2.8, -6.6, 1.6), (0.4, -6.4, 1.5)]


def runway_rush2(M, finish):
    """A54's flight and runway, with the full-on coming from light pillars instead of a top light."""
    R6.dark_world()
    R6.stage_off()
    R8.runway_stage()
    A = A_(180)
    mach = Vector((0.3, 0.0, 0.9))
    r = R10.fpv_open(M, A54_PTS, [K(1, 0.0, vout=1.1 * A, out=0.3), K(100, 0.64, vel=0.95 * A, inn=0.35, out=0.35), K(180, 1.0, vin=0.75 * A, inn=0.35)],
                     lambda fr, pos, tan: mach, n=180, lens=20, bank_k=0.45, max_bank=24.0, dir_sigma=2.0)
    xs = [r.pos_at[f].x for f in range(1, 181)]

    def first(cond):
        return next((f for f in range(1, 181) if cond(xs[f - 1])), 181)
    f_top = first(lambda x: x >= -9.5)
    out0 = 160
    pairs = [-34.0, -29.0, -24.0, -19.0, -14.0, -9.0]
    for i, xk in enumerate(pairs):
        f_on = max(4, first(lambda x, xk=xk: x >= xk - 9.0))
        if finish == 'gates':
            f_off = min(first(lambda x, xk=xk: x >= xk + 4.0), out0)
            for side, y in (('L', 2.2), ('R', -2.2)):
                pool(M, f'L_Way{side}{i}', xk, y, f_on, energy=170.0, f_off=f_off + 6)
                light_pillar(M, f'L_Gate{side}{i}', xk, y, f_on + 2, h=2.6, rise=5, energy=240.0, f_down=f_off, fall=6, face=(xk, 0.0))
        else:
            f_off = min(first(lambda x, xk=xk: x >= xk + 3.0), f_top) if finish == 'ring' else out0 + i
            for side, y in (('L', 2.2), ('R', -2.2)):
                pool(M, f'L_Way{side}{i}', xk, y, f_on, energy=170.0, f_off=f_off)
    ring = [(-3.2, 2.4), (-3.2, -2.4), (0.0, 2.8), (0.0, -2.8), (3.2, 2.4), (3.2, -2.4)]
    h = 3.4 if finish == 'stay' else 3.0
    for j, (x, y) in enumerate(ring):
        f_up = f_top + (0 if x < -1 else (2 if x < 1 else 4))
        pool(M, f'L_Base{j}', x, y, f_up - 2, energy=170.0, f_off=out0 + 8)
        light_pillar(M, f'L_Pillar{j}', x, y, f_up, h=h, energy=330.0 if finish == 'stay' else 300.0, f_down=out0 + (j // 2) * 2, fall=6)
    return r, f_top, out0


@shot('A54-1', 'Runway Rush, Pillars', 'KX033', 'A54', 'A54 with the top light replaced: as the drone rises, six floor lights round the excavator shoot up into pillars, then sink back into the floor at the end.', frames=180)
def A54_1(M):
    r, f_top, out0 = runway_rush2(M, 'ring')
    return dict(what='The same runway flight, but the full-on now comes from the floor like everything else: as the drone pulls up toward the excavator, six floor lights round it shoot up into 3 m pillars, back to front, and light it from all sides. At the end the pillars sink back into the floor and it goes black, back to the start of the loop.',
                recipe=[f'Runway pairs as A54; at f{f_top} the pillars rise back to front over 4 frames (no top light)',
                        f'Pillars sink back into the floor f{out0}-f{out0 + 10}, black from f{out0 + 11}',
                        f'Same {r.path_length:.0f} m flight as A54; 20 mm, 180 frames, loops through black'],
                _names=FPV_NAMES)


@shot('A54-2', 'Runway Rush, Light Gates', 'KX033', 'A54', 'Every runway pair shoots up into a gate of light pillars as the drone reaches it and sinks back behind it.', frames=180)
def A54_2(M):
    r, f_top, out0 = runway_rush2(M, 'gates')
    return dict(what='A runway of light gates: as the drone races down the runway, each pair of floor lights shoots up into two pillars just before it arrives, it flies through between them, and they sink back into the floor behind it. At the excavator a ring of six pillars rises to light it for the pass and the carve, then everything sinks away to black.',
                recipe=['Six pairs 2.2 m either side of the line: each pair pops on 9 m ahead of the drone and grows into 2.6 m pillars two frames later; they drop away 4 m after it passes',
                        f'Ring of six 3 m pillars round the excavator from f{f_top}; all sink back from f{out0}',
                        '20 mm, 180 frames, loops through black'],
                _names=FPV_NAMES)


@shot('A54-3', 'Runway Rush, Lit Runway', 'KX033', 'A54', 'The runway stays lit behind the excavator and taller pillars rise round it; at the end everything goes out in a ripple.', frames=180)
def A54_3(M):
    r, f_top, out0 = runway_rush2(M, 'stay')
    return dict(what='The runway lamps stay on once they light, so when the drone carves round the front and looks back, the whole runway glows behind the excavator; taller 3.4 m pillars rise round the machine as it arrives. At the end the pillars sink and the runway goes out lamp by lamp, back to black.',
                recipe=[f'Runway pairs stay on; pillars (3.4 m) rise at f{f_top} back to front', f'Pillars sink from f{out0}, the runway pairs go out one per frame f{out0}-f{out0 + 5}',
                        '20 mm, 180 frames, loops through black'],
                _names=FPV_NAMES)


# =============================================================================== A32-3: faster, natural twist
A32_LAP = [(-22, 8, 16), (-13, 5.2, 10), (-6.0, 3.6, 4.4), (-1.2, 4.2, 1.3), (3.6, 3.8, 0.9), (5.2, 0.0, 0.8), (3.6, -3.8, 0.8),
           (0.0, -5.2, 0.8), (-3.6, -3.8, 0.9), (-5.2, 0.0, 1.0), (-3.6, 3.8, 1.1), (0.0, 5.2, 1.2), (3.6, 3.8, 1.4)]


@shot('A32-4', 'Dive and Lap, Fast', 'SCL1000', 'A32', 'A32-3 faster: dives in at 13 m/s and laps at 10, and the bank now rolls the picture only when the drone is flying the way it looks.', frames=180)
def A32_4(M):
    pts = A32_LAP + [(5.2, 0.0, 1.8), (3.8, -3.6, 2.8), (0.6, -5.6, 4.4), (-3.4, -6.4, 6.6)]
    A = A_(180)
    r = fpv_open2(M, pts, [K(1, 0.0, vout=1.2 * A, out=0.3), K(60, 0.4, vel=1.0 * A, inn=0.4, out=0.4), K(180, 1.0, vin=0.95 * A, inn=0.4)],
                  lambda fr, pos, tan: (0.1, 0.0, 0.6), n=180, lens=20, bank_k=0.5, max_bank=28.0)
    return dict(what='The dive and lap at speed: the drone drops in from 16 m much faster and reaches the loader in half the time, laps it once and a quarter, then climbs out. The banking is now physical: the picture rolls when the drone is flying the way the camera looks (the dive), and while it circles sideways round the loader the horizon stays level instead of twisting.',
                recipe=[f'Smooth {r.path_length:.0f} m path; {r.min_speed:.0f}-{r.peak_speed:.0f} m/s (A32-3: 52 m, up to 8 m/s); lap about 4.7 m out at 0.8-1.4 m',
                        f'Bank up to {r.max_bank:.0f} deg about the direction of travel: full roll looking ahead, none looking sideways', 'Looks at the loader the whole way; 20 mm, 180 frames'],
                _names=FPV_NAMES)


@shot('A32-5', 'Dive and Double Lap', 'SCL1000', 'A32', 'Faster still: dive, two laps spiralling up round the loader at 13-15 m/s, climb out; natural bank.', frames=180)
def A32_5(M):
    pts = A32_LAP + [(5.4, 0.0, 1.8), (3.8, -3.9, 2.2), (0.0, -5.6, 2.6), (-3.9, -3.9, 3.0), (-5.6, 0.0, 3.4), (-3.9, 3.9, 3.8),
                     (0.0, 5.6, 4.2), (4.0, 4.6, 5.4), (6.8, 2.2, 7.2)]
    A = A_(180)
    r = fpv_open2(M, pts, [K(1, 0.0, vout=1.15 * A, out=0.3), K(50, 0.3, vel=1.0 * A, inn=0.4, out=0.4), K(180, 1.0, vin=0.95 * A, inn=0.4)],
                  lambda fr, pos, tan: (0.1, 0.0, 0.6), n=180, lens=20, bank_k=0.5, max_bank=28.0)
    return dict(what='The fastest version: the dive, then two full laps that spiral up from 0.8 m to 4 m round the loader, then it breaks away upward. Natural bank: the horizon only rolls in the dive and the break-away, where the drone flies the way it looks.',
                recipe=[f'Smooth {r.path_length:.0f} m path; {r.min_speed:.0f}-{r.peak_speed:.0f} m/s', 'Laps about 4.7-5.2 m out, rising 0.8 -> 4.2 m',
                        f'Bank up to {r.max_bank:.0f} deg about the direction of travel; 20 mm, 180 frames'],
                _names=FPV_NAMES)


@shot('A32-6', 'Dive and Lap, Nose Ahead', 'SCL1000', 'A32', 'Flown like a real FPV quad: the camera looks partly ahead along the lap, so the loader sits off-centre and the banking reads as a true roll.', frames=180)
def A32_6(M):
    pts = A32_LAP + [(5.2, 0.0, 1.8), (3.8, -3.6, 2.8), (0.6, -5.6, 4.4), (-3.4, -6.4, 6.6)]
    A = A_(180)
    mach = Vector((0.1, 0.0, 0.6))

    def aim(fr, pos, tan):
        d_m = (mach - pos).normalized()
        d_t = Vector((tan.x, tan.y, tan.z * 0.5)).normalized()
        return pos + d_m.slerp(d_t, 0.28, d_m) * 10.0
    r = fpv_open2(M, pts, [K(1, 0.0, vout=1.2 * A, out=0.3), K(60, 0.4, vel=1.0 * A, inn=0.4, out=0.4), K(180, 1.0, vin=0.95 * A, inn=0.4)],
                  aim, n=180, lens=20, bank_k=0.55, max_bank=30.0, dir_sigma=2.5)
    return dict(what='The same fast dive and lap, flown the way an FPV pilot would: the camera looks a quarter of the way toward where the drone is going, so the loader rides off-centre on the inside of the turn and the bank shows up as a real, steady roll into the lap instead of a twist.',
                recipe=[f'Smooth {r.path_length:.0f} m path; {r.min_speed:.0f}-{r.peak_speed:.0f} m/s',
                        'View 28 % of the way from the loader toward the direction of travel', f'Natural bank up to {r.max_bank:.0f} deg; 20 mm, 180 frames'],
                _names=FPV_NAMES)


# =============================================================================== A42-2: slow down on the tracks
def track_glide(M, x0, x1, pkeys, z_expr, tx_off, tz_expr, ty=0.2, lens=16):
    """Camera beside the left track (y 1.26 m) gliding along it on one Progress curve; the target rides ahead of it."""
    r = SL.free_camera(M, lens=lens, target=(x0 + 3.0, ty, 0.5))
    r.cam.parent = r.base
    p = SL.progress(pkeys)
    SL.progress_driver(r.cam, 'location', 0, LERP(x0, x1), p)
    SL.anim(r.cam, 'location', 1, [K(1, 1.26)], deg=False)
    SL.progress_driver(r.cam, 'location', 2, z_expr, p)
    SL.progress_driver(r.target, 'location', 0, f'{LERP(x0, x1)} + {tx_off}', p)
    SL.anim(r.target, 'location', 1, [K(1, ty)], deg=False)
    SL.progress_driver(r.target, 'location', 2, tz_expr, p)
    return r


@shot('A42-3', 'Track Creep, Settle on the Track', 'KX033', 'A42', 'Bursts in from behind the excavator and slows to its creep right beside the track, not past it.')
def A42_3(M):
    A = A_(90)
    track_glide(M, -5.6, -1.0, [K(1, 0.0, vout=2.6 * A, out=0.22), K(90, 1.0, vin=0.06 * A, inn=0.72)], '0.16 + 0.06 * p', '(2.4 - 0.4 * p)', '0.42 + 0.06 * p')
    return dict(what='The track creep with the slow-down where you wanted it: it bursts in from behind the excavator, fast and low, and glides to a crawl while it is still alongside the track, so the rollers, links and sprocket fill the frame as it settles instead of the arm.',
                recipe=['Camera 16 cm off the floor, 0.55 m off the left track, travelling x -5.6 -> -1.0 m (the track runs -2.0 -> 0.1 m)',
                        '2.6x average speed on frame 1, gliding to 6 % at the end: most of the distance is covered before the track, the creep is along it',
                        'Aim 2.4 m ahead at track height (0.42 m); 16 mm'])


@shot('A42-4', 'Track Creep, Settle and Look Up', 'KX033', 'A42', 'The same burst and settle on the track, the camera lifting a little and tilting up to the cab above it as it slows.')
def A42_4(M):
    A = A_(90)
    track_glide(M, -5.8, -1.3, [K(1, 0.0, vout=2.8 * A, out=0.22), K(90, 1.0, vin=0.06 * A, inn=0.72)], '0.16 + 0.16 * p * p', '(2.6 - 0.6 * p)', '0.4 + 0.75 * p * p')
    return dict(what='The burst from behind and the soft landing beside the track, but as it slows the camera rises a little and tilts up, so the track runs along the bottom of the frame with the cab and boom rising over it.',
                recipe=['x -5.8 -> -1.3 m alongside the left track; 2.8x average speed on frame 1, 6 % at the end',
                        'Height 0.16 -> 0.32 m and aim 0.4 -> 1.15 m, both easing in as it slows', '16 mm'])


# =============================================================================== A47: slow down for the logo
def rollercoaster(M, theta_expr, height_expr, dist_expr, lean_expr):
    r = SL.orbit_rig(M, az=200, dist=8.5, height=4.0, target=(0.4, 0, 1.0), lens=20, shake=True)
    p = loop_progress(180)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, f'radians({theta_expr})', p)
    SL.progress_driver(r.mover, 'location', 2, height_expr, p)
    SL.progress_driver(r.mover, 'location', 0, dist_expr, p)
    SL.progress_driver(r.cam, 'rotation_euler', 2, f'radians({lean_expr})', p)
    return r


@shot('A47-1', 'Rollercoaster Orbit, Logo Slow-Down', 'JLG450AJ', 'A47', 'A47 easing off to a quarter speed each time it swings round behind the lift onto the JLG logo, then speeding away again.', frames=180)
def A47_1(M):
    # rear of the lift = azimuth 180 (+360 k); the slowest point of each lap sits there (p = 0.472 and 0.972)
    rollercoaster(M, '200.0 + 720.0 * p + 43.0 * sin(4 * pi * (p - 0.2222))', '4.0 + 3.2 * cos(p * 6 * pi)', '8.5 + 1.8 * cos(p * 6 * pi)',
                  '-12.0 - 10.0 * sin(p * 6 * pi)')
    return dict(what='The rollercoaster with a speed ramp: twice per loop, as it swings round behind the lift and the JLG logo on the counterweight comes into view, it eases off to about a quarter of its speed, lingers on the logo, then accelerates away round the side. Everything else is A47, and it still loops.',
                recipe=['Orbit 200 -> 920 deg (two laps) to f181 = f1, with a speed ramp: 720p + 43 sin(4 pi (p - 0.222)) deg, slowest (25 % speed) exactly behind the lift, fastest (1.75x) in front',
                        'Height 0.8-7.2 m and distance 6.7-10.3 m on three cosine cycles, as A47', 'Lean 2-22 deg; 20 mm, 180 frames'],
                _names=LEAN)


@shot('A47-2', 'Rollercoaster Orbit, Logo Dive', 'JLG450AJ', 'A47', 'One crest and one dive per lap, timed so every dive lands behind the lift on the logo, slow and close, then climbs away fast.', frames=180)
def A47_2(M):
    # one height cycle per lap, lowest and closest at the rear (p = 0.472, 0.972), where it is also slowest
    rollercoaster(M, '200.0 + 720.0 * p + 43.0 * sin(4 * pi * (p - 0.2222))', '4.0 - 3.0 * cos(4 * pi * (p - 0.4722))', '8.2 - 2.0 * cos(4 * pi * (p - 0.4722))',
                  '-12.0 + 9.0 * sin(4 * pi * (p - 0.4722))')
    return dict(what='The rollercoaster re-timed round the logo: on each lap it crests high over the platform end, then dives down behind the lift and slows right down, close and low, on the JLG logo, before it climbs away fast round the side for the next lap. It still loops.',
                recipe=['Orbit two laps with the same speed ramp (25 % speed behind the lift)', 'Height 1.0-7.0 m and distance 6.2-10.2 m, one cycle per lap, lowest and closest behind the lift',
                        'Lean 3-21 deg; 20 mm, 180 frames'],
                _names=LEAN)


# =============================================================================== A37: comes in faster
A37F = [(27, 19.5, 24.5), (19, 13.8, 16), (11, 8.0, 7.6), (5.2, 5.0, 2.6), (2.0, 4.4, 1.3), (-1.8, 4.6, 1.2)]


def sky_drop2(M, tail, pkeys, n=90, natural=False):
    return fpv_open2(M, A37F + tail, pkeys, lambda fr, pos, tan: (0.3, 0.0, 1.0), n=n, lens=20, bank_k=0.6, max_bank=34.0, natural=natural, bank_sigma=3.0)


@shot('A37-4', 'Sky Drop, Fast Exit, Faster In', 'JLG450AJ', 'A37', 'A37-1 coming in faster: from 25 m up at 21 m/s, slowing steadily to 11 m/s on the way out.')
def A37_4(M):
    A = A_(90)
    r = sky_drop2(M, [(-5.6, 3.8, 1.5), (-9.0, 1.4, 2.0), (-11.5, -2.2, 2.8), (-12.5, -6.0, 3.4)],
                  [K(1, 0.0, vout=1.37 * A, out=0.3), K(44, 0.58, vel=1.04 * A, inn=0.35, out=0.35), K(90, 1.0, vin=0.72 * A, inn=0.35)])
    return dict(what='The sky drop you kept, coming in harder: it starts higher and further out and is already screaming in at over 20 m/s on frame 1, then sheds speed steadily through the skim past the lift and is still doing 11 m/s as it curves away behind it. The speed only ever falls, so there is no surge.',
                recipe=[f'Path {r.path_length:.0f} m from 25 m up (A37-1: 43 m from 19 m); {r.peak_speed:.0f} m/s on frame 1, {r.end_speed:.0f} m/s at the end',
                        'Speed falls the whole way (no dip and rise); banks through the pull-out and the turn; 20 mm'],
                _names=FPV_NAMES)


@shot('A37-5', 'Sky Drop, Carve Back, Faster In', 'JLG450AJ', 'A37', 'A37-2 coming in faster: 23 m/s at the start, the carve round the back still at 13-16 m/s.')
def A37_5(M):
    A = A_(90)
    r = sky_drop2(M, [(-5.4, 3.6, 1.4), (-7.8, 0.8, 1.6), (-7.0, -2.8, 1.8), (-4.0, -4.6, 1.6), (0.0, -4.8, 1.4), (3.6, -4.2, 1.4)],
                  [K(1, 0.0, vout=1.37 * A, out=0.3), K(42, 0.54, vel=1.04 * A, inn=0.35, out=0.35), K(90, 1.0, vin=0.78 * A, inn=0.35)])
    return dict(what='The carve-back version, faster in: a steeper, longer dive at 23 m/s from frame 1, the skim past the lift, then the hard banked carve round the back and the run down the far side, still at 13 m/s on the last frame.',
                recipe=[f'Path {r.path_length:.0f} m; {r.peak_speed:.0f} m/s on frame 1, {r.end_speed:.0f} m/s at the end, falling steadily', f'Bank up to {r.max_bank:.0f} deg in the carve; 20 mm'],
                _names=FPV_NAMES)


@shot('A37-6', 'Sky Drop, Figure Eight', 'JLG450AJ', 'A37', '180 frames: the fast sky drop past one side, a climbing carve round the back, then a second dive back along the other side.', frames=180)
def A37_6(M):
    A = A_(180)
    tail = [(-5.8, 3.8, 1.6), (-9.6, 1.0, 3.0), (-10.6, -3.0, 5.6), (-7.6, -6.6, 7.0), (-3.0, -6.4, 4.2), (0.5, -4.8, 1.4), (4.0, -4.6, 1.2),
            (7.6, -3.0, 1.8), (10.6, -0.4, 3.0)]
    r = sky_drop2(M, tail, [K(1, 0.0, vout=1.25 * A, out=0.3), K(60, 0.42, vel=1.0 * A, inn=0.35, out=0.35), K(180, 1.0, vin=0.9 * A, inn=0.35)], n=180)
    return dict(what='The faster sky drop at 180 frames: it screams down past the near side of the lift, pulls up into a climbing carve round the back, then rolls over and dives back down along the far side, skimming the wheels at 1.2 m, and flies out past the platform.',
                recipe=[f'Path {r.path_length:.0f} m; {r.min_speed:.0f}-{r.peak_speed:.0f} m/s, {r.end_speed:.0f} m/s at the end', f'Bank up to {r.max_bank:.0f} deg; looks at the lift the whole way',
                        '20 mm, 180 frames'],
                _names=FPV_NAMES)


@shot('A37-7', 'Sky Drop, Twice', 'JLG450AJ', 'A37', '180 frames: the fast drop and carve-back, then it climbs out over the lift and drops in a second time from the other side.', frames=180)
def A37_7(M):
    A = A_(180)
    tail = [(-5.4, 3.6, 1.4), (-7.8, 0.8, 1.6), (-7.0, -2.8, 1.8), (-3.6, -4.8, 2.4), (1.2, -5.6, 4.6), (6.0, -5.0, 8.4), (9.0, -1.0, 10.4),
            (6.8, 3.8, 8.0), (2.6, 5.4, 3.4), (-1.6, 4.8, 1.4), (-5.6, 3.6, 1.6), (-9.0, 1.2, 2.4)]
    r = sky_drop2(M, tail, [K(1, 0.0, vout=1.2 * A, out=0.3), K(60, 0.38, vel=1.0 * A, inn=0.35, out=0.35), K(180, 1.0, vin=0.95 * A, inn=0.35)], n=180)
    return dict(what='Two sky drops in one take: the fast dive and the carve round the back as in A37-2, then instead of running away the drone climbs out over the front of the lift to 10 m, rolls round and drops in a second time down the near side, skimming past and away.',
                recipe=[f'Path {r.path_length:.0f} m; {r.min_speed:.0f}-{r.peak_speed:.0f} m/s', f'Bank up to {r.max_bank:.0f} deg', '20 mm, 180 frames'],
                _names=FPV_NAMES)


# =============================================================================== A36: more 180-frame spin loops
def spin_rig(M, az0, dist, height, target, lens=18):
    r = SL.orbit_rig(M, az=az0, dist=dist, height=height, target=target, lens=lens, shake=True)
    return r, loop_progress(180)


@shot('A36-5', 'Spin Loop, Excavator Spiral', 'KX033', 'A36', 'A36-4 on the excavator: two laps spiralling from a low close lap to a high wide one and back.', frames=180, batch='A36o')
def A36_5(M):
    r, p = spin_rig(M, -40, 5.2, 0.8, (0.0, 0.0, 1.0))
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(-40.0, 680.0, rad=True), p)
    SL.progress_driver(r.mover, 'location', 0, '5.2 + 1.4 * (1 - cos(p * 2 * pi))', p)
    SL.progress_driver(r.mover, 'location', 2, '0.8 + 1.2 * (1 - cos(p * 2 * pi)) + 0.15 * sin(p * 8 * pi)', p)
    SL.anim(r.cam, 'rotation_euler', 2, [K(1, -14.0)])
    return dict(what='The double-lap spiral on the excavator: two laps at a steady 9-10 m/s, climbing from a low lap 5 m out to a high one 8 m out and 3 m up, then back down, so it lands on its first frame.',
                recipe=['Orbit -40 -> 680 deg (two laps) Linear, keyed to f181 = f1', 'Distance 5.2 -> 8.0 -> 5.2 m and height 0.8 -> 3.2 -> 0.8 m on one cosine, a small bob on top',
                        '14 deg lean; 18 mm, 180 frames'],
                _names=BANK)


@shot('A36-6', 'Spin Loop, Tilted Lap', 'JLG450AJ', 'A36', 'Two laps on a tilted circle: dipping low past the platform and rising high over the counterweight each lap.', frames=180, batch='A36o')
def A36_6(M):
    r, p = spin_rig(M, 0, 7.4, 1.6, (0.4, 0.0, 1.0))
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(0.0, 720.0, rad=True), p)
    SL.progress_driver(r.mover, 'location', 2, '2.3 - 1.6 * cos(p * 4 * pi)', p)
    SL.progress_driver(r.mover, 'location', 0, '7.4 + 0.9 * cos(p * 4 * pi)', p)
    SL.progress_driver(r.cam, 'rotation_euler', 2, 'radians(-13.0 - 7.0 * sin(p * 4 * pi))', p)
    return dict(what='The spin loop on a tilted plane, like a plate wobbling round the lift: on every lap it dips to 0.7 m and swings wide past the platform, then climbs to 3.9 m and tucks in over the counterweight, leaning harder on the climb. Two laps, then frame 180 runs into frame 1.',
                recipe=['Orbit 0 -> 720 deg Linear to f181 = f1', 'Height 0.7-3.9 m and distance 6.5-8.3 m, one cosine per lap (low is wide)', 'Lean 6-20 deg; 18 mm, 180 frames'],
                _names=BANK)


@shot('A36-7', 'Spin Loop, Triple', 'SCL1000', 'A36', 'Three laps in 180 frames, breathing in close and out wide on every lap.', frames=180, batch='A36o')
def A36_7(M):
    r, p = spin_rig(M, -30, 3.4, 1.0, (0.1, 0.0, 0.55))
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(-30.0, 1050.0, rad=True), p)
    SL.progress_driver(r.mover, 'location', 0, '3.4 * pow(1.45, 0.5 - 0.5 * cos(p * 6 * pi))', p)
    SL.progress_driver(r.mover, 'location', 2, '0.7 + 0.9 * (0.5 - 0.5 * cos(p * 6 * pi))', p)
    SL.progress_driver(r.cam, 'rotation_euler', 2, 'radians(-16.0 + 5.0 * cos(p * 6 * pi))', p)
    return dict(what='The fastest spin: three laps round the loader in 180 frames, and on every lap it breathes in to 3.4 m and low, then out to 4.9 m and higher, leaning hardest when it is closest.',
                recipe=['Orbit -30 -> 1050 deg (three laps) Linear to f181 = f1, 144 deg/s', 'Distance 3.4 <-> 4.9 m in ratio space and height 0.7 <-> 1.6 m, one cycle per lap',
                        'Lean 11-21 deg; 18 mm, 180 frames'],
                _names=BANK)


@shot('A36-8', 'Spin Loop, Swoop', 'KX033', 'A36', 'Two laps that swoop to 40 cm off the floor in front of the bucket and climb to 3.5 m behind the cab.', frames=180, batch='A36o')
def A36_8(M):
    r, p = spin_rig(M, 0, 5.6, 0.4, (0.2, 0.0, 1.1))
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(0.0, 720.0, rad=True), p)
    SL.progress_driver(r.mover, 'location', 2, '1.95 - 1.55 * cos(p * 4 * pi)', p)
    SL.progress_driver(r.mover, 'location', 0, '6.0 - 0.6 * cos(p * 4 * pi)', p)
    SL.progress_driver(r.cam, 'rotation_euler', 2, 'radians(-12.0 + 10.0 * sin(p * 4 * pi))', p)
    return dict(what='A swooping spin loop: each lap drops to 40 cm off the floor as it sweeps across the front of the bucket, then rises to 3.5 m over the back of the cab, the lean swinging from hard into the swoop to almost level on the climb.',
                recipe=['Orbit 0 -> 720 deg Linear to f181 = f1', 'Height 0.4-3.5 m and distance 5.4-6.6 m, one cosine per lap, lowest at the front', 'Lean 2-22 deg; 18 mm, 180 frames'],
                _names=BANK)


A36D_SCL = [(5.2, 0.0, 0.8), (3.8, 3.6, 0.8), (0.0, 4.6, 0.9), (-4.4, 3.4, 1.0), (-6.2, 0.0, 1.1), (-4.4, -3.4, 1.2), (0.0, -4.6, 1.4),
            (3.8, -3.6, 1.8), (5.8, 0.0, 2.4), (4.2, 4.0, 3.0), (0.0, 5.4, 3.3), (-4.8, 4.0, 3.4), (-6.8, 0.0, 3.3), (-4.8, -4.0, 3.0),
            (0.0, -5.2, 2.2), (3.8, -3.8, 1.3)]


@shot('A36-9', 'Drone Spin Loop, Low and High', 'SCL1000', 'A36', 'A drone circuit: one low lap on an oval, climbing into a high lap, diving back to the start; banks like a real drone.', frames=180, batch='A36d')
def A36_9(M):
    r = fpv_loop2(M, A36D_SCL, 180, lambda fr, pos, tan: (0.1, 0.0, 0.55), lens=18, bank_k=0.5, max_bank=28.0, corner=0.4)
    return dict(what='The spin loop flown as a drone: an oval circuit round the loader, faster down the sides and easing through the ends, one lap low at 0.8-1.4 m, then climbing into a higher, wider lap at 3 m and diving back down into the first. The bank is physical: it rolls when the drone flies the way it looks and stays level when it is sliding sideways.',
                recipe=[f'Closed curvature-smooth path, {r.path_length:.0f} m, {r.min_speed:.0f}-{r.peak_speed:.0f} m/s', f'Natural bank up to {r.max_bank:.0f} deg', '18 mm, 180 frames; frame 180 runs into frame 1'],
                _names=FPV_NAMES)


@shot('A36-10', 'Drone Spin Loop, Corkscrew', 'JLG450AJ', 'A36', 'Two drone laps round the lift that rise and dive three times a lap, like a corkscrew.', frames=180, batch='A36d')
def A36_10(M):
    pts = []
    for k in range(18):
        a = TWO_PI * k / 18.0
        rad = 7.6 + 0.8 * math.cos(2 * a)
        pts.append((rad * math.cos(a), rad * 0.82 * math.sin(a), 2.3 + 1.6 * math.sin(3 * a)))
    r = fpv_loop2(M, pts, 180, lambda fr, pos, tan: (0.4, 0.0, 1.0), lens=18, bank_k=0.5, max_bank=28.0, corner=0.3, laps=2)
    return dict(what='A corkscrew circuit: the drone laps the lift twice, and on each lap it climbs and dives three times between 0.7 m and 3.9 m, so the horizon tips and the lift rises and sinks in the frame while it races round.',
                recipe=[f'Closed path {r.path_length:.0f} m per lap, flown twice; {r.min_speed:.0f}-{r.peak_speed:.0f} m/s', 'Height 0.7-3.9 m, three waves per lap; oval 7-8.4 m out',
                        f'Natural bank up to {r.max_bank:.0f} deg; 18 mm, 180 frames'],
                _names=FPV_NAMES)


@shot('A36-11', 'Drone Spin Loop, Figure Eight', 'KX033', 'A36', 'A figure eight round the two ends of the excavator, crossing over the middle at 4.5 m.', frames=180, batch='A36d')
def A36_11(M):
    pts = []
    for k in range(20):
        t = TWO_PI * k / 20.0
        x = 7.0 * math.sin(t)
        y = 4.2 * math.sin(t) * math.cos(t) * 1.6
        z = 1.2 + 3.3 * (0.5 + 0.5 * math.cos(2 * t))
        pts.append((x, y, z))
    r = fpv_loop2(M, pts, 180, over_aim((0.0, 0.0, 1.1), 2.5, 5.0, 4.5), lens=18, bank_k=0.5, max_bank=30.0, corner=0.5, dir_sigma=2.5)
    return dict(what='A drone figure eight: it loops round the bucket end, cuts back across the middle of the excavator at 4.5 m, loops round the counterweight end low and crosses back over, so the camera swings from looking down on the cab to looking up at the boom. It loops.',
                recipe=[f'Closed figure-eight path, {r.path_length:.0f} m, {r.min_speed:.0f}-{r.peak_speed:.0f} m/s; 1.2 m round the ends, 4.5 m over the middle',
                        f'Natural bank up to {r.max_bank:.0f} deg', '18 mm, 180 frames'],
                _names=FPV_NAMES)


@shot('A36-12', 'Drone Spin Loop, Nose Ahead', 'SCL1000', 'A36', 'Two fast drone laps with the camera looking partly ahead, so the loader rides off-centre and the bank is a real roll.', frames=180, batch='A36d')
def A36_12(M):
    pts = []
    for k in range(16):
        a = TWO_PI * k / 16.0
        pts.append((5.4 * math.cos(a), 5.0 * math.sin(a), 2.4 - 1.7 * math.cos(a - 0.6)))
    mach = Vector((0.1, 0.0, 0.55))

    def aim(fr, pos, tan):
        d_m = (mach - pos).normalized()
        return pos + d_m.slerp(Vector((tan.x, tan.y, tan.z * 0.5)).normalized(), 0.3, d_m) * 10.0
    r = fpv_loop2(M, pts, 180, aim, lens=18, bank_k=0.6, max_bank=32.0, corner=0.2, laps=2, dir_sigma=2.5)
    return dict(what='The spin loop the way an FPV pilot flies it: two fast laps round the loader, diving to 0.7 m on one side and climbing to 4 m on the other, with the camera looking a third of the way ahead, so the loader rides off-centre on the inside of the turn and the whole picture is rolled into the lap.',
                recipe=[f'Closed path {r.path_length:.0f} m per lap, twice; {r.min_speed:.0f}-{r.peak_speed:.0f} m/s', 'View 30 % from the loader toward the direction of travel',
                        f'Natural bank up to {r.max_bank:.0f} deg; 18 mm, 180 frames'],
                _names=FPV_NAMES)


# =============================================================================== A38: cut loops, 90 and 180 frames
def cut_loop(M, setups, strength=2, pans=None):
    return R10.whip_cuts(M, setups, strength=strength, pans=pans, lens0=setups[0][6])


CUT90_KX = [(1, 30, (160, 70), (12, 12), (8.2, 8.2), (0.0, 1.2), 24, (14, 3)),
            (31, 60, (50, -40), (42, 20), (10.0, 7.4), (0.6, 0.9), 20, (10, 2)),
            (61, 90, (-20, -110), (5, 5), (5.8, 5.8), (0.4, 0.9), 18, (16, 4))]


@shot('A38-4', 'Cut Loop, Three', 'KX033', 'A38', 'Three whip-through set-ups in 90 frames, all sweeping the same way; the last whips into the first, so it loops.', mb_pos='START', batch='A38a')
def A38_4(M):
    cut_loop(M, CUT90_KX)
    return dict(what='A38-3 in 90 frames: three set-ups of 30 frames, each on an Inverse S (whips in, slows on its angle, whips out), all sweeping round the same way at the same speed, so every cut, including the loop point, lands mid-whip.',
                recipe=['Set-ups: whip round the back, a dive from above, a low whip across the bucket', 'Inverse S 2 on orbit, elevation and distance; lens 24 / 20 / 18 mm',
                        'Shutter Position Start; each set-up still moving on its last frame'],
                _names=BANK)


@shot('A38-5', 'Cut Loop, Three, Loader', 'SCL1000', 'A38', 'The 90-frame cut loop on the loader, mixing orbit and crane whips.', mb_pos='START', batch='A38a')
def A38_5(M):
    cut_loop(M, [(1, 30, (150, 60), (10, 10), (5.0, 5.0), (0.1, 0.55), 22, (14, 3)),
                 (31, 60, (40, -50), (50, 22), (6.2, 4.4), (0.4, 0.5), 18, (10, 2)),
                 (61, 90, (-30, -120), (4, 4), (3.4, 3.4), (0.3, 0.5), 16, (16, 4))])
    return dict(what='The three-set-up cut loop on the loader: a whip round the back, a crane-and-whip from above, then a floor-level whip at 16 mm across the bucket, which whips straight into the first again.',
                recipe=['Inverse S 2 per set-up, all sweeping the same way', '3.4-6.2 m out; lens 22 / 18 / 16 mm', 'Shutter Position Start; loops'],
                _names=BANK)


@shot('A38-6', 'Cut Loop, Four Fast', 'JLG450AJ', 'A38', 'Four quicker set-ups (22-23 frames each) round the lift, a faster rhythm; loops.', mb_pos='START', batch='A38a')
def A38_6(M):
    cut_loop(M, [(1, 22, (170, 95), (14, 14), (10.5, 10.5), (0.0, 1.2), 24, (14, 3)),
                 (23, 45, (80, 5), (36, 18), (11.5, 9.0), (1.4, 1.0), 20, (10, 2)),
                 (46, 67, (-10, -85), (6, 6), (8.0, 8.0), (0.6, 1.0), 18, (16, 4)),
                 (68, 90, (-100, -175), (22, 12), (9.6, 9.6), (-1.0, 1.4), 24, (14, 3))])
    return dict(what='Four set-ups round the lift in 90 frames, a faster cutting rhythm: whip round the counterweight, dive onto the boom, low whip past the platform, high whip round the back, and into the first again.',
                recipe=['Four set-ups of 22-23 frames on Inverse S 2, each sweeping 75 deg the same way', 'Lens 24 / 20 / 18 / 24 mm', 'Shutter Position Start; loops'],
                _names=BANK)


@shot('A38-7', 'Cut Loop, Three, Whip Pans', 'KX033', 'A38', 'The three-set-up loop with harder whips (Inverse S 3) and a whip pan through every cut.', mb_pos='START', batch='A38a')
def A38_7(M):
    cut_loop(M, CUT90_KX, strength=3, pans=(28.0, 10.0))
    return dict(what='A38-4 with A38-2\'s energy: Inverse S 3 (4.4x average at the ends) and a whip pan into and out of every set-up, including across the loop point.',
                recipe=['Inverse S 3 on orbit, elevation and distance', 'Whip pan: in from 28 deg at 10 deg/frame, settles in 7 frames, whips out over the last 4', 'Shutter Position Start; loops'],
                _names={**BANK, ('CAM', 'rotation_euler', 1): ('Whip pan', 'deg')})


RUSH6_SCL = [(1, 30, (170, 70), (12, 12), (5.0, 5.0), (0.1, 0.55), 22, (14, 3)),
             (31, 60, (60, -20), (55, 26), (7.0, 4.4), (0.4, 0.5), 18, (10, 2)),
             (61, 90, (-10, -110), (4, 4), (3.4, 3.4), (0.3, 0.45), 16, (16, 4)),
             (91, 120, (260, 170), (24, 14), (5.4, 4.6), (-0.4, 0.6), 24, (14, 3)),
             (121, 150, (120, 25), (3, 3), (3.8, 3.8), (0.5, 0.4), 16, (18, 4)),
             (151, 180, (330, 240), (34, 20), (6.0, 5.0), (0.0, 0.55), 22, (14, 3))]


@shot('A38-8', 'Cut Loop, Six, Loader', 'SCL1000', 'A38', 'A38-3 on the loader: six whip-through set-ups in 180 frames; loops.', mb_pos='START', frames=180, batch='A38b')
def A38_8(M):
    cut_loop(M, RUSH6_SCL)
    return dict(what='The six-set-up rush from A38-3 rebuilt round the loader: whip round the back, dive, floor-level whip across the bucket, rear three-quarter, a second floor whip at 16 mm, high whip, and back into the first.',
                recipe=['Six set-ups of 30 frames on Inverse S 2, all sweeping the same way', '3.4-7 m out; lens 16-24 mm', 'Shutter Position Start; 180 frames, loops'],
                _names=BANK)


@shot('A38-9', 'Cut Loop, Six, Lift', 'JLG450AJ', 'A38', 'Six whip-through set-ups round the lift in 180 frames; loops.', mb_pos='START', frames=180, batch='A38b')
def A38_9(M):
    cut_loop(M, [(1, 30, (175, 80), (14, 14), (10.5, 10.5), (0.0, 1.2), 24, (14, 3)),
                 (31, 60, (70, -20), (48, 24), (13.0, 9.0), (1.2, 1.0), 20, (10, 2)),
                 (61, 90, (-15, -105), (5, 5), (8.2, 8.2), (0.8, 1.0), 18, (16, 4)),
                 (91, 120, (255, 165), (26, 14), (11.0, 9.4), (-1.2, 1.4), 24, (14, 3)),
                 (121, 150, (125, 35), (4, 4), (8.6, 8.6), (1.6, 0.8), 18, (18, 4)),
                 (151, 180, (335, 245), (36, 20), (12.0, 10.0), (0.0, 1.2), 22, (14, 3))])
    return dict(what='The six-set-up cut loop round the lift: back, boom dive, low past the platform, rear three-quarter, floor whip past the wheels, high whip, and round into the first again.',
                recipe=['Six set-ups of 30 frames on Inverse S 2', '8-13 m out; lens 18-24 mm', 'Shutter Position Start; 180 frames, loops'],
                _names=BANK)


@shot('A38-10', 'Cut Loop, Nine Quick', 'KX033', 'A38', 'Nine set-ups of 20 frames in 180: a quicker cutting rhythm all the way round; loops.', mb_pos='START', frames=180, batch='A38b')
def A38_10(M):
    looks = [((160, 95), (12, 12), (8.2, 8.2), (0.0, 1.2), 24), ((80, 15), (40, 22), (9.6, 7.6), (0.6, 0.9), 20),
             ((0, -65), (5, 5), (5.8, 5.8), (0.6, 0.9), 18), ((-80, -145), (24, 14), (8.6, 7.6), (-0.4, 1.2), 24),
             ((210, 145), (3, 3), (6.2, 6.2), (0.0, 0.6), 16), ((130, 65), (55, 30), (10.0, 8.0), (0.0, 1.0), 20),
             ((50, -15), (10, 10), (6.6, 6.6), (1.0, 0.8), 18), ((-30, -95), (30, 18), (9.0, 8.0), (0.0, 1.4), 24),
             ((250, 185), (6, 6), (6.0, 6.0), (-0.8, 1.0), 18)]
    setups = [(1 + 20 * i, 20 * (i + 1), a, e, d, t, ln, (12, 3)) for i, (a, e, d, t, ln) in enumerate(looks)]
    cut_loop(M, setups)
    return dict(what='Nine shorter set-ups of 20 frames, each a 65 deg whip on an Inverse S, all the same way round, mixing low, high and diving angles and lenses, so it cuts on almost every beat and loops.',
                recipe=['Nine set-ups of 20 frames on Inverse S 2', 'Lens 16-24 mm per set-up', 'Shutter Position Start; 180 frames, loops'],
                _names=BANK)


@shot('A38-11', 'Cut Loop, Six, Whip Pans', 'KX033', 'A38', 'A38-3 with Inverse S 3 and a whip pan through every cut, including the loop point.', mb_pos='START', frames=180, batch='A38b')
def A38_11(M):
    cut_loop(M, R10.RUSH6, strength=3, pans=(28.0, 10.0))
    return dict(what='Your favourite cut loop pushed harder: the same six set-ups as A38-3, but on Inverse S 3 and with a whip pan out of every set-up and into the next, so each cut is buried in a whip.',
                recipe=['A38-3\'s six set-ups on Inverse S 3', 'Whip pan at every cut (A38-2 style)', 'Shutter Position Start; 180 frames, loops'],
                _names={**BANK, ('CAM', 'rotation_euler', 1): ('Whip pan', 'deg')})


# =============================================================================== A39: snap variations, and the punch loop at 270
def punch_lens(snaps, f_end, l0=20.0, l1=31.0, back=0.5, hit=7, settle=22, end_drift=0.4):
    """A39-3's lens punch on every snap: l0 -> l1 over `hit` frames, easing back to l0 + back over `settle` frames;
    the last hold eases all the way back so the lens is l0 again on f_end (loops)."""
    ks = [K(1, l0, vel=0)]
    for s0, s1 in snaps:
        ks += [K(s0, l0, vel=0, out=0.35), K(s0 + hit, l1, vel=0, inn=0.3, out=0.4)]
        if s0 + hit + settle < f_end - 3:
            ks.append(K(s0 + hit + settle, l0 + back, vel=0, inn=0.5, out=0.4))
    ks.append(K(f_end, l0, vel=0, inn=0.5))
    out, last = [], -1e9
    for k in sorted(ks, key=lambda k: k.f):
        if k.f > last + 0.5:
            out.append(k)
            last = k.f
    return out


@shot('A39-5', 'Snap Orbit, Loader Loop', 'SCL1000', 'A39', 'Four snaps make one turn round the loader, stepping between low and high on each snap; loops.', batch='A39a')
def A39_5(M):
    snaps, drift = [(6, 14), (28, 36), (51, 59), (73, 81)], 0.25
    step = (360.0 - drift * (90 - 32)) / 4
    r = SL.orbit_rig(M, az=20, dist=5.0, height=0.8, target=(0.1, 0, 0.55), lens=22, shake=True)
    SL.anim(r.orbit, 'rotation_euler', 2, R10.snap_keys(20.0, snaps, step, drift, 91))
    SL.anim(r.mover, 'location', 2, R10.stepped([0.8, 2.4, 0.8, 2.4, 0.8], snaps, 91), deg=False)
    SL.anim(r.mover, 'location', 0, R10.stepped([5.0, 4.2, 5.0, 4.2, 5.0], snaps, 91), deg=False)
    SL.anim(r.cam, 'rotation_euler', 2, R10.snap_bank(snaps, 91))
    return dict(what='A39-1 on the loader with a height jump: four snaps make exactly one turn, and every snap also throws the camera between 0.8 m and 2.4 m and in and out a little, so the holds alternate low-wide and high-close. It lands back on frame 1.',
                recipe=[f'Snaps f6-14, f28-36, f51-59, f73-81 of {step:.1f} deg, drift 0.25 deg/frame between; keyed to f91 = f1 + 360',
                        'Height 0.8 / 2.4 m and distance 5.0 / 4.2 m alternating with the snaps', '10 deg lean on each snap; 22 mm'],
                _names=BANK)


@shot('A39-6', 'Snap Orbit, Three Big Snaps', 'KX033', 'A39', 'Three big 113 deg snaps round the excavator, each with a lens punch that eases back; loops.', batch='A39a')
def A39_6(M):
    snaps, drift = [(8, 17), (38, 47), (68, 77)], 0.3
    step = (360.0 - drift * (90 - 27)) / 3
    r = SL.orbit_rig(M, az=200, dist=8.6, height=1.2, target=(0, 0, 1.1), lens=22, shake=True)
    SL.anim(r.orbit, 'rotation_euler', 2, R10.snap_keys(200.0, snaps, step, drift, 91))
    SL.anim(r.cam.data, 'lens', 0, punch_lens(snaps, 91, 22.0, 32.0, back=0.0), deg=False)
    SL.anim(r.cam, 'rotation_euler', 2, R10.snap_bank(snaps, 91, lean=-12.0))
    return dict(what='Three bigger snaps that make one full turn round the excavator, each landing with a lens punch from 22 to 32 mm that eases back out through the hold, so every new angle arrives with a jolt of zoom.',
                recipe=[f'Snaps f8-17, f38-47, f68-77 of {step:.1f} deg, drift 0.3 deg/frame; keyed to f91 = f1 + 360', 'Lens 22 -> 32 mm in 7 frames on each snap, back to 22 over the next 22', '8.6 m out, 1.2 m up; 12 deg lean on each snap'],
                _names=BANK)


@shot('A39-7', 'Snap Orbit, Eight Snaps', 'JLG450AJ', 'A39', '180 frames: eight 43 deg snaps make one turn round the lift, pushing in and out alternately; loops.', frames=180, batch='A39a')
def A39_7(M):
    snaps = [(6 + 22.5 * k, 13 + 22.5 * k) for k in range(8)]
    snaps = [(round(a), round(b)) for a, b in snaps]
    drift = 0.2
    step = (360.0 - drift * (180 - sum(b - a for a, b in snaps))) / 8
    r = SL.orbit_rig(M, az=10, dist=9.0, height=1.4, target=(0.4, 0, 1.0), lens=26, shake=True)
    SL.anim(r.orbit, 'rotation_euler', 2, R10.snap_keys(10.0, snaps, step, drift, 181))
    SL.anim(r.mover, 'location', 0, R10.stepped([9.0, 7.6] * 4 + [9.0], snaps, 181), deg=False)
    SL.anim(r.cam, 'rotation_euler', 2, R10.snap_bank(snaps, 181, lean=-9.0))
    return dict(what='A snap orbit at a quicker beat: eight snaps of about 43 deg round the lift in 180 frames, every other one pushing in 1.4 m, so it alternates wide and close and lands back on frame 1 after one turn.',
                recipe=[f'Eight snaps every 22-23 frames of {step:.1f} deg, drift 0.2 deg/frame; keyed to f181 = f1 + 360', 'Distance 9.0 / 7.6 m alternating', '9 deg lean on each snap; 26 mm, 180 frames'],
                _names=BANK)


@shot('A39-8', 'Snap Orbit, Crane Steps', 'SCL1000', 'A39', '180 frames: six snaps round the loader that also jump between low and top-down-ish angles; loops.', frames=180, batch='A39a')
def A39_8(M):
    snaps, drift = [(8, 16), (38, 46), (68, 76), (98, 106), (128, 136), (158, 166)], 0.2
    step = (360.0 - drift * (180 - 48)) / 6
    t = (0.1, 0.0, 0.5)
    r = SL.orbit_rig(M, az=30, dist=5.4, target=t, lens=22, elev=8, shake=True)
    SL.anim(r.orbit, 'rotation_euler', 2, R10.snap_keys(30.0, snaps, step, drift, 181))
    SL.anim(r.elev, 'rotation_euler', 1, R10.stepped([8.0, 52.0, 8.0, 52.0, 8.0, 52.0, 8.0], snaps, 181))
    SL.anim(r.mover, 'location', 0, R10.stepped([-5.4, -6.4, -5.4, -6.4, -5.4, -6.4, -5.4], snaps, 181), deg=False)
    SL.anim(r.cam, 'rotation_euler', 2, R10.snap_bank(snaps, 181))
    return dict(what='Six snaps round the loader that also crane: every snap throws the camera between a low 8 deg angle and a steep 52 deg look down, so the holds alternate ground level and high three-quarter, and after one turn it is back on frame 1.',
                recipe=[f'Six snaps of {step:.1f} deg every 30 frames, drift 0.2 deg/frame; keyed to f181 = f1 + 360', 'Elevation 8 / 52 deg and distance 5.4 / 6.4 m alternating with the snaps', '22 mm, 180 frames'],
                _names=BANK)


def punch_loop(M, n, nsnap, laps, az0, dist, height, target, l0, l1, snap_len=8, drift=0.2, dist_steps=None, h_steps=None, lean=-10.0):
    """Snaps with a lens punch on each, `laps` full turns in n frames, everything back to its start on f(n+1)."""
    gap = n / float(nsnap)
    snaps = [(int(round(4 + gap * k)), int(round(4 + gap * k)) + snap_len) for k in range(nsnap)]
    step = (360.0 * laps - drift * (n - nsnap * snap_len)) / nsnap
    r = SL.orbit_rig(M, az=az0, dist=dist, height=height, target=target, lens=l0, shake=True)
    SL.anim(r.orbit, 'rotation_euler', 2, R10.snap_keys(az0, snaps, step, drift, n + 1))
    SL.anim(r.cam.data, 'lens', 0, punch_lens(snaps, n + 1, l0, l1, back=0.0, hit=7, settle=min(22, int(gap) - 9)), deg=False)
    if dist_steps:
        SL.anim(r.mover, 'location', 0, R10.stepped(dist_steps, snaps, n + 1), deg=False)
    if h_steps:
        SL.anim(r.mover, 'location', 2, R10.stepped(h_steps, snaps, n + 1), deg=False)
    SL.anim(r.cam, 'rotation_euler', 2, R10.snap_bank(snaps, n + 1, lean=lean))
    return r, snaps, step


# =============================================================================== per-frame keyed orbit moves, with cuts
def inv_s(t, a=0.7):
    """0 -> 1 over t in 0..1, fast at both ends (1 + a) and slow in the middle (1 - a): a smooth Inverse S."""
    return t + a * math.sin(TWO_PI * t) / TWO_PI


def key_orbit_frames(r, n, state, cuts=(), lean_path=None, lens_obj=True):
    """Key an orbit rig on every frame from state(f) -> dict(az, dist, h, lean, lens). Frames listed in `cuts` start a
    new set-up: the frame before keeps moving to f + 0.5 (an extra key) and then holds (Constant), so with Shutter
    Position Start both sides of a cut are motion-blurred and nothing sweeps across the cut."""
    chans = {'az': (r.orbit, 'rotation_euler', 2, True), 'dist': (r.mover, 'location', 0, False), 'h': (r.mover, 'location', 2, False),
             'lean': (r.cam, 'rotation_euler', 2, True), 'lens': (r.cam.data, 'lens', 0, False)}
    keys = {k: [] for k in chans}
    cutset = set(cuts)
    for f in range(0, n + 2):
        st = state(f)
        for k in chans:
            if k in st:
                keys[k].append(K(f, st[k], interp='LINEAR'))
        if (f + 1) in cutset and 1 <= f <= n:
            nxt = state(f + 0.5)
            for k in chans:
                if k in nxt:
                    keys[k].append(K(f + 0.5, nxt[k], interp='CONSTANT'))
    for k, (obj, path, idx, deg) in chans.items():
        if keys[k]:
            SL.anim(obj, path, idx, keys[k], deg=deg)
    return r


def seg_of(f, bounds):
    """(index, local t 0..1, frames in segment) for frame f (may be fractional) given segment start frames + end."""
    for i in range(len(bounds) - 1):
        if bounds[i] <= f < bounds[i + 1] or (i == len(bounds) - 2 and f >= bounds[i]):
            L = bounds[i + 1] - bounds[i]
            return i, (f - bounds[i]) / float(L), L
    L = bounds[1] - bounds[0]
    return 0, (f - bounds[0]) / float(L), L


# =============================================================================== A45: push-pasts at 180 frames
def push_past(M, pts, aims, n=180, lens=14.0, pkeys=None, sigma=7.0):
    """Free camera on a smooth path, the target sliding through `aims` (fraction, point) as it goes."""
    r = SL.free_camera(M, lens=lens, target=aims[0][1])
    r.cam.parent = r.base
    A = A_(n)
    p = SL.progress(pkeys or [K(1, 0.0, vout=0.35 * A, out=0.45), K(n, 1.0, vin=0.3 * A, inn=0.45)])
    path = R9.SmoothPath(pts)
    av = [(fr, Vector(q)) for fr, q in aims]

    def aim(fr):
        if fr <= av[0][0]:
            return tuple(av[0][1])
        for (f0, q0), (f1, q1) in zip(av, av[1:]):
            if fr <= f1:
                return tuple(q0.lerp(q1, sstep(f0, f1, fr)))
        return tuple(av[-1][1])
    # view direction smoothed over about a third of a second, so the turn never snaps when the aim point is close
    fr_list = R9.fracs(p, 1, n)
    pos = [path.at(fr) for _, fr in fr_list]
    dirs = [(Vector(aim(fr)) - q).normalized() for (_, fr), q in zip(fr_list, pos)]
    dirs = [d.normalized() for d in R9.gauss(dirs, sigma)]
    for i in range(3):
        SL.anim(r.cam, 'location', i, [K(f, q[i], interp='LINEAR') for (f, _), q in zip(fr_list, pos)], deg=False)
        SL.anim(r.target, 'location', i, [K(f, (q + d * 4.0)[i], interp='LINEAR') for (f, _), q, d in zip(fr_list, pos, dirs)], deg=False)
    return r, path


@shot('A45-3', 'Push Past, Bucket to Back', 'SCL1000', 'A45', '180 frames: past the bucket corner, down the whole side at half a metre and round the back, looking back along it.', frames=180, batch='A45')
def A45_3(M):
    r, path = push_past(M, [(6.0, 2.6, 0.9), (4.2, 1.9, 0.75), (2.8, 1.15, 0.6), (1.6, 0.9, 0.55), (0.6, 1.0, 0.65), (-0.6, 1.05, 0.72),
                            (-1.8, 1.1, 0.82), (-3.0, 1.5, 0.95), (-4.4, 0.8, 1.1), (-4.9, -0.7, 1.3), (-4.2, -2.3, 1.5), (-2.8, -3.3, 1.7)],
                        [(0.0, (1.0, 0.2, 0.3)), (0.28, (1.0, 0.0, 0.3)), (0.55, (-1.4, 0.0, 0.7)), (0.72, (-1.2, 0.0, 0.7)), (1.0, (0.3, 0.0, 0.6))])
    return dict(what='A45-2 stretched into a full fly-by: the 14 mm lens skims past the bucket corner, keeps going down the whole side of the loader half a metre off the tracks, then curls round the back and turns to look forward along it as it leaves.',
                recipe=[f'Smooth {path.total:.1f} m path at 0.55-1.5 m up, 0.4-0.55 m outside the bucket and tracks', 'Aim: bucket -> cab -> rear -> the whole loader', '14 mm; 180 frames, still moving at the end'])


@shot('A45-4', 'Push Past, Arm and Over', 'KX033', 'A45', '180 frames: past the bucket, up the arm and boom, over the cab roof and down the other side.', frames=180, batch='A45')
def A45_4(M):
    r, path = push_past(M, [(6.2, -2.8, 0.9), (4.0, -1.5, 0.75), (2.6, -1.05, 0.65), (1.2, -1.25, 0.85), (0.0, -1.6, 1.3), (-0.9, -1.8, 2.3),
                            (-1.6, -1.7, 3.4), (-2.0, -0.8, 4.3), (-1.6, 0.8, 4.7), (-0.4, 1.9, 4.3), (1.6, 2.6, 3.3), (3.6, 2.6, 2.4)],
                        [(0.0, (1.6, -0.2, 0.3)), (0.2, (1.4, -0.2, 0.4)), (0.5, (-0.2, -0.3, 2.3)), (0.62, (1.4, -0.3, 2.0)), (0.78, (1.4, -0.2, 1.4)), (1.0, (0.3, 0.0, 1.2))])
    return dict(what='The push-past turned into a climb: it skims past the bucket like A45-1, then rides up beside the arm and boom, rises past the side of the cab, crosses over the roof and comes down the other side, turning to look back at the front of the excavator.',
                recipe=[f'Smooth {path.total:.1f} m path, 0.6 m outside the bucket, 1 m off the cab side, 1.5 m over the roof', 'Aim: bucket -> boom -> forward over the arm from the roof -> the front', '14 mm; 180 frames'])


@shot('A45-5', 'Push Past, Platform to Logo', 'JLG450AJ', 'A45', '180 frames: past the platform rail, along the jib and the JLG logo on the counterweight, round the back.', frames=180, batch='A45')
def A45_5(M):
    r, path = push_past(M, [(7.5, 3.2, 1.4), (5.2, 1.95, 1.2), (3.6, 1.5, 1.1), (2.2, 1.45, 1.25), (0.8, 1.5, 1.55), (-0.6, 1.65, 1.75),
                            (-1.8, 1.75, 1.85), (-3.4, 2.0, 1.9), (-5.0, 1.2, 2.0), (-5.6, -0.6, 2.1), (-4.8, -2.4, 2.3), (-3.2, -3.4, 2.5)],
                        [(0.0, (2.7, 0.3, 1.0)), (0.22, (2.6, 0.2, 1.0)), (0.42, (0.6, 0.0, 1.2)), (0.6, (-2.0, 0.8, 1.5)), (0.74, (-2.4, 0.0, 1.3)), (1.0, (0.2, 0.0, 1.1))])
    return dict(what='The push-past on the lift: the lens skims the corner of the platform rail, rides along the jib and riser, slides past the JLG logo on the side of the counterweight, then curls round the back of the lift and looks forward along it.',
                recipe=[f'Smooth {path.total:.1f} m path, 0.55 m outside the platform, 0.75 m off the counterweight', 'Aim: platform -> jib -> JLG logo -> rear -> whole lift', '14 mm; 180 frames'])


@shot('A45-6', 'Push Past, Slalom', 'SCL1000', 'A45', '180 frames: past one bucket corner, across the teeth, past the other corner and down the far side.', frames=180, batch='A45')
def A45_6(M):
    r, path = push_past(M, [(6.8, 2.6, 0.8), (3.8, 1.45, 0.62), (2.6, 1.05, 0.56), (2.9, -0.1, 0.56), (2.4, -1.05, 0.56), (1.0, -1.1, 0.62),
                            (-0.4, -1.1, 0.7), (-1.8, -1.12, 0.85), (-3.2, -1.6, 1.0), (-4.6, -0.8, 1.2), (-5.0, 0.8, 1.4)],
                        [(0.0, (1.1, 0.4, 0.25)), (0.22, (1.3, 0.2, 0.22)), (0.45, (1.0, -0.4, 0.3)), (0.62, (-1.2, -0.2, 0.8)), (0.76, (-1.6, 0.0, 0.7)), (1.0, (0.2, 0.0, 0.6))])
    return dict(what='A slalom round the bucket: the 14 mm lens skims past the left corner, swings across in front of the teeth, skims the right corner and runs down the far side, curling round the back at the end.',
                recipe=[f'Smooth {path.total:.1f} m path at 0.55-1.4 m, 0.6-0.9 m off the bucket', 'Aim: left corner -> teeth -> right corner -> side -> whole loader, the view smoothed so it never snaps', '14 mm; 180 frames'])


# =============================================================================== A48: front, back, left, right on Inverse S cuts
def yoyo_cuts(M, order, dc, df, hc, hf, target, lens=18.0, sweep=40.0, nseg=4, n=180, lean=(-10.0, -8.0)):
    """Each set-up is A48's yo-yo from one side: from the cut it blasts out, hovers far, dives in, hovers close and blasts
    out again into the next cut (distance on one sine cycle, in ratio space), while the orbit sweeps on an Inverse S.
    Every cut lands mid-blast at the same distance and speed, on the next side."""
    r = SL.orbit_rig(M, az=order[0], dist=dc, height=hc, target=target, lens=lens, shake=True)
    bounds = [1 + round(k * n / nseg) for k in range(nseg)] + [n + 1]

    def state(f):
        i, t, L = seg_of(f, bounds)
        u = 0.5 + 0.5 * math.sin(TWO_PI * t)
        return dict(az=order[i] - sweep / 2 + sweep * inv_s(t), dist=dc * (df / dc) ** u, h=hc * (hf / hc) ** u, lean=lean[0] + lean[1] * math.sin(TWO_PI * t))
    key_orbit_frames(r, n, state, cuts=bounds[1:-1])
    return r, bounds


@shot('A48-1', 'Yo-Yo Cuts, Four Sides', 'SCL1000', 'A48', 'The yo-yo from the front, left, back and right, cut together mid-blast on Inverse S whips; loops.', mb_pos='START', frames=180, batch='A48')
def A48_1(M):
    r, b = yoyo_cuts(M, [0.0, 90.0, 180.0, 270.0], 2.8, 13.0, 0.8, 6.5, (0.1, 0.0, 0.55))
    return dict(what='A48 cut up into four sides: from the front, the left, the back and the right, the drone blasts out to 13 m, hovers, dives back in to 2.8 m, hovers close and blasts out again, and every cut lands in the middle of a blast-out at the same distance and speed, so the next side carries the motion on. The orbit sweeps 40 deg on an Inverse S in each, and the last side cuts back into the first.',
                recipe=['Four set-ups of 45 frames: front, left, back, right', 'Distance 2.8 <-> 13 m and height 0.8 <-> 6.5 m on one sine cycle per set-up (ratio space); orbit sweeps 40 deg on an Inverse S',
                        'Every cut mid-blast-out; Shutter Position Start; 18 mm, 180 frames, loops'],
                _names=LEAN)


@shot('A48-2', 'Yo-Yo Cuts, Excavator', 'KX033', 'A48', 'The four-side yo-yo cuts on the excavator: front, back, left, right.', mb_pos='START', frames=180, batch='A48')
def A48_2(M):
    r, b = yoyo_cuts(M, [0.0, 180.0, 90.0, 270.0], 5.0, 17.0, 1.0, 8.0, (0.0, 0.0, 1.1))
    return dict(what='The yo-yo cuts on the excavator in the order front, back, left, right: each side blasts out to 17 m, hovers, dives back to 5 m, hovers and blasts out again into the cut.',
                recipe=['Four set-ups of 45 frames: front, back, left, right', 'Distance 5 <-> 17 m and height 1 <-> 8 m on one sine cycle per set-up', 'Shutter Position Start; 18 mm, 180 frames, loops'],
                _names=LEAN)


@shot('A48-3', 'Yo-Yo Cuts, Lift', 'JLG450AJ', 'A48', 'The four-side yo-yo cuts on the lift, with a wider sweep on each side.', mb_pos='START', frames=180, batch='A48')
def A48_3(M):
    r, b = yoyo_cuts(M, [10.0, 100.0, 190.0, 280.0], 6.0, 18.0, 1.0, 7.5, (0.4, 0.0, 1.0), sweep=60.0)
    return dict(what='The yo-yo cuts on the lift: front, left, back, right, each blasting out to 18 m and diving back to 6 m, with a 60 deg Inverse S sweep so each side also swings round.',
                recipe=['Four set-ups of 45 frames', 'Distance 6 <-> 18 m, height 1 <-> 7.5 m; orbit sweeps 60 deg per set-up', 'Shutter Position Start; 18 mm, 180 frames, loops'],
                _names=LEAN)


@shot('A48-4', 'Dronie Cuts', 'SCL1000', 'A48', 'Eight dronie blasts from eight sides, each cut at full speed back to close on the next side; loops.', mb_pos='START', frames=180, batch='A48')
def A48_4(M):
    n, nseg = 180, 8
    bounds = [1 + round(k * n / nseg) for k in range(nseg)] + [n + 1]
    dc, df = 2.6, 12.0
    r = SL.orbit_rig(M, az=0, dist=dc, height=0.7, target=(0.1, 0.0, 0.55), lens=18, shake=True)

    def state(f):
        i, t, L = seg_of(f, bounds)
        u = inv_s(t, 0.75)
        d = dc * (df / dc) ** u
        return dict(az=45.0 * i + 25.0 * t, dist=d, h=0.35 + 0.42 * d, lean=-8.0)
    key_orbit_frames(r, n, state, cuts=bounds[1:-1])
    return dict(what='A dronie that never ends: from each of eight sides in turn the drone blasts straight back and up from close on the loader to 12 m, fast off the mark, easing in the middle, fast again at the end, and cuts at full speed to close on the next side, 45 deg round. The outward motion carries through every cut, including the loop point.',
                recipe=['Eight set-ups of 22-23 frames, 45 deg apart, each drifting 25 deg', 'Distance 2.6 -> 12 m on an Inverse S in ratio space (fast at both ends), height rising with it',
                        'Shutter Position Start; 18 mm, 180 frames, loops'],
                _names=LEAN)


# =============================================================================== A50: more slingshot loops
def slingshot_loop(M, cycles, a0, sgn, wind, d0, d_wind, d_whip, h0, h_wind, h_whip, target, lens=28, bank=24.0, n=180, lens_punch=None):
    """A50's slingshot, generalised: each cycle winds back `wind` deg while pulling out and up, whips the rest of a turn
    while closing in low and banking, then drifts into the next wind-up; cycles x 360 deg in n frames, so it loops.
    sgn = -1 whips clockwise (as A50), +1 counter-clockwise."""
    L = n / float(cycles)
    fw, fe = 1 + 19.0 * L / 90.0, 1 + 49.0 * L / 90.0
    drift = 24.0 * L / 90.0
    whip = 360.0 + wind - drift                     # wind back, whip forward, drift on: a net turn of 360 deg per cycle
    r = SL.orbit_rig(M, az=a0, dist=d0, height=h0, target=target, lens=lens, shake=True)
    orb, dis, hei, bk, lk = [], [], [], [], []
    sc = L / 90.0
    for c in range(cycles):
        o = L * c
        a = a0 + sgn * 360.0 * c
        orb += [K(1 + o, a, vel=0, out=0.45), K(fw + o, a - sgn * wind, vel=0, inn=0.5, out=0.42),
                K(fe + o, a - sgn * wind + sgn * whip, vel=sgn * 1.2 / sc, inn=0.42, out=0.15)]
        dis += [K(1 + o, d0, vel=0.03 / sc, out=0.4), K(fw + o, d_wind, vel=0, inn=0.5, out=0.42), K(fe + o, d_whip, vel=-0.012 / sc, inn=0.42, out=0.3)]
        hei += [K(1 + o, h0, vel=0.01 / sc, out=0.4), K(fw + o, h_wind, vel=0, inn=0.5, out=0.42), K(fe + o, h_whip, vel=-0.003 / sc, inn=0.42, out=0.3)]
        bk += [K(1 + o, 0.0, vel=0), K(1 + o + 21 * sc, 0.0, vel=0, out=0.5), K(1 + o + 35 * sc, sgn * -bank, vel=0, inn=0.5, out=0.5), K(1 + o + 55 * sc, 0.0, vel=0, inn=0.5)]
        if lens_punch:
            l0, l1 = lens_punch
            lk += [K(1 + o, l0, vel=0), K(fe + o - 6 * sc, l0, vel=0, out=0.35), K(fe + o + 2 * sc, l1, vel=0, inn=0.3, out=0.4), K(fe + o + 26 * sc, l0 + 0.6, vel=0, inn=0.5)]
    orb.append(K(n + 1, a0 + sgn * 360.0 * cycles, vel=0, inn=0.6))
    dis.append(K(n + 1, d0, vel=0.03 / sc, inn=0.5))
    hei.append(K(n + 1, h0, vel=0.01 / sc, inn=0.5))
    bk.append(K(n + 1, 0.0, vel=0))
    SL.anim(r.orbit, 'rotation_euler', 2, orb)
    SL.anim(r.mover, 'location', 0, dis, deg=False)
    SL.anim(r.mover, 'location', 2, hei, deg=False)
    SL.anim(r.cam, 'rotation_euler', 2, bk)
    if lens_punch:
        lk.append(K(n + 1, lens_punch[0], vel=0))
        SL.anim(r.cam.data, 'lens', 0, lk, deg=False)
    return r, whip


@shot('A50-1', 'Slingshot Loop, Loader', 'SCL1000', 'A50', 'A50 on the loader: two slingshot whips, each winding up to 7 m and whipping a full turn at 3.2 m.', frames=180, batch='A50')
def A50_1(M):
    r, whip = slingshot_loop(M, 2, 30.0, -1, 16.0, 3.6, 7.0, 3.2, 0.8, 1.9, 0.6, (0.1, 0.0, 0.55), lens=24)
    return dict(what='The slingshot loop on the loader: it winds back 16 deg while pulling out to 7 m and up, then whips almost a full turn round at 3.2 m and 60 cm up, banking hard, brakes into a drift and winds up again. Two whips, then back to frame 1.',
                recipe=[f'Each 90-frame cycle: wind-up 16 deg back (f1-f20) out to 7 m, a {whip:.0f} deg whip (f20-f50) closing to 3.2 m, a drift into the next wind-up',
                        'Keyed to f181 = f1 - 720 deg with matching slopes; 24 deg bank on the whips', '24 mm, 180 frames'],
                _names=BANK)


@shot('A50-2', 'Slingshot Loop, Rise and Dive', 'JLG450AJ', 'A50', 'The slingshot with height: each wind-up rises to 5.5 m, each whip dives to 1 m.', frames=180, batch='A50')
def A50_2(M):
    r, whip = slingshot_loop(M, 2, 40.0, -1, 18.0, 9.0, 13.0, 7.6, 2.0, 5.5, 1.0, (0.4, 0.0, 1.0), lens=24, bank=26.0)
    return dict(what='The slingshot round the lift with a vertical throw: every wind-up climbs to 5.5 m and pulls out to 13 m, looking down on the lift, then the whip dives to 1 m and closes to 7.6 m, banking hard round the platform.',
                recipe=[f'Two 90-frame cycles: wind-up 18 deg (up to 5.5 m, out to 13 m), a {whip:.0f} deg whip down to 1 m at 7.6 m', '26 deg bank on the whips; loops', '24 mm, 180 frames'],
                _names=BANK)


@shot('A50-3', 'Slingshot Loop, Triple', 'KX033', 'A50', 'Three quicker slingshots in 180 frames: wind, whip, drift every 60 frames.', frames=180, batch='A50')
def A50_3(M):
    r, whip = slingshot_loop(M, 3, 40.0, -1, 14.0, 6.2, 9.6, 5.6, 1.2, 2.2, 1.0, (0.0, 0.0, 1.1), lens=28)
    return dict(what='Three slingshots in the same 180 frames, so the rhythm is quicker: wind up, whip a full turn, drift, three times round the excavator, and back to the start.',
                recipe=[f'Three 60-frame cycles: wind-up 14 deg (out to 9.6 m), a {whip:.0f} deg whip in about 20 frames (closing to 5.6 m), drift', '24 deg bank on the whips; loops', '28 mm, 180 frames'],
                _names=BANK)


@shot('A50-4', 'Slingshot Loop, Reverse Punch', 'KX033', 'A50', 'The slingshot the other way round, with a lens punch as each whip lands.', frames=180, batch='A50')
def A50_4(M):
    r, whip = slingshot_loop(M, 2, 140.0, 1, 16.0, 6.2, 10.5, 5.6, 1.2, 2.5, 1.0, (0.0, 0.0, 1.1), lens=24, lens_punch=(24.0, 34.0))
    return dict(what='The slingshot whipping counter-clockwise, and as each whip brakes the lens punches in from 24 to 34 mm and eases back through the drift, so every landing hits like A39-3\'s punch.',
                recipe=[f'Two 90-frame cycles, counter-clockwise: wind-up 16 deg, a {whip:.0f} deg whip, drift', 'Lens 24 -> 34 mm in 8 frames as the whip lands, easing back over 24', '24 deg bank; loops; 180 frames'],
                _names=BANK)


# =============================================================================== A53: the light chase, more of it
def pulse(x, rise=3.0, fade=26.0):
    if -rise <= x <= 0.0:
        u = (x + rise) / rise
        return u * u * (3 - 2 * u)
    if 0.0 < x <= fade:
        return (1.0 - x / fade) ** 1.6
    return 0.0


def crossings(az_by_frame, n, phi, cuts=()):
    """Fractional frames where the camera azimuth passes the angle phi (continuous moves only, not across cuts)."""
    out = []
    cutset = set(cuts)
    for f in range(1, n + 1):
        g = f + 1
        if g in cutset:
            continue
        a, b = az_by_frame[f], az_by_frame[g]
        da = b - a
        if abs(da) < 1e-9:
            continue
        off = (phi - a) % 360.0 if da > 0 else (a - phi) % 360.0
        if off <= abs(da):
            out.append(f + off / abs(da))
    return out


def chase_lamps(M, lamps, az_by_frame, n, E=160.0, rise=3.0, fade=26.0, cuts=(), cut_flash=20.0, weight=None, color=(1.0, 0.86, 0.7)):
    """Light-only floor lamps (x, y, z) that flare as the camera passes their azimuth and fade behind it (A53's comet).
    Pulses wrap round the loop; at each cut the lamps within cut_flash deg of the new camera angle flash on."""
    for i, (x, y, z) in enumerate(lamps):
        phi = math.degrees(math.atan2(y, x))
        hits = [(h, rise) for h in crossings(az_by_frame, n, phi, cuts)]
        for c in list(cuts) + ([1] if cuts else []):
            if abs(((az_by_frame[c] - phi) + 180.0) % 360.0 - 180.0) <= cut_flash:
                hits.append((c, 0.01))                  # flash: full on at the cut frame itself
        hits = [(h + s, rr) for h, rr in hits for s in (-n, 0, n)]
        L = R7.point_light(f'L_Chase{i}', (0, 0, 0), None, 0.0, radius=0.1, color=color)
        L.location = M.to_world((x, y, z))
        ks = []
        for f in range(1, n + 2):
            e = max([pulse(f - h, rr, fade) for h, rr in hits] or [0.0])
            if weight:
                e *= weight(i, f)
            ks.append(K(f, E * e, interp='LINEAR'))
        SL.anim(L.data, 'energy', 0, ks, deg=False)


def ring(n, rad, z=0.12, a0=0.0, sx=1.0, sy=1.0):
    return [(rad * sx * math.cos(math.radians(a0 + k * 360.0 / n)), rad * sy * math.sin(math.radians(a0 + k * 360.0 / n)), z) for k in range(n)]


def chase_orbit(M, n, az_fn, dist_fn, h_fn, lean_fn, target, lens=20):
    """Orbit rig keyed on every frame from functions of the loop time p = (f - 1) / n (periodic, so it loops)."""
    R6.dark_world()
    R6.stage_off()
    r = SL.orbit_rig(M, az=az_fn(0.0), dist=dist_fn(0.0), height=h_fn(0.0), target=target, lens=lens, shake=True)
    key_orbit_frames(r, n, lambda f: dict(az=az_fn((f - 1) / n), dist=dist_fn((f - 1) / n), h=h_fn((f - 1) / n), lean=lean_fn((f - 1) / n)))
    return r, {f: az_fn((f - 1) / n) for f in range(0, n + 2)}


@shot('A53-1', 'Light Chase, Excavator', 'KX033', 'A53', 'A53 round the excavator: two fast laps, a ring of floor lights flaring as the drone passes and fading behind.', frames=180, batch='A53a')
def A53_1(M):
    r, az = chase_orbit(M, 180, lambda p: 720.0 * p, lambda p: 6.2, lambda p: 1.3 + 0.4 * math.sin(4 * math.pi * p), lambda p: -12.0, (0.0, 0.0, 1.0))
    chase_lamps(M, ring(14, 3.6), az, 180, E=190.0)
    return dict(what='Your favourite, on the excavator: two fast laps in the dark, 6.2 m out, and a ring of fourteen light-only floor lamps that flare up just as the drone reaches each one and fade over a second behind it, a comet of light chasing round with the camera.',
                recipe=['Orbit 0 -> 720 deg Linear to f181 = f1, height 0.9-1.7 m on two cycles, 12 deg lean',
                        'Fourteen warm floor lamps on a 3.6 m circle: each rises in 3 frames as the camera passes and fades over about a second; keyed from the camera angle, wrapping round the loop',
                        '20 mm, 180 frames, loops'],
                _names=LEAN)


@shot('A53-2', 'Light Chase, Lift Oval', 'JLG450AJ', 'A53', 'The light chase on an oval round the lift, flown as a drone; the lamps follow the drone round.', frames=180, batch='A53a')
def A53_2(M):
    R6.dark_world()
    R6.stage_off()
    pts = [(9.0 * math.cos(a), 5.6 * math.sin(a), 1.5 + 0.5 * math.sin(2 * a)) for a in [TWO_PI * k / 16 for k in range(16)]]
    r = fpv_loop2(M, pts, 180, lambda fr, pos, tan: (0.4, 0.0, 0.9), lens=20, bank_k=0.45, max_bank=26.0, corner=0.4, laps=2)
    az = {f: math.degrees(math.atan2(r.pos_at[f].y, r.pos_at[f].x)) for f in range(1, 181)}
    az[0], az[181] = az[180], az[1]
    for f in range(1, 182):                    # unwrap so crossings see a continuous angle
        if f > 1:
            while az[f] - az[f - 1] > 180:
                az[f] -= 360
            while az[f] - az[f - 1] < -180:
                az[f] += 360
    chase_lamps(M, ring(16, 1.0, sx=4.6, sy=2.2), az, 180, E=170.0)
    return dict(what='The light chase stretched round the lift: the drone flies two laps of an oval, faster down the sides and easing round the ends, and sixteen floor lamps laid out on an oval round the lift flare as it passes each one.',
                recipe=[f'Closed oval path {r.path_length:.0f} m per lap, flown twice; {r.min_speed:.0f}-{r.peak_speed:.0f} m/s; natural bank', 'Sixteen warm floor lamps on a 9.2 x 4.4 m oval, triggered by the drone\'s angle',
                        '20 mm, 180 frames, loops'],
                _names=FPV_NAMES)


@shot('A53-3', 'Light Chase, Head-On', 'SCL1000', 'A53', 'The comet runs the other way: the lights race round against the drone and sweep past it four times a lap.', frames=180, batch='A53a')
def A53_3(M):
    r, az = chase_orbit(M, 180, lambda p: 720.0 * p, lambda p: 4.4, lambda p: 1.2 + 0.35 * math.sin(4 * math.pi * p), lambda p: -12.0, (0.1, 0.0, 0.55))
    comet = {f: 180.0 - 1440.0 * (f - 1) / 180.0 for f in range(0, 182)}
    chase_lamps(M, ring(12, 2.5), comet, 180, E=170.0, fade=20.0)
    return dict(what='A53 with the comet reversed: the drone circles the loader as before, but the trail of light races round the other way, four laps to the camera\'s two, so it rushes head-on at the camera and past it again and again.',
                recipe=['Orbit 0 -> 720 deg Linear to f181 = f1, 4.4 m out', 'Twelve floor lamps on a 2.5 m circle, lit by a comet running -1440 deg (four laps backwards); each rises in 3 frames, fades over 20',
                        '20 mm, 180 frames, loops'],
                _names=LEAN)


@shot('A53-4', 'Light Chase, Two Rings', 'SCL1000', 'A53', 'A floor ring and a floating ring at 2.4 m: the high ring chases the drone when it is high, the floor ring when it is low.', frames=180, batch='A53a')
def A53_4(M):
    hfn = lambda p: 1.5 - 1.0 * math.cos(4 * math.pi * p)
    r, az = chase_orbit(M, 180, lambda p: 720.0 * p, lambda p: 4.8, hfn, lambda p: -12.0 + 4.0 * math.sin(4 * math.pi * p), (0.1, 0.0, 0.6))
    lamps = ring(12, 2.5) + ring(12, 2.2, z=2.4, a0=15.0)
    hi = lambda f: sstep(1.0, 2.2, hfn((f - 1) / 180.0))
    chase_lamps(M, lamps, az, 180, E=170.0, weight=lambda i, f: (1.0 - hi(f)) if i < 12 else 0.4 + 0.6 * hi(f))
    return dict(what='The light chase in two layers: a ring of lamps on the floor and a second ring floating at 2.4 m. The drone bobs between 0.5 m and 2.5 m twice a lap, and the comet climbs with it, chasing round the floating ring when the drone is high and dropping to the floor ring when it is low.',
                recipe=['Orbit 0 -> 720 deg Linear to f181 = f1, 4.8 m out, height 0.5-2.5 m on two cycles', 'Floor ring (2.5 m) and floating ring (2.2 m, 2.4 m up), lit by the camera angle and weighted by the drone\'s height',
                        '20 mm, 180 frames, loops'],
                _names=LEAN)


def quarters(p, laps=2, a=0.7, a0=0.0):
    """Orbit angle for `laps` laps with an Inverse S on every quarter turn: fast at the quarter marks, slow between."""
    q = 4 * laps
    return a0 + 90.0 * q * p + 90.0 * a * math.sin(TWO_PI * q * p) / TWO_PI


@shot('A53-5', 'Light Chase, Inverse S', 'SCL1000', 'A53', 'The chase orbit whipping each quarter turn on an Inverse S; the comet speeds up and slows with it.', frames=180, batch='A53b')
def A53_5(M):
    r, az = chase_orbit(M, 180, lambda p: quarters(p, a0=0.0), lambda p: 4.4, lambda p: 1.2 + 0.3 * math.sin(4 * math.pi * p), lambda p: -12.0, (0.1, 0.0, 0.55))
    chase_lamps(M, ring(12, 2.5), az, 180, E=170.0)
    return dict(what='A53 with Inverse S motion: the orbit whips through each side of the loader and slows right down on every three-quarter view, eight times in two laps, and the lamps flare as it passes, so the comet bunches up on the slow corners and streaks out on the whips.',
                recipe=['Orbit 720 deg on eight Inverse S quarter turns (1.7x average at the sides, 0.3x on the three-quarter views), keyed per frame, loops',
                        'Twelve floor lamps on a 2.5 m circle triggered by the camera angle', '20 mm, 180 frames'],
                _names=LEAN)


def chase_cuts(M, n, setups, lamps, target, E=170.0, lens=20):
    """Whip-cut set-ups (az0, az1, dist, height, lens) on an orbit rig, each sweep an Inverse S; lamps flare as the
    camera whips past them and flash on at each cut where the new angle lands."""
    R6.dark_world()
    R6.stage_off()
    ns = len(setups)
    bounds = [1 + round(k * n / ns) for k in range(ns)] + [n + 1]
    r = SL.orbit_rig(M, az=setups[0][0], dist=setups[0][2], height=setups[0][3], target=target, lens=setups[0][4], shake=True)

    def state(f):
        i, t, L = seg_of(f, bounds)
        a0, a1, d, h, ln = setups[i]
        return dict(az=a0 + (a1 - a0) * inv_s(t, 0.72), dist=d, h=h, lean=-11.0, lens=ln)
    key_orbit_frames(r, n, state, cuts=bounds[1:-1])
    az = {}
    for f in range(0, n + 2):
        az[f] = state(f)['az']
    chase_lamps(M, lamps, az, n, E=E, cuts=bounds[1:-1])
    return r, bounds


@shot('A53-6', 'Light Chase, Cuts', 'SCL1000', 'A53', 'Four whip-through set-ups in the dark; the lamps flare as each whip passes them and flash on at every cut; loops.', mb_pos='START', frames=180, batch='A53b')
def A53_6(M):
    chase_cuts(M, 180, [(-60, 60, 4.4, 1.0, 20), (100, 220, 5.4, 2.2, 18), (240, 360, 3.6, 0.6, 16), (20, 140, 6.0, 3.0, 22)], ring(12, 2.5), (0.1, 0.0, 0.55))
    return dict(what='The light chase cut like A38-3: four set-ups at different heights and distances, each whipping 120 deg round the loader on an Inverse S, all the same way. The lamps flare as the camera whips past them, and at every cut the lamps where the new angle lands flash on, so each cut arrives on a burst of light.',
                recipe=['Four set-ups of 45 frames: 4.4 m / 1 m, 5.4 m / 2.2 m, 3.6 m / 0.6 m, 6 m / 3 m; lens 16-22 mm', 'Inverse S sweep of 120 deg each; Shutter Position Start',
                        'Twelve floor lamps, triggered by the camera angle, plus a flash at each cut; 180 frames, loops'],
                _names=LEAN)


@shot('A53-7', 'Light Chase, Inverse S, Excavator', 'KX033', 'A53', 'The Inverse S chase on the excavator, bobbing up on the whips and down on the slow corners.', frames=180, batch='A53b')
def A53_7(M):
    hfn = lambda p: 1.4 + 0.5 * math.cos(TWO_PI * 8 * p)
    r, az = chase_orbit(M, 180, lambda p: quarters(p, a0=0.0, a=0.65), lambda p: 6.4, hfn, lambda p: -12.0 - 5.0 * math.cos(TWO_PI * 8 * p), (0.0, 0.0, 1.0))
    chase_lamps(M, ring(14, 3.6), az, 180, E=190.0)
    return dict(what='The Inverse S chase round the excavator: eight whips and eight slow corners in two laps, rising to 1.9 m and leaning hard on every whip and settling to 0.9 m on every slow three-quarter view, the lamps chasing round with it.',
                recipe=['Orbit 720 deg on eight Inverse S quarter turns; height 0.9-1.9 m and lean 7-17 deg in step with it', 'Fourteen floor lamps on a 3.6 m circle', '20 mm, 180 frames, loops'],
                _names=LEAN)


@shot('A53-8', 'Light Chase, Six Cuts', 'JLG450AJ', 'A53', 'Six whip set-ups round the lift with an oval of lamps; a flash of light at every cut; loops.', mb_pos='START', frames=180, batch='A53b')
def A53_8(M):
    chase_cuts(M, 180, [(-50, 40, 9.0, 1.2, 20), (70, 160, 10.5, 3.2, 22), (190, 280, 8.0, 0.7, 18), (300, 390, 11.0, 4.2, 24),
                        (60, 150, 8.6, 1.0, 18), (200, 290, 9.6, 2.4, 20)], ring(16, 1.0, sx=4.8, sy=2.4), (0.4, 0.0, 1.0))
    return dict(what='Six whip-through set-ups round the lift in the dark, each 90 deg on an Inverse S, with an oval of floor lamps that flare as the camera whips past and flash on at every cut.',
                recipe=['Six set-ups of 30 frames, 8-11 m out, 0.7-4.2 m up', 'Sixteen floor lamps on a 9.6 x 4.8 m oval', 'Shutter Position Start; 180 frames, loops'],
                _names=LEAN)


# =============================================================================== W: O2b-4's timing on other moves (transitions)
WHIP = (7.0, 0.35, 16, 0.25, 0.40, 0.30)


def whip_prog(E=7.0, m=0.35, fa=16, n=90):
    """O2b-4's five-key Inverse S as a Progress curve: E x average speed on the first and last frame, a steady m x drift
    through the middle. Anything driven from it whips in from a cut and whips out into the next one."""
    return SL.progress(R10.whip_keys(E, m, fa, 0.25, 0.40, 0.30, n))


W_REC = 'Timing: O2b-4\'s five-key Inverse S, 7x average speed on the first and last frame, a steady 0.35x through the middle'


@shot('W1', 'Whip Orbit, High', 'JLG450AJ', None, 'O2b-4\'s timing on a high orbit: whips in from the side 40 deg above the lift, drifts over the front, whips out.', family='W', kind='new', batch='W1')
def W1(M):
    t = (0.4, 0, 0.9)
    d = R6.fit_arc(M, 28, 0, 40, t, fill=0.78)
    r = SL.orbit_rig(M, az=-90, dist=d, target=t, lens=28, elev=40)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(-90.0, 90.0, rad=True), whip_prog())
    return dict(what='The S-orbit 180 with O2b-4\'s timing, from high: it whips in from the side looking down on the lift from 40 deg, slows to a steady drift over the platform end and whips out the other side, so it can cut out of one scene and into the next on the whip.',
                recipe=['Orbit -90 -> +90 deg on an arc 40 deg above the lift', W_REC, f'28 mm at {d:.1f} m'])


@shot('W2', 'Whip Orbit, Worm\'s Eye', 'KX033', None, 'The whip orbit from 30 cm off the floor on a 16 mm lens, looking up at the excavator.', family='W', kind='new', batch='W1')
def W2(M):
    t = (0.0, 0.0, 1.5)
    d = SL.fit_orbit(M, 16, range(-90, 91, 15), 0.3, t, fill=0.72)
    r = SL.orbit_rig(M, az=-90, dist=d, height=0.3, target=t, lens=16)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(-90.0, 90.0, rad=True), whip_prog())
    return dict(what='The whip orbit from the floor: 30 cm up with a 16 mm lens, the excavator towering over the camera, the floor grid streaking past on the whips and drifting through the front.',
                recipe=['Orbit -90 -> +90 deg at 0.3 m, aim at 1.5 m', W_REC, f'16 mm at {d:.1f} m'])


@shot('W3', 'Whip Orbit, Round the Back', 'SCL1000', None, 'The whip orbit round the back of the loader instead of the front.', family='W', kind='new', batch='W1')
def W3(M):
    t = (0.1, 0.0, 0.55)
    d = SL.fit_orbit(M, 24, range(90, 271, 15), 1.2, t, fill=0.78)
    r = SL.orbit_rig(M, az=90, dist=d, height=1.2, target=t, lens=24)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(90.0, 270.0, rad=True), whip_prog())
    return dict(what='The whip orbit on the other half of the circle: it whips in from the left side, drifts slowly round the back of the loader and whips out on the right, so the hero moment is the rear three-quarter.',
                recipe=['Orbit 90 -> 270 deg (round the back) at 1.2 m', W_REC, f'24 mm at {d:.1f} m'])


@shot('W4', 'Whip Orbit, 270', 'JLG450AJ', None, 'Three quarters of a turn on the whip timing: in at the rear quarter, a long drift through the front, out at the other rear quarter.', family='W', kind='new', batch='W1')
def W4(M):
    t = (0.4, 0.0, 1.0)
    d = SL.fit_orbit(M, 24, range(-135, 136, 15), 1.4, t, fill=0.78)
    r = SL.orbit_rig(M, az=-135, dist=d, height=1.4, target=t, lens=24)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(-135.0, 135.0, rad=True), whip_prog())
    return dict(what='The whip timing over 270 deg: it whips in from the rear quarter, drifts round both sides and the front at a steady pace and whips out at the other rear quarter, so more of the lift is seen in the slow middle.',
                recipe=['Orbit -135 -> +135 deg at 1.4 m', W_REC, f'24 mm at {d:.1f} m'])


@shot('W5', 'Whip Crane Up', 'KX033', None, 'The whip timing on a crane: whips up off the floor, slows to a drift rising past the cab, whips up to almost top-down.', family='W', kind='new', batch='W2')
def W5(M):
    t = (0.0, 0.0, 1.0)
    d = R6.fit_arc(M, 24, 40, 45, t, fill=0.75)
    r = SL.orbit_rig(M, az=20, dist=d, target=t, lens=24, elev=6)
    p = whip_prog()
    SL.progress_driver(r.elev, 'rotation_euler', 1, LERP(6.0, 80.0, rad=True), p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(20.0, 70.0, rad=True), p)
    return dict(what='A crane on the whip timing: it whips up from 6 deg off the floor, slows to a steady rise through the three-quarter view, then whips up and over to look almost straight down, turning 50 deg round as it goes.',
                recipe=['Elevation 6 -> 80 deg and orbit 20 -> 70 deg on one Progress curve', W_REC, f'24 mm on a {d:.1f} m arc'])


@shot('W6', 'Whip Crane Down', 'SCL1000', None, 'The reverse: whips down from above, drifts down the side, whips down to the floor.', family='W', kind='new', batch='W2')
def W6(M):
    t = (0.1, 0.0, 0.55)
    d = R6.fit_arc(M, 24, 170, 40, t, fill=0.75)
    r = SL.orbit_rig(M, az=200, dist=d, target=t, lens=24, elev=75)
    p = whip_prog()
    SL.progress_driver(r.elev, 'rotation_euler', 1, LERP(75.0, 6.0, rad=True), p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(200.0, 145.0, rad=True), p)
    return dict(what='A crane down on the whip timing: it whips down from 75 deg above the loader, drifts down past the rear three-quarter, then whips down to 6 deg off the floor while swinging 55 deg round.',
                recipe=['Elevation 75 -> 6 deg and orbit 200 -> 145 deg', W_REC, f'24 mm on a {d:.1f} m arc'])


@shot('W7', 'Whip Orbit, Dipping', 'JLG450AJ', None, 'The whip orbit on a tilted path: high at both ends, dipping to 10 deg as it drifts through the front.', family='W', kind='new', batch='W2')
def W7(M):
    t = (0.4, 0.0, 0.9)
    d = R6.fit_arc(M, 26, 0, 30, t, fill=0.78)
    r = SL.orbit_rig(M, az=-90, dist=d, target=t, lens=26, elev=50)
    p = whip_prog()
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(-90.0, 90.0, rad=True), p)
    SL.progress_driver(r.elev, 'rotation_euler', 1, 'radians(10.0 + 40.0 * pow(2 * p - 1, 2))', p)
    return dict(what='The whip orbit on a dipping path: it whips in high from 50 deg, swoops down to 10 deg for the slow drift past the platform, then whips out climbing back to 50 deg.',
                recipe=['Orbit -90 -> +90 deg, elevation 50 -> 10 -> 50 deg on the same Progress curve', W_REC, f'26 mm on a {d:.1f} m arc'])


@shot('W8', 'Whip Pedestal', 'KX033', None, 'A straight rise in front of the excavator on the whip timing: whips up off the floor, drifts, whips up to 7 m.', family='W', kind='new', batch='W2')
def W8(M):
    t = (0.0, 0.0, 1.1)
    r = SL.orbit_rig(M, az=28, dist=8.2, height=0.4, target=t, lens=22)
    p = whip_prog()
    SL.progress_driver(r.mover, 'location', 2, LERP(0.4, 7.0, ), p)
    return dict(what='A pedestal move on the whip timing: from 40 cm off the floor the camera whips straight up, slows to a drift as it passes the cab, then whips on up to 7 m, tilting down to keep the excavator centred.',
                recipe=['Height 0.4 -> 7.0 m, 8.2 m out at the front three-quarter, aim fixed at 1.1 m', W_REC, '22 mm'])


def lateral(M, c0, c1, t0, t1, lens, p):
    r = SL.free_camera(M, lens=lens, target=tuple(t0))
    r.cam.parent = r.base
    for i in range(3):
        SL.progress_driver(r.cam, 'location', i, LERP(c0[i], c1[i]), p)
        SL.progress_driver(r.target, 'location', i, LERP(t0[i], t1[i]), p)
    return r


@shot('W9', 'Whip Slide, Front', 'KX033', None, 'A straight slide across the front of the excavator on the whip timing, aim locked on it.', family='W', kind='new', batch='W3')
def W9(M):
    lateral(M, (7.8, -9.0, 1.4), (7.8, 9.0, 1.4), (0.0, -0.6, 1.1), (0.0, 0.6, 1.1), 24, whip_prog())
    return dict(what='A dolly slide on rails across the front: it whips in from the side, glides slowly past the bucket while the excavator turns in the frame, then whips out the other side.',
                recipe=['Camera slides 18 m across the front, 7.8 m out, 1.4 m up; aim locked on the excavator', W_REC, '24 mm'])


@shot('W10', 'Whip Truck, Side', 'JLG450AJ', None, 'A truck along the side of the lift on the whip timing, the aim sliding along with it.', family='W', kind='new', batch='W3')
def W10(M):
    lateral(M, (-11.0, 6.6, 1.5), (11.0, 6.6, 1.5), (-3.0, 0.0, 1.1), (3.4, 0.0, 1.1), 22, whip_prog())
    return dict(what='A tracking shot down the side of the lift: it whips in from behind, slows to a steady truck past the boom and counterweight with the aim sliding along the machine, then whips away past the platform.',
                recipe=['Camera trucks 22 m along the side, 6.6 m out, 1.5 m up; aim slides from the counterweight to the platform', W_REC, '22 mm'])


@shot('W11', 'Whip Push-In', 'SCL1000', None, 'A push-in on the whip timing: rushes in, creeps through the middle, rushes in again to the bucket.', family='W', kind='new', batch='W3')
def W11(M):
    r = SL.orbit_rig(M, az=25, dist=12.0, height=2.0, target=(0.3, 0.0, 0.5), lens=24)
    p = whip_prog(E=6.0, m=0.35)
    SL.progress_driver(r.mover, 'location', 0, LOG(12.0, 3.2), p)
    SL.progress_driver(r.mover, 'location', 2, LOG(2.0, 0.7), p)
    return dict(what='A push-in on the whip timing: it rushes in from 12 m, slows to a creep while the loader fills the frame, then rushes in again onto the bucket, in ratio space so the size grows at a steady rate in the middle.',
                recipe=['Distance 12 -> 3.2 m and height 2.0 -> 0.7 m in ratio space', 'Timing: the same five-key Inverse S at 6x', '24 mm'])


@shot('W12', 'Whip Pull-Out', 'KX033', None, 'The reverse: rushes back from close on the bucket, creeps, rushes out to 15 m.', family='W', kind='new', batch='W3')
def W12(M):
    r = SL.orbit_rig(M, az=-30, dist=3.6, height=1.0, target=(0.6, -0.2, 0.9), lens=22)
    p = whip_prog()
    SL.progress_driver(r.mover, 'location', 0, LOG(3.6, 15.0), p)
    SL.progress_driver(r.mover, 'location', 2, LOG(1.0, 3.6), p)
    return dict(what='A pull-out on the whip timing: it rushes back from right on the bucket, slows to a creep as the whole excavator comes into frame, then rushes out to 15 m and up.',
                recipe=['Distance 3.6 -> 15 m and height 1.0 -> 3.6 m in ratio space', W_REC, '22 mm'])


@shot('W13', 'Whip Orbit, Rolling', 'KX033', None, 'The low whip orbit with a roll that whips in and out with it: tilted at the ends, level through the front.', family='W', kind='new', batch='W4')
def W13(M):
    t = (0.0, 0.0, 1.1)
    d = SL.fit_orbit(M, 20, range(-90, 91, 15), 0.8, t, fill=0.75)
    r = SL.orbit_rig(M, az=-90, dist=d, height=0.8, target=t, lens=20, shake=True)
    p = whip_prog()
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(-90.0, 90.0, rad=True), p)
    SL.progress_driver(r.cam, 'rotation_euler', 2, 'radians(24.0 * pow(2 * p - 1, 3))', p)
    return dict(what='The whip orbit low and close with a roll: it whips in tilted 24 deg, the horizon levelling out as it slows through the front, then tilts the other way as it whips out, so the roll carries the whip into the next scene.',
                recipe=['Orbit -90 -> +90 deg at 0.8 m; roll -24 -> 0 -> +24 deg on the same curve', W_REC, f'20 mm at {d:.1f} m'],
                _names=LEAN)


@shot('W14', 'Whip Orbit, High to Low', 'SCL1000', None, 'The whip orbit dropping from 35 deg to the floor as it goes round, the lens tightening a little.', family='W', kind='new', batch='W4')
def W14(M):
    t = (0.1, 0.0, 0.5)
    d = R6.fit_arc(M, 24, 0, 20, t, fill=0.78)
    r = SL.orbit_rig(M, az=-90, dist=d, target=t, lens=24, elev=35)
    p = whip_prog(E=7.5, m=0.35)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(-90.0, 90.0, rad=True), p)
    SL.progress_driver(r.elev, 'rotation_euler', 1, LERP(35.0, 5.0, rad=True), p)
    SL.progress_driver(r.cam.data, 'lens', None, LOG(24.0, 32.0), p)
    return dict(what='The whip orbit descending: it whips in from 35 deg above the loader, sinks through the front on the slow drift and whips out at floor level, the lens tightening from 24 to 32 mm as it drops.',
                recipe=['Orbit -90 -> +90 deg, elevation 35 -> 5 deg, lens 24 -> 32 mm, all on one curve', 'Timing: the five-key Inverse S at 7.5x', f'{d:.1f} m arc'])


@shot('W15', 'Whip Spin, Top Down', 'JLG450AJ', None, 'Straight down from 12 m, the frame spinning 180 deg on the whip timing.', family='W', kind='new', batch='W4')
def W15(M):
    r = R10.free_rig(M, 22)
    r.cam.location = (0.4, 0.0, 12.0)
    p = whip_prog()
    SL.progress_driver(r.cam, 'rotation_euler', 2, LERP(-90.0, 90.0, rad=True), p)
    SL.progress_driver(r.cam, 'location', 2, LERP(12.0, 11.0), p)
    return dict(what='A top-down spin on the whip timing: the camera looks straight down on the lift from 12 m and the frame whips round, slows to a lazy turn with the lift across the frame, then whips on round, dropping a metre as it turns.',
                recipe=['Camera straight down at 12 -> 11 m, frame rotating -90 -> +90 deg', W_REC, '22 mm'])


@shot('W16', 'Whip Orbit, Rising Diagonal', 'KX033', None, 'The whip orbit on a rising diagonal: low at the rear quarter, high at the other front quarter.', family='W', kind='new', batch='W4')
def W16(M):
    t = (0.0, 0.0, 1.1)
    d = SL.fit_orbit(M, 22, range(-60, 121, 15), 2.0, t, fill=0.75)
    r = SL.orbit_rig(M, az=-60, dist=d, height=0.5, target=t, lens=22)
    p = whip_prog()
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(-60.0, 120.0, rad=True), p)
    SL.progress_driver(r.mover, 'location', 2, LERP(0.5, 4.2), p)
    return dict(what='The whip orbit on a diagonal: it whips in low at 0.5 m, climbs steadily through the front three-quarter on the slow drift, and whips out at 4.2 m, so the angle on the excavator changes in two directions at once.',
                recipe=['Orbit -60 -> +120 deg while rising 0.5 -> 4.2 m', W_REC, f'22 mm at {d:.1f} m'])


ORDER = ['A18b-10', 'A18b-11', 'A18b-12', 'A32-4', 'A32-5', 'A32-6', 'A37-4', 'A37-5', 'A37-6', 'A37-7', 'A42-3', 'A42-4', 'A47-1', 'A47-2',
         'A51-1', 'A54-1', 'A54-2', 'A54-3',
         'A36-5', 'A36-6', 'A36-7', 'A36-8', 'A36-9', 'A36-10', 'A36-11', 'A36-12',
         'A38-4', 'A38-5', 'A38-6', 'A38-7', 'A38-8', 'A38-9', 'A38-10', 'A38-11',
         'A39-5', 'A39-6', 'A39-7', 'A39-8', 'A45-3', 'A45-4', 'A45-5', 'A45-6', 'A48-1', 'A48-2', 'A48-3', 'A48-4',
         'A50-1', 'A50-2', 'A50-3', 'A50-4', 'A53-1', 'A53-2', 'A53-3', 'A53-4', 'A53-5', 'A53-6', 'A53-7', 'A53-8'] + [f'W{k}' for k in range(1, 17)]
assert sorted(ORDER) == sorted(SHOTS), set(ORDER) ^ set(SHOTS)
