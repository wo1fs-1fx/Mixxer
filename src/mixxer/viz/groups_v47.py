"""v47: Song Machines, round 19 ("can u continue building out new unique audio reactive presets" - the Laser Knots and
Ferro Sphere notes: "can we try to make some more variants that are more synced to the beat") - four machines locked
to the beat grid, as geometry-node visualizers. Each reads the baked audio like groups.py's (MX_DATA_*: plays, scrubs
and renders exactly, nothing running at render time) and stores mx_val / mx_age / mx_u / mx_kick / mx_glow, so it
wears any Surface.

  MX PendulumWave  A pendulum wave on the beat grid: a row of pendulums, each a swing a phrase more than the last, so
                   they drift out of step into travelling waves and snakes and all come back together on the phrase's
                   downbeat (two rows half way, four groups at the quarters - on the downbeats); each bob lit by its
                   band, flaring as it swings through the bottom
  MX PipeDream     A ball machine the song plays: a bank of pipes throws a ball for every hit, each landing exactly
                   on its hit - on the kick drum, the snare, the hi-hat, the marimba bar of the bass's note - its
                   flight timed back from the hit, the drum flashing as it lands and the ball bouncing off
  MX BeatCube      A cube puzzle that plays the beat: a slice turns a quarter on every beat, eased onto it; for half a
                   cycle the moves scramble it, then the same moves undone in reverse solve it again, so it is whole on
                   every other downbeat (with Moves 4) and flashes as it comes together
  MX SpeakerWall   A wall of speaker cabinets: the subs' cones pumping out on every kick and with the bass, the mids'
                   with the voice and the rest, the tweeters' domes with the hats, a ring of light round every cone on
                   the beat - and a ring of dust blown off each sub on every kick, rolling out into the light
"""
import math

from .groups import SPEC_SOURCES, Ctx, _join, _menu_default, data_inputs
from .groups_art import _rand
from .groups_v29b import _at_t, _smooth
from .groups_v44 import _remove, _set_mat
from .groups_v46 import _beat_clock
from .nodes import NB, Iface, new_tree

V47_VERSION = 1
# (v48, round 20: Pendulum Wave hung level from out of shot and lit on the beat, "can we sync a bit more to beat ...
# is it possible to have the balls hanging from something we cant see on screen"; Beat Cube's turns snapping from the
# beat, "may already be on beat but looks slightly off beat" - their new knobs at their defaults are v47's machines)
V47_CHANGED = {'MX PendulumWave': 2, 'MX BeatCube': 2}
TAU = 2.0 * math.pi
HALF_PI = 0.5 * math.pi


# ------------------------------------------------------------------------------------ shared
def _stat(nb, geo, value, sel=None, out='Sum'):
    ins = {'Geometry': geo, 'Attribute': value}
    if sel is not None:
        ins['Selection'] = sel
    return nb.node('GeometryNodeAttributeStatistic', props={'data_type': 'FLOAT', 'domain': 'POINT'},
                   inputs=ins).outputs[out]


def _onset(nb, C, ch):
    """A field over the song's frames (by index): 1 where a hit starts. 'kick': the kicks counted (ch_kick_acc going
    up a whole kick, as Kick Sunflower's); else the hit channel rising through a half."""
    f = nb.index()
    if ch == 'kick':
        kc = nb.math('ROUND', C.chan_at('ch_kick_acc', f))
        kp = nb.math('ROUND', C.chan_at('ch_kick_acc', nb.sub(f, 1.0)))
        first = nb.mul(nb.compare('LESS_THAN', f, 0.5), nb.compare('GREATER_THAN', kc, 0.5))
        return nb.math('MAXIMUM', nb.compare('GREATER_THAN', kc, kp), first)
    return nb.mul(nb.compare('GREATER_THAN', C.chan_at(ch, f), 0.5),
                  nb.compare('LESS_EQUAL', C.chan_at(ch, nb.sub(f, 1.0)), 0.5))


def _hits_near(nb, C, onset, lo, hi, name='mxq_f'):
    """A point for each hit from lo to hi frames from now (lo <= hit - now <= hi), its song frame stored as `name`."""
    pts = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(C.n_frames, 'ROUND'), 'Radius': 0.01}).outputs[0]
    pts = nb.store(pts, 'mxq_on', onset)
    pts = nb.store(pts, name, nb.index())
    fr = nb.named(name)
    keep = nb.mul(nb.mul(nb.compare('GREATER_THAN', nb.named('mxq_on'), 0.5),
                         nb.compare('GREATER_EQUAL', fr, nb.add(C.frame, lo))),
                  nb.compare('LESS_EQUAL', fr, nb.add(C.frame, hi)))
    pts = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT'}, inputs={
        'Geometry': pts, 'Selection': nb.compare('LESS_THAN', keep, 0.5)}).outputs[0]
    return _remove(nb, pts, 'mxq_on')


def _count(nb, geo, component='POINTCLOUD'):
    return nb.domain_size(geo, component).outputs['Point Count']


def _peak_band(nb, C, src, f, lo, hi):
    """The band a spectrum peaks in at frame f, from lo to hi: the bands weighted by their level to the 4th (nearly
    the loudest one, without its jitter)."""
    num = den = None
    for b in range(int(lo), int(hi) + 1):
        s = nb.math('MAXIMUM', C.spec_at(src, f, float(b)), 0.0)
        w = nb.mul(nb.mul(s, s), nb.mul(s, s))
        num = nb.mul(w, float(b)) if num is None else nb.madd(w, float(b), num)
        den = w if den is None else nb.add(den, w)
    return nb.div(nb.add(num, 1.0e-6 * 0.5 * (lo + hi)), nb.add(den, 1.0e-6))


def _tube(nb, curve, radius, res=8):
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': res, 'Radius': 1.0}).outputs['Curve']
    return nb.node('GeometryNodeCurveToMesh', {'Curve': curve, 'Profile Curve': prof, 'Scale': radius,
                                               'Fill Caps': True}).outputs[0]


def _line(nb, a, b):
    return nb.node('GeometryNodeCurvePrimitiveLine', {'Start': a, 'End': b}).outputs['Curve']


def _box(nb, size, at):
    m = nb.node('GeometryNodeMeshCube', {'Size': size}).outputs['Mesh']
    return nb.node('GeometryNodeTransform', {'Geometry': m, 'Translation': at}).outputs[0]


def _cyl(nb, radius, depth, at, verts=32):
    """A cylinder standing at `at` (its foot), `depth` tall."""
    m = nb.node('GeometryNodeMeshCylinder', {'Vertices': verts, 'Radius': radius, 'Depth': depth}).outputs['Mesh']
    return nb.node('GeometryNodeTransform', {'Geometry': m, 'Translation': nb.vmath('ADD', at, nb.xyz(
        0.0, 0.0, nb.mul(depth, 0.5)))}).outputs[0]


def _parts(nb, geo, part, **vals):
    geo = nb.store(geo, 'mx_part', float(part))
    for k, v in vals.items():
        geo = nb.store(geo, 'mx_' + k, v)
    return geo


# ------------------------------------------------------------------------------------ MX PendulumWave
def build_pendulum_wave():
    """v47: a pendulum wave locked to the phrase. Pendulum i makes Base Swings + i swings a phrase (the bar count
    over Phrase Bars, so through tempo changes too): theta_i = A cos(2 pi (M + i) u), u the phrase's fraction - all
    at the top of their swing together on the phrase's downbeat, out of step into waves between, two rows half way,
    four groups at the quarters. Each a little shorter than the last (as it swings faster); its bob lit by its band
    of the spectrum, flaring as it swings through the bottom, trailing its last moments."""
    t = new_tree('MX PendulumWave')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum whose bands light the bobs (the lows on the '
          'longest pendulum)')
    g.inp('Low Band', 'FLOAT', 2.0, 0.0, 511.0, key='BandLo', description='The band of the longest pendulum')
    g.inp('High Band', 'FLOAT', 44.0, 0.0, 511.0, key='BandHi', description='The band of the shortest')
    g.inp('Curve', 'FLOAT', 1.5, 0.2, 6.0)
    g.panel('Pendulums')
    g.inp('Pendulums', 'INT', 16, 2, 64)
    g.inp('Spacing', 'FLOAT', 0.34, 0.01, 10.0, subtype='DISTANCE', description='From one to the next along the beam')
    g.inp('Longest', 'FLOAT', 2.5, 0.05, 50.0, subtype='DISTANCE', description='The longest pendulum (each next one '
          'shorter, as it swings faster)')
    g.inp('Beam Height', 'FLOAT', 3.3, 0.1, 50.0, subtype='DISTANCE', key='BeamH')
    g.inp('Bob Size', 'FLOAT', 0.13, 0.005, 5.0, subtype='DISTANCE', key='BobR', description='A bob\'s radius')
    g.inp('Frame', 'BOOL', True, description='The beam and its stands')
    g.inp('Floor', 'BOOL', True, description='The floor under it')
    g.inp('Level', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='v48: 0 all hung from the beam, the short '
          'ones higher (as on a real one); 1 the bobs level at Bob Height, each hung from its own point above (out '
          'of shot)')
    g.inp('Bob Height', 'FLOAT', 1.4, -50.0, 50.0, subtype='DISTANCE', key='BobH', description='v48: where the bobs '
          'hang at rest with Level 1')
    g.inp('Equal Swing', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='EqSwing', description='v48: 0 each swings the '
          'same angle; 1 each swings as wide as the longest (the short ones at bigger angles, rising more)')
    g.panel('Swing')
    g.inp('Phrase Bars', 'FLOAT', 8.0, 0.25, 128.0, key='Phrase', description='Bars from one time they all line up to '
          'the next (on the downbeat)')
    g.inp('Base Swings', 'INT', 8, 1, 400, key='M', description='Swings the longest makes in a phrase; each next one '
          'makes one more, so they drift apart into waves and come back together (8 in 8 bars: a swing a bar, '
          'through the bottom on the second and fourth beats)')
    g.inp('Swing', 'FLOAT', 0.42, 0.0, 1.5, subtype='ANGLE', description='How far they swing')
    g.inp('Follow', 'FLOAT', 0.35, 0.0, 1.0, subtype='FACTOR', description='How much the swing follows the song\'s '
          'energy (0: always full)')
    g.inp('Trails', 'INT', 10, 1, 64, description='Points of each bob\'s trail (its last moments)')
    g.inp('Trail Step', 'FLOAT', 0.7, 0.05, 24.0, key='TrailStep', description='Frames from one trail point to the '
          'next')
    g.panel('Light')
    g.inp('Bob Glow', 'FLOAT', 1.0, 0.0, 20.0, key='BobGlow', description='How bright a bob is with its band')
    g.inp('Pass Glow', 'FLOAT', 0.6, 0.0, 20.0, key='PassGlow', description='How bright it flares as it swings '
          'through the bottom')
    g.inp('Kick', 'FLOAT', 0.6, 0.0, 20.0)
    g.inp('Line Up Flash', 'FLOAT', 2.5, 0.0, 50.0, key='LineFlash', description='How bright they all flash as they '
          'line up again, on the phrase\'s downbeat')
    g.inp('Trail Glow', 'FLOAT', 0.7, 0.0, 20.0, key='TrailGlow')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Beat')
    g.inp('Beat Flash', 'FLOAT', 0.0, 0.0, 20.0, key='BeatFlash', description='v48: every bob flashing on each beat, '
          'fading before the next')
    g.inp('Flash Decay', 'FLOAT', 4.0, 0.0, 40.0, key='FlashDecay', description='How fast the beat\'s flash fades (a '
          'beat: e^-decay)')
    g.inp('Downbeat', 'FLOAT', 0.5, 0.0, 4.0, description='How much brighter the bar\'s first beat is')
    g.inp('Pass on Beat', 'FLOAT', 0.0, 0.0, 20.0, key='PassBeat', description='v48: a bob passing through the bottom '
          'as a beat lands flaring (x the beat\'s flash): the beat picking out a new few each time')
    g.inp('Beat Push', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='Push', description='v48: the swing pushed on '
          'each beat - time running faster just after the beat and easing before the next (0 even; lines up the '
          'same)')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The pendulums (Pendulum surface: the bobs in a gradient along the '
          'row)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    N = nb.math('MAXIMUM', g.socket('Pendulums'), 2.0)
    S = g.socket('Spacing')
    M = nb.math('MAXIMUM', g.socket('M'), 1.0)
    Ph = nb.math('MAXIMUM', g.socket('Phrase'), 0.01)
    H = g.socket('BeamH')
    K = nb.math('MAXIMUM', g.socket('Trails'), 1.0)
    kick_now = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    u_now = nb.math('FRACT', nb.div(_smooth(nb, C, 'ch_bar'), Ph))
    # (they line up as u wraps: a flash over the beat after - u x Phrase Bars x 4 the beats since, in 4/4)
    line_up = nb.mul(g.socket('LineFlash'), nb.math('EXPONENT', nb.mul(nb.mul(u_now, Ph), -4.8)))
    # (v48: the beat - a flash each beat, the downbeat brighter; the push: the bar's time run on by
    # (1 - (1 - phase)^3 - phase) of a beat (a quarter of a 4/4 bar), x Beat Push - 0 on the beat itself, so they line
    # up as before)
    bclk = _beat_clock(nb, C, _smooth(nb, C, 'ch_bar'), 0.25)
    flash = nb.mul(nb.math('EXPONENT', nb.mul(bclk['phase'], nb.mul(g.socket('FlashDecay'), -1.0))),
                   nb.madd(bclk['down'], g.socket('Downbeat'), 1.0))
    push = g.socket('Push')
    Lv = g.socket('Level')

    def pushed_bar(fq):
        bar_ = _at_t(nb, C, 'ch_bar', fq)
        ph = nb.math('FRACT', _at_t(nb, C, 'ch_beat', fq))
        om = nb.sub(1.0, ph)
        eo = nb.sub(1.0, nb.mul(nb.mul(om, om), om))
        return nb.madd(nb.mul(push, 0.25), nb.sub(eo, ph), bar_)

    def length(i):
        return nb.div(nb.mul(g.socket('Longest'), M), nb.add(M, i))

    def swing(i, fq):
        """Pendulum i's angle at song frame fq (and its swing then: v48 Equal Swing - as wide as the longest's)."""
        u = nb.math('FRACT', nb.div(pushed_bar(fq), Ph))
        en = nb.clamp(nb.mul(_at_t(nb, C, 'ch_energy', fq), 1.7), 0.0, 1.0)
        A = nb.mul(g.socket('Swing'), nb.mixf(g.socket('Follow'), 1.0, en))
        wide = nb.math('ARCSINE', nb.math('MINIMUM', nb.div(nb.mul(g.socket('Longest'), nb.math('SINE', A)),
                                                             length(i)), 0.95))
        A = nb.mixf(g.socket('EqSwing'), A, wide)
        return nb.mul(A, nb.math('COSINE', nb.mul(nb.mul(nb.add(M, i), u), TAU))), A

    def x_of(i):
        return nb.mul(nb.sub(i, nb.mul(nb.sub(N, 1.0), 0.5)), S)

    def pivot_z(i):
        """Where pendulum i hangs from: the beam (v47), or (v48 Level) its own point Bob Height + its length."""
        return nb.mixf(Lv, H, nb.add(g.socket('BobH'), length(i)))

    def bob_at(i, fq):
        th, A = swing(i, fq)
        L = length(i)
        return nb.xyz(x_of(i), nb.mul(L, nb.math('SINE', th)), nb.sub(pivot_z(i), nb.mul(L, nb.math('COSINE', th)))), \
            th, A
    nb.next_col()
    # ---- the bobs
    bobs = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(N, 'ROUND'), 'Radius': 0.01}).outputs[0]
    bobs = nb.store(bobs, 'mxw_i', nb.index())
    i = nb.named('mxw_i')
    pos, th, A = bob_at(i, C.frame)
    bobs = nb.node('GeometryNodeSetPosition', {'Geometry': bobs, 'Position': pos}).outputs[0]
    ui = nb.div(i, nb.sub(N, 1.0))
    band = nb.mixf(ui, g.socket('BandLo'), g.socket('BandHi'))
    lvl = nb.math('POWER', nb.math('MAXIMUM', C.spec_at(src, C.frame, band), 0.0), g.socket('Curve'))
    q = nb.div(th, nb.math('MAXIMUM', A, 0.0001))
    pas = nb.math('POWER', nb.clamp(nb.sub(1.0, nb.mul(q, q)), 0.0, 1.0), 4.0)
    bobs = nb.store(bobs, 'mxw_l', lvl)
    bobs = _parts(nb, bobs, 0, lvl=nb.mul(lvl, g.socket('BobGlow')),
                  val=nb.madd(g.socket('PassBeat'), nb.mul(pas, flash), nb.mul(pas, g.socket('PassGlow'))),
                  hit=nb.madd(g.socket('BeatFlash'), flash, nb.madd(kick_now, g.socket('Kick'), line_up)), u=ui,
                  age=0.0)
    ball = nb.node('GeometryNodeMeshUVSphere', {'Segments': 24, 'Rings': 12, 'Radius': 1.0}).outputs['Mesh']
    bob_m = nb.node('GeometryNodeInstanceOnPoints', {'Points': bobs, 'Instance': ball, 'Scale': g.socket('BobR')}
                    ).outputs[0]
    bob_m = nb.node('GeometryNodeRealizeInstances', {'Geometry': bob_m}).outputs[0]
    bob_m = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': bob_m, 'Shade Smooth': True}).outputs[0]
    nb.next_col()
    # ---- the strings: two to each bob (a bifilar hang, so it swings one way only), from either side of its place
    # on the beam to its top
    st = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nb.mul(N, 4.0), 'ROUND'), 'Radius': 0.01}
                 ).outputs[0]
    si = nb.index()
    sid = nb.math('FLOOR', nb.div(si, 2.0))                   # (the string)
    e = nb.sub(si, nb.mul(sid, 2.0))                          # (0 the beam, 1 the bob)
    pi_ = nb.math('FLOOR', nb.div(sid, 2.0))                  # (its pendulum)
    side = nb.sub(sid, nb.mul(pi_, 2.0))
    bp = nb.sample_index(bobs, nb.position(), nb.float_to_int(pi_, 'ROUND'), data_type='FLOAT_VECTOR')
    top = nb.xyz(nb.add(x_of(pi_), nb.mul(nb.sub(side, 0.5), nb.mul(S, 0.62))), 0.0, pivot_z(pi_))
    mid = nb.xyz(x_of(pi_), 0.0, pivot_z(pi_))
    att = nb.vmath('ADD', bp, nb.vmath('SCALE', nb.vmath('NORMALIZE', nb.vmath('SUBTRACT', mid, bp)),
                                       scale=nb.mul(g.socket('BobR'), 0.85)))
    st = nb.node('GeometryNodeSetPosition', {'Geometry': st, 'Position': nb.mixv(e, top, att)}).outputs[0]
    st = nb.store(st, 'mxw_s', sid)
    st = nb.store(st, 'mxw_e', e)
    st = nb.store(st, 'mxw_p', pi_)
    strings = nb.node('GeometryNodePointsToCurves', {'Points': st, 'Curve Group ID': nb.float_to_int(
        nb.named('mxw_s'), 'ROUND'), 'Weight': nb.named('mxw_e')}).outputs[0]
    strings = _tube(nb, strings, 0.006, res=5)
    sp = nb.named('mxw_p')
    strings = _parts(nb, strings, 1, lvl=nb.sample_index(bobs, nb.named('mxw_l'), nb.float_to_int(sp, 'ROUND')),
                     u=nb.div(sp, nb.sub(N, 1.0)), val=0.0, hit=0.0, age=0.0)
    nb.next_col()
    # ---- the trails: each bob's last moments, a tapering streak along its arc
    tr = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nb.mul(N, K), 'ROUND'), 'Radius': 0.01}).outputs[0]
    ti = nb.index()
    tp = nb.math('FLOOR', nb.div(ti, K))
    tj = nb.sub(ti, nb.mul(tp, K))
    tr = nb.store(tr, 'mxw_p', tp)
    tr = nb.store(tr, 'mxw_j', tj)
    tpos, _th, _A = bob_at(nb.named('mxw_p'), nb.sub(C.frame, nb.mul(nb.named('mxw_j'), g.socket('TrailStep'))))
    tr = nb.node('GeometryNodeSetPosition', {'Geometry': tr, 'Position': tpos}).outputs[0]
    trails = nb.node('GeometryNodePointsToCurves', {'Points': tr, 'Curve Group ID': nb.float_to_int(
        nb.named('mxw_p'), 'ROUND'), 'Weight': nb.named('mxw_j')}).outputs[0]
    tage = nb.div(nb.named('mxw_j'), nb.math('MAXIMUM', nb.sub(K, 1.0), 1.0))
    trails = _tube(nb, trails, nb.mul(nb.mul(g.socket('BobR'), 0.42), nb.sub(1.0, nb.mul(tage, 0.85))), res=6)
    tpp = nb.named('mxw_p')
    trails = _parts(nb, trails, 2, lvl=nb.mul(nb.madd(nb.sample_index(bobs, nb.named('mxw_l'), nb.float_to_int(
        tpp, 'ROUND')), 0.7, 0.3), g.socket('TrailGlow')), u=nb.div(tpp, nb.sub(N, 1.0)), age=tage, val=0.0,
        hit=nb.madd(nb.mul(g.socket('BeatFlash'), 0.5), flash, nb.mul(line_up, 0.5)))
    nb.next_col()
    # ---- the frame: a beam over them on two A-frame stands
    span = nb.add(nb.mul(nb.sub(N, 1.0), S), 0.7)
    xe = nb.mul(span, 0.5)
    beam = _box(nb, nb.xyz(nb.add(span, 0.16), 0.14, 0.12), nb.xyz(0.0, 0.0, nb.add(H, 0.06)))
    legs = []
    for sx in (-1.0, 1.0):
        for sy in (-1.0, 1.0):
            legs.append(_line(nb, nb.xyz(nb.mul(xe, sx), sy * 0.85, 0.0), nb.xyz(nb.mul(xe, sx), 0.0,
                                                                                  nb.add(H, 0.12))))
        legs.append(_line(nb, nb.xyz(nb.mul(xe, sx), -0.95, 0.03), nb.xyz(nb.mul(xe, sx), 0.95, 0.03)))
    legs = _tube(nb, _join(nb, *legs), 0.035, res=8)
    frame = _parts(nb, _join(nb, beam, legs), 3, lvl=0.0, val=0.0, hit=0.0, u=0.0, age=0.0)
    frame = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'}, inputs={
        'Switch': g.socket('Frame'), 'True': frame}).outputs[0]
    floor = _parts(nb, _box(nb, nb.xyz(nb.add(span, 8.0), 9.0, 0.04), (0.0, 0.0, -0.02)), 4, lvl=0.0, val=0.0, hit=0.0,
                   u=0.0, age=0.0)
    floor = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'}, inputs={
        'Switch': g.socket('Floor'), 'True': floor}).outputs[0]
    geo = _join(nb, bob_m, strings, trails, frame, floor)
    geo = nb.store(nb.store(geo, 'mx_glow', drop), 'mx_kick', kick_now)
    geo = _remove(nb, geo, 'mxw_i', 'mxw_l', 'mxw_s', 'mxw_e', 'mxw_p', 'mxw_j')
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    t['mx_version'] = V47_CHANGED['MX PendulumWave']
    return t


# ------------------------------------------------------------------------------------ MX PipeDream
# (the machine's layout, in metres: the camera's front is -y. Eleven pipes in a bank at the back, left to right,
# each throwing to its own target - the marimba's eight bars across the front, the hi-hat on the left, the kick in the
# middle, the snare on the right; a target: (what plays it, its bar, its centre, flight seconds))
PD_MOUTH_Y = 3.0
PD_KICK = (0.0, 0.55, 0.74)
PD_SNARE = (2.25, 1.25, 1.03)
PD_HATS = (-2.25, 1.3, 1.47)
PD_BAR0, PD_BAR_DX, PD_BAR_Y, PD_BAR_Z = -2.45, 0.7, -1.3, 0.87
PD_TARGETS = (('bass', 0), ('hats', 0), ('bass', 1), ('bass', 2), ('bass', 3), ('kick', 0), ('bass', 4),
              ('bass', 5), ('bass', 6), ('snare', 0), ('bass', 7))
PD_BAR_PIPE = (0, 2, 3, 4, 6, 7, 8, 10)
PD_FLIGHT = {'kick': 0.95, 'snare': 0.8, 'hats': 0.6, 'bass': 0.85}
PD_ID = {'kick': 0.0, 'snare': 1.0, 'hats': 2.0, 'bass': 3.0}


def _pd_mouth(t):
    return ((t - 5.0) * 0.3, PD_MOUTH_Y, 1.5 + 0.18 * math.sin(math.pi * t / 10.0))


def _pd_centre(kind, b):
    if kind == 'bass':
        return (PD_BAR0 + PD_BAR_DX * b, PD_BAR_Y, PD_BAR_Z)
    return {'kick': PD_KICK, 'snare': PD_SNARE, 'hats': PD_HATS}[kind]


def _drum(nb, radius, depth, foot, flash, u, verts):
    """A drum standing at `foot`: its shell (mx_part 0, mx_u its colour) open at both ends, a head on each (mx_part 1),
    the top one flashing on its hits."""
    shell = nb.node('GeometryNodeMeshCylinder', props={'fill_type': 'NONE'}, inputs={
        'Vertices': verts, 'Radius': radius, 'Depth': depth}).outputs['Mesh']
    shell = nb.node('GeometryNodeTransform', {'Geometry': shell, 'Translation': (foot[0], foot[1], foot[2] + 0.5 * depth)}
                    ).outputs[0]
    shell = _parts(nb, shell, 0, u=u, hit=0.0, lvl=0.0, val=0.0, age=0.0)
    heads = []
    for z, fl in ((foot[2] + depth, flash), (foot[2] + 0.004, 0.0)):
        h = nb.node('GeometryNodeMeshCircle', props={'fill_type': 'NGON'}, inputs={'Vertices': verts,
                                                                                    'Radius': radius * 0.995}).outputs[0]
        h = nb.node('GeometryNodeTransform', {'Geometry': h, 'Translation': (foot[0], foot[1], z)}).outputs[0]
        heads.append(_parts(nb, h, 1, u=u, hit=fl, lvl=0.0, val=0.0, age=0.0))
    return _join(nb, shell, *heads)


def build_pipe_dream():
    """v47: a ball machine the song plays, after Animusic's: every hit a ball thrown from its pipe so it lands on its
    target exactly as the hit sounds - its flight worked back from the hit: launched T seconds before from the pipe's
    mouth L, on the parabola L + (P - L) s + 4 H s (1 - s) up, H = g T^2 / 8 (s 0 to 1 over the flight), then
    bouncing off and fading. The drums flash on their hits, the bar a bass note lands on (the bass's spectrum's peak)
    lights and dips, the pipe flashes as it throws."""
    t = new_tree('MX PipeDream')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Throw')
    g.inp('Flight', 'FLOAT', 1.0, 0.2, 5.0, description='How long the balls fly (x each pipe\'s own flight: the kick '
          '0.95 s, the snare 0.8, the hats 0.6, the marimba 0.85)')
    g.inp('Gravity', 'FLOAT', 9.0, 0.5, 60.0, description='How hard they fall (metres a second a second: how high '
          'they arc)')
    g.inp('Bounce', 'FLOAT', 0.4, 0.0, 2.0, description='How high they bounce off')
    g.inp('Afterlife', 'FLOAT', 0.55, 0.05, 4.0, key='Life', description='Seconds a ball stays after its hit')
    g.inp('Ball Size', 'FLOAT', 0.085, 0.005, 2.0, subtype='DISTANCE', key='BallR')
    g.inp('Scatter', 'FLOAT', 1.0, 0.0, 4.0, description='How far from a drum\'s middle the balls land (x its own '
          'spread)')
    g.inp('Trails', 'INT', 6, 1, 32, description='Points of each ball\'s trail')
    g.inp('Trail Step', 'FLOAT', 1.0, 0.05, 24.0, key='TrailStep')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.panel('Notes')
    g.inp('Low Note Band', 'FLOAT', 3.0, 0.0, 63.0, key='NoteLo', description='The band of the bass spectrum the '
          'lowest bar plays (its peak picks the bar)')
    g.inp('High Note Band', 'FLOAT', 15.0, 0.0, 63.0, key='NoteHi', description='The band the highest bar plays')
    g.panel('Light')
    g.inp('Hit Flash', 'FLOAT', 1.8, 0.0, 50.0, key='HitFlash', description='How bright a drum or bar flashes as a '
          'ball lands on it')
    g.inp('Ball Glow', 'FLOAT', 0.8, 0.0, 50.0, key='BallGlow')
    g.inp('Trail Glow', 'FLOAT', 1.6, 0.0, 50.0, key='TrailGlow')
    g.inp('Muzzle Flash', 'FLOAT', 2.0, 0.0, 50.0, key='Muzzle', description='How bright a pipe\'s mouth flashes as '
          'it throws')
    g.inp('Dip', 'FLOAT', 0.025, 0.0, 1.0, subtype='DISTANCE', description='How far a bar dips on its hit')
    g.inp('Floor', 'BOOL', True, description='The stage under it')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The machine (Pipe Dream surface: each instrument in its colour)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    fps = nb.math('MAXIMUM', g.socket('FPS'), 1.0)
    grav = g.socket('Gravity')
    flight = nb.math('MAXIMUM', g.socket('Flight'), 0.05)
    life_f = nb.mul(g.socket('Life'), fps)
    seed = g.socket('Seed')
    kick_now = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    nb.next_col()
    # ---- the hits near now: each instrument's from Afterlife seconds ago to a flight ahead, a ball each
    clouds = []
    for kind, ch in (('kick', 'kick'), ('snare', 'ch_snare'), ('hats', 'ch_hats'), ('bass', 'ch_bass_hit')):
        Tf = nb.mul(nb.mul(PD_FLIGHT[kind], flight), fps)              # (frames)
        pts = _hits_near(nb, C, _onset(nb, C, ch), nb.mul(life_f, -1.0), Tf, name='mxp_f')
        fh = nb.named('mxp_f')
        ident = nb.float_to_int(fh, 'ROUND')
        pts = nb.store(pts, 'mxp_T', Tf)
        pts = nb.store(pts, 'mxp_i', PD_ID[kind])
        if kind == 'bass':
            pk = _peak_band(nb, C, nb.out(nb.node('FunctionNodeInputString', props={'string': 'spec_bass'})), fh,
                            0, 24)
            bq = nb.clamp(nb.div(nb.sub(pk, g.socket('NoteLo')), nb.math('MAXIMUM', nb.sub(
                g.socket('NoteHi'), g.socket('NoteLo')), 0.5)), 0.0, 1.0)
            bar = nb.math('ROUND', nb.mul(bq, 7.0))
            pts = nb.store(pts, 'mxp_b', bar)
            bb = nb.named('mxp_b')
            pipe = nb.index_switch(nb.float_to_int(bb, 'ROUND'), [float(p) for p in PD_BAR_PIPE])
            P = nb.xyz(nb.madd(bb, PD_BAR_DX, PD_BAR0), nb.add(PD_BAR_Y, _rand(nb, -0.2, 0.2, ident, nb.add(seed, 3))),
                       nb.add(PD_BAR_Z, g.socket('BallR')))
        else:
            pts = nb.store(pts, 'mxp_b', -1.0)
            pipe = float(PD_TARGETS.index((kind, 0)))
            cx, cy, cz = _pd_centre(kind, 0)
            spread = {'kick': 0.32, 'snare': 0.18, 'hats': 0.0}[kind]
            ang = _rand(nb, 0.0, TAU, ident, nb.add(seed, 1))
            if kind == 'hats':                                         # (a ring on the cymbal, off its bell)
                rr = nb.mul(_rand(nb, 0.2, 0.42, ident, nb.add(seed, 2)), nb.math('MINIMUM', g.socket('Scatter'),
                                                                                  1.35))
            else:
                rr = nb.mul(nb.mul(nb.math('SQRT', _rand(nb, 0.0, 1.0, ident, nb.add(seed, 2))), spread),
                            g.socket('Scatter'))
            # (the ball's middle a radius over what it lands on - a drum's head; the cymbal's slope, from its bell
            # 0.025 over its middle down to its edge 0.025 under, 0.51 out)
            top = cz
            if kind == 'hats':
                top = nb.sub(cz + 0.025, nb.mul(nb.div(nb.sub(rr, 0.07), 0.51), 0.05))
            P = nb.xyz(nb.madd(rr, nb.math('COSINE', ang), cx), nb.madd(rr, nb.math('SINE', ang), cy),
                       nb.add(top, g.socket('BallR')))
        pts = nb.store(pts, 'mxp_t', pipe)
        pts = nb.store(pts, 'mxp_P', P, data_type='FLOAT_VECTOR')
        clouds.append(pts)
        nb.next_col()
    balls = _join(nb, *clouds)

    def at(fq):
        """A ball's place at song frame fq: in flight (s 0 at the throw, 1 on the hit) or bouncing off after."""
        fh, Tf = nb.named('mxp_f'), nb.named('mxp_T')
        pt = nb.named('mxp_t')
        P = nb.named('mxp_P', 'FLOAT_VECTOR')
        s = nb.clamp(nb.div(nb.add(nb.sub(fq, fh), Tf), Tf), 0.0, 1.0)
        L = nb.xyz(nb.mul(nb.sub(pt, 5.0), 0.3), PD_MOUTH_Y, nb.madd(nb.math('SINE', nb.mul(pt, math.pi / 10.0)),
                                                                      0.18, 1.5))
        Ts = nb.div(Tf, fps)
        Hh = nb.div(nb.mul(nb.mul(grav, Ts), Ts), 8.0)
        d = nb.vmath('SUBTRACT', P, L)
        fly = nb.vmath('ADD', nb.vmath('ADD', L, nb.vmath('SCALE', d, scale=s)), nb.xyz(
            0.0, 0.0, nb.mul(nb.mul(nb.mul(Hh, 4.0), s), nb.sub(1.0, s))))
        tau = nb.math('MAXIMUM', nb.div(nb.sub(fq, fh), fps), 0.0)
        dx, dy, dz = nb.sep(nb.vmath('SCALE', d, scale=nb.div(1.0, Ts)))
        vz = nb.math('ABSOLUTE', nb.sub(dz, nb.div(nb.mul(Hh, 4.0), Ts)))
        vout = nb.xyz(nb.mul(dx, 0.32), nb.mul(dy, 0.32), nb.mul(vz, g.socket('Bounce')))
        after = nb.vmath('ADD', nb.vmath('ADD', P, nb.vmath('SCALE', vout, scale=tau)), nb.xyz(
            0.0, 0.0, nb.mul(nb.mul(nb.mul(tau, tau), grav), -0.5)))
        return nb.mixv(nb.compare('GREATER_THAN', fq, fh), fly, after), s, tau
    pos, s_now, tau_now = at(C.frame)
    balls = nb.store(balls, 'mxp_tau', tau_now)
    balls = nb.store(balls, 'mxp_la', nb.div(nb.sub(nb.add(C.frame, nb.named('mxp_T')), nb.named('mxp_f')), fps))
    balls_p = nb.node('GeometryNodeSetPosition', {'Geometry': balls, 'Position': pos}).outputs[0]
    tau = nb.named('mxp_tau')
    landed = nb.compare('GREATER_EQUAL', C.frame, nb.named('mxp_f'))
    impact = nb.mul(nb.math('EXPONENT', nb.mul(tau, -9.0)), landed)
    vis = nb.sub(1.0, nb.clamp(nb.div(nb.sub(tau, nb.mul(g.socket('Life'), 0.55)), nb.mul(g.socket('Life'), 0.45)),
                               0.0, 1.0))
    balls_p = _parts(nb, balls_p, 5, lvl=nb.mul(g.socket('BallGlow'), vis), hit=nb.mul(impact, g.socket('HitFlash')),
                     u=nb.div(nb.named('mxp_i'), 3.0), val=0.0, age=0.0)
    ico = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': 2}).outputs['Mesh']
    ball_m = nb.node('GeometryNodeInstanceOnPoints', {'Points': balls_p, 'Instance': ico,
                                                      'Scale': nb.mul(g.socket('BallR'), vis)}).outputs[0]
    ball_m = nb.node('GeometryNodeRealizeInstances', {'Geometry': ball_m}).outputs[0]
    ball_m = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': ball_m, 'Shade Smooth': True}).outputs[0]
    nb.next_col()
    # ---- the trails: each ball's last moments (back to its pipe's mouth before it was thrown)
    K = nb.math('MAXIMUM', g.socket('Trails'), 1.0)
    nballs = _count(nb, balls)
    tr = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nb.mul(nballs, K), 'ROUND'), 'Radius': 0.01}
                 ).outputs[0]
    ti = nb.index()
    tb = nb.math('FLOOR', nb.div(ti, K))
    tbi = nb.float_to_int(tb, 'ROUND')
    tr = nb.store(tr, 'mxp_k', tb)
    tr = nb.store(tr, 'mxp_j', nb.sub(ti, nb.mul(tb, K)))
    for nm in ('mxp_f', 'mxp_T', 'mxp_t', 'mxp_i'):
        tr = nb.store(tr, nm, nb.sample_index(balls, nb.named(nm), tbi))
    tr = nb.store(tr, 'mxp_P', nb.sample_index(balls, nb.named('mxp_P', 'FLOAT_VECTOR'), tbi,
                                               data_type='FLOAT_VECTOR'), data_type='FLOAT_VECTOR')
    tq = nb.sub(C.frame, nb.mul(nb.named('mxp_j'), g.socket('TrailStep')))
    tpos, _s, _tau = at(tq)
    tr = nb.node('GeometryNodeSetPosition', {'Geometry': tr, 'Position': tpos}).outputs[0]
    trails = nb.node('GeometryNodePointsToCurves', {'Points': tr, 'Curve Group ID': nb.float_to_int(
        nb.named('mxp_k'), 'ROUND'), 'Weight': nb.named('mxp_j')}).outputs[0]
    tage = nb.div(nb.named('mxp_j'), K)
    tvis = nb.sample_index(balls, vis, nb.float_to_int(nb.named('mxp_k'), 'ROUND'))
    trails = _tube(nb, trails, nb.mul(nb.mul(g.socket('BallR'), 0.55), nb.mul(nb.sub(1.0, tage), tvis)), res=6)
    trails = _parts(nb, trails, 6, lvl=nb.mul(nb.mul(g.socket('TrailGlow'), nb.sub(1.0, tage)), tvis),
                    u=nb.div(nb.named('mxp_i'), 3.0), age=tage, val=0.0, hit=0.0)
    nb.next_col()
    # ---- what they land on: each lit by the balls landing on it, flashing on the frame each lands (exp(-14 s) after)
    sharp = nb.mul(nb.math('EXPONENT', nb.mul(tau, -14.0)), landed)

    def drum_fl(i_):
        return nb.mul(nb.math('MINIMUM', _stat(nb, balls, sharp, nb.compare('LESS_THAN', nb.math('ABSOLUTE', nb.sub(
            nb.named('mxp_i'), i_)), 0.5)), 1.5), g.socket('HitFlash'))
    fl_k, fl_s, fl_h = drum_fl(0.0), drum_fl(1.0), drum_fl(2.0)
    bar_fl = [_stat(nb, balls, impact, nb.mul(nb.compare('GREATER_THAN', nb.named('mxp_i'), 2.5), nb.compare(
        'LESS_THAN', nb.math('ABSOLUTE', nb.sub(nb.named('mxp_b'), float(b))), 0.5))) for b in range(8)]
    pipe_fl = [_stat(nb, balls, nb.mul(nb.math('EXPONENT', nb.mul(nb.named('mxp_la'), -14.0)), nb.compare(
        'GREATER_EQUAL', nb.named('mxp_la'), 0.0)), nb.compare('LESS_THAN', nb.math('ABSOLUTE', nb.sub(
            nb.named('mxp_t'), float(p))), 0.5)) for p in range(len(PD_TARGETS))]
    nb.next_col()
    # the kick drum: a floor drum, its head up
    kx, ky, kz = PD_KICK
    kd = _drum(nb, 0.8, kz, (kx, ky, 0.0), fl_k, 0.0, 64)
    hoops = [nb.node('GeometryNodeTransform', {'Geometry': nb.node('GeometryNodeCurvePrimitiveCircle', {
        'Resolution': 64, 'Radius': 0.81}).outputs['Curve'], 'Translation': (kx, ky, z)}).outputs[0]
        for z in (0.02, kz)]
    # the snare on its stand
    sx, sy, sz = PD_SNARE
    sd = _drum(nb, 0.42, 0.2, (sx, sy, sz - 0.2), fl_s, 1.0 / 3.0, 48)
    hoops += [nb.node('GeometryNodeTransform', {'Geometry': nb.node('GeometryNodeCurvePrimitiveCircle', {
        'Resolution': 48, 'Radius': 0.43}).outputs['Curve'], 'Translation': (sx, sy, z)}).outputs[0]
        for z in (sz - 0.2, sz)]
    stands = [_line(nb, (sx, sy, 0.0), (sx, sy, sz - 0.2))]
    # the hi-hat: two cymbals on a pole, the top one rocking on the hats
    hx, hy, hz = PD_HATS
    cym = nb.node('GeometryNodeMeshCone', {'Vertices': 64, 'Radius Top': 0.07, 'Radius Bottom': 0.58,
                                           'Depth': 0.05}).outputs['Mesh']
    rock = nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(nb.mul(fl_h, -0.03), nb.mul(fl_h, 0.02), 0.0)}
                   ).outputs[0]
    top_c = nb.node('GeometryNodeTransform', {'Geometry': cym, 'Rotation': rock}).outputs[0]
    top_c = nb.node('GeometryNodeTransform', {'Geometry': top_c, 'Translation': (hx, hy, hz - 0.025)}).outputs[0]
    bot_c = nb.node('GeometryNodeTransform', {'Geometry': cym, 'Translation': (hx, hy, hz - 0.11),
                                              'Scale': (1.0, 1.0, -1.0)}).outputs[0]
    bot_c = nb.node('GeometryNodeFlipFaces', {'Mesh': bot_c}).outputs[0]
    cyms = _parts(nb, _join(nb, top_c, bot_c), 3, u=2.0 / 3.0, hit=fl_h, lvl=0.0, val=0.0, age=0.0)
    stands.append(_line(nb, (hx, hy, 0.0), (hx, hy, hz + 0.08)))
    for sxy, sz0 in ((PD_SNARE, 0.0), (PD_HATS, 0.0)):
        for a in range(3):
            ang = a * TAU / 3.0 + 0.4
            stands.append(_line(nb, (sxy[0], sxy[1], 0.45), (sxy[0] + 0.38 * math.cos(ang),
                                                              sxy[1] + 0.38 * math.sin(ang), sz0)))
    metal = _join(nb, _tube(nb, _join(nb, *hoops), 0.028, res=6), _tube(nb, _join(nb, *stands), 0.022, res=6))
    nb.next_col()
    # the marimba: eight rosewood bars across the front, each lit and dipping as a ball lands on it, its brass
    # resonator under it, on a frame
    bars = nb.node('GeometryNodePoints', {'Count': 8, 'Radius': 0.01}).outputs[0]
    bi = nb.index()
    bfl = nb.index_switch(bi, bar_fl)
    bars = nb.store(bars, 'mxp_bf', bfl)
    bars = nb.node('GeometryNodeSetPosition', {'Geometry': bars, 'Position': nb.xyz(
        nb.madd(bi, PD_BAR_DX, PD_BAR0), PD_BAR_Y, nb.sub(PD_BAR_Z - 0.03, nb.mul(nb.clamp(bfl, 0.0, 1.0),
                                                                                   g.socket('Dip'))))}).outputs[0]
    cube = nb.node('GeometryNodeMeshCube', {'Size': (1.0, 1.0, 1.0)}).outputs['Mesh']
    bar_m = nb.node('GeometryNodeInstanceOnPoints', {'Points': bars, 'Instance': cube, 'Scale': nb.xyz(
        0.52, nb.madd(bi, -0.05, 1.0), 0.06)}).outputs[0]
    bar_m = nb.node('GeometryNodeRealizeInstances', {'Geometry': bar_m}).outputs[0]
    bar_m = _parts(nb, bar_m, 7, u=1.0, hit=nb.mul(nb.named('mxp_bf'), g.socket('HitFlash')), lvl=0.0, val=0.0,
                   age=0.0)
    res = nb.node('GeometryNodePoints', {'Count': 8, 'Radius': 0.01}).outputs[0]
    ri = nb.index()
    rd = nb.madd(ri, -0.05, 0.72)
    res = nb.node('GeometryNodeSetPosition', {'Geometry': res, 'Position': nb.xyz(
        nb.madd(ri, PD_BAR_DX, PD_BAR0), PD_BAR_Y, nb.sub(PD_BAR_Z - 0.1, nb.mul(rd, 0.5)))}).outputs[0]
    tube = nb.node('GeometryNodeMeshCylinder', {'Vertices': 24, 'Radius': 0.085, 'Depth': 1.0}).outputs['Mesh']
    res_m = nb.node('GeometryNodeInstanceOnPoints', {'Points': res, 'Instance': tube, 'Scale': nb.xyz(
        1.0, 1.0, rd)}).outputs[0]
    res_m = nb.node('GeometryNodeRealizeInstances', {'Geometry': res_m}).outputs[0]
    rails = [_box(nb, (5.9, 0.06, 0.06), (0.0, PD_BAR_Y + dy, PD_BAR_Z - 0.09)) for dy in (-0.45, 0.45)]
    rails += [_box(nb, (0.06, 0.06, PD_BAR_Z - 0.09), (x, PD_BAR_Y + dy, (PD_BAR_Z - 0.09) * 0.5))
              for x in (-2.9, 2.9) for dy in (-0.45, 0.45)]
    metal = _join(nb, metal, res_m, *rails)
    metal = _parts(nb, metal, 2, u=0.0, hit=0.0, lvl=0.0, val=0.0, age=0.0)
    nb.next_col()
    # ---- the pipes: a bank of curved pipes at the back, each mouth pointing along its balls' throw
    pipes = []
    for p, (kind, b) in enumerate(PD_TARGETS):
        Lx, Ly, Lz = _pd_mouth(p)
        Pc = _pd_centre(kind, b)
        Ts = nb.mul(PD_FLIGHT[kind], flight)
        v0 = nb.vmath('ADD', nb.vmath('SCALE', nb.vmath('SUBTRACT', Pc, (Lx, Ly, Lz)), scale=nb.div(1.0, Ts)),
                      nb.xyz(0.0, 0.0, nb.mul(nb.mul(grav, Ts), 0.5)))
        mid = nb.vmath('SUBTRACT', (Lx, Ly, Lz), nb.vmath('SCALE', nb.vmath('NORMALIZE', v0), scale=0.75))
        cv = nb.node('GeometryNodeCurveQuadraticBezier', {'Resolution': 20, 'Start': (Lx * 1.15, Ly + 0.75, 0.0),
                                                          'Middle': mid, 'End': (Lx, Ly, Lz)}).outputs[0]
        cv = nb.store(cv, 'mxp_pp', float(p))
        pipes.append(cv)
    pc = _join(nb, *pipes)
    pc = nb.store(pc, 'mxp_w', nb.node('GeometryNodeSplineParameter').outputs['Factor'])
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 16, 'Radius': 0.085}).outputs['Curve']
    pipe_m = nb.node('GeometryNodeCurveToMesh', {'Curve': pc, 'Profile Curve': prof}).outputs[0]
    muzzle = nb.mul(nb.index_switch(nb.float_to_int(nb.named('mxp_pp'), 'ROUND'), pipe_fl),
                    nb.math('POWER', nb.clamp(nb.div(nb.sub(nb.named('mxp_w'), 0.82), 0.18), 0.0, 1.0), 2.0))
    pipe_m = _parts(nb, pipe_m, 4, u=nb.div(nb.named('mxp_pp'), float(len(PD_TARGETS) - 1)),
                    hit=nb.mul(muzzle, g.socket('Muzzle')), lvl=0.0, val=0.0, age=0.0)
    manifold = _parts(nb, _box(nb, (3.9, 1.1, 0.3), (0.0, PD_MOUTH_Y + 0.75, 0.15)), 2, u=0.0, hit=0.0, lvl=0.0,
                      val=0.0, age=0.0)
    floor = nb.node('GeometryNodeMeshCylinder', {'Vertices': 96, 'Radius': 6.5, 'Depth': 0.04}).outputs['Mesh']
    floor = nb.node('GeometryNodeTransform', {'Geometry': floor, 'Translation': (0.0, 0.6, -0.02)}).outputs[0]
    floor = _parts(nb, floor, 8, u=0.0, hit=0.0, lvl=0.0, val=0.0, age=0.0)
    floor = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'}, inputs={
        'Switch': g.socket('Floor'), 'True': floor}).outputs[0]
    geo = _join(nb, ball_m, trails, kd, sd, cyms, metal, bar_m, pipe_m, manifold, floor)
    geo = nb.store(nb.store(geo, 'mx_glow', drop), 'mx_kick', kick_now)
    geo = _remove(nb, geo, 'mxp_f', 'mxp_T', 'mxp_i', 'mxp_b', 'mxp_t', 'mxp_P', 'mxp_tau', 'mxp_la', 'mxp_k',
                  'mxp_j', 'mxp_bf', 'mxp_pp', 'mxp_w')
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    t['mx_version'] = V47_VERSION
    return t


# ------------------------------------------------------------------------------------ MX BeatCube
MAX_MOVES = 8


def _cubelet(nb, r):
    """A cubelet a unit across: a rounded black body (its vertices crowded toward the edges, then rounded by r) and
    six stickers just off its faces, each with its face's number (mxc_f: 0 +x, 1 -x, 2 +y, 3 -y, 4 +z, 5 -z)."""
    body = nb.node('GeometryNodeMeshCube', {'Size': (1.0, 1.0, 1.0), 'Vertices X': 10, 'Vertices Y': 10,
                                            'Vertices Z': 10}).outputs['Mesh']
    p = nb.position()
    px, py, pz = nb.sep(p)

    def crowd(c):
        return nb.mul(nb.mul(nb.math('SIGN', c), 0.5), nb.math('POWER', nb.mul(nb.math('ABSOLUTE', c), 2.0), 0.4))
    pc = nb.xyz(crowd(px), crowd(py), crowd(pz))
    body = nb.node('GeometryNodeSetPosition', {'Geometry': body, 'Position': pc}).outputs[0]
    p = nb.position()
    inner = nb.sub(0.5, r)
    cl = nb.node('ShaderNodeVectorMath', props={'operation': 'MINIMUM'})
    nb.set(cl, 0, nb.vmath('MAXIMUM', p, nb.xyz(nb.mul(inner, -1.0), nb.mul(inner, -1.0), nb.mul(inner, -1.0))))
    nb.set(cl, 1, nb.xyz(inner, inner, inner))
    c = nb.out(cl, 'Vector')
    rounded = nb.vmath('ADD', c, nb.vmath('SCALE', nb.vmath('NORMALIZE', nb.vmath('SUBTRACT', p, c)), scale=r))
    body = nb.node('GeometryNodeSetPosition', {'Geometry': body, 'Position': rounded}).outputs[0]
    body = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': body, 'Shade Smooth': True}).outputs[0]
    body = nb.store(body, 'mxc_f', -1.0, domain='FACE')
    sq = nb.node('GeometryNodeMeshGrid', {'Size X': 0.8, 'Size Y': 0.8, 'Vertices X': 2, 'Vertices Y': 2}
                 ).outputs['Mesh']
    sq = nb.node('GeometryNodeTransform', {'Geometry': sq, 'Translation': (0.0, 0.0, 0.506)}).outputs[0]
    stickers = []
    for f, rot in enumerate(((0.0, HALF_PI, 0.0), (0.0, -HALF_PI, 0.0), (-HALF_PI, 0.0, 0.0), (HALF_PI, 0.0, 0.0),
                             (0.0, 0.0, 0.0), (math.pi, 0.0, 0.0))):
        s = nb.node('GeometryNodeTransform', {'Geometry': sq, 'Rotation': nb.node(
            'FunctionNodeEulerToRotation', {'Euler': rot}).outputs[0]}).outputs[0]
        stickers.append(nb.store(s, 'mxc_f', float(f), domain='FACE'))
    return _join(nb, body, *stickers)


def build_beat_cube():
    """v47: a cube puzzle that plays the beat - 27 cubelets on a lattice; on every beat one slice (an axis, a layer,
    a way round, picked by the cycle's hash) turns a quarter, eased over the first Ease of the beat. A cycle is 2 x
    Moves beats: the first Moves scramble it, the next undo them in reverse, so it comes back whole at the end of
    every cycle (its downbeat with Moves 4 in 4/4: every other bar) and flashes; the stickers glow with the band of
    the height they're at, the turning slice brighter."""
    t = new_tree('MX BeatCube')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum whose bands light the stickers (the lows at the '
          'bottom)')
    g.inp('Low Band', 'FLOAT', 1.0, 0.0, 511.0, key='BandLo')
    g.inp('High Band', 'FLOAT', 40.0, 0.0, 511.0, key='BandHi')
    g.inp('Curve', 'FLOAT', 1.4, 0.2, 6.0)
    g.panel('Cube')
    g.inp('Size', 'FLOAT', 0.6, 0.01, 50.0, subtype='DISTANCE', description='A cubelet (the cube three of them across)')
    g.inp('Gap', 'FLOAT', 0.05, 0.0, 0.5, subtype='FACTOR', description='The gap between the cubelets')
    g.inp('Round', 'FLOAT', 0.1, 0.0, 0.5, subtype='FACTOR', description='How rounded a cubelet\'s edges are')
    g.inp('Height', 'FLOAT', 1.5, -50.0, 50.0, subtype='DISTANCE')
    g.inp('Spin', 'FLOAT', 0.03, -8.0, 8.0, description='How fast the whole cube turns (turns a bar)')
    g.inp('Tilt', 'FLOAT', 0.5, -1.6, 1.6, subtype='ANGLE', description='How far it leans toward you (its top in view)')
    g.panel('Moves')
    g.inp('Moves', 'INT', 4, 1, MAX_MOVES, description='Moves a scramble (then the same undone, so the cube comes back '
          'whole every 2 x Moves beats: with 4, every other bar)')
    g.inp('Ease', 'FLOAT', 0.35, 0.01, 1.0, subtype='FACTOR', description='The share of a beat a turn takes')
    g.inp('Snap', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='v48: 0 a turn easing in and out over its '
          'share of the beat; 1 it starts at full speed on the beat and settles (on the beat to the eye)')
    g.inp('Middle Slices', 'BOOL', False, key='Middles', description='The middle slices turn too (else only the outer '
          'ones, as a hand would)')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.panel('Light')
    g.inp('Sticker Glow', 'FLOAT', 0.45, 0.0, 20.0, key='StickerGlow', description='How bright a sticker is with its '
          'band')
    g.inp('Turn Glow', 'FLOAT', 0.7, 0.0, 20.0, key='TurnGlow', description='How bright the turning slice is')
    g.inp('Solved Flash', 'FLOAT', 1.6, 0.0, 50.0, key='SolvedFlash', description='How bright it flashes as it comes '
          'back whole')
    g.inp('Kick Burst', 'FLOAT', 0.08, 0.0, 2.0, subtype='FACTOR', key='Burst', description='How far the cubelets '
          'part on the kick (a share of a cubelet)')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.inp('Beat Flash', 'FLOAT', 0.0, 0.0, 20.0, key='BeatFlash', description='v48: every sticker flashing on each '
          'beat as its turn starts, fading before the next (the downbeat brighter)')
    g.inp('Flash Decay', 'FLOAT', 5.0, 0.0, 40.0, key='FlashDecay')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The cube (Beat Cube surface: black plastic, six sticker colours)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    seed = g.socket('Seed')
    kick_now = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    bar = _smooth(nb, C, 'ch_bar')
    bt = _beat_clock(nb, C, bar, g.socket('Ease'))
    Mv = nb.clamp(nb.math('ROUND', g.socket('Moves')), 1.0, float(MAX_MOVES))
    cyc_len = nb.mul(Mv, 2.0)
    cyc = nb.math('FLOOR', nb.div(bt['count'], cyc_len))
    step = nb.sub(bt['count'], nb.mul(cyc, cyc_len))                  # (the beat of the cycle, 0 ... 2 Moves - 1)
    # (v48: Snap - from the smoothstep to 1 - (1 - x)^3 over the same share of the beat: full speed on the beat)
    xs = nb.clamp(nb.div(bt['phase'], nb.math('MAXIMUM', g.socket('Ease'), 0.01)), 0.0, 1.0)
    oms = nb.sub(1.0, xs)
    e = nb.mixf(g.socket('Snap'), bt['ease'], nb.sub(1.0, nb.mul(nb.mul(oms, oms), oms)))
    bflash = nb.mul(nb.math('EXPONENT', nb.mul(bt['phase'], nb.mul(g.socket('FlashDecay'), -1.0))),
                    nb.madd(bt['down'], 0.6, 1.0))
    nb.next_col()
    pts = nb.node('GeometryNodePoints', {'Count': 27, 'Radius': 0.01}).outputs[0]
    ci = nb.index()
    cz = nb.math('FLOOR', nb.div(ci, 9.0))
    cy = nb.math('FLOOR', nb.div(nb.sub(ci, nb.mul(cz, 9.0)), 3.0))
    cx = nb.sub(nb.sub(ci, nb.mul(cz, 9.0)), nb.mul(cy, 3.0))
    pts = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Position': nb.xyz(
        nb.sub(cx, 1.0), nb.sub(cy, 1.0), nb.sub(cz, 1.0))}).outputs[0]
    piece = _cubelet(nb, nb.math('MAXIMUM', nb.mul(g.socket('Round'), 1.0), 0.001))
    inst = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': piece, 'Scale': nb.sub(
        1.0, g.socket('Gap'))}).outputs[0]
    inst = nb.store(inst, 'mxc_home', nb.position(), data_type='FLOAT_VECTOR', domain='INSTANCE')
    inst = nb.store(inst, 'mxc_mv', 0.0, domain='INSTANCE')
    nb.next_col()
    # ---- the moves, one a beat: stage k turns by its share of a quarter (all of it once its beat is past, the ease
    # on its beat, none before); the second half undoes the first in reverse
    for k in range(2 * MAX_MOVES):
        scr = nb.compare('LESS_THAN', float(k), Mv)                   # (a scramble move, else an undo)
        m = nb.mixf(scr, nb.sub(nb.sub(cyc_len, 1.0), float(k)), float(k))
        ident = nb.float_to_int(nb.add(nb.mul(cyc, 16.0), m), 'ROUND')
        a = nb.math('MINIMUM', nb.math('FLOOR', nb.mul(_rand(nb, 0.0, 1.0, ident, nb.add(seed, 11)), 3.0)), 2.0)
        rl = _rand(nb, 0.0, 1.0, ident, nb.add(seed, 12))
        l_any = nb.sub(nb.math('MINIMUM', nb.math('FLOOR', nb.mul(rl, 3.0)), 2.0), 1.0)
        l_out = nb.sub(nb.mul(nb.compare('GREATER_THAN', rl, 0.5), 2.0), 1.0)
        lay = nb.mixf(g.socket('Middles'), l_out, l_any)
        dsign = nb.sub(nb.mul(nb.compare('GREATER_THAN', _rand(nb, 0.0, 1.0, ident, nb.add(seed, 13)), 0.5), 2.0),
                       1.0)
        dsign = nb.mul(dsign, nb.sub(nb.mul(scr, 2.0), 1.0))
        amount = nb.mul(nb.clamp(nb.sub(nb.add(step, e), float(k)), 0.0, 1.0),
                        nb.compare('LESS_THAN', float(k), cyc_len))
        axis = nb.xyz(nb.sub(1.0, nb.math('MINIMUM', nb.math('ABSOLUTE', a), 1.0)),
                      nb.sub(1.0, nb.math('MINIMUM', nb.math('ABSOLUTE', nb.sub(a, 1.0)), 1.0)),
                      nb.sub(1.0, nb.math('MINIMUM', nb.math('ABSOLUTE', nb.sub(a, 2.0)), 1.0)))
        sel = nb.compare('LESS_THAN', nb.math('ABSOLUTE', nb.sub(nb.vmath('DOT_PRODUCT', nb.position(), axis), lay)),
                         0.5)
        now_k = nb.compare('LESS_THAN', nb.math('ABSOLUTE', nb.sub(step, float(k))), 0.5)
        inst = nb.store(inst, 'mxc_mv', nb.add(nb.named('mxc_mv'), nb.mul(sel, now_k)), domain='INSTANCE')
        rot = nb.node('FunctionNodeAxisAngleToRotation', {'Axis': axis, 'Angle': nb.mul(nb.mul(dsign, amount),
                                                                                         HALF_PI)}).outputs[0]
        inst = nb.node('GeometryNodeRotateInstances', {'Instances': inst, 'Selection': sel, 'Rotation': rot,
                                                       'Pivot Point': (0.0, 0.0, 0.0), 'Local Space': False}
                       ).outputs[0]
        if k % 4 == 3:
            nb.next_col()
    # ---- the kick parting them a little; then real cubelets, the stickers inside the cube taken away
    inst = nb.node('GeometryNodeSetPosition', {'Geometry': inst, 'Position': nb.vmath(
        'SCALE', nb.position(), scale=nb.madd(kick_now, g.socket('Burst'), 1.0))}).outputs[0]
    geo = nb.node('GeometryNodeRealizeInstances', {'Geometry': inst}).outputs[0]
    f = nb.named('mxc_f')
    fa = nb.math('FLOOR', nb.div(nb.math('MAXIMUM', f, 0.0), 2.0))
    fsign = nb.sub(1.0, nb.mul(nb.sub(nb.math('MAXIMUM', f, 0.0), nb.mul(fa, 2.0)), 2.0))
    fax = nb.xyz(nb.sub(1.0, nb.math('MINIMUM', fa, 1.0)),
                 nb.sub(1.0, nb.math('MINIMUM', nb.math('ABSOLUTE', nb.sub(fa, 1.0)), 1.0)),
                 nb.math('MINIMUM', nb.math('MAXIMUM', nb.sub(fa, 1.0), 0.0), 1.0))
    outer = nb.compare('GREATER_THAN', nb.mul(nb.vmath('DOT_PRODUCT', nb.named('mxc_home', 'FLOAT_VECTOR'), fax),
                                              fsign), 0.5)
    inner_st = nb.mul(nb.compare('GREATER_THAN', f, -0.5), nb.compare('LESS_THAN', outer, 0.5))
    geo = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'FACE'}, inputs={
        'Geometry': geo, 'Selection': nb.compare('GREATER_THAN', inner_st, 0.5)}).outputs[0]
    is_st = nb.compare('GREATER_THAN', nb.named('mxc_f'), -0.5)
    _gx, _gy, gz = nb.sep(nb.position())
    band = nb.mixf(nb.clamp(nb.div(nb.add(gz, 1.5), 3.0), 0.0, 1.0), g.socket('BandLo'), g.socket('BandHi'))
    lvl = nb.math('POWER', nb.math('MAXIMUM', C.spec_at(src, C.frame, band), 0.0), g.socket('Curve'))
    # (the flash as it comes back whole: beats since the last undo settled - on the cycle's last beat once its ease
    # is through, and on into the next cycle's first)
    ez = nb.math('MAXIMUM', g.socket('Ease'), 0.01)
    last = nb.compare('LESS_THAN', nb.math('ABSOLUTE', nb.sub(step, nb.sub(cyc_len, 1.0))), 0.5)
    first = nb.compare('LESS_THAN', step, 0.5)
    since = nb.mixf(last, nb.mixf(first, 99.0, nb.add(nb.sub(1.0, ez), bt['phase'])), nb.sub(bt['phase'], ez))
    solved = nb.mul(nb.math('EXPONENT', nb.mul(nb.math('MAXIMUM', since, 0.0), -3.0)),
                    nb.compare('GREATER_EQUAL', since, 0.0))
    geo = nb.store(geo, 'mx_part', is_st)
    geo = nb.store(geo, 'mx_val', nb.named('mxc_f'))
    geo = nb.store(geo, 'mx_u', nb.div(nb.math('MAXIMUM', nb.named('mxc_f'), 0.0), 5.0))
    geo = nb.store(geo, 'mx_lvl', nb.mul(nb.mul(lvl, g.socket('StickerGlow')), is_st))
    geo = nb.store(geo, 'mx_hit', nb.madd(nb.mul(g.socket('BeatFlash'), is_st), bflash, nb.madd(
        nb.mul(nb.math('MINIMUM', nb.named('mxc_mv'), 1.0), g.socket('TurnGlow')), nb.sub(1.0, nb.mul(e, 0.6)),
        nb.mul(solved, g.socket('SolvedFlash')))))
    geo = nb.store(geo, 'mx_age', e)
    # ---- shown: turning slowly, leaning toward you, a cubelet Size across
    spin = nb.madd(nb.mul(bar, g.socket('Spin')), TAU, math.pi / 4.0)
    geo = nb.node('GeometryNodeTransform', {'Geometry': geo, 'Rotation': nb.node(
        'FunctionNodeEulerToRotation', {'Euler': nb.xyz(0.0, 0.0, spin)}).outputs[0]}).outputs[0]
    geo = nb.node('GeometryNodeTransform', {'Geometry': geo, 'Rotation': nb.node(
        'FunctionNodeEulerToRotation', {'Euler': nb.xyz(g.socket('Tilt'), 0.0, 0.0)}).outputs[0],
        'Scale': nb.xyz(g.socket('Size'), g.socket('Size'), g.socket('Size'))}).outputs[0]
    geo = nb.node('GeometryNodeTransform', {'Geometry': geo, 'Translation': nb.xyz(0.0, 0.0, g.socket('Height'))}
                  ).outputs[0]
    geo = nb.store(nb.store(geo, 'mx_glow', drop), 'mx_kick', kick_now)
    geo = _remove(nb, geo, 'mxc_f', 'mxc_home', 'mxc_mv')
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    t['mx_version'] = V47_CHANGED['MX BeatCube']
    return t


# ------------------------------------------------------------------------------------ MX SpeakerWall
# (a cone's profile, as a share of its radius: the dust cap to r 0.24, the cone to 0.84, the surround's roll to 0.97,
# the basket's rim to 1 - its depth into the cabinet at each)
CAP_R, SURR_R, RIM_R = 0.24, 0.84, 0.97
CAP_D, CAP_H, SURR_H = 0.33, 0.09, 0.045
GAP = 0.008                                 # (half the gap between two baffles, two cabinets)


def _cone_depth(nb, r):
    """How deep a cone sits at r (a share of its radius) into its cabinet, and how much of its throw moves it."""
    cap = nb.sub(CAP_D, nb.mul(CAP_H, nb.math('SQRT', nb.math('MAXIMUM', nb.sub(1.0, nb.mul(
        nb.div(r, CAP_R), nb.div(r, CAP_R))), 0.0))))
    cone = nb.mul(CAP_D, nb.math('POWER', nb.clamp(nb.sub(1.0, nb.div(nb.sub(r, CAP_R), SURR_R - CAP_R)), 0.0, 1.0),
                                 1.15))
    sw = nb.clamp(nb.div(nb.sub(r, SURR_R), RIM_R - SURR_R), 0.0, 1.0)
    roll = nb.mul(nb.math('SINE', nb.mul(sw, math.pi)), -SURR_H)
    d = nb.mixf(nb.compare('GREATER_THAN', r, CAP_R), cap, cone)
    d = nb.mixf(nb.compare('GREATER_THAN', r, SURR_R), d, roll)
    d = nb.mixf(nb.compare('GREATER_THAN', r, RIM_R), d, 0.0)
    move = nb.sub(1.0, nb.mul(nb.sub(1.0, nb.math('COSINE', nb.mul(sw, math.pi))), 0.5))
    return d, move


def _baffle(nb, nseg=12, rings=4):
    """A unit baffle piece: a rectangle (half-sizes from 'mxs_a', 'mxs_b' on its instance) with a round hole (radius
    'mxs_h') at its middle - a polar grid whose outer edge runs round the rectangle (its corners exactly) and inner
    edge round the hole. Returns the grid; its points' places are set after it is realized."""
    grid = nb.node('GeometryNodeMeshGrid', {'Size X': 1.0, 'Size Y': 1.0, 'Vertices X': rings,
                                            'Vertices Y': 4 * nseg + 1}).outputs['Mesh']
    gx, gy, _gz = nb.sep(nb.position())
    grid = nb.store(grid, 'mxs_s', nb.add(gx, 0.5))
    return nb.store(grid, 'mxs_v', nb.add(gy, 0.5))


def build_speaker_wall():
    """v47: a wall of speaker cabinets the music plays: a row of subs at the bottom, each cone thrown out on every
    kick (the kick's own envelope: out on the hit, back over its release) and with the bass; above them the mids'
    pairs of cones, one on the voice and one on the rest, fluttering as they play; on top the horns' domes on the
    hats. A ring of light round every cone flashes on the beat (brighter on the downbeat), and every kick blows a
    ring of dust off each sub - a vortex ring, rolling out into the light, growing, sinking a little, fading."""
    t = new_tree('MX SpeakerWall')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Wall')
    g.inp('Columns', 'INT', 4, 1, 8, description='Cabinets across')
    g.inp('Cabinet Width', 'FLOAT', 1.15, 0.1, 10.0, subtype='DISTANCE', key='CabW')
    g.inp('Sub Height', 'FLOAT', 1.0, 0.1, 10.0, subtype='DISTANCE', key='SubH')
    g.inp('Mid Height', 'FLOAT', 0.72, 0.1, 10.0, subtype='DISTANCE', key='MidH')
    g.inp('Top Height', 'FLOAT', 0.5, 0.1, 10.0, subtype='DISTANCE', key='TopH')
    g.inp('Cabinet Depth', 'FLOAT', 0.75, 0.05, 10.0, subtype='DISTANCE', key='CabD')
    g.inp('Detail', 'INT', 40, 8, 200, description='Rings across a cone (its smoothness)')
    g.panel('Cones')
    g.inp('Sub Throw', 'FLOAT', 0.07, 0.0, 1.0, subtype='DISTANCE', key='SubX', description='How far a sub\'s cone '
          'moves out on a full kick')
    g.inp('Kick', 'FLOAT', 1.0, 0.0, 4.0, description='How much the kick throws the subs')
    g.inp('Bass', 'FLOAT', 0.45, 0.0, 4.0, description='How much the bass\'s level holds them out')
    g.inp('Mid Throw', 'FLOAT', 0.03, 0.0, 1.0, subtype='DISTANCE', key='MidX')
    g.inp('Flutter', 'FLOAT', 0.35, 0.0, 2.0, subtype='FACTOR', description='How much the mids flutter as they play')
    g.inp('Tweeter Throw', 'FLOAT', 0.01, 0.0, 0.2, subtype='DISTANCE', key='TwX')
    g.panel('Dust')
    g.inp('Dust', 'INT', 420, 0, 4000, description='Grains in the ring a kick blows off each sub')
    g.inp('Ring Speed', 'FLOAT', 3.2, 0.0, 50.0, key='DustV', description='How fast the ring rolls out (metres a '
          'second, on a full kick)')
    g.inp('Dust Life', 'FLOAT', 1.2, 0.05, 10.0, key='DustLife', description='Seconds a ring rolls before it is gone')
    g.inp('Dust Size', 'FLOAT', 0.0065, 0.0005, 0.2, subtype='DISTANCE', key='DustR')
    g.inp('Drag', 'FLOAT', 1.3, 0.0, 30.0, description='How fast the air slows it')
    g.inp('Growth', 'FLOAT', 1.2, 0.0, 10.0, description='How much wider the ring grows as it goes (x the cone)')
    g.inp('Roll', 'FLOAT', 5.0, -50.0, 50.0, description='How fast the ring rolls round its core (radians a second)')
    g.inp('Fall', 'FLOAT', 0.3, -10.0, 10.0, description='How fast it sinks (metres a second a second)')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.panel('Light')
    g.inp('Ring Glow', 'FLOAT', 2.0, 0.0, 50.0, key='RingGlow', description='How bright the ring round each cone '
          'flashes on the beat')
    g.inp('Ring Decay', 'FLOAT', 5.0, 0.1, 50.0, key='RingDecay', description='How fast a ring\'s flash fades')
    g.inp('Downbeat', 'FLOAT', 0.8, 0.0, 10.0, key='RingDown', description='How much brighter on the bar\'s first beat')
    g.inp('Rest Glow', 'FLOAT', 0.06, 0.0, 10.0, key='RingRest', description='The rings between the beats')
    g.inp('Dust Glow', 'FLOAT', 0.08, 0.0, 20.0, key='DustGlow')
    g.inp('Floor', 'BOOL', True, description='The stage the wall stands on')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The wall (Speaker surface: black cabinets, paper cones, rubber '
          'surrounds, steel rims)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    fps = nb.math('MAXIMUM', g.socket('FPS'), 1.0)
    cols = nb.math('MAXIMUM', g.socket('Columns'), 1.0)
    W = g.socket('CabW')
    Hs, Hm, Ht = g.socket('SubH'), g.socket('MidH'), g.socket('TopH')
    seed = g.socket('Seed')
    kick_now = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    bt = _beat_clock(nb, C, _smooth(nb, C, 'ch_bar'), 0.25)
    ring = nb.madd(nb.mul(nb.math('EXPONENT', nb.mul(bt['phase'], nb.mul(g.socket('RingDecay'), -1.0))),
                          nb.madd(bt['down'], g.socket('RingDown'), 1.0)), g.socket('RingGlow'), g.socket('RingRest'))
    sub_x = nb.mul(g.socket('SubX'), nb.clamp(nb.add(nb.mul(nb.clamp(_smooth(nb, C, 'ch_kick'), 0.0, 1.0),
                                                            g.socket('Kick')),
                                                     nb.mul(nb.clamp(_smooth(nb, C, 'ch_bass'), 0.0, 1.0),
                                                            g.socket('Bass'))), 0.0, 1.3))
    fl_i = nb.float_to_int(nb.math('FLOOR', C.frame), 'FLOOR')

    def mid_x(ch, hit, sd):
        lv = nb.clamp(_smooth(nb, C, ch), 0.0, 1.0)
        flut = nb.mul(_rand(nb, -1.0, 1.0, fl_i, nb.add(seed, sd)), nb.mul(lv, g.socket('Flutter')))
        return nb.mul(g.socket('MidX'), nb.clamp(nb.add(nb.add(nb.mul(lv, 0.75), nb.mul(
            nb.clamp(_smooth(nb, C, hit), 0.0, 1.0), 0.5)), flut), -0.5, 1.3))
    mid_v = mid_x('ch_vocals', 'ch_vocals_gate', 41)
    mid_o = mid_x('ch_other', 'ch_other_hit', 42)
    tw_x = nb.mul(g.socket('TwX'), nb.clamp(_smooth(nb, C, 'ch_hats'), 0.0, 1.0))
    x0 = nb.mul(nb.mul(nb.sub(cols, 1.0), W), -0.5)
    nb.next_col()
    # ---- the cones' places: (x, z) of each, its radius, its row (0 subs, 1 mids, 2 the horns' domes), its throw
    nsub = cols
    nmid = nb.mul(cols, 2.0)
    ncone = nb.add(nsub, nmid)
    cp = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(ncone, 'ROUND'), 'Radius': 0.01}).outputs[0]
    k = nb.index()
    is_mid = nb.compare('GREATER_EQUAL', k, nsub)
    km = nb.sub(k, nsub)
    col_m = nb.math('FLOOR', nb.div(km, 2.0))
    side_m = nb.sub(km, nb.mul(col_m, 2.0))
    cxs = nb.madd(k, W, x0)
    cxm = nb.add(nb.madd(col_m, W, x0), nb.mul(nb.sub(side_m, 0.5), nb.mul(W, 0.5)))
    R_s = nb.mul(nb.math('MINIMUM', W, Hs), 0.4)
    R_m = nb.mul(nb.math('MINIMUM', nb.mul(W, 0.5), Hm), 0.4)
    cp = nb.node('GeometryNodeSetPosition', {'Geometry': cp, 'Position': nb.xyz(
        nb.mixf(is_mid, cxs, cxm), 0.0, nb.mixf(is_mid, nb.mul(Hs, 0.5), nb.add(Hs, nb.mul(Hm, 0.5))))}).outputs[0]
    cp = nb.store(cp, 'mxs_R', nb.mixf(is_mid, R_s, R_m))
    cp = nb.store(cp, 'mxs_row', is_mid)
    cp = nb.store(cp, 'mxs_x', nb.mixf(is_mid, sub_x, nb.mixf(side_m, mid_v, mid_o)))
    cp = nb.store(cp, 'mxs_a', nb.sub(nb.mixf(is_mid, nb.mul(W, 0.5), nb.mul(W, 0.25)), GAP))
    cp = nb.store(cp, 'mxs_b', nb.sub(nb.mixf(is_mid, nb.mul(Hs, 0.5), nb.mul(Hm, 0.5)), GAP))
    cp = nb.store(cp, 'mxs_h', nb.mul(nb.named('mxs_R'), 0.985))
    cp = nb.store(cp, 'mxs_c', nb.position(), data_type='FLOAT_VECTOR')
    # ---- the horns on top: a round horn a cabinet, its dome at the throat on the hats
    hp = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(cols, 'ROUND'), 'Radius': 0.01}).outputs[0]
    hp = nb.node('GeometryNodeSetPosition', {'Geometry': hp, 'Position': nb.xyz(
        nb.madd(nb.index(), W, x0), 0.0, nb.add(nb.add(Hs, Hm), nb.mul(Ht, 0.5)))}).outputs[0]
    R_h = nb.mul(nb.math('MINIMUM', W, Ht), 0.42)
    hp = nb.store(hp, 'mxs_R', R_h)
    hp = nb.store(hp, 'mxs_row', 2.0)
    hp = nb.store(hp, 'mxs_a', nb.sub(nb.mul(W, 0.5), GAP))
    hp = nb.store(hp, 'mxs_b', nb.sub(nb.mul(Ht, 0.5), GAP))
    hp = nb.store(hp, 'mxs_h', nb.mul(R_h, 0.985))
    hp = nb.store(hp, 'mxs_c', nb.position(), data_type='FLOAT_VECTOR')
    nb.next_col()
    # ---- the cones: a polar grid on each place, realized, then set from (r, angle) - the profile, less the throw
    nr = nb.math('MAXIMUM', g.socket('Detail'), 8.0)
    cg = nb.node('GeometryNodeMeshGrid', {'Size X': 1.0, 'Size Y': 1.0, 'Vertices X': nb.float_to_int(nr, 'ROUND'),
                                          'Vertices Y': 97}).outputs['Mesh']
    gx, gy, _gz = nb.sep(nb.position())
    cg = nb.store(cg, 'mxs_r', nb.add(gx, 0.5))
    cg = nb.store(cg, 'mxs_th', nb.mul(nb.add(gy, 0.5), TAU))
    cones = nb.node('GeometryNodeInstanceOnPoints', {'Points': cp, 'Instance': cg}).outputs[0]
    cones = nb.node('GeometryNodeRealizeInstances', {'Geometry': cones}).outputs[0]
    r = nb.named('mxs_r')
    th = nb.named('mxs_th')
    Rc = nb.named('mxs_R')
    dep, move = _cone_depth(nb, r)
    cones = nb.node('GeometryNodeSetPosition', {'Geometry': cones, 'Position': nb.vmath('ADD', nb.named(
        'mxs_c', 'FLOAT_VECTOR'), nb.xyz(nb.mul(nb.mul(r, Rc), nb.math('COSINE', th)), nb.sub(
            nb.mul(dep, Rc), nb.mul(nb.named('mxs_x'), move)), nb.mul(nb.mul(r, Rc), nb.math('SINE', th))))}
        ).outputs[0]
    cones = nb.node('GeometryNodeMergeByDistance', {'Geometry': cones, 'Distance': 0.0001}).outputs[0]
    cones = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': cones, 'Shade Smooth': True}).outputs[0]
    cones = _parts(nb, cones, 1, u=r, val=nb.named('mxs_row'), hit=0.0, lvl=0.0, age=0.0)
    # (the horns: a flared round horn into each top cabinet, a dome at its throat)
    horn = nb.node('GeometryNodeMeshCone', {'Vertices': 48, 'Side Segments': 6, 'Radius Top': 0.22,
                                            'Radius Bottom': 1.0, 'Depth': 0.9}).outputs['Mesh']
    horn = nb.node('GeometryNodeTransform', {'Geometry': horn, 'Rotation': nb.node(          # (a cone runs from 0 up
        'FunctionNodeEulerToRotation', {'Euler': (-HALF_PI, 0.0, 0.0)}).outputs[0]}).outputs[0]   # to its depth: y here)
    horns = nb.node('GeometryNodeInstanceOnPoints', {'Points': hp, 'Instance': horn, 'Scale': nb.named('mxs_R')}
                    ).outputs[0]
    horns = nb.node('GeometryNodeRealizeInstances', {'Geometry': horns}).outputs[0]
    horns = _parts(nb, horns, 1, u=0.99, val=2.0, hit=0.0, lvl=0.0, age=0.0)
    dome = nb.node('GeometryNodeMeshUVSphere', {'Segments': 24, 'Rings': 12, 'Radius': 1.0}).outputs['Mesh']
    domes = nb.node('GeometryNodeInstanceOnPoints', {'Points': hp, 'Instance': dome, 'Scale': nb.mul(
        nb.named('mxs_R'), 0.2)}).outputs[0]
    domes = nb.node('GeometryNodeTranslateInstances', {'Instances': domes, 'Translation': nb.xyz(
        0.0, nb.sub(nb.mul(nb.named('mxs_R'), 0.85), tw_x), 0.0)}).outputs[0]
    domes = nb.node('GeometryNodeRealizeInstances', {'Geometry': domes}).outputs[0]
    domes = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': domes, 'Shade Smooth': True}).outputs[0]
    domes = _parts(nb, domes, 1, u=0.1, val=2.0, hit=0.0, lvl=0.0, age=0.0)
    nb.next_col()
    # ---- the baffles: each cone's (and horn's) piece of the front, a round hole in a rectangle
    bf = _baffle(nb)
    bafs = nb.node('GeometryNodeInstanceOnPoints', {'Points': _join(nb, cp, hp), 'Instance': bf}).outputs[0]
    bafs = nb.node('GeometryNodeRealizeInstances', {'Geometry': bafs}).outputs[0]
    sv = nb.mul(nb.named('mxs_v'), 4.0)
    side = nb.math('MINIMUM', nb.math('FLOOR', sv), 3.0)
    fs = nb.sub(sv, side)
    A, B = nb.named('mxs_a'), nb.named('mxs_b')
    # (the rectangle's edge, round from (a, -b): the right side up, the top leftward, the left down, the bottom back)
    ex = nb.index_switch(nb.float_to_int(side, 'ROUND'), [A, nb.mul(A, nb.sub(1.0, nb.mul(fs, 2.0))),
                                                          nb.mul(A, -1.0), nb.mul(A, nb.sub(nb.mul(fs, 2.0), 1.0))])
    ez = nb.index_switch(nb.float_to_int(side, 'ROUND'), [nb.mul(B, nb.sub(nb.mul(fs, 2.0), 1.0)), B,
                                                          nb.mul(B, nb.sub(1.0, nb.mul(fs, 2.0))), nb.mul(B, -1.0)])
    el = nb.math('MAXIMUM', _len_xy(nb, ex, ez), 0.0001)
    hx = nb.mul(nb.div(ex, el), nb.named('mxs_h'))
    hz = nb.mul(nb.div(ez, el), nb.named('mxs_h'))
    ss = nb.named('mxs_s')
    bafs = nb.node('GeometryNodeSetPosition', {'Geometry': bafs, 'Position': nb.vmath('ADD', nb.named(
        'mxs_c', 'FLOAT_VECTOR'), nb.xyz(nb.mixf(ss, hx, ex), 0.004, nb.mixf(ss, hz, ez)))}).outputs[0]
    bafs = _parts(nb, bafs, 0, u=0.0, val=0.0, hit=0.0, lvl=0.0, age=0.0)
    # (the cabinets: open boxes behind the baffles)
    cab_n = nb.mul(cols, 3.0)
    cb = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(cab_n, 'ROUND'), 'Radius': 0.01}).outputs[0]
    ck = nb.index()
    crow = nb.math('FLOOR', nb.div(ck, cols))
    ccol = nb.sub(ck, nb.mul(crow, cols))
    chh = nb.index_switch(nb.float_to_int(crow, 'ROUND'), [Hs, Hm, Ht])
    cz0 = nb.index_switch(nb.float_to_int(crow, 'ROUND'), [0.0, Hs, nb.add(Hs, Hm)])
    D = g.socket('CabD')
    cb = nb.node('GeometryNodeSetPosition', {'Geometry': cb, 'Position': nb.xyz(
        nb.madd(ccol, W, x0), nb.add(nb.mul(D, 0.5), 0.004), nb.add(cz0, nb.mul(chh, 0.5)))}).outputs[0]
    box = nb.node('GeometryNodeMeshCube', {'Size': (1.0, 1.0, 1.0)}).outputs['Mesh']
    _nx, ny, _nz = nb.sep(nb.node('GeometryNodeInputNormal').outputs[0])
    box = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'FACE'}, inputs={
        'Geometry': box, 'Selection': nb.compare('LESS_THAN', ny, -0.5)}).outputs[0]
    cabs = nb.node('GeometryNodeInstanceOnPoints', {'Points': cb, 'Instance': box, 'Scale': nb.xyz(
        nb.sub(W, 2.0 * GAP), D, nb.sub(chh, 2.0 * GAP))}).outputs[0]
    cabs = nb.node('GeometryNodeRealizeInstances', {'Geometry': cabs}).outputs[0]
    cabs = _parts(nb, cabs, 0, u=0.0, val=0.0, hit=0.0, lvl=0.0, age=0.0)
    nb.next_col()
    # ---- the rings of light round each cone (and horn), on the beat
    rc = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 64, 'Radius': 1.0}).outputs['Curve']
    rc = nb.node('GeometryNodeTransform', {'Geometry': rc, 'Rotation': nb.node(
        'FunctionNodeEulerToRotation', {'Euler': (HALF_PI, 0.0, 0.0)}).outputs[0]}).outputs[0]
    rm = _tube(nb, rc, 0.016, res=6)
    rings = nb.node('GeometryNodeInstanceOnPoints', {'Points': _join(nb, cp, hp), 'Instance': rm, 'Scale': nb.mul(
        nb.named('mxs_R'), 1.045)}).outputs[0]
    rings = nb.node('GeometryNodeTranslateInstances', {'Instances': rings, 'Translation': (0.0, -0.006, 0.0)}
                    ).outputs[0]
    rings = nb.node('GeometryNodeRealizeInstances', {'Geometry': rings}).outputs[0]
    rings = _parts(nb, rings, 3, u=nb.clamp(nb.div(nb.named('mxs_row'), 2.0), 0.0, 1.0), hit=ring, lvl=0.0, val=0.0,
                   age=0.0)
    nb.next_col()
    # ---- the dust: every kick of the last Dust Life seconds blows a ring of it off each sub - a vortex ring, as an
    # air cannon's: rolling out from in front of the cone, growing wider and slower, sinking a little, fading
    life = nb.math('MAXIMUM', g.socket('DustLife'), 0.05)
    kicks = _hits_near(nb, C, _onset(nb, C, 'kick'), nb.mul(nb.mul(life, fps), -1.0), 0.0, name='mxs_f')
    nk = _count(nb, kicks)
    per = nb.mul(g.socket('Dust'), cols)
    dp = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nb.mul(nk, per), 'ROUND'), 'Radius': 0.01}
                 ).outputs[0]
    di = nb.index()
    dh = nb.math('FLOOR', nb.div(di, nb.math('MAXIMUM', per, 1.0)))
    dq = nb.sub(di, nb.mul(dh, per))
    dc = nb.math('FLOOR', nb.div(dq, nb.math('MAXIMUM', g.socket('Dust'), 1.0)))
    fh = nb.sample_index(kicks, nb.named('mxs_f'), nb.float_to_int(dh, 'ROUND'))
    dp = nb.store(dp, 'mxs_f', fh)
    dp = nb.store(dp, 'mxs_q', dq)
    dp = nb.store(dp, 'mxs_c2', dc)
    q = nb.float_to_int(nb.named('mxs_q'), 'ROUND')
    fhv = nb.named('mxs_f')
    dc = nb.named('mxs_c2')
    kseed = nb.float_to_int(nb.mul(fhv, 16.0), 'ROUND')

    def drand(lo, hi, k):
        return _rand(nb, lo, hi, q, nb.add(nb.add(kseed, seed), k))
    hard = nb.clamp(C.chan_at('ch_kick', fhv), 0.3, 1.0)
    tau = nb.math('MAXIMUM', nb.div(nb.sub(C.frame, fhv), fps), 0.0)
    cd = nb.math('MAXIMUM', g.socket('Drag'), 0.001)
    out = nb.mul(nb.mul(nb.mul(g.socket('DustV'), hard), drand(0.85, 1.15, 4)),
                 nb.div(nb.sub(1.0, nb.math('EXPONENT', nb.mul(nb.mul(cd, tau), -1.0))), cd))
    grow = nb.sub(1.0, nb.math('EXPONENT', nb.mul(tau, -1.5)))
    Rr = nb.mul(R_s, nb.madd(grow, g.socket('Growth'), 0.75))                 # (the ring, round the cone's axis)
    rt = nb.mul(nb.mul(R_s, nb.madd(nb.sub(1.0, nb.math('EXPONENT', nb.mul(tau, -2.0))), 0.25, 0.1)),
                drand(0.55, 1.0, 3))                                          # (round its core)
    phi = drand(0.0, TAU, 2)
    psi = nb.sub(drand(0.0, TAU, 1), nb.mul(g.socket('Roll'), tau))          # (rolling: in on the inside, out)
    rad = nb.madd(rt, nb.math('COSINE', psi), Rr)
    dpos = nb.xyz(nb.madd(rad, nb.math('COSINE', phi), nb.madd(dc, W, x0)),
                  nb.sub(nb.mul(g.socket('SubX'), -0.8), nb.madd(rt, nb.math('SINE', psi), out)),
                  nb.sub(nb.madd(rad, nb.math('SINE', phi), nb.mul(Hs, 0.5)),
                         nb.mul(nb.mul(nb.mul(tau, tau), g.socket('Fall')), 0.5)))
    dp = nb.node('GeometryNodeSetPosition', {'Geometry': dp, 'Position': dpos}).outputs[0]
    fl_ = nb.clamp(nb.sub(1.0, nb.div(tau, life)), 0.0, 1.0)
    fade = nb.mul(nb.mul(fl_, fl_), nb.clamp(nb.mul(tau, 20.0), 0.0, 1.0))
    grain = nb.node('GeometryNodeMeshCone', {'Vertices': 3, 'Radius Top': 0.0, 'Radius Bottom': 1.2, 'Depth': 1.5}
                    ).outputs['Mesh']
    dust = nb.node('GeometryNodeInstanceOnPoints', {'Points': dp, 'Instance': grain, 'Scale': nb.mul(nb.mul(
        g.socket('DustR'), drand(0.5, 1.5, 6)), fade), 'Rotation': nb.node(
        'FunctionNodeEulerToRotation', {'Euler': _rand_vec(nb, q, nb.add(nb.add(kseed, seed), 7))}).outputs[0]}).outputs[0]
    dust = nb.node('GeometryNodeRealizeInstances', {'Geometry': dust}).outputs[0]
    dust = _parts(nb, dust, 4, lvl=nb.mul(fade, g.socket('DustGlow')), u=0.0, val=0.0, hit=0.0, age=nb.div(tau, life))
    floor = _parts(nb, _box(nb, nb.xyz(nb.add(nb.mul(cols, W), 6.0), 9.0, 0.04), (0.0, 0.0, -0.02)), 2, u=0.0, val=0.0,
                   hit=0.0, lvl=0.0, age=0.0)
    floor = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'}, inputs={
        'Switch': g.socket('Floor'), 'True': floor}).outputs[0]
    geo = _join(nb, cones, horns, domes, bafs, cabs, rings, dust, floor)
    geo = nb.store(nb.store(geo, 'mx_glow', drop), 'mx_kick', kick_now)
    geo = _remove(nb, geo, 'mxs_R', 'mxs_row', 'mxs_x', 'mxs_a', 'mxs_b', 'mxs_h', 'mxs_c', 'mxs_r', 'mxs_th', 'mxs_s',
                  'mxs_v', 'mxs_f', 'mxs_q', 'mxs_c2')
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    t['mx_version'] = V47_VERSION
    return t


def _len_xy(nb, x, y):
    return nb.math('SQRT', nb.add(nb.mul(x, x), nb.mul(y, y)))


def _rand_vec(nb, ident, seed):
    n = nb.node('FunctionNodeRandomValue', props={'data_type': 'FLOAT_VECTOR'})
    ins = [s for s in n.inputs if s.enabled]
    for s in ins:
        if s.name == 'Min':
            s.default_value = (0.0, 0.0, 0.0)
        elif s.name == 'Max':
            s.default_value = (TAU, TAU, TAU)
        elif s.name == 'ID':
            nb.link(ident, s)
        elif s.name == 'Seed':
            nb.link(seed, s)
    return n.outputs[[s.enabled for s in n.outputs].index(True)]


BUILDERS = {'MX PendulumWave': build_pendulum_wave, 'MX PipeDream': build_pipe_dream, 'MX BeatCube': build_beat_cube,
            'MX SpeakerWall': build_speaker_wall}
for _n, _b in BUILDERS.items():
    _b.version = V47_CHANGED.get(_n, V47_VERSION)
