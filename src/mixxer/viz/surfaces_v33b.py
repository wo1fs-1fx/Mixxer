"""v33 wave 2 surfaces, registered with surfaces.py (its KINDS, LABEL and BUILDERS):

  GLYPHS   wo1fs' glyph walls (MX GlyphStreet): on the columns' faces glyphs of 5 x 7 dots crawling down (mx_scroll),
           a share changing on every beat, lit from the street up to the band's level (mx_lvl), the top white-hot
           ('MX Hot'), the rest dim ('MX Accent' at mx_rest); the hits flash them (mx_hit); dark concrete walls and
           bridges ('MX Wall'), wet dark pavers ('MX Paver') whose seams slide with the flight (mx_uv)
  TVSET    wo1fs' wall of sets (MX TVWall): by mx_part - the screens (0) showing what the set shows (mx_kind: dead,
           static, colour bars, no-signal blue, a scope's graticule, green phosphor) on scan lines with rounded
           corners, collapsing to a line and then a dot as the set's power (mx_lvl) falls, rolled by mx_roll, burst
           into static by mx_burst; cabinets (1), metal shelves (2), concrete (3), the scopes' traces (4, 'MX Trace')
  SORT     Bad Normals' pixel sort (MX PixelSort): the streaks (0) in bands of colour by the height they hang from
           ('MX Cool' -> 'MX Accent' -> 'MX Hot', in steps like sorted pixels), bright as mx_glow; the stone (1) dark
           and rough ('MX Stone'), lit by the rig
  EYE      MTR's fibre eye (MX FibreEye): the fibres (0) glowing accent -> hot; the eyeball (1) wet, its white
           ('MX Sclera') veined ('MX Vein Color', flaring on the kick by 'MX Vein Glow'), the iris under the fibres dark
           ('MX Iris') with a dark limbal ring; the pupil (3) black and glossy
"""
import math

from . import surfaces
from .surfaces import _T, _core, _new, _out, _rgb, _value
from .surfaces_v30 import _cmp, _madd, _ss, _vec_attr


class _P:
    """_T with every node placed a step further down a column (the trees stay readable when opened)."""

    def __init__(self, t, x0=-2800, y0=1300):
        self.t, self.x0, self.y0, self.n = t, x0, y0, 0

    def loc(self):
        self.n += 1
        return (self.x0 + (self.n // 14) * 190, self.y0 - (self.n % 14) * 140)

    def m(self, op, a, b=None, clamp=False):
        return self.t.math(op, a, b, self.loc(), clamp=clamp)

    def madd(self, a, b, c):
        return _madd(self.t, a, b, c, self.loc())

    def node(self, idname, **props):
        return self.t.node(idname, self.loc(), **props)

    def attr(self, name):
        return self.t.attr(name, self.loc())

    def vattr(self, name):
        return _vec_attr(self.t, name, self.loc())

    def sep(self, v):
        n = self.node('ShaderNodeSeparateXYZ')
        self.t.link(v, n.inputs[0])
        return n.outputs['X'], n.outputs['Y'], n.outputs['Z']

    def comb(self, x, y, z):
        n = self.node('ShaderNodeCombineXYZ')
        for s, v in zip(n.inputs, (x, y, z)):
            if isinstance(v, (int, float)):
                s.default_value = v
            else:
                self.t.link(v, s)
        return n.outputs[0]

    def mix(self, fac, a, b, blend='MIX'):
        return self.t.mix_rgb(fac, a, b, self.loc(), blend)

    def ss(self, x, a, b):
        return _ss(self.t, x, a, b, self.loc())

    def cmp(self, x, v):
        return _cmp(self.t, x, v, self.loc())

    def white(self, vec, w):
        n = self.node('ShaderNodeTexWhiteNoise', noise_dimensions='4D')
        self.t.link(vec, n.inputs['Vector'])
        if isinstance(w, (int, float)):
            n.inputs['W'].default_value = w
        else:
            self.t.link(w, n.inputs['W'])
        return n.outputs['Value']

    def noise(self, vec, scale, detail=4.0, distortion=0.0):
        n = self.node('ShaderNodeTexNoise')
        self.t.link(vec, n.inputs['Vector'])
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Distortion'].default_value = distortion
        return n.outputs['Fac']

    def obj(self):
        return self.node('ShaderNodeTexCoord').outputs['Object']

    def bsdf(self, base, rough, ecol, estr, metal=None, coat=None, spec=0.5):
        b = self.t.node('ShaderNodeBsdfPrincipled', (900, 300))
        self.t.link(base, b.inputs['Base Color'])
        for nm, v in (('Roughness', rough), ('Emission Color', ecol), ('Emission Strength', estr),
                      ('Metallic', metal), ('Coat Weight', coat)):
            if v is None:
                continue
            if isinstance(v, (int, float)):
                b.inputs[nm].default_value = v
            else:
                self.t.link(v, b.inputs[nm])
        b.inputs['Specular IOR Level'].default_value = spec
        _out(self.t, b.outputs[0], (1200, 300))
        return b


def _sel(P, part, items, default):
    """By part number: items [(part, colour or value), ...] over the default (mixes of 1 / 0 masks)."""
    out = default
    for v, c in items:
        out = P.mix(P.cmp(part, v), out, c)
    return out


def _self(P, part, items, default):
    out = default
    for v, x in items:
        out = P.madd(P.cmp(part, v), P.m('SUBTRACT', x, out), out)
    return out


def _done(m, palette):
    try:
        m.use_transparent_shadow = False
    except AttributeError:
        pass
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ GLYPHS (wo1fs)
def glyphs(name, palette='STEEL', glow=1.0):
    m = _new(name, 'GLYPHS')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.85)
    k = c['knobs']
    P = _P(t)
    wall = _rgb(t, 'MX Wall', '#17181a', P.loc())
    slab = _rgb(t, 'MX Slab', '#050607', P.loc())
    paver = _rgb(t, 'MX Paver', '#101112', P.loc())
    ux, uy, uz = P.sep(P.vattr('mx_uv'))                 # (the values come packed: EEVEE's attribute limit)
    lvl, hit, gl = P.sep(P.vattr('mx_gla'))
    on, rest, bright = P.sep(P.vattr('mx_glb'))
    scroll, sid, beat = P.sep(P.vattr('mx_glc'))
    part, face, shuf = P.sep(P.vattr('mx_gld'))
    vs = P.m('ADD', uy, scroll)
    cx, cy = P.m('FLOOR', ux), P.m('FLOOR', vs)
    gx6, gy8 = P.m('MULTIPLY', P.m('FRACT', ux), 6.0), P.m('MULTIPLY', P.m('FRACT', vs), 8.0)
    gx, gy = P.m('FLOOR', gx6), P.m('FLOOR', gy8)
    dfx, dfy = P.m('FRACT', gx6), P.m('FRACT', gy8)
    dot = P.m('MULTIPLY', P.m('MULTIPLY', P.m('LESS_THAN', gx, 4.5), P.m('LESS_THAN', gy, 6.5)),
              P.m('MULTIPLY', P.m('MULTIPLY', P.m('GREATER_THAN', dfx, 0.13), P.m('LESS_THAN', dfx, 0.87)),
                  P.m('MULTIPLY', P.m('GREATER_THAN', dfy, 0.11), P.m('LESS_THAN', dfy, 0.89))))
    cell = P.comb(cx, cy, sid)
    chg = P.m('LESS_THAN', P.white(cell, beat), shuf)                      # this glyph changes on this beat
    wsel = P.madd(chg, P.madd(beat, 7.31, 3.7), sid)
    bit = P.m('GREATER_THAN', P.white(P.comb(cx, cy, P.madd(gy, 5.0, gx)), wsel), 0.5)
    blank = P.m('LESS_THAN', P.white(P.comb(cx, cy, 91.0), sid), 0.1)
    on_dot = P.m('MULTIPLY', P.m('MULTIPLY', dot, bit), P.m('SUBTRACT', 1.0, blank))
    lit = P.m('LESS_THAN', uz, lvl)
    top = P.m('MULTIPLY', P.ss(uz, P.m('SUBTRACT', lvl, 0.07), lvl), lit)
    level = P.madd(lit, P.m('SUBTRACT', on, rest), rest)
    s = P.m('MULTIPLY', P.m('MULTIPLY', on_dot, P.m('MULTIPLY', face, P.cmp(part, 0))),
            P.m('MULTIPLY', P.madd(level, bright, hit), P.m('MULTIPLY', gl, k['MX Glow'])))
    col = P.mix(P.m('MINIMUM', P.madd(hit, 0.5, top), 1.0), k['MX Accent'], k['MX Hot'])
    o = P.obj()
    nz = P.noise(o, 3.0, 6.0)
    walls = P.mix(P.madd(nz, 0.8, -0.1), (0.04, 0.04, 0.045, 1.0), wall)
    br = P.node('ShaderNodeTexBrick', offset=0.5, offset_frequency=2, squash=1.0, squash_frequency=1)
    P.t.link(P.comb(ux, uy, 0.0), br.inputs['Vector'])
    br.inputs['Scale'].default_value = 1.0
    br.inputs['Mortar Size'].default_value = 0.02
    br.inputs['Brick Width'].default_value = 1.2
    br.inputs['Row Height'].default_value = 0.6
    mort = br.outputs['Fac']
    pv = P.mix(P.m('MULTIPLY', mort, 0.75), paver, (0.01, 0.01, 0.01, 1.0))
    # (v34, round 7: "make the floor a bit more hologramish" - MX Holo: the pavers a dark glass with a grid of light
    # on them, the hits' wave racing down it (the floor's mx_gla: its level, hit and fade))
    holo = _value(t, 'MX Holo', 0.0, P.loc())
    cell = _value(t, 'MX Holo Cell', 1.0, P.loc())

    def gridline(u, w):
        f = P.m('FRACT', u)
        return P.m('SUBTRACT', 1.0, P.ss(P.m('MINIMUM', f, P.m('SUBTRACT', 1.0, f)), 0.0, w))
    hu, hv = P.m('DIVIDE', ux, cell), P.m('DIVIDE', uy, cell)
    major = P.m('MAXIMUM', gridline(hu, 0.025), gridline(hv, 0.025))
    minor = P.m('MAXIMUM', gridline(P.m('MULTIPLY', hu, 4.0), 0.06), gridline(P.m('MULTIPLY', hv, 4.0), 0.06))
    grid = P.m('MAXIMUM', major, P.m('MULTIPLY', minor, 0.3))
    fl_on = P.m('MULTIPLY', P.cmp(part, 2), holo)
    fs = P.m('MULTIPLY', P.m('MULTIPLY', grid, P.madd(lvl, 0.6, P.madd(hit, 1.0, 0.18))),
             P.m('MULTIPLY', gl, k['MX Glow']))
    s = P.madd(fl_on, fs, s)
    col = P.mix(fl_on, col, P.mix(P.m('MINIMUM', P.m('MULTIPLY', hit, 0.5), 1.0), k['MX Accent'], k['MX Hot']))
    pv = P.mix(holo, pv, (0.004, 0.005, 0.006, 1.0))
    base = _sel(P, part, [(0, P.mix(face, walls, slab)), (2, pv)], walls)
    rpav = P.madd(mort, 0.5, 0.2)
    rough = _self(P, part, [(0, 0.45), (2, P.madd(holo, P.m('SUBTRACT', 0.12, rpav), rpav))], k['MX Roughness'])
    P.bsdf(base, rough, col, s, spec=0.4)
    return _done(m, palette)


# ------------------------------------------------------------------------------------ TVSET (wo1fs)
def tv_set(name, palette='STEEL', glow=1.0):
    m = _new(name, 'TVSET')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.45)
    k = c['knobs']
    P = _P(t)
    cab = _rgb(t, 'MX Cabinet', '#2a2b2e', P.loc())
    shelf = _rgb(t, 'MX Shelf', '#4a4d52', P.loc())
    conc = _rgb(t, 'MX Concrete', '#1d1e20', P.loc())
    green = _rgb(t, 'MX Phosphor', '#3dff7e', P.loc())
    blue = _rgb(t, 'MX No Signal', '#1b3dff', P.loc())
    trace = _rgb(t, 'MX Trace', '#a5ffcb', P.loc())
    peak = _rgb(t, 'MX Peak', '#ff5a3c', P.loc())          # (v35: the inspectors' hot segments and held peaks)
    ux, uy, kind = P.sep(P.vattr('mx_uv'))               # (the values come packed: EEVEE's attribute limit)
    power, burst, roll = P.sep(P.vattr('mx_tva'))
    frame, sid, part = P.sep(P.vattr('mx_tvb'))
    on, rest, gl = P.sep(P.vattr('mx_tvc'))
    lines, colp, off = P.sep(P.vattr('mx_tvd'))
    # the power: the picture's height falls to a line below Collapse, the line's length to a dot below Off
    pv = P.m('MAXIMUM', P.ss(power, off, colp), 0.014)
    ph = P.m('MAXIMUM', P.ss(power, 0.0, off), 0.012)
    ay, ax = P.m('ABSOLUTE', uy), P.m('ABSOLUTE', ux)
    hy, hx = P.m('MULTIPLY', pv, 0.5), P.m('MULTIPLY', ph, 0.5)
    inside = P.m('MULTIPLY', P.m('SUBTRACT', 1.0, P.ss(ay, P.m('SUBTRACT', hy, 0.006), P.m('ADD', hy, 0.006))),
                 P.m('SUBTRACT', 1.0, P.ss(ax, P.m('SUBTRACT', hx, 0.006), P.m('ADD', hx, 0.006))))
    vc = P.m('ADD', P.m('DIVIDE', uy, pv), 0.5)
    uc = P.m('ADD', P.m('DIVIDE', ux, ph), 0.5)
    boost = P.m('MINIMUM', P.m('DIVIDE', 1.0, P.m('SQRT', P.m('MAXIMUM', P.m('MULTIPLY', pv, ph), 0.04))), 5.0)
    vr = P.m('FRACT', P.m('ADD', vc, roll))
    # what each set shows
    # (v35, round 8: "do the regular static noise, in these the noise looks blocky": fine snow, a grain a pixel or
    # so at full HD, not blocks a scan line tall)
    stat = P.m('POWER', P.white(P.comb(P.m('FLOOR', P.m('MULTIPLY', uc, 300.0)), P.m('FLOOR', P.m('MULTIPLY', vr, 225.0)),
                                       sid), frame), 1.6)
    statc = P.comb(stat, stat, stat)
    bars = t.ramp(uc, [(0.0, (0.75, 0.75, 0.75, 1.0)), (1 / 7, (0.75, 0.75, 0.0, 1.0)), (2 / 7, (0.0, 0.75, 0.75, 1.0)),
                       (3 / 7, (0.0, 0.75, 0.0, 1.0)), (4 / 7, (0.75, 0.0, 0.75, 1.0)), (5 / 7, (0.75, 0.0, 0.0, 1.0)),
                       (6 / 7, (0.0, 0.0, 0.75, 1.0))], P.loc(), interp='CONSTANT').outputs['Color']
    dash = P.m('GREATER_THAN', P.white(P.comb(P.m('FLOOR', P.m('MULTIPLY', uc, 34.0)), P.m('FLOOR', P.m('MULTIPLY', vr,
                                                                                                         15.0)), sid),
                                       P.m('FLOOR', P.m('MULTIPLY', frame, 0.17))), 0.63)
    phos = P.mix(P.madd(dash, 0.7, 0.3), (0.0, 0.0, 0.0, 1.0), green)
    grid = P.m('MAXIMUM', P.m('LESS_THAN', P.m('FRACT', P.m('MULTIPLY', uc, 10.0)), 0.04),
               P.m('LESS_THAN', P.m('FRACT', P.m('MULTIPLY', vc, 8.0)), 0.05))
    scope = P.mix(P.madd(grid, 0.22, 0.06), (0.0, 0.0, 0.0, 1.0), green)
    blu = P.mix(P.madd(vc, 0.2, 0.8), (0.0, 0.0, 0.0, 1.0), blue)
    fall = P.mix(0.05, (0.0, 0.0, 0.0, 1.0), green)          # (v35: the spectrogram's dark glass)
    content = _sel(P, kind, [(1, statc), (2, bars), (3, blu), (4, scope), (5, phos), (6, scope), (7, scope),
                             (8, fall), (9, scope)], (0.0, 0.0, 0.0, 1.0))
    bl = P.m('MINIMUM', burst, 1.0)
    content = P.mix(bl, content, statc)
    content = P.mix(P.m('MULTIPLY', P.m('SUBTRACT', 1.0, pv), 0.7), content, (0.9, 0.95, 1.0, 1.0))
    scan = P.madd(P.m('COSINE', P.m('MULTIPLY', P.m('MULTIPLY', vr, lines), 2 * math.pi)), 0.22, 0.78)
    cx_ = P.m('MAXIMUM', P.m('SUBTRACT', ax, 0.43), 0.0)
    cy_ = P.m('MAXIMUM', P.m('SUBTRACT', ay, 0.43), 0.0)
    corner = P.m('SUBTRACT', 1.0, P.ss(P.m('SQRT', P.madd(cx_, cx_, P.m('MULTIPLY', cy_, cy_))), 0.055, 0.07))
    vig = P.m('MAXIMUM', P.m('SUBTRACT', 1.0, P.m('MULTIPLY', P.madd(ux, ux, P.m('MULTIPLY', uy, uy)), 1.1)), 0.0)
    alive = P.m('GREATER_THAN', P.m('ADD', kind, bl), 0.5)
    lev = P.madd(power, on, rest)
    s0 = P.m('MULTIPLY', P.m('MULTIPLY', P.m('MULTIPLY', inside, scan), P.m('MULTIPLY', corner, vig)),
             P.m('MULTIPLY', P.madd(lev, boost, P.m('MULTIPLY', bl, 1.5)), P.m('MULTIPLY', alive, gl)))
    s0 = P.m('MULTIPLY', s0, k['MX Glow'])
    s4 = P.m('MULTIPLY', P.m('MULTIPLY', gl, k['MX Glow']), 2.0)
    s = _self(P, part, [(0, s0), (4, s4)], 0.0)
    ecol = P.mix(P.cmp(part, 4), content, P.mix(P.m('MULTIPLY', burst, P.cmp(part, 4)), trace, peak))
    o = P.obj()
    nz = P.noise(o, 4.0, 6.0)
    concn = P.mix(P.madd(nz, 0.9, -0.15), (0.03, 0.03, 0.032, 1.0), conc)
    base = _sel(P, part, [(0, (0.012, 0.014, 0.014, 1.0)), (1, cab), (2, shelf), (3, concn), (4, (0.0, 0.0, 0.0, 1.0))],
                cab)
    rough = _self(P, part, [(0, 0.1), (2, 0.35), (3, 0.92)], k['MX Roughness'])
    metal = _self(P, part, [(2, 0.85)], 0.0)
    P.bsdf(base, rough, ecol, s, metal=metal, spec=0.5)
    return _done(m, palette)


# ------------------------------------------------------------------------------------ SORT (Bad Normals)
def pixel_sort(name, palette='STEEL', glow=1.0):
    m = _new(name, 'SORT')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.7)
    k = c['knobs']
    P = _P(t)
    cool = _rgb(t, 'MX Cool', '#3424ff', P.loc())
    stone = _rgb(t, 'MX Stone', '#4a4642', P.loc())
    steps = _value(t, 'MX Steps', 14.0, P.loc())
    part, hc, gl = P.attr('mx_part'), P.attr('mx_u'), P.attr('mx_glow')
    q = P.m('DIVIDE', P.m('FLOOR', P.m('MULTIPLY', hc, steps)), P.m('MAXIMUM', P.m('SUBTRACT', steps, 1.0), 1.0))
    col = P.mix(P.ss(q, 0.0, 0.5), cool, k['MX Accent'])
    col = P.mix(P.ss(q, 0.5, 1.0), col, k['MX Hot'])
    col = P.mix(P.m('MULTIPLY', c['val'], 0.45, clamp=True), col, k['MX Hot'])
    s = P.m('MULTIPLY', P.m('MULTIPLY', gl, k['MX Glow']), P.cmp(part, 0))
    # (v38, round 11 on the hand: "ensure it looks the same in terms of the pixel sorting" - MX Lit Streaks 1: his
    # streaks are the stone they hang from, lit like it, each the colour of its root (mx_root), a little brighter
    # toward the tip (his +0.122 from 0.62 of the way down, squared); only a trace of light of their own)
    lit = _value(t, 'MX Lit Streaks', 0.0, P.loc())
    is_streak = P.cmp(part, 0)
    where = P.t.mix_rgb(is_streak, P.obj(), P.vattr('mx_root'), P.loc())
    nz = P.noise(where, 5.0, 8.0)
    stone_d = _rgb(t, 'MX Stone Dark', '#272727', P.loc())    # (v37: the stone's veins - his pale hand's #8e8983)
    st = P.mix(P.madd(nz, 1.0, -0.2), stone_d, stone)
    tip = P.m('POWER', P.ss(c['age'], 0.62, 1.0), 2.0)
    st_tip = P.mix(P.m('MULTIPLY', P.m('MULTIPLY', tip, 0.122 * 4.0), is_streak), st, (1.0, 1.0, 1.0, 1.0))
    base = P.mix(P.cmp(part, 1), P.mix(lit, (0.0, 0.0, 0.0, 1.0), st_tip), st)
    s = P.m('MULTIPLY', s, P.madd(lit, -0.85, 1.0))
    P.bsdf(base, k['MX Roughness'], col, s, spec=0.3)
    return _done(m, palette)


# ------------------------------------------------------------------------------------ EYE (MTR)
def eye(name, palette='STEEL', glow=1.0):
    m = _new(name, 'EYE')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=2.2, fade=0.0, rough=0.5)
    k = c['knobs']
    P = _P(t)
    sclera = _rgb(t, 'MX Sclera', '#9a948c', P.loc())
    vein = _rgb(t, 'MX Vein Color', '#7d0f12', P.loc())
    iris = _rgb(t, 'MX Iris', '#07090b', P.loc())
    vglow = _value(t, 'MX Vein Glow', 0.0, P.loc())
    wet = _value(t, 'MX Wet', 1.0, P.loc())
    part, gl, kick = P.attr('mx_part'), P.attr('mx_glow'), P.attr('mx_kick')
    ir = P.attr('mx_iris')
    qv = P.vattr('mx_q')
    qx, qy, qz = P.sep(qv)
    r = P.m('SQRT', P.madd(qx, qx, P.m('MULTIPLY', qz, qz)))
    front = P.m('LESS_THAN', qy, 0.0)
    in_iris = P.m('MULTIPLY', P.m('SUBTRACT', 1.0, P.ss(r, P.m('SUBTRACT', ir, 0.012), P.m('ADD', ir, 0.012))), front)
    limbal = P.m('MULTIPLY', P.m('MULTIPLY', P.ss(r, P.m('SUBTRACT', ir, 0.06), ir),
                                 P.m('SUBTRACT', 1.0, P.ss(r, ir, P.m('ADD', ir, 0.05)))), front)
    nz = P.node('ShaderNodeTexNoise')
    P.t.link(qv, nz.inputs['Vector'])
    nz.inputs['Scale'].default_value = 5.0
    nz.inputs['Detail'].default_value = 8.0
    nz.inputs['Distortion'].default_value = 1.2
    ridge = P.m('SUBTRACT', 1.0, P.m('ABSOLUTE', P.madd(nz.outputs['Fac'], 2.0, -1.0)))
    weight = P.ss(qy, -0.85, -0.3)
    vl = P.m('MULTIPLY', P.ss(ridge, 0.9, 0.975), weight)
    base = P.mix(P.m('MULTIPLY', vl, 0.85), sclera, vein)
    base = P.mix(in_iris, base, iris)
    base = P.mix(P.m('MULTIPLY', limbal, 0.85), base, (0.0, 0.0, 0.0, 1.0))
    base = _sel(P, part, [(0, (0.0, 0.0, 0.0, 1.0)), (3, (0.0, 0.0, 0.0, 1.0))], base)
    sv = P.m('MULTIPLY', P.m('MULTIPLY', vl, P.madd(kick, 1.0, 0.15)), P.m('MULTIPLY', vglow, gl))
    sf = P.m('MULTIPLY', gl, k['MX Glow'])
    s = _self(P, part, [(0, sf), (1, sv)], 0.0)
    ecol = P.mix(P.cmp(part, 1), c['color'], vein)
    rough = _self(P, part, [(1, P.madd(wet, -0.42, 0.5)), (3, 0.03)], k['MX Roughness'])
    coat = _self(P, part, [(1, wet), (3, 1.0)], 0.0)
    P.bsdf(base, rough, ecol, s, coat=coat, spec=0.6)
    return _done(m, palette)


# ------------------------------------------------------------------------------------ registry
for _k, _fn, _lab, _desc in (
        ('GLYPHS', glyphs, 'Glyph Walls', 'wo1fs: glyphs of 5 x 7 dots crawling down dark columns, lit from the street '
                                          'up to the band\'s level, the top white-hot; dark concrete, wet pavers'),
        ('TVSET', tv_set, 'TV Sets', 'wo1fs: tube screens showing static, colour bars, no-signal blue, a scope or '
                                     'green phosphor on scan lines, collapsing to a line and a dot as their power '
                                     'falls; dark cabinets, metal shelves, concrete'),
        ('SORT', pixel_sort, 'Pixel Sort', 'Bad Normals: streaks in bands of colour by the height they hang from, in '
                                           'steps like sorted pixels; the stone dark'),
        ('EYE', eye, 'Fibre Eye', 'MTR: glowing fibres over a wet veined eyeball, the iris dark under them, the pupil '
                                  'black')):
    surfaces.BUILDERS[_k] = _fn
    if not any(k == _k for k, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab
for _nm, _lab in (('MX Wall', 'Walls'), ('MX Slab', 'Column Faces'), ('MX Paver', 'Pavers'), ('MX Cabinet', 'Cabinets'),
                  ('MX Shelf', 'Shelves'), ('MX Concrete', 'Concrete'), ('MX Phosphor', 'Phosphor'),
                  ('MX No Signal', 'No Signal'), ('MX Trace', 'Scope Trace'), ('MX Cool', 'Cool'), ('MX Stone', 'Stone'),
                  ('MX Sclera', 'Eye White'), ('MX Vein Color', 'Veins'), ('MX Iris', 'Iris'),
                  ('MX Peak', 'Meter Peaks')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_COLORS):
        surfaces.EXTRA_COLORS.append((_nm, _lab))
for _nm, _lab in (('MX Steps', 'Sort Steps'), ('MX Vein Glow', 'Vein Glow'), ('MX Wet', 'Wet Coat'),
                  ('MX Holo', 'Hologram Floor'), ('MX Holo Cell', 'Floor Grid')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_VALUES):
        surfaces.EXTRA_VALUES.append((_nm, _lab))
