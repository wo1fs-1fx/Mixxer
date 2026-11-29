"""v28: Ducky 3D's techniques as geometry-node visualizers, each the whole preset on its own - part b. Each reads the
baked audio like groups.py's (MX_DATA_*: plays, scrubs and renders exactly, nothing running at render time) and stores
mx_val / mx_age / mx_u / mx_kick / mx_glow, so it wears any Surface and takes any Visualizer Effect.

  MX Circuit       Ducky 3D's CPU board (wzRTGJXwYBg): a bevelled chip on a dark board and smoked-glass data wires
                   radiating from it, each stepped sideways by a Voronoi COLOUR (flat per cell: circuit-trace jogs).
                   Board: his square chip and brushed lid, wires on a circle. Ring: his core ring - a round chip with a
                   glowing core ring, three rings of radial wires and two concentric traces, the jogs read in folded
                   polar coordinates (a mandala), vias at the wire ends. The light along a wire is the song a moment
                   ago: a point S along it shows the music of Travel x S^Burst beats back, so every hit bursts out of
                   the chip and races along every wire, each wire carrying its band's history, the snare and the hats
                   as faster traffic on some wires, his own slow pulses underneath. Board off: the circuit alone on
                   black (the Core Ring)
  MX GlitchPanels  Ducky 3D's holographic glitch grids (P_kIRDcppts) with his HUD dressing (hud_rings): wire grids
                   with frames, corner brackets, sub-panels with a finer grid, tick rows, a dial, a read-out of the
                   spectrum and plus marks set back behind, dots on the grid's crossings and squares set forward, both
                   popping on and off where one 4D noise crosses a threshold per layer. Layout: a Row flown through
                   (Size: smaller panels round an open middle), Walls bigger than the frame, or a Tunnel of them. The
                   flight is constant at so many panels a beat, the noise reshuffles on every beat, the hats pop dots,
                   the snare squares, the kick flashes the wires - in the Tunnel racing away down the walls (mx_part:
                   0 the wires, 1 the dots, 2 the squares)
"""
import math

from .groups import REACT_CHANNELS, SPEC_SOURCES, Ctx, _join, _menu_default, data_inputs
from .groups_art import _rand, _store_all
from .groups_v26 import _drop_ids, _fpb, _stepped, _tubes
from .nodes import NB, Iface, new_tree

V28B_VERSION = 1
CIRCUIT_VERSION = 2         # v29: the Board input (the Core Ring alone on black)
GLITCH_VERSION = 3          # v29: more detail, a constant flight from the tempo, Size and the Layouts; v30: Round
                            # (a cylinder tunnel), up to 24 walls, Beat Pulse and Beat Pops
TAU = 2 * math.pi


# ------------------------------------------------------------------------------------ shared
def _smooth(nb, C, name):
    """A channel between frames (the frames either side mixed by the fraction, as AUDIO_CTRL's linear keys)."""
    f0 = nb.math('FLOOR', C.frame)
    return nb.mixf(nb.sub(C.frame, f0), C.chan_at(name, f0), C.chan_at(name, nb.add(f0, 1.0)))


def _lerp_at(nb, C, name, f, sock=False):
    """A channel at a frame between frames: the frames either side mixed (a pulse glides along a wire instead of
    stepping a frame at a time). `name` is an attribute name, or a name socket with sock=True."""
    f = C.clamp_frame(f)
    f0 = nb.math('FLOOR', f)
    at = C.chan_at_s if sock else C.chan_at
    return nb.mixf(nb.sub(f, f0), at(name, f0), at(name, nb.add(f0, 1.0)))


def _imul(nb, a, b):
    n = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY'})
    nb.set(n, 0, a)
    nb.set(n, 1, b)
    return n.outputs[0]


def _eq(nb, a, b):
    return nb.math('COMPARE', a, b, 0.5)


def _sstep(nb, x, a, b):
    return nb.map_range(x, a, b, 0.0, 1.0, interp='SMOOTHSTEP')


def _shade(nb, geo, sharp=0.6):
    """Smooth shading with the edges sharper than `sharp` radians kept sharp (smooth by angle)."""
    geo = nb.node('GeometryNodeSetShadeSmooth', props={'domain': 'FACE'},
                  inputs={'Geometry': geo, 'Shade Smooth': True}).outputs[0]
    ang = nb.out(nb.node('GeometryNodeInputMeshEdgeAngle'), 'Unsigned Angle')
    return nb.node('GeometryNodeSetShadeSmooth', props={'domain': 'EDGE'},
                   inputs={'Geometry': geo, 'Selection': nb.compare('GREATER_THAN', ang, sharp),
                           'Shade Smooth': False}).outputs[0]


def _part(nb, geo, part, alt=0.0):
    """Mark a solid for the Circuit surface (mx_part: 1 board, 2 chip, 3 lid, 4 via, 5 core; mx_alt 1: a spun lid);
    it has no band of its own (a via lights with the hits only, at a full share)."""
    geo = nb.store(nb.store(geo, 'mx_part', part), 'mx_alt', alt)
    return nb.store(nb.store(geo, 'mx_band', -1.0), 'mx_sh', 1.0)


# ------------------------------------------------------------------------------------ MX Circuit (Ducky 3D)
def _slab(nb, w, h, bevel, z0, fillet=0.06):
    """His bevelled chip: a rounded square w wide, extruded h - bevel, its top extruded the last `bevel` and shrunk
    by it (a 45-degree chamfer that catches the light), standing on z0."""
    q = nb.node('GeometryNodeCurvePrimitiveQuadrilateral', props={'mode': 'RECTANGLE'},
                inputs={'Width': w, 'Height': w})
    f = nb.node('GeometryNodeFilletCurve', {'Curve': q.outputs[0], 'Radius': fillet, 'Count': 3, 'Limit Radius': True})
    nb.set(f, 'Mode', 'Poly')
    fill = nb.node('GeometryNodeFillCurve', {'Curve': f.outputs[0]})
    nb.set(fill, 'Mode', 'N-gons')
    up = nb.xyz(0.0, 0.0, 1.0)          # (Offset is an implicit field: a plain value is ignored, so it is linked)
    e1 = nb.node('GeometryNodeExtrudeMesh', props={'mode': 'FACES'},
                 inputs={'Mesh': fill.outputs[0], 'Offset': up, 'Offset Scale': nb.sub(h, bevel)})
    e2 = nb.node('GeometryNodeExtrudeMesh', props={'mode': 'FACES'},
                 inputs={'Mesh': nb.out(e1, 'Mesh'), 'Selection': nb.out(e1, 'Top'), 'Offset': up,
                         'Offset Scale': bevel})
    sc = nb.node('GeometryNodeScaleElements', props={'domain': 'FACE'},
                 inputs={'Geometry': nb.out(e2, 'Mesh'), 'Selection': nb.out(e2, 'Top'),
                         'Scale': nb.div(nb.sub(w, nb.mul(bevel, 2.0)), nb.math('MAXIMUM', w, 0.001))})
    tr = nb.node('GeometryNodeTransform', {'Geometry': sc.outputs[0], 'Translation': nb.xyz(0.0, 0.0, z0)})
    return _shade(nb, tr.outputs[0])


def _puck(nb, r_bottom, r_top, h, z0, res=96):
    """A round chip part: a cone standing on z0 (the Cone node stands on its base), its rim edges sharp."""
    c = nb.node('GeometryNodeMeshCone', props={'fill_type': 'NGON'},
                inputs={'Vertices': res, 'Radius Top': r_top, 'Radius Bottom': r_bottom, 'Depth': h})
    tr = nb.node('GeometryNodeTransform', {'Geometry': nb.out(c, 'Mesh'), 'Translation': nb.xyz(0.0, 0.0, z0)})
    return _shade(nb, tr.outputs[0])


def _band_loop(nb, path, width, height, z0):
    """A flat band of `width` x `height` swept round a closed curve (a via's washer, the core ring, the seam)."""
    prof = nb.node('GeometryNodeCurvePrimitiveQuadrilateral', props={'mode': 'RECTANGLE'},
                   inputs={'Width': width, 'Height': height})
    m = nb.node('GeometryNodeCurveToMesh', {'Curve': path, 'Profile Curve': prof.outputs[0], 'Fill Caps': False})
    tr = nb.node('GeometryNodeTransform', {'Geometry': m.outputs[0], 'Translation': nb.xyz(0.0, 0.0, z0)})
    return _shade(nb, tr.outputs[0])


def _jog_cell(nb, v, cells, seed):
    """His jog: the red of a Voronoi COLOUR (flat per cell) at v, -0.5 .. 0.5."""
    vv = nb.vmath('ADD', v, nb.xyz(0.0, 0.0, nb.mul(seed, 1.37)))
    vor = nb.node('ShaderNodeTexVoronoi', props={'voronoi_dimensions': '3D'}, inputs={'Vector': vv, 'Scale': cells})
    red = nb.out(nb.node('FunctionNodeSeparateColor', {'Color': nb.out(vor, 'Color')}), 'Red')
    return nb.sub(red, 0.5)


LIFT = 0.004            # the wires' points just above the board (the shared part lifts each tube by its radius)
# his three rings of wires: from, to (None: Ring Reach), wires x Ring Wires, jog, the part of the spectrum they carry
RING_LAYERS = ((1.75, 2.85, 1, 0.55, 0.0, 0.2), (3.25, 4.25, 2, 0.6, 0.2, 0.5), (4.65, None, 3, 1.1, 0.5, 0.85))
RING_TRACES = ((3.05, 0.32), (4.45, 0.28))      # (radius, jog)
RING_IN = 1.75
HELPERS = ('mx_S', 'mx_R', 'mx_band', 'mx_traf', 'mx_fp', 'mx_fo', 'mx_fon', 'mx_thf', 'mx_cyc', 'mx_sh', 'mx_k1',
           'mx_lv', 'mx_tr', 'mx_dr', 'mx_bs')


def _wire_attrs(nb, geo, gid, j, S, R, band, traf, fp, fo, fon, thf, u, cyc=0.0, sh=1.0):
    """What the shared part reads off every wire point: its curve and place on it (mx_gid, mx_w), how far along
    the music it is (mx_S), its random, band, traffic share and resting-flow pulses, its thickness factor, its
    share of a hit's light (mx_sh: a ring with more wires shares the light among them)."""
    geo = nb.store(geo, 'mx_gid', nb.float_to_int(gid), data_type='INT')
    for nm, v in (('mx_w', j), ('mx_S', S), ('mx_R', R), ('mx_band', band), ('mx_traf', traf), ('mx_fp', fp),
                  ('mx_fo', fo), ('mx_fon', fon), ('mx_thf', thf), ('mx_u', u), ('mx_cyc', cyc), ('mx_sh', sh)):
        geo = nb.store(geo, nm, v)
    return geo


def _board(nb, g, seed):
    """Board: his chip (2.6 x 2.6 x 0.32, the lid 1.7 x 0.07) and wires on a circle of 0.56 x the chip, pointing
    out, each stepped sideways by the Voronoi COLOUR read at the point (the jog eased in from 0.2 to 1.4 m past the
    circle); the dark board under them."""
    Wn, P = g.socket('Wires'), g.socket('Points')
    size = g.socket('Chip Size')
    r0 = nb.mul(size, 0.558)
    reach = g.socket('Reach')
    idx = nb.index()
    w = nb.math('FLOOR', nb.div(idx, P))
    j = nb.math('FLOORED_MODULO', idx, P)
    s = nb.div(j, nb.math('MAXIMUM', nb.sub(P, 1.0), 1.0))
    a = nb.mul(nb.div(nb.add(w, 0.5), Wn), TAU)
    ca, sa = nb.math('COSINE', a), nb.math('SINE', a)
    r = nb.madd(reach, s, r0)
    base = nb.xyz(nb.mul(r, ca), nb.mul(r, sa), 0.0)
    ease = _sstep(nb, r, nb.add(r0, 0.2), nb.add(r0, 1.4))
    jog = nb.mul(nb.mul(_jog_cell(nb, base, g.socket('Cells'), seed), g.socket('Jog')), ease)
    pos = nb.xyz(nb.sub(nb.mul(r, ca), nb.mul(sa, jog)), nb.madd(ca, jog, nb.mul(r, sa)), LIFT)
    pts = nb.node('GeometryNodePoints', {'Count': _imul(nb, Wn, P), 'Position': pos, 'Radius': 0.01}).outputs[0]
    wi = nb.float_to_int(w)
    R = _rand(nb, 0.0, 1.0, wi, nb.add(seed, 5.0))
    traf = nb.compare('LESS_THAN', _rand(nb, 0.0, 1.0, wi, nb.add(seed, 9.0)), g.socket('Traffic'))
    a01 = nb.math('FRACT', nb.madd(a, 1.0 / TAU, 0.25))
    band = nb.mul(nb.sub(1.0, nb.math('ABSOLUTE', nb.madd(a01, 2.0, -1.0))),
                  nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.85))           # lows in front (-Y), highs behind
    fon = nb.compare('GREATER_THAN', nb.math('FRACT', nb.mul(R, 91.7)), 0.45)
    wires = _wire_attrs(nb, pts, w, j, s, R, band, traf, 2.0, nb.mul(R, 7.31), fon,
                        nb.switch('FLOAT', traf, 1.0, 0.6), nb.div(w, Wn))
    nb.next_col()
    # the solids: the board, the chip with its chamfer, the brushed lid, a thin seam of light round the chip's foot
    side = nb.mul(nb.add(nb.add(r0, reach), 6.0), 2.0)
    board = nb.node('GeometryNodeMeshGrid', {'Size X': side, 'Size Y': side, 'Vertices X': 2, 'Vertices Y': 2})
    board = nb.switch('GEOMETRY', g.socket('Board'), None, _part(nb, board.outputs['Mesh'], 1.0))
    chip = _part(nb, _slab(nb, size, nb.mul(size, 0.123), nb.mul(size, 0.02), 0.0), 2.0)
    lid = _part(nb, _slab(nb, nb.mul(size, 0.654), nb.mul(size, 0.027), nb.mul(size, 0.008),
                          nb.mul(size, 0.123), 0.03), 3.0)
    q = nb.node('GeometryNodeCurvePrimitiveQuadrilateral', props={'mode': 'RECTANGLE'},
                inputs={'Width': nb.add(size, 0.05), 'Height': nb.add(size, 0.05)})
    q = nb.node('GeometryNodeFilletCurve', {'Curve': q.outputs[0], 'Radius': 0.08, 'Count': 3, 'Limit Radius': True})
    nb.set(q, 'Mode', 'Poly')
    seam = _part(nb, _band_loop(nb, q.outputs[0], 0.035, 0.012, 0.006), 5.0)
    solids = _join(nb, board, chip, lid, seam)
    solids = nb.store(nb.store(solids, 'mx_S', 0.0), 'mx_u', 0.5)
    return _join(nb, wires, solids)


def _fold(nb, a, sec):
    """An angle -> (its distance from its sector's middle, folded: the mirrored half reads the same; the side it
    is on, -1 or 1)."""
    u = nb.sub(nb.math('FLOORED_MODULO', a, sec), nb.mul(sec, 0.5))
    return nb.math('ABSOLUTE', u), nb.math('SIGN', u)


def _ring(nb, g, seed):
    """Ring: his core ring - a round chip, three rings of radial wires (Ring Wires x 1, 2, 3) between 1.75 / 2.85,
    3.25 / 4.25 and 4.65 / Ring Reach m, two concentric traces between them (3.05, 4.45), vias at the wire ends. The
    jog's Voronoi is read in folded polar coordinates (the angle folded into one mirrored sector, the jog flipped in
    the mirrored half): the circuit comes out Symmetry-fold symmetric. S is the radius (1.75 m -> Ring Reach), so the
    music's light ripples out through all the layers at once."""
    sym = g.socket('Symmetry')
    sec = nb.div(TAU, nb.math('MAXIMUM', sym, 1.0))
    RW = g.socket('Ring Wires')
    step = nb.math('MAXIMUM', g.socket('Step'), 0.01)
    rout = g.socket('Ring Reach')
    span = nb.math('MAXIMUM', nb.sub(rout, RING_IN), 0.5)
    bands1 = nb.sub(g.socket('Bands'), 1.0)
    cells = g.socket('Cells')
    jk = nb.div(g.socket('Jog'), 1.1)               # (his own jog per ring at the default Jog of 1.1)
    parts, vias = [], []
    for li, (ra, rb, mult, amp, b0, b1) in enumerate(RING_LAYERS):
        last = rb is None
        rb_ = rout if last else rb
        L = nb.math('MAXIMUM', nb.sub(rb_, ra), 0.05)
        n = nb.mul(RW, float(mult))
        P = nb.add(nb.math('CEIL', nb.div(L, step)), 1.0)
        idx = nb.index()
        w = nb.math('FLOOR', nb.div(idx, P))
        j = nb.math('FLOORED_MODULO', idx, P)
        lpos = nb.mul(L, nb.div(j, nb.sub(P, 1.0)))
        r = nb.add(lpos, ra)
        a = nb.mul(nb.div(nb.add(w, 0.5), n), TAU)
        ca, sa = nb.math('COSINE', a), nb.math('SINE', a)
        v, sg = _fold(nb, a, sec)
        e = _sstep(nb, lpos, 0.08, 0.45)
        if not last:
            e = nb.mul(e, _sstep(nb, nb.sub(L, lpos), 0.08, 0.45))
        jog = nb.mul(nb.mul(_jog_cell(nb, nb.xyz(nb.mul(r, nb.math('COSINE', v)), nb.mul(r, nb.math('SINE', v)), 0.0),
                                      cells, seed), nb.mul(jk, amp)), nb.mul(e, sg))
        pos = nb.xyz(nb.sub(nb.mul(r, ca), nb.mul(sa, jog)), nb.madd(ca, jog, nb.mul(r, sa)), LIFT)
        cnt = nb.float_to_int(nb.mul(n, P))
        pts = nb.node('GeometryNodePoints', {'Count': cnt, 'Position': pos, 'Radius': 0.01}).outputs[0]
        # a wire's band and its random come from its place in the folded sector (the light stays symmetric): the
        # inner ring the lows, the middle the mids, the outer the highs; the middle of a sector the top of its range
        per = nb.math('MAXIMUM', nb.div(n, nb.math('MAXIMUM', sym, 1.0)), 1.0)
        k = nb.math('FLOORED_MODULO', w, per)
        fk = nb.math('MINIMUM', k, nb.sub(nb.sub(per, 1.0), k))
        top = nb.math('MAXIMUM', nb.sub(nb.math('FLOOR', nb.div(nb.add(per, 1.0), 2.0)), 1.0), 1.0)
        band = nb.mul(nb.madd(nb.clamp(nb.div(fk, top)), b1 - b0, b0), bands1)
        R = _rand(nb, 0.0, 1.0, nb.float_to_int(nb.add(fk, 50.0 * li)), nb.add(seed, 4.0))
        traf = nb.compare('LESS_THAN', _rand(nb, 0.0, 1.0, nb.float_to_int(nb.add(fk, 50.0 * li)),
                                             nb.add(seed, 9.0)), g.socket('Traffic'))
        fon = nb.compare('GREATER_THAN', nb.math('FRACT', nb.mul(R, 91.7)), 0.12)
        parts.append(_wire_attrs(nb, pts, nb.add(w, 100000.0 * li), j, nb.div(nb.sub(r, RING_IN), span), R, band,
                                 traf, 4.0, nb.mul(R, 0.35), fon, nb.switch('FLOAT', traf, 1.0, 0.6),
                                 nb.div(w, n), 0.0, 1.0 / mult))
        # its vias: one at each wire's start, and at its end but on the outer ring
        nv = nb.mul(n, 1.0 if last else 2.0)
        vi = nb.index()
        vw = nb.math('FLOORED_MODULO', vi, n)
        vr = nb.switch('FLOAT', nb.compare('LESS_THAN', vi, n), rb_, ra)
        va = nb.mul(nb.div(nb.add(vw, 0.5), n), TAU)
        vp = nb.xyz(nb.mul(vr, nb.math('COSINE', va)), nb.mul(vr, nb.math('SINE', va)), 0.0)
        vpts = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nv), 'Position': vp, 'Radius': 0.01})
        vias.append(nb.store(_part(nb, vpts.outputs[0], 4.0), 'mx_S', nb.div(nb.sub(vr, RING_IN), span)))
        nb.next_col()
    for ti, (rr, amp) in enumerate(RING_TRACES):
        # the concentric traces: closed, stepped in and out by the same folded Voronoi (radially, not flipped)
        n = nb.math('CEIL', nb.div(TAU * rr, step))
        idx = nb.index()
        a = nb.mul(nb.div(idx, n), TAU)
        v, _sg = _fold(nb, a, sec)
        jog = nb.mul(_jog_cell(nb, nb.xyz(nb.mul(rr, nb.math('COSINE', v)), nb.mul(rr, nb.math('SINE', v)), 0.0),
                               cells, seed), nb.mul(jk, amp))
        rj = nb.add(rr, jog)
        pos = nb.xyz(nb.mul(rj, nb.math('COSINE', a)), nb.mul(rj, nb.math('SINE', a)), LIFT)
        pts = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(n), 'Position': pos, 'Radius': 0.01})
        parts.append(_wire_attrs(nb, pts.outputs[0], 400000.0 + ti, idx, nb.div(rr - RING_IN, span), 0.0, -1.0, 0.0,
                                 4.0, 0.0, 0.0, 1.0, nb.div(idx, n), 1.0, 0.5))
    nb.next_col()
    # the solids: the board, the round chip (his lathed body and spun lid), the core ring on its top; the vias go on
    # as points (marked 4) and get their washers once their light is worked out
    side = nb.mul(nb.add(rout, 6.0), 2.0)
    board = nb.node('GeometryNodeMeshGrid', {'Size X': side, 'Size Y': side, 'Vertices X': 2, 'Vertices Y': 2})
    board = nb.store(_part(nb, board.outputs['Mesh'], 1.0), 'mx_S', 0.0)
    board = nb.switch('GEOMETRY', g.socket('Board'), None, board)
    body = _part(nb, _puck(nb, 1.58, 1.52, 0.32, 0.0), 2.0)
    lid = _part(nb, _puck(nb, 1.02, 0.99, 0.07, 0.32), 3.0, 1.0)
    circ = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 96, 'Radius': 1.18}).outputs['Curve']
    core = _part(nb, _band_loop(nb, circ, 0.16, 0.012, 0.326), 5.0)
    chip = nb.store(_join(nb, body, lid, core), 'mx_S', 0.0)
    solids = nb.store(_join(nb, board, chip), 'mx_u', 0.5)
    vp = nb.store(_join(nb, *vias), 'mx_u', 0.5)
    return _join(nb, *(parts + [vp, solids]))


def build_circuit():
    t = new_tree('MX Circuit')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum: each wire carries the history of its band')
    g.inp('React To', 'MENU', key='React', description='The hits that burst out of the chip and race along every wire')
    g.panel('Layout')
    g.inp('Layout', 'MENU', key='Layout', description="Board: his square chip, wires on a circle. Ring: his core ring, "
          'a round chip in three rings of wires, symmetric like a mandala')
    g.inp('Seed', 'INT', 0, 0, 100000, description='Another circuit (the jogs and which wires carry what)')
    g.inp('Board', 'BOOL', True, description='The dark board of bevelled cells under the circuit (off: the circuit '
          'alone on black, as the Core Ring)')
    g.panel('Board')
    g.inp('Wires', 'INT', 56, 3, 512, description='Wires round the chip (Ducky 3D: 56)')
    g.inp('Points', 'INT', 72, 4, 400, description='Points along each wire: more = crisper jogs and pulses')
    g.inp('Chip Size', 'FLOAT', 2.6, 0.1, 20.0, subtype='DISTANCE', description='The chip (Ducky 3D: 2.6); the wires '
          'start on a circle of 0.56 of it')
    g.inp('Reach', 'FLOAT', 6.5, 0.1, 50.0, subtype='DISTANCE', description='How far the wires run (Ducky 3D: 6.5)')
    g.panel('Ring')
    g.inp('Symmetry', 'INT', 8, 1, 32, description='How many mirrored sectors the circuit repeats round the core '
          '(Ducky 3D: 8)')
    g.inp('Ring Wires', 'INT', 48, 1, 512, key='Ring Wires', description='Wires in the inner ring (the middle ring '
          'has twice as many, the outer three times): a multiple of the symmetry keeps it exact')
    g.inp('Ring Reach', 'FLOAT', 9.0, 5.0, 50.0, subtype='DISTANCE', key='Ring Reach', description='How far the outer '
          'ring of wires runs (Ducky 3D: 12)')
    g.inp('Step', 'FLOAT', 0.07, 0.01, 1.0, subtype='DISTANCE', description='Point spacing along the ring wires '
          '(Ducky 3D: 0.06): smaller = crisper jogs and pulses')
    g.panel('Jogs')
    g.inp('Jog', 'FLOAT', 1.1, 0.0, 10.0, description='How far a wire steps sideways (Ducky 3D: 1.1; on the ring it '
          'scales his own jog for each ring)')
    g.inp('Jog Cells', 'FLOAT', 0.85, 0.01, 20.0, key='Cells', description='The Voronoi read for the jogs: higher = '
          'more, shorter jogs (Ducky 3D: 0.85 on the board, 0.75 on the ring)')
    g.panel('Data')
    g.inp('Travel (beats)', 'FLOAT', 1.0, 0.05, 16.0, key='Travel', description="How long a hit's pulse takes to reach "
          "the wires' ends: a point along a wire shows the music that long ago, scaled by how far out it is")
    g.inp('Burst', 'FLOAT', 2.2, 0.5, 5.0, description='How hard a pulse bursts out of the chip before it slows (1: at '
          'one speed; 2: half way in a quarter of the time)')
    g.inp('Fade', 'FLOAT', 0.7, 0.0, 1.0, subtype='FACTOR', description="How much a pulse dims by the wires' ends")
    g.inp('Kick', 'FLOAT', 1.0, 0.0, 20.0, description='How bright the hits run out')
    g.inp('Band Glow', 'FLOAT', 0.4, 0.0, 20.0, key='BandGlow', description="How bright each wire's band history is")
    g.inp('Curve', 'FLOAT', 5.0, 0.25, 8.0, description='Shapes the levels: higher = only the peaks light the wires')
    g.inp('Traffic', 'FLOAT', 0.3, 0.0, 1.0, subtype='FACTOR', description='The share of wires (thinner) that carry '
          'the snare and the hats as well')
    g.inp('Traffic Speed', 'FLOAT', 2.0, 0.1, 10.0, key='TrafficSpeed', description='How much faster the snare and '
          'hats traffic travels')
    g.inp('Snare', 'FLOAT', 0.9, 0.0, 20.0)
    g.inp('Hats', 'FLOAT', 0.7, 0.0, 20.0)
    g.inp('Flow', 'FLOAT', 0.12, 0.0, 10.0, description="His own slow pulses underneath, so the board is never dead "
          "(they don't follow the music)")
    g.inp('Flow Speed', 'FLOAT', 0.2, 0.0, 10.0, key='FlowSpeed', description='Their pulses a second')
    g.inp('Drop Glow', 'FLOAT', 0.5, 0.0, 10.0, key='DropGlow', description='How much brighter the drop runs: its '
          'downbeat ripples out like a hit')
    g.inp('Bass Swell', 'FLOAT', 0.3, 0.0, 5.0, key='BassSwell', description='How much the bass (as it was at that '
          'point) thickens the wires')
    g.inp('Core Flash', 'FLOAT', 1.0, 0.0, 20.0, key='CoreFlash', description='The light on the chip (the core ring, '
          "the seam at the chip's foot): a hit flashes it as its pulse leaves")
    g.panel('Look')
    g.inp('Thickness', 'FLOAT', 0.028, 0.0, 1.0, subtype='DISTANCE', description='The wires (Ducky 3D: 0.028)')
    g.inp('Tube Sides', 'INT', 8, 3, 16, key='Sides')
    g.inp('Material', 'MATERIAL', description='The board, the chip, its lid, the glass wires, the vias and the core '
          '(the Circuit surface draws each part)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    seed = g.socket('Seed')
    fps = g.socket('FPS')
    tsec = nb.div(C.frame, fps)
    kick = C.chan_at_s(react, C.frame)
    fpb = _fpb(nb, C)
    nb.next_col()
    geo = nb.menu_switch(g.socket('Layout'), [('Board', _board(nb, g, seed)), ('Ring', _ring(nb, g, seed))],
                         data_type='GEOMETRY')
    nb.next_col()
    # ---- the light along a wire is the song a moment ago: point S shows the music of Travel x S^Burst beats back
    # (a hit bursts out of the chip, then slows), dimming by Fade toward the end; each wire its band's history, the
    # traffic wires the snare and the hats (faster); the drop as it was there brightens it; his slow pulses under it
    S = nb.math('MAXIMUM', nb.named('mx_S'), 0.0)
    tau = nb.mul(nb.mul(g.socket('Travel'), fpb), nb.math('POWER', S, g.socket('Burst')))
    f1 = nb.sub(C.frame, tau)
    f2 = nb.sub(C.frame, nb.div(tau, nb.math('MAXIMUM', g.socket('TrafficSpeed'), 0.1)))
    band = nb.named('mx_band')
    lvl = nb.math('POWER', nb.math('MAXIMUM', C.spec_at(src, f1, band), 0.0), g.socket('Curve'))
    sep = nb.node('GeometryNodeSeparateComponents', {'Geometry': geo})
    pts = nb.out(sep, 'Point Cloud')
    # (each sample of the song is stored once: a field is worked out again for every node that reads it)
    pts = nb.store(pts, 'mx_k1', _lerp_at(nb, C, react, f1, sock=True))
    pts = nb.store(pts, 'mx_lv', nb.mul(lvl, nb.compare('GREATER_EQUAL', band, 0.0)))
    pts = nb.store(pts, 'mx_tr', nb.mul(nb.named('mx_traf'), nb.add(
        nb.mul(_lerp_at(nb, C, 'ch_snare', f2), g.socket('Snare')), nb.mul(_lerp_at(nb, C, 'ch_hats', f2),
                                                                         g.socket('Hats')))))
    pts = nb.store(pts, 'mx_dr', C.chan_at('ch_drop', f1))
    pts = nb.store(pts, 'mx_bs', C.chan_at('ch_bass', f1))
    k1, lvl, tr = nb.named('mx_k1'), nb.named('mx_lv'), nb.named('mx_tr')
    fade = nb.sub(1.0, nb.mul(g.socket('Fade'), S))
    hit = nb.mul(nb.mul(k1, g.socket('Kick')), nb.named('mx_sh'))
    data = nb.add(nb.add(hit, nb.mul(lvl, g.socket('BandGlow'))), tr)
    data = nb.mul(nb.mul(data, fade), nb.madd(nb.named('mx_dr'), g.socket('DropGlow'), 1.0))
    ph = nb.math('FRACT', nb.add(nb.sub(nb.mul(tsec, g.socket('FlowSpeed')), nb.mul(nb.named('mx_fp'), S)),
                                 nb.named('mx_fo')))
    flow = nb.mul(nb.mul(nb.map_range(ph, 0.0, 0.14, 1.0, 0.0, interp='SMOOTHSTEP'), nb.named('mx_fon')),
                  g.socket('Flow'))
    heat = nb.clamp(nb.add(nb.madd(lvl, 0.25, k1), nb.mul(tr, 0.5)), 0.0, 1.5)
    nb.next_col()
    via = _eq(nb, nb.named('mx_part'), 4.0)
    pts = _store_all(nb, pts, heat, nb.switch('FLOAT', via, S, 0.0), nb.named('mx_u'), kick)
    pts = nb.store(pts, 'mx_glow', nb.switch('FLOAT', via, nb.add(data, flow), nb.mul(data, 0.6)))
    split = nb.node('GeometryNodeSeparateGeometry', props={'domain': 'POINT'}, inputs={'Geometry': pts,
                                                                                       'Selection': via})
    # the vias: his washers on the points, lit as the music's ripple crosses them
    ring = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 8, 'Radius': 0.055}).outputs['Curve']
    washer = _band_loop(nb, ring, 0.04, 0.02, 0.01)
    vias = nb.node('GeometryNodeInstanceOnPoints', {'Points': nb.out(split, 'Selection'), 'Instance': washer})
    vias = nb.node('GeometryNodeRealizeInstances', {'Geometry': vias.outputs[0]}).outputs[0]
    wires = nb.out(split, 'Inverted')
    th = nb.mul(nb.mul(g.socket('Thickness'), nb.named('mx_thf')),
                nb.madd(nb.named('mx_bs'), g.socket('BassSwell'), 1.0))
    wires = nb.store(wires, 'mx_th', nb.mul(th, nb.madd(nb.math('MINIMUM', k1, 1.0), 0.2, 1.0)))
    # (each tube sits on the board however thick it swells)
    wires = nb.node('GeometryNodeSetPosition', {'Geometry': wires, 'Offset': nb.xyz(0.0, 0.0, nb.named('mx_th'))})
    p2c = nb.node('GeometryNodePointsToCurves', {'Points': wires.outputs[0],
                                                 'Curve Group ID': nb.named('mx_gid', 'INT'),
                                                 'Weight': nb.named('mx_w')})
    curves = nb.node('GeometryNodeSetSplineCyclic', {'Curve': _drop_ids(nb, p2c.outputs[0]),
                                                     'Selection': nb.compare('GREATER_THAN', nb.named('mx_cyc'), 0.5),
                                                     'Cyclic': True}).outputs[0]
    for a in HELPERS:                   # (before Curve to Mesh copies them onto every vertex of the tubes)
        curves = nb.node('GeometryNodeRemoveAttribute', {'Geometry': curves, 'Name': a}).outputs[0]
    tubes = nb.node('GeometryNodeRemoveAttribute', {'Geometry': _tubes(nb, g, curves), 'Name': 'mx_th'}).outputs[0]
    nb.next_col()
    # ---- the solids: the core (the core ring, the seam) flashes with the hit now; the rest only reflect
    solids = nb.out(sep, 'Mesh')
    core = _eq(nb, nb.named('mx_part'), 5.0)
    drop = _smooth(nb, C, 'ch_drop')
    cg = nb.mul(nb.mul(g.socket('CoreFlash'), nb.madd(kick, 3.0, 0.15)), nb.madd(drop, g.socket('DropGlow'), 1.0))
    solids = _store_all(nb, solids, nb.mul(core, nb.madd(kick, 0.8, 0.5)), 0.0, nb.named('mx_u'), kick)
    solids = nb.store(solids, 'mx_glow', nb.mul(core, cg))
    solids = nb.node('GeometryNodeSetMaterial', {'Geometry': _join(nb, solids, vias),
                                                 'Material': g.socket('Material')}).outputs[0]
    for a in HELPERS:
        solids = nb.node('GeometryNodeRemoveAttribute', {'Geometry': solids, 'Name': a}).outputs[0]
    nb.link(_join(nb, _drop_ids(nb, solids), tubes), g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'Layout', 'Board')
    t['mx_version'] = CIRCUIT_VERSION
    return t


# ------------------------------------------------------------------------------------ MX GlitchPanels (Ducky 3D)
# a panel's HUD dressing in his hologram language (glitch_panels, hud_rings): the kinds of line and, for each, its
# light and thickness - most of it dim, the frames and brackets brighter, the popping dots and squares brightest
G_GRID, G_FRAME, G_BRACKET, G_BOX, G_FINE, G_TICK, G_DASH, G_ARC, G_BACK = range(9)
G_LIGHT = (0.45, 1.25, 1.9, 0.85, 0.32, 0.7, 1.5, 1.15, 0.24)
G_THICK = (1.0, 1.5, 2.0, 1.0, 0.6, 0.8, 2.6, 1.3, 0.6)
# the sub-panels (u0, v0, u1, v1, shares of the panel -0.5 .. 0.5), clear of the middle the camera flies through: a
# finer grid, a dial (his hud ring), a read-out of the spectrum, and a plain one
G_BOXES = ((-0.44, 0.08, -0.07, 0.44), (0.07, 0.08, 0.44, 0.44), (0.07, -0.44, 0.44, -0.08),
           (-0.44, -0.44, -0.07, -0.24))
G_FINE_BOX, G_DIAL_BOX, G_READ_BOX = 0, 1, 2
G_READ = (6, 8)                 # the read-out: rows (a band each), dashes a row
G_DIAL = (4, 10, 36, 12)        # the dial: arcs, points an arc, points round the inner ring, ticks round it


def _and(nb, a, b):
    return nb.out(nb.node('FunctionNodeBooleanMath', props={'operation': 'AND'}, inputs={0: a, 1: b}))


def _strip(nb, geo):
    """The helper attributes (mxg_*) off in one go (before Curve to Mesh or instancing copies them everywhere)."""
    n = nb.node('GeometryNodeRemoveAttribute', {'Geometry': geo, 'Name': 'mxg_*'})
    nb.set(n, 'Pattern Mode', 'Wildcard')
    return n.outputs[0]


def _g_table():
    """The panel's fixed dressing: (u0, v0, cu0, cv0, u1, v1, cu1, cv1, kind) - each end a share of the panel's width
    and height plus so many grid cells, so the frames sit the same few cells off an edge at any size."""
    out = []
    o = 0.6                     # the frame: 0.6 cells outside the edge, open in the middle of each side
    for sv in (-1, 1):
        for su in (-1, 1):
            out.append((su * 0.5, sv * 0.5, su * o, sv * o, su * 0.15, sv * 0.5, 0.0, sv * o, G_FRAME))
            out.append((su * 0.5, sv * 0.5, su * o, sv * o, su * 0.5, sv * 0.12, su * o, 0.0, G_FRAME))
    b, a = 1.5, 3.0             # the corner brackets: 1.5 cells out, arms 3 cells long
    for sv in (-1, 1):
        for su in (-1, 1):
            out.append((su * 0.5, sv * 0.5, su * b, sv * b, su * 0.5, sv * 0.5, su * (b - a), sv * b, G_BRACKET))
            out.append((su * 0.5, sv * 0.5, su * b, sv * b, su * 0.5, sv * 0.5, su * b, sv * (b - a), G_BRACKET))
    for (u0, v0, u1, v1) in G_BOXES:  # the sub-panels: a thin frame, small brackets just outside its corners
        out += [(u0, v0, 0, 0, u1, v0, 0, 0, G_BOX), (u0, v1, 0, 0, u1, v1, 0, 0, G_BOX),
                (u0, v0, 0, 0, u0, v1, 0, 0, G_BOX), (u1, v0, 0, 0, u1, v1, 0, 0, G_BOX)]
        b, a = 0.45, 1.6
        for uu, su in ((u0, -1), (u1, 1)):
            for vv, sv in ((v0, -1), (v1, 1)):
                out.append((uu, vv, su * b, sv * b, uu, vv, su * (b - a), sv * b, G_BRACKET))
                out.append((uu, vv, su * b, sv * b, uu, vv, su * b, sv * (b - a), G_BRACKET))
    return out


def _g_points(nb, count, pos, gid, w, kind):
    """count points at pos, grouped into curves by gid (ordered by w), of a kind."""
    pts = nb.node('GeometryNodePoints', {'Count': count, 'Position': pos, 'Radius': 0.01}).outputs[0]
    pts = nb.store(pts, 'mx_gid', nb.float_to_int(gid), data_type='INT')
    return nb.store(nb.store(pts, 'mx_w', w), 'mxg_k', kind)


def _g_segs(nb, n, fn, base):
    """n two-point lines: fn(j, e) -> (x, y, kind) of line j's end e (0 / 1) -> points, line ids from base."""
    i = nb.index()
    j = nb.math('FLOOR', nb.div(i, 2.0))
    e = nb.math('FLOORED_MODULO', i, 2.0)
    x, y, kind = fn(j, e)
    cnt = nb.float_to_int(nb.mul(n, 2.0), 'ROUND')
    return _g_points(nb, cnt, nb.xyz(x, y, 0.0), nb.add(j, float(base)), e, kind)


def _g_dressing(nb, Wp, Hp, cw, ch):
    """The fixed dressing as points (two a line): the table's ends, read by Index Switches."""
    rows = _g_table()
    ends = [(r[0], r[1], r[2], r[3]) for r in rows] + [(r[4], r[5], r[6], r[7]) for r in rows]
    n = len(rows)
    i = nb.index()
    j = nb.math('FLOORED_MODULO', i, float(n))          # (point i: line i mod n; the starts, then the ends)
    e = nb.math('FLOOR', nb.div(i, float(n)))
    ii = nb.float_to_int(i)
    share = nb.index_switch(ii, [(a, b, 0.0) for a, b, _c, _d in ends], data_type='VECTOR')
    cells = nb.index_switch(ii, [(c, d, 0.0) for _a, _b, c, d in ends], data_type='VECTOR')
    kind = nb.index_switch(nb.float_to_int(j), [float(r[8]) for r in rows])
    pos = nb.vmath('ADD', nb.vmath('MULTIPLY', share, nb.xyz(Wp, Hp, 0.0)),
                   nb.vmath('MULTIPLY', cells, nb.xyz(cw, ch, 0.0)))
    return _g_points(nb, 2 * n, pos, nb.add(j, 10000.0), e, kind)


def _g_box(nb, k, Wp, Hp):
    """Sub-panel k -> (u0, v0, u1, v1) in metres."""
    u0, v0, u1, v1 = G_BOXES[k]
    return nb.mul(Wp, u0), nb.mul(Hp, v0), nb.mul(Wp, u1), nb.mul(Hp, v1)


def build_glitch_panels():
    """v29: his hologram panels with their HUD dressing (frames, corner brackets, sub-panels with a finer grid, tick
    rows, a dial, a read-out of the spectrum, plus marks set back behind), flown at a constant speed from the tempo,
    in three layouts: a Row (of one panel or of Size-small ones round an open middle), Walls bigger than the frame,
    and a Tunnel of them whose hits race down its walls (a delay line: a point d metres down shows the music of
    d / Light Speed ago). One panel is built and instanced on every panel's place (mirrored at random); the far ones
    keep only their grid, dots and squares (their dressing fades out first)."""
    t = new_tree('MX GlitchPanels')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('React To', 'MENU', key='React', description='The hits that flash the wires')
    g.inp('Source', 'MENU', key='Source', description='The spectrum the read-outs show')
    g.panel('Panels')
    g.inp('Layout', 'MENU', key='Layout', description='Row: a row of hologram panels flown through. Wall: each panel '
          'a wall bigger than the frame, flown through one after another. Tunnel: the panels as the walls of a '
          'tunnel flown down, the hits racing down them')
    g.inp('Size', 'FLOAT', 1.0, 0.1, 1.0, subtype='FACTOR', description="A panel's share of its place: 1 one panel, "
          '0.5 two by two, 0.33 three by three (smaller: more panels, denser)')
    g.inp('Panels', 'INT', 8, 2, 64, description='Panels in the row (in the Tunnel: rings of panels; Ducky 3D: two '
          'every 10 m)')
    g.inp('Spacing', 'FLOAT', 5.0, 0.2, 50.0, subtype='DISTANCE', description='From one panel to the next (in the '
          'Tunnel: the length of a ring of panels)')
    g.inp('Width', 'FLOAT', 2.0, 0.1, 50.0, subtype='DISTANCE', description="A panel's place (Ducky 3D: 2 x 3.5 m); "
          "in the Tunnel, the tunnel's width")
    g.inp('Height', 'FLOAT', 3.5, 0.1, 50.0, subtype='DISTANCE', description="A panel's place (the Tunnel doesn't use "
          'it)')
    g.inp('Gap', 'FLOAT', 0.12, 0.0, 0.9, subtype='FACTOR', description='Between panels, as a share of one')
    g.inp('Walls', 'INT', 4, 3, 24, description="The Tunnel's walls (4: square, 6: hexagonal, 12 and up with Round: "
          'a cylinder)')
    g.inp('Round', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='The Tunnel: 1 bends its walls onto a '
          'circle - a cylinder of hologram panels (v30)')
    g.inp('Scatter', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='0: the panels of a place in a neat '
          'lattice; higher: each nudged about and some left out (Row and Wall)')
    g.inp('Open Middle', 'BOOL', False, key='Open', description='Leave out the panels on the flight line, so the '
          'camera flies through an opening (Row and Wall with Size under 1)')
    g.inp('Columns', 'INT', 28, 2, 200, description='Wires across a panel (an even count keeps a wire off the flight '
          'line: Ducky 3D 28 x 46)')
    g.inp('Rows', 'INT', 46, 2, 200, description='Wires up')
    g.inp('Square Columns', 'INT', 10, 2, 100, key='SqCols', description='The coarser grid the squares sit on (Ducky '
          '3D: 10 x 16)')
    g.inp('Square Rows', 'INT', 16, 2, 100, key='SqRows')
    g.panel('Detail')
    g.inp('Detail', 'FLOAT', 1.0, 0.0, 4.0, description="The HUD dressing's light: frames and corner brackets, "
          'sub-panels with a finer grid, tick rows, a dial and a read-out of the spectrum (0: the plain grid)')
    g.inp('Back Layer', 'FLOAT', 1.0, 0.0, 4.0, key='Back', description='A dim layer of plus marks set back behind '
          'each panel (its light; 0: none)')
    g.inp('Back Offset', 'FLOAT', 0.35, 0.0, 5.0, subtype='DISTANCE', key='BackOff', description='How far behind its '
          'panel (on a 2 x 3.5 m panel: it scales with the panel)')
    g.panel('Glitch')
    g.inp('Every', 'MENU', key='Every', description='A new pattern every half beat, beat, two beats, bar or two bars')
    g.inp('Noise Scale', 'FLOAT', 1.7, 0.01, 50.0, key='NScale', description='The size of the patches that pop '
          '(Ducky 3D: 1.7)')
    g.inp('Dots', 'FLOAT', 0.55, 0.0, 1.0, subtype='FACTOR', description='Where the noise is above this, the dots are '
          'on (Ducky 3D: 0.5): lower = more')
    g.inp('Squares', 'FLOAT', 0.62, 0.0, 1.0, subtype='FACTOR', description='The same for the squares (Ducky 3D: '
          '0.57)')
    g.inp('Shimmer', 'FLOAT', 0.12, 0.0, 10.0, description="How fast the patterns drift between the beats (they don't "
          'follow the music)')
    g.panel('Music')
    g.inp('Hats Pops', 'FLOAT', 0.04, 0.0, 1.0, key='HatsPops', description='How far a hat lowers the dots\' '
          'threshold: more dots pop on each hat')
    g.inp('Snare Pops', 'FLOAT', 0.08, 0.0, 1.0, key='SnarePops', description="How far a snare lowers the squares' "
          'threshold')
    g.inp('Kick Flash', 'FLOAT', 0.5, 0.0, 20.0, key='KickFlash', description='How much brighter a hit makes the wires')
    g.inp('Drop Pops', 'FLOAT', 0.03, 0.0, 1.0, key='DropPops', description='How much busier the popping is in the '
          'drop')
    g.inp('Drop Glow', 'FLOAT', 0.6, 0.0, 10.0, key='DropGlow', description='How much brighter the drop is')
    g.inp('Beat Pulse', 'FLOAT', 0.0, 0.0, 20.0, key='BeatPulse', description='How much brighter the panels flash on '
          'every beat (v30; in the Tunnel the flash races down with the Light Speed)')
    g.inp('Beat Pops', 'FLOAT', 0.0, 0.0, 1.0, key='BeatPops', description='How far every beat lowers the dots\' and '
          'squares\' thresholds: a burst of them on the beat (v30)')
    g.inp('Light Speed', 'FLOAT', 0.0, 0.0, 2000.0, key='LSpeed', description='How fast the light of the hits races '
          'away into the depth (m/s): a panel d metres down shows the music of d / speed seconds ago (0: all at once)')
    g.panel('Flight')
    g.inp('Speed', 'FLOAT', 1.0, -8.0, 8.0, description='Panels flown past each beat (in the Tunnel: rings of panels)')
    g.inp('Ease', 'FLOAT', 1.0, 1.0, 10.0, description='1: a constant glide at the tempo; higher: a surge on each '
          'beat, then a glide to rest')
    g.inp('Fade (m)', 'FLOAT', 12.0, 0.5, 500.0, subtype='DISTANCE', key='Fade', description='How quickly the far '
          'panels fade (the rig\'s haze fades them too)')
    g.panel('Look')
    g.inp('Thickness', 'FLOAT', 0.004, 0.0, 0.1, subtype='DISTANCE', description='The wires (Ducky 3D: 0.005) on a 2 '
          'x 3.5 m panel: they scale with the panel')
    g.inp('Dot Size', 'FLOAT', 0.015, 0.0, 0.5, subtype='DISTANCE', key='DotSize', description='Ducky 3D: 0.015 (it '
          'scales with the panel)')
    g.inp('Square Size', 'FLOAT', 0.1, 0.0, 1.0, subtype='DISTANCE', key='SqSize', description='Ducky 3D: 0.1 (it '
          'scales with the panel)')
    g.inp('Forward', 'FLOAT', 0.16, -2.0, 2.0, subtype='DISTANCE', description='How far in front of its panel a square '
          'floats (Ducky 3D: 0.16)')
    g.inp('Tube Sides', 'INT', 4, 3, 16, key='Sides', description='Sides round each wire')
    g.inp('Material', 'MATERIAL')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    lay = nb.menu_switch(g.socket('Layout'), [('Row', 0), ('Wall', 1), ('Tunnel', 2)], data_type='INT')
    tun = nb.compare('EQUAL', lay, 2, data_type='INT')
    wall = nb.compare('EQUAL', lay, 1, data_type='INT')
    beat, bar = _smooth(nb, C, 'ch_beat'), _smooth(nb, C, 'ch_bar')
    clk = nb.menu_switch(g.socket('Every'), [('Half Beat', nb.mul(beat, 2.0)), ('Beat', beat),
                                             ('2 Beats', nb.mul(beat, 0.5)), ('Bar', bar),
                                             ('2 Bars', nb.mul(bar, 0.5))], data_type='FLOAT')
    drop = _smooth(nb, C, 'ch_drop')
    seed = g.socket('Seed')
    fps = g.socket('FPS')
    tsec = nb.div(C.frame, fps)
    lift = nb.madd(drop, g.socket('DropGlow'), 1.0)
    # the flight: Speed panels a beat, linear in the beat clock (Ease 1; higher surges on each beat, then glides);
    # the noise reshuffles on every step of the Every clock
    travel = nb.mul(_stepped(nb, beat, g.socket('Ease')), g.socket('Speed'))
    fl = nb.math('FLOOR', travel)
    fr = nb.sub(travel, fl)
    W = nb.add(nb.madd(nb.math('FLOOR', clk), 1.7, nb.mul(tsec, g.socket('Shimmer'))), nb.mul(seed, 0.37))
    N, sp = g.socket('Panels'), g.socket('Spacing')
    ls = g.socket('LSpeed')
    nb.next_col()
    # ---- the places: A x A panels each (Size 0.5: two by two), a place a slot of the row (a wall of a ring of the
    # tunnel, a regular polygon Width across with its floor flat)
    A = nb.math('MAXIMUM', nb.math('ROUND', nb.div(1.0, nb.math('MAXIMUM', g.socket('Size'), 0.05))), 1.0)
    S = nb.switch('FLOAT', tun, 1.0, g.socket('Walls'))
    M = nb.mul(nb.mul(A, A), S)                        # panels a slot
    Wd, Ht = g.socket('Width'), g.socket('Height')
    apo = nb.mul(Wd, 0.5)
    half = nb.div(math.pi, S)
    ww = nb.mul(nb.mul(apo, 2.0), nb.math('TANGENT', half))
    cell_w = nb.switch('FLOAT', tun, nb.div(Wd, A), nb.div(ww, A))
    cell_h = nb.switch('FLOAT', tun, nb.div(Ht, A), nb.div(sp, A))
    gap = nb.mul(g.socket('Gap'), nb.math('MINIMUM', cell_w, cell_h))
    gap = nb.mul(gap, nb.math('MAXIMUM', nb.compare('GREATER_THAN', A, 1.5), tun))
    Wp = nb.math('MAXIMUM', nb.sub(cell_w, gap), 0.01)
    Hp = nb.math('MAXIMUM', nb.sub(cell_h, gap), 0.01)
    Cx, Rz = g.socket('Columns'), g.socket('Rows')
    cw = nb.div(Wp, nb.math('MAXIMUM', nb.sub(Cx, 1.0), 1.0))
    ch = nb.div(Hp, nb.math('MAXIMUM', nb.sub(Rz, 1.0), 1.0))
    sc = nb.math('SQRT', nb.div(nb.mul(Wp, Hp), 7.0))             # the panel's scale against his 2 x 3.5 m
    nb.next_col()
    Np = nb.float_to_int(nb.mul(N, M), 'ROUND')
    i = nb.index()
    k = nb.math('FLOOR', nb.div(i, M))
    m = nb.math('FLOORED_MODULO', i, M)
    s = nb.math('FLOOR', nb.div(m, nb.mul(A, A)))
    q = nb.math('FLOORED_MODULO', m, nb.mul(A, A))
    ia = nb.math('FLOORED_MODULO', q, A)
    iu = nb.math('FLOOR', nb.div(q, A))
    y_slot = nb.mul(nb.sub(k, fr), sp)
    pid = nb.madd(nb.add(fl, k), M, m)                 # (a panel keeps its id all the way down the row)
    x_r = nb.mul(nb.sub(ia, nb.mul(nb.sub(A, 1.0), 0.5)), cell_w)     # Row / Wall: round the flight line
    z_r = nb.mul(nb.sub(iu, nb.mul(nb.sub(A, 1.0), 0.5)), cell_h)
    ph0 = nb.add(nb.mul(nb.div(s, S), TAU), nb.sub(-math.pi / 2, half))    # Tunnel: wall s (0 the floor)
    ph1 = nb.add(ph0, nb.mul(half, 2.0))
    rv = nb.div(apo, nb.math('COSINE', half))
    x0, z0 = nb.mul(rv, nb.math('COSINE', ph0)), nb.mul(rv, nb.math('SINE', ph0))
    x1, z1 = nb.mul(rv, nb.math('COSINE', ph1)), nb.mul(rv, nb.math('SINE', ph1))
    fa = nb.div(nb.add(ia, 0.5), A)
    x_t, z_t = nb.mixf(fa, x0, x1), nb.mixf(fa, z0, z1)
    y_t = nb.add(y_slot, nb.mul(nb.sub(nb.div(nb.add(iu, 0.5), A), 0.5), sp))
    ey_t = nb.math('ARCTAN2', nb.sub(z0, z1), nb.sub(x1, x0))         # (the wall's across direction onto X)
    px = nb.switch('FLOAT', tun, x_r, x_t)
    py = nb.switch('FLOAT', tun, y_slot, y_t)
    pz = nb.switch('FLOAT', tun, z_r, z_t)
    ex = nb.switch('FLOAT', tun, math.pi / 2, 0.0)
    ey = nb.switch('FLOAT', tun, 0.0, ey_t)
    nb.next_col()
    # a panel's light: the far end fades in over a spacing, the distance fades it, and one the camera flies through
    # dims to a quarter as it passes (half a spacing behind the origin)
    fin = nb.clamp(nb.div(nb.sub(nb.mul(nb.sub(N, 1.0), sp), py), sp))
    dim = nb.math('EXPONENT', nb.div(nb.math('MAXIMUM', py, 0.0), nb.mul(g.socket('Fade'), -1.0)))
    near = nb.switch('FLOAT', tun, nb.madd(_sstep(nb, py, nb.mul(sp, -0.5), 0.0), 0.75, 0.25), 1.0)
    lt = nb.mul(nb.mul(fin, dim), near)
    age = nb.div(nb.add(py, sp), nb.mul(N, sp))

    def delayed(y):
        """The frame a point y metres down shows: d / Light Speed ago, d its depth past the origin (0: now)."""
        dly = nb.div(nb.mul(nb.math('MAXIMUM', y, 0.0), fps), nb.math('MAXIMUM', ls, 0.001))
        return nb.sub(C.frame, nb.mul(dly, nb.compare('GREATER_THAN', ls, 0.0)))
    fd = delayed(py)
    pidi = nb.float_to_int(pid)
    flip_u = nb.madd(nb.compare('LESS_THAN', _rand(nb, 0.0, 1.0, pidi, nb.add(seed, 3.0)), 0.5), -2.0, 1.0)
    flip_v = nb.madd(nb.compare('LESS_THAN', _rand(nb, 0.0, 1.0, pidi, nb.add(seed, 7.0)), 0.5), -2.0, 1.0)
    # (Scatter: each panel nudged and some left out; Open Middle: none on the flight line - by the panel's own id,
    # so it keeps its place and its absence all the way down the row)
    scat = nb.mul(g.socket('Scatter'), nb.sub(1.0, tun))
    px = nb.add(px, nb.mul(nb.mul(scat, nb.mul(cell_w, 0.3)), _rand(nb, -1.0, 1.0, pidi, nb.add(seed, 11.0))))
    pz = nb.add(pz, nb.mul(nb.mul(scat, nb.mul(cell_h, 0.3)), _rand(nb, -1.0, 1.0, pidi, nb.add(seed, 13.0))))
    drop_r = nb.compare('LESS_THAN', _rand(nb, 0.0, 1.0, pidi, nb.add(seed, 17.0)), nb.mul(scat, 0.4))
    mid = _and(nb, nb.compare('LESS_THAN', nb.math('ABSOLUTE', x_r), nb.mul(cell_w, 0.45)),
               nb.compare('LESS_THAN', nb.math('ABSOLUTE', z_r), nb.mul(cell_h, 0.45)))
    drop_m = _and(nb, _and(nb, mid, g.socket('Open')), nb.compare('LESS_THAN', tun, 0.5))
    left_out = nb.out(nb.node('FunctionNodeBooleanMath', props={'operation': 'OR'}, inputs={0: drop_r, 1: drop_m}))
    # (the far panels, small near the vanishing point, keep their grid, dots and squares but not their dressing,
    # which fades out over the spacing before: the near ones carry it all)
    lod_at = nb.math('MAXIMUM', nb.mul(sp, 4.0), nb.mul(nb.mul(nb.sub(N, 1.0), sp), 0.4))
    pan = nb.node('GeometryNodePoints', {'Count': Np, 'Position': nb.xyz(px, py, pz), 'Radius': 0.01}).outputs[0]
    bp = _lerp_at(nb, C, 'ch_beat_pulse', fd)          # (v30: the beat of the moment its depth stands for)
    lt = nb.mul(lt, nb.madd(bp, g.socket('BeatPulse'), 1.0))
    for nm, v in (('mxg_pid', pid), ('mxg_lt', lt), ('mxg_ag', age), ('mxg_ex', ex), ('mxg_ey', ey), ('mxg_bp', bp),
                  ('mxg_hd', _lerp_at(nb, C, 'ch_hats', fd)), ('mxg_sd', _lerp_at(nb, C, 'ch_snare', fd)),
                  ('mxg_dd', _lerp_at(nb, C, 'ch_drop', fd)), ('mxg_kp', _lerp_at(nb, C, react, fd, sock=True)),
                  ('mxg_fu', flip_u), ('mxg_fv', flip_v), ('mxg_ld', _sstep(nb, py, lod_at, nb.sub(lod_at, sp))),
                  ('mxg_far', nb.compare('GREATER_THAN', py, lod_at))):
        pan = nb.store(pan, nm, v)
    pan = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT', 'mode': 'ALL'},
                  inputs={'Geometry': pan, 'Selection': left_out}).outputs[0]     # (after: the fields read the index)
    nb.next_col()

    # ---- one panel, its own way up (X across, Y up the panel, Z toward the camera): every panel is one of these
    def gx(c):
        return nb.sub(nb.mul(c, cw), nb.mul(Wp, 0.5))

    def gy(r):
        return nb.sub(nb.mul(r, ch), nb.mul(Hp, 0.5))

    def grid(j, e):                                     # the wires: Columns upright, Rows across
        up = nb.compare('LESS_THAN', j, Cx)
        x = nb.switch('FLOAT', up, nb.mul(nb.madd(e, 2.0, -1.0), nb.mul(Wp, 0.5)), gx(j))
        y = nb.switch('FLOAT', up, gy(nb.sub(j, Cx)), nb.mul(nb.madd(e, 2.0, -1.0), nb.mul(Hp, 0.5)))
        return x, y, float(G_GRID)
    wires_g = _g_segs(nb, nb.add(Cx, Rz), grid, 0)
    nb.next_col()
    dress = [_g_dressing(nb, Wp, Hp, cw, ch)]
    fu0, fv0, fu1, fv1 = _g_box(nb, G_FINE_BOX, Wp, Hp)            # the finer grid: three lines a cell
    nfu = nb.math('FLOOR', nb.div(nb.sub(fu1, fu0), nb.div(cw, 3.0)))
    nfv = nb.math('FLOOR', nb.div(nb.sub(fv1, fv0), nb.div(ch, 3.0)))

    def fine(j, e):                                     # (the lines inside: nfu - 1 upright, nfv - 1 across)
        up = nb.compare('LESS_THAN', j, nb.sub(nfu, 1.0))
        x = nb.switch('FLOAT', up, nb.mixf(e, fu0, fu1), nb.madd(nb.add(j, 1.0), nb.div(cw, 3.0), fu0))
        y = nb.switch('FLOAT', up, nb.madd(nb.add(nb.sub(j, nfu), 2.0), nb.div(ch, 3.0), fv0), nb.mixf(e, fv0, fv1))
        return x, y, float(G_FINE)
    dress.append(_g_segs(nb, nb.math('MAXIMUM', nb.sub(nb.add(nfu, nfv), 2.0), 0.0), fine, 20000))
    nb.next_col()
    nrt = nb.math('FLOOR', nb.div(nb.add(Rz, 1.0), 2.0))

    def ticks(j, e):        # the tick rows: under the panel one a column (every fourth long), up its left side
        bottom = nb.compare('LESS_THAN', j, Cx)         # one every other row (every fifth long)
        lb = nb.mul(nb.switch('FLOAT', nb.compare('LESS_THAN', nb.math('FLOORED_MODULO', j, 4.0), 0.5), 0.35, 0.8),
                    ch)
        yb = nb.sub(nb.mul(Hp, -0.5), nb.madd(e, lb, nb.mul(ch, 0.95)))
        r = nb.mul(nb.sub(j, Cx), 2.0)
        ll = nb.mul(nb.switch('FLOAT', nb.compare('LESS_THAN', nb.math('FLOORED_MODULO', r, 10.0), 0.5), 0.35, 0.8),
                    cw)
        xl = nb.sub(nb.mul(Wp, -0.5), nb.madd(e, ll, nb.mul(cw, 0.95)))
        return nb.switch('FLOAT', bottom, xl, gx(j)), nb.switch('FLOAT', bottom, gy(r), yb), float(G_TICK)
    dress.append(_g_segs(nb, nb.add(Cx, nrt), ticks, 30000))
    nb.next_col()
    # the read-out: rows of dashes in its sub-panel, a band a row, lit up to the band's level (each dash stores its
    # band and the share of the row it stands for)
    ru0, rv0, ru1, rv1 = _g_box(nb, G_READ_BOX, Wp, Hp)
    nr, nd = G_READ
    mu, mv = nb.mul(nb.sub(ru1, ru0), 0.08), nb.mul(nb.sub(rv1, rv0), 0.1)
    pu = nb.div(nb.sub(nb.sub(ru1, ru0), nb.mul(mu, 2.0)), float(nd))

    def dash(j, e):
        row = nb.math('FLOOR', nb.div(j, float(nd)))
        kk = nb.math('FLOORED_MODULO', j, float(nd))
        y = nb.sub(nb.sub(rv1, mv), nb.mul(nb.div(nb.add(row, 0.5), float(nr)),
                                           nb.sub(nb.sub(rv1, rv0), nb.mul(mv, 2.0))))
        return nb.add(nb.add(ru0, mu), nb.mul(pu, nb.madd(e, 0.72, kk))), y, float(G_DASH)
    rd = _g_segs(nb, float(nr * nd), dash, 40000)
    jj = nb.math('FLOOR', nb.div(nb.index(), 2.0))
    rd = nb.store(rd, 'mxg_band', nb.math('FLOOR', nb.div(jj, float(nd))))
    dress.append(nb.store(rd, 'mxg_df', nb.div(nb.add(nb.math('FLOORED_MODULO', jj, float(nd)), 0.5), float(nd))))
    nb.next_col()
    # the dial (his hud ring) in its sub-panel - and on the Wall a reticle round the flight line: a ring broken in
    # four, a thin ring inside it, ticks round it; it turns an eighth on each bar (eased) and drifts slowly
    na, npa, nin, ntk = G_DIAL
    per = na * npa + nin + ntk * 2
    du0, dv0, du1, dv1 = _g_box(nb, G_DIAL_BOX, Wp, Hp)
    turn = nb.add(nb.mul(_stepped(nb, bar, 3.0), TAU / 8.0), nb.mul(tsec, 0.06))
    i = nb.index()
    reticle = nb.compare('GREATER_THAN', nb.math('FLOOR', nb.div(i, float(per))), 0.5)
    j = nb.math('FLOORED_MODULO', i, float(per))
    cxr = nb.switch('FLOAT', reticle, nb.mul(nb.add(du0, du1), 0.5), 0.0)
    cyr = nb.switch('FLOAT', reticle, nb.mul(nb.add(dv0, dv1), 0.5), 0.0)
    rr = nb.switch('FLOAT', reticle, nb.mul(nb.math('MINIMUM', nb.sub(du1, du0), nb.sub(dv1, dv0)), 0.36),
                   nb.mul(nb.math('MINIMUM', cw, ch), 1.6))
    is_arc = nb.compare('LESS_THAN', j, float(na * npa))
    is_in = _and(nb, nb.compare('GREATER_EQUAL', j, float(na * npa)), nb.compare('LESS_THAN', j, float(na * npa + nin)))
    arc = nb.math('FLOOR', nb.div(j, float(npa)))
    pa = nb.math('FLOORED_MODULO', j, float(npa))
    a_arc = nb.add(nb.mul(arc, TAU / na), nb.mul(nb.div(pa, float(npa - 1)), TAU / na * 0.78))
    pi_ = nb.sub(j, float(na * npa))
    tk = nb.sub(j, float(na * npa + nin))
    tki = nb.math('FLOOR', nb.div(tk, 2.0))
    a_tk = nb.mul(nb.div(nb.add(tki, 0.5), float(ntk)), TAU)
    r_tk = nb.mul(rr, nb.madd(nb.math('FLOORED_MODULO', tk, 2.0), 0.12, 1.1))
    ang = nb.add(nb.switch('FLOAT', is_arc, nb.switch('FLOAT', is_in, a_tk, nb.mul(nb.div(pi_, float(nin)), TAU)),
                           a_arc), turn)
    rad = nb.switch('FLOAT', is_arc, nb.switch('FLOAT', is_in, r_tk, nb.mul(rr, 0.72)), rr)
    dpos = nb.xyz(nb.madd(rad, nb.math('COSINE', ang), cxr), nb.madd(rad, nb.math('SINE', ang), cyr), 0.0)
    dgid = nb.switch('FLOAT', is_arc, nb.switch('FLOAT', is_in, nb.add(tki, 100.0), 50.0), arc)
    dw = nb.switch('FLOAT', is_arc, nb.switch('FLOAT', is_in, nb.math('FLOORED_MODULO', tk, 2.0), pi_), pa)
    dkind = nb.switch('FLOAT', nb.compare('GREATER_EQUAL', j, float(na * npa + nin)), float(G_ARC), float(G_TICK))
    dial = _g_points(nb, nb.float_to_int(nb.mul(float(per), nb.add(1.0, wall)), 'ROUND'), dpos,
                     nb.add(nb.madd(nb.math('FLOOR', nb.div(i, float(per))), 1000.0, dgid), 50000.0), dw, dkind)
    dress.append(nb.store(dial, 'mxg_cyc', nb.switch('FLOAT', is_in, 0.0, 1.0)))
    nb.next_col()
    ncx = nb.math('FLOOR', nb.div(nb.add(Cx, 1.0), 4.0))       # the back layer: plus marks at every fourth crossing
    ncy = nb.math('FLOOR', nb.div(nb.add(Rz, 1.0), 4.0))
    arm = nb.mul(nb.math('MINIMUM', cw, ch), 0.3)

    def plus(j, e):
        mk = nb.math('FLOOR', nb.div(j, 2.0))
        hz = nb.math('FLOORED_MODULO', j, 2.0)
        cx = gx(nb.madd(nb.math('FLOORED_MODULO', mk, ncx), 4.0, 2.0))
        cy = gy(nb.madd(nb.math('FLOOR', nb.div(mk, ncx)), 4.0, 2.0))
        o = nb.mul(nb.madd(e, 2.0, -1.0), arm)
        return nb.add(cx, nb.mul(o, hz)), nb.add(cy, nb.mul(o, nb.sub(1.0, hz))), float(G_BACK)
    back = _g_segs(nb, nb.mul(nb.mul(ncx, ncy), 2.0), plus, 60000)
    back = nb.node('GeometryNodeSetPosition', {'Geometry': back, 'Offset': nb.xyz(0.0, 0.0, nb.mul(
        nb.mul(g.socket('BackOff'), sc), -1.0))}).outputs[0]
    nb.next_col()

    def as_curves(p):
        ki = nb.float_to_int(nb.named('mxg_k'), 'ROUND')
        p = nb.store(nb.store(p, 'mxg_wt', nb.index_switch(ki, list(G_LIGHT))), 'mxg_tw',
                     nb.index_switch(ki, list(G_THICK)))
        p = nb.store(p, 'mxg_lu', nb.div(nb.sep(nb.position())[0], Wp))
        p2c = nb.node('GeometryNodePointsToCurves', {'Points': p, 'Curve Group ID': nb.named('mx_gid', 'INT'),
                                                     'Weight': nb.named('mx_w')})
        return nb.node('GeometryNodeSetSplineCyclic', {
            'Curve': _drop_ids(nb, p2c.outputs[0]), 'Cyclic': True,
            'Selection': nb.compare('GREATER_THAN', nb.named('mxg_cyc'), 0.5)}).outputs[0]
    on_d = nb.compare('GREATER_THAN', g.socket('Detail'), 0.0)
    on_b = nb.compare('GREATER_THAN', g.socket('Back'), 0.0)
    curves = as_curves(_join(nb, wires_g, nb.switch('GEOMETRY', on_d, None, _join(nb, *dress)),
                             nb.switch('GEOMETRY', on_b, None, back)))
    plain = as_curves(wires_g)
    nb.next_col()

    def cands(cols, rows, z, part):
        """The dots on the wire grid's crossings, the squares on the coarse grid set forward: each stores where it
        is in his noise (the panel in metres of his 2 x 3.5 m, so the patches keep their size on any panel)."""
        ii = nb.index()
        u = nb.sub(nb.div(nb.math('FLOORED_MODULO', ii, cols), nb.math('MAXIMUM', nb.sub(cols, 1.0), 1.0)), 0.5)
        v = nb.sub(nb.div(nb.math('FLOOR', nb.div(ii, cols)), nb.math('MAXIMUM', nb.sub(rows, 1.0), 1.0)), 0.5)
        p = nb.node('GeometryNodePoints', {'Count': _imul(nb, cols, rows), 'Radius': 0.01,
                                           'Position': nb.xyz(nb.mul(u, Wp), nb.mul(v, Hp), z)}).outputs[0]
        p = nb.store(nb.store(p, 'mxg_nu', nb.mul(nb.mul(u, 3.5), nb.div(Wp, Hp))), 'mxg_nv', nb.mul(v, 3.5))
        return nb.store(nb.store(p, 'mx_part', part), 'mxg_lu', u)
    dots_c = cands(Cx, Rz, 0.0, 1.0)
    sq_c = cands(g.socket('SqCols'), g.socket('SqRows'), nb.mul(g.socket('Forward'), sc), 2.0)
    nb.next_col()
    # ---- every panel: the one panel turned and placed (mirrored at random, so its sub-panels sit four ways)
    rot = nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(nb.named('mxg_ex'), nb.named('mxg_ey'), 0.0)})
    flips = nb.xyz(nb.named('mxg_fu'), nb.named('mxg_fv'), 1.0)
    far = nb.compare('GREATER_THAN', nb.named('mxg_far'), 0.5)
    near_i = nb.node('GeometryNodeInstanceOnPoints', {
        'Points': pan, 'Instance': _join(nb, curves, dots_c, sq_c), 'Rotation': rot.outputs[0], 'Scale': flips,
        'Selection': nb.out(nb.node('FunctionNodeBooleanMath', props={'operation': 'NOT'}, inputs={0: far}))})
    far_i = nb.node('GeometryNodeInstanceOnPoints', {'Points': pan, 'Selection': far, 'Rotation': rot.outputs[0],
                                                     'Instance': _join(nb, plain, dots_c, sq_c), 'Scale': flips})
    geo = nb.node('GeometryNodeRealizeInstances', {'Geometry': _join(nb, near_i.outputs[0], far_i.outputs[0])})
    sep = nb.node('GeometryNodeSeparateComponents', {'Geometry': geo.outputs[0]})
    nb.next_col()
    # ---- the wires: a point's light is its panel's, flashed by the hit of the moment its depth stands for (with a
    # Light Speed; at 0 all at once, the panel's own); the read-outs lit up to their band's level
    wires = nb.out(sep, 'Curve')
    py_ = nb.sep(nb.position())[1]
    fw = delayed(py_)
    racing = nb.compare('GREATER_THAN', ls, 0.0)
    kd_pt = _lerp_at(nb, C, react, fw, sock=True)
    wires = nb.store(wires, 'mxg_kd', nb.switch('FLOAT', racing, nb.named('mxg_kp'), kd_pt))
    kd = nb.named('mxg_kd')
    kindw = nb.named('mxg_k')
    gone = _sstep(nb, py_, nb.mul(sp, -0.62), nb.mul(sp, -0.45))     # (nothing flies into the lens)
    base = nb.mul(nb.mul(nb.named('mxg_lt'), lift), gone)
    dsel = nb.node('GeometryNodeSeparateGeometry', props={'domain': 'CURVE'},
                   inputs={'Geometry': wires, 'Selection': _eq(nb, kindw, float(G_DASH))})
    band = nb.mul(nb.div(nb.add(nb.named('mxg_band'), 0.5), float(nr)), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.7))
    lit_d = nb.compare('GREATER_THAN', nb.math('POWER', nb.math('MAXIMUM', C.spec_at(src, fw, band), 0.0), 0.6),
                       nb.named('mxg_df'))
    dashes = nb.store(nb.out(dsel, 'Selection'), 'mx_glow', nb.mul(
        nb.mul(base, nb.mul(nb.named('mxg_wt'), nb.named('mxg_ld'))),
        nb.mul(nb.switch('FLOAT', lit_d, 0.12, 1.0), g.socket('Detail'))))
    dashes = nb.store(dashes, 'mx_val', nb.switch('FLOAT', lit_d, 0.35, 0.75))
    wt = nb.mul(nb.named('mxg_wt'), nb.switch('FLOAT', nb.compare('GREATER_THAN', kindw, 0.5), 1.0, nb.mul(
        nb.named('mxg_ld'), nb.switch('FLOAT', _eq(nb, kindw, float(G_BACK)), g.socket('Detail'), g.socket('Back')))))
    rest = nb.store(nb.out(dsel, 'Inverted'), 'mx_glow', nb.mul(nb.mul(base, wt),
                                                                nb.madd(kd, g.socket('KickFlash'), 1.0)))
    rest = nb.store(rest, 'mx_val', nb.madd(kd, 0.1, 0.35))
    wires = _join(nb, rest, dashes)
    for nm, v in (('mx_age', nb.named('mxg_ag')), ('mx_u', nb.add(nb.named('mxg_lu'), 0.5)), ('mx_kick', kd),
                  ('mx_part', 0.0), ('mx_th', nb.mul(nb.mul(g.socket('Thickness'), sc), nb.named('mxg_tw')))):
        wires = nb.store(wires, nm, v)
    wires = _tubes(nb, g, _strip(nb, wires))
    nb.next_col()
    # ---- the dots (on where the noise is over a threshold the hats lower) and the squares (the snare's), his one
    # noise for both, hard on / off; each lit by its panel's light and the hit of its moment
    cand = nb.out(sep, 'Point Cloud')
    dropd = nb.named('mxg_dd')
    bpop = nb.mul(nb.named('mxg_bp'), g.socket('BeatPops'))
    thr_d = nb.sub(g.socket('Dots'), nb.add(nb.madd(nb.named('mxg_hd'), g.socket('HatsPops'),
                                                    nb.mul(dropd, g.socket('DropPops'))), bpop))
    thr_s = nb.sub(g.socket('Squares'), nb.add(nb.madd(nb.named('mxg_sd'), g.socket('SnarePops'),
                                                       nb.mul(dropd, g.socket('DropPops'))), bpop))
    is_sq = _eq(nb, nb.named('mx_part'), 2.0)
    nz = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '4D'},
                 inputs={'Vector': nb.xyz(nb.named('mxg_nu'), nb.named('mxg_nv'), nb.mul(nb.named('mxg_pid'), 4.13)),
                         'W': W, 'Scale': g.socket('NScale'), 'Detail': 0.0})
    cand = nb.store(cand, 'mxg_n', nb.sub(nb.out(nz, 'Fac'), nb.switch('FLOAT', is_sq, thr_d, thr_s)))
    cand = nb.store(cand, 'mxg_lt', nb.mul(nb.named('mxg_lt'), _sstep(nb, nb.sep(nb.position())[1],
                                                                      nb.mul(sp, -0.62), nb.mul(sp, -0.45))))
    on = _and(nb, nb.compare('GREATER_THAN', nb.named('mxg_n'), 0.0),
              nb.compare('GREATER_THAN', nb.named('mxg_lt'), 0.002))
    cand = nb.out(nb.node('GeometryNodeSeparateGeometry', props={'domain': 'POINT'},
                          inputs={'Geometry': cand, 'Selection': on}), 'Selection')
    kp = nb.named('mxg_kp')
    gl = nb.switch('FLOAT', is_sq, nb.madd(nb.named('mxg_hd'), 0.5, 1.0), nb.madd(nb.named('mxg_sd'), 0.6, 1.1))
    cand = _store_all(nb, cand, nb.add(nb.madd(nb.named('mxg_n'), 2.0, 0.5), nb.mul(kp, 0.2)), nb.named('mxg_ag'),
                      nb.add(nb.named('mxg_lu'), 0.5), kp)
    cand = nb.store(cand, 'mx_glow', nb.mul(nb.mul(nb.named('mxg_lt'), nb.madd(dropd, g.socket('DropGlow'), 1.0)),
                                            gl))
    split = nb.node('GeometryNodeSeparateGeometry', props={'domain': 'POINT'}, inputs={'Geometry': cand,
                                                                                       'Selection': is_sq})
    ico = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': 1}).outputs['Mesh']
    dsz = nb.mul(g.socket('DotSize'), sc)
    dots = nb.node('GeometryNodeInstanceOnPoints', {'Points': _strip(nb, nb.out(split, 'Inverted')), 'Instance': ico,
                                                    'Scale': nb.xyz(dsz, dsz, dsz)})
    dots = nb.node('GeometryNodeRealizeInstances', {'Geometry': dots.outputs[0]}).outputs[0]
    quad = nb.node('GeometryNodeMeshGrid', {'Size X': 1.0, 'Size Y': 1.0, 'Vertices X': 2, 'Vertices Y': 2})
    ssz = nb.mul(g.socket('SqSize'), sc)
    rq = nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(nb.named('mxg_ex'), nb.named('mxg_ey'), 0.0)})
    sqs = nb.node('GeometryNodeInstanceOnPoints', {'Points': nb.out(split, 'Selection'), 'Rotation': rq.outputs[0],
                                                   'Instance': quad.outputs['Mesh'], 'Scale': nb.xyz(ssz, ssz, ssz)})
    sqs = _strip(nb, nb.node('GeometryNodeRealizeInstances', {'Geometry': sqs.outputs[0]}).outputs[0])
    small = nb.node('GeometryNodeSetMaterial', {'Geometry': _join(nb, dots, sqs),
                                                'Material': g.socket('Material')}).outputs[0]
    out = nb.node('GeometryNodeRemoveAttribute', {'Geometry': _join(nb, wires, small), 'Name': 'mx_th'}).outputs[0]
    # (v30: Round - the Tunnel's flat walls bent onto the circle they touch: a point at angle a from its wall's middle
    # is pulled in by cos a, so the walls' middles stay and their ends come round; the squares keep their offset)
    ox, oy, oz = nb.sep(nb.position())
    ang = nb.add(nb.math('ARCTAN2', oz, ox), nb.add(math.pi / 2, half))
    phi = nb.sub(nb.math('FLOORED_MODULO', ang, nb.mul(half, 2.0)), half)
    k_r = nb.mixf(nb.mul(g.socket('Round'), tun), 1.0, nb.math('COSINE', phi))
    out = nb.node('GeometryNodeSetPosition', {'Geometry': out, 'Position': nb.xyz(nb.mul(ox, k_r), oy,
                                                                                    nb.mul(oz, k_r))}).outputs[0]
    nb.link(out, g.out_socket('Geometry'))
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'Layout', 'Row')
    _menu_default(g, 'Every', 'Beat')
    t['mx_version'] = GLITCH_VERSION
    return t


BUILDERS = {'MX Circuit': build_circuit, 'MX GlitchPanels': build_glitch_panels}
build_circuit.version = CIRCUIT_VERSION
build_glitch_panels.version = GLITCH_VERSION
