"""v30: more of Ducky 3D's tutorials as visualizers, each a Look that is the whole preset on its own (looks_v30.py),
with the music driving the light through them the Cable Throat's way (the light d metres along shows the music of
d / Light Speed ago, the delayed channels read between frames). Each reads the baked audio like groups.py's
(MX_DATA_*: plays, scrubs and renders exactly, nothing running at render time) and stores mx_val / mx_age / mx_u /
mx_kick / mx_glow, so it wears any Surface and takes any Visualizer Effect; their own surfaces are in
surfaces_v30.py.

  MX HudTunnel    His HUD fly-through ('Power of Masking', 8hHGaJcRxf0, with his HUD rings, nnDfbwNhAtE):
                  transparent HUD walls across the camera's path, one every few metres, each a grid of cells drawn
                  only by masks in its surface (fine glowing grid lines, bold plus icons on the crossings, quartered
                  rings in a few cells, a few cells filled) - and each wall a moment of the song (the wall d metres in
                  shows the music of d / Light Speed ago): its cells lit by their band (lows in the middle, highs at
                  the edges), every hit lighting the grid of the wall at the front and racing away down the walls,
                  the rings clicking round a quarter turn on the beat, a few cells fading in and out on the tempo;
                  the walls fly toward the camera at a steady pace on the tempo and the whole tunnel rolls slowly
                  (his camera roll)
  MX CableBundle  His fake-simulation cable bundle (n4psu1Vdqso): cables lying side by side, undulating like cloth
                  all the time (a moving 4D noise, no physics), and the music running down the glass ones as light:
                  the light d metres along a cable shows its band of d / Light Speed ago, every hit a dash racing
                  down the glass cables (half of them carry the hits you react to, half the snare's; each a little
                  faster or slower, so the dashes fan out); the bass
                  swells the undulation and every kick is a bulge travelling down the bundle with its light
  MX HoloTerrain  His hologram landscape (isolines, UOkrB09xkBY): an invisible terrain drawn only by thin contour
                  lines over a dotted grid floor, flown over at a steady speed - and the song is the land: each
                  stretch of ground carries a moment of the song, so the music still to come rises ahead of you as
                  ridges (the lows in the mountains at the sides, the highs on the valley floor) that arrive under
                  the camera on the moment they play, the hits lighting the contour lines as they come and the front
                  flashing as they land
"""
import math

from .groups import REACT_CHANNELS, SPEC_SOURCES, WAVE_SOURCES, Ctx, _join, _menu_default, data_inputs
from .groups_art import _rand, _rot_y, _store_all
from .groups_v26 import _stepped
from .groups_v29b import (_at_t, _bass_avg, _beat_corners, _corner_bend, _flight_inputs, _hits, _imul, _keep,
                          _light_inputs, _moment, _peak, _smooth, _spec_t, _travel)
from .groups_v26 import _fpb
from .nodes import NB, Iface, new_tree

V30_VERSION = 3          # v31: the cables' light born at Light From (in view, on the beat), their kick bulge
V30_CHANGED = {'MX HoloTerrain': 4}   # v44: the canyon's Corners (Maki-e Corners) and Stems (Stem Ranges)
                         # eased (Bulge Soft); the terrain's Beat Pulse and Kick Lift (on the beat), its Wrap into a
                         # tunnel, Twist and Roll; v33: the HUD's Round (a disc) and Burst (tiles shooting out on the
                         # beat)
TAU = 2 * math.pi


def _noise(nb, vec, scale=1.0, w=None, detail=0.0, rough=0.5):
    """A Noise texture (3D, or 4D with w) -> (Fac, Color)."""
    n = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '4D' if w is not None else '3D'},
                inputs={'Vector': vec, 'Scale': scale, 'Detail': detail, 'Roughness': rough})
    if w is not None:
        nb.set(n, 'W', w)
    return n.outputs['Fac'], n.outputs['Color']


def _smoothstep(nb, v, a, b):
    return nb.map_range(v, a, b, 0.0, 1.0, interp='SMOOTHSTEP')


def _level(nb, g, C, src, ft, band):
    """A band's level at a moment, shaped by Curve (only the loud bands light up), at most 1.3."""
    return nb.math('MINIMUM', nb.math('POWER', nb.math('MAXIMUM', _spec_t(nb, C, src, ft, band), 0.0),
                                      g.socket('Curve')), 1.3)


def _attacks(nb, C, react, ft, lag=1.0):
    """The hits' attack at a moment, the ones you react to and the snare: how much each rose over the last frame,
    so the light a hit sends is a short dash (its first instant), not its whole ring-out."""
    def rise(name, sock):
        return nb.math('MAXIMUM', nb.sub(_at_t(nb, C, name, ft, sock=sock), _at_t(nb, C, name, nb.sub(ft, lag),
                                                                                   sock=sock)), 0.0)
    return rise(react, True), rise('ch_snare', False)


def _source_inputs(g, spec_desc, react_desc, wave_desc):
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description=spec_desc)
    g.inp('React To', 'MENU', key='React', description=react_desc)
    g.inp('Waveform', 'MENU', key='WSource', description=wave_desc)


def _menus(nb, g):
    return (nb.menu_switch(g.socket('Source'), SPEC_SOURCES), nb.menu_switch(g.socket('React'), REACT_CHANNELS),
            nb.menu_switch(g.socket('WSource'), WAVE_SOURCES))


def _menu_defaults(g):
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'WSource', 'Mix')


# ------------------------------------------------------------------------------------ MX HudTunnel (Ducky 3D)
def build_hud_tunnel():
    t = new_tree('MX HudTunnel')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum in the cells: lows in the middle of each wall, highs at its edges',
                   'The hits that light the grid of the wall at the front and race away down the walls',
                   "The waveform whose peaks are the hits' light")
    g.panel('Walls')
    g.inp('Walls', 'INT', 6, 2, 400, description='HUD walls in the tunnel')
    g.inp('Spacing', 'FLOAT', 10.0, 0.2, 100.0, subtype='DISTANCE', description='From one wall to the next (his 10 m)')
    g.inp('Width', 'FLOAT', 96.0, 0.5, 2000.0, subtype='DISTANCE', description='Huge, as he scales them: the walls '
          'fill the frame to the haze')
    g.inp('Height', 'FLOAT', 54.0, 0.5, 2000.0, subtype='DISTANCE')
    g.inp('Columns', 'INT', 64, 1, 1000, description='Cells across each wall')
    g.inp('Rows', 'INT', 36, 1, 1000, description='Cells up each wall')
    g.inp('Open Middle', 'FLOAT', 0.0, 0.0, 500.0, subtype='DISTANCE', key='Hole', description='A round hole this '
          'wide in the middle of every wall (its cells left out), to see straight down the tunnel')
    g.inp('Near End', 'FLOAT', -1.5, -1000.0, 1000.0, subtype='DISTANCE', key='Near',
          description='Where the nearest wall is (just behind the camera)')
    g.inp('Near Fade', 'FLOAT', 2.5, 0.0, 100.0, subtype='DISTANCE', key='NearFade', description='The walls fade out '
          'over this distance as they reach the camera, so flying through one never flashes')
    g.inp('Roll (turns per bar)', 'FLOAT', 0.03125, -4.0, 4.0, key='Roll', description='The whole tunnel turning '
          'round its axis (his camera roll: one turn every 32 bars)')
    g.inp('Round', 'FLOAT', 0.0, 0.0, 2000.0, subtype='DISTANCE', description='v33: the walls cut to a disc this wide '
          '(0: whole) - a round HUD in the middle of the frame')
    g.inp('Burst', 'FLOAT', 0.0, 0.0, 200.0, subtype='DISTANCE', description='v33: how far square cells shoot out of '
          'the HUD on every beat (out from its middle and toward you), fading as they fly')
    g.inp('Burst Share', 'FLOAT', 0.12, 0.0, 1.0, subtype='FACTOR', key='BurstShare', description='v33: the share of '
          'cells that shoot out on a beat (a new few each beat, most from the rim)')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.panel('Light')
    _light_inputs(g, 60.0, 1.6, 0.25, 'How fast the light runs down the tunnel (m/s): the wall d metres in shows the '
                  'song of d / speed seconds ago')
    g.inp('Band Glow', 'FLOAT', 1.0, 0.0, 20.0, key='BandGlow', description='How bright the cells lit by their band '
          'are')
    g.inp('Curve', 'FLOAT', 2.0, 0.25, 8.0, description='Shapes the levels: higher = only the loud bands light up')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow', description='How much brighter the walls are in the '
          'drop (it arrives at the front and races down the tunnel too)')
    g.inp('Rings', 'FLOAT', 0.05, 0.0, 1.0, subtype='FACTOR', key='RingShare', description='The share of cells '
          'holding a quartered ring (his HUD rings)')
    g.inp('Panels', 'FLOAT', 0.03, 0.0, 1.0, subtype='FACTOR', key='PanelShare', description='The share of cells '
          'filled with light')
    g.inp('Blink (per beat)', 'FLOAT', 0.25, 0.0, 8.0, key='Blink', description='How often the rings and panels fade '
          'in and out (each at its own phase: his random few fading in and out)')
    g.inp('Ring Turn', 'FLOAT', 0.25, -4.0, 4.0, key='RingTurn', description='Turns the rings click round on each '
          'beat (eased; each ring its own way)')
    g.inp('Fade (m)', 'FLOAT', 12.0, 0.5, 1000.0, subtype='DISTANCE', key='Fade', description='How quickly the far '
          'walls fade into the dark (his haze: only about three walls show)')
    _flight_inputs(g, 0.25, 'walls', 'Walls the tunnel flies toward you each beat')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The walls (HUD surface: grid lines, plus icons, quartered rings and '
          'panels, all drawn by masks)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    travel = _travel(nb, g, C)
    fl = nb.math('FLOOR', travel)
    fr = nb.sub(travel, fl)
    seed = g.socket('Seed')
    sp = g.socket('Spacing')
    W = g.socket('Walls')
    nb.next_col()
    # ---- one point a wall: its place (flying toward the camera, its own number kept as it flies) and its moment
    pts = nb.node('GeometryNodePoints', {'Count': W, 'Position': nb.xyz(0.0, nb.madd(nb.sub(nb.index(), fr), sp,
                                                                                         g.socket('Near')), 0.0),
                                         'Radius': 0.01}).outputs[0]
    _px, wy, _pz = nb.sep(nb.position())
    _d, _tt, ft = _moment(nb, g, C, wy)
    walls = nb.store(nb.store(pts, 'mxw_ft', ft), 'mxw_rid', nb.add(nb.index(), fl))
    nb.next_col()
    ftn = nb.named('mxw_ft')
    hit = nb.mul(_hits(nb, g, C, react, ftn), _peak(nb, C, wsrc, nb.div(ftn, g.socket('FPS'))))
    drop = _at_t(nb, C, 'ch_drop', ftn)
    near = nb.math('MAXIMUM', nb.sub(wy, g.socket('Near')), 0.0)
    fade = nb.math('EXPONENT', nb.div(nb.mul(near, -1.0), g.socket('Fade')))
    slot = nb.div(nb.sub(wy, g.socket('Near')), sp)                 # (a wall coming in at the far end never pops)
    fade = nb.mul(fade, nb.map_range(slot, nb.sub(W, 2.0), nb.sub(W, 1.0), 1.0, 0.0, interp='SMOOTHSTEP'))
    fade = nb.mul(fade, _smoothstep(nb, wy, 0.15, nb.math('MAXIMUM', g.socket('NearFade'), 0.2)))
    walls = nb.store(walls, 'mxw_hit', nb.mul(hit, g.socket('HitGlow')))
    walls = nb.store(walls, 'mxw_lift', nb.mul(fade, nb.madd(drop, g.socket('DropGlow'), 1.0)))
    walls = nb.store(walls, 'mxw_bt', _at_t(nb, C, 'ch_beat', ftn))
    nb.next_col()
    # ---- a wall: a grid of cells standing across the tunnel (x across, z up), its cell coordinates for the masks
    Cn, Rn = g.socket('Columns'), g.socket('Rows')
    cw, ch = nb.div(g.socket('Width'), Cn), nb.div(g.socket('Height'), Rn)
    one = nb.node('FunctionNodeIntegerMath', props={'operation': 'ADD'})
    nb.set(one, 0, Cn)
    nb.set(one, 1, 1)
    two = nb.node('FunctionNodeIntegerMath', props={'operation': 'ADD'})
    nb.set(two, 0, Rn)
    nb.set(two, 1, 1)
    grid = nb.node('GeometryNodeMeshGrid', {'Size X': g.socket('Width'), 'Size Y': g.socket('Height'),
                                            'Vertices X': one.outputs[0], 'Vertices Y': two.outputs[0]}).outputs[0]
    gx, gy, _gz = nb.sep(nb.position())
    grid = nb.store(grid, 'mx_uv', nb.xyz(nb.madd(Cn, 0.5, nb.div(gx, cw)), nb.madd(Rn, 0.5, nb.div(gy, ch)), 0.0),
                    data_type='FLOAT_VECTOR')
    grid = nb.node('GeometryNodeSetPosition', {'Geometry': grid, 'Position': nb.xyz(gx, 0.0, gy)}).outputs[0]
    geo = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': grid}).outputs[0]
    geo = nb.node('GeometryNodeRealizeInstances', {'Geometry': geo}).outputs[0]
    nb.next_col()
    # ---- every cell (a face): its wall, its band by its distance from the middle, its kind, its blink and turn
    cells = nb.mul(Cn, Rn)
    fi = nb.index()
    k = nb.math('FLOOR', nb.div(fi, cells))
    ki = nb.float_to_int(k)
    cid = nb.sub(fi, nb.mul(k, cells))

    def wall(name):
        return nb.sample_index(walls, nb.named(name), ki)
    fx, _fy, fz = nb.sep(nb.position())                             # (on the face domain: the cell's middle)
    rad = nb.math('SQRT', nb.add(nb.mul(fx, fx), nb.mul(fz, fz)))
    half = nb.math('MAXIMUM', nb.mul(nb.math('SQRT', nb.add(nb.mul(g.socket('Width'), g.socket('Width')),
                                                            nb.mul(g.socket('Height'), g.socket('Height')))), 0.5),
                   0.01)
    b01 = nb.clamp(nb.div(rad, half), 0.0, 1.0)
    band = nb.mul(b01, nb.sub(g.socket('Bands'), 1.0))
    lvl = _level(nb, g, C, src, wall('mxw_ft'), band)
    hk = wall('mxw_hit')
    ident = nb.float_to_int(nb.madd(wall('mxw_rid'), cells, cid))
    r1 = _rand(nb, 0.0, 1.0, ident, seed)
    r2 = _rand(nb, 0.0, 1.0, ident, nb.add(seed, 7))
    r3 = _rand(nb, 0.0, 1.0, ident, nb.add(seed, 13))
    rs = g.socket('RingShare')
    kind = nb.add(nb.compare('LESS_THAN', r1, rs),
                  nb.mul(nb.mul(nb.compare('GREATER_EQUAL', r1, rs), nb.compare('LESS_THAN', r1, nb.add(
                      rs, g.socket('PanelShare')))), 2.0))
    bt = wall('mxw_bt')
    blink = _smoothstep(nb, nb.math('SINE', nb.mul(nb.madd(bt, g.socket('Blink'), r2), TAU)), 0.2, 1.0)
    way = nb.sub(nb.mul(nb.compare('LESS_THAN', r3, 0.5), 2.0), 1.0)
    rot = nb.mul(nb.madd(_stepped(nb, bt, 3.0), g.socket('RingTurn'), r3), nb.mul(way, TAU))
    # (all per cell: the face domain, so the index above is the cell's and the position its middle)
    for nm, v in (('mx_val', nb.clamp(nb.madd(lvl, 0.9, nb.mul(hk, 0.4)), 0.0, 1.5)), ('mx_age', 0.0),
                  ('mx_u', b01), ('mx_kick', hk), ('mx_glow', wall('mxw_lift')), ('mx_hit', hk),
                  ('mx_lvl', nb.mul(lvl, g.socket('BandGlow'))), ('mx_rest', g.socket('Rest')), ('mx_blink', blink),
                  ('mx_kind', kind), ('mx_rot', rot), ('mxb_bt', bt), ('mxb_id', nb.add(ident, 0.0))):
        geo = nb.store(geo, nm, v, domain='FACE')
    nb.next_col()
    # the open middle, the roll (round the tunnel's axis), the surface
    hole = nb.compare('LESS_THAN', rad, nb.mul(g.socket('Hole'), 0.5))
    geo = _keep(nb, geo, nb.out(nb.node('FunctionNodeBooleanMath', props={'operation': 'NOT'},
                                        inputs={0: hole})), 'FACE')
    # (v33: Round - only a disc of the wall; Burst - on every beat a new few cells, most near the rim, shoot out of it
    # and toward the camera, fading as they go: each cell split off on its own, its flight stored on its face)
    rnd_ = g.socket('Round')
    outside = nb.mul(nb.compare('GREATER_THAN', rnd_, 0.0), nb.compare('GREATER_THAN', rad, nb.mul(rnd_, 0.5)))
    geo = _keep(nb, geo, nb.compare('LESS_THAN', outside, 0.5), 'FACE')
    geo = nb.node('GeometryNodeSplitEdges', {'Mesh': geo}).outputs[0]
    bx, _by, bz = nb.sep(nb.position())
    brad = nb.math('SQRT', nb.add(nb.mul(bx, bx), nb.mul(bz, bz)))
    reach = nb.math('MAXIMUM', nb.switch('FLOAT', nb.compare('GREATER_THAN', rnd_, 0.0), half, nb.mul(rnd_, 0.5)), 0.01)
    rim = nb.clamp(nb.div(brad, reach), 0.0, 1.0)
    bts = nb.named('mxb_bt')
    bid = nb.float_to_int(nb.named('mxb_id'))
    bk = nb.math('FLOOR', bts)
    ph = nb.sub(bts, bk)
    pick = nb.compare('LESS_THAN', _rand(nb, 0.0, 1.0, bid, nb.float_to_int(nb.madd(bk, 17.0, 29.0))),
                      nb.mul(g.socket('BurstShare'), nb.madd(rim, 1.6, 0.2)))
    fly = nb.mul(nb.sub(1.0, nb.math('POWER', nb.sub(1.0, ph), 3.0)), nb.mul(pick, g.socket('Burst')))
    dirn = nb.vmath('NORMALIZE', nb.xyz(bx, 0.0, bz))
    vel = nb.vmath('ADD', dirn, nb.xyz(0.0, nb.mul(_rand(nb, 0.4, 1.2, bid, 31), -1.0), 0.0))
    geo = nb.store(geo, 'mxb_off', nb.vmath('SCALE', vel, scale=fly), data_type='FLOAT_VECTOR', domain='FACE')
    geo = nb.store(geo, 'mx_glow', nb.mul(nb.named('mx_glow'), nb.sub(1.0, nb.mul(pick, nb.mul(ph, nb.compare(
        'GREATER_THAN', g.socket('Burst'), 0.0))))), domain='FACE')
    geo = nb.node('GeometryNodeSetPosition', {'Geometry': geo,
                                              'Offset': nb.named('mxb_off', 'FLOAT_VECTOR')}).outputs[0]
    for a_ in ('mxb_off', 'mxb_bt', 'mxb_id'):
        geo = nb.node('GeometryNodeRemoveAttribute', {'Geometry': geo, 'Name': a_}).outputs[0]
    roll = nb.mul(nb.mul(_smooth(nb, C, 'ch_bar'), g.socket('Roll')), TAU)
    geo = nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Position': _rot_y(nb, nb.position(), roll)}).outputs[0]
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_defaults(g)
    t['mx_version'] = V30_VERSION
    return t


# ------------------------------------------------------------------------------------ MX CableBundle (Ducky 3D)
def build_cable_bundle():
    t = new_tree('MX CableBundle')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum running down the cables: each cable its band (lows in the middle of the bundle, '
                   'highs at its sides)', 'The hits that send a dash of light down half the glass cables (the '
                   "snare's down the other half)",
                   "The waveform whose peaks are the dashes' light")
    g.panel('Cables')
    g.inp('Cables', 'INT', 64, 1, 2000)
    g.inp('Length', 'FLOAT', 20.0, 0.5, 500.0, subtype='DISTANCE')
    g.inp('Points', 'INT', 220, 4, 4000, description='Points along each cable')
    g.inp('Spread', 'FLOAT', 2.6, 0.0, 100.0, subtype='DISTANCE', description='How wide the bundle is (a sheet of '
          'cables, side by side, that waves like cloth)')
    g.inp('Scatter', 'FLOAT', 0.3, 0.0, 10.0, subtype='DISTANCE', description="How far the cables are nudged out "
          "of line (his larger-scale noise on the line of points they start from)")
    g.inp('Thickness', 'FLOAT', 0.03, 0.0, 1.0, subtype='DISTANCE')
    g.inp('Thin', 'FLOAT', 0.3, 0.0, 1.0, subtype='FACTOR', description='The share of very thin cables')
    g.inp('Glass', 'FLOAT', 0.45, 0.0, 1.0, subtype='FACTOR', key='GlassShare', description='The share of glass '
          'cables, the ones the light runs down (the rest his shiny ribbed rubber)')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.panel('Motion')
    g.inp('Sway', 'FLOAT', 0.7, 0.0, 50.0, subtype='DISTANCE', description='How high the bundle undulates, all the '
          'time (his fake simulation: a moving 4D noise)')
    g.inp('Sway Scale', 'FLOAT', 0.2, 0.001, 50.0, key='SwayScale', description='The noise along the bundle: lower '
          '= longer, slower waves')
    g.inp('Sway Speed', 'FLOAT', 0.12, 0.0, 10.0, key='SwaySpeed', description='How fast the undulation moves')
    g.inp('Bass Swell', 'FLOAT', 0.6, 0.0, 10.0, key='BassSwell', description='How much the bass swells the '
          'undulation')
    g.inp('Kick Wave', 'FLOAT', 0.2, -10.0, 10.0, subtype='DISTANCE', key='KickWave', description='How high every '
          'kick lifts the bundle: a bulge that travels down it with its light')
    g.inp('Bulge Soft', 'FLOAT', 0.0, 0.0, 12.0, key='BulgeSoft', description='Frames the kick\'s bulge is eased over '
          '(v31: a raised cosine round the hit, still peaking on it, so the bundle never kinks at the bulge\'s front; '
          '0: as sharp as the kick)')
    g.panel('Light')
    _light_inputs(g, 14.0, 2.5, 0.02, 'How fast the light runs down the cables (m/s): the light d metres along a '
                  'cable shows its band of d / speed seconds ago')
    g.inp('Speed Spread', 'FLOAT', 0.3, 0.0, 0.9, subtype='FACTOR', key='LSpread', description='Each cable a little '
          'faster or slower, so the dashes a hit sends fan out as they go')
    g.inp('Band Glow', 'FLOAT', 0.1, 0.0, 20.0, key='BandGlow', description='How bright the spectrum running down the '
          'cables is (a faint glow inside the glass between the dashes)')
    g.inp('Curve', 'FLOAT', 2.0, 0.25, 8.0, description='Shapes the levels: higher = only the loud bands light up')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow', description='How much brighter the light is in the '
          'drop')
    g.panel('Look')
    g.inp('Tube Sides', 'INT', 6, 3, 32, key='Sides')
    g.inp('Material', 'MATERIAL', description='The cables (Cable Bundle surface: shiny ribbed rubber, and glass '
          'carrying the light)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    seed = g.socket('Seed')
    N, P, L = g.socket('Cables'), g.socket('Points'), g.socket('Length')
    fps = g.socket('FPS')
    now = nb.div(C.frame, fps)
    nb.next_col()
    # ---- one point a cable: where it lies across the bundle (nudged by a larger noise), its band, kind and speed
    kk = nb.index()
    k01 = nb.div(nb.add(kk, 0.5), nb.math('MAXIMUM', N, 1.0))
    cy0 = nb.mul(nb.sub(k01, 0.5), g.socket('Spread'))
    _f, col = _noise(nb, nb.xyz(0.37, nb.mul(cy0, 1.7), nb.mul(seed, 0.113)), 1.0)
    nx, ny, _nz = nb.sep(col)
    cab = nb.node('GeometryNodePoints', {'Count': N, 'Position': nb.xyz(
        0.0, nb.madd(nb.sub(nx, 0.5), nb.mul(g.socket('Scatter'), 2.0), cy0),
        nb.mul(nb.sub(ny, 0.5), g.socket('Scatter'))), 'Radius': 0.01}).outputs[0]
    ra = _rand(nb, 0.0, 1.0, nb.index(), seed)
    rb = _rand(nb, 0.0, 1.0, nb.index(), nb.add(seed, 5))
    rc = _rand(nb, -1.0, 1.0, nb.index(), nb.add(seed, 11))
    glass = nb.compare('LESS_THAN', rb, g.socket('GlassShare'))
    th = nb.mul(g.socket('Thickness'), nb.switch('FLOAT', nb.compare('LESS_THAN', ra, g.socket('Thin')),
                                                  nb.madd(ra, 0.6, 0.7), 0.3))
    cab = nb.store(nb.store(cab, 'mxc_th', th), 'mxc_glass', glass)
    cab = nb.store(nb.store(cab, 'mxc_band', nb.mul(nb.math('ABSOLUTE', nb.sub(nb.mul(nb.div(nb.add(nb.index(), 0.5),
                                                                                            nb.math('MAXIMUM', N, 1.0)),
                                                                                     2.0), 1.0)),
                                                    nb.sub(g.socket('Bands'), 1.0))),
                   'mxc_ls', nb.mul(g.socket('LSpeed'), nb.madd(rc, g.socket('LSpread'), 1.0)))
    cab = nb.store(nb.store(cab, 'mxc_r', ra), 'mxc_ch', _rand(nb, 0.0, 1.0, nb.index(), nb.add(seed, 17)))
    nb.next_col()
    # ---- the points along every cable: its light (a delay line from the cable's start), the undulation
    i = nb.index()
    ci = nb.float_to_int(nb.math('FLOOR', nb.div(i, P)))
    j = nb.math('FLOORED_MODULO', i, P)

    def cable(name):
        return nb.sample_index(cab, nb.named(name), ci)
    u = nb.div(j, nb.math('MAXIMUM', nb.sub(P, 1.0), 1.0))
    x = nb.mul(nb.sub(u, 0.5), L)
    d = nb.mul(u, L)
    # (v31: the light is born at Light From, in view of the camera - everything before it shows the moment itself -
    # so a hit's dash and bulge appear on the frame of the hit instead of entering the frame later)
    dl = nb.math('MAXIMUM', nb.sub(d, g.socket('From')), 0.0)
    cpos = nb.sample_index(cab, nb.position(), ci, data_type='FLOAT_VECTOR')
    _cx, cy, cz = nb.sep(cpos)
    ft = nb.mul(nb.sub(now, nb.div(dl, nb.math('MAXIMUM', cable('mxc_ls'), 0.01))), fps)
    ftb = nb.mul(nb.sub(now, nb.div(dl, nb.math('MAXIMUM', g.socket('LSpeed'), 0.01))), fps)  # (the bulge: one speed)
    # a dash: a hit's attack - each glass cable carries either the hits you react to or the snare's (its share)
    a_r, a_s = _attacks(nb, C, react, ft)
    a = nb.switch('FLOAT', nb.compare('LESS_THAN', cable('mxc_ch'), 0.5), nb.mul(a_s, g.socket('Snare')), a_r)
    hit = nb.mul(nb.clamp(nb.mul(a, 1.6), 0.0, 1.5), _peak(nb, C, wsrc, nb.div(ft, fps)))
    lvl = _level(nb, g, C, src, ft, cable('mxc_band'))
    drop = _at_t(nb, C, 'ch_drop', ft)
    gl = cable('mxc_glass')
    # the undulation: his 4D noise (always moving), swelled by the bass, a kick bulge riding with the light
    sw = nb.mul(g.socket('Sway'), nb.madd(_bass_avg(nb, C), g.socket('BassSwell'), 1.0))
    ss = g.socket('SwayScale')
    wt = nb.mul(now, g.socket('SwaySpeed'))
    f1, _c1 = _noise(nb, nb.xyz(nb.mul(x, ss), nb.mul(cy, nb.mul(ss, 0.8)), 0.0), 1.0, w=wt, detail=1.0)
    f2, _c2 = _noise(nb, nb.xyz(nb.mul(x, ss), nb.mul(cy, nb.mul(ss, 0.8)), 3.7), 1.0, w=nb.add(wt, 5.3), detail=0.0)
    # (v31: the bulge eased over Bulge Soft frames round the kick - five taps of a raised cosine, weights summing to
    # one: at 0 they all read the same moment, as before)
    bs = nb.mul(g.socket('BulgeSoft'), 0.5)
    kb = None
    for off, w in ((-2.0, 1.0 / 12.0), (-1.0, 0.25), (0.0, 1.0 / 3.0), (1.0, 0.25), (2.0, 1.0 / 12.0)):
        v = nb.mul(_at_t(nb, C, 'ch_kick', nb.madd(bs, off, ftb)), w)
        kb = v if kb is None else nb.add(kb, v)
    bulge = nb.mul(kb, g.socket('KickWave'))
    z = nb.add(nb.add(cz, nb.mul(nb.mul(nb.sub(f1, 0.5), 2.0), sw)), bulge)
    y = nb.add(cy, nb.mul(nb.mul(nb.sub(f2, 0.5), 0.6), sw))
    pts = nb.node('GeometryNodePoints', {'Count': _imul(nb, N, P), 'Position': nb.xyz(x, y, z),
                                         'Radius': 0.01}).outputs[0]
    # (the hit, the level and the light worked out once each and stored: a field is worked out again by every node
    # that reads it)
    pts = nb.store(nb.store(pts, 'mxt_hit', hit), 'mxt_lvl', lvl)
    hit, lvl = nb.named('mxt_hit'), nb.named('mxt_lvl')
    light = nb.mul(nb.add(nb.add(g.socket('Rest'), nb.mul(lvl, g.socket('BandGlow'))),
                          nb.mul(hit, g.socket('HitGlow'))), nb.madd(drop, g.socket('DropGlow'), 1.0))
    pts = nb.store(pts, 'mx_part', gl)
    gl = nb.named('mx_part')
    pts = _store_all(nb, pts, nb.clamp(nb.madd(lvl, 0.8, nb.mul(hit, 0.6)), 0.0, 1.5), 0.0, u, nb.mul(hit, gl))
    pts = nb.store(pts, 'mx_glow', nb.mul(light, gl))
    for nm in ('mxt_hit', 'mxt_lvl'):
        pts = nb.node('GeometryNodeRemoveAttribute', {'Geometry': pts, 'Name': nm}).outputs[0]
    pts = nb.store(nb.store(pts, 'mx_wave', d), 'mx_th', cable('mxc_th'))
    pts = nb.store(pts, 'mx_rr', cable('mxc_r'))
    nb.next_col()
    p2c = nb.node('GeometryNodePointsToCurves', {'Points': pts, 'Curve Group ID': ci, 'Weight': j}).outputs[0]
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': g.socket('Sides'), 'Radius': 1.0})
    tube = nb.node('GeometryNodeCurveToMesh', {'Curve': p2c, 'Profile Curve': prof.outputs['Curve'],
                                                'Scale': nb.named('mx_th'), 'Fill Caps': True}).outputs[0]
    tube = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': tube, 'Shade Smooth': True}).outputs[0]
    tube = nb.node('GeometryNodeRemoveAttribute', {'Geometry': tube, 'Name': 'mx_th'}).outputs[0]
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': tube, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_defaults(g)
    t['mx_version'] = V30_VERSION
    return t


# ------------------------------------------------------------------------------------ MX HoloTerrain (Ducky 3D)
def _wrap(nb, g, C, geo, width):
    """v31: the land curled into a tunnel round the y axis by Wrap (0: flat, as before): across it is round the
    tunnel (its width the round, the valley floor at the bottom), up is in toward the axis; turned along it by the
    Twist and round it by the Roll."""
    x, y, z = nb.sep(nb.position())
    rw = nb.math('MAXIMUM', nb.div(width, TAU), 0.01)
    ang = nb.add(nb.div(x, rw), nb.mul(nb.madd(nb.mul(y, 0.01), g.socket('Twist'),
                                               nb.mul(_smooth(nb, C, 'ch_bar'), g.socket('Roll'))), TAU))
    r = nb.sub(rw, z)
    wrapped = nb.xyz(nb.mul(r, nb.math('SINE', ang)), y, nb.mul(nb.mul(r, nb.math('COSINE', ang)), -1.0))
    pos = nb.mixv(g.socket('Wrap'), nb.position(), wrapped)
    moved = nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Position': pos}).outputs[0]
    return nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'},
                   inputs={'Switch': nb.compare('GREATER_THAN', g.socket('Wrap'), 0.0), 'False': geo,
                           'True': moved}).outputs[0]


def _loop_beat(nb, s, v, cb, tbs, rc, stl):
    """v44: the beat clock at which _beat_corners' flight is s metres round its loop (its inverse, the turn taken as
    even - the Hermite's surge within it a few hundredths of a beat off): for Corners, each row of the land carries
    the moment the camera gets there, so the song stands on the land where it is as you fly round the corner."""
    cbs = nb.math('MAXIMUM', cb, 0.25)
    arc = nb.mul(rc, math.pi / 2.0)
    tb = nb.math('MINIMUM', nb.math('MAXIMUM', tbs, 0.05), nb.mul(cbs, 0.9))
    seg = nb.add(arc, stl)
    s1 = nb.sub(s, stl)
    k = nb.math('FLOOR', nb.div(s1, seg))
    rem = nb.sub(s1, nb.mul(k, seg))
    lb_turn = nb.mul(nb.div(rem, nb.math('MAXIMUM', arc, 0.01)), tb)
    lb_str = nb.add(tb, nb.div(nb.sub(rem, arc), nb.math('MAXIMUM', nb.math('ABSOLUTE', v), 0.01)))
    return nb.madd(k, cbs, nb.switch('FLOAT', nb.compare('LESS_THAN', rem, arc), lb_str, lb_turn))


def _bend(nb, g, geo, on, cam_m, stl):
    """v44: the land bent round Ring Corners' square loop (_corner_bend) when Corners is on; as it was when off."""
    bent = _corner_bend(nb, geo, cam_m, stl, g.socket('CornerR'), 1.0)
    return nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'},
                   inputs={'Switch': on, 'False': geo, 'True': bent}).outputs[0]


def build_holo_terrain():
    t = new_tree('MX HoloTerrain')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The song in the land: the lows in the mountains at the sides, the highs on the valley floor',
                   'The hits that light the contour lines as they come, the front flashing as they land',
                   "The waveform whose peaks are the hits' light")
    g.panel('Land')
    g.inp('Width', 'FLOAT', 64.0, 1.0, 1000.0, subtype='DISTANCE')
    g.inp('Length', 'FLOAT', 130.0, 1.0, 2000.0, subtype='DISTANCE')
    g.inp('Columns', 'INT', 200, 2, 2000, description='Vertices across the land')
    g.inp('Rows', 'INT', 330, 2, 4000, description='Vertices along it')
    g.inp('Near End', 'FLOAT', -16.0, -1000.0, 1000.0, subtype='DISTANCE', key='Near', description='Where the land '
          'starts (behind the camera)')
    g.inp('Relief', 'FLOAT', 5.0, 0.0, 100.0, subtype='DISTANCE', description="The land's own hills")
    g.inp('Hill Scale', 'FLOAT', 0.06, 0.001, 10.0, key='HillScale', description='Lower = broader hills')
    g.inp('Valley', 'FLOAT', 8.0, 0.0, 1000.0, subtype='DISTANCE', description='How wide the low valley the camera '
          'flies along is (the mountains rise beyond it, at full height one valley-width out)')
    g.inp('Song Height', 'FLOAT', 5.0, 0.0, 100.0, subtype='DISTANCE', key='SongH', description='How high the music '
          'raises the ridges')
    g.inp('Floor', 'FLOAT', -3.0, -100.0, 0.0, subtype='DISTANCE', description='The dotted grid floor under the land '
          '(0: none)')
    g.inp('Wrap', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='v31: 1 curls the land into a tunnel round '
          'you, its width the tunnel\'s round (the valley floor at the bottom, the mountains closing over the top, '
          'every ridge reaching in toward you); the dotted floor becomes the tunnel behind it')
    g.inp('Twist (turns per 100 m)', 'FLOAT', 0.0, -20.0, 20.0, key='Twist', description='v31: the tunnel turned '
          'round as it goes, so the land spirals past (Wrap)')
    g.inp('Roll (turns per bar)', 'FLOAT', 0.0, -4.0, 4.0, key='Roll', description='v31: the whole tunnel turning '
          'round you on the bar (Wrap)')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.panel('Corners')
    g.inp('Corners', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='v44 (round 16 on Maki-e Canyon: "can we '
          'make a version like this that has turns?"): 1: the land runs round a square loop, turning a sharp 90 '
          'degrees on the beat (Ring Corners\' corners) - the canyon ahead swinging round as you fly into the turn')
    g.inp('Corner Every (beats)', 'FLOAT', 8.0, 0.25, 64.0, key='CornerBeats', description='v44: a straight and its '
          'corner take this many beats, every turn starting on the beat (8: one every two bars)')
    g.inp('Turn Beats', 'FLOAT', 2.0, 0.05, 16.0, key='TurnBeats', description='v44: the beats a turn takes: short = '
          'a whip round the corner')
    g.inp('Corner Radius', 'FLOAT', 24.0, 1.0, 500.0, subtype='DISTANCE', key='CornerR', description='v44: how tight '
          'the corners are (at least half the land\'s width, or its inside edge folds over in the turn)')
    g.panel('Stems')
    g.inp('Stems', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='v44 (Stem Ranges): 1: the land split into '
          'four ranges side by side, one stem each (drums, bass, vocals, other from left to right), each rising with '
          'its own stem\'s spectrum along its ridge (the lows on the crest) - you fly down the valley between bass and '
          'vocals')
    g.panel('Light')
    g.inp('Speed (m/s)', 'FLOAT', 6.0, 0.1, 500.0, key='LSpeed', description='How fast you fly over the land: each '
          'stretch of it is a moment of the song, the one d metres ahead playing d / speed seconds from now')
    g.inp('Front', 'FLOAT', -3.0, -1000.0, 1000.0, subtype='DISTANCE', key='From', description='Where the moment '
          'playing now is under you (the land flashes there on the hits)')
    g.inp('Hit Glow', 'FLOAT', 1.2, 0.0, 50.0, key='HitGlow', description='How bright the hits light the contour '
          'lines as they come')
    g.inp('Snare Hits', 'FLOAT', 0.7, 0.0, 4.0, key='Snare', description='How much the snare lights them too (the '
          'hits you react to at 1)')
    g.inp('Now Glow', 'FLOAT', 3.0, 0.0, 50.0, key='NowGlow', description='How bright the front flashes as a hit '
          'lands')
    g.inp('Rest', 'FLOAT', 0.45, 0.0, 10.0, description='The glow of the lines between the hits')
    g.inp('Beat Pulse', 'FLOAT', 0.0, 0.0, 50.0, key='Pulse', description='v31: how much every contour line in sight '
          'brightens on the hit as it plays (all at once, on the beat - the ridges still bring the hits to come)')
    g.inp('Kick Lift', 'FLOAT', 0.0, -20.0, 20.0, subtype='DISTANCE', key='KickLift', description='v31: how far the '
          'whole land jumps up on the hit as it plays (wrapped: the tunnel closes in on it)')
    g.inp('Band Glow', 'FLOAT', 0.8, 0.0, 20.0, key='BandGlow', description='How much brighter the loud ridges are')
    g.inp('Curve', 'FLOAT', 1.6, 0.25, 8.0, description='Shapes the levels: higher = only the loud bands rise')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.inp('Fade (m)', 'FLOAT', 45.0, 0.5, 1000.0, subtype='DISTANCE', key='Fade', description='How quickly the far '
          'land fades into the dark')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The land (Isolines surface: contour lines only, hilltops glowing, a '
          'dotted grid floor)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    fps = g.socket('FPS')
    now = nb.div(C.frame, fps)
    speed = nb.math('MAXIMUM', g.socket('LSpeed'), 0.01)
    flown0 = nb.mul(now, speed)                                     # (metres flown: the land under you moves on)
    # (v44: with Corners, metres flown round the square loop - its turns on the beat, Ring Corners' _beat_corners)
    corners_on = nb.compare('GREATER_THAN', g.socket('Corners'), 0.5)
    fpb = _fpb(nb, C)
    vbeat = nb.mul(speed, nb.div(fpb, nb.math('MAXIMUM', fps, 1.0)))   # (metres a beat)
    bclk = _smooth(nb, C, 'ch_beat')
    cam_m, stl = _beat_corners(nb, bclk, vbeat, g.socket('CornerBeats'), g.socket('TurnBeats'), g.socket('CornerR'))
    flown = nb.switch('FLOAT', corners_on, flown0, cam_m)
    Wd, Ln = g.socket('Width'), g.socket('Length')
    nb.next_col()
    # ---- one point a row of the land: its moment (ahead = still to come) and that moment's hits, drop and light
    Rn, Ln_ = g.socket('Rows'), Ln
    dy = nb.div(Ln_, nb.math('MAXIMUM', nb.sub(Rn, 1.0), 1.0))
    rpos = nb.xyz(0.0, nb.madd(nb.index(), dy, g.socket('Near')), 0.0)
    rows = nb.node('GeometryNodePoints', {'Count': Rn, 'Position': rpos, 'Radius': 0.01}).outputs[0]
    _rx, ry, _rz = nb.sep(nb.position())
    rt = nb.add(now, nb.div(nb.sub(ry, g.socket('From')), speed))  # (the moment the row's stretch of land carries)
    # (v44: with Corners, the moment the flight reaches it round the loop - on the straights the same, round a corner
    # the song as packed as the flight is fast through it - so the land keeps its song as you take the turn)
    b_row = _loop_beat(nb, nb.add(cam_m, nb.sub(ry, g.socket('From'))), vbeat, g.socket('CornerBeats'),
                       g.socket('TurnBeats'), g.socket('CornerR'), stl)
    rt = nb.switch('FLOAT', corners_on, rt, nb.add(now, nb.div(nb.mul(nb.sub(b_row, bclk), fpb),
                                                               nb.math('MAXIMUM', fps, 1.0))))
    rows = nb.store(rows, 'mxr_ft', nb.mul(rt, fps))
    rftn = nb.named('mxr_ft')
    rows = nb.store(rows, 'mxr_hit', nb.mul(_hits(nb, g, C, react, rftn), _peak(nb, C, wsrc, nb.div(rftn, fps))))
    near = nb.math('MAXIMUM', nb.sub(ry, g.socket('Near')), 0.0)
    fade = nb.math('EXPONENT', nb.div(nb.mul(near, -1.0), g.socket('Fade')))
    fade = nb.mul(fade, _smoothstep(nb, nb.sub(nb.add(g.socket('Near'), Ln_), ry), 0.0, nb.mul(Ln_, 0.15)))
    rows = nb.store(rows, 'mxr_lift', nb.mul(fade, nb.madd(_at_t(nb, C, 'ch_drop', rftn), g.socket('DropGlow'), 1.0)))
    rows = nb.store(rows, 'mxr_now', nb.math('EXPONENT', nb.mul(nb.math('ABSOLUTE', nb.sub(ry, g.socket('From'))),
                                                                -0.6)))
    hnow = _hits(nb, g, C, react, C.frame)                          # (v31: the hit as it plays, everywhere at once)
    nb.next_col()
    # ---- the land: a grid along +y from the near end, each vertex its row's moment, its band by how far out it is
    land = nb.node('GeometryNodeMeshGrid', {'Size X': Wd, 'Size Y': Ln, 'Vertices X': g.socket('Columns'),
                                            'Vertices Y': Rn}).outputs[0]
    land = nb.node('GeometryNodeTransform', {'Geometry': land,
                                             'Translation': nb.xyz(0.0, nb.madd(Ln, 0.5, g.socket('Near')), 0.0)}
                   ).outputs[0]
    x, y, _z = nb.sep(nb.position())
    ri = nb.float_to_int(nb.div(nb.sub(y, g.socket('Near')), dy), 'ROUND')

    def row(name):
        return nb.sample_index(rows, nb.named(name), ri)
    ax = nb.math('ABSOLUTE', x)
    yl = nb.add(y, flown)                                           # (where on the land: it flies toward you)
    side = _smoothstep(nb, ax, nb.mul(g.socket('Valley'), 0.5), nb.mul(g.socket('Valley'), 1.5))
    band = nb.mul(nb.sub(1.0, nb.clamp(nb.div(ax, nb.math('MAXIMUM', nb.mul(Wd, 0.5), 0.01)), 0.0, 1.0)),
                  nb.sub(g.socket('Bands'), 1.0))
    # (three neighbouring bands averaged: the ridges run smooth across the land, not a band per column; worked out
    # once and stored - a field is worked out again by every node that reads it)
    ft = row('mxr_ft')
    sp3 = None
    for db in (-1.5, 0.0, 1.5):
        v = nb.math('MAXIMUM', _spec_t(nb, C, src, ft, nb.add(band, db)), 0.0)
        sp3 = v if sp3 is None else nb.add(sp3, v)
    lvl_mix = nb.math('MINIMUM', nb.math('POWER', nb.div(sp3, 3.0), g.socket('Curve')), 1.3)
    # (v44: Stems - four ranges across the land, drums, bass, vocals, other: each its own stem's spectrum, the lows on
    # its crest and the highs down at its feet, so the valleys between the ranges are quiet and you fly down the one
    # between bass and vocals)
    stems_on = nb.compare('GREATER_THAN', g.socket('Stems'), 0.5)
    qw = nb.math('MAXIMUM', nb.mul(Wd, 0.25), 0.01)
    qx = nb.div(nb.add(x, nb.mul(Wd, 0.5)), qw)
    sk = nb.clamp(nb.math('FLOOR', qx), 0.0, 3.0)
    su = nb.clamp(nb.sub(qx, sk), 0.0, 1.0)
    sband = nb.mul(nb.mul(nb.math('ABSOLUTE', nb.sub(su, 0.5)), 2.0), nb.sub(g.socket('Bands'), 1.0))
    lvl_st = None
    for k_, name in enumerate(('spec_drums', 'spec_bass', 'spec_vocals', 'spec_other')):
        s3 = None
        for db in (-1.5, 0.0, 1.5):
            v = nb.math('MAXIMUM', _spec_t(nb, C, name, ft, nb.add(sband, db)), 0.0)
            s3 = v if s3 is None else nb.add(s3, v)
        lk = nb.mul(nb.math('MINIMUM', nb.math('POWER', nb.div(s3, 3.0), g.socket('Curve')), 1.3),
                    nb.compare('EQUAL', sk, float(k_)))
        lvl_st = lk if lvl_st is None else nb.add(lvl_st, lk)
    land = nb.store(land, 'mxt_lvl', nb.switch('FLOAT', stems_on, lvl_mix, lvl_st))
    land = nb.store(land, 'mx_kick', row('mxr_hit'))
    lvl, hit = nb.named('mxt_lvl'), nb.named('mx_kick')
    hs = g.socket('HillScale')
    f1, _c = _noise(nb, nb.xyz(nb.mul(x, hs), nb.mul(yl, hs), nb.mul(g.socket('Seed'), 0.37)), 1.0, detail=1.5,
                    rough=0.5)
    hills = nb.mul(nb.mul(nb.math('MAXIMUM', nb.sub(f1, 0.3), 0.0), 2.0), g.socket('Relief'))
    shape = nb.madd(side, 0.8, 0.2)                                 # (the valley floor: ripples; beyond: mountains)
    land = nb.store(land, 'mx_h', nb.madd(hnow, g.socket('KickLift'), nb.mul(nb.add(hills, nb.mul(
        lvl, g.socket('SongH'))), shape)))
    h = nb.named('mx_h')
    edge = _smoothstep(nb, nb.sub(nb.mul(Wd, 0.5), ax), 0.0, nb.mul(Wd, 0.12))
    light = nb.add(nb.add(g.socket('Rest'), nb.mul(lvl, g.socket('BandGlow'))),
                   nb.mul(hit, nb.madd(row('mxr_now'), g.socket('NowGlow'), g.socket('HitGlow'))))
    light = nb.madd(hnow, g.socket('Pulse'), light)
    top = nb.math('MAXIMUM', nb.add(g.socket('Relief'), g.socket('SongH')), 0.01)
    land = nb.store(land, 'mx_glow', nb.mul(nb.mul(light, row('mxr_lift')), edge))
    land = nb.store(land, 'mx_val', nb.clamp(nb.madd(lvl, 0.7, nb.mul(hit, 0.5)), 0.0, 1.5))
    u_mix = nb.div(band, nb.math('MAXIMUM', nb.sub(g.socket('Bands'), 1.0), 1.0))
    land = nb.store(nb.store(land, 'mx_age', 0.0), 'mx_u', nb.switch('FLOAT', stems_on, u_mix,
                                                                      nb.div(nb.add(sk, 0.5), 4.0)))
    land = nb.store(land, 'mx_stem', nb.switch('FLOAT', stems_on, -1.0, sk))      # (v44: which range, -1: none)
    land = nb.store(nb.store(land, 'mx_hill', nb.clamp(nb.div(h, top), 0.0, 1.0)), 'mx_ph', nb.mul(now, 0.8))
    land = nb.store(land, 'mx_part', 0.0)
    land = nb.node('GeometryNodeSetPosition', {'Geometry': land, 'Offset': nb.xyz(0.0, 0.0, h)}).outputs[0]
    land = nb.node('GeometryNodeRemoveAttribute', {'Geometry': land, 'Name': 'mxt_lvl'}).outputs[0]
    # (its slope, from the normal of the land as it now stands: the surface keeps every contour line the same width
    # on the ground, so the gentle stretches don't fill up with light)
    nx, ny, nz = nb.sep(nb.node('GeometryNodeInputNormal').outputs[0])
    land = nb.store(land, 'mx_slope', nb.div(nb.math('SQRT', nb.add(nb.mul(nx, nx), nb.mul(ny, ny))),
                                             nb.math('MAXIMUM', nb.math('ABSOLUTE', nz), 0.05)))
    land = _bend(nb, g, land, corners_on, cam_m, stl)
    land = _wrap(nb, g, C, land, Wd)
    nb.next_col()
    # ---- the floor under it: a dotted grid that flies with the land (his parallax), dim, faded like the land
    fcols = nb.float_to_int(nb.math('MAXIMUM', nb.div(g.socket('Columns'), 6.0), 2.0))    # (v31: enough to curl)
    frows = nb.float_to_int(nb.math('MAXIMUM', nb.div(Rn, 6.0), 2.0))
    floor = nb.node('GeometryNodeMeshGrid', {'Size X': Wd, 'Size Y': Ln, 'Vertices X': fcols,
                                             'Vertices Y': frows}).outputs[0]
    floor = nb.node('GeometryNodeTransform', {'Geometry': floor, 'Translation': nb.xyz(
        0.0, nb.madd(Ln, 0.5, g.socket('Near')), g.socket('Floor'))}).outputs[0]
    fx, fy, _fz = nb.sep(nb.position())
    floor = nb.store(floor, 'mx_uv', nb.xyz(fx, nb.add(fy, flown), 0.0), data_type='FLOAT_VECTOR')
    floor = _store_all(nb, floor, 0.0, 0.0, 0.0, 0.0)
    floor = nb.store(nb.store(floor, 'mx_glow', nb.madd(_at_t(nb, C, 'ch_drop', C.frame), g.socket('DropGlow'), 1.0)),
                     'mx_part', 1.0)
    floor = nb.store(nb.store(floor, 'mx_h', g.socket('Floor')), 'mx_slope', 0.0)
    floor = _bend(nb, g, floor, corners_on, cam_m, stl)
    floor = _wrap(nb, g, C, floor, Wd)
    has_floor = nb.compare('LESS_THAN', g.socket('Floor'), -0.001)
    floor = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'},
                    inputs={'Switch': has_floor, 'True': floor}).outputs[0]
    geo = _join(nb, land, floor)
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_defaults(g)
    t['mx_version'] = V30_CHANGED.get('MX HoloTerrain', V30_VERSION)
    return t


BUILDERS = {'MX HudTunnel': build_hud_tunnel, 'MX CableBundle': build_cable_bundle,
            'MX HoloTerrain': build_holo_terrain}
for _n, _b in BUILDERS.items():
    _b.version = V30_CHANGED.get(_n, V30_VERSION)
