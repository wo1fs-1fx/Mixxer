"""Live mode: the visualizers follow whatever this Mac is playing (SoundCloud or YouTube in Chrome, Spotify, Music
...), one app's audio, or an input device - no song file needed.

  mixxer-audiotap   a small helper inside Mixxer.app (launcher/mixxer_audiotap.m): a Core Audio process tap
                    (macOS 14.2+) streams what the Mac plays to Mixxer as raw float32 stereo; nothing is recorded
  engine/live_dsp   works out, a video frame at a time, what the song analysis bakes: the waveform, the spectrum,
                    kick / snare / hat hits, levels, a live tempo and beat (phase-locked: it never jumps back),
                    energy and drops
  this module       writes that into the same MX_DATA_* meshes and AUDIO_CTRL channels a song uses, so every Look,
                    environment, driver, Visual FX and the beat camera work as they are

The timeline loops over frames 1..1080 (45 s at 24 fps, exactly 24 bars at 128 BPM; the length can be changed), but
nothing depends on the loop point: the data meshes hold the last 16 s of audio with 'now' at a fixed index and every
layer's Start Frame follows the playhead, so the beat count, the camera's 4/4 orbit and every trail run on across the
wrap. Drivers that use the frame number (an ocean's waves, a drifting aurora) read a continuous clock while live.

Starting keeps the loaded song aside (its data meshes, AUDIO_CTRL's animation, the frame range, markers, Song Scenes,
the section cameras) and mutes Blender's own audio (the Mac already plays the music); Stop puts it all back.
"""
import atexit
import json
import math
import os
import queue
import re
import subprocess
import threading
import time

import bpy
import numpy as np
from bpy.app.handlers import persistent
from bpy.props import EnumProperty, IntProperty, StringProperty

from . import bake
from .engine import live_dsp

HIST_S = 16.0                 # seconds of history the data meshes keep before 'now'
AHEAD = 6                     # frames after 'now' (now held; the waveform mirrored)
LOOP_DEFAULT = 1080
WAVE_SR = live_dsp.WAVE_SR
BANDS = live_dsp.N_BANDS
DATA_OBJS = ('MX_DATA_Chan', 'MX_DATA_Spec', 'MX_DATA_Wave')
FLAG = 'mx_live'
STASH = 'mx_live_stash'
CLOCK = 'mx_clock'
CLK_VAR = 'mx_clk'
CH_LIVE = ['kick', 'snare', 'hats', 'bass', 'mids', 'highs', 'level', 'mix', 'kick_acc', 'beat', 'beat_pulse',
           'bar_pulse', 'bar', 'bright', 'width', 'energy', 'drop', 'build', 'section']
# a song's stems have channels of their own; live there is one mix, so these follow its frequency bands
CH_STAND = ['drums', 'vocals', 'vocals_gate', 'other', 'guitar', 'keys', 'synth', 'bass_hit', 'other_hit',
            'synth_hit', 'keys_hit', 'guitar_hit', 'toms', 'cymbals']
ALL_CH = CH_LIVE + CH_STAND
HIT_CH = {'kick', 'snare', 'hats', 'bass_hit', 'other_hit', 'synth_hit', 'keys_hit', 'guitar_hit', 'toms', 'cymbals'}
# visualizers set to a stem show the matching band of the mix (Hz: low, high; 0 = open); the drum pieces (Split
# Drums) theirs
WAVE_BANDS = {'drums': None, 'bass': (0.0, 220.0), 'vocals': (300.0, 3000.0), 'other': (1200.0, 0.0),
              'guitar': (200.0, 3500.0), 'keys': (200.0, 3500.0), 'kick': (0.0, 150.0), 'snare': (150.0, 5000.0),
              'toms': (60.0, 1000.0), 'hats': (6000.0, 0.0), 'cymbals': (4000.0, 0.0)}
SPEC_BANDS = {'drums': None, 'bass': (0.0, 250.0), 'vocals': (250.0, 4000.0), 'other': (1000.0, 20000.0),
              'guitar': (150.0, 5000.0), 'keys': (150.0, 6000.0), 'kick': (0.0, 160.0), 'snare': (150.0, 6000.0),
              'toms': (60.0, 1200.0), 'hats': (5000.0, 20000.0), 'cymbals': (3000.0, 20000.0)}
FRAME_RE = re.compile(r'\bframe\b')
CLK_RE = re.compile(r'\b%s\b' % CLK_VAR)

APP_NAMES = {'com.google.Chrome': 'Google Chrome', 'com.google.Chrome.canary': 'Chrome Canary',
             'com.apple.Safari': 'Safari', 'com.apple.WebKit.GPU': 'Safari / web audio',
             'org.mozilla.firefox': 'Firefox', 'com.microsoft.edgemac': 'Microsoft Edge',
             'company.thebrowser.Browser': 'Arc', 'com.brave.Browser': 'Brave', 'com.operasoftware.Opera': 'Opera',
             'com.vivaldi.Vivaldi': 'Vivaldi', 'com.spotify.client': 'Spotify', 'com.apple.Music': 'Music',
             'com.apple.podcasts': 'Podcasts', 'com.apple.TV': 'TV', 'com.apple.QuickTimePlayerX': 'QuickTime Player',
             'org.videolan.vlc': 'VLC', 'com.tidal.desktop': 'TIDAL', 'com.amazon.music': 'Amazon Music',
             'com.deezer.deezer-desktop': 'Deezer', 'com.apple.logic10': 'Logic Pro', 'com.ableton.live': 'Ableton Live',
             'com.image-line.flstudio': 'FL Studio', 'com.native-instruments.Traktor': 'Traktor',
             'com.serato.seratodj': 'Serato DJ', 'com.rekordbox.app': 'rekordbox', 'com.hnc.Discord': 'Discord',
             'us.zoom.xos': 'zoom.us', 'com.apple.FaceTime': 'FaceTime', 'com.tinyspeck.slackmacgap': 'Slack'}
HIDDEN_APPS = ('com.apple.coreaudiod', 'com.apple.audio', 'com.apple.CoreSpeech', 'com.apple.siri',
               'com.apple.controlcenter', 'com.apple.systemsound', 'com.apple.accessibility', 'com.apple.loginwindow',
               'com.apple.universalcontrol', 'com.apple.dock', 'com.apple.notificationcenterui', 'com.apple.Speech',
               'com.apple.speech', 'com.apple.WindowManager', 'com.apple.voicebankingd', 'com.apple.avconference',
               'com.apple.assistant', 'com.apple.CoreAudio', 'com.apple.cmio', 'com.mixxer.app',
               'org.blenderfoundation.blender')


# ====================================================================================== the helper
def helper_path():
    """mixxer-audiotap: next to Mixxer's own binary (Mixxer.app/Contents/MacOS), MX_AUDIOTAP, or bin/ here."""
    for p in (os.environ.get('MX_AUDIOTAP', ''),
              os.path.join(os.path.dirname(bpy.app.binary_path or ''), 'mixxer-audiotap'),
              os.path.join(os.path.dirname(os.path.abspath(__file__)), 'bin', 'mixxer-audiotap')):
        if p and os.path.isfile(p) and os.access(p, os.X_OK):
            return p
    return None


def _args(source):
    if source.startswith('APP:'):
        return ['--app', source[4:]]
    if source.startswith('DEV:'):
        return ['--device', source[4:]]
    if source.startswith('FILE:'):
        return ['--file', source[5:], '--loop']
    return ['--system', '--exclude-pid', str(os.getpid())]


_LIST = {'data': None, 't': 0.0, 'busy': False, 'err': '', 'dirty': False}


def refresh_sources(wait=False, max_age=None):
    """Ask the helper which apps play audio, which input devices there are and what the permissions say
    (`--list`: no prompt, about 0.1 s). In a thread unless `wait`."""
    if max_age is not None and _LIST['data'] is not None and time.time() - _LIST['t'] < max_age:
        return
    if _LIST['busy']:
        return
    hp = helper_path()
    if hp is None:
        _LIST.update(err='The live audio helper is missing', t=time.time())
        return

    def run():
        try:
            r = subprocess.run([hp, '--list'], capture_output=True, text=True, timeout=15)
            d = json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else None
            _LIST.update(data=d if d is not None else _LIST['data'], t=time.time(),
                         err='' if d is not None else (r.stderr or 'no answer').strip()[:200])
        except Exception as e:
            _LIST.update(err=str(e)[:200], t=time.time())
        finally:
            _LIST['busy'] = False
            _LIST['dirty'] = True
    _LIST['busy'] = True
    if wait:
        run()
    else:
        threading.Thread(target=run, daemon=True).start()


def app_name(bundle):
    if bundle in APP_NAMES:
        return APP_NAMES[bundle]
    last = bundle.split('.')[-1] if bundle else '?'
    return last[:1].upper() + last[1:]


def _hidden(bundle):
    """System processes that play sounds (alerts, Siri, the login window ...) aren't sources to offer; Apple's own
    players (Music, Safari, QuickTime ...) are."""
    if not bundle:
        return True
    if bundle in APP_NAMES:
        return False
    return bundle.startswith('com.apple') or '.' not in bundle or any(bundle.startswith(h) for h in HIDDEN_APPS)


def source_label(source):
    if not source or source == 'SYSTEM':
        return 'Everything this Mac plays'
    if source.startswith('APP:'):
        return app_name(source[4:])
    if source.startswith('DEV:'):
        for i in (_LIST.get('data') or {}).get('inputs') or []:
            if i.get('uid') == source[4:]:
                return i.get('name') or 'Input device'
        return 'Input device'
    if source.startswith('FILE:'):
        return 'Test file: ' + os.path.basename(source[5:])
    return source


def source_choices(current=None):
    """[(id, label, description, icon)]: everything, the apps playing (or known players that are open), inputs."""
    out = [('SYSTEM', 'Everything this Mac plays', 'All the sound this Mac plays (Chrome, Safari, Spotify, Music ...),'
            ' except Mixxer itself', 'WORLD')]
    d = _LIST.get('data') or {}
    apps = [a for a in (d.get('apps') or []) if not _hidden(a.get('bundle', ''))]
    apps = [a for a in apps if a.get('playing') or a.get('bundle') in APP_NAMES]
    apps.sort(key=lambda a: (not a.get('playing'), app_name(a['bundle']).lower()))
    seen = set()
    for a in apps:
        b = a['bundle']
        seen.add('APP:' + b)
        out.append(('APP:' + b, app_name(b) + (' (playing)' if a.get('playing') else ''),
                    'Only what %s plays' % app_name(b), 'PLAY_SOUND' if a.get('playing') else 'SPEAKER'))
    for i in d.get('inputs') or []:
        sid = 'DEV:' + i.get('uid', '')
        seen.add(sid)
        out.append((sid, i.get('name', 'Input'), 'An input device (a microphone, an interface, BlackHole or Loopback '
                    'carrying another app\'s sound)', 'REC'))
    for tf in [p for p in os.environ.get('MX_LIVE_TEST_FILE', '').split('|') if p]:
        out.append(('FILE:' + tf, 'Test file: ' + os.path.basename(tf), 'An audio file played silently in real time '
                    '(for tests)', 'FILE_SOUND'))
        seen.add('FILE:' + tf)
    if current and current != 'SYSTEM' and current not in seen:
        out.append((current, source_label(current) + (' (not playing)' if current.startswith('APP:') else ''),
                    'The source picked last time', 'SPEAKER'))
    return out


# ====================================================================================== session state
class StreamRing:
    """Stereo float32 frames from the helper (a reader thread pushes, the frame handler takes)."""

    def __init__(self, frames=1 << 20):
        self.n = int(frames)
        self.buf = np.zeros((self.n, 2), np.float32)
        self.w = 0
        self.r = 0
        self.t_last = 0.0
        self.lock = threading.Lock()

    def push(self, x):
        k = len(x)
        if k == 0:
            return
        with self.lock:
            if k > self.n:
                x = x[-self.n:]
                self.w += k - self.n
                k = self.n
            i = self.w % self.n
            e = min(self.n, i + k)
            self.buf[i:e] = x[:e - i]
            if e - i < k:
                self.buf[:k - (e - i)] = x[e - i:]
            self.w += k
            if self.w - self.r > self.n:
                self.r = self.w - self.n
            self.t_last = time.monotonic()

    def take(self, hold=0):
        """Everything that arrived since the last take, except the newest `hold` frames (the visual delay)."""
        with self.lock:
            avail = self.w - self.r - max(0, int(hold))
            if avail <= 0:
                return np.zeros((0, 2), np.float32)
            i = self.r % self.n
            e = i + avail
            out = self.buf[i:e].copy() if e <= self.n else np.concatenate([self.buf[i:], self.buf[:e - self.n]])
            self.r += avail
            return out


def Buffers(fps):
    return live_dsp.LiveBuffers(fps, len(ALL_CH), HIST_S, AHEAD, BANDS, WAVE_SR)


class _State:
    def __init__(self):
        self.reset()

    def reset(self):
        self.proc = None
        self.ring = None
        self.events = queue.Queue()
        self.stop_evt = threading.Event()
        self.an = None
        self.B = None
        self.rate = 0.0
        self.scene = ''
        self.source = ''
        self.label = ''
        self.running = False
        self.last_frame = None
        self.clock = 0.0              # frames since live started, continuous across the loop
        self.clock_s = 0.0
        self.status = ''
        self.error = ''
        self.hint = ''
        self.perm = ''
        self.bpm = 0.0
        self.beat = 0.0
        self.level = 0.0
        self.level_db = -120.0
        self.locked = 0.0
        self.silent_for = 0.0
        self.tick = 0
        self.frames = 0
        self.t_start = 0.0
        self.t_song = 0.0
        self.t_scan = 0.0
        self.t_audio = 0.0
        self.mods = []
        self.want_wave = set()
        self.want_spec = set()
        self.bands = {}
        self.spec_masks = {}
        self.orb = None
        self.cpu = []
        self.errors = 0
        self.exit_code = None
        self.fxp = None               # (v39: an FX Playlist preset's FX Drive, played live - fxdrive.Live)
        self.fxp_err = False
        self.fxp_locked = False       # (v40: on the live beat clock once the tempo has locked on)


L = _State()


def active(scene):
    """The scene is in live mode (streaming, or stopped with its song kept aside)."""
    return bool(scene is not None and scene.get(FLAG))


def running(scene=None):
    return L.running and (scene is None or scene.name == L.scene)


def tick():
    """A counter that moves on every live frame (2D views rebuild their data from it)."""
    return L.tick if L.running else 0


def timing(scene):
    """(seconds since live started, beat count, BPM) while this scene streams, else None."""
    if L.running and L.an is not None and scene is not None and scene.name == L.scene:
        return L.clock_s, L.beat, L.bpm
    return None


# ====================================================================================== the live scene
def _plain(v):
    if hasattr(v, 'to_dict'):
        return v.to_dict()
    if hasattr(v, 'to_list'):
        return v.to_list()
    if isinstance(v, (int, float, str, bool)) or v is None:
        return v
    try:
        return list(v)
    except Exception:
        return None


def _fps(scene):
    return float(scene.render.fps) / float(scene.render.fps_base or 1.0)


def _ctrl(create=False):
    ctrl = bpy.data.objects.get(bake.CTRL)
    if ctrl is None and create:
        ctrl = bpy.data.objects.new(bake.CTRL, None)
        ctrl.empty_display_type = 'SPHERE'
        ctrl.empty_display_size = 0.2
        bake._coll(bake.CTRL_COLL).objects.link(ctrl)
        ctrl.hide_render = True
        ctrl.hide_viewport = True
    return ctrl


def _live_song(scene, label, bpm=120.0):
    fps = _fps(scene)
    n = int(scene.mixxer_live.loop_frames)
    chans = {}
    for nm in ALL_CH:
        kind = 'HITS' if nm in HIT_CH else 'BEAT' if nm in ('beat', 'beat_pulse', 'bar_pulse', 'bar') else 'LEVEL'
        chans[nm] = {'kind': kind, 'live': True}
    return {'name': 'Live: ' + label, 'live': True, 'duration': n / fps, 'fps': fps, 'n_frames': n,
            'beats': {'bpm': round(float(bpm), 2), 'mode': 'LIVE', 'beats_per_bar': 4, 'beat0_time': 0.0},
            'sections': [], 'sources': [{'role': 'MIX', 'label': label, 'path': ''}], 'wave_sr': WAVE_SR,
            'channels': chans, 'loudness': {}}


def _build_data(scene, B, start):
    common = {'mx_frames': B.nF, 'mx_start': int(start), 'mx_fps': B.fps, 'mx_bands': BANDS,
              'mx_wave_sr': float(WAVE_SR), 'mx_live': 1}
    o_ch = bake._data_mesh('MX_DATA_Chan', B.nF, {'ch_' + n: B.C[i] for i, n in enumerate(ALL_CH)}, common)
    o_sp = bake._data_mesh('MX_DATA_Spec', B.nF * BANDS, {'spec_mix': B.S.ravel()}, common)
    o_wv = bake._data_mesh('MX_DATA_Wave', B.nW, dict(B.W), dict(common, mx_wave_count=B.nW))
    for o in (o_ch, o_sp, o_wv):
        o.data[FLAG] = 1
    return o_ch, o_sp, o_wv


def _driver_ids():
    for coll in (bpy.data.objects, bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.node_groups,
                 bpy.data.worlds, bpy.data.lights, bpy.data.cameras, bpy.data.scenes):
        for idb in coll:
            yield idb
            nt = getattr(idb, 'node_tree', None)
            if nt is not None:
                yield nt


def patch_frame_drivers(ctrl):
    """Drivers that use the frame number read the live clock instead (AUDIO_CTRL["mx_clock"]: frames since live
    started, running on across the loop point). -> how many were changed."""
    n = 0
    for idb in _driver_ids():
        ad = getattr(idb, 'animation_data', None)
        if ad is None:
            continue
        for fc in ad.drivers:
            d = fc.driver
            if d.type != 'SCRIPTED' or d.variables.get(CLK_VAR) is not None or not FRAME_RE.search(d.expression):
                continue
            v = d.variables.new()
            v.name = CLK_VAR
            v.type = 'SINGLE_PROP'
            v.targets[0].id_type = 'OBJECT'
            v.targets[0].id = ctrl
            v.targets[0].data_path = '["%s"]' % CLOCK
            d.expression = FRAME_RE.sub(CLK_VAR, d.expression)
            n += 1
    return n


def unpatch_frame_drivers():
    n = 0
    for idb in _driver_ids():
        ad = getattr(idb, 'animation_data', None)
        if ad is None:
            continue
        for fc in ad.drivers:
            d = fc.driver
            v = d.variables.get(CLK_VAR)
            if v is None:
                continue
            d.expression = CLK_RE.sub('frame', d.expression)
            d.variables.remove(v)
            n += 1
    return n


def _frame_timeline():
    """The timeline shows the frame range (the loop while live, the song after)."""
    try:
        for w in bpy.context.window_manager.windows:
            for a in w.screen.areas:
                if a.type != 'DOPESHEET_EDITOR':
                    continue
                reg = next((r for r in a.regions if r.type == 'WINDOW'), None)
                if reg is not None:
                    with bpy.context.temp_override(window=w, area=a, region=reg):
                        bpy.ops.action.view_all()
    except Exception:
        pass


def enter(scene):
    """Put the scene in live mode: the song (if any) set aside, live data meshes, the loop, Blender's audio off."""
    from . import orbits, scenes
    from .viz import groups, layers, scene as stage
    fps = _fps(scene)
    st = scene.mixxer_live
    stash = {'v': 1, 'song': scene.get('mixxer_song'), 'dir': scene.get('mixxer_dir', ''),
             'frames': [scene.frame_start, scene.frame_end, scene.frame_current],
             'preview': [bool(scene.use_preview_range), scene.frame_preview_start, scene.frame_preview_end],
             'sync': scene.sync_mode, 'volume': float(scene.audio_volume), 'meshes': {}, 'objprops': {},
             'created': [], 'markers': [], 'scene_cams': False, 'chord_colors': False}
    # section markers
    names = set(scene.get('mx_markers', []) or [])
    for m in list(scene.timeline_markers):
        if m.name in names:
            stash['markers'].append([m.name, int(m.frame)])
            scene.timeline_markers.remove(m)
    stash['mx_markers'] = list(scene.get('mx_markers', []) or [])
    # the song's data meshes go aside (kept by a fake user)
    for nm in DATA_OBJS:
        o = bpy.data.objects.get(nm)
        if o is None:
            stash['created'].append(nm)
            continue
        stash['objprops'][nm] = {k: _plain(o[k]) for k in o.keys() if k.startswith('mx_')}
        me = o.data
        if me is not None:
            stash['fake_' + nm] = bool(me.use_fake_user)
            me.name = nm + '.song'
            me.use_fake_user = True
            stash['meshes'][nm] = me.name
    # AUDIO_CTRL: its keyed channels go quiet (the action aside); live writes the values every frame
    ctrl = _ctrl()
    stash['ctrl_created'] = ctrl is None
    ctrl = ctrl or _ctrl(create=True)
    stash['ctrl_keys'] = {k: _plain(ctrl[k]) for k in ctrl.keys()}
    ad = ctrl.animation_data
    if ad is not None and ad.action is not None:
        act = ad.action
        stash['ctrl_action'] = act.name
        stash['ctrl_action_fake'] = bool(act.use_fake_user)
        stash['ctrl_slot'] = ad.action_slot.identifier if ad.action_slot is not None else ''
        act.use_fake_user = True
        ad.action = None
    # Song Scenes follow a song's sections: off while live
    try:
        stash['scene_cams'] = scenes.cams_on(scene)
        stash['chord_colors'] = scenes.chords_on(scene)
        if stash['scene_cams']:
            scenes.section_cameras(scene, False)
        if stash['chord_colors']:
            scenes.chord_colors(scene, False)
    except Exception as e:
        print('Mixxer live: song scenes', e)
    scene[FLAG] = 1
    try:                                   # section cameras need a song: off while live (their settings stay)
        from . import sectioncams
        sectioncams.apply(scene)
    except Exception as e:
        print('Mixxer live: section cameras', e)
    # the stage and a Look, if the file has none yet
    stash['stage_created'] = bpy.data.objects.get('CAM_Mixxer') is None
    if stash['stage_created']:
        stage.build_stage(scene.mixxer.palette if scene.mixxer.palette != 'CUSTOM' else 'BLOOD', int(round(fps)))
        fps = _fps(scene)
    groups.ensure_all()
    # the loop
    scene.frame_start = 1
    scene.frame_end = max(2, int(st.loop_frames))
    scene.frame_current = 1
    scene.use_preview_range = False
    scene.sync_mode = 'FRAME_DROP'
    scene.audio_volume = 0.0
    # live data
    B = Buffers(fps)
    start = scene.frame_current - B.M
    _build_data(scene, B, start)
    L.B = B
    for i, nm in enumerate(ALL_CH):
        ctrl[nm] = 0.0
        if nm + '_gain' not in ctrl.keys():
            ctrl[nm + '_gain'] = 1.0
            try:
                ctrl.id_properties_ui(nm + '_gain').update(min=0.0, max=4.0, soft_min=0.0, soft_max=4.0,
                                                          description='Intensity of %s' % nm)
            except Exception:
                pass
    ctrl['mx_channels'] = list(ALL_CH)
    ctrl['mx_start'] = int(start)
    ctrl['mx_fps'] = fps
    ctrl['mx_bpb'] = 4
    ctrl[CLOCK] = float(scene.frame_current)
    scene['mixxer_song'] = json.dumps(_live_song(scene, source_label(st.source)), default=float)
    scene['mixxer_dir'] = ''
    if not layers.layer_objects():
        look = scene.mixxer.auto_look if scene.mixxer.auto_look not in ('KEEP', '') else 'RIBBONS'
        try:
            layers.apply_look(look)
        except Exception as e:
            print('Mixxer live: look', e)
            layers.apply_look('RIBBONS')
    layers.rewire_all()
    c = orbits.ctrl()
    if c is not None:
        orbits._drop_phase(c)          # the auto orbit turns live (see _orbit)
        try:
            stage.pivot_driver(c)      # (a file without a song had no AUDIO_CTRL for the camera to follow)
        except Exception:
            pass
        if orbits.preset(scene) == 'AUTO':
            c['mode'] = 4
    stash['drivers'] = patch_frame_drivers(ctrl)
    scene[STASH] = json.dumps(stash, default=float)
    if stash['stage_created']:
        try:
            from .ui import view_setup
            view_setup(rendered=True, frame_all=True)
        except Exception:
            pass
    _frame_timeline()
    return stash


def leave(scene):
    """Back to how the scene was before live mode (the song, if there was one)."""
    from . import orbits, scenes
    from .viz import layers
    try:
        stash = json.loads(scene.get(STASH) or '{}')
    except Exception:
        stash = {}
    unpatch_frame_drivers()
    created = set(stash.get('created') or [])
    for nm in DATA_OBJS:
        o = bpy.data.objects.get(nm)
        live_me = o.data if o is not None else None
        if nm in created:
            if o is not None:
                bpy.data.objects.remove(o)
            if live_me is not None and live_me.users == 0:
                bpy.data.meshes.remove(live_me)
            continue
        sm = bpy.data.meshes.get((stash.get('meshes') or {}).get(nm, ''))
        if o is not None and sm is not None:
            o.data = sm
            sm.use_fake_user = bool(stash.get('fake_' + nm, False))
            if live_me is not None and live_me != sm and live_me.users == 0:
                bpy.data.meshes.remove(live_me)
            sm.name = nm
        if o is not None:
            props = (stash.get('objprops') or {}).get(nm)
            if props is not None:
                for k in [k for k in o.keys() if k.startswith('mx_')]:
                    del o[k]
                for k, v in props.items():
                    if v is not None:
                        o[k] = v
    ctrl = _ctrl()
    if ctrl is not None:
        keys = stash.get('ctrl_keys') or {}
        for k in list(ctrl.keys()):
            if k in keys:
                continue
            if k in ALL_CH:
                ctrl[k] = 0.0           # (drivers may read it: keep it, silent)
            elif k == 'mx_bpb':
                ctrl[k] = 4             # (the camera's orbit driver divides by it)
            elif not k.endswith('_gain'):
                del ctrl[k]
        for k, v in keys.items():
            if v is not None:
                try:
                    ctrl[k] = v
                except Exception:
                    pass
        act = bpy.data.actions.get(stash.get('ctrl_action') or '')
        if act is not None:
            ad = ctrl.animation_data or ctrl.animation_data_create()
            ad.action = act
            if ad.action_slot is None:
                slot = next((s for s in act.slots if s.identifier == stash.get('ctrl_slot')), None) or \
                    (act.slots[0] if len(act.slots) else None)
                if slot is not None:
                    try:
                        ad.action_slot = slot
                    except Exception:
                        pass
            act.use_fake_user = bool(stash.get('ctrl_action_fake', False))
        ctrl.update_tag()
    fr = stash.get('frames')
    if fr:
        scene.frame_start, scene.frame_end = int(fr[0]), int(fr[1])
    pv = stash.get('preview')
    if pv:
        scene.frame_preview_start, scene.frame_preview_end = int(pv[1]), int(pv[2])
        scene.use_preview_range = bool(pv[0])
    if stash.get('sync'):
        try:
            scene.sync_mode = stash['sync']
        except Exception:
            pass
    scene.audio_volume = float(stash.get('volume', 1.0))
    if stash.get('song'):
        scene['mixxer_song'] = stash['song']
        scene['mixxer_dir'] = stash.get('dir', '')
    else:
        for k in ('mixxer_song', 'mixxer_dir'):
            if k in scene.keys():
                del scene[k]
    names = []
    for nm, f in stash.get('markers') or []:
        names.append(scene.timeline_markers.new(nm, frame=int(f)).name)
    if stash.get('mx_markers') is not None:
        scene['mx_markers'] = names or list(stash.get('mx_markers') or [])
    for k in (FLAG, STASH):
        if k in scene.keys():
            del scene[k]
    layers.rewire_all()
    try:
        if stash.get('scene_cams'):
            scenes.section_cameras(scene, True)
        if stash.get('chord_colors'):
            scenes.chord_colors(scene, True)
        orbits.apply(scene)
    except Exception as e:
        print('Mixxer live: song cameras', e)
    try:
        from . import sectioncams
        sectioncams.after_song(scene)
    except Exception as e:
        print('Mixxer live: section cameras', e)
    if fr:
        scene.frame_set(int(fr[2]))
    _frame_timeline()
    L.B = None
    L.fxp = None
    L.fxp_locked = False
    if scene.get('mx_fxp') or scene.get('mx_fuse'):     # (v39: the FX Playlist preset plays the song's values
        try:                                            # again; v42: a Fusion Mix's drive too)
            from .viz import fxplaylist
            fxplaylist.rekey(scene)
        except Exception as e:
            print('Mixxer live: FX Drive back to the song', e)


# ====================================================================================== start / stop
def _reader_audio(proc, ring, stop):
    fd = proc.stdout.fileno()
    rem = b''
    while not stop.is_set():
        try:
            b = os.read(fd, 1 << 16)
        except OSError:
            break
        if not b:
            break
        if rem:
            b, rem = rem + b, b''
        n = len(b) - (len(b) % 8)
        if n < len(b):
            rem = b[n:]
        if n:
            ring.push(np.frombuffer(b, dtype='<f4', count=n // 4).reshape(-1, 2))


def _reader_events(proc, q, stop):
    for line in iter(proc.stderr.readline, b''):
        s = line.decode('utf-8', 'replace').strip()
        if s:
            try:
                ev = json.loads(s)
                if not isinstance(ev, dict):
                    raise ValueError
            except Exception:
                ev = {'event': 'log', 'message': s}
            q.put(ev)
        if stop.is_set():
            break


def _kill():
    p = L.proc
    L.stop_evt.set()
    if p is not None:
        try:
            if p.stdin:
                p.stdin.close()
        except Exception:
            pass
        try:
            p.terminate()
            p.wait(timeout=1.5)
        except Exception:
            try:
                p.kill()
            except Exception:
                pass
    L.proc = None


atexit.register(_kill)


def _spawn(source):
    hp = helper_path()
    if hp is None:
        return False, 'The live audio helper (mixxer-audiotap) is missing: rebuild Mixxer.app'
    L.stop_evt = threading.Event()
    L.events = queue.Queue()
    L.ring = StreamRing()
    try:
        L.proc = subprocess.Popen([hp] + _args(source), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, bufsize=0, close_fds=True)
    except Exception as e:
        L.proc = None
        return False, 'Could not start the live audio helper: %s' % e
    for fn, a in ((_reader_audio, (L.proc, L.ring, L.stop_evt)), (_reader_events, (L.proc, L.events, L.stop_evt))):
        threading.Thread(target=fn, args=a, daemon=True).start()
    return True, ''


def start(context, source=None):
    """-> (ok, message). Puts the scene in live mode (if it isn't yet) and starts streaming `source`
    ('SYSTEM', 'APP:<bundle id>', 'DEV:<uid>', 'FILE:<path>'; default: the scene's choice)."""
    from . import jobs
    from .output import rendering
    sc = context.scene
    st = sc.mixxer_live
    if rendering():
        return False, 'Wait for the render to finish'
    if jobs.busy(sc):
        return False, 'Mixxer is still working on the last import'
    if helper_path() is None:
        return False, 'The live audio helper (mixxer-audiotap) is missing: rebuild Mixxer.app'
    src = source or st.source or 'SYSTEM'
    if L.running:
        _kill()
        L.running = False
    if L.scene and L.scene != sc.name:
        other = bpy.data.scenes.get(L.scene)
        if other is not None and active(other):
            leave(other)
    same = L.scene == sc.name
    keep_orb, keep_clock = (L.orb, L.clock) if same else (None, 0.0)
    L.reset()
    st.source = src
    if not active(sc):
        enter(sc)                                   # (sets L.B)
    else:                                           # streaming again in a live scene (another source, a reload)
        L.B = Buffers(_fps(sc))
        o, w = bpy.data.objects.get('MX_DATA_Chan'), bpy.data.objects.get('MX_DATA_Wave')
        if o is None or w is None or not o.data.get(FLAG) or len(o.data.vertices) != L.B.nF or \
                len(w.data.vertices) != L.B.nW:
            _build_data(sc, L.B, sc.frame_current - L.B.M)
            from .viz import layers
            layers.rewire_all()
    L.orb = keep_orb
    L.clock = keep_clock or float(sc.frame_current)
    L.scene = sc.name
    L.source = src
    L.label = source_label(src)
    ok, msg = _spawn(src)
    if not ok:
        L.error = msg
        return False, msg
    L.running = True
    L.t_start = time.time()
    L.status = 'Starting: %s' % L.label
    _scan(sc, force=True)
    if not bpy.app.timers.is_registered(_watch):
        bpy.app.timers.register(_watch, first_interval=0.1, persistent=True)
    _play(context)
    return True, 'Streaming %s' % L.label


def _play(context):
    scr = getattr(context, 'screen', None)
    if scr is None or scr.is_animation_playing:
        return
    try:
        win = context.window or context.window_manager.windows[0]
        with context.temp_override(window=win):
            bpy.ops.screen.animation_play()
    except Exception as e:
        print('Mixxer live: play', e)


def stop(scene=None, restore=True, context=None):
    """Stop streaming; restore: back to the song (or the empty stage) as it was before live mode."""
    _kill()
    was = L.running
    L.running = False
    sc = scene or (bpy.data.scenes.get(L.scene) if L.scene else None)
    if context is not None and restore:
        try:
            scr = context.screen
            if scr is not None and scr.is_animation_playing:
                bpy.ops.screen.animation_cancel(restore_frame=False)
        except Exception:
            pass
    if restore and sc is not None and active(sc):
        leave(sc)
        L.reset()
        L.status = 'Live stopped: back to %s' % ('the song' if bake.song(sc) else 'the stage')
    elif was:
        L.status = 'Live stopped'
    _redraw()
    return True


def before_import(scene):
    """A song is about to be imported: live mode ends (and the scene is as it was before it)."""
    if active(scene) or L.running:
        stop(scene, restore=True)


# ====================================================================================== per frame
def _stand_ins(ch):
    k, s, h, m, hi = ch['kick'], ch['snare'], ch['hats'], ch['mids'], ch['highs']
    return {'drums': max(k, 0.8 * s, 0.5 * h), 'vocals': m, 'vocals_gate': min(max((m - 0.25) / 0.35, 0.0), 1.0),
            'other': 0.5 * (m + hi), 'guitar': m, 'keys': m, 'synth': hi, 'bass_hit': k, 'other_hit': s,
            'synth_hit': h, 'keys_hit': s, 'guitar_hit': s, 'toms': 0.6 * max(k, s), 'cymbals': max(h, hi)}


def _events():
    while True:
        try:
            ev = L.events.get_nowait()
        except queue.Empty:
            break
        e = ev.get('event')
        if e == 'format':
            rate = float(ev.get('rate') or 48000.0)
            if L.an is None or abs(L.an.rate - rate) > 1.0:
                L.an = live_dsp.LiveAnalyzer(rate, L.B.fps if L.B else 24.0, wave_hist_s=4.0)
                L.bands = {}
            L.rate = rate
            L.status = 'Streaming %s (%.0f kHz)' % (L.label, rate / 1000.0)
            L.error = ''
        elif e == 'permission':
            L.perm = ev.get('state', '')
            if L.perm == 'asking':
                L.status = 'macOS is asking whether Mixxer may record this Mac\'s audio: click Allow'
        elif e == 'error':
            L.error = ev.get('message') or 'The live audio helper failed'
            if ev.get('code') == 'denied':
                L.perm = 'denied'
        elif e == 'notice':
            if ev.get('code') == 'stalled':
                L.hint = 'No audio is arriving from %s' % L.label
            elif ev.get('code') == 'dropped':
                print('Mixxer live: the helper dropped %s frames' % ev.get('frames'))
        else:
            print('Mixxer live helper:', ev.get('message', ev))


def _spec_mask(lo, hi):
    from .engine.live_dsp import log_bank
    k = (lo, hi)
    if k not in L.spec_masks:
        _, centers = log_bank(48000.0, 4096, BANDS)
        f = np.asarray(centers)
        lo_w = np.clip((f - lo * 0.7) / max(lo * 0.3, 1e-6), 0.0, 1.0) if lo > 0 else np.ones_like(f)
        hi_w = np.clip((hi * 1.4 - f) / max(hi * 0.4, 1e-6), 0.0, 1.0) if hi > 0 else np.ones_like(f)
        L.spec_masks[k] = (lo_w * hi_w).astype(np.float32)
    return L.spec_masks[k]


def _set_attr(me, name, arr):
    a = me.attributes.get(name)
    if a is None:
        a = me.attributes.new(name, 'FLOAT', 'POINT')
    a.data.foreach_set('value', arr)


def _frame(scene):
    B, an = L.B, L.an
    f = scene.frame_current
    d = live_dsp.frame_delta(f, L.last_frame, scene.frame_start, scene.frame_end)
    if d == 0:
        return
    L.last_frame = f
    L.clock += d
    L.clock_s = L.clock / B.fps
    o_ch, o_sp, o_wv = (bpy.data.objects.get(n) for n in DATA_OBJS)
    if o_ch is None or o_sp is None or o_wv is None or not o_ch.data.get(FLAG) or \
            len(o_ch.data.vertices) != B.nF or len(o_wv.data.vertices) != B.nW:
        L.error = 'The live data was replaced (undo, or a song import): live mode stopped'
        stop(scene, restore=False)
        return
    start = f - B.M
    ctrl = _ctrl()
    if an is None:                         # no audio yet: keep the clock and the layers' timing going
        _layers_start(start)
        if ctrl is not None:
            ctrl[CLOCK] = float(L.clock)
            ctrl['mx_start'] = int(start)
            ctrl.update_tag()
        return
    hold = int(scene.mixxer_live.delay_ms / 1000.0 * L.rate) if L.rate else 0
    x = L.ring.take(hold)
    now = time.monotonic()
    if len(x):
        L.t_audio = now
    elif now - L.t_audio > 0.3:                       # nothing arrives: silence, not a frozen picture
        x = np.zeros((int(d * L.rate / B.fps), 2), np.float32)
    k = B.wave_samples(d)
    out = an.step(x, d, k_wave=k)
    ch = dict(out['ch'])
    ch.setdefault('bar', float(ch.get('beat', 0.0)) / 4.0)     # live: four beats to the bar
    ch.update(_stand_ins(ch))
    vals = np.array([float(ch.get(n, 0.0)) for n in ALL_CH], np.float32)
    B.shift_frames(d, vals, out['spec'])
    w = out['wave']
    la = an.lookahead(B.nA)
    B.push_wave('wave_mix', w[:, 2], la[:, 2])
    B.push_wave('wave_mix_l', w[:, 0], la[:, 0])
    B.push_wave('wave_mix_r', w[:, 1], la[:, 1])
    for key in L.want_wave:
        stem = key[5:]
        band = WAVE_BANDS.get(stem)
        if band is None:
            B.W[key] = B.W['wave_mix']
            continue
        bw = L.bands.get(stem)
        if bw is None:
            bw = L.bands[stem] = live_dsp.BandWave(WAVE_SR, band[0], band[1])
        B.push_wave(key, bw.step(an.wave_newest(k + bw.L - 1)[:, 2], k, d / B.fps))
    # into the meshes
    me = o_ch.data
    for i, n in enumerate(ALL_CH):
        _set_attr(me, 'ch_' + n, B.C[i])
    me.update_tag()
    sme = o_sp.data
    _set_attr(sme, 'spec_mix', B.S.ravel())
    for key in L.want_spec:
        band = SPEC_BANDS.get(key[5:])
        arr = B.S if band is None else B.S * _spec_mask(*band)[None, :]
        _set_attr(sme, key, np.ascontiguousarray(arr, np.float32).ravel())
    sme.update_tag()
    wme = o_wv.data
    for key, arr in B.W.items():
        if key in ('wave_mix', 'wave_mix_l', 'wave_mix_r') or key in L.want_wave:
            _set_attr(wme, key, arr)
    wme.update_tag()
    for o in (o_ch, o_sp, o_wv):
        o['mx_start'] = int(start)
        o.update_tag()
    _layers_start(start)
    # AUDIO_CTRL: StemSync's channels for drivers, lights, Visual FX and the camera
    if ctrl is not None:
        for n in ALL_CH:
            ctrl[n] = float(ch.get(n, 0.0))
        ctrl[CLOCK] = float(L.clock)
        ctrl['mx_start'] = int(start)
        ctrl.update_tag()
    if scene.get('mx_fxp') or scene.get('mx_fuse'):      # (v42: a Fusion Mix's FX Drive follows the live audio too)
        _fxp_live(scene, an, d / float(B.fps), ch, out)
    L.beat = float(ch['beat'])
    L.bpm = float(out['bpm'])
    L.level = float(ch['level'])
    L.level_db = float(out['level_db'])
    L.locked = float(out['locked'])
    L.silent_for = float(out['silent_for'])
    _orbit(scene, ch)
    L.tick += 1
    L.frames += 1


def _fxp_live(scene, an, dt, ch=None, out=None):
    """v39: the FX Playlist preset that is on follows the live audio - its FX Drive's fifteen values written a frame
    at a time (fxdrive.Live, the song's recipe with running references). The song's keys go while live; leave()
    keys the drive from the song again. v40: once the live tempo has locked on, the beat, count, phase and snap come
    from its beat clock and the kick values from its kick hits (fxdrive.Live.lock), as they come from the song's
    beat grid."""
    try:
        from .engine import fxdrive
        from .viz import fxplaylist
        d = fxplaylist.drive_object(scene)
        P = getattr(an, 'last_P', None)
        if d is None or P is None:
            return
        if d.animation_data is not None and d.animation_data.action is not None:
            act = d.animation_data.action
            d.animation_data_clear()
            if act.users == 0:
                bpy.data.actions.remove(act)
        if L.fxp is None:
            L.fxp = fxdrive.Live(an.fps)
        vals = L.fxp.step(P, an.fs, getattr(an, 'last_rms', 0.0), dt)
        if ch is not None and out is not None and (float(out.get('locked', 0.0)) > 0.6 or L.fxp_locked):
            L.fxp_locked = True
            L.fxp.lock(vals, ch.get('beat', 0.0), out.get('bpm', 120.0), ch.get('kick', 0.0))
        for k, v in vals.items():
            if k in d.keys():
                d[k] = float(v)
        d.update_tag()
    except Exception as e:
        if not L.fxp_err:
            print('Mixxer live FX Drive:', e)
            L.fxp_err = True


def _layers_start(start):
    for oname, mname, ident in L.mods:
        o = bpy.data.objects.get(oname)
        m = o.modifiers.get(mname) if o is not None else None
        if m is None:
            continue
        slot = getattr(m.properties.inputs, ident, None)
        if slot is not None and slot.value != start:
            slot.value = int(start)
            o.update_tag()


def _orbit(scene, ch):
    """'360° following the song' while live: calm / verse / drop speeds from the live energy and drops, eased over
    'Speed changes over' beats, so the turn never jumps."""
    from . import orbits
    beat = L.beat
    if L.orb is None:
        c = orbits.ctrl()
        L.orb = {'beat': beat, 'r': None, 'phase': float(c.get(orbits.PHASE, 0.0)) if c is not None else 0.0,
                 'state': 'main'}
    o = L.orb
    db = max(0.0, beat - o['beat'])
    o['beat'] = beat
    try:
        st = scene.mixxer_orbit
    except Exception:
        return
    if st.preset != 'AUTO':
        return
    c = orbits.ctrl()
    if c is None:
        return
    s = o['state']
    if ch['drop'] > 0.6:
        s = 'drop'
    elif s == 'drop' and ch['drop'] < 0.3:
        s = 'main'
    if s != 'drop':
        if ch['energy'] < 0.3:
            s = 'calm'
        elif s == 'calm' and ch['energy'] > 0.45:
            s = 'main'
    o['state'] = s
    bars = {'calm': st.calm_bars, 'main': st.main_bars, 'drop': st.drop_bars}[s]
    target = 1.0 / (4.0 * max(1, bars))
    if o['r'] is None:
        o['r'] = target
    tau = max(float(st.ramp_beats), 0.5) / 3.0
    o['r'] += (target - o['r']) * (1.0 - math.exp(-db / tau))
    o['phase'] += o['r'] * db
    c[orbits.PHASE] = o['phase']
    if int(c.get('mode', 0)) in (0, 4):
        c['mode'] = 4
    c.update_tag()


@persistent
def _on_frame(scene, *args):
    if not L.running or L.B is None or scene.name != L.scene:
        return
    from .output import rendering
    if rendering():
        return
    t0 = time.perf_counter()
    try:
        _events()
        _frame(scene)
    except Exception as e:
        L.errors += 1
        if L.errors <= 3:
            import traceback
            traceback.print_exc()
        L.error = 'Live frame: %s' % e
        if L.errors > 200:
            stop(scene, restore=False)
    L.cpu.append((time.perf_counter() - t0) * 1000.0)
    if len(L.cpu) > 240:
        del L.cpu[:120]


# ====================================================================================== the watcher (5 Hz)
def _wanted():
    """The stem waveforms / spectra the scene's visualizers are set to (live: bands of the mix)."""
    from .viz import groups, groups_extra, layers
    W, S = dict(groups.WAVE_SOURCES), dict(groups.SPEC_SOURCES)
    ST = {lab: (w, s) for lab, w, s in groups_extra.STEMS}
    wave, spec = set(), set()
    objs = list(layers.layer_objects())
    c = bpy.data.collections.get('MX_Env')
    if c is not None:
        objs += [o for o in c.objects if o.get('mx_style')]
    for o in objs:
        m = layers.viz_mod(o)
        if m is None or m.node_group is None:
            continue
        g = m.node_group.name
        try:
            src = layers.get_input(m, 'Source')
        except Exception:
            continue
        if not src:
            continue
        w = s = None
        if g.startswith('MX Spline'):
            w, s = ST.get(src, (None, None))
        elif g.startswith('MX Spectrum') or g.startswith('MX Orb'):
            s = S.get(src)
        elif g.startswith('MX XY'):
            w = 'wave_mix' if src.startswith('Mix') else W.get(src)
        else:
            w = W.get(src)
        if w and w[5:] in WAVE_BANDS:
            wave.add(w)
        if s and s[5:] in SPEC_BANDS:
            spec.add(s)
    return wave, spec


def _scan(scene, force=False):
    """Which layer modifiers to move along with the playhead, which stems they read; new frame drivers."""
    from .viz import layers
    now = time.time()
    if not force and now - L.t_scan < 1.5:
        return
    L.t_scan = now
    mods = []
    objs = list(layers.layer_objects())
    c = bpy.data.collections.get('MX_Env')
    if c is not None:
        objs += [o for o in c.objects if o.get('mx_style')]
    for o in objs:
        for m in layers.data_mods(o):             # the visualizer, Balls and the Visualizer Effects on it
            try:
                it = layers.input_item(m, 'Start Frame')
            except KeyError:
                continue
            mods.append((o.name, m.name, it.identifier))
            # a layer (or an effect) added while live: its data inputs too
            try:
                if layers.get_input(m, 'Chan Data') is None:
                    layers.wire_data(m, scene)
            except Exception:
                pass
    L.mods = mods
    try:
        L.want_wave, L.want_spec = _wanted()
    except Exception as e:
        print('Mixxer live: stems', e)
    ctrl = _ctrl()
    if ctrl is not None:
        try:
            patch_frame_drivers(ctrl)
        except Exception as e:
            print('Mixxer live: frame drivers', e)


def _redraw():
    try:
        for w in bpy.context.window_manager.windows:
            for a in w.screen.areas:
                if a.type in ('PROPERTIES', 'TOPBAR', 'NODE_EDITOR'):
                    a.tag_redraw()
    except Exception:
        pass


EXIT_TEXT = {3: 'Mixxer isn\'t allowed to record this Mac\'s audio. Open the privacy settings below, turn Mixxer on, '
                'then start again',
             4: 'That source isn\'t available', 5: 'Core Audio couldn\'t start the stream'}


def _watch():
    if not L.running:
        _redraw()
        return None
    try:
        _events()
        p = L.proc
        if p is not None and p.poll() is not None:
            rc = p.returncode
            time.sleep(0.1)                     # its last status lines (the reason) may still be on the way
            _events()
            L.exit_code = rc
            L.running = False
            L.proc = None
            if rc == 3:
                L.perm = 'denied'
            L.error = L.error or EXIT_TEXT.get(rc, 'The stream ended (code %s)' % rc)
            L.status = 'Live stream stopped'
            _redraw()
            return None
        sc = bpy.data.scenes.get(L.scene)
        if sc is None or not active(sc):
            stop(None, restore=False)
            return None
        now = time.time()
        # hints
        playing = False
        try:
            playing = bpy.context.window_manager.windows[0].screen.is_animation_playing
        except Exception:
            pass
        if L.an is None:
            L.hint = 'Waiting for the audio …' if now - L.t_start > 2.0 else ''
        elif not playing and now - L.t_start > 1.5:
            L.hint = 'Paused: press Play (Space) to see it move'
        elif L.silent_for > 4.0:
            if L.source.startswith(('APP:', 'SYSTEM')) or L.source == '':
                L.hint = ('Silent: play something. If music is playing and this stays silent, Mixxer may not be '
                          'allowed to record system audio (privacy settings below)')
            else:
                L.hint = 'Silent: nothing arrives from %s' % L.label
        else:
            L.hint = ''
        # the song summary (LCD, panels) follows the live tempo
        if now - L.t_song > 2.0 and L.an is not None:
            L.t_song = now
            try:
                info = json.loads(sc.get('mixxer_song') or '{}')
                b = info.setdefault('beats', {})
                if abs(float(b.get('bpm', 0.0)) - L.bpm) > 0.05:
                    b['bpm'] = round(L.bpm, 2)
                    info['name'] = 'Live: ' + L.label
                    sc['mixxer_song'] = json.dumps(info, default=float)
            except Exception:
                pass
        _scan(sc)
    except Exception as e:
        print('Mixxer live watcher:', e)
    _redraw()
    return 0.2


# ====================================================================================== file load
@persistent
def _on_load_pre(*_a):
    if L.running or L.proc is not None:
        _kill()
    L.reset()


@persistent
def _on_load_post(*_a):
    for sc in bpy.data.scenes:
        if active(sc):
            L.status = 'This file was saved while streaming: Start to stream again, or Stop to go back'


# ====================================================================================== UI
_ITEMS = []


def _enum_items(self, context):
    cur = self.source if self is not None else ''
    items = [(sid, lab, desc, icon, i) for i, (sid, lab, desc, icon) in enumerate(source_choices(cur))]
    if items != _ITEMS:
        _ITEMS[:] = items
    return _ITEMS


def _get_menu(self):
    for sid, _, _, _, i in _enum_items(self, None):
        if sid == (self.source or 'SYSTEM'):
            return i
    return 0


def _set_menu(self, value):
    for sid, _, _, _, i in _enum_items(self, None):
        if i == value:
            self.source = sid
            sc = self.id_data
            if L.running and sc is not None and sc.name == L.scene and sid != L.source:
                # streaming: switch to the new source right away (outside the property's setter)
                bpy.app.timers.register(switch_source, first_interval=0.01)
            return


def switch_source():
    """Streaming from another source (picked in the menu while live): the scene stays live, only the helper
    changes."""
    try:
        sc = bpy.context.scene
        if sc is not None and sc.name == L.scene and active(sc) and sc.mixxer_live.source != L.source:
            start(bpy.context, sc.mixxer_live.source)
    except Exception as e:
        print('Mixxer live: switching source', e)
    return None


def _upd_loop(self, context):
    sc = context.scene
    if active(sc):
        sc.frame_start = 1
        sc.frame_end = max(2, int(self.loop_frames))
        try:
            info = json.loads(sc.get('mixxer_song') or '{}')
            info['n_frames'] = int(self.loop_frames)
            info['duration'] = int(self.loop_frames) / _fps(sc)
            sc['mixxer_song'] = json.dumps(info, default=float)
        except Exception:
            pass


class MixxerLive(bpy.types.PropertyGroup):
    source: StringProperty(name='Source', default='SYSTEM',
                           description='SYSTEM, APP:<bundle id>, DEV:<device uid> or FILE:<path>')
    source_menu: EnumProperty(name='Listen to', items=_enum_items, get=_get_menu, set=_set_menu,
                              description='What live mode listens to: everything this Mac plays, one app, or an '
                                          'input device')
    loop_frames: IntProperty(name='Loop', default=LOOP_DEFAULT, min=48, max=1000000, update=_upd_loop,
                             description='Playback loops over this many frames while live (1080 = 45 s at 24 fps, '
                                         '24 bars at 128 BPM). The beat, the camera\'s 4/4 orbit and the visuals run '
                                         'on across the loop point, so any length loops cleanly')
    delay_ms: IntProperty(name='Visual delay', default=0, min=0, max=1000, subtype='NONE',
                          description='Holds the visuals back by this many milliseconds, to line them up with '
                                      'Bluetooth headphones or speakers (AirPods: about 150-250)')


def _wrap(layout, text, icon='NONE', width=48):
    from .ui import _wrap as w
    w(layout, text, width=width, icon=icon)


def draw(layout, context):
    sc = context.scene
    st = getattr(sc, 'mixxer_live', None)
    if st is None:
        return
    refresh_sources(max_age=20.0)
    box = layout.box()
    if not active(sc):
        col = box.column(align=True)
        row = col.row(align=True)
        row.scale_y = 1.25
        row.operator('mixxer.live_start', text='Stream Audio from This Mac', icon='PLAY_SOUND')
        row = col.row(align=True)
        row.prop(st, 'source_menu', text='')
        row.operator('mixxer.live_refresh', text='', icon='FILE_REFRESH')
        if L.error and not L.running:
            r = box.row()
            r.alert = True
            _wrap(r.column(), L.error, icon='ERROR')
            if L.perm == 'denied':
                box.operator('mixxer.live_privacy', icon='PREFERENCES')
        return
    on = running(sc)
    row = box.row(align=True)
    row.alert = on
    row.label(text=('LIVE  ' if on else 'Live (stopped)  ') + source_label(st.source), icon='REC' if on else 'PAUSE')
    if on:
        row.operator('mixxer.live_stop', text='Stop', icon='CANCEL')
    else:
        row.operator('mixxer.live_start', text='Start', icon='PLAY')
        row.operator('mixxer.live_stop', text='Back', icon='LOOP_BACK')
    row = box.row(align=True)
    row.prop(st, 'source_menu', text='')
    row.operator('mixxer.live_refresh', text='', icon='FILE_REFRESH')
    if on:
        row = box.row(align=True)
        row.label(text=('%.1f BPM' % L.bpm) if L.an is not None else '… BPM', icon='TIME')
        r2 = row.row(align=True)
        r2.operator('mixxer.live_tempo', text='÷2').action = 'HALF'
        r2.operator('mixxer.live_tempo', text='×2').action = 'DOUBLE'
        f = float(L.an.factor) if L.an is not None else 1.0
        if abs(f - 1.0) > 1e-6:
            r2.operator('mixxer.live_tempo', text='', icon='X').action = 'RESET'
        row.label(text='on the beat' if L.locked > 0.6 else 'finding the beat', icon='CHECKMARK' if L.locked > 0.6
                  else 'SORTTIME')
        col = box.column(align=True)
        col.progress(factor=max(0.0, min(1.0, L.level)), type='BAR',
                     text='Level %.0f dB' % max(L.level_db, -99.0))
    col = box.column(align=True)
    col.use_property_split = True
    col.use_property_decorate = False
    col.prop(st, 'loop_frames', text='Loop (frames)')
    col.prop(st, 'delay_ms', text='Visual delay (ms)')
    if L.error:
        r = box.row()
        r.alert = True
        _wrap(r.column(), L.error, icon='ERROR')
    elif L.status and not on:
        _wrap(box, L.status, icon='INFO')
    if L.hint:
        _wrap(box, L.hint, icon='INFO')
    if L.perm == 'denied' or (L.hint.startswith('Silent') and not st.source.startswith(('DEV:', 'FILE:'))):
        box.operator('mixxer.live_privacy', icon='PREFERENCES')
    if on and L.cpu:
        sub = box.row()
        sub.scale_y = 0.7
        sub.label(text='%.1f ms a frame' % (sum(L.cpu[-48:]) / len(L.cpu[-48:])), icon='BLANK1')


class MIXXER_OT_live_start(bpy.types.Operator):
    """Stream what this Mac is playing (SoundCloud or YouTube in Chrome, Spotify, Music ...) into the visualizers,
    live, looping the timeline"""
    bl_idname = 'mixxer.live_start'
    bl_label = 'Stream Audio from This Mac'
    bl_options = {'REGISTER'}

    source: StringProperty(default='', options={'SKIP_SAVE', 'HIDDEN'})

    @classmethod
    def description(cls, context, props):
        if props.source:
            return 'Stream %s into the visualizers, live' % source_label(props.source)
        return cls.__doc__

    def execute(self, context):
        ws = context.workspace
        if ws is not None and ws.name.startswith('Studio'):
            try:                                # the Studio works on a song: back to the 3D view
                bpy.ops.mixxer.open_studio(back=True)
            except Exception:
                pass
        ok, msg = start(context, self.source or None)
        try:
            context.scene.mixxer.status = msg
        except Exception:
            pass
        if not ok:
            self.report({'WARNING'}, msg)
            return {'CANCELLED'}
        self.report({'INFO'}, msg)
        return {'FINISHED'}


class MIXXER_OT_live_stop(bpy.types.Operator):
    """Stop streaming and go back to the song (or the stage) as it was before"""
    bl_idname = 'mixxer.live_stop'
    bl_label = 'Stop Streaming'
    bl_options = {'REGISTER'}

    def execute(self, context):
        stop(context.scene, restore=True, context=context)
        try:
            context.scene.mixxer.status = L.status
        except Exception:
            pass
        return {'FINISHED'}


class MIXXER_OT_live_toggle(bpy.types.Operator):
    """Stream what this Mac is playing into the visualizers (or stop streaming)"""
    bl_idname = 'mixxer.live_toggle'
    bl_label = 'Stream Audio from This Mac'
    bl_options = {'REGISTER'}

    def execute(self, context):
        if running(context.scene) or active(context.scene):
            return bpy.ops.mixxer.live_stop()
        return bpy.ops.mixxer.live_start()


class MIXXER_OT_live_tempo(bpy.types.Operator):
    """Count the live tempo twice as fast or half as fast (drum & bass felt in half time, say)"""
    bl_idname = 'mixxer.live_tempo'
    bl_label = 'Live Tempo'
    bl_options = {'REGISTER'}

    action: EnumProperty(items=[('DOUBLE', 'x2', 'Twice the tempo'), ('HALF', '/2', 'Half the tempo'),
                                ('RESET', 'Reset', 'The detected tempo')])

    def execute(self, context):
        an = L.an
        if an is None:
            return {'CANCELLED'}
        if self.action == 'RESET':
            an.factor = 1.0
        else:
            f = an.factor * (2.0 if self.action == 'DOUBLE' else 0.5)
            if 40.0 <= an.bpm * f <= 300.0:
                an.factor = f
        return {'FINISHED'}


class MIXXER_OT_live_refresh(bpy.types.Operator):
    """Look again for apps playing audio and input devices"""
    bl_idname = 'mixxer.live_refresh'
    bl_label = 'Refresh Sources'

    def execute(self, context):
        refresh_sources(wait=True)
        if _LIST['err'] and not _LIST['data']:
            self.report({'WARNING'}, _LIST['err'])
        return {'FINISHED'}


class MIXXER_OT_live_privacy(bpy.types.Operator):
    """Open System Settings > Privacy & Security, where Mixxer can be allowed to record this Mac's audio
    (Screen & System Audio Recording) or an input device (Microphone)"""
    bl_idname = 'mixxer.live_privacy'
    bl_label = 'Open Privacy Settings'

    def execute(self, context):
        pane = 'Privacy_Microphone' if context.scene.mixxer_live.source.startswith('DEV:') else \
            'Privacy_ScreenCapture'
        try:
            subprocess.Popen(['open', 'x-apple.systempreferences:com.apple.preference.security?' + pane])
        except Exception as e:
            self.report({'WARNING'}, str(e))
            return {'CANCELLED'}
        return {'FINISHED'}


class MIXXER_MT_live_sources(bpy.types.Menu):
    bl_label = 'Stream Audio From'
    bl_idname = 'MIXXER_MT_live_sources'

    def draw(self, context):
        refresh_sources(max_age=5.0)
        Lay = self.layout
        for sid, label, desc, icon in source_choices(context.scene.mixxer_live.source):
            Lay.operator('mixxer.live_start', text=label, icon=icon).source = sid
        if _LIST['busy'] and _LIST['data'] is None:
            Lay.label(text='Looking for apps …', icon='SORTTIME')
        Lay.separator()
        Lay.operator('mixxer.live_refresh', icon='FILE_REFRESH')
        Lay.operator('mixxer.live_privacy', icon='PREFERENCES')


CLASSES = [MixxerLive, MIXXER_OT_live_start, MIXXER_OT_live_stop, MIXXER_OT_live_toggle, MIXXER_OT_live_tempo,
           MIXXER_OT_live_refresh, MIXXER_OT_live_privacy, MIXXER_MT_live_sources]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.Scene.mixxer_live = bpy.props.PointerProperty(type=MixxerLive)
    for h, fn in ((bpy.app.handlers.frame_change_pre, _on_frame), (bpy.app.handlers.load_pre, _on_load_pre),
                  (bpy.app.handlers.load_post, _on_load_post)):
        if fn not in h:
            h.append(fn)


def unregister():
    _kill()
    L.running = False
    for h, fn in ((bpy.app.handlers.frame_change_pre, _on_frame), (bpy.app.handlers.load_pre, _on_load_pre),
                  (bpy.app.handlers.load_post, _on_load_post)):
        if fn in h:
            h.remove(fn)
    if bpy.app.timers.is_registered(_watch):
        bpy.app.timers.unregister(_watch)
    try:
        del bpy.types.Scene.mixxer_live
    except Exception:
        pass
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
