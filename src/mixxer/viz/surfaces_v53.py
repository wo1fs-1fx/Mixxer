"""v53 Surfaces: six more pictures for MX Screen (round 25, Modular 4) - signals and data - written like surfaces_v52's:
each picture is drawn by a _draw_* function that only uses S's methods and arithmetic, so the same drawing builds the
nodes here and runs on numpy arrays for the tests and the previews. Two read the song's recent past through the
Screen's v53 History (the mxs_*h values: each point the song its share of History beats ago).

  WATERFALL    Signal Waterfall: a radio's waterfall display - the spectrum (the lows on the left) scrolling down the
               screen as it plays (History Down), in a cold ramp from black through blue and cyan to white, each kick
               leaving a line across it; above it the spectrum now as a filled trace; the beats ruled across, the bars
               numbered; the whole display pumping with the kick, the newest rows flashing
  STRIPCHART   Strip Chart: a chart recorder - five lanes (the kick, the snare, the hats, the bass, the vocals) drawn
               by pens on grid paper scrolling to the left (History Across), the beats ruled down it and the bars
               numbered, each pen's level now in two digits right of the pens; on the kick the print head flares
               and the ink brightens
  COLLIDER     Collider: a particle detector's event display - on every beat a collision in the middle throwing out
               two jets of curling tracks (a burst on the kick), hits where they cross the tracker's layers,
               the calorimeter's towers rising round the ring where the jets land
  CONSTELL     Constellation: a digital radio's 16-point constellation - a symbol on every 16th sliding to its point,
               the last ten fading behind it, scattered by the hats, breathing with the kick, the whole grid
               turning a step each bar; the error and the signal to noise read out beside it
  TERMINAL     Terminal: a console typing out lines on the 8ths - words, hex dumps, settings and headers in a 3 x 5
               font - scrolling up as each starts, a block cursor blinking on the beat, a progress bar filling once a
               bar with its percentage, the bar counted; the phosphor flaring on the beat and the kick, the typing
               line in reverse video on the kick, red on the snare
  EYEDIAGRAM   Eye Diagram: an oscilloscope's eye pattern - a four-level signal's last ten symbols laid over each
               other, a new trace every 16th, the three eyes opening on the kick and blurring with the hats, the
               crowded rails brightest, the traces flaring on the beat and the kick
"""
import math

from .. import glyphs
from . import surfaces
from .surfaces import _T, _core, _new  # noqa: F401
from .surfaces_v43 import S, X, _emit_only  # noqa: F401
from .surfaces_v50 import _screen  # noqa: F401  (v50's values; _screen53 makes the same, each when it is used)
from .surfaces_v51 import SCREEN_H  # noqa: F401
from .surfaces_v52 import _line, _xy

TAU = 2.0 * math.pi
TERM = glyphs.TERM_CODES


class _Lazy(dict):
    """A picture's song values, each made - its Attribute node read - the first time the drawing asks for it, so a
    picture's shader holds only what it uses."""

    def __init__(self, makers):
        super().__init__()
        self._mk = makers

    def __missing__(self, k):
        v = self._mk[k]()
        self[k] = v
        return v


def _screen53(s):
    """The Screen's values (as surfaces_v50's _screen makes them) and v53's: each point's own moment, its share of
    History beats ago - each read only if the picture uses it."""
    x, y, _z = s.sep(s.vattr('mxs_xy'))

    def cl(n):
        return lambda: s.clamp(s.attr(n), 0.0, 1.5)
    q = _Lazy({'b': lambda: s.attr('mxs_b'), 'tk': lambda: s.attr('mxs_tk'), 'bar': lambda: s.attr('mxs_bar'),
               'k': cl('mxs_k'), 'sn': cl('mxs_s'), 'h': cl('mxs_h'), 'bass': cl('mxs_bass'), 'e': cl('mxs_e'),
               'lv': cl('mx_lvl'), 'gl': lambda: s.max(s.attr('mx_glow'), 0.0),
               'bh': lambda: s.attr('mxs_bh'), 'kh': cl('mxs_kh'), 'sh': cl('mxs_sh'), 'hh': cl('mxs_hh'),
               'bah': cl('mxs_bah'), 'eh': cl('mxs_eh'), 'vh': cl('mxs_vh'), 'lh': cl('mxs_lh'), 'v': cl('mxs_v')})
    q['x'], q['y'] = x, y
    return q


TCODE = dict(zip('0123456789ABCDEFHILNPRTX=():._>-KSVOMGWY', TERM))


def _digits(s, val, ndig):
    """val (a whole number, 0 .. 10^ndig - 1) as ndig digit sockets, the first the most significant."""
    vh = val + 0.5                                       # (whole numbers kept off the floor's edge on the GPU)
    return [s.floor(s.mod(vh / 10.0 ** (ndig - 1 - i), 10.0)) for i in range(ndig)]


def _text(s, x, y, ps, items):
    """A line of 3 x 5 text, its top left at 0, 0 (x right, y up; layout units), pixels ps. items: strings (fixed
    characters, a space dark) and sockets (a digit 0 - 9 each), in order. Decoded from a table of only the glyphs it
    uses, so a short label costs a few nodes."""
    chars = []
    for it in items:
        if isinstance(it, str):
            chars.extend(('c', ch) for ch in it)
        else:
            chars.append(('d', it))
    consts = sorted({v for k, v in chars if k == 'c' and v != ' '})
    has_d = any(k == 'd' for k, _v in chars)
    base = 10 if has_d else 0
    table = (list(glyphs.DIGIT_CODES) if has_d else []) + [TCODE[c] for c in consts]
    gx = x / ps
    gy = -y / ps
    j = s.floor(gx / 4.0)
    gi, on = 0.0, 0.0
    for jj, (k, v) in enumerate(chars):
        if k == 'c' and v == ' ':
            continue
        e_ = s.eq(j, float(jj))
        gi = e_ * (float(base + consts.index(v)) if k == 'c' else v) + gi
        on = e_ + on
    code = 0.0
    for i, cd in enumerate(table):
        code = s.eq(gi, float(i)) * float(cd) + code
    px, py = s.floor(s.mod(gx, 4.0)), s.floor(gy)
    bit = s.mod(s.floor((code + 0.5) / s.m('POWER', 2.0, py * 3.0 + px)), 2.0)
    inside = s.gt(gx, 0.0) * s.lt(gx, len(chars) * 4.0) * s.gt(gy, 0.0) * s.lt(gy, 5.0)
    return bit * s.lt(px, 2.5) * s.lt(py, 4.5) * on * inside


def _glyph(s, gi, px, py, n=32):
    """1 where TERM glyph gi (0 .. n - 1) lights pixel px (0 - 2), py (0 - 4); 0 in the cell's gap."""
    code = 0.0
    for i, cd in enumerate(TERM[:n]):
        code = s.eq(gi, float(i)) * float(cd) + code
    bit = s.mod(s.floor((code + 0.5) / s.m('POWER', 2.0, py * 3.0 + px)), 2.0)
    return bit * s.lt(px, 2.5) * s.lt(py, 4.5)


def _rect(s, x, y, x0, y0, x1, y1, w):
    """A rectangle's outline w wide (layout units)."""
    inx = s.gt(x, x0 - w) * s.lt(x, x1 + w)
    iny = s.gt(y, y0 - w) * s.lt(y, y1 + w)
    ex = s.max(_line(s, s.abs(x - x0), w), _line(s, s.abs(x - x1), w)) * iny
    ey = s.max(_line(s, s.abs(y - y0), w), _line(s, s.abs(y - y1), w)) * inx
    return s.max(ex, ey)


# ------------------------------------------------------------------------------------ WATERFALL
WF_TOP, WF_BOT, WF_L, WF_R = 2.2, -4.1, -7.3, 7.3      # (the waterfall's box in the 16 x 9 layout; the trace above it)


def _draw_waterfall(s, q, hot, g0):
    """The waterfall: inside its box each place is its band (across: History's Band From / Band To span the box) at its
    moment (down: now at the box's top, 'History' beats ago at its foot) - the level mxs_lh through 'MX Waterfall
    Gain' into a cold ramp ('MX Fall A' dark blue, 'MX Fall B' cyan, then 'MX Hot'), each kick leaving a line right
    across it (a drum hit is in every band) that scrolls down with the rest; the beats ruled across it where the
    moment is a whole beat (every bar brighter, its number in the margin); the whole display pumping with the kick now
    and the newest rows flashing ('MX Kick Flash'). Above it the spectrum now (the History reads now above the box):
    filled under its line, the line bright, ticks under it; the box and the trace framed."""
    gain = s.val('MX Waterfall Gain', 1.0)
    w = s.val('MX Line Width', 0.022)
    flash_k = s.val('MX Kick Flash', 0.8)
    x, y = _xy(q)
    inbox = s.gt(x, WF_L) * s.lt(x, WF_R) * s.gt(y, WF_BOT) * s.lt(y, WF_TOP)
    v = s.clamp(q['lh'] * gain + q['kh'] * 0.22, 0.0, 1.0)
    pump = (1.0 - flash_k * 0.45) + flash_k * 0.75 * q['k']
    v2 = v * v
    col = s.cmix(s.smooth(0.0, 0.55, v), s.rgb('MX Fall A', '#0b1f8a'), s.rgb('MX Fall B', '#1ad8ff'))
    col = s.cmix(s.smooth(0.6, 1.0, v), col, hot)
    fall = v2 * (v * 1.6 + 0.25) * inbox
    # (the beats ruled across, the bars brighter and numbered on the left)
    bd = s.abs(s.fract(q['bh'] + 0.5) - 0.5)
    rule = s.smooth(0.03, 0.0, bd) * inbox
    barl = s.smooth(0.03, 0.0, s.abs(s.fract(q['bh'] / 4.0 + 0.5) - 0.5) * 4.0) * inbox
    # (the bar's number: on each bar line, in the margin left of the box)
    bar_n = s.floor(q['bh'] / 4.0 + 0.5)
    yb = (s.fract(q['bh'] / 4.0 + 0.5) - 0.5) * 4.0                # (beats from the nearest bar line, + above)
    num = _text(s, x - (WF_L - 0.62), yb * 0.32 + 0.11, 0.05, _digits(s, s.mod(bar_n, 100.0), 2)) * s.gt(y, WF_BOT) * \
        s.lt(y, WF_TOP) * s.lt(x, WF_L - 0.05)
    # (the newest rows flashing on the kick)
    newest = s.smooth(WF_TOP - 0.45, WF_TOP, y) * inbox
    # (above: the spectrum now, filled, its line; ticks under it)
    th0, th1 = WF_TOP + 0.35, 4.15
    yt = th0 + q['lh'] * (th1 - th0)
    intr = s.gt(x, WF_L) * s.lt(x, WF_R)
    under = s.gt(y, th0) * s.lt(y, yt) * intr
    tline = _line(s, s.abs(y - yt), w * 1.3) * intr * s.gt(y, th0 - 0.02)
    tick = s.lt(s.abs(s.fract((x - WF_L) / (WF_R - WF_L) * 16.0 + 0.5) - 0.5), 0.012 * 16.0 / (WF_R - WF_L) * 4.0) * \
        s.gt(y, th0 - 0.18) * s.lt(y, th0) * intr
    frame = _rect(s, x, y, WF_L, WF_BOT, WF_R, WF_TOP, w) + _rect(s, x, y, WF_L, th0, WF_R, th1, w * 0.8)
    col = s.cmix(s.clamp(under, 0.0, 1.0), col, s.rgb('MX Fall A', '#0b1f8a'))
    col = s.cmix(s.clamp(tline, 0.0, 1.0), col, s.cmix(s.clamp(q['lh'], 0.0, 1.0), s.rgb('MX Fall B', '#1ad8ff'),
                                                         hot))
    col = s.cmix(s.clamp(rule * 0.6 + barl + num + frame + tick, 0.0, 1.0), col, s.rgb('MX Rule', '#7fb8ff'))
    strength = g0 * (fall * pump * (1.0 + newest * q['k'] * flash_k * 2.0) + rule * 0.06 + barl * 0.3 + num * 0.6 +
                     under * (0.3 + q['k'] * 0.5) + tline * (1.3 + q['k']) + tick * 0.4 + frame * 0.35 +
                     newest * q['k'] * flash_k * 0.15)
    return col, strength


# ------------------------------------------------------------------------------------ STRIPCHART
SC_L, SC_PEN, SC_R = -7.6, 5.3, 7.6
SC_TOP, SC_BOT = 3.7, -3.9
SC_LANES = 5


def _draw_stripchart(s, q, hot, g0):
    """Five lanes from the top - the kick, the snare, the hats, the bass, the vocals - each a pen's trace on the grid
    paper left of the pens (History Across: now at the pens, older going left): filled under it, its edge bright,
    'MX Trace Gain' tall; the paper ruled every quarter beat, every beat and every bar (numbered along the top) from
    the moment mxs_bh; at the pens a line and a dot per lane at its level now; right of them each lane's level now in
    two digits; on the kick the print head flares (a glow on the paper up to the pens) and the ink brightens ('MX Kick
    Flash'), the kick's lane flashing. Pens coloured 'MX Pen A' (the kick) to 'MX Pen B' (the vocals)."""
    gain = s.val('MX Trace Gain', 0.85)
    w = s.val('MX Line Width', 0.02)
    flash_k = s.val('MX Kick Flash', 0.8)
    x, y = _xy(q)
    lane_h = (SC_TOP - SC_BOT) / SC_LANES
    li = s.clamp(s.floor((SC_TOP - y) / lane_h), 0.0, SC_LANES - 1.0)
    ly0 = SC_TOP - (li + 1.0) * lane_h + 0.16                  # (the lane's baseline)
    inpaper = s.gt(x, SC_L) * s.lt(x, SC_PEN) * s.gt(y, SC_BOT) * s.lt(y, SC_TOP)
    hist = (q['kh'], q['sh'], q['hh'], q['bah'], q['vh'])
    now = (q['k'], q['sn'], q['h'], q['bass'], q['v'])
    val = 0.0
    vnow = 0.0
    for i in range(SC_LANES):
        val = s.eq(li, float(i)) * hist[i] + val
        vnow = s.eq(li, float(i)) * now[i] + vnow
    hmax = lane_h - 0.34
    yt = ly0 + s.clamp(val * gain, 0.0, 1.0) * hmax
    fill = s.gt(y, ly0) * s.lt(y, yt) * inpaper
    edge = _line(s, s.abs(y - yt), w * 1.4) * inpaper
    base = _line(s, s.abs(y - ly0), w * 0.6) * inpaper
    sep = _line(s, s.abs(s.fract((SC_TOP - y) / lane_h + 0.5) - 0.5) * lane_h, w * 0.7) * s.gt(x, SC_L) * \
        s.lt(x, SC_R) * s.gt(y, SC_BOT - 0.02) * s.lt(y, SC_TOP + 0.02)
    # (the paper's rulings from the moment: quarter beats, beats, bars - and the bars numbered along the top)
    qd = s.abs(s.fract(q['bh'] * 4.0 + 0.5) - 0.5)
    bd = s.abs(s.fract(q['bh'] + 0.5) - 0.5)
    brd = s.abs(s.fract(q['bh'] / 4.0 + 0.5) - 0.5)
    ruling = (s.smooth(0.06, 0.0, qd) * 0.25 + s.smooth(0.03, 0.0, bd) * 0.6 + s.smooth(0.008, 0.0, brd) * 1.0) * \
        inpaper
    hline = s.smooth(0.05, 0.0, s.abs(s.fract((y - SC_BOT) / (lane_h / 4.0) + 0.5) - 0.5)) * inpaper * 0.18
    bar_n = s.floor(q['bh'] / 4.0 + 0.5)
    xb = (s.fract(q['bh'] / 4.0 + 0.5) - 0.5) * 4.0
    lab = _text(s, xb * 0.9 + 0.05, y - (SC_TOP + 0.36), 0.055, _digits(s, s.mod(bar_n, 100.0), 2)) * s.gt(x, SC_L) * \
        s.lt(x, SC_PEN)
    # (the pens: a line, a dot per lane at its level now; the levels in two digits right of them)
    pen_l = _line(s, s.abs(x - SC_PEN), w * 1.2) * s.gt(y, SC_BOT) * s.lt(y, SC_TOP)
    pdy = y - (ly0 + s.clamp(vnow * gain, 0.0, 1.0) * hmax)
    dot = s.exp((pdy * pdy + (x - SC_PEN) * (x - SC_PEN)) / -0.006)
    num = _text(s, x - (SC_PEN + 0.75), y - (ly0 + lane_h * 0.62), 0.075,
                _digits(s, s.floor(s.clamp(vnow, 0.0, 0.99) * 100.0), 2))
    frame = _rect(s, x, y, SC_L, SC_BOT, SC_R, SC_TOP, w)
    names = 0.0
    for i, nm in enumerate(('KICK', 'SNARE', 'HATS', 'BASS', 'VOX')):
        names = names + _text(s, x - (SC_L + 0.12), y - (SC_TOP - i * lane_h - 0.12), 0.06, [nm])
    pen_col = s.cmix(li / (SC_LANES - 1.0), s.rgb('MX Pen A', '#eafff6'), s.rgb('MX Pen B', '#2ae6a4'))
    paper = s.rgb('MX Paper', '#0d3a2e')
    head = s.smooth(SC_PEN - 1.1, SC_PEN, x) * inpaper * q['k'] * flash_k       # (the print head flaring)
    ink = (1.0 - flash_k * 0.3) + flash_k * 0.5 * q['k']
    col = s.cmix(s.clamp(fill + edge + dot + num + names + head, 0.0, 1.0), paper, pen_col)
    col = s.cmix(s.clamp(dot * vnow, 0.0, 1.0), col, hot)
    kflash = s.eq(li, 0.0) * q['k'] * inpaper
    strength = g0 * (fill * (0.1 + val * 0.16) + edge * (1.1 + val * 0.8) * ink + head * 1.1 + base * 0.25 +
                     sep * 0.3 + ruling * 0.22 +
                     hline + lab * 0.5 + pen_l * 0.5 + dot * (1.5 + vnow * 2.0) + num * 0.8 + frame * 0.35 +
                     kflash * 0.12 + inpaper * 0.02 + names * 0.55)
    return col, strength


# ------------------------------------------------------------------------------------ COLLIDER
CD_LAYERS = (0.62, 0.95, 1.3, 1.7, 2.1, 2.5)
CD_CAL0, CD_CAL1 = 2.9, 3.35
CD_TRACKS = 6


def _draw_collider(s, q, hot, g0):
    """In the 16 x 9 layout's middle: the beam pipe, six tracker layers, the calorimeter's ring of 64 cells and the
    muon chambers' octagon. On every beat (event e = the beat's number) a collision: six tracks - three in each jet,
    back to back, turned by hash(e) - each a circle's arc out of the middle (curling one way or the
    other, as hard as 'MX Field' over its momentum), grown out over the first 'MX Grow' of the beat and fading over it;
    each lit only if hash(e, i) is under 0.45 + 0.55 x the energy (all of them on a kick); hits where a track crosses a
    layer. The calorimeter's towers rise round the ring where the jets land, as tall as the kick and the energy. A
    flash in the middle at the collision."""
    field = s.val('MX Field', 0.2)
    grow = s.val('MX Grow', 0.12)
    w = s.val('MX Line Width', 0.02)
    x, y = _xy(q)
    X_, Y_ = x / 1.04, y / 1.04                                  # (the detector 3.8 m round in the layout's units)
    r = s.sqrt(X_ * X_ + Y_ * Y_) + 0.00001
    a = s.fract(s.atan2(Y_, X_) / TAU)
    e = s.floor(q['b'])
    t = s.fract(q['b'])
    grown = s.smooth(0.0, grow, t)
    fade = s.exp(t * -2.6)
    jet = s.hash(e, 7.7) * TAU
    tracks = 0.0
    hits = 0.0
    hit_r = 0.0
    for rl in CD_LAYERS:
        hit_r = s.max(hit_r, s.smooth(0.07, 0.0, s.abs(r - rl)))
    for i in range(CD_TRACKS):
        jt = jet + (math.pi if i >= 3 else 0.0)
        th = jt + (s.hash(e, i, 1.3) - 0.5) * 0.55
        mom = s.hash(e, i, 2.9) * 0.8 + 0.25
        sg = s.gt(s.hash(e, i, 4.1), 0.5) * 2.0 - 1.0
        R = mom / field
        cx, cy = -s.sin(th) * R * sg, s.cos(th) * R * sg       # (the arc's centre, left or right of its direction)
        dx, dy = X_ - cx, Y_ - cy
        dist = s.abs(s.sqrt(dx * dx + dy * dy) - R)
        # (how far round from the middle: the angle from the start (the origin) about the centre, the way it goes)
        sx, sy = -cx, -cy
        phi = s.atan2(sx * dy - sy * dx, sx * dx + sy * dy) * sg
        length = grown * (CD_CAL0 + 0.15)
        along = s.gt(phi, 0.0) * s.lt(phi * R, length * 1.6) * s.lt(r, CD_CAL0) * s.lt(r, length)
        lit = s.lt(s.hash(e, i, 5.5), s.clamp(q['e'], 0.0, 1.0) * 0.55 + 0.45 + q['k'])
        wt = w * (1.0 + mom * 0.6)
        ln = s.smooth(wt, wt * 0.35, dist) * along * lit
        tracks = s.max(tracks, ln)
        hits = s.max(hits, s.smooth(0.075, 0.0, dist) * along * lit)
    hits = hits * hit_r
    # (the detector)
    pipe = _line(s, s.abs(r - 0.18), w * 0.8)
    lay = 0.0
    for rl in CD_LAYERS:
        lay = s.max(lay, _line(s, s.abs(r - rl), w * 0.5))
    incal = s.gt(r, CD_CAL0) * s.lt(r, CD_CAL1)
    cal_e = _line(s, s.min(s.abs(r - CD_CAL0), s.abs(r - CD_CAL1)), w * 0.7)
    cell = s.abs(s.fract(a * 64.0 + 0.5) - 0.5) / 64.0 * TAU * r
    cal_d = _line(s, cell, w * 0.5) * incal
    oct_r = r * s.cos((s.fract(a * 8.0 + 0.5) - 0.5) / 8.0 * TAU)
    muon = s.max(_line(s, s.abs(oct_r - 3.62), w * 0.7), _line(s, s.abs(oct_r - 3.95), w * 0.7)) * \
        s.lt(s.abs(s.fract(a * 8.0 + 0.5) - 0.5), 0.46)
    # (the towers: round the ring where the jets land, as tall as the kick and the energy)
    ac = (s.floor(a * 64.0) + 0.5) / 64.0 * TAU
    d1 = s.abs(s.atan2(s.sin(ac - jet), s.cos(ac - jet)))
    d2 = s.abs(s.atan2(s.sin(ac - jet - math.pi), s.cos(ac - jet - math.pi)))
    en = s.exp(d1 * d1 / -0.05) + s.exp(d2 * d2 / -0.08) * 0.8 + s.hash(e, s.floor(a * 64.0), 9.1) * 0.12
    tower_h = en * (q['k'] * 0.9 + q['e'] * 0.5 + 0.2) * grown * fade * 1.4
    tower = s.gt(r, CD_CAL1) * s.lt(r, CD_CAL1 + tower_h) * s.lt(s.abs(s.fract(a * 64.0 + 0.5) - 0.5), 0.36)
    calfill = incal * en * grown * fade
    flash = s.exp(r * r / -0.02) * s.exp(t * -14.0) * (1.0 + q['k'] * 2.0)
    col = s.cmix(s.clamp(tower + calfill, 0.0, 1.0), s.rgb('MX Track', '#5ad8ff'), s.rgb('MX Tower', '#3dffb2'))
    col = s.cmix(s.clamp(lay + pipe + cal_e + cal_d + muon - tracks * 2.0 - tower * 2.0, 0.0, 1.0), col,
                 s.rgb('MX Detector', '#2a6f86'))
    col = s.cmix(s.clamp(hits + flash, 0.0, 1.0), col, hot)
    strength = g0 * (tracks * fade * (2.2 + q['k'] * 1.5) + hits * fade * 3.0 + tower * (0.9 + q['k']) +
                     calfill * 0.5 + lay * 0.22 + pipe * 0.4 + cal_e * 0.3 + cal_d * 0.12 + muon * 0.2 + flash * 3.0)
    return col, strength


# ------------------------------------------------------------------------------------ CONSTELL
CS_D = 0.78                    # (the grid's spacing: the points at -3, -1, 1, 3 x CS_D)
CS_N = 10
CS_CX = -1.6                   # (the plot's middle across; the readouts on the right)


def _sym(s, n):
    """Symbol n's point on the 16-point grid in point steps (0 - 3 each way) and its scatter (0 - 1 each way, 0.5 its
    middle): two random numbers - one picks the point (its low two bits across, its high two up), one the scatter."""
    p16 = s.floor(s.hash(n, 0.37) * 16.0)
    h2 = s.hash(n, 1.13)
    return s.mod(p16, 4.0), s.floor(p16 * 0.25), h2, s.fract(h2 * 13.71)


def _draw_constell(s, q, hot, g0):
    """A 16-point constellation (16-QAM) round CS_CX: the decision lines and the axes, the ideal points' crosses,
    the clusters' soft glow; the last ten symbols - one on every 16th (symbol n = the 16ths so far), each on its
    point (hash(n)) scattered by 'MX Scatter' x (0.35 + the hats), the newest sliding from the last over 'MX Slide' of
    its 16th and trailing a line, the older fading; the whole grid turned a step 'MX Phase Step' every bar and
    breathing out with the kick, its lines glowing up on every beat (the symbol clock). Beside it the error (EVM %)
    and the signal to noise (dB) in digits, a bar meter of the energy."""
    scat = s.val('MX Scatter', 0.22)
    slide = s.val('MX Slide', 0.35)
    step = s.val('MX Phase Step', 0.19635)
    w = s.val('MX Line Width', 0.018)
    x, y = _xy(q)
    sc = CS_D * (1.0 + q['k'] * 0.1)
    ph = s.floor(q['bar']) * step + s.sin(q['b'] * 0.7) * 0.02
    cph, sph = s.cos(ph), s.sin(ph)
    # (the plot's own axes: the screen turned back by the phase)
    px_, py_ = x - CS_CX, y
    u = (px_ * cph + py_ * sph) / sc
    v = (py_ * cph - px_ * sph) / sc
    inplot = s.lt(s.abs(px_), 4.3) * s.lt(s.abs(py_), 4.3)
    dec = s.min(s.abs(s.fract(u / 2.0 + 0.5) - 0.5), s.abs(s.fract(v / 2.0 + 0.5) - 0.5)) * 2.0 * sc
    dlines = _line(s, dec, w * 0.6) * s.lt(s.abs(u), 4.0) * s.lt(s.abs(v), 4.0)
    axes = (_line(s, s.abs(u) * sc, w) + _line(s, s.abs(v) * sc, w)) * s.lt(s.abs(u), 4.4) * s.lt(s.abs(v), 4.4)
    iu = s.clamp(s.floor(u / 2.0) * 2.0 + 1.0, -3.0, 3.0)
    iv = s.clamp(s.floor(v / 2.0) * 2.0 + 1.0, -3.0, 3.0)
    du, dv = (u - iu) * sc, (v - iv) * sc
    cross = (_line(s, s.abs(du), w * 0.7) * s.lt(s.abs(dv), 0.12) + _line(s, s.abs(dv), w * 0.7) *
             s.lt(s.abs(du), 0.12)) * s.lt(s.abs(u), 4.0) * s.lt(s.abs(v), 4.0)
    sgm = scat * (0.35 + q['h']) * sc * 1.1 + 0.02
    near = s.exp((du * du + dv * dv) / -(sgm * sgm * 2.0)) * s.lt(s.abs(u), 4.0) * s.lt(s.abs(v), 4.0)
    # (the clusters: the symbols that landed round each point, a speckle dealt again every 16th)
    cluster = s.lt(s.hash(s.floor(u * 30.0), s.floor(v * 30.0), s.floor(q['b'] * 4.0)), near * 0.7) * near
    # (the symbols)
    n0 = s.floor(q['b'] * 4.0)
    f16 = s.fract(q['b'] * 4.0)
    sp_ = scat * (0.35 + q['h'])
    dots = 0.0
    newest = 0.0
    trail = 0.0
    # (in point steps - the points at 0 .. 3, the scatter about them - so the plot's u, v are (u + 3) / 2 there)
    ug, vg = (u + 3.0) * 0.5, (v + 3.0) * 0.5
    ofs = 0.5 * sp_ * 2.0 * 0.5
    pts = []
    for m in range(CS_N + 1):                                   # (each symbol once: the newest slides from the next)
        sx, sy, nx_, ny_ = _sym(s, n0 - float(m))
        pts.append((sx + nx_ * sp_ - ofs, sy + ny_ * sp_ - ofs))
    fade0 = s.exp(f16 * -0.16)
    kd = sc * sc * (4.0 / -0.011)
    for i in range(CS_N):
        tx_, ty_ = pts[i]
        if i == 0:
            fx, fy = pts[1]
            e_ = s.smooth(0.0, slide, f16)
            cx_, cy_ = fx + (tx_ - fx) * e_, fy + (ty_ - fy) * e_
            # (the trail: the line from the last symbol to where the newest is now)
            ax, ay = (ug - fx) * sc, (vg - fy) * sc
            bx, by = (cx_ - fx) * sc, (cy_ - fy) * sc
            hh = s.clamp((ax * bx + ay * by) / (bx * bx + by * by + 0.0001), 0.0, 1.0)
            ex, ey = ax - bx * hh, ay - by * hh
            trail = _line(s, s.sqrt(ex * ex + ey * ey) * 2.0, w * 0.9) * (1.0 - e_ * 0.6)
        else:
            cx_, cy_ = tx_, ty_
        ddx, ddy = ug - cx_, vg - cy_
        dd = s.exp((ddx * ddx + ddy * ddy) * kd)
        if i == 0:
            newest = dd
        dots = s.max(dots, dd * (fade0 * math.exp(-0.16 * i)))
    # (the readouts on the right: EVM %, SNR dB, a meter of the energy)
    evm = s.clamp(sp_ * 24.0, 0.0, 99.0)
    snr = s.clamp(38.0 - evm * 0.8, 0.0, 99.0)
    rx = 3.55
    lab1 = _text(s, x - (rx + 0.3), y - 2.4, 0.065, ['EVM '] + _digits(s, s.floor(evm), 2) + ['  SNR '] +
                 _digits(s, s.floor(snr), 2))
    lab2 = 0.0
    tag = 0.0
    mtr_h = s.clamp(q['e'], 0.0, 1.0) * 3.6
    meter = s.gt(x, rx + 0.2) * s.lt(x, rx + 3.4) * s.gt(y, -3.9) * s.lt(y, -3.9 + 0.35) * \
        s.lt(x - (rx + 0.2), mtr_h * 0.89) * s.lt(s.abs(s.fract((x - rx) / 0.2) - 0.5), 0.38)
    frame = _rect(s, x, y, CS_CX - 4.3, -4.3, CS_CX + 4.3, 4.3, w) + _rect(s, x, y, rx, -4.1, 7.5, 3.3, w * 0.8)
    col = s.cmix(s.clamp(dots * 1.5, 0.0, 1.0), s.rgb('MX Plot Grid', '#1b5c78'), s.rgb('MX Symbol A', '#3ff0ff'))
    col = s.cmix(s.clamp(newest + trail, 0.0, 1.0), col, hot)
    col = s.cmix(s.clamp(lab1 + lab2 + tag + meter, 0.0, 1.0), col, s.rgb('MX Symbol B', '#5d86ff'))
    clock = 0.75 + 0.6 * s.exp(s.fract(q['b']) * -6.0)        # (the grid glowing up on every beat: the symbol clock)
    strength = g0 * ((dlines * 0.7 + axes * 0.9 + cross * 1.0) * clock + cluster * (1.0 + q['k'] * 1.0) * inplot +
                     near * 0.4 * inplot + dots * 2.4 + newest * (3.0 + q['k'] * 2.0) + trail * 1.2 + lab1 * 0.9 +
                     lab2 * 0.9 + tag * 0.6 + meter * 0.7 + frame * 0.35)
    return col, strength


# ------------------------------------------------------------------------------------ TERMINAL
TM_PS = 0.05                   # (a glyph pixel in layout units: a 4 x 6 cell 0.2 x 0.3)
TM_COLS = 76
TM_ROWS = 29


def _draw_terminal(s, q, hot, g0):
    """A console of TM_ROWS x TM_COLS cells (3 x 5 glyphs, 'MX Text'). Two lines start a beat (line L = the 8ths so
    far): the bottom row types line L out over 'MX Type' of its 8th, the rows above it the lines before, the screen
    scrolling up a row as each starts (eased). Line L is one of four kinds by hash(L): words (letters, spaces between),
    a hex dump (pairs of hex digits), a setting (a word, '=', a number), a header ('> ' and a word, brighter); its
    length by hash(L). A block cursor after the typing, on for the first half of each beat. The top row: the bar's
    number and a progress bar filling once a bar with its percentage. On the kick the screen's phosphor flares and the
    typing line goes to reverse video up to the cursor ('MX Kick Flash'), 'MX Hot'; on the snare it turns 'MX Alert';
    faint scanlines."""
    tspeed = s.val('MX Type', 0.75)
    flash_k = s.val('MX Kick Flash', 0.8)
    x, y = _xy(q)
    cw, chh = TM_PS * 4.0, TM_PS * 6.0
    x0 = -TM_COLS * cw * 0.5
    y0 = -4.42                                               # (the bottom row's foot)
    lb = q['b'] * 2.0
    L = s.floor(lb)
    fL = s.fract(lb)
    scroll = (1.0 - s.smooth(0.0, 0.18, fL)) * chh           # (the rows rising into place as a line starts)
    gx = (x - x0) / cw
    gyr = (y - y0 + scroll) / chh
    col_i = s.floor(gx)
    row_i = s.floor(gyr)
    px = s.floor(s.fract(gx) * 4.0)
    py = s.floor(5.0 - s.fract(gyr) * 6.0)
    line = L - row_i
    kind = s.hash(line, 3.3)
    ln_len = s.floor(s.hash(line, 1.7) * 44.0 + 12.0)
    c = col_i
    wd = s.hash(line, c, 0.7)
    # (the four kinds of line)
    is_hdr = s.lt(kind, 0.14)
    is_hex = s.gt(kind, 0.14) * s.lt(kind, 0.42)
    is_set = s.gt(kind, 0.42) * s.lt(kind, 0.62)
    h_ = s.hash(line, c)
    letter = s.floor(h_ * 14.0) + 10.0                       # (A - X)
    hexd = s.floor(h_ * 16.0)                                # (0 - F)
    digit = s.floor(h_ * 10.0)
    eqc = s.floor(s.hash(line, 5.1) * 6.0 + 4.0)             # (where a setting's '=' is)
    words = letter * s.gt(wd, 0.22) - s.lt(wd, 0.22)        # (-1: a space)
    hexl = s.mix(s.lt(s.mod(c, 3.0), 1.5), -1.0, hexd)      # (two hex digits, a space)
    sett = s.mix(s.lt(c, eqc), s.mix(s.eq(c, eqc), digit, 24.0), letter)
    hdr = s.mix(s.lt(c, 1.5), s.mix(s.gt(c, 1.5) * s.gt(wd, 0.12), -1.0, letter),
                s.mix(s.eq(c, 0.0), -1.0, 30.0))
    gi = s.mix(is_hdr, s.mix(is_hex, s.mix(is_set, words, sett), hexl), hdr)
    typed = s.lt(c, s.mix(s.eq(row_i, 0.0), ln_len, ln_len * s.smooth(0.0, tspeed, fL)))
    on = s.gt(gi, -0.5) * typed * s.lt(c, ln_len) * s.gt(col_i, -0.5) * s.lt(col_i, TM_COLS - 0.5) * \
        s.gt(row_i, -0.5) * s.lt(row_i, TM_ROWS - 1.5) * s.lt(y, y0 + (TM_ROWS - 1.0) * chh - TM_PS * 0.6)
    glyph = _glyph(s, s.max(gi, 0.0), px, py) * on
    # (the cursor after the typing)
    cur_c = s.floor(ln_len * s.smooth(0.0, tspeed, fL))
    cursor = s.eq(row_i, 0.0) * s.eq(col_i, cur_c) * s.lt(s.fract(q['b']), 0.5) * s.lt(py, 4.5)
    # (the top row: the bar's number and a progress bar filling once a bar, its percentage)
    ytop = y0 + (TM_ROWS - 1.0) * chh
    topr = s.gt(y, ytop) * s.lt(y, ytop + chh)
    gyt = (y - ytop) / chh
    pyt = s.floor(5.0 - s.fract(gyt) * 6.0)
    barno = _text(s, x - (x0 + cw * 1.0), y - (ytop + chh - TM_PS * 0.5), TM_PS,
                  ['BAR '] + _digits(s, s.mod(s.floor(q['bar']), 10000.0), 4)) * topr
    pb0 = x0 + cw * 12.0
    pbw = cw * 40.0
    prog = s.fract(q['bar'])
    pcell = s.floor((x - pb0) / cw)
    pin = s.gt(x, pb0) * s.lt(x, pb0 + pbw) * topr
    pfill = s.lt(pcell, s.floor(prog * 40.0)) * pin * s.lt(s.fract((x - pb0) / cw), 0.78) * s.lt(pyt, 4.5) * \
        s.gt(pyt, 0.5)
    pedge = pin * (s.lt(pyt, 0.5) + s.eq(pyt, 4.0)) * 0.5
    pct = _text(s, x - (pb0 + pbw + cw), y - (ytop + chh - TM_PS * 0.5), TM_PS,
                _digits(s, s.floor(prog * 100.0), 2)) * topr
    # (the typing line on the kick and the snare; scanlines)
    newl = s.eq(row_i, 0.0)
    inv = newl * s.gt(col_i, -0.5) * s.lt(col_i, cur_c + 0.5) * q['k'] * flash_k        # (reverse video)
    flare = (1.0 - flash_k * 0.3) + flash_k * (0.35 * q['k'] + 0.4 * s.exp(s.fract(q['b']) * -7.0))
    scan = 0.82 + 0.18 * s.cos(y / TM_PS * math.pi)
    tcol = s.rgb('MX Text', '#ffb12e')
    col = s.cmix(s.clamp(newl * q['sn'] * 1.3, 0.0, 1.0), tcol, s.rgb('MX Alert', '#ff4a26'))
    col = s.cmix(s.clamp(newl * q['k'] * 0.8 + is_hdr * 0.35 + cursor, 0.0, 1.0), col, hot)
    strength = g0 * scan * (glyph * (0.55 + is_hdr * 0.5 + newl * (0.35 + q['k'] * 1.2)) * flare *
                            (1.0 - s.clamp(inv, 0.0, 1.0) * 0.85) + inv * (1.0 - glyph) * 0.8 + cursor * 1.6 +
                            barno * 0.8 + pfill * (0.9 + q['k'] * 0.5) + pedge * 0.6 + pct * 0.9 +
                            s.gt(y, y0) * s.lt(y, ytop + chh) * 0.012)
    return col, strength


# ------------------------------------------------------------------------------------ EYEDIAGRAM
EY_UI = 6.6                    # (a unit interval across, in layout units: the window two of them)
EY_A = 1.15                    # (from one level to the next, in layout units)
EY_N = 10


def _draw_eyediagram(s, q, hot, g0):
    """A scope's graticule (10 x 8 divisions); the last EY_N symbols' traces (one every 16th: symbol n = the 16ths so
    far) laid over each other across two unit intervals: each goes from symbol n-1's level to n's at the left
    crossing and on to n+1's at the right, over 'MX Rise' of a unit interval (a smoothstep), its crossings shifted by
    a jitter of 'MX Jitter' x (0.3 + the hats) and its levels by a noise of 'MX Noise' x (1 - 0.75 x the kick) - so the
    three eyes open on the kick; each line as wide all along (its slope worked out), the older fainter, the crowded
    rails the brightest ('MX Eye A' sparse to 'MX Eye B' to 'MX Hot' crowded), all of them flaring on the kick and
    the newest most ('MX Kick Flash'). Readouts: the eye's height and width in digits."""
    rise = s.val('MX Rise', 0.42)
    flash_k = s.val('MX Kick Flash', 0.8)
    jit = s.val('MX Jitter', 0.07)
    noise = s.val('MX Noise', 0.16)
    w = s.val('MX Line Width', 0.024)
    x, y = _xy(q)
    u = x / EY_UI                                              # (-1.2 .. 1.2: the crossings at -0.5 and 0.5)
    yv = y / EY_A
    inscope = s.lt(s.abs(x), 7.4) * s.lt(s.abs(y), 4.0)
    # (the graticule)
    gx_ = s.abs(s.fract(x / 1.48 + 0.5) - 0.5) * 1.48
    gy_ = s.abs(s.fract(y / 1.0 + 0.5) - 0.5) * 1.0
    grat = (_line(s, gx_, w * 0.5) + _line(s, gy_, w * 0.5)) * inscope
    axes = (_line(s, s.abs(x), w * 0.8) + _line(s, s.abs(y), w * 0.8)) * inscope
    ticks = (s.lt(s.abs(s.fract(x / 0.296 + 0.5) - 0.5), 0.1) * s.lt(s.abs(y), 0.1) +
             s.lt(s.abs(s.fract(y / 0.2 + 0.5) - 0.5), 0.1) * s.lt(s.abs(x), 0.1)) * inscope
    n0 = s.floor(q['b'] * 4.0)
    f16 = s.fract(q['b'] * 4.0)
    # (in level steps: the four levels 0 - 3, so the screen's yv is (yv + 3) / 2 and the noise and slopes halved)
    yl = (yv + 3.0) * 0.5
    jj2 = jit * (0.3 + q['h']) * 2.0 / rise
    nn2 = noise * (1.0 - q['k'] * 0.75)
    # (the levels once each: trace i runs symbol n0-i-1's to n0-i's to n0-i+1's, so neighbours share them)
    lev = [s.floor(s.hash(n0 + 1.0 - float(m), 0.53) * 4.0) for m in range(EY_N + 2)]
    dif = [lev[m] - lev[m + 1] for m in range(EY_N + 1)]
    ul = (u + 0.5) / rise + 0.5
    ur = (u - 0.5) / rise + 0.5
    k_sl = 6.0 * 2.0 * EY_A / (EY_UI * rise)
    fade0 = s.exp(f16 * -0.09)
    w0 = w / (EY_A * 2.0)
    w1 = w0 * 0.35
    acc = 0.0
    newest = 0.0
    for i in range(EY_N):
        a0 = lev[i + 2]
        d2, d1 = dif[i], dif[i + 1]
        hj = s.hash(n0 - float(i), 1.7)
        dj = (hj - 0.5) * jj2
        dn = (s.fract(hj * 7.31) - 0.5) * nn2
        zl, zr = ul - dj, ur - dj
        tl = s.clamp(zl, 0.0, 1.0)
        tr = s.clamp(zr, 0.0, 1.0)
        yt = a0 + d1 * s.smooth(0.0, 1.0, zl) + d2 * s.smooth(0.0, 1.0, zr) + dn
        slope = (d1 * (tl - tl * tl) + d2 * (tr - tr * tr)) * (k_sl * 0.5)
        d = s.abs(yl - yt) / s.sqrt(slope * slope + 1.0)
        ln = s.smooth(w0, w1, d) * (fade0 * math.exp(-0.12 * i))
        acc = acc + ln
        if i == 0:
            newest = ln
    acc = acc * inscope
    newest = newest * inscope
    dens = s.clamp(acc * 0.33, 0.0, 1.0)
    col = s.cmix(s.smooth(0.0, 0.5, dens), s.rgb('MX Eye A', '#2a55ff'), s.rgb('MX Eye B', '#3fe9ff'))
    col = s.cmix(s.smooth(0.5, 1.0, dens) + newest * 0.6, col, hot)
    eh = s.clamp((1.0 - nn2 * 2.0) * 99.0, 0.0, 99.0)
    ew = s.clamp((1.0 - jj2 * rise - rise * 0.5) * 99.0, 0.0, 99.0)
    lab1 = _text(s, x - 1.5, y + 3.42, 0.08, ['WIDTH '] + _digits(s, s.floor(ew), 2) + ['  HEIGHT '] +
                 _digits(s, s.floor(eh), 2))
    lab2 = 0.0
    frame = _rect(s, x, y, -7.4, -4.0, 7.4, 4.0, w)
    col = s.cmix(s.clamp(grat + axes + ticks + frame + lab1 + lab2 - acc * 3.0, 0.0, 1.0), col,
                 s.rgb('MX Graticule', '#1f6b8c'))
    bflash = s.exp(s.fract(q['b']) * -6.0) * flash_k                             # (the scope triggering on the beat)
    pump = (1.0 - flash_k * 0.6) + q['k'] * flash_k * 0.9 + bflash * 1.0
    strength = g0 * (acc * pump + newest * (0.6 + q['k'] * flash_k * 2.0) +
                     (grat * 0.1 + axes * 0.24) * (1.0 + bflash * 1.6) + ticks * 0.35 + frame * 0.3 + lab1 * 0.7 +
                     lab2 * 0.7)
    return col, strength


# ------------------------------------------------------------------------------------ the builders
def _screen_surface53(kind, draw):
    def build(name, palette='STEEL', glow=1.0):
        m = _new(name, kind)
        t = _T(m)
        c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.5)
        k = c['knobs']
        s = S(t)
        q = _screen53(s)
        col, strength = draw(s, q, X(s, k['MX Hot']), X(s, k['MX Glow']) * q['gl'])
        return _emit_only(t, m, col, strength, palette)
    build.__name__ = kind.lower()
    build.__doc__ = draw.__doc__
    return build


waterfall = _screen_surface53('WATERFALL', _draw_waterfall)
stripchart = _screen_surface53('STRIPCHART', _draw_stripchart)
collider = _screen_surface53('COLLIDER', _draw_collider)
constell = _screen_surface53('CONSTELL', _draw_constell)
terminal = _screen_surface53('TERMINAL', _draw_terminal)
eyediagram = _screen_surface53('EYEDIAGRAM', _draw_eyediagram)
DRAW = {'WATERFALL': _draw_waterfall, 'STRIPCHART': _draw_stripchart, 'COLLIDER': _draw_collider,
        'CONSTELL': _draw_constell, 'TERMINAL': _draw_terminal, 'EYEDIAGRAM': _draw_eyediagram}

_REG = (('WATERFALL', waterfall, 'Signal Waterfall', 'A radio\'s waterfall display: the spectrum scrolling down the '
                                                    'screen, the spectrum now above it'),
        ('STRIPCHART', stripchart, 'Strip Chart', 'A chart recorder: five pens - kick, snare, hats, bass, vocals - on '
                                                  'grid paper scrolling to the left'),
        ('COLLIDER', collider, 'Collider', 'A particle detector\'s event display: a collision on every beat throwing '
                                           'out curling tracks'),
        ('CONSTELL', constell, 'Constellation', 'A digital radio\'s 16-point constellation: a symbol landing on every '
                                                '16th'),
        ('TERMINAL', terminal, 'Terminal', 'A console typing out lines on the 8ths, flaring on the beat, reverse '
                                           'video on the kick'),
        ('EYEDIAGRAM', eyediagram, 'Eye Diagram', 'An oscilloscope\'s eye pattern opening and flaring on the kick'))
for _k, _fn, _lab, _desc in _REG:
    surfaces.BUILDERS[_k] = _fn
    if not any(kk == _k for kk, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab

# (each kind's technique knobs, for Preset Settings' Its Technique)
TECH = {
    'WATERFALL': (('MX Waterfall Gain', 'Gain'), ('MX Kick Flash', 'Kick Flash'), ('MX Line Width', 'Line Width')),
    'STRIPCHART': (('MX Trace Gain', 'Pen Gain'), ('MX Kick Flash', 'Kick Flash'), ('MX Line Width', 'Line Width')),
    'COLLIDER': (('MX Field', 'Field'), ('MX Grow', 'Grow'), ('MX Line Width', 'Line Width')),
    'CONSTELL': (('MX Scatter', 'Scatter'), ('MX Slide', 'Slide'), ('MX Phase Step', 'Phase Step'),
                 ('MX Line Width', 'Line Width')),
    'TERMINAL': (('MX Type', 'Typing'), ('MX Kick Flash', 'Kick Flash')),
    'EYEDIAGRAM': (('MX Rise', 'Rise'), ('MX Jitter', 'Jitter'), ('MX Noise', 'Noise'), ('MX Kick Flash', 'Kick Flash'),
                   ('MX Line Width', 'Line Width')),
}
for _nm, _lab in (('MX Fall A', 'Fall Low'), ('MX Fall B', 'Fall High'), ('MX Rule', 'Rulings'),
                  ('MX Pen A', 'First Pen'), ('MX Pen B', 'Last Pen'), ('MX Paper', 'Paper'), ('MX Track', 'Tracks'),
                  ('MX Tower', 'Towers'), ('MX Detector', 'Detector'), ('MX Plot Grid', 'Plot Grid'),
                  ('MX Symbol A', 'Symbols'), ('MX Symbol B', 'Readouts'), ('MX Text', 'Text'), ('MX Alert', 'Alert'),
                  ('MX Eye A', 'Sparse'), ('MX Eye B', 'Crowded'), ('MX Graticule', 'Graticule')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_COLORS):
        surfaces.EXTRA_COLORS.append((_nm, _lab))
for _kind, _ks in TECH.items():
    for _nm, _lab in _ks:
        if not any(n == _nm for n, _l in surfaces.EXTRA_VALUES):
            surfaces.EXTRA_VALUES.append((_nm, _lab))
