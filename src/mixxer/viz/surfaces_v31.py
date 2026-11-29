"""v31 surfaces, registered with surfaces.py (its KINDS, LABEL and BUILDERS: the Surface menu, make() and swap() find
them like the others):

  WAVYTILES  Ducky 3D's tile flight (W9eAVW4G8ws): dark glossy metal ('MX Metal' #0b0c0f, metallic 0.85, roughness
             'MX Roughness' 0.22 broken up a little by a fine noise) that mirrors the few glowing tiles; a glowing
             tile (its light in mx_glow) blue ('MX Accent') or orange ('MX Fire', where mx_alt is 1), turning
             'MX Hot' as it peaks, strength mx_glow x 'MX Glow'
"""
from . import crt, surfaces
from .surfaces import _T, _core, _new, _out, _rgb


def wavy_tiles(name, palette='STEEL', glow=1.0):
    m = _new(name, 'WAVYTILES')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.22)
    k = c['knobs']
    metal = _rgb(t, 'MX Metal', '#0b0c0f', (-900, 900))
    fire = _rgb(t, 'MX Fire', '#ff6a1c', (-900, 760))
    alt = t.attr('mx_alt', (-1100, 640))
    gl = t.math('MAXIMUM', t.attr('mx_glow', (-1100, 500)), 0.0, (-900, 500))
    # (the glow's colour: blue or orange by the tile, turning hot as it peaks)
    base = t.mix_rgb(alt, k['MX Accent'], fire, (-600, 700))
    hot = t.math('MINIMUM', t.math('MAXIMUM', t.math('SUBTRACT', gl, 3.0, (-800, 420)), 0.0, (-700, 420)), 1.0,
                 (-600, 420))
    hot = t.math('MULTIPLY', hot, 0.45, (-500, 420))
    col = t.mix_rgb(hot, base, k['MX Hot'], (-400, 600))
    nz = t.node('ShaderNodeTexNoise', (-900, 260))
    nz.inputs['Scale'].default_value = 14.0
    nz.inputs['Detail'].default_value = 4.0
    rg = t.node('ShaderNodeMapRange', (-700, 260), clamp=True)
    t.link(nz.outputs['Fac'], rg.inputs['Value'])
    rg.inputs['From Min'].default_value, rg.inputs['From Max'].default_value = 0.3, 0.7
    rg.inputs['To Min'].default_value, rg.inputs['To Max'].default_value = -0.06, 0.06
    rough = t.math('ADD', k['MX Roughness'], rg.outputs['Result'], (-500, 260))
    # (v32: 'MX CRT' - every glowing tile a small CRT screen: a bezel, its own scan lines and phosphor stripes, a
    # bulge of light in the middle, and on the tiles the visualizer marks (mx_glyph) a HUD readout drawn on it)
    tuv = t.node('ShaderNodeAttribute', (-1100, -300))
    tuv.attribute_type, tuv.attribute_name = 'GEOMETRY', 'mx_tuv'
    col = crt.tile(t, col, surfaces._value(t, 'MX CRT', 0.0, (-1100, -500)), tuv.outputs['Vector'],
                   t.attr('mx_glyph', (-1100, -650)), t.attr('mx_val', (-1100, -800)))
    b = t.node('ShaderNodeBsdfPrincipled', (-100, 500))
    t.link(metal, b.inputs['Base Color'])
    b.inputs['Metallic'].default_value = 0.85
    t.link(rough, b.inputs['Roughness'])
    t.link(col, b.inputs['Emission Color'])
    t.link(t.math('MULTIPLY', gl, k['MX Glow'], (-300, 300)), b.inputs['Emission Strength'])
    _out(t, b.outputs[0], (300, 400))
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ registry
for _k, _fn, _lab, _desc in (
        ('WAVYTILES', wavy_tiles, 'Wavy Tiles', 'Ducky 3D: dark glossy metal tiles mirroring the few that glow, '
                                                'blue or orange'),):
    surfaces.BUILDERS[_k] = _fn
    if not any(k == _k for k, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab
for _nm, _lab in (('MX Fire', 'Fire'),):
    if not any(n == _nm for n, _l in surfaces.EXTRA_COLORS):
        surfaces.EXTRA_COLORS.append((_nm, _lab))
for _nm, _lab in (('MX CRT', 'CRT'), ('MX Dash', 'Dashes'), ('MX Dashes', 'Dashes a Streak')):      # (v32)
    if not any(n == _nm for n, _l in surfaces.EXTRA_VALUES):
        surfaces.EXTRA_VALUES.append((_nm, _lab))
