"""v29 surfaces (part b), registered with surfaces.py (its KINDS, LABEL and BUILDERS: the Surface menu, make() and
swap() find them like the others):

  RINGTUNNEL  Ducky 3D's ring tunnel light (rbPOL9ibooY): emission only, pure RGB from a squashed low-scale noise
              ('MX Red' > 'MX Green' > 'MX Accent', blue-heavy) on the ring's own place in the tunnel (mx_ry: the
              colours fly with the rings), white-hot ('MX Hot') where a hit's light is (mx_val over 0.6)
  GREEBLE     Ducky 3D's sci-fi city metal (L6jMlmlbiVo): brick-panelled metal on box-projected UVs (from the
              visualizer's mx_lp / mx_ln: each block's own faces), warped a little by a Chebychev Voronoi, and lit
              windows - a much finer Brick whose random tint over 1 - mx_win lights a window, so the visualizer lights
              more of them where it stores more, in the shared drive's colour and strength
  HEXTUNNEL   Ducky 3D's hexagon-panel tunnel (8G05ELB1HmA), each part by mx_part: the panels his dark sci-fi metal
              (0: Metallic 1, 'MX Metal', roughness a crunched noise mixed with a Voronoi, a Voronoi bump), the
              golden rims (1) a dark gold metal ('MX Gold') glowing in the shared drive where the light is stored
"""
from . import surfaces
from .materials import lin
from .surfaces import _T, _core, _new, _out, _rgb, _value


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


def _no_see_through(m):
    """Opaque: no see-through shadows (new materials have them on; v28's lesson)."""
    try:
        m.use_transparent_shadow = False
    except AttributeError:
        pass


# ------------------------------------------------------------------------------------ RINGTUNNEL (Ducky 3D)
def ring_tunnel(name, palette='AQUA', glow=1.0):
    """His rings' Emission: a 4D Noise (scale 'MX Pattern' 0.35, detail 0, W 0.7) on (x, mx_ry, z) - squashed
    along the tunnel as his (a colour every dozen rings or so) and flying with the rings - through his ramp, moved
    down to keep it blue-heavy (0.15 'MX Red', 0.24 'MX Green', 0.34 'MX Accent'); mixed toward 'MX Hot' where
    mx_val is over 0.6 (a hit's light); strength the shared drive."""
    m = _new(name, 'RINGTUNNEL')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=1.0, gamma=1.0, fade=0.0, rough=0.5)
    k = c['knobs']
    red = _rgb(t, 'MX Red', '#ff1414', (-1100, 900))
    green = _rgb(t, 'MX Green', '#12ff2a', (-1100, 760))
    sc = surfaces._value(t, 'MX Pattern', 0.35, (-1500, 500))
    tc = t.node('ShaderNodeTexCoord', (-1700, 700))
    ry = t.attr('mx_ry', (-1700, 450))
    sep = t.node('ShaderNodeSeparateXYZ', (-1500, 700))
    t.link(tc.outputs['Object'], sep.inputs[0])
    v = t.node('ShaderNodeCombineXYZ', (-1300, 700))
    t.link(sep.outputs['X'], v.inputs['X'])
    t.link(ry, v.inputs['Y'])
    t.link(sep.outputs['Z'], v.inputs['Z'])
    nz = t.node('ShaderNodeTexNoise', (-1100, 600), noise_dimensions='4D')
    t.link(v.outputs[0], nz.inputs['Vector'])
    t.link(sc, nz.inputs['Scale'])
    nz.inputs['Detail'].default_value = 0.0
    nz.inputs['W'].default_value = 0.7
    f = nz.outputs['Fac']
    col = t.mix_rgb(_band(t, f, 0.15, 0.24, (-900, 800)), red, green, (-700, 800))
    col = t.mix_rgb(_band(t, f, 0.25, 0.34, (-900, 650)), col, k['MX Accent'], (-500, 800))
    col = t.mix_rgb(_band(t, c['val'], 0.6, 1.5, (-500, 600)), col, k['MX Hot'], (-300, 700))
    em = t.node('ShaderNodeEmission', (200, 300))
    t.link(col, em.inputs['Color'])
    t.link(c['strength'], em.inputs['Strength'])
    _out(t, em.outputs[0], (500, 300))
    _no_see_through(m)
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ GREEBLE (Ducky 3D)
def _vec_attr(t, name, loc):
    a = t.node('ShaderNodeAttribute', loc)
    a.attribute_type, a.attribute_name = 'GEOMETRY', name
    return a.outputs['Vector']


def greeble(name, palette='AQUA', glow=1.0):
    """His greeble city (_v7c_greeble_tube): UVs in metres, box-projected on each face's own axes (mx_lp, mx_ln), mixed
    0.08 toward a Chebychev Voronoi's cell colour (scale 2.5: the panels shift a little cell by cell); a square Brick
    ('MX Pattern' bricks a metre, mortar 0.03, smooth 0.5) as bump (0.35) and colour ('MX Metal' to 2.6 times it),
    Metallic 0.8, roughness 'MX Roughness'; a Brick 2.4 times finer (mortar 0.08) whose random brick tint over
    1 - mx_win is a lit window, strength the shared drive x (0.5 + the tint), colour the drive's (accent to hot)."""
    m = _new(name, 'GREEBLE')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=1.0, gamma=1.0, fade=0.0, rough=0.48)
    k = c['knobs']
    metal = _rgb(t, 'MX Metal', '#2a2b2f', (-1300, 1100))
    per_m = _value(t, 'MX Pattern', 5.5, (-2300, -900))
    lp = _vec_attr(t, 'mx_lp', (-2700, -500))
    ln = _vec_attr(t, 'mx_ln', (-2700, -700))
    sp = t.node('ShaderNodeSeparateXYZ', (-2500, -500))
    t.link(lp, sp.inputs[0])
    ab = t.node('ShaderNodeVectorMath', (-2500, -700), operation='ABSOLUTE')
    t.link(ln, ab.inputs[0])
    sn = t.node('ShaderNodeSeparateXYZ', (-2300, -700))
    t.link(ab.outputs[0], sn.inputs[0])
    # the two axes across the face: (y, z) on a face facing x, (x, z) facing y, (x, y) facing z
    u = t.node('ShaderNodeMix', (-2100, -450), data_type='FLOAT', clamp_factor=True)
    v = t.node('ShaderNodeMix', (-2100, -650), data_type='FLOAT', clamp_factor=True)
    for mx_, f_, a_, b_ in ((u, 'X', 'X', 'Y'), (v, 'Z', 'Z', 'Y')):
        t.link(sn.outputs[f_], next(x for x in mx_.inputs if x.identifier == 'Factor_Float'))
        t.link(sp.outputs[a_], next(x for x in mx_.inputs if x.identifier == 'A_Float'))
        t.link(sp.outputs[b_], next(x for x in mx_.inputs if x.identifier == 'B_Float'))
    uv = t.node('ShaderNodeCombineXYZ', (-1900, -550))
    t.link(next(x for x in u.outputs if x.identifier == 'Result_Float'), uv.inputs['X'])
    t.link(next(x for x in v.outputs if x.identifier == 'Result_Float'), uv.inputs['Y'])
    vor = t.node('ShaderNodeTexVoronoi', (-1700, -350), distance='CHEBYCHEV')
    vor.inputs['Scale'].default_value = 2.5
    t.link(uv.outputs[0], vor.inputs['Vector'])
    warp = t.node('ShaderNodeMix', (-1500, -450), data_type='VECTOR', clamp_factor=True)
    next(x for x in warp.inputs if x.identifier == 'Factor_Float').default_value = 0.08
    t.link(uv.outputs[0], next(x for x in warp.inputs if x.identifier == 'A_Vector'))
    t.link(vor.outputs['Color'], next(x for x in warp.inputs if x.identifier == 'B_Vector'))
    br = t.node('ShaderNodeTexBrick', (-1300, -450))
    t.link(next(x for x in warp.outputs if x.identifier == 'Result_Vector'), br.inputs['Vector'])
    t.link(per_m, br.inputs['Scale'])
    br.inputs['Color1'].default_value = (1.0, 1.0, 1.0, 1.0)
    br.inputs['Color2'].default_value = lin('#7a7a7a') + (1.0,)
    br.inputs['Mortar'].default_value = (0.0, 0.0, 0.0, 1.0)
    br.inputs['Mortar Size'].default_value = 0.03
    br.inputs['Mortar Smooth'].default_value = 0.5
    br.inputs['Brick Width'].default_value = 0.5
    br.inputs['Row Height'].default_value = 0.5
    bump = t.node('ShaderNodeBump', (-900, -450))
    bump.inputs['Strength'].default_value = 0.35
    bump.inputs['Distance'].default_value = 0.02
    t.link(br.outputs['Color'], bump.inputs['Height'])
    light = t.node('ShaderNodeMix', (-900, 1000), data_type='RGBA', blend_type='MULTIPLY', clamp_factor=True)
    next(x for x in light.inputs if x.identifier == 'Factor_Float').default_value = 1.0
    t.link(metal, next(x for x in light.inputs if x.identifier == 'A_Color'))
    next(x for x in light.inputs if x.identifier == 'B_Color').default_value = (2.6, 2.6, 2.6, 1.0)
    # (the brick's own tint as the factor: white .. #7a7a7a a brick, black in the mortar)
    base = t.mix_rgb(br.outputs['Color'], metal, next(x for x in light.outputs if x.identifier == 'Result_Color'),
                     (-700, 900))
    # the windows
    win = t.node('ShaderNodeTexBrick', (-1300, -900))
    t.link(uv.outputs[0], win.inputs['Vector'])
    t.link(t.math('MULTIPLY', per_m, 26.0 / 11.0, (-1500, -900)), win.inputs['Scale'])
    win.inputs['Color1'].default_value = (1.0, 1.0, 1.0, 1.0)
    win.inputs['Color2'].default_value = (0.0, 0.0, 0.0, 1.0)
    win.inputs['Mortar'].default_value = (0.0, 0.0, 0.0, 1.0)
    win.inputs['Mortar Size'].default_value = 0.08
    win.inputs['Mortar Smooth'].default_value = 0.0
    win.inputs['Bias'].default_value = 0.0
    win.inputs['Brick Width'].default_value = 0.5
    win.inputs['Row Height'].default_value = 0.5
    tint = t.node('ShaderNodeSeparateColor', (-1100, -900))
    t.link(win.outputs['Color'], tint.inputs[0])
    share = t.attr('mx_win', (-1300, -1150))
    lit = t.math('GREATER_THAN', tint.outputs['Red'], t.math('SUBTRACT', 1.0, share, (-1100, -1150)), (-900, -1000))
    s = t.math('MULTIPLY', t.math('MULTIPLY', lit, t.math('ADD', tint.outputs['Red'], 0.5, (-900, -1200)),
                                  (-700, -1050)), c['strength'], (-500, -1000))
    b = t.node('ShaderNodeBsdfPrincipled', (0, 200))
    t.link(base, b.inputs['Base Color'])
    b.inputs['Metallic'].default_value = 0.8
    t.link(k['MX Roughness'], b.inputs['Roughness'])
    t.link(bump.outputs['Normal'], b.inputs['Normal'])
    t.link(c['color'], b.inputs['Emission Color'])
    t.link(s, b.inputs['Emission Strength'])
    _out(t, b.outputs[0], (400, 200))
    _no_see_through(m)
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ HEXTUNNEL (Ducky 3D)
def hex_tunnel(name, palette='GOLD', glow=1.0):
    """His hex tunnel's two materials in one (each part as the visualizer marks it, mx_part): the panels his _e_metal
    (base 'MX Metal' #44474d, Metallic 1, a Noise of scale 1.5 / detail 12 through his crunched ramp 0.5 -> 0.1,
    0.68 -> 0.79 mixed 0.3 with a Voronoi Distance ramp, and the Voronoi's cell colour as a bump of 0.6: dented
    plates); the rims a dark gold metal ('MX Gold', roughness 0.3) emitting the shared drive's colour (accent to
    hot) and strength - dark until the light runs through them."""
    m = _new(name, 'HEXTUNNEL')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=1.0, gamma=1.0, fade=0.0, rough=0.3)
    k = c['knobs']
    metal = _rgb(t, 'MX Metal', '#44474d', (-900, -700))
    gold = _rgb(t, 'MX Gold', '#3a2a12', (-900, 900))
    part = t.attr('mx_part', (-1300, 300))
    tc = t.node('ShaderNodeTexCoord', (-1700, -900))
    nz = t.node('ShaderNodeTexNoise', (-1500, -900))
    nz.inputs['Scale'].default_value = 1.5
    nz.inputs['Detail'].default_value = 12.0
    nz.inputs['Roughness'].default_value = 0.7
    t.link(tc.outputs['Object'], nz.inputs['Vector'])
    rough = t.node('ShaderNodeMapRange', (-1300, -900), clamp=True)
    t.link(nz.outputs['Fac'], rough.inputs['Value'])
    rough.inputs['From Min'].default_value, rough.inputs['From Max'].default_value = 0.5, 0.68
    rough.inputs['To Min'].default_value, rough.inputs['To Max'].default_value = 0.1, 0.79
    vo = t.node('ShaderNodeTexVoronoi', (-1500, -1150))
    vo.inputs['Scale'].default_value = 3.5
    t.link(tc.outputs['Object'], vo.inputs['Vector'])
    vr = t.node('ShaderNodeMapRange', (-1300, -1150), clamp=True)
    t.link(vo.outputs['Distance'], vr.inputs['Value'])
    vr.inputs['From Min'].default_value, vr.inputs['From Max'].default_value = 0.05, 0.75
    vr.inputs['To Min'].default_value, vr.inputs['To Max'].default_value = 0.075, 0.63
    rmix = t.node('ShaderNodeMix', (-1100, -1000), data_type='FLOAT', clamp_factor=True)
    next(x for x in rmix.inputs if x.identifier == 'Factor_Float').default_value = 0.3
    t.link(rough.outputs['Result'], next(x for x in rmix.inputs if x.identifier == 'A_Float'))
    t.link(vr.outputs['Result'], next(x for x in rmix.inputs if x.identifier == 'B_Float'))
    bump = t.node('ShaderNodeBump', (-1100, -1250))
    bump.inputs['Strength'].default_value = 0.6
    bump.inputs['Distance'].default_value = 0.04
    t.link(vo.outputs['Color'], bump.inputs['Height'])
    rim = _cmp(t, part, 1.0, (-900, 300))
    b = t.node('ShaderNodeBsdfPrincipled', (0, 200))
    t.link(t.mix_rgb(rim, metal, gold, (-500, 600)), b.inputs['Base Color'])
    b.inputs['Metallic'].default_value = 1.0
    rr = t.node('ShaderNodeMix', (-500, 300), data_type='FLOAT', clamp_factor=True)
    t.link(rim, next(x for x in rr.inputs if x.identifier == 'Factor_Float'))
    t.link(next(x for x in rmix.outputs if x.identifier == 'Result_Float'), next(x for x in rr.inputs
                                                                                if x.identifier == 'A_Float'))
    t.link(k['MX Roughness'], next(x for x in rr.inputs if x.identifier == 'B_Float'))
    t.link(next(x for x in rr.outputs if x.identifier == 'Result_Float'), b.inputs['Roughness'])
    t.link(bump.outputs['Normal'], b.inputs['Normal'])
    t.link(c['color'], b.inputs['Emission Color'])
    t.link(t.math('MULTIPLY', c['strength'], rim, (-300, 0)), b.inputs['Emission Strength'])
    _out(t, b.outputs[0], (400, 200))
    _no_see_through(m)
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ registry
for _k, _fn, _lab, _desc in (
        ('RINGTUNNEL', ring_tunnel, 'Ring Tunnel', 'Ducky 3D: thin rings of pure light - red, green and blue from a '
                                                   'squashed noise, mostly blue - white-hot where the hits are'),
        ('GREEBLE', greeble, 'Greeble City', "Ducky 3D: brick-panelled metal on every face, lit windows - a share of "
                                             "them, more where the visualizer's light is"),
        ('HEXTUNNEL', hex_tunnel, 'Hex Panels', 'Ducky 3D: dark dented sci-fi metal panels framed by golden rims '
                                                'that glow where the light is (each part as the visualizer marks '
                                                'it)'),):
    surfaces.BUILDERS[_k] = _fn
    if not any(k == _k for k, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab
for _nm, _lab in (('MX Red', 'Red'), ('MX Green', 'Green')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_COLORS):
        surfaces.EXTRA_COLORS.append((_nm, _lab))
