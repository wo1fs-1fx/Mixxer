"""Logic-style Studio views for the Audio Scope editor, drawn with the gpu module and clickable / draggable.

  Control bar  transport (go to start, back / forward a bar, stop, play, click) and the LCD: bar.beat,
               time, tempo (drag or double-click to change), time signature, key, chord, section
  Tracks       the arrange window: track headers (number, name, mute, solo, volume, meter), the global tracks
               (arrangement = sections you can drag and rename, chords, tempo), the ruler
               (drag in the ruler's top half), regions with the stems' waveforms and the detected hits
  Mixer        channel strips: setting, EQ thumbnail (the stem's spectrum), Visual FX slots (the visualizers this
               stem drives: click selects, right-click hides), Sends (the StemSync channels from this stem: drag
               the knob for how hard each one drives the visuals, click the name to tune its detection), React
               (all of the stem's sends at once), volume (dB), fader and meter, mute / solo; a Visuals aux strip
               for the song channels (beat, bar, drop, energy ...) and the Stereo Out

Every control registers a zone while it is drawn; audioview's click / drag / double-click / right-click
operators look the zone up and call the handlers here. Values live where Mixxer keeps them (sound strips,
AUDIO_CTRL gains, layer objects, the song's sections), so the Properties editor and the views agree.
"""
import math
import time

import bpy
import numpy as np

from . import audioview as av
from . import bake, transport

TH = {
    'bg': (0.165, 0.165, 0.172, 1.0), 'lane': (0.188, 0.188, 0.196, 1.0), 'lane_alt': (0.172, 0.172, 0.18, 1.0),
    'head': (0.232, 0.232, 0.24, 1.0), 'head_sel': (0.31, 0.31, 0.325, 1.0), 'strip': (0.205, 0.205, 0.212, 1.0),
    'strip_sel': (0.255, 0.255, 0.265, 1.0), 'slot': (0.29, 0.29, 0.30, 1.0), 'slot_on': (0.27, 0.58, 0.30, 1.0),
    'send': (0.20, 0.40, 0.70, 1.0), 'mute': (0.27, 0.55, 0.97, 1.0), 'solo': (0.97, 0.78, 0.16, 1.0),
    'btn': (0.31, 0.31, 0.32, 1.0), 'btn_hi': (0.40, 0.40, 0.42, 1.0), 'text': (0.88, 0.88, 0.89, 1.0),
    'dim': (0.58, 0.58, 0.60, 1.0), 'dark': (0.10, 0.10, 0.105, 1.0), 'lcd_bg': (0.10, 0.10, 0.105, 1.0),
    'lcd': (0.92, 0.92, 0.92, 1.0), 'cycle': (0.96, 0.78, 0.16, 1.0), 'ruler': (0.215, 0.215, 0.222, 1.0),
    'play': (0.33, 0.80, 0.40, 1.0), 'line': (0.0, 0.0, 0.0, 0.55), 'knob': (0.34, 0.34, 0.35, 1.0),
}
STEM_ORDER = ['mix', 'drums', 'bass', 'vocals', 'guitar', 'keys', 'piano', 'synth', 'other', 'fx']
SONG_CHANNELS = ['beat_pulse', 'bar_pulse', 'drop', 'build', 'energy', 'bright', 'width', 'intensity', 'feel']
FADER_MARKS = [(6.0, 1.0), (0.0, 0.80), (-6.0, 0.655), (-12.0, 0.525), (-18.0, 0.41), (-24.0, 0.315),
               (-30.0, 0.235), (-40.0, 0.14), (-50.0, 0.075), (-60.0, 0.03)]


def _c(k, a=None):
    c = TH[k]
    return c if a is None else c[:3] + (a,)


def shade(c, f, a=1.0):
    return (min(1.0, c[0] * f), min(1.0, c[1] * f), min(1.0, c[2] * f), a)


# ------------------------------------------------------------------------------------ zones
class Zone:
    __slots__ = ('x0', 'y0', 'x1', 'y1', 'kind', 'd')

    def __init__(self, x0, y0, x1, y1, kind, d):
        self.x0, self.y0, self.x1, self.y1, self.kind, self.d = x0, y0, x1, y1, kind, d

    def key(self):
        return (self.kind, int(self.x0), int(self.y0))


ZONES = {}
HOVER = {}
HOVER_Z = {}    # area -> the zone under the mouse (slots show their power / menu buttons on hover)
HOVER_XY = {}   # area -> where the mouse is (region pixels)
SEEN = {}       # menu / popup name -> when it last drew (tests read it)
DRAG = {}       # area -> live drag state (for drawing previews)


def begin(area_key):
    ZONES[area_key] = []


def add(area_key, ax0, ay0, ax1, ay1, kind, **d):
    """Register a clickable zone (region pixels); d is the zone's data (its keys may be anything, x0 / y0 too)."""
    z = Zone(min(ax0, ax1), min(ay0, ay1), max(ax0, ax1), max(ay0, ay1), kind, d)
    ZONES.setdefault(area_key, []).append(z)
    return z


def hit(area_key, x, y):
    for z in reversed(ZONES.get(area_key, [])):
        if z.x0 <= x <= z.x1 and z.y0 <= y <= z.y1:
            return z
    return None


def hot(area_key, x0, y0, kind):
    return HOVER.get(area_key) == (kind, int(min(x0, x0)), int(y0))


# ------------------------------------------------------------------------------------ data helpers
FOLDER = 'folder'                       # the song's folder track (Logic's Track Stack) in Tracks and the Mixer
FOLDER_COLOR = (0.60, 0.63, 0.72)


def stem_title(ln):
    from . import tracks
    if tracks.is_track_lane(ln):
        try:
            return tracks.title(bpy.context.scene, ln)
        except Exception:
            return ln.title()
    if ln == FOLDER:
        try:
            return tracks.song_title(bpy.context.scene)
        except Exception:
            return 'Song'
    return {'mix': 'Mix', 'drums': 'Drums', 'bass': 'Bass', 'vocals': 'Vocals', 'other': 'Other',
            'guitar': 'Guitar', 'keys': 'Keys', 'piano': 'Piano', 'synth': 'Synth', 'fx': 'FX', 'sfx': 'SFX',
            'master': 'Stereo Out', 'song': 'Visuals', 'kick': 'Kick', 'snare': 'Snare', 'toms': 'Toms',
            'hats': 'Hi-hat', 'cymbals': 'Cymbals', 'drumrest': 'Drums (rest)'}.get(ln, ln.title())


def lane_color(scene, ln):
    from . import tracks
    if tracks.is_track_lane(ln):
        return tracks.color(scene, ln)
    if ln == FOLDER:
        return FOLDER_COLOR
    return av.LANE_COLORS.get(ln, (0.6, 0.6, 0.6))


def source_name(ln):
    """A visualizer's Source for a track (its menu item)."""
    from . import tracks
    if tracks.is_track_lane(ln):
        return 'Audio %s' % ln[3:]
    return 'SFX' if ln == 'sfx' else stem_title(ln)


def lane_of_viz_source(src):
    s = (src or 'Mix').lower()
    if s.startswith('mix'):
        return 'mix'
    if s.startswith('audio '):
        return 'aud' + s[6:].strip()
    return {'hi-hat': 'hats'}.get(s, s)


def lane_of_source(src):
    try:
        from .engine.roles import channel_base
        return channel_base(src)
    except Exception:
        return (src or '').lower()


def channels_of(scene, ln):
    from . import tracks
    if ln == 'sfx' or tracks.is_track_lane(ln):
        ac = ctrl()
        return [c for c in (ln + '_hit', ln) if ac is not None and c in ac.keys()]
    if ln == FOLDER:
        return []
    meta = (bake.song_cached(scene) or {}).get('channels', {})
    hits, rest = [], []
    for nm, m in meta.items():
        if m.get('kind') not in ('HITS', 'LEVEL', 'GATE', 'NOTES'):      # NOTES: bass_note, bass_pitch
            continue
        if lane_of_source(m.get('source', '')) != ln:
            continue
        (hits if m.get('kind') == 'HITS' else rest).append(nm)
    order = ['kick', 'snare', 'hats', 'toms', 'cymbals', 'bass_hit']
    hits.sort(key=lambda n: (order.index(n) if n in order else 9, n))
    return hits + sorted(rest)


def layers_of(ln):
    from .viz import layers, groups_extra
    from . import studio
    out = []
    pieces = None
    for i, o in enumerate(layers.layer_objects()):
        m = layers.viz_mod(o)
        if o.get('mx_style') == 'PYRO':         # pyro belongs to the track whose hits fire it
            if pieces is None:
                pieces = bool(studio.drum_group(studio.strips(bpy.context.scene))[1])
            try:
                lane = groups_extra.trigger_lane(str(layers.get_input(m, 'Trigger')), pieces)
            except Exception:
                lane = 'mix'
            if lane == ln:
                out.append((i, o))
            continue
        try:
            src = str(layers.get_input(m, 'Source'))
        except Exception:
            src = 'Mix'
        if lane_of_viz_source(src) == ln:
            out.append((i, o))
    return out


def ctrl():
    return bpy.data.objects.get('AUDIO_CTRL')


def gain(ch):
    ac = ctrl()
    return float(ac.get(ch + '_gain', 1.0)) if ac else 1.0


def set_gain(ch, v):
    ac = ctrl()
    if ac is None:
        return
    ac[ch + '_gain'] = max(0.0, min(4.0, v))
    ac.update_tag()


def chan_value(D, ch, now):
    v = D.chans.get(ch)
    if v is None or not len(v):
        return 0.0
    f = min(max(int(round(now * D.fps)), 0), len(v) - 1)
    return float(v[f])


def react(ln):
    ac = ctrl()
    return float(ac.get('mx_react_' + ln, 1.0)) if ac else 1.0


def set_react(scene, ln, v, chans=None):
    """The strip's React knob: scales all of its sends together (keeps their balance)."""
    ac = ctrl()
    if ac is None:
        return
    v = max(0.0, min(4.0, v))
    old = float(ac.get('mx_react_' + ln, 1.0))
    chans = channels_of(scene, ln) if chans is None else chans
    for ch in chans:
        g = gain(ch)
        set_gain(ch, v if old < 1e-3 else g * v / old)
    ac['mx_react_' + ln] = v
    ac.update_tag()


def lin_to_db(v):
    return 20.0 * math.log10(v) if v > 1e-6 else -math.inf


def db_to_pos(db):
    if db == -math.inf or db <= -90.0:
        return 0.0
    if db >= FADER_MARKS[0][0]:
        return 1.0
    for (d0, p0), (d1, p1) in zip(FADER_MARKS, FADER_MARKS[1:]):
        if d1 <= db <= d0:
            return p1 + (p0 - p1) * (db - d1) / (d0 - d1)
    return max(0.0, 0.03 * (db + 90.0) / 30.0)


def pos_to_db(p):
    if p <= 0.004:
        return -math.inf
    if p >= 1.0:
        return FADER_MARKS[0][0]
    for (d0, p0), (d1, p1) in zip(FADER_MARKS, FADER_MARKS[1:]):
        if p1 <= p <= p0:
            return d1 + (d0 - d1) * (p - p1) / (p0 - p1)
    return -90.0 + 30.0 * p / 0.03


def fmt_db(db):
    return '-∞' if db == -math.inf else ('%+.1f' % db if abs(db) >= 0.05 else '0.0')


def strip_level(D, ln, now, st):
    """(rms, peak, muted): the strip's post-fader level. A muted strip still meters (dimmed): the visuals keep
    reading it even while you don't hear it."""
    rms, pk = D.level_at(ln, now)
    g = D.gain(ln) * (float(st.volume) if st is not None else 1.0)
    if st is not None and st.get('mx_group'):       # the Drums track of drum pieces: silent itself, it meters them
        return rms * g, pk * g, bool(st.get('mx_group_silent'))
    return rms * g, pk * g, bool(st is not None and st.mute)


def selected_track(scene):
    try:
        return scene.mixxer_studio.track or ''
    except Exception:
        return ''


def solo_on(strips, scene=None):
    """Any solo on: a track's S, or the song folder's."""
    sc = scene if scene is not None else bpy.context.scene
    return any(bool(s.get('mx_solo')) for s in strips.values()) or bool(sc is not None and
                                                                         sc.get('mx_song_solo', False))


def own_mute(st, solo):
    from . import studio
    return studio.user_mute(st, solo)


# ------------------------------------------------------------------------------------ automation (Logic's Read / Latch)
AUTO_COLOR = (0.98, 0.80, 0.26)


def _fcurves_ro(idb):
    """F-curves of an ID's action without creating anything (Blender 5 layered actions)."""
    ad = getattr(idb, 'animation_data', None)
    if ad is None or ad.action is None:
        return []
    try:
        from bpy_extras.anim_utils import action_get_channelbag_for_slot
        cb = action_get_channelbag_for_slot(ad.action, ad.action_slot)
        return list(cb.fcurves) if cb is not None else []
    except Exception:
        return list(getattr(ad.action, 'fcurves', None) or [])


def automation_map(scene=None):
    """data path -> F-curve for every automated send gain / react on AUDIO_CTRL and every automated strip volume."""
    out = {}
    ac = ctrl()
    if ac is not None:
        for fc in _fcurves_ro(ac):
            p = fc.data_path
            if p.endswith('_gain"]'):
                out[p] = fc
    sc = scene or bpy.context.scene
    for fc in _fcurves_ro(sc):
        if fc.data_path.startswith('sequence_editor.') and fc.data_path.endswith('.volume'):
            out[fc.data_path] = fc
    return out


def gain_path(ch):
    return '["%s_gain"]' % ch


def auto_write(context, idb, path):
    """With automation Write on, a control you move records a keyframe at the playhead (while playing: a keyframe
    on every frame you move it in, like Logic's Latch). Returns True when it wrote."""
    sc = context.scene
    tx = getattr(sc, 'mixxer_tx', None)
    if tx is None or not tx.auto_write or idb is None:
        return False
    try:
        idb.keyframe_insert(data_path=path, frame=sc.frame_current)
        return True
    except Exception as e:
        print('Mixxer automation:', e)
        return False


def auto_write_lane(context, ln):
    """React moved: every send of the lane gets its keyframe."""
    ac = ctrl()
    if ac is None:
        return
    for ch in channels_of(context.scene, ln):
        auto_write(context, ac, gain_path(ch))


def clear_automation(context, paths):
    ac = ctrl()
    n = 0
    for p in paths:
        idb = ac if p.startswith('["') else context.scene
        fc = next((f for f in _fcurves_ro(idb) if f.data_path == p), None) if idb is not None else None
        if fc is None:
            continue
        try:
            ad = idb.animation_data
            from bpy_extras.anim_utils import action_get_channelbag_for_slot
            cb = action_get_channelbag_for_slot(ad.action, ad.action_slot)
            cb.fcurves.remove(fc)
            n += 1
        except Exception as e:
            print('Mixxer automation clear:', e)
    return n


def lane_auto_paths(scene, ln, autos=None):
    """Automated paths that belong to a lane: its sends' gains and its strip volume."""
    autos = automation_map(scene) if autos is None else autos
    out = [gain_path(ch) for ch in channels_of(scene, ln) if gain_path(ch) in autos]
    st = av._strips(scene).get(ln)
    if st is not None:
        vp = st.path_from_id('volume')
        if vp in autos:
            out.append(vp)
    return out


HINTS = {
    'mute': 'Mute this track (Visuals Follow: its visuals go quiet too)  ·  on a stem while you hear the Mix it '
            'switches to Stems  ·  key M',
    'solo': 'Solo: hear only the soloed tracks; click more to add, Alt-click for just this one  ·  key S',
    'afx_slot': 'Audio FX plug-in: click to open its window  ·  hover: power = bypass, arrow = menu  ·  '
                'right-click: more',
    'afx_power': 'Bypass this plug-in (off without removing it)',
    'afx_menu': 'Plug-in menu: settings, replace, move up / down, remove',
    'afx_empty': 'Insert an audio plug-in: EQ, filters, delays, reverbs, distortion, dynamics, modulation ...',
    'vfx_slot': 'Visual FX: a screen effect this track drives  ·  click: open  ·  right-click: more',
    'vfx_power': 'Bypass this screen effect', 'vfx_menu': 'Visual FX menu: open, driven by, move, remove',
    'pw_knob': 'Drag up / down (Shift: fine)  ·  wheel  ·  double-click: default  ·  right-click: automation',
    'pw_enum': 'Click to choose', 'pw_bool': 'Click: on / off', 'pw_title': 'Drag to move the window',
    'pw_close': 'Close the window  ·  Esc', 'pw_power': 'Bypass the plug-in', 'pw_preset': 'Settings (presets)',
    'pw_eqband': 'Drag the band: frequency left / right, gain up / down  ·  wheel: Q  ·  double-click: 0 dB',
    'pw_step': 'Click a step: on / off', 'pw_ch': 'The audio channel that drives this effect',
    'pw_color': 'The effect\'s colour',
    'pw_follow': 'Visuals follow what you hear (mute, solo, Audio FX) or stay with the original song',
    'sfx_ev': 'SFX: drag to move (snaps to beats, Shift: 1/16)  ·  click: edit  ·  right-click: more',
    'sfx_lane': 'SFX track: click to add risers, impacts, downlifters, sub drops ...',
    'sfx_add': 'Add a sound effect to the SFX track',
    'fader': 'Volume (what you hear): drag  ·  Shift: fine  ·  double-click: 0 dB  ·  wheel: ±0.5 dB',
    'hvol': 'Volume (what you hear): drag  ·  double-click: 0 dB',
    'vol_value': 'Volume: drag up / down  ·  double-click: 0 dB',
    'send': 'Send: how hard this channel drives the visuals (0-4)  ·  drag / wheel  ·  double-click: 1.0  ·  '
            'right-click: automation, tune',
    'send_name': 'Click: tune this channel\'s detection in the Inspector  ·  right-click: automation',
    'react': 'React: every send of this track at once (keeps their balance)  ·  drag / wheel  ·  double-click: reset',
    'fx': 'Visual FX: a 3D visualizer this stem drives  ·  click: open it  ·  right-click: show / hide, remove',
    'fx_add': 'Add a Visual FX: screen effects (RGB split, zoom punch, strobe, glitch ...) or a 3D visualizer',
    'eq': 'The track\'s spectrum (and its Channel EQ curve)  ·  click: open the Channel EQ (inserts one)',
    'track': 'Select the track (the Inspector shows it)  ·  Up / Down keys  ·  right-click: more',
    'strip': 'Select the track (the Inspector shows it)  ·  right-click: more',
    'seek': 'Click or drag: move the playhead  ·  two-finger swipe or wheel: scroll (Option-swipe: scrub)  ·  '
            'pinch, Command-swipe or Command-arrows: zoom  ·  Z: zoom to fit',
    'ruler': 'Click or drag: move the playhead',
    'section': 'Arrangement marker: click to jump  ·  double-click / right-click: rename, split, remove',
    'section_edge': 'Drag: move where this section starts (snaps to bars): drop effects follow',
    'tempo_lane': 'Tempo track  ·  right-click: tempo options',
    'tempo_seg': 'Tempo map part: click for its tempo, time signature, x2 / /2, delete  ·  right-click: tempo '
                 'options',
    'chord_lane': 'Chord track (detected)  ·  right-click: Chord Colours, the accent follows the chords',
    'feel_section': 'Feel: the intensity (blue calm .. red intense) and how fast each part feels (½ half time, '
                    '×2 double time)  ·  click: this section\'s feel (Auto / As tracked / Half / Double) and your '
                    'mark by ear (Slow / Medium / Fast)',
    'feel_measure': 'Feel: click to measure how fast the song feels (intensity, half / double time)',
    'lcd_tempo': 'Tempo: drag up / down (Shift: fine)  ·  double-click: type it  ·  right-click: more',
    'lcd_sig': 'Time signature: click to change',
    'lcd_pos': 'Position  ·  double-click: go to a bar  ·  keys , and . move a bar',
    'lcd_mode': 'Change what the display shows',
    'click_vol': 'Metronome volume: drag',
    'monitor': 'Hear the song file (Mix) or the stems summed (Stems): mute, solo and the stems\' plug-ins play on '
               'the stems',
    'tx_goto': 'Go to the start  ·  key Return',
    'tx_gotoPREV_BAR': 'Back a bar  ·  key ,',
    'tx_gotoNEXT_BAR': 'Forward a bar  ·  key .',
    'tx_stop': 'Stop (again: back to the start)',
    'tx_play': 'Play / pause  ·  Space',
    'tx_click': 'Metronome click  ·  key K',
    'tx_solo': 'Lit while a track is soloed: click to un-solo everything',
    'tx_auto': 'Automation Write: moving a send, React or a fader records keyframes at the playhead '
               '(while playing: as you move it). Off: automation plays back (Read)',
    'tx_back': 'Back to the 3D view (Mixxer workspace)',
    'tx_help': 'Quick Help: describe what is under the mouse',
    'folder_toggle': 'Open / close the song\'s folder (Track Stack)  ·  double-click the folder too',
    'drums_toggle': 'Show / hide the drum pieces (Split Drums): kick, snare, toms, hi-hat, cymbals and the rest',
    'song_mute': 'Mute the whole song: your SFX and audio tracks keep playing (its visuals go quiet too)',
    'song_solo': 'Solo the whole song: hear only its tracks',
    'folder_region': 'The song (its tracks inside, small)  ·  click: move the playhead  ·  double-click: open / close',
    'folder_lane': 'The song\'s folder  ·  double-click: open / close  ·  right-click: more',
    'aud_region': 'Audio region: drag to move (on the beat, Control: freely)  ·  Option-drag: copy  ·  drag onto '
                  'another track or below the tracks  ·  Delete: remove  ·  right-click: split, repeat ...',
    'aud_lane': 'Audio track: drop files here to add regions  ·  double-click: add a file here  ·  right-click: more',
    'empty_lane': 'Drag audio files here from the Finder: each becomes a new track at the beat you drop it on  ·  '
                  'double-click: choose files',
    'add_track': 'New audio track: choose audio files (they are copied into the song\'s folder)',
    'hscroll': 'Scroll along the song (or swipe sideways with two fingers, Shift-wheel)',
    'vscroll': 'Scroll through the tracks (or the wheel / a two-finger swipe)',
    'mscroll': 'Scroll the mixer (or swipe sideways with two fingers, Shift-wheel)',
    'noinsert': 'Audio tracks play as they are: Audio FX go on the song\'s tracks, the SFX track or the Stereo Out',
}


def _cam_hints():
    from . import camlines_ui, lightlines_ui, shotlib
    HINTS.update(camlines_ui.HINTS)
    HINTS.update(lightlines_ui.HINTS)
    HINTS.update(shotlib.HINTS)


def draw_hint(G, area_key, x, y, align='LEFT', maxw=None, control=True):
    """Logic's Quick Help: one line about the control under the mouse. control: this view also shows the control
    bar's help (it has no room for it); only the Tracks view does, so it shows once."""
    tx = getattr(bpy.context.scene, 'mixxer_tx', None)
    if tx is not None and not tx.quick_help:
        return
    hv = HOVER.get(area_key)
    if not hv and control:     # the control bar has no room: its help shows here
        hv = next((v for k, v in HOVER.items() if v and HOVER_MODE.get(k) == 'CONTROL'), None)
    if not hv:
        return
    s = HINTS.get(hv[0]) or HINTS.get(hv[0].rstrip('ABCDEFGHIJKLMNOPQRSTUVWXYZ_'))
    if callable(s):                 # (a hint that depends on a setting, such as how long a new camera is)
        try:
            s = s(bpy.context.scene)
        except Exception:
            s = ''
    if not s:
        return
    ui = G.ui
    import blf
    blf.size(0, 8.5 * ui)
    w = blf.dimensions(0, s)[0]
    if maxw is not None and w > maxw:
        w = maxw
    x0 = x - w - 16 * ui if align == 'RIGHT' else x
    G.rrect(x0, y, x0 + w + 16 * ui, y + 18 * ui, 4 * ui, (0.05, 0.05, 0.055, 0.88))
    G.text_fit(x0 + 8 * ui, y + 5.5 * ui, s, 8.5, (0.95, 0.88, 0.55, 1.0), w + 2)


# ------------------------------------------------------------------------------------ widgets
def button(G, area_key, x0, y0, x1, y1, label, kind, on=False, on_color=None, size=9, **d):
    hv = HOVER.get(area_key) == (kind, int(x0), int(y0))
    col = on_color if on and on_color else (TH['btn_hi'] if hv else TH['btn'])
    G.rrect(x0, y0, x1, y1, 3 * G.ui, col)
    G.text((x0 + x1) / 2, (y0 + y1) / 2, label, size, (0.05, 0.05, 0.05, 1) if on and on_color else TH['text'],
           align='CENTER', vcenter=True)
    return add(area_key, x0, y0, x1, y1, kind, **d)


def knob(G, cx, cy, r, value, vmax=4.0, color=None, ring=True):
    ui = G.ui
    G.circle(cx, cy, r, TH['knob'])
    G.circle(cx, cy, r * 0.78, (0.22, 0.22, 0.23, 1.0))
    f = max(0.0, min(1.0, value / vmax))
    a0, a1 = math.radians(225), math.radians(225 - 270 * f)
    if ring:
        G.arc(cx, cy, r + 2.2 * ui, math.radians(225), math.radians(-45), (0.12, 0.12, 0.13, 1.0), 2.0 * ui)
        if f > 0.002:
            G.arc(cx, cy, r + 2.2 * ui, a1, a0, color or TH['send'], 2.4 * ui)
    G.segs([(cx + 0.25 * r * math.cos(a1), cy + 0.25 * r * math.sin(a1)),
            (cx + 0.9 * r * math.cos(a1), cy + 0.9 * r * math.sin(a1))], TH['text'], width=1.6 * ui)


def meter_v(G, x0, y0, x1, y1, lv_db, pk_db, dim=False):
    G.rect(x0, y0, x1, y1, TH['dark'])
    a_ = 0.32 if dim else 1.0
    p = db_to_pos(lv_db)
    if p > 0:
        h = y1 - y0
        top = y0 + p * h
        # green -> yellow -> red like Logic
        segs = [(0.0, 0.70, (0.25, 0.82, 0.35, a_)), (0.70, 0.86, (0.92, 0.82, 0.22, a_)),
                (0.86, 1.0, (0.95, 0.30, 0.20, a_))]
        for a, b, col in segs:
            ya, yb = y0 + a * h, min(top, y0 + b * h)
            if yb > ya:
                G.rect(x0 + 1, ya, x1 - 1, yb, col)
    pp = db_to_pos(pk_db)
    if pp > 0:
        yp = y0 + pp * (y1 - y0)
        G.rect(x0 + 1, yp - 1.0, x1 - 1, yp + 1.0, (1, 1, 1, 0.85 * a_))


def meter_h(G, x0, y0, x1, y1, lv_db, dim=False):
    G.rect(x0, y0, x1, y1, TH['dark'])
    p = db_to_pos(lv_db)
    a_ = 0.32 if dim else 1.0
    if p > 0:
        G.rect(x0 + 1, y0 + 1, x0 + 1 + p * (x1 - x0 - 2), y1 - 1,
               (0.25, 0.82, 0.35, a_) if p < 0.86 else (0.95, 0.30, 0.20, a_))


def _icon(G, kind, cx, cy, s, c):
    """Small transport glyphs."""
    if kind == 'play':
        G.tri((cx - 0.45 * s, cy - 0.55 * s), (cx - 0.45 * s, cy + 0.55 * s), (cx + 0.55 * s, cy), c)
    elif kind == 'pause':
        G.rect(cx - 0.45 * s, cy - 0.5 * s, cx - 0.12 * s, cy + 0.5 * s, c)
        G.rect(cx + 0.12 * s, cy - 0.5 * s, cx + 0.45 * s, cy + 0.5 * s, c)
    elif kind == 'stop':
        G.rect(cx - 0.42 * s, cy - 0.42 * s, cx + 0.42 * s, cy + 0.42 * s, c)
    elif kind == 'start':
        G.rect(cx - 0.55 * s, cy - 0.5 * s, cx - 0.38 * s, cy + 0.5 * s, c)
        G.tri((cx + 0.5 * s, cy - 0.5 * s), (cx + 0.5 * s, cy + 0.5 * s), (cx - 0.3 * s, cy), c)
    elif kind == 'rew':
        G.tri((cx, cy - 0.45 * s), (cx, cy + 0.45 * s), (cx - 0.6 * s, cy), c)
        G.tri((cx + 0.6 * s, cy - 0.45 * s), (cx + 0.6 * s, cy + 0.45 * s), (cx, cy), c)
    elif kind == 'fwd':
        G.tri((cx, cy - 0.45 * s), (cx, cy + 0.45 * s), (cx + 0.6 * s, cy), c)
        G.tri((cx - 0.6 * s, cy - 0.45 * s), (cx - 0.6 * s, cy + 0.45 * s), (cx, cy), c)
    elif kind == 'cycle':
        G.arc(cx, cy, 0.48 * s, math.radians(20), math.radians(160), c, 1.8 * G.ui)
        G.arc(cx, cy, 0.48 * s, math.radians(200), math.radians(340), c, 1.8 * G.ui)
        G.tri((cx + 0.30 * s, cy + 0.30 * s), (cx + 0.62 * s, cy + 0.32 * s), (cx + 0.48 * s, cy + 0.02 * s), c)
        G.tri((cx - 0.30 * s, cy - 0.30 * s), (cx - 0.62 * s, cy - 0.32 * s), (cx - 0.48 * s, cy - 0.02 * s), c)
    elif kind == 'back':
        G.tri((cx + 0.35 * s, cy - 0.5 * s), (cx + 0.35 * s, cy + 0.5 * s), (cx - 0.45 * s, cy), c)
    elif kind == 'click':
        G.tri((cx - 0.42 * s, cy - 0.5 * s), (cx + 0.42 * s, cy - 0.5 * s), (cx, cy + 0.55 * s), c)
        G.segs([(cx, cy - 0.3 * s), (cx + 0.35 * s, cy + 0.5 * s)], (0.1, 0.1, 0.1, 1.0), width=1.6 * G.ui)


# ------------------------------------------------------------------------------------ control bar
def _tbutton(G, area_key, x, y, w, h, kind, on=False, on_color=None, glyph=None, label=None, size=10, **d):
    """A control-bar button: a glyph or a label; registers its zone. -> the x after it."""
    ui = G.ui
    hv = HOVER.get(area_key) == (kind, int(x), int(y))
    G.rrect(x, y, x + w, y + h, 4 * ui, on_color if (on and on_color) else
            (TH['btn_hi'] if hv else (0.27, 0.27, 0.28, 1.0)))
    fg = (0.06, 0.06, 0.06, 1.0) if (on and on_color) else TH['text']
    if glyph and label:
        _icon(G, glyph, x + h * 0.42, y + h / 2, h * 0.36, fg)
        G.text(x + h * 0.42 + (w - h * 0.42) / 2, y + h / 2, label, size, fg, align='CENTER', vcenter=True)
    elif glyph:
        _icon(G, glyph, x + w / 2, y + h / 2, h * 0.42, fg)
    elif label:
        G.text(x + w / 2, y + h / 2, label, size, fg, align='CENTER', vcenter=True)
    add(area_key, x, y, x + w, y + h, kind, **d)
    return x + w


def draw_control(G, D, tree, scene, area_key):
    """Logic's control bar: view buttons, transport, the LCD, mode buttons (solo, click, automation), the
    current section and beat lamps."""
    ui = G.ui
    begin(area_key)
    G.rect(0, 0, G.w, G.h, (0.20, 0.20, 0.208, 1.0))
    G.rect(0, 0, G.w, 1, (0, 0, 0, 0.6))
    playing = bpy.context.screen.is_animation_playing if bpy.context.screen else False
    tx = scene.mixxer_tx
    h = G.h
    bh = min(30 * ui, h - 14 * ui)
    by = (h - bh) / 2
    gap = 3 * ui
    x = 10 * ui
    # view buttons (Logic: Library, Inspector, Quick Help ...): back to the 3D view, quick help
    x = _tbutton(G, area_key, x, by, 58 * ui, bh, 'tx_back', glyph='back', label='3D', size=10, op='back') + gap
    x = _tbutton(G, area_key, x, by, 30 * ui, bh, 'tx_help', on=tx.quick_help, on_color=(0.55, 0.62, 0.75, 1.0),
                 label='?', size=12, op='help') + 16 * ui
    bw = 34 * ui
    items = [('start', 'goto', {'where': 'START'}, False, None), ('rew', 'goto', {'where': 'PREV_BAR'}, False, None),
             ('fwd', 'goto', {'where': 'NEXT_BAR'}, False, None), ('stop', 'stop', {}, False, None),
             ('pause' if playing else 'play', 'play', {}, playing, TH['play'])]
    for icon, op, d, on, oc in items:
        kind = 'tx_' + op + ('' if d.get('where', 'START') == 'START' else d['where'])
        x = _tbutton(G, area_key, x, by, bw, bh, kind, on=on, on_color=oc, glyph=icon, op=op, **d)
        x += 10 * ui if icon in ('fwd', 'pause', 'play') else gap
    # right block: mode buttons (solo, click, automation write), then the section and beat lamps when they fit
    try:                                # the beats of the bar playing (a tempo map's 7/8 bar: 7 lamps)
        q = max(1, min(12, transport.bar_beats(scene, int(math.floor(transport.bar_position(scene) + 1e-9)))))
    except Exception:
        q = transport.bpb(scene)
    modes_w = 3 * bw + 2 * gap + 10 * ui
    extra_w = 130 * ui + q * 16 * ui + 10 * ui
    lx0 = max(x + 16 * ui, G.w * 0.27)
    room = G.w - 12 * ui - lx0
    show_extra = room - modes_w - 16 * ui - extra_w > 430 * ui
    right_w = modes_w + 16 * ui + (extra_w if show_extra else 0.0)
    lx1 = min(G.w - 12 * ui - right_w, lx0 + max(560 * ui, G.w * 0.42))
    ly0, ly1 = 5 * ui, h - 5 * ui
    if lx1 - lx0 > 200 * ui:
        G.rrect(lx0, ly0, lx1, ly1, 6 * ui, TH['lcd_bg'])
        G.rrect_line(lx0, ly0, lx1, ly1, 6 * ui, (0.30, 0.30, 0.31, 1.0), 1.0)
        draw_lcd_fields(G, D, scene, area_key, lx0 + 14 * ui, ly0, lx1 - 14 * ui, ly1)
    rx = lx1 + 16 * ui
    strips = av._strips(scene)
    rx = _tbutton(G, area_key, rx, by, bw, bh, 'tx_solo', on=solo_on(strips), on_color=TH['solo'], label='S',
                  size=11, op='solo') + gap
    rx = _tbutton(G, area_key, rx, by, bw, bh, 'tx_click', on=tx.click, on_color=(0.62, 0.45, 0.95, 1.0),
                  glyph='click', op='click') + gap
    rx = _tbutton(G, area_key, rx, by, bw, bh, 'tx_auto', on=tx.auto_write, on_color=(0.93, 0.36, 0.26, 1.0),
                  label='A', size=11, op='auto')
    if show_extra:
        now = av._now(scene, D)
        sec = transport.section_at(scene, now)
        sx = rx + 16 * ui
        lab = (sec['label'].upper() if sec['label'] == 'Drop' else sec['label']) if sec else '-'
        col = av.SECTION_COLORS.get(sec['label'], (0.5, 0.5, 0.55)) if sec else (0.5, 0.5, 0.55)
        G.rrect(sx, h / 2 - 2 * ui, sx + 110 * ui, h / 2 + 18 * ui, 3 * ui, col + (0.95,))
        G.text_fit(sx + 8 * ui, h / 2 + 3 * ui, lab, 11, (1, 1, 1, 1), 96 * ui)
        G.text(sx, h / 2 - 16 * ui, 'SECTION', 8, TH['dim'])
        _, beat, _, _ = transport.position(scene)
        bx = sx + 124 * ui
        for i in range(q):
            on = i + 1 == beat
            G.rrect(bx + i * 16 * ui, h / 2 + 2 * ui, bx + i * 16 * ui + 11 * ui, h / 2 + 11 * ui, 2 * ui,
                    (TH['cycle'] if i == 0 else TH['lcd']) if on else (0.28, 0.28, 0.29, 1.0))
        G.text(bx, h / 2 - 16 * ui, 'BEAT', 8, TH['dim'])


def draw_lcd_fields(G, D, scene, area_key, x0, y0, x1, y1):
    """Logic's LCD: big values with small captions under them. Tempo: drag up / down or double-click to type;
    signature: click for a menu; the caret at the right switches the display."""
    ui = G.ui
    tx = scene.mixxer_tx
    info = bake.song_cached(scene) or {}
    k = info.get('key', {})
    h = y1 - y0
    big = max(12.0, min(30.0, h / ui * 0.46))
    vy = y0 + h * 0.40
    cy = y0 + 5 * ui
    lcd, dim = TH['lcd'], TH['dim']
    now = av._now(scene, D)
    mode = tx.lcd_mode
    x = x0

    def field(val, cap, size, zone=None, gap=22, color=None, **zd):
        nonlocal x
        w = G.text(x, vy, val, size, color or lcd)
        G.text(x, cy, cap, 7.5, dim)
        cw = max(w, len(cap) * 5.5 * ui)
        if zone:
            add(area_key, x - 4 * ui, y0, x + cw + 4 * ui, y1, zone, **zd)
        x += cw + gap * ui
        return w

    bar, beat, div, tick = transport.position(scene)
    if mode in ('BEATS', 'BEATS_TIME', 'CUSTOM'):
        field('%d' % bar, 'BAR', big, 'lcd_pos', gap=14)
        field('%d' % beat, 'BEAT', big, 'lcd_pos', gap=14)
        if tx.show_division or mode == 'CUSTOM':
            field('%d' % div, 'DIV', big * 0.62, 'lcd_pos', gap=10)
            field('%03d' % tick, 'TICK', big * 0.62, 'lcd_pos', gap=20)
    if mode in ('BEATS_TIME', 'TIME', 'CUSTOM'):
        field(transport.fmt_time(now, tx.show_frames, D.fps), 'TIME', big * (1.0 if mode == 'TIME' else 0.7),
              'lcd_pos', gap=22)
    G.rect(x - 10 * ui, y0 + 8 * ui, x - 9 * ui, y1 - 8 * ui, (0.28, 0.28, 0.29, 1.0))
    drag = DRAG.get(area_key)
    bpm_txt = transport.fmt_bpm(scene)
    tcol = None
    if drag and drag.get('kind') == 'lcd_tempo':
        bpm_txt = transport.fmt_bpm(scene, drag['bpm'])
        tcol = TH['cycle']
    b = info.get('beats', {})
    field(bpm_txt, ('TEMPO  ·  ' + ('EXACT' if b.get('forced_bpm') else 'STEADY' if b.get('mode') == 'STEADY'
                                     else 'MAP' if b.get('mode') == 'MAP' else 'FOLLOW')), big * 0.78, 'lcd_tempo',
          gap=20, color=tcol)
    field(transport.signature(scene), 'SIGNATURE', big * 0.62, 'lcd_sig', gap=20)
    key = k.get('name', '-') + (('  ' + k.get('camelot', '')) if tx.show_camelot and k.get('camelot') else '')
    field(key, 'KEY', big * 0.62, gap=20)
    if mode == 'CUSTOM' and x < x1 - 60 * ui:
        ch = av._chord_at(D, now)
        field(ch if ch and ch != 'N' else '-', 'CHORD', big * 0.62, gap=16)
    # display switch
    cw = 14 * ui
    G.tri((x1 - cw, y0 + h / 2 + 3 * ui), (x1, y0 + h / 2 + 3 * ui), (x1 - cw / 2, y0 + h / 2 - 4 * ui), dim)
    add(area_key, x1 - cw - 6 * ui, y0, x1 + 4 * ui, y1, 'lcd_mode')


# ------------------------------------------------------------------------------------ tracks
ROWS = {}        # area -> [(y0, y1, kind, key)] as drawn: drops and region drags find their track here


def _lanes(D):
    return D.lanes


def track_rows(scene, D):
    """The arrange window's tracks, top to bottom -> [(kind, key, number)]: the Cameras track with its groups and
    camera lines (camlines_ui; no numbers), the song's folder (Logic's Track Stack) with the song's own tracks inside
    (shown while it is open), the SFX track, then the audio tracks you added. Numbers count the tracks of a closed
    folder too, like Logic."""
    from . import camlines_ui, lightlines_ui, tracks
    rows = [(k, key, 0) for k, key in camlines_ui.rows(scene)]
    rows += [(k, key, 0) for k, key in lightlines_ui.rows(scene)]      # the Lights track under the cameras
    rows.append(('folder', FOLDER, 1))
    n = 2
    open_ = tracks.folder_open(scene)
    pieces = set(getattr(D, 'pieces', ()))
    drums_open = tracks.drums_open(scene)
    for ln in D.lanes:
        if open_ and (ln not in pieces or drums_open):
            rows.append(('lane', ln, n))
        n += 1
    rows.append(('sfx', 'sfx', n))
    n += 1
    for t in tracks.user_tracks(scene):
        rows.append(('aud', t['key'], n))
        n += 1
    return rows


def row_at(area_key, y):
    """(y0, y1, kind, key) of the track at height y in a Tracks view (kind 'empty': the space under the tracks)."""
    for r in ROWS.get(area_key, []):
        if r[0] <= y <= r[1]:
            return r
    return None


class _TV:
    """What the Tracks view's painters share."""


CAM_ZONES = ('cam_block', 'cam_edge', 'shot_lap', 'cam_speed', 'cam_gap', 'cam_gap_add', 'cam_add_here', 'cam_size',
             'cam_refresh', 'cam_prog', 'cam_prog_lane', 'cams_toggle', 'cams_head', 'cam_group_head',
             'cam_group_toggle', 'cam_group_mute', 'cam_group_lane', 'cam_line_head', 'cam_line_mute', 'cam_line_add')


def _bar_x(area_key, scene, x):
    """The bar position under region x in the Tracks view, or None."""
    t = _time_x(area_key, x)
    return None if t is None else float(transport.bar_position(scene, t))


def _camera_hover(G, scene, area_key, X0, ui):
    """The preview of the camera under the mouse: what it sees, playing (the previews' hover frames)."""
    from . import camstrip
    from . import sectioncams as SCM
    hz = HOVER_Z.get(area_key)
    H = camstrip.HOVER
    if hz is None or hz.kind not in camstrip.CAM_KINDS or H.get('area') != area_key or \
            time.time() - H.get('t', 0.0) > 8.0 or H.get('index', -1) != hz.d.get('uid') or DRAG.get(area_key):
        return
    d = camstrip.index(scene)
    tex = camstrip.texture(scene) if d else None
    tiles = camstrip.hover_tiles(d, hz.d['uid']) if d else []
    if tex is None or not tiles:
        return
    j = int((time.time() - H.get('t0', 0.0)) * 8.0) % len(tiles)
    w = 250 * ui
    hgt = w * float(d['h']) / float(d['w'])
    mx = HOVER_XY.get(area_key, ((hz.x0 + hz.x1) / 2, hz.y0))[0]
    x0 = min(max(mx - w / 2, X0 + 4 * ui), G.w - w - 6 * ui)
    y1 = hz.y0 - 8 * ui
    y0 = y1 - hgt
    if y0 < 4 * ui:
        y0, y1 = 4 * ui, 4 * ui + hgt
    G.rect(x0 - 3 * ui, y0 - 16 * ui, x0 + w + 3 * ui, y1 + 3 * ui, (0.03, 0.03, 0.035, 0.94))
    u0, v0, u1, v1 = camstrip.uv(d, tiles[j])
    camstrip.draw_quads([(x0, y0, x0 + w, y1, u0, v0, u1, v1)], tex)
    i, it = SCM.by_uid(scene, hz.d['uid'])
    if it is None:
        return
    sec = SCM.section_at(scene, it.b0)
    lab = '%s  ·  %s  ·  %s' % (SCM.clip_name(it), SCM.block_label(scene, it), sec.get('label', ''))
    G.text_fit(x0 + 2 * ui, y0 - 12 * ui, lab, 8, (0.85, 0.88, 0.92, 1.0), w - 4 * ui)


FEEL_COLS = ((0.16, 0.36, 0.66), (0.30, 0.62, 0.60), (0.95, 0.72, 0.25), (1.0, 0.32, 0.16))
MARK_COLS = {'SLOW': (0.36, 0.58, 0.95), 'MEDIUM': (0.95, 0.76, 0.30), 'FAST': (1.0, 0.36, 0.26)}


def _feel_col(v):
    """The intensity's colour: blue (calm) through teal and amber to red (most intense)."""
    v = min(max(float(v), 0.0), 1.0) * (len(FEEL_COLS) - 1)
    i = min(int(v), len(FEEL_COLS) - 2)
    u = v - i
    a, b = FEEL_COLS[i], FEEL_COLS[i + 1]
    return tuple(a[k] + (b[k] - a[k]) * u for k in range(3))


def _feel_lane(G, D, scene, area_key, gy, h, X0, X1, xt, t0, t1, ui):
    """The Feel track over the arrangement: the song's intensity (blue calm .. red intense), the parts that feel
    half or double time (½ 110, ×2 180; • set by hand) and your marks by ear (Slow / Medium / Fast, with a tick when
    the intensity agrees). Click a section for its feel and your mark (songfeel.py)."""
    from . import songfeel
    from .engine import feel as FE
    G.rect(0, gy, G.w, gy + h, (0.158, 0.162, 0.17, 1.0))
    on = songfeel.measured(scene)
    G.text(10 * ui, gy + h - 10 * ui, 'Feel', 8, (1.0, 0.78, 0.45, 1.0) if on and songfeel.timing_on(scene) else
           TH['dim'])
    if on:
        G.text(36 * ui, gy + h - 10 * ui, '· timing on' if songfeel.timing_on(scene) else '· intensity, tempo', 6.5,
               TH['dim'])
    if not on:
        G.text_fit(X0 + 6 * ui, gy + 8 * ui, 'How fast it feels: not measured yet  ·  click to measure (intensity, '
                   'half / double time)', 8, TH['dim'], X1 - X0 - 12 * ui)
        add(area_key, X0, gy, X1, gy + h, 'feel_measure')
        return
    span = max(t1 - t0, 1e-6)
    I = D.chans.get('intensity')
    if I is not None and len(I):
        step = max(2.0, 2.0 * ui)
        rs, cols = [], []
        x = X0
        while x < X1:
            t = t0 + (x + 0.5 * step - X0) / max(X1 - X0, 1.0) * span
            f = int(t * D.fps)
            if 0 <= f < len(I):
                v = float(I[f])
                rs.append((x, gy + 2 * ui, min(x + step, X1), gy + 2 * ui + max(v, 0.02) * (h - 4 * ui)))
                cols.append(_feel_col(v) + (0.85,))
            x += step
        G.colored_rects(rs, cols)
    sel = scene.get('mx_sel_section', -1)
    segs = []
    for i, s_ in enumerate(D.sections):
        a, e = max(s_['start'], t0), min(s_['end'], t1)
        if e <= a:
            continue
        xa, xe = xt(a), xt(e)
        if s_['start'] >= t0:
            segs += [(xa, gy), (xa, gy + h)]
        r = songfeel.section_row(scene, s_) or {}
        mk = r.get('mark')
        if mk in MARK_COLS and xe - xa > 30 * ui:
            lab = FE.MARK_LABELS[mk] + (' ✓' if FE.mark_of(r.get('intensity', 0.0)) == mk else ' ✗')
            w = 44 * ui
            x1 = xe - 3 * ui
            G.rrect(x1 - w, gy + h - 12 * ui, x1, gy + h - 2 * ui, 3 * ui, MARK_COLS[mk] + (0.95,))
            G.text(x1 - w / 2, gy + h - 10 * ui, lab, 7, (0.05, 0.05, 0.06, 1.0), align='CENTER')
        if i == sel:
            G.rrect_line(xa + 1, gy + 1 * ui, xe - 1, gy + h - 1 * ui, 3 * ui, (1, 1, 1, 0.7), 1.0)
        add(area_key, xa, gy, xe, gy + h, 'feel_section', index=i)
    G.segs(segs, (0.0, 0.0, 0.0, 0.55))
    for u in songfeel.units(scene):
        f = float(u.get('factor', 1.0))
        if u['end'] < t0 or u['start'] > t1:
            continue
        xa, xe = xt(max(u['start'], t0)), xt(min(u['end'], t1))
        forced = u.get('forced') is not None
        if f == 1.0 and not forced:
            continue
        txt = ('½ ' if f == 0.5 else '×2 ' if f == 2.0 else '') + FE.fmt_bpm(u['felt']) + (' •' if forced else '')
        w = min(max(len(txt) * 5.6 * ui + 8 * ui, 24 * ui), max(xe - xa - 4 * ui, 0.0))
        if w < 18 * ui:
            continue
        c = (0.42, 0.86, 0.98) if f == 0.5 else (1.0, 0.62, 0.28) if f == 2.0 else (0.80, 0.82, 0.86)
        G.rrect(xa + 3 * ui, gy + 3 * ui, xa + 3 * ui + w, gy + 13 * ui, 3 * ui, (0.04, 0.04, 0.05, 0.85))
        G.text_fit(xa + 6 * ui, gy + 5 * ui, txt, 7.5, c + (1.0,), w - 5 * ui)


def folder_level(D, now, scene):
    from . import tracks
    key = 'mix' if ('mix' in D.env or 'mix' in D.env_eff) else (D.lanes[0] if D.lanes else None)
    if key is None:
        return 0.0
    rms, _ = D.level_at(key, now)
    return rms * D.gain(key) * tracks.folder_volume(scene)


def draw_tracks(G, D, tree, scene, area_key):
    """Logic's Tracks area: the song's folder and its tracks, the SFX track and your audio tracks, under the
    global tracks (tempo, chords, arrangement) and the ruler. The view scrolls and zooms like Logic (see
    audioview's view state); it follows the playhead only while playing (Catch)."""
    from . import logicfx, studio
    ui = G.ui
    begin(area_key)
    now = av._now(scene, D)
    HDR = min(230 * ui, max(150 * ui, G.w * 0.2))
    RUL, ARR, CHD, TMP = 24 * ui, 20 * ui, 16 * ui, 14 * ui
    FEELH = 22.0 * ui if hasattr(scene, 'mixxer_feel') and not scene.get('mx_live') else 0.0
    t0, t1 = av._window(tree, D, now, area_key)
    span = max(t1 - t0, 1e-6)
    X0, X1 = HDR, G.w
    av.LAYOUT[area_key] = ('TIME', X0, X1, t0, t1)

    def xt(t):
        return X0 + (t - t0) / span * (X1 - X0)

    top = G.h - RUL - ARR - CHD - TMP - FEELH
    G.rect(0, 0, G.w, G.h, TH['bg'])
    rows = track_rows(scene, D)
    v = av.view_state(area_key, tree, D, now)
    tail0 = 36 * ui                         # the space under the tracks: drop files there for new tracks
    base = max(34 * ui, min(110 * ui, (top - tail0) / max(len(rows), 1)))
    lh = max(17 * ui, min(base * v.get('vz', 1.0), 360 * ui))
    from . import camlines_ui, lightlines_ui
    hs = [camlines_ui.row_height(scene, kind, key, lh, ui) if kind in camlines_ui.ROW_KINDS else
          lightlines_ui.row_height(scene, kind, key, lh, ui) if kind in lightlines_ui.ROW_KINDS else lh
          for kind, key, num in rows]
    units = sum(h_ / lh for h_ in hs) or 1.0
    v['fit_vz'] = max(0.5, ((top - tail0) / units) / base)     # Z: every track in view
    tail = max(tail0, top - sum(hs))
    v['content_h'], v['avail_h'] = sum(hs) + tail, top
    av.clamp_view(v, D)
    vy = v['vy']
    c = _TV()
    c.G, c.D, c.tree, c.scene, c.ak = G, D, tree, scene, area_key
    c.X0, c.X1, c.t0, c.t1, c.span, c.xt, c.now, c.top, c.lh = X0, X1, t0, t1, span, xt, now, top, lh
    c.px = int(X1 - X0)
    c.sel = selected_track(scene)
    c.strips = av._strips(scene)
    c.solo = solo_on(c.strips, scene)
    c.autos = automation_map(scene)
    c.heard = studio.heard_map(scene)
    q = transport.bpb(scene)
    bar_len = getattr(D, 'bar_len', q * 60.0 / max(D.bpm, 1e-3))
    geo = []
    y1 = top + vy
    for i, (kind, key, num) in enumerate(rows):
        geo.append((y1 - hs[i], y1, kind, key))
        y1 -= hs[i]
    ye1 = y1
    ROWS[area_key] = geo + [(min(ye1 - tail, 0.0), ye1, 'empty', '')]

    def shown(y0, y1):
        return y1 >= 0 and y0 <= top

    # lane backgrounds + bar grid
    for i, (y0, y1, kind, key) in enumerate(geo):
        if shown(y0, y1):
            G.rect(X0, y0, X1, y1, (0.172, 0.175, 0.19, 1.0) if kind == 'folder' else
                   (0.150, 0.154, 0.168, 1.0) if kind in camlines_ui.ROW_KINDS else
                   (0.158, 0.154, 0.148, 1.0) if kind in lightlines_ui.ROW_KINDS else
                   (TH['lane'] if i % 2 == 0 else TH['lane_alt']))
    bl, bb = [], []
    bars_f = getattr(D, 'bar_frames', None) or set()
    for f, k in D.beats:
        t = f / D.fps
        if t < t0 or t > t1:
            continue
        x = xt(t)
        is_bar = (f in bars_f) if bars_f else (k % q == 0)
        (bl if is_bar else bb).extend([(x, 0), (x, top)])
    if span / bar_len <= 24:
        G.segs(bb, (1, 1, 1, 0.035))
    G.segs(bl, (1, 1, 1, 0.09))
    # regions
    for i, (y0, y1, kind, key) in enumerate(geo):
        if not shown(y0, y1):
            continue
        if kind in camlines_ui.ROW_KINDS:
            camlines_ui.draw_lane(c, kind, key, y0, y1)
        elif kind in lightlines_ui.ROW_KINDS:
            lightlines_ui.draw_lane(c, kind, key, y0, y1)
        elif kind == 'folder':
            _folder_region(c, y0, y1)
        elif kind == 'lane':
            _lane_region(c, key, y0, y1)
        elif kind == 'sfx':
            logicfx.draw_sfx_lane(G, area_key, scene, D, y0, y1, X0, X1, xt, t0, t1, i, c.sel == 'sfx')
        else:
            _aud_lane(c, key, y0, y1)
    if ye1 > 0:
        _empty_area(c, 0.0, min(ye1, top))
    _region_drag_ghost(c, geo, ye1)
    if hasattr(scene, 'mixxer_shots'):
        camlines_ui.draw_overlay(c, geo)
    lightlines_ui.draw_overlay(c, geo)
    # track headers
    G.rect(0, 0, X0, top, (0.20, 0.20, 0.208, 1.0))
    for i, (y0, y1, kind, key) in enumerate(geo):
        if not shown(y0, y1):
            continue
        num = rows[i][2]
        if kind in camlines_ui.ROW_KINDS:
            camlines_ui.draw_header(c, kind, key, y0, y1)
        elif kind in lightlines_ui.ROW_KINDS:
            lightlines_ui.draw_header(c, kind, key, y0, y1)
        elif kind == 'folder':
            _folder_header(c, y0, y1, num)
        elif kind == 'lane':
            _lane_header(c, key, y0, y1, num)
        elif kind == 'sfx':
            logicfx.draw_sfx_header(G, area_key, scene, y0, y1, X0, num, c.sel == 'sfx')
        else:
            _aud_header(c, key, y0, y1, num)
    if ye1 > 0:
        _empty_header(c, 0.0, min(ye1, top))
    G.segs([(X0, 0), (X0, G.h)], (0, 0, 0, 1))
    _scrollbars(c, v)
    # the tracks scrolled up under the global tracks don't take clicks
    add(area_key, 0, top, G.w, G.h, 'shield')
    # global tracks: tempo, chords, arrangement (bottom to top under the ruler)
    gy = top
    G.rect(0, gy, G.w, gy + TMP, (0.18, 0.18, 0.188, 1.0))
    G.text(10 * ui, gy + 3 * ui, 'Tempo', 8, TH['dim'])
    bts, b0 = transport.beat_times(scene)
    b = (bake.song_cached(scene) or {}).get('beats', {})
    tmap = b.get('tempo_map') or []
    if b.get('mode') == 'MAP' and tmap:
        # a tempo map: one block per segment (its BPM and time signature); click one for its menu
        lo = min(float(e['bpm']) for e in tmap)
        hi = max(float(e['bpm']) for e in tmap) + 1e-3
        dur = float((bake.song_cached(scene) or {}).get('duration', t1))
        for i, e in enumerate(tmap):
            a = float(e['start']) if i else min(0.0, float(e['start']))
            z_ = float(tmap[i + 1]['start']) if i + 1 < len(tmap) else max(dur, t1)
            if z_ < t0 or a > t1:
                continue
            xa, xe = xt(max(a, t0)), xt(min(z_, t1))
            lvl = (float(e['bpm']) - lo) / (hi - lo) if hi - lo > 0.5 else 0.5
            col = (0.22 + 0.12 * lvl, 0.42 + 0.2 * lvl, 0.55 + 0.25 * lvl, 0.95)
            G.rrect(xa + 1, gy + 2 * ui, xe - 1, gy + TMP - 2 * ui, 2 * ui, col)
            lab = '%s  %d/%d' % (transport.fmt_bpm(scene, float(e['bpm'])), e['num'], e['den'])
            G.text_fit(xa + 4 * ui, gy + 3 * ui, lab, 8, (0.95, 0.98, 1.0, 1.0), xe - xa - 8 * ui)
            add(area_key, xa, gy, xe, gy + TMP, 'tempo_seg', index=i)
    elif len(bts) > 3 and b.get('mode') != 'STEADY':
        bpm_l = 60.0 / np.maximum(np.diff(bts), 1e-3)
        lo, hi = float(np.percentile(bpm_l, 2)), float(np.percentile(bpm_l, 98)) + 1e-3
        mids = (bts[:-1] + bts[1:]) / 2
        m = (mids >= t0) & (mids <= t1)
        pts = [(xt(t), gy + 2 * ui + (min(max(v_, lo), hi) - lo) / (hi - lo) * (TMP - 4 * ui))
               for t, v_ in zip(mids[m], bpm_l[m])]
        G.strip(pts, (0.40, 0.75, 0.95, 0.9), width=1.4 * ui)
    else:
        G.segs([(X0, gy + TMP / 2), (X1, gy + TMP / 2)], (0.40, 0.75, 0.95, 0.9), width=1.4 * ui)
    if not (b.get('mode') == 'MAP' and tmap):
        G.text(X0 + 6 * ui, gy + 3 * ui, transport.fmt_bpm(scene), 8, (0.55, 0.82, 0.98, 1.0))
    add(area_key, X0, gy, X1, gy + TMP, 'tempo_lane')
    gy += TMP
    G.rect(0, gy, G.w, gy + CHD, (0.19, 0.19, 0.198, 1.0))
    G.text(10 * ui, gy + 4 * ui, 'Chord', 8, TH['dim'])
    chords_lit = bool(scene.get('mx_chord_colors', False))
    if chords_lit:
        G.text(52 * ui, gy + 4 * ui, '· colours', 8, AUTO_COLOR + (0.9,))
    if span / bar_len <= 80:
        for ch in D.chords:
            if ch['end'] < t0 or ch['start'] > t1 or ch['chord'] == 'N':
                continue
            a, e = xt(max(ch['start'], t0)), xt(min(ch['end'], t1))
            if e - a < 6 * ui:
                continue
            cc = (0.30, 0.27, 0.40, 1.0)
            if chords_lit:                # Chord Colours on: each chord in the colour it gives the picture
                from . import scenes
                rgb = scenes.chord_rgb(ch['chord'])
                if rgb is not None:
                    cc = tuple(min(1.0, x ** (1 / 2.2)) * 0.8 for x in rgb) + (1.0,)
            G.rrect(a + 1, gy + 2 * ui, e - 1, gy + CHD - 2 * ui, 2 * ui, cc)
            G.text_fit(a + 4 * ui, gy + 4.5 * ui, ch['chord'], 8, (0.92, 0.88, 1.0, 1.0) if not chords_lit else
                       (0.04, 0.04, 0.05, 1.0), e - a - 8 * ui)
    add(area_key, X0, gy, X1, gy + CHD, 'chord_lane')
    gy += CHD
    if FEELH:
        _feel_lane(G, D, scene, area_key, gy, FEELH, X0, X1, xt, t0, t1, ui)
        gy += FEELH
    G.rect(0, gy, G.w, gy + ARR, (0.205, 0.205, 0.212, 1.0))
    G.text(10 * ui, gy + 6 * ui, 'Arrangement', 8, TH['dim'])
    drag = DRAG.get(area_key) or {}
    sel_sec = scene.get('mx_sel_section', -1)
    for i, s_ in enumerate(D.sections):
        st0, st1 = s_['start'], s_['end']
        if drag.get('kind') == 'section_edge':
            if i == drag['index']:
                st0 = drag['t']
            elif i == drag['index'] - 1:
                st1 = drag['t']
        a, e = max(st0, t0), min(st1, t1)
        if e <= a:
            continue
        col = av.SECTION_COLORS.get(s_['label'], (0.4, 0.4, 0.45))
        xa, xe = xt(a), xt(e)
        G.rrect(xa + 1, gy + 2 * ui, xe - 1, gy + ARR - 2 * ui, 3 * ui, col + (0.95,))
        if i == sel_sec:
            G.rrect_line(xa + 1, gy + 2 * ui, xe - 1, gy + ARR - 2 * ui, 3 * ui, (1, 1, 1, 0.9), 1.5)
        lab = s_['label'].upper() if s_['label'] == 'Drop' else s_['label']
        G.text_fit(xa + 6 * ui, gy + 6 * ui, lab, 9, (1, 1, 1, 0.95), xe - xa - 10 * ui)
        add(area_key, xa, gy, xe, gy + ARR, 'section', index=i)
        if i > 0 and t0 <= st0 <= t1:
            add(area_key, xt(st0) - 4 * ui, gy, xt(st0) + 4 * ui, gy + ARR, 'section_edge', index=i)
    gy += ARR
    # ruler
    G.rect(0, gy, G.w, G.h, TH['ruler'])
    G.segs([(0, gy), (G.w, gy)], (0, 0, 0, 0.8))
    ticks = []
    every = 1 if span / bar_len <= 16 else 4 if span / bar_len <= 64 else 16
    bars_l = getattr(D, 'bars', None)
    if bars_l:                                  # the song's bars (a tempo map's 5/4 and 7/8 bars included)
        for f, k in bars_l:
            t = f / D.fps
            if t < t0 or t > t1:
                continue
            x = xt(t)
            ticks += [(x, gy), (x, gy + 9 * ui)]
            bar_n = k + 1
            if (bar_n - 1) % every == 0:
                G.text(x + 3 * ui, gy + 3 * ui, str(bar_n), 9, TH['text'])
        if span / bar_len <= 24:
            bf = getattr(D, 'bar_frames', set())
            for f, k in D.beats:
                t = f / D.fps
                if t0 <= t <= t1 and f not in bf:
                    x = xt(t)
                    ticks += [(x, gy), (x, gy + 4 * ui)]
    else:
        for f, k in D.beats:
            t = f / D.fps
            if t < t0 or t > t1:
                continue
            x = xt(t)
            if k % q == 0:
                ticks += [(x, gy), (x, gy + 9 * ui)]
                bar_n = k // q + 1
                if (bar_n - 1) % every == 0:
                    G.text(x + 3 * ui, gy + 3 * ui, str(bar_n), 9, TH['text'])
            elif span / bar_len <= 24:
                ticks += [(x, gy), (x, gy + 4 * ui)]
    G.segs(ticks, TH['dim'])
    G.text(10 * ui, gy + 7 * ui, '%s  ·  %s' % (transport.fmt_bpm(scene) + ' BPM', transport.signature(scene)), 9,
           TH['dim'])      # (with a tempo map: the tempo and signature at the playhead)
    add(area_key, X0, gy, X1, G.h, 'ruler', ymid=gy + RUL * 0.5)
    # Logic's + over the track headers: a new audio track (choose files)
    button(G, area_key, X0 - 30 * ui, gy + 3 * ui, X0 - 8 * ui, G.h - 3 * ui, '+', 'add_track', size=11)
    # playhead
    if t0 <= now <= t1:
        x = xt(now)
        G.segs([(x, 0), (x, G.h)], (1, 1, 1, 0.92), width=1.4 * ui)
        G.tri((x - 6 * ui, G.h), (x + 6 * ui, G.h), (x, G.h - 8 * ui), (1, 1, 1, 0.95))
    if hasattr(scene, 'mixxer_shots'):
        _camera_hover(G, scene, area_key, X0, ui)
    draw_hint(G, area_key, G.w - 8 * ui, 13 * ui, align='RIGHT', maxw=G.w - X0 - 30 * ui)
    logicfx.draw_window(G, D, scene, area_key, is_mixer=False)


def _muted_col(col):
    return tuple(0.55 * x + 0.45 * 0.5 for x in col[:3])


def _wave_pts(xs, mins, maxs, mid, amp):
    pts = np.empty((len(xs) * 2, 2), np.float32)
    pts[0::2, 0] = xs
    pts[1::2, 0] = xs
    pts[0::2, 1] = mid + np.clip(mins, -1.2, 1.2) * amp
    pts[1::2, 1] = mid + np.clip(maxs, -1.2, 1.2) * amp
    return pts


def _lane_region(c, ln, y0, y1):
    """A song track's region: its stem's waveform, the hits detected in it, its automation and send curves."""
    G, D, tree, ui = c.G, c.D, c.tree, c.G.ui
    lh = y1 - y0
    col = lane_color(c.scene, ln)
    rs, re_ = max(c.t0, 0.0), min(c.t1, D.dur)
    if re_ <= rs:
        return
    rx0, rx1 = c.xt(rs), c.xt(re_)
    is_sel = ln == c.sel
    st_ = c.strips.get(ln)
    if st_ is not None and st_.mute:      # muted (or silenced by a solo): Logic greys the regions
        col = _muted_col(col)
    body = shade(col, 0.62 if is_sel else 0.5)
    G.rrect(rx0, y0 + 2 * ui, rx1, y1 - 2 * ui, 3 * ui, body)
    G.rrect(rx0, y1 - 15 * ui, rx1, y1 - 2 * ui, 3 * ui, shade(col, 0.85))
    G.text_fit(max(rx0, c.X0) + 5 * ui, y1 - 12 * ui, stem_title(ln), 9, (0.05, 0.05, 0.06, 1.0),
               max(0, rx1 - max(rx0, c.X0) - 10 * ui))
    add(c.ak, rx0, y0, rx1, y1, 'seek', lane=ln)
    ev = av._envelope(D, ln, c.t0, c.t1, c.px)
    if ev is not None and lh > 22 * ui:
        mins, maxs = ev
        g = 1.0 if (tree is not None and tree.mx_norm) else D.gain(ln)
        mid = (y0 + 2 * ui + y1 - 15 * ui) / 2
        amp = (lh - 19 * ui) / 2 * 0.95 * g
        xs = c.X0 + np.arange(c.px) + 0.5
        ok = (xs >= rx0) & (xs <= rx1)
        G.segs(_wave_pts(xs[ok], mins[ok], maxs[ok], mid, amp), (0.04, 0.04, 0.05, 0.72))
    if tree is None or tree.mx_hits:
        for hk in D.lane_hits(ln):
            fr, st_h = D.hits[hk]
            t = fr / D.fps
            m = (t >= c.t0) & (t <= c.t1)
            hc = av.HIT_COLORS.get(hk, (1, 1, 1))
            row = {'kick': 0, 'snare': 1, 'hats': 2}.get(hk, 0) if ln == 'drums' or ln == 'mix' else 0
            yb = y0 + 3 * ui + row * 6 * ui
            pts = []
            for tt, s_ in zip(t[m], st_h[m]):
                x = c.xt(tt)
                pts += [(x, yb), (x, yb + (3 + 6 * float(s_)) * ui)]
            G.segs(pts, hc + (0.95,), width=1.6 * ui)
    paths = lane_auto_paths(c.scene, ln, c.autos)
    if paths:
        draw_automation(G, c.scene, c.autos, paths, y0 + 3 * ui, y1 - 17 * ui, c.xt, c.t0, c.t1, D.fps, is_sel)
    if tree is not None and tree.mx_curves:
        for ck in ((ln,) if ln in D.chans else ()) + ((ln + '_gate',) if ln + '_gate' in D.chans else ()):
            vv = D.chans[ck]
            f0, f1 = max(0, int(c.t0 * D.fps)), min(len(vv) - 1, int(c.t1 * D.fps) + 1)
            if f1 > f0:
                G.strip([(c.xt(f / D.fps), y0 + 3 * ui + float(vv[f]) * (lh - 20 * ui)) for f in range(f0, f1 + 1)],
                        (1, 1, 1, 0.6), width=1.4 * ui)


def _folder_region(c, y0, y1):
    """The folder's region: the song, with its tracks drawn small inside (like Logic's Track Stack region)."""
    from . import studio, tracks
    G, D, ui = c.G, c.D, c.G.ui
    add(c.ak, c.X0, y0, c.X1, y1, 'folder_lane')
    rs, re_ = max(c.t0, 0.0), min(c.t1, D.dur)
    if re_ <= rs:
        return
    fm, fs = studio.song_flags(c.scene)
    on_air = any(c.heard.get(ln, False) for ln in D.lanes) and not fm
    col = FOLDER_COLOR if on_air else _muted_col(FOLDER_COLOR)
    rx0, rx1 = c.xt(rs), c.xt(re_)
    is_sel = c.sel == FOLDER
    G.rrect(rx0, y0 + 2 * ui, rx1, y1 - 2 * ui, 3 * ui, shade(col, 0.40 if not is_sel else 0.50))
    G.rrect(rx0, y1 - 15 * ui, rx1, y1 - 2 * ui, 3 * ui, shade(col, 0.82))
    n = len(D.lanes)
    G.text_fit(max(rx0, c.X0) + 5 * ui, y1 - 12 * ui, '%s  ·  %d track%s' % (tracks.song_title(c.scene), n,
                                                                                '' if n == 1 else 's'),
               9, (0.05, 0.05, 0.06, 1.0), max(0, rx1 - max(rx0, c.X0) - 10 * ui))
    add(c.ak, rx0, y0, rx1, y1, 'folder_region')
    iy0, iy1 = y0 + 4 * ui, y1 - 17 * ui
    if not n or iy1 - iy0 < 5 * ui:
        return
    hh = (iy1 - iy0) / n
    xs = c.X0 + np.arange(c.px) + 0.5
    ok = (xs >= rx0) & (xs <= rx1)
    norm = c.tree is not None and c.tree.mx_norm
    for j, ln in enumerate(D.lanes):
        ev = av._envelope(D, ln, c.t0, c.t1, c.px)
        if ev is None:
            continue
        mins, maxs = ev
        mid = iy1 - (j + 0.5) * hh
        amp = hh * 0.5 * (1.0 if norm else D.gain(ln))
        lc = lane_color(c.scene, ln)
        G.segs(_wave_pts(xs[ok], mins[ok], maxs[ok], mid, amp), shade(lc, 1.05, 0.85 if c.heard.get(ln, True)
                                                                        else 0.25))


def _folder_header(c, y0, y1, num):
    from . import studio, tracks
    G, ui, ak, X0 = c.G, c.G.ui, c.ak, c.X0
    is_sel = c.sel == FOLDER
    open_ = tracks.folder_open(c.scene)
    fm, fs = studio.song_flags(c.scene)
    G.rect(0, y0 + 1, X0 - 1, y1 - 1, TH['head_sel'] if is_sel else (0.218, 0.222, 0.238, 1.0))
    G.rect(0, y0 + 1, 4 * ui, y1 - 1, FOLDER_COLOR + (1.0,))
    add(ak, 0, y0, X0, y1, 'track', lane=FOLDER)
    G.text(10 * ui, y1 - 17 * ui, '%d' % num, 9, TH['dim'])
    ty = y1 - 13 * ui
    tx = 26 * ui
    s = 4.2 * ui
    if open_:
        G.tri((tx - s, ty + s * 0.55), (tx + s, ty + s * 0.55), (tx, ty - s * 0.85), TH['text'])
    else:
        G.tri((tx - s * 0.55, ty + s), (tx - s * 0.55, ty - s), (tx + s * 0.85, ty), TH['text'])
    add(ak, tx - 9 * ui, ty - 9 * ui, tx + 9 * ui, ty + 9 * ui, 'folder_toggle')
    fx0 = 36 * ui
    fc = shade(FOLDER_COLOR, 0.95)
    G.rrect(fx0, ty - 5 * ui, fx0 + 14 * ui, ty + 4 * ui, 1.5 * ui, fc)
    G.rrect(fx0, ty + 2 * ui, fx0 + 6 * ui, ty + 6 * ui, 1.0 * ui, fc)
    G.text_fit(fx0 + 19 * ui, y1 - 17 * ui, tracks.song_title(c.scene), 11, TH['text'], X0 - fx0 - 19 * ui - 50 * ui)
    bx = X0 - 46 * ui
    button(G, ak, bx, y1 - 22 * ui, bx + 19 * ui, y1 - 6 * ui, 'M', 'song_mute', on=fm, on_color=TH['mute'], size=8)
    button(G, ak, bx + 22 * ui, y1 - 22 * ui, bx + 41 * ui, y1 - 6 * ui, 'S', 'song_solo', on=fs,
           on_color=TH['solo'], size=8)
    if y1 - y0 >= 44 * ui:
        sx0, sx1 = 28 * ui, X0 - 52 * ui
        sy = y0 + 13 * ui
        G.rect(sx0, sy - 1.5 * ui, sx1, sy + 1.5 * ui, TH['dark'])
        p = db_to_pos(lin_to_db(tracks.folder_volume(c.scene)))
        dg = DRAG.get(ak) or {}
        if dg.get('kind') == 'hvol' and dg.get('lane') == FOLDER:
            p = dg['pos']
        kx = sx0 + p * (sx1 - sx0)
        G.rect(sx0, sy - 1.5 * ui, kx, sy + 1.5 * ui, shade(FOLDER_COLOR, 0.9))
        G.circle(kx, sy, 5 * ui, TH['text'])
        add(ak, sx0 - 6 * ui, sy - 7 * ui, sx1 + 6 * ui, sy + 7 * ui, 'hvol', lane=FOLDER, x0=sx0, x1=sx1)
        meter_h(G, X0 - 46 * ui, sy - 3 * ui, X0 - 6 * ui, sy + 3 * ui, lin_to_db(folder_level(c.D, c.now, c.scene)),
                dim=fm)


def _lane_header(c, ln, y0, y1, num):
    """A song track's header, inside the folder (indented, the folder's colour at the left edge). With Split
    Drums the Drums track opens and closes like a folder and its drum pieces sit under it, indented once more."""
    from . import tracks
    G, ui, ak, X0 = c.G, c.G.ui, c.ak, c.X0
    col = lane_color(c.scene, ln)
    st = c.strips.get(ln)
    is_sel = ln == c.sel
    pieces = getattr(c.D, 'pieces', ())
    piece = ln in pieces
    ind = 9 * ui if piece else 0.0
    G.rect(0, y0 + 1, X0 - 1, y1 - 1, TH['head_sel'] if is_sel else TH['head'])
    G.rect(0, y0 + 1, 3 * ui, y1 - 1, shade(FOLDER_COLOR, 0.7))
    if piece:
        G.rect(7 * ui, y0 + 1, 9 * ui, y1 - 1, lane_color(c.scene, 'drums') + (0.75,))
    G.rect(7 * ui + ind, y0 + 1, 10 * ui + ind, y1 - 1, col + (1.0,))
    add(ak, 0, y0, X0, y1, 'track', lane=ln)
    G.text(15 * ui + ind, y1 - 17 * ui, '%d' % num, 9, TH['dim'])
    tx0 = 33 * ui + ind
    if ln == 'drums' and pieces:
        ty = y1 - 13 * ui
        tx = 33 * ui
        s_ = 3.8 * ui
        if tracks.drums_open(c.scene):
            G.tri((tx - s_, ty + s_ * 0.55), (tx + s_, ty + s_ * 0.55), (tx, ty - s_ * 0.85), TH['text'])
        else:
            G.tri((tx - s_ * 0.55, ty + s_), (tx - s_ * 0.55, ty - s_), (tx + s_ * 0.85, ty), TH['text'])
        add(ak, tx - 8 * ui, ty - 8 * ui, tx + 8 * ui, ty + 8 * ui, 'drums_toggle')
        tx0 = 43 * ui
    G.text_fit(tx0, y1 - 17 * ui, stem_title(ln), 11, TH['text'], X0 - 62 * ui - tx0)
    if st is None:
        return
    bx = X0 - 46 * ui
    button(G, ak, bx, y1 - 22 * ui, bx + 19 * ui, y1 - 6 * ui, 'M', 'mute', on=own_mute(st, c.solo),
           on_color=TH['mute'], size=8, lane=ln)
    if not c.heard.get(ln, True) and not own_mute(st, c.solo):
        G.rrect_line(bx, y1 - 22 * ui, bx + 19 * ui, y1 - 6 * ui, 3 * ui, TH['mute'][:3] + (0.8,), 1.2 * ui)
    if lane_auto_paths(c.scene, ln, c.autos):
        G.rrect(bx - 18 * ui, y1 - 21 * ui, bx - 4 * ui, y1 - 7 * ui, 2 * ui, AUTO_COLOR + (0.9,))
        G.text(bx - 11 * ui, y1 - 14 * ui, 'A', 7.5, (0.08, 0.08, 0.08, 1.0), align='CENTER', vcenter=True)
    button(G, ak, bx + 22 * ui, y1 - 22 * ui, bx + 41 * ui, y1 - 6 * ui, 'S', 'solo',
           on=bool(st.get('mx_solo')), on_color=TH['solo'], size=8, lane=ln)
    _header_volume(c, ln, st, col, y0, y1, 33 * ui + ind)


def _header_volume(c, ln, st, col, y0, y1, sx0):
    G, ui, ak, X0 = c.G, c.G.ui, c.ak, c.X0
    if y1 - y0 < 44 * ui:
        return
    sx1 = X0 - 52 * ui
    sy = y0 + 13 * ui
    G.rect(sx0, sy - 1.5 * ui, sx1, sy + 1.5 * ui, TH['dark'])
    p = db_to_pos(lin_to_db(float(st.volume)))
    dg = DRAG.get(ak) or {}
    if dg.get('lane') == ln and dg.get('kind') == 'hvol':
        p = dg['pos']
    kx = sx0 + p * (sx1 - sx0)
    G.rect(sx0, sy - 1.5 * ui, kx, sy + 1.5 * ui, shade(col, 0.9))
    G.circle(kx, sy, 5 * ui, TH['text'])
    add(ak, sx0 - 6 * ui, sy - 7 * ui, sx1 + 6 * ui, sy + 7 * ui, 'hvol', lane=ln, x0=sx0, x1=sx1)
    lv, _, muted = strip_level(c.D, ln, c.now, st)
    meter_h(G, X0 - 46 * ui, sy - 3 * ui, X0 - 6 * ui, sy + 3 * ui, lin_to_db(lv), dim=muted)


def _aud_header(c, key, y0, y1, num):
    """An audio track you added: number, name, M / S, volume, meter."""
    from . import tracks
    G, ui, ak, X0 = c.G, c.G.ui, c.ak, c.X0
    col = tracks.color(c.scene, key)
    st = c.strips.get(key)
    is_sel = key == c.sel
    G.rect(0, y0 + 1, X0 - 1, y1 - 1, TH['head_sel'] if is_sel else TH['head'])
    G.rect(0, y0 + 1, 4 * ui, y1 - 1, col + (1.0,))
    add(ak, 0, y0, X0, y1, 'track', lane=key)
    G.text(10 * ui, y1 - 17 * ui, '%d' % num, 9, TH['dim'])
    # Logic's audio track icon: a small waveform
    ix, iy = 30 * ui, y1 - 13 * ui
    pts = []
    for k, h in enumerate((1.5, 3.5, 5.0, 2.5, 4.0, 1.5)):
        pts += [(ix + k * 2.2 * ui, iy - h * ui), (ix + k * 2.2 * ui, iy + h * ui)]
    G.segs(pts, shade(col, 1.1), width=1.2 * ui)
    G.text_fit(46 * ui, y1 - 17 * ui, tracks.title(c.scene, key), 11, TH['text'], X0 - 46 * ui - 52 * ui)
    if st is None:
        return
    bx = X0 - 46 * ui
    button(G, ak, bx, y1 - 22 * ui, bx + 19 * ui, y1 - 6 * ui, 'M', 'mute', on=own_mute(st, c.solo),
           on_color=TH['mute'], size=8, lane=key)
    if not c.heard.get(key, True) and not own_mute(st, c.solo):
        G.rrect_line(bx, y1 - 22 * ui, bx + 19 * ui, y1 - 6 * ui, 3 * ui, TH['mute'][:3] + (0.8,), 1.2 * ui)
    button(G, ak, bx + 22 * ui, y1 - 22 * ui, bx + 41 * ui, y1 - 6 * ui, 'S', 'solo',
           on=bool(st.get('mx_solo')), on_color=TH['solo'], size=8, lane=key)
    _header_volume(c, key, st, col, y0, y1, 28 * ui)


def _aud_lane(c, key, y0, y1):
    """An audio track's lane: its regions (drag to move, Option-drag to copy, drag onto another track or below
    the tracks to move it there)."""
    from . import tracks
    add(c.ak, c.X0, y0, c.X1, y1, 'aud_lane', key=key)
    col = tracks.color(c.scene, key)
    st = c.strips.get(key)
    muted = st is not None and st.mute
    selr = c.scene.get('mx_sel_region', '')
    dg = DRAG.get(c.ak) or {}
    for s in tracks.regions(c.scene, key):
        moving = dg.get('kind') == 'reg_move' and dg.get('name') == s.name and dg.get('moved') and not dg.get('dup')
        a, b = tracks.region_time(c.scene, s)
        _draw_region(c, s, a, b, y0, y1, col, muted, s.name == selr, ghost=moving)


def _draw_region(c, s, a, b, y0, y1, col, muted, selected, ghost=False, zone=True):
    from . import tracks
    G, ui = c.G, c.G.ui
    if b < c.t0 or a > c.t1:
        return
    rx0, rx1 = c.xt(max(a, c.t0)), c.xt(min(b, c.t1))
    rx1 = max(rx1, rx0 + 3 * ui)
    if muted:
        col = _muted_col(col)
    al = 0.35 if ghost else 1.0
    G.rrect(rx0, y0 + 2 * ui, rx1, y1 - 2 * ui, 3 * ui, shade(col, 0.66 if selected else 0.52, al))
    G.rrect(rx0, y1 - 15 * ui, rx1, y1 - 2 * ui, 3 * ui, shade(col, 0.9, al))
    G.text_fit(rx0 + 5 * ui, y1 - 12 * ui, s.name, 8.5, (0.05, 0.05, 0.06, al), max(0, rx1 - rx0 - 10 * ui))
    env = tracks.file_env(tracks.strip_path(s))
    xa, xb = int(max(rx0, c.X0)), int(min(rx1, c.X1))
    n = xb - xa
    if env is not None and n > 1 and y1 - y0 > 22 * ui:
        w = max(c.X1 - c.X0, 1)
        ta = c.t0 + (xa - c.X0) / w * c.span
        tb = c.t0 + (xb - c.X0) / w * c.span
        off = tracks.region_offset(c.scene, s)
        mins, maxs = tracks.env_cols(env, ta - a + off, tb - a + off, n)
        mid = (y0 + 2 * ui + y1 - 15 * ui) / 2
        amp = (y1 - y0 - 19 * ui) / 2 * 0.95
        G.segs(_wave_pts(xa + np.arange(n) + 0.5, mins, maxs, mid, amp), (0.04, 0.04, 0.05, 0.75 * al))
    if selected and not ghost:
        G.rrect_line(rx0, y0 + 2 * ui, rx1, y1 - 2 * ui, 3 * ui, (1, 1, 1, 0.9), 1.5)
    if zone and not ghost:
        add(c.ak, rx0, y0, rx1, y1, 'aud_region', name=s.name, key=s.get('mx_track', ''))


def _region_drag_ghost(c, geo, ye1):
    """A region being dragged: drawn where it will land (its track, or a new track under the others)."""
    from . import tracks
    dg = DRAG.get(c.ak) or {}
    if dg.get('kind') != 'reg_move' or not dg.get('moved'):
        return
    s = tracks.strip_named(c.scene, dg['name'])
    if s is None:
        return
    a, b = tracks.region_time(c.scene, s)
    na = dg['t_new']
    tgt = dg.get('target') or dg['key']
    row = next(((y0, y1) for y0, y1, kind, key in geo if kind == 'aud' and key == tgt), None)
    if row is None:                 # a new track: the first slot under the tracks
        row = (ye1 - c.lh, ye1)
    col = tracks.color(c.scene, dg['key']) if tgt == '__new__' else tracks.color(c.scene, tgt)
    _draw_region(c, s, na, na + (b - a), row[0], row[1], col, False, True, zone=False)
    G, ui = c.G, c.G.ui
    G.rrect_line(c.xt(max(na, c.t0)), row[0] + 2 * ui, c.xt(min(na + b - a, c.t1)), row[1] - 2 * ui, 3 * ui,
                 (1, 1, 1, 0.95), 1.5)
    bar, beat, div, _ = transport.position(c.scene, na)
    G.text(c.xt(max(na, c.t0)) + 4 * ui, row[0] + 5 * ui, '%s%d %d %d' % ('Copy  ' if dg.get('dup') else '', bar, beat,
                                                                          div), 8, (1, 1, 1, 0.9))


def _empty_area(c, y0, y1):
    G, ui = c.G, c.G.ui
    add(c.ak, c.X0, y0, c.X1, y1, 'empty_lane')
    if y1 - y0 > 30 * ui:
        G.text(c.X0 + 12 * ui, y1 - 22 * ui, 'Drag audio files here from the Finder: each one becomes a new audio '
               'track, at the beat you drop it on', 8.5, (0.62, 0.62, 0.65, 0.55))


def _empty_header(c, y0, y1):
    G, ui = c.G, c.G.ui
    G.rect(0, y0, c.X0, y1, (0.185, 0.185, 0.193, 1.0))
    if y1 - y0 > 30 * ui:
        button(G, c.ak, 10 * ui, y1 - 26 * ui, min(c.X0 - 10 * ui, 140 * ui), y1 - 8 * ui, '+  New Audio Track',
               'add_track', size=8)


def _scrollbars(c, v):
    """Logic's thin scroll bars: along the song (bottom) and through the tracks (right edge)."""
    G, ui, ak = c.G, c.G.ui, c.ak
    hz = HOVER_Z.get(ak)
    lo, hi = min(0.0, c.t0), max(c.D.dur, c.t1)
    hx0, hx1 = c.X0 + 6 * ui, c.X1 - 14 * ui
    if hx1 - hx0 > 40 * ui and hi > lo:
        a = hx0 + (c.t0 - lo) / (hi - lo) * (hx1 - hx0)
        b = hx0 + (c.t1 - lo) / (hi - lo) * (hx1 - hx0)
        b = max(b, a + 16 * ui)
        on = hz is not None and hz.kind == 'hscroll' or (DRAG.get(ak) or {}).get('kind') == 'hscroll'
        G.rrect(hx0, 2 * ui, hx1, 8 * ui, 3 * ui, (1, 1, 1, 0.045))
        G.rrect(a, 2 * ui, b, 8 * ui, 3 * ui, (1, 1, 1, 0.42 if on else 0.22))
        add(ak, hx0, 0, hx1, 10 * ui, 'hscroll', x0=hx0, x1=hx1, lo=lo, hi=hi, a=a, b=b)
    ch, avh = v.get('content_h', 0.0), v.get('avail_h', 1.0)
    if ch > avh + 1:
        vy0, vy1 = 12 * ui, c.top - 4 * ui
        f0 = v['vy'] / ch
        f1 = min(1.0, (v['vy'] + avh) / ch)
        ta = vy1 - f0 * (vy1 - vy0)
        tb = vy1 - f1 * (vy1 - vy0)
        tb = min(tb, ta - 16 * ui)
        on = hz is not None and hz.kind == 'vscroll' or (DRAG.get(ak) or {}).get('kind') == 'vscroll'
        x0, x1 = G.w - 9 * ui, G.w - 3 * ui
        G.rrect(x0, vy0, x1, vy1, 3 * ui, (1, 1, 1, 0.045))
        G.rrect(x0, tb, x1, ta, 3 * ui, (1, 1, 1, 0.42 if on else 0.22))
        add(ak, x0 - 3 * ui, vy0, G.w, vy1, 'vscroll', y0=vy0, y1=vy1, a=ta, b=tb)


def draw_automation(G, scene, autos, paths, y0, y1, xt, t0, t1, fps, is_sel):
    """Logic-style automation lines over a track's region: the keyframed send gains (0..2 over the lane height,
    1.0 in the middle) and the volume, with the keyframes as dots."""
    ui = G.ui
    st_f = transport.start_frame(scene)
    n = max(2, int((xt(t1) - xt(t0)) / (3 * ui)))
    for k, p in enumerate(paths):
        fc = autos.get(p)
        if fc is None:
            continue
        is_vol = p.endswith('.volume')
        top = 2.0 if not is_vol else 2.0
        pts = []
        for j in range(n + 1):
            t = t0 + (t1 - t0) * j / n
            v = fc.evaluate(st_f + t * fps)
            pts.append((xt(t), y0 + max(0.0, min(1.0, v / top)) * (y1 - y0)))
        a = 0.95 if is_sel else 0.55
        col = (AUTO_COLOR if not is_vol else (0.55, 0.85, 1.0))
        G.strip(pts, col + (a,), width=(1.8 if is_sel else 1.2) * ui)
        if is_sel:
            for kp in fc.keyframe_points:
                t = (kp.co[0] - st_f) / fps
                if t0 <= t <= t1:
                    G.circle(xt(t), y0 + max(0.0, min(1.0, kp.co[1] / top)) * (y1 - y0), 2.6 * ui, col + (1.0,),
                             segs=10)
            lab = p[2:-7] if p.startswith('["') else 'volume'
            G.text(xt(t0) + 6 * ui if t0 > 0 else xt(0) + 6 * ui, y0 + 2 * ui + k * 10 * ui, lab, 7.5, col + (0.9,))


# ------------------------------------------------------------------------------------ mixer
LABELS_COL = [('setting', 'Setting'), ('eq', 'EQ'), ('afx', 'Audio FX'), ('fx', 'Visual FX'), ('sends', 'Sends'),
              ('react', 'React'), ('db', 'dB')]


def mixer_lanes(D, strips, scene=None):
    """The Mixer's channel strips, left to right: the song's folder (and its tracks while it is open), the SFX
    track, your audio tracks (then the Visuals aux and the Stereo Out)."""
    from . import tracks
    sc = scene if scene is not None else bpy.context.scene
    out = [FOLDER]
    if tracks.folder_open(sc):
        pieces = set(getattr(D, 'pieces', ()))
        drums_open = tracks.drums_open(sc)
        out += [ln for ln in D.lanes if ln not in pieces or drums_open]
    if 'sfx' in strips:
        out.append('sfx')
    out += [t['key'] for t in tracks.user_tracks(sc) if t['key'] in strips]
    return out


def draw_mixer(G, D, tree, scene, area_key):
    from . import fx, logicfx, studio
    ui = G.ui
    begin(area_key)
    now = av._now(scene, D)
    G.rect(0, 0, G.w, G.h, (0.15, 0.15, 0.157, 1.0))
    strips = av._strips(scene)
    lanes = mixer_lanes(D, strips, scene)
    n = len(lanes) + 2          # + Visuals aux + Stereo Out
    LABW = 60 * ui
    SW = max(70 * ui, min(92 * ui, (G.w - 12 * ui) / max(n, 1)))
    labels = G.w - 12 * ui - n * SW > LABW + 24 * ui
    sel = selected_track(scene)
    H = G.h
    na, nv = logicfx.rows_for([ln for ln in lanes if ln != FOLDER] + ['master', 'song'])
    # which optional blocks fit (fixed: name, M/S, values, fader >= 80)
    fixed = (18 + 20 + 16 + 84) * ui
    avail = H - fixed - 10 * ui
    lab = 0 if labels else 11
    blocks = []
    for name, need in (('setting', 18), ('afx', lab + 15 * na + 2), ('fx', lab + 15 * nv + 2),
                       ('sends', lab + 4 * 15 + 1), ('react', 34), ('eq', 34)):
        if avail >= need * ui:
            blocks.append(name)
            avail -= need * ui
    rows = {'afx': na, 'fx': nv}
    # the strips scroll sideways when they don't fit (two-finger swipe, Shift-wheel, the bar at the bottom)
    x_left = (6 * ui + LABW) if labels else 6 * ui
    total = n * SW + 16 * ui
    room = G.w - x_left - 4 * ui
    v = av.VIEW.setdefault(area_key, {})
    v['strips_w'], v['avail_w'] = total, room
    mxo = max(0.0, min(float(v.get('mx', 0.0)), max(0.0, total - room)))
    v['mx'] = mxo
    x = x_left - mxo
    autos = automation_map(scene)
    solo = solo_on(strips, scene)
    heard = studio.heard_map(scene)
    ys = None
    for ln in lanes:
        if ln == FOLDER:
            y_map = draw_folder_strip(G, D, scene, area_key, x, SW, now, blocks, sel == FOLDER, rows=rows,
                                      labels=labels)
        else:
            y_map = draw_strip(G, D, scene, area_key, x, SW, ln, strips.get(ln), now, blocks, ln == sel,
                               autos=autos, solo=solo, rows=rows, labels=labels, heard=heard)
        ys = ys or y_map
        x += SW
    x += 6 * ui
    draw_aux(G, D, scene, area_key, x, SW, now, blocks, autos=autos, rows=rows)
    x += SW
    draw_master(G, D, scene, area_key, x, SW, now, blocks, rows=rows, labels=labels)
    x += SW + 10 * ui
    if labels and ys:
        G.rect(0, 0, LABW + 2 * ui, H, (0.135, 0.135, 0.142, 1.0))
        for key, text in LABELS_COL:
            if key in ys:
                G.text(LABW - 2 * ui, ys[key] - 11 * ui, text, 8.5, TH['dim'], align='RIGHT')
        add(area_key, 0, 0, LABW + 2 * ui, H, 'shield')
    if total > room + 1:
        sx0, sx1 = x_left + 4 * ui, G.w - 8 * ui
        a = sx0 + mxo / total * (sx1 - sx0)
        b = max(a + 20 * ui, sx0 + (mxo + room) / total * (sx1 - sx0))
        hz = HOVER_Z.get(area_key)
        on = (hz is not None and hz.kind == 'mscroll') or (DRAG.get(area_key) or {}).get('kind') == 'mscroll'
        G.rrect(sx0, 0, sx1, 4 * ui, 2 * ui, (0.0, 0.0, 0.0, 0.5))
        G.rrect(a, 0, b, 4 * ui, 2 * ui, (1, 1, 1, 0.5 if on else 0.3))
        add(area_key, sx0, 0, sx1, 5 * ui, 'mscroll', x0=sx0, x1=sx1, a=a, b=b)
    st = fx.STATUS
    tx0 = x if x < G.w - 240 * ui else G.w - 240 * ui
    if st.get('busy') or st.get('error'):
        msg = st['text'] if st.get('busy') else 'Audio FX: ' + st['text']
        col = (0.98, 0.85, 0.45, 1.0) if st.get('busy') else (1.0, 0.45, 0.35, 1.0)
        if tx0 < x:
            G.rrect(tx0 - 6 * ui, H - 30 * ui, G.w - 4 * ui, H - 8 * ui, 4 * ui, (0.08, 0.08, 0.085, 0.92))
        G.text_fit(tx0, H - 18 * ui, msg, 8.5, col, max(80 * ui, G.w - tx0 - 10 * ui))
        if st.get('busy'):
            G.rect(tx0, H - 24 * ui, tx0 + max(0.0, G.w - tx0 - 10 * ui) * max(0.03, st.get('progress', 0.0)),
                   H - 22.5 * ui, (0.36, 0.74, 1.0, 1.0))
    if G.w - x > 320 * ui:       # room right of the strips: Quick Help sits there, at the bottom
        draw_hint(G, area_key, G.w - 8 * ui, 8 * ui, align='RIGHT', maxw=G.w - x - 24 * ui, control=False)
    else:
        draw_hint(G, area_key, G.w - 8 * ui, G.h - 24 * ui, align='RIGHT', maxw=max(200 * ui, G.w - 20 * ui),
                  control=False)
    logicfx.draw_window(G, D, scene, area_key)


def draw_folder_strip(G, D, scene, area_key, x, SW, now, blocks, is_sel, rows=None, labels=False):
    """The song's folder as a strip (Logic's Track Stack): its fader moves all of the song's tracks together,
    M / S mute or solo the whole song, React scales all of the song's sends; the arrow opens / closes it."""
    from . import studio, tracks
    ui = G.ui
    H = G.h
    rows = rows or {'afx': 1, 'fx': 1}
    lab = 0 if labels else 11
    x0, x1 = x + 2 * ui, x + SW - 2 * ui
    fm, fs = studio.song_flags(scene)
    open_ = tracks.folder_open(scene)
    G.rect(x0, 2 * ui, x1, H - 2 * ui, TH['strip_sel'] if is_sel else (0.19, 0.193, 0.208, 1.0))
    G.rect(x0, H - 4 * ui, x1, H - 2 * ui, FOLDER_COLOR + (1.0,))
    add(area_key, x0, 2 * ui, x1, H - 2 * ui, 'strip', lane=FOLDER)
    ys = {}
    y = H - 6 * ui
    if 'setting' in blocks:
        ys['setting'] = y
        button(G, area_key, x0 + 4 * ui, y - 15 * ui, x1 - 4 * ui, y, 'Track Stack', 'track', lane=FOLDER, size=8)
        y -= 18 * ui
    if 'eq' in blocks:
        ys['eq'] = y
        ex0, ex1, ey0, ey1 = x0 + 4 * ui, x1 - 4 * ui, y - 30 * ui, y
        G.rrect(ex0, ey0, ex1, ey1, 3 * ui, (0.08, 0.10, 0.12, 1.0))
        k = ((bake.song_cached(scene) or {}).get('key') or {}).get('name', '-')
        G.text_fit((ex0 + ex1) / 2, ey0 + 17 * ui, k, 8, TH['text'], ex1 - ex0 - 6 * ui, align='CENTER')
        G.text_fit((ex0 + ex1) / 2, ey0 + 5 * ui, transport.fmt_bpm(scene) + ' BPM', 7.5, TH['dim'],
                   ex1 - ex0 - 6 * ui, align='CENTER')
        y -= 34 * ui
    for blk in ('afx', 'fx'):
        if blk in blocks:
            ys[blk] = y
            y -= (lab + 15 * rows[blk] + 1) * ui
    if 'sends' in blocks:
        ys['sends'] = y
        if not labels:
            _section_label(G, x0, x1, y - 8 * ui, 'TRACKS')
        yy = y - lab * ui
        lanes = list(D.lanes)
        heard = studio.heard_map(scene)
        for i, ln in enumerate(lanes[:4]):
            c = lane_color(scene, ln)
            sy1, sy0 = yy - i * 15 * ui, yy - i * 15 * ui - 13 * ui
            G.rrect(x0 + 4 * ui, sy0, x1 - 4 * ui, sy1, 2.5 * ui, shade(c, 0.55, 1.0 if heard.get(ln, True) else 0.4))
            G.text_fit(x0 + 7 * ui, sy0 + 3.5 * ui, stem_title(ln) if i < 3 or len(lanes) <= 4 else
                       '+ %d more' % (len(lanes) - 3), 8, TH['text'], x1 - x0 - 14 * ui)
        y -= (lab + 4 * 15 + 1) * ui
    if 'react' in blocks:
        ys['react'] = y
        cx, cy = (x0 + x1) / 2, y - 15 * ui
        ac = ctrl()
        r = float(ac.get('mx_react_folder', 1.0)) if ac is not None else 1.0
        dg = DRAG.get(area_key) or {}
        if dg.get('kind') == 'react' and dg.get('lane') == FOLDER:
            r = dg['value']
        knob(G, cx, cy, 10 * ui, r, 4.0, TH['play'])
        if not labels:
            G.text(x0 + 4 * ui, cy - 3 * ui, 'React', 7, TH['dim'])
        G.text(x1 - 4 * ui, cy - 3 * ui, '%.2f' % r, 7, TH['dim'], align='RIGHT')
        add(area_key, cx - 14 * ui, cy - 14 * ui, cx + 14 * ui, cy + 14 * ui, 'react', lane=FOLDER)
        y -= 34 * ui
    ys['db'] = y
    vol = tracks.folder_volume(scene)
    dg = DRAG.get(area_key) or {}
    if dg.get('kind') == 'fader' and dg.get('lane') == FOLDER:
        vol = dg['vol']
    key = 'mix' if ('mix' in D.env or 'mix' in D.env_eff) else (D.lanes[0] if D.lanes else None)
    rms, pk = D.level_at(key, now) if key else (0.0, 0.0)
    g = (D.gain(key) if key else 1.0) * vol
    lv, pk = rms * g, pk * g
    vy0, vy1 = y - 14 * ui, y
    mid = (x0 + x1) / 2
    G.rrect(x0 + 4 * ui, vy0, mid - 1 * ui, vy1, 2 * ui, TH['dark'])
    G.text((x0 + 4 * ui + mid) / 2, vy0 + 4 * ui, fmt_db(lin_to_db(vol)), 8, TH['text'], align='CENTER')
    add(area_key, x0 + 4 * ui, vy0, mid, vy1, 'vol_value', lane=FOLDER)
    G.rrect(mid + 1 * ui, vy0, x1 - 4 * ui, vy1, 2 * ui, TH['dark'])
    pdb = lin_to_db(pk)
    G.text((mid + x1 - 3 * ui) / 2, vy0 + 4 * ui, fmt_db(pdb), 8, (0.95, 0.35, 0.25, 1.0) if pdb > -0.5 else
           TH['dim'], align='CENTER')
    y = vy0 - 4 * ui
    fy0, fy1 = 40 * ui, y
    fx_ = x0 + (x1 - x0) * 0.40
    for db in (6, 0, -6, -12, -18, -24, -30, -40, -60):
        ty = fy0 + db_to_pos(db) * (fy1 - fy0)
        G.text(x0 + 4 * ui, ty - 3 * ui, ('%d' % abs(db)) if db else '0', 6.5, TH['dim'])
        G.segs([(fx_ - 7 * ui, ty), (fx_ - 4 * ui, ty)], TH['dim'])
    G.rect(fx_ - 1.5 * ui, fy0, fx_ + 1.5 * ui, fy1, TH['dark'])
    cy = fy0 + db_to_pos(lin_to_db(vol)) * (fy1 - fy0)
    G.rrect(fx_ - 9 * ui, cy - 7 * ui, fx_ + 9 * ui, cy + 7 * ui, 2.5 * ui, (0.80, 0.80, 0.82, 1.0))
    G.segs([(fx_ - 8 * ui, cy), (fx_ + 8 * ui, cy)], (0.15, 0.15, 0.15, 1.0))
    add(area_key, fx_ - 12 * ui, fy0 - 4 * ui, fx_ + 12 * ui, fy1 + 4 * ui, 'fader', lane=FOLDER, y0=fy0, y1=fy1)
    mx0 = x0 + (x1 - x0) * 0.66
    meter_v(G, mx0, fy0, mx0 + 6 * ui, fy1, lin_to_db(lv), pdb, dim=fm)
    meter_v(G, mx0 + 8 * ui, fy0, mx0 + 14 * ui, fy1, lin_to_db(lv * 0.97), pdb, dim=fm)
    by0, by1 = 22 * ui, 37 * ui
    button(G, area_key, x0 + 6 * ui, by0, mid - 2 * ui, by1, 'M', 'song_mute', on=fm, on_color=TH['mute'], size=8)
    button(G, area_key, mid + 2 * ui, by0, x1 - 6 * ui, by1, 'S', 'song_solo', on=fs, on_color=TH['solo'], size=8)
    # name plate with the folder's open / close arrow
    col = FOLDER_COLOR if not fm else _muted_col(FOLDER_COLOR)
    G.rrect(x0 + 3 * ui, 4 * ui, x1 - 3 * ui, 19 * ui, 2.5 * ui, col + (1.0,))
    tx, ty, s = x0 + 11 * ui, 11.5 * ui, 3.6 * ui
    dark = (0.05, 0.05, 0.06, 1.0)
    if open_:
        G.tri((tx - s, ty + s * 0.6), (tx + s, ty + s * 0.6), (tx, ty - s * 0.8), dark)
    else:
        G.tri((tx - s * 0.6, ty + s), (tx - s * 0.6, ty - s), (tx + s * 0.8, ty), dark)
    G.text_fit(x0 + 18 * ui, 8 * ui, tracks.song_title(scene), 9, dark, x1 - x0 - 24 * ui)
    add(area_key, x0 + 3 * ui, 4 * ui, x1 - 3 * ui, 19 * ui, 'track', lane=FOLDER)
    add(area_key, x0 + 3 * ui, 4 * ui, x0 + 19 * ui, 19 * ui, 'folder_toggle')
    return ys


def _section_label(G, x0, x1, y, text):
    G.text(x0 + 4 * G.ui, y, text, 7, TH['dim'])


def draw_strip(G, D, scene, area_key, x, SW, ln, st, now, blocks, is_sel, autos=None, solo=False, rows=None,
               labels=False, heard=None):
    """One channel strip, top to bottom like Logic: setting, EQ, Audio FX, Visual FX, sends, React, dB, fader and
    meter, mute / solo, name. -> the y of each section (for the labels column)."""
    from . import logicfx
    ui = G.ui
    H = G.h
    from . import tracks
    rows = rows or {'afx': 1, 'fx': 1}
    x0, x1 = x + 2 * ui, x + SW - 2 * ui
    col = lane_color(scene, ln)
    on_air = heard.get(ln, True) if heard is not None else True
    in_folder = ln in D.lanes
    G.rect(x0, 2 * ui, x1, H - 2 * ui, TH['strip_sel'] if is_sel else TH['strip'])
    if in_folder:                   # inside the song's folder: its colour along the top, like Logic's stacks
        G.rect(x0, H - 4 * ui, x1, H - 2 * ui, shade(FOLDER_COLOR, 0.75))
    add(area_key, x0, 2 * ui, x1, H - 2 * ui, 'strip', lane=ln)
    ys = {}
    y = H - 6 * ui
    if 'setting' in blocks:
        ys['setting'] = y
        button(G, area_key, x0 + 4 * ui, y - 15 * ui, x1 - 4 * ui, y, stem_title(ln), 'track', lane=ln, size=8)
        y -= 18 * ui
    if 'eq' in blocks:
        ys['eq'] = y
        ex0, ex1, ey0, ey1 = x0 + 4 * ui, x1 - 4 * ui, y - 30 * ui, y
        G.rrect(ex0, ey0, ex1, ey1, 3 * ui, (0.08, 0.10, 0.12, 1.0))
        S = D.specs.get(ln)
        if S is not None and len(S):
            f = min(max(int(now * D.fps), 0), len(S) - 1)
            v = S[f]
            nb = len(v)
            pts = [(ex0 + 2 * ui + (ex1 - ex0 - 4 * ui) * i / max(nb - 1, 1), ey0 + 2 * ui + float(v[i]) *
                    (ey1 - ey0 - 4 * ui) * 0.95) for i in range(nb)]
            G.strip(pts, (0.45, 0.85, 0.95, 0.55), width=1.3 * ui)
        logicfx.eq_thumb(G, area_key, ex0, ey0, ex1, ey1, ln, D, now)
        add(area_key, ex0, ey0, ex1, ey1, 'eq', lane=ln)
        y -= 34 * ui
    if 'afx' in blocks:
        ys['afx'] = y
        if tracks.is_track_lane(ln):        # audio tracks play as they are (Audio FX: the song's tracks, SFX)
            if not labels:
                _section_label(G, x0, x1, y - 8 * ui, 'AUDIO FX')
            yy = y - (0 if labels else 11) * ui
            G.rrect(x0 + 4 * ui, yy - 13 * ui, x1 - 4 * ui, yy, 2.5 * ui, (0.13, 0.13, 0.137, 1.0))
            G.text_fit(x0 + 8 * ui, yy - 9.5 * ui, 'no inserts', 7.5, (0.45, 0.45, 0.47, 1.0), x1 - x0 - 16 * ui)
            add(area_key, x0 + 4 * ui, yy - 13 * ui, x1 - 4 * ui, yy, 'noinsert', lane=ln)
            y -= ((0 if labels else 11) + 15 * rows['afx'] + 1) * ui
        else:
            y = logicfx.draw_audio_slots(G, area_key, x0, x1, y, ln, rows['afx'], label=not labels)
    if 'fx' in blocks:
        ys['fx'] = y
        y = logicfx.draw_visual_slots(G, area_key, x0, x1, y, ln, rows['fx'], label=not labels)
    if 'sends' in blocks:
        ys['sends'] = y
        if not labels:
            _section_label(G, x0, x1, y - 8 * ui, 'SENDS')
            y -= 11 * ui
        chans = channels_of(scene, ln)[:4]
        for ch in chans:
            sy1, sy0 = y, y - 13 * ui
            g = gain(ch)
            v = max(0.0, min(1.0, chan_value(D, ch, now) * g))
            G.rrect(x0 + 4 * ui, sy0, x1 - 20 * ui, sy1, 2.5 * ui, shade(TH['send'], 0.75))
            if v > 0.01:
                G.rrect(x0 + 4 * ui, sy0, x0 + 4 * ui + v * (x1 - x0 - 24 * ui), sy1, 2.5 * ui, TH['send'])
            G.text_fit(x0 + 7 * ui, sy0 + 3.5 * ui, ch, 8, TH['text'], x1 - x0 - 30 * ui)
            add(area_key, x0 + 4 * ui, sy0, x1 - 20 * ui, sy1, 'send_name', ch=ch, lane=ln)
            dg = DRAG.get(area_key) or {}
            if dg.get('kind') == 'send' and dg.get('ch') == ch:
                g = dg['value']
            knob(G, x1 - 11 * ui, (sy0 + sy1) / 2, 5.5 * ui, g, 4.0, TH['send'], ring=False)
            if autos and gain_path(ch) in autos:
                G.circle(x1 - 19 * ui, sy1 - 3 * ui, 2.2 * ui, AUTO_COLOR + (1.0,), segs=8)
            add(area_key, x1 - 18 * ui, sy0, x1 - 4 * ui, sy1, 'send', ch=ch, lane=ln)
            y -= 15 * ui
        y -= (4 - len(chans)) * 15 * ui + 1 * ui
    if 'react' in blocks:
        ys['react'] = y
        cx, cy = (x0 + x1) / 2, y - 15 * ui
        r = react(ln)
        dg = DRAG.get(area_key) or {}
        if dg.get('kind') == 'react' and dg.get('lane') == ln:
            r = dg['value']
        knob(G, cx, cy, 10 * ui, r, 4.0, TH['play'])
        if not labels:
            G.text(x0 + 4 * ui, cy - 3 * ui, 'React', 7, TH['dim'])
        G.text(x1 - 4 * ui, cy - 3 * ui, '%.2f' % r, 7, TH['dim'], align='RIGHT')
        add(area_key, cx - 14 * ui, cy - 14 * ui, cx + 14 * ui, cy + 14 * ui, 'react', lane=ln)
        y -= 34 * ui
    ys['db'] = y
    # values: volume dB, peak dB
    vol = float(st.volume) if st is not None else 1.0
    dg = DRAG.get(area_key) or {}
    if dg.get('kind') == 'fader' and dg.get('lane') == ln:
        vol = dg['vol']
    lv, pk, muted = strip_level(D, ln, now, st)
    vy0, vy1 = y - 14 * ui, y
    mid = (x0 + x1) / 2
    G.rrect(x0 + 4 * ui, vy0, mid - 1 * ui, vy1, 2 * ui, TH['dark'])
    G.text((x0 + 4 * ui + mid) / 2, vy0 + 4 * ui, fmt_db(lin_to_db(vol)), 8, TH['text'], align='CENTER')
    add(area_key, x0 + 4 * ui, vy0, mid, vy1, 'vol_value', lane=ln)
    G.rrect(mid + 1 * ui, vy0, x1 - 4 * ui, vy1, 2 * ui, TH['dark'])
    pdb = lin_to_db(pk)
    G.text((mid + x1 - 3 * ui) / 2, vy0 + 4 * ui, fmt_db(pdb), 8,
           (0.95, 0.35, 0.25, 1.0) if pdb > -0.5 else TH['dim'], align='CENTER')
    y = vy0 - 4 * ui
    # fader + meter
    fy0, fy1 = 40 * ui, y
    fx_ = x0 + (x1 - x0) * 0.40
    for db in (6, 0, -6, -12, -18, -24, -30, -40, -60):
        ty = fy0 + db_to_pos(db) * (fy1 - fy0)
        G.text(x0 + 4 * ui, ty - 3 * ui, ('%d' % abs(db)) if db else '0', 6.5, TH['dim'])
        G.segs([(fx_ - 7 * ui, ty), (fx_ - 4 * ui, ty)], TH['dim'])
    G.rect(fx_ - 1.5 * ui, fy0, fx_ + 1.5 * ui, fy1, TH['dark'])
    cy = fy0 + db_to_pos(lin_to_db(vol)) * (fy1 - fy0)
    G.rrect(fx_ - 9 * ui, cy - 7 * ui, fx_ + 9 * ui, cy + 7 * ui, 2.5 * ui, (0.80, 0.80, 0.82, 1.0))
    G.segs([(fx_ - 8 * ui, cy), (fx_ + 8 * ui, cy)], (0.15, 0.15, 0.15, 1.0))
    add(area_key, fx_ - 12 * ui, fy0 - 4 * ui, fx_ + 12 * ui, fy1 + 4 * ui, 'fader', lane=ln, y0=fy0, y1=fy1)
    if st is not None and autos and st.path_from_id('volume') in autos:
        G.circle(fx_ + 13 * ui, fy1 + 1 * ui, 2.4 * ui, (0.55, 0.85, 1.0, 1.0), segs=8)
    mx0 = x0 + (x1 - x0) * 0.66
    meter_v(G, mx0, fy0, mx0 + 6 * ui, fy1, lin_to_db(lv), pdb, dim=muted)
    meter_v(G, mx0 + 8 * ui, fy0, mx0 + 14 * ui, fy1, lin_to_db(lv * 0.97), pdb, dim=muted)
    # M / S  (M lit: you muted it; a blue outline: silenced by a solo or by Mix / Stems)
    by0, by1 = 22 * ui, 37 * ui
    if st is not None:
        um = own_mute(st, solo)
        button(G, area_key, x0 + 6 * ui, by0, mid - 2 * ui, by1, 'M', 'mute', on=um,
               on_color=TH['mute'], size=8, lane=ln)
        if not on_air and not um:
            G.rrect_line(x0 + 6 * ui, by0, mid - 2 * ui, by1, 3 * ui, TH['mute'][:3] + (0.9,), 1.4 * ui)
        button(G, area_key, mid + 2 * ui, by0, x1 - 6 * ui, by1, 'S', 'solo', on=bool(st.get('mx_solo')),
               on_color=TH['solo'], size=8, lane=ln)
    # name
    G.rrect(x0 + 3 * ui, 4 * ui, x1 - 3 * ui, 19 * ui, 2.5 * ui, col + (1.0,) if on_air else
            tuple(0.55 * c + 0.45 * 0.5 for c in col) + (1.0,))
    G.text_fit((x0 + x1) / 2, 8 * ui, stem_title(ln), 9, (0.05, 0.05, 0.06, 1.0), x1 - x0 - 10 * ui,
               align='CENTER')
    add(area_key, x0 + 3 * ui, 4 * ui, x1 - 3 * ui, 19 * ui, 'track', lane=ln)
    return ys


def draw_aux(G, D, scene, area_key, x, SW, now, blocks, autos=None, rows=None):
    """The song's own channels (beat, bar, drop, build, energy, brightness, width) as sends with gain knobs."""
    ui = G.ui
    H = G.h
    x0, x1 = x + 2 * ui, x + SW - 2 * ui
    G.rect(x0, 2 * ui, x1, H - 2 * ui, (0.19, 0.19, 0.205, 1.0))
    G.text((x0 + x1) / 2, H - 16 * ui, 'Visuals', 9, TH['text'], align='CENTER')
    G.text((x0 + x1) / 2, H - 27 * ui, 'song channels', 7, TH['dim'], align='CENTER')
    y = H - 34 * ui
    ac = ctrl()
    taken = set(channels_of(scene, 'mix'))          # the Mix strip already sends these
    names = [n for n in SONG_CHANNELS if ac is not None and n in ac.keys() and n not in taken]
    for ch in names:
        if y < 50 * ui:
            break
        sy1, sy0 = y, y - 14 * ui
        g = gain(ch)
        dg = DRAG.get(area_key) or {}
        if dg.get('kind') == 'send' and dg.get('ch') == ch:
            g = dg['value']
        v = max(0.0, min(1.0, chan_value(D, ch, now) * g * (0.5 if ch == 'feel' else 1.0)))   # (feel: 0..2)
        c = av._accent()[0] if ch in ('drop', 'build', 'energy', 'intensity') else (0.70, 0.74, 0.80)
        G.rrect(x0 + 4 * ui, sy0, x1 - 20 * ui, sy1, 2.5 * ui, (0.14, 0.14, 0.15, 1.0))
        if v > 0.01:
            G.rrect(x0 + 4 * ui, sy0, x0 + 4 * ui + v * (x1 - x0 - 24 * ui), sy1, 2.5 * ui, c + (0.9,))
        G.text_fit(x0 + 7 * ui, sy0 + 4 * ui, ch.replace('_', ' '), 7.5, TH['text'], x1 - x0 - 30 * ui)
        knob(G, x1 - 11 * ui, (sy0 + sy1) / 2, 5.5 * ui, g, 4.0, TH['send'], ring=False)
        if autos and gain_path(ch) in autos:
            G.circle(x1 - 19 * ui, sy1 - 3 * ui, 2.2 * ui, AUTO_COLOR + (1.0,), segs=8)
        add(area_key, x1 - 18 * ui, sy0, x1 - 4 * ui, sy1, 'send', ch=ch, lane='')
        add(area_key, x0 + 4 * ui, sy0, x1 - 20 * ui, sy1, 'send_name', ch=ch, lane='')
        y -= 17 * ui
    nv = (rows or {}).get('fx', 1)
    if 'fx' in blocks and y - (11 + 15 * nv) * ui > 26 * ui:
        from . import logicfx
        logicfx.draw_visual_slots(G, area_key, x0, x1, y - 4 * ui, 'song', nv)
    G.rrect(x0 + 3 * ui, 4 * ui, x1 - 3 * ui, 19 * ui, 2.5 * ui, (0.45, 0.45, 0.50, 1.0))
    G.text((x0 + x1) / 2, 8 * ui, 'Visuals', 9, (0.05, 0.05, 0.06, 1.0), align='CENTER')


def draw_master(G, D, scene, area_key, x, SW, now, blocks, rows=None, labels=False):
    ui = G.ui
    H = G.h
    x0, x1 = x + 2 * ui, x + SW - 2 * ui
    G.rect(x0, 2 * ui, x1, H - 2 * ui, (0.215, 0.215, 0.225, 1.0))
    y = H - 6 * ui
    G.text((x0 + x1) / 2, y - 11 * ui, 'Stereo Out', 9, TH['text'], align='CENTER')
    y -= 20 * ui
    # what you hear: the song (Mix) or the stems summed
    try:
        stems_on = bool(scene.mixxer.stems_audible)
    except Exception:
        stems_on = False
    mid = (x0 + x1) / 2
    button(G, area_key, x0 + 5 * ui, y - 15 * ui, mid - 1 * ui, y, 'Mix', 'monitor', on=not stems_on,
           on_color=(0.70, 0.74, 0.80, 1.0), size=7.5, what='MIX')
    button(G, area_key, mid + 1 * ui, y - 15 * ui, x1 - 5 * ui, y, 'Stems', 'monitor', on=stems_on,
           on_color=(0.70, 0.74, 0.80, 1.0), size=7.5, what='STEMS')
    y -= 20 * ui
    from . import logicfx
    rows = rows or {'afx': 1, 'fx': 1}
    if 'afx' in blocks:
        y = logicfx.draw_audio_slots(G, area_key, x0, x1, y, 'master', rows['afx'])
    if 'fx' in blocks:
        y = logicfx.draw_visual_slots(G, area_key, x0, x1, y, 'master', rows['fx'])
        y -= 4 * ui
    # master react: every channel at once
    ac = ctrl()
    r = float(ac.get('mx_react_master', 1.0)) if ac else 1.0
    dg = DRAG.get(area_key) or {}
    if dg.get('kind') == 'react' and dg.get('lane') == '__all__':
        r = dg['value']
    cx, cy = (x0 + x1) / 2, y - 16 * ui
    knob(G, cx, cy, 11 * ui, r, 4.0, TH['play'])
    G.text((x0 + x1) / 2, cy - 22 * ui, 'React all %.2f' % r, 7, TH['dim'], align='CENTER')
    add(area_key, cx - 15 * ui, cy - 15 * ui, cx + 15 * ui, cy + 15 * ui, 'react', lane='__all__')
    y = cy - 30 * ui
    tx = scene.mixxer_tx
    if y > 150 * ui:
        cy2 = y - 14 * ui
        knob(G, cx, cy2, 9 * ui, tx.click_volume, 2.0, (0.62, 0.45, 0.95, 1.0))
        G.text((x0 + x1) / 2, cy2 - 19 * ui, 'Click %s' % ('on' if tx.click else 'off'), 7, TH['dim'],
               align='CENTER')
        add(area_key, cx - 13 * ui, cy2 - 13 * ui, cx + 13 * ui, cy2 + 13 * ui, 'click_vol')
        y = cy2 - 26 * ui
    vol = float(getattr(scene, 'audio_volume', 1.0))
    if dg.get('kind') == 'fader' and dg.get('lane') == '__master__':
        vol = dg['vol']
    lv, pk = D.level_at('mix', now)
    lv *= vol
    pk *= vol
    vy0, vy1 = y - 14 * ui, y
    G.rrect(x0 + 4 * ui, vy0, x1 - 4 * ui, vy1, 2 * ui, TH['dark'])
    G.text((x0 + x1) / 2, vy0 + 4 * ui, fmt_db(lin_to_db(vol)), 8, TH['text'], align='CENTER')
    fy0, fy1 = 40 * ui, vy0 - 4 * ui
    fx = x0 + (x1 - x0) * 0.40
    for db in (6, 0, -6, -12, -24, -40, -60):
        ty = fy0 + db_to_pos(db) * (fy1 - fy0)
        G.text(x0 + 4 * ui, ty - 3 * ui, ('%d' % abs(db)) if db else '0', 6.5, TH['dim'])
    G.rect(fx - 1.5 * ui, fy0, fx + 1.5 * ui, fy1, TH['dark'])
    cyf = fy0 + db_to_pos(lin_to_db(vol)) * (fy1 - fy0)
    G.rrect(fx - 9 * ui, cyf - 7 * ui, fx + 9 * ui, cyf + 7 * ui, 2.5 * ui, (0.80, 0.80, 0.82, 1.0))
    G.segs([(fx - 8 * ui, cyf), (fx + 8 * ui, cyf)], (0.15, 0.15, 0.15, 1.0))
    if hasattr(scene, 'audio_volume'):
        add(area_key, fx - 12 * ui, fy0 - 4 * ui, fx + 12 * ui, fy1 + 4 * ui, 'fader', lane='__master__', y0=fy0,
            y1=fy1)
    mx0 = x0 + (x1 - x0) * 0.66
    meter_v(G, mx0, fy0, mx0 + 6 * ui, fy1, lin_to_db(lv), lin_to_db(pk))
    meter_v(G, mx0 + 8 * ui, fy0, mx0 + 14 * ui, fy1, lin_to_db(lv * 0.97), lin_to_db(pk))
    G.rrect(x0 + 3 * ui, 4 * ui, x1 - 3 * ui, 19 * ui, 2.5 * ui, (0.60, 0.60, 0.64, 1.0))
    G.text((x0 + x1) / 2, 8 * ui, 'Stereo Out', 9, (0.05, 0.05, 0.06, 1.0), align='CENTER')


# ------------------------------------------------------------------------------------ interaction
MENU = {}      # the zone a context menu was opened on
# a click on these opens a menu: the click operator ends at once
MENU_KINDS = {'fx_add', 'lcd_sig', 'afx_empty', 'afx_menu', 'vfx_menu', 'pw_preset', 'pw_enum', 'pw_ch',
              'pw_color', 'sfx_add', 'sfx_lane', 'add_track', 'tempo_seg', 'feel_section'}
HOVER_MODE = {}                         # area -> the view it shows (Quick Help for the control bar shows in Tracks)


def _redraw(context):
    av.tag_scopes()
    for w in context.window_manager.windows:
        for a in w.screen.areas:
            if a.type in ('PROPERTIES', 'VIEW_3D'):
                a.tag_redraw()


def _undo(msg):
    try:
        bpy.ops.ed.undo_push(message='Mixxer: ' + msg)
    except Exception:
        pass


# ------------------------------------------------------------------------------------ the camera tracks' edits
def cam_swap(context, uid):
    from . import camlines_ui
    return camlines_ui.cam_swap(context, uid)


def cam_speed(context, uid, f):
    from . import camlines_ui
    return camlines_ui.cam_speed(context, uid, f)


def cam_add(context, b, b1=None, line=None):
    from . import camlines_ui
    return camlines_ui.cam_add(context, b, b1=b1, line=line)


def _select_section_camera(sc, i):
    """The camera on section i's first bar becomes the selected one (the section's menu shows it)."""
    try:
        from . import sectioncams as SCM
        spans = SCM._section_spans(sc)
        if 0 <= i < len(spans):
            cam = SCM.block_at(sc, spans[i][1] + SCM.EPS)[1]
            if cam is not None:
                SCM.select(sc, cam.uid)
    except Exception:
        pass


def cam_remove(context, uid):
    from . import camlines_ui
    return camlines_ui.cam_remove(context, [uid])


def select_track(context, ln):
    sc = context.scene
    try:
        sc.mixxer_studio.track = ln
    except Exception:
        return
    chans = channels_of(sc, ln)
    from . import studio
    names = studio.tunable_channels(sc)
    pick = next((c for c in chans if c in names), None)
    if pick:
        try:
            sc.mixxer_studio.channel = pick
        except Exception:
            pass


def _time_x(area_key, x):
    lay = av.LAYOUT.get(area_key)
    if not lay or lay[0] != 'TIME':
        return None
    _, x0, x1, t0, t1 = lay
    return t0 + (min(max(x, x0), x1) - x0) / max(x1 - x0, 1) * (t1 - t0)


def _snap_bar(scene, t):
    """The bar line nearest t (the tempo map's bars)."""
    return transport.time_at_bar(scene, round(transport.bar_position(scene, t)))


def _seek(context, t):
    sc = context.scene
    sc.frame_set(max(sc.frame_start, transport.frame_at(sc, max(0.0, t))))


def press(context, event, area_key, z):
    """Mouse press on zone z. -> a drag state dict (the operator goes modal) or None (done)."""
    sc = context.scene
    k = z.kind
    mx, my = event.mouse_region_x, event.mouse_region_y
    strips = av._strips(sc)
    if k.startswith('lib_'):
        from . import shotlib
        return shotlib.press(context, event, area_key, z)
    if k not in CAM_ZONES and not k.startswith('lt_') and k != 'aud_region' and sc.get('mx_sel_focus'):
        sc['mx_sel_focus'] = ''          # (Delete acts on the camera, lights or region clicked last, nothing else)
    if k in CAM_ZONES:
        from . import camlines_ui
        return camlines_ui.press(context, event, area_key, z)
    if k.startswith('lt_'):
        from . import lightlines_ui
        return lightlines_ui.press(context, event, area_key, z)
    if k.startswith(('pw_', 'afx_', 'vfx_', 'sfx_')):
        from . import logicfx
        return logicfx.press(context, event, area_key, z)
    if k.startswith('tx_'):
        op = z.d.get('op')
        tx = sc.mixxer_tx
        if op == 'goto':
            bpy.ops.mixxer.goto(where=z.d.get('where', 'START'))
        elif op == 'stop':
            bpy.ops.mixxer.stop()
        elif op == 'play':
            bpy.ops.mixxer.play()
        elif op == 'click':
            tx.click = not tx.click
        elif op == 'back':
            bpy.ops.mixxer.open_studio(back=True)
        elif op == 'help':
            tx.quick_help = not tx.quick_help
        elif op == 'solo':
            from . import studio
            studio.clear_solo(sc)
        elif op == 'auto':
            tx.auto_write = not tx.auto_write
        _redraw(context)
        return None
    if k == 'shield':
        return None
    if k in ('song_mute', 'song_solo', 'folder_toggle', 'drums_toggle'):
        from . import fx, studio, tracks
        if k == 'song_mute':
            studio.toggle_song_mute(sc)
        elif k == 'song_solo':
            studio.toggle_song_solo(sc)
        elif k == 'drums_toggle':
            tracks.set_drums_open(sc, not tracks.drums_open(sc))
        else:
            tracks.set_folder_open(sc, not tracks.folder_open(sc))
        fx.kick()
        _undo(k.replace('_', ' '))
        _redraw(context)
        return None
    if k in ('folder_region', 'folder_lane', 'aud_lane', 'empty_lane'):
        sc['mx_sel_region'] = ''
        if k in ('folder_region', 'folder_lane'):
            select_track(context, FOLDER)
        elif k == 'aud_lane':
            select_track(context, z.d['key'])
        if k == 'empty_lane':
            _redraw(context)
            return None
        t = _time_x(area_key, mx)
        if t is not None:
            _seek(context, t)
        return {'kind': 'seek'}
    if k == 'aud_region':
        from . import tracks
        s = tracks.strip_named(sc, z.d['name'])
        if s is None:
            return None
        sc['mx_sel_region'] = s.name
        sc['mx_sel_focus'] = 'region'
        select_track(context, z.d['key'])
        a, _ = tracks.region_time(sc, s)
        _redraw(context)
        return {'kind': 'reg_move', 'name': s.name, 'key': z.d['key'], 'x': mx, 'y': my, 't_orig': a, 't_new': a,
                'grab': _time_x(area_key, mx), 'moved': False, 'dup': bool(event.alt), 'target': z.d['key']}
    if k == 'add_track':
        bpy.ops.mixxer.drop_sounds('INVOKE_DEFAULT')
        return None
    if k in ('hscroll', 'vscroll', 'mscroll'):
        return _scroll_press(context, area_key, z, mx, my)
    if k == 'mute':
        st = strips.get(z.d['lane'])
        if st is not None:
            from . import fx, studio
            studio._report_switch(None, sc, studio.toggle_mute(sc, st.name))
            fx.kick()
            _undo('mute')
        _redraw(context)
        return None
    if k == 'solo':
        st = strips.get(z.d['lane'])
        if st is not None:
            from . import fx, studio
            studio._report_switch(None, sc, studio.toggle_solo(sc, st.name, exclusive=event.alt))
            fx.kick()
            _undo('solo')
        _redraw(context)
        return None
    if k == 'monitor':
        bpy.ops.mixxer.monitor(what=z.d.get('what', 'MIX'))
        from . import fx
        fx.kick()
        _undo('monitor')
        _redraw(context)
        return None
    if k in ('track', 'strip'):
        select_track(context, z.d['lane'])
        _redraw(context)
        return None
    if k == 'eq':
        from . import fx, logicfx
        ln = z.d['lane']
        it = next((i for i in fx.chain(ln, 'audio') if i['type'] == 'channel_eq'), None)
        if it is None:
            fx.PENDING.update(lane=ln, index=0, replace='', kind='audio')
            bpy.ops.mixxer.afx_add(ptype='channel_eq', lane=ln, index=0)
            it = next((i for i in fx.chain(ln, 'audio') if i['type'] == 'channel_eq'), None)
        if it is not None:
            logicfx.open_window(area_key, it['id'], 'audio', ln)
        for w in context.window_manager.windows:
            for a in w.screen.areas:
                t = getattr(a.spaces.active, 'node_tree', None) if a.type == 'NODE_EDITOR' else None
                if t is not None and getattr(t, 'bl_idname', '') == av.TREE and t.mx_mode in ('SPECTRUM',
                                                                                             'SPECTROGRAM'):
                    try:
                        t.mx_source = z.d['lane']
                    except Exception:
                        pass
        select_track(context, z.d['lane'])
        _redraw(context)
        return None
    if k == 'fx':
        # Logic opens the plug-in window: here the visualizer's controls in a popup (on the release, like a button)
        sc.mixxer.active_layer = z.d['layer']
        _redraw(context)
        return {'kind': 'open_fx', 'layer': z.d['layer']}
    if k == 'fx_add':
        from . import fx
        MENU[area_key] = z
        MENU['last'] = (area_key, z)
        fx.PENDING.update(lane=z.d.get('lane', 'mix'), index=-1, replace='', kind='visual')
        bpy.ops.wm.call_menu(name='MIXXER_MT_vfx_add')
        return None
    if k == 'send_name':
        if z.d.get('lane'):
            select_track(context, z.d['lane'])
        from . import studio
        ch = z.d['ch']
        if ch in studio.tunable_channels(sc):
            try:
                sc.mixxer_studio.channel = ch
            except Exception:
                pass
            sc.mixxer.status = '%s: tune its detection in Hit Detection (Inspector column)' % ch
        else:
            sc.mixxer.status = '%s: a song channel: its knob sets how hard it drives the visuals' % ch
        _redraw(context)
        return None
    if k == 'send':
        return {'kind': 'send', 'ch': z.d['ch'], 'y': my, 'start': gain(z.d['ch']), 'value': gain(z.d['ch'])}
    if k == 'react':
        ln = z.d['lane']
        ac = ctrl()
        v = float(ac.get('mx_react_master', 1.0)) if (ln == '__all__' and ac) else \
            float(ac.get('mx_react_folder', 1.0)) if (ln == FOLDER and ac) else react(ln)
        return {'kind': 'react', 'lane': ln, 'y': my, 'start': v, 'value': v}
    if k == 'click_vol':
        return {'kind': 'click_vol', 'y': my, 'start': sc.mixxer_tx.click_volume, 'value': sc.mixxer_tx.click_volume}
    if k == 'fader':
        ln = z.d['lane']
        if ln == '__master__':
            vol = float(getattr(sc, 'audio_volume', 1.0))
        elif ln == FOLDER:
            from . import tracks
            vol = tracks.folder_volume(sc)
        else:
            st = strips.get(ln)
            if st is None:
                return None
            vol = float(st.volume)
        return {'kind': 'fader', 'lane': ln, 'y': my, 'y0': z.d['y0'], 'y1': z.d['y1'],
                'pos': db_to_pos(lin_to_db(vol)), 'vol': vol, 'start': vol}
    if k == 'hvol':
        p = max(0.0, min(1.0, (mx - z.d['x0']) / max(z.d['x1'] - z.d['x0'], 1)))
        if z.d['lane'] == FOLDER:
            from . import tracks
            start = tracks.folder_volume(sc)
            tracks.set_folder_volume(sc, 10 ** (pos_to_db(p) / 20.0) if p > 0.004 else 0.0)
            return {'kind': 'hvol', 'lane': FOLDER, 'x0': z.d['x0'], 'x1': z.d['x1'], 'pos': p, 'start': start}
        st = strips.get(z.d['lane'])
        if st is None:
            return None
        start = float(st.volume)
        st.volume = 10 ** (pos_to_db(p) / 20.0) if p > 0.004 else 0.0
        return {'kind': 'hvol', 'lane': z.d['lane'], 'x0': z.d['x0'], 'x1': z.d['x1'], 'pos': p, 'start': start}
    if k == 'vol_value':
        vol, _ = _vol_of(sc, z.d['lane'])
        vol = 1.0 if vol is None else vol
        return {'kind': 'fader', 'lane': z.d['lane'], 'y': my, 'y0': 0, 'y1': 300 * G_UI(context), 'value_box': True,
                'pos': db_to_pos(lin_to_db(vol)), 'vol': vol, 'start': vol}
    if k == 'seek':
        t = _time_x(area_key, mx)
        if t is not None:
            _seek(context, t)
        return {'kind': 'seek'}
    if k == 'ruler':                          # (all of it: there is no cycle range to drag any more)
        t = _time_x(area_key, mx)
        if t is None:
            return None
        _seek(context, t)
        return {'kind': 'seek'}
    if k == 'section':
        sc['mx_sel_section'] = z.d['index']
        secs = (bake.song_cached(sc) or {}).get('sections', [])
        if 0 <= z.d['index'] < len(secs):
            _seek(context, secs[z.d['index']]['start'])
        _redraw(context)
        return None
    if k == 'section_edge':
        secs = (bake.song_cached(sc) or {}).get('sections', [])
        i = z.d['index']
        return {'kind': 'section_edge', 'index': i, 't': secs[i]['start'], 'start': secs[i]['start']}
    if k == 'lcd_tempo':
        b = (bake.song_cached(sc) or {}).get('beats', {})
        bpm = float(b.get('bpm', 120.0) or 120.0)
        seg = transport.segment_at(sc) if b.get('mode') == 'MAP' else None
        if seg is not None:
            bpm = float(seg.get('bpm', bpm))
        return {'kind': 'lcd_tempo', 'y': my, 'start': bpm, 'bpm': bpm, 'moved': False}
    if k == 'lcd_sig':
        MENU[area_key] = z
        MENU['last'] = (area_key, z)
        bpy.ops.wm.call_menu(name='MIXXER_MT_scope_meter')
        return None
    if k == 'lcd_mode':
        items = [m[0] for m in transport.LCD_MODES]
        tx = sc.mixxer_tx
        tx.lcd_mode = items[(items.index(tx.lcd_mode) + 1) % len(items)]
        _redraw(context)
        return None
    if k == 'lcd_pos':
        return None
    if k == 'tempo_seg':
        MENU[area_key] = z
        MENU['last'] = (area_key, z)
        bpy.ops.wm.call_menu(name='MIXXER_MT_tempo_seg')
        return None
    if k == 'feel_section':
        sc['mx_sel_section'] = z.d['index']
        MENU[area_key] = z
        MENU['last'] = (area_key, z)
        bpy.ops.wm.call_menu(name='MIXXER_MT_feel_section')
        _redraw(context)
        return None
    if k == 'feel_measure':
        bpy.ops.mixxer.feel_measure()
        _redraw(context)
        return None
    if k == 'tempo_lane':
        return None
    return None


def G_UI(context):
    return av._ui_scale(context)


CAM_DRAGS = ('cam_move', 'cam_edge', 'marquee', 'line_move', 'group_move', 'shot_lap')
LT_DRAGS = ('lt_move', 'lt_edge', 'lt_marquee', 'lt_line_move', 'lt_group_move')     # (lightlines_ui.DRAG_KINDS)


def drag(context, event, area_key, st):
    if st.get('kind') in ('pw_move', 'pw_knob', 'pw_eqband', 'sfx_drag'):
        from . import logicfx
        return logicfx.drag(context, event, area_key, st)
    if st.get('kind') in CAM_DRAGS and st.get('kind') != 'shot_lap':
        from . import camlines_ui
        camlines_ui.drag(context, event, area_key, st)
        _redraw(context)
        return
    if st.get('kind') == 'lib_drag':
        from . import shotlib
        return shotlib.drag(context, event, area_key, st)
    if st.get('kind') in LT_DRAGS:
        from . import lightlines_ui
        lightlines_ui.drag(context, event, area_key, st)
        _redraw(context)
        return
    sc = context.scene
    mx, my = event.mouse_region_x, event.mouse_region_y
    ui = av._ui_scale(context)
    shift = event.shift
    k = st['kind']
    if k in ('send', 'react', 'click_vol'):
        step = (0.002 if shift else 0.012) / ui
        top = 2.0 if k == 'click_vol' else 4.0
        st['value'] = max(0.0, min(top, st['start'] + (my - st['y']) * step))
        if k == 'send':
            set_gain(st['ch'], st['value'])
            auto_write(context, ctrl(), gain_path(st['ch']))
        elif k == 'react':
            apply_react(context, st['lane'], st['value'])
        elif k == 'click_vol':
            sc.mixxer_tx.click_volume = st['value']
    elif k == 'fader':
        span = (st['y1'] - st['y0']) if not st.get('value_box') else 300 * ui
        p = max(0.0, min(1.0, db_to_pos(lin_to_db(st['start'])) + (my - st['y']) / max(span, 1) *
                         (0.25 if shift else 1.0)))
        st['pos'] = p
        st['vol'] = 10 ** (pos_to_db(p) / 20.0) if p > 0.004 else 0.0
        if st['lane'] == '__master__':
            sc.audio_volume = st['vol']
        elif st['lane'] == FOLDER:
            from . import tracks
            tracks.set_folder_volume(sc, st['vol'])
        else:
            s = av._strips(sc).get(st['lane'])
            if s is not None:
                s.volume = st['vol']
                auto_write(context, s, 'volume')
    elif k == 'hvol':
        p = max(0.0, min(1.0, (mx - st['x0']) / max(st['x1'] - st['x0'], 1)))
        st['pos'] = p
        vol = 10 ** (pos_to_db(p) / 20.0) if p > 0.004 else 0.0
        if st['lane'] == FOLDER:
            from . import tracks
            tracks.set_folder_volume(sc, vol)
        else:
            s = av._strips(sc).get(st['lane'])
            if s is not None:
                s.volume = vol
                auto_write(context, s, 'volume')
    elif k == 'reg_move':
        t = _time_x(area_key, mx)
        if t is not None and st.get('grab') is not None:
            tn = max(0.0, st['t_orig'] + t - st['grab'])
            if not event.ctrl:                   # on the beat (Control: freely), like Logic's snap
                from . import tracks
                tn = tracks.snap_beat(sc, tn)
            st['t_new'] = tn
        st['moved'] = st['moved'] or abs(mx - st['x']) > 4 * ui or abs(my - st['y']) > 4 * ui
        st['dup'] = bool(event.alt)
        row = row_at(area_key, my)
        if row is not None and row[2] == 'aud':
            st['target'] = row[3]
        elif row is not None and row[2] == 'empty':
            from . import tracks
            st['target'] = tracks.NEW
        else:
            st['target'] = st['key']
    elif k in ('hscroll', 'vscroll', 'mscroll'):
        _scroll_drag(context, area_key, st, mx, my)
    elif k == 'seek':
        t = _time_x(area_key, mx)
        if t is not None:
            _seek(context, t)
    elif k == 'section_edge':
        t = _time_x(area_key, mx)
        if t is not None:
            secs = (bake.song_cached(sc) or {}).get('sections', [])
            i = st['index']
            lo = secs[i - 1]['start'] + 0.5 if i > 0 else 0.0
            hi = secs[i]['end'] - 0.5
            st['t'] = max(lo, min(hi, _snap_bar(sc, t)))
    elif k == 'lcd_tempo':
        d = (my - st['y']) / ui
        st['bpm'] = max(20.0, min(400.0, round(st['start'] + d * (0.01 if shift else 0.1), 2)))
        st['moved'] = st['moved'] or abs(d) > 2
    elif k == 'shot_lap':
        t = _time_x(area_key, mx)
        if t is not None:
            step = 1.0 if shift else 0.5
            B = transport.bar_position(sc, t)
            st['N'] = max(0.5, min(64.0, round((B - st['B0']) / step) * step))
            st['moved'] = st['moved'] or abs(mx - st['x']) > 3 * ui
    DRAG[area_key] = st
    _redraw(context)


def release(context, event, area_key, st, cancel=False):
    if st.get('kind') in ('pw_move', 'pw_knob', 'pw_eqband', 'sfx_drag'):
        from . import logicfx
        return logicfx.release(context, event, area_key, st, cancel)
    if st.get('kind') in CAM_DRAGS:
        from . import camlines_ui
        return camlines_ui.release(context, event, area_key, st, cancel)
    if st.get('kind') == 'lib_drag':
        from . import shotlib
        return shotlib.release(context, event, area_key, st, cancel)
    if st.get('kind') in LT_DRAGS:
        from . import lightlines_ui
        return lightlines_ui.release(context, event, area_key, st, cancel)
    sc = context.scene
    DRAG.pop(area_key, None)
    k = st['kind']
    if cancel:
        if k == 'send':
            set_gain(st['ch'], st['start'])
        elif k == 'react':
            apply_react(context, st['lane'], st['start'], write=False)
        elif k in ('fader', 'hvol') and 'start' in st:
            if st['lane'] == '__master__':
                sc.audio_volume = st['start']
            elif st['lane'] == FOLDER:
                from . import tracks
                tracks.set_folder_volume(sc, st['start'])
            else:
                s = av._strips(sc).get(st['lane'])
                if s is not None:
                    s.volume = st['start']
        _redraw(context)
        return
    if k == 'reg_move':
        if st.get('moved'):
            from . import fx, tracks
            s = tracks.strip_named(sc, st['name'])
            if s is not None:
                tgt = st.get('target') or st['key']
                if st.get('dup'):
                    r = tracks.copy_region(sc, s, st['t_new'], None if tgt == st['key'] else tgt)
                else:
                    r = tracks.move_region_to(sc, s, tgt, st['t_new'])
                if r is not None:
                    sc['mx_sel_region'] = r.name
                    select_track(context, r.get('mx_track', ''))
                from . import studio
                studio.apply_audibility(sc)
                fx.kick()
                _undo('copy region' if st.get('dup') else 'move region')
        _redraw(context)
        return
    if k == 'react':
        _undo('react')
    elif k == 'section_edge':
        if abs(st['t'] - st['start']) > 1e-3:
            secs = [dict(x) for x in (bake.song_cached(sc) or {}).get('sections', [])]
            secs[st['index']]['start'] = st['t']
            bake.set_sections(sc, secs)
            from . import audioview
            audioview.invalidate()
            _undo('move section')
    elif k == 'lcd_tempo':
        if st['moved'] and abs(st['bpm'] - st['start']) >= 0.005:
            b = (bake.song_cached(sc) or {}).get('beats', {})
            tm = b.get('tempo_map') or []
            seg = transport.segment_at(sc) if b.get('mode') == 'MAP' else None
            if seg is not None and seg in tm:      # a tempo map: the part playing gets the tempo
                bpy.ops.mixxer.reanalyze('EXEC_DEFAULT', action='SEG_BPM', seg=tm.index(seg), bpm=st['bpm'])
            else:
                bpy.ops.mixxer.reanalyze('EXEC_DEFAULT', action='SET_BPM', bpm=st['bpm'])
    elif k == 'open_fx':
        bpy.ops.mixxer.viz_open('INVOKE_DEFAULT', index=st['layer'])
        return
    elif k in ('send', 'fader', 'hvol', 'click_vol'):
        _undo('mixer')
    _redraw(context)


def apply_react(context, lane, v, write=True):
    """React knob: a track's sends together, or '__all__' (Stereo Out) every channel together."""
    sc = context.scene
    v = max(0.0, min(4.0, v))
    ac = ctrl()
    if ac is None:
        return
    if lane == '__all__':
        old = float(ac.get('mx_react_master', 1.0))
        names = [n for n in ac.get('mx_channels', []) if n + '_gain' in ac.keys()]
        for ch in names:
            set_gain(ch, v if old < 1e-3 else gain(ch) * v / old)
            if write:
                auto_write(context, ac, gain_path(ch))
        ac['mx_react_master'] = v
    elif lane == FOLDER:            # the song folder's React: all of the song's tracks together
        old = float(ac.get('mx_react_folder', 1.0))
        D = av.song_data(sc)
        for ln in (D.lanes if D is not None else []):
            set_react(sc, ln, v if old < 1e-3 else react(ln) * v / old)
            if write:
                auto_write_lane(context, ln)
        ac['mx_react_folder'] = v
    else:
        set_react(sc, lane, v)
        if write:
            auto_write_lane(context, lane)


def _vol_of(sc, lane):
    if lane == '__master__':
        return float(getattr(sc, 'audio_volume', 1.0)), None
    if lane == FOLDER:
        from . import tracks
        return tracks.folder_volume(sc), None
    s = av._strips(sc).get(lane)
    return (float(s.volume) if s is not None else None), s


# ------------------------------------------------------------------------------------ scroll bars
def _scroll_press(context, area_key, z, mx, my):
    """A scroll bar: drag the thumb, or click beside it to jump there (Logic pages; here the thumb centres on the
    click, then follows the mouse)."""
    sc = context.scene
    D = av.song_data(sc)
    tree = getattr(context.space_data, 'node_tree', None)
    if D is None:
        return None
    if z.kind == 'hscroll':
        v = av.view_state(area_key, tree, D)
        scale = (z.d['hi'] - z.d['lo']) / max(z.d['x1'] - z.d['x0'], 1)
        if not z.d['a'] <= mx <= z.d['b']:
            av.pan_view(context, area_key, tree, D, dt=(mx - (z.d['a'] + z.d['b']) / 2) * scale)
        return {'kind': 'hscroll', 'x': mx, 't0': v['t0'], 'scale': scale}
    if z.kind == 'vscroll':
        v = av.view_state(area_key, tree, D)
        scale = v.get('content_h', 1.0) / max(z.d['y1'] - z.d['y0'], 1)
        if not z.d['b'] <= my <= z.d['a']:
            av.pan_view(context, area_key, tree, D, dy=((z.d['a'] + z.d['b']) / 2 - my) * scale)
        return {'kind': 'vscroll', 'y': my, 'vy': v['vy'], 'scale': scale}
    v = av.VIEW.setdefault(area_key, {})
    scale = v.get('strips_w', 1.0) / max(z.d['x1'] - z.d['x0'], 1)
    if not z.d['a'] <= mx <= z.d['b']:
        v['mx'] = v.get('mx', 0.0) + (mx - (z.d['a'] + z.d['b']) / 2) * scale
    return {'kind': 'mscroll', 'x': mx, 'mx': v.get('mx', 0.0), 'scale': scale}


def _scroll_drag(context, area_key, st, mx, my):
    sc = context.scene
    D = av.song_data(sc)
    tree = getattr(context.space_data, 'node_tree', None)
    if D is None:
        return
    if st['kind'] == 'hscroll':
        v = av.view_state(area_key, tree, D)
        av.pan_view(context, area_key, tree, D, dt=st['t0'] + (mx - st['x']) * st['scale'] - v['t0'])
    elif st['kind'] == 'vscroll':
        v = av.view_state(area_key, tree, D)
        av.pan_view(context, area_key, tree, D, dy=st['vy'] + (st['y'] - my) * st['scale'] - v['vy'])
    else:
        v = av.VIEW.setdefault(area_key, {})
        v['mx'] = st['mx'] + (mx - st['x']) * st['scale']


def wheel(context, event, area_key, z, steps):
    """Mouse wheel over a knob or fader nudges it (Shift: finer). -> True when handled."""
    sc = context.scene
    k = z.kind
    if k.startswith('pw_'):
        from . import logicfx
        return logicfx.wheel(context, event, area_key, z, steps)
    fine = event.shift
    if k == 'send':
        set_gain(z.d['ch'], gain(z.d['ch']) + steps * (0.01 if fine else 0.05))
        auto_write(context, ctrl(), gain_path(z.d['ch']))
    elif k == 'react':
        ln = z.d['lane']
        ac = ctrl()
        cur = float(ac.get('mx_react_master', 1.0)) if (ln == '__all__' and ac) else \
            float(ac.get('mx_react_folder', 1.0)) if (ln == FOLDER and ac) else react(ln)
        apply_react(context, ln, cur + steps * (0.01 if fine else 0.05))
    elif k == 'click_vol':
        tx = sc.mixxer_tx
        tx.click_volume = max(0.0, min(2.0, tx.click_volume + steps * (0.01 if fine else 0.05)))
    elif k in ('fader', 'vol_value', 'hvol'):
        vol, s = _vol_of(sc, z.d.get('lane', ''))
        if vol is None:
            return False
        db = lin_to_db(vol)
        db = -60.0 if db == -math.inf else db
        db = max(-60.0, min(6.0, db + steps * (0.1 if fine else 0.5)))
        nv = 10 ** (db / 20.0) if db > -59.95 else 0.0
        if z.d.get('lane') == '__master__':
            sc.audio_volume = nv
        elif z.d.get('lane') == FOLDER:
            from . import tracks
            tracks.set_folder_volume(sc, nv)
        elif s is not None:
            s.volume = nv
            auto_write(context, s, 'volume')
    else:
        return False
    _undo('mixer')
    _redraw(context)
    return True


def key_command(context, action):
    """Logic's key commands while the mouse is over a Studio view."""
    sc = context.scene
    tx = sc.mixxer_tx
    D = av.song_data(sc)
    from . import camlines_ui, lightlines_ui
    lanes = [r[1] for r in track_rows(sc, D) if r[0] not in camlines_ui.ROW_KINDS + lightlines_ui.ROW_KINDS] \
        if D is not None else []
    sel = selected_track(sc) or (lanes[0] if lanes else '')
    if action in ('MUTE', 'SOLO') and sel == FOLDER:
        from . import fx, studio
        (studio.toggle_song_mute if action == 'MUTE' else studio.toggle_song_solo)(sc)
        fx.kick()
        _undo(action.lower() + ' song')
        _redraw(context)
        return True
    if action == 'DELETE':
        if sc.get('mx_sel_focus') == 'light':          # the selected lights go
            from . import lightlines_ui
            from .lights import blocks as LB
            sel = LB.selection(sc)
            if not sel:
                return False
            return bool(lightlines_ui.light_remove(context, sel))
        if sc.get('mx_sel_focus') == 'camera':         # the selected cameras go
            from . import camlines_ui
            from . import sectioncams as SCM
            sel = SCM.selection(sc)
            if not sel:
                return False
            return camlines_ui.cam_remove(context, sel)
        from . import tracks
        s = tracks.strip_named(sc, sc.get('mx_sel_region', ''))
        if s is None or not s.get('mx_track'):
            return False
        bpy.ops.mixxer.track_region(action='DELETE', name=s.name)
        return True
    if action in ('START', 'PREV_BAR', 'NEXT_BAR', 'PREV_SECTION', 'NEXT_SECTION'):
        bpy.ops.mixxer.goto(where=action)
    elif action == 'CLICK':
        tx.click = not tx.click
    elif action == 'AUTO':
        tx.auto_write = not tx.auto_write
    elif action == 'TAP':
        bpy.ops.mixxer.tap_tempo()
    elif action in ('MUTE', 'SOLO'):
        st = av._strips(sc).get(sel)
        if st is None:
            return False
        from . import fx, studio
        if action == 'MUTE':
            studio._report_switch(None, sc, studio.toggle_mute(sc, st.name))
        else:
            studio._report_switch(None, sc, studio.toggle_solo(sc, st.name))
        fx.kick()
        _undo(action.lower())
    elif action == 'CLOSE':
        from . import logicfx
        return logicfx.key_close(context)
    elif action == 'GROUP':
        if sc.get('mx_sel_focus') == 'light':          # the selected light lines (or the lines of the lights)
            bpy.ops.mixxer.light_group_lines()
        elif sc.get('mx_sel_focus') == 'camera':
            bpy.ops.mixxer.cam_group_lines()
        else:
            return False
    elif action in ('UP', 'DOWN'):
        if not lanes:
            return False
        i = lanes.index(sel) if sel in lanes else 0
        i = max(0, min(len(lanes) - 1, i + (-1 if action == 'UP' else 1)))
        select_track(context, lanes[i])
    else:
        return False
    _redraw(context)
    return True


def double(context, event, area_key, z):
    sc = context.scene
    k = z.kind
    if k.startswith(('pw_', 'afx_', 'vfx_', 'sfx_')):
        from . import logicfx
        return logicfx.double(context, event, area_key, z)
    if k in CAM_ZONES:
        from . import camlines_ui
        return camlines_ui.double(context, event, area_key, z)
    if k.startswith('lt_'):
        from . import lightlines_ui
        return lightlines_ui.double(context, event, area_key, z)
    if k.startswith('lib_'):
        from . import shotlib
        return shotlib.double(context, event, area_key, z)
    if k in ('fader', 'vol_value'):
        if z.d.get('lane') == '__master__':
            sc.audio_volume = 1.0
        elif z.d.get('lane') == FOLDER:
            from . import tracks
            tracks.set_folder_volume(sc, 1.0)
        else:
            s = av._strips(sc).get(z.d['lane'])
            if s is not None:
                s.volume = 1.0
        _undo('fader 0 dB')
    elif k == 'send':
        set_gain(z.d['ch'], 1.0)
    elif k == 'react':
        if z.d['lane'] == '__all__':
            ac = ctrl()
            if ac is not None:
                for ch in ac.get('mx_channels', []):
                    if ch + '_gain' in ac.keys():
                        set_gain(ch, 1.0)
                ac['mx_react_master'] = 1.0
                for k2 in list(ac.keys()):
                    if k2.startswith('mx_react_'):
                        ac[k2] = 1.0
        else:
            for ch in channels_of(sc, z.d['lane']):
                set_gain(ch, 1.0)
            ac = ctrl()
            if ac is not None:
                ac['mx_react_' + z.d['lane']] = 1.0
    elif k == 'lcd_tempo':
        bpy.ops.mixxer.reanalyze('INVOKE_DEFAULT', action='SET_BPM')
    elif k == 'lcd_pos':
        bpy.ops.mixxer.goto('INVOKE_DEFAULT', where='BAR')
    elif k in ('folder_region', 'folder_lane') or (k == 'track' and z.d.get('lane') == FOLDER):
        from . import tracks             # Logic: double-click a folder to open / close it
        tracks.set_folder_open(sc, not tracks.folder_open(sc))
        _undo('folder')
    elif k in ('aud_lane', 'empty_lane'):
        t = _time_x(area_key, event.mouse_region_x)          # double-click an empty lane: add audio files here
        bpy.ops.mixxer.drop_sounds('INVOKE_DEFAULT', time=max(0.0, t if t is not None else -1.0),
                                   track=z.d.get('key', ''))
        return True
    elif k == 'aud_region':
        sc['mx_sel_region'] = z.d['name']
    elif k == 'hvol' and z.d.get('lane') == FOLDER:
        from . import tracks
        tracks.set_folder_volume(sc, 1.0)
        _undo('folder 0 dB')
    elif k == 'section':
        MENU[area_key] = z
        sc['mx_sel_section'] = z.d['index']
        _select_section_camera(sc, z.d['index'])
        bpy.ops.wm.call_menu(name='MIXXER_MT_scope_section')
    elif k in ('track', 'strip'):
        select_track(context, z.d['lane'])
    else:
        return False
    _redraw(context)
    return True


def context_menu(context, event, area_key, z):
    MENU[area_key] = z
    MENU['last'] = (area_key, z)
    k = z.kind
    if k.startswith(('pw_', 'afx_', 'vfx_', 'sfx_')):
        from . import logicfx
        return logicfx.context_menu(context, event, area_key, z)
    if k == 'fx_add':
        from . import fx
        fx.PENDING.update(lane=z.d.get('lane', 'mix'), index=-1, replace='', kind='visual')
        bpy.ops.wm.call_menu(name='MIXXER_MT_vfx_add')
        return True
    if k in CAM_ZONES:
        from . import camlines_ui
        return camlines_ui.context_menu(context, event, area_key, z)
    if k.startswith('lt_'):
        from . import lightlines_ui
        return lightlines_ui.context_menu(context, event, area_key, z)
    if k.startswith('lib_'):
        from . import shotlib
        return shotlib.context_menu(context, event, area_key, z)
    from . import tracks
    name = {'section': 'MIXXER_MT_scope_section', 'section_edge': 'MIXXER_MT_scope_section',
            'lcd_tempo': 'MIXXER_MT_scope_tempo',
            'tempo_lane': 'MIXXER_MT_scope_tempo', 'tempo_seg': 'MIXXER_MT_scope_tempo',
            'lcd_sig': 'MIXXER_MT_scope_meter', 'fx': 'MIXXER_MT_scope_fx', 'fx_add': 'MIXXER_MT_scope_add_fx',
            'send': 'MIXXER_MT_scope_send', 'send_name': 'MIXXER_MT_scope_send',
            'aud_region': 'MIXXER_MT_audio_region', 'aud_lane': 'MIXXER_MT_audio_track',
            'empty_lane': 'MIXXER_MT_tracks_empty', 'add_track': 'MIXXER_MT_tracks_empty',
            'folder_region': 'MIXXER_MT_song_folder', 'folder_lane': 'MIXXER_MT_song_folder',
            'folder_toggle': 'MIXXER_MT_song_folder', 'song_mute': 'MIXXER_MT_song_folder',
            'song_solo': 'MIXXER_MT_song_folder', 'chord_lane': 'MIXXER_MT_chord_lane',
            'feel_section': 'MIXXER_MT_feel_section', 'feel_measure': 'MIXXER_MT_feel_section'}.get(k)
    ln = z.d.get('lane', '')
    if name is None and k in ('track', 'strip', 'mute', 'solo', 'fader', 'hvol', 'eq', 'react', 'vol_value'):
        name = 'MIXXER_MT_song_folder' if ln == FOLDER else \
            'MIXXER_MT_audio_track' if tracks.is_track_lane(ln) else 'MIXXER_MT_scope_track'
    if k == 'aud_region':
        context.scene['mx_sel_region'] = z.d.get('name', '')
    if name is None:
        return False
    if k in ('section', 'feel_section'):
        context.scene['mx_sel_section'] = z.d['index']
    if k in ('section', 'section_edge'):    # the section's camera (the one on its first bar) for its menu
        _select_section_camera(context.scene, z.d['index'])
    bpy.ops.wm.call_menu(name=name)
    return True


def _menu_zone():
    last = MENU.get('last')
    return last[1] if last else None


# ------------------------------------------------------------------------------------ menus + small operators
class MIXXER_OT_scope_layer(bpy.types.Operator):
    """Show / hide, select or remove a visualizer (from a mixer slot)"""
    bl_idname = 'mixxer.scope_layer'
    bl_label = 'Visualizer'
    bl_options = {'REGISTER', 'UNDO'}
    index: bpy.props.IntProperty()
    action: bpy.props.EnumProperty(items=[('TOGGLE', 'Show / Hide', ''), ('SELECT', 'Edit', ''),
                                          ('REMOVE', 'Remove', '')])

    def execute(self, context):
        from .viz import layers
        objs = layers.layer_objects()
        if not 0 <= self.index < len(objs):
            return {'CANCELLED'}
        o = objs[self.index]
        if self.action == 'TOGGLE':
            o.hide_viewport = o.hide_render = not o.hide_viewport
        elif self.action == 'SELECT':
            context.scene.mixxer.active_layer = self.index
        else:
            layers.remove_layer(o)
            context.scene.mixxer.active_layer = 0
        _redraw(context)
        return {'FINISHED'}


class MIXXER_OT_scope_add_fx(bpy.types.Operator):
    """Add a visualizer that this stem drives"""
    bl_idname = 'mixxer.scope_add_fx'
    bl_label = 'Add Visualizer for Stem'
    bl_options = {'REGISTER', 'UNDO'}
    style: bpy.props.StringProperty(default='SCOPE')
    lane: bpy.props.StringProperty(default='mix')

    def execute(self, context):
        from .viz import layers
        o = layers.add_layer(self.style, '%s %s' % (stem_title(self.lane), layers.STYLES[self.style][1]),
                             palette=context.scene.mixxer.palette)
        m = layers.viz_mod(o)
        src = source_name(self.lane)
        if self.style == 'XY':
            src = 'Mix (stereo)' if self.lane == 'mix' else src
        n = len(layers.layer_objects())
        if self.style == 'PYRO':                    # fired by this track's hits
            from .viz import groups_extra
            try:
                layers.set_input(m, 'Trigger', groups_extra.lane_trigger(self.lane))
            except Exception as e:
                print('Mixxer pyro trigger:', e)
            context.scene.mixxer.active_layer = n - 1
            _redraw(context)
            return {'FINISHED'}
        try:
            layers.set_input(m, 'Source', src)
        except Exception:
            pass
        from . import tracks
        if self.lane == 'sfx' or tracks.is_track_lane(self.lane):
            try:                                    # pulse on the track's own hits
                layers.set_input(m, 'React To', src)
            except Exception:
                pass
        if self.style != 'SPLINE':
            o.location.z = 0.6 * ((n - 1) % 5) - 1.0
        context.scene.mixxer.active_layer = n - 1
        _redraw(context)
        return {'FINISHED'}


class MIXXER_OT_scope_section(bpy.types.Operator):
    """Edit the selected section of the arrangement"""
    bl_idname = 'mixxer.scope_section'
    bl_label = 'Section'
    bl_options = {'REGISTER', 'UNDO'}
    action: bpy.props.EnumProperty(items=[('LABEL', 'Label', ''), ('SPLIT', 'Split at playhead', ''),
                                          ('REMOVE', 'Remove', ''), ('MOVE', 'Start at playhead', '')])
    label: bpy.props.StringProperty(default='Drop')

    def execute(self, context):
        sc = context.scene
        i = int(sc.get('mx_sel_section', -1))
        secs = [dict(x) for x in (bake.song_cached(sc) or {}).get('sections', [])]
        if not 0 <= i < len(secs):
            return {'CANCELLED'}
        if self.action == 'LABEL':
            secs[i]['label'] = self.label
        elif self.action == 'SPLIT':
            t = _snap_bar(sc, transport.now_seconds(sc))
            if not secs[i]['start'] + 0.5 < t < secs[i]['end'] - 0.5:
                self.report({'WARNING'}, 'Put the playhead inside the section first')
                return {'CANCELLED'}
            secs.insert(i + 1, dict(secs[i], start=t))
        elif self.action == 'REMOVE':
            if len(secs) <= 1:
                return {'CANCELLED'}
            if i == 0:
                secs[1]['start'] = 0.0
            secs.pop(i)
            sc['mx_sel_section'] = max(0, i - 1)
        elif self.action == 'MOVE':
            if i == 0:
                return {'CANCELLED'}
            t = _snap_bar(sc, transport.now_seconds(sc))
            if not secs[i - 1]['start'] + 0.5 < t < secs[i]['end'] - 0.5:
                return {'CANCELLED'}
            secs[i]['start'] = t
        else:
            return {'CANCELLED'}
        bake.set_sections(sc, secs)
        av.invalidate()
        _redraw(context)
        return {'FINISHED'}


class MIXXER_MT_scope_section(bpy.types.Menu):
    bl_label = 'Section'
    bl_idname = 'MIXXER_MT_scope_section'

    def draw(self, context):
        from .studio import LABELS
        L = self.layout
        for lab in LABELS:
            op = L.operator('mixxer.scope_section', text=lab.upper() if lab == 'Drop' else lab,
                            icon='KEYTYPE_EXTREME_VEC' if lab == 'Drop' else 'DOT')
            op.action, op.label = 'LABEL', lab
        L.separator()
        L.operator('mixxer.scope_section', text='Split at Playhead', icon='MOD_EDGESPLIT').action = 'SPLIT'
        L.operator('mixxer.scope_section', text='Start at Playhead', icon='TRIA_RIGHT').action = 'MOVE'
        L.operator('mixxer.scope_section', text='Remove', icon='X').action = 'REMOVE'
        L.separator()
        L.menu('MIXXER_MT_feel_section', text='Feel (how fast it feels, your mark by ear)', icon='SORTTIME')
        from . import sectioncams as SCM
        sc = context.scene
        i = int(sc.get('mx_sel_section', -1))
        spans = SCM._section_spans(sc) if sc.get('mixxer_song') else []
        if 0 <= i < len(spans):
            _s, b0, b1 = spans[i]
            cam = SCM.block_at(sc, b0 + SCM.EPS)[1]
            if cam is not None and cam.uid == int(sc.get('mx_sel_shot', -1)):
                L.menu('MIXXER_MT_shot_section', text='Its Camera (%s)' % SCM.block_label(sc, cam), icon='VIEW_CAMERA')
            op = L.operator('mixxer.cam_add', text='New Camera on This Section', icon='ADD')
            op.bar, op.length = b0, b1 - b0
        from . import scenes
        L.operator('mixxer.song_scenes', text='Camera Follows the Arrangement', icon='CAMERA_DATA',
                   depress=scenes.cams_on(context.scene)).what = 'CAMERA'


class MIXXER_MT_chord_lane(bpy.types.Menu):
    bl_label = 'Chord Track'
    bl_idname = 'MIXXER_MT_chord_lane'

    def draw(self, context):
        from . import scenes
        SEEN['chord_lane'] = time.time()
        L = self.layout
        L.operator('mixxer.song_scenes', text='Chord Colours: the accent follows the chords', icon='COLOR',
                   depress=scenes.chords_on(context.scene)).what = 'CHORDS'


class MIXXER_MT_scope_tempo(bpy.types.Menu):
    bl_label = 'Tempo'
    bl_idname = 'MIXXER_MT_scope_tempo'

    def draw(self, context):
        L = self.layout
        L.operator_context = 'INVOKE_DEFAULT'
        L.operator('mixxer.reanalyze', text='Set Tempo...', icon='SORTTIME').action = 'SET_BPM'
        L.operator('mixxer.reanalyze', text='Round to Whole BPM').action = 'ROUND'
        L.operator('mixxer.reanalyze', text='Double (x2)').action = 'DOUBLE'
        L.operator('mixxer.reanalyze', text='Halve (/2)').action = 'HALF'
        L.separator()
        L.operator('mixxer.reanalyze', text='Steady Grid').action = 'STEADY'
        L.operator('mixxer.reanalyze', text='Follow Tempo').action = 'TRACKED'
        L.operator('mixxer.reanalyze', text='Tempo Map').action = 'MAP'
        L.operator('mixxer.reanalyze', text='New Tempo Map Part at Playhead', icon='ADD').action = 'SEG_SPLIT'
        L.operator('mixxer.import_tempo_map', text='Import Tempo Map (MIDI)...', icon='IMPORT')
        L.separator()
        L.operator('mixxer.reanalyze', text='Reset Tempo & Grid', icon='LOOP_BACK').action = 'RESET'


class MIXXER_MT_tempo_seg(bpy.types.Menu):
    """A tempo map part, from the Studio's Tempo lane"""
    bl_label = 'Tempo Map Part'
    bl_idname = 'MIXXER_MT_tempo_seg'

    def draw(self, context):
        z = _menu_zone()
        L = self.layout
        if z is None or 'index' not in z.d:
            return
        i = int(z.d['index'])
        tm = ((bake.song_cached(context.scene) or {}).get('beats', {}) or {}).get('tempo_map') or []
        if i >= len(tm):
            return
        e = tm[i]
        L.label(text='Bar %d  ·  %s BPM  ·  %d/%d' % (e['bar'], transport.fmt_bpm(context.scene, float(e['bpm'])),
                                                    e['num'], e['den']), icon='SORTTIME')
        L.operator_context = 'INVOKE_DEFAULT'
        op = L.operator('mixxer.reanalyze', text='Tempo...')
        op.action, op.seg = 'SEG_BPM', i
        op = L.operator('mixxer.seg_signature', text='Time Signature...')
        op.seg = i
        op = L.operator('mixxer.reanalyze', text='Double (x2)')
        op.action, op.seg = 'SEG_X2', i
        op = L.operator('mixxer.reanalyze', text='Halve (/2)')
        op.action, op.seg = 'SEG_HALF', i
        L.separator()
        op = L.operator('mixxer.jump', text='Go to Bar %d' % e['bar'], icon='PLAY')
        op.seconds = float(e['start'])
        if len(tm) > 1:
            op = L.operator('mixxer.reanalyze', text='Delete (join the part before)', icon='X')
            op.action, op.seg = 'SEG_DELETE', i


class MIXXER_MT_scope_meter(bpy.types.Menu):
    bl_label = 'Time Signature'
    bl_idname = 'MIXXER_MT_scope_meter'

    def draw(self, context):
        from .tempo_ui import METERS, SEG_SIGS
        sc = context.scene
        L = self.layout
        b = (transport.song(sc) or {}).get('beats') or {}
        tm = b.get('tempo_map') or []
        seg = transport.segment_at(sc) if b.get('mode') == 'MAP' and len(tm) > 1 else None
        if seg is not None:
            # a tempo map: the signature of the part under the playhead, or the whole song in one signature
            i = next((k for k, e in enumerate(tm) if abs(float(e['start']) - float(seg['start'])) < 1e-4), None)
            if i is not None:
                L.label(text='This part (bar %d)' % int(tm[i].get('bar', 1)))
                cur = (int(tm[i].get('num', 4)), int(tm[i].get('den', 4)))
                for n, d in SEG_SIGS:
                    op = L.operator('mixxer.reanalyze', text='%d/%d' % (n, d),
                                    icon='CHECKMARK' if (n, d) == cur else 'BLANK1')
                    op.action, op.seg, op.num, op.den = 'SEG_SIG', i, n, d
                L.separator()
                L.label(text='Whole song')
        q = transport.bpb(sc)
        for n, lab in METERS:
            op = L.operator('mixxer.reanalyze', text=lab, icon='CHECKMARK' if n == q and seg is None else 'BLANK1')
            op.action, op.beats = 'METER', n


class MIXXER_MT_scope_fx(bpy.types.Menu):
    bl_label = 'Visualizer'
    bl_idname = 'MIXXER_MT_scope_fx'

    def draw(self, context):
        z = _menu_zone()
        if z is None or 'layer' not in z.d:
            return
        L = self.layout
        for act, lab, icon in (('SELECT', 'Edit (Mixxer tab)', 'PROPERTIES'), ('TOGGLE', 'Show / Hide', 'HIDE_OFF'),
                               ('REMOVE', 'Remove', 'X')):
            op = L.operator('mixxer.scope_layer', text=lab, icon=icon)
            op.index, op.action = z.d['layer'], act


class MIXXER_MT_scope_add_fx(bpy.types.Menu):
    bl_label = 'Add Visualizer'
    bl_idname = 'MIXXER_MT_scope_add_fx'

    def draw(self, context):
        from .viz import layers
        z = _menu_zone() or next((v for k, v in MENU.items() if k != 'last'), None)
        ln = z.d.get('lane', 'mix') if z is not None else 'mix'
        for k, v in layers.STYLES.items():
            op = self.layout.operator('mixxer.scope_add_fx', text='%s from %s' % (v[1], stem_title(ln)))
            op.style, op.lane = k, ln


class MIXXER_MT_scope_send(bpy.types.Menu):
    bl_label = 'Send'
    bl_idname = 'MIXXER_MT_scope_send'

    def draw(self, context):
        z = _menu_zone()
        if z is None or 'ch' not in z.d or ctrl() is None:
            return
        L = self.layout
        ch = z.d['ch']
        L.label(text='%s  ·  gain %.2f' % (ch, gain(ch)), icon='DRIVER')
        for v in (0.0, 0.5, 1.0, 2.0):
            op = L.operator('mixxer.scope_gain', text='Gain %.1f%s' % (v, '  (off)' if v == 0 else
                                                                      '  (default)' if v == 1 else ''))
            op.ch, op.value = ch, v
        from . import studio
        if ch in studio.tunable_channels(context.scene):
            L.separator()
            L.operator('mixxer.scope_tune', text='Tune Detection', icon='KEYTYPE_KEYFRAME_VEC').ch = ch
        L.separator()
        op = L.operator('mixxer.scope_auto', text='Keyframe Gain at Playhead', icon='KEYFRAME_HLT')
        op.action, op.path = 'KEY', gain_path(ch)
        op = L.operator('mixxer.scope_auto', text='Clear Gain Automation', icon='KEYFRAME')
        op.action, op.path = 'CLEAR', gain_path(ch)
        L.prop(context.scene.mixxer_tx, 'auto_write', text='Automation Write')


class MIXXER_OT_scope_gain(bpy.types.Operator):
    """Set how hard this channel drives the visuals"""
    bl_idname = 'mixxer.scope_gain'
    bl_label = 'Send Gain'
    bl_options = {'REGISTER', 'UNDO'}
    ch: bpy.props.StringProperty()
    value: bpy.props.FloatProperty(min=0.0, max=4.0)

    def execute(self, context):
        set_gain(self.ch, self.value)
        auto_write(context, ctrl(), gain_path(self.ch))
        _redraw(context)
        return {'FINISHED'}


class MIXXER_OT_scope_auto(bpy.types.Operator):
    """Automation: keyframe a value at the playhead, or clear its keyframes"""
    bl_idname = 'mixxer.scope_auto'
    bl_label = 'Automation'
    bl_options = {'REGISTER', 'UNDO'}
    action: bpy.props.EnumProperty(items=[('KEY', 'Keyframe', ''), ('CLEAR', 'Clear', ''),
                                          ('KEY_LANE', 'Keyframe track', ''), ('CLEAR_LANE', 'Clear track', '')])
    path: bpy.props.StringProperty()
    lane: bpy.props.StringProperty()

    def execute(self, context):
        sc = context.scene
        ac = ctrl()
        if self.action == 'KEY':
            idb = ac if self.path.startswith('["') else sc
            try:
                idb.keyframe_insert(data_path=self.path, frame=sc.frame_current)
            except Exception as e:
                self.report({'WARNING'}, str(e))
                return {'CANCELLED'}
        elif self.action == 'CLEAR':
            clear_automation(context, [self.path])
        elif self.action == 'KEY_LANE':
            for ch in channels_of(sc, self.lane):
                if ac is not None:
                    ac.keyframe_insert(data_path=gain_path(ch), frame=sc.frame_current)
        else:
            clear_automation(context, lane_auto_paths(sc, self.lane))
        _redraw(context)
        return {'FINISHED'}


class MIXXER_MT_scope_view(bpy.types.Menu):
    bl_label = 'Audio Scope'
    bl_idname = 'MIXXER_MT_scope_view'

    def draw(self, context):
        L = self.layout
        sp = context.space_data
        tree = getattr(sp, 'node_tree', None)
        if tree is not None and getattr(tree, 'bl_idname', '') == av.TREE:
            L.props_enum(tree, 'mx_mode')
            if tree.mx_mode in ('TRACKS', 'SPECTROGRAM'):
                L.separator()
                L.prop_menu_enum(tree, 'mx_zoom')
                L.prop(tree, 'mx_follow')
                L.prop_menu_enum(tree, 'mx_swipe')
            if tree.mx_mode == 'TRACKS':
                L.prop(tree, 'mx_hits')
                L.prop(tree, 'mx_curves')
                L.prop(tree, 'mx_norm')
        L.separator()
        tx = context.scene.mixxer_tx
        L.prop(tx, 'quick_help')
        L.prop(tx, 'auto_write', text='Automation Write')
        L.operator('mixxer.scope_window', text='Open in a New Window', icon='WINDOW').mode = \
            tree.mx_mode if tree is not None and getattr(tree, 'bl_idname', '') == av.TREE else 'TRACKS'


class MIXXER_OT_scope_tune(bpy.types.Operator):
    """Pick this channel in Hit Detection (Studio panels)"""
    bl_idname = 'mixxer.scope_tune'
    bl_label = 'Tune Detection'
    ch: bpy.props.StringProperty()

    def execute(self, context):
        try:
            context.scene.mixxer_studio.channel = self.ch
        except Exception:
            return {'CANCELLED'}
        _redraw(context)
        return {'FINISHED'}


class MIXXER_MT_scope_track(bpy.types.Menu):
    bl_label = 'Track'
    bl_idname = 'MIXXER_MT_scope_track'

    def draw(self, context):
        z = _menu_zone()
        ln = z.d.get('lane', '') if z is not None else selected_track(context.scene)
        draw_track_menu(self.layout, context, ln)


def draw_track_menu(L, context, ln):
    sc = context.scene
    L.label(text=stem_title(ln), icon='NLA')
    st = av._strips(sc).get(ln)
    if st is not None:
        solo = solo_on(av._strips(sc))
        L.operator('mixxer.stem_mute', text='Unmute' if own_mute(st, solo) else 'Mute',
                   icon='MUTE_IPO_ON').name = st.name
        op = L.operator('mixxer.stem_solo', text='Solo (only this)', icon='SOLO_ON')
        op.name, op.exclusive = st.name, True
        L.prop(st, 'volume', text='Volume')
    L.separator()
    from . import studio
    tun = studio.tunable_channels(sc)
    for ch in channels_of(sc, ln):
        if ch in tun:
            L.operator('mixxer.scope_tune', text='Tune %s' % ch, icon='KEYTYPE_KEYFRAME_VEC').ch = ch
    if ln == 'bass':                    # the notes the bass plays: bass_note / bass_pitch (songnotes.py)
        op = L.operator('wm.call_panel', text='Bass Notes…', icon='SOUND')
        op.name, op.keep_open = 'MIXXER_PT_bass_notes_pop', True
    L.separator()
    op = L.operator('mixxer.scope_auto', text='Keyframe Sends at Playhead', icon='KEYFRAME_HLT')
    op.action, op.lane = 'KEY_LANE', ln
    op = L.operator('mixxer.scope_auto', text='Clear Track Automation', icon='KEYFRAME')
    op.action, op.lane = 'CLEAR_LANE', ln
    L.separator()
    from .viz import layers
    for k, v in layers.STYLES.items():
        op = L.operator('mixxer.scope_add_fx', text='Add %s from %s' % (v[1], stem_title(ln)), icon='ADD')
        op.style, op.lane = k, ln
    SEEN['track_menu_' + ln] = time.time()          # (timestamps only: tests subtract them)


class MIXXER_MT_inspector_add_fx(bpy.types.Menu):
    bl_label = 'Add Visualizer'
    bl_idname = 'MIXXER_MT_inspector_add_fx'

    def draw(self, context):
        from .viz import layers
        ln = selected_track(context.scene) or 'mix'
        for k, v in layers.STYLES.items():
            op = self.layout.operator('mixxer.scope_add_fx', text='%s from %s' % (v[1], stem_title(ln)))
            op.style, op.lane = k, ln


class MIXXER_OT_select_track(bpy.types.Operator):
    """Select this track: the Inspector, the mixer strip and the track header follow"""
    bl_idname = 'mixxer.select_track'
    bl_label = 'Select Track'
    lane: bpy.props.StringProperty()

    def execute(self, context):
        select_track(context, self.lane)
        _redraw(context)
        return {'FINISHED'}


class MIXXER_OT_viz_open(bpy.types.Operator):
    """Open this visualizer's controls (Logic's plug-in window)"""
    bl_idname = 'mixxer.viz_open'
    bl_label = 'Visual FX'
    index: bpy.props.IntProperty()

    def invoke(self, context, event):
        context.scene.mixxer.active_layer = self.index
        SEEN['viz_open_invoke'] = time.time()
        return context.window_manager.invoke_popup(self, width=560)

    def execute(self, context):
        context.scene.mixxer.active_layer = self.index
        return {'FINISHED'}

    def draw(self, context):
        SEEN['viz_open'] = time.time()
        draw_fx_window(self.layout, context)


def _flat_inputs(layout, mod):
    """A visualizer's geometry-node inputs, grouped under labels (popups can't hold collapsible panels)."""
    from . import ui
    tree = mod.node_group
    items = list(tree.interface.items_tree)
    panels = [i for i in items if i.item_type == 'PANEL']
    loose = [i for i in items if i.item_type == 'SOCKET' and i.in_out == 'INPUT'
             and not any(i.parent == p for p in panels) and i.socket_type not in ('NodeSocketGeometry',
                                                                                    'NodeSocketMaterial')]
    col = layout.column(align=True)
    for it in loose:
        ui._draw_input(col, mod, it)
    for p in panels:
        if p.name.startswith('Data'):
            continue
        socks = [i for i in items if i.item_type == 'SOCKET' and i.in_out == 'INPUT' and i.parent == p
                 and i.socket_type != 'NodeSocketMaterial']
        if not socks:
            continue
        layout.label(text=p.name)
        c = layout.column(align=True)
        for it in socks:
            ui._draw_input(c, mod, it)


class _Shim:
    def __init__(self, layout):
        self.layout = layout


def draw_fx_window(L, context):
    """The plug-in window: the visualizer's shape and motion inputs, its glow and colour, its audio reactions."""
    from . import ui
    from .viz import layers
    o = ui.active_layer(context)
    m = layers.viz_mod(o) if o is not None else None
    if m is None:
        L.label(text='No visualizer', icon='INFO')
        return
    row = L.row(align=True)
    row.label(text=o.name[3:], icon='GEOMETRY_NODES')
    row.prop(o, 'hide_viewport', text='', emboss=False)
    row.prop(o, 'hide_render', text='', emboss=False)
    cols = L.row()
    left = cols.column()
    _flat_inputs(left, m)
    right = cols.column()
    right.label(text='Glow & Colour', icon='COLOR')
    ui.draw_layer_color(_Shim(right.column()), context)
    right.separator()
    right.label(text='Audio Reactions', icon='DRIVER')
    ui.draw_layer_mod(_Shim(right.column()), context)


# ------------------------------------------------------------------------------------ the Inspector (Properties)
def draw_inspector(layout, context):
    """Logic's Inspector for the selected track: mute / solo, volume, React, its sends (the channels the visuals
    read, each with its gain, keyframe and tune buttons) and its Visual FX (the visualizers it drives)."""
    sc = context.scene
    D = av.song_data(sc)
    sts = av._strips(sc)
    if D is None or not sts:
        layout.label(text='Drop a song to see its tracks here', icon='INFO')
        return
    from . import fx, logicfx, studio, tracks
    lanes = [ln for ln in D.lanes if ln in sts] or [k for k in sts if k != 'sfx' and not tracks.is_track_lane(k)]
    auds = [t['key'] for t in tracks.user_tracks(sc) if t['key'] in sts]
    keys = [FOLDER] + lanes + ['sfx'] + auds + ['master'] + (['camera'] if hasattr(sc, 'mixxer_shots') else []) + \
        (['lights'] if hasattr(sc, 'mixxer_lights') else [])
    sel = selected_track(sc)
    ln = sel if sel in keys else (lanes[0] if lanes else FOLDER)
    g = layout.grid_flow(row_major=True, columns=3, even_columns=True, align=True)
    for key in keys:
        g.operator('mixxer.select_track', text='Song' if key == FOLDER else 'Camera' if key == 'camera' else
                   'Lights' if key == 'lights' else stem_title(key), depress=(key == ln),
                   icon='FILE_FOLDER' if key == FOLDER else 'VIEW_CAMERA' if key == 'camera' else
                   'LIGHT' if key == 'lights' else 'NONE').lane = key
    if ln == 'camera':
        from . import shots_ui
        shots_ui.draw_inspector(layout, context)
        return
    if ln == 'lights':
        from . import lightlines_ui
        lightlines_ui.draw_inspector(layout, context)
        return
    if ln == FOLDER:
        fm, fs = studio.song_flags(sc)
        box = layout.box()
        row = box.row(align=True)
        row.label(text=tracks.song_title(sc), icon='FILE_FOLDER')
        sub = row.row(align=True)
        sub.operator('mixxer.song_folder', text='M', depress=fm).action = 'MUTE'
        sub.operator('mixxer.song_folder', text='S', depress=fs).action = 'SOLO'
        col = box.column(align=True)
        col.operator('mixxer.song_folder', text='Close Folder' if tracks.folder_open(sc) else 'Open Folder',
                     icon='DISCLOSURE_TRI_DOWN' if tracks.folder_open(sc) else 'DISCLOSURE_TRI_RIGHT').action = 'TOGGLE'
        col.label(text='Folder volume %s dB (moves all of its tracks)' % fmt_db(lin_to_db(tracks.folder_volume(sc))),
                  icon='SPEAKER')
        col.operator('mixxer.song_folder', text='Folder Volume to 0 dB', icon='LOOP_BACK').action = 'RESET'
        col.label(text='%d tracks: %s' % (len(lanes), ', '.join(stem_title(x) for x in lanes)), icon='NLA')
        box.operator('mixxer.drop_sounds', text='New Audio Track...', icon='FILE_SOUND')
        box.operator('mixxer.reveal', text='Show Song Folder in Finder', icon='FILE_FOLDER').path = \
            tracks.song_dir(sc)
        return
    if ln == 'master':
        logicfx.draw_master_inspector(layout, context)
        layout.prop(sc.mixxer_studio, 'vis_follow', text='Visuals follow what you hear', icon='HIDE_OFF')
        return
    if ln == 'sfx':
        st = sts.get('sfx')
        if st is not None:
            row = layout.row(align=True)
            row.operator('mixxer.stem_mute', text='M', depress=own_mute(st, False)).name = st.name
            row.operator('mixxer.stem_solo', text='S', depress=bool(st.get('mx_solo'))).name = st.name
            row.prop(st, 'volume', text='Volume', slider=True)
        logicfx.draw_sfx_inspector(layout, context)
        logicfx.draw_fx_inspector(layout, context, 'sfx')
        return
    st = sts.get(ln)
    solo = solo_on(sts, sc)
    box = layout.box()
    row = box.row(align=True)
    is_aud = tracks.is_track_lane(ln)
    if is_aud:
        op = row.operator('mixxer.audio_track', text=stem_title(ln), icon='SOUND', emboss=False)
        op.action, op.key = 'RENAME', ln
    else:
        row.label(text=stem_title(ln), icon='NLA')
    if st is not None:
        um = own_mute(st, solo)
        sub = row.row(align=True)
        sub.scale_x = 1.1
        sub.operator('mixxer.stem_mute', text='M', depress=um).name = st.name
        op = sub.operator('mixxer.stem_solo', text='S', depress=bool(st.get('mx_solo')))
        op.name = st.name
    col = box.column(align=True)
    stp = sc.mixxer_studio
    if st is not None:
        r = col.row(align=True)
        r.prop(stp, 'volume_db', text='Volume dB', slider=True)
    r = col.row(align=True)
    r.prop(stp, 'react', text='React', slider=True)
    chans = channels_of(sc, ln)
    ac = ctrl()
    if chans and ac is not None:
        box.label(text='Sends: what the visuals read', icon='DRIVER')
        c2 = box.column(align=True)
        from . import studio
        tun = studio.tunable_channels(sc)
        meta = (bake.song_cached(sc) or {}).get('channels', {})
        for ch in chans:
            if ch + '_gain' not in ac.keys():
                continue
            r = c2.row(align=True)
            hits = meta.get(ch, {}).get('hits')
            r.prop(ac, gain_path(ch), text=ch + (' (%d)' % hits if hits else ''), slider=True)
            r.prop_decorator(ac, gain_path(ch))
            sub = r.row(align=True)
            sub.enabled = ch in tun
            sub.operator('mixxer.scope_tune', text='', icon='KEYTYPE_KEYFRAME_VEC').ch = ch
        from . import ssbridge          # what the channels drive (a StemSync scene's links, Base / Amount)
        ssbridge.draw_links(box, chans)
    if is_aud:
        regs = tracks.regions(sc, ln)
        box.label(text='Regions (%d): drag them in Tracks' % len(regs), icon='SEQ_STRIP_DUPLICATE')
        cr = box.column(align=True)
        sel_r = sc.get('mx_sel_region', '')
        for r in regs[:8]:
            a, b = tracks.region_time(sc, r)
            bar, beat, _, _ = transport.position(sc, a)
            rr = cr.row(align=True)
            rr.label(text='%s  ·  bar %d.%d  ·  %.2f s' % (r.name, bar, beat, b - a),
                     icon='RADIOBUT_ON' if r.name == sel_r else 'RADIOBUT_OFF')
            op = rr.operator('mixxer.track_region', text='', icon='X')
            op.action, op.name = 'DELETE', r.name
        rr = box.row(align=True)
        op = rr.operator('mixxer.drop_sounds', text='Add Files to Track', icon='ADD')
        op.track = ln
        op = rr.operator('mixxer.audio_track', text='', icon='TRIA_UP')
        op.action, op.key = 'UP', ln
        op = rr.operator('mixxer.audio_track', text='', icon='TRIA_DOWN')
        op.action, op.key = 'DOWN', ln
        op = rr.operator('mixxer.audio_track', text='', icon='TRASH')
        op.action, op.key = 'REMOVE', ln
    lays = layers_of(ln)
    box.label(text='3D visualizers this track drives', icon='GEOMETRY_NODES')
    c3 = box.column(align=True)
    for i, o in lays:
        r = c3.row(align=True)
        op = r.operator('mixxer.scope_layer', text='', icon='HIDE_ON' if o.hide_viewport else 'HIDE_OFF',
                        emboss=False)
        op.index, op.action = i, 'TOGGLE'
        r.operator('mixxer.viz_open', text=o.name[3:]).index = i
        op = r.operator('mixxer.scope_layer', text='', icon='X')
        op.index, op.action = i, 'REMOVE'
    if not lays:
        c3.label(text='None yet', icon='BLANK1')
    box.menu('MIXXER_MT_inspector_add_fx', text='Add Visualizer from %s' % stem_title(ln), icon='ADD')
    logicfx.draw_fx_inspector(layout, context, ln)
    tx = sc.mixxer_tx
    r = layout.row(align=True)
    r.prop(tx, 'auto_write', text='Automation Write', toggle=True, icon='REC')
    op = r.operator('mixxer.scope_auto', text='', icon='KEYFRAME_HLT')
    op.action, op.lane = 'KEY_LANE', ln
    op = r.operator('mixxer.scope_auto', text='', icon='KEYFRAME')
    op.action, op.lane = 'CLEAR_LANE', ln
    r2 = layout.row(align=True)
    r2.scale_y = 0.8
    r2.label(text='Keyframes on sends / React = Logic automation', icon='INFO')


CLASSES = [MIXXER_OT_scope_layer, MIXXER_OT_scope_add_fx, MIXXER_OT_scope_section, MIXXER_OT_scope_tune,
           MIXXER_OT_scope_auto, MIXXER_OT_scope_gain, MIXXER_OT_select_track, MIXXER_OT_viz_open,
           MIXXER_MT_scope_section, MIXXER_MT_chord_lane, MIXXER_MT_scope_tempo,
           MIXXER_MT_tempo_seg,
           MIXXER_MT_scope_meter,
           MIXXER_MT_scope_fx, MIXXER_MT_scope_add_fx, MIXXER_MT_scope_send, MIXXER_MT_scope_track,
           MIXXER_MT_scope_view, MIXXER_MT_inspector_add_fx]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    from . import logicfx
    logicfx.register()
    _cam_hints()


def unregister():
    from . import logicfx
    logicfx.unregister()
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
