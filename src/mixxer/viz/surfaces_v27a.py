"""v27 surfaces, part a, registered with surfaces.py (its KINDS, LABEL and BUILDERS: the Surface menu, make() and swap()
find them like the others). Each keeps the shared drive (surfaces._core: the knobs the panel, the reactions and My Looks
know) and reads the attributes every visualizer stores:

  STORM  Bad Normals' particle orb: light with nothing behind it, its colour by age - white-hot where it is new (the
         orb's core), the peak colour, the accent where it is oldest (the orb's skin) - and dimmer with age (his
         strength fall-off is the Age Fade); added to a fully transparent surface, so dense paths pile up into a glow
  AO     Bad Normals' extrude-fractal shading: ambient occlusion through his ramp times the age, slate in the crevices
         (and where it is oldest) to lilac at the tips ('MX Tone Low' / 'MX Tone High'), lit by the set's light, with
         the drive glowing on top
  SHELL  CGMatter's lantern shells: a matte clay ('MX Tone Mid') that catches the light it holds and throws hard
         shadows; only where the visualizer marks it (mx_glow: a thin line round each rim) does the drive glow
  PETAL  MTR Animation's petal: the accent darkened to crimson, streaked with veins along the petal, darker toward the
         base and at the edges, a little translucent (light from behind glows through); his dark green for leaves
"""
from . import surfaces
from .surfaces import _T, _core, _new, _out, _rgb


def _smooth(t, v, a, b, loc):
    """smoothstep(a, b, v) as a Map Range."""
    n = t.node('ShaderNodeMapRange', loc, interpolation_type='SMOOTHSTEP', clamp=True)
    t.link(v, n.inputs['Value'])
    n.inputs['From Min'].default_value, n.inputs['From Max'].default_value = a, b
    return n.outputs['Result']


# ------------------------------------------------------------------------------------ STORM (Bad Normals)
def storm(name, palette='BLOOD', glow=3.0):
    """His orb material on the shared drive: Emission + Transparent, the colour by mx_age along his Leaky Storm ramp
    (#fff1c9 at 0, #ff9a1f at 0.4, #e0161b at 1: here the peak colour lifted to a warm white by a 0.3 power, the peak
    colour, the accent), the strength x (1 - Age Fade x age) (his fall-off to 0.45 at the skin) x (1 - 0.4 ease(age))
    (his edge transparency). Blended, as light with nothing behind it."""
    m = _new(name, 'STORM')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.35, gamma=1.3, fade=0.55, rough=1.0)
    k = c['knobs']
    gm = t.node('ShaderNodeGamma', (-300, 640))                    # the peak colour lifted toward a warm white
    t.link(k['MX Hot'], gm.inputs['Color'])
    gm.inputs['Gamma'].default_value = 0.3
    core = gm.outputs[0]
    inner = t.mix_rgb(_smooth(t, c['age'], 0.0, 0.4, (-500, 560)), core, k['MX Hot'], (-100, 600))
    col = t.mix_rgb(_smooth(t, c['age'], 0.4, 1.0, (-500, 460)), inner, k['MX Accent'], (100, 560))
    see = t.math('MULTIPLY_ADD', _smooth(t, c['age'], 0.0, 1.0, (-500, -620)), -0.4, (300, -500))
    see.node.inputs[2].default_value = 1.0
    s = t.math('MULTIPLY', c['strength'], see, (500, -300))
    em = t.node('ShaderNodeEmission', (700, 120))
    t.link(col, em.inputs['Color'])
    t.link(s, em.inputs['Strength'])
    tr = t.node('ShaderNodeBsdfTransparent', (700, -80))
    add = t.node('ShaderNodeAddShader', (900, 0))
    t.link(tr.outputs[0], add.inputs[0])
    t.link(em.outputs[0], add.inputs[1])
    _out(t, add.outputs[0])
    m.surface_render_method = 'BLENDED'
    m.use_transparency_overlap = True
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ AO (Bad Normals)
def ao_crystal(name, palette='TOXIC', glow=4.0):
    """His AO two-tone on the shared drive: Ambient Occlusion (16 samples, only this object) through his ramp - slate
    #3f414b at 0.74 to lilac #eac6fa at 1 - times the age (lilac where the visualizer is new, slate where it is oldest:
    the extrude fractal's first walls, deep in its crevices, which EEVEE's screen-space AO doesn't see) as the base
    colour (Principled, roughness 0.4), so the set's light shows the crevices; the drive's glow on top (accent -> peak
    colour by the value, x mx_glow: the tips with their band)."""
    m = _new(name, 'AO')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.4, fade=0.0, rough=0.4)
    lo = _rgb(t, 'MX Tone Low', '#3f414b', (-700, 900))
    hi = _rgb(t, 'MX Tone High', '#eac6fa', (-700, 760))
    ao = t.node('ShaderNodeAmbientOcclusion', (-900, 640))
    ao.samples = 16
    ao.only_local = True
    ao.inputs['Distance'].default_value = 1.0
    new = _smooth(t, c['age'], 0.95, 0.45, (-700, 520))           # 1 where it is new .. 0 where it is oldest
    f = t.math('MULTIPLY', _smooth(t, ao.outputs['AO'], 0.74, 1.0, (-700, 640)), new, (-550, 600))
    col = t.mix_rgb(f, lo, hi, (-400, 760))
    b = t.node('ShaderNodeBsdfPrincipled', (800, 0))
    t.link(col, b.inputs['Base Color'])
    t.link(c['knobs']['MX Roughness'], b.inputs['Roughness'])
    t.link(c['color'], b.inputs['Emission Color'])
    t.link(c['strength'], b.inputs['Emission Strength'])
    _out(t, b.outputs[0])
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ SHELL (CGMatter)
def shell(name, palette='BLOOD', glow=9.0):
    """His shell_material on the shared drive: Principled, base 'MX Tone Mid' (his (0.5, 0.48, 0.46)), roughness 0.55;
    the emission is the drive (accent -> peak colour by the value, his strength x 9 and base 0.06) x mx_glow, which
    his nested shells store on a thin lip at each rim, so only a line round each rim glows."""
    m = _new(name, 'SHELL')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.06, gamma=1.0, fade=0.0, rough=0.55)
    body = _rgb(t, 'MX Tone Mid', '#bcb8b5', (500, 300))
    b = t.node('ShaderNodeBsdfPrincipled', (800, 0))
    t.link(body, b.inputs['Base Color'])
    t.link(c['knobs']['MX Roughness'], b.inputs['Roughness'])
    t.link(c['color'], b.inputs['Emission Color'])
    t.link(c['strength'], b.inputs['Emission Strength'])
    _out(t, b.outputs[0])
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ PETAL (MTR Animation)
def _noise(t, vec, scale, detail, rough, loc):
    n = t.node('ShaderNodeTexNoise', loc)
    n.noise_dimensions = '3D'
    t.link(vec, n.inputs['Vector'])
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = rough
    return n.outputs['Fac']


def petal(name, palette='BLOOD', glow=3.0):
    """His petal_material on the shared drive, with u across / v along the petal (mx_u, mx_v) for his photo's streaks:
    the accent x 0.7 (his crimson 0.70) streaked with veins (the accent x 0.26) by noise(u x 38, v x 2.2) x a blotch
    noise through his ramp 0.12 -> 0.42; x 0.575 at the base rising to 1 (his radial darkening at 0.425) and darker in
    the last row at the edges (his Darker attribute); Principled (roughness 0.55, IOR 1.5) mixed 0.25 with
    Translucent; mx_leaf: his leaf green (0.02, 0.07, 0.012). The drive glows on top (x mx_glow: the tips)."""
    m = _new(name, 'PETAL')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.6, fade=0.0, rough=0.55)
    k = c['knobs']
    u, v, lf = t.attr('mx_u', (-1500, 900)), t.attr('mx_v', (-1500, 760)), t.attr('mx_leaf', (-1500, 620))
    body = t.mix_rgb(1.0, k['MX Accent'], (0.7, 0.7, 0.7, 1.0), (-900, 1100), 'MULTIPLY')
    vein = t.mix_rgb(1.0, k['MX Accent'], (0.26, 0.26, 0.26, 1.0), (-900, 960), 'MULTIPLY')
    cs = t.node('ShaderNodeCombineXYZ', (-1300, 900))
    t.link(t.math('MULTIPLY', u, 38.0, (-1400, 960)), cs.inputs['X'])
    t.link(t.math('MULTIPLY', v, 2.2, (-1400, 860)), cs.inputs['Y'])
    cb = t.node('ShaderNodeCombineXYZ', (-1300, 760))
    t.link(u, cb.inputs['X'])
    t.link(v, cb.inputs['Y'])
    f = t.math('MULTIPLY', _noise(t, cs.outputs[0], 2.0, 6.0, 0.7, (-1150, 900)),
               _noise(t, cb.outputs[0], 3.0, 3.0, 0.5, (-1150, 760)), (-950, 820))
    col = t.mix_rgb(_smooth(t, f, 0.12, 0.42, (-800, 820)), vein, body, (-650, 1000))
    base = t.math('MULTIPLY_ADD', _smooth(t, v, 0.0, 0.45, (-800, 640)), 0.425, (-650, 640))
    base.node.inputs[2].default_value = 0.575
    across = t.math('MULTIPLY_ADD', u, 2.0, (-1000, 520))            # -1 .. 1 across the petal
    across.node.inputs[2].default_value = -1.0
    edge = t.math('MAXIMUM', t.math('ABSOLUTE', across, None, (-900, 520)), v, (-800, 520))
    dark = t.math('MULTIPLY', base, _smooth(t, edge, 1.0, 0.9, (-650, 520)), (-500, 600))
    col = t.mix_rgb(dark, (0.0, 0.0, 0.0, 1.0), col, (-400, 900))
    col = t.mix_rgb(lf, col, (0.02, 0.07, 0.012, 1.0), (-250, 900))
    b = t.node('ShaderNodeBsdfPrincipled', (800, 100))
    t.link(col, b.inputs['Base Color'])
    t.link(k['MX Roughness'], b.inputs['Roughness'])
    b.inputs['IOR'].default_value = 1.5
    t.link(c['color'], b.inputs['Emission Color'])
    t.link(c['strength'], b.inputs['Emission Strength'])
    tl = t.node('ShaderNodeBsdfTranslucent', (800, -200))
    t.link(col, tl.inputs['Color'])
    mx = t.node('ShaderNodeMixShader', (1000, 0))
    mx.inputs['Fac'].default_value = 0.25
    t.link(b.outputs[0], mx.inputs[1])
    t.link(tl.outputs[0], mx.inputs[2])
    _out(t, mx.outputs[0], (1200, 0))
    m['mx_palette'] = palette
    return m


NEW_KINDS = [('STORM', 'Storm Glow', storm, 'Bad Normals: glowing threads with nothing behind them, white-hot where '
                                           'they are new and the accent where they are oldest, piling up into a glow'),
             ('AO', 'AO Crystal', ao_crystal, 'Bad Normals: slate in the crevices, lilac at the tips (ambient '
                                              'occlusion), lit by the set; the loud parts glow'),
             ('SHELL', 'Clay Shell', shell, 'CGMatter: matte clay that catches the light it holds and throws hard '
                                            'shadows; only the rims glow'),
             ('PETAL', 'Petal', petal, 'MTR Animation: crimson petals streaked with veins, a little translucent, the '
                                       'tips glowing')]
for _k, _lab, _fn, _desc in NEW_KINDS:
    surfaces.BUILDERS[_k] = _fn
    if not any(k == _k for k, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab
