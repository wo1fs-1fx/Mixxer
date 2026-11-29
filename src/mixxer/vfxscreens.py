"""v50 (round 22: "screens and glitches", picked when asked which Color Corrections next, after the CRT ones were all
kept): Visual FX of the screens that came after the tube and of digital glitches, for the Screens and Glitches Color
Corrections (vfxpresets.CC4). Like vfxgrades' they are compositor groups after Mixxer's grade, their Amount the music
(base + depth x channel): at 0 the picture as it was, at 1 the look as set, over 1 pushed further on the hits (sizes
are for 1080p).

  lcd           LCD Panel       a flat panel's cells: each pixel three stripes of red, green and blue in a black matrix,
                                a twisted-nematic panel's viewing angle (washed out low, dark high) and its backlight
                                bleeding in at the edges
  eink          E-Paper         electronic paper: a few greys of ink on a grey-white paper, dithered, a little muted
                                colour for a colour panel, and the refresh's black-and-negative flash on the hits
  plasma_panel  Plasma Cells    a plasma screen: rich cells between black ribs, the dither crawling in the dark greys,
                                the cells glowing
  led_board     LED Board       a stadium board of LED clusters (red, green and blue each a little round light) or a
                                one-colour sign's dots on black, the refresh rolling through as a camera sees it
  cracked       Cracked Screen  a broken panel: a web of cracks round the impact, the shards each slightly out of line,
                                the liquid crystal bleeding black from it, a rainbow at its edge, a few columns stuck
  jpeg          JPEG            a picture saved too small: the 8 x 8 blocks each a smooth patch, the colour in bigger
                                blocks, the greys in steps, mosquito noise round the edges
  datamosh      Datamosh        the lost keyframe: blocks of the picture dragged along a motion field and smeared, the
                                colours slipping apart, new on every hit
  bitcrush      Bit Crush       the colour in a few bits a channel, dithered, each row's samples held for a few pixels
  pixel_sort    Pixel Sort      the bright runs of the picture sorted out into streaks hanging off them
  corrupt       Corruption      a damaged file: blocks stuck, copied from elsewhere or their channels swapped, rows
                                smeared out, breaking anew on the hits
"""
import math

from . import vfx
from .engine.fxdefs import E, F
from .vfxgrades import _bayer, _blur, _from_seen, _hex, _image, _luma, _scale, _sel, _to_seen

TAU = 2.0 * math.pi
CAT = 'Screens'
if CAT not in vfx.CATS:
    vfx.CATS.append(CAT)

vfx.vfx('lcd', 'LCD Panel', CAT,
        [F('p1', 'Size', 4.0, 2.0, 40.0, 'px', desc='A pixel\'s cell (at 1080p)'),
         F('p2', 'Grid', 0.6, 0.0, 1.0, '%', desc='The black matrix between the cells and their stripes'),
         F('p3', 'Angle', 0.4, 0.0, 1.0, '%', desc='A cheap panel seen off its axis: washed out at the bottom, dark at '
                                                  'the top, the backlight bleeding in at the edges')],
        'v50: a flat panel\'s cells - each pixel three stripes of red, green and blue in a black matrix - its viewing '
        'angle and its backlight bleeding in at the edges (sizes are for 1080p)', base=1.0, depth=0.0)
vfx.vfx('eink', 'E-Paper', CAT,
        [F('p1', 'Levels', 4.0, 2.0, 16.0, desc='The greys of ink the panel shows'),
         E('p2', 'Ink', 'AS_IS', [('AS_IS', 'The dark parts as ink'), ('NEGATIVE', 'The bright parts as ink, as a '
                                                                                'drawing on paper')]),
         F('p3', 'Colour', 0.0, 0.0, 1.0, '%', desc='A colour panel\'s muted colour')],
        'v50: electronic paper - a few greys of ink on a grey-white paper, dithered, muted colour for a colour panel; '
        'over 1 (on the hits) the refresh flashing black and negative before the new picture settles',
        color=(0.86, 0.85, 0.80), base=1.0, depth=0.0, color_desc='The paper')
vfx.vfx('plasma_panel', 'Plasma Cells', CAT,
        [F('p1', 'Size', 5.0, 2.0, 40.0, 'px', desc='A pixel\'s cell (at 1080p)'),
         F('p2', 'Dither', 0.5, 0.0, 1.0, '%', desc='The dither crawling in the dark greys'),
         F('p3', 'Glow', 0.4, 0.0, 2.0, 'x', desc='The cells\' glow')],
        'v50: a plasma screen - rich colour in cells between black ribs, the dither crawling in the darks, the cells '
        'glowing (sizes are for 1080p)', base=1.0, depth=0.0)
vfx.vfx('led_board', 'LED Board', CAT,
        [F('p1', 'Pitch', 9.0, 3.0, 60.0, 'px', desc='From one LED pixel to the next (at 1080p)'),
         E('p2', 'Style', 'CLUSTER', [('CLUSTER', 'A stadium board: a red, a green and a blue LED to a pixel'),
                                      ('MONO', 'A sign of one-colour dots (the Color)')]),
         F('p3', 'Scan', 0.4, 0.0, 1.0, '%', desc='The refresh rolling through it, as a camera sees it')],
        'v50: an LED board - each pixel a cluster of little round red, green and blue lights, or one dot of a sign\'s '
        'colour, on black - the refresh rolling through it (sizes are for 1080p)', color=(1.0, 0.55, 0.12),
        base=1.0, depth=0.0, color_desc='A one-colour sign\'s LEDs')
vfx.vfx('cracked', 'Cracked Screen', CAT,
        [F('p1', 'Cracks', 0.6, 0.0, 1.0, '%', desc='How broken: the web of cracks round the impact'),
         F('p2', 'Blot', 0.4, 0.0, 1.0, '%', desc='The liquid crystal bleeding black from the impact'),
         F('p3', 'Lines', 0.4, 0.0, 1.0, '%', desc='Columns of pixels stuck on')],
        'v50: a broken panel - a web of cracks round the impact, the shards each a little out of line, the liquid '
        'crystal bleeding black with a rainbow at its edge (spreading on the hits), a few columns stuck on',
        base=1.0, depth=0.0)
vfx.vfx('jpeg', 'JPEG', 'Glitch',
        [F('p1', 'Quality', 0.35, 0.0, 1.0, '%', desc='How much of the picture survives (the hits lower it)'),
         F('p2', 'Block', 12.0, 4.0, 64.0, 'px', desc='A block\'s size (at 1080p)'),
         F('p3', 'Ringing', 0.5, 0.0, 1.0, '%', desc='The mosquito noise round the edges')],
        'v50: a picture saved too small - each block a smooth patch, the colour in bigger blocks, the greys in steps, '
        'mosquito noise round the edges; worse on the hits (sizes are for 1080p)', base=1.0, depth=0.5, ch='kick')
vfx.vfx('datamosh', 'Datamosh', 'Glitch',
        [F('p1', 'Smear', 0.5, 0.0, 1.0, '%', desc='How far the blocks are dragged'),
         F('p2', 'Blocks', 32.0, 8.0, 160.0, 'px', desc='A block\'s size (at 1080p)'),
         F('p3', 'Bleed', 0.4, 0.0, 1.0, '%', desc='The colours slipping apart as they drag')],
        'v50: the lost keyframe - blocks of the picture dragged along a motion field and smeared, the colours '
        'slipping apart, a new drag on every hit (sizes are for 1080p)', base=0.0, depth=1.0, ch='kick')
vfx.vfx('bitcrush', 'Bit Crush', 'Glitch',
        [F('p1', 'Bits', 3.0, 1.0, 8.0, desc='Bits a channel'),
         F('p2', 'Hold', 3.0, 1.0, 64.0, 'px', desc='Each sample held along its row this far (at 1080p; longer on '
                                                   'the hits)'),
         F('p3', 'Dither', 0.5, 0.0, 1.0, '%')],
        'v50: the colour crushed to a few bits a channel, dithered, each row\'s samples held for a few pixels - longer '
        'on the hits (sizes are for 1080p)', base=1.0, depth=0.5, ch='kick')
vfx.vfx('pixel_sort', 'Pixel Sort', 'Glitch',
        [F('p1', 'Threshold', 0.55, 0.0, 1.0, '%', desc='How bright a run must be to be sorted'),
         F('p2', 'Length', 0.25, 0.01, 1.0, '%', desc='How far the streaks run (a share of the height; longer on '
                                                     'the hits)'),
         E('p3', 'Direction', 'DOWN', [('DOWN', 'Hanging down'), ('UP', 'Rising'), ('RIGHT', 'To the right'),
                                       ('LEFT', 'To the left')])],
        'v50: the bright runs of the picture sorted out into streaks hanging off them, longer on the hits',
        base=1.0, depth=0.5, ch='kick')
vfx.vfx('corrupt', 'Corruption', 'Glitch',
        [F('p1', 'Blocks', 24.0, 4.0, 160.0, 'px', desc='A block\'s size (at 1080p)'),
         F('p2', 'Share', 0.3, 0.0, 1.0, '%', desc='How many blocks break on a hit'),
         F('p3', 'Rows', 0.3, 0.0, 1.0, '%', desc='How many rows smear out')],
        'v50: a damaged file - blocks stuck, copied from elsewhere or their channels swapped, rows smeared out, '
        'breaking anew on every hit (sizes are for 1080p)', base=0.0, depth=1.0, ch='snare')
NEW = ['lcd', 'eink', 'plasma_panel', 'led_board', 'cracked', 'jpeg', 'datamosh', 'bitcrush', 'pixel_sort', 'corrupt']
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


def _centres(g, I):
    """The pixel's centre (the compositor's Pixel is the pixel's index: centres at + 0.5, so the cells' floors and the
    samples at a pixel land on it, not between two)."""
    px, py = g.pixel(I)
    return g.add(px, 0.5), g.add(py, 0.5)


def _at(g, I, x, y):
    """The picture at (x, y) in pixels (a pixel's centre at its index + 0.5)."""
    rx, ry = g.res(I)
    return g.sample(I, g.div(x, rx), g.div(y, ry))


def _cell(g, px, w):
    """The cell a pixel is in (cells w px), its middle, and the pixel's place inside it (0 - 1)."""
    c = g.math('FLOOR', g.div(px, w))
    return c, g.mul(g.add(c, 0.5), w), g.math('FRACT', g.div(px, w))


def _band(g, f, lo, hi, soft):
    """1 for f between lo and hi, soft edges `soft` wide (all on 0..1 numbers)."""
    return g.mul(g.map_range(f, lo, g.add(lo, soft)), g.map_range(f, hi, g.sub(hi, soft)))


def _done(g, I, out, A, k=1.0):
    """The look mixed over the picture by the Amount (all of it from 1 / k)."""
    return g.keep_alpha(g.mix(I, out, g.clamp01(g.mul(A, k))), I)


# ====================================================================================== the screens
def _lcd(g, I, A, p):
    """The picture at each cell's middle (cells Size px); the cell's three thirds each one of red, green and blue (its
    own channel x 2.2, the others x 0.4 - a stripe a channel, so it keeps its brightness and its colour through the
    view), their edges and the cell's top and bottom dark by Grid; then as you see it, Angle x the Amount (to 2, so
    the hits wash it further): gamma 1 + 1.2 Angle (v - 0.5) (washed out toward the bottom, darker toward the top), a
    blue-violet cast low down, the backlight bleeding in within 6 % of the edges where it is dark."""
    px, py = _centres(g, I)
    u, v = g.uv(I)
    sc = _scale(g, I)
    w = g.math('MAXIMUM', g.mul(p[0], sc), 2.0)
    _cx, mx, fx = _cell(g, px, w)
    _cy, my, fy = _cell(g, py, w)
    pic = _at(g, I, mx, my)
    f3 = g.math('FRACT', g.mul(fx, 3.0))
    sub = g.math('FLOOR', g.mul(fx, 3.0))
    inside = g.mul(_band(g, f3, 0.0, 1.0, 0.18), _band(g, fy, 0.0, 1.0, 0.12))
    lit = g.add(g.sub(1.0, p[1]), g.mul(p[1], inside))
    f = [g.mul(g.math('MULTIPLY_ADD', _sel(g, sub, i), 1.8, 0.4), lit) for i in range(3)]
    cells = _vfac(g, pic, f)
    d, al = _to_seen(g, cells)
    ang = g.mul(p[2], g.math('MINIMUM', g.math('MAXIMUM', A, 0.0), 2.0))
    gam = g.math('MAXIMUM', g.math('MULTIPLY_ADD', g.mul(ang, 1.2), g.sub(v, 0.5), 1.0), 0.2)
    d = g.vmath('POWER', g.vmath('MAXIMUM', d, (0.0, 0.0, 0.0)), g.vec(gam, gam, gam))
    low = g.mul(ang, g.sub(1.0, v))
    d = g.vmath('ADD', d, g.vec(g.mul(low, -0.01), g.mul(low, -0.012), g.mul(low, 0.045)))
    edge = g.math('MINIMUM', g.math('MINIMUM', u, g.sub(1.0, u)), g.math('MINIMUM', v, g.sub(1.0, v)))
    L = _luma(g, d)
    bleed = g.mul(g.mul(g.mul(ang, 0.09), g.map_range(edge, 0.06, 0.0)), g.sub(1.0, g.clamp01(g.mul(L, 3.0))))
    d = g.vmath('ADD', d, g.vec(bleed, g.mul(bleed, 0.98), g.mul(bleed, 1.05)))
    return _done(g, I, _image(g, _from_seen(g, d), al), A)


def _eink(g, I, A, p, C):
    """As you see it: the brightness (or its negative, Ink), its contrast a little short (e-paper's), in Levels greys
    with a 1-pixel Bayer dither, as ink (#191a1c) on the paper (the Color, with fibres); Colour x the picture's own
    colour muted in; over an Amount of 1 the refresh: by (A - 1) x 2 its negative, then from 1.5 black."""
    px, py = _centres(g, I)
    sc = _scale(g, I)
    a = g.math('MAXIMUM', A, 0.0)
    d, al = _to_seen(g, I)
    L = _luma(g, d)
    neg = _sel(g, p[1], 1)
    L = g.math('MULTIPLY_ADD', neg, g.sub(g.sub(1.0, L), L), L)
    L = g.clamp01(g.mul(g.sub(L, 0.04), 1.12))
    n = g.math('MAXIMUM', g.sub(g.math('ROUND', p[0]), 1.0), 1.0)
    bay = _bayer(g, px, py, g.math('MAXIMUM', sc, 1.0))
    Lq = g.clamp01(g.div(g.math('FLOOR', g.add(g.mul(L, n), bay)), n))
    fib = g.sub(1.0, g.mul(g.noise3(g.vec(g.div(px, g.mul(sc, 2.5)), g.div(py, g.mul(sc, 14.0)), 3.1), 2.0, 0.6),
                           0.07))
    pr, pg, pb = g.xyz(g.vmath('MINIMUM', C, (0.95, 0.95, 0.95)))
    ink = _seen_col('#191a1c')
    chroma = g.vmath('SUBTRACT', d, g.vec(_luma(g, d), _luma(g, d), _luma(g, d)))
    out = []
    for i, (pc, ic) in enumerate(zip((pr, pg, pb), ink)):
        paper = g.mul(pc, fib)
        val = g.math('MULTIPLY_ADD', Lq, g.sub(paper, ic), ic)
        cc = g.xyz(chroma)[i]
        out.append(g.add(val, g.mul(g.mul(cc, g.mul(p[2], 1.3)), g.add(0.35, g.mul(Lq, 0.65)))))
    col = g.vec(*out)
    fl = g.clamp01(g.sub(a, 1.0))
    negc = g.vmath('SUBTRACT', g.vec(pr, pg, pb), col)
    col = g.vmath('ADD', col, g.vmath('SCALE', g.vmath('SUBTRACT', negc, col), scale=g.clamp01(g.mul(fl, 2.0))))
    col = g.vmath('SCALE', col, scale=g.sub(1.0, g.clamp01(g.sub(g.mul(fl, 2.0), 1.0))))
    return _done(g, I, _image(g, _from_seen(g, col), al), A)


def _plasma_panel(g, I, A, p):
    """The picture at each cell's middle (cells Size px), a little more saturated, its black a little lifted; each
    third of the cell a sub-cell of red, green or blue (x 3) with rounded ends between black ribs; as you see it the
    darks in 1/24 steps with a dither crawling a new way each frame (x Dither); a 7 px blur of it added x Glow x 0.5.
    (Each sub-cell its own channel x 2.3, the others x 0.35.)"""
    px, py = _centres(g, I)
    sc = _scale(g, I)
    w = g.math('MAXIMUM', g.mul(p[0], sc), 2.0)
    _cx, mx, fx = _cell(g, px, w)
    _cy, my, fy = _cell(g, py, w)
    pic = _at(g, I, mx, my)
    d, al = _to_seen(g, pic)
    L = _luma(g, d)
    d = g.vmath('ADD', g.vec(L, L, L), g.vmath('SCALE', g.vmath('SUBTRACT', d, g.vec(L, L, L)), scale=1.25))
    _sec, fr = g.time()
    ci = g.math('FLOOR', g.div(px, w))
    cj = g.math('FLOOR', g.div(py, w))
    nz = g.sub(g.white_noise(g.vec(ci, cj, fr)), 0.5)
    dark = g.sub(1.0, g.clamp01(g.mul(L, 2.5)))
    q = g.mul(g.mul(nz, p[1]), dark)
    chans = []
    for c in g.xyz(d):
        chans.append(g.add(g.div(g.math('FLOOR', g.add(g.mul(c, 24.0), g.add(q, 0.5))), 24.0), 0.012))
    d = g.vec(*chans)
    f3 = g.math('FRACT', g.mul(fx, 3.0))
    sub = g.math('FLOOR', g.mul(fx, 3.0))
    inside = g.mul(_band(g, f3, 0.08, 0.92, 0.12), _band(g, fy, 0.1, 0.9, 0.18))
    f = [g.mul(g.math('MULTIPLY_ADD', _sel(g, sub, i), 1.95, 0.35), inside) for i in range(3)]
    cells = _vfac(g, _image(g, _from_seen(g, d), al), f)
    glow = _blur(g, cells, g.mul(7.0, sc), g.mul(7.0, sc))
    out = g.mix(cells, glow, g.mul(p[2], 0.5), 'ADD')
    return _done(g, I, out, A)


def _led_board(g, I, A, p, C):
    """The picture at each pixel's middle (Pitch px) as you see it, a little punchier; Cluster: three round LEDs a
    pixel, red at the top left, green top right, blue below (each 0.22 of the pitch, a hot middle, x 2.4), lit by its
    channel; Mono: one round LED (0.36 of the pitch) lit by the brightness (x 1.6) in the Color; black between; a band
    of the refresh rolling up through it (x Scan) and a flicker each frame."""
    px, py = _centres(g, I)
    _u, v = g.uv(I)
    sc = _scale(g, I)
    w = g.math('MAXIMUM', g.mul(p[0], sc), 3.0)
    _cx, mx, fx = _cell(g, px, w)
    _cy, my, fy = _cell(g, py, w)
    d, al = _to_seen(g, _at(g, I, mx, my))
    d = g.vmath('MINIMUM', g.vmath('SCALE', d, scale=1.2), (1.0, 1.0, 1.0))
    r_, gg_, b_ = g.xyz(d)

    def dot(cx, cy, rad):
        dist = g.math('SQRT', g.add(g.mul(g.sub(fx, cx), g.sub(fx, cx)), g.mul(g.sub(fy, cy), g.sub(fy, cy))))
        return g.add(g.map_range(dist, rad, g.mul(rad, 0.55)), g.mul(g.map_range(dist, g.mul(rad, 0.5), 0.0), 0.35))
    clus = g.vmath('SCALE', g.vec(g.mul(dot(0.28, 0.7, 0.22), r_), g.mul(dot(0.72, 0.7, 0.22), gg_),
                                  g.mul(dot(0.5, 0.29, 0.22), b_)), scale=2.4)
    L = _luma(g, d)
    md = g.mul(g.mul(dot(0.5, 0.5, 0.36), L), 1.6)
    mono = g.vmath('SCALE', g.vmath('MINIMUM', C, (1.0, 1.0, 1.0)), scale=md)
    col = g.vmath('ADD', g.vmath('SCALE', clus, scale=_sel(g, p[1], 0)), g.vmath('SCALE', mono, scale=_sel(g, p[1], 1)))
    sec, fr = g.time()
    roll = g.sub(1.0, g.mul(g.mul(p[2], 0.55), g.add(0.5, g.mul(0.5, g.math('SINE', g.mul(g.sub(g.mul(v, 2.3), g.mul(
        sec, 1.7)), TAU))))))
    flick = g.add(1.0, g.mul(g.mul(p[2], 0.06), g.sub(g.white_noise(g.vec(fr, 3.7, 1.1)), 0.5)))
    col = g.vmath('SCALE', col, scale=g.mul(roll, flick))
    return _done(g, I, _image(g, _from_seen(g, col), al), A)


def _cracked(g, I, A, p):
    """Round an impact (0.66, 0.36 of the frame): Voronoi cells, finer near it (the shards), each sampling the picture
    a little out of line by its cell's colour; their edges thin bright lines with a dark side (x Cracks, fading with
    the distance); twelve long cracks straight out from it; the liquid crystal black within Blot x (0.07 + 0.08 x
    the Amount over 1) of it, ragged, a rainbow at its edge; Lines x four columns of pixels stuck on in magenta, green,
    white and cyan."""
    u, v = g.uv(I)
    px, _py = _centres(g, I)
    asp, rx, ry = g.aspect(I)
    sc = _scale(g, I)
    a = g.math('MAXIMUM', A, 0.0)
    X, Y = g.mul(g.sub(u, 0.66), asp), g.sub(v, 0.36)
    r = g.math('SQRT', g.add(g.add(g.mul(X, X), g.mul(Y, Y)), 1e-6))
    ang = g.math('ARCTAN2', Y, X)
    k = g.mul(p[0], g.clamp01(a))
    scale = g.add(5.0, g.mul(26.0, g.math('EXPONENT', g.div(r, -0.22))))
    vin = g.vmath('SCALE', g.vec(X, Y, 0.0), scale=scale)
    vor = g.N.new('ShaderNodeTexVoronoi')
    vor.feature = 'F1'
    vor.inputs['Scale'].default_value = 1.0
    g._set(vor.inputs['Vector'], vin)
    ed = g.N.new('ShaderNodeTexVoronoi')
    ed.feature = 'DISTANCE_TO_EDGE'
    ed.inputs['Scale'].default_value = 1.0
    g._set(ed.inputs['Vector'], vin)
    e_dist = g.div(ed.outputs['Distance'], scale)
    cr, cg_, _cb = g.xyz(vor.outputs['Color'])
    off = g.mul(g.mul(k, 0.006), g.math('EXPONENT', g.div(r, -0.5)))
    pic = g.sample(I, g.add(u, g.mul(g.sub(cr, 0.5), off)), g.add(v, g.mul(g.sub(cg_, 0.5), off)))
    near = g.math('EXPONENT', g.div(r, g.mul(g.add(0.12, g.mul(k, 0.5)), -1.0)))
    lw = g.div(g.mul(1.4, sc), ry)
    lines = g.mul(g.map_range(e_dist, lw, 0.0), near)
    shade = g.mul(g.map_range(e_dist, g.mul(lw, 3.0), lw), near)
    n_r = 12.0
    secf = g.mul(g.add(g.div(ang, TAU), 0.5), n_r)
    sid = g.math('FLOOR', secf)
    jit = g.white_noise(g.vec(sid, 4.2, 0.0))
    ray_len = g.mul(g.add(0.25, g.mul(jit, 0.75)), g.add(0.2, g.mul(k, 0.8)))
    dang = g.mul(g.math('ABSOLUTE', g.sub(g.math('FRACT', g.add(secf, g.mul(g.sub(jit, 0.5), 0.6))), 0.5)),
                 g.mul(r, TAU / n_r))
    rays = g.mul(g.map_range(dang, lw, 0.0), g.map_range(r, ray_len, g.mul(ray_len, 0.6)))
    crack = g.clamp01(g.mul(g.add(lines, rays), k))
    d, al = _to_seen(g, pic)
    d = g.vmath('SCALE', d, scale=g.sub(1.0, g.mul(g.mul(shade, k), 0.5)))
    d = g.vmath('ADD', d, g.vec(g.mul(crack, 0.75), g.mul(crack, 0.78), g.mul(crack, 0.8)))
    rb = g.mul(p[1], g.add(0.07, g.mul(g.clamp01(g.sub(a, 1.0)), 0.08)))
    rag = g.mul(g.sub(g.noise3(g.vec(g.mul(X, 9.0), g.mul(Y, 9.0), 1.7), 3.0, 0.6), 0.5), g.mul(rb, 0.7))
    rr = g.add(r, rag)
    blot = g.map_range(rr, rb, g.mul(rb, 0.92))
    fringe = g.mul(g.map_range(rr, g.mul(rb, 1.6), rb), g.sub(1.0, blot))
    hue = g.mul(g.div(g.sub(rr, rb), g.math('MAXIMUM', g.mul(rb, 0.6), 1e-4)), TAU)
    fr_c = [g.mul(g.mul(fringe, 0.35), g.add(0.5, g.mul(0.5, g.math('COSINE', g.add(hue, o))))) for o in
            (0.0, 2.094, 4.189)]
    d = g.vmath('ADD', g.vmath('SCALE', d, scale=g.sub(1.0, blot)), g.vec(*fr_c))
    cols = ((0.95, 0.15, 0.85), (0.2, 0.95, 0.3), (0.95, 0.95, 0.95), (0.2, 0.9, 0.95))
    for i, cc in enumerate(cols):
        x0 = g.mul(rx, (0.13, 0.41, 0.58, 0.83)[i])
        on = g.mul(g.mul(p[2], g.map_range(g.math('ABSOLUTE', g.sub(px, x0)), g.mul(1.6, sc), g.mul(0.6, sc))),
                   g.math('GREATER_THAN', p[2], 0.25 * i))
        d = g.vmath('ADD', g.vmath('SCALE', d, scale=g.sub(1.0, on)), g.vmath('SCALE', cc, scale=on))
    return _done(g, I, _image(g, _from_seen(g, d), al), A, 4.0)


# ====================================================================================== the glitches
def _jpeg(g, I, A, p):
    """Blocks Block px: each a bilinear patch through the picture at its four corners (its smooth part), mixed toward
    the picture itself by the quality squared (q = Quality less 0.4 x the Amount over 1); as you see it, its
    brightness in 6 + 40 q steps; the colour (the difference from the brightness) from the middle of a block twice as
    big; mosquito noise x Ringing where the block is busy (its detail lost), a checker of the finest pattern."""
    px, py = _centres(g, I)
    sc = _scale(g, I)
    a = g.math('MAXIMUM', A, 0.0)
    q = g.clamp01(g.sub(p[0], g.mul(g.math('MAXIMUM', g.sub(a, 1.0), 0.0), 0.4)))
    blk = g.math('MAXIMUM', g.mul(p[1], sc), 2.0)
    bx = g.mul(g.math('FLOOR', g.div(px, blk)), blk)
    by = g.mul(g.math('FLOOR', g.div(py, blk)), blk)
    x1, y1 = g.add(bx, g.sub(blk, 0.5)), g.add(by, g.sub(blk, 0.5))
    x0, y0 = g.add(bx, 0.5), g.add(by, 0.5)
    fx = g.clamp01(g.div(g.sub(px, x0), g.sub(blk, 1.0)))
    fy = g.clamp01(g.div(g.sub(py, y0), g.sub(blk, 1.0)))
    c00, _a0 = _to_seen(g, _at(g, I, x0, y0))
    c10, _a1 = _to_seen(g, _at(g, I, x1, y0))
    c01, _a2 = _to_seen(g, _at(g, I, x0, y1))
    c11, _a3 = _to_seen(g, _at(g, I, x1, y1))
    lo = g.vmath('ADD', c00, g.vmath('SCALE', g.vmath('SUBTRACT', c10, c00), scale=fx))
    hi = g.vmath('ADD', c01, g.vmath('SCALE', g.vmath('SUBTRACT', c11, c01), scale=fx))
    patch = g.vmath('ADD', lo, g.vmath('SCALE', g.vmath('SUBTRACT', hi, lo), scale=fy))
    d, al = _to_seen(g, I)
    q2 = g.mul(q, q)
    mixd = g.vmath('ADD', patch, g.vmath('SCALE', g.vmath('SUBTRACT', d, patch), scale=q2))
    Y = _luma(g, mixd)
    lv = g.add(6.0, g.mul(q, 40.0))
    Yq = g.div(g.math('FLOOR', g.add(g.mul(Y, lv), 0.5)), lv)
    b2 = g.mul(blk, 2.0)
    cc, _a4 = _to_seen(g, _at(g, I, g.mul(g.add(g.math('FLOOR', g.div(px, b2)), 0.5), b2),
                              g.mul(g.add(g.math('FLOOR', g.div(py, b2)), 0.5), b2)))
    Lc = _luma(g, cc)
    chroma = g.vmath('SUBTRACT', cc, g.vec(Lc, Lc, Lc))
    Ld = _luma(g, d)
    chroma = g.vmath('ADD', chroma, g.vmath('SCALE', g.vmath('SUBTRACT', g.vmath('SUBTRACT', d, g.vec(Ld, Ld, Ld)),
                                                                        chroma), scale=q2))
    busy = g.clamp01(g.mul(g.math('ABSOLUTE', g.sub(Ld, _luma(g, patch))), 6.0))
    chk = g.sub(g.mul(g.math('FLOORED_MODULO', g.add(g.math('FLOOR', px), g.math('FLOOR', py)), 2.0), 2.0), 1.0)
    mos = g.mul(g.mul(g.mul(chk, busy), g.mul(p[2], 0.09)), g.sub(1.0, q))
    Yo = g.add(Yq, mos)
    out = g.vmath('ADD', g.vec(Yo, Yo, Yo), chroma)
    return _done(g, I, _image(g, _from_seen(g, out), al), A)


def _datamosh(g, I, A, p):
    """Blocks Blocks px, each dragged along a motion field (a smooth noise over the blocks, a new one every six
    frames) Smear x 0.12 of the frame x the Amount; a third of them, by chance, the whole way and the rest a third of
    it; the picture smeared back along the drag (six samples), its red dragged (1 + Bleed / 2) as far and its blue (1 -
    Bleed / 2): the colours slipping apart."""
    u, v = g.uv(I)
    px, py = _centres(g, I)
    asp, _rx, _ry = g.aspect(I)
    sc = _scale(g, I)
    a = g.math('MAXIMUM', A, 0.0)
    blk = g.math('MAXIMUM', g.mul(p[1], sc), 4.0)
    bi, bj = g.math('FLOOR', g.div(px, blk)), g.math('FLOOR', g.div(py, blk))
    _sec, fr = g.time()
    seed = g.math('FLOOR', g.div(fr, 6.0))
    mvx = g.sub(g.noise3(g.vec(g.mul(bi, 0.21), g.mul(bj, 0.21), g.mul(seed, 1.37)), 1.0, 0.5), 0.5)
    mvy = g.sub(g.noise3(g.vec(g.add(g.mul(bi, 0.21), 7.3), g.mul(bj, 0.21), g.mul(seed, 1.37)), 1.0, 0.5), 0.5)
    full = g.math('LESS_THAN', g.white_noise(g.vec(bi, bj, seed)), 0.34)
    ln = g.mul(g.mul(g.mul(p[0], 0.12 * 3.0), a), g.add(0.34, g.mul(full, 0.66)))
    dx, dy = g.div(g.mul(mvx, ln), asp), g.mul(mvy, ln)
    acc = {'r': None, 'g': None, 'b': None}
    taps = 6
    for j in range(taps):
        f0 = j / (taps - 1.0)
        for ch, kk in (('r', g.add(1.0, g.mul(p[2], 0.5))), ('g', 1.0), ('b', g.sub(1.0, g.mul(p[2], 0.5)))):
            s = g.sample(I, g.sub(u, g.mul(g.mul(dx, kk), f0 + 1.0)), g.sub(v, g.mul(g.mul(dy, kk), f0 + 1.0)))
            c = g.rgba(s)[{'r': 0, 'g': 1, 'b': 2}[ch]]
            acc[ch] = c if acc[ch] is None else g.add(acc[ch], c)
    _r, _g, _b, al = g.rgba(I)
    out = g.comb(g.div(acc['r'], float(taps)), g.div(acc['g'], float(taps)), g.div(acc['b'], float(taps)), al)
    return _done(g, I, out, A, 3.0)


def _bitcrush(g, I, A, p):
    """Each row's samples held Hold px (x 1 + 3 x the Amount over 1), as you see it each channel in 2^Bits - 1 steps
    with a 4 x 4 Bayer dither (x Dither)."""
    px, py = _centres(g, I)
    sc = _scale(g, I)
    a = g.math('MAXIMUM', A, 0.0)
    hold = g.math('MAXIMUM', g.mul(g.mul(p[1], sc), g.add(1.0, g.mul(g.math('MAXIMUM', g.sub(a, 1.0), 0.0), 3.0))),
                  1.0)
    xs = g.mul(g.add(g.math('FLOOR', g.div(px, hold)), 0.5), hold)
    d, al = _to_seen(g, _at(g, I, xs, py))
    n = g.sub(g.math('POWER', 2.0, g.math('ROUND', g.math('MAXIMUM', p[0], 1.0))), 1.0)
    bay = g.mul(g.sub(_bayer(g, px, py, g.math('MAXIMUM', sc, 1.0)), 0.5), p[2])
    chans = [g.clamp01(g.div(g.math('FLOOR', g.add(g.add(g.mul(c, n), 0.5), bay)), n)) for c in g.xyz(d)]
    return _done(g, I, _image(g, _from_seen(g, g.vec(*chans)), al), A)


def _pixel_sort(g, I, A, p):
    """Looking back along the Direction 16 steps over Length x (0.6 + 0.4 x the Amount, to 2) of the height: each step's
    picture as you see it where it is brighter than Threshold, fading with the distance - the brightest of them (each
    channel) laid over the picture where it is brighter: the bright runs pulled out into streaks."""
    u, v = g.uv(I)
    asp, _rx, _ry = g.aspect(I)
    a = g.math('MAXIMUM', A, 0.0)
    ln = g.mul(p[1], g.add(0.6, g.mul(g.math('MINIMUM', a, 2.0), 0.4)))
    # (the way back to the source: down's streak comes from above)
    dirs = ((0.0, 1.0), (0.0, -1.0), (-1.0, 0.0), (1.0, 0.0))
    sx = g.add(g.add(g.mul(_sel(g, p[2], 2), dirs[2][0]), g.mul(_sel(g, p[2], 3), dirs[3][0])), 0.0)
    sy = g.add(g.mul(_sel(g, p[2], 0), dirs[0][1]), g.mul(_sel(g, p[2], 1), dirs[1][1]))
    sx = g.div(sx, asp)
    d, al = _to_seen(g, I)
    best = d
    steps = 16
    for k in range(1, steps + 1):
        f0 = k / float(steps)
        s, _a = _to_seen(g, g.sample(I, g.add(u, g.mul(g.mul(sx, ln), f0)), g.add(v, g.mul(g.mul(sy, ln), f0))))
        L = _luma(g, s)
        on = g.mul(g.math('GREATER_THAN', L, p[0]), (1.0 - f0) ** 0.6)
        best = g.vmath('MAXIMUM', best, g.vmath('SCALE', s, scale=on))
    return _done(g, I, _image(g, _from_seen(g, best), al), A)


def _corrupt(g, I, A, p):
    """Blocks Blocks px, a new pattern every two frames: a block breaks by chance (Share x the Amount x 0.5) - stuck at
    its corner's colour, a copy of a block up to four along, or its channels rolled, by another chance;
    rows four pixels high smear out (Rows x the Amount x 0.3), each the colour at one place along it. (The channels
    rolled: red from blue, green from red, blue from green.)"""
    px, py = _centres(g, I)
    rx, _ry = g.res(I)
    sc = _scale(g, I)
    a = g.math('MAXIMUM', A, 0.0)
    blk = g.math('MAXIMUM', g.mul(p[0], sc), 2.0)
    bi, bj = g.math('FLOOR', g.div(px, blk)), g.math('FLOOR', g.div(py, blk))
    _sec, fr = g.time()
    seed = g.math('FLOOR', g.div(fr, 2.0))
    h1 = g.white_noise(g.vec(bi, bj, seed))
    h2 = g.white_noise(g.vec(g.add(bi, 17.0), g.add(bj, 3.0), seed))
    h3 = g.white_noise(g.vec(g.add(bi, 5.0), g.add(bj, 29.0), seed))
    broken = g.math('LESS_THAN', h1, g.mul(g.mul(p[1], a), 0.5))
    stuck = _at(g, I, g.add(g.mul(bi, blk), 0.5), g.add(g.mul(bj, blk), 0.5))
    shift = g.mul(g.math('ROUND', g.mul(g.sub(h3, 0.5), 8.0)), blk)
    copy = _at(g, I, g.add(px, shift), py)
    r, gg, b, al = g.rgba(I)
    roll = g.comb(b, r, gg, al)
    out = g.mix(stuck, copy, g.math('GREATER_THAN', h2, 0.34))
    out = g.mix(out, roll, g.math('GREATER_THAN', h2, 0.72))
    res = g.mix(I, out, broken)
    rh = g.math('MAXIMUM', g.mul(4.0, sc), 1.0)
    row = g.math('FLOOR', g.div(py, rh))
    hr = g.white_noise(g.vec(row, 9.1, seed))
    smear = g.math('LESS_THAN', hr, g.mul(g.mul(p[2], a), 0.3))
    xs = g.mul(g.white_noise(g.vec(row, 2.3, seed)), rx)
    res = g.mix(res, _at(g, I, xs, py), smear)
    return g.keep_alpha(res, I)


vfx.BUILD.update({'lcd': _lcd, 'eink': _eink, 'plasma_panel': _plasma_panel, 'led_board': _led_board,
                  'cracked': _cracked, 'jpeg': _jpeg, 'datamosh': _datamosh, 'bitcrush': _bitcrush,
                  'pixel_sort': _pixel_sort, 'corrupt': _corrupt})
