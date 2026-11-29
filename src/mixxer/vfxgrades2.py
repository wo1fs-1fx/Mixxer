"""v48 (round 20: "can u continue building out new color correction type presets"): more Visual FX that grade the
whole picture, for the second batch of Color Corrections (vfxpresets.CC_ORDER) - kept to the kinds the Song Machines 4
page kept (the strong grades, false colour, paint, palettes) and a new Graphic kind. Like vfxgrades' they are
compositor groups after Mixxer's grade, their Amount the music (base + depth x channel): at 0 the picture as it was, at
1 the look as set, over 1 pushed further on the hits; and they work on the picture as you see it (vfx.SEEN) where the
look is about how it looks.

  tones          Color Tones     the brightness through a set of tones (neon noir, vaporwave, cross process, day for
                                 night, X-ray, blacklight, heatmap), the picture's own colour kept over them by Keep
  levels         Levels          exposure in stops, gamma, the blacks lifted, a colour filter (Color)
  selective      Color Keep      one hue kept (the Color's) and the rest drained toward grey
  light_leak     Light Leak      warm light leaking in from the frame's edges, drifting, flaring on the hits
  iridescent     Holo Foil       a holographic foil: the colour running through the rainbow with the brightness and
                                 across the frame, a sheen sweeping over it
  lines          Line Art        the picture's edges drawn as a blueprint (white on blue, on a grid), chalk on a
                                 blackboard, or neon lines in the Color on black
  stained_glass  Stained Glass   cells of glass, each the picture's colour at its middle, lit from behind, in lead
  tiles          Mosaic          square tiles in grout, each a flat colour with a bevel - or round LEDs on black
  engrave        Engraving       a banknote's engraved lines, thicker where it is dark, bending with the shapes,
                                 crossed in the darkest, in the Color's ink on paper
  cel            Cel Shade       flat bands of tone and bold outlines, the colour richer, as a cartoon's cels
  popart         Pop Art         a comic's print: cyan, magenta, yellow and black dots at their screen angles on white,
                                 black outlines
  dots           Pointillism     dabs of colour on paper, two layers of them, each the picture's colour at its middle,
                                 a little jittered
  palette16      Retro Palette   the picture in a home computer's colours, the nearest with a Bayer dither: a
                                 fantasy console's sixteen, an 8-bit home computer's sixteen (wide pixels), EGA,
                                 teletext's eight
"""
import math

from . import vfx
from .engine.fxdefs import E, F
from .vfxgrades import _bayer, _blur, _from_seen, _hex, _image, _luma, _ramp, _scale, _sel, _to_seen

SEEN = vfx.SEEN
CAT = 'Graphic'
if CAT not in vfx.CATS:
    vfx.CATS.append(CAT)

# (each set of tones: dark to light, as you see them)
TONES = (
    ('NEON', 'Neon noir: violet, magenta, cyan', ((0.0, '#05020c'), (0.32, '#3a0a5e'), (0.58, '#ff2a8c'),
                                                  (0.84, '#3ae0ff'), (1.0, '#eafcff'))),
    ('VAPOR', 'Vaporwave: indigo, purple, pink, aqua', ((0.0, '#0d0820'), (0.38, '#7b3fbf'), (0.64, '#ff71c6'),
                                                        (0.88, '#7ff0ff'), (1.0, '#fff4fb'))),
    ('CROSS', 'Cross process: blue-black, teal, lime, pale yellow', ((0.0, '#04121a'), (0.33, '#0f4a5a'),
                                                                     (0.64, '#a8c94a'), (0.9, '#fff2a0'),
                                                                     (1.0, '#fffbe8'))),
    ('NIGHT', 'Day for night: navy, steel blue, silver', ((0.0, '#010205'), (0.42, '#0a1a3a'), (0.78, '#4a6a9a'),
                                                          (1.0, '#c8d8f0'))),
    ('XRAY', 'X-ray: a radiograph\'s cold blue-greys to bone white', ((0.0, '#000206'), (0.22, '#08182c'),
                                                                     (0.5, '#3f6c98'), (0.78, '#b4d4f0'),
                                                                     (1.0, '#ffffff'))),
    ('UV', 'Blacklight: violet, ultraviolet, fluorescent green', ((0.0, '#000000'), (0.22, '#14002e'),
                                                                  (0.42, '#5a0ccc'), (0.6, '#c020ff'),
                                                                  (0.78, '#30ffb0'), (1.0, '#e8fff0'))),
    ('HEAT', 'Heatmap: blue, cyan, green, yellow, red', ((0.0, '#000000'), (0.15, '#18006a'), (0.32, '#0050ff'),
                                                         (0.48, '#00e0e0'), (0.62, '#30ff40'), (0.78, '#ffe000'),
                                                         (0.9, '#ff4000'), (1.0, '#ffffff'))),
)
PAL16 = (
    ('FANTASY', 'Fantasy console (16)', 1.0,
     ('#000000', '#1d2b53', '#7e2553', '#008751', '#ab5236', '#5f574f', '#c2c3c7', '#fff1e8', '#ff004d', '#ffa300',
      '#ffec27', '#00e436', '#29adff', '#83769c', '#ff77a8', '#ffccaa')),
    ('HOME', '8-bit home computer (16, wide pixels)', 2.0,
     ('#000000', '#ffffff', '#68372b', '#70a4b2', '#6f3d86', '#588d43', '#352879', '#b8c76f', '#6f4f25', '#433900',
      '#9a6759', '#444444', '#6c6c6c', '#9ad284', '#6c5eb5', '#959595')),
    ('EGA', 'EGA (16)', 1.0,
     ('#000000', '#0000aa', '#00aa00', '#00aaaa', '#aa0000', '#aa00aa', '#aa5500', '#aaaaaa', '#555555', '#5555ff',
      '#55ff55', '#55ffff', '#ff5555', '#ff55ff', '#ffff55', '#ffffff')),
    ('TELETEXT', 'Teletext (8)', 1.0,
     ('#000000', '#ff0000', '#00ff00', '#ffff00', '#0000ff', '#ff00ff', '#00ffff', '#ffffff')),
)

vfx.vfx('tones', 'Color Tones', 'Color',
        [E('p1', 'Tones', 'NEON', [(k, lab) for k, lab, _s in TONES],
           desc='The tones the brightness runs through, dark to light'),
         F('p2', 'Keep', 0.35, 0.0, 1.0, '%', desc='How much of the picture\'s own colour stays over the tones'),
         F('p3', 'Contrast', 1.0, 0.2, 3.0, 'x')],
        'v48: the picture\'s brightness through a set of tones - neon noir, vaporwave, cross process, day for night, '
        'X-ray, blacklight, a heatmap - its own colour kept over them', base=1.0, depth=0.0)
vfx.vfx('levels', 'Levels', 'Color',
        [F('p1', 'Exposure', 0.0, -6.0, 6.0, 'stops'),
         F('p2', 'Gamma', 1.0, 0.2, 3.0, 'x', desc='The mids as you see them: over 1 lighter, under darker'),
         F('p3', 'Lift', 0.0, 0.0, 0.5, '%', desc='The blacks lifted toward grey')],
        'v48: levels - exposure in stops, the mids\' gamma, the blacks lifted, a colour filter over it (white: none); '
        'the Amount how much of it (over 1, more on the hits)', color=(1.0, 1.0, 1.0), base=1.0, depth=0.0,
        color_desc='A colour filter over the picture (white: none)')
vfx.vfx('selective', 'Color Keep', 'Color',
        [F('p1', 'Range', 0.06, 0.005, 0.5, '%', desc='How far round the colour wheel from the Color is kept'),
         F('p2', 'Softness', 0.06, 0.0, 0.5, '%'),
         F('p3', 'Rest', 0.0, 0.0, 1.0, '%', desc='How much colour the rest keeps (0: grey)')],
        'v48: one colour kept - the Color\'s hue - and everything else drained to grey, as a film with one colour '
        'left in it', color=(1.0, 0.05, 0.05), base=1.0, depth=0.0, color_desc='The colour kept')
vfx.vfx('light_leak', 'Light Leak', 'Light',
        [F('p1', 'Strength', 0.6, 0.0, 3.0, 'x'),
         F('p2', 'Size', 0.5, 0.0, 1.0, '%', desc='How far in from the edges the light reaches'),
         F('p3', 'Drift', 0.3, 0.0, 2.0, 'x', desc='How fast the leaks drift')],
        'v48: light leaking into the film from the frame\'s edges, warm blooms drifting round it, flaring on the hits',
        color=(1.0, 0.45, 0.12), base=0.5, depth=0.6, ch='kick', color_desc='The leak\'s colour (redder at its '
                                                                            'fringe)')
vfx.vfx('iridescent', 'Holo Foil', 'Color',
        [F('p1', 'Shift', 0.6, 0.0, 2.0, 'x', desc='How far the colour runs through the rainbow with the brightness'),
         F('p2', 'Sheen', 0.5, 0.0, 2.0, 'x', desc='The bright sheen sweeping across it'),
         F('p3', 'Speed', 0.5, 0.0, 4.0, 'x')],
        'v48: a holographic foil - the colour running through the rainbow with the brightness and across the frame, a '
        'sheen sweeping over it', base=1.0, depth=0.0)
vfx.vfx('lines', 'Line Art', CAT,
        [E('p1', 'Style', 'BLUEPRINT', [('BLUEPRINT', 'Blueprint: white lines on blue, on a grid'),
                                        ('CHALK', 'Chalk on a blackboard'),
                                        ('NEON', 'Neon lines in the Color on black')]),
         F('p2', 'Lines', 0.6, 0.0, 1.0, '%', desc='How many of the picture\'s edges become lines'),
         F('p3', 'Fill', 0.3, 0.0, 1.0, '%', desc='How much of the picture\'s light fills between them')],
        'v48: the picture\'s edges drawn - a blueprint, chalk on a blackboard, or neon lines on black (sizes are for '
        '1080p)', color=(0.2, 0.9, 1.0), base=1.0, depth=0.0, color_desc='The neon lines\' colour')
vfx.vfx('stained_glass', 'Stained Glass', CAT,
        [F('p1', 'Cell', 30, 6, 200, 'px', desc='How big a piece of glass is (at 1080p)'),
         F('p2', 'Lead', 0.5, 0.0, 1.0, '%', desc='How wide the lead between them is'),
         F('p3', 'Glow', 0.6, 0.0, 2.0, 'x', desc='How richly the light comes through the glass')],
        'v48: stained glass - cells of glass, each the colour of the picture at its middle, lit from behind and '
        'rippled, in dark lead (sizes are for 1080p)', base=1.0, depth=0.0)
vfx.vfx('tiles', 'Mosaic', CAT,
        [E('p1', 'Style', 'MOSAIC', [('MOSAIC', 'Mosaic tiles in grout'), ('LED', 'Round LEDs on black')]),
         F('p2', 'Size', 16, 3, 120, 'px', desc='How big a tile is (at 1080p); the hits make them bigger'),
         F('p3', 'Gap', 0.4, 0.0, 1.0, '%', desc='The grout, or the black between the LEDs')],
        'v48: the picture as square tiles in grout, each a flat colour with a bevel catching the light - or as a wall '
        'of round LEDs (sizes are for 1080p)', base=1.0, depth=0.25, ch='kick')
vfx.vfx('engrave', 'Engraving', CAT,
        [F('p1', 'Lines', 9.0, 2.0, 40.0, 'px', desc='From one engraved line to the next (at 1080p)'),
         F('p2', 'Contrast', 1.2, 0.3, 3.0, 'x'),
         F('p3', 'Paper', 0.6, 0.0, 1.0, '%', desc='How warm and textured the paper is')],
        'v48: an engraving, as on a banknote - lines that thicken where the picture is dark and bend with its shapes, '
        'crossed in the darkest, in the Color\'s ink on paper (sizes are for 1080p)', color=(0.05, 0.13, 0.08),
        base=1.0, depth=0.0, color_desc='The ink')
vfx.vfx('cel', 'Cel Shade', CAT,
        [F('p1', 'Bands', 3, 2, 8, desc='How many flat bands of tone'),
         F('p2', 'Outline', 0.6, 0.0, 1.0, '%', desc='How bold the outlines are'),
         F('p3', 'Saturation', 1.35, 0.0, 3.0, 'x')],
        'v48: a cartoon\'s cels - the picture in a few flat bands of tone with bold outlines, the colour richer',
        base=1.0, depth=0.0)
vfx.vfx('popart', 'Pop Art', CAT,
        [F('p1', 'Dots', 9, 3, 60, 'px', desc='How far apart the dots are (at 1080p)'),
         F('p2', 'Outline', 0.6, 0.0, 1.0, '%'),
         F('p3', 'Saturation', 1.6, 0.0, 3.0, 'x')],
        'v48: a comic printed in dots - cyan, magenta, yellow and black screens at their angles on white, the dots '
        'growing with each ink, black outlines (sizes are for 1080p)', base=1.0, depth=0.0)
vfx.vfx('dots', 'Pointillism', 'Paint',
        [F('p1', 'Dot', 11, 3, 60, 'px', desc='How big a dab is (at 1080p)'),
         F('p2', 'Jitter', 0.4, 0.0, 1.0, '%', desc='How much each dab\'s colour wanders'),
         F('p3', 'Paper', 0.5, 0.0, 1.0, '%', desc='How much paper shows between them')],
        'v48: pointillism - the picture in dabs of colour on paper, two layers of them, each the colour of the '
        'picture at its middle, richer and a little jittered (sizes are for 1080p)', base=1.0, depth=0.0)
vfx.vfx('palette16', 'Retro Palette', 'Retro',
        [E('p1', 'Palette', 'FANTASY', [(k, lab) for k, lab, _a, _c in PAL16]),
         F('p2', 'Pixel', 3, 1, 24, 'px', desc='How big a pixel is (at 1080p); the hits make them bigger'),
         F('p3', 'Dither', 0.8, 0.0, 1.0, '%', desc='How much the 4x4 Bayer pattern mixes the colours')],
        'v48: the picture in a home computer\'s colours, each pixel the nearest of them with a Bayer dither between - '
        'a fantasy console\'s sixteen, an 8-bit home computer\'s sixteen with its wide pixels, EGA\'s, teletext\'s '
        'eight (sizes are for 1080p)', base=1.0, depth=0.3, ch='kick')
NEW = ['tones', 'levels', 'selective', 'light_leak', 'iridescent', 'lines', 'stained_glass', 'tiles', 'engrave',
       'cel', 'popart', 'dots', 'palette16']
for _k in NEW:
    if _k not in vfx.ORDER:
        vfx.ORDER.append(_k)


# ====================================================================================== shared
def _seen_col(h):
    return tuple(min(c, 0.95) for c in _hex(h))


def _sobel(g, img):
    """The edges of an image (the Sobel filter's strength, the mean of its channels)."""
    e = g.node('CompositorNodeFilter', Image=img)
    try:
        e.inputs['Type'].default_value = 'Sobel'
    except Exception:
        pass
    r, gg, b, _a = g.rgba(e.outputs['Image'])
    return g.mul(g.add(g.add(g.math('ABSOLUTE', r), g.math('ABSOLUTE', gg)), g.math('ABSOLUTE', b)), 1.0 / 3.0)


def _sat(g, d, k):
    """Seen colour d with its saturation scaled by k about its luma."""
    L = _luma(g, d)
    return g.vmath('ADD', g.vec(L, L, L), g.vmath('SCALE', g.vmath('SUBTRACT', d, g.vec(L, L, L)), scale=k))


def _cells(g, I, size, ang=0.0, offset=(0.0, 0.0)):
    """A screen of square cells size px across (turned by ang): (the pixel's place in its cell, -0.5 .. 0.5 each
    way; the cell middle's uv)."""
    ic = g.node('CompositorNodeImageCoordinates', Image=I)
    res = g.node('CompositorNodeImageInfo', Image=I).outputs['Resolution']
    mid_px = g.vmath('SCALE', res, scale=0.5)
    q = g.vmath('SUBTRACT', g.vmath('ADD', ic.outputs['Pixel'], (0.5 + offset[0], 0.5 + offset[1], 0.0)), mid_px)
    if ang:
        q = g.turn(q, ang)
    cell = g.vmath('SCALE', q, scale=g.div(1.0, size))
    mid = g.vmath('ADD', g.vmath('FLOOR', cell), (0.5, 0.5, 0.0))
    local = g.vmath('SUBTRACT', cell, mid)
    at = g.vmath('SCALE', mid, scale=size)
    if ang:
        at = g.turn(at, -ang)
    at = g.vmath('ADD', at, mid_px)
    uv = g.vmath('DIVIDE', at, res)
    return local, uv


def _at_uv(g, img, uv):
    u, v, _z = g.xyz(uv)
    return g.sample(img, u, v)


def _voronoi(g, vec, feature='F1'):
    n = g.N.new('ShaderNodeTexVoronoi')
    n.voronoi_dimensions = '2D'
    n.feature = feature
    g._set(n.inputs['Vector'], vec)
    n.inputs['Scale'].default_value = 1.0
    try:
        n.inputs['Randomness'].default_value = 1.0
    except Exception:
        pass
    return n


# ====================================================================================== the effects
def _tones(g, I, A, p):
    """As you see it: the brightness (Contrast round 0.45) through the tones; the picture's own colour (its difference
    from its luma) added back over them x Keep; mixed in by the Amount."""
    d, al = _to_seen(g, I)
    L0 = _luma(g, d)
    L = g.clamp01(g.math('MULTIPLY_ADD', g.sub(L0, 0.45), p[2], 0.45))
    out = None
    for i, (_k, _lab, stops) in enumerate(TONES):
        col = _ramp(g, L, [(pos, _seen_col(h)) for pos, h in stops])
        out = col if out is None else g.mix(out, col, _sel(g, p[0], i))
    r, gg, b, _a = g.rgba(out)
    tone = g.vmath('ADD', g.vec(r, gg, b), g.vmath('SCALE', g.vmath('SUBTRACT', d, g.vec(L0, L0, L0)), scale=p[1]))
    lin = _image(g, _from_seen(g, tone), al)
    return g.keep_alpha(g.mix(I, lin, g.clamp01(A)), I)


def _levels(g, I, A, p, C):
    """Linear: x 2^(Exposure x Amount) x the Color's filter (by the Amount); as you see it, the blacks lifted (Lift)
    and the mids through 1 / Gamma - each by the Amount."""
    a = g.math('MAXIMUM', A, 0.0)
    r, gg, b, al = g.rgba(I)
    ex = g.math('POWER', 2.0, g.mul(p[0], a))
    filt = g.vmath('ADD', (1.0, 1.0, 1.0), g.vmath('SCALE', g.vmath('SUBTRACT', C, (1.0, 1.0, 1.0)),
                                                   scale=g.math('MINIMUM', a, 1.0)))
    v = g.vmath('MULTIPLY', g.vmath('SCALE', g.vec(r, gg, b), scale=ex), filt)
    img = _image(g, v, al)
    d, _al = _to_seen(g, img)
    gm = g.div(1.0, g.math('MAXIMUM', g.math('MULTIPLY_ADD', g.sub(p[1], 1.0), g.math('MINIMUM', a, 1.0), 1.0), 0.05))
    d = g.vmath('POWER', g.vmath('MAXIMUM', d, (0.0, 0.0, 0.0)), g.vec(gm, gm, gm))
    lift = g.mul(p[2], g.math('MINIMUM', a, 1.0))
    d = g.vmath('ADD', g.vmath('SCALE', d, scale=g.sub(1.0, lift)), g.vec(lift, lift, lift))
    return g.keep_alpha(_image(g, _from_seen(g, d), al), I)


def _selective(g, I, A, p, C):
    """Hue distance round the wheel from the Color's hue: inside Range kept, out past Range + Softness drained to
    grey (x Rest); greys (saturation under 0.12) drained too; mixed in by the Amount."""
    hsv = g.node('CompositorNodeSeparateColor', Image=I)
    hsv.mode = 'HSV'
    ch = g.node('CompositorNodeSeparateColor', Image=g.comb(*g.xyz(C), 1.0))
    ch.mode = 'HSV'
    dh = g.math('ABSOLUTE', g.sub(g.math('FRACT', g.add(g.sub(hsv.outputs[0], ch.outputs[0]), 0.5)), 0.5))
    keep = g.sub(1.0, g.map_range(dh, p[0], g.add(p[0], g.math('MAXIMUM', p[1], 0.001))))
    keep = g.mul(keep, g.map_range(hsv.outputs[1], 0.08, 0.2))
    s = g.math('MAXIMUM', keep, p[2])
    r, gg, b, al = g.rgba(I)
    L = g.math('MULTIPLY_ADD', r, 0.2126, g.math('MULTIPLY_ADD', gg, 0.7152, g.mul(b, 0.0722)))
    v = g.vmath('ADD', g.vec(L, L, L), g.vmath('SCALE', g.vmath('SUBTRACT', g.vec(r, gg, b), g.vec(L, L, L)), scale=s))
    return g.keep_alpha(g.mix(I, _image(g, v, al), g.clamp01(A)), I)


def _light_leak(g, I, A, p, C):
    """Two slow noise fields drifting (Drift) over the frame, kept only toward its edges (Size: how far in); where
    they rise the leak's colour, redder at the fringe, added to the light x Strength x the Amount."""
    u, v = g.uv(I)
    sec, _fr = g.time()
    t = g.mul(sec, g.mul(p[2], 0.12))
    asp = g.div(*g.res(I))
    n1 = g.noise3(g.vec(g.mul(g.mul(u, asp), 1.6), g.mul(v, 1.6), t), 2.0, 0.5)
    n2 = g.noise3(g.vec(g.add(g.mul(g.mul(u, asp), 0.9), 7.3), g.add(g.mul(v, 0.9), 3.1), g.add(t, 11.0)), 1.0, 0.5)
    n = g.math('MAXIMUM', n1, n2)
    ex = g.math('MINIMUM', g.math('MINIMUM', u, g.sub(1.0, u)), g.math('MINIMUM', v, g.sub(1.0, v)))
    edge = g.sub(1.0, g.map_range(ex, 0.0, g.math('MULTIPLY_ADD', p[1], 0.45, 0.05)))
    core = g.map_range(n, 0.5, 0.75)
    leak = g.mul(g.mul(core, edge), g.mul(p[0], g.math('MAXIMUM', A, 0.0)))
    fringe = g.mix((1.0, 0.12, 0.04, 1.0), C, g.map_range(core, 0.2, 0.9))
    add = g.vmath('SCALE', g.vmath('SCALE', fringe, scale=leak), scale=1.6)
    r, gg, b, al = g.rgba(I)
    return g.keep_alpha(_image(g, g.vmath('ADD', g.vec(r, gg, b), add), al), I)


def _iridescent(g, I, A, p):
    """As you see it: the hue running round the wheel with the brightness (x Shift), across the frame and in time
    (x Speed); saturation 0.55, as bright as the picture; a sheen - a narrow band sweeping diagonally - over it
    (x Sheen); mixed in by the Amount."""
    d, al = _to_seen(g, I)
    L = _luma(g, d)
    u, v = g.uv(I)
    sec, _fr = g.time()
    hue = g.math('FRACT', g.add(g.add(g.mul(L, g.mul(p[0], 1.6)), g.mul(g.add(u, v), 0.55)),
                                g.mul(sec, g.mul(p[2], 0.08))))
    foil = g.node('CompositorNodeCombineColor', Red=hue, Green=0.55, Blue=1.0, Alpha=1.0)
    foil.mode = 'HSV'
    fr_, fg, fb, _fa = g.rgba(foil.outputs['Image'])
    lit = g.math('MULTIPLY_ADD', L, 0.85, 0.08)
    band = g.math('POWER', g.math('MAXIMUM', g.math('SINE', g.mul(g.add(g.sub(g.mul(u, 1.3), g.mul(v, 0.8)),
                                                                        g.mul(sec, g.mul(p[2], 0.15))), 9.0)), 0.0),
                  18.0)
    sheen = g.mul(g.mul(band, p[1]), g.math('MULTIPLY_ADD', L, 0.6, 0.15))
    col = g.vmath('ADD', g.vmath('SCALE', g.vec(fr_, fg, fb), scale=lit), g.vec(sheen, sheen, sheen))
    lin = _image(g, _from_seen(g, col), al)
    return g.keep_alpha(g.mix(I, lin, g.clamp01(A)), I)


def _lines(g, I, A, p, C):
    """The edges of the picture as you see it (Sobel), a line where they pass 0.5 - 0.42 x Lines; drawn by Style -
    Blueprint: white lines on blueprint blue with a faint grid, the picture's light filling faintly (x Fill);
    Chalk: chalk-white lines broken by the board's grain on a dark slate, the light smudged in (x Fill); Neon: the
    lines in the Color, glowing, on black (the fill dark); mixed in by the Amount."""
    k = _scale(g, I)
    px, py = g.pixel(I)
    d, al = _to_seen(g, I)
    L = _luma(g, d)
    limg = g.comb(L, L, L, 1.0)
    e = _sobel(g, _blur(g, limg, g.mul(k, 0.8), g.mul(k, 0.8)))
    thr = g.math('MULTIPLY_ADD', p[1], -0.42, 0.5)
    line = g.map_range(e, g.mul(thr, 0.6), thr)
    fill = g.mul(L, p[2])
    # blueprint
    gx = g.math('LESS_THAN', g.math('FLOORED_MODULO', px, g.mul(k, 40.0)), g.math('MAXIMUM', k, 1.0))
    gy = g.math('LESS_THAN', g.math('FLOORED_MODULO', py, g.mul(k, 40.0)), g.math('MAXIMUM', k, 1.0))
    grid = g.mul(g.math('MAXIMUM', gx, gy), 0.12)
    bp_paper = g.vmath('ADD', _seen_col('#123a7a'), g.vec(*([g.add(g.mul(fill, 0.35), grid)] * 3)))
    bp = g.mix(_image(g, bp_paper), (0.93, 0.95, 0.98, 1.0), line)
    # chalk
    grain = g.noise3(g.vec(g.div(px, g.mul(k, 1.5)), g.div(py, g.mul(k, 1.5)), 0.0), 2.0, 0.6)
    dust = g.noise3(g.vec(g.div(px, g.mul(k, 60.0)), g.div(py, g.mul(k, 60.0)), 4.0), 3.0, 0.6)
    ck_line = g.mul(line, g.map_range(grain, 0.3, 0.6, 0.35, 1.0))
    board = g.vmath('ADD', _seen_col('#1b2420'), g.vec(*([g.add(g.mul(fill, 0.3), g.mul(g.sub(dust, 0.5), 0.06))]
                                                         * 3)))
    ck = g.mix(_image(g, board), (0.92, 0.92, 0.88, 1.0), ck_line)
    # neon
    cs = g.vmath('POWER', g.vmath('MAXIMUM', C, (0.0, 0.0, 0.0)), (1 / 2.2, 1 / 2.2, 1 / 2.2))
    ne = g.mix(_image(g, g.vec(*([g.mul(fill, 0.08)] * 3))), cs, line)
    out = g.mix(g.mix(bp, ck, _sel(g, p[0], 1)), ne, _sel(g, p[0], 2))
    r, gg, b, _a = g.rgba(out)
    lin = _from_seen(g, g.vec(r, gg, b), 0.97)
    lin = g.vmath('ADD', lin, g.vmath('SCALE', g.vmath('SCALE', C, scale=g.mul(line, 0.8)), scale=_sel(g, p[0], 2)))
    return g.keep_alpha(g.mix(I, _image(g, lin, al), g.clamp01(A)), I)


def _stained_glass(g, I, A, p):
    """Voronoi cells Cell px across: each the picture (blurred a cell's half) at its cell's point, as you see it,
    richer and brighter by Glow, brightest at its middle, rippled like cathedral glass; dark lead along the cells'
    edges (Lead x 0.09 of a cell wide); mixed in by the Amount."""
    k = _scale(g, I)
    rx, ry = g.res(I)
    px, py = g.pixel(I)
    cs = g.math('MAXIMUM', g.mul(p[0], k), 2.0)
    vec = g.vec(g.div(px, cs), g.div(py, cs), 0.0)
    vo = _voronoi(g, vec)
    cu, cv, _cz = g.xyz(vo.outputs['Position'])
    src = _blur(g, I, g.mul(cs, 0.35), g.mul(cs, 0.35))
    col = g.sample(src, g.div(g.mul(cu, cs), rx), g.div(g.mul(cv, cs), ry))
    d, al = _to_seen(g, col)
    d = _sat(g, d, g.math('MULTIPLY_ADD', p[2], 0.6, 1.0))
    ed = _voronoi(g, vec, 'DISTANCE_TO_EDGE').outputs['Distance']
    cen = g.math('MULTIPLY_ADD', g.mul(vo.outputs['Distance'], -1.0), 0.35, 1.0)
    ripple = g.noise3(g.vec(g.div(px, g.mul(k, 9.0)), g.div(py, g.mul(k, 9.0)), 2.0), 3.0, 0.55)
    lightk = g.mul(g.mul(cen, g.math('MULTIPLY_ADD', ripple, 0.3, 0.85)), g.math('MULTIPLY_ADD', p[2], 0.25, 0.9))
    d = g.vmath('SCALE', d, scale=lightk)
    lead = g.sub(1.0, g.map_range(ed, g.mul(p[1], 0.09), g.add(g.mul(p[1], 0.09), 0.03)))
    sheen = g.mul(g.mul(lead, g.map_range(ed, 0.0, g.mul(p[1], 0.09))), 0.12)
    d = g.vmath('ADD', g.vmath('SCALE', d, scale=g.sub(1.0, lead)), g.vec(*([g.add(g.mul(lead, 0.025), sheen)] * 3)))
    lin = _image(g, _from_seen(g, d), al)
    return g.keep_alpha(g.mix(I, lin, g.clamp01(A)), I)


def _tiles(g, I, A, p):
    """Cells Size px (x the Amount over 1 on the hits), each the picture averaged over it; Mosaic: square tiles with
    grout (Gap x 0.14 of a tile), each a little different, a bevel lit from the top left; LED: a round LED in each,
    Gap the black between, the colour richer and brighter (glowing); mixed in by the Amount."""
    k = _scale(g, I)
    size = g.math('MAXIMUM', g.mul(g.mul(p[1], k), g.math('MAXIMUM', A, 1.0)), 2.0)
    local, uv = _cells(g, I, size)
    src = _blur(g, I, g.mul(size, 0.5), g.mul(size, 0.5))
    col = _at_uv(g, src, uv)
    d, al = _to_seen(g, col)
    lx, ly, _lz = g.xyz(local)
    ax, ay = g.math('ABSOLUTE', lx), g.math('ABSOLUTE', ly)
    # mosaic
    uc, vc, _zc = g.xyz(uv)
    jit = g.white_noise(g.vec(g.mul(uc, 997.0), g.mul(vc, 991.0), 1.3))
    gap = g.mul(p[2], 0.14)
    inside = g.sub(1.0, g.map_range(g.math('MAXIMUM', ax, ay), g.sub(0.5, gap), g.add(g.sub(0.5, gap), 0.03)))
    bevel = g.mul(g.sub(g.mul(ly, -1.0), lx), g.mul(g.map_range(g.math('MAXIMUM', ax, ay), 0.3, 0.5), 0.6))
    tile = g.vmath('SCALE', d, scale=g.add(g.math('MULTIPLY_ADD', jit, 0.16, 0.92), bevel))
    mo = g.vmath('ADD', g.vmath('SCALE', tile, scale=inside), g.vec(*([g.mul(g.sub(1.0, inside), 0.16)] * 3)))
    # LEDs
    rr = g.vmath('LENGTH', local)
    rad = g.math('MULTIPLY_ADD', p[2], -0.28, 0.48)
    dot = g.sub(1.0, g.map_range(rr, g.sub(rad, 0.06), rad))
    led = g.vmath('ADD', g.vmath('SCALE', _sat(g, d, 1.3), scale=g.mul(dot, 1.05)),
                  g.vec(*([g.mul(g.sub(1.0, dot), 0.015)] * 3)))
    out = g.mix(_image(g, mo), _image(g, led), _sel(g, p[0], 1))
    r, gg, b, _a = g.rgba(out)
    lin = _from_seen(g, g.vec(r, gg, b), 0.96)
    lin = g.vmath('SCALE', lin, scale=g.math('MULTIPLY_ADD', _sel(g, p[0], 1), 1.4, 1.0))
    return g.keep_alpha(g.mix(I, _image(g, lin, al), g.clamp01(A)), I)


def _engrave(g, I, A, p, C):
    """As you see it: the brightness (Contrast round 0.5); lines Lines px apart at 30 degrees, bent by the picture's
    blurred brightness (so they follow its shapes), each as thick as the dark is deep; a second set at -40 degrees
    crossing them where it is darkest; the Color's ink (as you see it) on paper (warm and grained by Paper); mixed in
    by the Amount."""
    k = _scale(g, I)
    px, py = g.pixel(I)
    d, al = _to_seen(g, I)
    L = g.clamp01(g.math('MULTIPLY_ADD', g.sub(_luma(g, d), 0.5), p[1], 0.5))
    lb = g.rgba(_blur(g, g.comb(L, L, L, 1.0), g.mul(k, 10.0), g.mul(k, 10.0)))[0]
    sp = g.math('MAXIMUM', g.mul(p[0], k), 1.5)

    def screen(ang, bend):
        t = g.div(g.add(g.mul(px, math.cos(ang)), g.mul(py, math.sin(ang))), sp)
        f = g.mul(g.math('ABSOLUTE', g.sub(g.math('FRACT', g.add(t, g.mul(lb, bend))), 0.5)), 2.0)
        return f
    f1 = screen(math.radians(30.0), 2.5)
    w1 = g.mul(g.sub(1.0, L), 1.05)
    ink1 = g.sub(1.0, g.map_range(f1, g.sub(w1, 0.12), g.add(w1, 0.12)))
    f2 = screen(math.radians(-40.0), -1.5)
    w2 = g.mul(g.clamp01(g.div(g.sub(0.4, L), 0.4)), 0.8)
    ink2 = g.mul(g.sub(1.0, g.map_range(f2, g.sub(w2, 0.12), g.add(w2, 0.12))), g.math('GREATER_THAN', w2, 0.02))
    ink = g.math('MAXIMUM', ink1, ink2)
    grain = g.mul(g.sub(g.noise3(g.vec(g.div(px, g.mul(k, 3.0)), g.div(py, g.mul(k, 3.0)), 0.0), 2.0, 0.5), 0.5),
                  g.mul(p[2], 0.08))
    paper = g.vec(g.add(g.sub(0.95, g.mul(p[2], 0.02)), grain), g.add(g.sub(0.93, g.mul(p[2], 0.05)), grain),
                  g.add(g.sub(0.88, g.mul(p[2], 0.1)), grain))
    cs = g.vmath('MINIMUM', g.vmath('MAXIMUM', C, (0.0, 0.0, 0.0)), (0.95, 0.95, 0.95))
    col = g.mix(_image(g, paper), cs, ink)
    r, gg, b, _a = g.rgba(col)
    lin = _image(g, _from_seen(g, g.vec(r, gg, b), 0.95), al)
    return g.keep_alpha(g.mix(I, lin, g.clamp01(A)), I)


def _cel(g, I, A, p):
    """As you see it, smoothed a little (a 3 px Kuwahara): the brightness snapped to Bands flat bands (a soft step
    between), the colour scaled to it and richer (Saturation); dark outlines where its edges are (x Outline); mixed in
    by the Amount."""
    k = _scale(g, I)
    kw = g.node('CompositorNodeKuwahara', Image=I, Size=g.math('MAXIMUM', g.mul(k, 3.0), 1.0))
    try:
        kw.inputs['Type'].default_value = 'Classic'
    except Exception:
        pass
    d, al = _to_seen(g, kw.outputs['Image'])
    L = _luma(g, d)
    nbd = g.math('MAXIMUM', g.math('ROUND', p[0]), 1.0)
    x = g.mul(L, nbd)
    fl = g.math('FLOOR', x)
    fr = g.sub(x, fl)
    step = g.map_range(fr, 0.45, 0.55)
    Lq = g.div(g.add(g.add(fl, step), 0.15), g.add(nbd, 0.15))
    d = g.vmath('SCALE', _sat(g, d, p[2]), scale=g.div(Lq, g.math('MAXIMUM', L, 0.02)))
    e = _sobel(g, _blur(g, g.comb(L, L, L, 1.0), g.mul(k, 0.7), g.mul(k, 0.7)))
    ol = g.mul(g.map_range(e, 0.1, 0.3), p[1])
    d = g.vmath('SCALE', d, scale=g.sub(1.0, ol))
    lin = _image(g, _from_seen(g, d, 0.96), al)
    return g.keep_alpha(g.mix(I, lin, g.clamp01(A)), I)


def _popart(g, I, A, p):
    """As you see it, richer (Saturation) and averaged over a dot: its black (1 - its brightest channel) and the cyan,
    magenta and yellow left once that black is taken out of them (under-colour removal), each a screen of round dots
    Dots px apart at its angle (cyan 15, magenta 75, yellow 0, black 45 degrees), each dot as big as its ink is
    strong; the inks over white paper; black outlines where the edges are (x Outline); mixed in by the Amount."""
    k = _scale(g, I)
    size = g.math('MAXIMUM', g.mul(p[0], k), 2.0)
    src = _blur(g, I, g.mul(size, 0.5), g.mul(size, 0.5))
    out = g.vec(0.96, 0.94, 0.88)
    _d0, al = _to_seen(g, I)
    for ch, ang, ink in ((0, 15.0, (0.0, 0.62, 0.9)), (1, 75.0, (0.95, 0.1, 0.55)), (2, 0.0, (1.0, 0.88, 0.0)),
                         (3, 45.0, (0.04, 0.04, 0.05))):
        local, uv = _cells(g, I, size, math.radians(ang))
        d, _a = _to_seen(g, _at_uv(g, src, uv))
        d = g.vmath('MINIMUM', g.vmath('MAXIMUM', _sat(g, d, p[2]), (0.0, 0.0, 0.0)), (1.0, 1.0, 1.0))
        r_, g_, b_ = g.xyz(d)
        kk = g.sub(1.0, g.math('MAXIMUM', g.math('MAXIMUM', r_, g_), b_))
        if ch == 3:
            c = kk
        else:
            c = g.clamp01(g.div(g.sub(g.sub(1.0, (r_, g_, b_)[ch]), kk), g.math('MAXIMUM', g.sub(1.0, kk), 0.02)))
        rad = g.mul(g.math('SQRT', c), 0.68)
        dot = g.sub(1.0, g.map_range(g.vmath('LENGTH', local), g.sub(rad, g.div(0.7, size)), rad))
        # (subtractive: each ink takes away what it absorbs)
        absorb = g.vmath('SUBTRACT', (1.0, 1.0, 1.0), ink)
        out = g.vmath('MULTIPLY', out, g.vmath('SUBTRACT', (1.0, 1.0, 1.0), g.vmath('SCALE', absorb, scale=dot)))
    dL, _al2 = _to_seen(g, I)
    L = _luma(g, dL)
    e = _sobel(g, _blur(g, g.comb(L, L, L, 1.0), g.mul(k, 1.0), g.mul(k, 1.0)))
    ol = g.mul(g.map_range(e, 0.08, 0.22), p[1])
    out = g.vmath('SCALE', out, scale=g.sub(1.0, g.mul(ol, 0.95)))
    lin = _image(g, _from_seen(g, out, 0.96), al)
    return g.keep_alpha(g.mix(I, lin, g.clamp01(A)), I)


def _dots(g, I, A, p):
    """Two layers of dabs (Voronoi cells Dot px and 1.4 x Dot px, offset): each a round dab of the picture's colour
    at its cell's point, richer, its value and hue jittered by the cell's random (x Jitter); under them warm paper
    (showing between, x Paper); mixed in by the Amount."""
    k = _scale(g, I)
    rx, ry = g.res(I)
    px, py = g.pixel(I)
    ds = g.math('MAXIMUM', g.mul(p[0], k), 2.0)
    src = _blur(g, I, g.mul(ds, 0.4), g.mul(ds, 0.4))
    paper = g.vec(0.95, 0.92, 0.85)
    out = g.vmath('ADD', g.vmath('SCALE', paper, scale=p[2]),
                  g.vmath('SCALE', _to_seen(g, src)[0], scale=g.sub(1.0, p[2])))
    for scale_k, off in ((1.4, 37.0), (1.0, 0.0)):
        cs = g.mul(ds, scale_k)
        vo = _voronoi(g, g.vec(g.add(g.div(px, cs), off), g.add(g.div(py, cs), off), 0.0))
        cu, cv, _cz = g.xyz(vo.outputs['Position'])
        col = g.sample(src, g.div(g.mul(g.sub(cu, off), cs), rx), g.div(g.mul(g.sub(cv, off), cs), ry))
        d, _a = _to_seen(g, col)
        jr, jg, jb, _ja = g.rgba(vo.outputs['Color'])
        jit = g.vmath('SCALE', g.vmath('SUBTRACT', g.vec(jr, jg, jb), (0.5, 0.5, 0.5)), scale=g.mul(p[1], 0.25))
        d = g.vmath('ADD', _sat(g, d, 1.45), jit)
        dab = g.sub(1.0, g.map_range(vo.outputs['Distance'], 0.36, 0.44))
        out = g.vmath('ADD', g.vmath('SCALE', out, scale=g.sub(1.0, dab)), g.vmath('SCALE', d, scale=dab))
    _d0, al = _to_seen(g, I)
    lin = _image(g, _from_seen(g, out, 0.96), al)
    return g.keep_alpha(g.mix(I, lin, g.clamp01(A)), I)


def _palette16(g, I, A, p):
    """Pixels Pixel px tall (x the palette's width: the home computer's twice as wide; x the Amount over 1 on the
    hits), each the picture averaged over it; as you see it, a 4x4 Bayer offset (x Dither) and the nearest of the
    palette's colours; mixed in by the Amount (up to 1)."""
    _rx, ry = g.res(I)
    blk = g.math('MAXIMUM', g.math('ROUND', g.mul(g.mul(p[1], g.math('MAXIMUM', A, 1.0)), g.div(ry, 1080.0))), 1.0)
    ic = g.node('CompositorNodeImageCoordinates', Image=I)
    res = g.node('CompositorNodeImageInfo', Image=I).outputs['Resolution']
    pxv = ic.outputs['Pixel']
    px, py, _pz = g.xyz(pxv)
    out = None
    _d0, al = _to_seen(g, I)
    for i, (_k, _lab, wide, cols) in enumerate(PAL16):
        bw = g.mul(blk, wide)
        cx = g.mul(g.add(g.math('FLOOR', g.div(px, bw)), 0.5), bw)
        cy = g.mul(g.add(g.math('FLOOR', g.div(py, blk)), 0.5), blk)
        rx_, ry_, _rz = g.xyz(res)
        src = _blur(g, I, g.mul(bw, 0.5), g.mul(blk, 0.5))
        col = g.sample(src, g.div(cx, rx_), g.div(cy, ry_))
        d, _a = _to_seen(g, col)
        th = g.mul(g.sub(_bayer(g, g.div(px, wide), py, blk), 0.5), g.mul(p[2], 0.35))
        dd = g.vmath('ADD', d, g.vec(th, th, th))
        best, pick = None, None
        for h in cols:
            c = _seen_col(h)
            dist = g.vmath('DISTANCE', dd, c)
            if best is None:
                best, pick = dist, c + (1.0,)
            else:
                pick = g.mix(pick, c + (1.0,), g.math('LESS_THAN', dist, best))
                best = g.math('MINIMUM', dist, best)
        out = pick if out is None else g.mix(out, pick, _sel(g, p[0], i))
    r, gg, b, _a = g.rgba(out)
    lin = _image(g, _from_seen(g, g.vec(r, gg, b), 0.95), al)
    return g.keep_alpha(g.mix(I, lin, g.clamp01(A)), I)


vfx.BUILD.update({'tones': _tones, 'levels': _levels, 'selective': _selective, 'light_leak': _light_leak,
                  'iridescent': _iridescent, 'lines': _lines, 'stained_glass': _stained_glass, 'tiles': _tiles,
                  'engrave': _engrave, 'cel': _cel, 'popart': _popart, 'dots': _dots, 'palette16': _palette16})
