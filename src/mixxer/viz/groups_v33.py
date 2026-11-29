"""v33 visualizers (geometry nodes), the music read like groups.py's (MX_DATA_*: plays, scrubs and renders exactly,
nothing running at render time):

  MX ShardField  broken shards flying at you (round 6, on Isoline Canyon: "broken shards flying ... that react like
                 this in the crt outline"; on Hyperspace Storm: "the hologram effects flying at the screen"): a long
                 field of shards round the camera's path - jagged flat shards, or flat HUD tiles (Shape 1) - flown
                 toward you at so many metres a beat, tumbling on the beat, pushed out on the kick; a delay line like the
                 tunnels' (the shard d metres ahead shows the music of d / Light Speed ago), so every hit is born at the
                 front and races away into the field, each shard lit by its band (lows at the bottom). Stores mx_val,
                 mx_glow, mx_kick (the hit at its depth), mx_uv (a tile's cell), mx_kind, so it wears the CRT Outline,
                 the HUD Masks or any other surface
"""
import math

from .groups import REACT_CHANNELS, SPEC_SOURCES, WAVE_SOURCES, Ctx, _join, _menu_default, data_inputs
from .groups_art import _rand, _store_all
from .groups_v26 import _mirror_band, _stepped
from .groups_v29b import _at_t, _beat_corners, _corner_bend, _euler_rot, _hits, _imul, _light_inputs, _moment, \
    _peak, _smooth, _spec_t
from .nodes import NB, Iface, new_tree

V33_VERSION = 1
# v34 (round 7): groups changed since, at their own versions (the rest stay at V33_VERSION)
V34_VERSIONS = {'MX LightningTree': 5, 'MX PlasmaBridge': 2, 'MX DoorHall': 5}      # (v35: LightningTree, DoorHall 3;
# v36: LightningTree 4 - its strike lights; DoorHall 4 - even turns, the maze, a door on each wall; v37: LightningTree
# 5 - Bolts (light only); DoorHall 5 - Doors Shut, the camera kept clear of the walls at the turns)
TAU = 2 * math.pi


def build_shard_field():
    t = new_tree('MX ShardField')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum: each shard its band, by where it is round the '
          'path (lows at the bottom, highs at the top, mirrored)')
    g.inp('React To', 'MENU', key='React', description='The hits that light the shards (born at the front, racing '
          'away into the field)')
    g.inp('Waveform', 'MENU', key='WSource', description="The waveform whose peaks are the light of those hits")
    g.panel('Field')
    g.inp('Shape', 'INT', 0, 0, 1, description='0: jagged flat shards; 1: flat HUD tiles facing you (the HUD Masks '
          'surface draws a frame, plus icons and rings on them)')
    g.inp('Shards', 'INT', 500, 1, 20000)
    g.inp('Length', 'FLOAT', 80.0, 1.0, 1000.0, subtype='DISTANCE', description='How deep the field is (it wraps)')
    g.inp('Spread', 'FLOAT', 9.0, 0.1, 200.0, subtype='DISTANCE', description='How far out from the path they fly')
    g.inp('Hole', 'FLOAT', 1.2, 0.0, 100.0, subtype='DISTANCE', description='The clear core round the path (nothing '
          'flies into the lens)')
    g.inp('Near End', 'FLOAT', -3.0, -1000.0, 1000.0, subtype='DISTANCE', key='Near', description='Where they pass '
          'behind the camera')
    g.inp('Size', 'FLOAT', 0.6, 0.01, 50.0, subtype='DISTANCE')
    g.inp('Size Jitter', 'FLOAT', 0.6, 0.0, 1.0, subtype='FACTOR', key='Jitter')
    g.inp('Thinness', 'FLOAT', 0.18, 0.01, 1.0, subtype='FACTOR', description='How flat a shard is')
    g.inp('Jag', 'FLOAT', 0.4, 0.0, 1.0, subtype='FACTOR', description='How broken (jagged) a shard is')
    g.inp('Tumble (turns per beat)', 'FLOAT', 0.12, 0.0, 4.0, key='Tumble')
    g.inp('Tumble Ease', 'FLOAT', 3.0, 1.0, 8.0, key='TEase', description='1: an even tumble; higher: a snap on each '
          'beat, then a hold')
    g.inp('Face You', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='Face', description='1: the pieces face the '
          'camera (tiles), 0: turned every way')
    g.inp('Kick Push', 'FLOAT', 0.6, 0.0, 20.0, subtype='DISTANCE', key='Push', description='How far a kick pushes '
          'them out from the path')
    g.inp('Kick Spin', 'FLOAT', 0.4, 0.0, 10.0, key='KSpin', description='How far a kick spins them (turns)')
    g.panel('Light')
    _light_inputs(g, 60.0, 1.6, 0.4, 'How fast the light runs into the field (m/s): the shard d metres ahead shows '
                  'the song of d / speed seconds ago')
    g.inp('Band Glow', 'FLOAT', 1.0, 0.0, 20.0, key='BandGlow')
    g.inp('Curve', 'FLOAT', 2.0, 0.25, 8.0, description='Shapes the levels: higher = only the loud bands light up')
    g.inp('Lit', 'FLOAT', 0.15, 0.0, 1.0, subtype='FACTOR', description='The share of shards glowing three times as '
          'bright')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.inp('Fade (m)', 'FLOAT', 40.0, 0.5, 1000.0, subtype='DISTANCE', key='Fade', description='How quickly the far '
          'ones fade into the dark')
    g.panel('Flight')
    g.inp('Speed (m per beat)', 'FLOAT', 6.0, -100.0, 100.0, key='Speed')
    g.inp('Ease', 'FLOAT', 1.0, 1.0, 8.0, description='1: an even glide at the tempo; higher: a surge on each beat')
    g.inp('Drop Rush', 'FLOAT', 0.5, 0.0, 4.0, key='Rush', description='How much faster they fly in the drop')
    g.panel('Look')
    g.inp('Cells', 'INT', 1, 1, 8, description='HUD tiles: cells across a tile')
    g.inp('Rings', 'FLOAT', 0.3, 0.0, 1.0, subtype='FACTOR', description='HUD tiles: the share with quartered rings')
    g.inp('Panels', 'FLOAT', 0.2, 0.0, 1.0, subtype='FACTOR', description='HUD tiles: the share with a lit panel')
    g.inp('Material', 'MATERIAL')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    wsrc = nb.menu_switch(g.socket('WSource'), WAVE_SOURCES)
    seed = g.socket('Seed')
    bclk = _smooth(nb, C, 'ch_beat')
    drop = _smooth(nb, C, 'ch_drop')
    # the flight: metres flown, from the beat clock (eased per beat), faster in the drop
    flown = nb.mul(_stepped(nb, bclk, g.socket('Ease')), g.socket('Speed'))
    flown = nb.mul(flown, nb.madd(drop, g.socket('Rush'), 1.0))
    L = g.socket('Length')
    kick = _smooth(nb, C, 'ch_kick')
    nb.next_col()
    # ---- one point a shard: its place in the field, flown toward you and wrapped
    pts = nb.node('GeometryNodePoints', {'Count': g.socket('Shards'), 'Radius': 0.01}).outputs[0]
    i = nb.index()

    def rnd(lo, hi, salt):
        return _rand(nb, lo, hi, i, nb.math('ADD', seed, float(salt)))
    r = nb.madd(nb.math('SQRT', rnd(0.0, 1.0, 1)), nb.sub(g.socket('Spread'), g.socket('Hole')), g.socket('Hole'))
    a = rnd(0.0, TAU, 2)
    y0 = rnd(0.0, 1.0, 3)
    y = nb.madd(nb.math('FRACT', nb.sub(y0, nb.div(flown, nb.math('MAXIMUM', L, 0.01)))), L, g.socket('Near'))
    d, tt, ft = _moment(nb, g, C, y)
    hit = nb.mul(_hits(nb, g, C, react, ft), _peak(nb, C, wsrc, nb.div(ft, g.socket('FPS'))))
    a01 = nb.div(a, TAU)
    band = _mirror_band(nb, g, nb.add(a01, 0.25))
    lvl = nb.math('MINIMUM', nb.math('POWER', nb.math('MAXIMUM', _spec_t(nb, C, src, ft, band), 0.0),
                                     g.socket('Curve')), 1.3)
    push = nb.mul(nb.mul(g.socket('Push'), nb.math('MINIMUM', kick, 1.5)), rnd(0.4, 1.0, 4))
    rr = nb.add(r, push)
    pos = nb.xyz(nb.mul(rr, nb.math('COSINE', a)), y, nb.mul(rr, nb.math('SINE', a)))
    pts = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Position': pos}).outputs[0]
    near = nb.math('MAXIMUM', nb.sub(y, g.socket('Near')), 0.0)
    fade = nb.math('EXPONENT', nb.div(nb.mul(near, -1.0), g.socket('Fade')))
    # (the far end and the near pass fade to nothing: a shard never pops in or out)
    yn = nb.div(nb.sub(y, g.socket('Near')), nb.math('MAXIMUM', L, 0.01))
    fade = nb.mul(fade, nb.mul(nb.map_range(yn, 0.85, 1.0, 1.0, 0.0, interp='SMOOTHSTEP'),
                               nb.map_range(yn, 0.0, 0.03, 0.0, 1.0, interp='SMOOTHSTEP')))
    lit = nb.madd(nb.compare('LESS_THAN', rnd(0.0, 1.0, 5), g.socket('Lit')), 2.0, 1.0)
    glow = nb.mul(nb.mul(fade, nb.madd(drop, g.socket('DropGlow'), 1.0)),
                  nb.add(nb.mul(nb.madd(lvl, g.socket('BandGlow'), g.socket('Rest')), lit),
                         nb.mul(hit, g.socket('HitGlow'))))
    pts = _store_all(nb, pts, nb.clamp(nb.madd(lvl, 0.6, nb.mul(hit, 0.6)), 0.0, 1.5), 0.0, a01,
                     nb.mul(hit, g.socket('HitGlow')))
    pts = nb.store(nb.store(pts, 'mx_glow', glow), 'mx_hit', nb.mul(hit, g.socket('HitGlow')))
    pts = nb.store(nb.store(pts, 'mx_lvl', lvl), 'mx_rest', g.socket('Rest'))
    pts = nb.store(pts, 'mx_sid', i)
    kr = rnd(0.0, 1.0, 9)
    pts = nb.store(pts, 'mx_kind', nb.add(nb.compare('LESS_THAN', kr, g.socket('Rings')),
                                          nb.mul(nb.mul(nb.compare('GREATER_EQUAL', kr, g.socket('Rings')),
                                                        nb.compare('LESS_THAN', kr, nb.add(g.socket('Rings'),
                                                                                           g.socket('Panels')))),
                                                 2.0)))
    pts = nb.store(pts, 'mx_blink', nb.compare('GREATER_THAN', _rand(nb, 0.0, 1.0, i, nb.float_to_int(
        nb.madd(nb.math('FLOOR', bclk), 13.0, 47.0))), 0.25))
    pts = nb.store(pts, 'mx_rot', nb.mul(_stepped(nb, bclk, 3.0), math.pi / 4.0))
    nb.next_col()
    # ---- the pieces: a jagged shard (an icosphere flattened, its points pushed about per shard after realizing) or
    # a flat tile facing the camera (its cell coordinates for the HUD)
    ico = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': 1}).outputs['Mesh']
    ico = nb.node('GeometryNodeTransform', {'Geometry': ico, 'Scale': nb.xyz(1.0, g.socket('Thinness'),
                                                                              0.7)}).outputs[0]
    tile = nb.node('GeometryNodeMeshGrid', {'Size X': 2.0, 'Size Y': 2.0, 'Vertices X': 2,
                                            'Vertices Y': 2}).outputs[0]
    tp = nb.position()
    tx, ty, _tz = nb.sep(tp)
    cells = g.socket('Cells')
    tile = nb.store(tile, 'mx_uv', nb.xyz(nb.mul(nb.madd(tx, 0.5, 0.5), cells), nb.mul(nb.madd(ty, 0.5, 0.5), cells),
                                          0.0), data_type='FLOAT_VECTOR')
    tile = nb.node('GeometryNodeSetPosition', {'Geometry': tile, 'Position': nb.xyz(tx, 0.0, ty)}).outputs[0]
    piece = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'},
                    inputs={'Switch': nb.compare('GREATER_THAN', g.socket('Shape'), 0.5), 'False': ico,
                            'True': tile}).outputs[0]
    # turned: random every way (Face You 0) or toward you, tumbling on the beat, spun on the kick
    tum = nb.mul(_stepped(nb, nb.mul(bclk, 1.0), g.socket('TEase')), nb.mul(g.socket('Tumble'), TAU))
    ks = nb.mul(nb.mul(nb.math('MINIMUM', kick, 1.5), g.socket('KSpin')), TAU)
    face = nb.sub(1.0, g.socket('Face'))
    rx = nb.mul(nb.madd(tum, rnd(-1.0, 1.0, 6), rnd(0.0, TAU, 7)), face)
    rz = nb.madd(nb.add(tum, ks), rnd(-1.0, 1.0, 8), nb.mul(rnd(0.0, TAU, 10), face))
    rot = _euler_rot(nb, rx, nb.mul(rnd(0.0, TAU, 11), face), rz)
    sc = nb.mul(g.socket('Size'), nb.madd(rnd(-1.0, 1.0, 12), nb.mul(g.socket('Jitter'), 0.5), 1.0))
    inst = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': piece, 'Rotation': rot,
                                                    'Scale': sc}).outputs[0]
    geo = nb.node('GeometryNodeRealizeInstances', {'Geometry': inst}).outputs[0]
    nb.next_col()
    # (each shard broken its own way: its points pushed about by a noise of their place and its own number)
    nz = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '4D'},
                 inputs={'Vector': nb.position(), 'W': nb.mul(nb.named('mx_sid'), 1.37),
                         'Scale': nb.div(2.6, nb.math('MAXIMUM', g.socket('Size'), 0.01)), 'Detail': 0.0})
    off = nb.vmath('SUBTRACT', nb.out(nz, 'Color'), (0.5, 0.5, 0.5))
    off = nb.vmath('SCALE', off, scale=nb.mul(nb.mul(g.socket('Jag'), nb.mul(g.socket('Size'), 2.2)),
                                              nb.sub(1.0, nb.compare('GREATER_THAN', g.socket('Shape'), 0.5))))
    geo = nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Offset': off}).outputs[0]
    geo = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': geo, 'Shade Smooth': False}).outputs[0]
    geo = nb.node('GeometryNodeRemoveAttribute', {'Geometry': geo, 'Name': 'mx_sid'}).outputs[0]
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'WSource', 'Mix')
    t['mx_version'] = V33_VERSION
    return t



# ------------------------------------------------------------------------------------ MX FieldCage (wo1fs S11)
def _shell_band(nb, g, s, S):
    """The band of shell s of S (lows inside, highs outside)."""
    return nb.mul(nb.div(s, nb.math('MAXIMUM', nb.sub(S, 1.0), 1.0)), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.7))


def build_field_cage():
    """wo1fs' cage of field lines (their scene S11, Break Those Bones 6:30): the lines of a magnet's field bowing
    round a chrome core - Shells shells of Lines lines, r = L sin^2(theta) stretched along the axis - turning slowly
    about it; five glowing ropes waving across the whole frame and faint rays behind. The music: each shell its band
    (lows inside), swelling and glowing with it; every hit light leaving the core and running out along every line
    to its far bow (a delay line along the line: the point u of the way out shows the hit of u x Run seconds ago),
    the cage swelling on the kick, a few lines flashing on the snare, the ropes waving with the bass as it runs out
    from the middle along them, the rays pulsing on the kick. mx_part: 0 lines, 1 ropes, 2 rays, 3 the core."""
    t = new_tree('MX FieldCage')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum: each shell its band (lows inside, highs out)')
    g.inp('React To', 'MENU', key='React', description='The hits whose light runs out along the lines')
    g.inp('Waveform', 'MENU', key='WSource', description="The waveform whose peaks are that light")
    g.panel('Cage')
    g.inp('Shells', 'INT', 5, 1, 16)
    g.inp('Lines', 'INT', 14, 1, 64, description='Lines in each shell, round the axis')
    g.inp('Points', 'INT', 65, 8, 400, description='Points along each line')
    g.inp('Size', 'FLOAT', 1.3, 0.05, 50.0, subtype='DISTANCE', description="The inner shell's reach (wo1fs: 1.3, "
          "the others 1.3 times the last)")
    g.inp('Growth', 'FLOAT', 1.31, 1.0, 3.0)
    g.inp('Stretch', 'FLOAT', 1.6, 0.2, 5.0, description='The bows stretched along the axis (wo1fs: 1.6)')
    g.inp('Turn (turns per bar)', 'FLOAT', 0.05, -4.0, 4.0, key='Turn', description='The cage turning about its axis')
    g.inp('Beat Turn', 'FLOAT', 0.0, -1.0, 1.0, key='BeatTurn', description='A snap round the axis on every beat '
          '(turns)')
    g.inp('Kick Swell', 'FLOAT', 0.25, 0.0, 4.0, key='KSwell', description='How much the cage swells on the kick')
    g.inp('Band Swell', 'FLOAT', 0.3, 0.0, 4.0, key='BSwell', description='How much each shell swells with its band')
    g.inp('Breath', 'FLOAT', 0.08, 0.0, 1.0, description='A slow breath in and out (a bar long)')
    g.panel('Light')
    g.inp('Run (s)', 'FLOAT', 0.4, 0.01, 10.0, key='Run', description='How long a hit\'s light takes to run out from '
          'the core to the far bow of a line')
    g.inp('Hit Glow', 'FLOAT', 2.0, 0.0, 50.0, key='HitGlow')
    g.inp('Snare Hits', 'FLOAT', 0.7, 0.0, 4.0, key='Snare')
    g.inp('Rest', 'FLOAT', 0.5, 0.0, 10.0)
    g.inp('Band Glow', 'FLOAT', 1.0, 0.0, 20.0, key='BandGlow')
    g.inp('Curve', 'FLOAT', 2.0, 0.25, 8.0)
    g.inp('Snare Lines', 'FLOAT', 0.12, 0.0, 1.0, subtype='FACTOR', key='SnareLines', description='The share of lines '
          'flashing on the snare (a new few each)')
    g.inp('Drop Glow', 'FLOAT', 0.6, 0.0, 10.0, key='DropGlow')
    g.panel('Ropes')
    g.inp('Ropes', 'INT', 5, 0, 32, description='Glowing ropes across the whole frame')
    g.inp('Rope Length', 'FLOAT', 26.0, 1.0, 200.0, subtype='DISTANCE', key='RopeLen')
    g.inp('Rope Width', 'FLOAT', 0.04, 0.001, 1.0, subtype='DISTANCE', key='RopeW')
    g.inp('Rope Wave', 'FLOAT', 0.9, 0.0, 10.0, subtype='DISTANCE', key='RopeWave', description='How far the bass '
          'waves them')
    g.inp('Rope Speed', 'FLOAT', 7.0, 0.1, 100.0, key='RopeSpeed', description='How fast (m/s) the bass runs out '
          'along them from the middle')
    g.inp('Rope Glow', 'FLOAT', 0.5, 0.0, 10.0, key='RopeGlow')
    g.panel('Core')
    g.inp('Core', 'FLOAT', 0.55, 0.0, 20.0, subtype='DISTANCE', description='The chrome core\'s radius (0: none)')
    g.inp('Core Material', 'MATERIAL', key='CoreMat')
    g.inp('Rays', 'INT', 8, 0, 64, description='Faint rays behind the cage')
    g.inp('Ray Glow', 'FLOAT', 0.3, 0.0, 10.0, key='RayGlow')
    g.panel('Look')
    g.inp('Thickness', 'FLOAT', 0.006, 0.0005, 0.5, subtype='DISTANCE', description='The field lines\' wire')
    g.inp('Material', 'MATERIAL', description='The lines, ropes and rays (Phosphor: a dull CRT trace)')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    wsrc = nb.menu_switch(g.socket('WSource'), WAVE_SOURCES)
    seed = g.socket('Seed')
    bclk = _smooth(nb, C, 'ch_beat')
    bar = _smooth(nb, C, 'ch_bar')
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    snare = nb.math('MINIMUM', _smooth(nb, C, 'ch_snare'), 1.5)
    drop = _smooth(nb, C, 'ch_drop')
    fps = g.socket('FPS')
    nb.next_col()
    # ---- the field lines: one point per (shell, line, point)
    S, K, P = g.socket('Shells'), g.socket('Lines'), g.socket('Points')
    KP = _imul(nb, K, P)
    pts = nb.node('GeometryNodePoints', {'Count': _imul(nb, S, KP), 'Radius': 0.01}).outputs[0]
    i = nb.index()
    sh = nb.math('FLOOR', nb.div(i, KP))
    lk = nb.math('FLOORED_MODULO', nb.math('FLOOR', nb.div(i, P)), K)
    p = nb.math('FLOORED_MODULO', i, P)
    u = nb.div(p, nb.math('MAXIMUM', nb.sub(P, 1.0), 1.0))
    th = nb.madd(u, math.pi - 0.24, 0.12)
    lid = nb.float_to_int(nb.madd(sh, 64.0, lk))
    lvl = nb.math('MINIMUM', nb.math('POWER', nb.math('MAXIMUM', C.spec_at(src, C.frame, _shell_band(nb, g, sh, S)),
                                                      0.0), g.socket('Curve')), 1.3)
    breath = nb.mul(g.socket('Breath'), nb.math('SINE', nb.mul(bar, TAU)))
    L = nb.mul(nb.mul(g.socket('Size'), nb.math('POWER', g.socket('Growth'), sh)),
               nb.add(nb.add(1.0, breath), nb.madd(lvl, g.socket('BSwell'), nb.mul(kick, g.socket('KSwell')))))
    st = nb.math('SINE', th)
    r = nb.mul(L, nb.mul(st, st))
    x = nb.mul(nb.mul(r, nb.math('COSINE', th)), g.socket('Stretch'))
    rho = nb.mul(r, st)
    turn = nb.mul(nb.madd(bar, g.socket('Turn'), nb.mul(_stepped(nb, bclk, 4.0), g.socket('BeatTurn'))), TAU)
    psi = nb.add(nb.add(nb.mul(nb.div(lk, nb.math('MAXIMUM', K, 1.0)), TAU),
                        _rand(nb, -0.05, 0.05, lid, nb.math('ADD', seed, 1.0))), turn)
    pts = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Position': nb.xyz(
        x, nb.mul(rho, nb.math('COSINE', psi)), nb.mul(rho, nb.math('SINE', psi)))}).outputs[0]
    # the light: a hit runs out from the core along the line (out = 0 at the poles, 1 at the bow)
    out = nb.mul(nb.math('MINIMUM', u, nb.sub(1.0, u)), 2.0)
    ft = nb.sub(C.frame, nb.mul(nb.mul(out, g.socket('Run')), fps))
    hit = nb.clamp(nb.madd(_at_t(nb, C, 'ch_snare', ft), g.socket('Snare'), _at_t(nb, C, react, ft, sock=True)),
                   0.0, 1.5)
    hit = nb.mul(hit, nb.math('MINIMUM', nb.mul(_peak(nb, C, wsrc, nb.div(ft, fps)), 2.0), 1.0))
    snl = nb.compare('LESS_THAN', _rand(nb, 0.0, 1.0, lid, nb.float_to_int(
        nb.madd(nb.math('FLOOR', bclk), 7.0, 5.0))), g.socket('SnareLines'))
    glow = nb.add(nb.madd(lvl, g.socket('BandGlow'), g.socket('Rest')),
                  nb.madd(hit, g.socket('HitGlow'), nb.mul(nb.mul(snl, snare), 3.0)))
    glow = nb.mul(glow, nb.madd(drop, g.socket('DropGlow'), 1.0))
    pts = _store_all(nb, pts, nb.clamp(nb.madd(lvl, 0.7, nb.mul(hit, 0.5)), 0.0, 1.5), 0.0, u, hit)
    pts = nb.store(nb.store(pts, 'mx_glow', glow), 'mx_part', 0.0)
    pts = nb.store(pts, 'mx_th', nb.mul(g.socket('Thickness'), nb.madd(nb.math('MINIMUM', hit, 1.5), 0.6, 1.0)))
    lines = nb.node('GeometryNodePointsToCurves', {'Points': pts, 'Curve Group ID': lid, 'Weight': p}).outputs[0]
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 4, 'Radius': 1.0}).outputs['Curve']
    lines = nb.node('GeometryNodeCurveToMesh', {'Curve': lines, 'Profile Curve': prof, 'Scale': nb.named('mx_th'),
                                                'Fill Caps': False}).outputs[0]
    nb.next_col()
    # ---- the ropes: across the frame, the bass running out from the middle along them as waves
    RP = 180
    R_ = g.socket('Ropes')
    rp = nb.node('GeometryNodePoints', {'Count': _imul(nb, R_, RP), 'Radius': 0.01}).outputs[0]
    ri = nb.index()
    rk = nb.math('FLOOR', nb.div(ri, float(RP)))
    rq = nb.div(nb.math('FLOORED_MODULO', ri, float(RP)), float(RP - 1))
    rkid = nb.float_to_int(rk)
    rx = nb.mul(nb.sub(rq, 0.5), g.socket('RopeLen'))
    ry = _rand(nb, -1.5, 1.0, rkid, nb.math('ADD', seed, 11.0))
    rz = _rand(nb, -0.9, 0.9, rkid, nb.math('ADD', seed, 12.0))
    ph = _rand(nb, 0.0, TAU, rkid, nb.math('ADD', seed, 13.0))
    tsec = nb.div(C.frame, fps)
    fdel = nb.sub(C.frame, nb.mul(nb.div(nb.math('ABSOLUTE', rx), g.socket('RopeSpeed')), fps))
    env = nb.madd(_at_t(nb, C, 'ch_bass', fdel), 0.8, 0.2)
    wav = nb.math('SINE', nb.add(nb.sub(nb.mul(rx, 0.55), nb.mul(tsec, 1.7)), ph))
    wav2 = nb.math('SINE', nb.add(nb.add(nb.mul(rx, 0.31), nb.mul(tsec, 1.1)), nb.mul(ph, 1.7)))
    amp = nb.mul(g.socket('RopeWave'), env)
    rpos = nb.xyz(rx, nb.madd(nb.mul(wav2, amp), 0.6, ry), nb.madd(wav, amp, rz))
    rp = nb.node('GeometryNodeSetPosition', {'Geometry': rp, 'Position': rpos}).outputs[0]
    edge = nb.map_range(nb.math('ABSOLUTE', nb.sub(rq, 0.5)), 0.38, 0.5, 1.0, 0.0, interp='SMOOTHSTEP')
    rp = _store_all(nb, rp, nb.mul(env, 0.6), 0.0, rq, 0.0)
    rp = nb.store(nb.store(rp, 'mx_glow', nb.mul(nb.mul(g.socket('RopeGlow'), env), edge)), 'mx_part', 1.0)
    ropes = nb.node('GeometryNodePointsToCurves', {'Points': rp, 'Curve Group ID': rkid, 'Weight': rq}).outputs[0]
    rprof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 6,
                                                         'Radius': g.socket('RopeW')}).outputs['Curve']
    ropes = nb.node('GeometryNodeCurveToMesh', {'Curve': ropes, 'Profile Curve': rprof, 'Fill Caps': False}).outputs[0]
    ropes = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': ropes, 'Shade Smooth': True}).outputs[0]
    # ---- the rays behind: thin planes out from the middle, faint, pulsing on the kick
    ray = nb.node('GeometryNodeMeshGrid', {'Size X': 15.0, 'Size Y': 0.06, 'Vertices X': 2,
                                           'Vertices Y': 2}).outputs[0]
    ray = nb.node('GeometryNodeSetPosition', {'Geometry': ray, 'Offset': (7.5, 0.0, 0.0)}).outputs[0]
    rax, ray_y, _raz = nb.sep(nb.position())
    ray = nb.node('GeometryNodeSetPosition', {'Geometry': ray, 'Position': nb.xyz(rax, 0.0, ray_y)}).outputs[0]
    rpts = nb.node('GeometryNodePoints', {'Count': g.socket('Rays'), 'Position': (0.0, 9.0, 0.0),
                                          'Radius': 0.01}).outputs[0]
    rot = _euler_rot(nb, 0.0, nb.add(nb.mul(nb.div(nb.index(), nb.math('MAXIMUM', g.socket('Rays'), 1.0)), TAU),
                                     nb.mul(turn, 0.25)), 0.0)
    rays = nb.node('GeometryNodeInstanceOnPoints', {'Points': rpts, 'Instance': ray, 'Rotation': rot}).outputs[0]
    rays = nb.node('GeometryNodeRealizeInstances', {'Geometry': rays}).outputs[0]
    rays = _store_all(nb, rays, 0.0, 0.0, 0.0, kick)
    rays = nb.store(nb.store(rays, 'mx_glow', nb.mul(g.socket('RayGlow'), nb.madd(kick, 1.2, 0.5))), 'mx_part', 2.0)
    # ---- the core: a chrome ball (its own material), a little bigger on the kick
    core = nb.node('GeometryNodeMeshUVSphere', {'Segments': 48, 'Rings': 24,
                                                'Radius': nb.mul(g.socket('Core'), nb.madd(kick, 0.12, 1.0))})
    core = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': core.outputs['Mesh'], 'Shade Smooth': True}).outputs[0]
    core = _store_all(nb, core, nb.mul(kick, 0.5), 0.0, 0.0, kick)
    core = nb.store(nb.store(core, 'mx_glow', 1.0), 'mx_part', 3.0)
    core = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'},
                   inputs={'Switch': nb.compare('GREATER_THAN', g.socket('Core'), 0.0), 'True': core}).outputs[0]
    core = nb.node('GeometryNodeSetMaterial', {'Geometry': core, 'Material': g.socket('CoreMat')}).outputs[0]
    glow_geo = _join(nb, lines, ropes, rays)
    glow_geo = nb.node('GeometryNodeRemoveAttribute', {'Geometry': glow_geo, 'Name': 'mx_th'}).outputs[0]
    glow_geo = nb.node('GeometryNodeSetMaterial', {'Geometry': glow_geo, 'Material': g.socket('Material')}).outputs[0]
    nb.link(_join(nb, glow_geo, core), g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'WSource', 'Mix')
    t['mx_version'] = V33_VERSION
    return t


# ------------------------------------------------------------------------------------ MX ShockDomes (Bad Normals)
def build_shock_domes():
    """Bad Normals' shockwave domes: nested shells round a core, a delay line outward - the shell r metres out shows
    the hits of r / Speed seconds ago, so every kick is born as a bright dome at the core and swells outward through
    the others as it fades; each shell rippled by the spectrum round it (lows at the front, mirrored), turning
    slowly; Dome 1 cuts them to domes on the floor. mx_val, mx_glow, mx_kick for any surface (his hologram skin)."""
    t = new_tree('MX ShockDomes')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum rippling each shell (lows at the front)')
    g.inp('React To', 'MENU', key='React', description='The hits that are born as a dome at the core')
    g.inp('Waveform', 'MENU', key='WSource', description="The waveform whose peaks are the domes' light")
    g.panel('Shells')
    g.inp('Shells', 'INT', 28, 1, 200)
    g.inp('Spacing', 'FLOAT', 0.32, 0.01, 20.0, subtype='DISTANCE')
    g.inp('Start', 'FLOAT', 0.7, 0.0, 50.0, subtype='DISTANCE', key='R0', description='The innermost shell\'s radius')
    g.inp('Speed', 'FLOAT', 6.0, 0.1, 200.0, description='How fast a hit\'s dome swells outward (m/s)')
    g.inp('Dome', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', description='1: domes on the floor (the shells\' upper '
          'halves), 0: whole spheres')
    g.inp('Ripple', 'FLOAT', 0.18, 0.0, 4.0, description='How far the spectrum ripples each shell out')
    g.inp('Segments', 'INT', 48, 8, 256)
    g.inp('Rings', 'INT', 20, 4, 128)
    g.inp('Spin (turns per bar)', 'FLOAT', 0.02, -4.0, 4.0, key='Spin')
    g.inp('Core', 'FLOAT', 0.35, 0.0, 10.0, subtype='DISTANCE', description='The bright core (0: none)')
    g.panel('Light')
    g.inp('Hit Glow', 'FLOAT', 2.5, 0.0, 50.0, key='HitGlow')
    g.inp('Snare Hits', 'FLOAT', 0.6, 0.0, 4.0, key='Snare')
    g.inp('Rest', 'FLOAT', 0.06, 0.0, 10.0)
    g.inp('Band Glow', 'FLOAT', 0.6, 0.0, 20.0, key='BandGlow')
    g.inp('Curve', 'FLOAT', 2.0, 0.25, 8.0)
    g.inp('Fade (m)', 'FLOAT', 7.0, 0.1, 500.0, subtype='DISTANCE', key='Fade', description='How quickly the domes '
          'fade as they swell')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The shells (Hologram: a see-through skin, its edges brightest)')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    wsrc = nb.menu_switch(g.socket('WSource'), WAVE_SOURCES)
    fps = g.socket('FPS')
    bar = _smooth(nb, C, 'ch_bar')
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    drop = _smooth(nb, C, 'ch_drop')
    nb.next_col()
    # one point a shell: its radius and its moment (the delay line outward)
    pts = nb.node('GeometryNodePoints', {'Count': g.socket('Shells'), 'Radius': 0.01}).outputs[0]
    k = nb.index()
    r = nb.madd(k, g.socket('Spacing'), g.socket('R0'))
    dist = nb.sub(r, g.socket('R0'))
    ft = nb.sub(C.frame, nb.mul(nb.div(dist, nb.math('MAXIMUM', g.socket('Speed'), 0.01)), fps))
    hit = nb.clamp(nb.madd(_at_t(nb, C, 'ch_snare', ft), g.socket('Snare'), _at_t(nb, C, react, ft, sock=True)),
                   0.0, 1.5)
    hit = nb.mul(hit, nb.math('MINIMUM', nb.mul(_peak(nb, C, wsrc, nb.div(ft, fps)), 2.0), 1.0))
    fade = nb.math('EXPONENT', nb.div(nb.mul(dist, -1.0), g.socket('Fade')))
    slot = nb.div(k, nb.math('MAXIMUM', nb.sub(g.socket('Shells'), 1.0), 1.0))
    fade = nb.mul(fade, nb.map_range(slot, 0.8, 1.0, 1.0, 0.0, interp='SMOOTHSTEP'))
    pts = nb.store(nb.store(nb.store(pts, 'mxd_r', r), 'mxd_ft', ft), 'mxd_hit', hit)
    pts = nb.store(nb.store(pts, 'mxd_fade', nb.mul(fade, nb.madd(drop, g.socket('DropGlow'), 1.0))), 'mxd_k', k)
    nb.next_col()
    sph = nb.node('GeometryNodeMeshUVSphere', {'Segments': g.socket('Segments'), 'Rings': g.socket('Rings'),
                                               'Radius': 1.0}).outputs['Mesh']
    _sx, _sy, sz = nb.sep(nb.position())
    cut = nb.mul(nb.compare('LESS_THAN', sz, -0.02), nb.compare('GREATER_THAN', g.socket('Dome'), 0.5))
    sph = _keep_pts(nb, sph, nb.compare('LESS_THAN', cut, 0.5))
    geo = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': sph}).outputs[0]
    geo = nb.node('GeometryNodeRealizeInstances', {'Geometry': geo}).outputs[0]
    nb.next_col()
    # each point of a shell: its direction, its band round it (lows at the front), the ripple, the spin
    d = nb.vmath('NORMALIZE', nb.position())
    dx, dy, dz = nb.sep(d)
    spin = nb.mul(nb.mul(bar, g.socket('Spin')), TAU)
    az = nb.add(nb.math('ARCTAN2', dx, nb.mul(dy, -1.0)), spin)
    a01 = nb.math('FRACT', nb.div(nb.add(az, math.pi), TAU))
    lvl = nb.math('MINIMUM', nb.math('POWER', nb.math('MAXIMUM', _spec_t(nb, C, src, nb.named('mxd_ft'),
                                                                          _mirror_band(nb, g, a01)), 0.0),
                                     g.socket('Curve')), 1.3)
    rr = nb.mul(nb.named('mxd_r'), nb.madd(lvl, nb.mul(g.socket('Ripple'), nb.madd(dz, -0.5, 1.0)), 1.0))
    geo = nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Position': nb.vmath('SCALE', d, scale=rr)}).outputs[0]
    hk = nb.named('mxd_hit')
    glow = nb.mul(nb.add(nb.madd(lvl, g.socket('BandGlow'), g.socket('Rest')), nb.mul(hk, g.socket('HitGlow'))),
                  nb.named('mxd_fade'))
    geo = _store_all(nb, geo, nb.clamp(nb.madd(lvl, 0.6, nb.mul(hk, 0.6)), 0.0, 1.5), 0.0, a01, hk)
    geo = nb.store(nb.store(geo, 'mx_glow', glow), 'mx_part', 0.0)
    geo = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': geo, 'Shade Smooth': True}).outputs[0]
    for a_ in ('mxd_r', 'mxd_ft', 'mxd_hit', 'mxd_fade', 'mxd_k'):
        geo = nb.node('GeometryNodeRemoveAttribute', {'Geometry': geo, 'Name': a_}).outputs[0]
    # the core: bright, swelling on the kick
    core = nb.node('GeometryNodeMeshIcoSphere', {'Radius': nb.mul(g.socket('Core'), nb.madd(kick, 0.35, 1.0)),
                                                 'Subdivisions': 3}).outputs['Mesh']
    core = _store_all(nb, core, nb.madd(kick, 0.5, 0.6), 0.0, 0.0, kick)
    core = nb.store(nb.store(core, 'mx_glow', nb.madd(kick, 4.0, 2.0)), 'mx_part', 1.0)
    core = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'},
                   inputs={'Switch': nb.compare('GREATER_THAN', g.socket('Core'), 0.0), 'True': core}).outputs[0]
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': _join(nb, geo, core), 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'WSource', 'Mix')
    t['mx_version'] = V33_VERSION
    return t


def _keep_pts(nb, geo, keep):
    sel = nb.out(nb.node('FunctionNodeBooleanMath', props={'operation': 'NOT'}, inputs={0: keep}))
    return nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT', 'mode': 'ALL'},
                   inputs={'Geometry': geo, 'Selection': sel}).outputs[0]


# ------------------------------------------------------------------------------------ MX PlasmaBridge (Iago Mota)
def build_plasma_bridge():
    """Iago Mota's plasma: hair-fine filaments arcing between two glowing poles, each its band (lows in the middle of
    the bundle), writhing on a noise that flows with time; every hit a bolt of light running from the poles to the
    middle along every filament (a delay line along them) and the bundle bowing out; the bass swells the arc.
    v34 (round 7: "more audio reactive"): Kick Spread - the bundle bursting open on every kick; Beat Jump - the
    writhe snapping to a new shape on every beat, then flowing; Snare Kick - every snare throws the bundle sideways;
    Band Reach - each filament's band throws it further out of the bundle as it gets loud."""
    t = new_tree('MX PlasmaBridge')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum: each filament its band')
    g.inp('React To', 'MENU', key='React', description='The hits that run along the filaments as bolts')
    g.inp('Waveform', 'MENU', key='WSource', description="The waveform whose peaks are the bolts' light")
    g.panel('Bridge')
    g.inp('Filaments', 'INT', 160, 1, 5000)
    g.inp('Points', 'INT', 90, 4, 1000, description='Points along each filament')
    g.inp('Span', 'FLOAT', 6.0, 0.1, 100.0, subtype='DISTANCE', description='From one pole to the other')
    g.inp('Arc', 'FLOAT', 1.2, -50.0, 50.0, subtype='DISTANCE', description='How high the bundle bows')
    g.inp('Bass Arc', 'FLOAT', 0.8, 0.0, 50.0, subtype='DISTANCE', key='BassArc', description='How much higher the '
          'bass bows it')
    g.inp('Spread', 'FLOAT', 0.45, 0.0, 20.0, subtype='DISTANCE', description='How wide the bundle is in its middle')
    g.inp('Writhe', 'FLOAT', 0.35, 0.0, 10.0, subtype='DISTANCE', description='How far the filaments writhe')
    g.inp('Writhe Scale', 'FLOAT', 1.2, 0.01, 20.0, key='WScale')
    g.inp('Writhe Speed', 'FLOAT', 0.6, 0.0, 20.0, key='WSpeed', description='How fast the writhing flows')
    g.inp('Kick Writhe', 'FLOAT', 0.5, 0.0, 10.0, key='KWrithe', description='How much wilder they writhe on a kick')
    g.inp('Pole', 'FLOAT', 0.35, 0.0, 10.0, subtype='DISTANCE', description='The glowing poles\' radius')
    g.inp('Kick Spread', 'FLOAT', 0.0, 0.0, 10.0, key='KSpread', description='v34: how far the bundle bursts open on '
          'every kick (x its spread)')
    g.inp('Beat Jump', 'FLOAT', 0.0, 0.0, 10.0, key='BJump', description='v34: the writhe snaps to a new shape on '
          'every beat by this much, then flows on')
    g.inp('Snare Kick', 'FLOAT', 0.0, 0.0, 20.0, subtype='DISTANCE', key='SKick', description='v34: how far every '
          'snare throws the bundle sideways (a new way each time)')
    g.inp('Band Reach', 'FLOAT', 0.0, 0.0, 10.0, key='BReach', description='v34: how far a filament is thrown out of '
          'the bundle as its band gets loud (x the spread)')
    g.panel('Light')
    g.inp('Run (s)', 'FLOAT', 0.25, 0.01, 10.0, key='Run', description='How long a bolt takes from a pole to the '
          'middle')
    g.inp('Hit Glow', 'FLOAT', 3.0, 0.0, 50.0, key='HitGlow')
    g.inp('Snare Hits', 'FLOAT', 0.6, 0.0, 4.0, key='Snare')
    g.inp('Rest', 'FLOAT', 0.25, 0.0, 10.0)
    g.inp('Band Glow', 'FLOAT', 1.0, 0.0, 20.0, key='BandGlow')
    g.inp('Curve', 'FLOAT', 2.0, 0.25, 8.0)
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Thickness', 'FLOAT', 0.004, 0.0002, 0.5, subtype='DISTANCE')
    g.inp('Material', 'MATERIAL', description='The filaments and poles (Veil: hair-fine light)')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    wsrc = nb.menu_switch(g.socket('WSource'), WAVE_SOURCES)
    seed = g.socket('Seed')
    fps = g.socket('FPS')
    tsec = nb.div(C.frame, fps)
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    bass = _smooth(nb, C, 'ch_bass')
    drop = _smooth(nb, C, 'ch_drop')
    snare = nb.math('MINIMUM', _smooth(nb, C, 'ch_snare'), 1.5)
    bclk = _smooth(nb, C, 'ch_beat')
    nb.next_col()
    F, P = g.socket('Filaments'), g.socket('Points')
    pts = nb.node('GeometryNodePoints', {'Count': _imul(nb, F, P), 'Radius': 0.01}).outputs[0]
    i = nb.index()
    fi = nb.math('FLOOR', nb.div(i, P))
    fid = nb.float_to_int(fi)
    u = nb.div(nb.math('FLOORED_MODULO', i, P), nb.math('MAXIMUM', nb.sub(P, 1.0), 1.0))
    # where it runs: pole to pole along x, bowing up, fanned out round the axis in its middle
    span = g.socket('Span')
    x = nb.mul(nb.sub(u, 0.5), span)
    bow = nb.math('SINE', nb.mul(u, math.pi))
    arc = nb.madd(bass, g.socket('BassArc'), g.socket('Arc'))
    fa = _rand(nb, 0.0, TAU, fid, nb.math('ADD', seed, 1.0))
    fr_ = nb.math('SQRT', _rand(nb, 0.0, 1.0, fid, nb.math('ADD', seed, 2.0)))
    # (v34: the kick bursting the bundle open, each filament's band throwing it further out as it gets loud)
    band = nb.mul(fr_, nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.75))       # (lows in the middle of the bundle)
    lvl = nb.math('MINIMUM', nb.math('POWER', nb.math('MAXIMUM', C.spec_at(src, C.frame, band), 0.0),
                                     g.socket('Curve')), 1.3)
    open_ = nb.madd(kick, g.socket('KSpread'), nb.madd(lvl, g.socket('BReach'), 1.0))
    wide = nb.mul(nb.mul(nb.mul(g.socket('Spread'), fr_), bow), open_)
    y = nb.mul(wide, nb.math('COSINE', fa))
    z = nb.madd(arc, bow, nb.mul(wide, nb.math('SINE', fa)))
    # the writhe: a 4D noise flowing with time, its own per filament, wilder on the kick, none at the poles
    # (v34: snapping to a new shape on every beat - Beat Jump)
    wj = nb.mul(_stepped(nb, bclk, 8.0), g.socket('BJump'))
    nz = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '4D'},
                 inputs={'Vector': nb.xyz(nb.mul(x, g.socket('WScale')), nb.mul(fi, 0.37), 0.0),
                         'W': nb.add(nb.madd(tsec, g.socket('WSpeed'), nb.mul(fi, 0.11)), wj), 'Scale': 1.0,
                         'Detail': 2.0})
    off = nb.vmath('SUBTRACT', nb.out(nz, 'Color'), (0.5, 0.5, 0.5))
    amp = nb.mul(nb.mul(g.socket('Writhe'), nb.madd(kick, g.socket('KWrithe'), 1.0)), bow)
    # (v34: every snare throws the whole bundle sideways, a new way each beat)
    sa_ = _rand(nb, 0.0, TAU, nb.float_to_int(nb.math('FLOOR', bclk)), nb.math('ADD', seed, 9.0))
    sk_ = nb.mul(nb.mul(snare, g.socket('SKick')), bow)
    throw = nb.xyz(0.0, nb.mul(sk_, nb.math('COSINE', sa_)), nb.mul(sk_, nb.math('SINE', sa_)))
    pos = nb.vmath('ADD', nb.vmath('ADD', nb.xyz(x, y, z), nb.vmath('SCALE', off, scale=nb.mul(amp, 2.0))), throw)
    pts = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Position': pos}).outputs[0]
    # the light: a bolt running in from both poles (the delay line along the filament), its band
    out = nb.mul(nb.math('MINIMUM', u, nb.sub(1.0, u)), 2.0)
    ft = nb.sub(C.frame, nb.mul(nb.mul(out, g.socket('Run')), fps))
    hit = nb.clamp(nb.madd(_at_t(nb, C, 'ch_snare', ft), g.socket('Snare'), _at_t(nb, C, react, ft, sock=True)),
                   0.0, 1.5)
    hit = nb.mul(hit, nb.math('MINIMUM', nb.mul(_peak(nb, C, wsrc, nb.div(ft, fps)), 2.0), 1.0))
    glow = nb.mul(nb.add(nb.madd(lvl, g.socket('BandGlow'), g.socket('Rest')), nb.mul(hit, g.socket('HitGlow'))),
                  nb.madd(drop, g.socket('DropGlow'), 1.0))
    pts = _store_all(nb, pts, nb.clamp(nb.madd(lvl, 0.6, nb.mul(hit, 0.6)), 0.0, 1.5), nb.madd(out, 0.5, 0.12), u, hit)
    pts = nb.store(nb.store(pts, 'mx_glow', glow), 'mx_part', 0.0)
    fil = nb.node('GeometryNodePointsToCurves', {'Points': pts, 'Curve Group ID': fid, 'Weight': u}).outputs[0]
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 3, 'Radius': g.socket('Thickness')})
    fil = nb.node('GeometryNodeCurveToMesh', {'Curve': fil, 'Profile Curve': prof.outputs['Curve'],
                                              'Fill Caps': False}).outputs[0]
    # the poles: two glowing balls swelling on the kick
    pole = nb.node('GeometryNodeMeshIcoSphere', {'Radius': nb.mul(g.socket('Pole'), nb.madd(kick, 0.3, 1.0)),
                                                 'Subdivisions': 3}).outputs['Mesh']
    pp = nb.node('GeometryNodePoints', {'Count': 2, 'Radius': 0.01}).outputs[0]
    pp = nb.node('GeometryNodeSetPosition', {'Geometry': pp, 'Position': nb.xyz(
        nb.mul(nb.sub(nb.index(), 0.5), span), 0.0, 0.0)}).outputs[0]
    poles = nb.node('GeometryNodeInstanceOnPoints', {'Points': pp, 'Instance': pole}).outputs[0]
    poles = nb.node('GeometryNodeRealizeInstances', {'Geometry': poles}).outputs[0]
    poles = _store_all(nb, poles, nb.madd(kick, 0.5, 0.7), 0.2, 0.0, kick)
    poles = nb.store(nb.store(poles, 'mx_glow', nb.madd(kick, 1.2, 0.6)), 'mx_part', 1.0)
    poles = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'},
                    inputs={'Switch': nb.compare('GREATER_THAN', g.socket('Pole'), 0.0), 'True': poles}).outputs[0]
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': _join(nb, fil, poles), 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'WSource', 'Mix')
    t['mx_version'] = V34_VERSIONS['MX PlasmaBridge']
    return t


# ------------------------------------------------------------------------------------ MX LightningTree (MTR)
def _nz4(nb, vec, w, detail=3.0):
    """v34: a 4D noise vector round 0 (about -0.5..0.5 a channel)."""
    nz = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '4D'},
                 inputs={'Vector': vec, 'W': w, 'Scale': 1.0, 'Detail': detail, 'Roughness': 0.6})
    return nb.vmath('SCALE', nb.vmath('SUBTRACT', nb.out(nz, 'Color'), (0.5, 0.5, 0.5)), scale=2.0)


def _sample_curve(nb, curves, factor, index):
    n = nb.node('GeometryNodeSampleCurve', props={'mode': 'FACTOR', 'use_all_curves': False},
                inputs={'Curves': curves, 'Factor': factor, 'Curve Index': index})
    return n.outputs['Position'], n.outputs['Tangent']


def build_lightning_tree():
    """MTR Animation's lightning (v34, round 7: "something not looking quite right still" - v33's forked in two at
    every level, a broom of tips at the bottom): his bolt the way his Lightning Generator grows it - ONE main channel
    from the sky to the ground, its path a 4D noise at several scales plus a sharp kink at every point (jagged, never
    a regular zig-zag), and two generations of branches off it: branches leaving the channel at random places down
    it, leaning out and down, a third to a half as long, and twigs off the branches - each generation thinner and
    dimmer, the tips at every height. Struck anew on the beat (Strikes per beat: a whole new bolt from a new noise),
    the leader stepping down from the sky in the first Grow of the strike - the branches growing as it passes them -
    then the return stroke: the main channel flashing as it touches the ground, the kick and the snare re-flashing it
    as it fades. Each generation lit by its band (the channel the lows, the twigs the highs); several bolts side by
    side, each struck on its own part of the beat. Pure light (Veil).
    v35 (round 8: "these still seem not fast enough ... adding them into clouds that we are flying through"): Strike
    On Hits - each hit's peak (found over the last 12 frames, the next frame telling it has peaked) strikes one of
    the bolts that very frame, seeded by the peak's frame: the leader down in a frame, three return strokes 0, 55
    and 120 ms after it, each gone in 35 ms, then a glow fading over Flash (s); Scatter - each strike out to one side
    of the camera's path somewhere ahead, leaning over (Lean), for a flight through a storm."""
    t = new_tree('MX LightningTree')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum: the main channel the lows, the branches the '
          'mids, the twigs the highs')
    g.inp('React To', 'MENU', key='React', description='The hits that re-flash the bolts')
    g.panel('Bolt')
    g.inp('Trees', 'INT', 3, 1, 32, description='Bolts side by side')
    g.inp('Tree Spacing', 'FLOAT', 4.0, 0.0, 100.0, subtype='DISTANCE', key='TSpace')
    g.inp('Height', 'FLOAT', 7.5, 0.1, 100.0, subtype='DISTANCE', description='Where the bolt starts (in the sky), '
          'above the ground')
    g.inp('Drift', 'FLOAT', 1.6, 0.0, 50.0, subtype='DISTANCE', description='How far from under its start the bolt '
          'lands')
    g.inp('Points', 'INT', 48, 4, 400, description='Points down the main channel (a kink at each)')
    g.inp('Jag', 'FLOAT', 0.3, 0.0, 4.0, description='How far the channel wanders off its line (x its length)')
    g.inp('Jag Scale', 'FLOAT', 1.4, 0.05, 50.0, subtype='DISTANCE', key='JagScale', description='The size of its '
          'biggest wanders')
    g.inp('Kinks', 'FLOAT', 0.6, 0.0, 4.0, description='The sharp kink at every point (x the step between points)')
    g.inp('Branches', 'INT', 7, 0, 64, description='Branches off each main channel')
    g.inp('Branch Length', 'FLOAT', 0.36, 0.01, 2.0, key='BLen', description='A branch\'s length, at most (x the '
          'height)')
    g.inp('Twigs', 'INT', 12, 0, 128, description='Twigs off the branches, each bolt')
    g.inp('Twig Length', 'FLOAT', 0.13, 0.01, 2.0, key='TLen', description='A twig\'s length, at most (x the height)')
    g.inp('Spread', 'FLOAT', 1.0, 0.0, 3.0, description='How far the branches lean out from the channel')
    g.inp('Strikes per Beat', 'FLOAT', 1.0, 0.125, 8.0, key='Strikes', description='A new bolt each time')
    g.inp('Grow', 'FLOAT', 0.16, 0.01, 1.0, subtype='FACTOR', description='The share of a strike the leader takes to '
          'step down to the ground')
    g.inp('Strike On Hits', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='OnHits', description='v35: 1: a new bolt '
          'on every hit (React To, and the snare at its share) the moment it lands, each falling to one of the bolts: '
          'the leader down in a frame, the return strokes flickering, then dark; 0: on the beat clock')
    g.inp('Flash (s)', 'FLOAT', 0.25, 0.01, 4.0, key='FlashS', description='v35 (on the hits): how long a strike '
          'glows on after its return strokes')
    g.inp('Scatter', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='v35: 1: each strike somewhere new out to '
          'the sides of the camera\'s path and ahead of it (in the clouds), not in a row')
    g.inp('Scatter Width', 'FLOAT', 10.0, 0.0, 500.0, subtype='DISTANCE', key='SWidth', description='v35: how far '
          'out to the sides a scattered bolt strikes (a third of it kept clear round the path)')
    g.inp('Scatter Depth', 'FLOAT', 40.0, 0.0, 2000.0, subtype='DISTANCE', key='SDepth', description='v35: how far '
          'ahead')
    g.inp('Scatter Height', 'FLOAT', 1.0, -100.0, 100.0, subtype='DISTANCE', key='SHeight', description='v35: the '
          'middle of a scattered bolt, above the Look\'s floor')
    g.inp('Lean', 'FLOAT', 0.0, 0.0, 3.0, description='v35: how far a scattered bolt may lean over (x its height): in '
          'the clouds they run sideways')
    g.inp('Bolts', 'BOOL', True, description='v37 (round 10: "can we just have light in the clouds no bolts or '
          'particles"): off, the bolts are not drawn - only their light, flashing in the cloud where each would strike')
    g.panel('Light')
    g.inp('Hit Glow', 'FLOAT', 3.0, 0.0, 50.0, key='HitGlow')
    g.inp('Snare Hits', 'FLOAT', 0.8, 0.0, 4.0, key='Snare')
    g.inp('Rest', 'FLOAT', 0.35, 0.0, 10.0)
    g.inp('Band Glow', 'FLOAT', 1.0, 0.0, 20.0, key='BandGlow')
    g.inp('Curve', 'FLOAT', 2.0, 0.25, 8.0)
    g.inp('Fade', 'FLOAT', 2.5, 0.0, 20.0, description='How fast a strike fades (over the strike)')
    g.inp('Return Flash', 'FLOAT', 2.5, 0.0, 20.0, key='Return', description='The flash of the main channel as the '
          'leader touches the ground (the return stroke)')
    g.inp('Side Glow', 'FLOAT', 0.5, 0.0, 1.0, subtype='FACTOR', key='SideGlow', description='The branches\' '
          'brightness (x the channel\'s; the twigs this again)')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.inp('Strike Light', 'OBJECT', key='StrikeLight', description='v36: a light put where each fresh strike is (high '
          'up its channel) while it flashes - in clouds it lights them from within round the bolt (a rig brings it)')
    g.inp('Light At', 'FLOAT', 0.25, 0.0, 1.0, subtype='FACTOR', key='LightAt', description='v36: how far down the '
          'bolt its light hangs (0 its top in the sky, 1 where it lands)')
    g.inp('Flicker', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', description='v37: the light\'s three return-stroke '
          'flickers (0: one soft swell fading over Flash (s), for clouds lit by a sun, not a storm)')
    g.panel('Look')
    g.inp('Thickness', 'FLOAT', 0.03, 0.0005, 1.0, subtype='DISTANCE', description='The main channel\'s; the branches '
          'thinner, the twigs thinner again')
    g.inp('Material', 'MATERIAL')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    seed = g.socket('Seed')
    bclk = _smooth(nb, C, 'ch_beat')
    hitnow = nb.clamp(nb.madd(_smooth(nb, C, 'ch_snare'), g.socket('Snare'),
                              _at_t(nb, C, react, C.frame, sock=True)), 0.0, 1.5)
    drop = _smooth(nb, C, 'ch_drop')
    H = nb.math('MAXIMUM', g.socket('Height'), 0.1)
    T = g.socket('Trees')
    B = g.socket('Branches')
    PB, PT = 16, 9                                       # points down a branch, a twig
    # (v35, round 8: "these still seem not fast enough": on the hits a bolt lands the frame the hit does, its return
    # strokes flicker over a tenth of a second (0, 55, 120 ms), then it's dark; Scatter puts each strike somewhere new
    # out to the sides, for a flight through the clouds)
    f0 = nb.math('FLOOR', C.frame)
    fps = g.socket('FPS')
    onhits = nb.compare('GREATER_THAN', g.socket('OnHits'), 0.5)
    scat = nb.compare('GREATER_THAN', g.socket('Scatter'), 0.5)
    LEAD = 0.045                                         # (on the hits: the leader steps down in about a frame)
    ztop = nb.switch('FLOAT', scat, H, nb.madd(H, 0.5, g.socket('SHeight')))
    zland = nb.switch('FLOAT', scat, 0.0, nb.madd(H, -0.5, g.socket('SHeight')))

    def env(fr_):
        return nb.math('MINIMUM', nb.madd(C.chan_at('ch_snare', fr_), g.socket('Snare'), C.chan_at_s(react, fr_)), 1.5)
    HW = 12
    envs = [env(nb.sub(f0, float(k))) for k in range(-1, HW + 1)]     # (envs[k + 1]: the hits k frames ago)

    def hit_peak(tk):
        """(v35) The newest peak of the hits in the last HW frames that falls to bolt tk -> (frames ago, found)."""
        ks, on = float(HW), 0.0
        for k in range(HW - 1, -1, -1):
            v, after, before = envs[k + 1], envs[k], envs[k + 2]
            peak = nb.mul(nb.mul(nb.compare('GREATER_THAN', v, 0.22), nb.compare('GREATER_EQUAL', v, before)),
                          nb.compare('GREATER_THAN', v, after))
            mine = nb.compare('EQUAL', nb.math('FLOOR', _rand(nb, 0.0, nb.sub(T, 0.001), nb.float_to_int(
                nb.sub(f0, float(k))), nb.math('ADD', seed, 41.0))), tk)
            cond = nb.compare('GREATER_THAN', nb.mul(peak, mine), 0.5)
            ks = nb.switch('FLOAT', cond, ks, float(k))
            on = nb.switch('FLOAT', cond, on, 1.0)
        return ks, on

    def strike(tk):
        """(each bolt struck on its own part of the beat: its strike number seeds it; v35: or on its hits, its peak's
        frame seeding it) -> (phase of the strike, or seconds since it landed on the hits; seed; noise W; alive)"""
        x = nb.madd(bclk, g.socket('Strikes'), nb.div(tk, nb.math('MAXIMUM', T, 1.0)))
        sk = nb.math('FLOOR', x)
        ks, on = hit_peak(tk)
        fp = nb.sub(f0, ks)
        ts = nb.div(nb.sub(C.frame, fp), fps)
        ph = nb.switch('FLOAT', onhits, nb.sub(x, sk), ts)
        sd = nb.switch('FLOAT', onhits, nb.madd(sk, 7.0, nb.madd(tk, 1009.0, seed)),
                       nb.madd(nb.math('FLOORED_MODULO', fp, 100003.0), 7.0, nb.madd(tk, 1009.0, seed)))
        w = nb.switch('FLOAT', onhits, nb.madd(sk, 7.31, nb.mul(tk, 3.3)),
                      nb.madd(nb.math('FLOORED_MODULO', fp, 9973.0), 0.731, nb.mul(tk, 3.3)))
        return ph, nb.float_to_int(sd), w, nb.switch('FLOAT', onhits, 1.0, on)

    def path(base, dirv, L, u, n_pts, cid, w, sseed, kid, pin_start, pin_end):
        """Points down a line from base (unit dirv, length L) at u, wandering off it by the noise (its own part of
        the noise: cid) and kinked at every point; pinned to the line at the start (a branch leaving its parent)
        and/or the end (the channel landing where it lands)."""
        js = nb.math('MAXIMUM', g.socket('JagScale'), 0.05)
        vec = nb.xyz(nb.div(nb.mul(u, L), js), nb.mul(cid, 3.17), 0.0)
        wand = nb.vmath('MULTIPLY', _nz4(nb, vec, w), (1.0, 0.45, 0.5))
        wand = nb.vmath('SCALE', wand, scale=nb.mul(g.socket('Jag'), L))
        seg = nb.div(L, float(n_pts - 1) if isinstance(n_pts, int) else nb.sub(n_pts, 1.0))
        kink = nb.xyz(_rand(nb, -1.0, 1.0, kid, nb.math('ADD', sseed, 5.0)),
                      _rand(nb, -0.4, 0.4, kid, nb.math('ADD', sseed, 6.0)),
                      _rand(nb, -0.5, 0.5, kid, nb.math('ADD', sseed, 7.0)))
        off = nb.vmath('ADD', wand, nb.vmath('SCALE', kink, scale=nb.mul(g.socket('Kinks'), seg)))
        env = 1.0
        if pin_start:
            env = nb.map_range(u, 0.0, 0.15, 0.0, 1.0, interp='SMOOTHSTEP')
        if pin_end:
            env = nb.mul(env, nb.map_range(u, 0.9, 1.0, 1.0, 0.0, interp='SMOOTHSTEP'))
        return nb.vmath('ADD', nb.vmath('ADD', base, nb.vmath('SCALE', dirv, scale=nb.mul(u, L))),
                        nb.vmath('SCALE', off, scale=env))

    def light(geo, ph, gen, u, side, alive):
        """A generation's light: its band, the hits, the strike fading; the return stroke on the channel."""
        band = nb.mul(gen * 0.5, nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.8))
        lvl = nb.math('MINIMUM', nb.math('POWER', nb.math('MAXIMUM', C.spec_at(src, C.frame, band), 0.0),
                                         g.socket('Curve')), 1.3)
        flash = nb.math('EXPONENT', nb.mul(nb.mul(ph, g.socket('Fade')), -1.0))
        past = nb.math('MAXIMUM', nb.sub(ph, g.socket('Grow')), 0.0)
        landed = nb.compare('GREATER_EQUAL', ph, g.socket('Grow'))
        ret = nb.mul(nb.mul(g.socket('Return'), nb.math('EXPONENT', nb.mul(past, -5.0))), landed)
        # (v35, on the hits: ph is the seconds since it landed - three return strokes 0 / 55 / 120 ms apart, each
        # gone in 35 ms, then a glow fading over Flash (s))
        strokes = None
        for t_i, a_i in ((0.0, 1.0), (0.055, 0.7), (0.12, 0.45)):
            dt = nb.sub(ph, t_i)
            s_ = nb.mul(nb.mul(nb.math('EXPONENT', nb.div(nb.math('MAXIMUM', dt, 0.0), -0.035)), a_i),
                        nb.compare('GREATER_EQUAL', dt, 0.0))
            strokes = s_ if strokes is None else nb.add(strokes, s_)
        landed_h = nb.compare('GREATER_EQUAL', ph, LEAD)
        flash = nb.switch('FLOAT', onhits, flash, nb.math('EXPONENT', nb.div(
            nb.mul(ph, -1.0), nb.math('MAXIMUM', g.socket('FlashS'), 0.01))))
        landed = nb.switch('FLOAT', onhits, landed, landed_h)
        ret = nb.switch('FLOAT', onhits, ret, nb.mul(nb.mul(g.socket('Return'), strokes), landed_h))
        side = nb.mul(side, alive)
        base = nb.mul(nb.mul(nb.add(nb.madd(lvl, g.socket('BandGlow'), g.socket('Rest')),
                                    nb.mul(hitnow, g.socket('HitGlow'))), flash),
                      nb.madd(drop, g.socket('DropGlow'), 1.0))
        # (the leader faint as it steps down; the return stroke bright as it lands, fading over the strike)
        glow = nb.mul(nb.mul(nb.mul(base, nb.madd(ret, 1.0 if gen == 0 else 0.35, 1.0)), nb.madd(landed, 0.65, 0.35)),
                      side)
        if gen:
            glow = nb.mul(glow, nb.madd(u, -0.45, 1.0))                  # (the tips dimmer)
        geo = _store_all(nb, geo, nb.clamp(nb.madd(lvl, 0.5, nb.mul(hitnow, 0.6)), 0.0, 1.5), 0.0, u, hitnow)
        return nb.store(nb.store(geo, 'mx_glow', glow), 'mx_part', 0.0)

    def grown(z, ph):
        """(the leader steps down from the sky: a point shows once the front has passed its height)"""
        front = nb.switch('FLOAT', onhits, nb.div(ph, nb.math('MAXIMUM', g.socket('Grow'), 0.01)), nb.div(ph, LEAD))
        return nb.compare('LESS_EQUAL', nb.div(nb.sub(ztop, z), nb.math('MAXIMUM', nb.sub(ztop, zland), 0.1)), front)

    def display(geo, cid, u, ph, th, gen, tree):
        _x, _y, z = nb.sep(nb.position())
        geo = nb.store(nb.store(geo, 'mx_th', th), 'mx_gen', float(gen))      # (0 the channel, 1 a branch, 2 a twig)
        geo = nb.store(geo, 'mx_tree', tree)                                    # (which bolt)
        geo = nb.store(nb.store(geo, 'mxl_cid', cid), 'mxl_u', u)
        geo = _keep_pts(nb, geo, grown(z, ph))
        crv = nb.node('GeometryNodePointsToCurves', {'Points': geo, 'Curve Group ID': nb.float_to_int(
            nb.named('mxl_cid')), 'Weight': nb.named('mxl_u')}).outputs[0]
        prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 4, 'Radius': 1.0}).outputs['Curve']
        mesh = nb.node('GeometryNodeCurveToMesh', {'Curve': crv, 'Profile Curve': prof, 'Scale': nb.named('mx_th'),
                                                   'Fill Caps': False}).outputs[0]
        for a_ in ('mx_th', 'mxl_cid', 'mxl_u'):
            mesh = nb.node('GeometryNodeRemoveAttribute', {'Geometry': mesh, 'Name': a_}).outputs[0]
        return mesh
    nb.next_col()
    # ---- the main channel: from its start in the sky to where it lands
    P = nb.math('MAXIMUM', g.socket('Points'), 4.0)
    c0 = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nb.mul(P, T)), 'Radius': 0.01}).outputs[0]
    i = nb.index()
    tk = nb.math('FLOOR', nb.div(i, P))
    pj = nb.math('FLOORED_MODULO', i, P)
    u = nb.div(pj, nb.sub(P, 1.0))
    ph, sseed, w, alive = strike(tk)
    dr = g.socket('Drift')

    def ends(tk, sseed):
        """Where bolt tk's strike starts (in the sky) and lands."""
        tx = nb.mul(nb.sub(tk, nb.mul(nb.sub(T, 1.0), 0.5)), g.socket('TSpace'))
        tid = nb.float_to_int(tk)
        top = nb.xyz(nb.madd(_rand(nb, -0.3, 0.3, tid, nb.math('ADD', sseed, 1.0)), dr, tx), 0.0, H)
        land = nb.xyz(nb.madd(_rand(nb, -1.0, 1.0, tid, nb.math('ADD', sseed, 2.0)), dr, tx),
                      nb.mul(_rand(nb, -0.4, 0.4, tid, nb.math('ADD', sseed, 3.0)), dr), 0.0)
        # (v35: Scatter - out to one side, somewhere ahead, leaning over by up to Lean)
        sw_ = nb.mul(nb.math('SIGN', _rand(nb, -1.0, 1.0, tid, nb.math('ADD', sseed, 51.0))),
                     nb.mul(_rand(nb, 0.33, 1.0, tid, nb.math('ADD', sseed, 52.0)), g.socket('SWidth')))
        sy_ = nb.mul(_rand(nb, 0.12, 1.0, tid, nb.math('ADD', sseed, 53.0)), g.socket('SDepth'))
        ln_ = nb.mul(nb.mul(_rand(nb, -1.0, 1.0, tid, nb.math('ADD', sseed, 54.0)), g.socket('Lean')), H)
        top_s = nb.xyz(nb.madd(ln_, 0.5, sw_), sy_, ztop)
        land_s = nb.xyz(nb.add(nb.madd(ln_, -0.5, sw_), nb.mul(_rand(nb, -1.0, 1.0, tid, nb.math('ADD', sseed, 55.0)),
                                                                dr)),
                        nb.madd(_rand(nb, -0.4, 0.4, tid, nb.math('ADD', sseed, 56.0)), dr, sy_), zland)
        return nb.switch('VECTOR', scat, top, top_s), nb.switch('VECTOR', scat, land, land_s)
    top, land = ends(tk, sseed)
    span = nb.vmath('SUBTRACT', land, top)
    L0 = nb.vmath('LENGTH', span)
    pos0 = path(top, nb.vmath('NORMALIZE', span), L0, u, P, tk, w, sseed, nb.float_to_int(nb.madd(tk, 977.0, pj)),
                False, True)
    c0 = nb.node('GeometryNodeSetPosition', {'Geometry': c0, 'Position': pos0}).outputs[0]
    full0 = nb.node('GeometryNodePointsToCurves', {'Points': c0, 'Curve Group ID': nb.float_to_int(tk),
                                                   'Weight': u}).outputs[0]
    main = light(c0, ph, 0, u, 1.0, alive)
    main = display(main, tk, u, ph, nb.mul(g.socket('Thickness'), nb.madd(u, -0.3, 1.0)), 0, tk)
    nb.next_col()
    # ---- the branches: each leaving the channel somewhere down it, leaning out and down, never reaching the ground
    nbp = _imul(nb, _imul(nb, nb.float_to_int(T), B), PB)
    c1 = nb.node('GeometryNodePoints', {'Count': nbp, 'Radius': 0.01}).outputs[0]
    i = nb.index()
    per = nb.math('MAXIMUM', nb.mul(B, float(PB)), 1.0)
    tk = nb.math('FLOOR', nb.div(i, per))
    bi = nb.math('FLOOR', nb.div(nb.math('FLOORED_MODULO', i, per), float(PB)))
    pj = nb.math('FLOORED_MODULO', i, float(PB))
    u = nb.div(pj, float(PB - 1))
    ph, sseed, w, alive = strike(tk)
    bcid = nb.madd(tk, B, bi)                                   # (its curve: tk x Branches + bi)
    bid = nb.float_to_int(nb.madd(tk, 101.0, bi))
    f = _rand(nb, 0.05, 0.78, bid, nb.math('ADD', sseed, 11.0))
    S, _tan = _sample_curve(nb, full0, f, nb.float_to_int(tk))
    sgn = nb.math('SIGN', _rand(nb, -1.0, 1.0, bid, nb.math('ADD', sseed, 12.0)))
    ang = nb.math('MINIMUM', nb.mul(_rand(nb, 0.35, 1.05, bid, nb.math('ADD', sseed, 13.0)), g.socket('Spread')), 1.45)
    sa, ca = nb.math('SINE', ang), nb.math('COSINE', ang)
    dirb = nb.vmath('NORMALIZE', nb.xyz(nb.mul(sgn, sa), nb.mul(_rand(nb, -0.35, 0.35, bid, nb.math('ADD', sseed,
                                                                                                    14.0)), sa),
                                        nb.mul(ca, -1.0)))
    _sx, _sy, sz = nb.sep(S)
    Lb = nb.mul(nb.mul(nb.mul(g.socket('BLen'), H), _rand(nb, 0.4, 1.0, bid, nb.math('ADD', sseed, 15.0))),
                nb.madd(f, -0.55, 1.0))
    Lb = nb.math('MINIMUM', Lb, nb.div(nb.math('MAXIMUM', nb.sub(nb.sub(sz, zland), 0.3), 0.1),
                                       nb.math('MAXIMUM', ca, 0.2)))
    pos1 = path(S, dirb, Lb, u, PB, nb.add(bcid, 500.0), w, sseed, nb.float_to_int(nb.madd(bcid, 977.0, pj)), True,
                False)
    c1 = nb.node('GeometryNodeSetPosition', {'Geometry': c1, 'Position': pos1}).outputs[0]
    full1 = nb.node('GeometryNodePointsToCurves', {'Points': c1, 'Curve Group ID': nb.float_to_int(bcid),
                                                   'Weight': u}).outputs[0]
    br = light(c1, ph, 1, u, g.socket('SideGlow'), alive)
    br = display(br, bcid, u, ph, nb.mul(g.socket('Thickness'), nb.madd(u, -0.25, 0.45)), 1, tk)
    nb.next_col()
    # ---- the twigs: off a branch of the same bolt, carrying on its way and turning off it
    has_b = nb.compare('GREATER_THAN', B, 0.5)
    ntp = _imul(nb, _imul(nb, _imul(nb, nb.float_to_int(T), g.socket('Twigs')), PT), nb.float_to_int(has_b))
    c2 = nb.node('GeometryNodePoints', {'Count': ntp, 'Radius': 0.01}).outputs[0]
    i = nb.index()
    per = nb.math('MAXIMUM', nb.mul(g.socket('Twigs'), float(PT)), 1.0)
    tk = nb.math('FLOOR', nb.div(i, per))
    ti = nb.math('FLOOR', nb.div(nb.math('FLOORED_MODULO', i, per), float(PT)))
    pj = nb.math('FLOORED_MODULO', i, float(PT))
    u = nb.div(pj, float(PT - 1))
    ph, sseed, w, alive = strike(tk)
    tcid = nb.madd(tk, g.socket('Twigs'), ti)
    twid = nb.float_to_int(nb.madd(tk, 211.0, ti))
    pb = nb.math('FLOOR', _rand(nb, 0.0, nb.sub(B, 0.001), twid, nb.math('ADD', sseed, 21.0)))
    S2, tan2 = _sample_curve(nb, full1, _rand(nb, 0.15, 0.85, twid, nb.math('ADD', sseed, 22.0)),
                             nb.float_to_int(nb.madd(tk, B, pb)))
    jit = nb.xyz(_rand(nb, -0.9, 0.9, twid, nb.math('ADD', sseed, 23.0)),
                 _rand(nb, -0.3, 0.3, twid, nb.math('ADD', sseed, 24.0)),
                 _rand(nb, -0.5, 0.1, twid, nb.math('ADD', sseed, 25.0)))
    dirt = nb.vmath('NORMALIZE', nb.vmath('ADD', tan2, jit))
    _sx, _sy, sz2 = nb.sep(S2)
    Lt = nb.mul(nb.mul(g.socket('TLen'), H), _rand(nb, 0.4, 1.0, twid, nb.math('ADD', sseed, 26.0)))
    Lt = nb.math('MINIMUM', Lt, nb.math('MAXIMUM', nb.sub(nb.sub(sz2, zland), 0.3), 0.05))
    pos2 = path(S2, dirt, Lt, u, PT, nb.add(tcid, 3000.0), w, sseed, nb.float_to_int(nb.madd(tcid, 977.0, pj)), True,
                False)
    c2 = nb.node('GeometryNodeSetPosition', {'Geometry': c2, 'Position': pos2}).outputs[0]
    tw = light(c2, ph, 2, u, nb.mul(g.socket('SideGlow'), g.socket('SideGlow')), alive)
    tw = display(tw, tcid, u, ph, nb.mul(g.socket('Thickness'), nb.madd(u, -0.12, 0.25)), 2, tk)
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': _join(nb, main, br, tw), 'Material': g.socket('Material')})
    nb.next_col()
    # ---- (v36, round 9: "blend the lightning more into the clouds") a light at every fresh strike: Strike Light (a
    # light of the rig's) instanced high up the bolt's channel - in the cloud base - while it flashes, two copies (the
    # second only through the return strokes), so the cloud round the bolt lights from within and flickers with it
    NL = 4                                               # (v37: two more copies, only when Flicker is below 1: a
    lp = nb.node('GeometryNodePoints', {'Count': _imul(nb, nb.float_to_int(T), NL), 'Radius': 0.01}).outputs[0]
    # softer swell in four steps)
    i = nb.index()
    tk = nb.math('FLOOR', nb.div(i, float(NL)))
    cp = nb.math('FLOORED_MODULO', i, float(NL))
    ph, sseed, _w, alive = strike(tk)
    top, land = ends(tk, sseed)
    at = nb.vmath('ADD', top, nb.vmath('SCALE', nb.vmath('SUBTRACT', land, top), scale=g.socket('LightAt')))
    landed_b = nb.compare('GREATER_EQUAL', ph, g.socket('Grow'))
    past = nb.math('MAXIMUM', nb.sub(ph, g.socket('Grow')), 0.0)
    lt_b = nb.mul(nb.add(nb.math('EXPONENT', nb.mul(nb.mul(ph, g.socket('Fade')), -1.0)),
                         nb.math('EXPONENT', nb.mul(past, -5.0))), landed_b)
    strokes = None
    for t_i, a_i in ((0.0, 1.0), (0.055, 0.7), (0.12, 0.45)):
        dt = nb.sub(ph, t_i)
        s_ = nb.mul(nb.mul(nb.math('EXPONENT', nb.div(nb.math('MAXIMUM', dt, 0.0), -0.035)), a_i),
                    nb.compare('GREATER_EQUAL', dt, 0.0))
        strokes = s_ if strokes is None else nb.add(strokes, s_)
    lt_h = nb.mul(nb.add(nb.math('EXPONENT', nb.div(nb.mul(ph, -1.0), nb.math('MAXIMUM', g.socket('FlashS'), 0.01))),
                         nb.mul(strokes, g.socket('Flicker'))), nb.compare('GREATER_EQUAL', ph, LEAD))
    lt = nb.mul(nb.switch('FLOAT', onhits, lt_b, lt_h), alive)
    soft = nb.compare('LESS_THAN', g.socket('Flicker'), 0.99)
    thr_ = nb.index_switch(nb.float_to_int(cp), [0.9, 0.2, nb.switch('FLOAT', soft, 2.0, 0.55),
                                                 nb.switch('FLOAT', soft, 2.0, 0.08)])
    on = nb.compare('GREATER_THAN', lt, thr_)
    lp = nb.node('GeometryNodeSetPosition', {'Geometry': lp, 'Position': at}).outputs[0]
    lamp = nb.node('GeometryNodeObjectInfo', inputs={'Object': g.socket('StrikeLight'), 'As Instance': True})
    lights = nb.node('GeometryNodeInstanceOnPoints', {'Points': lp, 'Selection': on,
                                                      'Instance': lamp.outputs['Geometry']}).outputs[0]
    bolts = nb.switch('GEOMETRY', g.socket('Bolts'), None, mat.outputs[0])
    nb.link(_join(nb, bolts, lights), g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = V34_VERSIONS['MX LightningTree']
    return t


# ------------------------------------------------------------------------------------ MX ImpactBurst (MathewFlames)
def build_impact_burst():
    """TheMathewFlames' impact burst: a jagged anime star of light in flat toon bands with an ink outline behind it
    and a white-hot core, punched out on every kick and snapping round on the beat, its spikes re-drawn every beat;
    toon shockwave rings in ink and colour racing out from it (a delay line: ring k shows the kick of k x Ring Delay
    ago); everything held on 2s like his animation. mx_val picks the toon band, mx_glow 0 is ink (Toon Bands)."""
    t = new_tree('MX ImpactBurst')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('React To', 'MENU', key='React', description='The hits that punch the star out and send the rings')
    g.panel('Burst')
    g.inp('Spikes', 'INT', 14, 3, 128)
    g.inp('Size', 'FLOAT', 1.6, 0.01, 50.0, subtype='DISTANCE', description='The star\'s reach at rest')
    g.inp('Inner', 'FLOAT', 0.45, 0.05, 1.0, subtype='FACTOR', description='The notches between the spikes (x the '
          'reach)')
    g.inp('Spike Jitter', 'FLOAT', 0.45, 0.0, 1.0, subtype='FACTOR', key='SJit', description='How much the spikes '
          'differ (re-drawn every beat)')
    g.inp('Punch', 'FLOAT', 0.8, 0.0, 10.0, description='How much bigger a kick punches it')
    g.inp('Beat Turn', 'FLOAT', 0.08, -1.0, 1.0, key='BeatTurn', description='Turns it snaps round on each beat')
    g.inp('Ink', 'FLOAT', 0.12, 0.0, 2.0, description='The ink outline\'s width (x the reach)')
    g.inp('Core', 'FLOAT', 0.45, 0.0, 1.0, subtype='FACTOR', description='The white-hot core (x the star)')
    g.panel('Rings')
    g.inp('Rings', 'INT', 10, 0, 64)
    g.inp('Ring Spacing', 'FLOAT', 0.7, 0.01, 20.0, subtype='DISTANCE', key='RSpace')
    g.inp('Ring Delay', 'FLOAT', 0.05, 0.005, 2.0, key='RDelay', description='Seconds a ring is behind the one '
          'inside it (how fast they race out)')
    g.inp('Ring Width', 'FLOAT', 0.18, 0.0, 5.0, subtype='DISTANCE', key='RWidth', description='A ring at a full hit')
    g.inp('Threshold', 'FLOAT', 0.25, 0.0, 1.5, description='The hit a ring needs to show')
    g.panel('Look')
    g.inp('Hold (frames)', 'INT', 2, 1, 8, key='Hold', description='His animation on 2s: the music read every so many '
          'frames')
    g.inp('Material', 'MATERIAL', description='Toon Bands: flat colour, ink where mx_glow is 0')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    seed = g.socket('Seed')
    fps = g.socket('FPS')
    hold = nb.math('MAXIMUM', g.socket('Hold'), 1.0)
    fq = nb.mul(nb.math('FLOOR', nb.div(C.frame, hold)), hold)       # (on 2s)
    beat = C.chan_at('ch_beat', fq)
    kick = nb.math('MINIMUM', C.chan_at_s(react, fq), 1.5)
    bk = nb.math('FLOOR', beat)
    turn = nb.mul(nb.mul(_stepped(nb, beat, 4.0), g.socket('BeatTurn')), TAU)
    reach = nb.mul(g.socket('Size'), nb.madd(kick, g.socket('Punch'), 1.0))
    nb.next_col()

    def star(scale, y, val, glow):
        """The star's outline, its spikes re-drawn each beat, filled, standing facing the camera at depth y."""
        N = g.socket('Spikes')
        cs = nb.node('GeometryNodeCurveStar', {'Points': N, 'Inner Radius': 1.0, 'Outer Radius': 1.0,
                                               'Twist': 0.0}).outputs['Curve']
        k = nb.index()
        odd = nb.math('FLOORED_MODULO', k, 2.0)
        jit = _rand(nb, nb.sub(1.0, g.socket('SJit')), 1.0, nb.float_to_int(k), nb.float_to_int(nb.madd(bk, 13.0,
                                                                                                        seed)))
        rad = nb.mul(nb.mixf(odd, jit, g.socket('Inner')), nb.mul(reach, scale))
        px, py, _pz = nb.sep(nb.position())
        a = nb.add(nb.math('ARCTAN2', py, px), turn)
        cs = nb.node('GeometryNodeSetPosition', {'Geometry': cs, 'Position': nb.xyz(
            nb.mul(rad, nb.math('COSINE', a)), nb.mul(rad, nb.math('SINE', a)), 0.0)}).outputs[0]
        fill = nb.node('GeometryNodeFillCurve', {'Curve': cs}).outputs[0]
        fx, fy, _fz = nb.sep(nb.position())
        fill = nb.node('GeometryNodeSetPosition', {'Geometry': fill, 'Position': nb.xyz(fx, y, fy)}).outputs[0]
        fill = _store_all(nb, fill, val, 0.0, 0.0, kick)
        return nb.store(fill, 'mx_glow', glow)
    ink = star(nb.add(1.0, g.socket('Ink')), 0.04, 0.0, 0.0)
    body = star(1.0, 0.0, nb.madd(kick, 0.35, 0.4), 1.0)
    core = star(g.socket('Core'), -0.04, 1.2, 1.0)
    # the rings: a delay line outward, each a flat annulus in ink with a colour band on it, shown when its hit is
    R_ = g.socket('Rings')
    S = 64
    grid = nb.node('GeometryNodeMeshGrid', {'Size X': 1.0, 'Size Y': 1.0, 'Vertices X': S + 1,
                                            'Vertices Y': 2}).outputs[0]
    rp = nb.node('GeometryNodePoints', {'Count': R_, 'Radius': 0.01}).outputs[0]
    rp = nb.store(rp, 'mxr_k', nb.index())
    gi = nb.node('GeometryNodeGeometryToInstance', {'Geometry': grid}).outputs[0]
    rings = nb.node('GeometryNodeInstanceOnPoints', {'Points': rp, 'Instance': gi}).outputs[0]
    rings = nb.node('GeometryNodeRealizeInstances', {'Geometry': rings}).outputs[0]
    vi = nb.math('FLOORED_MODULO', nb.index(), float((S + 1) * 2))
    ix = nb.math('FLOOR', nb.div(vi, 2.0))
    iy = nb.math('FLOORED_MODULO', vi, 2.0)
    rk = nb.named('mxr_k')
    rft = nb.sub(fq, nb.mul(nb.mul(nb.add(rk, 1.0), g.socket('RDelay')), fps))
    rhit = nb.math('MINIMUM', _at_t(nb, C, react, rft, sock=True), 1.5)
    shown = nb.compare('GREATER_THAN', rhit, g.socket('Threshold'))
    rr = nb.madd(nb.add(rk, 1.0), g.socket('RSpace'), g.socket('Size'))
    w = nb.mul(nb.mul(g.socket('RWidth'), rhit), shown)
    ra = nb.add(nb.mul(nb.div(ix, float(S)), TAU), nb.mul(turn, 0.5))
    rad = nb.madd(nb.sub(iy, 0.5), w, rr)
    rings = nb.node('GeometryNodeSetPosition', {'Geometry': rings, 'Position': nb.xyz(
        nb.mul(rad, nb.math('COSINE', ra)), 0.08, nb.mul(rad, nb.math('SINE', ra)))}).outputs[0]
    rings = _store_all(nb, rings, nb.madd(rhit, 0.4, 0.3), 0.0, nb.div(ix, float(S)), rhit)
    rings = nb.store(rings, 'mx_glow', nb.compare('GREATER_THAN', rhit, nb.madd(g.socket('Threshold'), 1.6, 0.05)))
    rings = nb.node('GeometryNodeRemoveAttribute', {'Geometry': rings, 'Name': 'mxr_k'}).outputs[0]
    rings = _keep_pts(nb, rings, nb.compare('GREATER_THAN', w, 0.0005))
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': _join(nb, ink, body, core, rings),
                                              'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = V33_VERSION
    return t


# ------------------------------------------------------------------------------------ v36: the door maze
# (round 9 on Four Doors: "in one hallway, on each wall there is a door ... a giant floor of hallway doors that we go
# through ... on the side ways there are doors that we turn into on the bpm beats": the corners turning left or right
# by a coin per corner - a maze of the same hall - instead of always one way round a square)
def _mz_seg(nb, t, d, stl, rc):
    """A place t metres along one stretch of the maze (a straight, then a quarter turn d: +1 left, -1 right) ->
    (forward, left, heading) in the stretch's own frame."""
    phi = nb.clamp(nb.div(nb.sub(t, stl), rc), 0.0, math.pi / 2.0)
    arc = nb.compare('GREATER_THAN', t, stl)
    f = nb.switch('FLOAT', arc, t, nb.madd(rc, nb.math('SINE', phi), stl))
    lft = nb.mul(nb.mul(d, rc), nb.sub(1.0, nb.math('COSINE', phi)))
    return f, nb.mul(lft, arc), nb.mul(d, phi)


def _mz_comp(nb, A, B):
    af, al, at = A
    bf, bl, bt = B
    c, s_ = nb.math('COSINE', at), nb.math('SINE', at)
    return (nb.add(af, nb.sub(nb.mul(bf, c), nb.mul(bl, s_))), nb.add(al, nb.madd(bf, s_, nb.mul(bl, c))),
            nb.add(at, bt))


def _mz_inv(nb, A):
    af, al, at = A
    c, s_ = nb.math('COSINE', at), nb.math('SINE', at)
    return (nb.mul(nb.madd(af, c, nb.mul(al, s_)), -1.0), nb.mul(nb.sub(nb.mul(al, c), nb.mul(af, s_)), -1.0),
            nb.mul(at, -1.0))


def _mz_dir(nb, j, seed):
    """v37 (round 10 on Four Doors: "it seems like something is clipping the camera at certain points"): a coin per
    PAIR of corners, the second turning back the other way (left-right or right-left) - three turns the same way
    brought the hall ahead round a square back through the camera; now it never turns the same way more than twice
    running, so the way ahead can't fold back onto you."""
    pair = nb.math('FLOOR', nb.mul(j, 0.5))
    coin = nb.sub(nb.mul(nb.compare('GREATER_THAN', _rand(nb, 0.0, 1.0, nb.float_to_int(pair),
                                                          nb.math('ADD', seed, 77.0)), 0.5), 2.0), 1.0)
    return nb.mul(coin, nb.sub(1.0, nb.mul(nb.math('FLOORED_MODULO', j, 2.0), 2.0)))


def _maze_bend(nb, geo, cam_s, stl, rc, amount, seed):
    """Geometry laid along +y (y the metres ahead of the camera) bent along the maze: each point to where the path is
    y metres past the camera's place, turned to the path's heading there, seen from the camera's place and heading.
    Only the stretches round the camera are worked out: the one behind, the camera's and three ahead."""
    px, py, pz = nb.sep(nb.position())
    L = nb.madd(rc, math.pi / 2.0, stl)
    k = nb.math('FLOOR', nb.div(cam_s, L))
    u0 = nb.sub(cam_s, nb.mul(k, L))
    s = nb.add(cam_s, py)
    dj = nb.clamp(nb.sub(nb.math('FLOOR', nb.div(s, L)), k), -2.0, 3.0)
    t = nb.sub(s, nb.mul(nb.add(k, dj), L))
    dk, dk1, dk2, dkm = (_mz_dir(nb, nb.add(k, o), seed) for o in (0.0, 1.0, 2.0, -1.0))

    def end(d):
        return (nb.add(stl, rc), nb.mul(d, rc), nb.mul(d, math.pi / 2.0))

    def straight(tt):
        return (tt, 0.0, 0.0)
    E0, E1, E2, Em = end(dk), end(dk1), end(dk2), end(dkm)
    t_back = nb.sub(s, nb.mul(nb.sub(k, 1.0), L))                       # (before the stretch behind: straight back)
    t_far = nb.sub(s, nb.mul(nb.add(k, 3.0), L))                        # (past three ahead: straight on)
    cands = [_mz_comp(nb, _mz_inv(nb, Em), straight(t_back)),           # dj -2
             _mz_comp(nb, _mz_inv(nb, Em), _mz_seg(nb, t, dkm, stl, rc)),  # dj -1
             _mz_seg(nb, t, dk, stl, rc),                               # dj 0
             _mz_comp(nb, E0, _mz_seg(nb, t, dk1, stl, rc)),            # dj 1
             _mz_comp(nb, E0, _mz_comp(nb, E1, _mz_seg(nb, t, dk2, stl, rc))),        # dj 2
             _mz_comp(nb, E0, _mz_comp(nb, E1, _mz_comp(nb, E2, straight(t_far))))]   # dj 3
    ii = nb.float_to_int(nb.add(dj, 2.0))
    T = tuple(nb.index_switch(ii, [c[q] for c in cands]) for q in range(3))
    F, Lf, Th = _mz_comp(nb, _mz_inv(nb, _mz_seg(nb, u0, dk, stl, rc)), T)
    bent = nb.xyz(nb.sub(nb.mul(px, nb.math('COSINE', Th)), Lf), nb.madd(px, nb.math('SINE', Th), F), pz)
    return nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Position': nb.mixv(amount, nb.position(),
                                                                                     bent)}).outputs[0]


# ------------------------------------------------------------------------------------ MX DoorHall (wo1fs S12)
def build_door_hall():
    """wo1fs' hall of doorways (their place S12, Iowa 0:46; v34 on round 7: "make the doorways more detailed and remove
    the glow from the edges of the doors ... the light comes from the left and right sides off screen", built to
    their detail pass): a grey corridor cut by a partition every Spacing, each with a moulded doorway - an
    architrave stepped Steps deep, plinth blocks, a frieze and a cornice over it, lined jambs - raised-panel
    wainscot with a dado rail and skirting down the walls, a ceiling cornice, side doors (some ajar onto the dark),
    a bulb on a cord in every bay, a checker tile floor, papers and fallen plaster; a doorway at the end (lit with
    Door Glow, a figure standing in it with Figure). The music: the hall flies toward you on the beat; the bulbs
    carry the light down the hall (a delay line: the bulb d metres in shows the music of d / Light Speed ago - every
    hit a wave of light racing away down the bulbs), each lit by the level of its moment; the end doorway breathing
    with the bass; the light from the sides is the rig's. mx_part: 0 the mouldings, 1 the plaster, 2 the bulbs,
    3 the end doorway, 4 black (the figure, the dark openings, the cords), 5 the floor (mx_tile: its tiles flown
    with the hall), 6 the door leaves, 7 the papers (the Hall surface)."""
    t = new_tree('MX DoorHall')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum: each bulb its level (the band across the hall)')
    g.inp('React To', 'MENU', key='React', description='The hits that race down the hall as light')
    g.inp('Waveform', 'MENU', key='WSource', description="The waveform whose peaks are that light")
    g.panel('Hall')
    g.inp('Frames', 'INT', 12, 2, 200, description='Bays (a partition with its doorway each)')
    g.inp('Spacing', 'FLOAT', 3.2, 0.5, 100.0, subtype='DISTANCE', description='From one partition to the next '
          '(wo1fs: 3.2 m)')
    g.inp('Width', 'FLOAT', 3.2, 1.0, 100.0, subtype='DISTANCE')
    g.inp('Height', 'FLOAT', 3.8, 1.0, 100.0, subtype='DISTANCE')
    g.inp('Door Width', 'FLOAT', 1.5, 0.3, 50.0, subtype='DISTANCE', key='DW', description='v34: the doorways\' '
          'opening')
    g.inp('Door Height', 'FLOAT', 2.6, 0.3, 50.0, subtype='DISTANCE', key='DH')
    g.inp('Wall Depth', 'FLOAT', 0.22, 0.02, 5.0, subtype='DISTANCE', key='WD', description='v34: how thick a '
          'partition is (its lined jambs)')
    g.inp('Steps', 'INT', 3, 1, 3, description='How many steps deep each architrave is')
    g.inp('Side Doors', 'FLOAT', 0.6, 0.0, 1.0, subtype='FACTOR', key='SideDoors', description='v34: the share of the '
          'bays with a door in a side wall (some ajar onto the dark)')
    g.inp('Both Walls', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='BothWalls', description='v36: the share of the '
          'bays with a door in the other wall too (a door on each wall)')
    g.inp('Doors Ajar', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', key='Ajar', description='v37 (round 10: "can we '
          'remove the half open doors"): how far the side doors left ajar stand open (0: every door shut)')
    g.inp('Bulbs', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', description='v34: a bulb on a cord in every bay, carrying '
          'the light down the hall')
    g.inp('Debris', 'FLOAT', 0.6, 0.0, 1.0, subtype='FACTOR', description='v34: papers and fallen plaster on the floor')
    g.inp('Tile', 'FLOAT', 0.4, 0.05, 10.0, subtype='DISTANCE', description='v34: the floor\'s checker tiles (best a '
          'whole number of them to a bay)')
    g.inp('Near End', 'FLOAT', -1.0, -100.0, 100.0, subtype='DISTANCE', key='Near')
    g.inp('Figure', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', description='1: a figure standing in the doorway at the '
          'end')
    g.panel('Light')
    _light_inputs(g, 40.0, 2.0, 0.15, 'How fast the light runs down the hall (m/s)')
    g.inp('Band Glow', 'FLOAT', 0.8, 0.0, 20.0, key='BandGlow')
    g.inp('Curve', 'FLOAT', 2.0, 0.25, 8.0)
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.inp('Fade (m)', 'FLOAT', 30.0, 0.5, 1000.0, subtype='DISTANCE', key='Fade')
    g.inp('Bulb Glow', 'FLOAT', 1.0, 0.0, 50.0, key='BulbGlow', description='v34: how bright the bulbs are')
    g.inp('Door Glow', 'FLOAT', 3.0, 0.0, 50.0, key='DoorGlow', description='The lit doorway at the end (breathing '
          'with the bass; 0: dark)')
    g.panel('Flight')
    g.inp('Speed (frames per beat)', 'FLOAT', 0.25, -8.0, 8.0, key='Speed')
    g.inp('Ease', 'FLOAT', 1.0, 1.0, 8.0)
    # (v35, round 8 on Found Tape: "another variation that takes 90 degree turns" - the Glyph Street's corners)
    g.inp('Corners', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='v35: 1: the hall turns a sharp 90 degrees '
          'round a corner on the beat (round a square: keep the hall shorter than the loop)')
    g.inp('Corner Every (beats)', 'FLOAT', 8.0, 0.25, 64.0, key='CornerBeats', description='v35: a straight and its '
          'corner take this many beats, every turn starting on the beat')
    g.inp('Turn Beats', 'FLOAT', 1.0, 0.05, 16.0, key='TurnBeats', description='v35: the beats a turn takes')
    g.inp('Corner Radius', 'FLOAT', 4.0, 0.5, 100.0, subtype='DISTANCE', key='CornerR', description='v35: how tight '
          'the corners are (wider than half the hall, or the inner wall folds)')
    g.inp('Even Turns', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='EvenTurns', description='v36: 1: a turn takes '
          'as long as its arc at the straights\' speed - no surge round the corner (Turn Beats then unused)')
    g.inp('Maze', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='v36: 1: each corner turns left or right by a '
          'coin - a maze of the same hall - instead of always round a square')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The Hall surface: plaster, mouldings, tiles; the bulbs and the doorway '
          'lit')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    wsrc = nb.menu_switch(g.socket('WSource'), WAVE_SOURCES)
    travel = nb.mul(_stepped(nb, _smooth(nb, C, 'ch_beat'), g.socket('Ease')), g.socket('Speed'))
    bass = _smooth(nb, C, 'ch_bass')
    seed = g.socket('Seed')
    W, H, sp, Fn = (g.socket(k) for k in ('Width', 'Height', 'Spacing', 'Frames'))
    # (v35: Corners - flown round a square loop instead, every turn on the beat, the hall laid along it)
    corners = nb.compare('GREATER_THAN', g.socket('Corners'), 0.5)
    cam_m, stl = _beat_corners(nb, _smooth(nb, C, 'ch_beat'), nb.mul(g.socket('Speed'), sp), g.socket('CornerBeats'),
                               g.socket('TurnBeats'), g.socket('CornerR'), even=g.socket('EvenTurns'))
    travel = nb.switch('FLOAT', corners, travel, nb.div(cam_m, nb.math('MAXIMUM', sp, 0.01)))
    fl = nb.math('FLOOR', travel)
    fr = nb.sub(travel, fl)
    DW = nb.math('MINIMUM', g.socket('DW'), nb.sub(W, 0.6))
    DH = nb.math('MINIMUM', g.socket('DH'), nb.sub(H, 0.5))
    tw = g.socket('WD')
    near = g.socket('Near')
    far = nb.madd(Fn, sp, near)
    hw = nb.mul(W, 0.5)
    nb.next_col()
    # ---- every bay's boxes: one point a box, its place, size, turn and part from a table by its number in the bay
    bw = 0.075                                                        # (an architrave step's width)
    bl = nb.sub(sp, tw)                                               # (the bay's length between partitions)
    NPART = 51
    cnt = nb.float_to_int(nb.mul(Fn, float(NPART)))
    pts = nb.node('GeometryNodePoints', {'Count': cnt, 'Radius': 0.01}).outputs[0]
    i = nb.index()
    k = nb.math('FLOOR', nb.div(i, float(NPART)))
    pa = nb.float_to_int(nb.math('FLOORED_MODULO', i, float(NPART)))
    y = nb.madd(nb.sub(k, fr), sp, near)                              # (the partition's middle)
    bid = nb.float_to_int(nb.add(k, fl))                              # (the bay's own number, kept as it flies)

    def rnd(lo, hi, n):
        return _rand(nb, lo, hi, bid, nb.math('ADD', seed, float(n)))
    yf = nb.sub(y, nb.mul(tw, 0.5))                                   # (its near face)
    yb = nb.add(y, nb.mul(sp, 0.5))                                   # (the bay's middle)
    y0 = nb.add(y, nb.mul(tw, 0.5))                                   # (where the bay starts past the partition)
    S = g.socket('Steps')
    rows = []                                    # (pos, size, part, keep, turn)

    def row(pos, size, part, keep=1.0, turn=0.0):
        rows.append((pos, size, part, keep, turn))
    # the partition round the doorway, its jambs lined
    sw = nb.mul(nb.sub(W, DW), 0.5)
    for sg in (-1.0, 1.0):
        row(nb.xyz(nb.mul(nb.mul(nb.add(W, DW), 0.25), sg), y, nb.mul(H, 0.5)), nb.xyz(sw, tw, H), 1.0)
    row(nb.xyz(0.0, y, nb.mul(nb.add(DH, H), 0.5)), nb.xyz(DW, tw, nb.sub(H, DH)), 1.0)
    for sg in (-1.0, 1.0):
        row(nb.xyz(nb.mul(nb.sub(nb.mul(DW, 0.5), 0.015), sg), y, nb.mul(DH, 0.5)),
            nb.xyz(0.03, nb.add(tw, 0.012), DH), 0.0)
    row(nb.xyz(0.0, y, nb.sub(DH, 0.015)), nb.xyz(DW, nb.add(tw, 0.012), 0.03), 0.0)
    # the architrave: Steps bands stepping out from the opening, the innermost standing proud
    for st in range(3):
        proj = 0.025 + (2 - st) * 0.02
        on = nb.compare('LESS_THAN', float(st), S)
        top = nb.add(DH, (st + 1) * bw)
        ya = nb.sub(yf, proj * 0.5)
        for sg in (-1.0, 1.0):
            row(nb.xyz(nb.mul(nb.add(nb.mul(DW, 0.5), st * bw + bw * 0.5), sg), ya, nb.mul(nb.add(top, 0.28), 0.5)),
                nb.xyz(bw, proj, nb.sub(top, 0.28)), 0.0, on)
        row(nb.xyz(0.0, ya, nb.add(DH, st * bw + bw * 0.5)), nb.xyz(nb.add(DW, 2 * (st + 1) * bw), proj, bw), 0.0, on)
    # plinth blocks, a frieze and a cornice over it
    ow = nb.madd(S, 2.0 * bw, DW)                                     # (the architrave's outer width)
    for sg in (-1.0, 1.0):
        row(nb.xyz(nb.mul(nb.madd(S, bw * 0.5, nb.mul(DW, 0.5)), sg), nb.sub(yf, 0.0425), 0.15),
            nb.xyz(nb.madd(S, bw, 0.03), 0.085, 0.3), 0.0)
    ztop = nb.madd(S, bw, DH)
    row(nb.xyz(0.0, nb.sub(yf, 0.02), nb.add(ztop, 0.07)), nb.xyz(ow, 0.04, 0.14), 0.0)
    row(nb.xyz(0.0, nb.sub(yf, 0.05), nb.add(ztop, 0.175)), nb.xyz(nb.add(ow, 0.2), 0.1, 0.07), 0.0)
    # the walls of the bay: wainscot with two raised panels a side, a dado rail, skirting, a cornice at the ceiling
    dado = 1.0
    for sg in (-1.0, 1.0):
        row(nb.xyz(nb.mul(nb.sub(hw, 0.015), sg), yb, dado * 0.5), nb.xyz(0.03, bl, dado), 0.0)
        for q in (0.2, 0.8):
            row(nb.xyz(nb.mul(nb.sub(hw, 0.035), sg), nb.madd(bl, q, y0), dado * 0.5 + 0.03),
                nb.xyz(0.02, nb.mul(bl, 0.3), dado - 0.3), 0.0)
        row(nb.xyz(nb.mul(nb.sub(hw, 0.03), sg), yb, dado), nb.xyz(0.06, bl, 0.05), 0.0)
        row(nb.xyz(nb.mul(nb.sub(hw, 0.025), sg), yb, 0.08), nb.xyz(0.05, bl, 0.16), 0.0)
        row(nb.xyz(nb.mul(nb.sub(hw, 0.06), sg), yb, nb.sub(H, 0.06)), nb.xyz(0.12, bl, 0.12), 0.0)
        row(nb.xyz(nb.mul(nb.sub(hw, 0.03), sg), yb, nb.sub(H, 0.17)), nb.xyz(0.06, bl, 0.1), 0.0)
    # a side door in a share of the bays, on one side: a dark opening, its architrave, its leaf shut or ajar
    sdw, sdh = 0.9, 2.1
    has_sd = nb.compare('LESS_THAN', rnd(0.0, 1.0, 31), g.socket('SideDoors'))
    sgd = nb.math('SIGN', rnd(-1.0, 1.0, 32))
    row(nb.xyz(nb.mul(nb.sub(hw, 0.075), sgd), yb, sdh * 0.5), nb.xyz(0.02, sdw, sdh), 4.0, has_sd)
    for sy in (-1.0, 1.0):
        row(nb.xyz(nb.mul(nb.sub(hw, 0.09), sgd), nb.add(yb, sy * (sdw * 0.5 + 0.05)), (sdh + 0.1) * 0.5),
            nb.xyz(0.05, 0.1, sdh + 0.1), 0.0, has_sd)
    row(nb.xyz(nb.mul(nb.sub(hw, 0.09), sgd), yb, sdh + 0.05), nb.xyz(0.05, sdw + 0.2, 0.1), 0.0, has_sd)
    ajar = nb.mul(nb.mul(nb.compare('GREATER_THAN', rnd(0.0, 1.0, 33), 0.35), rnd(0.35, 1.1, 34)), g.socket('Ajar'))
    hx = nb.mul(nb.sub(hw, 0.1), sgd)                                 # (the hinge, at the far post)
    hy = nb.add(yb, sdw * 0.5)
    lx = nb.sub(hx, nb.mul(nb.mul(sgd, nb.math('SINE', ajar)), sdw * 0.5))
    ly = nb.sub(hy, nb.mul(nb.math('COSINE', ajar), sdw * 0.5))
    row(nb.xyz(lx, ly, sdh * 0.5 - 0.01), nb.xyz(0.045, sdw - 0.02, sdh - 0.03), 6.0, has_sd, nb.mul(ajar, sgd))
    # (v36: a door in the other wall too, in a share of the bays - a door on each wall)
    has_sd2 = nb.mul(has_sd, nb.compare('LESS_THAN', rnd(0.0, 1.0, 35), g.socket('BothWalls')))
    sgo = nb.mul(sgd, -1.0)
    row(nb.xyz(nb.mul(nb.sub(hw, 0.075), sgo), yb, sdh * 0.5), nb.xyz(0.02, sdw, sdh), 4.0, has_sd2)
    for sy in (-1.0, 1.0):
        row(nb.xyz(nb.mul(nb.sub(hw, 0.09), sgo), nb.add(yb, sy * (sdw * 0.5 + 0.05)), (sdh + 0.1) * 0.5),
            nb.xyz(0.05, 0.1, sdh + 0.1), 0.0, has_sd2)
    row(nb.xyz(nb.mul(nb.sub(hw, 0.09), sgo), yb, sdh + 0.05), nb.xyz(0.05, sdw + 0.2, 0.1), 0.0, has_sd2)
    ajar2 = nb.mul(nb.mul(nb.compare('GREATER_THAN', rnd(0.0, 1.0, 36), 0.45), rnd(0.35, 1.1, 37)),
                   g.socket('Ajar'))
    hx2 = nb.mul(nb.sub(hw, 0.1), sgo)
    lx2 = nb.sub(hx2, nb.mul(nb.mul(sgo, nb.math('SINE', ajar2)), sdw * 0.5))
    ly2 = nb.sub(hy, nb.mul(nb.math('COSINE', ajar2), sdw * 0.5))
    row(nb.xyz(lx2, ly2, sdh * 0.5 - 0.01), nb.xyz(0.045, sdw - 0.02, sdh - 0.03), 6.0, has_sd2, nb.mul(ajar2, sgo))
    # papers and fallen plaster on the floor
    dbr = g.socket('Debris')
    for q in range(5):
        row(nb.xyz(nb.mul(rnd(-1.0, 1.0, 40 + q), nb.sub(hw, 0.35)), nb.madd(rnd(0.05, 0.95, 50 + q), bl, y0),
                   0.004 + 0.001 * q),
            nb.xyz(0.21, 0.29, 0.004), 7.0, nb.compare('LESS_THAN', rnd(0.0, 1.0, 60 + q), dbr),
            rnd(0.0, TAU, 70 + q))
    for q in range(3):
        sz = rnd(0.05, 0.16, 80 + q)
        row(nb.xyz(nb.mul(nb.math('SIGN', rnd(-1.0, 1.0, 90 + q)), nb.sub(hw, rnd(0.12, 0.45, 95 + q))),
                   nb.madd(rnd(0.05, 0.95, 100 + q), bl, y0), nb.mul(sz, 0.3)),
            nb.xyz(sz, nb.mul(sz, 0.8), nb.mul(sz, 0.6)), 1.0,
            nb.compare('LESS_THAN', rnd(0.0, 1.0, 105 + q), nb.mul(dbr, 0.8)), rnd(0.0, TAU, 110 + q))
    assert len(rows) == NPART, len(rows)
    pos = nb.index_switch(pa, [r[0] for r in rows], data_type='VECTOR')
    size = nb.index_switch(pa, [r[1] for r in rows], data_type='VECTOR')
    part = nb.index_switch(pa, [r[2] for r in rows])
    keep = nb.index_switch(pa, [r[3] for r in rows])
    turn = nb.index_switch(pa, [r[4] for r in rows])
    pts = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Position': pos}).outputs[0]
    pts = nb.store(pts, 'mxh_sz', size, data_type='FLOAT_VECTOR')
    pts = nb.store(pts, 'mxh_rz', turn)
    pts = nb.store(pts, 'mx_part', part)
    pts = _store_all(nb, pts, 0.0, 0.0, 0.0, 0.0)
    pts = nb.store(pts, 'mx_glow', 0.0)
    pts = _keep_pts(nb, pts, nb.compare('GREATER_THAN', keep, 0.5))
    cube = nb.node('GeometryNodeMeshCube', {'Size': (1.0, 1.0, 1.0)}).outputs['Mesh']
    boxes = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': cube,
                                                     'Rotation': _euler_rot(nb, 0.0, 0.0, nb.named('mxh_rz')),
                                                     'Scale': nb.named('mxh_sz', 'FLOAT_VECTOR')}).outputs[0]
    boxes = nb.node('GeometryNodeRealizeInstances', {'Geometry': boxes}).outputs[0]
    for a_ in ('mxh_sz', 'mxh_rz'):
        boxes = nb.node('GeometryNodeRemoveAttribute', {'Geometry': boxes, 'Name': a_}).outputs[0]
    nb.next_col()
    # ---- the bulbs on their cords, one a bay: each lit by the music of its moment (the delay line down the hall)
    cord = 0.75
    bp = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(Fn), 'Radius': 0.01}).outputs[0]
    kb = nb.index()
    yb2 = nb.add(nb.madd(nb.sub(kb, fr), sp, near), nb.mul(sp, 0.5))
    bp = nb.node('GeometryNodeSetPosition', {'Geometry': bp, 'Position': nb.xyz(0.0, yb2, nb.sub(H, cord))}).outputs[0]
    d, tt, ft = _moment(nb, g, C, yb2)
    hit = nb.mul(_hits(nb, g, C, react, ft), _peak(nb, C, wsrc, nb.div(ft, g.socket('FPS'))))
    lvl = nb.math('MINIMUM', nb.math('POWER', nb.math('MAXIMUM', _spec_t(nb, C, src, ft, nb.mul(
        nb.math('FRACT', nb.mul(nb.add(kb, fl), 0.137)), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.6))), 0.0),
        g.socket('Curve')), 1.3)
    drop = _at_t(nb, C, 'ch_drop', ft)
    fade = nb.math('EXPONENT', nb.div(nb.mul(nb.math('MAXIMUM', nb.sub(yb2, near), 0.0), -1.0), g.socket('Fade')))
    fade = nb.mul(fade, nb.map_range(yb2, nb.sub(far, sp), far, 1.0, 0.0, interp='SMOOTHSTEP'))
    glow = nb.mul(nb.mul(nb.mul(nb.add(nb.madd(lvl, g.socket('BandGlow'), g.socket('Rest')),
                                       nb.mul(hit, g.socket('HitGlow'))), fade),
                         nb.madd(drop, g.socket('DropGlow'), 1.0)), g.socket('BulbGlow'))
    bp = _store_all(nb, bp, nb.clamp(nb.madd(lvl, 0.6, nb.mul(hit, 0.6)), 0.0, 1.5), 0.0, 0.0, hit)
    bp = nb.store(nb.store(bp, 'mx_glow', glow), 'mx_part', 2.0)
    bulb = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 0.055, 'Subdivisions': 2}).outputs['Mesh']
    bulbs = nb.node('GeometryNodeInstanceOnPoints', {'Points': bp, 'Instance': bulb}).outputs[0]
    bulbs = nb.node('GeometryNodeRealizeInstances', {'Geometry': bulbs}).outputs[0]
    cb = nb.node('GeometryNodeMeshCube', {'Size': (0.008, 0.008, cord)}).outputs['Mesh']
    cb = nb.node('GeometryNodeTransform', {'Geometry': cb, 'Translation': (0.0, 0.0, cord * 0.5)}).outputs[0]
    cords = nb.node('GeometryNodeInstanceOnPoints', {'Points': bp, 'Instance': cb}).outputs[0]
    cords = nb.node('GeometryNodeRealizeInstances', {'Geometry': cords}).outputs[0]
    cords = nb.store(nb.store(cords, 'mx_part', 4.0), 'mx_glow', 0.0)
    lamps = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'},
                    inputs={'Switch': nb.compare('GREATER_THAN', g.socket('Bulbs'), 0.5),
                            'True': _join(nb, bulbs, cords)}).outputs[0]
    nb.next_col()
    # ---- the walls, floor and ceiling (still: the corridor is the same all along; the floor's tiles flown with the
    # hall, a whole number of them to a bay) and the doorway at the end
    L = nb.sub(far, near)
    ymid = nb.mul(nb.add(near, far), 0.5)
    shell = []
    rows_ = nb.float_to_int(nb.math('MAXIMUM', nb.math('CEIL', nb.div(L, 0.4)), 2.0))   # (v35: rows down the hall,
    for size_v, at, prt in ((nb.xyz(W, L, 0.1), nb.xyz(0.0, ymid, -0.05), 5.0),        # so it bends round corners)
                            (nb.xyz(W, L, 0.1), nb.xyz(0.0, ymid, nb.add(H, 0.05)), 1.0),
                            (nb.xyz(0.1, L, H), nb.xyz(nb.mul(nb.add(hw, 0.05), -1.0), ymid, nb.mul(H, 0.5)), 1.0),
                            (nb.xyz(0.1, L, H), nb.xyz(nb.add(hw, 0.05), ymid, nb.mul(H, 0.5)), 1.0)):
        cb_ = nb.node('GeometryNodeMeshCube', {'Size': size_v, 'Vertices Y': rows_}).outputs['Mesh']
        cb_ = nb.node('GeometryNodeTransform', {'Geometry': cb_, 'Translation': at}).outputs[0]
        shell.append(nb.store(cb_, 'mx_part', prt))
    walls = _join(nb, *shell)
    walls = _store_all(nb, walls, 0.0, 0.0, 0.0, 0.0)
    walls = nb.store(walls, 'mx_glow', 0.0)
    tile = nb.math('MAXIMUM', g.socket('Tile'), 0.05)
    tile = nb.div(sp, nb.math('MAXIMUM', nb.math('ROUND', nb.div(sp, tile)), 1.0))
    wx, wy, wz = nb.sep(nb.position())
    walls = nb.store(walls, 'mx_tile', nb.xyz(nb.div(wx, tile), nb.div(nb.madd(fr, sp, wy), tile), wz),
                     data_type='FLOAT_VECTOR')
    # the end: a last partition with the doorway, lit behind (breathing with the bass), the figure in it
    endw = []
    for size_v, at in ((nb.xyz(sw, 0.2, H), nb.xyz(nb.mul(nb.add(W, DW), -0.25), far, nb.mul(H, 0.5))),
                       (nb.xyz(sw, 0.2, H), nb.xyz(nb.mul(nb.add(W, DW), 0.25), far, nb.mul(H, 0.5))),
                       (nb.xyz(DW, 0.2, nb.sub(H, DH)), nb.xyz(0.0, far, nb.mul(nb.add(DH, H), 0.5)))):
        cb_ = nb.node('GeometryNodeMeshCube', {'Size': size_v}).outputs['Mesh']
        endw.append(nb.node('GeometryNodeTransform', {'Geometry': cb_, 'Translation': at}).outputs[0])
    endw = nb.store(nb.store(_store_all(nb, _join(nb, *endw), 0.0, 0.0, 0.0, 0.0), 'mx_glow', 0.0), 'mx_part', 1.0)
    door = nb.node('GeometryNodeMeshGrid', {'Size X': nb.add(DW, 0.4), 'Size Y': nb.add(DH, 0.4), 'Vertices X': 2,
                                            'Vertices Y': 2}).outputs[0]
    dx, dy_, _dz = nb.sep(nb.position())
    door = nb.node('GeometryNodeSetPosition', {'Geometry': door, 'Position': nb.xyz(
        dx, nb.add(far, 0.6), nb.add(dy_, nb.mul(DH, 0.5)))}).outputs[0]
    door = _store_all(nb, door, nb.madd(bass, 0.5, 0.4), 0.0, 0.0, 0.0)
    door = nb.store(nb.store(door, 'mx_glow', nb.mul(g.socket('DoorGlow'), nb.madd(bass, 0.8, 0.6))), 'mx_part', 3.0)
    # the figure: a dark silhouette standing just inside the doorway
    fy = nb.add(far, 0.35)
    body = nb.node('GeometryNodeMeshCylinder', {'Vertices': 12, 'Radius': 0.2, 'Depth': 0.75}).outputs['Mesh']
    body = nb.node('GeometryNodeTransform', {'Geometry': body, 'Translation': nb.xyz(0.0, fy, 1.25),
                                             'Scale': (1.0, 0.6, 1.0)}).outputs[0]
    head = nb.node('GeometryNodeMeshUVSphere', {'Segments': 12, 'Rings': 8, 'Radius': 0.12}).outputs['Mesh']
    head = nb.node('GeometryNodeTransform', {'Geometry': head, 'Translation': nb.xyz(0.0, fy, 1.78)}).outputs[0]
    legs = []
    for lx_ in (-0.09, 0.09):
        lg = nb.node('GeometryNodeMeshCylinder', {'Vertices': 8, 'Radius': 0.075, 'Depth': 0.88}).outputs['Mesh']
        legs.append(nb.node('GeometryNodeTransform', {'Geometry': lg, 'Translation': nb.xyz(lx_, fy, 0.44)}).outputs[0])
    arms = []
    for ax_ in (-0.26, 0.26):
        am = nb.node('GeometryNodeMeshCylinder', {'Vertices': 8, 'Radius': 0.055, 'Depth': 0.7}).outputs['Mesh']
        arms.append(nb.node('GeometryNodeTransform', {'Geometry': am, 'Translation': nb.xyz(ax_, fy, 1.22)}).outputs[0])
    fig = _join(nb, body, head, *legs, *arms)
    fig = _store_all(nb, fig, 0.0, 0.0, 0.0, 0.0)
    fig = nb.store(nb.store(fig, 'mx_glow', 0.0), 'mx_part', 4.0)
    fig = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'},
                  inputs={'Switch': nb.compare('GREATER_THAN', g.socket('Figure'), 0.5), 'True': fig}).outputs[0]
    geo = _join(nb, boxes, lamps, walls, endw, door, fig)
    maze = nb.compare('GREATER_THAN', g.socket('Maze'), 0.5)
    geo = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'}, inputs={
        'Switch': maze, 'False': _corner_bend(nb, geo, cam_m, stl, g.socket('CornerR'), corners),
        'True': _maze_bend(nb, geo, cam_m, stl, g.socket('CornerR'), corners, seed)}).outputs[0]
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'WSource', 'Mix')
    t['mx_version'] = V34_VERSIONS['MX DoorHall']
    return t


BUILDERS = {'MX ShardField': build_shard_field, 'MX FieldCage': build_field_cage,
            'MX ShockDomes': build_shock_domes, 'MX PlasmaBridge': build_plasma_bridge,
            'MX LightningTree': build_lightning_tree, 'MX ImpactBurst': build_impact_burst,
            'MX DoorHall': build_door_hall}
for _n, _b in BUILDERS.items():
    _b.version = V34_VERSIONS.get(_n, V33_VERSION)
