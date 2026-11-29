"""v43 surfaces: the Fusions' drawing techniques as Mixxer surfaces (round 15: "blend the techniques learned from the
2 rather than just doing the 2 over the top of each other"). Each draws what a Mixxer visualizer stores - its cells,
its bands (mx_lvl), the hits racing down it (mx_hit), its fade (mx_glow) - the way one of the Fusions draws its own
world, so a favourite's motion and music get a Fusion's look in one piece. Registered with surfaces.py (KINDS, LABEL,
BUILDERS) like the others.

  LEADLIGHT  Leadlight's stained glass (the V&A's leaded window) on a visualizer's cells (mx_uv): every cell a
             rosette - a pale medallion, twelve petals in two glasses by turns, a border of deep glass in eight
             pieces - cut by round lead cames, the glass streaked and painted darker by the leads, lit from behind:
             the light coming through is the music (the band of its place, the hits racing down it)
  DAMASK     Jacquard's damask on a visualizer's cells: a satin of warp threads where the band of its place is loud
             (the figure) and a satin of weft where it is quiet (the ground), so the cloth is the song woven - each
             ring a pass of the weft, its spectrum the punched card; round threads catching the light on their
             crowns, a gold weft every so many passes, the hits a sheen racing down the cloth
  CLOISONNE  Cloisonne's gold wires and enamel on a visualizer's cells (the HUD's): a gold wire round every cell and
             finer ones inside many (a ring, a square, a diagonal, quarters - the wells at every size), the cells
             filled with enamel in five colours, polished flush, each glowing with its band and flashing with the hits
  MAKIE      Lacquer's maki-e on a land's contour lines: black lacquer, gold dust thick along every contour line and
             thinning between them, coarse flakes in it flashing each at its own moment and on the hits, red lacquer
             on the heights, the gold glowing with the music
  SOAPFILM   Membrane's soap film on fibres: each fibre's colour the light its film reflects by thin-film
             interference, the film as thick as its band is loud (so the colours run through the orders with the
             music), thinning toward the tips, brightest seen edge-on, the pulses running out along it
  PAPERCUT   Papercut's stacked sheets on a land: a sheet of coloured paper to every metre of height, deep at the
             bottom of the stack to pale at the top, each sheet's cut edge (a contour) showing the paper's pale core
             and throwing a soft shadow on the sheet below, paper grain, lit by the rig; the music glows along the
             cut edges
  SHELLS     Halo's shells of light for wisps: light with nothing behind it, each wisp the colour of the shell (the
             torus) it flies on, from the inmost to the outmost, white-hot where it is loud
  GUILLOCHE  Guilloche's engine-turned dial under translucent enamel: rings cut by a rose engine (each a circle with
             waves in it, five grooves to a ring, every ring a few degrees further round), two passes forward and
             back with the deeper groove winning, so the lines weave into a lattice; V-grooves throwing the light back
             in bands across the dial; the enamel deeper in the grooves, glowing with the light the visualizer
             carries (the Guilloche Dial: the Core Ring's ripple)
  AZULEJO    Azulejo's tin-glazed pattern tiles on a sleeve's cells (one tile a cell), each tile a quarter of a pattern
             that only comes together when they are laid - flowers, quatrefoils and diamonds on the inmost wall,
             overlapping circles on the next, eight-pointed stars on the outmost (mx_layer) - cobalt brushwork and a
             paler wash on white glaze, grout between; the painting glows with its band, the hits heat the tiles
"""
import math

import bpy

from . import surfaces
from .surfaces import _T, _core, _new, _out, _rgb

TAU = 2.0 * math.pi


# ------------------------------------------------------------------------------------ math that reads like math
class X:
    """A shader socket that takes + - * / ** with numbers and other X's (each a Math node)."""
    __slots__ = ('S', 's')

    def __init__(self, S, s):
        self.S, self.s = S, s

    def __add__(a, b):
        return a.S.m('ADD', a, b)

    def __radd__(a, b):
        return a.S.m('ADD', b, a)

    def __sub__(a, b):
        return a.S.m('SUBTRACT', a, b)

    def __rsub__(a, b):
        return a.S.m('SUBTRACT', b, a)

    def __mul__(a, b):
        return a.S.m('MULTIPLY', a, b)

    def __rmul__(a, b):
        return a.S.m('MULTIPLY', b, a)

    def __truediv__(a, b):
        return a.S.m('DIVIDE', a, b)

    def __rtruediv__(a, b):
        return a.S.m('DIVIDE', b, a)

    def __pow__(a, b):
        return a.S.m('POWER', a, b)

    def __neg__(a):
        return a.S.m('MULTIPLY', a, -1.0)


class S:
    """Node helpers for one material: math (X), attributes, knobs, colours, textures; nodes laid out in columns."""

    def __init__(self, t, x0=-4200, y0=2600):
        self.t, self.i, self.x0, self.y0 = t, 0, x0, y0

    def loc(self):
        i = self.i
        self.i += 1
        return (self.x0 + (i // 30) * 190, self.y0 - (i % 30) * 64)

    @staticmethod
    def sock(v):
        return v.s if isinstance(v, X) else v

    def _in(self, sock, v):
        v = self.sock(v)
        if isinstance(v, bpy.types.NodeSocket):
            self.t.link(v, sock)
        elif isinstance(v, (tuple, list)):
            sock.default_value = tuple(v) if len(sock.default_value) == len(v) else tuple(v) + (1.0,)
        else:
            sock.default_value = float(v)

    def m(self, op, a, b=None, c=None):
        n = self.t.node('ShaderNodeMath', self.loc(), operation=op)
        for i, v in enumerate((a, b, c)):
            if v is not None:
                self._in(n.inputs[i], v)
        return X(self, n.outputs[0])

    # -- functions
    def sin(self, a):
        return self.m('SINE', a)

    def cos(self, a):
        return self.m('COSINE', a)

    def abs(self, a):
        return self.m('ABSOLUTE', a)

    def floor(self, a):
        return self.m('FLOOR', a)

    def fract(self, a):
        return self.m('FRACT', a)

    def sqrt(self, a):
        return self.m('SQRT', self.max(a, 0.0))

    def exp(self, a):
        return self.m('EXPONENT', a)

    def min(self, a, b):
        return self.m('MINIMUM', a, b)

    def max(self, a, b):
        return self.m('MAXIMUM', a, b)

    def mod(self, a, b):
        return self.m('FLOORED_MODULO', a, b)

    def atan2(self, y, x):
        return self.m('ARCTAN2', y, x)

    def lt(self, a, b):
        return self.m('LESS_THAN', a, b)

    def gt(self, a, b):
        return self.m('GREATER_THAN', a, b)

    def eq(self, a, b, eps=0.5):
        return self.m('COMPARE', a, b, eps)

    def clamp(self, a, lo=0.0, hi=1.0):
        return self.min(self.max(a, lo), hi)

    def mix(self, f, a, b):
        """a + (b - a) f (numbers or X's)."""
        if not isinstance(a, X) and not isinstance(b, X):
            return self.m('MULTIPLY_ADD', f, float(b) - float(a), float(a))
        return self.m('MULTIPLY_ADD', f, b - a, a)

    def smooth(self, e0, e1, x):
        """0 below e0, 1 above e1, smoothstep between (e0 > e1 gives the falling step)."""
        mr = self.t.node('ShaderNodeMapRange', self.loc(), interpolation_type='SMOOTHSTEP', clamp=True)
        self._in(mr.inputs['Value'], x)
        self._in(mr.inputs['From Min'], e0)
        self._in(mr.inputs['From Max'], e1)
        return X(self, mr.outputs['Result'])

    def hash(self, a, b=0.0, c=0.0):
        """A random number 0..1 for integer-ish inputs (White Noise on (a, b, c))."""
        n = self.t.node('ShaderNodeTexWhiteNoise', self.loc(), noise_dimensions='3D')
        self._in(n.inputs['Vector'], self.vec(a, b, c))
        return X(self, n.outputs['Value'])

    # -- vectors
    def vec(self, x, y, z=0.0):
        n = self.t.node('ShaderNodeCombineXYZ', self.loc())
        for s_, v in zip(('X', 'Y', 'Z'), (x, y, z)):
            self._in(n.inputs[s_], v)
        return n.outputs[0]

    def sep(self, v):
        n = self.t.node('ShaderNodeSeparateXYZ', self.loc())
        self._in(n.inputs[0], v)
        return X(self, n.outputs['X']), X(self, n.outputs['Y']), X(self, n.outputs['Z'])

    # -- inputs
    def attr(self, name):
        a = self.t.node('ShaderNodeAttribute', self.loc())
        a.attribute_type, a.attribute_name = 'GEOMETRY', name
        return X(self, a.outputs['Fac'])

    def vattr(self, name):
        a = self.t.node('ShaderNodeAttribute', self.loc())
        a.attribute_type, a.attribute_name = 'GEOMETRY', name
        return a.outputs['Vector']

    def val(self, name, v):
        n = self.t.node('ShaderNodeValue', self.loc())
        n.name = n.label = name
        n.outputs[0].default_value = v
        return X(self, n.outputs[0])

    def rgb(self, name, hx):
        return _rgb(self.t, name, hx, self.loc())

    def view_distance(self):
        n = self.t.node('ShaderNodeCameraData', self.loc())
        return X(self, n.outputs['View Distance'])

    def facing(self, blend=0.5):
        n = self.t.node('ShaderNodeLayerWeight', self.loc())
        n.inputs['Blend'].default_value = blend
        return X(self, n.outputs['Facing'])

    def noise(self, v, scale=1.0, detail=2.0, rough=0.5, w=None, distortion=0.0):
        n = self.t.node('ShaderNodeTexNoise', self.loc(), noise_dimensions='4D' if w is not None else '3D')
        self._in(n.inputs['Vector'], v)
        self._in(n.inputs['Scale'], scale)
        self._in(n.inputs['Detail'], detail)
        self._in(n.inputs['Roughness'], rough)
        self._in(n.inputs['Distortion'], distortion)
        if w is not None:
            self._in(n.inputs['W'], w)
        return X(self, n.outputs['Fac'])

    # -- colours (sockets)
    def cmix(self, f, a, b):
        return self.t.mix_rgb(self.sock(f), self.sock(a), self.sock(b), self.loc())

    def cscale(self, c, f):
        n = self.t.node('ShaderNodeVectorMath', self.loc(), operation='SCALE')
        self._in(n.inputs[0], c)
        self._in(n.inputs['Scale'], f)
        return n.outputs[0]

    def cadd(self, a, b):
        n = self.t.node('ShaderNodeVectorMath', self.loc(), operation='ADD')
        self._in(n.inputs[0], a)
        self._in(n.inputs[1], b)
        return n.outputs[0]

    def cmul(self, a, b):
        n = self.t.node('ShaderNodeVectorMath', self.loc(), operation='MULTIPLY')
        self._in(n.inputs[0], a)
        self._in(n.inputs[1], b)
        return n.outputs[0]


def _emit_only(t, m, col, strength, palette):
    em = t.node('ShaderNodeEmission', (2600, 300))
    t.link(S.sock(col), em.inputs['Color'])
    t.link(S.sock(strength), em.inputs['Strength'])
    _out(t, em.outputs[0], (2900, 300))
    m.surface_render_method = 'DITHERED'
    try:
        m.use_transparent_shadow = False
    except AttributeError:
        pass
    m['mx_palette'] = palette
    return m


def _light(s, c, rest_k, band_k, hit_k, gate=None):
    """The light through a surface, as the visualizers store it: 'MX Glow' x mx_glow (the fade, the drop) x
    (Rest x mx_rest + band x mx_lvl + hits x mx_hit). gate (lo, hi): the band through a smoothstep, so only the
    loud bands light up fully."""
    k = c['knobs']
    gl = s.max(s.attr('mx_glow'), 0.0)
    lv = s.clamp(s.attr('mx_lvl'), 0.0, 1.3)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 4.0)
    lvb = s.smooth(gate[0], gate[1], lv) if gate else lv
    body = s.attr('mx_rest') * rest_k + lvb * band_k + hit * hit_k
    return X(s, k['MX Glow']) * gl * body, lv, hit


# ------------------------------------------------------------------------------------ LEADLIGHT (Leadlight)
def leadlight(name, palette='STEEL', glow=1.0):
    """Each cell of mx_uv a rosette window (cell coordinates p = fract - 0.5, r, angle): the medallion r < 'MX
    Medallion' (0.15) in 'MX Pale', 'MX Petals' (12) petals out to 'MX Petal Ring' (0.4) in 'MX Accent' and 'MX Red' by
    turns (swapped in every other cell), the border in 'MX Deep' cut in eight by leads to the corners and the sides.
    Lead cames 'MX Lead Width' (0.03 of a cell) along the cell's edge, both circles and between the petals: 'MX Lead',
    rounded (a soft highlight on the crown). The glass streaked (a noise stretched round the tunnel), each piece a
    little lighter or darker, painted darker near the leads (the painter's matting) and with a dark rib down every
    petal and a ring in the medallion (the grisaille lines). The light through it: 'MX Glow' x mx_glow x ('MX Back
    Light' 0.35 x Rest + 'MX Band Light' 1.2 x the band + 'MX Hit Light' 1.0 x the hits racing down)."""
    m = _new(name, 'LEADLIGHT')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.3)
    k = c['knobs']
    s = S(t)
    red = s.rgb('MX Red', '#c4143a')
    pale = s.rgb('MX Pale', '#ffe2a8')
    deep = s.rgb('MX Deep', '#0b2a9c')
    lead_c = s.rgb('MX Lead', '#08080a')
    lw = s.val('MX Lead Width', 0.03)
    petals = s.val('MX Petals', 12.0)
    r1 = s.val('MX Medallion', 0.15)
    r2 = s.val('MX Petal Ring', 0.40)
    back_k = s.val('MX Back Light', 0.35)
    band_k = s.val('MX Band Light', 1.2)
    hit_k = s.val('MX Hit Light', 1.0)
    ux, uy, _uz = s.sep(s.vattr('mx_uv'))
    cx, cy = s.floor(ux), s.floor(uy)
    px, py = s.fract(ux) - 0.5, s.fract(uy) - 0.5
    ax, ay = s.abs(px), s.abs(py)
    r = s.sqrt(px * px + py * py)
    a01 = s.atan2(py, px) / TAU + 0.5
    sec = s.floor(a01 * petals)
    fa = s.fract(a01 * petals)
    in_med = s.lt(r, r1)
    in_ring = s.gt(r, r1) * s.lt(r, r2)
    out_ring = s.gt(r, r2)
    # the leads: distances (cell units) to each line, the lines beyond their pieces pushed far away
    d_edge = 0.5 - s.max(ax, ay)
    d_c1 = s.abs(r - r1)
    d_c2 = s.abs(r - r2)
    d_rad = r * s.min(fa, 1.0 - fa) * (TAU / 12.0) * (12.0 / petals) + (1.0 - in_ring) * 9.0
    d_diag = s.abs(ax - ay) * 0.7071 + (1.0 - out_ring) * 9.0
    d_axis = s.min(ax, ay) + (1.0 - out_ring) * 9.0
    d_lead = s.min(s.min(s.min(d_edge, d_c1), s.min(d_c2, d_rad)), s.min(d_diag, d_axis))
    half = lw * 0.5
    lead = 1.0 - s.smooth(half - 0.004, half + 0.004, d_lead)
    crown = s.sqrt(1.0 - s.clamp(d_lead / s.max(half, 0.001), 0.0, 1.0) ** 2.0)
    # the pieces: which glass
    swap = s.mod(cx + cy, 2.0)
    odd = s.mod(sec, 2.0)
    pick = s.abs(odd - swap)                                   # (0: accent, 1: red; swapped cell by cell)
    petal_c = s.cmix(pick, X(s, k['MX Accent']), red)
    glass = s.cmix(in_ring, deep, petal_c)
    glass = s.cmix(in_med, glass, pale)
    # each piece a little lighter or darker; the glass streaked round the tunnel; painted darker by the leads
    piece = s.floor(in_med * 1.0 + in_ring * (2.0 + sec) + out_ring * (40.0 + s.floor(s.atan2(py, px) / (TAU / 8.0))))
    tone = s.hash(cx, cy, piece) * 0.4 + 0.8
    streak = s.noise(s.vec(ux * 2.5, uy * 18.0, piece * 0.37), scale=1.0, detail=3.0, rough=0.55) * 0.6 + 0.7
    matting = s.smooth(0.0, 0.09, d_lead) * 0.6 + 0.4
    rib = (1.0 - s.smooth(0.006, 0.016, s.abs(fa - 0.5) * r * (TAU / petals))) * in_ring * \
        s.smooth(0.0, 0.05, r - r1) * s.smooth(0.0, 0.05, r2 - r)
    mring = (1.0 - s.smooth(0.006, 0.014, s.abs(r - r1 * 0.55))) * in_med
    paint = 1.0 - (rib + mring) * 0.75
    dens = s.mix(in_ring, 0.5, 1.0) + in_med * 0.2                # (the deep border glass lets less through)
    lum = tone * streak * matting * paint * dens
    light, lv, hit = _light(s, c, back_k, band_k, hit_k, gate=(0.25, 1.1))
    # (the hot glass toward white where the light is strong)
    glass = s.cmix(s.smooth(1.4, 4.0, hit + lv), glass, s.cmix(0.55, glass, X(s, k['MX Hot'])))
    col = s.cmix(lead, s.cscale(glass, lum), s.cscale(lead_c, 1.0))
    # the lead's crown catches a little of the light coming through beside it
    strength = light * (1.0 - lead) + light * lead * crown * 0.06
    return _emit_only(t, m, col, strength, palette)


# ------------------------------------------------------------------------------------ DAMASK (Jacquard)
def damask(name, palette='STEEL', glow=1.0):
    """'MX Threads' (22) warp and weft threads to a cell of mx_uv. Where the band of the place (mx_lvl) is over 'MX
    Figure' (0.32) the warp lies on top - a five-end satin of the warp, tied down once in five on a step of three -
    and elsewhere the weft (a satin of the weft on a step of two): the figure in 'MX Accent' threads running along
    the tunnel, the ground in 'MX Weft' threads running round it. Each thread round: a crown of light along it
    (sqrt of a sine across it), dark in the gaps between threads; a gold weft ('MX Gold') two passes in every 'MX
    Gold Every' (36). The threads blend into their mean far off (8 to 16 m), so the far cloth never shimmers. The
    light: 'MX Glow' x mx_glow x (Rest x 'MX Back Light' 0.5 + the band x 'MX Band Light' 0.6 + the hits x 'MX Hit
    Light' 1.4, the hits as a sheen on the crowns)."""
    m = _new(name, 'DAMASK')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.4)
    k = c['knobs']
    s = S(t)
    weft_c = s.rgb('MX Weft', '#2a0f4a')
    gold_c = s.rgb('MX Gold', '#ffb43a')
    nthr = s.val('MX Threads', 22.0)
    fig_t = s.val('MX Figure', 0.32)
    gold_every = s.val('MX Gold Every', 36.0)
    back_k = s.val('MX Back Light', 0.5)
    band_k = s.val('MX Band Light', 0.6)
    hit_k = s.val('MX Hit Light', 1.4)
    ux, uy, _uz = s.sep(s.vattr('mx_uv'))
    wu, wv = ux * nthr, uy * nthr
    i, j = s.floor(wu), s.floor(wv)                     # (warp i runs along the tunnel, weft j round it)
    fu, fv = s.fract(wu), s.fract(wv)
    light, lv, hit = _light(s, c, back_k, band_k, 0.0)
    figure = s.smooth(fig_t - 0.04, fig_t + 0.04, lv)
    tie_w = s.eq(s.mod(i * 3.0 + j, 5.0), 0.0, 0.25)     # (warp satin: the warp dives under one weft in five)
    tie_f = s.eq(s.mod(i + j * 2.0, 5.0), 0.0, 0.25)     # (weft satin: the weft under one warp in five)
    warp_top = s.mix(figure, tie_f, 1.0 - tie_w)
    # the crowns: across the warp is fu, across the weft fv; the gaps between threads dark
    cw = s.sqrt(s.sin(fu * math.pi))
    cf = s.sqrt(s.sin(fv * math.pi))
    crown = s.mix(warp_top, cf, cw)
    far = s.smooth(8.0, 16.0, s.view_distance())
    crown = s.mix(far, crown, 0.62)
    gold = s.lt(s.mod(j, gold_every), 2.0) * (1.0 - warp_top)
    thread = s.cmix(warp_top, weft_c, X(s, k['MX Accent']))
    thread = s.cmix(gold, thread, gold_c)
    sheen = s.cmix(s.smooth(0.6, 3.0, hit * crown), thread, X(s, k['MX Hot']))
    col = s.cscale(sheen, crown)
    strength = light * (warp_top * 0.6 + 0.55 + gold * 0.8) + X(s, k['MX Glow']) * s.max(
        s.attr('mx_glow'), 0.0) * hit * hit_k * crown
    return _emit_only(t, m, col, strength, palette)


def _lit(t, m, base, rough, coat, metal, em_col, em_str, palette, normal=None, alpha=None):
    """A Principled surface (lit by the rig) with its own light added: the crafted pieces, metal and lacquer.
    (v44: alpha - how much of it is there; the rest see-through)"""
    p = t.node('ShaderNodeBsdfPrincipled', (2600, 300))
    t.link(S.sock(base), p.inputs['Base Color'])
    vals = (('Roughness', rough), ('Coat Weight', coat), ('Metallic', metal), ('Emission Strength', em_str))
    if alpha is not None:
        vals += (('Alpha', alpha),)
    for nm, v in vals:
        v = S.sock(v)
        if isinstance(v, bpy.types.NodeSocket):
            t.link(v, p.inputs[nm])
        else:
            p.inputs[nm].default_value = float(v)
    t.link(S.sock(em_col), p.inputs['Emission Color'])
    p.inputs['Coat Roughness'].default_value = 0.04
    if normal is not None:
        t.link(normal, p.inputs['Normal'])
    _out(t, p.outputs[0], (2900, 300))
    m.surface_render_method = 'DITHERED'
    try:
        m.use_transparent_shadow = False
    except AttributeError:
        pass
    m['mx_palette'] = palette
    return m


def _bump(s, height, strength=0.4, distance=0.02):
    b = s.t.node('ShaderNodeBump', s.loc())
    s._in(b.inputs['Height'], height)
    b.inputs['Strength'].default_value = strength
    b.inputs['Distance'].default_value = distance
    return b.outputs['Normal']


# ------------------------------------------------------------------------------------ CLOISONNE (Cloisonne)
def cloisonne(name, palette='GOLD', glow=1.0):
    """Cells of mx_uv (p = fract - 0.5) as Cloisonne's wells: four gold wires one inside another in every cell -
    squares at 0.5 (the cell's edge), 0.36, 0.24 and 0.14 of it (circles in a HUD ring cell, mx_kind 1, its floor
    quartered), each wire finer than the last ('MX Wire Width' 0.09 of a cell at the edge) - and enamel between them, each
    step in darker as the well goes down ('MX Accent' the turquoise of old cloisonne, the second step 'MX Enamel 2'
    in a share of the cells), the floor of every well its own colour of four ('MX Enamel 1'..'MX Enamel 4') and the
    brightest. Polished flush (coat, roughness 0.12). The enamel glows with the light: 'MX Glow' x mx_glow x (Rest x
    'MX Back Light' 0.08 + the band x 'MX Band Light' 1.0, through a smoothstep 0.4..1.2 so only the loud cells
    light + the hits x 'MX Hit Light' 1.0), the floors most, a lit panel (mx_kind 2) all through; the gold 'MX Gold'
    metal (roughness 0.22), glowing a little and flashing with the hits."""
    m = _new(name, 'CLOISONNE')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.12)
    k = c['knobs']
    s = S(t)
    e1, e2 = s.rgb('MX Enamel 1', '#b3281f'), s.rgb('MX Enamel 2', '#173a9c')
    e3, e4 = s.rgb('MX Enamel 3', '#efe6cc'), s.rgb('MX Enamel 4', '#d9a21a')
    gold = s.rgb('MX Gold', '#ffbf47')
    ww = s.val('MX Wire Width', 0.09)
    back_k = s.val('MX Back Light', 0.08)
    band_k = s.val('MX Band Light', 1.0)
    hit_k = s.val('MX Hit Light', 1.0)
    ux, uy, _uz = s.sep(s.vattr('mx_uv'))
    cx, cy = s.floor(ux), s.floor(uy)
    px, py = s.fract(ux) - 0.5, s.fract(uy) - 0.5
    ax, ay = s.abs(px), s.abs(py)
    r = s.sqrt(px * px + py * py)
    kind = s.attr('mx_kind')
    ringc = s.eq(kind, 1.0, 0.25)
    panel = s.eq(kind, 2.0, 0.25)
    mx_ = s.mix(ringc, s.max(ax, ay), r * 1.15)               # (the well's shape: square, or round in a ring cell)
    wire = None
    crown = None
    for size, wk in ((0.5, 1.0), (0.36, 0.75), (0.24, 0.6), (0.14, 0.45)):
        half = ww * (0.5 * wk)
        d = s.abs(mx_ - size) if size < 0.5 else 0.5 - s.max(ax, ay)
        wi = 1.0 - s.smooth(half - 0.005, half + 0.005, d)
        cr = s.sqrt(1.0 - s.clamp(d / half, 0.0, 1.0) ** 2.0) * wi
        wire = wi if wire is None else s.max(wire, wi)
        crown = cr if crown is None else s.max(crown, cr)
    quart = ringc * s.lt(r, 0.12) * (1.0 - s.smooth(0.008, 0.016, s.min(ax, ay)))
    wire = s.max(wire, quart)
    crown = s.max(crown, quart * 0.8)
    step = s.lt(mx_, 0.36) + s.lt(mx_, 0.24) + s.lt(mx_, 0.14)    # (0 the rim of the well .. 3 its floor)
    rnd = s.hash(cx, cy, 5.0)
    second = s.cmix(s.lt(rnd, 0.35), X(s, k['MX Accent']), e2)
    walls = s.cmix(s.gt(step, 0.5), X(s, k['MX Accent']), second)
    pick = s.floor(s.hash(cx, cy, 9.0) * 4.0)
    floor_c = s.cmix(s.eq(pick, 1.0, 0.25), e1, e2)
    floor_c = s.cmix(s.eq(pick, 2.0, 0.25), floor_c, e3)
    floor_c = s.cmix(s.eq(pick, 3.0, 0.25), floor_c, e4)
    is_floor = s.gt(step, 2.5)
    enamel = s.cmix(is_floor, walls, floor_c)
    deep = s.mix(is_floor, 1.0 - step * 0.22, 1.0)                # (each step down a little darker; the floor lit)
    cloud = s.noise(s.vec(ux * 3.0, uy * 3.0, step), scale=2.0, detail=3.0) * 0.3 + 0.85
    light, lv, hit = _light(s, c, back_k, band_k, hit_k, gate=(0.4, 1.2))
    glow_e = light * cloud * deep * s.mix(is_floor, 0.55, 1.6) * s.mix(panel, 1.0, 1.8)
    glow_w = light * 0.1 + X(s, k['MX Glow']) * s.max(s.attr('mx_glow'), 0.0) * hit * 0.45
    base = s.cmix(wire, s.cscale(enamel, 0.2), gold)
    em = s.cmix(wire, s.cscale(enamel, cloud), gold)
    strength = s.mix(wire, glow_e, glow_w * crown)
    nrm = _bump(s, crown, strength=0.6, distance=0.03)
    return _lit(t, m, base, s.mix(wire, 0.12, 0.22), s.mix(wire, 1.0, 0.0), wire, em, strength, palette, nrm)


# ------------------------------------------------------------------------------------ MAKIE (Lacquer)
def makie(name, palette='GOLD', glow=1.0):
    """The land's contour lines (mx_h x 'MX Lines' + 0.5, as Isolines; the distance from the nearest line in metres
    on the ground by the slope mx_slope) as gold dust: its density a bell 'MX Spread' (0.35 m) wide round each line,
    and a thin dusting between ('MX Dusting' 0.06); fine grains (a Voronoi of 'MX Grains' 260 cells a metre on the
    land's own place, a grain where its random number is under the density) and coarse flakes (one cell in five of a
    Voronoi of 45, under the density x 0.5), each flake flashing at its own moment (a sine of mx_ph and its number)
    and on the hits. Black lacquer ('MX Lacquer') glossy under a coat, red lacquer ('MX Red') on the heights (mx_hill
    over 0.62). The gold 'MX Gold' metal, glowing: 'MX Glow' x mx_glow x (0.25 + the value), the flakes 3 times."""
    m = _new(name, 'MAKIE')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.08)
    k = c['knobs']
    s = S(t)
    lac = s.rgb('MX Lacquer', '#070505')
    red = s.rgb('MX Red', '#5c0b0b')
    gold = s.rgb('MX Gold', '#ffc35a')
    dens_n = s.val('MX Lines', 1.3)
    spread = s.val('MX Spread', 0.14)
    dusting = s.val('MX Dusting', 0.01)
    grains = s.val('MX Grains', 260.0)
    h = s.attr('mx_h')
    slope = s.max(s.attr('mx_slope'), 0.02)
    q = h * dens_n + 0.5
    dq = s.abs(s.fract(q + 0.5) - 0.5)
    dm = dq / (dens_n * slope)                                       # (metres on the ground from the line)
    dens = s.exp(-(dm / spread) * (dm / spread)) + dusting
    tc = t.node('ShaderNodeTexCoord', s.loc())
    vo = t.node('ShaderNodeTexVoronoi', s.loc(), feature='F1', distance='EUCLIDEAN')
    t.link(tc.outputs['Object'], vo.inputs['Vector'])
    s._in(vo.inputs['Scale'], grains)
    vr, _vg, _vb = s.sep(vo.outputs['Color'])
    grain = s.lt(vr, dens * 0.9) * s.smooth(0.45, 0.2, X(s, vo.outputs['Distance']))
    fl = t.node('ShaderNodeTexVoronoi', s.loc(), feature='F1', distance='EUCLIDEAN')
    t.link(tc.outputs['Object'], fl.inputs['Vector'])
    fl.inputs['Scale'].default_value = 45.0
    fr, fg, _fb = s.sep(fl.outputs['Color'])
    flake = s.lt(fr, 0.2) * s.lt(fg, dens * 0.5) * s.smooth(0.42, 0.28, X(s, fl.outputs['Distance']))
    ph = s.attr('mx_ph')
    twinkle = s.smooth(0.7, 1.0, s.sin(ph * 6.0 + fg * 40.0))
    hit = s.clamp(s.attr('mx_kick'), 0.0, 3.0)
    flash = twinkle + hit * s.gt(fg, 0.5) * 2.0
    core_line = s.smooth(0.03, 0.015, dm)
    goldness = s.max(s.max(grain, flake), core_line)
    hill = s.smooth(0.55, 0.75, s.attr('mx_hill'))
    lacquer = s.cmix(hill, lac, red)
    base = s.cmix(goldness, lacquer, gold)
    val = s.clamp(s.attr('mx_val'), 0.0, 1.5)
    gl = X(s, k['MX Glow']) * s.max(s.attr('mx_glow'), 0.0)
    strength = gl * (s.max(grain, core_line) * (val * 0.7 + 0.12) + flake * (val + 0.25) * (1.0 + flash * 2.0))
    em = s.cmix(s.smooth(1.0, 3.0, flash + val), gold, X(s, k['MX Hot']))
    return _lit(t, m, base, s.mix(goldness, 0.08, 0.3), s.mix(goldness, 1.0, 0.2), goldness, em, strength, palette)


# ------------------------------------------------------------------------------------ SOAPFILM (Membrane)
def soapfilm(name, palette='STEEL', glow=1.0):
    """The fibres (mx_part 1) as soap film: thickness 'MX Film' (260 nm) + 'MX Film Span' (520) x the band's level
    (mx_lvl), thinning toward the tips (x 1 - 0.5 x mx_u), rippled a little; the light it reflects by thin-film
    interference (Zucconi's: for red 650, green 532, blue 450 nm, 1 - cos(4 pi n d cos t / lambda) over 2, n 1.33,
    t the angle in the film from the view), tinted toward the palette by 'MX Tint' (0.25), brightest edge-on;
    strength 'MX Glow' x (half mx_glow + 'MX Film Glow' 0.6 x (the level + 0.35) x mx_lift, at most 3) - the film keeps
    its colours, only the brightest pulses white. The tubes (0) dark metal, the core (2) light."""
    m = _new(name, 'SOAPFILM')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.08)
    k = c['knobs']
    s = S(t)
    f0 = s.val('MX Film', 260.0)
    span = s.val('MX Film Span', 520.0)
    tint = s.val('MX Tint', 0.25)
    fglow = s.val('MX Film Glow', 0.6)
    metal_c = s.rgb('MX Metal', '#2b2d33')
    part = s.attr('mx_part')
    lv = s.clamp(s.attr('mx_lvl'), 0.0, 1.3)
    u = s.clamp(s.attr('mx_u'), 0.0, 1.0)
    tc = t.node('ShaderNodeTexCoord', s.loc())
    rip = s.noise(tc.outputs['Object'], scale=3.0, detail=2.0) - 0.5
    d = (f0 + span * lv) * (1.0 - u * 0.5) + rip * 160.0
    face = s.facing(0.5)
    cost = s.sqrt(1.0 - (1.0 - face) * 0.45)                     # (cos of the angle inside the film, n 1.33)
    rgb = []
    for lam in (650.0, 532.0, 450.0):
        rgb.append(0.5 - 0.5 * s.cos(d * cost * (4.0 * math.pi * 1.33 / lam)))
    film = s.vec(rgb[0], rgb[1], rgb[2])
    film = s.cmix(tint, film, s.cmul(film, X(s, k['MX Accent'])))
    gl = s.max(s.attr('mx_glow'), 0.0)
    lift = s.max(s.attr('mx_lift'), 0.0)
    edge = face * 1.2 + 0.4
    strength = X(s, k['MX Glow']) * s.min(gl * 0.5 + fglow * (lv + 0.35) * s.max(lift, 0.5), 3.0) * edge
    em = s.cmix(s.smooth(4.0, 9.0, gl), film, X(s, k['MX Hot']))
    is_f = s.eq(part, 1.0, 0.25)
    is_c = s.eq(part, 2.0, 0.25)
    base = s.cmix(is_f, metal_c, s.cscale(film, 0.08))
    strength = strength * is_f + is_c * X(s, k['MX Glow']) * gl * 2.0
    em = s.cmix(is_c, em, X(s, k['MX Hot']))
    return _lit(t, m, base, s.mix(is_f, 0.28, 0.06), 0.0, 1.0 - is_f - is_c, em, strength, palette)


# ------------------------------------------------------------------------------------ PAPERCUT (Papercut)
def papercut(name, palette='EMBER', glow=1.0):
    """The land as stacked sheets of coloured paper, one to every 'MX Step' (1.0 m) of its height (mx_h): q = mx_h /
    step, the sheet floor(q), its colour by its number up the stack of 'MX Sheets' (14) from 'MX Sheet 1' to 'MX Sheet
    4'. Every sheet's cut edge is a contour: on the sheet below it lies the edge's soft shadow ('MX Shadow' 0.45 m
    wide on the surface, 'MX Shadow Dark' 0.55 deep) and on the sheet itself the cut shows the paper's pale core ('MX
    Core', 'MX Core Width' 0.07 m) - distances on the surface from the step's height difference and the slope
    (mx_slope), so a steep wall shows its sheets as strata and the floor as wide flats. Paper grain (a fine Noise as
    tone and bump), roughness 0.85, lit by the rig's sun, and a soft light of its own ('MX Ambient' 0.22 of its colour)
    where the sun doesn't reach. The music: the cut edges glow 'MX Glow' x mx_glow x (0.35 + the value) x 0.6, the
    hits brightest."""
    m = _new(name, 'PAPERCUT')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.85)
    k = c['knobs']
    s = S(t)
    s1, s2 = s.rgb('MX Sheet 1', '#3b1a6e'), s.rgb('MX Sheet 2', '#8a2a86')
    s3, s4 = s.rgb('MX Sheet 3', '#d8466e'), s.rgb('MX Sheet 4', '#ffb35a')
    core_c = s.rgb('MX Core', '#fff3e4')
    step = s.max(s.val('MX Step', 1.0), 0.05)
    nsh = s.val('MX Sheets', 14.0)
    shw = s.val('MX Shadow', 0.45)
    shd = s.val('MX Shadow Dark', 0.55)
    corew = s.val('MX Core Width', 0.07)
    h = s.attr('mx_h')
    q = h / step
    lv = s.floor(q)
    fq = q - lv
    f = s.clamp(lv / s.max(nsh - 1.0, 1.0), 0.0, 1.0)
    col = s.cmix(s.clamp(f * 3.0, 0.0, 1.0), s1, s2)
    col = s.cmix(s.clamp(f * 3.0 - 1.0, 0.0, 1.0), col, s3)
    col = s.cmix(s.clamp(f * 3.0 - 2.0, 0.0, 1.0), col, s4)
    sl = s.max(s.attr('mx_slope'), 0.02)
    per_h = s.sqrt(1.0 + sl * sl) / sl                    # (metres on the surface per metre of height)
    below = (1.0 - fq) * step * per_h                      # (to the next sheet's cut edge, up the slope)
    above = fq * step * per_h                              # (from this sheet's own cut edge)
    shadow = s.smooth(shw, 0.0, below) * shd
    core_l = s.smooth(corew, corew * 0.3, above)
    col = s.cscale(col, 1.0 - shadow)
    col = s.cmix(core_l * 0.85, col, core_c)
    tc = t.node('ShaderNodeTexCoord', s.loc())
    grain = s.noise(tc.outputs['Object'], scale=38.0, detail=5.0, rough=0.6)
    col = s.cscale(col, grain * 0.16 + 0.92)
    val = s.clamp(s.attr('mx_val'), 0.0, 1.5)
    gl = X(s, k['MX Glow']) * s.max(s.attr('mx_glow'), 0.0)
    strength = gl * core_l * (val + 0.35) * 0.6
    em = s.cmix(0.35, core_c, X(s, k['MX Hot']))
    # (the room's soft light: the paper never quite black where the sun doesn't reach)
    em = s.cadd(s.cscale(em, strength), s.cscale(col, s.val('MX Ambient', 0.22)))
    return _lit(t, m, col, 0.85, 0.0, 0.0, em, 1.0, palette, _bump(s, grain - core_l * 0.5, strength=0.15,
                                                                      distance=0.01))


# ------------------------------------------------------------------------------------ SHELLS (Halo)
def shells(name, palette='GOLD', glow=1.5):
    """Halo's shells of light for wisps: light with nothing behind it (added to a fully transparent surface, as Veil),
    its colour by the shell it flies on (mx_u, 0 the inmost .. 1 the outmost) through 'MX Shell 1'..'MX Shell 4', toward
    'MX Hot' by the shaped value (the loud and the hit); strength the shared drive (glow x value x age fade x mx_glow)."""
    m = _new(name, 'SHELLS')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.05, gamma=1.3, fade=0.6, rough=1.0)
    k = c['knobs']
    s = S(t)
    c1, c2 = s.rgb('MX Shell 1', '#3fd4ff'), s.rgb('MX Shell 2', '#7a7bff')
    c3, c4 = s.rgb('MX Shell 3', '#ff9f3a'), s.rgb('MX Shell 4', '#ffd36e')
    f = s.clamp(s.attr('mx_u'), 0.0, 1.0)
    col = s.cmix(s.clamp(f * 3.0, 0.0, 1.0), c1, c2)
    col = s.cmix(s.clamp(f * 3.0 - 1.0, 0.0, 1.0), col, c3)
    col = s.cmix(s.clamp(f * 3.0 - 2.0, 0.0, 1.0), col, c4)
    col = s.cmix(s.smooth(0.55, 1.4, X(s, c['shaped'])), col, X(s, k['MX Hot']))
    em = t.node('ShaderNodeEmission', (2600, 300))
    t.link(S.sock(col), em.inputs['Color'])
    t.link(c['strength'], em.inputs['Strength'])
    tr = t.node('ShaderNodeBsdfTransparent', (2600, 100))
    add = t.node('ShaderNodeAddShader', (2800, 200))
    t.link(tr.outputs[0], add.inputs[0])
    t.link(em.outputs[0], add.inputs[1])
    _out(t, add.outputs[0], (3000, 200))
    m.surface_render_method = 'BLENDED'
    m.use_transparency_overlap = True
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ GUILLOCHE (Guilloche)
def guilloche(name, palette='GOLD', glow=1.0):
    """On the object's own x-y (a dial): rings 'MX Pitch' (0.42 m) wide, the ring n cut along r = its radius + 'MX
    Wave' (0.05 m) x sin('MX Waves' (12) x angle + n x 4 degrees) with a fine frost, five V-grooves to a ring; a
    second pass with the waves turned back the other way, the deeper groove winning where they cross (the lattice of
    engine-turned work). The grooves as bump; the metal 'MX Metal' under translucent enamel ('MX Accent' inside,
    'MX Enamel Out' outside, by mx_u), deeper in the grooves; bands of shine where the grooves run square to the
    light ('MX Shine' 0.35), turning with mx_rot. The enamel's own light: 'MX Glow' x mx_glow x (0.15 + 0.35 x
    groove)."""
    m = _new(name, 'GUILLOCHE')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.25)
    k = c['knobs']
    s = S(t)
    metal_c = s.rgb('MX Metal', '#8a7c5e')
    outer_c = s.rgb('MX Enamel Out', '#2a2a8f')
    pitch = s.val('MX Pitch', 0.42)
    waves = s.val('MX Waves', 12.0)
    amp = s.val('MX Wave', 0.05)
    shine_k = s.val('MX Shine', 0.35)
    tc = t.node('ShaderNodeTexCoord', s.loc())
    ox, oy, _oz = s.sep(tc.outputs['Object'])
    r = s.sqrt(ox * ox + oy * oy)
    th = s.atan2(oy, ox)
    n = s.floor(r / pitch)
    ph = n * 0.0698
    frost = s.sin(th * 144.0) * 0.003
    g1 = (r - amp * s.sin(th * waves + ph) - frost) / (pitch / 5.0)
    g2 = (r - amp * s.sin(th * waves * -1.0 + ph + math.pi) - frost) / (pitch / 5.0)
    v1 = 1.0 - s.abs(s.fract(g1) * 2.0 - 1.0)
    v2 = 1.0 - s.abs(s.fract(g2) * 2.0 - 1.0)
    groove = s.max(v1, v2) ** 1.6
    sh = s.abs(s.sin(th - 0.6 + s.attr('mx_rot'))) ** 14.0 * groove * shine_k
    f = s.clamp(s.attr('mx_u'), 0.0, 1.0)
    enamel = s.cmix(f, X(s, k['MX Accent']), outer_c)
    cover = 0.66 + groove * 0.3
    base = s.cmix(cover, metal_c, enamel)
    base = s.cadd(base, s.cscale(metal_c, sh))
    gl = X(s, k['MX Glow']) * s.max(s.attr('mx_glow'), 0.0)
    strength = gl * (0.15 + groove * 0.35)
    em = s.cmix(s.smooth(2.5, 6.0, gl), enamel, X(s, k['MX Hot']))
    return _lit(t, m, base, 0.32, 0.6, 0.4, em, strength, palette, _bump(s, groove * -1.0, strength=0.45,
                                                                         distance=0.01))


# ------------------------------------------------------------------------------------ AZULEJO (Azulejo)
def azulejo(name, palette='STEEL', glow=1.0):
    """Tiles a cell of mx_uv; a pattern over two by two of them (p in -1..1): on the inmost wall (mx_layer 0) a diamond,
    a quatrefoil of four circles and a flower in the middle, quarter flowers at the corners; on the next (1) circles
    of the tile's width round every corner and middle, overlapping; on the outmost (2) an eight-pointed star of two
    squares, washed inside. Cobalt brush lines 'MX Line' (0.045) in 'MX Cobalt', the wash 'MX Wash', the glaze 'MX
    Glaze', grout 'MX Grout' between the tiles; the glaze glossy (roughness 0.16, coat 0.6) under the rig's lights.
    The painting's own light: 'MX Glow' x mx_glow x (Rest x 'MX Back Light' 0.1 + the band x 'MX Band Light' 0.8),
    the lines most; the hits heat the tiles ('MX Heat' glow, white-hot where they are strong). v44 (round 16 on
    Azulejo Corners: "make grey texture transparent"): 'MX Ground' (1) - how much of the white glaze and the grout
    there is; at 0 only the painting stays, the walls behind seen through it (a hit still heats the whole tile)."""
    m = _new(name, 'AZULEJO')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.16)
    k = c['knobs']
    s = S(t)
    cobalt = s.rgb('MX Cobalt', '#173a9e')
    wash = s.rgb('MX Wash', '#8fb0e6')
    glaze = s.rgb('MX Glaze', '#f1ede2')
    grout = s.rgb('MX Grout', '#7c7a74')
    heat_c = s.rgb('MX Heat', '#ff6a1a')
    lw = s.val('MX Line', 0.045)
    back_k = s.val('MX Back Light', 0.1)
    band_k = s.val('MX Band Light', 0.8)
    ux, uy, _uz = s.sep(s.vattr('mx_uv'))
    fx, fy = s.fract(ux), s.fract(uy)
    px = s.fract(ux * 0.5) * 2.0 - 1.0
    py = s.fract(uy * 0.5) * 2.0 - 1.0
    ax, ay = s.abs(px), s.abs(py)
    r = s.sqrt(px * px + py * py)
    lyr = s.attr('mx_layer')
    L0, L1 = s.lt(lyr, 0.5), s.eq(lyr, 1.0, 0.25)
    L2 = 1.0 - L0 - L1
    # layer 0: diamond, quatrefoil, a flower in the middle, quarter flowers at the corners
    d_dia = s.abs(ax + ay - 1.0)
    q1 = s.sqrt((ax - 0.5) * (ax - 0.5) + py * py)
    q2 = s.sqrt(px * px + (ay - 0.5) * (ay - 0.5))
    d_q = s.min(s.abs(q1 - 0.5), s.abs(q2 - 0.5))
    th = s.atan2(py, px)
    flower = s.lt(r, 0.2 + s.cos(th * 8.0) * 0.06)
    rc = s.sqrt((1.0 - ax) * (1.0 - ax) + (1.0 - ay) * (1.0 - ay))
    cflower = s.lt(rc, 0.26 + s.cos(s.atan2(1.0 - ay, 1.0 - ax) * 8.0) * 0.05)
    d0 = s.min(d_dia, d_q)
    fill0 = s.max(flower, cflower)
    # layer 1: circles of radius 1 round the middle, the edges' middles and the corners, overlapping
    d1 = s.abs(r - 1.0)
    for cx_, cy_ in ((1.0, 0.0), (0.0, 1.0), (1.0, 1.0)):
        dd = s.sqrt((ax - cx_) * (ax - cx_) + (ay - cy_) * (ay - cy_))
        d1 = s.min(d1, s.abs(dd - 1.0))
    fill1 = s.lt(r, 0.14) + s.lt(rc, 0.14)
    # layer 2: an eight-pointed star of two squares, washed inside
    sq1 = s.max(ax, ay) - 0.58
    sq2 = (ax + ay) * 0.7071 - 0.58
    star = s.min(sq1, sq2)
    d2 = s.min(s.abs(star), s.abs(r - 0.25))
    fill2 = s.lt(star, 0.0) * s.gt(r, 0.25)
    d = d0 * L0 + d1 * L1 + d2 * L2
    fill = fill0 * L0 + s.min(fill1, 1.0) * L1 + fill2 * L2
    brush = s.noise(s.vec(ux * 6.0, uy * 6.0, lyr), scale=3.0, detail=4.0) * 0.5 + 0.75
    line = (1.0 - s.smooth(lw * 0.5, lw * 0.5 + 0.02, d)) * s.min(brush * 1.15, 1.0)
    edge = s.min(s.min(fx, 1.0 - fx), s.min(fy, 1.0 - fy))
    grt = 1.0 - s.smooth(0.012, 0.022, edge)
    col = s.cmix(fill * 0.85, glaze, wash)
    col = s.cmix(line, col, cobalt)
    col = s.cmix(grt, col, grout)
    light, lv, hit = _light(s, c, back_k, band_k, 0.0, gate=(0.2, 1.1))
    heat = s.smooth(0.3, 1.6, hit)
    paint = s.max(line, fill * 0.35) * (1.0 - grt)
    strength = light * paint + X(s, k['MX Glow']) * s.max(s.attr('mx_glow'), 0.0) * heat * 1.5
    em = s.cmix(heat, X(s, k['MX Accent']), s.cmix(s.smooth(1.0, 2.5, hit), heat_c, X(s, k['MX Hot'])))
    ground = s.val('MX Ground', 1.0)
    painted = s.clamp(s.max(line, fill * 0.9) * (1.0 - grt), 0.0, 1.0)
    alpha = s.clamp(s.max(painted, s.max(ground, heat * 0.85)), 0.0, 1.0)
    return _lit(t, m, col, s.mix(grt, 0.16, 0.7), s.mix(grt, 0.6, 0.0), 0.0, em, strength, palette,
                _bump(s, line * 0.3 - grt, strength=0.25, distance=0.01), alpha=alpha)


# ------------------------------------------------------------------------------------ registry
for _k, _fn, _lab, _desc in (
        ('LEADLIGHT', leadlight, 'Leadlight', 'Leadlight: stained glass on the cells - a rosette in each, a pale '
                                              'medallion, twelve petals and a deep border held in lead, lit from '
                                              'behind by the music'),
        ('DAMASK', damask, 'Damask', 'Jacquard: the cells woven as damask - warp satin where the band is loud, weft '
                                     'satin where it is quiet, a gold weft now and then, the hits a sheen'),
        ('CLOISONNE', cloisonne, 'Cloisonne', 'Cloisonne: gold wires round the cells and finer ones in them, enamel in '
                                              'five colours between, glowing with the bands'),
        ('MAKIE', makie, 'Maki-e', 'Lacquer: black lacquer, gold dust thick along the contour lines, flakes '
                                   'flashing, red lacquer on the heights'),
        ('SOAPFILM', soapfilm, 'Soap Film', 'Membrane: fibres of soap film, their colours by thin-film interference, '
                                            'as thick as their band is loud'),
        ('PAPERCUT', papercut, 'Papercut', 'Papercut: a land as stacked sheets of coloured paper, one to every metre '
                                           'of height - pale cut edges, a soft shadow on the sheet below'),
        ('SHELLS', shells, 'Shell Light', 'Halo: light with nothing behind it, coloured by the shell it flies on '
                                          '(inmost to outmost), white-hot where it is loud'),
        ('GUILLOCHE', guilloche, 'Guilloche', 'Guilloche: an engine-turned dial under translucent enamel, the grooves '
                                              'weaving into a lattice, the enamel glowing with the light'),
        ('AZULEJO', azulejo, 'Azulejo', 'Azulejo: tin-glazed pattern tiles, cobalt on white, a pattern to each wall '
                                        '(flowers, circles, stars), glowing with the bands, heated by the hits'),):
    surfaces.BUILDERS[_k] = _fn
    if not any(k_ == _k for k_, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab

# each technique's own knobs: Preset Settings shows them (Its Technique), My Looks keeps them
TECH = {
    'LEADLIGHT': (('MX Back Light', 'Light Behind'), ('MX Band Light', 'Band Light'), ('MX Hit Light', 'Hit Light'),
                  ('MX Lead Width', 'Lead Width'), ('MX Petals', 'Petals'), ('MX Medallion', 'Medallion'),
                  ('MX Petal Ring', 'Petal Ring')),
    'DAMASK': (('MX Threads', 'Threads a Cell'), ('MX Figure', 'Figure Level'), ('MX Gold Every', 'Gold Weft Every'),
               ('MX Back Light', 'Light'), ('MX Band Light', 'Band Light'), ('MX Hit Light', 'Hit Sheen')),
    'CLOISONNE': (('MX Wire Width', 'Wire Width'), ('MX Back Light', 'Light'), ('MX Band Light', 'Band Light'),
                  ('MX Hit Light', 'Hit Light')),
    'MAKIE': (('MX Lines', 'Lines a Metre'), ('MX Spread', 'Dust Spread'), ('MX Dusting', 'Dusting'),
              ('MX Grains', 'Grains a Metre')),
    'SOAPFILM': (('MX Film', 'Film (nm)'), ('MX Film Span', 'Film by Band (nm)'), ('MX Tint', 'Tint'),
                 ('MX Film Glow', 'Film Light')),
    'PAPERCUT': (('MX Step', 'Sheet Height'), ('MX Sheets', 'Sheets'), ('MX Shadow', 'Shadow Width'),
                 ('MX Shadow Dark', 'Shadow'), ('MX Core Width', 'Cut Edge'), ('MX Ambient', 'Room Light')),
    'SHELLS': (),
    'GUILLOCHE': (('MX Pitch', 'Ring Width'), ('MX Waves', 'Waves'), ('MX Wave', 'Wave Depth'), ('MX Shine', 'Shine')),
    'AZULEJO': (('MX Line', 'Brush Width'), ('MX Back Light', 'Light'), ('MX Band Light', 'Band Light'),
                ('MX Ground', 'Ground (0: see-through)')),
}
for _nm, _lab in (('MX Red', 'Red'), ('MX Pale', 'Medallion'), ('MX Deep', 'Deep Glass'), ('MX Lead', 'Lead'),
                  ('MX Weft', 'Weft'), ('MX Gold', 'Gold'), ('MX Enamel 1', 'Enamel 1'), ('MX Enamel 2', 'Enamel 2'),
                  ('MX Enamel 3', 'Enamel 3'), ('MX Enamel 4', 'Enamel 4'), ('MX Lacquer', 'Lacquer'),
                  ('MX Sheet 1', 'Sheet 1'), ('MX Sheet 2', 'Sheet 2'), ('MX Sheet 3', 'Sheet 3'),
                  ('MX Sheet 4', 'Sheet 4'), ('MX Core', 'Paper Core'), ('MX Shell 1', 'Shell 1'),
                  ('MX Shell 2', 'Shell 2'), ('MX Shell 3', 'Shell 3'), ('MX Shell 4', 'Shell 4'),
                  ('MX Enamel Out', 'Outer Enamel'), ('MX Cobalt', 'Cobalt'), ('MX Wash', 'Wash'),
                  ('MX Glaze', 'Glaze'), ('MX Grout', 'Grout'), ('MX Heat', 'Heat')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_COLORS):
        surfaces.EXTRA_COLORS.append((_nm, _lab))
for _kind, _ks in TECH.items():
    for _nm, _lab in _ks:
        if not any(n == _nm for n, _l in surfaces.EXTRA_VALUES):
            surfaces.EXTRA_VALUES.append((_nm, _lab))
