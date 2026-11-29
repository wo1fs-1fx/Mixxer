"""
kinetic.gnfx - variants of Sanctus geometry-node effects, made by editing a COPY of the library node group
(the Sanctus original is never changed):

  voxelizer_variant  where the blocks fly in from (spread / top / side / below), build order (bottom-up, top-down,
                     front-to-back), block shape (cube, bevelled cube, sphere, tile, gem), tumble and size
  holo_variant       Holo Tool rays that come out of the mesh itself (along its normals) or from a projector inside
                     the machine, instead of converging on a point under the floor
  bugs_swarms        several small, loose swarms instead of one big sphere of bugs

Node names come from the probes of Sanctus-Library 3.3.3 (_work/probe/<stem>.json).
"""
import math

import bmesh
import bpy
from mathutils import Vector

from . import sanctus as S


def _copy(stem, suffix):
    src = S.load(stem)
    name = f'{src.name}.KIN_{suffix}'
    old = bpy.data.node_groups.get(name)
    if old is not None:
        bpy.data.node_groups.remove(old)
    g = src.copy()
    g.name = name
    g['sanctus'] = dict(id=S.entry(stem)['id'], preset=src.name)
    g['kin_variant'] = suffix
    return g


def _unlink(g, node, sock_name):
    s = node.inputs[sock_name]
    for l in list(s.links):
        g.links.remove(l)
    return s


def idents(g):
    return {it.name: it.identifier for it in g.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'INPUT'}


def set_input(mod, name, v):
    s = getattr(mod.properties.inputs, idents(mod.node_group)[name])
    if hasattr(v, '__len__') and hasattr(s.value, '__len__') and len(v) == 3 and len(s.value) == 4:
        v = (*v, 1.0)
    s.value = v


# ---------------------------------------------------------------------------- voxelizer
def _shape_object(kind, size):
    """Instance shape with the same footprint as the Sanctus voxel (size = its edge length)."""
    name = f'KIN_Voxel_{kind}'
    o = bpy.data.objects.get(name)
    if o is not None:
        return o
    bm = bmesh.new()
    r = size / 2
    if kind == 'sphere':
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=r * 1.05)
    elif kind == 'gem':
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r * 1.1)
    elif kind == 'tile':
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(size * 0.96, size * 0.96, size * 0.28), verts=bm.verts)
    else:
        bmesh.ops.create_cube(bm, size=size)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if kind in ('sphere',):
        for p in me.polygons:
            p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    return o


def voxelizer_variant(start='spread', order='up', shape='bevel', tumble=1.0, spin_only=False, drop=3.0, side=(4.0, 0.0),
                      suffix=None):
    """A copy of the Sanctus voxelizer.
    start  'spread' (library default: fanned out, falling from 4.5 m), 'top' (straight down from `drop` m above),
           'side' (flies in horizontally from offset side = (dx, dy) m), 'below' (rises through the floor)
    order  'up' (bottom first, library default), 'down' (top first), 'front' (along +X first), 'back'
    shape  'cube', 'bevel', 'sphere', 'tile', 'gem'
    tumble multiplier on the random rotation the blocks arrive with (0 = none); spin_only = spin round Z only."""
    g = _copy('voxelizer', suffix or f'{start}_{order}_{shape}')
    N = g.nodes
    vm8, vm9, vm12, vm13 = N['Vector Math.008'], N['Vector Math.009'], N['Vector Math.012'], N['Vector Math.013']
    if start == 'top':
        vm8.inputs[1].default_value = (1.0, 1.0, 1.0)
        vm9.inputs[1].default_value = (0.0, 0.0, drop)
        vm12.inputs[1].default_value = (1.0, 1.0, 1.0)
        vm13.inputs[1].default_value = (0.0, 0.0, drop * 0.12)
    elif start == 'side':
        vm8.inputs[1].default_value = (1.0, 1.0, 1.0)
        vm9.inputs[1].default_value = (side[0], side[1], 0.6)
        vm12.inputs[1].default_value = (1.0, 1.0, 1.0)
        vm13.inputs[1].default_value = (side[0] * 0.15, side[1] * 0.15, 0.25)
    elif start == 'below':
        vm8.inputs[1].default_value = (1.0, 1.0, 0.0)
        vm9.inputs[1].default_value = (0.0, 0.0, -0.8)
        vm12.inputs[1].default_value = (1.0, 1.0, 0.0)
        vm13.inputs[1].default_value = (0.0, 0.0, -0.05)
    # build order: which grid index the per-block delay counts along
    if order in ('front', 'back'):
        idx = N['Capture Attribute.001'].outputs['Value'] if 'Value' in N['Capture Attribute.001'].outputs else N['Capture Attribute.001'].outputs[1]
        count_line = N['Mesh Line.001']
    else:
        idx = N['Capture Attribute'].outputs['Value'] if 'Value' in N['Capture Attribute'].outputs else N['Capture Attribute'].outputs[1]
        count_line = N['Mesh Line']
    m15 = N['Math.015']
    ds = N['Domain Size']
    if order in ('down', 'front'):
        # reversed: count from the far end (N - 1 - index)
        cnt = N.new('GeometryNodeAttributeDomainSize')
        g.links.new(count_line.outputs[0], cnt.inputs[0])
        rev = N.new('ShaderNodeMath')
        rev.operation = 'SUBTRACT'
        g.links.new(cnt.outputs['Point Count'], rev.inputs[0])
        g.links.new(idx, rev.inputs[1])
        idx = rev.outputs[0]
    _unlink(g, m15, m15.inputs[0].name)
    g.links.new(idx, m15.inputs[0])
    if order in ('front', 'back'):
        for l in list(ds.inputs[0].links):
            g.links.remove(l)
        g.links.new(count_line.outputs[0], ds.inputs[0])
    # arrival rotation
    vm10, vm11 = N['Vector Math.010'], N['Vector Math.011']
    vm10.inputs['Scale'].default_value = 2.0 * tumble if not spin_only else 0.0
    vm11.inputs['Scale'].default_value = 5.0 * tumble if not spin_only else 3.0
    if spin_only:
        rv1 = N['Random Value.001']
        mins = [s for s in rv1.inputs if s.name == 'Min' and s.type == 'VECTOR']
        maxs = [s for s in rv1.inputs if s.name == 'Max' and s.type == 'VECTOR']
        if mins and maxs:
            mins[0].default_value = (0.0, 0.0, -math.pi)
            maxs[0].default_value = (0.0, 0.0, math.pi)
    # block shape
    if shape not in ('cube', 'bevel'):
        ref = N['Object Info'].inputs['Object'].default_value
        size = max(ref.dimensions) if ref is not None else 0.05
        obj = _shape_object(shape, size)
        for nm in ('Object Info', 'Object Info.001'):
            N[nm].inputs['Object'].default_value = obj
    g['kin_shape'] = shape
    return g


# ---------------------------------------------------------------------------- holo tool
def holo_variant(mode='normals', ray_length=0.35, taper_out=True, suffix=None):
    """A copy of the Sanctus Holo Tool.
    mode 'normals'  every ray leaves the mesh along its surface normal (rays come only from the applied mesh)
         'core'     rays converge on a projector inside the object (set the modifier's Projector Position to
                    -height of the core above the object origin, Projector Distance 0, Spread 1)"""
    g = _copy('holo_tool', suffix or f'rays_{mode}')
    N = g.nodes
    if mode == 'normals':
        g.links.new(N['Distribute Points on Faces'].outputs['Rotation'], N['Instance on Points'].inputs['Rotation'])
        N['Curve Line'].inputs['End'].default_value = (0.0, 0.0, ray_length)
        for nm in ('Set Position', 'Set Position.002', 'Set Position.001'):
            s = _unlink(g, N[nm], 'Selection')
            s.default_value = False
        if taper_out:
            mr = N['Map Range']
            mr.inputs['To Min'].default_value = 1.0
            mr.inputs['To Max'].default_value = 0.05
    else:
        s = _unlink(g, N['Set Position.002'], 'Selection')
        s.default_value = False
    return g


def recenter(obj, xy=True, z=False):
    """Move obj's origin to the centre of its bounding box footprint (keeps the mesh where it is)."""
    bb = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    mn = Vector((min(p.x for p in bb), min(p.y for p in bb), min(p.z for p in bb)))
    mx = Vector((max(p.x for p in bb), max(p.y for p in bb), max(p.z for p in bb)))
    c = (mn + mx) / 2
    t = Vector((c.x if xy else 0.0, c.y if xy else 0.0, c.z if z else 0.0))
    obj.data.transform(__import__('mathutils').Matrix.Translation(-t))
    obj.location = obj.location + t
    return mn, mx


# ---------------------------------------------------------------------------- bugs
def bugs_swarms(spots, count=60, size=0.014, distance=0.8, random_orbit=0.0, emission=40.0, color=None, seed=1,
                firefly=0.6, collection=None):
    """Several loose swarms of the Sanctus Bugs asset. spots: [(location, distance or None, count or None), ...].
    Each swarm is its own object (an empty mesh) so the swarms differ in size, density and timing."""
    grp = S.load('bugs')
    col = collection or bpy.context.scene.collection
    out = []
    for i, sp in enumerate(spots):
        loc, d, n = (list(sp) + [None, None])[:3]
        me = bpy.data.meshes.new(f'KIN_Swarm{i}')
        o = bpy.data.objects.new(f'KIN_Swarm{i}', me)
        col.objects.link(o)
        o.location = loc
        mod = o.modifiers.new('Bugs', 'NODES')
        mod.node_group = grp
        vals = {'Count': int(n or count), 'Distance': float(d or distance), 'Size': size, 'Random / Orbit': random_orbit,
                'Emission Strength': emission, 'Firefly Factor': firefly, 'Seed': seed + i * 7}
        if color is not None:
            vals['Emission Color'] = color
        for k, v in vals.items():
            try:
                set_input(mod, k, v)
            except Exception:
                pass
        out.append(o)
    return out
