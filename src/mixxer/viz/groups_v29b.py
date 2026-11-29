"""v29: tunnels whose light the music drives down them (Ducky 3D) - part b, as geometry-node visualizers. Each is a
tunnel the camera sits inside, and each is a delay line, the Cable Throat's way: the light d metres past where it is
born (the front, in view of the camera) shows the music of d / Light Speed seconds ago, so every hit is born as light
at the front on the frame of the hit and races away into the depth, several pulses in flight at once in a busy part
(the delayed channels are read between frames). The flight through the tunnel is a separate, calm motion: the
geometry scrolls toward the still camera at so many tiles (rings) a beat, linear in the beat clock (Ease 1; higher
gives a surge on each beat), and wraps, its far end fading into the haze. Each reads the baked audio like groups.py's
(MX_DATA_*: plays, scrubs and renders exactly, nothing running at render time) and stores mx_val / mx_age / mx_u /
mx_kick / mx_glow, so it wears any Surface and takes any Visualizer Effect.

  MX GreebleTube  Ducky 3D's sci-fi city tube: greebled blocks (boxes with their faces inset and pushed in and out)
                  lining the four walls of an open square tube, tilted and turning in place on the bar, in brick-
                  panelled metal with lit windows: the windows carry the music down the tube (each block its band, the
                  hits a wave of window light racing down all four walls, the drop lighting more of them)
  MX RingTunnel   Ducky 3D's ring tunnel: a stack of hairline rings the camera looks down, each ring a moment of the
                  song (the ring d metres in shows the music of d / Light Speed ago): the spectrum round it (lows at
                  the bottom, mirrored), every hit a bright ring flying away from the front, a few rings brighter on
                  their own drifting toward the camera; the bass bends the tunnel side to side (his wire tunnel);
                  v33: the sleeve (the solid wall round the rings) can wear its own surface lit by the rings' light -
                  HUD cells, cloud walls in layers, dirt - and carry piles of bones on its floor
  MX HexTunnel    Ducky 3D's hexagon-panel tunnel: three tubes of honeycomb panels (a cylinder's faces, some cut
                  finer, made hexagons by a dual mesh) round the camera's path, framed by golden edges that carry the
                  music: every hit a ring of lit edges racing into the depth, each panel its band, the snare lighting
                  a random few panels, the drop lighting the whole honeycomb; the tubes turn slowly against each other
"""
import math

from .groups import REACT_CHANNELS, SPEC_SOURCES, WAVE_SOURCES, Ctx, _join, _menu_default, data_inputs
from .groups_art import _rand, _store_all
from .groups_v26 import _mirror_band, _stepped
from .nodes import NB, Iface, new_tree

V29B_VERSION = 6          # v30: the Greeble Tube's blocks moved by the music (Hit Push, Band Push, Hit Grow,
                          # Hit Spin, Beat Turn); v31: its Shape Shift (the bricks of the blocks moving on the beat,
                          # the blocks still), the Ring Tunnel's Corners (a square loop of 90-degree turns); v32: the
                          # Ring Tunnel's Sleeve (solid) and Corner Every (the turns on the beat); v33: the sleeve's
                          # own surface, coordinates and layers, its HUD cells, the bone piles, Show Rings; v34: the
                          # Ring Tunnel's Wander (random bends, a burrow's), Lumps (a dug wall), Quake (shaken on the
                          # kick) and Roots (hanging from the roof)
V35_VERSIONS = {'MX GreebleTube': 7,      # v35: the Greeble Tube's Floor (round 8 on Contour City)
                'MX RingTunnel': 8}       # v37: the sleeve's Broken and Loose Tiles (round 10 on Tesseract HUD Tunnel);
                                          # v43: Spiral (Nautilus Rings) and Hit Burn (Azulejo Corners)
TAU = 2 * math.pi


# ------------------------------------------------------------------------------------ shared: the delay line
def _smooth(nb, C, name):
    """A channel between frames (the frames either side mixed by the fraction, as AUDIO_CTRL's linear keys)."""
    f0 = nb.math('FLOOR', C.frame)
    return nb.mixf(nb.sub(C.frame, f0), C.chan_at(name, f0), C.chan_at(name, nb.add(f0, 1.0)))


def _at_t(nb, C, name, ft, sock=False):
    """A channel at a song frame between frames (build_throat's chan_t): a pulse glides down the tunnel instead of
    stepping a frame at a time. `name` is an attribute name, or a name socket with sock=True."""
    f0 = nb.math('FLOOR', ft)
    at = C.chan_at_s if sock else C.chan_at
    return nb.mixf(nb.sub(ft, f0), at(name, f0), at(name, nb.add(f0, 1.0)))


def _spec_t(nb, C, src, ft, band):
    f0 = nb.math('FLOOR', ft)
    return nb.mixf(nb.sub(ft, f0), C.spec_at(src, f0, band), C.spec_at(src, nb.add(f0, 1.0), band))


def _peak(nb, C, wsrc, tt):
    """The waveform's peak round a moment (|w| over 16 ms: its envelope), the Cable Throat's light."""
    pk = None
    for dt in (-0.008, -0.004, 0.0, 0.004, 0.008):
        w = nb.math('ABSOLUTE', C.wave_at(wsrc, nb.add(tt, dt)))
        pk = w if pk is None else nb.math('MAXIMUM', pk, w)
    return pk


def _moment(nb, g, C, y):
    """Where y (along the tunnel) is in the delay line -> (depth past the birth point, the moment it shows in
    seconds, and as a song frame)."""
    d = nb.math('MAXIMUM', nb.sub(y, g.socket('From')), 0.0)
    tt = nb.sub(nb.div(C.frame, g.socket('FPS')), nb.div(d, nb.math('MAXIMUM', g.socket('LSpeed'), 0.01)))
    return d, tt, nb.mul(tt, g.socket('FPS'))


def _hits(nb, g, C, react, ft):
    """The hits of a moment: the channel reacted to, plus the snare at its share (clamped like the Cable Throat's)."""
    return nb.clamp(nb.madd(_at_t(nb, C, 'ch_snare', ft), g.socket('Snare'), _at_t(nb, C, react, ft, sock=True)),
                    0.0, 1.5)


def _light_inputs(g, speed, gain, rest, desc_speed):
    g.inp('Light Speed', 'FLOAT', speed, 1.0, 5000.0, key='LSpeed', description=desc_speed)
    g.inp('Light From', 'FLOAT', 0.0, -1000.0, 1000.0, subtype='DISTANCE', key='From',
          description='Where the light is born, along the tunnel (in view of the camera): the light d metres past it '
          'is d / Light Speed seconds old, everything nearer shows the moment itself')
    g.inp('Hit Glow', 'FLOAT', gain, 0.0, 50.0, key='HitGlow', description="How bright the light a hit sends down the "
          "tunnel is (the waveform's peaks are its light)")
    g.inp('Snare Hits', 'FLOAT', 0.7, 0.0, 4.0, key='Snare', description='How much the snare sends light too (the '
          'hits you react to send it at 1)')
    g.inp('Rest', 'FLOAT', rest, 0.0, 10.0, description='The glow between the hits')


def _flight_inputs(g, speed, unit, desc):
    g.panel('Flight')
    # (v55: the slider reaches what the presets fly at - Ring Corners' 36 rings a beat was off its end)
    g.inp('Speed (%s per beat)' % unit, 'FLOAT', speed, -64.0, 64.0, key='Speed', description=desc)
    g.inp('Ease', 'FLOAT', 1.0, 1.0, 8.0, description='1: an even glide at the tempo; higher: a surge on each beat, '
          'then a hold')


def _travel(nb, g, C):
    """Tiles flown so far: Speed x the beat clock, eased per beat (Ease 1: linear in the beat, constant speed)."""
    return nb.mul(_stepped(nb, _smooth(nb, C, 'ch_beat'), g.socket('Ease')), g.socket('Speed'))


def _bass_avg(nb, C):
    """The bass over the last half second (four frames an eighth of a second apart): it bends, never jitters."""
    step = nb.div(C.g.socket('FPS'), 8.0)
    b = None
    for q in range(4):
        v = C.chan_at('ch_bass', nb.sub(C.frame, nb.mul(step, float(q))))
        b = v if b is None else nb.add(b, v)
    return nb.mul(b, 0.25)


def _imul(nb, a, b):
    n = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY'})
    nb.set(n, 0, a)
    nb.set(n, 1, b)
    return n.outputs[0]


def _keep(nb, geo, keep, domain='POINT'):
    sel = nb.out(nb.node('FunctionNodeBooleanMath', props={'operation': 'NOT'}, inputs={0: keep}))
    return nb.node('GeometryNodeDeleteGeometry', props={'domain': domain, 'mode': 'ALL'},
                   inputs={'Geometry': geo, 'Selection': sel}).outputs[0]


def _loop_pose(nb, s, straight, rc):
    """v31: a place on the Ring Tunnel's square loop -> (x, y, heading): s metres along four straights joined by
    quarter circles of radius rc turning left (start at the origin heading +x; the loop closes after four)."""
    seg = nb.madd(rc, math.pi / 2.0, straight)
    u = nb.math('FLOORED_MODULO', s, nb.mul(seg, 4.0))
    i = nb.math('MINIMUM', nb.math('FLOOR', nb.div(u, seg)), 3.0)
    t = nb.sub(u, nb.mul(i, seg))
    arc = nb.compare('GREATER_THAN', t, straight)
    phi = nb.clamp(nb.div(nb.sub(t, straight), rc), 0.0, math.pi / 2.0)
    lx = nb.switch('FLOAT', arc, t, nb.madd(rc, nb.math('SINE', phi), straight))
    ly = nb.switch('FLOAT', arc, 0.0, nb.mul(rc, nb.sub(1.0, nb.math('COSINE', phi))))
    a = nb.mul(i, math.pi / 2.0)
    ca, sa = nb.math('COSINE', a), nb.math('SINE', a)
    A = nb.add(straight, rc)
    ii = nb.float_to_int(i)
    sx = nb.index_switch(ii, [0.0, A, nb.sub(A, rc), nb.mul(rc, -1.0)])
    sy = nb.index_switch(ii, [0.0, rc, nb.add(A, rc), A])
    x = nb.add(sx, nb.sub(nb.mul(lx, ca), nb.mul(ly, sa)))
    y = nb.add(sy, nb.madd(lx, sa, nb.mul(ly, ca)))
    return x, y, nb.add(a, nb.mul(phi, arc))


def _beat_corners(nb, bclk, v, cb, tbs, rc, even=None):
    """v34: the Ring Tunnel's Corner Every as a helper: metres flown round the square loop when every straight and
    its corner take cb beats at v metres a beat and the turn (the first tbs beats of them) starts on the beat ->
    (metres along the loop, the straights' length). v36 (round 9 on Tape Corners: "the speed on the corner changes
    be a bit smoother"): even (a socket, > 0.5) - the turn takes as long as its arc at the straights' speed, so the
    flight never surges round the corner."""
    cbs = nb.math('MAXIMUM', cb, 0.25)
    arc = nb.mul(rc, math.pi / 2.0)
    tb = nb.math('MINIMUM', nb.math('MAXIMUM', tbs, 0.05), nb.mul(cbs, 0.9))
    if even is not None:
        tb_e = nb.math('MINIMUM', nb.math('MAXIMUM', nb.div(arc, nb.math('MAXIMUM', nb.math('ABSOLUTE', v), 0.01)),
                                          0.05), nb.mul(cbs, 0.9))
        tb = nb.switch('FLOAT', nb.compare('GREATER_THAN', even, 0.5), tb, tb_e)
    kseg = nb.math('FLOOR', nb.div(bclk, cbs))
    lb = nb.sub(bclk, nb.mul(kseg, cbs))
    stl = nb.math('MAXIMUM', nb.mul(nb.sub(cbs, tb), v), 0.1)
    xt = nb.clamp(nb.div(lb, tb), 0.0, 1.0)
    x2 = nb.mul(xt, xt)
    x3 = nb.mul(x2, xt)
    mt = nb.mul(v, tb)
    h10 = nb.add(nb.madd(x2, -2.0, x3), xt)
    h01 = nb.madd(x3, -2.0, nb.mul(x2, 3.0))
    h11 = nb.sub(x3, x2)
    s_turn = nb.add(nb.mul(nb.add(h10, h11), mt), nb.mul(h01, arc))
    s_str = nb.madd(nb.sub(lb, tb), v, arc)
    s_loc = nb.switch('FLOAT', nb.compare('LESS_THAN', lb, tb), s_str, s_turn)
    return nb.add(nb.madd(kseg, nb.add(arc, stl), stl), s_loc), stl


def _corner_bend(nb, geo, cam_s, straight, rc, amount):
    """v34: geometry laid along +y (y the metres ahead of the camera, x to the side, z up) bent round the square loop:
    each point to where the loop is y metres past the camera's place on it, turned to the loop's heading there, as
    seen from the camera's place and heading (the Ring Tunnel's Corners, for any geometry). amount mixes it in."""
    px, py, pz = nb.sep(nb.position())
    cx, cy0, ch = _loop_pose(nb, cam_s, straight, rc)
    qx, qy, qh = _loop_pose(nb, nb.add(cam_s, py), straight, rc)
    dx, dy = nb.sub(qx, cx), nb.sub(qy, cy0)
    cc, sc = nb.math('COSINE', ch), nb.math('SINE', ch)
    fwd = nb.madd(dx, cc, nb.mul(dy, sc))
    left = nb.sub(nb.mul(dy, cc), nb.mul(dx, sc))
    th = nb.sub(qh, ch)
    bent = nb.xyz(nb.sub(nb.mul(px, nb.math('COSINE', th)), left), nb.madd(px, nb.math('SINE', th), fwd), pz)
    return nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Position': nb.mixv(amount, nb.position(),
                                                                                     bent)}).outputs[0]


# ------------------------------------------------------------------------------------ MX RingTunnel (Ducky 3D)
def _euler_rot(nb, x, y, z):
    return nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(x, y, z)}).outputs[0]


def _rotate_rot(nb, rot, by):
    """rot turned by `by` about the world axes (by after rot)."""
    return nb.node('FunctionNodeRotateRotation', props={'rotation_space': 'GLOBAL'},
                   inputs={'Rotation': rot, 'Rotate By': by}).outputs[0]


def _bone(nb):
    """v33: one bone along x, a unit long: a shaft with two knobbed ends."""
    line = nb.node('GeometryNodeCurvePrimitiveLine', {'Start': (-0.42, 0.0, 0.0), 'End': (0.42, 0.0, 0.0)}).outputs[0]
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 6, 'Radius': 0.045}).outputs['Curve']
    shaft = nb.node('GeometryNodeCurveToMesh', {'Curve': line, 'Profile Curve': prof, 'Fill Caps': True}).outputs[0]
    parts = [shaft]
    for sx in (-0.44, 0.44):
        for sy in (-0.045, 0.045):
            k = nb.node('GeometryNodeMeshUVSphere', {'Segments': 8, 'Rings': 5, 'Radius': 0.068}).outputs['Mesh']
            parts.append(nb.node('GeometryNodeTransform', {'Geometry': k, 'Translation': (sx, sy, 0.0),
                                                           'Scale': (1.0, 1.0, 0.8)}).outputs[0])
    return _join(nb, *parts)


def _skull(nb):
    """v33: a skull in bone units (a cranium and a jaw), its face toward -y; mx_sk marks it for the eye sockets."""
    cr = nb.node('GeometryNodeMeshUVSphere', {'Segments': 14, 'Rings': 9, 'Radius': 0.2}).outputs['Mesh']
    cr = nb.node('GeometryNodeTransform', {'Geometry': cr, 'Translation': (0.0, 0.0, 0.2),
                                           'Scale': (0.82, 1.0, 0.86)}).outputs[0]
    jaw = nb.node('GeometryNodeMeshCube', {'Size': (0.2, 0.16, 0.1), 'Vertices X': 2, 'Vertices Y': 2,
                                           'Vertices Z': 2}).outputs['Mesh']
    jaw = nb.node('GeometryNodeTransform', {'Geometry': jaw, 'Translation': (0.0, -0.1, 0.06)}).outputs[0]
    return nb.store(_join(nb, cr, jaw), 'mx_sk', 1.0)


def _n1(nb, w, detail=1.5):
    """v34: a smooth 1D noise round 0 (about -0.5..0.5)."""
    nz = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '1D'},
                 inputs={'W': w, 'Scale': 1.0, 'Detail': detail, 'Roughness': 0.5})
    return nb.sub(nb.out(nz, 'Fac'), 0.5)


def _wander(nb, g, s_w, s_c, ry, off):
    """v34: Wander - the tunnel's middle line a smooth 1D noise of the distance along it (fixed to the world, so you
    fly through its bends), seen from the camera's place on it: minus the line's place and slope there, so you
    always look down the tunnel where you are and the bends ahead sweep toward you."""
    wl = nb.math('MAXIMUM', g.socket('WanderLen'), 0.1)
    amp = nb.mul(g.socket('Wander'), 3.0)

    def f(s):
        return nb.mul(_n1(nb, nb.add(nb.div(s, wl), off)), amp)
    slope = nb.div(nb.sub(f(nb.add(s_c, 0.5)), f(nb.sub(s_c, 0.5))), 1.0)
    return nb.sub(nb.sub(f(s_w), f(s_c)), nb.mul(slope, ry))


def _lump(nb, g, vec):
    """v34: Lumps - the sleeve's radius x this (a 3D noise on its place on the cylinder, fixed to the world): a wall
    dug out of the earth, not a pipe. 1 with Lumps 0."""
    nz = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '3D'},
                 inputs={'Vector': vec, 'Scale': nb.div(1.0, nb.math('MAXIMUM', g.socket('LumpSize'), 0.01)),
                         'Detail': 2.0, 'Roughness': 0.5})
    return nb.madd(nb.sub(nb.out(nz, 'Fac'), 0.5), nb.mul(g.socket('Lumps'), 2.0), 1.0)


def _corner_place(nb, g, geo, lx, lz):
    """The Ring Tunnel's points placed at (lx, their y, lz) in their ring's frame: straight, or (Corners) turned to
    the ring's heading at its place on the loop (the rings' own sums, as the bone piles do)."""
    _px, py, _pz = nb.sep(nb.position())
    th = nb.named('mx_ch')
    ct, st_ = nb.math('COSINE', th), nb.math('SINE', th)
    up, cor = g.socket('TurnUp'), g.socket('Corners')
    yaw = nb.xyz(nb.mul(lx, ct), nb.mul(lx, st_), lz)
    pitch = nb.xyz(lx, nb.mul(nb.mul(lz, st_), -1.0), nb.mul(lz, ct))
    cpos = nb.vmath('ADD', nb.named('mx_cc', 'FLOAT_VECTOR'), nb.mixv(up, yaw, pitch))
    geo = nb.node('GeometryNodeSetPosition', {'Geometry': geo,
                                              'Position': nb.mixv(cor, nb.xyz(lx, py, lz), cpos)}).outputs[0]
    tht = nb.mul(th, cor)
    return geo, _euler_rot(nb, nb.mul(tht, up), 0.0, nb.mul(tht, nb.sub(1.0, up)))


def _roots(nb, g, C, rings, Rs0, seed, own, bass):
    """v34: Roots - by a share of the rings, a bundle of roots hanging from the roof: thin wiggling strands growing
    out of the earth above (from inside it, so each comes out wherever the lumpy wall is), tapering to a tip, swaying
    a little on the bass; placed and turned with the ring like the bone piles. mx_part 3, mx_lp their own
    coordinates, mx_glow the ring's fade."""
    rid = nb.float_to_int(nb.named('mx_rid'))
    pick = nb.compare('LESS_THAN', _rand(nb, 0.0, 1.0, rid, nb.math('ADD', seed, 91.0)), g.socket('Roots'))
    pts = _keep(nb, rings, pick)
    pts, r_t = _corner_place(nb, g, pts, nb.named('mx_bx'), nb.named('mx_bz'))
    r_roll = _euler_rot(nb, 0.0, _rand(nb, -0.6, 0.6, rid, nb.math('ADD', seed, 92.0)), 0.0)
    rot = _rotate_rot(nb, r_roll, r_t)
    # the bundle: K strands of P points, from inside the earth above down past the roof
    K, P = 7, 9
    idx = nb.index()
    si = nb.float_to_int(nb.math('FLOOR', nb.div(idx, float(P))))
    pj = nb.math('FLOORED_MODULO', idx, float(P))
    q = nb.div(pj, float(P - 1))
    a = _rand(nb, -0.8, 0.8, si, 93)
    top = nb.mul(Rs0, nb.madd(g.socket('Lumps'), 0.9, 1.04))
    deep = nb.madd(nb.mul(Rs0, g.socket('Lumps')), 1.0, 0.12)
    L = nb.add(deep, nb.mul(_rand(nb, 0.3, 1.0, si, 94), g.socket('RootLen')))
    hang = nb.mul(q, L)
    wig = nb.mul(nb.mul(q, 0.09), nb.mul(g.socket('RootLen'), 1.0))
    bx = nb.madd(nb.math('SINE', a), top, nb.mul(wig, _n1(nb, nb.madd(q, 3.0, nb.mul(si, 7.3)))))
    by = nb.madd(_rand(nb, -0.45, 0.45, si, 95), 1.0, nb.mul(wig, _n1(nb, nb.madd(q, 3.0, nb.madd(si, 7.3, 50.0)))))
    bz = nb.sub(nb.mul(nb.math('COSINE', a), top), hang)
    sp_ = nb.node('GeometryNodePoints', {'Count': K * P, 'Position': nb.xyz(bx, by, bz), 'Radius': 0.01}).outputs[0]
    sp_ = nb.store(sp_, 'mx_q', q)
    sp_ = nb.store(sp_, 'mx_rw', nb.mul(_rand(nb, 0.022, 0.06, si, 96), nb.madd(q, -0.8, 1.0)))
    crv = nb.node('GeometryNodePointsToCurves', {'Points': sp_, 'Curve Group ID': si, 'Weight': pj}).outputs[0]
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 5, 'Radius': 1.0}).outputs['Curve']
    strands = nb.node('GeometryNodeCurveToMesh', {'Curve': crv, 'Profile Curve': prof, 'Scale': nb.named('mx_rw'),
                                                  'Fill Caps': True}).outputs[0]
    strands = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': strands, 'Shade Smooth': True}).outputs[0]
    strands = nb.store(strands, 'mx_lp', nb.position(), data_type='FLOAT_VECTOR')
    out = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': strands, 'Rotation': rot,
                                                   'Scale': _rand(nb, 0.8, 1.25, rid, nb.math('ADD', seed, 97.0))
                                                   }).outputs[0]
    out = nb.node('GeometryNodeRealizeInstances', {'Geometry': out}).outputs[0]
    # (the sway: each bundle at a phase of its own, the tips most, on the bass)
    tq = nb.div(C.frame, g.socket('FPS'))
    ph = _rand(nb, 0.0, 1.0, nb.float_to_int(nb.named('mx_rid')), nb.math('ADD', seed, 98.0))
    sw = nb.mul(nb.mul(nb.mul(nb.named('mx_q'), nb.named('mx_q')), nb.madd(bass, 0.16, 0.03)),
                nb.math('SINE', nb.mul(nb.madd(tq, 0.45, ph), TAU)))
    out = nb.node('GeometryNodeSetPosition', {'Geometry': out, 'Offset': nb.xyz(sw, 0.0, 0.0)}).outputs[0]
    out = nb.store(out, 'mx_part', 3.0)
    out = nb.store(out, 'mx_glow', nb.mul(nb.named('mx_lift'), own))
    for a_ in ('mx_hit', 'mx_rest', 'mx_lift', 'mx_rr', 'mx_ft', 'mx_d', 'mx_rid', 'mx_bx', 'mx_bz', 'mx_cc', 'mx_ch',
               'mx_q', 'mx_rw'):
        out = nb.node('GeometryNodeRemoveAttribute', {'Geometry': out, 'Name': a_}).outputs[0]
    return out


def _bone_piles(nb, g, rings, R, Rs, seed, own):
    """v33: Bone Piles - by a share of the rings (picked by their own number, so a pile keeps its ring as it flies),
    a heap of Bones bones with a skull on top on the sleeve's floor, a little to the side, tilted to the curve of the
    floor; placed and turned with the ring round the corners (as the rings are). mx_part 2, mx_lp its own
    coordinates (the shader's), mx_glow the ring's fade."""
    rid = nb.float_to_int(nb.named('mx_rid'))
    pick = nb.compare('LESS_THAN', _rand(nb, 0.0, 1.0, rid, nb.math('ADD', seed, 71.0)), g.socket('Piles'))
    piles = _keep(nb, rings, pick)
    xo = nb.mul(_rand(nb, -0.42, 0.42, rid, nb.math('ADD', seed, 72.0)), R)
    flo = nb.math('SQRT', nb.math('MAXIMUM', nb.sub(nb.mul(Rs, Rs), nb.mul(xo, xo)), 0.0))
    # (v34: on the lumpy floor where it is, and with the tunnel's wander)
    lf = _lump(nb, g, nb.xyz(xo, nb.mul(flo, -1.0), nb.mul(nb.named('mx_rid'), g.socket('Spacing'))))
    lx = nb.madd(xo, lf, nb.named('mx_bx'))
    lz = nb.madd(nb.mul(flo, -0.985), lf, nb.named('mx_bz'))
    _px, py, _pz = nb.sep(nb.position())
    th = nb.named('mx_ch')
    ct, st_ = nb.math('COSINE', th), nb.math('SINE', th)
    up, cor = g.socket('TurnUp'), g.socket('Corners')
    yaw = nb.xyz(nb.mul(lx, ct), nb.mul(lx, st_), lz)
    pitch = nb.xyz(lx, nb.mul(nb.mul(lz, st_), -1.0), nb.mul(lz, ct))
    cpos = nb.vmath('ADD', nb.named('mx_cc', 'FLOAT_VECTOR'), nb.mixv(up, yaw, pitch))
    piles = nb.node('GeometryNodeSetPosition', {'Geometry': piles,
                                                'Position': nb.mixv(cor, nb.xyz(lx, py, lz), cpos)}).outputs[0]
    tht = nb.mul(th, cor)
    r_t = _euler_rot(nb, nb.mul(tht, up), 0.0, nb.mul(tht, nb.sub(1.0, up)))
    r_f = _euler_rot(nb, 0.0, nb.math('ARCSINE', nb.clamp(nb.div(nb.mul(xo, -1.0), Rs), -1.0, 1.0)), 0.0)
    r_y = _euler_rot(nb, 0.0, 0.0, _rand(nb, 0.0, TAU, rid, nb.math('ADD', seed, 73.0)))
    rot = _rotate_rot(nb, _rotate_rot(nb, r_y, r_f), r_t)
    # the heap: bones strewn in a disc, piled higher in the middle, a skull on top
    bp = nb.node('GeometryNodePoints', {'Count': g.socket('Bones'), 'Radius': 0.01}).outputs[0]
    bi = nb.index()
    rr = nb.math('SQRT', _rand(nb, 0.0, 1.0, bi, 81))
    aa = _rand(nb, 0.0, TAU, bi, 82)
    hz = nb.madd(nb.mul(nb.sub(1.0, rr), _rand(nb, 0.0, 1.0, bi, 83)), 0.22, 0.03)
    bp = nb.node('GeometryNodeSetPosition', {'Geometry': bp, 'Position': nb.xyz(
        nb.mul(nb.mul(rr, nb.math('COSINE', aa)), 0.55), nb.mul(nb.mul(rr, nb.math('SINE', aa)), 0.55), hz)}).outputs[0]
    brot = _euler_rot(nb, _rand(nb, -0.5, 0.5, bi, 84), _rand(nb, -0.35, 0.35, bi, 85), _rand(nb, 0.0, TAU, bi, 86))
    heap = nb.node('GeometryNodeInstanceOnPoints', {'Points': bp, 'Instance': _bone(nb), 'Rotation': brot,
                                                    'Scale': _rand(nb, 0.6, 1.15, bi, 87)}).outputs[0]
    heap = nb.node('GeometryNodeRealizeInstances', {'Geometry': heap}).outputs[0]
    sk = nb.node('GeometryNodeTransform', {'Geometry': _skull(nb), 'Translation': (0.05, -0.05, 0.16)}).outputs[0]
    heap = _join(nb, heap, sk)
    heap = nb.store(heap, 'mx_lp', nb.position(), data_type='FLOAT_VECTOR')
    out = nb.node('GeometryNodeInstanceOnPoints', {'Points': piles, 'Instance': heap, 'Rotation': rot,
                                                   'Scale': nb.mul(g.socket('BoneSize'),
                                                                   _rand(nb, 0.85, 1.2, rid, nb.math('ADD', seed, 74.0)))
                                                   }).outputs[0]
    out = nb.node('GeometryNodeRealizeInstances', {'Geometry': out}).outputs[0]
    out = nb.store(out, 'mx_part', 2.0)
    out = nb.store(out, 'mx_glow', nb.mul(nb.named('mx_lift'), own))
    for a_ in ('mx_hit', 'mx_rest', 'mx_lift', 'mx_rr', 'mx_ft', 'mx_d', 'mx_rid', 'mx_bx', 'mx_bz', 'mx_cc', 'mx_ch'):
        out = nb.node('GeometryNodeRemoveAttribute', {'Geometry': out, 'Name': a_}).outputs[0]
    return out


def build_ring_tunnel():
    t = new_tree('MX RingTunnel')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum round each ring: lows at the bottom, highs at the '
          'top, mirrored left and right')
    g.inp('React To', 'MENU', key='React', description='The hits that send a bright ring flying down the tunnel')
    g.inp('Waveform', 'MENU', key='WSource', description="The waveform whose peaks are the light of those rings")
    g.panel('Rings')
    g.inp('Rings', 'INT', 240, 4, 4000, description='Rings in the tunnel (Ducky 3D: 160 in a shorter stack)')
    g.inp('Spacing', 'FLOAT', 0.15, 0.01, 20.0, subtype='DISTANCE', description='From one ring to the next')
    g.inp('Radius', 'FLOAT', 3.0, 0.05, 100.0, subtype='DISTANCE')
    g.inp('Points', 'INT', 96, 8, 1024, description='Points round each ring')
    g.inp('Near End', 'FLOAT', -2.0, -1000.0, 1000.0, subtype='DISTANCE', key='Near',
          description='Where the nearest ring is (just behind the camera)')
    g.inp('Bass Sway', 'FLOAT', 1.5, 0.0, 50.0, subtype='DISTANCE', key='Sway',
          description="How far the bass bends the far end of the tunnel side to side (his wire tunnel's bend)")
    g.inp('Wander', 'FLOAT', 0.0, 0.0, 50.0, subtype='DISTANCE', description='v34: how far the tunnel wanders side '
          'to side (and up and down) as it runs - random bends, a burrow\'s, flown through (0: straight)')
    g.inp('Wander Length', 'FLOAT', 14.0, 0.5, 1000.0, subtype='DISTANCE', key='WanderLen', description='v34: how '
          'long a bend of the wander is')
    g.inp('Wander Up', 'FLOAT', 0.6, 0.0, 1.0, subtype='FACTOR', key='WanderUp', description='v34: how much of the '
          'wander goes up and down (1: as much as to the side)')
    g.inp('Quake', 'FLOAT', 0.0, 0.0, 5.0, subtype='DISTANCE', description='v34: how far the tunnel shakes on the '
          'kick - the earth round you shaking')
    g.inp('Corners', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='v31: 1: the tunnel runs round a square '
          'loop, turning a sharp 90 degrees at every corner - you fly round all four and back to the start')
    g.inp('Straight', 'FLOAT', 30.0, 1.0, 1000.0, subtype='DISTANCE', description='v31: the straight between two '
          'corners')
    g.inp('Corner Radius', 'FLOAT', 6.0, 0.1, 100.0, subtype='DISTANCE', key='CornerR', description='v31: how tight '
          'the corners are (at least twice the tunnel\'s radius, or the rings cross inside the turn)')
    g.inp('Turn Up', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='TurnUp', description='v31: 0: the corners turn '
          'to the side; 1: they turn upward - a loop of four 90-degree climbs')
    g.inp('Corner Every (beats)', 'FLOAT', 0.0, 0.0, 64.0, key='CornerBeats', description='v32: 0: the straights '
          'are Straight long; else a straight and its corner take this many beats at the tunnel\'s speed and every '
          'turn starts on the beat (4: one a bar, the loop of four every four bars)')
    g.inp('Turn Beats', 'FLOAT', 0.5, 0.05, 16.0, key='TurnBeats', description='v32: with Corner Every, the beats '
          'a turn takes (from the beat it starts on): short = a whip round the corner')
    g.inp('Sleeve', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='v32: 1: a black wall just outside the '
          'rings - the tunnel solid, so a turn ahead stays hidden until you are in it')
    g.inp('Sleeve Layers', 'INT', 1, 1, 4, key='SleeveLayers', description='v33: walls one outside the other (a '
          'see-through Sleeve Material - cloud - shows them all)')
    g.inp('Layer Gap', 'FLOAT', 0.3, 0.0, 4.0, key='LayerGap', description="v33: each wall this share of the radius "
          "further out than the last")
    g.inp('Sleeve Cells', 'INT', 24, 4, 256, key='SleeveCells', description='v33: cells round the sleeve - its '
          'texture coordinates (mx_uv, a cell a unit: the HUD Masks surface draws its grid on them)')
    g.inp('Cell Rings', 'FLOAT', 0.06, 0.0, 1.0, subtype='FACTOR', key='CellRings', description='v33: the share of '
          "the sleeve's cells that hold quartered HUD rings")
    g.inp('Cell Panels', 'FLOAT', 0.04, 0.0, 1.0, subtype='FACTOR', key='CellPanels', description='v33: the share '
          'that hold lit HUD panels')
    g.inp('Bone Piles', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='Piles', description='v33: the share of the '
          'rings with a pile of bones on the floor by them (they fly with the tunnel, round the corners too)')
    g.inp('Bones', 'INT', 14, 1, 64, description='v33: bones in a pile (and a skull on top)')
    g.inp('Bone Size', 'FLOAT', 0.5, 0.05, 5.0, subtype='DISTANCE', key='BoneSize', description='v33: how long a bone '
          'is')
    g.inp('Lumps', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='v34: how lumpy the sleeve\'s wall is - a '
          'burrow dug out of the earth, not a pipe (a share of its radius)')
    g.inp('Lump Size', 'FLOAT', 1.2, 0.05, 50.0, subtype='DISTANCE', key='LumpSize', description='v34: how big the '
          'lumps are')
    g.inp('Roots', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='v34: the share of the rings with a bundle of '
          'roots hanging from the roof by them (swaying a little on the bass)')
    g.inp('Root Length', 'FLOAT', 0.8, 0.05, 10.0, subtype='DISTANCE', key='RootLen', description='v34: how far the '
          'roots hang down')
    g.inp('Show Rings', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', key='ShowRings', description='v33: 0 hides the rings '
          'of light: only the sleeve (and the bones) left')
    g.inp('Spiral', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='v43 (Nautilus Rings): 1 coils the tunnel '
          'into a logarithmic spiral turning left - every turn the same tunnel smaller by Spiral Shrink, so it winds '
          'in for ever toward its middle, Nautilus\'s stair')
    g.inp('Spiral Turn', 'FLOAT', 48.0, 4.0, 2000.0, subtype='DISTANCE', key='SpiralTurn', description='v43: the '
          'tunnel a turn takes, at the camera\'s size (at least 13 times the radius, or the rings cross inside)')
    g.inp('Spiral Shrink', 'FLOAT', 0.5, 0.05, 0.98, subtype='FACTOR', key='SpiralShrink', description='v43: how much '
          'smaller the tunnel is a turn on')
    g.inp('Hit Burn', 'FLOAT', 0.0, 0.0, 4.0, key='HitBurn', description='v43 (Azulejo Corners: Pixel Burn): the '
          'sleeve\'s inner walls burn away where a hit\'s light races down them - face by face, raggedly - showing the '
          'walls behind, and grow back after it')
    g.inp('Burn Layers', 'INT', 2, 1, 4, key='BurnLayers', description='v43: how many of the Sleeve Layers burn (from '
          'the inmost; each further one burns less)')
    g.panel('Light')
    _light_inputs(g, 70.0, 1.6, 0.7, 'How fast the light runs down the tunnel (m/s): the ring d metres in shows the '
                  'song of d / speed seconds ago')
    g.inp('Band Glow', 'FLOAT', 1.0, 0.0, 20.0, key='BandGlow', description='How bright the spectrum round each ring '
          'is')
    g.inp('Curve', 'FLOAT', 2.5, 0.25, 8.0, description='Shapes the levels: higher = only the loud bands light up')
    g.inp('Drop Glow', 'FLOAT', 0.9, 0.0, 10.0, key='DropGlow', description='How much brighter the rings are in the '
          'drop (it arrives at the front and races down the tunnel too)')
    g.inp('Sparkle', 'FLOAT', 0.1, 0.0, 1.0, subtype='FACTOR', description="The share of rings that glow brighter on "
          "their own (Ducky 3D's few very bright rings), drifting toward you with the flight")
    g.inp('Fade (m)', 'FLOAT', 16.0, 0.5, 1000.0, subtype='DISTANCE', key='Fade', description='How quickly the far '
          'rings fade into the dark')
    _flight_inputs(g, 4.0, 'rings', 'Rings the tunnel flies toward you each beat')
    g.panel('Look')
    g.inp('Thickness', 'FLOAT', 0.012, 0.0, 1.0, subtype='DISTANCE', description="The rings' wire (Ducky 3D: 0.012; "
          'a bright ring is a little thicker)')
    g.inp('Tube Sides', 'INT', 3, 3, 8, key='Sides')
    g.inp('Material', 'MATERIAL', description='The rings (Ring Tunnel surface: pure RGB from a squashed noise, '
          'white-hot where the hits are)')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.inp('Sleeve Material', 'MATERIAL', key='SleeveMat', description='v33: the sleeve\'s own surface (with Sleeve '
          'Surface 1): HUD Masks, Cloud Wall, Dirt and Bone ...')
    g.inp('Sleeve Surface', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='SleeveOwn', description='v33: 0: the '
          'sleeve wears the rings\' material, black; 1: its own Sleeve Material, lit by the music like the rings')
    g.inp('Broken Tiles', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='Broken', description='v37 (round 10: "can we '
          'have the cylinder tunnel be like partially destroyed and not every square/tile be in place?"): the share of '
          'the sleeve\'s cells gone - the dark behind the wall showing through the holes')
    g.inp('Loose Tiles', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='Loose', description='v37: the share hanging '
          'out of place - pushed in or out of the wall and tilted, each its own way')
    g.inp('Loose Push', 'FLOAT', 0.25, 0.0, 10.0, subtype='DISTANCE', key='LoosePush', description='v37: how far a '
          'loose tile is pushed off the wall, at most')
    g.inp('Loose Tilt', 'FLOAT', 0.6, 0.0, 3.2, subtype='ANGLE', key='LooseTilt', description='v37: how far it is '
          'tilted, at most')
    g.inp('Kick Rattle', 'FLOAT', 0.35, 0.0, 4.0, key='Rattle', description='v37: the loose tiles jolted by the kick')
    g.inp('Tile Glow', 'FLOAT', 0.0, 0.0, 4.0, key='TileGlow', description='v37: a faint glow over every tile of a '
          'see-through sleeve (HUD Masks), so the holes show dark and the loose tiles stand out')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    wsrc = nb.menu_switch(g.socket('WSource'), WAVE_SOURCES)
    sp = g.socket('Spacing')
    travel = _travel(nb, g, C)
    # (v32: Corner Every - the loop's turns on the beat: a straight and its corner take Corner Every beats, the turn
    # the first Turn Beats of them - fast, its speed eased to meet the straights' - and the straights flown at the
    # tunnel's own even speed; the flight worked out from the beat clock, so the rings fly with it)
    cb = g.socket('CornerBeats')
    on_beat = nb.compare('GREATER_THAN', cb, 0.001)
    cbs = nb.math('MAXIMUM', cb, 0.25)
    tb = nb.math('MINIMUM', nb.math('MAXIMUM', g.socket('TurnBeats'), 0.05), nb.mul(cbs, 0.9))
    v = nb.mul(g.socket('Speed'), sp)
    bclk = _smooth(nb, C, 'ch_beat')
    kseg = nb.math('FLOOR', nb.div(bclk, cbs))
    lb = nb.sub(bclk, nb.mul(kseg, cbs))
    stl = nb.math('MAXIMUM', nb.mul(nb.sub(cbs, tb), v), 0.1)
    arc = nb.mul(g.socket('CornerR'), math.pi / 2.0)
    xt = nb.clamp(nb.div(lb, tb), 0.0, 1.0)
    x2 = nb.mul(xt, xt)
    x3 = nb.mul(x2, xt)
    mt = nb.mul(v, tb)
    h10 = nb.add(nb.madd(x2, -2.0, x3), xt)                 # (Hermite: from 0 to the arc, the speed meeting v at
    h01 = nb.madd(x3, -2.0, nb.mul(x2, 3.0))                # both ends)
    h11 = nb.sub(x3, x2)
    s_turn = nb.add(nb.mul(nb.add(h10, h11), mt), nb.mul(h01, arc))
    s_str = nb.madd(nb.sub(lb, tb), v, arc)
    s_loc = nb.switch('FLOAT', nb.compare('LESS_THAN', lb, tb), s_str, s_turn)
    cam_m = nb.add(nb.madd(kseg, nb.add(arc, stl), stl), s_loc)
    travel = nb.switch('FLOAT', on_beat, travel, nb.div(cam_m, sp))
    fl = nb.math('FLOOR', travel)
    fr = nb.sub(travel, fl)
    bass = _bass_avg(nb, C)
    bar = _smooth(nb, C, 'ch_bar')
    seed = g.socket('Seed')
    nb.next_col()
    # ---- one point a ring: its place (flying toward the camera, its own number kept as it flies) and its moment
    N, M = g.socket('Rings'), g.socket('Points')
    k = nb.index()
    y = nb.madd(nb.sub(k, fr), sp, g.socket('Near'))
    rid = nb.add(k, fl)
    rings = nb.node('GeometryNodePoints', {'Count': N, 'Position': nb.xyz(0.0, y, 0.0), 'Radius': 0.01}).outputs[0]
    _px, ry, _pz = nb.sep(nb.position())
    d, tt, ft = _moment(nb, g, C, ry)
    rings = nb.store(nb.store(rings, 'mx_ft', ft), 'mx_d', d)
    rings = nb.store(rings, 'mx_rid', rid)
    nb.next_col()
    ftn = nb.named('mx_ft')
    hit = nb.mul(_hits(nb, g, C, react, ftn), _peak(nb, C, wsrc, nb.div(ftn, g.socket('FPS'))))
    drop = _at_t(nb, C, 'ch_drop', ftn)
    near = nb.math('MAXIMUM', nb.sub(ry, g.socket('Near')), 0.0)
    fade = nb.math('EXPONENT', nb.div(nb.mul(near, -1.0), g.socket('Fade')))
    # (and the last rings fade to nothing: a ring that comes in at the far end never pops)
    slot = nb.div(nb.sub(ry, g.socket('Near')), sp)
    fade = nb.mul(fade, nb.map_range(slot, nb.mul(N, 0.85), nb.sub(N, 1.0), 1.0, 0.0, interp='SMOOTHSTEP'))
    r = _rand(nb, 0.0, 1.0, nb.float_to_int(nb.named('mx_rid')), seed)
    spark = nb.madd(nb.compare('LESS_THAN', r, g.socket('Sparkle')), 2.5, nb.madd(r, 0.5, 0.75))
    lift = nb.mul(fade, nb.madd(drop, g.socket('DropGlow'), 1.0))
    rings = nb.store(rings, 'mx_hit', nb.mul(hit, g.socket('HitGlow')))
    rings = nb.store(rings, 'mx_rest', nb.mul(nb.mul(g.socket('Rest'), spark), lift))
    rings = nb.store(nb.store(rings, 'mx_lift', lift), 'mx_rr', r)
    # the bend: his wire tunnel's turn a ring, added up into a curve, swinging side to side every 8 bars on the bass
    bend = nb.mul(nb.mul(g.socket('Sway'), bass), nb.math('SINE', nb.mul(bar, TAU / 8.0)))
    u = nb.div(near, nb.math('MAXIMUM', nb.mul(N, sp), 0.01))
    # (v34: Wander - the tunnel's own random bends, seen from the camera's place on it; Quake - the whole tunnel
    # shaken on the kick)
    s_c = nb.sub(nb.mul(travel, sp), g.socket('Near'))
    s_w = nb.add(s_c, ry)
    wx = _wander(nb, g, s_w, s_c, ry, 0.0)
    wz = nb.mul(_wander(nb, g, s_w, s_c, ry, 41.7), g.socket('WanderUp'))
    qk = nb.mul(_smooth(nb, C, 'ch_kick'), g.socket('Quake'))
    tq = nb.mul(nb.div(C.frame, g.socket('FPS')), 9.0)
    rings = nb.store(rings, 'mx_bx', nb.add(nb.mul(bend, nb.mul(u, u)), nb.madd(qk, _n1(nb, tq, 2.0), wx)))
    rings = nb.store(rings, 'mx_bz', nb.madd(qk, _n1(nb, nb.add(tq, 17.0), 2.0), wz))
    # (v31: Corners - where each ring stands on the square loop as seen from the camera's place on it: forward,
    # turned to the side (or up) and its own heading, worked out once a ring)
    # (v32: with Corner Every the straights are the beats' worth worked out above, the turns starting on the beat)
    straight = nb.switch('FLOAT', on_beat, g.socket('Straight'), stl)
    cam_s = nb.mul(travel, sp)
    cx, cy0, ch = _loop_pose(nb, cam_s, straight, g.socket('CornerR'))
    px, py, ph = _loop_pose(nb, nb.add(cam_s, ry), straight, g.socket('CornerR'))
    dx, dy = nb.sub(px, cx), nb.sub(py, cy0)
    cc, sc = nb.math('COSINE', ch), nb.math('SINE', ch)
    fwd = nb.madd(dx, cc, nb.mul(dy, sc))
    left = nb.sub(nb.mul(dy, cc), nb.mul(dx, sc))
    up = g.socket('TurnUp')
    rings = nb.store(rings, 'mx_cc', nb.xyz(nb.mul(nb.mul(left, -1.0), nb.sub(1.0, up)), fwd, nb.mul(left, up)),
                     data_type='FLOAT_VECTOR')
    rings = nb.store(rings, 'mx_ch', nb.sub(ph, ch))
    # (v43: Spiral - the ring ry ahead on a logarithmic spiral through the camera's place, turning left: the angle
    # turned alpha = 2 pi ry / Spiral Turn, its size e^(-b alpha) with b = ln(1 / Spiral Shrink) / 2 pi; the spiral
    # turned so its tangent at the camera is straight ahead; the ring's heading alpha)
    spi = g.socket('Spiral')
    bb = nb.div(nb.math('LOGARITHM', nb.div(1.0, nb.math('MAXIMUM', g.socket('SpiralShrink'), 0.01)), math.e), TAU)
    al = nb.div(nb.mul(ry, TAU), nb.math('MAXIMUM', g.socket('SpiralTurn'), 1.0))
    sg = nb.math('EXPONENT', nb.mul(nb.mul(bb, al), -1.0))
    rho = nb.div(g.socket('SpiralTurn'), nb.mul(nb.math('SQRT', nb.madd(bb, bb, 1.0)), TAU))
    qx = nb.sub(nb.mul(nb.mul(rho, sg), nb.math('COSINE', al)), rho)        # (round the middle (-rho, 0))
    qy = nb.mul(nb.mul(rho, sg), nb.math('SINE', al))
    be = nb.math('ARCTANGENT', bb)
    cbe, sbe = nb.math('COSINE', be), nb.math('SINE', be)
    sx_ = nb.madd(qx, cbe, nb.mul(qy, sbe))                               # (turned by -atan b)
    sy_ = nb.sub(nb.mul(qy, cbe), nb.mul(qx, sbe))
    rings = nb.store(rings, 'mx_scc', nb.xyz(sx_, sy_, 0.0), data_type='FLOAT_VECTOR')
    rings = nb.store(rings, 'mx_sal', al)
    rings = nb.store(rings, 'mx_sg', nb.mixf(spi, 1.0, sg))
    nb.next_col()
    # ---- the points round every ring: the spectrum of the ring's moment (lows at the bottom, mirrored) in his soft
    # streaks (three waves round each ring at a phase of its own, swung by a second wave), the hit lighting it all
    i = nb.index()
    ri = nb.float_to_int(nb.math('FLOOR', nb.div(i, M)))
    j = nb.math('FLOORED_MODULO', i, M)

    def ring(name):
        return nb.sample_index(rings, nb.named(name), ri)
    a01 = nb.div(j, M)
    ang = nb.madd(a01, TAU, -math.pi / 2.0)
    band = _mirror_band(nb, g, a01)
    lvl = nb.math('POWER', nb.math('MAXIMUM', _spec_t(nb, C, src, ring('mx_ft'), band), 0.0), g.socket('Curve'))
    lvl = nb.math('MINIMUM', lvl, 1.3)
    rr = ring('mx_rr')
    swing = nb.mul(nb.math('SINE', nb.mul(nb.add(a01, nb.mul(rr, 0.37)), TAU)), 1.3)
    wave = nb.math('SINE', nb.add(nb.mul(nb.madd(a01, 3.0, rr), TAU), swing))
    streak = nb.map_range(wave, 0.1, 0.84, 0.0, 1.0, interp='SMOOTHSTEP')
    R = nb.mul(g.socket('Radius'), ring('mx_sg'))
    _x, cy, _z = nb.sep(nb.sample_index(rings, nb.position(), ri, data_type='FLOAT_VECTOR'))
    lx, lz = nb.madd(R, nb.math('COSINE', ang), ring('mx_bx')), nb.madd(R, nb.math('SINE', ang), ring('mx_bz'))
    pos = nb.xyz(lx, cy, lz)
    # (v31: Corners - the ring turned to its heading, about the up axis (or the side one for Turn Up), at its place)
    th = ring('mx_ch')
    ct, st_ = nb.math('COSINE', th), nb.math('SINE', th)
    yaw = nb.xyz(nb.mul(lx, ct), nb.mul(lx, st_), lz)
    pitch = nb.xyz(lx, nb.mul(nb.mul(lz, st_), -1.0), nb.mul(lz, ct))
    cpos = nb.vmath('ADD', nb.sample_index(rings, nb.named('mx_cc', 'FLOAT_VECTOR'), ri, data_type='FLOAT_VECTOR'),
                    nb.mixv(g.socket('TurnUp'), yaw, pitch))
    pos = nb.mixv(g.socket('Corners'), pos, cpos)
    sal = ring('mx_sal')
    ca_, sa_ = nb.math('COSINE', sal), nb.math('SINE', sal)
    spos = nb.vmath('ADD', nb.sample_index(rings, nb.named('mx_scc', 'FLOAT_VECTOR'), ri, data_type='FLOAT_VECTOR'),
                    nb.xyz(nb.mul(lx, ca_), nb.mul(lx, sa_), lz))
    pos = nb.mixv(g.socket('Spiral'), pos, spos)
    pts = nb.node('GeometryNodePoints', {'Count': _imul(nb, N, M), 'Position': pos, 'Radius': 0.01}).outputs[0]
    hk = ring('mx_hit')
    rest = nb.mul(nb.mul(ring('mx_rest'), lvl), nb.mul(g.socket('BandGlow'), nb.madd(streak, 0.85, 0.15)))
    flash = nb.mul(nb.mul(hk, ring('mx_lift')), nb.mul(nb.madd(lvl, 0.6, 0.4), nb.madd(streak, 0.5, 0.5)))
    geo = _store_all(nb, pts, nb.clamp(nb.madd(lvl, 0.2, nb.mul(hk, 0.6)), 0.0, 1.5), 0.0, a01, hk)
    geo = nb.store(nb.store(geo, 'mx_glow', nb.add(rest, flash)), 'mx_th', nb.mul(nb.mul(g.socket('Thickness'), nb.madd(
        nb.math('MINIMUM', hk, 2.0), 0.4, 1.0)), ring('mx_sg')))
    geo = nb.store(geo, 'mx_ry', nb.mul(ring('mx_rid'), sp))
    nb.next_col()
    p2c = nb.node('GeometryNodePointsToCurves', {'Points': geo, 'Curve Group ID': ri, 'Weight': j}).outputs[0]
    p2c = nb.node('GeometryNodeSetSplineCyclic', {'Curve': p2c, 'Cyclic': True}).outputs[0]
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': g.socket('Sides'), 'Radius': 1.0})
    tube = nb.node('GeometryNodeCurveToMesh', {'Curve': p2c, 'Profile Curve': prof.outputs['Curve'],
                                                'Scale': nb.named('mx_th'), 'Fill Caps': False}).outputs[0]
    tube = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': tube, 'Shade Smooth': True}).outputs[0]
    tube = nb.node('GeometryNodeRemoveAttribute', {'Geometry': tube, 'Name': 'mx_th'}).outputs[0]
    nb.next_col()
    # ---- v32: the sleeve - a black wall just outside the rings, its cross-sections the rings' (their bend, their
    # place and heading on the loop), so nothing past a turn shows through the gaps between them
    # (v33: Sleeve Layers walls one outside the other; each wall keeps its own coordinates - round it (mx_u), along
    # it with the flight (mx_ry), both in metres on the cylinder (mx_cyl) and as cells (mx_uv) - and, with Sleeve
    # Surface, the rings' light at its place: the hits racing down it (mx_hit), the spectrum round it (mx_lvl), the
    # fade (mx_glow), HUD rings and panels in a share of its cells (mx_kind, on the faces); and the bone piles)
    S = 48
    own = g.socket('SleeveOwn')
    grid = nb.node('GeometryNodeMeshGrid', {'Size X': 1.0, 'Size Y': 1.0, 'Vertices X': N,
                                            'Vertices Y': S + 1}).outputs[0]
    lpts = nb.node('GeometryNodePoints', {'Count': g.socket('SleeveLayers'), 'Radius': 0.01}).outputs[0]
    lpts = nb.store(lpts, 'mx_layer', nb.index())
    gi = nb.node('GeometryNodeGeometryToInstance', {'Geometry': grid}).outputs[0]
    sv = nb.node('GeometryNodeInstanceOnPoints', {'Points': lpts, 'Instance': gi}).outputs[0]
    sv = nb.node('GeometryNodeRealizeInstances', {'Geometry': sv}).outputs[0]
    per = _imul(nb, N, S + 1)
    vi = nb.math('FLOORED_MODULO', nb.index(), per)
    sri = nb.float_to_int(nb.math('FLOOR', nb.div(vi, float(S + 1))))
    sj = nb.math('FLOORED_MODULO', vi, float(S + 1))
    u01 = nb.div(sj, float(S))
    sang = nb.madd(u01, TAU, -math.pi / 2.0)
    Rs0 = nb.madd(R, 1.04, nb.mul(g.socket('Thickness'), 3.0))
    Rs = nb.mul(Rs0, nb.madd(nb.named('mx_layer'), g.socket('LayerGap'), 1.0))

    def sring(name, dt='FLOAT'):
        return nb.sample_index(rings, nb.named(name, dt) if dt != 'FLOAT' else nb.named(name), sri, data_type=dt)
    _sx, scy, _sz = nb.sep(nb.sample_index(rings, nb.position(), sri, data_type='FLOAT_VECTOR'))
    srid = sring('mx_rid')
    along = nb.mul(srid, sp)
    # (v34: Lumps - the wall's radius by a noise fixed to the world; the wander's up and down)
    Rs = nb.mul(Rs, _lump(nb, g, nb.xyz(nb.mul(Rs0, nb.math('COSINE', sang)), nb.mul(Rs0, nb.math('SINE', sang)),
                                        along)))
    Rs = nb.mul(Rs, sring('mx_sg'))
    slx = nb.madd(Rs, nb.math('COSINE', sang), sring('mx_bx'))
    slz = nb.madd(Rs, nb.math('SINE', sang), sring('mx_bz'))
    sth = sring('mx_ch')
    sct, sst = nb.math('COSINE', sth), nb.math('SINE', sth)
    syaw = nb.xyz(nb.mul(slx, sct), nb.mul(slx, sst), slz)
    spitch = nb.xyz(slx, nb.mul(nb.mul(slz, sst), -1.0), nb.mul(slz, sct))
    scpos = nb.vmath('ADD', sring('mx_cc', 'FLOAT_VECTOR'), nb.mixv(g.socket('TurnUp'), syaw, spitch))
    spos = nb.mixv(g.socket('Corners'), nb.xyz(slx, scy, slz), scpos)
    ssal = sring('mx_sal')
    sspos = nb.vmath('ADD', sring('mx_scc', 'FLOAT_VECTOR'), nb.xyz(nb.mul(slx, nb.math('COSINE', ssal)),
                                                                     nb.mul(slx, nb.math('SINE', ssal)), slz))
    spos = nb.mixv(g.socket('Spiral'), spos, sspos)
    sv = nb.node('GeometryNodeSetPosition', {'Geometry': sv, 'Position': spos}).outputs[0]
    sv = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': sv, 'Shade Smooth': True}).outputs[0]
    cells = g.socket('SleeveCells')
    cell_len = nb.div(nb.mul(Rs0, TAU), nb.math('MAXIMUM', cells, 1.0))
    rpc = nb.math('MAXIMUM', nb.math('ROUND', nb.div(cell_len, sp)), 1.0)        # rings a cell, along
    slvl = nb.math('MINIMUM', nb.math('POWER', nb.math('MAXIMUM', _spec_t(
        nb, C, src, sring('mx_ft'), _mirror_band(nb, g, u01)), 0.0), g.socket('Curve')), 1.3)
    shit = sring('mx_hit')
    sv = _store_all(nb, sv, nb.mul(nb.clamp(nb.madd(slvl, 0.2, nb.mul(shit, 0.6)), 0.0, 1.5), own), 0.0, u01,
                    nb.mul(shit, own))
    sv = nb.store(sv, 'mx_glow', nb.mul(sring('mx_lift'), own))
    sv = nb.store(sv, 'mx_ry', along)
    sv = nb.store(sv, 'mx_part', 1.0)
    sv = nb.store(sv, 'mx_hit', shit)
    sv = nb.store(sv, 'mx_lvl', slvl)
    sv = nb.store(sv, 'mx_rest', g.socket('Rest'))
    sv = nb.store(sv, 'mx_rot', nb.mul(_stepped(nb, bclk, 3.0), math.pi / 4.0))
    sv = nb.store(sv, 'mx_cyl', nb.xyz(nb.mul(Rs0, nb.math('COSINE', sang)), nb.mul(Rs0, nb.math('SINE', sang)), along),
                  data_type='FLOAT_VECTOR')
    sv = nb.store(sv, 'mx_uv', nb.xyz(nb.mul(u01, cells), nb.div(srid, rpc), 0.0), data_type='FLOAT_VECTOR')
    sv = nb.store(sv, 'mxs_row', srid)
    sv = nb.store(sv, 'mxs_col', sj)
    # (on the faces - read there as the mean of their corners, so a face is whole in one cell: its kind and blink)
    ccol = nb.math('FLOOR', nb.div(nb.mul(nb.named('mxs_col'), cells), float(S)))
    crow = nb.math('FLOOR', nb.div(nb.named('mxs_row'), rpc))
    cid = nb.float_to_int(nb.madd(crow, 997.0, ccol))
    cr = _rand(nb, 0.0, 1.0, cid, nb.math('ADD', seed, 41.0))
    kind = nb.add(nb.compare('LESS_THAN', cr, g.socket('CellRings')),
                  nb.mul(nb.mul(nb.compare('GREATER_EQUAL', cr, g.socket('CellRings')),
                                nb.compare('LESS_THAN', cr, nb.add(g.socket('CellRings'), g.socket('CellPanels')))),
                         2.0))
    blink = nb.compare('GREATER_THAN', _rand(nb, 0.0, 1.0, cid, nb.float_to_int(nb.madd(nb.math('FLOOR', bclk), 13.0,
                                                                                          43.0))), 0.3)
    sv = nb.store(sv, 'mx_kind', kind, domain='FACE')
    sv = nb.store(sv, 'mx_blink', blink, domain='FACE')
    sv = nb.store(sv, 'mx_tile', g.socket('TileGlow'))
    # (v37: Broken Tiles - a share of the cells deleted; Loose Tiles - a share cut free of their neighbours, each
    # turned about its own middle on an axis of its own and pushed along the wall's normal, in or out, jolted on the
    # kick: a cell is a tile when Sleeve Cells divides the 48 sides)
    dr = _rand(nb, 0.0, 1.0, cid, nb.math('ADD', seed, 77.0))
    sv = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'FACE', 'mode': 'ALL'},
                 inputs={'Geometry': sv, 'Selection': nb.compare('LESS_THAN', dr, g.socket('Broken'))}).outputs[0]
    # (v43: Hit Burn - Pixel Burn's burn on the inner walls: a face goes where the hit's light at its ring, a little
    # more where its band is loud, passes its own random share - the inmost wall first, each further one less - and
    # comes back when the light has gone on down the tunnel)
    fid = nb.float_to_int(nb.madd(nb.math('FLOOR', nb.named('mxs_row')), 61.0, nb.math('FLOOR', nb.named('mxs_col'))))
    lyr = nb.named('mx_layer')
    burn = nb.mul(nb.mul(nb.named('mx_hit'), g.socket('HitBurn')), nb.madd(nb.named('mx_lvl'), 0.5, 0.6))
    gone_ = nb.mul(nb.compare('GREATER_THAN', burn, nb.madd(lyr, 0.45, _rand(nb, 0.05, 1.0, fid, nb.math(
        'ADD', seed, 91.0)))), nb.compare('LESS_THAN', lyr, nb.sub(g.socket('BurnLayers'), 0.5)))
    sv = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'FACE', 'mode': 'ALL'},
                 inputs={'Geometry': sv, 'Selection': nb.compare('GREATER_THAN', gone_, 0.5)}).outputs[0]
    loose = nb.mul(nb.compare('GREATER_EQUAL', dr, g.socket('Broken')),
                   nb.compare('LESS_THAN', dr, nb.add(g.socket('Broken'), g.socket('Loose'))))
    sv = nb.store(sv, 'mxs_loose', loose, domain='FACE')
    sv = nb.store(sv, 'mxs_cid', cid, data_type='INT', domain='FACE')
    sv = nb.node('GeometryNodeSplitEdges', {'Mesh': sv, 'Selection': nb.compare(
        'GREATER_THAN', nb.named('mxs_loose'), 0.01)}).outputs[0]
    lp_ = nb.compare('GREATER_THAN', nb.named('mxs_loose'), 0.99)            # (a loose tile's own points)
    lgrp = nb.switch('INT', lp_, -1, nb.named('mxs_cid', 'INT'))
    one = nb.node('GeometryNodeAccumulateField', props={'data_type': 'FLOAT', 'domain': 'POINT'},
                  inputs={'Value': 1.0, 'Group ID': lgrp}).outputs['Total']
    psum = nb.node('GeometryNodeAccumulateField', props={'data_type': 'FLOAT_VECTOR', 'domain': 'POINT'},
                   inputs={'Value': nb.position(), 'Group ID': lgrp}).outputs['Total']
    nsum = nb.node('GeometryNodeAccumulateField', props={'data_type': 'FLOAT_VECTOR', 'domain': 'POINT'},
                   inputs={'Value': nb.node('GeometryNodeInputNormal').outputs[0], 'Group ID': lgrp}).outputs['Total']
    tctr = nb.vmath('SCALE', psum, scale=nb.div(1.0, nb.math('MAXIMUM', one, 1.0)))
    tn = nb.vmath('NORMALIZE', nsum)
    tid = nb.named('mxs_cid', 'INT')
    jolt = nb.madd(nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5), g.socket('Rattle'), 1.0)
    tax = nb.vmath('NORMALIZE', nb.xyz(_rand(nb, -1.0, 1.0, tid, nb.math('ADD', seed, 78.0)),
                                       _rand(nb, -1.0, 1.0, tid, nb.math('ADD', seed, 79.0)),
                                       _rand(nb, -1.0, 1.0, tid, nb.math('ADD', seed, 80.0))))
    tang = nb.mul(nb.mul(_rand(nb, -1.0, 1.0, tid, nb.math('ADD', seed, 81.0)), g.socket('LooseTilt')), jolt)
    trot = nb.node('FunctionNodeAxisAngleToRotation', {'Axis': tax, 'Angle': tang}).outputs[0]
    tpush = nb.mul(nb.mul(_rand(nb, -1.0, 1.0, tid, nb.math('ADD', seed, 82.0)), g.socket('LoosePush')), jolt)
    tpos = nb.vmath('ADD', nb.vmath('ADD', tctr, nb.node('FunctionNodeRotateVector', {
        'Vector': nb.vmath('SUBTRACT', nb.position(), tctr), 'Rotation': trot}).outputs[0]),
        nb.vmath('SCALE', tn, scale=tpush))
    sv = nb.node('GeometryNodeSetPosition', {'Geometry': sv, 'Selection': lp_, 'Position': tpos}).outputs[0]
    for a_ in ('mxs_row', 'mxs_col', 'mxs_loose', 'mxs_cid'):
        sv = nb.node('GeometryNodeRemoveAttribute', {'Geometry': sv, 'Name': a_}).outputs[0]
    sv = _join(nb, sv, _bone_piles(nb, g, rings, R, Rs0, seed, own), _roots(nb, g, C, rings, Rs0, seed, own, bass))
    sv = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'},
                 inputs={'Switch': nb.compare('GREATER_THAN', g.socket('Sleeve'), 0.5), 'True': sv}).outputs[0]
    smat = nb.node('GeometryNodeSwitch', props={'input_type': 'MATERIAL'},
                   inputs={'Switch': nb.compare('GREATER_THAN', own, 0.5), 'False': g.socket('Material'),
                           'True': g.socket('SleeveMat')}).outputs[0]
    sv = nb.node('GeometryNodeSetMaterial', {'Geometry': sv, 'Material': smat}).outputs[0]
    tube = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'},
                   inputs={'Switch': nb.compare('GREATER_THAN', g.socket('ShowRings'), 0.5), 'True': tube}).outputs[0]
    tube = nb.node('GeometryNodeSetMaterial', {'Geometry': tube, 'Material': g.socket('Material')}).outputs[0]
    nb.link(_join(nb, tube, sv), g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'WSource', 'Mix')
    t['mx_version'] = V35_VERSIONS.get('MX RingTunnel', V29B_VERSION)
    return t


# ------------------------------------------------------------------------------------ MX GreebleTube (Ducky 3D)
def _greeble_block(nb, b, seed):
    """One greebled block (his hand-made 'building', L6jMlmlbiVo): a b x b x 2.2b box cut into a 2 x 2 x 3 grid of
    faces, nearly half of them pushed out or in on their own, half of those inset and pushed again (his individual
    insets and extrudes, kept lean: about 150 points a block); its own coordinates (mx_lp) and face normals (mx_ln)
    kept for the brick UVs."""
    cube = nb.node('GeometryNodeMeshCube', {'Size': nb.xyz(b, b, nb.mul(b, 2.2)), 'Vertices X': 3, 'Vertices Y': 3,
                                            'Vertices Z': 4}).outputs['Mesh']
    fi = nb.index()
    pick = nb.compare('LESS_THAN', _rand(nb, 0.0, 1.0, fi, seed), 0.45)
    ext = nb.node('GeometryNodeExtrudeMesh', props={'mode': 'FACES'},
                  inputs={'Mesh': cube, 'Selection': pick, 'Individual': True,
                          'Offset Scale': nb.mul(_rand(nb, -0.07, 0.2, fi, seed + 1), b)})
    pick2 = nb.out(nb.node('FunctionNodeBooleanMath', props={'operation': 'AND'}, inputs={
        0: ext.outputs['Top'], 1: nb.compare('LESS_THAN', _rand(nb, 0.0, 1.0, nb.index(), seed + 2), 0.5)}))
    ins = nb.node('GeometryNodeExtrudeMesh', props={'mode': 'FACES'},
                  inputs={'Mesh': ext.outputs['Mesh'], 'Selection': pick2, 'Individual': True, 'Offset Scale': 0.0})
    sc = nb.node('GeometryNodeScaleElements', props={'domain': 'FACE'},
                 inputs={'Geometry': ins.outputs['Mesh'], 'Selection': ins.outputs['Top'], 'Scale': 0.62})
    push = nb.node('GeometryNodeExtrudeMesh', props={'mode': 'FACES'},
                   inputs={'Mesh': sc.outputs[0], 'Selection': ins.outputs['Top'], 'Individual': True,
                           'Offset Scale': nb.mul(_rand(nb, -0.05, 0.08, nb.index(), seed + 3), b)})
    return _uvw(nb, push.outputs['Mesh'])


def _uvw(nb, geo):
    """A part's own coordinates and face normals (mx_lp, mx_ln): the Greeble City surface projects its bricks from
    them, so they stay on the faces however the part turns."""
    geo = nb.store(geo, 'mx_lp', nb.position(), data_type='FLOAT_VECTOR')
    return nb.store(geo, 'mx_ln', nb.node('GeometryNodeInputNormal').outputs[0], data_type='FLOAT_VECTOR',
                    domain='FACE')


def _shifting_blocks(nb, g, C, pts, rot, b):
    """v31: Shape Shift - every block a plain cube cut into his 2 x 2 x 3 faces whose bricks move in and out on the
    beat (the block itself stays put): every face extruded every frame by a depth picked per brick and step (a brick
    at 0 lies flush, so the mesh never changes), its top inset and pushed again, the depths eased from one step's to
    the next. Built where the blocks stand but unturned, so the bricks' coordinates are the block's own (mx_lp, mx_ln
    for the Greeble City bricks), then turned and scaled as the instances are. Blocks past the fade stay plain."""
    cube = nb.node('GeometryNodeMeshCube', {'Size': nb.xyz(b, b, nb.mul(b, 2.2)), 'Vertices X': 3, 'Vertices Y': 3,
                                            'Vertices Z': 4}).outputs['Mesh']
    cube = nb.store(cube, 'mxg_fi', nb.index(), data_type='INT', domain='FACE')
    sp = nb.store(pts, 'mxg_c', nb.position(), data_type='FLOAT_VECTOR')        # (mxg_bid: the block's own number)
    geo = nb.node('GeometryNodeInstanceOnPoints', {'Points': sp, 'Instance': cube}).outputs[0]
    geo = nb.node('GeometryNodeRealizeInstances', {'Geometry': geo}).outputs[0]
    # (the step: the beat clock / Shift Every, eased within each step)
    x = nb.div(_smooth(nb, C, 'ch_beat'), nb.math('MAXIMUM', g.socket('ShiftEvery'), 0.05))
    # (v33: Shift Spread - each block steps at its own moment within the step)
    x = nb.madd(_rand(nb, 0.0, 1.0, nb.named('mxg_bid', 'INT'), 61), g.socket('ShiftSpread'), x)
    kst = nb.math('FLOOR', x)
    est = nb.sub(_stepped(nb, x, g.socket('ShiftEase')), kst)
    fid = nb.float_to_int(nb.madd(nb.named('mxg_bid', 'INT'), 37.0, nb.named('mxg_fi', 'INT')))
    near = nb.compare('LESS_THAN', nb.named('mx_vi'), 2.5)

    def rnd(lo, hi, kk, salt):
        return _rand(nb, lo, hi, fid, nb.float_to_int(nb.madd(kk, 7.0, float(salt))))

    def eased(f):
        return nb.mixf(est, f(kst), f(nb.add(kst, 1.0)))
    sh = g.socket('Shift')
    # his greebles' depths (-0.07 .. 0.2 of the block for nearly half the faces), a new pick each step
    d1 = eased(lambda kk: nb.mul(nb.compare('LESS_THAN', rnd(0.0, 1.0, kk, 1), 0.45), rnd(-0.07, 0.2, kk, 2)))
    hk = nb.math('MINIMUM', nb.named('mx_kick'), 1.5)
    d1 = nb.madd(nb.mul(hk, g.socket('HitShift')), nb.mul(rnd(0.0, 0.12, 0.0, 3), b), nb.mul(nb.mul(d1, sh), b))
    ext = nb.node('GeometryNodeExtrudeMesh', props={'mode': 'FACES'},
                  inputs={'Mesh': geo, 'Selection': near, 'Individual': True, 'Offset Scale': d1})
    top = ext.outputs['Top']
    ins = nb.node('GeometryNodeExtrudeMesh', props={'mode': 'FACES'},
                  inputs={'Mesh': ext.outputs['Mesh'], 'Selection': top, 'Individual': True, 'Offset Scale': 0.0})
    on2 = lambda kk: nb.compare('LESS_THAN', rnd(0.0, 1.0, kk, 4), 0.5)      # noqa: E731
    inset = eased(lambda kk: nb.sub(1.0, nb.mul(on2(kk), 0.38)))
    scl = nb.node('GeometryNodeScaleElements', props={'domain': 'FACE'},
                  inputs={'Geometry': ins.outputs['Mesh'], 'Selection': ins.outputs['Top'], 'Scale': inset})
    d2 = eased(lambda kk: nb.mul(on2(kk), rnd(-0.05, 0.08, kk, 5)))
    push = nb.node('GeometryNodeExtrudeMesh', props={'mode': 'FACES'},
                   inputs={'Mesh': scl.outputs[0], 'Selection': ins.outputs['Top'], 'Individual': True,
                           'Offset Scale': nb.mul(nb.mul(d2, sh), b)})
    geo = push.outputs['Mesh']
    # the bricks' own coordinates, then the block turned and scaled into place like an instance
    c = nb.named('mxg_c', 'FLOAT_VECTOR')
    lp = nb.vmath('SUBTRACT', nb.position(), c)
    geo = nb.store(geo, 'mx_lp', lp, data_type='FLOAT_VECTOR')
    geo = nb.store(geo, 'mx_ln', nb.node('GeometryNodeInputNormal').outputs[0], data_type='FLOAT_VECTOR',
                   domain='FACE')
    sc_ = nb.named('mx_sc')
    turned = nb.node('FunctionNodeRotateVector', {'Vector': nb.vmath('SCALE', nb.named('mx_lp', 'FLOAT_VECTOR'),
                                                                     scale=sc_), 'Rotation': rot}).outputs[0]
    geo = nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Position': nb.vmath('ADD', c, turned)}).outputs[0]
    for a_ in ('mxg_c', 'mxg_fi'):
        geo = nb.node('GeometryNodeRemoveAttribute', {'Geometry': geo, 'Name': a_}).outputs[0]
    return geo


def build_greeble_tube():
    t = new_tree('MX GreebleTube')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum: each block its band, by where it is round the '
          'tube (lows on the floor, highs on the ceiling)')
    g.inp('React To', 'MENU', key='React', description='The hits that send a wave of window light down the tube')
    g.inp('Waveform', 'MENU', key='WSource', description="The waveform whose peaks are the light of those waves")
    g.panel('Tube')
    g.inp('Width', 'FLOAT', 4.0, 0.1, 100.0, subtype='DISTANCE', description='The square tube, wall to wall (Ducky '
          '3D: 2 m)')
    g.inp('Tile Length', 'FLOAT', 32.0, 0.5, 1000.0, subtype='DISTANCE', key='Tile', description='The tube repeats '
          'every tile, each tile its own blocks (Ducky 3D: 16 m)')
    g.inp('Tiles Behind', 'INT', 1, 0, 16, key='Behind', description='Tiles behind the camera')
    g.inp('Tiles Ahead', 'INT', 2, 1, 32, key='Ahead', description='Tiles ahead of it (the far one fades away)')
    g.inp('Wall Rows', 'FLOAT', 1.0, 0.05, 100.0, subtype='DISTANCE', key='Row', description='How finely the walls '
          'carry the light along the tube (a row every so many metres)')
    g.inp('Floor', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', description='v35: 0: no floor under the blocks (the '
          'tube\'s bottom wall left out: nothing there to catch the light)')
    g.panel('Blocks')
    g.inp('Blocks', 'INT', 160, 0, 5000, description='Greebled blocks on the four walls of each tile (Ducky 3D: 160)')
    g.inp('Block Size', 'FLOAT', 0.9, 0.01, 50.0, subtype='DISTANCE', key='BSize', description='A block across '
          '(Ducky 3D: 0.5 m on his 2 m tube); it is 2.2 times as tall, half of it in the wall')
    g.inp('Size Jitter', 'FLOAT', 0.35, 0.0, 1.0, subtype='FACTOR', key='Jitter', description='How much the blocks '
          'differ in size')
    g.inp('Tilt', 'FLOAT', 24.0, -90.0, 90.0, description='Degrees every block leans (Ducky 3D: 24)')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.0625, -4.0, 4.0, key='Spin', description='The blocks turning in place, '
          'under the music')
    g.inp('Kick Nudge', 'FLOAT', 0.012, -1.0, 1.0, key='Nudge', description='Turns the blocks are nudged on each kick')
    g.inp('Hit Push', 'FLOAT', 0.0, -4.0, 4.0, subtype='DISTANCE', key='HitPush', description='How far the hit\'s '
          'wave pushes the blocks out of the walls as it races down the tube (v30; they sink back behind it)')
    g.inp('Band Push', 'FLOAT', 0.0, -4.0, 4.0, subtype='DISTANCE', key='BandPush', description='How far each block '
          'rises out of its wall with its band at the moment its depth stands for (v30: the tube a 3D spectrum)')
    g.inp('Hit Grow', 'FLOAT', 0.0, 0.0, 4.0, key='HitGrow', description='How much bigger the blocks swell as the '
          'wave passes (v30)')
    g.inp('Hit Spin', 'FLOAT', 0.0, -2.0, 2.0, key='HitSpin', description='Turns the blocks twist as the wave passes '
          '(v30; they turn back behind it)')
    g.inp('Beat Turn', 'FLOAT', 0.0, -2.0, 2.0, key='BeatTurn', description='Turns the blocks lurch round on every '
          'beat, an eased step (v30; it never turns back)')
    g.inp('Shape Shift', 'FLOAT', 0.0, 0.0, 4.0, key='Shift', description='v31: the bricks of every block shifting '
          'in and out on the beat, a new shape on each step like a Rubik\'s cube turning (how far, x his greebles\' '
          'depths); the blocks themselves stay put. 0: his fixed greebles')
    g.inp('Shift Every (beats)', 'FLOAT', 1.0, 0.0625, 16.0, key='ShiftEvery', description='v31: how often the '
          'bricks take a new shape')
    g.inp('Shift Ease', 'FLOAT', 3.0, 1.0, 8.0, key='ShiftEase', description='v31: 1: an even glide into the next '
          'shape; higher: a snap into it on the beat, then a hold')
    g.inp('Hit Shift', 'FLOAT', 0.0, 0.0, 4.0, key='HitShift', description='v31: how much further the bricks push '
          'out as the hit\'s wave of light passes')
    g.inp('Shift Spread', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='ShiftSpread', description='v33: each block '
          'shifts at its own moment (0: all on the beat together; 1: spread over the whole step)')
    g.inp('Wall Jitter', 'FLOAT', 0.0, 0.0, 10.0, subtype='DISTANCE', key='WallJitter', description='v33: how far '
          'the blocks stand out of their walls, each its own (the walls less flat)')
    g.inp('Tilt Jitter', 'FLOAT', 0.0, 0.0, 90.0, key='TiltJitter', description='v33: degrees the lean differs from '
          'block to block')
    g.inp('Seed', 'INT', 4, 0, 100000)
    g.panel('Windows')
    _light_inputs(g, 85.0, 1.6, 0.5, 'How fast the window light runs down the tube (m/s): a window d metres in shows '
                  'the song of d / speed seconds ago')
    g.inp('Windows', 'FLOAT', 0.03, 0.0, 1.0, subtype='FACTOR', description='The share of windows lit between the '
          'hits (Ducky 3D: 0.045)')
    g.inp('Hit Windows', 'FLOAT', 0.12, 0.0, 1.0, subtype='FACTOR', key='HitWin', description='The share more a hit '
          'lights where its light is')
    g.inp('Drop Windows', 'FLOAT', 0.07, 0.0, 1.0, subtype='FACTOR', key='DropWin', description="The share more "
          "lit in the drop, by each block's band")
    g.inp('Curve', 'FLOAT', 2.0, 0.25, 8.0, description='Shapes the levels: higher = only the loud bands light up')
    g.inp('Drop Glow', 'FLOAT', 0.9, 0.0, 10.0, key='DropGlow', description='How much brighter the windows are in the '
          'drop (it arrives at the front and races down the tube too)')
    g.inp('Fade (m)', 'FLOAT', 50.0, 0.5, 1000.0, subtype='DISTANCE', key='Fade', description='How quickly the far '
          'windows fade into the haze')
    _flight_inputs(g, 0.125, 'tiles', 'Tiles the tube flies toward you each beat (a tile is 32 m: 0.125 = one every '
                   'two bars)')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The blocks and the walls (Greeble City surface: brick-panelled metal, '
          'its windows lit by the light stored on them)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    wsrc = nb.menu_switch(g.socket('WSource'), WAVE_SOURCES)
    travel = _travel(nb, g, C)
    fl = nb.math('FLOOR', travel)
    fr = nb.sub(travel, fl)
    bar = _smooth(nb, C, 'ch_bar')
    kacc = _smooth(nb, C, 'ch_kick_acc')
    seed = g.socket('Seed')
    L, W, B = g.socket('Tile'), g.socket('Width'), g.socket('BSize')
    h = nb.mul(W, 0.5)
    ntile = nb.add(nb.add(g.socket('Behind'), g.socket('Ahead')), 1.0)
    start = nb.mul(nb.mul(g.socket('Behind'), -1.0), L)
    far_end = nb.madd(nb.sub(ntile, 1.0), L, start)
    nb.next_col()

    def windows(geo):
        """The light of the windows wherever they are (a block's centre, a row of the walls): the moment its depth
        stands for - the hits of it, its band (by where it is round the tube), the drop - stored in stages."""
        px, py, pz = nb.sep(nb.position())
        d, tt, ft = _moment(nb, g, C, py)
        geo = nb.store(nb.store(geo, 'mx_ft', ft), 'mx_d', d)
        ftn = nb.named('mx_ft')
        a01 = nb.math('FRACT', nb.div(nb.add(nb.math('ARCTAN2', pz, px), math.pi / 2.0), TAU))
        lvl = nb.math('POWER', nb.math('MAXIMUM', _spec_t(nb, C, src, ftn, _mirror_band(nb, g, a01)), 0.0),
                      g.socket('Curve'))
        geo = nb.store(geo, 'mx_kick', nb.mul(_hits(nb, g, C, react, ftn), _peak(nb, C, wsrc, nb.div(
            ftn, g.socket('FPS')))))
        geo = nb.store(nb.store(geo, 'mx_lvl', nb.math('MINIMUM', lvl, 1.3)), 'mx_dr', _at_t(nb, C, 'ch_drop', ftn))
        geo = nb.store(geo, 'mx_u', a01)
        geo = nb.store(geo, 'mxq_bl', nb.named('mx_lvl'))      # (v30: the band's level, for the blocks' push)
        hit, lv, dr = nb.named('mx_kick'), nb.named('mx_lvl'), nb.named('mx_dr')
        fade = nb.math('EXPONENT', nb.div(nb.mul(nb.named('mx_d'), -1.0), g.socket('Fade')))
        # (out to nothing before the nearest the far tile's end comes: a tile arriving there never pops)
        fade = nb.mul(fade, nb.map_range(py, nb.sub(far_end, nb.mul(L, 0.6)), far_end, 1.0, 0.0, interp='SMOOTHSTEP'))
        lift = nb.mul(fade, nb.madd(dr, g.socket('DropGlow'), 1.0))
        glow = nb.mul(nb.madd(nb.add(lv, 0.35), g.socket('Rest'), nb.mul(hit, g.socket('HitGlow'))), lift)
        win = nb.add(nb.madd(nb.math('MINIMUM', hit, 1.0), g.socket('HitWin'), g.socket('Windows')),
                     nb.mul(nb.mul(dr, lv), g.socket('DropWin')))
        geo = nb.store(nb.store(geo, 'mx_glow', glow), 'mx_win', nb.clamp(win, 0.0, 1.0))
        geo = nb.store(nb.store(geo, 'mx_val', nb.clamp(nb.madd(lv, 0.2, nb.mul(hit, 0.5)), 0.0, 1.5)), 'mx_age',
                       0.0)
        for a in ('mx_ft', 'mx_d', 'mx_lvl', 'mx_dr'):
            geo = nb.node('GeometryNodeRemoveAttribute', {'Geometry': geo, 'Name': a}).outputs[0]
        return geo
    # ---- the blocks: a point each, on one of the four walls of its tile (each tile its own: seeded by the tile's
    # number, which it keeps as it flies), its window light, then a greebled block turned onto the wall, leaning
    i = nb.index()
    nbk = g.socket('Blocks')
    k = nb.math('FLOOR', nb.div(i, nbk))
    jj = nb.float_to_int(nb.math('FLOORED_MODULO', i, nbk))
    tseed = nb.float_to_int(nb.madd(nb.add(k, fl), 131.0, seed))

    def rnd(lo, hi, salt):
        return _rand(nb, lo, hi, jj, nb.float_to_int(nb.add(tseed, float(salt))))
    wall = nb.float_to_int(nb.math('FLOOR', rnd(0.0, 3.999, 1)))
    a = nb.mul(rnd(-0.5, 0.5, 2), W)
    y = nb.madd(nb.sub(k, fr), L, nb.madd(rnd(0.0, 1.0, 3), L, start))
    pos = nb.index_switch(wall, [nb.xyz(a, y, nb.mul(h, -1.0)), nb.xyz(h, y, a), nb.xyz(nb.mul(a, -1.0), y, h),
                                 nb.xyz(nb.mul(h, -1.0), y, nb.mul(a, -1.0))], data_type='VECTOR')
    nrm = nb.index_switch(wall, [(0.0, 0.0, 1.0), (-1.0, 0.0, 0.0), (0.0, 0.0, -1.0), (1.0, 0.0, 0.0)],
                          data_type='VECTOR')
    cnt = nb.float_to_int(nb.mul(ntile, nbk))
    # (v33: Wall Jitter - each block stands out of its wall its own way, a few sunk in)
    pos = nb.vmath('ADD', pos, nb.vmath('SCALE', nrm, scale=nb.mul(rnd(-0.25, 1.0, 8), g.socket('WallJitter'))))
    pts = nb.node('GeometryNodePoints', {'Count': cnt, 'Position': pos, 'Radius': 0.01}).outputs[0]
    # (everything a block keeps is stored before the ones behind the camera go: the index it is read from moves)
    pts = nb.store(pts, 'mx_n', nrm, data_type='FLOAT_VECTOR')
    pts = nb.store(pts, 'mx_tj', rnd(-1.0, 1.0, 9))
    pts = nb.store(pts, 'mxg_bid', nb.float_to_int(nb.madd(nb.add(k, fl), nbk, jj)), data_type='INT')  # (v31: kept)
    pts = nb.store(nb.store(pts, 'mx_q', nb.math('FLOOR', rnd(0.0, 3.999, 4))), 'mx_ph', rnd(0.0, 1.0, 5))
    pts = nb.store(nb.store(pts, 'mx_vi', nb.math('FLOOR', rnd(0.0, 2.999, 6))), 'mx_sc',
                   nb.madd(rnd(-1.0, 1.0, 7), g.socket('Jitter'), 1.0))
    _bx, by, _bz = nb.sep(nb.position())
    pts = _keep(nb, pts, nb.compare('GREATER_THAN', by, nb.sub(g.socket('From'), nb.mul(B, 4.0))))
    far = nb.compare('GREATER_THAN', by, nb.add(g.socket('From'), g.socket('Fade')))
    pts = nb.store(pts, 'mx_vi', nb.switch('FLOAT', far, nb.named('mx_vi'), 3.0))      # (past the fade: plain)
    nb.next_col()
    pts = windows(pts)
    # (v30: the music moves the blocks - out of their walls with the hit's wave and their band, toward the axis)
    hk = nb.math('MINIMUM', nb.named('mx_kick'), 1.5)
    rise = nb.madd(hk, g.socket('HitPush'), nb.mul(nb.math('MINIMUM', nb.named('mxq_bl'), 1.2), g.socket('BandPush')))
    pts = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Offset': nb.vmath(
        'SCALE', nb.named('mx_n', 'FLOAT_VECTOR'), scale=rise)}).outputs[0]
    pts = nb.store(pts, 'mx_sc', nb.mul(nb.named('mx_sc'), nb.madd(hk, g.socket('HitGrow'), 1.0)))
    nb.next_col()
    # his rotation: Z onto the wall's normal, his lean (and a quarter turn of its own), then the spin about the
    # block's own Y - on the bar, nudged on every kick (the kicks added up: it never turns back)
    rot = nb.node('FunctionNodeAlignRotationToVector', props={'axis': 'Z', 'pivot_axis': 'AUTO'},
                  inputs={'Vector': nb.named('mx_n', 'FLOAT_VECTOR')}).outputs[0]
    lean = nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(
        nb.mul(nb.madd(nb.named('mx_tj'), g.socket('TiltJitter'), g.socket('Tilt')), math.pi / 180.0), 0.0,
        nb.madd(nb.named('mx_q'), math.pi / 2.0, math.radians(35.0)))}).outputs[0]
    rot = nb.node('FunctionNodeRotateRotation', props={'rotation_space': 'LOCAL'},
                  inputs={'Rotation': rot, 'Rotate By': lean}).outputs[0]
    spin = nb.mul(nb.add(nb.madd(g.socket('Spin'), bar, nb.mul(g.socket('Nudge'), kacc)), nb.named('mx_ph')), TAU)
    beat_turn = nb.madd(_stepped(nb, _smooth(nb, C, 'ch_beat'), 3.0), g.socket('BeatTurn'),
                        nb.mul(hk, g.socket('HitSpin')))
    spin = nb.add(spin, nb.mul(beat_turn, TAU))
    rot = nb.node('FunctionNodeRotateRotation', props={'rotation_space': 'LOCAL'},
                  inputs={'Rotation': rot, 'Rotate By': nb.node('FunctionNodeEulerToRotation', {
                      'Euler': nb.xyz(0.0, spin, 0.0)}).outputs[0]}).outputs[0]
    kinds = nb.node('GeometryNodeGeometryToInstance')
    for sd in (11, 23, 37):
        nb.link(_greeble_block(nb, B, sd), kinds.inputs[0])
    plain = nb.node('GeometryNodeMeshCube', {'Size': nb.xyz(B, B, nb.mul(B, 2.2))}).outputs['Mesh']
    nb.link(_uvw(nb, plain), kinds.inputs[0])          # (far away, past the fade: a plain block)
    sc_ = nb.named('mx_sc')
    iop = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': kinds.outputs[0], 'Pick Instance': True,
                                                   'Instance Index': nb.float_to_int(nb.named('mx_vi')),
                                                   'Rotation': rot, 'Scale': nb.xyz(sc_, sc_, sc_)})
    blocks = nb.node('GeometryNodeRealizeInstances', {'Geometry': iop.outputs[0]}).outputs[0]
    blocks = nb.switch('GEOMETRY', nb.compare('GREATER_THAN', g.socket('Shift'), 0.0), blocks,
                       _shifting_blocks(nb, g, C, pts, rot, B))
    for a_ in ('mx_n', 'mx_q', 'mx_ph', 'mx_vi', 'mx_sc', 'mxq_bl', 'mxg_bid', 'mx_tj'):
        blocks = nb.node('GeometryNodeRemoveAttribute', {'Geometry': blocks, 'Name': a_}).outputs[0]
    nb.next_col()
    # ---- the walls: his open square tube, a tile long, rows along it carrying the light; its own coordinates for the
    # bricks (they fly with the tile), normals inward
    rows = nb.float_to_int(nb.math('MAXIMUM', nb.math('CEIL', nb.div(L, g.socket('Row'))), 1.0))
    cyl = nb.node('GeometryNodeMeshCylinder', props={'fill_type': 'NONE'},
                  inputs={'Vertices': 4, 'Side Segments': rows, 'Radius': nb.mul(W, math.sqrt(0.5)), 'Depth': L})
    tile = nb.node('GeometryNodeTransform', {'Geometry': cyl.outputs['Mesh'],
                                             'Rotation': (0.0, 0.0, math.pi / 4.0)}).outputs[0]
    tile = nb.node('GeometryNodeTransform', {'Geometry': tile, 'Rotation': (-math.pi / 2.0, 0.0, 0.0),
                                             'Translation': nb.xyz(0.0, nb.mul(L, 0.5), 0.0)}).outputs[0]
    tile = nb.node('GeometryNodeFlipFaces', {'Mesh': tile}).outputs[0]
    # (v35, round 8 on Contour City: "some sort of floor that is reflecting the light, can we remove that floor?")
    fz = nb.sep(nb.node('GeometryNodeInputNormal').outputs[0])[2]
    tile = _keep(nb, tile, nb.math('MINIMUM', nb.add(nb.compare('LESS_THAN', fz, 0.5),
                                                     nb.compare('GREATER_THAN', g.socket('Floor'), 0.5)), 1.0),
                 domain='FACE')
    tile = _uvw(nb, tile)
    kk = nb.index()
    slots = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(ntile), 'Radius': 0.01,
                                           'Position': nb.xyz(0.0, nb.madd(nb.sub(kk, fr), L, start), 0.0)})
    walls = nb.node('GeometryNodeInstanceOnPoints', {'Points': slots.outputs[0], 'Instance': tile}).outputs[0]
    walls = windows(nb.node('GeometryNodeRealizeInstances', {'Geometry': walls}).outputs[0])
    walls = nb.node('GeometryNodeRemoveAttribute', {'Geometry': walls, 'Name': 'mxq_bl'}).outputs[0]
    walls = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': walls, 'Shade Smooth': False}).outputs[0]
    blocks = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': blocks, 'Shade Smooth': False}).outputs[0]
    out = nb.node('GeometryNodeSetMaterial', {'Geometry': _join(nb, walls, blocks), 'Material': g.socket('Material')})
    nb.link(out.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'WSource', 'Mix')
    t['mx_version'] = V35_VERSIONS['MX GreebleTube']
    return t


# ------------------------------------------------------------------------------------ MX HexTunnel (Ducky 3D)
HEX_SPOTS = ((-1.75, -0.5), (1.62, -0.72), (0.2, 1.92))     # his three tubes round the camera's path (x, z; his 1 m)
HEX_TURN = (1.0, -1.0, 1.0)                                 # (his spin=True: the middle one the other way)


def _hex_cells(nb, g, r, seed):
    """One tile of a tube's honeycomb (his _e_hex_tree): a cylinder of 12 sides and 11 segments (Fill None) along Y,
    a share of its faces cut finer (Subdivide 1: mixed cell sizes are the look), triangulated (fixed), made hexagons
    by a dual mesh that keeps the boundaries, every cell split off on its own; its face index kept (mx_ci)."""
    cyl = nb.node('GeometryNodeMeshCylinder', props={'fill_type': 'NONE'},
                  inputs={'Vertices': 12, 'Side Segments': 11, 'Radius': r, 'Depth': g.socket('Tile')})
    fine = nb.compare('LESS_THAN', _rand(nb, 0.0, 1.0, nb.index(), seed), g.socket('Fine'))
    sep = nb.node('GeometryNodeSeparateGeometry', props={'domain': 'FACE'},
                  inputs={'Geometry': cyl.outputs['Mesh'], 'Selection': fine})
    sub = nb.node('GeometryNodeSubdivideMesh', {'Mesh': sep.outputs['Selection'], 'Level': 1}).outputs[0]
    tri = nb.node('GeometryNodeTriangulate', {'Mesh': _join(nb, sep.outputs['Inverted'], sub)})
    tri.inputs['Quad Method'].default_value = 'Fixed'
    dual = nb.node('GeometryNodeDualMesh', {'Mesh': tri.outputs[0], 'Keep Boundaries': True}).outputs[0]
    cells = nb.node('GeometryNodeSplitEdges', {'Mesh': dual}).outputs[0]
    cells = nb.node('GeometryNodeTransform', {'Geometry': cells, 'Rotation': (-math.pi / 2.0, 0.0, 0.0),
                                              'Translation': nb.xyz(0.0, nb.mul(g.socket('Tile'), 0.5), 0.0)})
    return nb.store(cells.outputs[0], 'mx_ci', nb.index(), data_type='INT', domain='FACE')


def _rims(nb, geo, inner):
    """Every face's rim as a thin flat band: the face extruded by nothing, its copy shrunk to `inner` of it, then
    only the copy's face removed - the band between them is left (a frame round each cell)."""
    ext = nb.node('GeometryNodeExtrudeMesh', props={'mode': 'FACES'},
                  inputs={'Mesh': geo, 'Individual': True, 'Offset Scale': 0.0})
    sc = nb.node('GeometryNodeScaleElements', props={'domain': 'FACE'},
                 inputs={'Geometry': ext.outputs['Mesh'], 'Selection': ext.outputs['Top'], 'Scale': inner})
    return nb.node('GeometryNodeDeleteGeometry', props={'domain': 'FACE', 'mode': 'ONLY_FACE'},
                   inputs={'Geometry': sc.outputs[0], 'Selection': ext.outputs['Top']}).outputs[0]


def build_hex_tunnel():
    t = new_tree('MX HexTunnel')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description="The spectrum: each panel's rim glows with a band of its own")
    g.inp('React To', 'MENU', key='React', description='The hits that send a ring of lit rims racing down the tubes')
    g.inp('Waveform', 'MENU', key='WSource', description="The waveform whose peaks are the light of those rings")
    g.panel('Tubes')
    g.inp('Size', 'FLOAT', 2.0, 0.05, 50.0, description="How big it all is (1: Ducky 3D's 1 m tubes 1.8 m from the "
          "camera's path)")
    g.inp('Tile Length', 'FLOAT', 20.0, 0.5, 1000.0, subtype='DISTANCE', key='Tile', description='The honeycomb '
          'repeats every tile (Ducky 3D: 10 m, 11 rows of panels)')
    g.inp('Tiles Ahead', 'INT', 4, 1, 32, key='Ahead', description='Tiles ahead of the camera (the far one fades away)')
    g.inp('Fine', 'FLOAT', 0.35, 0.0, 1.0, subtype='FACTOR', description='The share of the tube cut into finer '
          'panels (Ducky 3D: 0.35)')
    g.inp('Gap', 'FLOAT', 0.82, 0.1, 1.0, subtype='FACTOR', description='How much of its cell a panel fills (Ducky '
          '3D: 0.82): the rest is the gap the rims and the light run through')
    g.inp('Thickness', 'FLOAT', 0.14, 0.0, 5.0, subtype='DISTANCE', description='The panels (Ducky 3D: 0.07 on his '
          '1 m tubes)')
    g.inp('Rim Width', 'FLOAT', 0.05, 0.0, 0.5, subtype='FACTOR', key='Rim', description="The golden rims, a share "
          "of the cell")
    g.inp('Turn (turns per bar)', 'FLOAT', 0.03, -4.0, 4.0, key='Turn', description='The tubes turning slowly '
          'against each other, under the music')
    g.inp('Seed', 'INT', 3, 0, 100000)
    g.panel('Light')
    _light_inputs(g, 120.0, 3.0, 0.35, 'How fast the light runs down the tubes (m/s): a rim d metres in shows the song '
                  'of d / speed seconds ago')
    g.inp('Lit', 'FLOAT', 0.12, 0.0, 1.0, subtype='FACTOR', description='The share of rims that glow between the hits '
          '(each with its band)')
    g.inp('Drop Lit', 'FLOAT', 0.6, 0.0, 1.0, subtype='FACTOR', key='DropLit', description='The share more that glow '
          'in the drop (the whole honeycomb at 1)')
    g.inp('Snare Panels', 'FLOAT', 0.08, 0.0, 1.0, subtype='FACTOR', key='SnarePick', description='The share of '
          'panels the snare lights on its own, a random few, brighter')
    g.inp('Curve', 'FLOAT', 2.5, 0.25, 8.0, description='Shapes the levels: higher = only the loud bands glow')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow', description='How much brighter the rims are in the '
          'drop (it arrives at the front and races down the tubes too)')
    g.inp('Fade (m)', 'FLOAT', 45.0, 0.5, 1000.0, subtype='DISTANCE', key='Fade', description='How quickly the far '
          'rims fade into the haze')
    _flight_inputs(g, 0.25, 'tiles', 'Tiles the tubes fly toward you each beat (a tile is 20 m: 0.25 = one a bar)')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The panels (dark metal) and their golden rims (mx_part 1, lit by the '
          'light stored on them): the Hex Tunnel surface')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    wsrc = nb.menu_switch(g.socket('WSource'), WAVE_SOURCES)
    travel = _travel(nb, g, C)
    fl = nb.math('FLOOR', travel)
    fr = nb.sub(travel, fl)
    bar = _smooth(nb, C, 'ch_bar')
    seed = g.socket('Seed')
    S, L = g.socket('Size'), g.socket('Tile')
    r = S
    ntile = nb.add(g.socket('Ahead'), 1.0)
    kk = nb.index()
    slots = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(ntile), 'Radius': 0.01,
                                           'Position': nb.xyz(0.0, nb.mul(nb.sub(kk, fr), L), 0.0)}).outputs[0]
    slots = nb.store(slots, 'mx_tid', nb.add(kk, fl))
    nb.next_col()
    panels, rims = [], []
    for ti, ((sx, sz), way) in enumerate(zip(HEX_SPOTS, HEX_TURN)):
        cells = _hex_cells(nb, g, r, nb.add(seed, float(17 * ti)))
        ang = nb.madd(nb.mul(nb.mul(g.socket('Turn'), bar), way * TAU), 1.0, 0.7 * ti)
        rot = nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(0.0, ang, 0.0)}).outputs[0]
        place = nb.xyz(nb.mul(S, sx), 0.0, nb.mul(S, sz))
        # the panels: gapped, a slab outward, dark metal (instanced on the tiles: the light is in the rims)
        pan = nb.node('GeometryNodeScaleElements', props={'domain': 'FACE'},
                      inputs={'Geometry': cells, 'Scale': g.socket('Gap')}).outputs[0]
        pan = nb.node('GeometryNodeExtrudeMesh', props={'mode': 'FACES'},
                      inputs={'Mesh': pan, 'Individual': True, 'Offset Scale': g.socket('Thickness')}).outputs[0]
        pan = nb.store(nb.store(pan, 'mx_part', 0.0), 'mx_glow', 0.0)
        pan = nb.node('GeometryNodeTransform', {'Geometry': pan, 'Rotation': rot, 'Translation': place}).outputs[0]
        panels.append(pan)
        # the rims' cells: a little bigger than the panels and a little out (his cage at 1.07), turned the same way
        cg = nb.node('GeometryNodeScaleElements', props={'domain': 'FACE'},
                     inputs={'Geometry': cells, 'Scale': nb.math('MINIMUM', nb.add(g.socket('Gap'), 0.1), 0.98)})
        cpx, cpy, cpz = nb.sep(nb.position())
        out_ = nb.madd(g.socket('Thickness'), 1.0, r)
        k_ = nb.div(out_, r)
        cg = nb.node('GeometryNodeSetPosition', {'Geometry': cg.outputs[0],
                                                 'Position': nb.xyz(nb.mul(cpx, k_), cpy, nb.mul(cpz, k_))}).outputs[0]
        cg = nb.store(cg, 'mx_tube', float(ti), domain='FACE')
        cg = nb.node('GeometryNodeTransform', {'Geometry': cg, 'Rotation': rot, 'Translation': place}).outputs[0]
        rims.append(cg)
    nb.next_col()
    tile_pan = nb.node('GeometryNodeInstanceOnPoints', {'Points': slots, 'Instance': _join(nb, *panels)}).outputs[0]
    cells = nb.node('GeometryNodeInstanceOnPoints', {'Points': slots, 'Instance': _join(nb, *rims)}).outputs[0]
    cells = nb.node('GeometryNodeRealizeInstances', {'Geometry': cells}).outputs[0]
    nb.next_col()
    # ---- every cell's light (worked out once a cell, on its face): the moment its depth stands for - the hits of
    # it, its band (a band of its own), the snare on a random few, the drop - and whether it glows at rest
    # (a cell's random numbers: its index in the tile and its tube as the id, its tile's own number as the seed)
    cid = nb.float_to_int(nb.madd(nb.named('mx_tube'), 4096.0, nb.named('mx_ci', 'INT')))
    tsd = nb.madd(nb.named('mx_tid'), 7.0, seed)

    def crand(salt):
        return _rand(nb, 0.0, 1.0, cid, nb.float_to_int(nb.add(tsd, float(salt))))
    _cx, cy, _cz = nb.sep(nb.position())
    d, tt, ft = _moment(nb, g, C, cy)
    cells = nb.store(nb.store(cells, 'mx_ft', ft, domain='FACE'), 'mx_d', d, domain='FACE')
    cells = nb.store(nb.store(cells, 'mx_r1', crand(0), domain='FACE'), 'mx_r2', crand(1), domain='FACE')
    ftn = nb.named('mx_ft')
    band = nb.mul(crand(2), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.9))
    lvl = nb.math('MINIMUM', nb.math('POWER', nb.math('MAXIMUM', _spec_t(nb, C, src, ftn, band), 0.0),
                                     g.socket('Curve')), 1.3)
    cells = nb.store(cells, 'mx_kick', nb.mul(_hits(nb, g, C, react, ftn), _peak(nb, C, wsrc, nb.div(
        ftn, g.socket('FPS')))), domain='FACE')
    cells = nb.store(nb.store(cells, 'mx_lvl', lvl, domain='FACE'), 'mx_dr', _at_t(nb, C, 'ch_drop', ftn),
                     domain='FACE')
    cells = nb.store(cells, 'mx_sn', _at_t(nb, C, 'ch_snare', ftn), domain='FACE')
    nb.next_col()
    hit, lv, dr, sn = nb.named('mx_kick'), nb.named('mx_lvl'), nb.named('mx_dr'), nb.named('mx_sn')
    share = nb.madd(dr, g.socket('DropLit'), g.socket('Lit'))
    on = nb.map_range(nb.sub(share, nb.named('mx_r1')), -0.04, 0.04, 0.0, 1.0)
    pick = nb.compare('LESS_THAN', nb.named('mx_r2'), g.socket('SnarePick'))
    fade = nb.math('EXPONENT', nb.div(nb.mul(nb.named('mx_d'), -1.0), g.socket('Fade')))
    # (out to nothing before the nearest the far tile's end comes: a tile arriving there never pops)
    far_end = nb.mul(g.socket('Ahead'), L)
    fade = nb.mul(fade, nb.map_range(cy, nb.sub(far_end, nb.mul(L, 0.6)), far_end, 1.0, 0.0, interp='SMOOTHSTEP'))
    lift = nb.mul(fade, nb.madd(dr, g.socket('DropGlow'), 1.0))
    glow = nb.add(nb.mul(nb.mul(on, lv), g.socket('Rest')), nb.mul(hit, g.socket('HitGlow')))
    glow = nb.mul(nb.madd(nb.mul(pick, sn), 3.0, glow), lift)
    cells = nb.store(cells, 'mx_glow', glow, domain='FACE')
    cells = nb.store(nb.store(cells, 'mx_val', nb.clamp(nb.madd(lv, 0.3, nb.mul(hit, 0.7)), 0.0, 1.5), domain='FACE'),
                     'mx_u', nb.named('mx_r2'), domain='FACE')
    cells = nb.store(nb.store(cells, 'mx_age', 0.0, domain='FACE'), 'mx_part', 1.0, domain='FACE')
    for a in ('mx_ft', 'mx_d', 'mx_r1', 'mx_r2', 'mx_lvl', 'mx_dr', 'mx_sn', 'mx_ci', 'mx_tube', 'mx_tid'):
        cells = nb.node('GeometryNodeRemoveAttribute', {'Geometry': cells, 'Name': a}).outputs[0]
    rim = _rims(nb, cells, nb.sub(1.0, nb.mul(g.socket('Rim'), 2.0)))
    out = nb.node('GeometryNodeSetMaterial', {'Geometry': _join(nb, rim, tile_pan), 'Material': g.socket('Material')})
    nb.link(out.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'WSource', 'Mix')
    t['mx_version'] = V29B_VERSION
    return t


BUILDERS = {'MX GreebleTube': build_greeble_tube, 'MX RingTunnel': build_ring_tunnel,
            'MX HexTunnel': build_hex_tunnel}
for _n, _b in BUILDERS.items():
    _b.version = V35_VERSIONS.get(_n, V29B_VERSION)
