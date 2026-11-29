"""v51 Surfaces: four more pictures for MX Screen (round 23, Modular 2), written with surfaces_v43's shader math (S /
X) like surfaces_v50's. Each picture is drawn by a _draw_* function that only uses S's methods and arithmetic, so the
same drawing builds the nodes here and runs on numpy arrays for the tests and the previews.

  POLARTUNNEL  Polar Tunnel: the demo-scene tunnel - the screen wrapped round a tube by angle and 1 / radius - a grid
               of light lines flying at you, jumping on each beat and turning a step on it, its cells lit like data by
               the spectrum across the screen and flashing on the kick, a ring of light flying at you to land on every
               beat, coloured near ('MX Tunnel A') to far ('MX Tunnel B'), the far end lost in the dark
  METABALLS    Metaball Lines: six blobs of light - the kick's, the snare's, the hats', the bass's and two of the
               energy's - as big as their drum, stepping round on the beat, merging where they meet; drawn as the
               contour lines of their field like a map, the blobs' own outline bright, each line coloured by the blobs
               it is nearest ('MX Ball 1' to 'MX Ball 3')
  KALIFRACT    Kaleido Fractal: a kaleidoscope folded into a Kali-set fractal (p = |p| / p.p - c, seven times) - a lace
               of glowing filaments - the fold's constant stepping on the beat so the lace re-forms on each, zooming
               in on the kick, turning a step a bar, coloured by how deep each filament is ('MX Lace A' to 'MX Lace B')
  MATRIXRAIN   Matrix Rain: columns of glyphs (a 3 x 5 font of sixteen digits and katakana-like signs) falling a cell
               at a time on the 16ths, each column's trail as long as its band of the spectrum, the heads white-hot and
               flaring on the kick, the glyphs changing as they fall ('MX Rain A' old to 'MX Rain B' new)
"""
import math

from .. import glyphs
from . import surfaces
from .surfaces import _T, _core, _new  # noqa: F401
from .surfaces_v43 import S, X, _emit_only  # noqa: F401
from .surfaces_v50 import _screen

TAU = 2.0 * math.pi
SCREEN_H = 4.5          # (MX Screen's half-height at the Looks' 16 x 9 m: the pictures work in its units)


# ------------------------------------------------------------------------------------ POLARTUNNEL
def _draw_polartunnel(s, q, hot, g0):
    """X, Y the screen in its half-heights; r, a its radius and angle (turns). The tube: depth z = 'MX Tunnel Radius'
    / r, round u = (a + z 'MX Tunnel Twist') x sides + the beats stepped x 'MX Beat Turn', along v = (z + T) x 'MX
    Tunnel Rings', T = beats x 'MX Tunnel Speed' + beats stepped x 'MX Beat Jump' (flying at you, jumping on each
    beat). The grid lines (u and v whole) as wide everywhere on screen ('MX Line Width': the distance to them worked
    out on the screen), lit by the band under them (mx_lvl) and the kick; a share of the cells ('MX Cell Light' x the
    band) lit whole toward 'MX Hot', flashing on the kick; a ring flying from the far end to reach you on every beat
    (brighter on the snare); near 'MX Tunnel A' to far 'MX Tunnel B', the far end fading into the dark."""
    R0 = s.val('MX Tunnel Radius', 0.5)
    na = s.floor(s.val('MX Tunnel Sides', 36.0) + 0.5)
    nz = s.val('MX Tunnel Rings', 4.0)
    spd = s.val('MX Tunnel Speed', 0.35)
    jump = s.val('MX Beat Jump', 0.45)
    tw = s.val('MX Tunnel Twist', 0.035)
    turn = s.val('MX Beat Turn', 0.5)
    w = s.val('MX Line Width', 0.0032)
    dens = s.val('MX Cell Light', 0.14)
    X_, Y_ = q['x'] / SCREEN_H, q['y'] / SCREEN_H
    r = s.sqrt(X_ * X_ + Y_ * Y_) + 0.0004
    a = s.atan2(Y_, X_) / TAU
    z = R0 / r
    T = q['b'] * spd + q['tk'] * jump
    u = (a + z * tw) * na + q['tk'] * turn
    v = (z + T) * nz
    du = s.abs(s.fract(u + 0.5) - 0.5)
    dv = s.abs(s.fract(v + 0.5) - 0.5)
    su = du / na * TAU * r                      # (on the screen: round, an arc; along, dz r^2 / R0)
    sv = dv / nz * r * r / R0
    line = s.max(s.smooth(w, w * 0.25, su), s.smooth(w, w * 0.25, sv))
    halo = s.exp(s.min(su, sv) / (w * -5.0)) * 0.18
    cu = s.mod(s.floor(u), na)
    cv = s.floor(v)
    lit = s.gt(s.hash(cu, cv, 3.0), 1.0 - dens * (q['lv'] * 1.3 + 0.35))
    inset = s.smooth(0.12, 0.2, s.min(du, dv))
    flick = s.gt(s.hash(cu, cv, s.floor(q['b'] * 2.0)), 0.25)       # (each lit cell blinking on the 8ths)
    cell = lit * inset * (flick * 0.6 + 0.4)
    zr = (1.0 - s.fract(q['b'])) * (1.0 - s.fract(q['b'])) * 7.0 + 0.2   # (the beat's ring: far to here)
    ring = s.exp(s.abs(z - zr) * r * r / R0 / (w * -7.0)) * (q['sn'] * 1.4 + 0.5)
    fog = s.exp(z * -0.32)
    col = s.cmix(s.smooth(0.3, 2.2, z), s.rgb('MX Tunnel A', '#ff2fa8'), s.rgb('MX Tunnel B', '#22d3ff'))
    col = s.cmix(s.clamp(cell * q['k'] * 0.9 + ring * 0.5, 0.0, 1.0), col, hot)
    strength = g0 * fog * ((line + halo) * (q['lv'] * 0.9 + 0.3) * (q['k'] * 0.7 + 1.0) +
                           cell * (q['k'] * 1.1 + 0.3) + ring)
    return col, strength


# ------------------------------------------------------------------------------------ METABALLS
# (each blob: its drum, its size (half-heights), its path's sizes across and up, speeds, phase)
MB_BALLS = (('k', 0.36, 0.75, 0.42, 0.9, 1.3, 0.0), ('sn', 0.30, 1.15, 0.55, 1.4, 0.8, 1.9),
            ('h', 0.20, 1.35, 0.62, 2.1, 1.7, 3.7), ('bass', 0.40, 0.55, 0.35, 0.6, 1.1, 5.1),
            ('e', 0.26, 1.25, 0.48, 1.1, 2.3, 2.6), ('e', 0.22, 0.95, 0.66, 1.7, 0.7, 4.4))


def _draw_metaballs(s, q, hot, g0):
    """Blob i at (sin(fx T + p) x ax, cos(fy T + 1.7 p) x ay), T = beats x 0.05 + beats stepped x 'MX Beat Step',
    radius r_i x 'MX Ball Size' x (0.55 + 0.9 x its drum); the field f = sum r_i^2 / d_i^2. Its contour lines: g =
    ln f, a line every 1 / 'MX Line Count' of g, 'MX Line Width' wide everywhere on screen (the distance |g - line| /
    |grad g|, grad g = grad f / f worked out term by term); the outline (f = 1) bright, the lines fading outward, the
    blobs' insides a dim glow ('MX Ball Fill'); coloured by the blobs it is nearest (weighted by their share of f) -
    'MX Ball 1', 'MX Ball 2', 'MX Ball 3' by turns - toward 'MX Hot' as the kick swells."""
    n = s.val('MX Line Count', 3.0)
    w = s.val('MX Line Width', 0.0045)
    size = s.val('MX Ball Size', 0.72)
    step = s.val('MX Beat Step', 0.22)
    fill_k = s.val('MX Ball Fill', 0.04)
    X_, Y_ = q['x'] / SCREEN_H, q['y'] / SCREEN_H
    T = q['b'] * 0.05 + q['tk'] * step
    cols = (s.rgb('MX Ball 1', '#ff4d6d'), s.rgb('MX Ball 2', '#ffb347'), s.rgb('MX Ball 3', '#3de1ff'))
    f = gx = gy = csum = None
    for i, (drv, r0, ax, ay, fx, fy, ph) in enumerate(MB_BALLS):
        cx = s.sin(T * fx + ph) * ax
        cy = s.cos(T * fy + ph * 1.7) * ay
        rad = size * (q[drv] * 0.9 + 0.55) * r0
        dx, dy = X_ - cx, Y_ - cy
        d2 = dx * dx + dy * dy + 0.0004
        c = rad * rad / d2
        cg = c / d2 * -2.0
        cc = s.cscale(cols[i % 3], c)
        if f is None:
            f, gx, gy, csum = c, cg * dx, cg * dy, cc
        else:
            f, gx, gy, csum = f + c, gx + cg * dx, gy + cg * dy, s.cadd(csum, cc)
    g = s.m('LOGARITHM', f + 0.000001, math.e)
    grad = s.sqrt(gx * gx + gy * gy) / (f + 0.000001) + 0.0005
    gn = g * n
    dist = s.abs(s.fract(gn + 0.5) - 0.5) / n / grad
    idx = s.floor(gn + 0.5)
    outline = s.eq(idx, 0.0)
    out_k = s.exp(s.min(idx, 0.0) * 0.3) * (1.0 - s.gt(idx, 3.5)) * (1.0 - s.max(idx, 0.0) * 0.2)  # (fading out;
    #                                                                                three inside, dimmer in)
    wl = w * (outline * 0.9 + 1.0) * (q['k'] * 0.5 + 1.0)
    line = s.smooth(wl, wl * 0.3, dist) * out_k * (outline * 1.6 + 0.7)
    halo = s.exp(dist / (wl * -4.0)) * out_k * 0.2
    inside = s.smooth(-0.15, 0.25, g)
    col = s.cscale(csum, 1.0 / (f + 0.000001))
    col = s.cmix(s.clamp(q['k'] * outline * 0.7, 0.0, 1.0), col, hot)
    strength = g0 * ((line + halo) * (q['lv'] * 0.6 + 0.55) * (q['k'] * 0.6 + 1.0) + inside * fill_k *
                     (q['e'] * 0.6 + 0.6))
    return col, strength


# ------------------------------------------------------------------------------------ KALIFRACT
KF_ITER = 7


def _draw_kalifract(s, q, hot, g0):
    """The screen (half-heights) turned a step each bar ('MX Bar Turn' of a wedge) and folded into a kaleidoscope of
    'MX Folds' mirrored wedges, scaled by 'MX Zoom' / (1 + 'MX Kick Zoom' x the kick); then seven times p = |p| / p.p -
    c, c = ('MX Fold X', 'MX Fold Y') + 'MX Fold Swing' x (cos, sin) of the beats stepped x 1.3, 0.9 (a new lace on
    each beat). Each pass's filaments (its axes) drawn as wide everywhere on screen - the distance to them over the
    folds' stretch so far (the product of 1 / p.p) - 'MX Lace Width' x (2.2 - 0.28 x the pass) wide, the deeper passes
    finer and fainter: the brightest names the pixel's depth - its colour 'MX Lace A' (shallow) to 'MX Lace B' (deep),
    toward 'MX Hot' on the kick - and its light, lit by the band under it, flashing on the kick."""
    folds = s.floor(s.val('MX Folds', 6.0) + 0.5)
    zoom = s.val('MX Zoom', 0.8)
    kz = s.val('MX Kick Zoom', 0.25)
    fxk = s.val('MX Fold X', 0.62)
    fyk = s.val('MX Fold Y', 0.5)
    swing = s.val('MX Fold Swing', 0.12)
    lw = s.val('MX Lace Width', 0.006)
    bturn = s.val('MX Bar Turn', 0.5)
    X_, Y_ = q['x'] / SCREEN_H, q['y'] / SCREEN_H
    r = s.sqrt(X_ * X_ + Y_ * Y_)
    wedge = TAU / folds
    ang = s.atan2(Y_, X_) + s.floor(q['bar']) * bturn * wedge + q['b'] * 0.01
    ang = s.abs(s.mod(ang, wedge) - wedge * 0.5)
    sc = zoom / (q['k'] * kz + 1.0)
    px = r * s.cos(ang) * sc
    py = r * s.sin(ang) * sc
    T = q['tk']
    cx = s.cos(T * 1.3) * swing + fxk
    cy = s.sin(T * 0.9) * swing + fyk
    best = None
    depth = None
    der = sc
    for i in range(KF_ITER):
        d = px * px + py * py + 0.000001
        px = s.abs(px) / d - cx
        py = s.abs(py) / d - cy
        der = der / d                                   # (the fold's stretch so far: |p| / p.p stretches by 1 / p.p)
        tr = s.min(s.abs(px), s.abs(py)) / der           # (the distance to this pass's filaments, on the screen)
        gi = s.exp(tr / (lw * (-2.2 + 0.28 * i))) * (1.0 - 0.11 * i)     # (the first passes bold, the deep ones fine)
        if best is None:
            best, depth = gi, 0.0
        else:
            take = s.gt(gi, best)
            depth = s.mix(take, depth, i / (KF_ITER - 1.0))
            best = s.max(best, gi)
    v = best * best
    col = s.cmix(depth, s.rgb('MX Lace A', '#ff3d9e'), s.rgb('MX Lace B', '#2ec8ff'))
    col = s.cmix(s.clamp(q['k'] * v * 0.8, 0.0, 1.0), col, hot)
    vig = s.smooth(2.6, 0.4, r)
    strength = g0 * v * vig * (q['lv'] * 0.8 + 0.35) * (q['k'] * 0.9 + 1.0) * 1.6
    return col, strength


# ------------------------------------------------------------------------------------ MATRIXRAIN
MR_CODES = glyphs.RAIN_CODES      # (the 3 x 5 font's sixteen digits and katakana-like signs)


def _draw_matrixrain(s, q, hot, g0):
    """Cells 'MX Rain Columns' across the screen (each 4 x 6 glyph pixels: a 3 x 5 glyph and a gap). Column c falls
    (1 + 3 x hash) x 'MX Rain Speed' cells a beat, a cell at a time on the 16ths, its head from above the screen to
    below and round again (each column its own start); behind the head a trail exp(-cells behind / L), L = 'MX Trail'
    x (0.25 + its band of the spectrum, mx_lvl) - the loud bands raining long; the head itself 'MX Hot', flaring on
    the kick. A cell's glyph one of the sixteen, picked again once a beat at the cell's own moment (the head's every
    16th); the glyph's pixels lit, the rest dark. Old trail 'MX Rain A', new 'MX Rain B'."""
    ncol = s.floor(s.val('MX Rain Columns', 72.0) + 0.5)
    speed = s.val('MX Rain Speed', 1.0)
    trail = s.val('MX Trail', 16.0)
    cw = 16.0 / ncol
    ch = cw * 1.5
    gx = (q['x'] + 8.0) / cw
    gy = (SCREEN_H - q['y']) / ch
    ci = s.floor(gx)
    rj = s.floor(gy)
    px = s.floor(s.fract(gx) * 4.0)
    py = s.floor(s.fract(gy) * 6.0)
    sp = (s.floor(s.hash(ci, 7.0) * 4.0) + 1.0) * speed
    span = 9.0 / ch + 34.0
    st16 = s.floor(q['b'] * 4.0)
    head = s.floor(s.fract(s.hash(ci, 11.0) + st16 * sp * 0.25 / span) * span) - 12.0
    behind = head - rj
    L = trail * (q['lv'] + 0.45)
    on_trail = s.gt(behind, -0.5)
    tr = s.exp(behind / (L * -1.0)) * on_trail
    is_head = s.eq(behind, 0.0)
    ph = s.hash(ci, rj, 5.0)
    seed = s.mix(is_head, s.floor(q['b'] + ph), st16)
    gsel = s.floor(s.hash(ci, rj, seed) * 16.0)
    code = 0.0
    for i, cd in enumerate(MR_CODES):
        code = s.eq(gsel, float(i)) * float(cd) + code
    bit = s.mod(s.floor(code / s.m('POWER', 2.0, py * 3.0 + px)), 2.0)
    pix = bit * s.lt(px, 2.5) * s.lt(py, 4.5)
    newk = s.exp(behind / -3.0) * on_trail
    col = s.cmix(s.clamp(newk, 0.0, 1.0), s.rgb('MX Rain A', '#0b6b2e'), s.rgb('MX Rain B', '#49ff8a'))
    col = s.cmix(is_head, col, hot)
    strength = g0 * pix * (tr * (q['lv'] * 0.6 + 0.8) + is_head * (q['k'] * 2.0 + 1.2)) * (q['bass'] * 0.3 + 0.85)
    return col, strength


# ------------------------------------------------------------------------------------ the materials
def _screen_surface(kind, draw):
    def build(name, palette='STEEL', glow=1.0):
        m = _new(name, kind)
        t = _T(m)
        c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.5)
        k = c['knobs']
        s = S(t)
        q = _screen(s)
        col, strength = draw(s, q, X(s, k['MX Hot']), X(s, k['MX Glow']) * q['gl'])
        return _emit_only(t, m, col, strength, palette)
    build.__name__ = kind.lower()
    build.__doc__ = draw.__doc__
    return build


polartunnel = _screen_surface('POLARTUNNEL', _draw_polartunnel)
metaballs = _screen_surface('METABALLS', _draw_metaballs)
kalifract = _screen_surface('KALIFRACT', _draw_kalifract)
matrixrain = _screen_surface('MATRIXRAIN', _draw_matrixrain)
DRAW = {'POLARTUNNEL': _draw_polartunnel, 'METABALLS': _draw_metaballs, 'KALIFRACT': _draw_kalifract,
        'MATRIXRAIN': _draw_matrixrain}

_REG = (('POLARTUNNEL', polartunnel, 'Polar Tunnel', 'The demo-scene tunnel: a grid of light flying at you, jumping on '
                                                     'the beat, its cells lit like data'),
        ('METABALLS', metaballs, 'Metaball Lines', 'Blobs of light as big as their drums, merging, drawn as the '
                                                   'contour lines of their field'),
        ('KALIFRACT', kalifract, 'Kaleido Fractal', 'A kaleidoscope folded into a Kali-set fractal: a lace of '
                                                    'glowing filaments re-forming on the beat'),
        ('MATRIXRAIN', matrixrain, 'Matrix Rain', 'Columns of glyphs raining on the 16ths, as long as their band'))
for _k, _fn, _lab, _desc in _REG:
    surfaces.BUILDERS[_k] = _fn
    if not any(kk == _k for kk, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab

# (each kind's technique knobs, for Preset Settings' Its Technique)
TECH = {
    'POLARTUNNEL': (('MX Tunnel Speed', 'Speed'), ('MX Beat Jump', 'Beat Jump'), ('MX Beat Turn', 'Beat Turn'),
                    ('MX Tunnel Twist', 'Twist'), ('MX Cell Light', 'Lit Cells'), ('MX Line Width', 'Line Width')),
    'METABALLS': (('MX Ball Size', 'Blob Size'), ('MX Line Count', 'Lines'), ('MX Line Width', 'Line Width'),
                  ('MX Beat Step', 'Beat Step'), ('MX Ball Fill', 'Fill')),
    'KALIFRACT': (('MX Folds', 'Folds'), ('MX Zoom', 'Zoom'), ('MX Kick Zoom', 'Kick Zoom'),
                  ('MX Fold Swing', 'Beat Change'), ('MX Lace Width', 'Line Width')),
    'MATRIXRAIN': (('MX Rain Columns', 'Columns'), ('MX Rain Speed', 'Speed'), ('MX Trail', 'Trail')),
}
for _nm, _lab in (('MX Tunnel A', 'Near'), ('MX Tunnel B', 'Far'), ('MX Ball 1', 'Blobs (1)'),
                  ('MX Ball 2', 'Blobs (2)'), ('MX Ball 3', 'Blobs (3)'), ('MX Lace A', 'Lace (Shallow)'),
                  ('MX Lace B', 'Lace (Deep)'), ('MX Rain A', 'Rain (Old)'), ('MX Rain B', 'Rain (New)')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_COLORS):
        surfaces.EXTRA_COLORS.append((_nm, _lab))
for _kind, _ks in TECH.items():
    for _nm, _lab in _ks:
        if not any(n == _nm for n, _l in surfaces.EXTRA_VALUES):
            surfaces.EXTRA_VALUES.append((_nm, _lab))
