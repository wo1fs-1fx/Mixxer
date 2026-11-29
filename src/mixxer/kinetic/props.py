"""
kinetic.props - simple procedural props for testing effects off the machines: an oil drum, a crate, a traffic cone,
a rock, a ball, a concrete block, CRT monitors, flat screens, a TV wall, a glass pane and a plain cube.
Every builder returns its objects; screens also return the screen surface (UV 0..1 over the picture).
"""
import math
import random

import bmesh
import bpy
from mathutils import Euler, Vector, noise

from . import materials as MT


def _coll(name='PROPS'):
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    return c


def _obj(name, bm, mat=None, loc=(0, 0, 0), rot=(0, 0, 0), smooth=True, coll=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    (coll or _coll()).objects.link(o)
    o.location = loc
    o.rotation_euler = rot
    if mat is not None:
        if isinstance(mat, (list, tuple)):
            for m in mat:
                me.materials.append(m)
        else:
            me.materials.append(mat)
    return o


def _bevel(o, width=0.01, segments=2):
    b = o.modifiers.new('Bevel', 'BEVEL')
    b.width = width
    b.segments = segments
    b.limit_method = 'ANGLE'
    return b


def _cyl(bm, r1, r2, depth, z0, segments=32, matidx=0):
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=segments, radius1=r1, radius2=r2, depth=depth)
    bmesh.ops.translate(bm, vec=(0, 0, z0 + depth / 2), verts=res['verts'])
    for f in {f for v in res['verts'] for f in v.link_faces}:
        f.material_index = matidx
    return res


# ---------------------------------------------------------------------------- everyday props
def drum(loc, radius=0.29, height=0.88, color=(0.55, 0.1, 0.02), name='Prop_Drum'):
    bm = bmesh.new()
    _cyl(bm, radius, radius, height, 0.0, 40)
    for z in (height * 0.33, height * 0.66):
        _cyl(bm, radius * 1.025, radius * 1.025, 0.025, z - 0.0125, 40)
    _cyl(bm, radius * 1.02, radius * 1.02, 0.03, height - 0.03, 40)
    o = _obj(name, bm, MT.simple(name + '_Paint', color, rough=0.42, metal=0.2, coat=0.3), loc)
    _bevel(o, 0.006)
    return o


def crate(loc, size=0.7, name='Prop_Crate'):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=size)
    bmesh.ops.translate(bm, vec=(0, 0, size / 2), verts=bm.verts)
    o = _obj(name, bm, MT.wood(name + '_Wood'), loc, rot=(0, 0, math.radians(18)), smooth=False)
    _bevel(o, 0.015)
    return o


def cone(loc, height=0.75, name='Prop_Cone'):
    bm = bmesh.new()
    _cyl(bm, 0.2, 0.025, height - 0.04, 0.04, 32)
    b = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.42, 0.42, 0.04), verts=b['verts'])
    bmesh.ops.translate(bm, vec=(0, 0, 0.02), verts=b['verts'])
    m = MT.banded(name + '_Paint', (0.95, 0.22, 0.02), (0.85, 0.85, 0.82), height * 0.42, height * 0.62)
    return _obj(name, bm, m, loc)


def rock(loc, size=0.6, seed=3, name='Prop_Rock'):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=size / 2)
    random.seed(seed)
    off = Vector((random.random() * 10, random.random() * 10, random.random() * 10))
    for v in bm.verts:
        d = v.co.normalized()
        k = 1.0 + 0.28 * noise.noise(d * 1.6 + off) + 0.08 * noise.noise(d * 5.0 + off)
        v.co = d * (size / 2) * k
        v.co.z *= 0.7
    zmin = min(v.co.z for v in bm.verts)
    bmesh.ops.translate(bm, vec=(0, 0, -zmin - 0.03), verts=bm.verts)
    return _obj(name, bm, MT.concrete(name + '_Stone', (0.32, 0.31, 0.3)), loc)


def ball(loc, radius=0.3, color=(0.75, 0.75, 0.72), name='Prop_Ball', rough=0.35, metal=0.0):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=24, radius=radius)
    bmesh.ops.translate(bm, vec=(0, 0, radius), verts=bm.verts)
    return _obj(name, bm, MT.simple(name + '_Mat', color, rough=rough, metal=metal), loc)


def block(loc, size=(1.0, 0.5, 0.6), name='Prop_Block'):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bmesh.ops.translate(bm, vec=(0, 0, size[2] / 2), verts=bm.verts)
    o = _obj(name, bm, MT.concrete(name + '_Concrete'), loc, rot=(0, 0, math.radians(-12)), smooth=False)
    _bevel(o, 0.02)
    return o


def cube(loc, size=1.2, name='Prop_Cube', mat=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=size)
    bmesh.ops.translate(bm, vec=(0, 0, size / 2), verts=bm.verts)
    o = _obj(name, bm, mat or MT.simple(name + '_Mat', (0.5, 0.5, 0.5), rough=0.4), loc, smooth=False)
    return o


def shelf(kinds=('drum', 'crate', 'cone', 'rock', 'ball', 'block'), spacing=1.05, per_row=3):
    """Props in rows of `per_row`, centred on the origin, for testing an effect on non-machine objects."""
    makers = {'drum': drum, 'crate': crate, 'cone': cone, 'rock': rock, 'ball': ball, 'block': block}
    rows = (len(kinds) + per_row - 1) // per_row
    out = []
    for i, k in enumerate(kinds):
        r, c = divmod(i, per_row)
        n = min(per_row, len(kinds) - r * per_row)
        y = (c - (n - 1) / 2) * spacing
        x = ((rows - 1) / 2 - r) * spacing * 0.95
        out.append(makers[k](Vector((x, y, 0.0))))
    return out


# ---------------------------------------------------------------------------- screens
def _screen_plane(name, w, h, curve=0.0, segs=16):
    """Screen surface facing +X, centred on the origin, UV 0..1; curve bulges the centre out (CRT glass)."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new('UVMap')
    verts = []
    for j in range(segs + 1):
        row = []
        for i in range(segs + 1):
            u, v = i / segs, j / segs
            y = (u - 0.5) * w
            z = (v - 0.5) * h
            x = curve * (1.0 - (2 * u - 1) ** 2) * (1.0 - (2 * v - 1) ** 2)
            row.append(bm.verts.new((x, y, z)))
        verts.append(row)
    for j in range(segs):
        for i in range(segs):
            f = bm.faces.new((verts[j][i], verts[j][i + 1], verts[j + 1][i + 1], verts[j + 1][i]))
            for lp in f.loops:
                co = lp.vert.co
                lp[uv].uv = (co.y / w + 0.5, co.z / h + 0.5)
    bm.normal_update()
    return bm


def crt_monitor(loc, rot_z=0.0, size=0.42, screen_mat=None, name='Prop_CRT', body_color=(0.62, 0.6, 0.55)):
    """Boxy CRT: case with a tapered back, a recessed screen. Returns (case object, screen object)."""
    w, h, d = size * 1.25, size, size * 1.1
    bm = bmesh.new()
    b = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(d * 0.45, w, h), verts=b['verts'])
    bmesh.ops.translate(bm, vec=(-d * 0.225, 0, h / 2), verts=b['verts'])
    t = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(d * 0.55, w * 0.7, h * 0.72), verts=t['verts'])
    bmesh.ops.translate(bm, vec=(-d * 0.45 - d * 0.275, 0, h * 0.48), verts=t['verts'])
    for v in t['verts']:
        if v.co.x < -d * 0.7:
            v.co.y *= 0.72
            v.co.z = h * 0.48 + (v.co.z - h * 0.48) * 0.72
    case = _obj(name, bm, MT.simple(name + '_Plastic', body_color, rough=0.55), loc, (0, 0, rot_z), smooth=False)
    _bevel(case, 0.012, 3)
    sbm = _screen_plane(name + '_Screen', w * 0.8, h * 0.74, curve=size * 0.03)
    scr = _obj(name + '_Screen', sbm, screen_mat, Vector(loc), (0, 0, rot_z))
    off = Vector((0.004, 0, h * 0.5))
    off.rotate(scr.rotation_euler)
    scr.location = Vector(loc) + off
    return case, scr


def flat_screen(loc, rot_z=0.0, w=1.0, h=0.58, screen_mat=None, stand=True, name='Prop_Flat', z=0.0):
    bm = bmesh.new()
    b = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(0.05, w + 0.04, h + 0.04), verts=b['verts'])
    bmesh.ops.translate(bm, vec=(-0.026, 0, z + h / 2), verts=b['verts'])
    if stand:
        s = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(0.04, 0.08, z + 0.02), verts=s['verts'])
        bmesh.ops.translate(bm, vec=(-0.05, 0, (z + 0.02) / 2), verts=s['verts'])
        f = bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(0.3, 0.45, 0.025), verts=f['verts'])
        bmesh.ops.translate(bm, vec=(-0.05, 0, 0.0125), verts=f['verts'])
    frame = _obj(name, bm, MT.simple(name + '_Frame', (0.015, 0.015, 0.017), rough=0.35), loc, (0, 0, rot_z), smooth=False)
    _bevel(frame, 0.006)
    sbm = _screen_plane(name + '_Screen', w, h, 0.0, 4)
    scr = _obj(name + '_Screen', sbm, screen_mat, Vector(loc), (0, 0, rot_z))
    off = Vector((0.0015, 0, z + h / 2))
    off.rotate(scr.rotation_euler)
    scr.location = Vector(loc) + off
    return frame, scr


def tv_wall(loc, rot_z=0.0, rows=3, cols=4, w=0.62, h=0.38, gap=0.05, screen_mats=None, name='Prop_TVWall'):
    """A rack of screens on a frame. screen_mats: one material or a list (cycled). Returns (objects, screens)."""
    objs, screens = [], []
    mats = screen_mats if isinstance(screen_mats, (list, tuple)) else [screen_mats]
    base = Vector(loc)
    R = rot_z
    k = 0
    for r in range(rows):
        for c in range(cols):
            y = (c - (cols - 1) / 2) * (w + gap)
            z = 0.25 + r * (h + gap)
            off = Vector((0, y, 0))
            off.rotate(Euler((0, 0, R)))
            fr, sc = flat_screen(base + off, R, w, h, mats[k % len(mats)], stand=False, name=f'{name}_{r}{c}', z=z)
            objs += [fr, sc]
            screens.append(sc)
            k += 1
    # back frame
    bm = bmesh.new()
    b = bmesh.ops.create_cube(bm, size=1.0)
    W = cols * (w + gap) + 0.1
    H = rows * (h + gap) + 0.3
    bmesh.ops.scale(bm, vec=(0.08, W, H), verts=b['verts'])
    bmesh.ops.translate(bm, vec=(-0.1, 0, H / 2), verts=b['verts'])
    rack = _obj(name + '_Rack', bm, MT.simple(name + '_Metal', (0.05, 0.05, 0.055), rough=0.5, metal=0.6), base, (0, 0, R), smooth=False)
    objs.append(rack)
    return objs, screens


def glass_pane(loc, rot_z=0.0, w=2.2, h=1.5, z0=0.2, mat=None, name='Prop_Glass', frame=True):
    """A window pane facing +X with a dark frame. UV 0..1 over the glass. Returns (objects, glass)."""
    sbm = _screen_plane(name, w, h, 0.0, 4)
    g = _obj(name, sbm, mat or MT.glass(), Vector(loc), (0, 0, rot_z))
    off = Vector((0, 0, z0 + h / 2))
    g.location = Vector(loc) + off
    objs = [g]
    if frame:
        bm = bmesh.new()
        t = 0.05
        for (sy, sz, oy, oz) in ((w + 2 * t, t, 0, h / 2 + t / 2), (w + 2 * t, t, 0, -h / 2 - t / 2),
                                 (t, h, w / 2 + t / 2, 0), (t, h, -w / 2 - t / 2, 0)):
            b = bmesh.ops.create_cube(bm, size=1.0)
            bmesh.ops.scale(bm, vec=(0.06, sy, sz), verts=b['verts'])
            bmesh.ops.translate(bm, vec=(0, oy, oz + z0 + h / 2), verts=b['verts'])
        # two legs to the floor
        for oy in (-w / 2 - t / 2, w / 2 + t / 2):
            b = bmesh.ops.create_cube(bm, size=1.0)
            bmesh.ops.scale(bm, vec=(0.06, t, z0), verts=b['verts'])
            bmesh.ops.translate(bm, vec=(0, oy, z0 / 2), verts=b['verts'])
        fr = _obj(name + '_Frame', bm, MT.simple(name + '_FrameMat', (0.02, 0.02, 0.022), rough=0.4, metal=0.5), Vector(loc), (0, 0, rot_z), smooth=False)
        objs.append(fr)
    return objs, g
