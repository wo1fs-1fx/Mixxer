"""
kinetic.geofx - geometry-node effects built from scratch (no library group needed):

  ball_action   the subject as a grid of small balls, each in the material of the part it stands for (After Effects
                'CC Ball Action' in 3D). Modes: drop, micro, twist, spiral, wring, black hole, stretch, wave, explode
                (exploded view, part by part), glitch, slice, burst, swell; round 5 adds random motions: popcorn,
                swarm, scramble, chaos, chunks, jitter, rain (random-order build), random stretch. The grid is
                scattered once and frozen into the ball object's mesh, so playback only moves and sizes the balls.
  fireflies     free-roaming fireflies: spread through a box (more of them low), each on its own smooth path,
                blinking on its own rhythm; glow only while lit
  glow_shell    a soft outer glow round the subject (no rays, no spikes): a pushed-out copy that glows at the
                silhouette and is clear where it faces the camera

All three work on any objects (a whole machine collection) and leave the originals untouched: ball_action hides
them (remove_ball_action shows them again).
"""
import math

import bmesh
import bpy
from mathutils import Vector

from . import core
from .nodes import NB


# ---------------------------------------------------------------------------- builders
class GB:
    """Geometry-nodes builder: nodes by bl_idname, inputs by name (the enabled socket of that name)."""

    def __init__(self, g):
        self.g, self.N, self.L = g, g.nodes, g.links
        self.i = 0

    def node(self, kind, **props):
        n = self.N.new(kind)
        for k, v in props.items():
            setattr(n, k, v)
        n.location = ((self.i % 14) * 200, -(self.i // 14) * 300)
        self.i += 1
        return n

    @staticmethod
    def s(n, key, out=False, typ=None):
        coll = n.outputs if out else n.inputs
        if isinstance(key, int):
            return coll[key]
        # match the socket name or its identifier (5.x renamed some, e.g. the Noise Texture 'Fac' is shown as 'Factor')
        keys = {key, {'Fac': 'Factor', 'Factor': 'Fac'}.get(key, key)}
        cands = [x for x in coll if (x.name in keys or x.identifier in keys) and (typ is None or x.type == typ)]
        en = [x for x in cands if getattr(x, 'enabled', True)]
        if en:
            return en[0]
        if cands:
            return cands[0]
        raise KeyError(f'{n.bl_idname}: no {"output" if out else "input"} {key!r} {typ or ""}: {[x.name for x in coll]}')

    def set(self, sock, v):
        if v is None:
            return
        if isinstance(v, bpy.types.NodeSocket):
            self.L.new(v, sock)
            return
        dv = sock.default_value
        if hasattr(dv, '__len__') and not isinstance(dv, str) and not isinstance(v, (list, tuple)):
            v = [v] * len(dv)
        sock.default_value = v

    def n(self, kind, ins=None, **props):
        nd = self.node(kind, **props)
        for k, v in (ins or {}).items():
            self.set(self.s(nd, k), v)
        return nd

    def o(self, nd, key=0, typ=None):
        return self.s(nd, key, out=True, typ=typ)

    def math(self, op, a, b=None, c=None):
        nd = self.node('ShaderNodeMath', operation=op)
        for i, v in enumerate((a, b, c)):
            if v is not None:
                self.set(nd.inputs[i], v)
        return nd.outputs[0]

    def vm(self, op, a, b=None, c=None, scale=None):
        nd = self.node('ShaderNodeVectorMath', operation=op)
        for i, v in enumerate((a, b, c)):
            if v is not None:
                self.set(nd.inputs[i], v)
        if scale is not None:
            self.set(nd.inputs['Scale'], scale)
        return nd.outputs['Value'] if op in ('LENGTH', 'DOT_PRODUCT', 'DISTANCE') else nd.outputs['Vector']

    def comb(self, x, y, z):
        return self.o(self.n('ShaderNodeCombineXYZ', {'X': x, 'Y': y, 'Z': z}))

    def sep(self, v):
        nd = self.n('ShaderNodeSeparateXYZ', {'Vector': v})
        return nd.outputs['X'], nd.outputs['Y'], nd.outputs['Z']

    def mapr(self, v, a, b, c, d, interp='LINEAR'):
        nd = self.node('ShaderNodeMapRange', interpolation_type=interp, clamp=True)
        for k, x in (('Value', v), ('From Min', a), ('From Max', b), ('To Min', c), ('To Max', d)):
            self.set(self.s(nd, k, typ='VALUE'), x)
        return self.o(nd, 'Result', 'VALUE')

    def rnd(self, typ, mn, mx, seed, idd=None):
        nd = self.node('FunctionNodeRandomValue', data_type=typ)
        st = {'FLOAT': 'VALUE', 'FLOAT_VECTOR': 'VECTOR', 'INT': 'INT'}[typ]
        self.set(self.s(nd, 'Min', typ=st), mn)
        self.set(self.s(nd, 'Max', typ=st), mx)
        self.set(self.s(nd, 'Seed'), seed)
        if idd is not None:
            self.set(self.s(nd, 'ID'), idd)
        return self.s(nd, 'Value', out=True, typ=st)


def gn_tree(name, inputs):
    """New geometry-nodes modifier group: inputs [(name, socket_type, default, min, max)], one Geometry out."""
    g = bpy.data.node_groups.get(name)
    if g is not None:
        bpy.data.node_groups.remove(g)
    g = bpy.data.node_groups.new(name, 'GeometryNodeTree')
    try:
        g.is_modifier = True
    except Exception:
        pass
    I = g.interface
    I.new_socket('Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    for spec in inputs:
        nm, st = spec[0], spec[1]
        it = I.new_socket(nm, in_out='INPUT', socket_type=st)
        if len(spec) > 2 and spec[2] is not None and hasattr(it, 'default_value'):
            it.default_value = spec[2]
        if len(spec) > 4 and hasattr(it, 'min_value'):
            it.min_value, it.max_value = spec[3], spec[4]
    I.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    gb = GB(g)
    return g, gb, gb.node('NodeGroupInput'), gb.node('NodeGroupOutput')


def idents(g):
    return {it.name: it.identifier for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'}


def set_input(mod, name, v):
    s = getattr(mod.properties.inputs, idents(mod.node_group)[name])
    if isinstance(v, bpy.types.ID):
        s.value = v
        return
    if hasattr(v, '__len__') and hasattr(s.value, '__len__') and len(v) == 3 and len(s.value) == 4:
        v = (*v, 1.0)
    s.value = v


def key_input(obj, mod, name, pairs, interp='BEZIER'):
    """Key a modifier input: pairs [(frame, value), ...] (scalar inputs). 5.2 path: properties.inputs.Socket_N.value."""
    path = f'modifiers["{mod.name}"].properties.inputs.{idents(mod.node_group)[name]}.value'
    core.anim(obj, path, 0, [core.K(f, v, interp=interp) for f, v in pairs], deg=False)
    return path


def joined_mesh(objs, name='KIN_Joined', max_faces=120000):
    """One world-space mesh of every visible part, materials kept (each face keeps its own material), decimated to
    max_faces. Faces carry kin_part (which part they came from) and kin_pc (that part's centre) for exploded views.
    The originals are not touched."""
    dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    lay_part = bm.faces.layers.int.new('kin_part')
    lay_pc = bm.faces.layers.float_vector.new('kin_pc')
    mats = []
    part = -1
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
        remap = []
        for sl in o.material_slots:
            m = sl.material.original if sl.material is not None else None
            if m is None:
                remap.append(0)
                continue
            if m not in mats:
                mats.append(m)
            remap.append(mats.index(m))
        remap = remap or [0]
        part += 1
        pcen = sum((o.matrix_world @ Vector(c) for c in o.bound_box), Vector()) / 8.0
        n0 = len(bm.faces)
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        for i in range(n0, len(bm.faces)):
            f = bm.faces[i]
            f.material_index = remap[min(f.material_index, len(remap) - 1)]
            f[lay_part] = part
            f[lay_pc] = pcen
        ev.to_mesh_clear()
    me_out = bpy.data.meshes.new(name)
    bm.to_mesh(me_out)
    bm.free()
    for m in mats:
        me_out.materials.append(m)
    o = bpy.data.objects.new(name, me_out)
    bpy.context.scene.collection.objects.link(o)
    n = len(me_out.polygons)
    if n > max_faces:
        dec = o.modifiers.new('KIN_Decimate', 'DECIMATE')
        dec.ratio = max(0.01, max_faces / n)
    return o


def _bbox(objs):
    mn = Vector((1e9, 1e9, 1e9))
    mx = Vector((-1e9, -1e9, -1e9))
    for o in objs:
        if o.type not in {'MESH', 'CURVE', 'FONT', 'SURFACE'}:
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            for i in range(3):
                mn[i] = min(mn[i], w[i])
                mx[i] = max(mx[i], w[i])
    return mn, mx


# ---------------------------------------------------------------------------- ball action
def ball_points_group(name='KIN_BallPoints'):
    """Static half of Ball Action: the surface as one point per grid cell (Spacing), each point carrying the
    material index (kin_mi), the part (kin_part) and the part centre (kin_pc) of the nearest face. Output: a mesh
    of loose vertices, so it can be frozen into a plain mesh once (ball_action does that) and the animation never
    re-scatters the machine."""
    g, gb, gi, go = gn_tree(name, [('Spacing', 'NodeSocketFloat', 0.06, 0.005, 1.0), ('Seed', 'NodeSocketInt', 3, 0, 100000)])
    I = lambda k: gb.o(gi, k)  # noqa: E731
    mesh = I('Geometry')
    sp = I('Spacing')
    dens = gb.math('DIVIDE', 9.0, gb.math('MULTIPLY', sp, sp))
    dist = gb.n('GeometryNodeDistributePointsOnFaces', {'Mesh': mesh, 'Density': dens, 'Seed': I('Seed')},
                distribute_method='RANDOM')
    pos = gb.o(gb.node('GeometryNodeInputPosition'))
    snapped = gb.vm('SNAP', pos, gb.comb(sp, sp, sp))
    setp = gb.n('GeometryNodeSetPosition', {'Geometry': gb.o(dist, 'Points'), 'Position': snapped})
    merged = gb.n('GeometryNodeMergeByDistance', {'Geometry': gb.o(setp), 'Distance': gb.math('MULTIPLY', sp, 0.5)})
    near = gb.n('GeometryNodeSampleNearest', {'Geometry': mesh, 'Sample Position': pos}, domain='FACE')

    def sample_face(value_socket, typ):
        smp = gb.node('GeometryNodeSampleIndex', data_type=typ, domain='FACE')
        gb.set(gb.s(smp, 'Geometry'), mesh)
        st_ = {'INT': 'INT', 'FLOAT_VECTOR': 'VECTOR', 'FLOAT': 'VALUE'}[typ]
        gb.set(gb.s(smp, 'Value', typ=st_), value_socket)
        gb.set(gb.s(smp, 'Index'), gb.o(near, 'Index'))
        return gb.s(smp, 'Value', out=True, typ=st_)

    na_part = gb.node('GeometryNodeInputNamedAttribute', data_type='INT')
    gb.set(gb.s(na_part, 'Name'), 'kin_part')
    na_pc = gb.node('GeometryNodeInputNamedAttribute', data_type='FLOAT_VECTOR')
    gb.set(gb.s(na_pc, 'Name'), 'kin_pc')
    geo = gb.o(merged)
    for attr, typ, val in (('kin_mi', 'INT', sample_face(gb.o(gb.node('GeometryNodeInputMaterialIndex')), 'INT')),
                           ('kin_part', 'INT', sample_face(gb.o(na_part, 'Attribute', 'INT'), 'INT')),
                           ('kin_pc', 'FLOAT_VECTOR', sample_face(gb.o(na_pc, 'Attribute', 'VECTOR'), 'FLOAT_VECTOR'))):
        st = gb.node('GeometryNodeStoreNamedAttribute', data_type=typ, domain='POINT')
        gb.set(gb.s(st, 'Geometry'), geo)
        gb.set(gb.s(st, 'Name'), attr)
        gb.set(gb.s(st, 'Value', typ='INT' if typ == 'INT' else 'VECTOR'), val)
        geo = gb.o(st)
    verts = gb.n('GeometryNodePointsToVertices', {'Points': geo})
    gb.set(gb.s(go, 'Geometry'), gb.o(verts, 'Mesh'))
    return g


def ball_motion_group(name='KIN_BallAction', materials=None):
    """Animated half of Ball Action, on the frozen ball points (see ball_action). materials = the machine's material
    list (each ball gets its part's material back by index).
    Round 3: Fall, Twist, Scatter, Grow. Round 4 (v2): Roll (wrung round the front axis, lifted so it never cuts
    the floor), Swirl (corkscrew funnel), Pull (sucked into a point, spiralling), Stretch (smeared into streaks),
    Wave (a lifting, swelling wave along the front axis), Explode (exploded view, rigid per part), Glitch (blocks
    jump in steps, some blink out, some flash in Glitch Material) and Slice (horizontal slices shear in steps).
    Every input defaults to no effect."""
    g, gb, gi, go = gn_tree(name, [
        ('Spacing', 'NodeSocketFloat', 0.06, 0.005, 1.0), ('Ball Size', 'NodeSocketFloat', 1.0, 0.0, 2.0),
        ('Fall', 'NodeSocketFloat', 0.0, 0.0, 1.0), ('Fall Height', 'NodeSocketFloat', 3.0, 0.0, 50.0),
        ('Twist', 'NodeSocketFloat', 0.0, -50.0, 50.0), ('Twist Height', 'NodeSocketFloat', 2.0, 0.01, 50.0),
        ('Scatter', 'NodeSocketFloat', 0.0, 0.0, 1.0), ('Scatter Distance', 'NodeSocketFloat', 2.5, 0.0, 50.0),
        ('Grow', 'NodeSocketFloat', 1.0, 0.0, 1.0), ('Grow Width', 'NodeSocketFloat', 0.25, 0.01, 1.0),
        ('Grow Axis', 'NodeSocketVector', (1.0, 0.0, 0.0)), ('Center', 'NodeSocketVector', (0.0, 0.0, 0.0)),
        ('Seed', 'NodeSocketInt', 3, 0, 100000), ('Subdivisions', 'NodeSocketInt', 2, 1, 4),
        ('Swirl', 'NodeSocketFloat', 0.0, -10.0, 10.0), ('Swirl Radius', 'NodeSocketFloat', 1.5, 0.0, 50.0),
        ('Roll', 'NodeSocketFloat', 0.0, -50.0, 50.0),
        ('Pull', 'NodeSocketFloat', 0.0, 0.0, 1.0), ('Pull Point', 'NodeSocketVector', (0.0, 0.0, 1.0)),
        ('Pull Swirl', 'NodeSocketFloat', 0.0, -50.0, 50.0),
        ('Stretch', 'NodeSocketFloat', 0.0, -2.0, 2.0), ('Stretch Vector', 'NodeSocketVector', (0.0, 3.0, 0.0)),
        ('Wave', 'NodeSocketFloat', 0.0, -5.0, 5.0), ('Wave Length', 'NodeSocketFloat', 1.6, 0.05, 50.0),
        ('Wave Phase', 'NodeSocketFloat', 0.0, -1000.0, 1000.0),
        ('Explode', 'NodeSocketFloat', 0.0, 0.0, 2.0), ('Explode Distance', 'NodeSocketFloat', 1.2, 0.0, 50.0),
        ('Glitch', 'NodeSocketFloat', 0.0, 0.0, 1.0), ('Glitch Step', 'NodeSocketFloat', 0.0, -10000.0, 10000.0),
        ('Glitch Cell', 'NodeSocketFloat', 0.35, 0.01, 10.0), ('Glitch Distance', 'NodeSocketFloat', 0.6, 0.0, 20.0),
        ('Glitch Color', 'NodeSocketFloat', 0.0, 0.0, 1.0), ('Glitch Material', 'NodeSocketMaterial', None),
        ('Slice', 'NodeSocketFloat', 0.0, 0.0, 1.0), ('Slice Height', 'NodeSocketFloat', 0.12, 0.005, 10.0),
        ('Slice Distance', 'NodeSocketFloat', 0.8, 0.0, 20.0),
        # round 5: random motions
        ('Stretch Random', 'NodeSocketFloat', 0.0, 0.0, 1.0),
        ('Popcorn', 'NodeSocketFloat', 0.0, 0.0, 1.0), ('Pop Time', 'NodeSocketFloat', 0.0, -100000.0, 100000.0),
        ('Pop Height', 'NodeSocketFloat', 0.6, 0.0, 50.0), ('Pop Rate', 'NodeSocketFloat', 0.9, 0.0, 20.0),
        ('Swarm', 'NodeSocketFloat', 0.0, 0.0, 1.0), ('Swarm Time', 'NodeSocketFloat', 0.0, -100000.0, 100000.0),
        ('Swarm Radius', 'NodeSocketFloat', 3.0, 0.0, 100.0), ('Swarm Height', 'NodeSocketFloat', 1.5, 0.0, 50.0),
        ('Scramble', 'NodeSocketFloat', 0.0, 0.0, 1.0), ('Scramble Lift', 'NodeSocketFloat', 0.8, 0.0, 50.0),
        ('Chaos', 'NodeSocketFloat', 0.0, 0.0, 1.0), ('Chaos Time', 'NodeSocketFloat', 0.0, -100000.0, 100000.0),
        ('Chaos Distance', 'NodeSocketFloat', 0.8, 0.0, 50.0), ('Chaos Scale', 'NodeSocketFloat', 0.6, 0.0, 100.0),
        ('Chunks', 'NodeSocketFloat', 0.0, 0.0, 1.0), ('Chunk Size', 'NodeSocketFloat', 0.5, 0.01, 50.0),
        ('Chunk Distance', 'NodeSocketFloat', 1.5, 0.0, 50.0), ('Chunk Spin', 'NodeSocketFloat', 3.0, 0.0, 100.0),
        ('Jitter', 'NodeSocketFloat', 0.0, 0.0, 1.0), ('Jitter Step', 'NodeSocketFloat', 0.0, -100000.0, 100000.0),
        ('Rain', 'NodeSocketFloat', 0.0, 0.0, 1.0), ('Rain Height', 'NodeSocketFloat', 6.0, 0.0, 100.0),
        ('Floor', 'NodeSocketFloat', 1.0, 0.0, 1.0),
    ])
    I = lambda k: gb.o(gi, k)  # noqa: E731
    pts = I('Geometry')
    sp = I('Spacing')
    pos = gb.o(gb.node('GeometryNodeInputPosition'))
    rp = gb.node('GeometryNodeInputNamedAttribute', data_type='INT')
    gb.set(gb.s(rp, 'Name'), 'kin_part')
    part_p = gb.o(rp, 'Attribute', 'INT')
    rpc = gb.node('GeometryNodeInputNamedAttribute', data_type='FLOAT_VECTOR')
    gb.set(gb.s(rpc, 'Name'), 'kin_pc')
    pc_p = gb.o(rpc, 'Attribute', 'VECTOR')
    idx = gb.o(gb.node('GeometryNodeInputIndex'))
    r = gb.rnd('FLOAT', 0.0, 1.0, I('Seed'), idx)
    rv = gb.rnd('FLOAT_VECTOR', (-1.0, -1.0, -0.4), (1.0, 1.0, 1.0), gb.math('ADD', I('Seed'), 11), idx)
    bb = gb.n('GeometryNodeBoundBox', {'Geometry': pts})
    mn, mx = gb.o(bb, 'Min'), gb.o(bb, 'Max')
    _, _, zmin = gb.sep(mn)
    _, _, zmax = gb.sep(mx)
    _, _, pz = gb.sep(pos)
    hn = gb.mapr(pz, zmin, zmax, 0.0, 1.0)
    C = I('Center')
    ax = gb.vm('NORMALIZE', I('Grow Axis'))
    u_ = gb.vm('DOT_PRODUCT', gb.vm('SUBTRACT', pos, mn), ax)
    ext = gb.vm('DOT_PRODUCT', gb.vm('SUBTRACT', mx, mn), gb.vm('ABSOLUTE', ax))
    un = gb.math('DIVIDE', u_, gb.math('MAXIMUM', ext, 0.001))
    # twist round Z with height (round 3)
    ang = gb.math('MULTIPLY', I('Twist'), gb.mapr(gb.math('SUBTRACT', pz, zmin), 0.0, I('Twist Height'), 0.0, 1.0))
    p1 = gb.o(gb.n('ShaderNodeVectorRotate', {'Vector': pos, 'Center': C, 'Angle': ang}, rotation_type='Z_AXIS'))
    # roll: wrung round the front axis from end to end. A box section (half sizes ha across, hb up) turned by an
    # angle needs ha*|sin| + hb*|cos| - hb of lift to stay above the floor, so each ball rises by that much
    roll_ang = gb.math('MULTIPLY', I('Roll'), gb.math('SUBTRACT', gb.math('MULTIPLY', un, 2.0), 1.0))
    p1 = gb.o(gb.n('ShaderNodeVectorRotate', {'Vector': p1, 'Center': C, 'Axis': ax, 'Angle': roll_ang},
                   rotation_type='AXIS_ANGLE'))
    axx, axy, _ = gb.sep(ax)
    perp = gb.vm('NORMALIZE', gb.comb(gb.math('MULTIPLY', axy, -1.0), axx, 0.0))
    ha = gb.math('MULTIPLY', gb.math('ABSOLUTE', gb.vm('DOT_PRODUCT', gb.vm('SUBTRACT', mx, mn), perp)), 0.5)
    hb = gb.math('MULTIPLY', gb.math('SUBTRACT', zmax, zmin), 0.5)
    lift = gb.math('ADD', gb.math('MULTIPLY', ha, gb.math('ABSOLUTE', gb.math('SINE', roll_ang))),
                   gb.math('MULTIPLY', hb, gb.math('ABSOLUTE', gb.math('COSINE', roll_ang))))
    lift = gb.math('MAXIMUM', gb.math('SUBTRACT', lift, hb), 0.0)
    p1 = gb.vm('ADD', p1, gb.comb(0.0, 0.0, lift))
    # swirl: the twisted column flares out with height, like a funnel
    cx, cy, _ = gb.sep(gb.vm('SUBTRACT', p1, C))
    radial = gb.vm('NORMALIZE', gb.comb(cx, cy, 0.0))
    p1 = gb.vm('ADD', p1, gb.vm('SCALE', radial, scale=gb.math('MULTIPLY', gb.math('MULTIPLY', I('Swirl'), hn),
                                                                     I('Swirl Radius'))))
    # scatter (burst) and fall (drop), round 3
    away = gb.vm('NORMALIZE', gb.vm('ADD', gb.vm('SUBTRACT', pos, C), gb.vm('SCALE', rv, scale=0.6)))
    sk = gb.mapr(I('Scatter'), gb.math('MULTIPLY', r, 0.45), gb.math('ADD', gb.math('MULTIPLY', r, 0.45), 0.55), 0.0, 1.0,
                 'SMOOTHSTEP')
    sd = gb.math('MULTIPLY', gb.math('MULTIPLY', I('Scatter Distance'), sk), gb.math('ADD', 0.5, r))
    p2 = gb.vm('ADD', p1, gb.vm('SCALE', away, scale=sd))
    fk = gb.math('DIVIDE', gb.math('SUBTRACT', gb.math('SUBTRACT', I('Fall'), gb.math('MULTIPLY', gb.math('SUBTRACT', 1.0, hn), 0.5)),
                                   gb.math('MULTIPLY', r, 0.15)), 0.35)
    fk = gb.mapr(fk, 0.0, 1.0, 0.0, 1.0)
    fz = gb.math('MULTIPLY', I('Fall Height'), gb.math('MULTIPLY', fk, fk))
    rx, ry, _ = gb.sep(rv)
    drift = gb.vm('SCALE', gb.comb(rx, ry, 0.0), scale=gb.math('MULTIPLY', fk, 0.35))
    p3 = gb.vm('ADD', gb.vm('ADD', p2, gb.comb(0.0, 0.0, fz)), drift)
    # wave: a crest running along the front axis lifts the balls (never below their rest height) and swells them
    wphase = gb.math('SUBTRACT', gb.math('MULTIPLY', gb.math('DIVIDE', u_, I('Wave Length')), 6.283185), I('Wave Phase'))
    wsin = gb.math('SINE', wphase)
    wup = gb.math('MULTIPLY', gb.math('ADD', wsin, 1.0), 0.5)
    p3 = gb.vm('ADD', p3, gb.comb(0.0, 0.0, gb.math('MULTIPLY', gb.math('ABSOLUTE', I('Wave')), wup)))
    wscale = gb.math('ADD', 1.0, gb.math('MULTIPLY', gb.math('MULTIPLY', wsin, 0.35),
                                          gb.mapr(gb.math('ABSOLUTE', I('Wave')), 0.0, 0.2, 0.0, 1.0)))
    # exploded view: every part moves out rigidly from the centre through the part's centre, outward and up
    # (never down into the floor), parts leaving one after another
    pr = gb.rnd('FLOAT', 0.0, 1.0, gb.math('ADD', I('Seed'), 31), part_p)
    prv = gb.rnd('FLOAT_VECTOR', (-0.35, -0.35, 0.0), (0.35, 0.35, 0.45), gb.math('ADD', I('Seed'), 37), part_p)
    ddx, ddy, ddz = gb.sep(gb.vm('SUBTRACT', pc_p, C))
    hl = gb.vm('LENGTH', gb.comb(ddx, ddy, 0.0))
    dz2 = gb.math('ADD', gb.math('MAXIMUM', ddz, 0.0), gb.math('MULTIPLY', hl, 0.25))
    edir = gb.vm('NORMALIZE', gb.vm('ADD', gb.comb(ddx, ddy, dz2), prv))
    ek = gb.mapr(gb.math('SUBTRACT', gb.math('MULTIPLY', I('Explode'), 1.35), gb.math('MULTIPLY', pr, 0.35)), 0.0, 1.0, 0.0, 1.0,
                 'SMOOTHSTEP')
    edist = gb.math('MULTIPLY', gb.math('MULTIPLY', I('Explode Distance'), ek), gb.math('ADD', 0.6, gb.math('MULTIPLY', pr, 0.8)))
    p4 = gb.vm('ADD', p3, gb.vm('SCALE', edir, scale=edist))
    # glitch: cells of balls jump in steps (sideways or up, never into the floor); some blink out, some flash
    step = gb.math('FLOOR', I('Glitch Step'))
    gcs = I('Glitch Cell')
    cellv = gb.vm('SNAP', pos, gb.comb(gcs, gcs, gcs))
    wn = gb.n('ShaderNodeTexWhiteNoise', {'Vector': gb.vm('ADD', gb.vm('SCALE', cellv, scale=1.37), (3.1, 7.7, 1.9)),
                                          'W': step}, noise_dimensions='4D')
    active = gb.math('LESS_THAN', gb.o(wn, 'Value'), I('Glitch'))
    gx_, gy_, gz_ = gb.sep(gb.vm('SUBTRACT', gb.o(wn, 'Color'), (0.5, 0.5, 0.5)))
    goff = gb.vm('SCALE', gb.comb(gx_, gy_, gb.math('ABSOLUTE', gz_)),
                 scale=gb.math('MULTIPLY', gb.math('MULTIPLY', I('Glitch Distance'), 2.0), active))
    wn2 = gb.n('ShaderNodeTexWhiteNoise', {'Vector': gb.vm('ADD', gb.vm('SCALE', cellv, scale=2.11), (5.3, 1.1, 8.4)),
                                           'W': gb.math('ADD', step, 17.0)}, noise_dimensions='4D')
    blink = gb.math('LESS_THAN', gb.o(wn2, 'Value'), gb.math('MULTIPLY', I('Glitch'), 0.28))
    wn3 = gb.n('ShaderNodeTexWhiteNoise', {'Vector': gb.vm('ADD', gb.vm('SCALE', cellv, scale=0.73), (9.1, 2.6, 4.4)),
                                           'W': gb.math('ADD', step, 41.0)}, noise_dimensions='4D')
    flash = gb.math('MULTIPLY', active, gb.math('LESS_THAN', gb.o(wn3, 'Value'), I('Glitch Color')))
    p5 = gb.vm('ADD', p4, goff)
    # slice glitch: horizontal slices shear sideways in steps
    sidx = gb.math('FLOOR', gb.math('DIVIDE', gb.math('SUBTRACT', pz, zmin), I('Slice Height')))
    wns = gb.n('ShaderNodeTexWhiteNoise', {'Vector': gb.comb(gb.math('MULTIPLY', sidx, 1.13), 7.7, 3.3), 'W': step},
               noise_dimensions='4D')
    sact = gb.math('LESS_THAN', gb.o(wns, 'Value'), gb.math('ADD', 0.35, gb.math('MULTIPLY', I('Slice'), 0.6)))
    scx, scy, _ = gb.sep(gb.vm('SUBTRACT', gb.o(wns, 'Color'), (0.5, 0.5, 0.5)))
    soff = gb.vm('SCALE', gb.comb(scx, scy, 0.0),
                 scale=gb.math('MULTIPLY', gb.math('MULTIPLY', I('Slice Distance'), gb.math('MULTIPLY', I('Slice'), 2.0)), sact))
    sflash = gb.math('MULTIPLY', gb.math('MULTIPLY', sact, gb.math('GREATER_THAN', I('Slice'), 0.05)),
                     gb.math('LESS_THAN', gb.o(wns, 'Value'), gb.math('MULTIPLY', I('Glitch Color'), 0.5)))
    p6 = gb.vm('ADD', p5, soff)
    # stretch: smeared along Stretch Vector, each ball by its own amount, so the machine pulls out into streaks
    stk = gb.math('ADD', 0.15, gb.math('MULTIPLY', gb.math('MULTIPLY', r, r), 1.1))
    # round 5, Stretch Random: each ball pulled its own way (a random direction mixed in) and at its own moment
    SR = I('Stretch Random')
    svec = I('Stretch Vector')
    slen = gb.vm('LENGTH', svec)
    rdir = gb.vm('SCALE', gb.vm('NORMALIZE', gb.vm('ADD', rv, gb.comb(0.0, 0.0, 0.35))), scale=slen)
    smix = gb.node('ShaderNodeMix', data_type='VECTOR')
    gb.set(gb.s(smix, 'Factor', typ='VALUE'), SR)
    gb.set(gb.s(smix, 'A', typ='VECTOR'), svec)
    gb.set(gb.s(smix, 'B', typ='VECTOR'), rdir)
    sdir = gb.o(smix, 'Result', 'VECTOR')
    sdel = gb.math('MULTIPLY', r, 0.45)
    s_rand = gb.mapr(I('Stretch'), sdel, gb.math('ADD', sdel, 0.55), 0.0, 1.0, 'SMOOTHSTEP')
    s_amt = gb.math('ADD', I('Stretch'), gb.math('MULTIPLY', gb.math('SUBTRACT', s_rand, I('Stretch')), SR))
    p7 = gb.vm('ADD', p6, gb.vm('SCALE', sdir, scale=gb.math('MULTIPLY', s_amt, stk)))
    # pull: sucked into a point (nearest balls first), spiralling round it
    P = I('Pull Point')
    dP = gb.vm('DISTANCE', pos, P)
    diag = gb.vm('LENGTH', gb.vm('SUBTRACT', mx, mn))
    dn = gb.mapr(gb.math('DIVIDE', dP, gb.math('MAXIMUM', diag, 0.01)), 0.0, 0.55, 0.0, 1.0)
    # each ball lets go at its own Pull level: the farthest at 0.9, the nearest at 0.13, so as Pull runs 1 -> 0 the
    # machine unpacks steadily from the outside in (and packs in the other way)
    thr = gb.math('ADD', gb.math('ADD', 0.13, gb.math('MULTIPLY', dn, 0.7)), gb.math('MULTIPLY', r, 0.06))
    pk = gb.mapr(I('Pull'), gb.math('SUBTRACT', thr, 0.12), gb.math('ADD', thr, 0.06), 0.0, 1.0, 'SMOOTHSTEP')
    target = gb.vm('ADD', P, gb.vm('SCALE', gb.vm('SUBTRACT', p7, P), scale=0.03))
    p8 = gb.vm('ADD', p7, gb.vm('SCALE', gb.vm('SUBTRACT', target, p7), scale=pk))
    p8 = gb.o(gb.n('ShaderNodeVectorRotate', {'Vector': p8, 'Center': P,
                                              'Angle': gb.math('MULTIPLY', I('Pull Swirl'), pk)}, rotation_type='Z_AXIS'))
    # ---------------- round 5: random motions (each ball / chunk on its own random timing)
    r2 = gb.rnd('FLOAT', 0.0, 1.0, gb.math('ADD', I('Seed'), 53), idx)
    r3 = gb.rnd('FLOAT', 0.0, 1.0, gb.math('ADD', I('Seed'), 59), idx)
    r4 = gb.rnd('FLOAT', 0.0, 1.0, gb.math('ADD', I('Seed'), 61), idx)
    cx_, cy_, cz_ = gb.sep(C)
    H = gb.math('SUBTRACT', zmax, zmin)
    # popcorn: balls jump out and drop back at random moments; Popcorn = how many are popping
    ptime = gb.math('ADD', gb.math('MULTIPLY', gb.math('MULTIPLY', I('Pop Time'), I('Pop Rate')),
                                    gb.math('ADD', 0.7, gb.math('MULTIPLY', r2, 0.6))), gb.math('MULTIPLY', r, 13.7))
    pcyc = gb.math('FLOOR', ptime)
    pph = gb.math('SUBTRACT', ptime, pcyc)
    pwn = gb.n('ShaderNodeTexWhiteNoise', {'Vector': gb.comb(gb.math('MULTIPLY', idx, 0.0137), gb.math('MULTIPLY', r3, 7.1), 1.3),
                                           'W': pcyc}, noise_dimensions='4D')
    pact = gb.math('LESS_THAN', gb.o(pwn, 'Value'), I('Popcorn'))
    parc = gb.math('MULTIPLY', gb.math('MULTIPLY', pph, gb.math('SUBTRACT', 1.0, pph)), 4.0)
    pup = gb.math('MULTIPLY', gb.math('MULTIPLY', I('Pop Height'), gb.math('ADD', 0.35, gb.math('MULTIPLY', r3, 0.9))),
                  gb.math('MULTIPLY', parc, pact))
    prx, pry, _ = gb.sep(gb.vm('SUBTRACT', gb.o(pwn, 'Color'), (0.5, 0.5, 0.5)))
    pside = gb.math('MULTIPLY', gb.math('MULTIPLY', I('Pop Height'), 1.1), gb.math('MULTIPLY', pph, pact))
    p9 = gb.vm('ADD', p8, gb.comb(gb.math('MULTIPLY', prx, pside), gb.math('MULTIPLY', pry, pside), pup))
    # chaos: a drifting 4D noise current carries the balls away, each letting go at its own level
    cn = gb.n('ShaderNodeTexNoise', {'Vector': gb.vm('SCALE', pos, scale=I('Chaos Scale')), 'W': I('Chaos Time'),
                                     'Scale': 1.0, 'Detail': 2.0, 'Roughness': 0.5}, noise_dimensions='4D')
    ck = gb.mapr(I('Chaos'), gb.math('MULTIPLY', r, 0.5), gb.math('ADD', gb.math('MULTIPLY', r, 0.5), 0.5), 0.0, 1.0,
                 'SMOOTHSTEP')
    cvec = gb.vm('SCALE', gb.vm('SUBTRACT', gb.o(cn, 'Color'), (0.5, 0.5, 0.42)),
                 scale=gb.math('MULTIPLY', gb.math('MULTIPLY', I('Chaos Distance'), 2.6), ck))
    p9 = gb.vm('ADD', p9, cvec)
    # chunks: random voronoi chunks break off, tumble about their own centre and fly out, each chunk on its own time
    vor = gb.n('ShaderNodeTexVoronoi', {'Vector': pos, 'Scale': gb.math('DIVIDE', 1.0, I('Chunk Size'))},
               voronoi_dimensions='3D', feature='F1')
    vcol = gb.o(vor, 'Color')
    vcen = gb.vm('SCALE', gb.o(vor, 'Position'), scale=I('Chunk Size'))
    vr, vg, vb = gb.sep(vcol)
    hk = gb.mapr(I('Chunks'), gb.math('MULTIPLY', vr, 0.5), gb.math('ADD', gb.math('MULTIPLY', vr, 0.5), 0.5), 0.0, 1.0,
                 'SMOOTHSTEP')
    hax = gb.vm('NORMALIZE', gb.vm('SUBTRACT', vcol, (0.5, 0.5, 0.5)))
    p9 = gb.o(gb.n('ShaderNodeVectorRotate', {'Vector': p9, 'Center': vcen, 'Axis': hax,
                                              'Angle': gb.math('MULTIPLY', gb.math('MULTIPLY', hk, I('Chunk Spin')),
                                                               gb.math('ADD', 0.5, vg))}, rotation_type='AXIS_ANGLE'))
    hx, hy, hz = gb.sep(gb.vm('SUBTRACT', vcen, C))
    hdir = gb.vm('NORMALIZE', gb.vm('ADD', gb.comb(hx, hy, gb.math('ADD', gb.math('MAXIMUM', hz, 0.0), 0.35)),
                                    gb.vm('SCALE', gb.vm('SUBTRACT', vcol, (0.5, 0.5, 0.2)), scale=0.9)))
    hd = gb.math('MULTIPLY', gb.math('MULTIPLY', I('Chunk Distance'), hk), gb.math('ADD', 0.6, gb.math('MULTIPLY', vb, 0.8)))
    harc = gb.math('MULTIPLY', gb.math('SINE', gb.math('MULTIPLY', hk, 3.14159)), gb.math('MULTIPLY', I('Chunk Distance'), 0.35))
    p9 = gb.vm('ADD', gb.vm('ADD', p9, gb.vm('SCALE', hdir, scale=hd)), gb.comb(0.0, 0.0, harc))
    # swarm: balls leave on their own and circle the machine as a loose flock, then find their way back
    sang = gb.math('ADD', gb.math('MULTIPLY', r, 6.283185),
                   gb.math('MULTIPLY', I('Swarm Time'), gb.math('ADD', 0.35, gb.math('MULTIPLY', r2, 0.55))))
    srad = gb.math('MULTIPLY', I('Swarm Radius'), gb.math('ADD', 0.55, gb.math('MULTIPLY', r3, 0.8)))
    swob = gb.math('SINE', gb.math('ADD', gb.math('MULTIPLY', I('Swarm Time'), 1.3), gb.math('MULTIPLY', r4, 20.0)))
    sz_ = gb.math('ADD', gb.math('ADD', zmin, gb.math('MULTIPLY', H, 0.2)),
                  gb.math('ADD', gb.math('MULTIPLY', I('Swarm Height'), r4), gb.math('MULTIPLY', gb.math('MULTIPLY', I('Swarm Height'), 0.25), swob)))
    sn = gb.n('ShaderNodeTexNoise', {'Vector': gb.vm('SCALE', pos, scale=0.7), 'W': gb.math('MULTIPLY', I('Swarm Time'), 0.25),
                                     'Scale': 1.0, 'Detail': 1.0}, noise_dimensions='4D')
    sturb = gb.vm('SCALE', gb.vm('SUBTRACT', gb.o(sn, 'Color'), (0.5, 0.5, 0.5)), scale=gb.math('MULTIPLY', I('Swarm Radius'), 1.0))
    starget = gb.vm('ADD', gb.comb(gb.math('ADD', cx_, gb.math('MULTIPLY', gb.math('COSINE', sang), srad)),
                                   gb.math('ADD', cy_, gb.math('MULTIPLY', gb.math('SINE', sang), srad)), sz_), sturb)
    swk = gb.mapr(I('Swarm'), gb.math('MULTIPLY', r, 0.45), gb.math('ADD', gb.math('MULTIPLY', r, 0.45), 0.55), 0.0, 1.0,
                  'SMOOTHSTEP')
    p9 = gb.vm('ADD', p9, gb.vm('SCALE', gb.vm('SUBTRACT', starget, p9), scale=swk))
    p9 = gb.vm('ADD', p9, gb.comb(0.0, 0.0, gb.math('MULTIPLY', gb.math('SINE', gb.math('MULTIPLY', swk, 3.14159)),
                                                       gb.math('MULTIPLY', I('Swarm Height'), 0.45))))
    # scramble: every ball flies to where another, random ball sits (the colours shuffle), arcing up on the way
    npts = gb.o(gb.n('GeometryNodeAttributeDomainSize', {'Geometry': pts}, component='MESH'), 'Point Count')
    jidx = gb.math('FLOOR', gb.math('MULTIPLY', r4, gb.math('SUBTRACT', npts, 0.01)))
    smp = gb.node('GeometryNodeSampleIndex', data_type='FLOAT_VECTOR', domain='POINT')
    gb.set(gb.s(smp, 'Geometry'), pts)
    gb.set(gb.s(smp, 'Value', typ='VECTOR'), pos)
    gb.set(gb.s(smp, 'Index'), jidx)
    sct = gb.s(smp, 'Value', out=True, typ='VECTOR')
    sck = gb.mapr(I('Scramble'), gb.math('MULTIPLY', r2, 0.4), gb.math('ADD', gb.math('MULTIPLY', r2, 0.4), 0.6), 0.0, 1.0,
                  'SMOOTHSTEP')
    sarc = gb.math('SINE', gb.math('MULTIPLY', sck, 3.14159))
    p9 = gb.vm('ADD', p9, gb.vm('SCALE', gb.vm('SUBTRACT', sct, pos), scale=sck))
    p9 = gb.vm('ADD', p9, gb.vm('SCALE', gb.vm('ADD', gb.comb(0.0, 0.0, I('Scramble Lift')),
                                               gb.vm('SCALE', rv, scale=gb.math('MULTIPLY', I('Scramble Lift'), 0.6))), scale=sarc))
    # rain: the machine rains down into place in a purely random order (not bottom-up like Fall)
    rk = gb.mapr(I('Rain'), gb.math('MULTIPLY', r3, 0.78), gb.math('ADD', gb.math('MULTIPLY', r3, 0.78), 0.22), 0.0, 1.0)
    rkx, rky, _ = gb.sep(rv)
    p9 = gb.vm('ADD', p9, gb.comb(gb.math('MULTIPLY', rkx, gb.math('MULTIPLY', rk, 0.25)),
                                  gb.math('MULTIPLY', rky, gb.math('MULTIPLY', rk, 0.25)),
                                  gb.math('MULTIPLY', I('Rain Height'), gb.math('MULTIPLY', rk, rk))))
    # jitter: small random hops that change every Jitter Step
    jv = gb.rnd('FLOAT_VECTOR', (-1.0, -1.0, -0.4), (1.0, 1.0, 1.0), gb.o(gb.n('FunctionNodeFloatToInt', {'Float': I('Jitter Step')},
                                                                            rounding_mode='FLOOR')), idx)
    jon = gb.math('LESS_THAN', r2, gb.math('MULTIPLY', I('Jitter'), 0.85))
    p9 = gb.vm('ADD', p9, gb.vm('SCALE', jv, scale=gb.math('MULTIPLY', gb.math('MULTIPLY', sp, 2.2), jon)))
    # never below the floor (the lowest resting ball)
    fx_, fy_, fz_ = gb.sep(p9)
    fzc = gb.math('ADD', gb.math('MULTIPLY', gb.math('MAXIMUM', fz_, zmin), I('Floor')),
                  gb.math('MULTIPLY', fz_, gb.math('SUBTRACT', 1.0, I('Floor'))))
    p8 = gb.comb(fx_, fy_, fzc)
    # flash flags (and a colour pick) stored on the rest points, so the shader can light the glitching balls
    geo = pts
    for attr, val in (('kin_gl', gb.math('MAXIMUM', flash, sflash)), ('kin_glv', gb.sep(gb.o(wn3, 'Color'))[0])):
        st = gb.node('GeometryNodeStoreNamedAttribute', data_type='FLOAT', domain='POINT')
        gb.set(gb.s(st, 'Geometry'), geo)
        gb.set(gb.s(st, 'Name'), attr)
        gb.set(gb.s(st, 'Value', typ='VALUE'), val)
        geo = gb.o(st)
    moved = gb.n('GeometryNodeSetPosition', {'Geometry': geo, 'Position': p8})
    W = I('Grow Width')
    gk = gb.mapr(gb.math('SUBTRACT', gb.math('MULTIPLY', I('Grow'), gb.math('ADD', 1.0, W)), un), 0.0, W, 0.0, 1.0, 'SMOOTHSTEP')
    size = gb.math('MULTIPLY', gb.math('MULTIPLY', sp, I('Ball Size')), gk)
    size = gb.math('MULTIPLY', size, wscale)
    size = gb.math('MULTIPLY', size, gb.math('SUBTRACT', 1.0, gb.math('MULTIPLY', pk, 0.85)))
    size = gb.math('MULTIPLY', size, gb.math('SUBTRACT', 1.0, blink))
    ico = gb.n('GeometryNodeMeshIcoSphere', {'Radius': 0.5, 'Subdivisions': I('Subdivisions')})
    inst = gb.n('GeometryNodeInstanceOnPoints', {'Points': gb.o(moved), 'Instance': gb.o(ico, 'Mesh'),
                                                 'Scale': gb.comb(size, size, size)})
    geo = gb.o(gb.n('GeometryNodeRealizeInstances', {'Geometry': gb.o(inst)}))
    na = gb.node('GeometryNodeInputNamedAttribute', data_type='INT')
    gb.set(gb.s(na, 'Name'), 'kin_mi')
    mi_f = gb.o(na, 'Attribute', 'INT')
    # the realized balls only carry the sphere's (empty) material list: give each ball its part's material back
    for i, mat in enumerate(materials or []):
        if mat is None:
            continue
        cmp = gb.node('FunctionNodeCompare', data_type='INT', operation='EQUAL')
        gb.set(gb.s(cmp, 'A', typ='INT'), mi_f)
        gb.set(gb.s(cmp, 'B', typ='INT'), i)
        sm = gb.node('GeometryNodeSetMaterial')
        gb.set(gb.s(sm, 'Geometry'), geo)
        gb.set(gb.s(sm, 'Selection'), gb.o(cmp))
        gb.s(sm, 'Material').default_value = mat
        geo = gb.o(sm)
    nag = gb.node('GeometryNodeInputNamedAttribute', data_type='FLOAT')
    gb.set(gb.s(nag, 'Name'), 'kin_gl')
    smg = gb.node('GeometryNodeSetMaterial')
    gb.set(gb.s(smg, 'Geometry'), geo)
    gb.set(gb.s(smg, 'Selection'), gb.math('GREATER_THAN', gb.o(nag, 'Attribute', 'VALUE'), 0.5))
    gb.set(gb.s(smg, 'Material'), I('Glitch Material'))
    geo = gb.o(smg)
    gb.set(gb.s(go, 'Geometry'), gb.o(gb.n('GeometryNodeSetShadeSmooth', {'Mesh': geo, 'Shade Smooth': True})))
    return g


def glitch_material(name='KIN_GlitchBalls', strength=3.5):
    """Emissive glitch colours for Ball Action: cyan, magenta or white per glitching block (kin_glv)."""
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    out.location = (500, 0)
    at = nt.nodes.new('ShaderNodeAttribute')
    at.attribute_type = 'GEOMETRY'
    at.attribute_name = 'kin_glv'
    at.location = (-600, 0)
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.location = (-350, 0)
    cr = ramp.color_ramp
    cr.interpolation = 'CONSTANT'
    cr.elements[0].position = 0.0
    cr.elements[0].color = (0.05, 0.85, 1.0, 1.0)
    cr.elements[1].position = 0.4
    cr.elements[1].color = (1.0, 0.06, 0.7, 1.0)
    e3 = cr.elements.new(0.75)
    e3.color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(at.outputs['Fac'], ramp.inputs['Fac'])
    em = nt.nodes.new('ShaderNodeEmission')
    em.location = (0, 0)
    em.inputs['Strength'].default_value = strength
    nt.links.new(ramp.outputs['Color'], em.inputs['Color'])
    nt.links.new(em.outputs[0], out.inputs['Surface'])
    return m


# mode: keyed inputs {input: [(frame fraction, value), ...]}, fixed inputs, linear (stepped) inputs, spacing.
# Values may be callables of (h, l, w, c) = machine height, length (along forward), width, centre; a callable
# that returns a vector gets the machine frame: use fwd(...) / side(...) helpers through the 'frame' variants below.
BALL_MODES = {
    'DROP': dict(keys={'Fall': [(0.04, 1.0), (0.9, 0.0)]}),
    'TWIST': dict(keys={'Twist': [(0.0, 5.0), (0.8, 0.0)], 'Scatter': [(0.0, 0.25), (0.66, 0.0)]},
                  fixed={'Scatter Distance': 0.8}),
    'BURST': dict(keys={'Scatter': [(0.08, 0.0), (0.4, 1.0), (0.58, 1.0), (0.94, 0.0)]}, fixed={'Scatter Distance': 2.2}),
    'SWELL': dict(keys={'Grow': [(0.04, 0.0), (0.9, 1.0)]}, fixed={'Grow Width': 0.3, 'Ball Size': 1.05}),
    'MICRO': dict(keys={'Fall': [(0.04, 1.0), (0.9, 0.0)]}, fixed={'Ball Size': 0.5}, spacing=0.032),
    'SPIRAL': dict(keys={'Twist': [(0.0, 9.0), (0.78, 0.0)], 'Swirl': [(0.0, 1.0), (0.7, 0.0)]},
                   fixed={'Swirl Radius': lambda h, l, w, c: 0.45 * l}),
    'WRING': dict(keys={'Roll': [(0.04, 0.0), (0.42, 3.4), (0.5, 3.4), (0.9, 0.0)]}),
    'BLACKHOLE': dict(keys={'Pull': [(0.03, 1.0), (0.85, 0.0)], 'Pull Swirl': [(0.03, 14.0), (0.85, 0.0)]},
                      fixed={'Pull Point': lambda h, l, w, c: (c[0], c[1], c[2] + 0.15 * h)}),
    'STRETCH': dict(keys={'Stretch': [(0.06, 0.0), (0.36, 1.0), (0.5, 1.0), (0.66, -0.1), (0.76, 0.04), (0.86, 0.0)]},
                    frame={'Stretch Vector': lambda h, l, w: (-0.36 * l, 0.15 * l, 0.45 * l)}),
    'WAVE': dict(keys={'Wave': [(0.04, 0.0), (0.26, 1.0), (0.72, 1.0), (0.96, 0.0)],
                       'Wave Phase': [(0.0, 0.0), (1.0, 6.283185 * 3)]},
                 fixed={'Wave Length': lambda h, l, w, c: 0.42 * l}, scaled={'Wave': lambda h, l, w, c: 0.28 * h},
                 linear=('Wave Phase',)),
    'EXPLODE': dict(keys={'Explode': [(0.06, 0.0), (0.38, 1.0), (0.56, 1.0), (0.9, 0.0)]},
                    fixed={'Explode Distance': lambda h, l, w, c: 0.42 * l}),
    'GLITCH': dict(keys={'Glitch': [(0.04, 0.0), (0.2, 0.55), (0.62, 0.55), (0.86, 0.0)],
                         'Glitch Step': [(0.0, 0.0), (1.0, 30.0)]},
                   fixed={'Glitch Cell': lambda h, l, w, c: 0.08 * l, 'Glitch Distance': lambda h, l, w, c: 0.12 * l,
                          'Glitch Color': 0.25},
                   linear=('Glitch Step',), glitch_mat=True),
    'SLICE': dict(keys={'Slice': [(0.04, 0.0), (0.22, 1.0), (0.6, 1.0), (0.84, 0.0)],
                        'Glitch Step': [(0.0, 0.0), (1.0, 22.0)]},
                  fixed={'Slice Height': lambda h, l, w, c: h / 14.0, 'Slice Distance': lambda h, l, w, c: 0.24 * l,
                         'Glitch Color': 0.2},
                  linear=('Glitch Step',), glitch_mat=True),
    # round 5: random motions. 'timed' inputs run like a clock: units per second of clip
    'POPCORN': dict(keys={'Popcorn': [(0.0, 0.0), (0.12, 0.06), (0.4, 0.3), (0.6, 0.85), (0.8, 0.85), (0.94, 0.0)]},
                    fixed={'Pop Height': lambda h, l, w, c: 0.55 * h, 'Pop Rate': 0.9}, timed={'Pop Time': 1.0}),
    'SWARM': dict(keys={'Swarm': [(0.05, 0.0), (0.36, 1.0), (0.64, 1.0), (0.95, 0.0)]},
                  fixed={'Swarm Radius': lambda h, l, w, c: 0.7 * l, 'Swarm Height': lambda h, l, w, c: 1.3 * h},
                  timed={'Swarm Time': 1.0}),
    'SCRAMBLE': dict(keys={'Scramble': [(0.05, 0.0), (0.38, 1.0), (0.6, 1.0), (0.94, 0.0)]},
                     fixed={'Scramble Lift': lambda h, l, w, c: 0.35 * h}),
    'CHAOS': dict(keys={'Chaos': [(0.05, 0.0), (0.42, 1.0), (0.6, 1.0), (0.95, 0.0)]},
                  fixed={'Chaos Distance': lambda h, l, w, c: 0.32 * l, 'Chaos Scale': lambda h, l, w, c: 1.6 / max(l, 0.1)},
                  timed={'Chaos Time': 0.3}),
    'CHUNKS': dict(keys={'Chunks': [(0.05, 0.0), (0.4, 1.0), (0.6, 1.0), (0.95, 0.0)]},
                   fixed={'Chunk Size': lambda h, l, w, c: 0.16 * l, 'Chunk Distance': lambda h, l, w, c: 0.45 * l,
                          'Chunk Spin': 4.0}),
    'JITTER': dict(keys={'Jitter': [(0.05, 0.0), (0.25, 0.6), (0.75, 0.6), (0.95, 0.0)]}, timed={'Jitter Step': 8.0}),
    'RAIN': dict(keys={'Rain': [(0.0, 1.0), (0.78, 0.0)]}, fixed={'Rain Height': lambda h, l, w, c: 2.5 * h}),
}


def ball_points(objs, spacing=0.05, seed=3, max_faces=4000000, name='KIN_BallAction'):
    """Freeze the ball grid of objs into a mesh of loose vertices (attributes kin_mi / kin_part / kin_pc) and return
    it with the machine's material list."""
    import numpy as np
    proxy = joined_mesh(objs, name + '_Src', max_faces)
    mats = list(proxy.data.materials)
    g = ball_points_group(name + '_Points')
    mod = proxy.modifiers.new('KIN_BallPoints', 'NODES')
    mod.node_group = g
    set_input(mod, 'Spacing', spacing)
    set_input(mod, 'Seed', seed)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    ev = proxy.evaluated_get(dg)
    em = ev.to_mesh()
    n = len(em.vertices)
    co = np.empty(n * 3, dtype=np.float32)
    em.vertices.foreach_get('co', co)
    data = {}
    for attr, kind, width in (('kin_mi', 'INT', 1), ('kin_part', 'INT', 1), ('kin_pc', 'FLOAT_VECTOR', 3)):
        a = em.attributes.get(attr)
        arr = np.zeros(n * width, dtype=np.int32 if kind == 'INT' else np.float32)
        if a is not None:
            a.data.foreach_get('value' if kind == 'INT' else 'vector', arr)
        data[attr] = (kind, arr)
    ev.to_mesh_clear()
    me = bpy.data.meshes.new(name)
    me.vertices.add(n)
    me.vertices.foreach_set('co', co)
    for attr, (kind, arr) in data.items():
        a = me.attributes.new(attr, kind, 'POINT')
        a.data.foreach_set('value' if kind == 'INT' else 'vector', arr)
    me.update()
    src_me = proxy.data
    bpy.data.objects.remove(proxy, do_unlink=True)
    if src_me.users == 0:
        bpy.data.meshes.remove(src_me)
    bpy.data.node_groups.remove(g)
    return me, mats


def ball_action(objs, mode='DROP', spacing=None, f0=1, f1=90, forward=(1.0, 0.0, 0.0), max_faces=4000000,
                subdivisions=2, seed=3, hide_source=True, name='KIN_BallAction', overrides=None, keys=None, fps=24):
    """The objects as a grid of balls in their own materials, animated by `mode` over f0..f1:
    DROP, TWIST, BURST, SWELL (round 3); MICRO (tiny balls with gaps), SPIRAL (corkscrew funnel that unwinds), WRING
    (wrung round its length like a towel), BLACKHOLE (unpacks out of a point it was sucked into), STRETCH (pulled out
    into streaks, snaps back), WAVE (a wave runs along it), EXPLODE (exploded view, part by part), GLITCH (blocks jump
    in steps and flash), SLICE (horizontal slices shear); round 5, random motions: POPCORN (balls pop out at random
    moments), SWARM (leaves as a flock circling it, comes back), SCRAMBLE (balls swap places: the colours shuffle),
    CHAOS (carried off by a drifting noise current), CHUNKS (random chunks break off and tumble), JITTER (random
    hops), RAIN (rains into place in random order); 'Stretch Random' makes STRETCH random. Longer clips work: timed
    inputs (Pop / Swarm / Chaos Time, Jitter Step) run per second. overrides: {input: value} on top of the mode; keys:
    {input: [(frame fraction, value), ...]} replaces / adds keyed inputs. The ball grid is scattered once and frozen
    into the ball object's mesh (fast to play back); the originals are hidden (remove_ball_action shows them
    again). Returns the ball object."""
    spec = BALL_MODES[mode]
    sp = spacing if spacing is not None else spec.get('spacing', 0.05)
    me, mats = ball_points(objs, sp, seed, max_faces, name)
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    g = ball_motion_group(obj.name, materials=mats)
    mod = obj.modifiers.new('KIN_BallAction', 'NODES')
    mod.node_group = g
    mn, mx = _bbox(objs)
    ctr = (mn + mx) / 2
    fw = Vector(forward).normalized()
    sd = Vector((-fw.y, fw.x, 0.0))
    ext = mx - mn
    length = abs(ext.dot(fw)) or ext.x
    width = abs(ext.dot(sd)) or ext.y
    h = ext.z
    vals = {'Spacing': sp, 'Subdivisions': subdivisions, 'Center': tuple(ctr), 'Seed': seed,
            'Grow Axis': tuple(forward), 'Twist Height': h, 'Fall Height': h * 2.2}
    for k, v in spec.get('fixed', {}).items():
        vals[k] = v(h, length, width, tuple(ctr)) if callable(v) else v
    for k, v in spec.get('frame', {}).items():
        a, b, c = v(h, length, width)
        vals[k] = tuple(fw * a + sd * b + Vector((0.0, 0.0, c)))
    vals['Glitch Material'] = glitch_material()
    vals.update(overrides or {})
    for k, v in vals.items():
        set_input(mod, k, v)
    allkeys = dict(spec['keys'])
    for k, fn in spec.get('scaled', {}).items():
        if k in allkeys and not (keys and k in keys):
            amp = fn(h, length, width, tuple(ctr))
            allkeys[k] = [(t, v * amp) for t, v in allkeys[k]]
    secs = (f1 - f0) / float(fps)
    for k, rate in spec.get('timed', {}).items():
        allkeys.setdefault(k, [(0.0, 0.0), (1.0, rate * secs)])
    allkeys.update(keys or {})
    for k, pairs in allkeys.items():
        interp = ('LINEAR' if k in spec.get('linear', ()) or k in spec.get('timed', {}) or k.endswith(' Time')
                  or k.endswith(' Step') or k == 'Wave Phase' else 'BEZIER')
        key_input(obj, mod, k, [(f0 + round(t * (f1 - f0)), v) for t, v in pairs], interp=interp)
    hidden = []
    if hide_source:
        for o in objs:
            if o.type in {'MESH', 'CURVE', 'FONT', 'SURFACE'} and not o.hide_render:
                o.hide_render = True
                o.hide_viewport = True
                hidden.append(o.name)
    obj['kin_ball_hidden'] = hidden
    obj['kin_ball_mode'] = mode
    obj['kin_ball_count'] = len(me.vertices)
    return obj


def remove_ball_action(proxy):
    for n in proxy.get('kin_ball_hidden', []):
        o = bpy.data.objects.get(n)
        if o is not None:
            o.hide_render = False
            o.hide_viewport = False
    me = proxy.data
    grp = None
    for m in proxy.modifiers:
        if m.type == 'NODES':
            grp = m.node_group
    bpy.data.objects.remove(proxy, do_unlink=True)
    if me.users == 0:
        bpy.data.meshes.remove(me)
    if grp is not None and grp.users == 0:
        bpy.data.node_groups.remove(grp)


# ---------------------------------------------------------------------------- ball wind (round 6)
def _named(gb, name, typ='FLOAT'):
    na = gb.node('GeometryNodeInputNamedAttribute', data_type=typ)
    gb.set(gb.s(na, 'Name'), name)
    return gb.o(na, 'Attribute', {'FLOAT': 'VALUE', 'FLOAT_VECTOR': 'VECTOR', 'INT': 'INT'}[typ])


def _store(gb, geo, name, val, typ='FLOAT_VECTOR', sel=None):
    st = gb.node('GeometryNodeStoreNamedAttribute', data_type=typ, domain='POINT')
    gb.set(gb.s(st, 'Geometry'), geo)
    if sel is not None:
        gb.set(gb.s(st, 'Selection'), sel)
    gb.set(gb.s(st, 'Name'), name)
    gb.set(gb.s(st, 'Value', typ={'FLOAT': 'VALUE', 'FLOAT_VECTOR': 'VECTOR', 'INT': 'INT'}[typ]), val)
    return gb.o(st)


def _balls_out(gb, pts, size, subdiv, materials):
    """Instance a ball on every point (size = diameter field), realise, give each its part's material (kin_mi)."""
    ico = gb.n('GeometryNodeMeshIcoSphere', {'Radius': 0.5, 'Subdivisions': subdiv})
    inst = gb.n('GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': gb.o(ico, 'Mesh'),
                                                 'Scale': gb.comb(size, size, size)})
    geo = gb.o(gb.n('GeometryNodeRealizeInstances', {'Geometry': gb.o(inst)}))
    mi_f = _named(gb, 'kin_mi', 'INT')
    for i, mat in enumerate(materials or []):
        if mat is None:
            continue
        cmp = gb.node('FunctionNodeCompare', data_type='INT', operation='EQUAL')
        gb.set(gb.s(cmp, 'A', typ='INT'), mi_f)
        gb.set(gb.s(cmp, 'B', typ='INT'), i)
        sm = gb.node('GeometryNodeSetMaterial')
        gb.set(gb.s(sm, 'Geometry'), geo)
        gb.set(gb.s(sm, 'Selection'), gb.o(cmp))
        gb.s(sm, 'Material').default_value = mat
        geo = gb.o(sm)
    return gb.o(gb.n('GeometryNodeSetShadeSmooth', {'Mesh': geo, 'Shade Smooth': True}))


def ball_wind_group(name='KIN_BallWind', materials=None):
    """Ball Action in the wind (round 6): a real simulation on the frozen ball grid (a Simulation Zone, so it plays
    from the first frame). A wind front sweeps across the machine along Front Direction; as it reaches a ball the
    wind starts to push it while a spring still holds it to its place (the machine distorts, streams and shivers), and
    after its own Hold time the ball lets go and gravity takes it: it is carried off by the wind and its turbulence,
    falls, bounces and slides to rest on the floor. Wind = Direction x Speed (gusting, stronger with height by Shear,
    with Lift) + a drifting turbulence field + an optional whirlwind (Vortex) round Vortex Center. Times in seconds of
    scene time."""
    g, gb, gi, go = gn_tree(name, [
        ('Spacing', 'NodeSocketFloat', 0.05, 0.005, 1.0), ('Ball Size', 'NodeSocketFloat', 1.0, 0.0, 2.0),
        ('Subdivisions', 'NodeSocketInt', 2, 1, 4), ('Seed', 'NodeSocketInt', 3, 0, 100000),
        ('Start', 'NodeSocketFloat', 1.0, -1000.0, 10000.0), ('End', 'NodeSocketFloat', 1000.0, -1000.0, 10000.0),
        ('Front Direction', 'NodeSocketVector', (1.0, 0.0, 0.0)), ('Front Speed', 'NodeSocketFloat', 3.0, 0.01, 1000.0),
        ('Front Spread', 'NodeSocketFloat', 0.5, 0.0, 100.0),
        ('Direction', 'NodeSocketVector', (1.0, 0.0, 0.0)), ('Speed', 'NodeSocketFloat', 5.0, 0.0, 200.0),
        ('Lift', 'NodeSocketFloat', 0.5, -50.0, 50.0), ('Gust', 'NodeSocketFloat', 0.3, 0.0, 1.0),
        ('Gust Period', 'NodeSocketFloat', 1.6, 0.05, 100.0), ('Shear', 'NodeSocketFloat', 0.0, 0.0, 1.0),
        ('Turbulence', 'NodeSocketFloat', 2.0, 0.0, 200.0), ('Turb Scale', 'NodeSocketFloat', 0.6, 0.0, 100.0),
        ('Turb Speed', 'NodeSocketFloat', 0.5, 0.0, 100.0),
        ('Vortex', 'NodeSocketFloat', 0.0, 0.0, 1.0), ('Vortex Center', 'NodeSocketVector', (0.0, 0.0, 0.0)),
        ('Vortex Radius', 'NodeSocketFloat', 1.5, 0.01, 100.0), ('Vortex Spin', 'NodeSocketFloat', 6.0, -200.0, 200.0),
        ('Vortex Lift', 'NodeSocketFloat', 4.0, -100.0, 100.0), ('Vortex Pull', 'NodeSocketFloat', 0.35, -10.0, 10.0),
        ('Hold', 'NodeSocketFloat', 0.8, 0.0, 100.0), ('Hold Spread', 'NodeSocketFloat', 1.0, 0.0, 100.0),
        ('Hold Height', 'NodeSocketFloat', 0.0, -1.0, 1.0), ('Stiffness', 'NodeSocketFloat', 40.0, 0.0, 10000.0),
        ('Damping', 'NodeSocketFloat', 5.0, 0.0, 1000.0), ('Drag', 'NodeSocketFloat', 1.5, 0.0, 100.0),
        ('Gravity', 'NodeSocketFloat', 9.81, 0.0, 100.0), ('Bounce', 'NodeSocketFloat', 0.3, 0.0, 1.0),
        ('Friction', 'NodeSocketFloat', 0.25, 0.0, 1.0), ('Ground Wind', 'NodeSocketFloat', 0.25, 0.0, 1.0),
        ('Max Speed', 'NodeSocketFloat', 25.0, 0.0, 1000.0), ('Floor Z', 'NodeSocketFloat', 0.0, -1000.0, 1000.0),
    ])
    g['kin_v'] = 2
    I = lambda k: gb.o(gi, k)  # noqa: E731
    src = I('Geometry')
    pos = gb.o(gb.node('GeometryNodeInputPosition'))
    idx = gb.o(gb.node('GeometryNodeInputIndex'))
    # static frame of the rest grid (outside the zone: the input points never change)
    bb = gb.n('GeometryNodeBoundBox', {'Geometry': src})
    mn, mx = gb.o(bb, 'Min'), gb.o(bb, 'Max')
    ctr = gb.vm('SCALE', gb.vm('ADD', mn, mx), scale=0.5)
    half = gb.vm('LENGTH', gb.vm('SCALE', gb.vm('SUBTRACT', mx, mn), scale=0.5))
    _, _, zmin = gb.sep(mn)
    _, _, zmax = gb.sep(mx)
    rad = gb.math('MULTIPLY', gb.math('MULTIPLY', I('Spacing'), I('Ball Size')), 0.5)
    # a ball that has let go rests ON the floor (Floor Z + its radius). (Round-6 test: the lowest resting ball was
    # the floor, but the grid snaps half a spacing down, so the fallen balls sank out of sight under the stage.)
    floor = gb.math('ADD', I('Floor Z'), rad)
    # rest position and a still start
    geo = _store(gb, src, 'kin_rest', pos)
    geo = _store(gb, geo, 'kin_v', (0.0, 0.0, 0.0))
    sin = gb.node('GeometryNodeSimulationInput')
    sout = gb.node('GeometryNodeSimulationOutput')
    sin.pair_with_output(sout)
    gb.set(gb.s(sin, 'Geometry'), geo)
    st = gb.s(sin, 'Geometry', out=True)
    dt = gb.s(sin, 'Delta Time', out=True)
    t = gb.o(gb.node('GeometryNodeInputSceneTime'), 'Seconds')
    rest = _named(gb, 'kin_rest', 'FLOAT_VECTOR')
    v = _named(gb, 'kin_v', 'FLOAT_VECTOR')
    r1 = gb.rnd('FLOAT', 0.0, 1.0, I('Seed'), idx)
    r2 = gb.rnd('FLOAT', 0.0, 1.0, gb.math('ADD', I('Seed'), 7), idx)
    _, _, rz = gb.sep(rest)
    hn = gb.mapr(rz, zmin, zmax, 0.0, 1.0)
    # when the front reaches this ball, and when it lets go
    fd = gb.vm('NORMALIZE', I('Front Direction'))
    # distance the front has to travel to reach this ball, from the first ball it meets (the box's extent along the
    # front direction, not its half diagonal: round-6 test, a front from the top started 3 s late)
    half_fd = gb.math('MULTIPLY', gb.vm('DOT_PRODUCT', gb.vm('ABSOLUTE', fd), gb.vm('SUBTRACT', mx, mn)), 0.5)
    u = gb.math('ADD', gb.vm('DOT_PRODUCT', gb.vm('SUBTRACT', rest, ctr), fd), half_fd)
    t_hit = gb.math('ADD', gb.math('ADD', I('Start'), gb.math('DIVIDE', u, I('Front Speed'))),
                    gb.math('MULTIPLY', r1, I('Front Spread')))
    hold_k = gb.math('ADD', 1.0, gb.math('MULTIPLY', I('Hold Height'), gb.math('SUBTRACT', 0.5, hn)))
    hold = gb.math('MULTIPLY', gb.math('ADD', I('Hold'), gb.math('MULTIPLY', r2, I('Hold Spread'))),
                   gb.math('MAXIMUM', hold_k, 0.05))
    t_rel = gb.math('ADD', t_hit, hold)
    since = gb.math('SUBTRACT', t, t_hit)
    hit = gb.mapr(since, 0.0, 0.35, 0.0, 1.0, 'SMOOTHSTEP')
    free = gb.math('GREATER_THAN', t, t_rel)
    # the wind field at the ball's position now
    D = gb.vm('NORMALIZE', I('Direction'))
    gust = gb.math('ADD', 1.0, gb.math('MULTIPLY', I('Gust'),
                                       gb.math('SINE', gb.math('MULTIPLY', gb.math('DIVIDE', t, I('Gust Period')), 6.283185))))
    _, _, pz = gb.sep(pos)
    shear = gb.math('ADD', gb.math('SUBTRACT', 1.0, I('Shear')),
                    gb.math('MULTIPLY', I('Shear'), gb.math('MULTIPLY', gb.mapr(pz, zmin, zmax, 0.0, 1.0), 2.0)))
    fade = gb.mapr(t, I('End'), gb.math('ADD', I('End'), 1.2), 1.0, 0.0, 'SMOOTHSTEP')
    base = gb.vm('ADD', gb.vm('SCALE', D, scale=gb.math('MULTIPLY', gb.math('MULTIPLY', I('Speed'), gust), shear)),
                 gb.comb(0.0, 0.0, I('Lift')))
    tn = gb.n('ShaderNodeTexNoise', {'Vector': gb.vm('SCALE', pos, scale=I('Turb Scale')),
                                     'W': gb.math('MULTIPLY', t, I('Turb Speed')), 'Scale': 1.0, 'Detail': 2.0,
                                     'Roughness': 0.5}, noise_dimensions='4D')
    turb = gb.vm('SCALE', gb.vm('SUBTRACT', gb.o(tn, 'Color'), (0.5, 0.5, 0.5)), scale=gb.math('MULTIPLY', I('Turbulence'), 2.5))
    # whirlwind: spin round the vertical axis through Vortex Center, drawn in, lifted, strongest inside the radius
    vc = I('Vortex Center')
    dx, dy, _ = gb.sep(gb.vm('SUBTRACT', pos, vc))
    rr = gb.vm('LENGTH', gb.comb(dx, dy, 0.0))
    fall_v = gb.mapr(rr, gb.math('MULTIPLY', I('Vortex Radius'), 0.6), gb.math('MULTIPLY', I('Vortex Radius'), 2.2), 1.0, 0.15)
    inn = gb.vm('NORMALIZE', gb.comb(gb.math('MULTIPLY', dx, -1.0), gb.math('MULTIPLY', dy, -1.0), 0.0))
    tang = gb.vm('NORMALIZE', gb.comb(gb.math('MULTIPLY', dy, -1.0), dx, 0.0))
    vort = gb.vm('ADD', gb.vm('ADD', gb.vm('SCALE', tang, scale=I('Vortex Spin')),
                              gb.vm('SCALE', inn, scale=gb.math('MULTIPLY', I('Vortex Spin'), I('Vortex Pull')))),
                 gb.comb(0.0, 0.0, I('Vortex Lift')))
    vort = gb.vm('SCALE', vort, scale=gb.math('MULTIPLY', fall_v, I('Vortex')))
    W = gb.vm('SCALE', gb.vm('ADD', gb.vm('ADD', base, turb), vort), scale=gb.math('MULTIPLY', hit, fade))
    # on the floor the wind only slides a ball a little
    onf = gb.math('LESS_THAN', pz, gb.math('ADD', floor, 0.002))
    wk = gb.math('SUBTRACT', 1.0, gb.math('MULTIPLY', onf, gb.math('SUBTRACT', 1.0, I('Ground Wind'))))
    held = gb.math('SUBTRACT', 1.0, free)
    spring = gb.vm('SUBTRACT', gb.vm('SCALE', gb.vm('SUBTRACT', rest, pos), scale=I('Stiffness')),
                   gb.vm('SCALE', v, scale=I('Damping')))
    acc = gb.vm('ADD', gb.vm('SCALE', spring, scale=held),
                gb.vm('SCALE', gb.vm('SUBTRACT', W, v), scale=gb.math('MULTIPLY', I('Drag'), wk)))
    acc = gb.vm('ADD', acc, gb.comb(0.0, 0.0, gb.math('MULTIPLY', gb.math('MULTIPLY', I('Gravity'), free), -1.0)))
    vn = gb.vm('ADD', v, gb.vm('SCALE', acc, scale=dt))
    vlen = gb.vm('LENGTH', vn)
    vn = gb.vm('SCALE', vn, scale=gb.math('DIVIDE', gb.math('MINIMUM', vlen, I('Max Speed')), gb.math('MAXIMUM', vlen, 1e-6)))
    s1 = _store(gb, st, 'kin_v', vn)
    vnew = _named(gb, 'kin_v', 'FLOAT_VECTOR')
    s2 = gb.o(gb.n('GeometryNodeSetPosition', {'Geometry': s1, 'Offset': gb.vm('SCALE', vnew, scale=dt)}))
    # the floor: bounce (lose Bounce of the fall), slide with Friction
    _, _, pz2 = gb.sep(gb.o(gb.node('GeometryNodeInputPosition')))
    below = gb.math('MULTIPLY', gb.math('LESS_THAN', pz2, floor), free)
    vx, vy, vz = gb.sep(_named(gb, 'kin_v', 'FLOAT_VECTOR'))
    keep = gb.math('SUBTRACT', 1.0, I('Friction'))
    vb = gb.comb(gb.math('MULTIPLY', vx, keep), gb.math('MULTIPLY', vy, keep),
                 gb.math('MULTIPLY', gb.math('MULTIPLY', gb.math('ABSOLUTE', vz), I('Bounce')),
                         gb.math('GREATER_THAN', gb.math('ABSOLUTE', vz), 0.4)))
    s3 = _store(gb, s2, 'kin_v', vb, sel=below)
    px_, py_, _ = gb.sep(gb.o(gb.node('GeometryNodeInputPosition')))
    s4 = gb.o(gb.n('GeometryNodeSetPosition', {'Geometry': s3, 'Selection': below, 'Position': gb.comb(px_, py_, floor)}))
    gb.set(gb.s(sout, 'Geometry'), s4)
    out_pts = gb.s(sout, 'Geometry', out=True)
    size = gb.math('MULTIPLY', I('Spacing'), I('Ball Size'))
    gb.set(gb.s(go, 'Geometry'), _balls_out(gb, out_pts, size, I('Subdivisions'), materials))
    return g


# wind presets: inputs as numbers or callables of (h, l, w, c) = machine height, length, width, centre; 'frame'
# entries are (a, b, c) = a x forward + b x side + c x up (normalised where they are directions); 'cross' = seconds for
# the wind front to cross the subject (sets Front Speed from the subject's size)
BALL_WIND = {
    'GUST': dict(cross=1.8, fixed={'Start': 1.2, 'Front Speed': 0.9, 'Front Spread': 1.5, 'Speed': 5.0, 'Lift': 0.9, 'Gust': 0.35,
                        'Gust Period': 1.7, 'Turbulence': 3.0, 'Turb Scale': lambda h, l, w, c: 1.4 / l,
                        'Turb Speed': 0.6, 'Hold': 1.0, 'Hold Spread': 3.5, 'Stiffness': 40.0, 'Damping': 4.0,
                        'Drag': 1.2, 'Bounce': 0.3, 'Friction': 0.12, 'Ground Wind': 0.2, 'End': 10.0},
                 frame={'Direction': (0.25, 1.0, 0.0), 'Front Direction': (0.25, 1.0, 0.0)}),
    'TAFFY_WIND': dict(cross=3.3, fixed={'Start': 0.6, 'Front Speed': 0.8, 'Front Spread': 1.4, 'Speed': 3.2, 'Lift': 1.0,
                              'Gust': 0.45, 'Gust Period': 2.3, 'Turbulence': 5.0,
                              'Turb Scale': lambda h, l, w, c: 1.8 / l, 'Turb Speed': 0.45, 'Hold': 2.0,
                              'Hold Spread': 4.0, 'Stiffness': 14.0, 'Damping': 2.2, 'Drag': 1.2, 'Bounce': 0.3,
                              'Friction': 0.12, 'Ground Wind': 0.2, 'End': 10.0},
                       frame={'Direction': (-0.6, 0.6, 0.0), 'Front Direction': (-0.6, 0.6, 0.0)}),
    'WHIRL': dict(cross=2.9, fixed={'Start': 0.8, 'Front Speed': 0.5, 'Front Spread': 0.8, 'Speed': 0.0, 'Lift': 0.0,
                         'Turbulence': 1.6, 'Turb Scale': lambda h, l, w, c: 1.2 / l, 'Turb Speed': 0.7,
                         'Vortex': 1.0, 'Vortex Center': lambda h, l, w, c: c,
                         'Vortex Radius': lambda h, l, w, c: 0.45 * l, 'Vortex Spin': 5.5, 'Vortex Lift': 5.5,
                         'Vortex Pull': 0.4, 'Hold': 0.5, 'Hold Spread': 1.5, 'Stiffness': 35.0, 'Damping': 4.0,
                         'Drag': 2.6, 'Bounce': 0.35, 'Friction': 0.15, 'Ground Wind': 0.1, 'End': 7.6},
                  frame={'Front Direction': (0.0, 0.0, -1.0)}),
    'BREEZE': dict(cross=5.2, fixed={'Start': 0.3, 'Front Speed': 0.28, 'Front Spread': 1.2, 'Speed': 1.6, 'Lift': 0.6,
                          'Gust': 0.5, 'Gust Period': 2.8, 'Turbulence': 3.2, 'Turb Scale': lambda h, l, w, c: 2.2 / l,
                          'Turb Speed': 0.8, 'Hold': 1.0, 'Hold Spread': 2.4, 'Stiffness': 22.0, 'Damping': 2.5,
                          'Drag': 3.0, 'Bounce': 0.2, 'Friction': 0.15, 'Ground Wind': 0.15, 'End': 10.5},
                   frame={'Direction': (1.0, 0.3, 0.0), 'Front Direction': (0.0, 0.0, -1.0)}),
    'SHEAR': dict(cross=2.45, fixed={'Start': 1.0, 'Front Speed': 1.2, 'Front Spread': 0.8, 'Speed': 5.0, 'Lift': 0.3, 'Gust': 0.3,
                         'Gust Period': 1.4, 'Shear': 1.0, 'Turbulence': 2.2, 'Turb Scale': lambda h, l, w, c: 1.5 / l,
                         'Turb Speed': 0.6, 'Hold': 1.5, 'Hold Spread': 3.0, 'Hold Height': 1.2, 'Stiffness': 30.0,
                         'Damping': 3.5, 'Drag': 1.2, 'Bounce': 0.3, 'Friction': 0.12, 'Ground Wind': 0.2, 'End': 10.0},
                  frame={'Direction': (1.0, -0.35, 0.0), 'Front Direction': (1.0, -0.35, 0.0)}),
}


def ball_wind(objs, preset='GUST', spacing=0.05, f0=1, f1=270, forward=(1.0, 0.0, 0.0), max_faces=4000000,
              subdivisions=2, seed=3, hide_source=True, name='KIN_BallWind', overrides=None, fps=24):
    """The objects as a grid of balls that the wind takes apart (round 6): GUST (a gust sweeps across, tears the balls
    off front to back, they tumble and fall downwind), TAFFY_WIND (soft hold, strong turbulence: the machine streams
    into fraying taffy before it lets go and falls), WHIRL (a whirlwind lifts them into a spinning column, dies, they
    rain down in a ring), BREEZE (a turbulent breeze shimmers the machine, peels it from the top down, the balls
    drift down slowly), SHEAR (stronger with height: the top streams away first). A Simulation Zone: plays from f0,
    does not loop. Returns the ball object."""
    spec = BALL_WIND[preset]
    me, mats = ball_points(objs, spacing, seed, max_faces, name)
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    g = ball_wind_group(obj.name, materials=mats)
    mod = obj.modifiers.new('KIN_BallWind', 'NODES')
    mod.node_group = g
    mn, mx = _bbox(objs)
    ctr = (mn + mx) / 2
    fw = Vector(forward).normalized()
    sd = Vector((-fw.y, fw.x, 0.0))
    ext = mx - mn
    length = abs(ext.dot(fw)) or ext.x
    width = abs(ext.dot(sd)) or ext.y
    h = ext.z
    t0 = f0 / float(fps)
    vals = {'Spacing': spacing, 'Subdivisions': subdivisions, 'Seed': seed}
    for k, v in spec.get('fixed', {}).items():
        v = v(h, length, width, tuple(ctr)) if callable(v) else v
        if k in ('Start', 'End'):
            v = t0 + v
        vals[k] = v
    for k, (a, b, c) in spec.get('frame', {}).items():
        vec = fw * a + sd * b + Vector((0.0, 0.0, c))
        vals[k] = tuple(vec.normalized()) if vec.length else (1.0, 0.0, 0.0)
    cross = spec.get('cross')
    if cross and 'Front Speed' not in (overrides or {}):
        # the front crosses any subject in the preset's time (tuned on the SCL1000): on a long machine like the E400
        # a fixed speed left its far end standing when the clip ended
        fdv = Vector(vals.get('Front Direction', (1.0, 0.0, 0.0)))
        span = abs(fdv.x) * ext.x + abs(fdv.y) * ext.y + abs(fdv.z) * ext.z
        vals['Front Speed'] = max(0.05, span / cross)
    for k, v in (overrides or {}).items():
        vals[k] = (t0 + v) if k in ('Start', 'End') else v
    for k, v in vals.items():
        set_input(mod, k, v)
    sc = bpy.context.scene
    core.set_frames(sc, f0)
    hidden = []
    if hide_source:
        for o in objs:
            if o.type in {'MESH', 'CURVE', 'FONT', 'SURFACE'} and not o.hide_render:
                o.hide_render = True
                o.hide_viewport = True
                hidden.append(o.name)
    obj['kin_ball_hidden'] = hidden
    obj['kin_ball_mode'] = 'WIND_' + preset
    obj['kin_ball_count'] = len(me.vertices)
    return obj


# ---------------------------------------------------------------------------- fireflies
def firefly_group(name='KIN_Fireflies'):
    g, gb, gi, go = gn_tree(name, [
        ('Count', 'NodeSocketInt', 220, 1, 100000), ('Box Min', 'NodeSocketVector', (-4.0, -3.0, 0.15)),
        ('Box Max', 'NodeSocketVector', (4.0, 3.0, 2.4)), ('Low Bias', 'NodeSocketFloat', 1.7, 0.2, 5.0),
        ('Wander', 'NodeSocketFloat', 0.7, 0.0, 10.0), ('Speed', 'NodeSocketFloat', 0.22, 0.0, 10.0),
        ('Size', 'NodeSocketFloat', 0.016, 0.0005, 1.0), ('Blink Rate', 'NodeSocketFloat', 0.55, 0.0, 10.0),
        ('On Fraction', 'NodeSocketFloat', 0.8, 0.0, 1.0), ('Drift', 'NodeSocketVector', (0.0, 0.0, 0.0)),
        ('Seed', 'NodeSocketInt', 7, 0, 100000), ('Material', 'NodeSocketMaterial', None),
    ])
    I = lambda k: gb.o(gi, k)  # noqa: E731
    idx = gb.o(gb.node('GeometryNodeInputIndex'))
    rx, ry, rz = gb.sep(gb.rnd('FLOAT_VECTOR', (0.0, 0.0, 0.0), (1.0, 1.0, 1.0), I('Seed'), idx))
    mnx, mny, mnz = gb.sep(I('Box Min'))
    mxx, mxy, mxz = gb.sep(I('Box Max'))
    lerp = lambda a, b, t: gb.math('ADD', a, gb.math('MULTIPLY', gb.math('SUBTRACT', b, a), t))  # noqa: E731
    base = gb.comb(lerp(mnx, mxx, rx), lerp(mny, mxy, ry), lerp(mnz, mxz, gb.math('POWER', rz, I('Low Bias'))))
    pts = gb.n('GeometryNodePoints', {'Count': I('Count'), 'Position': base, 'Radius': 0.01})
    tm = gb.o(gb.node('GeometryNodeInputSceneTime'), 'Seconds')
    ph = gb.rnd('FLOAT', 0.0, 1.0, gb.math('ADD', I('Seed'), 5), idx)
    nz = gb.node('ShaderNodeTexNoise', noise_dimensions='4D')
    gb.set(gb.s(nz, 'Vector'), gb.vm('ADD', gb.vm('SCALE', base, scale=0.4), gb.comb(ph, gb.math('MULTIPLY', ph, 3.0), 0.0)))
    gb.set(gb.s(nz, 'W'), gb.math('MULTIPLY', tm, I('Speed')))
    gb.set(gb.s(nz, 'Scale'), 1.0)
    gb.set(gb.s(nz, 'Detail'), 1.5)
    off = gb.vm('SCALE', gb.vm('SUBTRACT', gb.s(nz, 'Color', out=True), (0.5, 0.5, 0.5)), scale=gb.math('MULTIPLY', I('Wander'), 2.2))
    off = gb.vm('ADD', off, gb.vm('SCALE', I('Drift'), scale=tm))
    moved = gb.n('GeometryNodeSetPosition', {'Geometry': gb.o(pts), 'Offset': off})
    rate = gb.math('MULTIPLY', I('Blink Rate'), gb.math('ADD', 0.6, gb.math('MULTIPLY', rx, 0.8)))
    s = gb.math('SINE', gb.math('MULTIPLY', 6.283185, gb.math('ADD', gb.math('MULTIPLY', tm, rate), ph)))
    b = gb.math('POWER', gb.math('MAXIMUM', s, 0.0), 2.0)
    on = gb.math('LESS_THAN', ry, I('On Fraction'))
    blink = gb.math('ADD', 0.02, gb.math('MULTIPLY', gb.math('MULTIPLY', b, on), 0.98))
    st = gb.node('GeometryNodeStoreNamedAttribute', data_type='FLOAT', domain='POINT')
    gb.set(gb.s(st, 'Geometry'), gb.o(moved))
    gb.set(gb.s(st, 'Name'), 'kin_blink')
    gb.set(gb.s(st, 'Value', typ='VALUE'), blink)
    ico = gb.n('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': 1})
    sc = gb.math('MULTIPLY', I('Size'), gb.math('ADD', 0.7, gb.math('MULTIPLY', blink, 0.5)))
    inst = gb.n('GeometryNodeInstanceOnPoints', {'Points': gb.o(st), 'Instance': gb.o(ico, 'Mesh'), 'Scale': gb.comb(sc, sc, sc)})
    real = gb.n('GeometryNodeRealizeInstances', {'Geometry': gb.o(inst)})
    # spheres made in geometry nodes carry no material slots, so the object's own material never reaches them
    # (they render plain grey): the glow material comes in through the Material input
    sm = gb.n('GeometryNodeSetMaterial', {'Geometry': gb.o(real), 'Material': I('Material')})
    gb.set(gb.s(go, 'Geometry'), gb.o(gb.n('GeometryNodeSetShadeSmooth', {'Mesh': gb.o(sm), 'Shade Smooth': True})))
    return g


def _fresh_material(name):
    m = bpy.data.materials.get(name)
    if m is not None:
        bpy.data.materials.remove(m)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    out.location = (900, 0)
    return m, NB(nt), out


def firefly_material(name='KIN_Firefly', color=(0.65, 1.0, 0.15), strength=45.0):
    """Glow only while lit: emission scaled by the blink; the sphere is see-through when it is off."""
    m, nb, out = _fresh_material(name)
    a = nb.node('ShaderNodeAttribute', attribute_type='GEOMETRY', attribute_name='kin_blink')
    em = nb.emission(color, nb.mul(a.outputs['Fac'], strength))
    # fully clear below a blink of 0.06 (a resting fly vanishes instead of showing as a dim, dithered speck)
    vis = nb.clamp01(nb.mul(nb.sub(a.outputs['Fac'], 0.06), 4.0))
    nb.links.new(nb.mixs(nb.transparent(), em, vis), out.inputs['Surface'])
    try:
        m.surface_render_method = 'BLENDED'  # EEVEE: smooth see-through instead of dither noise at low samples
    except Exception:
        pass
    return m


def fireflies(objs=None, box=None, count=220, wander=0.7, speed=0.22, size=0.016, rate=0.55, on=0.8, low=1.7,
              drift=(0.0, 0.0, 0.0), color=(0.65, 1.0, 0.15), strength=45.0, seed=7, margin=(1.6, 1.8, 0.9),
              name='KIN_Fireflies'):
    """Fireflies round `objs` (their bounding box grown by margin) or in box = (min, max) in world space."""
    if box is None:
        mn, mx = _bbox(objs or [])
        box = ((mn.x - margin[0], mn.y - margin[1], max(0.1, mn.z + 0.1)), (mx.x + margin[0], mx.y + margin[1], mx.z + margin[2]))
    me = bpy.data.meshes.new(name)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    mat = firefly_material(name + '_Mat', color, strength)
    me.materials.append(mat)
    mod = o.modifiers.new('Fireflies', 'NODES')
    g = bpy.data.node_groups.get('KIN_Fireflies')
    if g is None or 'Material' not in idents(g):
        g = firefly_group()
    mod.node_group = g
    for k, v in {'Count': int(count), 'Box Min': tuple(box[0]), 'Box Max': tuple(box[1]), 'Wander': wander, 'Speed': speed,
                 'Size': size, 'Blink Rate': rate, 'On Fraction': on, 'Low Bias': low, 'Drift': tuple(drift),
                 'Seed': int(seed), 'Material': mat}.items():
        set_input(mod, k, v)
    o.visible_shadow = False
    return o


# ---------------------------------------------------------------------------- glow shell
def glow_shell(objs, color=(1.0, 0.45, 0.08), strength=5.0, offset=0.035, max_faces=80000, power=2.2, name='KIN_GlowShell'):
    """A soft outer glow round the objects: a joined, smooth copy pushed out along its normals, glowing at its
    silhouette and clear where it faces the camera."""
    sh = joined_mesh(objs, name, max_faces)
    for p in sh.data.polygons:
        p.use_smooth = True
        p.material_index = 0
    d = sh.modifiers.new('KIN_Push', 'DISPLACE')
    d.strength = offset
    d.mid_level = 0.0
    m, nb, out = _fresh_material(name + '_Mat')
    lw = nb.layer_weight(0.5)
    edge = nb.pw(nb.one_minus(lw.outputs['Facing']), power)
    em = nb.emission(color, nb.mul(edge, strength))
    nb.links.new(nb.mixs(nb.transparent(), em, nb.clamp01(nb.mul(edge, 1.6))), out.inputs['Surface'])
    try:
        m.surface_render_method = 'BLENDED'
    except Exception:
        pass
    sh.data.materials.clear()
    sh.data.materials.append(m)
    sh.visible_shadow = False
    return sh
