"""v54: Modular 5, round 26 ("hey could u do another round of new audio reactive technique presets?"). Two more
modules, each a technique worn by three patches - nothing modelled:

  MX Chaos      iterated maps: a cloud of points thrown through the same few maps again and again (the chaos game, a
                Repeat Zone) until it lies on their fractal - Flame (Neb Motion's JWildfire fractal flame: three
                swirling maps, one picked for each point at each step, the colour averaging toward each map's), Clifford
                (Clifford Pickover's attractor: x' = sin(a y) + c cos(a x), y' = sin(b x) + d cos(b y)) and Julia (a
                Julia set's edge by inverse iteration: z' = +/- sqrt(z - c), c going round the edge of the Mandelbrot
                set's cardioid). The song moves the maps: the shape steps on with every beat, the bass bends it, the
                kick throws the cloud out and flashes it; each point lit by the band of its colour
  MX Automaton  cellular automata on a grid of cells (CGMatter's Game of Life): Life (Conway's: born on 3, living on
                2 or 3), Brain (Brian's Brain: a cell fires when two neighbours fire, then dies over a step and
                rests) and Rule (a one-line Wolfram rule, each row the one above it a step later, printed a row at a
                time; each epoch starts with a whole board of rows already printed from its seed, so the screen is
                never empty). Each epoch (Epoch Bars long) seeds the grid from the song where it starts and runs a
                generation every 16th note from there (a Repeat Zone), so any frame stands on its own; the kick drops a
                glider (Life), sparks cells (Brain) or flips cells of the new row (Rule); every cell keeps an afterglow
                of its last life

Both read the baked audio like the others (MX_DATA_*: they play, scrub and render exactly, nothing running at render
time), every frame computed from the same seeds, and store mx_val / mx_age / mx_u / mx_lvl / mx_hit / mx_kick /
mx_glow, so the Surfaces light them.
"""
import math

from .groups import SPEC_SOURCES, Ctx, _join, _menu_default, data_inputs  # noqa: F401
from .groups_v29b import _smooth
from .groups_v44 import _remove, _set_mat
from .groups_v47 import _parts, _stat
from .groups_v48 import _level, _rate, _snap, _xform  # noqa: F401
from .groups_v50 import _tick_of
from .nodes import NB, Iface, new_tree

V54_VERSION = 1
TAU = 2.0 * math.pi
HALF_PI = 0.5 * math.pi

CH_MODES = [('Flame', 0), ('Clifford', 1), ('Julia', 2)]
AU_RULES = [('Life', 0), ('Brain', 1), ('Rule', 2)]


# ------------------------------------------------------------------------------------ shared pieces
def _repeat(nb, geo, iterations):
    rin = nb.node('GeometryNodeRepeatInput')
    rout = nb.node('GeometryNodeRepeatOutput')
    rin.pair_with_output(rout)
    nb.set(rin, 'Iterations', iterations)
    nb.link(geo, rin.inputs['Geometry'])
    return rin, rout


def _rv(nb, dtype, lo, hi, ident, seed):
    """A Random Value of dtype ('FLOAT', 'INT', 'FLOAT_VECTOR') between lo and hi, for ID ident and Seed seed (its
    enabled sockets: the node has one Min, Max and Value per type)."""
    n = nb.node('FunctionNodeRandomValue', props={'data_type': dtype})
    for k, v in (('Min', lo), ('Max', hi), ('ID', ident), ('Seed', seed)):
        nb.set(n, k, v)
    want = {'FLOAT': 'VALUE', 'INT': 'INT', 'FLOAT_VECTOR': 'VECTOR'}[dtype]
    return [s for s in n.outputs if s.enabled and s.type == want][0]


def _rotv(nb, v, angle, axis):
    return nb.out(nb.node('ShaderNodeVectorRotate', props={'rotation_type': axis}, inputs={'Vector': v,
                                                                                         'Angle': angle}))


def _flash(nb, g, beat, bar):
    """The beat's flash: Beat Flash x e^(-Flash Decay x the beat's fraction), the downbeat 1.8 x."""
    downb = nb.compare('LESS_THAN', nb.math('FRACT', bar), 0.25 - 0.001)
    return nb.mul(nb.mul(g.socket('Flash'), nb.math('EXPONENT', nb.mul(nb.math('FRACT', beat), nb.mul(
        g.socket('FlashD'), -1.0)))), nb.madd(downb, 0.8, 1.0))


def _light_inputs(g, light=1.0, rest=0.2, kick=0.8, flash=0.5, decay=6.0):
    g.panel('Light')
    g.inp('Light', 'FLOAT', light, 0.0, 50.0, description='x the band of its place (its colour, its column)')
    g.inp('Rest Light', 'FLOAT', rest, 0.0, 10.0, key='RestL')
    g.inp('Kick Light', 'FLOAT', kick, 0.0, 50.0, key='KickL', description='A flash on every kick')
    g.inp('Beat Flash', 'FLOAT', flash, 0.0, 50.0, key='Flash', description='A flash on every beat (the downbeat '
          '1.8 x)')
    g.inp('Flash Decay', 'FLOAT', decay, 0.1, 50.0, key='FlashD')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')


def _spectrum_inputs(g, lo=1.0, hi=44.0):
    g.panel('Spectrum')
    g.inp('Source', 'MENU', key='Source', description='The spectrum whose bands light it')
    g.inp('Low Band', 'FLOAT', lo, 0.0, 511.0, key='BandLo')
    g.inp('High Band', 'FLOAT', hi, 0.0, 511.0, key='BandHi')
    g.inp('Curve', 'FLOAT', 1.5, 0.2, 6.0)
    g.inp('Gain', 'FLOAT', 1.0, 0.0, 20.0)


# ------------------------------------------------------------------------------------ MX Chaos
def _flame_map(nb, p, ph_s, ph_c, swing):
    """Neb Motion's three maps (his ifs_tree, 'flame'): an affine turn about z and x, scale and offset, then a blend
    of linear and spherical (the first and third) or a sine (the second); the first and third maps' angles swing
    with the shape's phase."""
    def aff(v, rz, sc, off, rx):
        v = _rotv(nb, v, rz, 'Z_AXIS')
        v = _rotv(nb, v, rx, 'X_AXIS')
        return nb.vmath('ADD', nb.vmath('SCALE', v, scale=sc), nb.xyz(*off))

    def sph(v):
        return nb.vmath('SCALE', v, scale=nb.div(1.0, nb.add(nb.vmath('DOT_PRODUCT', v, v), 0.05)))

    a0 = aff(p, nb.madd(ph_s, swing, 0.6), 0.62, (0.45, 0.10, 0.0), 0.5)
    a1 = aff(p, -1.9, 0.55, (-0.40, 0.30, 0.15), -0.7)
    a2 = aff(p, nb.madd(ph_c, nb.mul(swing, 0.7), 2.6), 0.50, (0.05, -0.50, -0.10), 1.1)
    return [nb.vmath('ADD', nb.vmath('SCALE', a0, scale=0.55), nb.vmath('SCALE', sph(a0), scale=0.45)),
            nb.vmath('SINE', nb.vmath('SCALE', a1, scale=1.6)),
            nb.vmath('ADD', nb.vmath('SCALE', a2, scale=0.7), nb.vmath('SCALE', sph(a2), scale=0.3))]


def build_chaos():
    """v54: iterated maps. Points (Points of them, at random places in a cube 2 wide, the same every frame for its
    Seed) are each thrown Iterations times through the mode's maps:
      Flame     one of Neb Motion's three maps picked for each point at each step (his JWildfire flame): mxq_c, the
                colour, averaging toward the picked map's (0, 0.55, 0.9); the first and third maps' angles swing by
                Swing x sin and cos of the shape's phase. 3D: its depth kept (x Depth)
      Clifford  x' = sin(a y) + c cos(a x), y' = sin(b x) + d cos(b y), a = A + Morph sin, b = B + Morph cos of the
                phase; the colour averaging toward the direction of each step. Flat, x / (1 + |C|), y / (1 + |D|)
      Julia     z' = +/- sqrt(z - c), the sign picked for each point at each step, so the cloud settles on the Julia
                set's edge; c = Julia Scale x (e/2 - e^2/4), e = e^(i 2 pi (Julia Angle + the phase)): the edge of
                the Mandelbrot set's cardioid, where the Julia sets are joined-up lace; the colour averaging toward the
                signs picked (its place along the edge). Flat, / 1.6
    The shape's phase (turns): Step x the beats stepped (Steps a Beat a beat, each step eased over Step Ease) + Bass
    Bend x the bass + Drift x the beats. The cloud: Size across, its middle at Height, turned about the view (y) by
    Spin a bar and Beat Turn a step, thrown out by Kick Throw x the kick. The light (mx_lvl): Rest Light + Light x the
    band of its colour (Low Band to High Band) + Kick Light x the kick + the beat's flash; mx_u its colour (0 - 1)."""
    t = new_tree('MX Chaos')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Chaos')
    g.inp('Mode', 'MENU', key='Mode', description='Flame: Neb Motion\'s three swirling maps (3D); Clifford: Clifford '
          'Pickover\'s attractor; Julia: a Julia set\'s edge, by inverse iteration')
    g.inp('Points', 'INT', 60000, 1, 400000, description='How many points (each thrown through the maps every frame)')
    g.inp('Iterations', 'INT', 24, 1, 64, description='How many times each point goes through the maps')
    g.inp('Seed', 'INT', 0, 0, 10000)
    g.inp('Size', 'FLOAT', 2.0, 0.01, 100.0, subtype='DISTANCE', description='The cloud\'s size (its maps\' unit)')
    g.inp('Point Size', 'FLOAT', 0.006, 0.0005, 1.0, subtype='DISTANCE', key='PtSize', description='A point\'s radius')
    g.inp('Height', 'FLOAT', 0.0, -100.0, 100.0, subtype='DISTANCE', key='H0', description='The cloud\'s middle above '
          'the floor')
    g.inp('Depth', 'FLOAT', 1.0, 0.0, 4.0, description='Flame: its depth toward and away from you (0: flat)')
    g.panel('Shape')
    g.inp('Swing', 'FLOAT', 0.35, -6.3, 6.3, description='Flame: how far the first and third maps\' angles swing as '
          'the shape\'s phase goes round (radians)')
    g.inp('A', 'FLOAT', -1.7, -4.0, 4.0, key='CA', description='Clifford: a')
    g.inp('B', 'FLOAT', 1.8, -4.0, 4.0, key='CB', description='Clifford: b')
    g.inp('C', 'FLOAT', -1.9, -4.0, 4.0, key='CC', description='Clifford: c')
    g.inp('D', 'FLOAT', -0.4, -4.0, 4.0, key='CD', description='Clifford: d')
    g.inp('Morph', 'FLOAT', 0.3, 0.0, 2.0, description='Clifford: how far a and b go round as the phase goes round')
    g.inp('Julia Scale', 'FLOAT', 1.0, 0.5, 1.5, key='JScale', description='Julia: c on the cardioid\'s edge (1), '
          'inside it (less: rounder, fuller sets) or outside (more: lace breaking into dust)')
    g.inp('Julia Angle', 'FLOAT', 0.25, -1.0, 1.0, subtype='FACTOR', key='JAngle', description='Julia: where round '
          'the cardioid c starts (turns)')
    _spectrum_inputs(g)
    g.panel('Song')
    g.inp('Steps a Beat', 'FLOAT', 1.0, 0.0, 16.0, key='StepN', description='The shape steps on this many times a beat')
    g.inp('Step', 'FLOAT', 0.03125, -1.0, 1.0, description='How far the shape\'s phase moves on each step (turns)')
    g.inp('Step Ease', 'FLOAT', 0.35, 0.02, 1.0, subtype='FACTOR', key='StepE', description='The share of a step the '
          'move takes')
    g.inp('Step Snap', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', key='StepS', description='1: at full speed from the '
          'beat, settling; 0: easing in and out')
    g.inp('Bass Bend', 'FLOAT', 0.02, -1.0, 1.0, key='BassB', description='The phase moved this much more by the bass '
          '(turns at full bass)')
    g.inp('Drift', 'FLOAT', 0.0, -1.0, 1.0, description='The phase moving this much a beat as well (turns)')
    g.inp('Kick Throw', 'FLOAT', 0.1, -2.0, 2.0, key='KickT', description='The cloud this much bigger on the kick')
    g.inp('Spin', 'FLOAT', 0.0, -8.0, 8.0, description='Turns a bar about the view')
    g.inp('Beat Turn', 'FLOAT', 0.0, -6.3, 6.3, subtype='ANGLE', key='BTurn', description='A turn about the view on '
          'every step')
    _light_inputs(g, 1.0, 0.25, 0.8, 0.5, 6.0)
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The points (the Dust surface: additive light)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    mode = nb.menu_switch(g.socket('Mode'), CH_MODES, data_type='INT')
    beat = _smooth(nb, C, 'ch_beat')
    bar = _smooth(nb, C, 'ch_bar')
    kick = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    bass = nb.clamp(_smooth(nb, C, 'ch_bass'), 0.0, 1.5)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    tick = _tick_of(nb, nb.mul(beat, g.socket('StepN')), g.socket('StepE'), g.socket('StepS'))
    ph = nb.add(nb.add(nb.mul(tick, g.socket('Step')), nb.mul(bass, g.socket('BassB'))),
                nb.mul(beat, g.socket('Drift')))
    phr = nb.mul(ph, TAU)
    ph_s, ph_c = nb.math('SINE', phr), nb.math('COSINE', phr)
    nb.next_col()
    # ---- the seeds: Points at random places, the same every frame
    n_pts = g.socket('Points')
    seed = g.socket('Seed')
    pts = nb.node('GeometryNodePoints', {'Count': n_pts, 'Radius': g.socket('PtSize')}).outputs[0]
    pos0 = _rv(nb, 'FLOAT_VECTOR', (-1.0, -1.0, -1.0), (1.0, 1.0, 1.0), nb.index(), seed)
    pts = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Position': pos0}).outputs[0]
    pts = nb.store(pts, 'mxq_c', 0.5)
    flat = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Position': nb.vmath('MULTIPLY', nb.position(),
                                                                                   nb.xyz(1.5, 1.5, 0.0))}).outputs[0]
    nb.next_col()
    # ---- Flame: one of the three maps for each point at each step (each map worked out only for the points that
    # picked it: a Set Position each, on its selection)
    rin, rout = _repeat(nb, pts, g.socket('Iterations'))
    it = rin.outputs['Iteration']
    pick = _rv(nb, 'INT', 0, 2, nb.index(), nb.madd(seed, 1000.0, it))
    geo = nb.store(rin.outputs['Geometry'], 'mxq_k', pick)
    maps = _flame_map(nb, nb.position(), ph_s, ph_c, g.socket('Swing'))
    for m_, map_ in enumerate(maps):
        geo = nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Selection': nb.compare(
            'EQUAL', nb.named('mxq_k'), float(m_)), 'Position': map_}).outputs[0]
    cval = nb.madd(nb.compare('EQUAL', nb.named('mxq_k'), 1.0), 0.55, nb.mul(nb.compare(
        'EQUAL', nb.named('mxq_k'), 2.0), 0.9))
    geo = nb.store(geo, 'mxq_c', nb.mul(nb.add(nb.named('mxq_c'), cval), 0.5))
    nb.link(geo, rout.inputs['Geometry'])
    g_flame = rout.outputs['Geometry']
    nb.next_col()
    # ---- Clifford: x' = sin(a y) + c cos(a x), y' = sin(b x) + d cos(b y)
    rin, rout = _repeat(nb, flat, g.socket('Iterations'))
    px, py, _pz = nb.sep(nb.position())
    ca = nb.madd(g.socket('Morph'), ph_s, g.socket('CA'))
    cb = nb.madd(g.socket('Morph'), ph_c, g.socket('CB'))
    nx = nb.add(nb.math('SINE', nb.mul(ca, py)), nb.mul(g.socket('CC'), nb.math('COSINE', nb.mul(ca, px))))
    ny = nb.add(nb.math('SINE', nb.mul(cb, px)), nb.mul(g.socket('CD'), nb.math('COSINE', nb.mul(cb, py))))
    cdir = nb.madd(nb.math('SINE', nb.math('ARCTAN2', nb.sub(ny, py), nb.sub(nx, px))), 0.5, 0.5)
    geo = nb.node('GeometryNodeSetPosition', {'Geometry': rin.outputs['Geometry'], 'Position': nb.xyz(nx, ny, 0.0)}
                  ).outputs[0]
    geo = nb.store(geo, 'mxq_c', nb.mul(nb.add(nb.named('mxq_c'), cdir), 0.5))
    nb.link(geo, rout.inputs['Geometry'])
    g_cliff = rout.outputs['Geometry']
    nb.next_col()
    # ---- Julia: z' = +/- sqrt(z - c), c on the cardioid's edge
    th = nb.mul(nb.add(g.socket('JAngle'), ph), TAU)
    jr = nb.mul(g.socket('JScale'), nb.sub(nb.mul(nb.math('COSINE', th), 0.5),
                                           nb.mul(nb.math('COSINE', nb.mul(th, 2.0)), 0.25)))
    ji = nb.mul(g.socket('JScale'), nb.sub(nb.mul(nb.math('SINE', th), 0.5),
                                           nb.mul(nb.math('SINE', nb.mul(th, 2.0)), 0.25)))
    rin, rout = _repeat(nb, flat, g.socket('Iterations'))
    it = rin.outputs['Iteration']
    zx, zy, _zz = nb.sep(nb.position())
    wx, wy = nb.sub(zx, jr), nb.sub(zy, ji)
    wr = nb.math('SQRT', nb.add(nb.mul(wx, wx), nb.mul(wy, wy)))
    re_ = nb.math('SQRT', nb.math('MAXIMUM', nb.mul(nb.add(wr, wx), 0.5), 0.0))
    im_ = nb.mul(nb.math('SIGN', wy), nb.math('SQRT', nb.math('MAXIMUM', nb.mul(nb.sub(wr, wx), 0.5), 0.0)))
    bit = _rv(nb, 'INT', 0, 1, nb.index(), nb.madd(seed, 1000.0, nb.add(it, 500.0)))
    sgn = nb.madd(bit, 2.0, -1.0)
    geo = nb.node('GeometryNodeSetPosition', {'Geometry': rin.outputs['Geometry'], 'Position': nb.xyz(
        nb.mul(sgn, re_), nb.mul(sgn, im_), 0.0)}).outputs[0]
    geo = nb.store(geo, 'mxq_c', nb.mul(nb.add(nb.named('mxq_c'), nb.add(bit, 0.0)), 0.5))
    nb.link(geo, rout.inputs['Geometry'])
    g_julia = rout.outputs['Geometry']
    nb.next_col()
    # ---- the cloud: the mode's own, fitted, stood up facing you (x across, z up, y away), turned, thrown out
    cloud = nb.index_switch(mode, [g_flame, g_cliff, g_julia], data_type='GEOMETRY')
    mf = nb.add(mode, 0.0)
    is_f = nb.compare('EQUAL', mf, 0.0)
    is_c = nb.compare('EQUAL', mf, 1.0)
    qx, qy, qz = nb.sep(nb.position())
    sx = nb.mixf(is_c, nb.mixf(is_f, 1.0 / 1.6, 1.0 / 1.3), nb.div(1.0, nb.add(nb.math('ABSOLUTE', g.socket('CC')),
                                                                              1.0)))
    sy = nb.mixf(is_c, nb.mixf(is_f, 1.0 / 1.6, 1.0 / 1.3), nb.div(1.0, nb.add(nb.math('ABSOLUTE', g.socket('CD')),
                                                                              1.0)))
    S_ = nb.mul(g.socket('Size'), nb.madd(kick, g.socket('KickT'), 1.0))
    loc = nb.xyz(nb.mul(nb.mul(qx, sx), S_), nb.mul(nb.mul(nb.mul(qz, is_f), g.socket('Depth')), nb.mul(S_, 1.0 / 1.3)),
                 nb.mul(nb.mul(qy, sy), S_))
    turn = nb.add(nb.mul(nb.mul(bar, g.socket('Spin')), TAU), nb.mul(nb.math('FLOOR', nb.mul(beat, g.socket('StepN'))),
                                                                     g.socket('BTurn')))
    turn = nb.add(turn, nb.mul(_snap(nb, nb.div(nb.math('FRACT', nb.mul(beat, g.socket('StepN'))), nb.math(
        'MAXIMUM', g.socket('StepE'), 0.01)), g.socket('StepS')), g.socket('BTurn')))
    loc = _rotv(nb, loc, turn, 'Y_AXIS')
    cloud = nb.node('GeometryNodeSetPosition', {'Geometry': cloud, 'Position': nb.vmath('ADD', loc, nb.xyz(
        0.0, 0.0, g.socket('H0')))}).outputs[0]
    nb.next_col()
    # ---- the light: each point by the band of its colour, the kick, the beat's flash
    u = nb.clamp(nb.named('mxq_c'), 0.0, 1.0)
    band = nb.mixf(u, g.socket('BandLo'), g.socket('BandHi'))
    lv = _level(nb, C, src, C.frame, band, g)
    flash = _flash(nb, g, beat, bar)
    lvl = nb.add(nb.add(g.socket('RestL'), nb.mul(g.socket('Light'), lv)), nb.add(nb.mul(g.socket('KickL'), kick),
                                                                                 flash))
    cloud = _parts(nb, cloud, 0, u=u, val=u, age=0.0, lvl=lvl, hit=nb.add(nb.mul(g.socket('KickL'), kick), flash),
                   glow=drop, kick=kick)
    cloud = _remove(nb, cloud, 'mxq_c', 'mxq_k')
    nb.link(_set_mat(nb, g, cloud), g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'Mode', 'Flame')
    t['mx_version'] = V54_VERSION
    return t


# ------------------------------------------------------------------------------------ MX Automaton
GLIDER = 2 + 32 + 64 + 128 + 256        # (a glider in a 3 x 3 box, bit dy x 3 + dx: (1,0) (2,1) (0,2) (1,2) (2,2))
WINDOW = 1536                           # (frames looked back for the epoch's start: 8 bars at 80 BPM and 30 fps)


def _bit(nb, code, k):
    """Bit k (a socket or number) of the whole number code. k is clamped to 0 - 30 first: outside a box a place far
    off would give 2^-250 (0 in float32), so floor(code / 0) = inf and inf mod 2 a NaN, which x 0 is still a NaN."""
    k = nb.clamp(k, 0.0, 30.0)
    return nb.math('FLOORED_MODULO', nb.math('FLOOR', nb.div(nb.add(code, 0.5), nb.math('POWER', 2.0, k))), 2.0)


def _cell_at(nb, W, H, ci, cj, dx, dy):
    """The index of the cell dx across and dy down from (ci, cj), wrapping round (a torus)."""
    return nb.float_to_int(nb.madd(nb.math('FLOORED_MODULO', nb.add(cj, dy), H), W,
                                   nb.math('FLOORED_MODULO', nb.add(ci, dx), W)), 'ROUND')


def _hash01(nb, a, b, c, d=0.0):
    """A random number 0 - 1 for the four numbers (the same every frame)."""
    return nb.out(nb.node('ShaderNodeTexWhiteNoise', props={'noise_dimensions': '4D'}, inputs={
        'Vector': nb.xyz(nb.add(a, 0.37), nb.add(b, 0.61), nb.add(c, 0.13)), 'W': nb.add(d, 0.29)}))


def build_automaton():
    """v54: cellular automata. A grid of Columns x Rows cells facing you (Cell apart, the middle at Height; cell (i,
    j) i across, j down), its state run from the start of each epoch (Epoch Bars of the song) a generation every 1 /
    Steps a Beat beats - so the generations so far are always the ones since the epoch began, any frame on its own:
      Life   Conway's Game of Life on a torus: a dead cell with three live neighbours is born, a live one with two or
             three lives on. The epoch's first generation: each cell alive with Seed Density x its column's band of
             the spectrum (the lows on the left) as the epoch begins. On every kick (ch_kick_acc going up) a glider
             is dropped somewhere new, heading a new way, in the generation it lands in
      Brain  Brian's Brain: an off cell with exactly two firing neighbours fires, a firing one starts dying, a dying
             one goes off - waves and gliders everywhere. Seeded the same way; every kick sparks a 2 x 2 block
      Rule   a one-line automaton, Wolfram's rule Rule Number: each new row the row above it a generation on (a cell
             from its left, itself and its right), printed at the bottom as the rows above move up - a strip
             printer. The epoch's first row seeded the same way, the rows above it empty; every kick flips three
             cells of the new row
    Each cell keeps how many generations since it was last alive (its afterglow, Afterglow generations long). The
    light (mx_lvl): a live (firing) cell Rest Light + Light x its column's band + Kick Light x the kick + the beat's
    flash; a dying one Dying x that; a dead one (Afterglow Light x its afterglow + Grid Light) x (1 + Kick Light x the
    kick + the beat's flash), so the whole board pulses with the beat. mx_val 1 alive, 0.5 dying, 0 dead;
    mx_age its afterglow (0 alive, 1 long dead); mx_u its column (0 - 1). Each cell a square Cell x (1 - Gap) wide
    with its place inside it (mxa_q, -1 - 1) for the Cells surface's rounded phosphor dots."""
    t = new_tree('MX Automaton')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Grid')
    g.inp('Rule', 'MENU', key='Rule', description='Life: Conway\'s Game of Life; Brain: Brian\'s Brain (fire, die, '
          'rest); Rule: a one-line Wolfram rule printed a row at a time')
    g.inp('Columns', 'INT', 96, 3, 512)
    g.inp('Rows', 'INT', 54, 3, 512)
    g.inp('Cell', 'FLOAT', 0.1, 0.001, 10.0, subtype='DISTANCE', description='Cell to cell')
    g.inp('Gap', 'FLOAT', 0.18, 0.0, 0.95, subtype='FACTOR', description='The dark between cells (a share of a cell)')
    g.inp('Height', 'FLOAT', 0.0, -100.0, 100.0, subtype='DISTANCE', key='H0', description='The grid\'s middle above '
          'the floor')
    g.inp('Rule Number', 'INT', 30, 0, 255, key='RuleN', description='Rule: Wolfram\'s number (30, 90, 110 ...)')
    g.inp('Seed', 'INT', 0, 0, 10000)
    _spectrum_inputs(g, 1.0, 44.0)
    g.panel('Song')
    g.inp('Epoch Bars', 'INT', 4, 1, 64, key='EpochB', description='The grid starts again from the song every this '
          'many bars')
    g.inp('Steps a Beat', 'FLOAT', 4.0, 0.25, 16.0, key='StepN', description='Generations a beat (4: one every 16th)')
    g.inp('Seed Density', 'FLOAT', 0.6, 0.0, 1.0, subtype='FACTOR', key='Density', description='A cell\'s chance of '
          'starting alive at its column\'s band\'s full level')
    g.inp('Seed Floor', 'FLOAT', 0.12, 0.0, 1.0, subtype='FACTOR', key='DensityF', description='Its chance at silence')
    g.inp('Kick Drops', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', key='KickD', description='Above a half: every kick '
          'drops a glider (Life), sparks a block (Brain) or flips cells of the new row (Rule)')
    _light_inputs(g, 0.9, 0.35, 0.9, 0.5, 6.0)
    g.inp('Dying', 'FLOAT', 0.45, 0.0, 2.0, subtype='FACTOR', description='Brain: a dying cell\'s share of the light')
    g.inp('Afterglow', 'FLOAT', 6.0, 0.0, 64.0, key='Glow', description='Generations a dead cell\'s light takes to '
          'fade')
    g.inp('Afterglow Light', 'FLOAT', 0.35, 0.0, 10.0, key='GlowL')
    g.inp('Grid Light', 'FLOAT', 0.03, 0.0, 10.0, key='GridL', description='Every cell\'s faint light, so the grid '
          'shows')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The cells (the Cells surface: rounded phosphor dots)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    rule = nb.menu_switch(g.socket('Rule'), AU_RULES, data_type='INT')
    beat = _smooth(nb, C, 'ch_beat')
    bar = _smooth(nb, C, 'ch_bar')
    kick = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    W = nb.math('MAXIMUM', nb.math('ROUND', g.socket('Columns')), 3.0)
    H = nb.math('MAXIMUM', nb.math('ROUND', g.socket('Rows')), 3.0)
    eb = nb.math('MAXIMUM', nb.math('ROUND', g.socket('EpochB')), 1.0)
    stn = g.socket('StepN')
    # (the epoch, found on the song's own frames so every frame agrees on it: a point for each of the last WINDOW
    # frames, the earliest still in this epoch (its bars over Epoch Bars, floored) the frame it began on; the
    # generations so far the beats since then x Steps a Beat; each kick (ch_kick_acc going up) at the generation it
    # landed in)
    f0 = nb.math('FLOOR', nb.add(C.frame, 0.0001))
    ep = nb.math('FLOOR', nb.div(C.chan_at('ch_bar', f0), eb))
    win = nb.node('GeometryNodePoints', {'Count': WINDOW, 'Radius': 0.01}).outputs[0]
    fk = nb.sub(f0, nb.index())
    same = nb.mul(nb.compare('EQUAL', nb.math('FLOOR', nb.div(C.chan_at('ch_bar', fk), eb)), ep),
                  nb.compare('GREATER_EQUAL', fk, 0.0))
    win = nb.store(win, 'mxq_in', same)
    kmax = _stat(nb, win, nb.index(), nb.compare('GREATER_THAN', nb.named('mxq_in'), 0.5), 'Max')
    f_ep = nb.sub(f0, kmax)
    beat_ep = C.chan_at('ch_beat', f_ep)
    gens = nb.math('MAXIMUM', nb.math('FLOOR', nb.add(nb.mul(nb.sub(beat, beat_ep), stn), 0.0001)), 0.0)
    kc = nb.math('ROUND', C.chan_at('ch_kick_acc', fk))
    kp = nb.math('ROUND', C.chan_at('ch_kick_acc', nb.sub(fk, 1.0)))
    gk = nb.math('FLOOR', nb.add(nb.mul(nb.sub(C.chan_at('ch_beat', fk), beat_ep), stn), 0.0001))
    onset = nb.mul(nb.compare('GREATER_THAN', kc, kp), nb.compare('GREATER_THAN', nb.named('mxq_in'), 0.5))
    win = nb.store(win, 'mxq_og', nb.sub(nb.mul(onset, nb.add(gk, 1.0)), 1.0))
    seed = g.socket('Seed')
    nb.next_col()
    # ---- the cells: index j W + i, i across, j down
    cells = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nb.mul(W, H), 'ROUND'), 'Radius': 0.01}
                    ).outputs[0]
    ci = nb.math('FLOORED_MODULO', nb.index(), W)
    cj = nb.math('FLOOR', nb.div(nb.add(nb.index(), 0.5), W))
    cells = nb.store(nb.store(cells, 'mxa_i', ci), 'mxa_j', cj)
    ui = nb.div(ci, nb.math('MAXIMUM', nb.sub(W, 1.0), 1.0))
    band = nb.mixf(ui, g.socket('BandLo'), g.socket('BandHi'))
    lv_ep = _level(nb, C, src, f_ep, band, g)          # (the spectrum on the epoch's first frame)
    chance = nb.mixf(lv_ep, g.socket('DensityF'), g.socket('Density'))
    born = nb.compare('LESS_THAN', _hash01(nb, ci, cj, ep, nb.add(seed, 0.0)), chance)
    is_rule = nb.compare('EQUAL', nb.add(rule, 0.0), 2.0)
    bottom = nb.compare('GREATER_THAN', cj, nb.sub(H, 1.5))
    alive0 = nb.mul(nb.add(born, 0.0), nb.mixf(is_rule, 1.0, nb.add(bottom, 0.0)))
    cells = nb.store(cells, 'mxa_s', alive0)                      # (0 off, 1 alive / firing, 2 dying)
    cells = nb.store(cells, 'mxa_age', nb.mixf(alive0, 99.0, 0.0))
    nb.next_col()

    def kick_at(it):
        """1 if a kick landed in generation it + 1 (and Kick Drops is on)."""
        hit = _stat(nb, win, nb.compare('EQUAL', nb.named('mxq_og'), nb.add(nb.add(it, 0.0), 1.0)), None, 'Max')
        return nb.mul(nb.compare('GREATER_THAN', hit, 0.5), nb.compare('GREATER_THAN', g.socket('KickD'), 0.5))

    def drop_box(it, size):
        """(in the box, dx, dy): the cell's place in a size x size box dropped somewhere new for generation it + 1."""
        hx = _hash01(nb, ep, nb.add(it, 0.0), 11.0, seed)
        hy = _hash01(nb, ep, nb.add(it, 0.0), 23.0, seed)
        cx = nb.math('FLOOR', nb.mul(hx, W))
        cy = nb.math('FLOOR', nb.mul(hy, H))
        dx = nb.math('FLOORED_MODULO', nb.sub(nb.named('mxa_i'), cx), W)
        dy = nb.math('FLOORED_MODULO', nb.sub(nb.named('mxa_j'), cy), H)
        inb = nb.mul(nb.compare('LESS_THAN', dx, size - 0.5), nb.compare('LESS_THAN', dy, size - 0.5))
        return inb, dx, dy, hx, hy

    def neighbours(geo):
        """How many of the eight neighbours are alive (firing)."""
        on = nb.compare('EQUAL', nb.named('mxa_s'), 1.0)
        acc = None
        for dx in (-1.0, 0.0, 1.0):
            for dy in (-1.0, 0.0, 1.0):
                if dx == 0.0 and dy == 0.0:
                    continue
                v = nb.sample_index(geo, nb.add(on, 0.0), _cell_at(nb, W, H, nb.named('mxa_i'), nb.named('mxa_j'),
                                                                    dx, dy))
                acc = v if acc is None else nb.add(acc, v)
        return acc

    def age_of(s_new):
        return nb.mixf(nb.compare('EQUAL', s_new, 1.0), nb.math('MINIMUM', nb.add(nb.named('mxa_age'), 1.0), 99.0),
                       0.0)

    # ---- Life
    rin, rout = _repeat(nb, cells, gens)
    it = rin.outputs['Iteration']
    geo = rin.outputs['Geometry']
    n = neighbours(geo)
    s = nb.named('mxa_s')
    alive = nb.compare('EQUAL', s, 1.0)
    life = nb.add(nb.compare('EQUAL', n, 3.0), nb.mul(alive, nb.compare('EQUAL', n, 2.0)))
    inb, dx, dy, hx, hy = drop_box(it, 3.0)
    fx = nb.compare('GREATER_THAN', _hash01(nb, ep, nb.add(it, 0.0), 37.0, seed), 0.5)
    fy = nb.compare('GREATER_THAN', _hash01(nb, ep, nb.add(it, 0.0), 41.0, seed), 0.5)
    gdx = nb.mixf(fx, dx, nb.sub(2.0, dx))
    gdy = nb.mixf(fy, dy, nb.sub(2.0, dy))
    glider = nb.mul(nb.mul(inb, _bit(nb, float(GLIDER), nb.madd(gdy, 3.0, gdx))), kick_at(it))
    s_life = nb.math('MINIMUM', nb.add(nb.math('MINIMUM', life, 1.0), glider), 1.0)
    geo = nb.store(geo, 'mxa_s', s_life)
    geo = nb.store(geo, 'mxa_age', age_of(nb.named('mxa_s')))
    nb.link(geo, rout.inputs['Geometry'])
    g_life = rout.outputs['Geometry']
    nb.next_col()
    # ---- Brain: off -> firing with exactly two firing neighbours; firing -> dying; dying -> off
    rin, rout = _repeat(nb, cells, gens)
    it = rin.outputs['Iteration']
    geo = rin.outputs['Geometry']
    n = neighbours(geo)
    s = nb.named('mxa_s')
    fire = nb.mul(nb.compare('EQUAL', s, 0.0), nb.compare('EQUAL', n, 2.0))
    inb, _dx, _dy, _hx, _hy = drop_box(it, 2.0)
    spark = nb.mul(nb.mul(inb, kick_at(it)), nb.compare('EQUAL', s, 0.0))
    s_brain = nb.add(nb.mul(nb.math('MINIMUM', nb.add(fire, spark), 1.0), 1.0),
                     nb.mul(nb.compare('EQUAL', s, 1.0), 2.0))
    geo = nb.store(geo, 'mxa_age', age_of(s_brain))
    geo = nb.store(geo, 'mxa_s', s_brain)
    nb.link(geo, rout.inputs['Geometry'])
    g_brain = rout.outputs['Geometry']
    nb.next_col()
    # ---- Rule: a one-line rule printed a row at a time, the newest at the bottom and the rows moving up - so the
    # board is always the last Rows generations. They are kept as a ring of rows (generation n in row n mod Rows), so
    # each generation works out only its own row from the one before (the rule on the left, the cell and the right
    # of it, wrapping round), not the whole board; the rows are put in order after. Each epoch first runs a whole
    # board's worth of generations (Rows of them, no kicks) from its seed, so it starts already printed full
    born_r = nb.compare('LESS_THAN', _hash01(nb, ci, nb.sub(H, 1.0), ep, nb.add(seed, 0.0)), chance)
    rcells = nb.store(cells, 'mxa_s', nb.mul(nb.add(born_r, 0.0), nb.add(nb.compare('EQUAL', cj, 0.0), 0.0)))
    n_rule = nb.add(gens, H)
    rin, rout = _repeat(nb, rcells, n_rule)
    it = rin.outputs['Iteration']
    itg = nb.sub(it, H)                                          # (the epoch's generation: below 0 in the run-in)
    geo = rin.outputs['Geometry']
    mi = nb.named('mxa_i')
    base = nb.mul(nb.math('FLOORED_MODULO', it, H), W)          # (the row before: generation it)

    def prev_at(dx):
        return nb.sample_index(geo, nb.named('mxa_s'), nb.float_to_int(nb.add(base, nb.math(
            'FLOORED_MODULO', nb.add(mi, dx), W)), 'ROUND'))
    k3 = nb.add(nb.add(nb.mul(prev_at(-1.0), 4.0), nb.mul(prev_at(0.0), 2.0)), prev_at(1.0))
    nxt = _bit(nb, g.socket('RuleN'), k3)
    _inb, _dx, _dy, _hx, _hy = drop_box(itg, 3.0)
    flip = nb.mul(nb.compare('LESS_THAN', nb.math('FLOORED_MODULO', nb.sub(mi, nb.math('FLOOR', nb.mul(_hx, W))), W),
                                 2.5), nb.mul(kick_at(itg), nb.compare('GREATER_THAN', itg, -0.5)))
    nxt = nb.math('ABSOLUTE', nb.sub(nxt, flip))                  # (xor)
    row_new = nb.compare('EQUAL', nb.named('mxa_j'), nb.math('FLOORED_MODULO', nb.add(it, 1.0), H))
    st = nb.node('GeometryNodeStoreNamedAttribute', props={'data_type': 'FLOAT', 'domain': 'POINT'})
    nb.set(st, 'Geometry', geo)
    nb.set(st, 'Selection', row_new)
    nb.set(st, 'Name', 'mxa_s')
    nb.set(st, 'Value', nxt)
    nb.link(st.outputs[0], rout.inputs['Geometry'])
    ring = rout.outputs['Geometry']
    # (in order: row j shows generation n_rule - (Rows - 1 - j), from its place in the ring)
    slot = nb.math('FLOORED_MODULO', nb.sub(n_rule, nb.sub(nb.sub(H, 1.0), nb.named('mxa_j'))), H)
    s_rule = nb.sample_index(ring, nb.named('mxa_s'), nb.float_to_int(nb.madd(slot, W, mi), 'ROUND'))
    g_rule = nb.store(ring, 'mxa_s', s_rule)
    g_rule = nb.store(g_rule, 'mxa_age', nb.mixf(nb.compare('EQUAL', nb.named('mxa_s'), 1.0), 99.0, 0.0))
    nb.next_col()
    # ---- the cells' light and places
    grid = nb.index_switch(rule, [g_life, g_brain, g_rule], data_type='GEOMETRY')
    s = nb.named('mxa_s')
    a_on = nb.compare('EQUAL', s, 1.0)
    a_dy = nb.compare('EQUAL', s, 2.0)
    mi, mj = nb.named('mxa_i'), nb.named('mxa_j')
    u = nb.div(mi, nb.math('MAXIMUM', nb.sub(W, 1.0), 1.0))
    lv = _level(nb, C, src, C.frame, nb.mixf(u, g.socket('BandLo'), g.socket('BandHi')), g)
    flash = _flash(nb, g, beat, bar)
    live_l = nb.add(nb.add(g.socket('RestL'), nb.mul(g.socket('Light'), lv)), nb.add(nb.mul(g.socket('KickL'), kick),
                                                                                    flash))
    glow_n = nb.math('MAXIMUM', g.socket('Glow'), 0.001)
    aglow = nb.mul(nb.compare('GREATER_THAN', nb.named('mxa_age'), 0.5), nb.math('EXPONENT', nb.mul(nb.div(
        nb.sub(nb.named('mxa_age'), 1.0), glow_n), -2.0)))
    base_l = nb.add(nb.mul(aglow, g.socket('GlowL')), g.socket('GridL'))
    lvl = nb.add(nb.mul(live_l, nb.add(a_on, nb.mul(a_dy, g.socket('Dying')))),
                 nb.mul(base_l, nb.add(nb.add(nb.mul(g.socket('KickL'), kick), flash), 1.0)))
    val = nb.add(nb.add(a_on, 0.0), nb.mul(a_dy, 0.5))
    age = nb.mixf(nb.add(a_on, 0.0), nb.clamp(nb.div(nb.named('mxa_age'), glow_n), 0.0, 1.0), 0.0)
    cel = g.socket('Cell')
    px = nb.mul(nb.sub(mi, nb.mul(nb.sub(W, 1.0), 0.5)), cel)
    pz = nb.add(nb.mul(nb.sub(nb.mul(nb.sub(H, 1.0), 0.5), mj), cel), g.socket('H0'))
    grid = nb.node('GeometryNodeSetPosition', {'Geometry': grid, 'Position': nb.xyz(px, 0.0, pz)}).outputs[0]
    grid = _parts(nb, grid, 0, u=u, val=val, age=age, lvl=lvl, hit=nb.mul(nb.add(a_on, 0.0), nb.add(
        nb.mul(g.socket('KickL'), kick), flash)), glow=drop, kick=kick)
    side = nb.mul(cel, nb.sub(1.0, g.socket('Gap')))
    sq = nb.node('GeometryNodeMeshGrid', {'Size X': 1.0, 'Size Y': 1.0, 'Vertices X': 2, 'Vertices Y': 2}).outputs[
        'Mesh']
    sq = nb.store(sq, 'mxa_q', nb.vmath('SCALE', nb.position(), scale=2.0), data_type='FLOAT_VECTOR')
    sq = _xform(nb, sq, rot=nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(HALF_PI, 0.0, 0.0)}).outputs[0])
    inst = nb.node('GeometryNodeInstanceOnPoints', {'Points': grid, 'Instance': sq, 'Scale': nb.xyz(side, side, side)}
                   ).outputs[0]
    geo = nb.node('GeometryNodeRealizeInstances', {'Geometry': inst}).outputs[0]
    geo = _remove(nb, geo, 'mxa_i', 'mxa_j', 'mxa_s', 'mxa_age')
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'Rule', 'Life')
    t['mx_version'] = V54_VERSION
    return t


BUILDERS = {'MX Chaos': build_chaos, 'MX Automaton': build_automaton}
for _n, _b in BUILDERS.items():
    _b.version = V54_VERSION
