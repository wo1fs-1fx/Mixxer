"""v31: more of Ducky 3D's tutorials as visualizers (the Look is the whole preset on its own: looks_v31.py). Reads
the baked audio like groups.py's (MX_DATA_*: plays, scrubs and renders exactly, nothing running at render time) and
stores mx_val / mx_age / mx_u / mx_kick / mx_glow, so it wears any Surface; its own surface is in surfaces_v31.py.
Everything the music does here lands on the beat in view (round 4: the hits must be seen as they play): the lights
flash where they are, the one wave that travels starts under the camera on the hit.

  MX WavyTiles    His 2019 infinite tile flight (W9eAVW4G8ws, the cube corridor's ancestor): a floor and a ceiling
                  of split dark-metal tiles, flown between, that swell in soft waves - every tile's corners lifted by
                  a slow moving noise BEFORE its gap and thickness, so each flat tile leans with the swell - lit only
                  by a sparse sprinkle of glowing ones, blue and orange. The music: the glowing tiles shine with
                  their band as it plays (lows down the middle, highs at the sides), every kick flashes a new random
                  few and sends a ripple out across the tiles from under you, the bass swells the waves, the drop
                  lights more of them; the floor flies toward you on the tempo, the whole corridor tilted (his roll)
"""
import math

from .groups import REACT_CHANNELS, SPEC_SOURCES, Ctx, _join, _menu_default, data_inputs
from .groups_art import _rand
from .groups_v29b import _bass_avg, _smooth, _spec_t, _travel
from .nodes import NB, Iface, new_tree

V31_VERSION = 2          # v32: the tiles' own coordinates (mx_tuv) and HUD readouts (mx_glyph) for the CRT
TAU = 2 * math.pi


def _noise(nb, vec, scale=1.0, w=None, detail=0.0, rough=0.5):
    n = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '4D' if w is not None else '3D'},
                inputs={'Vector': vec, 'Scale': scale, 'Detail': detail, 'Roughness': rough})
    if w is not None:
        nb.set(n, 'W', w)
    return n.outputs['Fac']


# ------------------------------------------------------------------------------------ MX WavyTiles (Ducky 3D)
def build_wavy_tiles():
    t = new_tree('MX WavyTiles')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum in the glowing tiles: lows down the middle, highs '
          'at the sides')
    g.inp('React To', 'MENU', key='React', description='The hits that flash a new few tiles and send a ripple out '
          'from under you')
    g.panel('Tiles')
    g.inp('Tile', 'FLOAT', 1.0, 0.05, 20.0, subtype='DISTANCE', description='A tile across (his grid of 1 m tiles)')
    g.inp('Gap', 'FLOAT', 0.1, 0.0, 0.9, subtype='FACTOR', description='The gap between the tiles (his Scale '
          'Elements, after the swell: they lean)')
    g.inp('Thickness', 'FLOAT', 0.14, 0.0, 5.0, subtype='DISTANCE')
    g.inp('Columns', 'INT', 16, 1, 400, description='Tiles across')
    g.inp('Rows', 'INT', 48, 2, 2000, description='Tiles along the flight')
    g.inp('Height', 'FLOAT', 3.4, 0.0, 100.0, subtype='DISTANCE', description='From the floor to the ceiling')
    g.inp('Eye Height', 'FLOAT', 1.2, 0.0, 100.0, subtype='DISTANCE', key='Eye', description='How far above the '
          'floor the flight is (the corridor turns round it)')
    g.inp('Ceiling', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', description='1: a ceiling of tiles too, his mirror of '
          'the floor; 0: the floor alone')
    g.inp('Near End', 'FLOAT', -6.0, -1000.0, 1000.0, subtype='DISTANCE', key='Near', description='Where the tiles '
          'start (behind the camera)')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.panel('Swell')
    g.inp('Swell', 'FLOAT', 0.4, 0.0, 20.0, subtype='DISTANCE', description='How high the tiles swell, always (his '
          'clouds displacement, moving)')
    g.inp('Swell Scale', 'FLOAT', 0.16, 0.001, 10.0, key='SwellScale', description='Lower = broader, gentler waves')
    g.inp('Swell Speed', 'FLOAT', 0.12, 0.0, 10.0, key='SwellSpeed', description='How fast the waves change')
    g.inp('Bass Swell', 'FLOAT', 0.8, 0.0, 10.0, key='BassSwell', description='How much the bass swells the waves')
    g.inp('Kick Ripple', 'FLOAT', 0.5, -10.0, 10.0, subtype='DISTANCE', key='Ripple', description='How high every '
          'kick lifts a ring of tiles that runs out across the floor from under you (it starts on the hit, in '
          'view)')
    g.inp('Ripple Speed', 'FLOAT', 12.0, 0.5, 500.0, key='RippleSpeed', description='How fast that ring runs out '
          '(m/s)')
    g.panel('Glow')
    g.inp('Glowing', 'FLOAT', 0.05, 0.0, 1.0, subtype='FACTOR', description='The share of tiles that glow (his '
          'sparse sprinkle)')
    g.inp('Orange', 'FLOAT', 0.35, 0.0, 1.0, subtype='FACTOR', description='The share of the glowing tiles that are '
          'orange (the rest blue)')
    g.inp('Rest', 'FLOAT', 0.35, 0.0, 10.0, description='How bright a glowing tile is when its band is quiet')
    g.inp('Band Glow', 'FLOAT', 1.6, 0.0, 20.0, key='BandGlow', description='How much brighter its band makes it')
    g.inp('Curve', 'FLOAT', 2.0, 0.25, 8.0, description='Shapes the levels: higher = only the loud bands light up')
    g.inp('HUD Tiles', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='HudTiles', description='v32: the share of '
          'tiles with a HUD readout on their screen (a ring, a crosshair, level bars, a waveform: with the surface\'s '
          'CRT on)')
    g.inp('Kick Tiles', 'FLOAT', 0.06, 0.0, 1.0, subtype='FACTOR', key='KickTiles', description='The share of tiles '
          'a kick flashes (a new random few on every kick)')
    g.inp('Kick Glow', 'FLOAT', 3.0, 0.0, 50.0, key='KickGlow', description='How bright they flash')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow', description='How much brighter the tiles are in the '
          'drop (and more of them flash)')
    g.inp('Fade (m)', 'FLOAT', 30.0, 0.5, 1000.0, subtype='DISTANCE', key='Fade', description='How quickly the far '
          'tiles fade into the dark')
    g.panel('Flight')
    g.inp('Speed (tiles per beat)', 'FLOAT', 0.5, -16.0, 16.0, key='Speed', description='Tiles the floor flies '
          'toward you each beat')
    g.inp('Ease', 'FLOAT', 1.0, 1.0, 8.0, description='1: an even glide at the tempo; higher: a surge on each beat, '
          'then a hold')
    g.inp('Tilt', 'FLOAT', 8.0, -180.0, 180.0, description='Degrees the corridor is rolled (his tilted camera)')
    g.inp('Roll (turns per bar)', 'FLOAT', 0.0, -4.0, 4.0, key='Roll', description='The corridor turning round you on '
          'the bar')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The tiles (Wavy Tiles surface: dark metal, the glowing ones blue or '
          'orange by mx_alt)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    fps = g.socket('FPS')
    now = nb.div(C.frame, fps)
    T = g.socket('Tile')
    travel = _travel(nb, g, C)
    fl = nb.math('FLOOR', travel)
    fr = nb.sub(travel, fl)
    cols, rows = g.socket('Columns'), g.socket('Rows')
    W, L = nb.mul(cols, T), nb.mul(rows, T)
    seed = g.socket('Seed')
    kick = C.chan_at_s(react, C.frame)
    nb.next_col()
    # ---- the floor: a grid of tiles from the near end, flying toward you (a tile kept by its own number as it
    # flies), every face split off on its own
    one = nb.node('FunctionNodeIntegerMath', props={'operation': 'ADD'})
    nb.set(one, 0, cols)
    nb.set(one, 1, 1)
    two = nb.node('FunctionNodeIntegerMath', props={'operation': 'ADD'})
    nb.set(two, 0, rows)
    nb.set(two, 1, 1)
    gn = nb.node('GeometryNodeMeshGrid', {'Size X': W, 'Size Y': L, 'Vertices X': one.outputs[0],
                                          'Vertices Y': two.outputs[0]})
    grid = nb.store(gn.outputs['Mesh'], 'mx_guv', gn.outputs['UV Map'], data_type='FLOAT_VECTOR', domain='CORNER')
    grid = nb.node('GeometryNodeTransform', {'Geometry': grid, 'Translation': nb.xyz(
        0.0, nb.sub(nb.madd(L, 0.5, g.socket('Near')), nb.mul(fr, T)), nb.mul(g.socket('Eye'), -1.0))}).outputs[0]
    grid = nb.node('GeometryNodeSplitEdges', {'Mesh': grid}).outputs[0]
    fx, fy, _fz = nb.sep(nb.position())                    # (on the face domain: the tile's middle)
    col = nb.math('FLOOR', nb.div(nb.add(fx, nb.mul(W, 0.5)), T))
    row = nb.math('ROUND', nb.add(nb.div(nb.sub(fy, g.socket('Near')), T), nb.sub(fr, 0.5)))
    grid = nb.store(grid, 'mxw_id', nb.float_to_int(nb.madd(nb.add(row, fl), cols, col)), data_type='INT',
                    domain='FACE')
    # (v32: each tile's own 0..1 coordinates, for its CRT screen: the grid's UV less the tile's middle, x tiles)
    grid = nb.store(grid, 'mx_gc', nb.named('mx_guv', 'FLOAT_VECTOR'), data_type='FLOAT_VECTOR', domain='FACE')
    tuv = nb.vmath('ADD', nb.vmath('MULTIPLY', nb.vmath('SUBTRACT', nb.named('mx_guv', 'FLOAT_VECTOR'),
                                                        nb.named('mx_gc', 'FLOAT_VECTOR')), nb.xyz(cols, rows, 0.0)),
                   nb.xyz(0.5, 0.5, 0.0))
    grid = nb.store(grid, 'mx_tuv', tuv, data_type='FLOAT_VECTOR', domain='CORNER')
    for nm in ('mx_guv', 'mx_gc'):
        grid = nb.node('GeometryNodeRemoveAttribute', {'Geometry': grid, 'Name': nm}).outputs[0]
    nb.next_col()
    # ---- the swell: his moving clouds on the land's own coordinates (they fly with the tiles), the bass swelling
    # them, and the kick's ripple running out from under the camera (the point d metres out rises with the kick of
    # d / speed ago: it starts on the hit, right in front of you)
    x, y, _z = nb.sep(nb.position())
    yl = nb.add(y, nb.mul(travel, T))
    ss = g.socket('SwellScale')
    f = _noise(nb, nb.xyz(nb.mul(x, ss), nb.mul(yl, ss), nb.mul(seed, 0.173)), 1.0,
               w=nb.mul(now, g.socket('SwellSpeed')), detail=1.0)
    amp = nb.mul(g.socket('Swell'), nb.madd(_bass_avg(nb, C), g.socket('BassSwell'), 1.0))
    dist = nb.math('SQRT', nb.add(nb.mul(x, x), nb.mul(y, y)))
    fk = nb.sub(C.frame, nb.mul(nb.div(dist, nb.math('MAXIMUM', g.socket('RippleSpeed'), 0.01)), fps))
    kr = None
    for off, w in ((-1.0, 0.25), (0.0, 0.5), (1.0, 0.25)):
        v = nb.mul(_at_frame(nb, C, react, nb.add(fk, off)), w)
        kr = v if kr is None else nb.add(kr, v)
    rip = nb.mul(nb.mul(kr, g.socket('Ripple')), nb.math('EXPONENT', nb.div(dist, -25.0)))
    grid = nb.node('GeometryNodeSetPosition', {'Geometry': grid, 'Offset': nb.xyz(
        0.0, 0.0, nb.add(nb.mul(nb.mul(nb.sub(f, 0.5), 2.0), amp), rip))}).outputs[0]
    # his order: the swell first, then the gap and the thickness - each flat tile leans with the waves
    grid = nb.node('GeometryNodeScaleElements', props={'domain': 'FACE'},
                   inputs={'Geometry': grid, 'Scale': nb.sub(1.0, g.socket('Gap'))}).outputs[0]
    nb.next_col()
    # ---- every tile's light, as the music plays: a sparse few glowing (blue, some orange) with their band, a new
    # random few flashing on each kick, more in the drop; stored on the tile (its faces) before it gets its sides
    tid = nb.named('mxw_id', 'INT')
    fx2, fy2, _fz2 = nb.sep(nb.position())
    glowing = nb.compare('LESS_THAN', _rand(nb, 0.0, 1.0, tid, seed), g.socket('Glowing'))
    orange = nb.compare('LESS_THAN', _rand(nb, 0.0, 1.0, tid, nb.add(seed, 1)), g.socket('Orange'))
    b01 = nb.clamp(nb.div(nb.math('ABSOLUTE', fx2), nb.math('MAXIMUM', nb.mul(W, 0.5), 0.01)), 0.0, 1.0)
    lvl = nb.math('MINIMUM', nb.math('POWER', nb.math('MAXIMUM', _spec_t(nb, C, src, C.frame, nb.mul(
        b01, nb.sub(g.socket('Bands'), 1.0))), 0.0), g.socket('Curve')), 1.3)
    strike = nb.float_to_int(nb.math('FLOOR', C.chan_at('ch_kick_acc', C.frame)))
    drop = C.chan_at('ch_drop', C.frame)
    share = nb.mul(g.socket('KickTiles'), nb.madd(drop, 0.8, 1.0))
    kset = nb.compare('LESS_THAN', _rand(nb, 0.0, 1.0, tid, nb.add(strike, nb.add(seed, 101))), share)
    dd = nb.math('MAXIMUM', nb.sub(fy2, g.socket('Near')), 0.0)
    fade = nb.math('EXPONENT', nb.div(nb.mul(dd, -1.0), g.socket('Fade')))
    fade = nb.mul(fade, nb.map_range(fy2, nb.sub(nb.add(g.socket('Near'), L), nb.mul(T, 4.0)),
                                     nb.add(g.socket('Near'), L), 1.0, 0.0, interp='SMOOTHSTEP'))
    light = nb.add(nb.mul(glowing, nb.madd(lvl, g.socket('BandGlow'), g.socket('Rest'))),
                   nb.mul(nb.mul(kset, nb.math('MINIMUM', kick, 1.5)), g.socket('KickGlow')))
    light = nb.mul(nb.mul(light, nb.madd(drop, g.socket('DropGlow'), 1.0)), fade)
    on = nb.math('MAXIMUM', glowing, kset)
    # (v32: HUD Tiles - a share of the tiles shows a readout on its screen: 1 a ring, 2 a crosshair, 3 level bars,
    # 4 a waveform line (drawn by the surface's CRT))
    hud = nb.compare('LESS_THAN', _rand(nb, 0.0, 1.0, tid, nb.add(seed, 7)), g.socket('HudTiles'))
    glyph = nb.mul(hud, nb.add(nb.math('FLOOR', _rand(nb, 0.0, 3.999, tid, nb.add(seed, 8))), 1.0))
    for nm, v in (('mx_glow', light), ('mx_val', nb.clamp(nb.madd(lvl, 0.7, nb.mul(kick, 0.5)), 0.0, 1.5)),
                  ('mx_age', 0.0), ('mx_u', b01), ('mx_kick', nb.mul(kick, kset)), ('mx_alt', orange),
                  ('mx_part', on), ('mx_glyph', glyph)):
        grid = nb.store(grid, nm, v, domain='FACE')
    grid = nb.node('GeometryNodeRemoveAttribute', {'Geometry': grid, 'Name': 'mxw_id'}).outputs[0]
    # the thickness: each tile raised into a slab (its sides carry its light)
    grid = nb.node('GeometryNodeExtrudeMesh', props={'mode': 'FACES'},
                   inputs={'Mesh': grid, 'Individual': True, 'Offset Scale': g.socket('Thickness')}).outputs['Mesh']
    nb.next_col()
    # ---- the ceiling: his mirror of the floor, Height above it; then the whole corridor tilted and rolled round you
    ceil = nb.node('GeometryNodeTransform', {'Geometry': grid, 'Scale': (1.0, 1.0, -1.0), 'Translation': nb.xyz(
        0.0, 0.0, nb.sub(g.socket('Height'), nb.mul(g.socket('Eye'), 2.0)))}).outputs[0]
    ceil = nb.node('GeometryNodeFlipFaces', {'Mesh': ceil}).outputs[0]
    ceil = nb.switch('GEOMETRY', nb.compare('GREATER_THAN', g.socket('Ceiling'), 0.5), nb.node(
        'GeometryNodeJoinGeometry').outputs[0], ceil)
    geo = _join(nb, grid, ceil)
    ang = nb.madd(g.socket('Tilt'), math.pi / 180.0, nb.mul(nb.mul(_smooth(nb, C, 'ch_bar'), g.socket('Roll')), TAU))
    px, py, pz = nb.sep(nb.position())
    ca, sa = nb.math('COSINE', ang), nb.math('SINE', ang)
    geo = nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Position': nb.xyz(
        nb.sub(nb.mul(px, ca), nb.mul(pz, sa)), py, nb.madd(px, sa, nb.mul(pz, ca)))}).outputs[0]
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = V31_VERSION
    return t


def _at_frame(nb, C, name_sock, ft):
    """A React To channel (a menu's socket) at a fractional frame, the frames either side mixed."""
    f0 = nb.math('FLOOR', ft)
    return nb.mixf(nb.sub(ft, f0), C.chan_at_s(name_sock, f0), C.chan_at_s(name_sock, nb.add(f0, 1.0)))


BUILDERS = {'MX WavyTiles': build_wavy_tiles}
for _b in BUILDERS.values():
    _b.version = V31_VERSION
