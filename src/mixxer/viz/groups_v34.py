"""v34 visualizers (geometry nodes), the music read like groups.py's (MX_DATA_*: plays, scrubs and renders exactly,
nothing running at render time):

  MX CoronaTunnel  Iago Mota's corona as a tunnel (round 7 on Corona Burst: "can we make some tunnel variations"):
                   rings of light every Spacing down a tunnel flown toward you on the beat, each throwing hair-fine
                   wisps off itself - in toward the middle and out to the walls, curling as they fly, streaming toward
                   you - and a delay line down it (the ring d metres in shows the music of d / Light Speed ago), so
                   every hit is born at the front as a shell of wisps thrown off the rings and races away into the
                   depth; each wisp its band (by where it leaves its ring), as fast as its band is loud
  MX RadarScope    an old radar HUD (round 7: "a green crt look as if its an old HUD display"): a round scope of range
                   rings and bearing ticks, a sweep turning once a bar, the hits as blips at their bands' bearings and
                   the loudness' range - lit as the sweep passes and fading after it - each band's level a trace round
                   the rim, the kick a ring of pulse racing out from the middle
"""
import math

from .groups import REACT_CHANNELS, SPEC_SOURCES, WAVE_SOURCES, Ctx, _join, _menu_default, data_inputs
from .groups_art import _rand, _store_all
from .groups_v26 import _drop_ids, _mirror_band
from .groups_v29b import _flight_inputs, _hits, _imul, _light_inputs, _moment, _peak, _smooth, _travel
from .nodes import NB, Iface, new_tree

V34_VERSION = 1
TAU = 2 * math.pi


def _menus(nb, g):
    return (nb.menu_switch(g.socket('Source'), SPEC_SOURCES), nb.menu_switch(g.socket('React'), REACT_CHANNELS),
            nb.menu_switch(g.socket('WSource'), WAVE_SOURCES))


def _defaults(g, t):
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'WSource', 'Mix')
    t['mx_version'] = V34_VERSION


# ------------------------------------------------------------------------------------ MX CoronaTunnel (Iago Mota)
def build_corona_tunnel():
    t = new_tree('MX CoronaTunnel')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum: each wisp its band by where it leaves its ring '
          '(lows at the bottom, mirrored)')
    g.inp('React To', 'MENU', key='React', description='The hits that throw a shell of wisps off the rings, racing '
          'away down the tunnel')
    g.inp('Waveform', 'MENU', key='WSource', description="The waveform whose peaks are the light of those shells")
    g.panel('Tunnel')
    g.inp('Rings', 'INT', 28, 2, 400)
    g.inp('Spacing', 'FLOAT', 1.4, 0.05, 50.0, subtype='DISTANCE', description='From one ring to the next')
    g.inp('Radius', 'FLOAT', 2.6, 0.1, 50.0, subtype='DISTANCE')
    g.inp('Near End', 'FLOAT', -2.0, -1000.0, 1000.0, subtype='DISTANCE', key='Near', description='Where the nearest '
          'ring is (just behind the camera)')
    g.inp('Twist', 'FLOAT', 0.0, -6.0, 6.0, description='How far each ring is turned from the last (radians): a '
          'spiral of wisps')
    g.inp('Ring Line', 'FLOAT', 0.4, 0.0, 10.0, key='RingLine', description='How bright the hairline of each ring is '
          '(0: none)')
    g.panel('Wisps')
    g.inp('Wisps', 'INT', 36000, 100, 400000, description='Wisps flying at once, all the rings together')
    g.inp('Life (s)', 'FLOAT', 0.7, 0.05, 10.0, key='Life', description='How long a wisp flies')
    g.inp('Life Random', 'FLOAT', 0.4, 0.0, 1.0, subtype='FACTOR', key='LifeR')
    g.inp('Wisp Speed', 'FLOAT', 0.5, 0.0, 20.0, key='WispSpeed', description='How fast a wisp leaves its ring (m/s)')
    g.inp('Band Speed', 'FLOAT', 2.2, 0.0, 40.0, key='BandSpeed', description='How much faster a loud band sends its '
          'wisps')
    g.inp('Kick Push', 'FLOAT', 0.6, 0.0, 6.0, key='KickPush', description='How much further a hit at its birth '
          'throws a wisp')
    g.inp('Drag', 'FLOAT', 2.4, 0.0, 20.0, description='How quickly they slow (Iago Mota: 2.8)')
    g.inp('Swirl', 'FLOAT', 0.3, 0.0, 4.0, description='How far the wisps curl round the tunnel as they go')
    g.inp('Inward', 'FLOAT', 0.5, 0.0, 1.0, subtype='FACTOR', description='The share of wisps flying in toward the '
          'middle (the rest fly out to the walls)')
    g.inp('Stream', 'FLOAT', 1.2, -50.0, 50.0, description='How fast the wisps stream toward you as they fly (m/s)')
    g.inp('Spawn', 'FLOAT', 0.3, 0.0, 1.0, subtype='FACTOR', description='The share that flies when it is quiet (the '
          'energy brings the rest)')
    g.inp('Trail (s)', 'FLOAT', 0.06, 0.0, 1.0, key='Trail', description='How long a wisp\'s streak is')
    g.panel('Light')
    _light_inputs(g, 50.0, 1.6, 0.6, 'How fast the light runs down the tunnel (m/s): the ring d metres in shows the '
                  'song of d / speed seconds ago')
    g.inp('Band Glow', 'FLOAT', 1.0, 0.0, 20.0, key='BandGlow')
    g.inp('Curve', 'FLOAT', 1.6, 0.25, 8.0, description='Shapes the levels: higher = only the loud bands light up')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.inp('Fade (m)', 'FLOAT', 30.0, 0.5, 1000.0, subtype='DISTANCE', key='Fade', description='How quickly the far '
          'rings fade into the dark')
    _flight_inputs(g, 0.5, 'rings', 'Rings the tunnel flies toward you each beat')
    g.panel('Look')
    g.inp('Thickness', 'FLOAT', 0.0035, 0.0, 0.2, subtype='DISTANCE')
    g.inp('Material', 'MATERIAL', description='Veil: hair-fine light')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    fps, seed = g.socket('FPS'), g.socket('Seed')
    K = nb.math('MAXIMUM', g.socket('Rings'), 1.0)
    sp, R, near = g.socket('Spacing'), g.socket('Radius'), g.socket('Near')
    travel = _travel(nb, g, C)
    fl = nb.math('FLOOR', travel)
    fr = nb.sub(travel, fl)
    drop = _smooth(nb, C, 'ch_drop')
    tsec = nb.div(C.frame, fps)
    nb.next_col()
    # ---- the wisps: 3 points each (the head and its streak); each belongs to a ring (its slot down the tunnel; the
    # ring's own number - kept as it flies - picks its wisps, so a ring keeps them as it moves up a slot)
    idx = nb.index()
    j = nb.math('FLOORED_MODULO', idx, 3.0)
    i = nb.math('FLOOR', nb.div(idx, 3.0))
    k = nb.math('FLOORED_MODULO', i, K)
    wn = nb.math('FLOOR', nb.div(i, K))
    rid = nb.add(k, fl)
    wid = nb.float_to_int(nb.madd(rid, 7919.0, wn))
    yr = nb.madd(nb.sub(k, fr), sp, near)
    r1 = _rand(nb, 0.0, 1.0, wid, nb.math('ADD', seed, 1.0))
    r2 = _rand(nb, 0.0, 1.0, wid, nb.math('ADD', seed, 2.0))
    r3 = _rand(nb, 0.0, 1.0, wid, nb.math('ADD', seed, 3.0))
    inward = nb.compare('LESS_THAN', _rand(nb, 0.0, 1.0, wid, nb.math('ADD', seed, 4.0)), g.socket('Inward'))
    # (Iago's birth-frame trick: a wisp's age and generation from the song's time; it carries the music of its birth -
    # at its ring's place in the delay line)
    L = nb.math('MAXIMUM', nb.mul(g.socket('Life'), nb.madd(nb.sub(r1, 0.5), g.socket('LifeR'), 1.0)), 0.02)
    u = nb.add(nb.div(tsec, L), r2)
    gen = nb.math('FLOOR', u)
    age = nb.mul(nb.math('FRACT', u), L)
    d = nb.math('MAXIMUM', nb.sub(yr, g.socket('From')), 0.0)
    fb = nb.sub(nb.sub(C.frame, nb.mul(age, fps)),
                nb.mul(nb.div(d, nb.math('MAXIMUM', g.socket('LSpeed'), 0.01)), fps))
    wnz = nb.node('ShaderNodeTexWhiteNoise', props={'noise_dimensions': '4D'},
                  inputs={'Vector': nb.xyz(nb.math('FLOORED_MODULO', nb.add(nb.mul(rid, 7919.0), wn), 65521.0), gen,
                                           nb.mul(seed, 0.17)), 'W': 0.5})
    th0 = nb.mul(nb.out(wnz, 'Value'), TAU)
    gate_r = nb.out(nb.node('FunctionNodeSeparateColor', {'Color': nb.out(wnz, 'Color')}), 'Green')
    nb.next_col()
    band = _mirror_band(nb, g, nb.add(nb.div(th0, TAU), 0.25))
    lvl = nb.math('MINIMUM', nb.math('POWER', nb.math('MAXIMUM', C.spec_at(src, fb, band), 0.0), g.socket('Curve')),
                  1.3)
    hb = nb.mul(_hits(nb, g, C, react, fb), nb.math('MINIMUM', nb.mul(_peak(nb, C, wsrc, nb.div(fb, fps)), 2.0), 1.0))
    eb = C.chan_at('ch_energy', fb)
    alive = nb.compare('LESS_THAN', gate_r, nb.madd(eb, nb.sub(1.0, g.socket('Spawn')), g.socket('Spawn')))
    aj = nb.math('MAXIMUM', nb.sub(age, nb.mul(j, nb.mul(g.socket('Trail'), 0.5))), 0.0)
    D = nb.math('MAXIMUM', g.socket('Drag'), 0.01)
    trav = nb.div(nb.sub(1.0, nb.math('EXPONENT', nb.mul(nb.mul(D, aj), -1.0))), D)
    go = nb.mul(nb.mul(nb.madd(lvl, g.socket('BandSpeed'), g.socket('WispSpeed')), trav),
                nb.madd(hb, g.socket('KickPush'), 1.0))
    sgn = nb.sub(1.0, nb.mul(inward, 2.0))                         # (+1 out to the walls, -1 in to the middle)
    rad = nb.math('MAXIMUM', nb.madd(go, sgn, R), 0.03)
    q = nb.div(aj, L)
    tb = nb.sub(tsec, age)
    nz = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '2D'},
                 inputs={'Vector': nb.xyz(nb.mul(th0, 6.0), nb.mul(tb, 2.0), 0.0), 'Scale': 1.0, 'Detail': 1.0})
    th = nb.add(nb.add(th0, nb.mul(nb.mul(nb.sub(nb.out(nz, 'Fac'), 0.5), g.socket('Swirl')), q)),
                nb.mul(rid, g.socket('Twist')))
    yy = nb.sub(yr, nb.mul(g.socket('Stream'), aj))
    pos = nb.xyz(nb.mul(rad, nb.math('COSINE', th)), yy, nb.mul(rad, nb.math('SINE', th)))
    nb.next_col()
    qa = nb.div(age, L)
    life = nb.mul(nb.map_range(qa, 0.0, 0.12, 0.15, 1.0), nb.map_range(qa, 0.3, 1.0, 1.0, 0.08))
    life = nb.mul(life, nb.madd(nb.math('POWER', r3, 4.0), 2.2, 0.55))                  # (a few sparkle)
    fade = nb.math('EXPONENT', nb.div(nb.mul(nb.math('MAXIMUM', nb.sub(yr, near), 0.0), -1.0), g.socket('Fade')))
    fade = nb.mul(fade, nb.map_range(k, nb.mul(K, 0.8), nb.sub(K, 1.0), 1.0, 0.0, interp='SMOOTHSTEP'))
    lift = nb.mul(fade, nb.madd(drop, g.socket('DropGlow'), 1.0))
    glow = nb.mul(nb.mul(life, lift), nb.add(nb.madd(lvl, g.socket('BandGlow'), g.socket('Rest')),
                                             nb.mul(hb, g.socket('HitGlow'))))
    pts = nb.node('GeometryNodePoints', {'Count': _imul(nb, g.socket('Wisps'), 3), 'Position': pos,
                                         'Radius': 0.01}).outputs[0]
    geo = _store_all(nb, pts, nb.clamp(nb.madd(hb, 0.4, nb.mul(lvl, 0.9)), 0.0, 1.5), qa, nb.div(band, 63.0), hb)
    geo = nb.store(geo, 'mx_glow', glow)
    geo = nb.store(geo, 'mx_th', nb.mul(g.socket('Thickness'), nb.madd(j, -0.35, 1.0)))
    geo = nb.store(nb.store(geo, 'mx_gid', nb.float_to_int(i), data_type='INT'), 'mx_w', j)
    geo = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT', 'mode': 'ALL'},
                  inputs={'Geometry': geo, 'Selection': nb.out(nb.node('FunctionNodeBooleanMath',
                                                                        props={'operation': 'NOT'},
                                                                        inputs={0: alive}))}).outputs[0]
    p2c = nb.node('GeometryNodePointsToCurves', {'Points': geo, 'Curve Group ID': nb.named('mx_gid', 'INT'),
                                                 'Weight': nb.named('mx_w')}).outputs[0]
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 3, 'Radius': 1.0}).outputs['Curve']
    wisps = nb.node('GeometryNodeCurveToMesh', {'Curve': _drop_ids(nb, p2c), 'Profile Curve': prof,
                                                'Scale': nb.named('mx_th'), 'Fill Caps': False}).outputs[0]
    wisps = nb.node('GeometryNodeRemoveAttribute', {'Geometry': wisps, 'Name': 'mx_th'}).outputs[0]
    nb.next_col()
    # ---- the rings' hairlines: each lit by the hits of its moment (the delay line) and the fade
    M = 96
    rp = nb.node('GeometryNodePoints', {'Count': _imul(nb, nb.float_to_int(K), M), 'Radius': 0.01}).outputs[0]
    ri = nb.math('FLOOR', nb.div(nb.index(), float(M)))
    a01 = nb.div(nb.math('FLOORED_MODULO', nb.index(), float(M)), float(M))
    ry = nb.madd(nb.sub(ri, fr), sp, near)
    ang = nb.add(nb.madd(a01, TAU, -math.pi / 2.0), nb.mul(nb.add(ri, fl), g.socket('Twist')))
    rp = nb.node('GeometryNodeSetPosition', {'Geometry': rp, 'Position': nb.xyz(
        nb.mul(R, nb.math('COSINE', ang)), ry, nb.mul(R, nb.math('SINE', ang)))}).outputs[0]
    _d, _tt, rft = _moment(nb, g, C, ry)
    rhit = nb.mul(_hits(nb, g, C, react, rft), nb.math('MINIMUM', nb.mul(_peak(nb, C, wsrc, nb.div(rft, fps)), 2.0),
                                                       1.0))
    rfade = nb.math('EXPONENT', nb.div(nb.mul(nb.math('MAXIMUM', nb.sub(ry, near), 0.0), -1.0), g.socket('Fade')))
    rfade = nb.mul(rfade, nb.map_range(ri, nb.mul(K, 0.8), nb.sub(K, 1.0), 1.0, 0.0, interp='SMOOTHSTEP'))
    rglow = nb.mul(nb.mul(nb.madd(rhit, g.socket('HitGlow'), g.socket('Rest')), rfade),
                   nb.mul(g.socket('RingLine'), nb.madd(drop, g.socket('DropGlow'), 1.0)))
    rp = _store_all(nb, rp, nb.clamp(nb.madd(rhit, 0.6, 0.3), 0.0, 1.5), 0.5, a01, rhit)
    rp = nb.store(rp, 'mx_glow', rglow)
    rc = nb.node('GeometryNodePointsToCurves', {'Points': rp, 'Curve Group ID': nb.float_to_int(ri)}).outputs[0]
    rc = nb.node('GeometryNodeSetSplineCyclic', {'Curve': rc, 'Cyclic': True}).outputs[0]
    rprof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 3,
                                                         'Radius': nb.mul(g.socket('Thickness'), 1.6)}).outputs['Curve']
    lines = nb.node('GeometryNodeCurveToMesh', {'Curve': rc, 'Profile Curve': rprof, 'Fill Caps': False}).outputs[0]
    lines = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'},
                    inputs={'Switch': nb.compare('GREATER_THAN', g.socket('RingLine'), 0.0), 'True': lines}).outputs[0]
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': _join(nb, wisps, lines), 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _defaults(g, t)
    return t

# ------------------------------------------------------------------------------------ MX RadarScope
def _lines(nb, pts, gid, weight, cyclic=False):
    """Points -> curves (one a gid, in weight order) -> thin tubes, their width mx_th."""
    cv = nb.node('GeometryNodePointsToCurves', {'Points': pts, 'Curve Group ID': gid, 'Weight': weight}).outputs[0]
    if cyclic:
        cv = nb.node('GeometryNodeSetSplineCyclic', {'Curve': cv, 'Cyclic': True}).outputs[0]
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 3, 'Radius': 1.0}).outputs['Curve']
    return nb.node('GeometryNodeCurveToMesh', {'Curve': cv, 'Profile Curve': prof, 'Scale': nb.named('mx_th'),
                                               'Fill Caps': False}).outputs[0]


def build_radar_scope():
    t = new_tree('MX RadarScope')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum: each bearing its band (lows at the bottom, '
          'mirrored); a band paints blips as loud as it is')
    g.inp('React To', 'MENU', key='React', description='The hits that send a ping racing out from the middle')
    g.inp('Waveform', 'MENU', key='WSource', description='(the pings\' light: the waveform\'s peaks)')
    g.panel('Scope')
    g.inp('Radius', 'FLOAT', 2.4, 0.05, 100.0, subtype='DISTANCE')
    g.inp('Range Rings', 'INT', 4, 0, 16, key='RRings')
    g.inp('Sweeps per Bar', 'FLOAT', 1.0, -8.0, 8.0, key='SweepRate', description='Turns of the sweep each bar')
    g.inp('Afterglow', 'FLOAT', 0.35, 0.01, 1.0, subtype='FACTOR', description='How far round the sweep\'s glow '
          'trails behind it (of a turn)')
    g.inp('Persistence', 'FLOAT', 0.7, 0.02, 4.0, description='How long a blip glows after the sweep paints it (turns)')
    g.inp('Blips', 'INT', 4, 1, 16, description='Blips a bearing at most: the louder its band, the more show')
    g.inp('Bearings', 'INT', 36, 4, 256, description='Bearings round the scope (a band each)')
    g.inp('Blip Size', 'FLOAT', 0.05, 0.001, 2.0, subtype='DISTANCE', key='BlipSize')
    g.inp('Pings', 'INT', 18, 0, 128, description='Rings the pings race out through')
    g.inp('Ping Speed', 'FLOAT', 4.0, 0.1, 100.0, key='PingSpeed', description='How fast a ping races out (m/s)')
    g.inp('Rim Trace', 'FLOAT', 0.16, 0.0, 4.0, key='Rim', description='How far each band\'s level pushes the trace '
          'round the rim out (x the radius)')
    g.panel('Light')
    g.inp('Hit Glow', 'FLOAT', 2.0, 0.0, 50.0, key='HitGlow')
    g.inp('Snare Hits', 'FLOAT', 0.5, 0.0, 4.0, key='Snare')
    g.inp('Rest', 'FLOAT', 0.35, 0.0, 10.0, description='The grid\'s glow')
    g.inp('Band Glow', 'FLOAT', 1.6, 0.0, 20.0, key='BandGlow')
    g.inp('Curve', 'FLOAT', 1.6, 0.25, 8.0)
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Line', 'FLOAT', 0.006, 0.0002, 0.5, subtype='DISTANCE', description='The lines\' width')
    g.inp('Material', 'MATERIAL', description='Veil: lines of light (Green HUD CRT turns it to phosphor)')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    fps, seed = g.socket('FPS'), g.socket('Seed')
    R, lw = g.socket('Radius'), g.socket('Line')
    dropg = nb.madd(_smooth(nb, C, 'ch_drop'), g.socket('DropGlow'), 1.0)
    bar = _smooth(nb, C, 'ch_bar')
    s = nb.mul(bar, g.socket('SweepRate'))                              # (turns of the sweep so far)
    ds = nb.math('MAXIMUM', nb.math('ABSOLUTE', nb.mul(nb.sub(bar, C.chan_at('ch_bar', nb.sub(C.frame, 1.0))),
                                                       g.socket('SweepRate'))), 1e-4)       # (turns a frame)
    sweep_a = nb.madd(nb.math('FRACT', s), -TAU, math.pi / 2.0)          # (clockwise from the top)

    def lvl_at(band, f):
        return nb.math('MINIMUM', nb.math('POWER', nb.math('MAXIMUM', C.spec_at(src, f, band), 0.0),
                                          g.socket('Curve')), 1.3)

    def on_disc(r, a):
        return nb.xyz(nb.mul(r, nb.math('COSINE', a)), 0.0, nb.mul(r, nb.math('SINE', a)))

    def finish(geo, glow, th, val=0.3, kick=0.0, u=0.0):
        geo = _store_all(nb, geo, val, 0.0, u, kick)
        return nb.store(nb.store(geo, 'mx_glow', glow), 'mx_th', th)
    parts = []
    nb.next_col()
    # ---- the grid: range rings, bearing ticks, the cross
    M = 128
    nr = nb.math('MAXIMUM', g.socket('RRings'), 1.0)
    rg = nb.node('GeometryNodePoints', {'Count': _imul(nb, g.socket('RRings'), M), 'Radius': 0.01}).outputs[0]
    ri = nb.math('FLOOR', nb.div(nb.index(), float(M)))
    ra = nb.mul(nb.div(nb.math('FLOORED_MODULO', nb.index(), float(M)), float(M)), TAU)
    rg = nb.node('GeometryNodeSetPosition', {'Geometry': rg, 'Position': on_disc(
        nb.mul(R, nb.div(nb.add(ri, 1.0), nr)), ra)}).outputs[0]
    rg = finish(rg, nb.mul(g.socket('Rest'), dropg), lw)
    parts.append(_lines(nb, rg, nb.float_to_int(ri), nb.math('FLOORED_MODULO', nb.index(), float(M)), cyclic=True))
    tk = nb.node('GeometryNodePoints', {'Count': 72 * 2 + 4 * 2, 'Radius': 0.01}).outputs[0]
    ti = nb.math('FLOOR', nb.div(nb.index(), 2.0))
    te = nb.math('FLOORED_MODULO', nb.index(), 2.0)
    tick = nb.compare('LESS_THAN', ti, 72.0)
    tlong = nb.compare('LESS_THAN', nb.math('FLOORED_MODULO', ti, 9.0), 0.5)
    ta = nb.switch('FLOAT', tick, nb.mul(nb.sub(ti, 72.0), math.pi / 2.0), nb.mul(ti, TAU / 72.0))
    tr = nb.switch('FLOAT', tick, nb.mul(R, nb.mul(te, 1.0)),
                   nb.mul(R, nb.add(1.0, nb.mul(te, nb.switch('FLOAT', tlong, 0.025, 0.06)))))
    tk = nb.node('GeometryNodeSetPosition', {'Geometry': tk, 'Position': on_disc(tr, ta)}).outputs[0]
    tk = finish(tk, nb.mul(nb.mul(g.socket('Rest'), nb.switch('FLOAT', tick, 0.6, 1.2)), dropg), lw)
    parts.append(_lines(nb, tk, nb.float_to_int(ti), te))
    nb.next_col()
    # ---- the sweep: a line from the middle to the rim turning, a fan of fading lines trailing behind it
    F = 56
    sw = nb.node('GeometryNodePoints', {'Count': F * 2, 'Radius': 0.01}).outputs[0]
    fi = nb.math('FLOOR', nb.div(nb.index(), 2.0))
    fe = nb.math('FLOORED_MODULO', nb.index(), 2.0)
    fq = nb.div(fi, float(F - 1))                                       # 0 the sweep .. 1 the end of its glow
    fa = nb.add(sweep_a, nb.mul(nb.mul(fq, g.socket('Afterglow')), nb.mul(TAU, nb.math('SIGN', g.socket('SweepRate')))))
    sw = nb.node('GeometryNodeSetPosition', {'Geometry': sw, 'Position': on_disc(nb.mul(R, fe), fa)}).outputs[0]
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    sg = nb.mul(nb.mul(nb.math('POWER', nb.sub(1.0, fq), 3.0), nb.madd(kick, 0.6, 1.4)), dropg)
    sw = finish(sw, nb.mul(nb.mul(sg, nb.madd(fe, 0.4, 0.8)), nb.switch('FLOAT', nb.compare('LESS_THAN', fi, 0.5),
                                                                         0.55, 2.0)),
                nb.mul(lw, nb.switch('FLOAT', nb.compare('LESS_THAN', fi, 0.5), 0.8, 2.2)), 0.6, kick)
    parts.append(_lines(nb, sw, nb.float_to_int(fi), fe))
    nb.next_col()
    # ---- the blips: each bearing's band painted by the sweep as it passes (as loud as the band was then: more blips,
    # bigger), fading after it; a new place each pass
    NBR = nb.math('MAXIMUM', g.socket('Bearings'), 1.0)
    NBL = g.socket('Blips')
    cnt = _imul(nb, g.socket('Bearings'), NBL)
    bp = nb.node('GeometryNodePoints', {'Count': cnt, 'Radius': 0.01}).outputs[0]
    bi = nb.math('FLOORED_MODULO', nb.index(), NBR)
    bc = nb.math('FLOOR', nb.div(nb.index(), NBR))
    beta = nb.div(nb.add(bi, 0.5), NBR)                                  # (its bearing, turns from the top, clockwise)
    since = nb.math('FRACT', nb.sub(s, beta))                            # (turns since the sweep passed it)
    npass = nb.math('FLOOR', nb.sub(s, beta))
    pf = nb.sub(C.frame, nb.div(since, ds))
    band = _mirror_band(nb, g, nb.add(beta, 0.5))
    lv = lvl_at(band, pf)
    bid = nb.float_to_int(nb.madd(npass, 131.0, nb.madd(bc, 997.0, bi)))
    show = nb.compare('GREATER_THAN', lv, nb.madd(bc, 0.2, 0.08))
    rho = nb.mul(R, _rand(nb, 0.12, 0.95, bid, nb.math('ADD', seed, 5.0)))
    ang = nb.add(nb.madd(beta, -TAU, math.pi / 2.0),
                 nb.mul(_rand(nb, -0.5, 0.5, bid, nb.math('ADD', seed, 6.0)), nb.div(TAU, NBR)))
    bp = nb.node('GeometryNodeSetPosition', {'Geometry': bp, 'Position': on_disc(rho, ang)}).outputs[0]
    fadeb = nb.math('EXPONENT', nb.div(nb.mul(since, -1.0), g.socket('Persistence')))
    bglow = nb.mul(nb.mul(nb.mul(fadeb, nb.madd(lv, g.socket('BandGlow'), 0.2)), show), dropg)
    bsz = nb.mul(nb.mul(g.socket('BlipSize'), nb.madd(lv, 0.8, 0.4)), nb.madd(nb.math('POWER', fadeb, 0.5), 0.6, 0.4))
    bp = _store_all(nb, bp, nb.clamp(lv, 0.0, 1.5), since, nb.div(band, 63.0), 0.0)
    bp = nb.store(nb.store(bp, 'mx_glow', bglow), 'mx_bs', nb.mul(bsz, show))
    blip = nb.node('GeometryNodeMeshCircle', props={'fill_type': 'TRIANGLE_FAN'},
                   inputs={'Vertices': 12, 'Radius': 1.0}).outputs['Mesh']
    blip = nb.node('GeometryNodeTransform', {'Geometry': blip, 'Rotation': (math.pi / 2.0, 0.0, 0.0)}).outputs[0]
    blips = nb.node('GeometryNodeInstanceOnPoints', {'Points': bp, 'Instance': blip,
                                                     'Scale': nb.named('mx_bs')}).outputs[0]
    blips = nb.node('GeometryNodeRealizeInstances', {'Geometry': blips}).outputs[0]
    blips = nb.node('GeometryNodeTransform', {'Geometry': blips, 'Translation': (0.0, -0.002, 0.0)}).outputs[0]
    blips = nb.node('GeometryNodeRemoveAttribute', {'Geometry': blips, 'Name': 'mx_bs'}).outputs[0]
    nb.next_col()
    # ---- the pings: rings out from the middle, each lit by the hit of its moment (a delay line outward)
    P = g.socket('Pings')
    NP = nb.math('MAXIMUM', P, 1.0)
    pp = nb.node('GeometryNodePoints', {'Count': _imul(nb, P, 96), 'Radius': 0.01}).outputs[0]
    pi_ = nb.math('FLOOR', nb.div(nb.index(), 96.0))
    pa = nb.mul(nb.div(nb.math('FLOORED_MODULO', nb.index(), 96.0), 96.0), TAU)
    pr = nb.mul(R, nb.div(nb.add(pi_, 1.0), NP))
    pp = nb.node('GeometryNodeSetPosition', {'Geometry': pp, 'Position': on_disc(pr, pa)}).outputs[0]
    pft = nb.sub(C.frame, nb.mul(nb.div(pr, nb.math('MAXIMUM', g.socket('PingSpeed'), 0.01)), fps))
    phit = nb.mul(_hits(nb, g, C, react, pft), nb.math('MINIMUM', nb.mul(_peak(nb, C, wsrc, nb.div(pft, fps)), 2.0),
                                                       1.0))
    pp = finish(pp, nb.mul(nb.mul(nb.math('POWER', phit, 2.0), g.socket('HitGlow')), dropg), nb.mul(lw, 1.4),
                nb.clamp(phit, 0.0, 1.5), phit)
    parts.append(_lines(nb, pp, nb.float_to_int(pi_), nb.math('FLOORED_MODULO', nb.index(), 96.0), cyclic=True))
    # ---- the rim trace: each band's level pushing the line round the rim out
    T = 256
    rt = nb.node('GeometryNodePoints', {'Count': T, 'Radius': 0.01}).outputs[0]
    ta01 = nb.div(nb.index(), float(T))
    rl = lvl_at(_mirror_band(nb, g, ta01), C.frame)
    rt = nb.node('GeometryNodeSetPosition', {'Geometry': rt, 'Position': on_disc(
        nb.mul(R, nb.madd(rl, g.socket('Rim'), 1.09)), nb.madd(ta01, TAU, -math.pi / 2.0))}).outputs[0]
    rt = finish(rt, nb.mul(nb.madd(rl, g.socket('BandGlow'), nb.mul(g.socket('Rest'), 0.5)), dropg), lw,
                nb.clamp(rl, 0.0, 1.5), 0.0, ta01)
    parts.append(_lines(nb, rt, 0, nb.index(), cyclic=True))
    geo = _join(nb, *parts)
    geo = nb.node('GeometryNodeRemoveAttribute', {'Geometry': geo, 'Name': 'mx_th'}).outputs[0]
    geo = _join(nb, geo, blips)
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _defaults(g, t)
    return t


BUILDERS = {'MX CoronaTunnel': build_corona_tunnel, 'MX RadarScope': build_radar_scope}
for _b in BUILDERS.values():
    _b.version = V34_VERSION
