"""Audio tracks you add to a song, and the song's folder (Logic's Track Stack).

Audio tracks
  Drag sound files from the Finder into the Studio's Tracks view (or use + New Audio Track): each drop makes a
  region where you let go, on the beat. Dropped on an audio track it adds a region to that track; anywhere else it
  makes a new track. A track is a set of Blender sound strips that share mx_track = 'aud1': the first region carries
  the track (mixxer = 'AUD1', its mute / solo flags, the volume its fader moves), the other regions follow it (their
  volume through a driver, their mute in studio.apply_audibility). The files are copied into the song's folder
  ('Audio Files' next to its stems), so the song keeps them. Audio tracks play in both monitor modes, like the SFX
  track, and the FX job measures them for the visuals: a level channel (aud1) and a hits channel (aud1_hit), plus a
  waveform and spectrum, and the visualizers' Mix includes what you added.

  Regions: drag to move (on the beat; Control: freely), Option-drag to copy, drag onto another audio track or
  below the tracks to move it there; Delete removes the selected region; right-click for split, repeat, move to
  the playhead.

The song folder
  The song's own tracks (Mix and stems) sit in a folder track (Logic's Track Stack) in Tracks and the Mixer: open or
  closed (scene['mx_folder_open']), with M / S for the whole song (scene['mx_song_mute'], ['mx_song_solo']) and a
  fader that moves all its tracks together (scene['mx_song_vol']).
"""
import json
import os
import re
import shutil

import bpy
import numpy as np
from bpy.props import BoolProperty, CollectionProperty, EnumProperty, FloatProperty, StringProperty

from . import bake

AUDIO_DIR = 'Audio Files'
EXTS = ('.wav', '.wave', '.aif', '.aiff', '.mp3', '.m4a', '.flac', '.ogg', '.caf', '.aac')
BASE_CH = 24          # sequencer channels from here up hold the audio tracks' regions (the song uses 1 ..)
COLORS = [(0.32, 0.66, 0.96), (0.96, 0.76, 0.26), (0.62, 0.86, 0.40), (0.96, 0.46, 0.56), (0.64, 0.52, 0.96),
          (0.36, 0.86, 0.76), (0.96, 0.60, 0.30), (0.78, 0.78, 0.84)]
NEW = '__new__'       # a drag target: a new track under the others


# ====================================================================================== the song folder
def folder_open(scene):
    return bool(scene.get('mx_folder_open', True))


def drums_open(scene):
    """The Drums track's drum pieces (Split Drums) are shown under it."""
    return bool(scene.get('mx_drums_open', True))


def set_drums_open(scene, on):
    scene['mx_drums_open'] = bool(on)


def set_folder_open(scene, on):
    scene['mx_folder_open'] = bool(on)


def song_title(scene):
    info = bake.song_cached(scene) or {}
    return info.get('name') or 'Song'


def song_dir(scene):
    return scene.get('mixxer_dir') or ''


def folder_volume(scene):
    return float(scene.get('mx_song_vol', 1.0))


def set_folder_volume(scene, v):
    """The folder's fader: every track of the song moves with it (their balance stays)."""
    from . import studio
    v = max(0.001, min(2.0, float(v)))       # never quite 0: the tracks keep their balance
    old = folder_volume(scene)
    if abs(v - old) < 1e-9:
        return
    r = v / max(old, 1e-6)
    for s in studio.strips(scene):
        if studio.is_song(s):
            s.volume = max(0.0, min(8.0, float(s.volume) * r))
    studio.sync_drum_group(scene)           # the drum pieces moved with the Drums track already
    scene['mx_song_vol'] = v


def reset_song(scene):
    """A new song: no audio tracks, the folder open, its flags off."""
    seq = scene.sequence_editor
    if seq is not None:
        for s in list(seq.strips):
            if s.get('mx_track'):
                _unlink_volume(scene, s)
                seq.strips.remove(s)
    scene['mx_user_tracks'] = '[]'
    for k, v in (('mx_folder_open', True), ('mx_song_mute', False), ('mx_song_solo', False), ('mx_song_vol', 1.0),
                 ('mx_sel_region', '')):
        scene[k] = v


# ====================================================================================== the registry
def registry(scene):
    try:
        return json.loads(scene.get('mx_user_tracks', '[]')) or []
    except Exception:
        return []


def _save(scene, lst):
    scene['mx_user_tracks'] = json.dumps(lst)


def _all_strips(scene):
    seq = scene.sequence_editor
    return list(seq.strips) if seq is not None else []


def regions(scene, key):
    out = [s for s in _all_strips(scene) if s.get('mx_track') == key]
    out.sort(key=lambda s: (s.frame_final_start, s.channel))
    return out


def primary(scene, key):
    tag = key.upper()
    return next((s for s in _all_strips(scene) if s.get('mixxer') == tag), None)


def user_tracks(scene):
    """The audio tracks that still have regions, in their order."""
    have = {s.get('mx_track') for s in _all_strips(scene) if s.get('mx_track')}
    return [t for t in registry(scene) if t['key'] in have]


def track(scene, key):
    return next((t for t in registry(scene) if t['key'] == key), None)


def is_track_lane(lane):
    return bool(re.match(r'^aud\d+$', str(lane)))


def title(scene, key):
    t = track(scene, key)
    return t['name'] if t else key.title()


def color(scene, key):
    t = track(scene, key)
    return tuple(t['color']) if t and t.get('color') else COLORS[0]


def add_track(scene, name):
    lst = registry(scene)
    n = max([int(t['key'][3:]) for t in lst if is_track_lane(t['key'])] + [0]) + 1
    entry = {'key': 'aud%d' % n, 'name': (name or 'Audio %d' % n)[:40], 'color': list(COLORS[(n - 1) % len(COLORS)])}
    lst.append(entry)
    _save(scene, lst)
    return entry


def rename_track(scene, key, name):
    lst = registry(scene)
    for t in lst:
        if t['key'] == key:
            t['name'] = name[:40]
    _save(scene, lst)


def drop_track(scene, key):
    _save(scene, [t for t in registry(scene) if t['key'] != key])


def move_track(scene, key, delta):
    lst = registry(scene)
    i = next((j for j, t in enumerate(lst) if t['key'] == key), None)
    if i is None:
        return
    k = max(0, min(len(lst) - 1, i + delta))
    lst.insert(k, lst.pop(i))
    _save(scene, lst)


# ====================================================================================== files
def audio_dir(scene):
    d = song_dir(scene)
    if not d:
        return ''
    out = os.path.join(d, AUDIO_DIR)
    os.makedirs(out, exist_ok=True)
    return out


def import_file(scene, path):
    """Copy a dropped file into the song's folder (Logic copies into the project's Audio Files) -> its new path.
    A file already in there stays where it is."""
    path = os.path.abspath(bpy.path.abspath(path))
    d = audio_dir(scene)
    if not d or os.path.dirname(path) == os.path.abspath(d):
        return path
    base, ext = os.path.splitext(os.path.basename(path))
    dst = os.path.join(d, base + ext)
    k = 2
    while os.path.exists(dst):
        try:
            if os.path.getsize(dst) == os.path.getsize(path):
                return dst            # the same file dropped again
        except OSError:
            pass
        dst = os.path.join(d, '%s %d%s' % (base, k, ext))
        k += 1
    shutil.copy2(path, dst)
    return dst


def is_audio(path):
    return os.path.splitext(path)[1].lower() in EXTS


def strip_path(s):
    try:
        return bpy.path.abspath(s.sound.filepath) if s.sound else ''
    except Exception:
        return ''


def strip_named(scene, name):
    seq = scene.sequence_editor
    return seq.strips.get(name) if seq is not None and name else None


# ---------------------------------------------------------------------------- waveforms for the regions
ENV = {}
ENV_SR = 8000.0       # a mono copy at this rate, and (min, max) per block of ENV_BLK samples
ENV_BLK = 20


def file_env(path):
    """(rate, raw mono samples, block mins, block maxs, block rate) of an audio file, for drawing its regions."""
    if not path:
        return None
    try:
        st = os.stat(path)
    except OSError:
        return None
    k = (path, st.st_size, int(st.st_mtime))
    if k not in ENV:
        ENV[k] = _compute_env(path)
    return ENV[k]


def _compute_env(path):
    try:
        import aud
        snd = aud.Sound(path)
        try:
            snd = snd.rechannel(1).resample(ENV_SR, False)
            rate = ENV_SR
        except Exception:
            rate = float(snd.specs[0])
        a = np.asarray(snd.data(), np.float32)
        mono = a.mean(axis=1) if a.ndim == 2 else a
    except Exception as e:
        print('Mixxer: no waveform for %s (%s)' % (path, e))
        return None
    blk = ENV_BLK
    m = len(mono) // blk
    if m < 1:
        return (rate, mono, mono.copy(), mono.copy(), rate)
    b = mono[:m * blk].reshape(m, blk)
    return (rate, mono, b.min(axis=1), b.max(axis=1), rate / blk)


def env_cols(env, fa, fb, n):
    """Per-column (min, max) of a file's waveform between fa and fb seconds into it, for n columns."""
    rate, raw, mins_a, maxs_a, erate = env
    if (fb - fa) * erate < n * 2:
        r, lo_a, hi_a = rate, raw, raw
    else:
        r, lo_a, hi_a = erate, mins_a, maxs_a
    L = len(lo_a)
    mins = np.zeros(n, np.float32)
    maxs = np.zeros(n, np.float32)
    if L < 2 or n < 1:
        return mins, maxs
    i = np.clip(np.linspace(fa * r, fb * r, n + 1).astype(np.int64), 0, L)
    s, e = i[:-1], i[1:]
    ok = e > s
    if ok.any():
        ss, ee = s[ok], np.minimum(e[ok], L - 1)
        idx = np.empty(2 * len(ss), np.int64)
        idx[0::2], idx[1::2] = ss, np.maximum(ee, ss)
        mins[ok] = np.minimum.reduceat(lo_a, idx)[0::2]
        maxs[ok] = np.maximum.reduceat(hi_a, idx)[0::2]
    return mins, maxs


# ====================================================================================== regions
def _start_frame(scene):
    ctrl = bpy.data.objects.get(bake.CTRL)
    return int(ctrl.get('mx_start', scene.frame_start)) if ctrl else scene.frame_start


def _fps(scene):
    return scene.render.fps / scene.render.fps_base


def _free_channel(scene, f0, f1, base=BASE_CH, me=None):
    used = {}
    for s in _all_strips(scene):
        if s != me:
            used.setdefault(s.channel, []).append((s.frame_final_start, s.frame_final_end))
    for ch in range(base, 128):
        if all(e <= f0 or b >= f1 for b, e in used.get(ch, [])):
            return ch
    return me.channel if me is not None else base


def _settle(scene, s):
    """Put a region on a free channel of its own (from BASE_CH up)."""
    ch = _free_channel(scene, s.frame_final_start, s.frame_final_end, me=s)
    if ch != s.channel:
        s.channel = ch


def _vol_path(s):
    return s.path_from_id('volume')


def _link_volume(scene, s, prim):
    """s.volume follows the track's first region (the one its fader moves)."""
    try:
        scene.driver_remove(_vol_path(s))
    except Exception:
        pass
    fc = scene.driver_add(_vol_path(s))
    d = fc.driver
    d.type = 'SCRIPTED'
    for v in list(d.variables):
        d.variables.remove(v)
    var = d.variables.new()
    var.name = 'v'
    var.type = 'SINGLE_PROP'
    var.targets[0].id_type = 'SCENE'
    var.targets[0].id = scene
    var.targets[0].data_path = _vol_path(prim)
    d.expression = 'v'


def _unlink_volume(scene, s):
    try:
        scene.driver_remove(_vol_path(s))
    except Exception:
        pass


def add_region(scene, key, path, t, name=None, off=0.0, dur=None):
    """A region of `path` on track `key` starting t seconds into the song (off: seconds into the file, dur: its
    length; None = to the end of the file) -> the strip."""
    seq = scene.sequence_editor or scene.sequence_editor_create()
    fps = _fps(scene)
    f = _start_frame(scene) + int(round(max(0.0, t) * fps))
    fo = max(0, int(round(off * fps)))
    nm = (name or os.path.splitext(os.path.basename(path))[0])[:50]
    s = seq.strips.new_sound(nm, path, _free_channel(scene, f, f + 1), f - fo)
    if fo:
        s.frame_offset_start = fo
    if dur is not None:
        keep = max(1, int(round(dur * fps)))
        tail = s.frame_duration - fo - keep
        if tail > 0:
            s.frame_offset_end = tail
    _settle(scene, s)
    s['mx_track'] = key
    s['mx_region'] = True
    prim = primary(scene, key)
    if prim is None or prim == s:
        s['mixxer'] = key.upper()
        s['mx_umute'] = False
        s['mx_solo'] = False
    else:
        s.volume = prim.volume
        _link_volume(scene, s, prim)
        s.mute = prim.mute
    return s


def remove_region(scene, s):
    key = s.get('mx_track')
    was_prim = bool(s.get('mixxer'))
    flags = (float(s.volume), bool(s.get('mx_umute', False)), bool(s.get('mx_solo', False)))
    _unlink_volume(scene, s)
    seq = scene.sequence_editor
    seq.strips.remove(s)
    rest = regions(scene, key) if key else []
    if not rest:
        drop_track(scene, key)
        return
    if was_prim:
        new = rest[0]
        _unlink_volume(scene, new)
        new['mixxer'] = key.upper()
        new.volume, new['mx_umute'], new['mx_solo'] = flags
        for r in rest[1:]:
            _link_volume(scene, r, new)


def remove_track(scene, key):
    for s in regions(scene, key):
        _unlink_volume(scene, s)
        scene.sequence_editor.strips.remove(s)
    drop_track(scene, key)


def region_time(scene, s):
    """(start, end) of a region in song seconds."""
    f0 = _start_frame(scene)
    fps = _fps(scene)
    return (s.frame_final_start - f0) / fps, (s.frame_final_end - f0) / fps


def region_offset(scene, s):
    """How far into its file the region starts (s)."""
    return s.frame_offset_start / _fps(scene)


def move_region(scene, s, t):
    s.frame_start = _start_frame(scene) + int(round(max(0.0, t) * _fps(scene))) - s.frame_offset_start
    _settle(scene, s)


def copy_region(scene, s, t, key=None):
    """A copy of region s at t on track `key` (default: its own; NEW: a new track) -> the new strip."""
    path = strip_path(s)
    if not path:
        return None
    key = key or s.get('mx_track')
    if key == NEW:
        key = add_track(scene, title(scene, s.get('mx_track', '')))['key']
    a, b = region_time(scene, s)
    return add_region(scene, key, path, t, name=s.name.split('.')[0], off=region_offset(scene, s), dur=b - a)


def move_region_to(scene, s, key, t):
    """Move a region to another track (NEW: a new one) -> the strip that now holds it."""
    if key in (None, s.get('mx_track')):
        move_region(scene, s, t)
        return s
    r = copy_region(scene, s, t, key)
    if r is not None:
        remove_region(scene, s)
    return r


def split_region(scene, s, t):
    """Split a region at t (song seconds) -> the right part, or None when t isn't inside it."""
    a, b = region_time(scene, s)
    fps = _fps(scene)
    if not a + 1.0 / fps < t < b - 1.0 / fps:
        return None
    off = region_offset(scene, s)
    right = add_region(scene, s['mx_track'], strip_path(s), t, name=s.name.split('.')[0], off=off + (t - a),
                       dur=b - t)
    keep = int(round((t - a) * fps))
    s.frame_offset_end = max(0, s.frame_duration - s.frame_offset_start - keep)
    return right


def secondary_regions(scene):
    """The regions of the audio tracks after each track's first one (they follow it)."""
    return [s for s in _all_strips(scene) if s.get('mx_track') and not s.get('mixxer')]


def sync_regions(scene):
    """Every region of a track follows its first one: muted with it (its volume follows through a driver).
    mx_mute_w: what was written, so a mute toggled in Blender's sequencer on any region reads as the track's."""
    prims = {s['mx_track']: s for s in _all_strips(scene) if s.get('mx_track') and s.get('mixxer')}
    for s in secondary_regions(scene):
        p = prims.get(s.get('mx_track'))
        if p is None:
            continue
        if s.mute != p.mute:
            s.mute = p.mute
        if s.get('mx_mute_w') is None or bool(s['mx_mute_w']) != bool(p.mute):
            s['mx_mute_w'] = bool(p.mute)


def job_tracks(scene):
    """What the FX job needs to measure the audio tracks: [{key, regions: [[path, start_s, offset_s, dur_s]]}]."""
    out = []
    fps = _fps(scene)
    f0 = _start_frame(scene)
    for t in user_tracks(scene):
        regs = []
        for s in regions(scene, t['key']):
            p = strip_path(s)
            if not p:
                continue
            regs.append([p, round((s.frame_final_start - f0) / fps, 4), round(s.frame_offset_start / fps, 4),
                         round((s.frame_final_end - s.frame_final_start) / fps, 4)])
        if regs:
            out.append({'key': t['key'], 'regions': regs})
    return out


def snap_beat(scene, t):
    from . import transport
    try:
        return max(0.0, transport.time_at_beat(scene, round(transport.beat_position(scene, t))))
    except Exception:
        return max(0.0, t)


def _changed(context=None):
    try:
        from . import audioview, fx, studio
        sc = (context or bpy.context).scene
        studio.apply_audibility(sc)
        fx.kick()
        audioview.tag_scopes()
        from .logicui import _redraw
        _redraw(context or bpy.context)
    except Exception as e:
        print('Mixxer tracks:', e)


# ====================================================================================== operators
class MIXXER_OT_drop_sounds(bpy.types.Operator):
    """Add audio files to the song: each becomes a region at the beat you drop it on (on an audio track: on that
    track, anywhere else: a new track). The files are copied into the song's folder. With no song loaded the file
    is imported as the song"""
    bl_idname = 'mixxer.drop_sounds'
    bl_label = 'Add Audio Files'
    bl_options = {'REGISTER', 'UNDO'}

    filepath: StringProperty(subtype='FILE_PATH', options={'SKIP_SAVE', 'HIDDEN'})
    directory: StringProperty(subtype='DIR_PATH', options={'SKIP_SAVE', 'HIDDEN'})
    files: CollectionProperty(type=bpy.types.OperatorFileListElement, options={'SKIP_SAVE', 'HIDDEN'})
    filter_glob: StringProperty(default=';'.join('*' + e for e in EXTS), options={'HIDDEN'})
    time: FloatProperty(name='At (s)', default=-1.0, options={'SKIP_SAVE'},
                        description='Where the regions start in the song (-1: where you dropped them / the playhead)')
    track: StringProperty(name='Track', default='', options={'SKIP_SAVE'},
                          description="An audio track to add to (empty: new tracks)")
    snap: BoolProperty(name='On the beat', default=True, options={'SKIP_SAVE'})

    def _paths(self):
        if self.directory and len(self.files):
            return [os.path.join(self.directory, f.name) for f in self.files if f.name]
        if self.filepath:
            return [self.filepath]
        return []

    @staticmethod
    def drop_target(context, event):
        """(time or None, audio track key or '') under the mouse in a Tracks view."""
        from . import audioview as av, logicui
        area = context.area
        if event is None or area is None or area.type != 'NODE_EDITOR' or \
                getattr(area.spaces.active, 'tree_type', '') != av.TREE:
            return None, ''
        region = context.region if context.region is not None and context.region.type == 'WINDOW' else \
            next((r for r in area.regions if r.type == 'WINDOW'), None)
        if region is None:
            return None, ''
        mx, my = event.mouse_x - region.x, event.mouse_y - region.y
        if not (0 <= mx <= region.width and 0 <= my <= region.height):
            return None, ''
        ak = area.as_pointer()
        t = logicui._time_x(ak, mx) if mx >= (av.LAYOUT.get(ak) or (None, 0))[1] else None
        row = logicui.row_at(ak, my)
        return t, (row[3] if row and row[2] == 'aud' else '')

    def invoke(self, context, event):
        if self.time < 0:
            t, key = self.drop_target(context, event)
            if t is not None:
                self.time = max(0.0, t)
                if not self.properties.is_property_set('track'):
                    self.track = key
        if not self._paths():
            context.window_manager.fileselect_add(self)
            return {'RUNNING_MODAL'}
        return self.execute(context)

    def execute(self, context):
        sc = context.scene
        paths = [p for p in self._paths() if is_audio(p) and os.path.isfile(bpy.path.abspath(p))]
        if not paths:
            self.report({'WARNING'}, 'No audio files (%s)' % ', '.join(EXTS))
            return {'CANCELLED'}
        if not sc.get('mixxer_song') or not song_dir(sc):
            from . import ops
            return ops.start_import(context, paths, report=self.report)
        from . import transport
        t = self.time if self.time >= 0 else transport.now_seconds(sc)
        if self.snap:
            t = snap_beat(sc, t)
        key = self.track if self.track and track(sc, self.track) else ''
        made = []
        for i, p in enumerate(paths):
            try:
                dst = import_file(sc, p)
            except OSError as e:
                self.report({'WARNING'}, 'Could not copy %s: %s' % (os.path.basename(p), e))
                dst = os.path.abspath(bpy.path.abspath(p))
            k = key if (key and i == 0) else add_track(sc, os.path.splitext(os.path.basename(p))[0])['key']
            try:
                made.append(add_region(sc, k, dst, t))
            except Exception as e:
                self.report({'WARNING'}, 'Could not add %s: %s' % (os.path.basename(p), e))
                if not regions(sc, k):
                    drop_track(sc, k)
        if not made:
            return {'CANCELLED'}
        sc['mx_sel_region'] = made[-1].name
        try:
            sc.mixxer_studio.track = made[-1]['mx_track']
        except Exception:
            pass
        _changed(context)
        bar, beat, _, _ = transport.position(sc, t)
        self.report({'INFO'}, '%s at bar %d beat %d (copied to the song folder)' % (
            '%d sounds' % len(made) if len(made) > 1 else made[0].name, bar, beat))
        return {'FINISHED'}


class MIXXER_FH_tracks(bpy.types.FileHandler):
    bl_idname = 'MIXXER_FH_tracks'
    bl_label = 'Mixxer: add as audio tracks'
    bl_import_operator = 'mixxer.drop_sounds'
    bl_file_extensions = ';'.join(EXTS)

    @classmethod
    def poll_drop(cls, context):
        from . import audioview as av
        a = context.area
        return a is not None and a.type == 'NODE_EDITOR' and getattr(a.spaces.active, 'tree_type', '') == av.TREE


REGION_ACTIONS = [('DELETE', 'Delete', 'Remove the region'),
                  ('REPEAT', 'Repeat', 'A copy right after it'),
                  ('TO_PLAYHEAD', 'Move to Playhead', 'Start the region at the playhead'),
                  ('SPLIT', 'Split at Playhead', 'Cut the region in two at the playhead'),
                  ('NEW_TRACK', 'Move to a New Track', 'Its own track'),
                  ('REVEAL', 'Show in Finder', 'The file in the song folder')]


class MIXXER_OT_track_region(bpy.types.Operator):
    """Edit an audio region"""
    bl_idname = 'mixxer.track_region'
    bl_label = 'Audio Region'
    bl_options = {'REGISTER', 'UNDO'}
    action: EnumProperty(items=REGION_ACTIONS)
    name: StringProperty()

    @classmethod
    def description(cls, context, props):
        return next((d for k, _, d in REGION_ACTIONS if k == props.action), '')

    def execute(self, context):
        sc = context.scene
        s = strip_named(sc, self.name or sc.get('mx_sel_region', ''))
        if s is None or not s.get('mx_track'):
            return {'CANCELLED'}
        from . import transport
        a, b = region_time(sc, s)
        if self.action == 'DELETE':
            remove_region(sc, s)
            sc['mx_sel_region'] = ''
        elif self.action == 'REPEAT':
            r = copy_region(sc, s, b)
            if r is not None:
                sc['mx_sel_region'] = r.name
        elif self.action == 'TO_PLAYHEAD':
            move_region(sc, s, snap_beat(sc, transport.now_seconds(sc)))
        elif self.action == 'SPLIT':
            if split_region(sc, s, transport.now_seconds(sc)) is None:
                self.report({'WARNING'}, 'Put the playhead inside the region first')
                return {'CANCELLED'}
        elif self.action == 'NEW_TRACK':
            r = move_region_to(sc, s, NEW, a)
            if r is not None:
                sc['mx_sel_region'] = r.name
                sc.mixxer_studio.track = r['mx_track']
        elif self.action == 'REVEAL':
            bpy.ops.wm.path_open(filepath=os.path.dirname(strip_path(s)))
            return {'FINISHED'}
        _changed(context)
        return {'FINISHED'}


class MIXXER_OT_audio_track(bpy.types.Operator):
    """Edit an audio track"""
    bl_idname = 'mixxer.audio_track'
    bl_label = 'Audio Track'
    bl_options = {'REGISTER', 'UNDO'}
    action: EnumProperty(items=[('RENAME', 'Rename', 'Name the track'), ('REMOVE', 'Delete Track', 'Remove the '
                                'track and its regions (the files stay in the song folder)'),
                                ('UP', 'Move Up', ''), ('DOWN', 'Move Down', '')])
    key: StringProperty()
    name: StringProperty(name='Name')

    def invoke(self, context, event):
        if self.action == 'RENAME':
            self.name = title(context.scene, self.key)
            return context.window_manager.invoke_props_dialog(self, width=300)
        return self.execute(context)

    def execute(self, context):
        sc = context.scene
        if track(sc, self.key) is None:
            return {'CANCELLED'}
        if self.action == 'RENAME':
            rename_track(sc, self.key, self.name.strip() or title(sc, self.key))
        elif self.action == 'REMOVE':
            remove_track(sc, self.key)
            if sc.mixxer_studio.track == self.key:
                sc.mixxer_studio.track = ''
        else:
            move_track(sc, self.key, -1 if self.action == 'UP' else 1)
        _changed(context)
        return {'FINISHED'}


class MIXXER_OT_song_folder(bpy.types.Operator):
    """The song's folder (Track Stack): open / close it, mute or solo the whole song"""
    bl_idname = 'mixxer.song_folder'
    bl_label = 'Song Folder'
    bl_options = {'REGISTER', 'UNDO'}
    action: EnumProperty(items=[('TOGGLE', 'Open / Close', 'Show or hide the song\'s tracks'),
                                ('MUTE', 'Mute Song', 'Silence the song\'s tracks (your SFX and audio tracks play)'),
                                ('SOLO', 'Solo Song', 'Hear only the song\'s tracks'),
                                ('RESET', 'Folder Volume to 0 dB', '')])

    def execute(self, context):
        from . import studio
        sc = context.scene
        if self.action == 'TOGGLE':
            set_folder_open(sc, not folder_open(sc))
        elif self.action == 'MUTE':
            studio.toggle_song_mute(sc)
        elif self.action == 'SOLO':
            studio.toggle_song_solo(sc)
        else:
            set_folder_volume(sc, 1.0)
        _changed(context)
        return {'FINISHED'}


class MIXXER_MT_audio_region(bpy.types.Menu):
    bl_label = 'Region'
    bl_idname = 'MIXXER_MT_audio_region'

    def draw(self, context):
        from .logicui import SEEN, _menu_zone
        import time
        SEEN['audio_region'] = time.time()
        z = _menu_zone()
        name = (z.d.get('name') if z is not None else '') or context.scene.get('mx_sel_region', '')
        L = self.layout
        L.label(text=name or 'Region', icon='SOUND')
        for act, icon in (('SPLIT', 'MOD_EDGESPLIT'), ('REPEAT', 'DUPLICATE'), ('TO_PLAYHEAD', 'TRIA_RIGHT'),
                          ('NEW_TRACK', 'ADD'), ('REVEAL', 'FILE_FOLDER'), ('DELETE', 'X')):
            if act == 'DELETE':
                L.separator()
            op = L.operator('mixxer.track_region', text={k: n for k, n, _ in REGION_ACTIONS}[act], icon=icon)
            op.action, op.name = act, name


class MIXXER_MT_audio_track(bpy.types.Menu):
    bl_label = 'Audio Track'
    bl_idname = 'MIXXER_MT_audio_track'

    def draw(self, context):
        from .logicui import SEEN, _menu_zone, draw_track_menu
        import time
        SEEN['audio_track'] = time.time()
        z = _menu_zone()
        key = (z.d.get('key') or z.d.get('lane')) if z is not None else ''
        key = key or context.scene.mixxer_studio.track
        L = self.layout
        op = L.operator('mixxer.drop_sounds', text='Add Audio Files to This Track...', icon='FILE_SOUND')
        op.track = key
        for act, icon in (('RENAME', 'GREASEPENCIL'), ('UP', 'TRIA_UP'), ('DOWN', 'TRIA_DOWN')):
            op = L.operator('mixxer.audio_track', text={'RENAME': 'Rename...', 'UP': 'Move Up',
                                                       'DOWN': 'Move Down'}[act], icon=icon)
            op.action, op.key = act, key
        L.separator()
        draw_track_menu(L, context, key)
        L.separator()
        op = L.operator('mixxer.audio_track', text='Delete Track', icon='X')
        op.action, op.key = 'REMOVE', key


class MIXXER_MT_song_folder(bpy.types.Menu):
    bl_label = 'Song Folder'
    bl_idname = 'MIXXER_MT_song_folder'

    def draw(self, context):
        from . import studio
        from .logicui import SEEN
        import time
        SEEN['song_folder'] = time.time()
        sc = context.scene
        fm, fs = studio.song_flags(sc)
        L = self.layout
        L.label(text=song_title(sc), icon='FILE_FOLDER')
        L.operator('mixxer.song_folder', text='Close Folder' if folder_open(sc) else 'Open Folder',
                   icon='DISCLOSURE_TRI_DOWN' if folder_open(sc) else 'DISCLOSURE_TRI_RIGHT').action = 'TOGGLE'
        L.operator('mixxer.song_folder', text='Unmute Song' if fm else 'Mute Song', icon='MUTE_IPO_ON').action = 'MUTE'
        L.operator('mixxer.song_folder', text='Unsolo Song' if fs else 'Solo Song', icon='SOLO_ON').action = 'SOLO'
        L.operator('mixxer.song_folder', text='Folder Volume to 0 dB', icon='LOOP_BACK').action = 'RESET'
        L.separator()
        L.operator('mixxer.drop_sounds', text='New Audio Track...', icon='FILE_SOUND')
        L.operator('mixxer.reveal', text='Show Song Folder in Finder', icon='FILE_FOLDER').path = song_dir(sc)


class MIXXER_MT_tracks_empty(bpy.types.Menu):
    bl_label = 'Tracks'
    bl_idname = 'MIXXER_MT_tracks_empty'

    def draw(self, context):
        from .logicui import SEEN
        import time
        SEEN['tracks_empty'] = time.time()
        L = self.layout
        L.operator('mixxer.drop_sounds', text='New Audio Track...', icon='FILE_SOUND')
        L.menu('MIXXER_MT_sfx_add', text='Add SFX', icon='ADD')
        L.separator()
        L.operator('mixxer.song_folder', text='Open / Close Song Folder', icon='FILE_FOLDER').action = 'TOGGLE'
        L.operator('mixxer.reveal', text='Show Song Folder in Finder', icon='FILE_FOLDER').path = \
            song_dir(context.scene)


CLASSES = [MIXXER_OT_drop_sounds, MIXXER_FH_tracks, MIXXER_OT_track_region, MIXXER_OT_audio_track,
           MIXXER_OT_song_folder, MIXXER_MT_audio_region, MIXXER_MT_audio_track, MIXXER_MT_song_folder,
           MIXXER_MT_tracks_empty]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
