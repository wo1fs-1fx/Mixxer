"""v45 Surfaces: for the round-17 Song Machines, written with surfaces_v43's shader math (S / X). Each reads the
attributes its visualizer stores.

  FERRO    Ferrofluid: black liquid as glossy as wet lacquer (it is all reflections: the strip lights running along
           every spike), the tips warming in the accent colour as their band plays; the plate under it black glass
  RIVER    Stem River: each stem's band in its own colour - the drums red, the bass blue, the vocals gold, the rest
           green - dark glass lit from within by its spectrum, bright where it is now, the kicks lying across it as
           bars of light; the plain under it dots of light
  SUMIE    Sumi-e: black ink on washi - the stroke wet and glossy where it is fresh, drying matt, breaking into bristle
           streaks where the brush runs dry, its edges ragged; the paper's fibres and its brocade borders, a red seal
           carved for each section, the rolled paper, the brush
  KNOTS    Knots: each stem's beam pure light in its own colour (the Stem Lines colours), white-hot where it is
           brightest and on its hits; the axes faint
  FLORETS  Florets: each floret a glossy seed in its section's colour, glowing as its kick lands and while it is one of
           the newest, the section playing now breathing with the bass; golden petals with fine veins
  MORPHO   Morpho: a morpho butterfly's wings - their colour not pigment but light (thin-film interference, blue
           turning violet edge-on and toward green as its band plays loud), fine dark veins between the panes, the
           black margins at the tips with a row of white spots
"""
import math

import bpy

from . import surfaces
from .surfaces import _T, _core, _new
from .surfaces_v43 import S, X, _emit_only, _lit
from .surfaces_v44 import _pick

SECTION_COLS = ('#ff9a2e', '#e0365a', '#7b5cff', '#21c7b5', '#ffd23f', '#ff6fb5')


def _film(s, d, n=1.33, spread=0.45):
    """Thin-film interference (SOAPFILM's): the light a film d nm thick reflects, for red 650, green 532, blue 450."""
    face = s.facing(0.5)
    cost = s.sqrt(1.0 - (1.0 - face) * spread)
    rgb = [0.5 - 0.5 * s.cos(d * cost * (4.0 * math.pi * n / lam)) for lam in (650.0, 532.0, 450.0)]
    return s.vec(rgb[0], rgb[1], rgb[2]), face


# ------------------------------------------------------------------------------------ FERRO (Ferro Bass)
def ferro(name, palette='STEEL', glow=1.0):
    """mx_part 0, the fluid: 'MX Fluid' black (roughness 'MX Wet' 0.05, coat 1), lit by the rig - its strip lights
    are the look; its tips (mx_val, the spike's height) warm in 'MX Accent' as their band plays (mx_lvl), strength
    'MX Glow' x mx_glow x 'MX Tip Light' (0.12); the ripple's crest (mx_hit) a faint sheen. 1, the plate: 'MX Plate'
    black satin (roughness 0.32)."""
    m = _new(name, 'FERRO')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.05)
    k = c['knobs']
    s = S(t)
    fluid = s.rgb('MX Fluid', '#020203')
    plate = s.rgb('MX Plate', '#040406')
    wet = s.val('MX Wet', 0.05)
    tipk = s.val('MX Tip Light', 0.12)
    part = s.attr('mx_part')
    gl = s.max(s.attr('mx_glow'), 0.0)
    val = s.clamp(s.attr('mx_val'), 0.0, 2.0)
    lvl = s.clamp(s.attr('mx_lvl'), 0.0, 1.5)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 1.0)
    is_p = s.gt(part, 0.5)
    tip = s.smooth(0.35, 1.1, val)
    strength = X(s, k['MX Glow']) * gl * tipk * (tip * (lvl + 0.15) + hit * 0.25) * (1.0 - is_p)
    em = s.cmix(s.smooth(0.8, 1.4, lvl), X(s, k['MX Accent']), X(s, k['MX Hot']))
    base = s.cmix(is_p, fluid, plate)
    return _lit(t, m, base, s.mix(is_p, wet, 0.32), s.mix(is_p, 1.0, 0.25), 0.0, em, strength, palette)


# ------------------------------------------------------------------------------------ RIVER (Stem River)
def river(name, palette='STEEL', glow=1.0):
    """mx_part 0, the bands: dark glass tinted its stem's colour by mx_stem - 'MX Drums' red, 'MX Bass' blue, 'MX
    Vocals' gold, 'MX Other' green - drawn in light: its banks a neon line ('MX Banks'), flow lines along it ('MX
    Flow Lines' a band) lit by its spectrum (mx_lvl x mx_band) toward 'MX Hot' where loud, the whole band a dim glow
    (mx_rest: brighter where it is now) and the kicks (mx_hit) bars of light across it; strength 'MX Glow' x mx_glow
    x all that. 1, the plain: a dot of 'MX Accent' every two metres of mx_uv. v46: 'MX Dashes' (0) and 'MX Dash
    Length' (1.6 m): the flow lines as comets running down the band by mx_flow."""
    m = _new(name, 'RIVER')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.25)
    k = c['knobs']
    s = S(t)
    cols = [s.rgb(nm, hx) for nm, hx in (('MX Drums', '#ff5a3c'), ('MX Bass', '#3c7bff'), ('MX Vocals', '#ffcf3a'),
                                         ('MX Other', '#3cffb4'))]
    flow = s.val('MX Flow Lines', 7.0)
    flowk = s.val('MX Flow Light', 0.7)
    banks = s.val('MX Banks', 0.9)
    part = s.attr('mx_part')
    gl = s.max(s.attr('mx_glow'), 0.0)
    stem = s.max(s.attr('mx_stem'), 0.0)
    lvl = s.clamp(s.attr('mx_lvl'), 0.0, 1.5)
    bandk = s.max(s.attr('mx_band'), 0.0)
    rest = s.max(s.attr('mx_rest'), 0.0)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 4.0)
    u = s.clamp(s.attr('mx_u'), 0.0, 1.0)
    sc = _pick(s, stem / 3.0, cols)
    fl = 1.0 - s.smooth(0.04, 0.1, s.abs(s.fract(u * flow + 0.5) - 0.5))
    # (v46: 'MX Dashes' 1 runs comets of light down the flow lines toward you, the lines dimmed between them - mx_flow,
    # metres along the band run on by its stem's level (MX StemRiver's Rush), each line's a little out of step; 0: the
    # lines as in v45)
    dashes = s.val('MX Dashes', 0.0)
    dlen = s.max(s.val('MX Dash Length', 1.6), 0.05)
    lane = s.floor(u * flow + 0.5)
    ph = s.fract(s.attr('mx_flow') / dlen + s.hash(lane, stem, 3.0))
    comet = (1.0 - ph) ** 3.0
    fl = fl * s.mix(dashes, 1.0, 0.3 + comet * 2.4)
    bank = 1.0 - s.smooth(0.015, 0.05, s.min(u, 1.0 - u))
    lit = lvl * bandk
    # (v46: mx_flash, a band's hits as they play and its crests running down it - MX StemRiver's Flash - lights its
    # lines and banks, not the glass; 0 where it is not stored)
    flash = s.clamp(s.attr('mx_flash'), 0.0, 6.0)
    body = rest * 0.12 + fl * flowk * (lit + 0.08 + rest * 0.15) + bank * banks * (0.5 + rest * 0.3) + hit * (0.25 + fl)
    body = body + (fl + bank * 0.5 + 0.1) * flash
    em = s.cmix(s.smooth(0.6, 1.2, lit * fl + hit * 0.4 + flash * fl * 0.4), sc, X(s, k['MX Hot']))
    strength_b = X(s, k['MX Glow']) * gl * body
    ux, uy, _uz = s.sep(s.vattr('mx_uv'))
    px, py = s.fract(ux * 0.5) - 0.5, s.fract(uy * 0.5) - 0.5
    dot = 1.0 - s.smooth(0.03, 0.06, s.sqrt(px * px + py * py))
    is_p = s.gt(part, 0.5)
    strength = s.mix(is_p, strength_b, X(s, k['MX Glow']) * gl * dot * 0.4)
    em = s.cmix(is_p, em, X(s, k['MX Accent']))
    base = s.cmix(is_p, s.cscale(sc, 0.05), s.rgb('MX Plain', '#030406'))
    return _lit(t, m, base, s.mix(is_p, 0.2, 0.6), s.mix(is_p, 0.8, 0.0), 0.0, em, strength, palette)


# ------------------------------------------------------------------------------------ SUMIE (Voice Brush)
def sumie(name, palette='STEEL', glow=1.0):
    """mx_part 0, the stroke: 'MX Sumi' black, its tone varying a little; where the brush runs dry (mx_dry) breaking
    into streaks along it (a noise on mx_uv stretched along the stroke, 'MX Dry Brush' how much), its edges ragged -
    see-through where there is no ink; wet and glossy where fresh (mx_age), drying matt. 1, the splatter: round drops
    of the same ink. 2, the paper: 'MX Paper' washi with fibres, brocade borders top and bottom ('MX Brocade' with a
    'MX Gold' pattern). 3, the roll: the paper rolled. 4, the seal: 'MX Seal' vermilion, carved into a pattern of its
    section (mx_u). 5, the brush: black bristles, a 'MX Bamboo' handle."""
    m = _new(name, 'SUMIE')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.5)
    k = c['knobs']
    s = S(t)
    ink = s.rgb('MX Sumi', '#08080b')
    paper = s.rgb('MX Paper', '#e9dfc7')
    brocade = s.rgb('MX Brocade', '#1b2650')
    gold = s.rgb('MX Gold', '#c8a04a')
    seal_c = s.rgb('MX Seal', '#b8301c')
    bamboo = s.rgb('MX Bamboo', '#b49a66')
    dryk = s.val('MX Dry Brush', 1.0)
    part = s.attr('mx_part')
    age = s.clamp(s.attr('mx_age'), 0.0, 1.0)
    dry = s.clamp(s.attr('mx_dry'), 0.0, 1.0) * dryk
    uvx, uvy, _uvz = s.sep(s.vattr('mx_uv'))
    p0, p1 = s.lt(part, 0.5), s.eq(part, 1.0, 0.4)
    p2, p3 = s.eq(part, 2.0, 0.4), s.eq(part, 3.0, 0.4)
    p4, p5 = s.eq(part, 4.0, 0.4), s.gt(part, 4.5)
    # (the stroke: bristle streaks along it where it runs dry, ragged edges, a little tone in the ink)
    streak = s.noise(s.vec(uvx * 0.8, uvy * 5.5, 0.0), scale=1.7, detail=3.0, rough=0.6)
    thr = dry * 0.5
    gaps = s.smooth(thr - 0.03, thr + 0.03, streak + 0.08 - dry * 0.08)
    rag = s.noise(s.vec(uvx * 1.5, uvy * 0.3, 3.0), scale=2.0, detail=3.0)
    edge = 1.0 - s.smooth(0.72 + rag * 0.2, 0.95 + rag * 0.05, s.abs(uvy))
    cov0 = s.mix(s.gt(dry, 0.001), 1.0, gaps) * edge
    tone = s.noise(s.vec(uvx * 2.0, uvy * 1.5, 7.0), scale=1.2, detail=2.0) * 0.35 + 0.8
    ink_c = s.cmix(s.clamp(1.0 - tone, 0.0, 1.0) * 0.5, ink, s.rgb('MX Sumi Grey', '#2a2a2e'))
    # (the paper: washi fibres and its mottling; its brocade border, a gold line at its edge)
    fib = s.noise(s.vec(uvx * 3.0, uvy * 22.0, 1.0), scale=3.0, detail=4.0, rough=0.7)
    fib2 = s.noise(s.vec(uvx * 21.0, uvy * 3.0, 5.0), scale=3.0, detail=3.0, rough=0.7)
    mott = s.noise(s.vec(uvx * 0.7, uvy * 0.7, 9.0), scale=1.0, detail=3.0)
    pap = s.cscale(paper, 0.92 + (fib - 0.5) * 0.12 + (fib2 - 0.5) * 0.08 + (mott - 0.5) * 0.1)
    av = s.abs(uvy)
    border = s.gt(av, 0.9)
    gline = s.lt(s.abs(av - 0.905), 0.006)
    bx, by = s.fract(uvx * 4.0) - 0.5, s.fract(uvy * 18.0) - 0.5
    flower = s.lt(s.abs(bx) + s.abs(by), 0.22) * s.gt(s.abs(bx) + s.abs(by), 0.12)
    broc = s.cmix(s.clamp(flower + gline, 0.0, 1.0), brocade, gold)
    paper_c = s.cmix(s.clamp(border + gline, 0.0, 1.0), pap, broc)
    # (the roll: the paper wound on itself)
    roll_c = s.cscale(paper, 0.8 + 0.15 * s.sin(uvx * 30.0))
    # (the seal: a carved square - its frame and a pattern of cells by its section)
    qx, qy = uvx, uvy
    sq = s.max(s.abs(qx), s.abs(qy))
    sr = s.noise(s.vec(qx * 4.0, qy * 4.0, 2.0), scale=2.0, detail=2.0)
    frame = s.gt(sq, 0.8) * s.lt(sq, 0.97 - sr * 0.06)
    sec = s.attr('mx_u')
    cx, cy = s.floor((qx + 1.0) * 2.5), s.floor((qy + 1.0) * 2.5)
    cell = s.gt(s.hash(cx, cy, sec * 7.0 + 3.0), 0.45)
    fx, fy = s.fract((qx + 1.0) * 2.5) - 0.5, s.fract((qy + 1.0) * 2.5) - 0.5
    carve = s.lt(sq, 0.72) * cell * s.lt(s.max(s.abs(fx), s.abs(fy)), 0.32 + sr * 0.1)
    red = s.clamp(frame + carve, 0.0, 1.0)
    # (the brush: black bristles, a bamboo handle with its nodes)
    bu = s.attr('mx_u')
    node_ = s.lt(s.abs(s.fract(uvx * 1.4) - 0.5), 0.03)
    brush_c = s.cmix(s.gt(bu, 0.5), s.rgb('MX Bristle', '#0b0a09'), s.cscale(bamboo, 1.0 - node_ * 0.45))
    base = s.cmix(p0 + p1, paper_c, ink_c)
    base = s.cmix(p3, base, roll_c)
    base = s.cmix(p4, base, seal_c)
    base = s.cmix(p5, base, brush_c)
    alpha = s.clamp(p0 * cov0 + p1 + p2 + p3 + p4 * red + p5, 0.0, 1.0)
    wetness = 1.0 - age
    rough = (p0 + p1) * s.mix(wetness, 0.6, 0.12) + p2 * 0.75 + p3 * 0.7 + p4 * 0.55 + p5 * s.mix(s.gt(bu, 0.5), 0.8,
                                                                                                  0.35)
    coat = (p0 + p1) * wetness * 0.8
    strength = X(s, k['MX Glow']) * s.max(s.attr('mx_glow'), 0.0) * p4 * red * 0.04
    return _lit(t, m, base, rough, coat, 0.0, seal_c, strength, palette, alpha=alpha)


# ------------------------------------------------------------------------------------ KNOTS (Sound Knots)
def knots(name, palette='STEEL', glow=1.0):
    """Emission only. mx_part 0, the beams: its stem's colour by mx_stem ('MX Drums', 'MX Bass', 'MX Vocals',
    'MX Other'), strength 'MX Glow' x mx_glow x mx_lvl (the beam's own brightness: slow where it lingers, faded down
    its trails) x (1 + 2 mx_hit), toward 'MX Hot' where brightest; 1, the axes: 'MX Axes' faint."""
    m = _new(name, 'KNOTS')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.5)
    k = c['knobs']
    s = S(t)
    cols = [s.rgb(nm, hx) for nm, hx in (('MX Drums', '#ff5a3c'), ('MX Bass', '#3c7bff'), ('MX Vocals', '#ffcf3a'),
                                         ('MX Other', '#3cffb4'))]
    axes_c = s.rgb('MX Axes', '#6f7fa8')
    part = s.attr('mx_part')
    gl = s.max(s.attr('mx_glow'), 0.0)
    stem = s.max(s.attr('mx_stem'), 0.0)
    lv = s.max(s.attr('mx_lvl'), 0.0)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 4.0)
    age = s.clamp(s.attr('mx_age'), 0.0, 1.0)
    sc = _pick(s, stem / 3.0, cols)
    hot = s.smooth(1.6, 3.5, lv * (1.0 + hit)) * (1.0 - age)
    beam = s.cmix(hot, sc, X(s, k['MX Hot']))
    is_a = s.gt(part, 0.5)
    col = s.cmix(is_a, beam, axes_c)
    strength = X(s, k['MX Glow']) * gl * lv * (1.0 + hit * 2.0 * (1.0 - is_a))
    return _emit_only(t, m, col, strength, palette)


# ------------------------------------------------------------------------------------ FLORETS (Kick Sunflower)
def florets(name, palette='GOLD', glow=1.0):
    """mx_part 0, the florets: glossy seeds (roughness 0.3, coat 0.6) in their section's colour (mx_sec, each section
    the next of 'MX Section 1' .. 'MX Section 6'), glowing in it by mx_rest (the flash as its kick lands, the newest
    ones, the section playing now with the bass), white-hot ('MX Hot') as it lands (mx_hit); 1, the petals: 'MX
    Petal' gold with fine veins along them, glowing a little on the kick; 2, the bed: 'MX Bed' dark."""
    m = _new(name, 'FLORETS')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.3)
    k = c['knobs']
    s = S(t)
    secs = [s.rgb('MX Section %d' % (i + 1), hx) for i, hx in enumerate(SECTION_COLS)]
    petal = s.rgb('MX Petal', '#ffb81f')
    bed = s.rgb('MX Bed', '#120b05')
    petk = s.val('MX Petal Light', 0.35)
    part = s.attr('mx_part')
    gl = s.max(s.attr('mx_glow'), 0.0)
    rest = s.max(s.attr('mx_rest'), 0.0)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 1.0)
    si = s.mod(s.floor(s.max(s.attr('mx_sec'), 0.0) + 0.5), 6.0)
    sc = secs[0]
    for i, col in enumerate(secs[1:], 1):
        sc = s.cmix(s.gt(si, i - 0.5), sc, col)
    p0, p1, p2 = s.lt(part, 0.5), s.eq(part, 1.0, 0.4), s.gt(part, 1.5)
    ux, uy, _uz = s.sep(s.vattr('mx_uv'))
    vein = 1.0 - s.smooth(0.02, 0.07, s.abs(s.fract(uy * 5.0) - 0.5))
    pet_c = s.cscale(petal, 1.0 - vein * 0.35 + ux * 0.1)
    seed = s.cmix(hit, sc, X(s, k['MX Hot']))
    base = s.cmix(p1, s.cmix(p2, s.cscale(sc, 0.55), bed), pet_c)
    em = s.cmix(p1, seed, petal)
    strength = X(s, k['MX Glow']) * gl * (p0 * rest + p1 * rest * petk)
    return _lit(t, m, base, s.mix(p1, s.mix(p2, 0.3, 0.8), 0.45), p0 * 0.6, 0.0, em, strength, palette)


# ------------------------------------------------------------------------------------ MORPHO (Morpho Wings)
def morpho(name, palette='STEEL', glow=1.0):
    """For MX Wings. Its colour is light, not pigment - a morpho's: 'MX Accent' electric blue face-on, turning toward
    'MX Violet' edge-on (1 - facing) and toward 'MX Shift' cyan where its band plays loud (mx_lvl), shimmering
    as the scales catch the light (a fine noise, 'MX Sheen'); strength 'MX Glow' x mx_glow x (mx_rest x 0.6 + the
    band + the kick mx_hit); fine dark veins radiating between the panes of mx_uv ('MX Vein' 0.03 of a pane), the
    black margin ('MX Margin') at the tips (mx_u past 'MX Margin At' 0.72) with a row of small white spots in it."""
    m = _new(name, 'MORPHO')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.25)
    k = c['knobs']
    s = S(t)
    edge_c = s.rgb('MX Violet', '#6a2cff')
    shift_c = s.rgb('MX Shift', '#35e4ff')
    sheen = s.val('MX Sheen', 0.6)
    vein_w = s.val('MX Vein', 0.03)
    m_at = s.val('MX Margin At', 0.72)
    margin_c = s.rgb('MX Margin', '#070504')
    spot_c = s.rgb('MX Spot', '#f3eee2')
    gl = s.max(s.attr('mx_glow'), 0.0)
    lv = s.clamp(s.attr('mx_lvl'), 0.0, 1.5)
    rest = s.max(s.attr('mx_rest'), 0.0)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 4.0)
    u = s.clamp(s.attr('mx_u'), 0.0, 1.0)
    ux, uy, _uz = s.sep(s.vattr('mx_uv'))
    tc = t.node('ShaderNodeTexCoord', s.loc())
    scales = s.noise(tc.outputs['Object'], scale=40.0, detail=1.0)
    face = s.facing(0.5)
    blue = s.cmix(s.smooth(0.25, 1.0, lv), X(s, k['MX Accent']), shift_c)
    col = s.cmix(s.clamp((1.0 - face) * 0.9, 0.0, 1.0), blue, edge_c)
    col = s.cscale(col, 1.0 + (scales - 0.5) * sheen)
    fx, fy = s.fract(ux) - 0.5, s.fract(uy) - 0.5
    vein = 1.0 - s.smooth(vein_w * 0.5, vein_w, 0.5 - s.max(s.abs(fx), s.abs(fy)))
    margin = s.smooth(m_at, m_at + 0.05, u)
    sx_ = (s.fract(ux * 2.0) - 0.5) / 0.12
    sy_ = (u - m_at - 0.1) / 0.025
    spot = margin * s.lt(s.sqrt(sx_ * sx_ + sy_ * sy_), 1.0)
    dark = s.clamp(vein + margin, 0.0, 1.0)
    base = s.cmix(dark, col, margin_c)
    base = s.cmix(spot, base, spot_c)
    em = s.cmix(s.smooth(1.0, 2.2, lv + hit * 0.5), col, X(s, k['MX Hot']))
    strength = X(s, k['MX Glow']) * gl * (rest * 0.6 + lv + hit * 0.6) * (1.0 - dark) * (face * 0.7 + 0.5)
    strength = strength + X(s, k['MX Glow']) * gl * spot * 0.15
    em = s.cmix(spot, em, spot_c)
    # (a blue foil, as a morpho's scales are: metallic, so the lights it catches come back blue)
    return _lit(t, m, base, s.mix(dark, 0.3, 0.5), 0.5, (1.0 - dark) * 0.85, em, strength * 0.45, palette)


# ------------------------------------------------------------------------------------ registry
for _k, _fn, _lab, _desc in (
        ('FERRO', ferro, 'Ferrofluid', 'Ferro Bass: black liquid glossy as wet lacquer, all reflections of the strip '
                                       'lights, its tips warming as their band plays'),
        ('RIVER', river, 'Stem River', 'Stem River: each stem\'s band in its own colour, dark glass lit from within by '
                                       'its spectrum, the kicks lying across it as bars of light'),
        ('SUMIE', sumie, 'Sumi-e', 'Voice Brush: black ink on washi, wet where fresh, breaking into bristle streaks '
                                   'where the brush runs dry; brocade borders, a red seal'),
        ('KNOTS', knots, 'Knots', 'Sound Knots: each stem\'s beam pure light in its own colour, bright where it '
                                  'lingers, white-hot on its hits'),
        ('FLORETS', florets, 'Florets', 'Kick Sunflower: glossy seeds in their section\'s colour, flashing as their '
                                        'kick lands; golden petals'),
        ('MORPHO', morpho, 'Morpho', 'Morpho Wings: a morpho\'s electric blue - violet edge-on, cyan where its '
                                     'band is loud - dark veins, black margins with white spots')):
    surfaces.BUILDERS[_k] = _fn
    if not any(kk == _k for kk, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab

# (each kind's technique knobs, for Preset Settings' Its Technique)
TECH = {
    'FERRO': (('MX Wet', 'Wetness'), ('MX Tip Light', 'Tip Light')),
    'RIVER': (('MX Flow Lines', 'Flow Lines'), ('MX Flow Light', 'Flow Light'), ('MX Banks', 'Banks'),
              ('MX Dashes', 'Dashes')),
    'SUMIE': (('MX Dry Brush', 'Dry Brush'),),
    'KNOTS': (),
    'FLORETS': (('MX Petal Light', 'Petal Light'),),
    'MORPHO': (('MX Sheen', 'Sheen'), ('MX Vein', 'Veins'), ('MX Margin At', 'Margin')),
}
for _nm, _lab in (('MX Fluid', 'Fluid'), ('MX Plate', 'Plate'), ('MX Plain', 'Plain'), ('MX Sumi', 'Ink'),
                  ('MX Sumi Grey', 'Ink Grey'), ('MX Paper', 'Paper'), ('MX Brocade', 'Brocade'), ('MX Gold', 'Gold'),
                  ('MX Seal', 'Seal'), ('MX Bamboo', 'Bamboo'), ('MX Bristle', 'Bristles'), ('MX Axes', 'Axes'),
                  ('MX Petal', 'Petals'), ('MX Bed', 'Bed'), ('MX Margin', 'Margin'), ('MX Spot', 'Spots'),
                  ('MX Violet', 'Edge-on'), ('MX Shift', 'Loud')) + tuple(
        ('MX Section %d' % (i + 1), 'Section %d' % (i + 1)) for i in range(6)):
    if not any(n == _nm for n, _l in surfaces.EXTRA_COLORS):
        surfaces.EXTRA_COLORS.append((_nm, _lab))
for _kind, _ks in TECH.items():
    for _nm, _lab in _ks:
        if not any(n == _nm for n, _l in surfaces.EXTRA_VALUES):
            surfaces.EXTRA_VALUES.append((_nm, _lab))
assert bpy  # (bpy: the surfaces' node types)
