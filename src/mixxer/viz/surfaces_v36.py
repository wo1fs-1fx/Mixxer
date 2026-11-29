"""v36 surfaces, registered with surfaces.py (its KINDS, LABEL and BUILDERS), for Cinematic Cookie's shots
(groups_v36.py, groups_v36b.py):

  MEMORY    his memory smear (MX MemorySmear), by mx_part: the photo and its crumbs (0, 1) pure light in their own
            colours (mx_col x mx_glow x 'MX Glow'); dark motes (2); warm specks (3, 'MX Speck' x mx_glow)
  SEA       his sea of rooms (MX MemorySea, instances): grey walls (0), photo props (1), brown floors (2), each room
            lit from inside by its lamp the way he fakes it - the light of a point 1.4 m over the room's middle
            (mx_ctr) falling off with distance and facing - warm or white (mx_warm), as bright as its music (mx_glow
            x 'MX Lamp Light')
  COLLAGE   his memory props (MX MemoryScatter, instances): each a photo of a thing - wood, cloth, paint, paper - by
            its kind (mx_kind) and a tint of its own (mx_tint), with a photo's grain; the glowing ones (mx_glowing)
            lit in the accent by the music (mx_glow)
  BURST     his light burst (MX LightBurst), by mx_part: smoke cards (0) - a 4D noise rolling (mx_core.x), torn open
            by the snare (mx_core.z) - lit by the burst they roll round (mx_light, mx_core.y), grey-blue ('MX Smoke');
            the core (1) white-hot; the black mirror floor (2); the dust (3)
"""
from . import surfaces
from .surfaces import _T, _core, _new, _rgb, _value
from .surfaces_v33b import _P, _done, _sel, _self


def _iattr(P, name, vec=False):
    """An attribute of the instance (Geometry Nodes instances: the Attribute node's Instancer type)."""
    a = P.node('ShaderNodeAttribute')
    a.attribute_type, a.attribute_name = 'INSTANCER', name
    return a.outputs['Vector' if vec else 'Fac']


def _geo(P):
    return P.node('ShaderNodeNewGeometry')


def _noise4(P, vec, w, scale, detail=2.0, rough=0.5, distortion=0.0):
    n = P.node('ShaderNodeTexNoise', noise_dimensions='4D')
    P.t.link(vec, n.inputs['Vector'])
    if isinstance(w, (int, float)):
        n.inputs['W'].default_value = w
    else:
        P.t.link(w, n.inputs['W'])
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = rough
    n.inputs['Distortion'].default_value = distortion
    return n.outputs['Fac']


def _vm(P, op, a, b=None, scale=None):
    n = P.node('ShaderNodeVectorMath', operation=op)
    for s, v in zip(n.inputs, (a, b)):
        if v is None:
            continue
        if isinstance(v, (tuple, list)):
            s.default_value = v
        else:
            P.t.link(v, s)
    if scale is not None:
        if isinstance(scale, (int, float)):
            n.inputs['Scale'].default_value = scale
        else:
            P.t.link(scale, n.inputs['Scale'])
    return n.outputs['Value' if op in ('LENGTH', 'DOT_PRODUCT', 'DISTANCE') else 'Vector']


def _ramp(P, fac, stops):
    n = P.node('ShaderNodeValToRGB')
    P.t.link(fac, n.inputs['Fac'])
    els = n.color_ramp.elements
    els[0].position, els[1].position = stops[0][0], stops[-1][0]
    for p, _c in stops[1:-1]:
        els.new(p)
    for e, (_p, c) in zip(sorted(els, key=lambda e_: e_.position), stops):
        e.color = (c[0], c[1], c[2], 1.0)
    return n.outputs['Color']


def _black():
    return (0.0, 0.0, 0.0, 1.0)


def _blacks(P):
    n = P.node('ShaderNodeRGB')
    n.outputs[0].default_value = (0.0, 0.0, 0.0, 1.0)
    return n.outputs[0]


# ------------------------------------------------------------------------------------ MEMORY (memory smear)
def memory(name, palette='STEEL', glow=1.0):
    m = _new(name, 'MEMORY')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.35)
    k = c['knobs']
    P = _P(t)
    speck = _rgb(t, 'MX Speck', '#fff0d4', P.loc())
    part, gl = P.attr('mx_part'), P.attr('mx_glow')
    col = P.vattr('mx_col')
    photo = P.m('MULTIPLY', gl, k['MX Glow'])
    base = _sel(P, part, [(2, (0.004, 0.004, 0.004, 1.0))], _black())
    ecol = _sel(P, part, [(3, speck)], col)
    s = _self(P, part, [(2, 0.0), (3, gl)], photo)
    rough = _self(P, part, [(2, 0.35)], 1.0)
    P.bsdf(base, rough, ecol, s, spec=0.0)
    return _done(m, palette)


# ------------------------------------------------------------------------------------ SEA (memory sea)
def sea(name, palette='EMBER', glow=1.0):
    m = _new(name, 'SEA')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.75)
    k = c['knobs']
    P = _P(t)
    lamp = _value(t, 'MX Lamp Light', 16.0, P.loc())
    warm_c = _rgb(t, 'MX Warm', '#ffc27d', P.loc())
    cold_c = _rgb(t, 'MX Cold', '#eef3ff', P.loc())
    part = P.attr('mx_part')
    gl, warm = _iattr(P, 'mx_glow'), _iattr(P, 'mx_warm')
    ctr = _iattr(P, 'mx_ctr', vec=True)
    rnd = P.node('ShaderNodeObjectInfo').outputs['Random']
    walls = _ramp(P, rnd, [(0.0, (0.3, 0.28, 0.25)), (0.5, (0.4, 0.37, 0.33)), (1.0, (0.26, 0.27, 0.29))])
    floors = _ramp(P, rnd, [(0.0, (0.32, 0.18, 0.09)), (0.5, (0.45, 0.3, 0.17)), (1.0, (0.55, 0.42, 0.3))])
    o = P.obj()
    props = _ramp(P, P.noise(o, 3.0, 2.0), [(0.0, (0.12, 0.09, 0.07)), (0.35, (0.5, 0.42, 0.33)),
                                            (0.6, (0.32, 0.36, 0.42)), (1.0, (0.7, 0.62, 0.52))])
    base = _sel(P, part, [(1, props), (2, floors)], walls)
    # his fake lamp: a point 1.4 m over the room's middle, falling off with distance and facing
    geo = _geo(P)
    d = _vm(P, 'SUBTRACT', _vm(P, 'ADD', ctr, (0.0, 0.0, 1.4)), geo.outputs['Position'])
    dd = _vm(P, 'DOT_PRODUCT', d, d)
    fall = P.m('DIVIDE', 1.0, P.madd(dd, 1.0 / 1.6, 1.0))
    face = P.m('MAXIMUM', _vm(P, 'DOT_PRODUCT', geo.outputs['Normal'], _vm(P, 'NORMALIZE', d)), 0.0)
    tint = P.mix(warm, cold_c, warm_c)
    ecol = P.mix(1.0, base, tint, blend='MULTIPLY')
    s = P.m('MULTIPLY', P.m('MULTIPLY', P.m('MULTIPLY', fall, face), gl), P.m('MULTIPLY', lamp, k['MX Glow']))
    P.bsdf(base, k['MX Roughness'], ecol, s, spec=0.3)
    return _done(m, palette)


# ------------------------------------------------------------------------------------ COLLAGE (memory props)
def collage(name, palette='STEEL', glow=1.0):
    m = _new(name, 'COLLAGE')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.6)
    k = c['knobs']
    P = _P(t)
    kind = P.attr('mx_kind')
    gl, tint, glowing = _iattr(P, 'mx_glow'), _iattr(P, 'mx_tint'), _iattr(P, 'mx_glowing')
    o = P.obj()
    # each kind its photo's colours (wood, painted wood, cloth, paper ...), shifted by the prop's own tint
    pal = [(0.0, (0.3, 0.17, 0.08)), (0.15, (0.46, 0.3, 0.16)), (0.3, (0.62, 0.55, 0.45)),
           (0.45, (0.16, 0.22, 0.38)), (0.6, (0.55, 0.3, 0.33)), (0.75, (0.72, 0.7, 0.66)),
           (0.9, (0.22, 0.2, 0.19)), (1.0, (0.4, 0.42, 0.36))]
    f = P.m('FRACT', P.madd(kind, 0.137, P.m('MULTIPLY', tint, 0.6)))
    colr = _ramp(P, f, pal)
    grain = P.noise(o, 18.0, 6.0)
    streak = P.noise(P.comb(*[P.sep(o)[0], P.m('MULTIPLY', P.sep(o)[1], 0.08), P.sep(o)[2]]), 9.0, 3.0)
    shade = P.madd(P.m('MULTIPLY', grain, streak), 0.9, 0.55)
    base = P.mix(1.0, colr, P.comb(shade, shade, shade), blend='MULTIPLY')
    s = P.m('MULTIPLY', P.m('MULTIPLY', P.m('MULTIPLY', gl, glowing), k['MX Glow']), 0.35)
    ecol = P.mix(P.m('MINIMUM', P.m('MULTIPLY', gl, 0.2), 1.0), k['MX Accent'], k['MX Hot'])
    # (his floor: a checker of worn tiles, on mx_tile)
    part = P.attr('mx_part')
    tile = P.vattr('mx_tile')
    ck = P.node('ShaderNodeTexChecker')
    t.link(tile, ck.inputs['Vector'])
    ck.inputs['Scale'].default_value = 1.0
    ck.inputs['Color1'].default_value = surfaces.lin('#b88e8e') + (1.0,)
    ck.inputs['Color2'].default_value = surfaces.lin('#6e5c5c') + (1.0,)
    fl = P.mix(1.0, ck.outputs['Color'], P.comb(*([P.madd(P.noise(tile, 0.6, 4.0), 0.5, 0.65)] * 3)),
               blend='MULTIPLY')
    base = _sel(P, part, [(1, fl)], base)
    s = _self(P, part, [(1, 0.0)], s)
    P.bsdf(base, _self(P, part, [(1, 0.35)], P.madd(grain, 0.3, 0.45)), ecol, s, spec=0.4)
    return _done(m, palette)


# ------------------------------------------------------------------------------------ BURST (light burst)
def burst(name, palette='STEEL', glow=1.0):
    m = _new(name, 'BURST')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.3)
    k = c['knobs']
    P = _P(t)
    smoke = _rgb(t, 'MX Smoke', '#bac8e3', P.loc())
    corec = _rgb(t, 'MX Core', '#fffaf2', P.loc())
    part, gl = P.attr('mx_part'), P.attr('mx_glow')
    cg = P.attr('mx_coreglow')
    roll, bst, tear = P.sep(P.vattr('mx_core'))
    lpos = P.vattr('mx_light')
    cuv = P.vattr('mx_cuv')
    card = P.attr('mx_card')
    q = _vm(P, 'SUBTRACT', _vm(P, 'SCALE', cuv, scale=2.0), (1.0, 1.0, 0.0))
    r = _vm(P, 'LENGTH', q)
    # the smoke: a 4D noise in the card's own plane, its W the card's and the roll; torn open by the snare
    nz = _noise4(P, q, P.m('ADD', card, roll), 1.6, 3.5, 0.6, 0.35)
    dens = P.m('MULTIPLY', P.ss(nz, P.m('SUBTRACT', 0.5, tear), P.m('SUBTRACT', 0.82, tear)),
               P.m('SUBTRACT', 1.0, P.ss(r, 0.55, 1.0)))
    geo = _geo(P)
    dl = P.m('DIVIDE', _vm(P, 'DISTANCE', geo.outputs['Position'], lpos), 5.0)
    fall = P.m('DIVIDE', P.m('MULTIPLY', bst, 24.0), P.madd(dl, dl, 1.0))
    ex = P.m('EXPONENT', P.m('MULTIPLY', dens, -2.2))
    s_smoke = P.m('MULTIPLY', dens, P.madd(fall, ex, 0.008))
    # the core: white-hot, falling off fast from its middle
    s_core = P.m('MULTIPLY', P.m('MULTIPLY', P.m('EXPONENT', P.m('MULTIPLY', r, -6.0)),
                                 P.m('MAXIMUM', P.m('SUBTRACT', 1.0, r), 0.0)), cg)
    a_core = P.m('MINIMUM', P.m('MULTIPLY', s_core, 0.5), 1.0)
    o = P.obj()
    fn = P.noise(o, 0.08, 2.0)
    frough = P.m('MULTIPLY', P.ss(fn, 0.35, 0.65), 0.312)
    s_dust = P.m('MULTIPLY', gl, 1.0)
    base = _sel(P, part, [(2, (0.008, 0.009, 0.012, 1.0))], _black())
    ecol = _sel(P, part, [(1, corec), (3, (0.85, 0.9, 1.0, 1.0))], smoke)
    s = _self(P, part, [(1, s_core), (2, 0.0), (3, s_dust)], P.m('MULTIPLY', s_smoke, k['MX Glow']))
    rough = _self(P, part, [(2, P.m('ADD', frough, 0.156))], 1.0)
    alpha = _self(P, part, [(1, a_core), (2, 1.0), (3, 1.0)], P.m('MINIMUM', P.m('MULTIPLY', dens, 0.9), 1.0))
    b = P.bsdf(base, rough, ecol, s, spec=0.6)
    t.link(alpha, b.inputs['Alpha'])
    m.surface_render_method = 'DITHERED'
    return _done(m, palette)



# ------------------------------------------------------------------------------------ LINEART (line world)
def line_art(name, palette='STEEL', glow=1.0):
    m = _new(name, 'LINEART')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=1.0)
    k = c['knobs']
    P = _P(t)
    line = _rgb(t, 'MX Line Color', '#e9edf0', P.loc())       # (not 'MX Line': the grids' line width)
    part, gl = P.attr('mx_part'), P.attr('mx_glow')
    s = _self(P, part, [(1, 0.0)], P.m('MULTIPLY', gl, k['MX Glow']))
    P.bsdf(_blacks(P), 1.0, line, s, spec=0.0)
    return _done(m, palette)


# ------------------------------------------------------------------------------------ SCANDOTS (point cloud)
def scan_dots(name, palette='STEEL', glow=1.0):
    m = _new(name, 'SCANDOTS')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=1.0)
    k = c['knobs']
    P = _P(t)
    tint = _rgb(t, 'MX Scan Tint', '#dfe8ff', P.loc())
    gl = P.attr('mx_glow')
    col = P.mix(1.0, P.vattr('mx_col'), tint, blend='MULTIPLY')
    P.bsdf(_blacks(P), 1.0, col, P.m('MULTIPLY', gl, k['MX Glow']), spec=0.0)
    return _done(m, palette)


# ------------------------------------------------------------------------------------ WIRES (wire tangle)
def wires(name, palette='BLOOD', glow=1.0):
    m = _new(name, 'WIRES')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=1.0)
    k = c['knobs']
    P = _P(t)
    wire = _rgb(t, 'MX Wire', '#eef0f2', P.loc())
    la, lb, gl = P.attr('mx_la'), P.attr('mx_lb'), P.attr('mx_glow')
    ca = P.mix(1.0, k['MX Accent'], P.comb(la, la, la), blend='MULTIPLY')
    cb = P.mix(1.0, k['MX Hot'], P.comb(lb, lb, lb), blend='MULTIPLY')
    cw = P.mix(1.0, wire, P.comb(gl, gl, gl), blend='MULTIPLY')
    col = P.mix(1.0, P.mix(1.0, ca, cb, blend='ADD'), cw, blend='ADD')
    P.bsdf(_blacks(P), 1.0, col, k['MX Glow'], spec=0.0)
    return _done(m, palette)


# ------------------------------------------------------------------------------------ REGOLITH (moon)
def regolith(name, palette='STEEL', glow=1.0):
    m = _new(name, 'REGOLITH')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=1.0)
    k = c['knobs']
    P = _P(t)
    tint = _rgb(t, 'MX Regolith', '#ffffff', P.loc())
    part, gl = P.attr('mx_part'), P.attr('mx_glow')
    c1, cs, nz = P.attr('mx_c1'), P.attr('mx_cs'), P.attr('mx_nz')
    # his colour: the big crater's curve, the small craters' and the noise mixed, through a ramp of greys
    f = P.mix(0.631, P.mix(0.07, P.comb(c1, c1, c1), P.comb(cs, cs, cs)), P.comb(nz, nz, nz))
    f = P.sep(f)[0]
    greys = [(0.014, (0.14, 0.14, 0.14)), (0.094, (0.066, 0.066, 0.066)), (0.15, (0.227, 0.227, 0.227)),
             (0.276, (0.099, 0.099, 0.099)), (0.422, (0.36, 0.36, 0.36)), (0.598, (0.039, 0.039, 0.039))]
    col = _ramp(P, P.m('ADD', f, 0.3), greys)
    o = P.obj()
    grain = P.noise(o, 1.5, 9.0)
    col = P.mix(1.0, col, P.comb(*([P.madd(grain, 0.5, 0.75)] * 3)), blend='MULTIPLY')
    col = P.mix(1.0, col, tint, blend='MULTIPLY')
    bump = P.node('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.6
    bump.inputs['Distance'].default_value = 0.05
    t.link(P.noise(o, 3.0, 9.94), bump.inputs['Height'])
    # (v37: 3 = the falling rock, its hot face; 4 = its trail, black but for its glow so the tail fades into space)
    base = _sel(P, part, [(1, (0.25, 0.25, 0.25, 1.0)), (3, (0.16, 0.15, 0.14, 1.0)), (4, (0.0, 0.0, 0.0, 1.0))], col)
    ecol = _sel(P, part, [(3, (1.0, 0.5, 0.22, 1.0)), (4, (1.0, 0.62, 0.32, 1.0))], (1.0, 0.85, 0.65, 1.0))
    s_ = _self(P, part, [(2, gl), (3, gl), (4, gl)], 0.0)
    b = P.bsdf(base, 1.0, ecol, s_, spec=0.2)
    t.link(bump.outputs['Normal'], b.inputs['Normal'])
    return _done(m, palette)


# ------------------------------------------------------------------------------------ CLOUDS (sky)
def clouds(name, palette='STEEL', glow=1.0):
    m = _new(name, 'CLOUDS')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=1.0)
    k = c['knobs']
    P = _P(t)
    lit_c = _rgb(t, 'MX Cloud Lit', '#ffb070', P.loc())
    shd_c = _rgb(t, 'MX Cloud Shadow', '#3b3a5c', P.loc())
    flow, w, cover = P.sep(P.vattr('mx_core'))
    sun = P.vattr('mx_sun')
    cs = P.attr('mx_cscale')
    gl = P.attr('mx_glow')
    layer = P.attr('mx_layer')
    geo = _geo(P)
    px, py, _pz = P.sep(geo.outputs['Position'])
    stretch = P.m('MAXIMUM', P.attr('mx_cstretch'), 1.0)     # (v37: his contrails - the noise drawn out across)
    q = P.comb(P.m('DIVIDE', P.m('MULTIPLY', px, cs), stretch), P.m('MULTIPLY', P.m('ADD', py, flow), cs), 0.0)
    ww = P.madd(layer, 0.37, w)
    d = P.ss(_noise4(P, q, ww, 1.0, 8.0, 0.625), P.m('SUBTRACT', cover, 0.02), P.m('ADD', cover, 0.02))
    sx, sy, _sz = P.sep(sun)
    q2 = _vm(P, 'ADD', q, P.comb(P.m('MULTIPLY', sx, 0.12), P.m('MULTIPLY', sy, 0.12), 0.0))
    d2 = P.ss(_noise4(P, q2, ww, 1.0, 8.0, 0.625), P.m('SUBTRACT', cover, 0.06), P.m('ADD', cover, 0.06))
    light = P.m('SUBTRACT', 1.0, P.m('MULTIPLY', d2, 0.85))
    view = _vm(P, 'SCALE', geo.outputs['Incoming'], scale=-1.0)
    fwd = P.m('POWER', P.m('MAXIMUM', _vm(P, 'DOT_PRODUCT', view, sun), 0.0), 6.0)
    col = P.mix(P.m('MINIMUM', P.m('MULTIPLY', light, P.madd(fwd, 1.2, 0.35)), 1.0), shd_c, lit_c)
    s_ = P.madd(P.m('MULTIPLY', light, P.m('MULTIPLY', fwd, gl)), 2.0, 0.35)
    b = P.bsdf(_blacks(P), 1.0, col, P.m('MULTIPLY', s_, k['MX Glow']), spec=0.0)
    t.link(P.m('MULTIPLY', d, 0.92), b.inputs['Alpha'])
    m.surface_render_method = 'DITHERED'
    return _done(m, palette)


# ------------------------------------------------------------------------------------ PAINTED (town)
def painted(name, palette='EMBER', glow=1.0):
    m = _new(name, 'PAINTED')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.9)
    k = c['knobs']
    P = _P(t)
    banner = _rgb(t, 'MX Banner', '#3b55b4', P.loc())
    part, gl, hue = P.attr('mx_part'), P.attr('mx_glow'), P.attr('mx_hue')
    nw, nr = P.attr('mx_wins'), P.attr('mx_wrows')
    fu, _fv, fw = P.sep(P.vattr('mx_fac'))
    geo = _geo(P)
    _nx, ny, _nz = P.sep(geo.outputs['Normal'])
    front = P.m('LESS_THAN', ny, -0.5)
    # his naive palette, a house a colour
    pal = [(0.0, (0.43, 0.25, 0.09)), (0.16, (0.38, 0.27, 0.15)), (0.32, (0.3, 0.1, 0.05)), (0.48, (0.42, 0.18, 0.17)),
           (0.64, (0.22, 0.18, 0.31)), (0.8, (0.15, 0.19, 0.26)), (1.0, (0.5, 0.42, 0.28))]
    col = _ramp(P, hue, pal)
    o = P.obj()
    ox, oy, oz = P.sep(o)
    stroke = P.noise(P.comb(P.m('MULTIPLY', ox, 3.0), P.m('MULTIPLY', oy, 3.0), P.m('MULTIPLY', oz, 0.6)), 2.0, 4.0)
    col = P.mix(1.0, col, P.comb(*([P.madd(stroke, 0.55, 0.72)] * 3)), blend='MULTIPLY')
    # arched windows on the front: columns x rows of cells, each a window with a round top
    cx = P.m('FRACT', P.m('MULTIPLY', fu, nw))
    cz = P.m('FRACT', P.m('MULTIPLY', P.m('MULTIPLY', fw, 0.92), nr))
    inx = P.m('LESS_THAN', P.m('ABSOLUTE', P.m('SUBTRACT', cx, 0.5)), 0.19)
    lo = P.m('GREATER_THAN', cz, 0.18)
    rect = P.m('MULTIPLY', P.m('MULTIPLY', inx, lo), P.m('LESS_THAN', cz, 0.55))
    arch = P.m('LESS_THAN', P.madd(P.m('MULTIPLY', P.m('SUBTRACT', cx, 0.5), P.m('SUBTRACT', cx, 0.5)), 27.7,
                                   P.m('MULTIPLY', P.m('MULTIPLY', P.m('SUBTRACT', cz, 0.55), P.m('SUBTRACT', cz, 0.55)),
                                       27.7)), 1.0)
    win = P.m('MULTIPLY', P.m('MAXIMUM', rect, P.m('MULTIPLY', arch, P.m('GREATER_THAN', cz, 0.55))),
              P.m('MULTIPLY', front, P.cmp(part, 0)))
    col = P.mix(win, col, (0.02, 0.018, 0.02, 1.0))
    dome_col = P.mix(P.m('GREATER_THAN', hue, 0.5), (0.5, 0.52, 0.55, 1.0), (0.14, 0.2, 0.36, 1.0))
    bcol = P.mix(1.0, banner, P.comb(*([P.madd(stroke, 0.5, 0.75)] * 3)), blend='MULTIPLY')
    base = _sel(P, part, [(1, dome_col), (2, bcol)], col)
    s_ = P.m('MULTIPLY', P.m('MULTIPLY', win, gl), k['MX Glow'])
    ecol = P.mix(P.m('MINIMUM', P.m('MULTIPLY', gl, 0.3), 1.0), k['MX Accent'], k['MX Hot'])
    bump = P.node('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 1.0
    bump.inputs['Distance'].default_value = 0.02
    t.link(P.m('ADD', stroke, P.m('MULTIPLY', P.noise(o, 40.0, 3.0), 0.3)), bump.inputs['Height'])
    b = P.bsdf(base, k['MX Roughness'], ecol, s_, spec=0.3)
    t.link(bump.outputs['Normal'], b.inputs['Normal'])
    return _done(m, palette)


# ------------------------------------------------------------------------------------ VORTEX (pinwheel)
def vortex(name, palette='TOXIC', glow=1.0):
    m = _new(name, 'VORTEX')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=1.0)
    k = c['knobs']
    P = _P(t)
    mid = _rgb(t, 'MX Ribbon Mid', '#e37aff', P.loc())
    tip = _rgb(t, 'MX Ribbon Tip', '#adadff', P.loc())
    conf_a = _rgb(t, 'MX Confetti A', '#76adff', P.loc())
    conf_b = _rgb(t, 'MX Confetti B', '#ff6f9f', P.loc())
    halo_c = _rgb(t, 'MX Halo', '#ad59bb', P.loc())
    part, gl = P.attr('mx_part'), P.attr('mx_glow')
    sa, va = P.attr('mx_s'), P.attr('mx_v')
    pick = P.attr('mx_pick')
    cuv = P.vattr('mx_cuv')
    # the ribbons: core (hot) -> pink (accent) -> magenta -> violet tip, brightest at the core and along the middle
    col = P.mix(P.ss(sa, 0.0, 0.22), k['MX Hot'], k['MX Accent'])
    col = P.mix(P.ss(sa, 0.22, 0.62), col, mid)
    col = P.mix(P.ss(sa, 0.62, 1.0), col, tip)
    across = P.m('POWER', P.m('SUBTRACT', 1.0, P.m('ABSOLUTE', P.madd(va, 2.0, -1.0))), 0.6)
    along = P.madd(sa, -1.65, 2.2)
    fl = P.madd(P.noise(P.comb(P.m('MULTIPLY', sa, 14.0), 0.0, 0.0), 1.0, 2.0), 1.6, 0.4)
    s_rib = P.m('MULTIPLY', P.m('MULTIPLY', across, along), P.m('MULTIPLY', P.m('MULTIPLY', fl, gl), k['MX Glow']))
    ccol = P.mix(P.m('GREATER_THAN', pick, 0.5), conf_a, conf_b)
    s_conf = P.m('MULTIPLY', P.m('MULTIPLY', gl, 4.0), P.m('MULTIPLY', k['MX Glow'], 0.35))
    r = _vm(P, 'LENGTH', _vm(P, 'SUBTRACT', _vm(P, 'SCALE', cuv, scale=2.0), (1.0, 1.0, 0.0)))
    hfall = P.m('POWER', P.m('MAXIMUM', P.m('SUBTRACT', 1.0, r), 0.0), 2.2)
    s_halo = P.m('MULTIPLY', P.m('MULTIPLY', hfall, gl), 0.35)
    ecol = _sel(P, part, [(1, ccol), (2, halo_c)], col)
    s_ = _self(P, part, [(1, s_conf), (2, s_halo)], s_rib)
    b = P.bsdf(_blacks(P), 1.0, ecol, s_, spec=0.0)
    t.link(_self(P, part, [(2, P.m('MINIMUM', P.m('MULTIPLY', hfall, 0.6), 1.0))], 1.0), b.inputs['Alpha'])
    m.surface_render_method = 'DITHERED'
    return _done(m, palette)

# ------------------------------------------------------------------------------------ registry
REGISTRY = [
    ('REGOLITH', regolith, 'Regolith', 'Cinematic Cookie: grey moon dust on his crater curves, the meteors\' flashes'),
    ('CLOUDS', clouds, 'Clouds', 'Cinematic Cookie: sheets of cloud cut from his noise, lit from behind by the sun'),
    ('PAINTED', painted, 'Painted', 'Cinematic Cookie: his painting on the houses - naive colours, brush strokes in '
                                    'relief, arched windows lit by the music, a blue banner'),
    ('VORTEX', vortex, 'Vortex', 'Cinematic Cookie: ribbons glowing white, pink, magenta and violet, blue and pink '
                                 'confetti, a purple halo'),
    ('LINEART', line_art, 'Line Art', 'Cinematic Cookie: the lines pure light, the shapes black'),
    ('SCANDOTS', scan_dots, 'Scan Dots', 'Cinematic Cookie: each dot the scan\'s own colour, shadeless, tinted'),
    ('WIRES', wires, 'Wires', 'Cinematic Cookie: white wires lit only by two coloured lights'),
    ('MEMORY', memory, 'Memory', 'Cinematic Cookie: the photo pure light in its own colours, dark motes, warm specks'),
    ('SEA', sea, 'Memory Sea', 'Cinematic Cookie: grey walls, brown floors and photo props, each room lit from inside '
                               'by its lamp'),
    ('COLLAGE', collage, 'Collage', 'Cinematic Cookie: each prop a photo of a thing, the glowing ones lit by the '
                                    'music'),
    ('BURST', burst, 'Light Burst', 'Cinematic Cookie: rolling smoke lit by the burst inside it, a white-hot core, a '
                                    'black mirror floor'),
]
COLORS = [('MX Regolith', 'Dust Tint'), ('MX Cloud Lit', 'Cloud Light'), ('MX Cloud Shadow', 'Cloud Shadow'),
          ('MX Banner', 'Banner'), ('MX Ribbon Mid', 'Ribbon Middle'), ('MX Ribbon Tip', 'Ribbon Tips'),
          ('MX Confetti A', 'Confetti'), ('MX Confetti B', 'Confetti 2'), ('MX Halo', 'Halo'), ('MX Line Color', 'Lines'), ('MX Scan Tint', 'Scan Tint'), ('MX Wire', 'Wires'), ('MX Speck', 'Specks'), ('MX Warm', 'Warm Lamps'), ('MX Cold', 'Cold Lamps'), ('MX Smoke', 'Smoke')]
VALUES = [('MX Lamp Light', 'Lamp Light')]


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
