"""More geometry-node visualizers: logos / splines that emit the audio, and pyro & smoke fired by the hits.

  MX Spline   any curve, text object, SVG logo or mesh outline (or typed text) becomes the visualizer: its outline
              wobbles with the waveform, is pushed out by the spectrum, grows spectrum spikes, or just glows on the
              kick, and emits trails (echoes of the outline that grow, move out or rise as they age). A solid logo
              can sit inside it.
  MX Pyro     flame jets, fireballs and smoke (CO2) jets fired by a channel's hits (kick, snare, bass hits, the
              drop ...): no simulation to bake. Every hit of the last few seconds is a burst of points whose
              motion is worked out from its age, turned into a volume with a 'flame' and a 'density' grid. It plays,
              scrubs and renders exactly, like the other visualizers.

Both read the baked audio (MX_DATA_*) like groups.py's visualizers and share its Data inputs.
"""
import math

from .groups import (DRUM_PIECES, EXTRA_TRACKS, REACT_CHANNELS, SPEC_SOURCES, WAVE_SOURCES, Ctx, _join,
                     _menu_default, data_inputs)
from .nodes import NB, Iface, new_tree

SPLINE_VERSION = 7       # 6: Intensity and Feel in React To; 7: Bass Note and Bass Pitch
PYRO_VERSION = 4

# one 'Source' menu for both the waveform and the spectrum (a menu input may drive only one menu switch)
STEMS = [('Mix', 'wave_mix', 'spec_mix'), ('Drums', 'wave_drums', 'spec_drums'), ('Bass', 'wave_bass', 'spec_bass'),
         ('Vocals', 'wave_vocals', 'spec_vocals'), ('Other', 'wave_other', 'spec_other'),
         ('Guitar', 'wave_guitar', 'spec_guitar'), ('Keys', 'wave_keys', 'spec_keys')] + \
    [(lab, 'wave_' + k, 'spec_' + k) for lab, k, _ in EXTRA_TRACKS] + \
    [(lab, 'wave_' + k, 'spec_' + k) for lab, k in DRUM_PIECES]
assert [s[1] for s in STEMS if s[1] != 'wave_mix'] == [w for _, w in WAVE_SOURCES
                                                      if w not in ('wave_mix', 'wave_mix_l', 'wave_mix_r')]
assert [s[2] for s in STEMS] == [w for _, w in SPEC_SOURCES]

PYRO_TRIGGERS = [('Kick', 'ch_kick'), ('Snare', 'ch_snare'), ('Hats', 'ch_hats'), ('Bass Hits', 'ch_bass_hit'),
                 ('Drums', 'ch_drums'), ('Vocals', 'ch_vocals_gate'), ('Other Hits', 'ch_other_hit'),
                 ('Synth Hits', 'ch_synth_hit'), ('Keys Hits', 'ch_keys_hit'), ('Guitar Hits', 'ch_guitar_hit'),
                 ('Beat', 'ch_beat_pulse'), ('Bar', 'ch_bar_pulse'), ('Drop', 'ch_drop'), ('Build', 'ch_build')] + \
    [(lab, 'ch_' + h) for lab, _, h in EXTRA_TRACKS] + [('Toms', 'ch_toms'), ('Cymbals', 'ch_cymbals')]


# which mixer track a pyro layer belongs to (its trigger's), and the trigger for a track
PYRO_LANES = {'Kick': 'drums', 'Snare': 'drums', 'Hats': 'drums', 'Drums': 'drums', 'Toms': 'drums',
              'Cymbals': 'drums', 'Bass Hits': 'bass',
              'Vocals': 'vocals', 'Other Hits': 'other', 'Synth Hits': 'synth', 'Keys Hits': 'keys',
              'Guitar Hits': 'guitar', 'SFX': 'sfx'}
PYRO_LANES.update({'Audio %d' % i: 'aud%d' % i for i in range(1, 5)})


# with drum pieces (Split Drums) these triggers belong to their own sub-track under Drums
PIECE_TRIGGERS = {'Kick': 'kick', 'Snare': 'snare', 'Hats': 'hats', 'Toms': 'toms', 'Cymbals': 'cymbals'}


def trigger_lane(trigger, pieces=False):
    """The mixer track a pyro layer with this trigger belongs to."""
    if pieces and trigger in PIECE_TRIGGERS:
        return PIECE_TRIGGERS[trigger]
    return PYRO_LANES.get(trigger, 'mix')


def lane_trigger(lane):
    for lab, ln in PIECE_TRIGGERS.items():
        if ln == lane:
            return lab
    for lab, ln in PYRO_LANES.items():
        if ln == lane and lab not in ('Snare', 'Hats', 'Drums', 'Toms', 'Cymbals'):
            return lab
    return 'Kick' if lane in ('mix', 'drums') else 'Drop'


def _vec_switch(nb, cond, false, true):
    return nb.switch('VECTOR', cond, false, true)


def _bool(nb, op, a, b=None):
    n = nb.node('FunctionNodeBooleanMath', props={'operation': op})
    nb.set(n, 0, a)
    if b is not None:
        nb.set(n, 1, b)
    return n.outputs[0]


def _rand(nb, kind, lo, hi, seed, ident=None):
    n = nb.node('FunctionNodeRandomValue', props={'data_type': kind})
    ids = {s_.identifier for s_ in n.inputs}
    suffix = '' if 'Min_001' not in ids or kind == 'FLOAT_VECTOR' else ('_001' if kind == 'FLOAT' else '_002')
    nb.set(n, 'Min' + suffix, lo)
    nb.set(n, 'Max' + suffix, hi)
    nb.set(n, 'Seed', seed)
    if ident is not None:
        nb.set(n, 'ID', ident)
    return next(s for s in n.outputs if s.enabled)


def _grid_item(node, name):
    """Add a float grid to a Field to Grid node (its items API differs a little between builds)."""
    items = node.grid_items
    for args in (('FLOAT', name), (name,), ()):
        try:
            it = items.new(*args)
            break
        except TypeError:
            continue
    else:
        raise RuntimeError('cannot add a grid item')
    try:
        it.name = name
    except Exception:
        pass
    for attr in ('data_type', 'socket_type'):
        try:
            setattr(it, attr, 'FLOAT')
        except Exception:
            pass
    return it


def _store(nb, geo, name, value, data_type='FLOAT', domain='POINT'):
    return nb.store(geo, name, value, data_type=data_type, domain=domain)


# ====================================================================================== MX Spline
def build_spline():
    t = new_tree('MX Spline')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Logo')
    g.inp('Curve', 'OBJECT', description='A curve, text, SVG logo or mesh outline: the visualizer follows it '
                                         '(empty: the text below)', key='Curve')
    g.inp('Text', 'STRING', 'MIXXER', description='Used when no curve is picked (a text object in any font '
          'can be picked as the curve)', key='Text')
    g.inp('Fit Width', 'FLOAT', 7.0, 0.0, 200.0, subtype='DISTANCE', description='Scale the logo to this width '
          '(0: keep its own size)', key='Fit')
    g.inp('Upright', 'BOOL', True, description='Stand the logo up facing the camera (curves are drawn flat)')
    g.inp('In Place', 'BOOL', False, description='Follow the curve exactly where it is in the scene (no fitting, '
          'not stood up): a path you drew, a text you placed', key='InPlace')
    g.panel('Audio')
    g.inp('Source', 'MENU', description='Which stem drives the outline', key='Source')
    g.inp('React To', 'MENU', description='Channel for the kick pulse and the glow', key='React')
    g.inp('Mode', 'MENU', description='Waveform: the outline wobbles with the sound. Spectrum: pushed out by the '
                                      'spectrum. Spikes: spectrum bars standing out of it. Glow: the outline '
                                      'itself, pulsing', key='Mode')
    g.inp('Direction', 'MENU', description='Outward: away from each letter / shape. Winding: the curve\'s own side. '
                                           'Depth: toward the camera', key='Dir')
    g.inp('Amplitude', 'FLOAT', 0.1, 0.0, 20.0, subtype='DISTANCE')
    g.inp('Window (ms)', 'FLOAT', 200.0, 1.0, 4000.0, description='How much sound runs around the outline',
          key='Window')
    g.inp('Spread', 'MENU', description='Per Shape: each letter / shape gets the whole window. Whole Logo: the '
                                        'sound runs once around the logo', key='Spread')
    g.inp('Smoothing (ms)', 'FLOAT', 2.0, 0.0, 50.0, key='Smooth')
    g.inp('Spectrum Curve', 'FLOAT', 1.6, 0.25, 6.0, description='Spectrum: higher = only peaks stand out',
          key='SpecCurve')
    g.inp('End Taper', 'FLOAT', 0.06, 0.0, 0.5, subtype='FACTOR', key='Taper')
    g.inp('Resolution', 'FLOAT', 0.035, 0.005, 1.0, subtype='DISTANCE', description='Point spacing along the '
          'outline: smaller = finer', key='Res')
    g.panel('Emit')
    g.inp('Trails', 'INT', 10, 1, 200, description='Echoes of the outline it emits')
    g.inp('Trail Step (frames)', 'FLOAT', 1.5, 0.05, 120.0, key='Step')
    g.inp('Trail Spacing', 'FLOAT', 0.045, -5.0, 5.0, description='How far each echo moves (Grow: share of each '
          'shape\'s size)', key='Spacing')
    g.inp('Trail Direction', 'MENU', description='Grow: echoes get bigger. Outward: they move off the outline. Back: '
                                                 'away from the camera. Up: they rise', key='TDir')
    g.inp('Trail Fade', 'FLOAT', 0.9, 0.0, 1.0, subtype='FACTOR', key='Fade')
    g.panel('Look')
    g.inp('Thickness', 'FLOAT', 0.02, 0.0, 2.0, subtype='DISTANCE')
    g.inp('Thickness by Level', 'FLOAT', 0.6, 0.0, 4.0, key='ThickLvl')
    g.inp('Tube Sides', 'INT', 6, 3, 32, key='Sides')
    g.inp('Solid Logo', 'BOOL', True, description='The logo itself, as dark metal inside the glowing outline',
          key='Solid')
    g.inp('Logo Depth', 'FLOAT', 0.12, 0.0, 10.0, subtype='DISTANCE', key='Depth')
    g.inp('Logo Glow', 'FLOAT', 0.15, 0.0, 4.0, description='How much the solid logo lights up on the kick',
          key='FaceGlow')
    g.inp('Material', 'MATERIAL')
    g.inp('Logo Material', 'MATERIAL', key='LogoMat')
    g.panel('Motion')
    g.inp('Kick Pulse', 'FLOAT', 0.06, 0.0, 3.0, key='Kick')
    g.inp('Bass Swell', 'FLOAT', 0.3, 0.0, 6.0, key='Swell')
    data_inputs(g)
    gi, go = g.nodes(nb)
    C = Ctx(nb, g)
    fps = g.socket('FPS')

    # ---------------------------------------------------------------- the logo's curves (2D, in its own XY plane)
    og_own = nb.node('GeometryNodeObjectInfo', props={'transform_space': 'ORIGINAL'}, inputs={'Object': g.socket('Curve')})
    og_rel = nb.node('GeometryNodeObjectInfo', props={'transform_space': 'RELATIVE'}, inputs={'Object': g.socket('Curve')})
    in_place = g.socket('InPlace')
    og = nb.switch('GEOMETRY', in_place, nb.out(og_own, 'Geometry'), nb.out(og_rel, 'Geometry'))
    real = nb.node('GeometryNodeRealizeInstances', {'Geometry': og})
    parts = nb.node('GeometryNodeSeparateComponents', {'Geometry': real.outputs[0]})
    # a mesh: its outline (edges with fewer than two faces: a wire logo, or the border of a filled one)
    fc = nb.node('GeometryNodeInputMeshEdgeNeighbors')
    border = nb.compare('LESS_THAN', nb.out(fc, 'Face Count'), 2, data_type='INT')
    m2c = nb.node('GeometryNodeMeshToCurve', {'Mesh': nb.out(parts, 'Mesh'), 'Selection': border})
    obj_curves = _join(nb, nb.out(parts, 'Curve'), m2c.outputs[0])
    s2c = nb.node('GeometryNodeStringToCurves', {'String': g.socket('Text'), 'Size': 1.0})
    try:
        nb.set(s2c, 'Align X', 'Center')
        nb.set(s2c, 'Align Y', 'Middle')
    except Exception:
        pass
    txt = nb.node('GeometryNodeRealizeInstances', {'Geometry': nb.out(s2c, 'Curve Instances')})
    ds = nb.domain_size(obj_curves, 'CURVE')
    has_obj = nb.compare('GREATER_THAN', nb.out(ds, 'Point Count'), 0, data_type='INT')
    src = nb.switch('GEOMETRY', has_obj, txt.outputs[0], obj_curves)
    # fit: centred on its bounding box, scaled to the width
    bb = nb.node('GeometryNodeBoundBox', {'Geometry': src})
    try:                                          # the outline's own extent, not grown by the points' radius
        nb.set(bb, 'Use Radius', False)
    except KeyError:
        pass
    bmin, bmax = nb.out(bb, 'Min'), nb.out(bb, 'Max')
    ctr = nb.vmath('SCALE', nb.vmath('ADD', bmin, bmax), scale=0.5)
    bx, _, _ = nb.sep(nb.vmath('SUBTRACT', bmax, bmin))
    fit = g.socket('Fit')
    fitting = _bool(nb, 'AND', nb.compare('GREATER_THAN', fit, 0.0), _bool(nb, 'NOT', in_place))
    s = nb.switch('FLOAT', fitting, 1.0, nb.div(fit, nb.math('MAXIMUM', bx, 1e-4)))
    cx, cy, _ = nb.sep(ctr)
    shift = nb.switch('FLOAT', fitting, 0.0, nb.mul(s, -1.0))
    tr = nb.node('GeometryNodeTransform', {'Geometry': src, 'Translation': nb.xyz(nb.mul(cx, shift),
                                                                                 nb.mul(cy, shift), 0.0),
                                           'Scale': nb.xyz(s, s, nb.switch('FLOAT', fitting, 1.0, s))})
    logo = tr.outputs[0]
    nb.next_col()

    # ---------------------------------------------------------------- outline points + their parameters
    rs = nb.node('GeometryNodeResampleCurve', {'Curve': logo, 'Length': g.socket('Res')})
    nb.set(rs, 'Mode', 'Length')
    base = rs.outputs[0]
    sp = nb.node('GeometryNodeSplineParameter')
    u_shape = nb.out(sp, 'Factor')
    slen = nb.node('GeometryNodeSplineLength')
    acc = nb.node('GeometryNodeAccumulateField', props={'data_type': 'FLOAT', 'domain': 'CURVE'},
                  inputs={'Value': nb.out(slen, 'Length')})
    total = nb.math('MAXIMUM', nb.out(acc, 'Total'), 1e-4)
    u_logo = nb.div(nb.add(nb.out(acc, 'Trailing'), nb.out(sp, 'Length')), total)
    u = nb.menu_switch(g.socket('Spread'), [('Per Shape', u_shape), ('Whole Logo', u_logo)], data_type='FLOAT')
    tan = nb.out(nb.node('GeometryNodeInputTangent'))
    # the logo's plane: the summed cross products of each point with the next (Newell), Z for a straight path
    nxt = nb.node('GeometryNodeOffsetPointInCurve', {'Offset': 1})
    npos = nb.node('GeometryNodeFieldAtIndex', props={'data_type': 'FLOAT_VECTOR', 'domain': 'POINT'},
                   inputs={'Index': nb.out(nxt, 'Point Index'), 'Value': nb.position()})
    newell = nb.node('GeometryNodeAccumulateField', props={'data_type': 'FLOAT_VECTOR', 'domain': 'POINT'},
                     inputs={'Value': nb.vmath('CROSS_PRODUCT', nb.position(), npos.outputs[0])})
    nsum = nb.out(newell, 'Total')
    flat = nb.compare('LESS_THAN', nb.vmath('LENGTH', nsum), 1e-6)
    newell_n = nb.switch('VECTOR', flat, nb.vmath('NORMALIZE', nsum), nb.xyz(0.0, 0.0, 1.0))
    # Depth: a flat logo's +Z (toward the camera once it stands up); in place: the plane's normal
    plane = nb.switch('VECTOR', in_place, nb.xyz(0.0, 0.0, 1.0), newell_n)
    # Winding: away from the solid (outlines and holes wind opposite ways round the plane's normal)
    n_wind = nb.vmath('NORMALIZE', nb.vmath('CROSS_PRODUCT', tan, newell_n))
    # each shape's centre: the mean of its points (accumulated per curve)
    grp = nb.out(nb.node('GeometryNodeCurveOfPoint'), 'Curve Index')
    psum = nb.node('GeometryNodeAccumulateField', props={'data_type': 'FLOAT_VECTOR', 'domain': 'POINT'},
                   inputs={'Value': nb.position(), 'Group ID': grp})
    pcnt = nb.node('GeometryNodeAccumulateField', props={'data_type': 'FLOAT', 'domain': 'POINT'},
                   inputs={'Value': 1.0, 'Group ID': grp})
    centre = nb.vmath('SCALE', nb.out(psum, 'Total'), scale=nb.div(1.0, nb.math('MAXIMUM', nb.out(pcnt, 'Total'), 1.0)))
    away = nb.vmath('SUBTRACT', nb.position(), centre)
    flip = nb.switch('FLOAT', nb.compare('LESS_THAN', nb.vmath('DOT_PRODUCT', n_wind, away), 0.0), 1.0, -1.0)
    n_out = nb.vmath('SCALE', n_wind, scale=flip)
    dirv = nb.menu_switch(g.socket('Dir'), [('Outward', n_out), ('Winding', n_wind), ('Depth', plane)],
                          data_type='VECTOR')
    def prep(geo):
        geo = _store(nb, geo, 'mx_plane', plane, data_type='FLOAT_VECTOR')
        geo = _store(nb, geo, 'mx_u', u)
        geo = _store(nb, geo, 'mx_dir', dirv, data_type='FLOAT_VECTOR')
        geo = _store(nb, geo, 'mx_nout', n_out, data_type='FLOAT_VECTOR')
        return _store(nb, geo, 'mx_ctr', centre, data_type='FLOAT_VECTOR')
    base = prep(base)
    rs2 = nb.node('GeometryNodeResampleCurve', {'Curve': logo, 'Length': nb.mul(g.socket('Res'), 3.0)})
    nb.set(rs2, 'Mode', 'Length')
    base_sp = prep(rs2.outputs[0])            # spikes stand further apart than the outline's points
    nb.next_col()

    # ---------------------------------------------------------------- audio per point
    stem_i = nb.menu_switch(g.socket('Source'), [(lab, i) for i, (lab, _, _) in enumerate(STEMS)], data_type='INT')
    wave_name = nb.index_switch(stem_i, [w for _, w, _ in STEMS], data_type='STRING')
    spec_name = nb.index_switch(stem_i, [s_ for _, _, s_ in STEMS], data_type='STRING')
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    mode_i = nb.menu_switch(g.socket('Mode'), [('Waveform', 0), ('Spectrum', 1), ('Spikes', 2), ('Glow', 3)],
                            data_type='INT')
    is_spikes = nb.compare('EQUAL', mode_i, 2, data_type='INT')
    K = nb.switch('INT', is_spikes, g.socket('Trails'), 1)

    def audio(geo_u, k):
        """(signed value, spectrum value, kick, bass, f_k) for points with mx_u, trail k."""
        f_k = nb.sub(C.frame, nb.mul(k, g.socket('Step')))
        tw = nb.sub(nb.div(f_k, fps), nb.mul(nb.div(g.socket('Window'), 1000.0), nb.sub(1.0, geo_u)))
        sm = nb.div(g.socket('Smooth'), 2000.0)
        taps = [C.wave_at(wave_name, nb.madd(sm, float(o_), tw)) for o_ in (-1, 0, 1)]
        v = nb.mul(nb.add(nb.add(taps[0], taps[1]), taps[2]), 1.0 / 3.0)
        edge = nb.math('MINIMUM', geo_u, nb.sub(1.0, geo_u))
        taper = nb.map_range(edge, 0.0, nb.math('MAXIMUM', g.socket('Taper'), 1e-4), 0.0, 1.0, interp='SMOOTHSTEP')
        v = nb.mul(v, taper)
        tri = nb.sub(1.0, nb.math('ABSOLUTE', nb.sub(nb.mul(geo_u, 2.0), 1.0)))      # lows at the seam
        band = nb.mul(tri, nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.82))
        sv = C.spec_at(spec_name, f_k, band)
        sv = nb.math('POWER', nb.math('MAXIMUM', sv, 0.0), g.socket('SpecCurve'))
        kick = C.chan_at_s(react, f_k)
        bass = C.chan_at('ch_bass', f_k)
        return v, sv, kick, bass, f_k

    # ---------------------------------------------------------------- outline modes: wave / spectrum / glow + trails
    dup = nb.node('GeometryNodeDuplicateElements', props={'domain': 'SPLINE'}, inputs={'Geometry': base, 'Amount': K})
    trails = _store(nb, dup.outputs['Geometry'], 'mx_k', dup.outputs['Duplicate Index'], data_type='INT',
                    domain='CURVE')
    nb.next_col()
    k = nb.named('mx_k', 'INT')
    kf = nb.math('ADD', k, 0.0)
    pu = nb.named('mx_u')
    v, sv, kick, bass, f_k = audio(pu, kf)
    amp = nb.mul(g.socket('Amplitude'), nb.madd(g.socket('Swell'), bass, 1.0))
    val = nb.index_switch(mode_i, [v, sv, 0.0, 0.0], data_type='FLOAT')
    disp = nb.mul(val, amp)
    pulse = nb.madd(g.socket('Kick'), kick, 1.0)
    ctr_k = nb.named('mx_ctr', 'FLOAT_VECTOR')           # each shape thumps around its own centre
    p0 = nb.vmath('ADD', ctr_k, nb.vmath('SCALE', nb.vmath('SUBTRACT', nb.position(), ctr_k), scale=pulse))
    p1 = nb.vmath('ADD', p0, nb.vmath('SCALE', nb.named('mx_dir', 'FLOAT_VECTOR'), scale=disp))
    sp_k = nb.mul(kf, g.socket('Spacing'))
    t_grow = nb.vmath('ADD', ctr_k, nb.vmath('SCALE', nb.vmath('SUBTRACT', p1, ctr_k), scale=nb.add(1.0, sp_k)))
    t_out = nb.vmath('ADD', p1, nb.vmath('SCALE', nb.named('mx_nout', 'FLOAT_VECTOR'), scale=sp_k))
    t_back = nb.vmath('ADD', p1, nb.vmath('SCALE', nb.named('mx_plane', 'FLOAT_VECTOR'), scale=nb.mul(sp_k, -1.0)))
    up_dir = nb.switch('VECTOR', in_place, nb.xyz(0.0, 1.0, 0.0), nb.xyz(0.0, 0.0, 1.0))
    t_up = nb.vmath('ADD', p1, nb.vmath('SCALE', up_dir, scale=sp_k))
    pos = nb.menu_switch(g.socket('TDir'), [('Grow', t_grow), ('Outward', t_out), ('Back', t_back), ('Up', t_up)],
                         data_type='VECTOR')
    setp = nb.node('GeometryNodeSetPosition', {'Geometry': trails, 'Position': pos})
    age = nb.div(kf, nb.math('MAXIMUM', nb.sub(K, 1.0), 1.0))
    absval = nb.math('ABSOLUTE', val)
    glow_v = nb.index_switch(mode_i, [nb.madd(kick, 0.3, absval), nb.madd(kick, 0.3, absval), 0.0,
                                      nb.madd(kick, 0.9, 0.12)], data_type='FLOAT')
    geo = _store(nb, setp.outputs[0], 'mx_val', glow_v)
    geo = _store(nb, geo, 'mx_age', age)
    geo = _store(nb, geo, 'mx_kick', kick)
    thick = nb.mul(nb.mul(g.socket('Thickness'), nb.sub(1.0, nb.mul(g.socket('Fade'), age))),
                   nb.madd(absval, g.socket('ThickLvl'), 1.0))
    geo = _store(nb, geo, 'mx_thick', thick)
    nb.next_col()

    # ---------------------------------------------------------------- spikes: a bar out of every outline point
    c2p = nb.node('GeometryNodeCurveToPoints', {'Curve': base_sp})
    try:
        c2p.mode = 'EVALUATED'
    except Exception:
        pass
    pts = _store(nb, c2p.outputs['Points'], 'mx_pid', nb.index(), data_type='INT')
    d2 = nb.node('GeometryNodeDuplicateElements', props={'domain': 'POINT'}, inputs={'Geometry': pts, 'Amount': 2})
    seg = _store(nb, d2.outputs['Geometry'], 'mx_tip', d2.outputs['Duplicate Index'], data_type='INT')
    tip = nb.math('ADD', nb.named('mx_tip', 'INT'), 0.0)
    v2, sv2, kick2, bass2, _ = audio(nb.named('mx_u'), 0.0)
    h = nb.mul(nb.mul(sv2, nb.mul(g.socket('Amplitude'), 5.0)), nb.madd(g.socket('Swell'), bass2, 1.0))
    h = nb.math('MAXIMUM', h, 0.01)
    pulse2 = nb.madd(g.socket('Kick'), kick2, 1.0)
    c2 = nb.named('mx_ctr', 'FLOAT_VECTOR')
    sp_pos = nb.vmath('ADD', nb.vmath('ADD', c2, nb.vmath('SCALE', nb.vmath('SUBTRACT', nb.position(), c2),
                                                          scale=pulse2)),
                      nb.vmath('SCALE', nb.named('mx_nout', 'FLOAT_VECTOR'), scale=nb.mul(h, tip)))
    sp_set = nb.node('GeometryNodeSetPosition', {'Geometry': seg, 'Position': sp_pos})
    sp_geo = _store(nb, sp_set.outputs[0], 'mx_val', nb.madd(kick2, 0.3, nb.mul(sv2, nb.madd(tip, 0.6, 0.4))))
    sp_geo = _store(nb, sp_geo, 'mx_age', 0.0)
    sp_geo = _store(nb, sp_geo, 'mx_kick', kick2)
    sp_geo = _store(nb, sp_geo, 'mx_thick', nb.mul(g.socket('Thickness'), 0.8))
    p2c = nb.node('GeometryNodePointsToCurves', {'Points': sp_geo, 'Curve Group ID': nb.named('mx_pid', 'INT'),
                                                 'Weight': tip})
    curves = nb.switch('GEOMETRY', is_spikes, geo, p2c.outputs[0])
    nb.next_col()

    # ---------------------------------------------------------------- tubes + the solid logo
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': g.socket('Sides'), 'Radius': 1.0})
    c2m = nb.node('GeometryNodeCurveToMesh', {'Curve': curves, 'Profile Curve': prof.outputs['Curve'],
                                               'Scale': nb.named('mx_thick'), 'Fill Caps': True})
    tubes = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': c2m.outputs[0], 'Shade Smooth': True}).outputs[0]
    tubes = _store(nb, tubes, 'mx_glow', 1.0)
    tubes = nb.node('GeometryNodeSetMaterial', {'Geometry': tubes, 'Material': g.socket('Material')}).outputs[0]
    fill = nb.node('GeometryNodeFillCurve', {'Curve': logo})
    try:
        nb.set(fill, 'Mode', 'N-gons')
        nb.set(fill, 'Fill Rule', 'Even-Odd')
    except Exception:
        pass
    ext = nb.node('GeometryNodeExtrudeMesh', props={'mode': 'FACES'},
                  inputs={'Mesh': fill.outputs[0], 'Offset': nb.xyz(0.0, 0.0, -1.0), 'Offset Scale': g.socket('Depth'),
                          'Individual': False})
    k0 = C.chan_at_s(react, C.frame)
    face = nb.node('GeometryNodeSetPosition', {'Geometry': ext.outputs['Mesh'],
                                               'Position': nb.vmath('SCALE', nb.position(),
                                                                    scale=nb.madd(g.socket('Kick'), k0, 1.0))})
    face_g = _store(nb, face.outputs[0], 'mx_glow', g.socket('FaceGlow'))
    face_g = _store(nb, face_g, 'mx_val', nb.madd(k0, 0.8, 0.05))
    face_g = _store(nb, face_g, 'mx_age', 0.0)
    face_g = nb.node('GeometryNodeSetMaterial', {'Geometry': face_g, 'Material': g.socket('LogoMat')}).outputs[0]
    solid = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'},
                    inputs={'Switch': _bool(nb, 'AND', g.socket('Solid'), _bool(nb, 'NOT', in_place)),
                            'True': face_g}).outputs[0]
    out = _join(nb, tubes, solid)
    up = nb.node('GeometryNodeTransform', {'Geometry': out})
    upright = _bool(nb, 'AND', g.socket('Upright'), _bool(nb, 'NOT', in_place))
    up_rot = nb.switch('VECTOR', upright, nb.xyz(0.0, 0.0, 0.0), nb.xyz(math.pi / 2, 0.0, 0.0))
    rot = nb.node('FunctionNodeEulerToRotation', {'Euler': up_rot})
    nb.set(up, 'Rotation', rot.outputs[0])
    nb.link(up.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'Mode', 'Waveform')
    _menu_default(g, 'Dir', 'Outward')
    _menu_default(g, 'Spread', 'Per Shape')
    _menu_default(g, 'TDir', 'Grow')
    t['mx_version'] = SPLINE_VERSION
    return t


build_spline.version = SPLINE_VERSION


# ====================================================================================== MX Pyro
def build_pyro():
    t = new_tree('MX Pyro')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Trigger')
    g.inp('Trigger', 'MENU', description='The hits that fire it', key='Trigger')
    g.inp('Threshold', 'FLOAT', 0.5, 0.0, 1.5, description='How strong a hit must be to fire')
    g.inp('Strength', 'FLOAT', 1.0, 0.0, 4.0, description='Size of every burst (louder hits are bigger)')
    g.inp('Pattern', 'MENU', description='All: every jet fires on every hit. Chase: one jet per beat, across the '
                                         'row. Random: one jet per hit', key='Pattern')
    g.panel('Emitters')
    g.inp('Emitters', 'MENU', description='Where the jets stand: a row in front of the stage, a ring around it, '
                                          'one in the centre, or the points of an object you pick', key='Where')
    g.inp('Count', 'INT', 5, 1, 64)
    g.inp('Spread', 'FLOAT', 10.0, 0.0, 200.0, subtype='DISTANCE', description='Row width / ring diameter')
    g.inp('Emitter Object', 'OBJECT', description='Emitters: Object. Each vertex (or curve point) is a jet',
          key='EmObj')
    g.panel('Burst')
    g.inp('Style', 'MENU', description='Flame Jet: a column of fire. Fireball: a ball that rolls up. Smoke Jet: a '
                                       'white CO2 blast', key='Style')
    g.inp('Size', 'FLOAT', 1.0, 0.05, 20.0)
    g.inp('Height', 'FLOAT', 4.0, 0.1, 60.0, subtype='DISTANCE')
    g.inp('Fire Time (s)', 'FLOAT', 0.55, 0.05, 5.0, key='FireT')
    g.inp('Smoke Time (s)', 'FLOAT', 2.2, 0.0, 10.0, key='SmokeT')
    g.inp('Smoke', 'FLOAT', 0.55, 0.0, 2.0, description='How much smoke stays after the flame')
    g.inp('Rise', 'FLOAT', 1.0, 0.0, 10.0, description='How fast the smoke climbs')
    g.inp('Turbulence', 'FLOAT', 0.6, 0.0, 5.0)
    g.panel('Quality', closed=True)
    g.inp('Voxel Size', 'FLOAT', 0.07, 0.01, 1.0, subtype='DISTANCE', description='Smaller: finer, slower',
          key='Voxel')
    g.inp('Detail', 'INT', 110, 8, 2000, description='Points per burst')
    g.inp('Material', 'MATERIAL')
    data_inputs(g)
    gi, go = g.nodes(nb)
    C = Ctx(nb, g)
    fps = g.socket('FPS')
    trig = nb.menu_switch(g.socket('Trigger'), PYRO_TRIGGERS)
    style_i = nb.menu_switch(g.socket('Style'), [('Flame Jet', 0), ('Fireball', 1), ('Smoke Jet', 2)],
                             data_type='INT')
    nb.next_col()

    # ---------------------------------------------------------------- emitters
    n_em = g.socket('Count')
    row_pts = nb.node('GeometryNodePoints', {'Count': n_em})
    ei = nb.index()
    row_x = nb.mul(nb.sub(nb.div(ei, nb.math('MAXIMUM', nb.sub(n_em, 1.0), 1.0)), 0.5), g.socket('Spread'))
    row_x = nb.switch('FLOAT', nb.compare('LESS_EQUAL', n_em, 1, data_type='INT'), row_x, 0.0)
    nb.set(row_pts, 'Position', nb.xyz(row_x, 0.0, 0.0))
    ring_pts = nb.node('GeometryNodePoints', {'Count': n_em})
    th = nb.mul(nb.div(nb.index(), nb.math('MAXIMUM', n_em, 1.0)), 2 * math.pi)
    rr = nb.mul(g.socket('Spread'), 0.5)
    nb.set(ring_pts, 'Position', nb.xyz(nb.mul(rr, nb.math('COSINE', th)), nb.mul(rr, nb.math('SINE', th)), 0.0))
    one = nb.node('GeometryNodePoints', {'Count': 1, 'Position': (0.0, 0.0, 0.0)})
    eo = nb.node('GeometryNodeObjectInfo', props={'transform_space': 'RELATIVE'}, inputs={'Object': g.socket('EmObj')})
    eor = nb.node('GeometryNodeRealizeInstances', {'Geometry': nb.out(eo, 'Geometry')})
    eparts = nb.node('GeometryNodeSeparateComponents', {'Geometry': eor.outputs[0]})
    m2p = nb.node('GeometryNodeMeshToPoints', {'Mesh': nb.out(eparts, 'Mesh')})
    c2p = nb.node('GeometryNodeCurveToPoints', {'Curve': nb.out(eparts, 'Curve')})
    try:
        c2p.mode = 'EVALUATED'
    except Exception:
        pass
    obj_pts = _join(nb, m2p.outputs[0], nb.out(c2p, 'Points'), nb.out(eparts, 'Point Cloud'))
    em = nb.menu_switch(g.socket('Where'), [('Row', row_pts.outputs[0]), ('Ring', ring_pts.outputs[0]),
                                             ('Centre', one.outputs[0]), ('Object', obj_pts)], data_type='GEOMETRY')
    em_n = nb.out(nb.domain_size(em, 'POINTCLOUD'), 'Point Count')
    nb.next_col()

    # ---------------------------------------------------------------- bursts: the hits of the last few seconds
    life = nb.add(g.socket('FireT'), g.socket('SmokeT'))
    W = nb.float_to_int(nb.clamp(nb.math('CEIL', nb.mul(life, fps)), 1.0, 600.0), 'ROUND')
    cand_n = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY'})
    nb.set(cand_n, 0, em_n)
    nb.set(cand_n, 1, W)
    cand = nb.node('GeometryNodePoints', {'Count': cand_n.outputs[0]})
    ci = nb.index()
    e = nb.math('FLOORED_MODULO', ci, nb.math('MAXIMUM', em_n, 1.0))
    j = nb.math('FLOOR', nb.div(ci, nb.math('MAXIMUM', em_n, 1.0)))
    f_on = nb.sub(nb.math('FLOOR', C.frame), j)
    v1 = C.chan_at_s(trig, f_on)
    v0 = C.chan_at_s(trig, nb.sub(f_on, 1.0))
    thr = g.socket('Threshold')
    onset = _bool(nb, 'AND', nb.compare('GREATER_EQUAL', v1, thr), nb.compare('LESS_THAN', v0, thr))
    onset = _bool(nb, 'AND', onset, nb.compare('GREATER_EQUAL', f_on, 0.0))
    beat = C.chan_at('ch_beat', f_on)
    chase = nb.compare('EQUAL', e, nb.math('FLOORED_MODULO', nb.math('FLOOR', nb.add(beat, 0.01)),
                                            nb.math('MAXIMUM', em_n, 1.0)))
    pick = nb.math('FLOOR', nb.mul(_rand(nb, 'FLOAT', 0.0, 0.9999, 7, nb.float_to_int(f_on, 'ROUND')),
                                   nb.math('MAXIMUM', em_n, 1.0)))
    rnd = nb.compare('EQUAL', e, pick)
    pat_i = nb.menu_switch(g.socket('Pattern'), [('All', 0), ('Chase', 1), ('Random', 2)], data_type='INT')
    pat_ok = nb.index_switch(pat_i, [True, chase, rnd], data_type='BOOLEAN')
    keep = _bool(nb, 'AND', onset, pat_ok)
    em_pos = nb.sample_index(em, nb.position(), nb.float_to_int(e, 'FLOOR'), data_type='FLOAT_VECTOR')
    cset = nb.node('GeometryNodeSetPosition', {'Geometry': cand.outputs[0], 'Position': em_pos})
    bur = _store(nb, cset.outputs[0], 'b_age', nb.div(j, fps))
    bur = _store(nb, bur, 'b_str', nb.mul(nb.clamp(v1, 0.35, 1.5), g.socket('Strength')))
    bur = _store(nb, bur, 'b_seed', nb.float_to_int(nb.madd(f_on, 37.0, e), 'ROUND'), data_type='INT')
    dele = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT'},
                   inputs={'Geometry': bur, 'Selection': _bool(nb, 'NOT', keep)})
    bursts = dele.outputs[0]
    nb.next_col()

    # ---------------------------------------------------------------- burst points: positions from their age
    tmpl = nb.node('GeometryNodePoints', {'Count': g.socket('Detail')})
    tv = _rand(nb, 'FLOAT_VECTOR', (-1.0, -1.0, -1.0), (1.0, 1.0, 1.0), 3)
    tq = _rand(nb, 'FLOAT', 0.0, 1.0, 5)
    tm = _store(nb, tmpl.outputs[0], 'p_v', tv, data_type='FLOAT_VECTOR')
    tm = _store(nb, tm, 'p_q', tq)
    iop = nb.node('GeometryNodeInstanceOnPoints', {'Points': bursts, 'Instance': tm})
    rl = nb.node('GeometryNodeRealizeInstances', {'Geometry': iop.outputs[0]})
    P = rl.outputs[0]
    a = nb.named('b_age')
    st = nb.named('b_str')
    seed = nb.named('b_seed', 'INT')
    pv = nb.named('p_v', 'FLOAT_VECTOR')
    q = nb.named('p_q')
    # per burst variation: the template turned by a random amount
    jitter = _rand(nb, 'FLOAT_VECTOR', (-1.0, -1.0, -1.0), (1.0, 1.0, 1.0), 11, seed)
    pv = nb.vmath('NORMALIZE', nb.vmath('ADD', pv, nb.vmath('SCALE', jitter, scale=0.35)))
    rad = nb.math('POWER', q, 0.33)
    size = nb.mul(g.socket('Size'), nb.math('POWER', st, 0.5))
    H = nb.mul(g.socket('Height'), nb.math('POWER', st, 0.5))
    fire_t = nb.math('MAXIMUM', g.socket('FireT'), 0.02)
    rise = nb.mul(g.socket('Rise'), nb.add(nb.mul(a, 0.8), nb.mul(nb.mul(a, a), 0.25)))
    px, py, pz = nb.sep(pv)
    # flame jet / smoke jet: a column; height share q; it shoots up in ~0.12 s, widens as it climbs and ages
    up = nb.clamp(nb.div(a, 0.12), 0.0, 1.0)
    zc = nb.add(nb.mul(nb.mul(H, q), up), rise)
    # a flame: narrow at the nozzle, fullest two thirds up, licking to a tip
    bulge = nb.math('SINE', nb.mul(nb.math('POWER', q, 0.8), 2.8))
    wc = nb.mul(size, nb.mul(nb.madd(bulge, 0.38, 0.1), nb.madd(a, 0.8, 1.0)))
    col = nb.xyz(nb.mul(px, wc), nb.mul(py, wc), zc)
    # fireball: a ball that blooms and rolls up
    grow = nb.sub(1.0, nb.math('EXPONENT', nb.mul(a, -7.0)))
    rb = nb.mul(nb.mul(size, 1.3), nb.mul(grow, nb.madd(a, 0.6, 1.0)))
    zb = nb.add(nb.mul(nb.mul(H, 0.45), nb.clamp(nb.div(a, 0.18), 0.0, 1.0)), nb.mul(rise, 0.9))
    ball = nb.vmath('ADD', nb.vmath('SCALE', pv, scale=nb.mul(rb, rad)), nb.xyz(0.0, 0.0, zb))
    smoke_jet = nb.xyz(nb.mul(px, nb.mul(wc, 1.5)), nb.mul(py, nb.mul(wc, 1.5)),
                       nb.add(nb.mul(nb.mul(H, q), nb.clamp(nb.div(a, 0.08), 0.0, 1.0)), nb.mul(rise, 0.6)))
    off = nb.index_switch(style_i, [col, ball, smoke_jet], data_type='VECTOR')
    nz = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '4D'},
                 inputs={'Vector': nb.vmath('SCALE', off, scale=0.7), 'W': nb.add(nb.mul(C.frame, 0.03),
                                                                                  nb.math('ADD', seed, 0.0)),
                         'Scale': 1.3, 'Detail': 2.0})
    turb = nb.vmath('SCALE', nb.vmath('SUBTRACT', nb.out(nz, 'Color'), nb.xyz(0.5, 0.5, 0.5)),
                    scale=nb.mul(g.socket('Turbulence'), nb.mul(size, nb.add(nb.madd(a, 0.7, 0.2), nb.mul(q, 0.35)))))
    pos = nb.vmath('ADD', nb.vmath('ADD', nb.position(), off), turb)
    # how hot and how smoky each point is
    burn = nb.math('POWER', nb.clamp(nb.sub(1.0, nb.div(a, fire_t)), 0.0, 1.0), 1.5)
    is_fire = nb.compare('NOT_EQUAL', style_i, 2, data_type='INT')
    heat = nb.mul(nb.mul(burn, st), nb.switch('FLOAT', is_fire, 0.0, 1.0))
    heat = nb.mul(heat, nb.switch('FLOAT', nb.compare('EQUAL', style_i, 0, data_type='INT'), 1.0,
                                  nb.madd(q, -0.5, 1.0)))       # hottest at the base / the core
    total_t = nb.math('MAXIMUM', nb.add(fire_t, g.socket('SmokeT')), 0.05)
    fade = nb.clamp(nb.sub(1.0, nb.div(a, total_t)), 0.0, 1.0)
    smoke_in = nb.switch('FLOAT', is_fire, 1.0, nb.clamp(nb.div(a, nb.mul(fire_t, 0.6)), 0.0, 1.0))
    smoky = nb.mul(nb.mul(nb.mul(g.socket('Smoke'), st), smoke_in), nb.math('POWER', fade, 0.7))
    smoky = nb.switch('FLOAT', is_fire, nb.mul(nb.mul(st, nb.math('POWER', fade, 1.2)), 1.4), smoky)
    radius = nb.mul(nb.mul(size, nb.madd(q, 0.18, 0.16)), nb.madd(a, 0.9, 1.0))
    radius = nb.mul(radius, nb.switch('FLOAT', nb.compare('EQUAL', style_i, 1, data_type='INT'),
                                      nb.madd(nb.mul(q, q), -0.5, 1.0), 1.7))    # jets thin to a tip
    alive = _bool(nb, 'OR', nb.compare('GREATER_THAN', heat, 0.01), nb.compare('GREATER_THAN', smoky, 0.01))
    sp_ = nb.node('GeometryNodeSetPosition', {'Geometry': P, 'Position': pos})
    P2 = _store(nb, sp_.outputs[0], 'p_heat', heat)
    P2 = _store(nb, P2, 'p_smoke', smoky)
    P2 = _store(nb, P2, 'p_rad', radius)
    P2 = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT'},
                 inputs={'Geometry': P2, 'Selection': _bool(nb, 'NOT', alive)}).outputs[0]
    nb.next_col()

    # ---------------------------------------------------------------- the volume: 'density' (smoke + fire) and 'flame'
    p2v = nb.node('GeometryNodePointsToVolume', {'Points': P2, 'Density': 1.0, 'Voxel Size': g.socket('Voxel'),
                                                 'Radius': nb.named('p_rad')})
    nb.set(p2v, 'Resolution Mode', 'Size')
    vol = p2v.outputs[0]
    gng = nb.node('GeometryNodeGetNamedGrid', props={'data_type': 'FLOAT'},
                  inputs={'Volume': vol, 'Name': 'density', 'Remove': False})
    # every voxel its own value: a grid keeps big solid regions as tiles, which Field to Grid would fill with one
    # value each (square blocks in the fire)
    vox = nb.node('GeometryNodeGridVoxelize', props={'data_type': 'FLOAT'}, inputs={'Grid': nb.out(gng, 'Grid')})
    grid = nb.out(vox, 'Grid')
    near = nb.node('GeometryNodeSampleNearest', props={'domain': 'POINT'}, inputs={'Geometry': P2})
    nb.set(near, 'Sample Position', nb.position())
    ni = nb.out(near, 'Index')
    h_n = nb.sample_index(P2, nb.named('p_heat'), ni)
    s_n = nb.sample_index(P2, nb.named('p_smoke'), ni)
    sg = nb.node('GeometryNodeSampleGrid', props={'data_type': 'FLOAT'}, inputs={'Grid': grid,
                                                                                'Position': nb.position()})
    d = nb.out(sg, 'Value')
    flame_f = nb.mul(d, h_n)
    dens_f = nb.mul(d, nb.math('MAXIMUM', s_n, nb.mul(h_n, 0.35)))
    co2_f = nb.mul(dens_f, nb.switch('FLOAT', nb.compare('EQUAL', style_i, 2, data_type='INT'), 0.0, 1.0))
    f2g = nb.node('GeometryNodeFieldToGrid', props={'data_type': 'FLOAT'})
    for nm_ in ('flame', 'density', 'co2'):
        _grid_item(f2g, nm_)
    nb.set(f2g, 'Topology', grid)
    ins = [s_ for s_ in f2g.inputs if s_.name != 'Topology' and s_.enabled and s_.type != 'CUSTOM']
    outs = [s_ for s_ in f2g.outputs if s_.enabled and s_.type != 'CUSTOM']
    for src_, dst in zip((flame_f, dens_f, co2_f), ins):
        nb.link(src_, dst)
    vol2 = vol
    for nm_, o_ in zip(('flame', 'density', 'co2'), outs):
        # Field to Grid also evaluates the field once for the grid's background (outside the active voxels): set it
        # back to 0, or a burst at the layer's origin would fill the whole volume's box
        bg = nb.node('GeometryNodeSetGridBackground', props={'data_type': 'FLOAT'},
                     inputs={'Grid': o_, 'Background': 0.0, 'Update Inactive': True})
        vol2 = nb.node('GeometryNodeStoreNamedGrid', props={'data_type': 'FLOAT'},
                       inputs={'Volume': vol2, 'Name': nm_, 'Grid': nb.out(bg, 'Grid')}).outputs[0]
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': vol2, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Trigger', 'Kick')
    _menu_default(g, 'Pattern', 'Chase')
    _menu_default(g, 'Where', 'Row')
    _menu_default(g, 'Style', 'Flame Jet')
    t['mx_version'] = PYRO_VERSION
    return t


build_pyro.version = PYRO_VERSION

BUILDERS = {'MX Spline': build_spline, 'MX Pyro': build_pyro}
