"""v47 Surfaces: for the round-19 Song Machines, written with surfaces_v43's shader math (S / X). Each reads the
attributes its visualizer stores.

  PENDULUM  Pendulum: the bobs polished steel lit from within, a gradient along the row ('MX Row A' at the long end
            to 'MX Row B' at the short), toward white as they flare through the bottom; fine steel strings; their
            trails pure light; the beam and stands dark brushed steel
  PIPEDREAM Pipe Dream: Animusic's machine - lacquered drum shells, white heads lighting in their instrument's colour
            on the hit, a brass hi-hat, rosewood marimba bars glowing as a ball lands, copper pipes whose mouths
            flash as they throw, chrome balls trailing light in their instrument's colour, a dark glossy stage
  BEATCUBE  Beat Cube: black plastic cubelets, the six classic sticker colours lit from within by their band, the
            turning slice brighter, the whole cube flashing as it comes back whole
  SPEAKER   Speaker: black cabinets and baffles, matt paper cones with glossy dust caps, rubber surrounds and steel
            rims, the horns black, the rings of light round them in 'MX Ring Low' (the subs) to 'MX Ring High' (the
            horns), the dust pale and catching the light
"""
import bpy

from . import surfaces
from .surfaces import _T, _core, _new  # noqa: F401
from .surfaces_v43 import S, X, _emit_only, _lit  # noqa: F401
from .surfaces_v46 import _pick_n


# ------------------------------------------------------------------------------------ PENDULUM (Pendulum Wave)
def pendulum(name, palette='STEEL', glow=1.0):
    """mx_part 0, the bobs: 'MX Bob' polished steel (roughness 0.12, metallic), glowing in the row's colour by mx_u
    ('MX Row A' to 'MX Row B'), toward 'MX Hot' as mx_val (passing the bottom) and mx_hit (the kick, lining up) rise,
    strength 'MX Glow' x mx_glow x (mx_lvl^1.5 x 'MX Bob Light' (2.5) + mx_val + 0.8 mx_hit); 1, the strings: steel,
    the faintest glow of their bob's colour; 2, the trails: light in the row's colour x mx_lvl x (1 - mx_age), plus
    the lining-up flash; 3, the frame: 'MX Frame' brushed steel; 4, the floor: 'MX Stage Floor', satin black."""
    m = _new(name, 'PENDULUM')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.12)
    k = c['knobs']
    s = S(t)
    row_a = s.rgb('MX Row A', '#ff7a2e')
    row_b = s.rgb('MX Row B', '#2ec8ff')
    bob = s.rgb('MX Bob', '#d7dbe2')
    frame = s.rgb('MX Frame', '#24272c')
    bobk = s.val('MX Bob Light', 2.5)
    part = s.attr('mx_part')
    gl = s.max(s.attr('mx_glow'), 0.0)
    lv = s.clamp(s.attr('mx_lvl'), 0.0, 3.0)
    val = s.clamp(s.attr('mx_val'), 0.0, 10.0)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 20.0)
    age = s.clamp(s.attr('mx_age'), 0.0, 1.0)
    u = s.clamp(s.attr('mx_u'), 0.0, 1.0)
    is_s, is_t, is_f, is_g = s.gt(part, 0.5), s.gt(part, 1.5), s.gt(part, 2.5), s.gt(part, 3.5)
    rowc = s.cmix(u, row_a, row_b)
    em = s.cmix(s.smooth(0.6, 2.4, val + hit * 0.5 + lv), rowc, X(s, k['MX Hot']))
    g0 = X(s, k['MX Glow']) * gl
    bob_str = (lv * s.sqrt(lv) * bobk + val + hit * 0.8)
    str_str = lv * 0.12
    tr_str = lv * (1.0 - age) * 1.6 + hit * 0.4
    strength = g0 * s.mix(is_f, s.mix(is_t, s.mix(is_s, bob_str, str_str), tr_str), 0.0)
    base = s.cmix(is_f, s.cmix(is_t, s.cmix(is_s, bob, s.rgb('MX String', '#8d939c')), s.rgb('MX Trail Base',
                                                                                            '#000000')), frame)
    base = s.cmix(is_g, base, s.rgb('MX Stage Floor', '#0b0b0d'))
    rough = s.mix(is_g, s.mix(is_f, s.mix(is_s, 0.12, 0.3), 0.38), 0.45)
    metal = s.mix(is_g, s.mix(is_t, 1.0, s.mix(is_f, 0.0, 1.0)), 0.0)
    # (v48: 'MX Trail Fade' - the trails pure light, see-through where they are dim, not a sheen; 0 as v47)
    tf = s.val('MX Trail Fade', 0.0)
    tr_a = s.clamp(g0 * tr_str * 2.0, 0.0, 1.0)
    alpha = 1.0 - is_t * (1.0 - is_f) * tf * (1.0 - tr_a)
    return _lit(t, m, base, rough, 0.0, metal, em, strength, palette, alpha=alpha)


# ------------------------------------------------------------------------------------ PIPEDREAM (Pipe Dream)
def pipedream(name, palette='STEEL', glow=1.0):
    """By mx_u each instrument's colour: 'MX Kick', 'MX Snare', 'MX Hats', 'MX Bass'. mx_part 0, the drum shells:
    lacquer in their colour (x 0.4, coated); 1, the heads: 'MX Head' white, lighting in their colour x mx_hit; 2, the
    metal: chrome; 3, the hi-hat: 'MX Brass', flashing x mx_hit; 4, the pipes: 'MX Copper', their mouths flashing
    'MX Hot' x mx_hit; 5, the balls: chrome glowing in their colour x (mx_lvl x 0.4 + mx_hit), white-hot on the hit;
    6, their trails: light x mx_lvl; 7, the marimba: 'MX Rosewood', glowing 'MX Bass' x mx_hit; 8, the stage: 'MX
    Stage', glossy black. Strengths x 'MX Glow' x mx_glow x 'MX Hit Light' (1.5) for the flashes."""
    m = _new(name, 'PIPEDREAM')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.2)
    k = c['knobs']
    s = S(t)
    cols = [s.rgb(nm, hx) for nm, hx in (('MX Kick', '#ff3d6e'), ('MX Snare', '#3ad8ff'), ('MX Hats', '#ffd24a'),
                                         ('MX Bass', '#a46bff'))]
    hitk = s.val('MX Hit Light', 1.5)
    part = s.attr('mx_part')
    gl = s.max(s.attr('mx_glow'), 0.0)
    lv = s.clamp(s.attr('mx_lvl'), 0.0, 10.0)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 20.0)
    u = s.clamp(s.attr('mx_u'), 0.0, 1.0)
    ic = _pick_n(s, u * 3.0, cols)
    p = [s.gt(part, i + 0.5) for i in range(8)]       # (p[i]: the part is past i)
    hot = X(s, k['MX Hot'])
    chrome = s.rgb('MX Chrome', '#cfd2d8')
    base = s.cscale(ic, 0.4)
    base = s.cmix(p[0], base, s.rgb('MX Head', '#e9e5da'))
    base = s.cmix(p[1], base, chrome)
    base = s.cmix(p[2], base, s.rgb('MX Brass', '#d6a84a'))
    base = s.cmix(p[3], base, s.rgb('MX Copper', '#c57a4a'))
    base = s.cmix(p[4], base, chrome)
    base = s.cmix(p[5], base, s.rgb('MX Trail Base', '#000000'))
    base = s.cmix(p[6], base, s.rgb('MX Rosewood', '#4e2418'))
    base = s.cmix(p[7], base, s.rgb('MX Stage', '#141418'))
    rough = s.mix(p[0], 0.12, s.mix(p[1], 0.45, s.mix(p[2], 0.14, s.mix(p[3], 0.24, s.mix(
        p[4], 0.32, s.mix(p[5], 0.05, s.mix(p[6], 0.5, s.mix(p[7], 0.42, 0.62))))))))
    metal = s.mix(p[1], 0.0, s.mix(p[3], 1.0, s.mix(p[4], 0.55, s.mix(p[5], 1.0, 0.0))))
    coat = s.mix(p[0], 1.0, s.mix(p[7], 0.0, 0.6))
    em_col = s.cmix(s.smooth(0.8, 2.5, hit), ic, hot)
    em_col = s.cmix(s.gt(part, 3.5) * s.lt(part, 4.5), em_col, hot)              # (a pipe's flash: white-hot)
    g0 = X(s, k['MX Glow']) * gl
    strength = s.mix(p[0], 0.0, hit * hitk)                                       # (the heads ... the pipes)
    strength = s.mix(p[4], strength, lv * 0.4 + hit * hitk)                       # (the balls)
    strength = s.mix(p[5], strength, lv * 1.6)                                    # (their trails)
    strength = s.mix(p[6], strength, hit * hitk)                                  # (the marimba)
    strength = s.mix(p[7], strength, 0.0)
    return _lit(t, m, base, rough, coat, metal, em_col, strength * g0, palette)


# ------------------------------------------------------------------------------------ BEATCUBE (Beat Cube)
def beatcube(name, palette='STEEL', glow=1.0):
    """mx_part 0, the cubelets: 'MX Body' black plastic (roughness 0.22, coated); 1, the stickers: by mx_val the six
    classic colours ('MX Right' red, 'MX Left' orange, 'MX Back' blue, 'MX Front' green, 'MX Top' white, 'MX Bottom'
    yellow), satin, lit from within x 'MX Glow' x mx_glow x (mx_lvl x 'MX Sticker Light' (1.2) + mx_hit), toward
    'MX Hot' as they flash."""
    m = _new(name, 'BEATCUBE')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.22)
    k = c['knobs']
    s = S(t)
    cols = [s.rgb(nm, hx) for nm, hx in (('MX Right', '#d8202e'), ('MX Left', '#ff7400'), ('MX Back', '#1f5fe0'),
                                         ('MX Front', '#12a84c'), ('MX Top', '#f1f1ee'), ('MX Bottom', '#ffd300'))]
    stk = s.val('MX Sticker Light', 1.2)
    part = s.attr('mx_part')
    gl = s.max(s.attr('mx_glow'), 0.0)
    lv = s.clamp(s.attr('mx_lvl'), 0.0, 4.0)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 20.0)
    idx = s.clamp(s.attr('mx_val'), 0.0, 5.0)
    is_s = s.gt(part, 0.5)
    sc = _pick_n(s, idx, cols)
    base = s.cmix(is_s, s.rgb('MX Body', '#09090b'), sc)
    em = s.cmix(s.smooth(1.2, 3.0, hit), sc, X(s, k['MX Hot']))
    strength = X(s, k['MX Glow']) * gl * (lv * stk + hit * 0.6) * is_s
    return _lit(t, m, base, s.mix(is_s, 0.22, 0.32), s.mix(is_s, 0.7, 0.2), 0.0, em, strength, palette)


# ------------------------------------------------------------------------------------ SPEAKER (Speaker Wall)
def speaker(name, palette='STEEL', glow=1.0):
    """mx_part 0, the cabinets and baffles: 'MX Cabinet' black (roughness 0.75); 1, the cones by mx_u (r across
    them): the dust cap glossy 'MX Cap', the cone 'MX Paper' matt with faint rings, the surround 'MX Rubber', the
    rim steel; 2, the stage: 'MX Stage'; 3, the rings: light, 'MX Ring Low' at the subs to 'MX Ring High' at the
    horns by mx_u, x 'MX Glow' x mx_glow x mx_hit x 'MX Ring Light' (1); 4, the dust: 'MX Dust' pale, a faint glow
    of 'MX Accent' x mx_lvl."""
    m = _new(name, 'SPEAKER')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.6)
    k = c['knobs']
    s = S(t)
    ringk = s.val('MX Ring Light', 1.0)
    part = s.attr('mx_part')
    gl = s.max(s.attr('mx_glow'), 0.0)
    lv = s.clamp(s.attr('mx_lvl'), 0.0, 10.0)
    hit = s.clamp(s.attr('mx_hit'), 0.0, 50.0)
    u = s.clamp(s.attr('mx_u'), 0.0, 1.0)
    is_c, is_f, is_r, is_d = s.gt(part, 0.5), s.gt(part, 1.5), s.gt(part, 2.5), s.gt(part, 3.5)
    in_cone, in_surr, in_rim = s.gt(u, 0.24), s.gt(u, 0.84), s.gt(u, 0.97)
    rings = 0.92 + 0.08 * s.sin(u * 260.0)                  # (the paper's faint pressed rings)
    paper = s.cscale(s.rgb('MX Paper', '#141416'), rings)
    cone = s.cmix(in_cone, s.rgb('MX Cap', '#1d1e22'), paper)
    cone = s.cmix(in_surr, cone, s.rgb('MX Rubber', '#09090a'))
    cone = s.cmix(in_rim, cone, s.rgb('MX Rim', '#6c7077'))
    c_rough = s.mix(in_cone, 0.18, s.mix(in_surr, 0.78, s.mix(in_rim, 0.42, 0.3)))
    c_metal = s.mix(in_rim, 0.0, 1.0)
    ringc = s.cmix(u, s.rgb('MX Ring Low', '#ff3a2a'), s.rgb('MX Ring High', '#36cfff'))
    base = s.cmix(is_c, s.rgb('MX Cabinet', '#08080a'), cone)
    base = s.cmix(is_f, base, s.rgb('MX Stage', '#0b0b0c'))
    base = s.cmix(is_r, base, s.rgb('MX Ring Base', '#000000'))
    base = s.cmix(is_d, base, s.rgb('MX Dust', '#d8cfc0'))
    rough = s.mix(is_c, 0.85, s.mix(is_f, c_rough, s.mix(is_r, 0.35, s.mix(is_d, 0.3, 0.9))))
    metal = s.mix(is_c, 0.0, s.mix(is_f, c_metal, 0.0))
    em = s.cmix(is_d, ringc, X(s, k['MX Accent']))
    g0 = X(s, k['MX Glow']) * gl
    strength = g0 * s.mix(is_d, hit * ringk * is_r, lv * 0.5)
    return _lit(t, m, base, rough, 0.0, metal, em, strength, palette)


_REG = (('PENDULUM', pendulum, 'Pendulum', 'Pendulum Wave: polished bobs lit from within in a gradient along the row, '
                                           'trailing light'),
        ('PIPEDREAM', pipedream, 'Pipe Dream', 'Pipe Dream: lacquered drums, a brass hi-hat, a rosewood marimba, '
                                               'copper pipes, chrome balls trailing light'),
        ('BEATCUBE', beatcube, 'Beat Cube', 'Beat Cube: black plastic cubelets, the six sticker colours lit from '
                                            'within'),
        ('SPEAKER', speaker, 'Speaker', 'Speaker Wall: black cabinets, paper cones, rubber surrounds, rings of light, '
                                        'pale dust'),)
for _k, _fn, _lab, _desc in _REG:
    surfaces.BUILDERS[_k] = _fn
    if not any(kk == _k for kk, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab

# (each kind's technique knobs, for Preset Settings' Its Technique)
TECH = {
    'PENDULUM': (('MX Bob Light', 'Bob Light'), ('MX Trail Fade', 'Trail Fade')),
    'PIPEDREAM': (('MX Hit Light', 'Hit Light'),),
    'BEATCUBE': (('MX Sticker Light', 'Sticker Light'),),
    'SPEAKER': (('MX Ring Light', 'Ring Light'),),
}
for _nm, _lab in (('MX Row A', 'Long End'), ('MX Row B', 'Short End'), ('MX Bob', 'Bobs'), ('MX Frame', 'Frame'),
                  ('MX Stage Floor', 'Floor'),
                  ('MX String', 'Strings'), ('MX Head', 'Drum Heads'), ('MX Chrome', 'Chrome'), ('MX Brass', 'Brass'),
                  ('MX Copper', 'Pipes'), ('MX Rosewood', 'Marimba'), ('MX Stage', 'Stage'), ('MX Body', 'Cubelets'),
                  ('MX Right', 'Right'), ('MX Left', 'Left'), ('MX Back', 'Back'), ('MX Front', 'Front'),
                  ('MX Top', 'Top'), ('MX Bottom', 'Bottom'), ('MX Cabinet', 'Cabinets'), ('MX Paper', 'Cones'),
                  ('MX Cap', 'Dust Caps'), ('MX Rubber', 'Surrounds'), ('MX Rim', 'Rims'),
                  ('MX Ring Low', 'Rings (Subs)'), ('MX Ring High', 'Rings (Horns)'), ('MX Dust', 'Dust')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_COLORS):
        surfaces.EXTRA_COLORS.append((_nm, _lab))
for _kind, _ks in TECH.items():
    for _nm, _lab in _ks:
        if not any(n == _nm for n, _l in surfaces.EXTRA_VALUES):
            surfaces.EXTRA_VALUES.append((_nm, _lab))
assert bpy  # (bpy: the surfaces' node types)
