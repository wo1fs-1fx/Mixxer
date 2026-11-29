"""Transport and tempo tools, after Logic's control bar: tap tempo, metronome click, go-to, stop, and the LCD
display settings shared by the Track panel and the Studio's control bar. Bars follow the song's bar lines: a tempo
map's 5/4 and 7/8 bars count as bars everywhere (position, click accents, section snapping, go to bar).

  scene.mixxer_tx   MixxerTransport: click, click volume / accent, LCD mode, tempo decimals, what the LCD shows,
                    tap tempo state
  click track       a WAV of the beat grid (accent on the downbeat) added as the 'MX Click' sound strip
  cycle             Blender's preview range (scene.use_preview_range). The Studio no longer shows or sets it (its
                    ruler moves the playhead); set_cycle / mixxer.cycle stay for scripts, and a song saved with
                    the range on has it switched off once when it is opened (_retire_cycle)
"""
import hashlib
import json
import math
import os
import time
import wave

import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty

from . import bake
from .engine import tempomap

LCD_MODES = [('BEATS', 'Beats & Project', 'Bar and beat, tempo, time signature and key (Logic\'s default)'),
             ('BEATS_TIME', 'Beats & Time', 'Bar and beat with the time next to it'),
             ('TIME', 'Time', 'Minutes, seconds and frames, with the tempo'),
             ('CUSTOM', 'Custom', 'Everything: position, time, frames, tempo, signature, key, chord, section, '
                                  'loudness')]


# ------------------------------------------------------------------------------------ song timing helpers
def song(scene):
    return bake.song_cached(scene) or {}


def beats_info(scene):
    return song(scene).get('beats') or {}


def bpb(scene):
    try:
        return max(1, int(beats_info(scene).get('beats_per_bar', 4) or 4))
    except Exception:
        return 4


def start_frame(scene):
    ctrl = bpy.data.objects.get('AUDIO_CTRL')
    return int(ctrl.get('mx_start', scene.frame_start)) if ctrl else scene.frame_start


def fps(scene):
    return float(song(scene).get('fps', scene.render.fps) or scene.render.fps)


def _live(scene):
    try:
        from . import live
        return live.timing(scene)
    except Exception:
        return None


def now_seconds(scene):
    lt = _live(scene)
    if lt is not None:              # live mode: time since streaming started (the timeline loops)
        return lt[0]
    return (scene.frame_current + scene.frame_subframe - start_frame(scene)) / fps(scene)


def frame_at(scene, t):
    return start_frame(scene) + int(round(t * fps(scene)))


def _scene_grid(scene):
    """The project tempo kept with the file (bake: scene['mixxer_beats']), or None (a song analysed before)."""
    g = scene.get('mixxer_beats')
    if g is None:
        return None
    try:
        t = g.get('t')
        if t is None or len(t) < 2:
            return None
        key = ('scene', scene.name_full, float(g.get('stamp', 0.0)), len(t))
        if _BT.get('key') == key:
            return _BT
        bt = np.asarray(t.to_list() if hasattr(t, 'to_list') else list(t), dtype=np.float64)
        b0 = int(g.get('b0', 0))
        q = max(1, int(g.get('q', 4) or 4))
        dd = g.get('d')
        dl = dd.to_list() if hasattr(dd, 'to_list') else list(dd or [])
        downs = np.asarray(dl if dl else tempomap.regular_downbeats(len(bt), b0, q), dtype=np.int64)
        b = beats_info(scene)
        tmap = list(b.get('tempo_map') or [])
        mode = b.get('mode', '')
    except Exception:
        return None
    pos = tempomap.bar_positions(len(bt), downs, b0)
    _BT.clear()
    _BT.update(key=key, bt=bt, b0=b0, downs=downs, pos=pos, tmap=tmap, mode=mode)
    return _BT


def grid_cache(scene):
    """The song's grid, read once per change: beat times, bar 1's beat index, the bar lines (indices into the
    beats; songs analysed before tempo maps: every beats-per-bar beats through bar 1), each beat's bar position, the
    tempo map. From the file (the project tempo, scene['mixxer_beats']), else (songs analysed before it was kept
    there) from the song's analysis.json."""
    g = _scene_grid(scene)
    if g is not None:
        return g
    d = scene.get('mixxer_dir', '')
    p = os.path.join(d, 'analysis.json') if d else ''
    key = (p, os.path.getmtime(p) if p and os.path.exists(p) else 0)
    if _BT.get('key') == key:
        return _BT
    bt, b0, downs, tmap, mode = np.zeros(0), 0, np.zeros(0, dtype=np.int64), [], ''
    try:
        b = json.load(open(p)).get('beats') or {}
        bt = np.asarray(b.get('beat_times') or [], dtype=np.float64)
        b0 = int(b.get('beat0_index', 0))
        q = max(1, int(b.get('beats_per_bar', 4) or 4))
        downs = np.asarray(b.get('downbeats') if b.get('downbeats') else tempomap.regular_downbeats(len(bt), b0, q),
                           dtype=np.int64)
        tmap = list(b.get('tempo_map') or [])
        mode = b.get('mode', '')
    except Exception:
        pass
    pos = tempomap.bar_positions(len(bt), downs, b0) if len(bt) else np.zeros(0)
    _BT.clear()
    _BT.update(key=key, bt=bt, b0=b0, downs=downs, pos=pos, tmap=tmap, mode=mode)
    return _BT


def beat_times(scene):
    """The analysis' beat times (seconds) + the index of bar 1's downbeat (from analysis.json, not the scene copy)."""
    g = grid_cache(scene)
    return g['bt'], g['b0']


def downbeats(scene):
    """Indices (into beat_times) of the bar lines: a tempo map's, else every beats-per-bar beats through bar 1."""
    return grid_cache(scene)['downs']


_BT = {}


def beat_position(scene, t=None):
    """Continuous beat count at time t (0 = bar 1's downbeat). Steady grid: exact; tracked: interpolated."""
    lt = _live(scene)
    if lt is not None:              # live mode: the live beat count (and its tempo around now)
        c, beat, bpm = lt
        return beat if t is None else beat + (t - c) * bpm / 60.0
    t = now_seconds(scene) if t is None else t
    b = beats_info(scene)
    bt, b0 = beat_times(scene)
    if len(bt) >= 2:
        idx = np.arange(len(bt), dtype=np.float64) - b0
        if t < bt[0]:
            return float(idx[0] + (t - bt[0]) / (bt[1] - bt[0]))
        if t > bt[-1]:
            return float(idx[-1] + (t - bt[-1]) / (bt[-1] - bt[-2]))
        return float(np.interp(t, bt, idx))
    bpm = float(b.get('bpm', 120.0) or 120.0)
    return (t - float(b.get('beat0_time', 0.0))) * bpm / 60.0


def time_at_beat(scene, beat):
    bt, b0 = beat_times(scene)
    if len(bt) >= 2:
        idx = np.arange(len(bt), dtype=np.float64) - b0
        if beat < idx[0]:
            return float(bt[0] + (beat - idx[0]) * (bt[1] - bt[0]))
        if beat > idx[-1]:
            return float(bt[-1] + (beat - idx[-1]) * (bt[-1] - bt[-2]))
        return float(np.interp(beat, idx, bt))
    b = beats_info(scene)
    bpm = float(b.get('bpm', 120.0) or 120.0)
    return float(b.get('beat0_time', 0.0)) + beat * 60.0 / bpm


def bar_position(scene, t=None):
    """Continuous bar count at time t: 0 at bar 1's downbeat, +1 per bar, linear in beats within a bar (5/4 and 7/8
    bars of a tempo map included)."""
    lt = _live(scene)
    if lt is not None:              # live mode: four beats to the bar
        return beat_position(scene, t) / 4.0
    t = now_seconds(scene) if t is None else t
    g = grid_cache(scene)
    if len(g['bt']) >= 2:
        return float(tempomap.at_times(float(t), g['bt'], g['pos']))
    return beat_position(scene, t) / float(bpb(scene))


def time_at_bar(scene, bar):
    """Seconds of a bar position (0 = bar 1's downbeat; whole numbers are bar lines)."""
    g = grid_cache(scene)
    if len(g['bt']) >= 2 and _live(scene) is None:
        return float(tempomap.times_at(float(bar), g['bt'], g['pos']))
    return time_at_beat(scene, float(bar) * bpb(scene))


def bar_beats(scene, bar_index):
    """Beats in a bar (bar_index 0 = bar 1); before the first / after the last bar line: that bar's length."""
    d = downbeats(scene)
    if len(d) < 2 or _live(scene) is not None:
        return bpb(scene)
    j0 = int(np.searchsorted(d, grid_cache(scene)['b0']))
    k = int(bar_index) + j0
    k = min(max(k, 0), len(d) - 2)
    return int(d[k + 1] - d[k])


def segment_at(scene, t=None):
    """The tempo map segment playing at time t (a dict: start, bar, bpm, num, den ...), or None."""
    tm = grid_cache(scene)['tmap']
    if not tm:
        return None
    t = now_seconds(scene) if t is None else t
    seg = tm[0]
    for e in tm:
        if float(e.get('start', 0.0)) <= t + 1e-6:
            seg = e
        else:
            break
    return seg


def _half_frame(scene, t, f=bar_position):
    """Half a frame at time t in the units of f (bars or beats): the playhead sits on whole frames, so a bar line or
    a beat within half a frame of it counts as reached."""
    return abs(f(scene, t + 0.5 / fps(scene)) - f(scene, t))


def bar_floor(scene, t):
    """The bar (0 = bar 1) the playhead at time t is in, a bar line within half a frame ahead counting as reached."""
    br = bar_position(scene, t)
    return int(math.floor(br + _half_frame(scene, t) + 1e-9))


def position(scene, t=None):
    """Logic-style position: (bar, beat, division, tick) with 4 divisions per beat and 240 ticks per division. Bars
    follow the tempo map's time signatures. The playhead (t None) reads a beat it is within half a frame of as that
    beat exactly (the frame nearest a downbeat reads bar n, beat 1)."""
    if t is None and _live(scene) is None:
        t = now_seconds(scene)
        bv0 = beat_position(scene, t)
        k = round(bv0)
        if abs(bv0 - k) <= _half_frame(scene, t, beat_position):
            t = time_at_beat(scene, k)
    bv = beat_position(scene, t)
    br = bar_position(scene, t)
    bi = int(math.floor(br + 1e-9))
    bar = bi + 1
    n = bar_beats(scene, bi)
    beat = min(n, int(math.floor((br - bi) * n + 1e-6)) + 1)
    frac = bv - math.floor(bv)
    div = int(frac * 4) + 1
    tick = int((frac * 4 - (div - 1)) * 240) + 1
    return bar, beat, div, tick


def fmt_bpm(scene, bpm=None, t=None):
    """The tempo as text: the song's, or with a tempo map the segment's at time t (the playhead)."""
    tx = getattr(scene, 'mixxer_tx', None)
    dec = int(tx.bpm_decimals) if tx is not None else 2
    if bpm is None:
        seg = segment_at(scene, t) if beats_info(scene).get('mode') == 'MAP' else None
        bpm = float(seg['bpm']) if seg else float(beats_info(scene).get('bpm', 0.0) or 0.0)
    return ('%.*f' % (dec, bpm)) if dec else '%d' % int(round(bpm))


def signature(scene, t=None):
    """'4/4', '7/8' ...: the tempo map's at time t (the playhead), else the song's."""
    seg = segment_at(scene, t)
    if seg is not None and _live(scene) is None and beats_info(scene).get('mode') == 'MAP':
        return '%d/%d' % (int(seg.get('num', 4)), int(seg.get('den', 4)))
    q = bpb(scene)
    return '%d/%d' % (q, 8 if q in (6, 7, 9, 12) else 4)


def fmt_time(t, frames=False, fps_=24.0):
    t = max(0.0, t)
    m, s = int(t // 60), t % 60
    if frames:
        return '%d:%02d:%02d' % (m, int(s), int((s - int(s)) * fps_))
    return '%d:%05.2f' % (m, s)


# ------------------------------------------------------------------------------------ metronome click
def _blip(sr, freq, amp, dur=0.04):
    t = np.arange(int(sr * dur)) / float(sr)
    return (np.sin(2 * math.pi * freq * t) * np.exp(-t * 85.0) * amp).astype(np.float32)


def write_click(path, bts, b0, q, duration, accent=True, sr=48000, downs=None):
    """A click on every beat, the high one on the bar lines (downs: a tempo map's; else every q beats)."""
    n = int((duration + 1.0) * sr)
    buf = np.zeros(n, np.float32)
    hi, lo = _blip(sr, 1760.0, 0.62), _blip(sr, 1320.0, 0.42)
    dset = set(int(x) for x in downs) if downs is not None else None
    for i, t in enumerate(bts):
        bar_line = (i in dset) if dset is not None else ((i - b0) % q == 0)
        s = hi if (accent and bar_line) else lo
        a = int(round(t * sr))
        if a < 0 or a >= n:
            continue
        b = min(n, a + len(s))
        buf[a:b] += s[:b - a]
    pcm = (np.clip(buf, -1.0, 1.0) * 32767.0).astype('<i2')
    st = np.repeat(pcm[:, None], 2, axis=1)
    tmp = path + '.part'
    with wave.open(tmp, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(st.tobytes())
    os.replace(tmp, path)


def click_strips(scene):
    seq = scene.sequence_editor
    return [s for s in seq.strips if s.get('mixxer_click')] if seq else []


def ensure_click(scene):
    """Make the 'MX Click' strip match the beat grid and the click settings (called on toggle and after a bake)."""
    tx = scene.mixxer_tx
    old = click_strips(scene)
    if not tx.click:
        for s in old:
            s.mute = True
        return None
    d = scene.get('mixxer_dir', '')
    bts, b0 = beat_times(scene)
    if not d or len(bts) < 2:
        return None
    q = bpb(scene)
    downs = downbeats(scene)
    dur = float(song(scene).get('duration', bts[-1] + 1.0))
    h = hashlib.md5(('%r|%d|%d|%d|%.3f|%r' % (np.round(bts, 4).tolist(), b0, q, int(tx.click_accent), dur,
                                               np.asarray(downs).tolist())).encode()).hexdigest()[:10]
    path = os.path.join(d, 'click_%s.wav' % h)
    if not os.path.exists(path):
        write_click(path, bts, b0, q, dur, accent=tx.click_accent, downs=downs)
    keep = None
    for s in old:
        fp = bpy.path.abspath(s.sound.filepath) if getattr(s, 'sound', None) else ''
        if keep is None and os.path.normpath(fp) == os.path.normpath(path):
            keep = s
        else:
            scene.sequence_editor.strips.remove(s)
    if keep is None:
        seq = scene.sequence_editor or scene.sequence_editor_create()
        ch = max([s.channel for s in seq.strips] or [0]) + 1
        keep = seq.strips.new_sound('MX Click', path, ch, start_frame(scene))
        keep['mixxer_click'] = 1
    keep.mute = False
    keep.volume = tx.click_volume
    return keep


def _click_update(self, context):
    try:
        ensure_click(context.scene)
    except Exception as e:
        print('Mixxer click:', e)


def _click_volume(self, context):
    for s in click_strips(context.scene):
        s.volume = self.click_volume


def _tag_scopes(self, context):
    try:
        from . import audioview
        audioview.tag_scopes()
    except Exception:
        pass


class MixxerTransport(bpy.types.PropertyGroup):
    click: BoolProperty(name='Click', default=False, update=_click_update,
                        description='Metronome: a click on every beat (accented on bar 1 of each bar) while playing')
    click_volume: FloatProperty(name='Click volume', default=0.6, min=0.0, max=2.0, update=_click_volume)
    click_accent: BoolProperty(name='Accent downbeats', default=True, update=_click_update)
    lcd_mode: EnumProperty(name='Display', items=LCD_MODES, default='BEATS', update=_tag_scopes,
                           description='What the LCD shows')
    bpm_decimals: IntProperty(name='Tempo decimals', default=2, min=0, max=3, update=_tag_scopes)
    show_division: BoolProperty(name='Division & ticks', default=False, update=_tag_scopes,
                                description='Show the 16th (division) and tick after bar and beat')
    show_frames: BoolProperty(name='Frames', default=False, update=_tag_scopes,
                              description='Show the time with frames instead of hundredths')
    show_camelot: BoolProperty(name='Camelot', default=True, update=_tag_scopes,
                               description='Show the key\'s Camelot code (3A ...) for DJ-style mixing')
    tap_bpm: FloatProperty(name='Tapped tempo', default=0.0)
    tap_n: IntProperty(default=0)
    auto_write: BoolProperty(name='Automation Write', default=False, update=_tag_scopes,
                             description='Like Logic\'s automation Latch: moving a send, React or a volume fader in '
                                         'the Studio records keyframes at the playhead (while playing, as you move '
                                         'it). Off: recorded automation plays back (Read)')
    quick_help: BoolProperty(name='Quick Help', default=True, update=_tag_scopes,
                             description='Describe the control under the mouse in the Studio views')
    cycle_retired: BoolProperty(default=False, options={'HIDDEN'},
                                description='The old cycle range was switched off once when this song was opened')
    cycle_snap: BoolProperty(name='Snap to bars', default=True,
                             description='The cycle (loop) range starts and ends on bar lines, so it loops in time '
                                         'with the music, however it is set (here, the ruler or Blender\'s own '
                                         'preview range)')


# ------------------------------------------------------------------------------------ operators
_TAPS = []


class MIXXER_OT_tap_tempo(bpy.types.Operator):
    """Tap along with the beat (four taps or more); then Use sets the song to the tapped tempo"""
    bl_idname = 'mixxer.tap_tempo'
    bl_label = 'Tap Tempo'

    def execute(self, context):
        t = time.perf_counter()
        if _TAPS and t - _TAPS[-1] > 2.0:
            _TAPS.clear()
        _TAPS.append(t)
        del _TAPS[:-12]
        tx = context.scene.mixxer_tx
        tx.tap_n = len(_TAPS)
        if len(_TAPS) >= 2:
            d = np.diff(_TAPS)
            tx.tap_bpm = 60.0 / float(np.median(d))
        return {'FINISHED'}


class MIXXER_OT_tap_use(bpy.types.Operator):
    """Set the song to the tapped tempo (a steady grid at that BPM, rounded to 0.1)"""
    bl_idname = 'mixxer.tap_use'
    bl_label = 'Use Tapped Tempo'

    @classmethod
    def poll(cls, context):
        return context.scene.mixxer_tx.tap_bpm > 20.0

    def execute(self, context):
        tx = context.scene.mixxer_tx
        bpm = round(tx.tap_bpm, 1)
        tx.tap_bpm, tx.tap_n = 0.0, 0
        _TAPS.clear()
        return bpy.ops.mixxer.reanalyze('EXEC_DEFAULT', action='SET_BPM', bpm=bpm)


def section_at(scene, t):
    for s in song(scene).get('sections', []):
        if s['start'] <= t < s['end']:
            return s
    return None


def _grid(scene):
    b = beats_info(scene)
    return bool(song(scene)) and (float(b.get('bpm', 0) or 0) > 0 or len(beat_times(scene)[0]) >= 2)


def snap_to_bars(scene, t0, t1):
    """(t0, t1) moved to the nearest bar lines of the beat grid (the tempo map's), at least a bar apart."""
    b0 = round(bar_position(scene, t0))
    b1 = round(bar_position(scene, t1))
    if b1 <= b0:
        b1 = b0 + 1
    return time_at_bar(scene, b0), time_at_bar(scene, b1)


def snap_bar(scene, t):
    """The bar line nearest time t (section edges snap to it)."""
    return max(0.0, time_at_bar(scene, round(bar_position(scene, t))))


_SNAPPING = [False]


def _set_range(scene, f0, f1):
    _SNAPPING[0] = True             # our own change: the snapping watcher leaves it alone
    try:
        # with the preview range off, Blender resets the other end whenever one end is set: switch it on first,
        # then widen before narrowing (start <= end is kept on every assignment)
        scene.use_preview_range = True
        scene.frame_preview_end = max(f1, scene.frame_preview_end)
        scene.frame_preview_start = f0
        scene.frame_preview_end = f1
    finally:
        _SNAPPING[0] = False


def set_cycle(scene, t0, t1, snap=None):
    """The cycle range from t0 to t1 (seconds): on bar lines unless snap is False (or the song has no grid). The
    last frame of the loop is the one before the end's bar line, so the loop is the bars' length."""
    tx = getattr(scene, 'mixxer_tx', None)
    if snap is None:
        snap = tx.cycle_snap if tx is not None else True
    if snap and _grid(scene):
        t0, t1 = snap_to_bars(scene, t0, t1)
    f0, f1 = frame_at(scene, t0), frame_at(scene, t1) - 1
    if f1 <= f0:
        f1 = f0 + 1
    _set_range(scene, f0, f1)


def cycle_bars(scene):
    """(first bar, bar after the end, bars, on the grid) of the cycle range, in Logic's numbering (the tempo map's
    bars)."""
    fp = fps(scene)
    sf = start_frame(scene)
    ta, tb = (scene.frame_preview_start - sf) / fp, (scene.frame_preview_end + 1 - sf) / fp
    ba, bb = bar_position(scene, ta), bar_position(scene, tb)
    ra, rb = round(ba), round(bb)

    def tol(t):                     # about half a frame, in bars (at the tempo there)
        return 0.6 / fp * abs(bar_position(scene, t + 0.5) - bar_position(scene, t - 0.5))
    on = abs(ba - ra) <= tol(ta) and abs(bb - rb) <= tol(tb)
    return int(ra) + 1, int(rb) + 1, int(rb - ra), on


def snap_cycle_now(scene):
    """Snap the preview range to bar lines (after Blender's own tools changed it)."""
    if _SNAPPING[0] or not scene.use_preview_range or not _grid(scene):
        return False
    tx = getattr(scene, 'mixxer_tx', None)
    if tx is not None and not tx.cycle_snap:
        return False
    if scene.frame_preview_start <= scene.frame_start and scene.frame_preview_end >= scene.frame_end:
        return False                # the whole song stays the whole song
    fp, sf = fps(scene), start_frame(scene)
    a, b = snap_to_bars(scene, (scene.frame_preview_start - sf) / fp, (scene.frame_preview_end + 1 - sf) / fp)
    f0, f1 = frame_at(scene, a), frame_at(scene, b) - 1
    if f1 <= f0:
        f1 = f0 + 1
    if (f0, f1) == (scene.frame_preview_start, scene.frame_preview_end):
        return False
    _set_range(scene, f0, f1)
    return True


_MSG_OWNER = object()


def _on_preview_change(*args):
    try:
        snap_cycle_now(bpy.context.scene)
    except Exception as e:
        print('Mixxer cycle snap:', e)


def subscribe():
    bpy.msgbus.clear_by_owner(_MSG_OWNER)
    for prop in ('frame_preview_start', 'frame_preview_end', 'use_preview_range'):
        bpy.msgbus.subscribe_rna(key=(bpy.types.Scene, prop), owner=_MSG_OWNER, args=(),
                                 notify=_on_preview_change)


@bpy.app.handlers.persistent
def _on_load_msgbus(*args):
    subscribe()
    _retire_cycle()


def _retire_cycle():
    """The Studio has no cycle (loop) range any more: a song saved with it on plays straight through again. Once per
    song scene (flagged), so a preview range switched on later in Blender's own timeline is left alone; scenes with
    the range off are not touched at all."""
    try:
        for sc in bpy.data.scenes:
            if not sc.get('mixxer_song') or not sc.use_preview_range:
                continue
            tx = getattr(sc, 'mixxer_tx', None)
            if tx is None or tx.cycle_retired:
                continue
            _SNAPPING[0] = True
            try:
                sc.use_preview_range = False
                tx.cycle_retired = True
            finally:
                _SNAPPING[0] = False
    except Exception as e:
        print('Mixxer cycle:', e)


def bar_start(scene, t):
    return time_at_bar(scene, bar_floor(scene, t))


class MIXXER_OT_cycle(bpy.types.Operator):
    """Cycle: loop playback over a range (Logic's cycle): the current section, some bars from here, or the song"""
    bl_idname = 'mixxer.cycle'
    bl_label = 'Cycle'

    what: EnumProperty(items=[('TOGGLE', 'On / Off', 'Loop the cycle range'),
                              ('SECTION', 'This section', 'Loop the section under the playhead'),
                              ('BARS', 'Bars from here', 'Loop some bars from the bar under the playhead'),
                              ('SONG', 'Whole song', 'Loop the whole song')], default='TOGGLE')
    bars: IntProperty(name='Bars', default=4, min=1, max=256)

    @classmethod
    def description(cls, context, props):
        return {'TOGGLE': 'Cycle on / off: loop playback over the cycle range',
                'SECTION': 'Loop the section under the playhead',
                'BARS': 'Loop %d bars from the bar under the playhead' % props.bars,
                'SONG': 'Loop the whole song'}.get(props.what, cls.__doc__)

    def execute(self, context):
        sc = context.scene
        info = song(sc)
        t = now_seconds(sc)
        if self.what == 'TOGGLE':
            if not sc.use_preview_range and sc.frame_preview_start == sc.frame_start and \
                    sc.frame_preview_end == sc.frame_end and info:
                s = section_at(sc, t)
                if s:
                    set_cycle(sc, s['start'], s['end'])
                    return {'FINISHED'}
            sc.use_preview_range = not sc.use_preview_range
        elif self.what == 'SECTION':
            s = section_at(sc, t)
            if s is None:
                return {'CANCELLED'}
            set_cycle(sc, s['start'], s['end'])
        elif self.what == 'BARS':
            b0 = bar_floor(sc, t)
            set_cycle(sc, time_at_bar(sc, b0), time_at_bar(sc, b0 + self.bars))
        else:
            _set_range(sc, sc.frame_start, sc.frame_end)
        if sc.use_preview_range and not (sc.frame_preview_start <= sc.frame_current <= sc.frame_preview_end):
            sc.frame_set(sc.frame_preview_start)
        return {'FINISHED'}


class MIXXER_OT_goto(bpy.types.Operator):
    """Move the playhead"""
    bl_idname = 'mixxer.goto'
    bl_label = 'Go To'

    where: EnumProperty(items=[('START', 'Start', 'Go to the beginning (or the cycle start)'),
                               ('PREV_BAR', 'Previous bar', ''), ('NEXT_BAR', 'Next bar', ''),
                               ('PREV_SECTION', 'Previous section', ''), ('NEXT_SECTION', 'Next section', ''),
                               ('BAR', 'Bar', 'Go to a bar number')], default='START')
    bar: IntProperty(name='Bar', default=1, min=-64, max=100000)

    @classmethod
    def description(cls, context, props):
        return {'START': 'Go to the beginning (the cycle start when cycling)', 'PREV_BAR': 'Back one bar',
                'NEXT_BAR': 'Forward one bar', 'PREV_SECTION': 'Previous section', 'NEXT_SECTION': 'Next section',
                'BAR': 'Go to a bar'}.get(props.where, '')

    def invoke(self, context, event):
        if self.where == 'BAR':
            self.bar = position(context.scene)[0]
            return context.window_manager.invoke_props_dialog(self, width=220)
        return self.execute(context)

    def execute(self, context):
        sc = context.scene
        t = now_seconds(sc)
        if self.where == 'START':
            f = sc.frame_preview_start if sc.use_preview_range else start_frame(sc)
            sc.frame_set(f)
            return {'FINISHED'}
        if self.where in ('PREV_BAR', 'NEXT_BAR'):
            bv = bar_position(sc, t)
            cur = bar_floor(sc, t)
            if self.where == 'NEXT_BAR':
                nb = cur + 1
            else:                   # within a quarter of a beat of the bar line: the bar before
                nb = cur - 1 if (bv - cur) * bar_beats(sc, cur) < 0.25 else cur
            t = time_at_bar(sc, nb)
        elif self.where in ('PREV_SECTION', 'NEXT_SECTION'):
            secs = song(sc).get('sections', [])
            starts = [s['start'] for s in secs]
            if self.where == 'NEXT_SECTION':
                nxt = [x for x in starts if x > t + 0.05]
                t = nxt[0] if nxt else t
            else:
                prv = [x for x in starts if x < t - 0.5]
                t = prv[-1] if prv else 0.0
        else:
            t = time_at_bar(sc, self.bar - 1)
        sc.frame_set(max(sc.frame_start, frame_at(sc, max(0.0, t))))
        return {'FINISHED'}


class MIXXER_OT_stop(bpy.types.Operator):
    """Stop (press again to go back to the start, like Logic)"""
    bl_idname = 'mixxer.stop'
    bl_label = 'Stop'

    def execute(self, context):
        scr = context.screen
        if scr is not None and scr.is_animation_playing:
            bpy.ops.screen.animation_cancel(restore_frame=False)
        else:
            bpy.ops.mixxer.goto(where='START')
        return {'FINISHED'}


def draw_display(layout, context):
    tx = context.scene.mixxer_tx
    col = layout.column(align=True)
    col.prop(tx, 'lcd_mode', text='')
    col = layout.column(align=True)
    col.use_property_split = True
    col.use_property_decorate = False
    col.prop(tx, 'bpm_decimals')
    col.prop(tx, 'show_division')
    col.prop(tx, 'show_frames')
    col.prop(tx, 'show_camelot')


CLASSES = [MixxerTransport, MIXXER_OT_tap_tempo, MIXXER_OT_tap_use, MIXXER_OT_cycle, MIXXER_OT_goto, MIXXER_OT_stop]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.Scene.mixxer_tx = bpy.props.PointerProperty(type=MixxerTransport)
    try:
        subscribe()
        if _on_load_msgbus not in bpy.app.handlers.load_post:
            bpy.app.handlers.load_post.append(_on_load_msgbus)
    except Exception as e:
        print('Mixxer cycle snap:', e)


def unregister():
    try:
        bpy.msgbus.clear_by_owner(_MSG_OWNER)
        if _on_load_msgbus in bpy.app.handlers.load_post:
            bpy.app.handlers.load_post.remove(_on_load_msgbus)
    except Exception:
        pass
    del bpy.types.Scene.mixxer_tx
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
