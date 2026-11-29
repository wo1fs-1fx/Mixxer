"""
shots_r5.py - round 5 of Machine Shot Lab.

Your round-4 notes: A1, A2, A4, A5, A6 and A7 kept. Tweaks: O2b in and out faster, A3 with a little handheld,
A8 as a seamless loop, and a reverse of A7 (A7b). Plus eight more abstract shots, A9-A16.
"""
import math
from mathutils import Vector
import bpy
from . import shotlab as SL
from . import presets as PR
from .shotlab import K, LOG, LERP
from . import shots_r2 as R2

ROUND = 5
SHOTS = {}


def shot(sid, title, machine, family, res=(1280, 720), group=None, panel=None, props=(), mb_pos='CENTER', was=None, status='new'):
    def deco(fn):
        SHOTS[sid] = dict(id=sid, fn=fn, title=title, machine=machine, family=family, res=res, group=group,
                          panel=panel, props=props, mb_pos=mb_pos, was=was, status=status)
        return fn
    return deco


def tz(M, f=0.42):
    return M.height * f


def dim_stage(levels):
    for name, k in levels.items():
        o = bpy.data.objects.get(name)
        if o is not None and o.type == 'LIGHT':
            o.data.energy *= k


def warm_world(horizon, zenith, spread=0.35):
    """Recolour the review stage's world gradient (only the stage world; a user's own world is left alone)."""
    w = bpy.data.worlds.get('STAGE_World')
    if w is None or not w.node_tree:
        return
    for n in w.node_tree.nodes:
        if n.type == 'MAP_RANGE':
            n.inputs['From Max'].default_value = spread
        if n.type == 'MIX':
            ins = [x for x in n.inputs if x.type == 'RGBA']
            ins[0].default_value = (*horizon, 1)
            ins[1].default_value = (*zenith, 1)


def add_sun(M, az, elev, energy, angle=0.5, color=(1.0, 0.84, 0.68)):
    """Sun lamp shining FROM azimuth az (machine frame, deg) and elevation elev."""
    sd = bpy.data.lights.new('L_Sun', 'SUN')
    sd.energy = energy
    sd.angle = math.radians(angle)
    sd.color = color
    sun = bpy.data.objects.new('L_Sun', sd)
    SL.coll('STAGE').objects.link(sun)
    a, e = math.radians(az), math.radians(elev)
    to_sun = Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))
    w = M.F * to_sun.x + M.Lv * to_sun.y + Vector((0, 0, to_sun.z))
    sun.rotation_euler = (-w).to_track_quat('-Z', 'Y').to_euler()
    return sun


def floor_finish(roughness, specular):
    """Change the review stage floor's finish (only the stage floor material)."""
    m = bpy.data.materials.get('STAGE_FloorGrid')
    if m is None or not m.node_tree:
        return
    for n in m.node_tree.nodes:
        if n.type == 'BSDF_PRINCIPLED':
            n.inputs['Roughness'].default_value = roughness
            for nm in ('Specular IOR Level', 'Specular'):
                if nm in n.inputs:
                    n.inputs[nm].default_value = specular


def prop_driver(obj, path, index, expr, var_id, var_type, var_path):
    """Driver reading one property (var named v) of another ID."""
    fc = obj.driver_add(path) if index is None else obj.driver_add(path, index)
    drv = fc.driver
    drv.type = 'SCRIPTED'
    v = drv.variables.new()
    v.name = 'v'
    v.type = 'SINGLE_PROP'
    v.targets[0].id_type = var_type
    v.targets[0].id = var_id
    v.targets[0].data_path = var_path
    drv.expression = expr
    return fc


# =============================================================================== tweaks
@shot('O2b', 'S-Orbit 180, Inverse', 'JLG450AJ', 'O', was='O2b r4', status='tweak')
def O2b(M):
    r = R2._s_orbit(M)
    PR.apply(r.orbit, 'rotation_euler', 2, 'inverse_s', -90, 90, strength=3)
    return dict(what='In faster and out faster: whips in from the side at 4.4x average speed, almost hovers through the front, whips out.',
                recipe=['Orbit -90 -> +90 deg on Inverse S 3: 4.4x average speed at both ends (round 4: 2.6x), 0.08x through the front',
                        'Middle handles 0.61, so the slow stretch is longer too', '35 mm, 2.0 m up'])


@shot('A3', 'Whip-In', 'JLG450AJ', 'A', was='A3 r4', status='tweak')
def A3(M):
    r = SL.tripod_rig(M, (7.2, 6.4, 1.5), look_at=(0.3, 0, 1.1), lens=32)
    SL.anim(r.head, 'rotation_euler', 2, [K(1, 104, vout=-0.12, out=0.4), K(12, 102.6, vel=-0.12, inn=0.4, out=0.42),
                                           K(23, -6.0, vel=0, inn=0.32, out=0.5), K(35, 1.2, vel=0, inn=0.5, out=0.4),
                                           K(90, -3.0, vin=-0.016, inn=0.6)])
    SL.add_shake(r, level=1.25, seed=0.6)
    return dict(what='The same whip, now handheld: a light float on the frame before and after the whip.',
                recipe=['Whip as round 4: hold on darkness, whip about 110 deg in 11 frames, overshoot, settle, drift',
                        'Handheld added on the camera rotation, level 1.25 (between Shake 1 and 2), with tilt, pan and roll',
                        'Tripod, 32 mm'])


@shot('A7b', 'Pulse Pull', 'KX033', 'A', status='new')
def A7b(M):
    t = (0, 0, tz(M))
    d_far = 13.0
    d_near = SL.fit_distance(M, 35, 38, 1.6, t, fill=0.98)
    r = SL.orbit_rig(M, az=40, dist=d_near, height=1.6, target=t, lens=35)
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
    SL.progress_driver(r.mover, 'location', 0, LOG(d_near, d_far), p)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, 40), K(90, 32)], interp='LINEAR')
    return dict(what='A7 the other way: starts tight and pulls back in four beats, each a quick move that lands and holds.',
                recipe=[f'Distance {d_near:.1f} -> {d_far:.1f} m in ratio space, four equal steps of zoom',
                        'Each step 13 frames (out-handle 0.15, in-handle 0.6), then a 9-frame hold', 'Orbit drifts 40 -> 32 deg Linear', '35 mm'])


@shot('A8', 'Pendulum Loop', 'JLG450AJ', 'A', was='A8 r4', status='tweak')
def A8(M):
    t = (0.3, 0, 1.0)
    d = SL.fit_orbit(M, 32, range(0, 81, 10), 2.2, t, fill=0.85)
    r = SL.orbit_rig(M, az=64, dist=d, height=2.2, target=t, lens=32)
    hi, lo = 64.0, 8.0
    turns = [1, 23.5, 46, 68.5, 91]
    SL.anim(r.orbit, 'rotation_euler', 2, [K(f, hi if i % 2 == 0 else lo, vel=0, inn=0.5, out=0.5) for i, f in enumerate(turns)],
            cycles='REPEAT')
    hk = []
    for i in range(9):
        f = 1 + i * 11.25
        hk.append(K(f, 2.2 if i % 2 == 0 else 1.75, vel=0, inn=0.5, out=0.5))
    SL.anim(r.mover, 'location', 2, hk, deg=False, cycles='REPEAT')
    return dict(what='Swings back and forth around the lift forever: two swings per loop, and it rises at each end of a swing like a real pendulum.',
                recipe=['Orbit 64 <-> 8 deg, turning points flat with handles 0.5, period 45 frames', 'Height 2.2 m at each turning point, 1.75 m mid-swing (twice per swing)',
                        'Last key on f91 = first key, Cycles modifier: frame 90 runs straight into frame 1', '32 mm'])


# =============================================================================== A9 Banked Swoop
@shot('A9', 'Banked Swoop', 'KX033', 'A')
def A9(M):
    t = (0, 0, tz(M))
    a0, a1 = 160.0, 30.0
    d = SL.fit_orbit(M, 28, range(30, 161, 10), 2.0, t, fill=0.74)
    r = SL.orbit_rig(M, az=a0, dist=d, height=3.0, target=t, lens=28, shake=True)
    avg = (a1 - a0) / 89.0
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, a0, vout=0.3 * avg, out=0.55), K(90, a1, vin=0.2 * avg, inn=0.6)])
    fm = 44.0
    SL.anim(r.mover, 'location', 2, [K(1, 3.0, out=0.55), K(fm, 1.3, vel=0, inn=0.55, out=0.55), K(90, 2.2, inn=0.6)], deg=False)
    SL.anim(r.cam, 'rotation_euler', 2, [K(1, 0.0, out=0.6), K(fm, 22.0, vel=0, inn=0.6, out=0.6), K(90, 0.0, inn=0.6)])
    return dict(what='Swoops 130 deg round the excavator like a drone, from the rear quarter to the front three-quarter: it dips low and banks into the move at full speed, then levels out on the hero angle.',
                recipe=['Orbit 160 -> 30 deg: already moving on frame 1 (30 % of average speed), fastest mid-shot, lands at 20 % (Landing 1 ending)',
                        'Height 3.0 -> 1.3 -> 2.2 m and bank 0 -> 22 deg -> 0, both peaking with the speed (f44)',
                        'Bank is a roll on the camera, so the aim never drifts', '28 mm'],
                _names={(r.cam.name, 'rotation_euler', 2): ('Bank (roll)', 'deg')})


# =============================================================================== A10 Focus Reveal
@shot('A10', 'Focus Reveal', 'SCL1000', 'A')
def A10(M):
    t = (0.1, 0, 0.6)
    d = SL.fit_distance(M, 85, 40, 1.0, t, fill=0.72)
    r = SL.orbit_rig(M, az=30, dist=d, height=1.0, target=t, lens=85)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, 30), K(90, 46)], interp='LINEAR')
    focus = math.sqrt(d * d + (1.0 - t[2]) ** 2)
    near = 0.5
    SL.use_dof(r, fstop=1.2, distance=near)
    p = PR.progress('hard_s', 1, 12, 54)
    # focus in diopters (1 / distance), so the blur clears at an even rate instead of all at once
    SL.progress_driver(r.cam.data, 'dof.focus_distance', None, f'1.0 / ({1 / near:.5f} + ({1 / focus - 1 / near:.5f}) * p)', p)
    return dict(what='Opens on pure blur, a glow of orange shapes, and slowly racks into focus on the loader while the camera drifts round.',
                recipe=[f'85 mm at f/1.2, focus 0.5 m (nothing is sharp) until f12, then rack to {focus:.1f} m by f54 on Hard S 1',
                        'The rack runs in diopters (1 / distance), so the blur clears at an even rate',
                        'Orbit 30 -> 46 deg Linear at a constant distance, so focus holds once it lands'])


# =============================================================================== A11 Overhead Vertigo
@shot('A11', 'Overhead Vertigo', 'KX033', 'A')
def A11(M):
    ref = M.height * 0.5
    k = 0.24
    l0, l1 = 50.0, 18.0
    r = SL.tripod_rig(M, (0.0, 0.0, ref + k * l0), heading=0, tilt=-90, lens=l0)
    p = PR.progress('hard_s', 1)
    SL.progress_driver(r.cam.data, 'lens', None, LOG(l0, l1), p)
    SL.progress_driver(r.tripod, 'location', 2, f'{ref:.4f} + {k:.5f} * {LOG(l0, l1)}', p)
    SL.anim(r.head, 'rotation_euler', 2, [K(1, 0), K(90, 24)], interp='LINEAR')
    return dict(what='Straight down from above, a dolly zoom: the camera drops toward the excavator while the lens widens, so the machine keeps its size but the cab and boom bend up at you.',
                recipe=[f'Camera looking straight down; lens {l0:.0f} -> {l1:.0f} mm in ratio space on Hard S 1',
                        f'Height = {ref:.2f} m + lens x {k} (same Progress curve): {ref + k * l0:.1f} -> {ref + k * l1:.1f} m, so the machine holds its size',
                        'Slow Linear spin 0 -> 24 deg, so the frame never stops moving'])


# =============================================================================== A12 Rim Light Rise
RIM = dict(ang=24.0, dist=5.0, size=(2.4, 0.4), energy=1400.0, spread=90.0, z=(0.25, 4.6), matte=True)


def rim_rise(M, ang, dist, size, energy, spread, z, matte=False, az_cam=35.0):
    dim_stage({'L_Key': 0.0, 'L_Fill': 0.02, 'L_Top': 0.0, 'L_Rim_L': 0.0, 'L_Rim_R': 0.0})
    if matte:
        floor_finish(roughness=0.85, specular=0.12)
    t = (0, 0, 1.2)
    d = SL.fit_distance(M, 32, az_cam, 0.6, t, fill=0.86)
    r = SL.orbit_rig(M, az=az_cam, dist=d * 1.1, height=0.6, target=t, lens=32)
    p = PR.progress('landing', 1)
    SL.progress_driver(r.mover, 'location', 0, LOG(d * 1.1, d * 0.95), p)
    aim = SL.empty('CTRL_RimAim', parent=r.base, loc=(0, 0, 1.0), size=0.2)
    for side, nm in ((-1, 'L_RimRise_R'), (1, 'L_RimRise_L')):
        a = math.radians(az_cam + 180 + side * ang)
        q0 = (dist * math.cos(a), dist * math.sin(a), z[0])
        L = SL.area_light(nm, M.to_world(q0), M.to_world((0, 0, 1.0)), energy, size[0], color=(1.0, 0.82, 0.62), shape='RECTANGLE')
        L.data.size_y = size[1]
        if hasattr(L.data, 'spread'):
            L.data.spread = math.radians(spread)
        L.parent = r.base
        L.location = q0
        L.rotation_euler = (0, 0, 0)
        SL.track_to(L, aim)
        SL.anim(L, 'location', 2, [K(1, z[0], out=0.15), K(90, z[1], vin=0.2 * (z[1] - z[0]) / 89, inn=0.6)], deg=False)
    return r


@shot('A12', 'Rim Light Rise', 'KX033', 'A')
def A12(M):
    rim_rise(M, **RIM)
    return dict(what='The excavator stands black in the dark; two warm lights behind it rise from the floor, so a line of light climbs its outline from the tracks to the cab roof while the camera eases in low.',
                recipe=['Stage lights off except a 2 % fill; floor made matte so it does not glare', f"Two warm {RIM['size'][0]} x {RIM['size'][1]} m strip lights {RIM['dist']} m behind the machine, {RIM['ang']:.0f} deg either side of the lens, rise {RIM['z'][0]} -> {RIM['z'][1]} m on Landing 1, aimed at the machine",
                        'Camera 0.6 m up, push 14 % in ratio space on Landing 1', '32 mm'])


# =============================================================================== A13 Shadow Reveal
@shot('A13', 'Shadow Reveal', 'JLG450AJ', 'A')
def A13(M):
    dim_stage({'L_Key': 0.06, 'L_Fill': 0.1, 'L_Top': 0.08, 'L_Rim_L': 0.25, 'L_Rim_R': 0.25})
    warm_world((0.12, 0.05, 0.012), (0.004, 0.004, 0.006), spread=0.15)
    pos = (9.8, 3.6, 1.5)
    az_cam = math.degrees(math.atan2(pos[1], pos[0]))
    add_sun(M, az_cam + 180, 13, 5.0, angle=0.5)
    r = SL.tripod_rig(M, pos, look_at=(0.2, 0, 1.0), lens=35)
    p = PR.progress('landing', 1)
    SL.progress_driver(r.head, 'rotation_euler', 0, LERP(-30.0, 1.0, rad=True), p)
    SL.progress_driver(r.tripod, 'location', 2, LERP(1.5, 0.8), p)
    return dict(what="Opens on the lift's long shadow stretched across the floor toward you, then tilts up the shadow and sinks low, ending on the lift against a low sun.",
                recipe=['Low warm sun 13 deg above the floor, straight behind the machine; stage lights dimmed; a warm glow on the horizon',
                        'Tilt 30 deg down (the shadow) -> 1 deg up while the camera sinks 1.5 -> 0.8 m, so the lift ends up against the glow; one Progress curve on Landing 1', '35 mm'])


# =============================================================================== A14 Boom Ride
@shot('A14', 'Boom Ride', 'KX033', 'A')
def A14(M):
    bk = M.P('bucket')
    c0, c1 = Vector((-0.6, -1.35, 3.1)), Vector((2.45, -1.2, 2.15))
    t0, t1 = Vector((1.0, -0.3, 2.2)), Vector((bk.x, bk.y, bk.z + 0.05))
    r = SL.free_camera(M, lens=20, target=tuple(t0))
    r.cam.parent = r.base
    r.cam.location = c0
    p = PR.progress('glide', 2)
    for i in range(3):
        SL.progress_driver(r.cam, 'location', i, LERP(c0[i], c1[i]), p)
        SL.progress_driver(r.target, 'location', i, LERP(t0[i], t1[i]), p)
    return dict(what='Rides the boom like a cable cam: from beside the cab, along the boom past its tip, ending over the bucket looking down at it.',
                recipe=['Camera travels 3.2 m in a straight line 0.7 m outside the boom, 3.1 -> 2.15 m up; aim slides from the boom tip to the bucket',
                        'One Progress channel on Glide 2: moving on frame 1, slowing all the way', '20 mm'])


# =============================================================================== A15 Doors
@shot('A15', 'Doors', 'SCL1000', 'A')
def A15(M):
    look = Vector((0.1, 0.0, 0.6))
    ref = Vector((6.4, 3.4, 0.95))
    psi, tilt = SL.heading_to(ref, look)
    a = math.radians(psi)
    fwd, right = Vector((-math.sin(a), math.cos(a), 0)), Vector((math.cos(a), math.sin(a), 0))
    p0 = ref - fwd * 1.1
    gap, w, dist, push = 0.3, 2.4, 2.0, 5.0
    for side in (-1, 1):
        c = p0 + fwd * dist + right * side * (gap / 2 + w / 2)
        SL.add_prop(M, 'wall', (c.x, c.y), psi, dims=(w, 0.12, 2.8))
    lamp = p0 - fwd * 0.8 + Vector((0, 0, 1.0))
    SL.area_light('L_DoorFill', M.to_world(lamp), M.to_world(p0 + fwd * dist), 14.0, 1.2)
    p1 = p0 + fwd * push
    r = SL.tripod_rig(M, tuple(p0), look_at=tuple(look), lens=24)
    p = PR.progress('landing', 1)
    for i in range(2):
        SL.progress_driver(r.tripod, 'location', i, LERP(p0[i], p1[i]), p)
    return dict(what='Starts behind two dark panels with only a slit of the loader showing, then pushes straight through the gap: the panels fly off both sides and the loader lands in the frame.',
                recipe=[f'Two panels {w} x 2.8 m, {dist} m in front of the lens, a {gap} m gap between them', f'Push {push} m straight through the gap on Landing 1',
                        '24 mm (your lens pick), so the panels fly off fast while the machine grows steadily'])


# =============================================================================== A16 Sizzle Cuts
SIZZLE = [  # az, dist, height, lens, target (machine frame)
    (30, 10.0, 1.6, 35, (0, 0, 1.2)), (95, 4.6, 0.45, 24, (0.2, 0, 1.0)), (160, 7.2, 3.6, 35, (0, 0, 1.0)),
    (18, 4.8, 1.0, 50, 'bucket'), (-35, 5.6, 0.3, 24, (0, 0, 1.3)), (69, 3.64, 2.4, 85, 'decal_boom'),
    (205, 9.5, 6.0, 35, (0, 0, 0.8)), (-80, 5.2, 1.0, 28, (0, 0, 1.2)), (36, 7.6, 1.7, 35, (0, 0, 1.2)),
]


@shot('A16', 'Sizzle Cuts', 'KX033', 'A', mb_pos='START')
def A16(M):
    r = SL.orbit_rig(M, az=SIZZLE[0][0], dist=SIZZLE[0][1], height=SIZZLE[0][2], target=(0, 0, 1.2), lens=SIZZLE[0][3])
    starts = [1 + 10 * i for i in range(9)]
    orb, dis, hei, lens, tx, ty, tz_ = [], [], [], [], [], [], []
    for i, (az, d, h, ln, tg) in enumerate(SIZZLE):
        f0 = starts[i]
        f1 = starts[i] + 9 if i < 8 else 90
        tgt = M.P(tg) if isinstance(tg, str) else Vector(tg)
        drift = 3.0 if i % 2 == 0 else -3.0
        orb += [K(f0, az, interp='LINEAR'), K(f1, az + drift, interp='CONSTANT')]
        dis += [K(f0, d, interp='LINEAR'), K(f1, d * 0.96, interp='CONSTANT')]
        hei += [K(f0, h, interp='CONSTANT')]
        lens += [K(f0, ln, interp='CONSTANT')]
        tx += [K(f0, tgt.x, interp='CONSTANT')]
        ty += [K(f0, tgt.y, interp='CONSTANT')]
        tz_ += [K(f0, tgt.z, interp='CONSTANT')]
    SL.anim(r.orbit, 'rotation_euler', 2, orb)
    SL.anim(r.cam, 'location', 0, dis, deg=False)
    SL.anim(r.cam, 'location', 2, hei, deg=False)
    SL.anim(r.cam.data, 'lens', 0, lens)
    for i, ks in enumerate((tx, ty, tz_)):
        SL.anim(r.target, 'location', i, ks, deg=False)
    return dict(what='Nine angles, ten frames each: wide, low side, high rear, the bucket, worm\'s-eye, the boom logo, overhead, side, hero. A promo-style burst from one camera.',
                recipe=['Every set-up channel Constant: the camera jumps every 10 frames (144 cuts a minute)', 'Inside each set-up a Linear 3 deg drift and a 4 % push, alternating direction',
                        'Lens per set-up: 24 to 85 mm; Shutter Position Start so the cut frames stay sharp'])


ORDER = ['O2b', 'A3', 'A7b', 'A8', 'A9', 'A10', 'A11', 'A12', 'A13', 'A14', 'A15', 'A16']
