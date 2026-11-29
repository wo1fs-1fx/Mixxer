"""
shots_r12.py - round 12 of Machine Shot Lab.

From your round-11 notes: see-through glowing light pillars, the floor lights handing over to a light above the
machine, A54 with a cleaner end, the A38 cut loops without the stall in the middle of each set-up, A39-6 with reversed
and smoother zooms, A48 drastic cuts / smooth loop / cuts on the zooms, more A50 slingshots, two sets of light-chase
shots lit from above (A53-5 style and A53-8 cut style), orthographic shots, and 270-frame inspection and flashlight
flights. The cut-shot iterations are in shots_r12c.py.
"""
import math
from mathutils import Vector, Matrix
import bpy
from . import shotlab as SL
from .shotlab import K, LOG, LERP
from . import shots_r6 as R6
from . import shots_r7 as R7
from . import shots_r8 as R8
from . import shots_r9 as R9
from . import shots_r10 as R10
from . import shots_r11 as R11
from . import shots_r11b as R11B

ROUND = 12
SHOTS = {}
TWO_PI = 2.0 * math.pi
sstep = R9.sstep
BANK, FPV_NAMES, LEAN = R9.BANK, R9.FPV_NAMES, R11.LEAN
WARM = R11.WARM
COOL = (0.86, 0.92, 1.0)
A_ = R10.A_


def shot(sid, title, machine, base, note, family='A', props=(), mb_pos='CENTER', kind='iteration', frames=90, batch=None):
    def deco(fn):
        SHOTS[sid] = dict(id=sid, fn=fn, title=title, machine=machine, family=family, res=(1280, 720), group=None,
                          panel=None, props=props, mb_pos=mb_pos, was=base, status=kind, base=base, note=note, frames=frames,
                          batch=batch)
        return fn
    return deco


# =============================================================================== see-through light: emissive, transparent
BEAM_K = 0.12          # visible-cone brightness scale (round-12 tests: 1.0 fogged the frame; the shafts should be faint)
PILLAR_K = 0.03        # see-through pillar glow scale (1.0 = solid white tubes)
NEAR_FADE = (1.2, 4.5)  # cones fade out when the camera is closer than this (m), so it never flies into a wall of haze


def beam_material(name, strength, v_lo=0.55, v_hi=1.0, out_lo=1.0, out_hi=0.0, core_pow=1.6, near=None):
    """A glow you can see through: emission added on top of a transparent surface (Blended), brightest where you look
    through the middle of the shape and fading at its edges (facing falloff), with a fade along its height (generated Z
    mapped v_lo..v_hi -> out_lo..out_hi), and (near=(d0, d1)) faded out close to the camera. Brightness and tint come
    from the object's colour, so it can be keyed."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    em = nt.nodes.new('ShaderNodeEmission')
    oi = nt.nodes.new('ShaderNodeObjectInfo')
    nt.links.new(oi.outputs['Color'], em.inputs['Color'])
    lw = nt.nodes.new('ShaderNodeLayerWeight')
    lw.inputs['Blend'].default_value = 0.5
    inv = nt.nodes.new('ShaderNodeMapRange')
    inv.inputs['From Min'].default_value, inv.inputs['From Max'].default_value = 0.0, 1.0
    inv.inputs['To Min'].default_value, inv.inputs['To Max'].default_value = 1.0, 0.0
    nt.links.new(lw.outputs['Facing'], inv.inputs['Value'])
    pw = nt.nodes.new('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = core_pow
    nt.links.new(inv.outputs['Result'], pw.inputs[0])
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    vf = nt.nodes.new('ShaderNodeMapRange'); vf.interpolation_type = 'SMOOTHSTEP'
    vf.inputs['From Min'].default_value, vf.inputs['From Max'].default_value = v_lo, v_hi
    vf.inputs['To Min'].default_value, vf.inputs['To Max'].default_value = out_lo, out_hi
    nt.links.new(sep.outputs['Z'], vf.inputs['Value'])
    mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'
    nt.links.new(pw.outputs[0], mul.inputs[0]); nt.links.new(vf.outputs['Result'], mul.inputs[1])
    mul2 = nt.nodes.new('ShaderNodeMath'); mul2.operation = 'MULTIPLY'; mul2.inputs[1].default_value = strength
    nt.links.new(mul.outputs[0], mul2.inputs[0])
    last = mul2
    if near:
        cd = nt.nodes.new('ShaderNodeCameraData')
        nf = nt.nodes.new('ShaderNodeMapRange'); nf.interpolation_type = 'SMOOTHSTEP'
        nf.inputs['From Min'].default_value, nf.inputs['From Max'].default_value = near
        nf.inputs['To Min'].default_value, nf.inputs['To Max'].default_value = 0.0, 1.0
        nt.links.new(cd.outputs['View Distance'], nf.inputs['Value'])
        mul3 = nt.nodes.new('ShaderNodeMath'); mul3.operation = 'MULTIPLY'
        nt.links.new(mul2.outputs[0], mul3.inputs[0]); nt.links.new(nf.outputs['Result'], mul3.inputs[1])
        last = mul3
    nt.links.new(last.outputs[0], em.inputs['Strength'])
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
    if hasattr(m, 'use_backface_culling'):
        m.use_backface_culling = False
    return m


def open_tube(name, r_bot, r_top, segs=32):
    """Unit-height open tube (or cone, r_bot != r_top) with its origin at the bottom; no caps, so it reads as a shaft."""
    me = bpy.data.meshes.new(name)
    verts, faces = [], []
    for k in range(segs):
        a = TWO_PI * k / segs
        verts += [(r_bot * math.cos(a), r_bot * math.sin(a), 0.0), (r_top * math.cos(a), r_top * math.sin(a), 1.0)]
    for k in range(segs):
        a0, a1 = 2 * k, 2 * ((k + 1) % segs)
        faces.append((a0, a1, a1 + 1, a0 + 1))
    me.from_pydata(verts, [], faces)
    me.update()
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    SL.coll('STAGE').objects.link(o)
    o.visible_shadow = False
    return o


def key_color(obj, keys, color=WARM, interp='LINEAR'):
    """Key the object's colour (the beam brightness x tint) from (frame, level) pairs."""
    for i in range(3):
        SL.anim(obj, 'color', i, [K(f, color[i] * v, interp=interp) for f, v in keys], deg=False)


def light_pillar2(M, name, x, y, f_up, h=2.8, rise=7, energy=60.0, color=WARM, glow=5.0, f_down=None, fall=6, face=(0.0, 0.0), radius=0.13):
    """R11's light pillar made see-through: a wide open tube that glows from inside (transparent, brightest through the
    middle, fading to nothing at the top), plus the vertical strip light that does the lighting. Grows from the floor."""
    tube = open_tube(name + '_Beam', radius, radius * 0.85, segs=28)
    tube.location = M.to_world((x, y, 0.0))
    tube.data.materials.append(beam_material(name + '_Glow', glow * PILLAR_K, v_lo=0.35, v_hi=1.0, out_lo=1.0, out_hi=0.0, near=(0.4, 1.6)))
    tube.color = (*color, 1.0)
    L = SL.area_light(name, M.to_world((x, y, h / 2.0)), M.to_world((face[0], face[1], h / 2.0)), 0.0, 0.12, color=color, shape='RECTANGLE')
    L.data.size_y = h
    seq = list(R11.grow_keys(f_up, f_up + rise, 1.0))
    if f_down is not None:
        seq += list(R11.drop_keys(f_down, f_down + fall, 1.0))

    def scaled(k, s, off=0.0, lo=0.0):
        return K(k.f, max(lo, s * k.v + off), vin=None if k.vin is None else s * k.vin, vout=None if k.vout is None else s * k.vout, inn=k.inn, out=k.out)
    SL.anim(tube, 'scale', 2, [scaled(k, h, lo=0.001) for k in seq], deg=False)
    SL.anim(L.data, 'size_y', 0, [scaled(k, h, lo=0.001) for k in seq], deg=False)
    SL.anim(L.data, 'energy', 0, [scaled(k, energy) for k in seq], deg=False)
    base_z = M.to_world((x, y, 0.0)).z
    SL.anim(L, 'location', 2, [scaled(k, h / 2.0, off=base_z, lo=base_z + 0.005) for k in seq], deg=False)
    return L, tube


def overhead_beam(M, name, x, y, h, cone, energy, color=WARM, vis=0.9, blend=0.85, soft=0.3, reach=None, aim=None):
    """A light from above: a soft spot at (x, y, h) pointing straight down, or at the point `aim` (machine frame), and a
    see-through cone of light along the beam (parented to the spot), bright near the lamp and fading out toward the
    floor. Returns (spot, cone); key them with key_beam."""
    P = M.to_world((x, y, h))
    L = R6.spot(name, P, 0.0, cone, blend=blend, color=color, soft=soft)
    if aim is None:
        d = Vector((0.0, 0.0, -1.0))
        L.rotation_euler = (0.0, 0.0, 0.0)
    else:
        Q = M.to_world(aim)
        d = (Q - P).normalized()
        L.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    if reach is None:
        reach = P.z / -d.z if d.z < -0.05 else 8.0
        if aim is not None:
            reach = min(reach, 2.0 * (M.to_world(aim) - P).length)
    r_bot = math.tan(math.radians(cone) / 2.0) * reach * 0.9
    c = open_tube(name + '_Cone', r_bot, 0.06, segs=40)
    c.parent = L
    c.matrix_parent_inverse = Matrix.Identity(4)
    c.location = (0.0, 0.0, -reach)
    c.scale = (1.0, 1.0, reach)
    c.data.materials.append(beam_material(name + '_ConeGlow', vis * BEAM_K, v_lo=0.0, v_hi=1.0, out_lo=0.0, out_hi=1.0, core_pow=2.4, near=NEAR_FADE))
    if vis * BEAM_K <= 0.0:
        c.hide_render = True
    c.color = (0.0, 0.0, 0.0, 1.0)
    L.data['beam_energy'] = energy
    L['beam_cone'] = c.name
    return L, c


def key_beam(L, c, keys, energy, color=WARM, interp='LINEAR'):
    """(frame, level 0..1) pairs onto the spot's energy and the cone's glow together."""
    SL.anim(L.data, 'energy', 0, [K(f, energy * v, interp=interp) for f, v in keys], deg=False)
    key_color(c, keys, color, interp=interp)


def flicker_on(f, level=1.0):
    """A light coming on with a short flicker (Constant steps), as the floor lamps do."""
    return [(1, 0.0), (f, 0.15 * level), (f + 1, 0.7 * level), (f + 2, 0.25 * level), (f + 3, level)]


def ramp(f0, f1, v0, v1, steps=None):
    """Linear (frame, level) ramp, sampled so a Linear F-curve follows a smoothstep."""
    steps = steps or max(2, int(f1 - f0))
    return [(f0 + (f1 - f0) * i / steps, v0 + (v1 - v0) * sstep(0.0, 1.0, i / steps)) for i in range(steps + 1)]


# =============================================================================== A18b: see-through pillars, light from above
ABOVE_E = 4500.0
ABOVE_K = dict(x=2.4, y=3.0, h=5.5, cone=52.0, energy=ABOVE_E, vis=0.9, aim=(0.0, 0.0, 0.9))       # the light above A18b's excavator


def ring_lamps(M, f_off=None, off_fn=None):
    R8.runway_stage()
    n, rad = 12, 3.4
    pos = []
    for i in range(n):
        a = math.radians(180.0 + i * 360.0 / n)
        x, y = rad * math.cos(a), rad * math.sin(a)
        off = off_fn(i) if off_fn else f_off
        R11.pool(M, f'L_Ring{i}', x, y, 6 + 3 * i, f_off=off)
        pos.append((x, y))
    return pos


@shot('A18b-13', 'Lights On, Ring, Glass Pillars', 'KX033', 'A18b', 'A18b-10 with see-through pillars: they glow from inside like shafts of light, and you see the excavator through them.', batch='A18b')
def A18b_13(M):
    for i, (x, y) in enumerate(ring_lamps(M)):
        light_pillar2(M, f'L_Pillar{i}', x, y, 50, h=2.8, energy=55.0, glow=5.0)
    R11.ring_camera(M)
    return dict(what='The ring of floor lamps comes on in turn, and at f50 every lamp shoots up into a pillar of light, but now the pillars are see-through: each is a soft shaft that glows brightest through its middle and fades out toward the top, so the excavator shows through them while they light it.',
                recipe=['Twelve light-only floor lamps on a 3.4 m circle, on f6-f39', 'f50-f57: each grows into a 2.8 m see-through shaft (emission over transparency, brightest through the middle, fading at the top) plus a vertical strip light',
                        'Camera 1.3 m up orbits 30 -> 70 deg; 24 mm'])


@shot('A18b-14', 'Lights On, Ring, Glass Ripple', 'KX033', 'A18b', 'A18b-11 with see-through pillars rising one after another round the ring.', batch='A18b')
def A18b_14(M):
    for i, (x, y) in enumerate(ring_lamps(M)):
        light_pillar2(M, f'L_Pillar{i}', x, y, 45 + i, h=2.8, energy=55.0, glow=5.0)
    R11.ring_camera(M)
    return dict(what='The pillar ripple with see-through pillars: one per frame, in the order the lamps came on, each a glowing shaft you can see the excavator through.',
                recipe=['Twelve floor lamps, on f6-f39', 'See-through 2.8 m pillars rising one per frame from f45 to f56', 'Camera orbits 30 -> 70 deg, 1.3 m up; 24 mm'])


@shot('A18b-15', 'Lights On, Converge, Glass Pillars', 'KX033', 'A18b', 'A18b-12 with see-through pillars: four pairs climb up as the camera cranes down.', batch='A18b')
def A18b_15(M):
    R8.runway_stage()
    for i, (x, f_on, f_up) in enumerate([(3.6, 8, 48), (-3.6, 8, 48), (1.2, 18, 52), (-1.2, 18, 52)]):
        for side, y in (('L', 2.0), ('R', -2.0)):
            R11.pool(M, f'L_Cv{side}{i}', x, y, f_on)
            light_pillar2(M, f'L_Pl{side}{i}', x, y, f_up, h=3.0, energy=70.0, glow=5.0)
    t = (0, 0, 0.9)
    k0 = R6.fit_arc(M, 24, 60, 58, t, fill=0.42)
    k1 = R6.fit_arc(M, 24, 35, 16, t, fill=0.72)
    r = SL.orbit_rig(M, az=60, dist=k0, target=t, lens=24, elev=58)
    p = R6.s_land()
    SL.progress_driver(r.elev, 'rotation_euler', 1, LERP(58.0, 16.0, rad=True), p)
    SL.progress_driver(r.orbit, 'rotation_euler', 2, LERP(60.0, 35.0, rad=True), p)
    SL.progress_driver(r.mover, 'location', 0, LOG(-k0, -k1), p)
    return dict(what='The converge with see-through pillars: the four pairs come on as the camera cranes down, then climb up into 3 m shafts of light, outer pairs first, glowing from inside so the excavator shows through.',
                recipe=['Four pairs 2 m either side: on at f8 / f18, see-through pillars at f48 / f52', f'Camera 58 -> 16 deg, orbit 60 -> 35 deg, {k0:.1f} -> {k1:.1f} m; 24 mm'])


@shot('A18b-16', 'Lights On, Floor to Above', 'KX033', 'A18b', 'The floor ring comes on, then goes out, and a light above the excavator comes on in a soft cone.', batch='A18b')
def A18b_16(M):
    ring_lamps(M, f_off=48)
    L, c = overhead_beam(M, 'L_Above', **ABOVE_K)
    key_beam(L, c, flicker_on(51), ABOVE_E, interp='CONSTANT')
    R11.ring_camera(M)
    return dict(what='The ring of floor lamps comes on round the excavator in turn as before, then at f48 they all go out together, and a moment later a light above the excavator flickers on: a soft spot 5.5 m up, just in front of it and aimed down at it, with a faint see-through shaft of light, so it now stands lit from above in a pool of light.',
                recipe=['Twelve floor lamps on f6-f39, all off at f48', 'f51: a 52 deg soft spot 5.5 m up, 3.8 m in front of the excavator, aimed down at it, flickers on (4500 W), with a faint see-through shaft',
                        'Camera orbits 30 -> 70 deg, 1.3 m up; 24 mm'])


@shot('A18b-17', 'Lights On, Pillars to Above', 'KX033', 'A18b', 'The see-through pillars rise, then sink back into the floor as the light above takes over.', batch='A18b')
def A18b_17(M):
    for i, (x, y) in enumerate(ring_lamps(M, f_off=66)):
        light_pillar2(M, f'L_Pillar{i}', x, y, 42, h=2.8, energy=55.0, glow=5.0, f_down=60, fall=6)
    L, c = overhead_beam(M, 'L_Above', **ABOVE_K)
    key_beam(L, c, [(1, 0.0)] + ramp(60, 70, 0.0, 1.0), ABOVE_E)
    R11.ring_camera(M)
    return dict(what='The ring lights up and shoots up into see-through pillars at f42; at f60 the pillars sink back into the floor and the lamps go out as the light above the excavator fades up, so the light moves from the floor to above it.',
                recipe=['Twelve floor lamps f6-f39; see-through pillars up f42-f49, down f60-f66', 'Light above: 5.5 m up in front, aimed down at the excavator, 52 deg, fades up f60-f70 with its shaft', 'Camera orbits 30 -> 70 deg; 24 mm'])


@shot('A18b-18', 'Lights On, Ripple Off, Above On', 'KX033', 'A18b', 'The floor lamps go out one by one round the ring while the light above fades up.', batch='A18b')
def A18b_18(M):
    ring_lamps(M, off_fn=lambda i: 46 + i)
    L, c = overhead_beam(M, 'L_Above', **ABOVE_K)
    key_beam(L, c, [(1, 0.0)] + ramp(48, 60, 0.0, 1.0), ABOVE_E)
    R11.ring_camera(M)
    return dict(what='The floor ring comes on in turn, then goes out in the same order, one lamp per frame from f46, while the light above the excavator fades up over the same twelve frames, a handover from the floor to above.',
                recipe=['Twelve floor lamps on f6-f39, off one per frame f46-f57', 'Light above: 5.5 m up in front, aimed down at the excavator, 52 deg, fades up f48-f60', 'Camera orbits 30 -> 70 deg; 24 mm'])


# =============================================================================== A54: the runway rush with a cleaner end
A54_PTS2 = [(-45, 0.4, 0.9), (-36, 0.3, 0.8), (-24, 0.3, 0.8), (-13, 0.2, 0.9), (-7.5, -0.2, 1.9), (-3.6, -1.4, 4.0), (0.4, -2.4, 4.8),
            (4.2, -3.4, 4.4), (6.6, -5.6, 4.0), (6.8, -9.0, 4.2), (4.0, -12.0, 4.8), (-0.5, -13.2, 5.6)]


def runway_rush3(M, finish):
    """A54's runway flight with a new end: over the cab, then one smooth carve round the front corner that pulls away and
    rises, the view held on the excavator. finish: 'glass' (see-through pillars), 'above' (pillars, then the light
    above), 'beams' (lights from above over the runway and the excavator)."""
    R6.dark_world()
    R6.stage_off()
    R8.runway_stage()
    A = A_(180)
    mach = (0.3, 0.0, 0.9)
    aim = R11.over_aim(mach)
    r = R11.fpv_open2(M, A54_PTS2, [K(1, 0.0, vout=1.1 * A, out=0.3), K(100, 0.62, vel=0.95 * A, inn=0.35, out=0.35), K(180, 1.0, vin=0.8 * A, inn=0.35)],
                      aim, n=180, lens=20, bank_k=0.4, max_bank=22.0, dir_sigma=2.5)
    xs = {f: r.pos_at[f].x for f in range(1, 181)}

    def first(cond):
        return next((f for f in range(1, 181) if cond(xs[f])), 181)
    f_top = first(lambda x: x >= -9.5)
    out0 = 160
    pairs = [-34.0, -29.0, -24.0, -19.0, -14.0, -9.0]
    for i, xk in enumerate(pairs):
        f_on = max(4, first(lambda x, xk=xk: x >= xk - 9.0))
        f_off = min(first(lambda x, xk=xk: x >= xk + 3.0), f_top)
        if finish == 'beams':
            L, c = overhead_beam(M, f'L_WayTop{i}', xk, 0.0, 4.6, 46.0, 1500.0, vis=0.7)
            key_beam(L, c, [(1, 0.0)] + flicker_on(f_on)[1:] + [(f_off + 8, 1.0), (f_off + 14, 0.0)], 1500.0, interp='CONSTANT')
        else:
            for side, y in (('L', 2.2), ('R', -2.2)):
                R11.pool(M, f'L_Way{side}{i}', xk, y, f_on, energy=170.0, f_off=f_off)
    ring = [(-3.2, 2.4), (-3.2, -2.4), (0.0, 2.8), (0.0, -2.8), (3.2, 2.4), (3.2, -2.4)]
    if finish in ('glass', 'above'):
        down = out0 if finish == 'glass' else f_top + 34
        for j, (x, y) in enumerate(ring):
            f_up = f_top + (0 if x < -1 else (2 if x < 1 else 4))
            R11.pool(M, f'L_Base{j}', x, y, f_up - 2, energy=170.0, f_off=down + 8)
            light_pillar2(M, f'L_Pillar{j}', x, y, f_up, h=3.0, energy=300.0, glow=5.0, f_down=down + (j // 2) * 2, fall=6, radius=0.15)
    if finish in ('above', 'beams'):
        f_on = f_top + 32 if finish == 'above' else f_top
        L, c = overhead_beam(M, 'L_Above', 0.3, 0.0, 6.5, 66.0, 3200.0, vis=0.5)
        key_beam(L, c, [(1, 0.0)] + ramp(f_on, f_on + 10, 0.0, 1.0) + ramp(out0, out0 + 12, 1.0, 0.0), 3200.0)
    return r, f_top, out0


@shot('A54-4', 'Runway Rush, Glass Pillars, Clean End', 'KX033', 'A54', 'A54-1 with see-through pillars and a new end: one smooth carve round the front that pulls away and rises into the black.', frames=180, batch='A54')
def A54_4(M):
    r, f_top, out0 = runway_rush3(M, 'glass')
    return dict(what='A54-1 reworked: the same rush down the runway and climb over the cab, then instead of tightening round the corner and running off sideways, it carves once round the front in a smooth arc and pulls away and up, the view held on the excavator, as the see-through pillars sink and it goes black.',
                recipe=[f'New end of the flight: a single smooth carve from the cab round the front corner, out to 13 m and up to 5.6 m; view held on the excavator (no flips)',
                        f'See-through pillars rise at f{f_top}, sink from f{out0}', '20 mm, 180 frames, loops through black'],
                _names=FPV_NAMES)


@shot('A54-5', 'Runway Rush, Pillars to Above', 'KX033', 'A54', 'The see-through pillars light the excavator for the pass, then sink as a light above it takes over for the carve.', frames=180, batch='A54')
def A54_5(M):
    r, f_top, out0 = runway_rush3(M, 'above')
    return dict(what='The runway rush with the light moving up: see-through pillars rise round the excavator as the drone arrives, then sink back into the floor while a light above the excavator fades up for the carve round the front, and at the end the light above fades out to black.',
                recipe=[f'Pillars up at f{f_top}, down from f{f_top + 34}; light above (6.5 m, 66 deg) up from f{f_top + 32}, out from f{out0}', 'Same new end as A54-4', '20 mm, 180 frames, loops through black'],
                _names=FPV_NAMES)


@shot('A54-6', 'Runway Rush, Lights From Above', 'KX033', 'A54', 'The runway lit from above: a light pops on overhead as the drone reaches each one, and the excavator stands in a cone of light.', frames=180, batch='A54')
def A54_6(M):
    r, f_top, out0 = runway_rush3(M, 'beams')
    return dict(what='The runway rush lit from above instead of from the floor: six lights 4.6 m above the runway flicker on just ahead of the drone, each throwing a cone of light down onto the line, and go out behind it; as it reaches the excavator, a big light above it fades up, and it carves round the front in that cone of light before everything fades to black.',
                recipe=['Six 46 deg soft spots 4.6 m above the runway line with see-through cones, on 9 m ahead of the drone', f'Light above the excavator from f{f_top}, out from f{out0}', 'Same new end as A54-4; 20 mm, 180 frames'],
                _names=FPV_NAMES)


# =============================================================================== A38: cut loops without the stall
def whip_cuts2(M, setups, n, E=2.6, m=0.45):
    """R10.whip_cuts on a free camera with a gentler Inverse S: E x the average speed on the whips and m x through the
    middle (A38 used 0.15x, which nearly stopped in the middle of every set-up). Set-ups as A38:
    (f0, f1, (az0, az1), (el0, el1), (d0, d1), (tx, tz), lens, (bank at the whips, bank in the middle)), plus an
    optional 9th item, a fixed Dutch roll for the set-up."""
    r = R10.free_rig(M, setups[0][6])
    bounds = [s[0] for s in setups] + [n + 1]

    def state(f):
        i, t, L = R11.seg_of(f, bounds)
        s = setups[i]
        (a0, a1), (e0, e1), (d0, d1), (tx, tz), ln, (be, bm) = s[2], s[3], s[4], s[5], s[6], s[7]
        dutch = s[8] if len(s) > 8 else 0.0
        u = R11B.o2b_p(min(max(t, -0.2), 1.2), E, m) if 0.0 <= t <= 1.0 else t
        az, el = math.radians(a0 + (a1 - a0) * u), math.radians(e0 + (e1 - e0) * u)
        d = d0 * (d1 / d0) ** u
        T = Vector((tx, 0.0, tz))
        pos = T + Vector((math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el))) * d
        bank = bm + (be - bm) * (2 * t - 1) ** 2
        return pos, T - pos, -bank + dutch, ln
    R11B.key_free_frames(r, n, state, cuts=bounds[1:-1])
    return r


@shot('A38-12', 'Cut Loop, Three, No Stall', 'KX033', 'A38', 'A38-4 without the stall in the middle of each set-up: it keeps drifting through every angle instead of nearly stopping.', mb_pos='START', batch='A38')
def A38_12(M):
    whip_cuts2(M, R11.CUT90_KX, 90)
    return dict(what='A38-4 with the middle of each set-up fixed: before, each set-up slowed to almost nothing halfway (about f75 in the last one) and then sped up again, which read as a hitch. Now each one whips in, keeps drifting through its angle at about half the average speed, and whips out, so nothing stalls.',
                recipe=['Same three set-ups and lenses as A38-4', 'Inverse S with 2.6x the average speed on the whips and 0.45x through the middle (A38-4: 0.15x)', 'Shutter Position Start; loops'],
                _names=FPV_NAMES)


@shot('A38-13', 'Cut Loop, Three, Loader, No Stall', 'SCL1000', 'A38', 'A38-5 without the stall in the middle of each set-up.', mb_pos='START', batch='A38')
def A38_13(M):
    whip_cuts2(M, [(1, 30, (150, 60), (10, 10), (5.0, 5.0), (0.1, 0.55), 22, (14, 3)),
                   (31, 60, (40, -50), (50, 22), (6.2, 4.4), (0.4, 0.5), 18, (10, 2)),
                   (61, 90, (-30, -120), (4, 4), (3.4, 3.4), (0.3, 0.5), 16, (16, 4))], 90)
    return dict(what='A38-5 with the hitch around f75 taken out: the floor-level whip across the bucket now keeps drifting through the middle of its set-up instead of almost stopping.',
                recipe=['Same set-ups as A38-5', 'Inverse S 2.6x / 0.45x (A38-5: 0.15x in the middle)', 'Shutter Position Start; loops'],
                _names=FPV_NAMES)


@shot('A38-14', 'Cut Loop, Six, Loader, No Stall', 'SCL1000', 'A38', 'A38-8 without the stall in the middle of each set-up (the one you saw around f108).', mb_pos='START', frames=180, batch='A38')
def A38_14(M):
    whip_cuts2(M, R11.RUSH6_SCL, 180)
    return dict(what='A38-8 with the hitch around f108 taken out: every set-up keeps drifting through its middle instead of nearly stopping, so the rhythm is whip, glide, whip.',
                recipe=['Same six set-ups as A38-8', 'Inverse S 2.6x / 0.45x', 'Shutter Position Start; 180 frames, loops'],
                _names=FPV_NAMES)


ABSTRACT9 = [((160, 95), (12, 12), (8.2, 8.2), (0.0, 1.2), 24, 24.0), ((80, 15), (74, 66), (8.0, 7.2), (0.2, 0.6), 18, 0.0),
             ((0, -65), (-2, 2), (5.0, 5.0), (0.8, 1.6), 14, -18.0), ((-80, -145), (30, 18), (14.0, 12.0), (0.0, 1.1), 50, 0.0),
             ((40, -25), (4, 4), (3.6, 3.6), (1.4, 0.4), 16, 30.0), ((130, 65), (60, 40), (10.0, 8.0), (0.0, 1.0), 20, -22.0),
             ((50, -15), (8, 8), (4.2, 4.2), (-1.2, 1.9), 18, 12.0), ((-30, -95), (45, 28), (16.0, 13.0), (0.0, 1.0), 60, 0.0),
             ((250, 185), (2, 6), (6.0, 6.0), (0.0, 0.8), 16, -28.0)]


@shot('A38-15', 'Cut Loop, Nine, Abstract', 'KX033', 'A38', 'A38-10 with more abstract angles: Dutch tilts, near top-down, worm\'s-eye, long-lens and close detail set-ups.', mb_pos='START', frames=180, batch='A38')
def A38_15(M):
    setups = [(1 + 20 * i, 20 * (i + 1), a, e, d, t, ln, (12, 3), dutch) for i, (a, e, d, t, ln, dutch) in enumerate(ABSTRACT9)]
    whip_cuts2(M, setups, 180)
    return dict(what='The nine-set-up cut loop with more abstract angles: a Dutch-tilted whip, a near top-down at 70 deg, a worm\'s-eye from the floor on 14 mm, a flat long-lens whip at 50 mm, a close tilted pass on the bucket, a high Dutch dive, a low detail whip, a 60 mm telephoto sweep and a steep tilted floor whip, all cut on the whips.',
                recipe=['Nine set-ups of 20 frames on a 2.6x / 0.45x Inverse S', 'Dutch tilts -28 to +30 deg on six of them; lenses 14-60 mm', 'Shutter Position Start; 180 frames, loops'],
                _names=FPV_NAMES)


@shot('A38-16', 'Cut Loop, Nine, Abstract, Loader', 'SCL1000', 'A38', 'The abstract nine-set-up cut loop on the loader.', mb_pos='START', frames=180, batch='A38')
def A38_16(M):
    looks = [((160, 95), (12, 12), (5.0, 5.0), (0.1, 0.6), 22, 26.0), ((80, 15), (72, 64), (5.0, 4.6), (0.1, 0.3), 18, 0.0),
             ((0, -65), (-1, 3), (3.2, 3.2), (0.6, 0.9), 14, -20.0), ((-80, -145), (28, 16), (9.0, 8.0), (0.0, 0.6), 50, 0.0),
             ((40, -25), (4, 4), (2.6, 2.6), (1.0, 0.3), 16, 30.0), ((130, 65), (58, 40), (6.0, 5.0), (0.0, 0.5), 20, -24.0),
             ((50, -15), (6, 6), (2.8, 2.8), (-0.6, 1.0), 18, 14.0), ((-30, -95), (42, 26), (10.0, 8.5), (0.0, 0.5), 60, 0.0),
             ((250, 185), (2, 6), (3.6, 3.6), (0.0, 0.5), 16, -28.0)]
    setups = [(1 + 20 * i, 20 * (i + 1), a, e, d, t, ln, (12, 3), dutch) for i, (a, e, d, t, ln, dutch) in enumerate(looks)]
    whip_cuts2(M, setups, 180)
    return dict(what='The abstract cut loop round the loader: Dutch tilts, a near top-down, a floor-level 14 mm, telephoto sweeps at 50 and 60 mm and close tilted passes, nine set-ups cut on the whips.',
                recipe=['Nine set-ups of 20 frames on a 2.6x / 0.45x Inverse S', 'Dutch tilts on six set-ups; lenses 14-60 mm', 'Shutter Position Start; 180 frames, loops'],
                _names=FPV_NAMES)


# =============================================================================== A39-6: zooms reversed and smoothed
@shot('A39-13', 'Snap Orbit, Three Snaps, Zoom Out', 'KX033', 'A39', 'A39-6 reversed: each snap lands on a smooth zoom out that eases back in through the hold.', batch='A39')
def A39_13(M):
    snaps, drift = [(8, 17), (38, 47), (68, 77)], 0.3
    step = (360.0 - drift * (90 - 27)) / 3
    r = SL.orbit_rig(M, az=200, dist=8.6, height=1.2, target=(0, 0, 1.1), lens=32, shake=True)
    SL.anim(r.orbit, 'rotation_euler', 2, R10.snap_keys(200.0, snaps, step, drift, 91))
    lk = [K(1, 32.0, vel=0)]
    for s0, s1 in snaps:
        lk += [K(s0 - 2, 32.0, vel=0, out=0.45), K(s1 + 2, 22.0, vel=0, inn=0.45, out=0.45), K(s1 + 19, 32.0, vel=0, inn=0.5)]
    lk.append(K(91, 32.0, vel=0))
    SL.anim(r.cam.data, 'lens', 0, lk, deg=False)
    SL.anim(r.cam, 'rotation_euler', 2, R10.snap_bank(snaps, 91, lean=-12.0))
    return dict(what='The three big snaps with the zoom turned round and smoothed: the hold sits on 32 mm, each snap opens out to 22 mm as it lands (an even ease over about 13 frames, no punch) and the lens eases back in to 32 mm through the hold, so every snap breathes out and back in.',
                recipe=[f'Snaps f8-17, f38-47, f68-77 of {step:.1f} deg, drift 0.3 deg/frame; loops', 'Lens 32 -> 22 mm from 2 frames before each snap to 2 after, back to 32 over the next 17, all eased', '8.6 m out, 1.2 m up'],
                _names=BANK)


@shot('A39-14', 'Snap Orbit, Three Snaps, Slow Zoom In', 'KX033', 'A39', 'A39-6 with the zoom moved into the holds: each hold creeps in from 22 to 30 mm and the snap carries it back out.', batch='A39')
def A39_14(M):
    snaps, drift = [(8, 17), (38, 47), (68, 77)], 0.3
    step = (360.0 - drift * (90 - 27)) / 3
    r = SL.orbit_rig(M, az=200, dist=8.6, height=1.2, target=(0, 0, 1.1), lens=22, shake=True)
    SL.anim(r.orbit, 'rotation_euler', 2, R10.snap_keys(200.0, snaps, step, drift, 91))
    lk = [K(1, 26.0, vel=0.12, out=0.4)]
    for k, (s0, s1) in enumerate(snaps):
        lk.append(K(s0, 29.6, vel=0.06, inn=0.4, out=0.3))
        lk.append(K(s1, 22.0, vel=0.18, inn=0.35, out=0.4))
    lk.append(K(91, 26.0, vel=0.12, inn=0.4))
    SL.anim(r.cam.data, 'lens', 0, lk, deg=False)
    SL.anim(r.cam, 'rotation_euler', 2, R10.snap_bank(snaps, 91, lean=-12.0))
    return dict(what='The zoom reversed the other way: instead of punching in when a snap lands, the lens creeps in slowly through each hold, 22 to about 30 mm, and the snap itself carries it back out to 22 mm, so the zoom happens while you look and resets in the motion.',
                recipe=[f'Snaps f8-17, f38-47, f68-77 of {step:.1f} deg; loops', 'Lens creeps 22 -> 30 mm through each hold and returns to 22 during the snap', '8.6 m out, 1.2 m up'],
                _names=BANK)


# =============================================================================== A48: drastic cuts, a smooth loop, cuts on the zooms
def yoyo2(M, n, order, dc, df, hc, hf, target, nseg=4, sweep=40.0, phase=0.0, alt=False, lens=18.0, zoom=None, cuts=True, lean=(-10.0, -8.0)):
    """A48's yo-yo, generalised: phase moves where in the in/out cycle the cuts land (0 = mid blast out, 0.5 = mid dive
    in), alt flips the phase on every other set-up (cuts alternate out / in), zoom=(l_far, l_close) zooms the lens with
    the distance, cuts=False runs one continuous orbit (a smooth loop)."""
    r = SL.orbit_rig(M, az=order[0], dist=dc, height=hc, target=target, lens=lens, shake=True)
    bounds = [1 + round(k * n / nseg) for k in range(nseg)] + [n + 1]

    def state(f):
        if cuts:
            i, t, L = R11.seg_of(f, bounds)
            ph = phase + (0.5 if (alt and i % 2) else 0.0)
            u = 0.5 + 0.5 * math.sin(TWO_PI * (t + ph))
            az = order[i] - sweep / 2 + sweep * R11.inv_s(t)
            ln = None if not zoom else zoom[0] + (zoom[1] - zoom[0]) * (1.0 - u)
        else:
            t = (f - 1) / float(n)
            u = 0.5 + 0.5 * math.sin(TWO_PI * (nseg * t + phase))
            az = order[0] + 360.0 * t
            ln = None if not zoom else zoom[0] + (zoom[1] - zoom[0]) * (1.0 - u)
        st = dict(az=az, dist=dc * (df / dc) ** u, h=hc * (hf / hc) ** u, lean=lean[0] + lean[1] * math.sin(TWO_PI * (t if cuts else nseg * t)))
        if ln is not None:
            st['lens'] = ln
        return st
    R11.key_orbit_frames(r, n, state, cuts=bounds[1:-1] if cuts else ())
    return r


@shot('A48-5', 'Yo-Yo Cuts, Drastic', 'SCL1000', 'A48', 'A48-1 with more drastic cuts: eight sides, and every cut jumps from far and high to close and low.', mb_pos='START', frames=180, batch='A48')
def A48_5(M):
    yoyo2(M, 180, [0, 135, 270, 45, 180, 315, 90, 225], 2.6, 14.0, 0.6, 7.0, (0.1, 0.0, 0.55), nseg=8, sweep=50.0, phase=0.25)
    return dict(what='The four-side yo-yo turned up: eight set-ups 135 deg apart, so each cut jumps across the loader, and every set-up ends far out and high and the next starts close and low, so each cut is a hard jump in distance, height and side at full speed.',
                recipe=['Eight set-ups of 22-23 frames, 135 deg apart; distance 2.6 <-> 14 m, height 0.6 <-> 7 m', 'Cuts land at the far point of one and the close point of the next', 'Shutter Position Start; 18 mm, 180 frames, loops'],
                _names=LEAN)


@shot('A48-6', 'Yo-Yo Loop, Smooth', 'SCL1000', 'A48', 'A48-1 as one smooth loop: no cuts, the yo-yo in and out four times as it orbits once round the loader.', frames=180, batch='A48')
def A48_6(M):
    yoyo2(M, 180, [0.0], 2.8, 13.0, 0.8, 6.5, (0.1, 0.0, 0.55), nseg=4, cuts=False)
    return dict(what='The yo-yo with no cuts: one continuous orbit round the loader in 180 frames while the drone blasts out to 13 m and dives back in to 2.8 m four times, once per side, all on one smooth cycle, so it loops seamlessly.',
                recipe=['Orbit 360 deg Linear in 180 frames; distance 2.8 <-> 13 m and height 0.8 <-> 6.5 m on four sine cycles (ratio space)', 'No cuts; loops', '18 mm, 180 frames'],
                _names=LEAN)


@shot('A48-7', 'Yo-Yo Cuts, On the Dive In', 'KX033', 'A48', 'A48-2 cut on the zoom in: every cut lands mid-dive, coming in fast on the next side.', mb_pos='START', frames=180, batch='A48')
def A48_7(M):
    yoyo2(M, 180, [0.0, 180.0, 90.0, 270.0], 5.0, 17.0, 1.0, 8.0, (0.0, 0.0, 1.1), phase=0.5)
    return dict(what='Test: A48-2 with the cuts moved onto the dive in. Each side now starts and ends mid-dive, rushing in toward the excavator, so the cut carries the inward rush onto the next side.',
                recipe=['Four set-ups of 45 frames: front, back, left, right', 'Distance 5 <-> 17 m; cuts at the middle of the dive in (A48-2 cut mid blast out)', 'Shutter Position Start; 18 mm, 180 frames, loops'],
                _names=LEAN)


@shot('A48-8', 'Yo-Yo Cuts, Out Then In', 'KX033', 'A48', 'A48-2 with the cuts alternating: on the blast out, then on the dive in.', mb_pos='START', frames=180, batch='A48')
def A48_8(M):
    yoyo2(M, 180, [0.0, 180.0, 90.0, 270.0], 5.0, 17.0, 1.0, 8.0, (0.0, 0.0, 1.1), phase=0.0, alt=True)
    return dict(what='Test: the cuts alternate between the zoom out and the zoom in: the first side ends blasting out and the next starts diving in, and so on round, so the cuts switch direction every time.',
                recipe=['Four set-ups of 45 frames', 'Odd set-ups phase-shifted half a cycle: cuts alternate blast out / dive in', 'Shutter Position Start; 18 mm, 180 frames, loops'],
                _names=LEAN)


@shot('A48-9', 'Yo-Yo Cuts, Lens Zooms', 'KX033', 'A48', 'A48-2 with a lens zoom riding the yo-yo, cut on the zoom: the lens zooms in as it dives and out as it blasts away.', mb_pos='START', frames=180, batch='A48')
def A48_9(M):
    yoyo2(M, 180, [0.0, 180.0, 90.0, 270.0], 5.0, 17.0, 1.0, 8.0, (0.0, 0.0, 1.1), phase=0.0, zoom=(30.0, 16.0))
    return dict(what='Test: the yo-yo with a real lens zoom on top: 30 mm when far out and 16 mm when close, so the zoom exaggerates every rush in and out, and the cuts land mid-zoom on the blast out.',
                recipe=['Four set-ups of 45 frames; distance 5 <-> 17 m', 'Lens 30 mm far, 16 mm close, following the distance; cuts mid zoom out', 'Shutter Position Start; 180 frames, loops'],
                _names=LEAN)


# =============================================================================== A50: more slingshots
@shot('A50-5', 'Slingshot Loop, Three Whips', 'SCL1000', 'A50', 'Three slingshot whips round the loader in 180 frames, quicker wind-ups.', frames=180, batch='A50')
def A50_5(M):
    r, whip = R11.slingshot_loop(M, 3, 30.0, -1, 14.0, 3.6, 6.4, 3.2, 0.8, 1.8, 0.6, (0.1, 0.0, 0.55), lens=24)
    return dict(what='A50-1 with three slingshots instead of two: quicker 60-frame cycles, each winding back 14 deg while pulling out to 6.4 m, whipping a full turn at 3.2 m and 60 cm up, and braking into the next wind-up.',
                recipe=[f'Three 60-frame cycles: wind-up 14 deg out to 6.4 m, a {whip:.0f} deg whip at 3.2 m', '24 deg bank on the whips; loops (3 turns)', '24 mm, 180 frames'],
                _names=BANK)


@shot('A50-6', 'Slingshot Loop, Punch', 'KX033', 'A50', 'The slingshot round the excavator, each whip landing on a lens punch.', frames=180, batch='A50')
def A50_6(M):
    r, whip = R11.slingshot_loop(M, 2, 20.0, -1, 16.0, 7.0, 12.0, 6.0, 1.2, 3.0, 0.9, (0.0, 0.0, 1.1), lens=24, lens_punch=(24.0, 34.0))
    return dict(what='The slingshot on the excavator with A39\'s punch: each wind-up pulls out to 12 m and up to 3 m, the whip swings a full turn at 6 m and 90 cm up, and lands on a lens punch from 24 to 34 mm that eases back out.',
                recipe=[f'Two 90-frame cycles: wind-up 16 deg out to 12 m, a {whip:.0f} deg whip at 6 m', 'Lens 24 -> 34 mm as each whip lands, easing back', '24 mm base, 180 frames, loops'],
                _names=BANK)


@shot('A50-7', 'Slingshot Loop, Low, Other Way', 'JLG450AJ', 'A50', 'The slingshot round the lift the other way round, whipping 40 cm off the floor.', frames=180, batch='A50')
def A50_7(M):
    r, whip = R11.slingshot_loop(M, 2, 200.0, 1, 18.0, 9.0, 13.0, 7.4, 1.4, 3.2, 0.4, (0.4, 0.0, 1.0), lens=22, bank=26.0)
    return dict(what='The slingshot counter-clockwise round the lift and lower: each wind-up climbs to 3.2 m and backs out to 13 m, then the whip drops to 40 cm off the floor and swings round at 7.4 m, banking hard.',
                recipe=[f'Two 90-frame cycles, counter-clockwise: wind-up 18 deg, a {whip:.0f} deg whip at 0.4 m', '26 deg bank; loops', '22 mm, 180 frames'],
                _names=BANK)


@shot('A50-8', 'Slingshot Loop, High Throw', 'SCL1000', 'A50', 'A50-1 with a bigger throw: winding up to 4.5 m high and 9 m out, whipping 30 cm off the floor.', frames=180, batch='A50')
def A50_8(M):
    r, whip = R11.slingshot_loop(M, 2, 30.0, -1, 20.0, 3.6, 9.0, 3.0, 0.8, 4.5, 0.3, (0.1, 0.0, 0.55), lens=22, bank=28.0)
    return dict(what='The loader slingshot with a bigger throw: each wind-up rises to 4.5 m and backs out to 9 m looking down on the loader, then the whip dives to 30 cm off the floor and swings a full turn at 3 m.',
                recipe=[f'Two 90-frame cycles: wind-up 20 deg up to 4.5 m and out to 9 m, a {whip:.0f} deg whip at 0.3 m', '28 deg bank; loops', '22 mm, 180 frames'],
                _names=BANK)


# =============================================================================== A53: the light chase, lit from above
def chase_overhead(M, spots, az_by_frame, n, E=1800.0, rise=3.0, fade=26.0, cuts=(), cut_flash=20.0, color=WARM, vis=0.8, weight=None, cone=40.0, blend=0.75, prefix='L_Over', aim=None):
    """A53's comet with lights from above: soft spots pointing straight down (x, y, height[, cone]), each with a
    see-through cone to the floor, flaring as the camera passes their angle and fading behind it; at each cut the ones
    near the new angle flash on."""
    out = []
    for i, sp in enumerate(spots):
        x, y, h = sp[:3]
        cn = sp[3] if len(sp) > 3 else cone
        phi = math.degrees(math.atan2(y, x))
        hits = [(hh, rise) for hh in R11.crossings(az_by_frame, n, phi, cuts)]
        for c in list(cuts) + ([1] if cuts else []):
            if abs(((az_by_frame[c] - phi) + 180.0) % 360.0 - 180.0) <= cut_flash:
                hits.append((c, 0.01))
        hits = [(hh + s, rr) for hh, rr in hits for s in (-n, 0, n)]
        L, c = overhead_beam(M, f'{prefix}{i}', x, y, h, cn, E, color=color, vis=vis, blend=blend, aim=aim(x, y) if callable(aim) else aim)
        keys = []
        for f in range(1, n + 2):
            e = max([R11.pulse(f - hh, rr, fade) for hh, rr in hits] or [0.0])
            if weight:
                e *= weight(i, f)
            keys.append((f, e))
        key_beam(L, c, keys, E, color)
        out.append((L, c))
    return out


def up_ring(n, rad, h, a0=0.0, sx=1.0, sy=1.0, cone=None):
    return [(x, y, h) + ((cone,) if cone else ()) for x, y, z in R11.ring(n, rad, a0=a0, sx=sx, sy=sy)]


# a ring of lights above each machine, outside its footprint and aimed in at it (lights straight down left the sides
# the camera sees in the dark): (count, radius, height, x / y stretch, cone, aim centre, aim spread along the length)
TRUSS = {'S': (12, 3.2, 3.4, 1.0, 1.0, 38.0, (0.1, 0.0, 0.5), 0.2),
         'K': (14, 4.6, 4.6, 1.0, 1.0, 40.0, (0.0, 0.0, 1.0), 0.3),
         'J': (16, 1.0, 4.4, 5.6, 3.6, 40.0, (0.4, 0.0, 1.0), 0.45)}


def truss(kind, n=None, rad=None, h=None, cone=None, a0=0.0):
    k, r0, h0, sx, sy, c0, aim, spread = TRUSS[kind]
    return up_ring(n or k, rad or r0, h or h0, a0=a0, sx=sx, sy=sy, cone=cone or c0)


def truss_aim(kind):
    k, r0, h0, sx, sy, c0, (ax, ay, az), spread = TRUSS[kind]
    return lambda x, y: (ax + spread * x, ay, az)


TRUSS_REC = 'Lights from above: soft spots on a ring above and outside the machine, aimed in at it, each with a faint see-through cone of light'


def chase_cuts_over(M, n, setups, spots, target, E=1800.0, lens=20, vis=0.8, flash_all=False, color=WARM, aim=None, keep=None, fade=26.0):
    """A53-6 / A53-8's whip-cut set-ups (az0, az1, dist, height, lens) with the lights above instead of on the floor;
    flash_all lights every lamp for a beat at each cut; keep = faint stage levels left on (keep_stage)."""
    keep_stage(keep)
    ns = len(setups)
    bounds = [1 + round(k * n / ns) for k in range(ns)] + [n + 1]
    r = SL.orbit_rig(M, az=setups[0][0], dist=setups[0][2], height=setups[0][3], target=target, lens=setups[0][4], shake=True)

    def state(f):
        i, t, L = R11.seg_of(f, bounds)
        a0, a1, d, h, ln = setups[i]
        return dict(az=a0 + (a1 - a0) * R11.inv_s(t, 0.72), dist=d, h=h, lean=-11.0, lens=ln)
    R11.key_orbit_frames(r, n, state, cuts=bounds[1:-1])
    az = {f: state(f)['az'] for f in range(0, n + 2)}
    cuts = bounds[1:-1]
    out = chase_overhead(M, spots, az, n, E=E, cuts=cuts, vis=vis, cut_flash=200.0 if flash_all else 20.0, color=color, aim=aim, fade=fade)
    return r, bounds, out


def aim_beam(L, c, reach, poses):
    """Move a light from above (and its see-through cone, parented so it follows the beam) along per-frame poses
    [(frame, lamp position, aim point)] in world space; Euler angles kept continuous from frame to frame."""
    c.parent = L
    c.matrix_parent_inverse = Matrix.Identity(4)
    c.location = (0.0, 0.0, -reach)
    c.rotation_euler = (0.0, 0.0, 0.0)
    c.scale = (1.0, 1.0, reach)
    lk, rk = {0: [], 1: [], 2: []}, {0: [], 1: [], 2: []}
    prev = None
    for f, p, q in poses:
        quat = (Vector(q) - Vector(p)).normalized().to_track_quat('-Z', 'Y')
        e = quat.to_euler('XYZ', prev) if prev is not None else quat.to_euler('XYZ')
        prev = e
        for k in range(3):
            lk[k].append(K(f, p[k], interp='LINEAR'))
            rk[k].append(K(f, e[k], interp='LINEAR'))
    for k in range(3):
        SL.anim(L, 'location', k, lk[k], deg=False)
        SL.anim(L, 'rotation_euler', k, rk[k], deg=False)


STAGE_NAMES = ('Key', 'Fill', 'Top', 'Rim_L', 'Rim_R')


def keep_stage(keep):
    """Dark world, and the review stage lights off except the faint levels in `keep` (e.g. Top=0.12): enough for the
    whole machine to read in the dark between the flares."""
    R6.dark_world()
    if keep:
        R6.stage(**{k: keep.get(k, 0.0) for k in STAGE_NAMES})
    else:
        R6.stage_off()


def dark_orbit(M, n, az_fn, dist_fn, h_fn, lean_fn, target, lens=20, keep=None):
    if not keep:
        r, az = R11.chase_orbit(M, n, az_fn, dist_fn, h_fn, lean_fn, target, lens=lens)
        return r, az
    keep_stage(keep)
    r = SL.orbit_rig(M, az=az_fn(0.0), dist=dist_fn(0.0), height=h_fn(0.0), target=target, lens=lens, shake=True)
    R11.key_orbit_frames(r, n, lambda f: dict(az=az_fn((f - 1) / n), dist=dist_fn((f - 1) / n), h=h_fn((f - 1) / n), lean=lean_fn((f - 1) / n)))
    return r, {f: az_fn((f - 1) / n) for f in range(0, n + 2)}




RAIN_AIM = lambda x, y: (max(-2.6, min(2.9, 0.4 + 0.45 * x)), 0.0, 1.0)


def rain_spots(cone=10.0):
    """Thirty-eight narrow lights on two ovals above and round the lift (each aimed in at the lift with RAIN_AIM)."""
    out = []
    for (rx, ry), k, a0, h in (((6.0, 3.8), 16, 0.0, 5.0), ((8.0, 5.2), 22, 8.0, 6.5)):
        for x, y, z in R11.ring(k, 1.0, a0=a0, sx=rx, sy=ry):
            out.append((x, y, h, cone))
    return out


RAIN_KEEP = dict(Top=0.35, Rim_L=0.4, Rim_R=0.4)        # first render of A53-15: only the patch each shaft lands on showed
DIM_KEEP = dict(Top=0.25, Rim_L=0.3, Rim_R=0.3)         # the shots whose machine went to a black silhouette between flares in the test stills


def keep_rec(keep):
    pc = lambda v: f'{round(100 * v)} %'
    parts = [f'the top light at {pc(keep["Top"])}'] if keep.get('Top') else []
    if keep.get('Rim_L') and keep.get('Rim_L') == keep.get('Rim_R'):
        parts.append(f'both rims at {pc(keep["Rim_L"])}')
    else:
        parts += [f'the {side} rim at {pc(keep[k])}' for k, side in (('Rim_L', 'left'), ('Rim_R', 'right')) if keep.get(k)]
    parts += [f'the {k.lower()} at {pc(keep[k])}' for k in ('Key', 'Fill') if keep.get(k)]
    return 'Stage lights off except ' + (', '.join(parts[:-1]) + ' and ' + parts[-1] if len(parts) > 1 else ''.join(parts))


@shot('A53-9', 'Light Chase From Above, Inverse S', 'SCL1000', 'A53', 'A53-5 lit from above: a ring of lights overhead flares as the drone whips past, each lighting the loader from above.', frames=180, batch='A53o1')
def A53_9(M):
    r, az = dark_orbit(M, 180, lambda p: R11.quarters(p, a0=0.0), lambda p: 5.0, lambda p: 1.2 + 0.3 * math.sin(4 * math.pi * p), lambda p: -12.0, (0.1, 0.0, 0.55))
    chase_overhead(M, truss('S'), az, 180, E=1300.0, aim=truss_aim('S'))
    return dict(what='Your A53-5 with the light coming from above: the same Inverse S orbit whipping through each side and slowing on the three-quarter views, but the comet now runs round a ring of twelve lights 3.4 m up, just outside the loader and aimed in at it, so as the drone passes each one it lights the loader from above, with a faint shaft of light down to it.',
                recipe=['Orbit 720 deg on eight Inverse S quarter turns, as A53-5, 5 m out', f'{TRUSS_REC}; twelve on a 3.2 m ring 3.4 m up, 38 deg, flaring in 3 frames and fading over 26', '20 mm, 180 frames, loops'],
                _names=LEAN)


@shot('A53-10', 'Light Chase From Above, Excavator', 'KX033', 'A53', 'Two fast laps round the excavator under a ring of fourteen lights that flare overhead as the drone passes.', frames=180, batch='A53o1')
def A53_10(M):
    r, az = dark_orbit(M, 180, lambda p: 720.0 * p, lambda p: 6.8, lambda p: 1.3 + 0.4 * math.sin(4 * math.pi * p), lambda p: -12.0, (0.0, 0.0, 1.0))
    chase_overhead(M, truss('K'), az, 180, E=2200.0, aim=truss_aim('K'))
    return dict(what='A53-1 lit from above: two fast laps round the excavator in the dark under a ring of fourteen lights 4.6 m up, aimed in at it; each flares as the drone passes beneath its angle, so a comet of light chases round overhead and lights the excavator from above.',
                recipe=['Orbit 0 -> 720 deg Linear, 6.8 m out, 0.9-1.7 m up', f'{TRUSS_REC}; fourteen on a 4.6 m ring 4.6 m up', '20 mm, 180 frames, loops'],
                _names=LEAN)


@shot('A53-11', 'Light Chase From Above, Lift Oval', 'JLG450AJ', 'A53', 'The drone oval round the lift under an oval of lights overhead.', frames=180, batch='A53o1')
def A53_11(M):
    R6.dark_world()
    R6.stage_off()
    pts = [(9.0 * math.cos(a), 5.6 * math.sin(a), 1.5 + 0.5 * math.sin(2 * a)) for a in [TWO_PI * k / 16 for k in range(16)]]
    r = R11.fpv_loop2(M, pts, 180, lambda fr, pos, tan: (0.4, 0.0, 0.9), lens=20, bank_k=0.45, max_bank=26.0, corner=0.4, laps=2)
    az = {f: math.degrees(math.atan2(r.pos_at[f].y, r.pos_at[f].x)) for f in range(1, 181)}
    az[0], az[181] = az[180], az[1]
    for f in range(1, 182):
        if f > 1:
            while az[f] - az[f - 1] > 180:
                az[f] -= 360
            while az[f] - az[f - 1] < -180:
                az[f] += 360
    chase_overhead(M, truss('J'), az, 180, E=2000.0, aim=truss_aim('J'))
    return dict(what='A53-2 lit from above: two laps of the oval round the lift, and sixteen lights 4.4 m up on an oval just outside it, aimed in at it, flare one by one as the drone passes, so the light from above chases it round.',
                recipe=[f'Closed oval path flown twice, {r.min_speed:.0f}-{r.peak_speed:.0f} m/s, natural bank', f'{TRUSS_REC}; sixteen on an 11.2 x 7.2 m oval 4.4 m up', '20 mm, 180 frames, loops'],
                _names=FPV_NAMES)


@shot('A53-12', 'Light Chase From Above, Head-On', 'SCL1000', 'A53', 'The overhead comet races the other way round, sweeping past the drone four times a lap.', frames=180, batch='A53o1')
def A53_12(M):
    r, az = dark_orbit(M, 180, lambda p: 720.0 * p, lambda p: 5.0, lambda p: 1.2 + 0.35 * math.sin(4 * math.pi * p), lambda p: -12.0, (0.1, 0.0, 0.55))
    comet = {f: 180.0 - 1440.0 * (f - 1) / 180.0 for f in range(0, 182)}
    chase_overhead(M, truss('S'), comet, 180, E=1300.0, fade=20.0, aim=truss_aim('S'))
    return dict(what='A53-3 from above: the drone circles the loader while the trail of light from above races round the other way, four laps to the camera\'s two, so the light rushes over and past it again and again.',
                recipe=['Orbit 0 -> 720 deg Linear, 5 m out', f'{TRUSS_REC}; twelve on a 3.2 m ring 3.4 m up, lit by a comet running -1440 deg', '20 mm, 180 frames, loops'],
                _names=LEAN)


@shot('A53-13', 'Spotlight Follow From Above', 'KX033', 'A53', 'One spotlight above the excavator swings round with the drone, always lighting the side it sees.', frames=180, batch='A53o2')
def A53_13(M):
    r, az = dark_orbit(M, 180, lambda p: R11.quarters(p, a0=20.0, a=0.65), lambda p: 6.4, lambda p: 1.4 + 0.5 * math.cos(TWO_PI * 8 * p), lambda p: -12.0 - 5.0 * math.cos(TWO_PI * 8 * p), (0.0, 0.0, 1.0))
    # first render: the spot sat on a 2.2 m circle 5.5 m up (64 deg above the excavator), so it lit the tops and the
    # floor beyond the machine and left the side the camera sees in silhouette; now 45 deg up from the camera side
    L, c = overhead_beam(M, 'L_Follow', 0.0, 0.0, 5.0, 44.0, 3800.0, vis=0.8, reach=6.2)
    tgt = M.to_world((0.0, 0.0, 0.9))
    poses = []
    for f in range(0, 182):
        a = math.radians(az[f] + 25.0)
        poses.append((f, M.to_world((4.2 * math.cos(a), 4.2 * math.sin(a), 5.0)), tgt))
    aim_beam(L, c, 6.2, poses)
    L.data.energy = 3800.0
    c.color = (*WARM, 1.0)
    return dict(what='A single spotlight above the excavator that swings round with the drone, a little ahead of it, always aimed in at the side the camera sees, so the excavator is lit from above wherever the drone whips to and falls away into the dark behind.',
                recipe=['Orbit on eight Inverse S quarter turns (two laps), bobbing 0.9-1.9 m', 'One 44 deg soft spot with a faint see-through shaft, on a 4.2 m circle 5 m up (45 deg above the excavator), 25 deg ahead of the camera, aimed at the excavator', '20 mm, 180 frames, loops'],
                _names=LEAN)


@shot('A53-14', 'Light Chase From Above, Two Heights', 'SCL1000', 'A53', 'An inner ring of lights low overhead and an outer ring high up: the chase climbs to the high ring when the drone is high.', frames=180, batch='A53o2')
def A53_14(M):
    hfn = lambda p: 1.5 - 1.0 * math.cos(4 * math.pi * p)
    r, az = dark_orbit(M, 180, lambda p: 720.0 * p, lambda p: 5.2, hfn, lambda p: -12.0 + 4.0 * math.sin(4 * math.pi * p), (0.1, 0.0, 0.6))
    hi = lambda f: sstep(1.0, 2.2, hfn((f - 1) / 180.0))
    spots = truss('S', rad=2.6, h=2.8, cone=36.0) + truss('S', rad=3.9, h=5.0, cone=44.0, a0=15.0)
    chase_overhead(M, spots, az, 180, E=1300.0, aim=truss_aim('S'), weight=lambda i, f: (1.0 - 0.8 * hi(f)) if i < 12 else 0.25 + 0.75 * hi(f))
    return dict(what='Two rings of lights from above, both aimed in at the loader: an inner ring 2.8 m up and an outer ring 5 m up. The drone bobs between 0.5 m and 2.5 m, and the chase follows it: the lower inner lights flare when it is low, the high outer ring when it climbs.',
                recipe=['Orbit 0 -> 720 deg Linear, 5.2 m out, height 0.5-2.5 m on two cycles', f'{TRUSS_REC}; inner ring 2.6 m / 2.8 m up, outer ring 3.9 m / 5 m up, weighted by the drone\'s height', '20 mm, 180 frames, loops'],
                _names=LEAN)


@shot('A53-15', 'Light Rain', 'JLG450AJ', 'A53', 'A forest of narrow shafts of light from above, all angled in at the lift, each flaring as the drone passes it.', frames=180, batch='A53o2')
def A53_15(M):
    r, az = dark_orbit(M, 180, lambda p: R11.quarters(p, a0=0.0, a=0.6), lambda p: 9.6, lambda p: 1.6 + 0.4 * math.sin(4 * math.pi * p), lambda p: -11.0, (0.4, 0.0, 1.0), keep=RAIN_KEEP)
    chase_overhead(M, rain_spots(15.0), az, 180, E=2500.0, vis=1.2, fade=44.0, aim=RAIN_AIM)
    return dict(what='Light rain: thirty-eight narrow shafts of light from 5 and 6.5 m up on two ovals round the lift, all angled in onto it, and as the drone whips round each one flares and slowly fades, so it flies round a cage of light beams that switch on one after another. A dim light from above and behind keeps the whole lift readable between the shafts.',
                recipe=['Orbit on eight Inverse S quarter turns, 9.6 m out, 1.2-2 m up', 'Thirty-eight 15 deg spots with faint see-through shafts, aimed in along the lift, flaring as the drone passes, fading over 44 frames',
                        keep_rec(RAIN_KEEP), '20 mm, 180 frames, loops'],
                _names=LEAN)


@shot('A53-16', 'Light From Above, Pulse', 'KX033', 'A53', 'One big light above the excavator that swells on every whip and dims on the slow corners, with a faint ring chasing round.', frames=180, batch='A53o2')
def A53_16(M):
    qa = 0.7
    r, az = dark_orbit(M, 180, lambda p: R11.quarters(p, a0=0.0, a=qa), lambda p: 6.8, lambda p: 1.3 + 0.4 * math.cos(TWO_PI * 8 * p), lambda p: -12.0, (0.0, 0.0, 1.0))
    L, c = overhead_beam(M, 'L_Above', 0.0, 0.0, 6.5, 60.0, 5000.0, vis=0.8)
    keys = [(f, 0.35 + 0.65 * (0.5 + 0.5 * math.cos(TWO_PI * 8 * (f - 1) / 180.0))) for f in range(1, 182)]
    key_beam(L, c, keys, 5000.0)
    chase_overhead(M, truss('K'), az, 180, E=900.0, vis=0.5, aim=truss_aim('K'))
    return dict(what='A light right above the excavator that breathes with the motion: on every whip through a side it swells to full, and on every slow three-quarter view it dims to a third, while a faint ring of lights from above chases the drone round.',
                recipe=['Orbit on eight Inverse S quarter turns, 6.8 m out', 'Light above: 60 deg, 6.5 m up, 35-100 % in step with the whips; a faint ring of fourteen chasing lights 4.6 m up, aimed in', '20 mm, 180 frames, loops'],
                _names=LEAN)


@shot('A53-17', 'Light Chase, Floor to Above', 'SCL1000', 'A53', 'The floor comet with an echo above: each floor lamp flares, then the light above it flares a few frames later.', frames=180, batch='A53o3')
def A53_17(M):
    r, az = dark_orbit(M, 180, lambda p: R11.quarters(p, a0=0.0), lambda p: 4.4, lambda p: 1.2 + 0.3 * math.sin(4 * math.pi * p), lambda p: -12.0, (0.1, 0.0, 0.55))
    R11.chase_lamps(M, R11.ring(12, 2.5), az, 180, E=150.0)
    late = {f: (az[f - 6] if f >= 6 else az[f + 174] - 720.0) for f in range(0, 182)}       # the same comet, 6 frames behind
    chase_overhead(M, truss('S'), late, 180, E=1100.0, aim=truss_aim('S'))
    return dict(what='The light climbs: A53-5\'s floor comet chases round with the drone, and six frames behind it the light above at the same angle flares too, so every flash runs from the floor up to a light from above.',
                recipe=['Orbit on eight Inverse S quarter turns, as A53-5', 'Floor lamps on a 2.5 m ring (A53-5) plus twelve lights on a 3.2 m ring 3.4 m up, aimed in, lit six frames later', '20 mm, 180 frames, loops'],
                _names=LEAN)


@shot('A53-18', 'Light Chase From Above, Low', 'KX033', 'A53', 'A low lap at 60 cm under the ring of lights, looking up past the excavator into the shafts.', frames=180, batch='A53o3')
def A53_18(M):
    r, az = dark_orbit(M, 180, lambda p: 720.0 * p, lambda p: 6.4, lambda p: 0.6, lambda p: -10.0, (0.0, 0.0, 1.8), lens=18)
    chase_overhead(M, truss('K'), az, 180, E=2200.0, vis=1.2, aim=truss_aim('K'))
    return dict(what='The chase from down low: two laps 60 cm off the floor, aimed up at the excavator\'s cab, so the camera looks up past the machine at the shafts of light angling down onto it from the ring above as they flare.',
                recipe=['Orbit 0 -> 720 deg Linear, 6.4 m out, 0.6 m up, aimed at 1.8 m', f'{TRUSS_REC}; fourteen on a 4.6 m ring 4.6 m up', '18 mm, 180 frames, loops'],
                _names=LEAN)


@shot('A53-19', 'Scanning Lights From Above', 'JLG450AJ', 'A53', 'Four lights overhead sweep circles across the floor, crossing the lift, as the drone laps it.', frames=180, batch='A53o3')
def A53_19(M):
    r, az = dark_orbit(M, 180, lambda p: 720.0 * p, lambda p: 9.6, lambda p: 1.6 + 0.4 * math.sin(4 * math.pi * p), lambda p: -11.0, (0.4, 0.0, 1.0), keep=DIM_KEEP)
    for j in range(4):
        sgn = 1.0 if j % 2 == 0 else -1.0
        L, c = overhead_beam(M, f'L_Scan{j}', 0.0, 0.0, 6.5, 30.0, 3200.0, vis=0.9, reach=8.0)
        key_beam(L, c, [(1, 1.0), (181, 1.0)], 3200.0)
        poses = []
        for f in range(0, 182):
            ph = TWO_PI * (j / 4.0 + sgn * 2.0 * (f - 1) / 180.0)
            hx, hy = 2.0 * math.cos(ph + 0.6), 1.6 * math.sin(ph + 0.6)
            gx, gy = 3.8 * math.cos(-ph), 2.4 * math.sin(-ph)
            poses.append((f, M.to_world((hx, hy, 6.5)), M.to_world((gx, gy, 0.0))))
        aim_beam(L, c, 8.0, poses)
    return dict(what='Four searchlights from above: each hangs 6.5 m up and sweeps a circle of light across the floor, two the same way as the drone and two against it, so pools of light cross over the lift and each other while the drone laps it twice.',
                recipe=['Orbit 0 -> 720 deg Linear, 9.6 m out', 'Four 30 deg soft spots 6.5 m up, each sweeping two loops of a 7.6 x 4.8 m ellipse on the floor per 180 frames', keep_rec(DIM_KEEP), '20 mm, 180 frames, loops'],
                _names=LEAN)


@shot('A53-20', 'Light From Above, Breathing Ring', 'SCL1000', 'A53', 'All the lights above stay on, each swelling as the drone comes near and dimming as it moves away.', frames=180, batch='A53o3')
def A53_20(M):
    r, az = dark_orbit(M, 180, lambda p: R11.quarters(p, a0=0.0, a=0.6), lambda p: 5.0, lambda p: 1.2 + 0.3 * math.sin(4 * math.pi * p), lambda p: -12.0, (0.1, 0.0, 0.55))
    aim = truss_aim('S')
    for i, (x, y, h, cn) in enumerate(truss('S')):
        L, c = overhead_beam(M, f'L_Breath{i}', x, y, h, cn, 1300.0, vis=0.8, aim=aim(x, y))
        phi = math.degrees(math.atan2(y, x))
        keys = []
        for f in range(1, 182):
            dlt = abs(((az[f] - phi) + 180.0) % 360.0 - 180.0)
            keys.append((f, 0.18 + 0.82 * math.exp(-(dlt / 50.0) ** 2)))
        key_beam(L, c, keys, 1300.0)
    return dict(what='The ring of lights above always on, but breathing: every light glows at about a fifth of full until the drone comes round toward it, swells to full as it passes, and dims again behind it, a soft wave of light from above that rides round with the camera.',
                recipe=['Orbit on eight Inverse S quarter turns, 5 m out', 'Twelve lights on a 3.2 m ring 3.4 m up, aimed in, at 18 % plus a smooth swell to 100 % within about 50 deg of the camera', '20 mm, 180 frames, loops'],
                _names=LEAN)


# ------------------------------------------------------------------------------- cut style (A53-8) from above
SIX_J = [(-50, 40, 9.0, 1.2, 20), (70, 160, 10.5, 3.2, 22), (190, 280, 8.0, 0.7, 18), (300, 390, 11.0, 4.2, 24), (60, 150, 8.6, 1.0, 18), (200, 290, 9.6, 2.4, 20)]
FOUR_S = [(-60, 60, 4.6, 1.0, 20), (100, 220, 5.6, 2.2, 18), (240, 360, 4.0, 0.6, 16), (20, 140, 6.0, 3.0, 22)]
SIX_K = [(-50, 40, 7.0, 1.2, 20), (70, 160, 8.0, 3.0, 22), (190, 280, 6.4, 0.7, 18), (300, 390, 8.6, 4.0, 24), (60, 150, 6.8, 1.0, 18), (200, 290, 7.4, 2.4, 20)]
EIGHT_S = [(0, 70, 4.6, 1.0, 20), (110, 180, 5.6, 2.6, 18), (220, 290, 4.0, 0.5, 16), (330, 400, 6.0, 3.2, 22),
           (60, 130, 4.2, 0.8, 18), (170, 240, 5.2, 2.0, 20), (280, 350, 3.8, 0.5, 16), (30, 100, 6.4, 3.6, 24)]


@shot('A53-21', 'Light Cuts From Above, Lift', 'JLG450AJ', 'A53', 'A53-8 lit from above: six whip set-ups round the lift, the lights above flaring as each whip passes and flashing on at every cut.', mb_pos='START', frames=180, batch='A53c1')
def A53_21(M):
    chase_cuts_over(M, 180, SIX_J, truss('J'), (0.4, 0.0, 1.0), E=2000.0, aim=truss_aim('J'), keep=DIM_KEEP)
    return dict(what='Your A53-8 with the lights moved up: six whip set-ups round the lift in the dark, each an Inverse S, and an oval of sixteen lights 4.4 m up, aimed in at the lift, that flare as the camera whips past their angle and flash on at every cut where the new angle lands.',
                recipe=['Six set-ups of 30 frames, 8-11 m out, 0.7-4.2 m up', f'{TRUSS_REC}; sixteen on an 11.2 x 7.2 m oval 4.4 m up', keep_rec(DIM_KEEP), 'Shutter Position Start; 180 frames, loops'],
                _names=LEAN)


@shot('A53-22', 'Light Cuts From Above, Loader', 'SCL1000', 'A53', 'A53-6 lit from above: four whip set-ups round the loader, a burst of light from above at every cut.', mb_pos='START', frames=180, batch='A53c1')
def A53_22(M):
    chase_cuts_over(M, 180, FOUR_S, truss('S'), (0.1, 0.0, 0.55), E=1300.0, aim=truss_aim('S'), keep=DIM_KEEP)     # first render went black mid set-up
    return dict(what='The four-set-up light cuts on the loader with the lights above: each 120 deg whip on an Inverse S makes the lights above flare as it passes, and every cut lands on a flash from the lights above the new angle.',
                recipe=['Four set-ups of 45 frames: 4.6 m / 1 m, 5.6 m / 2.2 m, 4 m / 0.6 m, 6 m / 3 m', f'{TRUSS_REC}; twelve on a 3.2 m ring 3.4 m up', keep_rec(DIM_KEEP), 'Shutter Position Start; 180 frames, loops'],
                _names=LEAN)


@shot('A53-23', 'Light Cuts From Above, Excavator', 'KX033', 'A53', 'Six whip set-ups round the excavator with a ring of lights above.', mb_pos='START', frames=180, batch='A53c1')
def A53_23(M):
    chase_cuts_over(M, 180, SIX_K, truss('K'), (0.0, 0.0, 1.0), E=2200.0, aim=truss_aim('K'))
    return dict(what='The light cuts from above on the excavator: six whip set-ups at different heights and distances, and fourteen lights 4.6 m up, aimed in at it, that flare with every whip and flash on at each cut.',
                recipe=['Six set-ups of 30 frames, 6.4-8.6 m out, 0.7-4 m up', f'{TRUSS_REC}; fourteen on a 4.6 m ring 4.6 m up', 'Shutter Position Start; 180 frames, loops'],
                _names=LEAN)


@shot('A53-24', 'Light Cuts From Above, Eight Quick', 'SCL1000', 'A53', 'Eight quicker whip set-ups round the loader, a flash from above on every cut.', mb_pos='START', frames=180, batch='A53c1')
def A53_24(M):
    chase_cuts_over(M, 180, EIGHT_S, truss('S'), (0.1, 0.0, 0.55), E=1300.0, aim=truss_aim('S'), keep=DIM_KEEP)
    return dict(what='A faster rhythm: eight whip set-ups of about 22 frames round the loader, low and high alternating, the lights above flaring with each whip and flashing at each of the eight cuts.',
                recipe=['Eight set-ups of 22-23 frames, 3.8-6.4 m out, 0.5-3.6 m up', f'{TRUSS_REC}; twelve on a 3.2 m ring 3.4 m up', keep_rec(DIM_KEEP), 'Shutter Position Start; 180 frames, loops'],
                _names=LEAN)


@shot('A53-25', 'Light Cuts, All Flash, Lift', 'JLG450AJ', 'A53', 'Every light above flashes on together at each cut, then fades as the next set-up whips in.', mb_pos='START', frames=180, batch='A53c2')
def A53_25(M):
    chase_cuts_over(M, 180, SIX_J, truss('J'), (0.4, 0.0, 1.0), E=2000.0, flash_all=True, aim=truss_aim('J'))
    return dict(what='The cut lands on a full flash from above: at every cut all sixteen lights over the lift flash on together and fade over a second, then the whip carries the chase round until the next cut flashes them all again.',
                recipe=['Six set-ups of 30 frames as A53-21', 'All sixteen lights above flash on at every cut, fading over 26 frames; the chase runs between', 'Shutter Position Start; 180 frames, loops'],
                _names=LEAN)


@shot('A53-26', 'Light Cuts, All Flash, Loader', 'SCL1000', 'A53', 'The loader cuts with the whole ring above flashing at every cut.', mb_pos='START', frames=180, batch='A53c2')
def A53_26(M):
    chase_cuts_over(M, 180, FOUR_S, truss('S'), (0.1, 0.0, 0.55), E=1300.0, flash_all=True, aim=truss_aim('S'), keep=DIM_KEEP)     # first render went black mid set-up
    return dict(what='Four set-ups round the loader, each cut landing on a flash of the whole ring of lights above, which fades as the next whip carries the chase round.',
                recipe=['Four set-ups of 45 frames as A53-22', 'All twelve lights above flash at each cut', keep_rec(DIM_KEEP), 'Shutter Position Start; 180 frames, loops'],
                _names=LEAN)


@shot('A53-27', 'Light Cuts, All Flash, Excavator', 'KX033', 'A53', 'The excavator cuts with the whole ring flashing at every cut.', mb_pos='START', frames=180, batch='A53c2')
def A53_27(M):
    chase_cuts_over(M, 180, SIX_K, truss('K'), (0.0, 0.0, 1.0), E=2200.0, flash_all=True, aim=truss_aim('K'))
    return dict(what='Six whip set-ups round the excavator, and on every cut all fourteen lights above flash on together and fade, so each new angle arrives in a burst of light from above.',
                recipe=['Six set-ups of 30 frames as A53-23', 'All fourteen lights above flash at each cut', 'Shutter Position Start; 180 frames, loops'],
                _names=LEAN)


@shot('A53-28', 'Light Cuts, Center Beam', 'SCL1000', 'A53', 'A single big light above the loader that snaps on at every cut and fades through each set-up.', mb_pos='START', frames=180, batch='A53c2')
def A53_28(M):
    r, bounds, out = chase_cuts_over(M, 180, EIGHT_S, truss('S'), (0.1, 0.0, 0.55), E=600.0, vis=0.4, aim=truss_aim('S'), keep=DIM_KEEP)
    L, c = overhead_beam(M, 'L_Above', 0.1, 0.0, 6.0, 56.0, 4500.0, vis=0.8)
    fr = []
    starts = [1] + bounds[1:-1]
    for s, e in zip(starts, bounds[1:]):
        for f in range(s, e):
            fr.append((f, 0.25 + 0.75 * math.exp(-(f - s) / 9.0)))
    fr.append((181, 1.0))
    key_beam(L, c, fr, 4500.0)
    return dict(what='Eight quick set-ups round the loader with one big light right above it that snaps to full on every cut and fades to a quarter through the set-up, while a faint ring of lights above chases the whips.',
                recipe=['Eight set-ups of 22-23 frames as A53-24', 'Light above: 56 deg, 6 m up, full at each cut, fading to 25 % over about 9 frames; faint ring at 600 W', keep_rec(DIM_KEEP), 'Shutter Position Start; 180 frames, loops'],
                _names=LEAN)


@shot('A53-29', 'Light Cuts, Light Rain', 'JLG450AJ', 'A53', 'The six lift cuts through a cage of narrow shafts of light angled in from above.', mb_pos='START', frames=180, batch='A53c3')
def A53_29(M):
    chase_cuts_over(M, 180, SIX_J, rain_spots(15.0), (0.4, 0.0, 1.0), E=2500.0, vis=1.2, aim=RAIN_AIM, keep=RAIN_KEEP, fade=36.0)
    return dict(what='The six whip set-ups round the lift through the light rain: thirty-eight narrow shafts from above, angled in onto the lift, flare as each whip passes and flash where each cut lands, with a dim light from above keeping the whole lift readable.',
                recipe=['Six set-ups of 30 frames as A53-21', 'Thirty-eight 15 deg spots 5 and 6.5 m up on two ovals, aimed in along the lift, fading over 36 frames', keep_rec(RAIN_KEEP), 'Shutter Position Start; 180 frames, loops'],
                _names=LEAN)


@shot('A53-30', 'Light Cuts, Two Heights', 'SCL1000', 'A53', 'The loader cuts under two rings of lights from above, one low, one high.', mb_pos='START', frames=180, batch='A53c3')
def A53_30(M):
    spots = truss('S', rad=2.6, h=2.8, cone=36.0) + truss('S', rad=3.9, h=5.0, cone=44.0, a0=15.0)
    chase_cuts_over(M, 180, EIGHT_S, spots, (0.1, 0.0, 0.55), E=1200.0, aim=truss_aim('S'), keep=DIM_KEEP)
    return dict(what='Eight set-ups round the loader under two rings of lights from above, 2.8 m and 5 m up, both aimed in, both chasing the whips and flashing at the cuts, so the light comes from two heights at once.',
                recipe=['Eight set-ups of 22-23 frames', 'Inner ring 2.6 m / 2.8 m up, outer ring 3.9 m / 5 m up, aimed in', keep_rec(DIM_KEEP), 'Shutter Position Start; 180 frames, loops'],
                _names=LEAN)


@shot('A53-31', 'Light Cuts, Excavator, Wide Cones', 'KX033', 'A53', 'The excavator cuts with fewer, wider lights from higher up: eight big pools of light.', mb_pos='START', frames=180, batch='A53c3')
def A53_31(M):
    chase_cuts_over(M, 180, SIX_K, truss('K', n=8, rad=5.0, h=6.5, cone=46.0), (0.0, 0.0, 1.0), E=3400.0, vis=0.9, aim=truss_aim('K'))
    return dict(what='The excavator cuts lit by eight big lights 6.5 m up with wide 46 deg beams aimed in at it: fewer, larger pools of light that flare with the whips and flash at the cuts.',
                recipe=['Six set-ups of 30 frames as A53-23', 'Eight 46 deg spots on a 5 m ring 6.5 m up, 3400 W, aimed in', 'Shutter Position Start; 180 frames, loops'],
                _names=LEAN)


@shot('A53-32', 'Light Cuts, Lift, Cool Light', 'JLG450AJ', 'A53', 'The lift cuts lit from above in a cooler white, with a faint light above the lift between flashes.', mb_pos='START', frames=180, batch='A53c3')
def A53_32(M):
    r, bounds, out = chase_cuts_over(M, 180, SIX_J, truss('J'), (0.4, 0.0, 1.0), E=2000.0, color=COOL, aim=truss_aim('J'))
    L, c = overhead_beam(M, 'L_Above', 0.4, 0.0, 6.5, 62.0, 1400.0, color=COOL, vis=0.5)
    key_beam(L, c, [(1, 1.0), (181, 1.0)], 1400.0, color=COOL)
    return dict(what='The lift cuts from above in a cooler white light, with a faint light always on above the lift so it never goes fully black between the flashes.',
                recipe=['Six set-ups of 30 frames as A53-21', 'Ring of lights above in cool white (0.86, 0.92, 1.0); a faint 62 deg light above the lift always on', 'Shutter Position Start; 180 frames, loops'],
                _names=LEAN)


# =============================================================================== X: orthographic camera
ODIST = 40.0                                              # the camera sits this far back along its view (size does not change with it)
ISO = math.degrees(math.atan(1.0 / math.sqrt(2.0)))       # 35.26 deg down: a true isometric view
ORTHO_NAMES = dict(FPV_NAMES)
ORTHO_NAMES[('CAM_Data', 'ortho_scale', 0)] = ('Ortho width', 'm')
ORTHO_REC = 'Orthographic camera (no perspective): Orthographic Scale = the frame width in metres, keyed per frame; the camera sits 40 m back along its view'


def ortho_R(az, el, roll=0.0):
    """Rotation of a camera looking at its target from azimuth az and elevation el (deg, machine frame), rolled about
    the view; built from the angles, so straight down (el 90) and over the top are fine."""
    return (Matrix.Rotation(math.radians(az) + math.pi / 2, 3, 'Z') @ Matrix.Rotation(math.pi / 2 - math.radians(el), 3, 'X')
            @ Matrix.Rotation(math.radians(roll), 3, 'Z'))


def ortho_back(az, el):
    a, e = math.radians(az), math.radians(el)
    return Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))


def fit_ortho(M, az, el, target, fill=0.86, roll=0.0, aspect=16 / 9, pts=None):
    """Ortho width at which the machine's box (or the points pts) fills `fill` of the frame from this view."""
    R = ortho_R(az, el, roll)
    right, up = R @ Vector((1, 0, 0)), R @ Vector((0, 1, 0))
    T = Vector(target)
    P = [Vector(c) for c in (pts or M.corners)]
    w = max(abs((c - T).dot(right)) for c in P)
    h = max(abs((c - T).dot(up)) for c in P)
    return max(2.0 * w, 2.0 * aspect * h) / fill


def fit_lap(M, el, target, fill=0.86, a0=0.0, a1=360.0, step=7.5, pts=None):
    k = max(1, int(abs(a1 - a0) / step))
    return max(fit_ortho(M, a0 + (a1 - a0) * i / k, el, target, fill, pts=pts) for i in range(k + 1))


def ortho_rig(M, scale):
    r = R10.free_rig(M, 50.0)
    cd = r.cam.data
    cd.type = 'ORTHO'
    cd.ortho_scale = scale
    cd.clip_start, cd.clip_end = 0.5, 1000.0
    return r


def key_ortho(r, n, state, cuts=()):
    """Key the orthographic camera on every frame from state(f) -> dict(az, el, scale, t[, roll, dist]). Cuts as in
    R11.key_orbit_frames (the frame before a cut runs on to f + 0.5, then holds), so a whip cut blurs on both sides."""
    cutset = set(cuts)
    lk, rk, sk = {0: [], 1: [], 2: []}, {0: [], 1: [], 2: []}, []
    prev = [None]

    def pose(f, interp):
        s = state(f)
        R = ortho_R(s['az'], s['el'], s.get('roll', 0.0))
        pos = Vector(s['t']) + ortho_back(s['az'], s['el']) * s.get('dist', ODIST)
        e = R.to_euler('XYZ', prev[0]) if prev[0] is not None else R.to_euler('XYZ')
        prev[0] = e
        for k in range(3):
            lk[k].append(K(f, pos[k], interp=interp))
            rk[k].append(K(f, e[k], interp=interp))
        sk.append(K(f, s['scale'], interp=interp))
    for f in range(0, n + 2):
        pose(f, 'LINEAR')
        if (f + 1) in cutset and 1 <= f <= n:
            pose(f + 0.5, 'CONSTANT')
    for k in range(3):
        SL.anim(r.cam, 'location', k, lk[k], deg=False)
        SL.anim(r.cam, 'rotation_euler', k, rk[k], deg=False)
    SL.anim(r.cam.data, 'ortho_scale', 0, sk, deg=False)
    return r


def snap_prog(t, m=0.15, w=0.07):
    """0 -> 1 over t in 0..1: a slow drift (m x the average speed) at both ends, and the move itself in one fast snap in
    the middle (a smooth logistic step); repeated, it gives snap, drift, snap with no stop."""
    sg = lambda x: 1.0 / (1.0 + math.exp(-x))
    a, b = sg(-0.5 / w), sg(0.5 / w)
    return m * t + (1.0 - m) * (sg((t - 0.5) / w) - a) / (b - a)


def mid(M, z=0.5):
    return (0.0, 0.0, z * M.height)


def blend_log(a, b, w):
    return a * (b / a) ** w


@shot('X1', 'Iso Turntable, Inverse S', 'SCL1000', None, 'Orthographic at a true isometric angle: one lap that whips through the front, sides and back and slows on every three-quarter view; loops.', family='X', kind='new', batch='XO1')
def X1(M):
    T = mid(M)
    s = fit_lap(M, ISO, T)
    r = ortho_rig(M, s)
    key_ortho(r, 90, lambda f: dict(az=R11.quarters((f - 1) / 90.0, laps=1, a=0.8, a0=0.0), el=ISO, scale=s, t=T))
    return dict(what='The loader as an isometric model: an orthographic camera (no perspective, so the machine and the floor grid keep their parallel lines, like a diorama or a game view) at the true isometric angle, 35.3 deg down. It makes one lap on Inverse S quarter turns: whipping through the front, the sides and the back at 1.8x the average speed and slowing to 0.2x on each three-quarter view, where the isometric look is strongest. Loops.',
                recipe=[ORTHO_REC, f'Isometric: 35.3 deg down; width {s:.1f} m', 'Orbit 360 deg on four Inverse S quarter turns: 7.2 deg/frame through the front, sides and back, 0.8 deg/frame on the three-quarter views', '90 frames, loops'],
                _names=ORTHO_NAMES)


@shot('X2', 'Iso Snaps', 'KX033', None, 'The game-camera turn: four 90 deg snaps between the isometric views, drifting between them, with a gentle zoom in on each view.', family='X', kind='new', batch='XO1')
def X2(M):
    T = mid(M, 0.45)
    s = fit_lap(M, ISO, T)
    r = ortho_rig(M, s)

    def st(f):
        q = 4.0 * (f - 1) / 90.0
        k = math.floor(q)
        t = q - k
        u = (t + 0.5) % 1.0
        return dict(az=45.0 + 90.0 * (k + snap_prog(t)), el=ISO, scale=s * (1.0 - 0.08 * (0.5 - 0.5 * math.cos(TWO_PI * u))), t=T)
    key_ortho(r, 90, st)
    return dict(what='The isometric game-camera turn: the view sits on one isometric angle drifting slowly, then snaps 90 deg round to the next in a few frames with heavy motion blur, four times, once round the excavator. Between snaps it eases in about 8 % and the snap carries it back out. Loops.',
                recipe=[ORTHO_REC, f'Isometric, width {s:.1f} m, easing to {0.92 * s:.1f} m on each view', 'Four 90 deg snaps (about 13 deg/frame at the peak), drifting at 0.6 deg/frame between them', '90 frames, loops'],
                _names=ORTHO_NAMES)


@shot('X3', 'Plan View Spin', 'JLG450AJ', None, 'Straight down, like a blueprint: the lift spins under the camera, whipping at the start and end and slowing in the middle as it zooms in; loops.', family='X', kind='new', batch='XO1')
def X3(M):
    T = mid(M)
    s = fit_lap(M, 90.0, T)
    r = ortho_rig(M, s)

    def st(f):
        p = (f - 1) / 90.0
        return dict(az=-90.0 + 360.0 * R11.inv_s(p, 0.75), el=90.0, scale=s * (1.0 - 0.27 * (0.5 - 0.5 * math.cos(TWO_PI * p))), t=T)
    key_ortho(r, 90, st)
    return dict(what='A plan view: the orthographic camera looks straight down on the lift, so it reads like a blueprint on the floor grid. The picture spins a full turn on an Inverse S, whipping round at the start and end (7 deg/frame, with the grid streaking) and slowing to a crawl in the middle, where it also eases in 27 % on the lift lying across the frame. Loops.',
                recipe=[ORTHO_REC, f'Straight down; width {s:.1f} m at the ends, {0.73 * s:.1f} m in the middle', 'Spin 360 deg, Inverse S: 1.75x the average speed at the ends, 0.25x in the middle', '90 frames, loops'],
                _names=ORTHO_NAMES)


@shot('X4', 'Side-Scroller', 'SCL1000', None, 'A flat side view that slides along the loader like a 2D side-scroller, turning from the front three-quarter to the rear three-quarter as it passes.', family='X', kind='new', batch='XO1')
def X4(M):
    el = 12.0
    zc = 0.5 * M.height
    s = fit_ortho(M, 90.0, el, (0.0, 0.0, zc), fill=0.55)
    X0 = 0.5 * s + 0.4
    r = ortho_rig(M, s)

    def st(f):
        u = R11.inv_s((f - 1) / 89.0, 0.75)
        return dict(az=55.0 + 70.0 * u, el=el, scale=s, t=(X0 - 2.0 * X0 * u, 0.0, zc))
    key_ortho(r, 90, st)
    return dict(what='A side-scroller: an orthographic camera 12 deg above the floor slides along the loader from front to back, so the loader seems to drive across the frame from right to left, half off the frame at each end. The slide is an Inverse S, whipping in, gliding through the middle at a crawl and whipping out, and the view turns with it from the front three-quarter, through the flat side elevation, to the rear three-quarter.',
                recipe=[ORTHO_REC, f'12 deg down, width {s:.1f} m; the frame slides {2 * X0:.1f} m along the loader', 'Slide and turn (55 -> 125 deg) on one Inverse S: 1.75x the average speed at the ends, 0.25x in the middle', '90 frames'],
                _names=ORTHO_NAMES)


@shot('X5', 'Iso Detail Punches', 'KX033', None, 'An isometric drift round the excavator that eases in on three details: the bucket, the Kubota logo on the boom, the cab.', family='X', kind='new', batch='XO2')
def X5(M):
    el = 38.0
    T0 = Vector(mid(M, 0.45))
    s = fit_lap(M, el, T0, a0=20.0, a1=110.0)
    r = ortho_rig(M, s)
    poi = M.poi
    det = [(Vector(poi['bucket']['center']) if 'bucket' in poi else Vector((1.6, -0.2, 0.3)), 0.36),
           (Vector(poi['decal_boom']['center']) if 'decal_boom' in poi else Vector((1.1, -0.13, 2.1)), 0.3),
           (Vector(poi['cab']['center']) if 'cab' in poi else Vector((-1.4, 0.1, 1.9)), 0.42)]

    def st(f):
        q = 3.0 * (f - 1) / 90.0
        k = min(int(q), 2)
        t = q - k
        b = sstep(0.0, 0.32, t) * (1.0 - sstep(0.68, 1.0, t))
        creep = 1.0 - 0.07 * sstep(0.32, 0.68, t)
        D, ratio = det[k]
        return dict(az=20.0 + 90.0 * (f - 1) / 90.0, el=el, scale=s * (ratio * creep) ** b, t=tuple(T0.lerp(D, b)))
    key_ortho(r, 90, st)
    return dict(what='An isometric drift a quarter of the way round the excavator, and three times it eases in on a detail and back out: the bucket teeth, the Kubota logo on the boom, then the cab. Each push in is a smooth ease over 10 frames that slides the frame onto the detail, it keeps creeping in while it holds, then eases back out to the whole machine.',
                recipe=[ORTHO_REC, f'38 deg down; width {s:.1f} m wide, about {0.33 * s:.1f} m on a detail', 'Orbit 20 -> 110 deg at 1 deg/frame (Linear); three 30-frame punches: 10 frames in, a 7 % creep, 10 frames out', '90 frames'],
                _names=ORTHO_NAMES)


@shot('X6', 'Map Pan', 'JLG450AJ', None, 'A high isometric view that pans across the lift corner to corner while turning, like a strategy-game camera.', family='X', kind='new', batch='XO2')
def X6(M):
    el = 52.0
    T = Vector(mid(M, 0.4))
    s = fit_lap(M, el, T, fill=0.8, a0=25.0, a1=95.0)
    r = ortho_rig(M, s)
    R = ortho_R(60.0, el)
    right = R @ Vector((1, 0, 0))
    g = -Vector((math.cos(math.radians(60.0)), math.sin(math.radians(60.0)), 0.0))
    V = right * (0.22 * s) + g * (0.22 * s * (9 / 16) / math.sin(math.radians(el)))

    def st(f):
        u = R11.inv_s((f - 1) / 89.0, 0.75)
        return dict(az=25.0 + 70.0 * u, el=el, scale=s, t=tuple(T + V * (1.0 - 2.0 * u)))
    key_ortho(r, 90, st)
    return dict(what='A strategy-game camera: an orthographic view 52 deg down that pans diagonally across the lift, which slides from the bottom-left corner of the frame to the top-right, turning 70 deg as it goes, so the lift slides in, swings round in the middle of the frame and slides out. The pan and turn are one Inverse S: fast at both ends, a slow glide in the middle.',
                recipe=[ORTHO_REC, f'52 deg down, width {s:.1f} m', 'Diagonal pan corner to corner and a 25 -> 95 deg turn on one Inverse S (1.75x / 0.25x)', '90 frames'],
                _names=ORTHO_NAMES)


@shot('X7', 'Iso Bank', 'SCL1000', None, 'Two isometric laps on Inverse S quarter turns, the frame banking into every whip and the view dipping lower as it whips.', family='X', kind='new', batch='XO2')
def X7(M):
    T = mid(M)

    def view(p):
        c = math.cos(TWO_PI * 8 * p)
        return R11.quarters(p, laps=2, a=0.7, a0=0.0), ISO - 11.0 * c, -6.5 * (1.0 + c)
    s = max(fit_ortho(M, *view(i / 360.0)[:2], T, roll=view(i / 360.0)[2]) for i in range(360))
    r = ortho_rig(M, s)

    def st(f):
        az, el, roll = view((f - 1) / 90.0)
        return dict(az=az, el=el, roll=roll, scale=s, t=T)
    key_ortho(r, 90, st)
    return dict(what='Two fast isometric laps round the loader on Inverse S quarter turns, flown like a drone: on every whip through the front, side or back the frame banks 13 deg into the turn and the view dips to 24 deg, and on each three-quarter view it levels out and rises to 46 deg as it slows. Loops.',
                recipe=[ORTHO_REC, f'Width {s:.1f} m; elevation 24-46 deg and bank 0-13 deg in step with the whips', 'Orbit 720 deg on eight Inverse S quarter turns: 13.6 deg/frame on the whips, 2.4 on the corners', '90 frames, loops'],
                _names=ORTHO_NAMES)


@shot('X8', 'Flat to Deep', 'KX033', None, 'A dolly zoom from an ortho-flat 600 mm view 170 m away to 18 mm up close: the flat picture unfolds into deep perspective.', family='X', kind='new', batch='XO2')
def X8(M):
    T = Vector(mid(M, 0.45))
    el = 24.0
    r = R10.free_rig(M, 600.0)
    r.cam.data.clip_end = 2500.0

    def lens_at(f):
        t = (f - 1) / 89.0
        u = 0.55 * t + 0.45 * t * t
        return 600.0 * (18.0 / 600.0) ** u

    def az_at(f):
        return 25.0 + 35.0 * (f - 1) / 89.0
    dist = {f: R6.fit_arc(M, lens_at(f), az_at(f), el, tuple(T), fill=0.78) for f in range(0, 92)}

    def st(f):
        f0 = int(math.floor(f))
        d = dist[f0] + (dist[min(f0 + 1, 91)] - dist[f0]) * (f - f0)
        b = ortho_back(az_at(f), el)
        return T + b * d, -b, 0.0, lens_at(f)
    R11B.key_free_frames(r, 90, st)
    return dict(what='From flat to deep: it opens on a 600 mm lens about 170 m away, which looks orthographic (the excavator and the floor grid with parallel lines, no depth), and dolly-zooms all the way in to 18 mm a few metres away while keeping the excavator the same size, so the picture unfolds into deep perspective: the grid lines fan out, the boom reaches toward the lens and the floor stretches away. It accelerates as it goes, ending fast.',
                recipe=['Perspective camera; lens 600 -> 18 mm (equal ratio per frame, speeding up), distance matched to keep the excavator 78 % of the frame', f'24 deg down, orbit 25 -> 60 deg; distance {dist[1]:.0f} m -> {dist[90]:.1f} m', '90 frames'],
                _names=FPV_NAMES)


DRAW_VIEWS = [(90.0, 4.0, 0.0), (0.0, 4.0, 0.0), (-90.0, 90.0, 0.0), (-135.0, ISO, 0.0), (-180.0, 4.0, 0.0), (-225.0, 45.0, 0.0), (-270.0, 4.0, 0.0)]


@shot('X9', 'Drawing Views', 'JLG450AJ', None, 'The views of a technical drawing, snapping from one to the next: side elevation, front, plan, isometric, rear, high isometric; loops.', family='X', kind='new', frames=180, batch='XO3')
def X9(M):
    T = mid(M, 0.5)
    sc = [fit_ortho(M, a, e, T, fill=0.8) for a, e, _ in DRAW_VIEWS]
    r = ortho_rig(M, sc[0])

    def st(f):
        q = 6.0 * (f - 1) / 180.0
        cyc = math.floor(q / 6.0)                 # frame 0 and frame 181 belong to the cycle before / after (loop)
        qq = q - 6.0 * cyc
        k = min(int(math.floor(qq)), 5)
        u = snap_prog(qq - k, m=0.18, w=0.08)
        (a0, e0, r0), (a1, e1, r1) = DRAW_VIEWS[k], DRAW_VIEWS[k + 1]
        return dict(az=a0 + (a1 - a0) * u - 360.0 * cyc, el=e0 + (e1 - e0) * u, roll=r0 + (r1 - r0) * u, scale=blend_log(sc[k], sc[k + 1], u), t=T)
    key_ortho(r, 180, st)
    return dict(what='The lift as a technical drawing: the orthographic camera holds each of the standard drawing views, drifting slightly, and snaps to the next every 30 frames: the side elevation, the front elevation, the plan from straight above, an isometric view, the rear elevation and a high isometric, then back to the side, so it loops. Each snap is a few frames of fast, blurred motion, and the width changes with the view.',
                recipe=[ORTHO_REC, 'Views: left side (4 deg), front (4 deg), plan (90 deg), isometric (35.3 deg), rear (4 deg), high isometric (45 deg); 30 frames each',
                        f'Snaps of 45-90 deg in about 8 frames, drift at 0.18x between; width {min(sc):.1f}-{max(sc):.1f} m', '180 frames, loops'],
                _names=ORTHO_NAMES)


@shot('X10', 'Ortho Cut Set', 'SCL1000', None, 'Six orthographic set-ups cut whip into whip: isometric, flat side, top-down, close on the bucket, Dutch high, low round the back; loops.', family='X', kind='new', mb_pos='START', frames=180, batch='XO3')
def X10(M):
    T = Vector(mid(M))
    s_iso = fit_lap(M, ISO, T)
    bucket = Vector(M.poi['bucket']['center']) if 'bucket' in M.poi else Vector((1.0, 0.0, 0.25))
    # set-up 6 was a wide view (1.6x) that held on the loader's back, small in the grid; now a fitted low view whose
    # slow middle sits on the rear three-quarter
    S = [(0.0, ISO, s_iso, T, 0.0), (100.0, 8.0, fit_lap(M, 8.0, T, fill=0.7, a0=100.0, a1=190.0), T, 0.0),
         (200.0, 88.0, fit_lap(M, 88.0, T, a0=200.0, a1=290.0), T, 0.0), (300.0, 30.0, 0.42 * s_iso, bucket, 0.0),
         (40.0, 55.0, 1.05 * s_iso, T, 14.0), (180.0, 18.0, fit_lap(M, 18.0, T, fill=0.8, a0=180.0, a1=270.0), T, 0.0)]
    W = [x[2] for x in S]
    bounds = [1 + 30 * k for k in range(6)] + [181]
    r = ortho_rig(M, s_iso)

    def st(f):
        i, t, L = R11.seg_of(f, bounds)
        a0, el, sc, tt, roll = S[i]
        return dict(az=a0 + 90.0 * R11B.o2b_p(t, 3.2, 0.4), el=el, scale=sc, t=tuple(tt), roll=roll)
    key_ortho(r, 180, st, cuts=bounds[1:-1])
    return dict(what='The cut loop in orthographic: six set-ups of 30 frames, each whipping 90 deg round the loader on an Inverse S, all the same way, and every cut lands mid-whip: an isometric view, a flat side view 8 deg up, a top-down, a close isometric on the bucket, a high view tilted 14 deg, and a low view 18 deg up that slows on the rear three-quarter. Loops.',
                recipe=[ORTHO_REC, 'Six set-ups of 30 frames, each 90 deg on an Inverse S (3.2x the average speed at the ends, 0.4x in the middle)', f'Widths {min(W):.1f}-{max(W):.1f} m; elevations 8-88 deg', 'Shutter Position Start; 180 frames, loops'],
                _names=ORTHO_NAMES)


X11_KEEP = dict(Top=0.35, Rim_L=0.4, Rim_R=0.4)         # a dim top and rim so the whole lift reads in the dark (16 / 22 % was too dark)


@shot('X11', 'Ortho Light Chase', 'JLG450AJ', None, 'A53-2\'s light chase in orthographic: the oval of floor lights flares round the lift as the isometric view whips round it.', family='X', kind='new', frames=180, batch='XO3')
def X11(M):
    keep_stage(X11_KEEP)
    T = Vector(mid(M, 0.4))
    lamps = R11.ring(16, 1.0, sx=4.6, sy=2.2)
    el = 40.0
    s = fit_lap(M, el, T, fill=0.9, pts=list(M.corners) + [Vector(l) for l in lamps])
    r = ortho_rig(M, s)
    azf = lambda p: R11.quarters(p, laps=2, a=0.6, a0=0.0)
    key_ortho(r, 180, lambda f: dict(az=azf((f - 1) / 180.0), el=el, scale=s, t=tuple(T)))
    az = {f: azf((f - 1) / 180.0) for f in range(0, 182)}
    R11.chase_lamps(M, lamps, az, 180, E=250.0)
    return dict(what='The light chase seen orthographically: in the dark, the camera circles the lift twice at 40 deg on Inverse S quarter turns, and the oval of sixteen light-only floor lamps flares as it passes each one and fades behind, so a comet of light runs round the lift in a flat, diagram-like view. A dim light from above and behind keeps the whole lift readable between the flares.',
                recipe=[ORTHO_REC, f'40 deg down, width {s:.1f} m', 'Orbit 720 deg on eight Inverse S quarter turns (1.6x / 0.4x); sixteen floor lamps on a 9.2 x 4.4 m oval, triggered by the camera angle',
                        keep_rec(X11_KEEP), '180 frames, loops'],
                _names=ORTHO_NAMES)


@shot('X12', 'Spiral Up and Over', 'KX033', None, 'Two orthographic laps that spiral up from a low side view to straight overhead and back down; loops.', family='X', kind='new', frames=180, batch='XO3')
def X12(M):
    T = mid(M, 0.45)
    s_lo, s_hi = fit_lap(M, 6.0, T), fit_lap(M, 90.0, T)
    r = ortho_rig(M, s_lo)

    def st(f):
        p = (f - 1) / 180.0
        w = 0.5 - 0.5 * math.cos(TWO_PI * p)
        return dict(az=R11.quarters(p, laps=2, a=0.6, a0=0.0), el=6.0 + 84.0 * w, scale=blend_log(s_lo, s_hi, w), t=T)
    key_ortho(r, 180, st)
    return dict(what='A spiral in orthographic: two laps round the excavator on Inverse S quarter turns while the view rises from 6 deg, almost a flat side elevation, through the isometric angle to straight overhead at the halfway point, and back down, so it loops. The flat views fold through every angle in between.',
                recipe=[ORTHO_REC, f'Elevation 6 -> 90 -> 6 deg (one cosine cycle); width {s_lo:.1f} m low, {s_hi:.1f} m overhead', 'Orbit 720 deg on eight Inverse S quarter turns (1.6x / 0.4x)', '180 frames, loops'],
                _names=ORTHO_NAMES)


# =============================================================================== A45: drone inspections, 270 frames
def inspect(M, pts, aims, n=270, lens=14.0, start=0.8, end=0.9, bank_k=0.25, max_bank=12.0, pitch=(40.0, 56.0)):
    """A45's push-past as a long drone inspection: a smooth path up close at a steady pace (start / end x the average
    speed, never stopping), the view sliding from detail to detail (aims: (path fraction, point)). Flown like a drone:
    the view is keyed directly with a level horizon and a slight natural bank, its yaw smoothed and its downward pitch
    limited, so passing over the machine never flips or spins the picture (A45-3..6 used Track To)."""
    A = A_(n)
    av = [(fr, Vector(q)) for fr, q in aims]

    def aim(fr, pos, tan):
        if fr <= av[0][0]:
            return av[0][1]
        for (f0, q0), (f1, q1) in zip(av, av[1:]):
            if fr <= f1:
                return q0.lerp(q1, sstep(f0, f1, fr))
        return av[-1][1]
    aim.steady = (9.0, pitch[0], pitch[1])
    r = R11.fpv_open2(M, pts, [K(1, 0.0, vout=start * A, out=0.3), K(n, 1.0, vin=end * A, inn=0.3)], aim, n=n, lens=lens,
                      bank_k=bank_k, max_bank=max_bank, dir_sigma=4.0)
    return r


@shot('A45-7', 'Drone Inspection, Loader', 'SCL1000', 'A45', 'A45-6 carried on for 270 frames: a slow drone inspection all the way round the loader at half a metre, over the roof and back round the front.', frames=270, batch='A45i')
def A45_7(M):
    # first render: it flew in from 6.4 m and pulled back out to 4.8 m behind the loader, so the first and last 40
    # frames showed a small loader; now it swoops in from 5 m and ends high over the rear three-quarter, 3.3 m out
    r = inspect(M, [(5.0, 1.9, 1.1), (3.4, 1.2, 0.7), (2.15, 0.8, 0.45), (2.1, -0.1, 0.42), (1.95, -1.0, 0.5), (0.8, -1.1, 0.62),
                          (-0.4, -1.08, 0.8), (-1.7, -1.12, 1.0), (-2.35, -0.3, 1.35), (-2.0, 0.4, 2.05), (-0.8, 0.1, 2.25), (0.4, -0.1, 2.1),
                          (1.4, 0.75, 1.65), (0.6, 1.25, 1.05), (-0.7, 1.15, 0.8), (-2.0, 1.45, 0.9), (-2.8, 0.95, 1.35), (-3.0, -0.7, 2.0), (-2.0, -2.1, 2.6)],
                     [(0.0, (1.0, 0.3, 0.25)), (0.12, (1.25, 0.0, 0.22)), (0.2, (1.0, -0.4, 0.3)), (0.3, (-0.2, -0.45, 0.6)), (0.42, (-1.3, 0.0, 0.8)),
                      (0.49, (-0.6, 0.0, 1.2)), (0.63, (1.0, 0.0, 0.5)), (0.72, (-0.7, 0.42, 0.75)), (0.86, (-1.2, 0.0, 0.7)), (1.0, (0.0, 0.0, 0.6))], start=1.5)
    return dict(what='Your A45-6 slalom carried on into a full drone inspection: past the left bucket corner, across the teeth, past the right corner, down the right side half a metre off the track, round the rear door, up and over the roof looking down on it, down past the front of the arms, back along the left side past the decal and round the back, rising away over the rear three-quarter at the end. It swoops in, then keeps a steady drone pace, the view sliding from detail to detail.',
                recipe=[f'Smooth {r.path_length:.1f} m path, 0.5-0.75 m off the loader (0.7 m over the roof)', 'Aim: bucket corner -> teeth -> right side -> rear -> roof -> front -> decal -> rear -> whole loader, smoothed so it never snaps',
                        '14 mm, flown like a drone (level horizon, slight bank, no flips over the top); 270 frames, in at 1.5x the average speed, then steady'])


@shot('A45-8', 'Drone Inspection, Excavator', 'KX033', 'A45', '270 frames round the excavator up close: the bucket, up the arm and boom past the logo, over the top, down the cab, round the counterweight, along the tracks.', frames=270, batch='A45i')
def A45_8(M):
    # first render: in from 6 m and out to 6.8 m, so the excavator was small at both ends; now 4.9 m and 4.9 m
    r = inspect(M, [(4.5, -2.0, 0.6), (3.5, -1.4, 0.45), (2.8, -0.2, 0.45), (2.6, 0.75, 0.62), (1.5, 0.85, 1.0), (0.6, 0.85, 1.9),
                          (0.5, 0.8, 2.9), (0.4, -0.3, 3.7), (-0.2, -1.45, 3.3), (-1.2, -1.65, 2.4), (-2.1, -1.75, 1.5), (-3.15, -0.6, 1.0), (-3.1, 1.0, 0.9),
                          (-1.9, 1.65, 0.75), (-0.7, 1.6, 0.6), (0.9, 1.55, 0.55), (2.6, 1.6, 0.9), (4.0, 0.8, 1.5), (4.7, -0.9, 2.2)],
                     [(0.0, (1.8, -0.2, 0.3)), (0.12, (1.6, -0.2, 0.35)), (0.22, (1.3, -0.2, 0.9)), (0.3, (1.1, -0.13, 2.05)), (0.4, (0.4, -0.3, 2.2)),
                      (0.5, (-1.4, 0.0, 1.9)), (0.6, (-1.9, 0.0, 1.2)), (0.7, (-1.3, 0.64, 0.73)), (0.8, (-0.5, 0.7, 0.35)), (0.9, (0.4, 0.0, 0.6)), (1.0, (0.4, 0.0, 1.2))], start=1.4)
    return dict(what='A drone inspection of the excavator: in low past the bucket teeth, up the side of the arm and the boom past the Kubota logo, over the top of the boom, across and down the right side of the cab, round the counterweight, along the left side past the model decal and the tracks, out past the blade, then pulling away in front and turning to see the whole machine.',
                recipe=[f'Smooth {r.path_length:.1f} m path, 0.55-0.9 m off the excavator (0.8 m over the boom)', 'Aim: bucket -> arm -> logo -> boom -> cab -> counterweight -> decal -> tracks -> blade -> whole excavator',
                        '14 mm; 270 frames, steady pace'])


@shot('A45-9', 'Drone Inspection, Lift', 'JLG450AJ', 'A45', '270 frames round the lift up close: the platform, along the jib and boom, the hood, round the wheels and back over the platform.', frames=270, batch='A45i')
def A45_9(M):
    r = inspect(M, [(6.2, 2.6, 1.5), (4.3, 1.7, 1.3), (4.05, 0.0, 1.2), (3.85, -1.6, 1.4), (2.0, -1.5, 1.5), (0.4, -1.35, 2.0),
                          (-1.6, -1.65, 2.25), (-3.3, -1.9, 1.5), (-4.2, -0.3, 1.2), (-3.95, 1.75, 1.05), (-2.2, 1.95, 0.75), (-0.8, 1.85, 0.9),
                          (0.6, 1.3, 1.6), (1.6, 0.9, 2.6), (2.6, -0.3, 2.9), (4.4, -1.6, 2.6), (6.4, -2.6, 2.4)],
                     [(0.0, (2.8, 0.3, 1.0)), (0.12, (2.9, 0.0, 1.0)), (0.2, (2.6, -0.5, 1.2)), (0.3, (1.3, 0.0, 1.0)), (0.4, (-0.4, 0.0, 1.9)),
                      (0.5, (-1.7, 0.0, 1.5)), (0.6, (-2.4, 0.0, 1.0)), (0.7, (-1.7, 0.6, 0.45)), (0.8, (0.6, 0.0, 1.0)), (0.88, (2.7, 0.0, 1.2)), (1.0, (0.4, 0.0, 1.1))])
    return dict(what='A drone inspection of the lift: in to the platform, across its front and down the right side of the jib and boom at boom height, past the hood, round the rear wheels and counterweight, low along the left wheels, then rising up and over the jib and the platform rail and pulling out in front to see the whole lift.',
                recipe=[f'Smooth {r.path_length:.1f} m path, 0.6-0.9 m off the lift', 'Aim: platform -> jib -> boom -> hood -> rear -> wheels -> jib -> platform -> whole lift', '14 mm; 270 frames, steady pace'])


@shot('A45-10', 'Drone Inspection, Loader, Over and Under', 'SCL1000', 'A45', '270 frames: from high behind the loader down over the roof to the bucket, a slalom round the teeth, low down the left side, round the back and up and over again.', frames=270, batch='A45i')
def A45_10(M):
    # ends brought in from 5.4 / 6.3 m to about 3.5 m (the loader is small: at 14 mm it was a speck from 6 m)
    r = inspect(M, [(-3.3, -1.0, 2.9), (-2.3, -0.3, 2.5), (-1.0, 0.15, 2.2), (0.4, 0.8, 1.8), (1.6, 1.35, 1.1), (2.55, 1.1, 0.55),
                    (2.4, 0.0, 0.42), (2.15, -0.85, 0.5), (1.0, -1.1, 0.45), (-0.4, -1.05, 0.5), (-1.8, -1.1, 0.6), (-2.3, 0.0, 0.8),
                    (-1.8, 1.1, 1.1), (-0.3, 1.2, 1.4), (1.2, 1.1, 1.7), (2.0, 0.2, 2.2), (0.8, -0.6, 2.5), (-1.2, -1.0, 2.6),
                    (-2.6, -1.4, 2.7), (-3.4, -1.9, 2.9)],
                [(0.0, (0.0, 0.0, 0.8)), (0.12, (0.8, 0.0, 0.7)), (0.2, (1.2, 0.2, 0.3)), (0.3, (1.2, 0.0, 0.2)), (0.4, (0.2, -0.45, 0.4)),
                 (0.5, (-1.3, 0.0, 0.6)), (0.6, (-0.6, 0.4, 0.8)), (0.72, (0.9, 0.0, 0.9)), (0.84, (-1.6, -0.4, 0.9)), (1.0, (0.0, 0.0, 0.6))], start=1.4)
    return dict(what='Another long inspection of the loader that also works the height: it comes down from high behind the loader over the roof, curls down the left side round the bucket corner, slaloms across the teeth, runs low down the right side 45 cm off the floor, rounds the rear door, climbs along the left side and loops up over the front and back across the roof, leaving high behind it.',
                recipe=[f'Smooth {r.path_length:.1f} m path, 0.4-3.4 m up, 0.55-0.8 m off the loader', 'Aim: roof -> bucket -> teeth -> right track -> rear door -> left side -> front -> roof -> whole loader', '14 mm; 270 frames, steady pace'])


# =============================================================================== A51: torch flights in the dark, further out
def torch_aim(spans, ahead=6.0, drop=0.22, steady=(9.0, 48.0, 60.0)):
    """Aim for the torch flights: spans [(fraction, mode)], mode 'ahead' (along the path, a little down) or a point to
    look at; yaw and pitch blend smoothly between successive spans; steady view (no flips when passing over)."""
    def d_for(mode, pos, tan):
        if mode == 'ahead':
            v = Vector((tan.x, tan.y, tan.z - drop))
        else:
            v = Vector(mode) - pos
        return v.normalized()

    def yp(d):
        return math.atan2(d.y, d.x), math.atan2(d.z, math.hypot(d.x, d.y))

    def aim(fr, pos, tan):
        if fr <= spans[0][0]:
            d = d_for(spans[0][1], pos, tan)
        elif fr >= spans[-1][0]:
            d = d_for(spans[-1][1], pos, tan)
        else:
            for (f0, m0), (f1, m1) in zip(spans, spans[1:]):
                if fr <= f1:
                    w = sstep(f0, f1, fr)
                    (y0, p0), (y1, p1) = yp(d_for(m0, pos, tan)), yp(d_for(m1, pos, tan))
                    dy = (y1 - y0 + math.pi) % TWO_PI - math.pi
                    y, p = y0 + dy * w, p0 + (p1 - p0) * w
                    d = Vector((math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), math.sin(p)))
                    break
        return pos + d * 5.0
    aim.steady = steady
    return aim


def torch_rig(M, r, n, centre, energy=2400.0, k=1.2, high=60000.0):
    """R11's torch on the drone, plus a narrow high beam: the torch gets brighter with distance from the machine
    (x (d / 6 m) ^ k past 6 m) and the high beam fades in past 9 m, so the machine stays visible from far out."""
    main = R11.flashlight(r.cam, energy=energy)
    hb = R6.spot('L_TorchHigh', (0, 0, 0), 0.0, 11.0, blend=0.75, color=(1.0, 0.95, 0.88), soft=0.02)
    hb.parent = r.cam
    hb.location = (0.0, -0.06, 0.0)
    hb.rotation_euler = (0.0, 0.0, 0.0)
    C = Vector(centre)
    ke, kh, kd = [], [], []
    for f in sorted(r.pos_at):
        d = (r.pos_at[f] - C).length
        ke.append(K(f, energy * max(1.0, d / 6.0) ** k, interp='LINEAR'))
        kh.append(K(f, high * sstep(9.0, 24.0, d), interp='LINEAR'))
        kd.append(d)
    SL.anim(main.data, 'energy', 0, ke, deg=False)
    SL.anim(hb.data, 'energy', 0, kh, deg=False)
    sp = bpy.data.objects.get('L_TorchSpill')
    if sp is not None:
        SL.anim(sp.data, 'energy', 0, [K(kk.f, 0.12 * kk.v, interp='LINEAR') for kk in ke], deg=False)
    return max(kd)


def pillars(pts):
    return tuple(('pillar', p) for p in pts)


HALL10 = [(x, y) for x in (8.0, 13.0, 18.0, 23.0) for y in (3.4, -3.4)]
HALL11 = [(x, y) for x in (-7.0, -12.0, -17.0, -22.0) for y in (3.0, -3.0)] + [(x, y) for y in (-9.0, -14.0) for x in (2.6, -2.6)]
SWING12 = [(-1.4, -5.7), (1.4, -5.7), (-2.5, 6.0), (2.5, 6.0), (-6.5, -12.5), (6.5, -12.5)]     # the first two were at x +-2.2: the swing passed 0.8 m from them


@shot('A51-10', 'Torch Flight, Out and Back', 'KX033', 'A51', '270 frames, not a loop: the torch lap round the excavator turns and flies far out down a hall of pillars, turns round and rushes back over the excavator.', frames=270,
      props=pillars(HALL10) + (('block', (11.0, -1.9), 20.0), ('block', (20.0, 1.9), -15.0)), batch='A51b')
def A51_10(M):
    R6.dark_world()
    R6.stage_off()
    # first render: the way back cut across the pillar row and flew through the pillar at (13, 3.4) (f196-199, white
    # frames); now it turns tighter beyond the last pillars and comes back up the middle of the hall, higher
    pts = [(-3.4, -4.0, 1.3), (0.0, -4.4, 1.15), (3.4, -3.4, 1.05), (5.0, -0.8, 1.1), (7.4, 0.9, 1.3), (11.5, 0.5, 1.5), (16.0, 0.0, 1.6),
           (20.5, -0.6, 1.7), (25.0, -1.0, 1.9), (29.0, -0.2, 2.3), (30.9, 1.9, 2.8), (29.4, 3.4, 3.2), (25.6, 1.3, 3.4), (18.0, 0.6, 3.5),
           (11.5, 0.4, 3.6), (6.0, 0.0, 3.9), (2.2, -1.5, 4.3), (-1.2, -2.1, 4.4), (-4.4, -2.7, 3.9), (-7.2, -3.5, 3.0)]
    A = A_(270)
    aim = torch_aim([(0.0, (0.0, 0.0, 1.2)), (0.13, (0.3, 0.0, 1.0)), (0.21, 'ahead'), (0.5, 'ahead'), (0.58, (0.0, 0.0, 1.2)), (1.0, (0.0, 0.0, 1.0))])
    r = R11.fpv_open2(M, pts, [K(1, 0.0, vout=1.0 * A, out=0.3), K(130, 0.5, vel=0.75 * A, inn=0.3, out=0.3), K(270, 1.0, vin=1.15 * A, inn=0.3)],
                      aim, n=270, lens=20, bank_k=0.45, max_bank=26.0, dir_sigma=2.0)
    far = torch_rig(M, r, 270, (0.0, 0.0, 1.0))
    return dict(what='A51-1 that does not loop and goes out into the scene: in the dark, the torch rounds the front of the excavator, then the drone turns and flies away from it down a hall of concrete pillars the torch picks out one by one, swings round about 30 m out, looks back at the excavator small at the end of the hall, and rushes back up the middle past the pillars, over the excavator and away behind it.',
                recipe=[f'Open path {r.path_length:.0f} m; {r.min_speed:.0f}-{r.peak_speed:.0f} m/s; natural bank; out to {far:.0f} m', 'Torch (A51-1) brightening with distance, plus a narrow 11 deg high beam fading in past 9 m; eight 7 m pillars and two barriers',
                        '20 mm, 270 frames, still moving at the end'],
                _names=FPV_NAMES)


@shot('A51-11', 'Torch Flight, Pillar Hall', 'SCL1000', 'A51', '270 frames, not a loop: the torch searches a dark hall of pillars, finds the loader, sweeps round its front and backs away into the dark.', frames=270,
      props=pillars(HALL11), batch='A51b')
def A51_11(M):
    R6.dark_world()
    R6.stage_off()
    pts = [(-27.0, 0.8, 1.7), (-22.5, 0.3, 1.6), (-17.0, -0.2, 1.5), (-11.5, 0.2, 1.4), (-6.5, 0.6, 1.2), (-3.2, 1.6, 1.0), (-0.4, 2.2, 0.9),
           (2.6, 1.9, 0.8), (3.6, 0.0, 0.7), (2.8, -2.0, 0.9), (0.6, -3.6, 1.3), (-1.0, -7.5, 1.8), (-0.6, -12.5, 2.4), (0.8, -17.5, 3.0), (2.4, -22.0, 3.4)]
    A = A_(270)
    aim = torch_aim([(0.0, 'ahead'), (0.26, 'ahead'), (0.36, (0.1, 0.0, 0.6)), (1.0, (0.1, 0.0, 0.6))])
    r = R11.fpv_open2(M, pts, [K(1, 0.0, vout=1.1 * A, out=0.3), K(150, 0.56, vel=0.6 * A, inn=0.3, out=0.3), K(270, 1.0, vin=1.2 * A, inn=0.3)],
                      aim, n=270, lens=20, bank_k=0.45, max_bank=24.0, dir_sigma=2.0)
    far = torch_rig(M, r, 270, (0.1, 0.0, 0.6))
    return dict(what='The other way round: it starts far out in a dark hall of pillars, the torch picking them out as the drone flies down between them, until the loader appears at the end; it slows, sweeps round the loader\'s left side and front in the torchlight, then backs away from it down a second line of pillars into the dark, the high beam keeping the loader lit as it shrinks into the distance.',
                recipe=[f'Open path {r.path_length:.0f} m; {r.min_speed:.0f}-{r.peak_speed:.0f} m/s; out to {far:.0f} m at both ends', 'Torch brightening with distance plus the narrow high beam; twelve 7 m pillars',
                        '20 mm, 270 frames, still moving at the end'],
                _names=FPV_NAMES)


@shot('A51-12', 'Torch Lap, Wide Swing', 'SCL1000', 'A51', 'A torch lap round the loader that hugs it on one side and swings 12 m out on the other, past pillars; loops.', frames=180,
      props=pillars(SWING12), batch='A51b')
def A51_12(M):
    R6.dark_world()
    R6.stage_off()
    rs = [(0, 3.2), (30, 2.9), (60, 2.5), (90, 2.2), (120, 2.5), (150, 2.9), (180, 3.4), (210, 4.6), (240, 8.0), (270, 12.0), (300, 8.0), (330, 4.6)]
    pts = [(rr * math.cos(math.radians(a)), rr * math.sin(math.radians(a)), 1.0 + 0.7 * (1.0 - math.sin(math.radians(a)))) for a, rr in rs]
    r = R11.fpv_loop2(M, pts, 180, lambda fr, pos, tan: (0.1, 0.0, 0.6), lens=20, bank_k=0.45, max_bank=26.0, corner=0.45, laps=1)
    r.pos_at[0], r.pos_at[181] = r.pos_at[180], r.pos_at[1]
    far = torch_rig(M, r, 180, (0.1, 0.0, 0.6))
    return dict(what='A torch lap that goes out into the dark and back: it hugs the loader\'s left side two metres off, then swings out the other side in a long arc 12 m away and 2.4 m up, past pillars the torch picks out between it and the loader, always looking at the loader, and comes back in close. Loops.',
                recipe=[f'Closed path {r.path_length:.0f} m, 2.2 m from the loader on one side, {far:.0f} m on the other; {r.min_speed:.0f}-{r.peak_speed:.0f} m/s', 'Torch brightening with distance plus the high beam; six pillars', '20 mm, 180 frames, loops'],
                _names=FPV_NAMES)


@shot('A51-13', 'Torch Lap, Lift, Two Rings', 'JLG450AJ', 'A51', 'A51-1\'s two-lap torch flight round the lift: one lap close and low, one wide and high; loops.', frames=180, batch='A51b')
def A51_13(M):
    R6.dark_world()
    R6.stage_off()
    pts = []
    for k in range(10):
        a = TWO_PI * k / 10
        pts.append((5.4 * math.cos(a), 3.1 * math.sin(a), 1.0 + 0.25 * math.sin(2 * a)))
    for k in range(10):
        a = TWO_PI * k / 10
        pts.append((9.4 * math.cos(a), 6.8 * math.sin(a), 3.4 + 0.4 * math.sin(2 * a)))
    r = R11.fpv_loop2(M, pts, 180, lambda fr, pos, tan: (0.4, 0.0, 1.0), lens=20, bank_k=0.45, max_bank=26.0, corner=0.5)
    r.pos_at[0], r.pos_at[181] = r.pos_at[180], r.pos_at[1]
    far = torch_rig(M, r, 180, (0.4, 0.0, 1.0))
    return dict(what='The torch lap on the lift: one lap close and low, about two metres off at a metre up, sweeping the torch along the wheels, platform and boom, then a wider, higher lap 6-9 m out at 3.4 m up looking down on it, the torch brightening as it goes out, then back down into the close lap. Loops.',
                recipe=[f'Closed path {r.path_length:.0f} m (two rings joined), {r.min_speed:.0f}-{r.peak_speed:.0f} m/s, out to {far:.0f} m', 'Torch brightening with distance plus the high beam', '20 mm, 180 frames, loops'],
                _names=FPV_NAMES)


# =============================================================================== order
ORDER = (['A18b-13', 'A18b-14', 'A18b-15', 'A18b-16', 'A18b-17', 'A18b-18', 'A54-4', 'A54-5', 'A54-6',
          'A38-12', 'A38-13', 'A38-14', 'A38-15', 'A38-16', 'A39-13', 'A39-14', 'A48-5', 'A48-6', 'A48-7', 'A48-8', 'A48-9',
          'A50-5', 'A50-6', 'A50-7', 'A50-8']
         + [f'A53-{k}' for k in range(9, 33)]
         + [f'X{k}' for k in range(1, 13)]
         + ['A45-7', 'A45-8', 'A45-9', 'A45-10', 'A51-10', 'A51-11', 'A51-12', 'A51-13'])
assert sorted(ORDER) == sorted(SHOTS), set(ORDER) ^ set(SHOTS)
