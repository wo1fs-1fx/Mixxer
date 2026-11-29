"""Bass Notes (Phase 2 c): the notes the bass stem plays, as two channels for Audio Reactions, React To, Kinetic and the
Mixer's Bass strip:
  bass_note    a hit on every new bass note (its loudness), fading after a quarter of a second
  bass_pitch   where the note sits in the song's bass range: 0 lowest .. 1 highest, held until the next note

Opt-in per song: Find Bass Notes (the Track panel) runs engine/notesjob.py in the background. It always runs
Mixxer's own tracker, and Basic Pitch too when it's installed (Optional Models: Spotify's model with ONNX Runtime,
no TensorFlow). The song's switch picks which one makes the channels: Basic Pitch or Mixxer's own; Remove takes the
channels away again (the song plays exactly as before). Until you've compared them by ear, Mixxer's own is the
default; Basic Pitch is one click away. Both note lists, and the switch, are kept with the song in
notes.json next to analysis.json, so dropping the same song again brings them back. The channels are baked like
every other channel (AUDIO_CTRL keys, MX_DATA_Chan): nothing runs at render time.
"""
import json
import os
import time

import bpy
import numpy as np
from bpy.props import EnumProperty

from . import bake, jobs, paths
from .engine import bassnotes as BN
from .sep import extras

NOTES_JSON = 'notes.json'
STATE = 'mixxer_notes'
KEY = 'basic_pitch'
CHANNELS = ('bass_note', 'bass_pitch')
SOURCES = [('basic_pitch', 'Basic Pitch', 'The notes Spotify\'s Basic Pitch model found'),
           ('own', 'Mixxer\'s own', 'The notes Mixxer\'s own tracker found (no model)')]
LABEL = {k: lab for k, lab, _ in SOURCES}
DESC = {'bass_note': 'A hit on every new bass note (its loudness), fading after a quarter of a second',
        'bass_pitch': 'Where the bass note sits in the song\'s bass range: 0 lowest .. 1 highest'}
_CACHE = {'s': None, 'v': None}
_FILE = {'p': '', 'm': 0.0, 'v': None}


# ====================================================================================== where things are
def song_dir(scene):
    d = scene.get('mixxer_dir', '') if scene is not None else ''
    d = bpy.path.abspath(d) if d else ''
    return d if d and os.path.isdir(d) else ''


def installed():
    return extras.installed(paths.RUNTIME, KEY)


def load(d):
    """The song's notes.json (read again when it changes), or None."""
    if not d:
        return None
    p = os.path.join(d, NOTES_JSON)
    try:
        m = os.path.getmtime(p)
    except OSError:
        return None
    if _FILE['p'] != p or _FILE['m'] != m:
        try:
            with open(p) as f:
                _FILE.update(p=p, m=m, v=json.load(f))
        except (OSError, ValueError):
            return None
    return _FILE['v']


def _save_switch(d, **kw):
    p = os.path.join(d, NOTES_JSON)
    try:
        with open(p) as f:
            res = json.load(f)
    except (OSError, ValueError):
        return False
    res.update(kw)
    tmp = p + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(res, f, indent=0)
    os.replace(tmp, p)
    _FILE['m'] = 0.0
    return True


def bass_stem(scene):
    for s in (bake.song_cached(scene) or {}).get('sources') or []:
        if s.get('role') == 'BASS' and s.get('path'):
            return s['path']
    return ''


def stem_print(info):
    """The fingerprint of the song's bass stem as it is now (as notesjob.fingerprint), or ''."""
    for s in (info or {}).get('sources') or []:
        p = s.get('path')
        if s.get('role') == 'BASS' and p and os.path.exists(p):
            st = os.stat(p)
            return '%s/%s:%d:%d' % (os.path.basename(os.path.dirname(p)), os.path.basename(p), st.st_size,
                                    int(st.st_mtime))
    return ''


def current(res, info):
    """The notes are of the song's bass stem as it is now (a new split or another stem set changes the stem: Find
    Again)."""
    return bool(res) and bool(res.get('stem')) and res.get('stem') == stem_print(info)


# ====================================================================================== the scene's copy
def state(scene):
    """{'dir', 'on', 'use', 'summary': {source: summary}, 'range', 'skipped', 'measured'} kept in the scene, or {}."""
    s = scene.get(STATE) if scene is not None else None
    if not s:
        return {}
    if _CACHE['s'] == s:
        return _CACHE['v']
    try:
        v = json.loads(s)
    except Exception:
        v = {}
    _CACHE['s'], _CACHE['v'] = s, v
    return v


def _set_state(scene, st):
    if st is None:
        if STATE in scene.keys():
            del scene[STATE]
        return
    scene[STATE] = json.dumps(st, default=float)


def on(scene):
    return bool(state(scene).get('on'))


def pick(res, use=None):
    """Which way's notes make the channels: the switch's, else Mixxer's own (Basic Pitch is one click away; it
    becomes the default only after you've compared them by ear), else whichever was found."""
    srcs = (res or {}).get('sources') or {}
    use = use or (res or {}).get('use')
    if use in srcs:
        return use
    return 'own' if 'own' in srcs else ('basic_pitch' if 'basic_pitch' in srcs else None)


def meta(src):
    return {k: {'name': k, 'kind': 'NOTES', 'source': 'BASS', 'by': src} for k in CHANNELS}


def values(res, src, n_frames, fps):
    """The two channels (n_frames each) from a way's notes, and the bass range (lo, hi) in MIDI."""
    notes = [tuple(q) for q in ((res.get('sources') or {}).get(src) or {}).get('notes') or []]
    dur = max(float(res.get('duration') or 0.0), (n_frames - 1) / float(fps))
    ch = BN.channels(notes, dur, fps)
    out = {}
    for k in CHANNELS:
        v = ch[k][:n_frames]
        if len(v) < n_frames:
            v = np.pad(v, (0, n_frames - len(v)), mode='edge' if len(v) else 'constant')
        out[k] = v
    return out, ch['range']


def _scene_state(d, res, src):
    return {'dir': d, 'on': bool(res.get('on', True)), 'use': src,
            'summary': {k: (v.get('summary') or {}) for k, v in (res.get('sources') or {}).items()},
            'seconds': {k: v.get('seconds') for k, v in (res.get('sources') or {}).items()},
            'skipped': res.get('basic_pitch_skipped', ''), 'measured': res.get('measured', ''),
            'stem': res.get('stem_name', '')}


# ====================================================================================== baking
def prepare(info, arrays, d, scene=None):
    """Before a song is baked (bake.bake): its bass_note / bass_pitch into arrays and their meta into info, when the
    song has notes and its channels are on. The scene's switch wins over the file when it is this song's (an undo
    in the scene). Returns the state to keep in the scene, or None."""
    res = load(d) if d and os.path.isdir(d) else None
    if not res or not (res.get('sources') or {}):
        return None
    if not current(res, info):              # another bass stem now (a new split, another stem set): Find Again
        return {'dir': d, 'on': False, 'stale': True}
    ss = state(scene) if scene is not None else {}
    if ss.get('stale'):                     # (that was another stem's: not your switch)
        ss = {}
    want_on = ss.get('on') if ss.get('dir') == d and 'on' in ss else res.get('on', True)
    src = pick(res, ss.get('use') if ss.get('dir') == d else None)
    if src is None:
        return None
    res = dict(res, on=bool(want_on))
    st = _scene_state(d, res, src)
    if not want_on:
        return st
    vals, rng = values(res, src, int(info['n_frames']), int(info['fps']))
    for k, v in vals.items():
        arrays['ch_' + k] = v
    info.setdefault('channels', {}).update(meta(src))
    order = info.get('channel_order')
    if isinstance(order, list):
        for k in CHANNELS:
            if k not in order:
                order.append(k)
    st['range'] = [float(rng[0]), float(rng[1])]
    return st


def after_bake(scene, st):
    _set_state(scene, st)
    _describe()


def _describe():
    ctrl = bpy.data.objects.get(bake.CTRL)
    if ctrl is None:
        return
    for k in CHANNELS:
        if k in ctrl.keys():
            try:
                ctrl.id_properties_ui(k).update(min=0.0, max=1.0, soft_min=0.0, soft_max=1.0, description=DESC[k])
            except Exception:
                pass


def _redraw():
    try:
        from . import audioview
        audioview.invalidate()
        audioview.tag_scopes()
    except Exception:
        pass
    try:
        for w in bpy.context.window_manager.windows:
            for a in w.screen.areas:
                a.tag_redraw()
    except Exception:
        pass


def apply(scene):
    """Bake the channels from the song's notes.json now (after Find Bass Notes, or a switch): AUDIO_CTRL and
    MX_DATA_Chan, the scene's copy. -> the way used, or None."""
    d = song_dir(scene)
    res = load(d)
    if not res:
        return None
    info = bake.song(scene) or {}
    ctrl = bpy.data.objects.get(bake.CTRL)
    data = bpy.data.objects.get('MX_DATA_Chan')
    if ctrl is None or data is None:
        return None
    src = pick(res)
    if src is None:
        return None
    if not current(res, info):
        _drop_channels(scene)
        _set_state(scene, {'dir': d, 'on': False, 'stale': True})
        _redraw()
        return None
    if not res.get('on', True):
        _drop_channels(scene)
        _set_state(scene, _scene_state(d, res, src))
        _redraw()
        return src
    n = len(data.data.vertices)
    fps = int(info.get('fps') or scene.render.fps)
    vals, rng = values(res, src, n, fps)
    bake.write_channels(scene, vals, meta(src))
    names = list(ctrl.get('mx_song_channels', []) or [])
    for k in CHANNELS:
        if k not in names:
            names.append(k)
    ctrl['mx_song_channels'] = names          # the next song's bake silences them when it has no notes
    _describe()
    st = _scene_state(d, res, src)
    st['range'] = [float(rng[0]), float(rng[1])]
    _set_state(scene, st)
    _redraw()
    return src


def _drop_channels(scene):
    """Take the two channels away: their keys, their values (0), the data mesh's attributes, the menus' entries."""
    ctrl = bpy.data.objects.get(bake.CTRL)
    if ctrl is not None:
        try:
            fcs = bake._fcurves(ctrl)
            for k in CHANNELS:
                fc = fcs.find('["%s"]' % k)
                if fc is not None:
                    fcs.remove(fc)
        except Exception as e:
            print('Mixxer bass notes: keys', e)
        for k in CHANNELS:
            if k in ctrl.keys():
                ctrl[k] = 0.0
        for key in ('mx_channels', 'mx_song_channels'):
            names = [n for n in (ctrl.get(key, []) or []) if n not in CHANNELS]
            ctrl[key] = names
        ctrl.update_tag()
    data = bpy.data.objects.get('MX_DATA_Chan')
    if data is not None and data.data is not None:
        me = data.data
        for k in CHANNELS:
            for an in ('ch_' + k, 'o_ch_' + k):
                a = me.attributes.get(an)
                if a is not None:
                    me.attributes.remove(a)
        me.update()
        data.update_tag()
    info = bake.song(scene)
    if info and any(k in (info.get('channels') or {}) for k in CHANNELS):
        for k in CHANNELS:
            info['channels'].pop(k, None)
        scene['mixxer_song'] = json.dumps(info, default=float)


# ====================================================================================== the job
def run(scene, use_model=True):
    d = song_dir(scene)
    job = {'runtime': paths.RUNTIME, 'use_model': bool(use_model and installed())}

    def done(sc, j, st):
        if st.get('error'):
            sc.mixxer.status = st.get('message', 'Bass notes failed')
            return
        _FILE['m'] = 0.0
        if sc.get('mixxer_dir') and song_dir(sc) == d:
            res = load(d)
            if res is not None and not res.get('on', True):     # found again after Remove: on again
                _save_switch(d, on=True)
            apply(sc)
        sc.mixxer.status = st.get('message', 'Bass notes ready')
    return jobs.start_extra_job(scene, 'notes', paths.NOTESJOB, d, job, done)


def _poll_song(cls, context):
    sc = context.scene
    if sc.get('mx_live') or not song_dir(sc):
        cls.poll_message_set('Drop a song first')
        return False
    if not bass_stem(sc):
        cls.poll_message_set('This song has no bass stem (it came as one mix): split it first (Track > Stems)')
        return False
    if jobs.busy(sc):
        cls.poll_message_set('Mixxer is busy')
        return False
    return True


class MIXXER_OT_bass_notes_find(bpy.types.Operator):
    """Find the notes the bass stem plays and make the bass_note and bass_pitch channels (Basic Pitch when it's
    installed, and Mixxer's own tracker)"""
    bl_idname = 'mixxer.bass_notes_find'
    bl_label = 'Find Bass Notes'

    @classmethod
    def poll(cls, context):
        return _poll_song(cls, context)

    def execute(self, context):
        run(context.scene)
        return {'FINISHED'}


class MIXXER_OT_bass_notes_use(bpy.types.Operator):
    """Which notes make the bass_note and bass_pitch channels"""
    bl_idname = 'mixxer.bass_notes_use'
    bl_label = 'Bass Notes From'
    bl_options = {'REGISTER', 'UNDO'}
    use: EnumProperty(items=SOURCES, default='basic_pitch')

    @classmethod
    def description(cls, context, props):
        return dict((k, d) for k, _, d in SOURCES).get(props.use, cls.__doc__)

    def execute(self, context):
        sc = context.scene
        d = song_dir(sc)
        res = load(d)
        if not res or self.use not in (res.get('sources') or {}):
            self.report({'WARNING'}, 'No notes from %s for this song: Find Bass Notes first' % LABEL[self.use])
            return {'CANCELLED'}
        _save_switch(d, use=self.use, on=True)
        apply(sc)
        sc.mixxer.status = 'Bass notes from %s' % LABEL[self.use]
        return {'FINISHED'}


class MIXXER_OT_bass_notes_remove(bpy.types.Operator):
    """Take the bass_note and bass_pitch channels away from this song (the notes stay with the song: switch them
    on again any time)"""
    bl_idname = 'mixxer.bass_notes_remove'
    bl_label = 'Remove Bass Note Channels'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        sc = context.scene
        d = song_dir(sc)
        if d:
            _save_switch(d, on=False)
        _drop_channels(sc)
        st = dict(state(sc))
        if st:
            st['on'] = False
            _set_state(sc, st)
        _redraw()
        sc.mixxer.status = 'Bass note channels removed'
        return {'FINISHED'}


class MIXXER_OT_bass_notes_on(bpy.types.Operator):
    """Make the bass_note and bass_pitch channels again from the notes found before"""
    bl_idname = 'mixxer.bass_notes_on'
    bl_label = 'Use Bass Notes'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        sc = context.scene
        d = song_dir(sc)
        if not d or not _save_switch(d, on=True):
            return {'CANCELLED'}
        apply(sc)
        return {'FINISHED'}


# ====================================================================================== the panel
def _line(s):
    if not s or not s.get('count'):
        return 'no notes'
    return '%d notes, %s to %s (mostly %s), %d a minute' % (s['count'], s['lo_name'], s['hi_name'],
                                                            s['median_name'], round(s['per_minute']))


def draw_panel(layout, context):
    _draw_panel(layout, context)
    try:                                # drawn in full (the GUI test reads it)
        from . import logicui
        logicui.SEEN['bass_notes_panel'] = time.time()
    except Exception:
        pass


def _draw_panel(layout, context):
    sc = context.scene
    col = layout.column(align=True)
    if not bass_stem(sc):
        col.label(text='Needs a bass stem: this song came as one mix', icon='INFO')
        col.label(text='Split it into stems first (Track > Stems)', icon='BLANK1')
        return
    d = song_dir(sc)
    res = load(d) or {}
    st = state(sc)
    srcs = res.get('sources') or {}
    if srcs and not current(res, bake.song_cached(sc)):
        col.label(text='The bass stem changed (a new split or stem set): find the notes again', icon='ERROR')
        srcs = {}
    row = col.row(align=True)
    row.scale_y = 1.2
    row.operator('mixxer.bass_notes_find', text='Find Again' if srcs else 'Find Bass Notes', icon='VIEWZOOM')
    if not installed():
        box = layout.box()
        box.label(text='Basic Pitch isn\'t installed: Mixxer\'s own tracker finds the notes', icon='INFO')
        op = box.operator('mixxer.install_extra', text='Install Basic Pitch (about 22 MB, Apache-2.0)',
                          icon='IMPORT')
        op.key = KEY
    if not srcs:
        layout.label(text='Adds bass_note (each new note) and bass_pitch (low .. high)', icon='BLANK1')
        return
    use = pick(res)
    is_on = bool(res.get('on', True))
    box = layout.box()
    head = box.row(align=True)
    head.label(text='Notes from' if is_on else 'Notes found (channels off)', icon='SOUND')
    for k, lab, _ in SOURCES:
        if k in srcs:
            r = box.row(align=True)
            r.operator('mixxer.bass_notes_use', text=lab, depress=is_on and use == k,
                       icon='RADIOBUT_ON' if is_on and use == k else 'RADIOBUT_OFF').use = k
            r.label(text=_line(srcs[k].get('summary')))
    if res.get('basic_pitch_skipped') and 'basic_pitch' not in srcs:
        box.label(text='Basic Pitch: %s' % res['basic_pitch_skipped'], icon='BLANK1')
    r = layout.row(align=True)
    if is_on:
        rng = st.get('range') if st.get('dir') == d else None
        if rng:
            r.label(text='bass_pitch 0 = %s, 1 = %s' % (BN.note_name(int(round(rng[0]))),
                                                        BN.note_name(int(round(rng[1])))), icon='BLANK1')
        r.operator('mixxer.bass_notes_remove', text='', icon='X')
        ctrl = bpy.data.objects.get(bake.CTRL)
        if ctrl is not None and 'bass_note' in ctrl.keys():
            r2 = layout.row(align=True)
            r2.label(text='Now: note %.2f · pitch %.2f' % (float(ctrl['bass_note']), float(ctrl['bass_pitch'])))
    else:
        r.operator('mixxer.bass_notes_on', text='Use the Notes Again', icon='CHECKMARK')
    if res.get('measured'):
        layout.label(text='Found %s from %s' % (res['measured'], res.get('stem_name', 'the bass stem')),
                     icon='BLANK1')


class MIXXER_PT_bass_notes_pop(bpy.types.Panel):
    """The Bass Notes panel as a popover (the Studio's Bass track menu)"""
    bl_idname = 'MIXXER_PT_bass_notes_pop'
    bl_label = 'Bass Notes'
    bl_space_type = 'TOPBAR'
    bl_region_type = 'HEADER'
    bl_ui_units_x = 24

    def draw(self, context):
        draw_panel(self.layout, context)


CLASSES = [MIXXER_OT_bass_notes_find, MIXXER_OT_bass_notes_use, MIXXER_OT_bass_notes_remove,
           MIXXER_OT_bass_notes_on, MIXXER_PT_bass_notes_pop]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
