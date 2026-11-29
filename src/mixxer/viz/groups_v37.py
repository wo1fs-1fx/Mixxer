"""v37 groups: Bad Normals' shots as audio-reactive Looks (round 11 of the review: "can u do the same thing but with
these bad normal presets"). Closed-form geometry nodes only: every frame is worked out from the frame number and the
song's channels, nothing simulated or run while it plays. His values from his tutorials (the Bad Normals skill's
technique notes); the stand-ins for his downloaded assets (the hand, the monkey, the poster) are made once
(bakes_v37).

  MX KaleidoCity    his 3D kaleidoscope: a city (or monkeys) copied round the middle, each copy cut to its wedge
  MX Julia4D        his 4D quaternion Julia fractal: the set sampled into a grid and meshed, his AO bands
  MX SdfMorph       his "morph anything into anything": two shapes as distance fields, blended
  MX LayeredType    his layered type: text on dozens of bigger coloured copies, opening and closing
  MX TextTrail      his text trails: letters flying round on rainbow trails of themselves
  MX GradientArt    his 2D-looking gradient art: capsules of gradient light in columns
  MX GlassFlower    his luminous glass flower: a glass flower glowing from its heart
  MX HoloProjector  his projector hologram: a picture thrown through the air as slices of light
  MX ShockVolume    his volumetric shockwave: a twisted dome of light launched on the kick
  MX Symbiote       his symbiote tentacles: black goo reaching from one shape to another
"""
import math

from .groups import Ctx, _join, _menu_default, data_inputs  # noqa: F401
from .groups_art import _rand, _store_all
from .groups_v26 import _mirror_band, _stepped  # noqa: F401
from .groups_v27a import _spec_smooth
from .groups_v29b import _at_t, _bass_avg, _smooth  # noqa: F401
from .groups_v35 import _drop_attr, _glow_inputs, _hitnow, _lvl, _menus, _source_inputs  # noqa: F401
from .groups_v36 import _and, _dropg, _gt, _img, _inst, _lt, _noise, _pts, _realize, _setpos, _sq, _storev, \
    _white  # noqa: F401
from .nodes import NB, Iface, new_tree

V37_VERSION = 1
V38_CHANGED = {'MX Julia4D': 2, 'MX LayeredType': 2, 'MX HoloProjector': 2, 'MX KaleidoCity': 2,
               'MX Symbiote': 2}         # (v38, round 11: the groups changed since v37)
TAU = 2.0 * math.pi
BUILDERS = {}


def _defaults(g, t, version=V37_VERSION):
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'WSource', 'Mix')
    t['mx_version'] = V38_CHANGED.get(t.name, version)


def _builder(name):
    def deco(fn):
        BUILDERS[name] = fn
        fn.version = V38_CHANGED.get(name, V37_VERSION)
        return fn
    return deco


def _rot_e(nb, x, y, z):
    return nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(x, y, z)}).outputs[0]


def _rot_aa(nb, axis, angle):
    return nb.node('FunctionNodeAxisAngleToRotation', {'Axis': axis, 'Angle': angle}).outputs[0]


def _xform(nb, geo, loc=None, rot=None, scale=None):
    ins = {'Geometry': geo}
    if loc is not None:
        ins['Translation'] = loc
    if rot is not None:
        ins['Rotation'] = rot
    if scale is not None:
        ins['Scale'] = scale
    return nb.node('GeometryNodeTransform', ins).outputs[0]


def _obj_geo(nb, obj, relative=False):
    oi = nb.node('GeometryNodeObjectInfo', props={'transform_space': 'RELATIVE' if relative else 'ORIGINAL'},
                 inputs={'Object': obj, 'As Instance': False})
    return _realize(nb, oi.outputs['Geometry'])


def _set_mat(nb, geo, g):
    return nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket('Material')}).outputs[0]


def _field_grid(nb, topo, field, name='Density'):
    """Field to Grid on a topology: the field worked out at every voxel -> its grid."""
    n = nb.node('GeometryNodeFieldToGrid', props={'data_type': 'FLOAT'})
    n.grid_items.new('FLOAT', name)
    nb.link(topo, n.inputs['Topology'])
    nb.set(n, name, field)
    return n.outputs[name]


def _cube_topo(nb, lo, hi, res):
    return nb.node('GeometryNodeCubeGridTopology', {'Bounds Min': lo, 'Bounds Max': hi, 'Resolution X': res,
                                                    'Resolution Y': res, 'Resolution Z': res}).outputs['Topology']


def _hit_glow(nb, g, C, lvl, hit):
    return nb.mul(nb.add(nb.madd(lvl, g.socket('BandGlow'), g.socket('Rest')), nb.mul(hit, g.socket('HitGlow'))),
                  _dropg(nb, g, C))


# ------------------------------------------------------------------------------------ MX KaleidoCity
@_builder('MX KaleidoCity')
def build_kaleido_city():
    """Bad Normals' 3D kaleidoscope (his City / Monkey Fractal presets): the master - a city of stone blocks with
    onion-domed towers, or a few monkeys - copied Copies times round the middle, each copy shown only in its own
    wedge (the Kaleido surface cuts it: mxk_k, mxk_n, mxk_turn), so the wedges join into one rosette. Fold spins the
    master about its own tangent axis (his Monkey Fractal 171 degrees), Push moves it out. The city flows out through
    the wedges on the beat (the rosette blooms), the whole turns a step on each beat, the bass folds it further, the
    kick pulses it; every block's windows lit by its band."""
    t = new_tree('MX KaleidoCity')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: each block\'s windows its band (by how far out it stands)', 'The hits that pulse '
                   'the rosette and flash the windows', 'The waveform (unused)')
    g.panel('Kaleidoscope')
    g.inp('Copies', 'INT', 6, 2, 32, description='Wedges round the middle (Bad Normals: 6 his Hex City, 12 his Flat '
          'Mandala, 5 / 8 his monkey Pentagon / Octagon)')
    g.inp('Pieces', 'INT', 0, 0, 1, description='0 his city; 1 his monkeys')
    g.inp('Radius', 'FLOAT', 3.0, 0.2, 100.0, subtype='DISTANCE', description='How far out the city reaches')
    g.inp('Blocks', 'INT', 150, 1, 2000, description='Blocks in the city (his: 150)')
    g.inp('Towers', 'FLOAT', 0.22, 0.0, 1.0, subtype='FACTOR', description='The share of blocks that are towers with '
          'onion domes')
    g.inp('Height', 'FLOAT', 0.9, 0.01, 50.0, subtype='DISTANCE', description='The tallest block')
    g.inp('Monkeys', 'INT', 3, 1, 12, description='Monkeys out along the wedge (Pieces 1)')
    g.inp('Monkey Size', 'FLOAT', 0.75, 0.01, 20.0, subtype='DISTANCE', key='MSize')
    g.inp('Fold', 'FLOAT', 0.0, -3.2, 3.2, subtype='ANGLE', description='The master spun about its tangent axis (his '
          'Monkey Fractal: 171 degrees)')
    g.inp('Push', 'FLOAT', 0.0, -10.0, 10.0, subtype='DISTANCE', description='The master moved out (his: 0.4)')
    g.inp('Piece Object', 'OBJECT', key='Piece', description='The monkey (Pieces 1): any object')
    g.inp('Your Object', 'OBJECT', key='YourObj', description='v38 (round 11: "can u ensure users can put their own '
          'objects in"): a model of yours in place of the monkey (Pieces 1) - centred and sized like it')
    g.inp('Monkey From', 'FLOAT', 0.6, 0.0, 4.0, key='MFrom', description='v38: where the first monkey sits out along '
          'the wedge, in monkey places (0: on the middle - one monkey there makes his compact rosette)')
    g.inp('Face Up', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', key='FaceUp', description='v38: 1 the monkeys look up '
          'at you; 0 the tops of their heads do (his smooth rosette)')
    g.inp('Monkey Turn', 'FLOAT', 0.0, -6.3, 6.3, subtype='ANGLE', key='MTurn', description='v38: the monkeys turned '
          'about the up axis (which side of the head the wedge cuts)')
    g.inp('Random Turn', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', key='RandTurn', description='v38: how much each '
          'monkey is turned its own way (0: all alike)')
    g.inp('Smooth Piece', 'INT', 0, 0, 3, key='SmoothPiece', description='v38: subdivision of the monkey (his is '
          'smooth); your own object is left as it is')
    g.panel('Motion')
    g.inp('Flow', 'FLOAT', 0.12, -10.0, 10.0, subtype='DISTANCE', description='How far the city flows out through the '
          'wedges each beat (the rosette blooming)')
    g.inp('Beat Turn', 'FLOAT', 0.25, -4.0, 4.0, key='BeatTurn', description='How far the rosette turns on each beat (a '
          'share of a wedge, eased)')
    g.inp('Bass Fold', 'FLOAT', 0.25, -3.2, 3.2, subtype='ANGLE', key='BassFold', description='How much further the '
          'bass folds the master')
    g.inp('Kick Pulse', 'FLOAT', 0.05, 0.0, 1.0, key='KickPulse', description='How much the kick swells the rosette')
    g.inp('Spin', 'FLOAT', 0.0, -20.0, 20.0, description='Monkeys: turns a bar about their own axis')
    g.panel('Light')
    _glow_inputs(g, hit=1.2, rest=0.25, band=1.4)
    g.inp('Windows', 'FLOAT', 0.4, 0.0, 1.0, subtype='FACTOR', description='The share of the windows that light')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Kaleido: stone blocks, gilded domes, white monkeys - each copy cut to '
          'its wedge')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, _w = _menus(nb, g)
    seed = g.socket('Seed')
    n = g.socket('Copies')
    R = g.socket('Radius')
    hit = _hitnow(nb, g, C, react)
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    bass = _bass_avg(nb, C)
    beat = _smooth(nb, C, 'ch_beat')
    bar = _smooth(nb, C, 'ch_bar')
    city = nb.compare('LESS_THAN', g.socket('Pieces'), 0.5)
    # ---- the city: blocks over the master's wedge and a margin (x 0..R, y +-0.85R), flowing out and wrapping
    NBk = g.socket('Blocks')
    bp = _pts(nb, NBk)
    i = nb.index()
    x0 = _rand(nb, 0.0, 1.0, i, nb.add(seed, 1))
    y0 = _rand(nb, -0.85, 0.85, i, nb.add(seed, 2))
    flow = nb.mul(_stepped(nb, beat, 2.0), g.socket('Flow'))
    xx = nb.mul(nb.math('FRACT', nb.add(x0, nb.div(flow, nb.math('MAXIMUM', R, 0.01)))), R)
    w_ = nb.mul(_rand(nb, 0.12, 0.34, i, nb.add(seed, 3)), nb.div(R, 3.0))
    d_ = nb.mul(_rand(nb, 0.12, 0.34, i, nb.add(seed, 4)), nb.div(R, 3.0))
    tw = nb.compare('LESS_THAN', _rand(nb, 0.0, 1.0, i, nb.add(seed, 5)), g.socket('Towers'))
    hh = nb.mul(g.socket('Height'), nb.madd(nb.math('POWER', _rand(nb, 0.0, 1.0, i, nb.add(seed, 6)), 1.6), 0.85,
                                            0.15))
    hh = nb.switch('FLOAT', tw, hh, nb.mul(hh, 1.35))
    # (blocks near the outer edge grow out of the ground as they flow in, sink as they wrap: no pop)
    edge = nb.mul(nb.map_range(nb.div(xx, R), 0.0, 0.06, 0.0, 1.0), nb.map_range(nb.div(xx, R), 0.9, 1.0, 1.0, 0.0))
    hh = nb.mul(hh, edge)
    bp = _setpos(nb, bp, pos=nb.xyz(xx, nb.mul(y0, R), 0.0))
    lvl = _lvl(nb, g, _spec_smooth(nb, g, C, src, nb.mul(nb.div(xx, R), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.8))))
    glow = _hit_glow(nb, g, C, lvl, hit)
    bp = nb.store(nb.store(bp, 'mx_glow', glow), 'mx_rid', nb.float_to_int(i), data_type='INT')
    bp = _storev(nb, bp, 'mxk_dim', nb.xyz(nb.switch('FLOAT', tw, w_, nb.mul(w_, 0.55)),
                                           nb.switch('FLOAT', tw, d_, nb.mul(w_, 0.55)), hh))
    bp = nb.store(bp, 'mx_u', nb.div(xx, R))
    cube = nb.node('GeometryNodeMeshCube', {'Size': (1.0, 1.0, 1.0)}).outputs['Mesh']
    cube = _xform(nb, cube, loc=(0.0, 0.0, 0.5))
    cube = _storev(nb, cube, 'mxk_c', nb.position())
    blocks = _realize(nb, _inst(nb, bp, cube, scale=nb.named('mxk_dim', 'FLOAT_VECTOR')))
    blocks = nb.store(blocks, 'mx_part', 0.0)
    # towers' onion domes: a sphere swelling out over the tower top and drawn up to a point, a thin spire on it
    tp = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT', 'mode': 'ALL'},
                 inputs={'Geometry': bp, 'Selection': nb.math('SUBTRACT', 1.0, tw)}).outputs[0]
    _dx, _dy, dz = nb.sep(nb.named('mxk_dim', 'FLOAT_VECTOR'))
    dw, _dd, _dh = nb.sep(nb.named('mxk_dim', 'FLOAT_VECTOR'))
    tp = _setpos(nb, tp, offset=nb.xyz(0.0, 0.0, dz))
    dome = nb.node('GeometryNodeMeshUVSphere', {'Segments': 16, 'Rings': 10, 'Radius': 1.0}).outputs['Mesh']
    dx_, dy_, dz_ = nb.sep(nb.position())
    onion = nb.mul(nb.math('POWER', nb.math('MAXIMUM', dz_, 0.0), 2.0), 0.85)        # (drawn in toward the top)
    dome = _setpos(nb, dome, pos=nb.xyz(nb.mul(dx_, nb.sub(1.0, onion)), nb.mul(dy_, nb.sub(1.0, onion)),
                                        nb.madd(dz_, 1.25, 0.55)))
    dome = _storev(nb, dome, 'mxk_c', (0.0, 0.0, 0.0))
    domes = _realize(nb, _inst(nb, tp, dome, scale=nb.xyz(nb.mul(dw, 0.95), nb.mul(dw, 0.95), nb.mul(dw, 0.95))))
    domes = nb.store(domes, 'mx_part', 1.0)
    citygeo = _join(nb, blocks, domes)
    # ---- the monkeys: out along the wedge, each turned its own way, spinning
    NM = g.socket('Monkeys')
    mp = _pts(nb, NM)
    mi = nb.index()
    mx = nb.mul(nb.div(nb.add(mi, g.socket('MFrom')), nb.math('MAXIMUM', NM, 1.0)), R)
    mp = _setpos(nb, mp, pos=nb.xyz(mx, 0.0, 0.0))
    mlvl = _lvl(nb, g, _spec_smooth(nb, g, C, src, nb.mul(nb.div(mx, R), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.8))))
    mp = nb.store(nb.store(mp, 'mx_glow', _hit_glow(nb, g, C, mlvl, hit)), 'mx_u', nb.div(mx, R))
    rt = g.socket('RandTurn')
    mrot = _rot_e(nb, nb.madd(_rand(nb, -0.5, 0.5, mi, nb.add(seed, 21)), rt,             # (faces up, or its top)
                              nb.mul(g.socket('FaceUp'), -math.pi / 2.0)),
                  nb.mul(_rand(nb, -0.4, 0.4, mi, nb.add(seed, 22)), rt),
                  nb.add(nb.madd(_rand(nb, 0.0, TAU, mi, nb.add(seed, 23)), rt, g.socket('MTurn')),
                         nb.mul(nb.mul(bar, g.socket('Spin')), TAU)))
    msz = nb.mul(g.socket('MSize'), nb.madd(nb.math('MINIMUM', mlvl, 1.0), 0.25, 0.85))
    monkey = _obj_geo(nb, g.socket('Piece'))
    monkey = nb.node('GeometryNodeSubdivisionSurface', {'Mesh': monkey, 'Level': g.socket('SmoothPiece')}).outputs[0]
    # (v38: your own object - centred on its bounds and sized so its longest side is the monkey's 2.7)
    yo = _obj_geo(nb, g.socket('YourObj'))
    ybb = nb.node('GeometryNodeBoundBox', {'Geometry': yo})
    ylo, yhi = ybb.outputs['Min'], ybb.outputs['Max']
    ydx, ydy, ydz = nb.sep(nb.vmath('SUBTRACT', yhi, ylo))
    ysc = nb.div(2.7, nb.math('MAXIMUM', nb.math('MAXIMUM', nb.math('MAXIMUM', ydx, ydy), ydz), 1e-4))
    yo = _xform(nb, _xform(nb, yo, loc=nb.vmath('SCALE', nb.vmath('ADD', ylo, yhi), scale=-0.5)),
                scale=nb.xyz(ysc, ysc, ysc))
    ycount = nb.node('GeometryNodeAttributeDomainSize', props={'component': 'MESH'},
                     inputs={'Geometry': yo}).outputs['Point Count']
    monkey = nb.switch('GEOMETRY', _gt(nb, ycount, 0.5), monkey, yo)
    monkey = _storev(nb, monkey, 'mxk_c', (0.0, 0.0, 0.0))
    monkeys = _realize(nb, _inst(nb, mp, monkey, rot=mrot, scale=nb.xyz(msz, msz, msz)))
    monkeys = nb.store(monkeys, 'mx_part', 2.0)
    master = nb.switch('GEOMETRY', city, monkeys, citygeo)
    # ---- fold and push: the master spun about its tangent axis (y), moved out along x
    fold = nb.add(g.socket('Fold'), nb.mul(nb.math('MINIMUM', bass, 1.5), g.socket('BassFold')))
    master = _xform(nb, master, loc=nb.xyz(g.socket('Push'), 0.0, 0.0), rot=_rot_e(nb, fold, 0.0, 0.0))
    nb.next_col()
    # ---- the copies, each cut to its wedge by the surface; the rosette turned a share of a wedge on each beat
    turn = nb.mul(nb.mul(_stepped(nb, beat, 3.0), g.socket('BeatTurn')), nb.div(TAU, nb.math('MAXIMUM', n, 1.0)))
    cp = _pts(nb, n)
    ck = nb.index()
    cp = nb.store(nb.store(cp, 'mxk_k', ck), 'mxk_n', n)
    pulse = nb.madd(nb.math('MAXIMUM', kick, hit), g.socket('KickPulse'), 1.0)
    crot = _rot_e(nb, 0.0, 0.0, nb.add(nb.mul(ck, nb.div(TAU, nb.math('MAXIMUM', n, 1.0))), turn))
    geo = _realize(nb, _inst(nb, cp, master, rot=crot, scale=nb.xyz(pulse, pulse, pulse)))
    geo = nb.store(geo, 'mxk_turn', turn)
    geo = _store_all(nb, geo, nb.clamp(nb.madd(hit, 0.5, 0.2)), 0.0, nb.named('mx_u'), hit)
    geo = nb.store(geo, 'mx_win', g.socket('Windows'))
    nb.link(_set_mat(nb, geo, g), g.out_socket('Geometry'))
    _defaults(g, t)
    return t


# ------------------------------------------------------------------------------------ MX Julia4D
def _julia(nb, p, w, c, iters):
    """His quaternion Julia set: z = (x; y, z, w), z' = (x^2 - |v|^2 + cx; 2 x v + c_v), from z0 = (P, W) -> |z_N|
    (clamped each step so nothing runs off to infinity)."""
    x, y, z = nb.sep(p)
    q = [x, y, z, w]
    cx, cy, cz, cw = c
    for _k in range(iters):
        a, b, c_, d = q
        v2 = nb.add(nb.add(_sq(nb, b), _sq(nb, c_)), _sq(nb, d))
        a2 = nb.add(nb.sub(_sq(nb, a), v2), cx)
        tx = nb.mul(a, 2.0)
        q = [nb.clamp(a2, -1e4, 1e4), nb.clamp(nb.madd(tx, b, cy), -1e4, 1e4),
             nb.clamp(nb.madd(tx, c_, cz), -1e4, 1e4), nb.clamp(nb.madd(tx, d, cw), -1e4, 1e4)]
    a, b, c_, d = q
    return nb.math('SQRT', nb.add(nb.add(_sq(nb, a), _sq(nb, b)), nb.add(_sq(nb, c_), _sq(nb, d))))


@_builder('MX Julia4D')
def build_julia_4d():
    """Bad Normals' 4D Julia fractal (his c = (0, 0.73, 0), 9 iterations, the set where |z_N| stays under 1 - his
    ramp white at 0, black at 1, cut at 0.1): sampled at every voxel of a cube grid (Field to Grid) and meshed (Grid to
    Mesh); his AO into Constant bands on the surface (the Julia surface). The music moves the constant round a slow
    loop (the set morphing - Drift a bar, the bass pushing it further), slides the 3D slice through the 4th dimension
    on the beat (Slice W), the kick swells it (the cut lowered); the whole turning slowly."""
    t = new_tree('MX Julia4D')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: the surface\'s glow by height', 'The hits that swell the set',
                   'The waveform (unused)')
    g.panel('Fractal')
    g.inp('Resolution', 'INT', 128, 16, 256, description='Voxels across twice the Size (his 256: the time goes with the '
          'cube of it)')
    g.inp('Size', 'FLOAT', 1.5, 0.1, 10.0, description='The box it is sampled in, either way (his +-1.5)')
    g.inp('Box Shape', 'VECTOR', (0.95, 0.6, 0.8), key='BoxShape', description='The box\'s reach each way along x, y '
          'and z (x the Size): his set is flat along y, so a box its shape needs half the voxels for the same detail '
          '(1, 1, 1 for a constant of your own)')
    g.inp('Min Piece', 'INT', 40, 0, 100000, key='MinPiece', description='Loose bits of the surface with fewer points '
          'than this left out (the specks a coarse grid leaves round the set)')
    g.inp('Smooth', 'INT', 1, 1, 6, description='v38: how many times the field is evened over its neighbours before '
          'it is meshed (his surface smooth, not stepped by the voxels)')
    g.inp('Scale', 'FLOAT', 1.0, 0.01, 100.0, description='The mesh\'s size against the fractal\'s')
    g.inp('Iterations', 'INT', 9, 1, 16, description='Steps of z\' = z^2 + c (his: 9)')
    g.inp('C', 'VECTOR', (0.0, 0.73, 0.0), description='The constant\'s x, y, z (his: 0, 0.73, 0)')
    g.inp('C W', 'FLOAT', 0.0, -2.0, 2.0, key='CW', description='The constant\'s 4th part')
    g.inp('Slice W', 'FLOAT', 0.0, -2.0, 2.0, key='W', description='Where the 3D slice cuts the 4th dimension')
    g.inp('Cut', 'FLOAT', 0.1, 0.0, 1.0, description='His threshold (on 1 - |z|)')
    g.panel('Motion')
    g.inp('Drift', 'FLOAT', 0.05, 0.0, 1.0, description='How far the constant wanders round its loop (a loop every 8 '
          'bars): the set morphing')
    g.inp('Bass Morph', 'FLOAT', 0.06, 0.0, 1.0, key='BassMorph', description='How much further the bass pushes it')
    g.inp('Beat Slice', 'FLOAT', 0.04, -1.0, 1.0, key='BeatSlice', description='How far the slice moves through the '
          '4th dimension each beat (eased, back and forth over 8 beats)')
    g.inp('Kick Swell', 'FLOAT', 0.06, 0.0, 1.0, key='KickSwell', description='How much the kick lowers the cut (the '
          'set swells)')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.02, -4.0, 4.0, key='Spin')
    g.panel('Light')
    _glow_inputs(g, hit=0.8, rest=0.0, band=0.6)
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Julia: his AO in Constant bands, black and white')
    g.inp('AO Width', 'INT', 3, 1, 32, key='AOWidth', description='How far round each point his AO looks (voxels)')
    g.inp('AO Base', 'FLOAT', 0.15, 0.0, 2.0, key='AOBase', description='The fill a lone sheet of the set gives itself '
          '(no shade below it)')
    g.inp('AO Gain', 'FLOAT', 2.0, 0.0, 20.0, key='AOGain', description='How dark the fill beyond that makes it')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, _w = _menus(nb, g)
    hit = _hitnow(nb, g, C, react)
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    bass = _bass_avg(nb, C)
    beat = _smooth(nb, C, 'ch_beat')
    bar = _smooth(nb, C, 'ch_bar')
    S = g.socket('Size')
    res = g.socket('Resolution')
    bx, by, bz = nb.sep(nb.vmath('SCALE', nb.vmath('MAXIMUM', g.socket('BoxShape'), (0.05, 0.05, 0.05)), scale=S))
    vox = nb.div(nb.mul(S, 2.0), nb.math('MAXIMUM', res, 4.0))           # (a voxel: twice the Size over Resolution)

    def _rn(b):
        return nb.math('MAXIMUM', nb.math('CEIL', nb.div(nb.mul(b, 2.0), vox)), 4.0)
    topo = nb.node('GeometryNodeCubeGridTopology', {
        'Bounds Min': nb.xyz(nb.mul(bx, -1.0), nb.mul(by, -1.0), nb.mul(bz, -1.0)), 'Bounds Max': nb.xyz(bx, by, bz),
        'Resolution X': _rn(bx), 'Resolution Y': _rn(by), 'Resolution Z': _rn(bz)}).outputs['Topology']
    ang = nb.mul(bar, TAU / 8.0)
    amp = nb.madd(nb.math('MINIMUM', bass, 1.5), g.socket('BassMorph'), g.socket('Drift'))
    cx_, cy_, cz_ = nb.sep(g.socket('C'))
    cvec = (nb.madd(nb.math('COSINE', ang), amp, cx_), nb.madd(nb.math('SINE', nb.mul(ang, 2.0)), nb.mul(amp, 0.5), cy_),
            nb.madd(nb.math('SINE', ang), amp, cz_), g.socket('CW'))
    sl = nb.mul(nb.math('SINE', nb.mul(_stepped(nb, beat, 2.0), TAU / 8.0)), nb.mul(g.socket('BeatSlice'), 4.0))
    wv = nb.add(g.socket('W'), sl)
    zmag = _julia(nb, nb.position(), wv, cvec, 9)
    dens = nb.sub(1.0, zmag)
    cut = nb.sub(g.socket('Cut'), nb.mul(nb.math('MAXIMUM', kick, hit), g.socket('KickSwell')))
    # (two grids from the one pass: the set's density, and how full of it each voxel is - for his AO)
    f2g = nb.node('GeometryNodeFieldToGrid', props={'data_type': 'FLOAT'})
    f2g.grid_items.new('FLOAT', 'Density')
    f2g.grid_items.new('FLOAT', 'Fill')
    nb.link(topo, f2g.inputs['Topology'])
    nb.set(f2g, 'Density', nb.clamp(dens, -1.0, 1.0))
    nb.set(f2g, 'Fill', nb.clamp(nb.mul(nb.sub(dens, cut), 4.0)))
    grid = f2g.outputs['Density']
    # (v38, round 11: "something looks off with this" - its surface ragged with voxel spikes, his smooth: the field,
    # clamped to -1 .. 1 so the escaped points far outside can't pull it down, evened over its neighbours Smooth times
    # before it is meshed)
    grid = nb.node('GeometryNodeGridMean', props={'data_type': 'FLOAT'},
                   inputs={'Grid': grid, 'Width': 1, 'Iterations': nb.math('MAXIMUM', g.socket('Smooth'),
                                                                               1.0)}).outputs[0]
    mesh = nb.node('GeometryNodeGridToMesh', {'Grid': grid, 'Threshold': cut, 'Adaptivity': 0.0}).outputs['Mesh']
    # (the specks: loose bits with fewer points than Min Piece left out)
    isl = nb.out(nb.node('GeometryNodeInputMeshIsland'), 'Island Index')
    cnt = nb.node('GeometryNodeAccumulateField', props={'data_type': 'FLOAT', 'domain': 'POINT'},
                  inputs={'Value': 1.0, 'Group ID': isl}).outputs['Total']
    mesh = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT'},
                   inputs={'Geometry': mesh, 'Selection': nb.compare('LESS_THAN', cnt, g.socket('MinPiece'))}).outputs[0]
    mesh = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': mesh}).outputs[0]
    nb.next_col()
    # (his AO, from the set itself - EEVEE's AO node sees only the screen and leaves his bands out: how full of the set
    # the space just off each point is - the Fill grid blurred, sampled out along the normal at two distances, less
    # what a lone sheet would give itself)
    blur = nb.node('GeometryNodeGridMean', props={'data_type': 'FLOAT'},
                   inputs={'Grid': f2g.outputs['Fill'], 'Width': g.socket('AOWidth'), 'Iterations': 2}).outputs[0]
    nrm = nb.node('GeometryNodeInputNormal').outputs[0]
    pos = nb.position()
    occ = None
    for dist in (1.5, 3.5):
        q = nb.vmath('ADD', pos, nb.vmath('SCALE', nrm, scale=nb.mul(vox, dist)))
        sv = nb.node('GeometryNodeSampleGrid', props={'data_type': 'FLOAT'}, inputs={'Grid': blur,
                                                                                    'Position': q}).outputs[0]
        occ = sv if occ is None else nb.add(occ, sv)
    mesh = nb.store(mesh, 'mxj_ao', nb.clamp(nb.sub(1.0, nb.mul(nb.sub(occ, g.socket('AOBase')),
                                                                 g.socket('AOGain')))))
    _px, _py, pz = nb.sep(nb.position())
    h01 = nb.clamp(nb.map_range(pz, nb.mul(S, -0.8), nb.mul(S, 0.8), 0.0, 1.0))
    lvl = _lvl(nb, g, _spec_smooth(nb, g, C, src, nb.mul(h01, nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.8))))
    mesh = nb.store(nb.store(mesh, 'mx_glow', _hit_glow(nb, g, C, lvl, hit)), 'mx_part', 0.0)
    mesh = _store_all(nb, mesh, nb.clamp(nb.madd(lvl, 0.6, nb.mul(hit, 0.4))), 0.0, h01, hit)
    turn = _rot_e(nb, 0.0, 0.0, nb.mul(nb.mul(bar, g.socket('Spin')), TAU))
    sc = g.socket('Scale')
    mesh = _xform(nb, mesh, rot=turn, scale=nb.xyz(sc, sc, sc))
    nb.link(_set_mat(nb, mesh, g), g.out_socket('Geometry'))
    _defaults(g, t)
    return t


# ------------------------------------------------------------------------------------ MX SdfMorph
@_builder('MX SdfMorph')
def build_sdf_morph():
    """Bad Normals' "morph anything into anything" (his hand into Suzanne, slider 0.697 at his hero frame): both
    shapes made distance fields (Mesh to SDF Grid), blended at every voxel of a box round them - from A's field to
    B's as Morph goes 0 -> 1 - and meshed where the blend crosses 0. The Morph rides the song: a full sweep from one
    shape to the other and back every Morph Bars, eased; the kick puffs it out (the cut moved), the bass wobbles its
    skin with a noise. mx_ab tells the surface which shape each place belongs to (his metal and marble mixed by it)."""
    t = new_tree('MX SdfMorph')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: the skin\'s glow by height', 'The hits that puff the shape', 'The waveform '
                   '(unused)')
    g.panel('Shapes')
    g.inp('Shape A', 'OBJECT', key='A', description='The first shape (his: a hand) - any object of yours')
    g.inp('Shape B', 'OBJECT', key='B', description='The second (his: Suzanne)')
    g.inp('Size A', 'FLOAT', 1.0, 0.01, 100.0, key='SA')
    g.inp('Size B', 'FLOAT', 1.0, 0.01, 100.0, key='SB')
    g.inp('Voxel Size', 'FLOAT', 0.045, 0.005, 1.0, subtype='DISTANCE', key='Vox', description='The fields\' cells '
          '(his 80 a metre is 0.0125; finer is slower, as the cube)')
    g.inp('Box', 'FLOAT', 1.6, 0.1, 50.0, subtype='DISTANCE', description='Half the box the blend is worked out in')
    g.panel('Morph')
    g.inp('Morph', 'FLOAT', 0.697, 0.0, 1.0, subtype='FACTOR', description='Where it rests between B (0) and A (1) '
          '(his hero: 0.697 - the hand grown, the last of Suzanne melting into its palm)')
    g.inp('Morph Bars', 'FLOAT', 4.0, 0.0, 64.0, key='Bars', description='A sweep A -> B -> A every this many bars '
          '(0: held at Morph)')
    g.inp('Sweep', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', description='How much of the way it sweeps')
    g.inp('Kick Puff', 'FLOAT', 0.03, 0.0, 1.0, subtype='DISTANCE', key='Puff', description='How far the kick puffs '
          'the skin out')
    g.inp('Bass Wobble', 'FLOAT', 0.03, 0.0, 1.0, subtype='DISTANCE', key='Wobble', description='How much the bass '
          'wobbles it (a noise on the field)')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.0, -4.0, 4.0, key='Spin')
    g.panel('Light')
    _glow_inputs(g, hit=0.6, rest=0.0, band=0.4)
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Morph: his metal on A, his marble on B')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, _w = _menus(nb, g)
    hit = _hitnow(nb, g, C, react)
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    bass = _bass_avg(nb, C)
    bar = _smooth(nb, C, 'ch_bar')
    tsec = nb.div(C.frame, g.socket('FPS'))
    vox = g.socket('Vox')
    sa, sb = g.socket('SA'), g.socket('SB')
    ga = _xform(nb, _obj_geo(nb, g.socket('A')), scale=nb.xyz(sa, sa, sa))
    gb = _xform(nb, _obj_geo(nb, g.socket('B')), scale=nb.xyz(sb, sb, sb))
    fa = nb.node('GeometryNodeMeshToSDFGrid', {'Mesh': ga, 'Voxel Size': vox, 'Band Width': 14}).outputs['SDF Grid']
    fb = nb.node('GeometryNodeMeshToSDFGrid', {'Mesh': gb, 'Voxel Size': vox, 'Band Width': 14}).outputs['SDF Grid']
    # the morph: a sweep there and back every Morph Bars, eased at both ends, round Morph
    bars = g.socket('Bars')
    ph = nb.div(bar, nb.math('MAXIMUM', bars, 0.01))
    swing = nb.mul(nb.sub(0.5, nb.mul(nb.math('COSINE', nb.mul(ph, TAU)), 0.5)), g.socket('Sweep'))     # 0..1..0
    m = nb.switch('FLOAT', nb.compare('GREATER_THAN', bars, 0.0), g.socket('Morph'),
                  nb.clamp(nb.mixf(swing, g.socket('Morph'), nb.sub(1.0, g.socket('Morph')))))
    nb.next_col()
    B = g.socket('Box')
    res = nb.float_to_int(nb.math('CEIL', nb.div(nb.mul(B, 2.0), nb.math('MAXIMUM', vox, 0.001))))
    topo = _cube_topo(nb, nb.xyz(nb.mul(B, -1.0), nb.mul(B, -1.0), nb.mul(B, -1.0)), nb.xyz(B, B, B), res)
    p = nb.position()
    da = nb.node('GeometryNodeSampleGrid', props={'data_type': 'FLOAT'}, inputs={'Grid': fa, 'Position': p}).outputs[0]
    db = nb.node('GeometryNodeSampleGrid', props={'data_type': 'FLOAT'}, inputs={'Grid': fb, 'Position': p}).outputs[0]
    # his morph: each shape (inside positive, a hair inflated: C = 0.1 - d) cut to a ball growing from its middle
    # (G = g - |p|, smooth min k 0.2), the two joined (smooth max 0.36); as Morph goes 0 -> 1 A's ball shrinks into
    # its middle while B's grows out to take all of B
    rp = nb.vmath('LENGTH', p)
    BB = nb.mul(B, 0.95)
    # (his: the hand grows as the slider rises, Suzanne melting away into its palm - hers a little faster)
    ga = nb.mul(BB, nb.madd(nb.math('POWER', m, 0.7), 0.88, 0.12))
    gbb = nb.mul(BB, nb.madd(nb.math('POWER', nb.sub(1.0, m), 1.5), 0.9, 0.1))

    def smin(a, b, k):
        h = nb.div(nb.math('MAXIMUM', nb.sub(k, nb.math('ABSOLUTE', nb.sub(a, b))), 0.0), k)
        return nb.sub(nb.math('MINIMUM', a, b), nb.mul(nb.mul(h, h), k * 0.25))

    def smax(a, b, k):
        h = nb.div(nb.math('MAXIMUM', nb.sub(k, nb.math('ABSOLUTE', nb.sub(a, b))), 0.0), k)
        return nb.add(nb.math('MAXIMUM', a, b), nb.mul(nb.mul(h, h), k * 0.25))
    # (his k 0.2 / 0.21 / 0.36 and his 0.1 inflation are for his 2.8 m hand; a third of them here, or the fingers
    # melt into one blob)
    sa_ = smin(nb.sub(0.03, da), nb.sub(ga, rp), 0.07)
    sb_ = smin(nb.sub(0.03, db), nb.sub(gbb, rp), 0.07)
    wob = nb.mul(nb.sub(_noise(nb, p, 2.2, 1.0, 0.5, w=nb.mul(tsec, 0.4)).outputs['Fac'], 0.5),
                 nb.mul(nb.math('MINIMUM', bass, 1.5), nb.mul(g.socket('Wobble'), 2.0)))
    puff = nb.mul(nb.math('MAXIMUM', kick, hit), g.socket('Puff'))
    f = nb.add(nb.add(smax(sa_, sb_, 0.12), wob), puff)
    grid = _field_grid(nb, topo, f)                                   # (inside positive)
    mesh = nb.node('GeometryNodeGridToMesh', {'Grid': grid, 'Threshold': 0.03, 'Adaptivity': 0.0}).outputs['Mesh']
    mesh = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': mesh}).outputs[0]
    nb.next_col()
    # which shape each place is (worked out again on the mesh), for the surface's metal / marble
    q = nb.position()
    rq = nb.vmath('LENGTH', q)
    qa = nb.node('GeometryNodeSampleGrid', props={'data_type': 'FLOAT'}, inputs={'Grid': fa, 'Position': q}).outputs[0]
    qb = nb.node('GeometryNodeSampleGrid', props={'data_type': 'FLOAT'}, inputs={'Grid': fb, 'Position': q}).outputs[0]
    ta = smin(nb.sub(0.03, qa), nb.sub(ga, rq), 0.07)
    tb = smin(nb.sub(0.03, qb), nb.sub(gbb, rq), 0.07)
    ab = nb.clamp(nb.madd(nb.sub(tb, ta), 15.0, 0.5))
    mesh = nb.store(mesh, 'mx_ab', ab)
    _qx, _qy, qz = nb.sep(q)
    h01 = nb.clamp(nb.map_range(qz, nb.mul(B, -0.8), nb.mul(B, 0.8), 0.0, 1.0))
    lvl = _lvl(nb, g, _spec_smooth(nb, g, C, src, nb.mul(h01, nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.8))))
    mesh = nb.store(nb.store(mesh, 'mx_glow', _hit_glow(nb, g, C, lvl, hit)), 'mx_part', 0.0)
    mesh = _store_all(nb, mesh, nb.clamp(nb.madd(lvl, 0.6, nb.mul(hit, 0.4))), 0.0, h01, hit)
    mesh = _xform(nb, mesh, rot=_rot_e(nb, 0.0, 0.0, nb.mul(nb.mul(bar, g.socket('Spin')), TAU)))
    nb.link(_set_mat(nb, mesh, g), g.out_socket('Geometry'))
    _defaults(g, t)
    return t


# ------------------------------------------------------------------------------------ text helpers
def _text_mesh(nb, text, size, centre=True, spacing=None, font=None):
    """A string -> its letters filled (one mesh, centred on the origin when asked); spacing: the lines' (v38); font:
    a font socket (v38) - Blender's own when it is empty (an empty font draws nothing)."""
    def s2c(with_font):
        ins = {'String': text, 'Size': size}
        if spacing is not None:
            ins['Line Spacing'] = spacing
        if with_font:
            ins['Font'] = font
        n = nb.node('GeometryNodeStringToCurves', ins)
        try:                                                # (5.2: the alignment is a menu input; each line centred)
            n.inputs['Align X'].default_value = 'Center'
        except (KeyError, TypeError):
            pass
        return _realize(nb, n.outputs['Curve Instances'])
    crv = s2c(False)
    if font is not None:
        mine = s2c(True)
        n_ = nb.node('GeometryNodeAttributeDomainSize', props={'component': 'CURVE'},
                     inputs={'Geometry': mine}).outputs['Point Count']
        crv = nb.switch('GEOMETRY', nb.compare('GREATER_THAN', n_, 0.5), crv, mine)
    mesh = nb.node('GeometryNodeFillCurve', {'Curve': crv}).outputs['Mesh']
    if spacing is not None:
        # (v38: the middle of each vertex's own line, mxl_c - line i's baseline is i line heights down, its letters'
        # caps about 0.72 of the size tall, so a line's middle is 0.36 of the size over its baseline)
        lh = nb.math('MAXIMUM', nb.mul(size, spacing), 1e-4)
        _px, py, _pz = nb.sep(nb.position())
        line = nb.math('MAXIMUM', nb.math('FLOOR', nb.div(nb.sub(nb.mul(size, 0.72), py), lh)), 0.0)
        mesh = nb.store(mesh, 'mxl_c', nb.xyz(0.0, nb.madd(line, nb.mul(lh, -1.0), nb.mul(size, 0.36)), 0.0),
                        data_type='FLOAT_VECTOR')
    if centre:
        bb = nb.node('GeometryNodeBoundBox', {'Geometry': mesh})
        ctr = nb.vmath('SCALE', nb.vmath('ADD', bb.outputs['Min'], bb.outputs['Max']), scale=-0.5)
        mesh = _xform(nb, mesh, loc=ctr)
        if spacing is not None:
            mesh = nb.store(mesh, 'mxl_c', nb.vmath('ADD', nb.named('mxl_c', 'FLOAT_VECTOR'), ctr),
                            data_type='FLOAT_VECTOR')
    return mesh


def _hexcol(h):
    h = h.lstrip('#')
    srgb = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb)


def _palette(nb, idx, hexes):
    """An index into a list of colours (wrapping) -> the colour (linear)."""
    n = len(hexes)
    return nb.index_switch(nb.float_to_int(nb.math('FLOORED_MODULO', idx, float(n))),
                           [nb.xyz(*_hexcol(h)) for h in hexes], data_type='VECTOR')


# (his toolkit's layered-type palette, one colour a layer)
LAYER_COLOURS = ('#ff5d8f', '#ffb703', '#3a86ff', '#0b6e4f', '#fff3b0', '#c1121f', '#8338ec', '#06d6a0', '#fb5607',
                 '#118ab2', '#ffd6e0', '#3d348b')


# ------------------------------------------------------------------------------------ MX LayeredType
@_builder('MX LayeredType')
def build_layered_type():
    """Bad Normals' layered type: the text over dozens of copies of itself, each a little bigger and lower and its own
    colour from his palette, so seen from above it wears rims of colour; his rig opens the stack from the top down (a
    window sweeping down the layers: Mix of closed 0.76 and open by map(layer, w .. w + 0.5)). Here the music opens
    it - the bass and the kick push the window down the stack, the quiet closes it - each layer wiggling on its own
    noise, each rim glowing with its band."""
    t = new_tree('MX LayeredType')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: each rim its band, the top lows', 'The hits that open the stack',
                   'The waveform (unused)')
    g.panel('Type')
    g.inp('Text', 'STRING', '52', description='What it says (his: 52)')
    g.inp('Size', 'FLOAT', 1.6, 0.01, 100.0, subtype='DISTANCE')
    g.inp('Layers', 'INT', 65, 2, 400, description='Copies under the text (his: 65)')
    g.inp('Step', 'FLOAT', 0.025, 0.0, 1.0, subtype='DISTANCE', description='How much lower each copy sits (his: '
          '0.025)')
    g.inp('Spread', 'FLOAT', 0.32, 0.0, 60.0, description='How much bigger the last copy is than the first, open '
          '(v38: up to 60 - his 5 over 2 wears bands out past the frame at about 12)')
    g.inp('Top', 'FLOAT', 0.83, 0.1, 2.0, description='The top text\'s size against the copies (his: 0.83)')
    g.inp('Closed', 'FLOAT', 0.76, 0.1, 2.0, description='Every copy\'s size, closed (his: 0.76 - hidden under the top)')
    g.inp('Line Spacing', 'FLOAT', 1.0, 0.1, 4.0, key='LineSp', description='v38: how far apart the lines of the text '
          'are (a new line in Text stacks them: his 5 over 2, about 0.8)')
    g.inp('Font', 'FONT', key='Font', description='v38: the letters\' font (his: a heavy display face; empty: '
          'Blender\'s own)')
    g.inp('Per Line', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='PerLine', description='v38: 1 - each line\'s '
          'copies grow round that line\'s own middle (his two stacked lines: they meet in chevrons left and right); 0 - '
          'round the middle of the whole text')
    g.inp('Bridge', 'FLOAT', 0.0, 0.0, 2.0, description='v38: a diamond across the middle of the text in the copies '
          '(not the top or the first three), this share of its width - where two stacked lines\' letters do not meet, '
          'the gap between them would run out through every copy as a dark seam; the diamond closes it, and its '
          'points close the copies in chevrons at the sides')
    g.panel('Motion')
    g.inp('Open', 'FLOAT', 0.35, 0.0, 1.0, subtype='FACTOR', description='How open it rests')
    g.inp('Bass Open', 'FLOAT', 0.5, 0.0, 4.0, key='BassOpen', description='How much the bass opens it')
    g.inp('Kick Open', 'FLOAT', 0.35, 0.0, 4.0, key='KickOpen', description='How much the kick opens it')
    g.inp('Wiggle', 'FLOAT', 0.05, 0.0, 1.0, description='Each layer wobbling on its own noise (his: 0.1)')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.0, -4.0, 4.0, key='Spin')
    g.inp('Kick Ripple', 'FLOAT', 0.0, 0.0, 4.0, key='Ripple', description='v38 (round 11: "mess around more with '
          'this one, the thumbnail looks sick"): every kick a ripple running out through the copies, each swelling as '
          'it passes')
    g.inp('Ripple Delay', 'FLOAT', 0.5, 0.0, 10.0, key='RipDelay', description='Frames the ripple takes from one '
          'copy to the next')
    g.inp('Bass Spread', 'FLOAT', 0.0, 0.0, 2.0, key='BassSpread', description='How much wider the bass spreads the '
          'copies (the rims breathing)')
    g.panel('Light')
    _glow_inputs(g, hit=0.6, rest=0.0, band=0.5)
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Layers: each copy its own colour (mx_col), matte; the top white')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, _w = _menus(nb, g)
    hit = _hitnow(nb, g, C, react)
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    bass = _bass_avg(nb, C)
    bar = _smooth(nb, C, 'ch_bar')
    tsec = nb.div(C.frame, g.socket('FPS'))
    N = g.socket('Layers')
    text = _text_mesh(nb, g.socket('Text'), g.socket('Size'), spacing=g.socket('LineSp'), font=g.socket('Font'))
    # (v38: the bridge - a diamond across the middle, as wide as the text at Bridge 1, in the copies under the
    # first few)
    tbb = nb.node('GeometryNodeBoundBox', {'Geometry': text})
    twx, _twy, _twz = nb.sep(nb.vmath('SUBTRACT', tbb.outputs['Max'], tbb.outputs['Min']))
    brg = nb.node('GeometryNodeMeshCircle', props={'fill_type': 'NGON'},
                  inputs={'Vertices': 4, 'Radius': 0.5}).outputs['Mesh']           # (a diamond: its points out
    brg = _xform(nb, brg, scale=nb.xyz(nb.math('MAXIMUM', nb.mul(twx, g.socket('Bridge')), 1e-4),   # at the sides,
                                       nb.mul(g.socket('Size'), 0.3), 1.0))        # so the copies close in chevrons)
    brg = nb.store(brg, 'mxl_bar', 1.0)
    brg = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT', 'mode': 'ALL'},
                  inputs={'Geometry': brg, 'Selection': nb.compare('LESS_THAN', g.socket('Bridge'), 1e-3)}).outputs[0]
    text = _join(nb, text, brg)      # (brg: 'bar' is the bar clock here)
    lp = _pts(nb, N)
    k = nb.index()
    kn = nb.div(k, nb.math('MAXIMUM', nb.sub(N, 1.0), 1.0))
    env = nb.clamp(nb.add(nb.add(g.socket('Open'), nb.mul(nb.math('MINIMUM', bass, 1.5), g.socket('BassOpen'))),
                          nb.mul(nb.math('MAXIMUM', kick, hit), g.socket('KickOpen'))))
    w = nb.madd(env, 1.5, -0.5)                                      # (his window: -0.5 all shut .. 1 all open)
    op = nb.sub(1.0, nb.map_range(kn, w, nb.add(w, 0.5), 0.0, 1.0, interp='SMOOTHSTEP'))
    open_s = nb.madd(kn, nb.mul(g.socket('Spread'), nb.madd(nb.math('MINIMUM', bass, 1.5), g.socket('BassSpread'),
                                                             1.0)), 0.7)
    # (v38: a kick's ripple - the copy k the kick of k x Delay frames ago, swelling it a little)
    rip = nb.math('MINIMUM', _at_t(nb, C, react, nb.sub(C.frame, nb.mul(k, g.socket('RipDelay'))), sock=True), 1.5)
    open_s = nb.mul(open_s, nb.madd(nb.mul(rip, g.socket('Ripple')), 0.06, 1.0))
    wig = nb.mul(nb.sub(_noise(nb, nb.xyz(nb.madd(k, 1.51, nb.mul(tsec, 0.5)), 0.37, 0.0), 4.0, 0.0, 0.5,
                               dims='2D').outputs['Fac'], 0.5), nb.mul(g.socket('Wiggle'), 0.4))
    s_k = nb.add(nb.mixf(op, g.socket('Closed'), open_s), nb.mul(wig, op))
    s_k = nb.switch('FLOAT', nb.compare('LESS_THAN', k, 0.5), s_k, g.socket('Top'))
    lp = _setpos(nb, lp, pos=nb.xyz(0.0, 0.0, nb.mul(k, nb.mul(g.socket('Step'), -1.0))))
    col = nb.switch('VECTOR', nb.compare('LESS_THAN', k, 0.5), _palette(nb, nb.sub(k, 1.0), LAYER_COLOURS),
                    nb.xyz(1.0, 1.0, 1.0))
    lvl = _lvl(nb, g, _spec_smooth(nb, g, C, src, nb.mul(kn, nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.8))))
    lp = _storev(nb, lp, 'mx_col', col)
    lp = nb.store(nb.store(lp, 'mx_glow', nb.mul(_hit_glow(nb, g, C, lvl, hit), op)), 'mx_part', 0.0)
    lp = _store_all(nb, lp, nb.clamp(lvl), 0.0, kn, hit)
    rot = _rot_e(nb, 0.0, 0.0, nb.mul(nb.mul(bar, g.socket('Spin')), TAU))
    # (v38: each copy grown round the middle of its line - Per Line - not only the text's: the copy's scale and its
    # place kept on it, the letters' own place kept on them, the copy put together after it is made real)
    lp = nb.store(nb.store(lp, 'mxl_s', s_k), 'mxl_k', k)
    text = _storev(nb, text, 'mxl_p', nb.position())
    geo = _realize(nb, _inst(nb, lp, text))
    # (the top and the first three copies without it: through the gap between two lines' letters you see the
    # small copies' own colours, not a bar)
    geo = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT', 'mode': 'ALL'},
                  inputs={'Geometry': geo, 'Selection': nb.mul(nb.compare('GREATER_THAN', nb.named('mxl_bar'), 0.5),
                                                               nb.compare('LESS_THAN', nb.named('mxl_k'), 3.5))}).outputs[0]
    cc = nb.vmath('SCALE', nb.named('mxl_c', 'FLOAT_VECTOR'), scale=g.socket('PerLine'))
    lpos = nb.vmath('ADD', cc, nb.vmath('SCALE', nb.vmath('SUBTRACT', nb.named('mxl_p', 'FLOAT_VECTOR'), cc),
                                       scale=nb.named('mxl_s')))
    lpos = nb.node('FunctionNodeRotateVector', {'Vector': lpos, 'Rotation': rot}).outputs[0]
    _gx, _gy, gz = nb.sep(nb.position())
    _tx, _ty, tz = nb.sep(nb.named('mxl_p', 'FLOAT_VECTOR'))
    geo = _setpos(nb, geo, pos=nb.vmath('ADD', lpos, nb.xyz(0.0, 0.0, nb.sub(gz, tz))))
    geo = _drop_attr(nb, geo, 'mxl_s', 'mxl_p', 'mxl_c', 'mxl_bar', 'mxl_k')
    nb.link(_set_mat(nb, geo, g), g.out_socket('Geometry'))
    _defaults(g, t)
    return t


# ------------------------------------------------------------------------------------ MX TextTrail
@_builder('MX TextTrail')
def build_text_trail():
    """Bad Normals' text trails: each letter flying along a path on a trail of copies of itself - the copies along
    the path behind it, coloured round his HSV 'Far' rainbow (blue at the tail to red at the head), fading out toward
    the tail (alpha = factor^2), the letter itself white at the head, turned to the path. His paths are curves he
    keys; here one looping figure of eight they all fly round, a little apart, stepping on with the beat. The bass
    draws the trails out, the kick pops the heads, each letter glows with its band."""
    t = new_tree('MX TextTrail')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: each letter its band', 'The hits that pop the heads', 'The waveform (unused)')
    g.panel('Trail')
    g.inp('Text', 'STRING', 'COOL', description='The letters (his: COOL)')
    g.inp('Size', 'FLOAT', 1.1, 0.01, 100.0, subtype='DISTANCE')
    g.inp('Copies', 'INT', 160, 2, 2000, description='Copies on each trail (his: 256)')
    g.inp('Trail Length', 'FLOAT', 0.28, 0.0, 1.0, subtype='FACTOR', key='TLen', description='How much of the path a '
          'trail covers')
    g.inp('Bass Trail', 'FLOAT', 0.25, 0.0, 2.0, key='BassTrail', description='How much longer the bass draws them')
    g.inp('Gap', 'FLOAT', 0.06, 0.0, 1.0, description='How far apart the letters fly (a share of the path)')
    g.inp('Width', 'FLOAT', 4.2, 0.1, 100.0, subtype='DISTANCE', description='The path\'s width')
    g.inp('Height', 'FLOAT', 2.6, 0.1, 100.0, subtype='DISTANCE', description='Its height')
    g.inp('Laps per Bar', 'FLOAT', 0.25, -8.0, 8.0, key='Laps', description='How fast they fly round (eased, stepping '
          'on with the beat)')
    g.inp('Kick Pop', 'FLOAT', 0.35, 0.0, 4.0, key='Pop', description='How much bigger the heads are on the kick')
    g.panel('Light')
    _glow_inputs(g, hit=1.0, rest=0.9, band=0.8)
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Trail: pure light in each copy\'s colour, fading out toward the tail')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, _w = _menus(nb, g)
    hit = _hitnow(nb, g, C, react)
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    bass = _bass_avg(nb, C)
    beat = _smooth(nb, C, 'ch_beat')
    T = g.socket('Copies')
    # the letters as instances, each moved back to the origin (Pick Instance takes them by their place in the text)
    sc = nb.node('GeometryNodeStringToCurves', {'String': g.socket('Text'), 'Size': g.socket('Size')})
    letters = sc.outputs['Curve Instances']
    letters = nb.node('GeometryNodeTranslateInstances', {'Instances': letters, 'Translation': nb.vmath(
        'SCALE', nb.position(), scale=-1.0), 'Local Space': False}).outputs[0]
    letters = nb.node('GeometryNodeFillCurve', {'Curve': letters}).outputs['Mesh']
    nlet = nb.node('GeometryNodeAttributeDomainSize', props={'component': 'INSTANCES'},
                   inputs={'Geometry': letters}).outputs['Instance Count']
    nlet = nb.math('MAXIMUM', nlet, 1.0)
    pts = _pts(nb, nb.float_to_int(nb.mul(nlet, T)))
    idx = nb.index()
    li = nb.math('FLOOR', nb.div(idx, T))
    j = nb.math('FLOORED_MODULO', idx, T)
    fac = nb.sub(1.0, nb.div(j, nb.math('MAXIMUM', nb.sub(T, 1.0), 1.0)))         # (1 the head .. 0 the tail)
    laps = nb.mul(_stepped(nb, nb.div(beat, 4.0), 2.0), nb.mul(g.socket('Laps'), 4.0))
    tl = nb.mul(g.socket('TLen'), nb.madd(nb.math('MINIMUM', bass, 1.5), g.socket('BassTrail'), 1.0))
    s = nb.sub(nb.sub(laps, nb.mul(li, g.socket('Gap'))), nb.mul(nb.sub(1.0, fac), tl))
    th = nb.mul(s, TAU)
    W2, H2 = nb.mul(g.socket('Width'), 0.5), nb.mul(g.socket('Height'), 0.5)
    px = nb.mul(nb.math('SINE', th), W2)                              # (a figure of eight)
    py = nb.mul(nb.math('SINE', nb.mul(th, 2.0)), H2)
    dx = nb.mul(nb.math('COSINE', th), W2)
    dy = nb.mul(nb.mul(nb.math('COSINE', nb.mul(th, 2.0)), 2.0), H2)
    pts = _setpos(nb, pts, pos=nb.xyz(px, py, nb.mul(nb.sub(nb.sub(T, 1.0), j), 0.0015)))
    # (turned to the path, most in the middle of the trail - his arch curve on the factor)
    arch = nb.map_range(nb.math('SINE', nb.mul(fac, math.pi)), 0.0, 1.0, 0.0, 1.0)
    yaw = nb.mul(nb.sub(nb.math('ARCTAN2', dy, dx), math.pi / 2.0), nb.mixf(arch, 0.25, 1.0))
    # the colour round his HSV Far ramp: blue at the tail, red at the head; the head itself white
    hue = nb.mul(nb.sub(1.0, fac), 0.66)
    hsv = nb.node('FunctionNodeCombineColor', props={'mode': 'HSV'}, inputs={'Red': hue, 'Green': 1.0, 'Blue': 1.0})
    col = nb.switch('VECTOR', nb.compare('LESS_THAN', j, 0.5), hsv.outputs[0], nb.xyz(1.0, 1.0, 1.0))
    lvl = _lvl(nb, g, _spec_smooth(nb, g, C, src, nb.mul(nb.div(li, nlet), nb.mul(nb.sub(g.socket('Bands'), 1.0),
                                                                                  0.8))))
    glow = _hit_glow(nb, g, C, lvl, hit)
    pts = _storev(nb, pts, 'mx_col', col)
    pts = nb.store(nb.store(pts, 'mx_alpha', _sq(nb, fac)), 'mx_glow', glow)
    pts = _store_all(nb, pts, nb.clamp(lvl), 0.0, fac, hit)
    pop = nb.switch('FLOAT', nb.compare('LESS_THAN', j, 0.5), 1.0,
                    nb.madd(nb.math('MAXIMUM', kick, hit), g.socket('Pop'), 1.0))
    geo = _realize(nb, _inst(nb, pts, letters, rot=_rot_e(nb, 0.0, 0.0, yaw), scale=nb.xyz(pop, pop, pop),
                             pick=True, idx=nb.float_to_int(li)))
    geo = nb.store(geo, 'mx_part', 0.0)
    nb.link(_set_mat(nb, geo, g), g.out_socket('Geometry'))
    _defaults(g, t)
    return t


# ------------------------------------------------------------------------------------ MX GradientArt
# (his hero's columns: the seams between each column's two capsules, in pitches, and each capsule's two colours)
SEAMS = (0.0, 0.29, -0.9, 0.29, -0.1, -0.6, -0.51, -0.2)
GRADIENTS = (('#0b1d5e', '#7a0f3a'), ('#3f62f6', '#cd76f9'), ('#4a1a4e', '#d4153b'), ('#7bfb73', '#2a6fd1'),
             ('#9fb59a', '#fd342b'), ('#fe7553', '#ec9e6b'), ('#c4153a', '#2b1050'), ('#ef1124', '#0b24a1'),
             ('#5a0f1e', '#ff6a5a'), ('#070c87', '#7b2bd8'), ('#fd9d3e', '#ff3d6e'), ('#3a0a14', '#d42a3a'),
             ('#1f6bff', '#6effc6'), ('#ff5aa0', '#ffd27a'), ('#20124d', '#e04a8a'), ('#0e8a7a', '#f6f06a'))


@_builder('MX GradientArt')
def build_gradient_art():
    """Bad Normals' 2D-looking gradient art: columns of capsules - two to a column, end to end, the seam between them
    at its own place - each glowing with a gradient of its two colours along it (his Generated Y, bent round its
    curve by its normal), seen from straight above on black. Here every column's seam slides with its band, the
    kick shoves them all along, the gradients drift slowly through the capsules."""
    t = new_tree('MX GradientArt')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: each column\'s seam slides with its band', 'The hits that shove the seams and '
                   'brighten them', 'The waveform (unused)')
    g.panel('Capsules')
    g.inp('Columns', 'INT', 8, 1, 64, description='(his: 8)')
    g.inp('Radius', 'FLOAT', 0.36, 0.01, 10.0, subtype='DISTANCE', description='(his: 0.36)')
    g.inp('Gap', 'FLOAT', 0.05, 0.0, 10.0, subtype='DISTANCE', description='Between columns, and at the seams (his: '
          '0.05)')
    g.inp('Length', 'FLOAT', 7.0, 0.5, 200.0, subtype='DISTANCE', description='A column end to end')
    g.inp('Bend', 'FLOAT', 0.35, 0.0, 2.0, description='How much the gradient bends round the capsule (his: 0.35)')
    g.panel('Motion')
    g.inp('Band Slide', 'FLOAT', 0.8, 0.0, 20.0, subtype='DISTANCE', key='Slide', description='How far a column\'s '
          'seam slides with its band')
    g.inp('Kick Shove', 'FLOAT', 0.25, 0.0, 10.0, subtype='DISTANCE', key='Shove', description='How far the kick '
          'shoves the seams (each its own way)')
    g.inp('Drift', 'FLOAT', 0.05, -5.0, 5.0, description='The gradients flowing through the capsules (a second)')
    g.panel('Light')
    _glow_inputs(g, hit=0.5, rest=1.6, band=0.6)
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Gradient: pure light, each capsule its two colours along it')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, _w = _menus(nb, g)
    hit = _hitnow(nb, g, C, react)
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    tsec = nb.div(C.frame, g.socket('FPS'))
    seed = g.socket('Seed')
    NC = g.socket('Columns')
    r = g.socket('Radius')
    gap = g.socket('Gap')
    L = g.socket('Length')
    pitch = nb.add(nb.mul(r, 2.0), gap)
    cp = _pts(nb, nb.float_to_int(nb.mul(NC, 2.0)))
    i = nb.index()
    c = nb.math('FLOOR', nb.div(i, 2.0))
    top = nb.math('FLOORED_MODULO', i, 2.0)                           # (0 the lower capsule, 1 the upper)
    base_seam = nb.index_switch(nb.float_to_int(nb.math('FLOORED_MODULO', c, float(len(SEAMS)))),
                                [float(v) for v in SEAMS])
    base_seam = nb.add(base_seam, _rand(nb, -0.4, 0.4, nb.float_to_int(nb.math('FLOOR', nb.div(c, float(len(SEAMS))))),
                                        nb.add(seed, 1)))
    lvl = _lvl(nb, g, _spec_smooth(nb, g, C, src, nb.mul(nb.div(c, nb.math('MAXIMUM', NC, 1.0)),
                                                         nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.8))))
    sgn = nb.sub(nb.mul(nb.compare('GREATER_THAN', _rand(nb, 0.0, 1.0, nb.float_to_int(c), nb.add(seed, 2)), 0.5), 2.0),
                 1.0)
    seam = nb.add(nb.mul(base_seam, pitch), nb.mul(sgn, nb.add(nb.mul(lvl, g.socket('Slide')),
                                                              nb.mul(nb.math('MAXIMUM', kick, hit),
                                                                     g.socket('Shove')))))
    lim = nb.sub(nb.mul(L, 0.5), nb.mul(r, 2.2))
    seam = nb.clamp(seam, nb.mul(lim, -1.0), lim)
    y0 = nb.switch('FLOAT', nb.compare('GREATER_THAN', top, 0.5), nb.mul(L, -0.5), nb.add(seam, nb.mul(gap, 0.5)))
    y1 = nb.switch('FLOAT', nb.compare('GREATER_THAN', top, 0.5), nb.sub(seam, nb.mul(gap, 0.5)), nb.mul(L, 0.5))
    hl = nb.math('MAXIMUM', nb.mul(nb.sub(y1, y0), 0.5), r)
    cx = nb.mul(nb.sub(c, nb.mul(nb.sub(NC, 1.0), 0.5)), pitch)
    cp = _setpos(nb, cp, pos=nb.xyz(cx, nb.mul(nb.add(y0, y1), 0.5), 0.0))
    cp = nb.store(cp, 'mxg_hl', hl)
    gi = nb.add(nb.mul(c, 2.0), top)
    pair = nb.float_to_int(nb.math('FLOORED_MODULO', gi, float(len(GRADIENTS))))
    c1 = nb.index_switch(pair, [nb.xyz(*_hexcol(a)) for a, _b in GRADIENTS], data_type='VECTOR')
    c2 = nb.index_switch(pair, [nb.xyz(*_hexcol(b)) for _a, b in GRADIENTS], data_type='VECTOR')
    cp = _storev(nb, _storev(nb, cp, 'mx_c1', c1), 'mx_c2', c2)
    cp = nb.store(cp, 'mx_glow', _hit_glow(nb, g, C, lvl, hit))
    cp = _store_all(nb, cp, nb.clamp(lvl), 0.0, nb.div(c, nb.math('MAXIMUM', NC, 1.0)), hit)
    ball = nb.node('GeometryNodeMeshUVSphere', {'Segments': 32, 'Rings': 16, 'Radius': 1.0}).outputs['Mesh']
    ball = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': ball}).outputs[0]
    ball = nb.store(ball, 'mxg_ly', nb.sep(nb.position())[1])
    caps = _realize(nb, _inst(nb, cp, ball, scale=nb.xyz(r, r, r)))
    # (the sphere drawn out into a capsule: each half moved along y to its end)
    ly = nb.named('mxg_ly')
    caps = _setpos(nb, caps, offset=nb.xyz(0.0, nb.mul(nb.math('SIGN', ly), nb.sub(nb.named('mxg_hl'), r)), 0.0))
    vv = nb.div(nb.add(nb.madd(ly, r, nb.mul(nb.math('SIGN', ly), nb.sub(nb.named('mxg_hl'), r))),
                       nb.named('mxg_hl')), nb.mul(nb.named('mxg_hl'), 2.0))
    caps = nb.store(caps, 'mxg_v', nb.add(vv, nb.mul(nb.math('SINE', nb.mul(tsec, nb.mul(g.socket('Drift'), TAU))),
                                                   0.15)))
    caps = nb.store(caps, 'mxg_bend', g.socket('Bend'))
    caps = nb.store(_drop_attr(nb, caps, 'mxg_ly', 'mxg_hl'), 'mx_part', 0.0)
    nb.link(_set_mat(nb, caps, g), g.out_socket('Geometry'))
    _defaults(g, t)
    return t


# ------------------------------------------------------------------------------------ MX GlassFlower
def _petals(nb, count, length, width, tilt, lift, yaw0):
    """A ring of pointed petals: flattened spheres drawn to a point, their tips lifted, tilted up from the middle."""
    pet = nb.node('GeometryNodeMeshUVSphere', {'Segments': 24, 'Rings': 12, 'Radius': 1.0}).outputs['Mesh']
    px, py, pz = nb.sep(nb.position())
    u = nb.mul(nb.add(px, 1.0), 0.5)                                  # (0 at the base .. 1 at the tip)
    taper = nb.math('POWER', nb.sub(1.0, nb.mul(u, u)), 0.6)          # (pointed toward the tip)
    pet = _setpos(nb, pet, pos=nb.xyz(nb.mul(u, length), nb.mul(nb.mul(py, width), nb.madd(taper, 0.8, 0.2)),
                                      nb.add(nb.mul(pz, 0.035), nb.mul(_sq(nb, u), lift))))
    pet = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': pet}).outputs[0]
    pp = _pts(nb, count)
    k = nb.index()
    rot = _rot_e(nb, 0.0, nb.mul(tilt, -1.0), nb.add(nb.mul(k, nb.div(TAU, nb.math('MAXIMUM', count, 1.0))), yaw0))
    return _realize(nb, _inst(nb, pp, pet, rot=rot))


@_builder('MX GlassFlower')
def build_glass_flower():
    """Bad Normals' luminous glass flower: a glass flower - a wavy outer dish, a crown of eight pointed petals and an
    inner crown of six, stamens, a stem - glowing from its heart (his glow: the distance from the middle mapped 0 ..
    0.5 -> 1 .. 0 through a ramp, salmon to white). The music: the heart beats with the kick and swells with the
    bass, the petals open with the bass, the dish's rim waves ripple with the spectrum round it, the stamens sway,
    the whole turning slowly. mxf_d (the distance from the middle) for the Glass Flower surface."""
    t = new_tree('MX GlassFlower')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: the rim\'s waves, each its band round it', 'The hits that beat the heart',
                   'The waveform (unused)')
    g.panel('Flower')
    g.inp('Size', 'FLOAT', 1.0, 0.05, 50.0, description='The outer dish\'s radius (his: 1)')
    g.inp('Rim Waves', 'INT', 8, 0, 32, key='Waves', description='Waves round the dish\'s rim (his: 6 .. 9)')
    g.inp('Wave Depth', 'FLOAT', 0.08, 0.0, 1.0, key='WDepth')
    g.inp('Cup', 'FLOAT', 0.28, -1.0, 2.0, description='How deep the dish is cupped')
    g.inp('Petals', 'INT', 8, 0, 32, description='The crown\'s petals (his: 8; the inner crown 6)')
    g.inp('Stamens', 'INT', 9, 0, 64, description='(his: 9)')
    g.inp('Stem', 'FLOAT', 4.6, 0.0, 50.0, subtype='DISTANCE', description='(his: 4.6)')
    g.panel('Motion')
    g.inp('Bass Open', 'FLOAT', 0.25, 0.0, 2.0, key='BassOpen', description='How much the bass opens the petals')
    g.inp('Band Ripple', 'FLOAT', 0.06, 0.0, 1.0, key='Ripple', description='How much each band ripples the rim')
    g.inp('Sway', 'FLOAT', 0.08, 0.0, 1.0, description='The stamens swaying')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.02, -4.0, 4.0, key='Spin')
    g.panel('Light')
    _glow_inputs(g, hit=1.2, rest=1.0, band=0.6)
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Glass Flower: his glass, glowing from its heart')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, _w = _menus(nb, g)
    hit = _hitnow(nb, g, C, react)
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    bass = _bass_avg(nb, C)
    bar = _smooth(nb, C, 'ch_bar')
    tsec = nb.div(C.frame, g.socket('FPS'))
    S = g.socket('Size')
    b15 = nb.math('MINIMUM', bass, 1.5)
    # the dish: a disc of rings, cupped, its rim waving (each wave lifted by its band)
    dish = nb.node('GeometryNodeMeshCylinder', props={'fill_type': 'TRIANGLE_FAN'},
                   inputs={'Vertices': 96, 'Side Segments': 1, 'Fill Segments': 14, 'Radius': 1.0,
                           'Depth': 0.06}).outputs['Mesh']
    dx, dy, dz = nb.sep(nb.position())
    rr = nb.math('SQRT', nb.add(_sq(nb, dx), _sq(nb, dy)))
    th = nb.math('ARCTAN2', dy, dx)
    a01 = nb.add(nb.div(th, TAU), 0.5)
    blvl = _lvl(nb, g, _spec_smooth(nb, g, C, src, _mirror_band(nb, g, a01)))
    wave = nb.mul(nb.math('SINE', nb.mul(th, g.socket('Waves'))), nb.add(g.socket('WDepth'),
                                                                           nb.mul(blvl, g.socket('Ripple'))))
    lump = nb.mul(nb.sub(_noise(nb, nb.position(), 2.5, 1.0).outputs['Fac'], 0.5), 0.06)
    dish = _setpos(nb, dish, pos=nb.xyz(dx, dy, nb.add(nb.add(dz, nb.mul(_sq(nb, rr), g.socket('Cup'))),
                                                       nb.mul(nb.math('POWER', rr, 3.0), nb.add(wave, lump)))))
    dish = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': dish}).outputs[0]
    # the crowns: petals opening with the bass
    opn = nb.mul(b15, g.socket('BassOpen'))
    crown = _petals(nb, g.socket('Petals'), 0.42, 0.13, nb.add(0.55, opn), nb.add(0.1, nb.mul(opn, 0.2)), 0.0)
    inner = _petals(nb, nb.math('MAXIMUM', nb.sub(g.socket('Petals'), 2.0), 0.0), 0.26, 0.09,
                    nb.add(0.95, nb.mul(opn, 0.6)), 0.08, 0.4)
    crown = _xform(nb, crown, loc=(0.0, 0.0, 0.03))
    inner = _xform(nb, inner, loc=(0.0, 0.0, 0.05))
    # the stamens: thin bent tubes up out of the heart, a bead at each tip, swaying
    NS = g.socket('Stamens')
    sp = _pts(nb, NS)
    si = nb.index()
    line = nb.node('GeometryNodeCurvePrimitiveLine', {'Start': (0.0, 0.0, 0.0), 'End': (0.0, 0.0, 1.0)}).outputs[0]
    line = nb.node('GeometryNodeResampleCurve', {'Curve': line, 'Count': 12}).outputs[0]
    sang = nb.add(nb.mul(si, nb.div(TAU, nb.math('MAXIMUM', NS, 1.0))), _rand(nb, -0.2, 0.2, si, nb.add(g.socket('Seed'),
                                                                                                    3)))
    sp = nb.store(sp, 'mxf_a', sang)
    sp = nb.store(sp, 'mxf_l', _rand(nb, 0.32, 0.46, si, nb.add(g.socket('Seed'), 4)))
    stam = _realize(nb, _inst(nb, sp, line))
    sf = nb.node('GeometryNodeSplineParameter').outputs['Factor']
    sa, sl = nb.named('mxf_a'), nb.named('mxf_l')
    sw = nb.mul(nb.math('SINE', nb.add(nb.mul(tsec, 1.3), nb.mul(sa, 2.0))), nb.mul(g.socket('Sway'), sf))
    out_r = nb.add(nb.mul(nb.mul(sf, sf), nb.mul(sl, 0.55)), sw)
    stam = _setpos(nb, stam, pos=nb.xyz(nb.mul(nb.math('COSINE', sa), out_r), nb.mul(nb.math('SINE', sa), out_r),
                                        nb.add(nb.mul(sf, sl), 0.02)))
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 6, 'Radius': 1.0}).outputs['Curve']
    stam = nb.node('GeometryNodeCurveToMesh', {'Curve': stam, 'Profile Curve': prof, 'Fill Caps': True,
                                               'Scale': nb.madd(sf, -0.006, 0.012)}).outputs[0]
    beads = nb.node('GeometryNodeMeshUVSphere', {'Segments': 10, 'Rings': 6, 'Radius': 0.03}).outputs['Mesh']
    tips = _setpos(nb, sp, pos=nb.xyz(nb.mul(nb.math('COSINE', sa), nb.mul(sl, 0.55)),
                                      nb.mul(nb.math('SINE', sa), nb.mul(sl, 0.55)), nb.add(sl, 0.02)))
    beads = _realize(nb, _inst(nb, tips, beads))
    stem = nb.node('GeometryNodeMeshCylinder', {'Vertices': 16, 'Radius': 0.05, 'Depth': g.socket('Stem')}).outputs[0]
    stem = _xform(nb, stem, loc=nb.xyz(0.0, 0.0, nb.mul(g.socket('Stem'), -0.5)))
    flower = _join(nb, dish, crown, inner, stam, beads, stem)
    flower = nb.store(flower, 'mxf_d', nb.math('SQRT', nb.add(_sq(nb, nb.sep(nb.position())[0]),
                                                               nb.add(_sq(nb, nb.sep(nb.position())[1]),
                                                                      _sq(nb, nb.mul(nb.sep(nb.position())[2], 0.6))))))
    heart = nb.add(nb.add(g.socket('Rest'), nb.mul(nb.math('MAXIMUM', kick, hit), g.socket('HitGlow'))),
                   nb.mul(b15, g.socket('BandGlow')))
    flower = nb.store(nb.store(flower, 'mx_glow', nb.mul(heart, _dropg(nb, g, C))), 'mx_part', 0.0)
    flower = _store_all(nb, flower, nb.clamp(nb.mul(kick, 0.6)), 0.0, 0.0, kick)
    flower = _drop_attr(nb, flower, 'mxf_a', 'mxf_l')
    flower = _xform(nb, flower, rot=_rot_e(nb, 0.0, 0.0, nb.mul(nb.mul(bar, g.socket('Spin')), TAU)),
                    scale=nb.xyz(S, S, S))
    nb.link(_set_mat(nb, flower, g), g.out_socket('Geometry'))
    _defaults(g, t)
    return t


# ------------------------------------------------------------------------------------ MX HoloProjector
@_builder('MX HoloProjector')
def build_holo_projector():
    """Bad Normals' projector hologram: a picture thrown through the air from a projector, here as slices of light
    across the beam (his is a volume; EEVEE smears thin volumes, slices don't) - each slice the picture at that
    distance, growing with it (his conv: Mapping scale 1.64 / Z), brightest at the lens and at the far screen (his
    strength curve), cut by moving scan bands (his Saw), sheared by a glitch noise and split red / blue at its
    edges. The music: the snare glitches it, the kick flickers it and speeds the scan, the bass swells the beam,
    each slice lit by its band. Any picture of yours (Your Picture), else his synthwave poster."""
    t = new_tree('MX HoloProjector')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: each slice its band down the beam', 'The hits that flicker it', 'The waveform '
                   '(unused)')
    g.panel('Beam')
    g.inp('Your Picture', 'IMAGE', key='YourPic', description='The picture thrown (empty: his poster)')
    g.inp('Picture', 'IMAGE', key='Poster', description='His poster (made when the Look is built)')
    g.inp('Length', 'FLOAT', 4.0, 0.1, 100.0, subtype='DISTANCE', description='From the lens to the screen')
    g.inp('Spread', 'FLOAT', 0.61, 0.01, 4.0, description='How wide the picture is a metre out (his 1 / 1.64)')
    g.inp('Slices', 'INT', 40, 2, 400, description='Slices of light down the beam')
    g.inp('Pixels', 'INT', 72, 8, 400, description='Pixels across a slice (the picture\'s detail)')
    g.panel('Motion')
    g.inp('Glitch', 'FLOAT', 0.06, 0.0, 1.0, description='The picture sheared sideways by a noise, always (his 0.4 at '
          'his scale)')
    g.inp('Snare Glitch', 'FLOAT', 0.25, 0.0, 2.0, key='SGlitch', description='How much more on the snare')
    g.inp('Fringe', 'FLOAT', 0.006, 0.0, 0.2, description='The red / blue split at the edges (his 0.005)')
    g.inp('Scan Speed', 'FLOAT', 0.3, -10.0, 10.0, key='Scan', description='How fast the scan bands run down the beam '
          '(a second)')
    g.inp('Bass Swell', 'FLOAT', 0.15, 0.0, 2.0, key='Swell', description='How much the bass widens the beam')
    g.inp('Lens Glow', 'FLOAT', 4.0, 0.0, 20.0, key='LensGlow', description='v38 (round 11: "remove the super bright '
          'white thing at the start"): how bright the projector\'s lens is (0: a dark lens)')
    g.inp('Near Fade', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='NearFade', description='v38: the first slices '
          'out of the lens faded down - his beam is hottest at the lens (0), this lets it start dim')
    g.panel('Light')
    _glow_inputs(g, hit=1.2, rest=0.7, band=0.6)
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
    L = g.socket('Length')
    NS = g.socket('Slices')
    px_ = g.socket('Pixels')
    yinfo = nb.node('GeometryNodeImageInfo', inputs={'Image': g.socket('YourPic')})
    yours = _gt(nb, yinfo.outputs['Width'], 0.5)
    pinfo = nb.node('GeometryNodeImageInfo', inputs={'Image': g.socket('Poster')})
    asp = nb.switch('FLOAT', yours, nb.div(pinfo.outputs['Width'], nb.math('MAXIMUM', pinfo.outputs['Height'], 1.0)),
                    nb.div(yinfo.outputs['Width'], nb.math('MAXIMUM', yinfo.outputs['Height'], 1.0)))
    rows = nb.float_to_int(nb.math('MAXIMUM', nb.math('ROUND', nb.div(px_, asp)), 4.0))
    sl = nb.node('GeometryNodeMeshGrid', {'Size X': 1.0, 'Size Y': 1.0, 'Vertices X': px_,
                                          'Vertices Y': rows}).outputs['Mesh']
    gx, gy, _gz = nb.sep(nb.position())
    sl = _storev(nb, sl, 'mxh_uv', nb.xyz(nb.add(gx, 0.5), nb.add(gy, 0.5), 0.0))
    # (the slice stood up across the beam: its x across, its y up; the beam runs along +x)
    sl = _setpos(nb, sl, pos=nb.xyz(0.0, gx, nb.div(gy, asp)))
    lp = _pts(nb, NS)
    k = nb.index()
    g01 = nb.div(nb.add(k, 0.5), NS)
    xk = nb.mul(nb.madd(g01, 0.98, 0.02), L)
    wide = nb.mul(nb.mul(xk, g.socket('Spread')), nb.madd(nb.math('MINIMUM', bass, 1.5), g.socket('Swell'), 1.0))
    lp = _setpos(nb, lp, pos=nb.xyz(xk, 0.0, 0.0))
    # his strength down the beam: hot at the lens, at the screen, dim between
    gg = nb.mul(g01, 2.0)
    strength = nb.add(nb.madd(nb.math('POWER', nb.mul(gg, 0.5), 10.0), 19.9, 3.5),         # (+3: a slice is thin)
                      nb.mul(nb.math('POWER', nb.add(gg, 0.79), -9.01), 13.3))
    lvl = _lvl(nb, g, _spec_smooth(nb, g, C, src, nb.mul(g01, nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.8))))
    flick = nb.madd(nb.math('MAXIMUM', kick, hit), g.socket('HitGlow'), nb.add(g.socket('Rest'),
                                                                              nb.mul(lvl, g.socket('BandGlow'))))
    # (v38: Near Fade - the hot spot at the lens let down: the strength there held to what it is a third of the way
    # down the beam, eased back over the first third)
    nf = nb.mul(g.socket('NearFade'), nb.map_range(g01, 0.0, 0.33, 1.0, 0.0, interp='SMOOTHSTEP'))
    strength = nb.add(nb.mul(nb.math('MINIMUM', strength, 40.0), nb.sub(1.0, nf)), nb.mul(nf, 4.0))
    lp = nb.store(nb.store(lp, 'mxh_g', g01), 'mx_glow', nb.mul(nb.mul(nb.math('MINIMUM', strength, 40.0), 0.05),
                                                                 nb.mul(flick, _dropg(nb, g, C))))
    geo = _realize(nb, _inst(nb, lp, sl, scale=nb.xyz(wide, wide, wide)))
    nb.next_col()
    # the picture at each pixel: sheared by the glitch noise, split red / blue at the edges
    uv = nb.named('mxh_uv', 'FLOAT_VECTOR')
    ux, uy, _uz = nb.sep(uv)
    gn = _noise(nb, nb.xyz(nb.mul(ux, 1.0), nb.mul(uy, 15.0), nb.mul(tsec, 2.0)), 1.82, 2.0).outputs['Fac']
    shear = nb.mul(nb.map_range(gn, 0.615, 0.7, 0.0, 1.0), nb.add(g.socket('Glitch'),
                                                                   nb.mul(snare, g.socket('SGlitch'))))
    u2 = nb.sub(ux, shear)
    fr = nb.mul(g.socket('Fringe'), nb.madd(snare, 3.0, 1.0))

    def pic(du, dv):
        q = nb.xyz(nb.add(u2, du), nb.add(uy, dv), 0.0)
        a, _al = _img(nb, g.socket('YourPic'), q)
        b, _bl = _img(nb, g.socket('Poster'), q)
        return nb.switch('VECTOR', yours, b, a)
    cr, _cg, _cb = nb.sep(pic(fr, fr))
    _ar, cgg, _ab = nb.sep(pic(0.0, 0.0))
    _br, _bg, cbb = nb.sep(pic(nb.mul(fr, -1.0), nb.mul(fr, -1.0)))
    col = nb.xyz(cr, cgg, cbb)
    # his scan bands: a saw down the beam's conv coordinates, running on
    scan = nb.math('FRACT', nb.sub(nb.mul(nb.named('mxh_g'), 5.0), nb.mul(tsec, nb.mul(g.socket('Scan'),
                                                                                         nb.madd(kick, 1.0, 1.0)))))
    band_m = nb.madd(scan, 0.6, 0.4)
    inside = nb.mul(nb.mul(_gt(nb, u2, 0.0), _lt(nb, u2, 1.0)), 1.0)
    geo = _storev(nb, geo, 'mx_col', nb.vmath('SCALE', col, scale=nb.mul(band_m, inside)))
    geo = _store_all(nb, geo, nb.clamp(lvl), 0.0, nb.named('mxh_g'), hit)
    geo = nb.store(geo, 'mx_part', 0.0)
    # the projector: a dark box behind the lens, the lens a bright disc
    box = nb.node('GeometryNodeMeshCube', {'Size': (0.5, 0.42, 0.32)}).outputs['Mesh']
    box = _xform(nb, box, loc=(-0.27, 0.0, 0.0))
    box = nb.store(nb.store(box, 'mx_part', 1.0), 'mx_glow', 0.0)
    lens = nb.node('GeometryNodeMeshCylinder', {'Vertices': 24, 'Radius': 0.09, 'Depth': 0.06}).outputs['Mesh']
    lens = _xform(nb, lens, loc=(0.0, 0.0, 0.0), rot=_rot_e(nb, 0.0, math.pi / 2.0, 0.0))
    lens = nb.store(nb.store(lens, 'mx_part', 2.0), 'mx_glow', nb.mul(flick, g.socket('LensGlow')))
    geo = _join(nb, geo, box, lens)
    geo = _drop_attr(nb, geo, 'mxh_uv', 'mxh_g')
    nb.link(_set_mat(nb, geo, g), g.out_socket('Geometry'))
    _defaults(g, t)
    return t


# ------------------------------------------------------------------------------------ MX ShockVolume
@_builder('MX ShockVolume')
def build_shock_volume():
    """Bad Normals' volumetric shockwave: a dome of light swelling out over the ground, its surface a noise twisted
    round the middle (his Mapping, rotation z = 6.1 x |p.xy|) and warped more toward the top, periwinkle to peach
    (his ramp), its rim brightest, fading as it grows. Here a dome is launched on every beat, as strong as the kick
    that came with it (a delay line: wave k is the beat k ago), so the hits ripple out over each other; the bass
    twists them further. mxs_age (0 .. 1 of its life) and mxs_tw for the Shock surface."""
    t = new_tree('MX ShockVolume')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: the domes\' glow round them', 'The hits that launch them (their strength)',
                   'The waveform (unused)')
    g.panel('Shockwave')
    g.inp('Waves', 'INT', 4, 1, 16, description='Domes alive at once (one a beat)')
    g.inp('Radius', 'FLOAT', 2.6, 0.05, 100.0, subtype='DISTANCE', description='How far a dome swells before it dies')
    g.inp('Twist', 'FLOAT', 6.1, -40.0, 40.0, description='His noise twisted round the middle (his: 6.1)')
    g.inp('Warp', 'FLOAT', 0.18, 0.0, 2.0, description='How far the noise pushes the shell (more toward the top)')
    g.inp('Speed (beats)', 'FLOAT', 1.0, 0.1, 16.0, key='Beats', description='How many beats a dome lives')
    g.inp('Bass Twist', 'FLOAT', 2.0, 0.0, 40.0, key='BassTwist')
    g.inp('Min Strength', 'FLOAT', 0.15, 0.0, 1.0, key='MinS', description='A dome\'s glow on a beat with no kick')
    g.panel('Light')
    _glow_inputs(g, hit=1.5, rest=0.25, band=0.6)
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Shock: his twisted noise, periwinkle to peach, its rim bright')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, _w = _menus(nb, g)
    bass = _bass_avg(nb, C)
    beat = _smooth(nb, C, 'ch_beat')
    from .groups_v26 import _fpb
    fpb = _fpb(nb, C)
    NW = g.socket('Waves')
    life = g.socket('Beats')
    wp = _pts(nb, NW)
    k = nb.index()
    bl = nb.div(beat, life)
    born = nb.sub(nb.math('FLOOR', bl), k)                            # (wave k: born k lifetimes ago)
    age = nb.sub(bl, born)                                            # (0 .. Waves)
    a01 = nb.clamp(nb.div(age, nb.math('MAXIMUM', NW, 1.0)))
    birth_f = nb.sub(C.frame, nb.mul(nb.mul(age, life), fpb))
    s_k = nb.math('MAXIMUM', _at_t(nb, C, react, birth_f, sock=True), g.socket('MinS'))
    rad = nb.mul(g.socket('Radius'), nb.math('POWER', a01, 0.6))
    fade = nb.mul(nb.math('POWER', nb.sub(1.0, a01), 1.6), nb.map_range(a01, 0.0, 0.05, 0.0, 1.0))
    lvl = _lvl(nb, g, _spec_smooth(nb, g, C, src, nb.mul(a01, nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.8))))
    glow = nb.mul(nb.mul(nb.add(nb.add(g.socket('Rest'), nb.mul(s_k, g.socket('HitGlow'))),
                                nb.mul(lvl, g.socket('BandGlow'))), fade), _dropg(nb, g, C))
    wp = nb.store(nb.store(wp, 'mx_glow', glow), 'mxs_age', a01)
    wp = nb.store(wp, 'mxs_r', nb.math('MAXIMUM', rad, 0.01))
    dome = nb.node('GeometryNodeMeshUVSphere', {'Segments': 96, 'Rings': 40, 'Radius': 1.0}).outputs['Mesh']
    _ux, _uy, uz = nb.sep(nb.position())
    dome = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT', 'mode': 'ALL'},
                   inputs={'Geometry': dome, 'Selection': _lt(nb, uz, -0.02)}).outputs[0]
    dome = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': dome}).outputs[0]
    dome = _storev(nb, dome, 'mxs_p', nb.position())
    geo = _realize(nb, _inst(nb, wp, dome, scale=nb.xyz(nb.named('mxs_r'), nb.named('mxs_r'), nb.named('mxs_r'))))
    # his warp: the unit dome's place, twisted round z by Twist x its distance out, through a noise, pushed out along
    # it (more toward the top)
    p = nb.named('mxs_p', 'FLOAT_VECTOR')
    px, py, pz = nb.sep(p)
    tw = nb.add(g.socket('Twist'), nb.mul(nb.math('MINIMUM', bass, 1.5), g.socket('BassTwist')))
    ang = nb.mul(tw, nb.math('SQRT', nb.add(_sq(nb, px), _sq(nb, py))))
    rp = nb.node('FunctionNodeRotateVector', {'Vector': p, 'Rotation': _rot_e(nb, 0.0, 0.0, ang)}).outputs[0]
    nz = _noise(nb, nb.vmath('ADD', rp, nb.xyz(0.0, 0.0, nb.mul(nb.named('mxs_age'), 0.8))), 2.0, 3.0, 0.5,
                distortion=0.4)
    f = nb.map_range(pz, 0.0, 1.0, 0.1, 0.65, interp='SMOOTHSTEP')
    push = nb.mul(nb.mul(nb.sub(nz.outputs['Fac'], 0.5), nb.mul(g.socket('Warp'), 2.0)), f)
    geo = _setpos(nb, geo, offset=nb.vmath('SCALE', nb.vmath('NORMALIZE', p), scale=nb.mul(push, nb.named('mxs_r'))))
    geo = nb.store(geo, 'mxs_n', nz.outputs['Fac'])
    geo = _storev(nb, geo, 'mxs_q', nb.vmath('ADD', rp, nb.xyz(0.0, 0.0, nb.mul(nb.named('mxs_age'), 0.8))))
    geo = nb.store(geo, 'mxs_h', pz)
    geo = _store_all(nb, geo, nb.clamp(lvl), nb.named('mxs_age'), pz, s_k)
    geo = nb.store(_drop_attr(nb, geo, 'mxs_p', 'mxs_r'), 'mx_part', 0.0)
    nb.link(_set_mat(nb, geo, g), g.out_socket('Geometry'))
    _defaults(g, t)
    return t


# ------------------------------------------------------------------------------------ MX Symbiote
@_builder('MX Symbiote')
def build_symbiote():
    """Bad Normals' symbiote tentacles (his Between mode): black goo reaching from one shape to another - roots on the
    side of the first that faces the second, each a tentacle to the nearest place on the second (Geometry
    Proximity), sagging and writhing on a noise that is 0 at both ends, thick where it holds on, thin between, a
    blob of goo at each end. The music: the tentacles reach out on the kick (each its own way, the next hit pulling
    them back), the bass writhes them harder, the snare twitches them. The cube and the monkey in clay (his
    #bcbcbc), the goo glossy black (#09090b)."""
    t = new_tree('MX Symbiote')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: the goo\'s sheen, each tentacle its band', 'The hits that throw the tentacles '
                   'out', 'The waveform (unused)')
    g.panel('Shapes')
    g.inp('From', 'OBJECT', description='Where the goo grows from (empty: his cube)')
    g.inp('To', 'OBJECT', description='What it reaches for (empty: none - his monkey is the default)')
    g.inp('Apart', 'FLOAT', 3.2, 0.0, 100.0, subtype='DISTANCE', description='How far apart the two stand')
    g.inp('To Size', 'FLOAT', 0.7, 0.01, 100.0, key='ToSize')
    g.inp('Layout', 'INT', 0, 0, 1, description='v38 (round 11: "have the connections be more in place of the 2 '
          'objects"): 0 side by side on the floor; 1 his frame - the first shape up in the air, the second below it '
          'facing you, the goo hanging from one onto the other (From Place, To Place, To Turn)')
    g.inp('From Place', 'VECTOR', (1.0, 0.35, 2.5), subtype='TRANSLATION', key='FromAt', description='Layout 1: where '
          'the first shape hangs')
    g.inp('From Turn', 'VECTOR', (0.12, -0.1, 0.4), subtype='EULER', key='FromTurn', description='Layout 1: how it '
          'is turned')
    g.inp('To Place', 'VECTOR', (-0.35, 0.0, 0.95), subtype='TRANSLATION', key='ToAt', description='Layout 1: where '
          'the second stands')
    g.inp('To Turn', 'VECTOR', (0.1, 0.0, 0.3), subtype='EULER', key='ToTurn', description='Layout 1: how it is '
          'turned (0: facing you)')
    g.panel('Tentacles')
    g.inp('Tentacles', 'INT', 18, 1, 400)
    g.inp('Thickness', 'FLOAT', 0.06, 0.001, 2.0, subtype='DISTANCE')
    g.inp('Writhe', 'FLOAT', 0.35, 0.0, 5.0, subtype='DISTANCE', description='How far the noise pushes them')
    g.inp('Sag', 'FLOAT', 0.25, -5.0, 5.0, subtype='DISTANCE')
    g.inp('Reach', 'FLOAT', 0.75, 0.0, 1.0, subtype='FACTOR', description='How far they reach, resting (1: all the way '
          'across)')
    g.inp('Kick Reach', 'FLOAT', 0.5, 0.0, 2.0, key='KickReach', description='How much further the kick throws them')
    g.inp('Bass Writhe', 'FLOAT', 0.8, 0.0, 5.0, key='BassWrithe')
    g.inp('Beat Pulse', 'FLOAT', 0.0, 0.0, 4.0, key='BeatPulse', description='v38 ("have the connected arms move to '
          'the beat"): a swelling running down every arm from the first shape to the second on each beat, bigger '
          'with the kick')
    g.inp('Pulse Width', 'FLOAT', 0.12, 0.01, 1.0, subtype='FACTOR', key='PulseW', description='How long the swelling '
          'is, a share of the arm')
    g.inp('Beat Swing', 'FLOAT', 0.0, 0.0, 4.0, subtype='DISTANCE', key='BeatSwing', description='v38: how far the '
          'arms swing to a new place on each beat (eased), their ends held')
    g.panel('Light')
    _glow_inputs(g, hit=0.5, rest=0.0, band=0.3)
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Goo: glossy black goo, the shapes in clay')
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
    seed = g.socket('Seed')
    half = nb.mul(g.socket('Apart'), 0.5)
    cube = nb.node('GeometryNodeMeshCube', {'Size': (1.0, 1.0, 1.0), 'Vertices X': 4, 'Vertices Y': 4,
                                            'Vertices Z': 4}).outputs['Mesh']
    src_g = nb.switch('GEOMETRY', _gt(nb, nb.node('GeometryNodeAttributeDomainSize', props={'component': 'MESH'},
                                                  inputs={'Geometry': _obj_geo(nb, g.socket('From'))}).outputs[
        'Face Count'], 0.5), cube, _obj_geo(nb, g.socket('From')))
    his = _gt(nb, g.socket('Layout'), 0.5)
    src_a = _xform(nb, src_g, loc=nb.xyz(nb.mul(half, -1.0), 0.0, 0.5))
    src_b = _xform(nb, src_g, loc=g.socket('FromAt'), rot=nb.node('FunctionNodeEulerToRotation', {
        'Euler': g.socket('FromTurn')}).outputs[0])
    src_g = nb.switch('GEOMETRY', his, src_a, src_b)
    tz = g.socket('ToSize')
    dst_a = _xform(nb, _obj_geo(nb, g.socket('To')), loc=nb.xyz(half, 0.0, 0.6),
                   rot=_rot_e(nb, 0.0, 0.0, -math.pi / 2.0), scale=nb.xyz(tz, tz, tz))
    dst_b = _xform(nb, _obj_geo(nb, g.socket('To')), loc=g.socket('ToAt'), rot=nb.node(
        'FunctionNodeEulerToRotation', {'Euler': g.socket('ToTurn')}).outputs[0], scale=nb.xyz(tz, tz, tz))
    dst_g = nb.switch('GEOMETRY', his, dst_a, dst_b)
    shapes = _join(nb, nb.store(src_g, 'mx_part', 0.0), nb.store(dst_g, 'mx_part', 1.0))
    shapes = nb.store(shapes, 'mx_glow', 0.0)
    # (v38: the way from the first to the second - +x side by side, else from From Place to To Place)
    dirv = nb.vmath('NORMALIZE', nb.vmath('SUBTRACT', g.socket('ToAt'), g.socket('FromAt')))
    dirv = nb.node('GeometryNodeSwitch', props={'input_type': 'VECTOR'},
                   inputs={'Switch': his, 'False': (1.0, 0.0, 0.0), 'True': dirv}).outputs[0]
    # the roots: points on the first shape's side facing the second
    dp = nb.node('GeometryNodeDistributePointsOnFaces', props={'distribute_method': 'RANDOM'},
                 inputs={'Mesh': src_g, 'Density': 60.0, 'Seed': seed})
    nrm = nb.out(dp, 'Normal')
    facing = _gt(nb, nb.vmath('DOT_PRODUCT', nrm, dirv), 0.3)
    roots = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT', 'mode': 'ALL'},
                    inputs={'Geometry': nb.out(dp, 'Points'), 'Selection': nb.sub(1.0, facing)}).outputs[0]
    ri = nb.index()
    keep = _lt(nb, ri, g.socket('Tentacles'))
    roots = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT', 'mode': 'ALL'},
                    inputs={'Geometry': roots, 'Selection': nb.sub(1.0, keep)}).outputs[0]
    prox = nb.node('GeometryNodeProximity', props={'target_element': 'FACES'},
                   inputs={'Target': dst_g, 'Source Position': nb.vmath('ADD', nb.position(), nb.xyz(
                       g.socket('Apart'), _rand(nb, -0.5, 0.5, nb.index(), nb.add(seed, 5)),
                       _rand(nb, -0.4, 0.4, nb.index(), nb.add(seed, 6))))})
    # (v38, his frame: each root to a place of its own on the second shape's side facing the first - the goo
    # spread over the top of its head - picked from points scattered there)
    tp = nb.node('GeometryNodeDistributePointsOnFaces', props={'distribute_method': 'RANDOM'},
                 inputs={'Mesh': dst_g, 'Density': 120.0, 'Seed': nb.add(seed, 12)})
    tface = _gt(nb, nb.vmath('DOT_PRODUCT', nb.out(tp, 'Normal'), dirv), -0.25)    # (gone: those not facing it)
    tpts = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT', 'mode': 'ALL'},
                   inputs={'Geometry': nb.out(tp, 'Points'), 'Selection': tface}).outputs[0]
    tn = nb.node('GeometryNodeAttributeDomainSize', props={'component': 'POINTCLOUD'},
                 inputs={'Geometry': tpts}).outputs['Point Count']
    tj = nb.float_to_int(nb.math('FLOOR', nb.mul(_rand(nb, 0.0, 0.999, nb.index(), nb.add(seed, 13)),
                                                 nb.math('MAXIMUM', tn, 1.0))))
    p1_his = nb.sample_index(tpts, nb.position(), tj, data_type='FLOAT_VECTOR')
    roots = _storev(nb, roots, 'mxs_p0', nb.position())
    roots = _storev(nb, roots, 'mxs_p1', nb.node('GeometryNodeSwitch', props={'input_type': 'VECTOR'}, inputs={
        'Switch': his, 'False': prox.outputs['Position'], 'True': p1_his}).outputs[0])
    rid = nb.index()
    roots = nb.store(roots, 'mxs_id', rid)
    # each reaches out: resting at Reach, thrown further on the kick (its own share), the snare twitching it
    reach = nb.clamp(nb.add(g.socket('Reach'), nb.mul(nb.mul(nb.math('MAXIMUM', kick, hit), g.socket('KickReach')),
                                                     _rand(nb, 0.4, 1.0, rid, nb.add(seed, 7)))))
    roots = nb.store(roots, 'mxs_reach', reach)
    lvl = _lvl(nb, g, _spec_smooth(nb, g, C, src, nb.mul(_rand(nb, 0.0, 1.0, rid, nb.add(seed, 8)),
                                                         nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.8))))
    roots = nb.store(roots, 'mx_glow', _hit_glow(nb, g, C, lvl, hit))
    line = nb.node('GeometryNodeCurvePrimitiveLine', {'Start': (0.0, 0.0, 0.0), 'End': (0.0, 0.0, 1.0)}).outputs[0]
    line = nb.node('GeometryNodeResampleCurve', {'Curve': line, 'Count': 36}).outputs[0]
    cr = _realize(nb, _inst(nb, roots, line))
    u = nb.node('GeometryNodeSplineParameter').outputs['Factor']
    p0, p1 = nb.named('mxs_p0', 'FLOAT_VECTOR'), nb.named('mxs_p1', 'FLOAT_VECTOR')
    rch = nb.named('mxs_reach')
    uu = nb.mul(u, rch)
    base = nb.mixv(uu, p0, p1)
    env = nb.math('SINE', nb.mul(uu, math.pi))
    wr = nb.mul(g.socket('Writhe'), nb.madd(nb.math('MINIMUM', bass, 1.5), g.socket('BassWrithe'), 1.0))
    wr = nb.mul(wr, nb.madd(snare, 0.4, 1.0))
    ncol = _noise(nb, nb.xyz(nb.mul(uu, 3.0), nb.mul(nb.named('mxs_id'), 1.7), 0.0), 1.19, 2.0, 0.5,
                  w=nb.mul(tsec, 0.35)).outputs['Color']
    off = nb.vmath('SCALE', nb.vmath('SUBTRACT', ncol, (0.5, 0.5, 0.5)), scale=nb.mul(nb.mul(wr, 2.0), env))
    sag = nb.xyz(0.0, 0.0, nb.mul(nb.mul(g.socket('Sag'), -1.0), env))
    # (v38: Beat Swing - each arm swung to a new place on every beat, eased, its ends held: across the way between
    # the shapes, each arm its own way)
    beat = _smooth(nb, C, 'ch_beat')
    sid = nb.named('mxs_id')
    sw_a = nb.add(nb.mul(_stepped(nb, beat, 3.0), 2.39996), nb.mul(sid, 1.7))
    side = nb.vmath('NORMALIZE', nb.vmath('CROSS_PRODUCT', dirv, (0.0, 0.0, 1.0)))
    upv = nb.vmath('NORMALIZE', nb.vmath('CROSS_PRODUCT', side, dirv))
    swing = nb.vmath('ADD', nb.vmath('SCALE', side, scale=nb.math('COSINE', sw_a)),
                     nb.vmath('SCALE', upv, scale=nb.mul(nb.math('SINE', sw_a), 0.5)))
    swing = nb.vmath('SCALE', swing, scale=nb.mul(nb.mul(g.socket('BeatSwing'), env),
                                                  _rand(nb, 0.4, 1.0, nb.float_to_int(sid), nb.add(seed, 14))))
    cr = _setpos(nb, cr, pos=nb.vmath('ADD', nb.vmath('ADD', nb.vmath('ADD', base, off), sag), swing))
    thick = nb.mul(g.socket('Thickness'), nb.madd(nb.math('POWER', nb.math('ABSOLUTE', nb.madd(u, 2.0, -1.0)), 1.5),
                                                  0.6, 0.45))
    thick = nb.mul(thick, _rand(nb, 0.7, 1.5, nb.float_to_int(nb.named('mxs_id')), nb.add(seed, 9)))
    # (v38: Beat Pulse - a swelling running down the arm from the first shape to the second over each beat, as big
    # as the kick that came with it; each arm a little behind or ahead of the others)
    ph = nb.math('FRACT', nb.add(beat, _rand(nb, -0.12, 0.12, nb.float_to_int(sid), nb.add(seed, 15))))
    dpu = nb.div(nb.sub(u, nb.madd(ph, 1.2, -0.1)), nb.math('MAXIMUM', g.socket('PulseW'), 0.01))
    bulge = nb.math('EXPONENT', nb.mul(_sq(nb, dpu), -1.0))
    from .groups_v26 import _fpb
    bk = _at_t(nb, C, react, nb.sub(C.frame, nb.mul(ph, _fpb(nb, C))), sock=True)
    thick = nb.mul(thick, nb.madd(nb.mul(bulge, g.socket('BeatPulse')), nb.madd(nb.math('MINIMUM', bk, 1.5), 0.6, 0.4),
                                  1.0))
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 8, 'Radius': 1.0}).outputs['Curve']
    tent = nb.node('GeometryNodeCurveToMesh', {'Curve': cr, 'Profile Curve': prof, 'Fill Caps': True,
                                               'Scale': thick}).outputs[0]      # (5.2: the radius no longer scales it)
    tent = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': tent}).outputs[0]
    blob = nb.node('GeometryNodeMeshUVSphere', {'Segments': 16, 'Rings': 8, 'Radius': 1.0}).outputs['Mesh']
    blob = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': blob}).outputs[0]
    br = nb.mul(g.socket('Thickness'), 2.2)
    blobs = _realize(nb, _inst(nb, roots, blob, scale=nb.xyz(br, br, nb.mul(br, 0.6))))
    goo = nb.store(_join(nb, tent, blobs), 'mx_part', 2.0)
    goo = _drop_attr(nb, goo, 'mxs_p0', 'mxs_p1', 'mxs_reach', 'mxs_id')
    geo = _join(nb, shapes, goo)
    geo = _store_all(nb, geo, nb.clamp(nb.mul(kick, 0.6)), 0.0, 0.0, kick)
    nb.link(_set_mat(nb, geo, g), g.out_socket('Geometry'))
    _defaults(g, t)
    return t
