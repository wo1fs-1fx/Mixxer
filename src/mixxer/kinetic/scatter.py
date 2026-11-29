"""
kinetic.scatter - 3D detail that grows with an effect: moss cushions and grass tufts for Overgrowth, mud clumps and
flat mud splats for Mud Rise, clear water droplets for wet looks. A geometry-nodes scatter on an invisible copy of the
machine's surface (only the instances render), driven by the same KFX_Control["progress"] and the same machine-space
noise as the shader effect, so the tufts sprout where the moss is thickest and the clumps sit inside the mud.
Any collection can be scattered instead of the built-in shapes (instances=...), e.g. the vegetation library tufts.
"""
import math
import random

import bmesh
import bpy
from mathutils import Vector, noise

from . import core
from . import materials as MT


# ---------------------------------------------------------------------------- surface copy
def surface_proxy(objs, name='KIN_ScatterSurface', max_faces=150000):
    """One mesh of every visible part (world space, decimated to max_faces). Unlike a joined proxy for GN effects,
    the machine itself stays in the scene: this copy only carries the scatter."""
    dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    for o in objs:
        if o.type not in {'MESH', 'CURVE', 'FONT', 'SURFACE'} or o.hide_render:
            continue
        if any(c.hide_render for c in o.users_collection):
            continue
        ev = o.evaluated_get(dg)
        try:
            me = ev.to_mesh()
        except RuntimeError:
            continue
        if me is None or not len(me.polygons):
            ev.to_mesh_clear()
            continue
        me.transform(o.matrix_world)
        if o.matrix_world.determinant() < 0:
            # a mirrored part: the transform turned its faces inside out (round 6: icicles and splashes picked the
            # wrong side of mirrored panels)
            me.flip_normals()
        bm.from_mesh(me)
        ev.to_mesh_clear()
    me_out = bpy.data.meshes.new(name)
    bm.to_mesh(me_out)
    bm.free()
    o = bpy.data.objects.new(name, me_out)
    bpy.context.scene.collection.objects.link(o)
    n = len(me_out.polygons)
    if n > max_faces:
        dec = o.modifiers.new('KIN_Decimate', 'DECIMATE')
        dec.ratio = max(0.02, max_faces / n)
    o.visible_shadow = True
    return o


# ---------------------------------------------------------------------------- instance shapes
def _hidden_coll(name):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    c.hide_render = True
    c.hide_viewport = True
    return c


def _moss_material():
    """Moss cushion (round 6; round 5's were smooth, bright green domes that read as peas): dark green to olive, a few
    brown dead ones, a velvety surface of tiny leaf tips - fine cells lighter and yellower at the tips, dark in
    between - lumpy, sun-bleached on top, near-black at the base where it sits in the dirt. No sheen rim."""
    m, nb, out = MT._fresh('KIN_MossTuft2')
    attr = nb.node('ShaderNodeAttribute', attribute_type='INSTANCER', attribute_name='kin_rand')
    r = attr.outputs['Fac']
    tc = nb.node('ShaderNodeTexCoord')
    P = tc.outputs['Object']
    col = nb.mixc((0.022, 0.05, 0.008), (0.07, 0.1, 0.018), r)
    col = nb.mixc(col, (0.075, 0.058, 0.024), nb.math('GREATER_THAN', r, 0.86))      # dead, brown
    tips = nb.voronoi(P, scale=850.0, feature='F1')
    tip = nb.maprange(tips.outputs['Distance'], 0.0, 0.5, 1.0, 0.0, 'SMOOTHSTEP')
    tr, _, _ = nb.sep(tips.outputs['Color'])
    lump = nb.noise(P, scale=140.0, detail=3.0, rough=0.6).outputs['Fac']
    lit = nb.mixc(col, (0.15, 0.19, 0.045), nb.add(nb.mul(lump, 0.45), nb.mul(tr, 0.25)))     # yellow-green tips
    col = nb.mixc(nb.mixc(col, (0.0, 0.0, 0.0), 0.5), lit, tip)
    _, _, z = nb.sep(P)
    col = nb.mixc(nb.mixc(col, (0.012, 0.01, 0.006), 0.75), col, nb.smooth(-0.002, 0.007, z))
    height = nb.add(nb.mul(tip, 0.65), nb.mul(lump, 0.35))
    nb.links.new(nb.principled(base=col, rough=0.97, sheen=0.12, normal=nb.bump(height, strength=0.8, distance=0.0012),
                               spec=0.12), out.inputs['Surface'])
    return m


def _grass_material():
    m, nb, out = MT._fresh('KIN_GrassBlade')
    attr = nb.node('ShaderNodeAttribute', attribute_type='INSTANCER', attribute_name='kin_rand')
    r = attr.outputs['Fac']
    tc = nb.node('ShaderNodeTexCoord')
    _, _, z = nb.sep(tc.outputs['Object'])
    col = nb.mixc((0.03, 0.08, 0.01), nb.mixc((0.12, 0.26, 0.03), (0.32, 0.3, 0.08), r), nb.smooth(0.0, 0.07, z))
    nb.links.new(nb.principled(base=col, rough=0.6, sheen=0.4, spec=0.35), out.inputs['Surface'])
    return m


def _mud_material():
    m, nb, out = MT._fresh('KIN_MudClump')
    attr = nb.node('ShaderNodeAttribute', attribute_type='INSTANCER', attribute_name='kin_rand')
    r = attr.outputs['Fac']
    col = nb.mixc((0.025, 0.016, 0.009), (0.12, 0.085, 0.05), nb.mul(r, 0.7))
    tc = nb.node('ShaderNodeTexCoord')
    n = nb.noise(tc.outputs['Object'], scale=40.0, detail=6.0).outputs['Fac']
    nb.links.new(nb.principled(base=col, rough=nb.lerp(0.25, 0.85, r), coat=nb.mul(nb.one_minus(r), 0.5), coat_rough=0.1,
                               normal=nb.bump(n, strength=0.5, distance=0.004), spec=0.4), out.inputs['Surface'])
    return m


def _splat_material():
    m, nb, out = MT._fresh('KIN_MudSplat')
    attr = nb.node('ShaderNodeAttribute', attribute_type='INSTANCER', attribute_name='kin_rand')
    r = attr.outputs['Fac']
    tc = nb.node('ShaderNodeTexCoord')
    n = nb.noise(tc.outputs['Object'], scale=90.0, detail=6.0).outputs['Fac']
    # fresh splats dark and wet, older ones drier and paler; grit speckles
    col = nb.mixc((0.03, 0.02, 0.011), (0.13, 0.095, 0.06), nb.smooth(0.35, 0.95, r))
    col = nb.mixc(col, (0.2, 0.17, 0.13), nb.mul(nb.smooth(0.62, 0.7, n), 0.5))
    wet = nb.one_minus(nb.smooth(0.3, 0.8, r))
    nb.links.new(nb.principled(base=col, rough=nb.lerp(0.9, 0.3, wet), coat=nb.mul(wet, 0.45), coat_rough=0.12,
                               normal=nb.bump(n, strength=0.35, distance=0.002), spec=0.4), out.inputs['Surface'])
    return m


def _water_material():
    m, nb, out = MT._fresh('KIN_WaterDrop')
    p = nb.principled(base=(1.0, 1.0, 1.0), rough=0.0, transmission=1.0, ior=1.33, spec=0.5)
    nb.links.new(p, out.inputs['Surface'])
    try:
        m.surface_render_method = 'BLENDED'
    except Exception:
        pass
    return m


def _splat(bm, radius, seed, spikes=8, sats=2, height=0.3):
    """A lump of thrown mud: a rounded, slightly lobed outline (short, broad lobes - no spikes) and a soft dome,
    plus a droplet or two just off its edge. Bottom slightly below z=0 so it sits into the surface."""
    rnd = random.Random(seed)
    seg, rings = 32, 5
    sp = [(rnd.uniform(0, 2 * math.pi), rnd.uniform(0.08, 0.3), rnd.uniform(0.3, 0.6)) for _ in range(spikes)]
    off = Vector((seed * 1.7, seed * 0.9, 0.0))

    def edge(a):
        r = 1.0 + 0.22 * noise.noise(Vector((math.cos(a) * 1.6, math.sin(a) * 1.6, 0.0)) + off)
        for sa, sl, sw in sp:
            d = (a - sa + math.pi) % (2 * math.pi) - math.pi
            r += sl * math.exp(-(d / sw) ** 2)
        return r * radius
    centre = bm.verts.new((0.0, 0.0, height * radius))
    prev = None
    first_ring = None
    for k in range(1, rings + 1):
        t = k / rings
        ring = []
        for i in range(seg):
            a = 2 * math.pi * i / seg
            rr = edge(a) * t
            z = height * radius * max(0.0, 1.0 - t ** 2) ** 0.6 - 0.0004
            ring.append(bm.verts.new((math.cos(a) * rr, math.sin(a) * rr, z)))
        if prev is None:
            for i in range(seg):
                bm.faces.new((centre, ring[i], ring[(i + 1) % seg]))
            first_ring = ring
        else:
            for i in range(seg):
                bm.faces.new((prev[i], ring[i], ring[(i + 1) % seg], prev[(i + 1) % seg]))
        prev = ring
    for j in range(sats):
        sa, sl, sw = sp[j % len(sp)]
        dist = (1.0 + sl) * radius * rnd.uniform(1.1, 1.35)
        rr = radius * rnd.uniform(0.1, 0.2)
        res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rr)
        for v in res['verts']:
            v.co.z = max(v.co.z * 0.45, -rr * 0.1)
        bmesh.ops.translate(bm, vec=(math.cos(sa) * dist, math.sin(sa) * dist, 0.0), verts=res['verts'])


def _drop(bm, radius, seed):
    """A water droplet: a flattened dome (contact angle ~70 deg), base a hair below the surface."""
    res = bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=8, radius=radius)
    rnd = random.Random(seed)
    sq = rnd.uniform(0.55, 0.75)
    for v in res['verts']:
        v.co.z = max(v.co.z * sq, 0.0) - radius * 0.06
        v.co.x *= 1.0 + 0.08 * rnd.random()
    return res


def _blob(bm, radius, squash, seed, rough=0.35):
    res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=radius)
    off = Vector((seed * 3.1, seed * 1.7, seed * 2.3))
    for v in res['verts']:
        d = v.co.normalized()
        v.co = d * radius * (1.0 + rough * noise.noise(d * 2.2 + off))
        v.co.z = max(v.co.z * squash, -radius * 0.15)
    return res


def shapes(kind):
    """A hidden collection of 3 instance variants for `kind`: 'moss', 'grass', 'mud' (round clumps), 'splash' (flat
    mud splats with satellite droplets) or 'drops' (clear water droplets)."""
    cname = f'KIN_Scatter_{kind}'
    c = bpy.data.collections.get(cname)
    if c is not None and len(c.objects) >= 3:
        return c
    c = _hidden_coll(cname)
    mat = {'moss': _moss_material, 'grass': _grass_material, 'mud': _mud_material, 'splash': _splat_material,
           'drops': _water_material}[kind]()
    random.seed(7)
    for i in range(3):
        bm = bmesh.new()
        if kind == 'splash':
            _splat(bm, (0.008, 0.012, 0.017)[i], seed=31 + i * 7, spikes=7 + i, sats=1 + i % 2)
        elif kind == 'drops':
            _drop(bm, (0.0018, 0.0028, 0.0042)[i], seed=5 + i)
        elif kind == 'moss':
            # round 6: a low, lumpy cushion - a flat mound with small domes crowded over it (round 5's three round
            # domes read as peas)
            rb = 0.019 + 0.006 * random.random()
            _blob(bm, rb, 0.3, i * 7 + 1, 0.4)
            for k in range(7 + i * 2):
                a = random.random() * 2 * math.pi
                d = (random.random() ** 0.7) * rb * 0.8
                rr = 0.0045 + random.random() * 0.0055
                res = _blob(bm, rr, 0.75, i * 13 + k + 3, 0.25)
                zt = 0.3 * rb * max(0.0, 1.0 - (d / rb) ** 2) - rr * 0.35
                bmesh.ops.translate(bm, vec=(math.cos(a) * d, math.sin(a) * d, zt), verts=res['verts'])
        elif kind == 'grass':
            for k in range(7 + i * 2):
                a = random.random() * 2 * math.pi
                h = 0.045 + random.random() * 0.06
                lean = 0.25 + random.random() * 0.35
                base = Vector(((random.random() - 0.5) * 0.025, (random.random() - 0.5) * 0.025, 0.0))
                w = 0.004
                side = Vector((math.cos(a + math.pi / 2), math.sin(a + math.pi / 2), 0.0)) * w
                tip = base + Vector((math.cos(a) * h * lean, math.sin(a) * h * lean, h))
                mid = base + (tip - base) * 0.55 + Vector((0, 0, h * 0.05))
                v1 = bm.verts.new(base - side)
                v2 = bm.verts.new(base + side)
                v3 = bm.verts.new(mid + side * 0.6)
                v4 = bm.verts.new(mid - side * 0.6)
                v5 = bm.verts.new(tip)
                bm.faces.new((v1, v2, v3, v4))
                bm.faces.new((v4, v3, v5))
        else:
            res = _blob(bm, 0.022 + 0.01 * i, 0.5, i + 11, 0.45)
            for k in range(2):
                r2 = _blob(bm, 0.01, 0.6, i * 5 + k + 20, 0.3)
                bmesh.ops.translate(bm, vec=((random.random() - 0.5) * 0.04, (random.random() - 0.5) * 0.04, 0.0), verts=r2['verts'])
        me = bpy.data.meshes.new(f'{cname}_{i}')
        bm.to_mesh(me)
        bm.free()
        for p in me.polygons:
            p.use_smooth = kind != 'grass'
        me.materials.append(mat)
        o = bpy.data.objects.new(f'{cname}_{i}', me)
        c.objects.link(o)
    return c


# ---------------------------------------------------------------------------- GN scatter
def _sock(node, name, kind=None, out=False):
    coll = node.outputs if out else node.inputs
    for s in coll:
        if s.name == name and (kind is None or s.type == kind) and getattr(s, 'enabled', True):
            return s
    raise KeyError(f'{node.bl_idname}: {name} {kind}')


def scatter_tree(name='KIN_ScatterGrow'):
    """GN group: points on the surface, a growth field (overgrowth or mud level), instances scaled by it."""
    g = bpy.data.node_groups.get(name)
    if g is not None:
        bpy.data.node_groups.remove(g)
    g = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    I = g.interface
    I.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    I.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    specs = [('Instances', 'NodeSocketCollection', None), ('Progress', 'NodeSocketFloat', 0.0),
             ('Mode', 'NodeSocketInt', 0), ('Density', 'NodeSocketFloat', 300.0), ('Size', 'NodeSocketFloat', 1.0),
             ('Origin', 'NodeSocketVector', (0.0, 0.0, 0.0)), ('Box Size', 'NodeSocketVector', (4.0, 2.0, 2.0)),
             ('Scale', 'NodeSocketFloat', 4.0), ('Up Bias', 'NodeSocketFloat', 0.6), ('Ground Bias', 'NodeSocketFloat', 0.45),
             ('Lag', 'NodeSocketFloat', 0.12), ('Min Up', 'NodeSocketFloat', -0.2), ('Height', 'NodeSocketFloat', 0.55),
             ('Seed', 'NodeSocketInt', 3), ('Crevice', 'NodeSocketFloat', 0.0), ('Crevice Depth', 'NodeSocketFloat', 0.012)]
    for nm, st, dv in specs:
        it = I.new_socket(nm, in_out='INPUT', socket_type=st)
        if dv is not None and hasattr(it, 'default_value'):
            it.default_value = dv
    N = g.nodes
    L = g.links.new
    gi = N.new('NodeGroupInput')
    go = N.new('NodeGroupOutput')

    def math(op, a, b=None):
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

    def vmath(op, a, b=None):
        n = N.new('ShaderNodeVectorMath')
        n.operation = op
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, bpy.types.NodeSocket):
                L(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n.outputs['Value'] if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE') else n.outputs['Vector']

    def sep(v):
        n = N.new('ShaderNodeSeparateXYZ')
        L(v, n.inputs[0])
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def smooth(e0, e1, v):
        n = N.new('ShaderNodeMapRange')
        n.interpolation_type = 'SMOOTHSTEP'
        L(v, n.inputs['Value'])
        for key, val in (('From Min', e0), ('From Max', e1)):
            if isinstance(val, bpy.types.NodeSocket):
                L(val, n.inputs[key])
            else:
                n.inputs[key].default_value = val
        return n.outputs['Result']

    o = gi.outputs
    # round 5, Crevice: how much the surface folds in round each point (corners, gaps, pockets where dirt collects):
    # the position blurred over the mesh, measured along the normal (concave > 0, convex edges < 0)
    blur = N.new('GeometryNodeBlurAttribute')
    blur.data_type = 'FLOAT_VECTOR'
    L(N.new('GeometryNodeInputPosition').outputs[0], _sock(blur, 'Value', 'VECTOR'))
    blur.inputs['Iterations'].default_value = 8
    p0 = N.new('GeometryNodeInputPosition').outputs[0]
    conc = vmath('DOT_PRODUCT', N.new('GeometryNodeInputNormal').outputs[0],
                 vmath('SUBTRACT', _sock(blur, 'Value', 'VECTOR', out=True), p0))
    stc = N.new('GeometryNodeStoreNamedAttribute')
    stc.data_type = 'FLOAT'
    stc.domain = 'POINT'
    L(o['Geometry'], stc.inputs['Geometry'])
    stc.inputs['Name'].default_value = 'kin_conc'
    L(conc, _sock(stc, 'Value', 'VALUE'))
    dist = N.new('GeometryNodeDistributePointsOnFaces')
    dist.distribute_method = 'RANDOM'
    L(stc.outputs[0], dist.inputs['Mesh'])
    L(o['Density'], dist.inputs['Density'])
    L(o['Seed'], dist.inputs['Seed'])
    pos = N.new('GeometryNodeInputPosition').outputs[0]
    wv = vmath('SUBTRACT', pos, o['Origin'])
    _, _, wz = sep(wv)
    _, _, hz = sep(o['Box Size'])
    zn = math('DIVIDE', wz, math('MAXIMUM', hz, 0.01))
    nz_ = sep(dist.outputs['Normal'])[2]
    tex = N.new('ShaderNodeTexNoise')
    tex.noise_dimensions = '3D'
    L(wv, tex.inputs['Vector'])
    L(o['Scale'], tex.inputs['Scale'])
    tex.inputs['Detail'].default_value = 6.0
    tex.inputs['Roughness'].default_value = 0.62
    n1 = tex.outputs['Fac']
    # mode 0: overgrowth field (same as kinetic.fx overgrowth, without the AO crevice term)
    field = math('ADD', math('ADD', math('MULTIPLY', n1, 0.6), math('MULTIPLY', math('MAXIMUM', nz_, 0.0), o['Up Bias'])),
                 math('MULTIPLY', math('SUBTRACT', 1.0, zn), o['Ground Bias']))
    t = math('ADD', 1.55, math('MULTIPLY', o['Progress'], -1.1))
    grow0 = smooth(math('ADD', t, o['Lag']), math('ADD', math('ADD', t, o['Lag']), 0.18), field)
    # mode 1: mud level (same line as kinetic.fx mud_rise)
    level = math('MULTIPLY', math('MULTIPLY', hz, o['Height']), o['Progress'])
    line = math('ADD', level, math('MULTIPLY', math('SUBTRACT', n1, 0.5), math('MULTIPLY', o['Progress'], 0.4)))
    grow1 = smooth(0.0, 0.08, math('SUBTRACT', math('SUBTRACT', line, wz), o['Lag']))
    is1 = math('COMPARE', o['Mode'], 1.0)
    is2 = math('COMPARE', o['Mode'], 2.0)
    is3 = math('COMPARE', o['Mode'], 3.0)
    grow = math('ADD', math('MULTIPLY', grow0, math('SUBTRACT', 1.0, math('ADD', math('ADD', is1, is2), is3))),
                math('MULTIPLY', grow1, is1))
    # mode 2: everywhere at once (water droplets): just Progress
    grow = math('ADD', grow, math('MULTIPLY', o['Progress'], is2))
    # mode 3: a band from just under the mud line up to a quarter of the box height above it (thrown mud),
    # thinning out toward the top of the band
    above = math('SUBTRACT', wz, math('ADD', line, o['Lag']))
    band = math('MULTIPLY', math('MULTIPLY', hz, 0.25), o['Progress'])
    g3 = math('MULTIPLY', smooth(-0.03, 0.02, above), smooth(band, math('MULTIPLY', band, 0.2), above))
    grow = math('ADD', grow, math('MULTIPLY', g3, is3))
    upok = math('GREATER_THAN', nz_, o['Min Up'])
    sel = math('MULTIPLY', math('GREATER_THAN', grow, 0.02), upok)
    rnd = N.new('FunctionNodeRandomValue')
    rnd.data_type = 'FLOAT'
    L(o['Seed'], _sock(rnd, 'Seed'))
    _sock(rnd, 'Min', 'VALUE').default_value = 0.0
    _sock(rnd, 'Max', 'VALUE').default_value = 1.0
    r = _sock(rnd, 'Value', 'VALUE', out=True)
    # Crevice > 0 keeps the plants (or moss) where the surface folds in, thinning them out on open, smooth faces
    nac = N.new('GeometryNodeInputNamedAttribute')
    nac.data_type = 'FLOAT'
    nac.inputs['Name'].default_value = 'kin_conc'
    crev = smooth(0.0, o['Crevice Depth'], _sock(nac, 'Attribute', 'VALUE', out=True))
    rnd3 = N.new('FunctionNodeRandomValue')
    rnd3.data_type = 'FLOAT'
    L(math('ADD', o['Seed'], 41.0), _sock(rnd3, 'Seed'))
    keep_c = math('LESS_THAN', _sock(rnd3, 'Value', 'VALUE', out=True),
                  math('ADD', math('SUBTRACT', 1.0, o['Crevice']), math('MULTIPLY', o['Crevice'], math('ADD', crev, 0.03))))
    sel = math('MULTIPLY', sel, keep_c)
    rint = N.new('FunctionNodeRandomValue')
    rint.data_type = 'INT'
    _sock(rint, 'Min', 'INT').default_value = 0
    _sock(rint, 'Max', 'INT').default_value = 997     # Pick Instance wraps the index, so any collection size works
    L(o['Seed'], _sock(rint, 'Seed'))
    ci = N.new('GeometryNodeCollectionInfo')
    ci.transform_space = 'ORIGINAL'
    L(o['Instances'], ci.inputs['Collection'])
    ci.inputs['Separate Children'].default_value = True
    ci.inputs['Reset Children'].default_value = True
    iop = N.new('GeometryNodeInstanceOnPoints')
    L(dist.outputs['Points'], iop.inputs['Points'])
    L(sel, iop.inputs['Selection'])
    L(ci.outputs[0], iop.inputs['Instance'])
    iop.inputs['Pick Instance'].default_value = True
    L(_sock(rint, 'Value', 'INT', out=True), iop.inputs['Instance Index'])
    L(dist.outputs['Rotation'], iop.inputs['Rotation'])
    sc = math('MULTIPLY', math('MULTIPLY', grow, o['Size']), math('ADD', 0.55, math('MULTIPLY', r, 0.75)))
    sc = math('MULTIPLY', sc, math('ADD', math('SUBTRACT', 1.0, o['Crevice']),
                                   math('MULTIPLY', o['Crevice'], math('ADD', 0.6, math('MULTIPLY', crev, 0.7)))))
    L(sc, iop.inputs['Scale'])
    spin = N.new('GeometryNodeRotateInstances')
    L(iop.outputs[0], spin.inputs['Instances'])
    cz = N.new('ShaderNodeCombineXYZ')
    L(math('MULTIPLY', r, 6.2832 * 7.0), cz.inputs[2])
    L(cz.outputs[0], spin.inputs['Rotation'])
    spin.inputs['Local Space'].default_value = True
    store = N.new('GeometryNodeStoreNamedAttribute')
    store.data_type = 'FLOAT'
    store.domain = 'INSTANCE'
    L(spin.outputs[0], store.inputs['Geometry'])
    store.inputs['Name'].default_value = 'kin_rand'
    rnd2 = N.new('FunctionNodeRandomValue')
    rnd2.data_type = 'FLOAT'
    _sock(rnd2, 'Seed').default_value = 91
    L(_sock(rnd2, 'Value', 'VALUE', out=True), _sock(store, 'Value'))
    L(store.outputs[0], go.inputs['Geometry'])
    for i, n in enumerate(N):
        n.location = ((i % 10) * 220 - 1100, -(i // 10) * 260)
    return g


def _ident(grp, name):
    for it in grp.interface.items_tree:
        if it.item_type == 'SOCKET' and it.in_out == 'INPUT' and it.name == name:
            return it.identifier
    raise KeyError(name)


def _set(mod, grp, name, v):
    s = getattr(mod.properties.inputs, _ident(grp, name))
    if hasattr(v, '__len__') and hasattr(s.value, '__len__') and len(v) == 3 and len(s.value) == 4:
        v = (*v, 1.0)
    s.value = v


def scatter_grow(objs, kind='moss', space=None, control=None, prop='progress', density=300.0, size=1.0, mode=None,
                 params=None, surface=None, max_faces=150000, instances=None):
    """Add grow-with-progress 3D detail over objs. kind: 'moss' (cushions), 'grass' (tufts on up-facing faces), 'mud'
    (clumps inside the mud line), 'splash' (lumps of thrown mud in a band just above the mud line) or 'drops' (water
    droplets everywhere, Progress = how many). space = the KFX_Space empty of the shader effect (shares its noise).
    params: Scale / Up Bias / Ground Bias / Height / Lag / Min Up / Seed (match the shader effect's settings); Crevice
    (0..1, round 5) keeps them in the corners, gaps and pockets where dirt collects (Crevice Depth: metres of fold).
    instances: any collection to scatter instead of the built-in shapes (picked at random, needs 3 objects or more
    to vary; origins at the base). Returns the scatter object."""
    from . import fx as FX
    space = space or FX.ensure_space(objs)
    ctrl = control or core.ensure_control('KFX_Control', {prop: 0.0})
    if surface is not None:
        # share the surface mesh of an earlier scatter (a second object: each scatter outputs only its instances)
        surf = bpy.data.objects.new(f'KIN_Scatter_{kind}_Surface', surface.data)
        bpy.context.scene.collection.objects.link(surf)
        for m in surface.modifiers:
            if m.type == 'DECIMATE':
                d = surf.modifiers.new(m.name, 'DECIMATE')
                d.ratio = m.ratio
    else:
        surf = surface_proxy(objs, f'KIN_Scatter_{kind}_Surface', max_faces)
    grp = bpy.data.node_groups.get('KIN_ScatterGrow')
    if grp is None or 'kin_v' not in grp or grp['kin_v'] < 4:
        grp = scatter_tree()
        grp['kin_v'] = 4
    mod = surf.modifiers.new(f'KIN_Scatter_{kind}', 'NODES')
    mod.node_group = grp
    size_v = Vector(space.get('kfx_size', (4, 2, 2)))
    origin = space.matrix_world @ Vector((-0.5, -0.5, -0.5))
    mk = mode or kind
    vals = {'Instances': instances or shapes(kind), 'Mode': {'mud': 1, 'splash': 3, 'drops': 2}.get(mk, 0) if isinstance(mk, str) else int(mk),
            'Density': density, 'Size': size, 'Origin': tuple(origin), 'Box Size': tuple(size_v)}
    if kind == 'grass':
        vals['Min Up'] = 0.55
    if kind == 'mud':
        vals['Lag'] = 0.03
    if kind == 'splash':
        vals['Lag'] = 0.0
    if kind == 'drops':
        vals['Min Up'] = -0.35
    vals.update(params or {})
    for k, v in vals.items():
        _set(mod, grp, k, v)
    path = f'modifiers["{mod.name}"].properties.inputs.{_ident(grp, "Progress")}.value'
    core.driver(surf, path, -1, 'p', [('p', ctrl, f'["{prop}"]')])
    surf['kin_scatter'] = kind
    if kind == 'drops':
        # clear drops must not cast shadows: Cycles blocks light through glass (no caustics), so the paint under each
        # drop would go dark and the drops read as black dots
        surf.visible_shadow = False
    return surf
