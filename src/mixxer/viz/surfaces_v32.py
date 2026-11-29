"""v32 surfaces, registered with surfaces.py (its KINDS, LABEL and BUILDERS: the Surface menu, make() and swap() find
them like the others):

  CRACKLE  Ducky 3D's crackle plates (NOsImPUo1Vk), made by the shader alone: his Chebychev 'crackle' (F2 - F1 of two
           Voronoi, 'MX Plates' across a metre) through a ramp into the bump - flat-topped plates with bevelled
           seams - and a brick pattern filling a random share of the plates; dark grey metal ('MX Metal'). The seams
           glow 'MX Fire' (his orange) by mx_glow x 'MX Glow', turning 'MX Hot' as they peak; the ring a hit sends
           out (mx_ring) runs 'MX Hot'; the plates a hit picks (a new few per hit: mx_strike, mx_share) flash their
           tops 'MX Accent' at 'MX Plate Glow'. Drawn on the plain's own coordinates (mx_pos), so they turn with it
"""
from . import surfaces
from .surfaces import _T, _core, _new, _out, _rgb, _value


def _voronoi(t, vec, scale, feature, loc):
    v = t.node('ShaderNodeTexVoronoi', loc, voronoi_dimensions='2D', feature=feature, distance='CHEBYCHEV')
    t.link(vec, v.inputs['Vector'])
    t.link(scale, v.inputs['Scale'])
    v.inputs['Randomness'].default_value = 1.0
    return v


def crackle(name, palette='EMBER', glow=1.0):
    m = _new(name, 'CRACKLE')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.4)
    k = c['knobs']
    metal = _rgb(t, 'MX Metal', '#2b2d31', (-1500, 900))
    fire = _rgb(t, 'MX Fire', '#ff5a14', (-1500, 760))
    plates = _value(t, 'MX Plates', 0.55, (-2300, 600))
    seam_w = _value(t, 'MX Seam', 0.035, (-2300, 480))
    pglow = _value(t, 'MX Plate Glow', 0.4, (-2300, 360))
    pos = t.node('ShaderNodeAttribute', (-2300, 200))
    pos.attribute_type, pos.attribute_name = 'GEOMETRY', 'mx_pos'
    vec = pos.outputs['Vector']
    # his crackle: F2 - F1 (Chebychev) = the distance to the nearest seam, in cells
    f1 = _voronoi(t, vec, plates, 'F1', (-2000, 300))
    f2 = _voronoi(t, vec, plates, 'F2', (-2000, 0))
    gap = t.math('SUBTRACT', f2.outputs['Distance'], f1.outputs['Distance'], (-1800, 150))
    seam = t.node('ShaderNodeMapRange', (-1600, 300), clamp=True, interpolation_type='SMOOTHSTEP')
    t.link(gap, seam.inputs['Value'])
    t.link(seam_w, seam.inputs['From Max'])
    seam.inputs['To Min'].default_value, seam.inputs['To Max'].default_value = 1.0, 0.0
    edge = seam.outputs['Result']                      # 1 in a seam, 0 on a plate
    # the plates' height: flat tops, bevelled down into the seams (his ramp before the Bump)
    hgt = t.node('ShaderNodeMapRange', (-1600, 60), clamp=True, interpolation_type='SMOOTHSTEP')
    t.link(gap, hgt.inputs['Value'])
    t.link(t.math('MULTIPLY', seam_w, 3.0, (-1800, -60)), hgt.inputs['From Max'])
    # (his brick fill: a random share of the plates carries a brick pattern, pressed in a little)
    cell = t.node('ShaderNodeSeparateColor', (-1800, -200))
    t.link(f1.outputs['Color'], cell.inputs['Color'])
    brick = t.node('ShaderNodeTexBrick', (-1800, -420))
    t.link(vec, brick.inputs['Vector'])
    brick.inputs['Scale'].default_value = 1.6
    brick.inputs['Mortar Size'].default_value = 0.03
    brick.inputs['Mortar Smooth'].default_value = 0.5
    filled = t.math('LESS_THAN', cell.outputs['Red'], 0.4, (-1600, -200))
    press = t.math('MULTIPLY', t.math('MULTIPLY', brick.outputs['Fac'], filled, (-1400, -300)), 0.3, (-1250, -300))
    height = t.math('SUBTRACT', hgt.outputs['Result'], press, (-1250, 0))
    bump = t.node('ShaderNodeBump', (-1050, 0))
    bump.inputs['Strength'].default_value = 0.7
    bump.inputs['Distance'].default_value = 0.04
    t.link(height, bump.inputs['Height'])
    # the plates a hit picks: a new few per hit (the hit's number reseeds them), their tops flashing
    wn = t.node('ShaderNodeTexWhiteNoise', (-1600, -600), noise_dimensions='4D')
    t.link(f1.outputs['Color'], wn.inputs['Vector'])
    t.link(t.attr('mx_strike', (-1800, -650)), wn.inputs['W'])
    picked = t.math('LESS_THAN', wn.outputs['Value'], t.attr('mx_share', (-1600, -760)), (-1400, -650))
    flash = t.math('MULTIPLY', t.math('MULTIPLY', picked, t.attr('mx_kick', (-1400, -800)), (-1250, -700)),
                   t.math('SUBTRACT', 1.0, edge, (-1400, -900)), (-1100, -750))
    flash = t.math('MULTIPLY', flash, pglow, (-950, -750))
    # the seams' light: fire round the middle, hot as it peaks, the hit's ring hot
    gl = t.math('MAXIMUM', t.attr('mx_glow', (-1500, 500)), 0.0, (-1300, 500))
    ring = t.attr('mx_ring', (-1500, 380))
    hot = t.math('MINIMUM', t.math('ADD', t.math('MULTIPLY', c['shaped'], 0.5, (-1100, 620)),
                                   t.math('MULTIPLY', ring, 0.35, (-1100, 520)), (-950, 560)), 1.0, (-800, 560))
    scol = t.mix_rgb(hot, fire, k['MX Hot'], (-650, 700))
    sstr = t.math('MULTIPLY', t.math('MULTIPLY', edge, gl, (-800, 400)), k['MX Glow'], (-650, 400))
    col = t.mix_rgb(t.math('DIVIDE', flash, t.math('ADD', t.math('ADD', flash, sstr, (-500, 300)), 0.0001,
                                                      (-400, 300)), (-300, 300)), scol, k['MX Accent'], (-150, 600))
    strength = t.math('ADD', sstr, flash, (-150, 300))
    # (the metal: a fine noise breaking up its roughness)
    nz = t.node('ShaderNodeTexNoise', (-1300, -1000))
    t.link(vec, nz.inputs['Vector'])
    nz.inputs['Scale'].default_value = 3.0
    nz.inputs['Detail'].default_value = 8.0
    rg = t.node('ShaderNodeMapRange', (-1100, -1000), clamp=True)
    t.link(nz.outputs['Fac'], rg.inputs['Value'])
    rg.inputs['From Min'].default_value, rg.inputs['From Max'].default_value = 0.35, 0.65
    rg.inputs['To Min'].default_value, rg.inputs['To Max'].default_value = -0.12, 0.12
    rough = t.math('ADD', k['MX Roughness'], rg.outputs['Result'], (-900, -1000))
    b = t.node('ShaderNodeBsdfPrincipled', (200, 400))
    t.link(metal, b.inputs['Base Color'])
    b.inputs['Metallic'].default_value = 0.7
    t.link(rough, b.inputs['Roughness'])
    t.link(bump.outputs['Normal'], b.inputs['Normal'])
    t.link(col, b.inputs['Emission Color'])
    t.link(strength, b.inputs['Emission Strength'])
    _out(t, b.outputs[0], (600, 400))
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ registry
for _k, _fn, _lab, _desc in (
        ('CRACKLE', crackle, 'Crackle Plates', 'Ducky 3D: dark metal plates with bevelled seams, the seams glowing '
                                               'orange round the middle'),):
    surfaces.BUILDERS[_k] = _fn
    if not any(k == _k for k, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab
for _nm, _lab in (('MX Plates', 'Plates'), ('MX Seam', 'Seam Width'), ('MX Plate Glow', 'Plate Flash')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_VALUES):
        surfaces.EXTRA_VALUES.append((_nm, _lab))
