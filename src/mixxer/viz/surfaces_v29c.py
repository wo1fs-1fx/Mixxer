"""v29 surfaces (part c), registered with surfaces.py (its KINDS, LABEL and BUILDERS: the Surface menu, make() and
swap() find them like the others). Lit from within: the structure is dark and takes the light inside it; only the
few parts the visualizer lights (mx_glow) and the core (mx_part 2) glow. None has see-through shadows (with a light
inside a piece they cost seconds a frame): the Looks put the core on a layer of its own that casts none.

  DATABLOOM  Ducky 3D's data tubes (_v9u_data_tubes): the tubes his darkened metal ('MX Metal', Metallic 1, a
             roughness 0.2..0.34 broken by a noise), the glass fibres (mx_part 1) smoked glass ('MX Glass': glossy,
             dark until the data passes) lit by their mx_glow in his glow blue ('MX Accent') turning white-hot
             ('MX Hot') where a pulse is strongest; the core (2) a plasma churning deep blue > accent > hot
  MENGER     CGMatter's sponge stone (his concrete_material): dark weathered stone ('MX Stone'), its tone wandering
             with a noise, rain streaks down its own axis, a fine bump, roughness 0.8, on the sponge's rest position
             (mx_rest: it never swims as it turns); the few glowing cells (mx_glow) in the accent; the core white-hot
  GYROID     CGMatter's equation core material: rough dark ceramic ('MX Stone', roughness 0.55) glowing from the
             inside out by its mx_glow (the heat) in his ember ('MX Accent'), 'MX Hot' where hottest; the core a
             white-hot ember plasma
"""
from . import surfaces
from .materials import lin
from .surfaces import _T, _core, _facing, _new, _out, _rgb
from .surfaces_v28c import _band, _cmp, _emission, _mix_shader, _sock


def _finish(m, palette):
    m.surface_render_method = 'DITHERED'
    try:
        m.use_transparent_shadow = False
    except AttributeError:
        pass
    m['mx_palette'] = palette
    return m


def _plasma(t, k, deep, mid, loc=(-1300, 500)):
    """Core Bloom's plasma on the core: a Noise 4D on mx_q (warped toward a detailed noise by 0.8) with W = mx_w,
    x 0.55 + 0.4 - Layer Weight Facing (0.4) x 0.5, through deep > 'MX Accent' > mid > 'MX Hot'; strength mx_glow x
    'MX Glow' (brighter where it faces you)."""
    x, y = loc
    q = t.node('ShaderNodeAttribute', (x, y))
    q.attribute_type, q.attribute_name = 'GEOMETRY', 'mx_q'
    w = t.attr('mx_w', (x, y - 200))
    warp = t.node('ShaderNodeTexNoise', (x + 200, y + 100))
    warp.inputs['Scale'].default_value = 1.5
    warp.inputs['Detail'].default_value = 8.0
    warp.inputs['Roughness'].default_value = 0.6
    t.link(q.outputs['Vector'], warp.inputs['Vector'])
    mv = t.node('ShaderNodeMix', (x + 400, y + 100), data_type='VECTOR')
    mv.inputs['Factor'].default_value = 0.8
    t.link(warp.outputs['Color'], _sock(mv, 'A_Vector'))
    t.link(q.outputs['Vector'], _sock(mv, 'B_Vector'))
    pl = t.node('ShaderNodeTexNoise', (x + 600, y + 100), noise_dimensions='4D')
    pl.inputs['Scale'].default_value = 1.2
    pl.inputs['Detail'].default_value = 4.0
    pl.inputs['Roughness'].default_value = 0.55
    t.link(next(s for s in mv.outputs if s.identifier == 'Result_Vector'), pl.inputs['Vector'])
    t.link(w, pl.inputs['W'])
    f0 = t.math('MULTIPLY_ADD', pl.outputs['Fac'], 0.55, (x + 800, y + 100))
    f0.node.inputs[2].default_value = 0.4
    f = t.math('MULTIPLY_ADD', _facing(t, 0.4, (x + 600, y - 100)), -0.5, (x + 950, y))
    t.link(f0, f.node.inputs[2])
    col = t.mix_rgb(_band(t, f, 0.0, 0.3, (x + 1100, y + 300)), lin(deep) + (1.0,), k['MX Accent'], (x + 1300, y + 200))
    col = t.mix_rgb(_band(t, f, 0.3, 0.55, (x + 1100, y + 150)), col, lin(mid) + (1.0,), (x + 1450, y + 200))
    col = t.mix_rgb(_band(t, f, 0.55, 0.75, (x + 1100, y)), col, k['MX Hot'], (x + 1600, y + 200))
    gl = t.attr('mx_glow', (x + 1400, y - 100))
    return _emission(t, col, t.math('MULTIPLY', gl, k['MX Glow'], (x + 1600, y - 100)), (x + 1800, y + 100))


def _lit(t, k, glow, lo, hi, loc):
    """The glow colour: 'MX Accent', turning 'MX Hot' as mx_glow goes from lo to hi."""
    x, y = loc
    return t.mix_rgb(_band(t, glow, lo, hi, (x, y)), k['MX Accent'], k['MX Hot'], (x + 200, y))


# ------------------------------------------------------------------------------------ DATABLOOM (Ducky 3D)
def data_bloom(name, palette='STEEL', glow=1.0):
    """His data tubes: the tubes (mx_part 0) Metallic 1, 'MX Metal' (#2b2d33), roughness 0.2..0.34 by a Noise of
    scale 9 (his _t9u_dark_metal, made darker so the light lives in the haze); the fibres (1) smoked glass ('MX
    Glass' #0e141c, roughness 0.08: dark until a pulse passes), Emission = mx_glow x 'MX Glow' in 'MX Accent' (his
    #3fa6ff) turning 'MX Hot' from 1.5 to 5 (the heads of the pulses white-hot); the core (2) Core Bloom's plasma in
    deep blue > accent > ice > hot."""
    m = _new(name, 'DATABLOOM')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=1.0, gamma=1.0, fade=0.0, rough=0.08)
    k = c['knobs']
    part = t.attr('mx_part', (-1100, -900))
    gl = t.math('MAXIMUM', t.attr('mx_glow', (-1300, -1100)), 0.0, (-1100, -1100))   # (the sweep's curve overshoots)
    metal_c = _rgb(t, 'MX Metal', '#2b2d33', (-700, -1500))
    glass_c = _rgb(t, 'MX Glass', '#0e141c', (-700, -700))
    tc = t.node('ShaderNodeTexCoord', (-1300, -1300))
    nz = t.node('ShaderNodeTexNoise', (-1100, -1300))
    nz.inputs['Scale'].default_value = 9.0
    nz.inputs['Detail'].default_value = 6.0
    nz.inputs['Roughness'].default_value = 0.6
    t.link(tc.outputs['Object'], nz.inputs['Vector'])
    rg = t.node('ShaderNodeMapRange', (-900, -1300), clamp=True)
    t.link(nz.outputs['Fac'], rg.inputs['Value'])
    rg.inputs['From Min'].default_value, rg.inputs['From Max'].default_value = 0.35, 0.7
    rg.inputs['To Min'].default_value, rg.inputs['To Max'].default_value = 0.2, 0.34
    metal = t.node('ShaderNodeBsdfPrincipled', (-300, -1300))
    t.link(metal_c, metal.inputs['Base Color'])
    metal.inputs['Metallic'].default_value = 1.0
    t.link(rg.outputs['Result'], metal.inputs['Roughness'])
    fibre = t.node('ShaderNodeBsdfPrincipled', (-300, -700))
    t.link(glass_c, fibre.inputs['Base Color'])
    t.link(k['MX Roughness'], fibre.inputs['Roughness'])
    fibre.inputs['IOR'].default_value = 1.45
    t.link(_lit(t, k, gl, 1.5, 5.0, (-700, -900)), fibre.inputs['Emission Color'])
    t.link(t.math('MULTIPLY', gl, k['MX Glow'], (-500, -1000)), fibre.inputs['Emission Strength'])
    core = _plasma(t, k, '#020a1e', '#b8e6ff')
    sh = _mix_shader(t, _cmp(t, part, 1, (100, -800)), metal.outputs[0], fibre.outputs[0], (300, -900))
    sh = _mix_shader(t, _cmp(t, part, 2, (100, 0)), sh, core, (600, 0))
    _out(t, sh, (900, 0))
    return _finish(m, palette)


# ------------------------------------------------------------------------------------ MENGER (CGMatter)
def menger(name, palette='EMBER', glow=1.0):
    """His sponge stone (concrete_material, scaled to a sponge of 1): 'MX Stone' (#4b4945) x a tone of a Noise
    (scale 3.1, detail 10) mapped 0.7..1.2, darkened to 0.45 by rain streaks (a Noise of the position stretched 6, 6,
    0.25: down its own axis), Bump of a fine Noise (strength 0.25), roughness 'MX Roughness' (0.8); all on mx_rest,
    the sponge's own rest position. The glowing cells: Emission mx_glow x 'MX Glow' in 'MX Accent', 'MX Hot' as
    they peak; the core (mx_part 2) a white-hot ember plasma."""
    m = _new(name, 'MENGER')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=1.0, gamma=1.0, fade=0.0, rough=0.8)
    k = c['knobs']
    part = t.attr('mx_part', (-1100, -900))
    gl = t.attr('mx_glow', (-1100, -1100))
    stone_c = _rgb(t, 'MX Stone', '#4b4945', (-900, -1500))
    rest = t.node('ShaderNodeAttribute', (-1700, -1700))
    rest.attribute_type, rest.attribute_name = 'GEOMETRY', 'mx_rest'
    pos = rest.outputs['Vector']
    nz = t.node('ShaderNodeTexNoise', (-1500, -1600))
    nz.inputs['Scale'].default_value = 3.1
    nz.inputs['Detail'].default_value = 10.0
    nz.inputs['Roughness'].default_value = 0.62
    t.link(pos, nz.inputs['Vector'])
    tone = t.node('ShaderNodeMapRange', (-1300, -1600), clamp=True)
    t.link(nz.outputs['Fac'], tone.inputs['Value'])
    tone.inputs['From Min'].default_value, tone.inputs['From Max'].default_value = 0.3, 0.7
    tone.inputs['To Min'].default_value, tone.inputs['To Max'].default_value = 0.7, 1.2
    base = t.mix_rgb(tone.outputs['Result'], (0.0, 0.0, 0.0, 1.0), stone_c, (-1100, -1600))
    st_v = t.node('ShaderNodeVectorMath', (-1500, -1900), operation='MULTIPLY')
    t.link(pos, st_v.inputs[0])
    st_v.inputs[1].default_value = (14.4, 14.4, 0.6)
    st = t.node('ShaderNodeTexNoise', (-1300, -1900))
    st.inputs['Scale'].default_value = 3.0
    st.inputs['Detail'].default_value = 6.0
    t.link(st_v.outputs[0], st.inputs['Vector'])
    streak = _band(t, st.outputs['Fac'], 0.5, 0.7, (-1100, -1900))
    base = t.mix_rgb(t.math('MULTIPLY', streak, 0.5, (-900, -1900)), base,
                     t.mix_rgb(0.55, (0.0, 0.0, 0.0, 1.0), base, (-900, -1750)), (-700, -1700))
    fn = t.node('ShaderNodeTexNoise', (-1300, -2200))
    fn.inputs['Scale'].default_value = 96.0
    fn.inputs['Detail'].default_value = 6.0
    t.link(pos, fn.inputs['Vector'])
    bump = t.node('ShaderNodeBump', (-900, -2200))
    bump.inputs['Strength'].default_value = 0.25
    bump.inputs['Distance'].default_value = 0.02
    t.link(fn.outputs['Fac'], bump.inputs['Height'])
    stone = t.node('ShaderNodeBsdfPrincipled', (-300, -1500))
    t.link(base, stone.inputs['Base Color'])
    t.link(k['MX Roughness'], stone.inputs['Roughness'])
    t.link(bump.outputs['Normal'], stone.inputs['Normal'])
    t.link(_lit(t, k, gl, 2.0, 6.0, (-700, -1100)), stone.inputs['Emission Color'])
    t.link(t.math('MULTIPLY', gl, k['MX Glow'], (-500, -1200)), stone.inputs['Emission Strength'])
    core = _plasma(t, k, '#1a0700', '#ffd29a')
    sh = _mix_shader(t, _cmp(t, part, 2, (100, 0)), stone.outputs[0], core, (600, 0))
    _out(t, sh, (900, 0))
    return _finish(m, palette)


# ------------------------------------------------------------------------------------ GYROID (CGMatter)
def gyroid(name, palette='EMBER', glow=1.0):
    """His equation_core_material: 'MX Stone' (#555250) ceramic, roughness 'MX Roughness' (0.55), Emission = mx_glow
    (the heat the visualizer works out: his smoothstep of the distance to the core, squared, brighter on the hit)
    x 'MX Glow' in 'MX Accent' (his #ffad59) turning 'MX Hot' from 3 to 8; the core (mx_part 2) a white-hot ember
    plasma."""
    m = _new(name, 'GYROID')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=1.0, gamma=1.0, fade=0.0, rough=0.55)
    k = c['knobs']
    part = t.attr('mx_part', (-1100, -900))
    gl = t.attr('mx_glow', (-1100, -1100))
    stone_c = _rgb(t, 'MX Stone', '#555250', (-700, -1500))
    cer = t.node('ShaderNodeBsdfPrincipled', (-300, -1300))
    t.link(stone_c, cer.inputs['Base Color'])
    t.link(k['MX Roughness'], cer.inputs['Roughness'])
    t.link(_lit(t, k, gl, 3.0, 8.0, (-700, -1100)), cer.inputs['Emission Color'])
    t.link(t.math('MULTIPLY', gl, k['MX Glow'], (-500, -1200)), cer.inputs['Emission Strength'])
    core = _plasma(t, k, '#1a0500', '#ffc27a')
    sh = _mix_shader(t, _cmp(t, part, 2, (100, 0)), cer.outputs[0], core, (600, 0))
    _out(t, sh, (900, 0))
    return _finish(m, palette)


# ------------------------------------------------------------------------------------ registry
for _k, _fn, _lab, _desc in (
        ('DATABLOOM', data_bloom, 'Data Bloom', 'Ducky 3D: darkened metal tubes and smoked-glass fibres, dark until '
                                                'the data the visualizer sends along them lights them blue to '
                                                'white-hot; a part marked as the core is a churning plasma'),
        ('MENGER', menger, 'Sponge Stone', 'CGMatter: dark weathered stone with rain streaks, a few cells glowing in '
                                           'the accent; a part marked as the core is white-hot'),
        ('GYROID', gyroid, 'Hot Ceramic', 'CGMatter: rough dark ceramic glowing ember from the inside out where the '
                                          'visualizer heats it; a part marked as the core is white-hot')):
    surfaces.BUILDERS[_k] = _fn
    if not any(k == _k for k, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab
for _nm, _lab in (('MX Stone', 'Stone'), ('MX Glass', 'Glass')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_COLORS):
        surfaces.EXTRA_COLORS.append((_nm, _lab))
