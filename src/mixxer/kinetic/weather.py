"""
kinetic.weather - scene weather: a rain box (geometry nodes) that fills a volume with falling rain and splashes
rings on the ground, looping seamlessly, plus lightning flashes. Pairs with kinetic.fx 'wet_down' on the
objects and materials.mud_ground(rain=1) on the floor.
"""
import math

import bpy
from mathutils import Vector

from . import core
from . import materials as MT
from . import sanctus as S
from .nodes import NB, time_value


def _sock(node, name, kind=None, out=False):
    for s in (node.outputs if out else node.inputs):
        if s.name == name and (kind is None or s.type == kind) and getattr(s, 'enabled', True):
            return s
    raise KeyError(f'{node.bl_idname}: {name} {kind}')


def rain_tree(name='KIN_RainBox'):
    g = bpy.data.node_groups.get(name)
    if g is not None:
        return g
    g = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    I = g.interface
    I.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    I.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    for nm, st, dv in (('Count', 'NodeSocketInt', 3000), ('Box Size', 'NodeSocketVector', (6.0, 6.0, 4.0)),
                       ('Falls', 'NodeSocketFloat', 6.0), ('Loop', 'NodeSocketFloat', 3.75),
                       ('Drop Length', 'NodeSocketFloat', 0.22), ('Drop Radius', 'NodeSocketFloat', 0.0035),
                       ('Wind', 'NodeSocketVector', (0.0, 0.0, 0.0)), ('Splashes', 'NodeSocketInt', 500),
                       ('Splash Rate', 'NodeSocketFloat', 1.6), ('Splash Size', 'NodeSocketFloat', 0.12),
                       ('Seed', 'NodeSocketInt', 1), ('Drop Material', 'NodeSocketMaterial', None),
                       ('Splash Material', 'NodeSocketMaterial', None)):
        it = I.new_socket(nm, in_out='INPUT', socket_type=st)
        if dv is not None and hasattr(it, 'default_value'):
            it.default_value = dv
    N = g.nodes
    L = g.links.new
    gi = N.new('NodeGroupInput')
    go = N.new('NodeGroupOutput')
    o = gi.outputs

    def math_(op, a, b=None):
        n = N.new('ShaderNodeMath')
        n.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, bpy.types.NodeSocket):
                L(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n.outputs[0]

    def sep(v):
        n = N.new('ShaderNodeSeparateXYZ')
        L(v, n.inputs[0])
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def comb(x, y, z):
        n = N.new('ShaderNodeCombineXYZ')
        for i, v in enumerate((x, y, z)):
            if isinstance(v, bpy.types.NodeSocket):
                L(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n.outputs[0]

    def rand_vec(seed_off):
        r = N.new('FunctionNodeRandomValue')
        r.data_type = 'FLOAT_VECTOR'
        _sock(r, 'Min', 'VECTOR').default_value = (0.0, 0.0, 0.0)
        _sock(r, 'Max', 'VECTOR').default_value = (1.0, 1.0, 1.0)
        sd = math_('ADD', o['Seed'], float(seed_off))
        L(sd, _sock(r, 'Seed'))
        return _sock(r, 'Value', 'VECTOR', out=True)

    t = N.new('GeometryNodeInputSceneTime').outputs['Seconds']
    bx, by, bz = sep(o['Box Size'])
    wx, wy, _ = sep(o['Wind'])
    # ---- drops
    pts = N.new('GeometryNodePoints')
    L(o['Count'], pts.inputs['Count'])
    rx, ry, rz = sep(rand_vec(0))
    ph = math_('FRACT', math_('SUBTRACT', rz, math_('DIVIDE', math_('MULTIPLY', t, o['Falls']), o['Loop'])))
    z = math_('MULTIPLY', ph, bz)
    fallen = math_('SUBTRACT', 1.0, ph)
    x = math_('ADD', math_('MULTIPLY', math_('SUBTRACT', rx, 0.5), bx), math_('MULTIPLY', fallen, wx))
    y = math_('ADD', math_('MULTIPLY', math_('SUBTRACT', ry, 0.5), by), math_('MULTIPLY', fallen, wy))
    L(comb(x, y, z), pts.inputs['Position'])
    cyl = N.new('GeometryNodeMeshCylinder')
    cyl.inputs['Vertices'].default_value = 5
    L(o['Drop Radius'], cyl.inputs['Radius'])
    L(o['Drop Length'], cyl.inputs['Depth'])
    iop = N.new('GeometryNodeInstanceOnPoints')
    L(pts.outputs[0], iop.inputs['Points'])
    L(cyl.outputs['Mesh'], iop.inputs['Instance'])
    # lean the streaks with the wind (drops travel wind per fall height)
    lean_x = math_('ARCTAN2', wx, bz)
    lean_y = math_('ARCTAN2', wy, bz)
    L(comb(math_('MULTIPLY', lean_y, -1.0), lean_x, 0.0), iop.inputs['Rotation'])
    sm1 = N.new('GeometryNodeSetMaterial')
    L(iop.outputs[0], sm1.inputs['Geometry'])
    L(o['Drop Material'], sm1.inputs['Material'])
    # ---- splashes: rings that open and fade on the ground, each on its own phase
    sp = N.new('GeometryNodePoints')
    L(o['Splashes'], sp.inputs['Count'])
    sx, sy, sz = sep(rand_vec(101))
    L(comb(math_('MULTIPLY', math_('SUBTRACT', sx, 0.5), bx), math_('MULTIPLY', math_('SUBTRACT', sy, 0.5), by), 0.004), sp.inputs['Position'])
    age = math_('FRACT', math_('ADD', math_('MULTIPLY', t, o['Splash Rate']), sz))
    circ = N.new('GeometryNodeCurvePrimitiveCircle')
    circ.inputs['Resolution'].default_value = 14
    circ.inputs['Radius'].default_value = 0.5
    prof = N.new('GeometryNodeCurvePrimitiveCircle')
    prof.inputs['Resolution'].default_value = 4
    prof.inputs['Radius'].default_value = 0.012
    c2m = N.new('GeometryNodeCurveToMesh')
    L(circ.outputs['Curve'], c2m.inputs['Curve'])
    L(prof.outputs['Curve'], c2m.inputs['Profile Curve'])
    iop2 = N.new('GeometryNodeInstanceOnPoints')
    L(sp.outputs[0], iop2.inputs['Points'])
    L(c2m.outputs['Mesh'], iop2.inputs['Instance'])
    ssz = math_('MULTIPLY', o['Splash Size'], math_('ADD', 0.15, age))
    L(comb(ssz, ssz, math_('MULTIPLY', ssz, 0.25)), iop2.inputs['Scale'])
    st = N.new('GeometryNodeStoreNamedAttribute')
    st.data_type = 'FLOAT'
    st.domain = 'INSTANCE'
    L(iop2.outputs[0], st.inputs['Geometry'])
    st.inputs['Name'].default_value = 'kin_fade'
    L(age, _sock(st, 'Value'))
    sm2 = N.new('GeometryNodeSetMaterial')
    L(st.outputs[0], sm2.inputs['Geometry'])
    L(o['Splash Material'], sm2.inputs['Material'])
    j = N.new('GeometryNodeJoinGeometry')
    L(sm1.outputs[0], j.inputs[0])
    L(sm2.outputs[0], j.inputs[0])
    L(j.outputs[0], go.inputs['Geometry'])
    for i, n in enumerate(N):
        n.location = ((i % 10) * 220 - 1100, -(i // 10) * 260)
    return g


def rain_box(center, size, count=3000, speed=7.5, drop_length=0.22, drop_radius=0.0035, wind=(0.0, 0.0),
             splashes=500, splash_rate=1.6, splash_size=0.12, loop_frames=90, fps=24, seed=1, glow=0.35, opacity=0.35,
             color=(0.75, 0.85, 1.0), name='KIN_Rain'):
    """A box of rain: `count` drops fall through size = (x, y, z) metres above `center` (the floor point under the
    box), looping seamlessly every loop_frames; `splashes` rings open on the ground. Returns the rain object."""
    loop = loop_frames / float(fps)
    falls = max(1, round(speed * loop / size[2]))            # whole falls per loop -> seamless
    rate = max(1, round(splash_rate * loop)) / loop
    g = rain_tree()
    me = bpy.data.meshes.new(name)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.location = center
    mod = o.modifiers.new('Rain', 'NODES')
    mod.node_group = g
    ids = {it.name: it.identifier for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'}
    drop_m = MT.rain_streak(name + '_Drops', color=color, glow=glow, opacity=opacity)
    splash_m = MT.rain_streak(name + '_Splash', color=color, glow=glow * 0.8, opacity=min(1.0, opacity * 1.6))
    vals = {'Count': int(count), 'Box Size': tuple(size), 'Falls': float(falls), 'Loop': loop, 'Drop Length': drop_length,
            'Drop Radius': drop_radius, 'Wind': (wind[0], wind[1], 0.0), 'Splashes': int(splashes), 'Splash Rate': rate,
            'Splash Size': splash_size, 'Seed': int(seed), 'Drop Material': drop_m, 'Splash Material': splash_m}
    for k, v in vals.items():
        getattr(mod.properties.inputs, ids[k]).value = v
    o.visible_shadow = False
    o['kin_rain'] = dict(falls=falls, loop=loop)
    return o


def splash_tree(name='KIN_SurfaceSplash'):
    """GN: rain splashes on the up-facing faces of a surface (the machine). Each site bursts on its own phase: a crown
    of droplets thrown out and up that fall back while they shrink, and a short-lived ring. Output = splashes only."""
    g = bpy.data.node_groups.get(name)
    if g is not None:
        return g
    g = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    I = g.interface
    I.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    I.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    for nm, st, dv in (('Density', 'NodeSocketFloat', 40.0), ('Min Up', 'NodeSocketFloat', 0.6),
                       ('Rate', 'NodeSocketFloat', 1.4), ('Life', 'NodeSocketFloat', 0.3),
                       ('Size', 'NodeSocketFloat', 0.07), ('Droplets', 'NodeSocketInt', 10),
                       ('Drop Size', 'NodeSocketFloat', 0.012), ('Seed', 'NodeSocketInt', 4),
                       ('Material', 'NodeSocketMaterial', None), ('Ring Material', 'NodeSocketMaterial', None)):
        it = I.new_socket(nm, in_out='INPUT', socket_type=st)
        if dv is not None and hasattr(it, 'default_value'):
            it.default_value = dv
    N = g.nodes
    L = g.links.new
    gi = N.new('NodeGroupInput')
    go = N.new('NodeGroupOutput')
    o = gi.outputs

    def math_(op, a, b=None):
        n = N.new('ShaderNodeMath')
        n.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, bpy.types.NodeSocket):
                L(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n.outputs[0]

    def comb(x, y, z):
        n = N.new('ShaderNodeCombineXYZ')
        for i, v in enumerate((x, y, z)):
            if isinstance(v, bpy.types.NodeSocket):
                L(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n.outputs[0]

    def rand(seed_off, idx=None):
        r = N.new('FunctionNodeRandomValue')
        r.data_type = 'FLOAT'
        _sock(r, 'Min', 'VALUE').default_value = 0.0
        _sock(r, 'Max', 'VALUE').default_value = 1.0
        L(math_('ADD', o['Seed'], float(seed_off)), _sock(r, 'Seed'))
        if idx is not None:
            L(idx, _sock(r, 'ID'))
        return _sock(r, 'Value', 'VALUE', out=True)

    def named(nm):
        n = N.new('GeometryNodeInputNamedAttribute')
        n.data_type = 'FLOAT'
        n.inputs['Name'].default_value = nm
        return _sock(n, 'Attribute', 'VALUE', out=True)

    def store(geo, nm, val, domain='POINT'):
        n = N.new('GeometryNodeStoreNamedAttribute')
        n.data_type = 'FLOAT'
        n.domain = domain
        L(geo, n.inputs['Geometry'])
        n.inputs['Name'].default_value = nm
        L(val, _sock(n, 'Value'))
        return n.outputs[0]

    t = N.new('GeometryNodeInputSceneTime').outputs['Seconds']
    nrm = N.new('GeometryNodeInputNormal').outputs[0]
    sep = N.new('ShaderNodeSeparateXYZ')
    L(nrm, sep.inputs[0])
    dist = N.new('GeometryNodeDistributePointsOnFaces')
    dist.distribute_method = 'RANDOM'
    L(o['Geometry'], dist.inputs['Mesh'])
    L(math_('GREATER_THAN', sep.outputs['Z'], o['Min Up']), dist.inputs['Selection'])
    L(o['Density'], dist.inputs['Density'])
    L(o['Seed'], dist.inputs['Seed'])
    sites = store(store(dist.outputs['Points'], 'kin_ph', rand(1)), 'kin_sr', rand(2))
    # age of each site's current splash: a runs 0 -> 1 during the splash (Life of each cycle), > 1 at rest
    a = math_('DIVIDE', math_('FRACT', math_('ADD', math_('MULTIPLY', t, o['Rate']), named('kin_ph'))), o['Life'])
    alive = math_('LESS_THAN', a, 1.0)
    # ---- crown droplets
    dup = N.new('GeometryNodeDuplicateElements')
    dup.domain = 'POINT'
    L(sites, dup.inputs['Geometry'])
    L(o['Droplets'], dup.inputs['Amount'])
    k = dup.outputs['Duplicate Index']
    idx = N.new('GeometryNodeInputIndex').outputs[0]
    j1, j2, j3 = rand(11, idx), rand(12, idx), rand(13, idx)
    ang = math_('MULTIPLY', math_('ADD', math_('DIVIDE', k, o['Droplets']), math_('MULTIPLY', j1, 0.09)), 6.283185)
    rad = math_('MULTIPLY', math_('MULTIPLY', o['Size'], math_('ADD', 0.3, math_('MULTIPLY', a, 0.9))),
                math_('ADD', 0.75, math_('MULTIPLY', j2, 0.5)))
    up = math_('MULTIPLY', math_('MULTIPLY', o['Size'], 2.4),
               math_('MULTIPLY', math_('MULTIPLY', a, math_('SUBTRACT', 1.0, a)), math_('ADD', 0.5, j3)))
    off = comb(math_('MULTIPLY', math_('COSINE', ang), rad), math_('MULTIPLY', math_('SINE', ang), rad), up)
    setp = N.new('GeometryNodeSetPosition')
    L(dup.outputs['Geometry'], setp.inputs['Geometry'])
    L(off, setp.inputs['Offset'])
    ico = N.new('GeometryNodeMeshIcoSphere')
    ico.inputs['Radius'].default_value = 0.5
    ico.inputs['Subdivisions'].default_value = 1
    ds = math_('MULTIPLY', math_('MULTIPLY', o['Drop Size'], math_('SUBTRACT', 1.0, math_('MULTIPLY', a, a))),
               math_('MULTIPLY', alive, math_('ADD', 0.7, math_('MULTIPLY', j2, 0.6))))
    iop = N.new('GeometryNodeInstanceOnPoints')
    L(setp.outputs[0], iop.inputs['Points'])
    L(ico.outputs['Mesh'], iop.inputs['Instance'])
    L(comb(ds, ds, math_('MULTIPLY', ds, 1.4)), iop.inputs['Scale'])
    drops = store(iop.outputs[0], 'kin_fade', math_('MULTIPLY', a, 0.7), 'INSTANCE')
    sm1 = N.new('GeometryNodeSetMaterial')
    L(drops, sm1.inputs['Geometry'])
    L(o['Material'], sm1.inputs['Material'])
    # ---- ring opening round the impact
    circ = N.new('GeometryNodeCurvePrimitiveCircle')
    circ.inputs['Resolution'].default_value = 16
    circ.inputs['Radius'].default_value = 1.0
    prof = N.new('GeometryNodeCurvePrimitiveCircle')
    prof.inputs['Resolution'].default_value = 4
    prof.inputs['Radius'].default_value = 0.04
    c2m = N.new('GeometryNodeCurveToMesh')
    L(circ.outputs['Curve'], c2m.inputs['Curve'])
    L(prof.outputs['Curve'], c2m.inputs['Profile Curve'])
    rs = math_('MULTIPLY', math_('MULTIPLY', o['Size'], math_('ADD', 0.25, math_('MULTIPLY', a, 1.1))), alive)
    iop2 = N.new('GeometryNodeInstanceOnPoints')
    L(sites, iop2.inputs['Points'])
    L(c2m.outputs['Mesh'], iop2.inputs['Instance'])
    L(comb(rs, rs, math_('MULTIPLY', rs, 0.5)), iop2.inputs['Scale'])
    rings = store(iop2.outputs[0], 'kin_fade', a, 'INSTANCE')
    sm2 = N.new('GeometryNodeSetMaterial')
    L(rings, sm2.inputs['Geometry'])
    L(o['Ring Material'], sm2.inputs['Material'])
    j = N.new('GeometryNodeJoinGeometry')
    L(sm1.outputs[0], j.inputs[0])
    L(sm2.outputs[0], j.inputs[0])
    L(j.outputs[0], go.inputs['Geometry'])
    for i, n in enumerate(N):
        n.location = ((i % 10) * 220 - 1100, -(i // 10) * 260)
    return g


def splash_tree2(name='KIN_SurfaceSplash2', flat_filter=False):
    """GN, round 5: rain splashes lying ON the surface. Sites on every face that rain can reach (fewer the steeper
    it is), each splash turned to its face's normal: the ripple ring lies flat on that face whatever its tilt and
    height, the crown of droplets is thrown out along the face and up its normal, then falls under gravity.
    flat_filter (round 6, KIN_SurfaceSplash3): splashes only on flat or nearly flat surfaces that are big enough -
    the faces facing up more than Min Up, joined into connected flat regions, each region kept only if its area is at
    least Min Area (m2), so a piston rod's narrow top strip or a thin rail gets none.
    Output = splashes only."""
    g = bpy.data.node_groups.get(name)
    if g is not None:
        return g
    from .geofx import gn_tree
    ins = [
        ('Density', 'NodeSocketFloat', 40.0, 0.0, 100000.0), ('Min Up', 'NodeSocketFloat', 0.2, -1.0, 1.0),
        ('Rate', 'NodeSocketFloat', 1.4, 0.0, 100.0), ('Life', 'NodeSocketFloat', 0.3, 0.01, 1.0),
        ('Size', 'NodeSocketFloat', 0.07, 0.0, 10.0), ('Droplets', 'NodeSocketInt', 10, 0, 200),
        ('Drop Size', 'NodeSocketFloat', 0.012, 0.0, 1.0), ('Seed', 'NodeSocketInt', 4, 0, 100000),
        ('Gravity', 'NodeSocketFloat', 1.0, 0.0, 10.0), ('Ring Width', 'NodeSocketFloat', 0.025, 0.001, 1.0),
        ('Material', 'NodeSocketMaterial', None), ('Ring Material', 'NodeSocketMaterial', None)]
    if flat_filter:
        ins.append(('Min Area', 'NodeSocketFloat', 0.03, 0.0, 1000.0))
    g, gb, gi, go = gn_tree(name, ins)
    g['kin_v'] = 3 if flat_filter else 2
    I = lambda k: gb.o(gi, k)  # noqa: E731
    t = gb.o(gb.node('GeometryNodeInputSceneTime'), 'Seconds')
    nrm = gb.o(gb.node('GeometryNodeInputNormal'))
    _, _, nz = gb.sep(nrm)
    mesh = I('Geometry')
    sel = gb.math('GREATER_THAN', nz, I('Min Up'))
    if flat_filter:
        flat = gb.n('GeometryNodeSeparateGeometry', {'Geometry': mesh, 'Selection': sel}, domain='FACE')
        joined = gb.n('GeometryNodeMergeByDistance', {'Geometry': gb.o(flat, 'Selection'), 'Distance': 0.0006})
        isl = gb.o(gb.node('GeometryNodeInputMeshIsland'), 'Island Index')
        acc = gb.n('GeometryNodeAccumulateField', {'Value': gb.o(gb.node('GeometryNodeInputMeshFaceArea')), 'Group ID': isl},
                   data_type='FLOAT', domain='FACE')
        small = gb.math('LESS_THAN', gb.o(acc, 'Total'), I('Min Area'))
        mesh = gb.o(gb.n('GeometryNodeDeleteGeometry', {'Geometry': gb.o(joined), 'Selection': small}, domain='FACE'))
        sel = True
    dist = gb.n('GeometryNodeDistributePointsOnFaces', {'Mesh': mesh, 'Selection': sel,
                                                       'Density': I('Density'), 'Seed': I('Seed')}, distribute_method='RANDOM')
    pts = gb.o(dist, 'Points')
    # rain falls straight down: a face gets hits in proportion to how much it faces up, so thin out the steep ones
    dn = gb.o(dist, 'Normal')
    _, _, dnz = gb.sep(dn)
    idx = gb.o(gb.node('GeometryNodeInputIndex'))
    keep = gb.math('LESS_THAN', gb.rnd('FLOAT', 0.0, 1.0, gb.math('ADD', I('Seed'), 3), idx),
                   gb.mapr(dnz, I('Min Up'), 1.0, 0.15, 1.0))
    st_n = gb.node('GeometryNodeStoreNamedAttribute', data_type='FLOAT_VECTOR', domain='POINT')
    gb.set(gb.s(st_n, 'Geometry'), pts)
    gb.set(gb.s(st_n, 'Name'), 'kin_n')
    gb.set(gb.s(st_n, 'Value', typ='VECTOR'), dn)
    st_r = gb.node('GeometryNodeStoreNamedAttribute', data_type='QUATERNION', domain='POINT')
    gb.set(gb.s(st_r, 'Geometry'), gb.o(st_n))
    gb.set(gb.s(st_r, 'Name'), 'kin_rot')
    gb.set(gb.s(st_r, 'Value', typ='ROTATION'), gb.o(dist, 'Rotation'))
    sites = gb.o(gb.n('GeometryNodeDeleteGeometry', {'Geometry': gb.o(st_r), 'Selection': gb.math('SUBTRACT', 1.0, keep)},
                      domain='POINT'))
    ph = gb.rnd('FLOAT', 0.0, 1.0, gb.math('ADD', I('Seed'), 1), idx)
    sr = gb.rnd('FLOAT', 0.0, 1.0, gb.math('ADD', I('Seed'), 2), idx)
    for nm, val in (('kin_ph', ph), ('kin_sr', sr)):
        stv = gb.node('GeometryNodeStoreNamedAttribute', data_type='FLOAT', domain='POINT')
        gb.set(gb.s(stv, 'Geometry'), sites)
        gb.set(gb.s(stv, 'Name'), nm)
        gb.set(gb.s(stv, 'Value', typ='VALUE'), val)
        sites = gb.o(stv)

    def named(nm, typ='FLOAT'):
        na = gb.node('GeometryNodeInputNamedAttribute', data_type=typ)
        gb.set(gb.s(na, 'Name'), nm)
        return gb.o(na, 'Attribute', {'FLOAT': 'VALUE', 'FLOAT_VECTOR': 'VECTOR', 'QUATERNION': 'ROTATION'}[typ])
    # age of each site's splash: a runs 0 -> 1 during the splash, > 1 at rest
    a = gb.math('DIVIDE', gb.math('FRACT', gb.math('ADD', gb.math('MULTIPLY', t, I('Rate')), named('kin_ph'))), I('Life'))
    alive = gb.math('LESS_THAN', a, 1.0)
    # ---- crown droplets, thrown out along the face and up its normal, then falling under gravity (world down)
    dup = gb.n('GeometryNodeDuplicateElements', {'Geometry': sites, 'Amount': I('Droplets')}, domain='POINT')
    k = gb.o(dup, 'Duplicate Index')
    idx2 = gb.o(gb.node('GeometryNodeInputIndex'))
    j1 = gb.rnd('FLOAT', 0.0, 1.0, gb.math('ADD', I('Seed'), 11), idx2)
    j2 = gb.rnd('FLOAT', 0.0, 1.0, gb.math('ADD', I('Seed'), 12), idx2)
    j3 = gb.rnd('FLOAT', 0.0, 1.0, gb.math('ADD', I('Seed'), 13), idx2)
    ang = gb.math('MULTIPLY', gb.math('ADD', gb.math('DIVIDE', k, I('Droplets')), gb.math('MULTIPLY', j1, 0.09)), 6.283185)
    rad = gb.math('MULTIPLY', gb.math('MULTIPLY', I('Size'), gb.math('ADD', 0.3, gb.math('MULTIPLY', a, 0.9))),
                  gb.math('ADD', 0.75, gb.math('MULTIPLY', j2, 0.5)))
    up = gb.math('MULTIPLY', gb.math('MULTIPLY', I('Size'), 2.6), gb.math('MULTIPLY', a, gb.math('ADD', 0.5, j3)))
    loc = gb.comb(gb.math('MULTIPLY', gb.math('COSINE', ang), rad), gb.math('MULTIPLY', gb.math('SINE', ang), rad), up)
    rv = gb.n('FunctionNodeRotateVector', {'Vector': loc, 'Rotation': named('kin_rot', 'QUATERNION')})
    fall = gb.math('MULTIPLY', gb.math('MULTIPLY', gb.math('MULTIPLY', a, a), gb.math('MULTIPLY', I('Size'), 2.6)), I('Gravity'))
    off = gb.vm('SUBTRACT', gb.o(rv), gb.comb(0.0, 0.0, fall))
    setp = gb.n('GeometryNodeSetPosition', {'Geometry': gb.o(dup, 'Geometry'), 'Offset': off})
    ico = gb.n('GeometryNodeMeshIcoSphere', {'Radius': 0.5, 'Subdivisions': 1})
    ds = gb.math('MULTIPLY', gb.math('MULTIPLY', I('Drop Size'), gb.math('SUBTRACT', 1.0, gb.math('MULTIPLY', a, a))),
                 gb.math('MULTIPLY', alive, gb.math('ADD', 0.7, gb.math('MULTIPLY', j2, 0.6))))
    iop = gb.n('GeometryNodeInstanceOnPoints', {'Points': gb.o(setp), 'Instance': gb.o(ico, 'Mesh'),
                                                'Scale': gb.comb(ds, ds, gb.math('MULTIPLY', ds, 1.4))})
    st_f = gb.node('GeometryNodeStoreNamedAttribute', data_type='FLOAT', domain='INSTANCE')
    gb.set(gb.s(st_f, 'Geometry'), gb.o(iop))
    gb.set(gb.s(st_f, 'Name'), 'kin_fade')
    gb.set(gb.s(st_f, 'Value', typ='VALUE'), gb.math('MULTIPLY', a, 0.7))
    sm1 = gb.n('GeometryNodeSetMaterial', {'Geometry': gb.o(st_f), 'Material': I('Material')})
    # ---- a thin ripple ring lying flat on the face (turned to its normal), lifted 2 mm off it
    circ = gb.n('GeometryNodeCurvePrimitiveCircle', {'Resolution': 20, 'Radius': 1.0})
    prof = gb.n('GeometryNodeCurvePrimitiveCircle', {'Resolution': 4, 'Radius': I('Ring Width')})
    c2m = gb.n('GeometryNodeCurveToMesh', {'Curve': gb.o(circ, 'Curve'), 'Profile Curve': gb.o(prof, 'Curve')})
    lifted = gb.n('GeometryNodeSetPosition', {'Geometry': sites, 'Offset': gb.vm('SCALE', named('kin_n', 'FLOAT_VECTOR'), scale=0.002)})
    rs = gb.math('MULTIPLY', gb.math('MULTIPLY', I('Size'), gb.math('ADD', 0.25, gb.math('MULTIPLY', a, 1.1))), alive)
    # the ring tube stays Ring Width x the ring radius thin and flattened against the face
    iop2 = gb.n('GeometryNodeInstanceOnPoints', {'Points': gb.o(lifted), 'Instance': gb.o(c2m, 'Mesh'),
                                                 'Rotation': named('kin_rot', 'QUATERNION'),
                                                 'Scale': gb.comb(rs, rs, gb.math('MULTIPLY', rs, 0.35))})
    st_f2 = gb.node('GeometryNodeStoreNamedAttribute', data_type='FLOAT', domain='INSTANCE')
    gb.set(gb.s(st_f2, 'Geometry'), gb.o(iop2))
    gb.set(gb.s(st_f2, 'Name'), 'kin_fade')
    gb.set(gb.s(st_f2, 'Value', typ='VALUE'), a)
    sm2 = gb.n('GeometryNodeSetMaterial', {'Geometry': gb.o(st_f2), 'Material': I('Ring Material')})
    j = gb.n('GeometryNodeJoinGeometry', {})
    gb.L.new(gb.o(sm1), j.inputs[0])
    gb.L.new(gb.o(sm2), j.inputs[0])
    gb.set(gb.s(go, 'Geometry'), gb.o(j))
    return g


def surface_splashes(objs, density=40.0, rate=1.4, life=0.3, size=0.07, droplets=10, drop_size=0.012, min_up=0.2,
                     seed=4, color=(0.8, 0.88, 1.0), glow=0.28, opacity=0.7, name='KIN_SurfaceSplash',
                     loop_frames=90, fps=24, ring_glow=0.14, ring_opacity=0.6, gravity=1.0, ring_width=0.032,
                     min_area=None, max_faces=200000):
    """Rain splashes bursting on the surfaces of objs (a machine) that the rain reaches: on each face, turned to its
    normal (round 5 - the round-4 rings were all flat and stacked at the heights of the flat tops): a thin, clear ripple
    ring lying on the face and a crown of droplets thrown up its normal that fall back under gravity; each site on its
    own phase, fewer on steep faces. The rate is rounded so the splashes loop with the clip.
    Returns the splash object (a hidden-surface copy of objs that renders only the splashes)."""
    from . import scatter as SC
    loop = loop_frames / float(fps)
    rate = max(1, round(rate * loop)) / loop
    surf = SC.surface_proxy(objs, name, max_faces=max_faces)
    g = splash_tree2('KIN_SurfaceSplash3', flat_filter=True) if min_area is not None else splash_tree2()
    mod = surf.modifiers.new('Splashes', 'NODES')
    mod.node_group = g
    ids = {it.name: it.identifier for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'}
    drop_m = MT.rain_streak(name + '_Drops', color=color, glow=glow, opacity=opacity)
    ring_m = MT.rain_streak(name + '_Ring', color=color, glow=ring_glow, opacity=ring_opacity)
    vals = {'Density': density, 'Min Up': min_up, 'Rate': rate, 'Life': life, 'Size': size, 'Droplets': int(droplets),
            'Drop Size': drop_size, 'Seed': int(seed), 'Material': drop_m, 'Ring Material': ring_m, 'Gravity': gravity,
            'Ring Width': ring_width}
    if min_area is not None:
        vals['Min Area'] = min_area
    for k, v in vals.items():
        getattr(mod.properties.inputs, ids[k]).value = v
    surf.visible_shadow = False
    surf['kin_splash'] = dict(rate=rate, loop=loop)
    return surf


def lightning(frames, energy=60000.0, loc=(6.0, -8.0, 14.0), size=12.0, color=(0.75, 0.82, 1.0), world_boost=6.0,
              name='KIN_Lightning'):
    """Lightning: a big area light (and the world, briefly brighter) flashing at each frame in `frames`, with a
    flicker of 2-3 quick strikes. Constant keys, so the flashes are crisp."""
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = 0.0
    ld.size = size
    ld.color = color
    o = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    keys = [core.K(1, 0.0, interp='CONSTANT')]
    for i, f in enumerate(frames):
        pat = [(0, 1.0), (1, 0.15), (2, 0.8), (4, 0.0), (6, 0.45), (7, 0.0)] if i % 2 == 0 else [(0, 0.7), (2, 0.0), (3, 1.0), (5, 0.1), (6, 0.0)]
        for df, v in pat:
            keys.append(core.K(f + df, energy * v, interp='CONSTANT'))
    keys.sort(key=lambda k: k.f)
    core.anim(ld, 'energy', 0, keys, deg=False)
    w = bpy.context.scene.world
    bg = next((n for n in w.node_tree.nodes if n.bl_idname == 'ShaderNodeBackground'), None) if w else None
    if bg is not None and world_boost > 0 and not bg.inputs['Strength'].is_linked:
        s0 = bg.inputs['Strength'].default_value
        wk = [core.K(1, s0, interp='CONSTANT')]
        for k in keys[1:]:
            wk.append(core.K(k.f, s0 * (1.0 + world_boost * k.v / energy), interp='CONSTANT'))
        core.anim(w.node_tree, 'nodes["%s"].inputs[1].default_value' % bg.name, 0, wk, deg=False)
    return o


# ---------------------------------------------------------------------------- rain on surfaces
def soften_rain(rain_obj=None, near=(1.2, 4.5), gloss_rough=0.25, glow_scale=0.7):
    """Rain streaks without the harsh bits: drops closer to the camera than near[1] fade out (near[0] = gone),
    highlights spread (glossy roughness), glow lowered."""
    mats = [m for m in bpy.data.materials if m.get('kin_rain')]
    for m in mats:
        nt = m.node_tree
        out = S.output_node(nt)
        mix = out.inputs['Surface'].links[0].from_node if out.inputs['Surface'].is_linked else None
        if mix is None or mix.bl_idname != 'ShaderNodeMixShader':
            continue
        fac = mix.inputs[0]
        src = fac.links[0].from_socket if fac.is_linked else None
        cam = nt.nodes.new('ShaderNodeCameraData')
        mr = nt.nodes.new('ShaderNodeMapRange')
        mr.interpolation_type = 'SMOOTHSTEP'
        nt.links.new(cam.outputs['View Distance'], mr.inputs['Value'])
        mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = near
        mul = nt.nodes.new('ShaderNodeMath')
        mul.operation = 'MULTIPLY'
        if src is not None:
            nt.links.new(src, mul.inputs[0])
        else:
            mul.inputs[0].default_value = fac.default_value
        nt.links.new(mr.outputs['Result'], mul.inputs[1])
        nt.links.new(mul.outputs[0], fac)
        for n in nt.nodes:
            if n.bl_idname == 'ShaderNodeBsdfGlossy':
                n.inputs['Roughness'].default_value = gloss_rough
            if n.bl_idname == 'ShaderNodeEmission':
                s = n.inputs['Strength']
                if not s.is_linked:
                    s.default_value *= glow_scale
                else:
                    m2 = nt.nodes.new('ShaderNodeMath')
                    m2.operation = 'MULTIPLY'
                    nt.links.new(s.links[0].from_socket, m2.inputs[0])
                    m2.inputs[1].default_value = glow_scale
                    nt.links.new(m2.outputs[0], s)
    return len(mats)


def rain_objects():
    """The Kinetic rain in the file: rain boxes, surface splashes and their streak objects."""
    return [o for o in bpy.data.objects if o.get('kin_rain') is not None or o.get('kin_splash') is not None
            or o.name.startswith('KIN_Rain') or o.name.startswith('KIN_SurfaceSplash')]


def unlight(receivers, lights=None, name='KIN_NoLight'):
    """Light linking (round 6): `lights` (default: every light in the file) no longer light `receivers` - rain
    streaks, splashes - so a work light, beacon or lightning flash cannot turn the drops into harsh white streaks;
    they keep their own soft glow. Works in Cycles and EEVEE. A light that already has a receiver collection keeps
    it: the receivers are added to it as excluded. Returns the number of lights changed."""
    receivers = [o for o in receivers if o is not None]
    if lights is None:
        lights = [o for o in bpy.data.objects if o.type == 'LIGHT']
    lights = [L for L in lights if L is not None and L.type == 'LIGHT']
    if not receivers or not lights:
        return 0
    own = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    cols = set()
    for L in lights:
        col = L.light_linking.receiver_collection
        if col is None:
            col = own
            L.light_linking.receiver_collection = col
        cols.add(col)
    names = {o.name for o in receivers}
    for col in cols:
        for o in receivers:
            if o.name not in col.objects:
                col.objects.link(o)
        # collection_objects runs parallel to objects (no keys, no .object), so match by index
        for i, ob in enumerate(col.objects):
            if ob.name in names:
                col.collection_objects[i].light_linking.link_state = 'EXCLUDE'
    return len(lights)


def ground_mist(center, size=(30.0, 30.0, 4.0), density=0.12, height=2.4, scale=0.3, drift=(0.22, 0.06, 0.0),
                color=(0.86, 0.88, 0.92), anisotropy=0.35, ground=0.0, name='KIN_Mist'):
    """A low, patchy mist volume round the subject (round 6, the N10 / N18 note): densest at the ground, thinning out
    by `height` metres above `ground`, broken into slowly drifting banks (4D noise, drift in m/s) so it lies between
    the camera and the subject and round it, not only behind it. Cycles and EEVEE (volumetrics). Returns the box."""
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.location = (center[0], center[1], ground + size[2] / 2 - 0.05)
    o.scale = size
    m, nb, out = MT._fresh(name + '_Mat')
    P = nb.geometry().outputs['Position']
    t = time_value(nb)
    x, y, z = nb.sep(P)
    moved = nb.vmath('SUBTRACT', P, nb.vmath('SCALE', drift, scale=t))
    n1 = nb.node('ShaderNodeTexNoise', noise_dimensions='4D')
    nb.links.new(nb.vmath('SCALE', moved, scale=scale), n1.inputs['Vector'])
    nb.links.new(nb.mul(t, 0.05), n1.inputs['W'])
    n1.inputs['Detail'].default_value = 3.0
    n1.inputs['Roughness'].default_value = 0.55
    banks = nb.smooth(0.42, 0.68, n1.outputs[0])
    fall = nb.maprange(nb.sub(z, ground), 0.0, height, 1.0, 0.0, 'SMOOTHSTEP')
    dens = nb.mul(nb.mul(density, fall), nb.add(0.15, nb.mul(banks, 0.85)))
    vol = nb.node('ShaderNodeVolumePrincipled')
    nb.inp(vol, 'Color', color)
    nb.inp(vol, 'Density', dens)
    nb.inp(vol, 'Anisotropy', anisotropy)
    nb.links.new(vol.outputs[0], out.inputs['Volume'])
    me.materials.append(m)
    o.visible_shadow = False
    o.display_type = 'BOUNDS'
    o['kin_mist'] = dict(density=density, height=height)
    return o


RAIN_PRESETS = {
    'drizzle': {'Rain Density': 0.45, 'Speed': 0.35, 'Ripples Bump': 0.55, 'Water Bump': 0.35, 'Bump': 0.6,
                'Waves scale': 0.7, 'Water Movement': 0.6},
    'steady': {'Rain Density': 1.0, 'Speed': 0.55, 'Ripples Bump': 1.0, 'Water Bump': 0.8, 'Bump': 0.9,
               'Waves scale': 0.7, 'Water Movement': 1.0},
    'downpour': {'Rain Density': 2.2, 'Speed': 0.85, 'Ripples Bump': 1.5, 'Water Bump': 1.5, 'Bump': 1.25,
                 'Waves scale': 0.55, 'Water Movement': 1.6},
}


def _rain_node(nt, preset, scale, coords, loc):
    grp = S.main_node(S.load('rain_shader')).node_tree
    g = nt.nodes.new('ShaderNodeGroup')
    g.node_tree = grp
    g.location = loc
    vals = dict(RAIN_PRESETS[preset])
    vals['Scale'] = scale
    for k, v in vals.items():
        try:
            _, s = S.socket(g, k)
            s.default_value = v
        except KeyError:
            pass
    if coords == 'world':
        geo = nt.nodes.new('ShaderNodeNewGeometry')
        geo.location = loc + Vector((-220, 0))
        nt.links.new(geo.outputs['Position'], S.socket(g, 'Vector')[1])
    else:
        tc = nt.nodes.new('ShaderNodeTexCoord')
        tc.location = loc + Vector((-220, 0))
        nt.links.new(tc.outputs['UV'], S.socket(g, 'Vector')[1])
    return g


def rain_coat(mat, preset='steady', scale=4.0, coords='world', darken=0.72, puddles=0.0, puddle_scale=0.35,
              coat_rough=0.02):
    """The S07e method on any material: the Sanctus Rain Shader's drop / ripple normal drives a clear water coat
    (Coat Weight 1, IOR 1.33) over the surface, and the surface underneath darkens a little (wet).
    Principled materials get the coat directly; Sanctus materials (one group with Color / Roughness / Normal bake
    outputs) are rebuilt as a Principled fed by their bakes, so their own texture stays underneath.
    puddles > 0: patches (noise, puddle_scale per metre) turn into standing water (mirror + strong ripples)."""
    nt = mat.node_tree
    out = S.output_node(nt)
    ps = S.upstream_principled(nt)
    node = S.main_node(mat) if not ps else None
    if not ps and node is not None and 'Color Bake' in node.outputs:
        p = nt.nodes.new('ShaderNodeBsdfPrincipled')
        p.location = node.location + Vector((320, -260))
        nt.links.new(node.outputs['Color Bake'], p.inputs['Base Color'])
        for o_name, i_name in (('Roughness Bake', 'Roughness'), ('Metallic Bake', 'Metallic'), ('Normal Bake', 'Normal')):
            if o_name in node.outputs:
                nt.links.new(node.outputs[o_name], p.inputs[i_name])
        nt.links.new(p.outputs[0], out.inputs['Surface'])
        ps = [p]
    for i, p in enumerate(ps):
        g = _rain_node(nt, preset, scale, coords, p.location + Vector((-420, -520)))
        nb = NB(nt)
        pud = None
        if puddles > 0:
            geo = nb.geometry()
            n = nb.noise(geo.outputs['Position'], scale=puddle_scale, detail=4.0, rough=0.55).outputs[0]
            pud = nb.smooth(1.0 - 0.5 * puddles - 0.03, 1.0 - 0.5 * puddles + 0.03, nb.add(n, 0.25))
        nrm = g.outputs['Normal']
        nt.links.new(nrm, p.inputs['Coat Normal'])
        p.inputs['Coat Weight'].default_value = 1.0
        p.inputs['Coat Roughness'].default_value = coat_rough
        p.inputs['Coat IOR'].default_value = 1.33
        # wet base: darker, smoother
        bc = p.inputs['Base Color']
        k = darken if pud is None else nb.lerp(darken, darken * 0.55, pud)
        if bc.is_linked:
            src = bc.links[0].from_socket
            mul = nb.node('ShaderNodeMix', data_type='RGBA', blend_type='MULTIPLY')
            nb.inp(mul, 'Factor', 1.0)
            nb.link(src, nb.sock(mul, 'A', False, 'RGBA'))
            kk = nb.comb(k, k, k) if isinstance(k, bpy.types.NodeSocket) else (k, k, k)
            nb.link(kk, nb.sock(mul, 'B', False, 'RGBA'))
            nt.links.new(nb.sock(mul, 'Result', True, 'RGBA'), bc)
        else:
            col = bc.default_value
            if isinstance(k, bpy.types.NodeSocket):
                mul = nb.mixc(col, (0, 0, 0), nb.one_minus(k))
                nt.links.new(mul, bc)
            else:
                bc.default_value = (col[0] * k, col[1] * k, col[2] * k, 1.0)
        r = p.inputs['Roughness']
        rk = 0.75 if pud is None else nb.lerp(0.75, 0.05, pud)
        if r.is_linked:
            src = r.links[0].from_socket
            nt.links.new(nb.mul(src, rk), r)
        else:
            v = r.default_value
            nt.links.new(nb.mul(v, rk), r) if isinstance(rk, bpy.types.NodeSocket) else setattr(r, 'default_value', v * rk)
    mat['kin_rain_coat'] = preset
    return mat


def _vmix(nb, a, b, fac):
    n = nb.node('ShaderNodeMix', data_type='VECTOR')
    nb.link(fac, nb.sock(n, 'Factor', False, 'VALUE'))
    nb.link(a, nb.sock(n, 'A', False, 'VECTOR'))
    nb.link(b, nb.sock(n, 'B', False, 'VECTOR'))
    return nb.sock(n, 'Result', True, 'VECTOR')


def rainy_window_natural(name='KIN_RainyWindow', layers=None, warp=0.08, warp_scale=1.6, var_scale=2.2,
                         var_range=(0.25, 1.6), fog=0.35, fog_scale=1.3, tint=(0.97, 0.99, 1.0), speed=1.0):
    """Rainy glass with natural drops: several layers of the Sanctus Rainy Window 'Drops' group (different tiling,
    seed and size) on noise-warped coordinates, so the drop clumps are irregular. Each layer keeps the library's own
    drop normal, but its strength is scaled by a slow noise (var_range) and the layer depth - thin drops bend the
    light a little, thick ones a lot; where layers overlap, the taller drop wins. Light condensation fog fills
    patches between the drops."""
    drops = S.main_node(S.load('rainy_window')).node_tree
    layers = layers or [
        dict(scale=2.2, x=14.0, y=0.8, var=4.5, small=1.0, move=0.13, speed=2.0, seed=5.9, depth=1.0),
        dict(scale=3.6, x=22.0, y=0.55, var=3.0, small=0.6, move=0.1, speed=2.8, seed=13.1, depth=0.6),
        dict(scale=1.3, x=9.0, y=1.1, var=6.0, small=0.0, move=0.2, speed=1.4, seed=27.4, depth=1.4),
    ]
    m, nb, out = MT._fresh(name)
    tc = nb.node('ShaderNodeTexCoord')
    uv = tc.outputs['UV']
    geo = nb.geometry()
    nrm = geo.outputs['Normal']
    wn = nb.noise(uv, scale=warp_scale, detail=3.0, rough=0.55).outputs['Color']
    wv = nb.vmath('MULTIPLY_ADD', nb.vmath('SUBTRACT', wn, (0.5, 0.5, 0.5)), (warp, warp, 0.0), uv)
    hmax = None
    for i, L in enumerate(layers):
        g = nb.node('ShaderNodeGroup')
        g.node_tree = drops
        vals = {'X Tiling': L['x'], 'Y Tiling (drops lenght)': L['y'], 'Lenght variation': L['var'],
                'Small Drops amount': L['small'], 'Small Drops Move': L['move'], 'Speed': L['speed'] * speed,
                'Speed Variation': 0.25, 'Scale': L['scale'], 'Seed': L['seed'], 'Bump': 0.01}
        for k, v in vals.items():
            try:
                _, s_ = S.socket(g, k)
                s_.default_value = v
            except KeyError:
                pass
        try:
            _, rv = S.socket(g, 'Replace Vector')
            nb.links.new(wv, rv)
        except KeyError:
            pass
        _, an = S.socket(g, 'Animate')
        core.driver(nb.t, core.socket_path(g, an), -1, f'frame / 24 * {speed:.3f} + {i * 1.7:.2f}')
        thick = nb.maprange(nb.noise(nb.vmath('ADD', uv, (i * 3.1, i * 1.7, 0.0)), scale=var_scale, detail=2.0).outputs[0],
                            0.3, 0.7, var_range[0], var_range[1])
        k_i = nb.mul(thick, L['depth'])
        n_i = nb.vmath('NORMALIZE', _vmix(nb, geo.outputs['Normal'], g.outputs['Normal'], k_i))
        h = nb.mul(g.outputs['Height Map'], k_i)
        if hmax is None:
            nrm = _vmix(nb, nrm, n_i, nb.math('GREATER_THAN', h, 0.0001))
            hmax = h
        else:
            nrm = _vmix(nb, nrm, n_i, nb.math('GREATER_THAN', h, hmax))
            hmax = nb.mx(hmax, h)
    nrm = nb.vmath('NORMALIZE', nrm)
    clear = nb.node('ShaderNodeBsdfGlass')
    nb.inp(clear, 'Color', tint)
    nb.inp(clear, 'Roughness', 0.0)
    nb.inp(clear, 'IOR', 1.45)
    nb.inp(clear, 'Normal', nrm)
    frost = nb.node('ShaderNodeBsdfGlass')
    nb.inp(frost, 'Color', tint)
    nb.inp(frost, 'Roughness', 0.22)
    nb.inp(frost, 'IOR', 1.45)
    nb.inp(frost, 'Normal', nrm)
    fogm = nb.mul(nb.smooth(0.45, 0.7, nb.noise(uv, scale=fog_scale, detail=4.0, rough=0.6).outputs[0]),
                  nb.mul(fog, nb.one_minus(nb.clamp01(nb.mul(hmax, 6.0)))))
    nb.links.new(nb.mixs(clear.outputs[0], frost.outputs[0], fogm), out.inputs['Surface'])
    return m
