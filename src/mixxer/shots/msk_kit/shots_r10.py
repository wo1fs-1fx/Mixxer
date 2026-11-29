"""
shots_r10.py - round 10 of Machine Shot Lab.

Your round-9 picks are locked. More iterations on the shots you left notes on (A18b, A18d, A32, A36-A39, A42, A44, A45)
and on O2b, a batch of 180-frame high-motion drone loops (A46-A50), and drone shots that loop through lighting
(A51-A54). Shots with frames=180 run 180 frames; everything else is 90.
"""
import math
from mathutils import Vector, Matrix
import bpy
from . import shotlab as SL
from . import presets as PR
from .shotlab import K, LOG, LERP
from . import shots_r2 as R2
from . import shots_r6 as R6
from . import shots_r7 as R7
from . import shots_r8 as R8
from . import shots_r9 as R9

ROUND = 10
SHOTS = {}
tz = R6.tz
TWO_PI = 2.0 * math.pi
sstep = R9.sstep
BANK = R9.BANK
FPV_NAMES = R9.FPV_NAMES


def shot(sid, title, machine, base, note, family='A', props=(), mb_pos='CENTER', kind='iteration', frames=90):
    """base: the code this iterates on (None for a new shot); note: one line on what it does; frames: 90 or 180."""
    def deco(fn):
        SHOTS[sid] = dict(id=sid, fn=fn, title=title, machine=machine, family=family, res=(1280, 720), group=None,
                          panel=None, props=props, mb_pos=mb_pos, was=base, status=kind, base=base, note=note, frames=frames)
        return fn
    return deco


def A_(n):
    """Average slope of a 0 -> 1 curve over n frames."""
    return 1.0 / (n - 1)


def loop_progress(n):
    """Linear 0 -> 1 reaching 1 on frame n + 1, which is frame 1 of the next pass: drive periodic channels for seamless loops."""
    return SL.progress([K(1, 0.0, interp='LINEAR'), K(n + 1, 1.0)])


# =============================================================================== free camera: open paths and closed loops
def pgauss(vals, sigma):
    """Gaussian smoothing round a closed loop (indices wrap)."""
    n = len(vals)
    if sigma <= 0:
        return list(vals)
    R = int(3 * sigma)
    out = []
    for i in range(n):
        ws, acc = 0.0, None
        for j in range(i - R, i + R + 1):
            w = math.exp(-0.5 * ((j - i) / sigma) ** 2)
            v = vals[j % n]
            acc = v * w if acc is None else acc + v * w
            ws += w
        out.append(acc / ws)
    return out


def bank_profile(pos, tan, k, max_bank, closed):
    """Speed (m/s) and drone-style bank (deg) per frame: -k x atan(speed x turn rate / g), clamped."""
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
    om = [v.x for v in (pgauss(om, 3.0) if closed else R9.gauss(om, 3.0))]
    bank = [max(-max_bank, min(max_bank, -k * math.degrees(math.atan(spd[i] * om[i] / 9.81)))) for i in range(n)]
    return spd, bank


def free_rig(M, lens):
    r = SL.Rig()
    r.kind, r.M = 'free', M
    r.base = SL.empty('RIG_Base', loc=M.C, rot=(0, 0, M.heading), size=0.6, kind='ARROWS')
    r.cam = SL.new_camera(lens, parent=r.base)
    r.mover = r.cam
    return r


def key_pose(r, F, pos, dirs, bank, roll=None):
    """Key the free camera on every frame: position, plus a rotation that looks along dirs with a level horizon,
    banked by bank (+ roll) degrees. Euler angles are kept continuous from frame to frame."""
    Z = Vector((0, 0, 1))
    prev_up, prev_eul = None, None
    lk, rk = {0: [], 1: [], 2: []}, {0: [], 1: [], 2: []}
    for i, f in enumerate(F):
        fwd = dirs[i]
        up0 = Z - fwd * Z.dot(fwd)
        if up0.length < 0.25 and prev_up is not None:      # looking almost straight down: carry the last level up vector
            up0 = prev_up - fwd * prev_up.dot(fwd)
        up0.normalize()
        right0 = fwd.cross(up0)
        phi = math.radians(bank[i] + (roll[i] if roll else 0.0))
        up = (up0 * math.cos(phi) + right0 * math.sin(phi)).normalized()
        right = fwd.cross(up).normalized()
        R = Matrix((right, up, -fwd)).transposed()
        eul = R.to_euler('XYZ', prev_eul) if prev_eul is not None else R.to_euler('XYZ')
        prev_up, prev_eul = up0, eul
        for k in range(3):
            lk[k].append(K(f, pos[i][k], interp='LINEAR'))
            rk[k].append(K(f, eul[k], interp='LINEAR'))
    for k in range(3):
        SL.anim(r.cam, 'location', k, lk[k], deg=False)
        SL.anim(r.cam, 'rotation_euler', k, rk[k], deg=False)


def fpv_open(M, pts, pkeys, aim_fn, n=90, lens=20.0, bank_k=0.6, max_bank=38.0, dir_sigma=1.5, roll_fn=None):
    """Drone camera along a curvature-continuous path through pts, at the arc length set by one Progress curve
    (frames 1..n, one extra frame either side at the end speed for motion blur)."""
    r = free_rig(M, lens)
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
    dirs = [d.normalized() for d in R9.gauss(dirs, dir_sigma)]
    spd, bank = bank_profile(pos, tan, bank_k, max_bank, closed=False)
    roll = [roll_fn(fr) for fr in frs] if roll_fn else None
    key_pose(r, F, pos, dirs, bank, roll)
    core = [i for i, f in enumerate(F) if 1 <= f <= n]
    r.path_length, r.peak_speed = path.total, max(spd[i] for i in core)
    r.max_bank, r.end_speed = max(abs(bank[i]) for i in core), spd[core[-1]]
    r.pos_at = {f: pos[i] for i, f in enumerate(F)}
    r.frac_at = {f: frs[i] for i, f in enumerate(F)}
    return r


def cbspline(pts, u):
    """Closed (periodic) uniform cubic B-spline; u runs 0 .. len(pts)."""
    n = len(pts)
    i = int(math.floor(u))
    t = u - i
    P0, P1, P2, P3 = pts[(i - 1) % n], pts[i % n], pts[(i + 1) % n], pts[(i + 2) % n]
    return (P0 * ((1 - t) ** 3 / 6) + P1 * ((3 * t ** 3 - 6 * t ** 2 + 4) / 6) + P2 * ((-3 * t ** 3 + 3 * t ** 2 + 3 * t + 1) / 6)
            + P3 * (t ** 3 / 6))


class LoopPath:
    """Closed curvature-continuous path through guide points, looked up by arc-length fraction (wraps round)."""

    def __init__(self, pts, n=8000):
        self.pts = [Vector(p) for p in pts]
        m = len(self.pts)
        self.us = [i * m / n for i in range(n + 1)]
        self.ps = [cbspline(self.pts, u) for u in self.us]
        self.s = [0.0]
        for a, b in zip(self.ps, self.ps[1:]):
            self.s.append(self.s[-1] + (b - a).length)
        self.total = self.s[-1]

    def at(self, frac):
        ts = (frac % 1.0) * self.total
        lo, hi = 0, len(self.s) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if self.s[mid] < ts:
                lo = mid
            else:
                hi = mid
        seg = self.s[hi] - self.s[lo]
        w = 0.0 if seg < 1e-12 else (ts - self.s[lo]) / seg
        return cbspline(self.pts, self.us[lo] + (self.us[hi] - self.us[lo]) * w)


def loop_timing(path, corner=0.5, samples=1500):
    """time (0..1 round the loop) -> path fraction, flying slower through tight turns: speed ~ 1 / (1 + corner x k / mean k)."""
    S = [i / samples for i in range(samples)]
    P = [path.at(s) for s in S]
    kap = []
    for i in range(samples):
        a, b, c = P[(i - 1) % samples], P[i], P[(i + 1) % samples]
        v1, v2 = b - a, c - b
        ds = 0.5 * (v1.length + v2.length)
        kap.append(Vector((v1.angle(v2, 0.0) / ds if ds > 1e-9 else 0.0, 0, 0)))
    kap = [v.x for v in pgauss(kap, samples / 50.0)]
    km = max(sum(kap) / samples, 1e-6)
    vel = [1.0 / (1.0 + corner * k / km) for k in kap]
    t = [0.0]
    for i in range(samples):
        t.append(t[-1] + (1.0 / samples) / (0.5 * (vel[i] + vel[(i + 1) % samples])))
    T = t[-1]
    t = [x / T for x in t]

    def s_of(tt):
        tt %= 1.0
        lo, hi = 0, samples
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if t[mid] <= tt:
                lo = mid
            else:
                hi = mid
        w = (tt - t[lo]) / max(t[hi] - t[lo], 1e-12)
        return (lo + w) / samples
    return s_of


def fpv_loop(M, pts, n, aim_fn, lens=20.0, bank_k=0.5, max_bank=28.0, dir_sigma=1.5, corner=0.5, roll_fn=None):
    """Drone camera on a closed loop, n frames per lap: position, aim and bank all repeat exactly, so frame n runs into
    frame 1. Slower through tight turns (corner), faster on the straights."""
    r = free_rig(M, lens)
    path = LoopPath(pts)
    s_of = loop_timing(path, corner)
    core = list(range(1, n + 1))
    frs = [s_of((f - 1) / n) for f in core]
    pos = [path.at(fr) for fr in frs]
    tan = [(path.at(fr + 0.0008) - path.at(fr - 0.0008)).normalized() for fr in frs]
    dirs = [(Vector(aim_fn(frs[i], pos[i], tan[i])) - pos[i]).normalized() for i in range(n)]
    dirs = [d.normalized() for d in pgauss(dirs, dir_sigma)]
    spd, bank = bank_profile(pos, tan, bank_k, max_bank, closed=True)
    roll = [roll_fn((f - 1) / n) for f in core] if roll_fn else [0.0] * n
    ext = lambda L: [L[-1]] + list(L) + [L[0]]
    key_pose(r, [0] + core + [n + 1], ext(pos), ext(dirs), ext(bank), ext(roll))
    r.path_length, r.peak_speed, r.min_speed = path.total, max(spd), min(spd)
    r.max_bank = max(abs(b) for b in bank)
    r.pos_at = {f: pos[i] for i, f in enumerate(core)}
    return r


# =============================================================================== A18b: floor lights hand over to the top light
def floor_light(M, name, x, y, f_on, f_off=None, energy=140.0, z=0.12, radius=0.1):
    """A18b-1's lamp (a warm point light just off the floor, no fixture), on at f_on and off again at f_off."""
    L = R7.point_light(name, (x, y, z), None, 0.0, radius=radius, color=(1.0, 0.86, 0.7))
    L.location = M.to_world((x, y, z))
    ks = [K(1, 0.0, interp='CONSTANT'), K(f_on, energy, interp='CONSTANT')]
    if f_off is not None:
        ks.append(K(f_off, 0.0, interp='CONSTANT'))
    SL.anim(L.data, 'energy', 0, ks, deg=False)
    return L


def handover_finish(M, f_top=50, f_key=62, top=700.0):
    """The A18b top and key lights, with a top light strong enough to carry the scene on its own once the floor lamps go
    out (the round-8/9 top light was a soft fill: with the floor lamps off the frame went almost black until the key)."""
    S = max(M.length, M.height * 1.6, 3.5)
    R7.lights_seq([('L_On_Top', M.to_world((0, 0, M.height + 4.0)), M.to_world((0, 0, 0)), top, 1.2 * S, 'RECTANGLE', f_top, True, (1, 1, 1)),
                   ('L_On_Key', M.to_world((5.5, 6.0, 6.5)), M.to_world((0, 0, 1.2)), 900.0, 3.0, 'DISK', f_key, True, (1, 1, 1))])


def ring_shot(M, off_fn):
    R8.runway_stage()
    n, rad = 12, 3.4
    for i in range(n):
        a = math.radians(180.0 + i * 360.0 / n)
        floor_light(M, f'L_Ring{i}', rad * math.cos(a), rad * math.sin(a), 6 + 3 * i, f_off=off_fn(i))
    handover_finish(M)
    t = (0, 0, 1.0)
    d = SL.fit_orbit(M, 24, [30, 70], 1.3, t, fill=0.7)
    r = SL.orbit_rig(M, az=30, dist=d, height=1.3, target=t, lens=24)
    p = R6.s_land()
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(30.0, 70.0, rad=True), p)
    return r


@shot('A18b-7', 'Lights On, Ring, Handover', 'KX033', 'A18b', 'A18b-4 with every floor light switching off the moment the top light comes on.')
def A18b_7(M):
    ring_shot(M, lambda i: 50)
    return dict(what='The ring of light-only floor lamps from A18b-4: they pop on one after another all the way round, then the instant the top light bangs on overhead they all go out together, so the light seems to jump up off the floor.',
                recipe=['Twelve warm point lights 12 cm off the floor on a 3.4 m circle, on every 3 frames from f6 to f39',
                        'f50: the top light bangs on with a flicker and all twelve go off on the same frame (Constant keys); key light at f62 with a flicker. The top light is now strong enough to light the excavator on its own (it was a faint fill)',
                        'Camera 1.3 m up orbits 30 -> 70 deg, still drifting at the end; 24 mm'])


@shot('A18b-8', 'Lights On, Ring, Ripple Off', 'KX033', 'A18b', 'The ring again, the floor lights going out one by one round the circle as the top light takes over.')
def A18b_8(M):
    ring_shot(M, lambda i: 50 + i)
    return dict(what='The ring of floor lamps comes on round the excavator; when the top light switches on they go out again in the same order, one per frame, so the ring unwinds while the light from above takes over.',
                recipe=['Twelve light-only floor lamps on a 3.4 m circle, on every 3 frames from f6 to f39',
                        'Top light at f50; the floor lamps go off one per frame f50-f61 in the order they came on; key at f62',
                        'Camera orbits 30 -> 70 deg; 24 mm'])


@shot('A18b-9', 'Lights On, Converge, Four Pairs', 'KX033', 'A18b', 'Fewer lights: four pairs converge from the ends while the camera cranes down, then hand over to the top light.')
def A18b_9(M):
    R8.runway_stage()
    for i, (x, f_on) in enumerate([(3.6, 8), (-3.6, 8), (1.2, 18), (-1.2, 18)]):
        for side, y in (('L', 2.0), ('R', -2.0)):
            floor_light(M, f'L_Cv{side}{i}', x, y, f_on, f_off=50)
    handover_finish(M)
    t = (0, 0, 0.9)
    k0 = R6.fit_arc(M, 24, 60, 58, t, fill=0.42)
    k1 = R6.fit_arc(M, 24, 35, 16, t, fill=0.72)
    r = SL.orbit_rig(M, az=60, dist=k0, target=t, lens=24, elev=58)
    p = R6.s_land()
    SL.progress_driver(r.elev, 'rotation_euler', 1, LERP(58.0, 16.0, rad=True), p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(60.0, 35.0, rad=True), p)
    SL.progress_driver(r.mover, 'location', 0, LOG(-k0, -k1), p)
    return dict(what='A18b-6 with half the lights: two pairs pop on at the far ends, two more nearer the excavator, while the camera cranes down from above; when the top light comes on, the floor lights go out.',
                recipe=['Four pairs of light-only floor lamps 2 m either side: the outer pairs at f8, the inner pairs at f18 (A18b-6 had seven pairs)',
                        'f50: top light on and the floor lamps off together; key at f62',
                        f'Camera swings from 58 to 16 deg above the floor, orbits 60 -> 35 deg and closes {k0:.1f} -> {k1:.1f} m on one Progress curve; 24 mm'])


# =============================================================================== A18d: the full 360, looping
def orbit_lights_360(M, sweep, height, specs, lens=35, every_flicker=False):
    """Like A18d-4/5 but a full turn on a Linear curve keyed to f91 = f1: starts and ends black, so it loops."""
    R6.dark_world()
    R6.stage_off()
    t = (0.1, 0, 0.6)
    d = SL.fit_orbit(M, lens, [k * 30.0 for k in range(12)], height, t, fill=0.78)
    p = loop_progress(90)
    ons = []
    for i, (az, make, e, ends) in enumerate(specs):
        f_on = int(math.ceil(1 + az / sweep * 90 - 1e-9))
        L = make(f'L_Orb{i + 1}', az)
        ks = [K(1, 0.0, interp='CONSTANT'), K(f_on, e, interp='CONSTANT')]
        if i == 0 or every_flicker:
            ks += [K(f_on + 1, e * 0.12, interp='CONSTANT'), K(f_on + 2, e * 0.8, interp='CONSTANT'), K(f_on + 3, e * 0.2, interp='CONSTANT'),
                   K(f_on + 4, e, interp='CONSTANT')]
        ks += [K(f, e * m, interp='CONSTANT') for f, m in ends]
        SL.anim(L.data, 'energy', 0, ks, deg=False)
        ons.append(f_on)
    r = SL.orbit_rig(M, az=0.0, dist=d, height=height, target=t, lens=lens)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(0.0, sweep, rad=True), p)
    SL.progress_driver(r.mover, 'location', 2, f'{height} + 0.25 * (1 - cos(p * 2 * pi))', p)
    return r, ons


@shot('A18d-7', 'Lights On, Orbit, Ring of Six, 360', 'SCL1000', 'A18d', 'A18d-4 as a full 360 on a Linear curve: it starts and ends black, so it loops.')
def A18d_7(M):
    def disk(name, az):
        a = math.radians(az)
        return SL.area_light(name, M.to_world((5.0 * math.cos(a), 5.0 * math.sin(a), 2.6)), M.to_world((0, 0, 0.6)), 0.0, 2.0, shape='DISK')
    r, ons = orbit_lights_360(M, 360.0, 1.4, [(a, disk, 650.0, R9.ALL_OUT9) for a in (15.0, 65.0, 115.0, 165.0, 215.0, 265.0)])
    return dict(what='The ring of six from A18d-4, now a full turn: the camera goes all the way round at an even speed, the lights come on as it passes them and all flicker out together, and since it starts and ends in black on the same spot it plays as a seamless loop.',
                recipe=[f'Same six 2 m disk lights 5 m out, 2.6 m up, on as the camera passes ({", ".join("f%d" % f for f in ons)}); all flicker out f78-f89',
                        'Orbit 0 -> 360 deg Linear, keyed to f91 = f1 (A18d-4: 350 deg on a near-Linear curve)',
                        'Height 1.4 -> 1.9 -> 1.4 m on a cosine, so it is level at the loop point; 35 mm'])


@shot('A18d-8', 'Lights On, Orbit, Tall Strips, 360', 'SCL1000', 'A18d', 'A18d-5 as a full 360 the other way: low, past four tall strips, looping through black.')
def A18d_8(M):
    def strip(name, az):
        a = math.radians(az)
        L = SL.area_light(name, M.to_world((4.2 * math.cos(a), 4.2 * math.sin(a), 1.7)), M.to_world((0, 0, 1.0)), 0.0, 0.35, shape='RECTANGLE')
        L.data.size_y = 3.2
        return L
    outs = [[(72, 0.25), (73, 0.9), (74, 0.0), (75, 0.4), (76, 0.0)], [(76, 0.2), (77, 1.0), (78, 0.0), (79, 0.5), (80, 0.0)],
            [(80, 0.25), (81, 0.85), (82, 0.0), (83, 0.35), (84, 0.0)], [(84, 0.3), (85, 1.0), (86, 0.0), (87, 0.6), (88, 0.1), (89, 0.0)]]
    angles = [-30.0, -105.0, -180.0, -255.0]
    r, ons = orbit_lights_360(M, -360.0, 1.0, [(a, strip, 1100.0, outs[i]) for i, a in enumerate(angles)], every_flicker=True)
    return dict(what='The tall strips from A18d-5 as a full turn: the camera circles all the way round, low, the strips flicker on as it passes and flicker out one by one, and it lands back on its first frame in black, so it loops.',
                recipe=[f'Same four 0.35 x 3.2 m vertical strips 4.2 m out, each flickering on as the camera passes ({", ".join("f%d" % f for f in ons)})',
                        'Out one by one at f72, f76, f80 and f84; black from f89',
                        'Orbit 0 -> -360 deg Linear to f91 = f1, height 1.0 -> 1.5 -> 1.0 m on a cosine; 35 mm'])


# =============================================================================== A32: 180 frames
@shot('A32-1', 'Dive Over, Extended', 'KX033', 'A32', 'A32 at 180 frames: the same dive, then it keeps flying, a full lap round the excavator.', frames=180)
def A32_1(M):
    pts = [(-16, 6, 14), (-9, 4.2, 10), (-4, 2.8, 6.8), (0.0, 2.5, 4.8), (3.6, 2.2, 2.9), (5.8, 1.0, 1.5), (6.6, -1.4, 1.1),
           (5.6, -3.6, 1.2), (3.2, -5.2, 1.4), (0.0, -5.6, 1.7), (-3.4, -5.0, 2.3), (-6.0, -2.8, 3.4), (-6.8, 0.6, 4.4),
           (-5.2, 3.8, 4.6), (-2.0, 5.2, 3.6), (1.8, 4.8, 2.2), (4.6, 2.8, 1.3), (6.2, 0.0, 1.0)]
    A = A_(180)
    r = fpv_open(M, pts, [K(1, 0.0, vout=0.8 * A, out=0.35), K(92, 0.47, vel=0.95 * A, inn=0.4, out=0.4), K(180, 1.0, vin=0.6 * A, inn=0.4)],
                 lambda fr, pos, tan: (0.2, 0.0, 1.2), n=180, lens=20, bank_k=0.45, max_bank=26.0)
    return dict(what='Your A32 dive, extended to 180 frames: the drone drops from 14 m behind the excavator, dives past the cab, pulls out low in front and carves round, then instead of stopping it keeps going: down the right side, climbing round the back to 4.6 m, back down the left and skimming across the front.',
                recipe=[f'Smooth {r.path_length:.0f} m path, looking at the excavator the whole way; up to {r.peak_speed:.0f} m/s, still {r.end_speed:.1f} m/s on the last frame',
                        f'Banks into the turns like a drone, up to {r.max_bank:.0f} deg', '20 mm, 180 frames; keyed every frame'],
                _names=FPV_NAMES)


@shot('A32-2', 'Dive Over, Lift', 'JLG450AJ', 'A32', 'The A32 move on the lift at 180 frames: dive over the boom, round the platform, a low pass and a climb round the back.', frames=180)
def A32_2(M):
    pts = [(-18, 7, 15), (-10, 4.8, 10), (-4.5, 3.4, 6.2), (0.5, 3.0, 3.8), (5.0, 2.6, 2.0), (7.6, 0.8, 1.2), (7.4, -2.4, 1.0),
           (4.8, -4.6, 1.1), (1.0, -5.2, 1.0), (-3.0, -4.6, 1.3), (-6.4, -2.4, 2.4), (-7.6, 1.0, 3.6), (-6.0, 4.6, 4.4),
           (-2.0, 6.4, 4.0), (2.4, 6.0, 2.6), (5.8, 3.6, 1.6), (7.6, 0.6, 1.1)]
    A = A_(180)
    r = fpv_open(M, pts, [K(1, 0.0, vout=0.8 * A, out=0.35), K(90, 0.46, vel=0.95 * A, inn=0.4, out=0.4), K(180, 1.0, vin=0.6 * A, inn=0.4)],
                 lambda fr, pos, tan: (0.4, 0.0, 1.0), n=180, lens=20, bank_k=0.45, max_bank=26.0)
    return dict(what='The same kind of flight round the lift: it dives from 15 m behind, passes over the boom, pulls out in front of the platform and carves round, skims low down the far side past the wheels, climbs round the back and comes down the near side.',
                recipe=[f'Smooth {r.path_length:.0f} m path; up to {r.peak_speed:.0f} m/s, {r.end_speed:.1f} m/s at the end', f'Bank up to {r.max_bank:.0f} deg',
                        'Looks at the lift the whole way; 20 mm, 180 frames'],
                _names=FPV_NAMES)


@shot('A32-3', 'Dive and Lap', 'SCL1000', 'A32', 'Dives in from 13 m, then a fast low lap round the loader banked hard, and climbs out.', frames=180)
def A32_3(M):
    pts = [(-14, 5, 13), (-8, 3.6, 8), (-3.8, 2.8, 3.6), (0.0, 3.2, 1.2), (3.4, 2.4, 0.9), (4.2, -0.4, 0.8), (3.0, -3.2, 0.8),
           (0.0, -4.0, 0.8), (-3.0, -3.2, 0.9), (-4.2, 0.0, 1.0), (-3.0, 3.0, 1.1), (0.0, 4.0, 1.4), (3.4, 3.4, 2.4),
           (5.6, 1.6, 4.2), (7.0, -1.0, 6.4)]
    A = A_(180)
    r = fpv_open(M, pts, [K(1, 0.0, vout=0.9 * A, out=0.35), K(95, 0.55, vel=0.9 * A, inn=0.4, out=0.4), K(180, 1.0, vin=0.8 * A, inn=0.4)],
                 lambda fr, pos, tan: (0.1, 0.0, 0.6), n=180, lens=20, bank_k=0.45, max_bank=26.0)
    return dict(what='A dive like A32 onto the loader, but it pulls out at 80 cm and races a full lap round it, banked into the turn the whole way, then climbs out over the front.',
                recipe=[f'Smooth {r.path_length:.0f} m path; the lap is about 4 m from the loader at 0.8-1.1 m up; up to {r.peak_speed:.0f} m/s',
                        f'Bank up to {r.max_bank:.0f} deg', 'Looks at the loader the whole way; 20 mm, 180 frames'],
                _names=FPV_NAMES)


# =============================================================================== A36: seamless chase loops
@shot('A36-1', 'Chase Orbit, Loop', 'SCL1000', 'A36', 'A36 as a seamless loop: exactly 360 deg at an even speed, the bob and lean repeating.')
def A36_1(M):
    r = SL.orbit_rig(M, az=-30, dist=3.2, height=1.1, target=(0.1, 0, 0.55), lens=18, shake=True)
    p = loop_progress(90)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(-30.0, 330.0, rad=True), p)
    SL.progress_driver(r.mover, 'location', 2, '1.1 + 0.35 * sin(p * 4 * pi)', p)
    SL.anim(r.cam, 'rotation_euler', 2, [K(1, -14.0)])
    return dict(what='The chase orbit you liked, built to loop: one full turn at an even speed, the height bobbing exactly twice, so frame 90 runs straight into frame 1 with no change of speed or height.',
                recipe=['Orbit -30 -> 330 deg Linear on a Progress curve keyed to f91 = f1 (A36: 400 deg, so it could not loop)',
                        'Height 0.75-1.45 m on two full sine cycles; a steady 14 deg lean into the turn; 3.2 m out', '18 mm'],
                _names=BANK)


@shot('A36-2', 'Chase Orbit, Weave Loop', 'SCL1000', 'A36', 'The loop weaving in and out twice per lap: close and high, wide and low, leaning harder on the way in.')
def A36_2(M):
    r = SL.orbit_rig(M, az=-30, dist=3.4, height=1.1, target=(0.1, 0, 0.55), lens=18, shake=True)
    p = loop_progress(90)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(-30.0, 330.0, rad=True), p)
    SL.progress_driver(r.mover, 'location', 0, '3.4 + 0.8 * cos(p * 4 * pi)', p)
    SL.progress_driver(r.mover, 'location', 2, '1.2 - 0.45 * cos(p * 4 * pi)', p)
    SL.progress_driver(r.cam, 'rotation_euler', 2, 'radians(-14.0 - 7.0 * sin(p * 4 * pi))', p)
    return dict(what='The chase loop with a weave: twice per lap the drone swings in close and up, then out wide and down low, leaning harder as it cuts in, still landing on frame 1 exactly.',
                recipe=['Orbit -30 -> 330 deg Linear, keyed to f91 = f1', 'Distance 2.6-4.2 m and height 1.65-0.75 m on two cosine cycles (close is high, wide is low)',
                        'Lean 7-21 deg, strongest on the way in; 18 mm'],
                _names=BANK)


@shot('A36-3', 'Chase Orbit, Excavator Loop', 'KX033', 'A36', 'The seamless chase loop round the excavator: low, 5 m out, a full turn in 90 frames.')
def A36_3(M):
    r = SL.orbit_rig(M, az=-40, dist=5.2, height=1.0, target=(0.0, 0, 1.0), lens=18, shake=True)
    p = loop_progress(90)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(-40.0, 320.0, rad=True), p)
    SL.progress_driver(r.mover, 'location', 2, '1.0 + 0.3 * sin(p * 4 * pi)', p)
    SL.anim(r.cam, 'rotation_euler', 2, [K(1, -14.0)])
    return dict(what='The chase loop on the excavator: a full turn at an even 8.7 m/s, low and leaning, bobbing twice, so it loops seamlessly.',
                recipe=['Orbit -40 -> 320 deg Linear, keyed to f91 = f1; 5.2 m out (3 m clear of the bucket)', 'Height 0.7-1.3 m on two sine cycles, 14 deg lean', '18 mm'],
                _names=BANK)


@shot('A36-4', 'Chase Orbit, Double Lap', 'SCL1000', 'A36', 'Two laps in 180 frames: from a low close lap up into a high wide one and back down, looping.', frames=180)
def A36_4(M):
    r = SL.orbit_rig(M, az=-30, dist=3.2, height=0.8, target=(0.1, 0, 0.55), lens=18, shake=True)
    p = loop_progress(180)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(-30.0, 690.0, rad=True), p)
    SL.progress_driver(r.mover, 'location', 0, '3.2 + 0.5 * (1 - cos(p * 2 * pi))', p)
    SL.progress_driver(r.mover, 'location', 2, '0.8 + 0.9 * (1 - cos(p * 2 * pi)) + 0.15 * sin(p * 8 * pi)', p)
    SL.anim(r.cam, 'rotation_euler', 2, [K(1, -14.0)])
    return dict(what='The chase over 180 frames: two laps at the same speed as A36-1, spiralling up from a low close lap into a high, wider one and back down again, so the end meets the start.',
                recipe=['Orbit -30 -> 690 deg (two laps) Linear, keyed to f181 = f1', 'Distance 3.2 -> 4.2 -> 3.2 m and height 0.8 -> 2.6 -> 0.8 m on one cosine, with a small bob',
                        '14 deg lean; 18 mm, 180 frames'],
                _names=BANK)


# =============================================================================== A37: more motion at the end
A37_PTS = [(20, 14.5, 19), (14, 10.2, 12.5), (9, 6.8, 6.5), (5.2, 5.0, 2.6), (2.0, 4.4, 1.3), (-1.8, 4.6, 1.2)]


def sky_drop(M, tail, pkeys):
    return fpv_open(M, A37_PTS + tail, pkeys, lambda fr, pos, tan: (0.3, 0.0, 1.0), n=90, lens=20, bank_k=0.6)


@shot('A37-1', 'Sky Drop, Fast Exit', 'JLG450AJ', 'A37', 'Same dive, but it keeps its speed after the pass and flies out past the back.')
def A37_1(M):
    A = A_(90)
    r = sky_drop(M, [(-5.6, 3.8, 1.5), (-8.6, 1.4, 2.0), (-11.0, -1.8, 2.8)],
                 [K(1, 0.0, vout=0.8 * A, out=0.35), K(48, 0.56, vel=1.25 * A, inn=0.35, out=0.3), K(90, 1.0, vin=0.95 * A, inn=0.35)])
    return dict(what='The sky drop with the ending you asked for: after skimming past the lift it does not slow down but keeps flying, curving out past the back still looking at it.',
                recipe=[f'Path {r.path_length:.0f} m, the last stretch extended; up to {r.peak_speed:.0f} m/s and still {r.end_speed:.0f} m/s on the last frame (A37: 4.3 m/s)',
                        'Banks through the pull-out and the turn; 20 mm'],
                _names=FPV_NAMES)


@shot('A37-2', 'Sky Drop, Carve Back', 'JLG450AJ', 'A37', 'After the pass it carves hard round the back of the lift and runs down the other side.')
def A37_2(M):
    A = A_(90)
    r = sky_drop(M, [(-5.4, 3.6, 1.4), (-7.8, 0.8, 1.6), (-7.0, -2.8, 1.8), (-4.0, -4.6, 1.6), (0.0, -4.8, 1.4)],
                 [K(1, 0.0, vout=0.8 * A, out=0.35), K(45, 0.5, vel=1.2 * A, inn=0.35, out=0.3), K(90, 1.0, vin=0.8 * A, inn=0.4)])
    return dict(what='The dive and skim past the lift, then a hard banked carve round the counterweight end and a run down the far side, still at speed on the last frame.',
                recipe=[f'Path {r.path_length:.0f} m; up to {r.peak_speed:.0f} m/s, {r.end_speed:.0f} m/s at the end', f'Bank up to {r.max_bank:.0f} deg in the carve', '20 mm'],
                _names=FPV_NAMES)


@shot('A37-3', 'Sky Drop, Climb Out', 'JLG450AJ', 'A37', 'After the pass it pulls straight up into a climb, looking back down at the lift.')
def A37_3(M):
    A = A_(90)
    r = sky_drop(M, [(-5.4, 4.0, 1.8), (-8.2, 2.8, 3.8), (-9.8, 1.6, 6.8)],
                 [K(1, 0.0, vout=0.8 * A, out=0.35), K(48, 0.56, vel=1.25 * A, inn=0.35, out=0.3), K(90, 1.0, vin=0.85 * A, inn=0.35)])
    return dict(what='The dive, the skim past the side, then the drone pulls up hard into a climb behind the lift, tipping to look back down on it as it rises.',
                recipe=[f'Path {r.path_length:.0f} m ending 6.8 m up; up to {r.peak_speed:.0f} m/s, {r.end_speed:.0f} m/s at the end', 'Looks at the lift the whole way; 20 mm'],
                _names=FPV_NAMES)


# =============================================================================== A38: whip transitions on Inverse S curves
def inv_seg(f0, f1, v0, v1, strength=2, tail=0.6):
    """Inverse S over one set-up: fast at both ends, slowest in the middle. The last key sits at f1 + tail so the last
    frame is still moving (it holds until the cut), so both sides of the cut are blurred."""
    ks, _ = PR.spec('inverse_s', v0, v1, f0, f1 + tail, strength)
    return ks


def flat_seg(f0, f1, v, tail=0.6):
    return [K(f0, v, vel=0), K(f1 + tail, v, vel=0)]


def land_seg(f0, f1, v0, v1):
    """The closing set-up: comes in at speed from the cut, then settles (still creeping on the last frame)."""
    avg = (v1 - v0) / float(f1 - f0)
    return [K(f0, v0, vout=2.5 * avg, out=0.2), K(f1, v1, vin=0.05 * avg, inn=0.6)]


def bank_seg(f0, f1, b_end, b_mid, tail=0.6):
    m = (f0 + f1 + tail) / 2.0
    return [K(f0, b_end, vel=0, out=0.4), K(m, b_mid, vel=0, inn=0.5, out=0.5), K(f1 + tail, b_end, vel=0, inn=0.4)]


def whip_cuts(M, setups, strength=2, last_landing=None, pans=None, lens0=24):
    """Set-ups (f0, f1, (a0, a1), (e0, e1), (d0, d1), (tx, tz), lens, (bank end, bank mid)) cut together. Every move runs on
    an Inverse S, so each cut lands where both shots are at full speed and sweeping the same way: the blur hides it."""
    s0 = setups[0]
    r = SL.orbit_rig(M, az=s0[2][0], dist=s0[4][0], target=(s0[5][0], 0, s0[5][1]), lens=lens0, elev=s0[3][0], shake=True)
    orb, ele, dis, tx, tzz, lens, bank, pan = [], [], [], [], [], [], [], []
    for i, (f0, f1, (a0, a1), (e0, e1), (d0, d1), (x, z), ln, (be, bm)) in enumerate(setups):
        last = i == len(setups) - 1
        tail = 0.0 if (last and last_landing) else 0.6
        if last and last_landing:
            orb.append(last_landing)
        else:
            orb.append(inv_seg(f0, f1, a0, a1, strength, tail))
        landing = last and last_landing
        if abs(e1 - e0) > 0.5:
            ele.append(land_seg(f0, f1, e0, e1) if landing else inv_seg(f0, f1, e0, e1, strength, tail))
        else:
            ele.append(flat_seg(f0, f1, e0, tail))
        if abs(d1 - d0) > 0.05:
            dis.append(land_seg(f0, f1, -d0, -d1) if landing else inv_seg(f0, f1, -d0, -d1, strength, tail))
        else:
            dis.append(flat_seg(f0, f1, -d0, tail))
        tx.append(flat_seg(f0, f1, x, tail))
        tzz.append(flat_seg(f0, f1, z, tail))
        lens.append(flat_seg(f0, f1, ln, tail))
        bank.append(bank_seg(f0, f1, be, bm, tail) if not (last and last_landing) else [K(f0, be, vel=0, out=0.4), K(f0 + 14, 0.0, vel=0, inn=0.5), K(f1, 0.0, vel=0)])
        if pans:
            W, v = pans
            seg = [K(f0, W, vout=-v, out=0.3), K(f0 + 4, -2.0, vel=0, inn=0.5, out=0.5), K(f0 + 7, 0.0, vel=0, inn=0.5, out=0.5)]
            if last and last_landing:
                seg.append(K(f1, 0.0, vel=0))
            else:
                seg += [K(f1 - 4, 0.0, vel=0, out=0.5), K(f1 + 0.6, -W - 6.0, vin=-v, inn=0.35)]
            pan.append(seg)
    R9.keyed_cut(r.orbit, 'rotation_euler', 2, orb)
    R9.keyed_cut(r.elev, 'rotation_euler', 1, ele)
    R9.keyed_cut(r.mover, 'location', 0, dis, deg=False)
    R9.keyed_cut(r.target, 'location', 0, tx, deg=False)
    R9.keyed_cut(r.target, 'location', 2, tzz, deg=False)
    R9.keyed_cut(r.cam.data, 'lens', 0, lens, deg=False)
    R9.keyed_cut(r.cam, 'rotation_euler', 2, bank)
    if pans:
        R9.keyed_cut(r.cam, 'rotation_euler', 1, pan)
    return r


RUSH4 = [(1, 22, (165, 70), (13, 10), (8.6, 7.6), (0.0, 1.2), 24, (14, 3)),
         (23, 44, (60, -10), (66, 30), (14.0, 7.6), (0.8, 0.8), 20, (10, 2)),
         (45, 66, (25, -75), (6, 6), (5.6, 5.6), (0.6, 0.9), 18, (16, 4)),
         (67, 90, (160, 40), (16, 9), (9.5, 6.6), (0.0, 1.2), 28, (18, 0))]
RUSH4_LAND = [K(67, 160, vout=-11.0, out=0.18), K(81, 46, vel=-1.0, inn=0.42, out=0.15), K(90, 40, vin=-0.15, inn=0.6)]


@shot('A38-1', 'Hard Cut Rush, Whip Through', 'KX033', 'A38', 'The four set-ups on Inverse S curves: each whips in, slows on its angle and whips out, cutting at full speed.', mb_pos='START')
def A38_1(M):
    whip_cuts(M, RUSH4, strength=2, last_landing=RUSH4_LAND)
    return dict(what='A38 smoothed out the way you suggested: every move now runs on an Inverse S, fast at both ends and slow in the middle, so each shot whips in, settles on its angle, then whips out, and the cut lands where both sides are at full speed sweeping the same way. The blur covers the change of camera.',
                recipe=['Same four set-ups (whip round the back, dive onto the front, low whip across the bucket, slingshot onto the hero angle)',
                        'Orbit, elevation and distance on Inverse S 2 in each set-up (2.6x average speed at the ends, 0.15x in the middle); about 270 deg/s at every cut',
                        'Each set-up keeps moving through its last frame (its last key sits 0.6 frame later), Shutter Position Start, so both sides of a cut blur; the last one brakes into a drift'],
                _names=BANK)


@shot('A38-2', 'Hard Cut Rush, Whip Pans', 'KX033', 'A38', 'Stronger: Inverse S 3, plus a whip pan into and out of every set-up, like A16d.', mb_pos='START')
def A38_2(M):
    whip_cuts(M, RUSH4, strength=3, last_landing=RUSH4_LAND, pans=(28.0, 10.0))
    return dict(what='The same four set-ups with harder whips: Inverse S 3 (4.4x average at the ends) and a whip pan on the camera at every cut, whipping out of one angle and into the next the same way, so the cuts disappear into the motion.',
                recipe=['Orbit, elevation and distance on Inverse S 3 per set-up', 'Pan on the camera: whips in from 28 deg at 10 deg/frame, settles in 7 frames, whips out over the last 4 frames (A16d style)',
                        'Shutter Position Start; the last set-up brakes into a drift'],
                _names={**BANK, ('CAM', 'rotation_euler', 1): ('Whip pan', 'deg')})


RUSH6 = [(1, 30, (170, 70), (12, 12), (8.2, 8.2), (0.0, 1.2), 24, (14, 3)),
         (31, 60, (60, -20), (58, 28), (12.0, 7.2), (0.7, 0.9), 20, (10, 2)),
         (61, 90, (-10, -110), (5, 5), (5.8, 5.8), (0.5, 0.9), 18, (16, 4)),
         (91, 120, (260, 170), (24, 14), (9.0, 7.6), (-0.6, 1.4), 28, (14, 3)),
         (121, 150, (120, 25), (3, 3), (6.2, 6.2), (0.8, 0.8), 16, (18, 4)),
         (151, 180, (330, 240), (34, 20), (10.0, 8.2), (0.0, 1.2), 24, (14, 3))]


@shot('A38-3', 'Hard Cut Rush, Loop', 'KX033', 'A38', 'Six whip-through set-ups over 180 frames; the last whips out into the first, so it loops.', mb_pos='START', frames=180)
def A38_3(M):
    whip_cuts(M, RUSH6, strength=2)
    return dict(what='A longer rush that loops: six set-ups of 30 frames, each on an Inverse S, all sweeping the same way. The last one whips out exactly like the others, straight into the first, so the loop point is just another cut.',
                recipe=['Set-ups: whip round the back, dive, low whip across the front, rear three-quarter, floor-level whip at 16 mm, high whip',
                        'Inverse S 2 on orbit, elevation and distance; about 200-280 deg/s at every cut; lens per set-up 16-28 mm',
                        'Shutter Position Start, each set-up still moving on its last frame; 180 frames'],
                _names=BANK)


# =============================================================================== A39: snap orbits
def snap_keys(a0, snaps, step, drift, f_end):
    """Orbit keys: a slow drift between snaps, each snap (s0, s1) adds `step` deg, all slopes matched (no stops)."""
    a, fp = a0, 1
    ks = [K(1, a, vel=drift)]
    for s0, s1 in snaps:
        a += drift * (s0 - fp)
        ks.append(K(s0, a, vel=drift, out=0.3))
        a += step
        ks.append(K(s1, a, vel=drift, inn=0.45))
        fp = s1
    a += drift * (f_end - fp)
    ks.append(K(f_end, a, vel=drift))
    return ks


def stepped(levels, snaps, f_end, drift=0.0, start=None):
    """A value that changes during each snap (levels[0] before the first, levels[k] after snap k) and drifts between."""
    v = levels[0] if start is None else start
    ks = [K(1, v, vel=drift)]
    fp = 1
    for k, (s0, s1) in enumerate(snaps):
        v += drift * (s0 - fp)
        ks.append(K(s0, v, vel=drift, out=0.3))
        v = levels[k + 1]
        ks.append(K(s1, v, vel=drift, inn=0.45))
        fp = s1
    ks.append(K(f_end, v + drift * (f_end - fp), vel=drift))
    return ks


def snap_bank(snaps, f_end, lean=-10.0):
    ks = [K(1, 0.0, vel=0)]
    for s0, s1 in snaps:
        ks += [K(s0, 0.0, vel=0, out=0.5), K(s0 + 4, lean, vel=0, inn=0.5, out=0.5), K(s1 + 2, 0.0, vel=0, inn=0.5)]
    ks.append(K(f_end, 0.0, vel=0))
    return ks


@shot('A39-1', 'Snap Orbit, 360 Loop', 'JLG450AJ', 'A39', 'Four snaps of 86 deg with drifting holds make exactly one turn, so it loops; each snap pushes in and the hold eases back out.')
def A39_1(M):
    snaps, drift = [(6, 14), (28, 36), (51, 59), (73, 81)], 0.25
    step = (360.0 - drift * (90 - 32)) / 4
    r = SL.orbit_rig(M, az=15, dist=8.6, height=1.5, target=(0.4, 0, 1.0), lens=28, shake=True)
    SL.anim(r.orbit, 'rotation_euler', 2, snap_keys(15.0, snaps, step, drift, 91))
    holds = [s1 for _, s1 in snaps]
    nxt = [s0 for s0, _ in snaps[1:]] + [snaps[0][0] + 90]
    rates = [1.0 / (b - a) for a, b in zip(holds, nxt)]
    d_hi, d_lo = 8.8, 7.8
    d1 = d_lo + (1 + 90 - holds[-1]) * rates[-1]
    dk = [K(1, d1, vel=rates[-1])]
    prev_rate = rates[-1]
    for (s0, s1), rate in zip(snaps, rates):
        dk += [K(s0, d_hi, vel=prev_rate, out=0.3), K(s1, d_lo, vel=rate, inn=0.45)]
        prev_rate = rate
    dk.append(K(91, d1, vel=rates[-1]))
    SL.anim(r.mover, 'location', 0, dk, deg=False)
    SL.anim(r.cam, 'rotation_euler', 2, snap_bank(snaps, 91))
    return dict(what='The snap orbit as a full turn that loops: four 86 deg snaps, each about a third of a second, with slow drifting holds between that add up to exactly 360 deg, so it lands back on frame 1. Each snap pushes in a metre and the hold drifts back out, so the distance repeats too.',
                recipe=[f'Snaps f6-14, f28-36, f51-59, f73-81 of {step:.1f} deg each; drift 0.25 deg/frame between (never a dead stop); keyed to f91 = f1 + 360 deg',
                        'Distance 8.8 -> 7.8 m on each snap, easing back out to 8.8 m through the hold; 10 deg lean on each snap', '28 mm, 1.5 m up'],
                _names=BANK)


@shot('A39-2', 'Snap Orbit, Up and Down', 'KX033', 'A39', 'Three snaps that also jump height: low, up high, back down low, up again.')
def A39_2(M):
    snaps, drift = [(10, 18), (38, 46), (66, 74)], 0.2
    r = SL.orbit_rig(M, az=200, dist=9.0, height=0.7, target=(0, 0, 1.1), lens=24, shake=True)
    SL.anim(r.orbit, 'rotation_euler', 2, snap_keys(200.0, snaps, 95.0, drift, 90))
    SL.anim(r.mover, 'location', 2, stepped([0.7, 3.4, 0.6, 3.0], snaps, 90, drift=0.002), deg=False)
    SL.anim(r.mover, 'location', 0, stepped([9.0, 8.0, 7.0, 6.2], snaps, 90, drift=-0.004), deg=False)
    SL.anim(r.cam, 'rotation_euler', 2, snap_bank(snaps, 90))
    return dict(what='The snap orbit with height: every snap round the excavator also throws the camera up or down, from just off the floor to 3.4 m and back, closing in a step each time.',
                recipe=['Three 95 deg snaps (f10-18, f38-46, f66-74), slow drift between', 'Height 0.7 -> 3.4 -> 0.6 -> 3.0 m and distance 9 -> 8 -> 7 -> 6.2 m, changing during the snaps',
                        '10 deg lean on each snap; 24 mm'],
                _names=BANK)


@shot('A39-3', 'Snap Orbit, Punch', 'SCL1000', 'A39', 'Three snaps round the loader, each with a zoom punch that lands and eases back.')
def A39_3(M):
    snaps, drift = [(10, 18), (38, 46), (66, 74)], 0.2
    r = SL.orbit_rig(M, az=-40, dist=5.4, height=1.0, target=(0.1, 0, 0.6), lens=20, shake=True)
    SL.anim(r.orbit, 'rotation_euler', 2, snap_keys(-40.0, snaps, 95.0, drift, 90))
    lk = [K(1, 20.0, vel=0)]
    for s0, s1 in snaps:
        lk += [K(s0, 20.0, vel=0, out=0.35), K(s0 + 7, 31.0, vel=0, inn=0.3, out=0.4), K(s0 + 22, 21.0, vel=0, inn=0.5, out=0.4)]
    lk.append(K(90, 20.4, vel=0))
    SL.anim(r.cam.data, 'lens', 0, lk, deg=False)
    SL.anim(r.cam, 'rotation_euler', 2, snap_bank(snaps, 90))
    return dict(what='The snap orbit on the loader with a zoom punch on every snap: it whips 95 deg round while the lens slams in from 20 to 31 mm, lands, and eases back out through the hold.',
                recipe=['Three 95 deg snaps (f10-18, f38-46, f66-74), drift between', 'Lens 20 -> 31 mm over the 7 frames of each snap, easing back to 21 mm over the next 15',
                        '5.4 m out, 1 m up; 10 deg lean on each snap'],
                _names=BANK)


@shot('A39-4', 'Snap Orbit, 360 Loop, Long', 'KX033', 'A39', 'Six snaps of 56 deg over 180 frames make one seamless turn, pushing in and out and stepping up and down.', frames=180)
def A39_4(M):
    snaps, drift = [(8, 16), (38, 46), (68, 76), (98, 106), (128, 136), (158, 166)], 0.2
    step = (360.0 - drift * (180 - 48)) / 6
    r = SL.orbit_rig(M, az=30, dist=8.6, height=1.0, target=(0, 0, 1.1), lens=24, shake=True)
    SL.anim(r.orbit, 'rotation_euler', 2, snap_keys(30.0, snaps, step, drift, 181))
    SL.anim(r.mover, 'location', 0, stepped([8.6, 7.0, 8.6, 7.0, 8.6, 7.0, 8.6], snaps, 181), deg=False)
    SL.anim(r.mover, 'location', 2, stepped([1.0, 2.6, 1.0, 2.6, 1.0, 2.6, 1.0], snaps, 181), deg=False)
    SL.anim(r.cam, 'rotation_euler', 2, snap_bank(snaps, 181))
    return dict(what='The snap orbit stretched to 180 frames as one seamless turn: six snaps round the excavator, alternately pushing in and stepping up, then pulling out and dropping back, so the last hold flows into the first.',
                recipe=[f'Six snaps of {step:.1f} deg every 30 frames, drift 0.2 deg/frame between; keyed to f181 = f1 + 360 deg',
                        'Distance alternates 8.6 / 7.0 m and height 1.0 / 2.6 m with the snaps', '10 deg lean on each snap; 24 mm, 180 frames'],
                _names=BANK)


# =============================================================================== A42: fast start, smooth slow-down
def track_creep(M, pkeys, x0, x1, z_expr='0.18', tz_expr='1.1'):
    r = SL.free_camera(M, lens=16, target=(x0 + 3.2, 0.25, 1.1))
    r.cam.parent = r.base
    p = SL.progress(pkeys)
    SL.progress_driver(r.cam, 'location', 0, LERP(x0, x1), p)
    SL.anim(r.cam, 'location', 1, [K(1, 1.26)], deg=False)
    SL.progress_driver(r.cam, 'location', 2, z_expr, p)
    SL.progress_driver(r.target, 'location', 0, LERP(x0 + 3.2, x1 + 3.2), p)
    SL.progress_driver(r.target, 'location', 2, tz_expr, p)
    return r


@shot('A42-1', 'Track Creep, Glide', 'KX033', 'A42', 'Slower and smoother: it arrives fast on frame 1 and glides to a slow creep.')
def A42_1(M):
    A = A_(90)
    track_creep(M, [K(1, 0.0, vout=2.4 * A, out=0.25), K(90, 1.0, vin=0.1 * A, inn=0.65)], -2.6, 0.5)
    return dict(what='The track creep the way you described: it bursts in already moving fast along the track, then slows smoothly the whole way to a slow creep, over a shorter distance than A42.',
                recipe=['Camera 18 cm off the floor, half a metre off the left track; 3.1 m (A42: 3.7 m)', 'One Progress curve: 2.4x average speed on frame 1, slowing smoothly to 10 % at the end', '16 mm'])


@shot('A42-2', 'Track Creep, Glide and Rise', 'KX033', 'A42', 'A stronger glide over 2.6 m, rising a little at the end to bring the cab and boom in.')
def A42_2(M):
    A = A_(90)
    track_creep(M, [K(1, 0.0, vout=2.8 * A, out=0.22), K(90, 1.0, vin=0.06 * A, inn=0.72)], -2.6, 0.0,
                z_expr='0.18 + 0.24 * p * p', tz_expr='1.1 + 0.4 * p')
    return dict(what='An even softer landing: a fast start that glides down to almost nothing, and as it slows the camera lifts a little and tilts up, so it settles on the cab and boom towering over the track.',
                recipe=['2.6 m along the track; 2.8x average speed on frame 1, 6 % at the end', 'Height 0.18 -> 0.42 m and aim 1.1 -> 1.5 m, both easing in toward the end', '16 mm'])


# =============================================================================== A44: dolly zoom with camera movement
@shot('A44-1', 'Close Dolly Zoom, Orbit', 'KX033', 'A44', 'The cab dolly zoom while the camera also swings 55 deg round the cab.')
def A44_1(M):
    cb = M.P('cab')
    d0, d1, l0 = 1.9, 8.6, 14.0
    r = SL.orbit_rig(M, az=125, dist=d0, height=1.9, target=(cb.x, cb.y, 1.75), lens=l0, pivot=(cb.x, cb.y))
    p = R6.s_land()
    SL.progress_driver(r.mover, 'location', 0, LOG(d0, d1), p)
    SL.progress_driver(r.cam.data, 'lens', None, f'{l0 / d0:.5f} * {LOG(d0, d1)}', p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(125.0, 70.0, rad=True), p)
    return dict(what='A44 with movement: the same dolly zoom on the cab (it holds its size while the background stretches and compresses), but the camera also swings round the cab as it pulls back, so the boom and floor slide across behind it.',
                recipe=[f'Pull back {d0} -> {d1} m in ratio space with the lens at distance x {l0 / d0:.2f} ({l0:.0f} -> {l0 * d1 / d0:.0f} mm)', 'Orbit 125 -> 70 deg round the cab on the same Progress curve',
                        '1.9 m up; slow start, still moving at the end'])


@shot('A44-2', 'Close Dolly Zoom, Crane', 'KX033', 'A44', 'The dolly zoom while the camera rises from 1.2 m to 4.2 m, tipping to look down on the cab.')
def A44_2(M):
    cb = M.P('cab')
    d0, d1, l0, h0, h1, tzc = 1.9, 8.0, 14.0, 1.2, 4.2, 1.75
    D0 = math.hypot(d0, h0 - tzc)
    r = SL.orbit_rig(M, az=125, dist=d0, height=h0, target=(cb.x, cb.y, tzc), lens=l0, pivot=(cb.x, cb.y))
    p = R6.s_land()
    dx, hx = LOG(d0, d1), LERP(h0, h1)
    SL.progress_driver(r.mover, 'location', 0, dx, p)
    SL.progress_driver(r.mover, 'location', 2, hx, p)
    SL.progress_driver(r.cam.data, 'lens', None, f'{l0 / D0:.5f} * sqrt(pow({dx}, 2) + pow(({hx}) - {tzc}, 2))', p)
    return dict(what='The dolly zoom on the cab while craning up: the camera pulls back and rises at once, the lens zooming to hold the cab the same size, so the scene behind it compresses while the view tips over to look down on the cab.',
                recipe=[f'Pull back {d0} -> {d1} m (ratio space) while rising {h0} -> {h1} m', f'Lens tracks the true distance to the cab ({l0:.0f} mm at the start), so the cab holds its size',
                        'Slow start, still moving at the end'])


@shot('A44-3', 'Close Dolly Zoom, Platform', 'JLG450AJ', 'A44', 'The dolly zoom on the lift platform, starting at the rail with 14 mm and swinging round as it pulls back.')
def A44_3(M):
    pl = M.P('platform')
    d0, d1, l0 = 1.5, 7.5, 14.0
    r = SL.orbit_rig(M, az=40, dist=d0, height=1.6, target=(pl.x, pl.y, 1.2), lens=l0, pivot=(pl.x, pl.y))
    p = R6.s_land()
    SL.progress_driver(r.mover, 'location', 0, LOG(d0, d1), p)
    SL.progress_driver(r.cam.data, 'lens', None, f'{l0 / d0:.5f} * {LOG(d0, d1)}', p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(40.0, 85.0, rad=True), p)
    return dict(what='The same trick on the lift: it starts right at the platform rail with a 14 mm lens, then pulls back while zooming in and swinging round, so the platform holds its size while the boom and turntable slide in behind and stack up.',
                recipe=[f'Pivot at the platform, pull back {d0} -> {d1} m with the lens at distance x {l0 / d0:.2f} ({l0:.0f} -> {l0 * d1 / d0:.0f} mm)', 'Orbit 40 -> 85 deg, 1.6 m up',
                        'Slow start, still moving at the end'])


# =============================================================================== A45: push past on the other machines
@shot('A45-1', 'Bucket Push Past', 'KX033', 'A45', 'A45 on the excavator: 14 mm skimming past the bucket and turning to look back up the arm.')
def A45_1(M):
    r = SL.free_camera(M, lens=14, target=(1.6, -0.2, 0.3))
    r.cam.parent = r.base
    p = R6.s_land()
    path = R9.SmoothPath([(5.6, -2.3, 0.8), (4.0, -1.35, 0.7), (2.6, -1.0, 0.65), (1.2, -1.1, 0.75), (0.0, -1.45, 0.95)])
    R9.key_path(r.cam, r.target, path, p, lambda fr: tuple(Vector((1.6, -0.2, 0.3)).lerp(Vector((-1.4, 0.1, 1.8)), sstep(0.15, 0.85, fr))))
    return dict(what='The rail push-past on the excavator: a 14 mm lens skims past the side of the bucket, which swells and rushes by just outside the frame edge, while the camera turns to look back along the arm and boom to the cab.',
                recipe=[f'Smooth {path.total:.1f} m path at 0.65-0.95 m up, passing about 0.6 m outside the bucket and 0.4 m from the arm',
                        'Aim slides from the bucket to the cab as it passes', '14 mm; slow start, still moving at the end'])


@shot('A45-2', 'Bucket Edge Push Past', 'SCL1000', 'A45', 'A45 on the loader: skimming past the bucket corner and turning to look back along the arms.')
def A45_2(M):
    r = SL.free_camera(M, lens=14, target=(1.0, 0.0, 0.25))
    r.cam.parent = r.base
    p = R6.s_land()
    path = R9.SmoothPath([(4.2, 1.9, 0.75), (2.8, 1.15, 0.6), (1.6, 0.85, 0.55), (0.6, 0.95, 0.65), (-0.4, 1.2, 0.8)])
    R9.key_path(r.cam, r.target, path, p, lambda fr: tuple(Vector((1.0, 0.0, 0.25)).lerp(Vector((-0.6, 0.0, 1.0)), sstep(0.15, 0.85, fr))))
    return dict(what='The push-past on the loader: the lens skims the corner of the bucket, which rushes by huge at the edge of the frame, and the camera swings round to look back along the loader arms to the cab.',
                recipe=[f'Smooth {path.total:.1f} m path at 0.55-0.8 m up, passing about 0.4 m outside the bucket corner', 'Aim slides from the bucket to the cab', '14 mm; slow start, still moving at the end'])


# =============================================================================== O2b: harder whips, steadier middle
def whip_keys(E, m, fa, h1, h2, hm, n=90):
    """A five-key Inverse S: E x average speed at both ends, decaying fast into a steady drift at m x average through the
    middle (keys fitted to v ~ m + (E - m)(exp(-t/tau) + exp(-(1 - t)/tau)), max speed error about 0.05 x average)."""
    N = n - 1
    tau = (1 - m) / (2 * (E - m))
    area = m + (E - m) * 2 * tau * (1 - math.exp(-1 / tau))
    k = 1.0 / area
    v = lambda t: k * (m + (E - m) * (math.exp(-t / tau) + math.exp(-(1 - t) / tau)))
    P = lambda t: k * (m * t + (E - m) * tau * ((1 - math.exp(-t / tau)) + (math.exp(-(1 - t) / tau) - math.exp(-1 / tau))))
    A = 1.0 / N
    ta = (fa - 1) / N
    return [K(1, 0.0, vout=v(0) * A, out=h1), K(fa, P(ta), vel=v(ta) * A, inn=h2, out=hm), K(1 + N / 2, 0.5, vel=v(0.5) * A, inn=hm, out=hm),
            K(n + 1 - fa, 1 - P(ta), vel=v(ta) * A, inn=hm, out=h2), K(n, 1.0, vin=v(0) * A, inn=h1)]


def scaled(keys, a, b):
    """Map 0..1 keys onto a..b (values and slopes)."""
    s = b - a
    return [K(k.f, a + s * k.v, vin=None if k.vin is None else s * k.vin, vout=None if k.vout is None else s * k.vout, inn=k.inn, out=k.out) for k in keys]


def o2b_iter(M, E, m, fa, h1, h2, hm):
    r = R2._s_orbit(M)
    SL.anim(r.orbit, 'rotation_euler', 2, scaled(whip_keys(E, m, fa, h1, h2, hm), -90.0, 90.0))
    return r


@shot('O2b-1', 'S-Orbit 180, Inverse, Sharper Ends', 'JLG450AJ', 'O2b', 'Whips in and out at 6x average speed (O2b: 4.4x), then a steady drift through the front instead of a near-stop.', family='O')
def O2b_1(M):
    o2b_iter(M, 6.0, 0.30, 18, 0.25, 0.40, 0.30)
    return dict(what='O2b with more speed at both ends and a smoother middle: it whips in from the side at 6x average speed, sheds the speed quickly, then drifts through the front at a steady 0.3x instead of nearly stopping and starting again (O2b dipped to 0.08x).',
                recipe=['Orbit -90 -> +90 deg on a five-key Inverse S: 6x average speed at both ends, down to about 1.4x by f10, a steady 0.3x from about f25 to f65',
                        'Keys at f1, f18, f45.5, f73 and f90, slopes matched, so the speed changes smoothly the whole way', '35 mm, 2.0 m up, as O2b'])


@shot('O2b-2', 'S-Orbit 180, Inverse, Whip Ends', 'JLG450AJ', 'O2b', 'Even harder: 8.5x at the ends, the whip over in about 10 frames, then a long steady drift.', family='O')
def O2b_2(M):
    o2b_iter(M, 8.5, 0.40, 16, 0.20, 0.50, 0.30)
    return dict(what='The most extreme version: a real whip in at 8.5x average speed that is over in about ten frames, a long, even glide through the front at 0.4x, and a whip out the same way.',
                recipe=['Five-key Inverse S: 8.5x at both ends, under 1x by f10, a steady 0.4x from about f18 to f72', 'About 410 deg/s on the first frame, 19 deg/s through the middle; the motion blur streaks the whips',
                        '35 mm, 2.0 m up'])


@shot('O2b-3', 'S-Orbit 180, Inverse, Sharper Ends, Push', 'JLG450AJ', 'O2b', 'The 6x version with a slow push-in through the front, so the middle still moves forward.', family='O')
def O2b_3(M):
    r = o2b_iter(M, 6.0, 0.30, 18, 0.25, 0.40, 0.30)
    d = r.mover.location.x
    SL.anim(r.mover, 'location', 0, [K(1, d, vel=0, out=0.45), K(45.5, d * 0.88, vel=0, inn=0.45, out=0.45), K(90, d, vel=0, inn=0.45)], deg=False)
    return dict(what='O2b-1 with a gentle push: as the orbit settles into its drift through the front, the camera eases in 12 % and back out again before whipping away, so the slow middle still has life.',
                recipe=['Orbit as O2b-1 (6x at the ends, steady 0.3x through the middle)', f'Distance {d:.1f} -> {d * 0.88:.1f} m at f45 -> {d:.1f} m, a smooth breath in and out',
                        '35 mm, 2.0 m up'])


@shot('O2b-4', 'S-Orbit 180, Inverse, Low and Wide', 'JLG450AJ', 'O2b', 'The 7x whip from low with a 24 mm lens, so the ends feel faster still.', family='O')
def O2b_4(M):
    t = (0, 0, 1.0)
    d = SL.fit_orbit(M, 24, range(-90, 91, 10), 1.0, t, fill=0.8)
    r = SL.orbit_rig(M, az=-90, dist=d, height=1.0, target=t, lens=24)
    SL.anim(r.orbit, 'rotation_euler', 2, scaled(whip_keys(7.0, 0.35, 16, 0.25, 0.40, 0.30), -90.0, 90.0))
    return dict(what='The same idea from lower and closer with a wider lens: 7x average speed at the ends and a steady 0.35x drift through the front, 1 m up at 24 mm, so the floor rushes past on the whips.',
                recipe=['Five-key Inverse S: 7x at both ends, a steady 0.35x from about f22 to f68', f'24 mm at {d:.1f} m, 1.0 m up (O2b: 35 mm, 2.0 m up)', 'Orbit -90 -> +90 deg'])


# =============================================================================== new: 180-frame drone loops
@shot('A46', 'Racetrack Loop', 'JLG450AJ', None, 'A drone lap round the lift: a fast close pass down one side, a wide banked turn, high down the other side, a low hairpin. Loops.', kind='new', frames=180)
def A46(M):
    pts = [(-5, 3.0, 1.0), (0, 3.0, 0.9), (5, 3.1, 1.1), (8.6, 2.0, 2.0), (9.6, -0.4, 2.8), (8.0, -3.2, 3.2), (4.0, -5.4, 3.0),
           (-1.0, -5.8, 2.4), (-5.4, -4.6, 1.6), (-8.6, -2.2, 1.0), (-8.8, 1.2, 0.9), (-7.4, 2.8, 0.9)]
    r = fpv_loop(M, pts, 180, lambda fr, pos, tan: (0.4, 0.0, 1.0), lens=18, bank_k=0.45, max_bank=28.0, corner=0.6)
    return dict(what='One lap of a drone circuit round the lift in 180 frames: a fast pass 1.8 m off the near side at head height, a wide climbing turn round the platform, a high run down the far side, then a low hairpin round the back into the next pass. Position, aim and bank all repeat, so it loops seamlessly.',
                recipe=[f'Closed curvature-smooth path, {r.path_length:.0f} m per lap; {r.min_speed:.0f}-{r.peak_speed:.0f} m/s, slower in the tight turns',
                        f'Banks into the turns up to {r.max_bank:.0f} deg; looks at the lift the whole way', '18 mm, 180 frames; frame 180 runs into frame 1'],
                _names=FPV_NAMES)


@shot('A47', 'Rollercoaster Orbit', 'JLG450AJ', None, 'Two fast laps that rise and dive three times: 7 m crests, dives to 0.8 m close in. Loops.', kind='new', frames=180)
def A47(M):
    r = SL.orbit_rig(M, az=200, dist=8.5, height=4.0, target=(0.4, 0, 1.0), lens=20, shake=True)
    p = loop_progress(180)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(200.0, 920.0, rad=True), p)
    SL.progress_driver(r.mover, 'location', 2, '4.0 + 3.2 * cos(p * 6 * pi)', p)
    SL.progress_driver(r.mover, 'location', 0, '8.5 + 1.8 * cos(p * 6 * pi)', p)
    SL.progress_driver(r.cam, 'rotation_euler', 2, 'radians(-12.0 - 10.0 * sin(p * 6 * pi))', p)
    return dict(what='A rollercoaster round the lift: two laps at speed, cresting three times at 7 m up and 10 m out, then diving to 0.8 m and swinging in close, leaning harder on every dive. The crests land in different places each lap, and the end meets the start.',
                recipe=['Orbit 200 -> 920 deg (two laps) Linear to f181 = f1, about 14 m/s', 'Height 0.8-7.2 m and distance 6.7-10.3 m on three cosine cycles (low is close)',
                        'Lean 2-22 deg, strongest on the dives; 20 mm, 180 frames'],
                _names={('CAM', 'rotation_euler', 2): ('Lean', 'deg')})


@shot('A48', 'Yo-Yo Orbit', 'SCL1000', None, 'A full turn while blasting out to 13 m and diving back in to 2.8 m four times. Loops.', kind='new', frames=180)
def A48(M):
    r = SL.orbit_rig(M, az=20, dist=2.8, height=0.8, target=(0.1, 0, 0.55), lens=18, shake=True)
    p = loop_progress(180)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(20.0, 380.0, rad=True), p)
    SL.progress_driver(r.mover, 'location', 0, '2.8 * pow(13.0 / 2.8, 0.5 - 0.5 * cos(p * 8 * pi))', p)
    SL.progress_driver(r.mover, 'location', 2, '0.8 * pow(6.5 / 0.8, 0.5 - 0.5 * cos(p * 8 * pi))', p)
    SL.anim(r.cam, 'rotation_euler', 2, [K(1, -8.0)])
    return dict(what='Like A35 Dronie Blast on a loop: four times in one turn round the loader the drone blasts back and up from right at the bucket to 13 m out and 6.5 m up, then dives straight back in, each time from a new angle. It ends where it started.',
                recipe=['Orbit 20 -> 380 deg Linear to f181 = f1', 'Distance 2.8 <-> 13 m and height 0.8 <-> 6.5 m in ratio space, four cycles, so the size changes at an even rate',
                        '8 deg lean; 18 mm, 180 frames'],
                _names={('CAM', 'rotation_euler', 2): ('Lean', 'deg')})


@shot('A49', 'Barrel Roll Loop', 'SCL1000', None, 'Two laps round the loader with a full barrel roll on each, weaving up and down. Loops.', kind='new', frames=180)
def A49(M):
    r = SL.orbit_rig(M, az=-20, dist=4.2, height=1.6, target=(0.1, 0, 0.6), lens=20, shake=True)
    p = loop_progress(180)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(-20.0, 700.0, rad=True), p)
    SL.progress_driver(r.mover, 'location', 2, '1.6 + 0.9 * sin(p * 4 * pi)', p)
    SL.progress_driver(r.mover, 'location', 0, '4.2 + 0.6 * cos(p * 4 * pi)', p)
    SL.anim(r.cam, 'rotation_euler', 2, [K(1, -10.0, vel=0), K(22, -10.0, vel=0, out=0.5), K(58, 350.0, vel=0, inn=0.5), K(112, 350.0, vel=0, out=0.5),
                                         K(148, 710.0, vel=0, inn=0.5), K(181, 710.0, vel=0)])
    return dict(what='A9b\'s barrel roll as a looping drone move: two fast laps round the loader, weaving up and down, and on each lap the frame does a full 360 deg roll. The rolls add up to two full turns, so the end matches the start.',
                recipe=['Orbit -20 -> 700 deg (two laps) Linear to f181 = f1, 0.7-2.5 m up, 3.6-4.8 m out', 'A full roll f22-f58 and again f112-f148 (360 deg in 1.5 s), level lean of 10 deg between',
                        '20 mm, 180 frames'],
                _names={('CAM', 'rotation_euler', 2): ('Roll', 'deg')})


@shot('A50', 'Slingshot Loop', 'KX033', None, 'A24\'s slingshot twice over: wind up, whip a full turn, brake, wind up again. Loops.', kind='new', frames=180)
def A50(M):
    r = SL.orbit_rig(M, az=40, dist=6.2, height=1.2, target=(0, 0, tz(M)), lens=28, shake=True)
    orb, dis, hei, bank = [], [], [], []
    for c in range(2):
        o, a = 90 * c, 40.0 - 360.0 * c
        orb += [K(1 + o, a, vel=0, out=0.45), K(20 + o, a + 16, vel=0, inn=0.5, out=0.42), K(50 + o, a + 16 - 352, vel=-1.2, inn=0.42, out=0.15)]
        dis += [K(1 + o, 6.2, vel=0.03, out=0.4), K(20 + o, 10.5, vel=0, inn=0.5, out=0.42), K(50 + o, 5.6, vel=-0.012, inn=0.42, out=0.3)]
        hei += [K(1 + o, 1.2, vel=0.01, out=0.4), K(20 + o, 2.5, vel=0, inn=0.5, out=0.42), K(50 + o, 1.0, vel=-0.003, inn=0.42, out=0.3)]
        bank += [K(1 + o, 0.0, vel=0), K(22 + o, 0.0, vel=0, out=0.5), K(36 + o, 24.0, vel=0, inn=0.5, out=0.5), K(56 + o, 0.0, vel=0, inn=0.5)]
    orb.append(K(181, 40.0 - 720.0, vel=0, inn=0.6))
    dis.append(K(181, 6.2, vel=0.03, inn=0.5))
    hei.append(K(181, 1.2, vel=0.01, inn=0.5))
    bank.append(K(181, 0.0, vel=0))
    SL.anim(r.orbit, 'rotation_euler', 2, orb)
    SL.anim(r.mover, 'location', 0, dis, deg=False)
    SL.anim(r.mover, 'location', 2, hei, deg=False)
    SL.anim(r.cam, 'rotation_euler', 2, bank)
    return dict(what='The slingshot as a loop: it winds back and up, whips a full turn round the excavator closing in low and banking hard, brakes into a drift, and winds up again for a second whip. After two whips it is back where it started.',
                recipe=['Each 90-frame cycle: wind-up 16 deg back (f1-f20) while pulling out to 10.5 m, a 352 deg whip (f20-f50, peak about 470 deg/s) closing to 5.6 m, a 24 deg drift into the next wind-up',
                        'Keyed to f181 = f1 - 720 deg with matching slopes; 24 deg bank on the whips', '28 mm, 180 frames'],
                _names=BANK)


# =============================================================================== new: drone shots that loop through light
@shot('A51', 'Headlight Lap', 'KX033', None, 'Night FPV: the only light is a spotlight on the drone, two laps round the excavator, low then high. Loops.', kind='new', frames=180)
def A51(M):
    R6.dark_world()
    R6.stage_off()
    pts = [(-4.5, 3.2, 1.0), (0, 3.3, 0.9), (4.5, 3.2, 1.0), (7.4, 1.8, 1.4), (7.8, -1.2, 1.6), (5.4, -3.5, 1.5), (0, -3.7, 1.2),
           (-5.0, -3.4, 1.3), (-7.6, -1.0, 1.8), (-7.2, 1.8, 2.4),
           (-4.5, 3.6, 3.0), (0, 3.8, 3.4), (4.5, 3.6, 3.6), (7.8, 2.0, 3.8), (8.4, -1.4, 3.6), (5.8, -3.8, 3.0), (0, -4.0, 2.4),
           (-5.2, -3.6, 1.8), (-7.8, -1.2, 1.4), (-7.4, 1.6, 1.1)]
    r = fpv_loop(M, pts, 180, lambda fr, pos, tan: (0.0, 0.0, 1.0), lens=20, bank_k=0.45, max_bank=26.0, corner=0.5)
    L = R6.spot('L_Headlight', (0, 0, 0), 2600.0, 48.0, blend=0.35, soft=0.15)
    L.parent = r.cam
    L.location = (0.0, -0.08, 0.0)
    L.rotation_euler = (0.0, 0.0, 0.0)
    return dict(what='A night flight: the studio is dark and the only light is a spotlight fixed to the drone, so the excavator is lit only where the drone is looking, with hard shadows swinging round as it flies two laps, one low and one higher and wider. Everything repeats, so it loops.',
                recipe=[f'Closed path winding twice round the excavator, {r.path_length:.0f} m, {r.min_speed:.0f}-{r.peak_speed:.0f} m/s; banks up to {r.max_bank:.0f} deg',
                        'A 48 deg spot (2600 W) parented to the camera, pointing where it looks; stage lights off, black world', '20 mm, 180 frames; frame 180 runs into frame 1'],
                _names=FPV_NAMES)


def strobe(on_frames, off_after=1):
    """Constant keys: a 1-frame flash on each of on_frames (multiplier 1, then 0)."""
    out = []
    for f in on_frames:
        out += [(f, 1.0), (f + off_after, 0.0)]
    return out


@shot('A52', 'Strobe Pass', 'JLG450AJ', None, 'Out of black, a fast drone pass along the lift while strobes stutter it into view, light it for the pass, then strobe out to black. Loops.', kind='new', frames=180)
def A52(M):
    R6.dark_world()
    R6.stage_off()
    pts = [(30, 9, 5.5), (20, 6.2, 3.4), (11, 3.9, 2.0), (4.5, 3.0, 1.4), (-1.5, 3.0, 1.3), (-7.0, 2.7, 1.7), (-12.5, 1.0, 3.0),
           (-17.5, -2.5, 5.0), (-21.0, -7.0, 7.0)]
    A = A_(180)

    def aim(fr, pos, tan):
        x = 2.6 - 5.2 * sstep(0.32, 0.62, fr)
        return Vector((x, 0.0, 1.1)).lerp(Vector((0.4, 0.0, 1.0)), sstep(0.62, 0.85, fr))
    r = fpv_open(M, pts, [K(1, 0.0, vout=1.0 * A, out=0.3), K(90, 0.52, vel=1.15 * A, inn=0.35, out=0.35), K(180, 1.0, vin=0.8 * A, inn=0.35)],
                 aim, n=180, lens=20, bank_k=0.45, max_bank=24.0)
    lights = []
    for nm, side, x in (('L_StrobeL1', 'L', 2.2), ('L_StrobeL2', 'L', -2.2), ('L_StrobeR1', 'R', 2.2), ('L_StrobeR2', 'R', -2.2)):
        y = 4.5 if side == 'L' else -4.5
        lights.append((side, SL.area_light(nm, M.to_world((x, y, 3.0)), M.to_world((x * 0.4, 0, 1.0)), 0.0, 2.0, shape='DISK')))
    top = SL.area_light('L_StrobeTop', M.to_world((0, 0, 7.5)), M.to_world((0, 0, 0)), 0.0, 6.0, shape='RECTANGLE')
    # flashes alternate sides and speed up from f8 to the lock-on at f62, then slow down again out to f166:
    # black is only f167-f180 and f1-f7 round the seam
    A_in = strobe([8, 20, 30, 38, 44, 49, 53, 56, 58, 60])
    B_in = strobe([14, 25, 34, 41, 47, 51, 55, 57, 59, 61])
    A_out = [(118, 0.0)] + strobe([121, 125, 130, 137, 146, 158])
    B_out = [(119, 0.0)] + strobe([122, 127, 133, 141, 151, 166])
    for side, L in lights:
        seq = {}
        for f, m in (A_in if side == 'L' else B_in) + [(62, 1.0)] + (A_out if side == 'L' else B_out):
            seq[f] = m                                   # later entries win (the solid-on at f62 over a flash's off)
        SL.anim(L.data, 'energy', 0, [K(1, 0.0, interp='CONSTANT')] + [K(f, 700.0 * seq[f], interp='CONSTANT') for f in sorted(seq)], deg=False)
    SL.anim(top.data, 'energy', 0, [K(1, 0.0, interp='CONSTANT')] + [K(f, 1400.0 * m, interp='CONSTANT') for f, m in
                                                                    [(64, 1.0), (65, 0.3), (66, 1.0), (116, 0.0), (125, 0.7), (126, 0.0), (135, 0.5), (136, 0.0)]], deg=False)
    return dict(what='Black, then strobes: as the drone screams in toward the lift the lights stutter, left side, right side, faster and faster, until they lock on for the pass along its side; then they stutter out behind it and it flies on into black. Black at both ends, so it loops.',
                recipe=[f'Smooth {r.path_length:.0f} m pass 3 m off the side, {r.peak_speed:.0f} m/s at its fastest; the aim slides along the lift as it passes',
                        'Four 2 m disks either side and a 6 m panel overhead, Constant keys: single-frame flashes f8-f61 alternating sides and speeding up, solid f62-f117, flashes slowing out to f166, black f167-f7',
                        '20 mm, 180 frames'],
                _names=FPV_NAMES)


@shot('A53', 'Light Chase Orbit', 'SCL1000', None, 'Two fast laps in the dark; floor lights flare as the drone passes and fade behind it, a comet of light chasing round. Loops.', kind='new', frames=180)
def A53(M):
    R6.dark_world()
    R6.stage_off()
    r = SL.orbit_rig(M, az=0, dist=4.4, height=1.2, target=(0.1, 0, 0.55), lens=20, shake=True)
    p = loop_progress(180)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(0.0, 720.0, rad=True), p)
    SL.progress_driver(r.mover, 'location', 2, '1.2 + 0.35 * sin(p * 4 * pi)', p)
    SL.anim(r.cam, 'rotation_euler', 2, [K(1, -12.0)])
    n, rad, E = 12, 2.5, 160.0
    for i in range(n):
        az = i * 360.0 / n
        fp = 1 + 90.0 * az / 360.0
        L = R7.point_light(f'L_Chase{i}', (0, 0, 0), None, 0.0, radius=0.1, color=(1.0, 0.86, 0.7))
        L.location = M.to_world((rad * math.cos(math.radians(az)), rad * math.sin(math.radians(az)), 0.12))
        SL.anim(L.data, 'energy', 0, [K(fp - 6, 0.0, vel=0, out=0.4), K(fp - 3, E, vel=0, inn=0.4, out=0.25), K(fp + 26, 0.0, vel=0, inn=0.6),
                                      K(fp + 84, 0.0, vel=0)], deg=False, cycles='REPEAT')
    return dict(what='Two fast laps round the loader in the dark, with a ring of light-only floor lamps that flare up just as the drone reaches them and fade out behind it, so a comet of light chases round with the camera. The camera and the lights both repeat every lap, so it loops.',
                recipe=['Orbit 0 -> 720 deg Linear to f181 = f1, 4.4 m out, 0.85-1.55 m up, 12 deg lean; about 96 deg/s',
                        'Twelve warm floor lamps on a 2.5 m circle: each rises in 3 frames as the camera arrives and fades over a second; one 90-frame cycle with Cycles on each',
                        '20 mm, 180 frames'],
                _names={('CAM', 'rotation_euler', 2): ('Lean', 'deg')})


@shot('A54', 'Runway Rush', 'KX033', None, 'Out of black, the drone races down a runway of floor lights that pop on ahead of it; the top light bangs on, it swoops over the excavator\'s shoulder and carves round the front into black. Loops.', kind='new', frames=180)
def A54(M):
    R6.dark_world()
    R6.stage_off()
    R8.runway_stage()
    # Round-10 rework: the drone passes over the cab's shoulder (2.4 m to the side) instead of straight over it, so it can
    # look at the excavator the whole way without the view flipping; then a tight banked carve round the front, 6-7.5 m out.
    pts = [(-45, 0.4, 0.9), (-36, 0.3, 0.8), (-24, 0.3, 0.8), (-13, 0.2, 0.9), (-7.5, -0.2, 1.9), (-3.6, -1.4, 4.0), (0.4, -2.4, 4.8),
           (4.0, -2.8, 3.8), (5.8, -3.8, 2.6), (5.4, -5.8, 1.9), (2.8, -6.6, 1.6), (0.4, -6.4, 1.5)]
    A = A_(180)
    mach = Vector((0.3, 0.0, 0.9))
    r = fpv_open(M, pts, [K(1, 0.0, vout=1.1 * A, out=0.3), K(100, 0.64, vel=0.95 * A, inn=0.35, out=0.35), K(180, 1.0, vin=0.75 * A, inn=0.35)],
                 lambda fr, pos, tan: mach, n=180, lens=20, bank_k=0.45, max_bank=24.0, dir_sigma=2.0)
    xs = [r.pos_at[f].x for f in range(1, 181)]

    def first(cond):
        return next((f for f in range(1, 181) if cond(xs[f - 1])), 181)
    f_top = first(lambda x: x >= -9.5)
    for i, xk in enumerate([-34.0, -29.0, -24.0, -19.0, -14.0, -9.0]):
        f_on = max(4, first(lambda x, xk=xk: x >= xk - 9.0))
        f_off = min(first(lambda x, xk=xk: x >= xk + 3.0), f_top)
        for side, y in (('L', 2.2), ('R', -2.2)):
            floor_light(M, f'L_Way{side}{i}', xk, y, f_on, f_off=f_off, energy=170.0)
    S = max(M.length, M.height * 1.6, 3.5)
    top = SL.area_light('L_RushTop', M.to_world((0, 0, M.height + 4.0)), M.to_world((0, 0, 0)), 0.0, 1.3 * S, shape='RECTANGLE')
    E = 900.0
    fo = 160
    SL.anim(top.data, 'energy', 0, [K(1, 0.0, interp='CONSTANT')] + [K(f, E * m, interp='CONSTANT') for f, m in
                                                                    [(f_top, 1.0), (f_top + 1, 0.25), (f_top + 2, 1.0)] +
                                                                    [(fo + d, m) for d, m in ((0, 0.4), (1, 1.0), (3, 0.1), (4, 0.8), (6, 0.0), (8, 0.5), (9, 0.0))]], deg=False)
    return dict(what='Out of black, low and fast down a runway: pairs of floor lights pop on just ahead of the drone and go out behind it, so a pool of light races along with it toward the excavator. About 10 m out the top light bangs on and the runway goes dark; the drone swoops up and over the cab\'s shoulder looking down on it, dives round the front in a hard banked carve, and the light flickers out to black, back to the start of the loop.',
                recipe=[f'Smooth {r.path_length:.0f} m path, 0.8 m up along the runway, up over the cab\'s shoulder 4.2 m from it, then a banked carve round the front 6-7.5 m out; up to {r.peak_speed:.0f} m/s, always looking at the excavator',
                        f'Six pairs of light-only floor lamps, each on when the drone is 9 m away and off 3 m after it passes; top light on at f{f_top} as the last lamps go out, flickers out f{fo}-f{fo + 9}',
                        'Black at both ends, so it loops; 20 mm, 180 frames'],
                _names=FPV_NAMES)


ORDER = ['A18b-7', 'A18b-8', 'A18b-9', 'A18d-7', 'A18d-8', 'A32-1', 'A32-2', 'A32-3', 'A36-1', 'A36-2', 'A36-3', 'A36-4',
         'A37-1', 'A37-2', 'A37-3', 'A38-1', 'A38-2', 'A38-3', 'A39-1', 'A39-2', 'A39-3', 'A39-4', 'A42-1', 'A42-2',
         'A44-1', 'A44-2', 'A44-3', 'A45-1', 'A45-2', 'O2b-1', 'O2b-2', 'O2b-3', 'O2b-4',
         'A46', 'A47', 'A48', 'A49', 'A50', 'A51', 'A52', 'A53', 'A54']
assert sorted(ORDER) == sorted(SHOTS), set(ORDER) ^ set(SHOTS)
