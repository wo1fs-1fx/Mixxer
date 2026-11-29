"""v43: Fusion Blends (round 15: "blend the techniques learned from the 2 rather than just doing the 2 over the top of
each other") - the geometry the blends need, as geometry-node visualizers. Each reads the baked audio like
groups.py's (MX_DATA_*: plays, scrubs and renders exactly, nothing running at render time) and stores mx_val / mx_age /
mx_u / mx_kick / mx_glow, so it wears any Surface.

  MX HopfCorona  Corona Burst's wisps thrown along Halo's world: Iago Mota's hair-fine wisps (each born carrying the
                 music of its birth frame, flung off on the kick, slowing by drag, a streak behind it) fly not out of a
                 ring but along the fibres of the Hopf fibration - the circles that fill the 3-sphere, every two of
                 them linked once - seen through stereographic projection as linked circles lying on nested tori, as
                 Halo's shells are; each torus one band of the spectrum (the inmost the lows), the kick throwing them
                 hardest round the inner tori, the whole fibration turning slowly through the fourth direction
  MX GuillocheDial  Core Ring's ripple on Guilloche's dial: a disc under the Core Ring's circuit (a polar grid from
                 the chip out past the outer ring) carrying the light the Core Ring's wires carry - the point S of the
                 way out showing the music of Travel x S^Burst beats back, the band by how far out (lows inside), every
                 hit a ring of light rippling out - for the Guilloche surface to engrave and enamel
"""
import math

from .groups import REACT_CHANNELS, SPEC_SOURCES, Ctx, _menu_default, data_inputs
from .groups_art import _rand, _store_all
from .groups_v26 import _drop_ids, _fpb
from .groups_v28b import _lerp_at
from .nodes import NB, Iface, new_tree

V43_VERSION = 1
TAU = 2.0 * math.pi


# ------------------------------------------------------------------------------------ MX HopfCorona
def build_hopf_corona():
    t = new_tree('MX HopfCorona')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum: each torus one band, the inmost the lows')
    g.inp('React To', 'MENU', key='React', description='The hits that throw the wisps along their circles')
    g.panel('Wisps')
    g.inp('Wisps', 'INT', 30000, 100, 400000, description='Hair-fine wisps flying at once')
    g.inp('Life (s)', 'FLOAT', 1.1, 0.05, 10.0, key='Life', description='How long a wisp flies')
    g.inp('Life Random', 'FLOAT', 0.4, 0.0, 1.0, subtype='FACTOR', key='LifeR')
    g.inp('Tori', 'INT', 8, 1, 32, description='Nested tori the circles lie on (Halo: eight shells)')
    g.inp('Inner', 'FLOAT', 0.18, 0.01, 1.5, description='The inmost torus (its angle in the 3-sphere: small = a thin '
          'ring round the core circle)')
    g.inp('Outer', 'FLOAT', 1.2, 0.02, 1.55, description='The outmost torus (toward pi / 2 the tori open out into the '
          'axis through the middle)')
    g.inp('Size', 'FLOAT', 1.6, 0.05, 50.0, subtype='DISTANCE', description='The core circle\'s radius')
    g.inp('Speed', 'FLOAT', 0.7, 0.0, 30.0, description='How fast a wisp runs round its circle (radians a second, '
          'slowing by drag)')
    g.inp('Band Speed', 'FLOAT', 3.5, 0.0, 60.0, description='How much faster a loud band sends its wisps')
    g.inp('Kick Push', 'FLOAT', 1.0, 0.0, 8.0, description='How much harder a hit at its birth throws a wisp (the '
          'inner tori most)')
    g.inp('Drag', 'FLOAT', 2.2, 0.0, 20.0, description='How quickly they slow (Iago Mota: 2.8)')
    g.inp('Spawn', 'FLOAT', 0.3, 0.0, 1.0, subtype='FACTOR', description='The share that flies when it is quiet (the '
          'energy brings the rest)')
    g.inp('Trail (s)', 'FLOAT', 0.08, 0.0, 1.0, key='Trail', description='How long a wisp\'s streak is')
    g.inp('Turn (turns per bar)', 'FLOAT', 0.02, -2.0, 2.0, key='Turn', description='The fibration turning through the '
          'fourth direction (Halo\'s turn): the circles slide and swell as it goes')
    g.inp('Tilt', 'FLOAT', 1.1, -3.2, 3.2, subtype='ANGLE', description='The core circle tilted from facing the camera '
          '(0: looking down the axis through the tori)')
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
    j = nb.math('FLOORED_MODULO', idx, 3.0)                      # 0 the head .. 2 the end of its streak
    i = nb.math('FLOOR', nb.div(idx, 3.0))
    ii = nb.float_to_int(i)
    r1 = _rand(nb, 0.0, 1.0, ii, nb.add(seed, 1.0))
    r2 = _rand(nb, 0.0, 1.0, ii, nb.add(seed, 2.0))
    r3 = _rand(nb, 0.0, 1.0, ii, nb.add(seed, 3.0))
    r4 = _rand(nb, 0.0, 1.0, ii, nb.add(seed, 4.0))
    # (Iago's birth-frame trick, as the Corona: a slot's age and generation from the song's time; it carries the music
    # of its birth)
    L = nb.math('MAXIMUM', nb.mul(g.socket('Life'), nb.madd(nb.sub(r1, 0.5), g.socket('LifeR'), 1.0)), 0.02)
    tsec = nb.div(C.frame, fps)
    u = nb.add(nb.div(tsec, L), r2)
    gen = nb.math('FLOOR', u)
    age = nb.mul(nb.math('FRACT', u), L)
    fb = nb.sub(C.frame, nb.mul(age, fps))
    wn = nb.node('ShaderNodeTexWhiteNoise', props={'noise_dimensions': '4D'},
                 inputs={'Vector': nb.xyz(i, gen, nb.mul(seed, 0.17)), 'W': 0.5})
    t0 = nb.mul(nb.out(wn, 'Value'), TAU)                          # (where on its circle it is born)
    gate_r = nb.out(nb.node('FunctionNodeSeparateColor', {'Color': nb.out(wn, 'Color')}), 'Green')
    nb.next_col()
    # its torus (one band each, the inmost the lows) and its circle on it
    T = nb.math('MAXIMUM', g.socket('Tori'), 1.0)
    kt = nb.math('MINIMUM', nb.math('FLOOR', nb.mul(r3, T)), nb.sub(T, 1.0))
    k01 = nb.div(nb.add(kt, 0.5), T)
    eta = nb.mixf(k01, g.socket('Inner'), g.socket('Outer'))
    cph = nb.mul(r4, TAU)                                          # (which circle: the torus's angle between them)
    band = nb.mul(k01, nb.sub(g.socket('Bands'), 1.0))
    lvl = nb.math('MAXIMUM', C.spec_at(src, fb, band), 0.0)
    kb = C.chan_at_s(react, fb)
    eb = C.chan_at('ch_energy', fb)
    alive = nb.compare('LESS_THAN', gate_r, nb.madd(eb, nb.sub(1.0, g.socket('Spawn')), g.socket('Spawn')))
    aj = nb.math('MAXIMUM', nb.sub(age, nb.mul(j, nb.mul(g.socket('Trail'), 0.5))), 0.0)
    D = nb.math('MAXIMUM', g.socket('Drag'), 0.01)
    gone = nb.div(nb.sub(1.0, nb.math('EXPONENT', nb.mul(nb.mul(D, aj), -1.0))), D)
    push = nb.madd(nb.mul(kb, g.socket('Kick Push')), nb.sub(1.4, k01), 1.0)
    tt = nb.add(t0, nb.mul(nb.mul(nb.madd(lvl, g.socket('Band Speed'), g.socket('Speed')), push), gone))
    nb.next_col()
    # the point on the 3-sphere: (cos eta e^(i(c + t)), sin eta e^(i t)), turned through the fourth direction, then
    # projected from the pole (0, 0, 0, 1) to space
    ce, se = nb.math('COSINE', eta), nb.math('SINE', eta)
    a1 = nb.add(cph, tt)
    x1, x2 = nb.mul(ce, nb.math('COSINE', a1)), nb.mul(ce, nb.math('SINE', a1))
    x3, x4 = nb.mul(se, nb.math('COSINE', tt)), nb.mul(se, nb.math('SINE', tt))
    # (the turn through the fourth direction in the plane of x3 and x4: the core circle (x1, x2) stays where it is, so
    # the fibration stays round the middle of the frame while its tori swell and slide along the axis)
    phi = nb.mul(nb.mul(C.chan_at('ch_bar', C.frame), g.socket('Turn')), TAU)
    cp, sp = nb.math('COSINE', phi), nb.math('SINE', phi)
    y3 = nb.sub(nb.mul(x3, cp), nb.mul(x4, sp))
    y4 = nb.madd(x3, sp, nb.mul(x4, cp))
    den = nb.math('MAXIMUM', nb.sub(1.0, y4), 0.06)
    s_ = nb.div(g.socket('Size'), den)
    # (seen at a slant: the core circle tilted 'Tilt' from facing the camera, so the tori read as shells round it and
    # their linked circles cross in front of each other)
    tl = g.socket('Tilt')
    ct_, st_ = nb.math('COSINE', tl), nb.math('SINE', tl)
    qx_, qy_, qz_ = nb.mul(x1, s_), nb.mul(x2, s_), nb.mul(y3, s_)
    pos = nb.xyz(qx_, nb.sub(nb.mul(qz_, ct_), nb.mul(qy_, st_)), nb.madd(qz_, st_, nb.mul(qy_, ct_)))
    near_pole = nb.map_range(nb.sub(1.0, y4), 0.06, 0.3, 0.0, 1.0, interp='SMOOTHSTEP')
    nb.next_col()
    qa = nb.div(age, L)
    glow = nb.mul(nb.map_range(qa, 0.0, 0.12, 0.15, 1.0), nb.map_range(qa, 0.3, 1.0, 1.0, 0.08))
    glow = nb.mul(nb.mul(glow, nb.madd(nb.math('POWER', r1, 4.0), 2.2, 0.55)), near_pole)
    pts = nb.node('GeometryNodePoints', {'Count': count.outputs[0], 'Position': pos, 'Radius': 0.01})
    geo = _store_all(nb, pts.outputs[0], nb.madd(kb, 0.3, nb.mul(nb.math('MINIMUM', lvl, 1.2), 0.9)), qa, k01, kb)
    geo = nb.store(geo, 'mx_glow', glow)
    geo = nb.store(geo, 'mx_th', nb.mul(g.socket('Thickness'), nb.madd(j, -0.35, 1.0)))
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
    t['mx_version'] = V43_VERSION
    return t


# ------------------------------------------------------------------------------------ MX GuillocheDial
def build_guilloche_dial():
    t = new_tree('MX GuillocheDial')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum: the band by how far out (lows inside)')
    g.inp('React To', 'MENU', key='React', description='The hits that ripple out across the dial')
    g.panel('Dial')
    g.inp('Inner', 'FLOAT', 1.3, 0.0, 50.0, subtype='DISTANCE', description='Where the dial starts (under the chip)')
    g.inp('Outer', 'FLOAT', 9.6, 0.1, 100.0, subtype='DISTANCE', description='Where it ends')
    g.inp('Rings', 'INT', 96, 2, 1000, description='Grid rings out (the light is smooth across them)')
    g.inp('Segments', 'INT', 384, 8, 4000, description='Grid points round')
    g.inp('Depth', 'FLOAT', -0.03, -10.0, 10.0, subtype='DISTANCE', description='How far under the circuit it lies')
    g.panel('Light')
    g.inp('Travel (beats)', 'FLOAT', 1.5, 0.05, 16.0, key='Travel', description="How long a hit's ripple takes to "
          "reach the edge (the Core Ring's Travel)")
    g.inp('Burst', 'FLOAT', 2.0, 0.5, 5.0, description='How hard it bursts out before it slows (the Core Ring\'s)')
    g.inp('Fade', 'FLOAT', 0.6, 0.0, 1.0, subtype='FACTOR', description='How much it dims by the edge')
    g.inp('Kick', 'FLOAT', 1.6, 0.0, 20.0, description='How bright the ripples are')
    g.inp('Band Glow', 'FLOAT', 0.45, 0.0, 20.0, key='BandGlow', description='How bright each ring\'s band is')
    g.inp('Curve', 'FLOAT', 4.0, 0.25, 8.0, description='Shapes the levels: higher = only the peaks')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The dial (Guilloche surface: engine-turned, enamelled)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    fpb = _fpb(nb, C)
    nb.next_col()
    one = nb.node('FunctionNodeIntegerMath', props={'operation': 'ADD'})
    nb.set(one, 0, g.socket('Segments'))
    nb.set(one, 1, 1)
    grid = nb.node('GeometryNodeMeshGrid', {'Size X': 1.0, 'Size Y': 1.0, 'Vertices X': one.outputs[0],
                                            'Vertices Y': g.socket('Rings')}).outputs[0]
    gx, gy, _gz = nb.sep(nb.position())
    u, v = nb.add(gx, 0.5), nb.add(gy, 0.5)
    r = nb.mixf(v, g.socket('Inner'), g.socket('Outer'))
    th = nb.mul(u, TAU)
    # (how far out, kept before the grid is bent round: read after it, the position is the disc's own)
    grid = nb.store(grid, 'mxd_s', v)
    grid = nb.node('GeometryNodeSetPosition', {'Geometry': grid, 'Position': nb.xyz(
        nb.mul(r, nb.math('COSINE', th)), nb.mul(r, nb.math('SINE', th)), g.socket('Depth'))}).outputs[0]
    nb.next_col()
    # (the Core Ring's light along a wire, at this distance out: S shows the music of Travel x S^Burst beats back)
    S = nb.named('mxd_s')
    tau = nb.mul(nb.mul(g.socket('Travel'), fpb), nb.math('POWER', S, g.socket('Burst')))
    f1 = nb.sub(C.frame, tau)
    band = nb.mul(S, nb.sub(g.socket('Bands'), 1.0))
    grid = nb.store(grid, 'mxd_k1', _lerp_at(nb, C, react, f1, sock=True))
    grid = nb.store(grid, 'mxd_lv', nb.math('POWER', nb.math('MAXIMUM', C.spec_at(src, f1, band), 0.0),
                                            g.socket('Curve')))
    grid = nb.store(grid, 'mxd_dr', C.chan_at('ch_drop', f1))
    k1, lvl = nb.named('mxd_k1'), nb.named('mxd_lv')
    hit = nb.mul(k1, g.socket('Kick'))
    fade = nb.sub(1.0, nb.mul(g.socket('Fade'), S))
    data = nb.mul(nb.mul(nb.add(hit, nb.mul(lvl, g.socket('BandGlow'))), fade),
                  nb.madd(nb.named('mxd_dr'), g.socket('DropGlow'), 1.0))
    grid = _store_all(nb, grid, nb.clamp(nb.madd(lvl, 0.25, k1), 0.0, 1.5), 0.0, S, k1)
    grid = nb.store(grid, 'mx_glow', data)
    grid = nb.store(nb.store(grid, 'mx_hit', hit), 'mx_lvl', lvl)
    grid = nb.store(grid, 'mx_rot', nb.mul(C.chan_at('ch_bar', C.frame), TAU / 16.0))   # (the shine: a turn in 16 bars)
    for a in ('mxd_k1', 'mxd_lv', 'mxd_dr', 'mxd_s'):
        grid = nb.node('GeometryNodeRemoveAttribute', {'Geometry': grid, 'Name': a}).outputs[0]
    grid = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': grid, 'Shade Smooth': True}).outputs[0]
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': grid, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = V43_VERSION
    return t


BUILDERS = {'MX HopfCorona': build_hopf_corona, 'MX GuillocheDial': build_guilloche_dial}
for _b in BUILDERS.values():
    _b.version = V43_VERSION
