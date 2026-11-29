"""
shots_r4.py - round 4 of Machine Shot Lab: O2b (the inverse of O2) and eight abstract shots (A1-A8).

A = abstract / unique moves. The round-1 curve lessons that used A1-A8 are retired, so the letters are free.
Endings use your EX pick (Landing 1: still moving at 20 % speed) unless the move needs something else.
"""
import math
from mathutils import Vector
import bpy
from . import shotlab as SL
from . import presets as PR
from .shotlab import K, LOG, LERP
from . import shots_r2 as R2

ROUND = 4
SHOTS = {}


def shot(sid, title, machine, family, res=(1280, 720), group=None, panel=None, props=(), mb_pos='CENTER', was=None, status='new'):
    def deco(fn):
        SHOTS[sid] = dict(id=sid, fn=fn, title=title, machine=machine, family=family, res=res, group=group,
                          panel=panel, props=props, mb_pos=mb_pos, was=was, status=status)
        return fn
    return deco


def tz(M, f=0.42):
    return M.height * f


# =============================================================================== O2b - the inverse of O2
@shot('O2b', 'S-Orbit 180, Inverse', 'JLG450AJ', 'O')
def O2b(M):
    r = R2._s_orbit(M)
    PR.apply(r.orbit, 'rotation_euler', 2, 'inverse_s', -90, 90)
    return dict(what='The opposite of O2: it whips in from the side, slows right down as it passes the front, and whips out the other side.',
                recipe=['Orbit -90 -> +90 deg, 3 keys (Inverse S): 2.6x average speed at both ends, 0.15x through the front at f45',
                        'Both ends are moving at full speed, so it cuts in and out mid-move', '35 mm, 2.0 m up (same set-up as O2)'])


# =============================================================================== A1 Corkscrew Push
@shot('A1', 'Corkscrew Push', 'KX033', 'A')
def A1(M):
    t = (0, 0, tz(M))
    d0 = 11.0
    d1 = SL.fit_distance(M, 32, 55, 1.5, t, fill=0.95)
    r = SL.orbit_rig(M, az=20, dist=d0, height=2.2, target=t, lens=32, shake=True)
    p = PR.progress('landing', 1)
    SL.progress_driver(r.mover, 'location', 0, LOG(d0, d1), p)
    SL.progress_driver(r.mover, 'location', 2, LERP(2.2, 1.5), p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(20, 55, rad=True), p)
    SL.progress_driver(r.cam, 'rotation_euler', 2, LERP(-38, 0, rad=True), p)
    return dict(what='Pushes in while the frame rolls from a hard Dutch angle to level, like a corkscrew landing on the machine.',
                recipe=[f'One Progress channel on Landing 1: distance {d0:.1f} -> {d1:.1f} m in ratio space, orbit 20 -> 55 deg, height 2.2 -> 1.5 m',
                        'Roll -38 -> 0 deg on the camera (child of the aimed empty), same curve, so the horizon levels exactly as it lands', '32 mm'])


# =============================================================================== A2 Stop-Motion Orbit
@shot('A2', 'Stop-Motion Orbit', 'SCL1000', 'A', mb_pos='START')
def A2(M):
    t = (0.05, 0, 0.6)
    d = SL.fit_orbit(M, 35, range(20, 121, 10), 1.25, t, fill=0.75)
    r = SL.orbit_rig(M, az=20, dist=d, height=1.25, target=t, lens=35)
    steps = list(range(1, 91, 3))
    SL.anim(r.orbit, 'rotation_euler', 2, [K(f, 20 + 100 * (f - 1) / 89.0) for f in steps] + [K(90, 120)], interp='CONSTANT')
    SL.anim(r.mover, 'location', 0, [K(f, d * (1.0 - 0.12 * (f - 1) / 89.0)) for f in steps] + [K(90, d * 0.88)], interp='CONSTANT', deg=False)
    return dict(what='A 100 deg orbit that moves in 8 fps steps: crisp frames that jump, like stop motion or a time-lapse rig.',
                recipe=['Orbit 20 -> 120 deg and a 12 % push, keyed every 3 frames, Interpolation Constant (the Step preset)',
                        'Shutter Position Start, so every held frame is sharp', '35 mm'])


# =============================================================================== A3 Whip-In
@shot('A3', 'Whip-In', 'JLG450AJ', 'A')
def A3(M):
    r = SL.tripod_rig(M, (7.2, 6.4, 1.5), look_at=(0.3, 0, 1.1), lens=32)
    SL.anim(r.head, 'rotation_euler', 2, [K(1, 104, vout=-0.12, out=0.4), K(12, 102.6, vel=-0.12, inn=0.4, out=0.42),
                                           K(23, -6.0, vel=0, inn=0.32, out=0.5), K(35, 1.2, vel=0, inn=0.5, out=0.4),
                                           K(90, -3.0, vin=-0.016, inn=0.6)])
    return dict(what='Holds on darkness, then whips 110 deg onto the lift, overshoots, settles and drifts on.',
                recipe=['Pan 104 deg off the machine, a slow drift for 11 frames', 'Whip to -6 deg in 11 frames (peak about 370 deg/s; motion blur does the smear)',
                        'Settles back to +1 deg by f35, then drifts at 20 % speed to the end (your Landing 1 ending)', 'Tripod, 32 mm'])


# =============================================================================== A4 Isometric Orbit
@shot('A4', 'Isometric Orbit', 'KX033', 'A')
def A4(M):
    t = (0, 0, M.height * 0.4)
    r = SL.orbit_rig(M, az=30, dist=24.0, target=t, lens=35, elev=35.264)
    r.cam.data.type = 'ORTHO'
    r.cam.data.ortho_scale = 7.4
    r.cam.data.clip_end = 200.0
    PR.apply(r.orbit, 'rotation_euler', 2, 'linear', 30, 75)
    SL.anim(r.cam.data, 'ortho_scale', 0, [K(1, 7.4), K(90, 6.6)], interp='LINEAR', deg=False)
    return dict(what='No perspective at all: a true isometric camera turning slowly, like a technical drawing come to life.',
                recipe=['Orthographic camera at the isometric angle (35.26 deg down), orbit 30 -> 75 deg Linear',
                        'Ortho Scale 7.4 -> 6.6 (a slow zoom: in orthographic, scale is the only zoom)', 'Parallel lines stay parallel, so the floor grid reads as a drawing'],
                _names={('CAM_Data', 'ortho_scale', 0): ('Ortho scale', 'm')})


# =============================================================================== A5 Light Sweep
@shot('A5', 'Light Sweep', 'SCL1000', 'A')
def A5(M):
    for name, k in (('L_Key', 0.02), ('L_Fill', 0.03), ('L_Top', 0.03), ('L_Rim_L', 0.22), ('L_Rim_R', 0.22)):
        o = bpy.data.objects.get(name)
        if o:
            o.data.energy *= k
    t = (0.1, 0, 0.62)
    r = SL.orbit_rig(M, az=38, dist=5.6, height=1.15, target=t, lens=45)
    p = PR.progress('landing', 1)
    SL.progress_driver(r.mover, 'location', 0, LOG(5.6, 4.4), p)
    a = SL.area_light('L_Sweep', M.to_world((3.0, 4.2, 1.7)), M.to_world((0, 0, 0.7)), 260.0, 0.3, shape='RECTANGLE')
    a.data.size_y = 4.0
    if hasattr(a.data, 'spread'):
        a.data.spread = math.radians(26)
    SL.track_to(a, r.target)
    p0, p1 = M.to_world((3.0, 4.2, 1.7)), M.to_world((3.0, -4.2, 1.7))
    for i in range(3):
        SL.anim(a, 'location', i, [K(1, p0[i], out=0.55), K(78, p1[i], inn=0.55)], deg=False)
    SL.anim(a.data, 'energy', 0, [K(1, 0.0, out=0.3), K(14, 260.0, inn=0.4)], deg=False)
    return dict(what='The machine sits in the dark while a tall strip light slides across it, drawing its shape with a moving highlight. The camera eases in underneath.',
                recipe=['Stage lights dimmed to 2-22 %', 'Strip light 0.3 x 4 m with a 26 deg spread (a narrow beam), aimed at the machine, slides 8.4 m past the front (f1-78, flat handles 0.55) and fades up over the first 14 frames',
                        'Camera: push 5.6 -> 4.4 m on Landing 1', '45 mm'],
                _names={('L_Sweep', 'location', 0): ('Light X (world)', 'm'), ('L_Sweep', 'location', 1): ('Light Y (world)', 'm'),
                        ('L_Sweep', 'location', 2): ('Light Z (world)', 'm')})


# =============================================================================== A6 Ground Skim
@shot('A6', 'Ground Skim', 'JLG450AJ', 'A')
def A6(M):
    r = SL.free_camera(M, lens=16, target=(-0.6, 0, 0.9))
    r.cam.parent = r.base
    y = M.width / 2 + 1.25
    r.cam.location = (7.5, y, 0.18)
    SL.anim(r.cam, 'location', 0, [K(1, 7.5), K(90, -7.5)], interp='LINEAR', deg=False)
    SL.anim(r.cam, 'location', 1, [K(1, y)], deg=False)
    SL.anim(r.cam, 'location', 2, [K(1, 0.18)], deg=False)
    names = {('CAM', 'location', 0): ('Cam X (fwd)', 'm'), ('CAM', 'location', 1): ('Cam Y (left)', 'm'), ('CAM', 'location', 2): ('Cam Z (up)', 'm')}
    return dict(what='16 mm, 18 cm off the floor, skimming past the wheels at speed: the grid rushes under the lens and the lift towers overhead.',
                recipe=[f'Straight line 15 m at 18 cm high, {y:.2f} m from the centre line, Linear (about 4 m/s)', 'Track To the chassis', '16 mm'], _names=names)


# =============================================================================== A7 Pulse Push
@shot('A7', 'Pulse Push', 'KX033', 'A')
def A7(M):
    t = (0, 0, tz(M))
    d0 = 13.0
    d1 = SL.fit_distance(M, 35, 38, 1.6, t, fill=0.98)
    r = SL.orbit_rig(M, az=32, dist=d0, height=1.6, target=t, lens=35)
    keys = [K(1, 0.0, out=0.15)]
    f = 1
    for n in range(1, 5):
        f_end = f + 13
        keys.append(K(f_end, n / 4.0, vel=0, inn=0.6, out=0.15))
        f = f_end + 9
        if n < 4:
            keys.append(K(f, n / 4.0, vel=0, inn=0.3, out=0.15))
    keys.append(K(90, 1.0))
    p = SL.progress(keys)
    SL.progress_driver(r.mover, 'location', 0, LOG(d0, d1), p)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, 32), K(90, 40)], interp='LINEAR')
    return dict(what='Pushes in four beats, each a quick move that lands and holds, while a slow drift keeps the holds alive. Cut it to music.',
                recipe=[f'Distance {d0:.1f} -> {d1:.1f} m in ratio space, in four equal steps of zoom', 'Each step: 13 frames, out-handle 0.15, in-handle 0.6; then a 9-frame hold',
                        'Orbit drifts 32 -> 40 deg Linear underneath', '35 mm. Each beat is 22 frames, about 65 BPM'])


# =============================================================================== A8 Pendulum
@shot('A8', 'Pendulum', 'JLG450AJ', 'A')
def A8(M):
    t = (0.3, 0, 1.0)
    d = SL.fit_orbit(M, 32, range(-10, 81, 10), 1.9, t, fill=0.85)
    r = SL.orbit_rig(M, az=76, dist=d, height=1.9, target=t, lens=32)
    rest, a0, half, tau = 36.0, 40.0, 24.0, 40.0
    az = lambda f: rest + a0 * math.exp(-(f - 1) / tau) * math.cos(math.pi * (f - 1) / half)
    keys = [K(f, az(f), vel=0, inn=0.5, out=0.5) for f in (1, 25, 49, 73, 97)]
    SL.anim(r.orbit, 'rotation_euler', 2, keys)
    return dict(what='The camera swings around the lift like a pendulum, each swing smaller, until it comes to rest on the front three-quarter.',
                recipe=[f'Orbit keys at the turning points only: {", ".join(f"{k.v:.0f}" for k in keys)} deg at f1, 25, 49, 73 and 97 (past the end, so it is still swinging gently on f90)', 'Every turning point flat with handles 0.5, so each swing is a smooth arc',
                        'Each swing about 60 % of the one before', '32 mm'])


ORDER = ['O2b', 'A1', 'A2', 'A3', 'A4', 'A5', 'A6', 'A7', 'A8']
