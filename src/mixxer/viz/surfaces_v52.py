"""v52 Surfaces: six more pictures for MX Screen (round 24, Modular 3), written like surfaces_v51's: each picture is
drawn by a _draw_* function that only uses S's methods and arithmetic, so the same drawing builds the nodes here and
runs on numpy arrays for the tests and the previews.

  RADARSWEEP   Radar Sweep: a radar's round screen - range rings, bearing lines, ticks and bearings round the rim - the
               sweep going round once a bar with its phosphor afterglow, the targets drawn again each time it passes
               them (as many as the song is loud, swelling on the kick), clutter where the band under it is loud, a
               ping going out on every beat
  LISSAJOUS    Lissajous Scope: a vector scope's trace on its graticule - a Lissajous figure (x = cos a t, y = cos(b t +
               phase)) changing shape on every bar (1:2, 2:3, 3:4 ...), the last bar's fading behind it, its phase
               drifting with the beats and the bass, as big as the song is loud, punched out by the kick
  TRACES       Circuit Traces: a dark board of traces in one maze (Truchet tiles, their corners cut at 45 degrees), a
               pulse of light running along every trace from cell to cell a cell on every beat, as many seen as the
               band under them is loud; vias, copper pours, chips; the traces flashing on the kick
  HEXHUD       Hex HUD: a honeycomb of data cells lit whole by a ring going out on every beat, a scan line climbing once
               a bar and flickers on the hats; readouts changing on the beat; alerts on the snare
  DATAWALL     Data Wall: a control room's wall of 6 x 4 panels dealt one of five readouts every eight bars - spectrum
               bars, a gauge, numbers, a scope trace, blinking dots - frames lit on the kick, alerts on the snare
  WARPGRID     Warp Grid: a fine grid of light like spacetime fabric, pulled into a well by every kick (the well
               jumping to a new place each bar), pushed out where each snare lands, the bass's well circling; the lines
               as fine everywhere on screen, brighter and toward 'MX Grid B' where they are warped
(v52's names kept clear of the older Looks' and surfaces': RADAR_SCOPE (v34), CIRCUIT_BOARD (v28b), RING_TUNNEL (v29b)
and the surface CIRCUIT (v28b) are taken - bl_v52 checks no new key was used before.)
"""
import math

from .. import glyphs
from . import surfaces
from .surfaces import _T, _core, _new  # noqa: F401
from .surfaces_v43 import S, X, _emit_only  # noqa: F401
from .surfaces_v50 import _screen  # noqa: F401
from .surfaces_v51 import SCREEN_H, _screen_surface

TAU = 2.0 * math.pi
DIG = glyphs.DIGIT_CODES
VIEW_H = 10.0 * 18.0 / 35.0 * 9.0 / 16.0      # (the half-height the Looks' camera sees of the screen: 35 mm at 10 m)
VIEW_K = SCREEN_H / VIEW_H                     # (the pictures are laid out on 16 x 9 and drawn into what is seen)


def _xy(q):
    """The screen's place in the pictures' 16 x 9 m layout, stretched so that layout fills what the camera sees."""
    return q['x'] * VIEW_K, q['y'] * VIEW_K


def _digit_bit(s, d, px, py):
    """1 where digit d (0 - 9) lights its 3 x 5 cell at column px (0 - 3; 3 the gap) and row py (0 - 5; 5 the gap)."""
    code = 0.0
    for i, cd in enumerate(DIG):
        code = s.eq(d, float(i)) * float(cd) + code
    bit = s.mod(s.floor((code + 0.5) / s.m('POWER', 2.0, py * 3.0 + px)), 2.0)    # (+ 0.5: a GPU's division may
    return bit * s.lt(px, 2.5) * s.lt(py, 4.5)                                       # land a hair under a whole)


def _line(s, d, w):
    """A line w wide at distance d (the same units), its edge eased over a third of it."""
    return s.smooth(w, w * 0.35, d)


# ------------------------------------------------------------------------------------ RADARSWEEP
def _draw_radar(s, q, hot, g0):
    """X, Y the screen in half-heights; r, a the radius and the angle (turns clockwise from the top). Inside 'MX Scope
    Radius': range rings a quarter of it apart, bearing lines every 30 degrees, and outside it ticks every 5 degrees
    (longer every 10 and 30) and the bearings (000 - 330) in the 3 x 5 digits. The sweep at fract(bars x 'MX Sweep
    Turns'), its afterglow exp(-'MX Afterglow' x the turns since it passed). The targets: 36 sectors x 6 rings of
    cells, each drawn again each time the sweep passes its middle (a share 'MX Targets' x (0.5 + 0.6 energy) of them
    lit), a blip at a random place in it, drawn out along the arc like a radar return, as bright as the sweep has just
    passed it and swelling on the kick. Clutter (speckles drawn again as the sweep passes) as dense as the band under
    it (mx_lvl); a ping going out from the middle on every beat x 'MX Ping'."""
    R = s.val('MX Scope Radius', 0.84)
    turns = s.val('MX Sweep Turns', 1.0)
    decay = s.val('MX Afterglow', 4.5)
    dens = s.val('MX Targets', 0.14)
    w = s.val('MX Line Width', 0.0035)
    ping_k = s.val('MX Ping', 0.6)
    x, y = _xy(q)
    X_, Y_ = x / SCREEN_H, y / SCREEN_H
    r = s.sqrt(X_ * X_ + Y_ * Y_) + 0.00001
    a = s.fract(s.atan2(X_, Y_) / TAU)
    inside = s.smooth(R + 0.004, R - 0.004, r)
    sw = s.fract(q['bar'] * turns)
    dl = s.fract(sw - a)
    after = s.exp(dl * -decay) * inside
    arc = s.min(dl, 1.0 - dl) * TAU * r
    sweep = _line(s, arc, w * 1.6) * inside
    # (the graticule)
    rings = R / 4.0
    dr = s.abs(s.fract(r / rings + 0.5) - 0.5) * rings
    ring_l = _line(s, dr, w) * inside
    rim = _line(s, s.abs(r - R), w * 1.8)
    db = s.abs(s.fract(a * 12.0 + 0.5) - 0.5) / 12.0 * TAU * r
    bear = _line(s, db, w * 0.8) * inside * s.smooth(0.03, 0.12, r)
    ti = s.floor(a * 72.0 + 0.5)
    dt = s.abs(a * 72.0 - ti) / 72.0 * TAU * r
    tl = s.lt(s.mod(ti + 0.5, 6.0), 1.0) * 0.016 + s.lt(s.mod(ti + 0.5, 2.0), 1.0) * 0.012 + 0.016
    tick = _line(s, dt, w) * s.gt(r, R) * s.lt(r, tl + R)
    # (the bearings: three digits on each 30 degrees, their tops outward)
    ps = 0.0085
    rt = R + 0.078
    L = s.floor(s.mod(s.floor(a * 12.0 + 0.5) + 0.5, 12.0))
    da = s.fract(a - L / 12.0 + 0.5) - 0.5
    gx = da * TAU * rt / (ps * 4.0) + 1.5
    gy = (rt + ps * 2.5 - r) / ps
    j = s.floor(gx)
    N = L * 30.0
    Nh = N + 0.5                                     # (whole numbers kept off the floor's edge on the GPU)
    d0, d1, d2 = s.floor(Nh / 100.0), s.floor(s.mod(Nh, 100.0) / 10.0), s.floor(s.mod(Nh, 10.0))
    dg = s.eq(j, 0.0) * d0 + s.eq(j, 1.0) * d1 + s.eq(j, 2.0) * d2
    lab = _digit_bit(s, dg, s.floor(s.fract(gx) * 4.0), s.floor(gy)) * s.gt(gx, 0.0) * s.lt(gx, 3.0) * s.gt(gy, 0.0)
    # (the targets, each drawn again as the sweep passes its cell)
    na, nr = 36.0, 6.0
    cw = R / nr
    ca = s.floor(a * na)
    cr = s.floor(r / cw)
    ac = (ca + 0.5) / na
    gen = s.floor(q['bar'] * turns - ac)
    pres = s.lt(s.hash(ca, cr, gen), dens * (q['e'] * 0.6 + 0.5)) * s.gt(cr, 0.5) * s.lt(cr, nr - 0.5)
    at = (ca + 0.25 + s.hash(ca, cr, gen + 0.31) * 0.5) / na
    rt_ = (cr + 0.3 + s.hash(ca, cr, gen + 0.73) * 0.4) * cw
    drd = r - rt_
    dta = (s.fract(a - at + 0.5) - 0.5) * TAU * r
    size = (s.hash(ca, cr, gen + 0.11) * 0.7 + 0.5) * (q['k'] * 0.35 + 1.0) * s.min(r * 2.2, 1.0) * 0.011
    dbl = (drd * drd + dta * dta * 0.16) / (size * size)
    since = s.fract(sw - at)
    tgt = s.exp(dbl * -1.0) * pres * s.exp(since * -2.0) * inside
    # (clutter: speckles where the band under it is loud, drawn again as the sweep passes)
    gp = s.floor(q['bar'] * turns - a)
    spk = s.lt(s.hash(s.floor(X_ * 150.0), s.floor(Y_ * 150.0), gp), q['lv'] * 0.06 + 0.004)
    clutter = spk * s.exp(dl * -decay * 0.7) * inside * s.smooth(0.05, 0.2, r)
    # (a ping out from the middle on every beat)
    fb = s.fract(q['b'])
    ping = s.exp(s.abs(r - fb * R) / -0.006) * (1.0 - fb) * (1.0 - fb) * ping_k * inside
    col = s.cmix(s.clamp(tgt * 2.0, 0.0, 1.0), s.rgb('MX Radar A', '#18ff6a'), s.rgb('MX Radar B', '#d4ff4a'))
    col = s.cmix(s.clamp(tgt * q['k'] * 0.7, 0.0, 1.0), col, hot)
    strength = g0 * ((ring_l + bear) * 0.22 + rim * 0.5 + tick * 0.4 + lab * 0.45 + after * 0.1 + inside * 0.008 +
                     sweep * 1.5 + tgt * (q['k'] * 0.9 + 1.8) + clutter * 0.7 + ping * 0.8)
    return col, strength


# ------------------------------------------------------------------------------------ LISSAJOUS
LISSA = ((1.0, 2.0), (2.0, 3.0), (3.0, 4.0), (3.0, 5.0), (1.0, 3.0), (4.0, 5.0), (2.0, 5.0), (5.0, 6.0))


def _pick(s, i, table, col):
    v = 0.0
    for n, row in enumerate(table):
        v = s.eq(i, float(n)) * row[col] + v
    return v


def _lissa(s, X_, Y_, A, B, fa, fb, phi):
    """The distance (in the screen's half-heights) to the Lissajous figure x = A cos(fa t), y = B cos(fb t + phi): its
    implicit form T_fb(x / A)^2 + T_fa(y / B)^2 - 2 T_fb T_fa cos(fa phi) - sin^2(fa phi) = 0 (the Chebyshev
    polynomials T_n(c) = cos(n arccos c)), over its slope worked out term by term."""
    Xn = s.clamp(X_ / A, -0.9995, 0.9995)
    Yn = s.clamp(Y_ / B, -0.9995, 0.9995)
    tx = s.m('ARCCOSINE', Xn)
    ty = s.m('ARCCOSINE', Yn)
    P = s.cos(tx * fb)
    Q = s.cos(ty * fa)
    dP = fb * s.sin(tx * fb) / s.max(s.sin(tx), 0.02)
    dQ = fa * s.sin(ty * fa) / s.max(s.sin(ty), 0.02)
    c = s.cos(phi * fa)
    sn = s.sin(phi * fa)
    F = P * P + Q * Q - P * Q * c * 2.0 - sn * sn
    Fx = (P - Q * c) * dP * 2.0 / A
    Fy = (Q - P * c) * dQ * 2.0 / B
    ax_, ay_ = s.abs(X_ / A), s.abs(Y_ / B)
    inside = s.smooth(1.02, 0.995, ax_) * s.smooth(1.02, 0.995, ay_)
    soft = s.smooth(1.12, 0.96, ax_) * s.smooth(1.12, 0.96, ay_)       # (the glow fading out past the figure's box)
    return s.abs(F) / (s.sqrt(Fx * Fx + Fy * Fy) + 0.002), inside, soft


def _draw_lissajous(s, q, hot, g0):
    """X, Y the screen in half-heights. The graticule: divisions 0.3 apart over 10 x 6 of them, the middle lines with
    ticks every fifth of one. The trace: the Lissajous figure of this bar (1:2, 2:3, 3:4, 3:5, 1:3, 4:5, 2:5, 5:6 in
    turn), A = 'MX Scope Size' x 1.3 (0.75 + 0.35 energy) across and 'MX Scope Size' (...) up, punched out by the kick x
    'MX Kick Punch'; its phase drifting 'MX Phase Drift' turns a beat, swung by the bass; a line 'MX Trace Width' wide
    everywhere (its distance worked out on the screen), brighter where it crosses itself; the last bar's figure
    fading behind it over the bar's first beat."""
    size = s.val('MX Scope Size', 0.7)
    w = s.val('MX Trace Width', 0.006)
    drift = s.val('MX Phase Drift', 0.045)
    punch = s.val('MX Kick Punch', 0.16)
    grat_k = s.val('MX Graticule Light', 0.3)
    x, y = _xy(q)
    X_, Y_ = x / SCREEN_H, y / SCREEN_H
    amp = (q['e'] * 0.35 + 0.75) * (q['k'] * punch + 1.0) * size
    A, B = amp * 1.3, amp
    bar_i = s.floor(q['bar'])
    phi = (q['b'] * drift + q['tk'] * 0.03 + s.sin(q['b'] * math.pi) * q['bass'] * 0.05) * TAU
    i0 = s.floor(s.mod(bar_i + 0.5, 8.0))
    i1 = s.floor(s.mod(bar_i + 7.5, 8.0))
    d0, in0, so0 = _lissa(s, X_, Y_, A, B, _pick(s, i0, LISSA, 0), _pick(s, i0, LISSA, 1), phi)
    d1, in1, so1 = _lissa(s, X_, Y_, A, B, _pick(s, i1, LISSA, 0), _pick(s, i1, LISSA, 1), phi)
    wl = w * (q['k'] * 0.5 + 1.0)
    tr0 = _line(s, d0, wl) * in0 + s.exp(d0 / (wl * -2.5)) * 0.25 * so0
    fade = s.exp(s.fract(q['bar']) * -6.0)
    tr1 = (_line(s, d1, wl) * 0.7 * in1 + s.exp(d1 / (wl * -2.5)) * 0.15 * so1) * fade
    # (the graticule)
    dv = 0.3
    gbox = s.lt(s.abs(X_), 1.5 + 0.004) * s.lt(s.abs(Y_), 0.9 + 0.004)
    gxl = s.abs(s.fract(X_ / dv + 0.5) - 0.5) * dv
    gyl = s.abs(s.fract(Y_ / dv + 0.5) - 0.5) * dv
    grid = s.max(_line(s, gxl, 0.0022), _line(s, gyl, 0.0022)) * gbox
    tk = dv / 5.0
    tx_ = s.abs(s.fract(X_ / tk + 0.5) - 0.5) * tk
    ty_ = s.abs(s.fract(Y_ / tk + 0.5) - 0.5) * tk
    ticks = (_line(s, tx_, 0.0022) * s.lt(s.abs(Y_), 0.018) + _line(s, ty_, 0.0022) * s.lt(s.abs(X_), 0.018)) * gbox
    frame = s.max(_line(s, s.abs(s.abs(X_) - 1.5), 0.004) * s.lt(s.abs(Y_), 0.904),
                  _line(s, s.abs(s.abs(Y_) - 0.9), 0.004) * s.lt(s.abs(X_), 1.504))
    trace = tr0 + tr1
    col = s.cmix(s.clamp(trace, 0.0, 1.0), s.rgb('MX Graticule', '#2a8a74'), s.rgb('MX Trace', '#3dffa0'))
    col = s.cmix(s.clamp(tr0 * q['k'] * 0.35, 0.0, 1.0), col, hot)
    strength = g0 * ((grid * 0.6 + ticks * 0.8 + frame) * grat_k + trace * (q['e'] * 0.4 + 0.9) *
                     (q['k'] * 0.45 + 1.0) * 1.3 + gbox * 0.008)
    return col, strength


# ------------------------------------------------------------------------------------ WARPGRID
def _well(s, x, y, cx, cy, A, sig, acc):
    """Add a gaussian well (amplitude A, radius sig) at (cx, cy) to the warped grid's u, v and their slopes."""
    u, v, ux, uy, vx, vy, wa = acc
    dx, dy = x - cx, y - cy
    g = s.exp((dx * dx + dy * dy) / (sig * sig) * -1.0)
    Ag = g * A
    k2 = -2.0 / (sig * sig)
    return (u + Ag * dx, v + Ag * dy, ux + Ag * (dx * dx * k2 + 1.0), uy + Ag * dx * dy * k2,
            vx + Ag * dx * dy * k2, vy + Ag * (dy * dy * k2 + 1.0), wa + s.abs(Ag))


def _ring(s, x, y, cx, cy, A, R, sr, acc):
    """Add a ring wave (amplitude A out along the radius, at radius R, sr wide) round (cx, cy) to u, v and slopes."""
    u, v, ux, uy, vx, vy, wa = acc
    dx, dy = x - cx, y - cy
    r = s.sqrt(dx * dx + dy * dy) + 0.001
    e = (r - R) / sr
    g = s.exp(e * e * -1.0)
    h = g * A / r
    hp = (g * e * (-2.0 / sr) / r - g / (r * r)) * A
    hr = hp / r
    return (u + h * dx, v + h * dy, ux + h + dx * dx * hr, uy + dx * dy * hr, vx + dx * dy * hr, vy + h + dy * dy * hr,
            wa + s.abs(g * A))


def _draw_warpgrid(s, q, hot, g0):
    """x, y the screen in metres. The grid's lines where u, v are whole multiples of 'MX Grid Spacing', u = x + the
    wells' pulls (A g (x - c), g = exp(-|p - c|^2 / sigma^2)) and v the same in y: the kick's well (A = 'MX Kick Pull'
    x 0.9 x the kick, its place jumping each bar), the snare's push (-'MX Snare Push' x the snare, where it lands
    this beat) and the bass's circling well; each line 'MX Line Width' wide everywhere on screen (the distance over
    the slope |grad u| worked out term by term), every fourth bolder; brighter and toward 'MX Grid B' where it is
    warped, lifted by the band under it (mx_lvl)."""
    sp = s.val('MX Grid Spacing', 0.42)
    w = s.val('MX Line Width', 0.009)
    pull = s.val('MX Kick Pull', 1.0)
    push = s.val('MX Snare Push', 0.8)
    sig = s.val('MX Well Size', 1.7)
    x, y = _xy(q)
    acc = (x, y, 1.0, 0.0, 0.0, 1.0, 0.0)
    bi = s.floor(q['bar'])
    kx, ky = s.sin(bi * 1.7) * 3.0, s.cos(bi * 1.3) * 1.6
    acc = _well(s, x, y, kx, ky, q['k'] * pull * 0.9, sig, acc)
    fb = s.fract(q['b'])
    acc = _ring(s, x, y, kx, ky, (1.0 - fb) * (1.0 - fb) * pull * 0.5, fb * 8.0 + 0.3, 0.6, acc)
    bt = s.floor(q['b'])
    sx, sy = s.hash(bt, 1.0) * 11.0 - 5.5, s.hash(bt, 2.0) * 6.0 - 3.0
    acc = _well(s, x, y, sx, sy, q['sn'] * push * -0.8, sig * 0.8, acc)
    bx, by = s.cos(q['b'] * 0.21) * 4.5, s.sin(q['b'] * 0.21) * 2.2
    acc = _well(s, x, y, bx, by, q['bass'] * 0.55, sig * 1.5, acc)
    u, v, ux, uy, vx, vy, warp = acc
    kr = s.sqrt((x - kx) * (x - kx) + (y - ky) * (y - ky))
    ring_l = s.exp((kr - fb * 8.0 - 0.3) * (kr - fb * 8.0 - 0.3) / -0.18) * (1.0 - fb) * (1.0 - fb)
    core = s.exp(kr * kr / -0.25) * q['k'] + s.exp(((x - sx) * (x - sx) + (y - sy) * (y - sy)) / -0.2) * q['sn']
    gu = s.sqrt(ux * ux + uy * uy) + 0.02
    gv = s.sqrt(vx * vx + vy * vy) + 0.02
    du = s.abs(s.fract(u / sp + 0.5) - 0.5) * sp / gu
    dv = s.abs(s.fract(v / sp + 0.5) - 0.5) * sp / gv
    mu = s.lt(s.mod(s.floor(u / sp + 0.5) + 0.5, 4.0), 1.0)
    mv = s.lt(s.mod(s.floor(v / sp + 0.5) + 0.5, 4.0), 1.0)
    lu = _line(s, du, (mu * 0.7 + 1.0) * w) * (mu * 0.5 + 0.6)
    lv_ = _line(s, dv, (mv * 0.7 + 1.0) * w) * (mv * 0.5 + 0.6)
    lines = s.max(lu, lv_)
    halo = s.exp(s.min(du, dv) / (w * -4.0)) * 0.16
    dens = s.clamp(gu * gv - 1.0, 0.0, 3.0)
    wk = s.clamp(warp * 1.6 + dens * 0.25, 0.0, 1.0)
    col = s.cmix(wk, s.rgb('MX Grid A', '#2b5cff'), s.rgb('MX Grid B', '#ff38d6'))
    col = s.cmix(s.clamp(q['k'] * wk * 0.3, 0.0, 1.0), col, hot)
    vig = s.smooth(1.25, 0.45, s.sqrt(x * x / 64.0 + y * y / 20.25))
    strength = g0 * ((lines + halo) * (q['lv'] * 0.6 + 0.22) * (wk * 2.2 + ring_l * 4.0 + 0.45) *
                     (q['k'] * 0.4 + 1.0) * (vig * 0.7 + 0.3) + core * 0.35)
    return col, strength


# ------------------------------------------------------------------------------------ CIRCUIT
def _chamfer(s, ex, ey):
    """The distance to a trace round a cell's corner at (ex, ey) from it: straight along the cell's middle lines, its
    corner cut at 45 degrees (the level 0.5 of max(|ex|, |ey|, 0.625 (|ex| + |ey|)) - the slope 1 on the straights,
    0.884 on the cut)."""
    ax, ay = s.abs(ex), s.abs(ey)
    sq = s.max(ax, ay)
    ch = (ax + ay) * 0.625
    cut = s.gt(ch, sq)
    n = s.max(sq, ch)
    return s.abs(n - 0.5) / (cut * -0.116 + 1.0)


def _draw_traces(s, q, hot, g0):
    """x, y the screen in metres, in cells 'MX Cell Size' wide. Each cell a Truchet tile: two traces joining its
    edges' middles round one pair of opposite corners or the other (by chance), each a right angle with its corner cut
    at 45 degrees like a circuit board's, so the traces wind through the board in one maze. Each trace is given a
    way along it (round its corner anticlockwise where that corner is even, clockwise where it is odd), so the
    pulses of light running along them carry on from cell to cell: one a cell, moving 'MX Pulse Speed' cells on
    every beat (eased), as many seen as the band under them is loud (mx_lvl). Bare patches of board (a share 'MX Bare
    Board' of 2 x 2-cell blocks, hatched like a copper pour), a via where a trace ends at one; pads on a share 'MX Pad
    Share' of the edges' middles; chips (a share 'MX Chips' of 6 x 4-cell blocks: a dark body over the traces, pins
    along two sides, a light flashing on the snare); the traces brighter on the kick."""
    c = s.val('MX Cell Size', 0.55)
    tw = s.val('MX Trace Width', 0.1)
    speed = s.val('MX Pulse Speed', 1.0)
    chips = s.val('MX Chips', 0.2)
    pads = s.val('MX Pad Share', 0.06)
    empty_k = s.val('MX Bare Board', 0.3)
    x, y = _xy(q)
    gx, gy = x / c + 100.0, y / c + 100.0
    i, j = s.floor(gx), s.floor(gy)
    fx, fy = s.fract(gx) - 0.5, s.fract(gy) - 0.5
    o = s.gt(s.hash(i, j, 1.0), 0.5)
    sx = 1.0 - o * 2.0
    c1x, c2x = sx * -0.5, sx * 0.5
    e1x, e1y = fx - c1x, fy + 0.5
    e2x, e2y = fx - c2x, fy - 0.5
    d1, d2 = _chamfer(s, e1x, e1y), _chamfer(s, e2x, e2y)
    n1 = s.lt(d1, d2)
    d = s.min(d1, d2)
    emp = s.lt(s.hash(s.floor(i / 2.0), s.floor(j / 2.0), 9.0), empty_k)     # (bare 2 x 2-cell patches)
    trace = _line(s, d, tw * 0.5) * (1.0 - emp)
    # (the way along: the corner's parity; the place along: the angle round it, a quarter turn a cell)
    p1 = s.floor(s.mod(i + j + o + 0.5, 2.0))        # (corner 1 is (i + o, j); corner 2 (i + 1 - o, j + 1))
    p2 = s.floor(s.mod(i + j + 2.5 - o, 2.0))
    par = s.mix(n1, p2, p1)
    sg = 1.0 - par * 2.0
    psi = s.mix(n1, s.atan2(e2y, e2x), s.atan2(e1y, e1x))
    along = sg * psi / (math.pi * 0.5)
    ph = s.fract(along - q['tk'] * speed)
    pulse = s.exp((1.0 - ph) * -7.0) * trace * (s.smooth(0.2, 0.75, q['lv']) * 0.85 + 0.15)
    # (pads on some of the edges' middles; a hole in each)
    ax_, ay_ = s.abs(fx), s.abs(fy)
    dtb = s.sqrt(fx * fx + (0.5 - ay_) * (0.5 - ay_))
    dlr = s.sqrt((0.5 - ax_) * (0.5 - ax_) + fy * fy)
    tb = s.lt(dtb, dlr)
    sy_ = s.m('SIGN', fy + 0.0001)
    sx_ = s.m('SIGN', fx + 0.0001)
    mid_x = s.mix(tb, i * 2.0 + 1.0 + sx_, i * 2.0 + 1.0)
    mid_y = s.mix(tb, j * 2.0 + 1.0, j * 2.0 + 1.0 + sy_)
    dm = s.min(dtb, dlr)
    ni, nj = s.mix(tb, i + sx_, i), s.mix(tb, j, j + sy_)                      # (the cell across that edge)
    emp_n = s.lt(s.hash(s.floor(ni / 2.0), s.floor(nj / 2.0), 9.0), empty_k)
    dead = s.abs(emp - emp_n)                                                   # (a trace ends there: a via)
    is_pad = s.max(s.lt(s.hash(mid_x, mid_y, 3.0), pads) * (1.0 - emp), dead)
    pad = s.smooth(0.125, 0.105, dm) * s.smooth(0.035, 0.055, dm) * is_pad
    hole = s.smooth(0.04, 0.03, dm) * is_pad
    # (chips: 5 x 3-cell blocks, the body over the traces, pins along the top and the bottom)
    bx, by = gx / 6.0, gy / 4.0
    is_chip = s.lt(s.hash(s.floor(bx), s.floor(by), 7.0), chips)
    lx, ly = s.fract(bx) * 6.0, s.fract(by) * 4.0
    body = s.gt(lx, 0.8) * s.lt(lx, 5.2) * s.gt(ly, 0.85) * s.lt(ly, 3.15) * is_chip
    pinrow = (s.gt(ly, 0.5) * s.lt(ly, 0.85) + s.gt(ly, 3.15) * s.lt(ly, 3.5)) * s.gt(lx, 1.0) * s.lt(lx, 5.0)
    pin = pinrow * s.lt(s.abs(s.fract(lx * 2.0) - 0.5), 0.17) * is_chip
    clear = (1.0 - body) * (1.0 - pinrow * is_chip)
    mark = _line(s, s.min(s.abs(lx - 1.05), s.abs(ly - 1.1)), 0.02) * s.lt(lx, 4.95) * s.gt(lx, 1.0) * \
        s.lt(ly, 2.9) * s.gt(ly, 1.05) * body
    ld = s.sqrt((lx - 4.7) * (lx - 4.7) + (ly - 2.8) * (ly - 2.8))
    led = s.smooth(0.07, 0.035, ld) * body
    blink = s.gt(s.hash(s.floor(bx), s.floor(by), s.floor(q['b'] * 4.0)), 0.55)
    # (the silkscreen's dots on the grid's corners)
    vx_, vy_ = s.fract(gx + 0.5) - 0.5, s.fract(gy + 0.5) - 0.5
    dot = s.smooth(0.035, 0.02, s.sqrt(vx_ * vx_ + vy_ * vy_)) * clear * (1.0 - emp)
    hatch = s.lt(s.abs(s.fract((gx + gy) * 4.0) - 0.5), 0.12) * emp * clear * s.smooth(0.13, 0.2, dm)   # (the pour)
    tr = trace * clear
    pu = pulse * clear
    pa = (pad - hole) * clear
    col = s.cmix(s.clamp(tr + pa + dot + hatch, 0.0, 1.0), s.rgb('MX Board', '#071a1c'),
                 s.rgb('MX Trace A', '#127d78'))
    col = s.cmix(s.clamp(pu * 1.5, 0.0, 1.0), col, s.rgb('MX Trace B', '#45f0ff'))
    col = s.cmix(s.clamp(pin + body * 0.4, 0.0, 1.0), col, s.rgb('MX Chip', '#8a98a8'))
    col = s.cmix(s.clamp(led + pu * q['k'] * 0.5, 0.0, 1.0), col, hot)
    strength = g0 * (0.028 + tr * (q['lv'] * 0.25 + q['k'] * 0.35 + 0.22) + pu * (q['k'] * 0.6 + 2.0) + pa * 0.5 +
                     dot * 0.12 + hatch * 0.05 + pin * 0.4 + body * 0.012 + mark * 0.06 +
                     led * (blink * 0.6 + q['sn'] * 2.5 + 0.2))
    return col, strength


# ------------------------------------------------------------------------------------ HEXHUD
def _draw_hexhud(s, q, hot, g0):
    """x, y the screen in metres, in hexagons 'MX Hex Size' across (pointy-topped, each the nearer centre of two offset
    grids). Each hexagon's edge a fine line; whole hexagons lit by what passes them: a ring going out from the middle
    on every beat (brighter on the kick), the scan line going up the screen once a bar (a fading trail behind it),
    flickers on the hats; some cells reading two digits that change on every beat; on the snare a few cells flash
    'MX Alert'; all of it lifted by the band under it (mx_lvl)."""
    size = s.val('MX Hex Size', 0.5)
    ew = s.val('MX Line Width', 0.022)
    ring_k = s.val('MX Ring Light', 1.0)
    scan_k = s.val('MX Scan Light', 0.8)
    data_k = s.val('MX Data Cells', 0.06)
    x, y = _xy(q)
    ux, uy = x / size, y / size
    rx, ry = 1.0, 1.7320508
    ax_, ay_ = s.mod(ux, rx) - 0.5, s.mod(uy, ry) - ry * 0.5
    bx_, by_ = s.mod(ux - 0.5, rx) - 0.5, s.mod(uy - ry * 0.5, ry) - ry * 0.5
    m = s.lt(ax_ * ax_ + ay_ * ay_, bx_ * bx_ + by_ * by_)
    gx, gy = s.mix(m, bx_, ax_), s.mix(m, by_, ay_)
    idx, idy = ux - gx, uy - gy
    hd = s.max(s.abs(gx) * 0.5 + s.abs(gy) * 0.8660254, s.abs(gx))
    e = 0.5 - hd
    edge = _line(s, e * size, ew * 0.5)
    inner = s.smooth(0.0, 0.06, e)
    ccx, ccy = idx * size, idy * size
    rc = s.sqrt(ccx * ccx + ccy * ccy)
    fb = s.fract(q['b'])
    ringv = s.exp(s.abs(rc - fb * 9.5) / -0.4) * (1.0 - fb) * (q['k'] * 0.9 + 0.4) * ring_k
    ys = s.fract(q['bar']) * 9.6 - 4.8
    dy = ys - ccy
    scan = (s.exp(s.abs(dy) / -0.22) + s.exp(s.max(dy, 0.0) / -1.1) * s.gt(dy, 0.0) * 0.35) * scan_k
    flick = s.lt(s.hash(idx, idy, s.floor(q['b'] * 4.0)), q['h'] * 0.08 + 0.03)
    alert = s.lt(s.hash(idx, idy, s.floor(q['b']) + 0.5), 0.025) * s.gt(q['sn'], 0.12)
    lit = s.clamp(ringv + scan + flick * 0.8, 0.0, 1.6)
    # (data cells: two digits)
    is_d = s.lt(s.hash(idx, idy, 5.0), data_k)
    val = s.floor(s.hash(idx, idy, s.floor(q['b'])) * 100.0)
    ps = 0.07
    tx = (gx / ps) / 4.0 + 1.0
    ty = 2.5 - gy / ps
    dig = s.mix(s.lt(tx, 1.0), s.floor(s.mod(val + 0.5, 10.0)), s.floor((val + 0.5) / 10.0))
    txt = _digit_bit(s, dig, s.floor(s.fract(tx) * 4.0), s.floor(ty)) * s.gt(tx, 0.0) * s.lt(tx, 2.0) * \
        s.gt(ty, 0.0) * is_d
    fill = inner * (lit * 0.55 + q['lv'] * 0.05 + is_d * 0.05)
    col = s.cmix(s.clamp(fill * 1.4 + txt, 0.0, 1.0), s.rgb('MX Hex A', '#1aa9ff'), s.rgb('MX Hex B', '#6af4ff'))
    col = s.cmix(alert, col, s.rgb('MX Alert', '#ff6a2b'))
    col = s.cmix(s.clamp(ringv * q['k'] * 0.4, 0.0, 1.0), col, hot)
    strength = g0 * (edge * (lit * 0.9 + q['lv'] * 0.3 + 0.1) + fill * (q['k'] * 0.4 + 1.0) +
                     txt * (lit * 0.8 + 0.7) + inner * alert * (q['sn'] * 1.6 + 0.4)) * (q['bass'] * 0.2 + 0.9)
    return col, strength


# ------------------------------------------------------------------------------------ DATAWALL
def _draw_datawall(s, q, hot, g0):
    """x, y the screen in metres: a wall of 6 x 4 panels, each with a frame, corner brackets and a header of blocks
    like a label with a light blinking on the beat, showing one of five readouts (by chance, dealt again every 8
    bars): bars of the spectrum under it (mx_lvl) in segments; a round gauge of the energy, the bass or the kick, with
    its needle and its value in digits; rows of numbers changing on every half beat, one row lit going down on the
    beats; a scope trace swung by the bass and the hats (its line as wide all along); a field of dots blinking on the
    16ths with the hats. Frames brighter on the kick; on the snare a panel or two flash 'MX Alert'."""
    gut = s.val('MX Gutter', 0.18)
    lw = s.val('MX Line Width', 0.014)
    cols, rows, mg = 6.0, 4.0, 0.3
    pw = (16.0 - mg * 2.0 - gut * (cols - 1.0)) / cols
    ph = (9.0 - mg * 2.0 - gut * (rows - 1.0)) / rows
    x, y = _xy(q)
    cx = (x + 8.0 - mg + gut * 0.5) / (pw + gut)
    cy = (4.5 - y - mg + gut * 0.5) / (ph + gut)
    I, J = s.floor(cx), s.floor(cy)
    px = s.fract(cx) * (pw + gut) - gut * 0.5
    py = s.fract(cy) * (ph + gut) - gut * 0.5
    on = s.gt(I, -0.5) * s.lt(I, cols - 0.5) * s.gt(J, -0.5) * s.lt(J, rows - 0.5)
    inside = s.gt(px, 0.0) * s.lt(px, pw) * s.gt(py, 0.0) * s.lt(py, ph) * on
    deal = s.floor(q['bar'] / 8.0)
    tp = s.floor(s.hash(I, J, deal) * 5.0)
    # (the frame and its corner brackets)
    ex = s.min(px, pw - px)
    ey = s.min(py, ph - py)
    frame = _line(s, s.min(s.abs(ex), s.abs(ey)), lw * 0.5) * s.gt(ex, -lw) * s.gt(ey, -lw) * on
    brk = s.max(_line(s, s.abs(ex), lw * 1.4) * s.lt(ey, 0.22), _line(s, s.abs(ey), lw * 1.4) * s.lt(ex, 0.22)) * \
        s.gt(ex, -lw * 2.0) * s.gt(ey, -lw * 2.0) * on
    # (the header: blocks like a label, a light on the beat)
    hh = 0.2
    hv = s.lt(py, hh) * inside
    chw = 0.07
    ci = s.floor((px - 0.12) / chw)
    blk = s.gt(s.hash(I, J, ci + deal * 7.0), 0.35) * s.lt(s.abs(s.fract((px - 0.12) / chw) - 0.5), 0.36) * \
        s.gt(py, 0.06) * s.lt(py, 0.14) * s.gt(px, 0.12) * s.lt(px, pw * 0.45) * hv
    ldd = s.sqrt((px - (pw - 0.16)) * (px - (pw - 0.16)) + (py - 0.1) * (py - 0.1))
    beat_on = s.gt(s.hash(I, J, s.floor(q['b'])), 0.4)
    hled = s.smooth(0.045, 0.03, ldd) * hv * (beat_on * (1.0 - s.fract(q['b'])) + 0.15)
    hline = _line(s, s.abs(py - hh), lw * 0.35) * s.gt(px, 0.05) * s.lt(px, pw - 0.05) * inside
    # (the content: u across 0 - 1, v down 0 - 1)
    x0, y0 = 0.12, hh + 0.08
    cw_, ch_ = pw - 0.24, ph - hh - 0.16
    u = (px - x0) / cw_
    v = (py - y0) / ch_
    cin = s.gt(u, 0.0) * s.lt(u, 1.0) * s.gt(v, 0.0) * s.lt(v, 1.0) * inside
    # 0: bars of the spectrum in segments
    nb = 14.0
    fu = s.fract(u * nb)
    hgt = s.clamp(q['lv'] * 0.85, 0.0, 1.0)
    seg = s.lt(s.fract((1.0 - v) * 16.0), 0.72)
    bars = s.gt(fu, 0.16) * s.lt(fu, 0.84) * s.lt(1.0 - v, hgt) * seg
    btop = bars * s.gt(1.0 - v, 0.75)
    # 1: a round gauge
    gxm, gym = (u - 0.5) * cw_, (0.62 - v) * ch_
    gr = s.sqrt(gxm * gxm + gym * gym)
    R = ch_ * 0.48
    th = s.atan2(gxm, gym)
    fth = (th + math.pi * 0.75) / (math.pi * 1.5)
    gsel = s.floor(s.hash(I, J, deal + 0.5) * 3.0)
    gval = s.clamp(s.eq(gsel, 0.0) * q['e'] + s.eq(gsel, 1.0) * q['bass'] + s.eq(gsel, 2.0) * q['k'], 0.0, 1.0)
    band = s.gt(gr, R * 0.8) * s.lt(gr, R) * s.gt(fth, 0.0) * s.lt(fth, 1.0)
    garc = band * s.lt(fth, gval)
    gdim = band * 0.12
    tka = s.abs(s.fract(fth * 10.0 + 0.5) - 0.5) / 10.0 * math.pi * 1.5 * gr
    gtick = _line(s, tka, lw * 0.4) * s.gt(gr, R * 1.04) * s.lt(gr, R * 1.12) * s.gt(fth, -0.01) * s.lt(fth, 1.01)
    na = gval * math.pi * 1.5 - math.pi * 0.75
    ndist = s.abs(gxm * s.cos(na) - gym * s.sin(na))
    needle = _line(s, ndist, lw * 0.5) * s.lt(gr, R * 0.78) * s.gt(gxm * s.sin(na) + gym * s.cos(na), 0.0)
    gvn = s.floor(gval * 99.0)
    gps = ch_ * 0.035
    gtx = gxm / (gps * 4.0) + 1.0
    gty = (-ch_ * 0.12 - gym) / gps + 2.5
    gdg = s.mix(s.lt(gtx, 1.0), s.floor(s.mod(gvn + 0.5, 10.0)), s.floor((gvn + 0.5) / 10.0))
    gtxt = _digit_bit(s, gdg, s.floor(s.fract(gtx) * 4.0), s.floor(gty)) * s.gt(gtx, 0.0) * s.lt(gtx, 2.0) * \
        s.gt(gty, 0.0)
    gauge = s.clamp(garc + gdim + gtick + needle + gtxt, 0.0, 1.0)
    # 2: rows of numbers
    nx_, ny_ = 10.0, 6.0
    tu, tv = u * nx_, v * ny_
    trow, tcol = s.floor(tv), s.floor(tu)
    tdig = s.floor(s.hash(I * 13.0 + tcol, J * 7.0 + trow, s.floor(q['b'] * 2.0)) * 10.0)
    tpx = s.floor(s.fract(tu) * 4.0)
    tpy = s.floor(s.fract(tv) * 6.0)
    hi_row = s.eq(trow, s.floor(s.mod(s.floor(q['b']) + 0.5, ny_)))
    nums = _digit_bit(s, tdig, tpx, tpy) * (hi_row * 1.2 + 0.5)
    # 3: a scope trace
    f1 = (u * 2.5 - q['b'] * 0.5) * TAU
    f2 = (u * 7.0 + q['b']) * TAU
    a1, a2 = q['bass'] * 0.6 + 0.4, q['h'] * 0.5 + 0.1
    yv = s.sin(f1) * a1 * 0.3 + s.sin(f2) * a2 * 0.12 + 0.5
    dydu = s.cos(f1) * a1 * 0.3 * 2.5 * TAU + s.cos(f2) * a2 * 0.12 * 7.0 * TAU
    slope = dydu * ch_ / cw_
    sdist = s.abs(v - yv) * ch_ / s.sqrt(slope * slope + 1.0)
    strace = _line(s, sdist, lw * 0.7) + s.exp(sdist / (lw * -3.0)) * 0.25
    sgrid = s.max(_line(s, s.abs(s.fract(u * 4.0 + 0.5) - 0.5) * cw_ / 4.0, lw * 0.25),
                  _line(s, s.abs(s.fract(v * 4.0 + 0.5) - 0.5) * ch_ / 4.0, lw * 0.25)) * 0.25
    scope = s.clamp(strace + sgrid, 0.0, 1.4)
    # 4: dots blinking on the 16ths
    du_, dv_ = u * 12.0, v * 7.0
    dlit = s.lt(s.hash(I * 17.0 + s.floor(du_), J * 11.0 + s.floor(dv_), s.floor(q['b'] * 4.0)), q['h'] * 0.4 + 0.18)
    dd = s.max(s.abs(s.fract(du_) - 0.5), s.abs(s.fract(dv_) - 0.5))
    dots = s.lt(dd, 0.28) * (dlit * 0.85 + 0.12)
    content = (s.eq(tp, 0.0) * bars + s.eq(tp, 1.0) * gauge + s.eq(tp, 2.0) * nums + s.eq(tp, 3.0) * scope +
               s.eq(tp, 4.0) * dots) * cin
    hot_c = (s.eq(tp, 0.0) * btop + s.eq(tp, 1.0) * (garc * s.gt(gval, 0.8) + needle)) * cin
    alert = s.lt(s.hash(I, J, s.floor(q['b']) + 0.25), 0.1) * q['sn']
    col = s.cmix(s.clamp(content + blk * 0.5, 0.0, 1.0), s.rgb('MX Panel A', '#1d8fd8'), s.rgb('MX Panel B', '#5fe8ff'))
    col = s.cmix(s.clamp(hot_c + hled, 0.0, 1.0), col, s.rgb('MX Panel C', '#ffb22e'))
    col = s.cmix(s.clamp(alert * (frame + brk) * 2.0, 0.0, 1.0), col, s.rgb('MX Alert', '#ff4d2e'))
    strength = g0 * ((frame * 0.45 + brk * 0.9) * (q['k'] * 0.6 + 1.0) * (alert * 1.5 + 1.0) + hline * 0.3 +
                     blk * 0.35 + hled * 1.6 + content * (q['lv'] * 0.3 + 0.9) + inside * 0.012)
    return col, strength


# ------------------------------------------------------------------------------------ the materials
radarsweep = _screen_surface('RADARSWEEP', _draw_radar)
lissajous = _screen_surface('LISSAJOUS', _draw_lissajous)
traces = _screen_surface('TRACES', _draw_traces)
hexhud = _screen_surface('HEXHUD', _draw_hexhud)
datawall = _screen_surface('DATAWALL', _draw_datawall)
warpgrid = _screen_surface('WARPGRID', _draw_warpgrid)
DRAW = {'RADARSWEEP': _draw_radar, 'LISSAJOUS': _draw_lissajous, 'TRACES': _draw_traces,
        'HEXHUD': _draw_hexhud, 'DATAWALL': _draw_datawall, 'WARPGRID': _draw_warpgrid}

_REG = (('RADARSWEEP', radarsweep, 'Radar Sweep', 'A radar\'s round screen: the sweep going round once a bar, targets '
                                                  'lit as it passes them'),
        ('LISSAJOUS', lissajous, 'Lissajous Scope', 'A vector scope\'s trace: a Lissajous figure changing shape on '
                                                    'every bar'),
        ('TRACES', traces, 'Circuit Traces', 'A board of traces in one maze, pulses of light running along them on '
                                             'the beat'),
        ('HEXHUD', hexhud, 'Hex HUD', 'A honeycomb of data cells lit by rings, a scan line and flickers'),
        ('DATAWALL', datawall, 'Data Wall', 'A wall of panels: bars, gauges, numbers, scopes and dots reading the '
                                            'song'),
        ('WARPGRID', warpgrid, 'Warp Grid', 'A grid of light like spacetime fabric, pulled into wells by the drums'))
for _k, _fn, _lab, _desc in _REG:
    surfaces.BUILDERS[_k] = _fn
    if not any(kk == _k for kk, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab

# (each kind's technique knobs, for Preset Settings' Its Technique)
TECH = {
    'RADARSWEEP': (('MX Sweep Turns', 'Sweeps a Bar'), ('MX Afterglow', 'Afterglow'), ('MX Targets', 'Targets'),
                   ('MX Ping', 'Ping'), ('MX Line Width', 'Line Width')),
    'LISSAJOUS': (('MX Scope Size', 'Size'), ('MX Phase Drift', 'Drift'), ('MX Kick Punch', 'Kick Punch'),
                  ('MX Trace Width', 'Line Width'), ('MX Graticule Light', 'Graticule')),
    'TRACES': (('MX Cell Size', 'Cell Size'), ('MX Pulse Speed', 'Pulse Speed'), ('MX Bare Board', 'Bare Board'),
               ('MX Chips', 'Chips'), ('MX Pad Share', 'Pads'), ('MX Trace Width', 'Trace Width')),
    'HEXHUD': (('MX Hex Size', 'Cell Size'), ('MX Ring Light', 'Rings'), ('MX Scan Light', 'Scan'),
               ('MX Data Cells', 'Data Cells'), ('MX Line Width', 'Line Width')),
    'DATAWALL': (('MX Gutter', 'Gutter'), ('MX Line Width', 'Line Width')),
    'WARPGRID': (('MX Grid Spacing', 'Spacing'), ('MX Kick Pull', 'Kick Pull'), ('MX Snare Push', 'Snare Push'),
                 ('MX Well Size', 'Well Size'), ('MX Line Width', 'Line Width')),
}
for _nm, _lab in (('MX Radar A', 'Sweep'), ('MX Radar B', 'Targets'), ('MX Trace', 'Trace'),
                  ('MX Graticule', 'Graticule'), ('MX Board', 'Board'), ('MX Trace A', 'Traces'),
                  ('MX Trace B', 'Pulses'), ('MX Chip', 'Chips'), ('MX Hex A', 'Edges'), ('MX Hex B', 'Cells'),
                  ('MX Alert', 'Alert'), ('MX Panel A', 'Panels'), ('MX Panel B', 'Readouts'),
                  ('MX Panel C', 'Highlights'), ('MX Grid A', 'Grid'), ('MX Grid B', 'Warped')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_COLORS):
        surfaces.EXTRA_COLORS.append((_nm, _lab))
for _kind, _ks in TECH.items():
    for _nm, _lab in _ks:
        if not any(n == _nm for n, _l in surfaces.EXTRA_VALUES):
            surfaces.EXTRA_VALUES.append((_nm, _lab))
