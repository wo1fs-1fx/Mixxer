"""v44 Surfaces: for the Song Machines (round 16: "another batch of new unique audio reactive presets"), written with
surfaces_v43's shader math (S / X). Each reads the attributes its visualizer stores.

  STEPS      Step Glass: the Step City's buildings - dark glass towers outlined in neon, each roof glowing in its
             row's colour (the kick amber, the snare magenta, the hats cyan) and white-hot as its hit plays, its
             windows lit by its band once it has played; the street a dark floor with a line every beat and a bright
             one every bar
  ORRERY     The Orrery: brass rails and arms (lit by the rig), enamelled planets each in its ring's colour, the rings
             pure light where what played lights them, the sun a hot core
  SUMI       Sumi: inks floating on dark water - each drop's ink in its own colour (the kick rice white, the snare
             indigo, the hats pale cyan, the vocals vermilion), luminous where it lies thick, the water glossy
  STEMLINES  Stem Lines: Isolines drawn in each stem's colour - the drums' range red, the bass's blue, the vocals' gold,
             the other's green - white-hot where they are loud, the hilltops glowing in their stem's colour
"""
import bpy

from . import surfaces
from .surfaces import _T, _core, _new
from .surfaces_v43 import S, X, _emit_only, _lit


def _normal(s):
    n = s.t.node('ShaderNodeNewGeometry', s.loc())
    return s.sep(n.outputs['Normal'])


def _pick(s, u, cols):
    """One of four colours by u in 0..1 (0, 1/3, 2/3, 1 -> each)."""
    c = cols[0]
    for i, col in enumerate(cols[1:], 1):
        c = s.cmix(s.gt(u, (i - 0.5) / 3.0), c, col)
    return c


# ------------------------------------------------------------------------------------ STEPS (Step City)
def steps(name, palette='STEEL', glow=1.0):
    """The buildings (mx_part 0): dark glass 'MX Glass' (roughness 0.1, coat 0.8) under the rig's lights; the roof
    (its normal up) glowing in its row's colour by mx_u - 'MX Kick' amber (0), 'MX Snare' magenta (0.5), 'MX Hats'
    cyan (1) - strength
    'MX Glow' x mx_glow x (0.2 + 3 x mx_hit), toward 'MX Hot' on the flash; windows on the walls ('MX Windows' 0.2 m
    apart, on mx_lp), a share of them lit by the band (mx_lvl x mx_band) once the step has played (mx_rest); its edges
    (from mx_lp and its size, mx_size) a neon line in its colour, 'MX Edge Light', brighter once played. The floor
    (mx_part 1): a line every beat and a brighter one every bar (mx_lp.y in bars), the kick flashing the street
    (mx_hit)."""
    m = _new(name, 'STEPS')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.1)
    k = c['knobs']
    s = S(t)
    kick_c, snare_c, hats_c = s.rgb('MX Kick', '#ff8a2a'), s.rgb('MX Snare', '#ff3d9a'), s.rgb('MX Hats', '#38d6ff')
    glass = s.rgb('MX Glass', '#06080c')
    pitch = s.val('MX Windows', 0.2)
    win_k = s.val('MX Window Light', 0.9)
    edge_k = s.val('MX Edge Light', 0.8)
    floor_k = s.val('MX Floor', 0.6)
    part = s.attr('mx_part')
    u = s.attr('mx_u')
    gl = s.max(s.attr('mx_glow'), 0.0)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 4.0)
    lvl = s.clamp(s.attr('mx_lvl'), 0.0, 1.0)
    played = s.clamp(s.attr('mx_rest'), 0.0, 1.0)
    bandk = s.max(s.attr('mx_band'), 0.0)
    col = s.cmix(s.gt(u, 0.25), kick_c, s.cmix(s.gt(u, 0.75), snare_c, hats_c))
    _nx, _ny, nz = _normal(s)
    nx, ny = _nx, _ny
    roof = s.smooth(0.6, 0.9, nz)
    lx, ly, lz = s.sep(s.vattr('mx_lp'))
    along = s.mix(s.gt(s.abs(nx), s.abs(ny)), lx, ly)
    cu, cv = along / pitch, lz / (pitch * 1.25)
    fu, fv = s.fract(cu), s.fract(cv)
    pane = s.lt(s.abs(fu - 0.5), 0.3) * s.lt(s.abs(fv - 0.5), 0.28)
    lit = s.lt(s.hash(s.floor(cu), s.floor(cv), s.floor(lx * 3.1 + ly * 1.7)), lvl * bandk * 0.7 + 0.1)
    walls = (1.0 - roof) * s.gt(lz, 0.06)
    win = pane * lit * walls * played
    rim = s.facing(0.85) * 0.15
    # (its edges a neon line in its row's colour - the skyline of the beat to come reads ahead in the dark, brighter
    # once played: the second smallest of the distances to its sides and top is the distance to an edge)
    sx, sy, sz = s.sep(s.vattr('mx_size'))
    ex, ey, ez = sx * 0.5 - s.abs(lx), sy * 0.5 - s.abs(ly), sz - lz
    lo, hi = s.min(s.min(ex, ey), ez), s.max(s.max(ex, ey), ez)
    edge = 1.0 - s.smooth(0.012, 0.03, ex + ey + ez - lo - hi)
    flash = s.smooth(0.2, 1.5, hit)
    strength_b = X(s, k['MX Glow']) * gl * (roof * (hit * 3.0 + 0.2) + win * win_k * (lvl + 0.35) + rim * walls +
                                            edge * edge_k * (played * 1.5 + 0.5 + hit * 2.0))
    # the floor: beat lines, bar lines, the kick's flash down the street
    fy = ly
    beat_l = 1.0 - s.smooth(0.004, 0.012, s.abs(s.fract(fy * 4.0 + 0.5) - 0.5) * 0.25)
    bar_l = 1.0 - s.smooth(0.003, 0.01, s.abs(s.fract(fy + 0.5) - 0.5))
    lane = 1.0 - s.smooth(0.02, 0.05, s.abs(s.abs(lx) - 0.05))
    strength_f = X(s, k['MX Glow']) * gl * floor_k * (beat_l * 0.25 + bar_l + lane * 0.15) * (1.0 + hit * 0.6)
    isfloor = s.gt(part, 0.5)
    strength = s.mix(isfloor, strength_b, strength_f)
    em = s.cmix(flash, col, X(s, k['MX Hot']))
    em = s.cmix(isfloor, em, X(s, k['MX Accent']))
    return _lit(t, m, glass, s.mix(isfloor, 0.1, 0.35), s.mix(isfloor, 0.8, 0.2), 0.0, em, strength, palette)


# ------------------------------------------------------------------------------------ ORRERY (Tempo Orrery)
def orrery(name, palette='GOLD', glow=1.0):
    """mx_part 0: brass rails and arms 'MX Brass' (metallic, roughness 0.28) lit by the rig, a faint glow; 1: the rings
    of light in their ring's colour by mx_u ('MX Ring 1' .. 'MX Ring 4'), strength 'MX Glow' x mx_glow, toward 'MX Hot'
    where they are bright; 2: the planets, enamel in their ring's colour (coat 1) glowing with mx_glow; 3: the sun,
    'MX Sun' white-hot on the kick."""
    m = _new(name, 'ORRERY')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.28)
    k = c['knobs']
    s = S(t)
    brass = s.rgb('MX Brass', '#b08d57')
    rings = [s.rgb('MX Ring %d' % (i + 1), hx) for i, hx in enumerate(('#46d2ff', '#ff9a3c', '#9b6bff', '#ff4d8a'))]
    sun_c = s.rgb('MX Sun', '#ffd27a')
    part = s.attr('mx_part')
    u = s.attr('mx_u')
    gl = s.max(s.attr('mx_glow'), 0.0)
    lv = s.clamp(s.attr('mx_lvl'), 0.0, 1.5)
    rc = _pick(s, u, rings)
    p0, p1 = s.lt(part, 0.5), s.eq(part, 1.0, 0.4)
    p2, p3 = s.eq(part, 2.0, 0.4), s.gt(part, 2.5)
    base = s.cmix(p0, s.cmix(p3, rc, sun_c), brass)
    hot = s.smooth(0.5, 1.4, lv)
    em = s.cmix(hot * (p1 + p3), s.cmix(p3, rc, sun_c), X(s, k['MX Hot']))
    em = s.cmix(p0, em, brass)
    g_ = X(s, k['MX Glow']) * gl
    strength = g_ * (p0 * 0.05 + p1 * 1.0 + p2 * 0.7 + p3 * 1.6)
    rough = s.mix(p0, s.mix(p2, 0.5, 0.18), 0.28)
    return _lit(t, m, base, rough, p2, p0, em, strength, palette)


# ------------------------------------------------------------------------------------ SUMI (Suminagashi)
def sumi(name, palette='STEEL', glow=1.0):
    """Dark water 'MX Water' (roughness 0.16, coat 0.25) lit by the rig; four inks floating on it, each mx_i0..3 in its
    colour - 'MX Ink 1' the kick's rice white, 'MX Ink 2' the snare's indigo, 'MX Ink 3' the hats' pale cyan, 'MX Ink
    4' the vocals' vermilion - each ring in its drop's, luminous where they lie thick (strength 'MX Glow' x mx_glow x
    the ink, a fine grain in it), dyeing the water under them; 'MX Ink Body' how much they dye. (v45: 'MX Gloss' - 1
    the dark water's sheen as it was, lower toward matt paper: the roughness + (1 - gloss) x 0.6, the coat x gloss;
    v46: 'MX Gilding' - the inks as metal leaf where they lie)"""
    m = _new(name, 'SUMI')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.05)
    k = c['knobs']
    s = S(t)
    water = s.rgb('MX Water', '#05070a')
    cols = [s.rgb('MX Ink %d' % (i + 1), hx) for i, hx in enumerate(('#f3e7d0', '#3e64ff', '#8fdcff', '#ff4b2b'))]
    body_k = s.val('MX Ink Body', 0.35)
    gloss = s.val('MX Gloss', 1.0)
    metal = s.val('MX Gilding', 0.0)
    gl = s.max(s.attr('mx_glow'), 0.0)
    ds = [s.clamp(s.attr('mx_i%d' % i), 0.0, 2.0) for i in range(4)]
    tot = ds[0] + ds[1] + ds[2] + ds[3]
    mix = s.cscale(cols[0], ds[0])
    for d, col in zip(ds[1:], cols[1:]):
        mix = s.cadd(mix, s.cscale(col, d))
    ink_col = s.cscale(mix, 1.0 / (tot + 0.0001))
    ux, uy, _uz = s.sep(s.vattr('mx_uv'))
    grain = s.noise(s.vec(ux * 40.0, uy * 40.0, 0.0), scale=1.0, detail=3.0) * 0.4 + 0.8
    cover = s.clamp(tot, 0.0, 1.0)
    base = s.cmix(cover * body_k, water, ink_col)
    strength = X(s, k['MX Glow']) * gl * s.min(tot, 1.6) * grain
    rough = s.mix(cover, 0.16, 0.3) + (1.0 - gloss) * 0.6
    coat = s.mix(cover, 0.25, 0.1) * gloss
    # (v46: 'MX Gilding' - 0 the inks as they were; 1 metal leaf, gold and silver catching the light: Gold Ink)
    return _lit(t, m, base, rough, coat, cover * metal, ink_col, strength, palette)


# ------------------------------------------------------------------------------------ STEMLINES (Stem Ranges)
def stemlines(name, palette='STEEL', glow=1.0):
    """The Isolines' contour lines (q = mx_h x 'MX Lines' + 0.5, a line 'MX Line' metres wide on the ground by
    mx_slope, a bolder one every fifth) each in its range's stem colour by mx_stem - 'MX Drums', 'MX Bass', 'MX Vocals',
    'MX Other' - flickering toward a paler tint with mx_ph, toward 'MX Hot' where they are loud; the hilltops glowing
    in their stem's colour ('MX Hill'); the floor (mx_part 1) dots on mx_uv."""
    m = _new(name, 'STEMLINES')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.5)
    k = c['knobs']
    s = S(t)
    stem_cols = [s.rgb(nm, hx) for nm, hx in (('MX Drums', '#ff5a3c'), ('MX Bass', '#3c7bff'), ('MX Vocals', '#ffcf3a'),
                                              ('MX Other', '#3cffb4'))]
    dens = s.val('MX Lines', 2.0)
    w = s.val('MX Line', 0.05)
    hillk = s.val('MX Hill', 0.35)
    h = s.attr('mx_h')
    ph = s.attr('mx_ph')
    hill = s.attr('mx_hill')
    part = s.attr('mx_part')
    gl = s.max(s.attr('mx_glow'), 0.0)
    slope = s.attr('mx_slope')
    stem = s.max(s.attr('mx_stem'), 0.0)
    val = s.clamp(s.attr('mx_val'), 0.0, 1.5)
    q = h * dens + 0.5
    dist = s.abs(s.fract(q + 0.5) - 0.5)
    wq = s.min(w * slope * dens, 0.22)
    line = 1.0 - s.smooth(wq * 0.5, wq, dist)
    d5 = s.abs(s.fract(q / 5.0 + 0.5) - 0.5) * 5.0
    bold = 1.0 - s.smooth(wq * 1.1, wq * 2.0, d5)
    lines = s.max(line, bold * 1.6)
    sc = _pick(s, stem / 3.0, stem_cols)
    sweep = s.sin(q * 4.712 + ph * 2.0)
    pale = s.cmix(0.45, sc, X(s, k['MX Hot']))
    lc = s.cmix(s.gt(sweep, 0.0), sc, pale)
    lc = s.cmix(s.smooth(0.6, 1.3, val), lc, X(s, k['MX Hot']))
    land = lines * gl
    hills = s.smooth(0.55, 1.0, hill) * hillk * gl
    col = s.cadd(s.cscale(lc, land), s.cscale(sc, hills))
    # the floor: a dim dot grid
    fx, fy, _fz = s.sep(s.vattr('mx_uv'))
    px, py = s.fract(fx * 0.5) - 0.5, s.fract(fy * 0.5) - 0.5
    dot = 1.0 - s.smooth(0.05, 0.08, s.sqrt(px * px + py * py))
    flo = s.cscale(X(s, k['MX Accent']), dot * 0.3 * gl)
    out = s.cmix(s.gt(part, 0.5), col, flo)
    return _emit_only(t, m, out, X(s, k['MX Glow']), palette)


# ------------------------------------------------------------------------------------ registry
for _k, _fn, _lab, _desc in (
        ('STEPS', steps, 'Step Glass', 'Step City: dark glass towers, each roof glowing in its row\'s colour (kick, '
                                       'snare, hats) and white-hot as it plays, the windows lit by its band'),
        ('ORRERY', orrery, 'Orrery', 'Tempo Orrery: brass rails and arms, enamelled planets, rings of pure light where '
                                     'what played lights them, a hot sun'),
        ('SUMI', sumi, 'Sumi', 'Suminagashi: inks floating on dark water, each drop\'s in its own colour, luminous '
                               'where they lie thick'),
        ('STEMLINES', stemlines, 'Stem Lines', 'Stem Ranges: contour lines in each stem\'s colour - drums red, bass '
                                               'blue, vocals gold, other green - white-hot where loud')):
    surfaces.BUILDERS[_k] = _fn
    if not any(kk == _k for kk, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab

# (each kind's technique knobs, for Preset Settings' Its Technique)
TECH = {
    'STEPS': (('MX Windows', 'Window Spacing'), ('MX Window Light', 'Window Light'), ('MX Edge Light', 'Edges'),
              ('MX Floor', 'Street Lines')),
    'ORRERY': (),
    'SUMI': (('MX Ink Body', 'Ink Dye'), ('MX Gloss', 'Gloss'), ('MX Gilding', 'Metal Leaf')),
    'STEMLINES': (('MX Lines', 'Lines a Metre'), ('MX Line', 'Line Width'), ('MX Hill', 'Hilltops')),
}
for _nm, _lab in (('MX Kick', 'Kick'), ('MX Snare', 'Snare'), ('MX Hats', 'Hats'), ('MX Glass', 'Glass'),
                  ('MX Brass', 'Brass'), ('MX Ring 1', 'Beat Ring'), ('MX Ring 2', 'Bar Ring'),
                  ('MX Ring 3', 'Phrase Ring'), ('MX Ring 4', 'Sixteen Bars'), ('MX Sun', 'Sun'),
                  ('MX Water', 'Water'), ('MX Ink 1', 'Kick Ink'), ('MX Ink 2', 'Snare Ink'),
                  ('MX Ink 3', 'Hats Ink'), ('MX Ink 4', 'Vocal Ink'), ('MX Drums', 'Drums'), ('MX Bass', 'Bass'),
                  ('MX Vocals', 'Vocals'), ('MX Other', 'Other')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_COLORS):
        surfaces.EXTRA_COLORS.append((_nm, _lab))
for _kind, _ks in TECH.items():
    for _nm, _lab in _ks:
        if not any(n == _nm for n, _l in surfaces.EXTRA_VALUES):
            surfaces.EXTRA_VALUES.append((_nm, _lab))
assert bpy  # (bpy: the surfaces' node types)
