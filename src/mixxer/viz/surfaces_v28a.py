"""v28 surfaces (part a), registered with surfaces.py (its KINDS, LABEL and BUILDERS: the Surface menu, make() and
swap() find them like the others). Each keeps the shared drive (surfaces._core: the knobs the panel, the reactions and
My Looks know):

  GOLD     Ducky 3D's ring gold: Metallic 1, his warm yellow ('MX Gold'), Roughness 0.3, a gold specular tint and a fine
           noise bump ('MX Pattern' its scale: his 60); it needs a light to show (his one wide sun). Where a visualizer
           lights it (mx_glow) the drive glows on top
  NETWORK  Ducky 3D's concert network, by the part a visualizer marks (mx_part): the wires (0) dark metal ('MX Wire'),
           the nodes (1) darker metal with his rim of light where they are lit, the core (2) nothing but that rim - a
           ring of light round a dark disc; the rim's light is the drive, the accent running to the hot colour at its
           brightest
"""
from . import surfaces
from .materials import lin
from .surfaces import _T, _core, _new, _out, _rgb, _value


def _grey(v):
    return (v, v, v, 1.0)


def _mixf(t, fac, a, b, loc):
    n = t.node('ShaderNodeMix', loc, data_type='FLOAT', clamp_factor=True)
    for ident, v in (('Factor_Float', fac), ('A_Float', a), ('B_Float', b)):
        s = next(x for x in n.inputs if x.identifier == ident)
        if isinstance(v, (int, float)):
            s.default_value = v
        else:
            t.link(v, s)
    return next(x for x in n.outputs if x.identifier == 'Result_Float')


# ------------------------------------------------------------------------------------ GOLD (Ducky 3D)
def gold(name, palette='GOLD', glow=4.0):
    """His DK_Gold: Principled Metallic 1, base #e6b24c, Roughness 0.3 ('MX Roughness'), Specular Tint #f6d27a, a Bump
    (Strength 0.08, Distance 0.01) of a Noise (Detail 8) on the object's coordinates, scale 'MX Pattern'. The drive's
    light is its emission (zero where mx_glow is 0: the bands; the glowing lines inside them)."""
    m = _new(name, 'GOLD')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.4, fade=0.0, rough=0.3)
    k = c['knobs']
    base = _rgb(t, 'MX Gold', '#e6b24c', (300, 520))
    scale = _value(t, 'MX Pattern', 60.0, (-1300, -700))
    tc = t.node('ShaderNodeTexCoord', (-1300, -900))
    nz = t.node('ShaderNodeTexNoise', (-1100, -850))
    nz.inputs['Detail'].default_value = 8.0
    t.link(tc.outputs['Object'], nz.inputs['Vector'])
    t.link(scale, nz.inputs['Scale'])
    bump = t.node('ShaderNodeBump', (-850, -850))
    bump.inputs['Strength'].default_value = 0.08
    bump.inputs['Distance'].default_value = 0.01
    t.link(nz.outputs[0], bump.inputs['Height'])
    b = t.node('ShaderNodeBsdfPrincipled', (800, 0))
    t.link(base, b.inputs['Base Color'])
    b.inputs['Metallic'].default_value = 1.0
    t.link(k['MX Roughness'], b.inputs['Roughness'])
    b.inputs['Specular Tint'].default_value = lin('#f6d27a') + (1.0,)
    t.link(bump.outputs['Normal'], b.inputs['Normal'])
    t.link(c['color'], b.inputs['Emission Color'])
    t.link(c['strength'], b.inputs['Emission Strength'])
    _out(t, b.outputs[0])
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ NETWORK (Ducky 3D)
def network(name, palette='SICK', glow=6.0):
    """His three materials in one, by mx_part: DK_NetWire (#2c302d, Metallic 0.8, Roughness 0.3 'MX Roughness'),
    DK_NetNode (#1a1d1b, Metallic 0.6, Roughness 0.2) and EMIT_RingCore (emission only, no reflections). The rim: Layer
    Weight Facing (Blend 0.4) through a B-Spline ramp - 0.45 black to 0.95 full on the nodes, 0.55 to 0.97 on the core
    (a thinner, sharper ring) - times the drive (glow x (base + value^gamma) x mx_glow: his twinkle and the core's
    flare come in through mx_glow); its colour the accent, running to the hot colour where the ring is brightest."""
    m = _new(name, 'NETWORK')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.5, gamma=1.6, fade=0.0, rough=0.3)
    k = c['knobs']
    wire = _rgb(t, 'MX Wire', '#2c302d', (100, 700))
    part = t.attr('mx_part', (-1400, 700))
    is_core = t.math('GREATER_THAN', part, 1.5, (-1200, 760))
    is_node = t.math('SUBTRACT', t.math('MINIMUM', part, 1.0, (-1200, 640)), is_core, (-1050, 640))
    lw = t.node('ShaderNodeLayerWeight', (-1400, -700))
    lw.inputs['Blend'].default_value = 0.4
    rn = t.ramp(lw.outputs['Facing'], [(0.45, _grey(0.0)), (0.95, _grey(1.0))], (-1200, -600), 'B_SPLINE')
    rc = t.ramp(lw.outputs['Facing'], [(0.55, _grey(0.0)), (0.97, _grey(1.0))], (-1200, -850), 'B_SPLINE')
    rim = _mixf(t, is_core, rn.outputs['Color'], rc.outputs['Color'], (-900, -700))
    heat = t.node('ShaderNodeMapRange', (-700, -500), interpolation_type='SMOOTHSTEP', clamp=True)
    t.link(rim, heat.inputs['Value'])
    heat.inputs['From Min'].default_value, heat.inputs['From Max'].default_value = 0.55, 1.0
    hot = t.math('ADD', heat.outputs['Result'], t.math('MULTIPLY', c['shaped'], 0.35, (-700, -350)), (-500, -420),
                 clamp=True)
    col = t.mix_rgb(hot, k['MX Accent'], k['MX Hot'], (-300, 300))
    s = t.math('MULTIPLY', c['strength'], rim, (400, -300))
    base = t.mix_rgb(is_node, wire, lin('#1a1d1b') + (1.0,), (300, 600))
    base = t.mix_rgb(is_core, base, (0.0, 0.0, 0.0, 1.0), (450, 600))
    metal = _mixf(t, is_core, _mixf(t, is_node, 0.8, 0.6, (300, 400)), 0.0, (450, 400))
    rough = _mixf(t, is_core, _mixf(t, is_node, k['MX Roughness'], 0.2, (300, 250)), 1.0, (450, 250))
    spec = t.math('MULTIPLY', t.math('SUBTRACT', 1.0, is_core, (300, 120)), 0.5, (450, 120))
    b = t.node('ShaderNodeBsdfPrincipled', (800, 0))
    t.link(base, b.inputs['Base Color'])
    t.link(metal, b.inputs['Metallic'])
    t.link(rough, b.inputs['Roughness'])
    t.link(spec, b.inputs['Specular IOR Level'])
    t.link(col, b.inputs['Emission Color'])
    t.link(s, b.inputs['Emission Strength'])
    _out(t, b.outputs[0])
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ registry
for _k, _fn, _lab, _desc in (
        ('GOLD', gold, 'Gold', 'Ducky 3D: warm polished gold with a fine grain that needs a light to show; glowing '
                               'lines where the music lights it'),
        ('NETWORK', network, 'Network', 'Ducky 3D: dark metal wires and nodes, the lit nodes and the core rimmed with '
                                        'a ring of light')):
    surfaces.BUILDERS[_k] = _fn
    if not any(k == _k for k, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab
for _nm, _lab in (('MX Gold', 'Gold'), ('MX Wire', 'Wires')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_COLORS):
        surfaces.EXTRA_COLORS.append((_nm, _lab))
