"""v49: Song Machines, round 21 ("can u do another batch just like last round") - five more machines, each moving on
the song's grid, on dark grounds, as geometry-node visualizers. Each reads the baked audio like groups.py's (MX_DATA_*:
plays, scrubs and renders exactly, nothing running at render time) and stores mx_val / mx_age / mx_u / mx_kick /
mx_glow, so it wears any Surface.

  MX Clockwork    An exposed watch movement counting the song: the escape wheel ticking a tooth on every beat and the
                  whole train stepping with it, the lever flicking over, the balance wheel swinging through its middle
                  on the beat (its hairspring coiling and uncoiling), a beat hand going round once a bar and a phrase
                  hand once every sixteen; the jewels pulsing on the kick, each wheel's ring lit by its band
  MX PressLine    A stamping line: a conveyor stepping the blanks one station on every beat, three presses slamming
                  down to strike exactly on their hits - the kick's big press in the middle, the snare's and the hats'
                  either side - each coming down faster and faster to land on its hit and lifting off, the die hot and
                  a spray of sparks off every strike, the blanks punched, embossed and folded as they pass
  MX Strandbeest  A strandbeest walking on the spot: twelve of Jansen's linkage legs on one crankshaft, the crank
                  turning once every two beats so a foot comes down on every beat and half beat, the feet flashing
                  and kicking up sand as they land, the body dipping on the kick, the joints lit by their bands
  MX MusicBox     A music box playing the song: the song's hits as pins on a turning brass drum - the kicks on the low
                  teeth, the bass, the snares in the middle, the hats on the high teeth, each on the tooth its pitch
                  picks - every pin lifting its tooth and letting it go exactly as the hit sounds, the tooth ringing
                  and glowing; a governor fan spinning
  MX WaveMachine  A wave machine: a ladder of rods on a torsion wire, every kick twisting a pulse in from the left end
                  and every snare from the right, each crossing the machine in a bar and coming back off the far end,
                  the hats rippling it, the bass swinging it in a standing wave on the beat; the rods' tips lit by
                  how far they are thrown
"""
import math

from .groups import SPEC_SOURCES, Ctx, _join, _menu_default, data_inputs
from .groups_art import _rand
from .groups_v29b import _at_t, _smooth
from .groups_v44 import _remove, _set_mat
from .groups_v47 import _box, _count, _hits_near, _len_xy, _onset, _parts, _tube
from .groups_v48 import _euler, _level, _on, _rate, _slots, _snap, _xform
from .nodes import NB, Iface, new_tree

V49_VERSION = 1
# (v50, round 22's mark on the Song Machines 6 page: Press Line "can u add more detail into the models and make it more
# industrial looking" - its Industrial Detail, off by default: off, the line is round 21's to the bit (tests/bl_v50.py
# against tests/ref/groups_v49_r21.py); the Look turns it on)
V49_CHANGED = {'MX PressLine': 2}
TAU = 2.0 * math.pi
HALF_PI = 0.5 * math.pi


# ------------------------------------------------------------------------------------ shared
def _tick(nb, C, ease, snap):
    """The beats so far, each step taken over the first Ease of its beat (snapped from the beat with snap 1): the count
    plus the eased phase - a clock's tick."""
    beat = _smooth(nb, C, 'ch_beat')
    ph = nb.math('FRACT', beat)
    return nb.add(nb.math('FLOOR', beat), _snap(nb, nb.div(ph, nb.math('MAXIMUM', ease, 0.01)), snap))


def _stat(nb, geo, value, sel):
    n = nb.node('GeometryNodeAttributeStatistic', props={'data_type': 'FLOAT', 'domain': 'POINT'},
                inputs={'Geometry': geo, 'Selection': sel, 'Attribute': value})
    return n


def _last_next(nb, C, onset, lo, hi, name):
    """The song frames of the last hit at or before now and the next after it, among the hits from lo to hi frames
    from now: (last, has_last, next, has_next)."""
    pts = _hits_near(nb, C, onset, lo, hi, name=name)
    fh = nb.named(name)
    past = nb.compare('LESS_EQUAL', fh, C.frame)
    fut = nb.compare('GREATER_THAN', fh, C.frame)
    last = nb.out(_stat(nb, pts, fh, past), 'Max')
    nxt = nb.out(_stat(nb, pts, fh, fut), 'Min')
    n_past = nb.out(_stat(nb, pts, 1.0, past), 'Sum')
    n_fut = nb.out(_stat(nb, pts, 1.0, fut), 'Sum')
    return last, nb.compare('GREATER_THAN', n_past, 0.5), nxt, nb.compare('GREATER_THAN', n_fut, 0.5)


def _circ(nb, c1, r1, c2, r2, side):
    """Where two circles in the x-y plane cross (c1, c2 vectors, r1, r2 their radii): the crossing on the left of
    c1 -> c2 (side 1) or on its right (side -1)."""
    d_v = nb.vmath('SUBTRACT', c2, c1)
    d = nb.math('MAXIMUM', nb.vmath('LENGTH', d_v), 1e-6)
    a = nb.div(nb.add(nb.sub(nb.mul(r1, r1), nb.mul(r2, r2)), nb.mul(d, d)), nb.mul(d, 2.0))
    h = nb.math('SQRT', nb.math('MAXIMUM', nb.sub(nb.mul(r1, r1), nb.mul(a, a)), 0.0))
    dx, dy, _dz = nb.sep(d_v)
    ux, uy = nb.div(dx, d), nb.div(dy, d)
    mx_, my_, _mz = nb.sep(c1)
    px = nb.add(nb.add(mx_, nb.mul(ux, a)), nb.mul(nb.mul(uy, -1.0), nb.mul(h, side)))
    py = nb.add(nb.add(my_, nb.mul(uy, a)), nb.mul(ux, nb.mul(h, side)))
    return nb.xyz(px, py, 0.0)


def _rod(nb, pts, a, b, radius, verts=8):
    """A cylinder from a to b at each point (a, b vector fields on the points), realized."""
    cyl = nb.node('GeometryNodeMeshCylinder', {'Vertices': verts, 'Radius': 1.0, 'Depth': 1.0}).outputs['Mesh']
    d = nb.vmath('SUBTRACT', b, a)
    ln = nb.vmath('LENGTH', d)
    pts = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Position': nb.vmath('SCALE', nb.vmath('ADD', a, b),
                                                                                  scale=0.5)}).outputs[0]
    rot = nb.node('FunctionNodeAlignRotationToVector', props={'axis': 'Z'}, inputs={'Vector': d}).outputs[0]
    inst = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': cyl, 'Rotation': rot,
                                                    'Scale': nb.xyz(radius, radius, ln)}).outputs[0]
    return nb.node('GeometryNodeRealizeInstances', {'Geometry': inst}).outputs[0]


def _realize(nb, pts, inst, rot=None, scale=None):
    ins = {'Points': pts, 'Instance': inst}
    if rot is not None:
        ins['Rotation'] = rot
    if scale is not None:
        ins['Scale'] = scale
    return nb.node('GeometryNodeRealizeInstances', {'Geometry': nb.node('GeometryNodeInstanceOnPoints', ins
                                                                        ).outputs[0]}).outputs[0]


def _points(nb, n):
    return nb.node('GeometryNodePoints', {'Count': nb.float_to_int(n, 'ROUND') if not isinstance(n, int) else n,
                                          'Radius': 0.01}).outputs[0]


def _ind(nb, geo, part, ind, **vals):
    """v50: a piece of Industrial Detail: its part (as the plain line's) and mx_ind, the material it is made of (1
    painted steel, 2 chrome, 3 bare steel, 4 rubber, 5 cabinet paint, 6 a lamp, 7 tread plate)."""
    geo = _parts(nb, geo, part, **dict({'u': 0.0, 'val': 0.0, 'age': 0.0, 'lvl': 0.0, 'hit': 0.0}, **vals))
    return nb.store(geo, 'mx_ind', float(ind))


def _cyl_ax(nb, r, depth, at, axis='Z', verts=24):
    """A cylinder centred at `at`, along x, y or z."""
    m = nb.node('GeometryNodeMeshCylinder', {'Vertices': verts, 'Radius': r, 'Depth': depth}).outputs['Mesh']
    rot = {'Z': None, 'X': _euler(nb, 0.0, HALF_PI, 0.0), 'Y': _euler(nb, HALF_PI, 0.0, 0.0)}[axis]
    return _xform(nb, m, translate=at, rot=rot)


def _bolt_row(nb, a, b, n, r, depth, axis='Y'):
    """n hex bolt heads from a to b (vectors), each r across, `depth` proud, along the axis they point."""
    line = nb.node('GeometryNodeMeshLine', props={'mode': 'END_POINTS'}, inputs={'Count': n, 'Start Location': a,
                                                                                'Offset': b}).outputs[0]
    head = _cyl_ax(nb, r, depth, nb.xyz(0.0, 0.0, 0.0), axis=axis, verts=6)
    return _realize(nb, line, head)


def _hose(nb, a, ha, hb, b, r):
    """A hose: a Bezier from a to b with handles ha, hb, r thick."""
    c = nb.node('GeometryNodeCurvePrimitiveBezierSegment', {'Resolution': 16, 'Start': a, 'Start Handle': ha,
                                                            'End Handle': hb, 'End': b}).outputs['Curve']
    return _tube(nb, c, r, res=10)


# ------------------------------------------------------------------------------------ MX Clockwork
# The train, laid out in the plane of the movement (x right, z up, the dial side toward you: -y). Each wheel: its
# teeth, module, centre, depth (+y: further back), and what turns it - the escape wheel the tick itself, a wheel on
# the same arbor as another, or a wheel meshing with one (at that angle from it). Spoked wheels have spokes; the
# hands ride on the beat pinion (round once a bar) and the phrase wheel (once every sixteen bars).
CW_ESCAPE_TEETH = 16
CW_TRAIN = (
    # key,     teeth, module, (x, z),  depth, drive,                    spokes, band
    ('escape', 16, 0.052, (0.0, 0.0), 0.0, ('tick',), 5, 0.55),
    ('third', 48, 0.02, None, 0.07, ('axle', 'escape'), 6, 0.35),
    ('beat', 12, 0.02, None, 0.07, ('mesh', 'third', -120.0), 0, 0.75),
    ('epin', 10, 0.02, None, 0.14, ('axle', 'escape'), 0, 0.9),
    ('phrase', 40, 0.02, None, 0.14, ('mesh', 'epin', 155.0), 5, 0.2),
    ('ppin', 8, 0.02, None, 0.21, ('axle', 'phrase'), 0, 0.95),
    ('centre', 56, 0.02, None, 0.21, ('mesh', 'ppin', 215.0), 6, 0.1),
    ('cpin', 10, 0.02, None, 0.28, ('axle', 'centre'), 0, 1.0),
    ('barrel', 80, 0.02, None, 0.28, ('mesh', 'cpin', 250.0), 6, 0.0),
)


def _cw_layout():
    """Each wheel's centre (x, z), and its angle as k x the escape wheel's + phi (meshing wheels turned the other way
    by the teeth's ratio, set so their teeth fall between each other's)."""
    out = {}
    for key, z, m, at, depth, drive, spokes, band in CW_TRAIN:
        if drive[0] == 'tick':
            out[key] = {'c': at, 'k': 1.0, 'phi': 0.0}
        elif drive[0] == 'axle':
            o = out[drive[1]]
            out[key] = {'c': o['c'], 'k': o['k'], 'phi': o['phi']}
        else:
            a = out[drive[1]]
            za = next(t[1] for t in CW_TRAIN if t[0] == drive[1])
            ma = next(t[2] for t in CW_TRAIN if t[0] == drive[1])
            dist = 0.5 * m * (za + z) if abs(ma - m) < 1e-9 else 0.5 * (ma * za + m * z)
            beta = math.radians(drive[2])
            c = (a['c'][0] + dist * math.cos(beta), a['c'][1] + dist * math.sin(beta))
            r = za / float(z)
            out[key] = {'c': c, 'k': -r * a['k'],
                        'phi': -r * a['phi'] + r * beta + beta + math.pi - math.pi / z}
        out[key].update(z=z, m=m, depth=depth, spokes=spokes, band=band)
    return out


def _gear(nb, z, m, th, spokes, club=False):
    """A wheel in the x-y plane, its axis z, its teeth (z of them, module m) round it, th thick: a solid disc for a
    pinion; a rim, a hub and spokes for a wheel; club-shaped teeth leaning forward for the escape wheel."""
    rp = 0.5 * m * z
    root = rp - 1.25 * m
    tip = rp + m
    if spokes:
        rim_w = max(0.14 * rp, 2.5 * m)
        c = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': max(z * 3, 48), 'Radius': root - 0.5 * rim_w}
                    ).outputs['Curve']
        c = nb.node('GeometryNodeSetCurveNormal', {'Curve': c, 'Mode': 'Z Up'}).outputs[0]
        pr = nb.node('GeometryNodeCurvePrimitiveQuadrilateral', props={'mode': 'RECTANGLE'}, inputs={
            'Width': th, 'Height': rim_w}).outputs['Curve']
        body = [nb.node('GeometryNodeCurveToMesh', {'Curve': c, 'Profile Curve': pr, 'Fill Caps': False}).outputs[0]]
        hub_r = max(0.16 * rp, 2.0 * m)
        body.append(nb.node('GeometryNodeMeshCylinder', {'Vertices': 32, 'Radius': hub_r, 'Depth': th * 1.4}
                            ).outputs['Mesh'])
        sl = root - 0.5 * rim_w
        for i in range(spokes):
            a = TAU * i / spokes
            sp = nb.node('GeometryNodeMeshCube', {'Size': nb.xyz(sl, max(0.07 * rp, 1.6 * m), th * 0.8)}
                         ).outputs['Mesh']
            body.append(_xform(nb, sp, translate=nb.xyz(0.5 * sl * math.cos(a), 0.5 * sl * math.sin(a), 0.0),
                               rot=_euler(nb, 0.0, 0.0, a)))
    else:
        body = [nb.node('GeometryNodeMeshCylinder', {'Vertices': max(z * 4, 32), 'Radius': root, 'Depth': th}
                        ).outputs['Mesh']]
    # (the teeth: a box each, from the root to the tip; the escape wheel's leaning forward with a club head)
    tp = nb.node('GeometryNodeMeshCircle', {'Vertices': z, 'Radius': 0.5 * (root + tip)}).outputs[0]
    px, py, _pz = nb.sep(nb.position())
    ang = nb.math('ARCTAN2', py, px)
    if club:
        tooth = nb.node('GeometryNodeMeshCube', {'Size': nb.xyz(tip - root + 0.6 * m, 0.42 * math.pi * m, th)}
                        ).outputs['Mesh']
        rot = nb.xyz(0.0, 0.0, nb.add(ang, 0.38))
    else:
        tooth = nb.node('GeometryNodeMeshCube', {'Size': nb.xyz(tip - root, 0.5 * math.pi * m, th)}).outputs['Mesh']
        rot = nb.xyz(0.0, 0.0, ang)
    teeth = _realize(nb, tp, tooth, rot=nb.node('FunctionNodeEulerToRotation', {'Euler': rot}).outputs[0])
    return _join(nb, *body, teeth)


def build_clockwork():
    """v49: an exposed watch movement counting the song. The escape wheel (16 teeth) turns a tooth on every beat -
    the tick: the beat's count plus its first Tick Ease snapped (from the beat, settling) - and the whole train with
    it, each wheel's angle k x the escape wheel's + phi (cw layout: meshing wheels turned back by their teeth's
    ratio, their teeth between each other's). The lever flicks from one banking to the other on the tick; the
    balance wheel swings through its middle on every beat, out to Balance Swing between (its hairspring coiling and
    uncoiling with it). The beat hand rides the beat pinion (round once a bar), the phrase hand the phrase wheel
    (once every sixteen bars), each over a ring of marks. Jewels at every arbor pulse on the kick; each wheel's
    engraved ring is lit by its band. Parts: 0 brass wheels, 1 steel (pinions, arbors, lever, hands' frames), 2 the
    plate and bridges, 3 jewels, 4 blued steel (screws, hairspring), 5 lume (the hands' tips, the rings, the marks)."""
    t = new_tree('MX Clockwork')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum whose bands light the wheels\' rings (the lows on '
          'the barrel)')
    g.inp('Low Band', 'FLOAT', 1.0, 0.0, 511.0, key='BandLo')
    g.inp('High Band', 'FLOAT', 40.0, 0.0, 511.0, key='BandHi')
    g.inp('Curve', 'FLOAT', 1.6, 0.2, 6.0)
    g.inp('Gain', 'FLOAT', 1.1, 0.0, 20.0)
    g.panel('Movement')
    g.inp('Size', 'FLOAT', 1.0, 0.01, 20.0, description='The movement\'s scale (1: about 3.4 m across)')
    g.inp('Height', 'FLOAT', 1.9, -50.0, 50.0, subtype='DISTANCE')
    g.inp('Plate', 'BOOL', True, description='The main plate behind and the bridges in front')
    g.panel('Ticking')
    g.inp('Tick Ease', 'FLOAT', 0.22, 0.02, 1.0, subtype='FACTOR', key='Ease', description='The share of a beat a '
          'tick takes')
    g.inp('Snap', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', description='1: each tick at full speed from the beat, '
          'settling; 0: easing in and out')
    g.inp('Balance Swing', 'FLOAT', 2.2, 0.0, 6.0, subtype='ANGLE', key='Swing', description='How far the balance '
          'wheel swings out between beats (through its middle on each beat)')
    g.inp('Lever Angle', 'FLOAT', 0.16, 0.0, 1.0, subtype='ANGLE', key='Lever', description='How far the lever '
          'flicks either way')
    g.panel('Light')
    g.inp('Jewel Glow', 'FLOAT', 1.2, 0.0, 50.0, key='JewelGlow')
    g.inp('Ring Glow', 'FLOAT', 1.0, 0.0, 50.0, key='RingGlow', description='Each wheel\'s ring, lit by its band')
    g.inp('Hand Glow', 'FLOAT', 1.5, 0.0, 50.0, key='HandGlow', description='The hands\' lume (x how loud the song is)')
    g.inp('Tick Flash', 'FLOAT', 1.5, 0.0, 50.0, key='TickFlash', description='The escape wheel and the lever flashing '
          'on each tick')
    g.inp('Kick', 'FLOAT', 0.8, 0.0, 20.0, description='The jewels pulsing on the kick')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The movement (Clockwork surface: brass wheels, steel, a dark plate '
          'with stripes, ruby jewels, blued screws, lume)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    kick_now = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    beat = _smooth(nb, C, 'ch_beat')
    ph = nb.math('FRACT', beat)
    tick = _tick(nb, C, g.socket('Ease'), g.socket('Snap'))
    tflash = nb.mul(g.socket('TickFlash'), nb.math('EXPONENT', nb.mul(ph, -7.0)))
    en = nb.clamp(nb.mul(_smooth(nb, C, 'ch_energy'), 1.5), 0.0, 1.0)
    a_esc = nb.mul(tick, -TAU / CW_ESCAPE_TEETH)                      # (clockwise, a tooth a beat)
    lay = _cw_layout()
    th = 0.03
    parts = []
    jewels = []
    lume = []
    nb.next_col()
    for key, z, m, _at, depth, drive, spokes, band in CW_TRAIN:
        L = lay[key]
        cx, cz = L['c']
        wheel = _gear(nb, z, m, th, spokes, club=(key == 'escape'))
        ang = nb.madd(a_esc, L['k'], L['phi'])
        lev = _level(nb, C, src, C.frame, nb.mixf(band, g.socket('BandLo'), g.socket('BandHi')), g)
        is_pinion = spokes == 0
        wheel = _parts(nb, wheel, 1 if is_pinion else 0, u=band, val=0.0, age=0.0,
                       lvl=0.0, hit=tflash if key == 'escape' else 0.0)
        # (stood up: its axis along y, the dial side toward you; turned by its angle - counterclockwise as you see
        # it, as the layout's - about y)
        wheel = _xform(nb, wheel, rot=_euler(nb, HALF_PI, 0.0, 0.0))
        wheel = _xform(nb, wheel, translate=nb.xyz(cx, depth, cz), rot=_euler(nb, 0.0, nb.mul(ang, -1.0), 0.0))
        parts.append(wheel)
        if not is_pinion:
            # (its engraved ring, lit by its band)
            rp = 0.5 * m * z
            rc = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 96, 'Radius': rp - 1.25 * m - 0.07 * rp}
                         ).outputs['Curve']
            rg = _tube(nb, rc, 0.006, res=5)
            rg = _xform(nb, rg, translate=nb.xyz(cx, depth - 0.5 * th - 0.004, cz), rot=_euler(nb, HALF_PI, 0.0, 0.0))
            lume.append(_parts(nb, rg, 5, u=band, val=0.0, age=0.0, lvl=nb.mul(lev, g.socket('RingGlow')), hit=0.0))
        jewels.append((cx, cz, depth))
        nb.next_col()
    # ---- the arbors and jewels: a steel pin through each wheel, a ruby at its front
    arb = []
    seen = set()
    for cx, cz, depth in jewels:
        if (round(cx, 4), round(cz, 4)) in seen:
            continue
        seen.add((round(cx, 4), round(cz, 4)))
        a = nb.node('GeometryNodeMeshCylinder', {'Vertices': 12, 'Radius': 0.018, 'Depth': 0.5}).outputs['Mesh']
        arb.append(_xform(nb, a, translate=nb.xyz(cx, 0.12, cz), rot=_euler(nb, HALF_PI, 0.0, 0.0)))
    arbors = _parts(nb, _join(nb, *arb), 1, u=0.5, val=0.0, age=0.0, lvl=0.0, hit=0.0)
    jp = _points(nb, len(seen))
    jx = nb.index_switch(nb.index(), [c[0] for c in sorted(seen)])
    jz = nb.index_switch(nb.index(), [c[1] for c in sorted(seen)])
    jp = nb.node('GeometryNodeSetPosition', {'Geometry': jp, 'Position': nb.xyz(jx, -0.13, jz)}).outputs[0]
    jl = nb.mul(g.socket('JewelGlow'), nb.madd(kick_now, g.socket('Kick'), 0.35))
    jp = _parts(nb, jp, 3, u=0.5, val=0.0, age=0.0, lvl=jl, hit=nb.mul(kick_now, g.socket('Kick')))
    gem = nb.node('GeometryNodeMeshUVSphere', {'Segments': 16, 'Rings': 8, 'Radius': 1.0}).outputs['Mesh']
    gem = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': gem, 'Shade Smooth': True}).outputs[0]
    jewel_m = _realize(nb, jp, gem, scale=nb.xyz(0.045, 0.02, 0.045))
    nb.next_col()
    # ---- the balance and the lever: up and to the right of the escape wheel
    bc = (0.95, 0.62)
    bal_ang = nb.mul(g.socket('Swing'), nb.math('SINE', nb.mul(beat, math.pi)))     # (through its middle on the beat)
    rim_c = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 96, 'Radius': 0.5}).outputs['Curve']
    bal = [_tube(nb, rim_c, 0.03, res=8)]
    for i in range(3):
        a = TAU * i / 3.0 + HALF_PI
        sp = nb.node('GeometryNodeMeshCube', {'Size': nb.xyz(0.5, 0.035, 0.025)}).outputs['Mesh']
        bal.append(_xform(nb, sp, translate=nb.xyz(0.25 * math.cos(a), 0.25 * math.sin(a), 0.0),
                          rot=_euler(nb, 0.0, 0.0, a)))
    sc_p = nb.node('GeometryNodeMeshCircle', {'Vertices': 18, 'Radius': 0.535}).outputs[0]
    screw = nb.node('GeometryNodeMeshCylinder', {'Vertices': 10, 'Radius': 0.022, 'Depth': 0.05}).outputs['Mesh']
    spx, spy, _spz = nb.sep(nb.position())
    bal.append(_realize(nb, sc_p, screw, rot=nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(
        0.0, HALF_PI, nb.math('ARCTAN2', spy, spx))}).outputs[0]))
    balance = _parts(nb, _join(nb, *bal), 0, u=0.8, val=0.0, age=0.0, lvl=0.0, hit=0.0)
    balance = _xform(nb, balance, rot=_euler(nb, HALF_PI, 0.0, 0.0))
    balance = _xform(nb, balance, translate=nb.xyz(bc[0], -0.05, bc[1]), rot=_euler(nb, 0.0, bal_ang, 0.0))
    # (the hairspring: a flat spiral, its inner end turning with the balance, its outer end held)
    n_hs = 360
    hs = _points(nb, n_hs)
    s_ = nb.div(nb.index(), float(n_hs - 1))
    hr = nb.madd(s_, 0.2, 0.04)
    ha = nb.add(nb.mul(s_, TAU * 9.0), nb.mul(bal_ang, nb.sub(1.0, s_)))
    hs = nb.node('GeometryNodeSetPosition', {'Geometry': hs, 'Position': nb.xyz(
        nb.add(bc[0], nb.mul(hr, nb.math('COSINE', ha))), -0.1, nb.add(bc[1], nb.mul(hr, nb.math('SINE', ha))))}
        ).outputs[0]
    spring = _tube(nb, nb.node('GeometryNodePointsToCurves', {'Points': hs}).outputs[0], 0.004, res=4)
    spring = _parts(nb, spring, 4, u=0.8, val=0.0, age=0.0, lvl=0.0, hit=0.0)
    # (the lever: from its pivot between the escape wheel and the balance, a fork arm to the balance, two pallet arms
    # to the escape wheel's teeth; flicking from banking to banking on each tick)
    pv = (0.52, 0.33)
    lev_ang = nb.mul(g.socket('Lever'), nb.math('COSINE', nb.mul(tick, math.pi)))
    arms = []
    for (ex, ez), w in (((bc[0] - 0.12, bc[1] - 0.12), 0.05), ((0.3, 0.42), 0.04), ((0.35, 0.05), 0.04)):
        dx, dz = ex - pv[0], ez - pv[1]
        ln = math.hypot(dx, dz)
        a = math.atan2(dz, dx)
        bx = nb.node('GeometryNodeMeshCube', {'Size': nb.xyz(ln, 0.03, w)}).outputs['Mesh']
        arms.append(_xform(nb, bx, translate=nb.xyz(0.5 * dx, 0.0, 0.5 * dz), rot=_euler(nb, 0.0, -a, 0.0)))
        pal = nb.node('GeometryNodeMeshCube', {'Size': nb.xyz(0.05, 0.035, 0.05)}).outputs['Mesh']
        arms.append(_xform(nb, pal, translate=nb.xyz(dx, 0.0, dz)))
    lever = _parts(nb, _join(nb, *arms), 1, u=0.7, val=0.0, age=0.0, lvl=0.0, hit=tflash)
    lever = _xform(nb, lever, translate=nb.xyz(pv[0], -0.04, pv[1]), rot=_euler(nb, 0.0, lev_ang, 0.0))
    nb.next_col()
    # ---- the hands: the beat hand on the beat pinion (round once a bar), the phrase hand on the phrase wheel's arbor
    # (once every 16 bars: its wheel turns 1/64 of a turn a beat... here set to read the bar), each over its marks
    bar = _smooth(nb, C, 'ch_bar')
    hands = []
    for key, n_marks, r_h, turns in (('beat', 4, 0.42, nb.div(nb.add(nb.math('FLOOR', nb.mul(nb.math(
            'FRACT', bar), 4.0)), _snap(nb, nb.div(ph, nb.math('MAXIMUM', g.socket('Ease'), 0.01)), g.socket('Snap'))),
            4.0)), ('phrase', 16, 0.62, nb.div(nb.add(nb.math('FLOOR', nb.math('FLOORED_MODULO', bar, 16.0)), _snap(
                nb, nb.div(nb.math('FRACT', bar), 0.06), g.socket('Snap'))), 16.0))):
        cx, cz = lay[key]['c']
        ha_ = nb.sub(HALF_PI, nb.mul(turns, TAU))                    # (from 12 o'clock, clockwise)
        hand = nb.node('GeometryNodeMeshCube', {'Size': nb.xyz(r_h, 0.012, 0.035)}).outputs['Mesh']
        hand = _xform(nb, hand, translate=nb.xyz(0.5 * r_h, 0.0, 0.0))
        tipm = nb.node('GeometryNodeMeshCube', {'Size': nb.xyz(0.14, 0.014, 0.05)}).outputs['Mesh']
        tipm = _xform(nb, tipm, translate=nb.xyz(r_h - 0.07, -0.004, 0.0))
        tail = nb.node('GeometryNodeMeshCylinder', {'Vertices': 20, 'Radius': 0.05, 'Depth': 0.014}).outputs['Mesh']
        tail = _xform(nb, tail, translate=nb.xyz(-0.08, 0.0, 0.0), rot=_euler(nb, HALF_PI, 0.0, 0.0))
        hm = _join(nb, _parts(nb, _join(nb, hand, tail), 1, u=0.6, val=0.0, age=0.0, lvl=0.0, hit=0.0),
                   _parts(nb, tipm, 5, u=0.6, val=0.0, age=0.0, lvl=nb.mul(g.socket('HandGlow'), nb.madd(en, 0.8, 0.3)),
                          hit=0.0))
        hm = _xform(nb, hm, translate=nb.xyz(cx, -0.2, cz), rot=_euler(nb, 0.0, nb.mul(ha_, -1.0), 0.0))
        hands.append(hm)
        mk = _points(nb, n_marks)
        ma = nb.sub(HALF_PI, nb.mul(nb.div(nb.index(), float(n_marks)), TAU))
        mk = nb.node('GeometryNodeSetPosition', {'Geometry': mk, 'Position': nb.xyz(
            nb.add(cx, nb.mul(r_h + 0.08, nb.math('COSINE', ma))), -0.19,
            nb.add(cz, nb.mul(r_h + 0.08, nb.math('SINE', ma))))}).outputs[0]
        lit_m = nb.compare('LESS_THAN', nb.math('ABSOLUTE', nb.sub(nb.index(), nb.math('FLOOR', nb.madd(
            turns, float(n_marks), 0.001)))), 0.5)
        mk = _parts(nb, mk, 5, u=0.6, val=0.0, age=0.0, lvl=nb.mul(g.socket('HandGlow'), nb.madd(lit_m, 1.5, 0.15)),
                    hit=0.0)
        dotm = nb.node('GeometryNodeMeshCylinder', {'Vertices': 12, 'Radius': 0.025 if n_marks == 4 else 0.015,
                                                    'Depth': 0.01}).outputs['Mesh']
        lume.append(_realize(nb, mk, dotm, rot=_euler(nb, HALF_PI, 0.0, 0.0)))
    nb.next_col()
    # ---- the plate behind and the bridges in front, blued screws on them
    plate_parts = []
    pl = nb.node('GeometryNodeMeshCylinder', {'Vertices': 128, 'Radius': 2.05, 'Depth': 0.04}).outputs['Mesh']
    plate_parts.append(_xform(nb, pl, translate=nb.xyz(-0.45, 0.42, -0.2), rot=_euler(nb, HALF_PI, 0.0, 0.0)))
    screws = []
    for a_key, b_key in (('escape', 'phrase'), ('phrase', 'centre'), ('beat', 'escape')):
        (ax, az), (bx_, bz) = lay[a_key]['c'], lay[b_key]['c']
        dx, dz = bx_ - ax, bz - az
        ln = math.hypot(dx, dz)
        br = nb.node('GeometryNodeMeshCube', {'Size': nb.xyz(ln + 0.16, 0.025, 0.12)}).outputs['Mesh']
        plate_parts.append(_xform(nb, br, translate=nb.xyz(0.5 * (ax + bx_), -0.1, 0.5 * (az + bz)),
                                  rot=_euler(nb, 0.0, -math.atan2(dz, dx), 0.0)))
        for f_ in (0.3, 0.7):
            s_c = nb.node('GeometryNodeMeshCylinder', {'Vertices': 14, 'Radius': 0.03, 'Depth': 0.02}).outputs['Mesh']
            screws.append(_xform(nb, s_c, translate=nb.xyz(ax + dx * f_, -0.118, az + dz * f_),
                                 rot=_euler(nb, HALF_PI, 0.0, 0.0)))
    ppx, _ppy, ppz = nb.sep(nb.position())
    plate = _on(nb, g.socket('Plate'), _parts(nb, _join(nb, *plate_parts), 2, u=0.5, val=0.0, age=nb.add(
        ppx, nb.mul(ppz, 0.3)), lvl=0.0, hit=0.0))
    blued = _parts(nb, _join(nb, *screws), 4, u=0.5, val=0.0, age=0.0, lvl=0.0, hit=0.0)
    geo = _join(nb, *parts, arbors, jewel_m, balance, spring, lever, *hands, *lume, plate,
                _on(nb, g.socket('Plate'), blued))
    geo = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': geo, 'Shade Smooth': False}).outputs[0]
    # (centred, scaled, lifted: the movement's middle about (-0.45, -0.2))
    geo = _xform(nb, _xform(nb, geo, translate=nb.xyz(0.45, 0.0, 0.2)), scale=nb.xyz(
        g.socket('Size'), g.socket('Size'), g.socket('Size')))
    geo = _xform(nb, geo, translate=nb.xyz(0.0, 0.0, g.socket('Height')))
    geo = nb.store(nb.store(geo, 'mx_glow', drop), 'mx_kick', kick_now)
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    t['mx_version'] = V49_VERSION
    return t


# ------------------------------------------------------------------------------------ MX PressLine
# (each press: its hit channel, its station along the line, its size, its stroke, its approach and recovery (s), its
# sparks' place in the colours)
PL_PRESSES = (('hats', 'ch_hats', -2.2, 0.55, 0.32, 0.06, 0.07, 2.0 / 3.0),
              ('kick', 'kick', 0.0, 1.0, 0.75, 0.12, 0.22, 0.0),
              ('snare', 'ch_snare', 2.2, 0.75, 0.5, 0.09, 0.15, 1.0 / 3.0))
PL_SLOTS = 3            # (the last strikes each press's sparks are kept for)
PL_SPARKS = 36          # (sparks off a strike)


def _pl_tables(presses):
    """v50, Industrial Detail: every press's pieces as rows of numbers (built for all three at once, so the group stays
    small): a piece's press p, its place (x, y, z0), its size and how both follow the press's height h = top - floor
    (z = floor + z0 + kz h; a box's height sz0 + ks h). Boxes (p, (x, y, z0), (sx, sy, sz0), (kz, ks, ind), hazard);
    cylinders (p, (x, y, z0), (r, depth, kz), axis, ind); bolt heads (p, (x, y, z0), (r, depth, kz), axis); lamps
    (p, (x, y, z0), (r, depth, kz), axis, colour u, lvl, x heat). The floor 0, the belt's top 0.9, the die's 0.96."""
    boxes, cyls, bolts, lamps = [], [], [], []
    for p, P in enumerate(presses):
        x0, sz, w = P['x0'], P['s'], P['w']
        cx_, cw = 0.5 * w + 0.12, w + 0.5
        for sxx in (-1.0, 1.0):
            for sy in (-1.0, 1.0):
                cx, cy = x0 + sxx * cx_, sy * 0.62
                for dx in (-1.0, 1.0):          # (an I-beam: two flanges and the web, floor to crown)
                    boxes.append((p, (cx + dx * 0.068 * sz, cy, 0.0), (0.024 * sz, 0.2 * sz, 0.0), (0.5, 1.0, 1.0), 0))
                boxes.append((p, (cx, cy, 0.0), (0.16 * sz, 0.026 * sz, 0.0), (0.5, 1.0, 1.0), 0))
                boxes.append((p, (cx, cy, 0.015), (0.32 * sz, 0.36 * sz, 0.03), (0.0, 0.0, 3.0), 0))
                for bx_ in (-1.0, 1.0):
                    for by_ in (-1.0, 1.0):
                        bolts.append((p, (cx + bx_ * 0.12 * sz, cy + by_ * 0.14 * sz, 0.042), (0.022 * sz, 0.024,
                                                                                                 0.0), 'Z'))
                # (the guide rails the slide runs on, die to crown, at its corners)
                boxes.append((p, (x0 + sxx * (0.5 * w + 0.03), sy * (0.35 * sz + 0.04), 0.48), (0.03, 0.03, -0.96),
                              (0.5, 1.0, 3.0), 0))
        boxes.append((p, (x0, 0.0, 0.17 * sz), (cw, 1.5, 0.35 * sz), (1.0, 0.0, 1.0), 1))
        for sy in (-1.0, 1.0):
            for j in range(5):
                boxes.append((p, (x0 + (j - 2) * 0.22 * cw, sy * 0.775, 0.17 * sz), (0.035, 0.05, 0.35 * sz),
                              (1.0, 0.0, 1.0), 0))
            for j in range(9):
                bolts.append((p, (x0 + (j / 8.0 * 0.9 - 0.45) * cw, sy * 0.758, 0.035 * sz), (0.02, 0.018, 1.0), 'Y'))
        boxes.append((p, (x0, 0.0, 0.92), (w + 0.3, 1.3, 0.08), (0.0, 0.0, 1.0), 1))
        mx_ = x0 + 0.5 * cw - 0.16
        boxes.append((p, (mx_, -0.25, 0.35 * sz + 0.06), (0.2, 0.16, 0.12), (1.0, 0.0, 3.0), 0))
        for sxx in (-1.0, 1.0):
            px_ = x0 + sxx * (0.5 * w + 0.3)
            boxes.append((p, (px_, -0.82, 1.45), (0.045, 0.045, 1.0), (0.0, 0.0, 1.0), 0))
            for j in range(12):
                lamps.append((p, (px_ - sxx * 0.026, -0.82, 1.02 + j * 0.078), (0.009, 0.03, 0.0), 'X', 1.0, 1.4, 0.0))
        cbx = x0 + cx_ + 0.08 * sz + 0.07
        boxes.append((p, (cbx, -0.62, 1.4), (0.13, 0.36 * sz, 0.5 * sz), (0.0, 0.0, 5.0), 0))
        for j, uu in enumerate((0.0, 1.0, 0.5)):
            lamps.append((p, (cbx, -0.62 - 0.18 * sz - 0.012, 1.52 - 0.1 * j * sz), (0.024, 0.025, 0.0), 'Y', uu, 0.9,
                          0.0))
        cyls.append((p, (x0, 0.0, 0.55 * sz), (0.2 * sz, 0.56 * sz, 1.0), 'Z', 3))
        for dz in (-1.0, 1.0):
            cyls.append((p, (x0, 0.0, 0.55 * sz + dz * 0.28 * sz), (0.27 * sz, 0.05 * sz, 1.0), 'Z', 1))
            for k in range(8):
                a_ = k * math.pi / 4.0 + math.pi / 8.0
                bolts.append((p, (x0 + 0.245 * sz * math.cos(a_), 0.245 * sz * math.sin(a_),
                                  0.55 * sz + dz * 0.31 * sz), (0.018 * sz, 0.02, 1.0), 'Z'))
        for ang in (45.0, 135.0, 225.0, 315.0):
            a_ = math.radians(ang)
            cyls.append((p, (x0 + 0.235 * sz * math.cos(a_), 0.235 * sz * math.sin(a_), 0.55 * sz),
                         (0.014 * sz, 0.62 * sz, 1.0), 'Z', 2))
        cyls.append((p, (mx_, -0.34, 0.35 * sz + 0.17), (0.05, 0.025, 1.0), 'Y', 5))
        sx_l, sy_l = x0 + 0.35 * w, -0.45
        cyls.append((p, (sx_l, sy_l, 0.35 * sz + 0.07), (0.012, 0.14, 1.0), 'Z', 1))
        cyls.append((p, (sx_l, sy_l, 0.35 * sz + 0.34), (0.04, 0.02, 1.0), 'Z', 3))
        for j, (uu, lv_, hk) in enumerate(((0.0, 1.0, 0.0), (0.5, 0.04, 4.0), (1.0, 0.08, 0.0))):
            lamps.append((p, (sx_l, sy_l, 0.35 * sz + 0.17 + 0.06 * j), (0.042, 0.055, 1.0), 'Z', uu, lv_, hk))
    return boxes, cyls, bolts, lamps


AXIS = {'Z': 0.0, 'Y': 1.0, 'X': 2.0}


KIT_COLS = {'Boxes': (lambda r: (float(r[0]), float(r[4]), 0.0), lambda r: r[1], lambda r: r[2], lambda r: r[3]),
            'Cylinders': (lambda r: (float(r[0]), AXIS[r[3]], float(r[4])), lambda r: r[1], lambda r: r[2]),
            'Bolts': (lambda r: (float(r[0]), AXIS[r[3]], 0.0), lambda r: r[1], lambda r: r[2]),
            'Lamps': (lambda r: (float(r[0]), AXIS[r[3]], float(r[4])), lambda r: r[1], lambda r: r[2],
                      lambda r: (float(r[5]), float(r[6]), 0.0))}


def build_press_kit():
    """v50, Industrial Detail: the line's heavy build as a group of its own, 'MX PressLine Kit', made with MX PressLine
    and used in it (built apart, its many pieces do not slow the line's group down as it is made). Inputs: the floor,
    the belt's top, the line's length and each press's top, on, heat, slide, rod, die and the die's glow; out: the
    detail, every piece with mx_part and mx_ind. The presses' pieces come from _pl_tables as four kits - boxes,
    cylinders, bolt heads and lamps - each a cloud with a point a row (its columns an Index Switch each), placed by its
    press's height, taken away with its press, a unit box or cylinder instanced on each; the beds' and the crowns'
    hazard stripes across x + z (mx_val 1, mx_age); a lamp's colour u, its light lvl + heat. Each press's two hoses,
    its slide (painted), rod (chrome) and die (bare steel, mx_hit its glow); the conveyor's rollers, bolts, cable tray
    and cables; the tread-plate floor."""
    t = new_tree('MX PressLine Kit')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.inp('Floor', 'FLOAT', 0.0, -50.0, 50.0)
    g.inp('Belt Top', 'FLOAT', 0.9, -50.0, 50.0, key='Table')
    g.inp('Length', 'FLOAT', 13.2, 0.0, 1000.0, key='Lb')
    for j in range(len(PL_PRESSES)):
        g.inp('Top %d' % (j + 1), 'FLOAT', 3.0, -50.0, 50.0, key='Top%d' % j)
        g.inp('On %d' % (j + 1), 'BOOL', True, key='On%d' % j)
        g.inp('Heat %d' % (j + 1), 'FLOAT', 0.0, 0.0, 10.0, key='Heat%d' % j)
        g.inp('Ram %d' % (j + 1), 'GEOMETRY', key='Ram%d' % j)
        g.inp('Rod %d' % (j + 1), 'GEOMETRY', key='Rod%d' % j)
        g.inp('Die %d' % (j + 1), 'GEOMETRY', key='Die%d' % j)
        g.inp('Die Heat %d' % (j + 1), 'FLOAT', 0.0, 0.0, 100.0, key='Hot%d' % j)
    g.nodes(nb)
    presses = [{'x0': sx_, 's': size, 'w': 0.9 * size, 'top': g.socket('Top%d' % j), 'on': g.socket('On%d' % j),
                'heat': g.socket('Heat%d' % j)} for j, (_k, _ch, sx_, size, *_r) in enumerate(PL_PRESSES)]
    H0, table, Lb = g.socket('Floor'), g.socket('Table'), g.socket('Lb')
    tabs = {}
    for nm, rows in zip(KIT_COLS, _pl_tables(presses)):
        pts = nb.node('GeometryNodePoints', {'Count': len(rows), 'Radius': 0.01}).outputs[0]
        i = nb.index()
        cols = [nb.index_switch(i, [col(r) for r in rows], data_type='VECTOR') for col in KIT_COLS[nm]]
        tabs[nm] = (pts, cols)
        nb.next_col()

    def per_press(pi, key, dt='FLOAT'):
        return nb.index_switch(pi, [P[key] for P in presses], data_type=dt)

    def place(pts, pv, kz, pi):
        x, y, z0 = nb.sep(pv)
        h = nb.sub(per_press(pi, 'top'), H0)
        pts = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Position': nb.xyz(x, y, nb.add(nb.add(H0, z0),
                                                                                                   nb.mul(kz, h)))}
                      ).outputs[0]
        off = nb.node('FunctionNodeBooleanMath', props={'operation': 'NOT'}, inputs={0: per_press(pi, 'on', 'BOOLEAN')}
                      ).outputs[0]
        return nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT'}, inputs={
            'Geometry': pts, 'Selection': off}).outputs[0], h

    def rot(code):
        return nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(
            nb.mul(nb.compare('EQUAL', code, 1.0), HALF_PI), nb.mul(nb.compare('EQUAL', code, 2.0), HALF_PI), 0.0)}
            ).outputs[0]
    unit_box = nb.node('GeometryNodeMeshCube', {'Size': nb.xyz(1.0, 1.0, 1.0)}).outputs['Mesh']
    unit_cyl = nb.node('GeometryNodeMeshCylinder', {'Vertices': 24, 'Radius': 1.0, 'Depth': 1.0}).outputs['Mesh']
    unit_hex = nb.node('GeometryNodeMeshCylinder', {'Vertices': 6, 'Radius': 1.0, 'Depth': 1.0}).outputs['Mesh']
    out = []
    # ---- boxes: (p, hazard, -), (x, y, z0), (sx, sy, sz0), (kz, ks, ind)
    pts, (v0, v1, v2, v3) = tabs['Boxes']
    pi = nb.float_to_int(nb.sep(v0)[0], 'ROUND')
    kz, ks, ind = nb.sep(v3)
    pts = nb.store(_ind(nb, pts, 0, 0, val=nb.sep(v0)[1]), 'mx_ind', ind)
    pts, h = place(pts, v1, kz, pi)
    sx, sy, sz0 = nb.sep(v2)
    geo = _realize(nb, pts, unit_box, scale=nb.xyz(sx, sy, nb.math('MAXIMUM', nb.add(sz0, nb.mul(ks, h)), 0.001)))
    px_, _py, pz_ = nb.sep(nb.position())
    out.append(nb.store(geo, 'mx_age', nb.add(px_, pz_)))
    nb.next_col()
    # ---- cylinders: (p, axis, ind), (x, y, z0), (r, depth, kz)
    pts, (v0, v1, v2) = tabs['Cylinders']
    p0, ax, ind = nb.sep(v0)
    pi = nb.float_to_int(p0, 'ROUND')
    r_, dp, kz = nb.sep(v2)
    pts = nb.store(_ind(nb, pts, 0, 0, val=nb.compare('EQUAL', ind, 5.0)), 'mx_ind', ind)
    pts, h = place(pts, v1, kz, pi)
    out.append(_realize(nb, pts, unit_cyl, rot=rot(ax), scale=nb.xyz(r_, r_, dp)))
    nb.next_col()
    # ---- bolt heads: (p, axis, -), (x, y, z0), (r, depth, kz)
    pts, (v0, v1, v2) = tabs['Bolts']
    p0, ax, _z = nb.sep(v0)
    pi = nb.float_to_int(p0, 'ROUND')
    r_, dp, kz = nb.sep(v2)
    pts, h = place(_ind(nb, pts, 0, 3), v1, kz, pi)
    out.append(_realize(nb, pts, unit_hex, rot=rot(ax), scale=nb.xyz(r_, r_, dp)))
    nb.next_col()
    # ---- lamps: (p, axis, u), (x, y, z0), (r, depth, kz), (lvl, x heat, -)
    pts, (v0, v1, v2, v3) = tabs['Lamps']
    p0, ax, uu = nb.sep(v0)
    pi = nb.float_to_int(p0, 'ROUND')
    r_, dp, kz = nb.sep(v2)
    lv0, hk, _z = nb.sep(v3)
    heat_p = per_press(pi, 'heat')
    pts = _ind(nb, pts, 5, 6, u=uu, lvl=nb.add(lv0, nb.mul(hk, heat_p)), hit=nb.mul(nb.mul(hk, heat_p), 0.25))
    pts, h = place(pts, v1, kz, pi)
    out.append(_realize(nb, pts, unit_cyl, rot=rot(ax), scale=nb.xyz(r_, r_, dp)))
    nb.next_col()
    # ---- each press's two hoses, from its cylinder's side down to the manifold on its crown
    hoses = []
    for P in presses:
        x0, sz, w, top = P['x0'], P['s'], P['w'], P['top']
        for (y0, z0, xe, ye, reach, lift, r) in ((-0.06, 0.42, 0.13, -0.22, 0.32, 0.32, 0.022),
                                                 (-0.12, 0.68, 0.19, -0.28, 0.42, 0.5, 0.02)):
            a = nb.xyz(x0 + 0.2 * sz, y0, nb.add(top, z0 * sz))
            b = nb.xyz(x0 + 0.5 * (w + 0.5) - xe, ye, nb.add(top, 0.35 * sz + 0.12))
            hoses.append(_on(nb, P['on'], _hose(nb, a, nb.vmath('ADD', a, nb.xyz(reach, 0.0, 0.0)),
                                                nb.vmath('ADD', b, nb.xyz(0.0, 0.0, lift * sz + 0.12)), b, r * sz)))
    out.append(_ind(nb, _join(nb, *hoses), 0, 4))
    nb.next_col()
    # ---- each press's slide painted, its rod chrome, its die bare steel glowing from its strikes
    for j, P in enumerate(presses):
        ram_j = _ind(nb, g.socket('Ram%d' % j), 1, 1)
        rod_j = _ind(nb, g.socket('Rod%d' % j), 1, 2)
        die_j = _ind(nb, g.socket('Die%d' % j), 1, 3, hit=g.socket('Hot%d' % j))
        out.append(_on(nb, P['on'], _join(nb, ram_j, rod_j, die_j)))
    nb.next_col()
    # ---- the conveyor's rollers showing at the sides, bolts along its side channels, the cable tray and its cables;
    # the tread-plate floor under the whole line
    n_rl = nb.math('MAXIMUM', nb.math('FLOOR', nb.div(Lb, 0.22)), 2.0)
    rl_line = nb.node('GeometryNodeMeshLine', props={'mode': 'END_POINTS'}, inputs={
        'Count': nb.float_to_int(n_rl, 'ROUND'), 'Start Location': nb.xyz(nb.mul(Lb, -0.48), 0.0, nb.sub(table, 0.07)),
        'Offset': nb.xyz(nb.mul(Lb, 0.48), 0.0, nb.sub(table, 0.07))}).outputs[0]
    c_steel = [_realize(nb, rl_line, _cyl_ax(nb, 0.045, 1.16, nb.xyz(0.0, 0.0, 0.0), axis='Y', verts=16))]
    nbolt = nb.float_to_int(nb.math('FLOOR', nb.div(Lb, 0.3)), 'ROUND')
    for sy in (-1.0, 1.0):
        c_steel.append(_bolt_row(nb, nb.xyz(nb.mul(Lb, -0.47), sy * 0.556, nb.sub(table, 0.07)),
                                 nb.xyz(nb.mul(Lb, 0.47), sy * 0.556, nb.sub(table, 0.07)), nbolt, 0.016, 0.02))
    tz = nb.add(H0, 0.3)
    c_steel.append(_box(nb, nb.xyz(nb.mul(Lb, 0.92), 0.3, 0.012), nb.xyz(0.0, 0.0, tz)))
    for sy in (-1.0, 1.0):
        c_steel.append(_box(nb, nb.xyz(nb.mul(Lb, 0.92), 0.012, 0.07), nb.xyz(0.0, sy * 0.15, nb.add(tz, 0.035))))
    cables = [_tube(nb, nb.node('GeometryNodeCurvePrimitiveLine', {
        'Start': nb.xyz(nb.mul(Lb, -0.46), cy_, nb.add(tz, 0.025)),
        'End': nb.xyz(nb.mul(Lb, 0.46), cy_, nb.add(tz, 0.025))}).outputs['Curve'], 0.018, res=8)
        for cy_ in (-0.08, 0.0, 0.08)]
    out += [_ind(nb, _join(nb, *c_steel), 0, 3), _ind(nb, _join(nb, *cables), 0, 4),
            _ind(nb, _box(nb, nb.xyz(nb.add(Lb, 2.0), 4.2, 0.02), nb.xyz(0.0, 0.0, nb.sub(H0, 0.008))), 0, 7)]
    nb.link(_join(nb, *out), g.out_socket('Geometry'))
    t['mx_version'] = V49_CHANGED['MX PressLine']
    return t


def build_press_line():
    """v49: a stamping line on the beat. The conveyor carries the blanks Pitch apart and steps them one Pitch on every
    beat - the step taken over the first Step Ease of the beat, from the beat (Snap) - so a blank rests under each
    station for a beat. Each press's ram hangs Stroke above its die; before each of its hits it comes down
    accelerating (h = Stroke (dt / approach)^2) to land exactly as the hit sounds, and lifts off over its recovery,
    staying down between hits closer than that. The die and the ram's face glow hot from each strike (mx_hit), a beacon
    on top flashes, and Sparks fly off it - each a ballistic arc from the strike (seeded by its frame), fading over
    Spark Life. The blanks are punched by the hats' press, embossed by the kick's and folded by the snare's as they
    pass (their shape by where they are). Parts: 0 the presses' frames, 1 the rams and dies, 2 the conveyor (mx_age:
    the belt's place, for its stripes), 3 the blanks, 4 the sparks, 5 the beacons."""
    t = new_tree('MX PressLine')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Line')
    g.inp('Pitch', 'FLOAT', 1.1, 0.1, 10.0, subtype='DISTANCE', description='From one blank to the next (a station '
          'every two)')
    g.inp('Blanks', 'INT', 12, 2, 64, description='Blanks on the line (they come in at its left end and leave at its '
          'right)')
    g.inp('Step Ease', 'FLOAT', 0.35, 0.02, 1.0, subtype='FACTOR', key='Ease', description='The share of a beat the '
          'conveyor takes to step')
    g.inp('Snap', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR')
    g.inp('Height', 'FLOAT', 0.0, -50.0, 50.0, subtype='DISTANCE', description='The floor')
    g.panel('Presses')
    g.inp('Stroke', 'FLOAT', 1.0, 0.0, 10.0, description='x each press\'s stroke (the kick\'s 0.75 m)')
    g.inp('Approach', 'FLOAT', 1.0, 0.1, 5.0, description='x each press\'s fall time onto its hit')
    g.inp('Recovery', 'FLOAT', 1.0, 0.1, 5.0, description='x each press\'s lift off after it')
    g.inp('Kick Press', 'BOOL', True, key='KickP')
    g.inp('Snare Press', 'BOOL', True, key='SnareP')
    g.inp('Hats Press', 'BOOL', True, key='HatsP')
    g.panel('Sparks')
    g.inp('Sparks', 'FLOAT', 1.0, 0.0, 4.0, key='SparkN', description='x the sparks a strike throws (more off louder '
          'hits)')
    g.inp('Spark Speed', 'FLOAT', 3.2, 0.1, 30.0, key='SparkV')
    g.inp('Spark Life', 'FLOAT', 0.7, 0.05, 5.0, key='SparkL', description='Seconds a spark lives')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.panel('Light')
    g.inp('Heat Glow', 'FLOAT', 3.0, 0.0, 50.0, key='HeatGlow', description='The die and the ram\'s face glowing hot '
          'from a strike')
    g.inp('Heat Decay', 'FLOAT', 5.0, 0.1, 50.0, key='HeatD')
    g.inp('Spark Glow', 'FLOAT', 6.0, 0.0, 100.0, key='SparkGlow')
    g.inp('Beacon Glow', 'FLOAT', 4.0, 0.0, 50.0, key='BeaconGlow')
    g.inp('Kick', 'FLOAT', 0.5, 0.0, 20.0)
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Detail')
    g.inp('Industrial Detail', 'BOOL', False, key='Ind', description='v50: the line built heavy - I-beam columns on '
          'bolted foot plates, ribbed and bolted crowns, hydraulic cylinders with flanges, tie rods and hoses to a '
          'manifold and gauge, the slides on guide rails, light curtains, stack lights, control boxes, the conveyor\'s '
          'rollers, bolts and cable tray, a tread-plate floor - in grimy painted steel, chrome, bare steel and rubber')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The line (Press Line surface: dark steel presses with hazard stripes, '
          'hot dies, a moving belt, bright steel blanks, sparks, beacons)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    fps = nb.math('MAXIMUM', g.socket('FPS'), 1.0)
    seed = g.socket('Seed')
    kick_now = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    pitch = g.socket('Pitch')
    H0 = g.socket('Height')
    table = nb.add(H0, 0.9)                                         # (the belt's top)
    belt_s = nb.mul(_tick(nb, C, g.socket('Ease'), g.socket('Snap')), pitch)
    nbk = nb.math('MAXIMUM', nb.math('ROUND', g.socket('Blanks')), 2.0)
    Lb = nb.mul(nbk, pitch)
    nb.next_col()
    # ---- the conveyor: the belt, its rollers, its rails
    belt = nb.node('GeometryNodeMeshGrid', {'Size X': Lb, 'Size Y': 1.0, 'Vertices X': 64, 'Vertices Y': 2}
                   ).outputs['Mesh']
    belt = _xform(nb, belt, translate=nb.xyz(0.0, 0.0, table))
    bx, _by, _bz = nb.sep(nb.position())
    belt = _parts(nb, belt, 2, u=0.0, val=0.0, age=nb.sub(bx, belt_s), lvl=0.0, hit=0.0)
    under = _box(nb, nb.xyz(Lb, 1.1, 0.12), nb.xyz(0.0, 0.0, nb.sub(table, 0.07)))
    rails = [_box(nb, nb.xyz(nb.add(Lb, 0.3), 0.06, 0.1), nb.xyz(0.0, sy * 0.58, nb.add(table, 0.02)))
             for sy in (-1.0, 1.0)]
    legs = []
    for lx in (-0.45, -0.15, 0.15, 0.45):
        for sy in (-1.0, 1.0):
            legs.append(_box(nb, nb.xyz(0.08, 0.08, 0.84), nb.xyz(nb.mul(Lb, lx), sy * 0.5, nb.add(H0, 0.42))))
    rollers = []
    for sx in (-0.5, 0.5):
        r_ = nb.node('GeometryNodeMeshCylinder', {'Vertices': 24, 'Radius': 0.09, 'Depth': 1.1}).outputs['Mesh']
        rollers.append(_xform(nb, r_, translate=nb.xyz(nb.mul(Lb, sx), 0.0, nb.sub(table, 0.09)),
                              rot=_euler(nb, HALF_PI, 0.0, 0.0)))
    conveyor = _parts(nb, _join(nb, under, *rails, *legs, *rollers), 0, u=0.0, val=0.0, age=0.0, lvl=0.0, hit=0.0)
    nb.next_col()
    # ---- v50, Industrial Detail: the conveyor's frame painted (its rollers, bolts, tray and the floor: the kit's)
    ind_conv = _ind(nb, _join(nb, under, *rails, *legs, *rollers), 0, 1)
    nb.next_col()
    # ---- the presses
    pieces, rams, sparks, beacons, heats = [], [], [], [], []
    ind_press = []                  # (v50: Industrial Detail - each press's top, on and heat, for the kit)
    for kind, ch, sx_, size, stroke, app, rec, u_s in PL_PRESSES:
        on = g.socket({'hats': 'HatsP', 'kick': 'KickP', 'snare': 'SnareP'}[kind])
        onset = _onset(nb, C, ch)
        win = nb.mul(fps, 2.0)
        last, has_l, nxt, has_n = _last_next(nb, C, onset, nb.mul(win, -1.0), win, 'mxp_f')
        st = nb.mul(stroke, g.socket('Stroke'))
        appf = nb.mul(nb.mul(app, g.socket('Approach')), fps)
        recf = nb.mul(nb.mul(rec, g.socket('Recovery')), fps)
        dn = nb.sub(nxt, C.frame)
        fall = nb.mixf(has_n, 1.0, nb.math('POWER', nb.clamp(nb.div(dn, appf), 0.0, 1.0), 2.0))
        tau = nb.sub(C.frame, last)
        xr = nb.clamp(nb.div(tau, recf), 0.0, 1.0)
        rise = nb.mixf(has_l, 1.0, nb.mul(nb.mul(xr, xr), nb.madd(xr, -2.0, 3.0)))
        h = nb.mul(st, nb.math('MINIMUM', fall, rise))
        heat = nb.mul(has_l, nb.math('EXPONENT', nb.mul(nb.div(tau, fps), nb.mul(g.socket('HeatD'), -1.0))))
        lev = nb.clamp(C.chan_at('ch_kick' if kind == 'kick' else ch, last), 0.35, 1.0)
        x0 = sx_
        w = 0.9 * size
        die_top = nb.add(table, 0.06)
        # (the frame: two columns, the crown, the bed under the belt)
        top = nb.add(die_top, nb.add(st, 0.55 * size + 0.35))
        cols = [_box(nb, nb.xyz(0.16 * size, 0.2 * size, nb.sub(top, H0)), nb.xyz(
            x0 + sxx * (0.5 * w + 0.12), sy * 0.62, nb.mul(nb.add(top, H0), 0.5)))
            for sxx in (-1.0, 1.0) for sy in (-1.0, 1.0)]
        crown = _box(nb, nb.xyz(w + 0.5, 1.5, 0.35 * size), nb.xyz(x0, 0.0, nb.add(top, 0.17 * size)))
        cpx, _cpy, cpz = nb.sep(nb.position())
        crown = _parts(nb, crown, 0, u=u_s, val=1.0, age=nb.add(cpx, cpz), lvl=0.0, hit=0.0)   # (hazard stripes)
        bed = _box(nb, nb.xyz(w + 0.3, 1.3, 0.08), nb.xyz(x0, 0.0, nb.add(table, 0.02)))
        cyl = nb.node('GeometryNodeMeshCylinder', {'Vertices': 24, 'Radius': 0.18 * size, 'Depth': 0.5 * size}
                      ).outputs['Mesh']
        cyl = _xform(nb, cyl, translate=nb.xyz(x0, 0.0, nb.add(top, 0.55 * size)))
        pieces.append(_on(nb, on, _join(nb, _parts(nb, _join(nb, *cols, bed, cyl), 0, u=u_s, val=0.0, age=0.0,
                                                   lvl=0.0, hit=0.0), crown)))
        # (the ram: a block on a rod, its face Stroke above the die at rest)
        face_z = nb.add(die_top, nb.add(h, 0.04))
        ram = _box(nb, nb.xyz(w, 0.7 * size, 0.3 * size), nb.xyz(x0, 0.0, nb.add(face_z, 0.15 * size)))
        rod = nb.node('GeometryNodeMeshCylinder', {'Vertices': 16, 'Radius': 0.07 * size, 'Depth': 1.0}
                      ).outputs['Mesh']
        rod_len = nb.math('MAXIMUM', nb.sub(top, nb.add(face_z, 0.3 * size)), 0.01)
        rod = _xform(nb, rod, translate=nb.xyz(x0, 0.0, nb.add(nb.add(face_z, 0.3 * size), nb.mul(rod_len, 0.5))),
                     scale=nb.xyz(1.0, 1.0, rod_len))
        die = _box(nb, nb.xyz(w * 0.8, 0.6 * size, 0.06), nb.xyz(x0, 0.0, nb.add(table, 0.03)))
        hot = nb.mul(nb.mul(heat, lev), g.socket('HeatGlow'))
        rams.append(_on(nb, on, _join(nb, _parts(nb, _join(nb, ram, rod), 1, u=u_s, val=0.0, age=0.0, lvl=0.0,
                                                 hit=nb.mul(hot, 0.5)),
                                      _parts(nb, die, 1, u=u_s, val=0.0, age=0.0, lvl=0.0, hit=hot))))
        bc_ = nb.node('GeometryNodeMeshUVSphere', {'Segments': 16, 'Rings': 8, 'Radius': 0.07}).outputs['Mesh']
        bc_ = _xform(nb, bc_, translate=nb.xyz(x0 + 0.35 * w, -0.45, nb.add(top, 0.38 * size)))
        beacons.append(_on(nb, on, _parts(nb, bc_, 5, u=u_s, val=0.0, age=0.0, lvl=nb.mul(
            nb.madd(heat, 1.0, 0.08), g.socket('BeaconGlow')), hit=heat)))
        heats.append((x0, heat))
        nb.next_col()
        # ---- v50, Industrial Detail: this press's height, switch, heat, slide, rod, die and its glow, for the kit
        ind_press.append((top, on, heat, ram, rod, die, hot))
        nb.next_col()
        # (the sparks of its last strikes: each a ballistic arc from the die's edge)
        sp_pts = _hits_near(nb, C, onset, nb.mul(nb.mul(g.socket('SparkL'), fps), -1.0), 0.0, name='mxp_s')
        n_sp = nb.math('MAXIMUM', nb.math('ROUND', nb.mul(float(PL_SPARKS), g.socket('SparkN'))), 0.0)
        for ok, v in _slots(nb, sp_pts, _count(nb, sp_pts), PL_SLOTS, ('mxp_s',)):
            fh = v['mxp_s']
            ts = nb.div(nb.sub(C.frame, fh), fps)
            lv_h = nb.clamp(C.chan_at('ch_kick' if kind == 'kick' else ch, fh), 0.35, 1.0)
            sp = _points(nb, n_sp)
            ident = nb.add(nb.mul(nb.float_to_int(fh, 'ROUND'), 97), nb.index())
            k_seed = nb.add(seed, {'hats': 100, 'kick': 200, 'snare': 300}[kind])
            side = nb.sub(nb.mul(nb.compare('GREATER_THAN', _rand(nb, 0.0, 1.0, ident, k_seed), 0.5), 2.0), 1.0)
            spd = nb.mul(nb.mul(g.socket('SparkV'), _rand(nb, 0.35, 1.0, ident, nb.add(k_seed, 1))),
                         nb.madd(lv_h, 0.6, 0.4))
            vx = nb.mul(nb.mul(side, spd), _rand(nb, 0.5, 1.0, ident, nb.add(k_seed, 2)))
            vy = nb.mul(spd, _rand(nb, -0.6, 0.6, ident, nb.add(k_seed, 3)))
            vz = nb.mul(spd, _rand(nb, 0.2, 1.0, ident, nb.add(k_seed, 4)))
            x_s = nb.add(nb.madd(side, 0.42 * w, x0), nb.mul(vx, ts))
            z_s = nb.add(nb.add(die_top, nb.mul(vz, ts)), nb.mul(nb.mul(ts, ts), -4.9))
            y_s = nb.mul(vy, ts)
            alive = nb.mul(nb.mul(ok, on), nb.mul(nb.compare('GREATER_EQUAL', ts, 0.0), nb.compare(
                'LESS_THAN', ts, nb.mul(g.socket('SparkL'), _rand(nb, 0.5, 1.0, ident, nb.add(k_seed, 5))))))
            sp = nb.node('GeometryNodeSetPosition', {'Geometry': sp, 'Position': nb.xyz(x_s, y_s, nb.math(
                'MAXIMUM', z_s, nb.add(H0, 0.01)))}).outputs[0]
            fade = nb.math('EXPONENT', nb.mul(nb.div(ts, nb.math('MAXIMUM', g.socket('SparkL'), 0.01)), -2.5))
            sp = _parts(nb, sp, 4, u=u_s, val=0.0, age=nb.div(ts, nb.math('MAXIMUM', g.socket('SparkL'), 0.01)),
                        lvl=nb.mul(nb.mul(fade, lv_h), g.socket('SparkGlow')), hit=fade)
            vel = nb.xyz(vx, vy, nb.sub(vz, nb.mul(ts, 9.8)))
            sp = nb.store(sp, 'mxp_v', vel, data_type='FLOAT_VECTOR')
            sp = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT'}, inputs={
                'Geometry': sp, 'Selection': nb.compare('LESS_THAN', alive, 0.5)}).outputs[0]
            sparks.append(sp)
    nb.next_col()
    # (each spark a short streak along its flight)
    streak = nb.node('GeometryNodeMeshCube', {'Size': nb.xyz(0.012, 0.012, 1.0)}).outputs['Mesh']
    sp_all = _join(nb, *sparks)
    vv = nb.named('mxp_v', 'FLOAT_VECTOR')
    srot = nb.node('FunctionNodeAlignRotationToVector', props={'axis': 'Z'}, inputs={'Vector': vv}).outputs[0]
    spark_m = _realize(nb, sp_all, streak, rot=srot, scale=nb.xyz(1.0, 1.0, nb.math('MAXIMUM', nb.mul(nb.vmath(
        'LENGTH', vv), 0.02), 0.02)))
    nb.next_col()
    # ---- the blanks: Pitch apart, stepped along; punched past the hats' press, embossed past the kick's, folded past
    # the snare's (a grid each, its shape by where it is)
    bp = _points(nb, nbk)
    xb = nb.sub(nb.math('FLOORED_MODULO', nb.add(nb.mul(nb.index(), pitch), nb.add(belt_s, nb.mul(Lb, 0.5))), Lb),
                nb.mul(Lb, 0.5))
    bp = nb.node('GeometryNodeSetPosition', {'Geometry': bp, 'Position': nb.xyz(xb, 0.0, nb.add(table, 0.012))}
                 ).outputs[0]
    bp = nb.store(bp, 'mxp_x', xb)
    edge_fade = nb.clamp(nb.div(nb.sub(nb.mul(Lb, 0.5), nb.math('ABSOLUTE', xb)), nb.mul(pitch, 0.5)), 0.0, 1.0)
    bp = nb.store(bp, 'mxp_e', edge_fade)
    blank = nb.node('GeometryNodeMeshGrid', {'Size X': 0.62, 'Size Y': 0.62, 'Vertices X': 13, 'Vertices Y': 13}
                    ).outputs['Mesh']
    blanks = _realize(nb, bp, blank, scale=nb.xyz(edge_fade, edge_fade, edge_fade))
    qx, qy, qz = nb.sep(nb.position())
    xb_ = nb.named('mxp_x')
    lx, ly = nb.sub(qx, xb_), qy
    rr = _len_xy(nb, lx, ly)
    st_h = nb.compare('GREATER_THAN', xb_, PL_PRESSES[0][2] + 0.3)
    st_k = nb.compare('GREATER_THAN', xb_, PL_PRESSES[1][2] + 0.3)
    st_s = nb.compare('GREATER_THAN', xb_, PL_PRESSES[2][2] + 0.3)
    emb = nb.mul(st_k, nb.mul(0.07, nb.math('MAXIMUM', nb.sub(1.0, nb.div(nb.mul(rr, rr), 0.045)), 0.0)))
    fold = nb.mul(st_s, nb.mul(0.12, nb.math('POWER', nb.math('MAXIMUM', nb.sub(nb.math('ABSOLUTE', ly), 0.2), 0.0),
                                             1.0)))
    blanks = nb.node('GeometryNodeSetPosition', {'Geometry': blanks, 'Position': nb.xyz(
        qx, nb.mul(ly, nb.sub(1.0, nb.mul(st_s, 0.0))), nb.add(nb.add(qz, emb), nb.mul(fold, 2.2)))}).outputs[0]
    # (the hats' punch: four holes, as darker spots)
    holes = nb.mul(st_h, nb.compare('LESS_THAN', _len_xy(nb, nb.sub(nb.math('ABSOLUTE', lx), 0.17), nb.sub(
        nb.math('ABSOLUTE', ly), 0.17)), 0.05))
    heat_b = None
    for x0, heat in heats:
        hb = nb.mul(heat, nb.compare('LESS_THAN', nb.math('ABSOLUTE', nb.sub(xb_, x0)), 0.3))
        heat_b = hb if heat_b is None else nb.add(heat_b, hb)
    blanks = _parts(nb, blanks, 3, u=0.0, val=holes, age=nb.add(nb.add(st_h, st_k), st_s),
                    lvl=nb.mul(heat_b, nb.mul(g.socket('HeatGlow'), 0.5)), hit=heat_b)
    geo = _join(nb, belt, conveyor, *pieces, *rams, spark_m, blanks, *beacons)
    kit = nb.node('GeometryNodeGroup')
    kit.node_tree = build_press_kit()
    nb.link(H0, kit.inputs['Floor'])
    nb.link(table, kit.inputs['Belt Top'])
    nb.link(Lb, kit.inputs['Length'])
    for j, vals in enumerate(ind_press):
        for nm, v in zip(('Top', 'On', 'Heat', 'Ram', 'Rod', 'Die', 'Die Heat'), vals):
            nb.link(v, kit.inputs['%s %d' % (nm, j + 1)])
    geo_i = _join(nb, belt, ind_conv, kit.outputs['Geometry'], spark_m, blanks)
    geo = nb.switch('GEOMETRY', g.socket('Ind'), geo, geo_i)
    geo = nb.store(nb.store(geo, 'mx_glow', drop), 'mx_kick', kick_now)
    geo = _remove(nb, geo, 'mxp_f', 'mxp_s', 'mxp_v', 'mxp_x', 'mxp_e')
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    t['mx_version'] = V49_CHANGED['MX PressLine']
    return t


# ------------------------------------------------------------------------------------ MX Strandbeest
# Jansen's linkage ("the holy numbers"): the crank O at the origin, the fixed pivot B at (-a, -l); A on the crank, C
# above (j from A, b from B), D (d from B, e from C), E below (k from A, c from B), F (f from D, g from E), the foot G
# (h from F, i from E). Worked out in plain Python: the foot's lowest at -91.83, flat within 0.5 for 131.9 deg of the
# crank - landing at 296.71 deg (x -65.08) and lifting at 68.59 deg (x -14.78), 21.85 a radian along +x between.
SB = dict(a=38.0, b=41.5, c=39.3, d=40.1, e=55.8, f=39.4, g=36.7, h=65.7, i=49.0, j=50.0, k=61.9, l=7.8, m=15.0)
SB_FOOT = -91.83
SB_LAND = math.radians(296.71)      # (a forward leg's crank angle as its foot lands)
SB_LIFT = math.radians(68.59)       # (and as it lifts: a mirrored leg, turned backwards, lands there)
SB_LAND_X = -65.08
SB_LIFT_X = -14.78
SB_SPEED = 21.85                    # (the foot along the ground a radian of the crank)
SB_SCALE = 0.022
SB_DUST = 16                        # (sand grains off a landing foot, x Sand)
SB_PRINTS = 4                       # (each foot's last prints in the sand)


def build_strandbeest():
    """v49: a strandbeest walking on the spot. Pairs of Jansen's legs along a crankshaft - in each pair a leg and its
    mirror image on one crank throw, the legs worked out by intersecting circles (_circ) - the crank turning once
    every Beats a Turn, each pair a Ripple later than the last, so with the defaults a foot lands on every beat and
    half beat: the even pairs on the beat, the odd on the half beat, the mirrored leg of a pair half a turn after the
    other. The sand scrolls back under the feet at their speed on the ground (Ground Scroll), carrying their prints
    away; a landing foot flashes, kicks up a spray of sand and sends a ring out across the floor. Each pair's joints
    glow with their band of the spectrum; the crankshaft with the kick. Parts: 0 the frame (crankshaft, axles, ridge),
    1 the legs' bars, 2 the joints, 3 the feet, 4 the sand (mx_age: the place along the ground, for its ripples), 5
    the sprays, rings and prints."""
    t = new_tree('MX Strandbeest')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum whose bands light the joints (the lows at the '
          'front)')
    g.inp('Low Band', 'FLOAT', 1.0, 0.0, 511.0, key='BandLo')
    g.inp('High Band', 'FLOAT', 40.0, 0.0, 511.0, key='BandHi')
    g.inp('Curve', 'FLOAT', 1.6, 0.2, 6.0)
    g.inp('Gain', 'FLOAT', 1.1, 0.0, 20.0)
    g.panel('Beast')
    g.inp('Size', 'FLOAT', 1.0, 0.01, 20.0, description='1: about 2.8 m tall')
    g.inp('Pairs', 'INT', 6, 1, 16, description='Pairs of legs along the crankshaft')
    g.inp('Spacing', 'FLOAT', 0.55, 0.05, 5.0, subtype='DISTANCE', description='From one pair to the next')
    g.inp('Height', 'FLOAT', 0.0, -50.0, 50.0, subtype='DISTANCE', description='The sand')
    g.panel('Gait')
    g.inp('Beats a Turn', 'FLOAT', 2.0, 0.25, 16.0, key='Turn', description='Beats the crank takes to turn once (each '
          'foot lands once a turn)')
    g.inp('Ripple', 'FLOAT', 0.5, -8.0, 8.0, description='Beats each pair lands after the one in front')
    g.inp('Ground Scroll', 'BOOL', True, key='Scroll', description='The sand moving back under the feet (walking on '
          'the spot)')
    g.panel('Sand')
    g.inp('Sand', 'FLOAT', 1.0, 0.0, 4.0, key='SandN', description='x the grains a landing foot kicks up')
    g.inp('Sand Speed', 'FLOAT', 1.6, 0.0, 20.0, key='SandV')
    g.inp('Sand Life', 'FLOAT', 0.6, 0.05, 5.0, key='SandL', description='Seconds a grain flies')
    g.inp('Prints', 'BOOL', True, description='Footprints carried away by the sand')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.panel('Light')
    g.inp('Joint Glow', 'FLOAT', 1.2, 0.0, 50.0, key='JointGlow', description='Each pair\'s joints, lit by its band')
    g.inp('Foot Flash', 'FLOAT', 3.0, 0.0, 50.0, key='FootFlash')
    g.inp('Ring Glow', 'FLOAT', 0.8, 0.0, 50.0, key='RingGlow', description='The ring a landing sends across the sand')
    g.inp('Print Glow', 'FLOAT', 0.6, 0.0, 50.0, key='PrintGlow')
    g.inp('Kick', 'FLOAT', 1.0, 0.0, 20.0, description='The crankshaft glowing on the kick')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The beast (Strandbeest surface: pale tubes, glowing joints, hot feet, '
          'dark rippled sand)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    fps = nb.math('MAXIMUM', g.socket('FPS'), 1.0)
    kick_now = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    beat = _smooth(nb, C, 'ch_beat')
    bps = nb.mul(_rate(nb, C, C.frame), fps)                        # (beats a second)
    S = nb.mul(SB_SCALE, g.socket('Size'))
    H0 = g.socket('Height')
    T = g.socket('Turn')
    om = nb.div(TAU, T)                                             # (the crank's turn a beat)
    npairs = nb.math('MAXIMUM', nb.math('ROUND', g.socket('Pairs')), 1.0)
    sp = g.socket('Spacing')
    v_g = nb.mul(nb.mul(SB_SPEED, om), S)                           # (the sand's speed, m a beat)
    scroll = nb.mul(nb.mul(v_g, beat), g.socket('Scroll'))
    seed = g.socket('Seed')
    nb.next_col()

    def leg(li):
        """A leg's fields from its index: its pair, mirrored or not, the beats since it last landed, its joints."""
        p = nb.math('FLOOR', nb.div(li, 2.0))
        s = nb.math('FLOORED_MODULO', li, 2.0)
        sgn = nb.sub(1.0, nb.mul(s, 2.0))
        tau = nb.mul(p, g.socket('Ripple'))
        phi = nb.mul(om, nb.sub(beat, tau))
        psi = nb.mixf(s, nb.add(phi, SB_LAND), nb.sub(math.pi + SB_LIFT, phi))
        tl = nb.math('FLOORED_MODULO', nb.sub(nb.sub(beat, tau), nb.mul(s, nb.mul(T, 0.5))), T)
        depth = nb.mul(nb.sub(p, nb.mul(nb.sub(npairs, 1.0), 0.5)), sp)
        A = nb.xyz(nb.mul(SB['m'], nb.math('COSINE', psi)), nb.mul(SB['m'], nb.math('SINE', psi)), 0.0)
        B = nb.xyz(-SB['a'], -SB['l'], 0.0)
        Cj = _circ(nb, A, SB['j'], B, SB['b'], -1.0)
        D = _circ(nb, B, SB['d'], Cj, SB['e'], 1.0)
        E = _circ(nb, A, SB['k'], B, SB['c'], 1.0)
        F = _circ(nb, D, SB['f'], E, SB['g'], -1.0)
        G = _circ(nb, F, SB['h'], E, SB['i'], -1.0)
        return dict(p=p, s=s, sgn=sgn, tl=tl, depth=depth,
                    J={'O': nb.xyz(0.0, 0.0, 0.0), 'A': A, 'B': B, 'C': Cj, 'D': D, 'E': E, 'F': F, 'G': G})

    def world(L, v, dy=0.0):
        """A joint of the leg (its plane's x, y) where it stands: mirrored, scaled, its pair's depth, on the sand."""
        vx, vy, _vz = nb.sep(v)
        return nb.xyz(nb.mul(nb.mul(vx, L['sgn']), S), nb.add(L['depth'], nb.mul(dy, g.socket('Size'))),
                      nb.add(nb.mul(nb.sub(vy, SB_FOOT - 1.2), S), H0))

    nlegs = nb.mul(npairs, 2.0)
    legs_p = _points(nb, nlegs)
    L = leg(nb.index())
    # ---- the bars: the crank and the ten links, each a little in front of or behind the next (as they are built)
    bars = []
    for a_, b_, r_, dy in (('O', 'A', 0.03, 0.0), ('A', 'C', 0.018, -0.02), ('B', 'C', 0.018, 0.02),
                           ('B', 'D', 0.018, 0.04), ('C', 'D', 0.018, 0.04), ('A', 'E', 0.018, -0.04),
                           ('B', 'E', 0.018, 0.0), ('D', 'F', 0.018, 0.02), ('E', 'F', 0.018, -0.02),
                           ('F', 'G', 0.022, 0.0), ('E', 'G', 0.022, 0.0)):
        bars.append(_rod(nb, legs_p, world(L, L['J'][a_], dy), world(L, L['J'][b_], dy),
                         nb.mul(r_, g.socket('Size')), verts=8))
        nb.next_col()
    lev = _level(nb, C, src, C.frame, nb.mixf(nb.div(L['p'], nb.math('MAXIMUM', nb.sub(npairs, 1.0), 1.0)),
                                              g.socket('BandLo'), g.socket('BandHi')), g)
    flash = nb.mul(g.socket('FootFlash'), nb.math('EXPONENT', nb.mul(L['tl'], -5.0)))
    legs_m = _parts(nb, _join(nb, *bars), 1, u=nb.div(L['p'], nb.math('MAXIMUM', nb.sub(npairs, 1.0), 1.0)),
                    val=0.0, age=0.0, lvl=0.0, hit=0.0)
    # ---- the joints: a pin at each, glowing with the pair's band
    pin = nb.node('GeometryNodeMeshCylinder', {'Vertices': 12, 'Radius': 1.0, 'Depth': 1.0}).outputs['Mesh']
    pins = []
    for jn in ('A', 'C', 'D', 'E', 'F'):
        q = nb.node('GeometryNodeSetPosition', {'Geometry': legs_p, 'Position': world(L, L['J'][jn])}).outputs[0]
        pins.append(_realize(nb, q, pin, rot=_euler(nb, HALF_PI, 0.0, 0.0), scale=nb.xyz(
            nb.mul(0.032, g.socket('Size')), nb.mul(0.032, g.socket('Size')), nb.mul(0.11, g.socket('Size')))))
    joints = _parts(nb, _join(nb, *pins), 2, u=nb.div(L['p'], nb.math('MAXIMUM', nb.sub(npairs, 1.0), 1.0)),
                    val=0.0, age=0.0, lvl=nb.mul(nb.madd(lev, 1.0, 0.12), g.socket('JointGlow')), hit=0.0)
    # ---- the feet: a pad at each foot, flashing as it lands
    qf = nb.node('GeometryNodeSetPosition', {'Geometry': legs_p, 'Position': world(L, L['J']['G'])}).outputs[0]
    pad = nb.node('GeometryNodeMeshUVSphere', {'Segments': 16, 'Rings': 8, 'Radius': 1.0}).outputs['Mesh']
    feet = _realize(nb, qf, pad, scale=nb.xyz(nb.mul(0.09, g.socket('Size')), nb.mul(0.06, g.socket('Size')),
                                              nb.mul(0.03, g.socket('Size'))))
    feet = _parts(nb, feet, 3, u=0.5, val=0.0, age=L['tl'], lvl=flash, hit=nb.math('EXPONENT', nb.mul(L['tl'], -5.0)))
    nb.next_col()
    # ---- the frame: the crankshaft, the two pivot axles, a ridge above, braced at the ends and the middle
    half = nb.add(nb.mul(nb.sub(npairs, 1.0), nb.mul(sp, 0.5)), nb.mul(0.25, g.socket('Size')))
    zc = nb.add(nb.mul(-(SB_FOOT - 1.2), S), H0)
    zb = nb.add(nb.mul(-SB['l'] - (SB_FOOT - 1.2), S), H0)
    zr = nb.add(nb.mul(42.0 - (SB_FOOT - 1.2), S), H0)
    fr = []
    for x_, z_, r_ in ((0.0, zc, 0.035), (-SB['a'], zb, 0.03), (SB['a'], zb, 0.03), (0.0, zr, 0.04)):
        cy = nb.node('GeometryNodeMeshCylinder', {'Vertices': 16, 'Radius': nb.mul(r_, g.socket('Size')),
                                                  'Depth': nb.mul(half, 2.0)}).outputs['Mesh']
        fr.append(_xform(nb, cy, translate=nb.xyz(nb.mul(x_, S), 0.0, z_), rot=_euler(nb, HALF_PI, 0.0, 0.0)))
    ends = _points(nb, 3)
    ey = nb.mul(nb.sub(nb.index(), 1.0), half)
    for (x1, z1), (x2, z2) in (((0.0, zr), (-SB['a'], zb)), ((0.0, zr), (SB['a'], zb)),
                               ((-SB['a'], zb), (SB['a'], zb))):
        fr.append(_rod(nb, ends, nb.xyz(nb.mul(x1, S), ey, z1), nb.xyz(nb.mul(x2, S), ey, z2),
                       nb.mul(0.025, g.socket('Size')), verts=8))
    frame = _parts(nb, _join(nb, *fr[1:]), 0, u=0.5, val=0.0, age=0.0, lvl=0.0, hit=0.0)
    shaft = _parts(nb, fr[0], 0, u=0.5, val=0.0, age=0.0, lvl=nb.mul(kick_now, g.socket('Kick')),
                   hit=nb.mul(kick_now, g.socket('Kick')))
    nb.next_col()
    # ---- the sand: a floor scrolling back under the feet
    floor = nb.node('GeometryNodeMeshGrid', {'Size X': 16.0, 'Size Y': 12.0, 'Vertices X': 161, 'Vertices Y': 2}
                    ).outputs['Mesh']
    floor = _xform(nb, floor, translate=nb.xyz(0.0, 0.0, H0))
    fx, _fy, _fz = nb.sep(nb.position())
    floor = _parts(nb, floor, 4, u=0.5, val=0.0, age=nb.sub(fx, scroll), lvl=0.0, hit=0.0)
    # (where a foot lands: the forward legs at x -65.08 of the plane, the mirrored at +14.78 - the same, mirrored)
    def land_x(Lq):
        return nb.mul(nb.mixf(Lq['s'], SB_LAND_X, -SB_LIFT_X), S)
    secs = nb.div(L['tl'], bps)
    # ---- the sprays: grains flying from each landing foot
    n_d = nb.math('MAXIMUM', nb.math('ROUND', nb.mul(float(SB_DUST), g.socket('SandN'))), 1.0)
    dp = _points(nb, nb.mul(nlegs, n_d))
    li = nb.math('FLOOR', nb.div(nb.index(), n_d))
    Ld = leg(li)
    ident = nb.add(nb.index(), nb.mul(nb.float_to_int(nb.math('FLOOR', nb.div(nb.sub(beat, nb.mul(Ld['p'], g.socket(
        'Ripple'))), T)), 'FLOOR'), 7919))
    ts = nb.div(Ld['tl'], bps)
    V = nb.mul(g.socket('SandV'), g.socket('Size'))
    vx = nb.mul(V, _rand(nb, -1.0, 1.0, ident, seed))
    vy = nb.mul(V, _rand(nb, -0.6, 0.6, ident, nb.add(seed, 1)))
    vz = nb.mul(V, _rand(nb, 0.3, 1.2, ident, nb.add(seed, 2)))
    x_d = nb.add(nb.add(land_x(Ld), nb.mul(vx, ts)), nb.mul(nb.mul(v_g, Ld['tl']), g.socket('Scroll')))
    z_d = nb.add(nb.add(H0, nb.mul(vz, ts)), nb.mul(nb.mul(ts, ts), nb.mul(-4.9, g.socket('Size'))))
    life = nb.mul(g.socket('SandL'), _rand(nb, 0.5, 1.0, ident, nb.add(seed, 3)))
    dp = nb.node('GeometryNodeSetPosition', {'Geometry': dp, 'Position': nb.xyz(x_d, nb.add(Ld['depth'], nb.mul(
        vy, ts)), nb.math('MAXIMUM', z_d, nb.add(H0, 0.005)))}).outputs[0]
    alive_d = nb.mul(nb.compare('LESS_THAN', ts, life), nb.compare('GREATER_THAN', g.socket('SandN'), 0.0))
    fade_d = nb.math('EXPONENT', nb.mul(nb.div(ts, nb.math('MAXIMUM', g.socket('SandL'), 0.01)), -2.0))
    dp = _parts(nb, dp, 5, u=0.0, val=0.0, age=nb.div(ts, g.socket('SandL')), lvl=nb.mul(fade_d, g.socket('FootFlash')),
                hit=fade_d)
    dp = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT'}, inputs={
        'Geometry': dp, 'Selection': nb.compare('LESS_THAN', alive_d, 0.5)}).outputs[0]
    grain = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': 1}).outputs['Mesh']
    grains = _realize(nb, dp, grain, scale=nb.xyz(nb.mul(0.014, g.socket('Size')), nb.mul(0.014, g.socket('Size')),
                                                  nb.mul(0.014, g.socket('Size'))))
    nb.next_col()
    # ---- the rings: one out across the sand from each landing, fading
    rp_ = nb.node('GeometryNodeSetPosition', {'Geometry': legs_p, 'Position': nb.xyz(
        nb.add(land_x(L), nb.mul(nb.mul(v_g, L['tl']), g.socket('Scroll'))), L['depth'], nb.add(H0, 0.004))}
        ).outputs[0]
    ring_r = nb.mul(nb.madd(secs, 0.7, 0.06), g.socket('Size'))
    ring_f = nb.math('EXPONENT', nb.mul(secs, -5.0))
    rp_ = _parts(nb, rp_, 5, u=0.5, val=0.0, age=0.0, lvl=nb.mul(ring_f, g.socket('RingGlow')), hit=ring_f)
    ring = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 40, 'Radius': 1.0}).outputs['Curve']
    ring = _tube(nb, ring, 0.012, res=4)
    rings = _realize(nb, rp_, ring, scale=nb.xyz(ring_r, ring_r, nb.mul(0.6, g.socket('Size'))))
    # ---- the prints: each foot's last few, carried back with the sand
    pp = _points(nb, nb.mul(nlegs, float(SB_PRINTS)))
    lp = nb.math('FLOOR', nb.div(nb.index(), float(SB_PRINTS)))
    kk = nb.math('FLOORED_MODULO', nb.index(), float(SB_PRINTS))
    Lp = leg(lp)
    ago = nb.add(Lp['tl'], nb.mul(kk, T))                           # (beats since that print was made)
    xp = nb.add(land_x(Lp), nb.mul(nb.mul(v_g, ago), g.socket('Scroll')))
    pp = nb.node('GeometryNodeSetPosition', {'Geometry': pp, 'Position': nb.xyz(xp, Lp['depth'], nb.add(H0, 0.003))}
                 ).outputs[0]
    p_f = nb.math('EXPONENT', nb.mul(ago, -0.35))
    pp = _parts(nb, pp, 5, u=1.0, val=0.0, age=ago, lvl=nb.mul(p_f, g.socket('PrintGlow')), hit=nb.mul(p_f, 0.3))
    pp = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT'}, inputs={
        'Geometry': pp, 'Selection': nb.math('MAXIMUM', nb.compare('GREATER_THAN', nb.math('ABSOLUTE', xp), 7.5),
                                              nb.sub(1.0, g.socket('Prints')))}).outputs[0]
    pr = nb.node('GeometryNodeMeshCylinder', {'Vertices': 16, 'Radius': 1.0, 'Depth': 1.0}).outputs['Mesh']
    prints = _realize(nb, pp, pr, scale=nb.xyz(nb.mul(0.085, g.socket('Size')), nb.mul(0.055, g.socket('Size')),
                                               0.004))
    geo = _join(nb, frame, shaft, legs_m, joints, feet, floor, grains, rings, prints)
    geo = nb.store(nb.store(geo, 'mx_glow', drop), 'mx_kick', kick_now)
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    t['mx_version'] = V49_VERSION
    return t


# ------------------------------------------------------------------------------------ MX MusicBox
# The comb's lanes, low to high: (its hit channel, its first tooth, its teeth, how a hit picks its tooth - by where in
# the bar it falls, or by the bass note's pitch)
MB_TEETH = 18
MB_LANES = (('kick', 0, 3, 'bar'), ('ch_bass', 3, 5, 'pitch'), ('ch_snare', 8, 3, 'bar'), ('ch_hats', 11, 7, 'two'))
MB_R = 0.45                         # (the drum's radius)
MB_PITCH = 0.1                      # (from tooth to tooth)


def build_music_box():
    """v49: a music box playing the song. The drum turns once every Drum Beats; the song's hits within half a turn of
    now are pins on it, each set so it reaches the comb exactly as its hit sounds (its angle back from the comb its
    beats from now x the drum's turn a beat). Kicks pin the three low teeth, the bass the next five (by its note's
    pitch with notes found, else by where in the bar it falls), snares three in the middle, the hats the seven high
    ones - each drum by where in the bar (the hats: in two beats) it falls, so the patterns repeat with the song's.
    Each tooth finds its last and next pins (Sample Nearest over the hits laid out by tooth and beat): the next one
    lifts its tip over the Lift beats before it, lets go as the hit sounds and the tooth rings (a decaying swing, the
    low teeth slower), glowing and sending a ring of light out from its tip. A governor fan spins with the drum.
    Parts: 0 brass (the drum, its ends, the fan), 1 the comb (mx_hit: a tooth's glow), 2 the base, 3 the pins (lit as
    they play), 4 the rings, 5 the lane marks round the drum."""
    t = new_tree('MX MusicBox')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Box')
    g.inp('Size', 'FLOAT', 1.0, 0.01, 20.0, description='1: a comb about 1.8 m wide')
    g.inp('Height', 'FLOAT', 1.2, -50.0, 50.0, subtype='DISTANCE', description='The drum\'s axle')
    g.inp('Drum Beats', 'FLOAT', 8.0, 1.0, 64.0, key='Rev', description='Beats the drum takes to turn once (the pins '
          'on it: the hits within half a turn of now)')
    g.inp('Base', 'BOOL', True, description='The box\'s base under the comb and the drum')
    g.panel('Comb')
    g.inp('Lift', 'FLOAT', 0.18, 0.02, 1.0, description='Beats a pin takes to lift its tooth before letting go on the '
          'hit')
    g.inp('Lift Height', 'FLOAT', 0.05, 0.0, 0.5, subtype='DISTANCE', key='LiftH')
    g.inp('Ring Time', 'FLOAT', 0.5, 0.05, 5.0, key='Decay', description='Seconds a tooth rings for')
    g.inp('Swing Rate', 'FLOAT', 7.0, 0.5, 30.0, key='Rate', description='Swings a second of a ringing tooth (the low '
          'teeth at half)')
    g.panel('Light')
    g.inp('Tooth Glow', 'FLOAT', 3.0, 0.0, 50.0, key='ToothGlow', description='A tooth as it rings (x its hit)')
    g.inp('Pin Glow', 'FLOAT', 2.0, 0.0, 50.0, key='PinGlow', description='Pins after they play')
    g.inp('Ring Glow', 'FLOAT', 1.5, 0.0, 50.0, key='RingGlow', description='The ring of light from a plucked tip')
    g.inp('Mark Glow', 'FLOAT', 0.06, 0.0, 50.0, key='MarkGlow', description='The lanes round the drum')
    g.inp('Kick', 'FLOAT', 0.1, 0.0, 20.0)
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The box (Music Box surface: a brass drum, a steel comb glowing as it '
          'rings, a dark base, bright pins)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    fps = nb.math('MAXIMUM', g.socket('FPS'), 1.0)
    kick_now = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    beat = _smooth(nb, C, 'ch_beat')
    rate = _rate(nb, C, C.frame)
    bps = nb.mul(rate, fps)
    Z = g.socket('Size')
    R = nb.mul(MB_R, Z)
    zc = g.socket('Height')
    om = nb.div(TAU, g.socket('Rev'))                               # (the drum's turn a beat)
    half_f = nb.div(nb.mul(g.socket('Rev'), 0.5), rate)             # (half a turn, in frames now)
    x0 = -0.5 * (MB_TEETH - 1) * MB_PITCH
    nb.next_col()
    # ---- the hits within half a turn: their song frame, beat, tooth and loudness
    clouds = []
    for ch, first, n, how in MB_LANES:
        onset = _onset(nb, C, ch)
        pts = _hits_near(nb, C, onset, nb.mul(half_f, -1.0), half_f, name='mxm_f')
        fh = nb.named('mxm_f')
        bh = _at_t(nb, C, 'ch_beat', fh)
        if how == 'bar':
            pick = nb.math('FLOOR', nb.mul(nb.math('FRACT', nb.div(nb.add(bh, 0.02), 4.0)), float(n)))
        elif how == 'two':
            pick = nb.math('FLOOR', nb.mul(nb.math('FRACT', nb.div(nb.add(bh, 0.02), 2.0)), float(n)))
        else:
            pitch = C.chan_at('ch_bass_pitch', fh)
            pick = nb.math('FLOOR', nb.mul(nb.math('FRACT', nb.add(nb.div(nb.add(bh, 0.02), 4.0), pitch)), float(n)))
        tooth = nb.add(float(first), nb.clamp(pick, 0.0, float(n - 1)))
        lv = nb.clamp(C.chan_at('ch_kick' if ch == 'kick' else ch, fh), 0.35, 1.0)
        pts = nb.store(nb.store(nb.store(pts, 'mxm_b', bh), 'mxm_k', tooth), 'mxm_l', lv)
        clouds.append(pts)
        nb.next_col()
    hits = _join(nb, *clouds)
    hb = nb.named('mxm_b')
    hk = nb.named('mxm_k')
    # (laid out by tooth and beat: the nearest past hit to (tooth, now) is that tooth's last, the nearest future one
    # its next)
    lay = nb.node('GeometryNodeSetPosition', {'Geometry': hits, 'Position': nb.xyz(nb.mul(hk, 1000.0), hb, 0.0)}
                  ).outputs[0]
    past = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT'}, inputs={
        'Geometry': lay, 'Selection': nb.compare('GREATER_THAN', hb, beat)}).outputs[0]
    fut = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT'}, inputs={
        'Geometry': lay, 'Selection': nb.compare('LESS_EQUAL', hb, beat)}).outputs[0]
    nb.next_col()
    # ---- the teeth
    comb_p = _points(nb, MB_TEETH)
    k = nb.index()
    q = nb.xyz(nb.mul(nb.index(), 1000.0), beat, 0.0)

    def near(cloud):
        i_ = nb.node('GeometryNodeSampleNearest', props={'domain': 'POINT'}, inputs={
            'Geometry': cloud, 'Sample Position': q}).outputs[0]
        kk = nb.sample_index(cloud, nb.named('mxm_k'), i_, clamp=True)
        bb = nb.sample_index(cloud, nb.named('mxm_b'), i_, clamp=True)
        ll = nb.sample_index(cloud, nb.named('mxm_l'), i_, clamp=True)
        n_ = _count(nb, cloud)
        ok = nb.mul(nb.compare('GREATER_THAN', n_, 0.5), nb.compare('LESS_THAN', nb.math('ABSOLUTE', nb.sub(kk, k)),
                                                                     0.5))
        return ok, bb, ll

    ok_l, b_l, l_l = near(past)
    ok_n, b_n, _l_n = near(fut)
    u = nb.div(k, float(MB_TEETH - 1))
    approach = nb.mul(ok_n, nb.clamp(nb.sub(1.0, nb.div(nb.sub(b_n, beat), g.socket('Lift'))), 0.0, 1.0))
    lift = nb.mul(nb.mul(approach, approach), g.socket('LiftH'))
    dt = nb.div(nb.sub(beat, b_l), bps)                             # (seconds since it let go)
    env = nb.mul(ok_l, nb.math('EXPONENT', nb.mul(nb.div(dt, nb.math('MAXIMUM', g.socket('Decay'), 0.01)), -3.0)))
    swing = nb.mul(nb.mul(env, g.socket('LiftH')), nb.math('COSINE', nb.mul(nb.mul(dt, TAU), nb.mul(
        g.socket('Rate'), nb.madd(u, 0.5, 0.5)))))
    bend = nb.add(nb.mul(swing, nb.sub(1.0, approach)), lift)
    glow = nb.mul(nb.mul(env, l_l), g.socket('ToothGlow'))
    L_k = nb.mul(nb.mixf(u, 1.0, 0.52), Z)
    comb_p = nb.node('GeometryNodeSetPosition', {'Geometry': comb_p, 'Position': nb.xyz(
        nb.mul(nb.madd(k, MB_PITCH, x0), Z), nb.mul(nb.sub(nb.mul(R, -1.0), nb.mul(0.03, Z)), 1.0), zc)}).outputs[0]
    comb_p = nb.store(nb.store(nb.store(comb_p, 'mxm_bend', bend), 'mxm_g', glow), 'mxm_e', env)
    tooth = nb.node('GeometryNodeMeshCube', {'Size': nb.xyz(0.07, 1.0, 0.03), 'Vertices X': 2, 'Vertices Y': 9,
                                             'Vertices Z': 2}).outputs['Mesh']
    _tx, ty, _tz = nb.sep(nb.position())
    tooth = nb.store(tooth, 'mxm_s', nb.sub(0.5, ty))               # (0 at the tip, 1 at the root)
    tooth = _xform(nb, tooth, translate=nb.xyz(0.0, -0.5, 0.0))     # (from its tip, at +y, back along -y)
    teeth = _realize(nb, comb_p, tooth, scale=nb.xyz(Z, L_k, Z))
    cx, cy, cz = nb.sep(nb.position())
    s_ = nb.named('mxm_s')
    teeth = nb.node('GeometryNodeSetPosition', {'Geometry': teeth, 'Position': nb.xyz(cx, cy, nb.add(cz, nb.mul(
        nb.named('mxm_bend'), nb.mul(nb.sub(1.0, s_), nb.sub(1.0, s_)))))}).outputs[0]
    teeth = _parts(nb, teeth, 1, u=nb.div(nb.sub(cx, nb.mul(x0, Z)), nb.mul((MB_TEETH - 1) * MB_PITCH, Z)), val=0.0,
                   age=0.0, lvl=nb.mul(nb.named('mxm_g'), nb.sub(1.0, nb.mul(s_, 0.7))), hit=nb.named('mxm_e'))
    # (the comb's back: under each tooth's root to a straight back edge - the slanted solid part of a real comb)
    back_y = nb.sub(nb.mul(R, -1.0), nb.mul(1.32, Z))
    root = nb.node('GeometryNodeMeshCube', {'Size': nb.xyz(MB_PITCH, 1.0, 0.03)}).outputs['Mesh']
    root = _xform(nb, root, translate=nb.xyz(0.0, 0.5, 0.0))
    rp = nb.node('GeometryNodeSetPosition', {'Geometry': _points(nb, MB_TEETH), 'Position': nb.xyz(
        nb.mul(nb.madd(k, MB_PITCH, x0), Z), back_y, zc)}).outputs[0]
    roots = _realize(nb, rp, root, scale=nb.xyz(Z, nb.math('MAXIMUM', nb.sub(nb.sub(
        nb.sub(nb.mul(R, -1.0), nb.mul(0.03, Z)), L_k), back_y), 0.01), Z))
    block = _box(nb, nb.xyz(nb.mul(MB_TEETH * MB_PITCH + 0.1, Z), nb.mul(0.2, Z), nb.mul(0.1, Z)), nb.xyz(
        0.0, nb.sub(back_y, nb.mul(0.08, Z)), nb.sub(zc, nb.mul(0.02, Z))))
    comb = _join(nb, teeth, _parts(nb, _join(nb, roots, block), 1, u=0.5, val=0.0, age=0.0, lvl=0.0, hit=0.0))
    nb.next_col()
    # ---- the drum: brass, its lane marks, its pins
    alpha = nb.mul(om, beat)
    drum = nb.node('GeometryNodeMeshCylinder', {'Vertices': 96, 'Radius': R, 'Depth': nb.mul(
        MB_TEETH * MB_PITCH + 0.12, Z)}).outputs['Mesh']
    drum = _xform(nb, drum, translate=nb.xyz(0.0, 0.0, zc), rot=_euler(nb, 0.0, HALF_PI, 0.0))
    caps = []
    for sx in (-1.0, 1.0):
        cap = nb.node('GeometryNodeMeshCylinder', {'Vertices': 96, 'Radius': nb.mul(R, 1.08), 'Depth': nb.mul(0.04, Z)}
                      ).outputs['Mesh']
        caps.append(_xform(nb, cap, translate=nb.xyz(nb.mul(sx * (0.5 * MB_TEETH * MB_PITCH + 0.08), Z), 0.0, zc),
                           rot=_euler(nb, 0.0, HALF_PI, 0.0)))
        ax = nb.node('GeometryNodeMeshCylinder', {'Vertices': 16, 'Radius': nb.mul(0.04, Z), 'Depth': nb.mul(0.5, Z)}
                     ).outputs['Mesh']
        caps.append(_xform(nb, ax, translate=nb.xyz(nb.mul(sx * (0.5 * MB_TEETH * MB_PITCH + 0.25), Z), 0.0, zc),
                           rot=_euler(nb, 0.0, HALF_PI, 0.0)))
    # (spokes on the ends, turning with the drum: its front coming up)
    for sx in (-1.0, 1.0):
        for i_ in range(6):
            spk = nb.node('GeometryNodeMeshCube', {'Size': nb.xyz(nb.mul(0.012, Z), nb.mul(R, 1.9), nb.mul(0.05, Z))}
                          ).outputs['Mesh']
            caps.append(_xform(nb, spk, translate=nb.xyz(nb.mul(sx * (0.5 * MB_TEETH * MB_PITCH + 0.105), Z), 0.0, zc),
                               rot=_euler(nb, nb.add(nb.mul(alpha, -1.0), i_ * math.pi / 6.0), 0.0, 0.0)))
    brass = _parts(nb, _join(nb, drum, *caps), 0, u=0.5, val=0.0, age=0.0, lvl=0.0,
                   hit=nb.mul(kick_now, g.socket('Kick')))
    # (a ring round the drum at each tooth's lane, its marks turning with it)
    mk = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 96, 'Radius': nb.mul(R, 1.004)}).outputs['Curve']
    mk = _tube(nb, mk, nb.mul(0.003, Z), res=4)
    mk = _xform(nb, mk, rot=_euler(nb, 0.0, HALF_PI, 0.0))
    mp = nb.node('GeometryNodeSetPosition', {'Geometry': _points(nb, MB_TEETH), 'Position': nb.xyz(
        nb.mul(nb.madd(k, MB_PITCH, x0), Z), 0.0, zc)}).outputs[0]
    marks = _parts(nb, _realize(nb, mp, mk), 5, u=0.5, val=0.0, age=0.0, lvl=g.socket('MarkGlow'), hit=0.0)
    # (the pins: each hit at its tooth, its angle back round the drum from the comb by its beats from now)
    hp = hits
    gam = nb.mul(om, nb.sub(beat, hb))                              # (past the comb: up and over)
    px = nb.mul(nb.madd(hk, MB_PITCH, x0), Z)
    hp = nb.node('GeometryNodeSetPosition', {'Geometry': hp, 'Position': nb.xyz(
        px, nb.mul(nb.mul(R, -1.0), nb.math('COSINE', gam)), nb.add(zc, nb.mul(R, nb.math('SINE', gam))))}).outputs[0]
    ago = nb.sub(beat, hb)
    pin_l = nb.mul(nb.mul(nb.compare('GREATER_EQUAL', ago, 0.0), nb.math('EXPONENT', nb.mul(ago, -0.6))),
                   nb.mul(nb.named('mxm_l'), g.socket('PinGlow')))
    hp = _parts(nb, hp, 3, u=nb.div(hk, float(MB_TEETH - 1)), val=0.0, age=ago, lvl=pin_l,
                hit=nb.math('EXPONENT', nb.mul(nb.math('ABSOLUTE', ago), -4.0)))
    pin = nb.node('GeometryNodeMeshCylinder', {'Vertices': 10, 'Radius': 1.0, 'Depth': 1.0}).outputs['Mesh']
    pin = _xform(nb, pin, translate=nb.xyz(0.0, 0.0, 0.5))
    prot = nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(nb.sub(HALF_PI, gam), 0.0, 0.0)}).outputs[0]
    pins = _realize(nb, hp, pin, rot=prot, scale=nb.xyz(nb.mul(0.012, Z), nb.mul(0.012, Z), nb.mul(0.05, Z)))
    nb.next_col()
    # ---- the rings: out from each tooth's tip as it lets go
    rgp = nb.node('GeometryNodeSetPosition', {'Geometry': comb_p, 'Position': nb.xyz(
        nb.mul(nb.madd(k, MB_PITCH, x0), Z), nb.sub(nb.mul(R, -1.0), nb.mul(0.05, Z)), nb.add(zc, nb.mul(0.04, Z)))}
        ).outputs[0]
    rr = nb.mul(nb.madd(dt, 0.2, 0.012), Z)
    rf = nb.mul(ok_l, nb.math('EXPONENT', nb.mul(dt, -6.0)))
    rgp = _parts(nb, rgp, 4, u=u, val=0.0, age=dt, lvl=nb.mul(nb.mul(rf, l_l), g.socket('RingGlow')), hit=rf)
    rgp = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT'}, inputs={
        'Geometry': rgp, 'Selection': nb.compare('LESS_THAN', rf, 0.02)}).outputs[0]
    rc = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 32, 'Radius': 1.0}).outputs['Curve']
    rc = _tube(nb, rc, 0.006, res=4)
    rc = _xform(nb, rc, rot=_euler(nb, HALF_PI, 0.0, 0.0))
    rings = _realize(nb, rgp, rc, scale=nb.xyz(rr, nb.mul(0.4, Z), rr))
    # ---- the governor: a fan on a worm at the right end, spinning with the drum
    fan_a = nb.mul(alpha, 24.0)
    blades = []
    for i_ in range(2):
        bl = nb.node('GeometryNodeMeshCube', {'Size': nb.xyz(nb.mul(0.34, Z), nb.mul(0.012, Z), nb.mul(0.1, Z))}
                     ).outputs['Mesh']
        blades.append(_xform(nb, bl, rot=_euler(nb, 0.0, 0.0, i_ * math.pi)))
    worm = nb.node('GeometryNodeMeshCylinder', {'Vertices': 16, 'Radius': nb.mul(0.025, Z), 'Depth': nb.mul(0.4, Z)}
                   ).outputs['Mesh']
    worm = _xform(nb, worm, translate=nb.xyz(0.0, 0.0, nb.mul(-0.2, Z)))
    fan = _xform(nb, _join(nb, *blades), rot=_euler(nb, 0.0, 0.0, fan_a))
    fan = _xform(nb, _join(nb, fan, worm), translate=nb.xyz(nb.mul(0.5 * MB_TEETH * MB_PITCH + 0.25, Z),
                                                            nb.mul(0.35, Z), nb.add(zc, nb.mul(0.42, Z))))
    fan = _parts(nb, fan, 0, u=0.5, val=0.0, age=0.0, lvl=0.0, hit=0.0)
    # ---- the base
    base = _box(nb, nb.xyz(nb.mul(MB_TEETH * MB_PITCH + 1.0, Z), nb.mul(2.6, Z), nb.mul(0.12, Z)), nb.xyz(
        0.0, nb.mul(-0.55, Z), nb.sub(zc, nb.mul(R, 1.25))))
    posts = []
    for sx in (-1.0, 1.0):
        posts.append(_box(nb, nb.xyz(nb.mul(0.08, Z), nb.mul(0.16, Z), nb.mul(R, 1.25)), nb.xyz(
            nb.mul(sx * (0.5 * MB_TEETH * MB_PITCH + 0.25), Z), 0.0, nb.sub(zc, nb.mul(R, 0.625)))))
    posts.append(_box(nb, nb.xyz(nb.mul(MB_TEETH * MB_PITCH + 0.1, Z), nb.mul(0.22, Z), nb.mul(R, 1.2)), nb.xyz(
        0.0, nb.sub(back_y, nb.mul(0.08, Z)), nb.sub(zc, nb.mul(R, 0.65)))))
    base = _on(nb, g.socket('Base'), _parts(nb, _join(nb, base, *posts), 2, u=0.5, val=0.0, age=0.0, lvl=0.0, hit=0.0))
    geo = _join(nb, comb, brass, marks, pins, rings, fan, base)
    geo = nb.store(nb.store(geo, 'mx_glow', drop), 'mx_kick', kick_now)
    geo = _remove(nb, geo, 'mxm_f', 'mxm_b', 'mxm_k', 'mxm_l', 'mxm_bend', 'mxm_g', 'mxm_e', 'mxm_s', 'mxq_on')
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    t['mx_version'] = V49_VERSION
    return t


# ------------------------------------------------------------------------------------ MX WaveMachine
WM_SLOTS = (('kick', 8, 0.0), ('ch_snare', 6, 1.0))      # (each end's hits: its channel, the last n kept, its end)
WM_HATS = 4


def build_wave_machine():
    """v49: a wave machine (a Shive machine): Rods across a torsion wire, each turned about the wire by the waves on it.
    Every kick twists a pulse in from the left end and every snare from the right, each crossing the machine in a
    Crossing of beats and coming back off the far end (turned over with Reflect -1, as off a held end), fading by
    Fade a beat - each pulse a Gaussian of Pulse Width along the wire at its place (its images in the ends: the pulse
    and its reflections). The hats each set off a little ripple both ways from a spot of their own; the bass swings the
    wire in a standing wave of Bass Mode loops, through its middle on every beat and out on the off beat. Each rod's
    tips glow by how far it is thrown; the drivers at the ends flash on their hits. Parts: 0 the frame, 1 the rods, 2
    the tips (mx_val: how far thrown), 3 the wire, 4 the drivers."""
    t = new_tree('MX WaveMachine')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Machine')
    g.inp('Rods', 'INT', 72, 4, 400)
    g.inp('Length', 'FLOAT', 7.0, 0.1, 100.0, subtype='DISTANCE', description='Along the wire')
    g.inp('Rod Length', 'FLOAT', 0.9, 0.01, 20.0, subtype='DISTANCE', key='RodL')
    g.inp('Height', 'FLOAT', 1.4, -50.0, 50.0, subtype='DISTANCE', description='The wire')
    g.inp('Frame', 'BOOL', True, description='The stands and the rail')
    g.panel('Waves')
    g.inp('Crossing', 'FLOAT', 4.0, 0.25, 32.0, description='Beats a pulse takes to cross the machine')
    g.inp('Pulse Width', 'FLOAT', 0.09, 0.01, 1.0, subtype='FACTOR', key='Width', description='Of the machine\'s '
          'length')
    g.inp('Pulse', 'FLOAT', 1.0, 0.0, 3.0, subtype='ANGLE', description='How far a loud hit throws the rods')
    g.inp('Fade', 'FLOAT', 0.28, 0.0, 4.0, description='The pulses fading (x e^-Fade a beat)')
    g.inp('Reflect', 'FLOAT', -1.0, -1.0, 1.0, description='-1: a pulse comes back off an end turned over (a held '
          'end); 1: the same way up (a free end)')
    g.inp('Hats', 'FLOAT', 0.3, 0.0, 3.0, subtype='ANGLE', description='The hats\' ripples')
    g.inp('Bass', 'FLOAT', 0.35, 0.0, 3.0, subtype='ANGLE', description='The bass\'s standing wave (x its level)')
    g.inp('Bass Mode', 'INT', 3, 1, 12, key='Mode', description='Its loops along the machine')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.panel('Light')
    g.inp('Tip Glow', 'FLOAT', 2.5, 0.0, 50.0, key='TipGlow', description='A rod\'s tips, by how far it is thrown')
    g.inp('Rest Glow', 'FLOAT', 0.08, 0.0, 10.0, key='RestGlow', description='The tips at rest')
    g.inp('Driver Flash', 'FLOAT', 3.0, 0.0, 50.0, key='DriveFlash')
    g.inp('Kick', 'FLOAT', 0.3, 0.0, 20.0, description='The wire glowing on the kick')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The machine (Wave Machine surface: dark rods, glowing tips, a bright '
          'wire)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    kick_now = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    beat = _smooth(nb, C, 'ch_beat')
    rate = _rate(nb, C, C.frame)
    Lw = g.socket('Length')
    H = g.socket('Height')
    nr = nb.math('MAXIMUM', nb.math('ROUND', g.socket('Rods')), 2.0)
    cross = nb.math('MAXIMUM', g.socket('Crossing'), 0.05)
    w = nb.math('MAXIMUM', g.socket('Width'), 0.005)
    refl = g.socket('Reflect')
    nb.next_col()

    def gauss(d, width):
        return nb.math('EXPONENT', nb.mul(nb.div(nb.mul(d, d), nb.mul(width, width)), -1.0))

    def angle(xi):
        """The rods' turn at xi (0 the left end, 1 the right) - a field of the rods, or of their tips."""
        th = None
        drv = []
        for ch, n_s, end in WM_SLOTS:
            onset = _onset(nb, C, ch)
            win = nb.div(nb.mul(cross, 3.0), rate)                    # (three crossings back, in frames)
            pts = _hits_near(nb, C, onset, nb.mul(win, -1.0), 0.0, name='mxw_f')
            fl = None
            for ok, v in _slots(nb, pts, _count(nb, pts), n_s, ('mxw_f',)):
                fh = v['mxw_f']
                bh = _at_t(nb, C, 'ch_beat', fh)
                db = nb.math('MAXIMUM', nb.sub(beat, bh), 0.0)
                sc = nb.div(db, cross)
                lv = nb.clamp(C.chan_at('ch_kick' if ch == 'kick' else ch, fh), 0.35, 1.0)
                amp = nb.mul(nb.mul(ok, nb.mul(lv, g.socket('Pulse'))), nb.math('EXPONENT', nb.mul(
                    db, nb.mul(g.socket('Fade'), -1.0))))
                x_ = nb.sub(1.0, xi) if end else xi
                # (the pulse and its images in the ends: going out, back off the far end, back off the near one)
                term = nb.add(nb.add(gauss(nb.sub(x_, sc), w), nb.mul(refl, gauss(nb.sub(x_, nb.sub(2.0, sc)), w))),
                              nb.mul(nb.mul(refl, refl), gauss(nb.sub(x_, nb.sub(sc, 2.0)), w)))
                term = nb.mul(amp, term)
                th = term if th is None else nb.add(th, term)
                f1 = nb.mul(ok, nb.math('EXPONENT', nb.mul(db, -4.0)))
                fl = f1 if fl is None else nb.math('MAXIMUM', fl, f1)
            drv.append(fl)
            nb.next_col()
        # (the hats: a little ripple out both ways from a spot of each's own)
        onset = _onset(nb, C, 'ch_hats')
        pts = _hits_near(nb, C, onset, nb.mul(nb.div(2.0, rate), -1.0), 0.0, name='mxw_h')
        for ok, v in _slots(nb, pts, _count(nb, pts), WM_HATS, ('mxw_h',)):
            fh = v['mxw_h']
            db = nb.math('MAXIMUM', nb.sub(beat, _at_t(nb, C, 'ch_beat', fh)), 0.0)
            at_ = _rand(nb, 0.1, 0.9, nb.float_to_int(fh, 'ROUND'), g.socket('Seed'))
            sp = nb.mul(nb.div(db, cross), 3.0)
            a_h = nb.mul(nb.mul(ok, g.socket('Hats')), nb.math('EXPONENT', nb.mul(db, -2.5)))
            term = nb.mul(a_h, nb.add(gauss(nb.sub(nb.sub(xi, at_), sp), nb.mul(w, 0.45)),
                                      gauss(nb.add(nb.sub(xi, at_), sp), nb.mul(w, 0.45))))
            th = nb.add(th, term)
        nb.next_col()
        # (the bass: a standing wave through its middle on the beat)
        bass = nb.clamp(_smooth(nb, C, 'ch_bass'), 0.0, 1.0)
        th = nb.add(th, nb.mul(nb.mul(nb.mul(bass, g.socket('Bass')), nb.math('SINE', nb.mul(
            xi, nb.mul(g.socket('Mode'), math.pi)))), nb.math('SINE', nb.mul(beat, math.pi))))
        return th, drv

    rods_p = _points(nb, nr)
    xi = nb.div(nb.index(), nb.sub(nr, 1.0))
    th, drv = angle(xi)
    xr = nb.mul(nb.sub(xi, 0.5), Lw)
    rods_p = nb.node('GeometryNodeSetPosition', {'Geometry': rods_p, 'Position': nb.xyz(xr, 0.0, H)}).outputs[0]
    rods_p = nb.store(rods_p, 'mxw_t', th)
    nb.next_col()
    tw = nb.named('mxw_t')
    rod = nb.node('GeometryNodeMeshCube', {'Size': nb.xyz(0.022, 1.0, 0.012)}).outputs['Mesh']
    rods = _realize(nb, rods_p, rod, rot=nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(tw, 0.0, 0.0)}
                                                  ).outputs[0], scale=nb.xyz(1.0, g.socket('RodL'), 1.0))
    rods = _parts(nb, rods, 1, u=nb.div(nb.add(nb.sep(nb.position())[0], nb.mul(Lw, 0.5)), Lw), val=0.0, age=0.0,
                  lvl=0.0, hit=0.0)
    # (the tips: two to a rod, out at its ends)
    tp = _points(nb, nb.mul(nr, 2.0))
    ri = nb.math('FLOOR', nb.div(nb.index(), 2.0))
    side = nb.sub(nb.mul(nb.math('FLOORED_MODULO', nb.index(), 2.0), 2.0), 1.0)
    th_t = nb.sample_index(rods_p, nb.named('mxw_t'), nb.float_to_int(ri, 'ROUND'))
    rl = nb.mul(nb.mul(g.socket('RodL'), 0.5), side)
    tp = nb.node('GeometryNodeSetPosition', {'Geometry': tp, 'Position': nb.xyz(
        nb.mul(nb.sub(nb.div(ri, nb.sub(nr, 1.0)), 0.5), Lw), nb.mul(rl, nb.math('COSINE', th_t)),
        nb.add(H, nb.mul(rl, nb.math('SINE', th_t))))}).outputs[0]
    thrown = nb.clamp(nb.div(nb.math('ABSOLUTE', th_t), 1.2), 0.0, 1.0)
    tp = _parts(nb, tp, 2, u=nb.div(ri, nb.sub(nr, 1.0)), val=thrown, age=0.0, lvl=nb.add(
        nb.mul(thrown, g.socket('TipGlow')), g.socket('RestGlow')), hit=thrown)
    tip = nb.node('GeometryNodeMeshUVSphere', {'Segments': 12, 'Rings': 6, 'Radius': 0.03}).outputs['Mesh']
    tips = _realize(nb, tp, tip)
    nb.next_col()
    # ---- the wire, the drivers at its ends, the frame
    wire = nb.node('GeometryNodeMeshCylinder', {'Vertices': 12, 'Radius': 0.008, 'Depth': Lw}).outputs['Mesh']
    wire = _xform(nb, wire, translate=nb.xyz(0.0, 0.0, H), rot=_euler(nb, 0.0, HALF_PI, 0.0))
    wire = _parts(nb, wire, 3, u=0.5, val=0.0, age=0.0, lvl=nb.mul(nb.madd(kick_now, g.socket('Kick'), 0.1), 1.0),
                  hit=nb.mul(kick_now, g.socket('Kick')))
    drivers = []
    for sx, fl, th_e in ((-0.5, drv[0], 0.0), (0.5, drv[1], 1.0)):
        dk = nb.node('GeometryNodeMeshCylinder', {'Vertices': 32, 'Radius': 0.16, 'Depth': 0.05}).outputs['Mesh']
        hub = _xform(nb, dk, translate=nb.xyz(nb.add(nb.mul(Lw, sx), sx * 0.12), 0.0, H),
                     rot=_euler(nb, 0.0, HALF_PI, 0.0))
        drivers.append(_parts(nb, hub, 4, u=th_e, val=0.0, age=0.0, lvl=nb.mul(fl, g.socket('DriveFlash')), hit=fl))
    frame = []
    for sx in (-0.5, 0.5):
        frame.append(_box(nb, nb.xyz(0.06, 0.06, nb.add(H, 0.1)), nb.xyz(nb.add(nb.mul(Lw, sx), sx * 0.3), 0.0,
                                                                          nb.mul(nb.add(H, 0.1), 0.5))))
        frame.append(_box(nb, nb.xyz(0.5, 0.5, 0.05), nb.xyz(nb.add(nb.mul(Lw, sx), sx * 0.3), 0.0, 0.025)))
        frame.append(_box(nb, nb.xyz(0.3, 0.05, 0.05), nb.xyz(nb.add(nb.mul(Lw, sx), sx * 0.15), 0.0, H)))
    frame = _on(nb, g.socket('Frame'), _parts(nb, _join(nb, *frame), 0, u=0.5, val=0.0, age=0.0, lvl=0.0, hit=0.0))
    geo = _join(nb, rods, tips, wire, *drivers, frame)
    geo = nb.store(nb.store(geo, 'mx_glow', drop), 'mx_kick', kick_now)
    geo = _remove(nb, geo, 'mxw_t')
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    t['mx_version'] = V49_VERSION
    return t


BUILDERS = {'MX Clockwork': build_clockwork, 'MX PressLine': build_press_line, 'MX Strandbeest': build_strandbeest,
            'MX MusicBox': build_music_box, 'MX WaveMachine': build_wave_machine}
for _n, _b in BUILDERS.items():
    _b.version = V49_CHANGED.get(_n, V49_VERSION)
