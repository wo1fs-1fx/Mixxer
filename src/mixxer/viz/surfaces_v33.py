"""v33 surfaces, registered with surfaces.py (its KINDS, LABEL and BUILDERS: the Surface menu, make() and swap() find
them like the others):

  CONTOUR    the Isoline Canyon's CRT outline on anything (round 6: "variations of objects ... outlined that react
             like this in the crt outline"): the shape invisible, drawn only by contour lines - thin ones every
             1 / 'MX Lines' metres of height in the object's own coordinates, a bolder one every fifth, as wide on
             any wall (the slope of the face) and none on the flat - flickering between magenta and cyan ('MX
             Accent', 'MX Cool') along the depth, white-hot where the music is loud; its silhouette outlined ('MX
             Rim', the faces seen edge-on); the tops glowing orange ('MX Fire' x 'MX Hill') when loud; the whole
             outline flashing on the kick (mx_kick x 'MX Kick Flash'); pure light on a see-through surface
  CLOUDWALL  a wall of cloud (round 6: "a cloud tunnel"): billows of 4D noise on the sleeve's cylinder (mx_cyl,
             stretched along the tunnel, each layer its own: mx_layer) - deep violet-blue to pale blue ('MX Accent',
             'MX Cool'), lit from within by the rings' light at its place (the hits racing down it: mx_hit, white-hot
             'MX Hot' at their peak), as dense as 'MX Cover', see-through between the billows ('MX Alpha')
  DIRT       a dirt tunnel with bones (round 6: "a dirt tunnel with random bone piles"): by mx_part - dark damp earth
             (1) with stones and a fine grain as bump, its cracks glowing ember ('MX Fire' x 'MX Vein') where the
             hits race down it; old bone (2): ivory going brown in the hollows, the skulls' eye sockets dark - lit
             by the rig's lights
"""
import math

from . import surfaces
from .surfaces import _T, _core, _new, _out, _rgb, _value
from .surfaces_v30 import _light_out, _madd, _scaled, _ss, _vadd, _vec_attr


def _sep(t, v, loc):
    n = t.node('ShaderNodeSeparateXYZ', loc)
    t.link(v, n.inputs[0])
    return n.outputs['X'], n.outputs['Y'], n.outputs['Z']


def _line(t, q, wq, loc):
    """1 on a whole number of q, wq wide (in q), smooth edged."""
    x, y = loc
    dist = t.math('ABSOLUTE', t.math('SUBTRACT', t.math('FRACT', t.math('ADD', q, 0.5, (x, y)), None, (x + 150, y)),
                                     0.5, (x + 300, y)), None, (x + 450, y))
    return t.math('SUBTRACT', 1.0, _ss(t, dist, t.math('MULTIPLY', wq, 0.5, (x + 450, y + 120)), wq, (x + 600, y)),
                  (x + 750, y))


# ------------------------------------------------------------------------------------ CONTOUR (CRT outline)
def contour(name, palette='STEEL', glow=1.0, solid=False):
    m = _new(name, 'CONTOUR_SOLID' if solid else 'CONTOUR')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.5)
    k = c['knobs']
    k['MX Accent'].default_value = surfaces.lin('#ff2fd0') + (1.0,)
    k['MX Hot'].default_value = surfaces.lin('#fff0fb') + (1.0,)
    cool = _rgb(t, 'MX Cool', '#2ff0ff', (-1900, 1100))
    fire = _rgb(t, 'MX Fire', '#ffb02e', (-1900, 960))
    dens = _value(t, 'MX Lines', 3.0, (-2300, 800))
    w = _value(t, 'MX Line', 0.025, (-2300, 680))
    rim_k = _value(t, 'MX Outline', 0.8, (-2300, 560))
    hill_k = _value(t, 'MX Hill', 0.3, (-2300, 440))
    fill_k = _value(t, 'MX Fill', 0.0, (-2300, 320))
    flash_k = _value(t, 'MX Kick Flash', 1.0, (-2300, 200))
    tc = t.node('ShaderNodeTexCoord', (-2700, 400))
    _x, py, pz = _sep(t, tc.outputs['Object'], (-2500, 400))
    geo = t.node('ShaderNodeNewGeometry', (-2700, 0))
    _nx, _ny, nz = _sep(t, geo.outputs['Normal'], (-2500, 0))
    slope = t.math('SQRT', t.math('MAXIMUM', t.math('SUBTRACT', 1.0, t.math('MULTIPLY', nz, nz, (-2300, -60)),
                                                    (-2150, -60)), 0.0, (-2000, -60)), None, (-1850, -60))
    q = _madd(t, pz, dens, 0.5, (-2000, 300))
    wq = t.math('MINIMUM', t.math('MULTIPLY', t.math('MULTIPLY', w, slope, (-1850, 500)), dens, (-1700, 500)), 0.22,
                (-1550, 500))
    wq = t.math('MAXIMUM', wq, 0.0005, (-1450, 500))                   # (a flat face: no lines, not a full one)
    line = _line(t, q, wq, (-1500, 300))
    bold = _line(t, t.math('DIVIDE', q, 5.0, (-1650, 100)), t.math('MULTIPLY', wq, 0.36, (-1650, 0)), (-1500, 100))
    lines = t.math('MAXIMUM', line, t.math('MULTIPLY', bold, 1.6, (-650, 100)), (-500, 200))
    lines = t.math('MULTIPLY', lines, _ss(t, slope, 0.03, 0.1, (-650, 300)), (-400, 300))
    # (magenta and cyan alternating along the depth, as the canyon's two flickering colours)
    sweep = t.math('SINE', _madd(t, q, 3.0 * math.pi / 2.0, t.math('MULTIPLY', py, 0.45, (-1100, -200)),
                                 (-950, -200)), None, (-800, -200))
    two = t.mix_rgb(t.math('GREATER_THAN', sweep, 0.0, (-650, -200)), k['MX Accent'], cool, (-500, -100))
    lcol = t.mix_rgb(t.math('MULTIPLY', c['shaped'], 0.6, (-500, 500)), two, k['MX Hot'], (-300, 300))
    lw = t.node('ShaderNodeLayerWeight', (-1300, -500))
    lw.inputs['Blend'].default_value = 0.3
    rim = t.math('MULTIPLY', _ss(t, lw.outputs['Facing'], 0.62, 0.92, (-1100, -500)), rim_k, (-950, -500))
    hill = t.math('MULTIPLY', t.math('MULTIPLY', _ss(t, nz, 0.7, 0.97, (-1100, -700)), c['shaped'], (-950, -700)),
                  hill_k, (-800, -700))
    col = _scaled(t, lcol, t.math('ADD', lines, rim, (-300, 100)), (-100, 200))
    col = _vadd(t, col, _scaled(t, fire, hill, (-100, -300)), (100, 0))
    col = _vadd(t, col, _scaled(t, two, fill_k, (-100, -450)), (250, -100))
    kick = t.math('MINIMUM', t.attr('mx_kick', (-500, -900)), 1.5, (-350, -900))
    flash = _madd(t, kick, flash_k, 1.0, (-200, -900))
    gl = t.attr('mx_glow', (-500, -1050))
    s = t.math('MULTIPLY', t.math('MULTIPLY', k['MX Glow'], gl, (0, -900)), flash, (150, -900))
    if solid:                       # (the faces black and opaque: only the lines in front show - hidden lines gone)
        b = t.node('ShaderNodeBsdfPrincipled', (500, 0))
        b.inputs['Base Color'].default_value = (0.0, 0.0, 0.0, 1.0)
        b.inputs['Roughness'].default_value = 1.0
        b.inputs['Specular IOR Level'].default_value = 0.0
        t.link(col, b.inputs['Emission Color'])
        t.link(s, b.inputs['Emission Strength'])
        _out(t, b.outputs[0], (800, 0))
        try:
            m.use_transparent_shadow = False
        except AttributeError:
            pass
    else:
        _light_out(t, m, col, s, (500, 0))
    m['mx_palette'] = palette
    return m


def contour_solid(name, palette='STEEL', glow=1.0):
    return contour(name, palette, glow, solid=True)


# ------------------------------------------------------------------------------------ CLOUDWALL
def cloud_wall(name, palette='STEEL', glow=1.0):
    m = _new(name, 'CLOUDWALL')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.5)
    k = c['knobs']
    k['MX Accent'].default_value = surfaces.lin('#2a2466') + (1.0,)
    k['MX Hot'].default_value = surfaces.lin('#f4f0ff') + (1.0,)
    cool = _rgb(t, 'MX Cool', '#7a9cff', (-1900, 1100))
    scale = _value(t, 'MX Cloud Scale', 0.2, (-2300, 800))
    cover = _value(t, 'MX Cover', 0.55, (-2300, 680))
    alpha_k = _value(t, 'MX Alpha', 0.85, (-2300, 560))
    hit_k = _value(t, 'MX Hit Light', 1.0, (-2300, 440))
    cyl = _vec_attr(t, 'mx_cyl', (-2700, 400))
    layer = t.attr('mx_layer', (-2700, 250))
    sx, sy, sz = _sep(t, cyl, (-2500, 400))
    v = t.node('ShaderNodeCombineXYZ', (-2300, 400))
    t.link(sx, v.inputs['X'])
    t.link(sy, v.inputs['Y'])
    stretch = _value(t, 'MX Stretch', 0.35, (-2600, 250))
    t.link(t.math('MULTIPLY', sz, stretch, (-2400, 300)), v.inputs['Z'])        # (stretched along the tunnel)
    vs = t.node('ShaderNodeVectorMath', (-2150, 400), operation='SCALE')
    t.link(v.outputs[0], vs.inputs[0])
    t.link(scale, vs.inputs['Scale'])
    nz = t.node('ShaderNodeTexNoise', (-1950, 400), noise_dimensions='4D')
    t.link(vs.outputs[0], nz.inputs['Vector'])
    t.link(_madd(t, layer, 3.1, 0.4, (-2150, 250)), nz.inputs['W'])
    nz.inputs['Detail'].default_value = 2.5
    nz.inputs['Roughness'].default_value = 0.5
    lo = t.math('SUBTRACT', 0.62, t.math('MULTIPLY', cover, 0.3, (-1950, 150)), (-1800, 150))
    d = _ss(t, nz.outputs['Fac'], lo, t.math('ADD', lo, 0.32, (-1800, 50)), (-1650, 300))
    puff = t.math('POWER', d, 1.2, (-1500, 300))
    # (the colour: deep to pale across the billows, white-hot on the hits)
    nz2 = t.node('ShaderNodeTexNoise', (-1950, 0))
    t.link(vs.outputs[0], nz2.inputs['Vector'])
    nz2.inputs['Scale'].default_value = 1.7
    nz2.inputs['Detail'].default_value = 2.0
    hit = t.attr('mx_hit', (-1500, -300))
    rest = t.attr('mx_rest', (-1500, -420))
    col = t.mix_rgb(_ss(t, nz2.outputs['Fac'], 0.35, 0.7, (-1300, 100)), k['MX Accent'], cool, (-1100, 200))
    col = t.mix_rgb(t.math('MINIMUM', t.math('MULTIPLY', hit, 0.2, (-1300, -200)), 1.0, (-1150, -200)), col,
                    k['MX Hot'], (-900, 100))
    light = _madd(t, rest, 0.45, t.math('MULTIPLY', hit, hit_k, (-1150, -400)), (-1000, -400))
    light = t.math('ADD', light, 0.25, (-850, -400))
    gl = t.attr('mx_glow', (-1000, -600))
    s = t.math('MULTIPLY', t.math('MULTIPLY', t.math('MULTIPLY', light, puff, (-700, -400)), gl, (-550, -400)),
               k['MX Glow'], (-400, -400))
    em = t.node('ShaderNodeEmission', (-200, 0))
    t.link(col, em.inputs['Color'])
    t.link(s, em.inputs['Strength'])
    tr = t.node('ShaderNodeBsdfTransparent', (-200, -200))
    mix = t.node('ShaderNodeMixShader', (100, -100))
    t.link(t.math('MINIMUM', t.math('MULTIPLY', puff, alpha_k, (-200, 200)), 1.0, (-50, 200)), mix.inputs['Fac'])
    t.link(tr.outputs[0], mix.inputs[1])
    t.link(em.outputs[0], mix.inputs[2])
    _out(t, mix.outputs[0], (400, -100))
    m.surface_render_method = 'BLENDED'
    m.use_transparency_overlap = True
    try:
        m.use_transparent_shadow = False
    except AttributeError:
        pass
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ DIRT (and bone)
def dirt(name, palette='EMBER', glow=1.0):
    m = _new(name, 'DIRT')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.92)
    k = c['knobs']
    earth = _rgb(t, 'MX Metal', '#2a1d14', (-1900, 1300))
    earth2 = _rgb(t, 'MX Earth', '#5c4331', (-1900, 1160))
    stone_c = _rgb(t, 'MX Stone', '#5b524a', (-1900, 1020))
    bone_c = _rgb(t, 'MX Bone', '#d6cbb0', (-1900, 880))
    fire = _rgb(t, 'MX Fire', '#ff4a12', (-1900, 740))
    veins_k = _value(t, 'MX Vein', 0.6, (-2300, 600))
    vscale = _value(t, 'MX Veins', 0.9, (-2300, 480))
    part = t.attr('mx_part', (-2700, 900))
    cyl = _vec_attr(t, 'mx_cyl', (-2700, 400))
    lp = _vec_attr(t, 'mx_lp', (-2700, -900))
    # the earth: two browns by a coarse noise, stones, a fine grain - and the bump of all three
    n1 = t.node('ShaderNodeTexNoise', (-2300, 300))
    t.link(cyl, n1.inputs['Vector'])
    n1.inputs['Scale'].default_value = 0.9
    n1.inputs['Detail'].default_value = 8.0
    n1.inputs['Roughness'].default_value = 0.62
    # (stones: a share of the cells of a voronoi on coordinates bent by the noise - irregular, not every cell)
    wob0 = t.node('ShaderNodeVectorMath', (-2450, 0), operation='MULTIPLY_ADD')
    t.link(n1.outputs['Color'], wob0.inputs[0])
    wob0.inputs[1].default_value = (0.5, 0.5, 0.5)
    t.link(cyl, wob0.inputs[2])
    vo = t.node('ShaderNodeTexVoronoi', (-2300, 0), feature='F1', distance='EUCLIDEAN')
    t.link(wob0.outputs[0], vo.inputs['Vector'])
    vo.inputs['Scale'].default_value = 2.6
    sc_ = t.node('ShaderNodeSeparateColor', (-2150, -150))
    t.link(vo.outputs['Color'], sc_.inputs['Color'])
    keep = t.math('LESS_THAN', sc_.outputs['Red'], 0.4, (-2000, -150))
    stone = t.math('MULTIPLY', t.math('SUBTRACT', 1.0, _ss(t, vo.outputs['Distance'], 0.12, 0.34, (-2050, 0)),
                                      (-1900, 0)), keep, (-1800, 0))
    n3 = t.node('ShaderNodeTexNoise', (-2300, -300))
    t.link(cyl, n3.inputs['Vector'])
    n3.inputs['Scale'].default_value = 14.0
    n3.inputs['Detail'].default_value = 3.0
    base = t.mix_rgb(_ss(t, n1.outputs['Fac'], 0.4, 0.68, (-1700, 400)), earth, earth2, (-1500, 500))
    base = t.mix_rgb(t.math('MULTIPLY', stone, 0.55, (-1500, 100)), base, stone_c, (-1300, 400))
    h = _madd(t, n1.outputs['Fac'], 0.6, t.math('MULTIPLY', stone, 0.35, (-1500, -100)), (-1300, -100))
    h = _madd(t, n3.outputs['Fac'], 0.18, h, (-1150, -100))
    # the veins: the edges of big cells, glowing where the hits race down the tunnel
    # (the cells' edges bent by a noise, so the cracks wander instead of running straight)
    wob = t.node('ShaderNodeVectorMath', (-2450, -600), operation='MULTIPLY_ADD')
    t.link(n1.outputs['Color'], wob.inputs[0])
    wob.inputs[1].default_value = (1.2, 1.2, 1.2)
    t.link(cyl, wob.inputs[2])
    vv = t.node('ShaderNodeTexVoronoi', (-2300, -600), feature='DISTANCE_TO_EDGE')
    t.link(wob.outputs[0], vv.inputs['Vector'])
    t.link(vscale, vv.inputs['Scale'])
    vein = t.math('SUBTRACT', 1.0, _ss(t, vv.outputs['Distance'], 0.0, 0.012, (-2050, -600)), (-1900, -600))
    hit = t.attr('mx_hit', (-1900, -750))
    rest = t.attr('mx_rest', (-1900, -870))
    gl = t.attr('mx_glow', (-1900, -990))
    vl = t.math('MULTIPLY', t.math('MULTIPLY', vein, _madd(t, rest, 0.05, hit, (-1700, -800)), (-1550, -700)),
                t.math('MULTIPLY', gl, veins_k, (-1700, -950)), (-1400, -700))
    vl = t.math('MULTIPLY', vl, k['MX Glow'], (-1250, -700))
    # the bones: ivory going brown in the hollows (a noise on their own coordinates), the eye sockets dark
    nb_ = t.node('ShaderNodeTexNoise', (-2300, -1100))
    t.link(lp, nb_.inputs['Vector'])
    nb_.inputs['Scale'].default_value = 7.0
    nb_.inputs['Detail'].default_value = 5.0
    bcol = t.mix_rgb(_ss(t, nb_.outputs['Fac'], 0.42, 0.62, (-1900, -1100)), bone_c, surfaces.lin('#5e4c36') + (1.0,),
                     (-1700, -1100))
    sk = t.attr('mx_sk', (-2300, -1400))
    eyes = None
    for ex in (-0.02, 0.12):
        d = t.node('ShaderNodeVectorMath', (-2100, -1400 - (ex + 0.1) * 1000), operation='DISTANCE')
        t.link(lp, d.inputs[0])
        d.inputs[1].default_value = (ex, -0.2, 0.37)
        e = t.math('SUBTRACT', 1.0, _ss(t, d.outputs['Value'], 0.045, 0.06, (-1900, -1400 - (ex + 0.1) * 1000)),
                   (-1750, -1400 - (ex + 0.1) * 1000))
        eyes = e if eyes is None else t.math('MAXIMUM', eyes, e, (-1600, -1450))
    dark = t.math('MULTIPLY', eyes, _ss(t, sk, 0.4, 0.6, (-1750, -1600)), (-1450, -1500))
    bcol = t.mix_rgb(dark, bcol, (0.01, 0.008, 0.006, 1.0), (-1300, -1200))
    # (v34: the roots hanging from the roof, mx_part 3: dark fibrous brown going black, by a noise along them)
    is_root = _ss(t, part, 2.4, 2.6, (-1300, 1040))
    is_bone = t.math('MULTIPLY', _ss(t, part, 1.4, 1.6, (-1450, 900)), t.math('SUBTRACT', 1.0, is_root, (-1450, 760)),
                     (-1300, 900))
    root_c = _rgb(t, 'MX Root', '#7a5a3e', (-1900, -1700))
    nr = t.node('ShaderNodeTexNoise', (-2300, -1700))
    t.link(lp, nr.inputs['Vector'])
    nr.inputs['Scale'].default_value = 11.0
    nr.inputs['Detail'].default_value = 4.0
    rcol = t.mix_rgb(_ss(t, nr.outputs['Fac'], 0.3, 0.62, (-1900, -1850)), (0.03, 0.019, 0.011, 1.0), root_c,
                     (-1700, -1750))
    col = t.mix_rgb(is_bone, base, bcol, (-1000, 600))
    col = t.mix_rgb(is_root, col, rcol, (-850, 600))
    solid = t.math('SUBTRACT', 1.0, t.math('ADD', is_bone, is_root, (-1300, -300)), (-1150, -300))
    bump = t.node('ShaderNodeBump', (-1000, -100))
    bump.inputs['Strength'].default_value = 0.65
    bump.inputs['Distance'].default_value = 0.08
    t.link(t.math('MULTIPLY', h, solid, (-1100, -200)), bump.inputs['Height'])
    b = t.node('ShaderNodeBsdfPrincipled', (-600, 400))
    t.link(col, b.inputs['Base Color'])
    t.link(t.math('SUBTRACT', k['MX Roughness'], _madd(t, is_bone, 0.35, t.math('MULTIPLY', is_root, 0.15, (-950, 200)),
                                                       (-800, 250)), (-700, 250)),
           b.inputs['Roughness'])
    t.link(bump.outputs['Normal'], b.inputs['Normal'])
    t.link(fire, b.inputs['Emission Color'])
    t.link(t.math('MULTIPLY', vl, solid, (-700, -500)), b.inputs['Emission Strength'])
    _out(t, b.outputs[0], (-200, 400))
    try:
        m.use_transparent_shadow = False
    except AttributeError:
        pass
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ CRACKLE_HUD
def crackle_hud(name, palette='STEEL', glow=1.0):
    """v33, round 6 on Crackle Plates ("make the cracked lines the crt blue and redo the texture of the floor? maybe
    have it be partially transparent and add some hud elements"): his crackle (F2 - F1 Chebychev, 'MX Plates' a
    metre on mx_pos) - the seams glowing CRT blue ('MX Accent' -> 'MX Hot' as they peak, mx_glow x 'MX Glow') with
    scan lines fixed to the screen ('MX Scanlines'); the plates dark smoked glass, partly see-through ('MX Alpha'),
    a faint fine grid on them; a share of the plates ('MX HUD') carrying a HUD mark round its middle - a quartered
    ring and a plus - lit by the music (mx_glow) and flashing when a hit picks the plate (mx_strike, mx_share)."""
    from .surfaces_v32 import _voronoi
    from .surfaces_v30 import _ring
    m = _new(name, 'CRACKLE_HUD')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.18)
    k = c['knobs']
    k['MX Accent'].default_value = surfaces.lin('#2f8bff') + (1.0,)
    k['MX Hot'].default_value = surfaces.lin('#e0f2ff') + (1.0,)
    glass = _rgb(t, 'MX Metal', '#070b12', (-1500, 900))
    plates = _value(t, 'MX Plates', 0.55, (-2300, 600))
    seam_w = _value(t, 'MX Seam', 0.03, (-2300, 480))
    alpha_k = _value(t, 'MX Alpha', 0.7, (-2300, 360))
    hud_k = _value(t, 'MX HUD', 0.3, (-2300, 240))
    scan = _value(t, 'MX Scanlines', 0.45, (-2300, 120))
    vec = _vec_attr(t, 'mx_pos', (-2500, 200))
    f1 = _voronoi(t, vec, plates, 'F1', (-2000, 300))
    f2 = _voronoi(t, vec, plates, 'F2', (-2000, 0))
    gap = t.math('SUBTRACT', f2.outputs['Distance'], f1.outputs['Distance'], (-1800, 150))
    edge = t.math('SUBTRACT', 1.0, _ss(t, gap, 0.0, seam_w, (-1650, 300)), (-1500, 300))
    # the HUD marks: a quartered ring and a plus round the middle of a share of the plates (the plate's own
    # coordinates: from its feature point, in cells)
    cell = t.node('ShaderNodeSeparateColor', (-1800, -250))
    t.link(f1.outputs['Color'], cell.inputs['Color'])
    has = t.math('LESS_THAN', cell.outputs['Green'], hud_k, (-1600, -250))
    rel = t.node('ShaderNodeVectorMath', (-1800, -450), operation='SUBTRACT')
    t.link(vec, rel.inputs[0])
    t.link(f1.outputs['Position'], rel.inputs[1])
    rel_s = t.node('ShaderNodeVectorMath', (-1650, -450), operation='SCALE')
    t.link(rel.outputs[0], rel_s.inputs[0])
    t.link(plates, rel_s.inputs['Scale'])
    rx, ry, _rz = _sep(t, rel_s.outputs[0], (-1500, -450))
    cxy = t.node('ShaderNodeCombineXYZ', (-1450, -350))
    t.link(rx, cxy.inputs['X'])
    t.link(ry, cxy.inputs['Y'])
    ln = t.node('ShaderNodeVectorMath', (-1350, -350), operation='LENGTH')
    t.link(cxy.outputs[0], ln.inputs[0])
    ang = t.math('ARCTAN2', ry, rx, (-1350, -500))
    spin = t.math('MULTIPLY', t.attr('mx_strike', (-1500, -650)), 0.785, (-1350, -650))
    ring = _ring(t, ln.outputs['Value'], 0.2, 0.012, t.math('ADD', ang, spin, (-1200, -560)), (-1150, -400))
    plus_h = t.math('MULTIPLY', t.math('SUBTRACT', 1.0, _ss(t, t.math('ABSOLUTE', ry, None, (-1200, -800)), 0.006,
                                                            0.012, (-1050, -800)), (-900, -800)),
                    t.math('SUBTRACT', 1.0, _ss(t, t.math('ABSOLUTE', rx, None, (-1200, -900)), 0.05, 0.06,
                                                (-1050, -900)), (-900, -900)), (-750, -850))
    plus_v = t.math('MULTIPLY', t.math('SUBTRACT', 1.0, _ss(t, t.math('ABSOLUTE', rx, None, (-1200, -1000)), 0.006,
                                                            0.012, (-1050, -1000)), (-900, -1000)),
                    t.math('SUBTRACT', 1.0, _ss(t, t.math('ABSOLUTE', ry, None, (-1200, -1100)), 0.05, 0.06,
                                                (-1050, -1100)), (-900, -1100)), (-750, -1050))
    mark = t.math('MULTIPLY', t.math('MAXIMUM', ring, t.math('MAXIMUM', plus_h, plus_v, (-600, -950)), (-500, -700)),
                  has, (-350, -700))
    # the plates a hit picks: their marks and a faint fill flash
    wn = t.node('ShaderNodeTexWhiteNoise', (-1600, -1300), noise_dimensions='4D')
    t.link(f1.outputs['Color'], wn.inputs['Vector'])
    t.link(t.attr('mx_strike', (-1800, -1350)), wn.inputs['W'])
    picked = t.math('LESS_THAN', wn.outputs['Value'], t.attr('mx_share', (-1600, -1450)), (-1400, -1350))
    kick = t.math('MULTIPLY', picked, t.attr('mx_kick', (-1400, -1500)), (-1250, -1400))
    # the fine grid on the glass (faint), and the scan lines fixed to the screen
    gx = t.math('ABSOLUTE', t.math('SUBTRACT', t.math('FRACT', t.math('MULTIPLY', rx, 6.0, (-1200, -1700)), None,
                                                      (-1050, -1700)), 0.5, (-900, -1700)), None, (-750, -1700))
    gy = t.math('ABSOLUTE', t.math('SUBTRACT', t.math('FRACT', t.math('MULTIPLY', ry, 6.0, (-1200, -1800)), None,
                                                      (-1050, -1800)), 0.5, (-900, -1800)), None, (-750, -1800))
    grid = _ss(t, t.math('MAXIMUM', gx, gy, (-600, -1750)), 0.46, 0.49, (-450, -1750))
    tc = t.node('ShaderNodeTexCoord', (-900, -2000))
    _wx, wy, _wz = _sep(t, tc.outputs['Window'], (-750, -2000))
    sn = _madd(t, t.math('SINE', t.math('MULTIPLY', wy, 270.0 * math.pi, (-600, -2000)), None, (-450, -2000)), 0.5,
               0.5, (-300, -2000))
    lines = _madd(t, sn, scan, t.math('SUBTRACT', 1.0, scan, (-300, -2100)), (-150, -2000))
    gl = t.math('MAXIMUM', t.attr('mx_glow', (-1500, 700)), 0.0, (-1300, 700))
    ringl = t.attr('mx_ring', (-1500, 580))
    hot = t.math('MINIMUM', t.math('ADD', t.math('MULTIPLY', c['shaped'], 0.5, (-1100, 620)),
                                   t.math('MULTIPLY', ringl, 0.35, (-1100, 520)), (-950, 560)), 1.0, (-800, 560))
    scol = t.mix_rgb(hot, k['MX Accent'], k['MX Hot'], (-650, 700))
    l_seam = t.math('MULTIPLY', edge, gl, (-650, 400))
    l_mark = t.math('MULTIPLY', mark, _madd(t, kick, 3.0, t.math('MULTIPLY', gl, 0.6, (-500, -500)), (-350, -500)),
                    (-200, -500))
    l_grid = t.math('MULTIPLY', t.math('MULTIPLY', grid, gl, (-300, -1750)), 0.05, (-150, -1750))
    l_fill = t.math('MULTIPLY', kick, 0.08, (-1100, -1400))
    light = t.math('ADD', t.math('ADD', l_seam, l_mark, (-100, 200)), t.math('ADD', l_grid, l_fill, (-100, 0)),
                   (50, 100))
    strength = t.math('MULTIPLY', t.math('MULTIPLY', light, lines, (200, 100)), k['MX Glow'], (350, 100))
    b = t.node('ShaderNodeBsdfPrincipled', (600, 400))
    t.link(glass, b.inputs['Base Color'])
    b.inputs['Metallic'].default_value = 0.4
    t.link(k['MX Roughness'], b.inputs['Roughness'])
    b.inputs['Coat Weight'].default_value = 0.6
    t.link(scol, b.inputs['Emission Color'])
    t.link(strength, b.inputs['Emission Strength'])
    # (partly see-through: the glass's alpha, the lit seams and marks always solid)
    t.link(t.math('MINIMUM', t.math('ADD', alpha_k, t.math('MINIMUM', light, 1.0, (400, -200)), (550, -200)), 1.0,
                  (700, -200)), b.inputs['Alpha'])
    _out(t, b.outputs[0], (1000, 400))
    m.surface_render_method = 'BLENDED'
    m.use_transparency_overlap = True
    try:
        m.use_transparent_shadow = False
    except AttributeError:
        pass
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ HALL (wo1fs)
def hall(name, palette='STEEL', glow=1.0):
    """wo1fs' hall of doorways, by mx_part (v34: their detail pass): grey plaster (1, 'MX Plaster' #8d9191) and paler
    mouldings (0, 'MX Moulding' #a3a7a7), matte with a faint grime; the bulbs (2) 'MX Bulb' #ffd9a8 x mx_glow x 'MX
    Glow'; the end doorway (3) black, lit 'MX Door' #e7ecec x mx_glow; black (4: the figure, the dark openings, the
    cords); the floor (5) a checker of 'MX Tile' #7b7e7e and 'MX Tile Dark' #2c2e2e on mx_tile, a little sheen; the
    door leaves (6) 'MX Leaf' #565a5b; the papers (7) 'MX Paper' #c9c6bd."""
    from .surfaces_v30 import _cmp
    m = _new(name, 'HALL')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=1.0, fade=0.0, rough=0.82)
    k = c['knobs']
    plaster = _rgb(t, 'MX Plaster', '#8d9191', (-1500, 900))
    mould = _rgb(t, 'MX Moulding', '#a3a7a7', (-1500, 760))
    door = _rgb(t, 'MX Door', '#e7ecec', (-1500, 620))
    bulb = _rgb(t, 'MX Bulb', '#ffd9a8', (-1500, 480))
    tile_a = _rgb(t, 'MX Tile', '#7b7e7e', (-1500, 340))
    tile_b = _rgb(t, 'MX Tile Dark', '#2c2e2e', (-1500, 200))
    leaf = _rgb(t, 'MX Leaf', '#565a5b', (-1500, 60))
    paper = _rgb(t, 'MX Paper', '#c9c6bd', (-1500, -80))
    part = t.attr('mx_part', (-1900, 300))
    gl = t.attr('mx_glow', (-1900, 150))
    tile = _vec_attr(t, 'mx_tile', (-1900, -300))
    is_m = _cmp(t, part, 0, (-1300, 500))
    is_bulb = _cmp(t, part, 2, (-1300, 400))
    is_door = _cmp(t, part, 3, (-1300, 300))
    is_blk = _cmp(t, part, 4, (-1300, 200))
    is_floor = _cmp(t, part, 5, (-1300, 100))
    is_leaf = _cmp(t, part, 6, (-1300, 0))
    is_paper = _cmp(t, part, 7, (-1300, -100))
    # (the checker: whole tiles on mx_tile, x and y)
    sx = t.node('ShaderNodeSeparateXYZ', (-1700, -300))
    t.link(tile, sx.inputs[0])
    fx = t.math('FLOOR', sx.outputs[0], None, (-1550, -250))
    fy = t.math('FLOOR', sx.outputs[1], None, (-1550, -350))
    chk = t.math('MODULO', t.math('ABSOLUTE', t.math('ADD', fx, fy, (-1400, -300)), None, (-1300, -300)), 2.0,
                 (-1200, -300))
    floor_c = t.mix_rgb(chk, tile_a, tile_b, (-1100, -300))
    tc = t.node('ShaderNodeTexCoord', (-1700, -600))
    nz = t.node('ShaderNodeTexNoise', (-1500, -600))
    t.link(tc.outputs['Object'], nz.inputs['Vector'])
    nz.inputs['Scale'].default_value = 2.5
    nz.inputs['Detail'].default_value = 6.0
    base = t.mix_rgb(is_m, plaster, mould, (-1000, 800))
    base = t.mix_rgb(is_floor, base, floor_c, (-900, 800))
    base = t.mix_rgb(is_leaf, base, leaf, (-800, 800))
    base = t.mix_rgb(is_paper, base, paper, (-700, 800))
    base = t.mix_rgb(_madd(t, nz.outputs['Fac'], 0.6, -0.1, (-900, -600)), base, (0.12, 0.12, 0.12, 1.0),
                     (-600, 700), blend='MULTIPLY')
    dark = t.math('ADD', t.math('ADD', is_blk, is_door, (-700, 250)), is_bulb, (-600, 250))
    base = t.mix_rgb(t.math('MINIMUM', dark, 1.0, (-500, 250)), base, (0.0, 0.0, 0.0, 1.0), (-450, 600))
    ecol = t.mix_rgb(is_door, bulb, door, (-700, 400))
    lit = t.math('ADD', is_bulb, is_door, (-700, 100))
    s_ = t.math('MULTIPLY', t.math('MULTIPLY', lit, gl, (-550, 100)), k['MX Glow'], (-400, 100))
    b = t.node('ShaderNodeBsdfPrincipled', (-200, 400))
    t.link(base, b.inputs['Base Color'])
    rough = t.math('SUBTRACT', k['MX Roughness'], t.math('MULTIPLY', is_floor, 0.45, (-600, -100)), (-450, -100))
    t.link(t.math('MAXIMUM', rough, is_blk, (-350, -100)), b.inputs['Roughness'])
    b.inputs['Specular IOR Level'].default_value = 0.25
    t.link(ecol, b.inputs['Emission Color'])
    t.link(s_, b.inputs['Emission Strength'])
    _out(t, b.outputs[0], (200, 400))
    try:
        m.use_transparent_shadow = False
    except AttributeError:
        pass
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ registry
for _k, _fn, _lab, _desc in (
        ('CONTOUR', contour, 'CRT Outline', 'The Isoline Canyon\'s look on anything: drawn only by contour lines in '
                                            'magenta and cyan and its outline, white-hot where it is loud, the tops '
                                            'orange, flashing on the kick'),
        ('CONTOUR_SOLID', contour_solid, 'CRT Outline Solid', 'The CRT outline on black faces: the lines in front '
                                                              'hide the ones behind (for dense shapes)'),
        ('CRACKLE_HUD', crackle_hud, 'Crackle HUD', 'Crackle plates in smoked see-through glass, the seams glowing '
                                                    'CRT blue with scan lines, HUD rings and plusses on a share of '
                                                    'the plates, flashing when a hit picks them'),
        ('HALL', hall, 'Plaster Hall', 'wo1fs: grey plaster and mouldings, matte, lit by the set\'s lights; the bulbs '
                                        'and the doorway glowing, the figure black'),
        ('CLOUDWALL', cloud_wall, 'Cloud Wall', 'Billowing cloud, deep violet to pale blue, lit from within by the '
                                                'light the music sends down it; see-through between the billows'),
        ('DIRT', dirt, 'Dirt and Bone', 'Dark damp earth with stones, its cracks glowing ember on the hits; bones '
                                        'ivory going brown (a tunnel\'s sleeve and its bone piles)')):
    surfaces.BUILDERS[_k] = _fn
    if not any(k == _k for k, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab
for _nm, _lab in (('MX Earth', 'Earth'), ('MX Stone', 'Stones'), ('MX Bone', 'Bone'), ('MX Plaster', 'Plaster'),
                  ('MX Moulding', 'Moulding'), ('MX Door', 'Doorway')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_COLORS):
        surfaces.EXTRA_COLORS.append((_nm, _lab))
for _nm, _lab in (('MX Outline', 'Outline'), ('MX Fill', 'Fill'), ('MX Kick Flash', 'Kick Flash'), ('MX Stretch', 'Stretch'),
                  ('MX Cloud Scale', 'Cloud Scale'), ('MX Cover', 'Cloud Cover'), ('MX Alpha', 'Opacity'),
                  ('MX Hit Light', 'Hit Light'), ('MX Vein', 'Vein Glow'), ('MX Veins', 'Vein Scale'),
                  ('MX Metallic', 'Metallic'), ('MX Flesh', 'Flesh'), ('MX Wet', 'Wet Coat'), ('MX HUD', 'HUD Marks')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_VALUES):
        surfaces.EXTRA_VALUES.append((_nm, _lab))
