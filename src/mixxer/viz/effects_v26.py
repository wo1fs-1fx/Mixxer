"""v26 Visualizer Effects: the artists' patterns and repeats (registered by effects.py after the Sim Lab's). Each is
closed form like the others: it reads the song's channels and clocks at the frame, so it plays, scrubs and renders
exactly with nothing running at render time.

Bad Normals:
  Kaleidoscope    his Mirror Dimension, in real 3D: the visualizer cut to a wedge round its middle (turned over by his
                  Fold, moved by his Push first, cut off at a rim) and repeated all the way round, every other wedge
                  mirrored, so the seams never show; in the picture, or round like a turntable for a shape that lies
                  down and runs back (ribbons, a city). It folds from a rosette to a star and back over each bar,
                  whirls a petal round on each bar, slowly turns through the mirrors, and the bass pumps the petals
  Pixel Drip      his pixel sort: thin square "pixel" streaks hang off it (down, sideways or up, the world's way),
                  as long as the bass stretches them plus his multifractal randomness, the tips brighter
Ducky 3D:
  Depth Echoes    his twist-frames corridor: copies of it recede away from you, each turned a little more round the
                  depth and dimmer, streaming one place toward you on every beat; the bass winds the corridor
MTR Animation:
  Shatter         his shatter: it splits into Voronoi shards that burst out from its middle, arc and tumble, then
                  come back together (on the drop, every bar or with a channel); the cracks glow through the build

Sizes are shares of the visualizer's own size, like the other effects. Directions that belong to the world (the
picture, the depth you look along, down) stay the world's however the layer is turned. The hidden-line curtains
(the black sheets hanging below the lines) are never copied, cut or burst: a copy or a shard leaves them behind.
"""
import math

from .effects import _FX, _en, _not, _or, _remove
from .effects_sim import FX_MAT, _join

V26_FX_VERSION = 2       # (2, v27: Mirror Dimension's Auto axis keeps a tube running back on Front)

# key: (label, artist, icon, what it does)
EFFECTS = {
    'KALEIDO': ('Kaleidoscope', 'Bad Normals', 'MOD_MIRROR',
                'A mirror kaleidoscope of it in 3D: it folds into a star over each bar, the bass pushes the petals '
                'apart'),
    'DRIP': ('Pixel Drip', 'Bad Normals', 'STRANDS',
             'Thin pixel streaks hang off it, stretching with the bass'),
    'DEPTH': ('Depth Echoes', 'Ducky 3D', 'MOD_ARRAY',
              'Copies of it recede into the distance, twisting, and stream toward you on every beat'),
    'SHATTER': ('Shatter', 'MTR Animation', 'MOD_EXPLODE',
                'It bursts into glowing shards on the drop and comes back together; the cracks glow in the build'),
}
GROUPS = [('Bad Normals', ['KALEIDO', 'DRIP']), ('Ducky 3D', ['DEPTH']), ('MTR Animation', ['SHATTER'])]
ORDER = [k for _, ks in GROUPS for k in ks]


# ====================================================================================== shared pieces
class _V26(_FX):
    """A v26 effect: its own version (rebuilt on its own when it changes)."""

    def __init__(self, key):
        super().__init__(key)
        self.version = V26_FX_VERSION


def _unturn(f):
    """The layer's turn, undone: a world direction (the picture, the depth, down) as one in its own space."""
    nb = f.nb
    so = nb.node('GeometryNodeSelfObject')
    oi = nb.node('GeometryNodeObjectInfo', props={'transform_space': 'ORIGINAL'}, inputs={'Object': nb.out(so)})
    inv = nb.node('FunctionNodeInvertRotation', {'Rotation': nb.out(oi, 'Rotation')})
    return inv.outputs[0]


def _local(nb, inv, v):
    return nb.node('FunctionNodeRotateVector', {'Vector': v, 'Rotation': inv}).outputs[0]


def _on(nb, value, domain='POINT', data_type='BOOLEAN'):
    """`value` worked out on `domain`, read where it is used: a point test read on a face holds for all its
    corners (a number read on a face is its corners' mean)."""
    return nb.node('GeometryNodeFieldOnDomain', props={'domain': domain, 'data_type': data_type},
                   inputs={'Value': value}).outputs[0]


def _dot(nb, a, b):
    return nb.vmath('DOT_PRODUCT', a, b)


def _hanging(f):
    """The hidden-line curtains (matte black sheets hanging 30 m below their lines), not a black solid that is part
    of the shape (the Op-Art Ring's slabs): the curtain's faces reaching well below the shape. A face field."""
    nb = f.nb
    _x, _y, z = nb.sep(nb.position())
    _a, _b, zmin = nb.sep(f.bmin)
    low = nb.compare('LESS_THAN', z, nb.sub(zmin, nb.madd(f.R, 0.25, 0.05)))
    return _or(nb, f.curtain, _not(nb, _on(nb, _not(nb, low))), 'AND')


def _rotate(nb, v, center, axis, angle):
    r = nb.node('ShaderNodeVectorRotate', props={'rotation_type': 'AXIS_ANGLE'},
                inputs={'Vector': v, 'Center': center, 'Axis': axis, 'Angle': angle})
    return nb.out(r, 'Vector')


def _extent(nb, f, axis):
    """How far the visualizer reaches along a direction (its box's extent: |ex ax| + |ey ay| + |ez az|)."""
    return _dot(nb, nb.vmath('SUBTRACT', f.bmax, f.bmin), nb.vmath('ABSOLUTE', axis))


def _ring(nb, count, center, inst, axis, angle, sel=None):
    """`count` copies of `inst` (its middle at the origin) round `center`, copy j turned `angle` (a field of j)
    round `axis`."""
    pts = nb.node('GeometryNodePoints', {'Count': count, 'Position': center})
    ins = {'Points': nb.out(pts, 'Points'), 'Instance': inst,
           'Rotation': nb.node('FunctionNodeAxisAngleToRotation', {'Axis': axis, 'Angle': angle}).outputs[0]}
    if sel is not None:
        ins['Selection'] = sel
    return nb.out(nb.node('GeometryNodeInstanceOnPoints', ins), 'Instances')


# ====================================================================================== Bad Normals
def build_kaleido():
    f = _V26('KALEIDO')
    g = f.g
    g.inp('Copies', 'INT', 6, 3, 12, description='Mirrored pairs round the middle (Bad Normals: 6): it is cut to a '
                                                 'wedge of 360 / (2 x Copies) degrees, repeated all the way round, '
                                                 'every other wedge mirrored')
    f.menu('Axis', 'Axis', 'Auto', 'Front: a kaleidoscope in the picture. Up: round like a turntable, seen from '
                                   'above, the wedge pointing at you. Auto: Up for a shape that lies down and runs '
                                   'back (ribbons, a city), else Front')
    g.inp('Fold', 'FLOAT', math.radians(10.0), -2 * math.pi, 2 * math.pi, subtype='ANGLE',
          description='It is turned over this much before it is cut (his Fold: a rosette folds into a star, then a '
                      'crown)')
    g.inp('Fold Swing', 'FLOAT', math.radians(30.0), -2 * math.pi, 2 * math.pi, subtype='ANGLE',
          description='How much further it folds over each step and back (a rosette to a star and back each bar)')
    g.inp('Push', 'FLOAT', 0.1, -1.0, 3.0, description='How far it is moved before it is cut (Front: up, out from '
                                                        'the middle; Up: back, so its front comes in), as a share of '
                                                        'its size (his: 0.4)')
    g.inp('Size', 'FLOAT', 1.4, 0.05, 4.0, description='How far out the kaleidoscope reaches, as a share of its size: '
                                                       'what lies beyond is cut away, like the rim of the tube')
    f.react('Bass', 'The channel that pushes it further (the petals pump on the wobble)')
    g.inp('Pump', 'FLOAT', 0.25, 0.0, 3.0, description='How much further a full hit pushes it, as a share of its '
                                                       'size')
    f.every('Bar', 'Every', 'A step every half beat, beat, two beats, bar, two or four bars: the fold swings out and '
                            'back once and it whirls round')
    g.inp('Spin', 'INT', 1, -6, 6, description='Petals it whirls round on each step (a whole petal: it lands on the '
                                               'same picture; 0: still)')
    g.inp('Snap', 'FLOAT', 4.0, 1.0, 20.0, description='How sharply it whirls on the step, then holds (1: an even turn '
                                                       'all the way)')
    g.inp('Drift', 'FLOAT', math.radians(1.0), -math.pi, math.pi, subtype='ANGLE',
          description='It slowly turns through the mirrors, per beat, so the pattern keeps changing (the motion that '
                      'isn\'t the music)')
    f.start()
    nb = f.nb
    n = g.socket('Copies')
    inv = _unturn(f)
    X, Y, Z = (_local(nb, inv, v) for v in ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)))
    # lying down: deep and wide but low (ribbons, a city); a tube running back (v27's Warp Tunnel) is as tall as it
    # is wide, so it stays Front
    deep = nb.compare('GREATER_THAN', _extent(nb, f, Y), nb.mul(_extent(nb, f, Z), 1.5))
    wide = nb.compare('GREATER_THAN', _extent(nb, f, X), nb.mul(_extent(nb, f, Z), 1.5))
    lying = nb.out(nb.node('FunctionNodeBooleanMath', {'Boolean': deep, 'Boolean_001': wide},
                           props={'operation': 'AND'}), 0)
    mode = nb.menu_switch(g.socket('Axis'), [('Auto', 0), ('Front', 1), ('Up', 2)], data_type='INT')
    up = nb.index_switch(mode, [lying, False, True], data_type='BOOLEAN')
    # Front: round the picture's axis (Y), the wedge pointing up, pushed up. Up: round the vertical, the wedge
    # pointing at you, pushed back (a shape's front is its newest part: it comes in to the rim)
    A = nb.switch('VECTOR', up, Y, Z)
    D = nb.switch('VECTOR', up, Z, nb.vmath('SCALE', Y, scale=-1.0))
    T = X
    R = nb.math('MAXIMUM', nb.mul(nb.math('MAXIMUM', _extent(nb, f, T), _extent(nb, f, D)), 0.5), 0.01)
    clk = f.clock()
    swing = nb.madd(nb.math('COSINE', nb.mul(nb.math('FRACT', clk), 2 * math.pi)), -0.5, 0.5)    # 0 -> 1 -> 0
    fold = nb.madd(g.socket('Fold Swing'), swing, g.socket('Fold'))
    petal = nb.div(2 * math.pi, n)
    spin = nb.mul(nb.mul(g.socket('Spin'), petal), f.stepped(clk, g.socket('Snap')))
    push = nb.mul(nb.mul(nb.madd(f.ch(), g.socket('Pump'), g.socket('Push')), R), nb.switch('FLOAT', up, 1.0, -1.0))
    # his master: turned over about the wedge's tangent, turned through the mirrors, moved along the wedge
    geo = nb.store(f.geo, 'mx_fx_h', _hanging(f), data_type='BOOLEAN', domain='FACE')
    P = nb.position()
    p = _rotate(nb, _rotate(nb, P, f.ctr, T, fold), f.ctr, A, nb.mul(f.beat, g.socket('Drift')))
    p = nb.vmath('ADD', p, nb.vmath('SCALE', D, scale=push))
    geo = nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Position': p}).outputs[0]
    # the cut: a face goes when all its corners are outside the wedge or beyond the rim (the seams overlap a hair
    # rather than gap); the curtains always go (they hang far out of any wedge)
    q = nb.vmath('SUBTRACT', nb.position(), f.ctr)
    qt, qd = _dot(nb, q, T), _dot(nb, q, D)
    th = nb.math('ARCTAN2', qt, qd)
    out = nb.compare('GREATER_THAN', nb.math('ABSOLUTE', th), nb.add(nb.div(math.pi / 2, n), 1e-4))
    rim = nb.compare('GREATER_THAN', nb.vmath('LENGTH', nb.xyz(qt, qd, 0.0)), nb.mul(g.socket('Size'), R))
    gone = _or(nb, nb.named('mx_fx_h', 'BOOLEAN'), _on(nb, _or(nb, out, rim)))
    cut = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'FACE', 'mode': 'ALL'},
                  inputs={'Geometry': geo, 'Selection': gone}).outputs[0]
    cut = _remove(nb, cut, 'mx_fx_h')
    base = nb.node('GeometryNodeTransform', {'Geometry': cut,
                                             'Translation': nb.vmath('SCALE', f.ctr, scale=-1.0)}).outputs[0]
    # the mirror image across the wedge's middle (faces flipped back so they still face out)
    m = nb.position()
    mir = nb.vmath('SUBTRACT', m, nb.vmath('SCALE', T, scale=nb.mul(_dot(nb, m, T), 2.0)))
    mirrored = nb.node('GeometryNodeSetPosition', {'Geometry': base, 'Position': mir}).outputs[0]
    mirrored = nb.node('GeometryNodeFlipFaces', {'Mesh': mirrored}).outputs[0]
    # wedge 2k: the master turned k petals; wedge 2k + 1: its mirror image turned k and a half; the whole whirls
    # Spin petals a step (a whole petal lands on the same picture: seamless)
    j = nb.index()
    even = _ring(nb, n, f.ctr, base, A, nb.madd(j, petal, spin))
    odd = _ring(nb, n, f.ctr, mirrored, A, nb.madd(nb.add(j, 0.5), petal, spin))
    real = nb.node('GeometryNodeRealizeInstances', {'Geometry': _join(nb, even, odd)}).outputs[0]
    return f.finish(real)


def build_drip():
    f = _V26('DRIP')
    g = f.g
    g.inp('Streaks', 'INT', 1200, 0, 20000, description='How many streaks, spread over its faces')
    f.menu('Direction', 'Dir', 'Down', 'Which way they run: Down (they drip), Sideways (a glitch) or Up (rising '
                                       'heat), the world\'s way however the layer is turned')
    f.menu('Roots', 'Roots', 'Outside', 'Where they grow: Outside, from the sides and the faces they run toward, so '
                                        'they always show (down: they hang off its sides and underneath). '
                                        'Through, from the faces they run away from, through the shape (Bad '
                                        'Normals\': down from the tops; thin or open shapes). All, every face')
    g.inp('Length', 'FLOAT', 0.08, 0.0, 2.0, description='How long they are when it is quiet, as a share of its '
                                                         'size')
    f.react('Bass', 'The channel that stretches them (on the wobble)')
    g.inp('Stretch', 'FLOAT', 0.22, 0.0, 3.0, description='How much longer a full hit makes them, as a share of its '
                                                          'size')
    g.inp('Random', 'FLOAT', 0.18, 0.0, 2.0, description='Extra length from his multifractal noise, as a share of its '
                                                         'size (Bad Normals: 0.1 m on a 1.2 m hand)')
    g.inp('Width', 'FLOAT', 0.004, 0.0002, 0.05, description='How wide a pixel is, as a share of its size (Bad '
                                                            'Normals: 4 mm on a 1.2 m hand)')
    g.inp('Tips', 'FLOAT', 1.2, 0.0, 10.0, description='How much brighter the tips glow')
    g.inp('Drift', 'FLOAT', 0.08, 0.0, 2.0, description='How fast the lengths shift on their own, per beat (the '
                                                        'motion that isn\'t the music)')
    f.seed()
    f.start(extra=[FX_MAT])
    nb = f.nb
    seed = g.socket('Seed')
    # sizes as the camera sees it (half the larger of its width and height): a deep field of lines is no wider
    ex, _ey, ez = nb.sep(nb.vmath('SUBTRACT', f.bmax, f.bmin))
    R = nb.math('MAXIMUM', nb.mul(nb.math('MAXIMUM', ex, ez), 0.5), 0.01)
    inv = _unturn(f)
    d = _local(nb, inv, nb.menu_switch(g.socket('Dir'), [('Down', (0.0, 0.0, -1.0)), ('Sideways', (1.0, 0.0, 0.0)),
                                                         ('Up', (0.0, 0.0, 1.0))], data_type='VECTOR'))
    # the roots: faces picked by a stable hash of their index (Distribute Points would flicker), a soft weight
    # by which way each faces (so a streak shrinks away rather than pops as the shape turns)
    nrm = nb.out(nb.node('GeometryNodeInputNormal'), 'Normal')
    nd = _dot(nb, nrm, d)
    toward = f.smooth(nd, -0.45, -0.15)
    roots = nb.menu_switch(g.socket('Roots'), [('Outside', 0), ('Through', 1), ('All', 2)], data_type='INT')
    w = nb.index_switch(roots, [toward, nb.sub(1.0, toward), 1.0], data_type='FLOAT')
    shape = _not(nb, f.curtain)
    st = nb.node('GeometryNodeAttributeStatistic', props={'data_type': 'FLOAT', 'domain': 'FACE'},
                 inputs={'Geometry': f.geo, 'Selection': shape, 'Attribute': 1.0})
    share = nb.div(g.socket('Streaks'), nb.math('MAXIMUM', _en(st, 'Sum'), 1.0))
    idx = nb.index()
    hsh = nb.node('FunctionNodeRandomValue', props={'data_type': 'FLOAT'}, inputs={'ID': idx, 'Seed': seed})
    pick = _or(nb, nb.compare('LESS_THAN', nb.out(hsh, 'Value'), share), shape, 'AND')
    pick = _or(nb, pick, nb.compare('GREATER_THAN', w, 0.02), 'AND')
    geo = nb.store(f.geo, 'mx_fx_w', w, domain='FACE')
    geo = nb.store(geo, 'mx_fx_n', nrm, data_type='FLOAT_VECTOR', domain='FACE')
    geo = nb.store(geo, 'mx_fx_id', idx, data_type='INT', domain='FACE')
    m2p = nb.node('GeometryNodeMeshToPoints', props={'mode': 'FACES'}, inputs={'Mesh': geo, 'Selection': pick})
    pts = nb.out(m2p, 'Points')
    # the length: base + depth x channel, plus his multifractal (Scale 24, Detail 4, Roughness 0.64, Lacunarity
    # 2) over the visualizer's own coordinates (along it, back in time), normalised by its min and max
    u = f.attr('mx_u', 0.5)
    a = f.attr('mx_age', 0.0)
    nz = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '4D', 'noise_type': 'MULTIFRACTAL'},
                 inputs={'Vector': nb.xyz(u, a, nb.mul(seed, 0.173)), 'W': nb.mul(f.beat, g.socket('Drift')),
                         'Scale': 24.0, 'Detail': 4.0, 'Roughness': 0.64, 'Lacunarity': 2.0})
    mm = nb.node('GeometryNodeFieldMinAndMax', props={'data_type': 'FLOAT', 'domain': 'POINT'},
                 inputs={'Value': nb.out(nz, 'Fac')})
    nzn = nb.map_range(nb.out(nz, 'Fac'), _en(mm, 'Min'), nb.math('MAXIMUM', _en(mm, 'Max'),
                                                                   nb.add(_en(mm, 'Min'), 1e-4)), 0.0, 1.0)
    jit = nb.node('FunctionNodeRandomValue', props={'data_type': 'FLOAT'},
                  inputs={'ID': nb.named('mx_fx_id', 'INT'), 'Seed': nb.add(seed, 7.0)})
    extra = nb.mul(g.socket('Random'), nb.madd(nzn, 0.7, nb.mul(nb.out(jit, 'Value'), 0.3)))
    ln = nb.mul(nb.add(nb.madd(f.ch(), g.socket('Stretch'), g.socket('Length')), extra), R)
    ln = nb.math('MAXIMUM', nb.mul(ln, nb.named('mx_fx_w')), 1e-4)
    wd = nb.mul(g.socket('Width'), R)
    # a pixel: a square streak hanging from its root, a hair off the face (off a side face it runs down
    # alongside it, not through it)
    lift = nb.vmath('SCALE', nb.named('mx_fx_n', 'FLOAT_VECTOR'), scale=nb.mul(wd, 0.6))
    rp = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Offset': lift}).outputs[0]
    cube = nb.node('GeometryNodeMeshCube', {'Size': (1.0, 1.0, 1.0)}).outputs['Mesh']
    cube = nb.node('GeometryNodeTransform', {'Geometry': cube, 'Translation': (0.0, 0.0, -0.5)}).outputs[0]
    _cx, _cy, cz = nb.sep(nb.position())
    cube = nb.store(cube, 'mx_fx_t', nb.mul(cz, -1.0))                  # 0 at the root .. 1 at the tip
    al = nb.node('FunctionNodeAlignRotationToVector', props={'axis': 'Z', 'pivot_axis': 'AUTO'},
                 inputs={'Vector': nb.vmath('SCALE', d, scale=-1.0)})
    iop = nb.node('GeometryNodeInstanceOnPoints', {'Points': rp, 'Instance': cube, 'Rotation': nb.out(al),
                                                   'Scale': nb.xyz(wd, wd, ln)})
    real = nb.node('GeometryNodeRealizeInstances', {'Geometry': nb.out(iop, 'Instances')}).outputs[0]
    tip = nb.named('mx_fx_t')
    streaks = f.light(real, nb.madd(tip, g.socket('Tips'), 1.0), nb.mul(tip, nb.mul(g.socket('Tips'), 0.15)))
    streaks = nb.node('GeometryNodeSetShadeSmooth', props={'domain': 'FACE'},
                      inputs={'Geometry': streaks, 'Shade Smooth': False}).outputs[0]
    streaks = nb.node('GeometryNodeSetMaterial', {'Geometry': streaks, 'Material': g.socket('FxMat')}).outputs[0]
    for at in ('mx_fx_w', 'mx_fx_n', 'mx_fx_id', 'mx_fx_t'):
        streaks = _remove(nb, streaks, at)
    return f.finish(_join(nb, f.geo, streaks))


# ====================================================================================== Ducky 3D
def build_depth():
    f = _V26('DEPTH')
    g = f.g
    g.inp('Echoes', 'INT', 6, 1, 16, description='Copies of it receding behind it, away from you')
    g.inp('Spacing', 'FLOAT', 1.0, 0.1, 10.0, description='How far apart they are (1: one behind the other, each its '
                                                          'own depth back, or half its width for a flat one)')
    f.every('Beat', 'Every', 'They stream one place toward you every half beat, beat, two beats, bar, two or four '
                             'bars')
    g.inp('Snap', 'FLOAT', 3.0, 1.0, 20.0, description='How sharply they move up on the step, then hold (1: an even '
                                                       'glide)')
    g.inp('Twist', 'FLOAT', math.radians(8.0), -math.pi, math.pi, subtype='ANGLE',
          description='Each place further back is turned this much more round the depth (Ducky 3D\'s twisting '
                      'corridor)')
    f.react('Bass', 'The channel that winds the corridor further (the wobble writhes it)')
    g.inp('Wind', 'FLOAT', math.radians(10.0), -math.pi, math.pi, subtype='ANGLE',
          description='The extra turn a place at a full hit')
    g.inp('Coil', 'FLOAT', 1.0, 0.0, 6.0, description='How far below its middle the corridor turns, as a share of its '
                                                      'size: the echoes coil out from behind it as it winds (0: each '
                                                      'turns in place, straight behind it)')
    g.inp('Fade', 'FLOAT', 0.8, 0.0, 1.0, subtype='FACTOR', description='Each echo\'s glow against the one in front of '
                                                                       'it')
    f.start()
    nb = f.nb
    inv = _unturn(f)
    A = _local(nb, inv, (0.0, 1.0, 0.0))                         # away from you, along the camera's look
    Z = _local(nb, inv, (0.0, 0.0, 1.0))
    across = nb.math('MAXIMUM', _extent(nb, f, _local(nb, inv, (1.0, 0.0, 0.0))), _extent(nb, f, Z))
    unit = nb.math('MAXIMUM', nb.math('MAXIMUM', _extent(nb, f, A), nb.mul(across, 0.5)), 0.01)
    gap = nb.mul(unit, g.socket('Spacing'))
    pivot = nb.vmath('SUBTRACT', f.ctr, nb.vmath('SCALE', Z, scale=nb.mul(nb.mul(across, 0.5), g.socket('Coil'))))
    N = g.socket('Echoes')
    s = f.ease(nb.math('FRACT', f.clock()), g.socket('Snap'))    # how far this step's surge has got
    k = nb.index()                                              # 0: the visualizer itself, 1..: its echoes
    dd = nb.sub(k, nb.mul(s, nb.math('MINIMUM', k, 1.0)))       # echo k's place back (in places): k - s
    tw = nb.madd(f.ch(), g.socket('Wind'), g.socket('Twist'))
    # each place back turned a little more: the corridor's shape stays put and the echoes flow through it; they
    # fade in at the far end and out as they reach the visualizer
    w = nb.mul(nb.math('POWER', g.socket('Fade'), dd), f.smooth(dd, 0.0, 1.0))
    w = nb.mul(w, nb.sub(1.0, f.smooth(dd, nb.sub(N, 1.0), N)))
    first = nb.compare('LESS_THAN', k, 0.5)
    w = nb.switch('FLOAT', first, w, 1.0)
    # one realize: the visualizer as it is on point 0, the echoes without their curtains on the others, each turned
    # round the depth about the coil's axis (below its middle), k places back
    back = nb.vmath('SCALE', pivot, scale=-1.0)
    whole = nb.node('GeometryNodeTransform', {'Geometry': f.geo, 'Translation': back}).outputs[0]
    bare = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'FACE', 'mode': 'ALL'},
                   inputs={'Geometry': f.geo, 'Selection': _hanging(f)}).outputs[0]
    bare = nb.node('GeometryNodeTransform', {'Geometry': bare, 'Translation': back}).outputs[0]
    pos = nb.vmath('ADD', pivot, nb.vmath('SCALE', A, scale=nb.mul(dd, gap)))
    pts = nb.node('GeometryNodePoints', {'Count': nb.math('ADD', N, 1.0), 'Position': pos})
    pts_w = nb.store(nb.out(pts, 'Points'), 'mx_fx_w', w)
    rot = nb.node('FunctionNodeAxisAngleToRotation', {'Axis': A, 'Angle': nb.mul(dd, tw)}).outputs[0]
    itself = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts_w, 'Selection': first, 'Instance': whole})
    echoes = nb.node('GeometryNodeInstanceOnPoints', {
        'Points': pts_w, 'Instance': bare, 'Rotation': rot,
        'Selection': _or(nb, _not(nb, first), nb.compare('GREATER_THAN', w, 0.004), 'AND')})
    real = nb.node('GeometryNodeRealizeInstances', {'Geometry': _join(nb, nb.out(itself, 'Instances'),
                                                                      nb.out(echoes, 'Instances'))}).outputs[0]
    return f.finish(_remove(nb, f.light(real, f.attr('mx_fx_w', 1.0)), 'mx_fx_w'))


# ====================================================================================== MTR Animation
def build_shatter():
    f = _V26('SHATTER')
    g = f.g
    f.menu('Burst On', 'BurstOn', 'Drop', 'Drop: it bursts as the drop hits and comes back together as it ends. Each '
                                          'Bar: it bursts on every downbeat and comes back over the bar. Channel: '
                                          'it bursts with the React To channel')
    f.react('Kick', 'Channel: what bursts it. Drop and Each Bar: what pushes the shards further while they are out')
    g.inp('Rest', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='Channel: how much stays burst between hits')
    g.inp('Pump', 'FLOAT', 0.2, 0.0, 3.0, description='Drop and Each Bar: how much further a full hit pushes the '
                                                      'shards while they are out')
    g.inp('Cells', 'FLOAT', 4.0, 0.5, 40.0, description='How many shards across (bigger: smaller shards)')
    g.inp('Spread', 'FLOAT', 0.45, 0.0, 4.0, description='How far the shards fly out, as a share of its size')
    g.inp('Lift', 'FLOAT', 0.25, 0.0, 3.0, description='How high they arc on the way out and back, as a share of its '
                                                       'size')
    g.inp('Tumble', 'FLOAT', 2.5, 0.0, 20.0, subtype='ANGLE', description='How far they tumble at full burst (MTR: '
                                                                         'up to about 290 degrees)')
    g.inp('Rock', 'FLOAT', math.radians(20.0), 0.0, math.pi, subtype='ANGLE',
          description='How far they keep rocking while they are out, over two bars (the motion that isn\'t the '
                      'music)')
    g.inp('Cracks', 'FLOAT', 5.0, 0.0, 40.0, description='How bright the cracks glow, growing through the build-up')
    g.inp('Hot', 'FLOAT', 3.0, 0.0, 40.0, description='How bright the shards\' broken edges glow while they are out')
    f.seed()
    f.start()
    nb, C = f.nb, f.C
    seed = g.socket('Seed')
    ex, _ey, ez = nb.sep(nb.vmath('SUBTRACT', f.bmax, f.bmin))
    R = nb.math('MAXIMUM', nb.mul(nb.math('MAXIMUM', ex, ez), 0.5), 0.01)
    ch = f.ch()
    # Burst, one reversible number. The drop is a step: its last half second averaged, so the shards fly out
    # over it (closed form: the channel read a few frames back) rather than jump
    taps = 12
    hop = nb.div(g.socket('FPS'), 2.0 * taps)
    drop = None
    for i in range(taps):
        v = C.chan_at('ch_drop', nb.sub(C.frame, nb.mul(hop, float(i))))
        drop = v if drop is None else nb.add(drop, v)
    drop = nb.mul(drop, 1.0 / taps)
    # Each Bar: out fast on the downbeat, back together by 85 % of the bar, whole until the next one
    ph = nb.math('MINIMUM', nb.div(nb.math('FRACT', f.bar), 0.85), 1.0)
    bar = nb.math('SINE', nb.mul(nb.math('SQRT', ph), math.pi))
    mode = nb.menu_switch(g.socket('BurstOn'), [('Drop', 0), ('Each Bar', 1), ('Channel', 2)], data_type='INT')
    B = nb.clamp(nb.index_switch(mode, [drop, bar, f.amp(ch, g.socket('Rest'))], data_type='FLOAT'))
    e = f.ease(B, 3.0)                                          # MTR: 1 - (1 - Burst)^3
    pump = nb.switch('FLOAT', nb.compare('EQUAL', mode, 2, data_type='INT'), nb.madd(ch, g.socket('Pump'), 1.0),
                     1.0)
    build = C.chan_at('ch_build', C.frame)
    # the cells: of its own coordinates (along it, back in time), so a shard keeps its faces whatever the music
    # does to the shape; one piece with no history (an orb) uses directions from its middle (it only moves
    # along them)
    x01 = nb.div(nb.sub(nb.sep(nb.position())[0], nb.sep(f.bmin)[0]), nb.math('MAXIMUM', ex, 1e-4))
    u = f.attr('mx_u', x01)
    a = f.attr('mx_age', 0.0)
    pid = nb.node('GeometryNodeAttributeStatistic', props={'data_type': 'FLOAT', 'domain': 'POINT'},
                  inputs={'Geometry': f.geo, 'Attribute': f.piece_id()})
    ages = nb.node('GeometryNodeAttributeStatistic', props={'data_type': 'FLOAT', 'domain': 'POINT'},
                   inputs={'Geometry': f.geo, 'Selection': _not(nb, f.curtain), 'Attribute': a})
    one = _or(nb, nb.compare('LESS_THAN', _en(pid, 'Max'), 4.5), nb.compare('LESS_THAN', _en(ages, 'Range'), 0.01),
              'AND')
    cells = g.socket('Cells')
    off = nb.xyz(nb.mul(seed, 1.618), nb.mul(seed, 2.718), 0.0)
    q_own = nb.vmath('ADD', nb.xyz(nb.mul(u, cells), nb.mul(a, cells), 0.0), off)
    q_dir = nb.vmath('ADD', nb.vmath('SCALE', nb.vmath('NORMALIZE', nb.vmath('SUBTRACT', nb.position(), f.ctr)),
                                     scale=nb.mul(cells, 0.5)), off)

    def vor(dims, vec, feature):
        return nb.node('ShaderNodeTexVoronoi', props={'voronoi_dimensions': dims, 'feature': feature},
                       inputs={'Vector': vec, 'Scale': 1.0, 'Randomness': 1.0})
    # (each worked out once and stored: a field is worked out again for every node that reads it)
    key = nb.switch('VECTOR', one, _en(vor('2D', q_own, 'F1'), 'Color'), _en(vor('3D', q_dir, 'F1'), 'Color'))
    geo = nb.store(f.geo, 'mx_fx_k', key, data_type='FLOAT_VECTOR')
    k = nb.named('mx_fx_k', 'FLOAT_VECTOR')
    geo = nb.store(geo, 'mx_fx_c', nb.out(nb.node('FunctionNodeHashValue', props={'data_type': 'VECTOR'},
                                                  inputs={'Value': k}), 'Hash'), data_type='INT')
    # the crack web: the cells' borders glow, wider and brighter through the build, flickering; hot on the burst
    dist = nb.switch('FLOAT', one, nb.out(vor('2D', q_own, 'DISTANCE_TO_EDGE'), 'Distance'),
                     nb.out(vor('3D', q_dir, 'DISTANCE_TO_EDGE'), 'Distance'))
    web = nb.sub(1.0, f.smooth(dist, 0.0, nb.madd(build, 0.06, 0.03)))
    kr, kg, kb = nb.sep(k)                                      # the cell's own random numbers
    flick = nb.madd(nb.math('SINE', nb.madd(f.beat, nb.madd(kr, 4.0, 3.0), nb.mul(kg, 2 * math.pi))), 0.42, 0.58)
    crack = nb.mul(web, nb.madd(nb.mul(nb.math('POWER', build, 1.5), g.socket('Cracks')), flick,
                                nb.mul(e, g.socket('Hot'))))
    geo = nb.store(geo, 'mx_fx_x', crack)
    lit = nb.named('mx_fx_x')
    geo = f.light(geo, nb.add(lit, 1.0), nb.mul(lit, 0.25))
    # off: the curtains (they would tear) and the faces bridging two shards
    spread_k = nb.add(nb.sub(_on(nb, nb.mul(kr, kr), data_type='FLOAT'),
                             nb.math('POWER', _on(nb, kr, data_type='FLOAT'), 2.0)),
                      nb.sub(_on(nb, nb.mul(kg, kg), data_type='FLOAT'),
                             nb.math('POWER', _on(nb, kg, data_type='FLOAT'), 2.0)))
    split = _or(nb, _hanging(f), nb.compare('GREATER_THAN', spread_k, 1e-9))
    burst = nb.compare('GREATER_THAN', e, 0.002)
    dl = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'FACE', 'mode': 'ALL'},
                 inputs={'Geometry': geo, 'Selection': _or(nb, split, burst, 'AND')}).outputs[0]
    # each shard: out from the middle (MTR: away from the impact, jittered), an arc on the way, a tumble about a
    # random axis, rocking while it is out
    cid = nb.named('mx_fx_c', 'INT')
    acc = nb.node('GeometryNodeAccumulateField', props={'data_type': 'FLOAT_VECTOR', 'domain': 'POINT'},
                  inputs={'Value': nb.position(), 'Group ID': cid})
    cnt = nb.node('GeometryNodeAccumulateField', props={'data_type': 'FLOAT', 'domain': 'POINT'},
                  inputs={'Value': 1.0, 'Group ID': cid})
    dl = nb.store(dl, 'mx_fx_s', nb.vmath('SCALE', _en(acc, 'Total'),
                                          scale=nb.div(1.0, nb.math('MAXIMUM', _en(cnt, 'Total'), 1.0))),
                  data_type='FLOAT_VECTOR')
    cs = nb.named('mx_fx_s', 'FLOAT_VECTOR')

    # a shard's random numbers: its cell's colour, and one white noise of it (the Seed takes another set)
    wn = nb.node('ShaderNodeTexWhiteNoise', props={'noise_dimensions': '4D'},
                 inputs={'Vector': k, 'W': nb.mul(seed, 0.618)})
    r1, r2, r3 = nb.sep(nb.out(wn, 'Color'))
    ax = nb.vmath('NORMALIZE', nb.vmath('SUBTRACT', k, (0.5, 0.5, 0.5)))
    jit = nb.vmath('SUBTRACT', nb.xyz(r3, kb, nb.out(wn, 'Value')), (0.5, 0.5, 0.5))
    way = nb.vmath('NORMALIZE', nb.vmath('ADD', nb.vmath('NORMALIZE', nb.vmath('SUBTRACT', cs, f.ctr)),
                                         nb.vmath('SCALE', jit, scale=0.9)))
    fly = nb.mul(nb.mul(nb.mul(g.socket('Spread'), R), nb.madd(r1, 0.6, 0.4)), nb.mul(e, pump))
    arc = nb.mul(nb.mul(nb.mul(nb.mul(4.0, e), nb.sub(1.0, e)), nb.mul(g.socket('Lift'), R)), nb.add(r2, 0.4))
    rock = nb.math('SINE', nb.madd(f.beat, math.pi / 4.0, nb.mul(r3, 2 * math.pi)))          # 8 beats a swing
    ang = nb.mul(e, nb.madd(g.socket('Tumble'), nb.madd(r2, 2.0, -1.0), nb.mul(g.socket('Rock'), rock)))
    spun = _rotate(nb, nb.position(), cs, ax, ang)
    move = nb.vmath('ADD', nb.vmath('SCALE', way, scale=fly), nb.xyz(0.0, 0.0, arc))
    sp = nb.node('GeometryNodeSetPosition', {'Geometry': dl, 'Position': nb.vmath('ADD', spun, move)}).outputs[0]
    out = sp
    for at in ('mx_fx_k', 'mx_fx_c', 'mx_fx_x', 'mx_fx_s'):
        out = _remove(nb, out, at)
    # nothing to do between the drops with no build-up: the visualizer as it is (one single-value switch)
    idle = _or(nb, nb.compare('LESS_THAN', e, 1e-5),
               nb.compare('LESS_THAN', nb.mul(build, g.socket('Cracks')), 1e-4), 'AND')
    sw = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'},
                 inputs={'Switch': idle, 'False': out, 'True': f.geo})
    return f.finish(sw.outputs[0])


BUILD = {'KALEIDO': build_kaleido, 'DRIP': build_drip, 'DEPTH': build_depth, 'SHATTER': build_shatter}
for _f in BUILD.values():
    _f.version = V26_FX_VERSION
