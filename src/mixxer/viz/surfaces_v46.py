"""v46 Surfaces: for the round-18 Song Machines, written with surfaces_v43's shader math (S / X). Each reads the
attributes its visualizer stores.

  CHLADNI  Chladni: pale sand on a black metal plate - the sand catching the light, glowing a little as the kick throws
           it and while it runs into a new figure; the plate glowing faintly where it shakes hardest (its antinodes)
  KINETIC  Kinetic: the drops polished copper-gold catching every light, glowing faintly as their band plays and as
           the kick's wave lifts them; the wires fine dark steel; the ceiling black
  GLASSWING Glasswing: a glasswing butterfly's wings - clear glass panes, glossy, more reflection than glass at a
           grazing angle; dark brown veins between them glowing amber as their band plays, dark margins at the tips
           with a band of orange inside them and a white mark across them
  GALAXY   Galaxy: each arm's stars pure light in its own colour - the kicks' core warm white, the snare's pink, the
           hats' cyan, the bass's blue, the voice's gold - white-hot as they land; the dust faint blue; the core's soft
           glow added over them
  HORIZON  Horizon: the accretion disc hot gas in light - white-gold close in, orange then red out to its edge,
           streaked along its orbit, brighter and bluer on the side coming toward you; its lensed halo the same; the
           photon ring a thin gold-white line; the shadow pure black; the jets violet light; the stars white
  TESLA    Tesla: the arcs pure light, white-hot cores in a violet glow; the coil wound in copper, the toroid polished
           aluminium haloed by a violet corona, the cage's posts dark steel with brass knobs, a dark satin floor
"""
import bpy

from . import surfaces
from .surfaces import _T, _core, _new  # noqa: F401
from .surfaces_v43 import S, X, _emit_only, _lit  # noqa: F401
from .surfaces_v44 import _pick  # noqa: F401


def _pick_n(s, idx, cols):
    """One of the colours by an index 0, 1, 2 ... (rounded)."""
    c = cols[0]
    for i, col in enumerate(cols[1:], 1):
        c = s.cmix(s.gt(idx, i - 0.5), c, col)
    return c


# ------------------------------------------------------------------------------------ CHLADNI (Chladni Plate)
def chladni(name, palette='STEEL', glow=1.0):
    """mx_part 0, the sand: 'MX Sand' grains (each a shade of its own by mx_u), roughness 0.75, lit by the rig; a glow
    of 'MX Accent' x 'MX Glow' x mx_glow x (0.35 mx_hit + 0.25 mx_lvl: the kick, and running into a figure). 1, the
    plate: 'MX Plate' black metal (roughness 0.3, metallic 0.85), glowing in 'MX Accent' toward 'MX Hot' by its shaking
    (mx_val, |f| the antinodes) x mx_lvl (the bass x Plate Glow) x 'MX Plate Light' (0.25). 2, the post: dark metal."""
    m = _new(name, 'CHLADNI')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.75)
    k = c['knobs']
    s = S(t)
    sand = s.rgb('MX Sand', '#e9dcc0')
    plate = s.rgb('MX Plate', '#07080a')
    platek = s.val('MX Plate Light', 0.25)
    part = s.attr('mx_part')
    gl = s.max(s.attr('mx_glow'), 0.0)
    val = s.clamp(s.attr('mx_val'), 0.0, 1.0)
    lv = s.max(s.attr('mx_lvl'), 0.0)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 4.0)
    u = s.clamp(s.attr('mx_u'), 0.0, 1.0)
    is_p = s.gt(part, 0.5)
    is_s = s.gt(part, 1.5)
    grain = s.cscale(sand, 0.75 + u * 0.4)
    base = s.cmix(is_p, grain, plate)
    acc = X(s, k['MX Accent'])
    g_str = X(s, k['MX Glow']) * gl * (hit * 0.35 + lv * 0.25)
    shake = val * val
    p_str = X(s, k['MX Glow']) * gl * shake * lv * platek
    p_col = s.cmix(s.smooth(0.3, 0.9, shake * lv), acc, X(s, k['MX Hot']))
    strength = s.mix(is_p, g_str, p_str) * (1.0 - is_s)
    em = s.cmix(is_p, acc, p_col)
    rough = s.mix(is_p, 0.75, 0.3)
    metal = s.mix(is_p, 0.0, 0.85)
    return _lit(t, m, base, rough, 0.0, metal, em, strength, palette)


# ------------------------------------------------------------------------------------ TESLA (Tesla Coil)
def tesla(name, palette='STEEL', glow=1.0):
    """mx_part 0, the arcs: emission, 'MX Arc' violet toward 'MX Hot' white in their cores (mx_lvl over 0.7),
    strength 'MX Glow' x mx_glow x mx_lvl x 'MX Arc Light' (12). 1, the coil: 'MX Copper' windings round its height
    (mx_u, 'MX Turns' a metre), metallic. 2, the toroid: 'MX Toroid' polished aluminium, its corona 'MX Arc' x mx_lvl
    x 0.6. 3, the base and posts: dark steel, the posts' knobs (mx_u 1) brass. 4, the floor: 'MX Hall Floor' satin."""
    m = _new(name, 'TESLA')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.3)
    k = c['knobs']
    s = S(t)
    arc = s.rgb('MX Arc', '#8f6bff')
    copper = s.rgb('MX Copper', '#b8703a')
    tor = s.rgb('MX Toroid', '#c9ccd3')
    floor = s.rgb('MX Hall Floor', '#0b0c10')
    arck = s.val('MX Arc Light', 12.0)
    turns = s.val('MX Turns', 60.0)
    part = s.attr('mx_part')
    gl = s.max(s.attr('mx_glow'), 0.0)
    lv = s.max(s.attr('mx_lvl'), 0.0)
    u = s.attr('mx_u')
    p1, p2, p3, p4 = s.gt(part, 0.5), s.gt(part, 1.5), s.gt(part, 2.5), s.gt(part, 3.5)
    is_arc = 1.0 - p1
    wire = s.lt(s.fract(u * turns), 0.8)
    coil = s.cscale(copper, 0.25 + wire * 0.75)
    steel = s.rgb('MX Steel', '#1b1d22')
    brass = s.rgb('MX Brass', '#b08a3e')
    post = s.cmix(s.gt(u, 0.5), steel, brass)
    base = s.cmix(p4, s.cmix(p3, s.cmix(p2, s.cmix(p1, s.rgb('MX Arc Base', '#000000'), coil), tor), post), floor)
    rough = s.mix(p1, 0.5, s.mix(p2, 0.32, s.mix(p3, 0.12, s.mix(p4, s.mix(s.gt(u, 0.5), 0.35, 0.22), 0.38))))
    metal = s.mix(p1, 0.0, s.mix(p4, 1.0, 0.0))
    em = s.cmix(is_arc * s.smooth(0.7, 1.4, lv), arc, X(s, k['MX Hot']))
    rim = s.facing(0.5)
    strength = X(s, k['MX Glow']) * gl * lv * (is_arc * arck + p2 * (1.0 - p3) * rim * rim * 1.5)
    return _lit(t, m, base, rough, 0.0, metal, em, strength, palette)


# ------------------------------------------------------------------------------------ GALAXY (Hit Galaxy)
def galaxy(name, palette='STEEL', glow=1.0):
    """Emission. mx_part 0, the stars: by mx_stem the core's 'MX Kick', then 'MX Snare', 'MX Hats', 'MX Bass', 'MX
    Vocals', toward 'MX Hot' as they land (mx_hit), strength 'MX Glow' x mx_glow x mx_rest x 'MX Star Light' (1.5);
    1, the dust: 'MX Dust' x mx_rest; 2, the core's glow under it all: 'MX Core Light' colour x mx_rest x (1 -
    mx_u)^3."""
    m = _new(name, 'GALAXY')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.5)
    k = c['knobs']
    s = S(t)
    cols = [s.rgb(nm, hx) for nm, hx in (('MX Kick', '#ffd9a0'), ('MX Snare', '#ff5fa8'), ('MX Hats', '#5fe6ff'),
                                         ('MX Bass', '#5f7cff'), ('MX Vocals', '#ffcf5a'))]
    dust = s.rgb('MX Dust', '#9fb2ff')
    corec = s.rgb('MX Core Light', '#ffcf8a')
    stark = s.val('MX Star Light', 1.5)
    part = s.attr('mx_part')
    gl = s.max(s.attr('mx_glow'), 0.0)
    stem = s.clamp(s.attr('mx_stem'), 0.0, 4.0)
    rest = s.max(s.attr('mx_rest'), 0.0)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 1.0)
    u = s.clamp(s.attr('mx_u'), 0.0, 1.0)
    is_d, is_c = s.gt(part, 0.5), s.gt(part, 1.5)
    sc = _pick_n(s, stem, cols)
    star = s.cmix(s.smooth(0.3, 0.9, hit), sc, X(s, k['MX Hot']))
    col = s.cmix(is_c, s.cmix(is_d, star, dust), corec)
    fall = (1.0 - u) * (1.0 - u) * (1.0 - u)
    strength = X(s, k['MX Glow']) * gl * rest * s.mix(is_c, s.mix(is_d, stark, 1.0), fall)
    return _emit_only(t, m, col, strength, palette)


# ------------------------------------------------------------------------------------ HORIZON (Accretion Disc)
def horizon(name, palette='STEEL', glow=1.0):
    """Emission. mx_part 0 the disc and 1 its lensed halo: by mx_u (0 the inner edge) from
    'MX Inner' white-gold to 'MX Mid' orange to 'MX Outer' red, toward 'MX Blue' where Doppler-boosted (mx_dopp),
    streaked along the orbit (a noise turning with mx_flow), strength 'MX Glow' x mx_glow x mx_rest x (0.12 + 1.6
    mx_lvl^0.8) x the streaks x mx_dopp^2 x 'MX Disc Light' (1), plus the kick's flare (mx_hit); 2 the photon ring
    'MX Ring' x mx_rest x 6; 3 the shadow black; 4 the jets 'MX Jet' x mx_rest, streaked; 5 the stars white x mx_rest
    x 3."""
    m = _new(name, 'HORIZON')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.5)
    k = c['knobs']
    s = S(t)
    inner = s.rgb('MX Inner', '#ffe2ae')
    mid = s.rgb('MX Mid', '#ff8424')
    outer = s.rgb('MX Outer', '#9c2410')
    blue = s.rgb('MX Blue', '#d6e4ff')
    ringc = s.rgb('MX Ring', '#fff0c8')
    jetc = s.rgb('MX Jet', '#8a7dff')
    disck = s.val('MX Disc Light', 1.0)
    part = s.attr('mx_part')
    gl = s.max(s.attr('mx_glow'), 0.0)
    lv = s.clamp(s.attr('mx_lvl'), 0.0, 1.5)
    rest = s.max(s.attr('mx_rest'), 0.0)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 6.0)
    u = s.clamp(s.attr('mx_u'), 0.0, 1.0)
    flow = s.attr('mx_flow')
    dopp = s.clamp(s.attr('mx_dopp'), 0.0, 3.0)
    p1, p2, p3, p4, p5 = (s.gt(part, x) for x in (0.5, 1.5, 2.5, 3.5, 4.5))
    is_disc = 1.0 - p2
    is_ring = p2 - p3
    is_hole = p3 - p4
    is_jet = p4 - p5
    hotc = s.cmix(s.smooth(0.0, 0.35, u), inner, s.cmix(s.smooth(0.35, 0.9, u), mid, outer))
    dc = s.cmix(s.clamp((dopp - 1.0) * 1.2, 0.0, 1.0), hotc, blue)
    k_ = 2.2 + u * 1.5
    streak = s.noise(s.vec(s.cos(flow) * k_, s.sin(flow) * k_, u * 14.0), 1.0, 3.0, 0.6)
    st = s.smooth(0.35, 0.75, streak)
    edges = s.smooth(0.0, 0.06, u) * s.smooth(1.0, 0.75, u)
    d_str = rest * (0.12 + s.max(lv, 0.0) ** 0.8 * 1.6) * (0.35 + st * 1.3) * dopp * dopp * edges * disck + hit * edges
    jet_n = s.noise(s.vec(flow * 0.8, u * 3.0, 0.0), 1.0, 2.0, 0.5)
    j_str = rest * (0.06 + s.smooth(0.35, 0.8, jet_n)) * (1.0 - u) ** 2.0 * 1.6
    col = s.cmix(is_disc, s.cmix(is_ring, s.cmix(is_jet, s.rgb('MX Star', '#ffffff'), jetc), ringc), dc)
    strength = X(s, k['MX Glow']) * gl * (is_disc * d_str + is_ring * rest * 6.0 + is_jet * j_str
                                          + p5 * rest * 3.0) * (1.0 - is_hole)
    return _emit_only(t, m, col, strength, palette)


# ------------------------------------------------------------------------------------ KINETIC (Kinetic Rain)
def kinetic(name, palette='STEEL', glow=1.0):
    """mx_part 0, the drops: 'MX Drop Metal' (roughness 0.16, metallic), glowing in 'MX Accent' x 'MX Glow' x mx_glow x
    (mx_lvl^2 x 'MX Drop Light' (0.3) + the kick's wave mx_hit x 0.6); 1, the wires: 'MX Wire' steel; 2, the ceiling:
    black."""
    m = _new(name, 'KINETIC')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.16)
    k = c['knobs']
    s = S(t)
    metal = s.rgb('MX Drop Metal', '#cf9c6c')
    wire = s.rgb('MX Wire', '#3b3e45')
    dropk = s.val('MX Drop Light', 0.3)
    part = s.attr('mx_part')
    gl = s.max(s.attr('mx_glow'), 0.0)
    lv = s.clamp(s.attr('mx_lvl'), 0.0, 1.5)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 2.0)
    is_w, is_c = s.gt(part, 0.5), s.gt(part, 1.5)
    base = s.cmix(is_c, s.cmix(is_w, metal, wire), s.rgb('MX Ceiling', '#050506'))
    rough = s.mix(is_w, 0.09, s.mix(is_c, 0.3, 0.6))
    metallic = s.mix(is_c, 1.0, 0.0)
    em = s.cmix(s.smooth(0.6, 1.3, lv), X(s, k['MX Accent']), X(s, k['MX Hot']))
    strength = X(s, k['MX Glow']) * gl * (lv * lv * dropk + hit * 0.6) * (1.0 - is_w)
    return _lit(t, m, base, rough, 0.0, metallic, em, strength, palette)


# ------------------------------------------------------------------------------------ GLASSWING (Glasswing)
def glasswing(name, palette='STEEL', glow=1.0):
    """For MX Wings (Morpho's twin). The panes of mx_uv clear glass ('MX Glass Pane', alpha 'MX Clear' 0.1, rising
    toward 0.6 at a grazing angle, roughness 0.03, coat 1) with a faint violet film edge-on; the veins between them
    'MX Vein Colour' dark brown ('MX Vein' 0.035 of a pane), glowing in 'MX Accent' amber as the band plays (mx_lvl)
    and on the kick (mx_hit); the margin at the tips (mx_u past 'MX Margin At' 0.78) 'MX Margin' dark brown, an
    'MX Wing Tint' orange band just inside it, a white mark ('MX Spot') across it."""
    m = _new(name, 'GLASSWING')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.03)
    k = c['knobs']
    s = S(t)
    pane = s.rgb('MX Glass Pane', '#f6f8ff')
    vein_c = s.rgb('MX Vein Colour', '#24160d')
    margin_c = s.rgb('MX Margin', '#1a0f09')
    tint_c = s.rgb('MX Wing Tint', '#d9762b')
    spot_c = s.rgb('MX Spot', '#f3eee2')
    film_c = s.rgb('MX Violet', '#7a5cff')
    clear = s.val('MX Clear', 0.06)
    vein_w = s.val('MX Vein', 0.035)
    m_at = s.val('MX Margin At', 0.78)
    gl = s.max(s.attr('mx_glow'), 0.0)
    lv = s.clamp(s.attr('mx_lvl'), 0.0, 1.5)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 4.0)
    u = s.clamp(s.attr('mx_u'), 0.0, 1.0)
    ux, uy, _uz = s.sep(s.vattr('mx_uv'))
    face = s.facing(0.5)
    fx, fy = s.fract(ux) - 0.5, s.fract(uy) - 0.5
    vein = 1.0 - s.smooth(vein_w * 0.5, vein_w, 0.5 - s.max(s.abs(fx), s.abs(fy)))
    margin = s.smooth(m_at, m_at + 0.04, u)
    band = s.smooth(m_at - 0.14, m_at - 0.03, u) * (1.0 - margin)
    sx_ = (s.fract(ux * 1.5) - 0.5) / 0.3
    sy_ = (u - m_at - 0.09) / 0.03
    spot = margin * s.lt(s.sqrt(sx_ * sx_ + sy_ * sy_), 1.0)
    dark = s.clamp(vein + margin, 0.0, 1.0)
    glass = s.cmix(s.clamp((1.0 - face) * (1.0 - face) * 0.7, 0.0, 1.0), pane, film_c)
    glass = s.cmix(band, glass, tint_c)
    base = s.cmix(dark, glass, s.cmix(margin, vein_c, margin_c))
    base = s.cmix(spot, base, spot_c)
    alpha = s.clamp(s.mix(dark + spot, clear + (1.0 - face) * (1.0 - face) * 0.6 + band * 0.45, 1.0), 0.0, 1.0)
    em = s.cmix(s.smooth(0.8, 1.6, lv + hit * 0.5), X(s, k['MX Accent']), X(s, k['MX Hot']))
    strength = X(s, k['MX Glow']) * gl * (vein * (1.0 - margin) * (lv * lv * 0.6 + hit * 0.6) + spot * 0.12)
    return _lit(t, m, base, s.mix(dark, 0.03, 0.4), 1.0, 0.0, em, strength, palette, alpha=alpha)


_REG = (('GLASSWING', glasswing, 'Glasswing', 'Glasswing: a glasswing butterfly\'s clear glass wings, dark veins '
                                              'glowing amber with their band, dark margins'),
        ('KINETIC', kinetic, 'Kinetic', 'Kinetic Rain: polished copper-gold drops on fine wires, glowing faintly as '
                                        'their band plays'),
        ('HORIZON', horizon, 'Horizon', 'Accretion Disc: a black hole\'s disc of hot gas in light, streaked along its '
                                        'orbit, its lensed halo round the shadow'),
        ('GALAXY', galaxy, 'Galaxy', 'Hit Galaxy: each arm\'s stars pure light in its own colour, white-hot as they '
                                     'land, faint dust between'),
        ('TESLA', tesla, 'Tesla', 'Tesla Coil: the arcs pure light in a violet glow, the coil copper, the toroid '
                                  'polished aluminium'),
        ('CHLADNI', chladni, 'Chladni', 'Chladni Plate: pale sand on a black metal plate, the plate glowing faintly '
                                       'where it shakes hardest'),)
for _k, _fn, _lab, _desc in _REG:
    surfaces.BUILDERS[_k] = _fn
    if not any(kk == _k for kk, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab

# (each kind's technique knobs, for Preset Settings' Its Technique)
TECH = {
    'CHLADNI': (('MX Plate Light', 'Plate Light'),),
    'TESLA': (('MX Arc Light', 'Arc Light'), ('MX Turns', 'Windings a Metre')),
    'GALAXY': (('MX Star Light', 'Star Light'),),
    'HORIZON': (('MX Disc Light', 'Disc Light'),),
    'KINETIC': (('MX Drop Light', 'Drop Light'),),
    'GLASSWING': (('MX Clear', 'Clearness'), ('MX Vein', 'Veins'), ('MX Margin At', 'Margin')),
}
for _nm, _lab in (('MX Sand', 'Sand'), ('MX Plate', 'Plate'), ('MX Arc', 'Arcs'), ('MX Copper', 'Copper'),
                  ('MX Toroid', 'Toroid'), ('MX Hall Floor', 'Floor'), ('MX Steel', 'Steel'), ('MX Brass', 'Brass'),
                  ('MX Kick', 'Kick'), ('MX Snare', 'Snare'), ('MX Hats', 'Hats'), ('MX Bass', 'Bass'),
                  ('MX Vocals', 'Vocals'), ('MX Dust', 'Dust'), ('MX Core Light', 'Core'), ('MX Inner', 'Inner Disc'),
                  ('MX Mid', 'Middle Disc'), ('MX Outer', 'Outer Disc'), ('MX Blue', 'Coming Toward You'),
                  ('MX Ring', 'Photon Ring'), ('MX Jet', 'Jets'), ('MX Star', 'Stars'), ('MX Drop Metal', 'Drops'),
                  ('MX Wire', 'Wires'), ('MX Ceiling', 'Ceiling'), ('MX Glass Pane', 'Panes'),
                  ('MX Vein Colour', 'Veins'), ('MX Wing Tint', 'Tint')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_COLORS):
        surfaces.EXTRA_COLORS.append((_nm, _lab))
for _kind, _ks in TECH.items():
    for _nm, _lab in _ks:
        if not any(n == _nm for n, _l in surfaces.EXTRA_VALUES):
            surfaces.EXTRA_VALUES.append((_nm, _lab))
assert bpy  # (bpy: the surfaces' node types)
