"""
shots_r3.py - round 3 of Machine Shot Lab.

Your round-2 notes: 15 kept, O2 dropped (the trimmed S), SX narrowed to b and e, 10 tweaks.
Each tweak comes in three versions (a, b, c) shown next to the round-2 one. O2 is rebuilt on your SX pick.
Option sets: EX (how a move ends), LX (lens), VX (camera height). Timings come from presets.py.
"""
import math
from mathutils import Vector
from . import shotlab as SL
from . import presets as PR
from .shotlab import K, LOG, LERP
from . import shots as R1
from . import shots_r2 as R2

ROUND = 3
SHOTS = {}
HALF = (640, 360)


def shot(sid, title, machine, family, res=HALF, group=None, panel=None, props=(), mb_pos='CENTER', was=None, status='variant'):
    def deco(fn):
        SHOTS[sid] = dict(id=sid, fn=fn, title=title, machine=machine, family=family, res=res, group=group,
                          panel=panel, props=props, mb_pos=mb_pos, was=was, status=status)
        return fn
    return deco


def tz(M, f=0.42):
    return M.height * f


def end_slope(v0, v1, f0, f1, frac):
    return frac * (v1 - v0) / float(f1 - f0)


def prog(timing):
    """timing = (preset, strength) or an explicit list of keys for a 0 -> 1 Progress channel."""
    if isinstance(timing, tuple):
        return PR.progress(*timing)
    return SL.progress(timing)


def tlabel(timing, custom='custom'):
    return PR.label(*timing) if isinstance(timing, tuple) else custom


# =============================================================================== O2 rebuilt on your SX pick
@shot('O2', 'S-Orbit 180', 'JLG450AJ', 'O', res=(1280, 720), was='B2', status='rebuilt')
def O2(M):
    r = R2._s_orbit(M)
    PR.apply(r.orbit, 'rotation_euler', 2, 'hard_s', -90, 90, strength=2)
    return dict(what='Side to side through the front on your SX pick: Hard S 2, long slow ends and a fast middle.',
                recipe=['Orbit -90 -> +90 deg, 2 keys, flat handles 0.85 (Hard S 2, peak 6.7x average)',
                        'Say "O2 Expo" for the other S you kept (SX b)', '35 mm, 2.0 m up'])


# =============================================================================== O4 Helix Rise: keep moving to the last frame
def _o4(M, e, inn_o, inn_h):
    d = SL.fit_orbit(M, 30, range(-150, 31, 15), 2.5, (0, 0, 1.0), fill=0.78)
    r = SL.orbit_rig(M, az=-150, dist=d, height=0.6, target=(0, 0, 0.8), lens=30)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, -150, out=0.45), K(90, 30, vin=end_slope(-150, 30, 1, 90, e), inn=inn_o)])
    SL.anim(r.cam, 'location', 2, [K(10, 0.6, out=0.35), K(90, 6.5, vin=end_slope(0.6, 6.5, 10, 90, e), inn=inn_h)], deg=False)
    SL.anim(r.target, 'location', 2, [K(1, 0.8, out=0.5), K(90, 1.25, vin=end_slope(0.8, 1.25, 1, 90, e), inn=0.5)], deg=False)
    return r


for _sid, _e, _io, _ih, _lab in (('O4a', 0.04, 0.70, 0.75, 'ends at 4 % speed'), ('O4b', 0.08, 0.65, 0.72, 'ends at 8 % speed'),
                                 ('O4c', 0.15, 0.60, 0.70, 'ends at 15 % speed')):
    def _mk(sid, e, io, ih, lab):
        @shot(sid, 'Helix Rise', 'JLG450AJ', 'O', group='O4', panel=lab)
        def fn(M):
            _o4(M, e, io, ih)
            return dict(what=lab, recipe=[f'Orbit -150 -> 30 deg now runs to f90 (was f80) and leaves the last key at {int(e * 100)} % of its average speed',
                                          f'Height 0.6 -> 6.5 m (f10-90) and target rise end on the same {int(e * 100)} % slope', f'In-handles {io} / {ih}'])
        return fn
    _mk(_sid, _e, _io, _ih, _lab)


# =============================================================================== P1 Push-In: slow, fast, slow
def _p1(M, preset, st):
    t0 = Vector((0, 0, tz(M)))
    d0 = SL.fit_distance(M, 35, 50, 1.75, t0, fill=0.8)
    r = SL.orbit_rig(M, az=50, dist=d0, height=1.75, target=t0, lens=35)
    cab = M.P('cab')
    t1 = Vector((cab.x + 0.45, cab.y + 0.1, cab.z - 0.1))
    p = PR.progress(preset, st)
    SL.progress_driver(r.mover, 'location', 0, LOG(d0, 3.3), p)
    SL.progress_driver(r.mover, 'location', 2, LERP(1.75, 1.95), p)
    for i in range(3):
        SL.progress_driver(r.target, 'location', i, LERP(t0[i], t1[i]), p)
    return d0


for _sid, _pr, _st, _lab in (('P1a', 'hard_s', 2, 'Hard S 2'), ('P1b', 'expo_s', 2, 'Expo S'), ('P1c', 'hard_s', 1, 'Hard S 1 (gentler)')):
    def _mk(sid, pr, st, lab):
        @shot(sid, 'Push-In', 'KX033', 'P', group='P1', panel=lab)
        def fn(M):
            d0 = _p1(M, pr, st)
            return dict(what=lab, recipe=[f'One Progress channel on {PR.label(pr, st)} drives everything',
                                          f'Distance {d0:.1f} -> 3.3 m in ratio space, height 1.75 -> 1.95 m, target machine -> cab', '35 mm'])
        return fn
    _mk(_sid, _pr, _st, _lab)


# =============================================================================== P3 Pull-Out Reveal: closer end, longer landing
def _p3(M, fill, inn, e):
    pf = M.P('platform')
    t_end = Vector((0.3, 0.0, 1.0))
    h_end = 2.4
    d_end = SL.fit_distance(M, 28, 30, h_end, t_end, fill=fill)
    r = SL.orbit_rig(M, az=30, dist=4.2, height=1.2, target=(pf.x, pf.y, pf.z + 0.1), lens=28)
    p = prog([K(1, 0.0, vout=0.534 / 89, out=0.25), K(90, 1.0, vin=e / 89, inn=inn)])
    SL.progress_driver(r.mover, 'location', 0, LOG(4.2, d_end), p)
    SL.progress_driver(r.mover, 'location', 2, LERP(1.2, h_end), p)
    SL.progress_driver(r.target, 'location', 0, LERP(pf.x, t_end.x), p)
    SL.progress_driver(r.target, 'location', 2, LERP(pf.z + 0.1, t_end.z), p)
    return d_end


for _sid, _fill, _inn, _e, _lab in (('P3a', 0.86, 0.80, 0.08, 'ends closer, settles to 8 %'), ('P3b', 0.86, 0.90, 0.03, 'ends closer, settles to 3 %'),
                                    ('P3c', 0.78, 0.85, 0.05, 'a little wider, settles to 5 %')):
    def _mk(sid, fill, inn, e, lab):
        @shot(sid, 'Pull-Out Reveal', 'JLG450AJ', 'P', group='P3', panel=lab)
        def fn(M):
            d_end = _p3(M, fill, inn, e)
            return dict(what=lab, recipe=[f'Distance 4.2 -> {d_end:.1f} m (was 12.5): the lift fills about {int(fill * 100)} % of the frame at the end',
                                          f'Same start as round 2 (moving at half speed on frame 1, out-handle 0.25); in-handle {inn} (was 0.5), last key at {int(e * 100)} % speed (was 36 %)',
                                          'One Progress channel: height 1.2 -> 2.4 m, target platform -> machine centre', '28 mm'])
        return fn
    _mk(_sid, _fill, _inn, _e, _lab)


# =============================================================================== P5 Punch-In: more bounce
P5_LENS = {
    'P5a': ('one big overshoot', [K(30, 75.0, vel=0, inn=0.25, out=0.45), K(47, 68.0, vel=0, inn=0.55, out=0.4)]),
    'P5b': ('two bounces', [K(30, 74.0, vel=0, inn=0.25, out=0.5), K(38, 65.5, vel=0, inn=0.5, out=0.5), K(46, 69.6, vel=0, inn=0.5, out=0.5),
                              K(55, 68.0, vel=0, inn=0.55, out=0.4)]),
    'P5c': ('springy, three bounces', [K(30, 75.0, vel=0, inn=0.25, out=0.5), K(37, 64.5, vel=0, inn=0.5, out=0.5), K(44, 70.6, vel=0, inn=0.5, out=0.5),
                                         K(51, 66.9, vel=0, inn=0.5, out=0.5), K(59, 68.0, vel=0, inn=0.55, out=0.4)]),
}
for _sid, (_lab, _ks) in P5_LENS.items():
    def _mk(sid, lab, ks):
        @shot(sid, 'Punch-In', 'KX033', 'P', group='P5', panel=lab)
        def fn(M):
            t = (0, 0, tz(M))
            d = SL.fit_distance(M, 32, 30, 1.6, t, fill=0.8)
            r = SL.orbit_rig(M, az=30, dist=d, height=1.6, target=t, lens=32)
            SL.anim(r.orbit, 'rotation_euler', 2, [K(1, 30), K(90, 37)], interp='LINEAR')
            keys = [K(1, 32, interp='LINEAR'), K(20, 33, vout=1 / 19, out=0.35)] + [K(k.f, k.v, vel=k.vin, inn=k.inn, out=k.out) for k in ks] + [K(90, 71, vin=0.01, inn=0.5)]
            SL.anim(r.cam.data, 'lens', 0, keys)
            peaks = ', '.join(f'{k.v:g}' for k in ks)
            return dict(what=lab, recipe=['Lens 32 -> 33 mm creep (f1-20), punch to 68 mm in 10 frames', f'Bounce keys (mm): {peaks}; every peak flat, handles 0.5 so each bounce is round',
                                          'Then creeps on to 71 mm. Orbit 30 -> 37 deg Linear underneath'])
        return fn
    _mk(_sid, _lab, _ks)


# =============================================================================== P7 Detail Creep: at an angle
def _p7(M, az, dz):
    dc = M.P('decal_boom')
    r = SL.orbit_rig(M, az=az, dist=4.2, height=dc.z + dz, target=tuple(dc), lens=85, pivot=(dc.x, dc.y))
    SL.use_dof(r, fstop=2.8, focus=r.target)
    p = SL.progress([K(1, 0.0), K(90, 1.0)], interp='LINEAR')
    SL.progress_driver(r.mover, 'location', 0, LOG(4.2, 2.9), p)
    SL.progress_driver(r.mover, 'location', 1, LERP(0.3, -0.3), p)
    return r


for _sid, _az, _dz, _lab in (('P7a', 45, 0.1, '45 deg from the front, level'), ('P7b', 135, 0.6, 'from behind, looking along the boom'),
                             ('P7c', 60, -0.9, 'low, looking up at it')):
    def _mk(sid, az, dz, lab):
        @shot(sid, 'Detail Creep', 'KX033', 'P', group='P7', panel=lab)
        def fn(M):
            _p7(M, az, dz)
            return dict(what=lab, recipe=[f'Pivot on the boom decal, camera at {az} deg (round 2: 90, square on), {dz:+.1f} m from decal height',
                                          'Distance 4.2 -> 2.9 m in ratio space, Linear; slide 0.6 m', '85 mm, f/2.8, focus locked to the decal: the boom falls out of focus along its length'])
        return fn
    _mk(_sid, _az, _dz, _lab)


# =============================================================================== T2 Parallax Slider: focus
T2_PROPS = R1.SHOTS['D2']['props']
T2_POSTS = (('wall', (-0.35, 10.75), 0.0, 1.0, (0.14, 0.14, 3.2)), ('wall', (1.15, 10.9), 0.0, 1.0, (0.14, 0.14, 3.2)))


def _t2(M):
    r = SL.tripod_rig(M, (-1.0, 13.5, 1.1), look_at=(-1.0, 0, 1.35), lens=85)
    SL.anim(r.tripod, 'location', 0, [K(1, -1.0, out=0.3), K(90, 1.0, inn=0.3)], deg=False)
    return r


@shot('T2a', 'Parallax Slider', 'KX033', 'T', group='T2', panel='shallow focus on the machine', props=T2_PROPS)
def T2a(M):
    r = _t2(M)
    SL.use_dof(r, fstop=1.2, distance=12.9)
    return dict(what='a', recipe=['Same slide (2 m, handles 0.3)', '85 mm at f/1.2 focused on the machine (12.9 m): the blocks in front and the pillars behind go soft'])


@shot('T2b', 'Parallax Slider', 'KX033', 'T', group='T2', panel='rack focus: blocks, then machine', props=T2_PROPS)
def T2b(M):
    r = _t2(M)
    SL.use_dof(r, fstop=1.4, distance=5.6)
    PR.apply(r.cam.data, 'dof.focus_distance', 0, 'hard_s', 5.6, 12.9, 28, 62, strength=1)
    return dict(what='b', recipe=['Same slide', 'Focus 5.6 m (front blocks) -> 12.9 m (machine) over f28-62 on Hard S 1', '85 mm at f/1.4'])


@shot('T2c', 'Parallax Slider', 'KX033', 'T', group='T2', panel='posts wipe past close to the lens', props=T2_PROPS + T2_POSTS)
def T2c(M):
    r = _t2(M)
    SL.use_dof(r, fstop=1.8, distance=12.9)
    return dict(what='c', recipe=['Same slide plus two thin posts 2.6-2.8 m from the lens: they cross the frame as big soft wipes', '85 mm at f/1.8 focused on the machine'])


# =============================================================================== T4 Crane Up: one curve for everything, no kick at the start
def _t4(M, timing, e0, e1, az0, az1, d0=4.2, d1=None):
    t = (0.05, 0, 0.5)
    r = SL.orbit_rig(M, az=az0, dist=d0, target=t, lens=28, elev=e0)
    p = prog(timing)
    SL.progress_driver(r.elev, 'rotation_euler', 1, LERP(e0, e1, rad=True), p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(az0, az1, rad=True), p)
    if d1:
        SL.progress_driver(r.mover, 'location', 0, '-(' + LOG(d0, d1) + ')', p)
    return r


T4_VAR = {
    'T4a': (('glide', 2), 4, 66, 20, 34, None, 'Glide 2: moving on frame 1, slows all the way'),
    'T4b': ([K(1, 0.0, out=0.4), K(90, 1.0, inn=0.5)], 3, 72, 20, 38, None, 'round-2 timing, but one curve and more height'),
    'T4c': (('glide', 2), 20, 74, 20, 32, 6.2, 'starts above the roof, rises and pulls back'),
}
for _sid, _v in T4_VAR.items():
    def _mk(sid, v):
        tm, e0, e1, a0, a1, d1, lab = v
        @shot(sid, 'Crane Up', 'SCL1000', 'T', group='T4', panel=lab)
        def fn(M):
            _t4(M, tm, e0, e1, a0, a1, 4.2, d1)
            rec = [f'One Progress channel ({tlabel(tm, "out 0.4 / in 0.5, as round 2")}) drives elevation {e0} -> {e1} deg and the drift {a0} -> {a1} deg together',
                   'Round 2 ran a Linear drift under an eased rise: the camera slid sideways first and then turned upward, a 10 deg change of direction in one frame at the start']
            if d1:
                rec.append(f'Distance 4.2 -> {d1} m in ratio space on the same curve. Starting above the roof (1.42 m) means the top never flips into view')
            rec.append('Arc rig around the target, 28 mm')
            return dict(what=lab, recipe=rec)
        return fn
    _mk(_sid, _v)


# =============================================================================== T6 High Pass: curves on the fly-out
def _t6(M, xs, ys, zs):
    """Camera parented to the machine frame; xs/ys/zs are key lists in metres (machine frame)."""
    r = SL.free_camera(M, lens=42, target=(0, 0, 1.0))
    r.cam.parent = r.base
    r.cam.location = (xs[0].v, ys[0].v, zs[0].v)
    SL.anim(r.cam, 'location', 0, xs, deg=False)
    SL.anim(r.cam, 'location', 1, ys, deg=False)
    SL.anim(r.cam, 'location', 2, zs, deg=False)
    return r


T6_NAMES = {('CAM', 'location', 0): ('Cam X (fwd)', 'm'), ('CAM', 'location', 1): ('Cam Y (left)', 'm'), ('CAM', 'location', 2): ('Cam Z (up)', 'm')}
V_IN = -22.0 / 89            # round-2 speed along x, m per frame


@shot('T6a', 'High Pass', 'KX033', 'T', group='T6', panel='eases out on the exit')
def T6a(M):
    xs = [K(1, 12.0, vout=V_IN, out=1 / 3), K(45, 12.0 + 44 * V_IN, vel=V_IN, inn=1 / 3, out=0.3), K(90, -4.5, vin=0.12 * V_IN, inn=0.62)]
    _t6(M, xs, [K(1, 6.5)], [K(1, 8.0)])
    return dict(what='a', recipe=['Straight line, same speed in as round 2 until the pass (f45)', 'Then slows to 12 % on the way out: the x curve bends flat at the end',
                                  '8 m up, 6.5 m off the side, 42 mm'], _names=T6_NAMES)


@shot('T6b', 'High Pass', 'KX033', 'T', group='T6', panel='pulls up and away')
def T6b(M):
    xs = [K(1, 12.0, vout=V_IN, out=1 / 3), K(45, 12.0 + 44 * V_IN, vel=V_IN, inn=1 / 3, out=0.3), K(90, -4.0, vin=0.2 * V_IN, inn=0.55)]
    zs = [K(1, 8.0), K(42, 8.0, vel=0, out=0.55), K(90, 11.5, vin=0.07, inn=0.3)]
    _t6(M, xs, [K(1, 6.5)], zs)
    return dict(what='b', recipe=['Same pass in', 'From f42 the camera climbs 8 -> 11.5 m, slowly at first, while it slows along x: the path curves up like a drone pulling away',
                                  '42 mm'], _names=T6_NAMES)


@shot('T6c', 'High Pass', 'KX033', 'T', group='T6', panel='arcs out to the side')
def T6c(M):
    xs = [K(1, 12.0, vout=V_IN, out=1 / 3), K(45, 12.0 + 44 * V_IN, vel=V_IN, inn=1 / 3, out=0.3), K(90, -3.0, vin=0.15 * V_IN, inn=0.6)]
    ys = [K(1, 6.5), K(40, 6.5, vel=0, out=0.5), K(90, 10.5, vin=0.03, inn=0.4)]
    zs = [K(1, 8.0), K(40, 8.0, vel=0, out=0.5), K(90, 9.0, vin=0.005, inn=0.5)]
    _t6(M, xs, ys, zs)
    return dict(what='c', recipe=['Same pass in', 'From f40 it swings out 4 m to the side and up 1 m while slowing: the exit bends away in an arc', '42 mm'],
                _names=T6_NAMES)


# =============================================================================== T8 Crane Down: three ways
def _t8(M, timing, e0, e1, az0, az1, d0, d1, lens=30, tz_=1.0):
    r = SL.orbit_rig(M, az=az0, dist=d0, target=(0, 0, tz_), lens=lens, elev=e0)
    p = prog(timing)
    SL.progress_driver(r.elev, 'rotation_euler', 1, LERP(e0, e1, rad=True), p)
    if az1 != az0:
        SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(az0, az1, rad=True), p)
    if d1 != d0:
        SL.progress_driver(r.mover, 'location', 0, '-(' + LOG(d0, d1) + ')', p)
    return r


T8_VAR = {
    'T8a': ([K(1, 0.0, out=0.25), K(90, 1.0, vin=0.1 / 89, inn=0.55)], 58, 6, 150, 132, 11.0, 8.6, 30, 'comes down and in, round-2 timing on one curve'),
    'T8b': (('hard_s', 1), 52, 8, 140, 140, 11.0, 11.0, 30, 'straight down on Hard S 1, no drift'),
    'T8c': (('glide', 2), 50, -3, 150, 135, 10.0, 8.6, 32, 'down to a low hero angle on Glide 2'),
}
for _sid, _v in T8_VAR.items():
    def _mk(sid, v):
        tm, e0, e1, a0, a1, d0, d1, lens, lab = v
        @shot(sid, 'Crane Down', 'JLG450AJ', 'T', group='T8', panel=lab)
        def fn(M):
            _t8(M, tm, e0, e1, a0, a1, d0, d1, lens)
            rec = [f'One Progress channel ({tlabel(tm, "out 0.25 / in 0.55, ends at 10 % speed")}): elevation {e0} -> {e1} deg on the arc rig']
            rec.append(f'Drift {a0} -> {a1} deg on the same curve' if a1 != a0 else 'No drift: a pure crane move')
            if d1 != d0:
                rec.append(f'Distance {d0} -> {d1} m in ratio space so the lift keeps its size as the view goes side-on')
            rec.append(f'{lens} mm. Round 2 ran a Linear drift under the eased crane (a 23 deg change of direction in one frame) and lost a third of the machine size')
            return dict(what=lab, recipe=rec)
        return fn
    _mk(_sid, _v)


# =============================================================================== T9 Tilt-Down Reveal: same start, more curve at the end
def _bez(a, b, c, d, s):
    m = 1 - s
    return m * m * m * a + 3 * m * m * s * b + 3 * m * s * s * c + s * s * s * d


def split_keep_start(f0, v0, out0, f1, v1, inn1, fs):
    """Exact first part of a 2-key segment (flat handles out0 / inn1) up to frame fs, so a new ending can be
    attached without changing a single frame of the start. Returns out, inn (fractions), value and slope at fs."""
    P0, P1, P2, P3 = (f0, v0), (f0 + out0 * (f1 - f0), v0), (f1 - inn1 * (f1 - f0), v1), (f1, v1)
    lo, hi = 0.0, 1.0
    for _ in range(80):
        s = (lo + hi) / 2
        if _bez(P0[0], P1[0], P2[0], P3[0], s) < fs:
            lo = s
        else:
            hi = s
    s = (lo + hi) / 2
    L = lambda a, b: (a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s)
    A, B, C = L(P0, P1), L(P1, P2), L(P2, P3)
    D, E = L(A, B), L(B, C)
    F = L(D, E)
    return (A[0] - f0) / (F[0] - f0), (F[0] - D[0]) / (F[0] - f0), F[1], (F[1] - D[1]) / (F[0] - D[0])


def _t9(M, keys):
    r = SL.tripod_rig(M, (5.2, 3.0, 1.6), look_at=(0, 0, 1.3), lens=30)
    SL.anim(r.head, 'rotation_euler', 0, keys)
    return r


_T9_AVG = -31.0 / 89
_T9_OUT, _T9_INN, _T9_V42, _T9_S42 = split_keep_start(1, 28, 0.3, 90, -3, 0.55, 42)
T9_VAR = {
    'T9a': ('a longer settle', 0.30, 0.70, 0.06),
    'T9b': ('a long settle', 0.33, 0.85, 0.03),
    'T9c': ('the longest settle', 0.25, 0.95, 0.015),
}
for _sid, _v in T9_VAR.items():
    def _mk(sid, v):
        lab, o2, i2, e = v
        @shot(sid, 'Tilt-Down Reveal', 'KX033', 'T', group='T9', panel=f'{lab}: in-handle {i2}, ends at {e * 100:g} %')
        def fn(M):
            ks = [K(1, 28, out=_T9_OUT), K(42, _T9_V42, vin=_T9_S42, vout=_T9_S42, inn=_T9_INN, out=o2), K(90, -3, vin=e * _T9_AVG, inn=i2)]
            _t9(M, ks)
            return dict(what=lab, recipe=['Tilt +28 -> -3 deg. Frames 1-42 are exactly round 2 (the curve is split at f42, not re-drawn)',
                                          f'From f42: out-handle {o2}, in-handle {i2}, last key at {e * 100:g} % of average speed, so the tilt lands earlier and settles longer',
                                          'Tripod 1.6 m up, 30 mm'])
        return fn
    _mk(_sid, _v)


# =============================================================================== EX - how a move ends (same entry, six landings; 90-ish deg orbit, KX033)
EX_V, EX_F = 1.6, 40                     # cruise speed (deg / frame) and the frame where the ending starts
EX_Y = -10 + (EX_F - 1) * EX_V


def _ex_rig(M):
    t = (0, 0, tz(M))
    d = SL.fit_orbit(M, 35, range(-10, 111, 10), 1.7, t, fill=0.8)
    return SL.orbit_rig(M, az=-10, dist=d, height=1.7, target=t, lens=35)


def _ex_land(e):
    D = (90 - EX_F) * EX_V * (1 + 2 * e) / 3
    return [K(1, -10, interp='LINEAR'), K(EX_F, EX_Y, vel=EX_V, out=0.31), K(90, EX_Y + D, vin=e * EX_V, inn=0.62)]


def _ex_settle(kind):
    fp = 72
    peak = EX_Y + (fp - EX_F) * EX_V / 3
    ks = [K(1, -10, interp='LINEAR'), K(EX_F, EX_Y, vel=EX_V, out=0.31), K(fp, peak, vel=0, inn=0.62, out=0.45)]
    if kind == 'overshoot':
        ks += [K(88, peak - 4.2, vel=0, inn=0.55), K(90, peak - 4.2)]
    else:
        rest = peak - 4.5
        ks += [K(79, rest - 1.9, vel=0, inn=0.5, out=0.5), K(85, rest + 0.8, vel=0, inn=0.5, out=0.5), K(90, rest, vel=0, inn=0.55)]
    return ks


EX_VAR = {
    'EXa': ('Drift: ends at 35 % speed', _ex_land(0.35)),
    'EXb': ('Landing 1: ends at 20 %', _ex_land(0.20)),
    'EXc': ('Landing 2: ends at 8 %', _ex_land(0.08)),
    'EXd': ('Landing 3: ends at 3 %', _ex_land(0.03)),
    'EXe': ('Overshoot: 4 deg past, eases back', _ex_settle('overshoot')),
    'EXf': ('Bounce: past, back, past, settle', _ex_settle('bounce')),
}
for _sid, (_lab, _ks) in EX_VAR.items():
    def _mk(sid, lab, ks):
        @shot(sid, f'Ending: {lab}', 'KX033', 'X', group='EX', panel=lab, status='option')
        def fn(M):
            r = _ex_rig(M)
            SL.anim(r.orbit, 'rotation_euler', 2, ks)
            return dict(what=lab, recipe=[f'Same entry in every panel: Linear at {EX_V * 24:.0f} deg/s until f{EX_F}', f'Then: {lab}'])
        return fn
    _mk(_sid, _lab, _ks)


# =============================================================================== LX - lens (same size, same move)
def _lx(M, lens, elev=9.0):
    t = Vector((0, 0, tz(M)))
    az_mid = 45
    d = SL.fit_orbit(M, lens, range(15, 76, 10), t.z, t, fill=0.8)
    h = t.z + d * math.tan(math.radians(elev))
    d = SL.fit_orbit(M, lens, range(15, 76, 10), h, t, fill=0.8)
    r = SL.orbit_rig(M, az=15, dist=d, height=t.z + d * math.tan(math.radians(elev)), target=tuple(t), lens=lens)
    PR.apply(r.orbit, 'rotation_euler', 2, 'linear', 15, 75)
    return d


for _sid, _lens in (('LXa', 24), ('LXb', 35), ('LXc', 50), ('LXd', 85)):
    def _mk(sid, lens):
        @shot(sid, f'Lens: {lens} mm', 'KX033', 'X', group='LX', panel=f'{lens} mm', status='option')
        def fn(M):
            d = _lx(M, lens)
            return dict(what=f'{lens} mm', recipe=[f'{lens} mm from {d:.1f} m, 9 deg above the target: same machine size', 'Orbit 15 -> 75 deg Linear'])
        return fn
    _mk(_sid, _lens)


# =============================================================================== VX - camera height (same size, same move)
for _sid, _h, _tz, _fill, _lab in (('VXa', 0.35, 0.9, 0.9, 'worm 0.35 m'), ('VXb', 1.0, 0.95, 0.84, 'low 1.0 m'), ('VXc', 1.8, 1.05, 0.8, 'eye 1.8 m'),
                                   ('VXd', 4.6, 0.9, 0.78, 'high 4.6 m')):
    def _mk(sid, h, tzv, fill, lab):
        @shot(sid, f'Height: {lab}', 'KX033', 'X', group='VX', panel=lab, status='option')
        def fn(M):
            t = (0, 0, tzv)
            d = SL.fit_orbit(M, 35, range(15, 76, 10), h, t, fill=fill)
            r = SL.orbit_rig(M, az=15, dist=d, height=h, target=t, lens=35)
            PR.apply(r.orbit, 'rotation_euler', 2, 'linear', 15, 75)
            return dict(what=lab, recipe=[f'Camera {h} m up, target {tzv} m, {d:.1f} m away, 35 mm', 'Orbit 15 -> 75 deg Linear'])
        return fn
    _mk(_sid, _h, _tz, _fill, _lab)


ORDER = ['O2'] + [f'{g}{c}' for g in ('O4', 'P1', 'P3', 'P5', 'P7', 'T2', 'T4', 'T6', 'T8', 'T9') for c in 'abc'] + \
        ['EXa', 'EXb', 'EXc', 'EXd', 'EXe', 'EXf', 'LXa', 'LXb', 'LXc', 'LXd', 'VXa', 'VXb', 'VXc', 'VXd']
