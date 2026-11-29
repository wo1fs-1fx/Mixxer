"""v27 surfaces (part c), registered with surfaces.py (its KINDS, LABEL and BUILDERS: the Surface menu, make() and
swap() find them like the others):

  TOON     TheMathewFlames: flat colour bands from one base colour (shadow pulled toward blue-violet, light warmer and
           paler, a hot band on the peaks) cut from the drive, ink where a visualizer draws its outlines (mx_glow 0);
           flat emission, no reflections: exact colours under the Standard view
  KALEIDO  Max Hay: his kaleidoscope cube's faces: the face UVs folded eight ways into a Magic texture through an
           icy ramp in the accent, its dark parts cut away (the cut, the distortion and the drift come from the
           visualizer), a metallic core, a glass shell the light passes through, glowing lines on top
  WELLS    Max Hay: his temple stone with glowing well bottoms (a visualizer's mx_glow 1 parts) and a glow ring
           (mx_role 1: his Glow Ring's soft band in a colour of its own, amber)
"""
import bpy

from . import surfaces
from .surfaces import _T, _core, _facing, _new, _out, _rgb, _value


# ------------------------------------------------------------------------------------ shared
def _hsv_shift(t, rgb, hue, amt, sat, val, loc, clamp=False):
    """TheMathewFlames' derive_bands as nodes: in display space (gamma 2.2), the hue pulled toward `hue` by `amt` the
    short way round, saturation and value scaled."""
    x, y = loc
    g = t.node('ShaderNodeGamma', (x, y))
    t.link(rgb, g.inputs['Color'])
    g.inputs['Gamma'].default_value = 1.0 / 2.2
    sep = t.node('ShaderNodeSeparateColor', (x + 150, y), mode='HSV')
    t.link(g.outputs[0], sep.inputs[0])
    d = t.math('SUBTRACT', t.math('FLOORED_MODULO', t.math('SUBTRACT', hue + 0.5, sep.outputs[0], (x + 300, y + 60)),
                                  1.0, (x + 450, y + 60)), 0.5, (x + 600, y + 60))
    h = t.math('FLOORED_MODULO', _madd(t, d, amt, sep.outputs[0], (x + 750, y + 60)), 1.0, (x + 900, y + 60))
    s = t.math('MINIMUM', t.math('MULTIPLY', sep.outputs[1], sat, (x + 300, y - 60)), 1.0, (x + 450, y - 60))
    v = t.math('MULTIPLY', sep.outputs[2], val, (x + 300, y - 160))
    if clamp:
        v = t.math('MINIMUM', v, 1.0, (x + 450, y - 160))
    comb = t.node('ShaderNodeCombineColor', (x + 1050, y), mode='HSV')
    t.link(h, comb.inputs[0])
    t.link(s, comb.inputs[1])
    t.link(v, comb.inputs[2])
    g2 = t.node('ShaderNodeGamma', (x + 1200, y))
    t.link(comb.outputs[0], g2.inputs['Color'])
    g2.inputs['Gamma'].default_value = 2.2
    return g2.outputs[0]


def _madd(t, a, b, c, loc):
    """a * b + c."""
    s = t.math('MULTIPLY_ADD', a, b, loc)
    if isinstance(c, bpy.types.NodeSocket):
        t.link(c, s.node.inputs[2])
    else:
        s.node.inputs[2].default_value = c
    return s


def _stops(t, fac, stops, loc):
    """A colour ramp whose stops are sockets: [(position, colour socket), ...] blended piecewise linearly."""
    x, y = loc
    col = stops[0][1]
    for k in range(1, len(stops)):
        mr = t.node('ShaderNodeMapRange', (x + 170 * k, y - 140), clamp=True)
        t.link(fac, mr.inputs['Value'])
        mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = stops[k - 1][0], stops[k][0]
        col = t.mix_rgb(mr.outputs['Result'], col, stops[k][1], (x + 170 * k, y))
    return col


def _times(t, col, f, loc):
    """A colour scaled by a number (a socket or a value)."""
    n = t.node('ShaderNodeVectorMath', loc, operation='SCALE')
    t.link(col, n.inputs[0])
    if isinstance(f, bpy.types.NodeSocket):
        t.link(f, n.inputs['Scale'])
    else:
        n.inputs['Scale'].default_value = f
    return n.outputs['Vector']


def _is(t, v, target, loc):
    """1 where the attribute equals `target` (roles are whole numbers)."""
    n = t.node('ShaderNodeMath', loc, operation='COMPARE')
    t.link(v, n.inputs[0])
    n.inputs[1].default_value = target
    n.inputs[2].default_value = 0.25
    return n.outputs[0]


def _smooth(t, v, e0, e1, loc):
    mr = t.node('ShaderNodeMapRange', loc, clamp=True, interpolation_type='SMOOTHSTEP')
    t.link(v, mr.inputs['Value'])
    mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = e0, e1
    return mr.outputs['Result']


# ------------------------------------------------------------------------------------ TOON (TheMathewFlames)
def toon(name, palette='STEEL', glow=1.0):
    """Flat bands from the accent: the drive (value^gamma + base, fading with age) picks shadow below 0.12, the accent,
    light above 0.62 and a hot band above 0.95 (his derive_bands: shadow hue toward 0.66 by 0.35, saturation x1.1,
    value x0.36; light hue toward 0.14 by 0.12, saturation x0.75, value x1.4; the hot band the palette's peak
    colour). mx_glow mixes it toward the ink colour ('MX Ink Colour', his #0e0818): 0 is ink (the outlines a
    visualizer draws), 1 the full band. Flat emission at 'MX Glow' (1: the exact colours under the Standard view),
    black and matte underneath."""
    m = _new(name, 'TOON')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.5, rough=1.0)
    k = c['knobs']
    ink = _rgb(t, 'MX Ink Colour', '#0e0818', (-700, 1150))
    shadow = _hsv_shift(t, k['MX Accent'], 0.66, 0.35, 1.1, 0.36, (-2300, 1500))
    light = _hsv_shift(t, k['MX Accent'], 0.14, 0.12, 0.75, 1.4, (-2300, 1100), clamp=True)
    lv = t.math('MULTIPLY', t.math('ADD', c['shaped'], k['MX Base Glow'], (-500, 700)), c['keep'], (-350, 700))
    col = t.mix_rgb(t.math('GREATER_THAN', lv, 0.12, (-200, 820)), shadow, k['MX Accent'], (-50, 900))
    col = t.mix_rgb(t.math('GREATER_THAN', lv, 0.62, (-200, 700)), col, light, (100, 900))
    col = t.mix_rgb(t.math('GREATER_THAN', lv, 0.95, (-200, 580)), col, k['MX Hot'], (250, 900))
    col = t.mix_rgb(t.attr('mx_glow', (-200, 400)), ink, col, (400, 900))
    b = t.node('ShaderNodeBsdfPrincipled', (800, 0))
    b.inputs['Base Color'].default_value = (0.0, 0.0, 0.0, 1.0)
    b.inputs['Roughness'].default_value = 1.0
    b.inputs['Specular IOR Level'].default_value = 0.0
    t.link(col, b.inputs['Emission Color'])
    t.link(k['MX Glow'], b.inputs['Emission Strength'])
    _out(t, b.outputs[0])
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ KALEIDO (Max Hay)
def kaleido(name, palette='STEEL', glow=1.3):
    """His kaleido_material on the visualizer's roles (mx_role: 0 a pattern layer, 1 the core, 2 the glass shell, 3 a
    line). The face UVs (mx_uv) folded about the centre and the diagonal (|uv - 0.5| -> max, min: eight mirror
    images), moved by mx_off and per layer (mx_layer), scaled by 'MX Pattern', into a Magic texture (scale 3,
    depth 3, distortion mx_dist). His ICE ramp in the accent spans the visible part (cut - 0.04 .. 0.92: near black,
    the accent darkened, accent toward peak, the peak, back, near white); below the cut (mx_cut) the layer is see-
    through (a 0.08 soft edge, dithered). The core is opaque and metallic (0.85) with a sixth of the glow; the lines
    glow in the peak colour toward white at three times the pattern's light. The shell is a film of dark glass: nearly
    clear face on, more of it toward its edges (Layer Weight Facing cubed as the Fresnel: alpha 0.06 .. 0.51, a faint
    sheen of the peak colour there), glossy - and it does not refract: EEVEE draws a refracting surface as an opaque
    box showing only what was drawn before it (the room, or black), never the layers inside. One Principled for every
    role, Dithered, no Light Path: EEVEE and Cycles shade it alike."""
    m = _new(name, 'KALEIDO')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.35, gamma=1.3, fade=0.0, rough=0.35)
    k = c['knobs']
    scale = _value(t, 'MX Pattern', 0.75, (-2100, -700))
    role, layer = t.attr('mx_role', (-1300, -1500)), t.attr('mx_layer', (-2300, -1000))
    cut, dist = t.attr('mx_cut', (-900, -1300)), t.attr('mx_dist', (-1100, -1000))
    au = t.node('ShaderNodeAttribute', (-2500, -800), attribute_type='GEOMETRY', attribute_name='mx_uv')
    ao = t.node('ShaderNodeAttribute', (-2500, -1150), attribute_type='GEOMETRY', attribute_name='mx_off')
    sub = t.node('ShaderNodeVectorMath', (-2300, -800), operation='SUBTRACT')
    t.link(au.outputs['Vector'], sub.inputs[0])
    sub.inputs[1].default_value = (0.5, 0.5, 0.0)
    ab = t.node('ShaderNodeVectorMath', (-2150, -800), operation='ABSOLUTE')
    t.link(sub.outputs['Vector'], ab.inputs[0])
    sep = t.node('ShaderNodeSeparateXYZ', (-2000, -800))
    t.link(ab.outputs['Vector'], sep.inputs[0])
    fold = t.node('ShaderNodeCombineXYZ', (-1700, -800))
    t.link(t.math('MAXIMUM', sep.outputs['X'], sep.outputs['Y'], (-1850, -740)), fold.inputs['X'])
    t.link(t.math('MINIMUM', sep.outputs['X'], sep.outputs['Y'], (-1850, -860)), fold.inputs['Y'])
    # each layer another part of the pattern (his: a random offset, scale 0.8-1.3 and a turn per layer)
    lay = t.node('ShaderNodeCombineXYZ', (-2100, -1000))
    t.link(t.math('MULTIPLY', layer, 0.31, (-2300, -1100)), lay.inputs['X'])
    t.link(t.math('MULTIPLY', layer, 0.53, (-2300, -1200)), lay.inputs['Y'])
    loc = t.node('ShaderNodeVectorMath', (-1900, -1050), operation='ADD')
    t.link(lay.outputs[0], loc.inputs[0])
    t.link(ao.outputs['Vector'], loc.inputs[1])
    rot = t.node('ShaderNodeCombineXYZ', (-1900, -1250))
    t.link(t.math('MULTIPLY', layer, 0.45, (-2100, -1300)), rot.inputs['Z'])
    sc = t.math('MULTIPLY', scale, _madd(t, layer, 0.22, 1.0, (-2100, -1400)), (-1900, -1400))
    mp = t.node('ShaderNodeMapping', (-1500, -900))
    t.link(fold.outputs[0], mp.inputs['Vector'])
    t.link(loc.outputs['Vector'], mp.inputs['Location'])
    t.link(rot.outputs[0], mp.inputs['Rotation'])
    t.link(sc, mp.inputs['Scale'])
    mg = t.node('ShaderNodeTexMagic', (-1300, -900), turbulence_depth=3)
    t.link(mp.outputs['Vector'], mg.inputs['Vector'])
    mg.inputs['Scale'].default_value = 3.0
    t.link(dist, mg.inputs['Distortion'])
    fac = mg.outputs['Fac']
    # the ramp spans the visible part only: (fac - (cut - 0.04)) / (0.96 - cut)
    tr = t.math('DIVIDE', t.math('SUBTRACT', fac, t.math('SUBTRACT', cut, 0.04, (-1100, -1350)), (-950, -1250)),
                t.math('SUBTRACT', 0.96, cut, (-1100, -1450)), (-800, -1300), clamp=True)
    acc, hot = k['MX Accent'], k['MX Hot']
    stops = [(0.0, _times(t, acc, 0.035, (-900, -400))), (0.25, _times(t, acc, 0.3, (-900, -500))),
             (0.5, t.mix_rgb(0.6, acc, hot, (-900, -600))), (0.68, hot),
             (0.84, t.mix_rgb(0.75, acc, hot, (-900, -700))),
             (1.0, t.mix_rgb(0.55, hot, (1.0, 1.0, 1.0, 1.0), (-900, -800)))]
    col = _stops(t, tr, stops, (-700, -500))
    is_core, is_glass, is_line = _is(t, role, 1.0, (-700, -1500)), _is(t, role, 2.0, (-700, -1600)), \
        _is(t, role, 3.0, (-700, -1700))
    col = t.mix_rgb(is_line, col, t.mix_rgb(0.35, hot, (1.0, 1.0, 1.0, 1.0), (250, -650)), (400, -500))
    alpha = t.node('ShaderNodeMapRange', (-500, -1300), clamp=True)
    t.link(fac, alpha.inputs['Value'])
    t.link(cut, alpha.inputs['From Min'])
    t.link(t.math('ADD', cut, 0.08, (-700, -1350)), alpha.inputs['From Max'])
    a = t.math('MAXIMUM', alpha.outputs['Result'], t.math('ADD', is_core, is_line, (-500, -1500)), (-300, -1400))
    # the strength: the drive, a sixth on the core, three times it on the lines (they read over the pattern); the
    # colour lives in the light: the layers' own colour is a quarter of it (a bright room must not wash it out)
    f = t.math('MULTIPLY', _madd(t, is_core, -0.85, 1.0, (-300, -1600)), _madd(t, is_line, 2.0, 1.0, (-300, -1750)),
               (-150, -1650))
    s = t.math('MULTIPLY', c['strength'], f, (0, -1600))
    # the shell: nearly clear face on, more of it and a faint sheen toward its edges (the Fresnel), no light of its own
    fr = t.math('POWER', _facing(t, 0.5, (-700, -1900)), 3.0, (-500, -1900))
    a = _madd(t, t.math('SUBTRACT', _madd(t, fr, 0.45, 0.06, (-300, -1950)), a, (-150, -1900)), is_glass, a,
              (0, -1850))
    sheen = t.math('MULTIPLY', t.math('MULTIPLY', fr, k['MX Glow'], (-300, -2050)), 0.15, (-150, -2050))
    s = _madd(t, t.math('SUBTRACT', sheen, s, (0, -2000)), is_glass, s, (150, -1850))
    base = _times(t, col, _madd(t, is_core, 0.75, 0.25, (150, 300)), (300, 300))
    base = t.mix_rgb(is_glass, base, _times(t, acc, 0.03, (150, 450)), (450, 300))
    rough = _madd(t, t.math('SUBTRACT', 0.05, k['MX Roughness'], (150, 150)), is_glass, k['MX Roughness'], (300, 150))
    b = t.node('ShaderNodeBsdfPrincipled', (600, 0))
    t.link(base, b.inputs['Base Color'])
    t.link(t.math('MULTIPLY', is_core, 0.85, (300, 200)), b.inputs['Metallic'])
    t.link(rough, b.inputs['Roughness'])
    t.link(t.mix_rgb(is_glass, col, hot, (450, -500)), b.inputs['Emission Color'])
    t.link(s, b.inputs['Emission Strength'])
    t.link(a, b.inputs['Alpha'])
    _out(t, b.outputs[0])
    if hasattr(m, 'use_raytrace_refraction'):
        m.use_raytrace_refraction = False                   # (no refraction: an older build of it may have had it)
    m.surface_render_method = 'DITHERED'
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ WELLS (Max Hay)
def wells(name, palette='EMBER', glow=1.6):
    """His Stone Temple (dark 0.045 to light grey stone 'MX Stone', noise x Voronoi speckle, roughness 0.55-0.92, a
    little bump), the visualizer's lit parts (mx_glow) glowing in the drive's colour over black (a little uneven:
    never flat emission), and the ring (mx_role 1): his Glow Ring's band on the ring's radius (mx_rr: in from 0.74 to
    0.8, out from 0.92 to 1.07) in 'MX Ring' (his amber) at 'MX Ring Glow' (his 10; 6 keeps it amber under AgX),
    see-through beside the band."""
    m = _new(name, 'WELLS')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.02, gamma=1.6, fade=0.7, rough=0.75)
    stone = _rgb(t, 'MX Stone', '#959592', (-1100, 1100))
    ring_c = _rgb(t, 'MX Ring', '#ffae55', (-300, -1600))
    ring_g = _value(t, 'MX Ring Glow', 6.0, (-300, -1750))
    tc = t.node('ShaderNodeTexCoord', (-1900, 800))
    vs = t.node('ShaderNodeVectorMath', (-1700, 800), operation='SCALE')
    t.link(tc.outputs['Object'], vs.inputs[0])
    vs.inputs['Scale'].default_value = 1.4
    nz = t.node('ShaderNodeTexNoise', (-1500, 900))
    nz.inputs['Scale'].default_value, nz.inputs['Detail'].default_value = 3.0, 8.0
    nz.inputs['Roughness'].default_value = 0.65
    t.link(vs.outputs['Vector'], nz.inputs['Vector'])
    vo = t.node('ShaderNodeTexVoronoi', (-1500, 650))
    vo.inputs['Scale'].default_value = 9.0
    t.link(vs.outputs['Vector'], vo.inputs['Vector'])
    spk = t.math('MULTIPLY', nz.outputs['Fac'], _madd(t, vo.outputs['Distance'], 0.22, 0.78, (-1300, 650)),
                 (-1150, 800))
    pat = t.node('ShaderNodeMapRange', (-1000, 800), clamp=True)
    t.link(spk, pat.inputs['Value'])
    pat.inputs['From Min'].default_value, pat.inputs['From Max'].default_value = 0.2, 0.62
    p = pat.outputs['Result']
    dark = _times(t, stone, 0.15, (-900, 1100))
    base = t.mix_rgb(p, dark, stone, (-700, 1000))
    lit = t.attr('mx_glow', (-700, 400))
    base = t.mix_rgb(lit, base, (0.0, 0.0, 0.0, 1.0), (-500, 1000))
    rough = t.node('ShaderNodeMapRange', (-700, 600), clamp=True)
    t.link(p, rough.inputs['Value'])
    rough.inputs['To Min'].default_value, rough.inputs['To Max'].default_value = 0.92, 0.55
    bump = t.node('ShaderNodeBump', (-500, 600))
    bump.inputs['Strength'].default_value, bump.inputs['Distance'].default_value = 0.3, 0.02
    t.link(spk, bump.inputs['Height'])
    s = t.math('MULTIPLY', c['strength'], _madd(t, p, 0.5, 0.75, (100, -400)), (250, -350))
    b = t.node('ShaderNodeBsdfPrincipled', (600, 200))
    t.link(base, b.inputs['Base Color'])
    t.link(rough.outputs['Result'], b.inputs['Roughness'])
    b.inputs['Specular IOR Level'].default_value = 0.35
    t.link(bump.outputs['Normal'], b.inputs['Normal'])
    t.link(c['color'], b.inputs['Emission Color'])
    t.link(s, b.inputs['Emission Strength'])
    # the ring: his band on the radius, see-through beside it
    rr = t.attr('mx_rr', (-700, -1300))
    band = t.math('MULTIPLY', _smooth(t, rr, 0.74, 0.8, (-500, -1250)),
                  t.math('SUBTRACT', 1.0, _smooth(t, rr, 0.92, 1.07, (-500, -1400)), (-350, -1400)), (-200, -1300))
    em = t.node('ShaderNodeEmission', (300, -1300))
    t.link(ring_c, em.inputs['Color'])
    rs = t.math('MULTIPLY', t.math('MULTIPLY', band, ring_g, (0, -1450)), c['val'], (150, -1450))
    t.link(rs, em.inputs['Strength'])
    tr = t.node('ShaderNodeBsdfTransparent', (300, -1500))
    ring = t.node('ShaderNodeMixShader', (500, -1350))
    t.link(band, ring.inputs[0])
    t.link(tr.outputs[0], ring.inputs[1])
    t.link(em.outputs[0], ring.inputs[2])
    mx = t.node('ShaderNodeMixShader', (900, 0))
    t.link(t.math('GREATER_THAN', t.attr('mx_role', (500, -300)), 0.5, (700, -300)), mx.inputs[0])
    t.link(b.outputs[0], mx.inputs[1])
    t.link(ring.outputs[0], mx.inputs[2])
    _out(t, mx.outputs[0])
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ registry
for _k, _fn, _lab, _desc in (
        ('TOON', toon, 'Toon Bands', 'TheMathewFlames: flat colour bands from the accent cut by loudness, ink '
                                     'outlines, no reflections (exact colours under the Standard view)'),
        ('KALEIDO', kaleido, 'Kaleidoscope', 'Max Hay: a mandala folded eight ways across each face in icy tones '
                                             'of the accent, its dark parts see-through'),
        ('WELLS', wells, 'Stone Wells', 'Max Hay: grey temple stone with glowing well bottoms and an amber ring')):
    surfaces.BUILDERS[_k] = _fn
    if not any(k == _k for k, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab
for _nm, _lab in (('MX Ink Colour', 'Ink Colour'), ('MX Stone', 'Stone'), ('MX Ring', 'Ring')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_COLORS):
        surfaces.EXTRA_COLORS.append((_nm, _lab))
if not any(n == 'MX Ring Glow' for n, _l in surfaces.EXTRA_VALUES):
    surfaces.EXTRA_VALUES.append(('MX Ring Glow', 'Ring Glow'))
