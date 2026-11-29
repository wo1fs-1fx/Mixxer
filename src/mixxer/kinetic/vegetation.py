"""
kinetic.vegetation - real plants from the Kinetic vegetation library (library/Kinetic_Vegetation.blend, built from
your vegetation folder): append them, scatter them over the ground round a machine (denser where it hugs the machine,
sparser under it, in natural patches, fading out at the edge), on the machine itself (with kinetic.scatter), and let
them sway in the wind.

  load(names)                 append library objects (reused when already in the file)
  collection(names, name)     a hidden collection of those objects, ready to scatter
  tinted(name, tint)          a re-coloured copy of the blade cards ('green' fresh grass, 'dry' straw)
  blade_collection(name, tint) a hidden collection of (re-coloured) blade cards
  ground(center, radius, ...) a ground disc with a vegetation scatter (instances, not real geometry: light)
  scatter(obj, ...)           the same scatter on any ground object you already have
  around(objs, ...)           grass round a subject in one call (hugging it, sparser under it, sway that loops)
  on(objs, ...)               tussocks and blade cards sprouting from a subject's tops with the Overgrowth progress
Library objects: VEG_Clump_01..08 (3D tussocks 0.2-0.95 m), VEG_Blades (blade cards), VEG_CardClump_Green / _Dry
(crossed cards, light), VEG_Tuft, VEG_LawnPatch (dense 3D lawn, 2.1 m tile); collection VEG_MudPatch; materials
VEG_Grass3D / _Dry / _Burnt, VEG_Ground_Grass004, VEG_Ground_Dirt038, VEG_Soil; world VEG_World_Mondello.
"""
import math
import os

import bpy
from mathutils import Vector

from .geofx import gn_tree, set_input

LIB = os.path.expanduser('~/Desktop/Sanctus Lab/library/Kinetic_Vegetation.blend')
GREEN = ('VEG_Clump_02', 'VEG_Clump_03', 'VEG_Clump_04', 'VEG_Clump_05', 'VEG_Clump_06')
WILD = ('VEG_Clump_01', 'VEG_Clump_02', 'VEG_Clump_03', 'VEG_Clump_04', 'VEG_Clump_05', 'VEG_Clump_06', 'VEG_Clump_08')
DRY = ('VEG_Clump_01', 'VEG_Clump_08', 'VEG_CardClump_Dry')


def load(names, lib=None):
    """Append objects from the vegetation library (or reuse them if already here). Returns them in order."""
    lib = lib or LIB
    need = [n for n in names if n not in bpy.data.objects]
    if need:
        with bpy.data.libraries.load(lib, link=False) as (src, dst):
            dst.objects = [n for n in need if n in src.objects]
    return [bpy.data.objects[n] for n in names if n in bpy.data.objects]


def load_data(materials=(), worlds=(), collections=(), lib=None):
    lib = lib or LIB
    with bpy.data.libraries.load(lib, link=False) as (src, dst):
        dst.materials = [n for n in materials if n in src.materials and n not in bpy.data.materials]
        dst.worlds = [n for n in worlds if n in src.worlds and n not in bpy.data.worlds]
        dst.collections = [n for n in collections if n in src.collections and n not in bpy.data.collections]
    return dst


def collection(names, name='KIN_Veg', material=None):
    """A hidden collection holding the named library objects (origins at their base), for scattering.
    material: put this material on all of them (e.g. VEG_Grass3D_Dry for a dry field) - on copies, the library
    objects keep theirs."""
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    c.hide_render = True
    c.hide_viewport = True
    for o in load(names):
        if material is not None:
            o = o.copy()
            o.data = o.data.copy()
            o.data.materials.clear()
            o.data.materials.append(material)
        if o.name not in c.objects:
            c.objects.link(o)
        o.location = (0.0, 0.0, 0.0)
    return c


# ---------------------------------------------------------------------------- recoloured blade cards
# the Grass.blend blade photos are golden: these ramps re-colour their light and shade
CARD_TINTS = {
    'green': [(0.0, (0.01, 0.03, 0.006)), (0.3, (0.035, 0.1, 0.016)), (0.6, (0.09, 0.21, 0.035)),
              (1.0, (0.22, 0.36, 0.08))],
    'dry': [(0.0, (0.03, 0.02, 0.008)), (0.4, (0.16, 0.11, 0.04)), (1.0, (0.55, 0.42, 0.2))],
}


def _tint_tree(nt, stops, keep):
    from .nodes import NB
    tex = next((n for n in nt.nodes if n.bl_idname == 'ShaderNodeTexImage'), None)
    if tex is None:
        return
    targets = [lk.to_socket for lk in nt.links if lk.from_socket == tex.outputs['Color']]
    nb = NB(nt)
    bw = nb.node('ShaderNodeRGBToBW')
    nt.links.new(tex.outputs['Color'], bw.inputs['Color'])
    col = nb.mixc(nb.ramp(bw.outputs['Val'], stops), tex.outputs['Color'], keep)
    for s in targets:
        nt.links.new(col, s)


def tinted(name='VEG_Blades', tint='green', keep=0.15):
    """A copy of a library card object (VEG_Blades: photo blade cards, golden in the photos) re-coloured: the
    photo's light and shade run through a colour ramp ('green' fresh grass, 'dry' straw), keeping `keep` of the
    photo's own colour. tint None / 'natural' returns the library object itself. Made once, then reused."""
    if tint in (None, '', 'natural'):
        return load([name])[0]
    key = f'{name}_{tint}'
    o = bpy.data.objects.get(key)
    if o is not None:
        return o
    src = load([name])[0]
    o = src.copy()
    o.data = src.data.copy()
    o.name = key
    for slot in o.material_slots:
        m0 = slot.material
        if m0 is None or m0.node_tree is None:
            continue
        m = bpy.data.materials.get(f'{m0.name}_{tint}')
        if m is None:
            m = m0.copy()
            m.name = f'{m0.name}_{tint}'
            _tint_tree(m.node_tree, CARD_TINTS[tint], keep)
        slot.material = m
    return o


def blade_collection(name, tint=None):
    """A hidden collection holding the blade cards, re-coloured with `tint` (see tinted)."""
    o = tinted('VEG_Blades', tint)
    return collection([o.name], name)


def material(name):
    """A library material (appended once)."""
    if name not in bpy.data.materials:
        load_data(materials=[name])
    return bpy.data.materials.get(name)


# ---------------------------------------------------------------------------- scatter group
def scatter_group(name='KIN_VegScatter'):
    """GN: vegetation instances over a ground mesh. Points at Max Density are thinned by a 0..1 field: natural
    patches, a denser band hugging the machine's footprint (an ellipse round Center along Axis), sparser under the
    machine, fading out towards Radius. Instances get random size, turn and lean, and sway in the wind (Wind = sway
    angle in radians, 0 for stills)."""
    g = bpy.data.node_groups.get(name)
    if g is not None and g.get('kin_v', 0) >= 1:
        _sway_pivot(g)
        return g
    g, gb, gi, go = gn_tree(name, [
        ('Instances', 'NodeSocketCollection', None), ('Max Density', 'NodeSocketFloat', 6.0, 0.0, 100000.0),
        ('Seed', 'NodeSocketInt', 1, 0, 100000), ('Scale Min', 'NodeSocketFloat', 0.6, 0.0, 100.0),
        ('Scale Max', 'NodeSocketFloat', 1.25, 0.0, 100.0), ('Lean', 'NodeSocketFloat', 0.12, 0.0, 1.5),
        ('Patch Scale', 'NodeSocketFloat', 0.35, 0.0, 100.0), ('Patchiness', 'NodeSocketFloat', 0.6, 0.0, 1.0),
        ('Base', 'NodeSocketFloat', 0.55, 0.0, 1.0),
        ('Center', 'NodeSocketVector', (0.0, 0.0, 0.0)), ('Axis', 'NodeSocketVector', (1.0, 0.0, 0.0)),
        ('Half Length', 'NodeSocketFloat', 2.0, 0.0, 1000.0), ('Half Width', 'NodeSocketFloat', 1.0, 0.0, 1000.0),
        ('Hug', 'NodeSocketFloat', 0.45, 0.0, 1.0), ('Hug Width', 'NodeSocketFloat', 0.5, 0.01, 10.0),
        ('Under', 'NodeSocketFloat', 0.3, 0.0, 1.0),
        ('Radius', 'NodeSocketFloat', 12.0, 0.01, 10000.0), ('Edge Fade', 'NodeSocketFloat', 0.3, 0.0, 1.0),
        ('Wind', 'NodeSocketFloat', 0.0, 0.0, 1.5), ('Wind Speed', 'NodeSocketFloat', 1.2, 0.0, 50.0),
        ('Gust Scale', 'NodeSocketFloat', 0.25, 0.0, 100.0), ('Wind Direction', 'NodeSocketVector', (1.0, 0.3, 0.0)),
    ])
    g['kin_v'] = 2
    I = lambda k: gb.o(gi, k)  # noqa: E731
    dist = gb.n('GeometryNodeDistributePointsOnFaces', {'Mesh': I('Geometry'), 'Density': I('Max Density'), 'Seed': I('Seed')},
                distribute_method='RANDOM')
    pos = gb.o(gb.node('GeometryNodeInputPosition'))
    idx = gb.o(gb.node('GeometryNodeInputIndex'))
    r1 = gb.rnd('FLOAT', 0.0, 1.0, I('Seed'), idx)
    r2 = gb.rnd('FLOAT', 0.0, 1.0, gb.math('ADD', I('Seed'), 7), idx)
    r3 = gb.rnd('FLOAT_VECTOR', (-1.0, -1.0, 0.0), (1.0, 1.0, 6.283185), gb.math('ADD', I('Seed'), 13), idx)
    # patches
    nz = gb.n('ShaderNodeTexNoise', {'Vector': pos, 'Scale': I('Patch Scale'), 'Detail': 3.0, 'Roughness': 0.55},
              noise_dimensions='3D')
    patch = gb.mapr(gb.o(nz, 'Fac'), 0.38, 0.62, 0.0, 1.0, 'SMOOTHSTEP')
    patch = gb.math('ADD', gb.math('MULTIPLY', patch, I('Patchiness')), gb.math('SUBTRACT', 1.0, I('Patchiness')))
    # machine footprint ellipse (local frame along Axis)
    d = gb.vm('SUBTRACT', pos, I('Center'))
    dx, dy, _ = gb.sep(d)
    ax = gb.vm('NORMALIZE', I('Axis'))
    axx, axy, _ = gb.sep(ax)
    lx = gb.math('ADD', gb.math('MULTIPLY', dx, axx), gb.math('MULTIPLY', dy, axy))
    ly = gb.math('SUBTRACT', gb.math('MULTIPLY', dy, axx), gb.math('MULTIPLY', dx, axy))
    ex = gb.math('DIVIDE', lx, gb.math('MAXIMUM', I('Half Length'), 0.01))
    ey = gb.math('DIVIDE', ly, gb.math('MAXIMUM', I('Half Width'), 0.01))
    e = gb.math('SQRT', gb.math('ADD', gb.math('MULTIPLY', ex, ex), gb.math('MULTIPLY', ey, ey)))
    # distance outside the footprint in metres (approx: elliptical excess times the mean half size)
    hsz = gb.math('MULTIPLY', gb.math('ADD', I('Half Length'), I('Half Width')), 0.5)
    out_m = gb.math('MULTIPLY', gb.math('SUBTRACT', e, 1.0), hsz)
    hug = gb.math('MULTIPLY', gb.mapr(out_m, 0.0, I('Hug Width'), 1.0, 0.0, 'SMOOTHSTEP'), gb.mapr(out_m, -0.25, 0.0, 0.0, 1.0))
    under = gb.mapr(out_m, -0.35, 0.0, I('Under'), 1.0)
    rr = gb.vm('LENGTH', gb.comb(dx, dy, 0.0))
    edge = gb.mapr(rr, gb.math('MULTIPLY', I('Radius'), gb.math('SUBTRACT', 1.0, I('Edge Fade'))), I('Radius'), 1.0, 0.0,
                   'SMOOTHSTEP')
    f = gb.math('MULTIPLY', gb.math('MULTIPLY', patch, gb.math('ADD', I('Base'), gb.math('MULTIPLY', hug, I('Hug')))),
                gb.math('MULTIPLY', under, edge))
    keep = gb.math('LESS_THAN', r1, f)
    ci = gb.n('GeometryNodeCollectionInfo', {'Collection': I('Instances'), 'Separate Children': True, 'Reset Children': True},
              transform_space='ORIGINAL')
    rint = gb.rnd('INT', 0, 997, gb.math('ADD', I('Seed'), 3), idx)
    sc = gb.math('ADD', I('Scale Min'), gb.math('MULTIPLY', r2, gb.math('SUBTRACT', I('Scale Max'), I('Scale Min'))))
    # taller plants where the hug band is (grass grows long against the machine)
    sc = gb.math('MULTIPLY', sc, gb.math('ADD', 1.0, gb.math('MULTIPLY', hug, 0.35)))
    rx, ry, rz = gb.sep(r3)
    rot = gb.comb(gb.math('MULTIPLY', rx, I('Lean')), gb.math('MULTIPLY', ry, I('Lean')), rz)
    iop = gb.n('GeometryNodeInstanceOnPoints', {'Points': gb.o(dist, 'Points'), 'Selection': keep,
                                                'Instance': gb.o(ci), 'Pick Instance': True, 'Instance Index': rint,
                                                'Rotation': rot, 'Scale': gb.comb(sc, sc, sc)})
    # wind: each plant leans away from the wind and back, in gusts that roll across the ground
    t = gb.o(gb.node('GeometryNodeInputSceneTime'), 'Seconds')
    wd = gb.vm('NORMALIZE', I('Wind Direction'))
    gust_p = gb.vm('SUBTRACT', gb.vm('SCALE', pos, scale=I('Gust Scale')), gb.vm('SCALE', wd, scale=gb.math('MULTIPLY', t, 0.6)))
    gust = gb.o(gb.n('ShaderNodeTexNoise', {'Vector': gust_p, 'Scale': 1.0, 'Detail': 1.0}, noise_dimensions='3D'), 'Fac')
    sway = gb.math('SINE', gb.math('ADD', gb.math('MULTIPLY', t, I('Wind Speed')), gb.math('MULTIPLY', r2, 6.283185)))
    amt = gb.math('MULTIPLY', I('Wind'), gb.math('ADD', gb.math('MULTIPLY', gust, 1.4), gb.math('MULTIPLY', sway, 0.35)))
    wx, wy, _ = gb.sep(wd)
    # lean axis = horizontal perpendicular to the wind: rotate about (-wy, wx) by amt (world space)
    wrot = gb.comb(gb.math('MULTIPLY', gb.math('MULTIPLY', wy, -1.0), amt), gb.math('MULTIPLY', wx, amt), 0.0)
    # pivot = each plant's own base. Unlinked, the pivot is the ground's origin: plants far from it swung up into the
    # air or down under the floor (the round-4 storm scene lost its near grass that way)
    rot_i = gb.n('GeometryNodeRotateInstances', {'Instances': gb.o(iop), 'Rotation': wrot,
                                                 'Pivot Point': gb.o(gb.node('GeometryNodeInputPosition')),
                                                 'Local Space': False})
    gb.set(gb.s(go, 'Geometry'), gb.o(rot_i))
    return g


def _sway_pivot(g):
    """Fix, in place, a scatter group made by Kinetic 1.4.0 (kin_v 1), where the wind sway turned every plant round
    the ground's origin instead of its own base. The modifiers using the group keep working."""
    if g.get('kin_v', 0) >= 2:
        return
    for n in g.nodes:
        if n.bl_idname == 'GeometryNodeRotateInstances' and not n.inputs['Pivot Point'].is_linked:
            p = g.nodes.new('GeometryNodeInputPosition')
            p.location = (n.location.x - 200, n.location.y - 200)
            g.links.new(p.outputs[0], n.inputs['Pivot Point'])
    g['kin_v'] = 2


def disc(center, radius, name='KIN_VegGround', segments=96, rings=24):
    """A flat ground disc (polar grid) at the floor, for scattering (not rendered unless you want it)."""
    import bmesh
    bm = bmesh.new()
    c0 = bm.verts.new((0.0, 0.0, 0.0))
    prev = None
    for k in range(1, rings + 1):
        rr = radius * k / rings
        ring = [bm.verts.new((math.cos(2 * math.pi * i / segments) * rr, math.sin(2 * math.pi * i / segments) * rr, 0.0))
                for i in range(segments)]
        if prev is None:
            for i in range(segments):
                bm.faces.new((c0, ring[i], ring[(i + 1) % segments]))
        else:
            for i in range(segments):
                bm.faces.new((prev[i], ring[i], ring[(i + 1) % segments], prev[(i + 1) % segments]))
        prev = ring
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.location = (center[0], center[1], center[2] if len(center) > 2 else 0.0)
    return o


def scatter(obj, instances, density=6.0, seed=1, scale=(0.6, 1.25), lean=0.12, patch_scale=0.35, patchiness=0.6,
            base=0.55, machine=None, hug=0.45, hug_width=0.5, under=0.3, radius=None, edge_fade=0.3, wind=0.0,
            wind_speed=1.2, gust_scale=0.25, wind_dir=(1.0, 0.3, 0.0), name=None):
    """Add a vegetation scatter modifier to a ground object. instances: a collection (see collection()). machine:
    (center, forward, half_length, half_width) of the machine the plants hug, or None. Returns the modifier."""
    g = scatter_group()
    mod = obj.modifiers.new(name or 'KIN_Veg', 'NODES')
    mod.node_group = g
    loc = obj.matrix_world.translation
    if machine is None:
        machine = ((loc.x, loc.y, 0.0), (1.0, 0.0, 0.0), 0.0, 0.0)
    ctr, fw, hl, hw = machine
    if radius is None:
        radius = max(obj.dimensions.x, obj.dimensions.y) / 2.0 or 10.0
    # the group works in the ground object's local space: give it the machine in that space
    inv = obj.matrix_world.inverted()
    c_loc = inv @ Vector(ctr)
    vals = {'Instances': instances, 'Max Density': density, 'Seed': seed, 'Scale Min': scale[0], 'Scale Max': scale[1],
            'Lean': lean, 'Patch Scale': patch_scale, 'Patchiness': patchiness, 'Base': base,
            'Center': (c_loc.x, c_loc.y, 0.0), 'Axis': tuple(fw), 'Half Length': hl, 'Half Width': hw, 'Hug': hug,
            'Hug Width': hug_width, 'Under': under, 'Radius': radius, 'Edge Fade': edge_fade, 'Wind': wind,
            'Wind Speed': wind_speed, 'Gust Scale': gust_scale, 'Wind Direction': tuple(wind_dir)}
    for k, v in vals.items():
        set_input(mod, k, v)
    return mod


def ground(center, radius, instances, ground_material=None, show_ground=False, name='KIN_VegGround', **kw):
    """A ground disc round center with a vegetation scatter. show_ground: render the disc itself with
    ground_material (otherwise only the plants render; your floor stays). Returns (object, modifier)."""
    o = disc(center, radius, name)
    if ground_material is not None:
        o.data.materials.append(ground_material)
    mod = scatter(o, instances, radius=radius, **kw)
    if not show_ground:
        # keep only the instances: the group outputs instances only, so the disc itself is already gone
        pass
    return o, mod


def machine_frame(M):
    """(center, forward, half_length, half_width) of a kinetic.preview Machine, for scatter(machine=...)."""
    return (tuple(M.C), tuple(M.F), M.length / 2.0, M.width / 2.0)


# ---------------------------------------------------------------------------- one call round / on any subject
def available():
    """True when the vegetation library file is there (Sanctus Lab/library/Kinetic_Vegetation.blend)."""
    return os.path.exists(LIB)


def frame_of(objs, forward=(1.0, 0.0, 0.0)):
    """(center, forward, half_length, half_width) from the objects' bounding box, front along `forward`."""
    from .preview import world_bbox
    bpy.context.view_layer.update()     # objects moved by a script a moment ago
    mn, mx = world_bbox(objs)
    c = (mn + mx) / 2
    f = Vector(forward).normalized()
    ext = mx - mn
    hl, hw = (ext.x / 2, ext.y / 2) if abs(f.x) >= abs(f.y) else (ext.y / 2, ext.x / 2)
    return ((c.x, c.y, mn.z), tuple(f), hl, hw)


def loop_speed(frames=90, fps=24, sways=3):
    """Wind Speed that sways `sways` times over `frames`, so the sway loops with the clip."""
    return 2.0 * math.pi * sways / max(frames / fps, 1e-3)


def around(objs, kinds=WILD, density=7.0, radius=None, scale=(0.5, 1.0), wind=0.06, blades=0.0,
           forward=(1.0, 0.0, 0.0), seed=1, material=None, hug=0.5, under=0.35, patchiness=0.5, base=0.6,
           frames=90, fps=24, name='KIN_VegAround', blade_tint='auto'):
    """Real grass from the library on the ground round objs (a machine): thick against it, thinner under it, in
    patches, fading out at `radius` (auto: about twice the machine's size). blades > 0 adds that many blade cards per
    m2 for a fuller carpet (blade_tint 'auto': green cards with the GREEN kinds, the photos' own gold otherwise; or
    'green' / 'dry' / 'natural'). The sway loops over `frames`. Returns the scatter objects."""
    if blade_tint == 'auto':
        blade_tint = 'green' if tuple(kinds) == GREEN else None
    fr = frame_of(objs, forward)
    ctr, fw, hl, hw = fr
    R = radius or (max(hl, hw) * 1.8 + 2.5)
    ws = loop_speed(frames, fps)
    inst = collection(list(kinds), name + '_Set', material=material)
    o, _ = ground(ctr, R, inst, name=name, density=density, seed=seed, scale=scale, hug=hug, under=under, machine=fr,
                  wind=wind, wind_speed=ws, patchiness=patchiness, base=base)
    out = [o]
    if blades > 0:
        bl = blade_collection(name + '_Blades', blade_tint)
        o2, _ = ground(ctr, R * 0.75, bl, name=name + 'Blades', density=blades, seed=seed + 5, scale=(0.22, 0.45),
                       hug=0.3, under=0.25, machine=fr, wind=wind * 1.4, wind_speed=ws, patchiness=0.35, base=0.65,
                       lean=0.25)
        out.append(o2)
    return out


def on(objs, density=40.0, size=0.3, blades=90.0, blade_size=0.18, space=None, control=None, seed=9,
       blade_tint='green'):
    """Real tussocks and blade cards sprouting from the up-facing surfaces of objs, growing with the Overgrowth
    progress (kinetic.scatter 'grass' mode with the library plants; pair it with the Overgrowth effect for the moss).
    Green tussocks (VEG_Clump_02-05) and blade cards re-coloured with blade_tint (see tinted). Returns the scatter
    objects."""
    from .scatter import scatter_grow
    tufts = collection(['VEG_Clump_02', 'VEG_Clump_03', 'VEG_Clump_04', 'VEG_Clump_05'], 'KIN_VegTufts')
    s1 = scatter_grow(objs, 'grass', space=space, control=control, density=density, size=size, instances=tufts,
                      params={'Seed': seed, 'Min Up': 0.55, 'Lag': 0.04})
    out = [s1]
    if blades > 0:
        bl = blade_collection('KIN_VegBladesM', blade_tint)
        out.append(scatter_grow(objs, 'grass', space=space, control=control, density=blades, size=blade_size,
                                instances=bl, params={'Seed': seed + 4, 'Min Up': 0.55, 'Lag': 0.02}, surface=s1))
    return out
