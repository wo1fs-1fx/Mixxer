"""v48: Song Machines, round 20 ("can u continue building out new color correction type presets and make changes to new
audio reactive presets + a batch of new unique ones") - five more machines, every move starting on the beat, on dark
grounds, as geometry-node visualizers. Each reads the baked audio like groups.py's (MX_DATA_*: plays, scrubs and
renders exactly, nothing running at render time) and stores mx_val / mx_age / mx_u / mx_kick / mx_glow, so it wears
any Surface.

  MX FlipWall     A flip-disc board (the old bus-stop signs): a wall of discs, black one side and bright the other,
                  flipping over between patterns - an EQ stepping on the 16ths, rings spreading from the middle on the
                  kick, the beat counted 1 2 3 4 in big digits, a wipe across the board each beat, a checker inverting
                  in a ripple, a pinwheel stepping round - a new one every few bars, the discs clattering over in a
                  sweep, overshooting and settling, glinting as they turn edge-on
  MX RippleTank   A ripple tank: dark water and the song's drops on it - every kick a drop in the middle, every snare
                  one to the left or right, the hats a scatter - each falling from above and landing exactly on its
                  hit, its rings spreading and crossing the others; two dippers at the back making waves with the bass,
                  locked to the beat, so the rings run through their interference
  MX Harmonograph A harmonograph drawing in light: two pendulums' swings (their ratio new each figure) drawn by a pen
                  as a decaying figure over a few bars, its loops locked to the beat, every beat's stretch of line
                  brighter and a bead on it, the line as bright as the song was loud when it was drawn; the last
                  figure fading behind the new one
  MX IrisWall     A wall of camera irises: their blades turning in to close and out to open, each iris as open as its
                  band of the spectrum, snapping to it on every 16th; the blades stepping round on every beat, every
                  iris blinking shut on the bar's downbeat; the light behind each pouring through, a ring round each
                  flashing on the beat
  MX Gimbal       A gimbal counting the beats: rings inside rings on pins, each turning a quarter about its pin from
                  the beat - the innermost every beat, the next every two, every four, every eight, the outermost
                  every sixteen (a binary counter) - their LEDs filling round with their bands, each flashing as it
                  turns, a core pulsing on the kick
"""
import math

from .groups import SPEC_SOURCES, Ctx, _join, _menu_default, data_inputs
from .groups_art import _rand
from .groups_v29b import _at_t, _smooth
from .groups_v44 import _remove, _set_mat
from .groups_v46 import _beat_clock
from .groups_v47 import _box, _count, _hits_near, _len_xy, _onset, _parts, _tube
from .nodes import NB, Iface, new_tree

V48_VERSION = 1
# (v49, round 21's marks on the Song Machines 5 page: Harmonograph "could u try some where the timing is more on beat
# for the reset" - its Beat Draw, Reset Flash and Ghost Grow; Iris Wall "can we make one color and have the lens iris
# more detailed" - its Lens Detail; Gimbal "the outer most ring flipping that throws it off a bit, maybe it can land on
# beat a bit more" - its Land, Weight and Bounce. Each new knob 0 / off by default, and off the machine is round 20's
# to the bit (tests/bl_v49.py against tests/ref/groups_v48_r20.py). v50, round 22's mark on the Song Machines 6 page:
# Iris Wall "can u just have the camera lens' no back covering and no glow" - its Back Light (on by default: round 21's
# wall to the bit, tests/bl_v50.py against tests/ref/groups_v48_r21.py); the Look turns it, the faceplate and the glow
# off)
V48_CHANGED = {'MX Harmonograph': 2, 'MX IrisWall': 3, 'MX Gimbal': 2}   # (v50: Iris Wall's Back Light)
TAU = 2.0 * math.pi
HALF_PI = 0.5 * math.pi


# ------------------------------------------------------------------------------------ shared
def _xor(nb, a, b):
    """a xor b, for 0 / 1 values."""
    return nb.math('ABSOLUTE', nb.sub(a, b))


def _parity(nb, v):
    return nb.math('FLOORED_MODULO', nb.math('FLOOR', v), 2.0)


def _snap(nb, x, snap):
    """An ease over x (0 - 1, clamped): smoothstep, or with snap 1 at full speed from the start and settling (1 - (1 -
    x)^3) - a move that starts on the beat to the eye."""
    x = nb.clamp(x, 0.0, 1.0)
    om = nb.sub(1.0, x)
    return nb.mixf(snap, nb.mul(nb.mul(x, x), nb.madd(x, -2.0, 3.0)), nb.sub(1.0, nb.mul(nb.mul(om, om), om)))


def _rate(nb, C, fq):
    """Beats a frame at song frame fq (the tracked beat's slope)."""
    return nb.math('MAXIMUM', nb.sub(_at_t(nb, C, 'ch_beat', fq), _at_t(nb, C, 'ch_beat', nb.sub(fq, 1.0))), 0.002)


def _sixteenth(nb, C, fq, back=0.0):
    """The song frame the 16th note playing at fq began on (back 1: the one before it)."""
    ph = nb.math('FRACT', nb.mul(_at_t(nb, C, 'ch_beat', fq), 4.0))
    return nb.sub(fq, nb.div(nb.mul(nb.add(ph, back), 0.25), _rate(nb, C, fq)))


def _euler(nb, x, y, z):
    return nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(x, y, z)}).outputs[0]


def _xform(nb, geo, translate=None, rot=None, scale=None):
    ins = {'Geometry': geo}
    if translate is not None:
        ins['Translation'] = translate
    if rot is not None:
        ins['Rotation'] = rot
    if scale is not None:
        ins['Scale'] = scale
    return nb.node('GeometryNodeTransform', ins).outputs[0]


def _on(nb, cond, geo):
    return nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'}, inputs={'Switch': cond, 'True': geo}
                   ).outputs[0]


def _level(nb, C, src, f, band, g):
    """A band's level at frame f, through Curve and Gain, 0 - 1."""
    return nb.clamp(nb.mul(nb.math('POWER', nb.math('MAXIMUM', C.spec_at(src, f, band), 0.0), g.socket('Curve')),
                           g.socket('Gain')), 0.0, 1.0)


def _slots(nb, pts, count, n, names):
    """The last n points of a cloud of hits (in frame order: the latest last), j = 0 the latest: [(valid, {name:
    value})] - each named attribute sampled at its index (count - 1 - j)."""
    out = []
    for j in range(n):
        idx = nb.sub(count, float(j + 1))
        ii = nb.float_to_int(nb.math('MAXIMUM', idx, 0.0), 'ROUND')
        out.append((nb.compare('GREATER_THAN', idx, -0.5),
                    {k: nb.sample_index(pts, nb.named(k), ii) for k in names}))
    return out


# ------------------------------------------------------------------------------------ MX FlipWall
FW_PATTERNS = ('EQ', 'Rings', 'Count', 'Wipe', 'Checker', 'Spiral')
# (the digits 1 - 4 on a 5 x 7 grid, a row each from the top, the left column the 16s bit)
FW_DIGITS = ((4, 12, 4, 4, 4, 4, 14), (14, 17, 1, 2, 4, 8, 31), (14, 17, 1, 6, 1, 17, 14), (2, 6, 10, 18, 31, 2, 2))
FW_SAMPLES = 4          # (moments over a flip, averaged: how far over a disc is)
FW_KICKS = 4            # (the kicks' rings kept)


def _disc(nb, R, T):
    """A flip disc a unit's pitch: its edge (mx_part 2), its dark face toward you (0, -y) and bright face behind (1),
    each a mesh of its own (the parts exact at the vertices)."""
    side = nb.node('GeometryNodeMeshCylinder', props={'fill_type': 'NONE'}, inputs={'Vertices': 24, 'Radius': R,
                                                                                    'Depth': T}).outputs['Mesh']
    side = nb.store(side, 'mx_part', 2.0)
    faces = []
    for z, part in ((0.5, 0.0), (-0.5, 1.0)):
        f = nb.node('GeometryNodeMeshCircle', props={'fill_type': 'NGON'}, inputs={'Vertices': 24, 'Radius': R}
                    ).outputs[0]
        if z < 0.0:
            f = nb.node('GeometryNodeFlipFaces', {'Mesh': f}).outputs[0]
        f = _xform(nb, f, translate=nb.xyz(0.0, 0.0, nb.mul(T, z)))
        faces.append(nb.store(f, 'mx_part', part))
    disc = _join(nb, side, *faces)
    return _xform(nb, disc, rot=_euler(nb, HALF_PI, 0.0, 0.0))


def build_flip_wall():
    """v48: a flip-disc board. Each disc's state (bright face out or not) is a pattern of the song at that moment -
    the patterns in turn, a new one every Pattern Bars on the downbeat (or one held); how far over a disc is, the
    average of its state over the last Flip Time (so it turns as the state changes, at full speed from the change),
    through an overshoot that settles; the change sweeping across the board left to right over Stagger.
    EQ: the spectrum's bands across, each column's height its band's level at the start of the 16th note (so it steps
    on the 16ths); Rings: a ring spreading from the middle on every kick; Count: the beat of the bar in big digits,
    the board inverted on the downbeat; Wipe: diagonal stripes inverted by a wipe across the board on every beat, from
    a new side each time; Checker: a checker inverting on every beat in a ripple from the corner; Spiral: a pinwheel
    stepping half an arm round on every beat."""
    t = new_tree('MX FlipWall')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum the EQ shows (the lows at the left)')
    g.inp('Low Band', 'FLOAT', 1.0, 0.0, 511.0, key='BandLo')
    g.inp('High Band', 'FLOAT', 48.0, 0.0, 511.0, key='BandHi')
    g.inp('Curve', 'FLOAT', 1.8, 0.2, 6.0)
    g.inp('Gain', 'FLOAT', 1.0, 0.0, 20.0)
    g.panel('Board')
    g.inp('Columns', 'INT', 40, 4, 160)
    g.inp('Rows', 'INT', 22, 4, 100)
    g.inp('Pitch', 'FLOAT', 0.16, 0.01, 2.0, subtype='DISTANCE', description='From one disc to the next')
    g.inp('Disc Size', 'FLOAT', 0.88, 0.1, 1.0, subtype='FACTOR', key='DiscS', description='A disc across, a share of '
          'the pitch')
    g.inp('Height', 'FLOAT', 1.9, -50.0, 50.0, subtype='DISTANCE', description='The board\'s middle')
    g.inp('Panel', 'BOOL', True, description='The black panel behind the discs')
    g.panel('Patterns')
    g.inp('Pattern', 'INT', 0, 0, 6, description='0 runs through them all, a new one every Pattern Bars on the '
          'downbeat; or one held: 1 EQ, 2 Rings, 3 Count, 4 Wipe, 5 Checker, 6 Spiral')
    g.inp('Pattern Bars', 'FLOAT', 4.0, 0.25, 64.0, key='PatBars', description='Bars each pattern stays')
    g.inp('Flip Time', 'FLOAT', 0.14, 0.02, 1.0, key='FlipT', description='Seconds a disc takes to flip over')
    g.inp('Stagger', 'FLOAT', 0.04, 0.0, 1.0, description='Seconds a change takes to sweep across the board, left to '
          'right (a real board updates a column at a time)')
    g.inp('Bounce', 'FLOAT', 1.2, 0.0, 4.0, description='How far a disc overshoots as it lands, settling back')
    g.inp('Ring Speed', 'FLOAT', 30.0, 1.0, 400.0, key='RingV', description='Rings: how fast a kick\'s ring spreads '
          '(discs a second)')
    g.inp('Ring Width', 'FLOAT', 2.0, 0.5, 20.0, key='RingW', description='Rings: discs across a ring')
    g.inp('Ring Life', 'FLOAT', 0.9, 0.1, 5.0, key='RingL', description='Rings: seconds a ring lasts')
    g.inp('Wipe Beats', 'FLOAT', 0.5, 0.05, 1.0, subtype='FACTOR', key='WipeB', description='Wipe: the share of a '
          'beat a wipe takes to cross the board')
    g.inp('Spiral Arms', 'INT', 6, 1, 32, key='Arms')
    g.inp('Spiral Twist', 'FLOAT', 1.5, -20.0, 20.0, key='Twist', description='Spiral: how far the arms wind out')
    g.panel('Light')
    g.inp('On Glow', 'FLOAT', 0.6, 0.0, 20.0, key='OnGlow', description='How bright a disc\'s bright face glows')
    g.inp('Glint', 'FLOAT', 1.2, 0.0, 20.0, description='How bright a disc flashes as it turns through edge-on')
    g.inp('Kick', 'FLOAT', 0.35, 0.0, 20.0, description='The bright faces swelling on the kick')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The board (Flip Disc surface: dark faces, bright faces in a gradient '
          'up the board, a black panel)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    fps = nb.math('MAXIMUM', g.socket('FPS'), 1.0)
    cols = nb.math('MAXIMUM', nb.math('ROUND', g.socket('Columns')), 2.0)
    rows = nb.math('MAXIMUM', nb.math('ROUND', g.socket('Rows')), 2.0)
    P = g.socket('Pitch')
    kick_now = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    nb.next_col()
    # ---- the discs' places: a point each, a column at a time
    pts = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nb.mul(cols, rows), 'ROUND'), 'Radius': 0.01}
                  ).outputs[0]
    pc = nb.math('FLOOR', nb.div(nb.index(), rows))
    pts = nb.store(pts, 'mxf_c', pc)
    pts = nb.store(pts, 'mxf_r', nb.sub(nb.index(), nb.mul(nb.math('FLOOR', nb.div(nb.index(), rows)), rows)))
    c = nb.named('mxf_c')
    r = nb.named('mxf_r')
    X = nb.sub(c, nb.mul(nb.sub(cols, 1.0), 0.5))
    Y = nb.sub(r, nb.mul(nb.sub(rows, 1.0), 0.5))
    pts = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Position': nb.xyz(
        nb.mul(X, P), 0.0, nb.madd(Y, P, g.socket('Height')))}).outputs[0]
    d = _len_xy(nb, X, Y)
    ux = nb.div(c, nb.sub(cols, 1.0))
    uy = nb.div(r, nb.sub(rows, 1.0))
    dmax = _len_xy(nb, nb.mul(nb.sub(cols, 1.0), 0.5), nb.mul(nb.sub(rows, 1.0), 0.5))
    # ---- the kicks of the last moments (for Rings), the latest first
    win = nb.mul(nb.add(nb.add(g.socket('RingL'), g.socket('FlipT')), g.socket('Stagger')), fps)
    kp = _hits_near(nb, C, _onset(nb, C, 'kick'), nb.sub(nb.mul(win, -1.0), 2.0), 0.0, name='mxf_k')
    kicks = _slots(nb, kp, _count(nb, kp), FW_KICKS, ('mxf_k',))
    # ---- Count's digit: where it sits (5 x 7 cells, each as many discs square as fit)
    sc = nb.math('MAXIMUM', nb.math('FLOOR', nb.math('MINIMUM', nb.div(cols, 5.5), nb.div(rows, 7.2))), 1.0)
    gc = nb.math('FLOOR', nb.div(nb.sub(c, nb.math('FLOOR', nb.mul(nb.sub(cols, nb.mul(sc, 5.0)), 0.5))), sc))
    gr = nb.sub(6.0, nb.math('FLOOR', nb.div(nb.sub(r, nb.math('FLOOR', nb.mul(nb.sub(rows, nb.mul(sc, 7.0)), 0.5))),
                                             sc)))
    in_glyph = nb.mul(nb.mul(nb.compare('GREATER_THAN', gc, -0.5), nb.compare('LESS_THAN', gc, 4.5)),
                      nb.mul(nb.compare('GREATER_THAN', gr, -0.5), nb.compare('LESS_THAN', gr, 6.5)))
    pow_c = nb.math('POWER', 2.0, nb.sub(4.0, nb.clamp(gc, 0.0, 4.0)))
    gr_c = nb.clamp(gr, 0.0, 6.0)
    stripes = _parity(nb, nb.div(nb.add(c, r), 3.0))
    checks = nb.add(nb.math('FLOOR', nb.mul(c, 0.5)), nb.math('FLOOR', nb.mul(r, 0.5)))
    delay = nb.div(nb.mul(nb.add(c, r), 0.5), nb.math('MAXIMUM', nb.sub(nb.add(cols, rows), 2.0), 1.0))
    spiral0 = nb.madd(nb.madd(nb.math('ARCTAN2', Y, X), 1.0 / TAU, 0.5), g.socket('Arms'),
                      nb.mul(nb.div(d, nb.math('MAXIMUM', dmax, 0.5)), g.socket('Twist')))
    band = nb.mixf(nb.math('POWER', ux, 1.3), g.socket('BandLo'), g.socket('BandHi'))
    digits = [float(v) for dg in FW_DIGITS for v in dg]

    def state(fq):
        """The pattern's state (1: the bright face out) at song frame fq, for every disc."""
        bar = _at_t(nb, C, 'ch_bar', fq)
        beat = _at_t(nb, C, 'ch_beat', fq)
        pat = nb.mixf(nb.compare('GREATER_THAN', g.socket('Pattern'), 0.5), nb.math(
            'FLOORED_MODULO', nb.math('FLOOR', nb.div(bar, nb.math('MAXIMUM', g.socket('PatBars'), 0.01))), 6.0),
            nb.sub(g.socket('Pattern'), 1.0))
        # EQ: each column its band's level at the start of the 16th
        lvl = _level(nb, C, src, _sixteenth(nb, C, fq), band, g)
        s_eq = nb.compare('LESS_THAN', nb.div(nb.add(r, 0.5), rows), lvl)
        # Rings: a ring out from the middle for each kick
        s_ring = None
        for ok, v in kicks:
            age = nb.div(nb.sub(fq, v['mxf_k']), fps)
            on = nb.mul(nb.mul(ok, nb.compare('GREATER_EQUAL', age, 0.0)), nb.mul(
                nb.compare('LESS_THAN', age, g.socket('RingL')),
                nb.compare('LESS_THAN', nb.math('ABSOLUTE', nb.sub(d, nb.mul(age, g.socket('RingV')))),
                           nb.mul(g.socket('RingW'), 0.5))))
            s_ring = on if s_ring is None else nb.math('MAXIMUM', s_ring, on)
        # Count: the beat of the bar in big digits, the board inverted on the downbeat
        q = nb.math('MINIMUM', nb.math('FLOOR', nb.madd(nb.math('FRACT', bar), 4.0, 0.001)), 3.0)
        down = nb.sub(1.0, nb.math('MINIMUM', q, 1.0))
        row_bits = nb.index_switch(nb.float_to_int(nb.madd(q, 7.0, gr_c), 'ROUND'), digits)
        bit = nb.math('FLOORED_MODULO', nb.math('FLOOR', nb.div(row_bits, pow_c)), 2.0)
        s_count = _xor(nb, nb.mul(bit, in_glyph), down)
        # Wipe: the stripes inverted by a wipe across on every beat, from a new side each time
        k = nb.math('FLOOR', beat)
        front = nb.div(nb.math('FRACT', beat), nb.math('MAXIMUM', g.socket('WipeB'), 0.01))
        proj = nb.index_switch(nb.float_to_int(nb.math('FLOORED_MODULO', k, 4.0), 'ROUND'),
                               [ux, uy, nb.sub(1.0, ux), nb.sub(1.0, uy)])
        s_wipe = _xor(nb, _xor(nb, stripes, _parity(nb, k)), nb.compare('GREATER_THAN', front, proj))
        # Checker: inverted every beat, in a ripple from the corner
        s_check = _parity(nb, nb.add(checks, nb.math('FLOOR', nb.sub(beat, delay))))
        # Spiral: a pinwheel stepping half an arm on every beat
        s_spiral = _parity(nb, nb.madd(k, 0.5, spiral0))
        return nb.index_switch(nb.float_to_int(pat, 'ROUND'), [s_eq, s_ring, s_count, s_wipe, s_check, s_spiral])

    stag = nb.mul(nb.mul(g.socket('Stagger'), fps), ux)
    flf = nb.mul(g.socket('FlipT'), fps)
    acc = s0 = None
    for kq in range(FW_SAMPLES):
        nb.next_col()
        st = state(nb.sub(nb.sub(C.frame, stag), nb.mul(flf, (kq + 0.5) / FW_SAMPLES)))
        if s0 is None:
            s0 = st
        acc = st if acc is None else nb.add(acc, st)
    nb.next_col()
    x = nb.div(acc, float(FW_SAMPLES))

    def back(v):
        """Ease-out-back: from 0, past 1 and back onto it (Bounce: how far past)."""
        w = nb.sub(v, 1.0)
        c1 = g.socket('Bounce')
        return nb.add(1.0, nb.add(nb.mul(nb.add(c1, 1.0), nb.mul(nb.mul(w, w), w)), nb.mul(c1, nb.mul(w, w))))
    # (turning over to the bright face: the ease on how far over; back to the dark: the same, from the other end)
    e = nb.mixf(s0, nb.sub(1.0, back(nb.sub(1.0, x))), back(x))
    ang = nb.mul(e, math.pi)
    pts = nb.store(pts, 'mxf_a', ang)
    a_f = nb.named('mxf_a')
    sn = nb.math('SINE', a_f)
    pts = nb.store(pts, 'mx_u', uy)
    pts = nb.store(pts, 'mx_val', s0)
    pts = nb.store(pts, 'mx_age', x)
    pts = nb.store(pts, 'mx_lvl', nb.mul(g.socket('OnGlow'), nb.madd(kick_now, g.socket('Kick'), 1.0)))
    pts = nb.store(pts, 'mx_hit', nb.mul(nb.mul(sn, sn), g.socket('Glint')))
    nb.next_col()
    # ---- the discs, turned over about their horizontal axles
    R = nb.mul(nb.mul(P, g.socket('DiscS')), 0.5)
    disc = _disc(nb, R, nb.mul(P, 0.05))
    inst = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': disc, 'Rotation': nb.node(
        'FunctionNodeEulerToRotation', {'Euler': nb.xyz(a_f, 0.0, 0.0)}).outputs[0]}).outputs[0]
    discs = nb.node('GeometryNodeRealizeInstances', {'Geometry': inst}).outputs[0]
    # ---- the panel behind them (clear of the discs as they turn)
    W = nb.madd(cols, P, 0.3)
    H = nb.madd(rows, P, 0.3)
    panel = _parts(nb, _box(nb, nb.xyz(W, 0.06, H), nb.xyz(0.0, nb.add(R, 0.05), g.socket('Height'))), 3, u=0.0,
                   val=0.0, age=0.0, lvl=0.0, hit=0.0)
    geo = _join(nb, discs, _on(nb, g.socket('Panel'), panel))
    geo = nb.store(nb.store(geo, 'mx_glow', drop), 'mx_kick', kick_now)
    geo = _remove(nb, geo, 'mxf_c', 'mxf_r', 'mxf_a', 'mxf_k')
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    t['mx_version'] = V48_VERSION
    return t


# ------------------------------------------------------------------------------------ MX RippleTank
# (each kind of drop: its hit channel, the slots kept, its amplitude knob, its colour's place (mx_u), falling or not)
RT_DROPS = (('kick', 'kick', 7, 'KickA', 0.0, True), ('snare', 'ch_snare', 5, 'SnareA', 1.0 / 3.0, True),
            ('hats', 'ch_hats', 6, 'HatA', 2.0 / 3.0, False))


def build_ripple_tank():
    """v48: a ripple tank. Each drop at (x, y), landing at song frame f: rings h = -A exp(-((r - c tau) / W)^2)
    exp(-tau / Decay) cos(2 pi (r - c tau) / L) / sqrt(1 + r / L) (tau the seconds since it landed, r the distance) -
    a train of ripples spreading at Speed, dying down. The kicks land in the middle, the snares left or right, the hats
    scattered, each as loud as its hit; kicks and snares fall from Fall Height over Fall Time to land exactly on their
    hits. Two dippers at the back make waves with the bass, a crest every 1 / Waves a Beat beats (their phase the
    beat's when the wave left), so the rings run through their interference. The crests store mx_val, each source's
    share mx_u (kick 0, snare 1/3, hats 2/3, dippers 1), a splash's flash mx_hit."""
    t = new_tree('MX RippleTank')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Tank')
    g.inp('Size X', 'FLOAT', 8.0, 0.5, 100.0, subtype='DISTANCE', key='SX')
    g.inp('Size Y', 'FLOAT', 6.0, 0.5, 100.0, subtype='DISTANCE', key='SY')
    g.inp('Resolution', 'FLOAT', 36.0, 4.0, 200.0, key='Res', description='Points a metre across the water')
    g.inp('Water Level', 'FLOAT', 0.0, -50.0, 50.0, subtype='DISTANCE', key='Level')
    g.inp('Rim', 'BOOL', True, description='The tank\'s rim round the water')
    g.panel('Waves')
    g.inp('Speed', 'FLOAT', 2.4, 0.1, 50.0, description='How fast the rings spread (metres a second)')
    g.inp('Wavelength', 'FLOAT', 0.42, 0.02, 10.0, subtype='DISTANCE', key='Lam')
    g.inp('Packet', 'FLOAT', 0.45, 0.02, 10.0, subtype='DISTANCE', description='How wide a ring\'s train of ripples '
          'is')
    g.inp('Decay', 'FLOAT', 1.1, 0.05, 20.0, description='Seconds a ring takes to die down to a third')
    g.inp('Amplitude', 'FLOAT', 0.045, 0.0, 2.0, subtype='DISTANCE', key='Amp', description='How high a loud drop\'s '
          'ripples are')
    g.inp('Life', 'FLOAT', 2.2, 0.2, 20.0, description='Seconds a drop\'s rings are kept')
    g.panel('Drops')
    g.inp('Kick Drop', 'FLOAT', 1.0, 0.0, 10.0, key='KickA', description='How big the kicks\' drops are (in the '
          'middle)')
    g.inp('Snare Drop', 'FLOAT', 0.75, 0.0, 10.0, key='SnareA', description='How big the snares\' drops are (left or '
          'right)')
    g.inp('Hat Drop', 'FLOAT', 0.15, 0.0, 10.0, key='HatA', description='How big the hats\' drops are (scattered)')
    g.inp('Snare Gap', 'FLOAT', 4.0, 0.0, 50.0, subtype='DISTANCE', key='SnGap', description='How far apart the '
          'snares\' two places are')
    g.inp('Hat Spread', 'FLOAT', 0.8, 0.0, 1.0, subtype='FACTOR', key='HatSp', description='How much of the tank the '
          'hats scatter over')
    g.inp('Fall Time', 'FLOAT', 0.5, 0.0, 3.0, key='FallT', description='Seconds a kick\'s or snare\'s drop falls '
          'before it lands on its hit (0: none)')
    g.inp('Fall Height', 'FLOAT', 3.0, 0.1, 50.0, subtype='DISTANCE', key='FallH')
    g.inp('Drop Size', 'FLOAT', 0.04, 0.001, 1.0, subtype='DISTANCE', key='DropR')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.panel('Dippers')
    g.inp('Dipper Waves', 'FLOAT', 0.08, 0.0, 10.0, key='DipA', description='Two dippers at the back making waves '
          'with the bass (x Amplitude)')
    g.inp('Dipper Gap', 'FLOAT', 3.2, 0.0, 50.0, subtype='DISTANCE', key='DipGap')
    g.inp('Waves a Beat', 'FLOAT', 2.0, 0.25, 16.0, key='DipF', description='Crests a beat the dippers make (on the '
          'beat)')
    g.panel('Light')
    g.inp('Crest Glow', 'FLOAT', 0.5, 0.0, 50.0, key='CrestGlow', description='How bright the crests glow')
    g.inp('Splash Flash', 'FLOAT', 2.0, 0.0, 50.0, key='Splash', description='How bright a drop flashes as it lands')
    g.inp('Drop Light', 'FLOAT', 1.5, 0.0, 50.0, key='DropLight', description='How bright the falling drops are')
    g.inp('Kick', 'FLOAT', 0.3, 0.0, 20.0)
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The tank (Ripple surface: black glossy water, the crests lit in their '
          'source\'s colour)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    fps = nb.math('MAXIMUM', g.socket('FPS'), 1.0)
    seed = g.socket('Seed')
    SX, SY = g.socket('SX'), g.socket('SY')
    amp = g.socket('Amp')
    V = g.socket('Speed')
    lam = nb.math('MAXIMUM', g.socket('Lam'), 0.01)
    pk = nb.math('MAXIMUM', g.socket('Packet'), 0.01)
    dec = nb.math('MAXIMUM', g.socket('Decay'), 0.01)
    life_f = nb.mul(g.socket('Life'), fps)
    fall_f = nb.mul(g.socket('FallT'), fps)
    kick_now = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    nb.next_col()
    # ---- the water
    nx = nb.math('MAXIMUM', nb.math('ROUND', nb.mul(SX, g.socket('Res'))), 2.0)
    ny = nb.math('MAXIMUM', nb.math('ROUND', nb.mul(SY, g.socket('Res'))), 2.0)
    water = nb.node('GeometryNodeMeshGrid', {'Size X': SX, 'Size Y': SY, 'Vertices X': nb.float_to_int(nx, 'ROUND'),
                                             'Vertices Y': nb.float_to_int(ny, 'ROUND')}).outputs['Mesh']
    px, py, _pz = nb.sep(nb.position())
    h = None
    splash = None
    w_src = []                          # (each source's |h| and its place in the colours)
    falling = []
    for kind, ch, n_slots, knob, u_src, falls in RT_DROPS:
        nb.next_col()
        hi = fall_f if falls else 0.0
        hp = _hits_near(nb, C, _onset(nb, C, ch), nb.mul(life_f, -1.0), hi, name='mxr_f')
        fh = nb.named('mxr_f')
        ident = nb.float_to_int(fh, 'ROUND')
        kseed = nb.add(seed, {'kick': 0, 'snare': 10, 'hats': 20}[kind])
        if kind == 'kick':
            dx, dy = 0.0, 0.0
        elif kind == 'snare':
            side = nb.sub(nb.mul(nb.compare('GREATER_THAN', _rand(nb, 0.0, 1.0, ident, kseed), 0.5), 2.0), 1.0)
            dx = nb.mul(side, nb.mul(g.socket('SnGap'), 0.5))
            dy = nb.mul(SY, 0.08)
        else:
            dx = nb.mul(_rand(nb, -0.5, 0.5, ident, kseed), nb.mul(SX, g.socket('HatSp')))
            dy = nb.mul(_rand(nb, -0.5, 0.5, ident, nb.add(kseed, 1)), nb.mul(SY, g.socket('HatSp')))
        lev = nb.clamp(C.chan_at('ch_kick' if kind == 'kick' else ch, fh), 0.35, 1.0)
        hp = nb.store(hp, 'mxr_x', dx)
        hp = nb.store(hp, 'mxr_y', dy)
        hp = nb.store(hp, 'mxr_a', nb.mul(nb.mul(lev, g.socket(knob)), amp))
        if falls:
            falling.append(hp)
        h_src = None
        for ok, v in _slots(nb, hp, _count(nb, hp), n_slots, ('mxr_f', 'mxr_x', 'mxr_y', 'mxr_a')):
            tau = nb.div(nb.sub(C.frame, v['mxr_f']), fps)
            live = nb.mul(ok, nb.compare('GREATER_EQUAL', tau, 0.0))
            rr = _len_xy(nb, nb.sub(px, v['mxr_x']), nb.sub(py, v['mxr_y']))
            uu = nb.sub(rr, nb.mul(V, tau))
            q = nb.div(uu, pk)
            env = nb.div(nb.math('EXPONENT', nb.sub(nb.mul(nb.mul(q, q), -1.0), nb.div(tau, dec))),
                         nb.math('SQRT', nb.add(1.0, nb.div(rr, lam))))
            hj = nb.mul(nb.mul(nb.mul(v['mxr_a'], live), env), nb.mul(nb.math('COSINE', nb.mul(nb.div(uu, lam), TAU)),
                                                                      -1.0))
            h_src = hj if h_src is None else nb.add(h_src, hj)
            rs = nb.div(rr, 0.3)
            sp = nb.mul(nb.mul(live, nb.div(v['mxr_a'], nb.math('MAXIMUM', amp, 1e-5))),
                        nb.math('EXPONENT', nb.sub(nb.mul(tau, -6.0), nb.mul(rs, rs))))
            splash = sp if splash is None else nb.add(splash, sp)
        h = h_src if h is None else nb.add(h, h_src)
        w_src.append((nb.math('ABSOLUTE', h_src), u_src))
    nb.next_col()
    # ---- the dippers: the bass's waves from the back, their crests on the beat
    h_dip = None
    for sx in (-0.5, 0.5):
        rr = _len_xy(nb, nb.sub(px, nb.mul(g.socket('DipGap'), sx)), nb.sub(py, nb.mul(SY, 0.42)))
        fr = nb.sub(C.frame, nb.mul(nb.div(rr, nb.math('MAXIMUM', V, 0.01)), fps))
        a = nb.mul(nb.mul(g.socket('DipA'), amp), nb.clamp(nb.mul(_at_t(nb, C, 'ch_bass', fr), 1.5), 0.0, 1.0))
        hd = nb.div(nb.mul(a, nb.math('SINE', nb.mul(nb.mul(_at_t(nb, C, 'ch_beat', fr), g.socket('DipF')), TAU))),
                    nb.math('SQRT', nb.add(1.0, nb.div(rr, lam))))
        h_dip = hd if h_dip is None else nb.add(h_dip, hd)
    h = nb.add(h, h_dip)
    w_src.append((nb.math('ABSOLUTE', h_dip), 1.0))
    wsum = num = None
    for w, u_s in w_src:
        wsum = w if wsum is None else nb.add(wsum, w)
        if u_s > 0.0:
            num = nb.mul(w, u_s) if num is None else nb.madd(w, u_s, num)
    nb.next_col()
    water = nb.node('GeometryNodeSetPosition', {'Geometry': water, 'Position': nb.xyz(
        px, py, nb.add(g.socket('Level'), h))}).outputs[0]
    water = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': water, 'Shade Smooth': True}).outputs[0]
    water = _parts(nb, water, 0, val=nb.div(h, nb.math('MAXIMUM', amp, 1e-5)),
                   u=nb.div(num, nb.add(wsum, 1e-6)), hit=nb.mul(splash, g.socket('Splash')),
                   lvl=g.socket('CrestGlow'), age=0.0)
    # ---- the falling drops: each kick's and snare's, from Fall Height to the water as it lands
    drops = []
    for hp in falling:
        tau = nb.div(nb.sub(C.frame, nb.named('mxr_f')), fps)
        keep = nb.mul(nb.compare('LESS_THAN', tau, 0.0), nb.compare('GREATER_EQUAL', tau, nb.mul(
            g.socket('FallT'), -1.0)))
        dp = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT'}, inputs={
            'Geometry': hp, 'Selection': nb.compare('LESS_THAN', keep, 0.5)}).outputs[0]
        fq = nb.div(nb.named('mxr_f'), 1.0)
        tq = nb.div(nb.div(nb.sub(C.frame, fq), fps), nb.math('MAXIMUM', g.socket('FallT'), 0.01))
        dp = nb.node('GeometryNodeSetPosition', {'Geometry': dp, 'Position': nb.xyz(
            nb.named('mxr_x'), nb.named('mxr_y'), nb.madd(nb.mul(tq, tq), g.socket('FallH'), g.socket('Level')))}
            ).outputs[0]
        drops.append(dp)
    ball = nb.node('GeometryNodeMeshUVSphere', {'Segments': 16, 'Rings': 8, 'Radius': 1.0}).outputs['Mesh']
    dm = nb.node('GeometryNodeInstanceOnPoints', {'Points': _join(nb, *drops), 'Instance': ball, 'Scale': nb.xyz(
        g.socket('DropR'), g.socket('DropR'), nb.mul(g.socket('DropR'), 1.5))}).outputs[0]
    dm = nb.node('GeometryNodeRealizeInstances', {'Geometry': dm}).outputs[0]
    dm = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': dm, 'Shade Smooth': True}).outputs[0]
    dm = _parts(nb, dm, 2, val=0.0, u=0.0, hit=0.0, lvl=g.socket('DropLight'), age=0.0)
    # ---- the rim
    t_ = 0.08
    rims = []
    for sx, sy, wx, wy in ((0.0, 1.0, 1.0, 0.0), (0.0, -1.0, 1.0, 0.0), (1.0, 0.0, 0.0, 1.0), (-1.0, 0.0, 0.0, 1.0)):
        size = nb.xyz(nb.madd(SX, wx, t_ * 2.0) if wx else t_, nb.madd(SY, wy, t_ * 2.0) if wy else t_, 0.16)
        at = nb.xyz(nb.mul(nb.madd(SX, 0.5, t_ * 0.5), sx), nb.mul(nb.madd(SY, 0.5, t_ * 0.5), sy),
                    nb.sub(g.socket('Level'), 0.05))
        rims.append(_box(nb, size, at))
    rim = _parts(nb, _join(nb, *rims), 1, val=0.0, u=0.0, hit=0.0, lvl=0.0, age=0.0)
    geo = _join(nb, water, dm, _on(nb, g.socket('Rim'), rim))
    geo = nb.store(nb.store(geo, 'mx_glow', drop), 'mx_kick', kick_now)
    geo = _remove(nb, geo, 'mxr_f', 'mxr_x', 'mxr_y', 'mxr_a')
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    t['mx_version'] = V48_VERSION
    return t


# ------------------------------------------------------------------------------------ MX Harmonograph
# (the pendulums' ratios a figure can draw: picked by the figure's hash)
HG_RATIOS = ((1.0, 2.0), (2.0, 3.0), (3.0, 4.0), (1.0, 3.0), (3.0, 5.0), (2.0, 5.0), (4.0, 5.0), (1.0, 1.0))


def build_harmonograph():
    """v48: a harmonograph drawing in light. A figure lasts Bars per Figure; s its beats so far. The pen's place:
    x = (e1 sin(2 pi a w s + p1) + 0.6 e2 sin(2 pi (b + D) w s + p2)) / 1.6, y = (e1 sin(2 pi (a + D) w s + p3) +
    0.6 e2 sin(2 pi b w s + p4)) / 1.6 (w Cycles a Beat, a : b the figure's ratio, D the Detune, e1 = e^(-d s),
    e2 = e^(-1.4 d s): the swing decaying to Decay by the figure's end), a third pendulum swinging it toward you and
    away; with Table Turn the paper turning under the pen. The line from s = 0 to now, each point as bright as the song
    was then (its energy), each beat's first stretch brighter, the line just drawn brightest; beads at the beats, the
    newest flashing; the pen; the last figure fading behind."""
    t = new_tree('MX Harmonograph')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Figure')
    g.inp('Bars per Figure', 'FLOAT', 4.0, 0.25, 64.0, key='FigBars', description='Bars each figure takes to draw (a '
          'new one on the downbeat)')
    g.inp('Cycles a Beat', 'FLOAT', 0.25, 0.01, 4.0, key='W', description='The pendulums\' swings a beat (x the '
          'figure\'s ratio)')
    g.inp('Detune', 'FLOAT', 0.012, 0.0, 0.2, description='How far out of tune the pendulums are: the figure turning '
          'as it decays')
    g.inp('Decay', 'FLOAT', 0.25, 0.01, 1.0, subtype='FACTOR', description='How much of the swing is left at the '
          'figure\'s end')
    g.inp('Size', 'FLOAT', 1.75, 0.01, 50.0, subtype='DISTANCE')
    g.inp('Height', 'FLOAT', 1.7, -50.0, 50.0, subtype='DISTANCE')
    g.inp('Depth', 'FLOAT', 0.3, 0.0, 50.0, subtype='DISTANCE', description='How far a third pendulum swings the '
          'figure toward you and away')
    g.inp('Table Turn', 'FLOAT', 0.0, -8.0, 8.0, key='Turn', description='Turns the paper makes under the pen in a '
          'figure (a rotary harmonograph: spirals)')
    g.inp('Points a Beat', 'INT', 96, 8, 1000, key='PPB')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.panel('Ink')
    g.inp('Line Width', 'FLOAT', 0.013, 0.0005, 1.0, subtype='DISTANCE', key='LineW')
    g.inp('Ink Glow', 'FLOAT', 1.0, 0.0, 50.0, key='InkGlow', description='How bright the line is (x how loud the '
          'song was as it was drawn)')
    g.inp('Beat Ink', 'FLOAT', 1.6, 0.0, 50.0, key='BeatInk', description='Each beat\'s first stretch of line '
          'brighter: the beats marked along it')
    g.inp('Fresh Ink', 'FLOAT', 2.0, 0.0, 50.0, key='Fresh', description='How bright the line just drawn is')
    g.inp('Fresh Beats', 'FLOAT', 0.75, 0.01, 16.0, key='FreshB', description='Beats the fresh line takes to dim')
    g.inp('Ghost', 'FLOAT', 0.45, 0.0, 10.0, description='The last figure, fading behind the new one')
    g.inp('Ghost Bars', 'FLOAT', 1.0, 0.05, 16.0, key='GhostB', description='Bars the last figure takes to fade')
    g.inp('Beads', 'BOOL', True, description='A bead on the line at every beat')
    g.inp('Bead Size', 'FLOAT', 0.028, 0.0, 1.0, subtype='DISTANCE', key='BeadR')
    g.inp('Bead Flash', 'FLOAT', 3.0, 0.0, 50.0, key='BeadFlash', description='How bright the newest bead flashes')
    g.inp('Pen Size', 'FLOAT', 0.045, 0.0, 1.0, subtype='DISTANCE', key='PenR')
    g.inp('Pen Glow', 'FLOAT', 5.0, 0.0, 100.0, key='PenGlow')
    g.panel('On the Beat')
    g.inp('Beat Draw', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='BeatDraw', description='v49: 1 - each beat\'s '
          'stretch of the figure shot out at once from the beat, settling (the pen still between beats); 0: drawn '
          'evenly')
    g.inp('Draw Ease', 'FLOAT', 0.35, 0.02, 1.0, subtype='FACTOR', key='DrawEase', description='v49: the share of a '
          'beat its stretch takes to draw with Beat Draw')
    g.inp('Reset Flash', 'FLOAT', 0.0, 0.0, 50.0, key='ResetFlash', description='v49: the last figure flashing as the '
          'new one starts on the downbeat, gone within the beat')
    g.inp('Ghost Grow', 'FLOAT', 0.0, 0.0, 4.0, key='GhostGrow', description='v49: the last figure swelling out as it '
          'fades (0.5: half as big again)')
    g.panel('Light')
    g.inp('Kick', 'FLOAT', 0.5, 0.0, 20.0, description='The pen and the newest bead swelling on the kick')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The light (Pen Light surface: the line in a gradient along the figure, '
          'the last one dim)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    seed = g.socket('Seed')
    kick_now = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    bar = _smooth(nb, C, 'ch_bar')
    FB = nb.math('MAXIMUM', g.socket('FigBars'), 0.01)
    L = nb.mul(FB, 4.0)                                           # (beats a figure, in 4/4)
    fig = nb.math('FLOOR', nb.div(bar, FB))
    s_real = nb.mul(nb.sub(bar, nb.mul(fig, FB)), 4.0)
    # (v49: with Beat Draw the figure drawn a beat's stretch at a time, each shot out from its beat and settling)
    s_beat = nb.add(nb.math('FLOOR', s_real), _snap(nb, nb.div(nb.math('FRACT', s_real), nb.math(
        'MAXIMUM', g.socket('DrawEase'), 0.01)), 1.0))
    s_now = nb.mixf(g.socket('BeatDraw'), s_real, s_beat)
    fpb = nb.div(1.0, _rate(nb, C, C.frame))                      # (frames a beat now)
    ppb = nb.math('MAXIMUM', g.socket('PPB'), 1.0)
    w = nb.mul(g.socket('W'), TAU)
    dt = g.socket('Detune')
    d1 = nb.div(nb.mul(nb.math('LOGARITHM', nb.math('MAXIMUM', g.socket('Decay'), 0.001), math.e), -1.0), L)

    def params(f):
        ident = nb.float_to_int(f, 'ROUND')
        ri = nb.float_to_int(nb.math('MINIMUM', nb.math('FLOOR', nb.mul(_rand(nb, 0.0, 1.0, ident, nb.add(seed, 1)),
                                                                        8.0)), 7.0), 'FLOOR')
        a = nb.index_switch(ri, [p[0] for p in HG_RATIOS])
        b = nb.index_switch(ri, [p[1] for p in HG_RATIOS])
        ps = [_rand(nb, 0.0, TAU, ident, nb.add(seed, 2 + j)) for j in range(5)]
        # (y a quarter swing behind x, give or take half a radian: round figures, never collapsing to a line)
        ps[2] = nb.add(ps[0], _rand(nb, HALF_PI - 0.5, HALF_PI + 0.5, ident, nb.add(seed, 9)))
        ps[3] = nb.add(ps[1], _rand(nb, HALF_PI - 0.5, HALF_PI + 0.5, ident, nb.add(seed, 10)))
        return a, b, ps

    def pen(s, prm, s_ref):
        """The pen at s beats into a figure (prm its ratio and phases), the paper turned as at s_ref."""
        a, b, ps = prm
        e1 = nb.math('EXPONENT', nb.mul(nb.mul(d1, s), -1.0))
        e2 = nb.math('EXPONENT', nb.mul(nb.mul(d1, s), -1.4))
        ws = nb.mul(w, s)
        x = nb.div(nb.add(nb.mul(e1, nb.math('SINE', nb.madd(ws, a, ps[0]))),
                          nb.mul(nb.mul(e2, 0.6), nb.math('SINE', nb.madd(ws, nb.add(b, dt), ps[1])))), 1.6)
        y = nb.div(nb.add(nb.mul(e1, nb.math('SINE', nb.madd(ws, nb.add(a, dt), ps[2]))),
                          nb.mul(nb.mul(e2, 0.6), nb.math('SINE', nb.madd(ws, b, ps[3])))), 1.6)
        z = nb.mul(e1, nb.math('SINE', nb.madd(ws, nb.mul(nb.add(a, b), 0.5), ps[4])))
        th = nb.div(nb.mul(nb.mul(g.socket('Turn'), TAU), nb.sub(s_ref, s)), L)
        ct, st = nb.math('COSINE', th), nb.math('SINE', th)
        xr = nb.sub(nb.mul(x, ct), nb.mul(y, st))
        yr = nb.add(nb.mul(x, st), nb.mul(y, ct))
        return nb.xyz(nb.mul(xr, g.socket('Size')), nb.mul(z, g.socket('Depth')),
                      nb.madd(yr, g.socket('Size'), g.socket('Height')))
    prm = params(fig)
    nb.next_col()
    # ---- the line: from the figure's start to now
    n_line = nb.add(nb.math('FLOOR', nb.mul(s_now, ppb)), 2.0)
    lp = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(n_line, 'ROUND'), 'Radius': 0.01}).outputs[0]
    lp = nb.store(lp, 'mxh_s', nb.math('MINIMUM', nb.div(nb.index(), ppb), s_now))
    s = nb.named('mxh_s')
    lp = nb.node('GeometryNodeSetPosition', {'Geometry': lp, 'Position': pen(s, prm, s_now)}).outputs[0]
    ago = nb.sub(s_now, s)
    en = nb.clamp(nb.mul(_at_t(nb, C, 'ch_energy', nb.sub(C.frame, nb.mul(ago, fpb))), 1.6), 0.0, 1.0)
    lvl = nb.add(nb.add(nb.mul(g.socket('InkGlow'), nb.madd(en, 0.9, 0.3)),
                        nb.mul(nb.mul(g.socket('BeatInk'), nb.math('EXPONENT', nb.mul(nb.math('FRACT', s), -5.0))),
                               nb.add(en, 0.5))),
                 nb.mul(g.socket('Fresh'), nb.math('EXPONENT', nb.div(nb.mul(ago, -1.0),
                                                                      nb.math('MAXIMUM', g.socket('FreshB'), 0.01)))))
    lp = _parts(nb, lp, 0, lvl=lvl, u=nb.div(s, L), age=nb.div(ago, L), val=en, hit=0.0)
    line = nb.node('GeometryNodePointsToCurves', {'Points': lp}).outputs[0]
    line = _tube(nb, line, g.socket('LineW'), res=6)
    nb.next_col()
    # ---- the last figure, fading
    gfade = nb.mul(g.socket('Ghost'), nb.math('EXPONENT', nb.div(nb.mul(s_now, -0.75), nb.math(
        'MAXIMUM', g.socket('GhostB'), 0.01))))
    # (v49: the reset flash, from the downbeat itself - s_real)
    rflash = nb.mul(g.socket('ResetFlash'), nb.math('EXPONENT', nb.mul(s_real, -5.0)))
    gfade = nb.add(gfade, rflash)
    gpb = ppb
    gp = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nb.add(nb.math('FLOOR', nb.mul(L, gpb)), 2.0),
                                                                  'ROUND'), 'Radius': 0.01}).outputs[0]
    gp = nb.store(gp, 'mxh_s', nb.math('MINIMUM', nb.div(nb.index(), gpb), L))
    sg = nb.named('mxh_s')
    gp = nb.node('GeometryNodeSetPosition', {'Geometry': gp, 'Position': pen(sg, params(nb.sub(fig, 1.0)), L)}
                 ).outputs[0]
    gp = _parts(nb, gp, 1, lvl=nb.mul(gfade, nb.madd(nb.math('EXPONENT', nb.mul(nb.math('FRACT', sg), -5.0)), 0.5,
                                                     0.6)), u=nb.div(sg, L), age=1.0, val=0.0, hit=0.0)
    ghost = _tube(nb, nb.node('GeometryNodePointsToCurves', {'Points': gp}).outputs[0], nb.mul(g.socket('LineW'), 0.8),
                  res=5)
    # (v49: swelling out from the figure's middle as it fades - switched, so with Ghost Grow 0 it is round 20's)
    gs = nb.madd(g.socket('GhostGrow'), nb.sub(1.0, nb.math('EXPONENT', nb.mul(s_real, -2.0))), 1.0)
    gc = nb.xyz(0.0, 0.0, g.socket('Height'))
    grown = nb.node('GeometryNodeSetPosition', {'Geometry': ghost, 'Position': nb.vmath('ADD', gc, nb.vmath(
        'SCALE', nb.vmath('SUBTRACT', nb.position(), gc), scale=gs))}).outputs[0]
    ghost = nb.switch('GEOMETRY', nb.compare('GREATER_THAN', g.socket('GhostGrow'), 0.0), ghost, grown)
    ghost = _on(nb, nb.compare('GREATER_THAN', gfade, 0.004), ghost)
    nb.next_col()
    # ---- the beads, one at every beat so far; the pen
    bp = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nb.add(nb.math('FLOOR', s_now), 1.0), 'ROUND'),
                                        'Radius': 0.01}).outputs[0]
    bp = nb.store(bp, 'mxh_s', nb.index())
    sb = nb.named('mxh_s')
    bp = nb.node('GeometryNodeSetPosition', {'Geometry': bp, 'Position': pen(sb, prm, s_now)}).outputs[0]
    bflash = nb.math('EXPONENT', nb.mul(nb.sub(s_now, sb), -3.0))
    bp = _parts(nb, bp, 2, lvl=nb.madd(nb.mul(g.socket('BeadFlash'), bflash), nb.madd(kick_now, g.socket('Kick'), 1.0),
                                       0.4), u=nb.div(sb, L), age=0.0, val=0.0, hit=bflash)
    bead = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': 2}).outputs['Mesh']
    beads = nb.node('GeometryNodeInstanceOnPoints', {'Points': bp, 'Instance': bead, 'Scale': nb.mul(
        g.socket('BeadR'), nb.madd(bflash, 0.6, 1.0))}).outputs[0]
    beads = _on(nb, g.socket('Beads'), nb.node('GeometryNodeRealizeInstances', {'Geometry': beads}).outputs[0])
    tip = nb.node('GeometryNodePoints', {'Count': 1, 'Radius': 0.01, 'Position': pen(s_now, prm, s_now)}).outputs[0]
    tip = _parts(nb, tip, 3, lvl=nb.mul(g.socket('PenGlow'), nb.madd(kick_now, g.socket('Kick'), 1.0)),
                 u=nb.div(s_now, L), age=0.0, val=0.0, hit=0.0)
    pen_m = nb.node('GeometryNodeInstanceOnPoints', {'Points': tip, 'Instance': bead, 'Scale': g.socket('PenR')}
                    ).outputs[0]
    pen_m = nb.node('GeometryNodeRealizeInstances', {'Geometry': pen_m}).outputs[0]
    geo = _join(nb, line, ghost, beads, pen_m)
    geo = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': geo, 'Shade Smooth': True}).outputs[0]
    geo = nb.store(nb.store(geo, 'mx_glow', drop), 'mx_kick', kick_now)
    geo = _remove(nb, geo, 'mxh_s')
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    t['mx_version'] = V48_CHANGED['MX Harmonograph']
    return t


# ------------------------------------------------------------------------------------ MX IrisWall
def build_iris_wall():
    """v48: a wall of camera irises. Iris i (Columns x Rows, the lows at the bottom left) is as open as its band's
    level at the start of the 16th note, snapping there from the last 16th's over Ease of it; its Blades, each a plate
    whose curved edge lies Open x Size from the middle at its angle, tilted back so they shingle round, turn by Twist
    as it closes and step round Beat Turn of a blade on every beat; every iris snaps shut by Blink on the bar's
    downbeat, opening through it. The plates are held to the iris (pushed onto a circle just past its hole, out of
    sight behind the faceplate). Behind each a light by its band (mx_part 2; v50: Back Light off takes them away),
    round each a ring flashing on the beat (3); the blades 0, the faceplate 1."""
    t = new_tree('MX IrisWall')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum that opens the irises (the lows at the bottom '
          'left)')
    g.inp('Low Band', 'FLOAT', 1.0, 0.0, 511.0, key='BandLo')
    g.inp('High Band', 'FLOAT', 40.0, 0.0, 511.0, key='BandHi')
    g.inp('Curve', 'FLOAT', 1.6, 0.2, 6.0)
    g.inp('Gain', 'FLOAT', 0.95, 0.0, 20.0)
    g.panel('Wall')
    g.inp('Columns', 'INT', 5, 1, 32)
    g.inp('Rows', 'INT', 3, 1, 32)
    g.inp('Iris Size', 'FLOAT', 0.6, 0.01, 20.0, subtype='DISTANCE', key='IrisR', description='An iris\'s radius')
    g.inp('Spacing', 'FLOAT', 1.5, 0.02, 50.0, subtype='DISTANCE', description='From one iris to the next')
    g.inp('Height', 'FLOAT', 1.9, -50.0, 50.0, subtype='DISTANCE', description='The wall\'s middle')
    g.inp('Blades', 'INT', 9, 3, 24)
    g.inp('Blade Curve', 'FLOAT', 0.35, 0.0, 2.0, key='Bend', description='How curved the blades\' edges are (a '
          'rounder opening)')
    g.inp('Faceplate', 'BOOL', True, key='Plate', description='The plate the irises sit in')
    g.panel('Aperture')
    g.inp('Closed', 'FLOAT', 0.08, 0.0, 1.0, subtype='FACTOR', description='How far open an iris is in silence (a '
          'share of its size)')
    g.inp('Open', 'FLOAT', 0.88, 0.0, 1.0, subtype='FACTOR', description='How far open at its band\'s loudest')
    g.inp('Snap', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', description='1: each iris snaps to its band on every 16th '
          'note, at full speed from it and settling; 0: easing in and out')
    g.inp('Ease', 'FLOAT', 0.6, 0.05, 1.0, subtype='FACTOR', description='The share of a 16th note a change takes')
    g.inp('Twist', 'FLOAT', 0.8, -6.0, 6.0, subtype='ANGLE', description='How far the blades turn as an iris closes')
    g.inp('Beat Turn', 'FLOAT', 0.5, -4.0, 4.0, key='BeatTurn', description='How far the blades step round on every '
          'beat (a share of a blade)')
    g.inp('Blink', 'FLOAT', 0.7, 0.0, 1.0, subtype='FACTOR', description='How far every iris snaps shut on the bar\'s '
          'downbeat, opening again through it')
    g.inp('Blink Decay', 'FLOAT', 5.0, 0.1, 40.0, key='BlinkD')
    g.panel('Light')
    g.inp('Light Glow', 'FLOAT', 1.4, 0.0, 50.0, key='LightGlow', description='The light behind each iris (x its '
          'band)')
    g.inp('Back Light', 'BOOL', True, key='BackL', description='v50: the light behind each iris; off, the irises '
          'open onto whatever is behind the wall')
    g.inp('Ring Flash', 'FLOAT', 1.5, 0.0, 50.0, key='RingFlash', description='The ring round each iris flashing on '
          'the beat (the downbeat brighter)')
    g.inp('Flash Decay', 'FLOAT', 5.0, 0.0, 40.0, key='FlashDecay')
    g.inp('Kick', 'FLOAT', 0.4, 0.0, 20.0, description='The lights swelling on the kick')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Lens')
    g.inp('Lens Detail', 'BOOL', False, key='Lens', description='v49: each iris a camera lens - curved, bevelled metal '
          'blades sweeping round to the barrel; a bore, an aperture ring whose f-stop marks turn past an index dot as '
          'the iris opens, a knurled grip ring, screws; glass in front; the light behind with the inner elements\' '
          'rings in it')
    g.inp('Glass', 'BOOL', True, description='v49: the front glass (with Lens Detail)')
    g.inp('Blade Sweep', 'FLOAT', 0.35, -2.0, 2.0, key='Sweep', description='v49: how far the blades\' outer parts '
          'sweep round (the curved seams between them)')
    g.inp('Knurls', 'INT', 72, 0, 512, description='v49: ridges round each grip ring')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The wall (Iris surface: dark blades and faceplate, the lights behind '
          'in their band\'s colour; v49 the barrel, the glass, the marks)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    cols = nb.math('MAXIMUM', nb.math('ROUND', g.socket('Columns')), 1.0)
    rows = nb.math('MAXIMUM', nb.math('ROUND', g.socket('Rows')), 1.0)
    n_ir = nb.mul(cols, rows)
    nbl = nb.math('MAXIMUM', nb.math('ROUND', g.socket('Blades')), 3.0)
    R = g.socket('IrisR')
    Sp = g.socket('Spacing')
    kick_now = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    bt = _beat_clock(nb, C, _smooth(nb, C, 'ch_bar'), 0.3)
    beat = _smooth(nb, C, 'ch_beat')
    f16 = _sixteenth(nb, C, C.frame)
    f16p = _sixteenth(nb, C, C.frame, back=1.0)
    e16 = _snap(nb, nb.div(nb.math('FRACT', nb.mul(beat, 4.0)), nb.math('MAXIMUM', g.socket('Ease'), 0.01)),
                g.socket('Snap'))
    blink = nb.mul(nb.mul(g.socket('Blink'), bt['down']), nb.math('EXPONENT', nb.mul(bt['phase'], nb.mul(
        g.socket('BlinkD'), -1.0))))
    step = nb.mul(nb.add(bt['count'], _snap(nb, nb.div(bt['phase'], 0.3), 1.0)), nb.div(nb.mul(
        g.socket('BeatTurn'), TAU), nbl))
    ring_fl = nb.mul(nb.mul(g.socket('RingFlash'), nb.math('EXPONENT', nb.mul(bt['phase'], nb.mul(
        g.socket('FlashDecay'), -1.0)))), nb.madd(bt['down'], 0.8, 1.0))
    nb.next_col()

    def iris_of(i):
        """Iris i's centre, its band's place (0 - 1) and its level now (snapped to the 16ths)."""
        row = nb.math('FLOOR', nb.div(i, cols))
        col = nb.sub(i, nb.mul(row, cols))
        o = nb.xyz(nb.mul(nb.sub(col, nb.mul(nb.sub(cols, 1.0), 0.5)), Sp), 0.0,
                   nb.madd(nb.sub(row, nb.mul(nb.sub(rows, 1.0), 0.5)), Sp, g.socket('Height')))
        ui = nb.div(i, nb.math('MAXIMUM', nb.sub(n_ir, 1.0), 1.0))
        band = nb.mixf(nb.math('POWER', ui, 1.2), g.socket('BandLo'), g.socket('BandHi'))
        lv = nb.mixf(e16, _level(nb, C, src, f16p, band, g), _level(nb, C, src, f16, band, g))
        return o, ui, lv
    # ---- the blades: a point each (iris by iris)
    bpts = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nb.mul(n_ir, nbl), 'ROUND'), 'Radius': 0.01}
                   ).outputs[0]
    bi = nb.math('FLOOR', nb.div(nb.index(), nbl))
    bpts = nb.store(bpts, 'mxi_i', bi)
    bpts = nb.store(bpts, 'mxi_k', nb.sub(nb.index(), nb.mul(bi, nbl)))
    o, ui, lv = iris_of(nb.named('mxi_i'))
    opn = nb.mul(nb.mixf(lv, g.socket('Closed'), g.socket('Open')), nb.sub(1.0, blink))
    phi = nb.add(nb.madd(nb.named('mxi_k'), nb.div(TAU, nbl), nb.mul(g.socket('Twist'), nb.sub(1.0, opn))), step)
    a = nb.mul(R, opn)
    nk = nb.xyz(nb.math('COSINE', phi), 0.0, nb.math('SINE', phi))
    bpts = nb.node('GeometryNodeSetPosition', {'Geometry': bpts, 'Position': nb.vmath('ADD', o, nb.vmath(
        'SCALE', nk, scale=a))}).outputs[0]
    bpts = nb.store(bpts, 'mxi_o', o, data_type='FLOAT_VECTOR')
    bpts = nb.store(bpts, 'mxi_p', phi)
    bpts = _parts(nb, bpts, 0, u=ui, lvl=lv, val=opn, hit=0.0, age=0.0)
    # (a blade: a plate 4.4 R along its edge, 2.6 R out from it, the edge bowed out toward its ends; tilted back)
    U, Vd, tilt = 2.2, 2.6, 0.06
    plate = nb.node('GeometryNodeMeshGrid', {'Size X': nb.mul(R, 2.0 * U), 'Size Y': nb.mul(R, Vd), 'Vertices X': 25,
                                             'Vertices Y': 9}).outputs['Mesh']
    gx, gy, _gz = nb.sep(nb.position())
    plate = nb.node('GeometryNodeSetPosition', {'Geometry': plate, 'Position': nb.xyz(
        gx, 0.0, nb.add(nb.madd(R, Vd * 0.5, gy), nb.div(nb.mul(nb.mul(gx, gx), g.socket('Bend')), R)))}).outputs[0]
    rot = nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(-tilt, nb.sub(HALF_PI, nb.named('mxi_p')), 0.0)}
                  ).outputs[0]
    blades = nb.node('GeometryNodeInstanceOnPoints', {'Points': bpts, 'Instance': plate, 'Rotation': rot}).outputs[0]
    blades = nb.node('GeometryNodeRealizeInstances', {'Geometry': blades}).outputs[0]
    # (held to the iris: pushed onto a circle 1.12 R round its centre, in the wall's plane)
    rel = nb.vmath('SUBTRACT', nb.position(), nb.named('mxi_o', 'FLOAT_VECTOR'))
    rx, ry, rz = nb.sep(rel)
    rl = _len_xy(nb, rx, rz)
    k_ = nb.math('MINIMUM', nb.div(nb.mul(R, 1.12), nb.math('MAXIMUM', rl, 1e-5)), 1.0)
    blades = nb.node('GeometryNodeSetPosition', {'Geometry': blades, 'Position': nb.vmath('ADD', nb.named(
        'mxi_o', 'FLOAT_VECTOR'), nb.xyz(nb.mul(rx, k_), ry, nb.mul(rz, k_)))}).outputs[0]
    nb.next_col()
    # ---- v49, Lens Detail: the blades curved and thick - the plate swept round as it goes out (Blade Sweep), given
    # 0.016 R of thickness behind; held to the iris the same way
    plate2 = nb.node('GeometryNodeMeshGrid', {'Size X': nb.mul(R, 2.0 * U), 'Size Y': nb.mul(R, Vd), 'Vertices X': 25,
                                              'Vertices Y': 9}).outputs['Mesh']
    gx2, gy2, _gz2 = nb.sep(nb.position())
    yout = nb.madd(R, Vd * 0.5, gy2)
    # (where on the blade a point is, for its shading: across it -1 .. 1, out from its edge 0 .. 1)
    plate2 = nb.store(plate2, 'mxi_bu', nb.div(gx2, nb.mul(R, U)))
    plate2 = nb.store(plate2, 'mxi_bv', nb.div(yout, nb.mul(R, Vd)))
    plate2 = nb.node('GeometryNodeSetPosition', {'Geometry': plate2, 'Position': nb.xyz(
        nb.add(gx2, nb.div(nb.mul(nb.mul(yout, yout), g.socket('Sweep')), R)), 0.0,
        nb.add(yout, nb.div(nb.mul(nb.mul(gx2, gx2), g.socket('Bend')), R)))}).outputs[0]
    plate2 = nb.node('GeometryNodeExtrudeMesh', props={'mode': 'FACES'}, inputs={
        'Mesh': plate2, 'Offset': nb.xyz(0.0, 1.0, 0.0), 'Offset Scale': nb.mul(R, 0.016), 'Individual': False}
        ).outputs['Mesh']
    blades2 = nb.node('GeometryNodeInstanceOnPoints', {'Points': bpts, 'Instance': plate2, 'Rotation': rot}).outputs[0]
    blades2 = nb.node('GeometryNodeRealizeInstances', {'Geometry': blades2}).outputs[0]
    rel2 = nb.vmath('SUBTRACT', nb.position(), nb.named('mxi_o', 'FLOAT_VECTOR'))
    rx2, ry2, rz2 = nb.sep(rel2)
    k2 = nb.math('MINIMUM', nb.div(nb.mul(R, 1.12), nb.math('MAXIMUM', _len_xy(nb, rx2, rz2), 1e-5)), 1.0)
    blades2 = nb.node('GeometryNodeSetPosition', {'Geometry': blades2, 'Position': nb.vmath('ADD', nb.named(
        'mxi_o', 'FLOAT_VECTOR'), nb.xyz(nb.mul(rx2, k2), ry2, nb.mul(rz2, k2)))}).outputs[0]
    blades2 = nb.store(nb.store(nb.store(blades2, 'mx_lens', 1.0), 'mx_age', nb.named('mxi_bv')), 'mx_hit', nb.math(
        'ABSOLUTE', nb.named('mxi_bu')))
    blades = nb.switch('GEOMETRY', g.socket('Lens'), blades, blades2)
    nb.next_col()
    # ---- the lights behind, the rings round: a point an iris
    ip = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(n_ir, 'ROUND'), 'Radius': 0.01}).outputs[0]
    ip = nb.store(ip, 'mxi_i', nb.index())
    o2, ui2, lv2 = iris_of(nb.named('mxi_i'))
    back_y = nb.mul(R, Vd * math.sin(tilt) + 0.12)
    ip = nb.node('GeometryNodeSetPosition', {'Geometry': ip, 'Position': o2}).outputs[0]
    ip = nb.store(ip, 'mxi_l', lv2)
    disc = nb.node('GeometryNodeMeshCircle', props={'fill_type': 'TRIANGLE_FAN'}, inputs={
        'Vertices': 48, 'Radius': nb.mul(R, 1.1)}).outputs[0]
    disc = _xform(nb, disc, translate=nb.xyz(0.0, back_y, 0.0), rot=_euler(nb, HALF_PI, 0.0, 0.0))
    lp = _parts(nb, ip, 2, u=ui2, lvl=nb.mul(nb.mul(nb.named('mxi_l'), g.socket('LightGlow')),
                                              nb.madd(kick_now, g.socket('Kick'), 1.0)),
                val=0.0, hit=nb.mul(kick_now, g.socket('Kick')), age=0.0)
    lights = nb.node('GeometryNodeRealizeInstances', {'Geometry': nb.node('GeometryNodeInstanceOnPoints', {
        'Points': lp, 'Instance': disc}).outputs[0]}).outputs[0]
    ring_c = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 64, 'Radius': nb.mul(R, 1.07)}).outputs['Curve']
    ring = _tube(nb, ring_c, nb.mul(R, 0.022), res=6)
    ring = _xform(nb, ring, translate=nb.xyz(0.0, -0.065, 0.0), rot=_euler(nb, HALF_PI, 0.0, 0.0))
    rp = _parts(nb, ip, 3, u=ui2, lvl=nb.mul(nb.named('mxi_l'), 0.3), val=0.0, hit=ring_fl, age=0.0)
    rings = nb.node('GeometryNodeRealizeInstances', {'Geometry': nb.node('GeometryNodeInstanceOnPoints', {
        'Points': rp, 'Instance': ring}).outputs[0]}).outputs[0]
    nb.next_col()
    # ---- v49, Lens Detail: the lens round each iris (built at the origin in the wall's plane, the front toward -y,
    # instanced on the iris points): the light with the inner elements' rings in it (mx_val its radius, mx_lens 1);
    # the flash ring at the bore's lip; the bore, the aperture ring and the knurled grip ring (part 4); the glass (5);
    # the f-stop marks turning with the opening past an index dot, the screws (6)
    disc2 = nb.node('GeometryNodeMeshCircle', props={'fill_type': 'TRIANGLE_FAN'}, inputs={
        'Vertices': 64, 'Radius': nb.mul(R, 1.1)}).outputs[0]
    dpx, dpy, _dpz = nb.sep(nb.position())
    disc2 = nb.store(disc2, 'mxi_r', nb.div(_len_xy(nb, dpx, dpy), nb.mul(R, 1.1)))
    disc2 = _xform(nb, disc2, translate=nb.xyz(0.0, back_y, 0.0), rot=_euler(nb, HALF_PI, 0.0, 0.0))
    lights2 = nb.node('GeometryNodeRealizeInstances', {'Geometry': nb.node('GeometryNodeInstanceOnPoints', {
        'Points': lp, 'Instance': disc2}).outputs[0]}).outputs[0]
    lights2 = nb.store(nb.store(lights2, 'mx_val', nb.named('mxi_r')), 'mx_lens', 1.0)
    lights = nb.switch('GEOMETRY', g.socket('Lens'), lights, lights2)
    y_front = -0.17                     # (the aperture ring's face; the bore from the faceplate to it)

    def washer(r_in, r_out, y0, y1, res=96):
        """A flat ring from r_in to r_out (x R), its face at y0, its back at y1 (y0 < y1: toward you)."""
        c = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': res, 'Radius': nb.mul(R, 0.5 * (r_in + r_out))}
                    ).outputs['Curve']
        c = nb.node('GeometryNodeSetCurveNormal', {'Curve': c, 'Mode': 'Z Up'}).outputs[0]
        pr = nb.node('GeometryNodeCurvePrimitiveQuadrilateral', props={'mode': 'RECTANGLE'}, inputs={
            'Width': y1 - y0, 'Height': nb.mul(R, r_out - r_in)}).outputs['Curve']
        m = nb.node('GeometryNodeCurveToMesh', {'Curve': c, 'Profile Curve': pr, 'Fill Caps': False}).outputs[0]
        return _xform(nb, m, translate=nb.xyz(0.0, 0.5 * (y0 + y1), 0.0), rot=_euler(nb, HALF_PI, 0.0, 0.0))
    bore = nb.node('GeometryNodeMeshCylinder', props={'fill_type': 'NONE'}, inputs={
        'Vertices': 96, 'Radius': R, 'Depth': -0.012 - y_front}).outputs['Mesh']
    bore = nb.node('GeometryNodeFlipFaces', {'Mesh': bore}).outputs[0]
    bore = _xform(nb, bore, translate=nb.xyz(0.0, 0.5 * (-0.012 + y_front), 0.0), rot=_euler(nb, HALF_PI, 0.0, 0.0))
    apr = washer(1.0, 1.3, y_front, y_front + 0.05)
    grip = washer(1.3, 1.48, y_front + 0.02, -0.062, res=nb.float_to_int(nb.math('MAXIMUM', nb.mul(
        g.socket('Knurls'), 4.0), 96.0), 'ROUND'))
    # (the knurls: the grip ring's outer wall pushed out in ridges round it)
    qx, qy, qz = nb.sep(nb.position())
    qr = _len_xy(nb, qx, qz)
    outer = nb.compare('GREATER_THAN', qr, nb.mul(R, 1.47))
    ridge = nb.math('POWER', nb.math('MAXIMUM', nb.math('COSINE', nb.mul(nb.math('ARCTAN2', qz, qx), nb.math(
        'ROUND', g.socket('Knurls')))), 0.0), 3.0)
    kk = nb.add(1.0, nb.mul(nb.mul(nb.mul(ridge, outer), nb.compare('GREATER_THAN', g.socket('Knurls'), 0.5)),
                            0.022))
    grip = nb.node('GeometryNodeSetPosition', {'Geometry': grip, 'Position': nb.xyz(nb.mul(qx, kk), qy, nb.mul(qz, kk))}
                   ).outputs[0]
    screws = []
    for ang in (math.radians(210.0), math.radians(330.0)):
        sc_ = nb.node('GeometryNodeMeshCylinder', {'Vertices': 16, 'Radius': nb.mul(R, 0.035), 'Depth': 0.012}
                      ).outputs['Mesh']
        screws.append(_xform(nb, sc_, translate=nb.xyz(nb.mul(R, 1.39 * math.cos(ang)), y_front + 0.016,
                                                       nb.mul(R, 1.39 * math.sin(ang))),
                             rot=_euler(nb, HALF_PI, 0.0, 0.0)))
    metal = _parts(nb, _join(nb, bore, apr, grip, *screws), 4, u=ui2, lvl=0.0, val=0.0, hit=0.0, age=0.0)
    lens_m = nb.node('GeometryNodeRealizeInstances', {'Geometry': nb.node('GeometryNodeInstanceOnPoints', {
        'Points': ip, 'Instance': metal}).outputs[0]}).outputs[0]
    # (the glass: its reflections - a bright crescent at the top left and the coating's violet crescent low right,
    # just in front of the blades; mx_val 0 the reflection, 1 the coating)
    crescents = []
    for a_0, sweep, r_c, wid, val in ((math.radians(106.0), math.radians(66.0), 0.83, 0.1, 0.0),
                                      (math.radians(282.0), math.radians(46.0), 0.8, 0.06, 1.0)):
        arc = nb.node('GeometryNodeCurveArc', props={'mode': 'RADIUS'}, inputs={
            'Resolution': 32, 'Radius': nb.mul(R, r_c), 'Start Angle': a_0, 'Sweep Angle': sweep}).outputs['Curve']
        arc = nb.node('GeometryNodeSetCurveNormal', {'Curve': arc, 'Mode': 'Z Up'}).outputs[0]
        pr_ = nb.node('GeometryNodeCurvePrimitiveQuadrilateral', props={'mode': 'RECTANGLE'}, inputs={
            'Width': 0.002, 'Height': nb.mul(R, wid)}).outputs['Curve']
        # (thinner toward its ends)
        arc = nb.node('GeometryNodeSetCurveRadius', {'Curve': arc, 'Radius': nb.math('SINE', nb.mul(nb.node(
            'GeometryNodeSplineParameter').outputs['Factor'], math.pi))}).outputs[0]
        cm = nb.node('GeometryNodeCurveToMesh', {'Curve': arc, 'Profile Curve': pr_, 'Fill Caps': False}).outputs[0]
        cm = _xform(nb, cm, translate=nb.xyz(0.0, -0.1, 0.0), rot=_euler(nb, HALF_PI, 0.0, 0.0))
        crescents.append(nb.store(cm, 'mxi_c', val))
    gl = _join(nb, *crescents)
    glass = nb.node('GeometryNodeRealizeInstances', {'Geometry': nb.node('GeometryNodeInstanceOnPoints', {
        'Points': _parts(nb, ip, 5, u=ui2, lvl=0.0, val=0.0, hit=0.0, age=0.0), 'Instance': gl}).outputs[0]
        }).outputs[0]
    glass = nb.store(glass, 'mx_val', nb.named('mxi_c'))
    # (the f-stop marks: nine across the aperture ring's top, turned with the opening - wide open the first under the
    # index dot, shut the last; the index dot on the grip ring above, lit like the light)
    n_t = 9
    tpts = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nb.mul(n_ir, float(n_t)), 'ROUND'), 'Radius': 0.01}
                   ).outputs[0]
    ti = nb.math('FLOOR', nb.div(nb.index(), float(n_t)))
    tj = nb.sub(nb.index(), nb.mul(ti, float(n_t)))
    tpts = nb.store(tpts, 'mxi_i', ti)
    o3, ui3, lv3 = iris_of(nb.named('mxi_i'))
    op3 = nb.mul(nb.mixf(lv3, g.socket('Closed'), g.socket('Open')), nb.sub(1.0, blink))
    # (mark j at 90 deg + (j - op x 8) x 15 deg: the mark for the opening now under the dot at the top)
    th = nb.add(HALF_PI, nb.mul(nb.sub(tj, nb.mul(nb.sub(1.0, op3), float(n_t - 1))), math.radians(15.0)))
    tr = nb.mul(R, 1.2)
    tpts = nb.node('GeometryNodeSetPosition', {'Geometry': tpts, 'Position': nb.vmath('ADD', o3, nb.xyz(
        nb.mul(tr, nb.math('COSINE', th)), y_front - 0.002, nb.mul(tr, nb.math('SINE', th))))}).outputs[0]
    tick = nb.node('GeometryNodeMeshCube', {'Size': nb.xyz(nb.mul(R, 0.022), 0.004, nb.mul(R, 0.11))}).outputs['Mesh']
    trot = nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(0.0, nb.sub(HALF_PI, th), 0.0)}).outputs[0]
    tpts = _parts(nb, tpts, 6, u=ui3, lvl=0.04, val=0.0, hit=0.0, age=0.0)
    ticks = nb.node('GeometryNodeRealizeInstances', {'Geometry': nb.node('GeometryNodeInstanceOnPoints', {
        'Points': tpts, 'Instance': tick, 'Rotation': trot}).outputs[0]}).outputs[0]
    dot = nb.node('GeometryNodeMeshCylinder', {'Vertices': 16, 'Radius': nb.mul(R, 0.03), 'Depth': 0.008}
                  ).outputs['Mesh']
    dot = _xform(nb, dot, translate=nb.xyz(0.0, y_front + 0.014, nb.mul(R, 1.39)), rot=_euler(nb, HALF_PI, 0.0, 0.0))
    dp_ = _parts(nb, ip, 6, u=ui2, lvl=nb.add(0.04, nb.mul(nb.named('mxi_l'), g.socket('LightGlow'))), val=0.0,
                 hit=ring_fl, age=0.0)
    dots = nb.node('GeometryNodeRealizeInstances', {'Geometry': nb.node('GeometryNodeInstanceOnPoints', {
        'Points': dp_, 'Instance': dot}).outputs[0]}).outputs[0]
    # (the flash ring at the bore's lip, in front)
    lip = _tube(nb, nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 96, 'Radius': nb.mul(R, 1.012)}
                            ).outputs['Curve'], nb.mul(R, 0.012), res=6)
    lip = _xform(nb, lip, translate=nb.xyz(0.0, y_front - 0.004, 0.0), rot=_euler(nb, HALF_PI, 0.0, 0.0))
    rings2 = nb.node('GeometryNodeRealizeInstances', {'Geometry': nb.node('GeometryNodeInstanceOnPoints', {
        'Points': rp, 'Instance': lip}).outputs[0]}).outputs[0]
    rings = nb.switch('GEOMETRY', g.socket('Lens'), rings, rings2)
    lens = _on(nb, g.socket('Lens'), _join(nb, lens_m, _on(nb, g.socket('Glass'), glass), ticks, dots))
    nb.next_col()
    # ---- the faceplate: a slab with a round hole for each iris (filled in x-y, stood up)
    W = nb.madd(cols, Sp, 0.4)
    H = nb.madd(rows, Sp, 0.4)
    quad = nb.node('GeometryNodeCurvePrimitiveQuadrilateral', props={'mode': 'RECTANGLE'}, inputs={
        'Width': W, 'Height': H}).outputs['Curve']
    hp = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(n_ir, 'ROUND'), 'Radius': 0.01}).outputs[0]
    hrow = nb.math('FLOOR', nb.div(nb.index(), cols))
    hcol = nb.sub(nb.index(), nb.mul(hrow, cols))
    hp = nb.node('GeometryNodeSetPosition', {'Geometry': hp, 'Position': nb.xyz(
        nb.mul(nb.sub(hcol, nb.mul(nb.sub(cols, 1.0), 0.5)), Sp),
        nb.mul(nb.sub(hrow, nb.mul(nb.sub(rows, 1.0), 0.5)), Sp), 0.0)}).outputs[0]
    hole = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 64, 'Radius': R}).outputs['Curve']
    holes = nb.node('GeometryNodeRealizeInstances', {'Geometry': nb.node('GeometryNodeInstanceOnPoints', {
        'Points': hp, 'Instance': hole}).outputs[0]}).outputs[0]
    face = nb.node('GeometryNodeFillCurve', {'Curve': _join(nb, quad, holes), 'Mode': 'N-gons',
                                             'Fill Rule': 'Even-Odd'}).outputs[0]
    face = nb.node('GeometryNodeExtrudeMesh', props={'mode': 'FACES'}, inputs={
        'Mesh': face, 'Offset': nb.xyz(0.0, 0.0, 1.0), 'Offset Scale': 0.05, 'Individual': False}).outputs['Mesh']
    face = _xform(nb, face, translate=nb.xyz(0.0, -0.012, g.socket('Height')), rot=_euler(nb, HALF_PI, 0.0, 0.0))
    face = _parts(nb, face, 1, u=0.0, lvl=0.0, val=0.0, hit=0.0, age=0.0)
    geo = _join(nb, blades, _on(nb, g.socket('BackL'), lights), rings, _on(nb, g.socket('Plate'), face))
    geo = nb.switch('GEOMETRY', g.socket('Lens'), geo, _join(nb, geo, lens))
    geo = nb.store(nb.store(geo, 'mx_glow', drop), 'mx_kick', kick_now)
    geo = _remove(nb, geo, 'mxi_i', 'mxi_k', 'mxi_o', 'mxi_p', 'mxi_l')
    geo = nb.switch('GEOMETRY', g.socket('Lens'), geo, _remove(nb, geo, 'mxi_r', 'mxi_bu', 'mxi_bv', 'mxi_c'))
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    t['mx_version'] = V48_CHANGED['MX IrisWall']
    return t


# ------------------------------------------------------------------------------------ MX Gimbal
GB_MAX = 7          # (rings built; Rings picks how many show)


def build_gimbal():
    """v48: a gimbal counting the beats. Rings inside rings, all upright facing you at rest; ring k (0 the outermost)
    hangs from ring k - 1 on two pins along its own axis - up and down for the even rings, side to side for the odd -
    and turns Turn about it from the beat every Divide^(Rings - 1 - k) beats (the innermost every beat; with Divide 2
    the rings count the beats in binary), the turn easing over Ease beats (Snap: at full speed from the beat, settling).
    Each ring's LEDs fill up round it from the bottom with its band (the lows outside), its whole ring flashing as it
    starts a turn; a core in the middle pulsing on the kick. Ring k's frame is ring k - 1's turned by its angle about
    its axis: the rings nest, each carried by all the ones outside it."""
    t = new_tree('MX Gimbal')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum whose bands fill the rings\' LEDs (the lows on the '
          'outside ring)')
    g.inp('Low Band', 'FLOAT', 1.0, 0.0, 511.0, key='BandLo')
    g.inp('High Band', 'FLOAT', 40.0, 0.0, 511.0, key='BandHi')
    g.inp('Curve', 'FLOAT', 1.6, 0.2, 6.0)
    g.inp('Gain', 'FLOAT', 1.2, 0.0, 20.0)
    g.panel('Rings')
    g.inp('Rings', 'INT', 5, 1, GB_MAX)
    g.inp('Radius', 'FLOAT', 1.6, 0.01, 50.0, subtype='DISTANCE', description='The outermost ring')
    g.inp('Shrink', 'FLOAT', 0.78, 0.3, 0.98, subtype='FACTOR', description='Each ring inward this much the size of '
          'the one round it')
    g.inp('Band', 'FLOAT', 0.13, 0.005, 0.5, subtype='FACTOR', key='BandW', description='A ring\'s width, a share of '
          'its radius')
    g.inp('Thickness', 'FLOAT', 0.055, 0.002, 0.5, subtype='FACTOR', key='Thick', description='A ring\'s thickness, a '
          'share of its radius')
    g.inp('Height', 'FLOAT', 1.7, -50.0, 50.0, subtype='DISTANCE')
    g.inp('LEDs', 'INT', 32, 4, 256, key='Segs', description='LEDs round each ring')
    g.inp('Core', 'BOOL', True, description='A glowing ball in the middle')
    g.panel('Turns')
    g.inp('Turn', 'FLOAT', 0.25, -1.0, 1.0, description='Turns a ring makes at each step (0.25: a quarter)')
    g.inp('Divide', 'INT', 2, 1, 8, description='Each ring outward steps this many times less often: with 2 the '
          'innermost every beat, the next every two, every four - counting the beats in binary')
    g.inp('Ease', 'FLOAT', 0.4, 0.02, 4.0, description='Beats a step takes')
    g.inp('Snap', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', description='1: a step at full speed from the beat, '
          'settling; 0: easing in and out')
    g.inp('Alternate', 'BOOL', True, description='Every other ring turning the other way')
    g.inp('Spin', 'FLOAT', 0.0, -8.0, 8.0, description='The whole gimbal turning slowly round (turns a bar)')
    g.inp('Land', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='v49: 1 - every step lands on its beat: it '
          'starts Ease beats before and comes in faster and faster, stopping dead on the beat; 0: it starts on the '
          'beat')
    g.inp('Weight', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='v49: the bigger rings swinging longer - a '
          'step takes Ease x its ring\'s beats to the power of this (0: every ring Ease)')
    g.inp('Bounce', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='v49: a ring rocking back as its step lands, '
          'settling in a quarter of a beat')
    g.panel('Light')
    g.inp('LED Glow', 'FLOAT', 1.1, 0.0, 50.0, key='LedGlow')
    g.inp('Step Flash', 'FLOAT', 2.5, 0.0, 50.0, key='StepFlash', description='A ring flashing as it starts a step')
    g.inp('Flash Decay', 'FLOAT', 4.0, 0.0, 40.0, key='FlashDecay')
    g.inp('Core Glow', 'FLOAT', 2.0, 0.0, 50.0, key='CoreGlow')
    g.inp('Kick', 'FLOAT', 0.5, 0.0, 20.0, description='The core swelling and brightening on the kick')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The gimbal (Gimbal surface: dark metal rings, LEDs in a gradient from '
          'the outside ring in, brass pins, a glowing core)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    K = nb.clamp(nb.math('ROUND', g.socket('Rings')), 1.0, float(GB_MAX))
    R0 = g.socket('Radius')
    sh = g.socket('Shrink')
    bw = g.socket('BandW')
    segs = nb.math('MAXIMUM', nb.math('ROUND', g.socket('Segs')), 1.0)
    kick_now = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    bar = _smooth(nb, C, 'ch_bar')
    B = _smooth(nb, C, 'ch_beat')
    ease = nb.math('MAXIMUM', g.socket('Ease'), 0.01)
    div = nb.math('MAXIMUM', nb.math('ROUND', g.socket('Divide')), 1.0)

    def radius(k):
        return nb.mul(R0, nb.math('POWER', sh, float(k)))

    def turn(k):
        """Ring k's angle about its axis now, and its flash. (v49: with Land the step comes in over the Ease before
        its beat - x^3, or smoothstep with Snap 0 - and stops dead on it; Weight lengthens the bigger rings' steps;
        Bounce rocks a ring back as it lands.)"""
        per = nb.math('POWER', div, nb.sub(nb.sub(K, 1.0), float(k)))        # (beats from one step to the next)
        n = nb.math('FLOOR', nb.div(B, per))
        since = nb.sub(B, nb.mul(n, per))
        ease_k = nb.mul(ease, nb.math('POWER', per, g.socket('Weight')))
        e_s = _snap(nb, nb.div(since, ease_k), g.socket('Snap'))
        ease_l = nb.math('MINIMUM', ease_k, per)
        x = nb.clamp(nb.div(nb.sub(since, nb.sub(per, ease_l)), ease_l), 0.0, 1.0)
        e_l = nb.mixf(g.socket('Snap'), nb.mul(nb.mul(x, x), nb.madd(x, -2.0, 3.0)), nb.mul(nb.mul(x, x), x))
        rock = nb.mul(nb.mul(nb.mul(g.socket('Bounce'), g.socket('Land')), -0.16), nb.mul(
            nb.math('EXPONENT', nb.mul(since, -12.0)), nb.math('SINE', nb.mul(since, TAU * 2.5))))
        e = nb.add(nb.mixf(g.socket('Land'), e_s, e_l), rock)
        sgn = nb.mixf(g.socket('Alternate'), 1.0, -1.0 if k % 2 else 1.0)
        ang = nb.mul(nb.mul(nb.mul(g.socket('Turn'), TAU), sgn), nb.add(n, e))
        flash = nb.mul(g.socket('StepFlash'), nb.math('EXPONENT', nb.mul(since, nb.mul(g.socket('FlashDecay'),
                                                                                         -1.0))))
        return ang, flash

    def axis_rot(k, ang):
        """Turning by ang about ring k's axis: up and down (z) for the even rings, side to side (x) for the odd."""
        return _euler(nb, 0.0, 0.0, ang) if k % 2 == 0 else _euler(nb, ang, 0.0, 0.0)

    def ring(k):
        """Ring k upright (in x-z, facing you), its LEDs filled from the bottom with its band."""
        rk = radius(k)
        circ = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': nb.float_to_int(nb.math(
            'MAXIMUM', nb.mul(segs, 4.0), 48.0), 'ROUND'), 'Radius': rk}).outputs['Curve']
        circ = nb.node('GeometryNodeSetCurveNormal', {'Curve': circ, 'Mode': 'Z Up'}).outputs[0]
        prof = nb.node('GeometryNodeCurvePrimitiveQuadrilateral', props={'mode': 'RECTANGLE'}, inputs={
            'Width': nb.mul(rk, g.socket('Thick')), 'Height': nb.mul(rk, bw)}).outputs['Curve']
        m = nb.node('GeometryNodeCurveToMesh', {'Curve': circ, 'Profile Curve': prof, 'Fill Caps': False}).outputs[0]
        px, py, _pz = nb.sep(nb.position())
        ang = nb.math('ARCTAN2', py, px)                                   # (0 at +x; the bottom once stood up: -pi/2)
        # (how far round from the bottom, either way: 0 at the bottom, 1 at the top)
        fromb = nb.div(nb.math('ABSOLUTE', nb.sub(nb.math('FLOORED_MODULO', nb.add(ang, 1.5 * math.pi), TAU),
                                                  math.pi)), math.pi)
        cell = nb.mul(fromb, nb.mul(segs, 0.5))
        uk = nb.div(float(k), nb.math('MAXIMUM', nb.sub(K, 1.0), 1.0))
        band = nb.mixf(nb.math('POWER', uk, 1.3), g.socket('BandLo'), g.socket('BandHi'))
        lev = _level(nb, C, src, C.frame, band, g)
        lit = nb.compare('LESS_THAN', nb.div(nb.add(nb.math('FLOOR', cell), 0.5), nb.mul(segs, 0.5)), lev)
        _ang, flash = turn(k)
        m = _parts(nb, m, 0, u=uk, val=nb.math('FRACT', cell), lvl=nb.mul(nb.mul(lit, g.socket('LedGlow')),
                                                                            nb.madd(lev, 0.5, 0.5)),
                   hit=flash, age=fromb)
        m = _xform(nb, m, rot=_euler(nb, HALF_PI, 0.0, 0.0))
        return _on(nb, nb.compare('LESS_THAN', float(k), K), m)

    def pins(k):
        """The pins ring k hangs from in ring k - 1, along ring k's axis (in ring k - 1's frame)."""
        inner = nb.mul(radius(k), nb.madd(bw, 0.5, 1.0))
        outer = nb.mul(radius(k - 1), nb.madd(bw, -0.5, 1.0))
        ln = nb.math('MAXIMUM', nb.sub(outer, inner), 0.005)
        mid = nb.mul(nb.add(inner, outer), 0.5)
        ps = []
        for sgn in (-1.0, 1.0):
            cyl = nb.node('GeometryNodeMeshCylinder', {'Vertices': 12, 'Radius': nb.mul(R0, 0.014), 'Depth': nb.mul(
                ln, 1.3)}).outputs['Mesh']
            if k % 2 == 0:
                ps.append(_xform(nb, cyl, translate=nb.xyz(0.0, 0.0, nb.mul(mid, sgn))))
            else:
                ps.append(_xform(nb, cyl, translate=nb.xyz(nb.mul(mid, sgn), 0.0, 0.0),
                                 rot=_euler(nb, 0.0, HALF_PI, 0.0)))
        p = _parts(nb, _join(nb, *ps), 1, u=0.0, val=0.0, lvl=0.0, hit=0.0, age=0.0)
        return _on(nb, nb.compare('LESS_THAN', float(k), K), p)
    A = None
    for k in reversed(range(GB_MAX)):
        nb.next_col()
        parts = [ring(k)]
        if A is not None:
            ang, _fl = turn(k + 1)
            parts.append(_xform(nb, A, rot=axis_rot(k + 1, ang)))
            parts.append(pins(k + 1))
        A = _join(nb, *parts)
    ang0, _fl0 = turn(0)
    nb.next_col()
    geo = _xform(nb, A, rot=axis_rot(0, ang0))
    # ---- the core
    r_in = nb.mul(R0, nb.math('POWER', sh, nb.sub(K, 1.0)))
    core_r = nb.mul(nb.mul(r_in, 0.42), nb.madd(kick_now, 0.12, 1.0))
    core = nb.node('GeometryNodeMeshUVSphere', {'Segments': 32, 'Rings': 16, 'Radius': core_r}).outputs['Mesh']
    core = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': core, 'Shade Smooth': True}).outputs[0]
    en = nb.clamp(nb.mul(_smooth(nb, C, 'ch_energy'), 1.5), 0.0, 1.0)
    core = _parts(nb, core, 2, u=0.5, val=0.0, lvl=nb.mul(g.socket('CoreGlow'), nb.add(nb.madd(en, 0.8, 0.3), nb.mul(
        kick_now, g.socket('Kick')))), hit=nb.mul(kick_now, g.socket('Kick')), age=0.0)
    geo = _join(nb, geo, _on(nb, g.socket('Core'), core))
    spin = nb.mul(nb.mul(bar, g.socket('Spin')), TAU)
    geo = _xform(nb, geo, translate=nb.xyz(0.0, 0.0, g.socket('Height')), rot=_euler(nb, 0.0, 0.0, spin))
    geo = nb.store(nb.store(geo, 'mx_glow', drop), 'mx_kick', kick_now)
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    t['mx_version'] = V48_CHANGED['MX Gimbal']
    return t


BUILDERS = {'MX FlipWall': build_flip_wall, 'MX RippleTank': build_ripple_tank, 'MX Harmonograph': build_harmonograph,
            'MX IrisWall': build_iris_wall, 'MX Gimbal': build_gimbal}
for _n, _b in BUILDERS.items():
    _b.version = V48_CHANGED.get(_n, V48_VERSION)
