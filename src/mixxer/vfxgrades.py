"""v47 (round 19: "can u also create a new series of 'color corrections' that range from vhs filters to oil paint to
basic color corrections dither etc"): ten Visual FX that grade the whole picture, for the Color Corrections chains
(vfxpresets.CC_ORDER). Like every Visual FX they are compositor groups after Mixxer's grade, their Amount the music
(base + depth x channel): at 0 the picture as it was, at 1 the look as set, over 1 pushed further on the hits.

They work on the picture as you see it where a look is about how it looks (the tape's colour bleed, a gradient map, a
palette, paper): Mixxer's AgX view shows a linear value v at about v / (v + SEEN) of white (vfx.SEEN), so such
effects go to those 0..1 values, do their work there and come back (v = SEEN d / (1 - d)).

  grade         Color Grade     contrast round middle grey, saturation, warmth, a tint (Color)
  split_tone    Split Tone      the shadows toward the Color, the highlights toward its opposite, a matte fade
  gradient_map  Gradient Map    the brightness through a film's or a sensor's colours: sepia, cyanotype, thermal,
                                night vision, silver, a duotone through the Color, gold
  channel_mix   Channel Swap    infrared film (the greens red), two channels swapped
  vhs           VHS             a tape's colour smeared and shifted right, soft luma, tracking jitter and a tear band
                                rolling up, head-switching noise at the bottom, tape noise streaks
  film          Film            grain, dust, scratches, flicker and gate weave, red halation round the lights
  palette       Palette Dither  the picture in a few fixed colours with a 4x4 Bayer dither: one-bit, ink on paper,
                                handheld greens, amber, the two CGA palettes
  oil           Oil Paint       brush strokes along the picture's edges (anisotropic Kuwahara), lit as thick paint,
                                on canvas
  watercolor    Watercolor      washes of colour on paper: simplified, pale, darker where pigment pools at their
                                edges, granulating, the wet edges wobbling
  pencil        Pencil Sketch   graphite lines where the picture changes, hatching in the darks, on paper
"""
import math

from . import vfx
from .engine.fxdefs import E, F

SEEN = vfx.SEEN
CAT = 'Paint'
if CAT not in vfx.CATS:
    vfx.CATS.append(CAT)

GM_MAPS = (
    ('SEPIA', 'Sepia', ((0.0, (0.07, 0.045, 0.03)), (0.4, (0.38, 0.25, 0.15)), (0.75, (0.75, 0.62, 0.45)),
                        (1.0, (0.97, 0.93, 0.84)))),
    ('CYANO', 'Cyanotype', ((0.0, (0.02, 0.06, 0.2)), (0.45, (0.07, 0.3, 0.6)), (0.8, (0.55, 0.75, 0.9)),
                            (1.0, (0.92, 0.96, 0.98)))),
    ('THERMAL', 'Thermal', ((0.0, (0.0, 0.0, 0.04)), (0.2, (0.2, 0.0, 0.45)), (0.42, (0.75, 0.05, 0.4)),
                            (0.62, (1.0, 0.35, 0.05)), (0.82, (1.0, 0.8, 0.1)), (1.0, (1.0, 1.0, 0.9)))),
    ('NIGHT', 'Night vision', ((0.0, (0.0, 0.025, 0.005)), (0.5, (0.1, 0.55, 0.15)), (0.85, (0.55, 0.95, 0.5)),
                               (1.0, (0.9, 1.0, 0.85)))),
    ('SILVER', 'Silver', ((0.0, (0.015, 0.015, 0.02)), (0.5, (0.42, 0.43, 0.46)), (1.0, (0.95, 0.96, 0.98)))),
    ('DUO', 'Duotone through the Color', None),
    ('GOLD', 'Gold', ((0.0, (0.03, 0.02, 0.0)), (0.5, (0.6, 0.4, 0.1)), (1.0, (1.0, 0.92, 0.7)))),
)
PALETTES = (
    ('ONEBIT', 'Black and white', ('#000000', '#ffffff')),
    ('PAPER', 'Ink on paper', ('#1d1b22', '#efe6cf')),
    ('GREENS', 'Handheld greens', ('#081820', '#346856', '#88c070', '#e0f8d0')),
    ('AMBER', 'Amber screen', ('#120700', '#5a2a00', '#c26a00', '#ffb84a')),
    ('CGA', 'Cyan, magenta and white', ('#000000', '#55ffff', '#ff55ff', '#ffffff')),
    ('CGA2', 'Green, red and yellow', ('#000000', '#55ff55', '#ff5555', '#ffff55')),
)
N_LUMA_PALETTES = 4             # (the first four go by brightness; the CGA ones by the nearest colour)

vfx.vfx('grade', 'Color Grade', 'Color',
        [F('p1', 'Contrast', 1.15, 0.0, 3.0, 'x', desc='Round middle grey: 1 as it is, more harder, less flatter'),
         F('p2', 'Saturation', 1.1, 0.0, 3.0, 'x', desc='1 as it is, 0 grey'),
         F('p3', 'Warmth', 0.2, -1.0, 1.0, desc='Toward amber (more) or blue (less), as a white balance would')],
        'v47: a colour grade - contrast round middle grey, saturation, warmth and a tint; the Amount how much of it '
        '(over 1, more on the hits)', color=(1.0, 1.0, 1.0), base=1.0, depth=0.0,
        color_desc='A tint over the whole picture (white: none)')
vfx.vfx('split_tone', 'Split Tone', 'Color',
        [F('p1', 'Balance', 0.5, 0.0, 1.0, '%', desc='Where the shadows end and the highlights begin, as you see '
                                                     'them'),
         F('p2', 'Strength', 0.5, 0.0, 1.0, '%'),
         F('p3', 'Fade', 0.0, 0.0, 1.0, '%', desc='The blacks lifted to a matte grey, as faded film')],
        'v47: the shadows toward the colour and the highlights toward its opposite (teal: teal and orange), a matte '
        'fade', color=(0.0, 0.55, 0.62), base=1.0, depth=0.0, color_desc='The shadows\' colour (the highlights get its '
                                                                          'opposite)')
vfx.vfx('gradient_map', 'Gradient Map', 'Color',
        [E('p1', 'Map', 'SEPIA', [(k, lab) for k, lab, _s in GM_MAPS],
           desc='The colours the brightness runs through, dark to light'),
         F('p2', 'Contrast', 1.0, 0.2, 3.0, 'x'),
         F('p3', 'Brightness', 0.0, -1.0, 1.0)],
        'v47: the picture\'s brightness through a film\'s or a sensor\'s colours - sepia, cyanotype, thermal, night '
        'vision, silver, gold or a duotone through the colour', color=(0.85, 0.2, 0.55), base=1.0, depth=0.0,
        color_desc='The Duotone\'s colour, between its dark and its light')
vfx.vfx('channel_mix', 'Channel Swap', 'Color',
        [E('p1', 'Swap', 'INFRARED', [('INFRARED', 'Infrared film (the greens red)'), ('RB', 'Red and blue'),
                                      ('GB', 'Green and blue'), ('ROLL', 'Red to green to blue'),
                                      ('TWOSTRIP', 'Two-strip film (red-orange and blue-green)')])],
        'v47: the colour channels swapped - infrared film\'s foliage red and sky deep blue, or a straight swap (v48: '
        'or early two-strip colour film\'s two dyes)', base=1.0, depth=0.0)
vfx.vfx('vhs', 'VHS', 'Retro',
        [F('p1', 'Bleed', 0.6, 0.0, 1.0, '%', desc='How far the colour smears and slips right of the picture'),
         F('p2', 'Tracking', 0.5, 0.0, 1.0, '%', desc='The lines jittering and a tear band rolling up the frame - '
                                                      'more on the hits'),
         F('p3', 'Noise', 0.4, 0.0, 1.0, '%', desc='Tape noise: streaks, grain and the head-switching band at the '
                                                   'bottom')],
        'v47: a VHS tape - its colour smeared and shifted right, soft luma, the lines jittering, a tear band rolling up, '
        'head-switching noise at the bottom and streaks of tape noise; the hits push the tracking (sizes are for '
        '1080p)', base=0.5, depth=0.5, ch='snare')
vfx.vfx('film', 'Film', 'Retro',
        [F('p1', 'Grain', 0.4, 0.0, 1.0, '%', desc='Film grain, a new pattern every frame, strongest in the mids'),
         F('p2', 'Damage', 0.3, 0.0, 1.0, '%', desc='Dust, scratches, flicker and the frame weaving in the gate - '
                                                    'more on the hits'),
         F('p3', 'Halation', 0.3, 0.0, 1.0, '%', desc='The red glow film gets round bright lights')],
        'v47: projected film - grain, dust and scratches, the exposure flickering and the frame weaving, red halation '
        'round the lights; the hits jolt it (sizes are for 1080p)', base=0.6, depth=0.5, ch='kick')
vfx.vfx('palette', 'Palette Dither', 'Retro',
        [E('p1', 'Palette', 'ONEBIT', [(k, lab) for k, lab, _c in PALETTES],
           desc='The colours there are: black and white, ink on paper, a handheld\'s four greens, amber, or the two '
                'CGA palettes'),
         F('p2', 'Pixel', 3, 1, 16, 'px', desc='How big a pixel is (at 1080p); the hits make them bigger'),
         F('p3', 'Dither', 1.0, 0.0, 1.0, '%', desc='How much the 4x4 Bayer pattern blends between the colours '
                                                    '(0: the nearest colour, flat)')],
        'v47: the picture in a few fixed colours with a 4x4 Bayer dither between them - one-bit, ink on paper, the '
        'handheld\'s greens, amber, CGA (sizes are for 1080p)', base=1.0, depth=0.3, ch='kick')
vfx.vfx('oil', 'Oil Paint', CAT,
        [F('p1', 'Brush', 12, 2, 60, 'px', desc='How big the strokes are at full amount (at 1080p)'),
         F('p2', 'Impasto', 0.6, 0.0, 1.0, '%', desc='How thick the paint stands, lit from the top left'),
         F('p3', 'Canvas', 0.35, 0.0, 1.0, '%', desc='The canvas weave showing through')],
        'v47: oil paint - brush strokes along the picture\'s edges (an anisotropic Kuwahara), lit as thick paint, on '
        'canvas; the strokes grow with the music (sizes are for 1080p)', base=0.8, depth=0.4, ch='bass')
vfx.vfx('watercolor', 'Watercolor', CAT,
        [F('p1', 'Wash', 0.6, 0.0, 1.0, '%', desc='How much the picture is simplified into washes'),
         F('p2', 'Edges', 0.6, 0.0, 1.0, '%', desc='The pigment darkening where it pools at a wash\'s edge'),
         F('p3', 'Paper', 0.5, 0.0, 1.0, '%', desc='The paper\'s grain, and the pigment granulating in it')],
        'v47: watercolour on paper - the picture in pale washes, darker where the pigment pools at their edges, '
        'granulating in the paper, the wet edges wobbling', base=1.0, depth=0.0)
vfx.vfx('pencil', 'Pencil Sketch', CAT,
        [F('p1', 'Lines', 0.7, 0.0, 1.0, '%', desc='How dark the lines are where the picture changes'),
         F('p2', 'Shading', 0.6, 0.0, 1.0, '%', desc='Hatching in the dark parts, crossed in the darkest'),
         F('p3', 'Paper', 0.6, 0.0, 1.0, '%', desc='The paper\'s tone and grain')],
        'v47: a pencil sketch - graphite lines where the picture changes, hatching in the darks, on paper',
        base=1.0, depth=0.0)
NEW = ['grade', 'split_tone', 'gradient_map', 'channel_mix', 'vhs', 'film', 'palette', 'oil', 'watercolor', 'pencil']
for _k in NEW:
    if _k not in vfx.ORDER:
        vfx.ORDER.append(_k)


# ====================================================================================== shared
def _to_seen(g, I):
    """The picture's straight colour as you see it (0..1 a channel) and its alpha."""
    r, gg, b, a = g.rgba(I)
    col = g.vmath('MAXIMUM', g.vec(r, gg, b), (0.0, 0.0, 0.0))
    return g.vmath('DIVIDE', col, g.vmath('ADD', col, (SEEN, SEEN, SEEN))), a


def _from_seen(g, d, top=0.95):
    """Back to linear from seen values (capped at `top`: a seen 1 is no linear value)."""
    d = g.vmath('MINIMUM', g.vmath('MAXIMUM', d, (0.0, 0.0, 0.0)), (top, top, top))
    return g.vmath('DIVIDE', g.vmath('SCALE', d, scale=SEEN), g.vmath('SUBTRACT', (1.0, 1.0, 1.0), d))


def _luma(g, v):
    return g.vmath('DOT_PRODUCT', v, (0.2126, 0.7152, 0.0722))


def _sel(g, p, k):
    return g.math('LESS_THAN', g.math('ABSOLUTE', g.sub(p, float(k))), 0.5)


def _ramp(g, fac, stops, constant=False):
    n = g.N.new('ShaderNodeValToRGB')
    cr = n.color_ramp
    if constant:
        cr.interpolation = 'CONSTANT'
    while len(cr.elements) < len(stops):
        cr.elements.new(0.5)
    for el, (pos, col) in zip(cr.elements, stops):
        el.position = pos
        el.color = tuple(col) + (1.0,)
    g._set(n.inputs['Factor'], fac)
    return n.outputs['Color']


def _hex(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def _seen_hex(h, top=0.95):
    return tuple(min(c, top) for c in _hex(h))


def _bayer(g, px, py, blk):
    """The 4x4 Bayer threshold of the block a pixel is in, 1/32 ... 31/32 (as vfx's dithers)."""
    bx, by = g.math('FLOOR', g.div(px, blk)), g.math('FLOOR', g.div(py, blk))
    x0, y0 = g.math('FLOORED_MODULO', bx, 2.0), g.math('FLOORED_MODULO', by, 2.0)
    x1 = g.math('FLOORED_MODULO', g.math('FLOOR', g.mul(bx, 0.5)), 2.0)
    y1 = g.math('FLOORED_MODULO', g.math('FLOOR', g.mul(by, 0.5)), 2.0)
    fine = g.math('MULTIPLY_ADD', g.math('ABSOLUTE', g.sub(x0, y0)), 2.0, y0)
    coarse = g.math('MULTIPLY_ADD', g.math('ABSOLUTE', g.sub(x1, y1)), 2.0, y1)
    return g.math('MULTIPLY_ADD', g.math('MULTIPLY_ADD', fine, 4.0, coarse), 1.0 / 16.0, 1.0 / 32.0)


def _scale(g, I):
    """Pixels at 1080p to this picture's: its height over 1080."""
    _rx, ry = g.res(I)
    return g.div(ry, 1080.0)


def _image(g, v, a=1.0):
    x, y, z = g.xyz(v)
    return g.comb(x, y, z, a)


def _blur(g, img, sx, sy, kind='Gaussian'):
    n = g.node('CompositorNodeBlur', Image=img, Size=g.vec(sx, sy, 0.0))
    try:
        n.inputs['Type'].default_value = kind
    except Exception:
        pass
    return n.outputs['Image']


# ====================================================================================== the effects
def _grade(g, I, A, p, C):
    """Contrast round middle grey in log (0.18 (c / 0.18)^k), saturation about Rec. 709 luma, warmth as white-balance
    gains (red up, blue down), a tint from the Color over its own luma (white: none) - each 1 + (knob - 1) x Amount."""
    a = g.math('MAXIMUM', A, 0.0)
    kc = g.math('MULTIPLY_ADD', g.sub(p[0], 1.0), a, 1.0)
    ks = g.math('MAXIMUM', g.math('MULTIPLY_ADD', g.sub(p[1], 1.0), a, 1.0), 0.0)
    w = g.mul(p[2], a)
    r, gg, b, al = g.rgba(I)

    def con(c):
        return g.mul(g.math('POWER', g.div(g.math('MAXIMUM', c, 1e-6), 0.18), kc), 0.18)
    r, gg, b = con(r), con(gg), con(b)
    L = g.math('MULTIPLY_ADD', r, 0.2126, g.math('MULTIPLY_ADD', gg, 0.7152, g.mul(b, 0.0722)))

    def sat(c):
        return g.math('MAXIMUM', g.math('MULTIPLY_ADD', g.sub(c, L), ks, L), 0.0)
    r, gg, b = sat(r), sat(gg), sat(b)
    r = g.mul(r, g.math('MULTIPLY_ADD', w, 0.16, 1.0))
    gg = g.mul(gg, g.math('MULTIPLY_ADD', w, 0.04, 1.0))
    b = g.mul(b, g.math('MAXIMUM', g.math('MULTIPLY_ADD', w, -0.16, 1.0), 0.0))
    cl = g.math('MAXIMUM', _luma(g, C), 0.05)
    tint = g.vmath('SCALE', C, scale=g.div(1.0, cl))
    gain = g.vmath('ADD', (1.0, 1.0, 1.0), g.vmath('SCALE', g.vmath('SUBTRACT', tint, (1.0, 1.0, 1.0)),
                                                   scale=g.mul(g.math('MINIMUM', a, 2.0), 0.25)))
    out = g.vmath('MULTIPLY', g.vec(r, gg, b), gain)
    return g.keep_alpha(_image(g, out, al), I)


def _split_tone(g, I, A, p, C):
    """As you see it: the blacks lifted to a matte (Fade x 0.16); then the shadows (darker than Balance, a soft 0.3
    either side) shifted toward the Color's own hue and the highlights away from it (its opposite), x Strength x 0.45 -
    the shadows' shift easing in over the first 0.12 of the brightness, so a black stays black unless it is faded."""
    a = g.math('MAXIMUM', A, 0.0)
    d, al = _to_seen(g, I)
    f = g.mul(g.mul(p[2], g.math('MINIMUM', a, 1.5)), 0.16)
    d = g.vmath('ADD', g.vmath('SCALE', d, scale=g.sub(1.0, f)), g.vec(f, f, f))
    L = _luma(g, d)
    ws = g.sub(1.0, g.map_range(L, g.sub(p[0], 0.3), g.add(p[0], 0.3)))
    toe = g.clamp01(g.div(L, 0.12))
    hue = g.vmath('SUBTRACT', C, g.vec(*([_luma(g, C)] * 3)))
    amt = g.mul(g.mul(g.mul(p[1], a), 0.45), g.sub(g.mul(ws, toe), g.sub(1.0, ws)))
    d = g.vmath('ADD', d, g.vmath('SCALE', hue, scale=amt))
    return g.keep_alpha(_image(g, _from_seen(g, d), al), I)


def _gradient_map(g, I, A, p, C):
    """The brightness as you see it (with Contrast round 0.45 and Brightness) through the map's colours, as you see
    them, mixed in by the Amount."""
    d, al = _to_seen(g, I)
    L = g.clamp01(g.add(g.math('MULTIPLY_ADD', g.sub(_luma(g, d), 0.45), p[1], 0.45), g.mul(p[2], 0.5)))
    out = None
    for i, (_k, _lab, stops) in enumerate(GM_MAPS):
        if stops is None:                                  # (the duotone: dark navy, the Color, a pale highlight)
            cs = g.vmath('POWER', g.vmath('MAXIMUM', C, (0.0, 0.0, 0.0)), (1 / 2.2, 1 / 2.2, 1 / 2.2))
            lo_ = g.mix((0.03, 0.03, 0.1, 1.0), cs, g.math('MINIMUM', g.mul(L, 2.0), 1.0))
            col = g.mix(lo_, (0.98, 0.96, 0.95, 1.0), g.math('MAXIMUM', g.sub(g.mul(L, 2.0), 1.0), 0.0))
        else:
            col = _ramp(g, L, stops)
        out = col if out is None else g.mix(out, col, _sel(g, p[0], i))
    lin = _image(g, _from_seen(g, out), al)
    return g.keep_alpha(g.mix(I, lin, g.clamp01(A)), I)


def _channel_mix(g, I, A, p):
    """Infrared film (Aerochrome's look: r' = 0.1 r + 0.9 g, g' = 0.85 r + 0.1 g, b' = 0.05 r + 0.95 b - the
    foliage red), or two channels swapped, or rolled round, or (v48) two-strip film (the red kept, green and blue
    merged into one blue-green); mixed in by the Amount."""
    r, gg, b, al = g.rgba(I)
    v = g.vec(r, gg, b)
    mats = (((0.1, 0.9, 0.0), (0.85, 0.1, 0.0), (0.05, 0.0, 0.95)),
            ((0.0, 0.0, 1.0), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0)),
            ((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0)),
            ((0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)),
            ((0.95, 0.05, 0.0), (0.05, 0.55, 0.4), (0.0, 0.5, 0.5)))      # (v48: two-strip - red and blue-green)
    out = None
    for i, m in enumerate(mats):
        col = _image(g, g.vec(*[g.vmath('DOT_PRODUCT', v, row) for row in m]), al)
        out = col if out is None else g.mix(out, col, _sel(g, p[0], i))
    return g.keep_alpha(g.mix(I, out, g.clamp01(A)), I)


def _vhs(g, I, A, p):
    """A tape: lines jittering (3-pixel rows, a new offset each frame, x Tracking x the Amount), a tear band rolling up
    the frame and the bottom 2.5 % slipped (head switching); then as you see it in Y'CbCr (BT.601): the luma soft (1.6
    px), the colour smeared (6 + 18 x Bleed px) and slipped right (2 + 5 x Bleed px); streaks and grain of tape noise
    (x Noise). Sizes at 1080p."""
    k = _scale(g, I)
    rx, ry = g.res(I)
    u, v = g.uv(I)
    px, py = g.pixel(I)
    sec, fr = g.time()
    a = g.math('MAXIMUM', A, 0.0)
    trk = g.mul(p[1], g.add(a, 0.25))
    row = g.math('FLOOR', g.div(py, g.mul(k, 3.0)))
    jit = g.mul(g.mul(g.sub(g.white_noise(g.vec(row, fr, 1.7)), 0.5), g.mul(k, 6.0)), trk)
    band = g.math('FRACT', g.mul(sec, 0.09))
    near = g.math('MAXIMUM', g.sub(1.0, g.div(g.math('ABSOLUTE', g.sub(v, band)), 0.035)), 0.0)
    tear = g.mul(g.mul(near, g.sub(g.white_noise(g.vec(row, fr, 3.3)), 0.25)), g.mul(g.mul(k, 46.0), trk))
    head = g.math('LESS_THAN', v, 0.025)
    hs = g.mul(head, g.mul(g.add(14.0, g.mul(g.white_noise(g.vec(row, fr, 5.1)), 24.0)), k))
    dx = g.div(g.add(g.add(jit, tear), hs), rx)
    src = g.sample(I, g.add(u, dx), v)
    d, al = _to_seen(g, src)
    sep = g.node('CompositorNodeSeparateColor', Image=_image(g, d))
    sep.mode = 'YCC'
    sep.ycc_mode = 'ITUBT601'
    Y, Cb, Cr = sep.outputs['Red'], sep.outputs['Green'], sep.outputs['Blue']
    yb = g.rgba(_blur(g, g.comb(Y, Y, Y, 1.0), g.mul(k, 1.6), 0.0))[0]
    cimg = _blur(g, g.comb(Cb, Cr, 0.5, 1.0), g.mul(k, g.math('MULTIPLY_ADD', p[0], 18.0, 6.0)), g.mul(k, 1.2))
    sl = g.div(g.mul(k, g.math('MULTIPLY_ADD', p[0], 5.0, 2.0)), rx)
    cb, cr, _z, _a = g.rgba(g.sample(cimg, g.sub(u, sl), v))
    cn = g.mul(g.sub(g.white_noise(g.vec(g.math('FLOOR', g.div(px, g.mul(k, 4.0))), row, fr)), 0.5),
               g.mul(p[2], 0.05))
    comb = g.node('CompositorNodeCombineColor', Red=yb, Green=g.add(cb, cn), Blue=g.sub(cr, cn), Alpha=1.0)
    comb.mode = 'YCC'
    comb.ycc_mode = 'ITUBT601'
    r, gg, b, _a2 = g.rgba(comb.outputs['Image'])
    streak = g.math('GREATER_THAN', g.white_noise(g.vec(g.math('FLOOR', g.div(py, g.mul(k, 2.0))),
                                                        g.math('FLOOR', g.div(px, g.mul(k, 70.0))), fr)),
                    g.sub(1.0, g.mul(g.mul(p[2], 0.008), g.add(a, 0.5))))
    grain = g.mul(g.sub(g.white_noise(g.vec(px, py, fr)), 0.5), g.mul(p[2], 0.08))
    noise = g.add(g.add(g.mul(streak, g.mul(p[2], 0.45)), grain), g.mul(head, g.mul(p[2], 0.12)))
    out = g.vmath('ADD', g.vec(r, gg, b), g.vec(noise, noise, noise))
    return g.keep_alpha(_image(g, _from_seen(g, out, 0.97), al), I)


def _film(g, I, A, p):
    """Projected film: the frame weaving in the gate (up to 3 x 2 px x Damage, more on the hits), red halation from
    a bloom of the lights (x Halation), the exposure flickering frame to frame, then as you see it grain (two sizes, a
    new pattern every frame, strongest in the mids), round dust specks and hairline scratches (x Damage)."""
    k = _scale(g, I)
    rx, ry = g.res(I)
    u, v = g.uv(I)
    px, py = g.pixel(I)
    sec, fr = g.time()
    a = g.math('MAXIMUM', A, 0.0)
    dm = g.mul(p[1], g.add(a, 0.3))
    wx = g.mul(g.mul(g.sub(g.noise1d(g.mul(fr, 0.31)), 0.5), g.mul(k, 6.0)), dm)
    wy = g.mul(g.mul(g.sub(g.noise1d(g.add(g.mul(fr, 0.23), 11.0)), 0.5), g.mul(k, 4.0)), dm)
    img = g.sample(I, g.add(u, g.div(wx, rx)), g.add(v, g.div(wy, ry)))
    gl = g.node('CompositorNodeGlare', Image=img, Threshold=0.8, Strength=1.0, Size=0.7)
    for nm, val in (('Type', 'Bloom'), ('Quality', 'Medium')):
        try:
            gl.inputs[nm].default_value = val
        except Exception:
            pass
    hal = g.vmath('SCALE', g.vmath('MULTIPLY', gl.outputs['Glare'], (1.0, 0.3, 0.1)), scale=g.mul(p[2], 1.3))
    img = _image(g, g.vmath('ADD', img, hal), g.rgba(img)[3])
    fl = g.math('MULTIPLY_ADD', g.mul(g.sub(g.white_noise(g.vec(fr, 2.3, 0.7)), 0.5), 0.2), dm, 1.0)
    d, al = _to_seen(g, img)
    d = g.vmath('SCALE', d, scale=fl)
    c1, c2 = g.mul(k, 1.6), g.mul(k, 2.6)
    n1 = g.white_noise(g.vec(g.math('FLOOR', g.div(px, c1)), g.math('FLOOR', g.div(py, c1)), fr))
    n2 = g.white_noise(g.vec(g.math('FLOOR', g.div(px, c2)), g.math('FLOOR', g.div(py, c2)), g.add(fr, 0.5)))
    L = _luma(g, d)
    mid = g.math('MULTIPLY_ADD', g.mul(g.mul(L, g.sub(1.0, L)), 4.0), 0.65, 0.35)
    gr = g.mul(g.mul(g.sub(g.add(n1, n2), 1.0), g.mul(p[0], 0.1)), mid)
    vo = g.N.new('ShaderNodeTexVoronoi')
    vo.voronoi_dimensions = '3D'
    g._set(vo.inputs['Vector'], g.vec(g.div(px, g.mul(k, 9.0)), g.div(py, g.mul(k, 9.0)), g.mul(fr, 17.3)))
    vo.inputs['Scale'].default_value = 1.0
    speck = g.mul(g.math('LESS_THAN', vo.outputs['Distance'], 0.16),
                  g.math('GREATER_THAN', g.rgba(vo.outputs['Color'])[0], g.sub(1.0, g.mul(dm, 0.02))))
    col = g.math('FLOOR', g.div(px, g.mul(k, 2.0)))
    scr = g.math('GREATER_THAN', g.white_noise(g.vec(col, g.math('FLOOR', g.mul(fr, 0.5)), 5.5)),
                 g.sub(1.0, g.mul(dm, 0.003)))
    lift = g.sub(g.add(gr, g.mul(scr, 0.16)), g.mul(speck, 0.0))
    d = g.vmath('ADD', g.vmath('SCALE', d, scale=g.sub(1.0, g.mul(speck, 0.75))), g.vec(lift, lift, lift))
    return g.keep_alpha(_image(g, _from_seen(g, d), al), I)


def _palette(g, I, A, p):
    """Blocks of Pixel px (x the Amount over 1 on the hits), each its average; as you see it: the brightness to the
    palette's levels (the first four) or the colour to its nearest (the CGA ones), a 4x4 Bayer threshold (x Dither)
    between them; back to linear, mixed in by the Amount (up to 1)."""
    _rx, ry = g.res(I)
    blk = g.math('MAXIMUM', g.math('ROUND', g.mul(g.mul(p[1], g.math('MAXIMUM', A, 1.0)), g.div(ry, 1080.0))), 1.0)
    hb = g.mul(blk, 0.5)
    img = _blur(g, I, hb, hb, 'Flat')
    pix = g.node('CompositorNodePixelate', Color=img)
    g._set(pix.inputs['Size'], blk)
    img = pix.outputs['Color']
    d, al = _to_seen(g, img)
    px, py = g.pixel(img)
    th = g.math('MULTIPLY_ADD', g.sub(_bayer(g, px, py, blk), 0.5), p[2], 0.5)
    L = _luma(g, d)
    out = None
    for i, (_k, _lab, cols) in enumerate(PALETTES):
        n = len(cols)
        if i < N_LUMA_PALETTES:
            lv = g.math('MINIMUM', g.math('FLOOR', g.math('MULTIPLY_ADD', L, float(n - 1), th)), float(n - 1))
            col = _seen_hex(cols[0]) + (1.0,)
            for j, h in enumerate(cols[1:], 1):
                col = g.mix(col, _seen_hex(h) + (1.0,), g.math('GREATER_THAN', lv, j - 0.5))
        else:
            dd = g.vmath('ADD', d, g.vec(*([g.mul(g.sub(th, 0.5), 0.6)] * 3)))
            best, col = None, None
            for h in cols:
                c = _seen_hex(h)
                dist = g.vmath('DISTANCE', dd, c)
                if best is None:
                    best, col = dist, c + (1.0,)
                else:
                    closer = g.math('LESS_THAN', dist, best)
                    col = g.mix(col, c + (1.0,), closer)
                    best = g.math('MINIMUM', dist, best)
        out = col if out is None else g.mix(out, col, _sel(g, p[0], i))
    lin = _image(g, _from_seen(g, out, 0.95), al)
    return g.keep_alpha(g.mix(I, lin, g.clamp01(A)), I)


def _oil(g, I, A, p):
    """Brush strokes: an anisotropic Kuwahara Brush x Amount px (at 1080p) across; lit as thick paint - the strokes'
    brightness (as you see it) a height, its slope lighting them from the top left (x Impasto), a bristle grain
    along x; the canvas weave under it (x Canvas)."""
    k = _scale(g, I)
    rx, ry = g.res(I)
    u, v = g.uv(I)
    px, py = g.pixel(I)
    size = g.math('MAXIMUM', g.mul(g.mul(p[0], g.math('MAXIMUM', A, 0.0)), k), 1.0)
    kw = g.node('CompositorNodeKuwahara', Image=I, Size=size, Sharpness=0.85, Eccentricity=1.2)
    try:
        kw.inputs['Type'].default_value = 'Anisotropic'
    except Exception:
        pass
    paint = kw.outputs['Image']
    d, al = _to_seen(g, paint)
    L = _luma(g, d)
    limg = g.comb(L, L, L, 1.0)
    ox, oy = g.div(g.mul(k, 1.5), rx), g.div(g.mul(k, 1.5), ry)

    def at(du, dv):
        return g.rgba(g.sample(limg, g.add(u, du), g.add(v, dv)))[0]
    gx = g.sub(at(ox, 0.0), at(g.mul(ox, -1.0), 0.0))
    gy = g.sub(at(0.0, oy), at(0.0, g.mul(oy, -1.0)))
    shade = g.mul(g.sub(gy, gx), g.mul(p[1], 3.2))
    bristle = g.mul(g.sub(g.noise3(g.vec(g.div(px, g.mul(k, 1.2)), g.div(py, g.mul(k, 14.0)), 0.0), 2.0, 0.5), 0.5),
                    g.mul(p[1], 0.12))
    weave = g.mul(g.math('SINE', g.div(g.mul(px, math.pi), g.mul(k, 2.2))),
                  g.math('SINE', g.div(g.mul(py, math.pi), g.mul(k, 2.2))))
    canvas = g.sub(1.0, g.mul(g.mul(p[2], 0.09), g.add(g.mul(weave, 0.5), 0.5)))
    m = g.math('MAXIMUM', g.mul(g.add(g.add(1.0, shade), bristle), canvas), 0.0)
    return g.keep_alpha(_image(g, g.vmath('SCALE', paint, scale=m), al), I)


def _watercolor(g, I, A, p):
    """Washes: the picture wobbled a little (its wet edges), simplified (a classic Kuwahara, 2 + 8 x Wash px), as you
    see it paler (1 - 0.92 (1 - d)), darkened where its washes' edges are (against a 3-pixel blur, x Edges), the
    wash laid unevenly (blotches, x Wash), the pigment granulating and the paper's fibres (x Paper) on a warm paper;
    mixed in by the Amount."""
    k = _scale(g, I)
    rx, ry = g.res(I)
    u, v = g.uv(I)
    px, py = g.pixel(I)
    wx = g.mul(g.sub(g.noise3(g.vec(g.div(px, g.mul(k, 40.0)), g.div(py, g.mul(k, 40.0)), 3.1), 2.0, 0.5), 0.5),
               g.mul(k, 6.0))
    wy = g.mul(g.sub(g.noise3(g.vec(g.div(px, g.mul(k, 40.0)), g.div(py, g.mul(k, 40.0)), 9.7), 2.0, 0.5), 0.5),
               g.mul(k, 6.0))
    img = g.sample(I, g.add(u, g.div(wx, rx)), g.add(v, g.div(wy, ry)))
    kw = g.node('CompositorNodeKuwahara', Image=img, Size=g.math('MAXIMUM', g.mul(k, g.math('MULTIPLY_ADD', p[0], 8.0,
                                                                                          2.0)), 1.0))
    try:
        kw.inputs['Type'].default_value = 'Classic'
    except Exception:
        pass
    d, al = _to_seen(g, kw.outputs['Image'])
    d = g.vmath('SUBTRACT', (1.0, 1.0, 1.0), g.vmath('SCALE', g.vmath('SUBTRACT', (1.0, 1.0, 1.0), d), scale=0.92))
    L = _luma(g, d)
    bl = g.rgba(_blur(g, g.comb(L, L, L, 1.0), g.mul(k, 3.0), g.mul(k, 3.0)))[0]
    edge = g.math('MINIMUM', g.mul(g.math('ABSOLUTE', g.sub(L, bl)), g.mul(p[1], 8.0)), 0.7)
    # (the wash laid unevenly - blotches 90 px across - the pigment granulating, the paper's fibres)
    blot = g.mul(g.sub(g.noise3(g.vec(g.div(px, g.mul(k, 90.0)), g.div(py, g.mul(k, 90.0)), 1.3), 3.0, 0.55), 0.5),
                 g.mul(p[0], 0.45))
    gran = g.mul(g.sub(g.noise3(g.vec(g.div(px, g.mul(k, 6.0)), g.div(py, g.mul(k, 6.0)), 0.0), 4.0, 0.6), 0.5),
                 g.mul(p[2], 0.32))
    fibre = g.mul(g.sub(g.noise3(g.vec(g.div(px, g.mul(k, 2.2)), g.div(py, g.mul(k, 2.2)), 7.7), 2.0, 0.5), 0.5),
                  g.mul(p[2], 0.14))
    d = g.vmath('SCALE', d, scale=g.mul(g.mul(g.sub(1.0, edge), g.sub(1.0, gran)), g.sub(1.0, blot)))
    d = g.vmath('ADD', g.vmath('MULTIPLY', d, (0.965, 0.95, 0.915)), g.vec(fibre, fibre, fibre))
    lin = _image(g, _from_seen(g, d, 0.95), al)
    return g.keep_alpha(g.mix(I, lin, g.clamp01(A)), I)


def _pencil(g, I, A, p):
    """Graphite: the brightness as you see it, colour-dodged by its inverse blurred 6 px (the classic sketch: white
    where it is even, lines where it changes) to the power 1 + 3 x Lines; hatching at 45 degrees in the darks and
    crossed in the darkest (x Shading); graphite on a warm paper with its grain (x Paper); mixed in by the Amount."""
    k = _scale(g, I)
    px, py = g.pixel(I)
    d, al = _to_seen(g, I)
    L = _luma(g, d)
    ib = g.rgba(_blur(g, g.comb(g.sub(1.0, L), 0.0, 0.0, 1.0), g.mul(k, 6.0), g.mul(k, 6.0)))[0]
    dodge = g.clamp01(g.div(L, g.math('MAXIMUM', g.sub(1.0, ib), 0.02)))
    s = g.math('POWER', dodge, g.math('MULTIPLY_ADD', p[0], 3.0, 1.0))
    per = g.mul(k, 7.0)
    h1 = g.math('GREATER_THAN', g.math('SINE', g.div(g.mul(g.add(px, py), 2.0 * math.pi), per)), 0.25)
    h2 = g.math('GREATER_THAN', g.math('SINE', g.div(g.mul(g.sub(px, py), 2.0 * math.pi), per)), 0.25)
    dark = g.clamp01(g.div(g.sub(0.55, L), 0.55))
    darker = g.clamp01(g.div(g.sub(dark, 0.45), 0.55))
    hatch = g.sub(1.0, g.mul(p[1], g.add(g.mul(g.mul(dark, h1), 0.55), g.mul(g.mul(darker, h2), 0.45))))
    s = g.mul(s, hatch)
    grain = g.mul(g.sub(g.white_noise(g.vec(g.math('FLOOR', g.div(px, k)), g.math('FLOOR', g.div(py, k)), 0.0)), 0.5),
                  g.mul(p[2], 0.06))
    paper = g.vec(g.add(g.sub(0.95, g.mul(p[2], 0.03)), grain), g.add(g.sub(0.93, g.mul(p[2], 0.05)), grain),
                  g.add(g.sub(0.88, g.mul(p[2], 0.08)), grain))
    col = g.mix((0.15, 0.15, 0.18, 1.0), paper, s)
    lin = _image(g, _from_seen(g, col, 0.95), al)
    return g.keep_alpha(g.mix(I, lin, g.clamp01(A)), I)


vfx.BUILD.update({'grade': _grade, 'split_tone': _split_tone, 'gradient_map': _gradient_map,
                  'channel_mix': _channel_mix, 'vhs': _vhs, 'film': _film, 'palette': _palette, 'oil': _oil,
                  'watercolor': _watercolor, 'pencil': _pencil})
