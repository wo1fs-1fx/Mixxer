"""
shots_r2.py - round 2 of Machine Shot Lab.

Catalog codes (what you say when using the skill):
  O = orbit   P = push / pull / zoom   T = tripod and track moves (pan, tilt, slide, crane, fly-by)   H = handheld / cuts
Review-only comparison sets: SX (S-curve sharpness), HX (handheld intensity).
Angles in degrees. Machine frame: x forward, y left, z up. Orbit azimuth 0 = front, +90 = machine's left.

Round-1 preferences applied (from the notes on the review page):
  Linear by default for orbits and anything that loops (A1). Pivot orbits, never keyed X/Y (A5).
  Push / pull in ratio (log) space (A6). Dolly over zoom (A7). Landing ease = fast start, long settle (A3).
  Don't stop dead at the end unless asked (B3): end keys keep a little slope.
"""
import math
from mathutils import Vector
from . import shotlab as SL
from .shotlab import K, LOG, LERP

SHOTS = {}
HALF = (640, 360)


def shot(sid, title, machine, family, res=(1280, 720), group=None, panel=None, props=(), mb_pos='CENTER',
         was=None, status='new'):
    def deco(fn):
        SHOTS[sid] = dict(id=sid, fn=fn, title=title, machine=machine, family=family, res=res, group=group,
                          panel=panel, props=props, mb_pos=mb_pos, was=was, status=status)
        return fn
    return deco


def tz(M, f=0.42):
    return M.height * f


def pillars_behind(az_cam, rings):
    """Pillars on the far side of the machine from a camera at azimuth az_cam: rings = [(daz, r), ...]."""
    out = []
    for daz, r in rings:
        a = math.radians(az_cam + 180 + daz)
        out.append(('pillar', (r * math.cos(a), r * math.sin(a))))
    return tuple(out)


def expo_io(u):
    if u <= 0:
        return 0.0
    if u >= 1:
        return 1.0
    return 0.5 * 2 ** (20 * u - 10) if u < 0.5 else 1 - 0.5 * 2 ** (-20 * u + 10)


def trimmed_expo_keys(f_in, f_out, v0, v1):
    """Expo In-Out keyed outside the shot so frames 1 and 90 land exactly on v0 and v1: the S without the dead tails."""
    u0, u1 = (1 - f_in) / (f_out - f_in), (90 - f_in) / (f_out - f_in)
    y0, y1 = expo_io(u0), expo_io(u1)
    span = (v1 - v0) / (y1 - y0)
    a = v0 - y0 * span
    return [K(f_in, a, interp='EXPO', easing='EASE_IN_OUT'), K(f_out, a + span)]


# =============================================================================== SX - which S do you mean? (JLG 180 orbit, B2 set-up)
def _s_orbit(M):
    t = (0, 0, 1.0)
    d = SL.fit_orbit(M, 35, range(-90, 91, 10), 2.0, t, fill=0.8)
    return SL.orbit_rig(M, az=-90, dist=d, height=2.0, target=t, lens=35)


for _sid, _label, _kind, _a in (('SXa', 'Soft S 0.6 (round 1 B2)', 'bez', 0.6), ('SXb', 'Expo S (round 1 A8c)', 'expo', None),
                                ('SXc', 'Ramp 0.12: quick ends, steady middle', 'bez', 0.12), ('SXd', 'Quick S 0.3', 'bez', 0.3),
                                ('SXe', 'Hard S 0.85', 'bez', 0.85), ('SXf', 'Expo S, tails trimmed', 'trim', None)):
    def _mk(sid, label, kind, a):
        @shot(sid, f'S-curve: {label}', 'JLG450AJ', 'S', HALF, 'SX', label, status='new')
        def fn(M):
            r = _s_orbit(M)
            if kind == 'bez':
                keys = [K(1, -90, out=a), K(90, 90, inn=a)]
                rec = f'2 keys, flat handles {a:.2f} of the gap ({a * 89:.0f} frames): peak {1 / (1 - a):.1f}x average'
            elif kind == 'expo':
                keys = [K(1, -90, interp='EXPO', easing='EASE_IN_OUT'), K(90, 90)]
                rec = 'Interpolation Expo, Easing In and Out: peak 6.9x, long flat tails'
            else:
                keys = trimmed_expo_keys(-45, 135, -90, 90)
                rec = 'Expo In-Out keyed at frames -45 and 135, so the shot uses only its middle: still an S, but moving on frame 1 and frame 90'
            SL.anim(r.orbit, 'rotation_euler', 2, keys)
            return dict(recipe=['Orbit -90 -> +90 deg. ' + rec], what=label)
        return fn
    _mk(_sid, _label, _kind, _a)


# =============================================================================== O - orbits
@shot('O2', 'S-Orbit 180', 'JLG450AJ', 'O', was='B2', status='revised')
def O2(M):
    r = _s_orbit(M)
    SL.anim(r.orbit, 'rotation_euler', 2, trimmed_expo_keys(-45, 135, -90, 90))
    return dict(what='Side to side through the front on an S, with the slow tails cut off: it is already turning on frame 1, whips through the front, and is still turning on frame 90.',
                recipe=['Orbit -90 -> +90 deg in frame, Expo In-Out keyed at f-45 / f135 (outside the shot)',
                        'Keeps the Expo S you pointed at (A8c) but the start and end happen faster',
                        'Compare the other S shapes in SX'])


@shot('O3', 'Reveal Orbit', 'SCL1000', 'O', was='B3', status='revised')
def O3(M):
    t = (0.1, 0, 0.55)
    d = SL.fit_orbit(M, 40, range(35, 141, 15), 1.15, t, fill=0.72)
    r = SL.orbit_rig(M, az=140, dist=d * 1.12, height=1.15, target=t, lens=40)
    avg = -105 / 89
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, 140, vout=1.7 * avg, out=0.3), K(90, 35, vin=0.55 * avg, inn=0.45)])
    davg = -0.12 * d / 89
    SL.anim(r.mover, 'location', 0, [K(1, d * 1.12, vout=1.7 * davg, out=0.3), K(90, d, vin=0.55 * davg, inn=0.45)], deg=False)
    return dict(what='Opens mid-move from the rear quarter and slows onto the front three-quarter, but never stops.',
                recipe=[f'Orbit 140 -> 35 deg; first key slope {1.7 * avg:.2f} deg/frame, last key slope {0.55 * avg:.2f} deg/frame (still moving)',
                        'In-handle shortened 0.8 -> 0.45 so it no longer creeps to a stop', 'Distance eases in 12 % on the same timing', '40 mm'])


@shot('O5', 'Top-Down Push', 'SCL1000', 'O', was='B7', status='revised')
def O5(M):
    top = M.height
    r = SL.tripod_rig(M, (0, 0, 13.0), heading=0, tilt=-90, lens=35)
    SL.anim(r.head, 'rotation_euler', 2, [K(1, 0), K(90, 70)], interp='LINEAR')
    p = SL.progress([K(1, 0.0), K(90, 1.0)], interp='LINEAR')
    SL.progress_driver(r.tripod, 'location', 2, f'{top:.4f} + ' + LOG(13.0 - top, 3.6), p)
    return dict(what='Straight down, spinning and dropping in at an even zoom rate the whole way: no landing, it keeps coming.',
                recipe=['Pan 0 -> 70 deg Linear', f'Height above the machine top: {13.0 - top:.1f} -> 3.6 m in ratio space (driver), Progress Linear',
                        'Equal zoom ratio every frame, so it never feels like it slows or backs off'])


@shot('O6', 'Spiral In', 'KX033', 'O')
def O6(M):
    t = (0, 0, tz(M))
    r = SL.orbit_rig(M, az=10, dist=12.5, height=2.4, target=t, lens=35)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, 10), K(90, 130)], interp='LINEAR')
    p = SL.progress([K(1, 0.0), K(90, 1.0)], interp='LINEAR')
    SL.progress_driver(r.mover, 'location', 0, LOG(12.5, 5.5), p)
    SL.progress_driver(r.mover, 'location', 2, LERP(2.4, 1.7), p)
    return dict(what='Linear orbit while pushing in at an even rate: a calm spiral toward the machine.',
                recipe=['Orbit 10 -> 130 deg Linear', 'Distance 12.5 -> 5.5 m in ratio space, height 2.4 -> 1.7 m, one Linear progress channel',
                        'Everything linear, so it can be cut anywhere'])


@shot('O7', 'High Turntable 360', 'JLG450AJ', 'O')
def O7(M):
    t = (0, 0, 0.9)
    r = SL.orbit_rig(M, az=35, dist=11.5, target=t, lens=40, elev=30)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, 35), K(91, 395)], interp='LINEAR', cycles='REPEAT_OFFSET')
    return dict(what='Seamless 360 loop from 30 deg above: shows the top and layout of the machine.',
                recipe=['Camera on an arc rig: Elevation 30 deg, distance 11.5 m', 'Orbit 35 -> 395 deg, key at f91, Linear, Cycles modifier', '40 mm'])


@shot('O8', 'Helix Down', 'KX033', 'O')
def O8(M):
    t = (0, 0, 1.2)
    r = SL.orbit_rig(M, az=200, dist=9.0, target=t, lens=32, elev=55)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, 200), K(90, 20)], interp='LINEAR')
    SL.anim(r.elev, 'rotation_euler', 1, [K(1, 55, out=0.3), K(90, 7, vin=-0.12, inn=0.55)])
    return dict(what='Spirals 180 deg down from a high rear angle to eye level at the front.',
                recipe=['Orbit 200 -> 20 deg Linear', 'Elevation 55 -> 7 deg on the arc rig, out 0.3 / in 0.55, still settling at the end',
                        'An arc keeps the distance constant, so the tilt-down is even'])


@shot('O9', 'Dolly Zoom Orbit', 'JLG450AJ', 'O', props=pillars_behind(42, [(-25, 14), (-5, 21), (18, 15), (40, 24), (-40, 26)]) + (('block', (-7.0, -6.0), 30),))
def O9(M):
    t = (0, 0, 1.0)
    d20 = SL.fit_distance(M, 20, 45, 1.3, t, fill=0.7)
    r = SL.orbit_rig(M, az=60, dist=d20, height=1.3, target=t, lens=20)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, 60), K(90, 25)], interp='LINEAR')
    SL.anim(r.cam.data, 'lens', 0, [K(1, 20, out=0.5), K(90, 62, inn=0.5)])
    k = d20 / 20.0
    SL.lens_distance_driver(r.cam, k)
    return dict(what='The P4 dolly zoom while the camera drifts around the lift: the machine holds its size, the world swings and stretches behind it.',
                recipe=['Orbit 60 -> 25 deg Linear', 'Lens 20 -> 62 mm, flat handles 0.5', f'Distance = lens x {k:.4f} (driver)'])


# =============================================================================== P - push / pull / zoom
@shot('P3', 'Pull-Out Reveal', 'JLG450AJ', 'P', was='C3', status='revised')
def P3(M):
    pf = M.P('platform')
    r = SL.orbit_rig(M, az=30, dist=4.2, height=1.2, target=(pf.x, pf.y, pf.z + 0.1), lens=28)
    p = SL.progress([K(1, 0.0, vout=0.006, out=0.25), K(90, 1.0, vin=0.004, inn=0.5)])
    SL.progress_driver(r.mover, 'location', 0, LOG(4.2, 12.5), p)
    SL.progress_driver(r.mover, 'location', 2, LERP(1.2, 3.3), p)
    SL.progress_driver(r.target, 'location', 0, LERP(pf.x, 0.3), p)
    SL.progress_driver(r.target, 'location', 2, LERP(pf.z + 0.1, 1.0), p)
    return dict(what='Starts on the platform and backs straight out until the whole lift is in frame. Everything rides one progress curve, so nothing drifts.',
                recipe=['One Progress channel 0 -> 1 (out 0.25, in 0.5, still moving at the end) drives everything:',
                        'distance 4.2 -> 12.5 m in ratio space; height 1.2 -> 3.3 m; target platform -> machine centre',
                        'No orbit drift (round 1 had three moves fighting each other)', '28 mm'])


@shot('P6', 'Vertigo Push', 'KX033', 'P', props=pillars_behind(35, [(-22, 12), (0, 18), (20, 13), (38, 22), (-40, 20)]) + (('block', (-6.0, -4.5), 20),))
def P6(M):
    t = (0, 0, tz(M))
    d18 = SL.fit_distance(M, 18, 35, 1.2, t, fill=0.62)
    r = SL.orbit_rig(M, az=35, dist=d18 * 60 / 18, height=1.2, target=t, lens=60)
    SL.anim(r.cam.data, 'lens', 0, [K(1, 60, out=0.5), K(90, 18, inn=0.5)])
    k = d18 / 18.0
    SL.lens_distance_driver(r.cam, k)
    return dict(what='Reverse dolly zoom: the camera pushes in while zooming out, so the machine holds size and the background rushes away.',
                recipe=['Lens 60 -> 18 mm, flat handles 0.5', f'Distance = lens x {k:.4f} (driver): {d18 * 60 / 18:.1f} -> {d18:.1f} m'])


@shot('P7', 'Detail Creep', 'KX033', 'P')
def P7(M):
    dc = M.P('decal_boom')
    r = SL.orbit_rig(M, az=90, dist=4.2, height=dc.z + 0.1, target=tuple(dc), lens=85, pivot=(dc.x, dc.y))
    SL.use_dof(r, fstop=2.8, focus=r.target)
    p = SL.progress([K(1, 0.0), K(90, 1.0)], interp='LINEAR')
    SL.progress_driver(r.mover, 'location', 0, LOG(4.2, 2.9), p)
    SL.progress_driver(r.mover, 'location', 1, LERP(0.35, -0.35), p)
    return dict(what='Slow constant creep on the boom decal with a long lens and shallow focus.',
                recipe=['Orbit centre moved onto the decal (pivot), camera 90 deg to its side', 'Distance 4.2 -> 2.9 m in ratio space, Linear; slight slide 0.7 m',
                        '85 mm, f/2.8, focus locked to the target empty'])


# =============================================================================== T - tripod and track moves
@shot('T3', 'Tilt-Up Reveal', 'KX033', 'T', was='D3', status='revised')
def T3(M):
    r = SL.tripod_rig(M, (1.2, 3.6, 0.5), look_at=(-0.3, 0, 1.2), lens=35)
    SL.anim(r.head, 'rotation_euler', 0, [K(1, -5, out=0.35), K(90, 14, inn=0.45)])
    SL.anim(r.tripod, 'location', 2, [K(12, 0.5, out=0.4), K(90, 0.7, inn=0.6)], deg=False)
    return dict(what='Starts on the tracks and blade and tilts slowly up to the boom and cab roof.',
                recipe=['Tilt -5 -> +14 deg (was -10 -> +22): 40 % less travel, so the reveal takes its time',
                        'Handles 0.35 / 0.45', 'Pedestal 0.5 -> 0.7 m from f12 (offset)', '35 mm'])


@shot('T4', 'Crane Up', 'SCL1000', 'T', was='D4', status='revised')
def T4(M):
    t = (0.05, 0, 0.5)
    r = SL.orbit_rig(M, az=20, dist=4.2, target=t, lens=28, elev=3)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, 20), K(90, 40)], interp='LINEAR')
    SL.anim(r.elev, 'rotation_euler', 1, [K(1, 3, out=0.4), K(90, 62, inn=0.5)])
    return dict(what='Rises from ground level to a high angle on an arc around the machine, drifting round as it goes.',
                recipe=['Arc rig: Elevation 3 -> 62 deg (out 0.4 / in 0.5) at a constant 4.2 m from the target',
                        'Round 1 lifted the camera straight up past the target height, which spiked the tilt (58 deg/s at f23). On an arc the tilt is even',
                        'Orbit 20 -> 40 deg Linear', '28 mm'])


@shot('T5', 'Fly-By', 'JLG450AJ', 'T')
def T5(M):
    r = SL.free_camera(M, lens=30, target=(0, 0, 1.0))
    a, b = M.to_world((10.0, 5.5, 1.4)), M.to_world((-8.0, 5.5, 1.4))
    SL.anim(r.cam, 'location', 0, [K(1, a.x), K(90, b.x)], interp='LINEAR', deg=False)
    SL.anim(r.cam, 'location', 1, [K(1, a.y), K(90, b.y)], interp='LINEAR', deg=False)
    SL.anim(r.cam, 'location', 2, [K(1, 1.4)], deg=False)
    names = {('CAM', 'location', 0): ('Cam X (world)', 'm'), ('CAM', 'location', 1): ('Cam Y (world)', 'm'), ('CAM', 'location', 2): ('Cam Z (world)', 'm')}
    return dict(what='Straight-line pass down the side of the lift, camera locked on it: the machine turns in frame as you go by.',
                recipe=['Camera travels 18 m in a straight line, 5.5 m off the side, 1.4 m up, Linear', 'Track To keeps the machine centred; the turn rate peaks as you pass',
                        '30 mm. A straight path is the one case where keying camera X/Y is right'], _names=names)


@shot('T6', 'High Pass', 'KX033', 'T')
def T6(M):
    r = SL.free_camera(M, lens=42, target=(0, 0, 1.0))
    a, b = M.to_world((12.0, 6.5, 8.0)), M.to_world((-10.0, 6.5, 8.0))
    SL.anim(r.cam, 'location', 0, [K(1, a.x), K(90, b.x)], interp='LINEAR', deg=False)
    SL.anim(r.cam, 'location', 1, [K(1, a.y), K(90, b.y)], interp='LINEAR', deg=False)
    SL.anim(r.cam, 'location', 2, [K(1, 8.0)], deg=False)
    names = {('CAM', 'location', 0): ('Cam X (world)', 'm'), ('CAM', 'location', 1): ('Cam Y (world)', 'm'), ('CAM', 'location', 2): ('Cam Z (world)', 'm')}
    return dict(what='Drone pass: high and off to the side, flying the length of the machine while looking down at it.',
                recipe=['22 m straight line at 8 m up, 6.5 m off the side, Linear', 'Kept 43 deg off vertical so Track To never flips the frame over the top',
                        '42 mm'], _names=names)


@shot('T7', 'Wipe Reveal', 'SCL1000', 'T')
def T7(M):
    p0 = Vector((3.8, 4.6, 0.95))
    psi, tilt = SL.heading_to(p0, (0, 0, 0.55))
    a = math.radians(psi)
    fwd, right = Vector((-math.sin(a), math.cos(a), 0)), Vector((math.cos(a), math.sin(a), 0))
    wall = p0 + fwd * 1.7 - right * 0.45
    SL.add_prop(M, 'wall', (wall.x, wall.y), psi, dims=(3.0, 0.3, 3.0))
    lamp = p0 - fwd * 1.2 + Vector((0, 0, 0.9))
    SL.area_light('L_WallFill', M.to_world(lamp), M.to_world((wall.x, wall.y, 1.0)), 18.0, 1.2)
    p1 = p0 + right * 2.8
    r = SL.tripod_rig(M, tuple(p0), look_at=(0, 0, 0.55), lens=35)
    p = SL.progress([K(1, 0.0, out=0.15), K(90, 1.0, vin=0.003, inn=0.6)])
    SL.progress_driver(r.tripod, 'location', 0, LERP(p0.x, p1.x), p)
    SL.progress_driver(r.tripod, 'location', 1, LERP(p0.y, p1.y), p)
    SL.progress_driver(r.head, 'rotation_euler', 2, LERP(0, 16, rad=True), p)
    return dict(what='Starts behind a wall and slides out to reveal the loader, panning a little to settle on it.',
                recipe=['Slide 2.8 m sideways and pan 16 deg, both on one Progress channel', 'Landing ease (out 0.15, in 0.6) that is still moving at the end',
                        'The wall is 1.7 m from the lens, so it clears the frame fast while the machine barely moves',
                        'The loader clears the wall edge about a third of the way in'])


@shot('T8', 'Crane Down', 'JLG450AJ', 'T')
def T8(M):
    t = (0, 0, 1.0)
    r = SL.orbit_rig(M, az=150, dist=11.0, target=t, lens=30, elev=62)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, 150), K(90, 125)], interp='LINEAR')
    SL.anim(r.elev, 'rotation_euler', 1, [K(1, 62, out=0.25), K(90, 6, vin=-0.12, inn=0.55)])
    return dict(what='Comes down from high over the rear quarter to eye level while drifting round.',
                recipe=['Arc rig: Elevation 62 -> 6 deg, out 0.25 / in 0.55, still settling at the end', 'Orbit 150 -> 125 deg Linear', '30 mm'])


@shot('T9', 'Tilt-Down Reveal', 'KX033', 'T')
def T9(M):
    r = SL.tripod_rig(M, (5.2, 3.0, 1.6), look_at=(0, 0, 1.3), lens=30)
    SL.anim(r.head, 'rotation_euler', 0, [K(1, 28, out=0.3), K(90, -3, inn=0.55)])
    return dict(what='Starts in the dark above the machine with only the boom tip in frame, then tilts down onto it.',
                recipe=['Tilt +28 -> -3 deg, out 0.3 / in 0.55', 'Tripod 1.6 m up, 6 m from the machine', '30 mm'])


# =============================================================================== H - handheld
def _hh(M, level, seed=0.0):
    r = SL.orbit_rig(M, az=36, dist=6.0, height=1.25, target=(0.2, 0, 0.6), lens=40, shake=True)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, 36), K(90, 29)], interp='LINEAR')
    p = SL.progress([K(1, 0.0), K(90, 1.0)], interp='LINEAR')
    SL.progress_driver(r.mover, 'location', 0, LOG(6.0, 4.6), p)
    SL.add_shake(r, level=level, seed=seed)
    return r


@shot('H1', 'Handheld Float', 'SCL1000', 'H', was='E1', status='revised')
def H1(M):
    _hh(M, 2.0)
    return dict(what='Slow push with a handheld float that moves the frame, not just the camera.',
                recipe=['Clean move underneath: orbit 36 -> 29 deg and a ratio-space push 6.0 -> 4.6 m, all Linear',
                        'Shake now lives on the camera rotation (child of the aimed empty): tilt, pan and roll',
                        'Three noise layers per axis: slow sway (scale 72-95 frames), mid (23-31), fine jitter (6-8)',
                        'Round 1 put noise on the target and camera position, which partly cancelled out on screen'])


for _sid, _lv, _lab in (('HXa', 1.0, 'Subtle (level 1)'), ('HXb', 2.0, 'Medium (level 2, as H1)'), ('HXc', 3.5, 'Strong (level 3.5)')):
    def _mkh(sid, lv, lab):
        @shot(sid, f'Handheld: {lab}', 'SCL1000', 'H', HALF, 'HX', lab)
        def fn(M):
            _hh(M, lv, seed=0.0)
            return dict(recipe=[f'add_shake level {lv}: same noise, scaled'], what=lab)
        return fn
    _mkh(_sid, _lv, _lab)


ORDER = ['O2', 'O3', 'O5', 'O6', 'O7', 'O8', 'O9', 'P3', 'P6', 'P7', 'T3', 'T4', 'T5', 'T6', 'T7', 'T8', 'T9', 'H1',
         'SXa', 'SXb', 'SXc', 'SXd', 'SXe', 'SXf', 'HXa', 'HXb', 'HXc']
