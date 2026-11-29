"""v26 sets: the artists' rooms, rows and the wormhole (their techniques, not their scenes), registered with envs.py
like envs_art's (knobs on MX_EnvCtrl, simple-expression drivers on the baked channels, geometry-node pieces reading the
song's data: nothing runs at render time; every frame stands on its own).

  WORMHOLE      MTR Animation: five volumetric nebula sleeves twisting into a white core round the stage
  DATACORRIDOR  Max Hay: an endless dark-metal corridor lined with LED-rain panels gliding past, a cold ring at the end
  GRAVES        XVNI: two rows of marble headstones gliding past into teal fog, a glow low at the end of the rows
  MONITORS      Max Hay: a concrete room in fog, a bank of monitors showing the spectrum, a warm beam through bars
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import envs as E
from . import surfaces
from .envs_art import (_area, _bsdf, _comb, _drive_input, _fog_look, _gn_piece, _haze, _house, _kd, _madd, _mr,
                       _obj_from, _point, _rgb, _see_through, _sep, _shader, _spot, _tint_world, _val, _volshadows)
from .materials import lin

env = E.env

ORDER = ['WORMHOLE', 'DATACORRIDOR', 'GRAVES', 'MONITORS']
GROUPS = [('MTR Animation', ['WORMHOLE']), ('Max Hay', ['DATACORRIDOR', 'MONITORS']), ('XVNI', ['GRAVES'])]
# the camera each set needs: inside the throat, the corridor, the rows or the room, looking down it past the Look
CAM = {'WORMHOLE': {'mode': 1, 'radius': 10.0, 'height': 0.4, 'target_z': 0.4, 'lens': 22.0},
       'DATACORRIDOR': {'mode': 1, 'radius': 11.0, 'height': 0.5, 'target_z': 0.8, 'lens': 24.0},
       'GRAVES': {'mode': 1, 'radius': 11.5, 'height': 0.2, 'target_z': 0.5, 'lens': 30.0},
       'MONITORS': {'mode': 1, 'radius': 11.0, 'height': 0.5, 'target_z': 1.0, 'lens': 26.0}}
POST = {
    'WORMHOLE': {'look': 'AgX - Medium High Contrast', 'bloom': 0.5, 'threshold': 1.0, 'saturation': 1.0,
                 'vignette': 0.55, 'grain': 0.3, 'dispersion': 0.01},
    'DATACORRIDOR': {'look': 'AgX - Base Contrast', 'bloom': 0.3, 'threshold': 1.0, 'saturation': 1.05,
                     'vignette': 0.45, 'grain': 0.35},
    'GRAVES': {'look': 'AgX - High Contrast', 'bloom': 0.35, 'threshold': 0.8, 'saturation': 0.9, 'vignette': 0.5,
               'grain': 0.6},
    'MONITORS': {'look': 'AgX - Base Contrast', 'bloom': 0.45, 'threshold': 0.9, 'saturation': 1.0, 'vignette': 0.55,
                 'grain': 0.35},
}
PALETTE = {'WORMHOLE': 'STEEL', 'DATACORRIDOR': 'STEEL', 'MONITORS': 'STEEL'}


# ------------------------------------------------------------------------------------ shared pieces
def _beat_step(k=3):
    """The beat clock as a surge on each beat, then a hold (a simple expression: floor(b) + 1 - (1 - fract(b))^k)."""
    return '(floor(beat) + 1 - pow(1 - beat + floor(beat), %d))' % k


def _fog_far(y1):
    """The house fog box ends 36 m behind the stage: a long set gets the same fog on past it (the house fog's own
    material, so the fog knob and the bass swell carry on), removed with the set."""
    fog = bpy.data.objects.get('FX_Fog')
    fm = bpy.data.materials.get('MX_VOL_Fog')
    if fog is None or fm is None:
        return None
    y0 = fog.location.y + fog.scale.y * 0.5
    if y1 <= y0:
        return None
    bm = bmesh.new()
    E._box(bm, (fog.location.x, (y0 + y1) / 2, fog.location.z), (fog.scale.x, y1 - y0, fog.scale.z))
    o = E._mesh_obj('MX_Env_FogFar', bm, fm)
    o.display_type = 'BOUNDS'
    o.hide_select = True
    return o


def _gn_on(o, group, mat, inputs=None, style='ENV'):
    """A geometry-node set piece working on a mesh the set built (envs_art._gn_piece starts from nothing): it reads
    the song like the visualizers (layers.rewire_all points it at the song)."""
    from . import groups, layers
    tree = groups.ensure(group)
    o['mx_style'] = style
    mod = o.modifiers.new('Mixxer', 'NODES')
    mod.node_group = tree
    layers.set_input(mod, 'Material', mat)
    layers.wire_data(mod)
    for k, v in (inputs or {}).items():
        try:
            layers.set_input(mod, k, v)
        except Exception as e:
            print('Mixxer set piece %s: %s=%r: %s' % (o.name, k, v, e))
    return mod


def _follow_accent(ld, mat, base, knob='accent'):
    """A light's colour going from `base` to the accent of `mat` (its MX Accent node, re-tinted with the song's
    accent) as the set's knob goes 0 -> 1."""
    c = E.ctrl()
    b = lin(base)
    for i in range(3):
        try:
            ld.driver_remove('color', i)
        except Exception:
            pass
        d = ld.driver_add('color', i).driver
        d.type = 'SCRIPTED'
        v = d.variables.new()
        v.name = 'k'
        v.targets[0].id = c
        v.targets[0].data_path = '["%s"]' % knob
        v = d.variables.new()
        v.name = 'a'
        v.targets[0].id_type = 'MATERIAL'
        v.targets[0].id = mat
        v.targets[0].data_path = 'node_tree.nodes["MX Accent"].outputs[0].default_value[%d]' % i
        d.expression = 'lerp(%.4f, a, k)' % b[i]


def _fog_only_eevee():
    """Lights meant to stay out of the fog (volume factor 0, EEVEE's) stay out of it in Cycles too (Cycles ignores
    the factor: it has the object's volume-scatter visibility instead)."""
    for o in E.env_objects():
        if o.type == 'LIGHT' and o.data.volume_factor <= 0.0:
            o.visible_volume_scatter = False


def _moving_coords(t, loc=(-1600, 0), rest=None):
    """Texture coordinates that travel with the set ('MX Travel' metres toward the camera, driven), so a floor or a
    wall streams past with the pieces instead of standing still. rest: an attribute holding the rest position."""
    if rest:
        a = t.node('ShaderNodeAttribute', loc)
        a.attribute_type, a.attribute_name = 'GEOMETRY', rest
        p = a.outputs['Vector']
    else:
        p = t.node('ShaderNodeTexCoord', loc).outputs['Object']
    tv = _val(t, 'MX Travel', 0.0, (loc[0], loc[1] - 200))
    add = t.node('ShaderNodeVectorMath', (loc[0] + 200, loc[1]), operation='ADD')
    t.link(p, add.inputs[0])
    t.link(_comb(t, 0.0, tv.outputs[0], 0.0, (loc[0] + 100, loc[1] - 200)), add.inputs[1])
    return add.outputs[0]


def _noise(t, vec, scale, detail=6.0, rough=0.6, loc=(0, 0)):
    n = t.node('ShaderNodeTexNoise', loc)
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = rough
    t.link(vec, n.inputs['Vector'])
    return n.outputs['Fac']


def _bump(t, height, strength, dist=0.02, loc=(0, 0)):
    b = t.node('ShaderNodeBump', loc)
    b.inputs['Strength'].default_value = strength
    b.inputs['Distance'].default_value = dist
    t.link(height, b.inputs['Height'])
    return b.outputs['Normal']


def _dark_metal(name, travel=True, seams=2.0):
    """Max Hay's Dark Metal (#262728 .. #3f4042 in noisy patches, metallic 0.85, roughness 0.3 - 0.6, a faint
    bump), with vertical seams every `seams` metres; travel: its texture streams with the set."""
    m, t = _shader(name)
    p = _moving_coords(t) if travel else t.node('ShaderNodeTexCoord', (-1600, 0)).outputs['Object']
    nz = _noise(t, p, 0.9, 8.0, 0.6, (-1100, 200))
    col = t.mix_rgb(_mr(t, nz, 0.35, 0.68, 0.0, 1.0, (-900, 300)), lin('#262728') + (1.0,), lin('#3f4042') + (1.0,),
                    (-600, 300))
    _x, y, _z = _sep(t, p, (-1100, -200))
    sq = t.math('FRACT', t.math('DIVIDE', y, seams, (-900, -200)), None, (-750, -200))
    seam = _mr(t, t.math('MINIMUM', sq, t.math('SUBTRACT', 1.0, sq, (-750, -300)), (-600, -250)), 0.0, 0.006, 1.0,
               0.0, (-450, -250))
    col = t.mix_rgb(t.math('MULTIPLY', seam, 0.85, (-300, -200)), col, (0.004, 0.004, 0.005, 1.0), (-250, 200))
    b = _bsdf(t, '#262728', 0.85, 0.45, (300, 0))
    t.link(col, b.inputs['Base Color'])
    t.link(_mr(t, nz, 0.3, 0.75, 0.3, 0.6, (-600, 0)), b.inputs['Roughness'])
    hb = t.math('SUBTRACT', t.math('MULTIPLY', _noise(t, p, 14.0, 4.0, 0.5, (-900, -500)), 0.4, (-700, -500)), seam,
                (-450, -450))
    t.link(_bump(t, hb, 0.12, 0.02, (0, -400)), b.inputs['Normal'])
    surfaces._out(t, b.outputs[0], (600, 0))
    return m


def _wet_floor(name, base='#0b0c0d', puddles=0.55, rest=None):
    """Max Hay's Wet Floor: dark, puddles that mirror the glow (roughness 0.03 in them, 0.45 out), a fine bump on the
    dry parts; its texture streams with the set ('MX Travel')."""
    m, t = _shader(name)
    p = _moving_coords(t, rest=rest)
    nz = _noise(t, p, 0.22, 6.0, 0.6, (-1100, 200))
    wet = _mr(t, nz, puddles - 0.08, puddles + 0.04, 0.0, 1.0, (-900, 200))
    b = _bsdf(t, base, 0.0, 0.45, (300, 0))
    t.link(t.mix_rgb(wet, lin(base) + (1.0,), lin('#040405') + (1.0,), (-600, 300)), b.inputs['Base Color'])
    t.link(_madd(t, wet, -0.42, 0.45, (-600, 100)), b.inputs['Roughness'])
    hb = t.math('MULTIPLY', _noise(t, p, 9.0, 6.0, 0.6, (-900, -300)), t.math('SUBTRACT', 1.0, wet, (-900, -450)),
                (-700, -350))
    t.link(_bump(t, hb, 0.08, 0.02, (0, -350)), b.inputs['Normal'])
    surfaces._out(t, b.outputs[0], (600, 0))
    return m


# ==================================================================================== MTR ANIMATION: Wormhole
# his five sleeves (mtr.py WORMHOLE_LAYERS): radius share, colour, strength, twist (radians over the depth), streaks
# around, threshold, absorption - and the channel each follows, outer (the sub) to inner (the highs)
_WORM_LAYERS = ((1.00, (0.05, 0.14, 0.75), 6.0, 7.0, 2.2, 0.50, 0.12, 'bass'),
                (0.82, (0.42, 0.12, 0.95), 10.0, 9.5, 2.6, 0.52, 0.08, 'other'),
                (0.64, (0.10, 0.55, 1.00), 14.0, 12.0, 3.0, 0.53, 0.05, 'vocals'),
                (0.46, (0.70, 0.82, 1.00), 18.0, 15.0, 3.4, 0.55, 0.0, 'snare'),
                (0.28, (0.85, 0.70, 1.00), 26.0, 19.0, 3.8, 0.52, 0.0, 'hats'))
# the horn: mouth radius, throat radius, depth, curve (his 3 / 0.25 / 8 / 2.2, scaled round the stage), where the mouth
# is (behind the camera) and the axis height
_WORM = {'mouth': 15.0, 'throat': 1.0, 'depth': 100.0, 'power': 2.2, 'y0': -22.0, 'z': 0.4}


def _horn(W, ni=64, nj=48):
    """His funnel (a cylinder bent into a horn) as one closed mesh along +Y: radius throat + (mouth - throat) *
    (1 - tt)^curve, tt 0 at the mouth .. 1 at the throat."""
    bm = bmesh.new()
    rows = []
    for j in range(nj + 1):
        tt = j / nj
        r = W['throat'] + (W['mouth'] - W['throat']) * (1.0 - tt) ** W['power']
        rows.append([bm.verts.new((r * math.cos(2 * math.pi * i / ni), W['depth'] * tt,
                                   r * math.sin(2 * math.pi * i / ni))) for i in range(ni)])
    for j in range(nj):
        for i in range(ni):
            bm.faces.new((rows[j][i], rows[j][(i + 1) % ni], rows[j + 1][(i + 1) % ni], rows[j + 1][i]))
    bm.faces.new(rows[0])
    bm.faces.new(list(reversed(rows[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def _wormhole_material(pal, W):
    """His wormhole volume, all five sleeves in one shader (horn coordinates: td along the depth, rn across the
    horn, the angle round it): per sleeve, noise in twisted coordinates (angle + td x twist x 'MX Wring' + 'MX Spin' x
    (1 + 0.15 i)) kept over its threshold ('MX Fill' lowers them all), squared, kept to its sleeve (rn 0.3 .. 1 of its
    share), faded at both ends and round the stage ('MX Clear'); emission in its colour x its strength x 'MX L<i>',
    plus his blue-grey absorption. 'MX Blood' turns the colours to the accent (dark outside, pale inside)."""
    m, t = _shader('MX_Env_Wormhole')
    tc = t.node('ShaderNodeTexCoord', (-2800, 0))
    x, y, z = _sep(t, tc.outputs['Object'], (-2600, 0))
    td = _mr(t, y, 0.0, W['depth'], 0.0, 1.0, (-2400, 300))
    horn = _madd(t, t.math('POWER', t.math('SUBTRACT', 1.0, td, (-2250, 300)), W['power'], (-2100, 300)),
                 W['mouth'] - W['throat'], W['throat'], (-1950, 300))
    rad = t.math('SQRT', _madd(t, x, x, t.math('MULTIPLY', z, z, (-2400, -100)), (-2250, -50)), None, (-2100, -50))
    rn0 = t.math('DIVIDE', rad, t.math('MAXIMUM', horn, 0.0001, (-1800, 300)), (-1650, 100))
    ang = t.math('ARCTAN2', z, x, (-2100, -250))
    ends = t.math('MULTIPLY', _mr(t, td, 0.0, 0.12, 0.0, 1.0, (-2100, 600), 'SMOOTHSTEP'),
                  _mr(t, td, 0.9, 1.0, 1.0, 0.0, (-2100, 450), 'SMOOTHSTEP'), (-1900, 550))
    # clear round the stage (it stands at the world's origin: (0, -y0, 0) here)
    sv = t.node('ShaderNodeVectorMath', (-2400, -500), operation='DISTANCE')
    t.link(tc.outputs['Object'], sv.inputs[0])
    sv.inputs[1].default_value = (0.0, -W['y0'], 0.0)
    clr = _val(t, 'MX Clear', 5.0, (-2400, -700))
    clear = _mr(t, sv.outputs['Value'], clr.outputs[0], t.math('ADD', clr.outputs[0], 6.0, (-2250, -700)), 0.0, 1.0,
                (-2100, -550), 'SMOOTHSTEP')
    keep = t.math('MULTIPLY', ends, clear, (-1750, 550))
    spin = _val(t, 'MX Spin', 0.0, (-1950, -300))
    wring = _val(t, 'MX Wring', 1.0, (-1950, -450))
    fill = _val(t, 'MX Fill', 0.0, (-1950, -600))
    blood = _val(t, 'MX Blood', 0.0, (-1950, 900))
    acc = _rgb(t, 'MX Accent', pal[0], (-1950, 1200))
    hot = _rgb(t, 'MX Hot', pal[1], (-1950, 1050))
    # his colours, or the accent: dark outside .. pale inside
    bloods = (t.mix_rgb(0.15, (0.0, 0.0, 0.0, 1.0), acc.outputs[0], (-1700, 1300)),
              t.mix_rgb(0.45, (0.0, 0.0, 0.0, 1.0), acc.outputs[0], (-1700, 1200)),
              acc.outputs[0],
              t.mix_rgb(0.55, acc.outputs[0], hot.outputs[0], (-1700, 1000)),
              t.mix_rgb(0.6, hot.outputs[0], (1.0, 1.0, 1.0, 1.0), (-1700, 900)))
    col_sum = None
    abs_sum = None
    for i, (share, colr, st, tw, around, th, ab, _ch) in enumerate(_WORM_LAYERS):
        y0 = -1200 * i
        X = -1500
        rn = t.math('DIVIDE', rn0, share, (X, y0))
        a2 = _madd(t, td, t.math('MULTIPLY', wring.outputs[0], tw, (X, y0 - 150)),
                   _madd(t, spin.outputs[0], 1.0 + 0.15 * i, ang, (X, y0 - 300)), (X + 150, y0 - 150))
        co = _comb(t, t.math('MULTIPLY', t.math('COSINE', a2, None, (X + 300, y0)), around, (X + 450, y0)),
                   t.math('MULTIPLY', t.math('SINE', a2, None, (X + 300, y0 - 150)), around, (X + 450, y0 - 150)),
                   _madd(t, td, 3.5, _madd(t, rn, 2.0, 3.7 * i, (X + 300, y0 - 300)), (X + 450, y0 - 300)),
                   (X + 600, y0 - 100))
        nz = t.node('ShaderNodeTexNoise', (X + 750, y0))
        for k, v in (('Scale', 1.0), ('Detail', 5.0), ('Roughness', 0.6), ('Distortion', 0.3)):
            nz.inputs[k].default_value = v
        t.link(co, nz.inputs['Vector'])
        thr = t.math('SUBTRACT', th, fill.outputs[0], (X + 750, y0 - 300))
        q = t.math('DIVIDE', t.math('SUBTRACT', nz.outputs['Fac'], thr, (X + 950, y0)),
                   t.math('SUBTRACT', 1.0, thr, (X + 950, y0 - 200)), (X + 1100, y0), clamp=True)
        win = t.math('MULTIPLY', _mr(t, rn, 0.3, 0.85, 0.0, 1.0, (X + 950, y0 - 400), 'SMOOTHSTEP'),
                     _mr(t, rn, 0.95, 1.0, 1.0, 0.0, (X + 950, y0 - 600), 'SMOOTHSTEP'), (X + 1100, y0 - 400))
        d = t.math('MULTIPLY', t.math('MULTIPLY', q, q, (X + 1250, y0)),
                   t.math('MULTIPLY', win, keep, (X + 1250, y0 - 300)), (X + 1400, y0))
        lv = _val(t, 'MX L%d' % i, 0.1, (X + 1250, y0 - 500))
        s = t.math('MULTIPLY', d, t.math('MULTIPLY', lv.outputs[0], st, (X + 1400, y0 - 500)), (X + 1550, y0))
        c = t.mix_rgb(blood.outputs[0], tuple(colr) + (1.0,), bloods[i], (X + 1550, y0 + 200))
        sc = t.node('ShaderNodeVectorMath', (X + 1750, y0), operation='SCALE')
        t.link(c, sc.inputs[0])
        t.link(s, sc.inputs['Scale'])
        if col_sum is None:
            col_sum = sc.outputs[0]
        else:
            ad = t.node('ShaderNodeVectorMath', (X + 1950, y0), operation='ADD')
            t.link(col_sum, ad.inputs[0])
            t.link(sc.outputs[0], ad.inputs[1])
            col_sum = ad.outputs[0]
        if ab > 0:
            a_ = t.math('MULTIPLY', d, ab, (X + 1750, y0 - 300))
            abs_sum = a_ if abs_sum is None else t.math('ADD', abs_sum, a_, (X + 1950, y0 - 300))
    em = t.node('ShaderNodeEmission', (800, 0))
    em.inputs['Strength'].default_value = 1.0
    t.link(col_sum, em.inputs['Color'])
    va = t.node('ShaderNodeVolumeAbsorption', (800, -250))
    va.inputs['Color'].default_value = (0.35, 0.4, 0.6, 1.0)
    absorb = _val(t, 'MX Absorb', 0.12, (600, -400))
    t.link(t.math('MULTIPLY', abs_sum, absorb.outputs[0], (650, -250)), va.inputs['Density'])
    add = t.node('ShaderNodeAddShader', (1000, 0))
    t.link(em.outputs[0], add.inputs[0])
    t.link(va.outputs[0], add.inputs[1])
    out = t.node('ShaderNodeOutputMaterial', (1200, 0))
    t.link(add.outputs[0], out.inputs['Volume'])
    m['mx_palette'] = bpy.context.scene.get('mx_palette', 'BLOOD')
    return m


@env('WORMHOLE', 'Wormhole', 'MTR Animation: five volumetric nebula sleeves twisting round the stage into a white core '
     'far down the throat - the twist lurches on every beat and winds tighter with the bass, each sleeve glows with '
     'its band (the outer with the sub, the inner with the hats), they fill in on the drops and the core flares on '
     'the kick', 'FORCE_VORTEX')
def _wormhole():
    pal = E._pal()
    W = _WORM
    E._ctrl([('glow', 0.1, 0.0, 2.0, 'The five sleeves (each follows its band: the outer the bass .. the inner the '
              'hats)'),
             ('core', 18.0, 0.0, 300.0, 'The white core in the throat (flares on the kick)'),
             ('spin', 0.012, -0.2, 0.2, 'A steady turn of the streaks (radians per frame)'),
             ('lurch', 0.25, -3.0, 3.0, 'The turn on every beat (radians)'),
             ('wring', 0.6, 0.0, 3.0, 'How much tighter the bass winds the twist'),
             ('fill', 0.1, 0.0, 0.45, 'How much the sleeves fill in as the song gets intense (the drops)'),
             ('clear', 5.0, 0.0, 40.0, 'Clear space round the stage (m)'),
             ('accent', 0.0, 0.0, 1.0, 'The sleeves in the accent instead of his blue and violet (the Blood accent: '
              'blood red)'),
             ('rim', 600.0, 0.0, 20000.0, 'Light from the throat on the stage (the bass, W)'),
             ('haze', 0.003, 0.0, 0.2, 'Haze density (keep it thin: the wormhole is the fog)')])
    _haze()
    E._floor(False)
    E._reflect(0.05)
    _house(key=250.0, rims=120.0)
    mat = _wormhole_material(pal, W)
    o = _obj_from('MX_Env_Wormhole', _horn(W), [mat])
    o.location = (0.0, W['y0'], W['z'])
    o.visible_shadow = False
    o.display_type = 'WIRE'
    nt = mat.node_tree
    _kd(nt.nodes['MX Spin'].outputs[0], 'default_value', 'spin * frame + lurch * ' + _beat_step(4),
        ['spin', 'lurch'], ['beat'])
    _kd(nt.nodes['MX Wring'].outputs[0], 'default_value', '1 + wring * clamp(bass * bassg, 0, 1.5)', ['wring'],
        ['bass'])
    _kd(nt.nodes['MX Fill'].outputs[0], 'default_value', 'fill * clamp(intensity * intensityg, 0, 1)', ['fill'],
        ['intensity'])
    _kd(nt.nodes['MX Clear'].outputs[0], 'default_value', 'clear', ['clear'])
    _kd(nt.nodes['MX Blood'].outputs[0], 'default_value', 'accent', ['accent'])
    for i, lay in enumerate(_WORM_LAYERS):
        ch = lay[7]
        _kd(nt.nodes['MX L%d' % i].outputs[0], 'default_value', 'glow * (0.4 + clamp(%s * %sg, 0, 1.5))' % (ch, ch),
            ['glow'], [ch])
    # the white core at the end of the throat
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=W['throat'] * 1.1)
    cm, t = _shader('MX_Env_WormholeCore')
    cv = _val(t, 'MX Core', 30.0, (-300, -150))
    em = t.node('ShaderNodeEmission', (0, 0))
    em.inputs['Color'].default_value = (0.75, 0.85, 1.0, 1.0)
    t.link(cv.outputs[0], em.inputs['Strength'])
    surfaces._out(t, em.outputs[0], (250, 0))
    co = _obj_from('MX_Env_WormholeCore', bm, [cm], smooth=True)
    co.location = (0.0, W['y0'] + W['depth'], W['z'])
    co.visible_shadow = False
    _kd(cv.outputs[0], 'default_value', 'core * (0.3 + clamp(kick * kickg, 0, 1.5))', ['core'], ['kick'])
    # the throat's light on the stage from behind (the sleeves' sky blue, or the accent), a dim violet fill in front
    rim = _area('L_Env_Rim', '#59c2ff', 600.0, (0.0, 9.0, 2.5), (0.0, 0.0, 0.4), size=8.0, size_y=5.0, fog=0.0,
                spec=0.6)
    _kd(rim.data, 'energy', 'rim * (0.4 + 0.8 * clamp(bass * bassg, 0, 1.5))', ['rim'], ['bass'])
    _follow_accent(rim.data, mat, '#59c2ff')
    _area('L_Env_Fill', '#6f74d8', 220.0, (2.0, -12.0, 4.0), (0.0, 0.0, 0.4), size=6.0, fog=0.0, spec=0.0)
    _fog_only_eevee()


# ==================================================================================== MAX HAY: Data Corridor
# his corridor (32 x 4 x 3.6, panels 0.7 x 2.9 every 3.5 m) scaled round the stage: width, height, floor, panel
# spacing, panels a side, where they come round (behind the camera), panel width and height
_COR = {'w': 10.0, 'h': 8.0, 'floor': -1.6, 'sp': 8.0, 'n': 9, 'near': -20.0, 'pw': 1.6, 'ph': 6.6}


def _led_rain_material(pal):
    """His LED Rain on the panels (UV mx_pu / mx_pv per panel): 30 columns each falling at its own speed
    (1.3 x noise + 0.35) by 'MX Time', a trail fract(-1.4 (v + time x speed) + 7 x noise) cubed, the head over 'MX Head'
    (0.965) 2.5 x brighter, glyph cells (seven in ten, 0.62 x 0.75 of their slot), scan lines 0.65 .. 1; times
    'MX Glow', the panel's band level (mx_val, a quarter of it always on) and its fade-in at the far end (mx_fade).
    His cyan, or the accent ('MX Blood')."""
    m, t = _shader('MX_Env_LEDRain')
    pu, pv = t.attr('mx_pu', (-2200, 400)), t.attr('mx_pv', (-2200, 200))
    seed, lvl, fade = t.attr('mx_seed', (-2200, 0)), t.attr('mx_val', (-2200, -200)), t.attr('mx_fade', (-2200, -400))
    xs = t.math('MULTIPLY', pu, 30.0, (-2000, 400))
    cs = _madd(t, seed, 97.0, t.math('FLOOR', xs, None, (-1850, 400)), (-1700, 300))
    wn1 = t.node('ShaderNodeTexWhiteNoise', (-1550, 300), noise_dimensions='1D')
    t.link(cs, wn1.inputs['W'])
    w1 = wn1.outputs['Value']
    tm = _val(t, 'MX Time', 0.0, (-1550, 100))
    vsh = _madd(t, tm.outputs[0], _madd(t, w1, 1.3, 0.35, (-1400, 250)), pv, (-1250, 200))
    tr = t.math('FRACT', _madd(t, vsh, -1.4, t.math('MULTIPLY', w1, 7.0, (-1250, 350)), (-1100, 300)), None,
                (-950, 300))
    hd = _val(t, 'MX Head', 0.965, (-950, 500))
    head = t.math('GREATER_THAN', tr, hd.outputs[0], (-800, 450))
    bright = _madd(t, head, 2.5, t.math('ADD', t.math('POWER', tr, 3.0, (-800, 300)), 0.015, (-650, 300)),
                   (-500, 350))
    rws = t.math('MULTIPLY', vsh, 72.0, (-1100, 0))
    cell = _comb(t, cs, t.math('FLOOR', rws, None, (-950, 0)), 0.0, (-800, 0))
    wn2 = t.node('ShaderNodeTexWhiteNoise', (-650, 0), noise_dimensions='3D')
    t.link(cell, wn2.inputs['Vector'])
    glyph = t.math('GREATER_THAN', wn2.outputs['Value'], 0.3, (-500, 0))
    cm = t.math('LESS_THAN', t.math('FRACT', xs, None, (-950, 600)), 0.62, (-800, 600))
    rm = t.math('LESS_THAN', t.math('FRACT', rws, None, (-950, -150)), 0.75, (-800, -150))
    lum = t.math('MULTIPLY', t.math('MULTIPLY', glyph, t.math('MULTIPLY', cm, rm, (-650, 600)), (-350, 300)), bright,
                 (-200, 300))
    scan = _madd(t, t.math('SINE', t.math('MULTIPLY', pv, 2 * math.pi * 45.0, (-950, -300)), None, (-800, -300)),
                 0.175, 0.825, (-650, -300))
    gl = _val(t, 'MX Glow', 4.0, (-500, -500))
    k = t.math('MULTIPLY', _madd(t, lvl, 0.75, 0.25, (-650, -450)), fade, (-500, -400))
    st = t.math('MULTIPLY', t.math('MULTIPLY', lum, scan, (-50, 200)),
                t.math('MULTIPLY', k, gl.outputs[0], (-350, -450)), (100, 100))
    acc = _rgb(t, 'MX Accent', pal[0], (-200, 700))
    blood = _val(t, 'MX Blood', 0.0, (-200, 850))
    col = t.mix_rgb(blood.outputs[0], (0.0273, 0.7913, 1.0, 1.0), acc.outputs[0], (100, 600))
    b = _bsdf(t, '#030405', 0.0, 0.2, (400, 0))
    t.link(col, b.inputs['Emission Color'])
    t.link(st, b.inputs['Emission Strength'])
    surfaces._out(t, b.outputs[0], (700, 0))
    m['mx_palette'] = bpy.context.scene.get('mx_palette', 'BLOOD')
    return m


def _glow_ring_material(name, color, radius, inner=0.8, outer=0.92, soft=0.06):
    """His Glow Ring: a band of light between `inner` and `outer` of the radius (soft edges) on a see-through disc
    ('MX Glow' its strength)."""
    m, t = _shader(name)
    tc = t.node('ShaderNodeTexCoord', (-900, 0))
    vl = t.node('ShaderNodeVectorMath', (-700, 0), operation='LENGTH')
    t.link(tc.outputs['Object'], vl.inputs[0])
    r = t.math('DIVIDE', vl.outputs['Value'], radius, (-550, 0))
    band = t.math('MULTIPLY', _mr(t, r, inner - soft, inner, 0.0, 1.0, (-400, 100), 'SMOOTHSTEP'),
                  _mr(t, r, outer, outer + 2.5 * soft, 1.0, 0.0, (-400, -100), 'SMOOTHSTEP'), (-250, 0))
    gl = _val(t, 'MX Glow', 14.0, (-250, -200))
    _see_through(t, (lin(color) + (1.0,)), t.math('MULTIPLY', band, gl.outputs[0], (-100, 0)), (100, 0))
    return m


@env('DATACORRIDOR', 'Data Corridor', 'Max Hay: an endless dark-metal corridor lined with LED panels of falling '
     'data rain gliding past toward the camera - a panel a bar, surging on every beat - each panel lit by the band '
     'where it is (the lows near, the highs far), its rain surging on the beat and its heads on the snare, a cold '
     'ring at the far end pulsing with the kick, fog, a wet floor', 'ALIGN_JUSTIFY')
def _data_corridor():
    pal = E._pal()
    K = _COR
    E._ctrl([('speed', 0.25, -4.0, 4.0, 'Panels that pass on each beat (they surge on the beat, then hold)'),
             ('rain', 1.0, 0.0, 8.0, 'How fast the data rain falls (it surges on the beats)'),
             ('screens', 4.0, 0.0, 30.0, 'The LED panels (each lit by its band: the lows near, the highs far)'),
             ('accent', 0.0, 0.0, 1.0, 'The panels and their light in the accent instead of his cyan (the Blood '
              'accent: blood red)'),
             ('ring', 10.0, 0.0, 60.0, 'The cold ring at the far end (pulses with the kick)'),
             ('ring_light', 1000.0, 0.0, 30000.0, "The ring's glow in the fog (the kick, W)"),
             ('wall_light', 150.0, 0.0, 8000.0, "The panels' light on the floor and in the fog, near to far (the bass, "
              'the mids, the hats; W)'),
             ('fill', 60.0, 0.0, 2000.0, 'A dim cool fill from behind the camera (W)'),
             ('haze', 0.012, 0.0, 0.2, 'Fog density')])
    _haze()
    _fog_look(anisotropy=0.6, color='#d9eceb')
    E._floor(False)
    E._reflect(0.04)
    _house(key=250.0, rims=60.0)
    w2, fl, top = K['w'] / 2, K['floor'], K['floor'] + K['h']
    y_far = K['near'] + K['n'] * K['sp']
    y_end = y_far + 2.0
    y_back = -30.0
    travel = '%.4f * speed * %s' % (K['sp'], _beat_step(3))
    # the shell: walls and ceiling of dark metal, a wet floor, their textures streaming with the panels
    metal = _dark_metal('MX_Env_CorridorMetal')
    floor = _wet_floor('MX_Env_CorridorFloor')
    bm = bmesh.new()
    L, yc = y_end - y_back, (y_end + y_back) / 2
    for sx in (-1, 1):
        E._box(bm, (sx * (w2 + 0.15), yc, (fl + top) / 2), (0.3, L, K['h']))
    E._box(bm, (0.0, yc, top + 0.15), (K['w'] + 0.6, L, 0.3))
    _obj_from('MX_Env_CorridorShell', bm, [metal])
    bm = bmesh.new()
    E._box(bm, (0.0, yc, fl - 0.15), (K['w'] + 0.6, L, 0.3))
    _obj_from('MX_Env_CorridorFloor', bm, [floor])
    for m_ in (metal, floor):
        _kd(m_.node_tree.nodes['MX Travel'].outputs[0], 'default_value', travel, ['speed'], ['beat'])
    # the far end: a wall (its texture still), a black doorway, the cold ring in it
    endm = _dark_metal('MX_Env_CorridorEnd', travel=False)
    bm = bmesh.new()
    E._box(bm, (0.0, y_end + 0.3, (fl + top) / 2), (K['w'], 0.6, K['h']))
    _obj_from('MX_Env_CorridorEnd', bm, [endm])
    door, t = _shader('MX_Env_CorridorDoor')
    db = _bsdf(t, '#000000', 0.0, 0.9, (0, 0))
    db.inputs['Specular IOR Level'].default_value = 0.1
    surfaces._out(t, db.outputs[0], (300, 0))
    zr = fl + K['h'] / 2 - 0.2
    bm = bmesh.new()
    E._box(bm, (0.0, y_end - 0.02, zr), (6.2, 0.04, 6.2))
    _obj_from('MX_Env_CorridorDoor', bm, [door])
    rr = 2.76
    rm = _glow_ring_material('MX_Env_CorridorRing', '#d3e2ff', rr)
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, radius=rr * 1.25, segments=96)
    ring = _obj_from('MX_Env_CorridorRing', bm, [rm])
    ring.location, ring.rotation_euler = (0.0, y_end - 0.4, zr), (math.pi / 2, 0.0, 0.0)
    ring.visible_shadow = False
    _kd(rm.node_tree.nodes['MX Glow'].outputs[0], 'default_value', 'ring * (0.35 + 0.9 * clamp(kick * kickg, 0, 1.5))',
        ['ring'], ['kick'])
    # the panels: quads on both walls carrying their UVs and seed, gliding with MX Env Glide (lit by their band)
    rnd = random.Random(7)
    led = _led_rain_material(pal)
    bm = bmesh.new()
    lay = {n: bm.verts.layers.float.new(n) for n in ('mx_cy', 'mx_pu', 'mx_pv', 'mx_seed')}
    zc = fl + K['h'] / 2
    for i in range(K['n']):
        y = K['near'] + (i + 0.5) * K['sp']
        for sx in (-1, 1):
            x = sx * (w2 - 0.03)
            s = rnd.random()
            vs = []
            for pu, pv in ((0, 0), (1, 0), (1, 1), (0, 1)):
                v = bm.verts.new((x, y + (pu - 0.5) * K['pw'] * -sx, zc + (pv - 0.5) * K['ph']))
                v[lay['mx_cy']], v[lay['mx_pu']], v[lay['mx_pv']], v[lay['mx_seed']] = y, pu, pv, s
                vs.append(v)
            bm.faces.new(vs)
    bm.normal_update()
    pan = _obj_from('MX_Env_Panels', bm, [led])
    pan.visible_shadow = False
    mod = _gn_on(pan, 'MX Env Glide', led, {'Near': K['near'], 'Length': K['n'] * K['sp'], 'Sink': 0.0,
                                            'Rise Over': 1.5 * K['sp'], 'Spectrum': True, 'Low': 0.45, 'Curve': 1.5,
                                            'Gain': 1.0}, style='ENV_GLIDE')
    _drive_input(pan, mod, 'Travel', travel, ['speed'], ['beat'])
    nt = led.node_tree
    _kd(nt.nodes['MX Time'].outputs[0], 'default_value', 'rain * (frame * 0.0167 + 0.6 * %s)' % _beat_step(3), ['rain'],
        ['beat'])
    _kd(nt.nodes['MX Head'].outputs[0], 'default_value', '0.965 - 0.025 * clamp(snare * snareg, 0, 1)', (), ['snare'])
    _kd(nt.nodes['MX Glow'].outputs[0], 'default_value', 'screens', ['screens'])
    _kd(nt.nodes['MX Blood'].outputs[0], 'default_value', 'accent', ['accent'])
    _fog_far(y_end + 4.0)
    # the panels' light by zone, near to far (the lows, the mids, the highs: their bands): on the floor, in the fog
    zones = ((-8.0, 8.0, 'bass'), (8.0, 28.0, 'other'), (28.0, y_far, 'hats'))
    for zi, (ya, yb, ch) in enumerate(zones):
        for sx in (-1, 1):
            zl = _area('L_Env_Wall_%d%s' % (zi, 'L' if sx < 0 else 'R'), '#2fe5ff', 250.0,
                       (sx * (w2 - 0.25), (ya + yb) / 2, zc), (0.0, (ya + yb) / 2, zc), size=yb - ya,
                       size_y=K['ph'], fog=0.12, spec=0.2)
            _kd(zl.data, 'energy', 'wall_light * (0.3 + 0.9 * clamp(%s * %sg, 0, 1.2))' % (ch, ch), ['wall_light'],
                [ch])
            _follow_accent(zl.data, led, '#2fe5ff')
    # the ring's glow twins: its light on the floor at the end, and in the fog
    rl = _area('L_Env_RingLight', '#d3e2ff', 600.0, (0.0, y_end - 1.0, zr), (0.0, 0.0, zr), size=2 * rr, fog=0.0,
               spec=0.5)
    _kd(rl.data, 'energy', 'ring_light * 0.4 * (0.35 + 0.9 * clamp(kick * kickg, 0, 1.5))', ['ring_light'], ['kick'])
    rf = _point('L_Env_RingFog', '#d3e2ff', 1500.0, (0.0, y_end - 1.5, zr), radius=rr, fog=1.0, spec=0.0, diff=0.0)
    _kd(rf.data, 'energy', 'ring_light * (0.35 + 0.9 * clamp(kick * kickg, 0, 1.5))', ['ring_light'], ['kick'])
    fi = _area('L_Env_Fill', '#a6c4ff', 60.0, (0.0, -13.0, top - 1.0), (0.0, 0.0, 0.5), size=3.0, fog=0.0, spec=0.0)
    _kd(fi.data, 'energy', 'fill', ['fill'])
    _fog_only_eevee()


# ==================================================================================== XVNI: Grave Rows
# his rows (2 x 12 headstones 0.45 x 0.14 x 0.8..1.05 every 1.6 m, +-1.4 apart) twice the size and wider apart round
# the stage: stone width, depth, height range, spacing, stones a row, row x, where they come round, how deep they sink
_GRV = {'w': 0.9, 'd': 0.28, 'h': (1.6, 2.1), 'sp': 3.2, 'n': 13, 'x': 5.0, 'near': -16.0, 'sink': 2.6}


def _marble_material():
    """His marble (#e6e2da, a second tone #b4ada2 in soft patches, roughness 0.32, a little subsurface and bump),
    dirtier toward the ground; the texture on the stone's rest position (mx_rest), so it moves with it."""
    m, t = _shader('MX_Env_Marble')
    a = t.node('ShaderNodeAttribute', (-1300, 0))
    a.attribute_type, a.attribute_name = 'GEOMETRY', 'mx_rest'
    p = a.outputs['Vector']
    nz = _noise(t, p, 1.6, 6.0, 0.55, (-1000, 200))
    col = t.mix_rgb(_mr(t, nz, 0.4, 0.7, 0.0, 1.0, (-800, 200)), lin('#e6e2da') + (1.0,), lin('#b4ada2') + (1.0,),
                    (-600, 200))
    _x, _y, z = _sep(t, p, (-1000, -200))
    dirt = _mr(t, z, -1.6, -0.6, 1.0, 0.0, (-800, -200))
    grime = t.math('MULTIPLY', dirt, _mr(t, _noise(t, p, 5.0, 4.0, 0.6, (-1000, -450)), 0.3, 0.7, 0.4, 1.0,
                                       (-800, -400)), (-600, -300))
    col = t.mix_rgb(grime, col, lin('#4a4740') + (1.0,), (-400, 100))
    b = _bsdf(t, '#e6e2da', 0.0, 0.32, (300, 0))
    t.link(col, b.inputs['Base Color'])
    t.link(_madd(t, grime, 0.35, 0.32, (-300, -100)), b.inputs['Roughness'])
    b.inputs['Subsurface Weight'].default_value = 0.1
    b.inputs['Subsurface Radius'].default_value = (0.08, 0.06, 0.05)
    t.link(_bump(t, _noise(t, p, 24.0, 4.0, 0.6, (-600, -600)), 0.05, 0.01, (0, -400)), b.inputs['Normal'])
    surfaces._out(t, b.outputs[0], (600, 0))
    return m


def _ground_material():
    """XVNI's night ground: near-black earth with soft lighter and darker patches, damp in places (the glow shows
    in it), a bump; its texture streams with the rows ('MX Travel')."""
    m, t = _shader('MX_Env_GraveGround')
    p = _moving_coords(t)
    nz = _noise(t, p, 0.35, 6.0, 0.6, (-1100, 200))
    col = t.mix_rgb(_mr(t, nz, 0.35, 0.68, 0.0, 1.0, (-900, 300)), lin('#06070a') + (1.0,), lin('#15181a') + (1.0,),
                    (-600, 300))
    damp = _mr(t, _noise(t, p, 0.12, 4.0, 0.5, (-1100, -100)), 0.5, 0.62, 0.0, 1.0, (-900, -100))
    b = _bsdf(t, '#0c0e0b', 0.0, 0.8, (300, 0))
    t.link(col, b.inputs['Base Color'])
    t.link(_madd(t, damp, -0.55, 0.85, (-600, 0)), b.inputs['Roughness'])
    t.link(_bump(t, _noise(t, p, 7.0, 8.0, 0.65, (-900, -400)), 0.25, 0.03, (0, -350)), b.inputs['Normal'])
    surfaces._out(t, b.outputs[0], (600, 0))
    return m


def _headstone(bm, cyl, base, w, d, h, tilt):
    """A marble slab standing on base, every edge rounded (his bevel), tipped by tilt (x, y, z radians); its
    vertices carry the row position it was built at (mx_cy)."""
    before = set(bm.verts)
    vs = bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0.0, 0.0, h / 2)) @
                               Matrix.Diagonal(Vector((w, d, h, 1.0))))['verts']
    es = list({e for v in vs for e in v.link_edges})
    bmesh.ops.bevel(bm, geom=es + vs, offset=min(0.13, d * 0.49), segments=4, profile=0.5, affect='EDGES',
                    clamp_overlap=True)
    vs = [v for v in bm.verts if v not in before]
    M = Matrix.Translation(base) @ Matrix.Rotation(tilt[2], 4, 'Z') @ Matrix.Rotation(tilt[1], 4, 'Y') @ \
        Matrix.Rotation(tilt[0], 4, 'X')
    bmesh.ops.transform(bm, matrix=M, verts=vs)
    for v in vs:
        v[cyl] = base[1]


@env('GRAVES', 'Grave Rows', 'XVNI: two rows of pale marble headstones gliding past the stage into teal fog - a '
     'pair a beat, rising out of the ground far off - toward a glow low at the end of the rows that swells with the '
     'bass, a moon behind, the fog breathing with the mix', 'OUTLINER_OB_POINTCLOUD')
def _graves():
    K = _GRV
    E._ctrl([('glide', 1.0, -4.0, 4.0, 'Pairs of headstones that pass on each beat'),
             ('surge', 0.0, 0.0, 1.0, '0: a steady glide; 1: a surge on every beat, then a hold'),
             ('end_glow', 5000.0, 0.0, 60000.0, 'The teal glow low at the end of the rows (swells with the bass, W)'),
             ('moon', 1.4, 0.0, 10.0, 'The moon, high on the right, on the faces of the stones (strength)'),
             ('fill', 150.0, 0.0, 3000.0, 'A dim night-blue fill from the front (W)'),
             ('haze', 0.016, 0.0, 0.2, 'Fog density (it breathes with the mix)')])
    fog = bpy.data.objects.get('FX_Fog')
    if fog is not None:
        E._ctrl_driver(fog, '["base_density"]', 'haze * (0.6 + 0.6 * clamp(mix * mixg, 0, 1.2))', ['haze'], ['mix'])
    _fog_look(anisotropy=0.45, color='#bff8e8')
    _fog_far(70.0)
    E._floor(False)
    E._reflect(0.03)
    _house(key=120.0, rims=20.0)
    _tint_world('#020305', 1.0)
    travel = '%.4f * glide * (beat + surge * (1 - pow(1 - beat + floor(beat), 3) - beat + floor(beat)))' % K['sp']
    rnd = random.Random(15)
    bm = bmesh.new()
    cyl = bm.verts.layers.float.new('mx_cy')
    for i in range(K['n']):
        for sx in (-1, 1):
            y = K['near'] + (i + 0.5) * K['sp'] + rnd.uniform(-0.15, 0.15)
            h = rnd.uniform(*K['h'])
            tilt = [rnd.uniform(-0.05, 0.05), rnd.uniform(-0.04, 0.04), rnd.uniform(-0.06, 0.06)]
            if rnd.random() < 0.18:                     # an old one, leaning
                tilt[rnd.randrange(2)] += rnd.choice((-1, 1)) * rnd.uniform(0.08, 0.16)
            _headstone(bm, cyl, Vector((sx * K['x'] + rnd.uniform(-0.12, 0.12), y, -1.62)), K['w'], K['d'], h, tilt)
    marble = _marble_material()
    st = _obj_from('MX_Env_Headstones', bm, [marble], smooth=True)
    mod = _gn_on(st, 'MX Env Glide', marble, {'Near': K['near'], 'Length': K['n'] * K['sp'], 'Sink': K['sink'],
                                              'Rise Over': 2.0 * K['sp'], 'Spectrum': False}, style='ENV_GLIDE')
    _drive_input(st, mod, 'Travel', travel, ['glide', 'surge'], ['beat'])
    bm = bmesh.new()
    E._box(bm, (0.0, 20.0, -1.65), (80.0, 100.0, 0.1))
    gm = _ground_material()
    _obj_from('MX_Env_GraveGround', bm, [gm])
    _kd(gm.node_tree.nodes['MX Travel'].outputs[0], 'default_value', travel, ['glide', 'surge'], ['beat'])
    # his end glow: low, far behind the rows (it rims them); his moon high on the right; a night-blue fill
    y_end = K['near'] + K['n'] * K['sp']
    gl = _point('L_Env_EndGlow', '#5fffd0', 5000.0, (0.0, y_end + 6.0, 0.8), radius=0.6, fog=1.0)
    _kd(gl.data, 'energy', 'end_glow * (0.4 + 1.2 * clamp(bass * bassg, 0, 1.2))', ['end_glow'], ['bass'])
    moon = E._sunlight('L_Env_Moon', '#8fa6c8', 1.4, (-0.36, 0.77, -0.53), fog=0.04)    # his: azimuth 25, up 32
    _kd(moon.data, 'energy', 'moon', ['moon'])
    fi = _area('L_Env_Fill', '#1a2a3a', 150.0, (0.0, -14.0, 6.0), (0.0, 0.0, -0.5), size=8.0, fog=0.0, spec=0.3)
    _kd(fi.data, 'energy', 'fill', ['fill'])
    _fog_only_eevee()


# ==================================================================================== MAX HAY: Monitor Room
# the room (his 10 x 14 x 5 concrete room, larger round the stage): half width, back of the room behind the camera,
# the wall behind the bank, height; the bank: its arc's radius, the turn between columns, columns, rows
_MON = {'w2': 8.0, 'y_back': -14.0, 'y_wall': 10.6, 'h': 8.0, 'R': 8.5, 'step': 13.0, 'cols': 7, 'rows': 3,
        'mw': 1.62, 'mh': 1.24, 'md': 1.15}
_SCREEN = (0.3813, 0.7157, 1.0)                 # his screen colour (linear)


def _monitor(bm, lays, M, w, h, d, attrs, flat=False):
    """A monitor in its local frame (front face at y = 0 looking -Y, bottom at z = 0), moved by M: a CRT (a box, its
    screen inset and sunk, the tube's housing behind) or a flat panel. The screen face gets material 1 and the
    attributes the cells need (attrs: its number mx_scr, mx_hero, its share of the spectrum mx_b0 / mx_b1; and its
    size)."""
    n0v, n0f = len(bm.verts), len(bm.faces)
    dep = 0.22 if flat else d
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0.0, dep / 2, h / 2)) @
                          Matrix.Diagonal(Vector((w, dep, h, 1.0))))
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    front = min(list(bm.faces)[n0f:], key=lambda f: f.normal.y)
    bez = 0.04 * w if flat else 0.085 * w
    bmesh.ops.inset_individual(bm, faces=[front], thickness=bez, depth=-0.01 if flat else -0.035 * w)
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    cand = [f for f in list(bm.faces)[n0f:] if f.normal.y < -0.9]
    sf = max(cand, key=lambda f: f.calc_area())
    for f in list(bm.faces)[n0f:]:
        f.material_index = 0
    sf.material_index = 1
    for k, v in tuple(attrs.items()) + (('mx_sw', w - 2 * bez), ('mx_sh', h - 2 * bez)):
        sf[lays[k]] = v
    if not flat:                                    # the tube's housing
        bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0.0, d + 0.25 * d, h * 0.47)) @
                              Matrix.Diagonal(Vector((0.62 * w, 0.5 * d, 0.62 * h, 1.0))))
    bmesh.ops.transform(bm, matrix=M, verts=list(bm.verts)[n0v:])


def _cells_material(name, color, accent=False, glow=3.0):
    """The monitors' LED cells (MX Env Monitors stores how lit each is in mx_val and the bar's end in mx_head):
    dim when unlit (4 %), the bar's end brighter and whiter, scan lines across (world height, 22 a metre)."""
    m, t = _shader(name)
    lit, head = t.attr('mx_val', (-900, 200)), t.attr('mx_head', (-900, 0))
    c = _rgb(t, 'MX Accent' if accent else 'MX Screen', color, (-700, 400))
    col = t.mix_rgb(t.math('MULTIPLY', head, 0.35, (-700, 200)), c.outputs[0], (1.0, 1.0, 1.0, 1.0), (-500, 300))
    gp = t.node('ShaderNodeNewGeometry', (-1100, -300))
    _x, _y, z = _sep(t, gp.outputs['Position'], (-900, -300))
    scan = _madd(t, t.math('SINE', t.math('MULTIPLY', z, 2 * math.pi * 22.0, (-750, -300)), None, (-600, -300)), 0.15,
                 0.85, (-450, -300))
    gl = _val(t, 'MX Glow', glow, (-450, -100))
    on = t.math('MULTIPLY', _madd(t, lit, 0.96, 0.04, (-700, 0)), _madd(t, head, 0.8, 1.0, (-700, -150)), (-500, 0))
    s = t.math('MULTIPLY', on, t.math('MULTIPLY', scan, gl.outputs[0], (-300, -200)), (-200, 0))
    b = _bsdf(t, '#000000', 0.0, 0.4, (100, 0))
    t.link(col, b.inputs['Emission Color'])
    t.link(s, b.inputs['Emission Strength'])
    surfaces._out(t, b.outputs[0], (400, 0))
    m['mx_palette'] = bpy.context.scene.get('mx_palette', 'BLOOD')
    return m


def _glass_material(name):
    """CRT glass: black, glossy, a faint glow of phosphor in his screen colour."""
    m, t = _shader(name)
    b = _bsdf(t, '#020304', 0.0, 0.1, (0, 0))
    b.inputs['Emission Color'].default_value = _SCREEN + (1.0,)
    b.inputs['Emission Strength'].default_value = 0.02
    surfaces._out(t, b.outputs[0], (300, 0))
    return m


def _dust_material():
    """Dust in the air: pale specks that only show where light falls on them (the beam)."""
    m, t = _shader('MX_Env_Dust')
    b = _bsdf(t, '#d8d0c2', 0.0, 1.0, (0, 0))
    surfaces._out(t, b.outputs[0], (300, 0))
    return m


@env('MONITORS', 'Monitor Room', 'Max Hay: a concrete room in fog, a bank of old monitors behind the stage showing the '
     "spectrum - a row of cells a band, lit to its level - round one big hero screen, their glow in the fog following "
     'the mix, a warm beam through a barred window that never moves, dust in the air', 'DESKTOP')
def _monitors():
    pal = E._pal()
    K = _MON
    E._ctrl([('screens', 2.0, 0.0, 20.0, "The monitors' cells (a row a band, lit to its level)"),
             ('hero', 4.0, 0.0, 30.0, 'The hero screen: the whole spectrum (a little pulse on the kick)'),
             ('screen_light', 600.0, 0.0, 20000.0, 'Light the bank throws on the stage (follows the mix, W)'),
             ('fog_glow', 120.0, 0.0, 5000.0, 'The screens\' glow in the fog (follows the mix, W)'),
             ('beam', 900000.0, 0.0, 5000000.0, 'The warm beam through the barred window (steady, W)'),
             ('fill', 200.0, 0.0, 3000.0, 'A dim cool fill (W)'),
             ('dust', 1.0, 0.0, 4.0, 'How big the dust specks are'),
             ('haze', 0.02, 0.0, 0.2, 'Fog density')])
    _haze()
    _fog_look(anisotropy=0.6, color='#dfeaea')
    _volshadows()
    E._floor(False)
    _house(key=200.0, rims=60.0)
    rnd = random.Random(5)
    w2, fl, top = K['w2'], -1.6, -1.6 + K['h']
    concrete = E._grime(E._mat('MX_Env_Concrete', '#4a4845', rough=0.88), scale=1.1, dark=0.42)
    # the room: walls, ceiling, a barred window in the left wall, pillars
    yb, yw = K['y_back'], K['y_wall']
    wy0, wy1, wz0, wz1 = 1.4, 6.2, 0.64, 4.16
    bm = bmesh.new()
    t_ = 0.4
    E._box(bm, (0.0, yw + t_ / 2, (fl + top) / 2), (2 * w2 + 2 * t_, t_, K['h']))
    E._box(bm, (0.0, yb - t_ / 2, (fl + top) / 2), (2 * w2 + 2 * t_, t_, K['h']))
    E._box(bm, (0.0, (yb + yw) / 2, top + t_ / 2), (2 * w2 + 2 * t_, yw - yb + 2 * t_, t_))
    E._box(bm, (w2 + t_ / 2, (yb + yw) / 2, (fl + top) / 2), (t_, yw - yb, K['h']))
    xl = -w2 - t_ / 2
    E._box(bm, (xl, (yb + wy0) / 2, (fl + top) / 2), (t_, wy0 - yb, K['h']))
    E._box(bm, (xl, (wy1 + yw) / 2, (fl + top) / 2), (t_, yw - wy1, K['h']))
    E._box(bm, (xl, (wy0 + wy1) / 2, (fl + wz0) / 2), (t_, wy1 - wy0, wz0 - fl))
    E._box(bm, (xl, (wy0 + wy1) / 2, (wz1 + top) / 2), (t_, wy1 - wy0, top - wz1))
    for sx in (-1, 1):
        for y in (-8.0, 0.5, 7.2):
            E._box(bm, (sx * (w2 - 0.45), y, (fl + top) / 2), (0.9, 0.9, K['h']))
    _obj_from('MX_Env_Room', bm, [concrete])
    bm = bmesh.new()                                # his wet floor (lighter than the house floor: the beam shows on it)
    E._box(bm, (0.0, (yb + yw) / 2, fl - 0.15), (2 * w2, yw - yb, 0.3))
    _obj_from('MX_Env_RoomFloor', bm, [_wet_floor('MX_Env_RoomFloor', base='#393939', puddles=0.62)])
    bars = E._mat('MX_Env_Bars', '#1a1b1d', metal=0.8, rough=0.45)
    bm = bmesh.new()
    for i in range(5):
        E._box(bm, (xl, wy0 + (wy1 - wy0) * (i + 1) / 6, (wz0 + wz1) / 2), (0.11, 0.11, wz1 - wz0))
    E._box(bm, (xl, (wy0 + wy1) / 2, (wz0 + wz1) / 2), (0.08, wy1 - wy0, 0.08))
    _obj_from('MX_Env_WindowBars', bm, [bars])
    # the bank: monitors on an arc round the stage (turned to face it), three rows on a plinth, one big flat hero
    # screen in the middle; each monitor shows a share of the spectrum (the lows in the middle, mirrored out)
    housing = E._grime(E._mat('MX_Env_MonitorBody', '#1c1d1f', rough=0.5), scale=3.0, dark=0.55)
    glass = _glass_material('MX_Env_MonitorGlass')
    cells = _cells_material('MX_Env_MonitorCells', '#a6dcff', glow=2.0)
    hcells = _cells_material('MX_Env_HeroCells', pal[0], accent=True, glow=4.0)
    bm = bmesh.new()
    lays = {k: bm.faces.layers.float.new(k) for k in ('mx_scr', 'mx_hero', 'mx_sw', 'mx_sh', 'mx_b0', 'mx_b1')}
    mw, mh, md, R = K['mw'], K['mh'], K['md'], K['R']
    z0 = fl + 0.42
    hero = {(c, r) for c in (2, 3, 4) for r in (1, 2)}
    groups = sorted({(abs(c - 3), r) for c in range(K['cols']) for r in range(K['rows']) if (c, r) not in hero})
    n = 0
    plinth = bmesh.new()
    for c in range(K['cols']):
        ph = math.radians((c - 3) * K['step'])
        dx, dy = math.sin(ph), math.cos(ph)
        E._box(plinth, (dx * (R + md / 2), dy * (R + md / 2), fl + 0.21), (mw + 0.1, md + 0.3, 0.42), -ph)
        for r in range(K['rows']):
            if (c, r) in hero:
                continue
            gi = groups.index((abs(c - 3), r))
            n += 1
            M = Matrix.Translation((dx * R, dy * R, z0 + r * (mh + 0.06))) @ \
                Matrix.Rotation(-ph + rnd.uniform(-0.025, 0.025), 4, 'Z')
            _monitor(bm, lays, M, mw, mh, md, {'mx_scr': n, 'mx_hero': 0.0, 'mx_b0': gi / len(groups),
                                               'mx_b1': (gi + 1) / len(groups)})
    _monitor(bm, lays, Matrix.Translation((0.0, R, z0 + mh + 0.06)), 5.5, 2 * mh + 0.06, 0.2,
             {'mx_scr': n + 1, 'mx_hero': 1.0, 'mx_b0': 0.0, 'mx_b1': 1.0}, flat=True)
    bank = _obj_from('MX_Env_Monitors', bm, [housing, glass, cells, hcells])
    _obj_from('MX_Env_Plinth', plinth, [concrete])
    mod = _gn_on(bank, 'MX Env Monitors', cells, {'Hero Material': hcells, 'Rows': 7, 'Cells': 12, 'Hero Rows': 16,
                                                  'Hero Cells': 28, 'Low': 0.42, 'Curve': 1.3, 'Gain': 1.0},
                 style='ENV_MONITORS')
    _kd(cells.node_tree.nodes['MX Glow'].outputs[0], 'default_value', 'screens', ['screens'])
    _kd(hcells.node_tree.nodes['MX Glow'].outputs[0], 'default_value',
        'hero * (0.8 + 0.4 * clamp(kick * kickg, 0, 1.5))', ['hero'], ['kick'])
    # dust drifting in the air where the beam falls (Max Hay's dust; XVNI's embers piece, slow, cold, not lit itself)
    du, dmod = _gn_piece('MX Env Embers', 'Dust', _dust_material(), {'Count': 700, 'Width': 8.0, 'Depth': 10.0,
                                                                     'Height': 6.0, 'Floor Height': fl,
                                                                     'Rise (m/s)': 0.04, 'Drift': 0.9,
                                                                     'Size': 0.012, 'Kick Flare': 0.0},
                         loc=(-4.5, 2.0, 0.0), style='ENV_EMBERS')
    du.visible_shadow = False
    _drive_input(du, dmod, 'Size', '0.012 * dust', ['dust'])
    # his beam: a distant narrow warm spot through the window into the fog (the bars cut it), steady
    wc = Vector((xl, (wy0 + wy1) / 2, (wz0 + wz1) / 2))
    land = Vector((-2.6, -1.0, fl))                 # (falling forward across the frame, in front of the stage)
    dv = (land - wc).normalized()
    bmn = _spot('L_Env_Beam', '#ffb36c', 900000.0, tuple(wc - dv * 22.0), tuple(land), cone=12.0, blend=0.75,
                radius=0.08, fog=1.0)
    _kd(bmn.data, 'energy', 'beam', ['beam'])
    fi = _area('L_Env_Fill', '#a6c2ff', 200.0, (2.0, -12.5, top - 1.0), (0.0, 0.0, 0.0), size=4.0, fog=0.0, spec=0.0)
    _kd(fi.data, 'energy', 'fill', ['fill'])
    # the bank's light: on the stage (its back, the floor; no fog), and fog-only twins along the bank, all on the mix
    bl = _area('L_Env_BankLight', '#9fc8ff', 600.0, (0.0, R - 1.2, 1.3), (0.0, -6.0, 0.0), size=12.0, size_y=4.0,
               fog=0.0, spec=0.25)
    _kd(bl.data, 'energy', 'screen_light * (0.35 + 0.8 * clamp(mix * mixg, 0, 1.2))', ['screen_light'], ['mix'])
    for i, x in enumerate((-4.6, 0.0, 4.6)):
        tw = _area('L_Env_ScreenFog_%d' % i, 'accent' if x == 0.0 else '#9fc8ff', 120.0,
                   (x, R * math.cos(math.radians(abs(x) * 6.0)) - 0.8, 1.1), (x * 0.5, -6.0, 0.6), size=4.4,
                   size_y=3.8, fog=1.0, spec=0.0, diff=0.0)
        _kd(tw.data, 'energy', 'fog_glow * (0.3 + 0.8 * clamp(mix * mixg, 0, 1.2))', ['fog_glow'], ['mix'])
    _fog_only_eevee()
