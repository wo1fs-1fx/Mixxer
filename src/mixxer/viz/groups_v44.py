"""v44: Song Machines (round 16: "do another batch of new unique audio reactive presets") - each reads a part of the
music no visualizer drew before, as geometry-node visualizers. Each reads the baked audio like groups.py's
(MX_DATA_*: plays, scrubs and renders exactly, nothing running at render time) and stores mx_val / mx_age / mx_u /
mx_kick / mx_glow, so it wears any Surface.

  MX StepCity  The drum pattern as a city: every sixteenth of every bar a building on each side of the street, one
               row of them for the kick (outermost, tallest), the snare and the hats (by the street) - each as tall as
               the hit on that step, so the city's skyline is the beat itself and its fills and drops are its gaps
               and towers. You fly down the street at a bar every Bar Length; the steps still to come stand ahead as
               dark glass, each lights as it plays under you and stays lit behind you
  MX Orrery    The beat clock as an orrery: four planets on four rings round a sun, each going round once a beat, a
               bar, a phrase (four bars) and sixteen bars, three lining up on every phrase, all four every 16 bars;
               each ring is lit behind its planet by what played since it last came round (the hats on the beat
               ring, the kick and snare on the bar ring, the bass's hits on the phrase ring, the vocals on the last) -
               the music wrapped round its own clock, the pattern standing still where it repeats
  MX InkPool   Suminagashi: ink dropped on still water as the music plays - the kick, the snare, the hats and the
               vocals each dropping at their own point, every hit a ring of ink spreading from it at the speed of the
               water (the ring at r is the moment r / speed ago), the rings marbled as they spread and nested where
               they meet
  MX Wings     The stereo field as a pair of wings: leaded glass wings that spread as wide as the sound is (wide
               stereo flat open, mono folded up - by the song's own width, its mean and spread), beating on the
               kick, their panes lit by their band (the lows by the body, the highs at the tips) and the light behind
               them as bright as the sound
"""
import math

from .groups import SPEC_SOURCES, Ctx, _join, _menu_default, data_inputs
from .groups_art import _rand, _store_all  # noqa: F401
from .groups_v26 import _fpb
from .groups_v29b import _beat_corners, _corner_bend, _smooth
from .groups_v30 import _loop_beat
from .nodes import NB, Iface, new_tree

V44_VERSION = 1
# (v45: Step City's Corners - its own version, the other three unchanged)
V44_CHANGED = {'MX StepCity': 2}
TAU = 2.0 * math.pi
LANES = (('ch_kick', 'Kick'), ('ch_snare', 'Snare'), ('ch_hats', 'Hats'))


def _onset(nb, C, name, f):
    """How hard a hit starts round song frame f: the rise of the channel (its value less the frame before's), the
    largest of the frame before f, f and the one after - an envelope's decay is no hit."""
    best = None
    for d in (-1.0, 0.0, 1.0):
        fd = nb.add(f, d)
        rise = nb.math('MAXIMUM', nb.sub(C.chan_at(name, fd), C.chan_at(name, nb.sub(fd, 1.0))), 0.0)
        best = rise if best is None else nb.math('MAXIMUM', best, rise)
    return best


def _remove(nb, geo, *names):
    for a in names:
        geo = nb.node('GeometryNodeRemoveAttribute', {'Geometry': geo, 'Name': a}).outputs[0]
    return geo


def _set_mat(nb, g, geo):
    return nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket('Material')}).outputs[0]


# ------------------------------------------------------------------------------------ MX StepCity
def build_step_city():
    t = new_tree('MX StepCity')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum the windows light by (each row its own band: the '
          'kick the lows, the snare the mids, the hats the highs)')
    g.panel('City')
    g.inp('Bars Ahead', 'INT', 24, 1, 200, key='Ahead', description='Bars of the song standing ahead of you')
    g.inp('Bars Behind', 'INT', 3, 0, 64, key='Behind', description='Bars kept behind you')
    g.inp('Steps', 'INT', 16, 2, 64, description='Steps a bar (16: sixteenths)')
    g.inp('Bar Length', 'FLOAT', 10.0, 0.5, 200.0, subtype='DISTANCE', key='BarLen', description='How long a bar of '
          'the street is (you fly one a bar)')
    g.inp('Street', 'FLOAT', 3.0, 0.0, 50.0, subtype='DISTANCE', description='The street down the middle')
    g.inp('Kick Width', 'FLOAT', 1.6, 0.05, 20.0, subtype='DISTANCE', key='WKick')
    g.inp('Snare Width', 'FLOAT', 1.1, 0.05, 20.0, subtype='DISTANCE', key='WSnare')
    g.inp('Hats Width', 'FLOAT', 0.6, 0.05, 20.0, subtype='DISTANCE', key='WHats')
    g.inp('Row Gap', 'FLOAT', 0.5, 0.0, 20.0, subtype='DISTANCE', key='Gap', description='Between the rows')
    g.inp('Block', 'FLOAT', 0.72, 0.05, 1.0, subtype='FACTOR', description='How much of its step a building fills')
    g.inp('Kick Height', 'FLOAT', 7.0, 0.0, 100.0, subtype='DISTANCE', key='HKick', description='A full kick\'s '
          'building')
    g.inp('Snare Height', 'FLOAT', 4.5, 0.0, 100.0, subtype='DISTANCE', key='HSnare')
    g.inp('Hats Height', 'FLOAT', 1.8, 0.0, 100.0, subtype='DISTANCE', key='HHats')
    g.inp('Base', 'FLOAT', 0.12, 0.0, 10.0, subtype='DISTANCE', description='The slab every step has, hit or not')
    g.inp('Threshold', 'FLOAT', 0.12, 0.0, 1.0, subtype='FACTOR', description='The least hit that raises a building')
    g.inp('Curve', 'FLOAT', 0.7, 0.1, 4.0, description='Shapes the heights: lower = the soft hits taller')
    g.panel('Light')
    g.inp('Front', 'FLOAT', 4.0, -100.0, 100.0, subtype='DISTANCE', description='Where the step playing now is, '
          'ahead of you')
    g.inp('Rest', 'FLOAT', 0.12, 0.0, 10.0, description='The glow of the steps still to come')
    g.inp('Played', 'FLOAT', 0.7, 0.0, 10.0, description='The glow of the steps played')
    g.inp('Flash', 'FLOAT', 4.0, 0.0, 50.0, description='How bright a building flashes as its hit plays')
    g.inp('Flash Steps', 'FLOAT', 0.7, 0.05, 16.0, key='FlashSteps', description='How long the flash lasts (steps)')
    g.inp('Band Glow', 'FLOAT', 1.0, 0.0, 20.0, key='BandGlow', description='How much its band lights the windows')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.inp('Fade (m)', 'FLOAT', 120.0, 0.5, 2000.0, subtype='DISTANCE', key='Fade', description='How quickly the far '
          'city fades into the dark')
    g.panel('Corners')
    g.inp('Corners', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='v45: 1 turns the street round a corner '
          'every so many beats, on the beat (Ring Corners\' turns): each building still on its step, the street '
          'bending round the corner with them')
    g.inp('Corner Every (beats)', 'FLOAT', 16.0, 0.25, 256.0, key='CornerBeats', description='Beats from one corner '
          'to the next (the loop closes after four: keep Bars Ahead and Behind under four corners\' worth)')
    g.inp('Turn Beats', 'FLOAT', 2.0, 0.05, 64.0, key='TurnBeats', description='Beats the turn takes')
    g.inp('Corner Radius', 'FLOAT', 12.0, 0.5, 500.0, subtype='DISTANCE', key='CornerR', description='The corner\'s '
          'radius (more than the street and its rows\' half-width, so the inside never folds)')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The city (Step Glass surface: dark glass, lit roofs and windows)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    fpb = _fpb(nb, C)
    bar = _smooth(nb, C, 'ch_bar')                                   # (the bar clock: 12.25 = a quarter into bar 12)
    fpbar = nb.mul(fpb, 4.0)
    steps = nb.math('MAXIMUM', g.socket('Steps'), 1.0)
    nb.next_col()
    # ---- one point a building: (row of bars, step, lane, side) from its index
    rows = nb.add(nb.add(g.socket('Ahead'), g.socket('Behind')), 1.0)
    per_row = nb.mul(steps, 6.0)
    count = nb.float_to_int(nb.mul(rows, per_row))
    pts = nb.node('GeometryNodePoints', {'Count': count, 'Radius': 0.01}).outputs[0]
    idx = nb.index()
    r = nb.math('FLOOR', nb.div(idx, per_row))
    rem = nb.sub(idx, nb.mul(r, per_row))
    s = nb.math('FLOOR', nb.div(rem, 6.0))
    rem6 = nb.sub(rem, nb.mul(s, 6.0))
    lane = nb.math('FLOOR', nb.div(rem6, 2.0))                      # 0 kick, 1 snare, 2 hats
    side = nb.sub(nb.mul(nb.sub(rem6, nb.mul(lane, 2.0)), 2.0), 1.0)  # -1 left, 1 right
    B = nb.add(nb.math('FLOOR', bar), nb.sub(r, g.socket('Behind')))
    tb = nb.add(B, nb.div(s, steps))                                 # (the step's moment, in bars)
    ago = nb.sub(bar, tb)                                            # (bars since it played: < 0 still to come)
    fs = nb.add(C.frame, nb.mul(nb.mul(ago, -1.0), fpbar))           # (its song frame)
    pts = nb.store(pts, 'mxs_lane', lane)
    pts = nb.store(pts, 'mxs_side', side)
    pts = nb.store(pts, 'mxs_ago', ago)
    pts = nb.store(pts, 'mxs_fs', fs)
    lane_n, side_n = nb.named('mxs_lane'), nb.named('mxs_side')
    ago_n, fs_n = nb.named('mxs_ago'), nb.named('mxs_fs')
    nb.next_col()
    # ---- the hit on its step, its row's band at that moment, the drop
    hit = None
    for i, (ch, _lab) in enumerate(LANES):
        o = nb.mul(_onset(nb, C, ch, fs_n), nb.compare('EQUAL', lane_n, float(i)))
        hit = o if hit is None else nb.add(hit, o)
    pts = nb.store(pts, 'mxs_hit', nb.clamp(nb.mul(hit, 1.6), 0.0, 1.0))
    hit_n = nb.named('mxs_hit')
    band = nb.index_switch(nb.float_to_int(lane_n), [4.0, 22.0, 50.0])
    pts = nb.store(pts, 'mx_lvl', nb.clamp(C.spec_at(src, fs_n, band), 0.0, 1.0))
    pts = nb.store(pts, 'mxs_drop', C.chan_at('ch_drop', fs_n))
    nb.next_col()
    # ---- where it stands, how big
    w_k, w_s, w_h, gap = g.socket('WKick'), g.socket('WSnare'), g.socket('WHats'), g.socket('Gap')
    half = nb.mul(g.socket('Street'), 0.5)
    x_h = nb.add(half, nb.mul(w_h, 0.5))
    x_s = nb.add(nb.add(nb.add(half, w_h), gap), nb.mul(w_s, 0.5))
    x_k = nb.add(nb.add(nb.add(nb.add(nb.add(half, w_h), gap), w_s), gap), nb.mul(w_k, 0.5))
    lx = nb.index_switch(nb.float_to_int(lane_n), [x_k, x_s, x_h])
    lw = nb.index_switch(nb.float_to_int(lane_n), [w_k, w_s, w_h])
    lh = nb.index_switch(nb.float_to_int(lane_n), [g.socket('HKick'), g.socket('HSnare'), g.socket('HHats')])
    step_len = nb.div(g.socket('BarLen'), steps)
    y = nb.sub(g.socket('Front'), nb.mul(ago_n, g.socket('BarLen')))
    y = nb.add(y, nb.mul(step_len, 0.5))
    # (v45, Corners: each building as far ahead round the loop as the flight is from now to its step - the flight
    # Ring Corners', a bar every Bar Length on the straights - so the street turns on the beat with its steps on it)
    corners_on = nb.compare('GREATER_THAN', g.socket('Corners'), 0.5)
    vbeat = nb.mul(g.socket('BarLen'), 0.25)
    cam_m, stl = _beat_corners(nb, nb.mul(bar, 4.0), vbeat, g.socket('CornerBeats'), g.socket('TurnBeats'),
                               g.socket('CornerR'))
    s_b, _stl = _beat_corners(nb, nb.mul(nb.sub(bar, ago_n), 4.0), vbeat, g.socket('CornerBeats'),
                              g.socket('TurnBeats'), g.socket('CornerR'))
    y_c = nb.add(nb.add(g.socket('Front'), nb.sub(s_b, cam_m)), nb.mul(step_len, 0.5))
    y = nb.switch('FLOAT', corners_on, y, y_c)
    up = nb.mul(nb.math('POWER', nb.math('MAXIMUM', hit_n, 0.0), g.socket('Curve')),
                nb.compare('GREATER_THAN', hit_n, g.socket('Threshold')))
    height = nb.madd(up, lh, g.socket('Base'))
    pts = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Position': nb.xyz(nb.mul(side_n, lx), y, 0.0)}
                  ).outputs[0]
    pts = nb.store(pts, 'mxs_size', nb.xyz(lw, nb.mul(step_len, g.socket('Block')), height), data_type='FLOAT_VECTOR')
    # ---- its light: dim ahead, flashing as it plays, lit behind; faded far off, the drop brighter
    played = nb.clamp(nb.mul(nb.add(ago_n, nb.div(0.5, steps)), nb.mul(steps, 2.0)), 0.0, 1.0)
    fl_t = nb.div(nb.mul(ago_n, steps), nb.math('MAXIMUM', g.socket('FlashSteps'), 0.05))
    flash = nb.mul(nb.math('EXPONENT', nb.mul(nb.mul(fl_t, fl_t), -1.0)),
                   nb.compare('GREATER_THAN', ago_n, -0.5 / 16.0))
    flash = nb.mul(flash, up)
    dist = nb.math('ABSOLUTE', y)
    fade = nb.math('EXPONENT', nb.div(nb.mul(dist, -1.0), g.socket('Fade')))
    behind_fade = nb.clamp(nb.add(1.0, nb.div(y, nb.math('MAXIMUM', nb.mul(g.socket('BarLen'), 1.5), 0.1))), 0.0,
                           1.0)
    light = nb.add(nb.add(g.socket('Rest'), nb.mul(played, g.socket('Played'))), nb.mul(flash, g.socket('Flash')))
    light = nb.mul(nb.mul(nb.mul(light, fade), behind_fade), nb.madd(nb.named('mxs_drop'), g.socket('DropGlow'), 1.0))
    pts = nb.store(pts, 'mx_glow', light)
    pts = nb.store(pts, 'mx_hit', nb.mul(flash, nb.madd(hit_n, 1.0, 0.3)))
    pts = nb.store(pts, 'mx_rest', played)
    pts = nb.store(pts, 'mx_band', g.socket('BandGlow'))
    pts = _store_all(nb, pts, hit_n, nb.clamp(nb.div(ago_n, 4.0), 0.0, 1.0), nb.div(lane_n, 2.0), flash)
    nb.next_col()
    # ---- a block on each point: its local place kept for the windows
    cube = nb.node('GeometryNodeMeshCube', {'Size': (1.0, 1.0, 1.0), 'Vertices X': 2, 'Vertices Y': 2,
                                            'Vertices Z': 2}).outputs['Mesh']
    cube = nb.node('GeometryNodeTransform', {'Geometry': cube, 'Translation': (0.0, 0.0, 0.5)}).outputs[0]
    cube = nb.store(cube, 'mxs_unit', nb.position(), data_type='FLOAT_VECTOR')
    inst = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': cube,
                                                     'Scale': nb.named('mxs_size', 'FLOAT_VECTOR')}).outputs[0]
    city = nb.node('GeometryNodeRealizeInstances', {'Geometry': inst}).outputs[0]
    ux, uy, uz = nb.sep(nb.named('mxs_unit', 'FLOAT_VECTOR'))
    sx, sy, sz = nb.sep(nb.named('mxs_size', 'FLOAT_VECTOR'))
    city = nb.store(city, 'mx_lp', nb.xyz(nb.mul(ux, sx), nb.mul(uy, sy), nb.mul(uz, sz)), data_type='FLOAT_VECTOR')
    city = nb.store(city, 'mx_size', nb.named('mxs_size', 'FLOAT_VECTOR'), data_type='FLOAT_VECTOR')
    city = nb.store(city, 'mx_part', 0.0)
    city = _remove(nb, city, 'mxs_lane', 'mxs_side', 'mxs_ago', 'mxs_fs', 'mxs_hit', 'mxs_drop', 'mxs_unit',
                   'mxs_size')
    city = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': city, 'Shade Smooth': False}).outputs[0]
    # ---- the street and the ground: a dark floor with a line every beat and a bright one every bar, flying with it
    length = nb.mul(rows, g.socket('BarLen'))
    floor = nb.node('GeometryNodeMeshGrid', {'Size X': nb.madd(nb.add(nb.add(w_k, w_s), w_h), 2.0, nb.madd(
        gap, 4.0, nb.add(g.socket('Street'), 8.0))), 'Size Y': length, 'Vertices X': 2,
        'Vertices Y': nb.float_to_int(nb.switch('FLOAT', corners_on, nb.madd(rows, 2.0, 1.0),
                                                nb.madd(rows, 12.0, 1.0)))}).outputs[0]
    floor = nb.node('GeometryNodeTransform', {'Geometry': floor, 'Translation': nb.xyz(
        0.0, nb.sub(nb.mul(length, 0.5), nb.mul(g.socket('Behind'), g.socket('BarLen'))), -0.01)}).outputs[0]
    fx, fy, _fz = nb.sep(nb.position())
    lp_y = nb.add(nb.div(nb.sub(fy, g.socket('Front')), g.socket('BarLen')), bar)
    # (v45, Corners: the street's beat and bar lines where the flight passes each beat round the loop)
    b_row = _loop_beat(nb, nb.add(cam_m, nb.sub(fy, g.socket('Front'))), vbeat, g.socket('CornerBeats'),
                       g.socket('TurnBeats'), g.socket('CornerR'), stl)
    lp_y = nb.switch('FLOAT', corners_on, lp_y, nb.mul(b_row, 0.25))
    floor = nb.store(floor, 'mx_lp', nb.xyz(fx, lp_y, 0.0), data_type='FLOAT_VECTOR')
    floor = nb.store(floor, 'mx_part', 1.0)
    # (faded like the city: the far street's lines into the dark, the street behind you gone)
    f_fade = nb.math('EXPONENT', nb.div(nb.mul(nb.math('ABSOLUTE', fy), -1.0), g.socket('Fade')))
    f_fade = nb.mul(f_fade, nb.clamp(nb.add(1.0, nb.div(fy, nb.math('MAXIMUM', nb.mul(g.socket('BarLen'), 1.5),
                                                                       0.1))), 0.0, 1.0))
    floor = nb.store(floor, 'mx_glow', nb.mul(f_fade, nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'),
                                                              1.0)))
    floor = nb.store(floor, 'mx_hit', nb.mul(_onset(nb, C, 'ch_kick', C.frame), 1.5))
    floor = _store_all(nb, floor, 0.0, 0.0, 0.0, 0.0)
    geo = _join(nb, city, floor)
    # (v45, Corners: the whole street bent round the loop, seen from the camera's place on it; as it was when off)
    bent = _corner_bend(nb, geo, cam_m, stl, g.socket('CornerR'), 1.0)
    geo = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'},
                  inputs={'Switch': corners_on, 'False': geo, 'True': bent}).outputs[0]
    geo = _set_mat(nb, g, geo)
    nb.link(geo, g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    t['mx_version'] = V44_CHANGED['MX StepCity']
    return t


# ------------------------------------------------------------------------------------ MX Orrery
# (each ring: its revolution in beats, the channel lighting it behind its planet, the planet's size)
ORBITS = ((1.0, 'ch_hats', 0.22), (4.0, 'ch_kick', 0.32), (16.0, 'ch_bass_hit', 0.42), (64.0, 'ch_vocals', 0.5))


def build_orrery():
    t = new_tree('MX Orrery')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Orrery')
    g.inp('Radius', 'FLOAT', 2.2, 0.1, 100.0, subtype='DISTANCE', description='The beat ring')
    g.inp('Ring Gap', 'FLOAT', 1.45, 0.05, 100.0, subtype='DISTANCE', key='Gap', description='From ring to ring')
    g.inp('Points', 'INT', 360, 16, 4000, description='Points round each ring')
    g.inp('Thickness', 'FLOAT', 0.045, 0.001, 2.0, subtype='DISTANCE', description='The rings of light')
    g.inp('Rail', 'FLOAT', 0.02, 0.0, 2.0, subtype='DISTANCE', description='The brass rail under each ring (0: none)')
    g.inp('Planet Size', 'FLOAT', 1.0, 0.0, 20.0, key='PSize', description='The planets (x their own sizes)')
    g.inp('Sun Size', 'FLOAT', 0.75, 0.0, 20.0, subtype='DISTANCE', key='SunSize')
    g.inp('Tilt', 'FLOAT', 0.0, -1.6, 1.6, subtype='ANGLE', description='Each ring tilted a little more than the last '
          '(0: all in one plane)')
    g.panel('Light')
    g.inp('Snare', 'FLOAT', 0.8, 0.0, 4.0, description='How much the snare lights the bar ring with the kick')
    g.inp('Trail', 'FLOAT', 0.85, 0.0, 1.0, subtype='FACTOR', description='How much a ring\'s light fades by the time '
          'its planet comes round to it again')
    g.inp('Ring Glow', 'FLOAT', 2.5, 0.0, 50.0, key='RingGlow', description='How bright what played lights the rings')
    g.inp('Rest', 'FLOAT', 0.06, 0.0, 10.0, description='The rings\' glow where nothing played')
    g.inp('Curve', 'FLOAT', 1.8, 0.25, 8.0, description='Shapes what played: higher = only the loud lights the ring')
    g.inp('Ticks', 'FLOAT', 1.0, 0.0, 20.0, description='How bright the four ticks on each ring flash as its planet '
          'passes')
    g.inp('Planet Glow', 'FLOAT', 1.5, 0.0, 50.0, key='PlanetGlow')
    g.inp('Sun Glow', 'FLOAT', 3.0, 0.0, 50.0, key='SunGlow', description='The sun, on the bass and the kick')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The orrery (Orrery surface: brass, enamelled planets, rings of light)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    fpb = _fpb(nb, C)
    beat = _smooth(nb, C, 'ch_beat')
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    kick_now = _smooth(nb, C, 'ch_kick')
    nb.next_col()
    parts = []
    M = g.socket('Points')
    for k, (period, ch, psize) in enumerate(ORBITS):
        R = nb.madd(g.socket('Gap'), float(k), g.socket('Radius'))
        cnt = nb.div(beat, period)                                   # (revolutions so far)
        phi = nb.mul(nb.sub(cnt, nb.math('FLOOR', cnt)), TAU)        # (the planet's angle, 0 on the downbeat)
        tilt = nb.mul(g.socket('Tilt'), float(k) / 3.0)
        ring = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': M, 'Radius': R}).outputs['Curve']
        # (a point of the ring at angle th: how far behind the planet, in revolutions, and so how long ago it passed)
        px, py, _pz = nb.sep(nb.position())
        th = nb.math('ARCTAN2', py, px)
        behind = nb.div(nb.sub(phi, th), TAU)
        behind = nb.sub(behind, nb.math('FLOOR', behind))            # (0 at the planet .. 1 just ahead of it)
        f_then = nb.sub(C.frame, nb.mul(nb.mul(behind, period), fpb))
        v = nb.math('MAXIMUM', C.chan_at(ch, f_then), 0.0)
        if k == 1:
            v = nb.math('MAXIMUM', v, nb.mul(C.chan_at('ch_snare', f_then), g.socket('Snare')))
        v = nb.math('POWER', v, g.socket('Curve'))                   # (the loud standing out of the ring)
        trail = nb.sub(1.0, nb.mul(behind, g.socket('Trail')))
        # (four ticks a ring - its sixteenths, beats, bars and phrases - flashing as the planet goes over them)
        q = nb.mul(nb.div(th, TAU), 4.0)
        tick = nb.math('EXPONENT', nb.mul(nb.math('POWER', nb.mul(nb.math('ABSOLUTE', nb.sub(q, nb.math(
            'ROUND', q))), 40.0), 2.0), -1.0))
        tick = nb.mul(tick, nb.math('EXPONENT', nb.mul(behind, -24.0)))
        glow = nb.madd(nb.mul(v, trail), g.socket('RingGlow'), g.socket('Rest'))
        glow = nb.add(glow, nb.mul(tick, g.socket('Ticks')))
        ring = nb.store(ring, 'mxo_g', nb.mul(glow, drop))
        ring = nb.store(ring, 'mxo_v', nb.mul(v, trail))
        ring = nb.store(ring, 'mxo_age', behind)
        prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 6, 'Radius': g.socket('Thickness')}
                       ).outputs['Curve']
        light = nb.node('GeometryNodeCurveToMesh', {'Curve': ring, 'Profile Curve': prof}).outputs[0]
        light = nb.store(light, 'mx_part', 1.0)
        rp = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 6, 'Radius': g.socket('Rail')}
                     ).outputs['Curve']
        rail = nb.node('GeometryNodeCurveToMesh', {'Curve': nb.node('GeometryNodeCurvePrimitiveCircle', {
            'Resolution': M, 'Radius': R}).outputs['Curve'], 'Profile Curve': rp}).outputs[0]
        rail = nb.node('GeometryNodeTransform', {'Geometry': rail, 'Translation': (0.0, 0.0, -0.09)}).outputs[0]
        rail = nb.store(nb.store(nb.store(rail, 'mx_part', 0.0), 'mxo_g', nb.mul(nb.madd(kick_now, 0.3, 0.2), drop)),
                        'mxo_v', 0.0)
        rail = nb.store(rail, 'mxo_age', 1.0)
        # (the planet: on its ring at phi, as big as its channel now; its arm from the hub)
        now_v = nb.math('MAXIMUM', _smooth(nb, C, ch), 0.0)
        if k == 1:
            now_v = nb.math('MAXIMUM', now_v, nb.mul(_smooth(nb, C, 'ch_snare'), g.socket('Snare')))
        pr = nb.mul(nb.mul(g.socket('PSize'), psize), nb.madd(now_v, 0.55, 0.65))
        ball = nb.node('GeometryNodeMeshUVSphere', {'Segments': 24, 'Rings': 12, 'Radius': 1.0}).outputs['Mesh']
        pos = nb.xyz(nb.mul(R, nb.math('COSINE', phi)), nb.mul(R, nb.math('SINE', phi)), 0.0)
        ball = nb.node('GeometryNodeTransform', {'Geometry': ball, 'Translation': pos,
                                                 'Scale': nb.xyz(pr, pr, pr)}).outputs[0]
        ball = nb.store(nb.store(ball, 'mx_part', 2.0), 'mxo_g', nb.mul(nb.madd(now_v, g.socket('PlanetGlow'), 0.4),
                                                                         drop))
        ball = nb.store(nb.store(ball, 'mxo_v', now_v), 'mxo_age', 0.0)
        arm_c = nb.node('GeometryNodeCurvePrimitiveLine', {'Start': (0.0, 0.0, -0.09),
                                                           'End': nb.vmath('ADD', pos, (0.0, 0.0, -0.09))}).outputs[0]
        ap = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 6, 'Radius': nb.mul(g.socket('Rail'), 1.3)}
                     ).outputs['Curve']
        arm = nb.node('GeometryNodeCurveToMesh', {'Curve': arm_c, 'Profile Curve': ap}).outputs[0]
        arm = nb.store(nb.store(nb.store(arm, 'mx_part', 0.0), 'mxo_g', nb.mul(0.2, drop)), 'mxo_v', 0.0)
        arm = nb.store(arm, 'mxo_age', 1.0)
        piece = _join(nb, light, rail, ball, arm)
        piece = nb.store(piece, 'mx_u', float(k) / 3.0)
        rot = nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(tilt, nb.mul(tilt, 0.6), 0.0)}).outputs[0]
        piece = nb.node('GeometryNodeTransform', {'Geometry': piece, 'Rotation': rot}).outputs[0]
        parts.append(piece)
        nb.next_col()
    # ---- the sun: the bass swelling it, the kick flashing it
    bass = nb.math('MAXIMUM', _smooth(nb, C, 'ch_bass'), 0.0)
    sr = nb.mul(g.socket('SunSize'), nb.madd(bass, 0.25, nb.madd(kick_now, 0.12, 0.85)))
    sun = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': 4}).outputs['Mesh']
    sun = nb.node('GeometryNodeTransform', {'Geometry': sun, 'Scale': nb.xyz(sr, sr, sr)}).outputs[0]
    sun = nb.store(nb.store(sun, 'mx_part', 3.0), 'mxo_g', nb.mul(nb.madd(kick_now, 1.2, nb.madd(bass, 0.6, 0.6)),
                                                                   nb.mul(g.socket('SunGlow'), drop)))
    sun = nb.store(nb.store(nb.store(sun, 'mxo_v', kick_now), 'mxo_age', 0.0), 'mx_u', 0.0)
    geo = _join(nb, *(parts + [sun]))
    gl = nb.named('mxo_g')
    geo = nb.store(geo, 'mx_glow', gl)
    geo = nb.store(nb.store(geo, 'mx_hit', nb.named('mxo_v')), 'mx_lvl', nb.named('mxo_v'))
    geo = nb.store(nb.store(nb.store(geo, 'mx_val', nb.clamp(nb.named('mxo_v'), 0.0, 1.5)), 'mx_age',
                            nb.named('mxo_age')), 'mx_kick', kick_now)
    geo = _remove(nb, geo, 'mxo_g', 'mxo_v', 'mxo_age')
    geo = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': geo, 'Shade Smooth': True}).outputs[0]
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    t['mx_version'] = V44_VERSION
    return t


# ------------------------------------------------------------------------------------ MX InkPool
# (each drop: the channel whose hits it rings with, its place's angle round the middle (None: the middle))
DROPS = (('ch_kick', None), ('ch_snare', 110.0), ('ch_hats', 230.0), ('ch_vocals', 350.0))
VOICE_BANDS = tuple(range(4, 41, 3))     # (the bands of the vocal stem whose rise is a syllable: 13 of the 64)


def _noise2(nb, vec, scale, w):
    nz = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '4D'},
                 inputs={'Vector': vec, 'W': w, 'Scale': scale, 'Detail': 1.5, 'Roughness': 0.5})
    col = nb.out(nz, 'Color')
    cx, cy, _cz = nb.sep(col)
    return nb.sub(cx, 0.5), nb.sub(cy, 0.5)


def build_ink_pool():
    """v44: each hit a ring of ink: a ribbon laid round its drop's point, as far out as the water has carried it since
    (r = speed x its age), marbled by one slow swirl of the water and pulled into lobes by a kick as it was laid -
    crisp at any size, a few hundred rings on the last seconds of the song."""
    t = new_tree('MX InkPool')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Pool')
    g.inp('Size', 'FLOAT', 15.0, 0.5, 500.0, subtype='DISTANCE', description='The basin\'s width (it is round)')
    g.inp('Spread', 'FLOAT', 3.6, 0.0, 100.0, subtype='DISTANCE', description='How far from the kick\'s drop in the '
          'middle the snare\'s, the hats\' and the vocals\' are')
    g.inp('Ring Speed', 'FLOAT', 0.85, 0.01, 50.0, key='Speed', description='How fast the rings spread (metres a '
          'second): the ring r out is the hit of r / speed seconds ago')
    g.inp('Reach', 'FLOAT', 9.0, 0.1, 500.0, subtype='DISTANCE', description='How far a ring spreads before it fades')
    g.inp('Threshold', 'FLOAT', 0.25, 0.0, 4.0, description='The least hit that drops ink (how fast its sound rises)')
    g.inp('Ring Width', 'FLOAT', 0.07, 0.001, 5.0, subtype='DISTANCE', key='RWidth', description='How wide a full '
          'hit\'s ring of ink is')
    g.inp('Thinning', 'FLOAT', 0.35, 0.0, 4.0, description='How much a ring thins as it spreads (the same ink round '
          'a longer ring)')
    g.inp('Points', 'INT', 160, 8, 4000, description='Points round each ring')
    g.inp('Warp', 'FLOAT', 0.55, 0.0, 20.0, subtype='DISTANCE', description='How much the water marbles the rings')
    g.inp('Warp Scale', 'FLOAT', 0.16, 0.001, 10.0, key='WarpScale', description='Lower = broader swirls')
    g.inp('Drift', 'FLOAT', 0.01, 0.0, 2.0, description='How fast the marbling moves')
    g.inp('Comb', 'FLOAT', 0.14, 0.0, 10.0, subtype='DISTANCE', description='How far a kick pulls the rings laid as '
          'it hit into lobes')
    g.inp('Lobes', 'INT', 5, 0, 32, description='The lobes a kick pulls them into')
    g.panel('Light')
    g.inp('Vocal Gain', 'FLOAT', 1.0, 0.0, 8.0, key='VGain', description='The vocals\' ink (theirs is no hit but a '
          'voice: a ring at every syllable, from how fast its sound changes)')
    g.inp('Hit Flash', 'FLOAT', 0.6, 0.0, 20.0, key='Flash', description='How brightly each drop flashes as its hit '
          'lands')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The pool (Sumi surface: inks floating on dark water)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    fps = nb.math('MAXIMUM', g.socket('FPS'), 1.0)
    now = nb.div(C.frame, fps)
    speed = nb.math('MAXIMUM', g.socket('Speed'), 0.001)
    half = nb.mul(g.socket('Size'), 0.5)
    f_now = nb.math('FLOOR', C.frame)
    kick_now = _smooth(nb, C, 'ch_kick')
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    nb.next_col()
    # ---- the frames the rings can still be on: one point a frame back from now, as far back as a ring stays in
    reach_f = nb.mul(nb.div(nb.math('MINIMUM', nb.mul(g.socket('Reach'), 2.5), nb.madd(g.socket('Size'), 0.8,
                                                                                         g.socket('Warp'))),
                            speed), fps)
    n_line = nb.float_to_int(nb.clamp(nb.math('CEIL', reach_f), 8.0, 20000.0))
    f_i = nb.sub(f_now, nb.index())

    def rise(ch, f):                     # (how fast the channel rises into frame f)
        return nb.math('MAXIMUM', nb.sub(C.chan_at(ch, f), C.chan_at(ch, nb.sub(f, 1.0))), 0.0)

    def flux(f):                         # (the voice: its stem's spectrum rising - a syllable)
        tot = None
        for b in VOICE_BANDS:
            d = nb.math('MAXIMUM', nb.sub(C.spec_at('spec_vocals', f, float(b)),
                                          C.spec_at('spec_vocals', nb.sub(f, 2.0), float(b))), 0.0)
            tot = d if tot is None else nb.add(tot, d)
        return nb.mul(tot, g.socket('VGain'))
    rings, flashes = [], []
    for k, (ch, ang) in enumerate(DROPS):
        if ang is None:
            cx, cy = 0.0, 0.0
        else:
            cx = nb.mul(g.socket('Spread'), math.cos(math.radians(ang)))
            cy = nb.mul(g.socket('Spread'), math.sin(math.radians(ang)))
        line = nb.node('GeometryNodePoints', {'Count': n_line, 'Radius': 0.01}).outputs[0]
        sig = flux if ch == 'ch_vocals' else (lambda f, ch=ch: rise(ch, f))
        line = nb.store(line, 'mxi_f', f_i)                           # (its frame, kept: the index changes below)
        line = nb.store(line, 'mxi_o', sig(f_i))
        line = nb.store(line, 'mxi_p', sig(nb.sub(f_i, 1.0)))
        line = nb.store(line, 'mxi_n', sig(nb.add(f_i, 1.0)))
        o, op, on_ = nb.named('mxi_o'), nb.named('mxi_p'), nb.named('mxi_n')
        # (a hit: the rise at its peak, over the threshold - one ring a hit)
        peak = nb.mul(nb.mul(nb.compare('GREATER_THAN', o, g.socket('Threshold')),
                             nb.compare('GREATER_EQUAL', o, op)), nb.compare('GREATER_THAN', o, on_))
        line = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT'}, inputs={
            'Geometry': line, 'Selection': nb.compare('LESS_THAN', peak, 0.5)}).outputs[0]
        f_hit = nb.named('mxi_f')
        age = nb.div(nb.sub(C.frame, f_hit), fps)                     # (seconds since it dropped)
        r = nb.math('MAXIMUM', nb.mul(age, speed), 0.02)
        line = nb.store(line, 'mxi_r', r)
        line = nb.store(line, 'mxi_s', nb.clamp(nb.mul(o, 1.6), 0.0, 1.0))
        line = nb.store(line, 'mxi_age', age)
        line = nb.store(line, 'mxi_comb', nb.mul(C.chan_at('ch_kick', f_hit), g.socket('Comb')))
        line = nb.node('GeometryNodeSetPosition', {'Geometry': line, 'Position': nb.xyz(cx, cy, 0.0)}).outputs[0]
        circ = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': g.socket('Points'), 'Radius': 1.0}
                       ).outputs['Curve']
        inst = nb.node('GeometryNodeInstanceOnPoints', {'Points': line, 'Instance': circ,
                                                         'Scale': nb.named('mxi_r')}).outputs[0]
        ring = nb.node('GeometryNodeRealizeInstances', {'Geometry': inst}).outputs[0]
        # (a kick as it was laid pulls it into lobes: each point out or in along its spoke)
        px, py, _pz = nb.sep(nb.position())
        dx, dy = nb.sub(px, cx), nb.sub(py, cy)
        th = nb.math('ARCTAN2', dy, dx)
        rn = nb.named('mxi_r')
        lobe = nb.mul(nb.named('mxi_comb'), nb.math('SINE', nb.madd(th, g.socket('Lobes'), float(k) * 1.7)))
        rr = nb.math('MAXIMUM', nb.add(rn, nb.mul(lobe, nb.math('MINIMUM', rn, 1.0))), 0.01)
        ring = nb.node('GeometryNodeSetPosition', {'Geometry': ring, 'Position': nb.xyz(
            nb.madd(nb.math('COSINE', th), rr, cx), nb.madd(nb.math('SINE', th), rr, cy), 0.0)}).outputs[0]
        ring = nb.store(ring, 'mxi_k', float(k))
        rings.append(ring)
        # (the drop itself, glowing as its hit lands)
        disc = nb.node('GeometryNodeMeshCircle', props={'fill_type': 'TRIANGLE_FAN'},
                       inputs={'Vertices': 48, 'Radius': 0.22}).outputs[0]
        disc = nb.node('GeometryNodeTransform', {'Geometry': disc, 'Translation': nb.xyz(cx, cy, 0.03)}).outputs[0]
        now_v = flux(C.frame) if ch == 'ch_vocals' else _smooth(nb, C, ch)
        disc = nb.store(disc, 'mxi_flash', nb.mul(nb.math('MAXIMUM', now_v, 0.0), g.socket('Flash')))
        disc = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT'}, inputs={    # (only while it lands)
            'Geometry': disc, 'Selection': nb.compare('LESS_THAN', nb.named('mxi_flash'), 0.03)}).outputs[0]
        disc = nb.store(disc, 'mxi_k', float(k))
        flashes.append(disc)
        nb.next_col()
    # ---- the swirl of the water marbling every ring alike, then each ring a ribbon of ink, newest on top
    curves = _join(nb, *rings)
    x, y, _z = nb.sep(nb.position())
    wx, wy = _noise2(nb, nb.xyz(x, y, 0.0), g.socket('WarpScale'), nb.mul(now, g.socket('Drift')))
    ramp = nb.math('MINIMUM', nb.named('mxi_r'), 1.0)                # (a new ring at its drop not yet torn)
    curves = nb.node('GeometryNodeSetPosition', {'Geometry': curves, 'Offset': nb.xyz(
        nb.mul(nb.mul(wx, g.socket('Warp')), ramp), nb.mul(nb.mul(wy, g.socket('Warp')), ramp), 0.0)}).outputs[0]
    curves = nb.node('GeometryNodeSetCurveNormal', {'Curve': curves, 'Mode': 'Z Up'}).outputs[0]
    wid = nb.div(nb.mul(nb.mul(g.socket('RWidth'), nb.madd(nb.named('mxi_s'), 0.7, 0.3)), 0.5),
                 nb.madd(nb.named('mxi_r'), g.socket('Thinning'), 1.0))
    prof = nb.node('GeometryNodeCurvePrimitiveLine', {'Start': (-1.0, 0.0, 0.0), 'End': (1.0, 0.0, 0.0)}).outputs[0]
    prof = nb.node('GeometryNodeResampleCurve', {'Curve': prof, 'Mode': 'Count', 'Count': 3}).outputs[0]
    pxx, _pyy, _pzz = nb.sep(nb.position())
    prof = nb.store(prof, 'mxi_x', nb.math('ABSOLUTE', pxx))
    ink = nb.node('GeometryNodeCurveToMesh', {'Curve': curves, 'Profile Curve': prof, 'Scale': wid}).outputs[0]
    # (soft-edged, faded as it spreads, cut at the basin's rim; each one a hair above the older ones)
    soft = nb.sub(1.0, nb.mul(nb.named('mxi_x'), nb.named('mxi_x')))
    fade = nb.math('EXPONENT', nb.div(nb.mul(nb.named('mxi_r'), -1.0), nb.math('MAXIMUM', g.socket('Reach'), 0.01)))
    amt = nb.mul(nb.mul(nb.madd(nb.named('mxi_s'), 0.6, 0.4), fade), soft)
    ix, iy, _iz = nb.sep(nb.position())
    rim = nb.sub(half, nb.math('SQRT', nb.add(nb.mul(ix, ix), nb.mul(iy, iy))))
    ink = nb.store(ink, 'mxi_rim', rim)
    ink = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'FACE'}, inputs={
        'Geometry': ink, 'Selection': nb.compare('LESS_THAN', nb.named('mxi_rim'), 0.0)}).outputs[0]
    ink = nb.node('GeometryNodeSetPosition', {'Geometry': ink, 'Offset': nb.xyz(
        0.0, 0.0, nb.madd(nb.math('EXPONENT', nb.mul(nb.named('mxi_age'), -0.35)), 0.012,
                          nb.mul(nb.named('mxi_k'), 0.0004)))}).outputs[0]
    kk = nb.named('mxi_k')
    for k in range(4):
        ink = nb.store(ink, 'mx_i%d' % k, nb.mul(amt, nb.compare('EQUAL', kk, float(k))))
    edge = nb.clamp(nb.div(nb.named('mxi_rim'), nb.math('MAXIMUM', nb.mul(g.socket('Size'), 0.04), 0.01)), 0.0, 1.0)
    ink = nb.store(ink, 'mx_glow', nb.mul(edge, drop))
    ink = nb.store(ink, 'mx_val', amt)
    ink = nb.store(ink, 'mx_age', nb.clamp(nb.div(nb.named('mxi_age'), 10.0), 0.0, 1.0))
    # ---- the drops' flashes and the water: a dark disc the basin's size
    fl = _join(nb, *flashes)
    for k in range(4):
        fl = nb.store(fl, 'mx_i%d' % k, nb.mul(nb.named('mxi_flash'), nb.compare('EQUAL', nb.named('mxi_k'),
                                                                                     float(k))))
    fl = nb.store(nb.store(fl, 'mx_glow', drop), 'mx_val', nb.named('mxi_flash'))
    fl = nb.store(fl, 'mx_age', 0.0)
    water = nb.node('GeometryNodeMeshCircle', props={'fill_type': 'TRIANGLE_FAN'},
                    inputs={'Vertices': 192, 'Radius': half}).outputs[0]
    for k in range(4):
        water = nb.store(water, 'mx_i%d' % k, 0.0)
    water = nb.store(nb.store(nb.store(water, 'mx_glow', 1.0), 'mx_val', 0.0), 'mx_age', 1.0)
    geo = _join(nb, ink, fl, water)
    gx, gy, _gz = nb.sep(nb.position())
    geo = nb.store(geo, 'mx_uv', nb.xyz(gx, gy, 0.0), data_type='FLOAT_VECTOR')
    geo = nb.store(nb.store(geo, 'mx_lvl', nb.clamp(nb.named('mx_val'), 0.0, 1.5)), 'mx_hit', kick_now)
    geo = nb.store(nb.store(geo, 'mx_u', nb.div(nb.named('mxi_k'), 3.0)), 'mx_kick', kick_now)
    geo = _remove(nb, geo, 'mxi_f', 'mxi_o', 'mxi_p', 'mxi_n', 'mxi_r', 'mxi_s', 'mxi_age', 'mxi_comb', 'mxi_k',
                  'mxi_x',
                  'mxi_rim', 'mxi_flash')
    geo = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': geo, 'Shade Smooth': False}).outputs[0]
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    t['mx_version'] = V44_VERSION
    return t


# ------------------------------------------------------------------------------------ MX Wings
def _avg(nb, C, name, frames):
    tot = None
    for d in frames:
        v = C.chan_at(name, nb.sub(C.frame, float(d)))
        tot = v if tot is None else nb.add(tot, v)
    return nb.div(tot, float(len(frames)))


def build_wings():
    t = new_tree('MX Wings')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum the panes light by (the lows by the body, the '
          'highs at the tips)')
    g.panel('Wings')
    g.inp('Span', 'FLOAT', 3.2, 0.05, 100.0, subtype='DISTANCE', description='One wing\'s length from the body')
    g.inp('Height', 'FLOAT', 2.6, 0.05, 100.0, subtype='DISTANCE', description='From the hind wing\'s tip to the fore '
          'wing\'s')
    g.inp('Columns', 'INT', 150, 4, 1000, description='Grid points along a wing (its outline as fine)')
    g.inp('Rows', 'INT', 130, 4, 1000, description='Grid points up it')
    g.inp('Panes Round', 'FLOAT', 6.0, 0.5, 200.0, key='CellsU', description='Panes of glass round a wing\'s root '
          '(they radiate from it, as a moth\'s veins do)')
    g.inp('Panes Out', 'FLOAT', 3.5, 0.5, 200.0, key='CellsV', description='Panes out from the root to the tip')
    g.panel('Motion')
    g.inp('Open', 'FLOAT', 0.12, -1.6, 1.6, subtype='ANGLE', description='How far back the wings fold when the sound '
          'is widest (0: flat, facing you)')
    g.inp('Closed', 'FLOAT', 1.25, -1.6, 1.6, subtype='ANGLE', description='How far when it is mono')
    g.inp('Fold At', 'FLOAT', -1.5, -6.0, 6.0, key='WLo', description='How much narrower than this song\'s usual '
          'width folds them shut, in its spreads (standard deviations of its width: a mono-ish song and a wide one '
          'both open and fold)')
    g.inp('Open At', 'FLOAT', 0.5, -6.0, 6.0, key='WHi', description='How much wider than its usual width opens them '
          'flat (in its spreads)')
    g.inp('Flap', 'FLOAT', 0.32, -1.6, 1.6, subtype='ANGLE', description='How far they beat back on the kick')
    g.inp('Curl', 'FLOAT', 0.25, -5.0, 5.0, subtype='DISTANCE', description='How much the tips curl back')
    g.panel('Light')
    g.inp('Rest', 'FLOAT', 0.5, 0.0, 10.0, description='The light behind the glass (x how bright the sound is)')
    g.inp('Band Glow', 'FLOAT', 1.0, 0.0, 20.0, key='BandGlow', description='How much the band lights its panes')
    g.inp('Kick', 'FLOAT', 1.2, 0.0, 20.0, description='How bright the panes flash on the kick')
    g.inp('Curve', 'FLOAT', 1.6, 0.25, 8.0, description='Shapes the levels: higher = only the loud bands light')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The wings (Leadlight surface: stained glass in lead)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    width = _avg(nb, C, 'ch_width', (0, 2, 4, 6, 8, 10, 12, 14))      # (over the last 0.6 s: the field, not a flicker)
    bright = _avg(nb, C, 'ch_bright', (0, 3, 6, 9, 12))
    # (by the song's own width: its mean and spread over the whole song, so the wings move whatever its mix)
    st = nb.node('GeometryNodeAttributeStatistic', props={'data_type': 'FLOAT', 'domain': 'POINT'},
                 inputs={'Geometry': C.chan, 'Attribute': nb.named('ch_width')})
    w_mean, w_sd = st.outputs['Mean'], nb.math('MAXIMUM', st.outputs['Standard Deviation'], 0.02)
    w_lo = nb.madd(g.socket('WLo'), w_sd, w_mean)
    w_hi = nb.madd(g.socket('WHi'), w_sd, w_mean)
    opened = nb.clamp(nb.div(nb.sub(width, w_lo), nb.math('MAXIMUM', nb.sub(w_hi, w_lo), 0.01)), 0.0, 1.0)
    opened = nb.mul(nb.mul(opened, opened), nb.sub(3.0, nb.mul(opened, 2.0)))
    kick = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    fold = nb.madd(kick, g.socket('Flap'), nb.mixf(opened, g.socket('Closed'), g.socket('Open')))
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    nb.next_col()
    wings = []
    for side in (1.0, -1.0):
        grid = nb.node('GeometryNodeMeshGrid', {'Size X': 1.0, 'Size Y': 1.0, 'Vertices X': g.socket('Columns'),
                                                'Vertices Y': g.socket('Rows')}).outputs[0]
        gx, gy, _gz = nb.sep(nb.position())
        u = nb.add(gx, 0.5)                                          # 0 at the body .. 1 at the tip
        v = nb.mul(gy, 2.0)                                          # -1 hind tip .. 1 fore tip
        # (the outline: a fore wing up and out, a hind wing down and in - two lobes, a face kept if its middle is in)
        f_d = nb.add(nb.math('POWER', nb.div(nb.sub(nb.sub(u, 0.48), nb.mul(nb.sub(v, 0.35), 0.1)), 0.44), 2.0),
                     nb.math('POWER', nb.div(nb.sub(v, 0.35), 0.62), 2.0))
        h_d = nb.add(nb.math('POWER', nb.div(nb.sub(u, 0.32), 0.32), 2.0), nb.math('POWER', nb.div(nb.add(v, 0.48),
                                                                                                 0.5), 2.0))
        inside = nb.compare('LESS_THAN', nb.math('MINIMUM', f_d, h_d), 1.0)
        grid = nb.store(grid, 'mxw_in', inside)
        grid = nb.store(grid, 'mxw_u', u)
        grid = nb.store(grid, 'mxw_v', v)
        out = nb.compare('LESS_THAN', nb.named('mxw_in'), 0.5)
        grid = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'FACE'},
                       inputs={'Geometry': grid, 'Selection': out}).outputs[0]
        un, vn = nb.named('mxw_u'), nb.named('mxw_v')
        # (in place: out along x on its side, up along z, folded back about the body (z) by the fold, the tips curled)
        wx = nb.mul(un, g.socket('Span'))
        wz = nb.mul(vn, nb.mul(g.socket('Height'), 0.5))
        ang = nb.madd(nb.mul(un, un), 0.25, fold)
        px = nb.mul(nb.mul(wx, nb.math('COSINE', ang)), side)
        py = nb.madd(nb.mul(un, un), g.socket('Curl'), nb.mul(wx, nb.math('SINE', ang)))
        grid = nb.node('GeometryNodeSetPosition', {'Geometry': grid, 'Position': nb.xyz(px, py, wz)}).outputs[0]
        band = nb.mul(nb.clamp(un, 0.0, 1.0), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.85))
        lvl = nb.math('POWER', nb.math('MAXIMUM', C.spec_at(src, C.frame, band), 0.0), g.socket('Curve'))
        grid = nb.store(grid, 'mx_lvl', nb.mul(lvl, g.socket('BandGlow')))
        # (the panes radiate from the root: round it by angle, out along it by distance)
        hz = nb.mul(vn, nb.mul(g.socket('Height'), 0.5))
        wa = nb.math('ARCTAN2', hz, nb.math('MAXIMUM', wx, 0.0001))
        wr = nb.div(nb.math('SQRT', nb.add(nb.mul(wx, wx), nb.mul(hz, hz))), nb.math('MAXIMUM', g.socket('Span'), 0.01))
        grid = nb.store(grid, 'mx_uv', nb.xyz(nb.mul(nb.madd(wa, 1.0 / math.pi, 0.5), g.socket('CellsU')),
                                              nb.mul(wr, g.socket('CellsV')), 0.0), data_type='FLOAT_VECTOR')
        wings.append(grid)
    geo = _join(nb, *wings)
    geo = nb.store(geo, 'mx_rest', nb.mul(g.socket('Rest'), nb.madd(nb.clamp(bright, 0.0, 1.0), 0.75, 0.25)))
    geo = nb.store(geo, 'mx_hit', nb.mul(kick, g.socket('Kick')))
    geo = nb.store(geo, 'mx_glow', drop)
    geo = _store_all(nb, geo, nb.clamp(nb.named('mx_lvl'), 0.0, 1.5), 0.0, nb.named('mxw_u'), kick)
    geo = nb.store(geo, 'mx_open', opened)
    geo = _remove(nb, geo, 'mxw_in', 'mxw_u', 'mxw_v')
    geo = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': geo, 'Shade Smooth': True}).outputs[0]
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    t['mx_version'] = V44_VERSION
    return t


BUILDERS = {'MX StepCity': build_step_city, 'MX Orrery': build_orrery, 'MX InkPool': build_ink_pool,
            'MX Wings': build_wings}
for _n, _b in BUILDERS.items():
    _b.version = V44_CHANGED.get(_n, V44_VERSION)
