"""v38 groups (round 11 of the review, 9 Nov 2026: "can u continue to create variations"). Closed-form geometry nodes
only: every frame is worked out from the frame number and the song's channels, nothing simulated or run while it
plays.

  MX FractalTiles  Bad Normals' extrude fractal - his Fractal Ball's square face grown out and its top shrunk over and
                   over - as tiles lining a structure that fills the screen: a tunnel flown down for ever, a sphere
                   round you, a square corridor turning 90 degrees on the beat, a field to the horizon (round 11 on
                   Fractal Ball: "can u use this to build repeating structures that encapsulate the entire screen?
                   build an infinite repeating tunnel/sphere with this pattern. make a bunch of variations")
  MX HoloCorners   his projector hologram's slices of picture light as a corridor of frames flown through, turning a
                   sharp 90 degrees on the beat (round 11 on Projector Hologram: "can we do some variations that
                   utilize this effect with 90 degree turns we take in tunnels")
"""
import math

from .groups import Ctx, _join, _menu_default, data_inputs  # noqa: F401
from .groups_art import _rand, _store_all
from .groups_v26 import _mirror_band, _stepped
from .groups_v27a import _repeat, _spec_smooth
from .groups_v29b import _at_t, _bass_avg, _beat_corners, _corner_bend, _smooth
from .groups_v35 import _drop_attr, _glow_inputs, _hitnow, _lvl, _menus, _source_inputs
from .groups_v36 import _dropg, _gt, _img, _inst, _lt, _noise, _pts, _realize, _setpos, _sq, _storev  # noqa: F401
from .groups_v37 import _rot_e
from .nodes import NB, Iface, new_tree

V38_VERSION = 1
V38_CHANGED = {}                 # (later rounds: the groups of this file changed since v38)
TAU = 2.0 * math.pi
BUILDERS = {}


def _defaults(g, t):
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'WSource', 'Mix')
    t['mx_version'] = V38_CHANGED.get(t.name, V38_VERSION)


def _builder(name):
    def deco(fn):
        BUILDERS[name] = fn
        fn.version = V38_CHANGED.get(name, V38_VERSION)
        return fn
    return deco


def _set_mat(nb, geo, g, key='Material'):
    return nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket(key)}).outputs[0]


def _corner_inputs(g, every=4.0):
    g.panel('Corners')
    g.inp('Corners', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='1: the way runs round a square loop, '
          'turning a sharp 90 degrees at every corner (Ring Corners\' loop) - you fly round all four and back')
    g.inp('Corner Every (beats)', 'FLOAT', every, 0.25, 64.0, key='CornerBeats', description='A straight and its '
          'corner take this many beats, every turn starting on the beat (4: one a bar)')
    g.inp('Turn Beats', 'FLOAT', 0.5, 0.05, 16.0, key='TurnBeats', description='The beats a turn takes from the beat it '
          'starts on: short = a whip round the corner')
    g.inp('Corner Radius', 'FLOAT', 7.0, 0.5, 100.0, subtype='DISTANCE', key='CornerR', description='How tight the '
          'corners are (at least the way\'s width, or its walls cross inside the turn)')
    g.inp('Turn Up', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='TurnUp', description='0: the corners turn to the '
          'side; 1: up - a loop of four climbs')


def _flight(nb, g, C, unit_len):
    """Metres flown so far: Speed (units a beat) x the beat clock, eased (Ease); with Corners, Ring Corners' turns on
    the beat (_beat_corners) -> (metres, the straights' length)."""
    bclk = _smooth(nb, C, 'ch_beat')
    v = nb.mul(g.socket('Speed'), unit_len)
    plain = nb.mul(_stepped(nb, bclk, g.socket('Ease')), v)
    cm, stl = _beat_corners(nb, bclk, v, g.socket('CornerBeats'), g.socket('TurnBeats'), g.socket('CornerR'))
    on = _gt(nb, g.socket('Corners'), 0.5)
    return nb.switch('FLOAT', on, plain, cm), stl


def _bend_up(nb, geo, cam_s, stl, rc, amount, up):
    """_corner_bend, turning up instead of to the side when up is 1: the geometry rolled a quarter turn about the
    way (y) first, bent, and rolled back."""
    q = _rot_e(nb, 0.0, nb.mul(up, math.pi / 2.0), 0.0)
    qi = _rot_e(nb, 0.0, nb.mul(up, -math.pi / 2.0), 0.0)
    geo = nb.node('GeometryNodeTransform', {'Geometry': geo, 'Rotation': q}).outputs[0]
    geo = _corner_bend(nb, geo, cam_s, stl, rc, amount)
    return nb.node('GeometryNodeTransform', {'Geometry': geo, 'Rotation': qi}).outputs[0]


# ------------------------------------------------------------------------------------ MX FractalTiles
def _fractal_tile(nb, g):
    """His Fractal Ball on one square face (edge 1, facing +z): the face extruded on its own and its top shrunk,
    Iterations times, the growth and the shrink each scaled by their falloffs every time (his: offset 0.87, scale
    0.57, both falloffs 0.5) - every face of the last pass grown again, so the sides sprout too. mxf_h counts how many
    times a face was a new top (its height in the growth)."""
    pl = nb.node('GeometryNodeMeshGrid', {'Size X': 1.0, 'Size Y': 1.0, 'Vertices X': 2, 'Vertices Y': 2}).outputs[0]
    pl = nb.store(pl, 'mxf_h', 0.0, domain='FACE')
    rin, rout = _repeat(nb, pl, g.socket('Iterations'))
    k = nb.out(rin, 'Iteration')
    off_k = nb.mul(nb.mul(g.socket('Offset'), 0.5), nb.math('POWER', g.socket('OffFall'), k))
    ext = nb.node('GeometryNodeExtrudeMesh', props={'mode': 'FACES'},
                  inputs={'Mesh': rin.outputs['Geometry'], 'Offset Scale': off_k, 'Individual': True})
    sc_k = nb.mul(g.socket('Scale'), nb.math('POWER', g.socket('ScFall'), k))
    se = nb.node('GeometryNodeScaleElements', props={'domain': 'FACE'},
                 inputs={'Geometry': nb.out(ext, 'Mesh'), 'Selection': nb.out(ext, 'Top'), 'Scale': sc_k})
    hh = nb.store(se.outputs[0], 'mxf_h', nb.add(nb.named('mxf_h'), nb.out(ext, 'Top')), domain='FACE')
    nb.link(hh, rout.inputs['Geometry'])
    tile = rout.outputs['Geometry']
    its = nb.math('MAXIMUM', g.socket('Iterations'), 1.0)
    h01 = nb.div(nb.named('mxf_h'), its)
    tile = nb.store(tile, 'mxf_tip', nb.math('POWER', h01, 4.0), domain='FACE')
    tile = nb.store(tile, 'mx_age', nb.sub(1.0, h01), domain='FACE')
    tile = nb.node('GeometryNodeSetShadeSmooth', props={'domain': 'FACE'},
                   inputs={'Geometry': tile, 'Shade Smooth': False}).outputs[0]
    return _drop_attr(nb, tile, 'mxf_h')


@_builder('MX FractalTiles')
def build_fractal_tiles():
    """Bad Normals' extrude fractal as tiles lining a structure round the camera, so it fills the screen: each tile his
    Fractal Ball's square face grown Iterations times (slate in the crevices, lilac at the tips - the AO Crystal
    surface), laid on the inside of a tunnel (Shape 0), a sphere (1), a square corridor (2) or on a field (3). The
    tunnel, corridor and field fly toward you for ever (rows wrapping round behind you, Speed tiles a beat, eased),
    and with Corners turn a sharp 90 degrees on the beat (Ring Corners' loop); the sphere turns round you. The music:
    each tile's growth and glow its band (lows at the bottom, mirrored), the kick pushing the growth out in a ripple
    that runs away from you down the structure (Ripple Speed), the bass swelling it, the tips glowing."""
    t = new_tree('MX FractalTiles')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: each tile its band (lows at the bottom, mirrored)', 'The hits that push the '
                   'growth out, rippling away from you', 'The waveform (unused)')
    g.panel('Structure')
    g.inp('Shape', 'INT', 0, 0, 3, description='0 a tunnel; 1 a sphere round you; 2 a square corridor; 3 a field')
    g.inp('Radius', 'FLOAT', 3.0, 0.2, 200.0, subtype='DISTANCE', description='The tunnel\'s or sphere\'s radius, the '
          'corridor\'s half width')
    g.inp('Around', 'INT', 12, 3, 128, description='Tiles round the tunnel, across each corridor wall or the field, '
          'along a sphere face\'s edge')
    g.inp('Rows', 'INT', 30, 2, 400, description='Rows of tiles down the tunnel, corridor or field')
    g.inp('Gap', 'FLOAT', 0.04, 0.0, 0.9, subtype='FACTOR', description='The gap between tiles, a share of a tile')
    g.inp('Near End', 'FLOAT', -3.0, -1000.0, 1000.0, subtype='DISTANCE', key='Near', description='Where the nearest '
          'row is (behind the camera)')
    g.panel('Fractal')
    g.inp('Iterations', 'INT', 4, 0, 6, description='How many times every face grows again (his: 6; each pass five '
          'times the faces - 4 shows the same at a fraction of the cost)')
    g.inp('Offset', 'FLOAT', 0.87, -3.0, 3.0, description='How far a face first grows out, a share of the tile (his: '
          '0.87)')
    g.inp('Scale', 'FLOAT', 0.57, 0.0, 4.0, description='The new top against its face (his: 0.57; 0.35 his onion '
          'dome)')
    g.inp('Offset Falloff', 'FLOAT', 0.5, 0.0, 1.5, key='OffFall', description='The growth each time again (his: 0.5)')
    g.inp('Scale Falloff', 'FLOAT', 0.5, 0.0, 1.5, key='ScFall', description='The top\'s scale each time again (his: '
          '0.5)')
    g.inp('Depth', 'FLOAT', 1.0, 0.0, 10.0, description='How deep the tiles grow, resting (their height x this)')
    g.panel('Motion')
    g.inp('Speed (tiles per beat)', 'FLOAT', 0.5, -16.0, 16.0, key='Speed', description='How fast you fly (tunnel, '
          'corridor, field)')
    g.inp('Ease', 'FLOAT', 1.0, 1.0, 8.0, description='1: an even glide; higher: a surge on each beat, then a hold')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.0, -4.0, 4.0, key='Spin', description='The tunnel rolling, the sphere '
          'turning')
    g.inp('Beat Turn', 'FLOAT', 0.0, -4.0, 4.0, key='BeatTurn', description='How far it turns on each beat (eased), in '
          'tiles round (the sphere: in its faces)')
    g.inp('Spectrum', 'FLOAT', 0.6, 0.0, 4.0, description='How much deeper its band grows a tile')
    g.inp('Kick Push', 'FLOAT', 0.5, 0.0, 4.0, key='Push', description='How much deeper the kick grows them')
    g.inp('Ripple Speed', 'FLOAT', 30.0, 0.5, 1000.0, key='RipSpeed', description='How fast the kick\'s push runs '
          'away from you down the structure (m/s)')
    g.inp('Bass Swell', 'FLOAT', 0.25, 0.0, 4.0, key='BassSwell', description='How much the bass swells the tiles')
    _corner_inputs(g)
    g.panel('Light')
    _glow_inputs(g, hit=1.2, rest=0.15, band=1.4)
    g.inp('Fade (m)', 'FLOAT', 30.0, 0.5, 1000.0, subtype='DISTANCE', key='Fade', description='How quickly the far '
          'tiles\' glow fades')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='AO Crystal: slate in the crevices, lilac at the tips, the tips glowing '
          'with their band')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, _w = _menus(nb, g)
    seed = g.socket('Seed')
    bass = _bass_avg(nb, C)
    beat = _smooth(nb, C, 'ch_beat')
    bar = _smooth(nb, C, 'ch_bar')
    shape = g.socket('Shape')
    s_tun = _lt(nb, shape, 0.5)
    s_sph = nb.mul(_gt(nb, shape, 0.5), _lt(nb, shape, 1.5))
    s_cor = nb.mul(_gt(nb, shape, 1.5), _lt(nb, shape, 2.5))
    s_fld = _gt(nb, shape, 2.5)
    R = g.socket('Radius')
    A = g.socket('Around')
    NR = g.socket('Rows')
    # a tile's edge: round the tunnel 2 pi R / Around; across a corridor wall or the field 2 R / Around
    e_tun = nb.div(nb.mul(R, TAU), nb.math('MAXIMUM', A, 3.0))
    e_flat = nb.div(nb.mul(R, 2.0), nb.math('MAXIMUM', A, 1.0))
    edge = nb.switch('FLOAT', s_tun, e_flat, e_tun)
    cam_s, stl = _flight(nb, g, C, edge)
    travel = nb.div(cam_s, edge)
    fl = nb.math('FLOOR', travel)
    fr = nb.sub(travel, fl)
    nb.next_col()
    # ---- the tunnel / corridor / field: a row of tiles every edge, flying toward you; per wall Around across
    walls = nb.switch('FLOAT', s_cor, 1.0, 4.0)
    per_row = nb.mul(A, walls)
    N = nb.float_to_int(nb.mul(per_row, NR))
    tp = _pts(nb, N)
    i = nb.index()
    r = nb.math('FLOOR', nb.div(i, per_row))
    j = nb.math('FLOORED_MODULO', i, per_row)
    wl = nb.math('FLOOR', nb.div(j, A))
    c = nb.math('FLOORED_MODULO', j, A)
    y = nb.madd(nb.sub(r, fr), edge, g.socket('Near'))
    rid = nb.add(r, fl)                                           # (the row's own number as it flies)
    # round the tunnel: the angle, rolled by Spin and stepped round on the beat
    roll = nb.add(nb.mul(nb.mul(bar, g.socket('Spin')), TAU),
                  nb.mul(nb.mul(_stepped(nb, beat, 3.0), g.socket('BeatTurn')), nb.div(TAU, nb.math('MAXIMUM', A,
                                                                                                    3.0))))
    th = nb.add(nb.mul(nb.div(nb.add(c, 0.5), nb.math('MAXIMUM', A, 3.0)), TAU), nb.sub(roll, math.pi / 2.0))
    beta_t = nb.math('ARCTAN2', nb.mul(nb.math('COSINE', th), -1.0), nb.mul(nb.math('SINE', th), -1.0))
    beta_c = nb.mul(wl, -math.pi / 2.0)
    beta = nb.switch('FLOAT', s_tun, nb.mul(beta_c, nb.sub(1.0, s_fld)), beta_t)
    s_across = nb.mul(nb.sub(nb.div(nb.add(c, 0.5), nb.math('MAXIMUM', A, 1.0)), 0.5), nb.mul(R, 2.0))
    lx = nb.switch('FLOAT', s_tun, s_across, 0.0)
    lz = nb.switch('FLOAT', s_fld, nb.mul(R, -1.0), 0.0)
    # (the floor frame - across, along, below - turned about the way by beta)
    cb, sb = nb.math('COSINE', beta), nb.math('SINE', beta)
    px = nb.add(nb.mul(lx, cb), nb.mul(lz, sb))
    pz = nb.sub(nb.mul(lz, cb), nb.mul(lx, sb))
    tp = _setpos(nb, tp, pos=nb.xyz(px, y, pz))
    # its band: round the tunnel by its angle; across a corridor wall or the field by its place across (mirrored)
    a01_t = nb.math('FRACT', nb.div(nb.add(th, math.pi / 2.0), TAU))     # (by where it is now: lows at the bottom)
    a01_c = nb.div(nb.add(wl, nb.div(nb.add(c, 0.5), nb.math('MAXIMUM', A, 1.0))), 4.0)
    a01_f = nb.mul(nb.div(nb.add(c, 0.5), nb.math('MAXIMUM', A, 1.0)), 0.5)
    a01 = nb.switch('FLOAT', s_tun, nb.switch('FLOAT', s_fld, a01_c, a01_f), a01_t)
    near = nb.math('MAXIMUM', nb.sub(y, g.socket('Near')), 0.0)
    # (the far rows grow in from nothing as they come in, so a row never pops; the near ones shrink away behind)
    slot = nb.div(nb.sub(y, g.socket('Near')), edge)
    ends = nb.mul(nb.map_range(slot, nb.mul(NR, 0.8), nb.sub(NR, 1.0), 1.0, 0.0, interp='SMOOTHSTEP'),
                  nb.map_range(slot, 0.0, 1.0, 0.0, 1.0, interp='SMOOTHSTEP'))
    tp = nb.store(nb.store(tp, 'mxf_a', a01), 'mxf_d', near)
    tp = nb.store(nb.store(tp, 'mxf_beta', beta), 'mxf_end', ends)
    tp = nb.store(tp, 'mxf_id', nb.add(nb.mul(rid, 997.0), j))
    nb.next_col()
    # ---- the sphere: a cube's faces (Around x Around on each side) blown out to the sphere, a tile on each
    n1 = nb.add(A, 1.0)
    cube = nb.node('GeometryNodeMeshCube', {'Size': (2.0, 2.0, 2.0), 'Vertices X': n1, 'Vertices Y': n1,
                                            'Vertices Z': n1}).outputs['Mesh']
    spin = nb.add(nb.mul(nb.mul(bar, g.socket('Spin')), TAU),
                  nb.mul(nb.mul(_stepped(nb, beat, 3.0), g.socket('BeatTurn')), nb.div(math.pi / 2.0,
                                                                                        nb.math('MAXIMUM', A, 1.0))))
    cube = _setpos(nb, cube, pos=nb.vmath('SCALE', nb.vmath('NORMALIZE', nb.position()), scale=R))
    cube = nb.node('GeometryNodeTransform', {'Geometry': cube, 'Rotation': _rot_e(nb, nb.mul(spin, 0.31), 0.0,
                                                                                  spin)}).outputs[0]
    area = nb.node('GeometryNodeInputMeshFaceArea').outputs[0]
    cube = nb.store(cube, 'mxf_size', nb.math('SQRT', area), domain='FACE')
    cube = _storev(nb, cube, 'mxf_n', nb.node('GeometryNodeInputNormal').outputs[0], domain='FACE')
    sp = nb.node('GeometryNodeMeshToPoints', props={'mode': 'FACES'}, inputs={'Mesh': cube}).outputs[0]
    _sx, _sy, sz = nb.sep(nb.position())
    sa01 = nb.mul(nb.add(nb.div(sz, nb.math('MAXIMUM', R, 0.01)), 1.0), 0.5)          # (lows at the bottom)
    sp = nb.store(nb.store(sp, 'mxf_a', nb.mul(sa01, 0.5)), 'mxf_d', R)
    sp = nb.store(nb.store(sp, 'mxf_end', 1.0), 'mxf_id', nb.index())
    nb.next_col()
    # ---- each tile: its band, its growth (resting depth, its band, the kick's push rippling away from you, the bass)
    pts = nb.switch('GEOMETRY', s_sph, tp, sp)
    a01p = nb.named('mxf_a')
    lvl = _lvl(nb, g, _spec_smooth(nb, g, C, src, _mirror_band(nb, g, a01p)))
    dd = nb.named('mxf_d')
    ft = nb.sub(C.frame, nb.div(nb.mul(dd, g.socket('FPS')), nb.math('MAXIMUM', g.socket('RipSpeed'), 0.1)))
    kk = nb.math('MINIMUM', _at_t(nb, C, react, ft, sock=True), 1.5)
    hk = nb.clamp(nb.madd(_at_t(nb, C, 'ch_snare', ft), g.socket('Snare'), kk), 0.0, 1.5)
    grow = nb.add(nb.add(g.socket('Depth'), nb.mul(lvl, g.socket('Spectrum'))), nb.mul(kk, g.socket('Push')))
    grow = nb.mul(grow, nb.madd(nb.math('MINIMUM', bass, 1.5), g.socket('BassSwell'), 1.0))
    endk = nb.named('mxf_end')
    size_f = nb.mul(nb.sub(1.0, g.socket('Gap')), endk)
    w_flat = nb.mul(edge, size_f)
    w_sph = nb.mul(nb.named('mxf_size'), size_f)
    w = nb.switch('FLOAT', s_sph, w_flat, w_sph)
    scale = nb.xyz(w, w, nb.mul(w, nb.math('MAXIMUM', grow, 0.02)))
    # its turn: the floor frame turned about the way (tunnel, corridor, field); on the sphere its face's inward normal
    # (the shortest turn from +z there: a cube face's tiles stay square to its grid)
    rot_f = _rot_e(nb, 0.0, nb.named('mxf_beta'), 0.0)
    nin = nb.vmath('SCALE', nb.named('mxf_n', 'FLOAT_VECTOR'), scale=-1.0)
    rot_s = nb.node('FunctionNodeAlignRotationToVector', props={'axis': 'Z', 'pivot_axis': 'AUTO'},
                    inputs={'Vector': nin}).outputs[0]
    rot = nb.switch('ROTATION', s_sph, rot_f, rot_s)
    fade = nb.math('EXPONENT', nb.div(nb.mul(dd, -1.0), nb.math('MAXIMUM', g.socket('Fade'), 0.01)))
    glow = nb.mul(nb.mul(nb.add(nb.madd(lvl, g.socket('BandGlow'), g.socket('Rest')), nb.mul(hk, g.socket('HitGlow'))),
                         _dropg(nb, g, C)), fade)
    pts = nb.store(nb.store(pts, 'mxf_glow', glow), 'mxf_val', nb.clamp(nb.madd(hk, 0.3, nb.mul(lvl, 0.9)), 0.0, 1.5))
    pts = nb.store(pts, 'mxf_hit', hk)
    tile = _fractal_tile(nb, g)
    geo = _realize(nb, _inst(nb, pts, tile, rot=rot, scale=scale))
    # the tips glow with their tile's band and hit; the crevices are slate (mx_age, read by AO Crystal)
    geo = nb.store(geo, 'mx_glow', nb.mul(nb.mul(nb.named('mxf_tip'), nb.named('mxf_glow')), 1.0), domain='FACE')
    geo = nb.store(geo, 'mx_val', nb.named('mxf_val'), domain='FACE')
    geo = nb.store(geo, 'mx_kick', nb.named('mxf_hit'), domain='FACE')
    geo = _drop_attr(nb, geo, 'mxf_a', 'mxf_d', 'mxf_end', 'mxf_id', 'mxf_beta', 'mxf_size', 'mxf_n', 'mxf_glow',
                     'mxf_val', 'mxf_hit', 'mxf_tip')
    # (Corners: the tunnel, corridor or field bent round the square loop as seen from your place on it)
    bend = nb.mul(g.socket('Corners'), nb.sub(1.0, s_sph))
    geo = _bend_up(nb, geo, cam_s, stl, g.socket('CornerR'), bend, g.socket('TurnUp'))
    nb.link(_set_mat(nb, geo, g), g.out_socket('Geometry'))
    _defaults(g, t)
    return t


# ------------------------------------------------------------------------------------ MX HoloCorners
@_builder('MX HoloCorners')
def build_holo_corners():
    """Bad Normals' projector hologram turned into a corridor you fly down: the picture's slices of light (his poster,
    or yours) stood across the way as square frames - the picture's middle cut out so you see through to the next -
    one every Spacing, flying at you for ever, the scan bands running down them, glitching sideways and splitting red
    and blue on the snare, flickering on the kick, each frame its band's brightness; with Corners the corridor turns a
    sharp 90 degrees on the beat (Ring Corners' loop). Pure light (Hologram Slices surface)."""
    t = new_tree('MX HoloCorners')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: each frame its band, the near ones the lows', 'The hits that flicker the frames',
                   'The waveform (unused)')
    g.panel('Frames')
    g.inp('Your Picture', 'IMAGE', key='YourPic', description='The picture thrown (empty: his poster)')
    g.inp('Picture', 'IMAGE', key='Poster', description='His poster (made when the Look is built)')
    g.inp('Size', 'FLOAT', 2.4, 0.1, 100.0, subtype='DISTANCE', description='Half the corridor\'s width: a frame\'s '
          'half size')
    g.inp('Border', 'FLOAT', 0.3, 0.02, 1.0, subtype='FACTOR', description='How much of the picture each frame keeps '
          'round its edge (1: the whole picture)')
    g.inp('Frames', 'INT', 48, 2, 400, description='Frames down the corridor')
    g.inp('Spacing', 'FLOAT', 0.7, 0.02, 20.0, subtype='DISTANCE', description='From one frame to the next')
    g.inp('Pixels', 'INT', 64, 8, 400, description='Pixels across a frame (the picture\'s detail)')
    g.inp('Near End', 'FLOAT', -1.0, -1000.0, 1000.0, subtype='DISTANCE', key='Near', description='Where the nearest '
          'frame is')
    g.inp('Picture Roll', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='PicRoll', description='0: every frame the '
          'whole picture; 1: the picture laid down the corridor - each frame shows the next strip of it')
    g.panel('Motion')
    g.inp('Speed (frames per beat)', 'FLOAT', 2.0, -16.0, 16.0, key='Speed', description='How fast you fly')
    g.inp('Ease', 'FLOAT', 1.0, 1.0, 8.0, description='1: an even glide; higher: a surge on each beat, then a hold')
    g.inp('Glitch', 'FLOAT', 0.04, 0.0, 1.0, description='The picture sheared sideways by a noise, always')
    g.inp('Snare Glitch', 'FLOAT', 0.25, 0.0, 2.0, key='SGlitch', description='How much more on the snare')
    g.inp('Fringe', 'FLOAT', 0.006, 0.0, 0.2, description='The red / blue split at the edges')
    g.inp('Scan Speed', 'FLOAT', 0.6, -10.0, 10.0, key='Scan', description='How fast the scan bands run down the '
          'corridor (faster on the kick)')
    g.inp('Bass Swell', 'FLOAT', 0.08, 0.0, 2.0, key='Swell', description='How much the bass widens the frames')
    _corner_inputs(g)
    g.panel('Light')
    _glow_inputs(g, hit=0.8, rest=0.7, band=0.6)
    g.inp('Fade (m)', 'FLOAT', 22.0, 0.5, 1000.0, subtype='DISTANCE', key='Fade', description='How quickly the far '
          'frames fade')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Hologram Slices: pure light in the picture\'s colours, see-through')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, _w = _menus(nb, g)
    hit = _hitnow(nb, g, C, react)
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    snare = nb.math('MINIMUM', _smooth(nb, C, 'ch_snare'), 1.5)
    bass = _bass_avg(nb, C)
    tsec = nb.div(C.frame, g.socket('FPS'))
    sp_ = g.socket('Spacing')
    cam_s, stl = _flight(nb, g, C, sp_)
    travel = nb.div(cam_s, sp_)
    fl = nb.math('FLOOR', travel)
    fr = nb.sub(travel, fl)
    S = g.socket('Size')
    NF = g.socket('Frames')
    px_ = g.socket('Pixels')
    # the picture: his poster or yours, its aspect
    yinfo = nb.node('GeometryNodeImageInfo', inputs={'Image': g.socket('YourPic')})
    yours = _gt(nb, yinfo.outputs['Width'], 0.5)
    # ---- one frame: a grid across the way (x across, z up), its middle cut out; the picture's place on it (mxh_uv)
    sl = nb.node('GeometryNodeMeshGrid', {'Size X': 1.0, 'Size Y': 1.0, 'Vertices X': px_,
                                          'Vertices Y': px_}).outputs['Mesh']
    gx, gy, _gz = nb.sep(nb.position())
    sl = _storev(nb, sl, 'mxh_uv', nb.xyz(nb.add(gx, 0.5), nb.add(gy, 0.5), 0.0))
    hole = nb.mul(nb.sub(1.0, g.socket('Border')), 0.5)
    inner = nb.mul(_lt(nb, nb.math('ABSOLUTE', gx), hole), _lt(nb, nb.math('ABSOLUTE', gy), hole))
    sl = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'FACE', 'mode': 'ALL'},
                 inputs={'Geometry': sl, 'Selection': inner}).outputs[0]
    sl = _setpos(nb, sl, pos=nb.xyz(gx, 0.0, gy))
    # ---- the frames, one every Spacing, flying at you; each keeps its own number as it flies
    lp = _pts(nb, NF)
    k = nb.index()
    y = nb.madd(nb.sub(k, fr), sp_, g.socket('Near'))
    fid = nb.add(k, fl)
    lp = _setpos(nb, lp, pos=nb.xyz(0.0, y, 0.0))
    near = nb.math('MAXIMUM', nb.sub(y, g.socket('Near')), 0.0)
    slot = nb.div(near, sp_)
    ends = nb.mul(nb.map_range(slot, nb.mul(NF, 0.8), nb.sub(NF, 1.0), 1.0, 0.0, interp='SMOOTHSTEP'),
                  nb.map_range(slot, 0.0, 1.5, 0.0, 1.0, interp='SMOOTHSTEP'))
    fade = nb.mul(nb.math('EXPONENT', nb.div(nb.mul(near, -1.0), nb.math('MAXIMUM', g.socket('Fade'), 0.01))), ends)
    g01 = nb.clamp(nb.div(slot, nb.math('MAXIMUM', NF, 1.0)))
    lvl = _lvl(nb, g, _spec_smooth(nb, g, C, src, nb.mul(g01, nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.8))))
    flick = nb.madd(nb.math('MAXIMUM', kick, hit), g.socket('HitGlow'), nb.add(g.socket('Rest'),
                                                                              nb.mul(lvl, g.socket('BandGlow'))))
    lp = nb.store(nb.store(lp, 'mxh_g', g01), 'mx_glow', nb.mul(nb.mul(flick, fade), _dropg(nb, g, C)))
    lp = nb.store(lp, 'mxh_id', fid)
    wide = nb.mul(nb.mul(S, 2.0), nb.madd(nb.math('MINIMUM', bass, 1.5), g.socket('Swell'), 1.0))
    geo = _realize(nb, _inst(nb, lp, sl, scale=nb.xyz(wide, 1.0, wide)))
    nb.next_col()
    # ---- the picture at each pixel: sheared by the glitch noise, split red / blue at the edges; with Picture Roll
    # the picture laid down the corridor (each frame the next strip of it)
    uv = nb.named('mxh_uv', 'FLOAT_VECTOR')
    ux, uy, _uz = nb.sep(uv)
    fidn = nb.named('mxh_id')
    gn = _noise(nb, nb.xyz(nb.mul(ux, 1.0), nb.mul(uy, 15.0), nb.add(nb.mul(tsec, 2.0), nb.mul(fidn, 0.37))), 1.82,
                2.0).outputs['Fac']
    shear = nb.mul(nb.map_range(gn, 0.615, 0.7, 0.0, 1.0), nb.add(g.socket('Glitch'),
                                                                   nb.mul(snare, g.socket('SGlitch'))))
    u2 = nb.sub(ux, shear)
    v2 = nb.math('FRACT', nb.add(uy, nb.mul(nb.mul(fidn, 0.031), g.socket('PicRoll'))))
    fr_ = nb.mul(g.socket('Fringe'), nb.madd(snare, 3.0, 1.0))

    def pic(du, dv):
        q = nb.xyz(nb.add(u2, du), nb.add(v2, dv), 0.0)
        a, _al = _img(nb, g.socket('YourPic'), q)
        b, _bl = _img(nb, g.socket('Poster'), q)
        return nb.switch('VECTOR', yours, b, a)
    cr, _cg, _cb = nb.sep(pic(fr_, fr_))
    _ar, cgg, _ab = nb.sep(pic(0.0, 0.0))
    _br, _bg, cbb = nb.sep(pic(nb.mul(fr_, -1.0), nb.mul(fr_, -1.0)))
    col = nb.xyz(cr, cgg, cbb)
    # his scan bands: a saw down the corridor, running on (faster on the kick)
    scan = nb.math('FRACT', nb.sub(nb.mul(nb.named('mxh_g'), 9.0), nb.mul(tsec, nb.mul(g.socket('Scan'),
                                                                                         nb.madd(kick, 1.0, 1.0)))))
    band_m = nb.madd(scan, 0.6, 0.4)
    inside = nb.mul(_gt(nb, u2, 0.0), _lt(nb, u2, 1.0))
    geo = _storev(nb, geo, 'mx_col', nb.vmath('SCALE', col, scale=nb.mul(band_m, inside)))
    geo = _store_all(nb, geo, nb.clamp(lvl), 0.0, nb.named('mxh_g'), hit)
    geo = nb.store(geo, 'mx_part', 0.0)
    geo = _drop_attr(nb, geo, 'mxh_uv', 'mxh_g', 'mxh_id')
    # (Corners: the corridor bent round the square loop as seen from your place on it)
    geo = _bend_up(nb, geo, cam_s, stl, g.socket('CornerR'), g.socket('Corners'), g.socket('TurnUp'))
    nb.link(_set_mat(nb, geo, g), g.out_socket('Geometry'))
    _defaults(g, t)
    return t
