"""v27 surfaces (part b), registered with surfaces.py (its KINDS, LABEL and BUILDERS: the Surface menu, make() and
swap() find them like the others):

  FILAMENT  Iago Mota's particle shading: hair-fine light coloured by its age (mx_age) - the youngest dim, a hot
            accent early, then the accent, a cool fade at the end ('MX Fade') - hotter where it is loud or fast
            (mx_val), a few specks in a colour of their own ('MX Speck', mx_alt); added to a fully transparent surface
            (blended like the Veil), so it builds up where the strands crowd and the set shows through
  CRATER    Iago Mota's dark cratered orb: the part a visualizer marks as the orb (mx_orb) is near-black rough stone
            pitted with noise craters, its rim glowing in the accent ('MX Edge'); the rest glows like the shared
            drive on black, the sparks (mx_alt) in 'MX Speck'
"""
from . import surfaces
from .surfaces import _T, _core, _new, _out, _rgb, _value


def _band(t, x, a, b, loc):
    """0 below a, 1 above b, smooth between."""
    mr = t.node('ShaderNodeMapRange', loc, interpolation_type='SMOOTHSTEP', clamp=True)
    t.link(x, mr.inputs['Value'])
    mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = a, b
    return mr.outputs['Result']


def _grey(v):
    return (v, v, v, 1.0)


# ------------------------------------------------------------------------------------ FILAMENT (Iago Mota)
def filament(name, palette='STEEL', glow=3.0):
    """Iago's age ramp (his smoke-flow strengths (0, .1) (.12, 1) (.3, 1) (.6, .4) (1, .05)): hot -> accent from 6 to
    40 % of its life, -> 'MX Fade' from 55 % on; the shaped value pulls it toward the hot colour, 'MX Speck' takes
    the specks (and adds 80 % light). Emission + Transparent through an Add Shader, Blended, overlaps drawn."""
    m = _new(name, 'FILAMENT')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.1, gamma=1.3, fade=0.0, rough=1.0)
    k = c['knobs']
    fade_c = _rgb(t, 'MX Fade', '#2c1d78', (-700, 760))
    speck = _rgb(t, 'MX Speck', '#ff8a2a', (-700, 900))
    alt = t.attr('mx_alt', (-900, 1000))
    age = c['age']
    col = t.mix_rgb(_band(t, age, 0.06, 0.4, (-500, 620)), k['MX Hot'], k['MX Accent'], (-300, 620))
    col = t.mix_rgb(_band(t, age, 0.55, 1.0, (-500, 480)), col, fade_c, (-120, 620))
    col = t.mix_rgb(t.math('MULTIPLY', c['shaped'], 0.35, (-120, 480), clamp=True), col, k['MX Hot'], (60, 620))
    col = t.mix_rgb(alt, col, speck, (240, 620))
    rmp = t.ramp(age, [(0.0, _grey(0.1)), (0.12, _grey(1.0)), (0.3, _grey(1.0)), (0.6, _grey(0.4)),
                       (1.0, _grey(0.05))], (-500, -620))
    boost = t.math('MULTIPLY_ADD', alt, 0.8, (150, -460))           # specks: 1.8 times
    boost.node.inputs[2].default_value = 1.0
    s = t.math('MULTIPLY', t.math('MULTIPLY', c['strength'], rmp.outputs['Color'], (300, -300)), boost, (450, -300))
    em = t.node('ShaderNodeEmission', (600, 120))
    t.link(col, em.inputs['Color'])
    t.link(s, em.inputs['Strength'])
    tr = t.node('ShaderNodeBsdfTransparent', (600, -80))
    add = t.node('ShaderNodeAddShader', (850, 0))
    t.link(tr.outputs[0], add.inputs[0])
    t.link(em.outputs[0], add.inputs[1])
    _out(t, add.outputs[0])
    m.surface_render_method = 'BLENDED'
    m.use_transparency_overlap = True
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ CRATER (Iago Mota)
def crater(name, palette='STEEL', glow=4.0):
    """His mat_core 'dark' on the orb (mx_orb 1): base (0.03, 0.03, 0.035), roughness 0.85 ('MX Roughness'), a bump
    of a noise on the object's coordinates ('MX Pattern' its scale: his 7 on an orb of 0.2), a rim of Layer Weight
    Facing (Blend 0.5) cubed x 'MX Edge' x the drive in the accent. Elsewhere: black, the shared drive's light, the
    sparks in 'MX Speck' at 1.5 times."""
    m = _new(name, 'CRATER')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.3, fade=0.6, rough=0.85)
    k = c['knobs']
    speck = _rgb(t, 'MX Speck', '#ff8a2a', (-700, 900))
    rim_k = _value(t, 'MX Edge', 1.5, (-400, -560))
    scale = _value(t, 'MX Pattern', 3.2, (-1300, -700))
    orb = t.attr('mx_orb', (-900, -800))
    alt = t.attr('mx_alt', (-900, 1000))
    tc = t.node('ShaderNodeTexCoord', (-1300, -900))
    nz = t.node('ShaderNodeTexNoise', (-1100, -850))
    nz.inputs['Detail'].default_value = 4.0
    nz.inputs['Roughness'].default_value = 0.6
    t.link(tc.outputs['Object'], nz.inputs['Vector'])
    t.link(scale, nz.inputs['Scale'])
    bump = t.node('ShaderNodeBump', (-850, -850))
    t.link(t.math('MULTIPLY', orb, 0.6, (-1000, -1000)), bump.inputs['Strength'])
    t.link(nz.outputs['Fac'], bump.inputs['Height'])
    lw = t.node('ShaderNodeLayerWeight', (-850, -1100))
    lw.inputs['Blend'].default_value = 0.5
    rim = t.math('POWER', lw.outputs['Facing'], 3.0, (-650, -1100))
    rim = t.math('MULTIPLY', rim, rim_k, (-500, -1100))
    rim = t.math('MULTIPLY', rim, t.math('ADD', c['shaped'], 0.4, (-500, -1250)), (-350, -1100))
    rim = t.math('MULTIPLY', rim, k['MX Glow'], (-200, -1100))
    rim = t.math('MULTIPLY', rim, t.attr('mx_glow', (-350, -1250)), (-50, -1100))
    line_col = t.mix_rgb(alt, c['color'], speck, (-100, 620))
    col = t.mix_rgb(orb, line_col, k['MX Accent'], (100, 620))
    boost = t.math('MULTIPLY_ADD', alt, 0.5, (200, -460))           # sparks: 1.5 times
    boost.node.inputs[2].default_value = 1.0
    line_s = t.math('MULTIPLY', c['strength'], boost, (350, -300))
    mix_s = t.node('ShaderNodeMix', (550, -300), data_type='FLOAT', clamp_factor=True)
    t.link(orb, next(x for x in mix_s.inputs if x.identifier == 'Factor_Float'))
    t.link(line_s, next(x for x in mix_s.inputs if x.identifier == 'A_Float'))
    t.link(rim, next(x for x in mix_s.inputs if x.identifier == 'B_Float'))
    base = t.mix_rgb(orb, (0.0, 0.0, 0.0, 1.0), (0.03, 0.03, 0.035, 1.0), (300, 300))
    b = t.node('ShaderNodeBsdfPrincipled', (800, 0))
    t.link(base, b.inputs['Base Color'])
    t.link(k['MX Roughness'], b.inputs['Roughness'])
    t.link(bump.outputs['Normal'], b.inputs['Normal'])
    t.link(col, b.inputs['Emission Color'])
    t.link(next(x for x in mix_s.outputs if x.identifier == 'Result_Float'), b.inputs['Emission Strength'])
    _out(t, b.outputs[0])
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ registry
for _k, _fn, _lab, _desc in (
        ('FILAMENT', filament, 'Filaments', 'Iago Mota: hair-fine light coloured by its age - the youngest dim, a hot '
                                            'accent early, a cool fade at the end - and a few specks in their own '
                                            'colour; the set shows through'),
        ('CRATER', crater, 'Cratered Orb', 'Iago Mota: glowing lines on black, sparks in their own colour; a part '
                                           'marked as the orb is dark cratered stone with a glowing rim')):
    surfaces.BUILDERS[_k] = _fn
    if not any(k == _k for k, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab
for _nm, _lab in (('MX Fade', 'Fade'), ('MX Speck', 'Specks')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_COLORS):
        surfaces.EXTRA_COLORS.append((_nm, _lab))
