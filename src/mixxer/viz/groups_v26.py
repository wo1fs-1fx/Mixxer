"""v26: geometry-node visualizers from the artists' patterns, tunnels and repeats (their techniques, not their
scenes). Each reads the baked audio like groups.py's (MX_DATA_*: plays, scrubs and renders exactly, nothing running
at render time) and stores mx_val / mx_age / mx_u / mx_kick / mx_glow, so it wears any Surface and takes any
Visualizer Effect.

  MX Ripples   Ducky 3D's ripple cells: a grid of cells, a column per band, lit like an LED VU meter; on every beat
               the lit cells drop a ripple - two rings running out, an impact dot, the cell's outline flashing
  MX OpArt     Ducky 3D's op-art ring: slabs round a circle, each turned a whole multiple further than the last
               (a moire that re-patterns when the multiple changes), drawn as glowing edges over a black solid (the
               hidden-line trick); each slab grows with its band
"""
import math

from .groups import REACT_CHANNELS, SPEC_SOURCES, Ctx, _join, _menu_default, data_inputs
from .groups_art import _cols_band, _rand, _store_all
from .nodes import NB, Iface, new_tree

V26_VERSION = 1


def _clock(nb, g, C, key='Every'):
    """A menu of the song's clocks as a running count (+1 a step: the beat and bar channels, tempo maps and odd
    bars too) and the beat / bar counts."""
    beat = C.chan_at('ch_beat', C.frame)
    bar = C.chan_at('ch_bar', C.frame)
    clk = nb.menu_switch(g.socket(key), [('Half Beat', nb.mul(beat, 2.0)), ('Beat', beat), ('2 Beats', nb.mul(beat, 0.5)),
                                         ('Bar', bar), ('2 Bars', nb.mul(bar, 0.5))], data_type='FLOAT')
    return clk, beat, bar


def _tubes(nb, g, curves, th_attr='mx_th', sides='Sides', mat='Material', cyclic=None):
    """Curves -> round tubes of radius `th_attr` (a point attribute), smooth, the glow kept, in `mat`."""
    if cyclic is not None:
        curves = nb.node('GeometryNodeSetSplineCyclic', {'Curve': curves, 'Cyclic': cyclic}).outputs[0]
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': g.socket(sides), 'Radius': 1.0})
    c2m = nb.node('GeometryNodeCurveToMesh', {'Curve': curves, 'Profile Curve': prof.outputs['Curve'],
                                               'Scale': nb.named(th_attr), 'Fill Caps': True})
    sm = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': c2m.outputs[0], 'Shade Smooth': True})
    return nb.node('GeometryNodeSetMaterial', {'Geometry': sm.outputs[0], 'Material': g.socket(mat)}).outputs[0]


def _inst(nb, pts, inst, sel=None, rot=None, scale=None):
    ins = {'Points': pts, 'Instance': inst}
    if sel is not None:
        ins['Selection'] = sel
    if rot is not None:
        ins['Rotation'] = rot
    if scale is not None:
        ins['Scale'] = scale
    iop = nb.node('GeometryNodeInstanceOnPoints', ins)
    return nb.node('GeometryNodeRealizeInstances', {'Geometry': iop.outputs[0]}).outputs[0]


# ------------------------------------------------------------------------------------ MX Ripples (Ducky 3D)
def build_ripples():
    t = new_tree('MX Ripples')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source')
    g.inp('React To', 'MENU', key='React', description='The channel that pushes the rings further')
    g.panel('Cells')
    g.inp('Columns', 'INT', 8, 1, 64, description='Columns of cells, one band each (lows in the middle when '
          'mirrored)')
    g.inp('Mirror', 'BOOL', True, description='Symmetric: lows in the middle, highs at both edges')
    g.inp('Rows', 'INT', 9, 1, 40, description='Cells in a column: lit from the bottom up like an LED meter')
    g.inp('Cell Size', 'FLOAT', 0.42, 0.01, 10.0, subtype='DISTANCE', key='Cell')
    g.inp('Curve', 'FLOAT', 1.3, 0.25, 6.0, description='Shapes the levels: higher = only peaks reach the top')
    g.inp('Gain', 'FLOAT', 1.15, 0.0, 10.0, description='How far up the columns the music reaches')
    g.panel('Ripples')
    g.inp('Every', 'MENU', key='Every', description='A ripple every half beat, beat, two beats, bar or two bars')
    g.inp('Share', 'FLOAT', 0.7, 0.0, 1.0, subtype='FACTOR', description='The share of the lit cells that drop a '
          'ripple on each step (Ducky 3D: a random few)')
    g.inp('Spread', 'FLOAT', 0.12, 0.0, 1.0, subtype='FACTOR', description='How far apart in time the cells fire '
          '(0: all on the beat)')
    g.inp('Reach', 'FLOAT', 1.3, 0.1, 4.0, description='How far a ring runs, in half cells (Ducky 3D: 1.3)')
    g.inp('Kick Reach', 'FLOAT', 0.6, 0.0, 4.0, description='How much further a hit pushes the rings')
    g.inp('Outline', 'FLOAT', 0.35, 0.0, 4.0, description='How bright the cell outlines are (they flash when a '
          'ripple starts)')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.panel('Look')
    g.inp('Thickness', 'FLOAT', 0.006, 0.0, 1.0, subtype='DISTANCE')
    g.inp('Tube Sides', 'INT', 5, 3, 16, key='Sides')
    g.inp('Material', 'MATERIAL')
    g.panel('Motion')
    g.inp('Kick Pulse', 'FLOAT', 0.04, 0.0, 3.0, key='Kick')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    Bn, mirror, R = g.socket('Columns'), g.socket('Mirror'), g.socket('Rows')
    cols = nb.out(nb.node('GeometryNodeSwitch', props={'input_type': 'INT'},
                          inputs={'Switch': mirror, 'False': Bn, 'True': nb.mul(Bn, 2.0)}))
    clk, beat, _bar = _clock(nb, g, C)
    nb.next_col()
    count = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY'})
    nb.set(count, 0, cols)
    nb.set(count, 1, R)
    idx = nb.index()
    c = nb.math('FLOORED_MODULO', idx, cols)
    r = nb.math('FLOOR', nb.div(idx, cols))
    bandf, uc = _cols_band(nb, g, c, Bn, cols, mirror)
    lvl = C.spec_at(src, C.frame, bandf)
    lvl = nb.mul(nb.math('POWER', nb.math('MAXIMUM', lvl, 0.0), g.socket('Curve')), g.socket('Gain'))
    kick = C.chan_at_s(react, C.frame)
    nb.next_col()
    # an LED meter: the cell is lit when its column reaches its row
    thr = nb.div(nb.add(r, 0.5), nb.math('MAXIMUM', R, 1.0))
    on = nb.map_range(nb.sub(lvl, thr), -0.03, 0.03, 0.0, 1.0, interp='SMOOTHSTEP')
    # its ripple: a step of the clock, a little later or earlier per cell (Spread), a random few each step
    seed = g.socket('Seed')
    rc = _rand(nb, 0.0, 1.0, idx, nb.add(seed, 3.0))
    s = nb.madd(rc, g.socket('Spread'), clk)
    ph = nb.math('FRACT', s)
    cyc = nb.math('FLOOR', s)
    wn = nb.node('ShaderNodeTexWhiteNoise', props={'noise_dimensions': '3D'},
                 inputs={'Vector': nb.xyz(nb.mul(rc, 113.7), cyc, nb.mul(seed, 0.37))})
    fire = nb.switch('FLOAT', nb.compare('LESS_THAN', nb.out(wn, 'Value'), g.socket('Share')), 0.0, 1.0)
    w = nb.mul(fire, on)
    half = nb.mul(g.socket('Cell'), 0.5)
    reach = nb.mul(nb.mul(g.socket('Reach'), half), nb.madd(kick, g.socket('Kick Reach'), 1.0))
    fade = nb.math('POWER', nb.math('MAXIMUM', nb.sub(1.0, ph), 0.0), 1.6)
    r1 = nb.mul(reach, ph)
    r2 = nb.sub(r1, nb.mul(half, 0.26))
    dot = nb.mul(w, nb.map_range(ph, 0.04, 0.16, 1.0, 0.0))
    flash = nb.map_range(ph, 0.0, 0.4, 1.0, 0.12)
    nb.next_col()
    cell = g.socket('Cell')
    x = nb.mul(nb.sub(c, nb.mul(nb.sub(cols, 1.0), 0.5)), cell)
    z = nb.mul(nb.sub(r, nb.mul(nb.sub(R, 1.0), 0.5)), cell)
    sc = nb.madd(g.socket('Kick'), kick, 1.0)
    pos = nb.vmath('SCALE', nb.xyz(x, 0.0, z), scale=sc)
    pts = nb.node('GeometryNodePoints', {'Count': count.outputs[0], 'Position': pos, 'Radius': 0.01})
    age = nb.div(r, nb.math('MAXIMUM', nb.sub(R, 1.0), 1.0))
    base = _store_all(nb, pts.outputs[0], nb.madd(kick, 0.3, nb.math('MINIMUM', lvl, 1.2)), age, uc, kick)
    th = g.socket('Thickness')
    up = nb.node('FunctionNodeEulerToRotation', {'Euler': (math.pi / 2, 0.0, 0.0)}).outputs[0]   # face the camera
    nb.next_col()
    # the two rings (Ducky 3D: the second 0.26 of a half cell behind the first, at 0.7)
    circ = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 40, 'Radius': 1.0}).outputs['Curve']
    g1 = nb.store(nb.store(base, 'mx_glow', nb.mul(w, fade)), 'mx_th', th)
    ring1 = _inst(nb, g1, circ, nb.compare('GREATER_THAN', nb.mul(w, nb.mul(fade, r1)), 0.0005), up,
                  nb.xyz(r1, r1, r1))
    g2 = nb.store(nb.store(base, 'mx_glow', nb.mul(nb.mul(w, fade), 0.7)), 'mx_th', nb.mul(th, 0.8))
    r2c = nb.math('MAXIMUM', r2, 0.0)
    ring2 = _inst(nb, g2, circ, nb.compare('GREATER_THAN', nb.mul(w, nb.mul(fade, r2c)), 0.0005), up,
                  nb.xyz(r2c, r2c, r2c))
    # the impact dot: a small ring that fills with light for the first part of the step
    g3 = nb.store(nb.store(base, 'mx_glow', nb.mul(dot, 1.6)), 'mx_th', nb.mul(half, 0.06))
    dr = nb.mul(half, 0.08)
    dots = _inst(nb, g3, circ, nb.compare('GREATER_THAN', dot, 0.001), up, nb.xyz(dr, dr, dr))
    # the outline: a square a little smaller than the cell, dim, flashing when a ripple starts
    sq = nb.node('GeometryNodeCurvePrimitiveQuadrilateral', props={'mode': 'RECTANGLE'},
                 inputs={'Width': 1.0, 'Height': 1.0}).outputs[0]
    og = nb.mul(g.socket('Outline'), nb.madd(nb.mul(w, flash), 1.6, nb.madd(on, 0.35, 0.12)))
    g4 = nb.store(nb.store(base, 'mx_glow', og), 'mx_th', nb.mul(th, 0.7))
    ow = nb.mul(cell, 0.94)
    outl = _inst(nb, g4, sq, None, up, nb.xyz(ow, ow, ow))
    nb.next_col()
    curves = _join(nb, ring1, ring2, dots, outl)
    out = _tubes(nb, g, curves)
    nb.link(out, g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'Every', 'Beat')
    t['mx_version'] = V26_VERSION
    return t


# ------------------------------------------------------------------------------------ MX OpArt (Ducky 3D)
def build_opart():
    t = new_tree('MX OpArt')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source')
    g.inp('React To', 'MENU', key='React', description='The channel that kicks the twist on')
    g.panel('Ring')
    g.inp('Slabs', 'INT', 40, 3, 256, description='Slabs round the ring, one band each')
    g.inp('Mirror', 'BOOL', True, description='The spectrum twice round the ring, mirrored (lows at the front and '
          'the back)')
    g.inp('Radius', 'FLOAT', 2.6, 0.0, 50.0, subtype='DISTANCE')
    g.inp('Slab Size', 'FLOAT', 1.25, 0.0, 20.0, subtype='DISTANCE', key='Size',
          description='How big a slab is at full (Ducky 3D: 3.3 on a ring of 7)')
    g.inp('Slab Width', 'FLOAT', 0.1, 0.0, 5.0, subtype='DISTANCE', key='Width')
    g.inp('Rest Size', 'FLOAT', 0.3, 0.0, 1.0, subtype='FACTOR', key='Rest',
          description='How big a quiet slab stays (a share of the full size)')
    g.inp('Curve', 'FLOAT', 1.2, 0.25, 6.0)
    g.panel('Moire')
    g.inp('Multiple', 'INT', 3, 0, 24, description='Each slab turned this many radians more than the last (whole '
          'numbers keep the pattern clean: 3 is his, 5 busier)')
    g.inp('Drop Multiple', 'INT', 5, 0, 24, key='DropMul', description='The multiple while the drop plays: the ring '
          're-patterns on the drop')
    g.inp('Turn (turns per bar)', 'FLOAT', 0.25, -8.0, 8.0, key='Turn',
          description='How fast the slabs roll (a whole turn every 4 bars: it loops)')
    g.inp('Kick Turn', 'FLOAT', 0.4, -6.0, 6.0, description='The extra roll on a hit (radians)')
    g.panel('Look')
    g.inp('Thickness', 'FLOAT', 0.006, 0.0, 1.0, subtype='DISTANCE', description='The glowing edges')
    g.inp('Tube Sides', 'INT', 4, 3, 16, key='Sides')
    g.inp('Material', 'MATERIAL', description='The edges')
    g.inp('Curtain Material', 'MATERIAL', key='CurtainMat', description='The slabs themselves: matte black, so '
          'nearer slabs hide the edges behind them')
    g.panel('Motion')
    g.inp('Kick Pulse', 'FLOAT', 0.04, 0.0, 3.0, key='Kick')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.0, -8.0, 8.0, key='Spin')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    N = g.socket('Slabs')
    nb.next_col()
    idx = nb.index()
    u = nb.div(idx, nb.math('MAXIMUM', N, 1.0))
    # band: once round the ring, or twice mirrored (lows at the front and the back)
    um = nb.mul(nb.math('ABSOLUTE', nb.sub(nb.math('FRACT', nb.mul(u, 2.0)), 0.5)), 2.0)
    um = nb.sub(1.0, um)
    bn = nb.switch('FLOAT', g.socket('Mirror'), u, um)
    band = nb.mul(bn, nb.sub(g.socket('Bands'), 1.0))
    lvl = C.spec_at(src, C.frame, band)
    lvl = nb.math('POWER', nb.math('MAXIMUM', lvl, 0.0), g.socket('Curve'))
    kick = C.chan_at_s(react, C.frame)
    drop = C.chan_at('ch_drop', C.frame)
    bar = C.chan_at('ch_bar', C.frame)
    nb.next_col()
    mul = nb.switch('FLOAT', nb.compare('GREATER_THAN', drop, 0.5), g.socket('Multiple'), g.socket('DropMul'))
    tw = nb.add(nb.mul(nb.mul(g.socket('Turn'), bar), 2 * math.pi), nb.mul(kick, g.socket('Kick Turn')))
    roll = nb.add(nb.mul(idx, mul), tw)
    spin = nb.mul(nb.mul(g.socket('Spin'), bar), 2 * math.pi)
    th = nb.add(nb.mul(u, 2 * math.pi), spin)
    rad = nb.mul(g.socket('Radius'), nb.madd(g.socket('Kick'), kick, 1.0))
    pos = nb.xyz(nb.mul(rad, nb.math('COSINE', th)), nb.mul(rad, nb.math('SINE', th)), 0.0)
    pts = nb.node('GeometryNodePoints', {'Count': N, 'Position': pos, 'Radius': 0.01})
    geo = _store_all(nb, pts.outputs[0], nb.madd(kick, 0.3, lvl), 0.0, u, kick)
    geo = nb.store(geo, 'mx_glow', 1.0)
    geo = nb.store(geo, 'mx_th', g.socket('Thickness'))
    # a slab: its long side across the ring's radius, turned about the ring's tangent by the moire roll
    sz = nb.mul(g.socket('Size'), nb.madd(nb.math('MINIMUM', lvl, 1.2), nb.sub(1.0, g.socket('Rest')),
                                          g.socket('Rest')))
    sz = nb.math('MAXIMUM', sz, 0.01)
    radial = nb.xyz(nb.math('COSINE', th), nb.math('SINE', th), 0.0)
    al = nb.node('FunctionNodeAlignRotationToVector', props={'axis': 'Y'}, inputs={'Vector': radial})
    cube = nb.node('GeometryNodeMeshCube', {'Size': (1.0, 1.0, 1.0)})
    iop = nb.node('GeometryNodeInstanceOnPoints', {'Points': geo, 'Instance': cube.outputs['Mesh'],
                                                   'Rotation': nb.out(al),
                                                   'Scale': nb.xyz(g.socket('Width'), sz, sz)})
    rx = nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(roll, 0.0, 0.0)})
    ri = nb.node('GeometryNodeRotateInstances', {'Instances': iop.outputs[0], 'Rotation': rx.outputs[0],
                                                 'Local Space': True})
    real = nb.node('GeometryNodeRealizeInstances', {'Geometry': ri.outputs[0]}).outputs[0]
    nb.next_col()
    # the hidden-line trick: the edges glow, the slab is matte black (nearer slabs hide farther edges)
    edges = nb.node('GeometryNodeMeshToCurve', {'Mesh': real}).outputs[0]
    lines = _tubes(nb, g, edges)
    solid = nb.node('GeometryNodeSetMaterial', {'Geometry': nb.store(real, 'mx_glow', 0.0),
                                                'Material': g.socket('CurtainMat')}).outputs[0]
    nb.link(_join(nb, solid, lines), g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = V26_VERSION
    return t


# ------------------------------------------------------------------------------------ shared: song clocks
def _fpb(nb, C):
    """Frames per beat now (from the beat channel's step: tempo maps too), kept sane."""
    b1 = C.chan_at('ch_beat', C.frame)
    b0 = C.chan_at('ch_beat', nb.sub(C.frame, 1.0))
    return nb.clamp(nb.div(1.0, nb.math('MAXIMUM', nb.sub(b1, b0), 0.004)), 2.0, 240.0)


def _stepped(nb, x, k=3.0):
    """floor(x) + 1 - (1 - fract(x))^k: a surge on each whole step, then a hold (continuous)."""
    n = nb.math('FLOOR', x)
    return nb.add(n, nb.sub(1.0, nb.math('POWER', nb.math('MAXIMUM', nb.sub(1.0, nb.sub(x, n)), 0.0), k)))


def _drop_ids(nb, geo):
    """Remove the helper attributes that grouped points into curves."""
    for a in ('mx_gid', 'mx_w'):
        geo = nb.node('GeometryNodeRemoveAttribute', {'Geometry': geo, 'Name': a}).outputs[0]
    return geo


def _mirror_band(nb, g, a01):
    """0..1 round a circle -> a band: mirrored left / right, lows at the bottom, highs at the top."""
    m = nb.math('ABSOLUTE', nb.sub(nb.mul(nb.math('FRACT', a01), 2.0), 1.0))      # 1 at the bottom .. 0 at the top
    return nb.mul(nb.sub(1.0, m), nb.sub(g.socket('Bands'), 1.0))


# ------------------------------------------------------------------------------------ MX AsciiTunnel (CGMatter)
def build_ascii_tunnel():
    from .groups_art import ASCII, _glyph_set
    t = new_tree('MX AsciiTunnel')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source')
    g.inp('React To', 'MENU', key='React', description='The channel that punches the throat open')
    g.panel('Screen')
    g.inp('Columns', 'INT', 72, 8, 240, description='Characters across')
    g.inp('Rows', 'INT', 30, 4, 120, description='Characters down')
    g.inp('Cell Size', 'FLOAT', 0.09, 0.005, 2.0, subtype='DISTANCE', key='Cell',
          description='Width of a character cell (cells are 1.8 times as tall)')
    g.panel('Tunnel')
    g.inp('Sectors', 'INT', 16, 2, 64, description='Wedges round the tunnel, a band each: lows at the bottom, highs at '
          'the top, mirrored left and right')
    g.inp('Speed (rings per beat)', 'FLOAT', 1.0, -8.0, 8.0, key='Speed',
          description='Rings rushing out of the centre, a surge on each beat')
    g.inp('Depth', 'FLOAT', 1.4, 0.2, 8.0, description='Rings each time the distance to the centre shrinks to '
          'about a third: how tightly they crowd the throat')
    g.inp('Spokes', 'INT', 6, 0, 32, description='Spokes through the rings, a checkerboard on the tunnel wall (0: '
          'plain rings)')
    g.inp('Twist', 'FLOAT', 0.2, -2.0, 2.0, description='The spokes winding into a spiral as they go in')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.03, -4.0, 4.0, key='Spin')
    g.inp('History (beats)', 'FLOAT', 4.0, 0.0, 64.0, key='Hist', description='The outer rings show the music this many '
          'beats ago: the tunnel is a polar spectrogram')
    g.inp('Hole', 'FLOAT', 0.02, 0.0, 1.0, description='The dark throat in the middle')
    g.inp('Kick Hole', 'FLOAT', 0.12, 0.0, 2.0, description='How far a hit punches the throat open')
    g.inp('Contrast', 'FLOAT', 0.9, 0.1, 4.0, description='Higher: emptier, fewer dense characters')
    g.inp('Drop Contrast', 'FLOAT', 0.6, 0.1, 4.0, key='DropC', description='The contrast while the drop plays (lower: '
          'the tunnel fills with #%@)')
    g.inp('Curve', 'FLOAT', 1.3, 0.25, 6.0)
    g.panel('Look')
    g.inp('Glyph Scale', 'FLOAT', 0.95, 0.1, 3.0, key='GScale')
    g.inp('Material', 'MATERIAL')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    cols, rows = g.socket('Columns'), g.socket('Rows')
    kick = C.chan_at_s(react, C.frame)
    drop = C.chan_at('ch_drop', C.frame)
    beat = C.chan_at('ch_beat', C.frame)
    bar = C.chan_at('ch_bar', C.frame)
    fpb = _fpb(nb, C)
    nb.next_col()
    count = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY'})
    nb.set(count, 0, cols)
    nb.set(count, 1, rows)
    idx = nb.index()
    c = nb.math('FLOORED_MODULO', idx, cols)
    r = nb.math('FLOOR', nb.div(idx, cols))
    cw = g.socket('Cell')
    ch = nb.mul(cw, 1.8)
    x = nb.mul(nb.sub(c, nb.mul(nb.sub(cols, 1.0), 0.5)), cw)
    z = nb.mul(nb.sub(r, nb.mul(nb.sub(rows, 1.0), 0.5)), ch)
    hh = nb.mul(nb.mul(ch, rows), 0.5)
    tx, ty = nb.div(x, hh), nb.div(z, hh)
    rr = nb.math('SQRT', nb.add(nb.mul(tx, tx), nb.mul(ty, ty)))
    nb.next_col()
    # CGMatter's polar tunnel, its depth taken logarithmically so the rings keep a few characters wide all the way in
    # (1 / r crowds them all into the throat at this resolution): tv = -depth ln(r + hole) + travel, spokes on the
    # angle winding with the depth; shaded smoothly so the whole ramp of characters shows
    travel = nb.mul(_stepped(nb, beat), g.socket('Speed'))
    hole = nb.madd(kick, g.socket('Kick Hole'), g.socket('Hole'))
    tv = nb.add(nb.mul(nb.math('LOGARITHM', nb.add(rr, nb.math('MAXIMUM', hole, 0.001)), math.e),
                       nb.mul(g.socket('Depth'), -1.0)), travel)
    ang = nb.add(nb.madd(nb.math('ARCTAN2', ty, tx), 1.0 / (2 * math.pi), 0.5), nb.mul(bar, g.socket('Spin')))
    tu = nb.add(nb.madd(travel, 0.06, ang), nb.mul(tv, g.socket('Twist')))
    spk = nb.math('SINE', nb.mul(nb.mul(tu, g.socket('Spokes')), 2 * math.pi))
    spk = nb.switch('FLOAT', nb.compare('GREATER_THAN', g.socket('Spokes'), 0.5), 1.0, spk)
    chk = nb.mul(nb.math('SINE', nb.mul(tv, 2 * math.pi)), spk)
    throat = nb.math('POWER', nb.clamp(nb.div(nb.sub(rr, nb.mul(hole, 0.5)), 0.45)), 1.3)
    B = nb.mul(nb.madd(chk, 0.5, 0.5), throat)
    # the music: a wedge per band (from the bottom, mirrored), the outer rings further back in time
    a_b = nb.div(nb.math('ARCTAN2', tx, nb.mul(ty, -1.0)), math.pi)                # -1..1, 0 at the bottom
    sect = nb.div(nb.math('FLOOR', nb.mul(nb.math('ABSOLUTE', a_b), g.socket('Sectors'))),
                  nb.math('MAXIMUM', nb.sub(g.socket('Sectors'), 1.0), 1.0))
    band = nb.mul(nb.clamp(sect), nb.sub(g.socket('Bands'), 1.0))
    back = nb.mul(nb.mul(nb.clamp(rr, 0.0, 1.0), g.socket('Hist')), fpb)
    lvl = C.spec_at(src, nb.sub(C.frame, back), band)
    lvl = nb.math('POWER', nb.math('MAXIMUM', lvl, 0.0), g.socket('Curve'))
    B2 = nb.mul(B, nb.madd(nb.math('MINIMUM', lvl, 1.2), 0.85, 0.3))
    nb.next_col()
    cnt = nb.switch('FLOAT', nb.compare('GREATER_THAN', drop, 0.5), g.socket('Contrast'), g.socket('DropC'))
    b = nb.math('POWER', nb.map_range(B2, 0.08, 0.85, 0.0, 1.0), nb.div(1.0, nb.math('MAXIMUM', cnt, 0.05)))
    rank = nb.float_to_int(nb.mul(nb.math('MINIMUM', b, 0.999), 10.0), 'FLOOR')
    pts = nb.node('GeometryNodePoints', {'Count': count.outputs[0], 'Position': nb.xyz(x, 0.0, z), 'Radius': 0.01})
    geo = _store_all(nb, pts.outputs[0], nb.madd(kick, 0.3, b), nb.clamp(rr), nb.div(band, 63.0), kick)
    geo = nb.store(geo, 'mx_glow', 1.0)
    glyphs = _glyph_set(nb, list(ASCII))
    sc = nb.mul(cw, g.socket('GScale'))
    rot = nb.node('FunctionNodeEulerToRotation', {'Euler': (math.pi / 2, 0.0, 0.0)}).outputs[0]
    iop = nb.node('GeometryNodeInstanceOnPoints', {'Points': geo, 'Selection': nb.compare('GREATER_EQUAL', rank, 1,
                                                                                           data_type='INT'),
                                                   'Instance': glyphs, 'Pick Instance': True,
                                                   'Instance Index': nb.math('SUBTRACT', rank, 1.0),
                                                   'Rotation': rot, 'Scale': nb.xyz(sc, sc, sc)})
    real = nb.node('GeometryNodeRealizeInstances', {'Geometry': iop.outputs[0]})
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': real.outputs[0], 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = V26_VERSION
    return t


# ------------------------------------------------------------------------------------ MX BeadRings (MTR Animation)
def build_bead_rings():
    t = new_tree('MX BeadRings')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source')
    g.inp('React To', 'MENU', key='React')
    g.panel('Rings')
    g.inp('Rings', 'INT', 21, 1, 80, description='Rings of beads: the middle one is now, each ring out the music a '
          'step older (MTR: one born every frame, carried outward)')
    g.inp('Beads', 'INT', 100, 8, 400, description='Beads round a ring, a band each (mirrored)')
    g.inp('Inner Radius', 'FLOAT', 0.35, 0.0, 20.0, subtype='DISTANCE', key='Inner')
    g.inp('Spacing', 'FLOAT', 0.2, 0.0, 5.0, subtype='DISTANCE')
    g.inp('Ring Step (frames)', 'FLOAT', 1.0, 0.05, 60.0, key='Step')
    g.inp('Curve', 'FLOAT', 1.4, 0.25, 6.0)
    g.panel('Beads')
    g.inp('Bead Size', 'FLOAT', 0.09, 0.0, 2.0, subtype='DISTANCE', key='Size')
    g.inp('Rest Size', 'FLOAT', 0.15, 0.0, 1.0, subtype='FACTOR', key='Rest', description='How big a quiet bead stays')
    g.inp('Lift', 'FLOAT', 0.6, 0.0, 10.0, subtype='DISTANCE', description='How high a loud bead rises (MTR: 0.5)')
    g.inp('Detail', 'INT', 1, 1, 3, description='Bead subdivisions')
    g.inp('Material', 'MATERIAL')
    g.panel('Motion')
    g.inp('Kick Pulse', 'FLOAT', 0.05, 0.0, 3.0, key='Kick')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.0, -8.0, 8.0, key='Spin')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    R, Nb = g.socket('Rings'), g.socket('Beads')
    nb.next_col()
    count = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY'})
    nb.set(count, 0, R)
    nb.set(count, 1, Nb)
    idx = nb.index()
    j = nb.math('FLOORED_MODULO', idx, Nb)
    a = nb.math('FLOOR', nb.div(idx, Nb))
    u = nb.div(j, nb.math('MAXIMUM', Nb, 1.0))
    band = _mirror_band(nb, g, nb.add(u, 0.25))           # lows in front (toward the camera), highs at the back
    f_a = nb.sub(C.frame, nb.mul(a, g.socket('Step')))
    lvl = C.spec_at(src, f_a, band)
    lvl = nb.math('POWER', nb.math('MAXIMUM', lvl, 0.0), g.socket('Curve'))
    kick = C.chan_at_s(react, f_a)
    bar = C.chan_at('ch_bar', C.frame)
    nb.next_col()
    rad = nb.mul(nb.madd(a, g.socket('Spacing'), g.socket('Inner')), nb.madd(g.socket('Kick'), kick, 1.0))
    th = nb.add(nb.mul(u, 2 * math.pi), nb.mul(nb.mul(g.socket('Spin'), bar), 2 * math.pi))
    zz = nb.mul(g.socket('Lift'), nb.math('MINIMUM', lvl, 1.3))
    pos = nb.xyz(nb.mul(rad, nb.math('COSINE', th)), nb.mul(rad, nb.math('SINE', th)), zz)
    pts = nb.node('GeometryNodePoints', {'Count': count.outputs[0], 'Position': pos, 'Radius': 0.01})
    age = nb.div(a, nb.math('MAXIMUM', nb.sub(R, 1.0), 1.0))
    geo = _store_all(nb, pts.outputs[0], nb.madd(kick, 0.3, lvl), age, nb.div(band, 63.0), kick)
    geo = nb.store(geo, 'mx_glow', 1.0)
    sz = nb.mul(g.socket('Size'), nb.madd(nb.math('MINIMUM', lvl, 1.3), nb.sub(1.0, g.socket('Rest')),
                                          g.socket('Rest')))
    ico = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': g.socket('Detail')})
    iop = nb.node('GeometryNodeInstanceOnPoints', {'Points': geo, 'Instance': ico.outputs['Mesh'],
                                                   'Selection': nb.compare('GREATER_THAN', sz, 0.002),
                                                   'Scale': nb.xyz(sz, sz, sz)})
    real = nb.node('GeometryNodeRealizeInstances', {'Geometry': iop.outputs[0]})
    sm = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': real.outputs[0], 'Shade Smooth': True})
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': sm.outputs[0], 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = V26_VERSION
    return t


# ------------------------------------------------------------------------------------ MX Razor (Eduard_ov)
def build_razor():
    t = new_tree('MX Razor')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source')
    g.inp('React To', 'MENU', key='React')
    g.panel('Outlines')
    g.inp('Shape', 'MENU', key='Shape', description='The outline: a hexagon, a diamond, a triangle, a circle, or Cycle '
          '(a new one of the first three every few bars, as Eduard_ov changes it on every cut)')
    g.inp('Change Every (bars)', 'INT', 4, 1, 64, key='Every')
    g.inp('Outlines', 'INT', 16, 2, 64, description='Nested outlines (Eduard_ov: 16)')
    g.inp('Points', 'INT', 192, 12, 2048, description='Points round each outline')
    g.inp('Size', 'FLOAT', 14.0, 0.1, 500.0, subtype='DISTANCE', description='The biggest outline\'s radius, where it '
          'wraps round to the middle again (out of the picture)')
    g.inp('Zoom', 'FLOAT', 250.0, 2.0, 10000.0, description='Biggest against smallest (Eduard_ov: 250)')
    g.inp('Spectrum', 'FLOAT', 0.18, 0.0, 3.0, description='How far each band pushes its part of the outlines out '
          '(lows at the bottom, highs at the top, mirrored)')
    g.inp('Curve', 'FLOAT', 1.4, 0.25, 6.0)
    g.panel('Motion')
    g.inp('Speed (outlines per beat)', 'FLOAT', 1.0, -8.0, 8.0, key='Speed',
          description='The endless zoom: one outline\'s step on every beat, eased')
    g.inp('Roll (turns per bar)', 'FLOAT', 0.04, -4.0, 4.0, key='Roll')
    g.inp('Kick Roll', 'FLOAT', 0.05, -3.0, 3.0, description='The extra roll on a hit (radians)')
    g.inp('Kick Pulse', 'FLOAT', 0.04, 0.0, 3.0, key='Kick')
    g.panel('Look')
    g.inp('Thickness', 'FLOAT', 0.014, 0.0, 1.0, subtype='DISTANCE', description='Every other outline is thinner '
          '(Eduard_ov: 0.01 and 0.006)')
    g.inp('Tube Sides', 'INT', 4, 3, 16, key='Sides')
    g.inp('Material', 'MATERIAL')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    K, P = g.socket('Outlines'), g.socket('Points')
    kick = C.chan_at_s(react, C.frame)
    beat = C.chan_at('ch_beat', C.frame)
    bar = C.chan_at('ch_bar', C.frame)
    drop = C.chan_at('ch_drop', C.frame)
    nb.next_col()
    shape_m = nb.menu_switch(g.socket('Shape'), [('Hexagon', 0), ('Diamond', 1), ('Triangle', 2), ('Circle', 3),
                                                 ('Cycle', 4)], data_type='INT')
    cyc = nb.math('FLOORED_MODULO', nb.math('FLOOR', nb.div(bar, nb.math('MAXIMUM', g.socket('Every'), 1.0))), 3.0)
    shp = nb.switch('INT', nb.compare('EQUAL', shape_m, 4, data_type='INT'), shape_m, nb.float_to_int(cyc))
    Ns = nb.index_switch(shp, [6.0, 4.0, 3.0, 48.0], data_type='FLOAT')
    th0 = nb.index_switch(shp, [math.pi / 6, math.pi / 2, math.pi / 2, 0.0], data_type='FLOAT')
    count = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY'})
    nb.set(count, 0, K)
    nb.set(count, 1, P)
    idx = nb.index()
    i = nb.math('FLOORED_MODULO', idx, P)
    k = nb.math('FLOOR', nb.div(idx, P))
    nb.next_col()
    # the log zoom: outline k at Size / Zoom * exp(fmod(k du + U, K du)), du = ln(Zoom) / K
    du = nb.div(nb.math('LOGARITHM', g.socket('Zoom'), math.e), nb.math('MAXIMUM', K, 1.0))
    U = nb.mul(nb.mul(_stepped(nb, beat), g.socket('Speed')), du)
    e = nb.math('FLOORED_MODULO', nb.madd(k, du, U), nb.mul(K, du))
    s_k = nb.mul(nb.div(g.socket('Size'), g.socket('Zoom')), nb.math('EXPONENT', e))
    roll = nb.add(nb.mul(nb.mul(_stepped(nb, bar, 2.0), g.socket('Roll')), 2 * math.pi),
                  nb.mul(kick, g.socket('Kick Roll')))
    th = nb.add(nb.mul(nb.div(i, P), 2 * math.pi), roll)
    seg = nb.div(2 * math.pi, Ns)
    loc = nb.sub(nb.math('FLOORED_MODULO', nb.sub(th, nb.add(th0, roll)), seg), nb.div(math.pi, Ns))
    rp = nb.div(nb.math('COSINE', nb.div(math.pi, Ns)), nb.math('COSINE', loc))     # the polygon round its centre
    nb.next_col()
    band = _mirror_band(nb, g, nb.add(nb.div(nb.sub(th, roll), 2 * math.pi), 0.25))
    lvl = C.spec_at(src, C.frame, band)
    lvl = nb.math('POWER', nb.math('MAXIMUM', lvl, 0.0), g.socket('Curve'))
    rad = nb.mul(nb.mul(nb.mul(s_k, rp), nb.madd(nb.math('MINIMUM', lvl, 1.3), g.socket('Spectrum'), 1.0)),
                 nb.madd(g.socket('Kick'), kick, 1.0))
    pos = nb.xyz(nb.mul(rad, nb.math('COSINE', th)), 0.0, nb.mul(rad, nb.math('SINE', th)))
    pts = nb.node('GeometryNodePoints', {'Count': count.outputs[0], 'Position': pos, 'Radius': 0.01})
    depth = nb.div(e, nb.math('MAXIMUM', nb.mul(K, du), 1e-4))                    # 0 the smallest .. 1 the biggest
    glow = nb.map_range(depth, 0.0, 0.3, 0.15, 1.0)
    geo = _store_all(nb, pts.outputs[0], nb.add(nb.madd(kick, 0.3, lvl), nb.mul(drop, 0.25)),
                     nb.sub(1.0, depth), nb.div(band, 63.0), kick)
    geo = nb.store(geo, 'mx_glow', glow)
    alt = nb.switch('FLOAT', nb.compare('EQUAL', nb.math('FLOORED_MODULO', k, 2.0), 1.0), 1.0, 0.6)
    geo = nb.store(geo, 'mx_th', nb.mul(g.socket('Thickness'), alt))
    nb.next_col()
    p2c = nb.node('GeometryNodePointsToCurves', {'Points': geo, 'Curve Group ID': nb.float_to_int(k), 'Weight': i})
    out = _tubes(nb, g, p2c.outputs[0], cyclic=True)
    nb.link(out, g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'Shape', 'Hexagon')
    t['mx_version'] = V26_VERSION
    return t


# ------------------------------------------------------------------------------------ MX Mandala (CGMatter)
RINGS = ((1.0, 1.0, 0.0), (0.68, -1.0, 0.7), (0.4, 1.0, 1.9), (0.16, -1.0, 2.6))   # radius share, direction, phase


def build_mandala():
    t = new_tree('MX Mandala')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source')
    g.inp('React To', 'MENU', key='React', description='The channel that breathes the mandala out')
    g.panel('Spirals')
    g.inp('Spirals', 'INT', 16, 3, 64, description='Spirals round the outer ring (then 3/4, 1/2 of them and 3 in the '
          'middle: CGMatter 16, 12, 8, 3)')
    g.inp('Radius', 'FLOAT', 2.0, 0.0, 50.0, subtype='DISTANCE')
    g.inp('Turns', 'FLOAT', 3.0, 0.25, 12.0, description='Turns of each spiral')
    g.inp('Points', 'INT', 120, 8, 1024, description='Points along each spiral')
    g.inp('Min Length', 'FLOAT', 0.22, 0.0, 1.0, subtype='FACTOR', key='Min',
          description='How much of a spiral stays drawn when its band is quiet')
    g.inp('Wave', 'FLOAT', 0.35, 0.0, 1.0, subtype='FACTOR', description='A wave of growth running round the rings '
          '(the motion that isn\'t the music) against the bands')
    g.inp('Curve', 'FLOAT', 1.3, 0.25, 6.0)
    g.panel('Motion')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.25, -8.0, 8.0, key='Spin', description='Each spiral turning round itself '
          '(rings alternate)')
    g.inp('Ring Turn (turns per bar)', 'FLOAT', 0.02, -4.0, 4.0, key='RingTurn')
    g.inp('Breath', 'FLOAT', 0.1, 0.0, 2.0, description='The hit breathes the rings out (CGMatter: 0.86 -> 1.08)')
    g.panel('Look')
    g.inp('Thickness', 'FLOAT', 0.009, 0.0, 1.0, subtype='DISTANCE', description='Inner rings a little thinner')
    g.inp('Tube Sides', 'INT', 6, 3, 16, key='Sides')
    g.inp('Material', 'MATERIAL')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    kick = C.chan_at_s(react, C.frame)
    hats = C.chan_at('ch_hats', C.frame)
    beat = C.chan_at('ch_beat', C.frame)
    bar = C.chan_at('ch_bar', C.frame)
    n0 = nb.math('MAXIMUM', g.socket('Spirals'), 3.0)
    n1 = nb.math('ROUND', nb.mul(n0, 0.75))
    n2 = nb.math('ROUND', nb.mul(n0, 0.5))
    c0, c1 = n0, nb.add(n0, n1)
    c2 = nb.add(c1, n2)
    S = nb.add(c2, 3.0)
    P = g.socket('Points')
    nb.next_col()
    count = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY'})
    nb.set(count, 0, nb.float_to_int(S))
    nb.set(count, 1, P)
    idx = nb.index()
    p = nb.math('FLOORED_MODULO', idx, P)
    s = nb.math('FLOOR', nb.div(idx, P))
    k = nb.add(nb.add(nb.compare('GREATER_EQUAL', s, c0), nb.compare('GREATER_EQUAL', s, c1)),
               nb.compare('GREATER_EQUAL', s, c2))
    ki = nb.float_to_int(k)
    off = nb.index_switch(ki, [0.0, c0, c1, c2], data_type='FLOAT')
    nk = nb.index_switch(ki, [n0, n1, n2, 3.0], data_type='FLOAT')
    fac = nb.index_switch(ki, [r[0] for r in RINGS], data_type='FLOAT')
    dirk = nb.index_switch(ki, [r[1] for r in RINGS], data_type='FLOAT')
    phk = nb.index_switch(ki, [r[2] for r in RINGS], data_type='FLOAT')
    m = nb.sub(s, off)
    v = nb.div(p, nb.math('MAXIMUM', nb.sub(P, 1.0), 1.0))
    nb.next_col()
    Rk = nb.mul(nb.mul(g.socket('Radius'), fac), nb.madd(g.socket('Breath'), kick, 1.0))
    Er = nb.mul(Rk, nb.math('SINE', nb.div(math.pi, nk)))            # neighbouring spirals just touch
    ring_rot = nb.add(nb.mul(nb.mul(nb.mul(dirk, -1.0), bar), nb.mul(g.socket('RingTurn'), 2 * math.pi)),
                      nb.mul(phk, 0.37))
    phi = nb.add(nb.div(nb.mul(m, 2 * math.pi), nk), ring_rot)
    self_rot = nb.add(nb.mul(nb.mul(dirk, bar), nb.mul(g.socket('Spin'), 2 * math.pi)), phk)
    a = nb.add(nb.mul(nb.mul(v, g.socket('Turns')), 2 * math.pi), self_rot)
    lr = nb.mul(v, Er)
    x = nb.add(nb.mul(Rk, nb.math('COSINE', phi)), nb.mul(lr, nb.math('COSINE', a)))
    z = nb.add(nb.mul(Rk, nb.math('SINE', phi)), nb.mul(lr, nb.math('SINE', a)))
    # the bands: the outer ring the highs, the middle the sub; mirrored round each ring
    mir = nb.sub(1.0, nb.math('ABSOLUTE', nb.sub(nb.mul(nb.div(m, nk), 2.0), 1.0)))
    bnorm = nb.div(nb.add(nb.sub(3.0, k), mir), 4.0)
    band = nb.mul(bnorm, nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.85))
    lvl = C.spec_at(src, C.frame, band)
    lvl = nb.math('POWER', nb.math('MAXIMUM', lvl, 0.0), g.socket('Curve'))
    wavef = nb.map_range(nb.math('SINE', nb.add(nb.add(nb.mul(_stepped(nb, beat), 1.6), nb.mul(phi, 2.0)),
                                                nb.mul(k, 1.3))), -1.0, 1.0, 0.0, 1.0)
    grow = nb.mixf(g.socket('Wave'), nb.math('MINIMUM', lvl, 1.0), wavef)
    trim = nb.madd(grow, nb.sub(1.0, g.socket('Min')), g.socket('Min'))
    keep = nb.compare('LESS_EQUAL', v, trim)
    nb.next_col()
    pts = nb.node('GeometryNodePoints', {'Count': count.outputs[0], 'Position': nb.xyz(x, 0.0, z), 'Radius': 0.01})
    geo = _store_all(nb, pts.outputs[0], nb.add(nb.madd(kick, 0.25, nb.mul(lvl, 0.8)), nb.mul(v, 0.35)),
                     nb.div(k, 3.0), v, kick)
    tip = nb.map_range(nb.sub(trim, v), 0.0, 0.08, 1.8, 1.0)          # the growing tip glows
    geo = nb.store(geo, 'mx_glow', tip)
    geo = nb.store(geo, 'mx_th', nb.mul(nb.mul(g.socket('Thickness'), nb.madd(k, -0.18, 1.0)),
                                        nb.madd(hats, 0.6, 1.0)))
    # (a deletion renumbers the points: which spiral and where along it are kept as attributes first)
    geo = nb.store(nb.store(geo, 'mx_gid', nb.float_to_int(s), data_type='INT'), 'mx_w', p)
    geo = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT', 'mode': 'ALL'},
                  inputs={'Geometry': geo, 'Selection': nb.out(nb.node('FunctionNodeBooleanMath',
                                                                         props={'operation': 'NOT'},
                                                                         inputs={0: keep}))}).outputs[0]
    p2c = nb.node('GeometryNodePointsToCurves', {'Points': geo, 'Curve Group ID': nb.named('mx_gid', 'INT'),
                                                 'Weight': nb.named('mx_w')})
    out = _tubes(nb, g, _drop_ids(nb, p2c.outputs[0]))
    nb.link(out, g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = V26_VERSION
    return t


# ------------------------------------------------------------------------------------ MX Corona (Iago Mota)
def build_corona():
    t = new_tree('MX Corona')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source')
    g.inp('React To', 'MENU', key='React', description='The hits that fire a shell of wisps outward')
    g.panel('Wisps')
    g.inp('Wisps', 'INT', 24000, 100, 400000, description='How many hair-fine wisps fly at once (Iago Mota: '
          'hundreds of thousands)')
    g.inp('Life (s)', 'FLOAT', 0.8, 0.05, 10.0, key='Life', description='How long a wisp flies')
    g.inp('Life Random', 'FLOAT', 0.4, 0.0, 1.0, subtype='FACTOR', key='LifeR')
    g.inp('Radius', 'FLOAT', 1.6, 0.0, 50.0, subtype='DISTANCE', description='The ring they leave from')
    g.inp('Speed', 'FLOAT', 0.7, 0.0, 20.0, description='How fast a wisp leaves the ring (m/s)')
    g.inp('Band Speed', 'FLOAT', 2.6, 0.0, 40.0, description='How much faster a loud band sends its wisps')
    g.inp('Kick Push', 'FLOAT', 0.3, 0.0, 4.0, description='A hit at its birth throws a wisp from further out')
    g.inp('Drag', 'FLOAT', 2.8, 0.0, 20.0, description='How quickly they slow (Iago Mota: 2.8)')
    g.inp('Swirl', 'FLOAT', 0.15, 0.0, 2.0, description='How far the wisps curl sideways as they go')
    g.inp('Spread', 'FLOAT', 0.12, 0.0, 2.0, description='How far they drift out of the ring\'s plane')
    g.inp('Spawn', 'FLOAT', 0.3, 0.0, 1.0, subtype='FACTOR', description='The share that flies when it is quiet (the '
          'energy brings the rest)')
    g.inp('Trail (s)', 'FLOAT', 0.06, 0.0, 1.0, key='Trail', description='How long a wisp\'s streak is')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.panel('Look')
    g.inp('Thickness', 'FLOAT', 0.0035, 0.0, 0.2, subtype='DISTANCE')
    g.inp('Material', 'MATERIAL')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    N = g.socket('Wisps')
    fps = g.socket('FPS')
    seed = g.socket('Seed')
    nb.next_col()
    count = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY'})
    nb.set(count, 0, N)
    nb.set(count, 1, 3)
    idx = nb.index()
    j = nb.math('FLOORED_MODULO', idx, 3.0)                    # 0 the head .. 2 the end of its streak
    i = nb.math('FLOOR', nb.div(idx, 3.0))
    ii = nb.float_to_int(i)
    r1 = _rand(nb, 0.0, 1.0, ii, nb.add(seed, 1.0))
    r2 = _rand(nb, 0.0, 1.0, ii, nb.add(seed, 2.0))
    r3 = _rand(nb, 0.0, 1.0, ii, nb.add(seed, 3.0))
    # Iago's birth-frame trick: a slot's age and generation from the song's time; it carries the music of its birth
    L = nb.mul(g.socket('Life'), nb.madd(nb.sub(r1, 0.5), g.socket('LifeR'), 1.0))
    L = nb.math('MAXIMUM', L, 0.02)
    tsec = nb.div(C.frame, fps)
    u = nb.add(nb.div(tsec, L), r2)
    gen = nb.math('FLOOR', u)
    age = nb.mul(nb.math('FRACT', u), L)
    fb = nb.sub(C.frame, nb.mul(age, fps))
    wn = nb.node('ShaderNodeTexWhiteNoise', props={'noise_dimensions': '4D'},
                 inputs={'Vector': nb.xyz(i, gen, nb.mul(seed, 0.17)), 'W': 0.5})
    th0 = nb.mul(nb.out(wn, 'Value'), 2 * math.pi)
    gate_r = nb.out(nb.node('FunctionNodeSeparateColor', {'Color': nb.out(wn, 'Color')}), 'Green')
    nb.next_col()
    band = _mirror_band(nb, g, nb.add(nb.div(th0, 2 * math.pi), 0.25))
    lvl = C.spec_at(src, fb, band)
    lvl = nb.math('MAXIMUM', lvl, 0.0)
    kb = C.chan_at_s(react, fb)
    eb = C.chan_at('ch_energy', fb)
    alive = nb.compare('LESS_THAN', gate_r, nb.madd(eb, nb.sub(1.0, g.socket('Spawn')), g.socket('Spawn')))
    aj = nb.math('MAXIMUM', nb.sub(age, nb.mul(j, nb.mul(g.socket('Trail'), 0.5))), 0.0)
    D = nb.math('MAXIMUM', g.socket('Drag'), 0.01)
    travel = nb.div(nb.sub(1.0, nb.math('EXPONENT', nb.mul(nb.mul(D, aj), -1.0))), D)
    rad = nb.add(nb.mul(g.socket('Radius'), nb.madd(kb, g.socket('Kick Push'), 1.0)),
                 nb.mul(nb.madd(lvl, g.socket('Band Speed'), g.socket('Speed')), travel))
    q = nb.div(aj, L)
    tb = nb.sub(tsec, age)
    nz = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '2D'},
                 inputs={'Vector': nb.xyz(nb.mul(th0, 6.0), nb.mul(tb, 2.0), 0.0), 'Scale': 1.0, 'Detail': 1.0})
    nzc = nb.node('FunctionNodeSeparateColor', {'Color': nb.out(nz, 'Color')})
    th = nb.add(th0, nb.mul(nb.mul(nb.sub(nb.out(nz, 'Fac'), 0.5), g.socket('Swirl')), q))
    dep = nb.mul(nb.mul(nb.mul(nb.sub(nb.out(nzc, 'Red'), 0.5), g.socket('Spread')), rad), q)
    pos = nb.xyz(nb.mul(rad, nb.math('COSINE', th)), dep, nb.mul(rad, nb.math('SINE', th)))
    nb.next_col()
    qa = nb.div(age, L)
    glow = nb.mul(nb.map_range(qa, 0.0, 0.12, 0.15, 1.0), nb.map_range(qa, 0.3, 1.0, 1.0, 0.08))
    glow = nb.mul(glow, nb.madd(nb.math('POWER', r3, 4.0), 2.2, 0.55))        # a few sparkle
    pts = nb.node('GeometryNodePoints', {'Count': count.outputs[0], 'Position': pos, 'Radius': 0.01})
    geo = _store_all(nb, pts.outputs[0], nb.madd(kb, 0.3, nb.mul(nb.math('MINIMUM', lvl, 1.2), 0.9)), qa,
                     nb.div(band, 63.0), kb)
    geo = nb.store(geo, 'mx_glow', glow)
    geo = nb.store(geo, 'mx_th', nb.mul(g.socket('Thickness'), nb.madd(j, -0.35, 1.0)))
    # (a deletion renumbers the points: which wisp and where along it are kept as attributes first)
    geo = nb.store(nb.store(geo, 'mx_gid', ii, data_type='INT'), 'mx_w', j)
    geo = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT', 'mode': 'ALL'},
                  inputs={'Geometry': geo, 'Selection': nb.out(nb.node('FunctionNodeBooleanMath',
                                                                         props={'operation': 'NOT'},
                                                                         inputs={0: alive}))}).outputs[0]
    p2c = nb.node('GeometryNodePointsToCurves', {'Points': geo, 'Curve Group ID': nb.named('mx_gid', 'INT'),
                                                 'Weight': nb.named('mx_w')})
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 3, 'Radius': 1.0})
    c2m = nb.node('GeometryNodeCurveToMesh', {'Curve': _drop_ids(nb, p2c.outputs[0]),
                                               'Profile Curve': prof.outputs['Curve'],
                                               'Scale': nb.named('mx_th'), 'Fill Caps': False})
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': c2m.outputs[0], 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = V26_VERSION
    return t


# ------------------------------------------------------------------------------------ MX Aurora (XVNI)
def _aurora_ribbon(nb, g, C, src, wsrc, lvl_of, beat, phase, dist, seed_off):
    """One aurora curtain: a grid C x V bent along X, its height and rays by the bands, its hem the waveform."""
    grid = nb.node('GeometryNodeMeshGrid', {'Size X': 1.0, 'Size Y': 1.0, 'Vertices X': g.socket('Columns'),
                                            'Vertices Y': g.socket('Rows')})
    gx, gy, _ = nb.sep(nb.position())
    # u along, v up, kept as attributes: everything after Set Position reads them, not the moved positions
    gr = nb.store(nb.store(grid.outputs['Mesh'], 'mx_u', nb.add(gx, 0.5)), 'mx_v', nb.add(gy, 0.5))
    u, v = nb.named('mx_u'), nb.named('mx_v')
    lvl = lvl_of(u)
    W = nb.add(nb.mul(_stepped(nb, nb.mul(beat, 0.5)), g.socket('Drift')), nb.add(nb.mul(g.socket('Seed'), 0.37),
                                                                                   seed_off))
    n1 = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '2D'},
                 inputs={'Vector': nb.xyz(nb.mul(u, 140.0), nb.mul(W, 3.0), 0.0), 'Scale': 1.0, 'Detail': 3.0})
    rays = nb.math('POWER', nb.map_range(nb.out(n1, 'Fac'), 0.3, 0.75, 0.0, 1.0, interp='SMOOTHSTEP'), 1.5)
    rays = nb.mixf(g.socket('Rays'), 1.0, rays)
    n2 = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '2D'},
                 inputs={'Vector': nb.xyz(nb.mul(u, 7.0), nb.add(W, 11.0), 0.0), 'Scale': 1.0, 'Detail': 1.0})
    fold = nb.madd(nb.map_range(nb.out(n2, 'Fac'), 0.35, 0.7, 0.0, 1.0, interp='SMOOTHSTEP'), 0.7, 0.3)
    hem = nb.mul(nb.map_range(v, 0.0, 0.05, 0.0, 1.0, interp='SMOOTHSTEP'),
                 nb.add(nb.math('POWER', nb.sub(1.0, v), 2.0), nb.mul(nb.math('EXPONENT', nb.mul(v, -14.0)), 1.6)))
    ends = nb.mul(nb.map_range(u, 0.0, 0.12, 0.0, 1.0, interp='SMOOTHSTEP'),
                  nb.map_range(u, 0.88, 1.0, 1.0, 0.0, interp='SMOOTHSTEP'))
    glow = nb.mul(nb.mul(nb.mul(rays, fold), nb.mul(hem, ends)), nb.madd(nb.math('MINIMUM', lvl, 1.2), 1.2, 0.3))
    # the curtain: bent in depth, its hem rising and falling with the waveform, its height by the band
    tw = nb.sub(nb.div(C.frame, g.socket('FPS')), nb.mul(nb.div(g.socket('Window'), 1000.0), nb.sub(1.0, u)))
    wv = C.wave_at(wsrc, tw)
    x = nb.mul(nb.sub(u, 0.5), g.socket('Width'))
    y = nb.add(dist, nb.mul(g.socket('Wobble'), nb.add(nb.math('SINE', nb.add(nb.mul(u, 7.0), phase)),
                                                       nb.mul(nb.math('SINE', nb.add(nb.mul(u, 17.0), phase)),
                                                              0.5))))
    base = nb.add(nb.add(g.socket('Base'), nb.mul(nb.math('SINE', nb.add(nb.mul(u, 5.0), phase)), 0.6)),
                  nb.mul(wv, g.socket('Hem Wave')))
    H = nb.mul(nb.mul(g.socket('Height'), nb.madd(nb.math('MINIMUM', lvl, 1.2), g.socket('Band Height'), 0.6)),
               nb.madd(nb.math('SINE', nb.add(nb.mul(u, 9.0), phase)), 0.25, 0.75))
    z = nb.madd(v, H, base)
    geo = nb.store(gr, 'mx_val', nb.add(nb.mul(nb.math('MINIMUM', lvl, 1.2), nb.madd(v, -0.6, 1.0)), 0.15))
    geo = nb.store(geo, 'mx_age', nb.mul(v, 0.6))
    geo = nb.store(geo, 'mx_kick', 0.0)
    geo = nb.store(geo, 'mx_glow', glow)
    sp = nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Position': nb.xyz(x, y, z)})
    return nb.node('GeometryNodeRemoveAttribute', {'Geometry': sp.outputs[0], 'Name': 'mx_v'}).outputs[0]


def build_aurora():
    t = new_tree('MX Aurora')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum that lifts and lights the curtains')
    g.inp('Wave Source', 'MENU', key='WSource', description='The waveform their hem traces')
    g.panel('Curtains')
    g.inp('Ribbons', 'INT', 2, 1, 2, description='One curtain, or a second one further back')
    g.inp('Columns', 'INT', 180, 8, 1024, description='Along each curtain (a band a column, mirrored: lows in the '
          'middle)')
    g.inp('Rows', 'INT', 16, 2, 128, description='Up each curtain')
    g.inp('Width', 'FLOAT', 30.0, 0.0, 500.0, subtype='DISTANCE')
    g.inp('Distance', 'FLOAT', 12.0, -100.0, 500.0, subtype='DISTANCE', description='How far behind the stage')
    g.inp('Wobble', 'FLOAT', 1.8, 0.0, 50.0, subtype='DISTANCE', description='How much the curtain folds in depth')
    g.inp('Base', 'FLOAT', 1.0, -50.0, 50.0, subtype='DISTANCE', description='The hem\'s height')
    g.inp('Height', 'FLOAT', 7.0, 0.0, 100.0, subtype='DISTANCE')
    g.inp('Band Height', 'FLOAT', 0.7, 0.0, 4.0, description='How much its band lifts each part of the curtain')
    g.inp('Hem Wave', 'FLOAT', 0.6, 0.0, 10.0, subtype='DISTANCE', description='How far the waveform moves the hem')
    g.inp('Window (ms)', 'FLOAT', 220.0, 1.0, 5000.0, key='Window', description='How much of the waveform runs '
          'along the hem')
    g.inp('Rays', 'FLOAT', 0.85, 0.0, 1.0, subtype='FACTOR', description='How sharply the light breaks into rays')
    g.inp('Drift', 'FLOAT', 0.08, 0.0, 2.0, description='How far the rays move on every two beats')
    g.inp('Curve', 'FLOAT', 1.2, 0.25, 6.0)
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.inp('Material', 'MATERIAL')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    from .groups import WAVE_SOURCES
    wsrc = nb.menu_switch(g.socket('WSource'), WAVE_SOURCES)
    beat = C.chan_at('ch_beat', C.frame)

    def lvl_of(u):
        um = nb.math('ABSOLUTE', nb.sub(nb.mul(u, 2.0), 1.0))                 # 0 in the middle .. 1 at the ends
        lv = C.spec_at(src, C.frame, nb.mul(um, nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.85)))
        return nb.math('POWER', nb.math('MAXIMUM', lv, 0.0), g.socket('Curve'))
    nb.next_col()
    a = _aurora_ribbon(nb, g, C, src, wsrc, lvl_of, beat, 0.0, g.socket('Distance'), 0.0)
    nb.next_col()
    b = _aurora_ribbon(nb, g, C, src, wsrc, lvl_of, beat, 2.1, nb.mul(g.socket('Distance'), 1.35), 5.3)
    b = nb.switch('GEOMETRY', nb.compare('GREATER_THAN', g.socket('Ribbons'), 1.5), None, b)
    j = _join(nb, a, b)
    sm = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': j, 'Shade Smooth': True})
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': sm.outputs[0], 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'WSource', 'Mix')
    t['mx_version'] = V26_VERSION
    return t


BUILDERS = {'MX Ripples': build_ripples, 'MX OpArt': build_opart, 'MX AsciiTunnel': build_ascii_tunnel,
            'MX BeadRings': build_bead_rings, 'MX Razor': build_razor, 'MX Mandala': build_mandala,
            'MX Corona': build_corona, 'MX Aurora': build_aurora}
for _b in BUILDERS.values():
    _b.version = V26_VERSION
