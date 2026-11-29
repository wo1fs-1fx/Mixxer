"""v49 (round 21: "for the CCs this time can u try to do some CRT stuff"): Visual FX of the cathode-ray tube, for the
CRT Color Corrections (vfxpresets.CC_ORDER), and an X-Ray rebuilt to look like a radiograph (the user on the Song
Machines 5 page: "could we make this look more like an xray?"). Like vfxgrades' they are compositor groups after
Mixxer's grade, their Amount the music (base + depth x channel): at 0 the picture as it was, at 1 the look as set, over
1 pushed further on the hits (sizes are for 1080p).

  crt_mask     Phosphor Mask   the tube's red, green and blue phosphors: an aperture grille's stripes, a slot mask's
                               staggered slots, or a shadow mask's dots
  crt_beam     Scan Beam       the beam's lines, fatter where the picture is bright (a bright line blooms into the
                               dark between), a brighter band rolling up the screen
  crt_screen   Tube Glass      the curved glass: the picture bulging, its corners rounded into a dark bezel, the glass
                               darker at its edge, a window's reflection on it
  crt_signal   Composite       a composite signal: the colour smeared and lagging right of the picture, ringing at
                               its edges, a rainbow of dot crawl along them
  crt_rf       Reception       an aerial's picture: snow, a ghost to the right, the vertical hold slipping and the
                               lines wavering on the hits
  crt_glow     Phosphor Glow   the light spreading in the glass round the bright parts, and the three guns out of
                               convergence toward the edges
  crt_mono     Phosphor        a one-colour tube: a terminal's green or amber, a black and white TV's blue-white, a
                               radar's blue, or a Mac's paper white, its glow round the bright parts
  crt_degauss  Degauss         the degaussing coil's thunk: the colour swirling in rainbows, the picture wobbling and
                               humming, then settling
  xray         X-Ray           a radiograph on a lightbox: everything see-through, its edges and fine detail bright as
                               bone, its mass a soft grey haze, the background black, grain, the lightbox's tint
"""
import math

from . import vfx
from .engine.fxdefs import E, F
from .vfxgrades import _blur, _from_seen, _hex, _image, _luma, _ramp, _scale, _sel, _to_seen
from .vfxgrades2 import _sobel

CAT = 'CRT'
if CAT not in vfx.CATS:
    vfx.CATS.append(CAT)
TAU = 2.0 * math.pi
MASKS = (('GRILLE', 'Aperture grille: unbroken red, green and blue stripes, as a Trinitron'),
         ('SLOT', 'Slot mask: the stripes broken into staggered slots, as an arcade monitor or most TVs'),
         ('DOTS', 'Shadow mask: triads of round dots, as an older TV or a computer monitor'))
# (each phosphor: dark to light, as you see them)
PHOSPHORS = (
    ('GREEN', 'P1 green: a terminal', ((0.0, '#000400'), (0.35, '#0b4a16'), (0.75, '#36f06a'), (1.0, '#e2ffe8'))),
    ('AMBER', 'P3 amber: a terminal', ((0.0, '#060200'), (0.35, '#5a2600'), (0.75, '#ffa500'), (1.0, '#fff1c8'))),
    ('WHITE', 'P4 white: a black and white TV', ((0.0, '#020305'), (0.35, '#252b34'), (0.75, '#b9c4d0'),
                                                (1.0, '#ffffff'))),
    ('BLUE', 'P7 blue-white: a radar scope', ((0.0, '#000206'), (0.35, '#06306e'), (0.75, '#56b6ff'),
                                              (1.0, '#effaff'))),
    ('PAPER', 'Paper white: a Mac\'s black on white', ((0.0, '#000000'), (0.42, '#151515'), (0.58, '#e2e2dc'),
                                                       (1.0, '#ffffff'))),
)
XRAY_TONES = ((0.0, '#000105'), (0.3, '#14263a'), (0.65, '#8fb3d4'), (1.0, '#f4faff'))

vfx.vfx('crt_mask', 'Phosphor Mask', CAT,
        [E('p1', 'Mask', 'GRILLE', list(MASKS), desc='How the tube\'s phosphors are laid out'),
         F('p2', 'Size', 3.0, 1.0, 24.0, 'px', desc='A red-green-blue triad\'s width (at 1080p)'),
         F('p3', 'Strength', 0.6, 0.0, 1.0, '%', desc='How strongly the phosphors show')],
        'v49: the tube\'s phosphors - an aperture grille\'s unbroken stripes, a slot mask\'s staggered slots or a '
        'shadow mask\'s dots - the picture lighting them (sizes are for 1080p)', base=1.0, depth=0.0)
vfx.vfx('crt_beam', 'Scan Beam', CAT,
        [F('p1', 'Lines', 3.0, 1.5, 24.0, 'px', desc='From one scan line to the next (at 1080p)'),
         F('p2', 'Bloom', 0.6, 0.0, 1.0, '%', desc='How much fatter the beam draws where the picture is bright'),
         F('p3', 'Roll', 0.0, 0.0, 1.0, '%', desc='A brighter band rolling up the screen')],
        'v49: the electron beam\'s lines - thin and dark between where the picture is dark, blooming fat where it is '
        'bright - and a band rolling up the screen (sizes are for 1080p)', base=1.0, depth=0.0)
vfx.vfx('crt_screen', 'Tube Glass', CAT,
        [F('p1', 'Curve', 0.4, 0.0, 1.0, '%', desc='How much the glass bulges'),
         F('p2', 'Corners', 0.4, 0.0, 1.0, '%', desc='How round the tube\'s corners are, into the dark bezel'),
         F('p3', 'Glare', 0.3, 0.0, 1.0, '%', desc='A window\'s reflection on the glass')],
        'v49: the tube\'s curved glass - the picture bulging out to rounded corners in a dark bezel, the glass darker '
        'at its edge, a window reflected on it', base=1.0, depth=0.0)
vfx.vfx('crt_signal', 'Composite', CAT,
        [F('p1', 'Bleed', 0.5, 0.0, 1.0, '%', desc='How far the colour smears and lags right of the picture'),
         F('p2', 'Ringing', 0.4, 0.0, 1.0, '%', desc='The halos either side of every edge'),
         F('p3', 'Dot Crawl', 0.3, 0.0, 1.0, '%', desc='A rainbow crawling along the edges')],
        'v49: a composite video signal - the colour soft and lagging right of the picture, its edges ringing, dot '
        'crawl\'s rainbow along them (sizes are for 1080p)', base=1.0, depth=0.0)
vfx.vfx('crt_rf', 'Reception', CAT,
        [F('p1', 'Snow', 0.4, 0.0, 1.0, '%', desc='The snow of a weak signal, and its streaks'),
         F('p2', 'Ghost', 0.3, 0.0, 1.0, '%', desc='A faint copy to the right (a reflection of the signal)'),
         F('p3', 'Hold', 0.3, 0.0, 1.0, '%', desc='The vertical hold slipping - the picture jumping up, the black bar '
                                                  'between frames showing - and the lines wavering')],
        'v49: a picture off an aerial - snow, a ghost, the vertical hold slipping and the lines wavering, more on the '
        'hits', base=0.5, depth=0.6, ch='kick')
vfx.vfx('crt_glow', 'Phosphor Glow', CAT,
        [F('p1', 'Halation', 0.5, 0.0, 3.0, 'x', desc='The light spreading in the glass round the bright parts'),
         F('p2', 'Spread', 0.4, 0.0, 1.0, '%', desc='How far it spreads'),
         F('p3', 'Convergence', 0.2, 0.0, 1.0, '%', desc='The red and blue guns drifting apart toward the edges')],
        'v49: the tube\'s glow - light spreading in the glass round the bright parts, brighter on the hits - and its '
        'three guns out of convergence toward the edges', base=0.7, depth=0.4, ch='kick')
vfx.vfx('crt_mono', 'Phosphor', CAT,
        [E('p1', 'Phosphor', 'GREEN', [(k, lab) for k, lab, _s in PHOSPHORS], desc='The tube\'s one colour'),
         F('p2', 'Contrast', 1.2, 0.2, 3.0, 'x'),
         F('p3', 'Glow', 0.4, 0.0, 2.0, 'x', desc='The phosphor\'s glow round the bright parts')],
        'v49: a one-colour tube - a terminal\'s green or amber, a black and white TV\'s blue-white, a radar\'s blue or '
        'a Mac\'s paper white - glowing round the bright parts', base=1.0, depth=0.0)
vfx.vfx('crt_degauss', 'Degauss', CAT,
        [F('p1', 'Wobble', 0.5, 0.0, 1.0, '%', desc='The picture wobbling'),
         F('p2', 'Rainbow', 0.7, 0.0, 1.0, '%', desc='The colour swirling in rainbows across the screen'),
         F('p3', 'Hum', 0.4, 0.0, 1.0, '%', desc='Bars of hum rolling through it')],
        'v49: the degaussing coil\'s thunk on the hits - the colour swirling in rainbows, the picture wobbling and '
        'humming, then settling as the hit fades', base=0.0, depth=1.0, ch='bar_pulse')
vfx.vfx('xray', 'X-Ray', 'Color',
        [F('p1', 'Bone', 0.8, 0.0, 2.0, 'x', desc='How bright the edges and the fine detail are, as bone'),
         F('p2', 'Soft', 0.5, 0.0, 2.0, 'x', desc='The soft grey haze of everything\'s mass'),
         F('p3', 'Grain', 0.4, 0.0, 1.0, '%', desc='The film\'s grain, a new pattern every frame')],
        'v49: a radiograph on a lightbox - everything see-through, its edges and fine detail bright as bone, its mass a '
        'soft grey haze, the background black, the film\'s grain, the lightbox\'s colour', color=(0.86, 0.95, 1.0),
        base=1.0, depth=0.0, color_desc='The lightbox\'s colour')
NEW = ['crt_mask', 'crt_beam', 'crt_screen', 'crt_signal', 'crt_rf', 'crt_glow', 'crt_mono', 'crt_degauss', 'xray']
for _k in NEW:
    if _k not in vfx.ORDER:
        vfx.ORDER.append(_k)


# ====================================================================================== shared
def _seen_col(h):
    return tuple(min(c, 0.95) for c in _hex(h))


def _vfac(g, I, f):
    """The picture multiplied by a per-pixel factor (one value, or (r, g, b))."""
    if not isinstance(f, (tuple, list)):
        f = (f, f, f)
    return g.mix(I, g.comb(f[0], f[1], f[2], 1.0), 1.0, 'MULTIPLY')


def _cos01(g, x):
    return g.add(0.5, g.mul(0.5, g.math('COSINE', x)))


# ====================================================================================== the effects
def _crt_mask(g, I, A, p):
    """Each channel x its phosphor's coverage there (normalised so the picture keeps about its brightness), mixed in by
    Amount x Strength. The grille: raised-cosine stripes a third of a triad apart, squared; the slot mask: those
    broken every two triads down, staggered column to column; the dots: a staggered grid of round dots, each one
    colour in turn."""
    px, py = g.pixel(I)
    sc = _scale(g, I)
    w = g.math('MAXIMUM', g.mul(p[1], sc), 1.0)
    s = g.clamp01(g.mul(A, p[2]))
    x = g.div(px, w)
    fx = g.math('FRACT', x)
    grille = []
    for c in (1.0 / 6.0, 0.5, 5.0 / 6.0):
        b = _cos01(g, g.mul(g.sub(fx, c), TAU))
        grille.append(g.mul(b, b))
    col = g.math('FLOOR', x)
    yy = g.math('FRACT', g.add(g.div(py, g.mul(w, 2.0)), g.mul(g.math('FLOORED_MODULO', col, 2.0), 0.5)))
    slot = g.map_range(g.math('MINIMUM', yy, g.sub(1.0, yy)), 0.0, 0.14, 0.12, 1.0)
    sp = g.div(w, 1.7)
    h = g.mul(sp, 0.866)
    row = g.math('FLOOR', g.div(py, h))
    xo = g.add(g.div(px, sp), g.mul(g.math('FLOORED_MODULO', row, 2.0), 0.5))
    ci = g.math('FLOOR', xo)
    idx = g.math('FLOORED_MODULO', g.add(ci, row), 3.0)
    dx = g.sub(g.math('FRACT', xo), 0.5)
    dy = g.mul(g.sub(g.math('FRACT', g.div(py, h)), 0.5), 0.866)
    dot = g.map_range(g.math('SQRT', g.add(g.mul(dx, dx), g.mul(dy, dy))), 0.28, 0.46, 1.0, 0.0)
    t_g, t_s, t_d = _sel(g, p[0], 0), _sel(g, p[0], 1), _sel(g, p[0], 2)
    stripes_on = g.add(t_g, g.mul(t_s, slot))
    f = []
    for i in range(3):
        m_d = g.mul(dot, g.math('LESS_THAN', g.math('ABSOLUTE', g.sub(idx, float(i))), 0.5))
        m = g.add(g.mul(g.mul(grille[i], stripes_on), 2.4), g.mul(g.mul(m_d, t_d), 3.4))
        f.append(g.add(1.0, g.mul(s, g.sub(m, 1.0))))
    return g.keep_alpha(_vfac(g, I, f), I)


def _crt_beam(g, I, A, p):
    """Each scan line a Gaussian across it, as wide as 0.2 of the line's pitch where the picture is dark and up to 0.5
    where it is bright (x Bloom), scaled to keep the brightness; a slow band x Roll rolling up; mixed in by Amount."""
    _px, py = g.pixel(I)
    sc = _scale(g, I)
    a = g.clamp01(A)
    pitch = g.math('MAXIMUM', g.mul(p[0], sc), 1.5)
    d, _al = _to_seen(g, I)
    L = g.math('MAXIMUM', _luma(g, d), 0.0)
    f = g.sub(g.math('FRACT', g.div(py, pitch)), 0.5)
    wdt = g.add(0.2, g.mul(g.mul(p[1], 0.3), g.math('SQRT', L)))
    prof = g.math('EXPONENT', g.div(g.mul(f, f), g.mul(g.mul(wdt, wdt), -2.0)))
    line = g.mul(prof, g.math('MINIMUM', g.div(1.0, g.mul(wdt, 2.3)), 1.9))
    sec, _fr = g.time()
    ry1 = g.div(py, g.mul(1080.0, sc))
    roll = g.mul(g.mul(p[2], 0.14), g.math('SINE', g.mul(g.sub(ry1, g.mul(sec, 0.35)), TAU)))
    k = g.mul(g.add(1.0, g.mul(a, g.sub(line, 1.0))), g.add(1.0, g.mul(a, roll)))
    return g.keep_alpha(_vfac(g, I, k), I)


def _crt_screen(g, I, A, p):
    """The picture sampled further out the further from the middle (1 + Curve x 0.32 r^2, rescaled), cut to a rounded
    rectangle (its corners Corners x 0.09 of the height) with a 1.5 px soft edge into a dark bezel, darker in its last
    5 %; a soft reflection up on the left x Glare. Mixed in by Amount (x 4, so it is all there at 0.25)."""
    u, v = g.uv(I)
    asp, _rx, ry = g.aspect(I)
    a = g.clamp01(A)
    k = g.mul(g.mul(p[0], 0.32), a)
    X, Y = g.mul(g.sub(u, 0.5), asp), g.sub(v, 0.5)
    r2 = g.add(g.mul(X, X), g.mul(Y, Y))
    f = g.div(g.add(1.0, g.mul(k, r2)), g.add(1.0, g.mul(k, 0.25)))
    us, vs = g.add(0.5, g.mul(g.sub(u, 0.5), f)), g.add(0.5, g.mul(g.sub(v, 0.5), f))
    pic = g.sample(I, us, vs)
    rc = g.math('MAXIMUM', g.mul(g.mul(p[1], 0.09), a), 0.0005)
    qx = g.sub(g.math('ABSOLUTE', g.mul(g.sub(us, 0.5), asp)), g.sub(g.mul(asp, 0.5), rc))
    qy = g.sub(g.math('ABSOLUTE', g.sub(vs, 0.5)), g.sub(0.5, rc))
    out_d = g.vmath('LENGTH', g.vec(g.math('MAXIMUM', qx, 0.0), g.math('MAXIMUM', qy, 0.0), 0.0))
    dist = g.sub(g.add(out_d, g.math('MINIMUM', g.math('MAXIMUM', qx, qy), 0.0)), rc)
    soft = g.div(1.5, ry)
    inside = g.map_range(dist, soft, g.mul(soft, -1.0), 0.0, 1.0)
    edge = g.sub(1.0, g.mul(g.map_range(dist, -0.05, 0.0, 0.0, 0.45), a))
    gx, gy = g.add(X, g.mul(asp, 0.27)), g.sub(Y, 0.26)
    glare = g.mul(g.mul(g.math('EXPONENT', g.mul(g.add(g.mul(gx, gx), g.mul(g.mul(gy, gy), 2.2)), -10.0)),
                        g.mul(p[2], 0.05)), a)
    sheen = g.mul(g.mul(g.map_range(g.add(g.mul(X, -0.5), Y), -0.6, 0.7, 0.0, 1.0), g.mul(p[2], 0.006)), a)
    gl = g.add(glare, sheen)
    lit = g.mix(_vfac(g, pic, edge), g.comb(gl, g.mul(gl, 1.02), g.mul(gl, 1.06), 1.0), 1.0, 'ADD')
    out = g.mix(g.comb(0.003, 0.003, 0.0035, 1.0), lit, inside)
    return g.keep_alpha(g.mix(I, out, g.clamp01(g.mul(A, 4.0))), I)


def _crt_signal(g, I, A, p):
    """As you see it: the sharp luma, plus Ringing x 1.4 x its difference from a 2.5 px blur of it (overshoot either
    side of an edge); the colour (its difference from its luma) from a copy smeared Bleed x 14 px and lagging Bleed x
    3 px right; dot crawl - a rainbow along the edges, its phase crawling a third of a cycle a frame - x Dot Crawl.
    Mixed in by Amount."""
    u, v = g.uv(I)
    px, py = g.pixel(I)
    rx, _ry = g.res(I)
    sc = _scale(g, I)
    a = g.clamp01(A)
    lag = g.div(g.mul(g.mul(g.mul(p[0], 3.0), sc), a), rx)
    cb = _blur(g, g.sample(I, g.sub(u, lag), v), g.mul(g.mul(g.mul(p[0], 14.0), sc), a), 0.0)
    dC, _a1 = _to_seen(g, cb)
    LC = _luma(g, dC)
    chroma = g.vmath('SUBTRACT', dC, g.vec(LC, LC, LC))
    d, al = _to_seen(g, I)
    Y = _luma(g, d)
    dB, _a2 = _to_seen(g, _blur(g, I, g.mul(2.5, sc), 0.0))
    Yb = _luma(g, dB)
    Yr = g.add(Y, g.mul(g.mul(p[1], 1.4), g.sub(Y, Yb)))
    _sec, fr = g.time()
    ph = g.mul(g.add(g.add(g.div(px, g.mul(1.5, sc)), g.div(py, sc)), g.mul(fr, 1.0 / 3.0)), TAU / 2.0)
    e = g.clamp01(g.mul(g.math('ABSOLUTE', g.sub(Y, Yb)), 5.0))
    ca = g.mul(g.mul(e, p[2]), 0.25)
    crawl = g.vec(g.mul(ca, g.math('COSINE', ph)), g.mul(ca, g.math('COSINE', g.sub(ph, 2.094))),
                  g.mul(ca, g.math('COSINE', g.add(ph, 2.094))))
    sig = g.vmath('ADD', g.vmath('ADD', g.vec(Yr, Yr, Yr), chroma), crawl)
    out = g.vmath('ADD', d, g.vmath('SCALE', g.vmath('SUBTRACT', sig, d), scale=a))
    return g.keep_alpha(_image(g, _from_seen(g, out), al), I)


def _crt_rf(g, I, A, p):
    """The picture sampled Hold x Amount x 0.35 of the height up (wrapping, a dark bar where it wraps) and wavering
    sideways; as you see it, its ghost (3.5 % of the width to the right) added x Ghost x 0.4, snow (1.5 px grains, a new
    pattern every frame) and the odd bright streak across it x Snow, the contrast falling with the snow."""
    u, v = g.uv(I)
    px, py = g.pixel(I)
    sc = _scale(g, I)
    a = g.math('MAXIMUM', A, 0.0)
    sec, fr = g.time()
    hold = g.mul(p[2], a)
    vs = g.math('FRACT', g.add(v, g.mul(hold, 0.35)))
    us = g.add(u, g.mul(g.mul(hold, 0.012), g.math('SINE', g.add(g.mul(v, 37.0), g.mul(sec, 9.0)))))
    seam = g.math('MINIMUM', vs, g.sub(1.0, vs))
    bar = g.sub(1.0, g.mul(g.clamp01(g.mul(hold, 6.0)), g.map_range(seam, 0.0, 0.025, 1.0, 0.0)))
    pic = g.sample(I, us, vs)
    ghost = g.sample(I, g.sub(us, 0.035), vs)
    d, al = _to_seen(g, pic)
    dg, _a2 = _to_seen(g, ghost)
    snow = g.clamp01(g.mul(p[0], a))
    cell = g.math('MAXIMUM', g.mul(1.5, sc), 1.0)
    n = g.sub(g.white_noise(g.vec(g.math('FLOOR', g.div(px, cell)), g.math('FLOOR', g.div(py, cell)), fr)), 0.5)
    ln = g.white_noise(g.vec(7.3, g.math('FLOOR', g.div(py, g.mul(2.0, sc))), fr))
    streak = g.mul(g.math('GREATER_THAN', ln, 0.985), 0.35)
    flat = g.vmath('ADD', g.vmath('SCALE', d, scale=g.sub(1.0, g.mul(snow, 0.35))), g.vec(
        g.mul(snow, 0.08), g.mul(snow, 0.08), g.mul(snow, 0.08)))
    ns = g.mul(g.add(g.mul(n, 0.8), streak), snow)
    out = g.vmath('ADD', g.vmath('ADD', flat, g.vmath('SCALE', dg, scale=g.mul(g.mul(p[1], 0.4), g.clamp01(a)))),
                  g.vec(ns, ns, ns))
    out = g.vmath('SCALE', out, scale=bar)
    return g.keep_alpha(_image(g, _from_seen(g, out), al), I)


def _crt_glow(g, I, A, p):
    """Red sampled Convergence x 0.6 % further out from the middle and blue as far in; a blur of that ((6 + 50 Spread)
    px) added x Halation x 0.55 x Amount."""
    u, v = g.uv(I)
    sc = _scale(g, I)
    a = g.math('MAXIMUM', A, 0.0)
    c = g.mul(g.mul(p[2], 0.006), g.clamp01(a))
    rR = g.sample(I, g.add(u, g.mul(g.sub(u, 0.5), c)), g.add(v, g.mul(g.sub(v, 0.5), c)))
    rB = g.sample(I, g.sub(u, g.mul(g.sub(u, 0.5), c)), g.sub(v, g.mul(g.sub(v, 0.5), c)))
    _r, G, _b, al = g.rgba(I)
    conv = g.comb(g.rgba(rR)[0], G, g.rgba(rB)[2], al)
    size = g.mul(g.add(6.0, g.mul(p[1], 50.0)), sc)
    halo = _blur(g, conv, size, size)
    return g.keep_alpha(g.mix(conv, halo, g.mul(g.mul(p[0], 0.55), a), 'ADD'), I)


def _crt_mono(g, I, A, p):
    """As you see it: the brightness (Contrast round 0.45) plus Glow x 0.5 x an 18 px blur of it, through the
    phosphor's tones; mixed in by Amount."""
    d, al = _to_seen(g, I)
    sc = _scale(g, I)
    L0 = _luma(g, d)
    L = g.math('MULTIPLY_ADD', g.sub(L0, 0.45), p[1], 0.45)
    dB, _a2 = _to_seen(g, _blur(g, I, g.mul(18.0, sc), g.mul(18.0, sc)))
    L = g.clamp01(g.add(L, g.mul(g.mul(_luma(g, dB), p[2]), 0.5)))
    out = None
    for i, (_k, _lab, stops) in enumerate(PHOSPHORS):
        col = _ramp(g, L, [(pos, _seen_col(h)) for pos, h in stops])
        out = col if out is None else g.mix(out, col, _sel(g, p[0], i))
    r, gg, b, _a = g.rgba(out)
    lin = _image(g, _from_seen(g, g.vec(r, gg, b)), al)
    return g.keep_alpha(g.mix(I, lin, g.clamp01(A)), I)


def _crt_degauss(g, I, A, p):
    """The picture sampled wobbling (Wobble x Amount x 1.8 % of the height), each channel x a rainbow swirling out from
    the middle (1 +- 0.9, x Rainbow x Amount), x bars of hum rolling down (x Hum x Amount x 0.22)."""
    u, v = g.uv(I)
    asp, _rx, _ry = g.aspect(I)
    a = g.math('MAXIMUM', A, 0.0)
    sec, _fr = g.time()
    w = g.mul(g.mul(p[0], a), 0.018)
    us = g.add(u, g.mul(w, g.math('SINE', g.add(g.mul(v, 11.0), g.mul(sec, 31.0)))))
    vs = g.add(v, g.mul(w, g.math('COSINE', g.add(g.mul(u, 9.0), g.mul(sec, 27.0)))))
    pic = g.sample(I, us, vs)
    X, Y = g.mul(g.sub(u, 0.5), asp), g.sub(v, 0.5)
    r = g.math('SQRT', g.add(g.mul(X, X), g.mul(Y, Y)))
    ang = g.math('ARCTAN2', Y, X)
    phi = g.mul(g.add(g.add(g.mul(r, 2.2), g.mul(0.25, g.math('SINE', g.add(g.mul(ang, 3.0), g.mul(sec, 7.0))))),
                      g.mul(sec, 0.8)), TAU)
    t = g.clamp01(g.mul(p[1], a))
    hum = g.sub(1.0, g.mul(g.mul(g.clamp01(g.mul(p[2], a)), 0.22),
                           _cos01(g, g.sub(g.mul(v, 26.0), g.mul(sec, 60.0)))))
    f = []
    for off in (0.0, -2.094, 2.094):
        tint = g.sub(g.mul(_cos01(g, g.add(phi, off)), 1.8), 0.9)
        f.append(g.mul(g.add(1.0, g.mul(t, tint)), hum))
    return g.keep_alpha(_vfac(g, pic, f), I)


def _xray(g, I, A, p, C):
    """As you see it: the film's density - Bone x (3 x the difference from a 5 px blur, its fine detail, + 0.8 x its
    edges) + Soft x (0.25 x the brightness + 0.55 x a 40 px blur, its mass) - plus grain x Grain, under the lightbox
    (brightest in the middle), through a radiograph's tones, x the Color; mixed in by Amount."""
    d, al = _to_seen(g, I)
    u, v = g.uv(I)
    px, py = g.pixel(I)
    asp, _rx, _ry = g.aspect(I)
    sc = _scale(g, I)
    L = _luma(g, d)
    d1, _a1 = _to_seen(g, _blur(g, I, g.mul(5.0, sc), g.mul(5.0, sc)))
    d2, _a2 = _to_seen(g, _blur(g, I, g.mul(40.0, sc), g.mul(40.0, sc)))
    Lb, Lbb = _luma(g, d1), _luma(g, d2)
    sob = g.clamp01(_sobel(g, _image(g, d, 1.0)))
    bone = g.mul(g.add(g.mul(g.math('ABSOLUTE', g.sub(L, Lb)), 3.0), g.mul(sob, 0.8)), p[0])
    soft = g.mul(g.add(g.mul(L, 0.25), g.mul(Lbb, 0.55)), p[1])
    dens = g.clamp01(g.add(bone, soft))
    _sec, fr = g.time()
    cell = g.math('MAXIMUM', g.mul(1.5, sc), 1.0)
    n = g.sub(g.white_noise(g.vec(g.math('FLOOR', g.div(px, cell)), g.math('FLOOR', g.div(py, cell)), fr)), 0.5)
    dens = g.clamp01(g.add(dens, g.mul(g.mul(n, g.mul(p[2], 0.14)), g.add(dens, 0.3))))
    X, Y = g.mul(g.sub(u, 0.5), asp), g.sub(v, 0.5)
    box = g.sub(1.0, g.mul(g.add(g.mul(X, X), g.mul(Y, Y)), 0.7))
    tone = _ramp(g, g.mul(dens, box), [(pos, _seen_col(h)) for pos, h in XRAY_TONES])
    tone = g.mix(tone, C, 1.0, 'MULTIPLY')
    r, gg, b, _a = g.rgba(tone)
    lin = _image(g, _from_seen(g, g.vec(r, gg, b)), al)
    return g.keep_alpha(g.mix(I, lin, g.clamp01(A)), I)


vfx.BUILD.update({'crt_mask': _crt_mask, 'crt_beam': _crt_beam, 'crt_screen': _crt_screen, 'crt_signal': _crt_signal,
                  'crt_rf': _crt_rf, 'crt_glow': _crt_glow, 'crt_mono': _crt_mono, 'crt_degauss': _crt_degauss,
                  'xray': _xray})
