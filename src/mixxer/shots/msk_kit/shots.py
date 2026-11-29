"""
shots.py - the example shot library for Machine Shot Lab (round 1).

Every shot is 90 frames at 24 fps. IDs:
  A*  curve lessons (same move, different curves; rendered as small panels and tiled side by side)
  B*  orbits      C*  push / pull / zoom      D*  pan / tilt / slide / crane      E*  feel (noise, cuts)
Angles in degrees. Machine frame: x forward, y left, z up, origin under the bbox centre.
Orbit azimuth: 0 = in front of the machine, +90 = machine's left side, 180 = behind.
"""
import math
from mathutils import Vector
from . import shotlab as SL
from .shotlab import K

SHOTS = {}
HALF = (640, 360)


def shot(sid, title, machine, family, res=(1280, 720), group=None, panel=None, props=(), mb_pos='CENTER'):
    def deco(fn):
        SHOTS[sid] = dict(id=sid, fn=fn, title=title, machine=machine, family=family, res=res, group=group,
                          panel=panel, props=props, mb_pos=mb_pos)
        return fn
    return deco


def tz(M, f=0.42):
    return M.height * f


def hf(a, frames):
    return f'{a:.2f} of the gap = {a * frames:.0f} frames'


# =============================================================================== A - curve lessons
# A1 / A2 / A8: the same 120 deg orbit on the KX033-4
def _orbit120(M, height=1.7, lens=35):
    t = (0, 0, tz(M))
    d = SL.fit_orbit(M, lens, range(-20, 101, 10), height, t, fill=0.8)
    return SL.orbit_rig(M, az=-20, dist=d, height=height, target=t, lens=lens), d


@shot('A1a', 'Interpolation: Constant', 'KX033', 'A', HALF, 'A1', 'Constant', mb_pos='START')
def A1a(M):
    r, d = _orbit120(M)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, -20), K(30, 20), K(60, 60), K(90, 100)], interp='CONSTANT')
    return dict(recipe=['Orbit: 4 keys f1/30/60/90 = -20/20/60/100 deg, Interpolation: Constant (T)'],
                what='Holds each value until the next key, then jumps. A cut, not a move.')


@shot('A1b', 'Interpolation: Linear', 'KX033', 'A', HALF, 'A1', 'Linear')
def A1b(M):
    r, d = _orbit120(M)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, -20), K(30, 20), K(60, 60), K(90, 100)], interp='LINEAR')
    return dict(recipe=['Orbit: same 4 keys, Interpolation: Linear'],
                what='Constant speed. Starts and stops instantly: the first and last frames pop.')


@shot('A1c', 'Interpolation: Bezier (Blender default)', 'KX033', 'A', HALF, 'A1', 'Bezier default')
def A1c(M):
    r, d = _orbit120(M)
    SL.blender_default_keys(r.orbit, 'rotation_euler', 2, [(1, -20), (30, 20), (60, 60), (90, 100)])
    return dict(recipe=['Orbit: same 4 keys, Bezier + Auto Clamped handles + Continuous Acceleration (what the I key gives you in 5.2)'],
                what='Eases in and out, but the middle keys keep the speed wobbling a little.')


@shot('A1d', 'Interpolation: Bezier, shaped', 'KX033', 'A', HALF, 'A1', 'Bezier shaped')
def A1d(M):
    r, d = _orbit120(M)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, -20, out=0.6), K(90, 100, inn=0.6)])
    return dict(recipe=['Orbit: 2 keys only, flat handles ' + hf(0.6, 89) + ' (peak speed 2.5x average)'],
                what='Two keys and long flat handles: one clean acceleration, one clean landing.')


for _a, _sid in ((1 / 3, 'A2a'), (0.5, 'A2b'), (0.7, 'A2c'), (0.9, 'A2d')):
    def _mk(a, sid):
        @shot(sid, f'Ease strength: handles {a:.2f}', 'KX033', 'A', HALF, 'A2', f'handles {a:.2f}  peak {1 / (1 - a):.1f}x')
        def fn(M):
            r, d = _orbit120(M)
            SL.anim(r.orbit, 'rotation_euler', 2, [K(1, -20, out=a), K(90, 100, inn=a)])
            return dict(recipe=[f'Orbit: 2 keys, flat handles {hf(a, 89)}', f'Peak speed = average / (1 - {a:.2f}) = {1 / (1 - a):.2f}x average'],
                        what='Longer handles: slower start and end, faster middle.')
        return fn
    _mk(_a, _sid)


# A3: ease placement on a side slide (SCL1000)
def _scl_slide(M):
    return SL.tripod_rig(M, (-1.25, 5.2, 0.85), look_at=(-1.25, 0, 0.55), lens=50)


@shot('A3a', 'Ease placement: symmetric', 'SCL1000', 'A', HALF, 'A3', 'Symmetric 0.55 / 0.55')
def A3a(M):
    r = _scl_slide(M)
    SL.anim(r.tripod, 'location', 0, [K(1, -1.25, out=0.55), K(90, 1.25, inn=0.55)])
    return dict(recipe=['Track X: 2 keys, flat handles 0.55 / 0.55'], what='Equal ease at both ends: a neutral, symmetric S.')


@shot('A3b', 'Ease placement: landing', 'SCL1000', 'A', HALF, 'A3', 'Landing 0.15 / 0.85')
def A3b(M):
    r = _scl_slide(M)
    SL.anim(r.tripod, 'location', 0, [K(1, -1.25, out=0.15), K(90, 1.25, inn=0.85)])
    return dict(recipe=['Track X: out-handle 0.15 at the first key, in-handle 0.85 at the last key'],
                what='Gets going quickly, then a long soft settle. Reads like an operator landing on the frame.')


@shot('A3c', 'Ease placement: launch', 'SCL1000', 'A', HALF, 'A3', 'Launch 0.85 / 0.15')
def A3c(M):
    r = _scl_slide(M)
    SL.anim(r.tripod, 'location', 0, [K(1, -1.25, out=0.85), K(90, 1.25, inn=0.15)])
    return dict(recipe=['Track X: out-handle 0.85, in-handle 0.15'],
                what='Long slow start, then it hits the end at speed. Feels like it was interrupted.')


@shot('A3d', 'Ease placement: moving in, ease out', 'SCL1000', 'A', HALF, 'A3', 'Moving in -> ease out')
def A3d(M):
    r = _scl_slide(M)
    avg = 2.5 / 89
    SL.anim(r.tripod, 'location', 0, [K(1, -1.25, vout=1.6 * avg, out=0.33), K(90, 1.25, inn=0.6)])
    return dict(recipe=[f'Track X: first key slope = 1.6x average ({1.6 * avg * 24:.2f} m/s) so the shot opens mid-move', 'last key flat, in-handle 0.6'],
                what='Already moving at frame 1 (the move started before the cut), then lands. Cuts in cleanly.')


# A4: the hitch - 3 keys on a 180 deg orbit (KX033)
def _orbit180(M, height=1.7, lens=35):
    t = (0, 0, tz(M))
    d = SL.fit_orbit(M, lens, range(-90, 91, 10), height, t, fill=0.8)
    return SL.orbit_rig(M, az=-90, dist=d, height=height, target=t, lens=lens)


@shot('A4a', 'Middle key: flattened', 'KX033', 'A', HALF, 'A4', 'Middle key flattened')
def A4a(M):
    r = _orbit180(M)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, -90, out=0.5), K(45, 0, vel=0, inn=0.5, out=0.5), K(90, 90, inn=0.5)])
    return dict(recipe=['Orbit: keys f1/45/90 = -90/0/90 deg, ALL handles flat (Ease In and Out on every key, or Snap > Flatten Handles)'],
                what='The camera stops dead at the middle key. Classic hitch.')


@shot('A4b', 'Middle key: Auto Clamped, smoothing None', 'KX033', 'A', HALF, 'A4', 'Auto Clamped, smoothing None')
def A4b(M):
    r = _orbit180(M)
    SL.blender_default_keys(r.orbit, 'rotation_euler', 2, [(1, -90), (45, 0), (90, 90)], smoothing='NONE')
    return dict(recipe=['Orbit: same 3 keys, Auto Clamped, F-Curve > Auto Handle Smoothing: None (older default)'],
                what='Two speed humps with a dip at the middle key: the move hesitates.')


@shot('A4c', 'Middle key: Auto Clamped + Continuous Acceleration', 'KX033', 'A', HALF, 'A4', 'Auto Clamped + Cont. Accel.')
def A4c(M):
    r = _orbit180(M)
    SL.blender_default_keys(r.orbit, 'rotation_euler', 2, [(1, -90), (45, 0), (90, 90)], smoothing='CONT_ACCEL')
    return dict(recipe=['Orbit: same 3 keys, Auto Clamped, Auto Handle Smoothing: Continuous Acceleration (5.2 default)'],
                what='One smooth speed hump: the middle key no longer shows.')


@shot('A4d', 'Middle key deleted', 'KX033', 'A', HALF, 'A4', '2 keys, handles 0.5')
def A4d(M):
    r = _orbit180(M)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, -90, out=0.5), K(90, 90, inn=0.5)])
    return dict(recipe=['Orbit: 2 keys, flat handles 0.5'], what='Fewest keys, cleanest curve.')


# A5: keyed XY path vs pivot rotation (JLG450AJ)
_A5_KEYS = [(1, -60), (30, 0), (60, 60), (90, 120)]


def _a5_setup(M):
    t = (0, 0, tz(M))
    d = SL.fit_orbit(M, 30, range(-60, 121, 10), 2.2, t, fill=0.85)
    return t, d


@shot('A5a', 'Orbit by keying camera X/Y', 'JLG450AJ', 'A', HALF, 'A5', 'Keyed X/Y location')
def A5a(M):
    t, d = _a5_setup(M)
    r = SL.free_camera(M, lens=30, target=t)
    xs, ys = [], []
    for f, az in _A5_KEYS:
        a = math.radians(az)
        w = M.to_world((d * math.cos(a), d * math.sin(a), 2.2))
        xs.append((f, w.x)); ys.append((f, w.y))
    SL.blender_default_keys(r.cam, 'location', 0, xs, deg=False)
    SL.blender_default_keys(r.cam, 'location', 1, ys, deg=False)
    SL.anim(r.cam, 'location', 2, [K(1, 2.2)], deg=False)
    names = {('CAM', 'location', 0): ('Cam X (world)', 'm'), ('CAM', 'location', 1): ('Cam Y (world)', 'm'),
             ('CAM', 'location', 2): ('Cam Z (world)', 'm')}
    return dict(recipe=['Camera location X and Y keyed at 4 points on a circle (az -60/0/60/120), default Bezier', 'Track To target'],
                what='The path between keys is not a circle: distance and speed wobble.', _names=names)


@shot('A5b', 'Orbit by rotating a pivot', 'JLG450AJ', 'A', HALF, 'A5', 'Pivot rotation')
def A5b(M):
    t, d = _a5_setup(M)
    r = SL.orbit_rig(M, az=-60, dist=d, height=2.2, target=t, lens=30)
    SL.blender_default_keys(r.orbit, 'rotation_euler', 2, _A5_KEYS)
    return dict(recipe=['Camera parented to an empty at the machine; the empty\'s Z rotation keyed at the same 4 angles, default Bezier'],
                what='A perfect arc at constant distance. One channel to shape.')


# A6: push-in, linear distance vs log distance (SCL1000)
def _a6_rig(M):
    return SL.orbit_rig(M, az=30, dist=9.0, height=0.9, target=(0, 0, 0.6), lens=35)


@shot('A6a', 'Push-in: linear distance', 'SCL1000', 'A', HALF, 'A6', 'Linear distance')
def A6a(M):
    r = _a6_rig(M)
    SL.anim(r.cam, 'location', 0, [K(1, 9.0), K(90, 2.8)], interp='LINEAR', deg=False)
    return dict(recipe=['Distance: 9.0 -> 2.8 m, Linear'],
                what='Same metres per frame, but the machine grows faster and faster: it feels like it accelerates into a crash.')


@shot('A6b', 'Push-in: log distance', 'SCL1000', 'A', HALF, 'A6', 'Log distance (even zoom)')
def A6b(M):
    r = _a6_rig(M)
    p = SL.empty('CTRL_Progress', size=0.2)
    p['p'] = 0.0
    SL.anim(p, '["p"]', 0, [K(1, 0.0), K(90, 1.0)], interp='LINEAR', deg=False)
    SL.progress_driver(r.cam, 'location', 0, '9.0 * pow(2.8 / 9.0, p)', p)
    return dict(recipe=['Progress p: 0 -> 1, Linear', 'Distance driver: 9.0 * pow(2.8 / 9.0, p)  (equal ratio per frame)'],
                what='The machine grows by the same ratio every frame: an even push.')


# A7: dolly vs zoom (KX033)
def _a7(M):
    t = (0, 0, tz(M))
    d0 = SL.fit_distance(M, 35, 25, 1.5, t, fill=0.72)
    return SL.orbit_rig(M, az=25, dist=d0, height=1.5, target=t, lens=35), d0


@shot('A7a', 'Dolly in (camera moves)', 'KX033', 'A', HALF, 'A7', 'Dolly: camera moves, 35 mm')
def A7a(M):
    r, d0 = _a7(M)
    SL.anim(r.cam, 'location', 0, [K(1, d0, out=0.5), K(90, 0.4 * d0, inn=0.5)], deg=False)
    return dict(recipe=[f'Distance: {d0:.1f} -> {0.4 * d0:.1f} m, flat handles 0.5, lens 35 mm'],
                what='Perspective changes: near parts grow faster, the background slides past.')


@shot('A7b', 'Zoom in (lens changes)', 'KX033', 'A', HALF, 'A7', 'Zoom: lens 35 -> 87.5 mm')
def A7b(M):
    r, d0 = _a7(M)
    SL.anim(r.cam.data, 'lens', 0, [K(1, 35, out=0.5), K(90, 87.5, inn=0.5)])
    return dict(recipe=[f'Lens: 35 -> 87.5 mm, flat handles 0.5, distance fixed at {d0:.1f} m'],
                what='Flat magnification: no parallax, background compresses. Reads as optical, less physical.')


# A8: Blender's easing equations on the same 120 deg orbit (KX033)
for _sid, _interp, _ease, _back, _label in (
        ('A8a', 'SINE', 'EASE_IN_OUT', None, 'Sine In-Out  1.6x'),
        ('A8b', 'CUBIC', 'EASE_IN_OUT', None, 'Cubic In-Out  3x'),
        ('A8c', 'EXPO', 'EASE_IN_OUT', None, 'Expo In-Out  6.9x'),
        ('A8d', 'CUBIC', 'AUTO', None, 'Cubic, Easing: Automatic'),
        ('A8e', 'CUBIC', 'EASE_OUT', None, 'Cubic Ease Out'),
        ('A8f', 'BACK', 'EASE_OUT', 1.0, 'Back Ease Out (back 1.0)')):
    def _mk8(sid, interp, ease, back, label):
        @shot(sid, f'Easing: {label}', 'KX033', 'A', HALF, 'A8', label)
        def fn(M):
            r, d = _orbit120(M)
            SL.anim(r.orbit, 'rotation_euler', 2, [K(1, -20, interp=interp, easing=ease, back=back), K(90, 100)])
            extra = {'AUTO': 'Automatic picks Ease IN for Sine..Circ: slow start, hits the end at full speed',
                     'EASE_OUT': 'Fast start, long settle', 'EASE_IN_OUT': 'Slow, fast, slow'}[ease]
            return dict(recipe=[f'Orbit: 2 keys, Interpolation {interp.title()} (T), Easing {ease.replace("_", " ").title()} (Ctrl E)' + (f', Back {back}' if back else ''), extra],
                        what=label)
        return fn
    _mk8(_sid, _interp, _ease, _back, _label)


# =============================================================================== B - orbits
@shot('B1', '360 turntable, linear, seamless loop', 'KX033', 'B')
def B1(M):
    t = (0, 0, tz(M))
    d = SL.fit_orbit(M, 35, range(0, 360, 15), 1.7, t, fill=0.78)
    r = SL.orbit_rig(M, az=35, dist=d, height=1.7, target=t, lens=35)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, 35), K(91, 395)], interp='LINEAR', cycles='REPEAT_OFFSET')
    return dict(what='Clean constant-speed spin around the machine; loops forever without a bump.',
                recipe=['Pivot empty at the machine, camera parented, Track To a target empty',
                        'Orbit: key 35 deg at f1 and 395 deg at f91 (one frame PAST the end), Linear',
                        'Cycles modifier, Repeat with Offset: frame 91 = frame 1 of the next lap, so 1-90 loops seamlessly',
                        f'Distance {d:.1f} m, height 1.7 m, 35 mm. 96 deg/s here; a calm showroom spin is 8-12 s per lap'])


@shot('B2', '180 orbit, S-curve', 'JLG450AJ', 'B')
def B2(M):
    t = (0, 0, 1.0)
    d = SL.fit_orbit(M, 35, range(-90, 91, 10), 2.0, t, fill=0.8)
    r = SL.orbit_rig(M, az=-90, dist=d, height=2.0, target=t, lens=35)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, -90, out=0.6), K(90, 90, inn=0.6)])
    return dict(what='Side to side through the front: slow start, fast middle, slow landing.',
                recipe=['Orbit: -90 -> +90 deg, 2 keys', 'Both handles flat, ' + hf(0.6, 89) + ' -> peak 2.5x average speed',
                        f'Distance {d:.1f} m, height 2.0 m, 35 mm'])


@shot('B3', 'Reveal orbit: moving in, long landing', 'SCL1000', 'B')
def B3(M):
    t = (0.1, 0, 0.55)
    d = SL.fit_orbit(M, 40, range(35, 141, 15), 1.15, t, fill=0.72)
    r = SL.orbit_rig(M, az=140, dist=d * 1.12, height=1.15, target=t, lens=40)
    avg = -105 / 89
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, 140, vout=1.7 * avg, out=0.3), K(90, 35, inn=0.8)])
    SL.anim(r.cam, 'location', 0, [K(1, d * 1.12, vout=-0.004, out=0.3), K(90, d, inn=0.8)], deg=False)
    return dict(what='Opens already moving from the rear quarter and settles on the front three-quarter.',
                recipe=[f'Orbit: 140 -> 35 deg; first key slope {1.7 * avg:.2f} deg/frame (1.7x average) so frame 1 is mid-move',
                        'Last key flat with a long in-handle ' + hf(0.8, 89),
                        'Distance eases in 12 % on the same timing (adds depth)', '40 mm, height 1.15 m'])


@shot('B4', 'Low-angle hero orbit', 'KX033', 'B')
def B4(M):
    t = (-0.3, 0, 1.55)
    r = SL.orbit_rig(M, az=25, dist=4.0, height=0.3, target=t, lens=24)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, 25, out=0.45), K(90, 80, inn=0.45)])
    return dict(what='Camera near the floor, close, wide lens looking up: the boom and cab tower over you. Slow 55 deg drift.',
                recipe=['Orbit: 25 -> 80 deg (front quarter to side), flat handles 0.45', '24 mm, height 0.3 m, distance 4.0 m, target 1.55 m up',
                        'Slow moves suit wide lenses close in: perspective already adds energy'])


@shot('B5', 'Rising helix, offset channels', 'JLG450AJ', 'B')
def B5(M):
    d = SL.fit_orbit(M, 30, range(-150, 31, 15), 2.5, (0, 0, 1.0), fill=0.78)
    r = SL.orbit_rig(M, az=-150, dist=d, height=0.6, target=(0, 0, 0.8), lens=30)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, -150, out=0.45), K(80, 30, inn=0.6)])
    SL.anim(r.cam, 'location', 2, [K(10, 0.6, out=0.35), K(90, 6.5, inn=0.7)], deg=False)
    SL.anim(r.target, 'location', 2, [K(1, 0.8, out=0.5), K(90, 1.25, inn=0.5)], deg=False)
    return dict(what='Orbits 180 deg from the rear while craning up; the rise starts late and lands late.',
                recipe=['Orbit: -150 -> 30 deg over f1-80 (0.45 / 0.6)', 'Height: 0.6 -> 6.5 m over f10-90 (0.35 / 0.7): starts 9 frames after the orbit, finishes 10 frames after it',
                        'Offsetting channels by a few frames reads as two operators (dolly + crane) instead of one robot', '30 mm'])


@shot('B6', 'Speed ramp: fast, slow on the hero angle, fast', 'KX033', 'B')
def B6(M):
    t = (0, 0, tz(M))
    d = SL.fit_orbit(M, 35, range(0, 360, 15), 1.6, t, fill=0.8)
    r = SL.orbit_rig(M, az=-110, dist=d, height=1.6, target=t, lens=35)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, -110, vout=4.2, out=0.3), K(46, 30, vel=0.6, inn=0.45, out=0.45),
                                            K(90, 170, vin=4.2, inn=0.3)], extrap='LINEAR')
    return dict(what='Whips in, almost hovers on the front three-quarter, whips out.',
                recipe=['Orbit: 3 keys, -110 / 30 / 170 deg', 'Ends: slope 4.2 deg/frame (moving through the cut)',
                        'Middle key: aligned handles with a SMALL slope (0.6 deg/frame), not flat: it slows but never stops',
                        'Put the slowest part of the curve on the best angle'])


@shot('B7', 'Top-down spin + descend', 'SCL1000', 'B')
def B7(M):
    r = SL.tripod_rig(M, (0, 0, 10.5), heading=0, tilt=-90, lens=35)
    SL.anim(r.head, 'rotation_euler', 2, [K(1, 0, out=0.25), K(90, 60, inn=0.25)])
    SL.anim(r.tripod, 'location', 2, [K(1, 10.5, out=0.45), K(90, 6.8, inn=0.7)], deg=False)
    return dict(what='Straight down from above, slowly rotating while it drops in.',
                recipe=['Camera on a head pointed straight down (tilt -90), no Track To (it flips when looking straight down)',
                        'Pan: 0 -> 60 deg, nearly linear (handles 0.25)', 'Pedestal: 10.5 -> 6.8 m, 0.45 / 0.7 (lands softly)', '35 mm'])


# =============================================================================== C - push / pull / zoom
@shot('C1', 'Push-in to the cab, long landing', 'KX033', 'C')
def C1(M):
    t0 = Vector((0, 0, tz(M)))
    d0 = SL.fit_distance(M, 35, 50, 1.75, t0, fill=0.8)
    r = SL.orbit_rig(M, az=50, dist=d0, height=1.75, target=t0, lens=35)
    cab = M.P('cab')
    t1 = Vector((cab.x + 0.45, cab.y + 0.1, cab.z - 0.1))
    SL.anim(r.cam, 'location', 0, [K(1, d0, out=0.3), K(90, 3.3, inn=0.85)], deg=False)
    SL.anim(r.cam, 'location', 2, [K(1, 1.75, out=0.3), K(90, 1.95, inn=0.85)], deg=False)
    for i in range(3):
        SL.anim(r.target, 'location', i, [K(1, t0[i], out=0.3), K(90, t1[i], inn=0.85)], deg=False)
    return dict(what='From the whole machine into the cab: quick start, long careful landing.',
                recipe=[f'Distance: {d0:.1f} -> 3.3 m; out-handle 0.3, in-handle 0.85',
                        'Target slides from machine centre to the cab on the SAME timing (or the frame drifts)',
                        'A push-in needs a longer landing than an orbit: the subject grows faster as you get close'])


@shot('C2', 'Detail slide + rack focus', 'KX033', 'C')
def C2(M):
    bk = M.poi.get('bucket', {})
    bx = bk.get('max', (M.mx.x, 0, 0))[0]
    by = bk.get('center', (0, -0.2, 0))[1]
    bz = bk.get('min', (0, 0, 0.0))[2]
    teeth = Vector((bx - 0.05, by, bz + 0.12))
    cab = M.P('cab')
    cam0 = Vector((bx + 1.55, by - 0.95, 0.3))
    aim = Vector((cab.x * 0.6, cab.y * 0.5, 1.25))
    r = SL.tripod_rig(M, tuple(cam0), look_at=tuple(aim), lens=32)
    d_teeth = (teeth - cam0).length
    d_cab = (Vector((cab.x + 0.3, cab.y, cab.z)) - cam0).length
    SL.use_dof(r, fstop=1.8, distance=d_teeth)
    SL.anim(r.tripod, 'location', 1, [K(1, cam0.y, out=0.2), K(90, cam0.y - 0.6, inn=0.2)], deg=False)
    SL.anim(r.cam.data, 'dof.focus_distance', 0, [K(30, d_teeth, out=0.5), K(62, d_cab, inn=0.5)])
    return dict(what='Low past the bucket teeth toward the cab; focus pulls from the teeth to the cab.',
                recipe=['Tripod head, slider move 0.6 m sideways (handles 0.2, almost linear)',
                        f'Focus distance: {d_teeth:.2f} m -> {d_cab:.2f} m over f30-62, flat handles 0.5', '32 mm at f/1.8', 'The slide moves the bucket out of the way just as focus lands on the cab',
                        'Rack focus wants a gentle S: a linear pull snaps at both ends'])


@shot('C3', 'Pull-out reveal from the platform', 'JLG450AJ', 'C')
def C3(M):
    pf = M.P('platform')
    r = SL.orbit_rig(M, az=25, dist=4.3, height=1.3, target=(pf.x, pf.y, pf.z + 0.1), lens=28)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, 25, out=0.25), K(90, 40, inn=0.8)])
    SL.anim(r.cam, 'location', 0, [K(1, 4.3, out=0.25), K(90, 10.5, inn=0.8)], deg=False)
    SL.anim(r.cam, 'location', 2, [K(8, 1.3, out=0.4), K(90, 3.6, inn=0.75)], deg=False)
    SL.anim(r.target, 'location', 0, [K(1, pf.x, out=0.25), K(90, 0.2, inn=0.8)], deg=False)
    SL.anim(r.target, 'location', 2, [K(1, pf.z + 0.1, out=0.25), K(90, 1.0, inn=0.8)], deg=False)
    return dict(what='Starts on the platform, pulls back and up until the whole lift is in frame.',
                recipe=['Distance 4.3 -> 10.5 m and orbit 25 -> 40 deg (0.25 / 0.8); target platform -> machine centre on the same timing',
                        'Height 1.3 -> 3.6 m starts 7 frames late (offset channel)', '28 mm'])


@shot('C4', 'Dolly zoom (vertigo)', 'SCL1000', 'C', props=(('pillar', (-9.0, -5.5)), ('pillar', (-13.0, -10.5)), ('pillar', (-17.0, -4.0)),
                                                            ('pillar', (-10.5, -15.0)), ('block', (-5.5, -3.0), 20), ('block', (-7.5, -7.5), -35)))
def C4(M):
    t = (0, 0, 0.55)
    d18 = SL.fit_distance(M, 18, 35, 0.75, t, fill=0.62)
    r = SL.orbit_rig(M, az=35, dist=d18, height=0.75, target=t, lens=18)
    SL.anim(r.cam.data, 'lens', 0, [K(1, 18, out=0.5), K(90, 70, inn=0.5)])
    k = d18 / 18.0
    SL.lens_distance_driver(r.cam, k)
    return dict(what='The machine holds its size while the background stretches away behind it.',
                recipe=['Lens: 18 -> 70 mm, flat handles 0.5', f'Distance driven by the lens: distance = lens x {k:.4f} (driver), so size stays fixed',
                        'Only key the lens; the driver keeps the two locked'])


@shot('C5', 'Punch-in with overshoot and settle', 'KX033', 'C')
def C5(M):
    t = (0, 0, tz(M))
    d = SL.fit_distance(M, 32, 30, 1.6, t, fill=0.8)
    r = SL.orbit_rig(M, az=30, dist=d, height=1.6, target=t, lens=32)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, 30), K(90, 37)], interp='LINEAR')
    SL.anim(r.cam.data, 'lens', 0, [K(1, 32, interp='LINEAR'), K(20, 33, vout=1 / 19, out=0.35),
                                    K(30, 70.5, vel=0, inn=0.25, out=0.4), K(44, 68, vel=0, inn=0.5, out=0.4), K(90, 71, inn=0.5)])
    return dict(what='Slow creep, a fast punch-in that overshoots a little, settles, then keeps creeping.',
                recipe=['Lens: 32 -> 33 mm linear creep (f1-20)', 'Punch 33 -> 70.5 mm in 10 frames, overshoot key flat at the peak',
                        'Settle back to 68 mm by f44 (flat), then creep to 71 mm', 'Overshoot about 7 % of the move; more looks like a cartoon',
                        'Orbit drifts 30 -> 37 deg linear underneath'])


# =============================================================================== D - pan / tilt / slide / crane
@shot('D1', 'Slow pan along the machine', 'JLG450AJ', 'D')
def D1(M):
    r = SL.tripod_rig(M, (0.0, 7.0, 1.55), look_at=(0, 0, 1.05), lens=50)
    SL.anim(r.head, 'rotation_euler', 2, [K(1, 14, out=0.2), K(90, -14, inn=0.2)])
    return dict(what='Tripod pan from the platform to the counterweight.',
                recipe=['Pan: +14 -> -14 deg, handles 0.2 (almost linear; peak 1.25x)',
                        '28 deg in 90 frames at 50 mm is 7.5 deg/s on average: a frame width every 5.3 s',
                        "That is a little faster than RED's 7-second guide (5.7 deg/s at 50 mm)",
                        'Slow pans want near-linear curves; strong eases on a slow pan read as hesitation'])


@shot('D2', 'Slider with foreground parallax', 'KX033', 'D', props=(('block', (-2.6, 7.6)), ('block', (0.3, 8.6), 8), ('block', (2.8, 7.1), -6),
                                                                     ('pillar', (-5.0, -8.0)), ('pillar', (1.5, -11.0)), ('pillar', (6.5, -9.0)), ('pillar', (-9.0, -13.0))))
def D2(M):
    r = SL.tripod_rig(M, (-1.0, 13.5, 1.1), look_at=(-1.0, 0, 1.35), lens=85)
    SL.use_dof(r, fstop=2.8, distance=12.9)
    SL.anim(r.tripod, 'location', 0, [K(1, -1.0, out=0.3), K(90, 1.0, inn=0.3)], deg=False)
    return dict(what='Long-lens sideways slide; the blocks in front race past, the pillars behind crawl.',
                recipe=['Track X: -1.0 -> 1.0 m, handles 0.3', '85 mm from 13.5 m, f/2.8 focused on the machine (12.9 m)',
                        'Parallax needs layers: something near, the subject, something far'])


@shot('D3', 'Tilt-up reveal', 'KX033', 'D')
def D3(M):
    pos = (1.2, 3.6, 0.5)
    r = SL.tripod_rig(M, pos, look_at=(-0.3, 0, 1.2), lens=35)
    SL.anim(r.head, 'rotation_euler', 0, [K(1, -10, out=0.45), K(90, 22, inn=0.7)])
    SL.anim(r.tripod, 'location', 2, [K(12, 0.5, out=0.4), K(90, 0.8, inn=0.7)], deg=False)
    return dict(what='Starts on the tracks and blade, tilts up to the boom and cab roof.',
                recipe=['Tilt: -10 -> +22 deg (0.45 / 0.7)', 'Pedestal 0.5 -> 0.8 m starting at f12 (offset)',
                        '35 mm, close enough that the machine is taller than the frame: a tilt only reveals if the subject does not fit'])


@shot('D4', 'Crane up over the top', 'SCL1000', 'D')
def D4(M):
    r = SL.orbit_rig(M, az=20, dist=3.6, height=0.35, target=(0.05, 0, 0.62), lens=28)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, 20), K(90, 42)], interp='LINEAR')
    SL.anim(r.cam, 'location', 2, [K(1, 0.35, out=0.35), K(90, 6.2, inn=0.8)], deg=False)
    SL.anim(r.target, 'location', 2, [K(1, 0.62, out=0.35), K(90, 0.35, inn=0.8)], deg=False)
    return dict(what='Rises from ground level to a high angle while drifting around.',
                recipe=['Height: 0.35 -> 6.2 m (0.35 / 0.8)', 'Target drops 0.62 -> 0.35 m on the same timing',
                        'Orbit drifts 20 -> 42 deg LINEAR: one linear channel under an eased one keeps it alive', '28 mm'])


# =============================================================================== E - feel
@shot('E1', 'Handheld float (noise modifiers)', 'SCL1000', 'E')
def E1(M):
    r = SL.orbit_rig(M, az=36, dist=6.0, height=1.25, target=(0.2, 0, 0.6), lens=40)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, 36, out=0.4), K(90, 28, inn=0.6)])
    SL.anim(r.cam, 'location', 0, [K(1, 6.0, out=0.4), K(90, 4.6, inn=0.6)], deg=False)
    for i, (sc, st, ph) in enumerate(((24, 0.05, 1.0), (28, 0.05, 2.0), (32, 0.035, 3.0))):
        SL.anim(r.target, 'location', i, [K(1, (0.2, 0, 0.6)[i])], deg=False,
                noise=[dict(scale=sc, strength=st, phase=ph, depth=1, roughness=0.5), dict(scale=4.5, strength=0.006, phase=ph + 7)])
    for i, (sc, st, ph) in enumerate(((45, 0.03, 4.0), (50, 0.03, 5.0), (40, 0.02, 6.0))):
        SL.anim(r.cam, 'location', i, [K(1, (6.0, 0, 1.25)[i])] if i > 0 else [K(1, 6.0, out=0.4), K(90, 4.6, inn=0.6)], deg=False,
                noise=dict(scale=sc, strength=st, phase=ph, depth=0))
    return dict(what='A slow push with a breathing, handheld float.',
                recipe=['Clean eased move underneath (orbit + distance 0.4 / 0.6)',
                        'Noise modifiers on the target: strength 0.05 m (= +/-0.25 deg at 6 m), scale 24-32 frames, depth 1',
                        'Plus a tiny fast layer: strength 0.006 m, scale 4.5', 'Noise on camera position: 0.03 m, scale 40-50',
                        'Different Phase per axis so the axes do not move together'])


@shot('E2', 'Constant: four angles, one camera', 'JLG450AJ', 'E', mb_pos='START')
def E2(M):
    d0 = SL.fit_distance(M, 35, 35, 1.8, (0.3, 0, 1.0), fill=0.82)
    pf = M.P('platform')
    r = SL.orbit_rig(M, az=35, dist=d0, height=1.8, target=(0.3, 0, 1.0), lens=35)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, 35, interp='LINEAR'), K(22, 38, interp='CONSTANT'), K(23, 92, interp='LINEAR'),
                                            K(45, 95, interp='CONSTANT'), K(46, 160, interp='LINEAR'), K(67, 163, interp='CONSTANT'),
                                            K(68, 12, interp='LINEAR'), K(90, 15)])
    c = 'CONSTANT'
    SL.anim(r.cam, 'location', 0, [K(1, d0), K(23, d0), K(46, d0), K(68, 5.4)], interp=c, deg=False)
    SL.anim(r.cam, 'location', 2, [K(1, 1.8), K(23, 1.2), K(46, 4.2), K(68, 1.3)], interp=c, deg=False)
    SL.anim(r.target, 'location', 0, [K(1, 0.3), K(23, 0.0), K(46, -0.5), K(68, pf.x)], interp=c, deg=False)
    SL.anim(r.target, 'location', 2, [K(1, 1.0), K(23, 1.2), K(46, 0.9), K(68, pf.z + 0.1)], interp=c, deg=False)
    SL.anim(r.cam.data, 'lens', 0, [K(1, 35), K(23, 50), K(46, 35), K(68, 50)], interp=c)
    return dict(what='Hard cuts between four set-ups from a single camera, each with a slow drift.',
                recipe=['All set-up channels Constant: the camera jumps at f23, f46, f68',
                        'Orbit mixes interpolation per segment: Linear drift inside each set-up, Constant at the cut',
                        'With motion blur on, set Shutter Position to Start, or the cut frame smears'])


ORDER = ['B1', 'B2', 'B3', 'B4', 'B5', 'B6', 'B7', 'C1', 'C2', 'C3', 'C4', 'C5', 'D1', 'D2', 'D3', 'D4', 'E1', 'E2',
         'A1a', 'A1b', 'A1c', 'A1d', 'A2a', 'A2b', 'A2c', 'A2d', 'A3a', 'A3b', 'A3c', 'A3d', 'A4a', 'A4b', 'A4c', 'A4d',
         'A5a', 'A5b', 'A6a', 'A6b', 'A7a', 'A7b', 'A8a', 'A8b', 'A8c', 'A8d', 'A8e', 'A8f']
