"""v27: geometry-node visualizers from the artists' skills (their techniques, not their scenes) - part b: Ducky 3D,
Eduard_ov and Iago Mota. Each reads the baked audio like groups.py's (MX_DATA_*: plays, scrubs and renders exactly,
nothing running at render time) and stores mx_val / mx_age / mx_u / mx_kick / mx_glow, so it wears any Surface and
takes any Visualizer Effect.

  MX CrackleRing  Ducky 3D's energy ring: crackling strands braided round a white-hot core line (his 4D noise fed a
                  Voronoi distance, warping the ring), arcs leaping off it and crawling round; a sector a band, a new
                  crackle on every beat; a build charges it (more crackle), the drop's downbeat discharges it
  MX PulseSphere  Neb Motion's pulse sphere (Eduard_ov's borrow): dark chrome tiles with neon edges round a white-hot
                  core; on the frame of every beat all the tiles snap edge-on, shrunk and sunk, and the core flashes
                  through them, then they turn the rest of the way over and close again one after another round the
                  sphere - a ring of tiles a band, the run's start travelling on Eduard_ov's clock (it crawls in the
                  half beat before a drop and leaps on the drop's downbeat)
  MX VortexRing   Iago Mota's vortex ring: hair-fine filaments rolling over a doughnut (up through the hole, out over
                  the top) on a clock that never runs backward; each lives a few seconds and is coloured by its age
  MX SparkOrb     Iago Mota's shedding sparks: jagged bolts crawling round a dark orb, struck on the snare and
                  re-rolled on 2s, shedding sparks that carry the band and the hit of the moment they left
"""
import math

from .groups import REACT_CHANNELS, SPEC_SOURCES, Ctx, _join, _menu_default, data_inputs
from .groups_art import _rand, _store_all
from .groups_v26 import _drop_ids, _fpb, _tubes
from .nodes import NB, Iface, new_tree

V27B_VERSION = 1
VERSIONS = {'MX PulseSphere': 2}                # (2: the flip lands on the beat, v28: rebuild it)
TAU = 2 * math.pi


# ------------------------------------------------------------------------------------ shared: song clocks, hits
def _smooth(nb, C, name):
    """A channel between frames (the frames either side mixed by the fraction, as AUDIO_CTRL's linear keys)."""
    f0 = nb.math('FLOOR', C.frame)
    return nb.mixf(nb.sub(C.frame, f0), C.chan_at(name, f0), C.chan_at(name, nb.add(f0, 1.0)))


def _clock(nb, g, C, key='Every'):
    """The Every menu as a running count, read between frames (+1 a step: the song's beats and bars, tempo maps and
    odd bars too) -> (count, beat, bar)."""
    beat, bar = _smooth(nb, C, 'ch_beat'), _smooth(nb, C, 'ch_bar')
    clk = nb.menu_switch(g.socket(key), [('Half Beat', nb.mul(beat, 2.0)), ('Beat', beat),
                                         ('2 Beats', nb.mul(beat, 0.5)), ('Bar', bar), ('2 Bars', nb.mul(bar, 0.5))],
                         data_type='FLOAT')
    return clk, beat, bar


def _on(nb, v):
    return nb.compare('GREATER_EQUAL', v, 0.5)


def _release(nb, C, span, bits=7):
    """1 on a drop's downbeat, easing to 0 over `span` frames (the drop channel's run looked up by halving: how many
    frames back it has been on, up to 2^bits - 1)."""
    f0 = nb.math('FLOOR', C.frame)
    run = 0.0
    for b in reversed(range(bits)):
        cand = nb.add(run, float(2 ** b))
        run = nb.switch('FLOAT', _on(nb, C.chan_at('ch_drop', nb.sub(f0, cand))), run, cand)
    since = nb.add(run, nb.sub(C.frame, f0))
    rel = nb.math('POWER', nb.clamp(nb.sub(1.0, nb.div(since, nb.math('MAXIMUM', span, 1.0)))), 2.0)
    return nb.mul(rel, _on(nb, C.chan_at('ch_drop', f0)))


def _held(nb, C, react, taps=6, fall=0.75):
    """A hit channel held: the largest of its last `taps` frames, each fallen by `fall` a frame - 1 on the frame of a
    hit (never late), easing off over a few frames instead of the channel's own one-frame drop."""
    env = None
    for j in range(taps):
        v = nb.mul(C.chan_at_s(react, nb.sub(C.frame, float(j))), fall ** j)
        env = v if env is None else nb.math('MAXIMUM', env, v)
    return env


def _gap(nb, C, fpb):
    """Eduard_ov's gap: 1 in the half beat before a drop."""
    ahead = C.chan_at('ch_drop', nb.madd(fpb, 0.5, C.frame))
    return nb.mul(nb.compare('LESS_THAN', C.chan_at('ch_drop', C.frame), 0.5), _on(nb, ahead))


def _integral(nb, C, rate):
    """The running sum of `rate` (a field read on the channels' mesh: a point a frame) over the song's frames up to
    this one, with this frame's share: a clock whose speed follows the music. It is worked out again for every frame
    from the baked channels, so any frame shows the same value however you got there; it never runs backward while
    the rate stays positive."""
    acc = nb.node('GeometryNodeAccumulateField', props={'data_type': 'FLOAT', 'domain': 'POINT'},
                  inputs={'Value': rate})
    f = C.clamp_frame(C.frame)
    f0 = nb.math('FLOOR', f)
    fi = nb.float_to_int(f0)
    return nb.madd(nb.sub(f, f0), nb.sample_index(C.chan, rate, fi),
                   nb.sample_index(C.chan, nb.out(acc, 'Trailing'), fi))


def _count(nb, C, event):
    """How many times `event` (a 0/1 field on the channels' mesh) has happened up to this frame."""
    acc = nb.node('GeometryNodeAccumulateField', props={'data_type': 'FLOAT', 'domain': 'POINT'},
                  inputs={'Value': event})
    fi = nb.float_to_int(nb.math('FLOOR', C.clamp_frame(C.frame)))
    return nb.sample_index(C.chan, nb.out(acc, 'Leading'), fi)


def _travel(nb, g, C, fpb):
    """Eduard_ov's travel clock (ek_borrow.bake_travel), in turns of his 5 s VJ loop: the running sum of
    clip(Rate (0.35 + 0.45 energy + 1.5 drop + 0.35 hot - 0.75 gap), 0.04, 3.5) a loop, and Drop Leap turns more on
    each drop's downbeat. His energy runs 0.6 (break) to 2.2 (the top of a build); drop is his envelope after the
    downbeat (half a bar), hot the drop itself, gap the half beat before it."""
    i = nb.index()                                   # (read on the channels' mesh: frame i)
    d = nb.named('ch_drop')

    def drop_at(off):
        return nb.sample_index(C.chan, nb.named('ch_drop'), nb.float_to_int(nb.add(i, off)))
    hot = _on(nb, d)
    gap = nb.mul(nb.compare('LESS_THAN', d, 0.5), _on(nb, drop_at(nb.mul(fpb, 0.5))))
    cut = nb.mul(hot, nb.compare('LESS_THAN', drop_at(-1.0), 0.5))
    env = None                                       # how much of the last half bar was before the downbeat
    for q in range(1, 5):
        x = nb.compare('LESS_THAN', drop_at(nb.mul(fpb, -0.5 * q)), 0.5)
        env = x if env is None else nb.add(env, x)
    env = nb.mul(nb.mul(env, 0.25), hot)
    energy = nb.add(nb.madd(nb.named('ch_build'), 1.2, nb.named('ch_energy')), 0.6)
    sp = nb.add(nb.madd(energy, 0.45, 0.35), nb.add(nb.mul(env, 1.5), nb.mul(hot, 0.35)))
    sp = nb.clamp(nb.mul(nb.sub(sp, nb.mul(gap, 0.75)), g.socket('Rate')), 0.04, 3.5)
    sp = nb.div(sp, nb.mul(g.socket('FPS'), 5.0))
    return nb.madd(_count(nb, C, cut), g.socket('Leap'), _integral(nb, C, sp))


def _wn(nb, a, b, c, w):
    """Three random numbers 0..1 from (a, b, c, w): a White Noise 4D's Color (its Value is the same hash as the red,
    so it is never used beside it)."""
    n = nb.node('ShaderNodeTexWhiteNoise', props={'noise_dimensions': '4D'}, inputs={'Vector': nb.xyz(a, b, c), 'W': w})
    rgb = nb.node('FunctionNodeSeparateColor', {'Color': nb.out(n, 'Color')})
    return nb.out(rgb, 'Red'), nb.out(rgb, 'Green'), nb.out(rgb, 'Blue')


def _unit(nb, x, y, z):
    """Three randoms 0..1 -> a direction."""
    return nb.vmath('NORMALIZE', nb.vmath('SUBTRACT', nb.vmath('SCALE', nb.xyz(x, y, z), scale=2.0), (1.0, 1.0, 1.0)))


def _ring_band(nb, g, ang, sectors):
    """An angle round a ring in its own plane (0 along +X, the bottom or the front at -90 degrees) -> the band of its
    sector: lows at the bottom (front), highs at the top (back), mirrored."""
    a01 = nb.math('FRACT', nb.madd(ang, 1.0 / TAU, 0.25))
    sec = nb.div(nb.add(nb.math('FLOOR', nb.mul(a01, sectors)), 0.5), nb.math('MAXIMUM', sectors, 1.0))
    m = nb.math('ABSOLUTE', nb.sub(nb.mul(sec, 2.0), 1.0))                # 1 at the bottom .. 0 at the top
    return nb.mul(nb.sub(1.0, m), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.85))


def _level(nb, g, C, src, band, frame=None):
    lv = C.spec_at(src, C.frame if frame is None else frame, band)
    return nb.math('POWER', nb.math('MAXIMUM', lv, 0.0), g.socket('Curve'))


def _ids(nb, geo, gid, w):
    """Which curve and where along it, kept before a deletion renumbers the points."""
    return nb.store(nb.store(geo, 'mx_gid', nb.float_to_int(gid), data_type='INT'), 'mx_w', w)


def _keep(nb, geo, keep):
    sel = nb.out(nb.node('FunctionNodeBooleanMath', props={'operation': 'NOT'}, inputs={0: keep}))
    return nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT', 'mode': 'ALL'},
                   inputs={'Geometry': geo, 'Selection': sel}).outputs[0]


def _curves(nb, geo):
    p2c = nb.node('GeometryNodePointsToCurves', {'Points': geo, 'Curve Group ID': nb.named('mx_gid', 'INT'),
                                                 'Weight': nb.named('mx_w')})
    return _drop_ids(nb, p2c.outputs[0])


def _imul(nb, a, b):
    n = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY'})
    nb.set(n, 0, a)
    nb.set(n, 1, b)
    return n.outputs[0]


# ------------------------------------------------------------------------------------ MX CrackleRing (Ducky 3D)
ARC_POINTS = 14


def build_crackle_ring():
    t = new_tree('MX CrackleRing')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum: each sector of the ring its band')
    g.inp('React To', 'MENU', key='React', description='The hits that flare the arcs and throw the strands out')
    g.panel('Ring')
    g.inp('Radius', 'FLOAT', 2.2, 0.0, 50.0, subtype='DISTANCE', description='The ring (Ducky 3D: 2.2)')
    g.inp('Points', 'INT', 256, 32, 2048, description='Points round each strand')
    g.inp('Sectors', 'INT', 24, 2, 128, description='Sectors round the ring, a band each: lows at the bottom, highs '
          'at the top, mirrored left and right')
    g.inp('Curve', 'FLOAT', 2.0, 0.25, 6.0, description='Shapes the levels: higher = only peaks light up')
    g.panel('Crackle')
    g.inp('Strands', 'INT', 5, 1, 24, description='Crackling strands braided round the core line (Ducky 3D: three)')
    g.inp('Spread', 'FLOAT', 0.15, 0.0, 5.0, subtype='DISTANCE', description='How far the strands stray from the core '
          'line')
    g.inp('Band Spread', 'FLOAT', 1.4, 0.0, 10.0, description='How much further a loud sector throws its strands')
    g.inp('Crackle', 'FLOAT', 3.0, 0.0, 20.0, description='How jagged the strands are (Ducky 3D: 5)')
    g.inp('Charge', 'FLOAT', 6.0, 0.0, 20.0, description='More crackle as a build charges the ring (Ducky 3D: 1 to 9 '
          'over his charge shot); the drop resets it')
    g.inp('Re-roll', 'MENU', key='Every', description='A new crackle every half beat, beat, two beats, bar or two bars')
    g.inp('Shimmer', 'FLOAT', 0.6, 0.0, 10.0, description='How fast the crackle drifts between re-rolls')
    g.panel('Arcs')
    g.inp('Arcs', 'INT', 40, 0, 512, description='Arcs leaping off the ring at once (a loud sector fires more)')
    g.inp('Arc Length', 'FLOAT', 0.035, 0.0, 1.0, subtype='FACTOR', key='ArcLen', description='The share of the ring '
          'an arc spans')
    g.inp('Reach', 'FLOAT', 0.25, 0.0, 10.0, subtype='DISTANCE', description='How far an arc leaps off the ring')
    g.inp('Kick Flare', 'FLOAT', 1.0, 0.0, 10.0, description='How much further and brighter a hit throws the arcs and '
          'the strands')
    g.inp('Crawl (turns per bar)', 'FLOAT', 0.1, -4.0, 4.0, key='Crawl', description='The arcs and the bright runs '
          'creeping round the ring')
    g.panel('Drop')
    g.inp('Discharge', 'FLOAT', 1.0, 0.0, 10.0, description="How hard the drop's downbeat releases the charge: every "
          'arc fires, the strands blow out, the core flashes')
    g.inp('Discharge (beats)', 'FLOAT', 2.0, 0.1, 16.0, key='DisBeats', description='How long the release takes to '
          'settle')
    g.panel('Look')
    g.inp('Core Thickness', 'FLOAT', 0.011, 0.0, 1.0, subtype='DISTANCE', key='CoreTh', description='The white-hot '
          'core line')
    g.inp('Thickness', 'FLOAT', 0.0045, 0.0, 1.0, subtype='DISTANCE', description='The strands and the arcs')
    g.inp('Tube Sides', 'INT', 5, 3, 16, key='Sides')
    g.inp('Material', 'MATERIAL')
    g.panel('Motion')
    g.inp('Kick Pulse', 'FLOAT', 0.03, 0.0, 3.0, key='Kick')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.0, -8.0, 8.0, key='Spin')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    clk, _beat, bar = _clock(nb, g, C)
    kick = C.chan_at_s(react, C.frame)
    build = _smooth(nb, C, 'ch_build')
    fpb = _fpb(nb, C)
    dis = nb.mul(_release(nb, C, nb.clamp(nb.mul(g.socket('DisBeats'), fpb), 1.0, 120.0)), g.socket('Discharge'))
    seed = g.socket('Seed')
    flare = nb.mul(kick, g.socket('Kick Flare'))
    R = nb.mul(g.socket('Radius'), nb.madd(g.socket('Kick'), kick, 1.0))
    spin = nb.mul(nb.mul(g.socket('Spin'), bar), TAU)
    crawl = nb.mul(g.socket('Crawl'), bar)
    sectors = g.socket('Sectors')
    # Ducky's crackle: a new roll each step, drifting between (faster as a build charges it); his charge shot keys
    # the noise's distortion 1 -> 9: here Crackle + Charge x the build, back to Crackle on the drop
    tsec = nb.div(C.frame, g.socket('FPS'))
    W = nb.add(nb.mul(nb.math('FLOOR', clk), 1.618),
               nb.madd(nb.mul(tsec, nb.mul(g.socket('Shimmer'), 0.25)), nb.madd(build, 1.5, 1.0), nb.mul(seed, 0.731)))
    dist = nb.madd(build, g.socket('Charge'), g.socket('Crackle'))
    nb.next_col()
    # ---- the core line (k = 0) and the strands round it: closed curves of P points
    P = g.socket('Points')
    cnt = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY_ADD'})
    nb.set(cnt, 0, P)
    nb.set(cnt, 1, g.socket('Strands'))
    nb.set(cnt, 2, P)
    idx = nb.index()
    i = nb.math('FLOORED_MODULO', idx, P)
    k = nb.math('FLOOR', nb.div(idx, P))
    u = nb.div(i, nb.math('MAXIMUM', P, 1.0))
    th = nb.madd(u, TAU, spin)
    lvl = _level(nb, g, C, src, _ring_band(nb, g, th, sectors))
    rk = _rand(nb, 0.0, 1.0, nb.float_to_int(k), nb.add(seed, 5.0))
    dirk = nb.madd(nb.math('FLOORED_MODULO', k, 2.0), 2.0, -1.0)
    nb.next_col()
    # his warp: noise(0.6 Voronoi distance + position + strand offset) - 0.5, sampled round a ring of his 2.2 (the
    # pattern creeps round with the crawl): the strand strays from the core by it, in the ring's plane and in depth
    tq = nb.mul(nb.sub(u, nb.mul(nb.mul(crawl, dirk), nb.madd(rk, 0.8, 0.6))), TAU)
    c2 = nb.xyz(nb.mul(nb.math('COSINE', tq), 2.2), nb.mul(nb.math('SINE', tq), 2.2), 0.0)
    c2 = nb.vmath('ADD', c2, nb.vmath('SCALE', (13.1, 5.7, 2.3), scale=k))
    vor = nb.node('ShaderNodeTexVoronoi', props={'voronoi_dimensions': '3D'}, inputs={'Vector': c2, 'Scale': 1.8})
    vd = nb.mul(nb.out(vor, 'Distance'), 0.6)
    q = nb.vmath('ADD', c2, nb.xyz(vd, vd, vd))

    def warp(off, detail):
        n = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '4D'},
                    inputs={'Vector': nb.vmath('ADD', q, off), 'W': W, 'Scale': 1.4, 'Detail': detail,
                            'Roughness': 0.62, 'Distortion': dist})
        return nb.sub(nb.out(n, 'Fac'), 0.5)
    wr, wy = warp((0.0, 0.0, 0.0), 3.0), warp((31.7, 11.3, 7.9), 1.0)     # (the depth barely shows face-on)
    core = nb.compare('LESS_THAN', k, 0.5)
    amp = nb.mul(nb.mul(nb.mul(g.socket('Spread'), nb.madd(rk, 0.7, 0.5)), nb.madd(build, 0.5, 1.0)),
                 nb.add(nb.madd(lvl, g.socket('Band Spread'), 1.0), nb.madd(flare, 0.6, nb.mul(dis, 2.5))))
    amp = nb.switch('FLOAT', core, amp, nb.mul(nb.mul(g.socket('Spread'), 0.1), nb.add(dis, 1.0)))
    rr = nb.madd(nb.mul(wr, 2.0), amp, R)
    pos = nb.xyz(nb.mul(rr, nb.math('COSINE', th)), nb.mul(nb.mul(wy, 1.6), amp), nb.mul(rr, nb.math('SINE', th)))
    nb.next_col()
    # the bright runs creeping round each strand (two a strand); the core line white-hot, flashing on the discharge
    run = nb.math('FRACT', nb.add(nb.mul(u, 2.0), nb.sub(rk, nb.mul(nb.mul(crawl, dirk), 2.0))))
    comet = nb.math('POWER', nb.clamp(nb.sub(1.0, nb.div(run, 0.3))), 2.0)
    lift = nb.add(nb.madd(flare, 0.6, nb.mul(build, 0.6)), nb.madd(dis, 2.0, 1.0))
    gs = nb.mul(nb.mul(nb.madd(comet, 1.3, 0.3), nb.madd(lvl, 0.9, 0.4)), nb.mul(lift, nb.madd(rk, 0.8, 0.5)))
    gc = nb.add(nb.madd(flare, 0.5, 0.9), nb.madd(build, 1.0, nb.mul(dis, 3.0)))
    vs = nb.add(nb.madd(lvl, 0.6, 0.3), nb.madd(flare, 0.25, nb.mul(dis, 0.3)))
    ths = nb.mul(nb.mul(g.socket('Thickness'), nb.madd(rk, 0.8, 0.6)), nb.mul(nb.madd(comet, 0.5, 1.0),
                                                                             nb.madd(dis, 0.4, 1.0)))
    pts = nb.node('GeometryNodePoints', {'Count': cnt.outputs[0], 'Position': pos, 'Radius': 0.01})
    geo = _store_all(nb, pts.outputs[0], nb.switch('FLOAT', core, vs, nb.madd(kick, 0.2, 1.25)), 0.0, u, kick)
    geo = nb.store(geo, 'mx_glow', nb.switch('FLOAT', core, gs, gc))
    geo = nb.store(geo, 'mx_th', nb.switch('FLOAT', core, ths, nb.mul(g.socket('CoreTh'), nb.madd(flare, 0.3, 1.0))))
    rings = nb.node('GeometryNodePointsToCurves', {'Points': geo, 'Curve Group ID': nb.float_to_int(k), 'Weight': i})
    rings = nb.node('GeometryNodeSetSplineCyclic', {'Curve': rings.outputs[0], 'Cyclic': True}).outputs[0]
    nb.next_col()
    # ---- the arcs: each lives one step of the re-roll clock (born a little after the beat, a few at a time), anchored
    # on the core line at both ends and bulging off it, mostly outward in the ring's plane; zig-zagging at the scale
    # of its own segments, afresh every two frames (lightning, not scribbles)
    Q = float(ARC_POINTS)
    ia = nb.index()
    j = nb.math('FLOORED_MODULO', ia, Q)
    a = nb.math('FLOOR', nb.div(ia, Q))
    s = nb.div(j, Q - 1.0)
    x = nb.sub(clk, nb.mul(_rand(nb, 0.0, 1.0, nb.float_to_int(a), nb.add(seed, 7.0)), 0.35))
    gen = nb.math('FLOOR', x)
    age = nb.sub(x, gen)
    r1, r2, r3 = _wn(nb, a, gen, nb.mul(seed, 0.17), 0.37)
    r4, r5, r6 = _wn(nb, a, gen, nb.mul(seed, 0.17), 1.91)
    r7, r8, _r9 = _wn(nb, a, gen, nb.mul(seed, 0.17), 2.93)
    dira = nb.switch('FLOAT', nb.compare('GREATER_THAN', r6, 0.5), -1.0, 1.0)
    thc = nb.add(nb.madd(r1, TAU, spin), nb.mul(nb.mul(nb.mul(crawl, dira), nb.add(r7, 0.5)), TAU))
    lva = _level(nb, g, C, src, _ring_band(nb, g, thc, sectors))
    span = nb.mul(nb.mul(g.socket('ArcLen'), TAU), nb.add(r2, 0.5))
    tha = nb.madd(span, nb.sub(s, 0.5), thc)
    psi = nb.madd(nb.sub(r8, 0.5), 1.4, nb.switch('FLOAT', nb.compare('GREATER_THAN', r3, 0.72), 0.0, math.pi))
    share = nb.clamp(nb.add(nb.madd(lva, 0.9, 0.15), nb.madd(build, 0.5, dis)))
    alive = nb.compare('LESS_THAN', r4, share)
    h = nb.mul(nb.mul(nb.mul(g.socket('Reach'), nb.madd(r5, 0.65, 0.35)), nb.madd(build, 0.6, 1.0)),
               nb.add(nb.add(lva, 0.35), nb.madd(flare, 0.8, nb.mul(dis, 3.0))))
    arch = nb.math('SINE', nb.mul(s, math.pi))
    seg = nb.div(nb.mul(R, span), Q - 1.0)
    j1, j2, j3 = _wn(nb, nb.madd(a, 13.7, j), gen, nb.madd(seed, 0.29, nb.math('FLOOR', nb.mul(C.frame, 0.5))), 2.71)
    jag = nb.vmath('SCALE', nb.vmath('SUBTRACT', nb.xyz(j1, j2, j3), (0.5, 0.5, 0.5)),
                   scale=nb.mul(nb.mul(nb.add(seg, nb.mul(h, 0.12)), 2.4), nb.math('SQRT', arch)))
    ca, sa = nb.math('COSINE', tha), nb.math('SINE', tha)
    cp, sp = nb.math('COSINE', psi), nb.math('SINE', psi)
    rad = nb.madd(nb.mul(arch, h), cp, R)
    pa = nb.vmath('ADD', nb.xyz(nb.mul(rad, ca), nb.mul(nb.mul(arch, h), sp), nb.mul(rad, sa)), jag)
    flash = nb.math('POWER', nb.math('MAXIMUM', nb.sub(1.0, age), 0.0), 2.2)
    ga = nb.mul(nb.mul(flash, nb.madd(lva, 1.2, 0.5)), nb.mul(nb.add(flare, 1.0), nb.madd(dis, 1.5, 1.0)))
    va = nb.add(nb.madd(lva, 0.6, 0.45), nb.madd(flare, 0.35, nb.mul(dis, 0.3)))
    pts2 = nb.node('GeometryNodePoints', {'Count': _imul(nb, g.socket('Arcs'), ARC_POINTS), 'Position': pa,
                                          'Radius': 0.01})
    ag = _store_all(nb, pts2.outputs[0], va, age, s, kick)
    ag = nb.store(ag, 'mx_glow', ga)
    ag = nb.store(ag, 'mx_th', nb.mul(nb.mul(g.socket('Thickness'), nb.madd(arch, 0.5, 0.8)), nb.madd(dis, 0.4, 1.0)))
    arcs = _curves(nb, _keep(nb, _ids(nb, ag, a, j), alive))
    nb.next_col()
    out = _tubes(nb, g, _join(nb, rings, arcs))
    nb.link(out, g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'Every', 'Beat')
    t['mx_version'] = V27B_VERSION
    return t


# ------------------------------------------------------------------------------------ MX PulseSphere (Eduard_ov)
def build_pulse_sphere():
    t = new_tree('MX PulseSphere')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum: each ring of tiles its band')
    g.inp('React To', 'MENU', key='React', description='The hits that flare the core and push the tiles out')
    g.panel('Sphere')
    g.inp('Radius', 'FLOAT', 1.8, 0.0, 50.0, subtype='DISTANCE')
    g.inp('Rings', 'INT', 14, 3, 64, description='Rings of tiles from pole to pole, a band each: the lows round the '
          'middle, the highs at the poles (Neb Motion: 16)')
    g.inp('Segments', 'INT', 28, 4, 128, description='Tiles round each ring (Neb Motion: 32)')
    g.inp('Seam', 'FLOAT', 0.1, 0.0, 0.9, subtype='FACTOR', description='The gap between the tiles at rest: the core '
          'glows through it')
    g.inp('Tile Depth', 'FLOAT', 0.05, 0.0, 2.0, subtype='DISTANCE', key='Depth', description='How thick a tile is')
    g.inp('Curve', 'FLOAT', 2.0, 0.25, 6.0, description='Shapes the levels: higher = only peaks light up')
    g.panel('Flip')
    g.inp('Every', 'MENU', key='Every', description='A flip every half beat, beat, two beats, bar or two bars: on its '
          'first frame every tile snaps edge-on and the core flashes through')
    g.inp('Sweep', 'FLOAT', 0.4, 0.0, 1.0, subtype='FACTOR', description='How much of each step the tiles take to '
          'close again after the hit, one after another round the sphere (0: all at once)')
    g.inp('Turn Time', 'FLOAT', 0.25, 0.02, 1.0, subtype='FACTOR', key='TurnTime', description='How long one tile '
          'takes to turn the rest of the way over and close (a share of the step)')
    g.inp('Collapse', 'FLOAT', 0.45, 0.0, 1.0, subtype='FACTOR', description='How far the tiles shrink on the hit')
    g.inp('Band Collapse', 'FLOAT', 0.45, 0.0, 1.0, subtype='FACTOR', key='BandCollapse',
          description='How much further a loud ring shrinks: the core shows through it')
    g.inp('Sink', 'FLOAT', 0.2, 0.0, 1.0, subtype='FACTOR', description='How far the tiles sink toward the core on the '
          'hit')
    g.panel('Travel')
    g.inp('Rate', 'FLOAT', 0.8, 0.0, 10.0, description="How fast the flip's starting point travels round: Eduard_ov's "
          'clock, a turn every 5 s at 1 - faster with the energy and in the drop, crawling in the half beat before '
          'it (his 0.8 for this sphere)')
    g.inp('Drop Leap', 'FLOAT', 0.37, -4.0, 4.0, key='Leap', description="Turns it leaps on each drop's downbeat "
          '(Eduard_ov: 0.37)')
    g.inp('Gap Dim', 'FLOAT', 0.75, 0.0, 1.0, subtype='FACTOR', key='GapDim', description='How dark the half beat '
          'before a drop goes (Eduard_ov\'s gap)')
    g.panel('Spikes')
    g.inp('Spikes', 'FLOAT', 0.03, 0.0, 5.0, subtype='DISTANCE', description="How far a turning field pushes the "
          "tiles' corners in and out (Neb Motion's marble)")
    g.inp('Bass Spikes', 'FLOAT', 0.1, 0.0, 5.0, subtype='DISTANCE', key='BassSpikes', description='More on the bass: '
          'the wobble makes the plates spiky')
    g.panel('Core')
    g.inp('Core Size', 'FLOAT', 0.6, 0.0, 1.0, subtype='FACTOR', key='Core', description='The white-hot core, a share '
          'of the radius')
    g.inp('Core Glow', 'FLOAT', 1.0, 0.0, 20.0, key='CoreGlow', description='Its light: Eduard_ov\'s (0.5 + 0.9 kick + '
          '0.6 drop + 0.3 bass), a flash on every flip and a white flash on the drop\'s downbeat')
    g.inp('Edge Glow', 'FLOAT', 1.0, 0.0, 20.0, key='EdgeGlow', description='The neon edges: their ring\'s band, '
          'brighter while a tile turns')
    g.inp('Kick Flare', 'FLOAT', 0.25, 0.0, 3.0, key='Flare', description='How much a hit swells the core')
    g.panel('Look')
    g.inp('Edge Thickness', 'FLOAT', 0.007, 0.0, 1.0, subtype='DISTANCE', key='Thickness')
    g.inp('Tube Sides', 'INT', 4, 3, 16, key='Sides')
    g.inp('Material', 'MATERIAL', description='The tiles (dark chrome, no glow), their edges and the core')
    g.panel('Motion')
    g.inp('Kick Pulse', 'FLOAT', 0.04, 0.0, 3.0, key='Kick')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.03, -8.0, 8.0, key='Spin')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    clk, _beat, bar = _clock(nb, g, C)
    kick = C.chan_at_s(react, C.frame)
    bass = _smooth(nb, C, 'ch_bass')
    drop = _smooth(nb, C, 'ch_drop')
    fpb = _fpb(nb, C)
    dim = nb.sub(1.0, nb.mul(_gap(nb, C, fpb), g.socket('GapDim')))
    hit = _release(nb, C, fpb)                      # his white hit on the drop's downbeat, a beat long
    trav = _travel(nb, g, C, fpb)
    nb.next_col()
    Rr, Sg = g.socket('Rings'), g.socket('Segments')
    idx = nb.index()
    sg = nb.math('FLOORED_MODULO', idx, Sg)
    rg = nb.math('FLOOR', nb.div(idx, Sg))
    lat = nb.sub(nb.mul(nb.div(nb.add(rg, 0.5), Rr), math.pi), math.pi / 2)
    lon = nb.add(nb.mul(nb.div(nb.add(sg, 0.5), Sg), TAU), nb.mul(nb.mul(g.socket('Spin'), bar), TAU))
    band = nb.mul(nb.div(nb.math('ABSOLUTE', lat), math.pi / 2), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.85))
    lvl = _level(nb, g, C, src, band)
    nb.next_col()
    # the flip, once a step: on its first frame every tile snaps a quarter turn over (edge-on: half a turn about its
    # north-south axis is a whole flip), shrunk and sunk, so the core shines through on the hit; then each turns the
    # rest of the way over and closes again, one after another round the sphere from a head that travels on
    # Eduard_ov's clock (the run is in the closing, so the hit itself is never late)
    d = nb.math('FRACT', nb.sub(nb.div(lon, TAU), trav))
    ft = g.socket('TurnTime')
    sw = nb.math('MINIMUM', g.socket('Sweep'), nb.sub(1.0, ft))
    n = nb.math('FLOOR', clk)
    ph = nb.sub(clk, n)                                              # 0 on the step's hit .. 1
    p = nb.clamp(nb.div(nb.sub(ph, nb.mul(sw, d)), nb.math('MAXIMUM', ft, 0.01)))
    pe = nb.mul(nb.mul(p, p), nb.madd(p, -2.0, 3.0))
    flip = nb.mul(nb.madd(pe, 0.5, nb.add(n, 0.5)), math.pi)
    bump = nb.sub(1.0, pe)                                           # 1 on the hit .. 0 closed
    flash = nb.math('POWER', nb.math('MAXIMUM', nb.madd(ph, -4.0, 1.0), 0.0), 2.0)    # the core, a quarter step
    # how deep they shrink and sink: half of it on a silent step, all of it once a hit lands - on the hit's own frame,
    # on the grid or a frame off it (and on the drop's downbeat every tile bursts open with the white hit)
    deep = nb.mul(bump, nb.madd(_held(nb, C, react), 0.5, 0.5))
    shrink = nb.sub(1.0, nb.madd(hit, 0.7, nb.mul(nb.madd(lvl, g.socket('BandCollapse'), g.socket('Collapse')), deep)))
    shrink = nb.clamp(shrink, 0.03, 1.0)
    sink = nb.sub(1.0, nb.mul(nb.mul(g.socket('Sink'), nb.madd(lvl, 0.6, 0.4)), deep))
    Rk = nb.mul(g.socket('Radius'), nb.madd(g.socket('Kick'), kick, 1.0))
    cl, sl = nb.math('COSINE', lat), nb.math('SINE', lat)
    nrm = nb.xyz(nb.mul(cl, nb.math('COSINE', lon)), nb.mul(cl, nb.math('SINE', lon)), sl)
    keep = nb.mul(nb.sub(1.0, g.socket('Seam')), shrink)
    w = nb.mul(nb.div(nb.mul(nb.mul(Rk, cl), TAU), Sg), keep)
    h = nb.mul(nb.div(nb.mul(Rk, math.pi), Rr), keep)
    pts = nb.node('GeometryNodePoints', {'Count': _imul(nb, Rr, Sg), 'Position': nb.vmath('SCALE', nrm,
                                                                                            scale=nb.mul(Rk, sink)),
                                         'Radius': 0.01})
    eg = nb.mul(nb.mul(nb.mul(g.socket('EdgeGlow'), nb.madd(lvl, 1.3, 0.1)), nb.madd(bump, 0.9, 1.0)),
                nb.mul(nb.madd(kick, 0.5, 0.7), dim))
    geo = _store_all(nb, pts.outputs[0], nb.add(nb.madd(lvl, 0.7, 0.3), nb.mul(bump, 0.3)), 0.0,
                     nb.div(nb.add(lat, math.pi / 2), math.pi), kick)
    geo = nb.store(geo, 'mx_eg', eg)
    nb.next_col()
    # a tile: a dark plate and its two outlines (front and back, so a turned tile still shows one), scaled in its own
    # frame, turned over about its own north-south axis, then set on the sphere (its normal out, its y north)
    plate = nb.node('GeometryNodeMeshCube', {'Size': (1.0, 1.0, 1.0)}).outputs['Mesh']
    plate = nb.store(plate, 'mx_part', 0.0)
    quad = nb.node('GeometryNodeMeshGrid', {'Size X': 1.0, 'Size Y': 1.0, 'Vertices X': 2, 'Vertices Y': 2})
    front = nb.node('GeometryNodeTransform', {'Geometry': quad.outputs['Mesh'], 'Translation': (0.0, 0.0, 0.5)})
    back = nb.node('GeometryNodeTransform', {'Geometry': quad.outputs['Mesh'], 'Translation': (0.0, 0.0, -0.5)})
    lines = nb.store(_join(nb, front.outputs[0], back.outputs[0]), 'mx_part', 1.0)
    tile = _join(nb, plate, lines)
    base = nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(nb.sub(math.pi / 2, lat), 0.0,
                                                                   nb.add(lon, math.pi / 2))}).outputs[0]
    turn = nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(0.0, flip, 0.0)}).outputs[0]
    rot = nb.node('FunctionNodeRotateRotation', props={'rotation_space': 'LOCAL'},
                  inputs={'Rotation': base, 'Rotate By': turn}).outputs[0]
    iop = nb.node('GeometryNodeInstanceOnPoints', {'Points': geo, 'Instance': tile, 'Rotation': rot,
                                                   'Scale': nb.xyz(w, h, g.socket('Depth'))})
    real = nb.node('GeometryNodeRealizeInstances', {'Geometry': iop.outputs[0]}).outputs[0]
    # Neb's marble: a turbulent band field, turning with the travel clock, pushing the corners in and out
    rel = nb.vmath('SCALE', nb.position(), scale=nb.div(1.0, nb.math('MAXIMUM', Rk, 0.01)))
    rz = nb.node('FunctionNodeAxisAngleToRotation', {'Axis': (0.0, 0.0, 1.0), 'Angle': nb.mul(trav, -TAU)})
    fq = nb.node('FunctionNodeRotateVector', {'Vector': rel, 'Rotation': rz.outputs[0]}).outputs[0]
    mb = nb.node('ShaderNodeTexWave', props={'wave_type': 'BANDS', 'bands_direction': 'DIAGONAL'},
                 inputs={'Vector': fq, 'Scale': 1.5, 'Distortion': 5.0, 'Detail': 2.0, 'Detail Scale': 1.0})
    spk = nb.madd(bass, g.socket('BassSpikes'), g.socket('Spikes'))
    off = nb.vmath('SCALE', nb.vmath('NORMALIZE', nb.position()), scale=nb.mul(nb.mul(nb.sub(nb.out(mb, 'Fac'), 0.5),
                                                                                      2.0), spk))
    real = nb.node('GeometryNodeSetPosition', {'Geometry': real, 'Offset': off}).outputs[0]
    nb.next_col()
    part = nb.named('mx_part')
    is_line = nb.compare('GREATER_THAN', part, 0.5)
    plates = nb.node('GeometryNodeSeparateGeometry', props={'domain': 'POINT'},
                     inputs={'Geometry': real, 'Selection': is_line})
    solid = nb.store(nb.out(plates, 'Inverted'), 'mx_glow', 0.0)
    edges = nb.node('GeometryNodeMeshToCurve', {'Mesh': nb.out(plates, 'Selection')}).outputs[0]
    edges = nb.store(nb.store(edges, 'mx_glow', nb.named('mx_eg')), 'mx_th', g.socket('Thickness'))
    edges = _tubes(nb, g, edges)
    # the core: a white-hot ball, its light Eduard_ov's (0.5 + 0.9 kick + 0.6 drop + 0.3 bass), flashing with every
    # flip, and a flash on the drop
    ico = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': 3})
    cr = nb.mul(nb.mul(Rk, g.socket('Core')), nb.add(nb.madd(kick, g.socket('Flare'), 1.0), nb.mul(hit, 0.12)))
    cg = nb.node('GeometryNodeTransform', {'Geometry': ico.outputs['Mesh'], 'Scale': nb.xyz(cr, cr, cr)}).outputs[0]
    eglow = nb.add(nb.add(nb.madd(kick, 0.9, 0.5), nb.mul(flash, 0.5)), nb.madd(drop, 0.6, nb.mul(bass, 0.3)))
    cgeo = _store_all(nb, cg, nb.madd(kick, 0.15, 1.3), 0.0, 0.5, kick)
    cgeo = nb.store(cgeo, 'mx_glow', nb.mul(nb.mul(nb.mul(g.socket('CoreGlow'), eglow), dim), nb.madd(hit, 2.5, 1.0)))
    cgeo = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': cgeo, 'Shade Smooth': True}).outputs[0]
    body = nb.node('GeometryNodeSetMaterial', {'Geometry': _join(nb, solid, cgeo), 'Material': g.socket('Material')})
    out = nb.node('GeometryNodeRemoveAttribute', {'Geometry': _join(nb, body.outputs[0], edges), 'Name': 'mx_part'})
    out = nb.node('GeometryNodeRemoveAttribute', {'Geometry': out.outputs[0], 'Name': 'mx_eg'})
    nb.link(out.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'Every', 'Beat')
    t['mx_version'] = VERSIONS['MX PulseSphere']
    return t


# ------------------------------------------------------------------------------------ MX VortexRing (Iago Mota)
TRAIL_POINTS = 2


def build_vortex_ring():
    t = new_tree('MX VortexRing')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum: each sector of the ring its band')
    g.inp('React To', 'MENU', key='React', description='The hits that widen the ring')
    g.panel('Ring')
    g.inp('Filaments', 'INT', 16000, 100, 400000, description='How many hair-fine filaments roll at once (Iago Mota: '
          '90 000)')
    g.inp('Radius', 'FLOAT', 1.6, 0.0, 50.0, subtype='DISTANCE', description='The ring (Iago Mota: 1)')
    g.inp('Tube', 'FLOAT', 0.6, 0.0, 20.0, subtype='DISTANCE', description='How thick the doughnut is (Iago Mota: 0.38 '
          'on a ring of 1)')
    g.inp('Sectors', 'INT', 32, 2, 256, description='Sectors round the ring, a band each: lows in front, highs at the '
          'back, mirrored')
    g.inp('Band Swell', 'FLOAT', 0.5, 0.0, 4.0, key='Swell', description='How much a loud band thickens its part of '
          'the doughnut')
    g.inp('Curve', 'FLOAT', 1.3, 0.25, 6.0, description='Shapes the levels: higher = only peaks swell')
    g.panel('Roll')
    g.inp('Roll', 'FLOAT', 0.3, 0.0, 10.0, description='Turns the filaments roll round the tube each second (up '
          'through the hole, out over the top)')
    g.inp('Bass Roll', 'FLOAT', 0.6, 0.0, 10.0, key='BassRoll', description='More roll a second on the bass, added up '
          'as the song plays: the roll surges with the wobble and never runs backward')
    g.inp('Kick Roll', 'FLOAT', 0.06, 0.0, 4.0, key='KickRoll', description='The roll each hit adds (turns)')
    g.inp('Kick Widen', 'FLOAT', 0.08, 0.0, 2.0, subtype='FACTOR', key='Widen', description='How far a hit widens the '
          'ring')
    g.inp('Noise', 'FLOAT', 0.3, 0.0, 4.0, description='How far the filaments stray from the doughnut, in bundles '
          '(Iago Mota: 0.35)')
    g.inp('Noise Scale', 'FLOAT', 2.0, 0.0, 50.0, key='NScale')
    g.panel('Filaments')
    g.inp('Life (s)', 'FLOAT', 2.5, 0.1, 30.0, key='Life', description='How long a filament lives before it is born '
          'again elsewhere: it is coloured by its age (the youngest dim, a hot accent early, a cool fade at the end)')
    g.inp('Trail (frames)', 'FLOAT', 3.0, 0.0, 24.0, key='Trail', description="How long a filament's streak is: from "
          'where it was this many frames ago (longer when the roll surges)')
    g.inp('Specks', 'FLOAT', 0.08, 0.0, 1.0, subtype='FACTOR', description='The share of filaments in the speck colour '
          '(Iago Mota: 5 to 15 %)')
    g.inp('Hats Glints', 'FLOAT', 0.6, 0.0, 10.0, key='Glints', description='How many filaments the hats make glint')
    g.inp('Thickness', 'FLOAT', 0.002, 0.0, 0.2, subtype='DISTANCE')
    g.inp('Material', 'MATERIAL')
    g.panel('Motion')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.02, -8.0, 8.0, key='Spin')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    kick = C.chan_at_s(react, C.frame)
    hats = C.chan_at('ch_hats', C.frame)
    bar = _smooth(nb, C, 'ch_bar')
    fps = g.socket('FPS')
    seed = g.socket('Seed')
    tsec = nb.div(C.frame, fps)
    # the roll: seconds, the bass added up frame by frame, and the kicks' running total (each eases in over 0.15 s):
    # every part only ever grows, so the roll never runs backward; the streak's tail is where it was Trail frames ago
    acc = nb.node('GeometryNodeAccumulateField', props={'data_type': 'FLOAT', 'domain': 'POINT'},
                  inputs={'Value': nb.div(nb.mul(nb.named('ch_bass'), g.socket('BassRoll')), fps)})

    def roll_at(f):
        fc = C.clamp_frame(f)
        f0 = nb.math('FLOOR', fc)
        fi = nb.float_to_int(f0)
        bs = nb.madd(nb.sub(fc, f0), nb.div(nb.mul(nb.sample_index(C.chan, nb.named('ch_bass'), fi),
                                                   g.socket('BassRoll')), fps),
                     nb.sample_index(C.chan, nb.out(acc, 'Trailing'), fi))
        ka = nb.mixf(nb.sub(fc, f0), C.chan_at('ch_kick_acc', f0), C.chan_at('ch_kick_acc', nb.add(f0, 1.0)))
        return nb.add(nb.madd(nb.div(f, fps), g.socket('Roll'), bs), nb.mul(ka, g.socket('KickRoll')))
    T0 = roll_at(C.frame)
    T1 = roll_at(nb.sub(C.frame, g.socket('Trail')))
    nb.next_col()
    # ---- one point a filament: Iago's birth-frame trick - each lives Life (+-40 %), re-seeded every generation. Its
    # values are worked out in stages, each stored once (a field is worked out again for every node that reads it)
    N = g.socket('Filaments')
    i = nb.index()
    ii = nb.float_to_int(i)
    L = nb.mul(g.socket('Life'), nb.add(_rand(nb, 0.0, 0.8, ii, nb.add(seed, 1.0)), 0.6))
    uu = nb.add(nb.div(tsec, L), _rand(nb, 0.0, 1.0, ii, nb.add(seed, 2.0)))
    heads = nb.node('GeometryNodePoints', {'Count': N, 'Radius': 0.01}).outputs[0]
    heads = nb.store(nb.store(heads, 'mx_gen', nb.math('FLOOR', uu)), 'mx_age', nb.math('FRACT', uu))
    gen = nb.named('mx_gen')
    v0, c1, c2 = _wn(nb, i, gen, nb.mul(seed, 0.17), 0.5)
    c4, c5, c6 = _wn(nb, i, gen, nb.mul(seed, 0.17), 1.5)
    heads = nb.store(heads, 'mx_th0', nb.madd(v0, TAU, nb.mul(nb.mul(g.socket('Spin'), bar), TAU)))
    heads = nb.store(heads, 'mx_ph', nb.mul(c1, TAU))
    heads = nb.store(heads, 'mx_rho0', nb.mul(g.socket('Tube'), nb.math('SQRT', nb.madd(c2, 0.98, 0.02))))
    heads = nb.store(heads, 'mx_rb', c4)
    heads = nb.store(heads, 'mx_alt', nb.compare('LESS_THAN', c5, g.socket('Specks')))
    heads = nb.store(heads, 'mx_u', c6)
    th, ph0, rho0 = nb.named('mx_th0'), nb.named('mx_ph'), nb.named('mx_rho0')
    heads = nb.store(heads, 'mx_lvl', nb.math('MINIMUM', _level(nb, g, C, src, _ring_band(nb, g, th,
                                                                                          g.socket('Sectors'))), 1.3))
    # his frozen noise: an offset from a smooth field read where it was born on the doughnut, so filaments born
    # near each other stray together, in bundles (three sums of two sines: a 4D noise costs five times as much)
    R0 = g.socket('Radius')
    rb = nb.madd(rho0, nb.math('COSINE', ph0), R0)
    born = nb.vmath('SCALE', nb.xyz(nb.mul(rb, nb.math('COSINE', th)), nb.mul(rb, nb.math('SINE', th)),
                                    nb.mul(rho0, nb.math('SINE', ph0))), scale=g.socket('NScale'))
    ph_s = nb.mul(seed, 0.37)
    comps = []
    for k1, k2, p in (((1.0, 1.7, -0.6), (-2.3, 0.4, 1.9), 0.0), ((-1.4, 0.8, 1.3), (1.1, 2.6, -0.7), 2.1),
                      ((0.7, -1.2, 1.6), (2.4, -0.9, 0.8), 4.2)):
        a = nb.math('SINE', nb.add(nb.vmath('DOT_PRODUCT', born, k1), nb.add(ph_s, p)))
        b = nb.math('SINE', nb.add(nb.vmath('DOT_PRODUCT', born, k2), nb.madd(ph_s, 1.3, p)))
        comps.append(nb.madd(b, 0.5, a))
    heads = nb.store(heads, 'mx_off', nb.vmath('SCALE', nb.xyz(*comps),
                                               scale=nb.mul(nb.mul(g.socket('Noise'), g.socket('Tube')), 0.5)),
                     data_type='FLOAT_VECTOR')
    lvl = nb.named('mx_lvl')
    heads = nb.store(heads, 'mx_rho', nb.mul(rho0, nb.madd(lvl, g.socket('Swell'), 1.0)))
    sn = nb.clamp(nb.div(rho0, nb.math('MAXIMUM', g.socket('Tube'), 0.001)))
    heads = nb.store(heads, 'mx_val', nb.add(nb.madd(sn, 0.4, 0.1), nb.madd(lvl, 0.45, nb.mul(kick, 0.2))))
    gl = nb.mul(nb.madd(nb.mul(sn, sn), 1.0, 0.25), nb.madd(nb.math('POWER', nb.named('mx_rb'), 4.0), 2.0, 0.6))
    glint = nb.compare('LESS_THAN', _wn(nb, i, nb.math('FLOOR', nb.mul(C.frame, 0.5)), 3.3, 0.7)[0],
                       nb.mul(nb.mul(hats, g.socket('Glints')), 0.02))
    heads = nb.store(heads, 'mx_glow', nb.mul(gl, nb.madd(glint, 6.0, 1.0)))
    nb.next_col()
    # ---- the streaks: a short tube a filament, from where it is now back to where it was Trail frames ago
    K = float(TRAIL_POINTS)
    si = nb.index()
    j = nb.math('FLOORED_MODULO', si, K)
    fi = nb.float_to_int(nb.math('FLOOR', nb.div(si, K)))

    def head(name, data_type='FLOAT'):
        return nb.sample_index(heads, nb.named(name, data_type), fi, data_type=data_type)
    jt = nb.div(j, K - 1.0)                           # 0 at the head .. 1 at the tail
    tj = nb.mixf(jt, T0, T1)
    phi = nb.sub(head('mx_ph'), nb.mul(tj, TAU))      # (minus: up through the hole, out over the top)
    rho_j, th_j = head('mx_rho'), head('mx_th0')
    Rk = nb.mul(R0, nb.madd(g.socket('Widen'), kick, 1.0))
    rr = nb.madd(rho_j, nb.math('COSINE', phi), Rk)
    pos = nb.vmath('ADD', nb.xyz(nb.mul(rr, nb.math('COSINE', th_j)), nb.mul(rr, nb.math('SINE', th_j)),
                                 nb.mul(rho_j, nb.math('SINE', phi))), head('mx_off', 'FLOAT_VECTOR'))
    sp = nb.node('GeometryNodePoints', {'Count': _imul(nb, N, TRAIL_POINTS), 'Position': pos, 'Radius': 0.01})
    geo = _store_all(nb, sp.outputs[0], head('mx_val'), head('mx_age'), head('mx_u'), kick)
    geo = nb.store(geo, 'mx_glow', nb.mul(head('mx_glow'), nb.madd(jt, -0.7, 1.0)))
    geo = nb.store(geo, 'mx_alt', head('mx_alt'))
    geo = nb.store(geo, 'mx_th', nb.mul(nb.mul(g.socket('Thickness'), nb.madd(jt, -0.5, 1.0)),
                                        nb.madd(head('mx_lvl'), 0.6, 0.7)))      # a loud band's filaments thicker
    nb.next_col()
    p2c = nb.node('GeometryNodePointsToCurves', {'Points': geo, 'Curve Group ID': fi, 'Weight': j})
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 3, 'Radius': 1.0})
    c2m = nb.node('GeometryNodeCurveToMesh', {'Curve': p2c.outputs[0], 'Profile Curve': prof.outputs['Curve'],
                                               'Scale': nb.named('mx_th'), 'Fill Caps': False})
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': c2m.outputs[0], 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = V27B_VERSION
    return t


# ------------------------------------------------------------------------------------ MX SparkOrb (Iago Mota)
def build_spark_orb():
    t = new_tree('MX SparkOrb')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum: each bolt and spark carries the band of where it '
          'left the orb (lows at the bottom, highs at the top)')
    g.inp('React To', 'MENU', key='React', description='The hits that strike the bolts and shed the sparks')
    g.panel('Orb')
    g.inp('Orb Radius', 'FLOAT', 0.5, 0.0, 20.0, subtype='DISTANCE', key='OrbR')
    g.inp('Orb Detail', 'INT', 4, 1, 6, key='Detail', description='Its subdivisions')
    g.inp('Curve', 'FLOAT', 1.3, 0.25, 6.0, description='Shapes the levels: higher = only peaks light up')
    g.panel('Bolts')
    g.inp('Bolts', 'INT', 20, 0, 128, description='Bolts at once: each lives a moment and is born again elsewhere, '
          'strong when it leaves on a hit')
    g.inp('Bolt Points', 'INT', 20, 4, 128, key='BoltPts', description='Points along a bolt')
    g.inp('Length', 'FLOAT', 1.7, 0.0, 20.0, subtype='DISTANCE', description='How far a bolt struck on a hit reaches')
    g.inp('Jag', 'FLOAT', 0.9, 0.0, 4.0, description='How sharply a bolt changes direction (Iago Mota: 0.9)')
    g.inp('Hug', 'FLOAT', 0.55, 0.0, 1.0, subtype='FACTOR', description='The share of bolts that crawl round the orb '
          'instead of reaching out')
    g.inp('Life (s)', 'FLOAT', 0.3, 0.02, 4.0, key='Life', description='How long a bolt glows (Iago Mota: 0.3)')
    g.inp('Crawl', 'FLOAT', 1.2, 0.0, 20.0, description='How far a bolt\'s root creeps round the orb while it lives')
    g.inp('Drop Thickness', 'FLOAT', 1.2, 0.0, 10.0, key='DropTh', description='How much thicker the drop makes the '
          'bolts')
    g.panel('Sparks')
    g.inp('Sparks', 'INT', 2500, 0, 100000, description='Spark slots: a spark flies when the bolt it leaves was struck '
          'on a hit')
    g.inp('Spark Life (s)', 'FLOAT', 0.6, 0.02, 10.0, key='SLife', description='How long a spark flies (Iago Mota: '
          '0.6)')
    g.inp('Spark Speed', 'FLOAT', 1.4, 0.0, 20.0, key='SSpeed', description='How fast a spark leaves (Iago Mota: 1.4)')
    g.inp('Gravity', 'FLOAT', 3.0, -20.0, 50.0, description='How fast the sparks fall (Iago Mota: 3)')
    g.inp('Drag', 'FLOAT', 1.5, 0.0, 20.0, description='How quickly the sparks slow (Iago Mota: 1.5)')
    g.inp('Spark Trail (s)', 'FLOAT', 0.035, 0.0, 1.0, key='STrail', description="How long a spark's streak is")
    g.panel('Look')
    g.inp('Thickness', 'FLOAT', 0.006, 0.0, 1.0, subtype='DISTANCE', description='The bolts (the drop thickens them)')
    g.inp('Spark Thickness', 'FLOAT', 0.004, 0.0, 1.0, subtype='DISTANCE', key='SThick')
    g.inp('Tube Sides', 'INT', 4, 3, 16, key='Sides')
    g.inp('Material', 'MATERIAL', description='The orb (mx_orb: dark and cratered on the Cratered Orb surface), the '
          'bolts and the sparks (mx_alt)')
    g.panel('Motion')
    g.inp('Kick Pulse', 'FLOAT', 0.04, 0.0, 3.0, key='Kick')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    hit_now = C.chan_at_s(react, C.frame)
    kick = C.chan_at('ch_kick', C.frame)
    bass = _smooth(nb, C, 'ch_bass')
    drop = _smooth(nb, C, 'ch_drop')
    fps = g.socket('FPS')
    seed = g.socket('Seed')
    tsec = nb.div(C.frame, fps)
    Ro = nb.mul(g.socket('OrbR'), nb.add(nb.madd(g.socket('Kick'), kick, 1.0), nb.mul(bass, 0.03)))
    B = g.socket('Bolts')

    def band_of(d):                                  # a direction from the orb -> a band: lows at the bottom
        _x, _y, z = nb.sep(d)
        return nb.mul(nb.madd(z, 0.5, 0.5), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.85))

    def bolt_life(b):
        return nb.mul(g.socket('Life'), nb.add(_rand(nb, 0.0, 0.8, nb.float_to_int(b), nb.add(seed, 1.0)), 0.6))

    def bolt_root(b, gen):                           # where bolt b of generation gen leaves the orb, and its tangent
        c1, c2, c3 = _wn(nb, b, gen, nb.mul(seed, 0.17), 0.5)
        c4, c5, c6 = _wn(nb, b, gen, nb.mul(seed, 0.17), 1.5)
        v2 = _wn(nb, b, gen, nb.mul(seed, 0.17), 2.5)[0]
        d0 = _unit(nb, c1, c2, c3)
        tg = nb.vmath('NORMALIZE', nb.vmath('CROSS_PRODUCT', d0, _unit(nb, c4, c5, c6)))
        return d0, tg, v2
    nb.next_col()
    # ---- the bolts: Iago's random walk, closed form - each slot lives Life (+-40 %) and is re-seeded every
    # generation; it carries the hit and the band of the moment it left (its birth frame), strikes out in the first
    # tenth of its life, then glows out; its fine jag re-rolls every two frames
    M = g.socket('BoltPts')
    bi = nb.index()
    j = nb.math('FLOORED_MODULO', bi, M)
    b = nb.math('FLOOR', nb.div(bi, M))
    s = nb.div(j, nb.math('MAXIMUM', nb.sub(M, 1.0), 1.0))
    Lb = bolt_life(b)
    ub = nb.add(nb.div(tsec, Lb), _rand(nb, 0.0, 1.0, nb.float_to_int(b), nb.add(seed, 2.0)))
    gen = nb.math('FLOOR', ub)
    age = nb.sub(ub, gen)
    fb = nb.sub(C.frame, nb.mul(nb.mul(age, Lb), fps))
    d0, tg, v2 = bolt_root(b, gen)
    hit = C.chan_at_s(react, fb)
    lvl = _level(nb, g, C, src, band_of(d0), fb)
    st = nb.clamp(nb.add(nb.madd(hit, 1.3, 0.3), nb.madd(nb.math('MINIMUM', lvl, 1.0), 0.5,
                                                           nb.mul(C.chan_at('ch_drop', fb), 0.3))), 0.0, 2.0)
    hug = nb.switch('FLOAT', nb.compare('LESS_THAN', v2, g.socket('Hug')), 0.15, 0.85)
    root = nb.vmath('NORMALIZE', nb.vmath('ADD', d0, nb.vmath('SCALE', tg, scale=nb.mul(nb.mul(g.socket('Crawl'), age),
                                                                                        Lb))))
    base = nb.vmath('NORMALIZE', nb.vmath('ADD', nb.vmath('SCALE', d0, scale=nb.sub(1.0, hug)),
                                          nb.vmath('SCALE', tg, scale=hug)))
    reach = nb.mul(nb.mul(g.socket('Length'), nb.madd(nb.clamp(nb.madd(lvl, 0.5, hit)), 0.75, 0.25)),
                   nb.madd(_wn(nb, b, gen, 7.7, 3.2)[0], 0.8, 0.6))
    step = nb.div(reach, nb.math('MAXIMUM', nb.sub(M, 1.0), 1.0))
    w1, w2, w3 = _wn(nb, nb.madd(b, 31.0, j), gen, nb.mul(seed, 0.37), 2.5)
    q1, q2, q3 = _wn(nb, nb.madd(b, 31.0, j), gen, nb.math('FLOOR', nb.mul(C.frame, 0.5)), 3.5)
    # (a slow drift of the heading along the bolt plus a sharp jag at every point, about the outward heading)
    acc = nb.node('GeometryNodeAccumulateField', props={'data_type': 'FLOAT_VECTOR', 'domain': 'POINT'},
                  inputs={'Value': nb.vmath('SCALE', _unit(nb, w1, w2, w3), scale=0.12),
                          'Group ID': nb.float_to_int(b)})
    jag = nb.vmath('SCALE', _unit(nb, q1, q2, q3), scale=nb.mul(g.socket('Jag'), 0.5))
    dirn = nb.vmath('NORMALIZE', nb.vmath('ADD', nb.vmath('ADD', base, nb.vmath('SCALE', nb.out(acc, 'Leading'),
                                                                               scale=g.socket('Jag'))), jag))
    walk = nb.node('GeometryNodeAccumulateField', props={'data_type': 'FLOAT_VECTOR', 'domain': 'POINT'},
                   inputs={'Value': nb.vmath('SCALE', dirn, scale=step), 'Group ID': nb.float_to_int(b)})
    raw = nb.vmath('ADD', nb.vmath('SCALE', root, scale=nb.mul(Ro, 1.02)), nb.out(walk, 'Trailing'))
    shell = nb.vmath('SCALE', nb.vmath('NORMALIZE', raw), scale=nb.mul(Ro, nb.madd(s, nb.mul(nb.sub(1.0, hug), 0.4),
                                                                                    1.06)))
    pb = nb.mixv(nb.mul(hug, 0.92), raw, shell)
    pb = nb.vmath('SCALE', nb.vmath('NORMALIZE', pb), scale=nb.math('MAXIMUM', nb.vmath('LENGTH', pb),
                                                                     nb.mul(Ro, 1.03)))     # never inside the orb
    grow = nb.clamp(nb.div(age, 0.1))
    fade = nb.math('POWER', nb.math('MAXIMUM', nb.sub(1.0, age), 0.0), 2.5)
    vis = nb.compare('LESS_EQUAL', s, grow)
    gb = nb.mul(nb.mul(fade, st), nb.madd(kick, 0.4, 1.0))
    vis = nb.out(nb.node('FunctionNodeBooleanMath', props={'operation': 'AND'},
                         inputs={0: vis, 1: nb.compare('GREATER_THAN', gb, 0.01)}))
    # (the walk is an Accumulate Field: the points are made first and placed by Set Position - inside the Points node
    # it would read nothing)
    pts = nb.node('GeometryNodePoints', {'Count': _imul(nb, B, M), 'Radius': 0.01})
    pts = nb.node('GeometryNodeSetPosition', {'Geometry': pts.outputs[0], 'Position': pb})
    bg = _store_all(nb, pts.outputs[0], nb.mul(nb.madd(st, 0.6, 0.4), nb.madd(s, -0.4, 1.0)), age, s, hit)
    bg = nb.store(nb.store(bg, 'mx_glow', gb), 'mx_orb', 0.0)
    bg = nb.store(bg, 'mx_th', nb.mul(nb.mul(g.socket('Thickness'), nb.madd(drop, g.socket('DropTh'), 1.0)),
                                      nb.mul(nb.madd(s, -0.6, 1.2), nb.madd(st, 0.3, 0.6))))
    bolts = _curves(nb, _keep(nb, _ids(nb, bg, b, j), vis))
    nb.next_col()
    # ---- the sparks: each slot lives Spark Life (+-50 %); at its birth frame it leaves near the root of a bolt
    # alive then (the same seeds), flies off on drag and gravity (closed form) and cools; it flies only if that
    # moment had a hit, carrying the hit and the band
    Ns = g.socket('Sparks')
    pi = nb.index()
    hj = nb.math('FLOORED_MODULO', pi, 2.0)
    i = nb.math('FLOOR', nb.div(pi, 2.0))
    ii = nb.float_to_int(i)
    Ls = nb.mul(g.socket('SLife'), nb.add(_rand(nb, 0.0, 1.0, ii, nb.add(seed, 11.0)), 0.5))
    us = nb.add(nb.div(tsec, Ls), _rand(nb, 0.0, 1.0, ii, nb.add(seed, 12.0)))
    sgen = nb.math('FLOOR', us)
    sa = nb.mul(nb.sub(us, sgen), Ls)                 # its age (s)
    sfb = nb.sub(C.frame, nb.mul(sa, fps))
    e1, e2, e3 = _wn(nb, i, sgen, nb.mul(seed, 0.29), 4.5)
    e4 = _wn(nb, i, sgen, nb.mul(seed, 0.29), 7.5)[0]
    e6, e7, e8 = _wn(nb, i, sgen, nb.mul(seed, 0.29), 5.5)
    ea, eb, ec = _wn(nb, i, sgen, nb.mul(seed, 0.29), 6.5)
    bs = nb.math('FLOOR', nb.mul(e1, nb.math('MAXIMUM', B, 1.0)))
    gsb = nb.math('FLOOR', nb.add(nb.div(nb.div(sfb, fps), bolt_life(bs)),
                                  _rand(nb, 0.0, 1.0, nb.float_to_int(bs), nb.add(seed, 2.0))))
    sd0, _stg, _sv2 = bolt_root(bs, gsb)
    shit = C.chan_at_s(react, sfb)
    slvl = _level(nb, g, C, src, band_of(sd0), sfb)
    alive = nb.compare('LESS_THAN', e2, nb.clamp(nb.add(nb.madd(shit, 1.3, 0.04),
                                                        nb.mul(C.chan_at('ch_drop', sfb), 0.2))))
    p0 = nb.vmath('SCALE', nb.vmath('NORMALIZE', nb.vmath('ADD', sd0, nb.vmath('SCALE', _unit(nb, e6, e7, e8),
                                                                                scale=0.35))),
                  scale=nb.mul(Ro, nb.madd(e3, 0.6, 1.05)))
    v0 = nb.vmath('SCALE', nb.vmath('NORMALIZE', nb.vmath('ADD', _unit(nb, ea, eb, ec), nb.vmath('SCALE', sd0,
                                                                                                scale=1.1))),
                  scale=nb.mul(nb.mul(g.socket('SSpeed'), nb.madd(e4, 0.7, 0.3)), nb.madd(shit, 0.6, 1.0)))
    D = nb.math('MAXIMUM', g.socket('Drag'), 0.01)
    aj = nb.math('MAXIMUM', nb.sub(sa, nb.mul(hj, g.socket('STrail'))), 0.0)
    ex = nb.div(nb.sub(1.0, nb.math('EXPONENT', nb.mul(nb.mul(D, aj), -1.0))), D)
    fall = nb.mul(nb.div(nb.sub(aj, ex), D), nb.mul(g.socket('Gravity'), -1.0))
    psk = nb.vmath('ADD', nb.vmath('ADD', p0, nb.vmath('SCALE', v0, scale=ex)), nb.xyz(0.0, 0.0, fall))
    q = nb.div(sa, Ls)
    sglow = nb.mul(nb.math('POWER', nb.math('MAXIMUM', nb.sub(1.0, q), 0.0), 1.2),
                   nb.add(nb.madd(shit, 1.0, 0.4), nb.mul(nb.math('MINIMUM', slvl, 1.0), 0.6)))
    spts = nb.node('GeometryNodePoints', {'Count': _imul(nb, Ns, 2), 'Position': psk, 'Radius': 0.01})
    sgeo = _store_all(nb, spts.outputs[0], nb.madd(nb.sub(1.0, q), 0.5, 0.5), q, e1, shit)
    sgeo = nb.store(nb.store(nb.store(sgeo, 'mx_glow', sglow), 'mx_alt', 1.0), 'mx_orb', 0.0)
    sgeo = nb.store(sgeo, 'mx_th', nb.mul(g.socket('SThick'), nb.madd(hj, -0.5, 1.0)))
    sparks = _curves(nb, _keep(nb, _ids(nb, sgeo, i, hj), alive))
    nb.next_col()
    # ---- the orb: dark and cratered on its own surface, its rim glowing with the hits
    ico = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': g.socket('Detail')})
    orb = nb.node('GeometryNodeTransform', {'Geometry': ico.outputs['Mesh'], 'Scale': nb.xyz(Ro, Ro, Ro)}).outputs[0]
    mixl = C.chan_at('ch_mix', C.frame)
    orb = _store_all(nb, orb, nb.madd(mixl, 0.5, 0.2), 0.0, 0.5, hit_now)
    orb = nb.store(nb.store(nb.store(orb, 'mx_glow', nb.add(nb.madd(hit_now, 1.2, 0.5), nb.mul(kick, 0.5))),
                            'mx_orb', 1.0), 'mx_alt', 0.0)
    orb = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': orb, 'Shade Smooth': True}).outputs[0]
    orb = nb.node('GeometryNodeSetMaterial', {'Geometry': orb, 'Material': g.socket('Material')}).outputs[0]
    lines = _tubes(nb, g, _join(nb, bolts, sparks))
    nb.link(_join(nb, orb, lines), g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Snare')
    t['mx_version'] = V27B_VERSION
    return t


BUILDERS = {'MX CrackleRing': build_crackle_ring, 'MX PulseSphere': build_pulse_sphere,
            'MX VortexRing': build_vortex_ring, 'MX SparkOrb': build_spark_orb}
for _n, _b in BUILDERS.items():
    _b.version = VERSIONS.get(_n, V27B_VERSION)
