"""v35 surfaces, registered with surfaces.py (its KINDS, LABEL and BUILDERS), for the Looks of the artists studied
least (groups_v35.py):

  FUSION     Neb Motion's fusion core (MX FusionCore), by mx_part: the plates (0) dark crackled metal ('MX Metal'),
             the cracks glinting the accent faintly as the plate glows; the rims (1) pure light, accent -> hot by the
             music; the core (2) boiling plasma - 4D noise turning with mx_core.x - in 'MX Core' going white-hot
             ('MX Hot') where it boils, broken into holes as deep as mx_core.y (the snare breaking it)
  HAIRLIGHT  Cinematic Cookie's light tunnel (MX HairTunnel): the hairs (0) a pale grey-white ('MX Hair') lit by the
             set and glowing faintly in their own colour, the tips (mx_tip) glowing accent -> hot by mx_glow; the disc
             at the end (1) pure white ('MX Disc') x mx_glow
  CATHEDRAL  Eduard_ov's G6 hall (MX LEDCathedral), by mx_part: dark stone (0, 'MX Stone'), the glowing outlines (1),
             the LED wall's pixels (2: black glass, lit accent -> hot), the black mirror floor (3, 'MX Mirror' at
             'MX Floor Rough'), the sparks (4, 'MX Spark' going white-hot)
  SHAFT      Max Hay's industrial shaft (MX Shaft), by mx_part: riveted panels (0) of grimy steel streaked with rust
             ('MX Steel', 'MX Rust') - their seams and rivets on mx_uv, the rust running down the shaft - lit by the
             cage lamps near them (mx_lamp x 'MX Lamp' x 'MX Lamp Light'); dark painted steel (1, 'MX Paint'); the
             lamps (2, 'MX Lamp' x mx_glow); the opening at the top (3, 'MX Sky' x mx_glow)
  DUNGEON    XVNI's dungeon (MX Dungeon), by mx_part: stone blocks (0) on mx_uv with dark mortar and grime ('MX Stone'),
             a wet floor of flagstones (1) with puddles that mirror the flames ('MX Wet'), dressed stone ribs (2), iron
             (3), the flames (4, 'MX Torch' -> 'MX Hot'); the stone lit by the torches near it (mx_lamp x 'MX Torch' x
             'MX Torch Light')
"""
from . import surfaces
from .surfaces import _T, _core, _new, _rgb, _value
from .surfaces_v33b import _P, _done, _sel, _self


def _voronoi(P, vec, scale, feature='F1'):
    vo = P.node('ShaderNodeTexVoronoi', feature=feature)
    P.t.link(vec, vo.inputs['Vector'])
    vo.inputs['Scale'].default_value = scale
    return vo


def _noise4(P, vec, w, scale, detail=2.0):
    n = P.node('ShaderNodeTexNoise', noise_dimensions='4D')
    P.t.link(vec, n.inputs['Vector'])
    P.t.link(w, n.inputs['W'])
    n.inputs['Scale'].default_value = scale
    n.inputs['Detail'].default_value = detail
    return n.outputs['Fac']


def _grey(P, v):
    return P.comb(v, v, v)


# ------------------------------------------------------------------------------------ FUSION (Neb Motion)
def fusion(name, palette='EMBER', glow=1.0):
    m = _new(name, 'FUSION')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.3, fade=0.0, rough=0.34)
    k = c['knobs']
    P = _P(t)
    metal = _rgb(t, 'MX Metal', '#2a2d33', P.loc())
    core = _rgb(t, 'MX Core', '#ff7a1a', P.loc())
    crk = _value(t, 'MX Crackle', 1.0, P.loc())
    part, gl = P.attr('mx_part'), P.attr('mx_glow')
    tm, diss, _beat = P.sep(P.vattr('mx_core'))
    o = P.obj()
    # (the plates: dark metal crazed with cracks - a Voronoi's edges - the cracks glinting as the plate glows)
    vo = _voronoi(P, o, 7.0, 'DISTANCE_TO_EDGE')
    crack = P.m('SUBTRACT', 1.0, P.ss(vo.outputs['Distance'], 0.0, 0.035))
    nz = P.noise(o, 12.0, 8.0)
    plate = P.mix(P.madd(nz, 0.8, -0.15), P.mix(0.5, metal, (0.0, 0.0, 0.0, 1.0)), metal)
    plate = P.mix(P.m('MULTIPLY', crack, crk), plate, (0.006, 0.006, 0.007, 1.0))
    s_plate = P.m('MULTIPLY', P.m('MULTIPLY', crack, crk), P.m('MULTIPLY', P.m('MULTIPLY', gl, k['MX Glow']), 0.06))
    # (the core: two 4D noises turning with time - one its heat, one its holes, the holes as deep as mx_core.y)
    heat = P.ss(_noise4(P, o, tm, 2.4, 3.0), 0.32, 0.72)
    holes = _noise4(P, o, P.madd(tm, 1.7, 3.1), 4.2, 2.0)
    solid = P.ss(holes, P.m('SUBTRACT', diss, 0.035), P.m('ADD', diss, 0.035))
    ccol = P.mix(heat, core, k['MX Hot'])
    s_core = P.m('MULTIPLY', gl, P.madd(heat, 1.3, 0.35))
    s_rim = P.m('MULTIPLY', gl, k['MX Glow'])
    base = _sel(P, part, [(1, (0.0, 0.0, 0.0, 1.0)), (2, (0.0, 0.0, 0.0, 1.0))], plate)
    ecol = _sel(P, part, [(1, c['color']), (2, ccol)], k['MX Accent'])
    s = _self(P, part, [(1, s_rim), (2, s_core)], s_plate)
    rough = _self(P, part, [(1, 1.0), (2, 1.0)], P.madd(nz, 0.35, 0.22))
    metal_w = _self(P, part, [(1, 0.0), (2, 0.0)], 0.85)
    b = P.bsdf(base, rough, ecol, s, metal=metal_w, spec=0.5)
    t.link(_self(P, part, [(2, solid)], 1.0), b.inputs['Alpha'])
    m.surface_render_method = 'DITHERED'
    return _done(m, palette)


# ------------------------------------------------------------------------------------ HAIRLIGHT (Cinematic Cookie)
def hair_light(name, palette='STEEL', glow=1.0):
    m = _new(name, 'HAIRLIGHT')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.2, fade=0.0, rough=0.42)
    k = c['knobs']
    P = _P(t)
    hair = _rgb(t, 'MX Hair', '#b9c0c9', P.loc())
    disc = _rgb(t, 'MX Disc', '#ffffff', P.loc())
    part, gl, tip = P.attr('mx_part'), P.attr('mx_glow'), P.attr('mx_tip')
    is_disc = P.cmp(part, 1)
    base = P.mix(is_disc, hair, (0.0, 0.0, 0.0, 1.0))
    ecol = P.mix(is_disc, P.mix(P.ss(tip, 0.0, 0.25), hair, c['color']), disc)
    s = P.m('MULTIPLY', gl, P.madd(is_disc, P.m('SUBTRACT', 1.0, k['MX Glow']), k['MX Glow']))
    P.bsdf(base, k['MX Roughness'], ecol, s, spec=0.45)
    return _done(m, palette)


# ------------------------------------------------------------------------------------ CATHEDRAL (Eduard_ov)
def cathedral(name, palette='BLOOD', glow=1.0):
    m = _new(name, 'CATHEDRAL')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.72)
    k = c['knobs']
    P = _P(t)
    stone = _rgb(t, 'MX Stone', '#1c1c20', P.loc())
    floor = _rgb(t, 'MX Mirror', '#040405', P.loc())
    spark = _rgb(t, 'MX Spark', '#ffb547', P.loc())
    frough = _value(t, 'MX Floor Rough', 0.05, P.loc())
    part, gl, val, age = P.attr('mx_part'), P.attr('mx_glow'), P.attr('mx_val'), P.attr('mx_age')
    o = P.obj()
    nz = P.noise(o, 3.0, 8.0)
    st = P.mix(P.madd(nz, 0.9, -0.2), P.mix(0.55, stone, (0.0, 0.0, 0.0, 1.0)), stone)
    s_line = P.m('MULTIPLY', gl, k['MX Glow'])
    pix = P.mix(P.m('MINIMUM', P.m('MULTIPLY', val, 1.4), 1.0), k['MX Accent'], k['MX Hot'])
    spk = P.mix(P.m('SUBTRACT', 1.0, age), spark, k['MX Hot'])
    base = _sel(P, part, [(1, (0.0, 0.0, 0.0, 1.0)), (2, (0.008, 0.008, 0.009, 1.0)), (3, floor),
                          (4, (0.0, 0.0, 0.0, 1.0))], st)
    ecol = _sel(P, part, [(2, pix), (4, spk)], c['color'])
    s = _self(P, part, [(1, s_line), (2, s_line), (4, gl)], 0.0)
    rough = _self(P, part, [(2, 0.25), (3, frough)], k['MX Roughness'])
    P.bsdf(base, rough, ecol, s, spec=0.5)
    return _done(m, palette)


# ------------------------------------------------------------------------------------ SHAFT (Max Hay)
def shaft(name, palette='EMBER', glow=1.0):
    m = _new(name, 'SHAFT')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.62)
    k = c['knobs']
    P = _P(t)
    steel = _rgb(t, 'MX Steel', '#4a4c4d', P.loc())
    rust = _rgb(t, 'MX Rust', '#4b3324', P.loc())
    paint = _rgb(t, 'MX Paint', '#23272a', P.loc())
    lamp = _rgb(t, 'MX Lamp', '#ffb062', P.loc())
    sky = _rgb(t, 'MX Sky', '#eef3ff', P.loc())
    lamp_k = _value(t, 'MX Lamp Light', 1.0, P.loc())
    rust_k = _value(t, 'MX Rusty', 0.5, P.loc())
    part, gl, lit = P.attr('mx_part'), P.attr('mx_glow'), P.attr('mx_lamp')
    uv = P.vattr('mx_uv')
    ux, uy, _uz = P.sep(uv)
    # (the panels: 1.5 m x 2 m plates, dark seams, rivets along the seams; rust running down the shaft in streaks)
    fx, fy = P.m('FRACT', P.m('DIVIDE', ux, 1.5)), P.m('FRACT', P.m('DIVIDE', uy, 2.0))
    ex = P.m('MINIMUM', fx, P.m('SUBTRACT', 1.0, fx))
    ey = P.m('MINIMUM', fy, P.m('SUBTRACT', 1.0, fy))
    seam = P.m('SUBTRACT', 1.0, P.ss(P.m('MINIMUM', P.m('MULTIPLY', ex, 1.5), P.m('MULTIPLY', ey, 2.0)), 0.0, 0.02))
    rv = P.m('MULTIPLY', P.m('FRACT', P.m('DIVIDE', uy, 0.25)), 1.0)
    rivet = P.m('MULTIPLY', P.m('LESS_THAN', P.m('MULTIPLY', ex, 1.5), 0.07),
                P.m('LESS_THAN', P.m('ABSOLUTE', P.m('SUBTRACT', rv, 0.5)), 0.12))
    streak = P.noise(P.comb(P.m('MULTIPLY', ux, 6.0), P.m('MULTIPLY', uy, 0.35), 0.0), 1.0, 6.0)
    blotch = P.noise(P.comb(ux, uy, 3.0), 0.6, 8.0)
    rmask = P.m('MULTIPLY', P.ss(P.madd(streak, 0.6, P.m('MULTIPLY', blotch, 0.6)), 0.55, 0.8), rust_k)
    wall = P.mix(rmask, steel, rust)
    wall = P.mix(P.m('MULTIPLY', seam, 0.85), wall, (0.01, 0.01, 0.01, 1.0))
    wall = P.mix(P.m('MULTIPLY', rivet, 0.5), wall, P.mix(0.5, steel, (1.0, 1.0, 1.0, 1.0)))
    o = P.obj()
    pn = P.noise(o, 4.0, 6.0)
    pt = P.mix(P.madd(pn, 0.7, -0.1), P.mix(0.4, paint, (0.0, 0.0, 0.0, 1.0)), paint)
    pt = P.mix(P.m('MULTIPLY', P.ss(pn, 0.66, 0.82), P.m('MULTIPLY', rust_k, 0.6)), pt, rust)
    base = _sel(P, part, [(1, pt), (2, (0.0, 0.0, 0.0, 1.0)), (3, (0.0, 0.0, 0.0, 1.0))], wall)
    # (the lamps' light on the steel near them: its own colour x how much lamplight falls there)
    lt = P.m('MULTIPLY', lit, lamp_k)
    ecol = _sel(P, part, [(2, lamp), (3, sky)], P.mix(1.0, base, lamp, blend='MULTIPLY'))
    s = _self(P, part, [(2, P.m('MULTIPLY', gl, k['MX Glow'])), (3, gl)], P.m('MULTIPLY', lt, 1.6))
    rough = _self(P, part, [(1, P.madd(pn, 0.3, 0.45))], P.madd(rmask, 0.25, k['MX Roughness']))
    metal_w = _self(P, part, [(0, P.m('SUBTRACT', 0.7, P.m('MULTIPLY', rmask, 0.6))), (1, 0.35)], 0.0)
    P.bsdf(base, rough, ecol, s, metal=metal_w, spec=0.5)
    return _done(m, palette)


# ------------------------------------------------------------------------------------ DUNGEON (XVNI)
def dungeon(name, palette='EMBER', glow=1.0):
    m = _new(name, 'DUNGEON')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.82)
    k = c['knobs']
    P = _P(t)
    stone = _rgb(t, 'MX Stone', '#57524b', P.loc())
    flag = _rgb(t, 'MX Flagstone', '#3a3733', P.loc())
    iron = _rgb(t, 'MX Iron', '#1b1918', P.loc())
    torch = _rgb(t, 'MX Torch', '#ff8a2a', P.loc())
    tl_k = _value(t, 'MX Torch Light', 1.0, P.loc())
    wet = _value(t, 'MX Wet', 0.6, P.loc())
    part, gl, lit = P.attr('mx_part'), P.attr('mx_glow'), P.attr('mx_lamp')
    uv = P.vattr('mx_uv')
    ux, uy, _uz = P.sep(uv)
    # (the blocks: courses 0.32 m high of blocks 0.55 - 0.8 m long, each its own shade, dark mortar, grime)
    br = P.node('ShaderNodeTexBrick', offset=0.5, offset_frequency=2, squash=1.0, squash_frequency=1)
    t.link(P.comb(uy, ux, 0.0), br.inputs['Vector'])
    br.inputs['Scale'].default_value = 1.0
    br.inputs['Mortar Size'].default_value = 0.018
    br.inputs['Mortar Smooth'].default_value = 0.3
    br.inputs['Brick Width'].default_value = 0.68
    br.inputs['Row Height'].default_value = 0.32
    br.inputs['Bias'].default_value = 0.0
    t.link(_grey(P, 0.85), br.inputs['Color1'])
    t.link(_grey(P, 0.55), br.inputs['Color2'])
    mort = br.outputs['Fac']
    shade = P.sep(br.outputs['Color'])[0]
    o = P.obj()
    grime = P.noise(P.comb(ux, uy, 1.0), 1.4, 8.0)
    blk = P.mix(1.0, stone, _grey(P, P.madd(shade, 1.0, P.madd(grime, 0.5, -0.25))), blend='MULTIPLY')
    blk = P.mix(P.ss(mort, 0.3, 0.9), blk, (0.012, 0.011, 0.01, 1.0))
    # (the floor: flagstones - a Voronoi's cells - and puddles that go glassy)
    vo = _voronoi(P, P.comb(ux, uy, 0.0), 1.5, 'DISTANCE_TO_EDGE')
    joint = P.m('SUBTRACT', 1.0, P.ss(vo.outputs['Distance'], 0.0, 0.03))
    fv = _voronoi(P, P.comb(ux, uy, 0.0), 1.5)
    fshade = P.sep(fv.outputs['Color'])[0]
    puddle = P.m('MULTIPLY', P.ss(P.noise(P.comb(ux, uy, 7.0), 0.45, 4.0), 0.48, 0.56), wet)
    fl = P.mix(1.0, flag, _grey(P, P.madd(fshade, 0.5, 0.6)), blend='MULTIPLY')
    fl = P.mix(P.m('MULTIPLY', joint, 0.8), fl, (0.01, 0.01, 0.01, 1.0))
    fl = P.mix(P.m('MULTIPLY', puddle, 0.65), fl, (0.01, 0.01, 0.012, 1.0))
    rib = P.mix(P.madd(P.noise(o, 5.0, 6.0), 0.6, -0.2), P.mix(0.45, stone, (0.0, 0.0, 0.0, 1.0)), stone)
    base = _sel(P, part, [(1, fl), (2, rib), (3, iron), (4, (0.0, 0.0, 0.0, 1.0))], blk)
    # (the torches' light on the stone near them; the flames themselves pure fire)
    tl = P.m('MULTIPLY', lit, tl_k)
    fire = P.mix(P.m('MULTIPLY', P.ss(gl, 2.0, 9.0), 0.8), torch, k['MX Hot'])
    ecol = _sel(P, part, [(4, fire)], P.mix(1.0, base, torch, blend='MULTIPLY'))
    s = _self(P, part, [(4, P.m('MULTIPLY', gl, k['MX Glow']))], P.m('MULTIPLY', tl, 1.4))
    rough = _self(P, part, [(1, P.madd(puddle, -0.55, 0.6)), (3, 0.45)], k['MX Roughness'])
    metal_w = _self(P, part, [(3, 0.6)], 0.0)
    P.bsdf(base, rough, ecol, s, metal=metal_w, spec=0.5)
    return _done(m, palette)


# ------------------------------------------------------------------------------------ registry
for _k, _fn, _lab, _desc in (
        ('FUSION', fusion, 'Fusion Core', 'Neb Motion: dark crackled metal plates, rims of light, a core of boiling '
                                         'plasma breaking into holes'),
        ('HAIRLIGHT', hair_light, 'Hair Light', 'Cinematic Cookie: pale hairs lit by the set, their tips glowing; a '
                                                'white disc'),
        ('CATHEDRAL', cathedral, 'Cathedral', 'Eduard_ov: dark stone, glowing outlines, an LED wall, a black mirror '
                                              'floor, sparks'),
        ('SHAFT', shaft, 'Industrial Shaft', 'Max Hay: riveted panels streaked with rust lit by cage lamps, dark '
                                             'painted steel, the bright opening'),
        ('DUNGEON', dungeon, 'Dungeon Stone', 'XVNI: torch-lit stone blocks, a wet flagstone floor, iron, flames')):
    surfaces.BUILDERS[_k] = _fn
    if not any(k == _k for k, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab
for _nm, _lab in (('MX Metal', 'Metal'), ('MX Core', 'Core'), ('MX Hair', 'Hairs'), ('MX Disc', 'Disc'),
                  ('MX Stone', 'Stone'), ('MX Mirror', 'Mirror Floor'), ('MX Spark', 'Sparks'), ('MX Steel', 'Steel'),
                  ('MX Rust', 'Rust'), ('MX Paint', 'Paint'), ('MX Lamp', 'Lamps'), ('MX Sky', 'Sky'),
                  ('MX Flagstone', 'Flagstones'), ('MX Iron', 'Iron'), ('MX Torch', 'Torches')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_COLORS):
        surfaces.EXTRA_COLORS.append((_nm, _lab))
for _nm, _lab in (('MX Crackle', 'Crackle'), ('MX Floor Rough', 'Floor Roughness'), ('MX Lamp Light', 'Lamp Light'),
                  ('MX Rusty', 'Rust'), ('MX Torch Light', 'Torch Light'), ('MX Wet', 'Wet')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_VALUES):
        surfaces.EXTRA_VALUES.append((_nm, _lab))
