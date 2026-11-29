"""Visualizer Effects from the Sim Lab: its line simulations, rebuilt so they play, scrub and render exactly.

The Sim Lab (~/Desktop/Sim Lab, its review page) builds its sims with simulation zones, which only step forward
from the first frame. A visualizer has to show any frame of the song on its own, so each sim here is rebuilt
without one: closed form (Pendulum Wave, Chladni), a path precomputed once and shipped with Mixxer (the
attractors, the double pendulums: simpaths.py), the curl flow integrated afresh every frame (Curl Flow, Flow
Trails), or a short window of the song's own history (Cable Whip, Kelp Sway, Wind Gusts: a damped response to the
channel over the last second and a half, read where the wave has got to).

  Curl Flow        GN1: the lines are carried along a curl-noise flow (divergence-free, so it never bunches up),
                   with a swirl round the middle; further when it is loud
  Flow Trails      GN1: glowing tapered trails stream off the lines through the same flow, longer when it is loud
  Attractor        GN5-7, GN17-20: the lines fly round a strange attractor (Lorenz, Aizawa, Thomas, Halvorsen,
                   Rossler, Dadras, Sprott), the kicks pushing them on, its trails following one behind another
  Chaos Pendulums  GN16: the lines are the trails of 24 double pendulums let go a ten-thousandth of a radian apart:
                   they swing as one, then fan out (the butterfly effect); let go again every few bars
  Pendulum Wave    GN21: fifteen pendulums along the line, each a swing a cycle faster than the last (10, 11, 12
                   ...), the line running through their bobs: it slides out of step into a travelling wave, a snake,
                   two rows, three groups, then lines up again on the cycle's downbeat
  Cable Whip       GN2: the kick plucks the line like a heavy cable: a damped wave runs out from where it is held
  Kelp Sway        BI11: held at one end, the line sways with the swell (the bass), the far end lagging behind
  Chladni          GN15: standing waves; every bar a new resonance, the still nodal lines glowing where the sand
                   would gather
  Wind Gusts       BI6: gust patches race across the lines, lifting and lighting them; behind each the lines ring
                   back and forth (about once a beat) and settle
  Tesla Arcs       GN13: jagged arcs fork off the lines on the hits, re-striking every couple of frames

Sizes are shares of the visualizer's size as the camera sees it (half the larger of its width and height), so a long
tunnel or a deep field of lines is measured by what the camera frames, not by its depth.
"""
import math

from .effects import _FX, _en, _not, _remove

SIM_VERSION = 1
EFFECTS = {
    'CURL': ('Curl Flow', 'Sim Lab', 'FORCE_TURBULENCE',
             'The lines are carried along a swirling flow that never bunches up, further when it is loud'),
    'TRAILS': ('Flow Trails', 'Sim Lab', 'FORCE_FLUIDFLOW',
               'Glowing trails stream off the lines through the flow, longer when it is loud'),
    'ATTRACTOR': ('Attractor', 'Sim Lab', 'FORCE_VORTEX',
                  'The lines fly round a strange attractor (Lorenz, Aizawa, Thomas ...), the kicks pushing them on'),
    'CHAOS': ('Chaos Pendulums', 'Sim Lab', 'PHYSICS',
              'The lines trail double pendulums let go a hair apart: they swing as one, then fan out'),
    'PENWAVE': ('Pendulum Wave', 'Sim Lab', 'IPO_ELASTIC',
                'Each point swings at its own rate: the line slides into waves and snakes, then lines up again'),
    'WHIP': ('Cable Whip', 'Sim Lab', 'OUTLINER_OB_CURVE',
             'The kick plucks the line like a heavy cable: a wave runs out from where it is held and rings'),
    'KELP': ('Kelp Sway', 'Sim Lab', 'MOD_WAVE',
             'Held at one end, the line sways with the bass, its far end lagging and swinging wider'),
    'CHLADNI': ('Chladni', 'Sim Lab', 'MESH_GRID',
                'Standing waves: a new resonance every bar, the still nodal lines glowing like sand'),
    'GUSTS': ('Wind Gusts', 'Sim Lab', 'FORCE_WIND',
              'Gusts race across, lifting and lighting the lines; behind each they ring and settle'),
    'TESLA': ('Tesla Arcs', 'Sim Lab', 'LIGHT',
              'Jagged arcs fork off the lines on the hits'),
}
ORDER = ['CURL', 'TRAILS', 'ATTRACTOR', 'CHAOS', 'PENWAVE', 'WHIP', 'KELP', 'CHLADNI', 'GUSTS', 'TESLA']
# chladni plate modes (n, m): the Sim Lab's five resonances, then three more
MODES = [(2, 4), (4, 6), (2, 8), (6, 8), (4, 10), (3, 5), (1, 7), (5, 9)]
DIRS = [('Up', (0.0, 0.0, 1.0)), ('Depth', (0.0, 1.0, 0.0)), ('Along', (1.0, 0.0, 0.0))]
PIVOT = 0.35                       # Chaos Pendulums: the pivot sits this far above the middle (in its size)


# ====================================================================================== shared pieces
class _Sim(_FX):
    """An effect from the Sim Lab: sizes are shares of the visualizer's size as the camera sees it, half the larger
    of its width and height (the Looks look along +Y), so a long tunnel or a deep field of lines is measured by what
    the camera frames, not by its depth."""

    def __init__(self, key):
        super().__init__(key)
        self.version = SIM_VERSION

    def start(self, extra=()):
        super().start(extra)
        nb = self.nb
        ex, _ey, ez = nb.sep(nb.vmath('SUBTRACT', self.bmax, self.bmin))
        self.R = nb.math('MAXIMUM', nb.mul(nb.math('MAXIMUM', ex, ez), 0.5), 0.01)


def _repeat(nb, geo, iterations):
    """A repeat zone over `geo`: -> (input node, output node). Link the inside to out.inputs['Geometry']."""
    rin = nb.node('GeometryNodeRepeatInput')
    rout = nb.node('GeometryNodeRepeatOutput')
    rin.pair_with_output(rout)
    nb.set(rin, 'Iterations', iterations)
    nb.link(geo, rin.inputs['Geometry'])
    return rin, rout


def _curl(f, q, w):
    """The curl of a three-channel 4D noise (a vector potential) at q, in noise space: a flow that never bunches up.
    The Sim Lab takes six samples (central differences); four (forward differences, one octave) look the same at
    these sizes and keep a dense waveform playing live."""
    nb = f.nb
    dlt = 0.06

    def A(off):
        v = q if off is None else nb.vmath('ADD', q, off)
        n = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '4D'},
                    inputs={'Vector': v, 'W': w, 'Scale': 1.0, 'Detail': 0.0, 'Roughness': 0.5})
        return nb.sep(nb.out(n, 'Color'))
    a0 = A(None)
    ax, ay, az = A((dlt, 0.0, 0.0)), A((0.0, dlt, 0.0)), A((0.0, 0.0, dlt))
    d = lambda a, i: nb.sub(a[i], a0[i])      # (the 1 / dlt drops out: the flow is normalised)
    cx = nb.sub(d(ay, 2), d(az, 1))
    cy = nb.sub(d(az, 0), d(ax, 2))
    cz = nb.sub(d(ax, 1), d(ay, 0))
    return nb.xyz(cx, cy, cz)


def _soft_unit(nb, v, floor):
    """v at unit length, or shorter where it is shorter than `floor` (so it never flips where it fades to nothing:
    a tube passing there keeps its shape)."""
    return nb.vmath('SCALE', v, scale=nb.div(1.0, nb.math('MAXIMUM', nb.vmath('LENGTH', v), floor)))


def _flow(f, P, size, swirl, w):
    """The way along the flow at P: the curl noise plus a swirl round the middle's vertical axis; at most unit
    length (slower only where the curl fades to nothing, and near the axis, where the swirl turns like a disc)."""
    nb = f.nb
    rel = nb.vmath('SUBTRACT', P, f.ctr)
    q = nb.vmath('SCALE', rel, scale=nb.div(size, f.R))
    v = _soft_unit(nb, _curl(f, q, w), 0.04)
    rx, ry, _rz = nb.sep(rel)
    flat = nb.xyz(rx, ry, 0.0)
    sw = nb.vmath('SCALE', nb.vmath('CROSS_PRODUCT', (0.0, 0.0, 1.0), flat),
                  scale=nb.div(1.0, nb.math('MAXIMUM', nb.vmath('LENGTH', flat), nb.mul(f.R, 0.3))))
    return _soft_unit(nb, nb.vmath('ADD', v, nb.vmath('SCALE', sw, scale=swirl)), 0.5)


def _direction(f, key='Dir'):
    return f.nb.menu_switch(f.g.socket(key), DIRS, data_type='VECTOR')


def _norm01(f):
    """(x, y, z) of each point across the visualizer's box, 0..1."""
    nb = f.nb
    p = nb.sep(nb.position())
    lo = nb.sep(f.bmin)
    ex = nb.sep(nb.vmath('SUBTRACT', f.bmax, f.bmin))
    return [nb.div(nb.sub(p[i], lo[i]), nb.math('MAXIMUM', ex[i], 1e-4)) for i in range(3)]


def _held(f, u, key='Held'):
    """0 where the line is held, 1 at its far end(s): Middle, Start, End (or Bottom: by height)."""
    nb = f.nb
    _x, _y, z = _norm01(f)
    mid = nb.mul(nb.math('ABSOLUTE', nb.sub(u, 0.5)), 2.0)
    return nb.menu_switch(f.g.socket(key), [('Middle', mid), ('Start', u), ('End', nb.sub(1.0, u)), ('Bottom', z)],
                          data_type='FLOAT')


def _u(f):
    x, _y, _z = _norm01(f)
    return f.attr('mx_u', x)


def _lines(f, geo):
    """Each line of the visualizer (on `geo`, curtains gone): where along it a point sits (u, 0..1), which line it
    is (a: its trail's age, else its place in depth), the line's spine (the middle of the tube round it), the point's
    offset from it (the tube's cross-section) and how far the spine rises off its line's rest height (the waveform).
    Every point of a tube's ring shares its line point's mx_u and mx_age, which is how the rings are found."""
    nb = f.nb
    P = nb.position()
    x, y, _z = _norm01(f)
    u = f.attr('mx_u', x)
    a = f.attr('mx_age', y)
    ui = nb.float_to_int(nb.mul(u, 100000.0), 'ROUND')
    ai = nb.float_to_int(nb.mul(a, 1000.0), 'ROUND')
    im = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY_ADD'})
    nb.link(ai, im.inputs[0])
    im.inputs[1].default_value = 100001
    nb.link(ui, im.inputs[2])
    gid = im.outputs[0]

    def mean(value, group, vec=False):
        s = nb.node('GeometryNodeAccumulateField', props={'data_type': 'FLOAT_VECTOR' if vec else 'FLOAT',
                                                          'domain': 'POINT'},
                    inputs={'Value': value, 'Group ID': group})
        n = nb.node('GeometryNodeAccumulateField', props={'data_type': 'FLOAT', 'domain': 'POINT'},
                    inputs={'Value': 1.0, 'Group ID': group})
        inv = nb.div(1.0, nb.math('MAXIMUM', _en(n, 'Total'), 1.0))
        return nb.vmath('SCALE', _en(s, 'Total'), scale=inv) if vec else nb.mul(_en(s, 'Total'), inv)
    spine = mean(P, gid, vec=True)
    _sx, _sy, sz = nb.sep(spine)
    _px, _py, pz = nb.sep(P)
    rowz = mean(pz, ai)
    return u, a, spine, nb.vmath('SUBTRACT', P, spine), nb.sub(sz, rowz)


def _uncurtain(f):
    """The visualizer without its hidden-line curtains (a curtain can't follow a line that leaves its row)."""
    return f.nb.node('GeometryNodeDeleteGeometry', props={'domain': 'FACE', 'mode': 'ALL'},
                     inputs={'Geometry': f.geo, 'Selection': f.curtain}).outputs[0]


def _int_add(nb, a, b):
    im = nb.node('FunctionNodeIntegerMath', props={'operation': 'ADD'})
    nb.set(im, 0, a)
    nb.set(im, 1, b)
    return im.outputs[0]


def _sample_path(f, paths, name_p, name_n, idx_f, count, base=None):
    """Position, normal and tangent on a sampled path at a fractional index (interpolated, clamped to 0..count-1).
    base: an integer index the path starts at (one pendulum's samples among all of them), added as an integer so
    the index stays exact however far along the data it is."""
    nb = f.nb
    x = nb.clamp(idx_f, 0.0, count - 1.001)
    i0 = nb.math('FLOOR', x)
    fr = nb.sub(x, i0)
    j0 = nb.float_to_int(i0, 'FLOOR')
    if base is not None:
        j0 = _int_add(nb, base, j0)
    j1 = _int_add(nb, j0, 1)

    def at(name, j):
        return nb.sample_index(paths, nb.named_s(name, 'FLOAT_VECTOR'), j, data_type='FLOAT_VECTOR')
    p0, p1 = at(name_p, j0), at(name_p, j1)
    pos = nb.mixv(fr, p0, p1)
    nrm = None
    if name_n is not None:
        nrm = nb.vmath('NORMALIZE', nb.mixv(fr, at(name_n, j0), at(name_n, j1)))
    tan = nb.vmath('NORMALIZE', nb.vmath('SUBTRACT', p1, p0))
    return pos, nrm, tan


def _carry(f, d, tan):
    """The tube's cross-section `d`, turned from the line's own way (X) to the path's tangent, so a tube stays
    round as it follows the path."""
    nb = f.nb
    al = nb.node('FunctionNodeAlignRotationToVector', props={'axis': 'X', 'pivot_axis': 'AUTO'},
                 inputs={'Vector': tan})
    rv = nb.node('FunctionNodeRotateVector', {'Vector': d, 'Rotation': al.outputs[0]})
    return rv.outputs[0]


def _shape_points(f):
    """The visualizer's points without its curtains, and how many there are (seeds for trails and arcs)."""
    nb = f.nb
    sep = nb.node('GeometryNodeSeparateGeometry', props={'domain': 'POINT'},
                  inputs={'Geometry': f.geo, 'Selection': _not(nb, f.curtain)})
    shape = nb.out(sep, 'Selection')
    n = nb.out(nb.domain_size(shape, 'MESH'), 'Point Count')
    return shape, n


def _random_point(f, shape, n, key):
    """A point of the visualizer picked by a random key (a vector: a new key, a new point)."""
    nb = f.nb
    wn = nb.node('ShaderNodeTexWhiteNoise', props={'noise_dimensions': '3D'}, inputs={'Vector': key})
    idx = nb.float_to_int(nb.mul(nb.out(wn, 'Value'), nb.math('MAXIMUM', nb.sub(n, 1.0), 0.0)), 'FLOOR')
    return nb.sample_index(shape, nb.position(), idx, data_type='FLOAT_VECTOR')


def _tubes(f, pts, group, order, scale, sides=5):
    """Points -> curves (one per group, in `order`) -> thin tubes `scale` thick, in the visualizer's material."""
    nb = f.nb
    cv = nb.node('GeometryNodePointsToCurves', {'Points': pts, 'Curve Group ID': group, 'Weight': order})
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': sides, 'Radius': 1.0})
    tm = nb.node('GeometryNodeCurveToMesh', {'Curve': nb.out(cv, 'Curves'), 'Profile Curve': nb.out(prof, 'Curve'),
                                             'Scale': scale, 'Fill Caps': True})
    sm = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': nb.out(tm, 'Mesh'), 'Shade Smooth': True})
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': sm.outputs[0], 'Material': f.g.socket('FxMat')})
    return mat.outputs[0]


def _join(nb, *geos):
    j = nb.node('GeometryNodeJoinGeometry')
    for x in geos:
        nb.link(x, j.inputs[0])
    return j.outputs[0]


FX_MAT = ('FX Material', 'MATERIAL', 'FxMat')


# ====================================================================================== the flow (GN1)
def build_curl():
    f = _Sim('CURL')
    g = f.g
    f.react('Mix', 'The channel that carries the lines further')
    g.inp('Amount', 'FLOAT', 0.15, 0.0, 2.0, description='How far along the flow at full, as a share of its size')
    g.inp('Rest', 'FLOAT', 0.25, 0.0, 1.0, subtype='FACTOR', description='How far it goes when it is quiet')
    g.inp('Size', 'FLOAT', 1.5, 0.1, 20.0, description='The flow\'s swirls (bigger: smaller, busier swirls)')
    g.inp('Steps', 'INT', 1, 1, 8, description='Steps along the flow (more: curlier paths, slower)')
    g.inp('Swirl', 'FLOAT', 0.3, -3.0, 3.0, description='A turn round the middle on top of the flow (the Sim Lab\'s '
                                                         'swirl)')
    g.inp('Drift', 'FLOAT', 0.06, 0.0, 2.0, description='How far the flow drifts on its own each beat')
    f.seed()
    f.start()
    nb = f.nb
    ch = f.ch()
    h = nb.div(nb.mul(nb.mul(g.socket('Amount'), f.R), f.amp(ch, g.socket('Rest'))), g.socket('Steps'))
    w = nb.add(nb.madd(f.beat, g.socket('Drift'), nb.mul(ch, 0.35)), nb.mul(g.socket('Seed'), 0.37))
    rin, rout = _repeat(nb, f.geo, g.socket('Steps'))
    inner = rin.outputs['Geometry']
    v = _flow(f, nb.position(), g.socket('Size'), g.socket('Swirl'), w)
    sp = nb.node('GeometryNodeSetPosition', {'Geometry': inner, 'Offset': nb.vmath('SCALE', v, scale=h)})
    nb.link(sp.outputs[0], rout.inputs['Geometry'])
    return f.finish(rout.outputs['Geometry'])


def build_trails():
    f = _Sim('TRAILS')
    g = f.g
    S = 24                                                       # points a trail
    f.react('Mix', 'The channel that makes the trails longer')
    g.inp('Trails', 'INT', 160, 4, 2000, description='How many trails')
    g.inp('Length', 'FLOAT', 0.4, 0.0, 3.0, description='How long they are at full, as a share of its size')
    g.inp('Rest', 'FLOAT', 0.25, 0.0, 1.0, subtype='FACTOR', description='How long they stay when it is quiet')
    g.inp('Size', 'FLOAT', 1.5, 0.1, 20.0, description='The flow\'s swirls (bigger: smaller, busier swirls)')
    g.inp('Swirl', 'FLOAT', 0.3, -3.0, 3.0, description='A turn round the middle on top of the flow')
    g.inp('Thickness', 'FLOAT', 0.012, 0.0005, 0.3, subtype='DISTANCE', description='How thick a trail is at its root')
    g.inp('Glow', 'FLOAT', 2.0, 0.0, 20.0, description='How bright the trails are')
    g.inp('Drift', 'FLOAT', 0.06, 0.0, 2.0, description='How far the flow drifts on its own each beat')
    f.seed()
    f.start(extra=[FX_MAT])
    nb = f.nb
    ch = f.ch()
    amp = f.amp(ch, g.socket('Rest'))
    h = nb.div(nb.mul(nb.mul(g.socket('Length'), f.R), amp), float(S - 1))
    w = nb.add(nb.madd(f.beat, g.socket('Drift'), nb.mul(ch, 0.35)), nb.mul(g.socket('Seed'), 0.37))
    shape, n = _shape_points(f)
    pts = nb.node('GeometryNodePoints', {'Count': nb.math('MULTIPLY', g.socket('Trails'), float(S))})
    i = nb.index()
    b = nb.math('FLOOR', nb.div(i, float(S)))
    j = nb.sub(i, nb.mul(b, float(S)))
    seed = _random_point(f, shape, n, nb.xyz(b, nb.mul(g.socket('Seed'), 0.731), 0.5))
    p0 = nb.node('GeometryNodeSetPosition', {'Geometry': nb.out(pts, 'Points'), 'Position': seed})
    tt = nb.div(j, float(S - 1))
    g0 = nb.store(p0.outputs[0], 'mx_fx_j', j)
    g0 = nb.store(g0, 'mx_fx_b', b)
    g0 = nb.store(g0, 'mx_age', tt)
    g0 = nb.store(g0, 'mx_u', tt)
    g0 = nb.store(g0, 'mx_val', nb.mul(nb.sub(1.0, tt), nb.madd(amp, 0.8, 0.4)))
    g0 = nb.store(g0, 'mx_glow', nb.mul(g.socket('Glow'), nb.madd(tt, -0.7, 1.0)))
    g0 = nb.store(g0, 'mx_fx_s', nb.mul(g.socket('Thickness'), nb.madd(tt, -0.85, 1.0)))
    # trace: each pass moves every point past the pass's number one step on, so point j ends j steps along
    rin, rout = _repeat(nb, g0, S - 1)
    inner = rin.outputs['Geometry']
    k = nb.add(nb.out(rin, 'Iteration'), 1.0)
    sel = nb.compare('GREATER_EQUAL', nb.named('mx_fx_j'), k)
    v = _flow(f, nb.position(), g.socket('Size'), g.socket('Swirl'), w)
    sp = nb.node('GeometryNodeSetPosition', {'Geometry': inner, 'Selection': sel,
                                             'Offset': nb.vmath('SCALE', v, scale=h)})
    nb.link(sp.outputs[0], rout.inputs['Geometry'])
    traced = rout.outputs['Geometry']
    tubes = _tubes(f, traced, nb.float_to_int(nb.named('mx_fx_b'), 'ROUND'), nb.named('mx_fx_j'),
                   nb.named('mx_fx_s'))
    for a in ('mx_fx_j', 'mx_fx_b', 'mx_fx_s'):
        tubes = _remove(nb, tubes, a)
    return f.finish(_join(nb, f.geo, tubes))


# ====================================================================================== paths (GN5-7, 16-20)
def build_attractor():
    from .simpaths import ATTRACTORS, ATT_N, LABELS
    f = _Sim('ATTRACTOR')
    g = f.g
    f.menu('Path', 'Path', 'Lorenz', 'The strange attractor: Lorenz (the butterfly), Aizawa (an apple core), Thomas '
                                     '(a knotted lattice), Halvorsen (three twisted lobes), Rossler (a spiral band '
                                     'that folds), Dadras (two scrolls), Sprott (a ribbon folding through itself)')
    g.inp('Amount', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', description='How far onto the attractor')
    f.menu('Pushed By', 'PushBy', 'Kicks', 'Kicks: each kick pushes it on, by how hard. Beats, Bars: a push on each')
    g.inp('Push', 'FLOAT', 0.5, 0.0, 10.0, description='How far a push takes it, in line lengths')
    g.inp('Speed', 'FLOAT', 0.15, 0.0, 5.0, description='How far it flies on its own each beat, in line lengths')
    g.inp('Span', 'FLOAT', 0.05, 0.002, 0.5, description='How much of the attractor one line covers')
    g.inp('Trail Lag', 'FLOAT', 0.8, 0.0, 10.0, description='How far behind its oldest trail flies, in line lengths')
    g.inp('Size', 'FLOAT', 0.5, 0.1, 4.0, description='The attractor\'s size against the visualizer\'s')
    g.inp('Wave', 'FLOAT', 0.6, 0.0, 4.0, description='How much of the waveform rides along the path')
    g.inp('Turn', 'FLOAT', math.radians(1.5), -math.pi, math.pi, subtype='ANGLE',
          description='Turns the attractor slowly round, per beat (the motion that isn\'t the music)')
    f.start(extra=[('Paths', 'OBJECT', 'Paths')])
    nb, C = f.nb, f.C
    geo = _uncurtain(f)
    u, a, _spine, d, wave = _lines(f, geo)
    acc = C.chan_at('ch_kick_acc', C.frame)
    push = nb.menu_switch(g.socket('PushBy'), [('Kicks', acc), ('Beats', f.stepped(f.beat, 3.0)),
                                              ('Bars', f.stepped(f.bar, 3.0))], data_type='FLOAT')
    lines = nb.madd(f.beat, g.socket('Speed'), nb.mul(push, g.socket('Push')))
    span = g.socket('Span')
    s = nb.mul(nb.sub(nb.add(lines, u), nb.mul(a, g.socket('Trail Lag'))), span)      # path units (0..1 = all)
    s = nb.math('PINGPONG', s, 1.0)
    which = nb.menu_switch(g.socket('Path'), [(lab, i) for i, lab in enumerate(LABELS)], data_type='INT')
    name_p = nb.index_switch(which, ['p_' + k for k in ATTRACTORS], data_type='STRING')
    name_n = nb.index_switch(which, ['n_' + k for k in ATTRACTORS], data_type='STRING')
    paths = nb.obj_geo(g.socket('Paths'))
    pos, nrm, tan = _sample_path(f, paths, name_p, name_n, nb.mul(s, float(ATT_N - 1)), ATT_N)
    turn = nb.node('FunctionNodeAxisAngleToRotation', {'Axis': (0.0, 0.0, 1.0),
                                                        'Angle': nb.mul(f.beat, g.socket('Turn'))}).outputs[0]
    rot = lambda v: nb.node('FunctionNodeRotateVector', {'Vector': v, 'Rotation': turn}).outputs[0]
    k = nb.mul(f.R, g.socket('Size'))
    target = nb.vmath('ADD', f.ctr, nb.vmath('SCALE', rot(pos), scale=k))
    target = nb.vmath('ADD', target, nb.vmath('SCALE', rot(nrm), scale=nb.mul(wave, g.socket('Wave'))))
    target = nb.vmath('ADD', target, _carry(f, d, rot(tan)))
    sp = nb.node('GeometryNodeSetPosition', {'Geometry': geo,
                                             'Position': nb.mixv(g.socket('Amount'), nb.position(), target)})
    return f.finish(sp.outputs[0])


def build_chaos():
    from .simpaths import PEND, PEND_HZ, PEND_SECS
    f = _Sim('CHAOS')
    g = f.g
    T = PEND_HZ * PEND_SECS
    g.inp('Amount', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', description='How far onto the pendulums\' paths')
    f.menu('Let Go Every', 'Reset', '8 Bars', 'They are let go again every 4, 8, 16 or 32 bars, on the downbeat')
    g.inp('Speed', 'FLOAT', 1.5, 0.05, 10.0, description='Seconds of swing per bar (the chaos takes about 4 s to '
                                                         'fan out)')
    g.inp('Trail', 'FLOAT', 1.2, 0.05, 10.0, description='Seconds of a pendulum\'s path one line covers')
    g.inp('Pendulums', 'INT', 24, 1, PEND, description='How many pendulums the lines spread over')
    g.inp('Size', 'FLOAT', 0.6, 0.1, 4.0, description='The pendulums\' size against the visualizer\'s')
    g.inp('Wave', 'FLOAT', 0.6, 0.0, 4.0, description='How much of the waveform rides along the path')
    f.start(extra=[('Paths', 'OBJECT', 'Paths')])
    nb = f.nb
    geo = _uncurtain(f)
    u, a, _spine, d, wave = _lines(f, geo)
    rb = nb.menu_switch(g.socket('Reset'), [('4 Bars', 4.0), ('8 Bars', 8.0), ('16 Bars', 16.0), ('32 Bars', 32.0)],
                        data_type='FLOAT')
    bars_in = nb.sub(f.bar, nb.mul(nb.math('FLOOR', nb.div(f.bar, rb)), rb))     # bars since they were let go
    tau = nb.sub(nb.mul(bars_in, g.socket('Speed')), nb.mul(nb.sub(1.0, u), g.socket('Trail')))
    p = nb.clamp(nb.math('ROUND', nb.mul(a, nb.sub(g.socket('Pendulums'), 1.0))), 0.0, float(PEND - 1))
    base = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY'})
    nb.set(base, 0, nb.float_to_int(p, 'ROUND'))
    nb.set(base, 1, T)
    paths = nb.obj_geo(g.socket('Paths'))
    pos, _n, tan = _sample_path(f, paths, 'pend', None, nb.mul(tau, float(PEND_HZ)), T, base=base.outputs[0])
    tx, _ty, tz = nb.sep(tan)
    nrm = nb.vmath('NORMALIZE', nb.xyz(tz, 0.0, nb.mul(tx, -1.0)))                 # in the swing's plane
    k = nb.mul(f.R, g.socket('Size'))
    depth = nb.xyz(0.0, nb.mul(nb.sub(p, (PEND - 1) / 2.0), nb.mul(f.R, 0.004)), 0.0)
    pivot = nb.vmath('ADD', f.ctr, nb.xyz(0.0, 0.0, nb.mul(k, PIVOT)))       # (the swing hangs round the middle)
    target = nb.vmath('ADD', nb.vmath('ADD', pivot, nb.vmath('SCALE', pos, scale=k)), depth)
    target = nb.vmath('ADD', target, nb.vmath('SCALE', nrm, scale=nb.mul(wave, g.socket('Wave'))))
    target = nb.vmath('ADD', target, _carry(f, d, tan))
    sp = nb.node('GeometryNodeSetPosition', {'Geometry': geo,
                                             'Position': nb.mixv(g.socket('Amount'), nb.position(), target)})
    return f.finish(sp.outputs[0])


# ====================================================================================== closed form (GN21, GN15)
def build_penwave():
    f = _Sim('PENWAVE')
    g = f.g
    f.react('Mix', 'The channel that swings them wider')
    g.inp('Amount', 'FLOAT', 0.1, 0.0, 1.0, description='How far they swing at full, as a share of its size')
    g.inp('Rest', 'FLOAT', 0.6, 0.0, 1.0, subtype='FACTOR', description='How far they swing when it is quiet')
    f.menu('Cycle', 'Cycle', '4 Bars', 'They line up again every 2, 4, 8 or 16 bars, on the downbeat')
    g.inp('Swings', 'INT', 10, 1, 60, description='Swings the slowest makes in a cycle (the Sim Lab: 10, 11, 12 ...)')
    g.inp('Pendulums', 'INT', 15, 0, 400, description='Pendulums along the line, each a swing a cycle faster, the '
                                                      'line running through them (0: every point its own)')
    f.menu('Direction', 'Dir', 'Up', 'Which way they swing: Up, Depth (toward you and back) or Along the line')
    f.start()
    nb = f.nb
    u = _u(f)
    cyc = nb.menu_switch(g.socket('Cycle'), [('2 Bars', 2.0), ('4 Bars', 4.0), ('8 Bars', 8.0), ('16 Bars', 16.0)],
                         data_type='FLOAT')
    tau = nb.math('FRACT', nb.div(f.bar, cyc))
    bob = lambda i: nb.math('COSINE', nb.mul(nb.mul(nb.add(g.socket('Swings'), i), tau), 2 * math.pi))
    # the pendulums sit evenly along the line, the line running smoothly through their bobs (level at each, like
    # beads on a string): with 15 the snake, two rows, three groups ... of the real thing
    pn = nb.math('MAXIMUM', g.socket('Pendulums'), 1.0)
    xi = nb.mul(u, nb.sub(pn, 1.0))
    i0 = nb.math('FLOOR', nb.math('MINIMUM', xi, nb.math('MAXIMUM', nb.sub(pn, 1.0001), 0.0)))
    t = nb.clamp(nb.sub(xi, i0))
    w = nb.mul(nb.mul(t, t), nb.madd(t, -2.0, 3.0))
    beads = nb.mixf(w, bob(i0), bob(nb.add(i0, 1.0)))
    own = bob(nb.mul(u, 15.0))                                  # Pendulums 0: every point its own
    th = nb.switch('FLOAT', nb.compare('GREATER_THAN', g.socket('Pendulums'), 0.5), own, beads)
    k = nb.mul(nb.mul(th, nb.mul(g.socket('Amount'), f.R)), f.amp(f.ch(), g.socket('Rest')))
    sp = nb.node('GeometryNodeSetPosition', {'Geometry': f.geo,
                                             'Offset': nb.vmath('SCALE', _direction(f), scale=k)})
    return f.finish(sp.outputs[0])


def build_chladni():
    f = _Sim('CHLADNI')
    g = f.g
    f.react('Bass', 'The channel that drives the plate')
    g.inp('Amount', 'FLOAT', 0.08, 0.0, 1.0, description='How far it vibrates at full, as a share of its size')
    g.inp('Rest', 'FLOAT', 0.3, 0.0, 1.0, subtype='FACTOR', description='How much it vibrates when it is quiet')
    f.every('Bar', 'Next Mode', 'A new resonance every half beat, beat, two beats, bar, two or four bars')
    f.menu('Plate', 'Plate', 'Auto', 'Plate: modes across its width and depth (a field of lines, a terrain). String: '
                                     'along each line. Auto: a plate when it is deep')
    g.inp('Speed', 'FLOAT', 2.0, 0.0, 16.0, description='How fast it vibrates, swings a beat')
    g.inp('Sand', 'FLOAT', 6.0, 0.0, 40.0, description='How bright the still nodal lines glow (where the sand '
                                                      'gathers)')
    g.inp('Width', 'FLOAT', 0.08, 0.005, 0.5, description='How wide the glowing nodal lines are')
    f.start()
    nb = f.nb
    amp = f.amp(f.ch(), g.socket('Rest'))
    mi = nb.float_to_int(nb.math('FLOORED_MODULO', nb.math('FLOOR', f.clock()), float(len(MODES))), 'FLOOR')
    n = nb.index_switch(mi, [float(a) for a, _ in MODES], data_type='FLOAT')
    m = nb.index_switch(mi, [float(b) for _, b in MODES], data_type='FLOAT')
    x, y, _z = _norm01(f)
    cos = lambda k, t: nb.math('COSINE', nb.mul(nb.mul(k, t), math.pi))
    a2 = nb.mul(nb.sub(nb.mul(cos(n, x), cos(m, y)), nb.mul(cos(m, x), cos(n, y))), 0.5)   # Chladni's
    a1 = nb.math('SINE', nb.mul(nb.mul(n, _u(f)), math.pi))
    ex, ey, _ez = nb.sep(nb.vmath('SUBTRACT', f.bmax, f.bmin))
    deep = nb.compare('GREATER_THAN', ey, nb.mul(ex, 0.25))
    pl = nb.menu_switch(g.socket('Plate'), [('Auto', 0), ('Plate', 1), ('String', 2)], data_type='INT')
    plate = nb.index_switch(pl, [deep, True, False], data_type='BOOLEAN')
    A = nb.switch('FLOAT', plate, a1, a2)
    vib = nb.math('COSINE', nb.mul(nb.mul(f.beat, g.socket('Speed')), 2 * math.pi))
    sand = nb.sub(1.0, f.smooth(nb.math('ABSOLUTE', A), 0.0, g.socket('Width')))
    geo = f.light(f.geo, nb.madd(nb.mul(sand, g.socket('Sand')), nb.madd(amp, 0.7, 0.3), 1.0),
                  nb.mul(sand, nb.madd(amp, 0.6, 0.4)))
    k = nb.mul(nb.mul(nb.mul(A, vib), nb.mul(g.socket('Amount'), f.R)), amp)
    sp = nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Offset': nb.xyz(0.0, 0.0, k)})
    return f.finish(sp.outputs[0])


# ====================================================================================== the song's history (GN2, BI11, BI6)
def build_whip():
    f = _Sim('WHIP')
    g = f.g
    H, K = 64, 36                     # history frames kept, frames of the damped response
    f.react('Kick', 'The channel that plucks it')
    g.inp('Amount', 'FLOAT', 0.15, 0.0, 1.0, description='How far it whips at full, as a share of its size')
    f.menu('Held At', 'Held', 'Middle', 'Where the line is held: the wave runs out from there (Bottom: by height)')
    g.inp('Travel', 'FLOAT', 10.0, 1.0, float(H - 2), description='Frames the wave takes to run from where it is held '
                                                                  'to the far end')
    g.inp('Ring', 'FLOAT', 3.0, 0.2, 12.0, description='How fast it rings, swings a second')
    g.inp('Damping', 'FLOAT', 0.25, 0.01, 1.0, subtype='FACTOR', description='How soon the ringing dies away')
    f.menu('Direction', 'Dir', 'Up', 'Which way it whips: Up, Depth (toward you and back) or Along the line')
    g.inp('Glow', 'FLOAT', 1.5, 0.0, 20.0, description='How much brighter it glows where it moves')
    f.start()
    nb, C = f.nb, f.C
    # the line's response r(t) to the channel, a damped ring, for each of the last H frames: r(t) = sum over the
    # last K frames of ch(t - k) * exp(-zeta w k) sin(w k)
    hp = nb.store(nb.out(nb.node('GeometryNodePoints', {'Count': H}), 'Points'), 'mx_fx_r', 0.0)
    rin, rout = _repeat(nb, hp, K)
    inner = rin.outputs['Geometry']
    kk = nb.out(rin, 'Iteration')
    w = nb.div(nb.mul(g.socket('Ring'), 2 * math.pi), g.socket('FPS'))           # radians a frame
    wk = nb.mul(w, kk)
    weight = nb.mul(nb.math('EXPONENT', nb.mul(nb.mul(wk, g.socket('Damping')), -1.0)), nb.math('SINE', wk))
    v = C.chan_at_s(f.react_sel(), nb.sub(nb.sub(C.frame, nb.index()), kk))
    st = nb.store(inner, 'mx_fx_r', nb.madd(weight, v, nb.named('mx_fx_r')))
    nb.link(st, rout.inputs['Geometry'])
    hist = rout.outputs['Geometry']
    dist = _held(f, _u(f))
    D = nb.mul(dist, g.socket('Travel'))
    d0 = nb.math('FLOOR', D)
    fr = nb.sub(D, d0)
    r0 = nb.sample_index(hist, nb.named('mx_fx_r'), nb.float_to_int(d0, 'FLOOR'))
    r1 = nb.sample_index(hist, nb.named('mx_fx_r'), nb.float_to_int(nb.add(d0, 1.0), 'FLOOR'))
    r = nb.mul(nb.mixf(fr, r0, r1), 0.45)                     # (a full kick rings to about 1)
    ar = nb.math('ABSOLUTE', r)
    geo = f.light(f.geo, nb.madd(ar, g.socket('Glow'), 1.0), nb.mul(ar, 0.5))
    k = nb.mul(r, nb.mul(g.socket('Amount'), f.R))
    sp = nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Offset': nb.vmath('SCALE', _direction(f), scale=k)})
    return f.finish(sp.outputs[0])


def build_kelp():
    f = _Sim('KELP')
    g = f.g
    f.react('Bass', 'The channel that swells it')
    g.inp('Amount', 'FLOAT', 0.25, 0.0, 1.0, description='How far its far end sways at full, as a share of its size')
    g.inp('Rest', 'FLOAT', 0.35, 0.0, 1.0, subtype='FACTOR', description='How far it sways when it is quiet')
    f.menu('Held At', 'Held', 'Start', 'The end that is held; the other sways and lags (Middle: both ends sway; '
                                       'Bottom: held at its lowest points)')
    g.inp('Lag', 'FLOAT', 10.0, 0.0, 48.0, description='Frames its far end lags the held end')
    g.inp('Swell', 'FLOAT', 4.0, 0.25, 32.0, description='Beats per sway (the swell)')
    g.inp('Bend', 'FLOAT', 1.6, 0.5, 4.0, description='How much more the far end swings (1: evenly)')
    f.menu('Direction', 'Dir', 'Up', 'Which way it sways: Up, Depth (toward you and back) or Along the line')
    f.start()
    nb, C = f.nb, f.C
    dist = _held(f, _u(f))
    fd = nb.sub(C.frame, nb.mul(dist, g.socket('Lag')))
    lev = C.chan_at_s(f.react_sel(), fd)
    bt = C.chan_at('ch_beat', fd)
    sway = nb.mul(nb.math('SINE', nb.mul(nb.div(bt, g.socket('Swell')), 2 * math.pi)),
                  f.amp(lev, g.socket('Rest')))
    k = nb.mul(nb.mul(sway, nb.mul(g.socket('Amount'), f.R)), nb.math('POWER', dist, g.socket('Bend')))
    sp = nb.node('GeometryNodeSetPosition', {'Geometry': f.geo,
                                             'Offset': nb.vmath('SCALE', _direction(f), scale=k)})
    return f.finish(sp.outputs[0])


def build_gusts():
    f = _Sim('GUSTS')
    g = f.g
    f.react('Energy', 'The channel that makes the gusts stronger')
    g.inp('Amount', 'FLOAT', 0.1, 0.0, 1.0, description='How far a gust lifts the lines at full, as a share of its '
                                                         'size')
    g.inp('Rest', 'FLOAT', 0.3, 0.0, 1.0, subtype='FACTOR', description='How strong the gusts are when it is quiet')
    g.inp('Gust Every', 'FLOAT', 2.0, 0.25, 16.0, description='Beats between gusts')
    g.inp('Cross', 'FLOAT', 2.0, 0.25, 16.0, description='Beats a gust takes to cross')
    g.inp('Width', 'FLOAT', 0.15, 0.02, 1.0, subtype='FACTOR', description='A gust\'s length, as a share of the way '
                                                                          'across')
    g.inp('Ring', 'FLOAT', 1.0, 0.1, 8.0, description='How fast the lines ring behind a gust, swings a beat (the '
                                                      'Sim Lab\'s wheat: twice a second)')
    g.inp('Damping', 'FLOAT', 0.1, 0.01, 1.0, subtype='FACTOR', description='How soon the ringing settles')
    f.menu('Across', 'Across', 'Width', 'The way the gusts run: across its width, or from the front back')
    f.menu('Direction', 'Dir', 'Up', 'Which way the lines lean: Up, Depth (toward you and back) or Along')
    g.inp('Glow', 'FLOAT', 1.5, 0.0, 20.0, description='How much lighter the gusts make the lines')
    f.start()
    nb = f.nb
    x, y, _z = _norm01(f)
    c = nb.menu_switch(g.socket('Across'), [('Width', x), ('Depth', y)], data_type='FLOAT')
    every, cross = g.socket('Gust Every'), g.socket('Cross')
    u = nb.math('FRACT', nb.div(f.beat, every))
    tot = None
    for gi in range(4):                                       # the newest four gusts
        age = nb.mul(nb.add(u, float(gi)), every)            # beats since it set off
        front = nb.div(age, cross)                            # how far across it has got (0..1+)
        ahead = nb.sub(1.0, f.smooth(nb.sub(c, front), 0.0, g.socket('Width')))
        tau = nb.mul(nb.math('MAXIMUM', nb.sub(front, c), 0.0), cross)              # beats since it passed
        wt = nb.mul(nb.mul(tau, g.socket('Ring')), 2 * math.pi)
        ring = nb.mul(nb.math('EXPONENT', nb.mul(nb.mul(wt, g.socket('Damping')), -1.0)), nb.math('COSINE', wt))
        lean = nb.switch('FLOAT', nb.compare('GREATER_THAN', c, front), ring, ahead)
        tot = lean if tot is None else nb.add(tot, lean)
    amp = f.amp(f.ch(), g.socket('Rest'))
    tot = nb.clamp(tot, -1.5, 1.5)
    geo = f.light(f.geo, nb.madd(nb.math('MAXIMUM', tot, 0.0), nb.mul(g.socket('Glow'), amp), 1.0))
    k = nb.mul(nb.mul(tot, nb.mul(g.socket('Amount'), f.R)), amp)
    sp = nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Offset': nb.vmath('SCALE', _direction(f), scale=k)})
    return f.finish(sp.outputs[0])


# ====================================================================================== arcs (GN13)
def build_tesla():
    f = _Sim('TESLA')
    g = f.g
    S = 16                                                    # points an arc or fork
    f.react('Kick', 'The channel that fires them')
    g.inp('Arcs', 'INT', 6, 1, 64, description='How many arcs strike at once')
    g.inp('Reach', 'FLOAT', 0.5, 0.02, 2.0, description='How far an arc jumps, as a share of its size')
    g.inp('Jag', 'FLOAT', 0.18, 0.0, 1.0, description='How jagged the arcs are')
    g.inp('Forks', 'INT', 2, 0, 6, description='Branches forking off each arc')
    g.inp('Thickness', 'FLOAT', 0.01, 0.0005, 0.3, subtype='DISTANCE', description='How thick an arc is')
    g.inp('Glow', 'FLOAT', 6.0, 0.0, 40.0, description='How bright the arcs are')
    g.inp('Threshold', 'FLOAT', 0.2, 0.0, 1.0, subtype='FACTOR', description='Arcs show while the channel is above this')
    g.inp('Flicker', 'INT', 2, 1, 12, description='Frames a strike holds before it strikes again somewhere else')
    f.seed()
    f.start(extra=[FX_MAT])
    nb, C = f.nb, f.C
    env = f.ch()
    shape, n = _shape_points(f)
    per = nb.add(g.socket('Forks'), 1.0)                      # curves an arc: itself and its forks
    pts = nb.node('GeometryNodePoints', {'Count': nb.mul(nb.mul(g.socket('Arcs'), per), float(S))})
    i = nb.index()
    cid = nb.math('FLOOR', nb.div(i, float(S)))
    j = nb.sub(i, nb.mul(cid, float(S)))
    t = nb.div(j, float(S - 1))
    b = nb.math('FLOOR', nb.div(cid, per))
    fk = nb.sub(cid, nb.mul(b, per))                          # 0: the arc, 1..: its forks
    strike = nb.add(nb.math('FLOOR', nb.div(C.frame, g.socket('Flicker'))), nb.mul(g.socket('Seed'), 7.13))
    A = _random_point(f, shape, n, nb.xyz(b, strike, 1.0))
    Bp = _random_point(f, shape, n, nb.xyz(b, strike, 2.0))
    reach = nb.mul(g.socket('Reach'), f.R)
    v = nb.vmath('SUBTRACT', Bp, A)
    L = nb.math('MAXIMUM', nb.math('MINIMUM', nb.vmath('LENGTH', v), reach), nb.mul(reach, 0.3))
    rdir = lambda k: nb.vmath('NORMALIZE', nb.vmath('SUBTRACT', nb.out(nb.node(
        'ShaderNodeTexWhiteNoise', props={'noise_dimensions': '4D'}, inputs={'Vector': nb.xyz(b, fk, k),
                                                                              'W': strike}), 'Color'),
        (0.5, 0.5, 0.5)))
    dmain = nb.vmath('NORMALIZE', nb.vmath('ADD', nb.vmath('NORMALIZE', v), nb.vmath('SCALE', rdir(3.0), scale=0.35)))
    B = nb.vmath('ADD', A, nb.vmath('SCALE', dmain, scale=L))

    def jag(tt, key, amount):
        """A smooth wander (zero at both ends) plus a fine jitter, so the arc kinks."""
        nz = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '4D'},
                     inputs={'Vector': nb.xyz(nb.mul(tt, 3.5), b, key), 'W': strike, 'Scale': 1.0, 'Detail': 2.0,
                             'Roughness': 0.6})
        sm = nb.vmath('SUBTRACT', nb.out(nz, 'Color'), (0.5, 0.5, 0.5))
        env_t = nb.math('SINE', nb.mul(tt, math.pi))
        return nb.vmath('SCALE', sm, scale=nb.mul(nb.mul(nb.mul(env_t, amount), L), 2.4))
    jit = nb.vmath('SCALE', nb.vmath('SUBTRACT', nb.out(nb.node(
        'ShaderNodeTexWhiteNoise', props={'noise_dimensions': '4D'}, inputs={'Vector': nb.xyz(b, j, fk),
                                                                              'W': strike}), 'Color'),
        (0.5, 0.5, 0.5)), scale=nb.mul(nb.mul(g.socket('Jag'), L), nb.mul(nb.math('SINE', nb.mul(t, math.pi)), 0.5)))
    main = nb.vmath('ADD', nb.vmath('ADD', nb.mixv(t, A, B), jag(t, 0.0, g.socket('Jag'))), jit)
    t0 = nb.madd(nb.out(nb.node('ShaderNodeTexWhiteNoise', props={'noise_dimensions': '4D'},
                                inputs={'Vector': nb.xyz(b, fk, 5.0), 'W': strike}), 'Value'), 0.6, 0.2)
    fs = nb.vmath('ADD', nb.mixv(t0, A, B), jag(t0, 0.0, g.socket('Jag')))       # where the fork leaves the arc
    fe = nb.vmath('ADD', fs, nb.vmath('SCALE', nb.vmath('NORMALIZE', nb.vmath('ADD', dmain, rdir(6.0))),
                                      scale=nb.mul(L, 0.45)))
    fork = nb.vmath('ADD', nb.vmath('ADD', nb.mixv(t, fs, fe), jag(t, nb.add(fk, 9.0),
                                                                   nb.mul(g.socket('Jag'), 0.7))), jit)
    pos = nb.switch('VECTOR', nb.compare('GREATER_THAN', fk, 0.5), main, fork)
    p0 = nb.node('GeometryNodeSetPosition', {'Geometry': nb.out(pts, 'Points'), 'Position': pos})
    g0 = nb.store(p0.outputs[0], 'mx_fx_c', cid)
    g0 = nb.store(g0, 'mx_fx_j', j)
    g0 = nb.store(g0, 'mx_fx_s', nb.mul(nb.mul(g.socket('Thickness'),
                                               nb.switch('FLOAT', nb.compare('GREATER_THAN', fk, 0.5), 1.0, 0.55)),
                                        nb.madd(t, -0.4, 1.0)))
    g0 = nb.store(g0, 'mx_val', 1.5)
    g0 = nb.store(g0, 'mx_age', 0.0)
    g0 = nb.store(g0, 'mx_u', t)
    g0 = nb.store(g0, 'mx_glow', nb.mul(g.socket('Glow'), nb.clamp(nb.mul(env, 1.5))))
    arcs = _tubes(f, g0, nb.float_to_int(nb.named('mx_fx_c'), 'ROUND'), nb.named('mx_fx_j'), nb.named('mx_fx_s'),
                  sides=4)
    for a in ('mx_fx_c', 'mx_fx_j', 'mx_fx_s'):
        arcs = _remove(nb, arcs, a)
    on = nb.compare('GREATER_THAN', env, g.socket('Threshold'))
    shown = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'}, inputs={'Switch': on, 'True': arcs})
    return f.finish(_join(nb, f.geo, shown.outputs[0]))


BUILD = {'CURL': build_curl, 'TRAILS': build_trails, 'ATTRACTOR': build_attractor, 'CHAOS': build_chaos,
         'PENWAVE': build_penwave, 'WHIP': build_whip, 'KELP': build_kelp, 'CHLADNI': build_chladni,
         'GUSTS': build_gusts, 'TESLA': build_tesla}
for _f in BUILD.values():
    _f.version = SIM_VERSION


def data_for(key):
    """The data object an effect reads (its 'Paths' input), made the first time it is needed."""
    from . import simpaths
    return {'ATTRACTOR': simpaths.attractors, 'CHAOS': simpaths.pendulums}.get(key, lambda: None)()
