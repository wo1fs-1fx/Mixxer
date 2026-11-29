"""v27 sets from the artists' skills (their techniques, not their scenes), registered with envs.py like envs_art's and
the v26 ones (knobs on MX_EnvCtrl, simple-expression drivers on the baked channels, geometry-node pieces from
groups_sets_v27.py: nothing runs at render time and every frame stands on its own). Each brings its own world when it
has a sky, its own ground, its own practicals and its own haze, and leaves the house stage alone: the presets switch it
off and light the set with the artist's rig (viz/rigs.py).

  PALEBLOOD  XVNI: a gothic spire skyline far behind the stage under his violet night gradient, haze cards drifting
             between the towers, lit windows twinkling on the hats, a magenta flood behind the spires on the drops
  STORM      MTR Animation: a cloud bank overhead lit from within by lightning on the snare, a strike to the ground on
             the drop hits, rain falling through it all, a wet ground mirroring the flashes
  TEMPLE     Max Hay: a stone hall of pillars in thin fog, his cold key through the high slots, a slot's own beam
             chasing down the hall a beat each, an amber ring at the far end swelling with the bass, dust in the beams
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import envs as E
from . import surfaces
from .envs_art import _area, _bar_drive, _bsdf, _comb, _drive_input, _flame, _flame_material, _gn_piece, _kd, \
    _madd, _mr, _obj_from, _point, _see_through, _sep, _shader, _spot, _tint_world, _val, _volshadows
from .envs_v26b import _bump, _dust_material, _fog_only_eevee, _glow_ring_material, _noise
from .materials import lin, to_hex

env = E.env

ORDER = ['PALEBLOOD', 'STORM', 'TEMPLE']
GROUPS = [('XVNI', ['PALEBLOOD']), ('MTR Animation', ['STORM']), ('Max Hay', ['TEMPLE'])]
# the camera each set asks for (envs.apply_camera_hint)
CAM = {'PALEBLOOD': {'mode': 1, 'radius': 10.5, 'height': -0.1, 'target_z': 2.4, 'lens': 28.0},
       'STORM': {'mode': 1, 'radius': 10.5, 'height': 0.6, 'target_z': 0.4, 'lens': 24.0},
       'TEMPLE': {'mode': 1, 'radius': 10.5, 'height': -0.5, 'target_z': 1.0, 'lens': 24.0}}
# the grade each set asks for (envs.apply_post_hint)
POST = {
    'PALEBLOOD': {'look': 'AgX - High Contrast', 'exposure': -0.4, 'bloom': 0.3, 'threshold': 0.9,
                  'saturation': 1.0, 'vignette': 0.45, 'grain': 0.55, 'dispersion': 0.008},
    'STORM': {'look': 'AgX - Medium High Contrast', 'bloom': 0.7, 'threshold': 1.0, 'saturation': 1.0,
              'vignette': 0.6, 'grain': 0.3, 'dispersion': 0.012},
    'TEMPLE': {'look': 'AgX - Base Contrast', 'bloom': 0.3, 'threshold': 1.0, 'saturation': 1.08, 'vignette': 0.45,
               'grain': 0.35, 'dispersion': 0.006},
}
PALETTE = {'PALEBLOOD': 'EMBER', 'STORM': 'STEEL', 'TEMPLE': 'EMBER'}

FLOOR = -1.6            # the house floor's height, where every Look stands
GROUND = FLOOR + 0.003  # the sets' grounds: a hair over the house floor (when it shows, it doesn't show through)


# ------------------------------------------------------------------------------------ shared pieces
def _piece(group, name, mat, inputs=None, style='ENV'):
    """A set piece made by one of groups_sets_v27's geometry-node groups on an empty mesh: one that reads the song is
    pointed at it (layers.rewire_all does it again after a bake); the others follow inputs the set drives."""
    from . import groups, layers
    tree = groups.ensure(group)
    me = bpy.data.meshes.new('MX_Env_' + name)
    o = bpy.data.objects.new('MX_Env_' + name, me)
    E._link(o)
    o['mx_style'] = style
    o.hide_select = True
    mod = o.modifiers.new('Mixxer', 'NODES')
    mod.node_group = tree
    layers.set_input(mod, 'Material', mat)
    if layers.data_mods(o):
        layers.wire_data(mod)
    for k, v in (inputs or {}).items():
        try:
            layers.set_input(mod, k, v)
        except Exception as e:
            print('Mixxer set piece %s: %s=%r: %s' % (name, k, v, e))
    return o, mod


def _input_path(mod, name):
    from . import layers
    return layers.input_slot(mod, name).path_from_id('value')


def _volume(name, center, size, color, aniso=0.3, density=None):
    """A box of the set's own haze: Principled Volume, its density a Value node 'MX Density' the set drives (or the
    socket `density` when the shape is made in the shader)."""
    m, t = _shader(name)
    pv = t.node('ShaderNodeVolumePrincipled', (300, 0))
    pv.inputs['Color'].default_value = lin(color) + (1.0,)
    pv.inputs['Anisotropy'].default_value = aniso
    if density is None:
        density = _val(t, 'MX Density', 0.0, (0, -200)).outputs[0]
    t.link(density(t) if callable(density) else density, pv.inputs['Density'])
    out = t.node('ShaderNodeOutputMaterial', (600, 0))
    t.link(pv.outputs[0], out.inputs['Volume'])
    bm = bmesh.new()
    E._box(bm, center, size)
    o = E._mesh_obj(name, bm, m)
    o.display_type = 'BOUNDS'
    o.hide_select = True
    return o, m


def _emit_material(name, color, strength, node='MX Glow'):
    """Plain emission in a fixed colour times a Value node the set drives (lightning)."""
    m, t = _shader(name)
    gl = _val(t, node, strength, (-400, -150))
    em = t.node('ShaderNodeEmission', (-100, 0))
    em.inputs['Color'].default_value = lin(color) + (1.0,)
    t.link(gl.outputs[0], em.inputs['Strength'])
    surfaces._out(t, em.outputs[0], (200, 0))
    return m


# ==================================================================================== XVNI: Paleblood Skyline
# his paleblood preset (xvni_kit.py: the sky gradient and its strength, the fog colour, the plain moon, the spire recipe
# and its lit windows, the atmosphere cards) scaled for a camera ten metres off the stage, looking a little up: the
# towers stand beyond a ledge 12 m behind the stage, their tops between 6 and 30 degrees up, the moon low between them
_PALE = {'zenith': '#120e26', 'horizon': '#3a2e5c', 'ground': '#05040a', 'sky': 0.85, 'fog': '#c8b8ff',
         'ledge': 3.0, 'city': -10.0, 'cam': (0.0, -10.5, -0.1), 'towers': 11, 'near': 26.0, 'far': 95.0,
         'room': 1.35, 'gap': 1.15}
# (v28, the user's review: the spires spaced out and kept clear of the moon - room times its radius either side, its
# whole disc clear - and the terrace brought up to the camera so only the top of the railing shows)
MOON = {'loc': (0.0, 85.0, 19.0), 'radius': 14.0}       # where the moon hangs (the Blood Moon Look and the set's disc)
_MAGENTA = '#ff2a6a'                                   # his magenta_fog rig
_CANDLE = '#ffb35c'


def _sky_gradient(zenith, horizon, ground, strength):
    """His stylised sky as the world: ground / horizon / zenith by the view's elevation (his map -0.15 .. 0.7, the
    horizon at 0.2) on the house world's background and its reflections, 'MX Sky' its strength. The house world comes
    back with the next set (mx_sky: envs._reset_base rebuilds it, and these nodes and their driver go with it)."""
    sc = bpy.context.scene
    w = sc.world
    if w is None or not w.node_tree:
        return None
    t = surfaces._T(w)
    tc = t.node('ShaderNodeTexCoord', (-1400, 700))
    _x, _y, z = _sep(t, tc.outputs['Generated'], (-1200, 700))
    f = _mr(t, z, -0.15, 0.7, 0.0, 1.0, (-1000, 700))
    ramp = t.ramp(f, [(0.0, lin(ground) + (1.0,)), (0.2, lin(horizon) + (1.0,)), (1.0, lin(zenith) + (1.0,))],
                  (-800, 700))
    st = _val(t, 'MX Sky', strength, (-800, 450))
    for n in [n for n in w.node_tree.nodes if n.type == 'BACKGROUND']:
        t.link(ramp.outputs['Color'], n.inputs['Color'])
        t.link(st.outputs[0], n.inputs['Strength'])
    sc['mx_sky'] = 1
    return st


def _stone_ground():
    """His dark stone (#4a4744 to #1e1c1b, roughness 0.9) laid as wet flagstones: Voronoi slabs, each its own tone,
    dark wet joints, and puddles of still water (roughness 0.1) that mirror the sky, the windows and the moon."""
    m, t = _shader('MX_Env_PaleStone')
    co = t.node('ShaderNodeTexCoord', (-1600, 0)).outputs['Object']
    vo = t.node('ShaderNodeTexVoronoi', (-1300, 300))
    vo.feature = 'DISTANCE_TO_EDGE'
    vo.inputs['Scale'].default_value = 0.75
    vo.inputs['Randomness'].default_value = 0.8
    t.link(co, vo.inputs['Vector'])
    vc = t.node('ShaderNodeTexVoronoi', (-1300, 50))
    vc.inputs['Scale'].default_value = 0.75
    vc.inputs['Randomness'].default_value = 0.8
    t.link(co, vc.inputs['Vector'])
    joint = _mr(t, vo.outputs['Distance'], 0.0, 0.035, 0.0, 1.0, (-1100, 300), 'SMOOTHSTEP')      # 0 in a joint
    tone = t.node('ShaderNodeSeparateColor', (-1100, 50))
    t.link(vc.outputs['Color'], tone.inputs[0])
    mott = _noise(t, co, 1.4, 8.0, 0.6, (-1300, -200))
    col = t.mix_rgb(_mr(t, mott, 0.35, 0.68, 0.0, 1.0, (-1100, -200)), lin('#1e1c1b') + (1.0,), lin('#4a4744') + (1.0,),
                    (-900, -100))
    col = t.mix_rgb(1.0, col, _madd(t, tone.outputs['Red'], 0.5, 0.5, (-900, 50)), (-700, -50), blend='MULTIPLY')
    wet = _mr(t, _noise(t, co, 0.12, 5.0, 0.55, (-1300, -450)), 0.58, 0.64, 0.0, 1.0, (-1100, -450), 'SMOOTHSTEP')
    wet = t.math('MAXIMUM', wet, t.math('MULTIPLY', t.math('SUBTRACT', 1.0, joint, (-900, 250)), 0.7, (-750, 250)),
                 (-600, -300))
    col = t.mix_rgb(t.math('MULTIPLY', wet, 0.6, (-500, -300)), col, (0.004, 0.004, 0.005, 1.0), (-400, -50))
    b = _bsdf(t, '#2a2826', 0.0, 0.85, (300, 0))
    t.link(col, b.inputs['Base Color'])
    t.link(_mr(t, wet, 0.0, 1.0, 0.85, 0.1, (-300, -300)), b.inputs['Roughness'])
    hb = _madd(t, t.math('MULTIPLY', _noise(t, co, 9.0, 4.0, 0.6, (-700, -650)), t.math('SUBTRACT', 1.0, wet,
                                                                                        (-700, -800)), (-500, -700)),
               0.4, joint, (-300, -600))
    t.link(_bump(t, hb, 0.25, 0.03, (0, -500)), b.inputs['Normal'])
    surfaces._out(t, b.outputs[0], (600, 0))
    return m


def _low_haze(t):
    """His haze is ground-heavy: 'MX Density' at the city, thinning to a sixth 30 m up (so the moon shows through)."""
    gp = t.node('ShaderNodeNewGeometry', (-700, 0))
    _x, _y, z = _sep(t, gp.outputs['Position'], (-500, 0))
    k = _mr(t, z, _PALE['city'], 30.0, 1.0, 0.16, (-300, 0), 'SMOOTHSTEP')
    d = _val(t, 'MX Density', 0.0035, (-300, -200))
    return t.math('MULTIPLY', k, d.outputs[0], (-100, -100))


def _cone(bm, base, r, h, segs):
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=0.0, depth=h,
                          matrix=Matrix.Translation(Vector(base) + Vector((0.0, 0.0, h / 2))))


def _tower(bm, p, w, h, sh, z0):
    """His tower (p_spires): a body w x w x h, a belfry 0.72 w wide and 0.22 h tall, an eight-sided spire sh tall,
    four pinnacles at the belfry's corners and four buttresses at the body's."""
    E._box(bm, (p.x, p.y, z0 + h / 2), (w, w, h))
    bw, bh = w * 0.72, h * 0.22
    E._box(bm, (p.x, p.y, z0 + h + bh / 2), (bw, bw, bh))
    _cone(bm, (p.x, p.y, z0 + h + bh), bw * 0.62, sh, 8)
    for sx in (-1, 1):
        for sy in (-1, 1):
            _cone(bm, (p.x + sx * w * 0.46, p.y + sy * w * 0.46, z0 + h), w * 0.07, bh * 1.4, 4)
            E._box(bm, (p.x + sx * w * 0.52, p.y + sy * w * 0.52, z0 + h * 0.475), (w * 0.12, w * 0.12, h * 0.95))


def _skyline(rnd, n, near, far, elev, width, lit):
    """Towers placed by where their tops land in the frame (elevation from the camera, degrees), none reaching into
    the moon or the room round it (v28: 'room' x its radius either side), spaced 'gap' x their widths apart; a few lit
    windows on the faces toward the stage (material 1, seeded)."""
    K = _PALE
    cam = Vector(K['cam'])
    mx, my, mz = MOON['loc']
    md = my - cam.y
    m_lat, m_half = mx / md, K['room'] * MOON['radius'] / md
    m_low = (mz - 0.85 * MOON['radius'] - cam.z) / md              # (the moon's lower edge stays clear too)
    z0 = K['city']
    bm = bmesh.new()
    seedl = bm.faces.layers.float.new('mx_seed')
    placed = []
    tries = 0
    while len(placed) < n and tries < 2000:
        tries += 1
        d = rnd.uniform(near, far)
        lat = rnd.uniform(-1.0, 1.0) * math.tan(math.radians(42.0)) * d
        w = rnd.uniform(*width) * (0.6 + 0.4 * d / 40.0)
        e = math.radians(rnd.uniform(*elev) if rnd.random() > 0.2 else rnd.uniform(elev[1], elev[1] + 8.0))
        top = cam.z + d * math.tan(e)
        if abs(lat / d - m_lat) < m_half + w / (2 * d) and math.tan(e) > m_low:
            continue
        p = Vector((cam.x + lat, cam.y + d, 0.0))
        if any((p - q).length < (w + qw) * K['gap'] for q, qw in placed):
            continue
        placed.append((p, w))
        r = rnd.uniform(0.5, 0.9)
        h = (top - z0) / (1.22 + r)
        _tower(bm, p, w, h, h * r, z0)
        for _k in range(rnd.randint(2, 5)):
            if rnd.random() >= lit:
                continue
            n0 = len(bm.faces)
            E._box(bm, (p.x + rnd.uniform(-0.3, 0.3) * w, p.y - (w / 2 + 0.06), z0 + rnd.uniform(0.45, 0.92) * h),
                   (w * 0.12, 0.1, h * 0.06))
            sd = rnd.random()
            bm.faces.ensure_lookup_table()
            for f in list(bm.faces)[n0:]:
                f.material_index = 1
                f[seedl] = sd
    return bm


def _windows_material():
    """His lit windows (candle #ffb35c at 6): each with its own candle flicker (4D noise of its seed drifting with
    'MX Time'), and on the hats a random half of them flare ('MX Hats' how much; the half re-rolled every sixteenth,
    'MX Step')."""
    m, t = _shader('MX_Env_PaleWindows')
    seed = t.attr('mx_seed', (-900, 0))
    tm = _val(t, 'MX Time', 0.0, (-900, -200))
    nz = t.node('ShaderNodeTexNoise', (-650, 0), noise_dimensions='4D')
    nz.inputs['Scale'].default_value = 1.0
    nz.inputs['Detail'].default_value = 1.0
    t.link(_comb(t, t.math('MULTIPLY', seed, 37.0, (-800, 100)), t.math('MULTIPLY', seed, 11.0, (-800, 0)), 0.0,
                 (-700, 50)), nz.inputs['Vector'])
    t.link(tm.outputs[0], nz.inputs['W'])
    flick = _madd(t, nz.outputs['Fac'], 0.8, 0.2, (-450, 0))
    step = _val(t, 'MX Step', 0.0, (-900, -400))
    wn = t.node('ShaderNodeTexWhiteNoise', (-650, -350), noise_dimensions='3D')
    t.link(_comb(t, t.math('MULTIPLY', seed, 53.0, (-800, -300)), step.outputs[0], 0.0, (-700, -350)),
           wn.inputs['Vector'])
    sel = t.math('GREATER_THAN', wn.outputs['Value'], 0.5, (-450, -350))
    hats = _val(t, 'MX Hats', 0.0, (-450, -500))
    flare = _madd(t, t.math('MULTIPLY', sel, hats.outputs[0], (-300, -400)), 1.6, 1.0, (-150, -400))
    gl = _val(t, 'MX Glow', 6.0, (-300, -150))
    st = t.math('MULTIPLY', t.math('MULTIPLY', flick, flare, (0, -100)), gl.outputs[0], (150, -100))
    em = t.node('ShaderNodeEmission', (350, 0))
    em.inputs['Color'].default_value = lin(_CANDLE) + (1.0,)
    t.link(st, em.inputs['Strength'])
    surfaces._out(t, em.outputs[0], (550, 0))
    return m


def _card_material():
    """His atmosphere cards (_m_atmo): a haze sheet densest at the ground ((1 - v)^2.2 x 0.8 + 0.2), its sides and top
    fading, broken by slowly drifting 4D noise ('MX Drift'); its opacity the card's own (object colour alpha) times
    'MX Cards' (the set breathes it with the mix); translucent #8a93b8 with a faint glow of its own, turning toward
    the magenta flood behind it ('MX Flood')."""
    m, t = _shader('MX_Env_PaleCards')
    uv = t.node('ShaderNodeTexCoord', (-1600, 0)).outputs['UV']
    u, v, _w = _sep(t, uv, (-1400, 0))
    haze = _madd(t, t.math('POWER', t.math('SUBTRACT', 1.0, v, (-1200, 200)), 2.2, (-1050, 200)), 0.8, 0.2,
                 (-900, 200))
    edge = t.math('MULTIPLY', t.math('MULTIPLY', _mr(t, u, 0.0, 0.2, 0.0, 1.0, (-1200, 0), 'SMOOTHSTEP'),
                                     _mr(t, u, 0.8, 1.0, 1.0, 0.0, (-1200, -150), 'SMOOTHSTEP'), (-1050, -50)),
                  _mr(t, v, 0.7, 1.0, 1.0, 0.0, (-1200, -300), 'SMOOTHSTEP'), (-900, -100))
    oi = t.node('ShaderNodeObjectInfo', (-1400, -500))
    dr = _val(t, 'MX Drift', 0.0, (-1400, -700))
    nz = t.node('ShaderNodeTexNoise', (-1000, -500), noise_dimensions='4D')
    nz.inputs['Scale'].default_value = 1.6
    nz.inputs['Detail'].default_value = 4.0
    nz.inputs['Roughness'].default_value = 0.55
    t.link(_comb(t, t.math('MULTIPLY', u, 3.0, (-1200, -450)), t.math('MULTIPLY', v, 1.2, (-1200, -550)), 0.0,
                 (-1100, -500)), nz.inputs['Vector'])
    t.link(_madd(t, oi.outputs['Random'], 97.0, dr.outputs[0], (-1200, -700)), nz.inputs['W'])
    mod = t.math('MAXIMUM', _madd(t, t.math('SUBTRACT', nz.outputs['Fac'], 0.5, (-850, -500)), 1.44, 1.0, (-700, -500)),
                 0.0, (-550, -500))
    cards = _val(t, 'MX Cards', 1.0, (-550, -700))
    a = t.math('MULTIPLY', t.math('MULTIPLY', t.math('MULTIPLY', haze, edge, (-700, 100)), mod, (-400, -100)),
               t.math('MULTIPLY', oi.outputs['Alpha'], cards.outputs[0], (-400, -600)), (-250, -200), clamp=True)
    fl = _val(t, 'MX Flood', 0.0, (-700, 400))
    low = t.math('MULTIPLY', fl.outputs[0], t.math('POWER', t.math('SUBTRACT', 1.0, v, (-700, 550)), 1.5, (-550, 550)),
                 (-400, 450))                                  # (the flood glows low, behind the spires)
    col = t.mix_rgb(low, lin('#8a93b8') + (1.0,), lin(_MAGENTA) + (1.0,), (-250, 300))
    tl = t.node('ShaderNodeBsdfTranslucent', (0, 200))
    t.link(col, tl.inputs['Color'])
    em = t.node('ShaderNodeEmission', (0, 50))
    t.link(col, em.inputs['Color'])
    t.link(_madd(t, low, 1.2, 0.35, (-250, 100)), em.inputs['Strength'])
    add = t.node('ShaderNodeAddShader', (200, 150))
    t.link(tl.outputs[0], add.inputs[0])
    t.link(em.outputs[0], add.inputs[1])
    tr = t.node('ShaderNodeBsdfTransparent', (200, -50))
    mx = t.node('ShaderNodeMixShader', (400, 50))
    t.link(a, mx.inputs[0])
    t.link(tr.outputs[0], mx.inputs[1])
    t.link(add.outputs[0], mx.inputs[2])
    surfaces._out(t, mx.outputs[0], (600, 50))
    m.surface_render_method = 'BLENDED'
    return m


def _cards(mat):
    """Three cards standing across the view among the towers (his n = 3, spaced geometrically, the farthest the
    densest), each as wide as the frame there and rising from the city into the sky."""
    K = _PALE
    cy = K['cam'][1]
    out = []
    for k, (y, dens) in enumerate(((16.0, 0.22), (34.0, 0.3), (58.0, 0.38))):
        d = y - cy
        w, top = 2.25 * d, 0.76 * d
        bm = bmesh.new()
        uvl = bm.loops.layers.uv.new('UVMap')
        vs = [bm.verts.new((x, y, z)) for x, z in ((-w / 2, K['city']), (w / 2, K['city']), (w / 2, top),
                                                   (-w / 2, top))]
        f = bm.faces.new(vs)
        for lp, uvv in zip(f.loops, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
            lp[uvl].uv = uvv
        o = _obj_from('MX_Env_PaleCard_%d' % k, bm, [mat])
        o.color = (1.0, 1.0, 1.0, dens)
        o.visible_shadow = False
        o.visible_diffuse = False
        o.visible_volume_scatter = False
        out.append(o)
    return out


def _railing(stone, iron, y, x0, x1):
    """XVNI's iron railings along the ledge: stone posts with pointed caps, spear-tipped bars between."""
    bp, bi = bmesh.new(), bmesh.new()
    n = int((x1 - x0) / 2.6)
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        E._box(bp, (x, y, FLOOR + 0.6), (0.36, 0.36, 1.2))
        _cone(bp, (x, y, FLOOR + 1.2), 0.3, 0.32, 4)
        if i < n:
            nb_ = 15
            for j in range(1, nb_):
                xb = x + (x1 - x0) / n * j / nb_
                E._box(bi, (xb, y, FLOOR + 0.5), (0.028, 0.028, 1.0))
                _cone(bi, (xb, y, FLOOR + 1.0), 0.035, 0.12, 4)
            E._box(bi, (x + (x1 - x0) / n / 2, y, FLOOR + 0.9), ((x1 - x0) / n, 0.03, 0.04))
            E._box(bi, (x + (x1 - x0) / n / 2, y, FLOOR + 0.12), ((x1 - x0) / n, 0.03, 0.04))
    _obj_from('MX_Env_PalePosts', bp, [stone])
    _obj_from('MX_Env_PaleRailing', bi, [iron])


@env('PALEBLOOD', 'Paleblood Skyline', 'XVNI: a terrace of wet flagstones above a gothic city - black spires far '
     'behind the stage in a violet night, haze drifting between them, lit windows twinkling on the hats, the haze '
     'breathing with the mix and a magenta flood rising behind the spires in the build and pulsing with the bass in '
     'the drop; the Blood Moon Look hangs its moon among the spires', 'MOD_BUILD')
def _paleblood():
    from . import layers
    K = _PALE
    blood_moon = any(o.get('mx_style') == 'BLOOD_MOON' for o in layers.layer_objects())
    E._ctrl([('moon', 0.0 if blood_moon else 2.4, 0.0, 20.0, 'A plain moon among the spires (his 2.4; it breathes '
              'with the bass). Off with the Blood Moon Look, which is the moon'),
             ('windows', 6.0, 0.0, 40.0, 'The lit windows (his candle glow)'),
             ('twinkle', 1.0, 0.0, 4.0, 'How much a random half of the windows flare on the hats'),
             ('flood', 60000.0, 0.0, 2000000.0, 'The magenta flood behind the spires: it rises in the build and '
              'pulses with the bass in the drop (W)'),
             ('cards', 1.0, 0.0, 3.0, 'The haze cards between the towers (they breathe with the mix)'),
             ('haze', 0.005, 0.0, 0.05, 'Haze over the city, thick at the ground (it breathes with the mix)'),
             ('sky', 0.85, 0.0, 4.0, 'The night sky (his gradient)')])
    sky = _sky_gradient(K['zenith'], K['horizon'], K['ground'], K['sky'])
    if sky is not None:
        _kd(sky.outputs[0], 'default_value', 'sky', ['sky'])
    rnd = random.Random(4)
    # the terrace: wet flagstones to the ledge, an iron railing along it
    stone = E._grime(E._mat('MX_Env_PaleSpire', '#4a4744', rough=0.9), scale=0.35, dark=0.4)
    bm = bmesh.new()
    E._box(bm, (0.0, (K['ledge'] - 40.0) / 2, GROUND - 0.15), (90.0, K['ledge'] + 40.0, 0.3))
    _obj_from('MX_Env_PaleGround', bm, [_stone_ground()])
    iron = E._mat('MX_Env_PaleIron', '#202124', metal=1.0, rough=0.5)
    _railing(stone, iron, K['ledge'] - 0.3, -30.0, 30.0)
    # the skyline: his 14 towers, then a lower far row
    win = _windows_material()
    for nm, args in (('MX_Env_Spires', (rnd, K['towers'], K['near'], K['far'], (7.0, 24.0), (3.0, 6.5), 0.4)),
                     ('MX_Env_SpiresFar', (rnd, 12, 75.0, 110.0, (3.0, 9.0), (2.5, 5.0), 0.25))):
        _obj_from(nm, _skyline(*args), [stone, win])
    nt = win.node_tree
    _kd(nt.nodes['MX Time'].outputs[0], 'default_value', 'frame * 0.05')
    _kd(nt.nodes['MX Step'].outputs[0], 'default_value', 'floor(beat * 4)', (), ['beat'])
    _kd(nt.nodes['MX Hats'].outputs[0], 'default_value', 'twinkle * clamp(hats * hatsg, 0, 1)', ['twinkle'], ['hats'])
    _kd(nt.nodes['MX Glow'].outputs[0], 'default_value', 'windows', ['windows'])
    # the haze: the cards between the towers and a thin volume over the city, breathing with the mix
    cm = _card_material()
    _cards(cm)
    breath = '(0.3 + 0.85 * clamp(mix * mixg, 0, 1.2))'
    flood_env = ('(clamp(drop * dropg, 0, 1) * (0.55 + 0.45 * clamp(bass * bassg, 0, 1.2)) + '
                 '0.35 * pow(clamp(build * buildg, 0, 1), 4))')
    nt = cm.node_tree
    _kd(nt.nodes['MX Drift'].outputs[0], 'default_value', 'frame * 0.004')
    _kd(nt.nodes['MX Cards'].outputs[0], 'default_value', 'cards * ' + breath, ['cards'], ['mix'])
    _kd(nt.nodes['MX Flood'].outputs[0], 'default_value', 'clamp(flood / 60000, 0, 2) * 0.45 * ' + flood_env,
        ['flood'], ['drop', 'bass', 'build'])
    ho, hm = _volume('MX_Env_PaleHaze', (0.0, 42.0, 15.0), (160.0, 124.0, 54.0), K['fog'], aniso=0.35,
                     density=_low_haze)
    _kd(hm.node_tree.nodes['MX Density'].outputs[0], 'default_value', 'haze * ' + breath, ['haze'], ['mix'])
    # the magenta flood: a wide light low behind the skyline, toward the stage (it lights the haze and the cards)
    fl = _area('L_Env_Flood', _MAGENTA, 0.0, (0.0, 112.0, 2.0), (0.0, 0.0, 6.0), size=70.0, size_y=24.0, fog=1.0,
               spec=0.3)
    _kd(fl.data, 'energy', 'flood * ' + flood_env, ['flood'], ['drop', 'bass', 'build'])
    # the plain moon (his 2.4, #ff8a4a): light over nothing, so with the knob at 0 it is gone
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, radius=MOON['radius'], segments=96)
    mm, t = _shader('MX_Env_PaleMoon')
    mg = _val(t, 'MX Glow', 2.4, (-200, -200))
    _see_through(t, lin('#ff8a4a') + (1.0,), mg.outputs[0], (0, 0))
    mo = _obj_from('MX_Env_PaleMoon', bm, [mm])
    mo.location = Vector(MOON['loc']) + Vector((0.0, 1.5, 0.0))
    mo.rotation_euler = (math.pi / 2, 0.0, 0.0)
    mo.visible_shadow = False
    _kd(mg.outputs[0], 'default_value', 'moon * (0.55 + 0.6 * clamp(bass * bassg, 0, 1.2))', ['moon'], ['bass'])
    _fog_only_eevee()


# ==================================================================================== MTR ANIMATION: Storm
# (his values, mtr.py: the storm world, the cloud bank's colour, the bolt's swatch, the flash lights' colour; the
# flash positions are his five hidden bolts moved up into the bank over the stage: top, bottom, the light, its peak W)
_SKY = (0.006, 0.016, 0.021)
_CLOUD = (0.45, 0.70, 0.76)
_BOLT = (0.254, 0.371, 0.948)
_FLASH = (0.62, 0.76, 1.0)
_HIDDEN = (((13.0, 32.0, 21.0), (11.0, 30.0, 10.0), (12.0, 31.0, 14.0), 14000.0),
           ((4.0, 55.0, 23.0), (6.0, 52.0, 11.0), (5.0, 53.5, 15.0), 26000.0),
           ((24.0, 42.0, 22.0), (20.0, 39.0, 9.0), (22.0, 40.5, 13.0), 40000.0),
           ((-4.0, 26.0, 21.0), (-3.0, 24.0, 10.0), (-3.5, 25.0, 14.0), 20000.0),
           ((-25.0, 46.0, 22.0), (-21.0, 43.0, 10.0), (-23.0, 44.5, 14.0), 30000.0))
_STRIKE = {'top': (-7.0, 40.0, 18.0), 'bottom': (-5.0, 36.0, FLOOR)}
_CLOUDS = {'center': (0.0, 30.0, 15.5), 'size': (140.0, 130.0, 23.0), 'base': 6.0, 'top': 27.0}
_MIST = {'center': (0.0, 14.0, 3.0), 'size': (80.0, 80.0, 9.4)}
# his flicker as a closed form: the channel's envelope (it peaks on the hit and falls about x0.43 a frame; its bleed
# under 0.05 ignored) stretched so the flash holds two frames and dies over three, return strokes every other frame
_FLICK = 'pow(clamp(%s * %sg * 3 - 0.15, 0, 1), 0.8) * (0.55 + 0.45 * fmod(frame, 2))'
_SNARE = _FLICK % ('snare', 'snare')
# the drop hits: the kick in the drop on the bar's first beat (one strike a bar)
_HIT = 'clamp(drop * dropg, 0, 1) * ' + _FLICK % ('kick', 'kick') + ' * ((B - floor(B)) < 0.12)'


def _soft_box(t, p, center, half, edge, loc=(0, 0)):
    """1 inside a box (centre, half sizes in x and y), easing to 0 over `edge` metres at its sides (no hard walls)."""
    x, y, _z = _sep(t, p, (loc[0], loc[1]))
    fx = _mr(t, t.math('ABSOLUTE', t.math('SUBTRACT', x, center[0], (loc[0] + 150, loc[1])), None,
                       (loc[0] + 300, loc[1])), half[0] - edge, half[0], 1.0, 0.0, (loc[0] + 450, loc[1]), 'SMOOTHSTEP')
    fy = _mr(t, t.math('ABSOLUTE', t.math('SUBTRACT', y, center[1], (loc[0] + 150, loc[1] - 150)), None,
                       (loc[0] + 300, loc[1] - 150)), half[1] - edge, half[1], 1.0, 0.0, (loc[0] + 450, loc[1] - 150),
             'SMOOTHSTEP')
    return t.math('MULTIPLY', fx, fy, (loc[0] + 600, loc[1] - 50))


def _cloud_density(t):
    """His cloud bank: big noise (world position stretched 1.7 in height, scale 0.045) plus 0.4 of a finer one,
    crunched 0.50 .. 0.62 (smoothstep), times a band in height (the base, the thinning top), times 'MX Density'
    (thinner than his 0.5: a flash lights it far from the bolt); the wind carries it ('MX Drift', metres); its sides
    fade out, so it never ends in a wall."""
    K = _CLOUDS
    gp = t.node('ShaderNodeNewGeometry', (-1500, 0))
    dr = _val(t, 'MX Drift', 0.0, (-1500, -250))
    p = t.node('ShaderNodeVectorMath', (-1300, 0), operation='ADD')
    t.link(gp.outputs['Position'], p.inputs[0])
    t.link(_comb(t, dr.outputs[0], t.math('MULTIPLY', dr.outputs[0], 0.35, (-1450, -350)), 0.0, (-1350, -250)),
           p.inputs[1])
    st = t.node('ShaderNodeVectorMath', (-1100, 100), operation='MULTIPLY')
    t.link(p.outputs[0], st.inputs[0])
    st.inputs[1].default_value = (1.0, 1.0, 1.7)
    big = _noise(t, st.outputs[0], 0.045, 5.0, 0.6, (-900, 100))
    fine = _noise(t, p.outputs[0], 0.17, 3.0, 0.55, (-900, -100))
    shape = _mr(t, _madd(t, t.math('SUBTRACT', fine, 0.5, (-700, -100)), 0.4, big, (-550, 0)), 0.5, 0.62, 0.0, 1.0,
                (-400, 0), 'SMOOTHSTEP')
    _x, _y, z = _sep(t, gp.outputs['Position'], (-1100, -300))
    band = t.math('MULTIPLY', _mr(t, z, K['base'], K['base'] + 4.0, 0.0, 1.0, (-700, -300), 'SMOOTHSTEP'),
                  _mr(t, z, K['top'] - 11.0, K['top'], 1.0, 0.0, (-700, -450), 'SMOOTHSTEP'), (-550, -350))
    half = (K['size'][0] / 2, K['size'][1] / 2)
    band = t.math('MULTIPLY', band, _soft_box(t, gp.outputs['Position'], K['center'], half, 22.0, (-1300, -600)),
                  (-400, -400))
    d = _val(t, 'MX Density', 0.15, (-400, -250))
    return t.math('MULTIPLY', t.math('MULTIPLY', shape, band, (-250, -100)), d.outputs[0], (-100, -100))


def _mist_density(t):
    """Mist hugging the ground: 'MX Density' at the floor thinning to nothing 6 m up, its sides fading out."""
    gp = t.node('ShaderNodeNewGeometry', (-900, 0))
    _x, _y, z = _sep(t, gp.outputs['Position'], (-700, 0))
    low = _mr(t, z, FLOOR, FLOOR + 6.0, 1.0, 0.0, (-500, 0), 'SMOOTHSTEP')
    side = _soft_box(t, gp.outputs['Position'], _MIST['center'], (_MIST['size'][0] / 2, _MIST['size'][1] / 2), 18.0,
                     (-900, -300))
    d = _val(t, 'MX Density', 0.003, (-300, -250))
    return t.math('MULTIPLY', t.math('MULTIPLY', low, side, (-300, -50)), d.outputs[0], (-100, -100))


def _storm_ground():
    """His wet ground (#050506-ish, puddles of large noise at roughness 0.18 in a 0.55 ground, a fine bump on the dry
    parts) with rain rings in the puddles: one drop per 0.45 m tile at its own phase and pace ('MX Time', seconds),
    a ring running out and fading (CGMatter's ripples)."""
    m, t = _shader('MX_Env_StormGround')
    co = t.node('ShaderNodeTexCoord', (-1900, 0)).outputs['Object']
    puddles = _mr(t, _noise(t, co, 0.08, 6.0, 0.5, (-1600, 300)), 0.48, 0.56, 0.0, 1.0, (-1400, 300))
    fine = _noise(t, co, 2.5, 12.0, 0.65, (-1600, 0))
    x, y, _z = _sep(t, co, (-1700, -400))
    S = 2.2
    px, py = t.math('MULTIPLY', x, S, (-1500, -400)), t.math('MULTIPLY', y, S, (-1500, -550))
    cell = _comb(t, t.math('FLOOR', px, None, (-1350, -400)), t.math('FLOOR', py, None, (-1350, -550)), 0.0,
                 (-1200, -450))
    wn = t.node('ShaderNodeTexWhiteNoise', (-1050, -450), noise_dimensions='3D')
    t.link(cell, wn.inputs['Vector'])
    rc = t.node('ShaderNodeSeparateColor', (-900, -450))
    t.link(wn.outputs['Color'], rc.inputs[0])
    fx = t.math('SUBTRACT', t.math('FRACT', px, None, (-1200, -650)), 0.5, (-1050, -650))
    fy = t.math('SUBTRACT', t.math('FRACT', py, None, (-1200, -800)), 0.5, (-1050, -800))
    dd = t.math('SQRT', _madd(t, fx, fx, t.math('MULTIPLY', fy, fy, (-900, -800)), (-900, -700)), None, (-750, -700))
    tm = _val(t, 'MX Time', 0.0, (-1050, -950))
    ph = t.math('FRACT', _madd(t, tm.outputs[0], _madd(t, rc.outputs['Green'], 0.6, 0.9, (-900, -950)),
                               rc.outputs['Red'], (-750, -950)), None, (-600, -950))
    ring = _mr(t, t.math('ABSOLUTE', t.math('SUBTRACT', dd, t.math('MULTIPLY', ph, 0.42, (-600, -800)), (-450, -750)),
                         None, (-300, -750)), 0.0, 0.03, 1.0, 0.0, (-150, -750))
    rip = t.math('MULTIPLY', t.math('MULTIPLY', ring, t.math('SUBTRACT', 1.0, ph, (-300, -950)), (0, -800)), puddles,
                 (150, -800))
    dry = t.math('SUBTRACT', 1.0, puddles, (-1200, 100))
    height = _madd(t, t.math('MULTIPLY', fine, dry, (-1000, 50)), 0.6, t.math('MULTIPLY', rip, 0.5, (300, -700)),
                   (450, -300))
    b = _bsdf(t, '#050506', 0.0, 0.55, (800, 0))
    b.inputs['Base Color'].default_value = (0.018, 0.021, 0.024, 1.0)
    t.link(_mr(t, puddles, 0.0, 1.0, 0.55, 0.18, (-1200, 300)), b.inputs['Roughness'])
    t.link(_bump(t, height, 0.25, 0.05, (600, -300)), b.inputs['Normal'])
    surfaces._out(t, b.outputs[0], (1100, 0))
    return m


def _rain_material():
    """His rain: pale glassy streaks (base (0.6, 0.66, 0.72), roughness 0.12) with a faint cool glow that the flashes
    lift ('MX Glow')."""
    m, t = _shader('MX_Env_Rain')
    b = _bsdf(t, '#000000', 0.0, 0.12, (300, 0))
    b.inputs['Base Color'].default_value = (0.6, 0.66, 0.72, 1.0)
    b.inputs['Emission Color'].default_value = (0.55, 0.66, 0.78, 1.0)
    gl = _val(t, 'MX Glow', 0.04, (0, -200))
    t.link(gl.outputs[0], b.inputs['Emission Strength'])
    surfaces._out(t, b.outputs[0], (600, 0))
    return m


def _flash_light(name, loc, radius, fog=1.0):
    return _point(name, to_hex(_FLASH), 0.0, loc, radius=radius, fog=fog)


@env('STORM', 'Storm', 'MTR Animation: a storm over the stage - a cloud bank lit from within by lightning on the '
     'snare, a bolt striking the ground behind the stage on the drop hits, rain falling through it all at its own '
     'pace and slanting with the bass, a wet ground mirroring every flash', 'MOD_PARTICLES')
def _storm():
    E._ctrl([('flash', 1.0, 0.0, 10.0, "The lightning in the clouds on the snare (1: MTR's flashes, 14 to 40 kW)"),
             ('strike', 60000.0, 0.0, 600000.0, 'The strike on the drop hits: a bolt to the ground behind the stage, '
              'once a bar, and its flash (W)'),
             ('bolts', 1.0, 0.0, 4.0, 'How bright the bolts are (0 hides them: only their flashes light the clouds)'),
             ('clouds', 0.15, 0.0, 3.0, "The cloud bank's density"),
             ('moon', 1.2, 0.0, 5.0, 'A dim moon behind the clouds, so the bank shows between the flashes'),
             ('rain', 1.0, 0.0, 1.0, 'How much of the rain falls (all of it in the drop)'),
             ('wind', 0.12, -1.0, 1.0, "The rain's slant (the bass gusts it)"),
             ('rain_glow', 1.0, 0.0, 10.0, 'How brightly the flashes catch the rain'),
             ('mist', 0.003, 0.0, 0.1, 'Mist low over the ground (the flashes light it)')])
    _tint_world(to_hex(_SKY), 1.0)
    # the ground
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=120.0)
    g = _obj_from('MX_Env_StormGround', bm, [_storm_ground()])
    g.location = (0.0, 20.0, GROUND)
    _kd(g.active_material.node_tree.nodes['MX Time'].outputs[0], 'default_value', 'frame * 0.0417')
    # the cloud bank and the mist under it
    K = _CLOUDS
    co, cm = _volume('MX_Env_Clouds', K['center'], K['size'], to_hex(_CLOUD), aniso=0.3, density=_cloud_density)
    nt = cm.node_tree
    _kd(nt.nodes['MX Density'].outputs[0], 'default_value', 'clouds', ['clouds'])
    _kd(nt.nodes['MX Drift'].outputs[0], 'default_value', 'frame * 0.03')
    mo, mm = _volume('MX_Env_Mist', _MIST['center'], _MIST['size'], to_hex((0.6, 0.72, 0.78)), aniso=0.3,
                     density=_mist_density)
    _kd(mm.node_tree.nodes['MX Density'].outputs[0], 'default_value', 'mist', ['mist'])
    # lightning inside the bank: five bolts and their flashes, one place a beat, firing on the snare
    lm = _emit_material('MX_Env_Lightning', to_hex(_BOLT), 12.0)
    _kd(lm.node_tree.nodes['MX Glow'].outputs[0], 'default_value', '12 * bolts', ['bolts'])
    for k, (top, bot, lp, peak) in enumerate(_HIDDEN):
        o, mod = _piece('MX Env Bolt', 'Bolt_%d' % k, lm, {'Top': top, 'Bottom': bot, 'Points': 64, 'Branches': 3,
                                                          'Branch Points': 20, 'Radius': 0.06, 'Seed': 7 + 13 * k},
                        style='ENV_BOLT')
        o.visible_shadow = False
        slot = '(fmod(floor(beat), 5) == %d)' % k
        _drive_input(o, mod, 'Strike', '%s * %s * (bolts > 0)' % (_SNARE, slot), ['bolts'], ['snare', 'beat'])
        _drive_input(o, mod, 'Shape', 'floor(beat) * 1.37 + %d' % (5 * k), (), ['beat'])
        lt = _flash_light('L_Env_Flash_%d' % k, lp, 3.0)
        _kd(lt.data, 'energy', 'flash * %.0f * %s * %s' % (peak, _SNARE, slot), ['flash'], ['snare', 'beat'])
    # the strike on the drop hits: a bolt to the ground, its light there, in the cloud above it and over the stage
    sm = _emit_material('MX_Env_StrikeBolt', to_hex(_BOLT), 30.0)
    _kd(sm.node_tree.nodes['MX Glow'].outputs[0], 'default_value', '30 * bolts', ['bolts'])
    o, mod = _piece('MX Env Bolt', 'Strike', sm, {'Top': _STRIKE['top'], 'Bottom': _STRIKE['bottom'], 'Points': 110,
                                                   'Branches': 6, 'Branch Points': 30, 'Wander': 0.22, 'Kinks': 2.6,
                                                   'Radius': 0.12, 'Seed': 3}, style='ENV_BOLT')
    o.visible_shadow = False
    _bar_drive('obj:' + o.name, _input_path(mod, 'Strike'), '1.5 * %s * (bolts > 0)' % _HIT, ['bolts'],
               ['drop', 'kick'])
    _drive_input(o, mod, 'Shape', 'floor(beat) * 0.61', (), ['beat'])
    bx, by, _bz = _STRIKE['bottom']
    for nm, loc, r, share in (('L_Env_Strike', (bx, by - 1.0, 1.0), 1.0, 1.0),
                              ('L_Env_StrikeCloud', (bx - 1.0, by + 3.0, 12.0), 4.0, 0.5),
                              ('L_Env_StrikeStage', (0.0, 4.0, 10.0), 2.0, 0.15)):
        lt = _flash_light(nm, loc, r)
        _bar_drive('data:' + lt.name, 'energy', 'strike * %.2f * %s' % (share, _HIT), ['strike'], ['drop', 'kick'])
    # rain: a steady fall over the stage, heavier in the drop, slanting as the bass gusts; the flashes catch it
    rm = _rain_material()
    ro, rmod = _piece('MX Env Rain', 'Rain', rm, {'Count': 6000, 'Width': 40.0, 'Depth': 36.0, 'Height': 18.0,
                                                  'Floor Height': FLOOR, 'Speed': 9.0, 'Streak': 0.45,
                                                  'Thickness': 0.004, 'Seed': 5}, style='ENV_RAIN')
    ro.location = (0.0, 11.0, 0.0)                  # (from 3.5 m in front of the camera: none blurs the lens)
    ro.visible_shadow = False
    _drive_input(ro, rmod, 'Share', 'rain * (0.55 + 0.45 * clamp(drop * dropg, 0, 1))', ['rain'], ['drop'])
    _drive_input(ro, rmod, 'Wind', 'wind * (0.6 + 0.8 * clamp(bass * bassg, 0, 1.2))', ['wind'], ['bass'])
    _kd(rm.node_tree.nodes['MX Glow'].outputs[0], 'default_value',
        'rain_glow * (0.04 + 0.6 * %s + 1.2 * clamp(drop * dropg, 0, 1) * %s)' % (_SNARE, _FLICK % ('kick', 'kick')),
        ['rain_glow'], ['snare', 'drop', 'kick'])
    # between the flashes: his dim moon behind the clouds (it shows the bank's shape)
    mn = E._sunlight('L_Env_Moon', to_hex((0.55, 0.72, 0.85)), 1.2, (0.26, -0.33, -0.91), fog=1.0)
    mn.data.angle = math.radians(12.0)
    _kd(mn.data, 'energy', 'moon', ['moon'])
    _fog_only_eevee()



# ==================================================================================== MAX HAY: Temple Hall
# his temple hall (generators.add_colonnade, scenes._build_temple_hall) at his size, moved so his camera's place is
# ours (his y - 11.5, z - 1.6): 36 x 16 x 13, 11 pillars a side, the left wall slotted high between mullions (11 slots,
# a pillar's length each), a platform and stairs at the far end, his amber ring above them
_HALL = {'L': 36.0, 'W': 16.0, 'H': 13.0, 't': 0.6, 'y0': -13.5, 'n': 11, 'pillar': 1.33, 'ph': 9.5, 'px': 5.4}
_COOL = (0.6514, 0.7605, 1.0)          # his COOL
_AMBER = (1.0, 0.4233, 0.0908)         # his Glow Ring Amber
_KEY = {'target': (0.0, 2.5, -0.1), 'az': -120.0, 'el': 34.0, 'dist': 34.0}


def _toward(az, el):
    """His direction_from_angles: from the target toward the light (azimuth 0 = the camera's side, -90 = left)."""
    a, e = math.radians(az), math.radians(el)
    return Vector((math.cos(e) * math.sin(a), -math.cos(e) * math.cos(a), math.sin(e)))


def _mh_surface(name, dark, light, scale, puddles=0.0, rough=(0.55, 0.92), bump=0.3, speckle=0.22):
    """His MH Surface, the parts that read in a dark hall: a mottle of noise times a Voronoi speckle between a dark
    and a light colour (linear), large soft patches over it, roughness from the same noise, a bump; with puddles,
    patches of still water (roughness 0.05, darker) that mirror the beams and the ring."""
    m, t = _shader(name)
    co = t.node('ShaderNodeTexCoord', (-1700, 0)).outputs['Object']
    sc = t.node('ShaderNodeVectorMath', (-1500, 0), operation='SCALE')
    t.link(co, sc.inputs[0])
    sc.inputs['Scale'].default_value = scale
    p = sc.outputs[0]
    nz = _noise(t, p, 3.0, 12.0, 0.65, (-1300, 200))
    vo = t.node('ShaderNodeTexVoronoi', (-1300, -50))
    vo.inputs['Scale'].default_value = 9.0
    t.link(p, vo.inputs['Vector'])
    pat = t.mix_rgb(speckle, nz, t.math('MULTIPLY', nz, vo.outputs['Distance'], (-1100, -50)), (-950, 100))
    pat = _mr(t, pat, 0.16, 0.82, 0.2, 0.8, (-800, 100))
    col = t.mix_rgb(pat, tuple(dark) + (1.0,), tuple(light) + (1.0,), (-600, 200))
    mac = _mr(t, _noise(t, co, 0.25, 3.0, 0.5, (-1100, 400)), 0.3, 0.7, 0.7, 1.3, (-800, 400), 'SMOOTHSTEP')
    col = t.mix_rgb(1.0, col, mac, (-450, 250), blend='MULTIPLY')
    r = _mr(t, nz, 0.3, 0.7, rough[0], rough[1], (-600, -150))
    hb = t.math('MULTIPLY', _noise(t, p, 14.0, 6.0, 0.6, (-1100, -350)), bump, (-800, -350))
    if puddles > 0.0:
        wet = _mr(t, _noise(t, co, 0.4, 8.0, 0.6, (-1100, -600)), 0.75 - 0.4 * puddles - 0.02,
                  0.75 - 0.4 * puddles + 0.02, 0.0, 1.0, (-800, -600), 'SMOOTHSTEP')
        col = t.mix_rgb(t.math('MULTIPLY', wet, 0.45, (-450, -500)), col, (0.0, 0.0, 0.0, 1.0), (-300, 150))
        r = _madd(t, wet, t.math('SUBTRACT', 0.05, r, (-450, -250)), r, (-300, -150))
        hb = t.math('MULTIPLY', hb, t.math('SUBTRACT', 1.0, wet, (-600, -700)), (-450, -400))
    b = _bsdf(t, '#202020', 0.0, 0.7, (300, 0))
    t.link(col, b.inputs['Base Color'])
    t.link(r, b.inputs['Roughness'])
    b.inputs['Specular IOR Level'].default_value = 0.35
    t.link(_bump(t, hb, 0.6, 0.02, (0, -400)), b.inputs['Normal'])
    surfaces._out(t, b.outputs[0], (600, 0))
    return m


def _bevel_box(bm, center, size, w):
    """A box with its edges bevelled (his pillars' 15 mm bevel)."""
    before = set(bm.verts)
    E._box(bm, center, size)
    vs = [v for v in bm.verts if v not in before]
    es = list({e for v in vs for e in v.link_edges})
    bmesh.ops.bevel(bm, geom=es + vs, offset=w, segments=2, profile=0.5, affect='EDGES', clamp_overlap=True)


def _annulus(bm, r0, r1, depth, segs=64):
    """His ring frame: a thick ring round the Y axis (inner r0, outer r1, depth along Y)."""
    rows = []
    for i in range(segs):
        a = 2 * math.pi * i / segs
        c, s_ = math.cos(a), math.sin(a)
        rows.append([bm.verts.new((r * c, y, r * s_)) for r, y in ((r0, -depth / 2), (r1, -depth / 2),
                                                                      (r1, depth / 2), (r0, depth / 2))])
    for i in range(segs):
        a, b = rows[i], rows[(i + 1) % segs]
        for j in range(4):
            bm.faces.new((a[j], a[(j + 1) % 4], b[(j + 1) % 4], b[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


@env('TEMPLE', 'Temple Hall', 'Max Hay: a long stone hall of pillars in thin fog - his cold key falling through the '
     'high slots, each slot throwing its own beam in turn so the god rays chase down the hall a beat each, an amber '
     'ring above the stairs at the far end swelling with the bass, fire bowls, dust in the beams, a wet floor '
     'mirroring it all', 'LIGHT_SPOT')
def _temple():
    K = _HALL
    E._ctrl([('key', 1200000.0, 0.0, 30000000.0, 'His cold key through the high slots, from 34 m (his 3 MW is '
              'brighter: room for the Look) (W)'),
             ('chase', 0.35, 0.0, 2.0, "Each slot's own beam, crisper than the key (his supporting beams: a quarter "
              'of it), one slot a beat, chasing down the hall'),
             ('ring', 10.0, 0.0, 60.0, 'The amber ring at the far end (swells with the bass)'),
             ('ring_light', 1.0, 0.0, 10.0, "The ring's light on the hall and in the fog (his glow twins)"),
             ('fire', 1.0, 0.0, 4.0, 'The fire bowls by the stairs'),
             ('fill', 35.0, 0.0, 2000.0, 'A big dim cool fill: no fog, no reflections (W)'),
             ('dust', 1.0, 0.0, 4.0, 'How big the dust specks are'),
             ('haze', 0.0035, 0.0, 0.1, "Fog in the hall (his 0.006, with the rig's fog on top)")])
    _volshadows()
    L, W, H, t, y0 = K['L'], K['W'], K['H'], K['t'], K['y0']
    fl = GROUND
    stone = _mh_surface('MX_Env_TempleStone', (0.045, 0.045, 0.045), (0.22, 0.22, 0.21), 1.4)   # (his light 0.30)
    floor = _mh_surface('MX_Env_TempleFloor', (0.0423, 0.0343, 0.0252), (0.12, 0.115, 0.105), 1.2, puddles=0.65,
                        rough=(0.35, 0.8), bump=0.2)
    yc = y0 + L / 2
    # the shell: floor, ceiling, the far wall, the right wall, the left wall slotted high between 12 mullions
    bm = bmesh.new()
    E._box(bm, (0.0, yc, fl - t / 2), (W + 2 * t, L + 2 * t, t))
    _obj_from('MX_Env_TempleFloor', bm, [floor])
    bm = bmesh.new()
    E._box(bm, (0.0, yc, fl + H + t / 2), (W + 2 * t, L + 2 * t, t))
    E._box(bm, (0.0, y0 + L + t / 2, fl + H / 2), (W, t, H))
    E._box(bm, (W / 2 + t / 2, yc, fl + H / 2), (t, L, H))
    xl = -W / 2 - t / 2
    lo, hi = K['ph'] * 0.62, K['ph'] + 1.2
    E._box(bm, (xl, yc, fl + lo / 2), (t, L, lo))
    E._box(bm, (xl, yc, fl + (hi + H) / 2), (t, L, H - hi))
    step = (L - 3.2) / (K['n'] - 1)
    ys = [y0 + 1.6 + step * i for i in range(K['n'])]
    for y in [ys[0] - step / 2] + [y + step / 2 for y in ys]:
        E._box(bm, (xl, y, fl + (lo + hi) / 2), (t, 0.6, hi - lo))
    for sx in (-1, 1):
        for y in ys:
            _bevel_box(bm, (sx * K['px'], y, fl + K['ph'] / 2), (K['pillar'], K['pillar'], K['ph']), 0.015)
        E._box(bm, (sx * K['px'], yc - 0.4, fl + K['ph'] + 0.45), (1.3, L - 2.4, 0.9))
    E._box(bm, (0.0, y0 + L - 1.8, fl + 0.51), (11.0, 3.4, 1.02))           # the platform and his six stairs
    for i in range(6):
        h = 0.17 * (i + 1)
        E._box(bm, (0.0, y0 + L - 4.46 + i * 0.32 + 0.16, fl + h / 2), (8.0, 0.32, h))
    fy = y0 + 28.4                                                         # (his fire bowls: y 26.4 in his hall)
    for sx in (-1, 1):                                                     # the fire bowls' stands
        E._box(bm, (sx * 2.6, fy, fl + 0.42), (0.42, 0.42, 0.84))
    _obj_from('MX_Env_TempleHall', bm, [stone])
    # his amber ring above the stairs: a stone frame and a glowing band, its glow twins (on the stage, in the fog)
    rc = Vector((0.0, y0 + 32.9, fl + 4.2))
    R = 2.35
    bm = bmesh.new()
    _annulus(bm, R * 1.05, R * 1.4, 0.9)
    fr = _obj_from('MX_Env_TempleRingFrame', bm, [stone])
    fr.location = rc
    rm = _glow_ring_material('MX_Env_TempleRing', to_hex(_AMBER), R, inner=0.8, outer=0.92, soft=0.06)
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, radius=R * 1.12, segments=96)
    ro = _obj_from('MX_Env_TempleRing', bm, [rm])
    ro.location, ro.rotation_euler = rc - Vector((0.0, 0.05, 0.0)), (math.pi / 2, 0.0, 0.0)
    ro.visible_shadow = False
    bass = 'clamp(bass * bassg, 0, 1.2)'
    _kd(rm.node_tree.nodes['MX Glow'].outputs[0], 'default_value', 'ring * (0.45 + 0.75 * %s)' % bass, ['ring'],
        ['bass'])
    area = (2 * R * 1.12) ** 2
    for nm, share, fog, r_ in (('L_Env_RingLight', 0.15, 0.0, R), ('L_Env_RingFog', 0.15 * 0.15, 1.0, R)):
        lt = _point(nm, to_hex(_AMBER), 0.0, tuple(rc - Vector((0.0, 0.6, 0.0))), radius=r_ * 0.7, fog=fog,
                    spec=0.0 if fog else 1.0, diff=0.0 if fog else 1.0)
        _kd(lt.data, 'energy', 'ring_light * %.1f * (0.45 + 0.75 * %s)' % (100.0 * area * share, bass), ['ring_light'],
            ['bass'])
    # fire bowls by the stairs: his fire (height 0.5, 60 W) as XVNI's flames, flickering on their own
    bmw, bmf = bmesh.new(), bmesh.new()
    fzl = bmf.verts.layers.float.new('mx_fz')
    seedl = bmf.faces.layers.float.new('mx_seed')
    rnd = random.Random(9)
    for sx in (-1, 1):
        bmesh.ops.create_cone(bmw, cap_ends=True, segments=16, radius1=0.22, radius2=0.42, depth=0.22,
                              matrix=Matrix.Translation((sx * 2.6, fy, fl + 0.95)))
        for _k in range(6):
            p = Vector((sx * 2.6 + rnd.uniform(-0.2, 0.2), fy + rnd.uniform(-0.2, 0.2), fl + 1.03))
            _flame(bmf, p, rnd.uniform(0.25, 0.5), rnd.uniform(0.07, 0.13), fzl, seedl, rnd.random())
    _obj_from('MX_Env_TempleBowls', bmw, [E._mat('MX_Env_TempleBronze', '#3a2a1c', metal=0.8, rough=0.45)])
    flames = _flame_material()
    fo = _obj_from('MX_Env_TempleFlames', bmf, [flames], smooth=True)
    fo.visible_shadow = False
    nt = flames.node_tree
    _kd(nt.nodes['MX Time'].outputs[0], 'default_value', 'frame * 0.06')
    _kd(nt.nodes['MX Swell'].outputs[0], 'default_value', '0.8', ())
    _kd(nt.nodes['MX Flicker'].outputs[0], 'default_value', '0.35', ())
    _kd(nt.nodes['MX Glow'].outputs[0], 'default_value', 'fire * 6', ['fire'])
    for sx in (-1, 1):
        lt = _point('L_Env_Fire_%s' % ('L' if sx < 0 else 'R'), '#ffb46b', 60.0, (sx * 2.6, fy, fl + 1.5),
                    radius=0.15, fog=0.4)
        _kd(lt.data, 'energy', 'fire * 60 * (0.85 + 0.1 * sin(frame * 1.7 + %d) + 0.06 * sin(frame * 4.3 + 1))'
            % (2 if sx < 0 else 5), ['fire'])
    # his key: a distant, narrow, cold spot from behind on the left, through the slots into the fog
    tgt = Vector(_KEY['target'])
    dv = _toward(_KEY['az'], _KEY['el'])
    key = _spot('L_Env_Key', to_hex(_COOL), 0.0, tuple(tgt + dv * _KEY['dist']), tuple(tgt), cone=26.0, blend=1.0,
                radius=1.6, fog=1.0)
    _kd(key.data, 'energy', 'key', ['key'])
    # a slot's own beam, a quarter to a fifth of the key (his supporting beams), one slot a beat down the hall: lit on
    # its beat (k = fmod(floor(beat), 11)) and fading over the next two
    zs = fl + (lo + hi) / 2
    cam = Vector((0.0, -CAM['TEMPLE']['radius'], CAM['TEMPLE']['height']))
    for k, y in enumerate(ys):
        c = Vector((xl, y, zs))
        land = c - dv * ((zs - fl) / dv.z)                     # where the beam reaches the floor
        d_in = 20.0
        dist = d_in + (land - c).length
        share = (dist / _KEY['dist']) ** 2                     # (a spot's light falls with the square of the distance)
        # a beam passing close to the camera lights the fog over the whole picture: it lights the hall, less the fog
        f = max(0.0, min(1.0, (cam - c).dot(land - c) / (land - c).length_squared))
        near = (c + (land - c) * f - cam).length
        lt = _spot('L_Env_Slot_%d' % k, to_hex(_COOL), 0.0, tuple(c + dv * d_in), tuple(land), cone=14.0, blend=0.35,
                   radius=0.12, fog=max(0.12, min(1.0, (near - 3.0) / 6.0)))
        ph = 'fmod(beat - %d + 1100, 11)' % k
        _kd(lt.data, 'energy', 'key * chase * %.3f * smoothstep(0, 0.08, %s) * pow(max(1 - %s * 0.5, 0), 2)'
            % (share, ph, ph), ['key', 'chase'], ['beat'])
    fi = _area('L_Env_Fill', to_hex(_COOL), 35.0, (0.0, y0 + 1.5, fl + 4.5), (0.0, 6.0, fl + 1.0), size=6.0,
               fog=0.0, spec=0.0)
    fi.visible_camera = False
    _kd(fi.data, 'energy', 'fill', ['fill'])
    # his fog in the hall and his dust (the embers piece, slow and cold, lit only where the beams fall)
    ho, hm = _volume('MX_Env_TempleFog', (0.0, yc, fl + H / 2), (W - 0.02, L - 0.02, H + 0.2), '#ffffff', aniso=0.6)
    _kd(hm.node_tree.nodes['MX Density'].outputs[0], 'default_value', 'haze', ['haze'])
    du, dmod = _gn_piece('MX Env Embers', 'TempleDust', _dust_material(),
                         {'Count': 800, 'Width': 14.0, 'Depth': 30.0, 'Height': 10.0, 'Floor Height': fl,
                          'Rise (m/s)': 0.03, 'Drift': 0.8, 'Size': 0.01, 'Kick Flare': 0.0},
                         loc=(0.0, yc - 1.0, 0.0), style='ENV_EMBERS')
    du.visible_shadow = False
    _drive_input(du, dmod, 'Size', '0.01 * dust', ['dust'])
    _fog_only_eevee()


def relink():
    """After a song is baked: nothing more to do here (the bar-counting drivers of these sets are envs_art's
    _bar_drive records, which envs_art.relink() counts again)."""
