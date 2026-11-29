"""v37 surfaces for Bad Normals' shots (groups_v37.py), registered with surfaces.py:

  KALEIDO   his kaleidoscope (MX KaleidoCity): each copy cut to its wedge (mxk_k of mxk_n, turned by mxk_turn);
            stone blocks (0) - his three stones, darker at their feet - with windows on their walls lit by the
            music (a share mx_win of them, mx_glow, warm), gilded onion domes (1), white monkeys (2)
  JULIA     his 4D Julia: his AO (mxj_ao, worked out from the set by the group) into Constant bands, black and white
            (an accent glow from mx_glow)
  MORPH     his SDF morph: his marble (veined) on shape A, his metal (noise ramp, brushed bumps) on B, by mx_ab
  LAYERS    his layered type: each copy its colour (mx_col), matte, glowing a little with its band (mx_glow)
  TRAIL     his text trails: pure light in each copy's colour (mx_col x mx_glow), its alpha mx_alpha (the tail fades)
  GRADIENT  his gradient art: pure light, each capsule from mx_c1 to mx_c2 along it (mxg_v, bent by its normal)
  GLASSFLOWER  his glass (#cdd0ee, rough .1, IOR 1.5, thin film 630) glowing from its heart (mxf_d) salmon to white
  HOLOSLICE    his hologram: the picture's colours as pure light (mx_col x mx_glow), see-through by its brightness;
               the projector (1) dark, its lens (2) bright
  SHOCK     his shockwave: his noise (on mxs_q, the twisted place) periwinkle to peach, glowing up the dome (mxs_h),
            thickest edge-on, faded (mx_glow); pure light added to what is behind
  GOO       his symbiote: clay (0, 1), glossy black goo with a fine bump (2)
"""
from . import surfaces
from .surfaces import _T, _core, _new, _out, _rgb, _value
from .surfaces_v33b import _P, _done, _sel, _self  # noqa: F401
from .surfaces_v36 import _blacks, _geo, _ramp, _vm  # noqa: F401


def _done_cut(m, palette):
    """v38: _done turns transparent shadows off (they cost), so a surface cut by its alpha has to turn them back on
    after it, or what it cuts away still casts its shadow (round 11 on Monkey Pentagon, "maybe something is off": the
    copies cut out of the other wedges were shadowing the wedge you see in jagged dark rays)."""
    _done(m, palette)
    try:
        m.use_transparent_shadow = True
    except AttributeError:
        pass
    return m


def _hash3(P, a, b, c):
    """A white noise of three numbers (the window's cell and the block) -> 0..1."""
    return P.white(P.comb(a, b, c), 0.37)


# ------------------------------------------------------------------------------------ KALEIDO
def kaleido(name, palette='STEEL', glow=1.0):
    m = _new(name, 'KALEIDO')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.6)
    k = c['knobs']
    P = _P(t)
    st_a = _rgb(t, 'MX Stone Dark', '#615a56', P.loc())
    st_b = _rgb(t, 'MX Stone', '#beb6ad', P.loc())
    st_c = _rgb(t, 'MX Stone Light', '#efe9e0', P.loc())
    gold = _rgb(t, 'MX Dome', '#c9a35a', P.loc())
    monkey = _rgb(t, 'MX Monkey', '#e8e6e2', P.loc())
    lamp = _rgb(t, 'MX Window', '#ffc884', P.loc())
    part, gl = P.attr('mx_part'), P.attr('mx_glow')
    kk, nn, turn = P.attr('mxk_k'), P.attr('mxk_n'), P.attr('mxk_turn')
    rid, win = P.attr('mx_rid'), P.attr('mx_win')
    # the wedge: the angle round the middle, less the turn, a wedge index; shown where it is this copy's
    ox, oy, _oz = P.sep(P.obj())
    a = P.m('SUBTRACT', P.m('ARCTAN2', oy, ox), turn)
    nn1 = P.m('MAXIMUM', nn, 1.0)
    half = P.m('DIVIDE', 3.14159265, nn1)
    idx = P.m('FLOOR', P.m('MULTIPLY', P.m('FRACT', P.m('DIVIDE', P.m('ADD', a, half), 6.2831853)), nn1))
    show = P.m('COMPARE', idx, kk)
    # the blocks' stone: one of his three by the block, darker at its foot
    cv = P.vattr('mxk_c')
    dim = P.vattr('mxk_dim')
    cx, cy, cz = P.sep(cv)
    dx, dy, dz = P.sep(dim)
    pick = _hash3(P, rid, 1.7, 3.1)
    stone = P.mix(P.ss(pick, 0.3, 0.32), st_a, st_b)
    stone = P.mix(P.ss(pick, 0.7, 0.72), stone, st_c)
    stone = P.mix(P.m('MULTIPLY', P.m('SUBTRACT', 1.0, P.ss(cz, 0.0, 0.35)), 0.45), stone, (0.08, 0.07, 0.07, 1.0))
    # windows on the walls: cells along the wall and up it; a share lit, the others dark glass
    along = P.madd(cx, dx, P.m('MULTIPLY', cy, dy))
    up = P.m('MULTIPLY', cz, dz)
    fu = P.m('FRACT', P.m('DIVIDE', along, 0.075))
    fv = P.m('FRACT', P.m('DIVIDE', up, 0.1))
    nz = P.sep(_geo(P).outputs['Normal'])[2]
    wall = P.m('LESS_THAN', P.m('ABSOLUTE', nz), 0.5)
    inside = P.m('MULTIPLY', P.m('LESS_THAN', P.m('ABSOLUTE', P.m('SUBTRACT', fu, 0.5)), 0.27),
                 P.m('LESS_THAN', P.m('ABSOLUTE', P.m('SUBTRACT', fv, 0.5)), 0.24))
    inside = P.m('MULTIPLY', P.m('MULTIPLY', inside, wall), P.m('MULTIPLY', P.m('GREATER_THAN', up, 0.06),
                                                                 P.m('LESS_THAN', up, P.m('SUBTRACT', dz, 0.05))))
    lit = P.m('LESS_THAN', _hash3(P, P.m('FLOOR', P.m('DIVIDE', along, 0.075)), P.m('FLOOR', P.m('DIVIDE', up, 0.1)),
                                  rid), win)
    lit = P.m('MULTIPLY', lit, inside)
    stone = P.mix(P.m('MULTIPLY', inside, 0.85), stone, (0.03, 0.03, 0.035, 1.0))
    base = _sel(P, part, [(1, gold), (2, monkey)], stone)
    ecol = _sel(P, part, [(2, k['MX Accent'])], lamp)
    s_win = P.m('MULTIPLY', P.m('MULTIPLY', lit, gl), P.m('MULTIPLY', k['MX Glow'], 2.5))
    s = _self(P, part, [(1, P.m('MULTIPLY', P.m('MULTIPLY', gl, k['MX Glow']), 0.08)),
                        (2, P.m('MULTIPLY', P.m('MULTIPLY', gl, k['MX Glow']), 0.12))], s_win)
    rough = _self(P, part, [(1, 0.28), (2, 0.5)], 0.85)
    metal = _self(P, part, [(1, 0.85)], 0.0)
    b = P.bsdf(base, rough, ecol, s, metal=metal, spec=0.5)
    t.link(show, b.inputs['Alpha'])
    m.surface_render_method = 'DITHERED'
    return _done_cut(m, palette)


# ------------------------------------------------------------------------------------ JULIA
def julia(name, palette='STEEL', glow=1.0):
    m = _new(name, 'JULIA')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.5)
    k = c['knobs']
    P = _P(t)
    light = _rgb(t, 'MX Julia Light', '#ffffff', P.loc())
    dark = _rgb(t, 'MX Julia Dark', '#000000', P.loc())
    cut = _value(t, 'MX Band', 0.8, P.loc())                # (his 0.782 on Cycles' AO; here on the set's own, mxj_ao)
    gl = P.attr('mx_glow')
    occ = P.attr('mxj_ao')                                  # (the group's AO from the set: EEVEE's AO node sees only
    band = P.m('GREATER_THAN', occ, cut)                    # the screen; his Constant ramp: black, white from 0.782)
    base = P.mix(band, dark, light)
    s = P.m('MULTIPLY', P.m('MINIMUM', P.m('MULTIPLY', gl, k['MX Glow']), 3.0), P.m('MULTIPLY', band, 0.03))
    P.bsdf(base, k['MX Roughness'], k['MX Accent'], s, spec=0.5)
    return _done(m, palette)


# ------------------------------------------------------------------------------------ MORPH
def morph(name, palette='STEEL', glow=1.0):
    m = _new(name, 'MORPH')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.35)
    k = c['knobs']
    P = _P(t)
    met_a = _rgb(t, 'MX Metal Dark', '#5c5249', P.loc())
    met_b = _rgb(t, 'MX Metal Light', '#a89a8a', P.loc())
    mar_a = _rgb(t, 'MX Marble', '#b4b5b9', P.loc())
    mar_b = _rgb(t, 'MX Marble Vein', '#38393c', P.loc())
    ab, gl = P.attr('mx_ab'), P.attr('mx_glow')
    o = P.obj()
    # his metal: a noise into its ramp, a fine voronoi bump
    mn = P.noise(o, 6.0, detail=6.0)
    metal = P.mix(P.ss(mn, 0.35, 0.7), met_a, met_b)
    # his marble: a distorted wave into veins
    wv = P.node('ShaderNodeTexWave')
    wv.inputs['Scale'].default_value = 1.6
    wv.inputs['Distortion'].default_value = 9.0
    wv.inputs['Detail'].default_value = 6.0
    t.link(o, wv.inputs['Vector'])
    vein = P.m('POWER', P.ss(wv.outputs['Fac'], 0.0, 0.25), 0.6)
    marble = P.mix(P.m('SUBTRACT', 1.0, vein), mar_a, mar_b)
    base = P.mix(ab, marble, metal)                      # (his hero: the hand marble, Suzanne metal)
    rough = P.madd(ab, 0.15, 0.25)
    met = ab
    s = P.m('MULTIPLY', P.m('MULTIPLY', gl, k['MX Glow']), 0.2)
    b = P.bsdf(base, rough, k['MX Accent'], s, metal=met, spec=0.5)
    vo = P.node('ShaderNodeTexVoronoi')
    vo.inputs['Scale'].default_value = 40.0
    t.link(o, vo.inputs['Vector'])
    bump = P.node('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.08
    t.link(P.m('MULTIPLY', vo.outputs['Distance'], ab), bump.inputs['Height'])
    t.link(bump.outputs['Normal'], b.inputs['Normal'])
    return _done(m, palette)


# ------------------------------------------------------------------------------------ LAYERS (layered type)
def layers(name, palette='STEEL', glow=1.0):
    m = _new(name, 'LAYERS')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.8)
    k = c['knobs']
    P = _P(t)
    col, gl = P.vattr('mx_col'), P.attr('mx_glow')
    s = P.m('MULTIPLY', P.m('MULTIPLY', gl, k['MX Glow']), 0.35)
    P.bsdf(col, k['MX Roughness'], col, s, spec=0.3)
    return _done(m, palette)


# ------------------------------------------------------------------------------------ TRAIL (text trail)
def trail(name, palette='STEEL', glow=1.0):
    m = _new(name, 'TRAIL')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=1.0)
    k = c['knobs']
    P = _P(t)
    col, gl, al = P.vattr('mx_col'), P.attr('mx_glow'), P.attr('mx_alpha')
    b = P.bsdf(_blacks(P), 1.0, col, P.m('MULTIPLY', gl, k['MX Glow']), spec=0.0)
    t.link(P.m('MINIMUM', P.m('MULTIPLY', al, 1.15), 1.0), b.inputs['Alpha'])
    m.surface_render_method = 'DITHERED'
    return _done_cut(m, palette)


# ------------------------------------------------------------------------------------ GRADIENT (gradient art)
def gradient(name, palette='STEEL', glow=1.0):
    m = _new(name, 'GRADIENT')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.3)
    k = c['knobs']
    P = _P(t)
    c1, c2 = P.vattr('mx_c1'), P.vattr('mx_c2')
    v, bend, gl = P.attr('mxg_v'), P.attr('mxg_bend'), P.attr('mx_glow')
    nz = P.sep(_geo(P).outputs['Normal'])[2]
    f = P.m('ADD', v, P.m('MULTIPLY', P.m('SUBTRACT', nz, 0.6), P.m('MULTIPLY', bend, 0.5)), clamp=True)
    col = P.mix(f, c1, c2)
    # (v38, round 11: "cleaner ... more white lit than dark": MX Lit 1 makes the capsules glossy pills of their
    # gradient lit by the rig - a clear coat catching the white light - with only a little light of their own)
    lit = _value(t, 'MX Lit', 0.0, P.loc())
    base = P.mix(lit, _blacks(P), col)
    P.bsdf(base, k['MX Roughness'], col, P.m('MULTIPLY', gl, k['MX Glow']), coat=P.m('MULTIPLY', lit, 0.7),
           spec=0.2)
    return _done(m, palette)


# ------------------------------------------------------------------------------------ GLASSFLOWER
def glass_flower(name, palette='STEEL', glow=1.0):
    m = _new(name, 'GLASSFLOWER')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.1)
    k = c['knobs']
    P = _P(t)
    glass = _rgb(t, 'MX Glass', '#cdd0ee', P.loc())
    heat = _rgb(t, 'MX Heart', '#ec746c', P.loc())
    d, gl = P.attr('mxf_d'), P.attr('mx_glow')
    # his glow: the distance from the middle, 0 .. 0.5 -> 1 .. 0, through his ramp (salmon at .343, white at 1)
    f = P.m('SUBTRACT', 1.0, P.m('DIVIDE', d, 0.5), clamp=True)
    col = P.mix(P.ss(f, 0.343, 1.0), heat, (1.0, 1.0, 1.0, 1.0))
    s = P.m('MULTIPLY', P.m('MULTIPLY', P.m('POWER', f, 1.5), gl), P.m('MULTIPLY', k['MX Glow'], 6.0))
    b = P.bsdf(glass, k['MX Roughness'], col, s, spec=0.5)
    b.inputs['Transmission Weight'].default_value = 1.0
    b.inputs['IOR'].default_value = 1.5
    try:
        b.inputs['Thin Film Thickness'].default_value = 630.0
        b.inputs['Thin Film IOR'].default_value = 1.33
        b.inputs['Sheen Weight'].default_value = 0.1
    except KeyError:
        pass
    try:
        m.use_raytrace_refraction = True
    except AttributeError:
        pass
    return _done(m, palette)


# ------------------------------------------------------------------------------------ HOLOSLICE (projector)
def holo_slice(name, palette='STEEL', glow=1.0):
    m = _new(name, 'HOLOSLICE')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.4)
    k = c['knobs']
    P = _P(t)
    part, col, gl = P.attr('mx_part'), P.vattr('mx_col'), P.attr('mx_glow')
    s0 = P.m('MULTIPLY', gl, k['MX Glow'])
    ecol = _sel(P, part, [(1, (0.0, 0.0, 0.0, 1.0)), (2, (0.85, 0.75, 1.0, 1.0))], col)
    base = _sel(P, part, [(1, (0.02, 0.02, 0.025, 1.0))], (0.0, 0.0, 0.0, 1.0))
    b = P.bsdf(base, 0.4, ecol, _self(P, part, [(1, 0.0)], s0), spec=0.2)
    lum = P.m('MAXIMUM', P.m('MAXIMUM', P.sep(col)[0], P.sep(col)[1]), P.sep(col)[2])
    al = _self(P, part, [(1, 1.0), (2, 1.0)], P.m('MULTIPLY', lum, 0.54, clamp=True))
    t.link(al, b.inputs['Alpha'])
    m.surface_render_method = 'DITHERED'
    return _done_cut(m, palette)


# ------------------------------------------------------------------------------------ SHOCK (volumetric shockwave)
def shock(name, palette='STEEL', glow=1.0):
    m = _new(name, 'SHOCK')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=1.0)
    k = c['knobs']
    P = _P(t)
    blue = _rgb(t, 'MX Shock Body', '#88aff6', P.loc())
    peach = _rgb(t, 'MX Shock Rim', '#eeaa73', P.loc())
    h, gl = P.attr('mxs_h'), P.attr('mx_glow')
    # his noise, worked out at every pixel on the twisted place the group stores (mxs_q) - wisps, never facets - with
    # a finer one through it
    q = P.vattr('mxs_q')
    n = P.m('ADD', P.m('MULTIPLY', P.noise(q, 2.0, detail=6.0, distortion=0.4), 0.8),
            P.m('MULTIPLY', P.noise(q, 9.0, detail=3.0), 0.2))
    col = P.mix(P.ss(n, 0.5, 0.736), blue, peach)
    # his base glow up the dome (b-spline: dark below 0.51, white at 0.74 of map(z, -1 .. 1 -> 1 .. 0)) and the noise's
    # lift; brightest at the rim near the ground, fading up
    zz = P.m('SUBTRACT', 1.0, P.m('MULTIPLY', P.m('ADD', h, 1.0), 0.5))
    base_g = P.ss(zz, 0.305, 0.738)
    lift = P.m('SUBTRACT', 1.0, P.ss(n, 0.3, 0.5))
    # (his was a volume: a shell of light reads thickest where it is seen edge-on, and comes in wisps)
    lw = P.node('ShaderNodeLayerWeight')
    lw.inputs['Blend'].default_value = 0.35
    thick = P.madd(P.m('POWER', lw.outputs['Facing'], 2.0), 1.7, 0.25)
    wisp = P.ss(n, 0.36, 0.64)
    e = P.m('ADD', P.m('MULTIPLY', base_g, 2.2), P.m('MULTIPLY', lift, 1.0))
    e = P.m('MULTIPLY', P.m('MULTIPLY', e, thick), P.madd(wisp, 0.85, 0.15))
    # (v38, round 11 on the shockwave - his frame's bright rim where the dome meets the ground: MX Rim Glow, a
    # number - 'MX Rim' is a colour on other surfaces, and a knob is one kind everywhere)
    rimk = _value(t, 'MX Rim Glow', 0.0, P.loc())
    rim = P.m('MULTIPLY', P.m('EXPONENT', P.m('MULTIPLY', h, -14.0)), rimk)
    e = P.m('ADD', e, P.m('MULTIPLY', rim, P.madd(wisp, 0.5, 0.5)))
    s = P.m('MULTIPLY', P.m('MULTIPLY', e, gl), P.m('MULTIPLY', k['MX Glow'], 3.0))
    # pure light added to what is behind it (order never matters: no shards where the domes cross)
    em = P.node('ShaderNodeEmission')
    t.link(col, em.inputs['Color'])
    t.link(s, em.inputs['Strength'])
    tr = P.node('ShaderNodeBsdfTransparent')
    add = P.node('ShaderNodeAddShader')
    t.link(tr.outputs[0], add.inputs[0])
    t.link(em.outputs[0], add.inputs[1])
    _out(t, add.outputs[0], (1200, 300))
    m.surface_render_method = 'BLENDED'
    m.use_backface_culling = False                  # (the far side of each dome shows through its near side)
    m.use_transparency_overlap = True
    return _done(m, palette)


# ------------------------------------------------------------------------------------ GOO (symbiote)
def goo(name, palette='STEEL', glow=1.0):
    m = _new(name, 'GOO')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.2)
    k = c['knobs']
    P = _P(t)
    clay = _rgb(t, 'MX Clay', '#bcbcbc', P.loc())
    black = _rgb(t, 'MX Goo', '#09090b', P.loc())
    part, gl = P.attr('mx_part'), P.attr('mx_glow')
    base = _sel(P, part, [(2, black)], clay)
    rough = _self(P, part, [(2, 0.18)], 0.6)
    coat = _self(P, part, [(2, 1.0)], 0.0)
    s = _self(P, part, [(2, P.m('MULTIPLY', P.m('MULTIPLY', gl, k['MX Glow']), 0.08))], 0.0)
    b = P.bsdf(base, rough, k['MX Accent'], s, coat=coat, spec=0.6)
    bump = P.node('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.15
    t.link(P.m('MULTIPLY', P.noise(P.obj(), 14.0, detail=4.0), P.cmp(part, 2)), bump.inputs['Height'])
    t.link(bump.outputs['Normal'], b.inputs['Normal'])
    return _done(m, palette)


# ------------------------------------------------------------------------------------ registry
REGISTRY = [
    ('KALEIDO', kaleido, 'Kaleido City', 'Bad Normals: each copy cut to its wedge - stone blocks with lit windows, '
                                         'gilded domes, white monkeys'),
    ('JULIA', julia, 'Julia', 'Bad Normals: his AO in Constant bands, black and white'),
    ('MORPH', morph, 'Morph', 'Bad Normals: his marble on the first shape, his metal on the second'),
    ('LAYERS', layers, 'Layers', 'Bad Normals: each layer its own colour, matte, its rim glowing with its band'),
    ('TRAIL', trail, 'Trail', 'Bad Normals: pure light in each copy\'s colour, fading out toward the tail'),
    ('GRADIENT', gradient, 'Gradient', 'Bad Normals: pure light, each capsule its two colours along it'),
    ('GLASSFLOWER', glass_flower, 'Glass Flower', 'Bad Normals: his glass, glowing from its heart salmon to white'),
    ('HOLOSLICE', holo_slice, 'Hologram Slices', 'Bad Normals: pure light in the picture\'s colours, see-through; a '
                                                 'dark projector, its lens bright'),
    ('SHOCK', shock, 'Shockwave', 'Bad Normals: his twisted noise, periwinkle to peach, brightest low on the dome'),
    ('GOO', goo, 'Goo', 'Bad Normals: glossy black goo, the shapes in clay'),
]
COLORS = [('MX Stone Dark', 'Stone Dark'), ('MX Stone', 'Stone'), ('MX Stone Light', 'Stone Light'),
          ('MX Dome', 'Domes'), ('MX Monkey', 'Monkeys'), ('MX Window', 'Windows'), ('MX Julia Light', 'Light Band'),
          ('MX Julia Dark', 'Dark Band'), ('MX Metal Dark', 'Metal Dark'), ('MX Metal Light', 'Metal Light'),
          ('MX Marble', 'Marble'), ('MX Marble Vein', 'Marble Veins')]
COLORS += [('MX Glass', 'Glass'), ('MX Heart', 'Heart Glow'), ('MX Shock Body', 'Shock Body'),
           ('MX Shock Rim', 'Shock Rim'), ('MX Clay', 'Clay'), ('MX Goo', 'Goo')]
VALUES = [('MX Band', 'Band Cut')]


def register_all():
    for _k, _fn, _lab, _desc in REGISTRY:
        surfaces.BUILDERS[_k] = _fn
        if not any(k_ == _k for k_, _l, _d in surfaces.KINDS):
            surfaces.KINDS.append((_k, _lab, _desc))
        surfaces.LABEL[_k] = _lab
    for _nm, _lab in COLORS:
        if not any(n == _nm for n, _l in surfaces.EXTRA_COLORS):
            surfaces.EXTRA_COLORS.append((_nm, _lab))
    for _nm, _lab in VALUES:
        if not any(n == _nm for n, _l in surfaces.EXTRA_VALUES):
            surfaces.EXTRA_VALUES.append((_nm, _lab))


register_all()
