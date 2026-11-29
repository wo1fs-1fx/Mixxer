"""
shots_r9.py - round 9 of Machine Shot Lab.

Your round-8 picks are locked. More iterations on the shots you left notes on (A18b, A18d, A24, A28, A30), and a new
batch: drone action shots in the spirit of A25 (A32-A37), high-motion moves (A38-A40) and up-close wide-lens
perspective shots (A41-A45).
"""
import math
from mathutils import Vector, Matrix
import bpy
from . import shotlab as SL
from . import presets as PR
from .shotlab import K, LOG, LERP
from . import shots_r5 as R5
from . import shots_r6 as R6
from . import shots_r7 as R7
from . import shots_r8 as R8

ROUND = 9
SHOTS = {}
tz = R6.tz
AVG = 1.0 / 89.0


def shot(sid, title, machine, base, note, family='A', props=(), mb_pos='CENTER', kind='iteration'):
    """base: the code this iterates on (None for a new shot); note: one line on what it does."""
    def deco(fn):
        SHOTS[sid] = dict(id=sid, fn=fn, title=title, machine=machine, family=family, res=(1280, 720), group=None,
                          panel=None, props=props, mb_pos=mb_pos, was=base, status=kind, base=base, note=note)
        return fn
    return deco


def sstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


# =============================================================================== shared: smooth paths, FPV camera
def bspline(pts, u):
    """Uniform cubic B-spline (C2: no curvature kinks) with clamped ends; u runs 0 .. len(pts) - 1.
    It passes through the first and last point and is pulled toward the others."""
    P = [pts[0], pts[0]] + list(pts) + [pts[-1], pts[-1]]
    nseg = len(P) - 3
    uu = u / (len(pts) - 1) * nseg
    i = max(0, min(int(math.floor(uu)), nseg - 1))
    t = uu - i
    b0 = (1 - t) ** 3 / 6
    b1 = (3 * t ** 3 - 6 * t ** 2 + 4) / 6
    b2 = (-3 * t ** 3 + 3 * t ** 2 + 3 * t + 1) / 6
    b3 = t ** 3 / 6
    return P[i] * b0 + P[i + 1] * b1 + P[i + 2] * b2 + P[i + 3] * b3


class SmoothPath:
    """B-spline through guide points, looked up by arc-length fraction (0..1; carries on straight beyond the ends)."""

    def __init__(self, pts, n=6000):
        self.pts = [Vector(p) for p in pts]
        m = len(self.pts)
        self.us = [i * (m - 1) / n for i in range(n + 1)]
        self.ps = [bspline(self.pts, u) for u in self.us]
        self.s = [0.0]
        for a, b in zip(self.ps, self.ps[1:]):
            self.s.append(self.s[-1] + (b - a).length)
        self.total = self.s[-1]
        self.p0, self.p1 = self._at(0.0), self._at(1.0)
        self.t0 = (self._at(0.002) - self.p0).normalized()
        self.t1 = (self.p1 - self._at(0.998)).normalized()

    def _at(self, frac):
        ts = max(0.0, min(1.0, frac)) * self.total
        lo, hi = 0, len(self.s) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if self.s[mid] < ts:
                lo = mid
            else:
                hi = mid
        seg = self.s[hi] - self.s[lo]
        w = 0.0 if seg < 1e-12 else (ts - self.s[lo]) / seg
        return bspline(self.pts, self.us[lo] + (self.us[hi] - self.us[lo]) * w)

    def at(self, frac):
        if frac > 1.0:
            return self.p1 + self.t1 * ((frac - 1.0) * self.total)
        if frac < 0.0:
            return self.p0 + self.t0 * (frac * self.total)
        return self._at(frac)


def fracs(p, f0=1, f1=90):
    """Progress value per frame f0-1 .. f1+1; one frame either side carries on at the end speed (for motion blur)."""
    core = {f: R7.prog_value(p, f) for f in range(f0, f1 + 1)}
    out = {f0 - 1: core[f0] - (core[f0 + 1] - core[f0]), f1 + 1: core[f1] + (core[f1] - core[f1 - 1])}
    out.update(core)
    return [(f, out[f]) for f in range(f0 - 1, f1 + 2)]


def key_path(cam, tgt, path, p, aim):
    """Camera along `path` at the arc length set by Progress p, Track To target at aim(fraction); keyed per frame."""
    keys = {0: [], 1: [], 2: []}
    tkeys = {0: [], 1: [], 2: []}
    for f, fr in fracs(p):
        q, tq = path.at(fr), aim(fr)
        for i in range(3):
            keys[i].append(K(f, q[i], interp='LINEAR'))
            tkeys[i].append(K(f, tq[i], interp='LINEAR'))
    for i in range(3):
        SL.anim(cam, 'location', i, keys[i], deg=False)
        SL.anim(tgt, 'location', i, tkeys[i], deg=False)


def gauss(vals, sigma):
    if sigma <= 0:
        return list(vals)
    R = int(3 * sigma)
    out = []
    for i in range(len(vals)):
        ws, acc = 0.0, None
        for j in range(max(0, i - R), min(len(vals), i + R + 1)):
            w = math.exp(-0.5 * ((j - i) / sigma) ** 2)
            acc = vals[j] * w if acc is None else acc + vals[j] * w
            ws += w
        out.append(acc / ws)
    return out


def fpv_camera(M, pts, pkeys, aim_fn, lens=20.0, bank_k=0.6, max_bank=38.0, dir_sigma=1.5):
    """A free camera flown like an FPV drone: position along a curvature-continuous path through `pts` (machine frame)
    at the arc length set by one Progress curve; it looks at aim_fn(fraction, pos, tangent) (lightly smoothed), keeps
    the horizon level and banks into turns (bank_k x the coordinated-turn angle atan(v * w / g)). Keyed every frame."""
    r = SL.Rig()
    r.kind, r.M = 'free', M
    r.base = SL.empty('RIG_Base', loc=M.C, rot=(0, 0, M.heading), size=0.6, kind='ARROWS')
    r.cam = SL.new_camera(lens, parent=r.base)
    r.mover = r.cam
    p = SL.progress(pkeys)
    path = SmoothPath(pts)
    FR = fracs(p)
    F = [f for f, _ in FR]
    frs = [fr for _, fr in FR]
    pos = [path.at(fr) for fr in frs]
    tan = []
    for fr in frs:
        d = path.at(fr + 0.0015) - path.at(fr - 0.0015)
        tan.append(d.normalized() if d.length > 1e-9 else Vector((1, 0, 0)))
    dirs = [(Vector(aim_fn(frs[i], pos[i], tan[i])) - pos[i]).normalized() for i in range(len(F))]
    dirs = [d.normalized() for d in gauss(dirs, dir_sigma)]
    n = len(F)
    spd = [((pos[min(i + 1, n - 1)] - pos[max(i - 1, 0)]).length / (min(i + 1, n - 1) - max(i - 1, 0))) * SL.FPS for i in range(n)]
    hd = [math.atan2(t.y, t.x) for t in tan]
    om = []
    for i in range(n):
        a, b = max(i - 1, 0), min(i + 1, n - 1)
        dh = (hd[b] - hd[a] + math.pi) % (2 * math.pi) - math.pi
        om.append(Vector((dh / max(b - a, 1) * SL.FPS * math.hypot(tan[i].x, tan[i].y), 0, 0)))
    om = [v.x for v in gauss(om, 3.0)]
    bank = [max(-max_bank, min(max_bank, -bank_k * math.degrees(math.atan(spd[i] * om[i] / 9.81)))) for i in range(n)]
    Z = Vector((0, 0, 1))
    prev_up, prev_eul = None, None
    lk, rk = {0: [], 1: [], 2: []}, {0: [], 1: [], 2: []}
    for i, f in enumerate(F):
        fwd = dirs[i]
        up0 = Z - fwd * Z.dot(fwd)
        if up0.length < 0.25 and prev_up is not None:      # looking almost straight down: carry the last up vector
            up0 = prev_up - fwd * prev_up.dot(fwd)
        up0.normalize()
        right0 = fwd.cross(up0)
        phi = math.radians(bank[i])
        up = (up0 * math.cos(phi) + right0 * math.sin(phi)).normalized()
        right = fwd.cross(up).normalized()
        R = Matrix((right, up, -fwd)).transposed()
        eul = R.to_euler('XYZ', prev_eul) if prev_eul is not None else R.to_euler('XYZ')
        prev_up, prev_eul = up, eul
        for k in range(3):
            lk[k].append(K(f, pos[i][k], interp='LINEAR'))
            rk[k].append(K(f, eul[k], interp='LINEAR'))
    for k in range(3):
        SL.anim(r.cam, 'location', k, lk[k], deg=False)
        SL.anim(r.cam, 'rotation_euler', k, rk[k], deg=False)
    core = [i for i, f in enumerate(F) if 1 <= f <= 90]
    r.path_length, r.peak_speed = path.total, max(spd[i] for i in core)
    r.max_bank, r.end_speed = max(abs(bank[i]) for i in core), spd[core[-1]]
    return r


FPV_NAMES = {('CAM', 'location', 0): ('Cam X (fwd)', 'm'), ('CAM', 'location', 1): ('Cam Y (left)', 'm'), ('CAM', 'location', 2): ('Cam Z', 'm'),
             ('CAM', 'rotation_euler', 0): ('Cam rot X', 'deg'), ('CAM', 'rotation_euler', 1): ('Cam rot Y', 'deg'), ('CAM', 'rotation_euler', 2): ('Cam rot Z', 'deg')}


def carve_points(a0, a1, r0, r1, z0, z1, cx=0.0, approach=10.0, exit_len=8.0, za=7.0, ze=1.8, step=25.0):
    """Guide points for a banked carve round the machine: a straight run-in on the tangent, an arc a0 -> a1 (deg),
    a straight run-out."""
    n = max(3, int(abs(a1 - a0) / step) + 1)
    ring = []
    for i in range(n):
        t = i / (n - 1)
        a = math.radians(a0 + (a1 - a0) * t)
        rr = r0 + (r1 - r0) * t
        ring.append((cx + rr * math.cos(a), rr * math.sin(a), z0 + (z1 - z0) * t))
    cw = a1 < a0

    def vel(a_deg):
        a = math.radians(a_deg)
        return (math.sin(a), -math.cos(a)) if cw else (-math.sin(a), math.cos(a))
    v0, v1 = vel(a0), vel(a1)
    s, e = ring[0], ring[-1]
    pre = [(s[0] - v0[0] * approach, s[1] - v0[1] * approach, za), (s[0] - v0[0] * approach * 0.5, s[1] - v0[1] * approach * 0.5, (za + z0) / 2)]
    post = [(e[0] + v1[0] * exit_len * 0.5, e[1] + v1[1] * exit_len * 0.5, (z1 + ze) / 2), (e[0] + v1[0] * exit_len, e[1] + v1[1] * exit_len, ze)]
    return pre + ring + post


def keyed_cut(obj, path, index, segments, deg=None):
    """Keys from several set-ups cut together. The last key of every segment but the last holds (Constant) until the
    next segment, so the value jumps on the cut frame instead of sweeping between set-ups. Keys without a slope get
    one from their own segment only (never from across a cut)."""
    ks = []
    for si, seg in enumerate(segments):
        seg = sorted(seg, key=lambda k: k.f)
        fixed = []
        for j, k in enumerate(seg):
            if len(seg) == 1:
                auto = 0.0
            elif j == 0:
                auto = (seg[1].v - seg[0].v) / (seg[1].f - seg[0].f)
            elif j == len(seg) - 1:
                auto = (seg[j].v - seg[j - 1].v) / (seg[j].f - seg[j - 1].f)
            else:
                auto = (seg[j + 1].v - seg[j - 1].v) / (seg[j + 1].f - seg[j - 1].f)
            vin = k.vin if k.vin is not None else auto
            vout = k.vout if k.vout is not None else auto
            last_of_cut = si < len(segments) - 1 and j == len(seg) - 1
            fixed.append(K(k.f, k.v, vin=vin, vout=vout, inn=k.inn, out=k.out, interp='CONSTANT' if last_of_cut else k.interp))
        ks += fixed
    return SL.anim(obj, path, index, ks, deg=deg)


# =============================================================================== A18b: more lights-on, light only
def pool_light(M, name, x, y, f_on, energy=140.0, z=0.12, radius=0.1):
    """A18b-1's lamp: a small warm point light just off the floor, no fixture, switched on at f_on."""
    L = R7.point_light(name, (x, y, z), None, 0.0, radius=radius, color=(1.0, 0.86, 0.7))
    L.location = M.to_world((x, y, z))
    SL.anim(L.data, 'energy', 0, [K(1, 0.0, interp='CONSTANT'), K(f_on, energy, interp='CONSTANT')], deg=False)
    return L


@shot('A18b-4', 'Lights On, Ring', 'KX033', 'A18b', 'Twelve floor lights pop on in a circle round the machine while the camera drifts round with them.')
def A18b_4(M):
    R8.runway_stage()
    n, rad = 12, 3.4
    for i in range(n):
        a = math.radians(180.0 + i * 360.0 / n)
        pool_light(M, f'L_Ring{i}', rad * math.cos(a), rad * math.sin(a), 6 + 3 * i)
    R8.runway_finish(M)
    t = (0, 0, 1.0)
    d = SL.fit_orbit(M, 24, [30, 70], 1.3, t, fill=0.7)
    r = SL.orbit_rig(M, az=30, dist=d, height=1.3, target=t, lens=24)
    p = R6.s_land()
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(30.0, 70.0, rad=True), p)
    return dict(what='The light-only lamps from A18b-1 in a ring: pools of warm light pop on one after another all the way round the excavator, starting behind it, while the camera drifts round the same way; then the top light and key come on.',
                recipe=['Twelve warm point lights 12 cm off the floor on a 3.4 m circle, no fixtures; one every 3 frames from f6 to f39 (Constant keys)',
                        'Top light at f50, key at f62 with a flicker, as A18b-1', 'Camera 1.3 m up orbits 30 -> 70 deg on one Progress curve, still drifting at the end; 24 mm'])


@shot('A18b-5', 'Lights On, Front to Back', 'KX033', 'A18b', 'Seven pairs pop on from the bucket end to the back while the camera pushes in from the front.')
def A18b_5(M):
    R8.runway_stage()
    xs = [4.2, 2.8, 1.4, 0.0, -1.4, -2.8, -4.2]
    for i, x in enumerate(xs):
        for side, y in (('L', 2.0), ('R', -2.0)):
            pool_light(M, f'L_Run{side}{i}', x, y, 6 + 5 * i)
    R8.runway_finish(M)
    t = (0.3, 0, 1.0)
    d = SL.fit_distance(M, 24, 25, 1.0, t, fill=0.72)
    r = SL.orbit_rig(M, az=25, dist=d * 1.3, height=1.0, target=t, lens=24)
    p = R6.s_land()
    SL.progress_driver(r.mover, 'location', 0, LOG(d * 1.3, d * 0.95), p)
    return dict(what='The runway the other way round: pairs pop on from in front of the bucket back past the cab, running away from the camera, which pushes in from the front three-quarter as they go.',
                recipe=['Seven pairs of warm point lights 2 m either side, 1.4 m apart, light only; on every 5 frames from f6, front to back',
                        'Top light at f50, key at f62', f'Camera 1 m up pushes {d * 1.3:.1f} -> {d * 0.95:.1f} m (ratio space) on one Progress curve; 24 mm'])


@shot('A18b-6', 'Lights On, Converge', 'KX033', 'A18b', 'Pairs pop on from both ends toward the middle while the camera cranes down.')
def A18b_6(M):
    R8.runway_stage()
    order = [(4.0, 8), (-4.0, 8), (2.7, 15), (-2.7, 15), (1.4, 22), (-1.4, 22), (0.0, 29)]
    for i, (x, f_on) in enumerate(order):
        for side, y in (('L', 2.0), ('R', -2.0)):
            pool_light(M, f'L_Cv{side}{i}', x, y, f_on)
    R8.runway_finish(M)
    t = (0, 0, 0.9)
    k0 = R6.fit_arc(M, 24, 60, 58, t, fill=0.42)
    k1 = R6.fit_arc(M, 24, 35, 16, t, fill=0.72)
    r = SL.orbit_rig(M, az=60, dist=k0, target=t, lens=24, elev=58)
    p = R6.s_land()
    SL.progress_driver(r.elev, 'rotation_euler', 1, LERP(58.0, 16.0, rad=True), p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(60.0, 35.0, rad=True), p)
    SL.progress_driver(r.mover, 'location', 0, LOG(-k0, -k1), p)
    return dict(what='Seen from above at first: pairs of floor lights pop on at both ends of the runway at once and close in on the excavator, meeting beside it, while the camera cranes down and in to a low three-quarter.',
                recipe=['Seven pairs, light only: the outer pairs at f8, then f15, f22, and the middle pair at f29', 'Top light at f50, key at f62',
                        f'Camera swings from 58 to 16 deg above the floor, orbits 60 -> 35 deg and closes {k0:.1f} -> {k1:.1f} m on one Progress curve; 24 mm'])


# =============================================================================== A18d: almost a full 360, new light layouts
def orbit_lights9(M, a0, a1, height, specs, lens=35, every_flicker=False):
    """specs: (angle, make(name, angle) -> light, energy, ends[(frame, multiplier)]). Lights switch on as the camera
    passes their angle (Constant keys), then follow `ends`."""
    R6.dark_world()
    R6.stage_off()
    t = (0.1, 0, 0.6)
    lo, hi = min(a0, a1), max(a0, a1)
    d = SL.fit_orbit(M, lens, [lo + (hi - lo) * k / 12 for k in range(13)], height, t, fill=0.78)
    p = SL.progress([K(1, 0.0, vout=0.6 * AVG, out=0.3), K(90, 1.0, vin=0.5 * AVG, inn=0.3)])
    ons = []
    for i, (az, make, e, ends) in enumerate(specs):
        q = (az - a0) / (a1 - a0)
        f_on = next(f for f in range(1, 91) if R7.prog_value(p, f) >= q)
        L = make(f'L_Orb{i + 1}', az)
        ks = [K(1, 0.0, interp='CONSTANT'), K(f_on, e, interp='CONSTANT')]
        if i == 0 or every_flicker:
            ks += [K(f_on + 1, e * 0.12, interp='CONSTANT'), K(f_on + 2, e * 0.8, interp='CONSTANT'), K(f_on + 3, e * 0.2, interp='CONSTANT'),
                   K(f_on + 4, e, interp='CONSTANT')]
        ks += [K(f, e * m, interp='CONSTANT') for f, m in ends]
        SL.anim(L.data, 'energy', 0, ks, deg=False)
        ons.append(f_on)
    r = SL.orbit_rig(M, az=a0, dist=d, height=height, target=t, lens=lens)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(a0, a1, rad=True), p)
    SL.progress_driver(r.mover, 'location', 2, f'{height} + 0.5 * sin(p * pi)', p)
    return r, ons


ALL_OUT9 = [(78, 0.25), (79, 1.0), (82, 0.08), (83, 0.85), (84, 0.0), (86, 0.6), (87, 0.0), (88, 0.3), (89, 0.0)]


@shot('A18d-4', 'Lights On, Orbit, Ring of Six', 'SCL1000', 'A18d', 'Almost a full circle (350 deg) past six lights, then they all flicker out together.')
def A18d_4(M):
    def disk(name, az):
        a = math.radians(az)
        return SL.area_light(name, M.to_world((5.0 * math.cos(a), 5.0 * math.sin(a), 2.6)), M.to_world((0, 0, 0.6)), 0.0, 2.0, shape='DISK')
    angles = [15.0, 65.0, 115.0, 165.0, 215.0, 265.0]
    r, ons = orbit_lights9(M, 0.0, 350.0, 1.4, [(a, disk, 650.0, ALL_OUT9) for a in angles])
    return dict(what='The camera circles almost all the way round the loader (350 deg) in the dark; six soft lights come on one after another as it passes them, so the loader lights up all the way round, then all six flicker together and die, ending black.',
                recipe=[f'Six 2 m disk lights every 50 deg, 5 m out and 2.6 m up, each on as the camera passes it ({", ".join("f%d" % f for f in ons)}); the first flickers on',
                        'f78-f89: all six flicker together and go out; black on the last frame, ready to loop',
                        'Orbit 0 -> 350 deg near Linear, height 1.4 -> 1.9 -> 1.4 m on the same curve; 35 mm'])


@shot('A18d-5', 'Lights On, Orbit, Tall Strips', 'SCL1000', 'A18d', 'The other way round, past four tall strip lights; they flicker out one by one.')
def A18d_5(M):
    def strip(name, az):
        a = math.radians(az)
        L = SL.area_light(name, M.to_world((4.2 * math.cos(a), 4.2 * math.sin(a), 1.7)), M.to_world((0, 0, 1.0)), 0.0, 0.35, shape='RECTANGLE')
        L.data.size_y = 3.2
        return L
    outs = [[(72, 0.25), (73, 0.9), (74, 0.0), (75, 0.4), (76, 0.0)], [(76, 0.2), (77, 1.0), (78, 0.0), (79, 0.5), (80, 0.0)],
            [(80, 0.25), (81, 0.85), (82, 0.0), (83, 0.35), (84, 0.0)], [(84, 0.3), (85, 1.0), (86, 0.0), (87, 0.6), (88, 0.1), (89, 0.0)]]
    angles = [-30.0, -105.0, -180.0, -255.0]
    r, ons = orbit_lights9(M, 0.0, -350.0, 1.0, [(a, strip, 1100.0, outs[i]) for i, a in enumerate(angles)], every_flicker=True)
    return dict(what='Circling the other way, lower down: four tall vertical strip lights flicker on as the camera passes them, drawing long bright edges down the loader; at the end they flicker out one after another and it goes black.',
                recipe=[f'Four 0.35 x 3.2 m vertical strip lights 4.2 m out at -30, -105, -180 and -255 deg, each flickers on as the camera passes ({", ".join("f%d" % f for f in ons)})',
                        'They flicker out in the same order from f72, f76, f80 and f84; black from f89', 'Orbit 0 -> -350 deg near Linear, camera 1.0 -> 1.5 -> 1.0 m; 35 mm'])


@shot('A18d-6', 'Lights On, Orbit, Overhead Pools', 'SCL1000', 'A18d', 'From higher up, past six overhead spotlights that pool on the floor; then a brownout.')
def A18d_6(M):
    def overhead(name, az):
        a = math.radians(az)
        S = R6.spot(name, M.to_world((3.0 * math.cos(a), 3.0 * math.sin(a), 5.2)), 0.0, 38.0, blend=0.45, soft=0.25)
        aim = SL.empty(f'CTRL_{name}Aim', loc=M.to_world((1.5 * math.cos(a), 1.5 * math.sin(a), 0.0)), size=0.2)
        SL.track_to(S, aim)
        return S
    brown = [(72, 0.45), (73, 0.3), (74, 0.5), (75, 0.25), (76, 0.4), (77, 0.2), (78, 0.35), (79, 0.15), (80, 0.3), (81, 1.25), (82, 1.1),
             (83, 0.0), (84, 0.7), (85, 0.0), (86, 0.25), (87, 0.0)]
    angles = [15.0, 63.0, 111.0, 159.0, 207.0, 255.0]
    r, ons = orbit_lights9(M, 0.0, 350.0, 2.4, [(a, overhead, 3200.0, brown) for a in angles])
    return dict(what='Higher up and looking down: six spotlights overhead switch on as the camera passes them, each throwing a pool of light on the floor and over the loader, until it stands in a ring of pools; then the power sags, surges and cuts out.',
                recipe=[f'Six 38 deg spotlights 5.2 m up on a 3 m circle, aimed at the floor 1.5 m out, soft edged; each on as the camera passes ({", ".join("f%d" % f for f in ons)})',
                        'The A18d-3 brownout: sag f72-f80, surge at f81, out at f83 with flashes at f84 and f86; black from f87',
                        'Orbit 0 -> 350 deg near Linear, camera 2.4 -> 2.9 -> 2.4 m; 35 mm'])


# =============================================================================== A24: smoother end, hard cuts, harder
BANK = {('CAM', 'rotation_euler', 2): ('Bank', 'deg')}


@shot('A24-4', 'Slingshot Orbit, Reverse, Smooth Landing', 'KX033', 'A24', 'A24-3 without the stop and drift back: it brakes straight into a slow drift, so the end pans out smoothly.')
def A24_4(M):
    R8.slingshot(M, [K(1, 230, vout=0.15, out=0.4), K(30, 250, vel=0, inn=0.5, out=0.42), K(58, -24.0, vel=-1.2, inn=0.42, out=0.12), K(90, -30.0, vin=-0.05, inn=0.6)],
                 [K(1, 9.0, vout=0.04, out=0.4), K(30, 11.2, vel=0, inn=0.5, out=0.42), K(58, 6.15, vel=-0.012, inn=0.42, out=0.12), K(90, 6.0, vin=-0.001, inn=0.6)],
                 [K(1, 1.6), K(30, 2.4, vel=0, inn=0.5, out=0.42), K(58, 1.15, vel=-0.003, inn=0.42, out=0.12), K(90, 1.1, inn=0.6)],
                 [K(30, 0.0, vel=0, out=0.5), K(45, 20.0, vel=0, inn=0.5, out=0.5), K(64, 0.0, vel=0, inn=0.5)])
    return dict(what='The reverse slingshot you marked, with the ending reworked: in A24-3 the camera stopped dead at f58, then drifted back and pulled out on its own (peaking about f70-f74). Now it brakes straight into a slow drift in the same direction, so there is nothing to start up again.',
                recipe=['Wind-up 230 -> 250 deg, pulling out to 11.2 m and up to 2.4 m (as A24-3)', 'Slingshot 274 deg clockwise f30-f58 (peak about 390 deg/s), closing to 6 m',
                        'From f58 every channel keeps going the same way and slows: orbit -24 -> -30 deg, distance 6.15 -> 6.0 m, height 1.15 -> 1.1 m; bank 20 deg; 28 mm'],
                _names=BANK)


@shot('A24-5', 'Slingshot Orbit, Hard Cut', 'KX033', 'A24', 'Winds up and whips, hard cut mid-whip to a closer angle that carries the same motion and lands.', mb_pos='START')
def A24_5(M):
    r = SL.orbit_rig(M, az=230, dist=9.0, height=1.6, target=(0, 0, tz(M)), lens=28, shake=True)
    keyed_cut(r.orbit, 'rotation_euler', 2, [[K(1, 230, vout=0.15, out=0.4), K(24, 248, vel=0, inn=0.5, out=0.5), K(40, 168, vel=-9.0, inn=0.35)],
                                            [K(41, 75, vel=-9.0, out=0.2), K(60, -28, vel=-0.6, inn=0.45, out=0.15), K(90, -32, vin=-0.04, inn=0.6)]])
    keyed_cut(r.mover, 'location', 0, [[K(1, 9.0, vout=0.04, out=0.4), K(24, 11.0, vel=0, inn=0.5, out=0.5), K(40, 8.6, vel=-0.25, inn=0.35)],
                                       [K(41, 7.0, vel=-0.06, out=0.3), K(60, 6.1, vel=-0.01, inn=0.45, out=0.2), K(90, 6.0, vin=-0.001, inn=0.6)]], deg=False)
    keyed_cut(r.mover, 'location', 2, [[K(1, 1.6, vel=0), K(24, 2.4, vel=0, inn=0.5, out=0.5), K(40, 1.7, vel=-0.06, inn=0.35)],
                                       [K(41, 1.35, vel=-0.02, out=0.3), K(60, 1.1, vel=0, inn=0.45, out=0.3), K(90, 1.12, vel=0.0005, inn=0.6)]], deg=False)
    keyed_cut(r.cam, 'rotation_euler', 2, [[K(1, 0.0, vel=0), K(24, 0.0, vel=0, out=0.5), K(40, 22.0, vel=0.5, inn=0.4)],
                                           [K(41, 16.0, vel=-0.6, out=0.3), K(58, 0.0, vel=0, inn=0.5), K(90, 0.0, vel=0)]])
    return dict(what='The slingshot as two shots: the wind-up and the start of the whip from the rear, then a hard cut at full speed to a closer, lower angle that carries the same sweep on screen and brakes onto the front three-quarter.',
                recipe=['Shot 1 f1-f40: wind-up 230 -> 248 deg, whip accelerating to about 215 deg/s, banking up to 22 deg',
                        'Hard cut at f41 to 75 deg, 7 m out, 1.35 m up, moving the same way at the same speed; brakes to -28 deg by f60, drift to -32 deg',
                        'Constant keys at the cut; motion blur starts on the frame so nothing smears across the cut; 28 mm'],
                _names=BANK)


@shot('A24-6', 'Slingshot Orbit, Harder', 'KX033', 'A24', 'A shorter wind-up and a bigger, faster whip, lower and closer, landing clean.')
def A24_6(M):
    R8.slingshot(M, [K(1, 300, vout=0.2, out=0.35), K(18, 312, vel=0, inn=0.5, out=0.42), K(44, 36, vel=-1.3, inn=0.42, out=0.12), K(90, 30, vin=-0.05, inn=0.6)],
                 [K(1, 9.5, vout=0.05, out=0.35), K(18, 11.5, vel=0, inn=0.5, out=0.42), K(44, 6.05, vel=-0.012, inn=0.42, out=0.12), K(90, 5.9, vin=-0.001, inn=0.6)],
                 [K(1, 1.6), K(18, 2.6, vel=0, inn=0.5, out=0.42), K(44, 1.0, vel=-0.003, inn=0.42, out=0.12), K(90, 0.95, inn=0.6)],
                 [K(18, 0.0, vel=0, out=0.5), K(32, 28.0, vel=0, inn=0.5, out=0.5), K(52, 0.0, vel=0, inn=0.5)])
    return dict(what='A harder slingshot: a quick wind-up, then a 276 deg whip in 26 frames that dips low and banks 28 deg, braking straight into a slow drift on the front-left three-quarter, low.',
                recipe=['Wind-up f1-f18: 300 -> 312 deg, out to 11.5 m and up to 2.6 m', 'Whip f18-f44 clockwise to 36 deg (peak about 430 deg/s), closing to 6 m and dropping to 1 m',
                        'Brakes into a drift to 30 deg by f90 with no overshoot; bank 28 deg; 28 mm'],
                _names=BANK)


@shot('A24-7', 'Slingshot Orbit, Double Cut', 'KX033', 'A24', 'Three set-ups cut at full speed: wind-up high, a ground-skimming whip, then the landing.', mb_pos='START')
def A24_7(M):
    r = SL.orbit_rig(M, az=230, dist=9.0, height=1.6, target=(0, 0, tz(M)), lens=28, shake=True)
    keyed_cut(r.orbit, 'rotation_euler', 2, [[K(1, 230, vout=0.15, out=0.4), K(18, 252, vel=0, inn=0.5, out=0.5), K(30, 200, vel=-7.0, inn=0.35)],
                                            [K(31, 150, vel=-8.0, out=0.35), K(52, -10, vel=-6.5, inn=0.35)],
                                            [K(53, 32, vel=-6.0, out=0.3), K(72, -26, vel=-0.6, inn=0.45, out=0.15), K(90, -30, vin=-0.04, inn=0.6)]])
    keyed_cut(r.mover, 'location', 0, [[K(1, 9.0, vout=0.04, out=0.4), K(18, 11.0, vel=0, inn=0.5, out=0.5), K(30, 10.0, vel=-0.15, inn=0.35)],
                                       [K(31, 5.0, vel=-0.02), K(52, 4.6, vel=-0.02)],
                                       [K(53, 6.9, vel=-0.06, out=0.3), K(72, 6.1, vel=-0.01, inn=0.45, out=0.2), K(90, 6.0, vin=-0.001, inn=0.6)]], deg=False)
    keyed_cut(r.mover, 'location', 2, [[K(1, 1.6, vel=0), K(18, 2.6, vel=0, inn=0.5, out=0.5), K(30, 2.3, vel=-0.04, inn=0.35)],
                                       [K(31, 0.55, vel=0.004), K(52, 0.65, vel=0.004)],
                                       [K(53, 1.35, vel=-0.02, out=0.3), K(72, 1.1, vel=0, inn=0.45, out=0.3), K(90, 1.12, vel=0.0005, inn=0.6)]], deg=False)
    keyed_cut(r.cam.data, 'lens', 0, [[K(1, 28.0, vel=0), K(30, 28.0, vel=0)], [K(31, 20.0, vel=0), K(52, 20.0, vel=0)], [K(53, 28.0, vel=0), K(90, 28.0, vel=0)]], deg=False)
    keyed_cut(r.cam, 'rotation_euler', 2, [[K(1, 0.0, vel=0), K(18, 0.0, vel=0, out=0.5), K(30, 14.0, vel=0.6, inn=0.4)],
                                           [K(31, 24.0, vel=0), K(52, 18.0, vel=-0.4, inn=0.4)],
                                           [K(53, 16.0, vel=-0.6, out=0.3), K(70, 0.0, vel=0, inn=0.5), K(90, 0.0, vel=0)]])
    return dict(what='The slingshot as three shots cut at full speed: the wind-up from high at the rear, a whip skimming the floor half a metre up with a wider lens, then the landing on the front three-quarter. Every set-up moves the same way, so the sweep carries through both cuts.',
                recipe=['f1-f30: wind-up 230 -> 252 deg, then whipping clockwise to about 170 deg/s; 28 mm',
                        'f31-f52: 0.55 m off the floor, 5 m out, 160 deg whip at about 180 deg/s, banked 18-24 deg; 20 mm',
                        'f53-f90: from 32 deg it brakes onto -26 deg and drifts to -30; Constant keys at both cuts, motion blur starts on the frame'],
                _names=BANK)


# =============================================================================== A28: seamless loop
def tripod_shake_loop(r, level, seed, bursts=(), fade=8):
    """Handheld noise that fades in over the first `fade` frames and out over the last, so frame 90 runs into frame 1."""
    nzs = {0: [], 1: [], 2: []}
    for idx, axis in ((0, 'tilt'), (1, 'roll'), (2, 'pan')):
        for k, (sc, st) in enumerate(SL.SHAKE_LAYERS[axis]):
            nzs[idx].append(dict(scale=sc, strength=st * level, phase=round(1.3 + seed * 7.31 + idx * 3.07 + k * 1.91, 3),
                                 offset=round(seed * 11.0 + idx * 5.0 + k * 2.0, 2), depth=2 if k == 0 else 0, roughness=0.55,
                                 range=(1, 90), blend_io=(fade, fade)))
        for b, (f0, f1, lv) in enumerate(bursts):
            nzs[idx].append(dict(scale=2.5, strength=(0.3 if axis != 'roll' else 0.15) * lv, phase=round(4.1 + b * 2.3 + idx * 1.7, 3),
                                 offset=round(b * 9.0 + idx * 4.0, 2), depth=1, roughness=0.6, range=(f0, f1), blend_io=(1, f1 - f0 - 1)))
    for idx in (0, 1, 2):
        base = math.degrees(r.cam.rotation_euler[idx])
        SL.anim(r.cam, 'rotation_euler', idx, [K(1, base)], deg=True, noise=nzs[idx])


def crash_loop(M, level, bursts, soft=False):
    r, pos = R8.crash_rig(M)
    A = lambda aim: R8.aim_angles(M, pos, r.heading, aim)
    pw, tw = A((0.3, 0, 1.0)); pc, tc = A('console'); ph, th = A('hood'); pj, tj = A('jib')
    zi = 0.3 if soft else 0.2
    pan = [K(1, pw - 0.3, vel=0.04), K(9, pw + 0.02, vel=0.04, out=0.3), K(13, pc + 0.6, vel=0, inn=0.35, out=0.4), K(18, pc, vel=0, inn=0.5, out=0.5),
           K(30, pc + 0.15, vel=0, inn=0.5, out=0.25), K(36, ph - 0.45, vel=0, inn=0.3, out=0.4), K(44, ph, vel=0, inn=0.5, out=0.5),
           K(58, ph - 0.12, vel=0, inn=0.5, out=0.3), K(64, pj + 0.5, vel=0, inn=0.35, out=0.4), K(70, pj, vel=0, inn=0.5, out=0.5),
           K(78, pj + 0.1, vel=0, inn=0.5, out=0.3), K(84, pw - 0.55, vel=0, inn=0.35, out=0.4), K(91, pw - 0.3, vel=0.04, inn=0.5)]
    tilt = [K(1, tw, vel=0), K(9, tw, vel=0, out=0.3), K(13, tc + 0.3, vel=0, inn=0.35, out=0.4), K(18, tc, vel=0, inn=0.5, out=0.5),
            K(30, tc - 0.05, vel=0, inn=0.5, out=0.25), K(36, th + 0.2, vel=0, inn=0.3, out=0.4), K(44, th, vel=0, inn=0.5, out=0.5),
            K(58, th, vel=0, inn=0.5, out=0.3), K(64, tj - 0.25, vel=0, inn=0.35, out=0.4), K(70, tj, vel=0, inn=0.5, out=0.5),
            K(78, tj, vel=0, inn=0.5, out=0.3), K(84, tw + 0.2, vel=0, inn=0.35, out=0.4), K(91, tw, vel=0, inn=0.5)]
    lens = [K(1, 24.0, vel=0), K(9, 24.0, vel=0, out=0.45), K(13, 142.0, vel=0, inn=zi, out=0.4), K(17, 135.0, vel=0, inn=0.5, out=0.5),
            K(30, 139.0, vel=0, inn=0.5, out=0.3), K(35, 45.0, vel=0, inn=0.25, out=0.3), K(37, 45.0, vel=0, out=0.45), K(41, 124.0, vel=0, inn=zi, out=0.4),
            K(45, 120.0, vel=0, inn=0.5, out=0.5), K(58, 124.0, vel=0, inn=0.5, out=0.3), K(61, 80.0, vel=0, inn=0.3, out=0.35), K(65, 103.0, vel=0, inn=0.3, out=0.4),
            K(68, 100.0, vel=0, inn=0.5, out=0.5), K(78, 103.0, vel=0, inn=0.5, out=0.45), K(84, 22.0, vel=0, inn=zi, out=0.4), K(88, 24.0, vel=0, inn=0.5, out=0.5),
            K(91, 24.0, vel=0, inn=0.5)]
    if soft:
        lens = [K(k.f, min(k.v, 138.0), vel=0, inn=k.inn, out=k.out) for k in lens]
    SL.anim(r.head, 'rotation_euler', 2, pan, cycles='REPEAT')
    SL.anim(r.head, 'rotation_euler', 0, tilt, cycles='REPEAT')
    SL.anim(r.cam.data, 'lens', 0, lens, cycles='REPEAT')
    tripod_shake_loop(r, level, 2.2, bursts=bursts)
    return r


@shot('A28-4', 'Crash Zooms, Natural, Loop', 'JLG450AJ', 'A28', 'A28-1 made seamless: the handheld eases in and out and the last frame runs into the first.')
def A28_4(M):
    crash_loop(M, 0.7, [(12, 20, 2.2), (40, 48, 2.0), (83, 89, 1.8)])
    return dict(what='The natural crash zooms you marked, built to loop: the handheld noise fades in over the first 8 frames and out over the last 8, and the pan, tilt and zoom end exactly where they start, moving the same way, so frame 90 runs straight into frame 1.',
                recipe=['Same beats as A28-1: console 24 -> 142 -> 135 mm, hood via 45 mm, jib via 80 mm, back out to 22 -> 24 mm',
                        'Pan, tilt and focal length keyed to f91 = f1 with the same slope, Cycles on each; the operator jolts on the slams stay',
                        'Handheld 0.7 on a Restricted Frame Range f1-f90 with 8-frame blend in and out (Noise modifiers)'])


@shot('A28-5', 'Crash Zooms, Light Loop', 'JLG450AJ', 'A28', 'The loop with lighter handheld and slightly softer slams.')
def A28_5(M):
    crash_loop(M, 0.45, [(12, 20, 1.4), (40, 48, 1.3), (83, 89, 1.2)], soft=True)
    return dict(what='The same seamless loop with a calmer operator: lighter handheld, smaller jolts and zoom slams that land a touch softer.',
                recipe=['As A28-4, handheld 0.45 (A28-4: 0.7), jolts about two thirds as strong', 'Zoom slams land on longer handles, the console slam tops out at 138 mm',
                        'f91 = f1 on every channel; noise fades in and out over 8 frames'])


# =============================================================================== A30: smooth the curl
A30_PTS = [(-7.0, 2.7, 2.4), (-3.2, 1.7, 1.1), (-1.4, 1.35, 0.75), (1.2, 1.35, 0.7), (3.8, 1.2, 1.0), (5.2, -1.0, 1.3), (4.2, -3.2, 1.5)]


def close_pass_smooth(M, aim):
    r = SL.free_camera(M, lens=16, target=(0.0, 0, 0.55))
    r.cam.parent = r.base
    p = SL.progress([K(1, 0.0, vout=AVG, out=0.3), K(40, 0.5, vel=1.4 * AVG, inn=0.35, out=0.35), K(90, 1.0, vin=0.3 * AVG, inn=0.55)])
    path = SmoothPath(A30_PTS)
    key_path(r.cam, r.target, path, p, aim)
    return path.total


@shot('A30-3', 'Close Pass, Smooth Curl', 'SCL1000', 'A30', 'A30-1 on a curvature-smooth path: the travel direction no longer kinks round f51 and f65.')
def A30_3(M):
    total = close_pass_smooth(M, lambda fr: (1.4 * sstep(0.25, 0.65, fr), 0.0, 0.55))
    return dict(what='A30-1 with the curl round the front smoothed out. In A30-1 the path had two kinks where it bent round the front (the direction of travel jumped about 10 deg in a frame near f51 and again near f65, which you felt around f71); this path bends gradually the whole way.',
                recipe=[f'Same seven guide points, now a curvature-continuous curve (B-spline) instead of one forced through each point ({total:.0f} m)',
                        'Direction of travel changes by at most about 6 deg per frame (A30-1: 10.6), with no second kick; same speed curve and aim, 16 mm'])


@shot('A30-4', 'Close Pass, Smooth Curl, Centred', 'SCL1000', 'A30', 'The smooth curl, with the aim easing back so the loader ends centred.')
def A30_4(M):
    total = close_pass_smooth(M, lambda fr: (1.2 * sstep(0.25, 0.6, fr) - 0.9 * sstep(0.58, 1.0, fr), 0.0, 0.6))
    return dict(what='The smooth curl again, but the aim eases back from the bucket to the middle of the loader over the last third, so the shot settles with the loader centred instead of off to one side.',
                recipe=[f'Curvature-continuous path ({total:.0f} m), same speed curve', 'Aim slides to just past the bucket during the pass, then back to the middle; the turn still peaks once (about 220 deg/s) and only slows after',
                        '16 mm'])


# =============================================================================== new: drone action
@shot('A32', 'Dive Over', 'KX033', None, 'An FPV dive from 14 m that sweeps past the cab, pulls out low and banks round to face it.', kind='new')
def A32(M):
    pts = [(-16, 6, 14), (-9, 4.2, 10), (-4, 2.8, 6.8), (0.0, 2.5, 4.8), (3.6, 2.2, 2.9), (5.8, 1.0, 1.5), (6.6, -1.4, 1.1), (5.6, -3.6, 1.2), (3.6, -5.0, 1.35)]
    r = fpv_camera(M, pts, [K(1, 0.0, vout=0.8 * AVG, out=0.35), K(90, 1.0, vin=0.5 * AVG, inn=0.45)], lambda fr, pos, tan: (0.2, 0.0, 1.2), lens=20, bank_k=0.45, max_bank=26.0)
    return dict(what='Drone action like A25: the drone drops from 14 m up behind the excavator, dives past the cab a few metres off its roof, pulls out low in front and carves round to the right to face it, banking into the turn.',
                recipe=[f'Free camera on a smooth {r.path_length:.0f} m path, looking at the excavator the whole way; up to about {r.peak_speed:.0f} m/s through the dive, {r.end_speed:.1f} m/s at the end',
                        f'Banks into turns like a drone (up to {r.max_bank:.0f} deg); horizon otherwise level', '20 mm; keyed every frame'],
                _names=FPV_NAMES)


@shot('A33', 'Carve', 'JLG450AJ', None, 'A high-speed banked carve 195 deg round the lift, dropping from 7 m to 1.5 m.', kind='new')
def A33(M):
    pts = carve_points(125, -70, 8.5, 7.0, 5.2, 1.4, cx=0.4)
    r = fpv_camera(M, pts, [K(1, 0.0, vout=0.9 * AVG, out=0.3), K(90, 1.0, vin=0.7 * AVG, inn=0.4)], lambda fr, pos, tan: (0.4, 0.0, 1.0), lens=20, bank_k=0.6, max_bank=30.0)
    return dict(what='A racing-drone carve: it comes in fast on a straight line, rolls into a hard banked turn round the lift, dropping from 7 m to 1.5 m as it goes, and rolls level again as it exits low on the far side.',
                recipe=[f'Smooth {r.path_length:.0f} m path: straight run-in on the tangent, a 195 deg arc 8.5 -> 7 m from the lift, straight run-out', f'Up to about {r.peak_speed:.0f} m/s, bank up to {r.max_bank:.0f} deg in the turn',
                        'Looks at the lift the whole way; 20 mm'],
                _names=FPV_NAMES)


@shot('A34', 'Boom Climb', 'KX033', None, 'Climbs fast up beside the boom from the bucket, tipping over to look down on the machine.', kind='new')
def A34(M):
    pts = [(3.0, -1.45, 0.3), (2.6, -1.4, 1.2), (2.35, -1.35, 2.3), (2.45, -1.4, 3.4), (3.0, -1.6, 4.5), (4.0, -1.95, 5.5), (5.3, -2.4, 6.3)]

    def aim(fr, pos, tan):
        a = Vector((1.7, -0.25, 0.35)).lerp(Vector((1.3, -0.3, 1.6)), sstep(0.0, 0.35, fr))
        a = a.lerp(Vector((0.6, -0.3, 2.4)), sstep(0.3, 0.55, fr))
        return a.lerp(Vector((-0.3, 0.0, 1.0)), sstep(0.5, 0.95, fr))
    r = fpv_camera(M, pts, [K(1, 0.0, vout=1.5 * AVG, out=0.3), K(90, 1.0, vin=0.25 * AVG, inn=0.55)], aim, lens=18, bank_k=0.0, dir_sigma=1.0)
    return dict(what='A proximity climb: from floor level in front of the bucket the drone shoots straight up beside the arm, about a metre from it, crests the boom, then keeps rising and drifting back to a high three-quarter that shows the whole excavator.',
                recipe=[f'Smooth {r.path_length:.0f} m climb up the right side of the arm, fastest at the start (about {r.peak_speed:.1f} m/s) and slowing all the way', 'Aim rides up the bucket, arm and boom, then settles on the whole machine',
                        '18 mm; keyed every frame'],
                _names=FPV_NAMES)


@shot('A35', 'Dronie Blast', 'SCL1000', None, 'Blasts back and up from close on the bucket to 17 m out and 8.5 m up.', kind='new')
def A35(M):
    r = SL.orbit_rig(M, az=15, dist=2.3, height=0.9, target=(0.9, 0, 0.55), lens=18)
    p = SL.progress([K(1, 0.0, vout=0.55 * AVG, out=0.35), K(90, 1.0, vin=0.22 * AVG, inn=0.5)])
    SL.progress_driver(r.mover, 'location', 0, LOG(2.3, 17.0), p)
    SL.progress_driver(r.mover, 'location', 2, LOG(0.9, 8.5), p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(15.0, 55.0, rad=True), p)
    SL.progress_driver(r.target, 'location', 0, LERP(0.9, 0.1), p)
    SL.progress_driver(r.target, 'location', 2, LERP(0.55, 0.5), p)
    return dict(what='A dronie at full throttle: it starts almost on the loader\'s bucket and blasts backwards and upwards, swinging round 40 deg, until the loader is a small shape on the floor 17 m away and 8.5 m below.',
                recipe=['Distance 2.3 -> 17 m and height 0.9 -> 8.5 m, both in ratio space so the view tips down steadily; orbit 15 -> 55 deg; one Progress curve',
                        'Already moving on frame 1, fastest about a third of the way in, easing to 22 % of the average speed', '18 mm'])


@shot('A36', 'Chase Orbit', 'SCL1000', None, 'Low and close, it circles the loader 400 deg at a constant clip, leaning into the turn.', kind='new')
def A36(M):
    r = SL.orbit_rig(M, az=-30, dist=3.2, height=1.1, target=(0.1, 0, 0.55), lens=18, shake=True)
    p = SL.progress([K(1, 0.0, vout=0.85 * AVG, out=0.3), K(90, 1.0, vin=0.85 * AVG, inn=0.3)])
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(-30.0, 370.0, rad=True), p)
    SL.progress_driver(r.mover, 'location', 2, '1.1 + 0.35 * sin(p * 6.28318 * 1.5)', p)
    SL.anim(r.cam, 'rotation_euler', 2, [K(1, -14.0)])
    return dict(what='A racing drone circling the loader like a gate: low, close and fast, more than a full turn at an even speed, leaning into the circle and bobbing a little in height.',
                recipe=['Orbit -30 -> 370 deg on a near-even curve (about 110 deg/s round the loader), 3.2 m out, 0.75-1.45 m up',
                        'A steady 14 deg lean into the direction of travel on the camera', '18 mm'],
                _names=BANK)


@shot('A37', 'Sky Drop', 'JLG450AJ', None, 'Noses over from 19 m up, dives at the lift, pulls out to skim past its side and looks back.', kind='new')
def A37(M):
    pts = [(20, 14.5, 19), (14, 10.2, 12.5), (9, 6.8, 6.5), (5.2, 5.0, 2.6), (2.0, 4.4, 1.3), (-1.8, 4.6, 1.2), (-5.6, 3.8, 1.5), (-8.6, 1.4, 2.0)]
    r = fpv_camera(M, pts, [K(1, 0.0, vout=0.8 * AVG, out=0.35), K(48, 0.62, vel=1.35 * AVG, inn=0.35, out=0.3), K(90, 1.0, vin=0.4 * AVG, inn=0.45)],
                   lambda fr, pos, tan: (0.3, 0.0, 1.0), lens=20, bank_k=0.6)
    return dict(what='From high above and far off, the drone noses over and dives straight at the lift, gathering speed, pulls out at the bottom to skim past its side at head height and swings round to look back at it as it slows.',
                recipe=[f'Smooth {r.path_length:.0f} m path from 19 m up; up to about {r.peak_speed:.0f} m/s in the dive', 'Passes about 3.5 m from the side, banking through the pull-out and the turn back',
                        'Looks at the lift the whole way; 20 mm'],
                _names=FPV_NAMES)


# =============================================================================== new: high motion
@shot('A38', 'Hard Cut Rush', 'KX033', None, 'Four high-speed moves cut together at full speed, all sweeping the same way.', kind='new', mb_pos='START')
def A38(M):
    r = SL.orbit_rig(M, az=150, dist=8.5, target=(0, 0, 1.2), lens=24, elev=14, shake=True)
    keyed_cut(r.orbit, 'rotation_euler', 2, [[K(1, 150, vout=-1.5, out=0.3), K(22, 62, vel=-7.0, inn=0.3)],
                                            [K(23, 28, vel=-0.8, out=0.3), K(44, 10, vel=-0.6, inn=0.3)],
                                            [K(45, 30, vel=-6.0, out=0.3), K(66, -70, vel=-3.0, inn=0.3)],
                                            [K(67, 140, vel=-8.0, out=0.15), K(80, 40, vel=-0.8, inn=0.4, out=0.12), K(90, 35, vin=-0.1, inn=0.6)]])
    keyed_cut(r.elev, 'rotation_euler', 1, [[K(1, 14), K(22, 10, inn=0.3)], [K(23, 72, vel=-2.5, out=0.3), K(44, 34, vel=-1.0, inn=0.3)],
                                           [K(45, 6, vel=0), K(66, 6, vel=0)], [K(67, 16, vel=-0.4, out=0.3), K(90, 9, vin=-0.05, inn=0.6)]])
    keyed_cut(r.mover, 'location', 0, [[K(1, -8.5), K(22, -7.5, inn=0.3)], [K(23, -15.0, vel=0.6, out=0.3), K(44, -7.2, vel=0.15, inn=0.3)],
                                       [K(45, -5.5, vel=0), K(66, -5.5, vel=0)], [K(67, -9.0, vel=0.2, out=0.3), K(80, -6.6, vel=0.02, inn=0.4, out=0.3), K(90, -6.4, vin=0.005, inn=0.6)]], deg=False)
    keyed_cut(r.target, 'location', 0, [[K(1, 0.0), K(22, 0.0)], [K(23, 0.8), K(44, 0.8)], [K(45, 0.6), K(66, 0.6)], [K(67, 0.0), K(90, 0.0)]], deg=False)
    keyed_cut(r.target, 'location', 2, [[K(1, 1.2), K(22, 1.2)], [K(23, 0.8), K(44, 0.8)], [K(45, 0.9), K(66, 0.9)], [K(67, 1.2), K(90, 1.2)]], deg=False)
    keyed_cut(r.cam.data, 'lens', 0, [[K(1, 24.0), K(22, 24.0)], [K(23, 20.0), K(44, 20.0)], [K(45, 18.0), K(66, 18.0)], [K(67, 28.0), K(90, 28.0)]], deg=False)
    keyed_cut(r.cam, 'rotation_euler', 2, [[K(1, 0.0), K(22, 14.0, vel=0.8)], [K(23, 4.0), K(44, 6.0)], [K(45, 16.0, vel=-0.3), K(66, 10.0)],
                                           [K(67, 18.0, vel=-0.5, out=0.3), K(84, 0.0, vel=0, inn=0.5), K(90, 0.0, vel=0)]])
    return dict(what='A high-energy edit in one camera: four fast moves, each cut at full speed into the next and all sweeping the same way: a whip round the back, a dive from above onto the front, a low whip across the bucket, and a slingshot that brakes onto the hero angle.',
                recipe=['f1-f22 whip 150 -> 62 deg at 14 deg up; f23-f44 dive from 72 to 34 deg up, 15 -> 7 m; f45-f66 low whip 30 -> -70 deg at 6 deg up; f67-f90 slingshot 140 -> 35 deg braking into a drift',
                        'Lens per shot: 24, 20, 18, 28 mm; bank on every move', 'Constant keys at each cut; motion blur starts on the frame so nothing smears across a cut'],
                _names=BANK)


@shot('A39', 'Snap Orbit', 'JLG450AJ', None, 'Three fast 95 deg snaps round the lift, each pushing in, with drifting holds between.', kind='new')
def A39(M):
    t = (0.4, 0, 1.0)
    r = SL.orbit_rig(M, az=15, dist=11.0, height=1.5, target=t, lens=28, shake=True)
    drift, dd, snaps = 0.2, -0.01, [(10, 18), (38, 46), (66, 74)]
    a, d, fp = 15.0, 11.0, 1
    orb, dist, bank = [K(1, a, vel=drift)], [K(1, d, vel=dd)], [K(1, 0.0, vel=0)]
    for s0, s1 in snaps:
        a += drift * (s0 - fp)
        d += dd * (s0 - fp)
        orb.append(K(s0, a, vel=drift, out=0.3))
        dist.append(K(s0, d, vel=dd, out=0.3))
        a += 95.0
        d -= 0.95
        orb.append(K(s1, a, vel=drift, inn=0.45))
        dist.append(K(s1, d, vel=dd, inn=0.45))
        bank += [K(s0, 0.0, vel=0, out=0.5), K(s0 + 4, -10.0, vel=0, inn=0.5, out=0.5), K(s1 + 2, 0.0, vel=0, inn=0.5)]
        fp = s1
    a += drift * (90 - fp)
    d += dd * (90 - fp)
    orb.append(K(90, a, vel=drift))
    dist.append(K(90, d, vel=dd))
    SL.anim(r.orbit, 'rotation_euler', 2, orb)
    SL.anim(r.mover, 'location', 0, dist, deg=False)
    SL.anim(r.cam, 'rotation_euler', 2, bank)
    return dict(what='The orbit in beats: the camera snaps 95 deg round the lift in a third of a second, pushing in a step and leaning, drifts for a moment, then snaps again, three times, ending on the far side close in.',
                recipe=['Snaps f10-f18, f38-f46 and f66-f74 of 95 deg each, a slow drift between (never a dead stop)',
                        f'Distance 11 -> {d:.1f} m in three steps with the snaps; 10 deg lean on each snap', '28 mm'],
                _names=BANK)


@shot('A40', 'Vortex', 'SCL1000', None, 'A 450 deg spiral pushing in from 15 m to 3.9 m, rolling into the spin.', kind='new')
def A40(M):
    t = (0.1, 0, 0.6)
    r = SL.orbit_rig(M, az=-40, dist=15.0, height=7.0, target=t, lens=28, shake=True)
    p = SL.progress([K(1, 0.0, vout=0.3 * AVG, out=0.45), K(90, 1.0, vin=0.15 * AVG, inn=0.5)])
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(-40.0, 410.0, rad=True), p)
    SL.progress_driver(r.mover, 'location', 0, LOG(15.0, 3.9), p)
    SL.progress_driver(r.mover, 'location', 2, LOG(7.0, 0.9), p)
    SL.progress_driver(r.cam, 'rotation_euler', 2, 'radians(-30.0 * sin(p * pi))', p)
    return dict(what='Spirals in like water down a drain: one and a quarter turns round the loader, dropping and closing from 15 m to under 4 m, the frame rolling into the spin and back level as it lands on a low, close three-quarter.',
                recipe=['Orbit -40 -> 410 deg, distance 15 -> 3.9 m and height 7 -> 0.9 m in ratio space, one Progress curve (slow start, fastest mid-shot, slow end)',
                        'Roll rides the same curve: 0 -> 30 deg into the turn -> 0', '28 mm'],
                _names={('CAM', 'rotation_euler', 2): ('Roll', 'deg')})


# =============================================================================== new: up close perspective
@shot('A41', 'Bucket Slide', 'KX033', None, '16 mm, a third of a metre off the bucket, sliding across it under the arm.', kind='new')
def A41(M):
    bk = M.P('bucket')
    r = SL.free_camera(M, lens=16, target=(bk.x + 0.1, bk.y, 0.32))
    r.cam.parent = r.base
    p = R6.s_land()
    SL.progress_driver(r.cam, 'location', 1, LERP(bk.y - 1.0, bk.y + 1.0), p)
    SL.progress_driver(r.cam, 'location', 0, f'{M.poi["bucket"]["max"][0] + 0.4:.3f} - 0.08 * sin(p * pi)', p)
    SL.progress_driver(r.cam, 'location', 2, '0.26 + 0.06 * sin(p * pi)', p)
    return dict(what='Right in on the bucket: a 16 mm lens a third of a metre from it slides across the front of the bucket, the arm towering overhead, while the cab and tracks swing round behind.',
                recipe=['Camera 0.26-0.32 m up, 0.32-0.4 m in front of the bucket, slides 2 m across it on one Progress curve (still moving at the end)',
                        'Aimed at the bucket the whole time, so everything behind it swings', '16 mm: the wide lens close up stretches the bucket and shrinks the cab'])


@shot('A42', 'Track Creep', 'KX033', None, '16 mm at track height, creeping along the track while the excavator towers over it.', kind='new')
def A42(M):
    r = SL.free_camera(M, lens=16, target=(0.4, 0.25, 1.1))
    r.cam.parent = r.base
    p = SL.progress([K(1, 0.0, vout=0.6 * AVG, out=0.3), K(90, 1.0, vin=0.6 * AVG, inn=0.3)])
    SL.progress_driver(r.cam, 'location', 0, LERP(-2.8, 0.9), p)
    SL.anim(r.cam, 'location', 1, [K(1, 1.26)], deg=False)
    SL.anim(r.cam, 'location', 2, [K(1, 0.18)], deg=False)
    SL.progress_driver(r.target, 'location', 0, LERP(0.4, 4.1), p)
    return dict(what='From the floor: the camera creeps forward 18 cm off the ground beside the track, the track sliding past close on one side while the cab and boom tower overhead, until the bucket comes into view ahead.',
                recipe=['Camera 0.18 m up, half a metre off the side of the left track, creeps 3.7 m forward at a near-even pace',
                        'Aim stays 3.2 m ahead and a little toward the machine, so it looks along the track and up', '16 mm'])


@shot('A43', 'Close Orbit', 'SCL1000', None, '18 mm orbit round the bucket at 1.25 m: the bucket stays big, the loader swings behind.', kind='new')
def A43(M):
    bk = M.P('bucket')
    r = SL.orbit_rig(M, az=-55, dist=1.25, height=0.55, target=(bk.x, bk.y, 0.3), lens=18, pivot=(bk.x, bk.y))
    p = R6.s_land()
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(-55.0, 60.0, rad=True), p)
    return dict(what='An orbit pivoting on the bucket instead of the loader: 1.25 m from the bucket with an 18 mm lens, so the bucket holds the frame while the arms, cab and tracks swing round behind it in exaggerated perspective.',
                recipe=['Pivot at the bucket, 1.25 m out, 0.55 m up; orbit -55 -> 60 deg on one Progress curve (still moving at the end)', 'Aimed at the bucket', '18 mm'])


@shot('A44', 'Close Dolly Zoom', 'KX033', None, 'Dolly zoom on the cab from 1.9 m at 14 mm out to 8.6 m at 63 mm.', kind='new')
def A44(M):
    cb = M.P('cab')
    d0, d1, l0 = 1.9, 8.6, 14.0
    r = SL.orbit_rig(M, az=125, dist=d0, height=1.9, target=(cb.x, cb.y, 1.75), lens=l0, pivot=(cb.x, cb.y))
    p = R6.s_land()
    SL.progress_driver(r.mover, 'location', 0, LOG(d0, d1), p)
    SL.progress_driver(r.cam.data, 'lens', None, f'{l0 / d0:.5f} * {LOG(d0, d1)}', p)
    return dict(what='The up-close perspective trick: it starts almost touching the cab with a very wide lens and pulls back while zooming in, so the cab holds its size while everything behind it, the boom, bucket and floor, slides in and compresses.',
                recipe=[f'Pivot at the cab, pull back {d0} -> {d1} m in ratio space while the lens goes {l0:.0f} -> {l0 * d1 / d0:.0f} mm (lens = distance x {l0 / d0:.2f}), one Progress curve',
                        'Camera 1.9 m up, off the left rear of the cab', 'The reverse of P4 Dolly Zoom, from much closer'])


@shot('A45', 'Rail Push Past', 'JLG450AJ', None, '14 mm push that skims past the platform rail corner and looks back down the boom.', kind='new')
def A45(M):
    r = SL.free_camera(M, lens=14, target=(2.7, 0, 1.1))
    r.cam.parent = r.base
    p = R6.s_land()
    path = SmoothPath([(6.0, 2.4, 1.5), (4.6, 1.75, 1.4), (3.4, 1.34, 1.35), (2.2, 1.38, 1.4), (1.2, 1.6, 1.5)])
    key_path(r.cam, r.target, path, p, lambda fr: tuple(Vector((2.7, 0.0, 1.1)).lerp(Vector((-2.2, 0.0, 1.6)), sstep(0.15, 0.85, fr))))
    return dict(what='A wide-lens push right past the platform: the rail corner swells and rushes by just outside the lens while the camera turns to look back along the lift, the boom stretching away to the turntable.',
                recipe=[f'Smooth {path.total:.1f} m path 1.35-1.5 m up, passing about 0.4 m outside the platform rail', 'Aim slides from the platform to the far end of the boom as it passes',
                        '14 mm; one Progress curve (slow start, still moving at the end)'])


ORDER = ['A18b-4', 'A18b-5', 'A18b-6', 'A18d-4', 'A18d-5', 'A18d-6', 'A24-4', 'A24-5', 'A24-6', 'A24-7', 'A28-4', 'A28-5', 'A30-3', 'A30-4',
         'A32', 'A33', 'A34', 'A35', 'A36', 'A37', 'A38', 'A39', 'A40', 'A41', 'A42', 'A43', 'A44', 'A45']
assert sorted(ORDER) == sorted(SHOTS), set(ORDER) ^ set(SHOTS)
