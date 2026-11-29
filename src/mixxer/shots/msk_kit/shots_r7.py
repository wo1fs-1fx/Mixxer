"""
shots_r7.py - round 7 of Machine Shot Lab.

Your round-6 notes: A11b-d, A12c, A13, A16, A16b-d, A18 and A23 kept; A20 and A22 dropped. Edits: A9b front-loaded,
A10b without the focus hunt, A10c/A10d with less starting blur (A10c with more camera movement), A12b without the black
line (plus three more versions), A12d with a light that travels, A13b without the disc, A13c with a dolly zoom, A17
rebuilt, A19 snapping on sooner (plus two versions), A21 with less blur, A18 in three more versions. New: eight
high-motion shots, A24-A31.
"""
import math
from mathutils import Vector
import bpy
from . import shotlab as SL
from . import presets as PR
from .shotlab import K, LOG, LERP
from . import shots_r5 as R5
from . import shots_r6 as R6

ROUND = 7
SHOTS = {}
tz = R6.tz


def shot(sid, title, machine, family='A', res=(1280, 720), group=None, panel=None, props=(), mb_pos='CENTER', was=None, status='new'):
    def deco(fn):
        SHOTS[sid] = dict(id=sid, fn=fn, title=title, machine=machine, family=family, res=res, group=group,
                          panel=panel, props=props, mb_pos=mb_pos, was=was, status=status)
        return fn
    return deco


def point_light(name, pos_local, parent, energy, radius=0.4, color=(1.0, 0.82, 0.62)):
    ld = bpy.data.lights.new(name, 'POINT')
    ld.energy = energy
    ld.shadow_soft_size = radius
    ld.color = color
    o = bpy.data.objects.new(name, ld)
    SL.coll('STAGE').objects.link(o)
    o.parent = parent
    o.location = pos_local
    return o


def prog_value(p_obj, f):
    return SL.fcurves_of(p_obj)[0].evaluate(f)


def catmull(pts, u):
    n = len(pts)
    i = max(0, min(int(math.floor(u)), n - 2))
    t = u - i
    p0, p1, p2, p3 = pts[max(i - 1, 0)], pts[i], pts[i + 1], pts[min(i + 2, n - 1)]
    t2, t3 = t * t, t * t * t
    return 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)


def spline_move(obj, cam_pts, p_obj, tgt=None, tgt_pts=None, f0=1, f1=90):
    """Key obj (and tgt) every frame along Catmull-Rom splines; p_obj's 0..1 curve is distance travelled along the camera path."""
    cam_pts = [Vector(q) for q in cam_pts]
    n = len(cam_pts)
    us = [i * (n - 1) / 2000.0 for i in range(2001)]
    ps = [catmull(cam_pts, u) for u in us]
    s = [0.0]
    for a, b in zip(ps, ps[1:]):
        s.append(s[-1] + (b - a).length)
    total = s[-1]
    keys = {0: [], 1: [], 2: []}
    tkeys = {0: [], 1: [], 2: []}
    j = 0
    for f in range(f0, f1 + 1):
        target_s = max(0.0, min(1.0, prog_value(p_obj, f))) * total
        while j < len(s) - 2 and s[j + 1] < target_s:
            j += 1
        while j > 0 and s[j] > target_s:
            j -= 1
        seg = s[j + 1] - s[j]
        w = 0.0 if seg < 1e-9 else (target_s - s[j]) / seg
        u = us[j] + (us[j + 1] - us[j]) * w
        q = catmull(cam_pts, u)
        for i in range(3):
            keys[i].append(K(f, q[i], interp='LINEAR'))
        if tgt is not None:
            tq = catmull([Vector(v) for v in tgt_pts], u)
            for i in range(3):
                tkeys[i].append(K(f, tq[i], interp='LINEAR'))
    for i in range(3):
        SL.anim(obj, 'location', i, keys[i], deg=False)
        if tgt is not None:
            SL.anim(tgt, 'location', i, tkeys[i], deg=False)
    return total


def shake_layers(level, seed=0.0, rng=None, blend_io=(0, 0), scale_k=1.0):
    """Noise dicts per camera axis (orbit rig with shake=True: 0 tilt, 1 pan, 2 roll)."""
    out = {}
    for idx, axis in ((0, 'tilt'), (1, 'pan'), (2, 'roll')):
        layers = SL.SHAKE_LAYERS[axis]
        nz = []
        for k, (sc, st) in enumerate(layers):
            d = dict(scale=sc * scale_k, strength=st * level, phase=round(1.3 + seed * 7.31 + idx * 3.07 + k * 1.91, 3),
                     offset=round(seed * 11.0 + idx * 5.0 + k * 2.0, 2), depth=2 if k == 0 else 0, roughness=0.55)
            if rng:
                d['range'] = rng
                d['blend_io'] = blend_io
            nz.append(d)
        out[idx] = nz
    return out


# =============================================================================== A9b front-loaded
@shot('A9b', 'Barrel Roll', 'KX033', was='A9b r6', status='tweak')
def A9b(M):
    t = (0, 0, tz(M))
    a0, a1 = 160.0, 30.0
    d = SL.fit_orbit(M, 28, range(30, 161, 10), 2.0, t, fill=0.72)
    r = SL.orbit_rig(M, az=a0, dist=d, height=3.2, target=t, lens=28, shake=True)
    avg = (a1 - a0) / 89.0
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, a0, vout=2.4 * avg, out=0.25), K(90, a1, vin=0.15 * avg, inn=0.65)])
    SL.anim(r.mover, 'location', 2, [K(1, 3.2, vout=-0.08, out=0.3), K(28, 1.3, vel=0, inn=0.5, out=0.5), K(90, 2.0, inn=0.6)], deg=False)
    SL.anim(r.cam, 'rotation_euler', 2, [K(5, 0.0, vel=0, out=0.5), K(47, 360.0, vel=0, inn=0.5)])
    return dict(what='The barrel roll moved to the front: the camera bursts in already moving fast, rolls a full turn while it dips, then eases into a slow pan on the front three-quarter.',
                recipe=['Orbit 160 -> 30 deg, front-loaded: 2.4x average speed on frame 1, slowing the whole way to a slow pan (15 % on the last frame)',
                        'Roll 0 -> 360 deg between f5 and f47 (peak about 410 deg/s at f26); height 3.2 -> 1.3 m by f28, then up to 2.0 m',
                        'The roll is on the camera only, so the excavator stays centred', '28 mm'],
                _names={(r.cam.name, 'rotation_euler', 2): ('Roll', 'deg')})


# =============================================================================== A10b-d focus tweaks
@shot('A10b', 'Focus Snap', 'KX033', was='A10b r6', status='tweak')
def A10b(M):
    keys = [K(1, 0.0), K(26, 0.0, vel=0, out=0.45), K(34, 1.0, vel=0, inn=0.6)]
    r, d, focus = R6.focus_reveal(M, az=-38.0, height=0.55, target=(0.2, 0, 1.15), lens=85, fstop=1.4, near=1.0, f_fill=0.78,
                                  az_drift=34.0, focus_keys=keys)
    return dict(what='Low and fast: a blurred excavator from near the floor snaps cleanly into focus in eight frames and stays sharp while the camera keeps sliding round.',
                recipe=['85 mm f/1.4, camera 0.55 m up, orbit -38 -> -4 deg Linear',
                        f'Focus 1 m (blurred) until f26, then snaps to {focus:.1f} m by f34 and lands flat: no hunt, so the blur never comes back'],
                look=dict(bokeh_max_size=140.0))


@shot('A10c', 'Focus Drift', 'JLG450AJ', was='A10c r6', status='tweak')
def A10c(M):
    t = (0.6, 0, 0.9)
    lens = 85
    a0, a1, h0, h1 = 28.0, 72.0, 6.5, 2.0
    d = SL.fit_orbit(M, lens, [a0, (a0 + a1) / 2, a1], 4.0, t, fill=0.8)
    r = SL.orbit_rig(M, az=a0, dist=d, height=h0, target=t, lens=lens)
    p = PR.progress('landing', 1)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(a0, a1, rad=True), p)
    SL.progress_driver(r.mover, 'location', 2, LERP(h0, h1), p)
    near = 3.5
    SL.use_dof(r, fstop=1.8, distance=near)
    expr = (f'1.0 / ((1.0 - pow(p, 1.5)) * {1 / near:.5f} + pow(p, 1.5) / sqrt({d * d:.4f} + pow({h0:.3f} + ({h1 - h0:.3f}) * p - {t[2]:.3f}, 2)))')
    SL.progress_driver(r.cam.data, 'dof.focus_distance', None, expr, p)
    return dict(what='Cranes down and round the lift from high above; it starts only softly out of focus and sharpens as the camera arrives, so the focus pull rides on the move.',
                recipe=[f'85 mm f/1.8; orbit {a0:.0f} -> {a1:.0f} deg and height {h0} -> {h1} m on one Landing 1 curve',
                        f'Focus starts at {near} m (soft, not a blur-out) and follows the move to the lift, landing as the move lands'],
                look=dict(bokeh_max_size=120.0))


@shot('A10d', 'Focus Push', 'KX033', was='A10d r6', status='tweak')
def A10d(M):
    bk = M.P('bucket')
    t = (bk.x, bk.y, bk.z + 0.25)
    d0, d1, h = 16.0, 7.0, 1.3
    near = 4.0
    r = SL.orbit_rig(M, az=42, dist=d0, height=h, target=t, lens=85, pivot=(bk.x, bk.y))
    p = PR.progress('landing', 1)
    SL.progress_driver(r.mover, 'location', 0, LOG(d0, d1), p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(42.0, 28.0, rad=True), p)
    SL.use_dof(r, fstop=1.4, distance=near)
    dz = h - t[2]
    expr = f'1.0 / ((1.0 - p * p) * {1 / near:.5f} + p * p / sqrt(pow({LOG(d0, d1)}, 2) + {dz * dz:.5f}))'
    SL.progress_driver(r.cam.data, 'dof.focus_distance', None, expr, p)
    return dict(what='Pushes in on the bucket and arm from a soft start; focus follows the push and lands sharp on the bucket exactly as the move lands.',
                recipe=[f'85 mm f/1.4, push {d0:.0f} -> {d1:.0f} m to the bucket in ratio space on Landing 1, orbiting 42 -> 28 deg on the same curve',
                        f'Focus starts at {near:.0f} m (round 6 started at 1 m, a much heavier blur) and is pulled toward the bucket as progress squared'],
                look=dict(bokeh_max_size=140.0))


# =============================================================================== A12b fixed + three more orbiting-light loops
def orbit_light_rig(M, az_cam=35.0, cam_h=0.6, lens=32, fill=0.84, fit_az=None):
    R6.stage_off()
    R5.floor_finish(roughness=0.85, specular=0.12)
    t = (0, 0, 1.2)
    d = SL.fit_orbit(M, lens, fit_az or [az_cam], cam_h, t, fill=fill)
    r = SL.orbit_rig(M, az=az_cam, dist=d, height=cam_h, target=t, lens=lens)
    spin = SL.empty('RIG_LightSpin', parent=r.base, size=0.8, kind='CIRCLE')
    return r, spin, d


def spin_loop(obj, degrees):
    SL.anim(obj, 'rotation_euler', 2, [K(1, 0.0, interp='LINEAR'), K(91, degrees)], cycles='REPEAT_OFFSET')


@shot('A12b', 'Rim Light Orbit Loop', 'KX033', was='A12b r6', status='tweak')
def A12b(M):
    az_cam = 35.0
    r, spin, d = orbit_light_rig(M, az_cam)
    a = math.radians(az_cam + 180)
    point_light('L_Orbit', (5.0 * math.cos(a), 5.0 * math.sin(a), 2.2), spin, 3000.0, radius=0.5)
    spin_loop(spin, 360.0)
    return dict(what='One warm light circles the excavator while the camera holds still: silhouette, side light, full front light, side light, silhouette. Frame 90 runs straight into frame 1.',
                recipe=['A warm point light (soft, 0.5 m) on a 5 m circle, 2.2 m up, instead of the strip light: it lights in every direction, so there is no hard edge across the floor (the black line)',
                        'Light rig turns 360 deg in 90 frames, Linear, Cycles with offset: seamless', 'Stage lights off, floor matte; camera locked at 0.6 m, 32 mm'],
                _names={('RIG_LightSpin', 'rotation_euler', 2): ('Light rig', 'deg')})


@shot('A12e', 'Twin Light Orbit Loop', 'KX033', was='A12b')
def A12e(M):
    az_cam = 35.0
    r, spin, d = orbit_light_rig(M, az_cam, cam_h=0.8)
    for i, (ang, col) in enumerate(((az_cam + 90, (1.0, 0.72, 0.45)), (az_cam - 90, (0.55, 0.75, 1.0)))):
        a = math.radians(ang)
        point_light(f'L_Orbit{i + 1}', (4.8 * math.cos(a), 4.8 * math.sin(a), 2.0), spin, 2600.0, radius=0.45, color=col)
    spin_loop(spin, 360.0)
    return dict(what='A warm light and a cool light chase each other round the excavator, half a turn apart: the warm and cool sides swap as they circle. Frame 90 runs straight into frame 1.',
                recipe=['Two point lights opposite each other, warm amber and cool blue, 4.8 m out and 2 m up', 'Rig turns 360 deg in 90 frames, Linear, Cycles: seamless',
                        'Stage lights off, floor matte; camera locked at 0.8 m, 32 mm'],
                _names={('RIG_LightSpin', 'rotation_euler', 2): ('Light rig', 'deg')})


@shot('A12f', 'Counter-Orbit Loop', 'KX033', was='A12b')
def A12f(M):
    az_cam = 35.0
    r, spin, d = orbit_light_rig(M, az_cam, cam_h=1.0, fill=0.8, fit_az=list(range(0, 360, 20)))
    a = math.radians(az_cam + 180)
    point_light('L_Orbit', (4.6 * math.cos(a), 4.6 * math.sin(a), 2.4), spin, 3000.0, radius=0.5)
    spin_loop(spin, -360.0)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, az_cam, interp='LINEAR'), K(91, az_cam + 360.0)], cycles='REPEAT_OFFSET')
    return dict(what='The camera circles the excavator one way while the light circles the other way: the light sweeps past the lens twice per loop, so the look changes fast. Frame 90 runs straight into frame 1.',
                recipe=['Camera orbit 360 deg in 90 frames, Linear; light rig 360 deg the other way; both Cycles with offset, so the loop is seamless',
                        'One warm point light 4.6 m out, 2.4 m up', 'Stage lights off, floor matte; camera 1.0 m up, 32 mm'],
                _names={('RIG_LightSpin', 'rotation_euler', 2): ('Light rig', 'deg')})


@shot('A12g', 'Sundial Loop', 'KX033', was='A12b')
def A12g(M):
    az_cam = 35.0
    R6.stage(Key=0.0, Top=0.0, Rim_L=0.0, Rim_R=0.0, Fill=0.05)
    R5.floor_finish(roughness=0.85, specular=0.12)
    t = (0, 0, 0.9)
    d = SL.fit_distance(M, 28, az_cam, 4.2, t, fill=0.62)
    r = SL.orbit_rig(M, az=az_cam, dist=d, height=4.2, target=t, lens=28)
    spin = SL.empty('RIG_LightSpin', parent=r.base, size=0.8, kind='CIRCLE')
    point_light('L_Orbit', (4.0, 0.0, 5.5), spin, 3600.0, radius=0.35, color=(1.0, 0.9, 0.78))
    spin_loop(spin, 360.0)
    return dict(what='Seen from above, a light circles high over the excavator like a fast sun: its shadow swings all the way round on the floor. Frame 90 runs straight into frame 1.',
                recipe=['One point light 5.5 m up on a 4 m circle (about 54 deg high), turning 360 deg in 90 frames, Linear, Cycles: seamless',
                        'Camera locked high (4.2 m) so the floor and the turning shadow fill the lower frame; 28 mm', 'Stage lights off except a 5 % fill, floor matte'],
                _names={('RIG_LightSpin', 'rotation_euler', 2): ('Light rig', 'deg')})



# =============================================================================== A12d travelling light
@shot('A12d', 'Rim Light Profile', 'JLG450AJ', was='A12d r6', status='tweak')
def A12d(M):
    R6.stage_off()
    R5.floor_finish(roughness=0.85, specular=0.12)
    t = (0, 0, 1.0)
    d = SL.fit_distance(M, 35, 90, 0.4, t, fill=0.84)
    r = SL.orbit_rig(M, az=90, dist=d, height=0.4, target=t, lens=35)
    p = R6.s_land()
    SL.progress_driver(r.cam, 'location', 1, LERP(-1.2, 1.2), p)
    SL.progress_driver(r.target, 'location', 0, LERP(0.6, -0.6), p)
    L = R6.rim_lights(M, r.base, 4.5, 0.3, [-90.0], size=(2.6, 0.35), energy=2400.0, spread=180.0, color=(1.0, 0.93, 0.85))[0]
    SL.progress_driver(L, 'location', 0, LERP(-6.0, 6.0), p)
    SL.progress_driver(L, 'location', 2, LERP(0.3, 3.0), p)
    return dict(what='The lift in side profile; a white strip light travels the whole length behind it, from the rear wheels to past the platform while it climbs, so the rim runs along the machine. The camera trucks the other way.',
                recipe=['Strip light 2.6 x 0.35 m, 4.5 m behind the far side, travels 12 m along the lift and climbs 0.3 -> 3.0 m',
                        'Camera 0.4 m up trucks 2.4 m the opposite way; light, camera and aim on one Progress curve (slow start, still moving at the end)',
                        'Stage lights off, floor matte, 35 mm'],
                _names={('L_Rim1', 'location', 0): ('Light X (along)', 'm'), ('L_Rim1', 'location', 2): ('Light height', 'm')})


# =============================================================================== A13b no disc, A13c dolly zoom
@shot('A13b', 'Shadow Reveal, High Light', 'JLG450AJ', was='A13b r6', status='tweak')
def A13b(M):
    r, near, far = R6.shadow_reveal(M, 4.6, 14.0, visible=False)
    return dict(what='The A13 reveal with the white light set higher: shorter, crisper shadows and nothing in the background, just the lift against black.',
                recipe=['White light 14 m behind and 4.6 m up (A13: 2.6 m); the glowing disc is gone', f'50 mm f/1.4, focus follows from the shadow ({near:.1f} m) to the lift ({far:.1f} m)',
                        'Same move as A13 (Landing 1)'])


@shot('A13c', 'Shadow Reveal, Spotlight', 'KX033', was='A13c r6', status='tweak')
def A13c(M):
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
    SL.use_dof(r, fstop=1.4, distance=2.0)
    expr = f'1.0 / ((1.0 - p) * 0.5 + p / sqrt(pow({LOG(d0, d1)}, 2) + 0.5625))'
    SL.progress_driver(r.cam.data, 'dof.focus_distance', None, expr, p)
    return dict(what='The spotlight version with a dolly zoom: the camera pushes up the shadow from the floor while the lens widens, so the excavator holds its size and the shadow and pool of light stretch out around it.',
                recipe=['White spotlight 9 m behind and 6 m up, very soft edge; background dark',
                        f'Push {d0} -> {d1} m in ratio space while the lens goes {l0:.0f} -> {l0 * d1 / d0:.0f} mm (lens = distance x {l0 / d0:.2f}): a dolly zoom, on one Landing 1 curve',
                        'f/1.4: focus 2 m (the shadow at your feet) -> the machine, on the same curve'])


# =============================================================================== A17 rebuilt
@shot('A17', 'Scan Line', 'KX033', was='A17 r6', status='tweak')
def A17(M):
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
    # the light now comes from the camera side (front-left, 3.2 m up), so the side you see is the side that lights up
    a = math.radians(55.0)
    lp = Vector((8.0 * math.cos(a), 8.0 * math.sin(a), 3.2))
    hd = Vector((-math.cos(a), -math.sin(a), 0.0))
    cpos = lp + hd * 3.4
    top0, top1 = 3.25, 1.25
    curtain = SL.empty('CTRL_Curtain', parent=r.base, loc=(cpos.x, cpos.y, top0), rot=(0, 0, a + math.pi / 2), size=0.4)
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
    zs = [K(1, top0), K(10, top0, vel=0, out=0.2, interp='LINEAR'), K(60, top1), K(64, -1.0)]
    SL.anim(curtain, 'location', 2, zs, deg=False)
    aim = SL.empty('CTRL_LightAim', parent=r.base, loc=(0, 0, 1.0), size=0.2)
    key = R6.spot('L_Curtain', M.to_world(lp), 4200.0, 44.0, blend=0.04, soft=0.03)
    SL.track_to(key, aim)
    scan = R6.spot('L_Scan', M.to_world(lp), 30000.0, 100.0, blend=0.02, soft=0.02, color=(0.85, 0.95, 1.0))
    scan.scale = (1.0, 0.02, 1.0)
    SL.track_to(scan, curtain)
    SL.anim(scan.data, 'energy', 0, [K(1, 0.0, out=0.3), K(10, 30000.0, inn=0.3), K(58, 30000.0, out=0.4), K(64, 0.0, inn=0.4)], deg=False)
    for n in ('L_Rim_L', 'L_Rim_R', 'L_Fill'):
        if n in keep:
            e = keep[n] * (0.7 if 'Rim' in n else 0.35)
            SL.anim(bpy.data.objects[n].data, 'energy', 0, [K(1, 0.0), K(62, 0.0, vel=0, out=0.4), K(80, e, vel=0, inn=0.6)], deg=False)
    return dict(what='Darkness, then a bright cool line of light scans down the excavator from above the cab to the floor; everything above the line stays lit, so it is revealed top to bottom, then rim light fades in to finish it.',
                recipe=['Reveal light now on the camera side (front-left, 3.2 m up) so the side you see lights up; a black card in front of it (hidden from the camera) drops f10-f60, Linear',
                        'The scan line is three times brighter and twice as thick, drawn by a flattened spotlight aimed at the card edge',
                        'Rim lights and a little fill fade in f62-f80; camera pushes 8 % and drifts 5 deg on one Landing 1 curve, 35 mm'],
                _names={('CTRL_Curtain', 'location', 2): ('Scan height (card edge)', 'm')})


# =============================================================================== A18 three more versions
def lights_seq(specs):
    """specs: (name, pos_world, aim_world, energy, size, shape, frame_on, flicker, color)"""
    out = []
    for name, pos, at, e, size, shape, f_on, flicker, col in specs:
        L = SL.area_light(name, pos, at, e, size, shape=shape, color=col)
        ks = [K(1, 0.0, interp='CONSTANT'), K(f_on, e, interp='CONSTANT')]
        if flicker:
            ks += [K(f_on + 1, e * 0.12, interp='CONSTANT'), K(f_on + 2, e * 0.8, interp='CONSTANT'), K(f_on + 3, e * 0.2, interp='CONSTANT'),
                   K(f_on + 4, e, interp='CONSTANT')]
        SL.anim(L.data, 'energy', 0, ks, deg=False)
        out.append(L)
    return out


@shot('A18b', 'Lights On, Runway', 'KX033', was='A18')
def A18b(M):
    R6.dark_world()
    R6.stage_off()
    R5.floor_finish(roughness=0.7, specular=0.3)
    xs = [-3.0, -1.8, -0.6, 0.6, 1.8, 3.0]
    fixture = R6.emission_material('PROP_RunwayGlow', 60.0, (1.0, 0.9, 0.75))
    for i, x in enumerate(xs):
        f_on = 8 + i * 6
        for side, y in (('L', 2.0), ('R', -2.0)):
            L = point_light(f'L_Run{side}{i}', (x, y, 0.12), None, 0.0, radius=0.06, color=(1.0, 0.86, 0.7))
            L.location = M.to_world((x, y, 0.12))
            SL.anim(L.data, 'energy', 0, [K(1, 0.0, interp='CONSTANT'), K(f_on, 140.0, interp='CONSTANT')], deg=False)
            bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=6, radius=0.05, location=M.to_world((x, y, 0.06)))
            o = bpy.context.active_object
            o.name = f'PROP_Runway{side}{i}'
            for c in list(o.users_collection):
                c.objects.unlink(o)
            SL.coll('STAGE_Props').objects.link(o)
            o.data.materials.append(fixture)
            o.visible_shadow = False
            SL.anim(o, 'scale', 0, [K(1, 0.0, interp='CONSTANT'), K(f_on, 1.0, interp='CONSTANT')], deg=False)
            SL.anim(o, 'scale', 1, [K(1, 0.0, interp='CONSTANT'), K(f_on, 1.0, interp='CONSTANT')], deg=False)
            SL.anim(o, 'scale', 2, [K(1, 0.0, interp='CONSTANT'), K(f_on, 1.0, interp='CONSTANT')], deg=False)
    S = max(M.length, M.height * 1.6, 3.5)
    lights_seq([('L_On_Top', M.to_world((0, 0, M.height + 1.6 * S)), M.to_world((0, 0, 0)), 0.3 * 520.0 * (2 * S / 9) ** 2, 1.6 * S, 'RECTANGLE', 50, False, (1, 1, 1)),
                ('L_On_Key', M.to_world((5.5, 6.0, 6.5)), M.to_world((0, 0, 1.2)), 900.0, 3.0, 'DISK', 62, True, (1, 1, 1))])
    r = SL.free_camera(M, lens=24, target=(-2.0, 0, 1.0))
    r.cam.parent = r.base
    p = R6.s_land()
    c0, c1 = Vector((-6.5, 5.6, 0.9)), Vector((4.5, 5.0, 1.5))
    t0, t1 = Vector((-2.0, 0, 1.0)), Vector((0.6, 0, 1.2))
    for i in range(3):
        SL.progress_driver(r.cam, 'location', i, LERP(c0[i], c1[i]), p)
        SL.progress_driver(r.target, 'location', i, LERP(t0[i], t1[i]), p)
    return dict(what='Small floor lights pop on in pairs along both sides of the excavator, rear to front, like a runway; the camera tracks alongside with the wave, then the top light and key switch on.',
                recipe=['Six pairs of small warm lamps (visible bulbs) 2 m either side, on every 6 frames from f8 to f38 (Constant keys)', 'Top light on at f50, key at f62 with a flicker',
                        'Camera trucks 11 m along the side, 0.9 -> 1.5 m up, aim sliding forward, one Progress curve; 24 mm'])


@shot('A18c', 'Lights On, Overhead Grid', 'JLG450AJ', was='A18')
def A18c(M):
    R6.dark_world()
    R6.stage_off()
    specs = []
    order = {(0, 0): 10, (1, 0): 22, (-1, 0): 22, (0, 1): 22, (0, -1): 22, (1, 1): 34, (-1, 1): 34, (1, -1): 34, (-1, -1): 34}
    for (i, j), f_on in order.items():
        pos = M.to_world((i * 2.6, j * 2.2, 6.2))
        specs.append((f'L_Grid{i + 1}{j + 1}', pos, M.to_world((i * 2.6, j * 2.2, 0.0)), 380.0, 1.8, 'RECTANGLE', f_on, (i, j) == (0, 0), (1, 1, 1)))
    specs.append(('L_On_RimL', M.to_world((-6.0, 5.0, 3.0)), M.to_world((0, 0, 1.2)), 1400.0, 2.0, 'DISK', 50, False, (0.85, 0.92, 1.0)))
    specs.append(('L_On_RimR', M.to_world((-6.0, -5.0, 3.0)), M.to_world((0, 0, 1.2)), 1400.0, 2.0, 'DISK', 56, False, (0.85, 0.92, 1.0)))
    lights_seq(specs)
    t = (0.3, 0, 0.9)
    l0 = 30
    k = max(R6.fit_arc(M, l0, az, el, t, fill=0.8) for az in (20, 50) for el in (80, 50, 18))
    r = SL.orbit_rig(M, az=20, dist=k, target=t, lens=l0, elev=80)
    p = R6.s_land()
    SL.progress_driver(r.elev, 'rotation_euler', 1, LERP(80.0, 16.0, rad=True), p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(20.0, 52.0, rad=True), p)
    return dict(what='A grid of overhead lights switches on from the centre outward while the camera cranes down from straight above to a low three-quarter, then two rims pop on behind.',
                recipe=['3 x 3 overhead panels 6.2 m up: centre on at f10 (flickers), the four sides at f22, the corners at f34; rims at f50 and f56',
                        'Camera swings from 80 to 16 deg above the floor and orbits 20 -> 52 deg on one Progress curve (slow start, still moving at the end); 30 mm'])


@shot('A18d', 'Lights On, Orbit', 'SCL1000', was='A18')
def A18d(M):
    R6.dark_world()
    R6.stage_off()
    t = (0.1, 0, 0.6)
    lens = 35
    a0, a1 = 0.0, 300.0
    d = SL.fit_orbit(M, lens, list(range(0, 301, 30)), 1.4, t, fill=0.78)
    p = SL.progress([K(1, 0.0, vout=0.6 / 89, out=0.3), K(90, 1.0, vin=0.5 / 89, inn=0.3)])
    specs = []
    for i, az in enumerate((45.0, 135.0, 225.0)):
        q = (az - a0) / (a1 - a0)
        f_on = next(f for f in range(1, 91) if R7_prog(p, f) >= q)
        a = math.radians(az)
        specs.append((f'L_Orb{i + 1}', M.to_world((5.0 * math.cos(a), 5.0 * math.sin(a), 2.6)), M.to_world((0, 0, 0.6)), 900.0, 2.2, 'DISK', f_on, i == 0, (1, 1, 1)))
    a = math.radians(315.0)
    specs.append(('L_Orb4', M.to_world((5.0 * math.cos(a), 5.0 * math.sin(a), 2.6)), M.to_world((0, 0, 0.6)), 900.0, 2.2, 'DISK', 84, False, (1, 1, 1)))
    lights_seq(specs)
    r = SL.orbit_rig(M, az=a0, dist=d, height=1.4, target=t, lens=lens)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(a0, a1, rad=True), p)
    SL.progress_driver(r.mover, 'location', 2, f'1.4 + 0.6 * sin(p * pi)', p)
    return dict(what='The camera sweeps 300 deg round the loader in the dark; as it passes each light, that light switches on behind it, so the loader lights up side by side as you circle it. The last one pops on at the end.',
                recipe=['Four soft lights at 45, 135, 225 and 315 deg, 5 m out; each turns on (Constant key) the frame the camera passes its angle; the first flickers',
                        'Orbit 0 -> 300 deg, near Linear (60 % speed at the ends), height bobbing 1.4 -> 2.0 -> 1.4 m on the same curve; 35 mm'])


def R7_prog(p_obj, f):
    return prog_value(p_obj, f)


# =============================================================================== A19 sooner + two versions
def search_beam(M, name, lp, ykeys, xkeys, energy=45000.0, size=22.0, base=None):
    S = R6.spot(name, M.to_world(lp), energy, size, blend=0.3, soft=0.15)
    base = base or SL.empty('RIG_SearchBase', loc=M.C, rot=(0, 0, M.heading), size=0.3)
    aim = SL.empty(f'CTRL_{name}Aim', parent=base, size=0.3)
    SL.track_to(S, aim)
    SL.anim(aim, 'location', 1, ykeys, deg=False)
    SL.anim(aim, 'location', 0, xkeys, deg=False)
    SL.anim(aim, 'location', 2, [K(1, 0.0)], deg=False)
    return S, aim, base


HAZE = dict(world_haze=0.012, volumetric_tile_size='2', volumetric_samples=128, taa_render_samples=64)


def search_stage():
    R6.stage_off()
    R6.dark_world()


def search_camera(M, az0=22.0, az1=28.0, push=0.86, lens=28):
    t = (0, 0, 1.3)
    d = SL.fit_distance(M, lens, az0, 1.6, t, fill=0.66)
    r = SL.orbit_rig(M, az=az0, dist=d, height=1.6, target=t, lens=lens)
    p = PR.progress('landing', 1, 24, 90)
    SL.progress_driver(r.mover, 'location', 0, LOG(d, d * push), p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(az0, az1, rad=True), p)
    return r


@shot('A19', 'Searchlight', 'KX033', was='A19 r6', status='tweak')
def A19(M):
    search_stage()
    S, aim, base = search_beam(M, 'L_Search', (7.0, 9.0, 10.0),
                               [K(1, 9.0, vout=-0.45, out=0.4), K(20, -1.3, vel=0, inn=0.4, out=0.45), K(27, 0.25, vel=0, inn=0.5, out=0.5), K(33, 0.0, vel=0, inn=0.5)],
                               [K(1, -2.5, out=0.4), K(20, 0.5, inn=0.4, out=0.5), K(33, 0.0, inn=0.5)])
    search_camera(M)
    return dict(what='The searchlight beam whips across the dark floor and lands on the excavator by frame 20, bounces once and locks on; then the camera eases in.',
                recipe=['Spotlight 22 deg high above the front-left, through thin haze', 'Aim point: 10 m across the floor to just past the machine by f20, back by f27, locked at f33 (round 6: f72)',
                        'Camera holds until the beam lands, then pushes 14 % and drifts 6 deg on Landing 1 (f24-f90); 28 mm'],
                look=dict(HAZE), _names={('CTRL_L_SearchAim', 'location', 1): ('Beam Y (left)', 'm')})


@shot('A19b', 'Twin Searchlights', 'KX033', was='A19')
def A19b(M):
    search_stage()
    S1, a1, base = search_beam(M, 'L_SearchL', (6.0, 9.5, 10.0),
                               [K(1, 8.5, vout=-0.3, out=0.4), K(24, -1.8, vel=0, inn=0.4, out=0.45), K(31, 0.2, vel=0, inn=0.5, out=0.5), K(37, 0.0, vel=0, inn=0.5)],
                               [K(1, 3.0, out=0.4), K(24, -0.6, inn=0.4, out=0.5), K(37, 0.0, inn=0.5)], energy=30000.0, size=20.0)
    S2, a2, _ = search_beam(M, 'L_SearchR', (6.0, -9.5, 10.0),
                            [K(1, -8.5, vout=0.3, out=0.4), K(24, 1.8, vel=0, inn=0.4, out=0.45), K(31, -0.2, vel=0, inn=0.5, out=0.5), K(37, 0.0, vel=0, inn=0.5)],
                            [K(1, -3.0, out=0.4), K(24, 0.6, inn=0.4, out=0.5), K(37, 0.0, inn=0.5)], energy=30000.0, size=20.0, base=base)
    search_camera(M, az0=10.0, az1=16.0)
    return dict(what='Two searchlights from opposite sides sweep in through the haze, cross each other over the excavator and lock onto it together, their pools merging into one.',
                recipe=['Two 20 deg spots high on the front-left and front-right', 'Aim points sweep 8.5 m in from each side, cross at f24, lock on at f37', 'Camera eases in 14 % after the lock (Landing 1); 28 mm'],
                look=dict(HAZE))


@shot('A19c', 'Searchlight Hunt', 'KX033', was='A19')
def A19c(M):
    search_stage()
    ys = [K(1, 7.5, out=0.4), K(14, -4.5, vel=0, inn=0.45, out=0.45), K(26, 3.5, vel=0, inn=0.45, out=0.45), K(40, -2.0, vel=0, inn=0.45, out=0.45),
          K(48, 0.4, vel=0, inn=0.45, out=0.5), K(53, 0.0, vel=0, inn=0.5)]
    xs = [K(1, -4.0, out=0.4), K(14, 3.0, vel=0, inn=0.45, out=0.45), K(26, -3.5, vel=0, inn=0.45, out=0.45), K(40, 2.2, vel=0, inn=0.45, out=0.45),
          K(48, -0.3, vel=0, inn=0.45, out=0.5), K(53, 0.0, vel=0, inn=0.5)]
    search_beam(M, 'L_Search', (7.0, 9.0, 10.0), ys, xs)
    t = (0, 0, 1.3)
    d = SL.fit_distance(M, 28, 22, 1.6, t, fill=0.62)
    r = SL.orbit_rig(M, az=22, dist=d, height=1.6, target=t, lens=28)
    p = SL.progress([K(1, 0.0), K(48, 0.0, vel=0, out=0.2), K(62, 1.0, vel=0.004, inn=0.55, out=0.3), K(90, 1.06, vin=0.001, inn=0.6)])
    SL.progress_driver(r.mover, 'location', 0, LOG(d, d * 0.68), p)
    SL.progress_driver(r.mover, 'location', 2, LERP(1.6, 1.25), p)
    return dict(what='The beam hunts back and forth across the dark floor, misses the excavator twice and finds it on the third pass; the moment it locks on, the camera rushes in.',
                recipe=['Aim point zigzags 10 m across the floor (turns at f14, f26, f40), locks on at f53', 'Camera holds wide until f48, then rushes in 32 % in 14 frames (ratio space) and keeps creeping in; 28 mm',
                        'Thin haze so the beam shows'],
                look=dict(HAZE))


# =============================================================================== A21 less blur
@shot('A21', 'Tilt-Shift Orbit', 'SCL1000', was='A21 r6', status='tweak')
def A21(M):
    t = (0, 0, M.height * 0.35)
    d = max(R6.fit_arc(M, 50, az, 42, t, fill=0.62) for az in (20, 45, 70))
    r = SL.orbit_rig(M, az=20, dist=d, target=t, lens=50, elev=42)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, 20), K(90, 70)], interp='LINEAR')
    SL.use_dof(r, fstop=0.18, focus=r.target)
    return dict(what='The miniature look with a lighter touch: the loader and the floor round it stay sharp, and only the far and near floor go soft.',
                recipe=['50 mm at f/0.18 (round 6: f/0.06, three times the blur)', 'Same move: arc rig 42 deg up, orbit 20 -> 70 deg Linear'],
                look=dict(bokeh_max_size=120.0))


# =============================================================================== A24-A31 high motion
@shot('A24', 'Slingshot Orbit', 'KX033')
def A24(M):
    t = (0, 0, tz(M))
    r = SL.orbit_rig(M, az=120, dist=9.0, height=1.6, target=t, lens=28, shake=True)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, 120, vout=-0.12, out=0.4), K(30, 108, vel=0, inn=0.5, out=0.35), K(56, 336, vel=0, inn=0.3, out=0.5),
                                           K(66, 327, vel=0, inn=0.5, out=0.5), K(76, 330.8, vel=0, inn=0.5, out=0.5), K(90, 330.0, vin=-0.01, inn=0.5)])
    SL.anim(r.mover, 'location', 0, [K(1, 9.0, vout=0.03, out=0.4), K(30, 10.6, vel=0, inn=0.5, out=0.35), K(56, 6.0, vel=0, inn=0.3, out=0.5),
                                     K(66, 6.5, vel=0, inn=0.5, out=0.5), K(90, 6.4, inn=0.5)], deg=False)
    SL.anim(r.mover, 'location', 2, [K(1, 1.6), K(30, 2.1, vel=0, inn=0.5, out=0.35), K(56, 1.1, vel=0, inn=0.3, out=0.5), K(90, 1.3, inn=0.6)], deg=False)
    SL.anim(r.cam, 'rotation_euler', 2, [K(30, 0.0, vel=0, out=0.5), K(43, -18.0, vel=0, inn=0.5, out=0.5), K(58, 0.0, vel=0, inn=0.5)])
    return dict(what='Winds up, then lets go: the camera eases back and away for a beat, then slingshots 230 deg round the excavator, banking hard, overshoots the hero angle and settles onto it.',
                recipe=['Wind-up f1-f30: orbit backs off 12 deg and the camera pulls out to 10.6 m', 'Slingshot f30-f56: 228 deg round in 26 frames (peak about 310 deg/s) while closing to 6 m, banking 18 deg',
                        'Overshoot 6 deg, back 3, settle on 330 deg by f76; 28 mm'],
                _names={(r.cam.name, 'rotation_euler', 2): ('Bank', 'deg')})


@shot('A25', 'FPV Dive', 'JLG450AJ')
def A25(M):
    t = (0.3, 0, 1.0)
    d0, d1 = 26.0, 6.5
    r = SL.orbit_rig(M, az=200, dist=d0, target=t, lens=20, elev=86, shake=True)
    p = SL.progress([K(1, 0.0, vout=0.004, out=0.45), K(46, 0.72, vel=0.018, inn=0.4, out=0.3), K(90, 1.0, vin=0.0012, inn=0.6)])
    SL.progress_driver(r.mover, 'location', 0, f'-{LOG(d0, d1)}', p)
    SL.progress_driver(r.elev, 'rotation_euler', 1, LERP(86.0, 9.0, rad=True), p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(200.0, 330.0, rad=True), p)
    SL.anim(r.cam, 'rotation_euler', 2, [K(1, 0.0, vel=0, out=0.5), K(46, -28.0, vel=0, inn=0.5, out=0.5), K(84, 0.0, vel=0, inn=0.5)])
    return dict(what='A drone dive: straight down from 26 m onto the lift, accelerating, then pulls out low at the last moment into a fast banking curve round to the front, easing off at the end.',
                recipe=[f'Arc rig: elevation 86 -> 9 deg, distance {d0:.0f} -> {d1} m (ratio space), orbit 200 -> 330 deg, all on one Progress curve',
                        'Progress: slow at the top, fastest at the pull-out (f46, about 8 m/s), long slow-down to the end', 'Bank 28 deg through the pull-out; 20 mm'],
                _names={(r.cam.name, 'rotation_euler', 2): ('Bank', 'deg')})


@shot('A26', 'Spiral Rush', 'SCL1000')
def A26(M):
    t = (0.1, 0, 0.6)
    r = SL.orbit_rig(M, az=-60, dist=18.0, height=6.0, target=t, lens=35)
    p = SL.progress([K(1, 0.0, out=0.5), K(70, 0.9, vel=0.016, inn=0.5, out=0.2), K(90, 1.0, vin=0.0015, inn=0.7)])
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(-60.0, 300.0, rad=True), p)
    SL.progress_driver(r.mover, 'location', 0, LOG(18.0, 4.2), p)
    SL.progress_driver(r.mover, 'location', 2, LERP(6.0, 1.0), p)
    return dict(what='A full 360 deg spiral that keeps accelerating: from high and far it whirls down and in round the loader, then brakes hard into a low close three-quarter.',
                recipe=['Orbit -60 -> 300 deg, distance 18 -> 4.2 m (ratio space), height 6 -> 1 m, all on one Progress curve',
                        'Progress builds to its peak at f70 (about 140 deg/s round the loader), then brakes over the last 20 frames to 10 % speed; 35 mm'])


@shot('A27', 'Rocket Rise', 'KX033')
def A27(M):
    t = (0, 0, 1.0)
    d0, d1 = 4.5, 16.0
    r = SL.orbit_rig(M, az=30, dist=d0, target=t, lens=24, elev=4, shake=True)
    p = SL.progress([K(1, 0.0), K(8, 0.0, vel=0, out=0.25), K(44, 1.06, vel=0, inn=0.35, out=0.5), K(64, 0.99, vel=0, inn=0.5, out=0.5),
                     K(90, 1.0, vin=0.0002, inn=0.6)])
    SL.progress_driver(r.mover, 'location', 0, f'-{LOG(d0, d1)}', p)
    SL.progress_driver(r.elev, 'rotation_euler', 1, 'radians(min(89.0, 4.0 + 85.0 * p))', p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(30.0, 95.0, rad=True), p)
    SL.anim(r.cam, 'rotation_euler', 2, [K(1, 0.0, interp='LINEAR'), K(90, 40.0)])
    return dict(what='Lifts off: a beat at ground level by the excavator, then the camera rockets straight up in about a second and a half, tipping to look straight down as the machine shrinks below, overshoots and settles while the frame keeps turning.',
                recipe=[f'Arc rig: distance {d0} -> {d1:.0f} m in ratio space, elevation 4 -> 89 deg (capped), orbit 30 -> 95 deg, one Progress curve',
                        'Progress: holds to f8, rockets to 106 % by f44 (overshoot), dips to 99 % and settles', 'A slow Linear 40 deg roll on the camera keeps the top-down end turning; 24 mm'],
                _names={(r.cam.name, 'rotation_euler', 2): ('Roll', 'deg')})


CRASH = [  # frame, aim (POI or point), lens
    (1, (0.3, 0, 1.0), 24.0), (8, (0.3, 0, 1.0), 24.0), (13, 'console', 135.0), (30, 'console', 135.0), (37, 'hood', 40.0), (42, 'hood', 120.0),
    (58, 'hood', 120.0), (65, 'jib', 100.0), (78, 'jib', 100.0), (86, (0.3, 0, 1.0), 24.0), (90, (0.3, 0, 1.0), 24.0),
]


@shot('A28', 'Crash Zooms', 'JLG450AJ')
def A28(M):
    pos = (11.0, 5.0, 1.6)
    r = SL.tripod_rig(M, pos, look_at=(0.3, 0, 1.0), lens=24)
    h0 = r.heading
    pan, tilt, lens = [], [], []
    for i, (f, aim, ln) in enumerate(CRASH):
        q = M.P(aim) if isinstance(aim, str) else Vector(aim)
        psi, tl = SL.heading_to(pos, tuple(q))
        hold = i + 1 < len(CRASH) and CRASH[i + 1][1] == aim
        kw = dict(vel=0, inn=0.35, out=0.35)
        pan.append(K(f, psi - h0, **kw))
        tilt.append(K(f, tl, **kw))
        lens.append(K(f, ln, vel=0, inn=0.3, out=0.4))
    lens = [k if k.v < 100 or k.f in (30, 58, 78) else K(k.f, k.v, vel=0, inn=0.25, out=0.4) for k in lens]
    SL.anim(r.head, 'rotation_euler', 2, pan)
    SL.anim(r.head, 'rotation_euler', 0, tilt)
    SL.anim(r.cam.data, 'lens', 0, lens)
    SL.add_shake(r, level=0.9, seed=2.2)
    return dict(what='Crash zooms on the lift: from wide, the lens slams in on the platform controls, whips across and slams in on the engine hood, then the jib, then slams back out to wide. Handheld the whole way.',
                recipe=['Tripod 12 m off the front-left corner; lens 24 -> 135 mm in 5 frames, 135 -> 40 -> 120 mm with a whip pan, -> 100 mm, -> 24 mm',
                        'Pan and tilt keyed to aim at each part as the lens moves, flat handles 0.35; motion blur on every slam', 'Handheld level 0.9 on the camera'])


@shot('A29', 'Strafe Run', 'KX033', props=(('pillar', (-6.0, 2.9)), ('pillar', (-1.0, 2.75)), ('pillar', (4.0, 3.0))))
def A29(M):
    r = SL.free_camera(M, lens=18, target=(0.0, 0.0, 1.2))
    r.cam.parent = r.base
    SL.anim(r.cam, 'location', 0, [K(1, -11.0, interp='LINEAR'), K(90, 11.0)], deg=False)
    SL.anim(r.cam, 'location', 1, [K(1, 4.6)], deg=False)
    SL.anim(r.cam, 'location', 2, [K(1, 0.8)], deg=False)
    SL.anim(r.target, 'location', 0, [K(1, -0.8, interp='LINEAR'), K(90, 0.8)], deg=False)
    return dict(what='A low strafing run at full speed past the excavator, 18 mm and 0.8 m off the floor, with three pillars whipping past right in front of the lens while the camera stays locked on the machine.',
                recipe=['Straight line 22 m at 0.8 m height, 4.6 m out, Linear (about 6 m/s)', 'Track To the machine; three 7 m pillars 1.6-1.85 m from the camera line wipe the frame',
                        '18 mm; pillars come with props=True'])


@shot('A30', 'Close Pass', 'SCL1000')
def A30(M):
    r = SL.free_camera(M, lens=16, target=(2.0, 0, 0.6))
    r.cam.parent = r.base
    cam_pts = [(-7.0, 2.6, 2.4), (-3.2, 1.4, 1.1), (-1.4, 1.05, 0.75), (1.2, 1.05, 0.7), (3.4, 1.4, 1.0), (4.6, -0.6, 1.3), (3.6, -2.6, 1.5)]
    tgt_pts = [(0.0, 0, 0.6), (0.4, 0.1, 0.6), (0.6, 0.0, 0.55), (0.9, 0.0, 0.5), (0.6, 0, 0.5), (0.2, 0, 0.55), (0.0, 0, 0.6)]
    avg = 1.0 / 89.0
    p = SL.progress([K(1, 0.0, vout=avg, out=0.3), K(40, 0.55, vel=1.6 * avg, inn=0.35, out=0.35), K(90, 1.0, vin=0.2 * avg, inn=0.55)])
    total = spline_move(r.cam, cam_pts, p, tgt=r.target, tgt_pts=tgt_pts)
    return dict(what='An FPV-style pass: diving in from behind, the camera skims along the loader\'s side 60 cm off its paint at speed, shoots out past the bucket and curls round the front to look back at it.',
                recipe=[f'Smooth path through seven points ({total:.0f} m), keyed every frame; one Progress curve sets the speed: fastest through the pass (about 7 m/s at f40), slowing to 20 % at the end',
                        'Aim stays on the machine the whole way, so the view turns smoothly as the camera curls round; 16 mm'])


@shot('A31', 'Impact Push', 'KX033')
def A31(M):
    t = (0.3, 0, 1.6)
    d0, d1 = 18.0, 4.8
    r = SL.orbit_rig(M, az=24, dist=d0, height=1.6, target=t, lens=35, shake=True)
    p = SL.progress([K(1, 0.0, out=0.6), K(48, 1.0, vin=0.06, vout=0.0006, inn=0.15, out=0.4), K(90, 1.025, vin=0.0006, inn=0.4)])
    SL.progress_driver(r.mover, 'location', 0, LOG(d0, d1), p)
    base = shake_layers(0.8, seed=1.7)
    hit = shake_layers(5.5, seed=3.1, rng=(48, 68), blend_io=(0, 16), scale_k=0.25)
    for idx in (0, 1, 2):
        SL.anim(r.cam, 'rotation_euler', idx, [K(1, 0.0)], deg=True, noise=base[idx] + hit[idx])
    SL.anim(r.cam.data, 'lens', 0, [K(1, 35.0), K(48, 35.0, vel=0, out=0.3), K(50, 32.5, vel=0, inn=0.4, out=0.4), K(58, 35.0, vel=0, inn=0.5)])
    return dict(what='Charges at the excavator, accelerating all the way, and slams to a stop on the boom and cab: the frame jolts with an impact shake that dies away, then settles into a light handheld hold.',
                recipe=[f'Push {d0:.0f} -> {d1} m in ratio space, accelerating to about 9 m/s and stopping dead at f48 (the hit), then creeping on',
                        'Impact: a fast, strong shake from f48 that fades out over 16 frames, plus a 2.5 mm lens kick; light handheld throughout', '35 mm'])


ORDER = ['A9b', 'A10b', 'A10c', 'A10d', 'A12b', 'A12d', 'A13b', 'A13c', 'A17', 'A19', 'A21',
         'A12e', 'A12f', 'A12g', 'A18b', 'A18c', 'A18d', 'A19b', 'A19c',
         'A24', 'A25', 'A26', 'A27', 'A28', 'A29', 'A30', 'A31']
