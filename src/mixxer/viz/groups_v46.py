"""v46: Song Machines, round 18 ("can u continue making new presets") - four more machines, each a thing the music
plays, and a variant of each of the six kept, as geometry-node visualizers. Each reads the baked audio like groups.py's
(MX_DATA_*: plays, scrubs and renders exactly, nothing running at render time) and stores mx_val / mx_age / mx_u /
mx_kick / mx_glow, so it wears any Surface.

  MX WaveTunnel  (Stem Tunnel's variant) A tunnel flown through whose rings are the stems' sound waves: each ring a
                 moment of the song, each quarter of it one stem's waveform round that moment wrapped round the
                 tunnel (the drums, the bass, the vocals, the rest) - a kick a swell, a held note a regular ripple, a
                 hat a fuzz - the song to come ahead, every ring lit as it passes now
  MX LaserKnots  (Sound Knots' variant) Each stem's knot thrown by a laser across a dark hazy room onto a screen: its
                 waveform's phase portrait drawn by a fan of beams from its projector, the fans sweeping on the bar,
                 strobing on the stem's hits
"""
import math

from .groups import SPEC_SOURCES, Ctx, _join, _menu_default, data_inputs
from .groups_art import _rand, _store_all  # noqa: F401
from .groups_v26 import _fpb  # noqa: F401
from .groups_v29b import _at_t, _smooth
from .groups_v30 import _noise
from .groups_v44 import _remove, _set_mat
from .groups_v45 import STEMS, _accumulate, _flux, _len2, _string  # noqa: F401
from .nodes import NB, Iface, new_tree

V46_VERSION = 1
# (v47, round 19: Laser Knots and Ferro Sphere get a Beat panel, the Accretion Disc loses its jets)
V46_CHANGED = {'MX LaserKnots': 2, 'MX FerroSphere': 2, 'MX Horizon': 2}
TAU = 2.0 * math.pi
STEM_NAMES = ('Drums', 'Bass', 'Vocals', 'Other')
WAVE_WINDOW = (24.0, 30.0, 12.0, 12.0)    # ms of each stem's waveform round a ring's moment (a few of its periods)
KNOT_DELAY = (0.5, 2.6, 1.0, 0.9)         # ms (Sound Knots')
KNOT_WINDOW = (8.0, 30.0, 12.0, 12.0)     # ms


def _stem_hit(nb, C, k, ft, vgain=2.0):
    """Stem k's hits at song frame ft (Stem River's): the drums the kick and the snare, the bass its notes, the vocals
    and the rest their spectrum rising (their syllables and stabs: InkPool's flux over 13 bands)."""
    if k == 0:
        return nb.math('MAXIMUM', _at_t(nb, C, 'ch_kick', ft), nb.mul(_at_t(nb, C, 'ch_snare', ft), 0.8))
    if k == 1:
        return _at_t(nb, C, 'ch_bass_hit', ft)
    fl = _flux(nb, C, _string(nb, STEMS[k][1]), ft, 1.0)
    h = nb.clamp(nb.mul(nb.sub(fl, 0.4), vgain), 0.0, 1.0)
    if k == 3:
        h = nb.math('MAXIMUM', h, _at_t(nb, C, 'ch_other_hit', ft))
    return h


def _wave3(nb, C, wname, tq, hs):
    """The waveform at tq, low-passed over three taps hs apart (Sound Knots')."""
    return nb.mul(nb.add(nb.add(C.wave_at(wname, nb.sub(tq, hs)), C.wave_at(wname, nb.add(tq, hs))),
                         nb.mul(C.wave_at(wname, tq), 2.0)), 0.25)


def _beat_clock(nb, C, bar, ease):
    """v47: the beat now - its phase (0 on the beat, to 1 at the next), its count, the bar's quarter (0 - 3: its beat
    in 4/4), 1 on the bar's first beat, and an ease over the first `ease` of each beat (smoothstep, 0 to 1 and held)."""
    beat = _smooth(nb, C, 'ch_beat')
    phase = nb.math('FRACT', beat)
    quarter = nb.math('MINIMUM', nb.math('FLOOR', nb.madd(nb.math('FRACT', bar), 4.0, 0.001)), 3.0)
    e = nb.clamp(nb.div(phase, nb.math('MAXIMUM', ease, 0.01)), 0.0, 1.0)
    return {'phase': phase, 'count': nb.math('FLOOR', beat), 'quarter': quarter,
            'down': nb.sub(1.0, nb.math('MINIMUM', quarter, 1.0)),
            'ease': nb.mul(nb.mul(e, e), nb.madd(e, -2.0, 3.0))}


def _beat_place(nb, count, step, offset):
    """v47: where beat `count` puts a thing, -1 to 1: a Weyl step of the count round a circle (golden steps never
    land twice in the same place), its sine."""
    return nb.math('SINE', nb.madd(nb.math('FRACT', nb.mul(count, step)), TAU, offset))


# ------------------------------------------------------------------------------------ MX WaveTunnel
def build_wave_tunnel():
    t = new_tree('MX WaveTunnel')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Tunnel')
    g.inp('Radius', 'FLOAT', 4.0, 0.1, 100.0, subtype='DISTANCE', description='The tunnel round you')
    g.inp('Seconds Ahead', 'FLOAT', 3.0, 0.2, 30.0, key='Ahead', description='How much of the song to come the tunnel '
          'shows ahead of you')
    g.inp('Seconds Behind', 'FLOAT', 0.4, 0.0, 10.0, key='Behind')
    g.inp('Rings a Second', 'INT', 24, 1, 120, key='RingsPS', description='Rings a second of the song (24: one a frame '
          'at 24 frames a second)')
    g.inp('Speed (m/s)', 'FLOAT', 12.0, 0.1, 500.0, key='LSpeed', description='How fast you fly through it')
    g.inp('Front', 'FLOAT', 1.5, -100.0, 100.0, subtype='DISTANCE', description='Where the ring playing now is, ahead '
          'of you')
    g.inp('Points', 'INT', 96, 8, 1000, description='Points along each stem\'s quarter of a ring')
    g.inp('Twist (turns per 100 m)', 'FLOAT', 0.6, -20.0, 20.0, key='Twist', description='The tunnel turned round as '
          'it goes, so the rings spiral past')
    g.inp('Roll (turns per bar)', 'FLOAT', 0.0, -4.0, 4.0, key='Roll', description='The whole tunnel turning round you '
          'on the bar')
    g.panel('Waves')
    g.inp('Amplitude', 'FLOAT', 1.1, 0.0, 50.0, subtype='DISTANCE', description='How far a wave at its loudest reaches '
          'in from the tunnel wall')
    g.inp('Gain', 'FLOAT', 2.2, 0.0, 50.0, description='The waves before they are soft-limited (higher: quiet stems '
          'reach further, loud ones flatten at the top)')
    g.inp('Smooth (ms)', 'FLOAT', 0.25, 0.0, 10.0, key='Smooth', description='Each waveform averaged over this much '
          'either side (the hiss smoothed out)')
    for k, nm in enumerate(STEM_NAMES):
        g.inp('%s Window (ms)' % nm, 'FLOAT', WAVE_WINDOW[k], 0.5, 1000.0, key='W%d' % k, description='How much of '
              'its waveform round the ring\'s moment its quarter draws (a few of its periods)')
    g.panel('Light')
    g.inp('Thickness', 'FLOAT', 0.022, 0.0005, 1.0, subtype='DISTANCE', description='The rings\' line')
    g.inp('Now Glow', 'FLOAT', 3.0, 0.0, 50.0, key='NowGlow', description='How bright a ring is as it passes now')
    g.inp('Rest', 'FLOAT', 0.35, 0.0, 10.0, description='The glow of the rings to come')
    g.inp('Played', 'FLOAT', 0.5, 0.0, 10.0, description='The glow of the rings played')
    g.inp('Hit Glow', 'FLOAT', 1.6, 0.0, 50.0, key='HitGlow', description='How bright a stem\'s hits light its quarter '
          'of the rings')
    g.inp('Beat Rings', 'FLOAT', 0.8, 0.0, 20.0, key='BeatRings', description='How much brighter the rings on the beat '
          'are')
    g.inp('Loudness', 'FLOAT', 0.6, 0.0, 10.0, description='How much a stem\'s level brightens its quarter')
    g.inp('Fade (m)', 'FLOAT', 26.0, 0.5, 1000.0, subtype='DISTANCE', key='Fade', description='How quickly the far '
          'rings fade into the dark')
    g.inp('Vocal Gain', 'FLOAT', 2.0, 0.0, 50.0, key='VGain', description='How hard the vocals\' and the rest\'s '
          'spectrum rising hits')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The rings (Knots surface: each stem\'s quarter in its own colour)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    fps = nb.math('MAXIMUM', g.socket('FPS'), 1.0)
    now = nb.div(C.frame, fps)
    rps = nb.math('MAXIMUM', g.socket('RingsPS'), 1.0)
    speed = g.socket('LSpeed')
    P = nb.math('MAXIMUM', g.socket('Points'), 4.0)
    bar = _smooth(nb, C, 'ch_bar')
    kick_now = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    nring = nb.add(nb.math('CEIL', nb.mul(nb.add(g.socket('Ahead'), g.socket('Behind')), rps)), 2.0)
    k0 = nb.sub(nb.math('FLOOR', nb.mul(now, rps)), nb.math('CEIL', nb.mul(g.socket('Behind'), rps)))
    hs = nb.div(g.socket('Smooth'), 1000.0)
    R = g.socket('Radius')
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 5, 'Radius': 1.0}).outputs['Curve']
    nb.next_col()
    arcs = []
    for k, (ch, _sp, wv) in enumerate(STEMS):
        wname = _string(nb, wv)
        # (one point a step along the stem's quarter of each ring: ring i at its fixed moment, v 0..1 along the arc)
        pts = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nb.mul(nring, P), 'ROUND'), 'Radius': 0.01}
                      ).outputs[0]
        idx = nb.index()
        i = nb.math('FLOOR', nb.div(idx, P))
        v = nb.div(nb.sub(idx, nb.mul(i, P)), nb.sub(P, 1.0))
        ti = nb.div(nb.add(k0, i), rps)
        pts = nb.store(pts, 'mxw_i', i)
        pts = nb.store(pts, 'mxw_v', v)
        pts = nb.store(pts, 'mxw_t', ti)
        tn, vn = nb.named('mxw_t'), nb.named('mxw_v')
        tw = nb.add(tn, nb.mul(nb.sub(vn, 0.5), nb.div(g.socket('W%d' % k), 1000.0)))
        pts = nb.store(pts, 'mxw_w', _wave3(nb, C, wname, tw, hs))
        w = nb.named('mxw_w')
        # (the wave reaching in from the wall, soft-limited, tapered to the wall at the quarter's ends so the four
        # quarters join; round the tunnel by Stem Tunnel's wrap: the drums upper left, the bass lower left, the
        # vocals lower right, the rest upper right)
        taper = nb.math('SINE', nb.mul(vn, math.pi))
        r = nb.sub(R, nb.mul(nb.mul(g.socket('Amplitude'), nb.math('TANH', nb.mul(w, g.socket('Gain')))), taper))
        y = nb.madd(nb.sub(tn, now), speed, g.socket('Front'))
        ang = nb.add(nb.mul(nb.add(vn, float(k)), math.pi / 2.0), -math.pi)
        ang = nb.add(ang, nb.mul(nb.madd(nb.mul(y, 0.01), g.socket('Twist'), nb.mul(bar, g.socket('Roll'))), TAU))
        pos = nb.xyz(nb.mul(r, nb.math('SINE', ang)), y, nb.mul(nb.mul(r, nb.math('COSINE', ang)), -1.0))
        pts = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Position': pos}).outputs[0]
        # (its light: dim ahead, bright as it passes now, lit behind; the stem's hits at the ring's moment and its
        # level; the rings on the beat brighter; faded far off)
        ago = nb.sub(now, tn)
        dist = nb.math('ABSOLUTE', nb.mul(ago, speed))
        near = nb.math('EXPONENT', nb.mul(dist, -0.45))
        played = nb.compare('GREATER_THAN', ago, 0.0)
        fade = nb.math('EXPONENT', nb.div(nb.mul(dist, -1.0), g.socket('Fade')))
        ft = nb.mul(tn, fps)
        hit = _stem_hit(nb, C, k, ft, g.socket('VGain'))
        lvl = nb.clamp(_at_t(nb, C, ch, ft), 0.0, 1.0)
        bt = _at_t(nb, C, 'ch_beat', ft)
        on_beat = nb.math('EXPONENT', nb.mul(nb.math('ABSOLUTE', nb.sub(bt, nb.math('ROUND', bt))), -14.0))
        base = nb.add(nb.mixf(played, g.socket('Rest'), g.socket('Played')), nb.mul(near, g.socket('NowGlow')))
        base = nb.add(base, nb.mul(on_beat, g.socket('BeatRings')))
        base = nb.mul(base, nb.madd(lvl, g.socket('Loudness'), 1.0))
        # (dimmed toward the quarter's ends, so the stems' colours meet in the dark)
        pts = nb.store(pts, 'mx_lvl', nb.mul(nb.mul(base, fade), nb.madd(taper, 0.8, 0.2)))
        pts = nb.store(pts, 'mx_hit', nb.mul(nb.mul(hit, g.socket('HitGlow')), nb.madd(near, 1.0, 0.4)))
        pts = nb.store(pts, 'mx_val', nb.clamp(nb.math('ABSOLUTE', w), 0.0, 1.0))
        pts = nb.store(pts, 'mx_age', nb.clamp(nb.div(nb.math('MAXIMUM', ago, 0.0), nb.math('MAXIMUM', g.socket(
            'Behind'), 0.05)), 0.0, 1.0))
        pts = nb.store(pts, 'mx_glow', nb.madd(_at_t(nb, C, 'ch_drop', ft), g.socket('DropGlow'), 1.0))
        cur = nb.node('GeometryNodePointsToCurves', {'Points': pts, 'Curve Group ID': nb.float_to_int(
            nb.named('mxw_i'), 'ROUND'), 'Weight': nb.named('mxw_v')}).outputs[0]
        tube = nb.node('GeometryNodeCurveToMesh', {'Curve': cur, 'Profile Curve': prof,
                                                   'Scale': g.socket('Thickness')}).outputs[0]
        tube = nb.store(nb.store(tube, 'mx_stem', float(k)), 'mx_part', 0.0)
        tube = nb.store(tube, 'mx_u', nb.named('mxw_v'))
        arcs.append(tube)
        nb.next_col()
    geo = _join(nb, *arcs)
    geo = nb.store(geo, 'mx_kick', kick_now)
    geo = _remove(nb, geo, 'mxw_i', 'mxw_v', 'mxw_t', 'mxw_w')
    geo = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': geo, 'Shade Smooth': True}).outputs[0]
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    t['mx_version'] = V46_VERSION
    return t


# ------------------------------------------------------------------------------------ MX LaserKnots
def build_laser_knots():
    t = new_tree('MX LaserKnots')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Stage')
    # (v55: from -500 - the three laser presets throw to -15, the screen on the camera's side, and the slider began
    # at 0.5: touching it put the screen behind the projectors, with no way back)
    g.inp('Throw', 'FLOAT', 12.0, -500.0, 500.0, subtype='DISTANCE', description='From the projectors to the '
          'screen (below 0: the screen on the other side)')
    g.inp('Projector Spacing', 'FLOAT', 1.4, 0.0, 50.0, subtype='DISTANCE', key='PSpace')
    g.inp('Projector Height', 'FLOAT', 0.35, -50.0, 50.0, subtype='DISTANCE', key='PHeight')
    g.inp('Figure Size', 'FLOAT', 1.9, 0.01, 50.0, subtype='DISTANCE', key='Size', description='A figure on the screen')
    g.inp('Figure Height', 'FLOAT', 2.8, -50.0, 50.0, subtype='DISTANCE', key='FHeight', description='The figures\' '
          'middle on the screen')
    g.inp('Spread', 'FLOAT', 4.4, 0.0, 100.0, subtype='DISTANCE', description='From figure to figure on the screen')
    g.inp('Sweep', 'FLOAT', 0.9, 0.0, 50.0, subtype='DISTANCE', description='How far the figures sweep across the '
          'screen, back and forth')
    g.inp('Sweep Bars', 'FLOAT', 4.0, 0.25, 64.0, key='SweepBars', description='Bars a sweep there and back takes')
    g.panel('Figures')
    g.inp('Points', 'INT', 140, 8, 2000, description='Beams a figure (a point of the figure each)')
    g.inp('Trails', 'INT', 2, 1, 16, description='The figure as it was in the last few frames, fainter')
    g.inp('Trail Step', 'FLOAT', 1.0, 0.05, 24.0, key='TrailStep', description='Frames from one trail to the next')
    g.inp('Least Size', 'FLOAT', 0.25, 0.0, 1.0, subtype='FACTOR', key='LeastSize', description='How big a figure '
          'stays when its stem is quiet (a share of its size)')
    g.inp('Smooth (ms)', 'FLOAT', 0.25, 0.0, 10.0, key='Smooth')
    for k, nm in enumerate(STEM_NAMES):
        g.inp('%s Delay (ms)' % nm, 'FLOAT', KNOT_DELAY[k], 0.01, 100.0, key='D%d' % k, description='The delay d of '
              'its phase portrait (w(t), w(t - d))')
        g.inp('%s Window (ms)' % nm, 'FLOAT', KNOT_WINDOW[k], 0.5, 1000.0, key='W%d' % k, description='How much of '
              'its waveform each figure draws')
    g.panel('Light')
    g.inp('Thickness', 'FLOAT', 0.006, 0.0005, 1.0, subtype='DISTANCE', description='A beam')
    g.inp('Glow', 'FLOAT', 1.0, 0.0, 50.0, description='How bright the beams are')
    g.inp('Screen Glow', 'FLOAT', 3.0, 0.0, 50.0, key='ScreenGlow', description='How bright the figure is where the '
          'beams strike the screen (0: no screen, the beams end in the dark)')
    g.inp('Beam Fade', 'FLOAT', 0.55, 0.0, 1.0, subtype='FACTOR', key='BeamFade', description='How much dimmer a beam '
          'is at the screen than at its projector (the haze swallowing it)')
    g.inp('Kick', 'FLOAT', 1.2, 0.0, 20.0, description='How bright each stem\'s hits strobe its beams')
    g.inp('Trail Fade', 'FLOAT', 0.6, 0.0, 1.0, subtype='FACTOR', key='TrailFade')
    g.inp('Vocal Gain', 'FLOAT', 2.0, 0.0, 50.0, key='VGain')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    # (v47, round 19 - "more variants that are more synced to the beat": all off at 0, the show as it was)
    g.panel('Beat')
    g.inp('Beat Flash', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='BFlash', description='How much the beams flash '
          'on every beat and fade before the next (0: steady, 1: dark just before each beat)')
    g.inp('Flash Decay', 'FLOAT', 4.0, 0.1, 50.0, key='BDecay', description='How fast a beat\'s flash fades')
    g.inp('Downbeat', 'FLOAT', 0.5, 0.0, 10.0, key='BDown', description='How much brighter the flash on the bar\'s '
          'first beat is')
    g.inp('Step Sweep', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='BStep', description='0: the figures glide back '
          'and forth on the bars (Sweep); 1: they jump to a new place on every beat, the fans snapping to a new angle')
    g.inp('Chase', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='BChase', description='The projectors taking turns '
          'through the bar, a beat each, left to right (1: the others dark)')
    g.inp('Spin per Beat', 'FLOAT', 0.0, -4.0, 4.0, key='BSpin', description='Turns each figure makes on every beat '
          '(0.25: a quarter turn a beat; the second and fourth stems turn the other way)')
    g.inp('Step Ease', 'FLOAT', 0.25, 0.01, 1.0, subtype='FACTOR', key='BEase', description='The share of a beat a '
          'jump or a turn takes')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The beams (Knots surface: each stem\'s beams in its own colour)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    fps = nb.math('MAXIMUM', g.socket('FPS'), 1.0)
    now = nb.div(C.frame, fps)
    P = nb.math('MAXIMUM', g.socket('Points'), 2.0)
    T = nb.math('MAXIMUM', g.socket('Trails'), 1.0)
    bar = _smooth(nb, C, 'ch_bar')
    kick_now = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    hs = nb.div(g.socket('Smooth'), 1000.0)
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 3, 'Radius': 1.0}).outputs['Curve']
    # (v47: the beat - its phase, its count, the bar's quarter (its beat, in 4/4), a flash and an eased step on each)
    bt = _beat_clock(nb, C, bar, g.socket('BEase'))
    flash = nb.mixf(g.socket('BFlash'), 1.0, nb.mul(nb.math('EXPONENT', nb.mul(bt['phase'], nb.mul(
        g.socket('BDecay'), -1.0))), nb.madd(bt['down'], g.socket('BDown'), 1.0)))
    turn = nb.mul(nb.math('FRACT', nb.mul(g.socket('BSpin'), nb.add(bt['count'], bt['ease']))), TAU)
    tcos, tsin = nb.math('COSINE', turn), nb.math('SINE', turn)
    nb.next_col()
    pieces = []
    for k, (ch, _sp, wv) in enumerate(STEMS):
        wname = _string(nb, wv)
        # ---- the figure: (w(t), w(t - d)) over the window, as Sound Knots' (over its loudness, soft-limited)
        fig = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nb.mul(P, T), 'ROUND'), 'Radius': 0.01}
                      ).outputs[0]
        idx = nb.index()
        j = nb.math('FLOOR', nb.div(idx, P))
        u = nb.div(nb.sub(idx, nb.mul(j, P)), nb.sub(P, 1.0))
        tau = nb.div(g.socket('D%d' % k), 1000.0)
        tt = nb.sub(nb.sub(now, nb.div(nb.mul(j, g.socket('TrailStep')), fps)),
                    nb.mul(nb.sub(1.0, u), nb.div(g.socket('W%d' % k), 1000.0)))
        fig = nb.store(fig, 'mxl_j', j)
        fig = nb.store(fig, 'mxl_u', u)
        fig = nb.store(fig, 'mxl_a', _wave3(nb, C, wname, tt, hs))
        fig = nb.store(fig, 'mxl_b', _wave3(nb, C, wname, nb.sub(tt, tau), hs))
        st = nb.node('GeometryNodeAttributeStatistic', props={'data_type': 'FLOAT', 'domain': 'POINT'},
                     inputs={'Geometry': fig, 'Selection': nb.compare('LESS_THAN', nb.named('mxl_j'), 0.5),
                             'Attribute': nb.named('mxl_a')})
        rms = nb.math('MAXIMUM', nb.mul(st.outputs['Standard Deviation'], 2.2), 0.03)
        lvl = nb.clamp(_smooth(nb, C, ch), 0.0, 1.0)
        size = nb.mul(g.socket('Size'), nb.mixf(lvl, g.socket('LeastSize'), 1.0))
        qa0, qb0 = nb.div(nb.named('mxl_a'), rms), nb.div(nb.named('mxl_b'), rms)
        # (v47: the figure turned on the beats, every other stem the other way - (1, 0) when Spin per Beat is 0)
        sk = tsin if k % 2 == 0 else nb.mul(tsin, -1.0)
        qa = nb.sub(nb.mul(qa0, tcos), nb.mul(qb0, sk))
        qb = nb.add(nb.mul(qa0, sk), nb.mul(qb0, tcos))
        ql = nb.math('MAXIMUM', _len2(nb, qa, qb), 0.000001)
        sc = nb.mul(nb.div(nb.math('TANH', ql), ql), size)
        # (where the figure lies on the screen: its stem's place, swept back and forth on the bars - or, v47, a new
        # place on every beat: a Weyl step of the beat count, eased in from the last beat's)
        sweep = nb.mul(g.socket('Sweep'), nb.math('SINE', nb.madd(nb.div(bar, nb.math('MAXIMUM', g.socket(
            'SweepBars'), 0.01)), TAU, k * 1.7)))
        jump = nb.mixf(bt['ease'], _beat_place(nb, nb.sub(bt['count'], 1.0), 0.381966, k * 1.7),
                       _beat_place(nb, bt['count'], 0.381966, k * 1.7))
        rise = nb.mixf(bt['ease'], _beat_place(nb, nb.sub(bt['count'], 1.0), 0.618034, k * 2.3),
                       _beat_place(nb, bt['count'], 0.618034, k * 2.3))
        sweep = nb.mixf(g.socket('BStep'), sweep, nb.mul(g.socket('Sweep'), jump))
        cx = nb.add(nb.mul(g.socket('Spread'), k - 1.5), sweep)
        sx = nb.madd(qa, sc, cx)
        sz = nb.madd(qb, sc, nb.madd(g.socket('BStep'), nb.mul(nb.mul(g.socket('Sweep'), 0.45), rise),
                                     g.socket('FHeight')))
        fig = nb.node('GeometryNodeSetPosition', {'Geometry': fig, 'Position': nb.xyz(sx, g.socket('Throw'), sz)}
                      ).outputs[0]
        hit = nb.clamp(nb.mul(_stem_hit(nb, C, k, C.frame, g.socket('VGain')), 1.0), 0.0, 1.0)
        bright = nb.mul(nb.madd(lvl, 0.7, 0.3), nb.madd(hit, g.socket('Kick'), 1.0))
        # (v47: the beat's flash, and the chase - this projector's beat of the bar; both 1 when off)
        mine = nb.sub(1.0, nb.math('MINIMUM', nb.math('ABSOLUTE', nb.sub(bt['quarter'], float(k))), 1.0))
        bright = nb.mul(nb.mul(bright, flash), nb.mixf(g.socket('BChase'), 1.0, mine))
        age = nb.div(nb.named('mxl_j'), nb.math('MAXIMUM', nb.sub(T, 1.0), 1.0))
        trail = nb.sub(1.0, nb.mul(age, g.socket('TrailFade')))
        nb.next_col()
        # ---- the beams: a line from the projector to each point of the figure (two points a beam)
        nbeam = nb.mul(P, T)
        bm = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nb.mul(nbeam, 2.0), 'ROUND'), 'Radius': 0.01}
                     ).outputs[0]
        bi = nb.index()
        b = nb.math('FLOOR', nb.div(bi, 2.0))
        e = nb.sub(bi, nb.mul(b, 2.0))
        tip = nb.sample_index(fig, nb.position(), nb.float_to_int(b, 'ROUND'), data_type='FLOAT_VECTOR')
        src = nb.xyz(nb.mul(g.socket('PSpace'), k - 1.5), 0.0, g.socket('PHeight'))
        bm = nb.node('GeometryNodeSetPosition', {'Geometry': bm, 'Position': nb.mixv(e, src, tip)}).outputs[0]
        bm = nb.store(bm, 'mxl_i', b)
        bm = nb.store(bm, 'mxl_e', e)
        bage = nb.sample_index(fig, age, nb.float_to_int(b, 'ROUND'))
        bm = nb.store(bm, 'mx_age', bage)
        beam_l = nb.mul(nb.mul(bright, g.socket('Glow')), nb.sub(1.0, nb.mul(bage, g.socket('TrailFade'))))
        bm = nb.store(bm, 'mx_lvl', nb.mul(beam_l, nb.sub(1.0, nb.mul(nb.named('mxl_e'), g.socket('BeamFade')))))
        beams = nb.node('GeometryNodePointsToCurves', {'Points': bm, 'Curve Group ID': nb.float_to_int(
            nb.named('mxl_i'), 'ROUND'), 'Weight': nb.named('mxl_e')}).outputs[0]
        beams = nb.node('GeometryNodeCurveToMesh', {'Curve': beams, 'Profile Curve': prof,
                                                    'Scale': g.socket('Thickness')}).outputs[0]
        beams = nb.store(nb.store(beams, 'mx_hit', nb.mul(hit, g.socket('Kick'))), 'mx_part', 0.0)
        # ---- the figure on the screen where the beams strike: the knot drawn in light
        fig = nb.store(fig, 'mx_lvl', nb.mul(nb.mul(bright, g.socket('ScreenGlow')), trail))
        fig = nb.store(fig, 'mx_age', age)
        cur = nb.node('GeometryNodePointsToCurves', {'Points': fig, 'Curve Group ID': nb.float_to_int(
            nb.named('mxl_j'), 'ROUND'), 'Weight': nb.named('mxl_u')}).outputs[0]
        line = nb.node('GeometryNodeCurveToMesh', {'Curve': cur, 'Profile Curve': prof,
                                                   'Scale': nb.mul(g.socket('Thickness'), 2.5)}).outputs[0]
        line = nb.store(nb.store(line, 'mx_hit', nb.mul(hit, g.socket('Kick'))), 'mx_part', 0.0)
        has_screen = nb.compare('GREATER_THAN', g.socket('ScreenGlow'), 0.0)
        line = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'},
                       inputs={'Switch': has_screen, 'True': line}).outputs[0]
        piece = _join(nb, beams, line)
        piece = nb.store(nb.store(piece, 'mx_stem', float(k)), 'mx_u', k / 3.0)
        piece = nb.store(piece, 'mx_val', lvl)
        pieces.append(piece)
        nb.next_col()
    geo = _join(nb, *pieces)
    geo = nb.store(nb.store(geo, 'mx_glow', drop), 'mx_kick', kick_now)
    geo = _remove(nb, geo, 'mxl_j', 'mxl_u', 'mxl_a', 'mxl_b', 'mxl_e', 'mxl_i')
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    t['mx_version'] = V46_CHANGED['MX LaserKnots']
    return t


# ------------------------------------------------------------------------------------ MX Chladni
# (the plate's figures: (n, m, sign) of cos(n pi u) cos(m pi v) + sign cos(m pi u) cos(n pi v) on the unit square - a
# square plate's modes as Chladni drew them; a note picks one by its band, the next band the next figure)
CHLADNI_MODES = ((1, 3, -1), (2, 5, 1), (3, 5, 1), (2, 4, 1), (1, 5, -1), (3, 6, 1), (2, 6, -1), (3, 7, -1),
                 (3, 5, -1), (2, 5, -1))


def _chladni_f(nb, u, v, a, b, sg):
    """The plate's displacement at (u, v) for (a, b) = (n pi, m pi), and its gradient."""
    cau, cbv = nb.math('COSINE', nb.mul(a, u)), nb.math('COSINE', nb.mul(b, v))
    cbu, cav = nb.math('COSINE', nb.mul(b, u)), nb.math('COSINE', nb.mul(a, v))
    sau, sbv = nb.math('SINE', nb.mul(a, u)), nb.math('SINE', nb.mul(b, v))
    sbu, sav = nb.math('SINE', nb.mul(b, u)), nb.math('SINE', nb.mul(a, v))
    f = nb.add(nb.mul(cau, cbv), nb.mul(sg, nb.mul(cbu, cav)))
    fu = nb.mul(nb.add(nb.mul(nb.mul(a, sau), cbv), nb.mul(sg, nb.mul(nb.mul(b, sbu), cav))), -1.0)
    fv = nb.mul(nb.add(nb.mul(nb.mul(b, cau), sbv), nb.mul(sg, nb.mul(nb.mul(a, cbu), sav))), -1.0)
    return f, fu, fv


def _chladni_project(nb, geo, u0, v0, a, b, sg, out_u, out_v, steps=6):
    """Each grain from (u0, v0) carried onto the figure's nodal lines (where the plate stands still and sand
    gathers): Newton steps on f = 0, each at most 0.06 of the plate; stored as out_u, out_v."""
    u, v = u0, v0
    for i in range(steps):
        f, fu, fv = _chladni_f(nb, u, v, a, b, sg)
        g2 = nb.add(nb.add(nb.mul(fu, fu), nb.mul(fv, fv)), 0.001)
        k = nb.div(nb.mul(f, -1.0), g2)
        du, dv = nb.mul(k, fu), nb.mul(k, fv)
        ln = nb.math('MAXIMUM', _len2(nb, du, dv), 0.000001)
        sc = nb.math('MINIMUM', nb.div(0.06, ln), 1.0)
        u = nb.clamp(nb.madd(du, sc, u), 0.0, 1.0)
        v = nb.clamp(nb.madd(dv, sc, v), 0.0, 1.0)
        if i == steps // 2 - 1:          # (half way: stored, so the second half reads a plain attribute)
            geo = nb.store(nb.store(geo, out_u + '_h', u), out_v + '_h', v)
            u, v = nb.named(out_u + '_h'), nb.named(out_v + '_h')
    geo = nb.store(nb.store(geo, out_u, u), out_v, v)
    return _remove(nb, geo, out_u + '_h', out_v + '_h')


def build_chladni():
    t = new_tree('MX Chladni')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum whose loudest band - its note - picks the figure '
          '(Other: the synths\' and keys\' notes)')
    g.inp('Low Band', 'INT', 4, 0, 511, key='BandLo')
    g.inp('High Band', 'INT', 40, 1, 511, key='BandHi')
    g.panel('Plate')
    g.inp('Size', 'FLOAT', 2.0, 0.05, 50.0, subtype='DISTANCE', description='Half the square plate\'s side')
    g.inp('Grains', 'INT', 20000, 10, 400000, description='Grains of sand on it')
    g.inp('Grain Size', 'FLOAT', 0.009, 0.0005, 1.0, subtype='DISTANCE', key='GrainSize')
    g.inp('Spread', 'FLOAT', 0.006, 0.0, 0.2, description='How wide the lines of sand lie (a share of the plate)')
    g.inp('Plate Grid', 'INT', 120, 4, 1000, key='PlateRes', description='Points across the plate (its glow)')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.panel('Figures')
    g.inp('Change Every (beats)', 'FLOAT', 4.0, 0.25, 64.0, key='Every', description='How often the plate takes up '
          'the note playing (4: every bar, on the downbeat)')
    g.inp('Form Beats', 'FLOAT', 0.75, 0.05, 16.0, key='FormBeats', description='How long the sand takes to run into '
          'the new figure')
    g.inp('Figures', 'INT', len(CHLADNI_MODES), 1, len(CHLADNI_MODES), description='How many of the figures the notes '
          'cycle through')
    g.inp('Offset', 'INT', 0, 0, 64, description='Turns which figure each note gets')
    g.inp('Scatter', 'FLOAT', 0.07, 0.0, 1.0, description='How wildly the sand dances while it runs into the new '
          'figure')
    g.panel('Motion')
    g.inp('Bounce', 'FLOAT', 0.12, 0.0, 10.0, subtype='DISTANCE', description='How high the kick throws the sand')
    g.inp('Shake', 'FLOAT', 0.012, 0.0, 1.0, description='How far the snare jolts the sand across the plate')
    g.inp('Shimmer', 'FLOAT', 0.004, 0.0, 1.0, subtype='DISTANCE', description='How much the hats make the sand '
          'shiver')
    g.panel('Light')
    g.inp('Plate Glow', 'FLOAT', 1.0, 0.0, 50.0, key='PlateGlow', description='How bright the plate glows where it '
          'shakes hardest (its antinodes), on the kick and a little with the bass')
    g.inp('Kick Glow', 'FLOAT', 1.0, 0.0, 50.0, key='KickGlow', description='How bright the sand flashes on the kick')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The sand and the plate (Chladni surface)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    L = nb.math('MAXIMUM', g.socket('Size'), 0.01)
    beat = _smooth(nb, C, 'ch_beat')
    every = nb.math('MAXIMUM', g.socket('Every'), 0.25)
    seg = nb.math('FLOOR', nb.div(beat, every))
    into = nb.sub(beat, nb.mul(seg, every))                          # (beats since the figure changed)
    s_ = nb.clamp(nb.div(into, nb.math('MAXIMUM', g.socket('FormBeats'), 0.01)), 0.0, 1.0)
    ease = nb.mul(nb.mul(s_, s_), nb.sub(3.0, nb.mul(s_, 2.0)))
    kick = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    snare = nb.math('MAXIMUM', _smooth(nb, C, 'ch_snare'), 0.0)
    hats = nb.math('MAXIMUM', _smooth(nb, C, 'ch_hats'), 0.0)
    bass = nb.clamp(_smooth(nb, C, 'ch_bass'), 0.0, 1.0)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    nfig = nb.clamp(g.socket('Figures'), 1.0, float(len(CHLADNI_MODES)))
    nb.next_col()

    # (the song's frames as points along x at their beat clock: the frame nearest a beat is found exactly, the same
    # whenever it is asked - a segment's figure never flickers as the song plays on)
    clock = nb.node('GeometryNodeSetPosition', {'Geometry': C.chan, 'Position': nb.xyz(nb.named('ch_beat'), 0.0, 0.0)}
                    ).outputs[0]

    def mode_of(seg_k):
        """The figure for segment seg_k: the source's loudest band (over three frames) half a beat into it (a cloud
        of a point a band, each at its level along x: the nearest to the loudest is it), plus Offset, round the
        figures."""
        f_s = nb.node('GeometryNodeSampleNearest', props={'domain': 'POINT'}, inputs={
            'Geometry': clock, 'Sample Position': nb.xyz(nb.madd(seg_k, every, 0.5), 0.0, 0.0)}).outputs[0]
        nbands = nb.math('MAXIMUM', nb.add(nb.sub(g.socket('BandHi'), g.socket('BandLo')), 1.0), 1.0)
        bp = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nbands, 'ROUND'), 'Radius': 0.01}).outputs[0]
        bnd = nb.add(g.socket('BandLo'), nb.index())
        lvl = nb.add(nb.add(C.spec_at(src, nb.sub(f_s, 1.0), bnd), C.spec_at(src, f_s, bnd)),
                     C.spec_at(src, nb.add(f_s, 1.0), bnd))
        bp = nb.node('GeometryNodeSetPosition', {'Geometry': bp, 'Position': nb.xyz(lvl, 0.0, 0.0)}).outputs[0]
        bx, _by, _bz = nb.sep(nb.position())
        mx = nb.node('GeometryNodeAttributeStatistic', props={'data_type': 'FLOAT', 'domain': 'POINT'},
                     inputs={'Geometry': bp, 'Attribute': bx}).outputs['Max']
        near = nb.node('GeometryNodeSampleNearest', props={'domain': 'POINT'},
                       inputs={'Geometry': bp, 'Sample Position': nb.xyz(mx, 0.0, 0.0)}).outputs[0]
        band = nb.add(g.socket('BandLo'), near)
        return nb.math('FLOORED_MODULO', nb.add(band, g.socket('Offset')), nfig)
    m_cur = mode_of(seg)
    m_prev = mode_of(nb.sub(seg, 1.0))
    nb.next_col()

    def nms(mode):
        ii = nb.float_to_int(mode, 'ROUND')
        a = nb.index_switch(ii, [n_ * math.pi for n_, _m, _s in CHLADNI_MODES])
        b = nb.index_switch(ii, [m_ * math.pi for _n, m_, _s in CHLADNI_MODES])
        sg = nb.index_switch(ii, [float(s_g) for _n, _m, s_g in CHLADNI_MODES])
        return a, b, sg
    a_c, b_c, sg_c = nms(m_cur)
    a_p, b_p, sg_p = nms(m_prev)
    nb.next_col()
    # ---- the sand: each grain from its own place on the plate, carried onto the old figure and the new, run from one
    # to the other as the figure forms (dancing as it runs), thrown up by the kick, jolted by the snare
    sand = nb.node('GeometryNodePoints', {'Count': g.socket('Grains'), 'Radius': 0.01}).outputs[0]
    gi = nb.index()
    seed = g.socket('Seed')
    sand = nb.store(sand, 'mxc_u0', _rand(nb, 0.0, 1.0, gi, seed))
    sand = nb.store(sand, 'mxc_v0', _rand(nb, 0.0, 1.0, gi, nb.add(seed, 1)))
    u0, v0 = nb.named('mxc_u0'), nb.named('mxc_v0')
    sand = _chladni_project(nb, sand, u0, v0, a_p, b_p, sg_p, 'mxc_up', 'mxc_vp')
    nb.next_col()
    sand = _chladni_project(nb, sand, u0, v0, a_c, b_c, sg_c, 'mxc_uc', 'mxc_vc')
    nb.next_col()
    fseed = nb.float_to_int(C.frame, 'FLOOR')
    dance = nb.mul(nb.mul(g.socket('Scatter'), nb.math('SINE', nb.mul(s_, math.pi))), 1.0)
    jolt = nb.mul(snare, g.socket('Shake'))
    spread = g.socket('Spread')
    ju = nb.add(nb.mul(_rand(nb, -1.0, 1.0, gi, nb.add(seed, 2)), spread),
                nb.mul(_rand(nb, -1.0, 1.0, gi, nb.add(fseed, 7)), nb.add(dance, jolt)))
    jv = nb.add(nb.mul(_rand(nb, -1.0, 1.0, gi, nb.add(seed, 3)), spread),
                nb.mul(_rand(nb, -1.0, 1.0, gi, nb.add(fseed, 11)), nb.add(dance, jolt)))
    u = nb.clamp(nb.add(nb.mixf(ease, nb.named('mxc_up'), nb.named('mxc_uc')), ju), 0.0, 1.0)
    v = nb.clamp(nb.add(nb.mixf(ease, nb.named('mxc_vp'), nb.named('mxc_vc')), jv), 0.0, 1.0)
    sand = nb.store(nb.store(sand, 'mxc_u', u), 'mxc_v', v)
    un, vn = nb.named('mxc_u'), nb.named('mxc_v')
    fc, _fu, _fv = _chladni_f(nb, un, vn, a_c, b_c, sg_c)
    hop = nb.mul(nb.mul(g.socket('Bounce'), kick), _rand(nb, 0.25, 1.0, gi, nb.add(seed, 4)))
    shiver = nb.mul(nb.mul(g.socket('Shimmer'), hats), _rand(nb, 0.0, 1.0, gi, nb.add(fseed, 13)))
    gz = nb.add(nb.add(g.socket('GrainSize'), hop), shiver)
    sand = nb.node('GeometryNodeSetPosition', {'Geometry': sand, 'Position': nb.xyz(
        nb.mul(nb.sub(nb.mul(un, 2.0), 1.0), L), nb.mul(nb.sub(nb.mul(vn, 2.0), 1.0), L), gz)}).outputs[0]
    sand = nb.store(sand, 'mx_val', nb.clamp(nb.math('ABSOLUTE', fc), 0.0, 1.0))
    sand = nb.store(sand, 'mx_hit', nb.mul(kick, g.socket('KickGlow')))
    sand = nb.store(sand, 'mx_lvl', nb.math('SINE', nb.mul(s_, math.pi)))
    sand = nb.store(sand, 'mx_u', _rand(nb, 0.0, 1.0, gi, nb.add(seed, 5)))
    nb.next_col()
    # (a grain: a little tetrahedron - four points, as good as a ball at a few millimetres)
    grain = nb.node('GeometryNodeMeshCone', {'Vertices': 3, 'Radius Top': 0.0, 'Radius Bottom': 1.2,
                                             'Depth': 1.6}).outputs['Mesh']
    grain = nb.node('GeometryNodeTransform', {'Geometry': grain, 'Translation': (0.0, 0.0, -0.6)}).outputs[0]
    gs = nb.mul(g.socket('GrainSize'), _rand(nb, 0.6, 1.3, gi, nb.add(seed, 6)))
    grot = nb.xyz(0.0, 0.0, _rand(nb, 0.0, TAU, gi, nb.add(seed, 7)))
    inst = nb.node('GeometryNodeInstanceOnPoints', {'Points': sand, 'Instance': grain, 'Scale': gs,
                                                    'Rotation': grot}).outputs[0]
    grains = nb.node('GeometryNodeRealizeInstances', {'Geometry': inst}).outputs[0]
    grains = nb.store(nb.store(grains, 'mx_part', 0.0), 'mx_age', 0.0)
    # ---- the plate: black metal, glowing faintly where it shakes hardest (|f|, the figure's antinodes) with the bass
    res = nb.math('MAXIMUM', g.socket('PlateRes'), 2.0)
    plate = nb.node('GeometryNodeMeshGrid', {'Size X': nb.mul(L, 2.0), 'Size Y': nb.mul(L, 2.0),
                                             'Vertices X': nb.float_to_int(res, 'ROUND'),
                                             'Vertices Y': nb.float_to_int(res, 'ROUND')}).outputs[0]
    px, py, _pz = nb.sep(nb.position())
    pu, pv = nb.div(nb.add(nb.div(px, L), 1.0), 2.0), nb.div(nb.add(nb.div(py, L), 1.0), 2.0)
    f_p, _a, _b = _chladni_f(nb, pu, pv, a_p, b_p, sg_p)
    f_c, _a, _b = _chladni_f(nb, pu, pv, a_c, b_c, sg_c)
    amp = nb.mixf(ease, nb.math('ABSOLUTE', f_p), nb.math('ABSOLUTE', f_c))
    plate = nb.store(plate, 'mx_val', nb.clamp(nb.mul(amp, 0.5), 0.0, 1.0))
    plate = nb.store(plate, 'mx_lvl', nb.mul(nb.madd(kick, 0.7, nb.mul(bass, 0.3)), g.socket('PlateGlow')))
    plate = nb.store(nb.store(nb.store(plate, 'mx_part', 1.0), 'mx_hit', 0.0), 'mx_age', 0.0)
    plate = nb.store(plate, 'mx_u', 0.0)
    plate = nb.node('GeometryNodeTransform', {'Geometry': plate, 'Translation': (0.0, 0.0, -0.002)}).outputs[0]
    # ---- its stand: a post under the middle, where the plate is driven
    post = nb.node('GeometryNodeMeshCylinder', {'Vertices': 32, 'Radius': nb.mul(L, 0.05), 'Depth': 1.2}).outputs[
        'Mesh']
    post = nb.node('GeometryNodeTransform', {'Geometry': post, 'Translation': (0.0, 0.0, -0.62)}).outputs[0]
    post = nb.store(nb.store(nb.store(post, 'mx_part', 2.0), 'mx_val', 0.0), 'mx_lvl', 0.0)
    post = nb.store(nb.store(post, 'mx_hit', 0.0), 'mx_u', 0.0)
    geo = _join(nb, grains, plate, post)
    geo = nb.store(nb.store(geo, 'mx_glow', drop), 'mx_kick', kick)
    geo = _remove(nb, geo, 'mxc_u0', 'mxc_v0', 'mxc_up', 'mxc_vp', 'mxc_uc', 'mxc_vc', 'mxc_u', 'mxc_v')
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Other')
    t['mx_version'] = V46_VERSION
    return t


# ------------------------------------------------------------------------------------ MX Tesla
def build_tesla():
    """v46: a Tesla coil the music plays - arcs from the toroid struck afresh every frame (as a real coil's flicker),
    as many as the music's hits, as long as the bass is loud, striking the cage on the snare; the hats a fizz of
    short sparks, the voice a corona round the toroid."""
    t = new_tree('MX Tesla')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Coil')
    g.inp('Coil Height', 'FLOAT', 2.2, 0.1, 50.0, subtype='DISTANCE', key='CoilH')
    g.inp('Coil Radius', 'FLOAT', 0.3, 0.01, 10.0, subtype='DISTANCE', key='CoilR')
    g.inp('Toroid Radius', 'FLOAT', 0.85, 0.05, 20.0, subtype='DISTANCE', key='TorR')
    g.inp('Toroid Thickness', 'FLOAT', 0.24, 0.01, 10.0, subtype='DISTANCE', key='TorT')
    g.inp('Cage Radius', 'FLOAT', 3.4, 0.2, 100.0, subtype='DISTANCE', key='CageR', description='The ring of posts '
          'the arcs strike')
    g.inp('Posts', 'INT', 12, 0, 128)
    g.inp('Post Height', 'FLOAT', 1.5, 0.05, 50.0, subtype='DISTANCE', key='PostH')
    g.inp('Floor', 'FLOAT', 7.0, 0.0, 500.0, subtype='DISTANCE', description='The floor round it (0: none)')
    g.panel('Arcs')
    g.inp('Arcs', 'INT', 16, 0, 200, description='The most long arcs at once')
    g.inp('Sparks', 'INT', 16, 0, 400, description='The most short sparks at once (the hats\')')
    g.inp('Points', 'INT', 36, 4, 400, description='Points along an arc')
    g.inp('Branches', 'INT', 2, 0, 8, description='Forks off each long arc')
    g.inp('Least Reach', 'FLOAT', 0.7, 0.01, 50.0, subtype='DISTANCE', key='ReachLo')
    g.inp('Most Reach', 'FLOAT', 3.0, 0.01, 50.0, subtype='DISTANCE', key='ReachHi', description='How far a long arc '
          'reaches when the bass is loud')
    g.inp('Jag', 'FLOAT', 0.16, 0.0, 2.0, description='How crooked an arc is (a share of its length)')
    g.inp('Strike Every (frames)', 'FLOAT', 1.0, 0.25, 48.0, key='Flicker', description='How often the arcs strike '
          'afresh (1: every frame, a real coil\'s flicker)')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.panel('Music')
    g.inp('Rest Arcs', 'FLOAT', 4.0, 0.0, 200.0, key='RestArcs', description='Arcs with the bass playing and no hit')
    g.inp('Kick Arcs', 'FLOAT', 12.0, 0.0, 200.0, key='KickArcs', description='Arcs more on the kick')
    g.inp('Snare Arcs', 'FLOAT', 6.0, 0.0, 200.0, key='SnareArcs', description='Arcs more on the snare')
    g.inp('Strike', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', description='How many arcs reach the cage on the snare')
    g.inp('Hat Sparks', 'FLOAT', 14.0, 0.0, 400.0, key='HatSparks', description='Sparks on a hat')
    g.inp('Corona', 'FLOAT', 0.5, 0.0, 50.0, description='How bright the voice makes the toroid\'s corona')
    g.panel('Light')
    g.inp('Thickness', 'FLOAT', 0.011, 0.0005, 1.0, subtype='DISTANCE', description='A long arc at its root')
    g.inp('Arc Glow', 'FLOAT', 1.0, 0.0, 50.0, key='ArcGlow')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The coil and its arcs (Tesla surface)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    kick = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    snare = nb.math('MAXIMUM', _smooth(nb, C, 'ch_snare'), 0.0)
    hats = nb.math('MAXIMUM', _smooth(nb, C, 'ch_hats'), 0.0)
    bass = nb.clamp(_smooth(nb, C, 'ch_bass'), 0.0, 1.0)
    vox = nb.clamp(_smooth(nb, C, 'ch_vocals'), 0.0, 1.0)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    fseed = nb.add(nb.math('FLOOR', nb.div(C.frame, nb.math('MAXIMUM', g.socket('Flicker'), 0.25))),
                   nb.mul(g.socket('Seed'), 1000.0))
    ztor = nb.add(g.socket('CoilH'), nb.mul(g.socket('TorT'), 0.6))
    R0 = nb.add(g.socket('TorR'), g.socket('TorT'))                   # (the toroid's outer edge)
    nb.next_col()
    # ---- the arcs: long ones (each with its forks) then the sparks, a curve each, P points along it
    P = nb.math('MAXIMUM', g.socket('Points'), 2.0)
    B1 = nb.add(g.socket('Branches'), 1.0)
    nlong = nb.mul(g.socket('Arcs'), B1)
    ncurve = nb.add(nlong, g.socket('Sparks'))
    pts = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nb.mul(ncurve, P), 'ROUND'), 'Radius': 0.01}
                  ).outputs[0]
    idx = nb.index()
    c = nb.math('FLOOR', nb.div(idx, P))
    i = nb.sub(idx, nb.mul(c, P))
    u = nb.div(i, nb.sub(P, 1.0))
    is_spark = nb.compare('GREATER_EQUAL', c, nlong)
    a = nb.switch('FLOAT', is_spark, nb.math('FLOOR', nb.div(c, B1)), nb.add(nb.sub(c, nlong), 1000.0))
    br = nb.switch('FLOAT', is_spark, nb.sub(c, nb.mul(nb.math('FLOOR', nb.div(c, B1)), B1)), 0.0)
    pts = nb.store(pts, 'mxa_c', c)
    pts = nb.store(pts, 'mxa_u', u)
    pts = nb.store(pts, 'mxa_a', a)
    pts = nb.store(pts, 'mxa_b', br)
    pts = nb.store(pts, 'mxa_s', nb.switch('FLOAT', is_spark, 0.0, 1.0))
    cn, un, an, bn, sn = (nb.named(x) for x in ('mxa_c', 'mxa_u', 'mxa_a', 'mxa_b', 'mxa_s'))
    nb.next_col()

    def rnd(lo, hi, key, ident=None):
        return _rand(nb, lo, hi, nb.float_to_int(an if ident is None else ident, 'ROUND'), nb.add(fseed, key))
    # (how many arcs strike now: the long ones by the kick and the bass, the sparks by the hats)
    n_long = nb.mul(nb.add(nb.madd(g.socket('KickArcs'), kick, g.socket('RestArcs')), nb.mul(
        g.socket('SnareArcs'), snare)), nb.madd(bass, 0.6, 0.4))
    n_spark = nb.mul(g.socket('HatSparks'), hats)
    live = nb.switch('FLOAT', nb.compare('GREATER_THAN', sn, 0.5), nb.compare('LESS_THAN', an, n_long),
                     nb.compare('LESS_THAN', nb.sub(an, 1000.0), n_spark))
    pts = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT'},
                  inputs={'Geometry': pts, 'Selection': nb.compare('LESS_THAN', live, 0.5)}).outputs[0]
    # (each arc: from a point on the toroid's rim, out at its own angle and rise; a long one as far as the bass
    # carries it - and on the snare most reach the cage, striking the nearest post's top)
    phi = rnd(0.0, TAU, 1)
    rise = rnd(-0.45, 0.65, 2)
    start = nb.xyz(nb.mul(R0, nb.math('COSINE', phi)), nb.mul(R0, nb.math('SINE', phi)), ztor)
    reach = nb.mul(nb.mixf(nb.mul(rnd(0.0, 1.0, 3), nb.madd(bass, 0.6, 0.4)), g.socket('ReachLo'),
                           g.socket('ReachHi')), nb.madd(kick, 0.35, 1.0))
    reach = nb.switch('FLOAT', nb.compare('GREATER_THAN', sn, 0.5), reach, rnd(0.08, 0.4, 4))
    cel = nb.math('COSINE', rise)
    dirv = nb.xyz(nb.mul(cel, nb.math('COSINE', phi)), nb.mul(cel, nb.math('SINE', phi)), nb.math('SINE', rise))
    free_end = nb.vmath('ADD', start, nb.vmath('SCALE', dirv, scale=reach))
    nposts = nb.math('MAXIMUM', g.socket('Posts'), 1.0)
    pk = nb.math('ROUND', nb.mul(nb.div(phi, TAU), nposts))
    pphi = nb.mul(nb.div(pk, nposts), TAU)
    post_top = nb.xyz(nb.mul(g.socket('CageR'), nb.math('COSINE', pphi)), nb.mul(g.socket('CageR'), nb.math(
        'SINE', pphi)), g.socket('PostH'))
    strikes = nb.math('MULTIPLY', nb.compare('LESS_THAN', rnd(0.0, 1.0, 5), nb.mul(snare, g.socket('Strike'))),
                      nb.compare('GREATER_THAN', g.socket('Posts'), 0.5))
    strikes = nb.mul(strikes, nb.sub(1.0, sn))
    end = nb.mixv(strikes, free_end, post_top)
    length = nb.vmath('DISTANCE', start, end)
    nb.next_col()

    def arc_point(uu, key):
        """The arc's point at uu along it: the straight line, bowed up, crooked by a fractal noise of its own (zero
        at its root, and at its end when it strikes)."""
        base = nb.mixv(uu, start, end)
        bow = nb.mul(nb.mul(nb.math('SINE', nb.mul(uu, math.pi)), length), nb.mul(strikes, 0.18))
        base = nb.vmath('ADD', base, nb.xyz(0.0, 0.0, bow))
        _f, col = _noise(nb, nb.xyz(nb.mul(uu, 5.0), nb.mul(an, 1.37), nb.add(nb.mul(fseed, 0.711), key)), 1.0,
                         detail=5.0, rough=0.72)
        jag = nb.vmath('SUBTRACT', col, (0.5, 0.5, 0.5))
        env = nb.mixf(strikes, nb.math('POWER', nb.math('SINE', nb.mul(uu, math.pi / 2.0)), 0.7),
                      nb.math('POWER', nb.math('SINE', nb.mul(uu, math.pi)), 0.7))
        return nb.vmath('ADD', base, nb.vmath('SCALE', jag, scale=nb.mul(nb.mul(nb.mul(length, g.socket('Jag')),
                                                                                  2.4), env)))
    # (a fork: from a point a quarter to three quarters along its arc, off at an angle of its own, a third as long)
    is_fork = nb.compare('GREATER_THAN', bn, 0.5)
    u_f = rnd(0.25, 0.75, 6, nb.add(nb.mul(an, 8.0), bn))
    fork_root = arc_point(u_f, 0.0)
    fdir = nb.vmath('NORMALIZE', nb.vmath('ADD', dirv, nb.xyz(rnd(-0.9, 0.9, 7, nb.add(nb.mul(an, 8.0), bn)),
                                                               rnd(-0.9, 0.9, 8, nb.add(nb.mul(an, 8.0), bn)),
                                                               rnd(-0.5, 0.9, 9, nb.add(nb.mul(an, 8.0), bn)))))
    flen = nb.mul(length, rnd(0.18, 0.4, 10, nb.add(nb.mul(an, 8.0), bn)))
    _f2, fcol = _noise(nb, nb.xyz(nb.mul(un, 4.0), nb.add(nb.mul(an, 1.37), nb.mul(bn, 3.1)), nb.mul(fseed, 0.53)),
                       1.0, detail=4.0, rough=0.7)
    fjag = nb.vmath('SCALE', nb.vmath('SUBTRACT', fcol, (0.5, 0.5, 0.5)), scale=nb.mul(nb.mul(
        flen, 0.5), nb.math('SINE', nb.mul(un, math.pi / 2.0))))
    fork_p = nb.vmath('ADD', nb.vmath('ADD', fork_root, nb.vmath('SCALE', fdir, scale=nb.mul(un, flen))), fjag)
    pos = nb.switch('VECTOR', is_fork, arc_point(un, 0.0), fork_p)
    pts = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Position': pos}).outputs[0]
    # (its light: brightest at its root, the forks dimmer, a little flicker of its own)
    flick = rnd(0.6, 1.0, 11, cn)
    lv = nb.mul(nb.mul(flick, nb.switch('FLOAT', is_fork, 1.0, 0.55)), nb.sub(1.0, nb.mul(un, 0.45)))
    lv = nb.mul(lv, nb.madd(kick, 0.6, 1.0))
    pts = nb.store(pts, 'mx_lvl', nb.mul(lv, g.socket('ArcGlow')))
    nb.next_col()
    cur = nb.node('GeometryNodePointsToCurves', {'Points': pts, 'Curve Group ID': nb.float_to_int(cn, 'ROUND'),
                                                 'Weight': un}).outputs[0]
    thick = nb.mul(nb.mul(g.socket('Thickness'), nb.sub(1.0, nb.mul(un, 0.7))),
                   nb.mixf(sn, nb.switch('FLOAT', is_fork, 1.0, 0.6), 0.45))
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 4, 'Radius': 1.0}).outputs['Curve']
    arcs = nb.node('GeometryNodeCurveToMesh', {'Curve': cur, 'Profile Curve': prof, 'Scale': thick}).outputs[0]
    arcs = nb.store(nb.store(nb.store(arcs, 'mx_part', 0.0), 'mx_val', 1.0), 'mx_u', un)
    arcs = nb.store(arcs, 'mx_hit', kick)
    nb.next_col()
    # ---- the coil: a wound column on a base, the toroid on top (its corona the voice), the cage of posts, the floor
    col_ = nb.node('GeometryNodeMeshCylinder', {'Vertices': 48, 'Radius': g.socket('CoilR'),
                                                'Depth': g.socket('CoilH')}).outputs['Mesh']
    col_ = nb.node('GeometryNodeTransform', {'Geometry': col_, 'Translation': nb.xyz(0.0, 0.0, nb.mul(
        g.socket('CoilH'), 0.5))}).outputs[0]
    _cx, _cy, cz = nb.sep(nb.position())
    col_ = nb.store(nb.store(nb.store(col_, 'mx_part', 1.0), 'mx_u', cz), 'mx_lvl', 0.0)
    ring = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 96, 'Radius': g.socket('TorR')}).outputs['Curve']
    tprof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 32, 'Radius': g.socket('TorT')}).outputs[
        'Curve']
    tor = nb.node('GeometryNodeCurveToMesh', {'Curve': ring, 'Profile Curve': tprof}).outputs[0]
    tor = nb.node('GeometryNodeTransform', {'Geometry': tor, 'Translation': nb.xyz(0.0, 0.0, ztor)}).outputs[0]
    tor = nb.store(nb.store(nb.store(tor, 'mx_part', 2.0), 'mx_u', 0.0), 'mx_lvl', nb.mul(vox, g.socket('Corona')))
    base_ = nb.node('GeometryNodeMeshCylinder', {'Vertices': 48, 'Radius': nb.mul(g.socket('CoilR'), 2.2),
                                                 'Depth': 0.16}).outputs['Mesh']
    base_ = nb.node('GeometryNodeTransform', {'Geometry': base_, 'Translation': (0.0, 0.0, 0.08)}).outputs[0]
    base_ = nb.store(nb.store(nb.store(base_, 'mx_part', 3.0), 'mx_u', 0.0), 'mx_lvl', 0.0)
    posts = nb.node('GeometryNodeMeshCircle', {'Vertices': nb.float_to_int(nposts, 'ROUND'),
                                               'Radius': g.socket('CageR')}).outputs[0]
    pole = nb.node('GeometryNodeMeshCylinder', {'Vertices': 16, 'Radius': 0.025, 'Depth': g.socket('PostH')}).outputs[
        'Mesh']
    pole = nb.node('GeometryNodeTransform', {'Geometry': pole, 'Translation': nb.xyz(0.0, 0.0, nb.mul(
        g.socket('PostH'), 0.5))}).outputs[0]
    knob = nb.node('GeometryNodeMeshUVSphere', {'Segments': 16, 'Rings': 8, 'Radius': 0.07}).outputs['Mesh']
    knob = nb.node('GeometryNodeTransform', {'Geometry': knob, 'Translation': nb.xyz(0.0, 0.0, g.socket('PostH'))}
                   ).outputs[0]
    post_m = _join(nb, pole, nb.store(knob, 'mx_u', 1.0))
    posts = nb.node('GeometryNodeInstanceOnPoints', {'Points': posts, 'Instance': post_m}).outputs[0]
    posts = nb.node('GeometryNodeRealizeInstances', {'Geometry': posts}).outputs[0]
    posts = nb.store(nb.store(posts, 'mx_part', 3.0), 'mx_lvl', 0.0)
    has_posts = nb.compare('GREATER_THAN', g.socket('Posts'), 0.5)
    posts = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'},
                    inputs={'Switch': has_posts, 'True': posts}).outputs[0]
    floor = nb.node('GeometryNodeMeshCircle', props={'fill_type': 'TRIANGLE_FAN'},
                    inputs={'Vertices': 96, 'Radius': g.socket('Floor')}).outputs[0]
    floor = nb.store(nb.store(nb.store(floor, 'mx_part', 4.0), 'mx_u', 0.0), 'mx_lvl', 0.0)
    has_floor = nb.compare('GREATER_THAN', g.socket('Floor'), 0.0)
    floor = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'},
                    inputs={'Switch': has_floor, 'True': floor}).outputs[0]
    rig_ = _join(nb, col_, tor, base_, posts, floor)
    rig_ = nb.store(nb.store(rig_, 'mx_val', 0.0), 'mx_hit', kick)
    geo = _join(nb, arcs, rig_)
    geo = nb.store(nb.store(nb.store(geo, 'mx_glow', drop), 'mx_kick', kick), 'mx_age', 0.0)
    geo = _remove(nb, geo, 'mxa_c', 'mxa_u', 'mxa_a', 'mxa_b', 'mxa_s')
    geo = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': geo, 'Shade Smooth': True}).outputs[0]
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    t['mx_version'] = V46_VERSION
    return t


# ------------------------------------------------------------------------------------ MX FerroSphere
def build_ferro_sphere():
    """v46 (Ferro Bass's variant): ferrofluid on a ball - spikes standing up all over it with the bass, each belt of
    them round the ball (from the top down) on its own band of the bass's spectrum, every kick a ripple running down
    from the top. A spike at each point of an icosphere; each point of a fine sphere lifted by its nearest spike."""
    t = new_tree('MX FerroSphere')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum whose bands raise the belts of spikes (the lows at '
          'the top, the higher notes down toward the bottom)')
    g.panel('Ball')
    g.inp('Radius', 'FLOAT', 1.25, 0.05, 50.0, subtype='DISTANCE')
    g.inp('Spikes', 'INT', 4, 1, 6, description='How many spikes: 3 = 162, 4 = 642, 5 = 2,562 (an icosphere\'s '
          'points)')
    g.inp('Detail', 'INT', 7, 3, 9, description='The ball\'s smoothness (7: 256 points round, 128 rings - about '
          'six points across a spike at 4)')
    g.inp('Spin', 'FLOAT', 0.06, -8.0, 8.0, description='How fast the ball turns (turns a bar)')
    g.inp('Breathe', 'FLOAT', 0.04, 0.0, 2.0, subtype='DISTANCE', description='How much the ball swells with the bass')
    g.inp('Stand', 'FLOAT', 0.35, 0.0, 10.0, subtype='DISTANCE', description='The magnet under it (0: none)')
    g.panel('Spikes')
    g.inp('Spike Height', 'FLOAT', 0.42, 0.0, 20.0, subtype='DISTANCE', key='SpikeH')
    g.inp('Sharpness', 'FLOAT', 1.9, 0.5, 8.0)
    g.inp('Spike Width', 'FLOAT', 0.5, 0.05, 0.5, subtype='FACTOR', key='SpikeW', description='A spike\'s foot, as a '
          'share of the spacing')
    g.inp('Bass', 'FLOAT', 0.5, 0.0, 4.0, description='How much the bass (its level) raises every spike')
    g.inp('Spectrum', 'FLOAT', 0.9, 0.0, 4.0, description='How much each belt\'s own band raises its spikes')
    g.inp('Low Band', 'FLOAT', 0.0, 0.0, 511.0, key='BandLo', description='The band of the spikes at the top')
    g.inp('High Band', 'FLOAT', 20.0, 0.0, 511.0, key='BandHi', description='The band of the spikes at the bottom')
    g.inp('Threshold', 'FLOAT', 0.3, 0.0, 4.0)
    g.inp('Curve', 'FLOAT', 1.3, 0.2, 6.0)
    g.panel('Ripple')
    g.inp('Ripple', 'FLOAT', 0.05, 0.0, 5.0, subtype='DISTANCE', description='How high each kick\'s ripple runs')
    g.inp('Ripple Speed', 'FLOAT', 3.0, 0.1, 100.0, key='RSpeed', description='How fast it runs down the ball (metres '
          'a second)')
    g.inp('Ripple Spikes', 'FLOAT', 0.8, 0.0, 10.0, key='RSpikes')
    g.panel('Light')
    g.inp('Tip Glow', 'FLOAT', 1.0, 0.0, 20.0, key='TipGlow')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    # (v47, round 19 - "more variants that are more synced to the beat": all off at 0, the ball as it was)
    g.panel('Beat')
    g.inp('Beat Pulse', 'FLOAT', 0.0, 0.0, 10.0, key='BPulse', description='How high every spike stands up on each '
          'beat, falling back before the next (in spike heights)')
    g.inp('Pulse Decay', 'FLOAT', 5.0, 0.1, 50.0, key='BPDecay', description='How fast a beat\'s spikes fall back')
    g.inp('Downbeat', 'FLOAT', 0.6, 0.0, 10.0, key='BPDown', description='How much taller they stand on the bar\'s '
          'first beat')
    g.inp('Pulse Follows', 'FLOAT', 0.5, 0.0, 1.0, subtype='FACTOR', key='BPFollow', description='How much the beat\'s '
          'spikes follow the drums\' level (0: as tall in a quiet part as in a loud one)')
    g.inp('Step Spin', 'FLOAT', 0.0, -4.0, 4.0, key='BSpin', description='Turns the ball snaps round on every beat, as '
          'well as its Spin (0.0625: a sixteenth of a turn a beat)')
    g.inp('Step Ease', 'FLOAT', 0.25, 0.01, 1.0, subtype='FACTOR', key='BEase', description='The share of a beat a '
          'snap takes')
    g.inp('Clock Hand', 'FLOAT', 0.0, 0.0, 10.0, key='BHand', description='How tall a hand of spikes stands, pole to '
          'pole, going round the ball once a bar (in spike heights)')
    g.inp('Hand Steps', 'INT', 16, 1, 256, key='HSteps', description='The steps it takes round a bar (16: a step a '
          'sixteenth note)')
    g.inp('Hand Width', 'FLOAT', 0.35, 0.01, 3.14, subtype='ANGLE', key='HWidth', description='How wide its leading '
          'edge is')
    g.inp('Hand Trail', 'FLOAT', 0.12, 0.0, 1.0, subtype='FACTOR', key='HTrail', description='How far behind it its '
          'spikes take to fall back (a share of a turn)')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The fluid (Ferrofluid surface)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    fps = nb.math('MAXIMUM', g.socket('FPS'), 1.0)
    R = nb.math('MAXIMUM', g.socket('Radius'), 0.01)
    bass = nb.math('MAXIMUM', _smooth(nb, C, 'ch_bass'), 0.0)
    kick_now = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    bar = _smooth(nb, C, 'ch_bar')
    spin = nb.mul(nb.mul(bar, g.socket('Spin')), TAU)
    # (v47: the beat - a pulse standing every spike up on each beat, a snap round on each, a clock hand once a bar)
    bt = _beat_clock(nb, C, bar, g.socket('BEase'))
    spin = nb.madd(nb.mul(g.socket('BSpin'), nb.add(bt['count'], bt['ease'])), TAU, spin)
    pulse = nb.mul(nb.mul(nb.math('EXPONENT', nb.mul(bt['phase'], nb.mul(g.socket('BPDecay'), -1.0))),
                          nb.madd(bt['down'], g.socket('BPDown'), 1.0)),
                   nb.mixf(g.socket('BPFollow'), 1.0, nb.clamp(_smooth(nb, C, 'ch_drums'), 0.0, 1.0)))
    hsteps = nb.math('MAXIMUM', g.socket('HSteps'), 1.0)
    hand = nb.div(nb.math('FLOOR', nb.mul(nb.math('FRACT', bar), hsteps)), hsteps)      # (turns round, stepped)

    def band_lvl(cz):
        """The band of a belt at height cz (1 the top, -1 the bottom) and its level."""
        band = nb.mixf(nb.mul(nb.sub(1.0, cz), 0.5), g.socket('BandLo'), g.socket('BandHi'))
        return nb.math('POWER', nb.math('MAXIMUM', C.spec_at(src, C.frame, band), 0.0), g.socket('Curve'))

    def ripple(cz):
        """The kick's ripple at the belt cz: the kick as it was when a ripple leaving the top got here, less a moment
        before - a crest, then a trough."""
        arc = nb.mul(nb.math('ARCCOSINE', nb.clamp(cz, -1.0, 1.0)), R)
        te = nb.sub(C.frame, nb.mul(nb.div(arc, nb.math('MAXIMUM', g.socket('RSpeed'), 0.01)), fps))
        return nb.sub(_at_t(nb, C, 'ch_kick', te), _at_t(nb, C, 'ch_kick', nb.sub(te, 2.0)))
    nb.next_col()
    # ---- the spikes: a point each of an icosphere, its height worked out once
    sites = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': g.socket('Spikes')}).outputs['Mesh']
    _sx, _sy, sz = nb.sep(nb.position())
    lvl = band_lvl(sz)
    F = nb.madd(g.socket('Bass'), bass, nb.mul(g.socket('Spectrum'), lvl))
    rip = ripple(sz)
    hs = nb.mul(nb.math('MAXIMUM', nb.sub(F, g.socket('Threshold')), 0.0),
                nb.madd(nb.math('MAXIMUM', rip, 0.0), g.socket('RSpikes'), 1.0))
    # (v47: the beat's pulse, and the clock hand - a meridian of spikes, the ball's turn taken off so it goes round
    # as you see it: its leading edge Hand Width wide, its spikes behind falling back over Hand Trail of a turn)
    ahead = nb.sub(nb.math('FRACT', nb.add(nb.sub(nb.add(nb.div(nb.math('ARCTAN2', _sy, _sx), TAU), nb.div(spin, TAU)),
                                                  hand), 0.5)), 0.5)
    lead = nb.math('MAXIMUM', nb.sub(1.0, nb.div(nb.mul(nb.math('ABSOLUTE', ahead), TAU),
                                                 nb.math('MAXIMUM', g.socket('HWidth'), 0.001))), 0.0)
    trail = nb.mul(nb.math('EXPONENT', nb.div(nb.math('MINIMUM', ahead, 0.0), nb.math('MAXIMUM', g.socket('HTrail'),
                                                                                       0.001))),
                   nb.compare('LESS_THAN', ahead, 0.0))
    hs = nb.madd(g.socket('BPulse'), pulse, hs)
    hmask = nb.math('MAXIMUM', lead, trail)
    hs = nb.madd(g.socket('BHand'), hmask, hs)
    sites = nb.store(sites, 'mxf_h', nb.mul(hs, g.socket('SpikeH')))
    sites = nb.store(sites, 'mxf_l', nb.madd(nb.mul(g.socket('BHand'), hmask), 0.35, lvl))     # (the hand glows)
    # (the spacing: from a site to its nearest neighbour - the icosphere's edge)
    spacing = nb.div(2.0, nb.math('POWER', 2.0, g.socket('Spikes')))
    nb.next_col()
    # ---- the ball: each point of a fine icosphere lifted by its nearest spike's cone
    # (a UV sphere: quick to make every frame, as an icosphere this fine is not; its poles under a spike each)
    seg = nb.math('POWER', 2.0, g.socket('Detail'))
    ball = nb.node('GeometryNodeMeshUVSphere', {'Segments': nb.float_to_int(nb.mul(seg, 2.0), 'ROUND'),
                                                'Rings': nb.float_to_int(seg, 'ROUND'), 'Radius': 1.0}).outputs['Mesh']
    nn = nb.vmath('NORMALIZE', nb.position())
    near = nb.node('GeometryNodeSampleNearest', props={'domain': 'POINT'},
                   inputs={'Geometry': sites, 'Sample Position': nn}).outputs[0]
    sdir = nb.vmath('NORMALIZE', nb.sample_index(sites, nb.position(), near, data_type='FLOAT_VECTOR'))
    d = nb.vmath('DISTANCE', nn, sdir)
    w = nb.math('MAXIMUM', nb.mul(g.socket('SpikeW'), spacing), 0.001)
    prof = nb.math('POWER', nb.math('MAXIMUM', nb.sub(1.0, nb.div(d, w)), 0.0), g.socket('Sharpness'))
    ball = nb.store(ball, 'mxf_s', nb.mul(nb.sample_index(sites, nb.named('mxf_h'), near), prof))
    ball = nb.store(ball, 'mxf_l', nb.sample_index(sites, nb.named('mxf_l'), near))
    # (the ripple on the ball itself, by its height: from a table of 129 heights, top to bottom - a frame's
    # worth of it worked out once, not at every point)
    lat = nb.node('GeometryNodePoints', {'Count': 129, 'Radius': 0.01}).outputs[0]
    lat = nb.store(lat, 'mxf_r', ripple(nb.sub(1.0, nb.div(nb.index(), 64.0))))
    _bx, _by, bz = nb.sep(nn)
    li_ = nb.float_to_int(nb.mul(nb.sub(1.0, nb.clamp(bz, -1.0, 1.0)), 64.0), 'ROUND')
    ball = nb.store(ball, 'mxf_r', nb.sample_index(lat, nb.named('mxf_r'), li_))
    base_r = nb.add(nb.add(R, nb.mul(bass, g.socket('Breathe'))), nb.mul(nb.named('mxf_r'), g.socket('Ripple')))
    ball = nb.node('GeometryNodeSetPosition', {'Geometry': ball, 'Position': nb.vmath(
        'SCALE', nn, scale=nb.add(base_r, nb.named('mxf_s')))}).outputs[0]
    sh = nb.div(nb.named('mxf_s'), nb.math('MAXIMUM', g.socket('SpikeH'), 0.001))
    ball = nb.store(ball, 'mx_part', 0.0)
    ball = nb.store(ball, 'mx_lvl', nb.mul(nb.named('mxf_l'), g.socket('TipGlow')))
    ball = nb.store(ball, 'mx_hit', nb.math('MAXIMUM', nb.named('mxf_r'), 0.0))
    ball = _store_all(nb, ball, nb.clamp(sh, 0.0, 2.0), 0.0, nb.clamp(nb.mul(nb.sub(1.0, bz), 0.5), 0.0, 1.0),
                      kick_now)
    ball = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': ball, 'Shade Smooth': True}).outputs[0]
    ball = nb.node('GeometryNodeTransform', {'Geometry': ball, 'Rotation': nb.node(
        'FunctionNodeEulerToRotation', {'Euler': nb.xyz(0.0, 0.0, spin)}).outputs[0]}).outputs[0]
    # ---- the magnet it floats over: a black stand
    stand = nb.node('GeometryNodeMeshCylinder', {'Vertices': 64, 'Radius': nb.mul(R, 0.42),
                                                 'Depth': g.socket('Stand')}).outputs['Mesh']
    stand = nb.node('GeometryNodeTransform', {'Geometry': stand, 'Translation': nb.xyz(0.0, 0.0, nb.sub(
        nb.mul(nb.add(R, g.socket('SpikeH')), -1.05), nb.mul(g.socket('Stand'), 0.5)))}).outputs[0]
    stand = nb.store(nb.store(nb.store(stand, 'mx_part', 1.0), 'mx_lvl', 0.0), 'mx_hit', 0.0)
    stand = _store_all(nb, stand, 0.0, 0.0, 1.0, kick_now)
    stand = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'}, inputs={
        'Switch': nb.compare('GREATER_THAN', g.socket('Stand'), 0.0), 'True': stand}).outputs[0]
    geo = _join(nb, ball, stand)
    geo = nb.store(geo, 'mx_glow', drop)
    geo = _remove(nb, geo, 'mxf_s', 'mxf_l', 'mxf_r', 'mxf_h')
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Bass')
    t['mx_version'] = V46_CHANGED['MX FerroSphere']
    return t


# ------------------------------------------------------------------------------------ MX Galaxy
GOLDEN = math.pi * (3.0 - math.sqrt(5.0))
# (the galaxy's hits: the kick in the core, a spiral arm each for the snare, the hats, the bass's notes, the voice's
# syllables - (label, how its onsets are found, its arm's angle))
GALAXY_ARMS = (('Snare', 'ch_snare', 0.0), ('Hats', 'ch_hats', math.pi / 2.0), ('Bass', 'ch_bass_hit', math.pi),
               ('Vocals', 'spec_vocals', 3.0 * math.pi / 2.0))


def build_galaxy():
    """v46 (Kick Sunflower's variant): every hit of the song so far a star - the kicks packed in the core on the
    golden angle as the sunflower's florets, the snare's, the hats', the bass's notes and the voice's syllables each
    along a spiral arm of their own, sqrt(n / all of them) of the way out - so the galaxy is full grown as the song
    ends; the newest flashing as it lands, the dust of the arms faint between."""
    t = new_tree('MX Galaxy')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Galaxy')
    g.inp('Radius', 'FLOAT', 4.0, 0.1, 200.0, subtype='DISTANCE', description='The galaxy when the song ends')
    g.inp('Core', 'FLOAT', 0.22, 0.01, 0.9, subtype='FACTOR', description='The core of kicks, a share of the radius')
    g.inp('Fill', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='0: the galaxy grows to its full size by the '
          'song\'s end; 1: always full, its stars packing closer as they come')
    g.inp('Wind', 'FLOAT', 2.4, -10.0, 10.0, description='How tightly the arms wind (radians a factor e out)')
    g.inp('Arm Width', 'FLOAT', 0.32, 0.0, 3.0, key='ArmW', description='How widely the stars scatter about their arm '
          '(radians)')
    g.inp('Thickness', 'FLOAT', 0.12, 0.0, 10.0, subtype='DISTANCE', description='How thick the disc is, and the core '
          'twice that')
    g.inp('Spin', 'FLOAT', 0.03, -4.0, 4.0, description='How fast the galaxy turns (turns a bar)')
    g.inp('Star Size', 'FLOAT', 0.045, 0.001, 2.0, subtype='DISTANCE', key='StarSize')
    g.inp('Dust', 'INT', 2600, 0, 100000, description='Faint stars along the arms, besides the hits')
    g.inp('Vocal Threshold', 'FLOAT', 0.7, 0.0, 20.0, key='VThr', description='How much the voice\'s spectrum must '
          'rise for a syllable')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.panel('Light')
    g.inp('Flash', 'FLOAT', 4.0, 0.0, 50.0, description='How bright a star flashes as its hit lands')
    g.inp('Glow Hits', 'FLOAT', 8.0, 0.1, 500.0, key='GlowHits', description='How many of each arm\'s latest stars '
          'still glow')
    g.inp('Rest', 'FLOAT', 0.35, 0.0, 10.0, description='A star\'s glow at rest')
    g.inp('Dust Glow', 'FLOAT', 0.12, 0.0, 10.0, key='DustGlow')
    g.inp('Core Glow', 'FLOAT', 0.5, 0.0, 20.0, key='CoreGlow', description='How much the core breathes with the bass')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The stars (Galaxy surface: each arm\'s stars in its own colour)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    fps = nb.math('MAXIMUM', g.socket('FPS'), 1.0)
    R = nb.math('MAXIMUM', g.socket('Radius'), 0.01)
    Rc = nb.mul(R, g.socket('Core'))
    kick_now = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    bass = nb.clamp(_smooth(nb, C, 'ch_bass'), 0.0, 1.0)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    spin = nb.mul(nb.mul(_smooth(nb, C, 'ch_bar'), g.socket('Spin')), TAU)
    seed = g.socket('Seed')
    star = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': 2}).outputs['Mesh']
    fnow = nb.math('FLOOR', C.frame)
    nb.next_col()

    def hits_of(onset, key):
        """A point a song frame, kept where `onset` (a field over the frames) fires and not after now; n its count
        from the song's start (1 the first), and the song's total."""
        pts = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(C.n_frames, 'ROUND'), 'Radius': 0.01}
                      ).outputs[0]
        pts = nb.store(pts, 'mxg_on', onset)
        on = nb.named('mxg_on')
        pts = nb.store(pts, 'mxg_n', _accumulate(nb, on))
        tot = nb.node('GeometryNodeAttributeStatistic', props={'data_type': 'FLOAT', 'domain': 'POINT'},
                      inputs={'Geometry': pts, 'Attribute': on}).outputs['Sum']
        cnt_now = nb.node('GeometryNodeAttributeStatistic', props={'data_type': 'FLOAT', 'domain': 'POINT'}, inputs={
            'Geometry': pts, 'Attribute': on, 'Selection': nb.compare('LESS_EQUAL', nb.index(), fnow)}).outputs['Sum']
        pts = nb.store(pts, 'mxg_f', nb.index())
        keep = nb.mul(nb.compare('GREATER_THAN', on, 0.5), nb.compare('LESS_EQUAL', nb.index(), fnow))
        pts = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT'}, inputs={
            'Geometry': pts, 'Selection': nb.compare('LESS_THAN', keep, 0.5)}).outputs[0]
        n_eff = nb.math('MAXIMUM', nb.mixf(g.socket('Fill'), tot, cnt_now), 1.0)
        return pts, n_eff, cnt_now

    def light(pts, cnt_now, n_val, f_val):
        age = nb.div(nb.sub(C.frame, f_val), fps)
        ago_n = nb.sub(cnt_now, n_val)
        fl = nb.add(nb.mul(nb.math('EXPONENT', nb.mul(age, -3.0)), g.socket('Flash')),
                    nb.mul(nb.math('EXPONENT', nb.div(nb.mul(ago_n, -1.0), g.socket('GlowHits'))), 1.0))
        pts = nb.store(pts, 'mxg_l', nb.add(g.socket('Rest'), fl))
        pts = nb.store(pts, 'mxg_h', nb.math('EXPONENT', nb.mul(age, -4.0)))
        pop = nb.mul(nb.clamp(nb.mul(age, 14.0), 0.0, 1.0), nb.madd(nb.math('EXPONENT', nb.mul(age, -8.0)), 0.8,
                                                                      1.0))
        return pts, pop
    # ---- the core: the kicks on the golden angle (Kick Sunflower's florets), a little thicker than the disc
    f = nb.index()
    kc = nb.math('ROUND', C.chan_at('ch_kick_acc', f))
    kp = nb.math('ROUND', C.chan_at('ch_kick_acc', nb.sub(f, 1.0)))
    first = nb.mul(nb.compare('LESS_THAN', f, 0.5), nb.compare('GREATER_THAN', kc, 0.5))
    core, n_k, now_k = hits_of(nb.math('MAXIMUM', nb.compare('GREATER_THAN', kc, kp), first), 0)
    nn = nb.named('mxg_n')
    rr = nb.mul(Rc, nb.math('SQRT', nb.div(nb.math('MAXIMUM', nb.sub(nn, 0.5), 0.0), n_k)))
    th = nb.mul(nn, GOLDEN)
    zz = nb.mul(_rand(nb, -1.0, 1.0, nb.float_to_int(nn, 'ROUND'), nb.add(seed, 21)), nb.mul(
        g.socket('Thickness'), nb.sub(1.0, nb.div(rr, nb.math('MAXIMUM', Rc, 0.001)))))
    core = nb.node('GeometryNodeSetPosition', {'Geometry': core, 'Position': nb.xyz(
        nb.mul(rr, nb.math('COSINE', th)), nb.mul(rr, nb.math('SINE', th)), nb.mul(zz, 2.0))}).outputs[0]
    core, pop = light(core, now_k, nn, nb.named('mxg_f'))
    rho_k = nb.mul(g.socket('StarSize'), 1.2)
    core = nb.node('GeometryNodeInstanceOnPoints', {'Points': core, 'Instance': star,
                                                    'Scale': nb.mul(rho_k, pop)}).outputs[0]
    core = nb.node('GeometryNodeRealizeInstances', {'Geometry': core}).outputs[0]
    core = nb.store(core, 'mx_stem', 0.0)
    pieces = [core]
    nb.next_col()
    # ---- the arms: each its hits along a logarithmic spiral from the core out, scattered about it
    for k, (lab, ch, ang0) in enumerate(GALAXY_ARMS):
        if ch.startswith('spec_'):
            fl0 = _flux(nb, C, _string(nb, ch), f, 1.0)
            flm = _flux(nb, C, _string(nb, ch), nb.sub(f, 1.0), 1.0)
            flp = _flux(nb, C, _string(nb, ch), nb.add(f, 1.0), 1.0)
            onset = nb.mul(nb.mul(nb.compare('GREATER_THAN', fl0, g.socket('VThr')), nb.compare('GREATER_EQUAL', fl0,
                                                                                                 flm)),
                           nb.compare('GREATER_THAN', fl0, flp))
        else:
            onset = nb.mul(nb.compare('GREATER_THAN', C.chan_at(ch, f), 0.5),
                           nb.compare('LESS_EQUAL', C.chan_at(ch, nb.sub(f, 1.0)), 0.5))
        arm, n_s, now_s = hits_of(onset, k + 1)
        nn = nb.named('mxg_n')
        q = nb.math('SQRT', nb.div(nb.math('MAXIMUM', nb.sub(nn, 0.5), 0.0), n_s))
        ident = nb.float_to_int(nn, 'ROUND')
        jr = _rand(nb, -0.06, 0.06, ident, nb.add(seed, 31 + k))
        rr = nb.mixf(nb.clamp(nb.add(q, jr), 0.0, 1.0), Rc, R)          # (the Mix node clamps its factor too)
        th = nb.add(nb.add(ang0, nb.mul(g.socket('Wind'), nb.math('LOGARITHM', nb.div(rr, nb.math('MAXIMUM', Rc,
                                                                                                    0.001)),
                                                                     math.e))),
                    nb.mul(_rand(nb, -1.0, 1.0, ident, nb.add(seed, 41 + k)), g.socket('ArmW')))
        zz = nb.mul(_rand(nb, -1.0, 1.0, ident, nb.add(seed, 51 + k)), g.socket('Thickness'))
        arm = nb.node('GeometryNodeSetPosition', {'Geometry': arm, 'Position': nb.xyz(
            nb.mul(rr, nb.math('COSINE', th)), nb.mul(rr, nb.math('SINE', th)), zz)}).outputs[0]
        arm, pop = light(arm, now_s, nn, nb.named('mxg_f'))
        arm = nb.node('GeometryNodeInstanceOnPoints', {'Points': arm, 'Instance': star,
                                                       'Scale': nb.mul(g.socket('StarSize'), pop)}).outputs[0]
        arm = nb.node('GeometryNodeRealizeInstances', {'Geometry': arm}).outputs[0]
        arm = nb.store(arm, 'mx_stem', float(k + 1))
        pieces.append(arm)
        nb.next_col()
    stars = _join(nb, *pieces)
    stars = nb.store(stars, 'mx_part', 0.0)
    stars = nb.store(stars, 'mx_rest', nb.named('mxg_l'))
    stars = nb.store(stars, 'mx_hit', nb.named('mxg_h'))
    # ---- the dust: faint stars strewn along the four arms and round the core, the same every frame
    dust = nb.node('GeometryNodePoints', {'Count': g.socket('Dust'), 'Radius': 0.01}).outputs[0]
    di = nb.index()
    dq = nb.math('POWER', _rand(nb, 0.0, 1.0, di, nb.add(seed, 61)), 0.7)
    drr = nb.mixf(dq, nb.mul(Rc, 0.4), nb.mul(R, 1.08))
    arm_k = nb.math('FLOOR', _rand(nb, 0.0, 3.999, di, nb.add(seed, 62)))
    dth = nb.add(nb.add(nb.mul(arm_k, math.pi / 2.0), nb.mul(g.socket('Wind'), nb.math(
        'LOGARITHM', nb.math('MAXIMUM', nb.div(drr, nb.math('MAXIMUM', Rc, 0.001)), 0.05), math.e))),
        nb.mul(_rand(nb, -1.0, 1.0, di, nb.add(seed, 63)), nb.mul(g.socket('ArmW'), 1.6)))
    dz = nb.mul(_rand(nb, -1.0, 1.0, di, nb.add(seed, 64)), g.socket('Thickness'))
    dust = nb.node('GeometryNodeSetPosition', {'Geometry': dust, 'Position': nb.xyz(
        nb.mul(drr, nb.math('COSINE', dth)), nb.mul(drr, nb.math('SINE', dth)), dz)}).outputs[0]
    dsc = nb.mul(g.socket('StarSize'), _rand(nb, 0.15, 0.45, di, nb.add(seed, 65)))
    dust = nb.node('GeometryNodeInstanceOnPoints', {'Points': dust, 'Instance': star, 'Scale': dsc}).outputs[0]
    dust = nb.node('GeometryNodeRealizeInstances', {'Geometry': dust}).outputs[0]
    dust = nb.store(nb.store(nb.store(dust, 'mx_part', 1.0), 'mx_stem', 5.0), 'mx_hit', 0.0)
    dust = nb.store(dust, 'mx_rest', g.socket('DustGlow'))
    # ---- the core's glow: a soft disc under it all, breathing with the bass
    glow = nb.node('GeometryNodeMeshCircle', props={'fill_type': 'TRIANGLE_FAN'},
                   inputs={'Vertices': 64, 'Radius': nb.mul(Rc, 1.6)}).outputs[0]
    glow = nb.node('GeometryNodeTransform', {'Geometry': glow, 'Translation': nb.xyz(0.0, 0.0, nb.mul(
        g.socket('Thickness'), -3.0))}).outputs[0]
    gx, gy, _gz = nb.sep(nb.position())
    glow = nb.store(glow, 'mx_u', nb.div(_len2(nb, gx, gy), nb.math('MAXIMUM', nb.mul(Rc, 1.6), 0.001)))
    glow = nb.store(nb.store(nb.store(glow, 'mx_part', 2.0), 'mx_stem', 0.0), 'mx_hit', 0.0)
    glow = nb.store(glow, 'mx_rest', nb.mul(nb.madd(bass, 0.6, 0.4), g.socket('CoreGlow')))
    geo = _join(nb, stars, dust, glow)
    geo = nb.node('GeometryNodeTransform', {'Geometry': geo, 'Rotation': nb.node(
        'FunctionNodeEulerToRotation', {'Euler': nb.xyz(0.0, 0.0, spin)}).outputs[0]}).outputs[0]
    geo = nb.store(nb.store(nb.store(geo, 'mx_glow', drop), 'mx_kick', kick_now), 'mx_age', 0.0)
    geo = nb.store(geo, 'mx_val', 0.0)
    geo = _remove(nb, geo, 'mxg_on', 'mxg_n', 'mxg_f', 'mxg_l', 'mxg_h')
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    t['mx_version'] = V46_VERSION
    return t


# ------------------------------------------------------------------------------------ MX Horizon
def build_horizon():
    """v46: a black hole whose accretion disc is the spectrum - each band a ring of gas (the lows close in, the highs
    far out), as bright as its band, orbiting at its own speed (Kepler's: the inner rings fastest) - the side coming
    toward you brighter; the disc's far side bent up over the shadow and under it (its lensed image, a halo facing you);
    every kick a flare running out through the disc, the voice lighting the jets."""
    t = new_tree('MX Horizon')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum whose bands are the disc\'s rings')
    g.inp('Low Band', 'FLOAT', 0.0, 0.0, 511.0, key='BandLo', description='The band of the innermost ring')
    g.inp('High Band', 'FLOAT', 48.0, 0.0, 511.0, key='BandHi', description='The band of the outermost ring')
    g.inp('Curve', 'FLOAT', 1.4, 0.2, 6.0)
    g.panel('Hole')
    g.inp('Shadow', 'FLOAT', 0.6, 0.01, 50.0, subtype='DISTANCE', description='The black hole\'s shadow')
    g.inp('Inner Edge', 'FLOAT', 2.2, 1.0, 20.0, key='Rin', description='The disc\'s inner edge, x the shadow')
    g.inp('Outer Edge', 'FLOAT', 7.5, 1.5, 50.0, key='Rout', description='The disc\'s outer edge, x the shadow')
    g.inp('Rings', 'INT', 72, 4, 1000, description='Points across the disc')
    g.inp('Round', 'INT', 256, 8, 4000, description='Points round the disc')
    g.inp('Orbit', 'FLOAT', 0.6, -20.0, 20.0, description='Turns a second of the innermost ring (the outer slower, as '
          'Kepler\'s law)')
    g.inp('Doppler', 'FLOAT', 0.55, 0.0, 2.0, description='How much brighter the side coming toward you is')
    g.inp('View Elevation', 'FLOAT', 0.14, -1.5, 1.5, subtype='ANGLE', key='ViewEl', description='How far above the '
          'disc you look from (the halo faces you)')
    g.inp('Halo', 'FLOAT', 0.6, 0.0, 10.0, description='How bright the disc\'s lensed image round the shadow is')
    g.panel('Music')
    g.inp('Flare', 'FLOAT', 1.6, 0.0, 50.0, description='How bright each kick\'s flare running out through the disc is')
    g.inp('Flare Speed', 'FLOAT', 5.0, 0.1, 200.0, key='FSpeed', description='How fast it runs out (metres a second)')
    g.inp('Jets', 'FLOAT', 0.0, 0.0, 50.0, description='How bright the voice makes the jets from its poles (0: no '
          'jets - v47, round 19: "can u remove the blue thing going in center top bottom")')
    g.inp('Jet Length', 'FLOAT', 6.0, 0.0, 200.0, subtype='DISTANCE', key='JetL')
    g.inp('Stars', 'INT', 1500, 0, 100000)
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The hole and its disc (Horizon surface)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    fps = nb.math('MAXIMUM', g.socket('FPS'), 1.0)
    now = nb.div(C.frame, fps)
    rs = nb.math('MAXIMUM', g.socket('Shadow'), 0.001)
    rin = nb.mul(rs, g.socket('Rin'))
    rout = nb.mul(rs, nb.math('MAXIMUM', g.socket('Rout'), nb.add(g.socket('Rin'), 0.1)))
    kick_now = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    vox = nb.clamp(_smooth(nb, C, 'ch_vocals'), 0.0, 1.0)
    hats = nb.math('MAXIMUM', _smooth(nb, C, 'ch_hats'), 0.0)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    el = g.socket('ViewEl')
    nb.next_col()
    # ---- the disc: an annulus, its point at (r, phi) storing its ring's band level, its orbit-turned angle, the
    # Doppler boost of its side, the kick's flare as it passes
    nr = nb.math('MAXIMUM', g.socket('Rings'), 2.0)
    nphi = nb.math('MAXIMUM', g.socket('Round'), 3.0)
    disc = nb.node('GeometryNodeMeshGrid', {'Size X': 1.0, 'Size Y': 1.0, 'Vertices X': nb.float_to_int(nr, 'ROUND'),
                                            'Vertices Y': nb.float_to_int(nphi, 'ROUND')}).outputs[0]
    gx, gy, _gz = nb.sep(nb.position())
    uu = nb.add(gx, 0.5)                                              # (0 the inner edge, 1 the outer)
    phi = nb.mul(nb.add(gy, 0.5), TAU)
    rr = nb.mixf(uu, rin, rout)
    disc = nb.store(nb.store(nb.store(disc, 'mxh_u', uu), 'mxh_phi', phi), 'mxh_r', rr)
    un, pn, rn = nb.named('mxh_u'), nb.named('mxh_phi'), nb.named('mxh_r')
    band = nb.mixf(nb.math('POWER', un, 0.8), g.socket('BandLo'), g.socket('BandHi'))
    lvl = nb.math('POWER', nb.math('MAXIMUM', C.spec_at(src, C.frame, band), 0.0), g.socket('Curve'))
    disc = nb.store(disc, 'mx_lvl', lvl)
    omega = nb.mul(nb.mul(g.socket('Orbit'), TAU), nb.math('POWER', nb.div(rin, rn), 1.5))
    disc = nb.store(disc, 'mx_flow', nb.sub(pn, nb.mul(omega, now)))
    # (counter-clockwise from above: at angle phi it moves along (-sin phi, cos phi); toward you, the camera at -y,
    # where -cos phi > 0 - the left side - by more close in)
    beta = nb.mul(g.socket('Doppler'), nb.math('SQRT', nb.div(rin, rn)))
    disc = nb.store(disc, 'mx_dopp', nb.math('MAXIMUM', nb.add(1.0, nb.mul(beta, nb.mul(nb.math('COSINE', pn),
                                                                                          -1.0))), 0.05))
    te = nb.sub(C.frame, nb.mul(nb.div(nb.sub(rn, rin), nb.math('MAXIMUM', g.socket('FSpeed'), 0.01)), fps))
    disc = nb.store(disc, 'mx_hit', nb.mul(nb.math('MAXIMUM', nb.sub(_at_t(nb, C, 'ch_kick', te), _at_t(
        nb, C, 'ch_kick', nb.sub(te, 1.5))), 0.0), g.socket('Flare')))
    disc = nb.store(disc, 'mx_u', un)
    halo = disc
    disc = nb.node('GeometryNodeSetPosition', {'Geometry': disc, 'Position': nb.xyz(
        nb.mul(rn, nb.math('COSINE', pn)), nb.mul(rn, nb.math('SINE', pn)), 0.0)}).outputs[0]
    disc = nb.store(nb.store(disc, 'mx_part', 0.0), 'mx_rest', 1.0)
    # ---- its lensed image: the same disc wrapped round the shadow in the plane facing you, rho from just outside
    # the photon ring out, the far side over the top
    rho = nb.mul(rs, nb.madd(nb.math('POWER', un, 0.6), 0.6, 1.3))
    ce, se = nb.math('COSINE', el), nb.math('SINE', el)
    # (the plane facing you: x across, and up tilted back by the elevation - (0, sin el, cos el))
    hx = nb.mul(rho, nb.math('COSINE', pn))
    hup = nb.mul(rho, nb.math('SINE', pn))
    halo = nb.node('GeometryNodeSetPosition', {'Geometry': halo, 'Position': nb.xyz(
        hx, nb.mul(hup, se), nb.mul(hup, ce))}).outputs[0]
    halo = nb.store(nb.store(halo, 'mx_part', 1.0), 'mx_rest', g.socket('Halo'))
    nb.next_col()
    # ---- the photon ring, the shadow, the jets, the stars
    pr = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 256, 'Radius': nb.mul(rs, 1.08)}).outputs['Curve']
    pr = nb.node('GeometryNodeCurveToMesh', {'Curve': pr, 'Profile Curve': nb.node(
        'GeometryNodeCurvePrimitiveCircle', {'Resolution': 6, 'Radius': nb.mul(rs, 0.025)}).outputs['Curve']}
        ).outputs[0]
    pr = nb.node('GeometryNodeTransform', {'Geometry': pr, 'Rotation': nb.node(
        'FunctionNodeEulerToRotation', {'Euler': nb.xyz(nb.sub(math.pi / 2.0, el), 0.0, 0.0)}).outputs[0]}
        ).outputs[0]
    pr = nb.store(nb.store(nb.store(pr, 'mx_part', 2.0), 'mx_rest', nb.madd(kick_now, 0.6, 1.0)), 'mx_lvl', 1.0)
    hole = nb.node('GeometryNodeMeshUVSphere', {'Segments': 64, 'Rings': 32, 'Radius': rs}).outputs['Mesh']
    hole = nb.store(nb.store(nb.store(hole, 'mx_part', 3.0), 'mx_rest', 0.0), 'mx_lvl', 0.0)
    jet = nb.node('GeometryNodeMeshCone', {'Vertices': 32, 'Side Segments': 24, 'Radius Top': nb.mul(rs, 0.3),
                                           'Radius Bottom': nb.mul(rs, 0.08), 'Depth': g.socket('JetL')}).outputs[
        'Mesh']
    jet = nb.node('GeometryNodeTransform', {'Geometry': jet, 'Translation': nb.xyz(0.0, 0.0, nb.mul(rs, 0.6))}
                  ).outputs[0]                                        # (a cone runs from 0 up to its depth)
    jx, jy, jz = nb.sep(nb.position())
    jet = nb.store(jet, 'mx_u', nb.div(nb.math('ABSOLUTE', jz), nb.math('MAXIMUM', nb.add(g.socket('JetL'), rs),
                                                                         0.01)))
    jet = nb.store(jet, 'mx_flow', nb.sub(nb.math('ABSOLUTE', jz), nb.mul(now, 6.0)))
    jet2 = nb.node('GeometryNodeTransform', {'Geometry': jet, 'Scale': (1.0, 1.0, -1.0)}).outputs[0]
    jet2 = nb.node('GeometryNodeFlipFaces', {'Mesh': jet2}).outputs[0]
    jets = _join(nb, jet, jet2)
    jets = nb.store(nb.store(nb.store(jets, 'mx_part', 4.0), 'mx_rest', nb.mul(vox, g.socket('Jets'))), 'mx_lvl',
                    1.0)
    jets = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'}, inputs={
        'Switch': nb.compare('GREATER_THAN', g.socket('Jets'), 0.0), 'True': jets}).outputs[0]
    stars = nb.node('GeometryNodePoints', {'Count': g.socket('Stars'), 'Radius': 0.01}).outputs[0]
    si = nb.index()
    sdir = nb.vmath('NORMALIZE', nb.xyz(_rand(nb, -1.0, 1.0, si, 71), _rand(nb, 0.2, 1.0, si, 72),
                                        _rand(nb, -1.0, 1.0, si, 73)))
    stars = nb.node('GeometryNodeSetPosition', {'Geometry': stars, 'Position': nb.vmath('SCALE', sdir, scale=60.0)}
                    ).outputs[0]
    twinkle = nb.madd(nb.mul(hats, _rand(nb, 0.0, 1.0, si, nb.add(nb.float_to_int(C.frame, 'FLOOR'), 74))), 1.5, 0.5)
    ico = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': 1}).outputs['Mesh']
    stars = nb.store(stars, 'mxh_tw', nb.mul(twinkle, _rand(nb, 0.2, 1.0, si, 75)))
    stars = nb.node('GeometryNodeInstanceOnPoints', {'Points': stars, 'Instance': ico,
                                                     'Scale': _rand(nb, 0.02, 0.07, si, 76)}).outputs[0]
    stars = nb.node('GeometryNodeRealizeInstances', {'Geometry': stars}).outputs[0]
    stars = nb.store(nb.store(nb.store(stars, 'mx_part', 5.0), 'mx_rest', nb.named('mxh_tw')), 'mx_lvl', 1.0)
    geo = _join(nb, disc, halo, pr, hole, jets, stars)
    geo = nb.store(nb.store(nb.store(geo, 'mx_glow', drop), 'mx_kick', kick_now), 'mx_age', 0.0)
    geo = nb.store(geo, 'mx_val', 0.0)
    geo = _remove(nb, geo, 'mxh_u', 'mxh_phi', 'mxh_r', 'mxh_tw')
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    t['mx_version'] = V46_CHANGED['MX Horizon']
    return t


# ------------------------------------------------------------------------------------ MX KineticRain
def build_kinetic_rain():
    """v46: a kinetic sculpture - a grid of metal drops hung from the ceiling on wires, raised and lowered by their
    winches into one moving surface the music draws: each ring of drops out from the middle on its own band of the
    spectrum (the lows in the middle), every kick a wave running out across them, the snare a turning swirl, the
    voice lifting the middle - smoothed as winches move, so the surface flows."""
    t = new_tree('MX KineticRain')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum whose bands raise the rings of drops')
    g.inp('Low Band', 'FLOAT', 1.0, 0.0, 511.0, key='BandLo', description='The band of the drops in the middle')
    g.inp('High Band', 'FLOAT', 40.0, 0.0, 511.0, key='BandHi', description='The band of the drops at the edge')
    g.inp('Curve', 'FLOAT', 1.2, 0.2, 6.0)
    g.panel('Sculpture')
    g.inp('Drops', 'INT', 26, 2, 200, description='Drops along each side of the grid')
    g.inp('Spacing', 'FLOAT', 0.34, 0.01, 10.0, subtype='DISTANCE')
    g.inp('Ceiling', 'FLOAT', 6.5, 0.1, 100.0, subtype='DISTANCE', description='Where the wires hang from')
    g.inp('Rest Height', 'FLOAT', 2.6, 0.0, 100.0, subtype='DISTANCE', key='RestH', description='The drops\' middle '
          'height')
    g.inp('Drop Size', 'FLOAT', 0.07, 0.001, 2.0, subtype='DISTANCE', key='DropSize')
    g.inp('Round', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', description='1: the grid cut round, 0: square')
    g.inp('Show Ceiling', 'BOOL', False, key='ShowCeiling', description='The black panel the wires hang from (off: '
          'they rise into the dark)')
    g.panel('Motion')
    g.inp('Spectrum Height', 'FLOAT', 1.3, 0.0, 50.0, subtype='DISTANCE', key='SpecH', description='How far its band '
          'raises a ring of drops')
    g.inp('Wave', 'FLOAT', 0.45, 0.0, 20.0, subtype='DISTANCE', description='How high each kick\'s wave runs out')
    g.inp('Wave Speed', 'FLOAT', 4.5, 0.1, 100.0, key='WSpeed', description='How fast it runs (metres a second)')
    g.inp('Swirl', 'FLOAT', 0.35, 0.0, 20.0, subtype='DISTANCE', description='How high the snare\'s turning swirl is')
    g.inp('Swell', 'FLOAT', 0.6, 0.0, 20.0, subtype='DISTANCE', description='How far the voice lifts the middle')
    g.inp('Smooth', 'FLOAT', 2.0, 0.0, 24.0, description='Frames either side the spectrum is averaged over (the '
          'winches\' ease)')
    g.panel('Light')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The drops and their wires (Kinetic surface)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    fps = nb.math('MAXIMUM', g.socket('FPS'), 1.0)
    now = nb.div(C.frame, fps)
    kick_now = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    snare = nb.math('MAXIMUM', _smooth(nb, C, 'ch_snare'), 0.0)
    vox = nb.clamp(_smooth(nb, C, 'ch_vocals'), 0.0, 1.0)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    N = nb.math('MAXIMUM', g.socket('Drops'), 2.0)
    half = nb.mul(nb.mul(nb.sub(N, 1.0), g.socket('Spacing')), 0.5)
    Rmax = nb.math('MAXIMUM', nb.mul(half, 1.0), 0.01)
    nb.next_col()
    pts = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nb.mul(N, N), 'ROUND'), 'Radius': 0.01}).outputs[0]
    idx = nb.index()
    ix = nb.math('FLOOR', nb.div(idx, N))
    iy = nb.sub(idx, nb.mul(ix, N))
    x = nb.sub(nb.mul(ix, g.socket('Spacing')), half)
    y = nb.sub(nb.mul(iy, g.socket('Spacing')), half)
    pts = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Position': nb.xyz(x, y, 0.0)}).outputs[0]
    px, py, _pz = nb.sep(nb.position())
    r = _len2(nb, px, py)
    # (cut round: the drops beyond the circle gone)
    pts = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT'}, inputs={
        'Geometry': pts, 'Selection': nb.math('MULTIPLY', nb.compare('GREATER_THAN', r, nb.mul(Rmax, 1.02)),
                                              nb.compare('GREATER_THAN', g.socket('Round'), 0.5))}).outputs[0]
    px, py, _pz = nb.sep(nb.position())
    r = _len2(nb, px, py)
    rq = nb.clamp(nb.div(r, Rmax), 0.0, 1.0)
    pts = nb.store(pts, 'mxk_r', rq)
    rn = nb.named('mxk_r')
    band = nb.mixf(rn, g.socket('BandLo'), g.socket('BandHi'))
    sm = nb.math('MAXIMUM', g.socket('Smooth'), 0.0)
    acc = None
    for o in (-1.0, -0.5, 0.0, 0.5, 1.0):
        for db in (-1.0, 0.0, 1.0):
            v = nb.math('MAXIMUM', C.spec_at(src, nb.madd(sm, o, C.frame), nb.add(band, db)), 0.0)
            acc = v if acc is None else nb.add(acc, v)
    lvl = nb.math('POWER', nb.div(acc, 15.0), g.socket('Curve'))
    pts = nb.store(pts, 'mxk_l', lvl)
    nb.next_col()
    # (every kick a wave running out from the middle: the kick as it was when the wave left, less a moment before)
    dist = nb.mul(rn, Rmax)
    te = nb.sub(C.frame, nb.mul(nb.div(dist, nb.math('MAXIMUM', g.socket('WSpeed'), 0.01)), fps))
    wave = nb.mul(nb.sub(_at_t(nb, C, 'ch_kick', te), _at_t(nb, C, 'ch_kick', nb.sub(te, 2.0))),
                  nb.math('EXPONENT', nb.mul(rn, -1.2)))
    # (the snare's swirl: two arms turning, as loud as the snare)
    ang = nb.math('ARCTAN2', py, px)
    swirl = nb.mul(nb.mul(snare, nb.math('SINE', nb.add(nb.mul(ang, 2.0), nb.sub(nb.mul(rn, 7.0), nb.mul(now, 3.0))))),
                   nb.mul(rn, nb.sub(1.0, nb.mul(rn, 0.5))))
    swell = nb.mul(vox, nb.math('EXPONENT', nb.mul(nb.mul(rn, rn), -6.0)))
    h = nb.add(g.socket('RestH'), nb.mul(g.socket('SpecH'), nb.sub(nb.named('mxk_l'), 0.35)))
    h = nb.add(h, nb.add(nb.mul(g.socket('Wave'), wave), nb.add(nb.mul(g.socket('Swirl'), swirl),
                                                                 nb.mul(g.socket('Swell'), swell))))
    h = nb.math('MINIMUM', h, nb.sub(g.socket('Ceiling'), 0.3))
    pts = nb.store(pts, 'mxk_h', h)
    pts = nb.store(pts, 'mxk_w', wave)
    nb.next_col()
    # ---- the drops: a teardrop each (pointed up toward its wire), at its height
    dm = nb.node('GeometryNodeMeshUVSphere', {'Segments': 16, 'Rings': 10, 'Radius': 1.0}).outputs['Mesh']
    dx, dy, dz = nb.sep(nb.position())
    up = nb.math('MAXIMUM', dz, 0.0)
    pinch = nb.sub(1.0, nb.mul(nb.mul(up, up), 0.85))
    dm = nb.node('GeometryNodeSetPosition', {'Geometry': dm, 'Position': nb.xyz(
        nb.mul(dx, pinch), nb.mul(dy, pinch), nb.mul(dz, nb.madd(up, 0.9, 1.0)))}).outputs[0]
    dpts = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Offset': nb.xyz(0.0, 0.0, nb.named('mxk_h'))}
                   ).outputs[0]
    drops = nb.node('GeometryNodeInstanceOnPoints', {'Points': dpts, 'Instance': dm,
                                                     'Scale': g.socket('DropSize')}).outputs[0]
    drops = nb.node('GeometryNodeRealizeInstances', {'Geometry': drops}).outputs[0]
    drops = nb.store(nb.store(drops, 'mx_part', 0.0), 'mx_lvl', nb.named('mxk_l'))
    drops = nb.store(drops, 'mx_hit', nb.math('MAXIMUM', nb.named('mxk_w'), 0.0))
    drops = nb.store(drops, 'mx_u', nb.named('mxk_r'))
    drops = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': drops, 'Shade Smooth': True}).outputs[0]
    # ---- the wires: from each drop's top up to the ceiling
    wire = nb.node('GeometryNodeMeshCylinder', {'Vertices': 5, 'Radius': 0.0025, 'Depth': 1.0}).outputs['Mesh']
    wire = nb.node('GeometryNodeTransform', {'Geometry': wire, 'Translation': (0.0, 0.0, 0.5)}).outputs[0]
    wtop = nb.add(nb.named('mxk_h'), nb.mul(g.socket('DropSize'), 1.9))
    wpts = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Offset': nb.xyz(0.0, 0.0, wtop)}).outputs[0]
    wires = nb.node('GeometryNodeInstanceOnPoints', {'Points': wpts, 'Instance': wire, 'Scale': nb.xyz(
        1.0, 1.0, nb.math('MAXIMUM', nb.sub(g.socket('Ceiling'), wtop), 0.01))}).outputs[0]
    wires = nb.node('GeometryNodeRealizeInstances', {'Geometry': wires}).outputs[0]
    wires = nb.store(nb.store(nb.store(wires, 'mx_part', 1.0), 'mx_lvl', 0.0), 'mx_hit', 0.0)
    wires = nb.store(wires, 'mx_u', 0.0)
    # ---- the ceiling: a black panel the wires hang from
    ceil = nb.node('GeometryNodeMeshCircle', props={'fill_type': 'TRIANGLE_FAN'},
                   inputs={'Vertices': 64, 'Radius': nb.mul(Rmax, 1.25)}).outputs[0]
    ceil = nb.node('GeometryNodeTransform', {'Geometry': ceil, 'Translation': nb.xyz(0.0, 0.0, g.socket('Ceiling'))}
                   ).outputs[0]
    ceil = nb.store(nb.store(nb.store(ceil, 'mx_part', 2.0), 'mx_lvl', 0.0), 'mx_hit', 0.0)
    ceil = nb.store(ceil, 'mx_u', 0.0)
    ceil = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'}, inputs={
        'Switch': g.socket('ShowCeiling'), 'True': ceil}).outputs[0]
    geo = _join(nb, drops, wires, ceil)
    geo = nb.store(nb.store(nb.store(geo, 'mx_glow', drop), 'mx_kick', kick_now), 'mx_age', 0.0)
    geo = nb.store(geo, 'mx_val', 0.0)
    geo = _remove(nb, geo, 'mxk_r', 'mxk_l', 'mxk_h', 'mxk_w')
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    t['mx_version'] = V46_VERSION
    return t


BUILDERS = {'MX WaveTunnel': build_wave_tunnel, 'MX LaserKnots': build_laser_knots, 'MX Chladni': build_chladni,
            'MX Tesla': build_tesla, 'MX FerroSphere': build_ferro_sphere, 'MX Galaxy': build_galaxy,
            'MX Horizon': build_horizon, 'MX KineticRain': build_kinetic_rain}
for _n, _b in BUILDERS.items():
    _b.version = V46_CHANGED.get(_n, V46_VERSION)
