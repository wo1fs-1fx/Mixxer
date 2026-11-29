"""v27: geometry-node visualizers from the artists' skills (their techniques, not their scenes) - part c:
TheMathewFlames and Max Hay. Each reads the baked audio like groups.py's (MX_DATA_*: plays, scrubs and renders exactly,
nothing running at render time) and stores mx_val / mx_age / mx_u / mx_kick / mx_glow, so it wears any Surface and
takes any Visualizer Effect.

  MX WarpTunnel   TheMathewFlames' warp tunnel: dashes rushing at you down a tube toward a banded glow at its far end,
                  a line of them a band (lows at the bottom, highs at the top), surging on every beat, every pose held
                  for two frames and the dashes re-rolled each time they come round, ink round each dash
  MX SpeedLines   TheMathewFlames' V2 speed lines: rows of tapered streaks sweeping across the frame on 2s in three
                  layers (dense dark back, coloured middle, sparse bright front), a row a band: its streaks as long
                  and as many as it is loud, a burst on every hit, all of them in the drop; their speed is the song's
                  (a lurch on every kick, a surge on every beat, slow in the quiet parts, rushing in the drop)
  MX KaleidoCube  Max Hay's kaleidoscope cube: a cube turned corner-on (a hexagon), its faces a mandala folded eight
                  ways (the Kaleidoscope surface draws it from the cut, distortion and drift stored here), the
                  waveform drawn round each face folded the same way, smaller layers turning against it, a metallic
                  core and a glass shell
  MX RingWells    Max Hay's inset floor: stepped stone wells, each well's bottom lit by the band of its distance from
                  the centre and sinking deeper with it (the spectrum spreads outward, every hit a ripple of light
                  running out), his amber glow ring standing at the centre
"""
import math

from .groups import REACT_CHANNELS, SPEC_SOURCES, WAVE_SOURCES, Ctx, _join, _menu_default, data_inputs
from .groups_art import _rand
from .groups_v26 import _mirror_band, _stepped, _tubes
from .nodes import NB, Iface, new_tree

V27C_VERSION = 1
VERSIONS = {'MX SpeedLines': 2,                 # (2: the speed is the song's, v28: rebuild it)
            'MX WarpTunnel': 2}                 # (2: its Start is its own input, not the song's start frame)


# ------------------------------------------------------------------------------------ shared
def _hold(nb, g, C):
    """The song frame held for 'Hold' frames (TheMathewFlames animates and re-rolls everything on 2s). A pose shows
    the music of its last frame, so a hit is never late (at most a frame early, as light reaches you before sound)."""
    n = nb.math('MAXIMUM', g.socket('Hold'), 1.0)
    return nb.add(nb.mul(nb.math('FLOOR', nb.div(C.frame, n)), n), nb.sub(n, 1.0))


def _sum_to(nb, C, rate, frame):
    """The running sum of `rate` (a field read on the channels' mesh: a point a frame) over the song's frames before
    `frame` (a whole frame): a clock whose speed follows the music, worked out again for every frame from the baked
    channels, so any frame shows the same however you got there; it never runs backward while the rate stays >= 0."""
    acc = nb.node('GeometryNodeAccumulateField', props={'data_type': 'FLOAT', 'domain': 'POINT'},
                  inputs={'Value': rate})
    return nb.sample_index(C.chan, nb.out(acc, 'Trailing'), nb.float_to_int(C.clamp_frame(frame)))


def _imul(nb, a, b, op='MULTIPLY'):
    n = nb.node('FunctionNodeIntegerMath', props={'operation': op})
    nb.set(n, 0, a)
    nb.set(n, 1, b)
    return n.outputs[0]


def _bool(nb, op, a, b=None):
    n = nb.node('FunctionNodeBooleanMath', props={'operation': op})
    nb.set(n, 0, a)
    if b is not None:
        nb.set(n, 1, b)
    return n.outputs[0]


def _ribbon(nb, along=8):
    """The strip every streak is instanced from: 3 vertices across (mx_k_w -1 .. 1) and `along` long (mx_k_a 0 at the
    tail .. 1 at the head); _streaks bends it into place."""
    grid = nb.node('GeometryNodeMeshGrid', {'Size X': 2.0, 'Size Y': 1.0, 'Vertices X': 3, 'Vertices Y': along})
    x, y, _z = nb.sep(nb.position())
    return nb.store(nb.store(grid.outputs['Mesh'], 'mx_k_w', x), 'mx_k_a', nb.add(y, 0.5))


def _profile(nb, a):
    """TheMathewFlames' speed-line shape along a streak (0 tail .. 1 head): a blunt head over its last seventh and a
    long taper behind, min(7 (1 - a), 1) a^0.65."""
    return nb.mul(nb.math('MINIMUM', nb.mul(nb.sub(1.0, a), 7.0), 1.0), nb.math('POWER', a, 0.65))


def _streaks(nb, pts, show):
    """A ribbon on every shown point, realized: each vertex then carries its streak's mx_k_* values and its place on
    the ribbon (mx_k_w across, mx_k_a along)."""
    iop = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts, 'Selection': show, 'Instance': _ribbon(nb)})
    return nb.node('GeometryNodeRealizeInstances', {'Geometry': iop.outputs[0]}).outputs[0]


def _drop_k(nb, geo):
    """Remove the helper attributes (mx_k_*)."""
    n = nb.node('GeometryNodeRemoveAttribute', {'Geometry': geo, 'Name': 'mx_k_*'})
    nb.set(n, 'Pattern Mode', 'Wildcard')
    return n.outputs[0]


def _xform(nb, geo, loc=(0.0, 0.0, 0.0), rot=None):
    ins = {'Geometry': geo, 'Translation': loc}
    if rot is not None:
        ins['Rotation'] = nb.node('FunctionNodeEulerToRotation', {'Euler': rot}).outputs[0]
    return nb.node('GeometryNodeTransform', ins).outputs[0]


def _attrs(nb, geo, val, age, u, kick, glow, domain='POINT'):
    for nm, v in (('mx_val', val), ('mx_age', age), ('mx_u', u), ('mx_kick', kick), ('mx_glow', glow)):
        geo = nb.store(geo, nm, v, domain=domain)
    return geo


# ------------------------------------------------------------------------------------ MX WarpTunnel (TheMathewFlames)
def build_warp_tunnel():
    t = new_tree('MX WarpTunnel')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum the lines of dashes show, a band a line')
    g.inp('React To', 'MENU', key='React', description='The hits that blow the tunnel open and light its far end')
    g.panel('Tunnel')
    g.inp('Lines', 'INT', 96, 8, 512, description='Lines of dashes round the tunnel, a band each: lows at the bottom, '
          'highs at the top, mirrored left and right (TheMathewFlames: 110)')
    g.inp('Dashes', 'INT', 3, 1, 12, description='Dashes along each line (TheMathewFlames: 3)')
    g.inp('Radius', 'FLOAT', 3.0, 0.1, 100.0, subtype='DISTANCE')
    g.inp('Length', 'FLOAT', 40.0, 1.0, 1000.0, subtype='DISTANCE', description='From the near end to the glow at the '
          'far end')
    g.inp('Start', 'FLOAT', -1.5, -500.0, 500.0, subtype='DISTANCE', key='TunStart', description='Where the tunnel '
          'begins along Y (the tunnel camera sits at about -1)')      # (v29: its own key - it read the start frame)
    g.inp('Density', 'FLOAT', 0.62, 0.0, 1.0, subtype='FACTOR', description='The share of the lines carrying dashes '
          'when their band is loud (TheMathewFlames: 0.62)')
    g.inp('Quiet Share', 'FLOAT', 0.2, 0.0, 1.0, subtype='FACTOR', key='Quiet', description='How many of them stay '
          'when the band is quiet')
    g.inp('Drop Fill', 'FLOAT', 0.4, 0.0, 1.0, subtype='FACTOR', key='DropFill', description='The lines that fill in '
          'while the drop plays')
    g.inp('Dash Length', 'FLOAT', 0.7, 0.05, 1.0, subtype='FACTOR', key='DashLen', description='How long a dash is, '
          'as a share of its stretch of the line (a loud band stretches it)')
    g.inp('Width', 'FLOAT', 0.6, 0.02, 1.0, subtype='FACTOR', description='How wide a dash is, as a share of its line '
          '(a loud band fattens it)')
    g.inp('Curve', 'FLOAT', 1.3, 0.25, 6.0)
    g.panel('Motion')
    g.inp('Speed (dashes per beat)', 'FLOAT', 1.0, -8.0, 8.0, key='Speed', description='The rush toward you on every '
          'beat: a surge on the beat, then a hold')
    g.inp('Drift', 'FLOAT', 0.5, -8.0, 8.0, description='The steady flow under the surges, in dashes per second')
    g.inp('Kick Pulse', 'FLOAT', 0.08, 0.0, 2.0, key='Kick', description='How far a hit blows the tunnel open')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.0, -4.0, 4.0, key='Spin')
    g.inp('Hold (frames)', 'INT', 2, 1, 12, key='Hold', description='Every pose held this many frames, the dashes '
          'redrawn with it (TheMathewFlames animates on 2s; 1: smooth)')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.panel('Look')
    g.inp('Ink', 'FLOAT', 0.35, 0.0, 2.0, description='The ink outline round each dash, as a share of its width (0: '
          'none)')
    g.inp('Wall', 'FLOAT', 0.85, 0.0, 1.0, subtype='FACTOR', description='The tunnel wall behind the dashes, in the '
          'darkest band toward ink (0: no wall, the set shows through)')
    g.inp('Far Glow', 'FLOAT', 1.0, 0.0, 4.0, key='Far', description='The banded glow at the far end (0: none)')
    g.inp('Material', 'MATERIAL')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    f2 = _hold(nb, g, C)
    kick = C.chan_at_s(react, f2)
    drop = C.chan_at('ch_drop', f2)
    beat = C.chan_at('ch_beat', f2)
    bar = C.chan_at('ch_bar', f2)
    N, K, seed, L = g.socket('Lines'), g.socket('Dashes'), g.socket('Seed'), g.socket('Length')
    nb.next_col()
    nk = _imul(nb, N, K)
    idx = nb.index()
    ink = nb.math('FLOOR', nb.div(idx, nk))                    # 0 the dash, 1 its ink outline behind it
    rem = nb.math('FLOORED_MODULO', idx, nk)
    i = nb.math('FLOORED_MODULO', rem, N)
    j = nb.math('FLOOR', nb.div(rem, N))
    wn = nb.node('ShaderNodeTexWhiteNoise', props={'noise_dimensions': '2D'},
                 inputs={'Vector': nb.xyz(i, nb.madd(seed, 0.37, 3.0), 0.0)})
    rc = nb.node('FunctionNodeSeparateColor', {'Color': nb.out(wn, 'Color')})
    r1, r2, r3, r4 = rc.outputs['Red'], rc.outputs['Green'], rc.outputs['Blue'], nb.out(wn, 'Value')
    a01 = nb.div(nb.add(i, 0.5), nb.math('MAXIMUM', N, 1.0))
    band = _mirror_band(nb, g, a01)
    lvl = nb.math('POWER', nb.math('MAXIMUM', C.spec_at(src, f2, band), 0.0), g.socket('Curve'))
    lv1 = nb.math('MINIMUM', lvl, 1.0)
    nb.next_col()
    # his flow, fract(3t + r2 - time (1.4 r1 + 0.84)), on the song's clock: a surge on every beat over a steady drift,
    # each line its own speed; a dash that runs out past you comes back at the far end as a new one (its generation
    # re-rolls it)
    clk = nb.add(nb.mul(_stepped(nb, beat), g.socket('Speed')), nb.mul(nb.div(f2, g.socket('FPS')), g.socket('Drift')))
    s = nb.div(nb.add(nb.add(j, r2), nb.mul(clk, nb.madd(r1, 0.8, 0.6))), nb.math('MAXIMUM', K, 1.0))
    u = nb.math('FRACT', s)
    gen = nb.math('FLOOR', s)
    wg = nb.node('ShaderNodeTexWhiteNoise', props={'noise_dimensions': '4D'},
                 inputs={'Vector': nb.xyz(i, j, gen), 'W': nb.madd(seed, 0.13, 0.5)})
    gr = nb.node('FunctionNodeSeparateColor', {'Color': nb.out(wg, 'Color')})
    boil = nb.out(nb.node('ShaderNodeTexWhiteNoise', props={'noise_dimensions': '4D'},
                          inputs={'Vector': nb.xyz(i, j, f2), 'W': nb.madd(seed, 0.11, 7.0)}), 'Value')
    loud = nb.mixf(nb.math('MINIMUM', nb.mul(lvl, 1.25), 1.0), g.socket('Quiet'), 1.0)
    dens = nb.clamp(nb.madd(drop, g.socket('DropFill'), nb.mul(g.socket('Density'), loud)))
    show = _bool(nb, 'AND', nb.compare('LESS_THAN', nb.out(wg, 'Value'), dens),
                 _bool(nb, 'OR', nb.compare('LESS_THAN', ink, 0.5), nb.compare('GREATER_THAN', g.socket('Ink'), 0.0)))
    nb.next_col()
    seg = nb.div(L, nb.math('MAXIMUM', K, 1.0))
    ln = nb.mul(nb.mul(nb.mul(seg, g.socket('DashLen')), nb.madd(r3, 0.65, 0.35)),
                nb.mul(nb.madd(lv1, 0.5, 0.55), nb.madd(gr.outputs['Red'], 0.4, 0.8)))
    y_far = nb.add(g.socket('TunStart'), L)
    y_head = nb.sub(y_far, nb.mul(u, nb.add(L, seg)))                   # far end -> past the camera
    depth = nb.clamp(nb.div(nb.sub(y_head, g.socket('TunStart')), L))    # 0 at the near end .. 1 at the far end
    Rt = nb.mul(g.socket('Radius'), nb.madd(kick, g.socket('Kick'), 1.0))
    hw = nb.mul(nb.mul(nb.div(math.pi, nb.math('MAXIMUM', N, 1.0)), g.socket('Width')), nb.madd(r4, 0.75, 0.25))
    hw = nb.mul(nb.mul(hw, nb.madd(lv1, 0.7, 0.5)), nb.madd(boil, 0.3, 0.85))
    hw = nb.mul(hw, nb.map_range(depth, 0.5, 1.0, 1.0, 0.3))           # (his: the far half thinner)
    th0 = nb.add(nb.mul(a01, 2 * math.pi), nb.mul(nb.mul(g.socket('Spin'), bar), 2 * math.pi))
    # the ink: wider, longer at both ends, a little further out (behind the dash, seen from inside)
    inkf = nb.mul(g.socket('Ink'), ink)
    ext = nb.mul(nb.mul(inkf, hw), Rt)
    pts = nb.node('GeometryNodePoints', {'Count': _imul(nb, nk, 2), 'Radius': 0.01})
    geo = _attrs(nb, pts.outputs[0], nb.madd(lv1, 0.9, nb.mul(kick, 0.35)), nb.mul(depth, 0.85), a01, kick,
                 nb.sub(1.0, ink))
    for nm, v in (('mx_k_th', th0), ('mx_k_hw', nb.mul(hw, nb.add(1.0, inkf))), ('mx_k_len', nb.madd(ext, 2.0, ln)),
                  ('mx_k_y', nb.add(nb.add(y_head, ln), ext)), ('mx_k_r', nb.mul(Rt, nb.madd(ink, 0.006, 1.0)))):
        geo = nb.store(geo, nm, v)
    nb.next_col()
    real = _streaks(nb, geo, show)
    a = nb.named('mx_k_a')
    th = nb.add(nb.named('mx_k_th'), nb.mul(nb.mul(nb.named('mx_k_w'), nb.named('mx_k_hw')), _profile(nb, a)))
    r = nb.named('mx_k_r')
    pos = nb.xyz(nb.mul(r, nb.math('SINE', th)), nb.sub(nb.named('mx_k_y'), nb.mul(a, nb.named('mx_k_len'))),
                 nb.mul(nb.mul(r, nb.math('COSINE', th)), -1.0))
    dashes = nb.node('GeometryNodeSetPosition', {'Geometry': real, 'Position': pos}).outputs[0]
    nb.next_col()
    # the wall: a plain tube just behind the ink, in the darkest band mixed toward ink
    wall = nb.node('GeometryNodeMeshCylinder', {'Vertices': N, 'Side Segments': 1, 'Radius': nb.mul(Rt, 1.012),
                                                'Depth': L}, props={'fill_type': 'NONE'}).outputs['Mesh']
    wall = _xform(nb, wall, nb.xyz(0.0, nb.madd(L, 0.5, g.socket('TunStart')), 0.0), (math.pi / 2, 0.0, 0.0))
    wall = _attrs(nb, wall, 0.0, 0.0, 0.0, kick, g.socket('Wall'))
    wall = nb.switch('GEOMETRY', nb.compare('GREATER_THAN', g.socket('Wall'), 0.0), None, wall)
    # the far end: a disc in bands from a hot centre out to the wall, its core swelling on the hit
    rd = nb.mul(Rt, 1.06)
    disc = nb.node('GeometryNodeMeshCircle', {'Vertices': 64, 'Radius': rd}, props={'fill_type': 'TRIANGLE_FAN'})
    rr = nb.clamp(nb.div(nb.vmath('LENGTH', nb.position()), rd))
    rim = nb.switch('FLOAT', nb.compare('GREATER_THAN', g.socket('Wall'), 0.0), 1.0, g.socket('Wall'))
    dv = nb.mul(nb.mul(nb.sub(1.0, rr), g.socket('Far')), nb.madd(kick, 0.6, 0.85))
    dg = _attrs(nb, disc.outputs['Mesh'], dv, 0.0, 0.0, kick, nb.mixf(nb.sub(1.0, rr), rim, 1.0))
    dg = _xform(nb, dg, nb.xyz(0.0, nb.sub(y_far, 0.02), 0.0), (math.pi / 2, 0.0, 0.0))
    dg = nb.switch('GEOMETRY', nb.compare('GREATER_THAN', g.socket('Far'), 0.0), None, dg)
    nb.next_col()
    out = nb.node('GeometryNodeSetMaterial', {'Geometry': _drop_k(nb, _join(nb, dashes, wall, dg)),
                                              'Material': g.socket('Material')}).outputs[0]
    nb.link(out, g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = VERSIONS['MX WarpTunnel']
    return t


# ------------------------------------------------------------------------------------ MX SpeedLines (TheMathewFlames)
# the three layers of his V2 (back, middle, front): speed, thickness, density, depth, light (base, by level, by hit),
# brightness toward ink and age
_LAYERS = {'speed': (0.6, 1.0, 1.35), 'thick': (0.6, 1.0, 1.25), 'dens': (1.1, 1.0, 0.35), 'y': (1.0, 0.0, -1.0),
           'v0': (0.0, 0.15, 0.62), 'v1': (0.25, 0.55, 0.25), 'vk': (0.0, 0.2, 0.2), 'glow': (0.55, 1.0, 1.0),
           'age': (0.6, 0.15, 0.0)}


def build_speed_lines():
    t = new_tree('MX SpeedLines')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum the rows show, a band a row')
    g.inp('React To', 'MENU', key='React', description='The hits that throw a burst of streaks')
    g.panel('Rows')
    g.inp('Rows', 'INT', 16, 2, 128, description='Rows in the coloured middle layer (the dark back has 1.6 times as '
          'many, the bright front 0.7 times)')
    g.inp('Mirror', 'BOOL', True, description='Lows in the middle rows, highs at the top and the bottom')
    g.inp('Streaks', 'INT', 4, 1, 32, description='Streaks that can be in a row at once')
    g.inp('Width', 'FLOAT', 16.0, 0.1, 500.0, subtype='DISTANCE')
    g.inp('Height', 'FLOAT', 7.0, 0.1, 500.0, subtype='DISTANCE')
    g.inp('Density', 'FLOAT', 0.6, 0.0, 1.0, subtype='FACTOR', description='The share of the streaks that show when '
          'their band is loud (TheMathewFlames: 0.72)')
    g.inp('Quiet Share', 'FLOAT', 0.15, 0.0, 1.0, subtype='FACTOR', key='Quiet', description='How many of them stay '
          'when the band is quiet')
    g.inp('Kick Burst', 'FLOAT', 0.35, 0.0, 2.0, key='Burst', description='The streaks a hit throws in')
    g.inp('Drop Fill', 'FLOAT', 0.25, 0.0, 1.0, subtype='FACTOR', key='DropFill', description='The streaks that fill '
          'in while the drop plays')
    g.inp('Length', 'FLOAT', 0.3, 0.01, 2.0, description='How long a streak is, as a share of the width (a loud band '
          'stretches it; TheMathewFlames: 0.42 of a period)')
    g.inp('Thickness', 'FLOAT', 0.32, 0.01, 2.0, description='How thick a streak is, as a share of its row')
    g.inp('Curve', 'FLOAT', 1.3, 0.25, 6.0)
    g.panel('Layers')
    g.inp('Layers', 'INT', 3, 1, 3, description='1: the coloured middle only; 2: the dense dark back too; 3: the '
          'sparse bright front too (TheMathewFlames\' V2)')
    g.inp('Layer Gap', 'FLOAT', 1.2, 0.0, 50.0, subtype='DISTANCE', key='Gap', description='How far apart the layers '
          'stand (they part a little as the camera moves)')
    g.inp('Backdrop', 'FLOAT', 0.3, 0.0, 1.0, subtype='FACTOR', description='A flat card behind them in the darkest '
          'band toward ink (0: none, the set shows through)')
    g.panel('Motion')
    g.inp('Speed', 'FLOAT', 0.2, 0.0, 20.0, description='The slow sweep under the music, in passes across the frame a '
          'second (the motion that isn\'t the music)')
    g.inp('Drop Rush', 'FLOAT', 0.35, 0.0, 20.0, key='Rush', description='The extra sweep while the drop plays, in '
          'passes a second')
    g.inp('Beat Surge', 'FLOAT', 0.2, 0.0, 20.0, key='Surge', description='The surge on every beat, in passes (a rush '
          'on the beat, then a hold), as strong as the song is loud')
    g.inp('Kick Throw', 'FLOAT', 0.09, 0.0, 10.0, key='Throw', description='The lurch on every kick, in passes: it '
          'lands on the pose of the kick')
    g.inp('Leftward', 'BOOL', False, description='Sweep right to left instead')
    g.inp('Hold (frames)', 'INT', 2, 1, 12, key='Hold', description='Every pose held this many frames, the streaks '
          'redrawn with it (TheMathewFlames animates on 2s; 1: smooth)')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.panel('Look')
    g.inp('Ink', 'FLOAT', 0.0, 0.0, 2.0, description='An ink outline round each streak, as a share of its thickness '
          '(0: none)')
    g.inp('Material', 'MATERIAL')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    f2 = _hold(nb, g, C)
    # a pose shows the hits of its first frame too (on 2s a hit there would otherwise show at under half its size)
    kick = nb.math('MAXIMUM', C.chan_at_s(react, f2), C.chan_at_s(react, nb.sub(nb.add(f2, 1.0), nb.math(
        'MAXIMUM', g.socket('Hold'), 1.0))))
    drop = C.chan_at('ch_drop', f2)
    # the travel, forward only and on the song's clocks: a slow drift, the drop's rush and the beat's eased step (each
    # step as strong as the song is loud) added up frame by frame, and a lurch on every kick - the kicks' running
    # total, read a frame on (it starts the frame after a hit), so the lurch lands on the pose of the kick
    fps = g.socket('FPS')
    b0 = nb.named('ch_beat')                                          # (read on the channels' mesh: frame i)
    b1 = nb.sample_index(C.chan, nb.named('ch_beat'), nb.add(nb.index(), 1.0))
    loud = nb.map_range(nb.named('ch_mix'), 0.45, 0.85, 0.0, 1.0, interp='SMOOTHSTEP')
    rate = nb.add(nb.div(nb.madd(nb.named('ch_drop'), g.socket('Rush'), g.socket('Speed')), fps),
                  nb.mul(nb.mul(nb.sub(_stepped(nb, b1), _stepped(nb, b0)), g.socket('Surge')), loud))
    clk = nb.madd(C.chan_at('ch_kick_acc', nb.add(f2, 1.0)), g.socket('Throw'), _sum_to(nb, C, rate, f2))
    R, S, W, H, seed = g.socket('Rows'), g.socket('Streaks'), g.socket('Width'), g.socket('Height'), g.socket('Seed')
    nb.next_col()
    Rb = nb.math('ROUND', nb.mul(R, 1.6))
    Rf = nb.math('MAXIMUM', nb.math('ROUND', nb.mul(R, 0.7)), 1.0)
    n = _imul(nb, nb.float_to_int(nb.add(nb.add(Rb, R), Rf)), S)
    idx = nb.index()
    ink = nb.math('FLOOR', nb.div(idx, n))
    rem = nb.math('FLOORED_MODULO', idx, n)
    ra = nb.math('FLOOR', nb.div(rem, S))
    k = nb.math('FLOORED_MODULO', rem, S)
    layer = nb.add(nb.compare('GREATER_EQUAL', ra, Rb), nb.compare('GREATER_EQUAL', ra, nb.add(Rb, R)))
    li = nb.float_to_int(layer)

    def per(key):
        return nb.index_switch(li, list(_LAYERS[key]), data_type='FLOAT')
    rl = nb.sub(ra, nb.index_switch(li, [0.0, Rb, nb.add(Rb, R)], data_type='FLOAT'))
    Rl = nb.index_switch(li, [Rb, R, Rf], data_type='FLOAT')
    lay_n = g.socket('Layers')
    on = _bool(nb, 'OR', nb.compare('EQUAL', layer, 1.0),
               _bool(nb, 'OR', _bool(nb, 'AND', nb.compare('EQUAL', layer, 0.0),
                                     nb.compare('GREATER_EQUAL', lay_n, 1.5)),
                     _bool(nb, 'AND', nb.compare('EQUAL', layer, 2.0), nb.compare('GREATER_EQUAL', lay_n, 2.5))))
    wn = nb.node('ShaderNodeTexWhiteNoise', props={'noise_dimensions': '2D'},
                 inputs={'Vector': nb.xyz(rl, nb.add(nb.mul(layer, 7.13), nb.madd(seed, 0.37, 1.0)), 0.0)})
    rc = nb.node('FunctionNodeSeparateColor', {'Color': nb.out(wn, 'Color')})
    r1, r2, r3 = rc.outputs['Red'], rc.outputs['Green'], rc.outputs['Blue']
    v01 = nb.div(nb.add(rl, 0.5), nb.math('MAXIMUM', Rl, 1.0))
    mid = nb.math('ABSOLUTE', nb.sub(nb.mul(v01, 2.0), 1.0))            # 0 in the middle rows .. 1 at the edges
    bpos = nb.switch('FLOAT', g.socket('Mirror'), v01, mid)
    band = nb.mul(bpos, nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.85))
    lvl = nb.math('POWER', nb.math('MAXIMUM', C.spec_at(src, f2, band), 0.0), g.socket('Curve'))
    lv1 = nb.math('MINIMUM', lvl, 1.0)
    nb.next_col()
    # his row: s = U + t (0.9 r1 + 0.55) speed + 9 r2 on 2s; here on the travel clock above, each streak re-rolled
    # every time it comes round (its generation)
    jit = _rand(nb, 0.0, 0.5, nb.float_to_int(nb.add(nb.mul(ra, 37.0), k)), nb.add(seed, 5.0))
    s = nb.add(nb.add(nb.div(nb.add(k, jit), nb.math('MAXIMUM', S, 1.0)), r2),
               nb.mul(clk, nb.mul(nb.madd(r1, 0.9, 0.55), per('speed'))))
    u = nb.math('FRACT', s)
    gen = nb.math('FLOOR', s)
    wg = nb.node('ShaderNodeTexWhiteNoise', props={'noise_dimensions': '4D'},
                 inputs={'Vector': nb.xyz(ra, k, gen), 'W': nb.madd(seed, 0.13, 2.5)})
    gr = nb.node('FunctionNodeSeparateColor', {'Color': nb.out(wg, 'Color')})
    boil = nb.out(nb.node('ShaderNodeTexWhiteNoise', props={'noise_dimensions': '4D'},
                          inputs={'Vector': nb.xyz(ra, k, f2), 'W': nb.madd(seed, 0.11, 9.0)}), 'Value')
    loud = nb.mixf(nb.math('MINIMUM', nb.mul(lvl, 1.3), 1.0), g.socket('Quiet'), 1.0)
    dens = nb.madd(nb.mul(g.socket('Density'), per('dens')), loud,
                   nb.add(nb.mul(kick, g.socket('Burst')), nb.mul(drop, g.socket('DropFill'))))
    show = _bool(nb, 'AND', _bool(nb, 'AND', nb.compare('LESS_THAN', nb.out(wg, 'Value'), nb.clamp(dens)), on),
                 _bool(nb, 'OR', nb.compare('LESS_THAN', ink, 0.5), nb.compare('GREATER_THAN', g.socket('Ink'), 0.0)))
    nb.next_col()
    ln = nb.mul(nb.mul(nb.mul(W, g.socket('Length')), nb.madd(r3, 0.8, 0.45)),
                nb.mul(nb.madd(lv1, 0.6, 0.55), nb.madd(gr.outputs['Red'], 0.4, 0.8)))
    track = nb.add(W, nb.mul(nb.mul(W, g.socket('Length')), 2.4))       # long enough for the longest to leave
    x_head = nb.madd(u, track, nb.mul(W, -0.5))
    th = nb.mul(nb.mul(nb.div(H, nb.math('MAXIMUM', Rl, 1.0)), nb.mul(g.socket('Thickness'), 0.5)),
                nb.mul(nb.madd(r1, 0.6, 0.6), per('thick')))
    th = nb.mul(th, nb.madd(boil, 0.3, 0.85))
    inkf = nb.mul(g.socket('Ink'), ink)
    ext = nb.mul(inkf, th)
    pts = nb.node('GeometryNodePoints', {'Count': _imul(nb, n, 2), 'Radius': 0.01})
    val = nb.add(nb.madd(per('v1'), nb.math('MINIMUM', lvl, 1.2), per('v0')), nb.mul(per('vk'), kick))
    geo = _attrs(nb, pts.outputs[0], val, per('age'), v01, kick, nb.mul(per('glow'), nb.sub(1.0, ink)))
    for nm, v in (('mx_k_x', nb.sub(nb.sub(x_head, ln), ext)), ('mx_k_len', nb.madd(ext, 2.0, ln)),
                  ('mx_k_th', nb.mul(th, nb.add(1.0, inkf))), ('mx_k_z', nb.mul(nb.sub(v01, 0.5), H)),
                  ('mx_k_y', nb.madd(per('y'), g.socket('Gap'), nb.mul(ink, 0.03)))):
        geo = nb.store(geo, nm, v)
    nb.next_col()
    real = _streaks(nb, geo, show)
    a = nb.named('mx_k_a')
    x = nb.madd(a, nb.named('mx_k_len'), nb.named('mx_k_x'))
    x = nb.mul(x, nb.switch('FLOAT', g.socket('Leftward'), 1.0, -1.0))
    z = nb.add(nb.named('mx_k_z'), nb.mul(nb.mul(nb.named('mx_k_w'), nb.named('mx_k_th')), _profile(nb, a)))
    lines = nb.node('GeometryNodeSetPosition', {'Geometry': real, 'Position': nb.xyz(x, nb.named('mx_k_y'), z)})
    # the backdrop: a flat card behind the back layer
    card = nb.node('GeometryNodeMeshGrid', {'Size X': nb.mul(W, 1.3), 'Size Y': nb.mul(H, 1.3), 'Vertices X': 2,
                                            'Vertices Y': 2}).outputs['Mesh']
    card = _xform(nb, card, nb.xyz(0.0, nb.madd(g.socket('Gap'), 2.0, 0.4), 0.0), (math.pi / 2, 0.0, 0.0))
    card = _attrs(nb, card, 0.0, 0.6, 0.0, kick, g.socket('Backdrop'))
    card = nb.switch('GEOMETRY', nb.compare('GREATER_THAN', g.socket('Backdrop'), 0.0), None, card)
    nb.next_col()
    out = nb.node('GeometryNodeSetMaterial', {'Geometry': _drop_k(nb, _join(nb, lines.outputs[0], card)),
                                              'Material': g.socket('Material')}).outputs[0]
    nb.link(out, g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = VERSIONS['MX SpeedLines']
    return t


# ------------------------------------------------------------------------------------ MX KaleidoCube (Max Hay)
def _corner_on():
    """The turn that points a cube's corner at the camera (-Y) with one corner of its hexagon straight up (his
    _build_kaleido_cube: the body diagonal onto the view axis, then the roll that sets a silhouette corner on top)."""
    from mathutils import Quaternion, Vector
    q = Vector((1.0, 1.0, 1.0)).normalized().rotation_difference(Vector((0.0, -1.0, 0.0)))
    best, roll = None, 0.0
    corners = ((1, 1, -1), (1, -1, 1), (-1, 1, 1), (1, -1, -1), (-1, 1, -1), (-1, -1, 1))
    for k in range(720):
        r = math.radians(k * 0.5)
        qq = Quaternion((0.0, 1.0, 0.0), r) @ q
        top = max((qq @ Vector(v) for v in corners), key=lambda p: p.z)
        if best is None or abs(top.x) < best - 1e-9:
            best, roll = abs(top.x), r
    return tuple((Quaternion((0.0, 1.0, 0.0), roll) @ q).to_euler('XYZ'))


# the six faces of a cube as turns of its +Z face
_FACES = ((0.0, 0.0, 0.0), (math.pi, 0.0, 0.0), (0.0, math.pi / 2, 0.0), (0.0, -math.pi / 2, 0.0),
          (-math.pi / 2, 0.0, 0.0), (math.pi / 2, 0.0, 0.0))


def build_kaleido_cube():
    t = new_tree('MX KaleidoCube')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Wave Source', 'MENU', key='WSource', description='The waveform drawn round each face')
    g.inp('React To', 'MENU', key='React', description='The hits that open the pattern up and push the cube out')
    g.panel('Cube')
    g.inp('Size', 'FLOAT', 2.3, 0.01, 100.0, subtype='DISTANCE', description='The outer layer\'s edge (Max Hay: 2.3)')
    g.inp('Layers', 'INT', 2, 1, 4, description='Pattern layers, each 0.24 of the size smaller, showing another part '
          'of the pattern (Max Hay: 2)')
    g.inp('Core', 'FLOAT', 0.38, 0.0, 1.0, subtype='FACTOR', description='The metallic core\'s size, as a share of the '
          'size (0: none)')
    g.inp('Glass Shell', 'BOOL', False, key='Shell', description='A glass shell over it all (Max Hay: 1.07 of the '
          'size): the camera sees the glass, the light passes through')
    g.inp('Shell Size', 'FLOAT', 1.07, 1.0, 2.0, key='ShellSize')
    g.inp('Corner On', 'BOOL', True, key='Corner', description='Turned so a corner faces you and its outline is a '
          'hexagon (Max Hay\'s)')
    g.inp('Edges', 'FLOAT', 0.25, 0.0, 4.0, description='How bright the outer cube\'s edges glow, so the hexagon '
          'keeps its outline when the pattern is cut thin (0: none)')
    g.panel('Pattern')
    g.inp('Cutoff', 'FLOAT', 0.6, 0.0, 1.0, subtype='FACTOR', description='How much of the pattern is cut away when '
          'it is quiet (Max Hay: 0.45 on a still; higher leaves the hits room to open it up)')
    g.inp('Kick Cutoff', 'FLOAT', 0.15, 0.0, 1.0, key='KickCut', description='How much more of it a hit shows')
    g.inp('Distortion', 'FLOAT', 1.6, 0.0, 20.0, description='How twisted the pattern is (Max Hay: 2)')
    g.inp('Bass Distortion', 'FLOAT', 1.0, 0.0, 20.0, key='BassDist', description='How much more the bass twists it')
    g.inp('Flow', 'FLOAT', 0.04, -2.0, 2.0, description='How fast the pattern drifts across the faces')
    g.inp('Kick Flow', 'FLOAT', 0.06, -2.0, 2.0, key='KickFlow', description='How far every hit pushes it on')
    g.panel('Waveform')
    g.inp('Rings', 'INT', 1, 0, 3, description='Waveform rings drawn round each face, folded eight ways like the '
          'pattern (0: none)')
    g.inp('Ring Size', 'FLOAT', 0.36, 0.05, 0.7, subtype='FACTOR', key='RingR', description='Their size, as a share of '
          'a face')
    g.inp('Amplitude', 'FLOAT', 0.14, 0.0, 1.0, description='How far the waveform moves them, as a share of a face')
    g.inp('Window (ms)', 'FLOAT', 16.0, 1.0, 2000.0, key='Window', description='How much of the waveform runs round '
          'an eighth of a ring')
    g.inp('Points', 'INT', 192, 16, 2048, description='Points round each ring')
    g.inp('Thickness', 'FLOAT', 0.016, 0.0, 0.2, subtype='DISTANCE')
    g.inp('Tube Sides', 'INT', 4, 3, 16, key='Sides')
    g.panel('Motion')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.0625, -4.0, 4.0, key='Spin', description='The hexagon turning, eased on '
          'each bar (a whole turn every 16 bars)')
    g.inp('Counter Spin', 'BOOL', True, key='Counter', description='Every other layer turning the other way')
    g.inp('Kick Pulse', 'FLOAT', 0.03, 0.0, 1.0, key='Kick')
    g.panel('Look')
    g.inp('Material', 'MATERIAL')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    wsrc = nb.menu_switch(g.socket('WSource'), WAVE_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    kick = C.chan_at_s(react, C.frame)
    bass = C.chan_at('ch_bass', C.frame)
    mix = C.chan_at('ch_mix', C.frame)
    bar = C.chan_at('ch_bar', C.frame)
    kacc = C.chan_at('ch_kick_acc', C.frame)
    Lc = g.socket('Layers')
    size = nb.mul(g.socket('Size'), nb.madd(kick, g.socket('Kick'), 1.0))
    spin = nb.mul(nb.mul(_stepped(nb, bar, 2.0), g.socket('Spin')), 2 * math.pi)
    corner = nb.node('FunctionNodeEulerToRotation', {'Euler': _corner_on()}).outputs[0]
    plain = nb.node('FunctionNodeEulerToRotation', {'Euler': (0.0, 0.0, 0.0)}).outputs[0]
    vo = nb.switch('ROTATION', g.socket('Corner'), plain, corner)

    def turned(sign):
        by = nb.node('FunctionNodeAxisAngleToRotation', {'Axis': (0.0, 1.0, 0.0), 'Angle': nb.mul(spin, sign)})
        rr = nb.node('FunctionNodeRotateRotation', {'Rotation': vo, 'Rotate By': by.outputs[0]},
                     props={'rotation_space': 'GLOBAL'})
        return rr.outputs[0]
    nb.next_col()
    # the cubes: the pattern layers, the core and the shell, one point each
    p = nb.index()
    is_core = nb.compare('EQUAL', p, Lc)
    is_shell = nb.compare('GREATER_THAN', p, Lc)
    role = nb.add(is_core, nb.mul(is_shell, 2.0))
    share = nb.switch('FLOAT', is_shell, nb.switch('FLOAT', is_core, nb.madd(p, -0.24, 1.0), g.socket('Core')),
                      g.socket('ShellSize'))
    alt = nb.switch('FLOAT', g.socket('Counter'), 1.0, nb.sub(1.0, nb.mul(nb.math('FLOORED_MODULO', p, 2.0), 2.0)))
    sign = nb.switch('FLOAT', is_shell, nb.switch('FLOAT', is_core, alt, -0.5), 1.0)
    keep = _bool(nb, 'AND', _bool(nb, 'NOT', _bool(nb, 'AND', is_core, nb.compare('LESS_EQUAL', g.socket('Core'),
                                                                                  0.0))),
                 _bool(nb, 'NOT', _bool(nb, 'AND', is_shell, _bool(nb, 'NOT', g.socket('Shell')))))
    pts = nb.node('GeometryNodePoints', {'Count': _imul(nb, Lc, 2, 'ADD'), 'Radius': 0.01})
    geo = nb.store(nb.store(pts.outputs[0], 'mx_role', role), 'mx_layer', nb.switch('FLOAT', is_core, p, 4.0))
    geo = nb.store(geo, 'mx_glow', nb.switch('FLOAT', is_shell, 1.0, 0.0))
    cube = nb.node('GeometryNodeMeshCube', {'Size': (1.0, 1.0, 1.0), 'Vertices X': 2, 'Vertices Y': 2,
                                            'Vertices Z': 2})
    # every face its own 0..1 square (his per-face UVs: the fold centres on each face; the cube's own UVs are a cross)
    cx, cy, cz = nb.sep(nb.position())
    nx, _ny, nz = nb.sep(nb.node('GeometryNodeInputNormal').outputs[0])
    fu = nb.switch('FLOAT', nb.compare('GREATER_THAN', nb.math('ABSOLUTE', nx), 0.5), cx, cy)
    fv = nb.switch('FLOAT', nb.compare('GREATER_THAN', nb.math('ABSOLUTE', nz), 0.5), cz, cy)
    cg = nb.store(cube.outputs['Mesh'], 'mx_uv', nb.xyz(nb.add(fu, 0.5), nb.add(fv, 0.5), 0.0), data_type='FLOAT2',
                  domain='CORNER')
    sz = nb.mul(size, share)
    iop = nb.node('GeometryNodeInstanceOnPoints', {'Points': geo, 'Selection': keep, 'Instance': cg,
                                                   'Rotation': turned(sign), 'Scale': nb.xyz(sz, sz, sz)})
    cubes = nb.node('GeometryNodeRealizeInstances', {'Geometry': iop.outputs[0]}).outputs[0]
    nb.next_col()
    # the waveform round each face of the outer layer, folded eight ways: an eighth of the ring runs the window, the
    # next eighth runs it back (every other ring the other way round)
    P, Rn = g.socket('Points'), g.socket('Rings')
    q = nb.math('FLOORED_MODULO', nb.index(), P)
    m = nb.math('FLOOR', nb.div(nb.index(), P))
    th = nb.mul(nb.div(q, nb.math('MAXIMUM', P, 1.0)), 2 * math.pi)
    ph = nb.math('FLOORED_MODULO', th, math.pi / 2)
    s01 = nb.div(nb.math('MINIMUM', ph, nb.sub(math.pi / 2, ph)), math.pi / 4)
    s01 = nb.switch('FLOAT', nb.compare('EQUAL', nb.math('FLOORED_MODULO', m, 2.0), 1.0), s01, nb.sub(1.0, s01))
    tw = nb.sub(nb.div(C.frame, g.socket('FPS')), nb.mul(nb.div(g.socket('Window'), 1000.0), nb.sub(1.0, s01)))
    wv = C.wave_at(wsrc, tw)
    rad = nb.mul(nb.madd(wv, g.socket('Amplitude'), nb.mul(g.socket('RingR'), nb.madd(m, -0.28, 1.0))), size)
    thk = g.socket('Thickness')
    rp = nb.node('GeometryNodePoints', {'Count': _imul(nb, P, nb.math('MAXIMUM', Rn, 1.0)), 'Radius': 0.01,
                                        'Position': nb.xyz(nb.mul(rad, nb.math('COSINE', th)),
                                                           nb.mul(rad, nb.math('SINE', th)),
                                                           nb.madd(size, 0.5, nb.mul(thk, 1.5)))})
    rg = _attrs(nb, rp.outputs[0], nb.madd(nb.math('ABSOLUTE', wv), 1.5, nb.madd(kick, 0.3, 0.3)), 0.0,
                nb.div(q, nb.math('MAXIMUM', P, 1.0)), kick, 1.0)
    rg = nb.store(nb.store(rg, 'mx_role', 3.0), 'mx_th', thk)
    curves = nb.node('GeometryNodePointsToCurves', {'Points': rg, 'Curve Group ID': nb.float_to_int(m),
                                                     'Weight': q}).outputs[0]
    curves = nb.node('GeometryNodeSetSplineCyclic', {'Curve': curves, 'Cyclic': True}).outputs[0]
    fp = nb.node('GeometryNodePoints', {'Count': 6, 'Radius': 0.01})
    frot = nb.node('FunctionNodeEulerToRotation',
                   {'Euler': nb.index_switch(nb.index(), [nb.xyz(*e) for e in _FACES], data_type='VECTOR')})
    six = nb.node('GeometryNodeInstanceOnPoints', {'Points': fp.outputs[0], 'Instance': curves,
                                                   'Rotation': frot.outputs[0]})
    rings = nb.node('GeometryNodeRealizeInstances', {'Geometry': six.outputs[0]}).outputs[0]
    rings = nb.node('GeometryNodeTransform', {'Geometry': rings, 'Rotation': turned(1.0)}).outputs[0]
    rings = nb.switch('GEOMETRY', nb.compare('GREATER_THAN', Rn, 0.5), None, rings)
    # the outer cube's edges, faint: the hexagon's outline
    edges = nb.node('GeometryNodeMeshToCurve', {'Mesh': nb.node('GeometryNodeMeshCube').outputs['Mesh']}).outputs[0]
    edges = _attrs(nb, edges, nb.madd(kick, 0.5, 0.5), 0.0, 0.0, kick, g.socket('Edges'))
    edges = nb.store(nb.store(edges, 'mx_role', 3.0), 'mx_th', nb.mul(thk, 0.7))
    edges = nb.node('GeometryNodeTransform', {'Geometry': edges, 'Rotation': turned(1.0),
                                              'Scale': nb.xyz(size, size, size)}).outputs[0]
    edges = nb.switch('GEOMETRY', nb.compare('GREATER_THAN', g.socket('Edges'), 0.0), None, edges)
    lines = _tubes(nb, g, _join(nb, rings, edges))
    nb.next_col()
    # what the surface reads: the cut (a hit shows more), the distortion (the bass twists it), the drift (time and
    # hits: an integrated clock, it never runs back), the light
    geo = _join(nb, cubes, lines)
    clk = nb.add(nb.mul(nb.div(C.frame, g.socket('FPS')), g.socket('Flow')), nb.mul(kacc, g.socket('KickFlow')))
    geo = nb.store(geo, 'mx_cut', nb.clamp(nb.sub(g.socket('Cutoff'), nb.mul(kick, g.socket('KickCut'))), 0.0, 0.95))
    geo = nb.store(geo, 'mx_dist', nb.madd(bass, g.socket('BassDist'), g.socket('Distortion')))
    geo = nb.store(geo, 'mx_off', nb.xyz(nb.mul(clk, 0.37), nb.mul(clk, 0.23), 0.0), data_type='FLOAT_VECTOR')
    lit = nb.add(nb.mul(nb.math('MINIMUM', mix, 1.2), 0.8), nb.mul(kick, 0.4))
    for nm, v in (('mx_val', nb.switch('FLOAT', nb.compare('GREATER_THAN', nb.named('mx_role'), 2.5), lit,
                                       nb.named('mx_val'))),
                  ('mx_age', 0.0), ('mx_kick', kick)):
        geo = nb.store(geo, nm, v)
    out = nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket('Material')}).outputs[0]
    nb.link(out, g.out_socket('Geometry'))
    _menu_default(g, 'WSource', 'Mix')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = V27C_VERSION
    return t


# ------------------------------------------------------------------------------------ MX RingWells (Max Hay)
def build_ring_wells():
    t = new_tree('MX RingWells')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum the wells show: the lows round the centre, the '
          'highs further out')
    g.inp('React To', 'MENU', key='React', description='The hits that swell the ring and send a ripple of light out '
          'across the floor')
    g.panel('Floor')
    g.inp('Size X', 'FLOAT', 18.0, 0.1, 500.0, subtype='DISTANCE', key='SX')
    g.inp('Size Y', 'FLOAT', 26.0, 0.1, 500.0, subtype='DISTANCE', key='SY')
    g.inp('Tiles X', 'INT', 21, 1, 200, key='TX')
    g.inp('Tiles Y', 'INT', 30, 1, 200, key='TY', description='(Max Hay: 23 x 39 tiles on 20 x 34 m)')
    g.inp('Gap', 'FLOAT', 0.92, 0.1, 0.98, subtype='FACTOR', description='How much of its cell a tile fills (Max Hay: '
          '0.92)')
    g.inp('Slab', 'FLOAT', 0.25, 0.0, 5.0, subtype='DISTANCE', description='How thick the tiles are: their tops sit at '
          'the visualizer\'s height, their feet this far below')
    g.inp('Height Random', 'FLOAT', 0.04, 0.0, 1.0, subtype='DISTANCE', key='HRand', description='Some tiles sit a '
          'little lower (Max Hay: 0.04)')
    g.inp('Steps', 'INT', 3, 1, 8, description='Steps down into each well (Max Hay: 3)')
    g.inp('Step Inset', 'FLOAT', 0.8, 0.1, 1.0, subtype='FACTOR', key='Inset', description='Each step this much '
          'narrower (Max Hay: 0.8)')
    g.inp('Step Depth', 'FLOAT', 0.06, 0.0, 2.0, subtype='DISTANCE', key='Depth', description='How deep each step goes '
          'when its band is quiet (Max Hay: 0.06)')
    g.inp('Band Depth', 'FLOAT', 0.1, 0.0, 2.0, subtype='DISTANCE', key='BandDepth', description='How much deeper each '
          'step sinks when its band is loud')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.panel('Spectrum')
    g.inp('Reach', 'FLOAT', 11.0, 0.5, 500.0, subtype='DISTANCE', description='How far out the bands spread: the lows '
          'at the centre, the highs this far out')
    g.inp('Ripple (frames per m)', 'FLOAT', 0.8, 0.0, 30.0, key='Ripple', description='How much later the music '
          'reaches the wells further out')
    g.inp('Kick Wave', 'FLOAT', 0.6, 0.0, 4.0, key='Wave', description='A ring of light running out across the floor '
          'on every hit')
    g.inp('Walls', 'FLOAT', 0.6, 0.0, 1.0, subtype='FACTOR', description='How much of the glow the steps\' walls catch '
          '(the deepest most): from a low camera the far walls are what shows')
    g.inp('Curve', 'FLOAT', 2.0, 0.25, 6.0, description='Shapes the levels: higher, only the loudest wells light up')
    g.panel('Ring')
    g.inp('Ring Radius', 'FLOAT', 0.95, 0.0, 50.0, subtype='DISTANCE', key='RingR', description='The glowing ring at '
          'the centre (Max Hay: 0.95; 0: none)')
    g.inp('Ring Height', 'FLOAT', 1.7, -50.0, 100.0, subtype='DISTANCE', key='RingZ', description='The height of its '
          'middle above the floor (Max Hay: 1.7)')
    g.inp('Standing', 'BOOL', True, description='Standing up, facing you (Max Hay\'s), or lying on the floor round '
          'the centre')
    g.inp('Ring Pulse', 'FLOAT', 0.6, 0.0, 4.0, key='RingPulse', description='How much a hit swells its glow')
    g.inp('Kick Pulse', 'FLOAT', 0.03, 0.0, 1.0, key='Kick', description='How much a hit swells its size')
    g.panel('Look')
    g.inp('Material', 'MATERIAL')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    kick = C.chan_at_s(react, C.frame)
    SX, SY, TX, TY = g.socket('SX'), g.socket('SY'), g.socket('TX'), g.socket('TY')

    def cell():
        """The tile under a point (any domain: a tile's parts all stay inside its cell): its number and its distance
        from the centre."""
        px, py, _z = nb.sep(nb.position())
        ix = nb.math('FLOOR', nb.mul(nb.div(nb.madd(SX, 0.5, px), SX), TX))
        iy = nb.math('FLOOR', nb.mul(nb.div(nb.madd(SY, 0.5, py), SY), TY))
        cx = nb.sub(nb.mul(nb.div(nb.add(ix, 0.5), TX), SX), nb.mul(SX, 0.5))
        cy = nb.sub(nb.mul(nb.div(nb.add(iy, 0.5), TY), SY), nb.mul(SY, 0.5))
        return nb.madd(iy, TX, ix), nb.math('SQRT', nb.add(nb.mul(cx, cx), nb.mul(cy, cy)))
    nb.next_col()
    # his inset floor: a grid, its faces split and shrunk, raised into slabs (tops at z = 0), some a little lower,
    # then stepped down into wells (inset, push down) - each step as deep as its band is loud
    vx, vy = _imul(nb, TX, 1, 'ADD'), _imul(nb, TY, 1, 'ADD')
    grid = nb.node('GeometryNodeMeshGrid', {'Size X': SX, 'Size Y': SY, 'Vertices X': vx, 'Vertices Y': vy})
    geo = nb.node('GeometryNodeSetPosition', {'Geometry': grid.outputs['Mesh'],
                                              'Offset': nb.xyz(0.0, 0.0, nb.mul(g.socket('Slab'), -1.0))}).outputs[0]
    geo = nb.node('GeometryNodeSplitEdges', {'Mesh': geo}).outputs[0]
    geo = nb.node('GeometryNodeScaleElements', {'Geometry': geo, 'Scale': g.socket('Gap')},
                  props={'domain': 'FACE'}).outputs[0]
    # what each tile shows, worked out once on the grid (the extrusions carry it to every face they make): its band
    # by its distance from the centre, read that much later the further out it is, and the hit's ripple
    _id, d = cell()
    b01 = nb.clamp(nb.div(d, g.socket('Reach')))
    fd = nb.sub(C.frame, nb.mul(d, g.socket('Ripple')))
    lvl = nb.math('POWER', nb.math('MAXIMUM', C.spec_at(src, fd, nb.mul(b01, nb.mul(nb.sub(g.socket('Bands'), 1.0),
                                                                                    0.85))), 0.0), g.socket('Curve'))
    for nm, v in (('mx_k_b', b01), ('mx_k_lv', nb.math('MINIMUM', lvl, 1.2)), ('mx_k_kw', C.chan_at_s(react, fd))):
        geo = nb.store(geo, nm, v, domain='FACE')
    ex0 = nb.node('GeometryNodeExtrudeMesh', {'Mesh': geo, 'Offset Scale': g.socket('Slab')}, props={'mode': 'FACES'})
    tid, _d = cell()
    low = _rand(nb, 0.0, 1.0, nb.float_to_int(tid), g.socket('Seed'))
    geo = nb.node('GeometryNodeSetPosition', {'Geometry': ex0.outputs['Mesh'], 'Selection': ex0.outputs['Top'],
                                              'Offset': nb.xyz(0.0, 0.0, nb.mul(low, nb.mul(g.socket('HRand'),
                                                                                           -1.0)))}).outputs[0]
    geo = nb.store(geo, 'mx_k_top', ex0.outputs['Top'], data_type='BOOLEAN', domain='FACE')
    nb.next_col()
    rin = nb.node('GeometryNodeRepeatInput')
    rout = nb.node('GeometryNodeRepeatOutput')
    rin.pair_with_output(rout)
    nb.set(rin, 'Iterations', g.socket('Steps'))
    nb.link(geo, nb.inp(rin, 'Geometry'))
    top = nb.named('mx_k_top', 'BOOLEAN')
    exa = nb.node('GeometryNodeExtrudeMesh', {'Mesh': nb.out(rin, 'Geometry'), 'Selection': top, 'Offset Scale': 0.0},
                  props={'mode': 'FACES'})
    sca = nb.node('GeometryNodeScaleElements', {'Geometry': exa.outputs['Mesh'], 'Selection': exa.outputs['Top'],
                                                'Scale': g.socket('Inset')}, props={'domain': 'FACE'})
    deep = nb.madd(nb.named('mx_k_lv'), g.socket('BandDepth'), g.socket('Depth'))
    exb = nb.node('GeometryNodeExtrudeMesh', {'Mesh': sca.outputs[0], 'Selection': exa.outputs['Top'],
                                              'Offset Scale': nb.mul(deep, -1.0)}, props={'mode': 'FACES'})
    step = nb.store(exb.outputs['Mesh'], 'mx_k_top', exb.outputs['Top'], data_type='BOOLEAN', domain='FACE')
    # the step's walls catch the glow too, the deeper the brighter (from a low camera the bottoms hide behind the near
    # rims: the far walls are what you see)
    lit = nb.mul(nb.math('POWER', nb.div(nb.add(nb.out(rin, 'Iteration'), 1.0),
                                         nb.math('MAXIMUM', g.socket('Steps'), 1.0)), 2.0), g.socket('Walls'))
    step = nb.node('GeometryNodeStoreNamedAttribute', props={'data_type': 'FLOAT', 'domain': 'FACE'},
                   inputs={'Geometry': step, 'Selection': exb.outputs['Side'], 'Name': 'mx_k_g', 'Value': lit})
    nb.link(step.outputs[0], nb.inp(rout, 'Geometry'))
    nb.next_col()
    # the well bottoms glow with their band (and the hit's ripple), their walls less; the stone stays dark
    b01 = nb.named('mx_k_b')
    glow = nb.math('MAXIMUM', nb.switch('FLOAT', nb.named('mx_k_top', 'BOOLEAN'), 0.0, 1.0), nb.named('mx_k_g'))
    wells = _attrs(nb, nb.out(rout, 'Geometry'), nb.madd(nb.named('mx_k_kw'), g.socket('Wave'), nb.named('mx_k_lv')),
                   b01, b01, kick, glow, domain='FACE')
    wells = nb.store(wells, 'mx_role', 0.0, domain='FACE')
    # the grout under the tiles
    base = nb.node('GeometryNodeMeshGrid', {'Size X': SX, 'Size Y': SY, 'Vertices X': 2, 'Vertices Y': 2})
    base = _xform(nb, base.outputs['Mesh'], nb.xyz(0.0, 0.0, nb.sub(-0.003, g.socket('Slab'))))
    base = nb.store(_attrs(nb, base, 0.0, 1.0, 1.0, kick, 0.0, domain='FACE'), 'mx_role', 0.0, domain='FACE')
    nb.next_col()
    # his Glow Ring: a band of light on a disc (the surface cuts it from mx_rr: 0.74 .. 1.07 of the radius)
    rg = nb.node('GeometryNodeMeshGrid', {'Size X': 1.0, 'Size Y': 1.0, 'Vertices X': 97, 'Vertices Y': 2})
    gx, gy, _gz = nb.sep(nb.position())
    rr = nb.madd(nb.add(gy, 0.5), 0.4, 0.7)
    ang = nb.mul(nb.add(gx, 0.5), 2 * math.pi)
    Rr = nb.mul(g.socket('RingR'), nb.madd(kick, g.socket('Kick'), 1.0))
    ca, sa = nb.mul(nb.mul(rr, Rr), nb.math('COSINE', ang)), nb.mul(nb.mul(rr, Rr), nb.math('SINE', ang))
    up = nb.xyz(ca, 0.0, nb.add(g.socket('RingZ'), sa))
    flat = nb.xyz(ca, sa, 0.03)
    ring = nb.store(rg.outputs['Mesh'], 'mx_rr', rr)
    ring = nb.node('GeometryNodeSetPosition', {'Geometry': ring, 'Position': nb.switch('VECTOR', g.socket('Standing'),
                                                                                       flat, up)}).outputs[0]
    ring = _attrs(nb, ring, nb.madd(kick, g.socket('RingPulse'), 0.65), 0.0, 0.0, kick, 1.0, domain='FACE')
    ring = nb.store(ring, 'mx_role', 1.0, domain='FACE')
    ring = nb.switch('GEOMETRY', nb.compare('GREATER_THAN', g.socket('RingR'), 0.0), None, ring)
    nb.next_col()
    out = nb.node('GeometryNodeSetMaterial', {'Geometry': _drop_k(nb, _join(nb, wells, base, ring)),
                                              'Material': g.socket('Material')}).outputs[0]
    nb.link(out, g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = V27C_VERSION
    return t


BUILDERS = {'MX WarpTunnel': build_warp_tunnel, 'MX SpeedLines': build_speed_lines,
            'MX KaleidoCube': build_kaleido_cube, 'MX RingWells': build_ring_wells}
for _n, _b in BUILDERS.items():
    _b.version = VERSIONS.get(_n, V27C_VERSION)
