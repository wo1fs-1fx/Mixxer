"""v27: geometry-node visualizers from the artists' skills (their techniques, not their scenes), part a: Bad Normals,
CGMatter and MTR Animation. Each reads the baked audio like groups.py's (MX_DATA_*: plays, scrubs and renders exactly,
nothing running at render time) and stores mx_val / mx_age / mx_u / mx_kick / mx_glow, so it wears any Surface and
takes any Visualizer Effect.

  MX StormOrb       Bad Normals' particle orb without the cache: threads traced through his 4D noise from seeded
                    starts in a repeat zone (one wedge, turned twice more), stuck to a skin that draws the spectrum
                    unless they leak out as wisps; each thread lives a moment - it grows out of the core, holds and
                    fades - and the music moves the orb itself: every kick punches it out and swirls the whole flow on
                    (the threads take new paths), the bass swells it and rolls broad bulges round it, the drop's kicks
                    burst leaks through the skin
  MX FractalBloom   Bad Normals' extrude fractal on an 80-face ball, a band a face: every face sprouts extrusions whose
                    tops shrink, over and over (a repeat zone), each grown by its band; it turns inside out on the drop
  MX Lantern        CGMatter's nested shells: bowls round one centre (where a set's light sits), leaning and lurching
                    round on the beat out of phase, slots cut below their rims for the light to beam through the haze;
                    a thin line of light round each rim glows with its shell's band (the bass innermost)
  MX SpectrumBloom  MTR Animation's flower: one petal copied round a spiral and bent per vertex by rotation matrices
                    from his Closed value (2.4 a bud .. 1.19 open), opened by the song and each ring of petals by its
                    band, the tips flaring on the kick
"""
import math

from .groups import REACT_CHANNELS, SPEC_SOURCES, Ctx, _join, _menu_default, data_inputs
from .groups_art import _rand
from .groups_v26 import _drop_ids, _mirror_band, _stepped, _tubes
from .groups_v27b import _held
from .nodes import NB, Iface, new_tree

V27A_VERSION = 2                                # (2: the EEVEE fixes of 2 November: rebuild the groups)
VERSIONS = {'MX StormOrb': 3, 'MX Lantern': 3,  # (3, v28: the orb moves with the song, thin rim lines)
            'MX FractalBloom': 3}              # (v37: his plane base - the Fractal Ball and Onion Dome)


# ------------------------------------------------------------------------------------ shared pieces
def _repeat(nb, geo, iterations):
    """A repeat zone over `geo`: -> (input node, output node). Link the inside to out.inputs['Geometry']."""
    rin = nb.node('GeometryNodeRepeatInput')
    rout = nb.node('GeometryNodeRepeatOutput')
    rin.pair_with_output(rout)
    nb.set(rin, 'Iterations', iterations)
    nb.link(geo, rin.inputs['Geometry'])
    return rin, rout


def _eased(nb, C, name, frames=15.0, taps=6):
    """A channel's jumps eased over `frames` (a number or a socket; the mean of taps back in time, smoothstepped): the
    drop's 0 -> 1 step becomes an ease that any frame shows on its own."""
    acc = None
    for j in range(taps):
        v = C.chan_at(name, nb.sub(C.frame, nb.mul(frames, j / (taps - 1.0))))
        acc = v if acc is None else nb.add(acc, v)
    return nb.map_range(nb.div(acc, float(taps)), 0.0, 1.0, 0.0, 1.0, interp='SMOOTHSTEP')


def _spec_smooth(nb, g, C, src, band, frame=None):
    """The spectrum at a fractional band, read between its two neighbours (no steps between bands)."""
    f = C.frame if frame is None else frame
    b0 = nb.math('FLOOR', band)
    lo = C.spec_at(src, f, b0)
    hi = C.spec_at(src, f, nb.add(b0, 1.0))
    return nb.math('MAXIMUM', nb.mixf(nb.sub(band, b0), lo, hi), 0.0)


def _rot(nb, v, angle, kind='Z_AXIS'):
    return nb.out(nb.node('ShaderNodeVectorRotate', props={'rotation_type': kind}, inputs={'Vector': v,
                                                                                         'Angle': angle}))


def _vmadd(nb, a, b, c):
    """a * b + c, per component."""
    n = nb.node('ShaderNodeVectorMath', props={'operation': 'MULTIPLY_ADD'})
    for j, x in enumerate((a, b, c)):
        nb.set(n, j, x)
    return nb.out(n, 'Vector')


# ------------------------------------------------------------------------------------ MX StormOrb (Bad Normals)
# his other two wedges, turned (Euler XYZ, radians): the same flow seen from elsewhere (the start ball and the skin are
# round, so a turned copy is what his turned noise gives)
WEDGES = ((0.7, 0.45, 1.2), (1.9, -0.5, 0.25))
SKIN_BINS = 128


def _skin_profile(nb, g, C, src):
    """The spectrum round the picture (lows at the bottom, highs at the top, mirrored) in SKIN_BINS points, each the
    mean of the last four frames (weights .4 .3 .2 .1), so a skin drawing it moves with the music without flicker."""
    pts = nb.node('GeometryNodePoints', {'Count': SKIN_BINS, 'Radius': 0.01}).outputs[0]
    band = _mirror_band(nb, g, nb.div(nb.index(), float(SKIN_BINS)))
    acc = None
    for j, w in enumerate((0.4, 0.3, 0.2, 0.1)):
        v = nb.mul(_spec_smooth(nb, g, C, src, band, nb.sub(C.frame, float(j))), w)
        acc = v if acc is None else nb.add(acc, v)
    return nb.store(pts, 'mx_skin', nb.math('POWER', acc, g.socket('Curve')))


def _profile_at(nb, prof, a01):
    """The profile at 0..1 round the picture, read between its two nearest bins."""
    x = nb.mul(nb.math('FRACT', a01), float(SKIN_BINS))
    i0 = nb.math('FLOOR', x)
    v0 = nb.sample_index(prof, nb.named('mx_skin'), nb.math('FLOORED_MODULO', i0, float(SKIN_BINS)))
    v1 = nb.sample_index(prof, nb.named('mx_skin'), nb.math('FLOORED_MODULO', nb.add(i0, 1.0), float(SKIN_BINS)))
    return nb.mixf(nb.sub(x, i0), v0, v1)


def build_storm_orb():
    t = new_tree('MX StormOrb')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum the skin draws')
    g.inp('React To', 'MENU', key='React', description='The hits that throw the storm out and light it up')
    g.panel('Orb')
    g.inp('Radius', 'FLOAT', 1.25, 0.05, 50.0, subtype='DISTANCE', description='The skin\'s radius')
    g.inp('Filaments', 'INT', 2100, 3, 200000, description='Glowing threads in the storm, each a path through the '
          'flow (the density: more is denser and slower to work out)')
    g.inp('Wedges', 'INT', 3, 1, 3, description='Bad Normals\' wedges: the storm made again turned two other ways and '
          'joined, so the threads cost a third (1: every thread worked out)')
    g.inp('Steps', 'INT', 11, 2, 120, description='Points along each path: how far it runs (a curve through them)')
    g.inp('Step Size', 'FLOAT', 0.175, 0.0, 1.0, key='Step', description='How far a path moves in a step, as a share '
          'of the radius (Bad Normals: 0.07 over up to 90 steps)')
    g.inp('Emitter', 'FLOAT', 0.7, 0.0, 1.0, subtype='FACTOR', description='The ball the paths start in, as a share of '
          'the radius (Bad Normals: 0.3, with far longer paths)')
    g.inp('Noise Scale', 'FLOAT', 3.0, 0.0, 50.0, key='NScale', description='Higher: the flow turns more often (his '
          'Leaky Storm: 6)')
    g.inp('Strength', 'FLOAT', 2.5, 0.0, 10.0, description='How hard the flow pushes (his Leaky Storm: 1.5)')
    g.inp('Detail', 'FLOAT', 0.0, 0.0, 4.0, description='Finer swirls in the flow (Bad Normals: 1; each step up costs '
          'about a third more)')
    g.inp('Outward', 'FLOAT', 0.4, -2.0, 5.0, description='A steady push toward the skin: more makes a brighter skin, '
          '0 keeps everything in the core (his Leaky Storm: 0.25)')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.panel('Threads')
    g.inp('Life (s)', 'FLOAT', 1.6, 0.1, 30.0, key='Life', description='How long a thread lives: it grows out of the '
          'core along the flow of the moment it was born, holds, fades and is born again elsewhere (lives are '
          'staggered, so the storm never jumps)')
    g.inp('Life Random', 'FLOAT', 0.5, 0.0, 1.0, subtype='FACTOR', key='LifeR')
    g.inp('Grow', 'FLOAT', 0.45, 0.01, 1.0, subtype='FACTOR', description='The share of its life a thread takes to '
          'grow to full length')
    g.panel('Skin')
    g.inp('Spectrum', 'FLOAT', 0.25, 0.0, 2.0, description='How far its loudest band pushes the skin out, as a share '
          'of the radius (lows at the bottom, highs at the top, mirrored)')
    g.inp('Curve', 'FLOAT', 1.3, 0.25, 6.0)
    g.inp('Permeability', 'FLOAT', 0.05, 0.0, 1.0, subtype='FACTOR', description='The share of threads that leak '
          'through the skin as wisps (Bad Normals: 0.05; his Leaky Storm: 0.2)')
    g.inp('Drop Leaks', 'FLOAT', 0.3, 0.0, 1.0, subtype='FACTOR', key='DropLeaks',
          description='The extra share of the threads born in the drop that leak (three times as many born on its '
          'kicks: they burst out)')
    g.panel('Motion')
    g.inp('Speed', 'FLOAT', 0.06, 0.0, 5.0, description='How fast the flow changes on its own, per second (Bad '
          'Normals: 0.15; the motion that isn\'t the music)')
    g.inp('Kick Jolt', 'FLOAT', 0.12, 0.0, 2.0, key='Jolt', description='How far each kick swirls the whole flow on: '
          'every thread swings to a new path in the frames after it (it never runs back)')
    g.inp('Kick Push', 'FLOAT', 0.22, 0.0, 5.0, key='Push', description='How far a kick throws the skin and the wisps '
          'out, as a share of the radius: out on the frame of the kick, back over the next few')
    g.inp('Kick Pulse', 'FLOAT', 0.1, 0.0, 3.0, key='Kick', description='How much a kick swells the whole storm, the '
          'threads inside too')
    g.inp('Kick Glow', 'FLOAT', 0.6, 0.0, 10.0, key='KGlow', description='How much brighter a hit makes it: glow x '
          '(1 + this x the hit), so it holds between hits (Bad Normals: x (0.5 + kick))')
    g.inp('Bass Swell', 'FLOAT', 0.12, 0.0, 3.0, key='BassSwell', description='How much the bass swells the whole '
          'storm, as a share of the radius')
    g.inp('Bass Warp', 'FLOAT', 0.25, 0.0, 3.0, key='Warp', description='How far the bass pushes broad bulges out of '
          'the ball and dents it between them, as a share of the radius')
    g.inp('Warp Roll (turns per bar)', 'FLOAT', 0.25, -4.0, 4.0, key='Roll', description='How fast the bulges roll '
          'round the ball')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.02, -4.0, 4.0, key='Spin', description='The storm turning slowly round '
          'the vertical')
    g.panel('Look')
    g.inp('Thickness', 'FLOAT', 0.006, 0.0, 0.2, subtype='DISTANCE', description='The threads\' radius (thinner '
          'than about a pixel they flicker and fade in EEVEE)')
    g.inp('Tube Sides', 'INT', 3, 3, 12, key='Sides')
    g.inp('Material', 'MATERIAL')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    kick = C.chan_at_s(react, C.frame)
    punch = _held(nb, C, react, fall=0.7)                          # the hit, out on its frame, back over a few
    bass = C.chan_at('ch_bass', C.frame)
    bar = C.chan_at('ch_bar', C.frame)
    fps = g.socket('FPS')
    S, seed = g.socket('Steps'), g.socket('Seed')
    # the flow's clock, the same for every thread: seconds x Speed plus the kicks so far x Jolt (their running total,
    # read a frame on: it starts the frame after a kick, so the swirl starts on the kick's own frame) - forward only
    kacc = C.chan_at('ch_kick_acc', nb.add(C.frame, 1.0))
    wnow = nb.add(nb.madd(nb.div(C.frame, fps), g.socket('Speed'), nb.mul(kacc, g.socket('Jolt'))), nb.mul(seed, 0.731))
    nw = nb.math('MAXIMUM', g.socket('Wedges'), 1.0)
    N = nb.math('CEIL', nb.div(g.socket('Filaments'), nw))          # paths worked out (one wedge)
    nb.next_col()
    count = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY'})
    nb.set(count, 0, nb.float_to_int(N))
    nb.set(count, 1, S)
    idx = nb.index()
    s = nb.math('FLOORED_MODULO', idx, S)                          # the step along its path
    i = nb.math('FLOOR', nb.div(idx, S))                           # the path
    ii = nb.float_to_int(i)
    # each thread's life (the birth-frame trick): a staggered phase and length, its generation re-seeding it; it is
    # traced through the flow of now, so the whole storm swirls on when the flow's clock surges. Whether it leaks
    # is set at its birth frame: more in the drop, three times as many on the drop's kicks (the leaks burst out)
    life = nb.mul(g.socket('Life'), nb.madd(nb.sub(_rand(nb, 0.0, 1.0, ii, nb.add(seed, 12.0)), 0.5),
                                            g.socket('LifeR'), 1.0))
    life = nb.math('MAXIMUM', life, 0.05)
    u = nb.add(nb.div(nb.div(C.frame, fps), life), _rand(nb, 0.0, 1.0, ii, nb.add(seed, 11.0)))
    gen = nb.math('FLOOR', u)
    fb = nb.sub(C.frame, nb.mul(nb.mul(nb.sub(u, gen), life), fps))          # its birth frame
    perm = nb.madd(nb.mul(C.chan_at('ch_drop', fb), nb.madd(C.chan_at_s(react, fb), 2.0, 1.0)), g.socket('DropLeaks'),
                   g.socket('Permeability'))
    gs = nb.float_to_int(nb.add(nb.mul(gen, 3.0), seed))
    # his start: a ball of points (a direction x the emitter's radius x the cube root of a random), new each life
    d0 = nb.node('FunctionNodeRandomValue', props={'data_type': 'FLOAT_VECTOR'},
                 inputs={'Min': (-1.0, -1.0, -1.0), 'Max': (1.0, 1.0, 1.0), 'ID': ii, 'Seed': gs})
    r0 = nb.math('POWER', _rand(nb, 0.0, 1.0, ii, nb.add(gs, 1)), 1.0 / 3.0)
    p0 = nb.vmath('SCALE', nb.vmath('NORMALIZE', nb.out(d0, 'Value')), scale=nb.mul(r0, g.socket('Emitter')))
    pts = nb.node('GeometryNodePoints', {'Count': count.outputs[0], 'Position': p0, 'Radius': 0.01}).outputs[0]
    pts = nb.store(pts, 'mx_gid', ii, data_type='INT')
    pts = nb.store(pts, 'mx_w', s)
    pts = nb.store(pts, 'mx_stick', nb.compare('GREATER_THAN', _rand(nb, 0.0, 1.0, ii, nb.add(gs, 2)), perm))
    pts = nb.store(pts, 'mx_life', nb.sub(u, gen))                  # 0 born .. 1 gone
    push = nb.mul(g.socket('Outward'), g.socket('Step'))
    gain = nb.mul(g.socket('Strength'), g.socket('Step'))
    nb.next_col()
    # the paths, one step a pass: point s of a path is point s - 1 moved one step along his noise (2 noise - 1, plus
    # a push out), so only the newest point of each path reads the noise; a point that crosses the skin (radius 1
    # here) is put back on it - the sticky skin - unless its thread is one of the leaky ones
    rin, rout = _repeat(nb, pts, nb.sub(S, 1.0))
    inner = rin.outputs['Geometry']
    k = nb.add(nb.out(rin, 'Iteration'), 1.0)
    sel = nb.compare('EQUAL', nb.math('FLOORED_MODULO', nb.index(), S), k)
    prev = nb.sample_index(inner, nb.position(), nb.sub(nb.index(), 1.0), data_type='FLOAT_VECTOR')
    nz = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '4D'},
                 inputs={'Vector': prev, 'W': wnow, 'Scale': g.socket('NScale'), 'Detail': g.socket('Detail')})
    v = _vmadd(nb, nb.out(nz, 'Color'), (2.0, 2.0, 2.0), (-1.0, -1.0, -1.0))
    p1 = nb.vmath('ADD', prev, nb.vmath('ADD', nb.vmath('SCALE', v, scale=gain),
                                        nb.vmath('SCALE', nb.vmath('NORMALIZE', prev), scale=push)))
    L = nb.vmath('LENGTH', p1)
    snap = nb.mul(nb.compare('GREATER_THAN', L, 1.0), nb.named('mx_stick'))
    p2 = nb.mixv(snap, p1, nb.vmath('SCALE', p1, scale=nb.div(1.0, nb.math('MAXIMUM', L, 1e-5))))
    sp = nb.node('GeometryNodeSetPosition', {'Geometry': inner, 'Selection': sel, 'Position': p2})
    nb.link(sp.outputs[0], rout.inputs['Geometry'])
    nb.next_col()
    one = rout.outputs['Geometry']
    one = nb.store(one, 'mx_age', nb.clamp(nb.vmath('LENGTH', nb.position())))     # 0 the core .. 1 the skin
    # his other wedges: the storm turned, joined (a group id of its own for each copy's threads)
    geo = one
    for w, rot in enumerate(WEDGES):
        er = nb.node('FunctionNodeEulerToRotation', {'Euler': rot}).outputs[0]
        cp = nb.node('GeometryNodeTransform', {'Geometry': one, 'Rotation': er}).outputs[0]
        cp = nb.store(cp, 'mx_gid', nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY_ADD'},
                                            inputs={0: nb.float_to_int(N), 1: w + 1,
                                                    2: nb.named('mx_gid', 'INT')}).outputs[0], data_type='INT')
        geo = nb.switch('GEOMETRY', nb.compare('GREATER_THAN', nw, w + 1.5), geo, _join(nb, geo, cp))
    nb.next_col()
    # turned slowly on the bar clock, then the skin drawn: everything pushed out along its direction by the band of
    # that direction in the picture (the skin and the wisps, less toward the core) and thrown out by the kick; the
    # whole storm swelled by the kick and by the bass, and warped by it: broad bulges (a noise of the direction,
    # rolling round on the bar clock) pushed out and dented in as far as the bass is loud
    spin = nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(0.0, 0.0, nb.mul(nb.mul(bar, g.socket('Spin')),
                                                                                    2 * math.pi))}).outputs[0]
    geo = nb.node('GeometryNodeTransform', {'Geometry': geo, 'Rotation': spin}).outputs[0]
    P = nb.position()
    x, _y, z = nb.sep(P)
    a01 = nb.add(nb.div(nb.math('ARCTAN2', z, x), 2 * math.pi), 0.25)
    lvl = _profile_at(nb, _skin_profile(nb, g, C, src), a01)
    r = nb.vmath('LENGTH', P)
    outer = nb.map_range(r, 0.3, 1.0, 0.0, 1.0, interp='SMOOTHSTEP')
    bulge = nb.mul(nb.madd(nb.math('MINIMUM', lvl, 1.3), g.socket('Spectrum'), nb.mul(punch, g.socket('Push'))), outer)
    roll = nb.node('FunctionNodeAxisAngleToRotation', {'Axis': (0.38, 0.21, 0.9), 'Angle': nb.mul(nb.mul(
        bar, g.socket('Roll')), 2 * math.pi)}).outputs[0]
    dirn = nb.node('FunctionNodeRotateVector', {'Vector': nb.vmath('NORMALIZE', P), 'Rotation': roll}).outputs[0]
    lobe = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '3D'},
                   inputs={'Vector': dirn, 'Scale': 1.1, 'Detail': 0.0})
    warp = nb.mul(nb.mul(nb.sub(nb.out(lobe, 'Fac'), 0.5), 3.5), nb.mul(bass, g.socket('Warp')))
    swell = nb.add(nb.madd(punch, g.socket('Kick'), 1.0), nb.madd(bass, g.socket('BassSwell'), warp))
    grow = nb.mul(nb.mul(nb.add(bulge, 1.0), swell), g.socket('Radius'))
    # a thread grows along its path (its tip a fraction of a step: smooth), holds, then fades before its rebirth
    sw = nb.named('mx_w')
    lf = nb.named('mx_life')
    head = nb.mul(nb.clamp(nb.div(lf, g.socket('Grow'))), nb.sub(S, 1.0))
    shown = nb.clamp(nb.add(nb.sub(head, sw), 1.0))
    tt = nb.div(sw, nb.math('MAXIMUM', nb.sub(S, 1.0), 1.0))       # 0 a path's start .. 1 its end
    glow = nb.mul(nb.madd(punch, g.socket('KGlow'), 1.0), nb.map_range(tt, 0.0, 0.3, 0.3, 1.0))
    glow = nb.mul(glow, nb.map_range(r, 1.02, 1.7, 1.0, 0.1))      # the wisps fade as they fly off
    glow = nb.mul(nb.mul(glow, shown), nb.map_range(lf, 0.72, 1.0, 1.0, 0.0, interp='SMOOTHSTEP'))
    geo = nb.store(geo, 'mx_val', nb.madd(kick, 0.3, nb.mul(nb.math('MINIMUM', lvl, 1.2), 0.9)))
    geo = nb.store(geo, 'mx_u', nb.math('FRACT', a01))
    geo = nb.store(geo, 'mx_kick', kick)
    geo = nb.store(geo, 'mx_glow', glow)
    geo = nb.store(geo, 'mx_th', nb.mul(nb.mul(g.socket('Thickness'), nb.map_range(tt, 0.0, 0.3, 0.4, 1.0)), shown))
    geo = nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Position': nb.vmath('SCALE', P, scale=grow)}).outputs[0]
    p2c = nb.node('GeometryNodePointsToCurves', {'Points': geo, 'Curve Group ID': nb.named('mx_gid', 'INT'),
                                                 'Weight': sw}).outputs[0]
    p2c = nb.node('GeometryNodeCurveSplineType', props={'spline_type': 'CATMULL_ROM'}, inputs={'Curve': p2c}).outputs[0]
    p2c = nb.node('GeometryNodeSetSplineResolution', {'Geometry': p2c, 'Resolution': 2}).outputs[0]
    for a_ in ('mx_stick', 'mx_life'):
        p2c = nb.node('GeometryNodeRemoveAttribute', {'Geometry': p2c, 'Name': a_}).outputs[0]
    out = _tubes(nb, g, _drop_ids(nb, p2c))
    # (the curve through the points overshoots a little between them: no glow below 0, the shares kept in 0..1)
    out = nb.store(out, 'mx_glow', nb.math('MAXIMUM', nb.named('mx_glow'), 0.0))
    for a_ in ('mx_u', 'mx_age'):
        out = nb.store(out, a_, nb.clamp(nb.named(a_)))
    nb.link(out, g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = VERSIONS['MX StormOrb']
    return t


# ------------------------------------------------------------------------------------ MX FractalBloom (Bad Normals)
def build_fractal_bloom():
    t = new_tree('MX FractalBloom')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum that grows the faces')
    g.inp('React To', 'MENU', key='React', description='The hits that push the growth out')
    g.panel('Crystal')
    g.inp('Radius', 'FLOAT', 1.1, 0.05, 50.0, subtype='DISTANCE', description='The ball it grows from (80 faces, a '
          'band each: lows at the bottom, highs at the top, mirrored)')
    g.inp('Iterations', 'INT', 4, 0, 6, description='How many times every face sprouts again (Bad Normals: 4 for his '
          'Crystal Bloom, 6 on one face; each one about five times the faces)')
    g.inp('Base', 'INT', 0, 0, 1, description='v37 ("can u do the same thing but with these bad normal presets"): 0 the '
          'ball (80 faces); 1 his plane - one square face grown 6 times, his Fractal Ball and Onion Dome (each face '
          'its band by the way it faces round the middle)')
    g.inp('Offset', 'FLOAT', 0.6, -3.0, 3.0, description='How far a face first grows out, as a share of its size '
          '(Bad Normals: 0.5 his Crystal Bloom, 0.87 his Fractal Ball; below 0 it folds in)')
    g.inp('Scale', 'FLOAT', 0.55, 0.0, 4.0, description='How big the new top is against its face (Bad Normals: 0.55 '
          'his Crystal Bloom, 0.57 a fractal ball, 0.35 an onion dome)')
    g.inp('Offset Falloff', 'FLOAT', 0.75, 0.0, 1.5, key='OffFall', description='The growth each time again, against '
          'the last (Bad Normals: 0.75 his Crystal Bloom, 0.5 his Fractal Ball)')
    g.inp('Scale Falloff', 'FLOAT', 0.95, 0.0, 1.5, key='ScFall', description='The top\'s scale each time again, '
          'against the last (Bad Normals: 0.95 his Crystal Bloom, 0.5 his Fractal Ball)')
    g.inp('Rest', 'FLOAT', 0.35, 0.0, 2.0, description='How far a quiet face still grows, as a share of the Offset')
    g.inp('Spectrum', 'FLOAT', 1.0, 0.0, 4.0, description='How much further its band grows a face')
    g.inp('Curve', 'FLOAT', 1.3, 0.25, 6.0)
    g.panel('Drop')
    g.inp('Drop Offset', 'FLOAT', -0.75, -3.0, 3.0, key='DropOff', description='The Offset while the drop plays: '
          'turned inside out (his Inverted Frame: -0.75)')
    g.inp('Drop Scale', 'FLOAT', 1.73, 0.0, 4.0, key='DropSc', description='The Scale while the drop plays (his '
          'Inverted Frame: 1.73)')
    g.inp('Drop Falloff', 'FLOAT', 0.5, 0.0, 1.5, key='DropFall', description='Both falloffs while the drop plays (his '
          'Inverted Frame: 0.5; above about 0.6 the growing tops run away)')
    g.inp('Turn (s)', 'FLOAT', 1.0, 0.05, 8.0, key='Ease', description='How long it takes to turn inside out at the '
          'drop, and back')
    g.inp('Drop Glow', 'FLOAT', 1.5, 0.0, 10.0, key='DropGlow', description='How much brighter the tips glow while the '
          'drop plays (folded in, they shine out of the folds)')
    g.panel('Motion')
    g.inp('Kick Push', 'FLOAT', 0.6, 0.0, 4.0, key='Push', description='How much further a hit pushes the growth')
    g.inp('Bass Swell', 'FLOAT', 0.35, 0.0, 4.0, key='Bass', description='How much the bass swells the tops (the '
          'wobble)')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.03, -4.0, 4.0, key='Spin', description='The slow turn')
    g.panel('Look')
    g.inp('Material', 'MATERIAL')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    kick = C.chan_at_s(react, C.frame)
    bass = C.chan_at('ch_bass', C.frame)
    bar = C.chan_at('ch_bar', C.frame)
    drop = _eased(nb, C, 'ch_drop', nb.mul(g.socket('Ease'), g.socket('FPS')), taps=8)      # over Turn (s)
    its = g.socket('Iterations')
    nb.next_col()
    R = g.socket('Radius')
    ico = nb.node('GeometryNodeMeshIcoSphere', {'Radius': R, 'Subdivisions': 2}).outputs['Mesh']
    turn = nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(0.32, 0.0, nb.mul(nb.mul(bar, g.socket('Spin')),
                                                                                       2 * math.pi))}).outputs[0]
    ico = nb.node('GeometryNodeTransform', {'Geometry': ico, 'Rotation': turn}).outputs[0]
    plane = nb.compare('GREATER_THAN', g.socket('Base'), 0.5)
    pl = nb.node('GeometryNodeMeshGrid', {'Size X': nb.mul(R, 1.82), 'Size Y': nb.mul(R, 1.82), 'Vertices X': 2,
                                          'Vertices Y': 2}).outputs['Mesh']
    pl = nb.node('GeometryNodeTransform', {'Geometry': pl, 'Rotation': nb.node(
        'FunctionNodeEulerToRotation', {'Euler': nb.xyz(0.0, 0.0, nb.mul(nb.mul(bar, g.socket('Spin')),
                                                                         2 * math.pi))}).outputs[0]}).outputs[0]
    ico = nb.switch('GEOMETRY', plane, ico, pl)
    # a band per face by where it faces in the picture (read on the faces: their centres)
    x, _y, z = nb.sep(nb.position())
    a01 = nb.add(nb.div(nb.math('ARCTAN2', z, x), 2 * math.pi), 0.25)
    lvl = nb.math('POWER', _spec_smooth(nb, g, C, src, _mirror_band(nb, g, a01)), g.socket('Curve'))
    geo = nb.store(ico, 'mx_lvl', nb.math('MINIMUM', lvl, 1.3), domain='FACE')
    geo = nb.store(geo, 'mx_u', nb.math('FRACT', a01), domain='FACE')
    geo = nb.store(geo, 'mx_h', 0.0, domain='FACE')
    # his repeat: extrude every face on its own, shrink (or grow) the new tops, each time again with both scaled by
    # the falloffs; a face's growth = Offset x (Rest + Spectrum x its band), pushed by the hit, the tops swelled by
    # the bass; at the drop Offset and Scale ease to his Inverted Frame (it folds inside out)
    off = nb.mixf(drop, g.socket('Offset'), g.socket('DropOff'))
    sc = nb.mixf(drop, g.socket('Scale'), g.socket('DropSc'))
    size = nb.mul(R, nb.switch('FLOAT', plane, 0.275, 0.91))        # half a face's edge
    off_f = nb.mixf(drop, g.socket('OffFall'), g.socket('DropFall'))
    sc_f = nb.mixf(drop, g.socket('ScFall'), g.socket('DropFall'))
    nb.next_col()
    rin, rout = _repeat(nb, geo, its)
    inner = rin.outputs['Geometry']
    k = nb.out(rin, 'Iteration')
    # (v37, the plane: each new face its band by the way its centre lies round the middle - read again every pass)
    px_, py_, _pz_ = nb.sep(nb.position())
    pa01 = nb.add(nb.div(nb.math('ARCTAN2', py_, px_), 2 * math.pi), 0.5)
    plvl = nb.math('POWER', _spec_smooth(nb, g, C, src, _mirror_band(nb, g, pa01)), g.socket('Curve'))
    inner = nb.switch('GEOMETRY', plane, inner, nb.store(nb.store(inner, 'mx_lvl', nb.math('MINIMUM', plvl, 1.3),
                                                                   domain='FACE'), 'mx_u', pa01, domain='FACE'))
    off_k = nb.mul(nb.mul(off, size), nb.math('POWER', off_f, k))
    grow = nb.madd(nb.named('mx_lvl'), g.socket('Spectrum'), g.socket('Rest'))
    ext = nb.node('GeometryNodeExtrudeMesh', props={'mode': 'FACES'},
                  inputs={'Mesh': inner, 'Offset Scale': nb.mul(nb.mul(off_k, grow), nb.madd(kick, g.socket('Push'),
                                                                                             1.0)),
                          'Individual': True})
    sc_k = nb.mul(nb.mul(sc, nb.math('POWER', sc_f, k)),
                  nb.madd(bass, g.socket('Bass'), 1.0))
    se = nb.node('GeometryNodeScaleElements', props={'domain': 'FACE'},
                 inputs={'Geometry': nb.out(ext, 'Mesh'), 'Selection': nb.out(ext, 'Top'), 'Scale': sc_k})
    hh = nb.store(se.outputs[0], 'mx_h', nb.add(nb.named('mx_h'), nb.out(ext, 'Top')), domain='FACE')
    nb.link(hh, rout.inputs['Geometry'])
    nb.next_col()
    geo = rout.outputs['Geometry']
    # the tips glow with their band: a face's height in the growth (how many times it was a new top), 1 at the
    # outermost tips
    tip = nb.math('POWER', nb.div(nb.named('mx_h'), nb.math('MAXIMUM', its, 1.0)), 4.0)
    tip = nb.switch('FLOAT', nb.compare('LESS_THAN', its, 0.5), tip, 1.0)
    ll = nb.named('mx_lvl')
    geo = nb.store(geo, 'mx_val', nb.madd(kick, 0.3, nb.mul(ll, 0.9)), domain='FACE')
    # its age: 0 at the outermost tips (the newest growth) .. 1 on the first walls, deep in the crevices (the AO
    # Crystal surface reads it as its crevices where EEVEE's screen-space AO can't see them)
    age = nb.sub(1.0, nb.div(nb.named('mx_h'), nb.math('MAXIMUM', its, 1.0)))
    geo = nb.store(geo, 'mx_age', nb.switch('FLOAT', nb.compare('LESS_THAN', its, 0.5), age, 0.0), domain='FACE')
    geo = nb.store(geo, 'mx_kick', kick, domain='FACE')
    glow = nb.mul(nb.mul(tip, nb.madd(ll, 1.4, 0.15)), nb.madd(drop, g.socket('DropGlow'), 1.0))
    geo = nb.store(geo, 'mx_glow', glow, domain='FACE')
    for a in ('mx_lvl', 'mx_h'):
        geo = nb.node('GeometryNodeRemoveAttribute', {'Geometry': geo, 'Name': a}).outputs[0]
    geo = nb.node('GeometryNodeSetShadeSmooth', props={'domain': 'FACE'},
                  inputs={'Geometry': geo, 'Shade Smooth': False}).outputs[0]
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = VERSIONS['MX FractalBloom']
    return t


# ------------------------------------------------------------------------------------ MX Lantern (CGMatter)
def build_lantern():
    t = new_tree('MX Lantern')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum the rims glow with (a band group a shell, the bass '
          'innermost)')
    g.inp('React To', 'MENU', key='React', description='The hits that kick the rims brighter')
    g.panel('Shells')
    g.inp('Shells', 'INT', 7, 1, 24, description='Bowls nested round one centre (CGMatter: 7)')
    g.inp('Inner Radius', 'FLOAT', 0.6, 0.15, 20.0, subtype='DISTANCE', key='Inner', description='The smallest shell: '
          'keep room inside for the light at the centre')
    g.inp('Spacing', 'FLOAT', 0.2, 0.0, 10.0, subtype='DISTANCE', description='From one shell to the next')
    g.inp('Thickness', 'FLOAT', 0.024, 0.0, 1.0, subtype='DISTANCE', description='The shells\' wall')
    g.inp('Coverage', 'FLOAT', 0.5, 0.05, 1.0, subtype='FACTOR', description='How far round each shell wraps (0.5 a '
          'bowl, CGMatter\'s; more holds the light in, 1 closed: with many shells little of it then gets out)')
    g.inp('Segments', 'INT', 64, 8, 256, description='Round each shell')
    g.inp('Rim', 'FLOAT', 0.03, 0.0, 1.0, subtype='DISTANCE', description='How wide the glowing line round each rim '
          'is: a thin lip of light on the edge of the shell, the same on every shell')
    g.panel('Slots')
    g.inp('Slots', 'INT', 14, 0, 128, description='Slots cut round each rim: the light shoots out through them in '
          'beams (CGMatter: 14)')
    g.inp('Slot Width', 'FLOAT', 0.45, 0.0, 1.0, subtype='FACTOR', key='SlotW', description='How much of the way '
          'round is cut away (CGMatter: 0.3; wider lets the light through all the shells more often)')
    g.inp('Slot Band', 'FLOAT', 0.8, 0.0, 1.0, subtype='FACTOR', key='SlotB', description='How far down the shell the '
          'slots run (a solid ring stays at the rim; CGMatter: 0.5)')
    g.panel('Motion')
    g.inp('Tilt', 'FLOAT', 0.3, -3.2, 3.2, subtype='ANGLE', description='How far the shells lean (CGMatter: 0.3)')
    g.inp('Drop Tilt', 'FLOAT', 0.45, -3.2, 3.2, subtype='ANGLE', key='DropTilt', description='The lean while the '
          'drop plays (CGMatter: 0.6)')
    g.inp('Band Tilt', 'FLOAT', 0.35, -3.2, 3.2, subtype='ANGLE', key='BandTilt', description='The extra lean of a '
          'shell at full band (CGMatter: 0.35)')
    g.inp('Turn (per beat)', 'FLOAT', 0.43, -6.3, 6.3, subtype='ANGLE', key='Turn', description='How far each shell '
          'lurches round on every beat, neighbours the other way (CGMatter: 0.5 a second)')
    g.inp('Snap', 'FLOAT', 3.0, 1.0, 20.0, description='How sharply they lurch on the beat, then hold (1: an even '
          'turn)')
    g.inp('Phase', 'FLOAT', 0.5, -6.3, 6.3, subtype='ANGLE', description='The turn from one shell to the next '
          '(CGMatter: 1; less lines their slots up more often, so more beams get out)')
    g.inp('Band Turn', 'FLOAT', 0.25, -6.3, 6.3, subtype='ANGLE', key='BandTurn', description='The extra turn of a '
          'shell at full band (CGMatter: 0.25)')
    g.inp('Curve', 'FLOAT', 1.5, 0.25, 6.0)
    g.panel('Look')
    g.inp('Material', 'MATERIAL')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    kick = C.chan_at_s(react, C.frame)
    beat = C.chan_at('ch_beat', C.frame)
    drop = _eased(nb, C, 'ch_drop', frames=24.0, taps=8)
    n = nb.math('MAXIMUM', g.socket('Shells'), 1.0)
    nb.next_col()
    # one shell: a sphere cut to a bowl at the rim height, its rim's ring of points marked, slots cut round it in a
    # band below the rim (a solid ring left at the top)
    seg = g.socket('Segments')
    uvs = nb.node('GeometryNodeMeshUVSphere', {'Segments': seg, 'Rings': nb.math('MAXIMUM', nb.math('ROUND', nb.mul(
        seg, 0.5)), 3.0), 'Radius': 1.0}).outputs['Mesh']
    keep = nb.mul(nb.math('COSINE', nb.mul(g.socket('Coverage'), math.pi)), -1.0)       # the rim's height
    _x, _y, pz = nb.sep(nb.position())
    cut = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT', 'mode': 'ALL'},
                  inputs={'Geometry': uvs, 'Selection': nb.compare('GREATER_THAN', pz, nb.add(keep, 1e-4))}).outputs[0]
    top = nb.out(nb.node('GeometryNodeAttributeStatistic', props={'data_type': 'FLOAT', 'domain': 'POINT'},
                         inputs={'Geometry': cut, 'Attribute': pz}), 'Max')               # the rim: the top ring kept
    shell = nb.store(cut, 'mx_rim', nb.compare('GREATER_THAN', pz, nb.sub(top, 1e-4)))
    px, py, pz2 = nb.sep(nb.position())
    az = nb.add(nb.div(nb.math('ARCTAN2', py, px), 2 * math.pi), 0.5)
    stripe = nb.compare('LESS_THAN', nb.math('FRACT', nb.mul(az, g.socket('Slots'))), g.socket('SlotW'))
    depth = nb.add(top, 1.0)
    lo = nb.sub(top, nb.mul(g.socket('SlotB'), depth))
    hi = nb.sub(top, nb.mul(0.1, depth))
    slot = nb.mul(nb.mul(stripe, nb.mul(nb.compare('GREATER_THAN', pz2, lo), nb.compare('LESS_THAN', pz2, hi))),
                  nb.compare('GREATER_THAN', g.socket('Slots'), 0.5))
    shell = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'FACE', 'mode': 'ALL'},
                    inputs={'Geometry': shell, 'Selection': slot}).outputs[0]
    shell = nb.store(shell, 'mx_u', nb.math('FRACT', az))
    nb.next_col()
    # a point per shell, each with its band group (shell i: band group i of n, the bass innermost, three bands read)
    pts = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(n), 'Radius': 0.01}).outputs[0]
    i = nb.index()
    span = nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.88)
    bc = nb.mul(nb.div(nb.add(i, 0.5), n), span)
    bw = nb.math('MAXIMUM', nb.div(span, nb.mul(n, 3.0)), 0.5)
    lvl = None
    for o_ in (-1.0, 0.0, 1.0):
        v = nb.math('MAXIMUM', C.spec_at(src, C.frame, nb.madd(bw, o_, bc)), 0.0)
        lvl = v if lvl is None else nb.add(lvl, v)
    lvl = nb.math('POWER', nb.div(lvl, 3.0), g.socket('Curve'))
    pts = nb.store(pts, 'mx_val', nb.madd(kick, 0.3, nb.mul(nb.math('MINIMUM', lvl, 1.2), 0.9)))
    pts = nb.store(pts, 'mx_age', nb.div(i, nb.math('MAXIMUM', nb.sub(n, 1.0), 1.0)))
    pts = nb.store(pts, 'mx_kick', kick)
    pts = nb.store(pts, 'mx_lvl', lvl)
    nb.next_col()
    # CGMatter's turn: leaned on X (more on the drop and with the band), then round Z: a lurch on every beat (the
    # stepped beat), neighbours turning opposite ways, each shell a Phase further on and turned more by its band
    lv = nb.named('mx_lvl')
    tilt = nb.madd(lv, g.socket('BandTilt'), nb.mixf(drop, g.socket('Tilt'), g.socket('DropTilt')))
    side = nb.sub(1.0, nb.mul(nb.math('FLOORED_MODULO', i, 2.0), 2.0))                 # +1, -1, +1 ...
    spin = nb.add(nb.add(nb.mul(nb.mul(_stepped(nb, beat, g.socket('Snap')), g.socket('Turn')), side),
                         nb.mul(i, g.socket('Phase'))), nb.mul(lv, g.socket('BandTurn')))
    rot = nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(tilt, 0.0, spin)}).outputs[0]
    rad = nb.madd(i, g.socket('Spacing'), g.socket('Inner'))
    ax = nb.node('FunctionNodeRotateVector', {'Vector': (0.0, 0.0, 1.0), 'Rotation': rot}).outputs[0]
    pts = nb.store(nb.store(pts, 'mx_ax', ax, data_type='FLOAT_VECTOR'), 'mx_rad', rad)    # its axis, its size
    iop = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': shell, 'Rotation': rot,
                                                   'Scale': nb.xyz(rad, rad, rad)})
    real = nb.node('GeometryNodeRealizeInstances', {'Geometry': iop.outputs[0]}).outputs[0]
    nb.next_col()
    # the line: each rim's edges drawn out a little further along the shell (toward its open end), a lip as wide as
    # Rim on every shell; it glows from nothing where it leaves the bowl to full at its edge, so only a thin line of
    # light runs round each rim (the sphere's own rings are far too coarse to light a thin one)
    U = nb.named('mx_ax', 'FLOAT_VECTOR')
    Pn = nb.vmath('NORMALIZE', nb.position())
    along = nb.vmath('NORMALIZE', nb.vmath('SUBTRACT', U, nb.vmath('SCALE', Pn, scale=nb.vmath('DOT_PRODUCT', U, Pn))))
    lw = nb.math('MAXIMUM', g.socket('Rim'), 1e-4)
    lip = nb.node('GeometryNodeExtrudeMesh', props={'mode': 'EDGES'},
                  inputs={'Mesh': real, 'Selection': nb.compare('GREATER_THAN', nb.named('mx_rim'), 0.99),
                          'Offset': along, 'Offset Scale': lw, 'Individual': False})
    up = nb.sub(nb.vmath('DOT_PRODUCT', nb.position(), U), nb.mul(nb.named('mx_rad'), top))   # above the old rim
    rise = nb.mul(lw, nb.math('SQRT', nb.math('MAXIMUM', nb.sub(1.0, nb.mul(top, top)), 1e-4)))
    real = nb.store(nb.out(lip, 'Mesh'), 'mx_glow', nb.clamp(nb.div(up, rise)))
    nb.next_col()
    # the wall, once, on the realized shells: extruded outward plus the flipped original, welded at the rims
    ex = nb.node('GeometryNodeExtrudeMesh', props={'mode': 'FACES'},
                 inputs={'Mesh': real, 'Offset Scale': g.socket('Thickness'), 'Individual': False})
    ff = nb.node('GeometryNodeFlipFaces', {'Mesh': real}).outputs[0]
    mg = nb.node('GeometryNodeMergeByDistance', {'Geometry': _join(nb, nb.out(ex, 'Mesh'), ff), 'Distance': 1e-5})
    geo = mg.outputs[0]
    for a in ('mx_lvl', 'mx_rim', 'mx_ax', 'mx_rad'):
        geo = nb.node('GeometryNodeRemoveAttribute', {'Geometry': geo, 'Name': a}).outputs[0]
    sm = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': geo, 'Shade Smooth': True})
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': sm.outputs[0], 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = VERSIONS['MX Lantern']
    return t


# ------------------------------------------------------------------------------------ MX SpectrumBloom (MTR Animation)
def _petal_width(nb, v, leaf):
    """MTR's outlines (half widths along the petal, v 0 at the base .. 1 at the tip): the petal widest at 57 %, round
    at the tip; the leaf a pointed blade."""
    a = nb.mul(nb.math('POWER', nb.div(v, 0.57), 0.9), 0.3)
    uu = nb.clamp(nb.div(nb.sub(v, 0.57), 0.43))
    b = nb.mul(nb.math('SQRT', nb.math('MAXIMUM', nb.sub(1.0, nb.mul(uu, uu)), 0.0)), nb.madd(uu, -0.2, 1.0))
    b = nb.mul(b, 0.3)
    petal = nb.switch('FLOAT', nb.compare('GREATER_THAN', v, 0.57), nb.math('MAXIMUM', a, 0.004),
                      nb.math('MAXIMUM', b, 0.012))
    lf = nb.mul(nb.mul(nb.math('SINE', nb.mul(nb.math('MINIMUM', nb.math('POWER', v, 0.75), 1.0), math.pi)),
                       nb.madd(v, -0.25, 1.0)), 0.17)
    return nb.switch('FLOAT', leaf, petal, nb.math('MAXIMUM', lf, 0.004))


def build_spectrum_bloom():
    t = new_tree('MX SpectrumBloom')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum that opens the rings of petals (the bass on the '
          'big outer petals, the highs in the heart)')
    g.inp('React To', 'MENU', key='React', description='The hits that flare the petal tips')
    g.panel('Flower')
    g.inp('Size', 'FLOAT', 1.6, 0.05, 50.0, description='How big it is (MTR\'s petal is 1.13 long: this scales it)')
    g.inp('Petals', 'INT', 60, 4, 400, description='Copies of the petal round the spiral, the last few of them leaves '
          '(MTR: 60)')
    g.inp('Leaves', 'INT', 8, 0, 100, description='How many of them are leaves under the flower (MTR: 8)')
    g.inp('Spiral', 'FLOAT', 59.19, -400.0, 400.0, description='The turn over all the copies, in radians (MTR: 59.19, '
          'about 56.5 degrees each)')
    g.inp('Inner Curl', 'FLOAT', 1.21, -3.0, 3.0, description='How far the heart\'s petals curl up (MTR: 1.21)')
    g.inp('Cup', 'FLOAT', -0.23, -2.0, 2.0, description='How much each petal cups across (MTR: -0.23)')
    g.inp('Wobble', 'FLOAT', 0.3, 0.0, 2.0, description='A slight irregularity (MTR: 0.3)')
    g.inp('Smooth', 'INT', 1, 0, 3, description='Subdivision of the petals (MTR: 2)')
    g.panel('Bloom')
    g.inp('Bud', 'FLOAT', 2.4, 0.0, 6.0, description='How closed it is in the quiet parts (MTR: 2.4, a bud)')
    g.inp('Open', 'FLOAT', 1.12, 0.0, 6.0, description='How open it is at full (MTR: 1.19 open, 1.05 the dip)')
    g.inp('Loudness', 'FLOAT', 0.7, 0.0, 1.0, subtype='FACTOR', description='How far the song\'s intensity opens it')
    g.inp('Drop', 'FLOAT', 0.3, 0.0, 1.0, subtype='FACTOR', description='How far the drop opens it the rest of the way')
    g.inp('Band Open', 'FLOAT', 0.35, 0.0, 2.0, key='RingBand', description='How much further each ring of petals '
          'opens with its band')
    g.inp('Ring Size', 'INT', 8, 1, 60, key='Ring', description='Petals to a ring, each ring its band')
    g.inp('Curve', 'FLOAT', 1.3, 0.25, 6.0)
    g.panel('Motion')
    g.inp('Kick Flare', 'FLOAT', 0.35, 0.0, 1.0, key='Flare', description='How far a hit flares the petal tips back '
          'and lights them')
    g.inp('Turn (turns per bar)', 'FLOAT', 0.01, -4.0, 4.0, key='Turn', description='The slow turn')
    g.inp('Breath', 'FLOAT', 0.12, 0.0, 2.0, description='A slow sway back and forth over four bars, in radians (the '
          'motion that isn\'t the music)')
    g.panel('Look')
    g.inp('Material', 'MATERIAL')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    kick = C.chan_at_s(react, C.frame)
    bar = C.chan_at('ch_bar', C.frame)
    inten = C.chan_at('ch_intensity', C.frame)
    drop = _eased(nb, C, 'ch_drop', frames=36.0, taps=8)
    Np = nb.math('MAXIMUM', g.socket('Petals'), 1.0)
    nb.next_col()
    # the petal: a grid along +Y, u across and v along (kept for the surface), his outlines as half widths (the petal
    # and the leaf) and his wobble worked out once on it
    grid = nb.node('GeometryNodeMeshGrid', {'Size X': 1.0, 'Size Y': 1.0, 'Vertices X': 12, 'Vertices Y': 18})
    gx, gy, _ = nb.sep(nb.position())
    pet = nb.store(nb.store(grid.outputs['Mesh'], 'mx_u', nb.add(gx, 0.5)), 'mx_v', nb.add(gy, 0.5))
    v0 = nb.named('mx_v')
    pet = nb.store(pet, 'mx_hwp', _petal_width(nb, v0, False))
    pet = nb.store(pet, 'mx_hwl', nb.mul(_petal_width(nb, v0, True), 1.77))
    nz = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '3D'},
                 inputs={'Vector': nb.xyz(nb.named('mx_u'), nb.mul(v0, 1.13), 0.0), 'Scale': 5.0, 'Detail': 2.0,
                         'Roughness': 0.5})
    pet = nb.store(pet, 'mx_wob', nb.vmath('SUBTRACT', nb.out(nz, 'Color'), (0.5, 0.5, 0.5)), data_type='FLOAT_VECTOR')
    # the copies: a point each, ID 1..Petals (the heart first, the last Leaves of them leaves); everything that is the
    # same over a petal is worked out here, on the points: its ring and band, how open it is (his Closed, k), its
    # place round the spiral, how far a hit flares it
    pts = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(Np), 'Radius': 0.01}).outputs[0]
    ID = nb.add(nb.index(), 1.0)
    leaf = nb.compare('GREATER_THAN', ID, nb.sub(Np, g.socket('Leaves')))
    ring = nb.math('FLOOR', nb.div(nb.sub(ID, 1.0), nb.math('MAXIMUM', g.socket('Ring'), 1.0)))
    rings = nb.math('MAXIMUM', nb.math('FLOOR', nb.div(nb.sub(nb.sub(Np, g.socket('Leaves')), 1.0),
                                                       nb.math('MAXIMUM', g.socket('Ring'), 1.0))), 1.0)
    rn = nb.clamp(nb.div(ring, rings))                             # 0 the heart .. 1 the outermost ring
    band = nb.mul(nb.sub(1.0, rn), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.85))
    lvl = nb.math('POWER', _spec_smooth(nb, g, C, src, band), g.socket('Curve'))
    lvl = nb.switch('FLOAT', leaf, nb.math('MINIMUM', lvl, 1.2), 0.0)
    song = nb.add(nb.mul(nb.map_range(inten, 0.2, 0.95, 0.0, 1.0, interp='SMOOTHSTEP'), g.socket('Loudness')),
                  nb.mul(drop, g.socket('Drop')))
    op = nb.clamp(nb.madd(lvl, g.socket('RingBand'), song))
    turn = nb.add(nb.mul(nb.mul(bar, g.socket('Turn')), 2 * math.pi),
                  nb.mul(nb.math('SINE', nb.mul(bar, math.pi / 2)), g.socket('Breath')))
    flip = nb.sub(nb.mul(nb.compare('GREATER_THAN', _rand(nb, 0.0, 1.0, nb.float_to_int(ID), 5), 0.5), 2.0), 1.0)
    pts = nb.store(pts, 'mx_k', nb.mixf(op, g.socket('Bud'), g.socket('Open')))     # his Closed, per petal
    pts = nb.store(pts, 'mx_f', nb.div(ID, Np))
    pts = nb.store(pts, 'mx_leaf', leaf)
    pts = nb.store(pts, 'mx_lift', nb.mul(nb.sub(Np, ID), 0.005))   # each copy 5 mm above the next
    pts = nb.store(pts, 'mx_spin', nb.add(nb.mul(nb.div(ID, Np), g.socket('Spiral')), turn))
    pts = nb.store(pts, 'mx_fl', nb.mul(nb.mul(kick, g.socket('Flare')), nb.sub(1.0, leaf)))
    pts = nb.store(pts, 'mx_flip', flip)
    pts = nb.store(pts, 'mx_val', nb.madd(kick, 0.3, nb.mul(lvl, 0.9)))
    pts = nb.store(pts, 'mx_age', rn)
    pts = nb.store(pts, 'mx_kick', kick)
    pts = nb.store(pts, 'mx_lvl', lvl)
    real = nb.node('GeometryNodeRealizeInstances', {'Geometry': nb.node(
        'GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': pet}).outputs[0]}).outputs[0]
    nb.next_col()
    # MTR's matrices, per vertex: g = clamp(k - y); T = lerp(Inner Curl, g, ID / max); curl = T y / length; cup =
    # lerp(-1.23, 1, x across) x Cup x T; spin = Spiral x ID / max; P' = Rz(spin) Rx(curl) Ry(cup) P. A hit flares
    # the tips back (less curl toward the tip)
    u, v = nb.named('mx_u'), nb.named('mx_v')
    lf = nb.compare('GREATER_THAN', nb.named('mx_leaf'), 0.5)
    L = nb.switch('FLOAT', lf, 1.13, nb.mul(0.8, 1.77))
    hw = nb.switch('FLOAT', lf, nb.named('mx_hwp'), nb.named('mx_hwl'))
    wob = nb.vmath('SCALE', nb.named('mx_wob', 'FLOAT_VECTOR'),
                   scale=nb.mul(nb.mul(g.socket('Wobble'), g.socket('Wobble')), nb.named('mx_flip')))
    P = nb.vmath('ADD', nb.xyz(nb.mul(hw, nb.sub(nb.mul(u, 2.0), 1.0)), nb.mul(v, L), nb.named('mx_lift')), wob)
    px, py, _pz = nb.sep(P)
    T = nb.mixf(nb.named('mx_f'), g.socket('Inner Curl'), nb.clamp(nb.sub(nb.named('mx_k'), py)))
    curl = nb.mul(nb.mul(T, v), nb.sub(1.0, nb.mul(nb.named('mx_fl'), nb.mul(nb.mul(v, v), v))))
    cup = nb.mul(nb.map_range(px, -0.3, 0.3, -1.23, 1.0), nb.mul(T, g.socket('Cup')))  # (his x: the widest +-0.3)
    q = _rot(nb, _rot(nb, _rot(nb, P, cup, 'Y_AXIS'), curl, 'X_AXIS'), nb.named('mx_spin'), 'Z_AXIS')
    geo = nb.node('GeometryNodeSetPosition', {'Geometry': real, 'Position': nb.vmath('SCALE', q, scale=g.socket(
        'Size'))}).outputs[0]
    tip = nb.map_range(v, 0.72, 1.0, 0.0, 1.0, interp='SMOOTHSTEP')
    glow = nb.mul(nb.mul(tip, tip), nb.add(nb.named('mx_fl'), nb.mul(nb.named('mx_lvl'), 0.5)))
    geo = nb.store(geo, 'mx_glow', nb.switch('FLOAT', lf, glow, 0.0))
    for a_ in ('mx_k', 'mx_f', 'mx_lift', 'mx_spin', 'mx_fl', 'mx_flip', 'mx_lvl', 'mx_hwp', 'mx_hwl', 'mx_wob'):
        geo = nb.node('GeometryNodeRemoveAttribute', {'Geometry': geo, 'Name': a_}).outputs[0]
    sm = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': geo, 'Shade Smooth': True}).outputs[0]
    sub = nb.node('GeometryNodeSubdivisionSurface', {'Mesh': sm, 'Level': g.socket('Smooth')}).outputs[0]
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': sub, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = V27A_VERSION
    return t


BUILDERS = {'MX StormOrb': build_storm_orb, 'MX FractalBloom': build_fractal_bloom, 'MX Lantern': build_lantern,
            'MX SpectrumBloom': build_spectrum_bloom}
for _n, _b in BUILDERS.items():
    _b.version = VERSIONS.get(_n, V27A_VERSION)
