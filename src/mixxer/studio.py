"""Studio: the 'Logic inside Mixxer' controls for when the visuals don't react the way the music feels.

  Stems          mute / solo / volume of the song and its stems (what you hear while you tune)
  Hit Detection  re-detect a channel (kick, snare, hats, bass hits, vocal gate ...) with your own band, source stem,
                 sensitivity, gap, decay and curve; the visuals and the Audio Scope update when it finishes
  Tempo & Grid   double / halve, steady / follow, bar 1 here, move bar 1 by a beat
  Sections       relabel, split at the playhead, move a start to the playhead, remove: drop / build / energy
                 channels and the timeline markers follow, so 'heavier in the drop' happens where you say
"""
import json
import os

import bpy
from bpy.props import EnumProperty, FloatProperty, IntProperty, StringProperty

from . import bake, jobs
from .engine.roles import DRUM_PIECES, lane_of_role

TUNABLE = ('HITS', 'LEVEL', 'GATE')
LABELS = ['Intro', 'Build', 'Drop', 'Main', 'Break', 'Verse', 'Groove', 'Outro']
ROLE_ITEMS = [('MIX', 'Mix', ''), ('DRUMS', 'Drums', ''), ('BASS', 'Bass', ''), ('VOCALS', 'Vocals', ''),
              ('OTHER', 'Other', ''), ('GUITAR', 'Guitar', ''), ('KEYS', 'Keys', ''), ('SYNTH', 'Synth', ''),
              ('KICK', 'Kick', ''), ('SNARE', 'Snare', ''), ('HIHAT', 'Hi-hat', ''), ('TOMS', 'Toms', ''),
              ('CYMBALS', 'Cymbals', ''), ('FX', 'FX', '')]


def song(scene):
    return bake.song_cached(scene) or {}


def tunable_channels(scene):
    ch = song(scene).get('channels', {})
    order = ['kick', 'snare', 'hats', 'toms', 'cymbals', 'bass_hit', 'drums', 'bass', 'vocals', 'vocals_gate', 'mids',
             'highs', 'level']
    names = [n for n in order if n in ch and ch[n].get('kind') in TUNABLE]
    names += sorted(n for n, m in ch.items() if m.get('kind') in TUNABLE and n not in names and n != 'mix')
    return names


_CH_ITEMS = []


def _channel_items(self, context):
    names = tunable_channels(context.scene) if context and context.scene else []
    meta = song(context.scene).get('channels', {}) if context and context.scene else {}
    items = [(n, n, '%s from %s' % (meta.get(n, {}).get('kind', '').title(), meta.get(n, {}).get('source', '')))
             for n in names] or [('NONE', '(drop a song first)', '')]
    if items != _CH_ITEMS:
        _CH_ITEMS[:] = items
    return _CH_ITEMS


def _load_spec(self, context):
    _apply_spec(self, context.scene)


def overrides(scene):
    """Channels the user re-detected for this song: {name: spec}."""
    try:
        if scene.get('mixxer_overrides_dir') and scene.get('mixxer_overrides_dir') == scene.get('mixxer_dir'):
            return json.loads(scene.get('mixxer_overrides', '{}')) or {}
    except Exception:
        pass
    return song(scene).get('channel_overrides') or {}


def sync_spec(scene):
    """Show the current channel's real detection settings (after a song loads or a file opens)."""
    st = getattr(scene, 'mixxer_studio', None)
    names = tunable_channels(scene)
    if st is None or not names:
        return
    try:
        cur = st.channel
    except Exception:
        cur = None
    if cur not in names:
        try:
            st.channel = names[0]
        except Exception:
            pass
    _apply_spec(st, scene)


def _apply_spec(self, scene):
    m = song(scene).get('channels', {}).get(self.channel)
    if not m:
        return
    if True:
        self.source = m.get('source', 'MIX') if m.get('source') in {r[0] for r in ROLE_ITEMS} else 'MIX'
        self.low = float(m.get('low', 20.0))
        self.high = float(m.get('high', 20000.0))
        self.release = float(m.get('release', 0.2))
        self.attack = float(m.get('attack', 0.0))
        self.curve = float(m.get('curve', 1.0))
        self.db_range = float(m.get('db_range', 30.0))
        if m.get('kind') == 'HITS':
            self.sensitivity = float(m.get('sensitivity', 0.5))
            self.min_gap = float(m.get('min_gap', 0.08))
            self.method = m.get('method', 'MIX') if m.get('method') in ('MIX', 'ENERGY', 'FLUX') else 'MIX'
            q = str(int(m.get('quantize', 0) or 0))
            self.quantize = q if q in {i[0] for i in QUANTIZE_ITEMS} else '0'
            self.q_strength = float(m.get('q_strength', 1.0))


QUANTIZE_ITEMS = [('0', 'Off', 'Hits stay where they were detected'),
                  ('1', '1/4', 'Pull hits onto the beat'), ('2', '1/8', 'Pull hits onto eighth notes'),
                  ('4', '1/16', 'Pull hits onto sixteenth notes'), ('8', '1/32', 'Pull hits onto 32nd notes'),
                  ('3', '1/8 T', 'Eighth-note triplets'), ('6', '1/16 T', 'Sixteenth-note triplets')]


def sel_strip(scene, ln=None):
    """The sound strip of the selected track (or of lane ln)."""
    if ln is None:
        ln = scene.mixxer_studio.track
    sts = strips(scene)
    for s in sts:
        if lane_of_role(s['mixxer']) == ln:
            return s
    return sts[0] if sts and not ln else None


def _get_react(self):
    from . import logicui
    return logicui.react(self.track or 'mix')


def _set_react(self, v):
    from . import logicui
    logicui.set_react(self.id_data, self.track or 'mix', v)
    logicui.auto_write_lane(bpy.context, self.track or 'mix')


def _get_vol_db(self):
    import math
    s = sel_strip(self.id_data)
    v = float(s.volume) if s is not None else 1.0
    return max(-60.0, 20.0 * math.log10(v)) if v > 1e-6 else -60.0


def _set_vol_db(self, v):
    s = sel_strip(self.id_data)
    if s is not None:
        s.volume = 10.0 ** (v / 20.0) if v > -59.95 else 0.0
        from . import logicui
        logicui.auto_write(bpy.context, s, 'volume')


def _vis_follow_update(self, context):
    try:
        from . import fx
        fx.kick()
    except Exception:
        pass


class MixxerStudio(bpy.types.PropertyGroup):
    vis_follow: bpy.props.BoolProperty(
        name='Visuals Follow', default=True, update=_vis_follow_update,
        description='The visuals react to what you hear: muted or soloed-out tracks go quiet, and Audio FX (a '
                    'filter, a gate, a tape stop ...) change what the visualizers see. Off: the visuals always '
                    'react to the original song')
    track: bpy.props.StringProperty(name='Track', default='',
                                    description='The selected track (stem) in the Studio: its strip in the Inspector')
    react: FloatProperty(name='React', min=0.0, max=4.0, soft_max=3.0, get=_get_react, set=_set_react,
                         description='How hard this track drives the visuals: scales all of its sends together '
                                     '(the balance between them stays)')
    volume_db: FloatProperty(name='Volume', min=-60.0, max=6.0, get=_get_vol_db, set=_set_vol_db, precision=1,
                             description='What you hear of this track, in dB (-60 = silent). The visuals don\'t '
                                         'change: they follow the sends')
    quantize: EnumProperty(name='Quantize', items=QUANTIZE_ITEMS, default='0',
                           description='Like Logic\'s quantize: pull the detected hits onto the beat grid, so the '
                                       'visuals land exactly on the beat')
    q_strength: FloatProperty(name='Q-Strength', default=1.0, min=0.0, max=1.0, subtype='FACTOR',
                              description='How far hits move toward the grid (1 = right on it)')
    channel: EnumProperty(name='Channel', items=_channel_items, update=_load_spec,
                          description='The audio channel to re-detect')
    source: EnumProperty(name='From', items=ROLE_ITEMS, default='DRUMS',
                         description='Which stem the channel listens to')
    low: FloatProperty(name='Low', default=30.0, min=10.0, max=20000.0, subtype='NONE', unit='NONE',
                       description='Lowest frequency (Hz) of the band')
    high: FloatProperty(name='High', default=150.0, min=20.0, max=22000.0, description='Highest frequency (Hz)')
    sensitivity: FloatProperty(name='Sensitivity', default=0.5, min=0.0, max=1.0, subtype='FACTOR',
                               description='Higher = more hits (quieter ones count too)')
    min_gap: FloatProperty(name='Min gap', default=0.08, min=0.01, max=2.0, unit='TIME_ABSOLUTE',
                           description='Hits closer than this (s) merge into one: raise it against double hits')
    method: EnumProperty(name='Detect by', items=[('MIX', 'Both', 'Level rise and spectral change'),
                                                  ('ENERGY', 'Level', 'Level rise: pitch-swept 808 kicks'),
                                                  ('FLUX', 'Change', 'Spectral change: snares and hats in a mix')],
                         default='MIX')
    release: FloatProperty(name='Decay', default=0.2, min=0.01, max=3.0, unit='TIME_ABSOLUTE',
                           description='How long a hit (or level) takes to fall back (s): longer = smoother, '
                                       'less strobe')
    attack: FloatProperty(name='Pre-roll', default=0.0, min=0.0, max=0.5, unit='TIME_ABSOLUTE',
                          description='Start rising this long before the hit (s)')
    curve: FloatProperty(name='Curve', default=1.0, min=0.1, max=4.0,
                         description='Higher = only the strongest hits reach full value')
    db_range: FloatProperty(name='Range', default=30.0, min=6.0, max=80.0,
                            description='Loudness range (dB) mapped to 0..1: lower = more contrast')


# ------------------------------------------------------------------------------------ helpers
def strips(scene):
    seq = scene.sequence_editor
    out = []
    if seq is None:
        return out
    for s in seq.strips:
        if s.get('mixxer'):
            out.append(s)
    out.sort(key=lambda s: (s['mixxer'] != 'MIX', s.channel))
    return out


def _spec_from(st, meta):
    sp = {k: v for k, v in meta.items() if k not in ('hits', 'hit_times', 'hit_strengths')}
    sp.update(source=st.source, low=float(st.low), high=float(max(st.high, st.low + 1.0)),
              release=float(st.release), attack=float(st.attack), curve=float(st.curve),
              db_range=float(st.db_range))
    if meta.get('kind') == 'HITS':
        sp.update(sensitivity=float(st.sensitivity), min_gap=float(st.min_gap), method=st.method,
                  quantize=int(st.quantize), q_strength=float(st.q_strength))
    return sp


# ------------------------------------------------------------------------------------ mute / solo (Logic's rules)
# Three things decide whether a strip plays, kept apart so each button means one thing:
#   monitor   Stereo Out's Mix / Stems: hear the song file, or the stems summed (the SFX track always plays)
#   M         the track's own mute (mx_umute): lit only when YOU muted it
#   S         solo (mx_solo): while anything you hear is soloed, only the soloed tracks play
# Mute or solo a stem while hearing the Mix and Mixxer switches to Stems (otherwise the click would change
# nothing you can hear); the same for the Mix strip while hearing Stems. strip.mute is derived from these.
# Blender's own sequencer counts too: muting a strip there (H, its checkbox) is the track's M, un-muting it makes
# it heard, and a muted sequencer channel silences its strips; the visuals follow all of them (mx_mute_w remembers
# what Mixxer last wrote, so a change made outside Mixxer can be told apart from Mixxer's own).
def monitor(scene):
    try:
        return 'STEMS' if scene.mixxer.stems_audible else 'MIX'
    except Exception:
        return 'MIX'


def group_of(st):
    """MIX (the song file), STEMS, or SFX: the SFX track and your audio tracks, which play in both monitor
    modes."""
    r = str(st.get('mixxer'))
    return 'MIX' if r == 'MIX' else ('SFX' if r == 'SFX' or r.startswith('AUD') else 'STEMS')


def is_song(st):
    """One of the song's own tracks (in its folder)."""
    return group_of(st) in ('MIX', 'STEMS')


def song_flags(scene):
    """(muted, soloed) of the song's folder track."""
    return bool(scene.get('mx_song_mute', False)), bool(scene.get('mx_song_solo', False))


def in_monitor(st, mon):
    g = group_of(st)
    return g == 'SFX' or g == mon


def _lane(st):
    return lane_of_role(st.get('mixxer'))


def user_mute(s, solo_on=None):
    """The track's own mute button."""
    return bool(s.get('mx_umute', False))


def solo_active(sts, mon=None):
    return any(bool(s.get('mx_solo')) for s in sts if mon is None or in_monitor(s, mon))


def channel_muted(scene, st):
    """Blender's sequencer channel of strip st is muted (the speaker in the channel's header)."""
    try:
        chs = scene.sequence_editor.channels
        return bool(chs[st.channel].mute) if 0 <= st.channel < len(chs) else False
    except Exception:
        return False


def drum_group(sts):
    """(the Drums strip, its pieces) when Split Drums gave the song drum pieces (DrumSep), else (None, [])."""
    drums = next((s for s in sts if s.get('mixxer') == 'DRUMS'), None)
    pieces = [s for s in sts if s.get('mixxer') in DRUM_PIECES]
    return (drums, pieces) if drums is not None and pieces else (None, [])


def heard_map(scene):
    """{lane: plays} for every Mixxer strip. The song's folder: its M silences the song's tracks, its S counts as
    a solo on all of them; a muted sequencer channel silences what is on it. With drum pieces (Split Drums) the
    Drums track is their group: the pieces play instead of the drums stem, its M silences them all, its S solos
    them all, and it counts as heard while any piece is (the visuals of its channels follow that)."""
    sts = strips(scene)
    mon = monitor(scene)
    fm, fs = song_flags(scene)
    solo = solo_active(sts, mon) or fs
    drums, pieces = drum_group(sts)
    dm = bool(drums is not None and user_mute(drums))
    ds = bool(drums is not None and drums.get('mx_solo'))
    out = {}
    for s in sts:
        song = is_song(s)
        group = s in pieces
        h = in_monitor(s, mon) and not user_mute(s) and not (group and dm) and \
            (not solo or s.get('mx_solo') or (fs and song) or (group and ds))
        out[_lane(s)] = bool(h and not (fm and song) and not channel_muted(scene, s))
    if drums is not None:
        out[_lane(drums)] = any(out.get(_lane(p), False) for p in pieces)
    return out


def heard(scene, st):
    return heard_map(scene).get(_lane(st), True)


def _external_mute(scene, s, muted):
    """strip.mute was changed outside Mixxer (Blender's sequencer): make it the track's own state, so what you
    hear and what the visuals get agree. -> True when something changed."""
    if muted:
        if user_mute(s):
            return False
        s['mx_umute'] = True
        return True
    # un-muted there: make it heard
    if user_mute(s):
        s['mx_umute'] = False
        return True
    mon = monitor(scene)
    if not in_monitor(s, mon):                 # silenced by the Mix / Stems monitor: listen to its group
        return _follow_group(scene, s)
    sts = strips(scene)
    if solo_active(sts, mon) and not s.get('mx_solo'):
        s['mx_solo'] = True                    # silenced by a solo: soloed along with the others
        return True
    fm, _ = song_flags(scene)
    if fm and is_song(s):
        scene['mx_song_mute'] = False
        return True
    return False


def apply_audibility(scene):
    """strip.mute from monitor / M / S (and old files: their mute state becomes the new flags once). A mute
    toggled in Blender's sequencer since Mixxer last wrote it becomes the track's M first."""
    sts = strips(scene)
    if not sts:
        return
    mon = monitor(scene)
    for s in sts:
        if 'mx_umute' not in s.keys():
            # files from before: a strip muted by Mixxer's old monitor / solo wasn't muted by the user
            old = s.get('mx_mute_before')
            s['mx_umute'] = bool(old) if old is not None and in_monitor(s, mon) else False
            if 'mx_mute_before' in s.keys():
                del s['mx_mute_before']
    from . import tracks
    by_lane = {_lane(s): s for s in sts}
    for s in list(sts) + tracks.secondary_regions(scene):
        w = s.get('mx_mute_w')
        if w is not None and bool(s.mute) != bool(w):
            prim = s if s.get('mixxer') else by_lane.get(str(s.get('mx_track', '')).lower())
            if prim is not None:
                _external_mute(scene, prim, bool(s.mute))
    hm = heard_map(scene)
    drums, pieces = drum_group(sts)
    for s in sts:
        want = not hm.get(_lane(s), True)
        if s is drums:
            # the pieces play instead of the drums stem: its strip stays silent, its flags are the group's
            s['mx_group'] = True
            s['mx_group_silent'] = want
            want = True
        elif s.get('mixxer') == 'DRUMS' and s.get('mx_group'):
            s['mx_group'] = False
        if s.mute != want:
            s.mute = want
        if s.get('mx_mute_w') is None or bool(s['mx_mute_w']) != want:
            s['mx_mute_w'] = want
    tracks.sync_regions(scene)


def follow_drum_group(scene):
    """The Drums track's fader moves its drum pieces with it (their balance stays), however it was moved: the
    Mixer, the Inspector, Blender's sequencer, automation. -> True when the pieces moved."""
    drums, pieces = drum_group(strips(scene))
    if drums is None:
        return False
    v = float(drums.volume)
    last = drums.get('mx_gvol')
    if last is None or abs(v - float(last)) < 1e-6:
        if last is None:
            drums['mx_gvol'] = v
        return False
    r = max(v, 1e-3) / max(float(last), 1e-3)
    for p in pieces:
        p.volume = max(0.0, min(8.0, float(p.volume) * r))
    drums['mx_gvol'] = v
    return True


def sync_drum_group(scene):
    """The pieces were moved together with the Drums track (the song folder's fader): nothing more to follow."""
    drums, _ = drum_group(strips(scene))
    if drums is not None:
        drums['mx_gvol'] = float(drums.volume)


def toggle_song_mute(scene):
    scene['mx_song_mute'] = not song_flags(scene)[0]
    apply_audibility(scene)
    return True


def toggle_song_solo(scene):
    scene['mx_song_solo'] = not song_flags(scene)[1]
    apply_audibility(scene)
    return True


def _follow_group(scene, st):
    """Muting / soloing a strip you can't hear switches the monitor to its group. -> True when it switched."""
    g = group_of(st)
    mon = monitor(scene)
    if g == 'SFX' or g == mon:
        return False
    scene.mixxer.stems_audible = g == 'STEMS'
    return True


def toggle_solo(scene, name, exclusive=False):
    """Logic's solo: any number of tracks can be soloed and only they are heard; exclusive solos just this one.
    -> 'switched' when the monitor changed to hear it, True when done, False when there is no such strip."""
    sts = strips(scene)
    target = next((s for s in sts if s.name == name), None)
    if target is None:
        return False
    switched = _follow_group(scene, target)
    mon = monitor(scene)
    was = bool(target.get('mx_solo'))
    if exclusive:
        others = any(s.get('mx_solo') for s in sts if s != target and in_monitor(s, mon))
        for s in sts:
            s['mx_solo'] = False
        target['mx_solo'] = (not was) or others
    else:
        target['mx_solo'] = not was
    apply_audibility(scene)
    return 'switched' if switched else True


def clear_solo(scene):
    sts = strips(scene)
    for s in sts:
        s['mx_solo'] = False
    scene['mx_song_solo'] = False
    apply_audibility(scene)


def toggle_mute(scene, name):
    sts = strips(scene)
    s = next((x for x in sts if x.name == name), None)
    if s is None:
        return False
    switched = _follow_group(scene, s)
    s['mx_umute'] = not user_mute(s)
    apply_audibility(scene)
    return 'switched' if switched else True


def set_monitor(scene, what):
    scene.mixxer.stems_audible = what == 'STEMS'
    apply_audibility(scene)


def _report_switch(op, scene, res):
    if res == 'switched':
        msg = 'Listening to the %s now (so mute and solo change what you hear)' % (
            'stems' if monitor(scene) == 'STEMS' else 'mix')
        try:
            scene.mixxer.status = msg
        except Exception:
            pass
        if op is not None:
            op.report({'INFO'}, msg)


# ------------------------------------------------------------------------------------ operators
class MIXXER_OT_stem_solo(bpy.types.Operator):
    """Solo: hear only this track (Alt: add it to the soloed tracks; click again to hear everything as before).
    Soloing a stem while you hear the Mix switches to the stems"""
    bl_idname = 'mixxer.stem_solo'
    bl_label = 'Solo Track'
    bl_options = {'UNDO'}
    name: StringProperty()
    exclusive: bpy.props.BoolProperty(default=True, options={'SKIP_SAVE'})

    def invoke(self, context, event):
        self.exclusive = not event.alt
        return self.execute(context)

    def execute(self, context):
        res = toggle_solo(context.scene, self.name, exclusive=self.exclusive)
        if not res:
            return {'CANCELLED'}
        _report_switch(self, context.scene, res)
        _tag_all(context)
        return {'FINISHED'}


class MIXXER_OT_stem_mute(bpy.types.Operator):
    """Mute this track. With Visuals Follow on (Studio) the visuals it drives go quiet too.
    Muting a stem while you hear the Mix switches to the stems"""
    bl_idname = 'mixxer.stem_mute'
    bl_label = 'Mute Track'
    bl_options = {'UNDO'}
    name: StringProperty()

    def execute(self, context):
        res = toggle_mute(context.scene, self.name)
        if not res:
            return {'CANCELLED'}
        _report_switch(self, context.scene, res)
        _tag_all(context)
        return {'FINISHED'}


def _tag_all(context):
    try:
        from . import audioview, fx
        fx.kick()
        audioview.tag_scopes()
        for w in context.window_manager.windows:
            for a in w.screen.areas:
                if a.type in ('PROPERTIES', 'VIEW_3D'):
                    a.tag_redraw()
    except Exception:
        pass


class MIXXER_OT_monitor(bpy.types.Operator):
    """Hear the full mix (the song file), or the stems summed: mute, solo and the stems' Audio FX work on the
    stems. Your mutes and solos stay as they are"""
    bl_idname = 'mixxer.monitor'
    bl_label = 'Monitor'
    bl_options = {'UNDO'}
    what: EnumProperty(items=[('MIX', 'Mix', ''), ('STEMS', 'Stems', '')])

    def execute(self, context):
        set_monitor(context.scene, self.what)
        _tag_all(context)
        return {'FINISHED'}


class MIXXER_OT_redetect(bpy.types.Operator):
    """Re-detect this channel with these settings (runs in the background; the visuals update when it finishes)"""
    bl_idname = 'mixxer.redetect'
    bl_label = 'Re-detect'

    def execute(self, context):
        sc = context.scene
        st = sc.mixxer_studio
        d = sc.get('mixxer_dir', '')
        if not d or not os.path.exists(os.path.join(d, 'analysis.json')):
            self.report({'ERROR'}, "This song's analysis folder is missing: drop the song again")
            return {'CANCELLED'}
        if jobs.busy(sc):
            self.report({'WARNING'}, 'Mixxer is busy')
            return {'CANCELLED'}
        meta = song(sc).get('channels', {}).get(st.channel)
        if not meta:
            return {'CANCELLED'}
        spec = _spec_from(st, meta)
        before = meta.get('hits')
        name = st.channel

        def done(scn, job, status):
            names = (status.get('result') or {}).get('channels', [name])
            bake.rebake_channels(scn, d, names)
            try:
                ov = json.loads(scn.get('mixxer_overrides', '{}')) if scn.get('mixxer_overrides_dir') == d else {}
            except Exception:
                ov = {}
            ov[name] = spec
            scn['mixxer_overrides'] = json.dumps(ov)
            scn['mixxer_overrides_dir'] = d
            from . import audioview
            audioview.invalidate()
            after = (bake.song(scn) or {}).get('channels', {}).get(name, {}).get('hits')
            scn.mixxer.status = ('%s re-detected: %s hits (was %s)' % (name, after, before)) if after is not None \
                else '%s re-detected' % name
        jobs.start_channels(sc, d, [spec], done)
        sc.mixxer.status = 'Re-detecting %s...' % name
        return {'FINISHED'}


class MIXXER_OT_detect_reset(bpy.types.Operator):
    """Put this channel back to Mixxer's own detection"""
    bl_idname = 'mixxer.detect_reset'
    bl_label = 'Reset Channel'

    def execute(self, context):
        sc = context.scene
        st = sc.mixxer_studio
        info = song(sc)
        d = sc.get('mixxer_dir', '')
        if not d or not os.path.exists(os.path.join(d, 'analysis.json')):
            self.report({'ERROR'}, "This song's analysis folder is missing")
            return {'CANCELLED'}
        from .engine import channels
        roles = [s['role'] for s in info.get('sources', [])]
        default = next((sp for sp in channels.default_specs(roles, drumsep=bool(info.get('drumsep')))
                        if sp['name'] == st.channel), None)
        if default is None:
            return {'CANCELLED'}
        ov = dict(overrides(sc))
        ov.pop(st.channel, None)
        sc['mixxer_overrides'] = json.dumps(ov)
        sc['mixxer_overrides_dir'] = d
        name = st.channel

        def done(scn, job, status):
            bake.rebake_channels(scn, d, (status.get('result') or {}).get('channels', [name]))
            from . import audioview
            audioview.invalidate()
            scn.mixxer.status = '%s back to the default detection' % name
            _load_spec(scn.mixxer_studio, bpy.context)
        jobs.start_channels(sc, d, [default], done, reset=True)
        return {'FINISHED'}


class MIXXER_OT_grid_shift(bpy.types.Operator):
    """Move bar 1 one beat earlier or later (when the downbeat is off by a beat)"""
    bl_idname = 'mixxer.grid_shift'
    bl_label = 'Shift Bar 1'
    beats: IntProperty(default=1)

    def execute(self, context):
        sc = context.scene
        info = song(sc)
        b = info.get('beats') or {}
        if not b.get('bpm'):
            return {'CANCELLED'}
        q = int(b.get('beats_per_bar', 4) or 4)
        from . import transport
        bt, b0 = transport.beat_times(sc)
        if len(bt) > 1:                    # the beat before / after bar 1 (tracked beats and tempo maps too)
            k = b0 + self.beats
            if k < 0:
                k += transport.bar_beats(sc, 0)
            k = min(max(k, 0), len(bt) - 1)
            t = float(bt[k])
        else:
            t = float(b.get('beat0_time', 0.0)) + self.beats * 60.0 / float(b['bpm'])
            if t < 0:
                t += q * 60.0 / float(b['bpm'])
        from .ops import start_import
        try:
            files = json.loads(sc.get('mixxer_inputs', '[]'))
        except Exception:
            files = []
        if not files:
            return {'CANCELLED'}
        return start_import(context, files, hint_bpm=b.get('bpm'), downbeat_time=t, report=self.report)


def _sections(scene):
    return [dict(s) for s in song(scene).get('sections', [])]


def _now(scene):
    ctrl = bpy.data.objects.get('AUDIO_CTRL')
    start = int(ctrl.get('mx_start', scene.frame_start)) if ctrl else scene.frame_start
    return (scene.frame_current - start) / float(scene.render.fps)


def _snap_bar(scene, t):
    """The bar line nearest t: the tempo map's bars (tracked tempo, 5/4 and 7/8 bars), so section edges stay on
    downbeats."""
    b = song(scene).get('beats') or {}
    if float(b.get('bpm', 0) or 0) <= 0:
        return t
    from . import transport
    return transport.snap_bar(scene, t)


class MIXXER_OT_section_label(bpy.types.Operator):
    """Change what this section is (Drop / Build / Break ...): drop-driven effects follow"""
    bl_idname = 'mixxer.section_label'
    bl_label = 'Section Label'
    index: IntProperty()
    label: EnumProperty(items=[(x, x.upper() if x == 'Drop' else x, '') for x in LABELS])

    def invoke(self, context, event):
        idx = self.index

        def draw(menu, ctx):
            menu.layout.operator_context = 'EXEC_DEFAULT'
            for lab in LABELS:
                op = menu.layout.operator('mixxer.section_label', text=lab.upper() if lab == 'Drop' else lab)
                op.index, op.label = idx, lab
        context.window_manager.popup_menu(draw, title='Section %d' % (idx + 1))
        return {'FINISHED'}

    def execute(self, context):
        secs = _sections(context.scene)
        if not 0 <= self.index < len(secs):
            return {'CANCELLED'}
        s = secs[self.index]
        s['label'] = self.label
        if self.label in ('Drop', 'Main'):
            s['energy'] = max(float(s.get('energy', 0.5)), 0.9)
        bake.set_sections(context.scene, secs)
        _after_edit(context)
        return {'FINISHED'}


class MIXXER_OT_section_split(bpy.types.Operator):
    """Start a new section at the playhead (snapped to the nearest bar)"""
    bl_idname = 'mixxer.section_split'
    bl_label = 'Split Section Here'
    label: EnumProperty(items=[(x, x, '') for x in LABELS], default='Drop')

    def execute(self, context):
        sc = context.scene
        secs = _sections(sc)
        t = _snap_bar(sc, _now(sc))
        if not secs or any(abs(s['start'] - t) < 0.5 for s in secs):
            self.report({'WARNING'}, 'A section already starts here')
            return {'CANCELLED'}
        cur = next((s for s in secs if s['start'] <= t < s['end']), secs[-1])
        new = dict(cur, start=t, label=self.label)
        if self.label in ('Drop', 'Main'):
            new['energy'] = max(float(cur.get('energy', 0.5)), 0.9)
        secs.append(new)
        bake.set_sections(sc, secs)
        _after_edit(context)
        return {'FINISHED'}


class MIXXER_OT_section_move(bpy.types.Operator):
    """Move this section's start to the playhead (snapped to the nearest bar)"""
    bl_idname = 'mixxer.section_move'
    bl_label = 'Move Section Start Here'
    index: IntProperty()

    def execute(self, context):
        sc = context.scene
        secs = _sections(sc)
        if not 0 < self.index < len(secs):
            self.report({'WARNING'}, 'The first section always starts at 0:00')
            return {'CANCELLED'}
        t = _snap_bar(sc, _now(sc))
        lo = secs[self.index - 1]['start'] + 0.5
        hi = secs[self.index + 1]['start'] - 0.5 if self.index + 1 < len(secs) else 1e9
        if not lo < t < hi:
            self.report({'WARNING'}, 'Put the playhead between the neighbouring sections first')
            return {'CANCELLED'}
        secs[self.index]['start'] = t
        bake.set_sections(sc, secs)
        _after_edit(context)
        return {'FINISHED'}


class MIXXER_OT_section_remove(bpy.types.Operator):
    """Merge this section into the one before it"""
    bl_idname = 'mixxer.section_remove'
    bl_label = 'Remove Section'
    index: IntProperty()

    def execute(self, context):
        secs = _sections(context.scene)
        if not 0 < self.index < len(secs):
            return {'CANCELLED'}
        del secs[self.index]
        bake.set_sections(context.scene, secs)
        _after_edit(context)
        return {'FINISHED'}


def _after_edit(context):
    from . import audioview
    audioview.invalidate()
    context.scene.mixxer.status = 'Sections updated: %s' % ', '.join(
        (s['label'].upper() if s['label'] == 'Drop' else s['label']) for s in song(context.scene).get('sections', []))
    for w in context.window_manager.windows:
        for a in w.screen.areas:
            a.tag_redraw()


# ------------------------------------------------------------------------------------ panel bodies
def _fmt(t):
    return '%d:%04.1f' % (int(t // 60), t % 60)


def draw_stems(layout, context):
    sc = context.scene
    sts = strips(sc)
    if not sts:
        layout.label(text='Drop a song to mix its stems here', icon='INFO')
        return
    row = layout.row(align=True)
    row.label(text='Hear')
    row.operator('mixxer.monitor', text='Mix', depress=not sc.mixxer.stems_audible).what = 'MIX'
    row.operator('mixxer.monitor', text='Stems', depress=sc.mixxer.stems_audible).what = 'STEMS'
    layout.prop(sc.mixxer_studio, 'vis_follow', text='Visuals follow what you hear', icon='HIDE_OFF')
    from . import logicui
    col = layout.column(align=True)
    hm = heard_map(sc)
    fm, fs = song_flags(sc)
    r = col.row(align=True)
    r.operator('mixxer.song_folder', text='', icon='MUTE_IPO_ON' if fm else 'MUTE_IPO_OFF', depress=fm).action = 'MUTE'
    r.operator('mixxer.song_folder', text='', icon='SOLO_ON' if fs else 'SOLO_OFF', depress=fs).action = 'SOLO'
    r.label(text='Song (folder)', icon='FILE_FOLDER')
    for s in sts:
        r = col.row(align=True)
        r.active = hm.get(_lane(s), True)
        um = user_mute(s)
        r.operator('mixxer.stem_mute', text='', icon='MUTE_IPO_ON' if um else 'MUTE_IPO_OFF',
                   depress=um).name = s.name
        r.operator('mixxer.stem_solo', text='', icon='SOLO_ON' if s.get('mx_solo') else 'SOLO_OFF',
                   depress=bool(s.get('mx_solo'))).name = s.name
        sub = r.row(align=True)
        sub.scale_x = 0.55
        sub.label(text=('    ' if is_song(s) else '') + ('    ' if s.get('mixxer') in DRUM_PIECES else '') +
                  logicui.stem_title(_lane(s)))
        r.prop(s, 'volume', text='', slider=True)


def draw_detect(layout, context):
    sc = context.scene
    st = sc.mixxer_studio
    names = tunable_channels(sc)
    if not names:
        layout.label(text='Drop a song first', icon='INFO')
        return
    meta = song(sc).get('channels', {}).get(st.channel, {})
    layout.prop(st, 'channel')
    kind = meta.get('kind', '')
    tuned = '  ·  tuned' if st.channel in overrides(sc) else ''
    if meta.get('hits') is not None:
        layout.label(text='%s hits  ·  %s from %s%s' % (meta['hits'], kind.title(), meta.get('source', '').title(),
                                                     tuned), icon='KEYTYPE_KEYFRAME_VEC')
    else:
        layout.label(text='%s from %s%s' % (kind.title(), meta.get('source', '').title(), tuned),
                     icon='IPO_EASE_IN_OUT')
    col = layout.column(align=True)
    col.use_property_split = True
    col.use_property_decorate = False
    col.prop(st, 'source')
    r = col.row(align=True)
    r.prop(st, 'low', text='Band (Hz)')
    r.prop(st, 'high', text='')
    if kind == 'HITS':
        col.prop(st, 'method')
        col.prop(st, 'sensitivity', slider=True)
        col.prop(st, 'min_gap')
        col.prop(st, 'quantize')
        sub = col.row()
        sub.active = st.quantize != '0'
        sub.prop(st, 'q_strength', slider=True)
    col.prop(st, 'release')
    col.prop(st, 'attack')
    col.prop(st, 'curve')
    col.prop(st, 'db_range')
    r = layout.row(align=True)
    r.scale_y = 1.3
    r.operator('mixxer.redetect', icon='FILE_REFRESH')
    r.operator('mixxer.detect_reset', text='', icon='LOOP_BACK')
    tips = {'HITS': 'Missed hits: raise Sensitivity. Double hits: raise Min gap. Strobing: raise Decay.',
            'LEVEL': 'Too twitchy: raise Decay. Too flat: raise Curve or lower Range.',
            'GATE': 'Gate opens while the stem plays: lower Range to ignore bleed.'}
    if kind in tips:
        from .ui import _wrap
        _wrap(layout, tips[kind], width=46, icon='QUESTION')


def draw_grid(layout, context):
    from . import tempo_ui
    tempo_ui.draw_tempo(layout, context)
    layout.separator(factor=0.5)
    tempo_ui.draw_meter(layout, context)
    layout.separator(factor=0.5)
    from . import tempocheck_ui
    tempocheck_ui.draw(layout, context, compact=True)


def draw_sections(layout, context):
    sc = context.scene
    secs = song(sc).get('sections', [])
    if not secs:
        layout.label(text='Drop a song first', icon='INFO')
        return
    now = _now(sc)
    from . import songfeel
    from .engine import feel as FE
    feel_on = songfeel.measured(sc)
    col = layout.column(align=True)
    for i, s in enumerate(secs):
        r = col.row(align=True)
        here = s['start'] <= now < s['end']
        lab = s['label'].upper() if s['label'] == 'Drop' else s['label']
        r.operator('mixxer.jump', text=_fmt(s['start']), icon='PLAY' if here else 'BLANK1',
                   depress=here).seconds = s['start']
        r.operator('mixxer.section_label', text=lab, icon='KEYTYPE_EXTREME_VEC' if s['label'] in ('Drop', 'Main')
                   else 'KEYTYPE_BREAKDOWN_VEC' if s['label'] == 'Build' else 'DOT').index = i
        if feel_on:                     # how fast it feels (songfeel.py): '220 → 110 ½', click to change
            fr = songfeel.section_row(sc, s) or {}
            if fr.get('bpm'):
                op = r.operator('mixxer.feel_menu', text=FE.feel_text(fr['bpm'], fr.get('factor', 1.0), short=True) +
                                (' •' if fr.get('override') is not None else ''))
                op.index = i
        sub = r.row(align=True)
        sub.enabled = i > 0
        sub.operator('mixxer.section_move', text='', icon='TRACKING_FORWARDS_SINGLE').index = i
        sub.operator('mixxer.section_remove', text='', icon='X').index = i
    r = layout.row(align=True)
    r.operator_menu_enum('mixxer.section_split', 'label', text='New section at playhead', icon='ADD')
    layout.label(text='Drop / Main sections switch on the heavy look', icon='INFO')


CLASSES = [MixxerStudio, MIXXER_OT_stem_solo, MIXXER_OT_stem_mute, MIXXER_OT_monitor, MIXXER_OT_redetect,
           MIXXER_OT_detect_reset,
           MIXXER_OT_grid_shift, MIXXER_OT_section_label, MIXXER_OT_section_split, MIXXER_OT_section_move,
           MIXXER_OT_section_remove]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.Scene.mixxer_studio = bpy.props.PointerProperty(type=MixxerStudio)


def unregister():
    del bpy.types.Scene.mixxer_studio
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
