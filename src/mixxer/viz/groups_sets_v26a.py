"""v26: geometry-node set pieces for the tunnels in envs_v26a.py. They read the song's baked data like the visualizers
(plays, scrubs and renders exactly, nothing running at render time).

Every tunnel flies toward the camera on the song's beat clock: travel = Speed (tiles per beat) x an eased step a beat
(floor(b) + 1 - (1 - fract(b))^Ease: a surge on the beat, then a hold), its tiles at y = Near End + (k - fract(travel))
x the tile length, so a tile takes the next one's place on each whole tile (instance `id` = the tile's own number:
motion blur follows it across the wrap). The clocks are read between frames, so motion blur sees the flight.

  MX Env Twist Frames  Ducky 3D's twist frames: one bevelled triangle frame (the object's mesh) repeated down the
                       corridor, each turned about the axis by its distance from the stage / the spacing x the twist,
                       so the corridor's shape stays put and the frames flow through it; the twist winds on the bass
                       and turns the other way every two bars, eased
  MX Env Throat        Ducky 3D's cable throat: the traced cables of one tile (the object's mesh: chains with S, R and
                       G) swept into tubes (Catmull-Rom, a gauge each, fatter on the bass), the tile repeated along
                       the axis and flowing toward the camera
  MX Env Hex Sun       Neb Motion's hex sun tunnel (Eduard_ov's borrow): a twisted chrome hexagon tube and a cage of
                       laser struts inside it turned 30 degrees, its rings flying at you a ring a beat and surging on
                       the drop; the twist runs a full turn and back (his mirror), the struts' twist winds on the bass
  MX Env Tri Beam      Neb Motion's tri beam tunnel (Eduard_ov's borrow): a triangle corridor of tiles flowing at the
                       camera and a laser zig-zagging wall to wall, cut off just ahead of the camera: it lunges
                       further into the corridor on the kick
"""
import math

from .groups import Ctx, data_inputs
from .nodes import NB, Iface, new_tree

V26A_VERSION = 1
THROAT_VERSION = 2       # v28: the waveform runs down the glowing cables as light


# ------------------------------------------------------------------------------------ shared pieces
def _chan_smooth(nb, C, name):
    """A channel between frames: the baked frames on either side mixed by the fraction (AUDIO_CTRL's keys are
    linear too, so drivers on the same clock agree)."""
    f = C.frame
    f0 = nb.math('FLOOR', f)
    return nb.mixf(nb.sub(f, f0), C.chan_at(name, f0), C.chan_at(name, nb.add(f0, 1.0)))


def _stepped(nb, x, k):
    """floor(x) + 1 - (1 - fract(x))^k: a surge on each whole number, then a hold (effects._FX.stepped)."""
    n = nb.math('FLOOR', x)
    return nb.add(n, nb.sub(1.0, nb.math('POWER', nb.math('MAXIMUM', nb.sub(1.0, nb.sub(x, n)), 0.0), k)))


def _flight_inputs(g, speed, desc):
    g.panel('Flight')
    g.inp('Speed (tiles per beat)', 'FLOAT', speed, -8.0, 8.0, key='Speed', description=desc)
    g.inp('Ease', 'FLOAT', 3.0, 1.0, 8.0, description='1: an even glide; higher: a surge on each beat, then a hold')


def _travel(nb, g, C):
    beat = _chan_smooth(nb, C, 'ch_beat')
    return nb.mul(_stepped(nb, beat, g.socket('Ease')), g.socket('Speed'))


def _slots(nb, count, start, length, travel, z, centre=0.0):
    """count points down the axis, k at y = start + (k + centre - fract(travel)) * length, z; each stores the id of
    the tile it carries (floor(travel) + k). -> (points, floor(travel), fract(travel))"""
    fl = nb.math('FLOOR', travel)
    fr = nb.sub(travel, fl)
    k = nb.index()
    y = nb.madd(nb.sub(nb.add(k, centre), fr), length, start)
    pts = nb.node('GeometryNodePoints', {'Count': count, 'Position': nb.xyz(0.0, y, z), 'Radius': 0.01})
    pts = nb.store(pts.outputs[0], 'id', nb.add(k, fl), data_type='INT')
    return pts, fl, fr


def _set_mats(nb, geo, mats):
    """Material i on the faces whose material index is i."""
    for i, m in enumerate(mats):
        sel = nb.compare('EQUAL', nb.node('GeometryNodeInputMaterialIndex').outputs[0], i, data_type='INT')
        geo = nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Selection': sel, 'Material': m}).outputs[0]
    return geo


def _ring_grid(nb, sides, rows):
    """A grid to bend round the axis: sides + 1 columns (the last one welded back onto the first) and `rows` rows (a
    number or a socket). -> (mesh, column i, row j): i and j read from the grid's own positions (unit apart), so its
    point order doesn't matter."""
    span = rows - 1 if isinstance(rows, (int, float)) else nb.sub(rows, 1.0)
    grid = nb.node('GeometryNodeMeshGrid', {'Size X': float(sides), 'Size Y': span, 'Vertices X': sides + 1,
                                            'Vertices Y': rows})
    px, py, _ = nb.sep(nb.position())
    i = nb.math('ROUND', nb.add(px, sides * 0.5))
    j = nb.math('ROUND', nb.madd(span, 0.5, py) if not isinstance(span, (int, float)) else nb.add(py, span * 0.5))
    return grid.outputs['Mesh'], i, j


def _weld(nb, geo):
    return nb.node('GeometryNodeMergeByDistance', {'Geometry': geo, 'Distance': 0.001}).outputs[0]


def _around(nb, r, a, y, z):
    """(r cos a, y, z + r sin a): a point round the tunnel's axis."""
    return nb.xyz(nb.mul(r, nb.math('COSINE', a)), y, nb.madd(r, nb.math('SINE', a), z))


# ------------------------------------------------------------------------------------ MX Env Twist Frames (Ducky 3D)
def build_twist_frames():
    t = new_tree('MX Env Twist Frames')
    nb, g = NB(t), Iface(t)
    g.inp('Geometry', 'GEOMETRY')
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Corridor')
    g.inp('Frames', 'INT', 20, 1, 400, description='How many frames line the corridor')
    g.inp('Spacing', 'FLOAT', 6.0, 0.1, 100.0, subtype='DISTANCE', description='From one frame to the next')
    g.inp('Near End', 'FLOAT', -24.0, -1000.0, 1000.0, subtype='DISTANCE', key='Near',
          description='Where the nearest frame is (behind the camera)')
    g.inp('Axis Height', 'FLOAT', 1.4, -100.0, 100.0, subtype='DISTANCE', key='Axis')
    g.panel('Twist')
    g.inp('Twist', 'FLOAT', 2.5, -45.0, 45.0, description='Degrees each frame is turned more than the one before it')
    g.inp('Twist by Bass', 'FLOAT', 5.0, -45.0, 45.0, key='Depth',
          description='Degrees more per frame on the bass: the wobble makes the corridor writhe')
    g.inp('Flip Every (bars)', 'FLOAT', 2.0, 0.0, 64.0, key='Flip',
          description='The winding turns the other way every so many bars, eased (0: never)')
    _flight_inputs(g, 1.0, 'Frames the corridor flies past each beat')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The frames (gunmetal)')
    g.inp('Panel Material', 'MATERIAL', key='Panel', description='The long light panels on the walls')
    g.inp('Window Material', 'MATERIAL', key='Window', description='The window rows and the rims')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    travel = _travel(nb, g, C)
    bar = _chan_smooth(nb, C, 'ch_bar')
    bass = _chan_smooth(nb, C, 'ch_bass')
    nb.next_col()
    # which way it winds: +1 for two bars, -1 for two, swinging over on the downbeat (eased)
    fl = g.socket('Flip')
    sw = nb.math('SINE', nb.div(nb.mul(bar, math.pi), nb.math('MAXIMUM', fl, 0.001)))
    way = nb.map_range(sw, -0.4, 0.4, -1.0, 1.0, interp='SMOOTHSTEP')
    way = nb.switch('FLOAT', nb.compare('GREATER_THAN', fl, 0.0), 1.0, way)
    twist = nb.mul(nb.mul(way, nb.madd(g.socket('Depth'), bass, g.socket('Twist'))), math.pi / 180.0)
    nb.next_col()
    sp = g.socket('Spacing')
    pts, _fl, _fr = _slots(nb, g.socket('Frames'), g.socket('Near'), sp, travel, g.socket('Axis'))
    _, py, _ = nb.sep(nb.position())
    ang = nb.mul(nb.div(py, sp), twist)                # the corridor's shape is fixed: the turn follows the place
    rot = nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(0.0, ang, 0.0)}).outputs[0]
    nb.next_col()
    frame = _set_mats(nb, g.socket('Geometry'), (g.socket('Material'), g.socket('Panel'), g.socket('Window')))
    iop = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': frame, 'Rotation': rot})
    nb.link(iop.outputs[0], g.out_socket('Geometry'))
    t['mx_version'] = V26A_VERSION
    return t


# ------------------------------------------------------------------------------------ MX Env Throat (Ducky 3D)
def build_throat():
    """v28: the cables whose random R is under Lit are taken out of the shared tile and laid in place, and the
    waveform runs down them as light: a point d metres past the lens shows the waveform's peak (|w| over 16 ms) of
    the moment d / Jolt Speed seconds ago, so every hit is a jolt of light racing into the depth (stored as
    'mx_jolt', with 'mx_lit' = 1 on them for the shader). The other cables stay one instanced tile."""
    from .groups import WAVE_SOURCES, _menu_default
    t = new_tree('MX Env Throat')
    nb, g = NB(t), Iface(t)
    g.inp('Geometry', 'GEOMETRY')
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Cables')
    g.inp('Thickness', 'FLOAT', 0.11, 0.0, 5.0, subtype='DISTANCE', description="A cable's radius (times its gauge)")
    g.inp('Bass Swell', 'FLOAT', 0.4, 0.0, 4.0, key='Swell', description='How much fatter the cables get on the bass')
    g.inp('Sides', 'INT', 6, 3, 32, description='Sides round each cable')
    g.inp('Smoothness', 'INT', 1, 1, 12, description='Points per traced segment (Catmull-Rom through the traced '
          'points: 1 is cheapest, 2 twice the cost)')
    g.panel('Jolts')
    g.inp('Lit', 'FLOAT', 0.09, 0.0, 1.0, description='Share of the cables that glow and carry the waveform')
    g.inp('Waveform', 'MENU', key='WSource', description='The waveform that runs down the glowing cables')
    g.inp('Jolt Speed', 'FLOAT', 140.0, 1.0, 5000.0, key='JoltSpeed',
          description='How fast the waveform runs down the cables into the depth (m/s): the throat shows the last '
          'depth / speed seconds of it')
    g.inp('Jolt Gain', 'FLOAT', 3.0, 0.0, 50.0, key='JoltGain', description="The light of the waveform's peaks")
    g.inp('Snare Jolts', 'FLOAT', 0.7, 0.0, 4.0, key='SnareJolt',
          description='How much the snare launches jolts too (the kick launches them at 1)')
    g.inp('Jolts From', 'FLOAT', 0.0, -1000.0, 1000.0, subtype='DISTANCE', key='LensY',
          description='Where the jolts are born (along the throat, the stage by default): the light d metres past it '
          'is d / speed seconds old, everything nearer shows the moment itself')
    g.panel('Tiles')
    g.inp('Tile Length', 'FLOAT', 54.4, 0.1, 1000.0, subtype='DISTANCE', key='Tile',
          description='The cables repeat every tile (set with the paths)')
    g.inp('Tiles Behind', 'INT', 1, 0, 16, key='Behind', description='Tiles behind the stage')
    g.inp('Tiles Ahead', 'INT', 3, 1, 32, key='Ahead', description='Tiles ahead of the stage')
    g.inp('Axis Height', 'FLOAT', 0.3, -100.0, 100.0, subtype='DISTANCE', key='Axis')
    _flight_inputs(g, 0.125, 'Tiles the throat flies each beat')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The cables (reads mx_lit and mx_jolt: the glowing ones and their light)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    travel = _travel(nb, g, C)
    bass = _chan_smooth(nb, C, 'ch_bass')
    wsrc = nb.menu_switch(g.socket('WSource'), WAVE_SOURCES)
    nb.next_col()
    lit = nb.compare('LESS_THAN', nb.named('R'), g.socket('Lit'))
    sep = nb.node('GeometryNodeSeparateGeometry', {'Geometry': g.socket('Geometry'), 'Selection': lit},
                  props={'domain': 'POINT'})

    def sweep(paths):
        # his sweep: Mesh to Curve > Catmull-Rom (through every traced point: cut paths still meet) > Curve to Mesh
        mc = nb.node('GeometryNodeMeshToCurve', {'Mesh': paths})
        st = nb.node('GeometryNodeCurveSplineType', props={'spline_type': 'CATMULL_ROM'},
                     inputs={'Curve': mc.outputs[0]})
        sr = nb.node('GeometryNodeSetSplineResolution', {'Curve': st.outputs[0], 'Resolution': g.socket('Smoothness')})
        prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': g.socket('Sides'),
                                                             'Radius': g.socket('Thickness')})
        scale = nb.mul(nb.named('G'), nb.madd(g.socket('Swell'), bass, 1.0))
        c2m = nb.node('GeometryNodeCurveToMesh', {'Curve': sr.outputs[0], 'Profile Curve': prof.outputs['Curve'],
                                                   'Scale': scale, 'Fill Caps': True})
        sm = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': c2m.outputs[0], 'Shade Smooth': True})
        return nb.node('GeometryNodeSetMaterial', {'Geometry': sm.outputs[0],
                                                   'Material': g.socket('Material')}).outputs[0]

    nb.next_col()
    n = nb.add(nb.add(g.socket('Behind'), g.socket('Ahead')), 1.0)
    start = nb.mul(nb.mul(g.socket('Behind'), -1.0), g.socket('Tile'))
    pts, _fl, _fr = _slots(nb, nb.float_to_int(n), start, g.socket('Tile'), travel, g.socket('Axis'))
    dark = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': sweep(sep.outputs['Inverted'])})
    nb.next_col()
    # the glowing cables laid in place, each point reading the waveform of the moment its depth stands for
    lp = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': sep.outputs['Selection']})
    lp = nb.node('GeometryNodeRealizeInstances', {'Geometry': lp.outputs[0]}).outputs[0]
    _px, py, _pz = nb.sep(nb.position())
    d = nb.math('MAXIMUM', nb.sub(py, g.socket('LensY')), 0.0)
    tt = nb.sub(nb.div(C.frame, g.socket('FPS')), nb.div(d, g.socket('JoltSpeed')))
    peak = None
    for dt in (-0.008, -0.004, 0.0, 0.004, 0.008):           # the peak over 16 ms: the waveform's envelope
        w = nb.math('ABSOLUTE', C.wave_at(wsrc, nb.add(tt, dt)))
        peak = w if peak is None else nb.math('MAXIMUM', peak, w)
    # the jolts: the hits of that moment (kick, snare) launch them; the waveform's own peaks are the light inside
    ft = nb.mul(tt, g.socket('FPS'))
    f0 = nb.math('FLOOR', ft)

    def chan_t(name):
        return nb.mixf(nb.sub(ft, f0), C.chan_at(name, f0), C.chan_at(name, nb.add(f0, 1.0)))
    hit = nb.clamp(nb.add(chan_t('ch_kick'), nb.mul(chan_t('ch_snare'), g.socket('SnareJolt'))), 0.0, 1.5)
    each = nb.madd(nb.math('FRACT', nb.mul(nb.named('R'), 13.7)), 0.5, 0.75)   # each cable a little its own
    lp = nb.store(lp, 'mx_jolt', nb.mul(nb.mul(nb.mul(peak, hit), g.socket('JoltGain')), each))
    lp = nb.store(lp, 'mx_lit', 1.0)
    nb.next_col()
    out = nb.node('GeometryNodeJoinGeometry')
    nb.link(dark.outputs[0], out.inputs[0])
    nb.link(sweep(lp), out.inputs[0])
    nb.link(out.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'WSource', 'Mix')
    t['mx_version'] = THROAT_VERSION
    return t


# ------------------------------------------------------------------------------------ MX Env Hex Sun (Eduard_ov / Neb)
def build_hex_sun():
    t = new_tree('MX Env Hex Sun')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Tunnel')
    g.inp('Radius', 'FLOAT', 5.5, 0.1, 100.0, subtype='DISTANCE',
          description='From the axis to a corner of the hexagon')
    g.inp('Rings', 'INT', 9, 2, 200, description='Rings of the tube (a tile apart)')
    g.inp('Ring Spacing', 'FLOAT', 25.0, 0.1, 1000.0, subtype='DISTANCE', key='Spacing',
          description='From one ring to the next: a tile')
    g.inp('Near End', 'FLOAT', -36.0, -1000.0, 1000.0, subtype='DISTANCE', key='Near',
          description='Where the nearest ring is (behind the camera)')
    g.inp('Axis Height', 'FLOAT', 0.3, -100.0, 100.0, subtype='DISTANCE', key='Axis')
    g.inp('Twist Length', 'FLOAT', 176.0, 1.0, 10000.0, subtype='DISTANCE', key='TwLen',
          description='The chrome turns a full turn over this length, then back (his mirrored twist)')
    g.panel('Lasers')
    g.inp('Laser Radius', 'FLOAT', 0.85, 0.0, 2.0, subtype='FACTOR', key='LRad',
          description='The laser cage, a share of the radius')
    g.inp('Laser Turn', 'FLOAT', 30.0, -180.0, 180.0, key='LTurn', description='The cage turned against the tube (deg)')
    g.inp('Strut Width', 'FLOAT', 0.06, 0.0, 2.0, subtype='DISTANCE', key='Width')
    g.inp('Laser Twist', 'FLOAT', 180.0, -3600.0, 3600.0, key='LTwist',
          description="The cage's twist over the twist length at rest (deg)")
    g.inp('Twist by Bass', 'FLOAT', 360.0, -3600.0, 3600.0, key='Depth',
          description='More twist on the bass (averaged over half a second, deg): the struts wind with the wobble')
    _flight_inputs(g, 1.0, 'Rings the tunnel flies past each beat')
    g.inp('Drop Surge', 'FLOAT', 0.37, -8.0, 8.0, key='Surge',
          description="Rings it jumps ahead on the drop's downbeat")
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The tube (dark chrome)')
    g.inp('Laser Material', 'MATERIAL', key='Laser', description='The laser struts')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    drop = _chan_smooth(nb, C, 'ch_drop')
    travel = nb.madd(drop, g.socket('Surge'), _travel(nb, g, C))
    # the bass averaged over half a second (four frames an eighth of a second apart): the cage winds, never jitters
    step = nb.div(g.socket('FPS'), 8.0)
    bass = None
    for q in range(4):
        b = C.chan_at('ch_bass', nb.sub(C.frame, nb.mul(step, float(q))))
        bass = b if bass is None else nb.add(bass, b)
    bass = nb.mul(bass, 0.25)
    nb.next_col()
    sp, rows = g.socket('Spacing'), g.socket('Rings')
    fl = nb.math('FLOOR', travel)
    fr = nb.sub(travel, fl)
    tau = 2 * math.pi

    def tube(r, turn, twist):
        """The hexagon tube: ring j at y = near + (j - fract) x spacing, its place in the tunnel s = near + (j +
        floor) x spacing (the ring keeps it while it flies), turned by twist x tri(s / twist length) + turn."""
        mesh, i, j = _ring_grid(nb, 6, rows)
        y = nb.madd(nb.sub(j, fr), sp, g.socket('Near'))
        s = nb.madd(nb.add(j, fl), sp, g.socket('Near'))
        u = nb.div(s, g.socket('TwLen'))
        tri = nb.math('ABSOLUTE', nb.sub(u, nb.mul(nb.math('FLOOR', nb.madd(u, 0.5, 0.5)), 2.0)))
        a = nb.add(nb.madd(tri, twist, turn), nb.mul(i, tau / 6.0))
        pos = _around(nb, r, a, y, g.socket('Axis'))
        return _weld(nb, nb.node('GeometryNodeSetPosition', {'Geometry': mesh, 'Position': pos}).outputs[0])
    R = g.socket('Radius')
    chrome = tube(R, 0.0, tau)
    chrome = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': chrome, 'Shade Smooth': False}).outputs[0]
    chrome = nb.node('GeometryNodeSetMaterial', {'Geometry': chrome, 'Material': g.socket('Material')}).outputs[0]
    nb.next_col()
    lt = nb.mul(nb.madd(g.socket('Depth'), bass, g.socket('LTwist')), math.pi / 180.0)
    cage = tube(nb.mul(R, g.socket('LRad')), nb.mul(g.socket('LTurn'), math.pi / 180.0), lt)
    # his Wireframe: every edge a strut
    edges = nb.node('GeometryNodeMeshToCurve', {'Mesh': cage}).outputs[0]
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 4, 'Radius': g.socket('Width')})
    struts = nb.node('GeometryNodeCurveToMesh', {'Curve': edges, 'Profile Curve': prof.outputs['Curve'],
                                                  'Fill Caps': True}).outputs[0]
    struts = nb.node('GeometryNodeSetMaterial', {'Geometry': struts, 'Material': g.socket('Laser')}).outputs[0]
    j = nb.node('GeometryNodeJoinGeometry')
    for x in (chrome, struts):
        nb.link(x, j.inputs[0])
    nb.link(j.outputs[0], g.out_socket('Geometry'))
    t['mx_version'] = V26A_VERSION
    return t


# ------------------------------------------------------------------------------------ MX Env Tri Beam (Eduard_ov / Neb)
# the laser's bounce points round a triangle (corner up) of circumradius 1: his polar angles 135 + 90 k deg on the
# walls, 0.94 of the way out (polygon_radius); four bounces a tile, so the beam repeats with the tiles
_BOUNCE = [(-0.3441, 0.0, 0.3441), (-0.4700, 0.0, -0.4700), (0.4700, 0.0, -0.4700), (0.3441, 0.0, 0.3441)]


def build_tri_beam():
    t = new_tree('MX Env Tri Beam')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Corridor')
    g.inp('Radius', 'FLOAT', 6.0, 0.1, 100.0, subtype='DISTANCE', description='From the axis to a corner (one up)')
    g.inp('Tile Length', 'FLOAT', 48.0, 0.1, 1000.0, subtype='DISTANCE', key='Tile')
    g.inp('Tiles', 'INT', 5, 1, 100)
    g.inp('Near End', 'FLOAT', -60.0, -1000.0, 1000.0, subtype='DISTANCE', key='Near',
          description='Where the nearest tile begins (behind the camera)')
    g.inp('Axis Height', 'FLOAT', 1.4, -100.0, 100.0, subtype='DISTANCE', key='Axis')
    g.panel('Laser')
    g.inp('Beam Radius', 'FLOAT', 0.045, 0.0, 2.0, subtype='DISTANCE', key='Beam')
    g.inp('Reveal', 'FLOAT', 9.0, -100.0, 1000.0, subtype='DISTANCE',
          description='How far ahead of the camera the laser reaches between hits')
    g.inp('Lunge', 'FLOAT', 40.0, 0.0, 1000.0, subtype='DISTANCE', description='How much further it reaches on a kick')
    g.inp('Behind', 'FLOAT', 2.0, 0.0, 1000.0, subtype='DISTANCE', description='How far behind the camera it starts')
    _flight_inputs(g, 0.25, 'Tiles the corridor flies past each beat')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The walls (reads mx_uvw: the tile\'s own coordinates)')
    g.inp('Laser Material', 'MATERIAL', key='Laser')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    travel = _travel(nb, g, C)
    kick = _chan_smooth(nb, C, 'ch_kick')
    R, L, axis = g.socket('Radius'), g.socket('Tile'), g.socket('Axis')
    nb.next_col()
    # one tile: an open triangle tube along Y, centred on its slot, its own coordinates kept for the wall's bumps
    mesh, i, j = _ring_grid(nb, 3, 9)
    a = nb.madd(i, 2 * math.pi / 3.0, math.pi / 2.0)
    pos = _around(nb, R, a, nb.mul(nb.sub(nb.div(j, 8.0), 0.5), L), 0.0)
    tile = _weld(nb, nb.node('GeometryNodeSetPosition', {'Geometry': mesh, 'Position': pos}).outputs[0])
    tile = nb.store(tile, 'mx_uvw', nb.position(), data_type='FLOAT_VECTOR')
    tile = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': tile, 'Shade Smooth': False}).outputs[0]
    tile = nb.node('GeometryNodeSetMaterial', {'Geometry': tile, 'Material': g.socket('Material')}).outputs[0]
    pts, fl, fr = _slots(nb, g.socket('Tiles'), g.socket('Near'), L, travel, axis, centre=0.5)
    tiles = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': tile}).outputs[0]
    nb.next_col()
    # the beam: a bounce every quarter tile, flying with the tiles, kept between just behind the camera and the
    # reveal ahead of it (Neb's cutter riding the camera, here the scene's active camera)
    nbounce = nb.add(nb.mul(g.socket('Tiles'), 4.0), 1.0)
    k = nb.index()
    corner = nb.index_switch(nb.float_to_int(nb.math('FLOORED_MODULO', k, 4.0)), _BOUNCE, data_type='VECTOR')
    cx, _, cz = nb.sep(nb.vmath('SCALE', corner, scale=R))
    by = nb.madd(nb.sub(nb.mul(k, 0.25), fr), L, g.socket('Near'))
    bp = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nbounce), 'Position': nb.xyz(cx, by, nb.add(cz, axis)),
                                        'Radius': 0.01})
    line = nb.node('GeometryNodePointsToCurves', {'Points': bp.outputs[0], 'Weight': k}).outputs[0]
    rs = nb.node('GeometryNodeResampleCurve', {'Curve': line, 'Mode': 'Length', 'Length': 0.1})
    cam = nb.node('GeometryNodeInputActiveCamera').outputs[0]
    ci = nb.node('GeometryNodeObjectInfo', {'Object': cam}, props={'transform_space': 'ORIGINAL'})
    _, cy, _ = nb.sep(nb.out(ci, 'Location'))
    _, py, _ = nb.sep(nb.position())
    far = nb.compare('GREATER_THAN', py, nb.add(cy, nb.madd(kick, g.socket('Lunge'), g.socket('Reveal'))))
    near = nb.compare('LESS_THAN', py, nb.sub(cy, g.socket('Behind')))
    cut = nb.node('FunctionNodeBooleanMath', props={'operation': 'OR'}, inputs={0: far, 1: near}).outputs[0]
    beam = nb.node('GeometryNodeDeleteGeometry', {'Geometry': rs.outputs[0], 'Selection': cut},
                   props={'domain': 'POINT'}).outputs[0]
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 8, 'Radius': g.socket('Beam')})
    beam = nb.node('GeometryNodeCurveToMesh', {'Curve': beam, 'Profile Curve': prof.outputs['Curve'],
                                                'Fill Caps': True}).outputs[0]
    beam = nb.node('GeometryNodeSetMaterial', {'Geometry': beam, 'Material': g.socket('Laser')}).outputs[0]
    jn = nb.node('GeometryNodeJoinGeometry')
    for x in (tiles, beam):
        nb.link(x, jn.inputs[0])
    nb.link(jn.outputs[0], g.out_socket('Geometry'))
    t['mx_version'] = V26A_VERSION
    return t


BUILDERS = {'MX Env Twist Frames': build_twist_frames, 'MX Env Throat': build_throat, 'MX Env Hex Sun': build_hex_sun,
            'MX Env Tri Beam': build_tri_beam}
for _b in BUILDERS.values():
    _b.version = V26A_VERSION
build_throat.version = THROAT_VERSION
