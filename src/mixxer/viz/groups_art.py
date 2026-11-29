"""Geometry-node visualizers from the artists' techniques (not their scenes). Each reads the baked audio like
groups.py's (MX_DATA_*: plays, scrubs and renders exactly, nothing running at render time) and stores mx_val /
mx_age / mx_u / mx_kick / mx_glow for the surfaces.

  MX Comets   Ducky 3D: the spectrum as concentric rings, a comet running round each one (a saw ramp on the ring's
              angle, seam-free); its tail and brightness follow the ring's band, so only a few rings are hot
  MX Glyphs   CGMatter: the spectrum and its history as a grid of glyphs - ASCII ranked by loudness
              (.:-=+*#%@), the level as a digit, or digits re-rolled on every beat
  MX Sigil    Y2K: the waveform walked as tribal strokes (heading = curl + the waveform + a hook at the tail,
              a crescent profile), mirrored or radial, its history as echoes behind
  MX Thorns   Y2K: the spectrum as a halo of needle thorns (every other one shorter), older halos inside
  MX Candles  XVNI: rows of candles whose flames grow, brighten and flicker with their band

Set pieces for the artists' environments (envs_art.py), same data inputs:

  MX Env Blocks   Ducky 3D's wave blocks: a field of dark blocks rising in rings from the centre on the beat, the
                  risen ones lit, a random few flashing on the snare
  MX Env Embers   XVNI: embers and ash rising through the air, flaring on the kick
"""
import math

from .groups import (REACT_CHANNELS, SPEC_SOURCES, WAVE_SOURCES, Ctx, _finish_tubes, _join, _menu_default,
                     data_inputs)
from .nodes import NB, Iface, new_tree

ART_VERSION = 1
ASCII = '.:-=+*#%@'


def _fract(nb, x):
    return nb.math('FRACT', x)


def _rand(nb, lo, hi, ident, seed, kind='FLOAT'):
    n = nb.node('FunctionNodeRandomValue', props={'data_type': kind})
    ins = [s for s in n.inputs if s.enabled]
    vals = {'Min': lo, 'Max': hi, 'ID': ident, 'Seed': seed}
    for s in ins:
        if s.name in vals and vals[s.name] is not None:
            v = vals[s.name]
            if hasattr(v, 'bl_idname') or hasattr(v, 'is_linked'):
                nb.link(v, s)
            else:
                s.default_value = v
    return n.outputs[[s.enabled for s in n.outputs].index(True)]


def _cols_band(nb, g, c, Bn, cols, mirror):
    """Column index -> band (mirror: lows in the middle, highs at both edges), and u 0..1 across."""
    c_m = nb.sub(nb.math('ABSOLUTE', nb.sub(c, nb.sub(Bn, 0.5))), 0.5)
    band_c = nb.switch('FLOAT', mirror, c, c_m)
    bandf = nb.mul(band_c, nb.div(nb.sub(g.socket('Bands'), 1.0), nb.math('MAXIMUM', nb.sub(Bn, 1.0), 1.0)))
    uc = nb.div(c, nb.math('MAXIMUM', nb.sub(cols, 1.0), 1.0))
    return bandf, uc


def _store_all(nb, geo, val, age, u, kick):
    geo = nb.store(geo, 'mx_val', val)
    geo = nb.store(geo, 'mx_age', age)
    geo = nb.store(geo, 'mx_u', u)
    return nb.store(geo, 'mx_kick', kick)


def _rot_z(nb, vec, angle):
    rot = nb.node('FunctionNodeAxisAngleToRotation', {'Axis': (0.0, 0.0, 1.0), 'Angle': angle})
    return nb.out(nb.node('FunctionNodeRotateVector', {'Vector': vec, 'Rotation': rot.outputs[0]}))


def _rot_y(nb, vec, angle):
    rot = nb.node('FunctionNodeAxisAngleToRotation', {'Axis': (0.0, 1.0, 0.0), 'Angle': angle})
    return nb.out(nb.node('FunctionNodeRotateVector', {'Vector': vec, 'Rotation': rot.outputs[0]}))


# ------------------------------------------------------------------------------------ MX Comets (Ducky 3D)
def build_comets():
    t = new_tree('MX Comets')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source')
    g.inp('React To', 'MENU', key='React')
    g.panel('Rings')
    g.inp('Rings', 'INT', 28, 2, 96, description='One ring per band: lows inside, highs outside')
    g.inp('Inner Radius', 'FLOAT', 1.1, 0.0, 50.0, subtype='DISTANCE', key='Inner')
    g.inp('Spacing', 'FLOAT', 0.11, 0.0, 5.0, subtype='DISTANCE')
    g.inp('Points', 'INT', 160, 16, 1024, description='Points round each ring')
    g.inp('Curve', 'FLOAT', 1.4, 0.25, 6.0, description='Shapes the levels: higher = only peaks light up')
    g.panel('Comets')
    g.inp('Speed (turns per bar)', 'FLOAT', 0.5, -8.0, 8.0, key='Speed')
    g.inp('Comets per Ring', 'INT', 1, 1, 6, key='Per')
    g.inp('Length', 'FLOAT', 0.32, 0.01, 1.0, subtype='FACTOR', description='Longest tail (share of the ring)')
    g.inp('Tail by Level', 'FLOAT', 0.75, 0.0, 1.0, subtype='FACTOR', key='TailLvl',
          description='How much the band\'s level sets the tail: 0 = always the full length')
    g.panel('Look')
    g.inp('Thickness', 'FLOAT', 0.012, 0.0, 1.0, subtype='DISTANCE')
    g.inp('Head Swell', 'FLOAT', 1.6, 0.0, 10.0, key='Swell', description='The comet\'s head is thicker')
    g.inp('Tube Sides', 'INT', 4, 3, 16, key='Sides')
    g.inp('Material', 'MATERIAL')
    g.panel('Motion')
    g.inp('Kick Pulse', 'FLOAT', 0.06, 0.0, 3.0, key='Kick')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.0, -8.0, 8.0, key='Spin')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    P, R = g.socket('Points'), g.socket('Rings')
    nb.next_col()
    count = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY'})
    nb.set(count, 0, P)
    nb.set(count, 1, R)
    idx = nb.index()
    i = nb.math('FLOORED_MODULO', idx, P)
    k = nb.math('FLOOR', nb.div(idx, P))
    ki = nb.float_to_int(k)
    u = nb.div(i, nb.math('MAXIMUM', P, 1.0))
    band = nb.mul(nb.div(k, nb.math('MAXIMUM', nb.sub(R, 1.0), 1.0)), nb.sub(g.socket('Bands'), 1.0))
    lvl = C.spec_at(src, C.frame, band)
    lvl = nb.math('POWER', nb.math('MAXIMUM', lvl, 0.0), g.socket('Curve'))
    kick = C.chan_at_s(react, C.frame)
    bars = C.chan_at('ch_bar', C.frame)            # the song's bars (its tempo map, odd meters too)
    nb.next_col()
    ph0 = _rand(nb, 0.0, 1.0, ki, 11)
    spd = _rand(nb, 0.7, 1.3, ki, 23)
    dirn = nb.madd(nb.math('FLOORED_MODULO', k, 2.0), 2.0, -1.0)
    phase = _fract(nb, nb.add(ph0, nb.mul(nb.mul(nb.mul(bars, g.socket('Speed')), spd), dirn)))
    d = _fract(nb, nb.mul(nb.sub(phase, u), g.socket('Per')))              # 0 at the head, growing behind it
    tl = g.socket('TailLvl')
    L = nb.mul(g.socket('Length'), nb.madd(tl, nb.sub(nb.math('MINIMUM', lvl, 1.0), 1.0), 1.0))
    L = nb.math('MAXIMUM', L, 0.015)
    comet = nb.clamp(nb.sub(1.0, nb.div(d, L)), 0.0, 1.0)
    comet = nb.mul(comet, comet)
    nb.next_col()
    r = nb.mul(nb.madd(k, g.socket('Spacing'), g.socket('Inner')), nb.madd(g.socket('Kick'), kick, 1.0))
    spin = nb.mul(nb.mul(g.socket('Spin'), bars), 2 * math.pi)
    th = nb.add(nb.mul(u, 2 * math.pi), spin)
    pos = nb.xyz(nb.mul(r, nb.math('COSINE', th)), nb.mul(r, nb.math('SINE', th)), 0.0)
    pts = nb.node('GeometryNodePoints', {'Count': count.outputs[0], 'Position': pos, 'Radius': 0.01})
    val = nb.mul(comet, nb.madd(lvl, 1.0, 0.18))
    geo = _store_all(nb, pts.outputs[0], nb.madd(nb.mul(kick, comet), 0.2, val), 0.0, u, kick)
    thick = nb.mul(g.socket('Thickness'), nb.madd(nb.mul(comet, nb.madd(lvl, 1.0, 0.3)), g.socket('Swell'), 0.4))
    geo = nb.store(geo, 'mx_th', thick)
    nb.next_col()
    p2c = nb.node('GeometryNodePointsToCurves', {'Points': geo, 'Curve Group ID': ki, 'Weight': i})
    tubes = _finish_tubes(nb, g, p2c.outputs[0], nb.named('mx_th'), g.socket('Sides'), True)
    nb.link(tubes, g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = ART_VERSION
    return t


# ------------------------------------------------------------------------------------ MX Glyphs (CGMatter)
def _glyph_set(nb, chars, size=1.0):
    """One instance per character (in order): String to Curves -> Realize -> Fill Curve -> centred."""
    g2i = nb.node('GeometryNodeGeometryToInstance')
    for ch in reversed(chars):           # (a multi-input socket stacks its links newest first)
        s2c = nb.node('GeometryNodeStringToCurves', {'String': ch, 'Size': size})
        rl = nb.node('GeometryNodeRealizeInstances', {'Geometry': s2c.outputs['Curve Instances']})
        fill = nb.node('GeometryNodeFillCurve', {'Curve': rl.outputs[0]})
        try:
            fill.inputs['Mode'].default_value = 'N-gons'
        except Exception:
            pass
        tr = nb.node('GeometryNodeTransform', {'Geometry': fill.outputs[0],
                                                'Translation': (-0.29 * size, -0.34 * size, 0.0)})
        nb.link(tr.outputs[0], g2i.inputs[0])
    return g2i.outputs[0]


def build_glyphs():
    t = new_tree('MX Glyphs')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source')
    g.inp('React To', 'MENU', key='React')
    g.panel('Glyphs')
    g.inp('Mode', 'MENU', key='Mode', description='ASCII: characters ranked by loudness. Digits: the level as a '
          'digit. Random Digits: digits re-rolled on every beat, the level their size and glow')
    g.inp('Columns', 'INT', 32, 2, 64, description='Frequency bands used (low to high)')
    g.inp('Mirror', 'BOOL', True, description='Symmetric: lows in the middle, highs at both edges')
    g.inp('Rows', 'INT', 20, 1, 120, description='History rows')
    g.inp('Row Step (frames)', 'FLOAT', 2.0, 0.05, 120.0, key='Step')
    g.inp('Cell Size', 'FLOAT', 0.3, 0.01, 10.0, subtype='DISTANCE', key='Cell')
    g.inp('Glyph Scale', 'FLOAT', 0.92, 0.05, 3.0, key='GScale')
    g.inp('Swell', 'FLOAT', 0.45, 0.0, 1.0, subtype='FACTOR', description='Loud cells grow')
    g.inp('Curve', 'FLOAT', 1.3, 0.25, 6.0)
    g.inp('Threshold', 'FLOAT', 0.05, 0.0, 1.0, subtype='FACTOR', description='Quieter cells stay empty')
    g.inp('Direction', 'MENU', key='Dir', description='Up: a wall, the newest row at the bottom. Back: a floor, '
          'the newest row in front')
    g.inp('Material', 'MATERIAL')
    g.panel('Motion')
    g.inp('Kick Pulse', 'FLOAT', 0.15, 0.0, 3.0, key='Kick')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    mode = nb.menu_switch(g.socket('Mode'), [('ASCII', 0), ('Digits', 1), ('Random Digits', 2)], data_type='INT')
    dirm = nb.menu_switch(g.socket('Dir'), [('Up', 0), ('Back', 1)], data_type='INT')
    Bn, mirror, Kr = g.socket('Columns'), g.socket('Mirror'), g.socket('Rows')
    cols = nb.out(nb.node('GeometryNodeSwitch', props={'input_type': 'INT'},
                          inputs={'Switch': mirror, 'False': Bn, 'True': nb.mul(Bn, 2.0)}))
    nb.next_col()
    count = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY'})
    nb.set(count, 0, cols)
    nb.set(count, 1, Kr)
    idx = nb.index()
    c = nb.math('FLOORED_MODULO', idx, cols)
    k = nb.math('FLOOR', nb.div(idx, cols))
    bandf, uc = _cols_band(nb, g, c, Bn, cols, mirror)
    age = nb.div(k, nb.math('MAXIMUM', nb.sub(Kr, 1.0), 1.0))
    f_k = nb.sub(C.frame, nb.mul(k, g.socket('Step')))
    lvl = C.spec_at(src, f_k, bandf)
    lvl = nb.math('POWER', nb.math('MAXIMUM', lvl, 0.0), g.socket('Curve'))
    kick = C.chan_at_s(react, f_k)
    beat = C.chan_at('ch_beat', f_k)
    nb.next_col()
    l1 = nb.clamp(lvl, 0.0, 0.999)
    rank = nb.float_to_int(nb.mul(l1, float(len(ASCII))), 'FLOOR')
    digit = nb.float_to_int(nb.mul(l1, 10.0), 'FLOOR')
    rdig = _rand(nb, 0, 9, idx, nb.float_to_int(beat, 'FLOOR'), kind='INT')
    pick = nb.index_switch(mode, [rank, nb.add(digit, float(len(ASCII))), nb.add(rdig, float(len(ASCII)))],
                           data_type='INT')
    cell = g.socket('Cell')
    x = nb.mul(nb.sub(c, nb.mul(nb.sub(cols, 1.0), 0.5)), cell)
    rowd = nb.mul(k, cell)
    p_up = nb.xyz(x, 0.0, rowd)
    p_back = nb.xyz(x, rowd, 0.0)
    pos = nb.index_switch(dirm, [p_up, p_back], data_type='VECTOR')
    pts = nb.node('GeometryNodePoints', {'Count': count.outputs[0], 'Position': pos, 'Radius': 0.01})
    geo = _store_all(nb, pts.outputs[0], nb.madd(kick, 0.25, lvl), age, uc, kick)
    nb.next_col()
    glyphs = _glyph_set(nb, list(ASCII) + [str(d_) for d_ in range(10)])
    sw = g.socket('Swell')
    sc_ = nb.mul(nb.mul(cell, g.socket('GScale')),
                 nb.mul(nb.madd(sw, nb.sub(nb.math('MINIMUM', nb.mul(lvl, 1.6), 1.0), 1.0), 1.0),
                        nb.madd(g.socket('Kick'), kick, 1.0)))
    rot_up = nb.node('FunctionNodeEulerToRotation', {'Euler': (math.pi / 2, 0.0, 0.0)})
    rot_back = nb.node('FunctionNodeEulerToRotation', {'Euler': (0.0, 0.0, 0.0)})
    rot = nb.index_switch(dirm, [rot_up.outputs[0], rot_back.outputs[0]], data_type='ROTATION')
    show = nb.compare('GREATER_THAN', lvl, g.socket('Threshold'))
    iop = nb.node('GeometryNodeInstanceOnPoints', {'Points': geo, 'Selection': show, 'Instance': glyphs,
                                                   'Pick Instance': True, 'Instance Index': pick,
                                                   'Rotation': rot, 'Scale': nb.xyz(sc_, sc_, sc_)})
    real = nb.node('GeometryNodeRealizeInstances', {'Geometry': iop.outputs[0]})
    gl = nb.store(real.outputs[0], 'mx_glow', 1.0)
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': gl, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'Mode', 'ASCII')
    _menu_default(g, 'Dir', 'Up')
    t['mx_version'] = ART_VERSION
    return t


# ------------------------------------------------------------------------------------ MX Sigil (Y2K)
def build_sigil():
    t = new_tree('MX Sigil')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source')
    g.inp('React To', 'MENU', key='React')
    g.panel('Strokes')
    g.inp('Symmetry', 'MENU', key='Sym', description='Mirror: left and right. Radial: copies turned round the '
          'centre')
    g.inp('Strokes', 'INT', 5, 1, 16)
    g.inp('Points', 'INT', 48, 8, 256, description='Points along each stroke')
    g.inp('Span', 'FLOAT', 1.8, 0.0, 50.0, subtype='DISTANCE', description='How far apart the strokes start')
    g.inp('Length', 'FLOAT', 2.2, 0.0, 50.0, subtype='DISTANCE')
    g.inp('Curl', 'FLOAT', 80.0, -720.0, 720.0, description='Degrees each stroke turns along its length')
    g.inp('Hook', 'FLOAT', 70.0, -360.0, 360.0, description='Degrees the tail hooks back against the curl')
    g.inp('Waveform Bend', 'FLOAT', 120.0, 0.0, 720.0, key='Bend',
          description='Degrees the waveform bends the strokes (loud = more)')
    g.inp('Window (ms)', 'FLOAT', 160.0, 1.0, 3000.0, key='Window')
    g.inp('Smoothing (ms)', 'FLOAT', 2.0, 0.0, 50.0, key='Smooth')
    g.inp('Seed', 'INT', 7, 0, 100000)
    g.panel('Echoes')
    g.inp('Echoes', 'INT', 3, 1, 32, description='Earlier frames of the sigil behind it')
    g.inp('Echo Step (frames)', 'FLOAT', 2.0, 0.05, 120.0, key='Step')
    g.inp('Echo Spacing', 'FLOAT', 0.35, -20.0, 20.0, subtype='DISTANCE', key='Spacing')
    g.inp('Echo Fade', 'FLOAT', 0.8, 0.0, 1.0, subtype='FACTOR', key='Fade')
    g.panel('Look')
    g.inp('Thickness', 'FLOAT', 0.05, 0.0, 5.0, subtype='DISTANCE', description='Widest part of a stroke')
    g.inp('Thickness by Level', 'FLOAT', 0.3, 0.0, 4.0, key='ThickLvl')
    g.inp('Tube Sides', 'INT', 10, 3, 32, key='Sides')
    g.inp('Material', 'MATERIAL')
    g.panel('Motion')
    g.inp('Kick Pulse', 'FLOAT', 0.12, 0.0, 3.0, key='Kick')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.0, -8.0, 8.0, key='Spin')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), WAVE_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    copies = nb.menu_switch(g.socket('Sym'), [('Mirror', 2), ('Radial 3', 3), ('Radial 4', 4), ('Radial 6', 6),
                                              ('None', 1)], data_type='INT')
    is_mirror = nb.compare('EQUAL', copies, 2, data_type='INT')
    N, S, K = g.socket('Points'), g.socket('Strokes'), g.socket('Echoes')
    nb.next_col()
    per_copy = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY'})
    nb.set(per_copy, 0, N)
    nb.set(per_copy, 1, S)
    per_echo = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY'})
    nb.set(per_echo, 0, per_copy.outputs[0])
    nb.set(per_echo, 1, copies)
    count = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY'})
    nb.set(count, 0, per_echo.outputs[0])
    nb.set(count, 1, K)
    idx = nb.index()
    j = nb.math('FLOORED_MODULO', idx, N)                                   # point along the stroke
    s = nb.math('FLOORED_MODULO', nb.math('FLOOR', nb.div(idx, N)), S)      # stroke
    m = nb.math('FLOORED_MODULO', nb.math('FLOOR', nb.div(idx, per_copy.outputs[0])), copies)  # copy
    e = nb.math('FLOOR', nb.div(idx, per_echo.outputs[0]))                 # echo
    tt = nb.div(j, nb.math('MAXIMUM', nb.sub(N, 1.0), 1.0))
    si = nb.float_to_int(s)
    seed = g.socket('Seed')
    a0 = _rand(nb, -70.0, 70.0, si, seed)
    lenf = _rand(nb, 0.55, 1.05, si, nb.add(seed, 3.0))
    curlf = _rand(nb, 0.6, 1.25, si, nb.add(seed, 5.0))
    sgn = nb.madd(nb.math('FLOORED_MODULO', s, 2.0), 2.0, -1.0)
    nb.next_col()
    fps = g.socket('FPS')
    f_e = nb.sub(C.frame, nb.mul(e, g.socket('Step')))
    # each stroke reads its own slice of the window, along its length
    tw = nb.sub(nb.div(f_e, fps), nb.mul(nb.div(g.socket('Window'), 1000.0),
                                         nb.sub(1.0, nb.div(nb.add(s, tt), nb.math('MAXIMUM', S, 1.0)))))
    sm = nb.div(g.socket('Smooth'), 2000.0)
    taps = [C.wave_at(src, nb.madd(sm, float(o), tw)) for o in (-2, -1, 0, 1, 2)]
    acc = taps[0]
    for tp_ in taps[1:]:
        acc = nb.add(acc, tp_)
    w = nb.mul(acc, 0.2)
    kick = C.chan_at_s(react, f_e)
    bars = C.chan_at('ch_bar', f_e)
    hook = nb.math('MAXIMUM', nb.div(nb.sub(tt, 0.62), 0.38), 0.0)
    hook = nb.mul(hook, hook)
    deg = math.pi / 180.0
    head = nb.mul(nb.add(nb.add(nb.add(a0, nb.mul(nb.mul(nb.mul(g.socket('Curl'), curlf), sgn), tt)),
                                nb.mul(nb.mul(w, g.socket('Bend')), nb.math('SINE', nb.mul(tt, math.pi)))),
                         nb.mul(nb.mul(nb.mul(g.socket('Hook'), sgn), -1.0), hook)), deg)
    step = nb.div(nb.mul(g.socket('Length'), lenf), nb.math('MAXIMUM', nb.sub(N, 1.0), 1.0))
    sv = nb.xyz(nb.mul(nb.math('COSINE', head), step), 0.0, nb.mul(nb.math('SINE', head), step))
    stroke_id = nb.float_to_int(nb.madd(nb.madd(e, copies, m), S, s))
    accn = nb.node('GeometryNodeAccumulateField', props={'data_type': 'FLOAT_VECTOR', 'domain': 'POINT'})
    vin = next(x for x in accn.inputs if x.enabled and x.name == 'Value')
    nb.link(sv, vin)
    nb.link(stroke_id, next(x for x in accn.inputs if x.name == 'Group ID'))
    walk = next(x for x in accn.outputs if x.enabled and x.name == 'Trailing')
    nb.next_col()
    root_z = nb.mul(nb.sub(nb.div(s, nb.math('MAXIMUM', nb.sub(S, 1.0), 1.0)), 0.5), nb.mul(g.socket('Span'), 0.9))
    root_x = nb.mul(nb.math('ABSOLUTE', root_z), 0.18)
    local = nb.vmath('ADD', walk, nb.xyz(root_x, 0.0, root_z))
    lx, ly, lz = nb.sep(local)
    sc = nb.madd(g.socket('Kick'), kick, 1.0)
    # mirror: copy 1 is the left half; radial: copy m turned by 2 pi m / copies
    mir = nb.xyz(nb.mul(lx, nb.madd(m, -2.0, 1.0)), ly, lz)
    rad = _rot_y(nb, local, nb.div(nb.mul(m, 2 * math.pi), nb.math('MAXIMUM', copies, 1.0)))
    p = nb.switch('VECTOR', is_mirror, rad, mir)
    spin = nb.mul(nb.mul(g.socket('Spin'), bars), 2 * math.pi)
    p = _rot_y(nb, nb.vmath('SCALE', p, scale=sc), spin)
    p = nb.vmath('ADD', p, nb.xyz(0.0, nb.mul(e, g.socket('Spacing')), 0.0))
    # (the walk is an Accumulate Field: it needs a geometry to accumulate over, so the points are made first and
    # placed by Set Position - inside the Points node it would read nothing)
    pts0 = nb.node('GeometryNodePoints', {'Count': count.outputs[0], 'Radius': 0.01})
    pts = nb.node('GeometryNodeSetPosition', {'Geometry': pts0.outputs[0], 'Position': p})
    age = nb.div(e, nb.math('MAXIMUM', nb.sub(K, 1.0), 1.0))
    aw = nb.math('ABSOLUTE', w)
    geo = _store_all(nb, pts.outputs[0], nb.madd(kick, 0.3, nb.mul(aw, 2.2)), age, tt, kick)
    # the crescent profile: 1.25 sin(pi t)^0.75 (1 - 0.35 t), fuller where the waveform is loud
    prof = nb.mul(nb.mul(nb.math('POWER', nb.math('MAXIMUM', nb.math('SINE', nb.mul(tt, math.pi)), 0.0), 0.75),
                         nb.madd(tt, -0.35, 1.0)), 1.25)
    th = nb.mul(nb.mul(nb.mul(g.socket('Thickness'), prof), nb.madd(nb.mul(aw, 3.0), g.socket('ThickLvl'), 1.0)),
                nb.sub(1.0, nb.mul(g.socket('Fade'), age)))
    geo = nb.store(geo, 'mx_th', nb.math('MAXIMUM', th, 0.0005))
    nb.next_col()
    p2c = nb.node('GeometryNodePointsToCurves', {'Points': geo, 'Curve Group ID': stroke_id, 'Weight': j})
    tubes = _finish_tubes(nb, g, p2c.outputs[0], nb.named('mx_th'), g.socket('Sides'))
    nb.link(tubes, g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'Sym', 'Mirror')
    t['mx_version'] = ART_VERSION
    return t


# ------------------------------------------------------------------------------------ MX Thorns (Y2K)
def build_thorns():
    t = new_tree('MX Thorns')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source')
    g.inp('React To', 'MENU', key='React')
    g.panel('Halo')
    g.inp('Thorns', 'INT', 36, 4, 256, description='Thorns round the halo')
    g.inp('Mirror', 'BOOL', True, description='Lows at the top and the bottom, the highs at the sides, '
          'mirrored left and right')
    g.inp('Radius', 'FLOAT', 1.7, 0.0, 50.0, subtype='DISTANCE')
    g.inp('Length', 'FLOAT', 1.6, 0.0, 50.0, subtype='DISTANCE')
    g.inp('Alternate', 'FLOAT', 0.45, 0.0, 1.0, subtype='FACTOR', description='Every other thorn this much as long')
    g.inp('Width', 'FLOAT', 0.07, 0.0, 5.0, subtype='DISTANCE')
    g.inp('Curve', 'FLOAT', 1.5, 0.25, 6.0)
    g.inp('Splay', 'FLOAT', 0.0, -80.0, 80.0, description='Degrees the thorns lean out of the halo\'s plane')
    g.panel('History')
    g.inp('Rings', 'INT', 4, 1, 32, description='Older halos inside, smaller and dimmer')
    g.inp('Ring Step (frames)', 'FLOAT', 3.0, 0.05, 120.0, key='Step')
    g.inp('Shrink', 'FLOAT', 0.12, 0.0, 0.5, subtype='FACTOR', description='Each older halo this much smaller')
    g.panel('Look')
    g.inp('Sides', 'INT', 8, 3, 32, key='Sides')
    g.inp('Material', 'MATERIAL')
    g.panel('Motion')
    g.inp('Kick Pulse', 'FLOAT', 0.1, 0.0, 3.0, key='Kick')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.0, -8.0, 8.0, key='Spin')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    T, Kr = g.socket('Thorns'), g.socket('Rings')
    nb.next_col()
    count = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY'})
    nb.set(count, 0, T)
    nb.set(count, 1, Kr)
    idx = nb.index()
    c = nb.math('FLOORED_MODULO', idx, T)
    k = nb.math('FLOOR', nb.div(idx, T))
    uc = nb.div(c, nb.math('MAXIMUM', T, 1.0))
    # mirror: the band follows the height round the halo (lows top and bottom); else round the whole halo
    th0 = nb.mul(uc, 2 * math.pi)
    b_m = nb.math('ABSOLUTE', nb.math('COSINE', th0))
    b_m = nb.sub(1.0, b_m)
    bnorm = nb.switch('FLOAT', g.socket('Mirror'), uc, b_m)
    band = nb.mul(bnorm, nb.sub(g.socket('Bands'), 1.0))
    f_k = nb.sub(C.frame, nb.mul(k, g.socket('Step')))
    lvl = C.spec_at(src, f_k, band)
    lvl = nb.math('POWER', nb.math('MAXIMUM', lvl, 0.0), g.socket('Curve'))
    kick = C.chan_at_s(react, f_k)
    bars = C.chan_at('ch_bar', f_k)
    nb.next_col()
    alt = nb.switch('FLOAT', nb.compare('EQUAL', nb.math('FLOORED_MODULO', c, 2.0), 1.0), 1.0,
                    g.socket('Alternate'))
    ring = nb.math('MAXIMUM', nb.sub(1.0, nb.mul(k, g.socket('Shrink'))), 0.05)
    sc = nb.madd(g.socket('Kick'), kick, 1.0)
    spin = nb.mul(nb.mul(g.socket('Spin'), bars), 2 * math.pi)
    th = nb.add(nb.add(th0, spin), math.pi / 2)
    R = nb.mul(nb.mul(g.socket('Radius'), ring), sc)
    pos = nb.xyz(nb.mul(R, nb.math('COSINE', th)), nb.mul(k, 0.04), nb.mul(R, nb.math('SINE', th)))
    spl = nb.mul(g.socket('Splay'), math.pi / 180.0)
    dirv = nb.xyz(nb.mul(nb.math('COSINE', th), nb.math('COSINE', spl)), nb.mul(nb.math('SINE', spl), -1.0),
                  nb.mul(nb.math('SINE', th), nb.math('COSINE', spl)))
    al = nb.node('FunctionNodeAlignRotationToVector', props={'axis': 'Z'}, inputs={'Vector': dirv})
    h = nb.mul(nb.mul(nb.mul(g.socket('Length'), alt), nb.madd(lvl, 1.0, 0.06)), ring)
    wdt = nb.mul(nb.mul(g.socket('Width'), nb.madd(lvl, 0.6, 0.6)), ring)
    pts = nb.node('GeometryNodePoints', {'Count': count.outputs[0], 'Position': pos, 'Radius': 0.01})
    age = nb.div(k, nb.math('MAXIMUM', nb.sub(Kr, 1.0), 1.0))
    geo = _store_all(nb, pts.outputs[0], nb.madd(kick, 0.3, lvl), age, uc, kick)
    nb.next_col()
    cone = nb.node('GeometryNodeMeshCone', {'Vertices': g.socket('Sides'), 'Radius Top': 0.0,
                                            'Radius Bottom': 1.0, 'Depth': 1.0})
    shift = nb.node('GeometryNodeTransform', {'Geometry': cone.outputs['Mesh'], 'Translation': (0.0, 0.0, 0.5)})
    _, _, cz = nb.sep(nb.position())
    tipg = nb.store(shift.outputs[0], 'mx_glow', nb.math('POWER', nb.clamp(cz, 0.0, 1.0), 2.0))
    iop = nb.node('GeometryNodeInstanceOnPoints', {'Points': geo, 'Instance': tipg, 'Rotation': nb.out(al),
                                                   'Scale': nb.xyz(wdt, wdt, nb.math('MAXIMUM', h, 0.004))})
    real = nb.node('GeometryNodeRealizeInstances', {'Geometry': iop.outputs[0]})
    sm = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': real.outputs[0], 'Shade Smooth': True})
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': sm.outputs[0], 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = ART_VERSION
    return t


# ------------------------------------------------------------------------------------ MX Candles (XVNI)
def build_candles():
    t = new_tree('MX Candles')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source')
    g.inp('React To', 'MENU', key='React')
    g.panel('Candles')
    g.inp('Columns', 'INT', 14, 1, 64, description='Candles in a row: one band each')
    g.inp('Mirror', 'BOOL', True, description='Symmetric: lows in the middle, highs at both ends')
    g.inp('Rows', 'INT', 3, 1, 12, description='Rows stepping back and up like ledges')
    g.inp('Spacing', 'FLOAT', 0.5, 0.0, 10.0, subtype='DISTANCE')
    g.inp('Row Spacing', 'FLOAT', 0.75, 0.0, 10.0, subtype='DISTANCE', key='RowSp')
    g.inp('Row Rise', 'FLOAT', 0.45, -10.0, 10.0, subtype='DISTANCE', key='Rise')
    g.inp('Candle Height', 'FLOAT', 0.55, 0.0, 10.0, subtype='DISTANCE', key='CH')
    g.inp('Height Variation', 'FLOAT', 0.55, 0.0, 1.0, subtype='FACTOR', key='HVar')
    g.inp('Candle Radius', 'FLOAT', 0.06, 0.0, 2.0, subtype='DISTANCE', key='CR')
    g.inp('Curve', 'FLOAT', 1.2, 0.25, 6.0)
    g.panel('Flames')
    g.inp('Flame Size', 'FLOAT', 0.2, 0.0, 5.0, subtype='DISTANCE', key='FS')
    g.inp('Flame by Level', 'FLOAT', 1.4, 0.0, 6.0, key='FLvl', description='How much the band grows the flame')
    g.inp('Flicker', 'FLOAT', 0.3, 0.0, 1.0, subtype='FACTOR')
    g.inp('Row Delay (frames)', 'FLOAT', 1.5, 0.0, 60.0, key='Step', description='Rows further back sing a '
          'little later')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The flames')
    g.inp('Wax Material', 'MATERIAL', key='Wax')
    g.panel('Motion')
    g.inp('Kick Pulse', 'FLOAT', 0.35, 0.0, 3.0, key='Kick')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    Bn, mirror, Kr = g.socket('Columns'), g.socket('Mirror'), g.socket('Rows')
    cols = nb.out(nb.node('GeometryNodeSwitch', props={'input_type': 'INT'},
                          inputs={'Switch': mirror, 'False': Bn, 'True': nb.mul(Bn, 2.0)}))
    nb.next_col()
    count = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY'})
    nb.set(count, 0, cols)
    nb.set(count, 1, Kr)
    idx = nb.index()
    c = nb.math('FLOORED_MODULO', idx, cols)
    k = nb.math('FLOOR', nb.div(idx, cols))
    bandf, uc = _cols_band(nb, g, c, Bn, cols, mirror)
    f_k = nb.sub(C.frame, nb.mul(k, g.socket('Step')))
    lvl = C.spec_at(src, f_k, bandf)
    lvl = nb.math('POWER', nb.math('MAXIMUM', lvl, 0.0), g.socket('Curve'))
    kick = C.chan_at_s(react, f_k)
    nb.next_col()
    r1 = _rand(nb, 0.0, 1.0, idx, 31)
    r2 = _rand(nb, -0.5, 0.5, idx, 37)
    r3 = _rand(nb, -0.5, 0.5, idx, 41)
    hgt = nb.mul(g.socket('CH'), nb.madd(nb.mul(r1, -1.0), g.socket('HVar'), 1.0))
    sp = g.socket('Spacing')
    x = nb.add(nb.mul(nb.sub(c, nb.mul(nb.sub(cols, 1.0), 0.5)), sp), nb.mul(r2, nb.mul(sp, 0.35)))
    y = nb.add(nb.mul(k, g.socket('RowSp')), nb.mul(r3, nb.mul(g.socket('RowSp'), 0.25)))
    z = nb.mul(k, g.socket('Rise'))
    base = nb.xyz(x, y, z)
    pts = nb.node('GeometryNodePoints', {'Count': count.outputs[0], 'Position': base, 'Radius': 0.01})
    age = nb.div(k, nb.math('MAXIMUM', nb.sub(Kr, 1.0), 1.0))
    geo = _store_all(nb, pts.outputs[0], nb.madd(kick, 0.45, lvl), age, uc, kick)
    # wax: a cylinder from the ledge up to the candle's height
    cyl = nb.node('GeometryNodeMeshCylinder', {'Vertices': 10, 'Radius': 1.0, 'Depth': 1.0})
    cyl_t = nb.node('GeometryNodeTransform', {'Geometry': cyl.outputs['Mesh'], 'Translation': (0.0, 0.0, 0.5)})
    cr = g.socket('CR')
    wax_i = nb.node('GeometryNodeInstanceOnPoints', {'Points': geo, 'Instance': cyl_t.outputs[0],
                                                     'Scale': nb.xyz(cr, cr, hgt)})
    wax = nb.node('GeometryNodeRealizeInstances', {'Geometry': wax_i.outputs[0]})
    wax = nb.store(wax.outputs[0], 'mx_glow', 0.0)
    wax_m = nb.node('GeometryNodeSetMaterial', {'Geometry': wax, 'Material': g.socket('Wax')})
    nb.next_col()
    # flame: a teardrop (an icosphere pulled up and narrowed at the top) sitting on the wick
    ico = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 0.5, 'Subdivisions': 2})
    ppos = nb.position()
    fx, fy, fz = nb.sep(ppos)
    narrow = nb.madd(nb.clamp(nb.add(fz, 0.5), 0.0, 1.0), -0.75, 1.0)
    tear = nb.xyz(nb.mul(fx, narrow), nb.mul(fy, narrow), nb.add(nb.mul(fz, 2.0), 1.0))
    tdrop = nb.node('GeometryNodeSetPosition', {'Geometry': ico.outputs['Mesh'], 'Position': tear})
    _, _, tz = nb.sep(nb.position())           # (read on the teardrop: its z runs 0 .. 2)
    tdrop_g = nb.store(tdrop.outputs[0], 'mx_glow', nb.map_range(tz, 0.0, 2.0, 1.5, 0.55))
    fl_t = nb.div(C.frame, 5.0)
    nz = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '2D'},
                 inputs={'Vector': nb.xyz(fl_t, nb.mul(r1, 37.0), 0.0), 'Scale': 1.0, 'Detail': 1.0})
    flick = nb.madd(nb.sub(nb.out(nz, 'Factor'), 0.5), nb.mul(g.socket('Flicker'), 2.0), 1.0)
    fsz = nb.mul(nb.mul(g.socket('FS'), nb.madd(nb.math('MINIMUM', lvl, 1.4), g.socket('FLvl'), 0.25)),
                 nb.mul(flick, nb.madd(g.socket('Kick'), kick, 1.0)))
    fsz = nb.math('MAXIMUM', fsz, 0.0)
    fpts = nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Offset': nb.xyz(0.0, 0.0, hgt)})
    fl_i = nb.node('GeometryNodeInstanceOnPoints', {'Points': fpts.outputs[0], 'Instance': tdrop_g,
                                                    'Scale': nb.xyz(nb.mul(fsz, 0.42), nb.mul(fsz, 0.42),
                                                                    nb.mul(fsz, 0.5))})
    fl = nb.node('GeometryNodeRealizeInstances', {'Geometry': fl_i.outputs[0]})
    flsm = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': fl.outputs[0], 'Shade Smooth': True})
    fl_m = nb.node('GeometryNodeSetMaterial', {'Geometry': flsm.outputs[0], 'Material': g.socket('Material')})
    nb.link(_join(nb, wax_m.outputs[0], fl_m.outputs[0]), g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = ART_VERSION
    return t


# ------------------------------------------------------------------------------------ MX Env Blocks (Ducky 3D)
def build_env_blocks():
    t = new_tree('MX Env Blocks')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Field')
    g.inp('Count', 'INT', 44, 4, 160, description='Blocks along each side')
    g.inp('Block Size', 'FLOAT', 0.9, 0.05, 10.0, subtype='DISTANCE', key='Size')
    g.inp('Gap', 'FLOAT', 0.1, 0.0, 5.0, subtype='DISTANCE')
    g.inp('Clear Radius', 'FLOAT', 5.5, 0.0, 100.0, subtype='DISTANCE', key='Clear',
          description='No blocks within this distance of the centre (the visualizer stands there)')
    g.inp('Floor Height', 'FLOAT', -1.6, -100.0, 100.0, subtype='DISTANCE', key='Floor')
    g.inp('Rest Height', 'FLOAT', 0.25, 0.0, 20.0, subtype='DISTANCE', key='Rest')
    g.panel('Waves')
    g.inp('Wave Height', 'FLOAT', 1.4, 0.0, 20.0, subtype='DISTANCE', key='Amp')
    g.inp('Ring Size', 'FLOAT', 7.0, 0.1, 100.0, subtype='DISTANCE', key='Ring', description='Distance between '
          'two rings of the wave')
    g.inp('Rings per Bar', 'FLOAT', 1.0, -8.0, 8.0, key='Speed', description='How fast the rings travel out')
    g.inp('Bass Lift', 'FLOAT', 0.8, 0.0, 4.0, key='Bass')
    g.inp('Kick Lift', 'FLOAT', 0.35, 0.0, 4.0, key='KickL')
    g.inp('Flash Share', 'FLOAT', 0.06, 0.0, 1.0, subtype='FACTOR', key='Share',
          description='The share of blocks that flash on a snare')
    g.inp('Material', 'MATERIAL')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    n = g.socket('Count')
    pitch = nb.add(g.socket('Size'), g.socket('Gap'))
    side = nb.mul(nb.sub(n, 1.0), pitch)
    grid = nb.node('GeometryNodeMeshGrid', {'Size X': side, 'Size Y': side, 'Vertices X': n, 'Vertices Y': n})
    pts = nb.node('GeometryNodeMeshToPoints', {'Mesh': grid.outputs['Mesh']})
    px, py, _ = nb.sep(nb.position())
    d = nb.math('SQRT', nb.add(nb.mul(px, px), nb.mul(py, py)))
    keep = nb.compare('GREATER_THAN', d, g.socket('Clear'))
    kick = C.chan_at('ch_kick', C.frame)
    snare = C.chan_at('ch_snare', C.frame)
    bass = C.chan_at('ch_bass', C.frame)
    beat = C.chan_at('ch_beat', C.frame)
    bars = C.chan_at('ch_bar', C.frame)
    nb.next_col()
    phase = nb.mul(nb.mul(bars, g.socket('Speed')), 2 * math.pi)
    sw = nb.math('SINE', nb.sub(nb.mul(nb.div(d, g.socket('Ring')), 2 * math.pi), phase))
    wave = nb.map_range(sw, 0.6, 0.98, 0.0, 1.0, interp='SMOOTHSTEP')            # thin crests: only a few rise
    lift = nb.madd(bass, g.socket('Bass'), 0.45)
    h = nb.add(g.socket('Rest'), nb.mul(nb.mul(g.socket('Amp'), wave), nb.add(lift, nb.mul(kick, g.socket('KickL')))))
    fall = nb.map_range(d, g.socket('Clear'), nb.add(g.socket('Clear'), 16.0), 0.3, 1.0)   # low near the stage
    h = nb.mul(h, fall)
    rnd = _rand(nb, 0.0, 1.0, nb.index(), nb.float_to_int(beat, 'FLOOR'))
    flash = nb.mul(nb.compare('LESS_THAN', rnd, g.socket('Share')), nb.clamp(nb.mul(snare, 1.4), 0.0, 1.0))
    pts2 = nb.node('GeometryNodeSetPosition', {'Geometry': pts.outputs[0],
                                               'Position': nb.xyz(px, py, g.socket('Floor'))})
    geo = _store_all(nb, pts2.outputs[0], nb.mul(wave, nb.madd(kick, 0.6, 0.55)), 0.0, 0.0, kick)
    geo = nb.store(geo, 'mx_flash', flash)
    nb.next_col()
    cube = nb.node('GeometryNodeMeshCube', {'Size': (1.0, 1.0, 1.0)})
    shift = nb.node('GeometryNodeTransform', {'Geometry': cube.outputs['Mesh'], 'Translation': (0.0, 0.0, 0.5)})
    _, _, cz = nb.sep(nb.position())
    topg = nb.store(shift.outputs[0], 'mx_glow', nb.math('POWER', cz, 4.0))
    sz = g.socket('Size')
    iop = nb.node('GeometryNodeInstanceOnPoints', {'Points': geo, 'Selection': keep, 'Instance': topg,
                                                   'Scale': nb.xyz(sz, sz, nb.math('MAXIMUM', h, 0.02))})
    real = nb.node('GeometryNodeRealizeInstances', {'Geometry': iop.outputs[0]})
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': real.outputs[0], 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    t['mx_version'] = ART_VERSION
    return t


# ------------------------------------------------------------------------------------ MX Env Embers (XVNI)
def build_env_embers():
    t = new_tree('MX Env Embers')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Embers')
    g.inp('Count', 'INT', 420, 1, 20000)
    g.inp('Width', 'FLOAT', 16.0, 0.0, 200.0, subtype='DISTANCE')
    g.inp('Depth', 'FLOAT', 14.0, 0.0, 200.0, subtype='DISTANCE')
    g.inp('Height', 'FLOAT', 9.0, 0.0, 200.0, subtype='DISTANCE')
    g.inp('Floor Height', 'FLOAT', -1.6, -100.0, 100.0, subtype='DISTANCE', key='Floor')
    g.inp('Rise (m/s)', 'FLOAT', 0.55, 0.0, 20.0, key='Rise')
    g.inp('Drift', 'FLOAT', 0.6, 0.0, 10.0, subtype='DISTANCE')
    g.inp('Size', 'FLOAT', 0.022, 0.0, 1.0, subtype='DISTANCE')
    g.inp('Kick Flare', 'FLOAT', 1.2, 0.0, 6.0, key='Flare')
    g.inp('Material', 'MATERIAL')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    pts = nb.node('GeometryNodePoints', {'Count': g.socket('Count'), 'Radius': 0.01})
    idx = nb.index()
    r0 = _rand(nb, 0.0, 1.0, idx, 3)
    rx = _rand(nb, -0.5, 0.5, idx, 5)
    ry = _rand(nb, -0.5, 0.5, idx, 7)
    rs = _rand(nb, 0.6, 1.5, idx, 9)
    sec = nb.div(nb.math('MAXIMUM', C.frame, 0.0), g.socket('FPS'))
    life = _fract(nb, nb.add(r0, nb.div(nb.mul(nb.mul(sec, g.socket('Rise')), rs),
                                        nb.math('MAXIMUM', g.socket('Height'), 0.01))))
    nz = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '4D'},
                 inputs={'Vector': nb.xyz(nb.mul(rx, 9.0), nb.mul(ry, 9.0), nb.mul(life, 3.0)),
                         'W': nb.div(sec, 6.0), 'Scale': 0.8, 'Detail': 1.0})
    ncol = nb.out(nz, 'Color')
    off = nb.vmath('SCALE', nb.vmath('SUBTRACT', ncol, (0.5, 0.5, 0.5)), scale=nb.mul(g.socket('Drift'), 2.0))
    ox, oy, _ = nb.sep(off)
    p = nb.xyz(nb.add(nb.mul(rx, g.socket('Width')), ox), nb.add(nb.mul(ry, g.socket('Depth')), oy),
               nb.madd(life, g.socket('Height'), g.socket('Floor')))
    pts2 = nb.node('GeometryNodeSetPosition', {'Geometry': pts.outputs[0], 'Position': p})
    kick = C.chan_at('ch_kick', C.frame)
    glow = nb.mul(nb.math('POWER', nb.sub(1.0, life), 1.5), nb.madd(kick, g.socket('Flare'), 0.6))
    glow = nb.mul(glow, nb.map_range(life, 0.0, 0.08, 0.0, 1.0))
    geo = _store_all(nb, pts2.outputs[0], glow, life, r0, kick)
    ico = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': 1})
    icog = nb.store(ico.outputs['Mesh'], 'mx_glow', 1.0)
    sz = nb.mul(nb.mul(g.socket('Size'), rs), nb.madd(nb.sub(1.0, life), 0.7, 0.3))
    iop = nb.node('GeometryNodeInstanceOnPoints', {'Points': geo, 'Instance': icog, 'Scale': nb.xyz(sz, sz, sz)})
    real = nb.node('GeometryNodeRealizeInstances', {'Geometry': iop.outputs[0]})
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': real.outputs[0], 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    t['mx_version'] = ART_VERSION
    return t


BUILDERS = {'MX Comets': build_comets, 'MX Glyphs': build_glyphs, 'MX Sigil': build_sigil,
            'MX Thorns': build_thorns, 'MX Candles': build_candles, 'MX Env Blocks': build_env_blocks,
            'MX Env Embers': build_env_embers}
for _b in BUILDERS.values():
    _b.version = ART_VERSION
