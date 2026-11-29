"""v48 Surfaces: for the round-20 Song Machines, written with surfaces_v43's shader math (S / X). Each reads the
attributes its visualizer stores.

  FLIPDISC  Flip Disc: the discs' dark faces satin black, their bright faces in a gradient up the board ('MX On A' at
            the bottom to 'MX On B' at the top) glowing a little, their edges dark metal, glinting 'MX Hot' as they
            turn edge-on; the panel behind matt black
  RIPPLE    Ripple: black glossy water, each crest lit in its source's colour ('MX Kick', 'MX Snare', 'MX Hats', 'MX
            Bass'), a splash white-hot as a drop lands; the falling drops bright; the rim dark metal
  PENLIGHT  Pen Light: pure light - the line in a gradient along the figure ('MX Ink A' to 'MX Ink B'), toward 'MX Hot'
            where it is brightest, the last figure in 'MX Ghost', the beads and the pen white-hot
  IRIS      Iris: the blades dark anodised metal, the faceplate darker, the light behind each iris in its band's colour
            ('MX Iris Low', 'MX Iris Mid', 'MX Iris High' from the lows to the highs), the rings round them flashing
            in it
  GIMBAL    Gimbal: dark polished metal rings ('MX Gimbal Ring'), their LEDs in a gradient from the outside ring in
            ('MX LED Outer' to 'MX LED Inner') with dark gaps between, the whole ring flashing as it turns; brass pins;
            a glowing core
(v48: the iris's and the gimbal's colours have names of their own - 'MX Mid', 'MX Outer', 'MX Inner' and 'MX Ring'
are the Accretion Disc's and others' already, whose labels the panels would have shown)
"""
import math

import bpy

from . import surfaces
from .surfaces import _T, _core, _new  # noqa: F401
from .surfaces_v43 import S, X, _emit_only, _lit  # noqa: F401


def _grad3(s, u, a, b, c):
    """Three colours along u (0 - 1): a, b at the middle, c."""
    return s.cmix(s.smooth(0.5, 1.0, u), s.cmix(s.smooth(0.0, 0.5, u), a, b), c)


# ------------------------------------------------------------------------------------ FLIPDISC (Flip Dots)
def flipdisc(name, palette='STEEL', glow=1.0):
    """mx_part 0, the dark faces: 'MX Off' satin black; 1, the bright faces: 'MX On A' to 'MX On B' up the board by
    mx_u, lit from within x 'MX Glow' x mx_glow x mx_lvl x 'MX On Light' (1); 2, the edges: 'MX Disc Edge' dark metal;
    all three glinting 'MX Hot' x mx_hit (turning edge-on); 3, the panel: 'MX Panel' matt black."""
    m = _new(name, 'FLIPDISC')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.4)
    k = c['knobs']
    s = S(t)
    onk = s.val('MX On Light', 1.0)
    part = s.attr('mx_part')
    gl = s.max(s.attr('mx_glow'), 0.0)
    lv = s.clamp(s.attr('mx_lvl'), 0.0, 20.0)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 20.0)
    u = s.clamp(s.attr('mx_u'), 0.0, 1.0)
    is_on, is_e, is_p = s.eq(part, 1.0), s.gt(part, 1.5), s.gt(part, 2.5)
    on_c = s.cmix(u, s.rgb('MX On A', '#ffb21f'), s.rgb('MX On B', '#ffe39a'))
    base = s.cmix(is_on, s.rgb('MX Off', '#0a0a0c'), on_c)
    base = s.cmix(is_e, base, s.rgb('MX Disc Edge', '#2b2c30'))
    base = s.cmix(is_p, base, s.rgb('MX Panel', '#050506'))
    rough = s.mix(is_on, 0.5, 0.36)
    rough = s.mix(is_e, rough, 0.3)
    rough = s.mix(is_p, rough, 0.75)
    metal = s.mix(is_e, 0.0, 0.7) * (1.0 - is_p)
    g0 = X(s, k['MX Glow']) * gl
    hot = X(s, k['MX Hot'])
    em = s.cmix(s.smooth(0.2, 1.0, hit * (1.0 - is_on)), on_c, hot)
    strength = g0 * (1.0 - is_p) * (is_on * lv * onk + hit * 0.5)
    return _lit(t, m, base, rough, s.mix(is_on, 0.15, 0.4) * (1.0 - is_p), metal, em, strength, palette)


# ------------------------------------------------------------------------------------ RIPPLE (Ripple Tank)
def ripple(name, palette='STEEL', glow=1.0):
    """mx_part 0, the water: 'MX Water' near black, glossy (roughness 0.03, coated), each crest (mx_val, its height a
    share of the Amplitude) glowing in its source's colour by mx_u (0 'MX Kick', 1/3 'MX Snare', 2/3 'MX Hats', 1 'MX
    Bass' - blended) x 'MX Glow' x mx_glow x mx_lvl x 'MX Crest Light' (1), a splash toward 'MX Hot' x mx_hit; 1, the
    rim: 'MX Rim' dark metal; 2, the falling drops: 'MX Drop' glowing x mx_lvl."""
    m = _new(name, 'RIPPLE')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.03)
    k = c['knobs']
    s = S(t)
    crk = s.val('MX Crest Light', 1.0)
    part = s.attr('mx_part')
    gl = s.max(s.attr('mx_glow'), 0.0)
    lv = s.clamp(s.attr('mx_lvl'), 0.0, 50.0)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 50.0)
    val = s.clamp(s.attr('mx_val'), -4.0, 4.0)
    u = s.clamp(s.attr('mx_u'), 0.0, 1.0)
    is_r, is_d = s.gt(part, 0.5), s.gt(part, 1.5)
    kc, sc, hc, bc = (s.rgb('MX Kick', '#ff3a64'), s.rgb('MX Snare', '#33d1ff'), s.rgb('MX Hats', '#ffd24a'),
                      s.rgb('MX Bass', '#8a5cff'))
    src = s.cmix(s.smooth(2.0 / 3.0, 1.0, u), s.cmix(s.smooth(1.0 / 3.0, 2.0 / 3.0, u),
                                                       s.cmix(s.smooth(0.0, 1.0 / 3.0, u), kc, sc), hc), bc)
    hot = X(s, k['MX Hot'])
    g0 = X(s, k['MX Glow']) * gl
    crest = s.smooth(0.3, 1.6, val)
    w_str = g0 * (crest * lv * crk + hit * 0.8)
    em = s.cmix(s.smooth(0.5, 2.5, hit + crest * 0.3), src, hot)
    em = s.cmix(is_d, em, s.rgb('MX Drop', '#f2f6ff'))
    strength = s.mix(is_r, w_str, 0.0)
    strength = s.mix(is_d, strength, g0 * lv)
    base = s.cmix(is_r, s.rgb('MX Water', '#020306'), s.rgb('MX Rim', '#121316'))
    base = s.cmix(is_d, base, s.rgb('MX Drop', '#f2f6ff'))
    rough = s.mix(is_r, X(s, k['MX Roughness']), s.mix(is_d, 0.35, 0.08))
    metal = s.mix(is_r, 0.0, s.mix(is_d, 0.85, 0.0))
    return _lit(t, m, base, rough, s.mix(is_r, 1.0, 0.2), metal, em, strength, palette)


# ------------------------------------------------------------------------------------ PENLIGHT (Harmonograph)
def penlight(name, palette='STEEL', glow=1.0):
    """Pure light. mx_part 0, the line: 'MX Ink A' to 'MX Ink B' along the figure by mx_u, toward 'MX Hot' as mx_lvl
    passes 3; 1, the last figure: 'MX Ghost'; 2, the beads and 3, the pen: toward 'MX Hot' x mx_hit (the newest bead)
    and for the pen. Strength 'MX Glow' x mx_glow x mx_lvl x 'MX Ink Light' (1)."""
    m = _new(name, 'PENLIGHT')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.3)
    k = c['knobs']
    s = S(t)
    ink = s.val('MX Ink Light', 1.0)
    part = s.attr('mx_part')
    gl = s.max(s.attr('mx_glow'), 0.0)
    lv = s.clamp(s.attr('mx_lvl'), 0.0, 200.0)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 1.0)
    u = s.clamp(s.attr('mx_u'), 0.0, 1.0)
    is_g, is_b, is_p = s.eq(part, 1.0), s.gt(part, 1.5), s.gt(part, 2.5)
    hot = X(s, k['MX Hot'])
    col = s.cmix(u, s.rgb('MX Ink A', '#ff7a2e'), s.rgb('MX Ink B', '#39c6ff'))
    col = s.cmix(s.smooth(3.0, 7.0, lv), col, hot)
    col = s.cmix(is_g, col, s.rgb('MX Ghost', '#5a6a8a'))
    col = s.cmix(is_b, col, s.cmix(s.max(hit, is_p), col, hot))
    return _emit_only(t, m, col, X(s, k['MX Glow']) * gl * lv * ink, palette)


# ------------------------------------------------------------------------------------ IRIS (Iris Wall)
def iris(name, palette='STEEL', glow=1.0):
    """mx_part 0, the blades: 'MX Blade' dark anodised metal (roughness 0.3); 1, the faceplate: 'MX Plate' darker,
    rougher; 2, the lights behind: their band's colour by mx_u ('MX Iris Low', 'MX Iris Mid', 'MX Iris High') x 'MX
    Glow' x mx_glow x mx_lvl x 'MX Light' (1), toward 'MX Hot' when loud; 3, the rings: dark metal glowing in the
    band's colour x (mx_lvl + mx_hit). v49, the Lens Detail's parts: 4, the barrel: 'MX Barrel' machined metal; 5, the
    glass's reflections: a soft white crescent and the coating's violet one ('MX Coating', mx_val 1); 6, the f-stop
    marks and the index dot: 'MX Marks' paint, the dot lit like the light (x mx_lvl + mx_hit); with mx_lens 1 the
    blades lighter toward their outer ends (mx_age: 0 at the opening's edge), their edges at the opening lit warm by
    the light through it, their side edges catching a line of light (mx_hit near 1: the seams sweeping round), and the
    light shows the inner elements' rings (mx_val its radius), hottest in the middle. Without mx_lens (round 20's wall)
    every part is as it was."""
    m = _new(name, 'IRIS')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.3)
    k = c['knobs']
    s = S(t)
    lk = s.val('MX Light', 1.0)
    part = s.attr('mx_part')
    gl = s.max(s.attr('mx_glow'), 0.0)
    lv = s.clamp(s.attr('mx_lvl'), 0.0, 50.0)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 50.0)
    u = s.clamp(s.attr('mx_u'), 0.0, 1.0)
    lens = s.clamp(s.attr('mx_lens'), 0.0, 1.0)
    rad = s.clamp(s.attr('mx_val'), 0.0, 1.0)
    is_p, is_l, is_r = s.eq(part, 1.0), s.eq(part, 2.0), s.eq(part, 3.0)
    is_m, is_g, is_k = s.eq(part, 4.0), s.eq(part, 5.0), s.eq(part, 6.0)
    band = _grad3(s, u, s.rgb('MX Iris Low', '#ff4a1f'), s.rgb('MX Iris Mid', '#ffc23a'),
                  s.rgb('MX Iris High', '#3ac2ff'))
    hot = X(s, k['MX Hot'])
    g0 = X(s, k['MX Glow']) * gl
    is_b = s.eq(part, 0.0) * lens
    age = s.clamp(s.attr('mx_age'), 0.0, 1.0)
    blade = s.rgb('MX Blade', '#1b1c21')
    blade = s.cmix(is_b, blade, s.cscale(blade, 0.6 + 0.9 * age))
    base = s.cmix(is_p, blade, s.rgb('MX Plate', '#0b0b0d'))
    base = s.cmix(is_l, base, band)
    base = s.cmix(is_r, base, s.rgb('MX Ring Base', '#141418'))
    base = s.cmix(is_m, base, s.rgb('MX Barrel', '#2a2b30'))
    base = s.cmix(is_g, base, s.rgb('MX Glass', '#05060a'))
    base = s.cmix(is_k, base, s.rgb('MX Marks', '#d9d4c8'))
    rough = s.mix(is_p, 0.3, 0.5)
    rough = s.mix(is_l, rough, 0.5)
    rough = s.mix(is_r, rough, 0.25)
    rough = s.mix(is_m, rough, 0.3)
    rough = s.mix(is_g, rough, 0.03)
    rough = s.mix(is_k, rough, 0.55)
    metal = s.mix(is_l, s.mix(is_p, 0.9, 0.6), 0.0)
    metal = s.mix(is_g + is_k, s.mix(is_m, metal, 0.88), 0.0)
    coat = s.mix(is_g, s.mix(is_p, 0.3, 0.0), 1.0)
    # (the light's inner rings and hot middle, with mx_lens only)
    rings = (0.86 + 0.14 * s.cos(rad * (2.0 * math.pi * 4.5)) * s.cos(rad * (2.0 * math.pi * 4.5))) * \
        (1.0 + 0.9 * (1.0 - rad) * (1.0 - rad))
    lens_l = s.mix(lens * is_l, 1.0, rings)
    em = s.cmix(s.smooth(1.5, 4.0, lv * is_l + hit * is_r), band, hot)
    # (the blades' warm edge at the opening and their seams; the glass's crescents)
    rim = is_b * lv * s.exp(age * -26.0) * 0.4
    seam = is_b * s.smooth(0.95, 0.995, hit) * (0.06 + 0.3 * lv)
    em = s.cmix(is_g, em, s.cmix(s.clamp(s.attr('mx_val'), 0.0, 1.0), hot, s.rgb('MX Coating', '#7a4cff')))
    strength = g0 * (is_l * lv * lk * lens_l + is_r * (lv + hit) + is_k * (lv + hit) + rim + seam) + is_g * 0.5 * g0
    return _lit(t, m, base, rough, coat, metal, em, strength, palette)


# ------------------------------------------------------------------------------------ GIMBAL (Gimbal)
def gimbal(name, palette='STEEL', glow=1.0):
    """mx_part 0, the rings: 'MX Gimbal Ring' dark polished metal; their LEDs (mx_val: across an LED, 0 - 1, dark at
    its ends) in 'MX LED Outer' to 'MX LED Inner' by mx_u (the ring), x 'MX Glow' x mx_glow x mx_lvl x 'MX LED Light'
    (1); the whole ring flashing in its colour toward 'MX Hot' x mx_hit (its step); 1, the pins: 'MX Brass'; 2, the
    core: 'MX Core' glowing x mx_lvl."""
    m = _new(name, 'GIMBAL')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.25)
    k = c['knobs']
    s = S(t)
    ledk = s.val('MX LED Light', 1.0)
    part = s.attr('mx_part')
    gl = s.max(s.attr('mx_glow'), 0.0)
    lv = s.clamp(s.attr('mx_lvl'), 0.0, 50.0)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 50.0)
    val = s.clamp(s.attr('mx_val'), 0.0, 1.0)
    u = s.clamp(s.attr('mx_u'), 0.0, 1.0)
    is_p, is_c = s.eq(part, 1.0), s.gt(part, 1.5)
    rc = s.cmix(u, s.rgb('MX LED Outer', '#ff6a2a'), s.rgb('MX LED Inner', '#39d2ff'))
    led = s.smooth(0.1, 0.2, val) * (1.0 - s.smooth(0.8, 0.9, val))
    hot = X(s, k['MX Hot'])
    g0 = X(s, k['MX Glow']) * gl
    ring_str = g0 * (lv * led * ledk + hit * 0.35)
    em = s.cmix(s.smooth(1.0, 3.0, hit), rc, hot)
    em = s.cmix(is_c, em, s.rgb('MX Core', '#ffe0b0'))
    strength = s.mix(is_p, ring_str, 0.0)
    strength = s.mix(is_c, strength, g0 * lv)
    base = s.cmix(is_p, s.rgb('MX Gimbal Ring', '#25272c'), s.rgb('MX Brass', '#c49a4c'))
    base = s.cmix(is_c, base, s.rgb('MX Core', '#ffe0b0'))
    rough = s.mix(is_p, X(s, k['MX Roughness']), 0.22)
    rough = s.mix(is_c, rough, 0.1)
    metal = s.mix(is_c, 1.0, 0.0)
    return _lit(t, m, base, rough, s.mix(is_c, 0.5, 1.0), metal, em, strength, palette)


_REG = (('FLIPDISC', flipdisc, 'Flip Disc', 'Flip Dots: satin black discs, bright faces in a gradient up the board, '
                                            'glinting as they turn'),
        ('RIPPLE', ripple, 'Ripple', 'Ripple Tank: black glossy water, the crests lit in their drums\' colours'),
        ('PENLIGHT', penlight, 'Pen Light', 'Harmonograph: pure light, a gradient along the figure'),
        ('IRIS', iris, 'Iris', 'Iris Wall: dark anodised blades and faceplate, the light behind in its band\'s '
                               'colour'),
        ('GIMBAL', gimbal, 'Gimbal', 'Gimbal: dark polished rings with LEDs, brass pins, a glowing core'),)
for _k, _fn, _lab, _desc in _REG:
    surfaces.BUILDERS[_k] = _fn
    if not any(kk == _k for kk, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab

# (each kind's technique knobs, for Preset Settings' Its Technique)
TECH = {
    'FLIPDISC': (('MX On Light', 'On Light'),),
    'RIPPLE': (('MX Crest Light', 'Crest Light'),),
    'PENLIGHT': (('MX Ink Light', 'Ink Light'),),
    'IRIS': (('MX Light', 'Light'),),
    'GIMBAL': (('MX LED Light', 'LED Light'),),
}
for _nm, _lab in (('MX On A', 'Bright Faces (Bottom)'), ('MX On B', 'Bright Faces (Top)'), ('MX Off', 'Dark Faces'),
                  ('MX Disc Edge', 'Disc Edges'), ('MX Panel', 'Panel'), ('MX Water', 'Water'), ('MX Rim', 'Rim'),
                  ('MX Drop', 'Drops'), ('MX Ink A', 'Ink (Start)'), ('MX Ink B', 'Ink (End)'),
                  ('MX Ghost', 'Last Figure'), ('MX Blade', 'Blades'), ('MX Plate', 'Faceplate'),
                  ('MX Iris Low', 'Lows'), ('MX Iris Mid', 'Mids'), ('MX Iris High', 'Highs'),
                  ('MX Ring Base', 'Rings'), ('MX Gimbal Ring', 'Rings'), ('MX LED Outer', 'LEDs (Outer)'),
                  ('MX LED Inner', 'LEDs (Inner)'),
                  ('MX Core', 'Core'), ('MX Barrel', 'Barrel'), ('MX Glass', 'Glass'), ('MX Marks', 'Marks'),
                  ('MX Coating', 'Lens Coating')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_COLORS):
        surfaces.EXTRA_COLORS.append((_nm, _lab))
for _kind, _ks in TECH.items():
    for _nm, _lab in _ks:
        if not any(n == _nm for n, _l in surfaces.EXTRA_VALUES):
            surfaces.EXTRA_VALUES.append((_nm, _lab))
assert bpy  # (bpy: the surfaces' node types)
