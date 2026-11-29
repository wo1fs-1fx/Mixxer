"""GUI test of live mode inside Mixxer.app (simulated input): Stream Audio from This Mac with the helper streaming a
test file in real time (no permission prompt, no sound), playback looping, the visuals following the stream; a Look
and the auto orbit changed while live; Stop; then a song, live over it, and back to the song.

    Mixxer --enable-event-simulate --python gui_v8_live.py
    env: MX_TEST_OUT (folder), MX_TEST_CACHE (song cache), MX_TEST_UNISON (the Unison folder),
         MX_LIVE_TEST_FILE (a WAV to stream), MX_TEST_BPM (its tempo, optional),
         MX_AUDIOTAP (the helper, when the app has none yet)

Never saves anything. PASS / FAIL lines go to gui_log.txt, screenshots next to it."""
import json
import os
import time
import traceback

import bpy
import numpy as np

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_v8_live'))
UNISON = os.environ.get('MX_TEST_UNISON', os.path.expanduser('~/Desktop/Mixxer/Unison'))
WAV = os.environ.get('MX_LIVE_TEST_FILE', '')
BPM = float(os.environ.get('MX_TEST_BPM', '0') or 0)
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'gui_log.txt'), 'w')
S = {'t0': time.time(), 'i': 0, 'ts': time.time(), 'wait': 0.0, 'pass': 0, 'fail': 0, 'data': {}}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXLIVEGUI', *a, flush=True)


def check(name, ok, *info):
    S['pass' if ok else 'fail'] += 1
    log('PASS' if ok else 'FAIL', name, *info)


def win():
    return bpy.context.window_manager.windows[0]


def area(t, w=None):
    w = w or win()
    return next((a for a in w.screen.areas if a.type == t), None)


def region(a):
    return next((r for r in a.regions if r.type == 'WINDOW'), a.regions[0])


def ctx3d():
    a = area('VIEW_3D')
    return {'window': win(), 'area': a, 'region': region(a)}


def shot(name):
    try:
        with bpy.context.temp_override(window=win()):
            bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=2)
            bpy.ops.screen.screenshot(filepath=os.path.join(OUT, name + '.png'))
        log('shot', name)
    except Exception as e:
        log('shot failed', name, repr(e))


def nudge():
    a = area('VIEW_3D')
    S['data']['nx'] = S['data'].get('nx', a.x + 300) + 3
    win().event_simulate('MOUSEMOVE', 'NOTHING', x=S['data']['nx'], y=a.y + 300)


def playing():
    return bool(win().screen.is_animation_playing)


def L():
    from mixxer import live
    return live.L


def sample():
    from mixxer import live, orbits
    c = orbits.ctrl()
    return {'t': time.time(), 'frames': L().frames, 'clock': L().clock, 'f': bpy.context.scene.frame_current,
            'beat': L().beat, 'bpm': L().bpm, 'phase': float(c.get('orbit_phase', 0.0)) if c else 0.0,
            'cpu': float(np.mean(L().cpu[-48:])) if L().cpu else 0.0, 'running': live.running()}


# ------------------------------------------------------------------------------------ steps
def s_menu():
    """The Mixxer menu with the new entries (a menu needs a moment and a window: called from a timer)."""
    def later():
        try:
            with bpy.context.temp_override(**ctx3d()):
                bpy.ops.wm.call_menu(name='MIXXER_MT_menu')
        except Exception as e:
            log('menu', repr(e))
        return None
    a = area('VIEW_3D')
    win().event_simulate('MOUSEMOVE', 'NOTHING', x=a.x + 120, y=a.y + a.height - 60)
    bpy.app.timers.register(later, first_interval=0.05)


def s_menu_shot():
    shot('l00_menu')
    a = area('VIEW_3D')
    win().event_simulate('ESC', 'PRESS', x=a.x + 120, y=a.y + a.height - 60)
    win().event_simulate('ESC', 'RELEASE', x=a.x + 120, y=a.y + a.height - 60)


def s_sources():
    """Mixxer menu > Stream Audio From: what it can listen to."""
    def later():
        try:
            with bpy.context.temp_override(**ctx3d()):
                bpy.ops.wm.call_menu(name='MIXXER_MT_live_sources')
        except Exception as e:
            log('sources menu', repr(e))
        return None
    from mixxer import live
    live.refresh_sources(wait=True)
    a = area('VIEW_3D')
    win().event_simulate('MOUSEMOVE', 'NOTHING', x=a.x + 160, y=a.y + a.height - 80)
    bpy.app.timers.register(later, first_interval=0.05)


def s_sources_shot():
    from mixxer import live
    shot('l00b_sources')
    choices = live.source_choices(bpy.context.scene.mixxer_live.source)
    log('sources', [c[1] for c in choices])
    check('Stream Audio From lists everything, the apps and the input devices (%d choices)' % len(choices),
          choices[0][0] == 'SYSTEM' and any(c[0].startswith('DEV:') for c in choices), [c[0] for c in choices])
    a = area('VIEW_3D')
    win().event_simulate('ESC', 'PRESS', x=a.x + 160, y=a.y + a.height - 80)
    win().event_simulate('ESC', 'RELEASE', x=a.x + 160, y=a.y + a.height - 80)


def s_panel0():
    from mixxer import live
    sc = bpy.context.scene
    check('The Mixxer panel offers "Stream Audio from This Mac" (no song loaded, live off)',
          not sc.get('mixxer_song') and not live.active(sc) and live.helper_path() is not None,
          live.helper_path())
    S['data']['n_obj0'] = len(bpy.data.objects)
    nudge()
    shot('l01_panel_before')


def s_start():
    sc = bpy.context.scene
    S['data']['t_start'] = time.time()
    with bpy.context.temp_override(**ctx3d()):
        r = bpy.ops.mixxer.live_start(source='FILE:' + WAV)
    log('live_start', r, sc.mixxer.status)
    nudge()


def s_started():
    from mixxer import live
    sc = bpy.context.scene
    check('Streaming: live mode on, playback looping frames %d-%d with frame dropping, Blender\'s audio muted' %
          (sc.frame_start, sc.frame_end), live.running(sc) and live.active(sc) and playing() and
          sc.sync_mode == 'FRAME_DROP' and sc.audio_volume == 0.0 and (sc.frame_start, sc.frame_end) == (1, 1080),
          live.L.status, live.L.error)
    S['data']['s0'] = sample()
    S['data']['samples'] = [sample()]
    nudge()


def s_run():
    """12 s of streaming (samples every 0.5 s)."""
    S['data']['samples'].append(sample())
    nudge()
    if time.time() - S['data']['t_start'] < 14.0:
        return 0.5


def s_measure():
    from mixxer import live
    sm = S['data']['samples']
    a, b = sm[len(sm) // 3], sm[-1]
    dt = b['t'] - a['t']
    fps_shown = (b['frames'] - a['frames']) / dt
    fps_clock = (b['clock'] - a['clock']) / dt
    S['data']['fps'] = (fps_shown, fps_clock)
    log('fps shown %.1f, timeline %.1f frames/s, live %.2f ms a frame, bpm %.2f' % (fps_shown, fps_clock, b['cpu'],
                                                                                  b['bpm']))
    check('Playback keeps real time: the timeline moves %.1f frames a second (%.1f drawn), live costs %.1f ms a '
          'frame' % (fps_clock, fps_shown, b['cpu']), 21.0 <= fps_clock <= 27.0 and fps_shown >= 10.0 and
          b['cpu'] < 15.0)
    if BPM:
        ok = min(abs(b['bpm'] - BPM), abs(b['bpm'] * 2 - BPM), abs(b['bpm'] / 2 - BPM)) / BPM < 0.02
        check('Live tempo %.2f BPM (the file: %.2f)' % (b['bpm'], BPM), ok)
    beats = [x['beat'] for x in sm]
    check('The beat count runs on (%.1f beats in %.0f s)' % (beats[-1] - beats[0], sm[-1]['t'] - sm[0]['t']),
          all(y >= x for x, y in zip(beats, beats[1:])) and beats[-1] - beats[0] > 10)
    shot('l02_live_view')


def s_look():
    from mixxer.viz import layers
    layers.apply_look('TUNNEL')
    S['data']['look_t'] = time.time()
    nudge()


def s_look_check():
    from mixxer import live
    from mixxer.viz import layers
    sc = bpy.context.scene
    lays = layers.layer_objects()
    st = [layers.get_input(layers.viz_mod(o), 'Start Frame') for o in lays]
    f = sc.frame_current
    check('A Look applied while live follows the stream at once (Start Frame %s at frame %d)' % (st, f),
          lays and all(abs(s - (f - live.L.B.M)) <= 3 for s in st))
    shot('l03_live_tunnel')


def s_orbit():
    """(The Tunnel Look flies the camera down its tunnel: Orbit in the camera buttons first, as you'd do.)"""
    sc = bpy.context.scene
    sc.mixxer_orbit.preset = 'AUTO'
    sc.mixxer.cam_mode = '0'
    S['data']['ph0'] = sample()
    nudge()


def s_orbit_check():
    from mixxer import orbits
    a, b = S['data']['ph0'], sample()
    c = orbits.ctrl()
    check('360° following the song turns live (%.3f turns in %.1f s, mode %s)' % (b['phase'] - a['phase'],
                                                                                  b['t'] - a['t'], c.get('mode')),
          b['phase'] > a['phase'] and int(c.get('mode', 0)) == 4)
    shot('l04_live_auto_orbit')


def s_wrap_check():
    sm = S['data']['samples'] + [sample()]
    S['data']['samples'] = sm
    wraps = sum(1 for x, y in zip(sm, sm[1:]) if y['f'] < x['f'])
    log('wraps so far', wraps, 'frame', bpy.context.scene.frame_current)
    if wraps < 1 and time.time() - S['data']['t_start'] < 60:
        S['data']['samples'].append(sample())
        return 1.0
    clk = [x['clock'] for x in sm]
    check('Through the loop point (1080 -> 1): the clock and the beat run on',
          wraps >= 1 and all(y >= x for x, y in zip(clk, clk[1:])), wraps)


def s_stop():
    with bpy.context.temp_override(**ctx3d()):
        r = bpy.ops.mixxer.live_stop()
    log('live_stop', r)
    nudge()


def s_stopped():
    from mixxer import live
    sc = bpy.context.scene
    check('Stop: the stream ends, playback stops, live data gone (a file without a song: the stage stays)',
          not live.active(sc) and not live.running() and not playing() and
          bpy.data.objects.get('MX_DATA_Chan') is None and not sc.get('mixxer_song'),
          playing(), [o.name for o in bpy.data.objects if o.name.startswith('MX_DATA')])
    shot('l05_stopped')


def s_import():
    from mixxer import ops
    from mixxer.engine import roles
    sc = bpy.context.scene
    cache = os.environ.get('MX_TEST_CACHE', '')
    if cache:
        sc.mixxer.cache_dir = cache
    files = sorted(os.path.join(UNISON, f) for f in os.listdir(UNISON) if f.lower().endswith(('.wav', '.mp3')))
    rm = {i['path']: i['role'] for i in roles.assign_roles(files)}
    with bpy.context.temp_override(**ctx3d()):
        r = ops.start_import(bpy.context, files, separate=False, role_map=rm)
    log('import', r)
    S['data']['t_imp'] = time.time()


def s_import_wait():
    sc = bpy.context.scene
    if sc.mixxer.busy or (not sc.get('mixxer_song') and time.time() - S['data']['t_imp'] < 90):
        return 1.0
    S['data']['song'] = sc.get('mixxer_song')
    S['data']['range'] = (sc.frame_start, sc.frame_end)
    S['data']['mesh'] = bpy.data.objects['MX_DATA_Wave'].data.name
    log('imported', sc.mixxer.status)


def s_live_song():
    sc = bpy.context.scene
    sc.frame_set(1500)
    S['data']['t_start2'] = time.time()
    with bpy.context.temp_override(**ctx3d()):
        r = bpy.ops.mixxer.live_start(source='FILE:' + WAV)
    log('live_start over the song', r)
    nudge()


def s_live_song_run():
    nudge()
    if time.time() - S['data']['t_start2'] < 8.0:
        return 0.5
    from mixxer import live
    sc = bpy.context.scene
    check('Live over a loaded song: the song set aside (its meshes kept), the visuals follow the stream',
          live.running(sc) and bpy.data.meshes.get('MX_DATA_Wave.song') is not None and
          json.loads(sc['mixxer_song']).get('live') and live.L.frames > 50, live.L.frames)
    shot('l06_live_over_song')


def s_stop2():
    with bpy.context.temp_override(**ctx3d()):
        bpy.ops.mixxer.live_stop()
    nudge()


def s_song_back():
    from mixxer import live
    sc = bpy.context.scene
    check('Stop: back to the song exactly (summary, frame range, data, Blender\'s audio on)',
          not live.active(sc) and sc.get('mixxer_song') == S['data']['song'] and
          (sc.frame_start, sc.frame_end) == S['data']['range'] and
          bpy.data.objects['MX_DATA_Wave'].data.name == S['data']['mesh'] and sc.audio_volume > 0.0 and
          sc.frame_current == 1500, (sc.frame_start, sc.frame_end), sc.frame_current)
    shot('l07_song_back')


def s_end():
    try:
        from mixxer import live
        live.stop(None, restore=False)
    except Exception:
        pass
    log('RESULT pass %d fail %d' % (S['pass'], S['fail']))
    json.dump({'pass': S['pass'], 'fail': S['fail'], 'fps': S['data'].get('fps')},
              open(os.path.join(OUT, 'result.json'), 'w'))
    LOG.close()
    with bpy.context.temp_override(window=win()):
        bpy.ops.wm.quit_blender()


STEPS = [(s_menu, 0.3), (s_menu_shot, 0.5), (s_sources, 0.35), (s_sources_shot, 0.5), (s_panel0, 0.5), (s_start, 2.0), (s_started, 0.5), (s_run, 0.5),
         (s_measure, 0.5), (s_look, 2.5), (s_look_check, 0.5), (s_orbit, 4.0), (s_orbit_check, 0.5),
         (s_wrap_check, 0.5), (s_stop, 1.0), (s_stopped, 0.5), (s_import, 1.0), (s_import_wait, 1.0),
         (s_live_song, 1.0), (s_live_song_run, 0.5), (s_stop2, 1.5), (s_song_back, 0.5), (s_end, 1.0)]


def tick():
    if time.time() - S['t0'] > 420:
        log('TIMEOUT')
        s_end()
        return None
    if time.time() < S['ts'] + S['wait']:
        return 0.05
    if S['i'] >= len(STEPS):
        return None
    fn, wait = STEPS[S['i']]
    try:
        r = fn()
    except Exception:
        log('ERROR in', fn.__name__, traceback.format_exc())
        r = None
    if isinstance(r, (int, float)) and r is not None:
        S['ts'], S['wait'] = time.time(), float(r)
        return 0.05
    S['i'] += 1
    S['ts'], S['wait'] = time.time(), wait
    return 0.05


bpy.app.timers.register(tick, first_interval=2.0, persistent=True)
