"""v35 visualizers (geometry nodes), the music read like groups.py's (MX_DATA_*: plays, scrubs and renders exactly,
nothing running at render time) - the artists studied least so far (round 8: "continue studying new presets we havent
adding yet from the artists not fully studied"):

  MX Tesseract    Neb Motion's wire tesseract: a glowing hypercube - sixteen orbs and thirty-two edges - turning
                  through the fourth dimension, its 4D turn stepping on the beat (eased), the kick wrenching it further;
                  each edge its band, the orbs flashing on the hits; a second one nested inside turning the other way
  MX FusionCore   Neb Motion's sci-fi fusion core: a geodesic cage of separate crackled-metal plates round a glowing
                  core, opening like an iris on the kick and the bass (each plate as far as its band is loud), turning
                  on the beat, the plates' rims lit by their bands, the core's plasma breaking into holes on the snare
  MX HairTunnel   Cinematic Cookie's abstract light tunnel: a tube lined with tens of thousands of inward hairs twisted
                  by turbulence, a few with glowing tips, flown down toward a white disc on the beat; every hit races
                  down it as a band of lit tips (the delay line), the bass twisting the hairs
  MX LEDCathedral Eduard_ov's G6: a gothic hall of pointed arches with glowing inner outlines, flown slowly toward a
                  giant LED wall of flat graphics - target rings, nested diamonds, twin rings, the spectrum as bars, a
                  sun, the waveform - changing every bar (every two beats in a drop), spark fountains spraying on the
                  kick
  MX DebrisVortex Eduard_ov's FLAWLESS PLACES vortex: rings of rock debris spinning round a glowing portal, the inner
                  rings faster, the bass pushing them round, every kick lighting the rocks' rims, the portal breathing
  MX Shaft        Max Hay's industrial shaft: flown up an endless rusty shaft - walkways round its walls every level,
                  girders across, pipes up the walls on brackets - toward the bright opening at the top; a cage lamp
                  on every walkway carrying the music up the shaft (the delay line)
  MX Dungeon      XVNI's dungeon walk: a torch-lit stone corridor with a barrel vault and arch ribs, a wet floor,
                  walked down on the beat (a step a beat, the head bobbing), torches on the walls flickering with their
                  band and flaring as a hit runs down the corridor
  MX HoloGlobe    CGMatter's hologram network globe: a boiling sphere of lit nodes, a share of its edges drawn and
                  re-rolled on every beat, HUD rings turning round it, every kick a scan sweeping up the globe
"""
import math

from .groups import REACT_CHANNELS, SPEC_SOURCES, WAVE_SOURCES, Ctx, _join, _menu_default, data_inputs
from .groups_art import _rand, _store_all
from .groups_v26 import _fpb, _mirror_band, _stepped
from .groups_v29b import _at_t, _bass_avg, _flight_inputs, _hits, _imul, _keep, _light_inputs, _moment, _smooth, \
    _spec_t, _travel
from .nodes import NB, Iface, new_tree

V35_VERSION = 1
# v36 (round 9): groups changed since, at their own versions (the rest stay at V35_VERSION)
V35_CHANGED = {'MX HairTunnel': 3, 'MX Tesseract': 2}     # (v37: HairTunnel 3 - its Disc Light)
TAU = 2 * math.pi


def _menus(nb, g):
    return (nb.menu_switch(g.socket('Source'), SPEC_SOURCES), nb.menu_switch(g.socket('React'), REACT_CHANNELS),
            nb.menu_switch(g.socket('WSource'), WAVE_SOURCES))


def _defaults(g, t):
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'WSource', 'Mix')
    t['mx_version'] = V35_CHANGED.get(t.name, V35_VERSION)


# ------------------------------------------------------------------------------------ v36: a winding flight
def _wind_path(nb, s, A, B, lam):
    """The winding path s metres along: its sideways X (two swings), its height Z, and their slopes."""
    k1 = nb.div(TAU, nb.math('MAXIMUM', lam, 1.0))
    k2, k3 = nb.div(k1, 0.6), nb.div(k1, 0.71)            # (the second swing gentle: the turns stay wide)
    a1, a2, a3 = nb.mul(k1, s), nb.add(nb.mul(k2, s), 1.3), nb.add(nb.mul(k3, s), 0.4)
    X = nb.mul(A, nb.madd(nb.math('SINE', a2), 0.25, nb.math('SINE', a1)))
    dX = nb.mul(A, nb.madd(nb.mul(k2, nb.math('COSINE', a2)), 0.25, nb.mul(k1, nb.math('COSINE', a1))))
    Z = nb.mul(B, nb.math('SINE', a3))
    dZ = nb.mul(nb.mul(B, k3), nb.math('COSINE', a3))
    return X, dX, Z, dZ


def _wind_frame(nb, dX, dZ):
    """The path's frame where its slopes are dX, dZ -> (right, forward, up)."""
    yaw, pit = nb.math('ARCTANGENT', dX), nb.math('ARCTANGENT', dZ)
    cy, sy, cp, sp = nb.math('COSINE', yaw), nb.math('SINE', yaw), nb.math('COSINE', pit), nb.math('SINE', pit)
    r = nb.xyz(cy, nb.mul(sy, -1.0), 0.0)
    f = nb.xyz(nb.mul(sy, cp), nb.mul(cy, cp), sp)
    u = nb.xyz(nb.mul(nb.mul(sy, sp), -1.0), nb.mul(nb.mul(cy, sp), -1.0), cp)
    return r, f, u


def _wind(nb, geo, c, A, B, lam, amount):
    """v36 (round 9 on Light Tunnel: "a variant of this thats a moving tunnel, having right turns and ups/downs"):
    geometry laid along +y (a tunnel flown toward) bent along a winding path - turning and rising and falling - as
    seen from the camera c metres along it, looking down the path: each point to where the path is y metres past the
    camera, its cross-section turned to the path there, all turned to the camera's heading."""
    cam = nb.node('GeometryNodeInputActiveCamera').outputs[0]
    cp_ = nb.node('GeometryNodeObjectInfo', props={'transform_space': 'RELATIVE'},
                  inputs={'Object': cam}).outputs['Location']
    rel = nb.vmath('SUBTRACT', nb.position(), cp_)
    px, py, pz = nb.sep(rel)
    s = nb.add(c, py)
    Xc, dXc, Zc, dZc = _wind_path(nb, c, A, B, lam)
    Xp, dXp, Zp, dZp = _wind_path(nb, s, A, B, lam)
    rp, _fp, up = _wind_frame(nb, dXp, dZp)
    rc, fc, uc = _wind_frame(nb, dXc, dZc)
    W = nb.vmath('ADD', nb.xyz(nb.sub(Xp, Xc), py, nb.sub(Zp, Zc)),
                 nb.vmath('ADD', nb.vmath('SCALE', rp, scale=px), nb.vmath('SCALE', up, scale=pz)))
    out = nb.xyz(nb.vmath('DOT_PRODUCT', W, rc), nb.vmath('DOT_PRODUCT', W, fc), nb.vmath('DOT_PRODUCT', W, uc))
    bent = nb.vmath('ADD', out, cp_)
    return nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Position': nb.mixv(amount, nb.position(),
                                                                                     bent)}).outputs[0]


def _source_inputs(g, spec_desc, react_desc, wave_desc):
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description=spec_desc)
    g.inp('React To', 'MENU', key='React', description=react_desc)
    g.inp('Waveform', 'MENU', key='WSource', description=wave_desc)


def _glow_inputs(g, hit=1.6, rest=0.4, band=1.0, curve=1.8):
    g.inp('Hit Glow', 'FLOAT', hit, 0.0, 50.0, key='HitGlow', description='How bright the hits make it')
    g.inp('Snare Hits', 'FLOAT', 0.7, 0.0, 4.0, key='Snare', description='How much the snare counts as a hit too')
    g.inp('Rest', 'FLOAT', rest, 0.0, 10.0, description='The glow between the hits')
    g.inp('Band Glow', 'FLOAT', band, 0.0, 20.0, key='BandGlow', description='How much each part\'s band lights it')
    g.inp('Curve', 'FLOAT', curve, 0.25, 8.0, description='Shapes the levels: higher = only the loud bands light up')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow', description='How much brighter in the drop')


def _band_inputs(g, band=1.0, curve=1.8):
    g.inp('Band Glow', 'FLOAT', band, 0.0, 20.0, key='BandGlow', description='How much each part\'s band lights it')
    g.inp('Curve', 'FLOAT', curve, 0.25, 8.0, description='Shapes the levels: higher = only the loud bands light up')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow', description='How much brighter in the drop')


def _lvl(nb, g, v):
    return nb.math('MINIMUM', nb.math('POWER', nb.math('MAXIMUM', v, 0.0), g.socket('Curve')), 1.3)


def _hitnow(nb, g, C, react):
    """The hits now: the channel reacted to plus the snare at its share."""
    return nb.clamp(nb.madd(_smooth(nb, C, 'ch_snare'), g.socket('Snare'),
                            _at_t(nb, C, react, C.frame, sock=True)), 0.0, 1.5)


def _band_of(nb, g, f01):
    """A place 0..1 -> a band (the top fifth left out: it's mostly air)."""
    return nb.mul(nb.clamp(f01), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.8))


def _tubes(nb, pts, gid, radius_attr=None, radius=0.01, res=4, cyclic=False):
    """Points -> curves by group id -> tubes; the radius from a point attribute (scale) or fixed."""
    cv = nb.node('GeometryNodePointsToCurves', {'Points': pts, 'Curve Group ID': gid}).outputs[0]
    if cyclic:
        cv = nb.node('GeometryNodeSetSplineCyclic', {'Geometry': cv, 'Cyclic': True}).outputs[0]
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': res, 'Radius': 1.0 if radius_attr else radius})
    ins = {'Curve': cv, 'Profile Curve': prof.outputs['Curve'], 'Fill Caps': False}
    if radius_attr:
        ins['Scale'] = nb.named(radius_attr)
    return nb.node('GeometryNodeCurveToMesh', ins).outputs[0]


def _drop_attr(nb, geo, *names):
    for a_ in names:
        geo = nb.node('GeometryNodeRemoveAttribute', {'Geometry': geo, 'Name': a_}).outputs[0]
    return geo


def _rot_xy(nb, x, y, a):
    c, s = nb.math('COSINE', a), nb.math('SINE', a)
    return nb.sub(nb.mul(x, c), nb.mul(y, s)), nb.add(nb.mul(x, s), nb.mul(y, c))


# ------------------------------------------------------------------------------------ MX Tesseract (Neb Motion)
def build_tesseract():
    t = new_tree('MX Tesseract')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: each edge its band', 'The hits that flash the orbs and wrench it round',
                   'The waveform (unused)')
    g.panel('Hypercube')
    g.inp('Size', 'FLOAT', 0.9, 0.05, 50.0, subtype='DISTANCE', description='Half the edge of the outer cube '
          '(it swells to about twice that as it turns through the fourth dimension)')
    g.inp('Depth (4D)', 'FLOAT', 4.0, 2.2, 50.0, key='Depth', description='How far the camera stands in the fourth '
          'dimension: nearer, the inner cube swells more as it turns through')
    g.inp('Nested', 'INT', 2, 1, 4, description='Tesseracts one inside the other, each turning the other way')
    g.inp('Nest Scale', 'FLOAT', 0.5, 0.1, 0.95, subtype='FACTOR', key='NestScale', description='Each nested one '
          'this much smaller')
    g.inp('Turns per Bar', 'FLOAT', 0.125, -4.0, 4.0, key='TPB', description='Its steady turn through the fourth '
          'dimension')
    g.inp('Beat Turn', 'FLOAT', 0.0625, -2.0, 2.0, key='BeatTurn', description='Turns it steps on every beat (Ease '
          'shapes the step)')
    g.inp('Ease', 'FLOAT', 4.0, 1.0, 8.0, description='1: an even turn; higher: a snap on each beat, then a hold')
    g.inp('Kick Wrench', 'FLOAT', 0.08, -2.0, 2.0, key='Wrench', description='Turns a kick wrenches it further (and '
          'it springs back)')
    g.inp('Spin', 'FLOAT', 0.03, -2.0, 2.0, description='Its slow turn in our three dimensions (turns per bar)')
    # (v36, round 9 on Wire Tesseract: "could we also have one with crt huds and this as a tunnel")
    g.panel('Tunnel')
    g.inp('Tunnel', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='TunnelOn', description='v36: 1: a tunnel of them - '
          'copies down the way ahead, flown through one after another')
    g.inp('Copies', 'INT', 10, 1, 64, description='v36: tesseracts down the tunnel')
    g.inp('Tunnel Spacing', 'FLOAT', 4.0, 0.2, 100.0, subtype='DISTANCE', key='TSpace', description='v36: from one '
          'to the next')
    g.inp('Tunnel Scale', 'FLOAT', 2.4, 0.05, 50.0, key='TScale', description='v36: each copy this much bigger (big '
          'enough to fly through)')
    g.inp('Tunnel Speed', 'FLOAT', 2.0, -50.0, 50.0, key='TSpeed', description='v36: metres a beat you fly')
    g.inp('Tunnel Ease', 'FLOAT', 2.0, 1.0, 8.0, key='TEase', description='v36: 1: an even flight; higher: a surge on '
          'each beat')
    g.inp('Tunnel Twist', 'FLOAT', 0.7, -6.3, 6.3, key='TTwist', description='v36: each copy turned this much more '
          'about the way ahead (radians)')
    g.inp('Near End', 'FLOAT', -1.0, -100.0, 100.0, subtype='DISTANCE', key='TNear')
    g.panel('Light')
    _glow_inputs(g, hit=2.0, rest=0.5, band=1.4)
    g.inp('Orb Size', 'FLOAT', 0.05, 0.0, 2.0, subtype='DISTANCE', key='Orb')
    g.inp('Orb Punch', 'FLOAT', 0.6, 0.0, 4.0, key='OrbPunch', description='How much bigger the orbs swell on a hit')
    g.panel('Look')
    g.inp('Thickness', 'FLOAT', 0.008, 0.0005, 1.0, subtype='DISTANCE', description='The edges\' (they thin with '
          'their 4D distance)')
    g.inp('Material', 'MATERIAL', description='Veil: the edges and the orbs pure light')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    bclk = _smooth(nb, C, 'ch_beat')
    barc = _smooth(nb, C, 'ch_bar')
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    hit = _hitnow(nb, g, C, react)
    dropg = nb.madd(_smooth(nb, C, 'ch_drop'), g.socket('DropGlow'), 1.0)
    NN = g.socket('Nested')
    D = g.socket('Depth')

    def turn_of(n):
        """(each nested one the other way, a little ahead)"""
        sgn = nb.sub(1.0, nb.mul(nb.math('FLOORED_MODULO', n, 2.0), 2.0))
        base = nb.add(nb.mul(barc, g.socket('TPB')), nb.mul(_stepped(nb, bclk, g.socket('Ease')), g.socket('BeatTurn')))
        a = nb.mul(nb.add(nb.add(base, nb.mul(kick, g.socket('Wrench'))), nb.mul(n, 0.137)), nb.mul(sgn, TAU))
        return a

    def project(n, v):
        """vertex v (0..15) of tesseract n -> its place in 3D and its 4D w (for size and glow)"""
        bits = [nb.sub(nb.mul(nb.math('FLOORED_MODULO', nb.math('FLOOR', nb.div(v, float(2 ** k))), 2.0), 2.0), 1.0)
                for k in range(4)]
        x, y, z, w = bits
        a = turn_of(n)
        x, w = _rot_xy(nb, x, w, a)                                        # (the XW plane)
        y, w = _rot_xy(nb, y, w, nb.mul(a, 0.618))                         # (the YW plane, slower)
        z, w = _rot_xy(nb, z, w, nb.mul(a, 0.381))                         # (the ZW plane, slower again)
        sc = nb.div(D, nb.math('MAXIMUM', nb.sub(D, w), 0.2))             # (perspective from the 4th dimension)
        sz = nb.mul(g.socket('Size'), nb.math('POWER', g.socket('NestScale'), n))
        x, y = _rot_xy(nb, x, y, nb.mul(nb.mul(barc, g.socket('Spin')), TAU))
        return nb.xyz(nb.mul(nb.mul(x, sc), sz), nb.mul(nb.mul(y, sc), sz), nb.mul(nb.mul(z, sc), sz)), w, sc
    nb.next_col()
    # ---- the edges: 32 a tesseract, from a vertex with bit k clear to the one with it set
    ep = nb.node('GeometryNodePoints', {'Count': _imul(nb, nb.float_to_int(NN), 64), 'Radius': 0.01}).outputs[0]
    i = nb.index()
    n = nb.math('FLOOR', nb.div(i, 64.0))
    e = nb.math('FLOOR', nb.div(nb.math('FLOORED_MODULO', i, 64.0), 2.0))           # (its edge, 0..31)
    end = nb.math('FLOORED_MODULO', i, 2.0)                                           # (0 or 1)
    k = nb.math('FLOOR', nb.div(e, 8.0))
    j = nb.math('FLOORED_MODULO', e, 8.0)
    pk = nb.math('POWER', 2.0, k)
    low = nb.math('FLOORED_MODULO', j, pk)
    v0 = nb.add(nb.mul(nb.math('FLOOR', nb.div(j, pk)), nb.mul(pk, 2.0)), low)       # (bit k put in as 0)
    v = nb.madd(end, pk, v0)
    pos, w, sc = project(n, v)
    ep = nb.node('GeometryNodeSetPosition', {'Geometry': ep, 'Position': pos}).outputs[0]
    band = _band_of(nb, g, nb.div(e, 31.0))
    lvl = _lvl(nb, g, C.spec_at(src, C.frame, band))
    glow = nb.mul(nb.add(nb.madd(lvl, g.socket('BandGlow'), g.socket('Rest')), nb.mul(hit, g.socket('HitGlow'))),
                  nb.mul(dropg, nb.madd(nb.clamp(nb.div(nb.add(w, 2.0), 4.0)), 0.6, 0.6)))
    ep = _store_all(nb, ep, nb.clamp(nb.madd(lvl, 0.35, nb.mul(hit, 0.3)), 0.0, 1.5), 0.0, nb.div(e, 31.0), hit)
    ep = nb.store(nb.store(ep, 'mx_glow', glow), 'mx_part', 0.0)
    ep = nb.store(ep, 'mx_th', nb.mul(g.socket('Thickness'), sc))
    edges = _tubes(nb, ep, nb.float_to_int(nb.madd(n, 32.0, e)), radius_attr='mx_th')
    edges = _drop_attr(nb, edges, 'mx_th')
    nb.next_col()
    # ---- the orbs: one at every vertex, bigger and hotter on the hits
    op = nb.node('GeometryNodePoints', {'Count': _imul(nb, nb.float_to_int(NN), 16), 'Radius': 0.01}).outputs[0]
    i = nb.index()
    n = nb.math('FLOOR', nb.div(i, 16.0))
    v = nb.math('FLOORED_MODULO', i, 16.0)
    pos, w, sc = project(n, v)
    op = nb.node('GeometryNodeSetPosition', {'Geometry': op, 'Position': pos}).outputs[0]
    oglow = nb.mul(nb.madd(hit, g.socket('HitGlow'), nb.add(g.socket('Rest'), 0.6)), dropg)
    op = _store_all(nb, op, nb.clamp(nb.madd(hit, 0.5, 0.75), 0.0, 1.5), 0.0, nb.div(v, 15.0), hit)
    op = nb.store(nb.store(op, 'mx_glow', oglow), 'mx_part', 1.0)
    osz = nb.mul(nb.mul(g.socket('Orb'), sc), nb.madd(hit, g.socket('OrbPunch'), 1.0))
    ball = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': 2}).outputs['Mesh']
    orbs = nb.node('GeometryNodeInstanceOnPoints', {'Points': op, 'Instance': ball, 'Scale': osz}).outputs[0]
    orbs = nb.node('GeometryNodeRealizeInstances', {'Geometry': orbs}).outputs[0]
    orbs = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': orbs}).outputs[0]
    one = _join(nb, edges, orbs)
    nb.next_col()
    # ---- (v36) the tunnel: copies down +y flown toward you, each turned on about the way, fading far off
    NC = g.socket('Copies')
    tp = nb.node('GeometryNodePoints', {'Count': NC, 'Radius': 0.01}).outputs[0]
    ci = nb.index()
    run = nb.mul(NC, g.socket('TSpace'))
    trav = nb.mul(_stepped(nb, bclk, g.socket('TEase')), g.socket('TSpeed'))
    cy = nb.madd(nb.math('FRACT', nb.sub(nb.div(ci, NC), nb.div(trav, nb.math('MAXIMUM', run, 0.01)))), run,
                 g.socket('TNear'))
    tp = nb.node('GeometryNodeSetPosition', {'Geometry': tp, 'Position': nb.xyz(0.0, cy, 0.0)}).outputs[0]
    fade = nb.sub(1.0, nb.map_range(nb.sub(cy, g.socket('TNear')), nb.mul(run, 0.6), run, 0.0, 1.0))
    tp = nb.store(tp, 'mxt_fade', fade)
    rot = nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(0.0, nb.mul(ci, g.socket('TTwist')), 0.0)}).outputs[0]
    many = nb.node('GeometryNodeInstanceOnPoints', {'Points': tp, 'Instance': one, 'Rotation': rot,
                                                    'Scale': g.socket('TScale')}).outputs[0]
    many = nb.node('GeometryNodeRealizeInstances', {'Geometry': many}).outputs[0]
    many = nb.store(many, 'mx_glow', nb.mul(nb.named('mx_glow'), nb.named('mxt_fade')))
    many = nb.node('GeometryNodeRemoveAttribute', {'Geometry': many, 'Name': 'mxt_fade'}).outputs[0]
    geo = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'}, inputs={
        'Switch': nb.compare('GREATER_THAN', g.socket('TunnelOn'), 0.5), 'False': one, 'True': many}).outputs[0]
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _defaults(g, t)
    return t


# ------------------------------------------------------------------------------------ MX FusionCore (Neb Motion)
def build_fusion_core():
    t = new_tree('MX FusionCore')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: each plate its band (by where it is round the cage), the core the lows',
                   'The hits that open the cage and light the rims', 'The waveform (unused)')
    g.panel('Cage')
    g.inp('Radius', 'FLOAT', 1.4, 0.05, 50.0, subtype='DISTANCE')
    g.inp('Subdivisions', 'INT', 2, 1, 5, description='The geodesic sphere\'s (Neb Motion: 2, 320 plates)')
    g.inp('Closed', 'FLOAT', 0.95, 0.05, 1.0, subtype='FACTOR', description='A plate\'s size shut (x its place)')
    g.inp('Open', 'FLOAT', 0.5, 0.0, 1.0, subtype='FACTOR', description='... wide open')
    g.inp('Kick Open', 'FLOAT', 0.7, 0.0, 4.0, key='KickOpen', description='How far a kick opens the iris')
    g.inp('Bass Open', 'FLOAT', 0.5, 0.0, 4.0, key='BassOpen', description='How far the bass holds it open')
    g.inp('Band Open', 'FLOAT', 0.6, 0.0, 2.0, key='BandOpen', description='How much more a plate opens as its band '
          'gets loud (each plate its own way)')
    g.inp('Thickness', 'FLOAT', 0.05, 0.0, 1.0, subtype='DISTANCE', description='The plates\' (Neb Motion: 0.04)')
    g.inp('Rim', 'FLOAT', 0.009, 0.0, 0.2, subtype='DISTANCE', description='The lit rim round every plate')
    g.inp('Beat Turn', 'FLOAT', 0.125, -2.0, 2.0, key='BeatTurn', description='Turns the cage steps on every beat')
    g.inp('Ease', 'FLOAT', 3.0, 1.0, 8.0, description='1: an even turn; higher: a snap on the beat, then a hold')
    g.inp('Tumble', 'FLOAT', 0.04, -2.0, 2.0, description='Its slow tumble about the other axis (turns per bar)')
    g.panel('Core')
    g.inp('Core Radius', 'FLOAT', 0.6, 0.0, 50.0, subtype='DISTANCE', key='CoreR', description='(x the cage\'s '
          'radius)')
    g.inp('Core Glow', 'FLOAT', 6.0, 0.0, 100.0, key='CoreGlow')
    g.inp('Core Pulse', 'FLOAT', 0.12, 0.0, 2.0, key='CorePulse', description='How much it swells on the kick')
    g.inp('Dissolve', 'FLOAT', 0.35, 0.0, 1.0, subtype='FACTOR', description='How far the core breaks into holes '
          'at rest')
    g.inp('Snare Break', 'FLOAT', 0.4, 0.0, 1.0, subtype='FACTOR', key='SnareBreak', description='... and how much '
          'more on the snare')
    g.panel('Light')
    _glow_inputs(g, hit=2.4, rest=0.25, band=1.6)
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Fusion Core: crackled metal plates, lit rims, the plasma core')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    bclk = _smooth(nb, C, 'ch_beat')
    barc = _smooth(nb, C, 'ch_bar')
    tsec = nb.div(C.frame, g.socket('FPS'))
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    snare = nb.math('MINIMUM', _smooth(nb, C, 'ch_snare'), 1.5)
    bass = nb.math('MINIMUM', _smooth(nb, C, 'ch_bass'), 1.5)
    hit = _hitnow(nb, g, C, react)
    drop = _smooth(nb, C, 'ch_drop')
    dropg = nb.madd(drop, g.socket('DropGlow'), 1.0)
    R = g.socket('Radius')
    nb.next_col()
    # ---- the plates: the geodesic sphere's faces split apart, each shrunk about its own middle (the iris)
    ico = nb.node('GeometryNodeMeshIcoSphere', {'Radius': R, 'Subdivisions': g.socket('Subdivisions')}).outputs['Mesh']
    ico = nb.node('GeometryNodeSplitEdges', {'Mesh': ico}).outputs[0]
    fc = nb.position()                                                     # (on the face domain: its middle)
    fx, fy, fz = nb.sep(fc)
    # (a plate's band by where it is round the cage - mirrored left and right - and its own little lag)
    az = nb.div(nb.add(nb.math('ARCTAN2', fz, nb.math('ABSOLUTE', fx)), math.pi / 2.0), math.pi)
    band = _band_of(nb, g, az)
    lvl = _lvl(nb, g, C.spec_at(src, C.frame, band))
    opn = nb.clamp(nb.add(nb.add(nb.mul(kick, g.socket('KickOpen')), nb.mul(bass, g.socket('BassOpen'))),
                          nb.mul(drop, 0.25)))
    opn = nb.clamp(nb.mul(opn, nb.madd(lvl, g.socket('BandOpen'), 0.7)))
    s_ = nb.sub(g.socket('Closed'), nb.mul(nb.sub(g.socket('Closed'), g.socket('Open')), opn))
    se = nb.node('GeometryNodeScaleElements', props={'domain': 'FACE'},
                 inputs={'Geometry': ico, 'Scale': s_})
    plates = se.outputs[0]
    rglow = nb.mul(nb.add(nb.madd(lvl, g.socket('BandGlow'), g.socket('Rest')), nb.mul(hit, g.socket('HitGlow'))),
                   dropg)
    # (worked out per plate - at its middle - then handed to its corners: the plates' corners are their own after
    # Split Edges, so each corner takes exactly its plate's value, and the rims (curves from the edges) carry it)
    plates = nb.store(plates, 'mx_glow', rglow, domain='FACE')
    plates = nb.store(plates, 'mx_val', nb.clamp(nb.madd(lvl, 0.7, nb.mul(hit, 0.4)), 0.0, 1.5), domain='FACE')
    plates = nb.store(plates, 'mx_glow', nb.named('mx_glow'))
    plates = nb.store(plates, 'mx_val', nb.named('mx_val'))
    # the rims: each plate's three edges as a thin lit tube, on its outer face
    rims = nb.node('GeometryNodeMeshToCurve', {'Mesh': plates}).outputs[0]
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 4, 'Radius': g.socket('Rim')}).outputs['Curve']
    rims = nb.node('GeometryNodeCurveToMesh', {'Curve': rims, 'Profile Curve': prof, 'Fill Caps': False}).outputs[0]
    rims = nb.store(rims, 'mx_part', 1.0)
    # the plates made solid: pushed in by their thickness (the extrusion keeps the moved face and its sides), the
    # outer face put back as the lid
    ex = nb.node('GeometryNodeExtrudeMesh', props={'mode': 'FACES'},
                 inputs={'Mesh': plates, 'Offset Scale': nb.mul(g.socket('Thickness'), -1.0), 'Individual': True})
    plates = nb.store(_join(nb, ex.outputs['Mesh'], plates), 'mx_part', 0.0)
    cage = _join(nb, plates, rims)
    turn = nb.mul(nb.add(nb.mul(_stepped(nb, bclk, g.socket('Ease')), g.socket('BeatTurn')),
                         nb.mul(kick, 0.02)), TAU)
    tumble = nb.mul(nb.mul(barc, g.socket('Tumble')), TAU)
    cage = nb.node('GeometryNodeTransform', {'Geometry': cage, 'Rotation': nb.xyz(tumble, 0.0, turn)}).outputs[0]
    nb.next_col()
    # ---- the core: a ball of plasma, its swirl turning with time, breaking into holes on the snare
    cr = nb.mul(nb.mul(R, g.socket('CoreR')), nb.madd(kick, g.socket('CorePulse'), 1.0))
    core = nb.node('GeometryNodeMeshUVSphere', {'Segments': 48, 'Rings': 24, 'Radius': cr}).outputs['Mesh']
    core = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': core}).outputs[0]
    clvl = _lvl(nb, g, C.spec_at(src, C.frame, 0.0))
    cglow = nb.mul(nb.mul(g.socket('CoreGlow'), nb.madd(clvl, 0.5, nb.madd(kick, 0.6, 0.6))), dropg)
    diss = nb.clamp(nb.add(g.socket('Dissolve'), nb.mul(snare, g.socket('SnareBreak'))), 0.0, 0.95)
    core = nb.store(core, 'mx_core', nb.xyz(nb.mul(tsec, 0.5), diss, nb.mul(bclk, 0.25)), 'FLOAT_VECTOR')
    core = nb.store(nb.store(core, 'mx_part', 2.0), 'mx_glow', cglow)
    core = nb.store(core, 'mx_val', nb.clamp(nb.madd(kick, 0.4, 0.8), 0.0, 1.5))
    geo = _join(nb, cage, core)
    geo = _store_all(nb, geo, nb.named('mx_val'), 0.0, 0.0, kick)
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _defaults(g, t)
    return t


# ------------------------------------------------------------------------------------ MX HairTunnel (Cinematic Cookie)
def build_hair_tunnel():
    t = new_tree('MX HairTunnel')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: each glowing tip its band (lows at the bottom of the tunnel, mirrored)',
                   'The hits that race down the tunnel as a band of lit tips', 'The waveform (unused)')
    g.panel('Tunnel')
    g.inp('Hairs', 'INT', 24000, 0, 400000, description='Hairs lining the tunnel (Cinematic Cookie: 110 000)')
    g.inp('Radius', 'FLOAT', 2.4, 0.1, 50.0, subtype='DISTANCE')
    g.inp('Length', 'FLOAT', 60.0, 2.0, 1000.0, subtype='DISTANCE', description='How far down the tunnel the hairs '
          'reach (the disc stands at the end)')
    g.inp('Near End', 'FLOAT', -2.0, -100.0, 100.0, subtype='DISTANCE', key='Near')
    g.inp('Hair Length', 'FLOAT', 1.0, 0.01, 20.0, subtype='DISTANCE', key='HairLen', description='How far a hair '
          'reaches in from the wall (x a random 0.35 .. 1)')
    g.inp('Lean', 'FLOAT', 0.4, -3.0, 3.0, description='How far the hairs lean toward the camera as they reach in '
          '(-: away)')
    g.inp('Turbulence', 'FLOAT', 0.7, 0.0, 10.0, description='How far the turbulence twists the hairs (Cinematic '
          'Cookie: a turbulence field)')
    g.inp('Turbulence Size', 'FLOAT', 1.2, 0.01, 50.0, subtype='DISTANCE', key='TurbSize', description='The size '
          'of its swirls')
    g.inp('Flow', 'FLOAT', 0.1, 0.0, 5.0, description='How fast the turbulence writhes')
    g.inp('Bass Twist', 'FLOAT', 0.6, 0.0, 10.0, key='BassTwist', description='How much more the bass twists them')
    g.inp('Thickness', 'FLOAT', 0.005, 0.0002, 0.2, subtype='DISTANCE', description='At the root (they thin to the '
          'tip)')
    g.inp('Segments', 'INT', 6, 2, 64, description='Points along each hair: more for long wires that curl')
    g.panel('Light')
    g.inp('Tip Share', 'FLOAT', 0.08, 0.0, 1.0, subtype='FACTOR', key='TipShare', description='The share of hairs '
          'with a glowing tip (Cinematic Cookie: a random few)')
    g.inp('Tip Length', 'FLOAT', 0.35, 0.01, 1.0, subtype='FACTOR', key='TipLen', description='How much of a hair '
          'glows, from its tip')
    _light_inputs(g, 45.0, 2.4, 0.5, 'How fast the light of a hit races down the tunnel (metres a second)')
    _band_inputs(g, band=1.2)
    g.inp('Hair Glow', 'FLOAT', 0.6, 0.0, 10.0, key='HairGlow', description='A faint glow along every hair in the '
          'hairs\' own colour, fading down the tunnel (0: the hairs only lit by the set)')
    g.panel('Disc')
    g.inp('Disc', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', key='DiscOn', description='The white disc at the end of '
          'the tunnel')
    g.inp('Disc Radius', 'FLOAT', 0.7, 0.0, 3.0, subtype='FACTOR', key='DiscR', description='(x the tunnel\'s '
          'radius)')
    g.inp('Disc Glow', 'FLOAT', 12.0, 0.0, 500.0, key='DiscGlow')
    g.inp('Disc Kick', 'FLOAT', 0.6, 0.0, 4.0, key='DiscKick', description='How much it flares on the kick')
    g.inp('Disc Light', 'OBJECT', key='DiscLight', description='v37 (round 10: "the light in the middle is static ... '
          'track it to the tunnel"): a light put at the disc wherever the tunnel winds it (the rig\'s; its own copy '
          'hidden)')
    _flight_inputs(g, 3.0, 'metres', 'How fast you race down the tunnel (the hairs come at you)')
    g.panel('Wind')
    g.inp('Wind', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='v36: 1: the tunnel winds - turning and '
          'rising and falling as you fly it')
    g.inp('Turn', 'FLOAT', 3.5, 0.0, 200.0, subtype='DISTANCE', description='v36: how far it swings to the sides')
    g.inp('Rise', 'FLOAT', 2.0, 0.0, 200.0, subtype='DISTANCE', description='v36: how far it rises and falls')
    g.inp('Wavelength', 'FLOAT', 70.0, 5.0, 2000.0, subtype='DISTANCE', description='v36: how long a turn is '
          '(shorter: tighter turns - keep them far wider than the tunnel)')
    g.panel('Look')
    g.inp('Feathers', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='v36: 1: every hair a flat feather '
          'blade (Thickness its half width) instead of a round strand')
    g.inp('Fade (m)', 'FLOAT', 45.0, 1.0, 1000.0, key='Fade', description='The hairs fade out this far down')
    g.inp('Material', 'MATERIAL', description='Hair Light: grey-white hairs lit by the set, their tips glowing; the '
          'disc white')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    K = g.socket('Segments')
    seed = g.socket('Seed')
    pts = nb.node('GeometryNodePoints', {'Count': _imul(nb, g.socket('Hairs'), K), 'Radius': 0.01}).outputs[0]
    i = nb.index()
    h = nb.math('FLOOR', nb.div(i, K))
    s = nb.div(nb.math('FLOORED_MODULO', i, K), nb.sub(K, 1.0))              # (0 at the root .. 1 at the tip)
    hid = nb.float_to_int(h)
    L = g.socket('Length')
    ang = _rand(nb, 0.0, TAU, hid, nb.add(seed, 1))
    y0 = _rand(nb, 0.0, 1.0, hid, nb.add(seed, 2))
    lr = nb.mul(g.socket('HairLen'), _rand(nb, 0.35, 1.0, hid, nb.add(seed, 3)))
    tiles = nb.div(_travel(nb, g, C), L)
    yb = nb.madd(nb.math('FRACT', nb.sub(y0, tiles)), L, g.socket('Near'))        # (the root, flown toward you)
    ca, sa = nb.math('COSINE', ang), nb.math('SINE', ang)
    r = nb.sub(g.socket('Radius'), nb.mul(lr, s))
    lean = nb.mul(nb.mul(g.socket('Lean'), lr), s)
    nb.next_col()
    # the turbulence: a noise field fixed to the hair (its place before the flight), writhing slowly; it bends a hair
    # more toward its tip (s^2), like a field bending hair from its root
    q = nb.xyz(nb.mul(ca, r), nb.sub(nb.mul(y0, L), lean), nb.mul(sa, r))
    tsec = nb.div(C.frame, g.socket('FPS'))
    nz = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '4D'},
                 inputs={'Vector': q, 'W': nb.mul(tsec, g.socket('Flow')),
                         'Scale': nb.div(1.0, nb.math('MAXIMUM', g.socket('TurbSize'), 0.01)), 'Detail': 2.0})
    bass = _bass_avg(nb, C)
    amp = nb.mul(nb.madd(nb.math('MINIMUM', bass, 1.5), g.socket('BassTwist'), g.socket('Turbulence')),
                 nb.mul(nb.mul(s, s), lr))
    disp = nb.vmath('SCALE', nb.vmath('SUBTRACT', nz.outputs['Color'], (0.5, 0.5, 0.5)), scale=nb.mul(amp, 2.0))
    pos = nb.vmath('ADD', nb.xyz(nb.mul(ca, r), nb.sub(yb, lean), nb.mul(sa, r)), disp)
    pts = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Position': pos}).outputs[0]
    nb.next_col()
    # the light: a few hairs' tips, each its band, every hit racing down the tunnel (the delay line), fading far down
    d, tt, ft = _moment(nb, g, C, yb)
    hit = _hits(nb, g, C, react, ft)
    band = nb.mul(_mirror_band(nb, g, nb.div(nb.add(ang, math.pi / 2.0), TAU)), 0.8)
    lvl = _lvl(nb, g, _spec_t(nb, C, src, ft, band))
    dropg = nb.madd(_smooth(nb, C, 'ch_drop'), g.socket('DropGlow'), 1.0)
    tip_on = nb.compare('LESS_THAN', _rand(nb, 0.0, 1.0, hid, nb.add(seed, 4)), g.socket('TipShare'))
    tipness = nb.map_range(s, nb.sub(1.0, g.socket('TipLen')), 1.0, 0.0, 1.0)
    fade = nb.sub(1.0, nb.map_range(nb.sub(yb, g.socket('Near')), nb.mul(g.socket('Fade'), 0.6), g.socket('Fade'),
                                   0.0, 1.0))
    light = nb.add(nb.madd(lvl, g.socket('BandGlow'), g.socket('Rest')), nb.mul(hit, g.socket('HitGlow')))
    tip = nb.mul(tip_on, tipness)
    glow = nb.madd(nb.mul(tip, light), dropg, nb.mul(g.socket('HairGlow'), 0.05))
    pts = nb.store(nb.store(pts, 'mx_glow', nb.mul(glow, fade)), 'mx_tip', tip)
    pts = _store_all(nb, pts, nb.clamp(nb.madd(lvl, 0.6, nb.mul(hit, 0.5)), 0.0, 1.5), 0.0, s, hit)
    pts = nb.store(nb.store(pts, 'mx_part', 0.0), 'mx_th', nb.mul(g.socket('Thickness'), nb.madd(s, -0.75, 1.0)))
    round_ = _tubes(nb, pts, hid, radius_attr='mx_th', res=3)
    # (v36: feathers - a flat blade across the tunnel's way round (its width along the wall), his thick hairs)
    fcv = nb.node('GeometryNodePointsToCurves', {'Points': pts, 'Curve Group ID': hid}).outputs[0]
    fcv = nb.node('GeometryNodeSetCurveTilt', {'Curve': fcv, 'Tilt': nb.add(ang, math.pi / 2.0)}).outputs[0]
    fprof = nb.node('GeometryNodeCurvePrimitiveLine', {'Start': (-1.0, 0.0, 0.0), 'End': (1.0, 0.0, 0.0)}).outputs[0]
    flat = nb.node('GeometryNodeCurveToMesh', {'Curve': fcv, 'Profile Curve': fprof, 'Scale': nb.named('mx_th'),
                                               'Fill Caps': False}).outputs[0]
    hairs = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'}, inputs={
        'Switch': nb.compare('GREATER_THAN', g.socket('Feathers'), 0.5), 'False': round_, 'True': flat}).outputs[0]
    hairs = _drop_attr(nb, hairs, 'mx_th')
    nb.next_col()
    # the disc at the end: white, flaring on the kick
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    disc = nb.node('GeometryNodeMeshCircle', props={'fill_type': 'TRIANGLE_FAN'},
                   inputs={'Vertices': 64, 'Radius': nb.mul(g.socket('Radius'), g.socket('DiscR'))}).outputs[0]
    disc = nb.node('GeometryNodeTransform', {'Geometry': disc, 'Translation': nb.xyz(0.0, nb.add(g.socket('Near'), L),
                                                                                         0.0),
                                             'Rotation': (math.pi / 2.0, 0.0, 0.0)}).outputs[0]
    disc = _store_all(nb, disc, 1.0, 0.0, 0.0, kick)
    disc = nb.store(nb.store(nb.store(disc, 'mx_part', 1.0), 'mx_tip', 1.0), 'mx_glow',
                    nb.mul(nb.mul(g.socket('DiscGlow'), nb.madd(kick, g.socket('DiscKick'), 1.0)), dropg))
    disc = _keep(nb, disc, nb.compare('GREATER_THAN', g.socket('DiscOn'), 0.5))
    # (v37: the disc's light - a point a little in front of the disc, bent with the tunnel, the rig's light put there)
    lp = nb.node('GeometryNodePoints', {'Count': 1, 'Radius': 0.01,
                                        'Position': nb.xyz(0.0, nb.add(nb.add(g.socket('Near'), L), -2.0), 0.0)}).outputs[0]
    geo = _join(nb, hairs, disc)
    wind_on = nb.compare('GREATER_THAN', g.socket('Wind'), 0.5)
    trav = _travel(nb, g, C)
    geo = _wind(nb, geo, trav, g.socket('Turn'), g.socket('Rise'), g.socket('Wavelength'), wind_on)
    lp = _wind(nb, lp, trav, g.socket('Turn'), g.socket('Rise'), g.socket('Wavelength'), wind_on)
    lamp = nb.node('GeometryNodeObjectInfo', inputs={'Object': g.socket('DiscLight'), 'As Instance': True})
    lights = nb.node('GeometryNodeInstanceOnPoints', {'Points': lp, 'Instance': lamp.outputs['Geometry']}).outputs[0]
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket('Material')})
    nb.link(_join(nb, mat.outputs[0], lights), g.out_socket('Geometry'))
    _defaults(g, t)
    return t


# ------------------------------------------------------------------------------------ MX HoloGlobe (CGMatter)
def build_holo_globe():
    t = new_tree('MX HoloGlobe')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: each node its band (lows at the bottom of the globe)',
                   'The hits that light the network', 'The waveform (unused)')
    g.panel('Globe')
    g.inp('Radius', 'FLOAT', 1.3, 0.05, 50.0, subtype='DISTANCE')
    g.inp('Subdivisions', 'INT', 3, 1, 6, description='The geodesic sphere\'s (3: 642 nodes)')
    g.inp('Boil', 'FLOAT', 0.07, 0.0, 1.0, description='How far the nodes boil in and out (CGMatter: a boiling '
          'sphere)')
    g.inp('Boil Speed', 'FLOAT', 0.4, 0.0, 10.0, key='BoilSpeed')
    g.inp('Band Push', 'FLOAT', 0.12, 0.0, 2.0, key='BandPush', description='How far each node is pushed out by its '
          'band')
    g.inp('Kick Pulse', 'FLOAT', 0.05, 0.0, 1.0, key='KickPulse', description='How much the globe swells on the kick')
    g.inp('Spin', 'FLOAT', 0.06, -4.0, 4.0, description='Its turn (turns per bar)')
    g.panel('Network')
    g.inp('Edge Share', 'FLOAT', 0.4, 0.0, 1.0, subtype='FACTOR', key='EdgeShare', description='The share of edges '
          'drawn (CGMatter: re-rolled every second; here on the beat)')
    g.inp('Re-roll Every (beats)', 'FLOAT', 1.0, 0.25, 64.0, key='Reroll', description='A new set of edges this often')
    g.inp('Node Size', 'FLOAT', 0.016, 0.0, 1.0, subtype='DISTANCE', key='NodeSize')
    g.inp('Node Punch', 'FLOAT', 1.5, 0.0, 10.0, key='NodePunch', description='How much bigger a node grows with its '
          'band')
    g.inp('Line', 'FLOAT', 0.0035, 0.0, 0.1, subtype='DISTANCE', description='The edges\' thickness')
    g.panel('HUD')
    g.inp('Rings', 'INT', 3, 0, 8, description='Dashed rings turning round the globe')
    g.inp('Ring Radius', 'FLOAT', 1.3, 1.0, 4.0, key='RingR', description='(x the globe\'s radius)')
    g.inp('Dashes', 'INT', 40, 4, 256)
    g.inp('Ring Spin', 'FLOAT', 0.25, -4.0, 4.0, key='RingSpin', description='Turns per bar (each ring its own way)')
    g.inp('Shell', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', description='The faint lines of latitude and longitude')
    g.inp('Scan Time', 'FLOAT', 0.45, 0.05, 4.0, key='ScanTime', description='Every beat a scan sweeps up the globe '
          'this fast (seconds), as bright as the kick on the beat')
    g.inp('Scan Glow', 'FLOAT', 3.0, 0.0, 20.0, key='ScanGlow')
    g.panel('Light')
    _glow_inputs(g, hit=1.4, rest=0.35, band=1.4)
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Veil: the network pure light')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    seed = g.socket('Seed')
    bclk = _smooth(nb, C, 'ch_beat')
    barc = _smooth(nb, C, 'ch_bar')
    tsec = nb.div(C.frame, g.socket('FPS'))
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    hit = _hitnow(nb, g, C, react)
    dropg = nb.madd(_smooth(nb, C, 'ch_drop'), g.socket('DropGlow'), 1.0)
    Rad = g.socket('Radius')
    # the scan: once a beat, from the bottom up over Scan Time, as bright as the kick at the beat
    fpb = _fpb(nb, C)
    ph = nb.math('FRACT', bclk)
    age = nb.div(nb.mul(ph, fpb), g.socket('FPS'))
    kb = nb.math('MAXIMUM', _at_t(nb, C, react, nb.sub(C.frame, nb.mul(ph, fpb)), sock=True),
                 _at_t(nb, C, react, nb.sub(nb.add(C.frame, 1.0), nb.mul(ph, fpb)), sock=True))
    scan_z = nb.madd(nb.clamp(nb.div(age, g.socket('ScanTime'))), 2.4, -1.2)
    scan_on = nb.mul(nb.math('MINIMUM', kb, 1.5), nb.compare('LESS_THAN', age, g.socket('ScanTime')))

    def scan_at(zn):
        return nb.mul(scan_on, nb.math('MAXIMUM', nb.sub(1.0, nb.div(nb.math('ABSOLUTE', nb.sub(zn, scan_z)), 0.12)),
                                       0.0))
    nb.next_col()
    # ---- the boiling network
    ico = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': g.socket('Subdivisions')})
    ico = ico.outputs['Mesh']
    p = nb.position()
    px, py, pz = nb.sep(p)
    nz = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '4D'},
                 inputs={'Vector': p, 'W': nb.mul(tsec, g.socket('BoilSpeed')), 'Scale': 1.6, 'Detail': 1.0})
    band = _band_of(nb, g, nb.mul(nb.add(pz, 1.0), 0.5))
    lvl = _lvl(nb, g, C.spec_at(src, C.frame, band))
    rr = nb.mul(Rad, nb.add(nb.add(nb.madd(nb.sub(nz.outputs['Fac'], 0.5), nb.mul(g.socket('Boil'), 2.0), 1.0),
                                   nb.mul(lvl, g.socket('BandPush'))), nb.mul(kick, g.socket('KickPulse'))))
    sc = scan_at(pz)
    glow = nb.mul(nb.add(nb.add(nb.madd(lvl, g.socket('BandGlow'), g.socket('Rest')), nb.mul(hit, g.socket('HitGlow'))),
                         nb.mul(sc, g.socket('ScanGlow'))), dropg)
    ico = nb.store(nb.store(ico, 'mx_glow', glow), 'mx_lv', lvl)
    ico = _store_all(nb, ico, nb.clamp(nb.add(nb.madd(lvl, 0.6, nb.mul(hit, 0.3)), sc), 0.0, 1.5), 0.0,
                     nb.mul(nb.add(pz, 1.0), 0.5), hit)
    ico = nb.node('GeometryNodeSetPosition', {'Geometry': ico, 'Position': nb.vmath('SCALE', p, scale=rr)}).outputs[0]
    # the edges: a share of them, re-rolled on the beat
    roll = nb.math('FLOOR', nb.div(bclk, g.socket('Reroll')))
    keep = nb.compare('LESS_THAN', _rand(nb, 0.0, 1.0, nb.index(), nb.add(seed, nb.mul(roll, 7.0))),
                      g.socket('EdgeShare'))
    edges = nb.node('GeometryNodeMeshToCurve', {'Mesh': ico, 'Selection': keep}).outputs[0]
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 3, 'Radius': g.socket('Line')}).outputs['Curve']
    edges = nb.node('GeometryNodeCurveToMesh', {'Curve': edges, 'Profile Curve': prof, 'Fill Caps': False}).outputs[0]
    ball = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': 1}).outputs['Mesh']
    nodes_ = nb.node('GeometryNodeInstanceOnPoints',
                     {'Points': nb.node('GeometryNodeMeshToPoints', {'Mesh': ico}).outputs[0], 'Instance': ball,
                      'Scale': nb.mul(g.socket('NodeSize'), nb.madd(nb.named('mx_lv'), g.socket('NodePunch'), 1.0))})
    nodes_ = nb.node('GeometryNodeRealizeInstances', {'Geometry': nodes_.outputs[0]}).outputs[0]
    net = _drop_attr(nb, _join(nb, edges, nodes_), 'mx_lv')
    nb.next_col()
    # ---- the HUD: dashed rings turning round it, and the faint shell of latitude and longitude lines
    NR = g.socket('Rings')
    ND = g.socket('Dashes')
    hp = nb.node('GeometryNodePoints', {'Count': _imul(nb, _imul(nb, NR, ND), 4), 'Radius': 0.01}).outputs[0]
    i = nb.index()
    k = nb.math('FLOOR', nb.div(i, nb.mul(ND, 4.0)))
    dsh = nb.math('FLOOR', nb.div(nb.math('FLOORED_MODULO', i, nb.mul(ND, 4.0)), 4.0))
    j = nb.math('FLOORED_MODULO', i, 4.0)
    sgn = nb.sub(1.0, nb.mul(nb.math('FLOORED_MODULO', k, 2.0), 2.0))
    a = nb.mul(nb.div(nb.add(dsh, nb.mul(j, 0.18)), ND), TAU)
    a = nb.add(a, nb.mul(nb.mul(nb.mul(barc, g.socket('RingSpin')), nb.mul(sgn, nb.madd(k, 0.37, 1.0))), TAU))
    hr = nb.mul(nb.mul(Rad, g.socket('RingR')), nb.madd(k, 0.07, 1.0))
    hx, hy = nb.mul(nb.math('COSINE', a), hr), nb.mul(nb.math('SINE', a), hr)
    tilt = nb.mul(k, 0.61)
    hz = nb.mul(hy, nb.math('SINE', tilt))
    hy = nb.mul(hy, nb.math('COSINE', tilt))
    hx, hy = _rot_xy(nb, hx, hy, nb.mul(k, 1.1))
    hp = nb.node('GeometryNodeSetPosition', {'Geometry': hp, 'Position': nb.xyz(hx, hy, hz)}).outputs[0]
    rglow = nb.mul(nb.madd(hit, g.socket('HitGlow'), nb.mul(g.socket('Rest'), 1.4)), dropg)
    hp = _store_all(nb, hp, nb.clamp(nb.mul(hit, 0.6)), 0.0, nb.div(k, 8.0), hit)
    hp = nb.store(nb.store(hp, 'mx_glow', nb.mul(rglow, 0.8)), 'mx_part', 1.0)
    rings = _tubes(nb, hp, nb.float_to_int(nb.madd(k, ND, dsh)), radius=0.004, res=3)
    # (the shell: 5 circles of latitude and 6 of longitude, 64 points each)
    sp_ = nb.node('GeometryNodePoints', {'Count': 11 * 64, 'Radius': 0.01}).outputs[0]
    i = nb.index()
    c = nb.math('FLOOR', nb.div(i, 64.0))
    u = nb.mul(nb.div(nb.math('FLOORED_MODULO', i, 64.0), 64.0), TAU)
    is_lat = nb.compare('LESS_THAN', c, 4.5)
    lat = nb.mul(nb.sub(c, 2.0), math.radians(30.0))
    lon = nb.mul(nb.sub(c, 5.0), math.pi / 6.0)
    r1 = nb.mul(Rad, 1.02)
    lx = nb.mul(nb.mul(nb.math('COSINE', u), nb.math('COSINE', lat)), r1)
    ly = nb.mul(nb.mul(nb.math('SINE', u), nb.math('COSINE', lat)), r1)
    lz = nb.mul(nb.math('SINE', lat), r1)
    mx_ = nb.mul(nb.mul(nb.math('COSINE', u), nb.math('COSINE', lon)), r1)
    my_ = nb.mul(nb.mul(nb.math('COSINE', u), nb.math('SINE', lon)), r1)
    mz_ = nb.mul(nb.math('SINE', u), r1)
    spos = nb.switch('VECTOR', is_lat, nb.xyz(mx_, my_, mz_), nb.xyz(lx, ly, lz))
    sp_ = nb.node('GeometryNodeSetPosition', {'Geometry': sp_, 'Position': spos}).outputs[0]
    sz = nb.sep(nb.position())[2]
    sp_ = _store_all(nb, sp_, nb.clamp(scan_at(nb.div(sz, r1))), 0.0, 0.0, hit)
    sp_ = nb.store(nb.store(sp_, 'mx_part', 1.0), 'mx_glow',
                   nb.mul(nb.add(nb.mul(g.socket('Rest'), 0.3), nb.mul(scan_at(nb.div(sz, r1)), g.socket('ScanGlow'))),
                          nb.mul(dropg, g.socket('Shell'))))
    shell = _keep(nb, _tubes(nb, sp_, nb.float_to_int(c), radius=0.0025, res=3, cyclic=True),
                  nb.compare('GREATER_THAN', g.socket('Shell'), 0.001))
    geo = _join(nb, net, rings, shell)
    spin = nb.mul(nb.mul(barc, g.socket('Spin')), TAU)
    geo = nb.node('GeometryNodeTransform', {'Geometry': geo, 'Rotation': nb.xyz(0.0, 0.0, spin)}).outputs[0]
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _defaults(g, t)
    return t


# ------------------------------------------------------------------------------------ MX LEDCathedral (Eduard_ov)
def _arch_xz(nb, k, M, a, rho, Hs):
    """Point k (0 .. 2M+2) of a pointed arch's outline - up the left pillar, the left arc to the apex, the right arc
    down, the right pillar - for half-span a, arc radius rho (a: round, 2a: equilateral) springing at Hs -> (x, z)."""
    c = nb.sub(rho, a)                                                   # (the left arc's centre, right of the middle)
    phm = nb.math('ARCCOSINE', nb.clamp(nb.div(c, nb.math('MAXIMUM', rho, 0.001)), -1.0, 1.0))
    right = nb.compare('GREATER_THAN', k, M + 1.5)
    tl = nb.div(nb.clamp(nb.sub(k, 1.0), 0.0, float(M)), float(M))
    tr = nb.div(nb.clamp(nb.sub(2.0 * M + 1.0, k), 0.0, float(M)), float(M))
    ph = nb.mul(phm, nb.switch('FLOAT', right, tl, tr))
    x0 = nb.sub(c, nb.mul(rho, nb.math('COSINE', ph)))
    x = nb.switch('FLOAT', right, x0, nb.mul(x0, -1.0))
    end = nb.math('MAXIMUM', nb.compare('LESS_THAN', k, 0.5), nb.compare('GREATER_THAN', k, 2.0 * M + 1.5))
    z = nb.mul(nb.madd(rho, nb.math('SINE', ph), Hs), nb.sub(1.0, end))
    return x, z


def _screen_art(nb, g, C, src, wsrc, X, Z, bclk, kick, snare, gi):
    """Eduard_ov's G6 wall graphics at a place on the screen (X across -16/9 .. 16/9, Z up -1 .. 1) -> how lit (0..1):
    0 target rings, 1 nested diamonds, 2 twin rings (kick, snare), 3 the spectrum as bars, 4 a sun, 5 the waveform."""
    r = nb.math('SQRT', nb.madd(X, X, nb.mul(Z, Z)))

    def band01(v, w):                                                    # (a soft-edged band: 1 inside |v| < w)
        return nb.clamp(nb.div(nb.sub(w, nb.math('ABSOLUTE', v)), 0.03))
    g0 = nb.mul(band01(nb.sub(nb.math('FRACT', nb.sub(nb.mul(r, 2.2), nb.mul(bclk, 0.5))), 0.5), 0.17),
                nb.clamp(nb.sub(1.6, r)))
    d = nb.add(nb.math('ABSOLUTE', X), nb.math('ABSOLUTE', Z))
    g1 = band01(nb.sub(nb.math('FRACT', nb.sub(nb.mul(d, 1.8), nb.mul(bclk, 0.5))), 0.5), 0.15)
    r1 = nb.math('SQRT', nb.madd(nb.sub(X, 0.95), nb.sub(X, 0.95), nb.mul(Z, Z)))
    r2 = nb.math('SQRT', nb.madd(nb.add(X, 0.95), nb.add(X, 0.95), nb.mul(Z, Z)))
    g2 = nb.math('MAXIMUM', band01(nb.sub(r1, nb.madd(kick, 0.3, 0.42)), 0.07),
                 band01(nb.sub(r2, nb.madd(snare, 0.3, 0.42)), 0.07))
    g2 = nb.math('MAXIMUM', g2, nb.math('MAXIMUM', band01(r1, 0.1), band01(r2, 0.1)))
    col = nb.div(nb.math('ABSOLUTE', X), 16.0 / 9.0)
    lvb = _lvl(nb, g, C.spec_at(src, C.frame, nb.mul(nb.div(nb.math('FLOOR', nb.mul(col, 18.0)), 18.0),
                                                   nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.8))))
    g3 = nb.mul(nb.compare('LESS_THAN', nb.math('FRACT', nb.mul(col, 18.0)), 0.72),
                nb.compare('LESS_THAN', nb.math('ABSOLUTE', Z), nb.madd(lvb, 0.95, 0.04)))
    ang = nb.math('ARCTAN2', Z, X)
    rays = nb.mul(nb.compare('LESS_THAN', nb.math('FRACT', nb.add(nb.mul(ang, 14.0 / TAU), nb.mul(bclk, 0.125))),
                             0.45),
                  nb.mul(nb.compare('GREATER_THAN', r, 0.42), nb.compare('LESS_THAN', r, nb.madd(kick, 0.5, 1.05))))
    g4 = nb.math('MAXIMUM', rays, band01(r, nb.madd(kick, 0.08, 0.3)))
    w = nb.mul(C.wave_at(wsrc, nb.add(nb.div(C.frame, g.socket('FPS')), nb.mul(X, 0.012))), 1.7)
    g5 = nb.math('MAXIMUM', band01(nb.sub(Z, w), 0.07), nb.mul(band01(Z, 0.012), 0.3))
    return nb.index_switch(gi, [g0, g1, g2, g3, g4, g5])


def build_led_cathedral():
    t = new_tree('MX LEDCathedral')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: each arch\'s outline its bands (lows at the feet, highs at the apex), the wall\'s '
                   'bars', 'The hits that run down the arches and fire the sparks', 'The waveform the wall draws')
    g.panel('Hall')
    g.inp('Span', 'FLOAT', 8.0, 0.5, 100.0, subtype='DISTANCE', description='The arches\' width')
    g.inp('Springing', 'FLOAT', 3.6, 0.0, 100.0, subtype='DISTANCE', description='The height the arches spring from')
    g.inp('Pointed', 'FLOAT', 0.85, 0.5, 1.5, description='0.5: round arches; 1: equilateral (gothic); more: lancets')
    g.inp('Arches', 'INT', 10, 1, 64)
    g.inp('Spacing', 'FLOAT', 3.5, 0.2, 50.0, subtype='DISTANCE')
    g.inp('Near End', 'FLOAT', -2.0, -100.0, 100.0, subtype='DISTANCE', key='Near')
    g.inp('Frame', 'FLOAT', 0.42, 0.01, 4.0, subtype='DISTANCE', description='The stone frame\'s thickness')
    g.inp('Inset', 'FLOAT', 0.32, 0.0, 4.0, subtype='DISTANCE', description='How far inside the frame the glowing '
          'outline runs')
    g.inp('Outline', 'FLOAT', 0.028, 0.001, 0.5, subtype='DISTANCE', description='The glowing outline\'s thickness')
    g.inp('Rise In (m)', 'FLOAT', 4.0, 0.01, 100.0, key='RiseIn', description='A new arch rises out of the floor over '
          'this distance as it comes in at the far end')
    g.inp('Floor', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', description='The mirror floor')
    g.panel('LED Wall')
    g.inp('Screen Width', 'FLOAT', 9.0, 0.5, 100.0, subtype='DISTANCE', key='SW')
    g.inp('Pixels Across', 'INT', 64, 4, 512, key='PX')
    g.inp('Pixels Down', 'INT', 36, 4, 512, key='PY')
    g.inp('Pixel Gap', 'FLOAT', 0.14, 0.0, 0.9, subtype='FACTOR', key='Gap')
    g.inp('Screen Lift', 'FLOAT', 0.6, -10.0, 50.0, subtype='DISTANCE', key='Lift')
    g.inp('Screen Glow', 'FLOAT', 3.0, 0.0, 100.0, key='ScreenGlow')
    g.inp('Change Every (beats)', 'FLOAT', 4.0, 0.25, 64.0, key='Change', description='A new graphic this often '
          '(Eduard_ov: every bar)')
    g.inp('In the Drop', 'FLOAT', 2.0, 0.25, 64.0, key='ChangeDrop', description='... and this often in a drop')
    g.panel('Sparks')
    g.inp('Fountains', 'INT', 4, 0, 32, description='Spark fountains along the front of the stage, spraying on the '
          'hits')
    g.inp('Sparks', 'INT', 260, 1, 4000, description='Sparks in each')
    g.inp('Spark Life', 'FLOAT', 0.9, 0.1, 5.0, key='SparkLife', description='Seconds')
    g.inp('Spark Speed', 'FLOAT', 6.5, 0.0, 50.0, key='SparkSpeed', description='Metres a second up')
    g.inp('Spark Glow', 'FLOAT', 8.0, 0.0, 100.0, key='SparkGlow')
    g.panel('Light')
    _light_inputs(g, 25.0, 2.2, 0.3, 'How fast the light of a hit runs down the arches (metres a second)')
    _band_inputs(g, band=1.2)
    _flight_inputs(g, 0.25, 'arches', 'How fast you glide down the hall toward the wall')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Cathedral: dark stone, glowing outlines, the LED wall, a mirror floor, '
          'sparks')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    seed = g.socket('Seed')
    bclk = _smooth(nb, C, 'ch_beat')
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    snare = nb.math('MINIMUM', _smooth(nb, C, 'ch_snare'), 1.5)
    drop = _smooth(nb, C, 'ch_drop')
    dropg = nb.madd(drop, g.socket('DropGlow'), 1.0)
    hitn = _hitnow(nb, g, C, react)
    tsec = nb.div(C.frame, g.socket('FPS'))
    N = g.socket('Arches')
    sp = g.socket('Spacing')
    near = g.socket('Near')
    hall = nb.mul(N, sp)
    a = nb.mul(g.socket('Span'), 0.5)
    rho = nb.mul(nb.mul(a, 2.0), g.socket('Pointed'))
    Hs = g.socket('Springing')
    M = 14
    P = 2 * M + 3
    tiles = _travel(nb, g, C)
    nb.next_col()

    def arch_pts(inset, dy):
        """the arches' outlines as points (N x P): the frame (inset 0) or the glowing line inside it"""
        pts = nb.node('GeometryNodePoints', {'Count': _imul(nb, N, P), 'Radius': 0.01}).outputs[0]
        i = nb.index()
        j = nb.math('FLOOR', nb.div(i, float(P)))
        k = nb.math('FLOORED_MODULO', i, float(P))
        yj = nb.madd(nb.math('FRACT', nb.div(nb.sub(nb.add(j, 0.5), tiles), N)), hall, near)
        rise = nb.clamp(nb.div(nb.sub(nb.add(near, hall), yj), nb.math('MAXIMUM', g.socket('RiseIn'), 0.01)))
        x, z = _arch_xz(nb, k, M, nb.sub(a, inset), nb.sub(rho, inset), Hs)
        pos = nb.xyz(x, nb.add(yj, dy), nb.mul(z, rise))
        pts = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Position': pos}).outputs[0]
        return pts, j, k, yj, rise
    fp, fj, fk, fy, frise = arch_pts(0.0, 0.0)
    fp = _store_all(nb, fp, 0.0, 0.0, nb.div(fk, float(P - 1)), hitn)
    fp = nb.store(nb.store(fp, 'mx_part', 0.0), 'mx_glow', 0.0)
    quad = nb.node('GeometryNodeCurvePrimitiveQuadrilateral', {'Width': g.socket('Frame'),
                                                                'Height': g.socket('Frame')}).outputs[0]
    fcv = nb.node('GeometryNodePointsToCurves', {'Points': fp, 'Curve Group ID': nb.float_to_int(fj)}).outputs[0]
    frames = nb.node('GeometryNodeCurveToMesh', {'Curve': fcv, 'Profile Curve': quad, 'Fill Caps': True}).outputs[0]
    lp, lj, lk, ly, lrise = arch_pts(g.socket('Inset'), nb.mul(g.socket('Frame'), -0.55))
    u = nb.div(lk, float(P - 1))
    d, tt, ft = _moment(nb, g, C, ly)
    hit = _hits(nb, g, C, react, ft)
    band = nb.mul(nb.sub(1.0, nb.math('ABSOLUTE', nb.sub(nb.mul(u, 2.0), 1.0))), nb.mul(nb.sub(g.socket('Bands'), 1.0),
                                                                                      0.8))
    lvl = _lvl(nb, g, _spec_t(nb, C, src, ft, band))
    lit_ = nb.add(nb.madd(lvl, g.socket('BandGlow'), g.socket('Rest')), nb.mul(hit, g.socket('HitGlow')))
    lglow = nb.mul(nb.mul(lit_, dropg), lrise)
    lp = _store_all(nb, lp, nb.clamp(nb.madd(lvl, 0.6, nb.mul(hit, 0.5)), 0.0, 1.5), 0.0, u, hit)
    lp = nb.store(nb.store(lp, 'mx_part', 1.0), 'mx_glow', lglow)
    lines = _tubes(nb, lp, nb.float_to_int(lj), radius=g.socket('Outline'), res=4)
    nb.next_col()
    # ---- the floor: a black mirror under it all
    flr = nb.node('GeometryNodeMeshGrid', {'Size X': nb.add(g.socket('Span'), 8.0), 'Size Y': nb.add(hall, 30.0),
                                           'Vertices X': 2, 'Vertices Y': 2}).outputs['Mesh']
    flr = nb.node('GeometryNodeTransform', {'Geometry': flr,
                                            'Translation': nb.xyz(0.0, nb.madd(hall, 0.5, nb.add(near, 10.0)),
                                                                  -0.002)}).outputs[0]
    flr = _store_all(nb, flr, 0.0, 0.0, 0.0, hitn)
    flr = nb.store(nb.store(flr, 'mx_part', 3.0), 'mx_glow', 0.0)
    flr = _keep(nb, flr, nb.compare('GREATER_THAN', g.socket('Floor'), 0.5))
    nb.next_col()
    # ---- the LED wall: a grid of pixels showing one graphic at a time, a new one every bar (two beats in a drop)
    SW = g.socket('SW')
    SH = nb.mul(SW, nb.div(g.socket('PY'), g.socket('PX')))
    scr = nb.node('GeometryNodeMeshGrid', {'Size X': SW, 'Size Y': SH, 'Vertices X': nb.add(g.socket('PX'), 1),
                                           'Vertices Y': nb.add(g.socket('PY'), 1)}).outputs['Mesh']
    sx, sz_, _sz0 = nb.sep(nb.position())                    # (on the faces: each pixel's middle)
    X = nb.div(sx, nb.mul(SH, 0.5))
    Z = nb.div(sz_, nb.mul(SH, 0.5))
    every = nb.switch('FLOAT', nb.compare('GREATER_THAN', drop, 0.5), g.socket('Change'), g.socket('ChangeDrop'))
    block = nb.math('FLOOR', nb.div(bclk, every))
    gi = nb.float_to_int(nb.mul(nb.math('FRACT', nb.madd(block, 0.6180339, nb.mul(seed, 0.37))), 5.999))
    lit = _screen_art(nb, g, C, src, wsrc, X, Z, bclk, kick, snare, gi)
    sglow = nb.mul(nb.mul(lit, g.socket('ScreenGlow')), nb.mul(nb.madd(hitn, 0.7, 0.6), dropg))
    scr = nb.store(scr, 'mx_glow', sglow, domain='FACE')
    scr = nb.store(scr, 'mx_val', nb.clamp(nb.mul(lit, nb.madd(hitn, 0.45, 0.25)), 0.0, 1.5), domain='FACE')
    scr = nb.node('GeometryNodeSplitEdges', {'Mesh': scr}).outputs[0]
    scr = nb.node('GeometryNodeScaleElements', props={'domain': 'FACE'},
                  inputs={'Geometry': scr, 'Scale': nb.sub(1.0, g.socket('Gap'))}).outputs[0]
    scr = nb.store(nb.store(scr, 'mx_glow', nb.named('mx_glow')), 'mx_val', nb.named('mx_val'))
    scr = nb.store(nb.store(nb.store(scr, 'mx_age', 0.0), 'mx_u', 0.0), 'mx_kick', hitn)
    scr = nb.store(scr, 'mx_part', 2.0)
    ys = nb.add(nb.add(near, hall), 1.0)
    scr = nb.node('GeometryNodeTransform', {'Geometry': scr, 'Rotation': (math.pi / 2.0, 0.0, 0.0),
                                            'Translation': nb.xyz(0.0, ys, nb.madd(SH, 0.5, g.socket('Lift')))})
    scr = scr.outputs[0]
    # (the wall's black back and frame)
    back = nb.node('GeometryNodeMeshCube', {'Size': nb.xyz(nb.add(SW, 0.3), 0.2, nb.add(SH, 0.3))}).outputs['Mesh']
    back = nb.node('GeometryNodeTransform', {'Geometry': back,
                                             'Translation': nb.xyz(0.0, nb.add(ys, 0.12),
                                                                   nb.madd(SH, 0.5, g.socket('Lift')))}).outputs[0]
    back = _store_all(nb, back, 0.0, 0.0, 0.0, hitn)
    back = nb.store(nb.store(back, 'mx_part', 0.0), 'mx_glow', 0.0)
    nb.next_col()
    # ---- the spark fountains: each spark born on a slot of its own, flying only if a hit came at its birth
    NF = g.socket('Fountains')
    NS = g.socket('Sparks')
    spk = nb.node('GeometryNodePoints', {'Count': _imul(nb, _imul(nb, NF, NS), 2), 'Radius': 0.01}).outputs[0]
    i = nb.index()
    sid = nb.math('FLOOR', nb.div(i, 2.0))
    tail = nb.math('FLOORED_MODULO', i, 2.0)
    f = nb.math('FLOOR', nb.div(sid, NS))
    ids = nb.float_to_int(sid)
    life = nb.mul(g.socket('SparkLife'), _rand(nb, 0.6, 1.0, ids, nb.add(seed, 11)))
    age = nb.mul(nb.math('FRACT', nb.add(nb.div(tsec, life), _rand(nb, 0.0, 1.0, ids, nb.add(seed, 12)))), life)
    tb = nb.sub(tsec, age)
    hb = nb.math('MINIMUM', _at_t(nb, C, react, nb.mul(tb, g.socket('FPS')), sock=True), 1.5)
    on = nb.clamp(nb.mul(nb.sub(hb, 0.3), 2.5))
    vs = nb.mul(g.socket('SparkSpeed'), nb.madd(hb, 0.4, 0.7))
    vx = nb.mul(_rand(nb, -0.18, 0.18, ids, nb.add(seed, 13)), vs)
    vy = nb.mul(_rand(nb, -0.12, 0.12, ids, nb.add(seed, 14)), vs)
    vz = nb.mul(_rand(nb, 0.75, 1.0, ids, nb.add(seed, 15)), vs)
    at = nb.math('MAXIMUM', nb.sub(age, nb.mul(tail, 0.03)), 0.0)
    fx = nb.mul(nb.sub(f, nb.mul(nb.sub(NF, 1.0), 0.5)), nb.div(nb.add(SW, 1.0), nb.math('MAXIMUM', NF, 1.0)))
    px_ = nb.madd(vx, at, fx)
    py_ = nb.madd(vy, at, nb.sub(ys, 1.6))
    pz_ = nb.madd(vz, at, nb.mul(nb.mul(at, at), -4.9))
    spk = nb.node('GeometryNodeSetPosition', {'Geometry': spk, 'Position': nb.xyz(px_, py_, pz_)}).outputs[0]
    sgl = nb.mul(nb.mul(nb.mul(on, nb.sub(1.0, nb.div(age, life))), g.socket('SparkGlow')), dropg)
    spk = _store_all(nb, spk, 1.0, nb.div(age, life), 0.0, hb)
    spk = nb.store(nb.store(spk, 'mx_part', 4.0), 'mx_glow', sgl)
    spk = _keep(nb, spk, nb.math('MINIMUM', nb.compare('GREATER_THAN', on, 0.02),
                                 nb.compare('GREATER_THAN', pz_, 0.0)))
    sparks = _tubes(nb, spk, ids, radius=0.009, res=3)
    geo = _join(nb, frames, lines, flr, scr, back, sparks)
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _defaults(g, t)
    return t


# ------------------------------------------------------------------------------------ shared: lamps that light walls
def _falloff(nb, d2, reach):
    """A lamp's light at squared distance d2 (1 at the lamp, a quarter at `reach`): 1 / (1 + d2 / reach^2)^2."""
    q = nb.add(1.0, nb.div(d2, nb.math('MAXIMUM', nb.mul(reach, reach), 0.0001)))
    return nb.div(1.0, nb.mul(q, q))


def _cast_box(nb, size, at, part):
    b = nb.node('GeometryNodeMeshCube', {'Size': size}).outputs['Mesh']
    b = nb.node('GeometryNodeTransform', {'Geometry': b, 'Translation': at}).outputs[0]
    return nb.store(b, 'mx_part', float(part))


# ------------------------------------------------------------------------------------ MX Shaft (Max Hay)
def build_shaft():
    t = new_tree('MX Shaft')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: each level\'s lamps their band', 'The hits that climb the shaft as lamplight',
                   'The waveform (unused)')
    g.panel('Shaft')
    g.inp('Half Width', 'FLOAT', 3.0, 0.5, 50.0, subtype='DISTANCE', key='A', description='Half the shaft\'s width')
    g.inp('Level Height', 'FLOAT', 4.0, 0.5, 50.0, subtype='DISTANCE', key='Hl', description='A walkway every so many '
          'metres up')
    g.inp('Levels', 'INT', 18, 1, 200, description='How many show (the opening stands past the last)')
    g.inp('Near End', 'FLOAT', -3.0, -100.0, 100.0, subtype='DISTANCE', key='Near')
    g.inp('Walkway', 'FLOAT', 0.9, 0.0, 10.0, subtype='DISTANCE', description='The walkways\' width')
    g.inp('Girder Every', 'INT', 2, 0, 16, key='GirderEvery', description='A girder across the shaft every so many '
          'levels (0: none)')
    g.inp('Pipes', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', description='The pipes up the walls')
    g.panel('Lamps')
    g.inp('Lamp Height', 'FLOAT', 1.9, 0.0, 50.0, subtype='DISTANCE', key='LampH', description='The cage lamps\' '
          'height above each walkway')
    g.inp('Lamp Reach', 'FLOAT', 2.0, 0.05, 50.0, subtype='DISTANCE', key='Reach', description='How far a lamp\'s '
          'light spreads over the walls')
    g.inp('Lamp Light', 'FLOAT', 0.6, 0.0, 20.0, key='LampLight', description='How much the lamps light the walls')
    _light_inputs(g, 30.0, 2.0, 0.35, 'How fast the light of a hit climbs the shaft (metres a second)')
    _band_inputs(g, band=1.2)
    g.panel('Opening')
    g.inp('Opening Glow', 'FLOAT', 25.0, 0.0, 500.0, key='OpenGlow', description='The bright opening at the top')
    g.inp('Opening Size', 'FLOAT', 0.92, 0.0, 1.0, subtype='FACTOR', key='OpenSize')
    _flight_inputs(g, 0.5, 'levels', 'How fast you rise up the shaft')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Shaft: rusty riveted panels lit by the lamps, dark steel, the lamps, '
          'the opening')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    A = g.socket('A')
    Hl = g.socket('Hl')
    N = g.socket('Levels')
    near = g.socket('Near')
    L = nb.mul(N, Hl)
    tiles = _travel(nb, g, C)
    trav_m = nb.mul(tiles, Hl)
    dropg = nb.madd(_smooth(nb, C, 'ch_drop'), g.socket('DropGlow'), 1.0)
    hitn = _hitnow(nb, g, C, react)

    def lamp_y(n):
        return nb.madd(nb.sub(n, tiles), Hl, nb.add(near, g.socket('LampH')))

    def lamp_i(n):
        """level n's lamps (n counts the levels up the shaft: it stays with a level as it flies by)"""
        yl = lamp_y(n)
        d, tt, ft = _moment(nb, g, C, yl)
        hit = _hits(nb, g, C, react, ft)
        band = nb.mul(nb.math('FRACT', nb.mul(n, 0.6180339)), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.8))
        lvl = _lvl(nb, g, _spec_t(nb, C, src, ft, band))
        return nb.mul(nb.add(nb.madd(lvl, g.socket('BandGlow'), g.socket('Rest')), nb.mul(hit, g.socket('HitGlow'))),
                      dropg), lvl, hit
    nb.next_col()
    # ---- the walls: one wall made (along +y, across z, at x = -A), then turned to the four sides
    nu = nb.add(nb.float_to_int(nb.div(nb.mul(A, 2.0), 0.5)), 1)
    nv = nb.add(nb.float_to_int(nb.div(L, 0.5)), 1)
    wall = nb.node('GeometryNodeMeshGrid', {'Size X': nb.mul(A, 2.0), 'Size Y': L, 'Vertices X': nu,
                                            'Vertices Y': nv}).outputs['Mesh']
    gx, gy, _gz = nb.sep(nb.position())
    wy = nb.add(gy, nb.madd(L, 0.5, near))
    wall = nb.node('GeometryNodeSetPosition', {'Geometry': wall,
                                               'Position': nb.xyz(nb.mul(A, -1.0), wy, gx)}).outputs[0]
    py = nb.sep(nb.position())[1]
    pz = nb.sep(nb.position())[2]
    wall = nb.store(wall, 'mx_uv', nb.xyz(pz, nb.add(py, trav_m), 0.0), 'FLOAT_VECTOR')
    wall = _store_all(nb, wall, 0.0, 0.0, 0.0, hitn)
    wall = nb.store(nb.store(wall, 'mx_part', 0.0), 'mx_glow', 0.0)
    walls = [nb.node('GeometryNodeTransform', {'Geometry': nb.store(wall, 'mx_wall', float(k)),
                                               'Rotation': (0.0, k * math.pi / 2.0, 0.0)}).outputs[0]
             for k in range(4)]
    nb.next_col()
    # ---- one level's kit (walkway, rail, posts, cage lamps, pipe flanges), set at every level as it flies by
    W = g.socket('Walkway')
    ai = nb.sub(A, W)
    kit = []
    for k in range(4):                                                   # (the walkway round the four walls)
        ang = k * math.pi / 2.0
        # (along the left wall: x = -A + W/2, the full width; turned about y)
        slab = nb.node('GeometryNodeMeshCube', {'Size': nb.xyz(W, 0.08, nb.mul(A, 2.0))}).outputs['Mesh']
        slab = nb.node('GeometryNodeTransform', {'Geometry': slab,
                                                 'Translation': nb.xyz(nb.mul(nb.madd(W, -0.5, A), -1.0), 0.0, 0.0)})
        slab = nb.node('GeometryNodeTransform', {'Geometry': slab.outputs[0], 'Rotation': (0.0, ang, 0.0)}).outputs[0]
        kit.append(nb.store(slab, 'mx_part', 1.0))
        lamp = nb.node('GeometryNodeMeshCube', {'Size': (0.2, 0.3, 0.2)}).outputs['Mesh']
        lamp = nb.node('GeometryNodeTransform', {'Geometry': lamp,
                                                 'Translation': nb.xyz(nb.sub(0.13, A), g.socket('LampH'), 0.0)})
        lamp = nb.node('GeometryNodeTransform', {'Geometry': lamp.outputs[0], 'Rotation': (0.0, ang, 0.0)}).outputs[0]
        kit.append(nb.store(lamp, 'mx_part', 2.0))
        cage = nb.node('GeometryNodeMeshCube', {'Size': (0.26, 0.36, 0.26)}).outputs['Mesh']
        cage = nb.node('GeometryNodeMeshToCurve', {'Mesh': cage}).outputs[0]
        prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 4, 'Radius': 0.008}).outputs['Curve']
        cage = nb.node('GeometryNodeCurveToMesh', {'Curve': cage, 'Profile Curve': prof}).outputs[0]
        cage = nb.node('GeometryNodeTransform', {'Geometry': cage,
                                                 'Translation': nb.xyz(nb.sub(0.15, A), g.socket('LampH'), 0.0)})
        cage = nb.node('GeometryNodeTransform', {'Geometry': cage.outputs[0], 'Rotation': (0.0, ang, 0.0)}).outputs[0]
        kit.append(nb.store(cage, 'mx_part', 1.0))
    rail = nb.node('GeometryNodeCurvePrimitiveQuadrilateral', {'Width': nb.mul(ai, 2.0),
                                                                'Height': nb.mul(ai, 2.0)}).outputs[0]
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 6, 'Radius': 0.03}).outputs['Curve']
    rail = nb.node('GeometryNodeCurveToMesh', {'Curve': rail, 'Profile Curve': prof}).outputs[0]
    rail = nb.node('GeometryNodeTransform', {'Geometry': rail, 'Rotation': (math.pi / 2.0, 0.0, 0.0),
                                             'Translation': (0.0, 1.05, 0.0)}).outputs[0]
    kit.append(nb.store(rail, 'mx_part', 1.0))
    posts = nb.node('GeometryNodePoints', {'Count': 12, 'Radius': 0.01}).outputs[0]
    i = nb.index()
    side = nb.math('FLOOR', nb.div(i, 3.0))
    q = nb.mul(nb.sub(nb.math('FLOORED_MODULO', i, 3.0), 1.0), ai)
    pa = nb.mul(side, math.pi / 2.0)
    px0, pz0 = nb.mul(ai, -1.0), q
    ppos = nb.xyz(nb.sub(nb.mul(px0, nb.math('COSINE', pa)), nb.mul(pz0, nb.math('SINE', pa))), 0.52,
                  nb.madd(px0, nb.math('SINE', pa), nb.mul(pz0, nb.math('COSINE', pa))))
    posts = nb.node('GeometryNodeSetPosition', {'Geometry': posts, 'Position': ppos}).outputs[0]
    post = nb.node('GeometryNodeMeshCylinder', {'Vertices': 6, 'Radius': 0.025, 'Depth': 1.05}).outputs['Mesh']
    post = nb.node('GeometryNodeTransform', {'Geometry': post, 'Rotation': (math.pi / 2.0, 0.0, 0.0)}).outputs[0]
    posts = nb.node('GeometryNodeInstanceOnPoints', {'Points': posts, 'Instance': post}).outputs[0]
    kit.append(nb.store(nb.node('GeometryNodeRealizeInstances', {'Geometry': posts}).outputs[0], 'mx_part', 1.0))
    kit = _join(nb, *kit)
    # (the levels: N slots flown toward the camera, each knowing which level it is - n - for its lamps)
    lv = nb.node('GeometryNodePoints', {'Count': N, 'Radius': 0.01}).outputs[0]
    j = nb.index()
    n_of = nb.sub(j, nb.mul(N, nb.math('FLOOR', nb.div(nb.sub(j, tiles), N))))
    ylv = nb.madd(nb.sub(n_of, tiles), Hl, near)
    lv = nb.node('GeometryNodeSetPosition', {'Geometry': lv, 'Position': nb.xyz(0.0, ylv, 0.0)}).outputs[0]
    lv = nb.store(lv, 'mx_n', n_of)
    lvs = nb.node('GeometryNodeInstanceOnPoints', {'Points': lv, 'Instance': kit}).outputs[0]
    lvs = nb.node('GeometryNodeRealizeInstances', {'Geometry': lvs}).outputs[0]
    ii, lvl, hit = lamp_i(nb.named('mx_n'))
    lamp_on = nb.compare('EQUAL', nb.named('mx_part'), 2.0)
    lvs = nb.store(lvs, 'mx_glow', nb.mul(ii, lamp_on))
    lvs = _store_all(nb, lvs, nb.clamp(nb.madd(lvl, 0.6, nb.mul(hit, 0.5)), 0.0, 1.5), 0.0, 0.0, hit)
    lvs = nb.store(lvs, 'mx_lamp', 0.0)
    # girders: every so many levels, across the shaft (alternately along x and along z, off the middle)
    GE = g.socket('GirderEvery')
    gsel = nb.math('MINIMUM', nb.compare('GREATER_THAN', GE, 0.5),
                   nb.compare('LESS_THAN', nb.math('FLOORED_MODULO', nb.named('mx_n'), nb.math('MAXIMUM', GE, 1.0)),
                              0.5))
    gird = nb.node('GeometryNodeMeshCube', {'Size': nb.xyz(nb.mul(A, 2.0), 0.36, 0.26)}).outputs['Mesh']
    gird = nb.node('GeometryNodeTransform', {'Geometry': gird,
                                             'Translation': nb.xyz(0.0, nb.mul(Hl, 0.62), nb.mul(A, 0.42))}).outputs[0]
    gpts = _keep(nb, lv, gsel)
    gpar = nb.math('FLOORED_MODULO', nb.math('FLOOR', nb.div(nb.named('mx_n'), nb.math('MAXIMUM', GE, 1.0))), 2.0)
    girds = nb.node('GeometryNodeInstanceOnPoints', {'Points': gpts, 'Instance': gird,
                                                     'Rotation': nb.xyz(0.0, nb.mul(gpar, math.pi / 2.0), 0.0)})
    girds = nb.node('GeometryNodeRealizeInstances', {'Geometry': girds.outputs[0]}).outputs[0]
    girds = _store_all(nb, girds, 0.0, 0.0, 0.0, hitn)
    girds = nb.store(nb.store(nb.store(girds, 'mx_part', 1.0), 'mx_glow', 0.0), 'mx_lamp', 0.0)
    nb.next_col()
    # ---- the pipes up the walls (whole, so they need no flight: the rust on them slides with the walls)
    pp = nb.node('GeometryNodePoints', {'Count': 6, 'Radius': 0.01}).outputs[0]
    i = nb.index()
    spots = [(-1.0, -0.62, 0.11), (-1.0, -0.45, 0.07), (0.0, 0.5, 0.16), (1.0, 0.3, 0.09), (1.0, 0.48, 0.12),
             (2.0, -0.2, 0.1)]
    wsel = nb.index_switch(i, [float(s[0]) for s in spots])
    off = nb.index_switch(i, [s[1] for s in spots])
    prad = nb.index_switch(i, [s[2] for s in spots])
    wa = nb.mul(wsel, math.pi / 2.0)
    x0 = nb.sub(nb.madd(prad, 1.3, 0.04), A)
    z0 = nb.mul(off, A)
    ppos = nb.xyz(nb.sub(nb.mul(x0, nb.math('COSINE', wa)), nb.mul(z0, nb.math('SINE', wa))),
                  nb.madd(L, 0.5, near), nb.madd(x0, nb.math('SINE', wa), nb.mul(z0, nb.math('COSINE', wa))))
    pp = nb.node('GeometryNodeSetPosition', {'Geometry': pp, 'Position': ppos}).outputs[0]
    pp = nb.store(pp, 'mx_pr', prad)
    pipe = nb.node('GeometryNodeMeshCylinder', {'Vertices': 12, 'Radius': 1.0, 'Depth': nb.add(L, 2.0)}).outputs['Mesh']
    pipe = nb.node('GeometryNodeTransform', {'Geometry': pipe, 'Rotation': (math.pi / 2.0, 0.0, 0.0)}).outputs[0]
    pipes = nb.node('GeometryNodeInstanceOnPoints', {'Points': pp, 'Instance': pipe,
                                                     'Scale': nb.xyz(nb.named('mx_pr'), 1.0, nb.named('mx_pr'))})
    pipes = nb.node('GeometryNodeRealizeInstances', {'Geometry': pipes.outputs[0]}).outputs[0]
    pipes = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': pipes}).outputs[0]
    ppy = nb.sep(nb.position())[1]
    pipes = nb.store(pipes, 'mx_uv', nb.xyz(0.0, nb.add(ppy, trav_m), 1.0), 'FLOAT_VECTOR')
    pipes = _store_all(nb, pipes, 0.0, 0.0, 0.0, hitn)
    pipes = nb.store(nb.store(nb.store(pipes, 'mx_part', 1.0), 'mx_glow', 0.0), 'mx_lamp', 0.0)
    pipes = _keep(nb, _drop_attr(nb, pipes, 'mx_pr'), nb.compare('GREATER_THAN', g.socket('Pipes'), 0.5))
    # ---- the opening at the top: a bright square past the last level
    op = nb.node('GeometryNodeMeshGrid', {'Size X': nb.mul(nb.mul(A, 2.0), g.socket('OpenSize')),
                                          'Size Y': nb.mul(nb.mul(A, 2.0), g.socket('OpenSize')),
                                          'Vertices X': 2, 'Vertices Y': 2}).outputs['Mesh']
    op = nb.node('GeometryNodeTransform', {'Geometry': op, 'Rotation': (math.pi / 2.0, 0.0, 0.0),
                                           'Translation': nb.xyz(0.0, nb.add(nb.add(near, L), 0.5), 0.0)}).outputs[0]
    op = _store_all(nb, op, 1.0, 0.0, 0.0, hitn)
    op = nb.store(nb.store(nb.store(op, 'mx_part', 3.0), 'mx_glow',
                           nb.mul(g.socket('OpenGlow'), nb.madd(hitn, 0.25, 1.0))), 'mx_lamp', 0.0)
    # ---- the cage lamps' light on everything near them: the lamps of the three nearest levels, four a level
    steel = _join(nb, *walls, lvs, girds, pipes)
    qx, qy, qz = nb.sep(nb.position())
    n0 = nb.math('FLOOR', nb.add(nb.div(nb.sub(qy, nb.add(near, g.socket('LampH'))), Hl), nb.add(tiles, 0.5)))
    lw = nb.sub(A, 0.13)
    light = None
    for dn in (-1.0, 0.0, 1.0):
        n = nb.add(n0, dn)
        ii = lamp_i(n)[0]
        dy = nb.sub(qy, lamp_y(n))
        dy2 = nb.mul(dy, dy)
        fsum = None
        for lx, lz in ((-1.0, 0.0), (1.0, 0.0), (0.0, -1.0), (0.0, 1.0)):
            dx = nb.sub(qx, nb.mul(lw, lx)) if lx else qx
            dz = nb.sub(qz, nb.mul(lw, lz)) if lz else qz
            f = _falloff(nb, nb.add(nb.madd(dx, dx, nb.mul(dz, dz)), dy2), g.socket('Reach'))
            fsum = f if fsum is None else nb.add(fsum, f)
        c = nb.mul(ii, fsum)
        light = c if light is None else nb.add(light, c)
    steel = nb.store(steel, 'mx_lamp', nb.mul(light, g.socket('LampLight')))
    geo = _drop_attr(nb, _join(nb, steel, op), 'mx_n')
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _defaults(g, t)
    return t


# ------------------------------------------------------------------------------------ MX Dungeon (XVNI)
def build_dungeon():
    t = new_tree('MX Dungeon')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: each torch its band', 'The hits that run down the corridor as torch flares',
                   'The waveform (unused)')
    g.panel('Corridor')
    g.inp('Width', 'FLOAT', 3.0, 0.5, 50.0, subtype='DISTANCE')
    g.inp('Wall Height', 'FLOAT', 2.3, 0.2, 50.0, subtype='DISTANCE', key='Hw', description='Up to where the vault '
          'springs')
    g.inp('Length', 'FLOAT', 36.0, 2.0, 500.0, subtype='DISTANCE')
    g.inp('Near End', 'FLOAT', -2.0, -100.0, 100.0, subtype='DISTANCE', key='Near')
    g.inp('Eye Height', 'FLOAT', 1.6, 0.0, 20.0, subtype='DISTANCE', key='Eye', description='The floor this far '
          'below the camera')
    g.inp('Rib Every', 'FLOAT', 3.0, 0.3, 50.0, subtype='DISTANCE', key='RibEvery', description='An arch rib '
          'across the vault this often (a pair of torches between each two)')
    g.inp('Torch Height', 'FLOAT', 1.75, 0.0, 20.0, subtype='DISTANCE', key='TorchH')
    g.panel('Walk')
    g.inp('Bob', 'FLOAT', 0.035, 0.0, 1.0, subtype='DISTANCE', description='The head bobbing with each step (a step '
          'a beat)')
    g.inp('Sway', 'FLOAT', 0.015, 0.0, 1.0, subtype='DISTANCE')
    g.panel('Torches')
    g.inp('Torch Glow', 'FLOAT', 2.5, 0.0, 100.0, key='TorchGlow', description='The flames\' own glow')
    g.inp('Flicker', 'FLOAT', 0.35, 0.0, 1.0, subtype='FACTOR')
    g.inp('Torch Reach', 'FLOAT', 2.4, 0.05, 50.0, subtype='DISTANCE', key='Reach', description='How far a torch\'s '
          'light spreads over the stone')
    g.inp('Torch Light', 'FLOAT', 1.0, 0.0, 20.0, key='TorchLight', description='How much the torches light the stone')
    _light_inputs(g, 18.0, 1.2, 0.6, 'How fast a hit runs down the corridor, torch by torch (metres a second)')
    _band_inputs(g, band=0.8)
    _flight_inputs(g, 1.0, 'metres', 'How far you walk each beat (Ease: a step a beat)')
    g.panel('Look')
    g.inp('Fade (m)', 'FLOAT', 30.0, 1.0, 1000.0, key='Fade', description='The torchlight dies away this far down')
    g.inp('Material', 'MATERIAL', description='Dungeon: torch-lit stone blocks, a wet floor, iron, flames')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    bclk = _smooth(nb, C, 'ch_beat')
    tsec = nb.div(C.frame, g.socket('FPS'))
    dropg = nb.madd(_smooth(nb, C, 'ch_drop'), g.socket('DropGlow'), 1.0)
    hitn = _hitnow(nb, g, C, react)
    W2 = nb.mul(g.socket('Width'), 0.5)
    Hw = g.socket('Hw')
    L = g.socket('Length')
    near = g.socket('Near')
    RE = g.socket('RibEvery')
    trav = _travel(nb, g, C)                                         # (metres walked)
    tiles = nb.div(trav, RE)
    eye = g.socket('Eye')
    tx = nb.sub(W2, 0.14)                                            # (the torches' x, either side)
    tz = g.socket('TorchH')

    def torch_y(n):
        return nb.madd(nb.sub(nb.add(n, 0.5), tiles), RE, near)

    def torch_i(n, side):
        """torch n (counted down the corridor, stays with its torch), side 0 left / 1 right -> its light"""
        yt = torch_y(n)
        d, tt, ft = _moment(nb, g, C, yt)
        hit = _hits(nb, g, C, react, ft)
        tid = nb.madd(n, 2.0, side)
        band = nb.mul(nb.math('FRACT', nb.mul(tid, 0.4142136)), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.6))
        lvl = _lvl(nb, g, _spec_t(nb, C, src, ft, band))
        fl = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '2D'},
                     inputs={'Vector': nb.xyz(nb.mul(tsec, 7.0), nb.mul(tid, 3.7), 0.0), 'Scale': 1.0, 'Detail': 1.0})
        flick = nb.madd(nb.sub(fl.outputs['Fac'], 0.5), nb.mul(g.socket('Flicker'), 2.0), 1.0)
        fade = nb.sub(1.0, nb.map_range(nb.sub(yt, near), nb.mul(g.socket('Fade'), 0.5), g.socket('Fade'), 0.0, 1.0))
        lit_ = nb.add(nb.madd(lvl, g.socket('BandGlow'), g.socket('Rest')), nb.mul(hit, g.socket('HitGlow')))
        ii = nb.mul(nb.mul(lit_, nb.mul(flick, dropg)), fade)
        return ii, lvl, hit, flick

    def torch_light(px, py, pz):
        """the light of the four nearest torches at a place (squared falloff)"""
        n0 = nb.math('FLOOR', nb.sub(nb.add(nb.div(nb.sub(py, near), RE), tiles), 0.5))
        acc = None
        for dn in (0.0, 1.0):
            n = nb.add(n0, dn)
            yt = torch_y(n)
            for side, sx in ((0.0, -1.0), (1.0, 1.0)):
                ii = torch_i(n, side)[0]
                dx = nb.sub(px, nb.mul(tx, sx))
                dy = nb.sub(py, yt)
                dz = nb.sub(pz, tz)
                d2 = nb.add(nb.madd(dx, dx, nb.mul(dy, dy)), nb.mul(dz, dz))
                c = nb.mul(ii, _falloff(nb, d2, g.socket('Reach')))
                acc = c if acc is None else nb.add(acc, c)
        return nb.mul(acc, g.socket('TorchLight'))
    nb.next_col()
    # ---- the shell: walls and barrel vault as one grid along the corridor (s round the profile, y down it)
    P = nb.add(nb.mul(Hw, 2.0), nb.mul(W2, math.pi))
    ns = nb.add(nb.float_to_int(nb.div(P, 0.2)), 1)
    ny = nb.add(nb.float_to_int(nb.div(L, 0.3)), 1)
    shell = nb.node('GeometryNodeMeshGrid', {'Size X': P, 'Size Y': L, 'Vertices X': ns,
                                             'Vertices Y': ny}).outputs['Mesh']
    gx, gy, _gz = nb.sep(nb.position())
    s = nb.add(gx, nb.mul(P, 0.5))
    y = nb.add(gy, nb.madd(L, 0.5, near))
    th = nb.clamp(nb.div(nb.sub(s, Hw), W2), 0.0, math.pi)
    v_end = nb.add(Hw, nb.mul(W2, math.pi))
    on_left = nb.compare('LESS_THAN', s, Hw)
    on_right = nb.compare('GREATER_THAN', s, v_end)
    vx = nb.mul(nb.math('COSINE', th), nb.mul(W2, -1.0))
    vz = nb.madd(nb.math('SINE', th), W2, Hw)
    x = nb.switch('FLOAT', on_left, nb.switch('FLOAT', on_right, vx, W2), nb.mul(W2, -1.0))
    z = nb.switch('FLOAT', on_left, nb.switch('FLOAT', on_right, vz, nb.sub(P, s)), s)
    # (the blocks' coordinates stored before the grid is bent into the corridor: a field reads the positions where
    # it is used, so after Set Position s would be the bent x)
    shell = nb.store(shell, 'mx_uv', nb.xyz(s, nb.add(y, trav), 0.0), 'FLOAT_VECTOR')
    shell = nb.node('GeometryNodeSetPosition', {'Geometry': shell, 'Position': nb.xyz(x, y, z)}).outputs[0]
    shell = nb.store(nb.store(shell, 'mx_part', 0.0), 'mx_glow', 0.0)
    flr = nb.node('GeometryNodeMeshGrid', {'Size X': nb.mul(W2, 2.0), 'Size Y': L,
                                           'Vertices X': nb.add(nb.float_to_int(nb.div(W2, 0.15)), 1),
                                           'Vertices Y': ny}).outputs['Mesh']
    fx, fy, _fz = nb.sep(nb.position())
    fyy = nb.add(fy, nb.madd(L, 0.5, near))
    flr = nb.store(flr, 'mx_uv', nb.xyz(fx, nb.add(fyy, trav), 1.0), 'FLOAT_VECTOR')
    flr = nb.node('GeometryNodeSetPosition', {'Geometry': flr, 'Position': nb.xyz(fx, fyy, 0.0)}).outputs[0]
    flr = nb.store(nb.store(flr, 'mx_part', 1.0), 'mx_glow', 0.0)
    # (the ribs: arches of dressed stone across the vault, flown with the walk)
    NR = nb.add(nb.float_to_int(nb.div(L, RE), 'CEILING'), 1)
    MR = 16
    PR = MR + 5
    rp = nb.node('GeometryNodePoints', {'Count': _imul(nb, NR, PR), 'Radius': 0.01}).outputs[0]
    i = nb.index()
    rj = nb.math('FLOOR', nb.div(i, float(PR)))
    rk = nb.math('FLOORED_MODULO', i, float(PR))
    ry = nb.madd(nb.math('FRACT', nb.div(nb.sub(rj, tiles), NR)), nb.mul(NR, RE), near)
    ri = nb.sub(W2, 0.12)
    rth = nb.mul(nb.div(nb.clamp(nb.sub(rk, 2.0), 0.0, float(MR)), float(MR)), math.pi)
    rx = nb.switch('FLOAT', nb.compare('LESS_THAN', rk, 1.5),
                   nb.switch('FLOAT', nb.compare('GREATER_THAN', rk, MR + 2.5), nb.mul(nb.math('COSINE', rth),
                                                                                    nb.mul(ri, -1.0)), ri),
                   nb.mul(ri, -1.0))
    rz = nb.switch('FLOAT', nb.compare('LESS_THAN', rk, 1.5),
                   nb.switch('FLOAT', nb.compare('GREATER_THAN', rk, MR + 2.5), nb.madd(nb.math('SINE', rth), ri, Hw),
                             nb.mul(nb.sub(PR - 1.0, rk), Hw)),
                   nb.mul(rk, Hw))
    rp = nb.node('GeometryNodeSetPosition', {'Geometry': rp, 'Position': nb.xyz(rx, ry, rz)}).outputs[0]
    rp = nb.store(nb.store(rp, 'mx_part', 2.0), 'mx_glow', 0.0)
    rp = nb.store(rp, 'mx_uv', nb.xyz(nb.mul(rk, 0.3), nb.mul(rj, 1.7), 2.0), 'FLOAT_VECTOR')
    rq = nb.node('GeometryNodeCurvePrimitiveQuadrilateral', {'Width': 0.34, 'Height': 0.28}).outputs[0]
    rcv = nb.node('GeometryNodePointsToCurves', {'Points': rp, 'Curve Group ID': nb.float_to_int(rj)}).outputs[0]
    ribs = nb.node('GeometryNodeCurveToMesh', {'Curve': rcv, 'Profile Curve': rq, 'Fill Caps': True}).outputs[0]
    stone = _join(nb, shell, flr, ribs)
    sx_, sy_, sz_ = nb.sep(nb.position())
    stone = nb.store(stone, 'mx_lamp', torch_light(sx_, sy_, sz_))
    stone = _store_all(nb, stone, 0.0, 0.0, 0.0, hitn)
    nb.next_col()
    # ---- the torches: an iron bracket and a flame either side between the ribs
    NT = _imul(nb, NR, 2)
    tp = nb.node('GeometryNodePoints', {'Count': NT, 'Radius': 0.01}).outputs[0]
    i = nb.index()
    side = nb.math('FLOORED_MODULO', i, 2.0)
    slot = nb.math('FLOOR', nb.div(i, 2.0))
    n_t = nb.sub(slot, nb.mul(NR, nb.math('FLOOR', nb.div(nb.sub(slot, tiles), NR))))   # (its torch number)
    sx = nb.sub(nb.mul(side, 2.0), 1.0)
    tp = nb.node('GeometryNodeSetPosition', {'Geometry': tp,
                                             'Position': nb.xyz(nb.mul(tx, sx), torch_y(n_t), tz)}).outputs[0]
    ii, lvl, hit, flick = torch_i(n_t, side)
    tp = nb.store(nb.store(tp, 'mx_ti', ii), 'mx_fl', flick)
    tp = nb.store(nb.store(tp, 'mx_sx', sx), 'mx_lv', nb.clamp(nb.madd(lvl, 0.6, nb.mul(hit, 0.5)), 0.0, 1.5))
    tp = nb.store(tp, 'mx_hk', hit)                                     # (its own moment's hit: the delay line)
    # (the bracket: a box on the wall and a short stick leaning out; the flame: a stretched ball, its top drawn up)
    brk = _join(nb, _cast_box(nb, (0.06, 0.16, 0.22), (0.1, 0.0, -0.18), 3),
                _cast_box(nb, (0.24, 0.05, 0.05), (0.0, 0.0, -0.08), 3),
                _cast_box(nb, (0.09, 0.09, 0.07), (-0.06, 0.0, -0.02), 3))
    brk = nb.store(brk, 'mx_glow', 0.0)
    fla = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': 2}).outputs['Mesh']
    fp_ = nb.position()
    fx_, fy_, fz_ = nb.sep(fp_)
    fla = nb.node('GeometryNodeSetPosition', {'Geometry': fla,
                                              'Position': nb.xyz(nb.mul(fx_, 0.055), nb.mul(fy_, 0.055),
                                                                 nb.mul(nb.madd(nb.math('MAXIMUM', fz_, 0.0), 1.6, fz_),
                                                                        0.085))}).outputs[0]
    fla = nb.node('GeometryNodeTransform', {'Geometry': fla, 'Translation': (-0.06, 0.0, 0.07)}).outputs[0]
    fla = nb.store(nb.store(fla, 'mx_part', 4.0), 'mx_glow', 1.0)
    fla = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': fla}).outputs[0]
    torch = _join(nb, brk, fla)
    tins = nb.node('GeometryNodeInstanceOnPoints',
                   {'Points': tp, 'Instance': torch,
                    'Rotation': nb.xyz(0.0, 0.0, nb.mul(nb.sub(1.0, nb.mul(nb.math('FLOOR', side), 1.0)), math.pi))})
    tins = nb.node('GeometryNodeRealizeInstances', {'Geometry': tins.outputs[0]}).outputs[0]
    is_fl = nb.compare('EQUAL', nb.named('mx_part'), 4.0)
    # (the flame stretched by its flicker, about its own base)
    qx, qy, qz = nb.sep(nb.position())
    fb = nb.sub(tz, 0.015)
    tins = nb.node('GeometryNodeSetPosition', {'Geometry': tins, 'Selection': is_fl,
                                               'Position': nb.xyz(qx, qy, nb.madd(nb.sub(qz, fb), nb.named('mx_fl'),
                                                                                  fb))}).outputs[0]
    tins = nb.store(tins, 'mx_glow', nb.mul(nb.mul(nb.named('mx_ti'), g.socket('TorchGlow')), is_fl))
    tins = _store_all(nb, tins, nb.named('mx_lv'), 0.0, 0.0, nb.named('mx_hk'))
    tins = nb.store(nb.store(tins, 'mx_lamp', 0.0), 'mx_uv', (0.0, 0.0, 3.0), 'FLOAT_VECTOR')
    tins = _drop_attr(nb, tins, 'mx_ti', 'mx_fl', 'mx_sx', 'mx_lv', 'mx_hk')
    geo = _join(nb, stone, tins)
    # the walk: everything dips and sways with each step (the head bobbing), the floor this far below the eye
    stp = nb.math('ABSOLUTE', nb.math('SINE', nb.mul(bclk, math.pi)))
    off = nb.xyz(nb.mul(nb.math('SINE', nb.mul(bclk, math.pi)), nb.mul(g.socket('Sway'), -1.0)), 0.0,
                 nb.sub(nb.mul(stp, nb.mul(g.socket('Bob'), -1.0)), eye))
    geo = nb.node('GeometryNodeTransform', {'Geometry': geo, 'Translation': off}).outputs[0]
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _defaults(g, t)
    return t


BUILDERS = {'MX Tesseract': build_tesseract, 'MX FusionCore': build_fusion_core, 'MX HairTunnel': build_hair_tunnel,
            'MX HoloGlobe': build_holo_globe, 'MX LEDCathedral': build_led_cathedral, 'MX Shaft': build_shaft,
            'MX Dungeon': build_dungeon}
for _n, _b in BUILDERS.items():
    _b.version = V35_CHANGED.get(_n, V35_VERSION)
