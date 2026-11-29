"""Kinetic in Mixxer: the whole Kinetic panel (3D view > Sidebar > Kinetic) and Sync to the Music on top of it.

Kinetic (Sanctus Lab, v1.6.0) is bundled with Mixxer (mixxer/kinetic/): material effects, paint jobs, surface looks,
light FX and beacons, weather and sky, Ball Action and the rest work as in your own Blender. In a song it never
changes the song's frame range (its effects play over Start / Frames: 'This Section' and friends set them from the
arrangement), and its Preview (which would replace the song's render settings) stays out of the way.

Sync to the Music (a panel at the top of Kinetic) drives Kinetic's effects with Mixxer's baked channels through
simple-expression drivers (no Python at render time; scrubbing and renders are exact):

  Ball Action       the subject as balls (CC Ball Action in 3D, Kinetic's motions) moving with a channel: Fall,
                    Twist, Scatter, Explode ... = rest + amount x the channel, so the balls burst on every kick and
                    fall back in; the motions' clocks (Wave Phase, Glitch Step, Pop / Swarm / Chaos Time, Jitter
                    Step) run on the beat, the kicks or time
  Visualizer Balls  any visualizer as live balls (viz/balls.py), moving with a channel
  Light FX          selected lights pulse, strobe or flicker with a channel, or step through a palette on the bars
  Beacons           a rotating beacon that turns on the beat (a turn every N beats, the lens glow in step); a strobe
                    beacon that fires on the hits
  Glow Shell        a soft halo that glows with a channel
  Material FX       Kinetic's material effects (scan reveal, dissolve, hologram, glitch, strobe, LED skin ...)
                    driven by a channel, or sweeping once every bar
"""
import math

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty

from . import bake, transport

CHANNELS = [('kick', 'Kick', 'The kicks'), ('snare', 'Snare', 'The snares'), ('hats', 'Hi-hats', 'The hi-hats'),
            ('beat_pulse', 'Beat', 'Every beat (a flash that fades over the beat)'),
            ('bar_pulse', 'Bar', 'Every downbeat'), ('bass', 'Bass', 'The bass level'),
            ('drums', 'Drums', 'The drums level'), ('vocals', 'Vocals', 'The vocals level'),
            ('mix', 'Mix', 'The whole song\'s level'), ('energy', 'Energy', 'The song\'s energy'),
            ('drop', 'Drop', 'On in the drops'), ('toms', 'Toms', 'The toms (Split Drums)'),
            ('cymbals', 'Cymbals', 'The cymbals (Split Drums)'),
            ('intensity', 'Intensity', 'How intense the song is (0 calm .. 1 most intense)'),
            ('feel', 'Feel', 'How fast it feels against the tracked tempo (0.5 half time, 1, 2 double time)'),
            ('bass_note', 'Bass Note', 'Every new bass note (Track > Bass Notes)'),
            ('bass_pitch', 'Bass Pitch', 'How high the bass note is (0 lowest .. 1 highest; Track > Bass Notes)')]
CLOCKS = [('BEAT', 'Beat', 'The motion runs on the beat (at the pace it was made at, at 120 BPM)'),
          ('KICKS', 'Kicks', 'One step on every kick'),
          ('BAR', 'Bar', 'One step every bar'),
          ('TIME', 'Time', 'At Kinetic\'s own pace, whatever the song does')]
LIGHT_FX = [('PULSE', 'Pulse', 'Brighter with the channel: dim at rest, full on a hit'),
            ('STROBE', 'Strobe', 'Full on the strong hits, off in between'),
            ('FLICKER', 'Flicker', 'A fluorescent flicker on every hit'),
            ('PALETTE', 'Palette on the Bars', 'The next colour of the palette on every bar')]
FX_DRIVE = [('FOLLOW', 'Follow the Channel', 'The effect plays forward on a hit and back between them'),
            ('BAR', 'Once a Bar', 'The effect sweeps through once every bar'),
            ('SECTION', 'Once a Section', 'The effect sweeps through once every section of the song')]
CTRL = 'AUDIO_CTRL'
# how far each Ball Action motion goes on a full hit (of its own full move): a drop of 2.2 x the height on every
# kick is too much, a glitch's full jump is right
MUSIC_SCALE = {'DROP': 0.3, 'MICRO': 0.3, 'RAIN': 0.25, 'TWIST': 0.4, 'SPIRAL': 0.3, 'BLACKHOLE': 0.35,
               'EXPLODE': 0.6, 'BURST': 0.6, 'STRETCH': 0.6, 'SWARM': 0.6, 'CHAOS': 0.6, 'CHUNKS': 0.6,
               'WRING': 0.5}


def in_song(scene):
    return bool(scene is not None and scene.get('mixxer_song'))


def _ctrl():
    return bpy.data.objects.get(CTRL)


def _has(ch):
    ac = _ctrl()
    return ac is not None and ch in ac.keys()


def _drive(idb, path, expr, V, index=-1):
    from .viz.scene import drive
    return drive(idb, path, expr, V, index)


def _chan_vars(ch):
    from .viz.scene import _ensure_channel_props
    _ensure_channel_props([ch])
    ac = _ctrl()
    return {'c': (ac, '["%s"]' % ch), 'g': (ac, '["%s_gain"]' % ch)}


def _own(obj, key, value, lo=0.0, hi=10.0, desc=''):
    """A live knob on the object the driver reads (Base / Amount, StemSync's convention)."""
    obj[key] = float(value)
    try:
        obj.id_properties_ui(key).update(min=lo, max=hi, soft_min=lo, soft_max=hi, description=desc)
    except Exception:
        pass
    return (obj, '["%s"]' % key)


def _remove_keys(obj, path):
    ad = obj.animation_data
    if ad is None or ad.action is None:
        return
    fcs = bake._fcurves(obj)
    fc = fcs.find(path, index=0)
    if fc is not None:
        fcs.remove(fc)


# ====================================================================================== Ball Action
def _clock_expr(clock, rate_s):
    """(expression, vars) of a clock running `rate_s` units a second at 120 BPM's pace."""
    ac = _ctrl()
    if clock == 'KICKS' and _has('kick_acc'):
        return 'k * %.6f' % (rate_s * 0.5), {'k': (ac, '["kick_acc"]')}
    if clock == 'BAR' and _has('bar'):
        return 'floor(B) * %.6f' % (rate_s * 2.0), {'B': (ac, '["bar"]')}
    if clock in ('BEAT', 'KICKS', 'BAR') and _has('beat'):
        return 'b * %.6f' % (rate_s * 0.5), {'b': (ac, '["beat"]')}
    fps = float(bpy.context.scene.render.fps or 24)
    return 'frame * %.6f' % (rate_s / fps), {}


def ball_music(proxy, channel='kick', amount=1.0, rest=0.0, clock='BEAT'):
    """A Kinetic Ball Action object moving with the music: its keyed motion becomes drivers on a channel."""
    from .kinetic import geofx as GF
    mode = proxy.get('kin_ball_mode', 'DROP')
    spec = GF.BALL_MODES.get(mode)
    mod = proxy.modifiers.get('KIN_BallAction')
    if spec is None or mod is None:
        return 0
    ids = GF.idents(mod.node_group)
    mn, mx = GF._bbox([proxy])
    ext = mx - mn
    h, length, width, ctr = ext.z, max(ext.x, ext.y), min(ext.x, ext.y), tuple((mn + mx) / 2)
    keys = dict(spec['keys'])
    for k, fn in spec.get('scaled', {}).items():
        if k in keys:
            amp = fn(h, length, width, ctr)
            keys[k] = [(t, v * amp) for t, v in keys[k]]
    clocks = dict(spec.get('timed', {}))
    secs = 90.0 / 24.0
    for k in spec.get('linear', ()):
        if k in keys:
            v = keys.pop(k)
            clocks[k] = (v[-1][1] - v[0][1]) / secs
    for k in list(keys):
        if k.endswith(' Time') or k.endswith(' Step') or k == 'Wave Phase':
            v = keys.pop(k)
            clocks[k] = (v[-1][1] - v[0][1]) / secs
    V = _chan_vars(channel)
    V['r'] = _own(proxy, 'mx_rest', rest, 0.0, 1.0, 'How much of the motion stays between hits')
    V['a'] = _own(proxy, 'mx_amount', amount, 0.0, 4.0, 'How far the balls move on a hit')
    n = 0
    scale = MUSIC_SCALE.get(mode, 1.0)
    for k, pairs in keys.items():
        if k not in ids:
            continue
        peak = max(pairs, key=lambda p: abs(p[1]))[1] * scale
        path = 'modifiers["%s"].properties.inputs.%s.value' % (mod.name, ids[k])
        _remove_keys(proxy, path)
        _drive(proxy, path, '%.6f * clamp(r + a * c * g, 0, 1.5)' % peak, V)
        n += 1
    for k, rate in clocks.items():
        if k not in ids:
            continue
        path = 'modifiers["%s"].properties.inputs.%s.value' % (mod.name, ids[k])
        _remove_keys(proxy, path)
        expr, cv = _clock_expr(clock, float(rate))
        _drive(proxy, path, expr, cv)
        n += 1
    proxy['mx_music'] = channel
    proxy['mx_clock'] = clock
    proxy.update_tag()
    return n


def ball_targets(context, s):
    from .kinetic import ui as KUI
    return KUI._render_objs(context, s)


# ====================================================================================== lights
def light_music(light, fx='PULSE', channel='kick', amount=1.0, rest=0.15, threshold=0.5, palette='cyber'):
    ld = light.data
    if 'base_W' not in light.keys() or not light.get('mx_music_light'):
        light['base_W'] = float(ld.energy) if ld.energy > 0 else 100.0
    try:
        ld.driver_remove('energy')
    except Exception:
        pass
    _remove_keys(ld, 'energy') if ld.animation_data else None
    V = _chan_vars(channel)
    V['W'] = (light, '["base_W"]')
    if fx == 'PALETTE':
        _palette_on_bars(light, palette)
        light['mx_music_palette'] = palette             # (keyed again on a new grid: after_song)
        _drive(ld, 'energy', 'W', {'W': (light, '["base_W"]')})
    elif fx == 'STROBE':
        V['t'] = _own(light, 'mx_threshold', threshold, 0.0, 2.0, 'How strong a hit must be to flash')
        _drive(ld, 'energy', 'W * (c * g > t)', V)
    elif fx == 'FLICKER':
        # a fluorescent start on each hit: the level flickers while the channel rises (a fast square wave)
        V['r'] = _own(light, 'mx_rest', rest, 0.0, 1.0, 'Level between hits')
        V['a'] = _own(light, 'mx_amount', amount, 0.0, 4.0, 'Level on a hit')
        _drive(ld, 'energy', 'W * (r + a * clamp(c * g, 0, 1.2) * (0.55 + 0.45 * (sin(frame * 2.9) > -0.2)))', V)
    else:
        V['r'] = _own(light, 'mx_rest', rest, 0.0, 1.0, 'Level between hits')
        V['a'] = _own(light, 'mx_amount', amount, 0.0, 4.0, 'Level on a hit')
        _drive(ld, 'energy', 'W * (r + a * clamp(c * g, 0, 1.5))', V)
    light['mx_music_light'] = fx
    return light


def _palette_on_bars(light, palette):
    from .kinetic import motion as MO
    cols = MO.PALETTES.get(palette, MO.PALETTES['cyber'])
    sc = bpy.context.scene
    bt, b0 = transport.beat_times(sc)
    downs = list(transport.downbeats(sc))
    sf, fps = transport.start_frame(sc), transport.fps(sc)
    frames = [sf + float(bt[i]) * fps for i in downs if 0 <= i < len(bt)] or [float(sc.frame_start)]
    ld = light.data
    fcs = bake._fcurves(ld)
    for i in range(3):
        fc = fcs.find('color', index=i)
        if fc is not None:
            fcs.remove(fc)
        fc = fcs.new('color', index=i)
        fc.keyframe_points.add(len(frames))
        for k, (kp, f) in enumerate(zip(fc.keyframe_points, frames)):
            kp.co = (f, cols[k % len(cols)][i])
            kp.interpolation = 'CONSTANT'
        fc.update()


def beacon_music(scene, loc, beats_per_turn=2.0, lens=None, spill=0.25, colors=None):
    """Kinetic's rotating beacon, turning on the beat: one turn every `beats_per_turn` beats (the lens glow too)."""
    from .kinetic import motion as MO
    fps = int(scene.render.fps or 24)
    b = MO.beacon_rig(loc, lens_obj=lens, rpm=60.0, f0=scene.frame_start, f1=scene.frame_end, fps=fps, spill=spill,
                      colors=colors)
    holder = b['holder']
    ad = holder.animation_data
    if ad is not None and ad.action is not None:
        fcs = bake._fcurves(holder)
        fc = fcs.find('rotation_euler', index=2)
        if fc is not None:
            fcs.remove(fc)
    a0 = holder.rotation_euler.z
    holder['mx_beats_per_turn'] = float(beats_per_turn)
    V = {'b': (_ctrl(), '["beat"]'), 'n': (holder, '["mx_beats_per_turn"]')}
    _drive(holder, 'rotation_euler', '%.6f + b / n * 6.283185' % a0, V, 2)
    # the lens glow sweeps round with the spots: its clock (seconds at 1 turn a second) = beats / beats per turn
    mat = None
    lens_o = b['lens']
    for sl in lens_o.material_slots:
        if sl.material is not None and sl.material.get('kin_beacon'):
            mat = sl.material
    if mat is not None and mat.node_tree.nodes.get('KFX_Time') is not None:
        path = 'nodes["KFX_Time"].outputs[0].default_value'
        _drive(mat.node_tree, path, '%.6f + b / n' % (scene.frame_start / float(fps)), V)
    holder['mx_music_beacon'] = True
    return b


def strobe_beacon_music(scene, loc, channel='kick', threshold=0.5, color=(1.0, 0.42, 0.04)):
    """Kinetic's LED strobe beacon, firing on the hits."""
    from .kinetic import motion as MO
    b = MO.strobe_beacon(loc, color=color, f0=scene.frame_start, f1=min(scene.frame_start + 2, scene.frame_end))
    L = b['light']
    _remove_keys(L.data, 'energy')
    L['base_W'] = 260.0
    V = _chan_vars(channel)
    V['W'] = (L, '["base_W"]')
    V['t'] = _own(L, 'mx_threshold', threshold, 0.0, 2.0, 'How strong a hit must be to flash')
    _drive(L.data, 'energy', 'W * (c * g > t)', V)
    lens = b['lens']
    for sl in lens.material_slots:
        m = sl.material
        if m is None or m.node_tree is None or m.node_tree.nodes.get('KIN_Strength') is None:
            continue
        nt = m.node_tree
        p = 'nodes["KIN_Strength"].outputs[0].default_value'
        if nt.animation_data and nt.animation_data.action:
            fcs = bake._fcurves(nt)
            fc = fcs.find(p, index=0)
            if fc is not None:
                fcs.remove(fc)
        _drive(nt, p, '0.4 + 45 * (c * g > t)', V)
    L['mx_music_light'] = 'STROBE_BEACON'
    return b


# ====================================================================================== glow + material FX
def glow_music(objs, channel='bass', amount=1.0, rest=0.3, color=(1.0, 0.45, 0.08), strength=5.0):
    from .kinetic import geofx as GF
    sh = GF.glow_shell(objs, color=color, strength=strength)
    m = sh.data.materials[0] if sh.data.materials else None
    V = _chan_vars(channel)
    V['r'] = _own(sh, 'mx_rest', rest, 0.0, 1.0, 'Glow between hits')
    V['a'] = _own(sh, 'mx_amount', amount, 0.0, 4.0, 'Glow on a hit')
    n = 0
    if m is not None and m.node_tree is not None:
        for nd in m.node_tree.nodes:
            if nd.type == 'MATH' and nd.operation == 'MULTIPLY' and abs(nd.inputs[1].default_value - strength) < 1e-6 \
                    and not nd.inputs[1].is_linked:
                _drive(m.node_tree, 'nodes["%s"].inputs[1].default_value' % nd.name,
                       '%.6f * (r + a * clamp(c * g, 0, 1.5))' % strength, V)
                n += 1
    sh['mx_music'] = channel
    return sh, n


def fx_music(mode='FOLLOW', channel='snare', amount=1.0, rest=0.0):
    """Kinetic's material effects (their KFX_Control['progress']) on the music."""
    c = bpy.data.objects.get('KFX_Control')
    if c is None or 'progress' not in c.keys():
        return None
    _remove_keys(c, '["progress"]')
    ac = _ctrl()
    if mode == 'BAR' and _has('bar'):
        _drive(c, '["progress"]', 'B - floor(B)', {'B': (ac, '["bar"]')})
    elif mode == 'SECTION':
        # once through every section: keys from 0 at its start to 1 at its end
        try:
            c.driver_remove('["progress"]')
        except Exception:
            pass
        sc = bpy.context.scene
        keys = []
        for s in (bake.song_cached(sc) or {}).get('sections', []):
            f0, f1 = transport.frame_at(sc, s['start']), transport.frame_at(sc, s['end']) - 1
            if f1 > f0:
                keys += [(f0, 0.0, 'LINEAR'), (f1, 1.0, 'CONSTANT')]
        fcs = bake._fcurves(c)
        fc = fcs.new('["progress"]', index=0)
        fc.keyframe_points.add(len(keys))
        for kp, (f, v, it) in zip(fc.keyframe_points, keys):
            kp.co = (f, v)
            kp.interpolation = it
        fc.update()
    else:
        V = _chan_vars(channel)
        V['r'] = _own(c, 'mx_rest', rest, 0.0, 1.0, 'Progress between hits')
        V['a'] = _own(c, 'mx_amount', amount, 0.0, 4.0, 'Progress on a hit')
        _drive(c, '["progress"]', 'clamp(r + a * c * g, 0, 1)', V)
    c['mx_music'] = mode
    return c


def after_song(scene):
    """A new grid (a tempo, bar 1, the tempo map): Kinetic's colours on the bars keyed again, and its Start / Frames
    set from bars again (while they are still what Mixxer set)."""
    try:
        for ob in bpy.data.objects:
            if ob.type == 'LIGHT' and ob.get('mx_music_light') == 'PALETTE' and ob.get('mx_music_palette'):
                _palette_on_bars(ob, str(ob['mx_music_palette']))
        tm = scene.get('mx_kin_timing')
        ks = getattr(scene, 'kinetic', None)
        if tm and ks is not None and tm.get('which') in ('BARS4', 'BARS8') and \
                int(ks.start) == int(tm.get('start', -1)) and int(ks.duration) == int(tm.get('duration', -1)):
            f0, n = section_frames(scene, tm['which'], bar=int(tm.get('bar', 0)))
            ks.start, ks.duration = int(f0), int(max(2, n))
            scene['mx_kin_timing'] = {'which': tm['which'], 'start': int(ks.start), 'duration': int(ks.duration),
                                      'bar': int(tm.get('bar', 0))}
    except Exception as e:
        print('Mixxer Kinetic after a new grid:', e)


def section_frames(scene, which='SECTION', bar=None):
    """(start, frames) for Kinetic from the arrangement: the section at the playhead, the whole song, or 4 / 8 bars
    from the playhead (from bar `bar` when given: 0 = bar 1)."""
    if which == 'SONG':
        return scene.frame_start, scene.frame_end - scene.frame_start + 1
    t = transport.now_seconds(scene)
    if which in ('BARS4', 'BARS8'):
        n = 4 if which == 'BARS4' else 8
        b0 = math.floor(transport.bar_position(scene, t) + 1e-6) if bar is None else int(bar)
        t0, t1 = transport.time_at_bar(scene, b0), transport.time_at_bar(scene, b0 + n)
        f0 = transport.frame_at(scene, t0)
        return f0, max(2, transport.frame_at(scene, t1) - f0)
    for s in (bake.song_cached(scene) or {}).get('sections', []):
        if s['start'] <= t < s['end']:
            f0 = transport.frame_at(scene, s['start'])
            return f0, max(2, transport.frame_at(scene, s['end']) - f0)
    return scene.frame_start, scene.frame_end - scene.frame_start + 1


# ====================================================================================== settings + operators
def _layer_items(self, context):
    return _LAYER_ITEMS


_LAYER_ITEMS = []


class MixxerKinSync(bpy.types.PropertyGroup):
    channel: EnumProperty(name='Channel', items=CHANNELS, default='kick', description='What drives it')
    amount: FloatProperty(name='Amount', default=1.0, min=0.0, max=4.0, description='How much on a hit')
    rest: FloatProperty(name='Rest', default=0.0, min=0.0, max=1.0, description='How much between hits')
    clock: EnumProperty(name='Clock', items=CLOCKS, default='BEAT',
                        description='What runs the motions\' clocks (waves, glitch steps, random motions)')
    light_fx: EnumProperty(name='Light FX', items=LIGHT_FX, default='PULSE')
    threshold: FloatProperty(name='Threshold', default=0.5, min=0.0, max=2.0, description='Strobe: how strong a '
                             'hit must be to flash')
    beats_per_turn: FloatProperty(name='Beats per Turn', default=2.0, min=0.25, max=32.0,
                                  description='Rotating beacon: one turn every this many beats')
    fx_drive: EnumProperty(name='Material FX', items=FX_DRIVE, default='FOLLOW')
    balls_motion: EnumProperty(name='Motion', items=[(m.upper(), m, '') for m in
                                                     ('Scatter', 'Burst', 'Twist', 'Pulse', 'Wave', 'Jitter', 'Drop')],
                               default='SCATTER')
    balls_look: EnumProperty(name='Look', items=[('Grid', 'Grid', 'Balls on a lattice: the CC Ball Action look'),
                                                 ('Surface', 'Surface', 'Balls scattered evenly over it')],
                             default='Grid')


REACT_OF = {'kick': 'Kick', 'snare': 'Snare', 'hats': 'Hats', 'bass': 'Bass', 'drums': 'Drums', 'vocals': 'Vocals',
            'mix': 'Mix', 'beat_pulse': 'Beat Pulse', 'bar_pulse': 'Bar Pulse', 'drop': 'Drop', 'energy': 'Energy',
            'toms': 'Toms', 'cymbals': 'Cymbals'}


def _ks(context):
    return context.scene.kinetic


class MIXXER_OT_kin_timing(bpy.types.Operator):
    """Set Kinetic's Start and Frames from the song"""
    bl_idname = 'mixxer.kin_timing'
    bl_label = 'Kinetic Timing'
    bl_options = {'REGISTER', 'UNDO'}
    which: EnumProperty(items=[('SECTION', 'This Section', 'The section at the playhead'),
                               ('BARS4', '4 Bars', 'Four bars from the bar at the playhead'),
                               ('BARS8', '8 Bars', 'Eight bars from the bar at the playhead'),
                               ('SONG', 'Whole Song', 'The whole song')])

    def execute(self, context):
        sc = context.scene
        f0, n = section_frames(sc, self.which)
        s = _ks(context)
        s.start, s.duration = int(f0), int(max(2, n))
        # kept, so a new tempo or bar 1 sets them again on the same bars (after_song)
        sc['mx_kin_timing'] = {'which': self.which, 'start': int(s.start), 'duration': int(s.duration),
                               'bar': int(math.floor(transport.bar_position(sc) + 1e-6))}
        self.report({'INFO'}, 'Kinetic: frames %d - %d' % (s.start, s.start + s.duration - 1))
        return {'FINISHED'}


class MIXXER_OT_kin_ball(bpy.types.Operator):
    """The selection as balls (Kinetic's Ball Action) moving with the music: they burst, twist, scatter or drop on
    every hit of the channel and come back between hits"""
    bl_idname = 'mixxer.kin_ball'
    bl_label = 'Ball Action on the Music'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        from .kinetic import geofx as GF, ui as KUI
        s = _ks(context)
        ms = context.scene.mixxer_kin
        if s.ball_mode.startswith('WIND_'):
            self.report({'WARNING'}, 'The wind simulations play once from their start: pick a motion that can '
                                     'follow the music (drop, twist, burst, explode, glitch, wave ...)')
            return {'CANCELLED'}
        ob = context.object
        if ob is not None and ob.get('kin_ball_mode') and ob.modifiers.get('KIN_BallAction'):
            proxy = ob                        # an existing Ball Action: re-sync it
        else:
            objs = ball_targets(context, s)
            if not objs:
                self.report({'WARNING'}, 'Select the subject (a model, a logo, a visualizer)')
                return {'CANCELLED'}
            ov = {'Stretch Random': 1.0} if (s.ball_mode == 'STRETCH' and s.ball_random) else None
            proxy = GF.ball_action(objs, s.ball_mode, spacing=None if s.ball_mode == 'MICRO' else s.ball_spacing,
                                   f0=context.scene.frame_start, f1=context.scene.frame_end,
                                   forward=KUI.FWD[s.forward], seed=s.ball_seed, overrides=ov,
                                   fps=context.scene.render.fps)
        n = ball_music(proxy, ms.channel, ms.amount, ms.rest, ms.clock)
        self.report({'INFO'}, '%s: %s on the %s (%d inputs driven)' % (proxy.name, s.ball_mode.lower(),
                                                                       dict((k, v) for k, v, _ in CHANNELS)
                                                                       .get(ms.channel, ms.channel), n))
        return {'FINISHED'}


class MIXXER_OT_kin_viz_balls(bpy.types.Operator):
    """The selected visualizers as balls, live (CC Ball Action on the visualizer's own shape), moving with the
    music. Again: back to the visualizer"""
    bl_idname = 'mixxer.kin_viz_balls'
    bl_label = 'Visualizer Balls'
    bl_options = {'REGISTER', 'UNDO'}
    off: BoolProperty(default=False, options={'SKIP_SAVE'})
    active: BoolProperty(default=False, options={'SKIP_SAVE'}, description='Only the visualizer being edited')

    def execute(self, context):
        from .viz import balls, layers
        ms = context.scene.mixxer_kin
        lo = layers.layer_objects()
        act = [lo[context.scene.mixxer.active_layer]] if lo and 0 <= context.scene.mixxer.active_layer < len(lo) \
            else []
        objs = act if self.active else ([o for o in context.selected_objects if o.get('mx_style')] or act)
        if not objs:
            self.report({'WARNING'}, 'Select a visualizer')
            return {'CANCELLED'}
        for o in objs:
            if self.off:
                balls.set_balls(o, False)
            else:
                balls.set_balls(o, True, motion=ms.balls_motion.title(), react=REACT_OF.get(ms.channel, 'Kick'),
                                amount=ms.amount, rest=ms.rest, look=ms.balls_look)
        self.report({'INFO'}, '%d visualizer%s %s' % (len(objs), '' if len(objs) == 1 else 's',
                                                     'back to normal' if self.off else 'as balls'))
        return {'FINISHED'}


class MIXXER_OT_kin_lights(bpy.types.Operator):
    """The selected lights on the music: pulse, strobe or flicker with the channel, or a palette colour per bar"""
    bl_idname = 'mixxer.kin_lights'
    bl_label = 'Lights on the Music'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        ms = context.scene.mixxer_kin
        s = _ks(context)
        lights = [o for o in context.selected_objects if o.type == 'LIGHT']
        if not lights:
            self.report({'WARNING'}, 'Select lights')
            return {'CANCELLED'}
        for L in lights:
            light_music(L, ms.light_fx, ms.channel, max(ms.amount, 0.01), ms.rest if ms.rest > 0 else 0.15,
                        ms.threshold, s.palette)
        self.report({'INFO'}, '%d light%s: %s' % (len(lights), '' if len(lights) == 1 else 's', ms.light_fx.lower()))
        return {'FINISHED'}


class MIXXER_OT_kin_beacon(bpy.types.Operator):
    """A rotating beacon at the 3D cursor (or on the selected lamp lens) turning on the beat; or an LED strobe
    beacon firing on the hits"""
    bl_idname = 'mixxer.kin_beacon'
    bl_label = 'Beacon on the Beat'
    bl_options = {'REGISTER', 'UNDO'}
    strobe: BoolProperty(default=False, options={'SKIP_SAVE'})

    def execute(self, context):
        ms = context.scene.mixxer_kin
        s = _ks(context)
        loc = context.scene.cursor.location.copy()
        if self.strobe:
            b = strobe_beacon_music(context.scene, loc, ms.channel, ms.threshold)
            self.report({'INFO'}, 'Strobe beacon on the %s' % ms.channel)
            return {'FINISHED'}
        ob = context.object
        lens = ob if (ob is not None and ob.type == 'MESH' and ob.select_get() and max(ob.dimensions) < 0.4) else None
        b = beacon_music(context.scene, loc, ms.beats_per_turn, lens=lens, spill=s.beacon_spill)
        self.report({'INFO'}, 'Beacon on %s: a turn every %g beats' % (b['lens'].name, ms.beats_per_turn))
        return {'FINISHED'}


class MIXXER_OT_kin_glow(bpy.types.Operator):
    """A soft glow round the selection (Kinetic's Glow Shell), glowing with the channel"""
    bl_idname = 'mixxer.kin_glow'
    bl_label = 'Glow on the Music'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        ms = context.scene.mixxer_kin
        s = _ks(context)
        objs = ball_targets(context, s)
        if not objs:
            self.report({'WARNING'}, 'Select the subject')
            return {'CANCELLED'}
        sh, n = glow_music(objs, ms.channel, max(ms.amount, 0.01), ms.rest if ms.rest > 0 else 0.3,
                           tuple(s.glow_color), s.glow_strength)
        self.report({'INFO'}, '%s glows with the %s' % (sh.name, ms.channel))
        return {'FINISHED'}


class MIXXER_OT_kin_fx(bpy.types.Operator):
    """Kinetic's material effect (Material FX) on the music: following the channel, or sweeping once a bar or a
    section"""
    bl_idname = 'mixxer.kin_fx'
    bl_label = 'Material FX on the Music'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        ms = context.scene.mixxer_kin
        c = fx_music(ms.fx_drive, ms.channel, max(ms.amount, 0.01), ms.rest)
        if c is None:
            self.report({'WARNING'}, 'Apply a Material FX first (Kinetic > Material FX)')
            return {'CANCELLED'}
        self.report({'INFO'}, 'Material FX: %s' % dict((k, v) for k, v, _ in FX_DRIVE).get(ms.fx_drive))
        return {'FINISHED'}


class KIN_PT_mx_music(bpy.types.Panel):
    """Kinetic's effects on the song: Mixxer's channels drive them"""
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Kinetic'
    bl_label = 'Sync to the Music'
    bl_order = 0

    @classmethod
    def poll(cls, context):
        return in_song(context.scene) and hasattr(context.scene, 'kinetic') and hasattr(context.scene, 'mixxer_kin')

    def draw_header(self, context):
        self.layout.label(icon='SOUND')

    def draw(self, context):
        L = self.layout
        ms = context.scene.mixxer_kin
        s = context.scene.kinetic
        r = L.row(align=True)
        r.label(text='Timing', icon='TIME')
        for k, lab in (('SECTION', 'Section'), ('BARS4', '4 Bars'), ('BARS8', '8 Bars'), ('SONG', 'Song')):
            r.operator('mixxer.kin_timing', text=lab).which = k
        col = L.column(align=True)
        col.prop(ms, 'channel')
        r = col.row(align=True)
        r.prop(ms, 'amount', slider=True)
        r.prop(ms, 'rest', slider=True)
        box = L.box()
        box.label(text='Ball Action (CC Ball Action in 3D)', icon='MESH_UVSPHERE')
        r = box.row(align=True)
        r.prop(s, 'ball_mode', text='')
        r.prop(s, 'ball_spacing')
        box.prop(ms, 'clock')
        box.operator('mixxer.kin_ball', icon='MESH_UVSPHERE')
        box = L.box()
        box.label(text='Visualizer Balls (live)', icon='GEOMETRY_NODES')
        r = box.row(align=True)
        r.prop(ms, 'balls_motion', text='')
        r.prop(ms, 'balls_look', expand=True)
        r = box.row(align=True)
        r.operator('mixxer.kin_viz_balls', text='Visualizer as Balls', icon='MESH_UVSPHERE')
        r.operator('mixxer.kin_viz_balls', text='', icon='X').off = True
        box = L.box()
        box.label(text='Lights and Beacons', icon='LIGHT')
        r = box.row(align=True)
        r.prop(ms, 'light_fx', text='')
        if ms.light_fx == 'STROBE':
            r.prop(ms, 'threshold')
        elif ms.light_fx == 'PALETTE':
            r.prop(s, 'palette', text='')
        box.operator('mixxer.kin_lights', icon='LIGHT')
        r = box.row(align=True)
        r.operator('mixxer.kin_beacon', text='Beacon on the Beat', icon='LIGHT_SPOT')
        r.prop(ms, 'beats_per_turn', text='Beats/Turn')
        box.operator('mixxer.kin_beacon', text='Strobe Beacon on the Hits', icon='LIGHT_POINT').strobe = True
        box = L.box()
        box.label(text='Glow and Material FX', icon='SHADING_RENDERED')
        r = box.row(align=True)
        r.prop(s, 'glow_color', text='')
        r.operator('mixxer.kin_glow', icon='SHADING_SOLID')
        r = box.row(align=True)
        r.prop(ms, 'fx_drive', text='')
        r.operator('mixxer.kin_fx', text='Material FX', icon='MATERIAL')


CLASSES = [MixxerKinSync, MIXXER_OT_kin_timing, MIXXER_OT_kin_ball, MIXXER_OT_kin_viz_balls, MIXXER_OT_kin_lights,
           MIXXER_OT_kin_beacon, MIXXER_OT_kin_glow, MIXXER_OT_kin_fx, KIN_PT_mx_music]
_STATE = {'kinetic': False}


def register():
    """Kinetic's own panel (unless a Kinetic add-on of its own is already on) and the music sync on top of it."""
    if not hasattr(bpy.types, 'KIN_PT_main'):
        try:
            from .kinetic import ui as KUI
            KUI.register()
            _STATE['kinetic'] = True
        except Exception as e:
            import traceback
            traceback.print_exc()
            print('Mixxer: Kinetic could not be registered:', e)
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.Scene.mixxer_kin = bpy.props.PointerProperty(type=MixxerKinSync)


def unregister():
    try:
        del bpy.types.Scene.mixxer_kin
    except Exception:
        pass
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
    if _STATE['kinetic']:
        try:
            from .kinetic import ui as KUI
            KUI.unregister()
        except Exception as e:
            print('Mixxer: Kinetic unregister:', e)
        _STATE['kinetic'] = False
