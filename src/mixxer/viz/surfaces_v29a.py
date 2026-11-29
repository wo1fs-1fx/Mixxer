"""v29 surfaces (part a), registered with surfaces.py (its KINDS, LABEL and BUILDERS: the Surface menu, make() and
swap() find them like the others):

  LATTICE    Ducky 3D's lattice tunnel: his dark glossy metal (darkened: "darken the metal, not the glow") lit only
             where the visualizer stores light - the glowing wire in the accent (his orange), white-hot where a jolt
             is brightest
  STREAKS    Ducky 3D's streak tunnel, each part by mx_part: the wall (0) dark metal whose emission is his streaks (a
             4D Chebychev Voronoi stretched along the tube, wrapped so it repeats every tile, on the wall's own
             coordinates mx_uvw), each streak blue, white-hot or orange by the shares and lit by the light the
             visualizer stores; the ribs and lattice (1) his noise-roughness tube metal that mirrors them; the disc (2)
             the accent
  HYPERSPACE Ducky 3D's light-speed streaks: pure light in the accent (his blue), the ones the visualizer marks white
             (mx_alt) in the hot colour; the vanishing point's glow (mx_part 1) accent to hot by its value
"""
from . import surfaces
from .materials import lin
from .surfaces import _T, _core, _new, _out, _rgb, _value


def _sock(n, ident):
    return next(x for x in n.inputs if x.identifier == ident)


def _cmp(t, x, v, loc):
    """1 where x is v (a part number)."""
    n = t.node('ShaderNodeMath', loc, operation='COMPARE')
    t.link(x, n.inputs[0])
    n.inputs[1].default_value = float(v)
    n.inputs[2].default_value = 0.25
    return n.outputs[0]


def _less(t, a, b, loc):
    """1 where a < b."""
    n = t.node('ShaderNodeMath', loc, operation='LESS_THAN')
    t.link(a, n.inputs[0])
    t.link(b, n.inputs[1])
    return n.outputs[0]


def _mix_shader(t, fac, a, b, loc):
    m = t.node('ShaderNodeMixShader', loc)
    t.link(fac, m.inputs['Fac'])
    t.link(a, m.inputs[1])
    t.link(b, m.inputs[2])
    return m.outputs[0]


def _rough_noise(t, rough, spread, scale, loc):
    """Roughness broken by a fine noise on the object's coordinates: rough +- spread."""
    x, y = loc
    tc = t.node('ShaderNodeTexCoord', (x - 600, y))
    nz = t.node('ShaderNodeTexNoise', (x - 400, y))
    nz.inputs['Scale'].default_value = scale
    nz.inputs['Detail'].default_value = 6.0
    nz.inputs['Roughness'].default_value = 0.6
    t.link(tc.outputs['Object'], nz.inputs['Vector'])
    mr = t.node('ShaderNodeMapRange', (x - 200, y), clamp=True)
    t.link(nz.outputs['Fac'], mr.inputs['Value'])
    mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = 0.35, 0.7
    mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = -spread, spread
    add = t.math('ADD', mr.outputs['Result'], rough, (x, y))
    return add


def _opaque_shadows(m):
    try:
        m.use_transparent_shadow = False        # (v28's lesson: new materials have them on, and they cost)
    except AttributeError:
        pass


# ------------------------------------------------------------------------------------ LATTICE (Ducky 3D)
def lattice(name, palette='EMBER', glow=8.0):
    """His lattice tunnel's materials in one Principled BSDF: the metal his DK_LatticeMetal (Metallic 1, Roughness
    0.3, 'MX Roughness') in 'MX Metal' (his #4a4f57), its roughness
    broken a little by a noise (scale 2); the emission the shared drive - the accent (his #ff5a14) running to the hot
    colour where the value is high (a jolt's white-hot head), zero wherever the visualizer stores no light (the bony
    tubes)."""
    m = _new(name, 'LATTICE')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.2, fade=0.0, rough=0.3)
    k = c['knobs']
    metal = _rgb(t, 'MX Metal', '#4a4f57', (-300, 700))
    # (v33: the alien body - 'MX Metallic' down to flesh, 'MX Flesh' its subsurface glow, 'MX Wet' a clear coat)
    metallic = surfaces._value(t, 'MX Metallic', 1.0, (-300, 900))
    flesh = surfaces._value(t, 'MX Flesh', 0.0, (-300, 1000))
    wet = surfaces._value(t, 'MX Wet', 0.0, (-300, 1100))
    b = t.node('ShaderNodeBsdfPrincipled', (400, 200))
    t.link(metal, b.inputs['Base Color'])
    t.link(metallic, b.inputs['Metallic'])
    t.link(flesh, b.inputs['Subsurface Weight'])
    b.inputs['Subsurface Radius'].default_value = (1.0, 0.25, 0.2)
    b.inputs['Subsurface Scale'].default_value = 0.15
    t.link(wet, b.inputs['Coat Weight'])
    b.inputs['Coat Roughness'].default_value = 0.08
    t.link(_rough_noise(t, k['MX Roughness'], 0.08, 2.0, (200, 500)), b.inputs['Roughness'])
    t.link(c['color'], b.inputs['Emission Color'])
    t.link(c['strength'], b.inputs['Emission Strength'])
    _out(t, b.outputs[0], (800, 200))
    _opaque_shadows(m)
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ STREAKS (Ducky 3D)
RHO = 16.0 * 0.007 / 6.283185307            # his Mapping Z 0.007 on a 16 m tile, as a circle: the streaks' length


def streaks(name, palette='STEEL', glow=9.0):
    """His streak tunnel (-Eli_Au3ao8). The wall (mx_part 0): Principled, Metallic 1, Roughness 'MX Roughness' 0.38,
    base #101114; its emission his streaks - a 4D Voronoi (Chebychev, scale 'MX Pattern' 25) of (u, w, RHO cos phi),
    W = RHO sin phi + 0.37, with u, w the wall's own coordinates round the tube (1 at the wall) and phi = 2 pi x its
    length coordinate in tiles (mx_uvw, from the visualizer: flowing with the flight), so the streaks are long, thin,
    hard-edged and repeat every tile. Each cell is a streak: its three randoms (the cell's colour) pick it blue
    ('MX Accent', R under mx_sb), white-hot ('MX Hot', G under mx_sw) or orange ('MX Fire', B under mx_so; white
    first, then orange), lit by mx_lb / mx_lw / mx_lo, x 'MX Glow'. On a visualizer that stores no shares the drive
    lights the wall instead. The ribs and lattice (1): his tube metal ('MX Metal' #3a3c41, Metallic 1, roughness a
    noise of scale 4 through his ramp, 0.03..0.43), mirroring the streaks. The disc (2): the accent x the drive."""
    m = _new(name, 'STREAKS')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.38)
    k = c['knobs']
    fire = _rgb(t, 'MX Fire', '#ff6414', (-700, 900))
    tube_c = _rgb(t, 'MX Metal', '#3a3c41', (-300, -1300))
    scale = _value(t, 'MX Pattern', 25.0, (-1500, 1300))
    part = t.attr('mx_part', (-1100, -900))
    uvw = t.node('ShaderNodeAttribute', (-2100, 1200))
    uvw.attribute_type, uvw.attribute_name = 'GEOMETRY', 'mx_uvw'
    sep = t.node('ShaderNodeSeparateXYZ', (-1900, 1200))
    t.link(uvw.outputs['Vector'], sep.inputs[0])
    phi = t.math('MULTIPLY', sep.outputs['Y'], 6.283185307, (-1700, 1100))
    cz = t.math('MULTIPLY', t.math('COSINE', phi, None, (-1500, 1100)), RHO, (-1300, 1100))
    w = t.math('MULTIPLY_ADD', t.math('SINE', phi, None, (-1500, 950)), RHO, (-1300, 950))
    w.node.inputs[2].default_value = 0.37
    vec = t.node('ShaderNodeCombineXYZ', (-1100, 1200))
    t.link(sep.outputs['X'], vec.inputs['X'])
    t.link(sep.outputs['Z'], vec.inputs['Y'])
    t.link(cz, vec.inputs['Z'])
    vo = t.node('ShaderNodeTexVoronoi', (-900, 1200), voronoi_dimensions='4D', distance='CHEBYCHEV')
    t.link(vec.outputs[0], vo.inputs['Vector'])
    t.link(w, vo.inputs['W'])
    t.link(scale, vo.inputs['Scale'])
    rgb = t.node('ShaderNodeSeparateColor', (-700, 1200))
    t.link(vo.outputs['Color'], rgb.inputs[0])
    sb, sw, so = (t.attr(n, (-900, 900 - 120 * i)) for i, n in enumerate(('mx_sb', 'mx_sw', 'mx_so')))
    lb, lw, lo = (t.attr(n, (-900, 500 - 120 * i)) for i, n in enumerate(('mx_lb', 'mx_lw', 'mx_lo')))
    white = _less(t, rgb.outputs['Green'], sw, (-500, 1000))
    orange = t.math('MULTIPLY', _less(t, rgb.outputs['Blue'], so, (-500, 860)),
                    t.math('SUBTRACT', 1.0, white, (-500, 760)), (-300, 860))
    blue = t.math('MULTIPLY', _less(t, rgb.outputs['Red'], sb, (-500, 640)),
                  t.math('SUBTRACT', t.math('SUBTRACT', 1.0, white, (-500, 540)), orange, (-300, 540)), (-100, 640))
    # each colour x its mask x its light, summed as vectors (the lights pass 1: a colour mix would clamp them)
    em = t.node('ShaderNodeVectorMath', (500, 800), operation='ADD')
    t.link(_scaled(t, blue, lb, k['MX Accent'], (300, 600)), em.inputs[0])
    t.link(_scaled(t, white, lw, k['MX Hot'], (300, 800)), em.inputs[1])
    em2 = t.node('ShaderNodeVectorMath', (700, 800), operation='ADD')
    t.link(em.outputs[0], em2.inputs[0])
    t.link(_scaled(t, orange, lo, fire, (300, 1000)), em2.inputs[1])
    # a visualizer that stores no shares: the drive lights the wall
    shares = t.math('ADD', t.math('ADD', sb, sw, (-300, 300)), so, (-100, 300))
    own = t.math('MINIMUM', t.math('MULTIPLY', shares, 1000.0, (100, 300)), 1.0, (300, 300))
    drive = t.node('ShaderNodeVectorMath', (500, 400), operation='SCALE')
    t.link(c['color'], drive.inputs[0])
    t.link(t.math('MULTIPLY', c['strength'], t.math('SUBTRACT', 1.0, own, (300, 200)), (500, 250)),
           drive.inputs['Scale'])
    tot = t.node('ShaderNodeVectorMath', (900, 700), operation='ADD')
    t.link(em2.outputs[0], tot.inputs[0])
    t.link(drive.outputs[0], tot.inputs[1])
    wall = t.node('ShaderNodeBsdfPrincipled', (1100, 500))
    wall.inputs['Base Color'].default_value = lin('#101114') + (1.0,)
    wall.inputs['Metallic'].default_value = 1.0
    t.link(k['MX Roughness'], wall.inputs['Roughness'])
    t.link(tot.outputs[0], wall.inputs['Emission Color'])
    t.link(t.math('MULTIPLY', k['MX Glow'], own, (900, 400)), wall.inputs['Emission Strength'])
    # the ribs and the lattice: his tube metal (roughness: noise scale 4 through #303030 at 0.45 .. #b0b0b0 at 0.66)
    tc = t.node('ShaderNodeTexCoord', (300, -1100))
    nz = t.node('ShaderNodeTexNoise', (500, -1100))
    nz.inputs['Scale'].default_value = 4.0
    nz.inputs['Detail'].default_value = 6.0
    t.link(tc.outputs['Object'], nz.inputs['Vector'])
    mr = t.node('ShaderNodeMapRange', (700, -1100), clamp=True)
    t.link(nz.outputs['Fac'], mr.inputs['Value'])
    mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = 0.45, 0.66
    mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = 0.03, 0.43
    tube = t.node('ShaderNodeBsdfPrincipled', (1100, -900))
    t.link(tube_c, tube.inputs['Base Color'])
    tube.inputs['Metallic'].default_value = 1.0
    t.link(mr.outputs['Result'], tube.inputs['Roughness'])
    # the disc: his soft blue, in the accent
    disc = t.node('ShaderNodeEmission', (1100, -500))
    t.link(k['MX Accent'], disc.inputs['Color'])
    t.link(c['strength'], disc.inputs['Strength'])
    sh = _mix_shader(t, _cmp(t, part, 1, (1100, -300)), wall.outputs[0], tube.outputs[0], (1400, 0))
    sh = _mix_shader(t, _cmp(t, part, 2, (1100, -150)), sh, disc.outputs[0], (1600, 0))
    _out(t, sh, (1800, 0))
    _opaque_shadows(m)
    m['mx_palette'] = palette
    return m


def _scaled(t, mask, light, colour, loc):
    """colour x mask x light (a vector, unclamped)."""
    x, y = loc
    s = t.node('ShaderNodeVectorMath', loc, operation='SCALE')
    t.link(colour, s.inputs[0])
    t.link(t.math('MULTIPLY', mask, light, (x - 200, y)), s.inputs['Scale'])
    return s.outputs[0]


# ------------------------------------------------------------------------------------ HYPERSPACE (Ducky 3D)
def hyperspace(name, palette='STEEL', glow=4.0):
    """His light-speed streaks (EMIT_Streak): Emission, strength the shared drive (his 4 x the band, the hit and the
    depth's fade, which the visualizer stores), colour the accent (his #3a7bff) or, on the streaks it marks white
    (mx_alt), the hot colour (his #e6efff); the glow at the vanishing point (mx_part 1) the drive's own colour,
    accent to hot by its value."""
    m = _new(name, 'HYPERSPACE')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.5)
    k = c['knobs']
    alt = t.attr('mx_alt', (-300, 600))
    part = t.attr('mx_part', (-300, 800))
    col = t.mix_rgb(alt, k['MX Accent'], k['MX Hot'], (0, 500))
    col = t.mix_rgb(_cmp(t, part, 1, (0, 700)), col, c['color'], (200, 500))
    # (v32: 'MX CRT' - the streaks on a CRT's face: scan lines and phosphor stripes fixed to the frame; 'MX Dash' -
    # each streak broken into 'MX Dashes' dashes along it (mx_q), every streak at a phase of its own)
    from . import crt
    col = crt.face(t, col, surfaces._value(t, 'MX CRT', 0.0, (-400, -1200)))
    q = t.attr('mx_q', (-700, -300))
    off = t.math('FRACT', t.math('MULTIPLY', t.attr('mx_u', (-700, -450)), 37.31, (-550, -450)), None, (-400, -450))
    ph = t.math('FRACT', t.math('ADD', t.math('MULTIPLY', q, surfaces._value(t, 'MX Dashes', 6.0, (-700, -600)),
                                              (-550, -300)), off, (-400, -300)), None, (-250, -300))
    gap = t.math('LESS_THAN', ph, 0.55, (-100, -300))
    dash = t.math('ADD', t.math('MULTIPLY', t.math('SUBTRACT', gap, 1.0, (50, -300)),
                                surfaces._value(t, 'MX Dash', 0.0, (-100, -450)), (200, -350)), 1.0, (350, -350))
    em = t.node('ShaderNodeEmission', (400, 300))
    t.link(col, em.inputs['Color'])
    t.link(t.math('MULTIPLY', c['strength'], dash, (250, 100)), em.inputs['Strength'])
    _out(t, em.outputs[0], (700, 300))
    _opaque_shadows(m)
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ registry
for _k, _fn, _lab, _desc in (
        ('LATTICE', lattice, 'Lattice Tunnel', 'Ducky 3D: dark glossy metal lit only where the light is - a glowing '
                                               'wire in the accent, white-hot where a jolt is brightest'),
        ('STREAKS', streaks, 'Streak Tunnel', 'Ducky 3D: a dark metal wall of long hard-edged streaks in blue, '
                                              'white-hot and orange, lit by the light stored on it; ribs of glossy '
                                              'metal that mirror them'),
        ('HYPERSPACE', hyperspace, 'Hyperspace', 'Ducky 3D: pure light in the accent, a share of it white-hot (the '
                                                 'light-speed streaks)')):
    surfaces.BUILDERS[_k] = _fn
    if not any(k == _k for k, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab
