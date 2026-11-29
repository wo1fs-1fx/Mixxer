"""Mixxer's geometry-node visualizers. Every group reads the baked audio from the MX_DATA_* meshes, so scrubbing,
rendering and playback all show the right frame without keyframes or Python running.

  MX Scope     the waveform (2D audio) as tubes in 3D: a line, a ring or a spiral, with trails of earlier frames
               going back, up or outward (a waveform tunnel with many ring trails)
  MX XY        oscilloscope / goniometer: left vs right (or the signal vs itself delayed) drawn in X/Z with time
               along Y, plus persistence trails
  MX Spectrum  the spectrum over time: terrain surface, 'Unknown Pleasures' lines, bar city, or radial ring bars
  MX Orb       a sphere pushed out by the spectrum (latitude = frequency) with kick pulse and bass noise

Common inputs (closed 'Data' panel) are set by Mixxer: Spec / Wave / Chan Data objects, Start Frame, FPS,
Wave Rate. Every group stores mx_val (audio value 0..1+), mx_age (0 = now .. 1 = oldest trail) and mx_u for
the shader.
"""
import math

import bpy

from .nodes import NB, Iface, new_tree

GROUP_VERSION = 15        # 14: Intensity and Feel in React To; 15: Bass Note and Bass Pitch

# the SFX track and the audio tracks you drop in (Studio) are sources too: their data appears once the FX job has
# measured them (until then the attribute is missing and the visualizer reads silence). New items go at the end of
# each list so the choices already made in a file keep their meaning.
EXTRA_TRACKS = [('SFX', 'sfx', 'sfx_hit')] + [('Audio %d' % i, 'aud%d' % i, 'aud%d_hit' % i) for i in range(1, 5)]
# the drum pieces Split Drums makes (DrumSep): sources of their own; without them the visualizer reads silence,
# like Guitar / Keys on a 4-stem split
DRUM_PIECES = [('Kick', 'kick'), ('Snare', 'snare'), ('Toms', 'toms'), ('Hi-hat', 'hats'), ('Cymbals', 'cymbals')]
WAVE_SOURCES = [('Mix', 'wave_mix'), ('Mix Left', 'wave_mix_l'), ('Mix Right', 'wave_mix_r'),
                ('Drums', 'wave_drums'), ('Bass', 'wave_bass'), ('Vocals', 'wave_vocals'),
                ('Other', 'wave_other'), ('Guitar', 'wave_guitar'), ('Keys', 'wave_keys')] + \
    [(lab, 'wave_' + k) for lab, k, _ in EXTRA_TRACKS] + [(lab, 'wave_' + k) for lab, k in DRUM_PIECES]
SPEC_SOURCES = [('Mix', 'spec_mix'), ('Drums', 'spec_drums'), ('Bass', 'spec_bass'), ('Vocals', 'spec_vocals'),
                ('Other', 'spec_other'), ('Guitar', 'spec_guitar'), ('Keys', 'spec_keys')] + \
    [(lab, 'spec_' + k) for lab, k, _ in EXTRA_TRACKS] + [(lab, 'spec_' + k) for lab, k in DRUM_PIECES]
REACT_CHANNELS = [('Kick', 'ch_kick'), ('Snare', 'ch_snare'), ('Hats', 'ch_hats'), ('Bass', 'ch_bass'),
                  ('Drums', 'ch_drums'), ('Vocals', 'ch_vocals'), ('Mix', 'ch_mix'), ('Beat Pulse', 'ch_beat_pulse'),
                  ('Bar Pulse', 'ch_bar_pulse'), ('Drop', 'ch_drop'), ('Energy', 'ch_energy'), ('None', 'ch__none')] + \
    [(lab, 'ch_' + h) for lab, _, h in EXTRA_TRACKS] + [('Toms', 'ch_toms'), ('Cymbals', 'ch_cymbals')] + \
    [('Intensity', 'ch_intensity'), ('Feel', 'ch_feel')] + \
    [('Bass Note', 'ch_bass_note'), ('Bass Pitch', 'ch_bass_pitch')]  # feel (songfeel.py), bass notes (songnotes.py)


# ------------------------------------------------------------------------------------ shared pieces
def data_inputs(g):
    g.panel('Data (set by Mixxer)', closed=True)
    g.inp('Spec Data', 'OBJECT', key='SpecData')
    g.inp('Wave Data', 'OBJECT', key='WaveData')
    g.inp('Chan Data', 'OBJECT', key='ChanData')
    g.inp('Start Frame', 'INT', 1, -100000, 100000, key='Start')
    g.inp('FPS', 'FLOAT', 24.0, 1.0, 240.0, key='FPS')
    g.inp('Wave Rate', 'FLOAT', 8000.0, 100.0, 96000.0, key='WaveRate')
    g.inp('Bands', 'INT', 64, 1, 512, key='Bands')
    g.end_panel()


class Ctx:
    """Data sockets + sampling helpers inside one tree."""

    def __init__(self, nb, g):
        self.nb, self.g = nb, g
        self.spec = nb.obj_geo(g.socket('SpecData'))
        self.wave = nb.obj_geo(g.socket('WaveData'))
        self.chan = nb.obj_geo(g.socket('ChanData'))
        self.frame = nb.sub(nb.scene_frame(), g.socket('Start'))  # song frame (float)
        ds = nb.domain_size(self.chan, 'MESH')
        self.n_frames = nb.out(ds, 'Point Count')
        self.last = nb.sub(self.n_frames, 1.0)

    def clamp_frame(self, f):
        return self.nb.out(self.nb.node('ShaderNodeClamp', {'Value': f, 'Min': 0.0, 'Max': self.last}))

    def chan_at(self, attr_name, frame):
        nb = self.nb
        fi = nb.float_to_int(self.clamp_frame(frame), 'FLOOR')
        return nb.sample_index(self.chan, nb.named(attr_name), fi)

    def spec_at(self, attr_socket, frame, band):
        """band: float 0..Bands-1 (rounded)."""
        nb = self.nb
        f = nb.float_to_int(self.clamp_frame(frame), 'FLOOR')
        b = nb.float_to_int(nb.clamp(band, 0.0, nb.sub(self.g.socket('Bands'), 1.0)), 'ROUND')
        idx = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY_ADD'})
        nb.set(idx, 0, f)
        nb.set(idx, 1, self.g.socket('Bands'))
        nb.set(idx, 2, b)
        return nb.sample_index(self.spec, nb.named_s(attr_socket), idx.outputs[0])

    def wave_at(self, attr_socket, t_sec):
        """Linear interpolation between waveform samples at time t (s)."""
        nb = self.nb
        s = nb.mul(t_sec, self.g.socket('WaveRate'))
        s0 = nb.math('FLOOR', s)
        fr = nb.sub(s, s0)
        i0 = nb.float_to_int(s0, 'FLOOR')
        i1 = nb.float_to_int(nb.add(s0, 1.0), 'FLOOR')
        val = nb.named_s(attr_socket)
        v0 = nb.sample_index(self.wave, val, i0)
        v1 = nb.sample_index(self.wave, val, i1)
        return nb.mixf(fr, v0, v1)


def _named_s(self, name_socket, data_type='FLOAT'):
    n = self.node('GeometryNodeInputNamedAttribute', props={'data_type': data_type})
    self.set(n, 'Name', name_socket)
    return n.outputs[0]


NB.named_s = _named_s


def _finish_tubes(nb, g, curves, scale_field, sides_socket, cyclic=None):
    if cyclic is not None:
        cy = nb.node('GeometryNodeSetSplineCyclic', {'Curve': curves, 'Cyclic': cyclic})
        curves = cy.outputs[0]
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': sides_socket, 'Radius': 1.0})
    c2m = nb.node('GeometryNodeCurveToMesh', {'Curve': curves, 'Profile Curve': prof.outputs['Curve'],
                                               'Scale': scale_field, 'Fill Caps': True})
    sm = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': c2m.outputs[0], 'Shade Smooth': True})
    gl = nb.store(sm.outputs[0], 'mx_glow', 1.0)
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': gl, 'Material': g.socket('Material')})
    return mat.outputs[0]


def _curtain(nb, g, curves, enable, depth=30.0):
    """Hidden lines: each curve extruded straight down as matte black, so nearer lines hide farther ones."""
    edges = nb.node('GeometryNodeCurveToMesh', {'Curve': curves})
    # Offset is an implicit-field socket (its default is the normal): it must be linked, a plain value is ignored
    ext = nb.node('GeometryNodeExtrudeMesh', props={'mode': 'EDGES'},
                  inputs={'Mesh': edges.outputs[0], 'Offset': nb.xyz(0.0, 0.0, -1.0), 'Offset Scale': depth,
                          'Individual': False})
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': ext.outputs['Mesh'], 'Material': g.socket('CurtainMat')})
    sw = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'}, inputs={'Switch': enable, 'True': mat.outputs[0]})
    return sw.outputs[0]


def _join(nb, *geos):
    j = nb.node('GeometryNodeJoinGeometry')
    for x in geos:
        nb.link(x, j.inputs[0])
    return j.outputs[0]


def _menu_default(g, key, value):
    try:
        g.items[key].default_value = value
    except Exception as e:  # menus get their items from the linked switch
        print('Mixxer: menu default %s=%s failed: %s' % (key, value, e))


def _rot_y(nb, vec, angle):
    rot = nb.node('FunctionNodeAxisAngleToRotation', {'Axis': (0.0, 1.0, 0.0), 'Angle': angle})
    r = nb.node('FunctionNodeRotateVector', {'Vector': vec, 'Rotation': rot.outputs[0]})
    return r.outputs[0]


# ------------------------------------------------------------------------------------ MX Scope
def build_scope():
    t = new_tree('MX Scope')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', description='Which waveform drives the shape', key='Source')
    g.inp('React To', 'MENU', description='Channel for the kick pulse', key='React')
    g.panel('Shape')
    g.inp('Shape', 'MENU', key='Shape')
    g.inp('Points', 'INT', 480, 16, 4096)
    g.inp('Width', 'FLOAT', 9.0, 0.0, 200.0, subtype='DISTANCE')
    g.inp('Radius', 'FLOAT', 2.6, 0.0, 100.0, subtype='DISTANCE')
    g.inp('Turns', 'FLOAT', 3.0, 0.25, 40.0)
    g.inp('Window (ms)', 'FLOAT', 70.0, 1.0, 3000.0, key='Window')
    g.inp('Amplitude', 'FLOAT', 1.1, 0.0, 30.0)
    g.inp('End Taper', 'FLOAT', 0.12, 0.0, 0.5, subtype='FACTOR', key='Taper')
    g.inp('Smoothing (ms)', 'FLOAT', 0.6, 0.0, 50.0, description='Averages the waveform over this span: '
          'higher = calmer, rounder curves', key='Smooth')
    g.panel('Trails')
    g.inp('Trails', 'INT', 20, 1, 400)
    g.inp('Trail Step (frames)', 'FLOAT', 1.5, 0.05, 120.0, key='Step')
    g.inp('Trail Spacing', 'FLOAT', 0.42, -20.0, 20.0, subtype='DISTANCE', key='Spacing')
    g.inp('Trail Direction', 'MENU', key='Dir')
    g.inp('Trail Fade', 'FLOAT', 0.88, 0.0, 1.0, subtype='FACTOR', key='Fade')
    g.panel('Look')
    g.inp('Thickness', 'FLOAT', 0.022, 0.0, 2.0, subtype='DISTANCE')
    g.inp('Thickness by Level', 'FLOAT', 0.6, 0.0, 4.0, key='ThickLvl')
    g.inp('Tube Sides', 'INT', 6, 3, 32, key='Sides')
    g.inp('Hidden Lines', 'BOOL', False, description='Line shape: each trail hides the trails behind it (black '
          'curtain under every line)', key='Hidden')
    g.inp('Material', 'MATERIAL')
    g.inp('Curtain Material', 'MATERIAL', key='CurtainMat')
    g.panel('Motion')
    g.inp('Kick Pulse', 'FLOAT', 0.12, 0.0, 3.0, key='Kick')
    g.inp('Bass Swell', 'FLOAT', 0.35, 0.0, 6.0, key='Swell')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.0, -8.0, 8.0, key='Spin')
    data_inputs(g)
    gi, go = g.nodes(nb)
    C = Ctx(nb, g)
    P, K = g.socket('Points'), g.socket('Trails')
    src = nb.menu_switch(g.socket('Source'), WAVE_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    shape_menu = g.socket('Shape')
    nb.next_col()
    count = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY'})
    nb.set(count, 0, P)
    nb.set(count, 1, K)
    idx = nb.index()
    i = nb.math('FLOORED_MODULO', idx, P)
    k = nb.math('FLOOR', nb.div(idx, P))
    u = nb.div(i, nb.math('MAXIMUM', nb.sub(P, 1.0), 1.0))
    age = nb.div(k, nb.math('MAXIMUM', nb.sub(K, 1.0), 1.0))
    fps = g.socket('FPS')
    f_k = nb.sub(C.frame, nb.mul(k, g.socket('Step')))           # this trail's frame
    tw = nb.sub(nb.div(f_k, fps), nb.mul(nb.div(g.socket('Window'), 1000.0), nb.sub(1.0, u)))
    nb.next_col()
    sm = nb.div(g.socket('Smooth'), 2000.0)
    taps = [C.wave_at(src, nb.madd(sm, float(o), tw)) for o in (-2, -1, 0, 1, 2)]
    acc = taps[0]
    for tp_ in taps[1:]:
        acc = nb.add(acc, tp_)
    v = nb.mul(acc, 0.2)
    edge = nb.math('MINIMUM', u, nb.sub(1.0, u))
    taper = nb.map_range(edge, 0.0, nb.math('MAXIMUM', g.socket('Taper'), 1e-4), 0.0, 1.0, interp='SMOOTHSTEP')
    kick = C.chan_at_s(react, f_k)
    bass = C.chan_at('ch_bass', f_k)
    beat = C.chan_at('ch_beat', f_k)
    amp = nb.mul(g.socket('Amplitude'), nb.madd(g.socket('Swell'), bass, 1.0))
    sc = nb.madd(g.socket('Kick'), kick, 1.0)
    val = nb.mul(nb.mul(v, amp), taper)
    spin = nb.mul(nb.mul(g.socket('Spin'), nb.div(beat, 4.0)), 2 * math.pi)
    nb.next_col()
    # line
    x_line = nb.mul(nb.mul(nb.sub(u, 0.5), g.socket('Width')), sc)
    p_line = _rot_y(nb, nb.xyz(x_line, 0.0, val), spin)
    # ring
    th = nb.add(nb.mul(u, 2 * math.pi), spin)
    r_ring = nb.madd(g.socket('Radius'), sc, val)
    p_ring = nb.xyz(nb.mul(r_ring, nb.math('COSINE', th)), 0.0, nb.mul(r_ring, nb.math('SINE', th)))
    # spiral
    th2 = nb.add(nb.mul(nb.mul(u, g.socket('Turns')), 2 * math.pi), spin)
    r_sp = nb.add(nb.mul(nb.mul(g.socket('Radius'), sc), nb.madd(u, 0.85, 0.15)), val)
    p_sp = nb.xyz(nb.mul(r_sp, nb.math('COSINE', th2)), 0.0, nb.mul(r_sp, nb.math('SINE', th2)))
    shape_i = nb.menu_switch(shape_menu, [('Line', 0), ('Ring', 1), ('Spiral', 2)], data_type='INT')
    pos = nb.index_switch(shape_i, [p_line, p_ring, p_sp], data_type='VECTOR')
    nb.next_col()
    sp = nb.mul(k, g.socket('Spacing'))
    off_back = nb.xyz(0.0, sp, 0.0)
    off_up = nb.xyz(0.0, 0.0, sp)
    grow = nb.madd(sp, 0.25, 1.0)
    p_back = nb.vmath('ADD', pos, off_back)
    p_up = nb.vmath('ADD', pos, off_up)
    p_grow = nb.vmath('SCALE', pos, scale=grow)
    pos2 = nb.menu_switch(g.socket('Dir'), [('Back', p_back), ('Up', p_up), ('Grow', p_grow)], data_type='VECTOR')
    pts = nb.node('GeometryNodePoints', {'Count': count.outputs[0], 'Position': pos2, 'Radius': 0.01})
    absval = nb.math('ABSOLUTE', nb.mul(v, taper))
    geo = nb.store(pts.outputs[0], 'mx_val', nb.madd(kick, 0.35, absval))
    geo = nb.store(geo, 'mx_age', age)
    geo = nb.store(geo, 'mx_u', u)
    geo = nb.store(geo, 'mx_kick', kick)
    nb.next_col()
    gid = nb.float_to_int(k, 'FLOOR')
    p2c = nb.node('GeometryNodePointsToCurves', {'Points': geo, 'Curve Group ID': gid, 'Weight': i})
    is_ring = nb.compare('EQUAL', shape_i, 1, data_type='INT')
    thick = nb.mul(nb.mul(g.socket('Thickness'), nb.sub(1.0, nb.mul(g.socket('Fade'), age))),
                   nb.madd(absval, g.socket('ThickLvl'), 1.0))
    tubes = _finish_tubes(nb, g, p2c.outputs[0], thick, g.socket('Sides'), is_ring)
    line_only = nb.out(nb.node('FunctionNodeBooleanMath', props={'operation': 'AND'},
                               inputs={0: g.socket('Hidden'), 1: nb.compare('EQUAL', shape_i, 0, data_type='INT')}))
    out = _join(nb, _curtain(nb, g, p2c.outputs[0], line_only), tubes)
    nb.link(out, g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'Shape', 'Line')
    _menu_default(g, 'Dir', 'Back')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = GROUP_VERSION
    return t


def _chan_at_s(self, name_socket, frame):
    nb = self.nb
    fi = nb.float_to_int(self.clamp_frame(frame), 'FLOOR')
    return nb.sample_index(self.chan, nb.named_s(name_socket), fi)


Ctx.chan_at_s = _chan_at_s


# ------------------------------------------------------------------------------------ MX XY
def build_xy():
    t = new_tree('MX XY')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source')
    g.inp('Mode', 'MENU', description='Goniometer: mid up, side across. XY: left vs right. Delay: the signal vs '
                                      'itself a few ms earlier (works for mono stems)', key='Mode')
    g.inp('Delay (ms)', 'FLOAT', 2.2, 0.05, 50.0, key='Delay')
    g.inp('React To', 'MENU', key='React')
    g.panel('Shape')
    g.inp('Points', 'INT', 700, 16, 8000)
    g.inp('Window (ms)', 'FLOAT', 45.0, 1.0, 2000.0, key='Window')
    g.inp('Scale', 'FLOAT', 2.6, 0.0, 50.0)
    g.inp('Depth', 'FLOAT', 1.6, -50.0, 50.0, subtype='DISTANCE', description='Time runs along Y over this distance')
    g.inp('Twist (turns)', 'FLOAT', 0.0, -10.0, 10.0, key='Twist')
    g.inp('Smoothing (ms)', 'FLOAT', 0.4, 0.0, 30.0, key='Smooth', description='Averages the signal: calmer figures')
    g.panel('Trails')
    g.inp('Trails', 'INT', 6, 1, 200)
    g.inp('Trail Step (frames)', 'FLOAT', 1.0, 0.05, 120.0, key='Step')
    g.inp('Trail Spacing', 'FLOAT', 0.7, -20.0, 20.0, subtype='DISTANCE', key='Spacing')
    g.inp('Trail Fade', 'FLOAT', 0.9, 0.0, 1.0, subtype='FACTOR', key='Fade')
    g.panel('Look')
    g.inp('Thickness', 'FLOAT', 0.012, 0.0, 2.0, subtype='DISTANCE')
    g.inp('Tube Sides', 'INT', 5, 3, 32, key='Sides')
    g.inp('Material', 'MATERIAL')
    g.panel('Motion')
    g.inp('Kick Pulse', 'FLOAT', 0.2, 0.0, 3.0, key='Kick')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.0, -8.0, 8.0, key='Spin')
    data_inputs(g)
    gi, go = g.nodes(nb)
    C = Ctx(nb, g)
    P, K = g.socket('Points'), g.socket('Trails')
    srcs = [('Mix (stereo)', 'wave_mix')] + [s for s in WAVE_SOURCES if s[0] not in ('Mix', 'Mix Left', 'Mix Right')]
    src = nb.menu_switch(g.socket('Source'), srcs)
    is_mix = nb.switch('FLOAT', nb.compare('EQUAL', src, 'wave_mix', data_type='STRING'), 0.0, 1.0)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    nb.next_col()
    count = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY'})
    nb.set(count, 0, P)
    nb.set(count, 1, K)
    idx = nb.index()
    i = nb.math('FLOORED_MODULO', idx, P)
    k = nb.math('FLOOR', nb.div(idx, P))
    u = nb.div(i, nb.math('MAXIMUM', nb.sub(P, 1.0), 1.0))
    age = nb.div(k, nb.math('MAXIMUM', nb.sub(K, 1.0), 1.0))
    f_k = nb.sub(C.frame, nb.mul(k, g.socket('Step')))
    t_ = nb.sub(nb.div(f_k, g.socket('FPS')), nb.mul(nb.div(g.socket('Window'), 1000.0), nb.sub(1.0, u)))
    nb.next_col()
    sm_ = nb.div(g.socket('Smooth'), 2000.0)

    def smooth(attr, tt):
        acc = None
        for o_ in (-1, 0, 1):
            v_ = C.wave_at(attr, nb.madd(sm_, float(o_), tt))
            acc = v_ if acc is None else nb.add(acc, v_)
        return nb.div(acc, 3.0)
    L = smooth(nb.out(nb.node('FunctionNodeInputString', props={'string': 'wave_mix_l'})), t_)
    R = smooth(nb.out(nb.node('FunctionNodeInputString', props={'string': 'wave_mix_r'})), t_)
    m0 = smooth(src, t_)
    m1 = smooth(src, nb.sub(t_, nb.div(g.socket('Delay'), 1000.0)))
    # stems are mono: their 'left/right' are the signal and its delayed copy
    Lx = nb.mixf(is_mix, m0, L)
    Rx = nb.mixf(is_mix, m1, R)
    gx = nb.mul(nb.sub(Lx, Rx), 0.7071)
    gy = nb.mul(nb.add(Lx, Rx), 0.7071)
    xy = nb.menu_switch(g.socket('Mode'), [('Goniometer', nb.xyz(gx, 0.0, gy)), ('XY', nb.xyz(Lx, 0.0, Rx)),
                                           ('Delay', nb.xyz(m0, 0.0, m1))], data_type='VECTOR')
    kick = C.chan_at_s(react, f_k)
    beat = C.chan_at('ch_beat', f_k)
    sc = nb.mul(g.socket('Scale'), nb.madd(g.socket('Kick'), kick, 1.0))
    p = nb.vmath('SCALE', xy, scale=sc)
    twist = nb.add(nb.mul(nb.mul(g.socket('Twist'), u), 2 * math.pi),
                   nb.mul(nb.mul(g.socket('Spin'), nb.div(beat, 4.0)), 2 * math.pi))
    p = _rot_y(nb, p, twist)
    yoff = nb.add(nb.mul(nb.sub(u, 0.5), g.socket('Depth')), nb.mul(k, g.socket('Spacing')))
    p = nb.vmath('ADD', p, nb.xyz(0.0, yoff, 0.0))
    pts = nb.node('GeometryNodePoints', {'Count': count.outputs[0], 'Position': p, 'Radius': 0.01})
    lvl = nb.vmath('LENGTH', xy)
    geo = nb.store(pts.outputs[0], 'mx_val', nb.madd(kick, 0.3, nb.mul(lvl, 0.8)))
    geo = nb.store(geo, 'mx_age', age)
    geo = nb.store(geo, 'mx_u', u)
    geo = nb.store(geo, 'mx_kick', kick)
    nb.next_col()
    p2c = nb.node('GeometryNodePointsToCurves', {'Points': geo, 'Curve Group ID': nb.float_to_int(k), 'Weight': i})
    thick = nb.mul(g.socket('Thickness'), nb.sub(1.0, nb.mul(g.socket('Fade'), age)))
    out = _finish_tubes(nb, g, p2c.outputs[0], thick, g.socket('Sides'))
    nb.link(out, g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix (stereo)')
    _menu_default(g, 'Mode', 'Goniometer')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = GROUP_VERSION
    return t


# ------------------------------------------------------------------------------------ MX Spectrum
def build_spectrum():
    t = new_tree('MX Spectrum')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source')
    g.inp('React To', 'MENU', key='React')
    g.panel('Shape')
    g.inp('Mode', 'MENU', key='Mode')
    g.inp('Columns', 'INT', 48, 2, 64, description='Frequency bands used (low to high)')
    g.inp('Mirror', 'BOOL', True, description='Symmetric: lows in the middle, highs at both edges')
    g.inp('Width', 'FLOAT', 12.0, 0.0, 200.0, subtype='DISTANCE')
    g.inp('Height', 'FLOAT', 2.6, 0.0, 50.0, subtype='DISTANCE')
    g.inp('Ring Radius', 'FLOAT', 2.4, 0.0, 50.0, subtype='DISTANCE', key='RingR')
    g.inp('Curve', 'FLOAT', 1.6, 0.25, 6.0, description='Shapes the bars: higher = only peaks stand up')
    g.panel('History')
    g.inp('Rows', 'INT', 48, 1, 400)
    g.inp('Row Step (frames)', 'FLOAT', 1.0, 0.05, 120.0, key='Step')
    g.inp('Depth', 'FLOAT', 14.0, -200.0, 200.0, subtype='DISTANCE')
    g.inp('Fade', 'FLOAT', 0.75, 0.0, 1.0, subtype='FACTOR')
    g.panel('Look')
    g.inp('Thickness', 'FLOAT', 0.018, 0.0, 2.0, subtype='DISTANCE', description='Line radius (Lines mode)')
    g.inp('Bar Size', 'FLOAT', 0.72, 0.05, 1.0, subtype='FACTOR', key='BarW')
    g.inp('Tube Sides', 'INT', 5, 3, 16, key='Sides')
    g.inp('Hidden Lines', 'BOOL', True, description='Lines mode: each row hides the rows behind it (black '
          'curtain under every line, the "Unknown Pleasures" look)', key='Hidden')
    g.inp('Material', 'MATERIAL')
    g.inp('Curtain Material', 'MATERIAL', key='CurtainMat')
    g.panel('Motion')
    g.inp('Kick Pulse', 'FLOAT', 0.18, 0.0, 3.0, key='Kick')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.0, -8.0, 8.0, key='Spin')
    data_inputs(g)
    gi, go = g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    Bn = g.socket('Columns')
    mirror = g.socket('Mirror')
    cols = nb.out(nb.node('GeometryNodeSwitch', props={'input_type': 'INT'},
                          inputs={'Switch': mirror, 'False': Bn, 'True': nb.mul(Bn, 2.0)}))
    Kr = g.socket('Rows')
    nb.next_col()
    count = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY'})
    nb.set(count, 0, cols)
    nb.set(count, 1, Kr)
    idx = nb.index()
    c = nb.math('FLOORED_MODULO', idx, cols)
    k = nb.math('FLOOR', nb.div(idx, cols))
    # column -> band (mirror: lows in the centre)
    c_m = nb.math('ABSOLUTE', nb.sub(c, nb.sub(Bn, 0.5)))
    c_m = nb.sub(c_m, 0.5)
    band_c = nb.switch('FLOAT', mirror, c, c_m)
    bandf = nb.mul(band_c, nb.div(nb.sub(g.socket('Bands'), 1.0), nb.math('MAXIMUM', nb.sub(Bn, 1.0), 1.0)))
    uc = nb.div(c, nb.math('MAXIMUM', nb.sub(cols, 1.0), 1.0))
    age = nb.div(k, nb.math('MAXIMUM', nb.sub(Kr, 1.0), 1.0))
    f_k = nb.sub(C.frame, nb.mul(k, g.socket('Step')))
    nb.next_col()
    v = C.spec_at(src, f_k, bandf)
    v = nb.math('POWER', nb.math('MAXIMUM', v, 0.0), g.socket('Curve'))
    kick = C.chan_at_s(react, f_k)
    beat = C.chan_at('ch_beat', f_k)
    h = nb.mul(nb.mul(v, g.socket('Height')), nb.madd(g.socket('Kick'), kick, 1.0))
    x = nb.mul(nb.sub(uc, 0.5), g.socket('Width'))
    y = nb.mul(nb.sub(age, 0.0), g.socket('Depth'))
    val = nb.madd(kick, 0.25, v)
    nb.next_col()
    # --- terrain / lines: a point per (column, row) at height h
    p_surf = nb.xyz(x, y, h)
    pts = nb.node('GeometryNodePoints', {'Count': count.outputs[0], 'Position': p_surf, 'Radius': 0.01})
    geo = nb.store(pts.outputs[0], 'mx_val', val)
    geo = nb.store(geo, 'mx_age', age)
    geo = nb.store(geo, 'mx_u', uc)
    geo = nb.store(geo, 'mx_kick', kick)
    # lines: one curve per row
    p2c = nb.node('GeometryNodePointsToCurves', {'Points': geo, 'Curve Group ID': nb.float_to_int(k), 'Weight': c})
    thick = nb.mul(g.socket('Thickness'), nb.sub(1.0, nb.mul(g.socket('Fade'), age)))
    lines_t = _finish_tubes(nb, g, p2c.outputs[0], thick, g.socket('Sides'))
    lines = _join(nb, _curtain(nb, g, p2c.outputs[0], g.socket('Hidden')), lines_t)
    # terrain: grid surface with the same layout
    nb.next_col()
    grid = nb.node('GeometryNodeMeshGrid', {'Size X': 1.0, 'Size Y': 1.0, 'Vertices X': cols, 'Vertices Y': Kr})
    gpos = nb.position()
    gx, gy, _ = nb.sep(gpos)
    gc = nb.math('ROUND', nb.mul(nb.add(gx, 0.5), nb.sub(cols, 1.0)))
    gk = nb.math('ROUND', nb.mul(nb.add(gy, 0.5), nb.sub(Kr, 1.0)))
    gidx = nb.float_to_int(nb.madd(gk, cols, gc), 'ROUND')
    tp = nb.sample_index(geo, nb.position(), gidx, data_type='FLOAT_VECTOR')
    setp = nb.node('GeometryNodeSetPosition', {'Geometry': grid.outputs['Mesh'], 'Position': tp})
    tg = setp.outputs[0]
    for an in ('mx_val', 'mx_age', 'mx_u', 'mx_kick'):
        tg = nb.store(tg, an, nb.sample_index(geo, nb.named(an), gidx))
    tg = nb.store(tg, 'mx_glow', 1.0)
    tsm = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': tg, 'Shade Smooth': True})
    terrain = nb.node('GeometryNodeSetMaterial', {'Geometry': tsm.outputs[0], 'Material': g.socket('Material')})
    # bars: a box per point, base on the floor
    nb.next_col()
    slot_w = nb.div(g.socket('Width'), nb.math('MAXIMUM', cols, 1.0))
    slot_d = nb.div(g.socket('Depth'), nb.math('MAXIMUM', Kr, 1.0))
    bw = nb.mul(slot_w, g.socket('BarW'))
    bd = nb.math('ABSOLUTE', nb.mul(slot_d, g.socket('BarW')))
    bd = nb.switch('FLOAT', nb.compare('LESS_EQUAL', Kr, 1.0), bd, bw)
    hh = nb.math('MAXIMUM', h, 0.004)
    cube = nb.node('GeometryNodeMeshCube', {'Size': (1.0, 1.0, 1.0)})
    shift = nb.node('GeometryNodeTransform', {'Geometry': cube.outputs['Mesh'], 'Translation': (0.0, 0.0, 0.5)})
    # bars glow at the top: mask = height within the bar, cubed
    _, _, cz = nb.sep(nb.position())
    shift_g = nb.store(shift.outputs[0], 'mx_glow', nb.math('POWER', cz, 3.0))
    bars_pts = nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Position': nb.xyz(x, y, 0.0)})
    iop = nb.node('GeometryNodeInstanceOnPoints', {'Points': bars_pts.outputs[0], 'Instance': shift_g,
                                                   'Scale': nb.xyz(bw, bd, hh)})
    real = nb.node('GeometryNodeRealizeInstances', {'Geometry': iop.outputs[0]})
    bars = nb.node('GeometryNodeSetMaterial', {'Geometry': real.outputs[0], 'Material': g.socket('Material')})
    # ring: radial bars around a circle in the X/Z plane, rows recede back
    nb.next_col()
    th = nb.add(nb.mul(uc, 2 * math.pi), nb.mul(nb.mul(g.socket('Spin'), nb.div(beat, 4.0)), 2 * math.pi))
    rot = nb.node('FunctionNodeAxisAngleToRotation', {'Axis': (0.0, -1.0, 0.0), 'Angle': th})
    rr = nb.math('MAXIMUM', g.socket('RingR'), 0.0)
    ring_pos = nb.xyz(nb.mul(rr, nb.math('COSINE', th)), y, nb.mul(rr, nb.math('SINE', th)))
    ring_pts = nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Position': ring_pos})
    circ = nb.mul(nb.mul(rr, 2 * math.pi), nb.div(g.socket('BarW'), nb.math('MAXIMUM', cols, 1.0)))
    rcube = nb.node('GeometryNodeTransform', {'Geometry': cube.outputs['Mesh'], 'Translation': (0.5, 0.0, 0.0)})
    rx, _, _ = nb.sep(nb.position())
    rcube_g = nb.store(rcube.outputs[0], 'mx_glow', nb.math('POWER', rx, 3.0))
    riop = nb.node('GeometryNodeInstanceOnPoints', {'Points': ring_pts.outputs[0], 'Instance': rcube_g,
                                                    'Rotation': rot.outputs[0],
                                                    'Scale': nb.xyz(hh, nb.math('MAXIMUM', nb.mul(bd, 0.5), 0.02),
                                                                    circ)})
    rreal = nb.node('GeometryNodeRealizeInstances', {'Geometry': riop.outputs[0]})
    ring = nb.node('GeometryNodeSetMaterial', {'Geometry': rreal.outputs[0], 'Material': g.socket('Material')})
    out = nb.menu_switch(g.socket('Mode'), [('Terrain', terrain.outputs[0]), ('Lines', lines),
                                            ('Bars', bars.outputs[0]), ('Ring', ring.outputs[0])],
                         data_type='GEOMETRY')
    nb.link(out, g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'Mode', 'Lines')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = GROUP_VERSION
    return t


# ------------------------------------------------------------------------------------ MX Orb
def build_orb():
    t = new_tree('MX Orb')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source')
    g.inp('React To', 'MENU', key='React')
    g.panel('Shape')
    g.inp('Radius', 'FLOAT', 1.6, 0.0, 50.0, subtype='DISTANCE')
    g.inp('Detail', 'INT', 5, 1, 7, description='Icosphere subdivisions')
    g.inp('Spikes', 'FLOAT', 1.1, 0.0, 20.0, description='How far the spectrum pushes the surface out')
    g.inp('Curve', 'FLOAT', 1.8, 0.25, 6.0)
    g.inp('Noise', 'FLOAT', 0.25, 0.0, 5.0, description='Bass-driven turbulence')
    g.inp('Noise Scale', 'FLOAT', 1.4, 0.01, 20.0, key='NScale')
    g.panel('Motion')
    g.inp('Kick Pulse', 'FLOAT', 0.18, 0.0, 3.0, key='Kick')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.125, -8.0, 8.0, key='Spin')
    g.inp('Material', 'MATERIAL')
    data_inputs(g)
    gi, go = g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    ico = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': g.socket('Detail')})
    pos = nb.position()
    px, py, pz = nb.sep(pos)
    lat = nb.math('ARCSINE', nb.clamp(pz, -1.0, 1.0))  # -pi/2..pi/2
    # each patch of the surface listens to its own band (a slow noise field), so the orb moves like liquid
    bn = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '3D'},
                 inputs={'Vector': pos, 'Scale': 1.1, 'Detail': 1.0, 'Roughness': 0.4})
    band = nb.mul(nb.map_range(nb.out(bn, 'Factor'), 0.3, 0.7, 0.0, 1.0), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.8))
    v = C.spec_at(src, C.frame, band)
    v = nb.math('POWER', nb.math('MAXIMUM', v, 0.0), g.socket('Curve'))
    kick = C.chan_at_s(react, C.frame)
    bass = C.chan_at('ch_bass', C.frame)
    beat = C.chan_at('ch_beat', C.frame)
    noise = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '4D'},
                    inputs={'Vector': nb.vmath('SCALE', pos, scale=g.socket('NScale')),
                            'W': nb.div(C.frame, 40.0), 'Scale': 1.0, 'Detail': 2.0})
    nz = nb.sub(nb.out(noise, 'Factor'), 0.5)
    r = nb.mul(g.socket('Radius'), nb.madd(g.socket('Kick'), kick, 1.0))
    disp = nb.add(nb.mul(v, g.socket('Spikes')), nb.mul(nb.mul(nz, g.socket('Noise')), nb.madd(bass, 2.0, 0.3)))
    newp = nb.vmath('SCALE', pos, scale=nb.add(r, disp))
    newp = _rot_y(nb, newp, nb.mul(nb.mul(g.socket('Spin'), nb.div(beat, 4.0)), 2 * math.pi))
    sp = nb.node('GeometryNodeSetPosition', {'Geometry': ico.outputs['Mesh'], 'Position': newp})
    geo = nb.store(sp.outputs[0], 'mx_val', nb.madd(kick, 0.3, v))
    geo = nb.store(geo, 'mx_age', 0.0)
    geo = nb.store(geo, 'mx_u', nb.div(nb.add(lat, math.pi / 2), math.pi))
    geo = nb.store(geo, 'mx_kick', kick)
    geo = nb.store(geo, 'mx_glow', 1.0)
    sm = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': geo, 'Shade Smooth': True})
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': sm.outputs[0], 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = GROUP_VERSION
    return t


BUILDERS = {'MX Scope': build_scope, 'MX XY': build_xy, 'MX Spectrum': build_spectrum, 'MX Orb': build_orb}


def _version(name):
    """The version a group's builder makes (the newer groups keep their own, so changing one doesn't rebuild all)."""
    return getattr(BUILDERS.get(name), 'version', GROUP_VERSION)


def _menus(tree):
    return [it for it in tree.interface.items_tree if getattr(it, 'item_type', '') == 'SOCKET' and
            it.in_out == 'INPUT' and it.socket_type == 'NodeSocketMenu']


def _users(tree):
    return [(o, m) for o in bpy.data.objects for m in o.modifiers
            if m.type == 'NODES' and m.node_group is not None and m.node_group == tree]


def _menu_value(m, ident):
    try:
        return getattr(m.properties.inputs, ident).value or ''
    except Exception:
        return ''


def _first_item(tree, ident):
    """The first choice of a menu input: from the Menu Switch it drives."""
    for n in tree.nodes:
        if n.bl_idname == 'GeometryNodeMenuSwitch' and len(n.enum_items):
            s = n.inputs.get('Menu')
            if s is not None and s.is_linked and s.links[0].from_socket.identifier == ident:
                return n.enum_items[0].name
    return ''


def _inputs(tree):
    return [it for it in tree.interface.items_tree if getattr(it, 'item_type', '') == 'SOCKET' and
            it.in_out == 'INPUT' and it.socket_type != 'NodeSocketGeometry']


def _get(m, ident):
    try:
        v = getattr(m.properties.inputs, ident).value
    except Exception:
        return None
    if v is None or isinstance(v, (str, bool, int, float, bpy.types.ID)):
        return v
    try:
        return tuple(v)                         # vectors, colours
    except Exception:
        return v


def _snapshot(tree):
    """Every input of every visualizer using the tree, by input NAME. Blender 5.2 resets a modifier's inputs to zero
    when its node group is swapped for a rebuilt one (and a rebuilt menu gives its items new identifiers), so a
    newer Mixxer opening an older file would otherwise leave its visualizers empty."""
    if tree is None:
        return []
    its = [(it.name, it.identifier) for it in _inputs(tree)]
    return [(o.name, m.name, {nm: _get(m, ident) for nm, ident in its}) for o, m in _users(tree)]


def _restore(tree, snap):
    by = {(o, m): v for o, m, v in snap}
    for o, m in _users(tree):
        vals = by.get((o.name, m.name))
        if vals is None:
            continue
        for it in _inputs(tree):
            slot = getattr(m.properties.inputs, it.identifier, None)
            if slot is None:
                continue
            menu = it.socket_type == 'NodeSocketMenu'
            if it.name in vals:
                v = vals[it.name]
            else:                               # an input this version added: its default
                try:
                    v = it.default_value
                except Exception:
                    v = None
            if menu:
                v = v or _first_item(tree, it.identifier)
                if not v:
                    continue
            elif v is None and not isinstance(getattr(slot, 'value', 0), (bpy.types.ID, type(None))):
                continue
            try:
                slot.value = v
            except Exception:
                if menu:                        # a choice the new menu no longer has: its first one
                    try:
                        slot.value = _first_item(tree, it.identifier)
                    except Exception:
                        pass
        o.update_tag()


def ensure(name, force=False):
    t = bpy.data.node_groups.get(name)
    if t is None or force or t.get('mx_version') != _version(name):
        snap = _snapshot(t)
        t = BUILDERS[name]()
        _restore(t, snap)
    return t


def repair_menus():
    """Visualizers whose menus match nothing (a file saved after a group was rebuilt without carrying the choices
    over) get each menu's first choice again, so they show something."""
    n = 0
    for name in BUILDERS:
        t = bpy.data.node_groups.get(name)
        if t is None:
            continue
        for o, m in _users(t):
            fixed = 0
            for it in _menus(t):
                if not _menu_value(m, it.identifier):
                    first = _first_item(t, it.identifier)
                    if first:
                        try:
                            getattr(m.properties.inputs, it.identifier).value = first
                            fixed += 1
                        except Exception:
                            pass
            if fixed:
                o.update_tag()
                n += fixed
    return n


def ensure_all(force=False):
    """Every group in use (or missing among the four basic ones) at its current version. The newer groups (logo,
    pyro) are only made when a layer needs them."""
    out = {}
    for n in BUILDERS:
        if n in CORE or bpy.data.node_groups.get(n) is not None:
            out[n] = ensure(n, force)
    repair_menus()
    return out


CORE = ('MX Scope', 'MX XY', 'MX Spectrum', 'MX Orb')
from . import groups_extra  # noqa: E402  (its builders use this module's helpers)
BUILDERS.update(groups_extra.BUILDERS)
from . import balls  # noqa: E402  (MX Balls: any visualizer as balls)
BUILDERS.update(balls.BUILDERS)
from . import groups_art  # noqa: E402  (the artists' visualizers and set pieces: comets, glyphs, sigil ...)
BUILDERS.update(groups_art.BUILDERS)
from . import groups_v26  # noqa: E402  (v26: the artists' patterns, tunnels and repeats as visualizers)
BUILDERS.update(groups_v26.BUILDERS)
from . import groups_sets_v26a, groups_sets_v26b  # noqa: E402  (v26: the new sets' pieces: tunnels, rows ...)
BUILDERS.update(groups_sets_v26a.BUILDERS)
BUILDERS.update(groups_sets_v26b.BUILDERS)
# v27: the visualizers of the Looks from the artists' skills, the new sets' pieces and the rigs' dust
from . import groups_rigs, groups_sets_v27, groups_v27a, groups_v27b, groups_v27c, groups_v27d  # noqa: E402
for _m in (groups_v27a, groups_v27b, groups_v27c, groups_v27d, groups_sets_v27, groups_rigs):
    BUILDERS.update(_m.BUILDERS)
# v28: Ducky 3D's techniques as Looks that are the whole preset on their own
from . import groups_v28a, groups_v28b, groups_v28c  # noqa: E402
for _m in (groups_v28a, groups_v28b, groups_v28c):
    BUILDERS.update(_m.BUILDERS)
# v29: tunnels whose light the music drives down them, and lights from within (Ducky 3D, CGMatter)
from . import groups_v29a, groups_v29b, groups_v29c  # noqa: E402
for _m in (groups_v29a, groups_v29b, groups_v29c):
    BUILDERS.update(_m.BUILDERS)
# v30: more of Ducky 3D's tutorials (the HUD fly-through, the cable bundle, the isoline landscape)
from . import groups_v30  # noqa: E402
BUILDERS.update(groups_v30.BUILDERS)
# v31: more of Ducky 3D's tutorials (his wavy tile flight)
from . import groups_v31  # noqa: E402
BUILDERS.update(groups_v31.BUILDERS)
# v32: more of Ducky 3D's tutorials (his crackle plates, his shattered ring orbit)
from . import groups_v32  # noqa: E402
BUILDERS.update(groups_v32.BUILDERS)
# v33: the round-6 variants (broken shards flying)
from . import groups_v33  # noqa: E402
BUILDERS.update(groups_v33.BUILDERS)
# v33, wave 2: the energy blaster, the glyph street, the wall of sets, the pixel sort, the fibre eye
from . import groups_v33b  # noqa: E402
BUILDERS.update(groups_v33b.BUILDERS)
# v34: the corona tunnel, the radar scope
from . import groups_v34  # noqa: E402
BUILDERS.update(groups_v34.BUILDERS)
# v35: the artists studied least - the tesseract, the fusion core, the hair tunnel, the LED cathedral, the shaft, the
# dungeon, the hologram globe
from . import groups_v35  # noqa: E402
BUILDERS.update(groups_v35.BUILDERS)
# v36: Cinematic Cookie's shots - the memory smear, sea and scatter, the light burst, the line world, the point scan,
# the wire tangle, the moon, the sky, the painted town, the vortex - and the door grid
from . import groups_v36  # noqa: E402
BUILDERS.update(groups_v36.BUILDERS)
from . import groups_v36b  # noqa: E402
BUILDERS.update(groups_v36b.BUILDERS)
# v37: Bad Normals' shots (and the round-10 changes, in their own groups' files)
from . import groups_v37  # noqa: E402
BUILDERS.update(groups_v37.BUILDERS)
# v38: the round-11 variations - the extrude fractal tiling a tunnel, sphere, corridor or field; the hologram corners
from . import groups_v38  # noqa: E402
BUILDERS.update(groups_v38.BUILDERS)
# v43: the Fusion Blends - Corona Burst's wisps along the Hopf fibres
from . import groups_v43  # noqa: E402
BUILDERS.update(groups_v43.BUILDERS)
# v44: the Song Machines - the drum pattern as a city, the beat clock as an orrery, ink rings, stereo wings
from . import groups_v44  # noqa: E402
BUILDERS.update(groups_v44.BUILDERS)
# v45: more Song Machines - ferrofluid, the stems' river, the voice's brush, the waveforms' knots, the kicks' sunflower
from . import groups_v45  # noqa: E402
BUILDERS.update(groups_v45.BUILDERS)
# v46: Song Machines 3 - the waves' tunnel, the knots' lasers (and the round-18 machines and variants)
from . import groups_v46  # noqa: E402
BUILDERS.update(groups_v46.BUILDERS)
# v47: Song Machines 4 - the beat-locked machines: the pendulum wave, the ball machine, the cube, the speaker wall
from . import groups_v47  # noqa: E402
BUILDERS.update(groups_v47.BUILDERS)
# v48: Song Machines 5 - the flip-disc board, the ripple tank, the harmonograph, the iris wall, the gimbal
from . import groups_v48  # noqa: E402
BUILDERS.update(groups_v48.BUILDERS)
# v49: Song Machines 6 - the clockwork, the press line, the strandbeest, the music box, the wave machine
from . import groups_v49  # noqa: E402
BUILDERS.update(groups_v49.BUILDERS)
# v50: Modular - the Cloner (simple shapes cloned and moved by the song) and the Screen (the song for a shader)
from . import groups_v50  # noqa: E402
BUILDERS.update(groups_v50.BUILDERS)
# v54: Modular 5 - Chaos (iterated maps: a fractal flame, an attractor, a Julia set) and Automaton (cellular automata)
from . import groups_v54  # noqa: E402
BUILDERS.update(groups_v54.BUILDERS)
from . import effects  # noqa: E402  (Visualizer Effects: the artists' audio-reactive effects you stack on one)
BUILDERS.update(effects.BUILDERS)
