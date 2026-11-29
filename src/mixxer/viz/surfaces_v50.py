"""v50 Surfaces: for the Modular presets (round 22), written with surfaces_v43's shader math (S / X). The Clone surface
dresses MX Cloner's shapes; the four Screen surfaces are the pictures MX Screen carries the song for - all of the
drawing is in the shader, nothing modelled.

  CLONE        Clone: dark glossy bodies ('MX Clone Body'; their tops 'MX Clone Face'), the light in a gradient from the
               middle out ('MX Clone A' to 'MX Clone B'): the columns' and tiles' tops ('MX Clone Tops') and their
               edges ('MX Clone Edges') lit by the band, the dots and frames glowing whole, toward 'MX Hot' on the
               flashes; the rings' guide lines faint
  PLASMALINES  Plasma Lines: a demo-scene plasma (four waves, one round a wandering centre swelling with the bass)
               drawn as its contour lines - as wide everywhere on screen (the field's slope worked out exactly), a
               bolder one every fourth, coloured along the levels ('MX Line A' to 'MX Line B'), lit by the spectrum
               across the screen; the waves stepping on every beat, a ring of light out from the middle on each
  MOIRE        Moire: two families of fine rings of light round centres that step round on the beat and the bar,
               apart as far as the bass, and a grating turning on the beat ('MX Ring A', 'MX Ring B', 'MX Line C'),
               their interference blooming into big moving shapes, white-hot where they cross
  VIDSYNTH     Video Synth: an analogue video synthesizer's patch - a horizontal oscillator stepping up an octave on
               each beat, a vertical one frequency-modulated by the bass, keyed by a circle (a diamond every other
               bar) as big as the kick, wave-folded by the energy and colourised round a hue wheel, in a few steps
  RASTERBARS   Raster Bars: the Amiga's copper bars - eight bars of light weaving up and down in front of each other
               on the beat, as thick as their drum ('MX Bar 1' to 'MX Bar 4'), shaded round like tubes, over a slow
               copper sky
"""
import math

import bpy

from . import surfaces
from .surfaces import _T, _core, _new  # noqa: F401
from .surfaces_v43 import S, X, _emit_only, _lit  # noqa: F401

TAU = 2.0 * math.pi


def _grad3(s, u, a, b, c):
    """Three colours along u (0 - 1): a, b at the middle, c."""
    return s.cmix(s.smooth(0.5, 1.0, u), s.cmix(s.smooth(0.0, 0.5, u), a, b), c)


def _rgb3(s, r, g, b):
    """A colour from three numbers (Combine XYZ, as the colours here are)."""
    return s.vec(r, g, b)


# ------------------------------------------------------------------------------------ CLONE (MX Cloner)
def clone(name, palette='STEEL', glow=1.0):
    """mx_part 0, the clones: 'MX Clone Body' (roughness 'MX Roughness', a little metal), their tops 'MX Clone Face'.
    Light in 'MX Clone A' (mx_u 0, the middle) to 'MX Clone B' (the edge), toward 'MX Hot' where loud or flashing, x
    'MX Glow' x mx_glow x mx_lvl: by mxc_s - boxes (0 column, 1 tile, 4 bar): their tops (mxc_q z near 1) x 'MX Clone
    Tops' and their edges (two of |mxc_q| near 1) x 'MX Clone Edges'; dots (2) and frames (3) whole x 'MX Clone
    Glow'; the hits (mx_hit) a flash toward 'MX Hot'. 1, the rings' guides: a faint line in the same gradient. v52:
    the Line (6) whole like a frame; its fill (7) matte black, unlit (no coat, roughness 1)."""
    m = _new(name, 'CLONE')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.28)
    k = c['knobs']
    s = S(t)
    tops_k = s.val('MX Clone Tops', 1.0)
    edges_k = s.val('MX Clone Edges', 1.2)
    whole_k = s.val('MX Clone Glow', 1.0)
    coat_k = s.val('MX Clone Coat', 0.4)          # (v51: the lacquer's share; 0 inside a tube of them)
    gl = s.max(s.attr('mx_glow'), 0.0)
    lv = s.clamp(s.attr('mx_lvl'), 0.0, 50.0)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 50.0)
    u = s.clamp(s.attr('mx_u'), 0.0, 1.0)
    part = s.attr('mx_part')
    shp = s.attr('mxc_s')
    qx, qy, qz = s.sep(s.vattr('mxc_q'))
    ax, ay = s.abs(qx), s.abs(qy)
    is_guide = s.gt(part, 0.5)
    is_box = (1.0 - is_guide) * (s.lt(shp, 1.5) + s.eq(shp, 4.0))
    is_whole = (1.0 - is_guide) * (s.eq(shp, 2.0) + s.eq(shp, 3.0) + s.eq(shp, 6.0))    # (v52: and the Line)
    is_fill = (1.0 - is_guide) * s.eq(shp, 7.0)                                         # (v52: the Line's fill)
    top = s.smooth(0.96, 0.995, qz)
    vedge = s.smooth(0.8, 0.96, s.min(ax, ay)) * (1.0 - top)
    rim = top * s.smooth(0.88, 0.98, s.max(ax, ay))
    col = s.cmix(u, s.rgb('MX Clone A', '#ff6a2a'), s.rgb('MX Clone B', '#3ad6ff'))
    hot = X(s, k['MX Hot'])
    em = s.cmix(s.smooth(1.1, 3.0, lv * 0.6 + hit), col, hot)
    g0 = X(s, k['MX Glow']) * gl
    box_l = top * tops_k + (vedge + rim) * edges_k
    strength = g0 * (is_box * box_l * (lv + hit * 0.5) + is_whole * whole_k * (lv + hit * 0.5) +
                     is_guide * lv * 0.6)
    body = s.rgb('MX Clone Body', '#0d0e12')
    base = s.cmix(is_box * top, body, s.rgb('MX Clone Face', '#0d0e12'))
    base = s.cmix(is_guide, base, col)
    base = s.cmix(is_fill, base, s.vec(0.0, 0.0, 0.0))
    rough = s.mix(is_fill, X(s, k['MX Roughness']), 1.0)
    return _lit(t, m, base, rough, s.mix(is_guide + is_fill, coat_k, 0.0), s.mix(is_whole, 0.25, 0.0), em, strength,
                palette)


# ------------------------------------------------------------------------------------ the screens' common reads
def _screen(s):
    x, y, _z = s.sep(s.vattr('mxs_xy'))
    return {'x': x, 'y': y, 'b': s.attr('mxs_b'), 'tk': s.attr('mxs_tk'), 'bar': s.attr('mxs_bar'),
            'k': s.clamp(s.attr('mxs_k'), 0.0, 1.5), 'sn': s.clamp(s.attr('mxs_s'), 0.0, 1.5),
            'h': s.clamp(s.attr('mxs_h'), 0.0, 1.5), 'bass': s.clamp(s.attr('mxs_bass'), 0.0, 1.5),
            'e': s.clamp(s.attr('mxs_e'), 0.0, 1.5), 'lv': s.clamp(s.attr('mx_lvl'), 0.0, 1.5),
            'gl': s.max(s.attr('mx_glow'), 0.0)}


# ------------------------------------------------------------------------------------ PLASMALINES
def plasmalines(name, palette='STEEL', glow=1.0):
    """The plasma f = sin(1.3 X + 1.1 T) + sin(1.7 Y - 0.9 T) + sin(0.9 (X + Y) + 0.7 T) + (0.7 + 0.9 bass) sin(2.2 r
    - 1.3 T) (X, Y the screen in 'MX Pattern Scale' metres, r from a centre wandering with T; T the beats stepped x 'MX
    Beat Step' + the beats x 0.05). Its contour lines 1 / 'MX Line Count' apart: the distance to the nearest in metres
    is |fract(f n + 1/2) - 1/2| / n over the slope |grad f| (worked out term by term), a line 'MX Line Width' wide
    there, every fourth 1.8 x and brighter, all wider on the kick, with a soft halo; coloured along the levels ('MX
    Line A' to 'MX Line B' and back, drifting), toward 'MX Hot' where the band under it (mx_lvl) is loud. A ring of
    light out from the middle on every beat x 'MX Ring Glow'."""
    m = _new(name, 'PLASMALINES')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.5)
    k = c['knobs']
    s = S(t)
    q = _screen(s)
    sc = s.val('MX Pattern Scale', 1.7)
    step = s.val('MX Beat Step', 0.45)
    n = s.val('MX Line Count', 3.0)
    w = s.val('MX Line Width', 0.014)
    ring_k = s.val('MX Ring Glow', 0.6)
    X_, Y_ = q['x'] / sc, q['y'] / sc
    T = q['tk'] * step + q['b'] * 0.05
    a1 = X_ * 1.3 + T * 1.1
    a2 = Y_ * 1.7 - T * 0.9
    a3 = (X_ + Y_) * 0.9 + T * 0.7
    cx, cy = s.sin(T * 0.31) * 1.2, s.cos(T * 0.27) * 0.8
    dx, dy = X_ - cx, Y_ - cy
    r = s.sqrt(dx * dx + dy * dy + 0.0001)
    A4 = q['bass'] * 0.9 + 0.7
    a4 = r * 2.2 - T * 1.3
    f = s.sin(a1) + s.sin(a2) + s.sin(a3) + A4 * s.sin(a4)
    c3 = s.cos(a3) * 0.9
    g4 = A4 * 2.2 * s.cos(a4) / r
    gx = s.cos(a1) * 1.3 + c3 + g4 * dx
    gy = s.cos(a2) * 1.7 + c3 + g4 * dy
    grad = s.sqrt(gx * gx + gy * gy) / sc + 0.002
    fl = f * n
    dm = s.abs(s.fract(fl + 0.5) - 0.5) / n / grad
    idx = s.floor(fl + 0.5)
    major = s.eq(s.mod(idx, 4.0), 0.0)
    wl = w * (major * 0.8 + 1.0) * (q['k'] * 0.6 + 1.0)
    line = s.smooth(wl, wl * 0.3, dm)
    halo = s.exp(dm / (wl * -4.0)) * 0.22
    rr = s.sqrt(q['x'] * q['x'] + q['y'] * q['y'])
    ph = s.fract(q['b'])
    ring = s.exp(s.abs(rr - ph * 9.0) / -0.18) * (1.0 - ph) * ring_k
    cyc = s.fract(idx * 0.0833 + q['b'] * 0.02)
    tri = 1.0 - s.abs(cyc * 2.0 - 1.0)
    col = s.cmix(tri, s.rgb('MX Line A', '#ff3d7f'), s.rgb('MX Line B', '#38d9ff'))
    hot = X(s, k['MX Hot'])
    col = s.cmix(s.smooth(0.55, 1.1, q['lv']), col, hot)
    g0 = X(s, k['MX Glow']) * q['gl']
    strength = g0 * ((line + halo) * (q['lv'] * 1.4 + major * 0.4 + 0.25) * (q['k'] * 0.8 + 1.0) + ring)
    return _emit_only(t, m, col, strength, palette)


# ------------------------------------------------------------------------------------ MOIRE
def moire(name, palette='STEEL', glow=1.0):
    """Two families of rings 'MX Ring Pitch' apart round centres A and B: A stepping round an eighth of a turn on every
    beat, B a quarter turn a bar the other way, both (0.5 + 0.6 bass) m out; each ring a line 'MX Line Width' wide
    (wider on the kick) in 'MX Ring A' / 'MX Ring B', where they cross toward 'MX Hot'; a grating of straight lines
    turning a sixteenth of a turn on each beat over them x 'MX Grating' in 'MX Line C'. The spectrum across the
    screen (mx_lvl) lifts the lines over it, the kick flashes them."""
    m = _new(name, 'MOIRE')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.5)
    k = c['knobs']
    s = S(t)
    q = _screen(s)
    pitch = s.val('MX Ring Pitch', 0.16)
    w = s.val('MX Line Width', 0.012)
    grk = s.val('MX Grating', 0.35)
    x, y = q['x'], q['y']
    R = q['bass'] * 0.6 + 0.5
    aA = q['tk'] * (TAU / 8.0)
    aB = q['bar'] * (-TAU / 4.0)
    ax_, ay_ = s.cos(aA) * R, s.sin(aA) * R
    bx_, by_ = s.cos(aB) * R, s.sin(aB) * R
    dA = s.sqrt((x - ax_) * (x - ax_) + (y - ay_) * (y - ay_))
    dB = s.sqrt((x - bx_) * (x - bx_) + (y - by_) * (y - by_))
    wl = w * (q['k'] * 0.7 + 1.0)
    lA = s.smooth(wl, wl * 0.25, s.abs(s.fract(dA / pitch + 0.5) - 0.5) * pitch)
    lB = s.smooth(wl, wl * 0.25, s.abs(s.fract(dB / pitch + 0.5) - 0.5) * pitch)
    th = q['tk'] * (TAU / 16.0)
    gpos = x * s.cos(th) + y * s.sin(th)
    gp = pitch * 1.4
    lC = s.smooth(wl, wl * 0.25, s.abs(s.fract(gpos / gp + 0.5) - 0.5) * gp) * grk
    both = lA * lB
    hot = X(s, k['MX Hot'])
    col = s.cadd(s.cadd(s.cscale(s.rgb('MX Ring A', '#ff4f9a'), lA), s.cscale(s.rgb('MX Ring B', '#42e0ff'), lB)),
                 s.cadd(s.cscale(s.rgb('MX Line C', '#ffd36b'), lC), s.cscale(hot, both * 2.0)))
    g0 = X(s, k['MX Glow']) * q['gl']
    strength = g0 * (q['lv'] * 0.8 + 0.22) * (q['k'] * 0.9 + 1.0)
    return _emit_only(t, m, col, strength, palette)


# ------------------------------------------------------------------------------------ VIDSYNTH
def vidsynth(name, palette='STEEL', glow=1.0):
    """X, Y the screen in 'MX Synth Unit' metres. Oscillator 1: 0.5 + 0.5 sin 2 pi (f1 X / 2 + beats / 4), f1 = 'MX Osc
    1' x 2^(the beat's place in a three-beat cycle) - up an octave on each beat; oscillator 2: 0.5 + 0.5 sin(2 pi ('MX
    Osc 2' Y / 2 - beats x 0.17) + 2 bass sin(3 X + beats)) - frequency-modulated by the bass. A key: a circle (a
    diamond every other bar) of radius 0.55 + 0.35 kick, oscillator 1 inside it and 2 outside; wave-folded by 1 + 2.2
    energy; colourised round a hue wheel (cosines a third apart, 'MX Hue Spread' of a turn over the signal, drifting
    with the beats and jumping each bar) in 'MX Synth Steps' steps; the key's edge glowing toward 'MX Hot'."""
    m = _new(name, 'VIDSYNTH')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.5)
    k = c['knobs']
    s = S(t)
    q = _screen(s)
    unit = s.val('MX Synth Unit', 4.5)
    o1k = s.val('MX Osc 1', 3.0)
    o2k = s.val('MX Osc 2', 2.0)
    spread = s.val('MX Hue Spread', 0.85)
    steps = s.val('MX Synth Steps', 6.0)
    X_, Y_ = q['x'] / unit, q['y'] / unit
    b = q['b']
    oct_ = s.mod(s.floor(q['tk']), 3.0)
    f1 = o1k * (s.eq(oct_, 0.0) + s.eq(oct_, 1.0) * 2.0 + s.eq(oct_, 2.0) * 4.0)
    o1 = s.sin((f1 * X_ * 0.5 + b * 0.25) * TAU) * 0.5 + 0.5
    o2 = s.sin((o2k * Y_ * 0.5 - b * 0.17) * TAU + q['bass'] * 2.0 * s.sin(X_ * 3.0 + b)) * 0.5 + 0.5
    rad = s.sqrt(X_ * X_ + Y_ * Y_)
    dia = (s.abs(X_) + s.abs(Y_)) * 0.8
    sel = s.mod(s.floor(q['bar']), 2.0)
    dshape = s.mix(sel, rad, dia)
    rc = q['k'] * 0.35 + 0.55
    key = s.smooth(rc + 0.015, rc - 0.015, dshape)
    v = s.mix(key, o2, o1)
    gain = q['e'] * 2.2 + 1.0
    vf = 1.0 - s.abs(1.0 - s.mod(v * gain, 2.0))
    ph = vf * spread + b * 0.03 + s.floor(q['bar']) * 0.17
    chans = []
    for off in (0.0, 0.33, 0.67):
        cv = s.cos((ph + off) * TAU) * 0.5 + 0.5
        chans.append(s.floor(cv * steps + 0.5) / steps)
    col = s.cscale(_rgb3(s, chans[0] * chans[0], chans[1] * chans[1], chans[2] * chans[2]), vf * 0.85 + 0.15)
    hot = X(s, k['MX Hot'])
    edge = s.exp(s.abs(dshape - rc) / -0.012)
    col = s.cmix(s.clamp(edge, 0.0, 1.0), col, hot)
    g0 = X(s, k['MX Glow']) * q['gl']
    strength = g0 * (q['lv'] * 0.9 + 0.45) * (q['k'] * 0.5 + 1.0)
    return _emit_only(t, m, col, strength, palette)


# ------------------------------------------------------------------------------------ RASTERBARS
RB_BARS = 8
RB_DRIVE = ('k', 'k', 'sn', 'sn', 'h', 'h', 'bass', 'bass')       # (each bar's drum: its thickness)


def rasterbars(name, palette='STEEL', glow=1.0):
    """Bar i (eight) at height 'MX Bar Swing' x sin(phi_i) + 0.3 sin(2.3 phi_i + i), phi_i = pi (beats + beats stepped)
    / 4 + 0.72 i - weaving, a jump on each beat - in front where cos(phi_i) is nearest: each pixel shows the nearest
    bar covering it (the painter's way, bar by bar). A bar 'MX Bar Width' x (0.7 + 0.9 x its drum) thick, shaded round
    (sqrt of 1 - (dy / h)^2), its colour by turns 'MX Bar 1' to 'MX Bar 4', just its middle line toward 'MX Hot'
    (so the bar keeps its colour); over a dark
    copper sky of slow bands ('MX Sky A' to 'MX Sky B')."""
    m = _new(name, 'RASTERBARS')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.5)
    k = c['knobs']
    s = S(t)
    q = _screen(s)
    swing = s.val('MX Bar Swing', 2.4)
    width = s.val('MX Bar Width', 0.17)
    y = q['y']
    hot = X(s, k['MX Hot'])
    cols = [s.rgb('MX Bar 1', '#ff3b30'), s.rgb('MX Bar 2', '#ffb02e'), s.rgb('MX Bar 3', '#3df0a0'),
            s.rgb('MX Bar 4', '#3a7bff')]
    sky_v = s.fract(y * 0.35 + q['b'] * 0.03)
    sky = s.cscale(s.cmix(1.0 - s.abs(sky_v * 2.0 - 1.0), s.rgb('MX Sky A', '#1a0603'), s.rgb('MX Sky B', '#061022')),
                   0.6)
    col = sky
    stren = X(s, s.val('MX Sky Light', 1.0).s) * 1.0
    zbest = None
    for i in range(RB_BARS):
        phi = (q['b'] + q['tk']) * (math.pi / 4.0) + 0.72 * i
        yi = s.sin(phi) * swing + s.sin(phi * 2.3 + float(i)) * 0.3
        zi = s.cos(phi)
        hi = width * (q[RB_DRIVE[i]] * 0.9 + 0.7)
        dy = (y - yi) / hi
        v = 1.0 - dy * dy
        cov = s.gt(v, 0.0)
        shade = s.sqrt(v)
        bc = s.cmix(s.smooth(0.92, 1.0, shade) * 0.75, s.cscale(cols[i % 4], shade), hot)
        if zbest is None:
            take = cov
            zbest = s.mix(take, -2.0, zi)
        else:
            take = cov * s.gt(zi, zbest)
            zbest = s.mix(take, zbest, zi)
        col = s.cmix(take, col, bc)
        stren = s.mix(take, stren, shade * 0.9 + 0.08)
    g0 = X(s, k['MX Glow']) * q['gl']
    strength = g0 * stren * (q['k'] * 0.5 + q['lv'] * 0.3 + 0.55)
    return _emit_only(t, m, col, strength, palette)


_REG = (('CLONE', clone, 'Clone', 'The Cloner\'s shapes: dark glossy bodies, their tops and edges lit by their band in '
                                  'a gradient from the middle out'),
        ('PLASMALINES', plasmalines, 'Plasma Lines', 'A demo-scene plasma drawn as its contour lines, stepping on '
                                                     'the beat'),
        ('MOIRE', moire, 'Moire', 'Rings of light round centres that step on the beat, their interference blooming'),
        ('VIDSYNTH', vidsynth, 'Video Synth', 'An analogue video synth patch: oscillators keyed by a shape, '
                                              'wave-folded and colourised'),
        ('RASTERBARS', rasterbars, 'Raster Bars', 'Copper bars weaving on the beat, as thick as their drums'),)
for _k, _fn, _lab, _desc in _REG:
    surfaces.BUILDERS[_k] = _fn
    if not any(kk == _k for kk, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab

# (each kind's technique knobs, for Preset Settings' Its Technique)
TECH = {
    'CLONE': (('MX Clone Tops', 'Top Light'), ('MX Clone Edges', 'Edge Light'), ('MX Clone Glow', 'Dot Light'),
              ('MX Clone Coat', 'Lacquer')),
    'PLASMALINES': (('MX Line Count', 'Lines'), ('MX Line Width', 'Line Width'), ('MX Beat Step', 'Beat Step'),
                    ('MX Pattern Scale', 'Pattern Size')),
    'MOIRE': (('MX Ring Pitch', 'Ring Spacing'), ('MX Line Width', 'Line Width'), ('MX Grating', 'Grating')),
    'VIDSYNTH': (('MX Osc 1', 'Oscillator 1'), ('MX Osc 2', 'Oscillator 2'), ('MX Hue Spread', 'Hue Spread'),
                 ('MX Synth Steps', 'Colour Steps')),
    'RASTERBARS': (('MX Bar Swing', 'Swing'), ('MX Bar Width', 'Bar Width'), ('MX Sky Light', 'Sky')),
}
for _nm, _lab in (('MX Clone A', 'Middle'), ('MX Clone B', 'Edge'), ('MX Clone Body', 'Bodies'),
                  ('MX Clone Face', 'Tops'), ('MX Line A', 'Lines (A)'), ('MX Line B', 'Lines (B)'),
                  ('MX Ring A', 'Rings (A)'), ('MX Ring B', 'Rings (B)'), ('MX Line C', 'Grating'),
                  ('MX Bar 1', 'Bar 1'), ('MX Bar 2', 'Bar 2'), ('MX Bar 3', 'Bar 3'), ('MX Bar 4', 'Bar 4'),
                  ('MX Sky A', 'Sky (Warm)'), ('MX Sky B', 'Sky (Cold)')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_COLORS):
        surfaces.EXTRA_COLORS.append((_nm, _lab))
for _kind, _ks in TECH.items():
    for _nm, _lab in _ks:
        if not any(n == _nm for n, _l in surfaces.EXTRA_VALUES):
            surfaces.EXTRA_VALUES.append((_nm, _lab))
assert bpy  # (bpy: the surfaces' node types)
