"""v51 (round 23: "Codes & Signals", the next Color Corrections after the screens and glitches were kept - Pixel Sort's
note: "sick"): Visual FX of the picture as codes and signals - text, stereo, video fields, a camera's sensor and
shutter, a scanner, a LiDAR, a hologram, a lost packet - for the Codes & Signals Color Corrections (vfxpresets.CC5).
Like vfxscreens' they are compositor groups after Mixxer's grade, their Amount the music (base + depth x channel): at
0 the picture as it was, at 1 the look as set, over 1 pushed further on the hits (sizes are for 1080p).

  ascii            ASCII Art        the picture in text: each cell a character as dense as the cell is bright (ten,
                                    space to block, a 3 x 5 font), in one colour, in the picture's own, or as falling
                                    code - green signs flickering, as bright as the cell
  anaglyph         Anaglyph 3D      red-cyan stereo: the red from a copy pushed one way, green and blue the other, the
                                    bright parts pushed further (nearer), wider on the hits
  interlace        Interlaced       a video field's lines: every other line combed sideways (further on the hits), the
                                    fields bobbing a line a frame, the lines between darker
  rolling_shutter  Rolling Shutter  a phone camera's shutter reading the rows one by one: the picture skewed and
                                    wobbling like jelly, on the hits
  bayer            Camera Sensor    the raw sensor: each pixel one of red, green or blue in the Bayer pattern,
                                    demosaiced a little, the sensor's noise in the darks
  lidar            LiDAR            a laser scanner's point cloud: dots along scan lines coloured by depth (the
                                    brightness), a sweep running down on the hits
  scanner          Scanner Drag     a flatbed scan with the page moving: rows dragged into streaks under the scan bar,
                                    the colours out of register, the bar's light
  hologram         Hologram         a projected hologram: the picture in one colour of light, scan lines rolling up, a
                                    flicker, its colours split, torn sideways on the hits
  packet_loss      Packet Loss      a video stream losing packets: from a block on, the rest of its row of blocks lost -
                                    smeared down from the row above or flat grey-green - on the hits
"""
import math

from . import glyphs, vfx
from .engine.fxdefs import E, F
from .vfxgrades import _blur, _from_seen, _image, _luma, _scale, _sel, _to_seen
from .vfxscreens import _at, _centres, _done

TAU = 2.0 * math.pi
CAT = 'Signals'
if CAT not in vfx.CATS:
    vfx.CATS.append(CAT)

vfx.vfx('ascii', 'ASCII Art', CAT,
        [F('p1', 'Size', 8.0, 4.0, 64.0, 'px', desc='A character\'s width (at 1080p; its height 1.5 x)'),
         E('p2', 'Style', 'MONO', [('MONO', 'The characters in the Color'),
                                   ('COLOUR', 'The characters in the picture\'s own colours'),
                                   ('CODE', 'Falling code: green signs flickering, as bright as the cell')]),
         F('p3', 'Contrast', 0.4, 0.0, 1.0, '%')],
        'v51: the picture as text - each cell a character as dense as the cell is bright, ten of them from a space to '
        'a block - in one colour, in the picture\'s colours or as flickering green code; over 1 (on the hits) the '
        'characters bolder (sizes are for 1080p)', color=(0.78, 1.0, 0.84), base=1.0, depth=0.0,
        color_desc='The characters (Mono)')
vfx.vfx('anaglyph', 'Anaglyph 3D', CAT,
        [F('p1', 'Shift', 10.0, 0.0, 80.0, 'px', desc='How far apart the two eyes\' pictures are (at 1080p)'),
         F('p2', 'Depth', 0.6, 0.0, 1.0, '%', desc='How much more the bright parts are pushed (nearer)'),
         F('p3', 'Mono', 0.6, 0.0, 1.0, '%', desc='The picture grey first, as the glasses see it best')],
        'v51: red-cyan stereo - the red from a copy pushed one way, green and blue the other, the bright parts '
        'pushed further; wider on the hits (sizes are for 1080p)', base=1.0, depth=0.6, ch='kick')
vfx.vfx('interlace', 'Interlaced', CAT,
        [F('p1', 'Comb', 8.0, 0.0, 80.0, 'px', desc='How far every other line is combed sideways (at 1080p)'),
         F('p2', 'Lines', 0.3, 0.0, 1.0, '%', desc='The lines between the field\'s darker'),
         F('p3', 'Bob', 0.5, 0.0, 1.0, '%', desc='The fields bobbing a line each frame')],
        'v51: a video field\'s lines - every other line combed sideways in ragged runs, further on the hits, the '
        'fields bobbing, the lines between darker (sizes are for 1080p)', base=0.3, depth=1.0, ch='kick')
vfx.vfx('rolling_shutter', 'Rolling Shutter', CAT,
        [F('p1', 'Skew', 0.4, 0.0, 1.0, '%', desc='The picture leaning as the rows are read one by one'),
         F('p2', 'Jello', 0.4, 0.0, 1.0, '%', desc='The rows wobbling like jelly'),
         F('p3', 'Speed', 3.0, 0.1, 20.0, 'x', desc='The wobble\'s speed')],
        'v51: a phone camera\'s rolling shutter - the picture skewed and wobbling like jelly, on the hits',
        base=0.0, depth=1.0, ch='kick')
vfx.vfx('bayer', 'Camera Sensor', CAT,
        [F('p1', 'Size', 2.0, 1.0, 24.0, 'px', desc='A sensor pixel (at 1080p)'),
         F('p2', 'Demosaic', 0.35, 0.0, 1.0, '%', desc='0: the raw mosaic; 1: the colour worked back out of it'),
         F('p3', 'Noise', 0.4, 0.0, 1.0, '%', desc='The sensor\'s noise in the darks')],
        'v51: the raw sensor - each pixel only one of red, green or blue in the Bayer pattern (two greens to a red '
        'and a blue), demosaiced a little, the noise in the darks (sizes are for 1080p)', base=1.0, depth=0.0)
vfx.vfx('lidar', 'LiDAR', CAT,
        [F('p1', 'Rows', 9.0, 3.0, 60.0, 'px', desc='From one scan line to the next (at 1080p)'),
         F('p2', 'Dots', 0.4, 0.05, 1.0, '%', desc='A point\'s size'),
         F('p3', 'Sweep', 0.6, 0.0, 1.0, '%', desc='The sweep running down the frame on the hits')],
        'v51: a laser scanner\'s point cloud - dots along scan lines, coloured by depth (the brightness: far blue to '
        'near red), a sweep running down on the hits (sizes are for 1080p)', base=1.0, depth=1.0, ch='bar_pulse')
vfx.vfx('scanner', 'Scanner Drag', CAT,
        [F('p1', 'Drag', 0.5, 0.0, 1.0, '%', desc='How far the rows under the scan bar are dragged'),
         F('p2', 'Light', 0.5, 0.0, 1.0, '%', desc='The scan bar\'s light'),
         F('p3', 'Shift', 6.0, 0.0, 40.0, 'px', desc='The colours out of register (at 1080p)')],
        'v51: a flatbed scan with the page moving - the rows under the scan bar dragged into streaks, the colours out '
        'of register, the bar\'s light; the bar running down on the hits (sizes are for 1080p)', base=1.0,
        depth=1.0, ch='bar_pulse')
vfx.vfx('hologram', 'Hologram', CAT,
        [F('p1', 'Lines', 5.0, 2.0, 40.0, 'px', desc='The scan lines (at 1080p)'),
         F('p2', 'Flicker', 0.4, 0.0, 1.0, '%'),
         F('p3', 'Tear', 0.5, 0.0, 1.0, '%', desc='Bands torn sideways on the hits')],
        'v51: a projected hologram - the picture in one colour of light (the Color), scan lines rolling up, a '
        'flicker, its colours split, bands torn sideways on the hits (sizes are for 1080p)', color=(0.35, 0.85, 1.0),
        base=1.0, depth=1.0, ch='snare', color_desc='The hologram\'s light')
vfx.vfx('packet_loss', 'Packet Loss', 'Glitch',
        [F('p1', 'Blocks', 16.0, 4.0, 96.0, 'px', desc='A block\'s size (at 1080p)'),
         F('p2', 'Loss', 0.35, 0.0, 1.0, '%', desc='How many rows of blocks lose a packet on a hit'),
         F('p3', 'Grey', 0.3, 0.0, 1.0, '%', desc='0: the lost blocks smeared down from the row above; 1: flat '
                                                  'grey-green')],
        'v51: a video stream losing packets on the hits - from a block on, the rest of its row of blocks lost, '
        'smeared down from the row above or flat grey-green (sizes are for 1080p)', base=0.0, depth=1.0, ch='kick')
NEW = ['ascii', 'anaglyph', 'interlace', 'rolling_shutter', 'bayer', 'lidar', 'scanner', 'hologram', 'packet_loss']
for _k in NEW:
    if _k not in vfx.ORDER:
        vfx.ORDER.append(_k)


# ====================================================================================== shared
def _pick(g, idx, codes):
    """The code at index idx (0 ...) of a list of numbers: sum of (idx == i) x code."""
    out = 0.0
    for i, c in enumerate(codes):
        if c:
            out = g.math('MULTIPLY_ADD', _sel(g, idx, i), float(c), out)
    return out


def _glyph_bit(g, code, fx, fy):
    """Whether a cell's pixel is lit in a 3 x 5 glyph drawn in a 4 x 6 cell (a column and a row of gap, right and
    below): fx, fy the pixel's place in the cell (0 - 1, fy from the bottom, as the compositor counts)."""
    gx = g.math('FLOOR', g.mul(fx, 4.0))
    gyb = g.math('FLOOR', g.mul(fy, 6.0))
    row = g.sub(5.0, gyb)                                    # (0 the top row)
    idx = g.math('MULTIPLY_ADD', row, 3.0, gx)
    bit = g.math('FLOORED_MODULO', g.math('FLOOR', g.div(code, g.math('POWER', 2.0, idx))), 2.0)
    return g.mul(g.mul(bit, g.math('LESS_THAN', gx, 2.5)), g.mul(g.math('GREATER_THAN', gyb, 0.5),
                                                               g.math('LESS_THAN', gyb, 5.5)))


def _vec_mix(g, a, b, f):
    return g.vmath('ADD', a, g.vmath('SCALE', g.vmath('SUBTRACT', b, a), scale=f))


# ====================================================================================== the effects
def _ascii(g, I, A, p, C):
    """Cells Size px wide, 1.5 x as tall: the picture blurred over a cell and taken at its middle, as you see it, its
    brightness through the Contrast (about the middle grey, x 1 + 2 Contrast) picks one of ten characters (a space,
    . : - + = % * # and a block) of a 3 x 5 font drawn in the cell. Mono: the lit pixels in the Color; Colour: in the
    cell's colour (brightened to show); Code: one of the falling-code font's sixteen signs, a new one every three
    frames by chance, green as bright as the cell (white at the top). Over an Amount of 1, bolder (the cell's
    brightness x up to 1.5)."""
    px, py = _centres(g, I)
    sc = _scale(g, I)
    a = g.math('MAXIMUM', A, 0.0)
    cw = g.math('MAXIMUM', g.mul(p[0], sc), 4.0)
    chh = g.mul(cw, 1.5)
    ci, cj = g.math('FLOOR', g.div(px, cw)), g.math('FLOOR', g.div(py, chh))
    fx, fy = g.math('FRACT', g.div(px, cw)), g.math('FRACT', g.div(py, chh))
    soft = _blur(g, I, g.mul(cw, 0.5), g.mul(chh, 0.5))
    d, al = _to_seen(g, _at(g, soft, g.mul(g.add(ci, 0.5), cw), g.mul(g.add(cj, 0.5), chh)))
    L = _luma(g, d)
    L = g.clamp01(g.math('MULTIPLY_ADD', g.sub(L, 0.5), g.add(1.0, g.mul(p[2], 2.0)), 0.5))
    L = g.clamp01(g.mul(L, g.add(1.0, g.mul(g.clamp01(g.sub(a, 1.0)), 0.5))))
    lvl = g.math('MINIMUM', g.math('FLOOR', g.mul(L, 10.0)), 9.0)
    on = _glyph_bit(g, _pick(g, lvl, glyphs.RAMP_CODES), fx, fy)
    mono = g.vmath('SCALE', g.vmath('MINIMUM', C, (0.95, 0.95, 0.95)), scale=on)
    dr_, dg_, db_ = g.xyz(d)
    top = g.math('MAXIMUM', g.math('MAXIMUM', dr_, dg_), g.math('MAXIMUM', db_, 0.25))
    colour = g.vmath('SCALE', g.vmath('DIVIDE', d, g.vec(top, top, top)), scale=g.mul(on, 0.92))
    _sec, fr = g.time()
    seed = g.math('FLOOR', g.div(fr, 3.0))
    gs = g.math('FLOOR', g.mul(g.white_noise(g.vec(ci, cj, seed)), 16.0))
    on_c = _glyph_bit(g, _pick(g, gs, glyphs.RAIN_CODES), fx, fy)
    Lc = _luma(g, d)
    code = g.vmath('SCALE', _vec_mix(g, g.vec(0.1, 0.62, 0.2), g.vec(0.7, 0.98, 0.72), g.clamp01(g.mul(
        g.sub(Lc, 0.4), 2.0))), scale=g.mul(on_c, g.clamp01(g.add(g.mul(Lc, 2.4), 0.08))))
    col = g.vmath('ADD', g.vmath('ADD', g.vmath('SCALE', mono, scale=_sel(g, p[1], 0)),
                                 g.vmath('SCALE', colour, scale=_sel(g, p[1], 1))),
                  g.vmath('SCALE', code, scale=_sel(g, p[1], 2)))
    return _done(g, I, _image(g, _from_seen(g, col), al), A)


def _anaglyph(g, I, A, p):
    """Each pixel's shift Shift x (1 - Depth + 1.6 Depth x its brightness as you see it) x the Amount: the red from the
    picture that far to the right (the left eye's), green and blue from as far to the left; Mono x each copy greyed
    first (the glasses see it best)."""
    u, v = g.uv(I)
    _asp, rx, _ry = g.aspect(I)
    sc = _scale(g, I)
    a = g.math('MAXIMUM', A, 0.0)
    d0, al = _to_seen(g, I)
    L0 = _luma(g, d0)
    sh = g.div(g.mul(g.mul(g.mul(p[0], sc), a), g.math('MULTIPLY_ADD', p[1], g.sub(g.mul(L0, 1.6), 1.0), 1.0)), rx)
    dl, _a1 = _to_seen(g, g.sample(I, g.add(u, sh), v))
    dr, _a2 = _to_seen(g, g.sample(I, g.sub(u, sh), v))
    Ll, Lr = _luma(g, dl), _luma(g, dr)
    dl = _vec_mix(g, dl, g.vec(Ll, Ll, Ll), p[2])
    dr = _vec_mix(g, dr, g.vec(Lr, Lr, Lr), p[2])
    out = g.vec(g.xyz(dl)[0], g.xyz(dr)[1], g.xyz(dr)[2])
    return _done(g, I, _image(g, _from_seen(g, out), al), g.math('MINIMUM', g.mul(a, 4.0), 1.0))


def _interlace(g, I, A, p):
    """Lines a 1080p line high; every other line (the field not shown this frame) taken Comb x the Amount x a ragged
    run's share (noise along the rows) sideways, the two fields swapping each frame and bobbing Bob x a line; those
    lines darker by Lines."""
    px, py = _centres(g, I)
    sc = _scale(g, I)
    a = g.math('MAXIMUM', A, 0.0)
    lh = g.math('MAXIMUM', sc, 1.0)
    row = g.math('FLOOR', g.div(py, lh))
    _sec, fr = g.time()
    field = g.math('FLOORED_MODULO', fr, 2.0)
    other = g.math('ABSOLUTE', g.sub(g.math('FLOORED_MODULO', row, 2.0), field))     # (1: the field not shown)
    rag = g.noise3(g.vec(g.div(row, 24.0), g.mul(fr, 0.37), 2.3), 1.0, 0.5)
    dx = g.mul(g.mul(g.mul(g.mul(p[0], sc), a), g.add(0.25, g.mul(rag, 1.5))), other)
    dy = g.mul(g.mul(p[2], lh), g.sub(field, 0.5))
    pic = _at(g, I, g.add(px, dx), g.add(py, dy))
    dark = g.sub(1.0, g.mul(p[1], other))
    d, al = _to_seen(g, pic)
    return _done(g, I, _image(g, _from_seen(g, g.vmath('SCALE', d, scale=dark)), al),
                 g.math('MINIMUM', g.mul(a, 4.0), 1.0))


def _rolling_shutter(g, I, A, p):
    """The rows read top to bottom: each taken Skew x 0.14 x the Amount x its height from the middle sideways (a lean),
    and Jello x 0.022 x the Amount x sin 2 pi (3 v - Speed x seconds) more (a wobble); the columns squashed Jello x
    0.012 x sin 2 pi (2 u - 0.7 Speed x seconds) up and down."""
    u, v = g.uv(I)
    asp, _rx, _ry = g.aspect(I)
    a = g.math('MAXIMUM', A, 0.0)
    sec, _fr = g.time()
    ph = g.mul(sec, p[2])
    dx = g.add(g.mul(g.mul(p[0], 0.14), g.sub(v, 0.5)), g.mul(g.mul(p[1], 0.022), g.math('SINE', g.mul(
        g.sub(g.mul(v, 3.0), ph), TAU))))
    dy = g.mul(g.mul(p[1], 0.012), g.math('SINE', g.mul(g.sub(g.mul(u, 2.0), g.mul(ph, 0.7)), TAU)))
    out = g.sample(I, g.add(u, g.div(g.mul(dx, a), asp)), g.add(v, g.mul(dy, a)))
    return _done(g, I, g.keep_alpha(out, I), g.math('MINIMUM', g.mul(a, 4.0), 1.0))


RB_GAIN, G_GAIN = 4.5, 1.4      # (the raw mosaic's gains, red and blue more: through the view the mosaic's lone red
#                                  and blue pixels read darker than its greens)


def _bayer(g, I, A, p):
    """Sensor pixels Size px in the Bayer pattern (red, green / green, blue); each keeps only its own channel of the
    picture (in light: red and blue x RB_GAIN, green x G_GAIN - the raw mosaic), and Demosaic of the way to the colour
    worked back out of it (the mosaic blurred over two sensor pixels, each channel back to its share: red and blue x 4
    / RB_GAIN, green x 2 / G_GAIN); the sensor's noise x Noise in the darks, new each frame."""
    px, py = _centres(g, I)
    sc = _scale(g, I)
    w = g.math('MAXIMUM', g.mul(p[0], sc), 1.0)
    si, sj = g.math('FLOOR', g.div(px, w)), g.math('FLOOR', g.div(py, w))
    cx, cy = g.math('FLOORED_MODULO', si, 2.0), g.math('FLOORED_MODULO', sj, 2.0)
    pic = _at(g, I, g.mul(g.add(si, 0.5), w), g.mul(g.add(sj, 0.5), w))
    r_, gg_, b_, al = g.rgba(pic)
    mr = g.mul(g.sub(1.0, cx), cy)                       # (red at the top left of each 2 x 2, blue at the bottom right)
    mb = g.mul(cx, g.sub(1.0, cy))
    mg = g.sub(g.sub(1.0, mr), mb)
    raw = g.vec(g.mul(g.mul(r_, mr), RB_GAIN), g.mul(g.mul(gg_, mg), G_GAIN), g.mul(g.mul(b_, mb), RB_GAIN))
    rawi = _image(g, raw, al)
    dr_, dg_, db_, _a = g.rgba(_blur(g, rawi, g.mul(w, 2.0), g.mul(w, 2.0)))
    dem = g.vec(g.mul(dr_, 4.0 / RB_GAIN), g.mul(dg_, 2.0 / G_GAIN), g.mul(db_, 4.0 / RB_GAIN))
    out = _vec_mix(g, raw, dem, p[1])
    _sec, fr = g.time()
    n = g.sub(g.white_noise(g.vec(si, sj, fr)), 0.5)
    d, _a2 = _to_seen(g, pic)
    dark = g.sub(1.0, g.clamp01(g.mul(_luma(g, d), 2.5)))
    nz = g.mul(g.mul(n, g.mul(p[2], 0.05)), dark)
    out = g.vmath('MAXIMUM', g.vmath('ADD', out, g.vec(g.mul(nz, mr), g.mul(nz, mg), g.mul(nz, mb))), (0.0, 0.0, 0.0))
    return _done(g, I, _image(g, out, al), A)


def _lidar(g, I, A, p):
    """Scan lines Rows px apart, a point every Rows px along them (each line a little out of step); each point the
    picture at it as you see it, its brightness the depth: a point Dots x (0.45 + 0.55 depth) of the spacing across
    where there is anything (brighter than 0.04), coloured far (dark) blue - cyan - green - yellow - red near (bright),
    a soft glow round it; over an Amount of 1 a sweep running down the frame (at the top as the hit lands, down as it
    fades) Sweep x brightening the points it passes and a thin line of its own."""
    px, py = _centres(g, I)
    u, v = g.uv(I)
    sc = _scale(g, I)
    a = g.math('MAXIMUM', A, 0.0)
    sp = g.math('MAXIMUM', g.mul(p[0], sc), 3.0)
    j = g.math('FLOOR', g.div(py, sp))
    off = g.mul(g.white_noise(g.vec(j, 3.3, 0.0)), sp)
    i = g.math('FLOOR', g.div(g.add(px, off), sp))
    mx, my = g.sub(g.mul(g.add(i, 0.5), sp), off), g.mul(g.add(j, 0.5), sp)
    d, al = _to_seen(g, _at(g, I, mx, my))
    L = g.clamp01(g.mul(_luma(g, d), 1.25))
    dist = g.math('SQRT', g.add(g.mul(g.sub(px, mx), g.sub(px, mx)), g.mul(g.sub(py, my), g.sub(py, my))))
    rad = g.mul(g.mul(g.mul(p[1], 0.5), sp), g.add(0.45, g.mul(L, 0.55)))
    dot = g.add(g.map_range(dist, rad, g.mul(rad, 0.6)), g.mul(g.map_range(dist, g.mul(rad, 2.5), rad), 0.18))
    there = g.map_range(L, 0.04, 0.1)
    stops = ((0.0, (0.05, 0.12, 0.85)), (0.3, (0.0, 0.75, 0.95)), (0.55, (0.1, 0.95, 0.35)),
             (0.78, (0.98, 0.9, 0.1)), (1.0, (1.0, 0.18, 0.08)))
    col = g.vec(*stops[0][1])
    for k in range(1, len(stops)):
        t0, t1 = stops[k - 1][0], stops[k][0]
        col = _vec_mix(g, col, g.vec(*stops[k][1]), g.map_range(L, t0, t1))
    pos = g.clamp01(g.sub(a, 1.0))                           # (1 as the hit lands: the top; 0 as it fades: the bottom)
    near = g.math('EXPONENT', g.div(g.math('ABSOLUTE', g.sub(v, pos)), -0.035))
    swept = g.mul(g.mul(p[2], near), g.math('GREATER_THAN', a, 1.0))
    bright = g.mul(g.mul(dot, there), g.add(g.add(0.8, g.mul(L, 0.7)), g.mul(swept, 1.5)))
    line = g.mul(g.mul(swept, g.math('EXPONENT', g.div(g.math('ABSOLUTE', g.sub(v, pos)), -0.0025))), 0.6)
    out = g.vmath('ADD', g.vmath('SCALE', col, scale=bright), g.vec(g.mul(line, 0.3), g.mul(line, 1.0),
                                                                    g.mul(line, 0.8)))
    return _done(g, I, _image(g, _from_seen(g, out), al), g.math('MINIMUM', g.mul(a, 4.0), 1.0))


def _scanner(g, I, A, p):
    """The scan bar at height pos (the Amount over 1: at the top as the hit lands, down as it fades; with none, where
    it stopped, near the bottom): the rows under it (below the bar, as far as Drag x 0.35 of the frame) each the row at
    the bar's edge stretched down to it - streaks - and fading back to the picture; the colours out of register there
    (red Shift px left, blue right); the bar a soft line of cold light x Light."""
    u, v = g.uv(I)
    _asp, rx, _ry = g.aspect(I)
    sc = _scale(g, I)
    a = g.math('MAXIMUM', A, 0.0)
    pos = g.add(0.12, g.mul(g.clamp01(g.sub(a, 1.0)), 0.8))
    dl = g.math('MAXIMUM', g.mul(p[0], 0.35), 0.001)
    below = g.sub(pos, v)                                  # (> 0 under the bar)
    inb = g.mul(g.math('GREATER_THAN', below, 0.0), g.map_range(below, dl, g.mul(dl, 0.6)))
    vs = g.add(v, g.mul(below, g.mul(inb, 0.92)))          # (drawn toward the bar's edge)
    sh = g.div(g.mul(g.mul(p[2], sc), inb), rx)
    r_ = g.rgba(g.sample(I, g.sub(u, sh), vs))[0]
    gg_ = g.rgba(g.sample(I, u, vs))[1]
    b_ = g.rgba(g.sample(I, g.add(u, sh), vs))[2]
    _r, _g, _b, al = g.rgba(I)
    d, _a = _to_seen(g, g.comb(r_, gg_, b_, al))
    bar = g.mul(g.mul(p[1], g.math('EXPONENT', g.div(g.math('ABSOLUTE', g.sub(v, pos)), -0.004))), 0.9)
    glow = g.mul(g.mul(p[1], g.math('EXPONENT', g.div(g.math('ABSOLUTE', g.sub(v, pos)), -0.03))), 0.12)
    out = g.vmath('ADD', d, g.vec(g.mul(g.add(bar, glow), 0.75), g.mul(g.add(bar, glow), 0.95), g.add(bar, glow)))
    return _done(g, I, _image(g, _from_seen(g, out), al), g.math('MINIMUM', g.mul(a, 4.0), 1.0))


def _hologram(g, I, A, p, C):
    """Bands 40 px high torn sideways by chance on the hits (Tear x the Amount over 1 x 0.04 of the frame, new every two
    frames); the picture as you see it, its brightness (x 1.25, its edges brighter) in the Color, the red taken 3 px
    to one side and the blue to the other (its colours split); scan lines Lines px rolling up (the dark ones 0.55),
    a flicker (Flicker) each frame and a slow shimmer; a glow of itself added."""
    u, v = g.uv(I)
    _px, py = _centres(g, I)
    _asp, rx, _ry = g.aspect(I)
    sc = _scale(g, I)
    a = g.math('MAXIMUM', A, 0.0)
    sec, fr = g.time()
    band = g.math('FLOOR', g.div(py, g.mul(40.0, sc)))
    seed = g.math('FLOOR', g.div(fr, 2.0))
    hit = g.math('LESS_THAN', g.white_noise(g.vec(band, seed, 1.7)), 0.18)
    tear = g.mul(g.mul(g.mul(p[2], g.clamp01(g.sub(a, 1.0))), hit), g.mul(g.sub(g.white_noise(g.vec(band, seed,
                                                                                                    4.1)), 0.5), 0.08))
    us = g.add(u, tear)
    sp = g.div(g.mul(3.0, sc), rx)
    dm, al = _to_seen(g, g.sample(I, us, v))
    dl, _a1 = _to_seen(g, g.sample(I, g.add(us, sp), v))
    dr, _a2 = _to_seen(g, g.sample(I, g.sub(us, sp), v))
    Lm, Ll, Lr = _luma(g, dm), _luma(g, dl), _luma(g, dr)
    cr, cg_, cb = g.xyz(g.vmath('MINIMUM', C, (0.95, 0.95, 0.95)))
    k = 1.25
    out = g.vec(g.mul(g.mul(Ll, cr), k), g.mul(g.mul(Lm, cg_), k), g.mul(g.mul(Lr, cb), k))
    lines = g.add(0.55, g.mul(0.45, g.math('GREATER_THAN', g.math('SINE', g.mul(g.add(g.div(py, g.mul(
        g.math('MAXIMUM', p[0], 1.0), sc)), g.mul(sec, 6.0)), TAU * 0.5)), 0.0)))
    flick = g.sub(1.0, g.mul(g.mul(p[1], 0.35), g.white_noise(g.vec(fr, 9.1, 2.2))))
    shim = g.add(0.92, g.mul(0.08, g.math('SINE', g.add(g.mul(v, 40.0), g.mul(sec, 9.0)))))
    out = g.vmath('SCALE', out, scale=g.mul(g.mul(lines, flick), shim))
    oi = _image(g, _from_seen(g, out), al)
    glow = _blur(g, oi, g.mul(9.0, sc), g.mul(9.0, sc))
    res = g.mix(oi, glow, 0.45, 'ADD')
    return _done(g, I, res, g.math('MINIMUM', g.mul(a, 4.0), 1.0))


def _packet_loss(g, I, A, p):
    """Blocks Blocks px, a new loss every three frames: a row of blocks loses a packet by chance (Loss x the Amount x
    0.5), from a block along it by chance to the row's end - and on into the next row half the time - each lost block
    the row of pixels just above it stretched down (the decoder copying what it last had) or, by Grey, flat grey-green;
    a lost block's edge a little brighter, as the decoder's blocks show."""
    px, py = _centres(g, I)
    rx, _ry = g.res(I)
    sc = _scale(g, I)
    a = g.math('MAXIMUM', A, 0.0)
    blk = g.math('MAXIMUM', g.mul(p[0], sc), 4.0)
    bi, bj = g.math('FLOOR', g.div(px, blk)), g.math('FLOOR', g.div(py, blk))
    _sec, fr = g.time()
    seed = g.math('FLOOR', g.div(fr, 3.0))
    share = g.mul(g.mul(p[1], a), 0.5)
    lost_row = g.math('LESS_THAN', g.white_noise(g.vec(bj, seed, 0.7)), share)
    ncol = g.div(rx, blk)
    start = g.mul(g.white_noise(g.vec(bj, seed, 5.3)), ncol)
    here = g.mul(lost_row, g.math('GREATER_THAN', bi, start))
    # (the row above this one lost to its end and running on: from its start, all of this row)
    up_lost = g.math('LESS_THAN', g.white_noise(g.vec(g.add(bj, 1.0), seed, 0.7)), share)
    runs = g.math('LESS_THAN', g.white_noise(g.vec(g.add(bj, 1.0), seed, 8.9)), 0.5)
    lost = g.clamp01(g.add(here, g.mul(up_lost, runs)))
    top = g.mul(g.add(bj, 1.0), blk)
    smear = _at(g, I, px, g.add(top, 0.5))
    d, al = _to_seen(g, smear)
    d = _vec_mix(g, d, g.vec(0.34, 0.47, 0.33), p[2])
    fy = g.math('FRACT', g.div(py, blk))
    fx = g.math('FRACT', g.div(px, blk))
    edge = g.mul(g.math('LESS_THAN', g.math('MINIMUM', g.math('MINIMUM', fx, g.sub(1.0, fx)),
                                            g.math('MINIMUM', fy, g.sub(1.0, fy))), g.div(1.0, blk)), 0.06)
    d = g.vmath('ADD', d, g.vec(edge, edge, edge))
    out = g.mix(I, _image(g, _from_seen(g, d), al), lost)
    return g.keep_alpha(out, I)


vfx.BUILD.update({'ascii': _ascii, 'anaglyph': _anaglyph, 'interlace': _interlace, 'rolling_shutter': _rolling_shutter,
                  'bayer': _bayer, 'lidar': _lidar, 'scanner': _scanner, 'hologram': _hologram,
                  'packet_loss': _packet_loss})
