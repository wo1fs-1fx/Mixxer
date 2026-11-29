"""
shots_r6.py - round 6 of Machine Shot Lab.

Your round-5 notes: O2b, A3, A7b, A8, A14 and A15 kept as they are; A9, A10, A11 and A12 kept with requests for more
versions (a barrel roll, other angles and speeds, more perspective changes, a looping light). A13 reworked: white light
instead of sun, brighter, softer shadow, dark background or a light in frame, depth of field. A16: the last cut no
longer matches the first, plus three more cut sequences. New this round: light reveals (A17-A19), blur effects
(A20-A22) and a crane over a wall (A23).
"""
import math
import random
from mathutils import Vector
import bpy
from . import shotlab as SL
from . import presets as PR
from .shotlab import K, LOG, LERP
from . import shots_r5 as R5

ROUND = 6
SHOTS = {}


def shot(sid, title, machine, family='A', res=(1280, 720), group=None, panel=None, props=(), mb_pos='CENTER', was=None, status='new'):
    def deco(fn):
        SHOTS[sid] = dict(id=sid, fn=fn, title=title, machine=machine, family=family, res=res, group=group,
                          panel=panel, props=props, mb_pos=mb_pos, was=was, status=status)
        return fn
    return deco


def tz(M, f=0.42):
    return M.height * f


STAGE_LIGHTS = ('L_Key', 'L_Fill', 'L_Top', 'L_Rim_L', 'L_Rim_R')


def stage(**levels):
    """Scale the review stage lights (only lights named L_Key, L_Fill ... exist on the review stage)."""
    R5.dim_stage({('L_' + k if not k.startswith('L_') else k): v for k, v in levels.items()})


def stage_off():
    R5.dim_stage({n: 0.0 for n in STAGE_LIGHTS})


def dark_world():
    R5.warm_world((0.0, 0.0, 0.0), (0.0, 0.0, 0.0))


def multi_driver(obj, path, index, expr, variables):
    """Scripted driver; variables = [(name, id, data_path)] read as SINGLE_PROP (object or camera ids)."""
    fc = obj.driver_add(path) if index is None else obj.driver_add(path, index)
    drv = fc.driver
    drv.type = 'SCRIPTED'
    for name, idd, dp in variables:
        v = drv.variables.new()
        v.name = name
        v.type = 'SINGLE_PROP'
        v.targets[0].id_type = 'CAMERA' if isinstance(idd, bpy.types.Camera) else 'OBJECT'
        v.targets[0].id = idd
        v.targets[0].data_path = dp
    drv.expression = expr
    return fc


def ctrl(name, **props):
    o = SL.empty(name, size=0.2)
    for k, v in props.items():
        o[k] = v
    return o


def emission_material(name, strength, color=(1, 1, 1), falloff=False):
    """Emission; falloff=True makes a soft additive glow disc (bright core fading to nothing at the rim)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    em = nt.nodes.new('ShaderNodeEmission')
    em.inputs['Color'].default_value = (*color, 1)
    em.inputs['Strength'].default_value = strength
    if not falloff:
        nt.links.new(em.outputs[0], out.inputs['Surface'])
        return m
    tc = nt.nodes.new('ShaderNodeTexCoord')
    vm = nt.nodes.new('ShaderNodeVectorMath'); vm.operation = 'LENGTH'
    nt.links.new(tc.outputs['Object'], vm.inputs[0])
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.interpolation_type = 'SMOOTHSTEP'
    nt.links.new(vm.outputs['Value'], mr.inputs['Value'])
    mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = 0.0, 1.0
    mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = 1.0, 0.0
    pw = nt.nodes.new('ShaderNodeMath'); pw.operation = 'POWER'
    nt.links.new(mr.outputs['Result'], pw.inputs[0]); pw.inputs[1].default_value = 3.0
    mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'
    nt.links.new(pw.outputs[0], mul.inputs[0]); mul.inputs[1].default_value = strength
    nt.links.new(mul.outputs[0], em.inputs['Strength'])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    add = nt.nodes.new('ShaderNodeAddShader')
    nt.links.new(tr.outputs[0], add.inputs[0]); nt.links.new(em.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out.inputs['Surface'])
    for attr, val in (('surface_render_method', 'BLENDED'), ('blend_method', 'BLEND')):
        if hasattr(m, attr):
            try:
                setattr(m, attr, val)
            except Exception:
                pass
    if hasattr(m, 'use_transparent_shadow'):
        m.use_transparent_shadow = True
    return m


def glow_disc(name, pos_world, radius, strength, face, color=(1, 1, 1)):
    """A visible light source: a camera-facing disc with a soft additive glow (no compositor needed)."""
    bpy.ops.mesh.primitive_circle_add(vertices=48, radius=radius, fill_type='NGON', location=pos_world)
    o = bpy.context.active_object
    o.name = name
    for c in list(o.users_collection):
        c.objects.unlink(o)
    SL.coll('STAGE').objects.link(o)
    o.data.materials.append(emission_material(name + '_Mat', strength, color, falloff=True))
    o.visible_shadow = False
    c = o.constraints.new('TRACK_TO')
    c.target = face
    c.track_axis = 'TRACK_Z'
    c.up_axis = 'UP_Y'
    return o


def spot(name, pos_world, energy, size_deg, blend=0.3, color=(1, 1, 1), soft=0.1):
    ld = bpy.data.lights.new(name, 'SPOT')
    ld.energy = energy
    ld.spot_size = math.radians(size_deg)
    ld.spot_blend = blend
    ld.color = color
    ld.shadow_soft_size = soft
    o = bpy.data.objects.new(name, ld)
    SL.coll('STAGE').objects.link(o)
    o.location = pos_world
    return o


def fit_arc(M, lens, az, el, target, fill=0.8, aspect=16 / 9):
    """Distance along an arc rig (camera at elevation el above the target) at which the machine fills `fill` of the frame."""
    T = Vector(target)
    half_w = 18.0 / lens
    half_h = half_w / aspect
    a, e = math.radians(az), math.radians(el)
    dirv = Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))
    side = Vector((-math.sin(a), math.cos(a), 0.0))

    def ok(D):
        P = T + dirv * D
        fwd = (T - P).normalized()
        right = fwd.cross(Vector((0, 0, 1)))
        right = right.normalized() if right.length > 1e-4 else -side
        up = right.cross(fwd)
        for c in M.corners:
            v = c - P
            z = v.dot(fwd)
            if z <= 0.05:
                return False
            if abs(v.dot(right) / z) > fill * half_w or abs(v.dot(up) / z) > fill * half_h:
                return False
        return True

    lo, hi = 0.3, 3000.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if ok(mid):
            hi = mid
        else:
            lo = mid
    return hi


def s_land():
    """Progress 0 -> 1: slow start like Hard S 1, ends still moving at 20 % of the average speed (Landing 1 ending)."""
    return SL.progress([K(1, 0.0, out=0.62), K(90, 1.0, vin=0.2 / 89.0, inn=0.55)])


def cam_pos(az, dist, height):
    a = math.radians(az)
    return Vector((dist * math.cos(a), dist * math.sin(a), height))


# =============================================================================== A9b Barrel Roll
@shot('A9b', 'Barrel Roll', 'KX033', was='A9')
def A9b(M):
    t = (0, 0, tz(M))
    a0, a1 = 160.0, 30.0
    d = SL.fit_orbit(M, 28, range(30, 161, 10), 2.0, t, fill=0.72)
    r = SL.orbit_rig(M, az=a0, dist=d, height=3.0, target=t, lens=28, shake=True)
    avg = (a1 - a0) / 89.0
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, a0, vout=0.3 * avg, out=0.55), K(90, a1, vin=0.2 * avg, inn=0.6)])
    SL.anim(r.mover, 'location', 2, [K(1, 3.0, out=0.55), K(44, 1.3, vel=0, inn=0.55, out=0.55), K(90, 2.2, inn=0.6)], deg=False)
    SL.anim(r.cam, 'rotation_euler', 2, [K(14, 0.0, vel=0, out=0.5), K(74, 360.0, vel=0, inn=0.5)])
    return dict(what='A9 with a full barrel roll: as the camera swoops round and dips, the frame turns a complete circle, then lands level on the front three-quarter.',
                recipe=['The A9 swoop: orbit 160 -> 30 deg (moving on frame 1, lands at 20 %), height 3.0 -> 1.3 -> 2.2 m',
                        'Camera roll 0 -> 360 deg between f14 and f74, handles 0.5: peak about 290 deg/s at f44, level again at the end',
                        'The roll is on the camera only, so the excavator stays centred while the horizon spins', '28 mm'],
                _names={(r.cam.name, 'rotation_euler', 2): ('Roll', 'deg')})


# =============================================================================== A10b-d Focus Reveal versions
def focus_reveal(M, az, height, target, lens, fstop, near, f_fill, az_drift, focus_keys, dist=None):
    t = target
    d = dist or SL.fit_orbit(M, lens, [az, az + az_drift], height, t, fill=f_fill)
    r = SL.orbit_rig(M, az=az, dist=d, height=height, target=t, lens=lens)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, az), K(90, az + az_drift)], interp='LINEAR')
    tw = Vector(t)
    cp = cam_pos(az + az_drift * 0.5, d, height)
    focus = (cp - tw).length
    SL.use_dof(r, fstop=fstop, distance=near)
    p = SL.progress(focus_keys)
    SL.progress_driver(r.cam.data, 'dof.focus_distance', None, f'1.0 / ({1 / near:.5f} + ({1 / focus - 1 / near:.5f}) * p)', p)
    return r, d, focus


@shot('A10b', 'Focus Snap', 'KX033', was='A10')
def A10b(M):
    keys = [K(1, 0.0), K(26, 0.0, vel=0, out=0.45), K(33, 1.07, vel=0, inn=0.35, out=0.5), K(38, 0.97, vel=0, inn=0.5, out=0.5),
            K(43, 1.0, vel=0, inn=0.5)]
    r, d, focus = focus_reveal(M, az=-38.0, height=0.55, target=(0.2, 0, 1.15), lens=85, fstop=1.4, near=1.0, f_fill=0.78,
                               az_drift=34.0, focus_keys=keys)
    return dict(what='Low and fast: a blurred excavator from near the floor snaps into focus in seven frames, hunting just past it and back like autofocus, while the camera keeps sliding round.',
                recipe=['85 mm f/1.4, camera 0.55 m up, orbit -38 -> -4 deg Linear (twice A10\'s drift)',
                        f'Focus 1 m (blurred) until f26, snaps to {focus:.1f} m by f33, overshoots 7 % (in diopters), back 3 %, settles at f43'],
                look=dict(bokeh_max_size=140.0))


@shot('A10c', 'Focus Drift', 'JLG450AJ', was='A10')
def A10c(M):
    avg = 1.0 / 83.0
    keys = [K(1, 0.0, vout=avg, out=0.33), K(84, 1.0, vin=0.2 * avg, inn=0.6)]
    r, d, focus = focus_reveal(M, az=52.0, height=6.0, target=(0.6, 0, 0.8), lens=85, fstop=1.2, near=0.6, f_fill=0.8,
                               az_drift=16.0, focus_keys=keys)
    return dict(what='High and slow: looking down on the lift from above, the blur clears gradually over the whole shot while the camera drifts round.',
                recipe=['85 mm f/1.2, camera 6 m up looking down about 30 deg, orbit 52 -> 68 deg Linear',
                        f'Focus 0.6 m -> {focus:.1f} m from f1 to f84, steady in diopters with a soft landing, so the lift sharpens slowly the whole time'],
                look=dict(bokeh_max_size=140.0))


@shot('A10d', 'Focus Push', 'KX033', was='A10')
def A10d(M):
    bk = M.P('bucket')
    t = (bk.x, bk.y, bk.z + 0.25)
    d0, d1, h = 16.0, 7.0, 1.3
    r = SL.orbit_rig(M, az=42, dist=d0, height=h, target=t, lens=85, pivot=(bk.x, bk.y))
    p = PR.progress('landing', 1)
    SL.progress_driver(r.mover, 'location', 0, LOG(d0, d1), p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(42.0, 28.0, rad=True), p)
    SL.use_dof(r, fstop=1.4, distance=1.0)
    dz = h - t[2]
    expr = f'1.0 / ((1.0 - p * p) * 1.0 + p * p / sqrt(pow({LOG(d0, d1)}, 2) + {dz * dz:.5f}))'
    SL.progress_driver(r.cam.data, 'dof.focus_distance', None, expr, p)
    return dict(what='Pushes in on the bucket and arm, starting in a blur; focus follows the push and lands sharp on the bucket exactly as the move lands, with the cab soft behind it.',
                recipe=[f'85 mm f/1.4, push {d0:.0f} -> {d1:.0f} m to the bucket in ratio space on Landing 1, orbiting 42 -> 28 deg on the same curve',
                        'Focus starts at 1 m and is pulled toward the bucket distance as progress squared, so it arrives with the push'],
                look=dict(bokeh_max_size=140.0))


# =============================================================================== A11b-d perspective
@shot('A11b', 'Vertigo Swing-Down', 'KX033', was='A11')
def A11b(M):
    ref = M.height * 0.5
    l0, l1 = 50.0, 18.0
    k = max(fit_arc(M, l0 * (l1 / l0) ** q, az, 86 + (25 - 86) * q, (0, 0, ref), fill=0.8) / (l0 * (l1 / l0) ** q)
            for q in (0.0, 0.25, 0.5, 0.75, 1.0) for az in (20, 34, 48))
    r = SL.orbit_rig(M, az=20, dist=k * l0, target=(0, 0, ref), lens=l0, elev=86)
    p = s_land()
    SL.progress_driver(r.cam.data, 'lens', None, LOG(l0, l1), p)
    SL.progress_driver(r.mover, 'location', 0, f'-{k:.5f} * {LOG(l0, l1)}', p)
    SL.progress_driver(r.elev, 'rotation_euler', 1, LERP(86.0, 25.0, rad=True), p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(20.0, 48.0, rad=True), p)
    return dict(what='Starts straight down on the excavator and swings down to a low three-quarter view while the lens widens: the machine holds its size but the world unfolds around it.',
                recipe=[f'Dolly zoom on an arc: lens {l0:.0f} -> {l1:.0f} mm in ratio space, distance = lens x {k:.3f} ({k * l0:.1f} -> {k * l1:.1f} m)',
                        'Elevation 86 -> 25 deg and orbit 20 -> 48 deg on the same Progress curve: slow start, still moving at 20 % on the last frame'])


@shot('A11c', 'Worm Vertigo', 'JLG450AJ', was='A11')
def A11c(M):
    pf = M.P('platform')
    t = (pf.x, pf.y, pf.z + 0.1)
    l0, l1 = 16.0, 60.0
    d16 = 1.45
    k = d16 / l0
    r = SL.orbit_rig(M, az=16, dist=d16, height=0.3, target=t, lens=l0, pivot=(pf.x, pf.y))
    p = s_land()
    SL.progress_driver(r.cam.data, 'lens', None, LOG(l0, l1), p)
    SL.progress_driver(r.mover, 'location', 0, f'{k:.5f} * {LOG(l0, l1)}', p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(16.0, 8.0, rad=True), p)
    return dict(what='From the floor right in front of the platform, the camera backs away while zooming in: the platform holds its size while the lift behind it rears up and fills the frame.',
                recipe=[f'Camera 0.3 m up, aimed at the platform; lens {l0:.0f} -> {l1:.0f} mm in ratio space, distance = lens x {k:.4f} ({d16:.2f} -> {k * l1:.1f} m from the platform)',
                        'One Progress curve for lens, distance and an 8 deg drift: slow start, still moving at 20 % at the end',
                        'The height stays at 0.3 m, so the view also levels out as it backs away: angle and perspective change together'])


@shot('A11d', 'Isometric Melt', 'SCL1000', was='A11')
def A11d(M):
    ref = M.height * 0.45
    l0, l1 = 300.0, 16.0
    k = max(fit_arc(M, l0 * (l1 / l0) ** q, az, 35.26, (0, 0, ref), fill=0.78) / (l0 * (l1 / l0) ** q)
            for q in (0.0, 0.5, 0.8, 1.0) for az in (45, 52, 60))
    r = SL.orbit_rig(M, az=45, dist=k * l0, target=(0, 0, ref), lens=l0, elev=35.26)
    p = s_land()
    SL.progress_driver(r.cam.data, 'lens', None, LOG(l0, l1), p)
    SL.progress_driver(r.mover, 'location', 0, f'-{k:.5f} * {LOG(l0, l1)}', p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(45.0, 60.0, rad=True), p)
    return dict(what='Opens as a flat isometric drawing of the loader (300 mm from far away), then melts into a wide 16 mm close-up at the same size: the perspective grows out of nothing.',
                recipe=[f'Isometric angle (35.26 deg up, 45 deg round); lens {l0:.0f} -> {l1:.0f} mm in ratio space, slow start, still moving at 20 % at the end',
                        f'Distance = lens x {k:.3f}: {k * l0:.0f} m -> {k * l1:.1f} m, so the loader keeps its size', 'Orbit 45 -> 60 deg on the same curve'])


# =============================================================================== A12b-d rim light versions
def rim_lights(M, base, radius, z, ang_list, size=(2.4, 0.4), energy=1400.0, spread=90.0, aim_z=1.0, color=(1.0, 0.82, 0.62), parent=None):
    aim = SL.empty('CTRL_RimAim', parent=base, loc=(0, 0, aim_z), size=0.2)
    out = []
    for i, ang in enumerate(ang_list):
        a = math.radians(ang)
        q = (radius * math.cos(a), radius * math.sin(a), z)
        L = SL.area_light(f'L_Rim{i + 1}', M.to_world(q), M.to_world((0, 0, aim_z)), energy, size[0], color=color, shape='RECTANGLE')
        L.data.size_y = size[1]
        if hasattr(L.data, 'spread'):
            L.data.spread = math.radians(spread)
        L.parent = parent or base
        L.location = q
        L.rotation_euler = (0, 0, 0)
        SL.track_to(L, aim)
        out.append(L)
    return out


@shot('A12b', 'Rim Light Orbit Loop', 'KX033', was='A12')
def A12b(M):
    stage_off()
    stage(Fill=0.0)
    R5.floor_finish(roughness=0.85, specular=0.12)
    az_cam = 35.0
    t = (0, 0, 1.2)
    d = SL.fit_distance(M, 32, az_cam, 0.6, t, fill=0.84)
    r = SL.orbit_rig(M, az=az_cam, dist=d, height=0.6, target=t, lens=32)
    spin = SL.empty('RIG_LightSpin', parent=r.base, size=0.8, kind='CIRCLE')
    lights = rim_lights(M, r.base, 5.0, 1.7, [az_cam + 180], energy=1300.0, parent=spin)
    SL.anim(spin, 'rotation_euler', 2, [K(1, 0.0, interp='LINEAR'), K(91, 360.0)], cycles='REPEAT_OFFSET')
    return dict(what='The camera holds still while one warm strip light circles the excavator: a black silhouette with a rim, then side light, full front light, side light and back to the silhouette. Frame 90 runs straight into frame 1.',
                recipe=['Stage lights off, floor matte', 'One warm 2.4 x 0.4 m strip light on a 5 m circle, 1.7 m up, aimed at the machine, starting straight behind it',
                        'Light rig turns 360 deg in 90 frames, Linear, Cycles with offset, so the loop is seamless',
                        'Camera locked at 0.6 m, 32 mm'],
                _names={('RIG_LightSpin', 'rotation_euler', 2): ('Light rig', 'deg')})


@shot('A12c', 'Rim Light Breathe Loop', 'KX033', was='A12')
def A12c(M):
    stage_off()
    R5.floor_finish(roughness=0.85, specular=0.12)
    az_cam = 35.0
    t = (0, 0, 1.2)
    d = SL.fit_distance(M, 32, az_cam, 0.6, t, fill=0.86)
    r = SL.orbit_rig(M, az=az_cam, dist=d * 1.08, height=0.6, target=t, lens=32)
    lights = rim_lights(M, r.base, 5.0, 0.25, [az_cam + 180 - 24, az_cam + 180 + 24], energy=1400.0)
    zk = [K(1, 0.25, vel=0, inn=0.5, out=0.5), K(46, 4.6, vel=0, inn=0.5, out=0.5), K(91, 0.25, vel=0, inn=0.5, out=0.5)]
    for L in lights:
        SL.anim(L, 'location', 2, zk, deg=False, cycles='REPEAT')
    SL.anim(r.mover, 'location', 0, [K(1, d * 1.08, vel=0, inn=0.5, out=0.5), K(46, d * 0.98, vel=0, inn=0.5, out=0.5),
                                     K(91, d * 1.08, vel=0, inn=0.5, out=0.5)], deg=False, cycles='REPEAT')
    return dict(what='A12 as a loop: the rim lights rise up the excavator and sink back down while the camera breathes in and out with them. Frame 90 runs straight into frame 1.',
                recipe=['Stage lights off, floor matte', 'Two warm strip lights behind the machine, 24 deg either side, rise 0.25 -> 4.6 m by f46 and sink back by f91 (flat turns, handles 0.5)',
                        'Camera pushes 9 % in and back out on the same beat', 'Both channels Cycles: last key = first key on f91', '32 mm'],
                _names={('L_Rim1', 'location', 2): ('Light height', 'm'), ('L_Rim2', 'location', 2): ('Light height (2)', 'm')})


@shot('A12d', 'Rim Light Profile', 'JLG450AJ', was='A12')
def A12d(M):
    stage_off()
    R5.floor_finish(roughness=0.85, specular=0.12)
    t = (0, 0, 1.0)
    d = SL.fit_distance(M, 35, 90, 0.4, t, fill=0.84)
    r = SL.orbit_rig(M, az=90, dist=d, height=0.4, target=t, lens=35)
    SL.anim(r.cam, 'location', 1, [K(1, 0.9, interp='LINEAR'), K(90, -0.9)], deg=False)
    SL.anim(r.target, 'location', 0, [K(1, -0.5, interp='LINEAR'), K(90, 0.5)], deg=False)
    lights = rim_lights(M, r.base, 4.5, 0.2, [-90.0], size=(6.0, 0.35), energy=2600.0, color=(1.0, 0.93, 0.85))
    SL.anim(lights[0], 'location', 2, [K(1, 0.2, out=0.15), K(90, 3.6, vin=0.2 * 3.4 / 89, inn=0.6)], deg=False)
    return dict(what='The lift in pure side profile from the floor, black against a long white strip light rising behind it: the outline of the boom and platform draws itself from the wheels up.',
                recipe=['Stage lights off, floor matte', 'One 6 x 0.35 m soft white strip light 4.5 m behind the far side, rising 0.2 -> 3.6 m on Landing 1',
                        'Camera 0.4 m up, square to the side, trucking 1.8 m along the lift (Linear)', '35 mm'],
                _names={('L_Rim1', 'location', 2): ('Light height', 'm'), (r.cam.name, 'location', 1): ('Truck', 'm')})


# =============================================================================== A13 white light, dark background, depth of field
def shadow_reveal(M, light_h, light_back, visible=False, lens=50, fstop=1.4):
    stage(Key=0.55, Fill=0.65, Top=0.4, Rim_L=0.6, Rim_R=0.6)
    dark_world()
    pos = (9.8, 3.6, 1.5)
    az_cam = math.degrees(math.atan2(pos[1], pos[0]))
    a = math.radians(az_cam + 180)
    lp = (light_back * math.cos(a), light_back * math.sin(a), light_h)
    L = SL.area_light('L_White', M.to_world(lp), M.to_world((0, 0, 1.0)), 5500.0 * (light_back / 14.0) ** 2, 1.8, color=(1.0, 1.0, 1.0))
    if hasattr(L.data, 'spread'):
        L.data.spread = math.radians(55)
    if hasattr(L.data, 'use_shadow_jitter'):
        L.data.use_shadow_jitter = True
    r = SL.tripod_rig(M, pos, look_at=(0.2, 0, 1.0), lens=lens)
    p = PR.progress('landing', 1)
    SL.progress_driver(r.head, 'rotation_euler', 0, LERP(-30.0, 2.0, rad=True), p)
    SL.progress_driver(r.tripod, 'location', 2, LERP(1.5, 0.8), p)
    near = 1.5 / math.sin(math.radians(30))
    far = math.hypot(pos[0] - 0.2, pos[1])
    SL.use_dof(r, fstop=fstop, distance=near)
    SL.progress_driver(r.cam.data, 'dof.focus_distance', None, f'1.0 / ({1 / near:.5f} + ({1 / far - 1 / near:.5f}) * p)', p)
    if visible:
        glow_disc('L_White_Glow', M.to_world(lp), 2.6, 30.0, r.cam)
    return r, near, far


@shot('A13', 'Shadow Reveal', 'JLG450AJ', was='A13 r5', status='tweak')
def A13(M):
    r, near, far = shadow_reveal(M, 2.6, 14.0)
    return dict(what="Opens on the lift's long soft shadow, in focus on the floor; tilts up the shadow and sinks low while focus follows, ending sharp on the lift against black.",
                recipe=['One white light (1.8 m disc) low behind the lift, 14 m back and 2.6 m up: a long shadow with softer edges than the sun; stage lights raised so the lift keeps its colour',
                        'Background all dark', f'50 mm f/1.4: focus follows the move from the shadow ({near:.1f} m) to the lift ({far:.1f} m), in diopters on the same Progress curve',
                        'Tilt 30 deg down -> 2 deg up while sinking 1.5 -> 0.8 m, one Progress curve on Landing 1'])


@shot('A13b', 'Shadow Reveal, Light in Frame', 'JLG450AJ', was='A13')
def A13b(M):
    r, near, far = shadow_reveal(M, 4.6, 14.0, visible=True)
    return dict(what='The same reveal with the light itself in the shot: as the camera tilts up, a white light rises into view just over the lift, which stands in silhouette below it.',
                recipe=['White light 14 m behind and 4.6 m up, shown as a glowing disc so it reads as the source; shadows a little shorter and still soft',
                        f'50 mm f/1.4, focus follows from the shadow ({near:.1f} m) to the lift ({far:.1f} m)', 'Same move as A13 (Landing 1)'])


@shot('A13c', 'Shadow Reveal, Spotlight', 'KX033', was='A13')
def A13c(M):
    stage(Key=0.4, Fill=0.5, Top=0.3, Rim_L=0.5, Rim_R=0.5)
    dark_world()
    az_cam = 25.0
    a = math.radians(az_cam + 180)
    lp = (9.0 * math.cos(a), 9.0 * math.sin(a), 6.0)
    S = spot('L_Spot', M.to_world(lp), 5200.0, 52.0, blend=0.75, soft=0.45)
    if hasattr(S.data, 'use_shadow_jitter'):
        S.data.use_shadow_jitter = True
    aim = SL.empty('CTRL_SpotAim', loc=M.to_world((0, 0, 0.6)), size=0.2)
    SL.track_to(S, aim)
    t = (0, 0, 1.1)
    d0, d1 = 10.5, 6.6
    r = SL.orbit_rig(M, az=az_cam, dist=d0, height=0.35, target=t, lens=35)
    p = PR.progress('landing', 1)
    SL.progress_driver(r.mover, 'location', 0, LOG(d0, d1), p)
    SL.use_dof(r, fstop=1.4, distance=2.0)
    expr = f'1.0 / ((1.0 - p) * 0.5 + p / sqrt(pow({LOG(d0, d1)}, 2) + 0.5625))'
    SL.progress_driver(r.cam.data, 'dof.focus_distance', None, expr, p)
    return dict(what='From the floor inside the excavator\'s shadow: a white spotlight behind it pools light on the floor, and the camera pushes up the shadow while focus moves from the near floor to the machine.',
                recipe=['White spotlight 9 m behind and 6 m up, 52 deg cone with a very soft edge, 0.45 m source for soft-edged shadows; background dark',
                        f'Camera 0.35 m up, pushes {d0} -> {d1} m in ratio space on Landing 1', '35 mm f/1.4: focus 2 m (the shadow at your feet) -> the machine, on the push curve'])


# =============================================================================== A16 fixed + three more cut sequences
SIZZLE = list(R5.SIZZLE[:8]) + [(-50, 5.5, 6.5, 24, (0.3, 0, 0.6))]


def cut_sequence(M, setups, lengths, focus_obj=False, fstop=None, drift=3.0, push=0.96):
    """One camera, Constant keys between set-ups (az, dist, height, lens, target), a Linear drift and push inside each."""
    az0, d0, h0, l0, t0 = setups[0]
    r = SL.orbit_rig(M, az=az0, dist=d0, height=h0, target=(0, 0, 1.2), lens=l0)
    orb, dis, hei, lens, tx, ty, tz_ = [], [], [], [], [], [], []
    f = 1
    for i, ((az, d, h, ln, tg), n) in enumerate(zip(setups, lengths)):
        f0, f1 = f, f + n - 1
        tgt = M.P(tg) if isinstance(tg, str) else Vector(tg)
        dr = drift if i % 2 == 0 else -drift
        orb += [K(f0, az, interp='LINEAR'), K(f1, az + dr, interp='CONSTANT')]
        dis += [K(f0, d, interp='LINEAR'), K(f1, d * push, interp='CONSTANT')]
        hei += [K(f0, h, interp='CONSTANT')]
        lens += [K(f0, ln, interp='CONSTANT')]
        tx += [K(f0, tgt.x, interp='CONSTANT')]
        ty += [K(f0, tgt.y, interp='CONSTANT')]
        tz_ += [K(f0, tgt.z, interp='CONSTANT')]
        f = f1 + 1
    SL.anim(r.orbit, 'rotation_euler', 2, orb)
    SL.anim(r.cam, 'location', 0, dis, deg=False)
    SL.anim(r.cam, 'location', 2, hei, deg=False)
    SL.anim(r.cam.data, 'lens', 0, lens)
    for i, ks in enumerate((tx, ty, tz_)):
        SL.anim(r.target, 'location', i, ks, deg=False)
    if focus_obj:
        SL.use_dof(r, fstop=fstop or 2.0, focus=r.target)
    return r


@shot('A16', 'Sizzle Cuts', 'KX033', was='A16 r5', status='tweak', mb_pos='START')
def A16(M):
    cut_sequence(M, SIZZLE, [10] * 9)
    return dict(what='Nine angles, ten frames each: wide, low side, high rear, the bucket, worm\'s-eye, the boom logo, overhead, side, and now a high front corner, so the loop from frame 90 back to frame 1 is a hard cut like the rest.',
                recipe=['Last set-up changed from a hero angle (too close to the first) to high above the front-right corner, 24 mm',
                        'Every set-up channel Constant: the camera jumps every 10 frames', 'Inside each set-up a Linear 3 deg drift and a 4 % push, alternating direction',
                        'Lens per set-up: 24 to 85 mm; Shutter Position Start so the cut frames stay sharp'])


RHYTHM = [  # JLG 450AJ
    (35, 13.0, 1.7, 35, (0, 0, 1.0)), (100, 6.5, 0.4, 24, (0, 0, 1.0)), (180, 10.0, 4.5, 35, (0, 0, 0.8)),
    (20, 4.6, 1.3, 50, 'platform'), (-60, 7.0, 0.3, 24, (0, 0, 1.2)), (140, 5.2, 2.6, 85, 'hood'),
    (-120, 9.0, 5.5, 28, (0, 0, 0.6)), (80, 4.4, 1.6, 85, 'console'), (-25, 6.4, 0.9, 35, 'wheels'),
    (60, 9.0, 3.2, 50, (0, 0, 1.0)), (-90, 5.0, 1.6, 24, 'boom'), (205, 6.5, 0.5, 28, (0, 0, 1.2)),
]
RHYTHM_LEN = [16, 13, 11, 9, 8, 7, 6, 5, 5, 4, 3, 3]


@shot('A16b', 'Rhythm Cuts', 'JLG450AJ', was='A16', mb_pos='START')
def A16b(M):
    cut_sequence(M, RHYTHM, RHYTHM_LEN)
    return dict(what='Twelve angles on the lift, each cut shorter than the last: 16 frames down to 3, so the edit builds to a flurry and then loops back to the long wide shot.',
                recipe=['Cut lengths 16, 13, 11, 9, 8, 7, 6, 5, 5, 4, 3, 3 frames', 'Same rig as A16: Constant keys, a 3 deg drift and 4 % push inside each set-up',
                        'Neighbouring set-ups always change side, height or lens (last to first included); Shutter Position Start'])


DETAILS = [  # SCL1000
    (20, 4.0, 0.55, 100, 'bucket'), (95, 3.6, 0.45, 85, 'tracks'), (60, 3.6, 1.8, 135, 'hood'),
    (110, 3.3, 0.9, 135, 'decal_side'), (-40, 3.8, 1.1, 85, 'arms'), (160, 4.2, 1.6, 100, 'body'),
    (-100, 3.6, 0.4, 85, 'tracks'), (-60, 6.5, 2.4, 50, (0, 0, 0.6)),
]


@shot('A16c', 'Detail Cuts', 'SCL1000', was='A16', mb_pos='START')
def A16c(M):
    cut_sequence(M, DETAILS, [11, 11, 11, 11, 11, 11, 12, 12], focus_obj=True, fstop=2.0, drift=2.0, push=0.94)
    return dict(what='Long-lens close-ups of the loader cut on the beat: bucket edge, tracks, hood, logo, arm pivot, rear, tracks again, then a wider high angle. Each one has a razor-thin focus with the rest melting away.',
                recipe=['Eight set-ups of 11-12 frames at 85-135 mm, f/2, focus locked to the aim point so every detail is sharp',
                        'Inside each set-up a 2 deg drift and a 6 % push', 'Constant keys between set-ups; Shutter Position Start'],
                look=dict(bokeh_max_size=120.0))


WHIPS = [  # KX033
    (30, 9.5, 1.6, 35, (0, 0, 1.2)), (110, 6.0, 0.5, 24, (0, 0, 1.1)), (200, 9.0, 4.0, 35, (0, 0, 1.0)),
    (-30, 5.4, 0.4, 24, (0, 0, 1.3)), (70, 3.64, 2.4, 85, 'decal_boom'), (-100, 7.0, 1.2, 28, (0, 0, 1.2)),
]


@shot('A16d', 'Whip Cuts', 'KX033', was='A16', mb_pos='START')
def A16d(M):
    n, W, v = 15, 40.0, 14.0
    az0, d0, h0, l0, t0 = WHIPS[0]
    r = SL.orbit_rig(M, az=az0, dist=d0, height=h0, target=(0, 0, 1.2), lens=l0, shake=True)
    orb, dis, hei, lens, tx, ty, tz_, pan = [], [], [], [], [], [], [], []
    for i, (az, d, h, ln, tg) in enumerate(WHIPS):
        f0, f1 = 1 + i * n, i * n + n
        tgt = M.P(tg) if isinstance(tg, str) else Vector(tg)
        orb += [K(f0, az, interp='CONSTANT')]
        dis += [K(f0, d, interp='LINEAR'), K(f1, d * 0.97, interp='CONSTANT')]
        hei += [K(f0, h, interp='CONSTANT')]
        lens += [K(f0, ln, interp='CONSTANT')]
        tx += [K(f0, tgt.x, interp='CONSTANT')]
        ty += [K(f0, tgt.y, interp='CONSTANT')]
        tz_ += [K(f0, tgt.z, interp='CONSTANT')]
        pan += [K(f0, W, vout=-v, out=0.3), K(f0 + 4, -2.5, vel=0, inn=0.5, out=0.5), K(f0 + 8, 0.0, vel=0, inn=0.5, out=0.5),
                K(f1 - 4, 0.0, vel=0, out=0.5), K(f1 + 0.6, -W - 8.0, vin=-v, inn=0.35, interp='CONSTANT')]
    SL.anim(r.orbit, 'rotation_euler', 2, orb)
    SL.anim(r.mover, 'location', 0, dis, deg=False)
    SL.anim(r.mover, 'location', 2, hei, deg=False)
    SL.anim(r.cam.data, 'lens', 0, lens)
    for i, ks in enumerate((tx, ty, tz_)):
        SL.anim(r.target, 'location', i, ks, deg=False)
    SL.anim(r.cam, 'rotation_euler', 1, pan)
    return dict(what='Six angles joined by whip pans: each shot ends by whipping away and the next one whips in from the same direction, so every cut hides inside the motion blur.',
                recipe=['Six set-ups of 15 frames, Constant keys between them', 'Pan on the camera: whips in from 40 deg (14 deg/frame), overshoots 2.5 deg, settles by frame 8, holds, whips out the same way over the last 4 frames',
                        'Shutter Position Start, so the blur on the whip frames never mixes two set-ups', 'Lens per set-up 24-85 mm'],
                _names={(r.cam.name, 'rotation_euler', 1): ('Whip pan', 'deg')})


# =============================================================================== A17 Scan Line
@shot('A17', 'Scan Line', 'KX033')
def A17(M):
    keep = {}
    for n in STAGE_LIGHTS:
        o = bpy.data.objects.get(n)
        if o is not None:
            keep[n] = o.data.energy
    stage_off()
    dark_world()
    t = (0, 0, 1.25)
    az_cam = 32.0
    d = SL.fit_distance(M, 35, az_cam, 1.5, t, fill=0.82)
    r = SL.orbit_rig(M, az=az_cam, dist=d * 1.05, height=1.5, target=t, lens=35)
    p = PR.progress('landing', 1)
    SL.progress_driver(r.mover, 'location', 0, LOG(d * 1.05, d * 0.97), p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(az_cam, az_cam - 5.0, rad=True), p)
    # one light from the left side; a card between it and the machine slides down, so the light reveals the
    # machine from the top down; a flattened spot from the same point draws a bright line along the card's edge
    a = math.radians(95.0)
    lp = Vector((7.0 * math.cos(a), 7.0 * math.sin(a), 2.0))
    hd = Vector((-math.cos(a), -math.sin(a), 0.0))
    cpos = lp + hd * 3.2
    top0, top1 = 2.8, 0.55
    curtain = SL.empty('CTRL_Curtain', parent=r.base, loc=(cpos.x, cpos.y, top0), rot=(0, 0, a + math.pi / 2), size=0.4)
    me = bpy.data.meshes.new('PROP_CurtainCard')
    me.from_pydata([(-7, 0, -7), (7, 0, -7), (7, 0, 0), (-7, 0, 0)], [], [(0, 1, 2, 3)])
    card = bpy.data.objects.new('PROP_CurtainCard', me)
    SL.coll('STAGE_Props').objects.link(card)
    card.parent = curtain
    card.data.materials.append(SL.plain_material('PROP_Black', (0.0, 0.0, 0.0), 1.0))
    card.visible_camera = False
    for attr in ('visible_diffuse', 'visible_glossy', 'visible_transmission', 'visible_volume_scatter'):
        if hasattr(card, attr):
            setattr(card, attr, False)
    zs = [K(1, top0), K(8, top0, vel=0, out=0.2, interp='LINEAR'), K(62, top1), K(66, -0.6)]
    SL.anim(curtain, 'location', 2, zs, deg=False)
    aim = SL.empty('CTRL_LightAim', parent=r.base, loc=(0, 0, 1.2), size=0.2)
    key = spot('L_Curtain', M.to_world(lp), 3600.0, 50.0, blend=0.04, soft=0.03)
    SL.track_to(key, aim)
    scan = spot('L_Scan', M.to_world(lp), 9000.0, 100.0, blend=0.02, soft=0.02)
    scan.scale = (1.0, 0.012, 1.0)
    SL.track_to(scan, curtain)
    SL.anim(scan.data, 'energy', 0, [K(1, 0.0, out=0.3), K(8, 9000.0, inn=0.3), K(60, 9000.0, out=0.4), K(66, 0.0, inn=0.4)], deg=False)
    for n, e in keep.items():
        o = bpy.data.objects[n]
        SL.anim(o.data, 'energy', 0, [K(1, 0.0), K(62, 0.0, vel=0, out=0.4), K(82, e, vel=0, inn=0.6)], deg=False)
    return dict(what='Total darkness, then a bright line of white light scans down the excavator from above the cab to the floor; everything above the line stays lit, so the machine is revealed top to bottom. Then the stage lights fade up.',
                recipe=['One light from the left side; a black card between it (hidden from the camera) slides down from f8 to f62 (Linear), so the lit area grows from the top down',
                        'A spotlight from the same point, squashed flat (scale 1 x 0.012) and aimed at the card edge, draws the bright scan line exactly on the light edge',
                        'Stage lights fade up f62-f82; camera pushes 8 % and drifts 5 deg on one Landing 1 curve, 35 mm'],
                _names={('CTRL_Curtain', 'location', 2): ('Scan height (card edge)', 'm')})


# =============================================================================== A18 Lights On
@shot('A18', 'Lights On', 'SCL1000')
def A18(M):
    dark_world()
    S = max(M.length, M.height * 1.6, 3.5)
    tgt = M.to_world((0, 0, M.height * 0.45))

    def place(az, el, dist):
        a, e = math.radians(az), math.radians(el)
        q = Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e))) * dist
        return M.to_world((q.x, q.y, q.z + M.height * 0.45))

    k = 520.0 * (2.0 * S / 9.0) ** 2
    spec = [('L_On_RimL', place(150, 32, 1.9 * S), 0.75 * k * (1.9 / 2.0) ** 2 * 1.4, 0.6 * S, 'DISK', 8, True),
            ('L_On_RimR', place(-150, 32, 1.9 * S), 0.65 * k * (1.9 / 2.0) ** 2 * 1.4, 0.6 * S, 'DISK', 20, True),
            ('L_On_Top', M.to_world((0, 0, M.height + 1.6 * S)), 0.30 * k, 1.6 * S, 'RECTANGLE', 34, False),
            ('L_On_Key', place(42, 48, 2.0 * S), k, 0.85 * S, 'DISK', 50, False),
            ('L_On_Fill', place(-55, 22, 2.3 * S), 0.22 * k * (2.3 / 2.0) ** 2, 1.4 * S, 'DISK', 64, False)]
    stage_off()
    names = {}
    for name, pos, e, size, shape, f_on, flicker in spec:
        L = SL.area_light(name, pos, M.to_world((0, 0, M.height * 0.45 if name != 'L_On_Top' else 0.0)), e, size, shape=shape,
                          color=(0.9, 0.95, 1.0) if 'Rim' in name else (1, 1, 1))
        ks = [K(1, 0.0, interp='CONSTANT'), K(f_on, e, interp='CONSTANT')]
        if flicker:
            ks += [K(f_on + 1, e * 0.12, interp='CONSTANT'), K(f_on + 2, e * 0.8, interp='CONSTANT'), K(f_on + 3, e * 0.2, interp='CONSTANT'),
                   K(f_on + 4, e, interp='CONSTANT')]
        SL.anim(L.data, 'energy', 0, ks, deg=False)
    t = (0.1, 0, M.height * 0.45)
    d = SL.fit_distance(M, 35, 40, 1.3, t, fill=0.8)
    r = SL.orbit_rig(M, az=40, dist=d * 1.08, height=1.3, target=t, lens=35)
    p = PR.progress('landing', 1)
    SL.progress_driver(r.mover, 'location', 0, LOG(d * 1.08, d * 0.97), p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(40.0, 34.0, rad=True), p)
    return dict(what='Pitch black, then the studio switches on light by light with a clunk: one rim flickers on, then the other, then the top light, the key and the fill, until the loader stands fully lit.',
                recipe=['Five lights placed like the review stage, all at zero', 'On (Constant keys): rim left f8 and rim right f20 (each flickers for 4 frames), top f34, key f50, fill f64',
                        'Camera pushes 10 % in ratio space and drifts 6 deg on one Landing 1 curve', '35 mm'])


# =============================================================================== A19 Searchlight
@shot('A19', 'Searchlight', 'KX033')
def A19(M):
    stage_off()
    stage(Fill=0.0)
    dark_world()
    lp = (7.0, 9.0, 10.0)
    S = spot('L_Search', M.to_world(lp), 45000.0, 22.0, blend=0.3, soft=0.15)
    base = SL.empty('RIG_SearchBase', loc=M.C, rot=(0, 0, M.heading), size=0.3)
    aim = SL.empty('CTRL_SearchAim', parent=base, size=0.3)
    SL.track_to(S, aim)
    ys = [K(1, 10.0, vout=-0.2, out=0.4), K(40, -2.6, vel=0, inn=0.45, out=0.45), K(58, 0.6, vel=0, inn=0.5, out=0.5), K(72, 0.0, vel=0, inn=0.5)]
    SL.anim(aim, 'location', 1, ys, deg=False)
    SL.anim(aim, 'location', 0, [K(1, -3.0, out=0.4), K(40, 0.8, inn=0.4, out=0.5), K(72, 0.0, inn=0.5)], deg=False)
    SL.anim(aim, 'location', 2, [K(1, 0.0)], deg=False)
    t = (0, 0, 1.3)
    d = SL.fit_distance(M, 28, 22, 1.6, t, fill=0.66)
    r = SL.orbit_rig(M, az=22, dist=d, height=1.6, target=t, lens=28)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, 22), K(90, 30)], interp='LINEAR')
    return dict(what='A searchlight beam cuts through haze and sweeps the dark floor, slides past the excavator, swings back and settles on it.',
                recipe=['Stage dark, thin haze in the air so the beam shows', 'Spotlight 22 deg, high above the front-left, following an aim point that sweeps 10 m across the floor',
                        'Aim point: past the machine by f40, back by f58, settles on it at f72 (an overshoot-and-settle on the beam)', 'Camera wide at 28 mm, Linear 8 deg drift'],
                look=dict(world_haze=0.012, volumetric_tile_size='2', volumetric_samples=128, taa_render_samples=64),
                _names={('CTRL_SearchAim', 'location', 0): ('Beam X (fwd)', 'm'), ('CTRL_SearchAim', 'location', 1): ('Beam Y (left)', 'm')})


# =============================================================================== A20 Bokeh Detail
@shot('A20', 'Bokeh Detail', 'KX033')
def A20(M):
    stage(Key=0.8, Fill=0.6, Top=0.6, Rim_L=0.8, Rim_R=0.8)
    dc = M.P('decal_boom')
    t = (dc.x, dc.y, dc.z)
    r = SL.orbit_rig(M, az=60, dist=6.2, height=2.4, target=t, lens=135, pivot=(dc.x, dc.y))
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, 60), K(90, 80)], interp='LINEAR')
    SL.use_dof(r, fstop=1.4, focus=r.target)
    r.cam.data.dof.aperture_blades = 0
    rnd = random.Random(7)
    mats = [emission_material(f'BOKEH_{i}', s, c) for i, (s, c) in enumerate(((40.0, (1.0, 0.95, 0.88)), (28.0, (0.85, 0.92, 1.0)), (60.0, (1.0, 0.82, 0.6))))]
    coll = SL.coll('STAGE_Props')
    mesh = bpy.data.meshes.new('BOKEH_Sphere')
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=1.0)
    bm.to_mesh(mesh)
    bm.free()
    mid = math.radians(70)
    back = Vector((-math.cos(mid), -math.sin(mid), 0))
    side = Vector((-math.sin(mid), math.cos(mid), 0))
    for i in range(110):
        D = rnd.uniform(16, 46)
        L = rnd.uniform(-18, 18)
        z = rnd.uniform(0.15, 3.6)
        q = Vector(t) + back * D + side * L
        o = bpy.data.objects.new(f'PROP_Bokeh{i:03d}', mesh.copy())
        o.data.materials.append(mats[rnd.randrange(3)])
        o.location = M.to_world((q.x, q.y, z))
        s = rnd.uniform(0.04, 0.09)
        o.scale = (s, s, s)
        o.visible_shadow = False
        coll.objects.link(o)
    return dict(what='Tight on the boom logo at 135 mm, wide open: a field of small lights far behind the excavator turns into large soft discs that drift across the frame as the camera arcs round.',
                recipe=['135 mm f/1.4, round aperture, focus locked on the logo', '110 small lights 16-46 m behind (warm, cool and neutral white), out of focus into bokeh discs',
                        'Orbit 60 -> 80 deg round the logo, Linear, 6.2 m away'],
                look=dict(bokeh_max_size=200.0))


# =============================================================================== A21 Tilt-Shift Orbit
@shot('A21', 'Tilt-Shift Orbit', 'SCL1000')
def A21(M):
    t = (0, 0, M.height * 0.35)
    d = max(fit_arc(M, 50, az, 42, t, fill=0.62) for az in (20, 45, 70))
    r = SL.orbit_rig(M, az=20, dist=d, target=t, lens=50, elev=42)
    SL.anim(r.orbit, 'rotation_euler', 2, [K(1, 20), K(90, 70)], interp='LINEAR')
    SL.use_dof(r, fstop=0.06, focus=r.target)
    return dict(what='The loader turns into a toy: seen from high up with an impossibly wide aperture, only a thin band across the machine is sharp and the floor above and below melts away, like a miniature.',
                recipe=['50 mm at f/0.06 (a huge virtual aperture), focus on the machine', 'Arc rig 42 deg above the floor, orbit 20 -> 70 deg Linear',
                        'The sharp band follows the floor at the machine, so the blur grows toward the top and bottom of the frame'],
                look=dict(bokeh_max_size=160.0))


# =============================================================================== A22 Blur Cuts
@shot('A22', 'Blur Cuts', 'JLG450AJ', mb_pos='START')
def A22(M):
    t = Vector((0.2, 0, 1.0))
    ups = [(30.0, 1.6, 50.0, 6.0, 0.88), (112.0, 0.5, 35.0, -5.0, 0.86), (-40.0, 3.5, 50.0, 6.0, 0.86)]
    starts, ends = [1, 33, 65], [32, 64, 90]
    r = SL.orbit_rig(M, az=ups[0][0], dist=10.0, height=ups[0][1], target=tuple(t), lens=ups[0][2])
    orb, dis, hei, lens, inv = [], [], [], [], []
    for (az, h, ln, dr, fill), f0, f1 in zip(ups, starts, ends):
        d = SL.fit_orbit(M, ln, [az, az + dr], h, tuple(t), fill=fill)
        orb += [K(f0, az, interp='LINEAR'), K(f1, az + dr, interp='CONSTANT')]
        dis += [K(f0, d, interp='CONSTANT')]
        hei += [K(f0, h, interp='CONSTANT')]
        lens += [K(f0, ln, interp='CONSTANT')]
        inv += [K(f0, 1.0 / (cam_pos(az + dr * 0.5, d, h) - t).length, interp='CONSTANT')]
    SL.anim(r.orbit, 'rotation_euler', 2, orb)
    SL.anim(r.cam, 'location', 0, dis, deg=False)
    SL.anim(r.cam, 'location', 2, hei, deg=False)
    SL.anim(r.cam.data, 'lens', 0, lens)
    c = ctrl('CTRL_Blur', b=0.0, inv=0.1)
    SL.anim(c, '["b"]', 0, [K(1, 0.0), K(22, 0.0, vel=0, out=0.55), K(32, 1.0, inn=0.25, interp='CONSTANT'), K(33, 1.0, vel=0, out=0.25),
                             K(42, 0.0, vel=0, inn=0.55), K(54, 0.0, vel=0, out=0.55), K(64, 1.0, inn=0.25, interp='CONSTANT'),
                             K(65, 1.0, vel=0, out=0.25), K(74, 0.0, vel=0, inn=0.55)], deg=False)
    SL.anim(c, '["inv"]', 0, inv, deg=False)
    SL.use_dof(r, fstop=1.4, distance=10.0)
    multi_driver(r.cam.data, 'dof.focus_distance', None, '1.0 / (inv + b * (2.5 - inv))',
                 [('b', c, '["b"]'), ('inv', c, '["inv"]')])
    return dict(what='Three angles on the lift joined by focus instead of cuts: each shot racks out to a full blur, the angle changes inside the blur, and the next one racks back in.',
                recipe=['Angles: front three-quarter at 50 mm, low rear side at 35 mm, high front-right at 50 mm, each with a slow Linear drift',
                        'Blur: rack out over 10 frames (speeding up), change angle on the blurred frame (Constant keys), rack in over 9 frames (slowing down)',
                        '50 / 35 mm at f/1.4; focus in diopters between the subject and 0.4 m; Shutter Position Start'],
                look=dict(bokeh_max_size=160.0),
                _names={('CTRL_Blur', '["b"]', 0): ('Blur', ''), ('CTRL_Blur', '["inv"]', 0): ('Focus (1/m)', '')})


# =============================================================================== A23 Rise Over Wall
@shot('A23', 'Rise Over Wall', 'KX033')
def A23(M):
    az = 30.0
    a = math.radians(az)
    wall_d = 4.6
    SL.add_prop(M, 'wall', (wall_d * math.cos(a), wall_d * math.sin(a)), az + 90.0, dims=(8.0, 0.3, 2.4))
    r = SL.free_camera(M, lens=35, target=(0.0, 0.0, 1.1))
    r.cam.parent = r.base
    c0 = Vector((8.2 * math.cos(a), 8.2 * math.sin(a), 0.9))
    c1 = Vector((7.2 * math.cos(a), 7.2 * math.sin(a), 4.6))
    r.cam.location = c0
    p = PR.progress('landing', 1)
    for i in range(3):
        SL.progress_driver(r.cam, 'location', i, LERP(c0[i], c1[i]), p)
    return dict(what='Starts on a blank concrete wall, then cranes straight up and over it like a drone: the wall\'s top edge drops through the frame and the excavator appears beyond it.',
                recipe=['Wall 8 x 2.4 m, 4.6 m in front of the machine; camera 3.6 m behind the wall', 'Camera rises 0.9 -> 4.6 m and creeps 1 m forward on one Progress curve (Landing 1), aimed at the machine the whole time',
                        '35 mm'])


ORDER = ['A13', 'A16', 'A9b', 'A10b', 'A10c', 'A10d', 'A11b', 'A11c', 'A11d', 'A12b', 'A12c', 'A12d', 'A13b', 'A13c',
         'A16b', 'A16c', 'A16d', 'A17', 'A18', 'A19', 'A20', 'A21', 'A22', 'A23']
