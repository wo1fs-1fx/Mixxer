"""
shots_r8.py - round 8 of Machine Shot Lab: iterations only, no new concepts.

Your round-7 notes: A12b, A12e, A12f, A12g, A13b, A18c, A21 and A29 kept. Every shot you marked tweak comes back as
numbered iterations (A24-1, A24-2, A24-3 ...): -1 is the direct fix of what you flagged, the others push it in other
directions. Where you asked for one change only (A10c, A19b, A19c, A30) there are one or two.
"""
import math
from mathutils import Vector
import bpy
from . import shotlab as SL
from . import presets as PR
from .shotlab import K, LOG, LERP
from . import shots_r5 as R5
from . import shots_r6 as R6
from . import shots_r7 as R7

ROUND = 8
SHOTS = {}
tz = R6.tz
AVG = 1.0 / 89.0


def shot(sid, title, machine, base, note, family='A', props=(), mb_pos='CENTER'):
    """base: the round-7 code this iterates on; note: one line on what this iteration does."""
    def deco(fn):
        SHOTS[sid] = dict(id=sid, fn=fn, title=title, machine=machine, family=family, res=(1280, 720), group=None,
                          panel=None, props=props, mb_pos=mb_pos, was=base, status='iteration', base=base, note=note)
        return fn
    return deco


def smooth_to(pc):
    """Driver snippet: 0 -> 1 as p goes 0 -> pc, landing flat at pc (ease-out), then holds at 1."""
    return f'(1.0 - pow(1.0 - min(1.0, p / {pc:.4f}), 2))'


def focus_expr(near, far_expr, pc):
    """Focus distance pulled from `near` to the subject (far_expr, may depend on p) in diopters, done by p = pc."""
    s = smooth_to(pc)
    return f'1.0 / ((1.0 - {s}) * {1.0 / near:.5f} + {s} / ({far_expr}))'


def blur_px(lens, fstop, focus, subject):
    """Blur disc on a 1280 px frame for a subject at `subject` m when focused at `focus` m (thin lens)."""
    f = lens / 1000.0
    c = f * f / (fstop * (focus - f)) * abs(subject - focus) / subject
    return c / 0.036 * 1280.0


# =============================================================================== A9b: more distance movement
def barrel(M, dist_expr, heights, title_note):
    t = (0, 0, tz(M))
    a0, a1 = 160.0, 30.0
    d = SL.fit_orbit(M, 28, range(30, 161, 10), 2.0, t, fill=0.72)
    r = SL.orbit_rig(M, az=a0, dist=d, height=heights[0].v, target=t, lens=28, shake=True)
    p = SL.progress([K(1, 0.0, vout=2.4 * AVG, out=0.25), K(90, 1.0, vin=0.15 * AVG, inn=0.65)])
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(a0, a1, rad=True), p)
    SL.progress_driver(r.mover, 'location', 0, dist_expr(d), p)
    SL.anim(r.mover, 'location', 2, heights, deg=False)
    SL.anim(r.cam, 'rotation_euler', 2, [K(5, 0.0, vel=0, out=0.5), K(47, 360.0, vel=0, inn=0.5)])
    return r, d


@shot('A9b-1', 'Barrel Roll, Dive In', 'KX033', 'A9b', 'Starts far out and high, dives in close while it rolls.')
def A9b_1(M):
    r, d = barrel(M, lambda d: LOG(1.7 * d, 0.85 * d),
                  [K(1, 4.0, vout=-0.1, out=0.3), K(28, 1.2, vel=0, inn=0.5, out=0.5), K(90, 1.8, inn=0.6)], '')
    return dict(what='The barrel roll with real distance in it: it starts far out and high, dives in to close range while it rolls a full turn, and eases into the slow pan already close.',
                recipe=[f'Distance {1.7 * d:.1f} -> {0.85 * d:.1f} m in ratio space on the same front-loaded curve as the orbit (160 -> 30 deg), so the dive and the swing land together',
                        'Height 4.0 -> 1.2 m by f28, then up to 1.8 m; roll 0 -> 360 deg f5-f47 as in round 7', '28 mm'],
                _names={(r.cam.name, 'rotation_euler', 2): ('Roll', 'deg')})


@shot('A9b-2', 'Barrel Roll, Swoop Close', 'KX033', 'A9b', 'Swoops in close mid-roll, then drifts back out during the pan.')
def A9b_2(M):
    r, d = barrel(M, lambda d: f'{d:.5f} * (1.45 * (1.0 - p) + 1.0 * p - 0.62 * sin(pi * p))',
                  [K(1, 3.4, vout=-0.08, out=0.3), K(24, 1.0, vel=0, inn=0.5, out=0.5), K(90, 2.0, inn=0.6)], '')
    return dict(what='In and out: the camera swoops in from a wide start to very close as it rolls, so the excavator overfills the frame at the bottom of the swing, then drifts back out while it pans.',
                recipe=[f'Distance {1.45 * d:.1f} m -> {0.59 * d:.1f} m (closest about f23, mid-roll) -> {d:.1f} m, one smooth curve on the orbit progress',
                        'Height 3.4 -> 1.0 m by f24, then up to 2.0 m; roll 0 -> 360 deg f5-f47', '28 mm'],
                _names={(r.cam.name, 'rotation_euler', 2): ('Roll', 'deg')})


@shot('A9b-3', 'Barrel Roll, Pull Out', 'KX033', 'A9b', 'Starts tight and pulls out wide while it rolls.')
def A9b_3(M):
    r, d = barrel(M, lambda d: LOG(0.6 * d, 1.25 * d),
                  [K(1, 1.4, vout=-0.02, out=0.3), K(24, 1.0, vel=0, inn=0.5, out=0.5), K(90, 2.6, inn=0.6)], '')
    return dict(what='The reverse idea: it opens tight on the excavator, low, and pulls back while it rolls, so the machine shrinks into frame as the horizon comes level, then rises a little on the slow pan.',
                recipe=[f'Distance {0.6 * d:.1f} -> {1.25 * d:.1f} m in ratio space on the orbit progress (160 -> 30 deg, front-loaded)',
                        'Height 1.4 -> 1.0 m by f24, then up to 2.6 m; roll 0 -> 360 deg f5-f47', '28 mm'],
                _names={(r.cam.name, 'rotation_euler', 2): ('Roll', 'deg')})


# =============================================================================== A10b: less blur, slower snap
def focus_low(M, fstop, near, pull_keys, push=None):
    """A10b set-up: 85 mm, 0.55 m up, orbit -38 -> -4 deg. pull_keys shape the focus pull (0 -> 1, in diopters)."""
    az, drift, t = -38.0, 34.0, (0.2, 0, 1.15)
    d = SL.fit_orbit(M, 85, [az, az + drift], 0.55, t, fill=0.78)
    r = SL.orbit_rig(M, az=az, dist=d, height=0.55, target=t, lens=85)
    if push:
        mv = SL.progress([K(1, 0.0, interp='LINEAR'), K(90, 1.0)])
        SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(az, az + drift, rad=True), mv)
        SL.progress_driver(r.mover, 'location', 0, LOG(d * push[0], d * push[1]), mv)
    else:
        SL.anim(r.orbit, 'rotation_euler', 2, [K(1, az), K(90, az + drift)], interp='LINEAR')
    cp = R6.cam_pos(az + drift * 0.5, d * (push[1] if push else 1.0), 0.55)
    focus = (cp - Vector(t)).length
    SL.use_dof(r, fstop=fstop, distance=near)
    pf = SL.progress(pull_keys)
    pf.name = 'CTRL_Focus'
    SL.progress_driver(r.cam.data, 'dof.focus_distance', None, f'1.0 / ({1 / near:.5f} + ({1 / focus - 1 / near:.5f}) * p)', pf)
    return r, d, focus


FOCUS_NAMES = {('CTRL_Focus', '["p"]', 0): ('Focus pull', '')}


@shot('A10b-1', 'Focus Snap, Softer', 'KX033', 'A10b', 'A third of the blur; the pull takes 26 frames instead of 8.')
def A10b_1(M):
    r, d, focus = focus_low(M, 1.4, 3.0, [K(1, 0.0), K(14, 0.0, vel=0, out=0.5), K(40, 1.0, vel=0, inn=0.5)])
    b = blur_px(85, 1.4, 3.0, focus)
    return dict(what='The low focus reveal with a softer start: the excavator is clearly out of focus but readable, and it comes sharp in an even S over about a second.',
                recipe=[f'85 mm f/1.4, focus starts at 3 m: about {b:.0f} px of blur on the machine (round 7: 1 m, capped at 140 px)',
                        f'Pull to {focus:.1f} m from f14 to f40 (26 frames, round 7: 8), slow in and slow out, in diopters',
                        'Camera 0.55 m up, orbit -38 -> -4 deg Linear'], _names=FOCUS_NAMES)


@shot('A10b-2', 'Focus Snap, Gentle', 'KX033', 'A10b', 'Light blur that clears slowly over 40 frames.')
def A10b_2(M):
    r, d, focus = focus_low(M, 2.0, 4.0, [K(1, 0.0), K(8, 0.0, vel=0, out=0.45), K(48, 1.0, vel=0, inn=0.55)])
    b = blur_px(85, 2.0, 4.0, focus)
    return dict(what='Only a light softness at the start, clearing slowly over the first half while the camera slides round: more a focus drift than a snap.',
                recipe=[f'85 mm f/2, focus starts at 4 m: about {b:.0f} px of blur', f'Pull to {focus:.1f} m from f8 to f48 (40 frames), gentle S in diopters',
                        'Same low slide as A10b'], _names=FOCUS_NAMES)


@shot('A10b-3', 'Focus Snap, Push', 'KX033', 'A10b', 'Mid blur, the pull rides on a slow push-in.')
def A10b_3(M):
    r, d, focus = focus_low(M, 1.4, 2.5, [K(1, 0.0), K(16, 0.0, vel=0, out=0.4), K(46, 1.0, vel=0, inn=0.6)], push=(1.12, 0.9))
    b = blur_px(85, 1.4, 2.5, focus)
    return dict(what='Starts more blurred than the other two, but the camera now creeps in while it slides round, so the focus pull rides on a move and lands softly.',
                recipe=[f'85 mm f/1.4, focus starts at 2.5 m: about {b:.0f} px of blur', f'Pull to {focus:.1f} m from f16 to f46 (30 frames), landing slowly',
                        'Push 12 % out -> 10 % in (ratio space) and orbit -38 -> -4 deg on one Linear progress, so they never hook'], _names=FOCUS_NAMES)


# =============================================================================== A10c: blur stops as the camera comes down
def focus_crane(M, fstop, near, pc):
    t = (0.6, 0, 0.9)
    a0, a1, h0, h1 = 28.0, 72.0, 6.5, 2.0
    d = SL.fit_orbit(M, 85, [a0, (a0 + a1) / 2, a1], 4.0, t, fill=0.8)
    r = SL.orbit_rig(M, az=a0, dist=d, height=h0, target=t, lens=85)
    p = PR.progress('landing', 1)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(a0, a1, rad=True), p)
    SL.progress_driver(r.mover, 'location', 2, LERP(h0, h1), p)
    SL.use_dof(r, fstop=fstop, distance=near)
    far = f'sqrt({d * d:.4f} + pow({h0:.3f} + ({h1 - h0:.3f}) * p - {t[2]:.3f}, 2))'
    SL.progress_driver(r.cam.data, 'dof.focus_distance', None, focus_expr(near, far, pc), p)
    f_done = next(f for f in range(1, 91) if R7.prog_value(p, f) >= pc)
    return r, math.hypot(d, h0 - t[2]), f_done


@shot('A10c-1', 'Focus Drift, Clears on the Way Down', 'JLG450AJ', 'A10c', 'Half the blur; sharp by about f37, while the camera is still craning down.')
def A10c_1(M):
    r, d, fd = focus_crane(M, 2.2, 5.0, 0.55)
    b = blur_px(85, 2.2, 5.0, d)
    return dict(what='The crane down and round the lift, with the blur tied to the fast part of the move: soft at the top, sharp by the time the camera has come most of the way down.',
                recipe=[f'85 mm f/2.2, focus starts at 5 m: about {b:.0f} px of blur (round 7: 36 px)', f'Focus follows the crane and lands flat by about f{fd} (round 7: f90)',
                        'Orbit 28 -> 72 deg and height 6.5 -> 2 m on Landing 1, as in round 7'])


@shot('A10c-2', 'Focus Drift, Quick Clear', 'JLG450AJ', 'A10c', 'A light touch of blur, gone by about f28.')
def A10c_2(M):
    r, d, fd = focus_crane(M, 2.8, 6.0, 0.4)
    b = blur_px(85, 2.8, 6.0, d)
    return dict(what='Barely soft at the top and sharp early in the move: the blur is just a hint that clears as the camera starts to come down.',
                recipe=[f'85 mm f/2.8, focus starts at 6 m: about {b:.0f} px of blur', f'Sharp by about f{fd}, landing flat', 'Same crane as A10c'])


# =============================================================================== A10d: less blur for less time
def focus_push(M, fstop, near, pc, prog=None):
    bk = M.P('bucket')
    t = (bk.x, bk.y, bk.z + 0.25)
    d0, d1, h = 16.0, 7.0, 1.3
    r = SL.orbit_rig(M, az=42, dist=d0, height=h, target=t, lens=85, pivot=(bk.x, bk.y))
    p = prog or PR.progress('landing', 1)
    SL.progress_driver(r.mover, 'location', 0, LOG(d0, d1), p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(42.0, 28.0, rad=True), p)
    SL.use_dof(r, fstop=fstop, distance=near)
    dz = h - t[2]
    far = f'sqrt(pow({LOG(d0, d1)}, 2) + {dz * dz:.5f})'
    SL.progress_driver(r.cam.data, 'dof.focus_distance', None, focus_expr(near, far, pc), p)
    f_done = next(f for f in range(1, 91) if R7.prog_value(p, f) >= pc)
    return r, f_done, blur_px(85, fstop, near, 16.0)


@shot('A10d-1', 'Focus Push, Softer', 'KX033', 'A10d', 'Two thirds of the blur, sharp by about f34.')
def A10d_1(M):
    r, fd, b = focus_push(M, 1.8, 5.0, 0.5)
    return dict(what='Pushes in on the bucket from a soft start; the blur clears during the fast first half of the push and the rest of the move is sharp.',
                recipe=[f'85 mm f/1.8, focus starts at 5 m: about {b:.0f} px of blur (round 7: 35 px)', f'Sharp by about f{fd} (round 7: f90), landing flat',
                        'Push 16 -> 7 m to the bucket in ratio space and orbit 42 -> 28 deg on Landing 1'])


@shot('A10d-2', 'Focus Push, Hint', 'KX033', 'A10d', 'A third of the blur, gone by about f22.')
def A10d_2(M):
    r, fd, b = focus_push(M, 2.0, 7.0, 0.3)
    return dict(what='Just a hint of softness on the first beat of the push, then sharp; the cab stays a little soft behind the bucket at the end.',
                recipe=[f'85 mm f/2, focus starts at 7 m: about {b:.0f} px of blur', f'Sharp by about f{fd}', 'Same push as A10d'])


@shot('A10d-3', 'Focus Push, Glide', 'KX033', 'A10d', 'Light blur that clears by about f35, with a push already moving on frame 1.')
def A10d_3(M):
    p = PR.progress('glide', 2)
    r, fd, b = focus_push(M, 2.8, 4.0, 0.6, prog=p)
    return dict(what='The push is already moving on frame 1 and slows the whole way, and the light blur clears with it, so the shot opens in motion rather than on a hold.',
                recipe=[f'85 mm f/2.8, focus starts at 4 m: about {b:.0f} px of blur', f'Sharp by about f{fd}', 'Push 16 -> 7 m and orbit 42 -> 28 deg on Glide 2 (starts at 1.6x average speed, ends at 18 %)'])


# =============================================================================== A12d: camera reversed
def rim_profile(M, cam_lat, tgt_x, light_x=(-6.0, 6.0), light_z=(0.3, 3.0), height=0.4, push=None, rise=None):
    R6.stage_off()
    R5.floor_finish(roughness=0.85, specular=0.12)
    t = (0, 0, 1.0)
    d = SL.fit_distance(M, 35, 90, height, t, fill=0.84)
    r = SL.orbit_rig(M, az=90, dist=d, height=height, target=t, lens=35)
    p = R6.s_land()
    SL.progress_driver(r.cam, 'location', 1, LERP(*cam_lat), p)
    SL.progress_driver(r.target, 'location', 0, LERP(*tgt_x), p)
    if push:
        SL.progress_driver(r.cam, 'location', 0, LOG(d * push[0], d * push[1]), p)
    if rise:
        SL.progress_driver(r.cam, 'location', 2, LERP(*rise), p)
    L = R6.rim_lights(M, r.base, 4.5, light_z[0], [-90.0], size=(2.6, 0.35), energy=2400.0, spread=180.0, color=(1.0, 0.93, 0.85))[0]
    SL.progress_driver(L, 'location', 0, LERP(*light_x), p)
    SL.progress_driver(L, 'location', 2, LERP(*light_z), p)
    return r, d


NAMES_RIM = {('L_Rim1', 'location', 0): ('Light X (along)', 'm'), ('L_Rim1', 'location', 2): ('Light height', 'm')}


@shot('A12d-1', 'Rim Light Profile, With the Light', 'JLG450AJ', 'A12d', 'Camera reversed: it now trucks the same way as the light.')
def A12d_1(M):
    r, d = rim_profile(M, (1.2, -1.2), (-0.6, 0.6))
    return dict(what='The camera now travels with the light instead of against it: both move from the rear wheels toward the platform, so the rim slides along the lift in step with the frame.',
                recipe=['Camera trucks 2.4 m rear -> front, aim sliding with it (round 7 went front -> rear)', 'Strip light travels 12 m rear -> front behind the lift while climbing 0.3 -> 3.0 m',
                        'One Progress curve for everything (slow start, still moving at the end); 35 mm, camera 0.4 m up'],
                _names=NAMES_RIM)


@shot('A12d-2', 'Rim Light Profile, Long Track', 'JLG450AJ', 'A12d', 'Reversed, with a longer, lower truck.')
def A12d_2(M):
    r, d = rim_profile(M, (2.6, -2.6), (-1.3, 1.3), light_x=(-7.0, 7.0), light_z=(0.3, 2.6), height=0.25)
    return dict(what='A longer track with the light, almost on the floor: the lift slides through the frame from its rear wheels to its platform while the rim travels along it.',
                recipe=['Camera 0.25 m up trucks 5.2 m rear -> front, aim sliding 2.6 m with it', 'Light travels 14 m rear -> front, climbing 0.3 -> 2.6 m',
                        'One Progress curve; 35 mm'],
                _names=NAMES_RIM)


@shot('A12d-3', 'Rim Light Profile, Rise', 'JLG450AJ', 'A12d', 'Reversed, and the camera rises and pushes in with the light.')
def A12d_3(M):
    r, d = rim_profile(M, (1.2, -1.2), (-0.6, 0.6), light_z=(0.3, 3.6), push=(1.1, 0.9), rise=(0.4, 0.9))
    return dict(what='Trucks with the light, and also rises and pushes in as the light climbs, so the move ends a little higher and closer with the whole top edge of the lift rimmed.',
                recipe=['Camera trucks 2.4 m rear -> front, rises 0.4 -> 0.9 m and pushes 10 % out -> 10 % in (ratio space)',
                        'Light travels 12 m rear -> front, climbing 0.3 -> 3.6 m', 'One Progress curve; 35 mm'],
                _names=NAMES_RIM)


# =============================================================================== A13c: less blur, no blur
def spot_dolly(M, fstop):
    R6.stage(Key=0.4, Fill=0.5, Top=0.3, Rim_L=0.5, Rim_R=0.5)
    R6.dark_world()
    az_cam = 25.0
    a = math.radians(az_cam + 180)
    lp = (9.0 * math.cos(a), 9.0 * math.sin(a), 6.0)
    S = R6.spot('L_Spot', M.to_world(lp), 5200.0, 52.0, blend=0.75, soft=0.45)
    if hasattr(S.data, 'use_shadow_jitter'):
        S.data.use_shadow_jitter = True
    aim = SL.empty('CTRL_SpotAim', loc=M.to_world((0, 0, 0.6)), size=0.2)
    SL.track_to(S, aim)
    t = (0, 0, 1.1)
    d0, d1, l0 = 10.5, 4.4, 35.0
    r = SL.orbit_rig(M, az=az_cam, dist=d0, height=0.35, target=t, lens=l0)
    p = PR.progress('landing', 1)
    SL.progress_driver(r.mover, 'location', 0, LOG(d0, d1), p)
    SL.progress_driver(r.cam.data, 'lens', None, f'{l0 / d0:.5f} * {LOG(d0, d1)}', p)
    if fstop:
        SL.use_dof(r, fstop=fstop, distance=2.0)
        expr = f'1.0 / ((1.0 - p) * 0.5 + p / sqrt(pow({LOG(d0, d1)}, 2) + 0.5625))'
        SL.progress_driver(r.cam.data, 'dof.focus_distance', None, expr, p)
    return r


RECIPE_13C = 'Same move as round 7: push 10.5 -> 4.4 m while the lens goes 35 -> 15 mm (dolly zoom) on Landing 1; white spotlight behind, background dark'


@shot('A13c-1', 'Shadow Reveal, Spotlight f/2.8', 'KX033', 'A13c', 'Half the blur (f/2.8).')
def A13c_1(M):
    spot_dolly(M, 2.8)
    return dict(what='The spotlight dolly zoom with half the depth-of-field blur: the floor at your feet and the far pool of light are still soft, the excavator reads sooner.',
                recipe=['f/2.8 instead of f/1.4: half the blur everywhere; focus still follows from 2 m to the machine', RECIPE_13C])


@shot('A13c-2', 'Shadow Reveal, Spotlight f/5.6', 'KX033', 'A13c', 'A quarter of the blur (f/5.6).')
def A13c_2(M):
    spot_dolly(M, 5.6)
    return dict(what='Only a slight softness in the foreground floor at the start; everything else is sharp.',
                recipe=['f/5.6: a quarter of the round-7 blur', RECIPE_13C])


@shot('A13c-3', 'Shadow Reveal, Spotlight, No Blur', 'KX033', 'A13c', 'No depth of field at all.')
def A13c_3(M):
    spot_dolly(M, None)
    return dict(what='The same shot with depth of field switched off: everything is sharp from the floor at your feet to the back wall of darkness.',
                recipe=['Depth of field off (motion blur still on, as on every shot)', RECIPE_13C])


# =============================================================================== A17: a natural exit for the scan line
def scan_rig(M, m_keys, scan_energy_keys, after=None, soften=None, stage_up=None):
    """The A17 set-up with the scan driven by the slope of the light/card boundary: m (rise per metre, downward).
    The card edge sits at hL - 3.4 m, so the line on a vertical face D m from the light is at hL - D m, and on the floor at D = hL / m."""
    keep = {n: bpy.data.objects[n].data.energy for n in R6.STAGE_LIGHTS if bpy.data.objects.get(n) is not None}
    R6.stage_off()
    R6.dark_world()
    R5.floor_finish(roughness=0.8, specular=0.15)
    t = (0, 0, 1.25)
    az_cam = 32.0
    d = SL.fit_distance(M, 35, az_cam, 1.5, t, fill=0.82)
    r = SL.orbit_rig(M, az=az_cam, dist=d * 1.05, height=1.5, target=t, lens=35)
    p = PR.progress('landing', 1)
    SL.progress_driver(r.mover, 'location', 0, LOG(d * 1.05, d * 0.97), p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(az_cam, az_cam - 5.0, rad=True), p)
    a = math.radians(55.0)
    hL, gap = 3.2, 3.4
    lp = Vector((8.0 * math.cos(a), 8.0 * math.sin(a), hL))
    hd = Vector((-math.cos(a), -math.sin(a), 0.0))
    cpos = lp + hd * gap
    curtain = SL.empty('CTRL_Curtain', parent=r.base, loc=(cpos.x, cpos.y, hL), rot=(0, 0, a + math.pi / 2), size=0.4)
    me = bpy.data.meshes.new('PROP_CurtainCard')
    me.from_pydata([(-8, 0, -9), (8, 0, -9), (8, 0, 0), (-8, 0, 0)], [], [(0, 1, 2, 3)])
    card = bpy.data.objects.new('PROP_CurtainCard', me)
    SL.coll('STAGE_Props').objects.link(card)
    card.parent = curtain
    card.data.materials.append(SL.plain_material('PROP_Black', (0.0, 0.0, 0.0), 1.0))
    card.visible_camera = False
    for attr in ('visible_diffuse', 'visible_glossy', 'visible_transmission', 'visible_volume_scatter'):
        if hasattr(card, attr):
            setattr(card, attr, False)
    scan_p = SL.empty('CTRL_Scan', size=0.2)
    scan_p['m'] = 0.0
    SL.anim(scan_p, '["m"]', 0, m_keys, deg=False)
    R6.multi_driver(curtain, 'location', 2, f'{hL} - {gap} * m', [('m', scan_p, '["m"]')])
    aim = SL.empty('CTRL_LightAim', parent=r.base, loc=(0, 0, 1.0), size=0.2)
    key = R6.spot('L_Curtain', M.to_world(lp), 4200.0, 40.0, blend=0.3, soft=0.03)
    SL.track_to(key, aim)
    scan = R6.spot('L_Scan', M.to_world(lp), 30000.0, 52.0, blend=0.35, soft=0.02, color=(0.85, 0.95, 1.0))
    scan.scale = (1.0, 0.02, 1.0)
    SL.track_to(scan, curtain)
    SL.anim(scan.data, 'energy', 0, scan_energy_keys, deg=False)
    if soften:
        SL.anim(key.data, 'shadow_soft_size', 0, [K(soften[0], 0.03, vel=0, out=0.5), K(soften[1], soften[2], vel=0, inn=0.6)], deg=False)
    if after:
        f0, f1, ks = after
        for n in ('L_Rim_L', 'L_Rim_R', 'L_Fill'):
            if n in keep:
                e = keep[n] * (ks if 'Rim' in n else ks * 0.5)
                SL.anim(bpy.data.objects[n].data, 'energy', 0, [K(1, 0.0), K(f0, 0.0, vel=0, out=0.5), K(f1, e, vel=0, inn=0.6)], deg=False)
    if stage_up:
        f0, f1, lv = stage_up
        for n in R6.STAGE_LIGHTS:
            if n in keep:
                e = keep[n] * lv.get(n, 0.0)
                SL.anim(bpy.data.objects[n].data, 'energy', 0, [K(1, 0.0), K(f0, 0.0, vel=0, out=0.55), K(f1, e, vel=0, inn=0.6)], deg=False)
    return r, d


SCAN_LOOK = dict(shadow_resolution_scale=1.0)
SCAN_NAMES = {('CTRL_Scan', '["m"]', 0): ('Scan slope (m per m)', '')}


@shot('A17-1', 'Scan Line, Settle', 'KX033', 'A17', 'Same scan down the machine; then the line slows on the floor and fades where it stops.')
def A17_1(M):
    m = [K(1, 0.0), K(8, 0.0, vel=0, out=0.25), K(50, 0.45, vel=0.0115, inn=0.25, out=0.3), K(74, 0.56, vel=0, inn=0.6)]
    e = [K(1, 0.0, out=0.3), K(10, 30000.0, vel=0, inn=0.3), K(50, 30000.0, vel=0, out=0.4), K(76, 0.0, vel=0, inn=0.55)]
    r, d = scan_rig(M, m, e, after=(58, 84, 0.7), soften=(58, 84, 0.6))
    return dict(what='The line scans down the excavator at an even speed as before, but when it reaches the floor it slows to a stop just in front of the machine and fades out there; the hard edge it leaves on the floor melts soft while rim light comes up.',
                recipe=['Scan driven by the slope of the light edge: Linear down the machine f8-f50, then eases to a stop on the floor by f74 (round 7 raced 2 m across the floor in 4 frames)',
                        'Line fades f50-f76; the key light\'s edge softens (0.03 -> 0.6 m source) f58-f84; rims and a little fill fade in f58-f84',
                        'Line and key cones narrowed with soft edges, so the line no longer streaks across the whole floor; camera as round 7, 35 mm'],
                look=dict(SCAN_LOOK), _names=SCAN_NAMES)


@shot('A17-2', 'Scan Line, Slow', 'KX033', 'A17', 'One slow scan over the whole shot, dimming as it goes, no floor travel.')
def A17_2(M):
    m = [K(1, 0.0), K(5, 0.0, vel=0, out=0.3), K(84, 0.55, vel=0, inn=0.45)]
    e = [K(1, 0.0, out=0.3), K(14, 30000.0, vel=0, inn=0.3, out=0.4), K(62, 21000.0, inn=0.4, out=0.4), K(88, 0.0, vel=0, inn=0.5)]
    r, d = scan_rig(M, m, e, after=(64, 90, 0.6), soften=(66, 90, 0.5))
    return dict(what='A calmer version: the line takes the whole shot to travel down the excavator, easing in at the top and easing to a stop at its feet, dimming a little as it goes and fading out as it lands.',
                recipe=['One S-shaped scan f5-f84 (slow at the top, slow at the bottom); the line ends at the front of the tracks',
                        'Line full at f14, 70 % by f62, out by f88; rims fade in f64-f90; key edge softens f66-f90', 'Camera as round 7, 35 mm'],
                look=dict(SCAN_LOOK), _names=SCAN_NAMES)


@shot('A17-3', 'Scan Line, Lights Up', 'KX033', 'A17', 'The scan hands over to the full studio light coming up.')
def A17_3(M):
    m = [K(1, 0.0), K(8, 0.0, vel=0, out=0.25), K(44, 0.44, vel=0.013, inn=0.25, out=0.3), K(66, 0.56, vel=0, inn=0.6)]
    e = [K(1, 0.0, out=0.3), K(10, 30000.0, vel=0, inn=0.3), K(46, 30000.0, vel=0, out=0.45), K(70, 0.0, vel=0, inn=0.55)]
    lv = dict(L_Key=0.55, L_Fill=0.45, L_Top=0.4, L_Rim_L=0.7, L_Rim_R=0.7)
    r, d = scan_rig(M, m, e, soften=(52, 80, 0.8), stage_up=(52, 84, lv))
    return dict(what='The scan reveals the excavator top to bottom, and as the line settles on the floor and fades, the whole studio light comes up smoothly, so it ends fully lit.',
                recipe=['Scan Linear down the machine f8-f44, eases to a stop on the floor by f66; line fades f46-f70',
                        'Key, fill, top and rims rise from black to about half power f52-f84 on one S; the scan light\'s hard edge softens over the same beat',
                        'Camera as round 7, 35 mm'],
                look=dict(SCAN_LOOK), _names=SCAN_NAMES)


# =============================================================================== A18b: no spheres, square lights
RUN_X = [-3.0, -1.8, -0.6, 0.6, 1.8, 3.0]


def runway_track(M, c0, c1, t0, t1, lens=24):
    r = SL.free_camera(M, lens=lens, target=tuple(t0))
    r.cam.parent = r.base
    p = R6.s_land()
    for i in range(3):
        SL.progress_driver(r.cam, 'location', i, LERP(c0[i], c1[i]), p)
        SL.progress_driver(r.target, 'location', i, LERP(t0[i], t1[i]), p)
    return r


def runway_finish(M):
    S = max(M.length, M.height * 1.6, 3.5)
    R7.lights_seq([('L_On_Top', M.to_world((0, 0, M.height + 1.6 * S)), M.to_world((0, 0, 0)), 0.3 * 520.0 * (2 * S / 9) ** 2, 1.6 * S, 'RECTANGLE', 50, False, (1, 1, 1)),
                   ('L_On_Key', M.to_world((5.5, 6.0, 6.5)), M.to_world((0, 0, 1.2)), 900.0, 3.0, 'DISK', 62, True, (1, 1, 1))])


def runway_stage():
    R6.dark_world()
    R6.stage_off()
    R5.floor_finish(roughness=0.7, specular=0.3)


def keyed_emission(mat, f_on, strength):
    em = next(n for n in mat.node_tree.nodes if n.type == 'EMISSION')
    em.inputs['Strength'].default_value = 0.0
    nt = mat.node_tree
    SL.anim(nt, f'nodes["{em.name}"].inputs[1].default_value', 0,
            [K(1, 0.0, interp='CONSTANT'), K(f_on, strength, interp='CONSTANT')], deg=False)


def square_panel(M, name, x, y, f_on, energy, size=0.32, tilt_to=None, glow=9.0):
    """A flush square floor light: a dark glass tile that lights up (Constant key) and a square area light just above it."""
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=M.to_world((x, y, 0.012)))
    o = bpy.context.active_object
    o.name = f'PROP_{name}'
    for c in list(o.users_collection):
        c.objects.unlink(o)
    SL.coll('STAGE_Props').objects.link(o)
    o.scale = (size, size, 0.024)
    o.rotation_euler = (0, 0, M.heading)
    m = bpy.data.materials.new(f'PROP_{name}_Mat')
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bs.inputs['Base Color'].default_value = (0.02, 0.02, 0.022, 1)
    bs.inputs['Roughness'].default_value = 0.25
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs['Color'].default_value = (1.0, 0.9, 0.78, 1)
    add = nt.nodes.new('ShaderNodeAddShader')
    nt.links.new(bs.outputs[0], add.inputs[0])
    nt.links.new(em.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out.inputs['Surface'])
    o.data.materials.append(m)
    o.visible_shadow = False
    keyed_emission(m, f_on, glow)
    at = tilt_to if tilt_to is not None else (x, y, 3.0)
    L = SL.area_light(f'L_{name}', M.to_world((x, y, 0.03)), M.to_world(at), 0.0, size * 0.92, shape='SQUARE', color=(1.0, 0.88, 0.72))
    SL.anim(L.data, 'energy', 0, [K(1, 0.0, interp='CONSTANT'), K(f_on, energy, interp='CONSTANT')], deg=False)
    return L


@shot('A18b-1', 'Lights On, Runway, Light Only', 'KX033', 'A18b', 'No fixtures: just the light itself.')
def A18b_1(M):
    runway_stage()
    for i, x in enumerate(RUN_X):
        f_on = 8 + i * 6
        for side, y in (('L', 2.0), ('R', -2.0)):
            L = R7.point_light(f'L_Run{side}{i}', (x, y, 0.12), None, 0.0, radius=0.1, color=(1.0, 0.86, 0.7))
            L.location = M.to_world((x, y, 0.12))
            SL.anim(L.data, 'energy', 0, [K(1, 0.0, interp='CONSTANT'), K(f_on, 140.0, interp='CONSTANT')], deg=False)
    runway_finish(M)
    runway_track(M, Vector((-6.5, 5.6, 0.9)), Vector((4.5, 5.0, 1.5)), Vector((-2.0, 0, 1.0)), Vector((0.6, 0, 1.2)))
    return dict(what='The runway with no visible lamps: pools of warm light pop onto the floor in pairs along both sides, rear to front, then the top light and key switch on.',
                recipe=['Twelve small warm point lights 12 cm off the floor, 2 m either side, on in pairs every 6 frames from f8 (Constant keys); no bulb meshes',
                        'Top light at f50, key at f62 with a flicker', 'Camera trucks 11 m along the side on one Progress curve, as round 7; 24 mm'])


@shot('A18b-2', 'Lights On, Runway, Square Panels', 'KX033', 'A18b', 'Square floor panels that light up and uplight the machine.')
def A18b_2(M):
    runway_stage()
    for i, x in enumerate(RUN_X):
        f_on = 8 + i * 6
        for side, y in (('L', 2.0), ('R', -2.0)):
            square_panel(M, f'Run{side}{i}', x, y, f_on, 90.0, tilt_to=(x, y * 0.35, 2.2))
    runway_finish(M)
    runway_track(M, Vector((-6.5, 5.6, 0.9)), Vector((4.5, 5.0, 1.5)), Vector((-2.0, 0, 1.0)), Vector((0.6, 0, 1.2)))
    return dict(what='Square glass panels set flush in the floor light up in pairs, rear to front, each washing the excavator\'s side with warm light from below; then the top light and key come on.',
                recipe=['Twelve 32 cm square floor panels 2 m either side: the glass glows and a square light just above it tips toward the machine; on every 6 frames from f8',
                        'Top light at f50, key at f62 with a flicker', 'Camera trucks 11 m along the side, as round 7; 24 mm'])


@shot('A18b-3', 'Lights On, Runway, Crane', 'KX033', 'A18b', 'Square panels, and the camera cranes up so the runway reads from above.')
def A18b_3(M):
    runway_stage()
    for i, x in enumerate(RUN_X):
        f_on = 8 + i * 6
        for side, y in (('L', 2.0), ('R', -2.0)):
            square_panel(M, f'Run{side}{i}', x, y, f_on, 90.0, tilt_to=(x, y * 0.35, 2.2))
    runway_finish(M)
    runway_track(M, Vector((-7.0, 3.6, 0.6)), Vector((6.0, 4.2, 4.6)), Vector((-2.5, 0, 0.5)), Vector((0.2, 0, 0.6)))
    return dict(what='The square-panel runway seen from a crane: the camera starts low behind the excavator and rises up and over the front corner as the panels light up, so the two lines of light read as a runway pattern.',
                recipe=['Same panels and timing as A18b-2', 'Camera from 0.6 m behind the machine to 4.6 m up off the front corner, aim sliding forward, one Progress curve',
                        '24 mm'])


# =============================================================================== A18d: flicker out before black
def orbit_lights(M, a0, a1, height, angles, ends, first_flicker=True, every_flicker=False, lens=35):
    """Lights at `angles` switch on as the camera passes; ends[i] = list of (frame, multiplier) Constant keys after that."""
    R6.dark_world()
    R6.stage_off()
    t = (0.1, 0, 0.6)
    lo, hi = min(a0, a1), max(a0, a1)
    d = SL.fit_orbit(M, lens, [lo + (hi - lo) * k / 10 for k in range(11)], height, t, fill=0.78)
    p = SL.progress([K(1, 0.0, vout=0.6 * AVG, out=0.3), K(90, 1.0, vin=0.5 * AVG, inn=0.3)])
    out = []
    for i, az in enumerate(angles):
        q = (az - a0) / (a1 - a0)
        f_on = next(f for f in range(1, 91) if R7.prog_value(p, f) >= q)
        a = math.radians(az)
        L = SL.area_light(f'L_Orb{i + 1}', M.to_world((5.0 * math.cos(a), 5.0 * math.sin(a), 2.6)), M.to_world((0, 0, 0.6)), 900.0, 2.2, shape='DISK')
        e = 900.0
        ks = [K(1, 0.0, interp='CONSTANT'), K(f_on, e, interp='CONSTANT')]
        if (i == 0 and first_flicker) or every_flicker:
            ks += [K(f_on + 1, e * 0.12, interp='CONSTANT'), K(f_on + 2, e * 0.8, interp='CONSTANT'), K(f_on + 3, e * 0.2, interp='CONSTANT'),
                   K(f_on + 4, e, interp='CONSTANT')]
        ks += [K(f, e * m, interp='CONSTANT') for f, m in ends[i]]
        SL.anim(L.data, 'energy', 0, ks, deg=False)
        out.append((L, f_on))
    r = SL.orbit_rig(M, az=a0, dist=d, height=height, target=t, lens=lens)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(a0, a1, rad=True), p)
    SL.progress_driver(r.mover, 'location', 2, f'{height} + 0.6 * sin(p * pi)', p)
    return r, out


ALL_OUT = [(74, 0.25), (75, 1.0), (78, 0.08), (79, 0.85), (80, 0.0), (82, 0.6), (83, 0.0), (85, 0.3), (86, 0.0)]


@shot('A18d-1', 'Lights On, Orbit, Flicker Out', 'SCL1000', 'A18d', 'All four on by f63, then they flicker out together and it ends black.')
def A18d_1(M):
    r, ls = orbit_lights(M, 0.0, 300.0, 1.4, [25.0, 85.0, 145.0, 205.0], [ALL_OUT] * 4)
    fs = ', '.join(f'f{f}' for _, f in ls)
    return dict(what='The circling camera switches each light on as it passes, so the loader lights up side by side; then all four flicker together like a failing circuit and die, and the last frames are black, ready to loop.',
                recipe=[f'Four soft lights at 25, 85, 145 and 205 deg come on as the camera passes ({fs}); the first flickers on',
                        'f74-f86: all four flicker together (dip, back, off, half, off, a last glow) and go out; black from f86',
                        'Orbit 0 -> 300 deg near Linear, height 1.4 -> 2.0 -> 1.4 m on the same curve; 35 mm'])


@shot('A18d-2', 'Lights On, Orbit, One by One', 'SCL1000', 'A18d', 'Each light flickers on as you pass, then they flicker out one by one.')
def A18d_2(M):
    outs = [[(66, 0.2), (67, 0.9), (68, 0.0), (69, 0.4), (70, 0.0)], [(71, 0.25), (72, 1.0), (73, 0.0), (74, 0.5), (75, 0.0)],
            [(76, 0.2), (77, 0.85), (78, 0.0), (79, 0.35), (80, 0.0)], [(82, 0.3), (83, 1.0), (84, 0.0), (85, 0.6), (86, 0.1), (87, 0.0)]]
    r, ls = orbit_lights(M, 0.0, 300.0, 1.4, [25.0, 85.0, 145.0, 205.0], outs, every_flicker=True)
    return dict(what='Each light flickers on as the camera passes it; at the end they flicker out in the same order, one after another, so the loader goes dark side by side and the shot ends black.',
                recipe=['Four lights at 25, 85, 145 and 205 deg, each flickers on as the camera passes', 'They flicker out in order: f66, f71, f76, f82; black from f87',
                        'Orbit 0 -> 300 deg near Linear; 35 mm'])


@shot('A18d-3', 'Lights On, Orbit, Brownout', 'SCL1000', 'A18d', 'Other direction, higher; the power sags, surges and dies.')
def A18d_3(M):
    brown = [(70, 0.45), (71, 0.3), (72, 0.5), (73, 0.25), (74, 0.4), (75, 0.2), (76, 0.35), (77, 0.15), (78, 0.3), (79, 1.25), (80, 1.1),
             (81, 0.0), (82, 0.7), (83, 0.0), (84, 0.25), (85, 0.0)]
    r, ls = orbit_lights(M, 0.0, -300.0, 2.2, [-25.0, -85.0, -145.0, -205.0], [brown] * 4)
    return dict(what='Circling the other way from higher up, the lights switch on as the camera passes; then the power sags into a shaky brownout, surges back for a beat, and cuts out with two last flashes.',
                recipe=['Lights at -25, -85, -145 and -205 deg (the other side first), on as the camera passes',
                        'f70-f78 all four sag to 15-50 % with a shaky flicker, surge to 125 % at f79, out at f81 with flashes at f82 and f84; black from f85',
                        'Orbit 0 -> -300 deg, height 2.2 -> 2.8 -> 2.2 m; 35 mm'])


# =============================================================================== A19: less bounce on the first miss
def searchlight(M, ykeys, xkeys, cam_from=24):
    R7.search_stage()
    S, aim, base = R7.search_beam(M, 'L_Search', (7.0, 9.0, 10.0), ykeys, xkeys)
    t = (0, 0, 1.3)
    d = SL.fit_distance(M, 28, 22.0, 1.6, t, fill=0.66)
    r = SL.orbit_rig(M, az=22.0, dist=d, height=1.6, target=t, lens=28)
    p = PR.progress('landing', 1, cam_from, 90)
    SL.progress_driver(r.mover, 'location', 0, LOG(d, d * 0.86), p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(22.0, 28.0, rad=True), p)
    return r


BEAM_NAMES = {('CTRL_L_SearchAim', 'location', 1): ('Beam Y (left)', 'm'), ('CTRL_L_SearchAim', 'location', 0): ('Beam X (fwd)', 'm')}


@shot('A19-1', 'Searchlight, Small Miss', 'KX033', 'A19', 'The beam runs past by 45 cm instead of 1.3 m and comes back once, slowly.')
def A19_1(M):
    searchlight(M, [K(1, 9.0, vout=-0.45, out=0.4), K(20, -0.45, vel=0, inn=0.42, out=0.5), K(31, 0.0, vel=0, inn=0.55)],
                [K(1, -2.5, out=0.4), K(20, 0.15, vel=0, inn=0.42, out=0.5), K(31, 0.0, vel=0, inn=0.55)])
    return dict(what='The beam whips in across the floor, runs just past the excavator, eases back once and locks on by f31; the camera eases in after it lands.',
                recipe=['Overshoot 0.45 m at f20 (round 7: 1.3 m, then a second bounce); one slow return, locked at f31',
                        'Spotlight 22 deg high above the front-left, thin haze', 'Camera pushes 14 % and drifts 6 deg on Landing 1 from f24; 28 mm'],
                look=dict(R7.HAZE), _names=BEAM_NAMES)


@shot('A19-2', 'Searchlight, Clean Landing', 'KX033', 'A19', 'No miss at all: the beam brakes onto the machine.')
def A19_2(M):
    searchlight(M, [K(1, 9.0, vout=-0.5, out=0.33), K(24, 0.0, vel=0, inn=0.72)],
                [K(1, -2.5, vout=0.14, out=0.33), K(24, 0.0, vel=0, inn=0.72)], cam_from=22)
    return dict(what='The beam sweeps in fast and brakes smoothly onto the excavator with no overshoot, locked by f24, and the camera starts easing in as it lands.',
                recipe=['One move for the aim point: 10 m in, fast at first, a long soft stop on the machine at f24',
                        'Spotlight 22 deg high, thin haze', 'Camera pushes 14 % and drifts 6 deg on Landing 1 from f22; 28 mm'],
                look=dict(R7.HAZE), _names=BEAM_NAMES)


@shot('A19-3', 'Searchlight, Drift Past', 'KX033', 'A19', 'A soft drift past and a slow ease back, no rebound.')
def A19_3(M):
    searchlight(M, [K(1, 9.0, vout=-0.4, out=0.4), K(22, -0.8, vel=0, inn=0.45, out=0.6), K(38, 0.0, vel=0, inn=0.6)],
                [K(1, -2.5, out=0.4), K(22, 0.25, vel=0, inn=0.45, out=0.6), K(38, 0.0, vel=0, inn=0.6)], cam_from=28)
    return dict(what='The beam slows as it crosses the excavator, drifts 80 cm past, and eases back onto it over two thirds of a second, like an operator correcting, then locks on.',
                recipe=['Overshoot 0.8 m at f22, a slow return (half the round-7 speed), locked at f38 with no rebound',
                        'Spotlight 22 deg high, thin haze', 'Camera pushes 14 % and drifts 6 deg on Landing 1 from f28; 28 mm'],
                look=dict(R7.HAZE), _names=BEAM_NAMES)


@shot('A19b-1', 'Twin Searchlights, Drifting Camera', 'KX033', 'A19b', 'The camera drifts from frame 1 and builds into the push.')
def A19b_1(M):
    R7.search_stage()
    S1, a1, base = R7.search_beam(M, 'L_SearchL', (6.0, 9.5, 10.0),
                                  [K(1, 8.5, vout=-0.3, out=0.4), K(24, -1.8, vel=0, inn=0.4, out=0.45), K(31, 0.2, vel=0, inn=0.5, out=0.5), K(37, 0.0, vel=0, inn=0.5)],
                                  [K(1, 3.0, out=0.4), K(24, -0.6, inn=0.4, out=0.5), K(37, 0.0, inn=0.5)], energy=30000.0, size=20.0)
    R7.search_beam(M, 'L_SearchR', (6.0, -9.5, 10.0),
                   [K(1, -8.5, vout=0.3, out=0.4), K(24, 1.8, vel=0, inn=0.4, out=0.45), K(31, -0.2, vel=0, inn=0.5, out=0.5), K(37, 0.0, vel=0, inn=0.5)],
                   [K(1, -3.0, out=0.4), K(24, 0.6, inn=0.4, out=0.5), K(37, 0.0, inn=0.5)], energy=30000.0, size=20.0, base=base)
    t = (0, 0, 1.3)
    az0, az1 = 6.0, 18.0
    d = SL.fit_distance(M, 28, az0, 1.6, t, fill=0.66)
    r = SL.orbit_rig(M, az=az0, dist=d, height=1.6, target=t, lens=28)
    p = SL.progress([K(1, 0.0, vout=0.3 * AVG, out=0.65), K(90, 1.0, vin=0.3 * AVG, inn=0.4)])
    SL.progress_driver(r.mover, 'location', 0, LOG(d, d * 0.82), p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(az0, az1, rad=True), p)
    return dict(what='The same two beams crossing and locking on, but the camera is never still: it drifts slowly from frame 1 and builds smoothly into the push as the beams land.',
                recipe=['Beams as round 7: cross at f24, lock at f37', 'Camera on one smooth curve from frame 1: 30 % of average speed at the start, peak about f57, 30 % at the end',
                        'Push 18 % (ratio space) and orbit 6 -> 18 deg; thin haze; 28 mm'],
                look=dict(R7.HAZE))


@shot('A19c-1', 'Searchlight Hunt, Smooth', 'KX033', 'A19c', 'The beam circles in instead of bouncing back and forth.')
def A19c_1(M):
    R7.search_stage()
    ys = [K(1, 7.5, vout=-0.55, out=0.35), K(17, -2.4, vel=0, inn=0.4, out=0.4), K(31, 1.7, vel=0, inn=0.4, out=0.4), K(44, -0.5, vel=0, inn=0.4, out=0.45), K(53, 0.0, vel=0, inn=0.55)]
    xs = [K(1, -3.0, vout=0.3, out=0.35), K(10, 1.4, vel=0, inn=0.4, out=0.4), K(24, -1.6, vel=0, inn=0.4, out=0.4), K(38, 0.9, vel=0, inn=0.4, out=0.4), K(53, 0.0, vel=0, inn=0.55)]
    R7.search_beam(M, 'L_Search', (7.0, 9.0, 10.0), ys, xs)
    t = (0, 0, 1.3)
    d = SL.fit_distance(M, 28, 22, 1.6, t, fill=0.62)
    r = SL.orbit_rig(M, az=22, dist=d, height=1.6, target=t, lens=28)
    p = SL.progress([K(1, 0.0), K(50, 0.0, vel=0, out=0.25), K(63, 1.0, vel=0.004, inn=0.55, out=0.3), K(90, 1.06, vin=0.001, inn=0.6)])
    SL.progress_driver(r.mover, 'location', 0, LOG(d, d * 0.68), p)
    SL.progress_driver(r.mover, 'location', 2, LERP(1.6, 1.25), p)
    return dict(what='The beam hunts in a loose spiral that tightens onto the excavator, never stopping dead on a miss, and locks on at f53; the camera rushes in as it locks.',
                recipe=['Misses of 2.4, 1.7 and 0.5 m (round 7: 4.5, 3.5 and 2 m); the side-to-side and front-to-back turns are offset, so the spot keeps moving in curves instead of bouncing',
                        'Locks at f53 with no overshoot', 'Camera holds wide until f50, then rushes in 32 % and keeps creeping; thin haze; 28 mm'],
                look=dict(R7.HAZE), _names=BEAM_NAMES)


# =============================================================================== A24: no jitter at the end
def slingshot(M, orbit, dist, height, bank, lens=28):
    t = (0, 0, tz(M))
    r = SL.orbit_rig(M, az=orbit[0].v, dist=dist[0].v, height=height[0].v, target=t, lens=lens, shake=True)
    SL.anim(r.orbit, 'rotation_euler', 2, orbit)
    SL.anim(r.mover, 'location', 0, dist, deg=False)
    SL.anim(r.mover, 'location', 2, height, deg=False)
    SL.anim(r.cam, 'rotation_euler', 2, bank)
    return r


@shot('A24-1', 'Slingshot Orbit, One Settle', 'KX033', 'A24', 'Same slingshot; one small overshoot and a long soft settle instead of three.')
def A24_1(M):
    r = slingshot(M, [K(1, 120, vout=-0.12, out=0.4), K(30, 108, vel=0, inn=0.5, out=0.35), K(57, 334.5, vel=0, inn=0.3, out=0.4), K(90, 330.0, vin=-0.015, inn=0.6)],
                  [K(1, 9.0, vout=0.03, out=0.4), K(30, 10.6, vel=0, inn=0.5, out=0.35), K(57, 6.1, vel=0, inn=0.3, out=0.4), K(90, 6.35, vin=0.002, inn=0.6)],
                  [K(1, 1.6), K(30, 2.1, vel=0, inn=0.5, out=0.35), K(57, 1.1, vel=0, inn=0.3, out=0.4), K(90, 1.3, inn=0.6)],
                  [K(30, 0.0, vel=0, out=0.5), K(44, -18.0, vel=0, inn=0.5, out=0.5), K(60, 0.0, vel=0, inn=0.5)])
    return dict(what='The slingshot you liked, with the end cleaned up: after the 226 deg whip it runs 4.5 deg past the hero angle and settles back in one slow, continuous ease, no stop-start.',
                recipe=['Wind-up f1-f30 as round 7; slingshot f30-f57 (peak about 300 deg/s) while closing to 6.1 m and banking 18 deg',
                        'Round 7 settled with three stops (336 -> 327 -> 330.8 -> 330, every 10 frames): that was the jitter. Now one overshoot of 4.5 deg and a 33-frame drift back that never stops',
                        'Distance and height breathe back on the same beat; 28 mm'],
                _names={(r.cam.name, 'rotation_euler', 2): ('Bank', 'deg')})


@shot('A24-2', 'Slingshot Orbit, Clean Landing', 'KX033', 'A24', 'No overshoot: it brakes straight into a slow drift.')
def A24_2(M):
    r = slingshot(M, [K(1, 120, vout=-0.12, out=0.4), K(30, 108, vel=0, inn=0.5, out=0.42), K(58, 328, vel=1.2, inn=0.42, out=0.12), K(90, 334, vin=0.05, inn=0.6)],
                  [K(1, 9.0, vout=0.03, out=0.4), K(30, 10.6, vel=0, inn=0.5, out=0.42), K(58, 6.2, vel=-0.012, inn=0.42, out=0.12), K(90, 6.0, vin=-0.001, inn=0.6)],
                  [K(1, 1.6), K(30, 2.1, vel=0, inn=0.5, out=0.42), K(58, 1.15, vel=-0.003, inn=0.42, out=0.12), K(90, 1.1, inn=0.6)],
                  [K(30, 0.0, vel=0, out=0.5), K(44, -18.0, vel=0, inn=0.5, out=0.5), K(62, 0.0, vel=0, inn=0.5)])
    return dict(what='The slingshot without any overshoot: the whip brakes hard but smoothly onto the front three-quarter and carries on as a slow drift to the last frame.',
                recipe=['Wind-up as round 7; slingshot 220 deg f30-f58 (peak about 310 deg/s)', 'Brakes from about 30 deg/s at f58 to 1 deg/s, always moving forward, 334 deg at f90',
                        'Closing to 6 m and banking 18 deg through the whip; 28 mm'],
                _names={(r.cam.name, 'rotation_euler', 2): ('Bank', 'deg')})


@shot('A24-3', 'Slingshot Orbit, Reverse', 'KX033', 'A24', 'Winds up the other way and slingshots round the other side.')
def A24_3(M):
    r = slingshot(M, [K(1, 230, vout=0.15, out=0.4), K(30, 250, vel=0, inn=0.5, out=0.33), K(58, -34, vel=0, inn=0.3, out=0.4), K(90, -30, vin=0.015, inn=0.6)],
                  [K(1, 9.0, vout=0.04, out=0.4), K(30, 11.2, vel=0, inn=0.5, out=0.33), K(58, 5.8, vel=0, inn=0.3, out=0.4), K(90, 6.1, vin=0.002, inn=0.6)],
                  [K(1, 1.6), K(30, 2.4, vel=0, inn=0.5, out=0.33), K(58, 1.0, vel=0, inn=0.3, out=0.4), K(90, 1.25, inn=0.6)],
                  [K(30, 0.0, vel=0, out=0.5), K(45, 20.0, vel=0, inn=0.5, out=0.5), K(62, 0.0, vel=0, inn=0.5)])
    return dict(what='Mirror of the slingshot: it winds up the other way from the rear right, then whips 284 deg clockwise round the far side and lands on the same front three-quarter with one soft settle.',
                recipe=['Wind-up 230 -> 250 deg while pulling out to 11.2 m and rising to 2.4 m', 'Slingshot f30-f58 to -34 deg (peak about 355 deg/s), closing to 5.8 m, banking 20 deg the other way',
                        'One 4 deg overshoot and a slow drift back to -30 (= 330) deg; 28 mm'],
                _names={(r.cam.name, 'rotation_euler', 2): ('Bank', 'deg')})


# =============================================================================== A25: not so slow at the end
def fpv_dive(M, pkeys, orbit, end_bank=0.0):
    t = (0.3, 0, 1.0)
    d0, d1 = 26.0, 6.5
    r = SL.orbit_rig(M, az=orbit[0], dist=d0, target=t, lens=20, elev=86, shake=True)
    p = SL.progress(pkeys)
    SL.progress_driver(r.mover, 'location', 0, f'-{LOG(d0, d1)}', p)
    SL.progress_driver(r.elev, 'rotation_euler', 1, LERP(86.0, 9.0, rad=True), p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(orbit[0], orbit[1], rad=True), p)
    sgn = 1.0 if orbit[1] < orbit[0] else -1.0
    SL.anim(r.cam, 'rotation_euler', 2, [K(1, 0.0, vel=0, out=0.5), K(40, 28.0 * sgn, vel=0, inn=0.5, out=0.5), K(84, end_bank * sgn, vel=0, inn=0.5)])
    return r


@shot('A25-1', 'FPV Dive, Keeps Moving', 'JLG450AJ', 'A25', 'Same dive; ends at 40 % of average speed instead of 11 %.')
def A25_1(M):
    r = fpv_dive(M, [K(1, 0.0, vout=0.006, out=0.45), K(38, 0.58, vel=0.017, inn=0.3, out=0.25), K(90, 1.0, vin=0.0045, inn=0.45)], (200.0, 330.0))
    return dict(what='The drone dive you liked with more life at the end: it still dives from 26 m and pulls out low into the banking curve, but it is still flying at the end instead of crawling.',
                recipe=['Progress peaks about f29 (1.8x average) as before, then slows smoothly to 40 % of average on the last frame (round 7: 11 %)',
                        'Arc rig: elevation 86 -> 9 deg, distance 26 -> 6.5 m (ratio space), orbit 200 -> 330 deg, all on that one curve', 'Bank 28 deg through the pull-out; 20 mm'],
                _names={(r.cam.name, 'rotation_euler', 2): ('Bank', 'deg')})


@shot('A25-2', 'FPV Dive, Flying Exit', 'JLG450AJ', 'A25', 'Ends at two thirds of average speed, still banked a little.')
def A25_2(M):
    r = fpv_dive(M, [K(1, 0.0, vout=0.006, out=0.5), K(36, 0.5, vel=0.016, inn=0.25, out=0.2), K(90, 1.0, vin=0.0075, inn=0.45)], (200.0, 340.0), end_bank=8.0)
    return dict(what='The dive that never really lands: after the pull-out it carries on round the front at two thirds of its average speed, still banked a little, as if it flies on past the cut.',
                recipe=['Progress peaks about f29, then eases only to 67 % of average speed on the last frame', 'Orbit 200 -> 340 deg (10 deg further), elevation 86 -> 9 deg, distance 26 -> 6.5 m',
                        'Bank 28 deg at the pull-out, still 8 deg at the end; 20 mm'],
                _names={(r.cam.name, 'rotation_euler', 2): ('Bank', 'deg')})


@shot('A25-3', 'FPV Dive, Other Side', 'JLG450AJ', 'A25', 'Mirrored path onto the other front corner, ends at half speed.')
def A25_3(M):
    r = fpv_dive(M, [K(1, 0.0, vout=0.006, out=0.5), K(36, 0.5, vel=0.018, inn=0.35, out=0.3), K(90, 1.0, vin=0.0058, inn=0.45)], (160.0, 30.0))
    return dict(what='The dive mirrored: it drops from above the other rear corner and pulls out banking the other way, landing on the front-left three-quarter at about half its average speed.',
                recipe=['Orbit 160 -> 30 deg (round 7: 200 -> 330), elevation 86 -> 9 deg, distance 26 -> 6.5 m, one curve', 'Ends at 52 % of average speed',
                        'Bank 28 deg the other way through the pull-out; 20 mm'],
                _names={(r.cam.name, 'rotation_euler', 2): ('Bank', 'deg')})


# =============================================================================== A26: fast start, slow end
def spiral(M, pkeys, a0, a1, h1=1.0):
    t = (0.1, 0, 0.6)
    r = SL.orbit_rig(M, az=a0, dist=18.0, height=6.0, target=t, lens=35)
    p = SL.progress(pkeys)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(a0, a1, rad=True), p)
    SL.progress_driver(r.mover, 'location', 0, LOG(18.0, 4.2), p)
    SL.progress_driver(r.mover, 'location', 2, LERP(6.0, h1), p)
    return r


@shot('A26-1', 'Spiral Rush, Early Peak', 'SCL1000', 'A26', 'Fastest at f30 instead of f45, then a long slow-down.')
def A26_1(M):
    spiral(M, [K(1, 0.0, vout=0.5 * AVG, out=0.35), K(90, 1.0, vin=0.1 * AVG, inn=0.62)], -60.0, 300.0)
    return dict(what='The spiral with its speed moved forward: already moving on frame 1, fastest a third of the way in, then a long, even slow-down into the low three-quarter.',
                recipe=['One curve: starts at half average speed, peaks at 1.8x about f30 (round 7: f45), slows the whole second half to 10 % at the end',
                        'Orbit -60 -> 300 deg, distance 18 -> 4.2 m (ratio space), height 6 -> 1 m; 35 mm'])


@shot('A26-2', 'Spiral Rush, Glide', 'SCL1000', 'A26', 'Starts at full speed on frame 1 and slows all the way.')
def A26_2(M):
    spiral(M, [K(1, 0.0, vout=1.8 * AVG, out=0.3), K(90, 1.0, vin=0.08 * AVG, inn=0.62)], -60.0, 300.0)
    return dict(what='Cuts in mid-rush: the spiral is already whirling at full speed on frame 1 and decelerates the whole way down and in, slowest at the end.',
                recipe=['Starts at 1.8x average speed, peaks just after (2x about f14), then slows steadily to 8 % on the last frame',
                        'Orbit -60 -> 300 deg, distance 18 -> 4.2 m, height 6 -> 1 m; 35 mm'])


@shot('A26-3', 'Spiral Rush, Burst Reverse', 'SCL1000', 'A26', 'The strongest start, spiralling the other way.')
def A26_3(M):
    spiral(M, [K(1, 0.0, vout=2.6 * AVG, out=0.24), K(90, 1.0, vin=0.08 * AVG, inn=0.7)], 400.0, 40.0, h1=1.1)
    return dict(what='A burst: the spiral starts at its fastest, whirling clockwise round the loader, and spends the second half slowly settling onto the front-left three-quarter.',
                recipe=['Starts at 2.6x average speed and slows the whole way to 8 %', 'Orbit 400 -> 40 deg (clockwise, the other way round), distance 18 -> 4.2 m, height 6 -> 1.1 m',
                        '35 mm'])


# =============================================================================== A27: faster, no end jitter, reverse
def rocket(M, pkeys, d0, d1, e0, e1, o0, o1, roll=None, roll_expr=None):
    t = (0, 0, 1.0)
    r = SL.orbit_rig(M, az=o0, dist=d0, target=t, lens=24, elev=e0, shake=True)
    p = SL.progress(pkeys)
    SL.progress_driver(r.mover, 'location', 0, f'-{LOG(d0, d1)}', p)
    SL.progress_driver(r.elev, 'rotation_euler', 1, LERP(e0, e1, rad=True), p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(o0, o1, rad=True), p)
    if roll:
        SL.anim(r.cam, 'rotation_euler', 2, roll)
    if roll_expr:
        SL.progress_driver(r.cam, 'rotation_euler', 2, roll_expr, p)
    return r


@shot('A27-1', 'Rocket Rise, Faster', 'KX033', 'A27', 'Up in about 30 frames instead of 44; no overshoot, so no jitter.')
def A27_1(M):
    r = rocket(M, [K(1, 0.0), K(5, 0.0, vel=0, out=0.4), K(31, 0.92, vel=0.011, inn=0.5, out=0.1), K(90, 1.0, vin=0.0004, inn=0.7)],
               4.5, 16.0, 4.0, 88.0, 30.0, 95.0, roll=[K(1, 0.0, interp='LINEAR'), K(90, 45.0)])
    return dict(what='Lifts off sooner and faster: a beat at ground level, then it rockets up and tips to look straight down in just over a second, and floats to a stop with the frame still turning.',
                recipe=['Progress holds to f5, peaks at 5x average speed about f17, 90 % done by f29 (round 7: f37), then eases off smoothly to a crawl',
                        'Round 7 ran 6 % past the top and came back, and the elevation was capped with a hard limit, which made the jolt near the end. Now it never overshoots and tops out at 88 deg',
                        'Distance 4.5 -> 16 m (ratio space), orbit 30 -> 95 deg; Linear roll 0 -> 45 deg; 24 mm'],
                _names={(r.cam.name, 'rotation_euler', 2): ('Roll', 'deg')})


@shot('A27-2', 'Rocket Rise, Spin Up', 'KX033', 'A27', 'Even faster and higher, the roll spins up with the rise.')
def A27_2(M):
    r = rocket(M, [K(1, 0.0), K(4, 0.0, vel=0, out=0.4), K(28, 0.95, vel=0.008, inn=0.5, out=0.1), K(90, 1.0, vin=0.0004, inn=0.5)],
               4.5, 20.0, 4.0, 88.0, 30.0, 120.0, roll_expr='radians(80.0 * p)')
    return dict(what='The hardest launch: it rockets up to 20 m in under a second, spinning 80 deg as it goes, and hangs above the excavator looking straight down.',
                recipe=['Progress holds to f4, peaks at 6x average about f15, 95 % done by f28, then a long smooth crawl', 'Roll rides the same curve (80 deg x progress), so the spin starts and stops with the climb',
                        'Distance 4.5 -> 20 m, elevation 4 -> 88 deg, orbit 30 -> 120 deg; 24 mm'],
                _names={(r.cam.name, 'rotation_euler', 2): ('Roll', 'deg')})


@shot('A27-3', 'Rocket Drop', 'KX033', 'A27', 'The reverse: drops from straight above to ground level.')
def A27_3(M):
    r = rocket(M, [K(1, 0.0, vout=0.5 * AVG, out=0.35), K(90, 1.0, vin=0.1 * AVG, inn=0.62)],
               16.0, 4.5, 88.0, 5.0, 95.0, 30.0, roll_expr='radians(40.0 * (1.0 - p))')
    return dict(what='Rocket Rise in reverse: it starts high, looking straight down and turned 40 deg, then drops out of the sky and swings down to ground level beside the excavator, unwinding level as it lands.',
                recipe=['Already moving on frame 1, fastest about f30, then a long landing to 10 % of average speed', 'Distance 16 -> 4.5 m (ratio space), elevation 88 -> 5 deg, orbit 95 -> 30 deg, one curve',
                        'Roll 40 -> 0 deg on the same curve; 24 mm'],
                _names={(r.cam.name, 'rotation_euler', 2): ('Roll', 'deg')})


# =============================================================================== A28: more natural crash zooms
def tripod_shake(r, level, seed, bursts=()):
    """Handheld on a tripod rig plus short bursts (frame0, frame1, level) where the operator jolts the camera."""
    nzs = {0: [], 1: [], 2: []}
    for idx, axis in ((0, 'tilt'), (1, 'roll'), (2, 'pan')):
        for k, (sc, st) in enumerate(SL.SHAKE_LAYERS[axis]):
            nzs[idx].append(dict(scale=sc, strength=st * level, phase=round(1.3 + seed * 7.31 + idx * 3.07 + k * 1.91, 3),
                                 offset=round(seed * 11.0 + idx * 5.0 + k * 2.0, 2), depth=2 if k == 0 else 0, roughness=0.55))
        for b, (f0, f1, lv) in enumerate(bursts):
            nzs[idx].append(dict(scale=2.5, strength=(0.3 if axis != 'roll' else 0.15) * lv, phase=round(4.1 + b * 2.3 + idx * 1.7, 3),
                                 offset=round(b * 9.0 + idx * 4.0, 2), depth=1, roughness=0.6, range=(f0, f1), blend_io=(1, f1 - f0 - 1)))
    for idx in (0, 1, 2):
        base = math.degrees(r.cam.rotation_euler[idx])
        SL.anim(r.cam, 'rotation_euler', idx, [K(1, base)], deg=True, noise=nzs[idx])


def aim_angles(M, pos, h0, aim):
    q = M.P(aim) if isinstance(aim, str) else Vector(aim)
    psi, tl = SL.heading_to(pos, tuple(q))
    return psi - h0, tl


def crash_rig(M, pos=(11.0, 5.0, 1.6)):
    r = SL.tripod_rig(M, pos, look_at=(0.3, 0, 1.0), lens=24)
    return r, pos


@shot('A28-1', 'Crash Zooms, Natural', 'JLG450AJ', 'A28', 'Same beats, operated like a person: zooms overshoot and correct, pans lag, holds drift.')
def A28_1(M):
    r, pos = crash_rig(M)
    A = lambda aim: aim_angles(M, pos, r.heading, aim)
    pw, tw = A((0.3, 0, 1.0)); pc, tc = A('console'); ph, th = A('hood'); pj, tj = A('jib')
    pan = [K(1, pw - 0.5, vel=0.05), K(9, pw, vel=0.05, out=0.3), K(13, pc + 0.6, vel=0, inn=0.35, out=0.4), K(18, pc, vel=0, inn=0.5, out=0.5),
           K(30, pc + 0.15, vel=0, inn=0.5, out=0.25), K(36, ph - 0.45, vel=0, inn=0.3, out=0.4), K(44, ph, vel=0, inn=0.5, out=0.5),
           K(58, ph - 0.12, vel=0, inn=0.5, out=0.3), K(64, pj + 0.5, vel=0, inn=0.35, out=0.4), K(70, pj, vel=0, inn=0.5, out=0.5),
           K(78, pj + 0.1, vel=0, inn=0.5, out=0.3), K(84, pw - 0.35, vel=0, inn=0.35, out=0.4), K(90, pw, vin=0.02, inn=0.5)]
    tilt = [K(1, tw, vel=0), K(9, tw, vel=0, out=0.3), K(13, tc + 0.3, vel=0, inn=0.35, out=0.4), K(18, tc, vel=0, inn=0.5, out=0.5),
            K(30, tc - 0.05, vel=0, inn=0.5, out=0.25), K(36, th + 0.2, vel=0, inn=0.3, out=0.4), K(44, th, vel=0, inn=0.5, out=0.5),
            K(58, th, vel=0, inn=0.5, out=0.3), K(64, tj - 0.25, vel=0, inn=0.35, out=0.4), K(70, tj, vel=0, inn=0.5, out=0.5),
            K(78, tj, vel=0, inn=0.5, out=0.3), K(84, tw + 0.2, vel=0, inn=0.35, out=0.4), K(90, tw, vel=0, inn=0.5)]
    lens = [K(1, 24.0, vel=0), K(9, 24.0, vel=0, out=0.45), K(13, 142.0, vel=0, inn=0.2, out=0.4), K(17, 135.0, vel=0, inn=0.5, out=0.5),
            K(30, 139.0, vel=0, inn=0.5, out=0.3), K(35, 45.0, vel=0, inn=0.25, out=0.3), K(37, 45.0, vel=0, out=0.45), K(41, 124.0, vel=0, inn=0.2, out=0.4),
            K(45, 120.0, vel=0, inn=0.5, out=0.5), K(58, 124.0, vel=0, inn=0.5, out=0.3), K(61, 80.0, vel=0, inn=0.3, out=0.35), K(65, 103.0, vel=0, inn=0.3, out=0.4),
            K(68, 100.0, vel=0, inn=0.5, out=0.5), K(78, 103.0, vel=0, inn=0.5, out=0.45), K(84, 22.0, vel=0, inn=0.2, out=0.4), K(88, 24.0, vel=0, inn=0.5)]
    SL.anim(r.head, 'rotation_euler', 2, pan)
    SL.anim(r.head, 'rotation_euler', 0, tilt)
    SL.anim(r.cam.data, 'lens', 0, lens)
    tripod_shake(r, 0.7, 2.2, bursts=[(12, 20, 2.2), (40, 48, 2.0), (83, 90, 1.8)])
    return dict(what='The same crash zooms, operated like a person would: each slam runs a little past and corrects, the frame lands slightly off and is nudged back, and the holds creep in instead of freezing.',
                recipe=['Zoom slams 24 -> 142 -> 135 mm (overshoot and correct over 4 frames); out to 45 mm and back in to 124 -> 120 on the hood; to the jib via 80 mm; out to 22 -> 24 mm',
                        'Pan and tilt land 0.3-0.6 deg off and correct after the zoom lands; the holds creep (zoom +3 %, pan drifting) instead of stopping dead',
                        'Handheld 0.7 with a short jolt on each slam (f12, f40, f83); tripod 12 m off the front-left corner'])


@shot('A28-2', 'Crash Zooms, Documentary', 'JLG450AJ', 'A28', 'Fewer, slower beats: two crash zooms with long creeping holds, a calm pull out.')
def A28_2(M):
    r, pos = crash_rig(M)
    A = lambda aim: aim_angles(M, pos, r.heading, aim)
    pw, tw = A((0.3, 0, 1.0)); pp, tp = A('platform'); pr_, tr_ = A('wheels')
    pan = [K(1, pw, vel=0.03), K(10, pw + 0.2, vel=0, out=0.3), K(15, pp + 0.5, vel=0, inn=0.35, out=0.4), K(20, pp, vel=0, inn=0.5, out=0.5),
           K(44, pp - 0.3, vel=0, inn=0.6, out=0.3), K(50, pr_ - 0.6, vel=0, inn=0.3, out=0.4), K(55, pr_, vel=0, inn=0.5, out=0.5),
           K(70, pr_ + 0.25, vel=0, inn=0.5, out=0.5), K(84, pw, vel=0, inn=0.55, out=0.5), K(90, pw + 0.05, vin=0.01, inn=0.5)]
    tilt = [K(1, tw, vel=0), K(10, tw, vel=0, out=0.3), K(15, tp + 0.3, vel=0, inn=0.35, out=0.4), K(20, tp, vel=0, inn=0.5, out=0.5),
            K(44, tp + 0.15, vel=0, inn=0.6, out=0.3), K(50, tr_ - 0.3, vel=0, inn=0.3, out=0.4), K(55, tr_, vel=0, inn=0.5, out=0.5),
            K(70, tr_, vel=0, inn=0.5, out=0.5), K(84, tw, vel=0, inn=0.55, out=0.5), K(90, tw, vel=0, inn=0.5)]
    lens = [K(1, 24.0, vel=0.12), K(10, 26.0, vel=0.2, out=0.4), K(15, 128.0, vel=0, inn=0.2, out=0.4), K(19, 120.0, vel=0, inn=0.5, out=0.5),
            K(44, 132.0, vel=0, inn=0.6, out=0.3), K(47, 60.0, vel=0, inn=0.3, out=0.3), K(51, 92.0, vel=0, inn=0.25, out=0.4), K(55, 86.0, vel=0, inn=0.5, out=0.5),
            K(70, 92.0, vel=0, inn=0.5, out=0.45), K(84, 23.0, vel=0, inn=0.5, out=0.4), K(88, 24.0, vel=0, inn=0.5)]
    SL.anim(r.head, 'rotation_euler', 2, pan)
    SL.anim(r.head, 'rotation_euler', 0, tilt)
    SL.anim(r.cam.data, 'lens', 0, lens)
    tripod_shake(r, 0.8, 4.4, bursts=[(14, 22, 2.0), (50, 57, 1.6)])
    return dict(what='A documentary operator: one crash zoom onto the platform and a long hold that keeps creeping in, a quick whip-and-zoom to the wheels, another creeping hold, then a calm zoom back out to wide.',
                recipe=['Wide creeping in (24 -> 26 mm), crash to 128 -> 120 mm on the platform at f15, creep to 132 mm over 24 frames',
                        'Whip to the wheels through 60 mm, land 92 -> 86 mm, creep to 92; ease back out to 23 -> 24 mm f70-f88 (not a crash)', 'Handheld 0.8 with jolts on the two slams'])


@shot('A28-3', 'Crash Zooms, Whip Zoom', 'JLG450AJ', 'A28', 'The zoom changes happen inside fast whip pans, so you land already tight.')
def A28_3(M):
    r, pos = crash_rig(M)
    A = lambda aim: aim_angles(M, pos, r.heading, aim)
    pw, tw = A((0.3, 0, 1.0)); pc, tc = A('console'); ph, th = A('hood'); pj, tj = A('jib')
    pan = [K(1, pw, vel=0), K(6, pw - 0.6, vel=0, inn=0.5, out=0.25), K(12, pc + 0.7, vel=0, inn=0.25, out=0.4), K(16, pc, vel=0, inn=0.5, out=0.5),
           K(26, pc + 0.2, vel=0, inn=0.5, out=0.25), K(32, ph - 0.6, vel=0, inn=0.25, out=0.4), K(36, ph, vel=0, inn=0.5, out=0.5),
           K(46, ph - 0.15, vel=0, inn=0.5, out=0.25), K(52, pj + 0.5, vel=0, inn=0.25, out=0.4), K(56, pj, vel=0, inn=0.5, out=0.5),
           K(68, pj + 0.15, vel=0, inn=0.5, out=0.25), K(76, pw - 0.5, vel=0, inn=0.25, out=0.4), K(81, pw, vel=0, inn=0.5, out=0.5), K(90, pw + 0.3, vin=0.02, inn=0.5)]
    tilt = [K(1, tw, vel=0), K(6, tw, vel=0, out=0.25), K(12, tc + 0.35, vel=0, inn=0.25, out=0.4), K(16, tc, vel=0, inn=0.5, out=0.5),
            K(26, tc, vel=0, inn=0.5, out=0.25), K(32, th - 0.3, vel=0, inn=0.25, out=0.4), K(36, th, vel=0, inn=0.5, out=0.5),
            K(46, th, vel=0, inn=0.5, out=0.25), K(52, tj + 0.3, vel=0, inn=0.25, out=0.4), K(56, tj, vel=0, inn=0.5, out=0.5),
            K(68, tj, vel=0, inn=0.5, out=0.25), K(76, tw - 0.2, vel=0, inn=0.25, out=0.4), K(81, tw, vel=0, inn=0.5, out=0.5), K(90, tw, vel=0, inn=0.5)]
    lens = [K(1, 24.0, vel=0), K(6, 24.0, vel=0, out=0.3), K(12, 130.0, vel=0, inn=0.3, out=0.5), K(26, 134.0, vel=0, inn=0.5, out=0.3),
            K(32, 92.0, vel=0, inn=0.3, out=0.5), K(46, 95.0, vel=0, inn=0.5, out=0.3), K(52, 150.0, vel=0, inn=0.3, out=0.5), K(68, 155.0, vel=0, inn=0.5, out=0.3),
            K(76, 24.0, vel=0, inn=0.3, out=0.5), K(90, 25.0, vel=0, inn=0.5)]
    SL.anim(r.head, 'rotation_euler', 2, pan)
    SL.anim(r.head, 'rotation_euler', 0, tilt)
    SL.anim(r.cam.data, 'lens', 0, lens)
    tripod_shake(r, 0.75, 6.6, bursts=[(11, 19, 1.8), (31, 39, 1.6), (51, 59, 1.8), (75, 83, 1.6)])
    return dict(what='Whip zooms: every change of framing is one fast whip pan with the zoom moving inside it, so the motion blur hides the zoom and each part arrives already tight, with a small overshoot and settle.',
                recipe=['Console at 130 mm (f12), hood at 92 mm (f32), jib at 150 mm (f52), back to 24 mm (f76): each in a 6-frame whip with a short wind-up the other way',
                        'Each landing overshoots 0.5-0.7 deg and settles in 4 frames; holds creep +3 %', 'Handheld 0.75 with a jolt on each landing'])


# =============================================================================== A30: no harsh jitter after the pass
def spline_move_fn(obj, cam_pts, p_obj, tgt, tgt_fn, f0=1, f1=90):
    """Like shots_r7.spline_move, but the aim is a function of the progress fraction (smooth by construction)."""
    cam_pts = [Vector(q) for q in cam_pts]
    n = len(cam_pts)
    us = [i * (n - 1) / 4000.0 for i in range(4001)]
    ps = [R7.catmull(cam_pts, u) for u in us]
    s = [0.0]
    for a, b in zip(ps, ps[1:]):
        s.append(s[-1] + (b - a).length)
    total = s[-1]
    keys = {0: [], 1: [], 2: []}
    tkeys = {0: [], 1: [], 2: []}
    j = 0
    for f in range(f0, f1 + 1):
        fr = max(0.0, min(1.0, R7.prog_value(p_obj, f)))
        target_s = fr * total
        while j < len(s) - 2 and s[j + 1] < target_s:
            j += 1
        while j > 0 and s[j] > target_s:
            j -= 1
        seg = s[j + 1] - s[j]
        w = 0.0 if seg < 1e-9 else (target_s - s[j]) / seg
        u = us[j] + (us[j + 1] - us[j]) * w
        q = R7.catmull(cam_pts, u)
        tq = tgt_fn(fr)
        for i in range(3):
            keys[i].append(K(f, q[i], interp='LINEAR'))
            tkeys[i].append(K(f, tq[i], interp='LINEAR'))
    for i in range(3):
        SL.anim(obj, 'location', i, keys[i], deg=False)
        SL.anim(tgt, 'location', i, tkeys[i], deg=False)
    return total


def sstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


@shot('A30-1', 'Close Pass, Smooth', 'SCL1000', 'A30', 'Same pass and curl, 30 cm wider, aim sliding to the bucket: the view turns at half the speed, in one smooth swing.')
def A30_1(M):
    r = SL.free_camera(M, lens=16, target=(0.0, 0, 0.55))
    r.cam.parent = r.base
    lat = 1.35
    cam_pts = [(-7.0, 2.7, 2.4), (-3.2, lat + 0.35, 1.1), (-1.4, lat, 0.75), (1.2, lat, 0.7), (3.8, 1.2, 1.0), (5.2, -1.0, 1.3), (4.2, -3.2, 1.5)]
    p = SL.progress([K(1, 0.0, vout=AVG, out=0.3), K(40, 0.5, vel=1.4 * AVG, inn=0.35, out=0.35), K(90, 1.0, vin=0.3 * AVG, inn=0.55)])
    total = spline_move_fn(r.cam, cam_pts, p, r.target, lambda fr: (1.4 * sstep(0.25, 0.65, fr), 0.0, 0.55))
    return dict(what='The FPV pass skimming the loader\'s side, curling round the front to look back, without the whip: the camera turns in one smooth swing that peaks and fades, instead of whipping, slowing and whipping again.',
                recipe=[f'Smooth path ({total:.0f} m), 0.85 m off the paint (round 7: 0.55 m); one Progress curve, fastest through the pass (about 6 m/s)',
                        'The aim slides from the loader\'s middle to just past the bucket as the camera passes, and stays there: the view turns at most about 190 deg/s (round 7: 336) and never speeds up again after the pass',
                        '16 mm'])


@shot('A30-2', 'Close Pass, Exit', 'SCL1000', 'A30', 'No curl: it shoots out past the front and slows, looking back.')
def A30_2(M):
    r = SL.free_camera(M, lens=16, target=(0.0, 0, 0.55))
    r.cam.parent = r.base
    lat = 1.45
    cam_pts = [(-7.4, 2.9, 2.3), (-3.4, lat + 0.4, 1.05), (-1.4, lat, 0.75), (1.2, lat, 0.7), (4.2, 1.9, 1.1), (7.8, 2.6, 1.5)]
    p = SL.progress([K(1, 0.0, vout=AVG, out=0.3), K(38, 0.5, vel=1.3 * AVG, inn=0.35, out=0.35), K(90, 1.0, vin=0.3 * AVG, inn=0.55)])
    total = spline_move_fn(r.cam, cam_pts, p, r.target, lambda fr: (1.2 * sstep(0.25, 0.65, fr), 0.0, 0.55))
    return dict(what='The same close pass along the side, but it shoots straight out past the bucket and slows down, turning to look back at the loader as it drifts away.',
                recipe=[f'Smooth path ({total:.0f} m), 0.95 m off the paint, no curl round the front', 'One swing of the view (about 180 deg/s at most) that fades out as the camera slows to 1.4 m/s',
                        '16 mm'])


# =============================================================================== A31: more push at the start
def impact(M, pkeys, f_hit, d0=18.0, d1=4.8, height=1.6, target=(0.3, 0, 1.6), lens=35, lens_expr=None, hit=5.5, fade=16, kick=2.5):
    r = SL.orbit_rig(M, az=24, dist=d0, height=height, target=target, lens=lens, shake=True)
    p = SL.progress(pkeys)
    SL.progress_driver(r.mover, 'location', 0, LOG(d0, d1), p)
    base = R7.shake_layers(0.8, seed=1.7)
    hits = R7.shake_layers(hit, seed=3.1, rng=(f_hit, f_hit + 20), blend_io=(0, fade), scale_k=0.25)
    for idx in (0, 1, 2):
        SL.anim(r.cam, 'rotation_euler', idx, [K(1, 0.0)], deg=True, noise=base[idx] + hits[idx])
    if lens_expr:
        SL.progress_driver(r.cam.data, 'lens', None, lens_expr, p)
    else:
        SL.anim(r.cam.data, 'lens', 0, [K(1, lens), K(f_hit, lens, vel=0, out=0.3), K(f_hit + 2, lens - kick, vel=0, inn=0.4, out=0.4), K(f_hit + 10, lens, vel=0, inn=0.5)])
    return r


@shot('A31-1', 'Impact Push, Moving Start', 'KX033', 'A31', 'Already charging on frame 1 and accelerating to the hit at f44.')
def A31_1(M):
    impact(M, [K(1, 0.0, vout=0.008, out=0.3), K(44, 1.0, vin=0.072, vout=0.0006, inn=0.2, out=0.4), K(90, 1.025, vin=0.0006, inn=0.4)], 44)
    return dict(what='The charge starts already moving at a run and keeps accelerating all the way into the hit, so there is push from the first frame; then the same slam, impact shake and settle.',
                recipe=['About 5 m/s on frame 1 (round 7: standing start), accelerating to about 10 m/s at the hit, now at f44',
                        'Push 18 -> 4.8 m (ratio space), then a slow creep', 'Impact shake from f44 fading over 16 frames, 2.5 mm lens kick; light handheld throughout; 35 mm'])


@shot('A31-2', 'Impact Push, Two Stage', 'KX033', 'A31', 'A sharp first push, a beat, then the charge.')
def A31_2(M):
    impact(M, [K(1, 0.0, vout=0.03, out=0.35), K(14, 0.2, vel=0.004, inn=0.45, out=0.45), K(46, 1.0, vin=0.065, vout=0.0006, inn=0.2, out=0.4), K(90, 1.025, vin=0.0006, inn=0.4)], 46)
    return dict(what='Push, beat, charge: a sharp shove forward on the first frames that checks itself, a half-second beat, then the full charge into the hit.',
                recipe=['First push to 12 m/s in 3 frames, eases to a near stop by f13 (a fifth of the way in)', 'Charge from f16 to the hit at f46 (about 10 m/s)',
                        'Same impact shake and lens kick; 35 mm'])


@shot('A31-3', 'Impact Push, Low Zoom', 'KX033', 'A31', 'Lower, pushing and zooming in together, a harder hit.')
def A31_3(M):
    impact(M, [K(1, 0.0, vout=0.0097, out=0.3), K(42, 1.0, vin=0.089, vout=0.0006, inn=0.2, out=0.4), K(90, 1.03, vin=0.0006, inn=0.4)], 42,
           d0=16.0, d1=4.8, height=1.0, target=(0.3, 0, 1.5), lens=28, lens_expr='28.0 + 7.0 * p', hit=6.5, fade=20)
    return dict(what='From low down, the camera charges and zooms in at the same time (28 -> 35 mm), so the excavator grows even faster, and the hit lands harder and shakes longer.',
                recipe=['Moving from frame 1 (about 4.5 m/s) and accelerating to about 10 m/s at the hit, now f42', 'Camera 1.0 m up; push 16 -> 4.8 m with the lens 28 -> 35 mm on the same curve',
                        'Impact shake 6.5 fading over 20 frames; light handheld throughout'])


ORDER = ['A9b-1', 'A9b-2', 'A9b-3', 'A10b-1', 'A10b-2', 'A10b-3', 'A10c-1', 'A10c-2', 'A10d-1', 'A10d-2', 'A10d-3',
         'A12d-1', 'A12d-2', 'A12d-3', 'A13c-1', 'A13c-2', 'A13c-3', 'A17-1', 'A17-2', 'A17-3',
         'A18b-1', 'A18b-2', 'A18b-3', 'A18d-1', 'A18d-2', 'A18d-3', 'A19-1', 'A19-2', 'A19-3', 'A19b-1', 'A19c-1',
         'A24-1', 'A24-2', 'A24-3', 'A25-1', 'A25-2', 'A25-3', 'A26-1', 'A26-2', 'A26-3', 'A27-1', 'A27-2', 'A27-3',
         'A28-1', 'A28-2', 'A28-3', 'A30-1', 'A30-2', 'A31-1', 'A31-2', 'A31-3']
assert sorted(ORDER) == sorted(SHOTS), set(ORDER) ^ set(SHOTS)
