"""v32: a CRT's face for the surfaces that glow (round 5: "can we give these tiles that crt look", "the light rays /
lines have more of a crt look"): shader helpers on a surface's node tree (surfaces._T).

  face(t, col, amount)   the screen as a CRT: scan lines across it (Window coordinates, `lines` a frame - dark gaps
                         between bright lines), the phosphor's red, green and blue stripes side by side (`triads` a
                         frame), the colour lifted to keep its brightness. amount 0: the colour as it was.
  tile(t, col, amount, tuv, glyph, val)
                         each tile a little CRT screen: a dark bezel round a rounded screen, its own scan lines and
                         phosphor stripes, brighter in the middle, and on the tiles the visualizer marks (mx_glyph
                         1..4) a HUD readout drawn on it - a ring, a crosshair with ticks, level bars (their heights
                         the tile's value), a waveform line - over a dim lit screen.

Both only multiply the colour: the strength and everything else of the surface stay its own.
"""
import math

TAU = 2.0 * math.pi


def _sep(t, v, loc):
    n = t.node('ShaderNodeSeparateXYZ', loc)
    t.link(v, n.inputs[0])
    return n.outputs['X'], n.outputs['Y'], n.outputs['Z']


def _rgb(t, r, g, b, loc):
    n = t.node('ShaderNodeCombineColor', loc)
    t.link(r, n.inputs['Red'])
    t.link(g, n.inputs['Green'])
    t.link(b, n.inputs['Blue'])
    return n.outputs[0]


def _wave(t, x, freq, phase, lo, loc):
    """lo + (1 - lo) x (0.5 + 0.5 cos(2 pi (x freq) - phase))"""
    a = t.math('MULTIPLY', x, freq * TAU, loc)
    a = t.math('SUBTRACT', a, phase, (loc[0] + 150, loc[1]))
    c = t.math('COSINE', a, None, (loc[0] + 300, loc[1]))
    return t.math('ADD', t.math('MULTIPLY', c, 0.5 * (1.0 - lo), (loc[0] + 450, loc[1])), 0.5 + 0.5 * lo,
                  (loc[0] + 600, loc[1]))


def _is(t, x, i, loc):
    """1 where x is the whole number i (within a quarter)."""
    o = t.math('COMPARE', x, float(i), loc)
    o.node.inputs[2].default_value = 0.25
    return o


def _smooth(t, e0, e1, x, loc):
    n = t.node('ShaderNodeMapRange', loc, interpolation_type='SMOOTHSTEP', clamp=True)
    t.link(x, n.inputs['Value'])
    n.inputs['From Min'].default_value, n.inputs['From Max'].default_value = e0, e1
    n.inputs['To Min'].default_value, n.inputs['To Max'].default_value = 0.0, 1.0
    return n.outputs['Result']


def _mask(t, x, y, lines, triads, loc):
    """The CRT's own pattern at (x, y): scan lines (bright lines, dark gaps) x the three phosphor stripes -> a colour
    to multiply by, about 1 on average."""
    lx, ly = loc
    s = _wave(t, y, lines, 0.0, 0.0, (lx, ly + 300))
    scan = t.math('ADD', t.math('MULTIPLY', _smooth(t, 0.15, 0.85, s, (lx + 800, ly + 300)), 0.75,
                                (lx + 1000, ly + 300)), 0.25, (lx + 1150, ly + 300))
    ph = [_wave(t, x, triads, k * TAU / 3.0, 0.15, (lx, ly - 200 * k)) for k in range(3)]
    tri = _rgb(t, ph[0], ph[1], ph[2], (lx + 800, ly))
    m = t.node('ShaderNodeMix', (lx + 1300, ly + 100), data_type='RGBA', blend_type='MULTIPLY', clamp_factor=True)
    next(i for i in m.inputs if i.identifier == 'Factor_Float').default_value = 1.0
    t.link(tri, next(i for i in m.inputs if i.identifier == 'A_Color'))
    sc = _rgb(t, scan, scan, scan, (lx + 1150, ly + 150))
    t.link(sc, next(i for i in m.inputs if i.identifier == 'B_Color'))
    # (scan 0.25..1 averages 0.62, a stripe 0.15..1 averages 0.57: x 2.8 keeps the light about as bright)
    return _scale(t, next(o for o in m.outputs if o.identifier == 'Result_Color'), 2.8, (lx + 1500, ly + 100))


def _scale(t, col, k, loc):
    n = t.node('ShaderNodeMix', loc, data_type='RGBA', blend_type='MULTIPLY', clamp_factor=True)
    next(i for i in n.inputs if i.identifier == 'Factor_Float').default_value = 1.0
    t.link(col, next(i for i in n.inputs if i.identifier == 'A_Color'))
    next(i for i in n.inputs if i.identifier == 'B_Color').default_value = (k, k, k, 1.0)
    return next(o for o in n.outputs if o.identifier == 'Result_Color')


def _mul(t, a, b, loc):
    n = t.node('ShaderNodeMix', loc, data_type='RGBA', blend_type='MULTIPLY', clamp_factor=True)
    next(i for i in n.inputs if i.identifier == 'Factor_Float').default_value = 1.0
    t.link(a, next(i for i in n.inputs if i.identifier == 'A_Color'))
    t.link(b, next(i for i in n.inputs if i.identifier == 'B_Color'))
    return next(o for o in n.outputs if o.identifier == 'Result_Color')


def _lerp(t, fac, a, b, loc):
    """mix(a, b, fac) for colours, fac a socket (clamped)."""
    n = t.node('ShaderNodeMix', loc, data_type='RGBA', clamp_factor=True)
    t.link(fac, next(i for i in n.inputs if i.identifier == 'Factor_Float'))
    t.link(a, next(i for i in n.inputs if i.identifier == 'A_Color'))
    t.link(b, next(i for i in n.inputs if i.identifier == 'B_Color'))
    return next(o for o in n.outputs if o.identifier == 'Result_Color')


def face(t, col, amount, lines=300.0, triads=420.0, loc=(-200, -1400)):
    """The whole screen a CRT over `col` (scan lines and stripes fixed to the frame), mixed in by `amount`."""
    tc = t.node('ShaderNodeTexCoord', loc)
    x, y, _z = _sep(t, tc.outputs['Window'], (loc[0] + 200, loc[1]))
    # (the stripes run across a 16:9 frame: as many a frame width as `triads`, the lines a frame height)
    m = _mask(t, x, y, lines, triads, (loc[0] + 400, loc[1]))
    return _lerp(t, amount, col, _mul(t, col, m, (loc[0] + 2100, loc[1])), (loc[0] + 2300, loc[1]))


def tile(t, col, amount, tuv, glyph, val, lines=14.0, triads=16.0, loc=(-200, -2600)):
    """Every tile a small CRT screen over `col`, mixed in by `amount` (tuv: the tile's own 0..1 coordinates)."""
    lx, ly = loc
    u, v, _w = _sep(t, tuv, (lx, ly))
    du = t.math('ABSOLUTE', t.math('SUBTRACT', u, 0.5, (lx + 200, ly + 100)), None, (lx + 350, ly + 100))
    dv = t.math('ABSOLUTE', t.math('SUBTRACT', v, 0.5, (lx + 200, ly - 100)), None, (lx + 350, ly - 100))
    # the screen: a rounded square inside a dark bezel, brighter in the middle (the tube's bulge)
    q = t.math('MAXIMUM', du, dv, (lx + 500, ly))
    screen = _smooth(t, 0.43, 0.39, q, (lx + 650, ly))
    r2 = t.math('ADD', t.math('MULTIPLY', du, du, (lx + 500, ly + 200)),
                t.math('MULTIPLY', dv, dv, (lx + 500, ly - 200)), (lx + 650, ly + 200))
    bulge = t.math('MAXIMUM', t.math('SUBTRACT', 1.15, t.math('MULTIPLY', r2, 1.6, (lx + 800, ly + 200)),
                                     (lx + 950, ly + 200)), 0.0, (lx + 1100, ly + 200))
    pat = _mask(t, u, v, lines, triads, (lx + 400, ly - 700))
    # the HUD readouts (glyph 1 ring, 2 crosshair, 3 bars, 4 wave) over a dim screen
    r = t.math('SQRT', r2, None, (lx + 800, ly + 400))
    ring = _smooth(t, 0.035, 0.0, t.math('ABSOLUTE', t.math('SUBTRACT', r, 0.27, (lx + 950, ly + 400)), None,
                                         (lx + 1100, ly + 400)), (lx + 1250, ly + 400))
    ring = t.math('MAXIMUM', ring, _smooth(t, 0.02, 0.0, t.math('ABSOLUTE', t.math(
        'SUBTRACT', r, 0.12, (lx + 950, ly + 500)), None, (lx + 1100, ly + 500)), (lx + 1250, ly + 500)),
        (lx + 1400, ly + 450))
    cross = t.math('MAXIMUM', _smooth(t, 0.02, 0.0, du, (lx + 950, ly + 650)),
                   _smooth(t, 0.02, 0.0, dv, (lx + 950, ly + 750)), (lx + 1100, ly + 700))
    ticks = t.math('MULTIPLY', _smooth(t, 0.06, 0.0, t.math('ABSOLUTE', t.math(
        'SUBTRACT', t.math('FRACT', t.math('MULTIPLY', u, 8.0, (lx + 950, ly + 850)), None, (lx + 1100, ly + 850)),
        0.5, (lx + 1250, ly + 850)), None, (lx + 1400, ly + 850)), (lx + 1550, ly + 850)),
        _smooth(t, 0.06, 0.0, dv, (lx + 1550, ly + 950)), (lx + 1700, ly + 900))
    cross = t.math('MAXIMUM', t.math('MULTIPLY', cross, 0.8, (lx + 1250, ly + 700)), ticks, (lx + 1850, ly + 750))
    # bars: five, each as tall as the tile's value and a stagger of its own
    bi = t.math('FLOOR', t.math('MULTIPLY', u, 5.0, (lx + 950, ly + 1100)), None, (lx + 1100, ly + 1100))
    stag = t.math('SINE', t.math('MULTIPLY', bi, 2.7, (lx + 1250, ly + 1150)), None, (lx + 1400, ly + 1150))
    stag = t.math('ADD', t.math('MULTIPLY', stag, 0.3, (lx + 1550, ly + 1150)), 0.55, (lx + 1700, ly + 1150))
    hb = t.math('MULTIPLY', stag, t.math('ADD', val, 0.25, (lx + 1550, ly + 1250)), (lx + 1850, ly + 1150))
    inbar = _smooth(t, 0.42, 0.36, t.math('ABSOLUTE', t.math('SUBTRACT', t.math('FRACT', t.math(
        'MULTIPLY', u, 5.0, (lx + 950, ly + 1300)), None, (lx + 1100, ly + 1300)), 0.5, (lx + 1250, ly + 1300)), None,
        (lx + 1400, ly + 1300)), (lx + 1550, ly + 1300))
    bars = t.math('MULTIPLY', inbar, t.math('LESS_THAN', t.math('SUBTRACT', v, 0.1, (lx + 1700, ly + 1350)), hb,
                                             (lx + 1850, ly + 1350)), (lx + 2000, ly + 1300))
    wy = t.math('ADD', t.math('MULTIPLY', t.math('SINE', t.math('ADD', t.math('MULTIPLY', u, 3.0 * TAU, (
        lx + 950, ly + 1500)), t.math('MULTIPLY', val, 4.0, (lx + 950, ly + 1600)), (lx + 1100, ly + 1550)), None,
        (lx + 1250, ly + 1550)), t.math('ADD', t.math('MULTIPLY', val, 0.25, (lx + 1250, ly + 1650)), 0.08,
                                        (lx + 1400, ly + 1650)), (lx + 1550, ly + 1550)), 0.5, (lx + 1700, ly + 1550))
    wave = _smooth(t, 0.035, 0.0, t.math('ABSOLUTE', t.math('SUBTRACT', v, wy, (lx + 1850, ly + 1550)), None,
                                         (lx + 2000, ly + 1550)), (lx + 2150, ly + 1550))
    g = glyph
    sel = [t.math('MULTIPLY', _is(t, g, i, (lx + 2100, ly + 400 + 300 * i)), x, (lx + 2250, ly + 400 + 300 * i))
           for i, x in ((1, ring), (2, cross), (3, bars), (4, wave))]
    hud = t.math('ADD', t.math('ADD', sel[0], sel[1], (lx + 2400, ly + 600)), t.math('ADD', sel[2], sel[3],
                                                                                    (lx + 2400, ly + 1100)),
                 (lx + 2550, ly + 800))
    has = t.math('GREATER_THAN', g, 0.5, (lx + 2400, ly + 1300))
    # a plain lit screen (no readout) stays lit all over; a readout: the drawing bright over a dim screen
    content = t.math('ADD', t.math('SUBTRACT', 1.0, t.math('MULTIPLY', has, 0.82, (lx + 2550, ly + 1300)),
                                   (lx + 2700, ly + 1300)), t.math('MULTIPLY', hud, 1.6, (lx + 2700, ly + 900)),
                     (lx + 2850, ly + 1100))
    lum = t.math('MULTIPLY', t.math('MULTIPLY', screen, bulge, (lx + 2850, ly + 100)), content, (lx + 3000, ly + 300))
    crtc = _mul(t, _mul(t, col, pat, (lx + 2850, ly - 600)), _rgb(t, lum, lum, lum, (lx + 3000, ly)),
                (lx + 3200, ly - 300))
    return _lerp(t, amount, col, crtc, (lx + 3400, ly - 300))
