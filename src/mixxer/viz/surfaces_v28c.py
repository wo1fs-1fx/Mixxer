"""v28 surfaces (part c), registered with surfaces.py (its KINDS, LABEL and BUILDERS: the Surface menu, make() and
swap() find them like the others):

  PLASMA  Ducky 3D's glass plasma orb (rtPzXrZ23k0) on geometry: the tendrils' light by where they are between the
          electrode and the glass (mx_u), his ramp - hot pink-white at the core ('MX Hot') > pink > violet ('MX
          Accent') > cyan at the glass ('MX Rim'), the wisps (mx_alt) violet to cyan; the parts a visualizer marks
          (mx_part) are the clear thin glass (1: see-through, a sharp Fresnel reflection and a faint cool rim with a
          cyan fringe, 'MX Edge'), the white-hot electrode (2), the machined collar (3: dark metal, fine lathe rings)
          and its glowing line (4, in the accent)
"""
from . import surfaces
from .materials import lin
from .surfaces import _T, _core, _facing, _new, _out, _rgb, _value


def _sock(n, ident):
    return next(x for x in n.inputs if x.identifier == ident)


def _band(t, x, a, b, loc):
    """0 below a, 1 above b, smooth between."""
    mr = t.node('ShaderNodeMapRange', loc, interpolation_type='SMOOTHSTEP', clamp=True)
    t.link(x, mr.inputs['Value'])
    mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = a, b
    return mr.outputs['Result']


def _cmp(t, x, v, loc):
    """1 where x is v (a part number)."""
    n = t.node('ShaderNodeMath', loc, operation='COMPARE')
    t.link(x, n.inputs[0])
    n.inputs[1].default_value = float(v)
    n.inputs[2].default_value = 0.25
    return n.outputs[0]


def _mix_shader(t, fac, a, b, loc):
    m = t.node('ShaderNodeMixShader', loc)
    t.link(fac, m.inputs['Fac'])
    t.link(a, m.inputs[1])
    t.link(b, m.inputs[2])
    return m.outputs[0]


def _emission(t, col, strength, loc):
    em = t.node('ShaderNodeEmission', loc)
    if isinstance(col, tuple):
        em.inputs['Color'].default_value = col
    else:
        t.link(col, em.inputs['Color'])
    t.link(strength, em.inputs['Strength'])
    return em.outputs[0]


# ------------------------------------------------------------------------------------ PLASMA (Ducky 3D)
def plasma(name, palette='TOXIC', glow=2.0):
    """The tendrils: Emission, colour = his radius ramp on mx_u ((0.1 #ffd2f2) (0.24 #ff38c8) (0.55 #7a2cff) (0.9
    #2aa8ff), the ends as the knobs), strength the shared drive. The glass: Mix(Transparent, Glossy 0.03) by a Fresnel
    of 1.45, plus Layer Weight Facing (0.35)^3 x 'MX Edge' in a cool white turning 'MX Rim' at the very edge. The
    collar: Metallic 1, #121316, roughness 'MX Roughness' broken by fine Wave rings (machined). Dithered, so the glass
    stays see-through and the tendrils show inside it."""
    m = _new(name, 'PLASMA')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.5, gamma=1.0, fade=0.0, rough=0.26)
    k = c['knobs']
    rim_c = _rgb(t, 'MX Rim', '#2aa8ff', (-700, 900))
    edge = _value(t, 'MX Edge', 0.5, (-400, -700))
    u = t.attr('mx_u', (-1100, 700))
    part = t.attr('mx_part', (-1100, -900))
    alt = t.attr('mx_alt', (-1100, 1000))
    pink = lin('#ff38c8') + (1.0,)
    col = t.mix_rgb(_band(t, u, 0.06, 0.22, (-900, 760)), k['MX Hot'], pink, (-700, 640))
    col = t.mix_rgb(_band(t, u, 0.2, 0.55, (-900, 600)), col, k['MX Accent'], (-500, 640))
    col = t.mix_rgb(_band(t, u, 0.55, 0.92, (-900, 440)), col, rim_c, (-300, 640))
    wisp = t.mix_rgb(_band(t, u, 0.25, 0.95, (-700, 1000)), k['MX Accent'], rim_c, (-300, 900))
    col = t.mix_rgb(alt, col, wisp, (-100, 760))
    s = c['strength']
    tend = _emission(t, col, s, (200, 600))
    core = _emission(t, k['MX Hot'], s, (200, 400))
    line = _emission(t, k['MX Accent'], s, (200, 250))
    # the glass: see-through, a sharp reflection at grazing angles and a faint rim
    fr = t.node('ShaderNodeFresnel', (-200, -500))
    fr.inputs['IOR'].default_value = 1.45
    tr = t.node('ShaderNodeBsdfTransparent', (-200, -650))
    gs = t.node('ShaderNodeBsdfGlossy', (-200, -800))
    gs.inputs['Roughness'].default_value = 0.03
    gs.inputs['Color'].default_value = lin('#eef2ff') + (1.0,)
    glass = _mix_shader(t, fr.outputs['Fac'], tr.outputs[0], gs.outputs[0], (100, -600))
    facing = _facing(t, 0.35, (-600, -1000))
    rim = t.math('POWER', facing, 3.0, (-400, -1000))
    rim_col = t.mix_rgb(t.math('POWER', facing, 12.0, (-400, -1150)), lin('#dfe8ff') + (1.0,), rim_c, (-200, -1100))
    rim_s = t.math('MULTIPLY', t.math('MULTIPLY', rim, edge, (-200, -1000)), k['MX Glow'], (0, -1000))
    add = t.node('ShaderNodeAddShader', (300, -700))
    t.link(glass, add.inputs[0])
    t.link(_emission(t, rim_col, rim_s, (100, -950)), add.inputs[1])
    # the collar: dark machined metal
    tc = t.node('ShaderNodeTexCoord', (-900, -1400))
    wv = t.node('ShaderNodeTexWave', (-700, -1400), wave_type='RINGS', rings_direction='SPHERICAL')
    wv.inputs['Scale'].default_value = 60.0
    wv.inputs['Distortion'].default_value = 0.6
    t.link(tc.outputs['Object'], wv.inputs['Vector'])
    rough = t.math('MULTIPLY_ADD', wv.outputs['Fac'], 0.12, (-500, -1400))
    t.link(k['MX Roughness'], rough.node.inputs[2])
    metal = t.node('ShaderNodeBsdfPrincipled', (-200, -1300))
    metal.inputs['Base Color'].default_value = lin('#121316') + (1.0,)
    metal.inputs['Metallic'].default_value = 1.0
    t.link(rough, metal.inputs['Roughness'])
    sh = _mix_shader(t, _cmp(t, part, 2, (100, 200)), tend, core, (450, 450))
    sh = _mix_shader(t, _cmp(t, part, 4, (100, 50)), sh, line, (600, 300))
    sh = _mix_shader(t, _cmp(t, part, 3, (100, -1200)), sh, metal.outputs[0], (750, 0))
    sh = _mix_shader(t, _cmp(t, part, 1, (100, -400)), sh, add.outputs[0], (900, -100))
    _out(t, sh, (1100, 0))
    m.surface_render_method = 'DITHERED'
    try:
        m.use_transparent_shadow = True
    except AttributeError:
        pass
    m['mx_palette'] = palette
    return m


def orb_glass(name, palette='TOXIC', glow=2.0):
    """The Plasma Orb's glass as a layer of its own: Mix(Transparent, Glossy 0.03) by a Fresnel of 1.45, plus Layer
    Weight Facing (0.35)^3 x 'MX Edge' in a cool white turning 'MX Rim' at the very edge; Blended (like the Veil), so
    the thin glass is smooth, see-through and only its reflections and rim show."""
    m = _new(name, 'ORBGLASS')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.5, gamma=1.0, fade=0.0, rough=0.03)
    k = c['knobs']
    rim_c = _rgb(t, 'MX Rim', '#2aa8ff', (-700, 900))
    edge = _value(t, 'MX Edge', 0.5, (-400, -700))
    fr = t.node('ShaderNodeFresnel', (-200, -500))
    fr.inputs['IOR'].default_value = 1.45
    tr = t.node('ShaderNodeBsdfTransparent', (-200, -650))
    gs = t.node('ShaderNodeBsdfGlossy', (-200, -800))
    t.link(k['MX Roughness'], gs.inputs['Roughness'])
    gs.inputs['Color'].default_value = lin('#eef2ff') + (1.0,)
    glass = _mix_shader(t, fr.outputs['Fac'], tr.outputs[0], gs.outputs[0], (100, -600))
    facing = _facing(t, 0.35, (-600, -1000))
    rim = t.math('POWER', facing, 3.0, (-400, -1000))
    rim_col = t.mix_rgb(t.math('POWER', facing, 12.0, (-400, -1150)), lin('#dfe8ff') + (1.0,), rim_c, (-200, -1100))
    rim_s = t.math('MULTIPLY', t.math('MULTIPLY', rim, edge, (-200, -1000)), k['MX Glow'], (0, -1000))
    rim_s = t.math('MULTIPLY', rim_s, t.attr('mx_glow', (-200, -1250)), (150, -1000))
    add = t.node('ShaderNodeAddShader', (300, -700))
    t.link(glass, add.inputs[0])
    t.link(_emission(t, rim_col, rim_s, (100, -950)), add.inputs[1])
    _out(t, add.outputs[0], (600, -700))
    m.surface_render_method = 'BLENDED'
    m.use_transparency_overlap = True
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ COREBLOOM (Ducky 3D)
def core_bloom(name, palette='TOXIC', glow=1.0):
    """His core bloom (_v9u_core_bloom). The tubes (mx_part 0): his darkened metal (Metallic 1, #1c1d22, roughness
    0.18..0.32 by a noise of scale 9), their roots glowing in the accent by the shared drive (the visualizer puts the
    root falloff and the band in mx_glow). The core (2): his plasma - a Noise 4D on mx_q (where on the core, warped
    toward a detailed noise by 0.8) with W = mx_w (the churn clock), x 0.55, minus Layer Weight Facing (0.4) x 0.5,
    + 0.4, through #16022e > 'MX Accent' > #d79bff > 'MX Hot': brighter where it faces the camera. The core lets
    the shadows through (Is Shadow Ray: transparent), so a light inside it reaches the haze and the tubes cut the
    rays."""
    m = _new(name, 'COREBLOOM')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=1.0, gamma=1.0, fade=0.0, rough=0.25)
    k = c['knobs']
    part = t.attr('mx_part', (-1100, -900))
    # the tubes
    tc = t.node('ShaderNodeTexCoord', (-1100, -1300))
    nz = t.node('ShaderNodeTexNoise', (-900, -1300))
    nz.inputs['Scale'].default_value = 9.0
    nz.inputs['Detail'].default_value = 6.0
    nz.inputs['Roughness'].default_value = 0.6
    t.link(tc.outputs['Object'], nz.inputs['Vector'])
    rg = t.node('ShaderNodeMapRange', (-700, -1300), clamp=True)
    t.link(nz.outputs['Fac'], rg.inputs['Value'])
    rg.inputs['From Min'].default_value, rg.inputs['From Max'].default_value = 0.35, 0.7
    rg.inputs['To Min'].default_value, rg.inputs['To Max'].default_value = 0.18, 0.32
    metal = t.node('ShaderNodeBsdfPrincipled', (-300, -1100))
    metal.inputs['Base Color'].default_value = lin('#1c1d22') + (1.0,)
    metal.inputs['Metallic'].default_value = 1.0
    t.link(rg.outputs['Result'], metal.inputs['Roughness'])
    t.link(k['MX Accent'], metal.inputs['Emission Color'])
    t.link(c['strength'], metal.inputs['Emission Strength'])
    # the core
    q = t.node('ShaderNodeAttribute', (-1300, 500))
    q.attribute_type, q.attribute_name = 'GEOMETRY', 'mx_q'
    w = t.attr('mx_w', (-1300, 300))
    warp = t.node('ShaderNodeTexNoise', (-1100, 600))
    warp.inputs['Scale'].default_value = 1.5
    warp.inputs['Detail'].default_value = 8.0
    warp.inputs['Roughness'].default_value = 0.6
    t.link(q.outputs['Vector'], warp.inputs['Vector'])
    mv = t.node('ShaderNodeMix', (-900, 600), data_type='VECTOR')
    mv.inputs['Factor'].default_value = 0.8
    t.link(warp.outputs['Color'], _sock(mv, 'A_Vector'))
    t.link(q.outputs['Vector'], _sock(mv, 'B_Vector'))
    pl = t.node('ShaderNodeTexNoise', (-700, 600), noise_dimensions='4D')
    pl.inputs['Scale'].default_value = 1.2
    pl.inputs['Detail'].default_value = 4.0
    pl.inputs['Roughness'].default_value = 0.55
    t.link(next(x for x in mv.outputs if x.identifier == 'Result_Vector'), pl.inputs['Vector'])
    t.link(w, pl.inputs['W'])
    f0 = t.math('MULTIPLY_ADD', pl.outputs['Fac'], 0.55, (-500, 600))
    f0.node.inputs[2].default_value = 0.4                      # noise x 0.55 + 0.4 ...
    f = t.math('MULTIPLY_ADD', _facing(t, 0.4, (-700, 400)), -0.5, (-350, 500))
    t.link(f0, f.node.inputs[2])                                # ... - facing x 0.5
    col =t.mix_rgb(_band(t, f, 0.0, 0.3, (-200, 800)), lin('#16022e') + (1.0,), k['MX Accent'], (0, 700))
    col = t.mix_rgb(_band(t, f, 0.3, 0.55, (-200, 650)), col, lin('#d79bff') + (1.0,), (150, 700))
    col = t.mix_rgb(_band(t, f, 0.55, 0.75, (-200, 500)), col, k['MX Hot'], (300, 700))
    gl = t.attr('mx_glow', (100, 400))
    core = _emission(t, col, t.math('MULTIPLY', gl, k['MX Glow'], (300, 400)), (500, 600))
    lp = t.node('ShaderNodeLightPath', (300, 200))
    clear = t.node('ShaderNodeBsdfTransparent', (500, 250))
    core = _mix_shader(t, lp.outputs['Is Shadow Ray'], core, clear.outputs[0], (700, 500))
    sh = _mix_shader(t, _cmp(t, part, 2, (500, -300)), metal.outputs[0], core, (900, 0))
    _out(t, sh, (1100, 0))
    m.surface_render_method = 'DITHERED'
    # (v28: no see-through shadows - with a light inside the bloom they made every tube's shadow evaluate this whole
    # material, about 10 s a frame on the Mac; the Look puts the core on a layer that casts no shadow instead. The
    # shadow-ray branch above still lets Cycles' shadow rays through the core.) New materials have them on.
    try:
        m.use_transparent_shadow = False
    except AttributeError:
        pass
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ registry
for _k, _fn, _lab, _desc in (
        ('PLASMA', plasma, 'Plasma Orb', 'Ducky 3D: plasma tendrils hot pink-white at the core, violet, cyan at the '
                                         'glass; parts marked as glass, electrode and collar are clear glass, a '
                                         'white-hot electrode and machined dark metal'),
        ('COREBLOOM', core_bloom, 'Core Bloom', 'Ducky 3D: darkened metal tubes with glowing roots round a churning '
                                                'plasma core, brighter where it faces you; the core lets a light '
                                                'inside it through'),
        ('ORBGLASS', orb_glass, 'Orb Glass', 'Ducky 3D: thin clear glass - see-through, a sharp reflection at the '
                                             'edges and a faint rim with a cyan fringe (blended)')):
    surfaces.BUILDERS[_k] = _fn
    if not any(k == _k for k, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab
for _nm, _lab in (('MX Rim', 'Rim'),):
    if not any(n == _nm for n, _l in surfaces.EXTRA_COLORS):
        surfaces.EXTRA_COLORS.append((_nm, _lab))
