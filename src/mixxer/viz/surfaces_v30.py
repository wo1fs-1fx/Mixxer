"""v30 surfaces, registered with surfaces.py (its KINDS, LABEL and BUILDERS: the Surface menu, make() and swap() find
them like the others):

  HUD       Ducky 3D's HUD built only from masks ('Power of Masking', 8hHGaJcRxf0; HUD rings, nnDfbwNhAtE): on the
            cell coordinates a visualizer stores (mx_uv: a cell a unit), fine grid lines on the cell borders
            ('MX Line' wide), bold plus icons on the crossings ('MX Plus' long), two quartered rings in the cells
            marked as rings (mx_kind 1, turned by mx_rot), a filled square in the cells marked as panels (2); each lit
            by what the visualizer stores (the lines by mx_rest + mx_hit, the rings and panels by mx_lvl, fading with
            mx_blink), all scaled by mx_glow: pure light added to a fully transparent surface (blended)
  ISOLINE   Ducky 3D's hologram isolines (UOkrB09xkBY): the land invisible, drawn only by its contour lines - thin
            ones every 1 / 'MX Lines' metres of height (mx_h), a bolder one every fifth - flickering between two blues
            ('MX Accent', 'MX Cool') as a finer wave sweeps them (mx_ph), white-hot ('MX Hot') where the music is
            loud (mx_val), the hilltops glowing soft orange ('MX Fire' by mx_hill); the floor (mx_part 1) his dotted
            brick-line grid on mx_uv ('MX Grid' metres a cell), dim; all lit by mx_glow, added to a transparent
            surface (blended)
  CABLE     Ducky 3D's cable bundle (n4psu1Vdqso), each cable by mx_part: shiny black rubber with fine ribs (a bump of
            'MX Pattern' ribs a metre along mx_wave, coat 1) or glass (1) carrying the light inside - the shared
            drive's colour and strength
"""
import math

from . import surfaces
from .surfaces import _T, _core, _new, _out, _rgb, _value


def _vec_attr(t, name, loc):
    a = t.node('ShaderNodeAttribute', loc)
    a.attribute_type, a.attribute_name = 'GEOMETRY', name
    return a.outputs['Vector']


def _ss(t, x, a, b, loc):
    """0 below a, 1 above b, smooth between (a, b: numbers or sockets)."""
    mr = t.node('ShaderNodeMapRange', loc, interpolation_type='SMOOTHSTEP', clamp=True)
    t.link(x, mr.inputs['Value'])
    for s, v in ((mr.inputs['From Min'], a), (mr.inputs['From Max'], b)):
        if isinstance(v, (int, float)):
            s.default_value = v
        else:
            t.link(v, s)
    return mr.outputs['Result']


def _madd(t, a, b, c, loc):
    """a * b + c (each a number or a socket)."""
    n = t.node('ShaderNodeMath', loc, operation='MULTIPLY_ADD')
    for i, v in enumerate((a, b, c)):
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            t.link(v, n.inputs[i])
    return n.outputs[0]


def _cmp(t, x, v, loc):
    """1 where x is v (a kind or part number)."""
    n = t.node('ShaderNodeMath', loc, operation='COMPARE')
    t.link(x, n.inputs[0])
    n.inputs[1].default_value = float(v)
    n.inputs[2].default_value = 0.25
    return n.outputs[0]


def _cell(t, uv, loc, shift_rows=False):
    """A cell's own coordinates: p = fract(uv) - 0.5 -> (p vector, |p.x|, |p.y|, p.x, p.y)."""
    x, y = loc
    v = uv
    if shift_rows:                                  # (bricks: every other row moved half a cell)
        sp = t.node('ShaderNodeSeparateXYZ', (x - 600, y + 200))
        t.link(uv, sp.inputs[0])
        row = t.math('FLOOR', sp.outputs['Y'], None, (x - 450, y + 200))
        odd = t.math('MULTIPLY', t.math('FLOORED_MODULO', row, 2.0, (x - 300, y + 200)), 0.5, (x - 150, y + 200))
        cb = t.node('ShaderNodeCombineXYZ', (x, y + 200))
        t.link(t.math('ADD', sp.outputs['X'], odd, (x - 150, y + 300)), cb.inputs['X'])
        t.link(sp.outputs['Y'], cb.inputs['Y'])
        v = cb.outputs[0]
    fr = t.node('ShaderNodeVectorMath', (x, y), operation='FRACTION')
    t.link(v, fr.inputs[0])
    p = t.node('ShaderNodeVectorMath', (x + 150, y), operation='SUBTRACT')
    t.link(fr.outputs[0], p.inputs[0])
    p.inputs[1].default_value = (0.5, 0.5, 0.0)
    sp = t.node('ShaderNodeSeparateXYZ', (x + 300, y))
    t.link(p.outputs[0], sp.inputs[0])
    ax = t.math('ABSOLUTE', sp.outputs['X'], None, (x + 450, y + 60))
    ay = t.math('ABSOLUTE', sp.outputs['Y'], None, (x + 450, y - 60))
    return p.outputs[0], ax, ay, sp.outputs['X'], sp.outputs['Y']


def _scaled(t, col, s, loc):
    """A colour times a strength, as a vector to add up."""
    n = t.node('ShaderNodeVectorMath', loc, operation='SCALE')
    t.link(col, n.inputs[0])
    t.link(s, n.inputs['Scale'])
    return n.outputs[0]


def _vadd(t, a, b, loc):
    n = t.node('ShaderNodeVectorMath', loc, operation='ADD')
    t.link(a, n.inputs[0])
    t.link(b, n.inputs[1])
    return n.outputs[0]


def _light_out(t, m, col, strength, loc):
    """Pure light added to a fully transparent surface (blended, overlaps drawn: it builds up where it crowds)."""
    em = t.node('ShaderNodeEmission', loc)
    t.link(col, em.inputs['Color'])
    t.link(strength, em.inputs['Strength'])
    tr = t.node('ShaderNodeBsdfTransparent', (loc[0], loc[1] - 200))
    add = t.node('ShaderNodeAddShader', (loc[0] + 250, loc[1] - 100))
    t.link(tr.outputs[0], add.inputs[0])
    t.link(em.outputs[0], add.inputs[1])
    _out(t, add.outputs[0], (loc[0] + 500, loc[1] - 100))
    m.surface_render_method = 'BLENDED'
    m.use_transparency_overlap = True
    try:
        m.use_transparent_shadow = False
    except AttributeError:
        pass


def _ring(t, r, rad, w, ang, loc):
    """A ring of radius rad and half-width w (cell units) cut into quarters by small gaps, turned by ang."""
    x, y = loc
    band = t.math('SUBTRACT', 1.0, _ss(t, t.math('ABSOLUTE', t.math('SUBTRACT', r, rad, (x, y)), None, (x + 150, y)),
                                       t.math('MULTIPLY', w, 0.6, (x + 150, y - 120)),
                                       t.math('MULTIPLY', w, 1.4, (x + 150, y - 240)), (x + 300, y)), (x + 450, y))
    q = t.math('FRACT', t.math('DIVIDE', ang, math.pi / 2.0, (x, y - 400)), None, (x + 150, y - 400))
    keep = t.math('MULTIPLY', _ss(t, q, 0.05, 0.09, (x + 300, y - 360)),
                  t.math('SUBTRACT', 1.0, _ss(t, q, 0.91, 0.95, (x + 300, y - 480)), (x + 450, y - 480)),
                  (x + 600, y - 400))
    return t.math('MULTIPLY', band, keep, (x + 750, y - 200))


# ------------------------------------------------------------------------------------ HUD (Ducky 3D)
def hud(name, palette='STEEL', glow=1.0):
    """His stacked masks on the cell coordinates (mx_uv): grid lines (half width 'MX Line' 0.013 of a cell either side
    of each border), plus icons (arms 'MX Plus' 0.14 long, 2.6 lines wide), two quartered rings (radius 0.34 and
    0.22, the inner one turned the other way) where mx_kind is 1, a filled square (0.8 of the cell) where it is 2.
    Light: the lines (mx_rest + 'MX Base Glow' + mx_hit) x 0.3 in the accent; the plus icons (1.4 (rest + hit) +
    0.6 mx_lvl) toward the hot colour on the hits; the rings mx_lvl + 0.5 hit, fading with mx_blink (to 0.3); the
    panels faint (0.5 lvl + 0.25 hit) x blink; all x mx_glow x 'MX Glow'."""
    m = _new(name, 'HUD')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.5)
    k = c['knobs']
    w = _value(t, 'MX Line', 0.013, (-2300, 900))
    arm = _value(t, 'MX Plus', 0.14, (-2300, 780))
    uv = _vec_attr(t, 'mx_uv', (-2500, 600))
    p, ax, ay, px, py = _cell(t, uv, (-2300, 600))
    hit, lvl, rest = t.attr('mx_hit', (-1500, -700)), t.attr('mx_lvl', (-1500, -820)), t.attr('mx_rest', (-1500, -940))
    blink, kind, rot = t.attr('mx_blink', (-1500, -1060)), t.attr('mx_kind', (-1500, -1180)), \
        t.attr('mx_rot', (-1500, -1300))
    gl = t.attr('mx_glow', (-1500, -1420))
    # the grid lines: within w of a cell border
    edge0 = _madd(t, w, -1.5, 0.5, (-1600, 900))
    edge1 = _madd(t, w, -0.5, 0.5, (-1600, 800))
    grid = t.math('MAXIMUM', _ss(t, ax, edge0, edge1, (-1400, 900)), _ss(t, ay, edge0, edge1, (-1400, 780)),
                  (-1200, 850))
    # the plus icons on the crossings: arms 2.6 lines wide, 'MX Plus' long, along the borders from each corner
    wb = t.math('MULTIPLY', w, 2.6, (-1800, 700))
    b0 = _madd(t, wb, -1.3, 0.5, (-1600, 700))
    b1 = _madd(t, wb, -0.7, 0.5, (-1600, 600))
    a0 = t.math('SUBTRACT', 0.49, arm, (-1600, 500))
    a1 = t.math('SUBTRACT', 0.51, arm, (-1600, 400))
    # (the arms reach in from the corners: |p| over 0.5 - arm along the border, i.e. its corner-side end)
    hor =t.math('MULTIPLY', _ss(t, ax, a0, a1, (-1250, 760)), _ss(t, ay, b0, b1, (-1250, 700)), (-1100, 720))
    ver = t.math('MULTIPLY', _ss(t, ay, a0, a1, (-1250, 500)), _ss(t, ax, b0, b1, (-1250, 440)), (-1100, 480))
    plus = t.math('MAXIMUM', hor, ver, (-950, 600))
    # the quartered rings (his Euclidean Voronoi circles cut by masks), turned on the beat
    ln = t.node('ShaderNodeVectorMath', (-1800, 200), operation='LENGTH')
    t.link(p, ln.inputs[0])
    at = t.math('ARCTAN2', py, px, (-1800, 60))
    a_out = t.math('ADD', at, rot, (-1650, 60))
    a_in = t.math('SUBTRACT', t.math('MULTIPLY', at, 1.0, (-1650, -60)), t.math('SUBTRACT', rot, math.pi / 4.0,
                                                                                (-1800, -60)), (-1500, -60))
    r1 = _ring(t, ln.outputs['Value'], 0.34, t.math('MULTIPLY', w, 1.2, (-1500, 300)), a_out, (-1300, 300))
    r2 = _ring(t, ln.outputs['Value'], 0.22, t.math('MULTIPLY', w, 0.7, (-1500, -200)), a_in, (-1300, -200))
    rings = t.math('MULTIPLY', t.math('ADD', r1, t.math('MULTIPLY', r2, 0.7, (-450, -100)), (-300, 0)),
                   _cmp(t, kind, 1, (-450, 100)), (-150, 0))
    fill = t.math('MULTIPLY', t.math('SUBTRACT', 1.0, _ss(t, t.math('MAXIMUM', ax, ay, (-600, -400)), 0.38, 0.42,
                                                          (-450, -400)), (-300, -400)),
                  _cmp(t, kind, 2, (-450, -520)), (-150, -400))
    # the light of each
    l_line = t.math('MULTIPLY', t.math('MULTIPLY', t.math('ADD', t.math('ADD', rest, k['MX Base Glow'], (-900, -700)),
                                                          hit, (-750, -700)), 0.3, (-600, -700)), grid, (-450, -700))
    l_plus = t.math('MULTIPLY', _madd(t, t.math('ADD', rest, hit, (-900, -850)), 1.4,
                                      t.math('MULTIPLY', lvl, 0.6, (-900, -950)), (-750, -850)), plus, (-450, -850))
    fadeb = _madd(t, blink, 0.7, 0.3, (-900, -1100))
    l_ring = t.math('MULTIPLY', t.math('MULTIPLY', _madd(t, hit, 0.5, lvl, (-750, -1000)), fadeb, (-600, -1000)),
                    rings, (-450, -1000))
    l_fill = t.math('MULTIPLY', t.math('MULTIPLY', _madd(t, hit, 0.25, t.math('MULTIPLY', lvl, 0.5, (-900, -1250)),
                                                         (-750, -1200)), blink, (-600, -1200)), fill, (-450, -1200))
    # their colours: the lines in the accent, the plus icons toward the hot colour on the hits, rings and panels by
    # the level (the shared drive's colour)
    hot_mix = t.mix_rgb(t.math('MINIMUM', t.math('MULTIPLY', hit, 0.8, (-450, 1000)), 1.0, (-300, 1000)),
                        k['MX Accent'], k['MX Hot'], (-150, 1000))
    col = _scaled(t, k['MX Accent'], l_line, (0, 600))
    col = _vadd(t, col, _scaled(t, hot_mix, l_plus, (0, 450)), (150, 550))
    col = _vadd(t, col, _scaled(t, c['color'], t.math('ADD', l_ring, l_fill, (-150, 300)), (0, 300)), (300, 450))
    # (v37: Tile Glow - mx_tile, a faint glow over every tile, so a wrecked sleeve's holes show dark)
    tile = t.attr('mx_tile', (-900, -1400))
    l_tile = t.math('MULTIPLY', t.math('MULTIPLY', tile, _madd(t, lvl, 0.6, 0.4, (-900, -1500)), (-750, -1400)), 0.12,
                    (-600, -1400))
    col = _vadd(t, col, _scaled(t, k['MX Accent'], l_tile, (150, 150)), (450, 450))
    s = t.math('MULTIPLY', k['MX Glow'], gl, (300, 100))
    _light_out(t, m, col, s, (500, 300))
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ ISOLINE (Ducky 3D)
def isoline(name, palette='STEEL', glow=1.0):
    """The contour lines: q = mx_h x 'MX Lines' + 0.5 (so flat ground at 0 lies between two lines); a line where q is
    within 'MX Line' metres on the ground of a whole number (x the slope mx_slope: as wide on steep and gentle
    ground, none on the flat), a bolder one every fifth; the colour 'MX Accent' or 'MX Cool' by a wave three
    times finer sweeping with mx_ph, toward 'MX Hot' by the shaped value; strength the lines x mx_glow x 'MX Glow' (the
    bold ones 1.6 times), plus the hilltops' soft 'MX Fire' glow (mx_hill over 0.55) x 'MX Hill'. The floor (mx_part
    1): dots (radius 0.07 of a cell) and brick lines (0.012 wide) on mx_uv / 'MX Grid', at 'MX Floor' of the light."""
    m = _new(name, 'ISOLINE')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.5)
    k = c['knobs']
    cool = _rgb(t, 'MX Cool', '#58c8ff', (-1900, 1100))
    fire = _rgb(t, 'MX Fire', '#ff8a3a', (-1900, 960))
    dens = _value(t, 'MX Lines', 2.0, (-2300, 800))
    w = _value(t, 'MX Line', 0.05, (-2300, 680))
    hillk = _value(t, 'MX Hill', 0.35, (-2300, 560))
    cell = _value(t, 'MX Grid', 2.0, (-2300, 440))
    floor_k = _value(t, 'MX Floor', 0.3, (-2300, 320))
    h = t.attr('mx_h', (-2300, 200))
    ph = t.attr('mx_ph', (-2300, 80))
    hill = t.attr('mx_hill', (-2300, -40))
    part = t.attr('mx_part', (-2300, -160))
    gl = t.attr('mx_glow', (-2300, -280))
    slope = t.attr('mx_slope', (-2300, -400))
    q = _madd(t, h, dens, 0.5, (-2000, 300))
    dist = t.math('ABSOLUTE', t.math('SUBTRACT', t.math('FRACT', t.math('ADD', q, 0.5, (-1850, 300)), None,
                                                        (-1700, 300)), 0.5, (-1550, 300)), None, (-1400, 300))
    # (a line 'MX Line' metres wide on the ground: in height that is the width x the slope - none on the flat)
    wq = t.math('MINIMUM', t.math('MULTIPLY', t.math('MULTIPLY', w, slope, (-1850, 500)), dens, (-1700, 500)), 0.22,
                (-1550, 500))
    line = t.math('SUBTRACT', 1.0, _ss(t, dist, t.math('MULTIPLY', wq, 0.5, (-1400, 420)), wq, (-1250, 300)),
                  (-1100, 300))
    q5 = t.math('DIVIDE', q, 5.0, (-1850, 100))
    d5 = t.math('MULTIPLY', t.math('ABSOLUTE', t.math('SUBTRACT', t.math('FRACT', t.math('ADD', q5, 0.5, (-1700, 100)),
                                                                         None, (-1550, 100)), 0.5, (-1400, 100)),
                                   None, (-1250, 100)), 5.0, (-1100, 100))
    bold = t.math('SUBTRACT', 1.0, _ss(t, d5, t.math('MULTIPLY', wq, 1.1, (-1100, 220)),
                                       t.math('MULTIPLY', wq, 2.0, (-1100, -20)), (-950, 100)), (-800, 100))
    lines = t.math('MAXIMUM', line, t.math('MULTIPLY', bold, 1.6, (-650, 100)), (-500, 200))
    sweep = t.math('SINE', _madd(t, q, 3.0 * math.pi / 2.0, t.math('MULTIPLY', ph, 2.0, (-1100, -200)),
                                 (-950, -200)), None, (-800, -200))
    blues = t.mix_rgb(t.math('GREATER_THAN', sweep, 0.0, (-650, -200)), k['MX Accent'], cool, (-500, -100))
    lcol = t.mix_rgb(t.math('MULTIPLY', c['shaped'], 0.6, (-500, 500)), blues, k['MX Hot'], (-300, 300))
    l_land = t.math('MULTIPLY', lines, gl, (-300, 100))
    glow_hill = t.math('MULTIPLY', t.math('MULTIPLY', _ss(t, hill, 0.55, 1.0, (-650, -400)), hillk, (-500, -400)), gl,
                       (-350, -400))
    land = _vadd(t, _scaled(t, lcol, l_land, (-100, 200)), _scaled(t, fire, glow_hill, (-100, -300)), (100, 0))
    # the floor: dots and brick lines on its grid
    fuv = _vec_attr(t, 'mx_uv', (-2300, -700))
    sc = t.node('ShaderNodeVectorMath', (-2100, -700), operation='DIVIDE')
    t.link(fuv, sc.inputs[0])
    cb = t.node('ShaderNodeCombineXYZ', (-2250, -850))
    for s in ('X', 'Y', 'Z'):
        t.link(cell, cb.inputs[s])
    t.link(cb.outputs[0], sc.inputs[1])
    p, ax, ay, _px, _py = _cell(t, sc.outputs[0], (-1900, -900))
    _bp, bx, by, _bx, _by = _cell(t, sc.outputs[0], (-1900, -1300), shift_rows=True)
    ln = t.node('ShaderNodeVectorMath', (-1300, -800), operation='LENGTH')
    t.link(p, ln.inputs[0])
    dot = t.math('SUBTRACT', 1.0, _ss(t, ln.outputs['Value'], 0.05, 0.08, (-1150, -800)), (-1000, -800))
    hline = _ss(t, ay, 0.485, 0.495, (-1150, -950))
    vline = _ss(t, bx, 0.485, 0.495, (-1150, -1100))
    fl_m = t.math('MAXIMUM', dot, t.math('MULTIPLY', t.math('MAXIMUM', hline, vline, (-1000, -1000)), 0.6,
                                         (-850, -1000)), (-700, -900))
    l_floor = t.math('MULTIPLY', t.math('MULTIPLY', fl_m, floor_k, (-550, -900)), gl, (-400, -900))
    flo = _scaled(t, k['MX Accent'], l_floor, (-100, -900))
    mixv = t.node('ShaderNodeMix', (300, -300), data_type='VECTOR', clamp_factor=True)
    t.link(_cmp(t, part, 1, (150, -500)), mixv.inputs['Factor'])
    t.link(land, next(s for s in mixv.inputs if s.identifier == 'A_Vector'))
    t.link(flo, next(s for s in mixv.inputs if s.identifier == 'B_Vector'))
    _light_out(t, m, next(s for s in mixv.outputs if s.identifier == 'Result_Vector'), k['MX Glow'], (500, -300))
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ CABLE (Ducky 3D)
def cable(name, palette='GOLD', glow=1.0):
    """His cable shader: rubber (mx_part 0) - Principled 'MX Metal' #0d0e10, roughness 'MX Roughness' 0.32, coat 1
    (roughness 0.06), ribs: a bump (0.25) of a sine of 'MX Pattern' 28 ribs a metre along mx_wave - or glass (1):
    'MX Glass' #20242b, transmission 0.6, roughness 0.12, coat 1, its Emission the shared drive (colour accent ->
    hot, strength 'MX Glow' x (0.6 + value) x mx_glow)."""
    m = _new(name, 'CABLE')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.6, gamma=1.0, fade=0.0, rough=0.32)
    k = c['knobs']
    metal = _rgb(t, 'MX Metal', '#0d0e10', (-900, 900))
    glass_c = _rgb(t, 'MX Glass', '#20242b', (-900, 760))
    ribs = _value(t, 'MX Pattern', 28.0, (-1100, 600))
    wave = t.attr('mx_wave', (-1100, 480))
    part = t.attr('mx_part', (-1100, 360))
    sn = t.math('SINE', t.math('MULTIPLY', t.math('MULTIPLY', wave, ribs, (-900, 500)), 2.0 * math.pi, (-750, 500)),
                None, (-600, 500))
    bump = t.node('ShaderNodeBump', (-400, 500))
    bump.inputs['Strength'].default_value = 0.25
    t.link(_madd(t, sn, 0.5, 0.5, (-500, 400)), bump.inputs['Height'])
    rub = t.node('ShaderNodeBsdfPrincipled', (-100, 700))
    t.link(metal, rub.inputs['Base Color'])
    t.link(k['MX Roughness'], rub.inputs['Roughness'])
    rub.inputs['Coat Weight'].default_value = 1.0
    rub.inputs['Coat Roughness'].default_value = 0.06
    t.link(bump.outputs['Normal'], rub.inputs['Normal'])
    gls = t.node('ShaderNodeBsdfPrincipled', (-100, 100))
    t.link(glass_c, gls.inputs['Base Color'])
    gls.inputs['Roughness'].default_value = 0.12
    gls.inputs['Transmission Weight'].default_value = 0.6
    gls.inputs['IOR'].default_value = 1.45
    gls.inputs['Coat Weight'].default_value = 1.0
    gls.inputs['Coat Roughness'].default_value = 0.04
    t.link(c['color'], gls.inputs['Emission Color'])
    t.link(c['strength'], gls.inputs['Emission Strength'])
    mix = t.node('ShaderNodeMixShader', (300, 400))
    t.link(t.math('MINIMUM', t.math('MAXIMUM', part, 0.0, (100, 600)), 1.0, (200, 600)), mix.inputs['Fac'])
    t.link(rub.outputs[0], mix.inputs[1])
    t.link(gls.outputs[0], mix.inputs[2])
    _out(t, mix.outputs[0], (600, 400))
    try:
        m.use_transparent_shadow = False
    except AttributeError:
        pass
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ registry
for _k, _fn, _lab, _desc in (
        ('HUD', hud, 'HUD Masks', "Ducky 3D: a see-through HUD drawn only by masks on the visualizer's cells - fine "
                                  "grid lines, bold plus icons on the crossings, quartered rings and lit panels in a "
                                  "few cells"),
        ('ISOLINE', isoline, 'Isolines', 'Ducky 3D: the shape drawn only by its contour lines in two flickering '
                                         'blues, white-hot where it is loud, its tops glowing soft orange; a dotted '
                                         'grid floor'),
        ('CABLE', cable, 'Cable Bundle', 'Ducky 3D: shiny ribbed black rubber, and glass carrying the light inside '
                                         '(each cable as the visualizer marks it)'),):
    surfaces.BUILDERS[_k] = _fn
    if not any(k == _k for k, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab
for _nm, _lab in (('MX Cool', 'Second Blue'), ('MX Fire', 'Fire')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_COLORS):
        surfaces.EXTRA_COLORS.append((_nm, _lab))
for _nm, _lab in (('MX Line', 'Line Width'), ('MX Plus', 'Plus Icons'), ('MX Lines', 'Lines a Metre'),
                  ('MX Hill', 'Hilltop Glow'), ('MX Grid', 'Floor Grid'), ('MX Floor', 'Floor Glow')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_VALUES):
        surfaces.EXTRA_VALUES.append((_nm, _lab))
