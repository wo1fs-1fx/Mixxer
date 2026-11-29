"""v28: Ducky 3D's techniques as geometry-node visualizers, each the whole preset on its own - part a. Each reads the
baked audio like groups.py's (MX_DATA_*: plays, scrubs and renders exactly, nothing running at render time), wires the
music into the technique's own motion and stores mx_val / mx_age / mx_u / mx_kick / mx_glow, so it wears any Surface.

  MX SpikyBall      Ducky 3D's kick urchin: hair-thin spikes radiating from one centre, dark toward it, each tipped
                    with a glowing dot; every kick shoots a new random few out (their tips flaring) and they fall
                    back, the snare a smaller few; the rest ripple with their band (lows round the equator, highs at
                    the poles); the drop pumps more of them further; a slow spin, a step on each bar
  MX RingCascade    Ducky 3D's nested gold rings: ring n is given one transform n times (a scale, a turn about X and
                    his static tilts), so the outer rings swing furthest; the turn steps on every beat (eased) and
                    each kick nudges it; a line inside each band glows with its band group (lows inside, highs out)
  MX NetworkSphere  Ducky 3D's concert hero: an irregular web of thin wires and node spheres over a bumpy sphere,
                    round a big core whose rim is a ring of light; the core flares on the kick, the nodes twinkle on
                    the hats (each lit by its band), the web breathes with the bass and re-forms on each bar
"""
import math

from .groups import REACT_CHANNELS, SPEC_SOURCES, Ctx, _join, _menu_default, data_inputs
from .groups_art import _store_all
from .groups_v26 import _inst, _stepped, _tubes
from .groups_v27b import _count, _imul, _level, _smooth, _wn
from .nodes import NB, Iface, new_tree

V28A_VERSION = 1
TAU = 2 * math.pi


# ------------------------------------------------------------------------------------ shared: song clocks, hits
def _prev(nb, C, field):
    """A field of the channels' mesh (a point a frame) read one frame earlier (the first frame reads itself)."""
    return nb.sample_index(C.chan, field, nb.float_to_int(nb.sub(nb.index(), 1.0)))


def _running(nb, C, rate):
    """The running sum of `rate` (a field read on the channels' mesh) over the song's frames up to and including this
    one, the next frame's share between frames: a clock that moves on the frame its rate rises, never backward while
    the rate stays positive, and the same however you got to the frame."""
    acc = nb.node('GeometryNodeAccumulateField', props={'data_type': 'FLOAT', 'domain': 'POINT'},
                  inputs={'Value': rate})
    f = C.clamp_frame(C.frame)
    f0 = nb.math('FLOOR', f)
    nxt = nb.sample_index(C.chan, rate, nb.float_to_int(nb.add(f0, 1.0)))
    return nb.madd(nb.sub(f, f0), nxt, nb.sample_index(C.chan, nb.out(acc, 'Leading'), nb.float_to_int(f0)))


def _beat_steps(nb, C, size, k):
    """The beats as eased steps (a surge on each beat, then a hold), each `size` big (a field read on the channels'
    mesh on the step's frames, so the drop can make the steps bigger without the total jumping), added up."""
    rate = nb.sub(_stepped(nb, nb.named('ch_beat'), k), _stepped(nb, _prev(nb, C, nb.named('ch_beat')), k))
    return _running(nb, C, nb.mul(rate, size))


def _hits(nb, C, name_socket, rise=0.12):
    """How many hits of a channel have landed up to this frame, each counted on its own frame (the channel's jump)."""
    jump = nb.sub(nb.named_s(name_socket), _prev(nb, C, nb.named_s(name_socket)))
    return _count(nb, C, nb.compare('GREATER_THAN', jump, rise))


def _hold(nb, C, name_socket, frames=3, keep=0.55):
    """A channel letting go over a few frames: the largest of its last values, each frame back weaker (a hit still
    lands on its own frame)."""
    v = C.chan_at_s(name_socket, C.frame)
    for j in range(1, frames + 1):
        v = nb.math('MAXIMUM', v, nb.mul(C.chan_at_s(name_socket, nb.sub(C.frame, float(j))), keep ** j))
    return v


def _smooth_s(nb, C, name_socket):
    """A channel (named by a menu) between frames, as _smooth."""
    f0 = nb.math('FLOOR', C.frame)
    return nb.mixf(nb.sub(C.frame, f0), C.chan_at_s(name_socket, f0), C.chan_at_s(name_socket, nb.add(f0, 1.0)))


def _lat_band(nb, g, z):
    """A direction's height on the unit sphere -> a band: the lows round the equator, the highs at the poles (an even
    share of the sphere each)."""
    return nb.mul(nb.math('ABSOLUTE', z), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.85))


def _drop_attrs(nb, geo, names):
    for a in names:
        geo = nb.node('GeometryNodeRemoveAttribute', {'Geometry': geo, 'Name': a}).outputs[0]
    return geo


# ------------------------------------------------------------------------------------ MX SpikyBall (Ducky 3D)
def build_spiky_ball():
    t = new_tree('MX SpikyBall')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum: each spike ripples with its band, the lows round '
          'the equator, the highs at the poles')
    g.inp('React To', 'MENU', key='React', description='The hits that shoot a random few spikes out (Ducky 3D: the '
          'kick)')
    g.inp('Answer To', 'MENU', key='Answer', description='The hits that shoot a second, smaller few out')
    g.panel('Ball')
    g.inp('Detail', 'INT', 3, 1, 6, description='How many spikes: the subdivisions of the ball they grow from (Ducky '
          '3D: 3, 162 spikes; 4 makes 642 - lower the shares with it - 5 makes 2562)')
    g.inp('Length', 'FLOAT', 1.5, 0.0, 50.0, subtype='DISTANCE', description='How far a spike reaches at rest (Ducky '
          '3D: 2)')
    g.inp('Thickness', 'FLOAT', 0.003, 0.0, 0.2, subtype='DISTANCE', description='The spikes, thinning toward the '
          'tip')
    g.inp('Dot Size', 'FLOAT', 0.022, 0.0, 1.0, subtype='DISTANCE', key='Dot', description='The glowing dot on each '
          'tip')
    g.inp('Dark Core', 'FLOAT', 0.35, 0.0, 0.95, subtype='FACTOR', key='Dark', description='How much of each spike '
          'stays dark toward the centre (Ducky 3D: his flipped gradient)')
    g.inp('Curve', 'FLOAT', 2.0, 0.25, 6.0, description='Shapes the levels: higher = only peaks ripple')
    g.panel('Pump')
    g.inp('Share', 'FLOAT', 0.12, 0.0, 1.0, subtype='FACTOR', description='The share of spikes each hit shoots out, a '
          'new few every hit (Ducky 3D: 12 %)')
    g.inp('Reach', 'FLOAT', 2.6, 1.0, 10.0, description='How far a hit shoots them, times their rest length (Ducky '
          '3D: 2.6)')
    g.inp('Drop Share', 'FLOAT', 0.2, 0.0, 1.0, subtype='FACTOR', key='DropShare', description='The share while the '
          'drop plays')
    g.inp('Drop Reach', 'FLOAT', 3.2, 1.0, 10.0, key='DropReach', description='How far while the drop plays')
    g.inp('Answer Share', 'FLOAT', 0.05, 0.0, 1.0, subtype='FACTOR', key='AnsShare', description='The share each '
          'Answer To hit shoots out')
    g.inp('Answer Reach', 'FLOAT', 1.8, 1.0, 10.0, key='AnsReach', description='How far an Answer To hit shoots them')
    g.inp('Tip Flare', 'FLOAT', 5.0, 1.0, 20.0, key='Flare', description='How bright a shooting tip gets (Ducky 3D: 1 '
          'to 5 times)')
    g.inp('Tip Glow', 'FLOAT', 0.15, 0.0, 4.0, key='TipGlow', description='How bright the dots are at rest, beside '
          'the lines')
    g.panel('Ripple')
    g.inp('Band Ripple', 'FLOAT', 0.15, 0.0, 2.0, key='Ripple', description='How far a loud band pushes its spikes '
          'out, times their rest length')
    g.inp('Bass Swell', 'FLOAT', 0.25, 0.0, 4.0, key='Swell', description="How far the bass swells the spikes round "
          "the equator, times their rest length: the wobble bulges the ball's middle")
    g.panel('Motion')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.03, -2.0, 2.0, key='Spin', description="The slow turn that isn't the "
          'music')
    g.inp('Bar Turn', 'FLOAT', 0.03, -1.0, 1.0, key='BarTurn', description='Turns it steps on each bar, eased onto '
          'the downbeat')
    g.inp('Tilt', 'FLOAT', 0.35, -3.2, 3.2, subtype='ANGLE', description='The ball tipped toward you before it spins '
          '(Ducky 3D: 0.35)')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.panel('Look')
    g.inp('Tube Sides', 'INT', 5, 3, 16, key='Sides')
    g.inp('Material', 'MATERIAL', description='The spikes (dark toward the centre, his colour out to the tip: the '
          'accent) and their dots (mx_val 1: the hot colour)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    answer = nb.menu_switch(g.socket('Answer'), REACT_CHANNELS)
    seed = g.socket('Seed')
    hit = C.chan_at_s(react, C.frame)
    ans = C.chan_at_s(answer, C.frame)
    drop = _smooth(nb, C, 'ch_drop')
    bar = _smooth(nb, C, 'ch_bar')
    bass = _smooth(nb, C, 'ch_bass')
    # his gate (Map Range 0.02 .. 0.45: full well before the peak); a new few on every hit (the hits' count)
    ek = nb.map_range(hit, 0.02, 0.45, 0.0, 1.0)
    ea = nb.map_range(ans, 0.02, 0.45, 0.0, 1.0)
    nk, na = _hits(nb, C, react), _hits(nb, C, answer)
    share = nb.mixf(drop, g.socket('Share'), g.socket('DropShare'))
    reach = nb.sub(nb.mixf(drop, g.socket('Reach'), g.socket('DropReach')), 1.0)
    spin = nb.mul(nb.madd(g.socket('Spin'), bar, nb.mul(g.socket('BarTurn'), _stepped(nb, bar, 3.0))), TAU)
    rot = nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(g.socket('Tilt'), 0.0, spin)}).outputs[0]
    L = g.socket('Length')
    nb.next_col()
    # ---- a point a spike: the vertices of his ico sphere are their directions. Each spike's values are worked out
    # once and stored (a field is worked out again for every node that reads it)
    ico = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': g.socket('Detail')}).outputs['Mesh']
    N = nb.out(nb.domain_size(ico, 'MESH'), 'Point Count')
    i = nb.index()
    spk = nb.node('GeometryNodePoints', {'Count': N, 'Position': nb.sample_index(ico, nb.position(), i,
                                                                                 data_type='FLOAT_VECTOR'),
                                         'Radius': 0.01}).outputs[0]
    _x, _y, dz = nb.sep(nb.position())
    lvl = nb.math('MINIMUM', _level(nb, g, C, src, _lat_band(nb, g, dz)), 1.2)
    belt = nb.math('POWER', nb.sub(1.0, nb.math('ABSOLUTE', dz)), 2.0)          # 1 round the equator .. 0 at the poles
    pk = nb.compare('LESS_THAN', _wn(nb, i, nk, nb.mul(seed, 0.17), 0.5)[0], share)
    pa = nb.compare('LESS_THAN', _wn(nb, i, na, nb.mul(seed, 0.17), 1.5)[0], g.socket('AnsShare'))
    wk, wa = nb.mul(pk, ek), nb.mul(pa, ea)
    ext = nb.add(nb.madd(wk, reach, nb.mul(lvl, g.socket('Ripple'))), nb.mul(wa, nb.sub(g.socket('AnsReach'), 1.0)))
    ext = nb.add(ext, nb.mul(nb.mul(bass, g.socket('Swell')), belt))
    spk = nb.store(spk, 'mx_flare', nb.math('MAXIMUM', wk, nb.mul(wa, 0.8)))
    spk = nb.store(spk, 'mx_len', nb.mul(L, nb.add(ext, 1.0)))
    spk = nb.store(spk, 'mx_lvl', lvl)
    spk = nb.store(spk, 'mx_dir', nb.node('FunctionNodeRotateVector', {'Vector': nb.position(), 'Rotation': rot})
                   .outputs[0], data_type='FLOAT_VECTOR')
    nb.next_col()
    # ---- the spikes: three points each - the centre and the end of his dark core (both black), the tip in his colour
    # (the light runs up the spike between them); a shooting spike's line brightens too
    q = nb.index()
    j = nb.math('FLOORED_MODULO', q, 3.0)
    ji = nb.float_to_int(j)
    s = nb.float_to_int(nb.math('FLOOR', nb.div(q, 3.0)))

    def at(name, data_type='FLOAT'):
        return nb.sample_index(spk, nb.named(name, data_type), s, data_type=data_type)
    fl = at('mx_flare')
    r = nb.index_switch(ji, [0.0, nb.mul(L, g.socket('Dark')), at('mx_len')])
    th = g.socket('Thickness')
    lp = nb.node('GeometryNodePoints', {'Count': _imul(nb, N, 3), 'Radius': 0.01,
                                        'Position': nb.vmath('SCALE', at('mx_dir', 'FLOAT_VECTOR'), scale=r)})
    lp = _store_all(nb, lp.outputs[0], nb.madd(fl, 0.35, nb.mul(at('mx_lvl'), 0.15)), 0.0, nb.mul(j, 0.5), hit)
    lp = nb.store(lp, 'mx_glow', nb.index_switch(ji, [0.0, 0.0, nb.madd(fl, 0.8, 1.0)]))
    lp = nb.store(lp, 'mx_th', nb.index_switch(ji, [th, nb.mul(th, 0.9), nb.mul(th, 0.55)]))
    lines = nb.node('GeometryNodePointsToCurves', {'Points': lp, 'Curve Group ID': s, 'Weight': j}).outputs[0]
    lines = _tubes(nb, g, lines)
    nb.next_col()
    # ---- the dots: a small ball riding each tip (his share the spike's scale); a shooting tip flares (his 1 to 5)
    # and grows a little
    tp = nb.node('GeometryNodeSetPosition', {'Geometry': spk, 'Position': nb.vmath(
        'SCALE', nb.named('mx_dir', 'FLOAT_VECTOR'), scale=nb.named('mx_len'))}).outputs[0]
    ft = nb.named('mx_flare')
    tp = _store_all(nb, tp, 1.0, 0.0, 1.0, hit)
    tp = nb.store(tp, 'mx_glow', nb.mul(g.socket('TipGlow'), nb.madd(ft, nb.sub(g.socket('Flare'), 1.0), 1.0)))
    ds = nb.mul(g.socket('Dot'), nb.madd(ft, 0.5, 1.0))
    dot = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': 2}).outputs['Mesh']
    dots = _inst(nb, tp, dot, scale=nb.xyz(ds, ds, ds))
    dots = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': dots, 'Shade Smooth': True}).outputs[0]
    dots = nb.node('GeometryNodeSetMaterial', {'Geometry': dots, 'Material': g.socket('Material')}).outputs[0]
    dots = _drop_attrs(nb, dots, ('mx_flare', 'mx_len', 'mx_lvl', 'mx_dir'))
    nb.link(_join(nb, lines, dots), g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'Answer', 'Snare')
    t['mx_version'] = V28A_VERSION
    return t


# ------------------------------------------------------------------------------------ MX RingCascade (Ducky 3D)
EDGE_POINTS = 4                     # points round each rounded edge of a band (his Bevel Resolution 2, both sides)
EVEN_POINTS = 36


def _even_table(tilt_y, tilt_z, rings=15, spacing=1.12, steps=180):
    """His cascade swings unevenly over a turn of the empty: near 0 every ring turns with it and the nest moves as one,
    half a turn on the outer rings swing about six times as far. The visible swing (how fast each ring's plane tips,
    times its size) added up over the turn and inverted: the turn to use for an even share of swing -> (x, y) points,
    shares of a whole turn. Worked out once, when the group is built, for his tilts."""
    from mathutils import Euler, Vector
    z = Vector((0.0, 0.0, 1.0))

    def swing(th, d=1e-3):
        a, b = Euler((th, tilt_y, tilt_z)).to_matrix(), Euler((th + d, tilt_y, tilt_z)).to_matrix()
        an, bn, tot = a.copy(), b.copy(), 0.0
        for n in range(1, rings):
            tot += spacing ** n * ((bn @ z) - (an @ z)).length / d
            an, bn = an @ a, bn @ b
        return tot
    cum = [0.0]
    for i in range(steps):
        cum.append(cum[-1] + swing(TAU * (i + 0.5) / steps))
    pts, j = [], 0
    for k in range(EVEN_POINTS + 1):
        want = cum[-1] * k / EVEN_POINTS
        while j < steps - 1 and cum[j + 1] < want:
            j += 1
        f = min(max((want - cum[j]) / max(cum[j + 1] - cum[j], 1e-12), 0.0), 1.0)
        pts.append((k / EVEN_POINTS, (j + f) / steps))
    return pts


def _float_curve(nb, x, pts):
    """A Float Curve through `pts` (straight between them, so it stays as monotonic as they are)."""
    n = nb.node('ShaderNodeFloatCurve', {'Value': x})
    cm = n.mapping
    cv = cm.curves[0]
    while len(cv.points) > 2:
        cv.points.remove(cv.points[-1])
    cv.points[0].location, cv.points[1].location = pts[0], pts[-1]
    for p in pts[1:-1]:
        cv.points.new(*p)
    for p in cv.points:
        p.handle_type = 'VECTOR'
    cm.use_clip = True
    cm.update()
    return nb.out(n, 'Value')


def build_ring_cascade():
    t = new_tree('MX RingCascade')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum: each ring lights with its band group, the lows '
          'inside, the highs outside')
    g.inp('React To', 'MENU', key='React', description='The hits that nudge the turn on, on their own frame (the '
          'kick)')
    g.panel('Rings')
    g.inp('Rings', 'INT', 15, 1, 40, description='Nested rings (Ducky 3D: 15)')
    g.inp('Radius', 'FLOAT', 0.45, 0.0, 20.0, subtype='DISTANCE', description='The innermost ring')
    g.inp('Spacing', 'FLOAT', 1.12, 1.0, 2.0, description='Each ring this many times the size of the one inside it '
          '(Ducky 3D: 1.12)')
    g.inp('Band Height', 'FLOAT', 0.2, 0.0, 2.0, key='BandH', description='How tall a band is, a share of its radius '
          '(Ducky 3D: 0.2)')
    g.inp('Band Thickness', 'FLOAT', 0.05, 0.0, 0.5, key='BandW', description='How thick a band is, a share of its '
          'radius: its edges are round (Ducky 3D: 0.05)')
    g.inp('Tilt Y', 'FLOAT', math.radians(-4.5), -math.pi, math.pi, subtype='ANGLE', key='TiltY',
          description='His static tilts: each ring is turned this much more than the one inside it, so they '
          'compound into spirals and fans (Ducky 3D: -4.5 degrees)')
    g.inp('Tilt Z', 'FLOAT', math.radians(123.0), -math.pi, math.pi, subtype='ANGLE', key='TiltZ',
          description='(Ducky 3D: 123 degrees)')
    g.inp('Resolution', 'INT', 96, 12, 512, key='Res', description='Points round each ring')
    g.panel('Turn')
    g.inp('Step', 'FLOAT', math.radians(6.0), 0.0, math.pi, subtype='ANGLE', description='How far the turn steps on '
          'each beat (a surge on the beat, then a hold); each ring turns that much more than the one inside it, so '
          'the outer rings swing furthest')
    g.inp('Drop Step', 'FLOAT', math.radians(15.0), 0.0, math.pi, subtype='ANGLE', key='DropStep',
          description='The step while the drop plays')
    g.inp('Ease', 'FLOAT', 3.0, 1.0, 10.0, description='How sharp the surge is: higher = quicker on the beat and a '
          'longer hold')
    g.inp('Kick Nudge', 'FLOAT', math.radians(1.2), 0.0, math.pi, subtype='ANGLE', key='Nudge',
          description='How far each hit turns it on, on the frame of the hit')
    g.inp('Drift', 'FLOAT', math.radians(1.5), -math.pi, math.pi, subtype='ANGLE', description="How far it turns each "
          "second on its own (the motion that isn't the music; Ducky 3D: 8.6 degrees, his whole turn)")
    g.inp('Even Swing', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', key='Even', description='Spreads the turn so every '
          'step swings the nest as far wherever it is in its cycle (worked out for his tilts); 0 is his raw turn, '
          'calm near the start of each cycle and wild half way')
    g.panel('Glow')
    g.inp('Curve', 'FLOAT', 2.5, 0.25, 6.0, description='Shapes the levels: higher = only peaks light a ring')
    g.inp('Band Light', 'FLOAT', 1.0, 0.0, 10.0, key='BandLight', description='How bright a loud band group lights '
          'its ring')
    g.inp('Hit Light', 'FLOAT', 1.0, 0.0, 10.0, key='HitLight', description='How bright the drum hits light their '
          'rings on the frame of the hit: the kick the inner rings, the snare the middle, the hats the outer')
    g.inp('Edge Width', 'FLOAT', 0.003, 0.0, 0.1, key='EdgeW', description='The glowing line round the inside of each '
          'band, a share of its radius')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The bands (gold, mx_glow 0) and the lines inside them (their glow)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    kick = C.chan_at_s(react, C.frame)
    snare, hats = C.chan_at('ch_snare', C.frame), C.chan_at('ch_hats', C.frame)
    # the turn (his empty's X): the beats as eased steps (bigger while the drop plays), the hits' running total (a hit
    # of 1 adds about 1.7 over four frames, most on its own) and a slow drift of its own
    steps = _beat_steps(nb, C, nb.mixf(nb.named('ch_drop'), g.socket('Step'), g.socket('DropStep')), g.socket('Ease'))
    nudge = nb.mul(_running(nb, C, nb.named_s(react)), nb.mul(g.socket('Nudge'), 0.6))
    psi = nb.div(nb.add(nb.add(steps, nudge), nb.mul(nb.div(C.frame, g.socket('FPS')), g.socket('Drift'))), TAU)
    whole = nb.math('FLOOR', psi)
    even = nb.add(whole, _float_curve(nb, nb.sub(psi, whole), _even_table(math.radians(-4.5), math.radians(123.0))))
    theta = nb.mul(nb.mixf(g.socket('Even'), psi, even), TAU)
    # his Array: copy n gets the empty's transform n times - the turn as an axis and an angle, the angle n times
    rot1 = nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(theta, g.socket('TiltY'), g.socket('TiltZ'))})
    aa = nb.node('FunctionNodeRotationToAxisAngle', {'Rotation': rot1.outputs[0]})
    nb.next_col()
    Nr = g.socket('Rings')
    n = nb.index()
    rot_n = nb.node('FunctionNodeAxisAngleToRotation', {'Axis': nb.out(aa, 'Axis'),
                                                        'Angle': nb.mul(nb.out(aa, 'Angle'), n)}).outputs[0]
    sc = nb.mul(g.socket('Radius'), nb.math('POWER', g.socket('Spacing'), n))
    u = nb.div(n, nb.math('MAXIMUM', nb.sub(Nr, 1.0), 1.0))
    # a ring's band group (the loudest of three bands round its own) and the drum hits it answers
    bc = nb.mul(u, nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.85))
    lv = _level(nb, g, C, src, bc)
    for off in (-1.0, 1.0):
        lv = nb.math('MAXIMUM', lv, _level(nb, g, C, src, nb.add(bc, off)))
    lv = nb.math('MINIMUM', lv, 1.2)
    wk = nb.clamp(nb.sub(1.0, nb.div(u, 0.35)))
    ws = nb.clamp(nb.sub(1.0, nb.div(nb.math('ABSOLUTE', nb.sub(u, 0.5)), 0.3)))
    wh = nb.clamp(nb.div(nb.sub(u, 0.6), 0.4))
    hitn = nb.add(nb.add(nb.mul(kick, wk), nb.mul(snare, ws)), nb.mul(hats, wh))
    rp = nb.node('GeometryNodePoints', {'Count': Nr, 'Radius': 0.01}).outputs[0]
    rp = _store_all(nb, rp, nb.add(lv, hitn), 0.0, u, kick)
    rp = nb.store(rp, 'mx_rg', nb.madd(lv, g.socket('BandLight'), nb.mul(hitn, g.socket('HitLight'))))
    nb.next_col()
    # ---- one ring in its own size: his Bezier circle with Extrude and a round Bevel (a flat band with round edges),
    # and a thin line round the inside of the band, near its top edge
    M = float(EDGE_POINTS)
    pi_ = nb.index()
    top = nb.compare('LESS_THAN', pi_, M + 0.5)             # 0 .. M round the top edge, M + 1 .. 2M + 1 the bottom
    a = nb.mul(nb.switch('FLOAT', top, nb.sub(pi_, 1.0), pi_), math.pi / M)
    hh, ww = nb.mul(g.socket('BandH'), 0.5), nb.mul(g.socket('BandW'), 0.5)
    py = nb.madd(ww, nb.math('SINE', a), nb.switch('FLOAT', top, nb.mul(hh, -1.0), hh))
    prof = nb.node('GeometryNodePoints', {'Count': int(2 * M + 2), 'Radius': 0.01,
                                          'Position': nb.xyz(nb.mul(ww, nb.math('COSINE', a)), py, 0.0)}).outputs[0]
    prof = nb.node('GeometryNodePointsToCurves', {'Points': prof, 'Weight': nb.index()}).outputs[0]
    prof = nb.node('GeometryNodeSetSplineCyclic', {'Curve': prof, 'Cyclic': True}).outputs[0]
    circ = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': g.socket('Res'), 'Radius': 1.0}).outputs[0]
    band = nb.node('GeometryNodeCurveToMesh', {'Curve': circ, 'Profile Curve': prof, 'Fill Caps': False}).outputs[0]
    band = nb.store(band, 'mx_part', 0.0)
    ew = g.socket('EdgeW')
    lc = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': g.socket('Res'),
                                                      'Radius': nb.sub(1.0, nb.add(ww, nb.mul(ew, 0.3)))}).outputs[0]
    lc = nb.node('GeometryNodeTransform', {'Geometry': lc, 'Translation': nb.xyz(0.0, 0.0, nb.mul(hh, 0.6))})
    lprof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 4, 'Radius': ew}).outputs[0]
    line = nb.node('GeometryNodeCurveToMesh', {'Curve': lc.outputs[0], 'Profile Curve': lprof,
                                               'Fill Caps': False}).outputs[0]
    line = nb.store(line, 'mx_part', 1.0)
    unit = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': _join(nb, band, line), 'Shade Smooth': True}).outputs[0]
    rings = _inst(nb, rp, unit, rot=rot_n, scale=nb.xyz(sc, sc, sc))
    rings = nb.store(rings, 'mx_glow', nb.mul(nb.named('mx_part'), nb.named('mx_rg')))
    rings = _drop_attrs(nb, rings, ('mx_rg', 'mx_part'))
    rings = nb.node('GeometryNodeSetMaterial', {'Geometry': rings, 'Material': g.socket('Material')}).outputs[0]
    nb.link(rings, g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Drums')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = V28A_VERSION
    return t


# ------------------------------------------------------------------------------------ MX NetworkSphere (Ducky 3D)
def build_network_sphere():
    t = new_tree('MX NetworkSphere')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum: each node is lit by its band, the lows round the '
          'equator, the highs at the poles')
    g.inp('React To', 'MENU', key='React', description='The hits that flare and swell the core\'s ring of light (the '
          'kick)')
    g.inp('Twinkle To', 'MENU', key='TwCh', description='The hits that light more nodes (the hats)')
    g.inp('Breathe To', 'MENU', key='BrCh', description='The channel the web breathes with (the bass)')
    g.panel('Web')
    g.inp('Nodes', 'INT', 220, 8, 4000, description='About how many nodes the web joins (Ducky 3D: about 190, his '
          'ico sphere decimated)')
    g.inp('Radius', 'FLOAT', 2.0, 0.0, 50.0, subtype='DISTANCE', description='The web (Ducky 3D: 4.2)')
    g.inp('Bumps', 'FLOAT', 0.2, 0.0, 2.0, description='How far the noise pushes the web in and out, a share of the '
          'radius (Ducky 3D: 0.21)')
    g.inp('Bump Size', 'FLOAT', 1.5, 0.0, 20.0, key='BumpSize', description='The noise\'s scale: higher = more, '
          'smaller bumps (Ducky 3D: 1.5)')
    g.inp('Wire Thickness', 'FLOAT', 0.0055, 0.0, 0.2, subtype='DISTANCE', key='WireTh')
    g.inp('Seed', 'INT', 0, 0, 100000, description='Another web')
    g.panel('Nodes')
    g.inp('Node Size', 'FLOAT', 0.05, 0.0, 2.0, subtype='DISTANCE', key='NodeSize', description='The node spheres '
          '(each 0.4 to 1.6 times this, by a noise: Ducky 3D)')
    g.inp('Node Glow', 'FLOAT', 1.0, 0.0, 20.0, key='NodeGlow', description='How bright a lit node\'s rim is')
    g.inp('Band Light', 'FLOAT', 0.65, 0.0, 4.0, key='BandLight', description='How much brighter a lit node glows when '
          'its band is loud')
    g.inp('Curve', 'FLOAT', 1.6, 0.25, 6.0, description='Shapes the levels: higher = only peaks brighten a node')
    g.panel('Core')
    g.inp('Core Size', 'FLOAT', 0.4, 0.0, 1.0, subtype='FACTOR', key='Core', description='The big centre sphere, a '
          'share of the radius (Ducky 3D: 0.4)')
    g.inp('Core Glow', 'FLOAT', 1.0, 0.0, 20.0, key='CoreGlow', description='How bright its ring of light is')
    g.inp('Kick Flare', 'FLOAT', 1.5, 0.0, 10.0, key='Flare', description='How much brighter a hit makes the ring')
    g.inp('Kick Swell', 'FLOAT', 0.08, 0.0, 1.0, key='Swell', description='How much a hit swells the core')
    g.panel('Twinkle')
    g.inp('Twinkle', 'FLOAT', 0.12, 0.0, 1.0, subtype='FACTOR', description='The share of nodes lit when it is quiet '
          '(Ducky 3D: a random value and a moving noise over a threshold)')
    g.inp('Hit Twinkle', 'FLOAT', 0.3, 0.0, 1.0, subtype='FACTOR', key='HitTw', description='How many more nodes a '
          'Twinkle To hit lights (it lowers the threshold)')
    g.inp('Twinkle Size', 'FLOAT', 2.0, 0.0, 20.0, key='TwSize', description="The moving noise's scale")
    g.inp('Twinkle Drift', 'FLOAT', 0.12, 0.0, 4.0, key='TwDrift', description='How far the twinkles drift each beat; '
          'they are reshuffled on every bar')
    g.panel('Breath')
    g.inp('Breath', 'FLOAT', 1.0, 0.0, 10.0, description='How much the Breathe To channel deepens the bumps')
    g.inp('Re-form', 'FLOAT', 0.35, 0.0, 4.0, key='Reform', description='How far the bumps move on to a new shape on '
          'each bar (eased onto the downbeat)')
    g.panel('Motion')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.02, -2.0, 2.0, key='Spin', description="The slow turn that isn't the "
          'music')
    g.panel('Look')
    g.inp('Tube Sides', 'INT', 4, 3, 16, key='Sides')
    g.inp('Material', 'MATERIAL', description='The wires (mx_part 0), the nodes (1: their rims glow where mx_glow) and '
          'the core (2: its rim a ring of light)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    tw_ch = nb.menu_switch(g.socket('TwCh'), REACT_CHANNELS)
    br_ch = nb.menu_switch(g.socket('BrCh'), REACT_CHANNELS)
    kick = C.chan_at_s(react, C.frame)
    tw = _hold(nb, C, tw_ch)
    breath = _smooth_s(nb, C, br_ch)
    beat, bar = _smooth(nb, C, 'ch_beat'), _smooth(nb, C, 'ch_bar')
    seed = g.socket('Seed')
    R = g.socket('Radius')
    nb.next_col()
    # ---- the web: points spread over a sphere (Poisson: never two too close), their convex hull - an irregular
    # triangulated web like his decimated ico - pushed in and out by a 4D noise that re-forms on each bar
    Nn = nb.math('MAXIMUM', g.socket('Nodes'), 4.0)
    ico = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': 3}).outputs['Mesh']
    dist = nb.node('GeometryNodeDistributePointsOnFaces', props={'distribute_method': 'POISSON'},
                   inputs={'Mesh': ico, 'Distance Min': nb.mul(nb.math('SQRT', nb.div(4 * math.pi, Nn)), 0.62),
                           'Density Max': nb.div(nb.mul(Nn, 4.0), 4 * math.pi), 'Seed': seed})
    pts = nb.node('GeometryNodeSetPosition', {'Geometry': nb.out(dist, 'Points'),
                                              'Position': nb.vmath('NORMALIZE', nb.position())}).outputs[0]
    hull = nb.node('GeometryNodeConvexHull', {'Geometry': pts}).outputs[0]
    dirn = nb.vmath('NORMALIZE', nb.position())
    wd = nb.madd(_stepped(nb, bar, 3.0), g.socket('Reform'), nb.mul(seed, 0.37))
    nz = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '4D'},
                 inputs={'Vector': nb.vmath('SCALE', dirn, scale=g.socket('BumpSize')), 'W': wd, 'Detail': 1.0,
                         'Roughness': 0.5})
    amp = nb.mul(nb.mul(g.socket('Bumps'), 2.0), nb.madd(breath, g.socket('Breath'), 1.0))
    web = nb.node('GeometryNodeSetPosition', {'Geometry': hull, 'Position': nb.vmath(
        'SCALE', dirn, scale=nb.mul(R, nb.madd(nb.sub(nb.out(nz, 'Fac'), 0.5), amp, 1.0)))}).outputs[0]
    nb.next_col()
    # ---- the wires: every edge of the web as a thin dark tube
    wires = nb.node('GeometryNodeMeshToCurve', {'Mesh': web}).outputs[0]
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': g.socket('Sides'),
                                                        'Radius': g.socket('WireTh')}).outputs[0]
    wires = nb.node('GeometryNodeCurveToMesh', {'Curve': wires, 'Profile Curve': prof, 'Fill Caps': False}).outputs[0]
    wires = _store_all(nb, wires, 0.0, 0.0, 0.0, kick)
    wires = nb.store(nb.store(wires, 'mx_glow', 0.0), 'mx_part', 0.0)
    nb.next_col()
    # ---- the nodes: a sphere on every vertex (0.4 to 1.6 times the size by a noise); his twinkle - a random value
    # mixed half and half with a moving 4D noise, over a threshold - the threshold lowered by each hit, the noise
    # drifting each beat and reshuffled on each bar; a lit node's rim glows with its band
    npts = nb.node('GeometryNodeMeshToPoints', {'Mesh': web}).outputs[0]
    du = nb.vmath('NORMALIZE', nb.position())
    rnd = nb.out(nb.node('ShaderNodeTexWhiteNoise', props={'noise_dimensions': '4D'},
                         inputs={'Vector': nb.vmath('SCALE', du, scale=37.1), 'W': nb.mul(seed, 0.731)}), 'Value')
    wt = nb.add(nb.mul(beat, g.socket('TwDrift')), nb.madd(nb.math('FLOOR', bar), 7.31, nb.mul(seed, 0.53)))
    tn = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '4D'},
                 inputs={'Vector': nb.vmath('SCALE', du, scale=g.socket('TwSize')), 'W': wt, 'Detail': 0.0})
    score = nb.mixf(0.5, rnd, nb.out(tn, 'Fac'))
    share = nb.clamp(nb.madd(tw, g.socket('HitTw'), g.socket('Twinkle')))
    lit = nb.compare('GREATER_THAN', score, nb.madd(share, -0.5, 0.75))
    _x, _y, uz = nb.sep(du)
    lvl = nb.math('MINIMUM', _level(nb, g, C, src, _lat_band(nb, g, uz)), 1.2)
    sz = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '3D'},
                 inputs={'Vector': nb.vmath('SCALE', du, scale=2.5), 'Detail': 0.0})
    size = nb.mul(g.socket('NodeSize'), nb.map_range(nb.out(sz, 'Fac'), 0.3, 0.7, 0.4, 1.6))
    ng = nb.mul(nb.mul(lit, g.socket('NodeGlow')), nb.mul(nb.madd(lvl, g.socket('BandLight'), 0.35),
                                                          nb.madd(tw, 0.6, 1.0)))
    npts = _store_all(nb, npts, nb.mul(lit, nb.madd(lvl, 0.6, 0.2)), 0.0, nb.madd(uz, 0.5, 0.5), kick)
    npts = nb.store(nb.store(npts, 'mx_glow', ng), 'mx_part', 1.0)
    ball = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': 2}).outputs['Mesh']
    nodes = _inst(nb, npts, ball, scale=nb.xyz(size, size, size))
    nb.next_col()
    # ---- the core: a big sphere whose rim is a ring of light (the surface's Layer Weight), flaring and swelling on
    # the hit
    cr = nb.mul(nb.mul(R, g.socket('Core')), nb.madd(kick, g.socket('Swell'), 1.0))
    core = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': 4}).outputs['Mesh']
    core = nb.node('GeometryNodeTransform', {'Geometry': core, 'Scale': nb.xyz(cr, cr, cr)}).outputs[0]
    core = _store_all(nb, core, nb.madd(kick, 0.6, 0.4), 0.0, 0.5, kick)
    core = nb.store(nb.store(core, 'mx_glow', nb.mul(g.socket('CoreGlow'), nb.madd(kick, g.socket('Flare'), 1.0))),
                    'mx_part', 2.0)
    solid = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': _join(nb, nodes, core), 'Shade Smooth': True})
    out = _join(nb, wires, solid.outputs[0])
    spin = nb.mul(nb.mul(g.socket('Spin'), bar), TAU)
    spin = nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(0.0, 0.0, spin)}).outputs[0]
    out = nb.node('GeometryNodeTransform', {'Geometry': out, 'Rotation': spin}).outputs[0]
    out = nb.node('GeometryNodeSetMaterial', {'Geometry': out, 'Material': g.socket('Material')}).outputs[0]
    nb.link(out, g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'TwCh', 'Hats')
    _menu_default(g, 'BrCh', 'Bass')
    t['mx_version'] = V28A_VERSION
    return t


BUILDERS = {'MX SpikyBall': build_spiky_ball, 'MX RingCascade': build_ring_cascade,
            'MX NetworkSphere': build_network_sphere}
for _b in BUILDERS.values():
    _b.version = V28A_VERSION
