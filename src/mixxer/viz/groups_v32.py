"""v32: two more of Ducky 3D's tutorials as visualizers (the Looks in looks_v32.py). Read the baked audio like
groups.py's (MX_DATA_*: plays, scrubs and renders exactly, nothing running at render time) and store mx_val / mx_age /
mx_u / mx_kick / mx_glow, so they wear any Surface; their own surfaces are in surfaces_v32.py. As round 4 taught,
every hit lands in view on its frame: the crackle's ring starts in the middle on the hit, the shards flash where
they are.

  MX CracklePlain  His hard-surface plain made by the shader alone (NOsImPUo1Vk): one flat plane, the plates and
                   their bevelled seams drawn by a Chebychev 'crackle' in its surface (Crackle Plates), the seams
                   glowing orange round the middle and fading out (his spherical gradient). The music: the glow round
                   the middle breathes with the bass, each seam shines with its band as it plays (lows round the
                   middle, highs out at the edge), every hit sends a ring of light out through the seams from the
                   middle and flashes the tops of a new few plates; the plain turns slowly under you
  MX ShardRings    His shattered ring orbit (KyTXFZGgtDM): three concentric ring tubes, radii 1 : 2 : 3, stacked in
                   three layers, each with random faces broken away and the rest given thickness, dark metal; you
                   fly round between the inner and the middle ring (the rings turn round you: his camera's lap on the
                   bars) while each ring clicks round on the beat its own way. The music: every hit pushes the shards
                   out from their tubes and flashes a new few, a sparse few glow with their band (lows on the inner
                   ring, highs on the outer), blue or warm red
"""
import math

from .groups import REACT_CHANNELS, SPEC_SOURCES, Ctx, _join, _menu_default, data_inputs
from .groups_art import _rand
from .groups_v26 import _stepped
from .groups_v29b import _bass_avg, _smooth, _spec_t
from .groups_v31 import _at_frame
from .nodes import NB, Iface, new_tree

V32_VERSION = 1
TAU = 2 * math.pi


def _level(nb, g, C, src, b01):
    """The spectrum's level at a band 0..1 (lows to highs), shaped by Curve."""
    return nb.math('MINIMUM', nb.math('POWER', nb.math('MAXIMUM', _spec_t(nb, C, src, C.frame, nb.mul(
        b01, nb.sub(g.socket('Bands'), 1.0))), 0.0), g.socket('Curve')), 1.3)


def _ring_of_hits(nb, C, react, dist, speed, fps):
    """The hit of dist / speed ago (three frames blurred): a ring born under the hit, running out."""
    fk = nb.sub(C.frame, nb.mul(nb.div(dist, nb.math('MAXIMUM', speed, 0.01)), fps))
    kr = None
    for off, w in ((-1.0, 0.25), (0.0, 0.5), (1.0, 0.25)):
        v = nb.mul(_at_frame(nb, C, react, nb.add(fk, off)), w)
        kr = v if kr is None else nb.add(kr, v)
    return kr


# ------------------------------------------------------------------------------------ MX CracklePlain (Ducky 3D)
def build_crackle_plain():
    t = new_tree('MX CracklePlain')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum in the seams: lows round the middle, highs out at '
          'the edge')
    g.inp('React To', 'MENU', key='React', description='The hits that send a ring of light out through the seams from '
          'the middle and flash a few plates')
    g.panel('Plain')
    g.inp('Size', 'FLOAT', 90.0, 1.0, 2000.0, subtype='DISTANCE', description='The plain across (it fades into the '
          'dark well before its edge)')
    g.inp('Resolution', 'INT', 220, 8, 2000, key='Res', description='Grid points across: the light is smooth between '
          'them (the plates and seams are drawn by the surface)')
    g.inp('Turn (turns per 16 bars)', 'FLOAT', 0.0, -8.0, 8.0, key='Turn', description='The plain turning slowly '
          'under you, on the bars')
    g.panel('Glow')
    g.inp('Glow Radius', 'FLOAT', 6.0, 0.1, 500.0, subtype='DISTANCE', key='GlowR', description='How far out the '
          'seams glow round the middle (his spherical gradient)')
    g.inp('Bass Breath', 'FLOAT', 0.6, 0.0, 10.0, key='Breath', description='How much the bass swells that glow')
    g.inp('Rest', 'FLOAT', 0.5, 0.0, 10.0, description='How bright the glowing seams are when their band is quiet')
    g.inp('Band Glow', 'FLOAT', 1.2, 0.0, 20.0, key='BandGlow', description='How much brighter its band makes a seam '
          '(lows round the middle, highs out at the edge)')
    g.inp('Curve', 'FLOAT', 2.0, 0.25, 8.0, description='Shapes the levels: higher = only the loud bands light up')
    g.inp('Ring', 'FLOAT', 2.5, 0.0, 50.0, description='How bright the ring every hit sends out through the seams '
          '(it starts in the middle on the hit)')
    g.inp('Ring Speed', 'FLOAT', 14.0, 0.5, 500.0, key='RingSpeed', description='How fast that ring runs out (m/s)')
    g.inp('Ring Reach', 'FLOAT', 28.0, 1.0, 1000.0, subtype='DISTANCE', key='Reach', description='How far out the '
          'ring is seen before it fades')
    g.inp('Kick Plates', 'FLOAT', 0.05, 0.0, 1.0, subtype='FACTOR', key='KickPlates', description='The share of '
          'plates whose tops flash on a hit (a new few each time; the surface draws them)')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow', description='How much brighter it all is in the drop '
          '(and more plates flash)')
    g.inp('Fade (m)', 'FLOAT', 30.0, 0.5, 1000.0, subtype='DISTANCE', key='Fade', description='How far out the light '
          'fades into the dark')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The plain (Crackle Plates surface: the plates, the seams and their '
          'glow)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    fps = g.socket('FPS')
    res = g.socket('Res')
    S = g.socket('Size')
    gn = nb.node('GeometryNodeMeshGrid', {'Size X': S, 'Size Y': S, 'Vertices X': res, 'Vertices Y': res})
    # (the plain's own coordinates, before it turns: the surface draws its plates on them, so they turn with it)
    geo = nb.store(gn.outputs['Mesh'], 'mx_pos', nb.position(), data_type='FLOAT_VECTOR')
    nb.next_col()
    x, y, _z = nb.sep(nb.position())
    d = nb.math('SQRT', nb.add(nb.mul(x, x), nb.mul(y, y)))
    kick = C.chan_at_s(react, C.frame)
    drop = C.chan_at('ch_drop', C.frame)
    # the glow round the middle: his spherical gradient, breathing with the bass
    R = nb.mul(g.socket('GlowR'), nb.madd(_bass_avg(nb, C), g.socket('Breath'), 1.0))
    centre = nb.math('EXPONENT', nb.div(nb.mul(d, -1.0), nb.math('MAXIMUM', R, 0.01)))
    b01 = nb.clamp(nb.div(d, nb.math('MAXIMUM', nb.mul(g.socket('GlowR'), 3.0), 0.01)), 0.0, 1.0)
    lvl = _level(nb, g, C, src, b01)
    seam = nb.mul(centre, nb.madd(lvl, g.socket('BandGlow'), g.socket('Rest')))
    # every hit: a ring running out from the middle (born there on the hit, in view)
    kr = _ring_of_hits(nb, C, react, d, g.socket('RingSpeed'), fps)
    ring = nb.mul(nb.mul(nb.math('MINIMUM', kr, 1.5), g.socket('Ring')),
                  nb.math('EXPONENT', nb.div(nb.mul(d, -1.0), g.socket('Reach'))))
    fade = nb.math('EXPONENT', nb.div(nb.mul(d, -1.0), g.socket('Fade')))
    light = nb.mul(nb.mul(nb.add(seam, ring), nb.madd(drop, g.socket('DropGlow'), 1.0)), fade)
    strike = nb.math('FLOOR', C.chan_at('ch_kick_acc', C.frame))
    share = nb.mul(g.socket('KickPlates'), nb.madd(drop, 0.8, 1.0))
    for nm, v in (('mx_glow', light), ('mx_val', nb.clamp(nb.madd(lvl, 0.7, nb.mul(kick, 0.5)), 0.0, 1.5)),
                  ('mx_age', 0.0), ('mx_u', b01), ('mx_kick', nb.mul(nb.math('MINIMUM', kick, 1.5), fade)),
                  ('mx_strike', strike), ('mx_share', share), ('mx_ring', nb.mul(ring, fade))):
        geo = nb.store(geo, nm, v)
    nb.next_col()
    # the plain turning slowly under you on the bars
    ang = nb.mul(nb.mul(_smooth(nb, C, 'ch_bar'), nb.div(g.socket('Turn'), 16.0)), TAU)
    ca, sa = nb.math('COSINE', ang), nb.math('SINE', ang)
    px, py, pz = nb.sep(nb.position())
    geo = nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Position': nb.xyz(
        nb.sub(nb.mul(px, ca), nb.mul(py, sa)), nb.madd(px, sa, nb.mul(py, ca)), pz)}).outputs[0]
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = V32_VERSION
    return t


# ------------------------------------------------------------------------------------ MX ShardRings (Ducky 3D)
def build_shard_rings():
    t = new_tree('MX ShardRings')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum in the lit shards: lows on the inner ring, highs '
          'on the outer')
    g.inp('React To', 'MENU', key='React', description='The hits that push the shards out and flash a new few')
    g.panel('Rings')
    g.inp('Rings', 'INT', 3, 1, 12, description='Concentric rings (his three)')
    g.inp('Ring Spacing', 'FLOAT', 3.0, 0.1, 100.0, subtype='DISTANCE', key='Spacing', description='The rings at 1, '
          '2, 3 ... times this (his radii 3, 6, 9)')
    g.inp('Tube', 'FLOAT', 0.85, 0.01, 20.0, subtype='DISTANCE', description="A ring's tube radius")
    g.inp('Ring Segments', 'INT', 45, 3, 1000, key='Segs', description='Faces round a ring (his Curve Circle at 45)')
    g.inp('Tube Segments', 'INT', 32, 3, 256, key='TubeSegs', description='Faces round the tube (his profile at 32)')
    g.inp('Keep', 'FLOAT', 0.6, 0.0, 1.0, subtype='FACTOR', description='The share of each tube left (the rest '
          'broken away at random)')
    g.inp('Thickness', 'FLOAT', 0.12, 0.0, 5.0, subtype='DISTANCE', description='The shards\' thickness (his '
          'Solidify)')
    g.inp('Shard Size', 'FLOAT', 0.94, 0.05, 1.0, subtype='FACTOR', key='ShardScale', description='Each shard\'s '
          'size against its face (1: no gaps between them)')
    g.inp('Layers', 'INT', 3, 1, 9, description='Stacked copies of the rings, above and below, each broken its own '
          'way')
    g.inp('Layer Gap', 'FLOAT', 2.4, 0.0, 100.0, subtype='DISTANCE', key='LayerGap', description='From one layer to '
          'the next')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.panel('Orbit')
    g.inp('Orbit Radius', 'FLOAT', 4.5, 0.0, 100.0, subtype='DISTANCE', key='OrbitR', description='Where you fly '
          'round: between the inner and the middle ring (the rings are centred this far to your left)')
    g.inp('Bars per Lap', 'FLOAT', 16.0, 0.25, 512.0, key='Lap', description='Bars for one lap round the rings (his '
          'camera rig turning: the rings turn round you)')
    g.inp('Ring Step', 'FLOAT', 6.0, -180.0, 180.0, key='Step', description='Degrees the inner ring clicks round on '
          'every beat (the next ones the other way, further)')
    g.inp('Step Ease', 'FLOAT', 3.0, 1.0, 8.0, key='StepEase', description='1: an even turn; higher: a click on each '
          'beat, then a hold')
    g.panel('Music')
    g.inp('Kick Push', 'FLOAT', 0.3, -5.0, 5.0, subtype='DISTANCE', key='Push', description='How far a hit pushes the '
          'shards out from their tubes')
    g.inp('Lit Shards', 'FLOAT', 0.06, 0.0, 1.0, subtype='FACTOR', key='Lit', description='The share of shards '
          'glowing with their band')
    g.inp('Warm', 'FLOAT', 0.35, 0.0, 1.0, subtype='FACTOR', description='The share of the glowing shards that are '
          'warm (the surface\'s Fire colour; the rest its Accent)')
    g.inp('Rest', 'FLOAT', 0.2, 0.0, 10.0, description='How bright a lit shard is when its band is quiet')
    g.inp('Band Glow', 'FLOAT', 2.0, 0.0, 20.0, key='BandGlow', description='How much brighter its band makes it')
    g.inp('Curve', 'FLOAT', 2.0, 0.25, 8.0, description='Shapes the levels: higher = only the loud bands light up')
    g.inp('Kick Shards', 'FLOAT', 0.06, 0.0, 1.0, subtype='FACTOR', key='KickShards', description='The share of '
          'shards a hit flashes (a new few each time)')
    g.inp('Kick Glow', 'FLOAT', 3.0, 0.0, 50.0, key='KickGlow', description='How bright they flash')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow', description='How much brighter in the drop (and more '
          'of them flash)')
    g.inp('Fade (m)', 'FLOAT', 40.0, 0.5, 1000.0, subtype='DISTANCE', key='Fade', description='How quickly the far '
          'shards fade into the dark')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The shards (Wavy Tiles surface: dark glossy metal, the lit ones blue '
          'or warm by mx_alt)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    seed = g.socket('Seed')
    rings, layers = g.socket('Rings'), g.socket('Layers')
    sp = nb.math('MAXIMUM', g.socket('Spacing'), 0.01)
    lg = nb.math('MAXIMUM', g.socket('LayerGap'), 0.001)
    half = nb.mul(nb.sub(layers, 1.0), 0.5)
    # ---- the rings: one circle per ring and layer (a point each), scaled to its radius and lifted to its layer,
    # then a tube swept along them (his Curve Circles > Curve to Mesh, circle profile)
    cnt = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY'})
    nb.set(cnt, 0, rings)
    nb.set(cnt, 1, layers)
    line = nb.node('GeometryNodeMeshLine', {'Count': cnt.outputs[0]})
    idx = nb.index()
    ri = nb.math('FLOORED_MODULO', idx, rings)
    lj = nb.math('FLOOR', nb.div(idx, nb.math('MAXIMUM', rings, 1.0)))
    pts = nb.node('GeometryNodeMeshToPoints', {'Mesh': line.outputs[0]}).outputs[0]
    pts = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Position': nb.xyz(
        0.0, 0.0, nb.mul(nb.sub(lj, half), lg))}).outputs[0]
    r_i = nb.mul(nb.add(ri, 1.0), sp)
    circ = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': g.socket('Segs'), 'Radius': 1.0})
    inst = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': circ.outputs['Curve'],
                                                    'Scale': nb.xyz(r_i, r_i, 1.0)}).outputs[0]
    curves = nb.node('GeometryNodeRealizeInstances', {'Geometry': inst}).outputs[0]
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': g.socket('TubeSegs'),
                                                        'Radius': g.socket('Tube')})
    mesh = nb.node('GeometryNodeCurveToMesh', {'Curve': curves, 'Profile Curve': prof.outputs['Curve']}).outputs[0]
    nb.next_col()

    # each face's ring and layer, from where it is (the tube is thinner than half the spacing)
    def ring_of(pos):
        px, py, pz = nb.sep(pos)
        rxy = nb.math('SQRT', nb.add(nb.mul(px, px), nb.mul(py, py)))
        i = nb.clamp(nb.sub(nb.math('ROUND', nb.div(rxy, sp)), 1.0), 0.0, nb.sub(rings, 1.0))
        j = nb.clamp(nb.math('ROUND', nb.add(nb.div(pz, lg), half)), 0.0, nb.sub(layers, 1.0))
        return i, j, px, py, pz, rxy
    fi, fj, _a, _b, _c, _d = ring_of(nb.position())
    rid = nb.madd(fj, rings, fi)
    # his Random Boolean: each ring and layer broken its own way; the shards (what is left joined) numbered
    gone = nb.compare('GREATER_THAN', _rand(nb, 0.0, 1.0, None, nb.float_to_int(nb.madd(rid, 17.0, seed))),
                      g.socket('Keep'))
    mesh = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'FACE', 'mode': 'ALL'},
                   inputs={'Geometry': mesh, 'Selection': gone}).outputs[0]
    # every face left a shard of its own (what is left of a tube is mostly one piece: lit or pushed as one, the
    # whole ring would glow or jump), a hair apart
    mesh = nb.node('GeometryNodeSplitEdges', {'Mesh': mesh}).outputs[0]
    mesh = nb.node('GeometryNodeScaleElements', props={'domain': 'FACE'},
                   inputs={'Geometry': mesh, 'Scale': g.socket('ShardScale')}).outputs[0]
    mesh = nb.store(mesh, 'mxs_isl', nb.index(), domain='FACE')
    nb.next_col()
    # ---- every shard's light, as the music plays: a sparse few glowing with their band (lows on the inner ring),
    # a new few flashing on each hit, more in the drop; blue or warm
    sid = nb.float_to_int(nb.named('mxs_isl'))
    kick = C.chan_at_s(react, C.frame)
    drop = C.chan_at('ch_drop', C.frame)
    b01 = nb.div(fi, nb.math('MAXIMUM', nb.sub(rings, 1.0), 1.0))
    lvl = _level(nb, g, C, src, b01)
    lit = nb.compare('LESS_THAN', _rand(nb, 0.0, 1.0, sid, nb.add(seed, 3)), g.socket('Lit'))
    warm = nb.compare('LESS_THAN', _rand(nb, 0.0, 1.0, sid, nb.add(seed, 4)), g.socket('Warm'))
    strike = nb.float_to_int(nb.math('FLOOR', C.chan_at('ch_kick_acc', C.frame)))
    kset = nb.compare('LESS_THAN', _rand(nb, 0.0, 1.0, sid, nb.add(strike, nb.add(seed, 101))),
                      nb.mul(g.socket('KickShards'), nb.madd(drop, 0.8, 1.0)))
    light = nb.add(nb.mul(lit, nb.madd(lvl, g.socket('BandGlow'), g.socket('Rest'))),
                   nb.mul(nb.mul(kset, nb.math('MINIMUM', kick, 1.5)), g.socket('KickGlow')))
    light = nb.mul(light, nb.madd(drop, g.socket('DropGlow'), 1.0))
    for nm, v in (('mx_glow', light), ('mx_val', nb.clamp(nb.madd(lvl, 0.7, nb.mul(kick, 0.5)), 0.0, 1.5)),
                  ('mx_age', 0.0), ('mx_u', b01), ('mx_kick', nb.mul(kick, kset)), ('mx_alt', warm),
                  ('mx_part', nb.math('MAXIMUM', lit, kset))):
        mesh = nb.store(mesh, nm, v, domain='FACE')
    # the thickness (his Solidify): each shard raised off the tube, its own face kept under it
    base = nb.node('GeometryNodeFlipFaces', {'Mesh': mesh}).outputs[0]
    top = nb.node('GeometryNodeExtrudeMesh', props={'mode': 'FACES'},
                  inputs={'Mesh': mesh, 'Individual': True, 'Offset Scale': g.socket('Thickness')}).outputs['Mesh']
    geo = _join(nb, top, base)
    nb.next_col()
    # ---- the motion: every hit pushes the shards out from their tube (each by its own share); each ring clicks
    # round on the beat its own way; the whole set turns round you on the bars (you fly round between the rings)
    pi_, pj, px, py, pz, rxy = ring_of(nb.position())
    rr = nb.mul(nb.add(pi_, 1.0), sp)
    inv = nb.div(1.0, nb.math('MAXIMUM', rxy, 0.001))
    cx, cy = nb.mul(nb.mul(px, inv), rr), nb.mul(nb.mul(py, inv), rr)
    cz = nb.mul(nb.sub(pj, half), lg)
    out = nb.vmath('NORMALIZE', nb.xyz(nb.sub(px, cx), nb.sub(py, cy), nb.sub(pz, cz)))
    share = _rand(nb, 0.35, 1.0, nb.float_to_int(nb.named('mxs_isl')), nb.add(seed, 9))
    kr = _at_frame(nb, C, react, C.frame)
    push = nb.mul(nb.mul(nb.math('MINIMUM', kr, 1.5), g.socket('Push')), share)
    geo = nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Offset': nb.vmath('SCALE', out, scale=push)}).outputs[0]
    beat = _smooth(nb, C, 'ch_beat')
    dirn = nb.sub(1.0, nb.mul(nb.math('FLOORED_MODULO', pi_, 2.0), 2.0))
    step = nb.mul(nb.mul(nb.mul(g.socket('Step'), math.pi / 180.0), nb.madd(pi_, 0.5, 1.0)), dirn)
    orbit = nb.mul(nb.div(_smooth(nb, C, 'ch_bar'), nb.math('MAXIMUM', g.socket('Lap'), 0.01)), -TAU)
    ang = nb.add(orbit, nb.mul(_stepped(nb, beat, g.socket('StepEase')), step))
    ca, sa = nb.math('COSINE', ang), nb.math('SINE', ang)
    qx, qy, qz = nb.sep(nb.position())
    geo = nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Position': nb.xyz(
        nb.sub(nb.sub(nb.mul(qx, ca), nb.mul(qy, sa)), g.socket('OrbitR')), nb.madd(qx, sa, nb.mul(qy, ca)),
        qz)}).outputs[0]
    # (the far shards fading into the dark, from you)
    fx, fy, fz = nb.sep(nb.position())
    dist = nb.math('SQRT', nb.add(nb.add(nb.mul(fx, fx), nb.mul(fy, fy)), nb.mul(fz, fz)))
    geo = nb.store(geo, 'mx_glow', nb.mul(nb.named('mx_glow'), nb.math('EXPONENT', nb.div(
        nb.mul(dist, -1.0), g.socket('Fade')))), domain='FACE')
    geo = nb.node('GeometryNodeRemoveAttribute', {'Geometry': geo, 'Name': 'mxs_isl'}).outputs[0]
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = V32_VERSION
    return t


BUILDERS = {'MX CracklePlain': build_crackle_plain, 'MX ShardRings': build_shard_rings}
for _b in BUILDERS.values():
    _b.version = V32_VERSION
