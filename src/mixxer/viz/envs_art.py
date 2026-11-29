"""The artists' sets: environments whose driving force is one artist's techniques (not their scenes).

Each is built procedurally into MX_Env like every Mixxer set (envs.py: knobs on MX_EnvCtrl, simple-expression drivers
on the baked channels, nothing running at render time) and may ask envs for a grade (POST), an accent while the song
has a house accent (PALETTE) and a camera (CAM). envs.GROUPS shows them by artist.
"""
import json
import math
import random
import re

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import envs as E
from . import scene as stage
from . import surfaces
from .materials import lin

env = E.env

ORDER = ['MONOLITH', 'BLOCKS', 'FRACTAL', 'BLACKSUN', 'CRYPT', 'TUBES']
GROUPS = [('Max Hay', ['MONOLITH']), ('Ducky 3D', ['BLOCKS']), ('CGMatter', ['FRACTAL']), ('Y2K', ['BLACKSUN']),
          ('XVNI', ['CRYPT']), ('wo1fs', ['TUBES'])]
# the camera a set asks for (envs.apply_camera_hint: the Look's framing comes back with the next set)
CAM = {'MONOLITH': {'height': 0.5, 'target_z': 1.3}}          # Max Hay: low, tilted a little up
# the grade each set asks for (envs.apply_post_hint: the previous grade comes back with the next set)
POST = {
    'MONOLITH': {'look': 'AgX - Base Contrast', 'bloom': 0.3, 'threshold': 1.0, 'saturation': 1.08, 'vignette': 0.6,
                 'grain': 0.35},
    'BLOCKS': {'look': 'AgX - Punchy', 'bloom': 0.6, 'threshold': 0.8, 'saturation': 1.0, 'vignette': 0.5,
               'grain': 0.3, 'dispersion': 0.01},
    'FRACTAL': {'bloom': 0.6, 'threshold': 1.0, 'saturation': 1.0, 'vignette': 0.55, 'grain': 0.45,
                'dispersion': 0.015},
    'BLACKSUN': {'bloom': 0.3, 'threshold': 0.9, 'saturation': 1.0, 'vignette': 0.45, 'grain': 0.25,
                 'dispersion': 0.01},
    'CRYPT': {'look': 'AgX - High Contrast', 'exposure': 0.15, 'bloom': 0.55, 'threshold': 0.75, 'saturation': 0.95,
              'vignette': 0.45, 'grain': 0.75},
    'TUBES': {'exposure': -0.35, 'saturation': 0.35, 'bloom': 0.35, 'threshold': 0.9, 'vignette': 0.8, 'grain': 0.85},
}
# an accent that suits the set (only while the song wears one of the house accents)
PALETTE = {'MONOLITH': 'STEEL', 'BLOCKS': 'STEEL', 'FRACTAL': 'EMBER', 'CRYPT': 'EMBER', 'TUBES': 'SICK'}


# ------------------------------------------------------------------------------------ shared pieces
def _shader(name):
    """A new environment material with an empty node tree, and its node helper."""
    m = bpy.data.materials.new(name)
    m['mx_env'] = 1
    m['mixxer'] = 1
    m.node_tree.nodes.clear()
    return m, surfaces._T(m)


def _val(t, name, v, loc=(0, 0)):
    n = t.node('ShaderNodeValue', loc)
    n.name = n.label = name
    n.outputs[0].default_value = v
    return n


def _rgb(t, name, col, loc=(0, 0)):
    n = t.node('ShaderNodeRGB', loc)
    n.name = n.label = name
    n.outputs[0].default_value = lin(col) + (1.0,)
    return n


def _bsdf(t, base='#000000', metal=0.0, rough=0.5, loc=(600, 0)):
    b = t.node('ShaderNodeBsdfPrincipled', loc)
    b.inputs['Base Color'].default_value = lin(base) + (1.0,)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    return b


def _set(t, sock, v):
    if isinstance(v, bpy.types.NodeSocket):
        t.link(v, sock)
    else:
        sock.default_value = v


def _madd(t, a, b, c, loc=(0, 0)):
    """a * b + c (each a socket or a number)."""
    n = t.node('ShaderNodeMath', loc, operation='MULTIPLY_ADD')
    for i, v in enumerate((a, b, c)):
        _set(t, n.inputs[i], v)
    return n.outputs[0]


def _mr(t, v, f0, f1, t0, t1, loc=(0, 0), interp='LINEAR'):
    """Map Range (clamped); every argument a socket or a number."""
    n = t.node('ShaderNodeMapRange', loc, interpolation_type=interp, clamp=True)
    for k, x in (('Value', v), ('From Min', f0), ('From Max', f1), ('To Min', t0), ('To Max', t1)):
        _set(t, n.inputs[k], x)
    return n.outputs['Result']


def _sep(t, vec, loc=(0, 0)):
    n = t.node('ShaderNodeSeparateXYZ', loc)
    t.link(vec, n.inputs[0])
    return n.outputs['X'], n.outputs['Y'], n.outputs['Z']


def _comb(t, x, y, z, loc=(0, 0)):
    n = t.node('ShaderNodeCombineXYZ', loc)
    for k, v in (('X', x), ('Y', y), ('Z', z)):
        _set(t, n.inputs[k], v)
    return n.outputs[0]


def _mul_col(t, col, s, loc=(0, 0)):
    return t.mix_rgb(1.0, col, s, loc, blend='MULTIPLY')


def _add_col(t, a, b, loc=(0, 0)):
    return t.mix_rgb(1.0, a, b, loc, blend='ADD')


def _see_through(t, emission_color, strength, loc=(600, 0)):
    """Glow over nothing: emission added to a fully transparent surface (the corona, the floor halo)."""
    em = t.node('ShaderNodeEmission', loc)
    _set(t, em.inputs['Color'], emission_color)
    _set(t, em.inputs['Strength'], strength)
    tr = t.node('ShaderNodeBsdfTransparent', (loc[0], loc[1] - 160))
    add = t.node('ShaderNodeAddShader', (loc[0] + 200, loc[1]))
    t.link(tr.outputs[0], add.inputs[0])
    t.link(em.outputs[0], add.inputs[1])
    surfaces._out(t, add.outputs[0], (loc[0] + 400, loc[1]))


def _kd(idb, path, expr, knobs=(), chans=(), index=-1):
    """A driver reading the set's knobs (by name) and the song's channels (name and name + 'g', its gain)."""
    E._ctrl_driver(idb, path, expr, list(knobs), list(chans), index)


def _frame_drive(sock, expr):
    stage.drive(sock, 'default_value', expr, {})


def _mix_hex(a, b, k):
    """sRGB hex a -> b by k."""
    ca = [int(a.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4)]
    cb = [int(b.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4)]
    return '#%02x%02x%02x' % tuple(int(round(x + (y - x) * k)) for x, y in zip(ca, cb))


def _obj_from(name, bm, mats, smooth=False, origin=None):
    """A mesh object from bm (faces carry their material index) with its origin at `origin`."""
    if origin is not None:
        bmesh.ops.translate(bm, verts=bm.verts, vec=-Vector(origin))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    E._link(o)
    if origin is not None:
        o.location = origin
    o.hide_select = True
    return o


def _quad_uv(f, uvl):
    """UVs across a face: u along its horizontal (left to right seen from the front), v up, 0..1 each."""
    n = f.normal
    tu = Vector((0.0, 0.0, 1.0)).cross(n)
    if tu.length < 1e-6:
        tu = Vector((1.0, 0.0, 0.0))
    tu.normalize()
    us = [lp.vert.co.dot(tu) for lp in f.loops]
    vs = [lp.vert.co.z for lp in f.loops]
    u0, u1, v0, v1 = min(us), max(us), min(vs), max(vs)
    for lp in f.loops:
        lp[uvl].uv = ((lp.vert.co.dot(tu) - u0) / max(u1 - u0, 1e-6), (lp.vert.co.z - v0) / max(v1 - v0, 1e-6))


def _panel(bm, center, size, yaw, uvl, seedl, seed, mat_face, mat_rest=0):
    """A box (width, depth, height) turned by yaw about Z; its face looking along -Y (before the turn) gets
    material mat_face, UVs and the seed (the screen of a monolith)."""
    n0 = len(bm.faces)
    E._box(bm, center, size, yaw)
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    front = Matrix.Rotation(yaw, 3, 'Z') @ Vector((0.0, -1.0, 0.0))
    best = None
    for f in list(bm.faces)[n0:]:
        f.material_index = mat_rest
        if best is None or f.normal.dot(front) > best.normal.dot(front):
            best = f
    best.material_index = mat_face
    best[seedl] = seed
    _quad_uv(best, uvl)
    return best


# ------------------------------------------------------------------------------------ the stage, retuned
def _haze():
    """The fog's density follows the set's 'haze' knob (clear_env removes the driver with the set)."""
    fog = bpy.data.objects.get('FX_Fog')
    if fog is not None:
        E._ctrl_driver(fog, '["base_density"]', 'haze', ['haze'])


def _fog_look(anisotropy=None, color=None):
    """How the house fog scatters in this set (envs._reset_base puts it back)."""
    fm = bpy.data.materials.get('MX_VOL_Fog')
    n = fm.node_tree.nodes.get('MX Fog') if fm is not None and fm.node_tree else None
    if n is None:
        return
    sc = bpy.context.scene
    if 'mx_fog_before' not in sc.keys():
        sc['mx_fog_before'] = json.dumps({'a': float(n.inputs['Anisotropy'].default_value),
                                          'c': [float(x) for x in n.inputs['Color'].default_value]})
    if anisotropy is not None:
        n.inputs['Anisotropy'].default_value = anisotropy
    if color is not None:
        n.inputs['Color'].default_value = lin(color) + (1.0,)


def _volshadows():
    """Shafts need the fog to be shadowed (god rays). Off in the house stage; envs._reset_base puts it back."""
    sc = bpy.context.scene
    ee = sc.eevee
    if 'mx_volsh_before' not in sc.keys():
        sc['mx_volsh_before'] = int(bool(getattr(ee, 'use_volumetric_shadows', False)))
    try:
        ee.use_volumetric_shadows = True
        ee.volumetric_shadow_samples = max(int(ee.volumetric_shadow_samples), 16)
    except Exception as e:
        print('Mixxer volumetric shadows:', e)


def _house(key=None, rims=None):
    """The house stage's top key and accent rims, quieter in a set that brings its own light (envs._reset_base puts
    them back)."""
    for n, W in (('L_Key_Top', key), ('L_Rim_Accent_L', rims), ('L_Rim_Accent_R', rims)):
        o = bpy.data.objects.get(n)
        if o is not None and W is not None:
            o['base_W'] = W
            o.update_tag()


def _tint_world(color, strength=1.0):
    """The void the camera sees: a tinted near-black instead of black (the house world comes back with the next
    set: mx_sky)."""
    sc = bpy.context.scene
    w = sc.world
    if w is None or not w.node_tree:
        return
    for n in w.node_tree.nodes:
        if n.type == 'BACKGROUND' and n.name != 'MX Reflections':
            n.inputs['Color'].default_value = lin(color) + (1.0,)
            n.inputs['Strength'].default_value = strength
    sc['mx_sky'] = 1


def _area(name, color, power, loc, aim, size=1.0, size_y=None, shape=None, spread=None, fog=0.0, spec=1.0,
          diff=1.0):
    o = E._light(name, 'AREA', color, power, loc, aim=aim, size=size, fog=fog)
    d = o.data
    if size_y is not None:
        d.shape = shape or 'RECTANGLE'
        d.size_y = size_y
    elif shape:
        d.shape = shape
    if spread is not None:
        d.spread = math.radians(spread)
    d.specular_factor, d.diffuse_factor = spec, diff
    return o


def _spot(name, color, power, loc, aim, cone=30.0, blend=0.6, radius=0.1, fog=1.0):
    o = E._light(name, 'SPOT', color, power, loc, aim=aim, cone=cone, blend=blend, fog=fog)
    o.data.shadow_soft_size = radius
    return o


def _point(name, color, power, loc, radius=0.1, fog=0.0, spec=1.0, diff=1.0):
    o = E._light(name, 'POINT', color, power, loc, fog=fog)
    o.data.shadow_soft_size = radius
    o.data.specular_factor, o.data.diffuse_factor = spec, diff
    return o


# ------------------------------------------------------------------------------------ drivers on the song's bars
def _target(who):
    """What a recorded bar driver drives: 'obj:<object>', 'data:<object>' (its light, say) or
    'node:<material>|<node>' (a Value node's output)."""
    kind, _, name = who.partition(':')
    if kind == 'obj':
        return bpy.data.objects.get(name)
    if kind == 'data':
        o = bpy.data.objects.get(name)
        return o.data if o is not None else None
    if kind == 'node':
        mn, _, nn = name.partition('|')
        m = bpy.data.materials.get(mn)
        n = m.node_tree.nodes.get(nn) if m is not None and m.node_tree else None
        return n.outputs[0] if n is not None else None
    return None


def _node_who(m, n):
    return 'node:%s|%s' % (m.name, n.name)


def _bar_drive(who, path, expr, knobs=(), chans=(), index=-1):
    """A driver that counts the song's bars: `expr` uses B (bars since the song's start: the tempo map's when the
    song has one, else beats / beats per bar). Recorded on the set's knobs (mx_bar_drv) so relink() rebuilds it
    once a song is baked."""
    idb = _target(who)
    c = E.ctrl()
    if idb is None or c is None:
        return
    ac = stage._ensure_channel_props([])
    v = {k: (c, '["%s"]' % k) for k in knobs}
    if chans:
        stage._ensure_channel_props(list(chans))
        v.update(stage.audio_vars(list(chans)))
    if stage.has_bars(ac):
        v['B'] = (ac, '["bar"]')
        e = expr
    else:
        stage._ensure_channel_props(['beat'])
        v['beat'] = (ac, '["beat"]')
        if 'mx_bpb' not in ac.keys():
            ac['mx_bpb'] = 4
        v['q'] = (ac, '["mx_bpb"]')
        e = re.sub(r'\bB\b', '(beat / q)', expr)
    stage.drive(idb, path, e, v, index)
    rec = [r for r in json.loads(c.get('mx_bar_drv', '[]')) if r[:3] != [who, path, index]]
    rec.append([who, path, index, expr, list(knobs), list(chans)])
    c['mx_bar_drv'] = json.dumps(rec)


def relink():
    """After a song is baked: every bar-counting driver of the set counts the song's bars again."""
    c = E.ctrl()
    raw = c.get('mx_bar_drv') if c is not None else None
    if not raw:
        return
    for who, path, index, expr, knobs, chans in json.loads(raw):
        try:
            _bar_drive(who, path, expr, knobs, chans, index)
        except Exception as e:
            print('Mixxer set bar driver %s %s: %s' % (who, path, e))


# ------------------------------------------------------------------------------------ geometry-node set pieces
def _gn_piece(group, name, mat, inputs=None, loc=(0.0, 0.0, 0.0), style='ENV'):
    """A set piece made by one of groups_art's geometry-node groups: it reads the song's baked data like the
    visualizers (layers.rewire_all points it at the song), so it plays, scrubs and renders with no Python."""
    from . import groups, layers
    tree = groups.ensure(group)
    me = bpy.data.meshes.new('MX_Env_' + name)
    o = bpy.data.objects.new('MX_Env_' + name, me)
    E._link(o)
    o['mx_style'] = style
    o.location = loc
    o.hide_select = True
    mod = o.modifiers.new('Mixxer', 'NODES')
    mod.node_group = tree
    layers.set_input(mod, 'Material', mat)
    layers.wire_data(mod)
    for k, v in (inputs or {}).items():
        try:
            layers.set_input(mod, k, v)
        except Exception as e:
            print('Mixxer set piece %s: %s=%r: %s' % (name, k, v, e))
    return o, mod


def _drive_input(o, mod, name, expr, knobs=(), chans=()):
    """A set piece's geometry-node input follows the set's knobs (and channels)."""
    from . import layers
    slot = layers.input_slot(mod, name)
    _kd(o, slot.path_from_id('value'), expr, knobs, chans)


# ==================================================================================== MAX HAY: Monolith Hall
def _screens_material(name, color, strength, cells=5.0, rows=26.0, accent=False):
    """Max Hay's patterned emission (his screen 'ui' pattern), never flat: in each cell of a grid a bar of light of
    random length (fract(x cells) < the cell's white noise), rows with gaps (fract(y rows) < 0.62), a third of the
    cells dark, mapped 0.015..1 on a black glass base; scan lines across ('MX Scan' deep, 90 lines), scrolling up
    slowly ('MX Scroll'), re-rolled per screen (the face attribute mx_seed) and on every bar ('MX Bar')."""
    m, t = _shader(name)
    tc = t.node('ShaderNodeTexCoord', (-1700, 0))
    u, v, _ = _sep(t, tc.outputs['UV'], (-1500, 0))
    scroll = _val(t, 'MX Scroll', 0.0, (-1700, -300))
    y = t.math('ADD', v, scroll.outputs[0], (-1300, -100))
    cx = t.math('MULTIPLY', u, cells, (-1300, 100))
    cy = t.math('MULTIPLY', y, rows, (-1150, -100))
    seed = t.attr('mx_seed', (-1500, -450))
    bar = _val(t, 'MX Bar', 0.0, (-1500, -600))
    sd = _madd(t, bar.outputs[0], 0.1379, seed, (-1300, -500))
    cell = _comb(t, t.math('FLOOR', cx, None, (-1150, 150)), t.math('FLOOR', cy, None, (-1000, -150)), sd,
                 (-850, 0))
    wn = t.node('ShaderNodeTexWhiteNoise', (-700, 0), noise_dimensions='3D')
    t.link(cell, wn.inputs['Vector'])
    a = t.math('LESS_THAN', t.math('FRACT', cx, None, (-850, 250)), wn.outputs['Value'], (-500, 200))
    b = t.math('LESS_THAN', t.math('FRACT', cy, None, (-700, -250)), 0.62, (-500, -200))
    sc = t.node('ShaderNodeSeparateColor', (-500, -400))
    t.link(wn.outputs['Color'], sc.inputs[0])
    keep = t.math('LESS_THAN', sc.outputs['Red'], 0.68, (-350, -400))
    lit = t.math('MULTIPLY', t.math('MULTIPLY', a, b, (-350, 0)), keep, (-200, 0))
    lv = _madd(t, lit, 0.985, 0.015, (-50, 0))
    scan = _val(t, 'MX Scan', 0.35, (-500, -600))
    s01 = _madd(t, t.math('SINE', t.math('MULTIPLY', v, 565.4867, (-700, -700)), None, (-550, -700)), 0.5, 0.5,
                (-400, -700))
    lines = _madd(t, s01, scan.outputs[0], t.math('SUBTRACT', 1.0, scan.outputs[0], (-400, -820)), (-250, -700))
    glow = _val(t, 'MX Glow', strength, (-200, -300))
    st = t.math('MULTIPLY', t.math('MULTIPLY', lv, lines, (100, -100)), glow.outputs[0], (250, -100))
    col = _rgb(t, 'MX Accent' if accent else 'MX Screen', color, (100, 200))
    bsdf = _bsdf(t, '#020203', 0.0, 0.16, (500, 0))
    t.link(col.outputs[0], bsdf.inputs['Emission Color'])
    t.link(st, bsdf.inputs['Emission Strength'])
    surfaces._out(t, bsdf.outputs[0], (800, 0))
    return m


def _screens_motion(m):
    """Scroll with the frame, re-roll on every bar, scan lines deeper on the hats."""
    nt = m.node_tree
    _frame_drive(nt.nodes['MX Scroll'].outputs[0], 'frame * 0.0012')
    _bar_drive(_node_who(m, nt.nodes['MX Bar']), 'default_value', 'floor(B)')
    _kd(nt.nodes['MX Scan'].outputs[0], 'default_value', '0.3 + 0.45 * clamp(hats * hatsg, 0, 1)', (), ['hats'])


@env('MONOLITH', 'Monolith Hall', 'Max Hay: a ring of stone monoliths running into fog, their screens glowing in '
     'cells of light, one key with shafts through the fog on the snare, and a hero screen behind the stage that '
     'breathes with the kick', 'MOD_ARRAY')
def _monolith():
    pal = E._pal()
    E._ctrl([('key_power', 60000.0, 0.0, 900000.0, 'The key: one big light through the fog from behind (W)'),
             ('shafts', 40000.0, 0.0, 400000.0, 'The shafts that flash on the snare (W, each)'),
             ('hero', 5.0, 0.0, 40.0, 'The hero screen behind the stage (breathes with the kick)'),
             ('hero_light', 900.0, 0.0, 10000.0, 'Light the hero screen throws on the stage (W)'),
             ('screens', 0.55, 0.0, 10.0, 'The other screens: about a tenth of the hero (energy lifts them)'),
             ('glow_air', 0.0008, 0.0, 0.05, 'Glow in the air near the floor (the bass lifts it)'),
             ('warm', 150.0, 0.0, 3000.0, "Warm uplights at the monoliths' feet (the vocals lift them, W)"),
             ('haze', 0.008, 0.0, 0.2, 'Fog density')])
    _haze()
    _fog_look(anisotropy=0.78)
    _volshadows()
    E._wetness(0.3)
    _house(key=700.0, rims=160.0)
    rnd = random.Random(11)
    stone = E._grime(E._mat('MX_Env_Stone', '#6e6b66', rough=0.78), scale=0.9, dark=0.5)
    scr = _screens_material('MX_Env_Screens', '#a6dcff', 0.55)
    hero = _screens_material('MX_Env_HeroScreen', pal[0], 5.0, cells=4.0, rows=18.0, accent=True)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new('UVMap')
    seedl = bm.faces.layers.float.new('mx_seed')
    N, R = 16, 15.0
    feet = []
    for i in range(1, N):                     # (i = 0 is straight behind the stage: the hero)
        a = math.pi / 2 + 2 * math.pi * i / N
        d = Vector((math.cos(a), math.sin(a), 0.0))
        yaw = a - math.pi / 2
        w = rnd.uniform(2.0, 2.8)
        h = rnd.uniform(3.4, 5.2) if i % 5 == 3 else rnd.uniform(8.0, 14.0)     # one odd, broken one in five
        c = d * R
        E._box(bm, (c.x, c.y, -1.6 + h / 2), (w, 1.0, h), yaw)
        if rnd.random() < 0.7 and h > 6.0:
            ph = min(4.4, h * 0.42)
            p = d * (R - 0.54)
            _panel(bm, (p.x, p.y, -0.9 + ph / 2), (w * 0.72, 0.08, ph), yaw, uvl, seedl, rnd.random(), 1)
        if i % 3 == 1:
            feet.append((d, R))
    # the hero: wider, deeper, its screen big and in the accent
    Rh = 17.5
    E._box(bm, (0.0, Rh, -1.6 + 8.5), (6.4, 1.4, 17.0), 0.0)
    _panel(bm, (0.0, Rh - 0.74, 3.15), (5.0, 0.1, 7.5), 0.0, uvl, seedl, 0.5, 2)
    _obj_from('MX_Env_Monoliths', bm, [stone, scr, hero])
    # a far ring: dark giants in the fog (the third layer of depth)
    bm = bmesh.new()
    for i in range(11):
        a = math.pi / 2 + 2 * math.pi * (i + 0.5) / 11
        d = Vector((math.cos(a), math.sin(a), 0.0))
        h = rnd.uniform(16.0, 28.0)
        E._box(bm, (d.x * 30.0, d.y * 30.0, -1.6 + h / 2), (rnd.uniform(4.0, 6.0), 2.5, h), a - math.pi / 2)
    _obj_from('MX_Env_Monoliths_Far', bm, [stone])
    for m in (scr, hero):
        _screens_motion(m)
    _kd(hero.node_tree.nodes['MX Glow'].outputs[0], 'default_value',
        'hero * (0.35 + 0.9 * clamp(kick * kickg, 0, 1.5))', ['hero'], ['kick'])
    _kd(scr.node_tree.nodes['MX Glow'].outputs[0], 'default_value',
        'screens * (0.6 + 0.6 * clamp(energy * energyg, 0, 1.5))', ['screens'], ['energy'])
    # the key: from behind, high and to the side, through the gaps between the monoliths (shadowed fog = shafts)
    # (from high behind the hero, over its top and down at you: EEVEE's fog scatters forward, so a beam reads when
    # you look along it; the hero and the ring cut it)
    key = _spot('L_Env_Key', '#d3e2ff', 60000.0, (0.0, 27.0, 26.0), (0.0, -8.0, 0.0), cone=30.0, blend=0.6,
                radius=0.1, fog=1.0)
    _kd(key.data, 'energy', 'key_power', ['key_power'])
    # shafts: copies of one narrow spot moved (never turned), one light shared: one knob, one flash on the snare
    d = bpy.data.lights.new('L_Env_Shafts', 'SPOT')
    d.color = lin('#d3e2ff')
    d.spot_size, d.spot_blend, d.shadow_soft_size, d.volume_factor = math.radians(8.0), 0.25, 0.05, 1.0
    d.energy = 40000.0
    rot = (Vector((0.0, -10.0, 0.0)) - Vector((0.0, 30.0, 24.0))).to_track_quat('-Z', 'Y').to_euler()
    for i, x in enumerate((-9.0, -3.0, 3.0, 9.0)):
        o = bpy.data.objects.new('L_Env_Shaft_%d' % i, d)
        E._link(o)
        o.location = (x, 30.0, 28.0)
        o.rotation_euler = rot
    _kd(d, 'energy', 'shafts * (0.2 + 1.1 * clamp(snare * snareg, 0, 1.5))', ['shafts'], ['snare'])
    # the hero screen's light on the stage (out of the fog), and its twin that lights only the fog
    hl = _area('L_Env_HeroLight', 'accent', 900.0, (0.0, Rh - 1.0, 3.15), (0.0, 0.0, 2.0), size=5.0, size_y=7.5,
               fog=0.0)
    _kd(hl.data, 'energy', 'hero_light * (0.3 + 0.9 * clamp(kick * kickg, 0, 1.5))', ['hero_light'], ['kick'])
    tw = _point('L_Env_HeroFog', 'accent', 450.0, (0.0, Rh - 1.6, 3.4), radius=1.2, fog=1.0, spec=0.0, diff=0.0)
    _kd(tw.data, 'energy', 'hero_light * 0.5 * (0.3 + 0.9 * clamp(kick * kickg, 0, 1.5))', ['hero_light'], ['kick'])
    # warm below, cold above: uplights at the feet of a few monoliths, out of the fog
    for i, (dv, r) in enumerate(feet):
        o = _area('L_Env_Up_%d' % i, '#ffd9a8', 150.0, tuple(dv * (r - 1.4) + Vector((0, 0, -1.35))),
                  tuple(dv * (r - 0.45) + Vector((0, 0, 6.0))), size=0.6, fog=0.0)
        _kd(o.data, 'energy', 'warm * (0.5 + 0.9 * clamp(vocals * vocalsg, 0, 1.2))', ['warm'], ['vocals'])
    # a glow in the air near the floor (his glow volume: no fog, no cone, just light hanging low)
    gm, t = _shader('MX_Env_GlowAir')
    tc = t.node('ShaderNodeTexCoord', (-800, 0))
    _, _, gz = _sep(t, tc.outputs['Generated'], (-600, 0))
    ramp = t.ramp(gz, [(0.0, (1.0, 1.0, 1.0, 1.0)), (1.0, (0.0, 0.0, 0.0, 1.0))], (-400, 0), 'B_SPLINE')
    air = _val(t, 'MX Air', 0.0008, (-400, -250))
    pv = t.node('ShaderNodeVolumePrincipled', (0, 0))
    pv.inputs['Density'].default_value = 0.0
    pv.inputs['Emission Color'].default_value = lin('#a6dcff') + (1.0,)
    t.link(t.math('MULTIPLY', ramp.outputs['Color'], air.outputs[0], (-200, 0)), pv.inputs['Emission Strength'])
    out = t.node('ShaderNodeOutputMaterial', (300, 0))
    t.link(pv.outputs[0], out.inputs['Volume'])
    bm = bmesh.new()
    E._box(bm, (0.0, 4.0, 0.4), (26.0, 26.0, 4.0))
    g = E._mesh_obj('MX_Env_GlowAir', bm, gm)
    g.display_type = 'BOUNDS'
    g.hide_select = True
    _kd(air.outputs[0], 'default_value', 'glow_air * (1 + 1.6 * clamp(bass * bassg, 0, 1.5))', ['glow_air'],
        ['bass'])


# ==================================================================================== DUCKY 3D: Wave Blocks
def _blocks_material(pal):
    """One field, two jobs (his wave blocks): the wave that lifts a block (mx_val) also lights it, so only the risen
    blocks glow - a Layer Weight Facing rim (Blend 0.35) through a crunched ramp (grey faces, bright rims), brightest
    at the top (mx_glow); a random few flash in the second colour on the snare (mx_flash). Underneath: his grunge
    metal (Metallic 1, base #16171a, roughness from a crunched noise)."""
    m, t = _shader('MX_Env_Blocks')
    val = t.attr('mx_val', (-900, 300))
    fl = t.attr('mx_flash', (-900, 100))
    gl = t.attr('mx_glow', (-900, -100))
    acc = _rgb(t, 'MX Accent', pal[0], (-300, 500))
    hot = _rgb(t, 'MX Hot', pal[1], (-300, -400))
    kg = _val(t, 'MX Glow', 6.0, (-600, 450))
    kf = _val(t, 'MX Flash', 12.0, (-600, -300))
    lw = t.node('ShaderNodeLayerWeight', (-900, 500))
    lw.inputs['Blend'].default_value = 0.35
    r = t.ramp(lw.outputs['Facing'], [(0.1, (0.55, 0.55, 0.55, 1.0)), (0.85, (1.0, 1.0, 1.0, 1.0))], (-700, 500))
    rim = t.math('MULTIPLY', r.outputs['Color'], val, (-450, 400))
    rim = t.math('MULTIPLY', rim, gl, (-300, 300))
    rim = t.math('MULTIPLY', rim, kg.outputs[0], (-150, 300))
    fls = t.math('MULTIPLY', fl, kf.outputs[0], (-450, -150))
    fls = t.math('MULTIPLY', fls, _madd(t, gl, 0.7, 0.3, (-450, -300)), (-300, -150))
    em = _add_col(t, _mul_col(t, acc.outputs[0], rim, (0, 400)), _mul_col(t, hot.outputs[0], fls, (0, -300)),
                  (200, 100))
    tc = t.node('ShaderNodeTexCoord', (-900, -600))
    nz = t.node('ShaderNodeTexNoise', (-700, -600))
    nz.inputs['Scale'].default_value = 1.6
    nz.inputs['Detail'].default_value = 12.0
    nz.inputs['Roughness'].default_value = 0.7
    t.link(tc.outputs['Object'], nz.inputs['Vector'])
    rr = _mr(t, nz.outputs['Fac'], 0.45, 0.62, 0.25, 0.75, (-500, -600))
    b = _bsdf(t, '#16171a', 1.0, 0.4, (500, 0))
    t.link(rr, b.inputs['Roughness'])
    t.link(em, b.inputs['Emission Color'])
    b.inputs['Emission Strength'].default_value = 1.0
    surfaces._out(t, b.outputs[0], (800, 0))
    m['mx_palette'] = bpy.context.scene.get('mx_palette', 'BLOOD')
    return m


@env('BLOCKS', 'Wave Blocks', 'Ducky 3D: a field of dark metal blocks around the stage that rise in rings on the '
     "song's bars - only the risen ones light up, a random few flash on the snare - under one big soft light in a "
     'thin haze', 'MOD_WAVE')
def _blocks():
    pal = E._pal()
    E._ctrl([('wave_height', 1.1, 0.0, 10.0, 'How high the rings lift the blocks'),
             ('rings', 1.0, -8.0, 8.0, 'Rings sent out per bar'),
             ('block_glow', 8.0, 0.0, 60.0, 'Glow of the risen blocks'),
             ('flash_glow', 12.0, 0.0, 120.0, 'Glow of the blocks that flash on the snare'),
             ('flash_share', 0.06, 0.0, 1.0, 'Share of the blocks that flash'),
             ('light_power', 500.0, 0.0, 40000.0, 'The big soft light above (W)'),
             ('side_power', 250.0, 0.0, 20000.0, 'Side lights that swell on the kick (W)'),
             ('haze', 0.012, 0.0, 0.2, 'Haze density')])
    _haze()
    _fog_look(anisotropy=0.3)
    E._wetness(0.12)
    E._reflect(0.06)
    _house(key=300.0, rims=200.0)
    mat = _blocks_material(pal)
    o, mod = _gn_piece('MX Env Blocks', 'Blocks', mat, {'Count': 46, 'Block Size': 0.9, 'Gap': 0.1,
                                                         'Clear Radius': 7.5, 'Floor Height': -1.6,
                                                         'Rest Height': 0.22}, style='ENV_BLOCKS')
    _drive_input(o, mod, 'Wave Height', 'wave_height', ['wave_height'])
    _drive_input(o, mod, 'Rings per Bar', 'rings', ['rings'])
    _drive_input(o, mod, 'Flash Share', 'flash_share', ['flash_share'])
    nt = mat.node_tree
    _kd(nt.nodes['MX Glow'].outputs[0], 'default_value', 'block_glow', ['block_glow'])
    _kd(nt.nodes['MX Flash'].outputs[0], 'default_value', 'flash_glow', ['flash_glow'])
    # one big disk with its spread narrowed until the edges of the field go dark, tinted with the key
    top = _area('L_Env_Disk', 'key', 500.0, (0.0, 2.0, 16.0), (0.0, 2.0, -1.6), size=12.0, shape='DISK',
                spread=55.0, fog=0.1)
    _kd(top.data, 'energy', 'light_power', ['light_power'])
    for x in (-13.0, 13.0):
        s = _area('L_Env_Side_%s' % ('L' if x < 0 else 'R'), 'accent', 250.0, (x, 3.0, 2.5), (0.0, 3.0, 0.0),
                  size=6.0, fog=0.1)
        _kd(s.data, 'energy', 'side_power * (0.25 + 1.2 * clamp(kick * kickg, 0, 1.5))', ['side_power'], ['kick'])


# ==================================================================================== CGMATTER: Fractal Cathedral
_FACES = (((1, 0, 0), ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1))),
          ((-1, 0, 0), ((0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0))),
          ((0, 1, 0), ((0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0))),
          ((0, -1, 0), ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1))),
          ((0, 0, 1), ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1))),
          ((0, 0, -1), ((0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0))))


def _menger(bm, origin, side, level=3, drop=0.0, rnd=None):
    """A Menger sponge (his Repeat-zone fractal, built once in Python): the cells that are left after `level`
    passes of 'keep the 20 of 27', only the faces between a cell and air (a clean hull: about a third of the
    cubes' faces). origin: the centre of its floor."""
    cells = {(0, 0, 0)}
    for _ in range(level):
        cells = {(x * 3 + i, y * 3 + j, z * 3 + k) for (x, y, z) in cells for i in range(3) for j in range(3)
                 for k in range(3) if (i == 1) + (j == 1) + (k == 1) < 2}
    if drop > 0.0 and rnd is not None:
        cells = {c for c in cells if rnd.random() >= drop}
    n = 3 ** level
    h = side / n
    vmap = {}

    def V(p):
        v = vmap.get(p)
        if v is None:
            v = bm.verts.new((origin[0] + (p[0] - n / 2) * h, origin[1] + (p[1] - n / 2) * h, origin[2] + p[2] * h))
            vmap[p] = v
        return v
    for c in cells:
        for d, quad in _FACES:
            if (c[0] + d[0], c[1] + d[1], c[2] + d[2]) in cells:
                continue
            bm.faces.new([V((c[0] + q[0], c[1] + q[1], c[2] + q[2])) for q in quad])


def _sonar_material(pal):
    """His Compare lines and 2D SDFs on a black glass floor: a ring born at the centre on every beat travelling out
    ('MX Beat'; 'MX Ring Width' fattens on the kick), a faint polar grid (rings every 3 m, spokes every 30 deg), a
    sweep turning once a bar with a trail ('MX Sweep' = the bar's fraction), all fading with distance; and his rain
    ripples (one random drop per tile, 'MX Rain' fewer or more with the hats) as a bump that breaks up the
    reflections."""
    m, t = _shader('MX_Env_Sonar')
    tc = t.node('ShaderNodeTexCoord', (-2000, 0))
    x, y, _ = _sep(t, tc.outputs['Object'], (-1800, 0))
    d = t.math('SQRT', _madd(t, x, x, t.math('MULTIPLY', y, y, (-1600, -100)), (-1450, 0)), None, (-1300, 0))
    beat = _val(t, 'MX Beat', 0.0, (-1500, 300))
    spc = _val(t, 'MX Spacing', 2.2, (-1500, 450))
    q = t.math('FRACT', t.math('SUBTRACT', t.math('DIVIDE', d, spc.outputs[0], (-1100, 400)), beat.outputs[0],
                               (-950, 400)), None, (-800, 400))
    w = _val(t, 'MX Ring Width', 0.05, (-1000, 250))
    ring = _mr(t, q, 0.0, w.outputs[0], 1.0, 0.0, (-650, 400))
    ring = t.math('MULTIPLY', ring, ring, (-500, 400))
    fade = _mr(t, d, 2.0, 36.0, 1.0, 0.0, (-650, 150))
    gq = t.math('FRACT', t.math('DIVIDE', d, 3.0, (-1100, 0)), None, (-950, 0))
    gr = _mr(t, t.math('MINIMUM', gq, t.math('SUBTRACT', 1.0, gq, (-800, -80)), (-650, 0)), 0.0, 0.01, 1.0, 0.0,
             (-500, 0))
    ang = t.math('ARCTAN2', y, x, (-1300, -300))
    a01 = _madd(t, ang, 0.1591549, 0.5, (-1100, -300))
    sq = t.math('FRACT', t.math('MULTIPLY', a01, 12.0, (-950, -300)), None, (-800, -300))
    sk = t.math('MULTIPLY', t.math('MINIMUM', sq, t.math('SUBTRACT', 1.0, sq, (-800, -400)), (-650, -300)),
                t.math('MULTIPLY', d, 6.2832, (-800, -500)), (-500, -300))
    spoke = _mr(t, sk, 0.0, 0.025, 1.0, 0.0, (-350, -300))
    grid = t.math('MULTIPLY', t.math('MAXIMUM', gr, spoke, (-200, -100)), 0.12, (-50, -100))
    sw = _val(t, 'MX Sweep', 0.0, (-1100, -600))
    diff = t.math('FRACT', t.math('SUBTRACT', sw.outputs[0], a01, (-950, -600)), None, (-800, -600))
    trail = _mr(t, diff, 0.0, 0.14, 1.0, 0.0, (-650, -600))
    trail = t.math('MULTIPLY', trail, trail, (-500, -600))
    line = _mr(t, diff, 0.0, 0.004, 1.0, 0.0, (-650, -750))
    sweep = _madd(t, trail, 0.45, line, (-350, -600))
    e = _madd(t, ring, 1.4, t.math('MULTIPLY', sweep, 0.8, (-200, -600)), (-200, 300))
    e = t.math('MULTIPLY', e, fade, (-50, 300))
    e = t.math('ADD', e, t.math('MULTIPLY', grid, fade, (100, -100)), (100, 200))
    glow = _val(t, 'MX Glow', 2.0, (100, 450))
    e = t.math('MULTIPLY', e, glow.outputs[0], (250, 200))
    acc = _rgb(t, 'MX Accent', pal[0], (250, 500))
    # rain ripples: one drop per 0.8 m tile, at its own phase and speed, only where the tile's chance is over 'MX Rain'
    S = 1.25
    px, py = t.math('MULTIPLY', x, S, (-1600, -1000)), t.math('MULTIPLY', y, S, (-1600, -1150))
    cell = _comb(t, t.math('FLOOR', px, None, (-1400, -1000)), t.math('FLOOR', py, None, (-1400, -1150)), 0.0,
                 (-1250, -1050))
    wn = t.node('ShaderNodeTexWhiteNoise', (-1100, -1050), noise_dimensions='3D')
    t.link(cell, wn.inputs['Vector'])
    rc = t.node('ShaderNodeSeparateColor', (-950, -1050))
    t.link(wn.outputs['Color'], rc.inputs[0])
    fx = t.math('SUBTRACT', t.math('FRACT', px, None, (-1250, -1250)), 0.5, (-1100, -1250))
    fy = t.math('SUBTRACT', t.math('FRACT', py, None, (-1250, -1400)), 0.5, (-1100, -1400))
    dd = t.math('SQRT', _madd(t, fx, fx, t.math('MULTIPLY', fy, fy, (-950, -1400)), (-950, -1300)), None, (-800, -1300))
    tm = _val(t, 'MX Time', 0.0, (-1100, -1550))
    ph = t.math('FRACT', _madd(t, tm.outputs[0], _madd(t, rc.outputs['Green'], 0.45, 0.55, (-950, -1550)),
                               rc.outputs['Red'], (-800, -1550)), None, (-650, -1550))
    rad = t.math('ABSOLUTE', t.math('SUBTRACT', dd, t.math('MULTIPLY', ph, 0.45, (-650, -1400)), (-500, -1350)),
                 None, (-350, -1350))
    rip = t.math('MULTIPLY', _mr(t, rad, 0.0, 0.035, 1.0, 0.0, (-200, -1350)),
                 t.math('SUBTRACT', 1.0, ph, (-350, -1500)), (-50, -1400))
    rain = _val(t, 'MX Rain', 0.82, (-650, -1200))
    on = t.math('GREATER_THAN', rc.outputs['Blue'], rain.outputs[0], (-500, -1150))
    bump = t.node('ShaderNodeBump', (150, -1200))
    bump.inputs['Strength'].default_value = 0.35
    bump.inputs['Distance'].default_value = 0.02
    t.link(t.math('MULTIPLY', rip, on, (50, -1250)), bump.inputs['Height'])
    b = _bsdf(t, '#030304', 0.0, 0.05, (600, 0))
    b.inputs['Specular IOR Level'].default_value = 0.5
    t.link(acc.outputs[0], b.inputs['Emission Color'])
    t.link(e, b.inputs['Emission Strength'])
    t.link(bump.outputs['Normal'], b.inputs['Normal'])
    surfaces._out(t, b.outputs[0], (900, 0))
    m['mx_palette'] = bpy.context.scene.get('mx_palette', 'BLOOD')
    return m


@env('FRACTAL', 'Fractal Cathedral', 'CGMatter: Menger-sponge pillars behind the stage, a light trapped among them '
     'beaming through every hole into the fog on the kick, and a black glass floor drawing sonar rings on the beat, '
     'a sweep on every bar and rain ripples on the hats', 'MOD_REMESH')
def _fractal():
    pal = E._pal()
    E._ctrl([('core_power', 3000.0, 0.0, 100000.0, 'The light over the stage (the kick lifts it, W)'),
             ('back_power', 20000.0, 0.0, 300000.0, 'The beams through the gaps between the sponges (bass, W)'),
             ('inner_glow', 900.0, 0.0, 20000.0, 'The light trapped inside each sponge (the kick, W)'),
             ('floor_glow', 2.0, 0.0, 30.0, 'The sonar rings and sweep on the floor'),
             ('ring_spacing', 2.2, 0.2, 20.0, 'How far apart the rings are (one born on every beat, m)'),
             ('rain', 0.82, 0.0, 1.0, 'How few tiles ripple (the hats make more)'),
             ('haze', 0.02, 0.0, 0.2, 'Fog density')])
    _haze()
    _fog_look(anisotropy=0.55)
    _volshadows()
    E._floor(False)
    _house(key=500.0, rims=150.0)
    rnd = random.Random(4)
    bm = bmesh.new()
    side = 5.4
    for k in range(2):                          # a pillar: two sponges stacked
        _menger(bm, (0.0, 0.0, k * side), side, 3, drop=0.04 * k, rnd=rnd)
    me = bpy.data.meshes.new('MX_Env_Sponge')
    bm.to_mesh(me)
    bm.free()
    me.materials.append(E._grime(E._mat('MX_Env_SpongeStone', '#5e5c58', rough=0.82), scale=2.5, dark=0.5))
    for i, a in enumerate((0.0, 36.0, 72.0, 108.0, 144.0, 180.0)):
        r = math.radians(a)
        o = bpy.data.objects.new('MX_Env_Pillar_%d' % i, me)
        E._link(o)
        o.location = (16.0 * math.cos(r), 16.0 * math.sin(r), -1.6)
        o.rotation_euler = (0.0, 0.0, r + rnd.choice((0.0, 0.5, 1.0, 1.5)) * math.pi)
        o.hide_select = True
    # the black glass floor with the sonar
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=60.0)
    fm = _sonar_material(pal)
    fl = _obj_from('MX_Env_Sonar', bm, [fm])
    fl.location = (0.0, 0.0, -1.6)
    nt = fm.node_tree
    _kd(nt.nodes['MX Beat'].outputs[0], 'default_value', 'beat', (), ['beat'])
    _bar_drive(_node_who(fm, nt.nodes['MX Sweep']), 'default_value', 'B - floor(B)')
    _kd(nt.nodes['MX Ring Width'].outputs[0], 'default_value', '0.04 + 0.1 * clamp(kick * kickg, 0, 1.5)', (),
        ['kick'])
    _kd(nt.nodes['MX Glow'].outputs[0], 'default_value', 'floor_glow', ['floor_glow'])
    _kd(nt.nodes['MX Spacing'].outputs[0], 'default_value', 'ring_spacing', ['ring_spacing'])
    _kd(nt.nodes['MX Rain'].outputs[0], 'default_value', 'rain - 0.35 * clamp(hats * hatsg, 0, 1)', ['rain'],
        ['hats'])
    _frame_drive(nt.nodes['MX Time'].outputs[0], 'frame * 0.0417')
    # one light over the stage (on the kick, out of the fog); behind four of the sponges, lights shining through
    # them at the stage (one light shared: one knob), so the fog only lights up through their holes (god rays)
    core = _point('L_Env_Core', 'accent', 3000.0, (0.0, 1.5, 7.5), radius=0.06, fog=0.0)
    _kd(core.data, 'energy', 'core_power * (0.35 + 0.9 * clamp(kick * kickg, 0, 1.5))', ['core_power'], ['kick'])
    d = bpy.data.lights.new('L_Env_Beams', 'SPOT')
    d.color = lin('#ffd2a0')
    d.spot_size, d.spot_blend, d.shadow_soft_size, d.volume_factor = math.radians(12.0), 0.3, 0.03, 1.0
    d.energy = 20000.0
    for i, a in enumerate((54.0, 90.0, 126.0)):          # through the gaps between the sponges
        r = math.radians(a)
        o = bpy.data.objects.new('L_Env_Beam_%d' % i, d)
        E._link(o)
        o.location = (24.0 * math.cos(r), 24.0 * math.sin(r), 4.0)
        o.rotation_euler = (Vector((0.0, -6.0, 3.0)) - Vector(o.location)).to_track_quat('-Z', 'Y').to_euler()
    # his trapped light: one inside each sponge, escaping through its tunnels (patterns on the floor and in the haze)
    for i, pl in enumerate(o2 for o2 in E.env_objects() if o2.name.startswith('MX_Env_Pillar_')):
        lt = _point('L_Env_Inner_%d' % i, 'accent', 900.0, (pl.location.x, pl.location.y, -1.6 + side / 2),
                    radius=0.05, fog=0.35)
        _kd(lt.data, 'energy', 'inner_glow * (0.4 + 0.9 * clamp(kick * kickg, 0, 1.5))', ['inner_glow'], ['kick'])
    _kd(d, 'energy', 'back_power * (0.45 + 0.8 * clamp(bass * bassg, 0, 1.5))', ['back_power'], ['bass'])


# ==================================================================================== Y2K: Black Sun
def _ring_mesh(bm, R, r, seg=128, ring_seg=8):
    """A torus in the XY plane (major radius R, tube radius r)."""
    rows = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        c, s = math.cos(a), math.sin(a)
        row = []
        for j in range(ring_seg):
            b = 2 * math.pi * j / ring_seg
            rr = R + r * math.cos(b)
            row.append(bm.verts.new((rr * c, rr * s, r * math.sin(b))))
        rows.append(row)
    for i in range(seg):
        for j in range(ring_seg):
            a, b = rows[i][j], rows[i][(j + 1) % ring_seg]
            c, d = rows[(i + 1) % seg][(j + 1) % ring_seg], rows[(i + 1) % seg][j]
            bm.faces.new((a, b, c, d))


def _radial_glow_material(name, pal, r0, r1, power=3.5, ring=None):
    """Y2K's eclipse corona: by the distance from the centre (object coordinates), 1 at r0 falling to 0 at r1,
    raised to `power`, times 'MX Glow', in the accent, on a see-through surface. ring = (radius, half width): a
    ring instead (the floor halo)."""
    m, t = _shader(name)
    tc = t.node('ShaderNodeTexCoord', (-900, 0))
    vl = t.node('ShaderNodeVectorMath', (-700, 0), operation='LENGTH')
    t.link(tc.outputs['Object'], vl.inputs[0])
    d = vl.outputs['Value']
    if ring:
        k = _mr(t, t.math('ABSOLUTE', t.math('SUBTRACT', d, ring[0], (-550, 0)), None, (-400, 0)), 0.0, ring[1],
                1.0, 0.0, (-250, 0))
    else:
        k = _mr(t, d, r0, r1, 1.0, 0.0, (-500, 0))
    k = t.math('POWER', k, power, (-100, 0))
    glow = _val(t, 'MX Glow', 1.8, (-100, -200))
    acc = _rgb(t, 'MX Accent', pal[0], (100, 200))
    _see_through(t, acc.outputs[0], t.math('MULTIPLY', k, glow.outputs[0], (100, 0)), (300, 0))
    m['mx_palette'] = bpy.context.scene.get('mx_palette', 'BLOOD')
    return m


def _steel_mesh_material():
    """Y2K's perforated steel: #232427, metallic 0.35, roughness 0.55, a grid of round holes (Voronoi, randomness
    0) that are black, rough and sunk (bump)."""
    m, t = _shader('MX_Env_SteelMesh')
    tc = t.node('ShaderNodeTexCoord', (-900, 0))
    vo = t.node('ShaderNodeTexVoronoi', (-700, 0))
    vo.inputs['Scale'].default_value = 6.0
    vo.inputs['Randomness'].default_value = 0.0
    t.link(tc.outputs['Object'], vo.inputs['Vector'])
    hole = _mr(t, vo.outputs['Distance'], 0.2, 0.3, 1.0, 0.0, (-500, 0))
    b = _bsdf(t, '#232427', 0.35, 0.55, (300, 0))
    t.link(t.mix_rgb(hole, (lin('#232427') + (1.0,)), (0.0, 0.0, 0.0, 1.0), (-200, 200)), b.inputs['Base Color'])
    t.link(_madd(t, hole, 0.45, 0.55, (-200, 0)), b.inputs['Roughness'])
    t.link(_madd(t, hole, -0.35, 0.35, (-200, -150)), b.inputs['Metallic'])
    bump = t.node('ShaderNodeBump', (0, -300))
    bump.inputs['Strength'].default_value = 0.6
    bump.inputs['Distance'].default_value = 0.01
    bump.invert = True
    t.link(hole, bump.inputs['Height'])
    t.link(bump.outputs['Normal'], b.inputs['Normal'])
    surfaces._out(t, b.outputs[0], (600, 0))
    return m


@env('BLACKSUN', 'Black Sun', 'Y2K: an eclipse behind the stage - a black sun in a corona that swells with the '
     'bass, ringed by chrome thorns that step round on every bar - over perforated steel with a glowing halo on '
     'the kick, gridded strip lights drawing edges on the chrome, a near-black void', 'LIGHT_SUN')
def _black_sun():
    pal = E._pal()
    E._ctrl([('corona', 1.8, 0.0, 20.0, 'The corona round the black sun (the bass swells it)'),
             ('rim', 6.0, 0.0, 60.0, 'The thin ring at the edge of the sun (flickers on the hats)'),
             ('halo', 2.5, 0.0, 30.0, 'The halo on the floor round the stage (the kick)'),
             ('strips', 2600.0, 0.0, 40000.0, 'The tall strip lights behind the sides (the snare, W)'),
             ('top', 1200.0, 0.0, 20000.0, 'The soft light above (follows the energy, W)'),
             ('kicker', 700.0, 0.0, 10000.0, 'A low light behind in the accent (the kick, W)'),
             ('haze', 0.0025, 0.0, 0.2, 'Haze density (keep it thin: the void is the picture)')])
    _haze()
    _fog_look(anisotropy=0.5)
    E._floor(False)
    _house(key=500.0, rims=150.0)
    _tint_world(_mix_hex(pal[0], '#000000', 0.95), 1.0)
    R, c = 3.4, 0.22
    sun = Vector((0.0, 13.0, 3.6))
    rot = (math.pi / 2, 0.0, 0.0)                       # discs drawn in XY, stood up to face the camera (-Y)
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, radius=R, segments=96)
    black, t = _shader('MX_Env_SunBlack')
    bb = _bsdf(t, '#000000', 0.0, 1.0, (0, 0))
    bb.inputs['Specular IOR Level'].default_value = 0.0
    surfaces._out(t, bb.outputs[0], (300, 0))
    o = _obj_from('MX_Env_Sun', bm, [black])
    o.location, o.rotation_euler = sun, rot
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, radius=R * (1 + 2 * c), segments=96)
    cm = _radial_glow_material('MX_Env_Corona', pal, R, R * (1 + 2 * c))
    o = _obj_from('MX_Env_Corona', bm, [cm])
    o.location, o.rotation_euler = sun + Vector((0.0, 0.3, 0.0)), rot
    o.visible_shadow = False
    _kd(cm.node_tree.nodes['MX Glow'].outputs[0], 'default_value', 'corona * (0.7 + 1.0 * clamp(bass * bassg, 0, 1.5))',
        ['corona'], ['bass'])
    bm = bmesh.new()
    _ring_mesh(bm, R * 1.004, R * 0.006)
    rm, t = _shader('MX_Env_SunRim')
    acc = _rgb(t, 'MX Accent', pal[0], (-400, 0))
    pale = t.mix_rgb(0.65, acc.outputs[0], (1.0, 1.0, 1.0, 1.0), (-200, 0))
    rg = _val(t, 'MX Glow', 6.0, (-200, -200))
    em = t.node('ShaderNodeEmission', (0, 0))
    t.link(pale, em.inputs['Color'])
    t.link(rg.outputs[0], em.inputs['Strength'])
    surfaces._out(t, em.outputs[0], (200, 0))
    o = _obj_from('MX_Env_SunRim', bm, [rm])
    o.location, o.rotation_euler = sun + Vector((0.0, -0.02, 0.0)), rot
    o.visible_shadow = False
    _kd(rg.outputs[0], 'default_value', 'rim * (0.8 + 0.5 * clamp(hats * hatsg, 0, 1))', ['rim'], ['hats'])
    # chrome thorns round the sun (his halo: an even count, every other one shorter), stepping on each bar
    bm = bmesh.new()
    n = 28
    for i in range(n):
        a = 2 * math.pi * i / n
        L = 2.4 if i % 2 == 0 else 2.4 * 0.45
        rb = 0.12 if i % 2 == 0 else 0.075
        dv = Vector((math.cos(a), math.sin(a), 0.0))
        root = dv * (R * 1.1)
        m4 = Matrix.Translation(root + dv * (L / 2)) @ dv.to_track_quat('Z', 'Y').to_matrix().to_4x4()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=rb, radius2=0.0, depth=L, matrix=m4)
    chrome, t = _shader('MX_Env_BlackChrome')
    cb = _bsdf(t, '#1d1d20', 1.0, 0.07, (0, 0))
    cb.inputs['Coat Weight'].default_value = 1.0
    cb.inputs['Coat Roughness'].default_value = 0.02
    surfaces._out(t, cb.outputs[0], (300, 0))
    th = _obj_from('MX_Env_SunThorns', bm, [chrome], smooth=True)
    th.location = sun + Vector((0.0, -0.05, 0.0))
    th.rotation_mode = 'XYZ'
    th.rotation_euler = rot
    _bar_drive('obj:' + th.name, 'rotation_euler', '(floor(B) + smoothstep(0, 0.12, B - floor(B))) * 0.2243995',
               index=1)
    # perforated steel underfoot, a halo glowing in it round the stage
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=60.0)
    o = _obj_from('MX_Env_SteelFloor', bm, [_steel_mesh_material()])
    o.location = (0.0, 10.0, -1.6)
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, radius=8.8, segments=128)
    hm = _radial_glow_material('MX_Env_FloorHalo', pal, 0.0, 1.0, power=2.0, ring=(7.6, 0.75))
    o = _obj_from('MX_Env_FloorHalo', bm, [hm])
    o.location = (0.0, 0.0, -1.592)
    o.visible_shadow = False
    _kd(hm.node_tree.nodes['MX Glow'].outputs[0], 'default_value', 'halo * (0.6 + 1.6 * clamp(kick * kickg, 0, 1.5))',
        ['halo'], ['kick'])
    # the chrome rig: two gridded strips behind the sides (edge lines), a soft top, a low kicker in the accent
    for sx in (-1, 1):
        a = math.radians(118.0 * sx)
        p = Vector((math.sin(a) * math.cos(math.radians(12)), -math.cos(a) * math.cos(math.radians(12)),
                    math.sin(math.radians(12)))) * 9.6 + Vector((0.0, 0.0, 1.0))
        s = _area('L_Env_Strip_%s' % ('L' if sx < 0 else 'R'), '#f3e9e6', 2600.0, tuple(p), (0.0, 0.0, 1.0),
                  size=0.6, size_y=9.0, spread=90.0, fog=0.12)
        _kd(s.data, 'energy', 'strips * (1 + 0.6 * clamp(snare * snareg, 0, 1.5))', ['strips'], ['snare'])
    top = _area('L_Env_Top', '#f3e9e6', 1200.0, (0.0, 0.0, 11.0), (0.0, 0.0, -1.6), size=7.0, shape='DISK',
                spread=70.0, fog=0.0)
    _kd(top.data, 'energy', 'top * (0.7 + 0.7 * clamp(energy * energyg, 0, 1.2))', ['top'], ['energy'])
    k = _area('L_Env_Kicker', 'accent', 700.0, (-2.5, 7.5, -1.0), (0.0, 0.0, 1.2), size=2.0, fog=0.0)
    _kd(k.data, 'energy', 'kicker * (0.4 + 1.2 * clamp(kick * kickg, 0, 1.5))', ['kicker'], ['kick'])
    gl = _area('L_Env_SunGlow', 'accent', 500.0, tuple(sun + Vector((0.0, -0.5, 0.0))), (0.0, 0.0, 1.0),
               size=2.0 * R, shape='DISK', fog=0.25, spec=0.3)
    _kd(gl.data, 'energy', 'corona * 250 * (0.5 + 0.8 * clamp(bass * bassg, 0, 1.5))', ['corona'], ['bass'])


# ==================================================================================== XVNI: Candle Crypt
def _flame(bm, base, h, r, fzl, seedl, seed):
    """A teardrop flame standing on base: an icosphere pulled up and narrowed toward the tip; the point attribute
    mx_fz runs 0 at its foot to 1 at the tip, the face attribute mx_seed is the candle's."""
    ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.5)
    b = Vector(base)
    for v in ret['verts']:
        x, y, z = v.co
        k = min(max(z + 0.5, 0.0), 1.0)
        nar = 1.0 - 0.75 * k
        v.co = b + Vector((x * nar * r * 2.0, y * nar * r * 2.0, (z * 2.0 + 1.0) * h * 0.5))
        v[fzl] = k
    for f in {f for v in ret['verts'] for f in v.link_faces}:
        f[seedl] = seed


def _flame_material():
    """XVNI's flames under AgX: gold-leaning (red-orange turns salmon on its way to white): white-gold at the foot,
    amber, orange at the tip; each flame flickers on its own (4D noise of its seed, drifting with 'MX Time',
    'MX Flicker' deep, deeper on the hats) and they all swell together with the kick ('MX Swell': slow and small,
    a breathing fire, never a strobe)."""
    m, t = _shader('MX_Env_Flames')
    fz = t.attr('mx_fz', (-900, 200))
    seed = t.attr('mx_seed', (-900, -100))
    col = t.ramp(fz, [(0.0, lin('#fff3c4') + (1.0,)), (0.45, lin('#ffb347') + (1.0,)),
                      (1.0, lin('#ff7a1f') + (1.0,))], (-600, 300))
    tm = _val(t, 'MX Time', 0.0, (-900, -300))
    nz = t.node('ShaderNodeTexNoise', (-600, -100), noise_dimensions='4D')
    nz.inputs['Scale'].default_value = 1.0
    nz.inputs['Detail'].default_value = 2.0
    t.link(_comb(t, t.math('MULTIPLY', seed, 37.0, (-750, -100)), t.math('MULTIPLY', seed, 11.0, (-750, -200)), 0.0,
                 (-650, -150)), nz.inputs['Vector'])
    t.link(tm.outputs[0], nz.inputs['W'])
    flick = _val(t, 'MX Flicker', 0.3, (-600, -350))
    fl = _madd(t, t.math('SUBTRACT', nz.outputs['Fac'], 0.5, (-400, -100)), t.math('MULTIPLY', flick.outputs[0], 2.0,
                                                                                    (-400, -300)), 1.0, (-250, -150))
    fl = t.math('MAXIMUM', fl, 0.0, (-100, -150))
    sw = _val(t, 'MX Swell', 0.8, (-250, -400))
    gl = _val(t, 'MX Glow', 8.0, (-100, -400))
    s = t.math('MULTIPLY', t.math('MULTIPLY', fl, sw.outputs[0], (50, -200)), gl.outputs[0], (200, -200))
    s = t.math('MULTIPLY', s, _madd(t, fz, -0.5, 1.2, (50, -50)), (350, -100))
    em = t.node('ShaderNodeEmission', (500, 100))
    t.link(col.outputs['Color'], em.inputs['Color'])
    t.link(s, em.inputs['Strength'])
    surfaces._out(t, em.outputs[0], (700, 100))
    return m


def _ember_material():
    """The rising embers (MX Env Embers stores how hot each one is in mx_val): a gold-orange emission of their own
    ('MX Ember': not the accent, so a cold accent never turns them blue)."""
    m, t = _shader('MX_Env_Embers')
    v = t.attr('mx_val', (-600, 0))
    gl = _val(t, 'MX Glow', 18.0, (-600, -200))
    col = _rgb(t, 'MX Ember', '#ff9a3c', (-300, 200))
    em = t.node('ShaderNodeEmission', (0, 0))
    t.link(col.outputs[0], em.inputs['Color'])
    t.link(t.math('MULTIPLY', v, gl.outputs[0], (-300, 0)), em.inputs['Strength'])
    surfaces._out(t, em.outputs[0], (200, 0))
    return m


@env('CRYPT', 'Candle Crypt', 'XVNI: stone ledges behind the stage crowded with candles that breathe with the kick, '
     'embers rising through the haze, a broken arch backlit by a cold window that answers the vocals, a warm key '
     'and a cobalt rim that flicks up on the snare - mid-key, like a printed photo', 'LIGHT_POINT')
def _crypt():
    E._ctrl([('flames', 8.0, 0.0, 60.0, 'Candle flames (the kick swells them a little)'),
             ('candle_power', 70.0, 0.0, 2000.0, 'Light each candle cluster throws (W)'),
             ('embers', 18.0, 0.0, 200.0, 'Glow of the rising embers (they flare on the kick)'),
             ('key_power', 2400.0, 0.0, 40000.0, 'The warm key from the front left (energy lifts it, W)'),
             ('rim_power', 6000.0, 0.0, 60000.0, 'The cobalt rim from behind (flicks up on the snare, W)'),
             ('window', 1200.0, 0.0, 20000.0, 'The cold window behind the arch (the vocals, W)'),
             ('haze', 0.016, 0.0, 0.2, 'Haze density')])
    _haze()
    E._wetness(0.2)
    _house(key=600.0, rims=250.0)
    _tint_world('#0b0e1c', 0.8)
    rnd = random.Random(23)
    stone = E._grime(E._mat('MX_Env_CryptStone', '#6b6862', rough=0.85), scale=1.4, dark=0.45)
    # stepped ledges in an arc behind the stage
    bm = bmesh.new()
    a0, a1, seg = math.radians(22.0), math.radians(158.0), 30
    tops = []
    for i in range(4):
        rin, dep = 9.5 + 1.25 * i, 1.25
        top = -1.6 + 0.5 * (i + 1)
        tops.append((rin, dep, top))
        for k in range(seg):
            if rnd.random() < 0.05:
                continue
            a = a0 + (a1 - a0) * (k + 0.5) / seg
            rr = rin + dep / 2
            arc = (a1 - a0) / seg * rr
            hz = top + rnd.uniform(-0.04, 0.03)
            E._box(bm, (rr * math.cos(a), rr * math.sin(a), (hz - 1.6) / 2), (arc * 0.98, dep, hz + 1.6),
                   a - math.pi / 2 + rnd.uniform(-0.02, 0.02))
    _obj_from('MX_Env_Ledges', bm, [stone])
    # floor slabs
    bm = bmesh.new()
    for gx in range(-11, 12):
        for gy in range(-6, 13):
            if rnd.random() < 0.18:
                continue
            x, y = gx * 2.0 + rnd.uniform(-0.08, 0.08), gy * 2.0 + rnd.uniform(-0.08, 0.08)
            E._box(bm, (x, y, -1.6 + rnd.uniform(0.01, 0.05)), (1.88, 1.88, 0.1), rnd.uniform(-0.04, 0.04))
    _obj_from('MX_Env_Slabs', bm, [E._grime(E._mat('MX_Env_Slab', '#2b2a28', rough=0.5), scale=2.4, dark=0.4)])
    # the broken pointed arch behind the ledges
    bm = bmesh.new()
    ya, w, spring = 18.5, 8.4, 6.4
    for x in (-w / 2, w / 2):
        E._box(bm, (x, ya, -1.6 + 4.0), (1.4, 1.4, 8.0))
    E._box(bm, (w / 2 + 1.6, ya - 2.2, -1.25), (1.3, 2.4, 0.7), 0.5)          # a fallen stone
    # an equilateral pointed arch: each half an arc centred on the other side's springing point; the right half fell
    for cx, t_from, t_to, keep in ((w / 2, 180.0, 120.0, 8), (-w / 2, 0.0, 60.0, 3)):
        for j in range(keep):
            ta = math.radians(t_from + (t_to - t_from) * j / 8)
            tb = math.radians(t_from + (t_to - t_from) * (j + 1) / 8)
            E._cyl(bm, (cx + w * math.cos(ta), ya, spring + w * math.sin(ta)),
                   (cx + w * math.cos(tb), ya, spring + w * math.sin(tb)), 0.7, segs=8)
    _obj_from('MX_Env_Arch', bm, [stone])
    # candles in clusters on the ledges, each cluster with its own small warm light
    flames = _flame_material()
    bmw, bmf = bmesh.new(), bmesh.new()
    fzl = bmf.verts.layers.float.new('mx_fz')
    seedl = bmf.faces.layers.float.new('mx_seed')
    clusters = []
    for ci in range(16):
        rin, dep, top = tops[rnd.randrange(4)]
        a = rnd.uniform(a0 + 0.08, a1 - 0.08)
        cc = Vector((math.cos(a), math.sin(a), 0.0)) * (rin + dep * 0.45)
        clusters.append((cc, top))
        for _ in range(rnd.randint(3, 7)):
            p = cc + Vector((rnd.uniform(-0.38, 0.38), rnd.uniform(-0.22, 0.22), 0.0))
            r = rnd.uniform(0.025, 0.06)
            h = rnd.uniform(0.1, 0.55)
            E._cyl(bmw, (p.x, p.y, top), (p.x, p.y, top + h), r, segs=10)
            _flame(bmf, (p.x, p.y, top + h + 0.008), rnd.uniform(0.045, 0.075), r * 0.75, fzl, seedl, rnd.random())
    from .materials import wax_material
    _obj_from('MX_Env_Candles', bmw, [wax_material()])
    fo = _obj_from('MX_Env_Flames', bmf, [flames], smooth=True)
    fo.visible_shadow = False
    nt = flames.node_tree
    _frame_drive(nt.nodes['MX Time'].outputs[0], 'frame * 0.05')
    _kd(nt.nodes['MX Swell'].outputs[0], 'default_value', '0.78 + 0.3 * clamp(kick * kickg, 0, 1.5)', (), ['kick'])
    _kd(nt.nodes['MX Flicker'].outputs[0], 'default_value', '0.25 + 0.35 * clamp(hats * hatsg, 0, 1)', (), ['hats'])
    _kd(nt.nodes['MX Glow'].outputs[0], 'default_value', 'flames', ['flames'])
    for i, (cc, top) in enumerate(clusters):
        o = _point('L_Env_Candle_%d' % i, '#ffb46b', 70.0, (cc.x, cc.y, top + 0.45), radius=0.12, fog=0.25)
        _kd(o.data, 'energy', 'candle_power * (0.78 + 0.3 * clamp(kick * kickg, 0, 1.5))', ['candle_power'],
            ['kick'])
    # embers and ash rising through the haze
    em = _ember_material()
    eo, emod = _gn_piece('MX Env Embers', 'Embers', em, {'Count': 380, 'Width': 22.0, 'Depth': 16.0, 'Height': 9.0,
                                                         'Floor Height': -1.6, 'Rise (m/s)': 0.55, 'Drift': 0.6,
                                                         'Size': 0.022, 'Kick Flare': 1.2},
                         loc=(0.0, 7.0, 0.0), style='ENV_EMBERS')
    _kd(em.node_tree.nodes['MX Glow'].outputs[0], 'default_value', 'embers', ['embers'])
    # his torch-and-moon rig: a big warm key front left, a cobalt rim behind, a violet fill, a cold window
    key = _area('L_Env_Key', '#ffb070', 2400.0, (-9.0, -6.0, 6.5), (0.0, 0.0, 0.5), size=5.0, fog=0.3)
    _kd(key.data, 'energy', 'key_power * (0.85 + 0.3 * clamp(energy * energyg, 0, 1.2))', ['key_power'], ['energy'])
    rim = _spot('L_Env_Rim', '#3d63e6', 6000.0, (5.0, 17.0, 9.0), (0.0, 0.0, 1.0), cone=45.0, blend=0.8, radius=0.3,
                fog=0.8)
    _kd(rim.data, 'energy', 'rim_power * (0.5 + 0.7 * clamp(snare * snareg, 0, 1.5))', ['rim_power'], ['snare'])
    _area('L_Env_Fill', '#4643ad', 250.0, (10.0, -3.0, 4.0), (0.0, 0.0, 1.0), size=6.0, fog=0.0)
    win = _area('L_Env_Window', '#a8c0ff', 1200.0, (0.0, 21.0, 5.0), (0.0, 0.0, 3.0), size=5.0, size_y=7.0,
                fog=1.0)
    _kd(win.data, 'energy', 'window * (0.35 + 0.9 * clamp(vocals * vocalsg, 0, 1.2))', ['window'], ['vocals'])


# ==================================================================================== WOLFS: Tube Graveyard
_TV_BARS = [(0.45, 0.45, 0.45), (0.45, 0.45, 0.0), (0.0, 0.45, 0.45), (0.0, 0.45, 0.0), (0.45, 0.0, 0.45),
            (0.45, 0.0, 0.0), (0.0, 0.0, 0.45)]
_TV_ALIVE, _TV_PICK = (13.0, 0.618034), (29.0, 0.381966)     # alive = fract(s * 13 + bar * 0.618) < the share


def _tv(bm, pos, w, yaw, pitch, roll, uvl, tvl, s):
    """A dead CRT set: a box with its screen inset in the front (material 1, UVs, the set's number mx_tv) and the
    tube's housing behind, turned and tipped, standing at pos (its foot)."""
    h, d = 0.78 * w, 0.85 * w
    n0v, n0f = len(bm.verts), len(bm.faces)
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0.0, 0.0, h / 2)) @
                          Matrix.Diagonal(Vector((w, d, h, 1.0))))
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    front = min(list(bm.faces)[n0f:], key=lambda f: f.normal.y)
    bmesh.ops.inset_individual(bm, faces=[front], thickness=0.09 * w, depth=-0.03 * w)
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    cand = [f for f in list(bm.faces)[n0f:] if f.normal.y < -0.9]
    scr = max(cand, key=lambda f: f.calc_area())
    for f in list(bm.faces)[n0f:]:
        f.material_index = 0
    scr.material_index = 1
    scr[tvl] = s
    _quad_uv(scr, uvl)
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0.0, d * 0.62, h * 0.48)) @
                          Matrix.Diagonal(Vector((0.62 * w, 0.5 * d, 0.6 * h, 1.0))))
    M = Matrix.Translation(pos) @ Matrix.Rotation(yaw, 4, 'Z') @ Matrix.Rotation(pitch, 4, 'X') @ \
        Matrix.Rotation(roll, 4, 'Y')
    bmesh.ops.transform(bm, matrix=M, verts=list(bm.verts)[n0v:])
    scr.normal_update()
    c = scr.calc_center_median()
    return c, scr.normal.copy(), (w * 0.82, h - 0.18 * w)


def _tv_material():
    """The sets' screens (wo1fs: every frame looks broadcast badly). A set is alive when fract(mx_tv x 13 +
    bar x 0.618) is under 'MX Alive' - a different few on every bar - and then shows static, a dull no-signal blue,
    colour bars or green terminal rows (picked the same way); dead sets are black glass. On the biggest hits
    ('MX Hit') every set bursts into static. Kept at 1.4-2.0 ('MX Glow'): brighter clips to a white card under AgX.
    Scan lines on all."""
    m, t = _shader('MX_Env_TVScreens')
    tc = t.node('ShaderNodeTexCoord', (-1900, 0))
    u, v, _ = _sep(t, tc.outputs['UV'], (-1700, 0))
    tv = t.attr('mx_tv', (-1900, -400))
    bar = _val(t, 'MX Bar', 0.0, (-1900, -550))
    tm = _val(t, 'MX Time', 0.0, (-1900, -700))
    share = _val(t, 'MX Alive', 0.35, (-1500, -800))
    hit = _val(t, 'MX Hit', 0.0, (-1500, -950))
    ph = t.math('FRACT', _madd(t, tv, _TV_ALIVE[0], t.math('MULTIPLY', bar.outputs[0], _TV_ALIVE[1], (-1700, -550)),
                               (-1550, -450)), None, (-1400, -450))
    alive = t.math('LESS_THAN', ph, share.outputs[0], (-1250, -500))
    pick = t.math('FRACT', _madd(t, tv, _TV_PICK[0], t.math('MULTIPLY', bar.outputs[0], _TV_PICK[1], (-1700, -650)),
                                 (-1550, -650)), None, (-1400, -650))
    # static: a white noise per pixel cell, new every frame
    cell = _comb(t, t.math('FLOOR', t.math('MULTIPLY', u, 160.0, (-1500, 200)), None, (-1350, 200)),
                 t.math('FLOOR', t.math('MULTIPLY', v, 120.0, (-1500, 50)), None, (-1350, 50)),
                 t.math('ADD', tm.outputs[0], t.math('MULTIPLY', tv, 97.0, (-1500, -100)), (-1350, -100)),
                 (-1200, 100))
    wn = t.node('ShaderNodeTexWhiteNoise', (-1050, 100), noise_dimensions='3D')
    t.link(cell, wn.inputs['Vector'])
    static = t.math('POWER', wn.outputs['Value'], 1.6, (-900, 100))
    # colour bars
    bars = t.ramp(u, [(k / 7.0, c + (1.0,)) for k, c in enumerate(_TV_BARS)], (-1050, 400), 'CONSTANT')
    # green terminal rows
    cx, cy = t.math('MULTIPLY', u, 6.0, (-1500, 700)), t.math('MULTIPLY', v, 14.0, (-1500, 600))
    tcell = _comb(t, t.math('FLOOR', cx, None, (-1350, 700)), t.math('FLOOR', cy, None, (-1350, 600)),
                  _madd(t, tv, 31.0, bar.outputs[0], (-1350, 500)), (-1200, 650))
    tw = t.node('ShaderNodeTexWhiteNoise', (-1050, 650), noise_dimensions='3D')
    t.link(tcell, tw.inputs['Vector'])
    tl = t.math('MULTIPLY', t.math('LESS_THAN', t.math('FRACT', cx, None, (-1050, 850)), tw.outputs['Value'],
                                   (-900, 800)),
                t.math('LESS_THAN', t.math('FRACT', cy, None, (-1050, 500)), 0.6, (-900, 550)), (-750, 700))
    term = _mul_col(t, (lin('#3fa34d') + (1.0,)), _madd(t, tl, 0.95, 0.05, (-600, 700)), (-450, 700))
    blue = (lin('#1d2fa8') + (1.0,))
    c = t.mix_rgb(t.math('LESS_THAN', pick, 0.9, (-450, 500)), term, bars.outputs['Color'], (-300, 600))
    c = t.mix_rgb(t.math('LESS_THAN', pick, 0.72, (-300, 400)), c, blue, (-150, 500))
    c = t.mix_rgb(t.math('LESS_THAN', pick, 0.45, (-150, 300)), c, static, (0, 400))
    c = t.mix_rgb(hit.outputs[0], c, static, (150, 400))
    on = t.math('MAXIMUM', alive, hit.outputs[0], (0, -500))
    sl = _madd(t, t.math('SINE', t.math('MULTIPLY', v, 1507.96, (-300, -700)), None, (-150, -700)), 0.14, 0.86,
               (0, -700))
    glow = _val(t, 'MX Glow', 1.6, (0, -300))
    s = t.math('MULTIPLY', t.math('MULTIPLY', on, sl, (150, -500)), glow.outputs[0], (300, -400))
    b = _bsdf(t, '#040506', 0.0, 0.14, (600, 0))
    t.link(c, b.inputs['Emission Color'])
    t.link(s, b.inputs['Emission Strength'])
    surfaces._out(t, b.outputs[0], (900, 0))
    return m


@env('TUBES', 'Tube Graveyard', 'wo1fs: dead TV sets half sunk in wet ground in black fog; a different few come '
     'alive on every bar (static, no signal, bars, green rows) and every set bursts into static on the biggest '
     'hits, one cold top light breathing with the kick, a dull rim on the snare', 'SEQ_PREVIEW')
def _tubes():
    E._ctrl([('alive', 0.35, 0.0, 1.0, 'Share of the sets alive on each bar'),
             ('screens', 1.6, 0.0, 6.0, 'Screen glow (keep it under 2: brighter turns into a white card)'),
             ('screen_light', 70.0, 0.0, 2000.0, 'Light the nearest live screens throw (W)'),
             ('burst', 1.0, 0.0, 1.0, 'Static bursts on the biggest hits'),
             ('top_power', 3000.0, 0.0, 40000.0, 'The one cold light above (breathes with the kick, W)'),
             ('rim_power', 2500.0, 0.0, 30000.0, 'The dull rim from behind (the snare, W)'),
             ('haze', 0.028, 0.0, 0.2, 'Fog density')])
    _haze()
    _fog_look(anisotropy=0.4, color='#5b5e62')
    E._wetness(0.4)
    _house(key=400.0, rims=100.0)
    rnd = random.Random(31)
    body = E._grime(E._mat('MX_Env_TVBody', '#1e1e1f', rough=0.55), scale=3.0, dark=0.5)
    scr = _tv_material()
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new('UVMap')
    tvl = bm.faces.layers.float.new('mx_tv')
    sets = []
    tries = 0
    while len(sets) < 34 and tries < 2000:
        tries += 1
        a = rnd.uniform(0.0, 2 * math.pi)
        r = rnd.uniform(8.5, 24.0)
        deg = math.degrees(a) % 360.0
        if 235.0 < deg < 305.0 and r < 14.0:      # (keep the view from the camera's side clear)
            continue
        p = Vector((r * math.cos(a), r * math.sin(a), 0.0))
        w = rnd.uniform(0.7, 1.6)
        if any((p - q).length < (w + qw) * 0.8 for q, qw in ((x[0], x[1]) for x in sets)):
            continue
        sets.append((p, w))
    lights = []
    for i, (p, w) in enumerate(sets):
        to_c = math.atan2(-p.y, -p.x)
        yaw = to_c + math.pi / 2 + rnd.uniform(-0.6, 0.6)
        pitch, roll = rnd.uniform(-0.2, 0.12), rnd.uniform(-0.14, 0.14)
        sink = rnd.uniform(0.15, 0.45) * 0.78 * w
        s = rnd.random()
        c, nrm, size = _tv(bm, (p.x, p.y, -1.6 - sink), w, yaw, pitch, roll, uvl, tvl, s)
        lights.append((p.length, i, c, nrm, size, s))
    _obj_from('MX_Env_TVs', bm, [body, scr])
    nt = scr.node_tree
    _bar_drive(_node_who(scr, nt.nodes['MX Bar']), 'default_value', 'floor(B)')
    _frame_drive(nt.nodes['MX Time'].outputs[0], 'frame')
    _kd(nt.nodes['MX Alive'].outputs[0], 'default_value', 'alive', ['alive'])
    hit = 'clamp((kick * kickg * energy * energyg - 0.55) * 4, 0, 1)'
    _kd(nt.nodes['MX Hit'].outputs[0], 'default_value', 'burst * ' + hit, ['burst'], ['kick', 'energy'])
    _kd(nt.nodes['MX Glow'].outputs[0], 'default_value', 'screens * (0.85 + 0.3 * clamp(bass * bassg, 0, 1.2))',
        ['screens'], ['bass'])
    # screens as lights: the nearest few throw their glow when they are alive (the same rule as their pictures)
    for k, (_r, i, c, nrm, size, s) in enumerate(sorted(lights)[:8]):
        o = _area('L_Env_TV_%d' % k, '#c9d6ff', 70.0, tuple(c + nrm * 0.12), tuple(c + nrm * 5.0), size=size[0],
                  size_y=size[1], fog=0.15)
        S = s * _TV_ALIVE[0]
        _bar_drive('data:' + o.name, 'energy',
                   'screen_light * ((((%.6f + floor(B) * %.6f) - floor(%.6f + floor(B) * %.6f)) < alive) + burst * %s)'
                   % (S, _TV_ALIVE[1], S, _TV_ALIVE[1], hit), ['screen_light', 'alive', 'burst'], ['kick', 'energy'])
    top = _spot('L_Env_Top', '#cfe0ff', 3000.0, (0.0, 3.0, 15.0), (0.0, 1.0, -1.6), cone=60.0, blend=0.9, radius=0.3,
                fog=0.7)
    _kd(top.data, 'energy', 'top_power * (0.5 + 0.7 * clamp(kick * kickg, 0, 1.5))', ['top_power'], ['kick'])
    rim = _spot('L_Env_Rim', '#8f9aab', 2500.0, (2.0, 19.0, 5.0), (0.0, 0.0, 1.0), cone=35.0, blend=0.7, radius=0.2,
                fog=0.6)
    _kd(rim.data, 'energy', 'rim_power * (0.25 + 1.0 * clamp(snare * snareg, 0, 1.5))', ['rim_power'], ['snare'])
