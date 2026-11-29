"""GUI test for Mixxer v5, run inside Mixxer.app with simulated input:

    Mixxer --enable-event-simulate --python gui_v5_test.py
    env: MX_TEST_OUT (folder), MX_TEST_FILES (the song), MX_TEST_CACHE (song cache folder, instead of ~/Music/Mixxer)

The song's folder (Track Stack) in Tracks and the Mixer, mute / solo reaching the 3D waveform at once, Logic-style
scrolling and zooming (trackpad swipe and pinch, wheel with modifiers, Command-arrows, Z, scroll bars, Catch),
dropping sounds on the Tracks view (new track, onto a track), moving / copying / deleting regions, and the
visuals measuring the new tracks. PASS / FAIL lines go to gui_log.txt, screenshots next to it."""
import json
import math
import os
import time
import traceback
import wave

import bpy
import numpy as np

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_v5'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'gui_log.txt'), 'w')
S = {'t0': time.time(), 'i': 0, 'ts': time.time(), 'wait': 0.0, 'pass': 0, 'fail': 0, 'data': {}}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXGUI', *a, flush=True)


def check(name, ok, *info):
    S['pass' if ok else 'fail'] += 1
    log('PASS' if ok else 'FAIL', name, *info)


def win():
    return bpy.context.window_manager.windows[0]


def ctx(area_type='VIEW_3D', w=None):
    w = w or win()
    area = next((a for a in w.screen.areas if a.type == area_type), None) or \
        max(w.screen.areas, key=lambda a: a.width * a.height)
    region = next((r for r in area.regions if r.type == 'WINDOW'), area.regions[0])
    return {'window': w, 'screen': w.screen, 'area': area, 'region': region}


def shot(name):
    try:
        with bpy.context.temp_override(**ctx()):
            bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=1)     # draw now: the shot shows this state
            bpy.ops.screen.screenshot(filepath=os.path.join(OUT, name + '.png'))
        log('shot', name)
    except Exception as e:
        log('shot failed', name, repr(e))


def scope(mode):
    for a in win().screen.areas:
        t = getattr(a.spaces.active, 'node_tree', None) if a.type == 'NODE_EDITOR' else None
        if t is not None and getattr(t, 'bl_idname', '') == 'MixxerScopeTree' and t.mx_mode == mode:
            return a
    return None


def region_of(a):
    return next(r for r in a.regions if r.type == 'WINDOW')


def zones(mode):
    from mixxer import logicui
    a = scope(mode)
    return (a, logicui.ZONES.get(a.as_pointer(), [])) if a else (None, [])


def find(mode, kind, **match):
    a, zs = zones(mode)
    for z in zs:
        if z.kind == kind and all(z.d.get(k) == v for k, v in match.items()):
            return a, z
    return a, None


def wxy(a, x, y):
    r = region_of(a)
    return int(r.x + x), int(r.y + y)


def center(a, z, fy=0.5, fx=0.5):
    return wxy(a, z.x0 + (z.x1 - z.x0) * fx, z.y0 + (z.y1 - z.y0) * fy)


def ev(t, v, x, y, **kw):
    win().event_simulate(t, v, x=x, y=y, **kw)


def move(x, y):
    ev('MOUSEMOVE', 'NOTHING', x, y)


def click(x, y, **kw):
    move(x, y)
    ev('LEFTMOUSE', 'PRESS', x, y, **kw)
    ev('LEFTMOUSE', 'RELEASE', x, y, **kw)


def drag(x, y, dx, dy, steps=6, **kw):
    move(x, y)
    ev('LEFTMOUSE', 'PRESS', x, y, **kw)
    for k in range(1, steps + 1):
        ev('MOUSEMOVE', 'NOTHING', int(x + dx * k / steps), int(y + dy * k / steps), **kw)
    ev('LEFTMOUSE', 'RELEASE', int(x + dx), int(y + dy), **kw)


def key(k, x, y, **kw):
    move(x, y)
    ev(k, 'PRESS', x, y, **kw)
    ev(k, 'RELEASE', x, y, **kw)


def click_zone(a, z, **kw):
    from mixxer import logicui
    x, y = center(a, z)
    r = region_of(a)
    h = logicui.hit(a.as_pointer(), x - r.x, y - r.y)
    if h is None or h.kind != z.kind:
        log('note: under the click is', h and (h.kind, h.d), 'not', z.kind)
    S['data']['click_t'] = time.time()
    S['data']['click_xy'] = (x, y)
    click(x, y, **kw)


def strips():
    from mixxer import audioview
    return audioview._strips(bpy.context.scene)


def attr(name):
    for nm in ('MX_DATA_Spec', 'MX_DATA_Wave', 'MX_DATA_Chan'):
        o = bpy.data.objects.get(nm)
        if o is not None and o.data.attributes.get(name) is not None:
            a = o.data.attributes[name]
            v = np.empty(len(o.data.vertices), np.float32)
            a.data.foreach_get('value', v)
            return v
    return None


def view(mode='TRACKS'):
    from mixxer import audioview
    a = scope(mode)
    return audioview.VIEW.get(a.as_pointer(), {}) if a else {}


def tree(mode='TRACKS'):
    a = scope(mode)
    return a.spaces.active.node_tree if a else None


def lanes_center(mode='TRACKS'):
    """A point in the middle of the Tracks view's lanes."""
    from mixxer import audioview
    a = scope(mode)
    lay = audioview.LAYOUT.get(a.as_pointer())
    r = region_of(a)
    x0, x1 = (lay[1], lay[2]) if lay else (r.width * 0.25, r.width)
    return a, int(r.x + (x0 + x1) / 2), int(r.y + r.height * 0.35)


def nudge():
    """The screenshots show the last frame drawn: a small mouse move makes the views draw again."""
    x, y = S['data'].get('nudge', (200, 200))
    S['data']['nudge'] = (x + (3 if x < 400 else -3), y)
    move(*S['data']['nudge'])


def _fx_idle():
    from mixxer import fx
    sc = bpy.context.scene
    return not fx.busy() and fx.last(sc).get('sig') == fx.signature(fx.desired(sc))


def write_wav(path, x, sr):
    y = np.clip(np.asarray(x, np.float64), -1.0, 1.0)
    pcm = (y * 32767.0).astype('<i2')
    with wave.open(path, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


# ------------------------------------------------------------------------------------ the steps
def s_start():
    w = win()
    log('window', w.width, w.height, 'ui scale', bpy.context.preferences.system.ui_scale)
    rng = np.random.default_rng(3)
    sr = 44100
    L = int(0.35 * sr)
    clap = 0.9 * rng.standard_normal(L) * np.exp(-np.arange(L) / (0.035 * sr))
    S['data']['clap'] = os.path.join(OUT, 'Big Clap.wav')
    write_wav(S['data']['clap'], clap, sr)
    t = np.arange(int(2.0 * sr)) / sr
    riser = 0.6 * np.sin(2 * np.pi * (200 + 600 * t) * t) * (t / 2.0)
    S['data']['riser'] = os.path.join(OUT, 'Laser Riser.wav')
    write_wav(S['data']['riser'], riser, sr)


def s_import():
    cache = os.environ.get('MX_TEST_CACHE', '')
    if cache:
        os.makedirs(cache, exist_ok=True)
        bpy.context.scene.mixxer.cache_dir = cache
    with bpy.context.temp_override(**ctx()):
        r = bpy.ops.mixxer.import_audio('EXEC_DEFAULT', filepath=FILES[0])
    log('import', r, bpy.context.scene.mixxer.status)


def s_wait_import():
    st = bpy.context.scene.mixxer
    if st.busy:
        return 1.0 if time.time() - S['ts'] < 600 else None
    log('import finished |', st.status, '| error', st.error)
    return None


def s_studio():
    sc = bpy.context.scene
    from mixxer import bake
    info = bake.song(sc) or {}
    drop = next((s['start'] for s in info.get('sections', []) if s.get('label') == 'Drop'), 30.0)
    sc.frame_set(sc.frame_start + int((drop + 2.0) * info.get('fps', 24)))
    with bpy.context.temp_override(**ctx()):
        r = bpy.ops.mixxer.open_studio()
    log('open_studio', r)
    S['data']['nudge'] = (300, 300)


def s_visuals_check():
    from mixxer.viz import groups, layers
    bad = []
    for o in layers.layer_objects():
        m = layers.viz_mod(o)
        if m is None:
            continue
        for it in groups._menus(m.node_group):
            if not groups._menu_value(m, it.identifier):
                bad.append((o.name, it.name))
    w = attr('wave_mix')
    pk = float(np.abs(w).max()) if w is not None else 0.0
    check('the 3D visualizers read the song (every menu holds a choice, the waveform has data)',
          layers.layer_objects() and not bad and pk > 0.01, [o.name for o in layers.layer_objects()], bad,
          round(pk, 3))


def s_folder_check():
    from mixxer import audioview, logicui
    a, z = find('TRACKS', 'folder_toggle')
    check('the song sits in a folder track (Track Stack) in Tracks', z is not None)
    a2, z2 = find('MIXER', 'strip', lane='folder')
    check('... and the Mixer has its strip', z2 is not None)
    D = audioview.song_data(bpy.context.scene)
    hd = [z.d.get('lane') for z in zones('TRACKS')[1] if z.kind == 'track']
    check('the song\'s tracks are inside it', hd[:1 + len(D.lanes)] == ['folder'] + list(D.lanes), hd)
    nudge()
    shot('v5_01_tracks_folder')


def s_folder_close():
    a, z = find('TRACKS', 'folder_toggle')
    click_zone(a, z)


def s_folder_close_check():
    from mixxer import tracks
    sc = bpy.context.scene
    hd = [z.d.get('lane') for z in zones('TRACKS')[1] if z.kind == 'track']
    check('clicking the arrow closes the folder', not tracks.folder_open(sc) and 'drums' not in hd, hd)
    hm = [z.d.get('lane') for z in zones('MIXER')[1] if z.kind == 'strip']
    check('closed: the Mixer shows just the folder strip', 'drums' not in hm and 'folder' in hm, hm)
    nudge()
    shot('v5_02_folder_closed')
    a, z = find('TRACKS', 'folder_toggle')
    click_zone(a, z)


def s_folder_open_check():
    from mixxer import tracks
    check('click again: open', tracks.folder_open(bpy.context.scene))


def s_song_mute():
    S['data']['wave0'] = attr('wave_mix')
    a, z = find('TRACKS', 'song_mute')
    click_zone(a, z)


def s_song_mute_check():
    from mixxer import studio
    sc = bpy.context.scene
    h = studio.heard_map(sc)
    w = attr('wave_mix')
    check('folder M mutes the whole song', studio.song_flags(sc)[0] and not any(h.values()), h)
    check('... and the 3D waveform goes quiet at once', w is not None and float(np.abs(w).max()) == 0.0)
    a, z = find('TRACKS', 'song_mute')
    click_zone(a, z)


def s_song_unmute_check():
    w = attr('wave_mix')
    w0 = S['data']['wave0']
    check('folder M again: the waveform is back at once', w is not None and float(np.abs(w - w0).max()) < 1e-4)


def s_solo_drums():
    a, z = find('TRACKS', 'solo', lane='drums')
    S['data']['solo_t'] = time.time()
    click_zone(a, z)


def s_solo_drums_check():
    from mixxer import fx, studio
    sc = bpy.context.scene
    h = studio.heard_map(sc)
    w = attr('wave_mix')
    d = attr('wave_drums')
    pk = fx.wave_peaks(sc)
    g = float(pk.get('drums', 0)) / float(pk.get('mix', 1)) if pk.get('mix') else 0.6
    err = float(np.abs(w - d * g).max()) if w is not None and d is not None else 9
    busy = fx.busy()
    check('solo drums (click S in the track header): only drums', h.get('drums') and not h.get('bass'), h)
    check('... the 3D waveform is the drums alone at once (before the FX job)', err < 0.02, round(err, 4),
          'job running' if busy else 'job idle', round(time.time() - S['data']['solo_t'], 2), 's')
    nudge()
    shot('v5_03_solo_drums_3d')


def s_solo_clear():
    a, z = find('TRACKS', 'solo', lane='drums')
    click_zone(a, z)


def s_solo_clear_check():
    from mixxer import studio
    h = studio.heard_map(bpy.context.scene)
    check('S again: everything plays', all(h.get(k, True) for k in h if k != 'mix') or h.get('mix'), h)
    return None


# ---------------------------------------------------------------- scrolling / zooming like Logic
def s_scroll_prep():
    t = tree()
    t.mx_follow = True
    t.mx_zoom = '8'
    a, x, y = lanes_center()
    move(x, y)
    S['data']['pan_xy'] = (x, y)


def s_trackpad_pan():
    v = view()
    S['data']['v0'] = (v['t0'], v['span'])
    S['data']['f0'] = bpy.context.scene.frame_current
    x, y = S['data']['pan_xy']
    move(x, y)
    ev('TRACKPADPAN', 'NOTHING', x - 120, y)        # two fingers to the left: later in the song


def s_trackpad_pan_check():
    from mixxer import audioview
    sc = bpy.context.scene
    v = view()
    t0, span = S['data']['v0']
    a = scope('TRACKS')
    lay = audioview.LAYOUT.get(a.as_pointer())
    w = lay[2] - lay[1]
    exp = 120 * span / w
    check('two-finger swipe scrolls the view along the song', abs((v['t0'] - t0) - exp) < 1e-3 + 0.02 * exp,
          round(v['t0'] - t0, 3), 'expected', round(exp, 3))
    check('... and the playhead stays where it is (the 3D view doesn\'t move)', sc.frame_current == S['data']['f0'],
          sc.frame_current, S['data']['f0'])
    x, y = S['data']['pan_xy']
    move(x, y)
    ev('TRACKPADPAN', 'NOTHING', x + 240, y)        # and back past where it was: earlier ("go back")


def s_trackpad_back_check():
    sc = bpy.context.scene
    v = view()
    t0, span = S['data']['v0']
    check('swiping the other way scrolls back', v['t0'] < t0 and sc.frame_current == S['data']['f0'],
          round(v['t0'], 2), '<', round(t0, 2), sc.frame_current, S['data']['f0'])
    x, y = S['data']['pan_xy']
    move(x, y)
    S['data']['f1'] = sc.frame_current
    S['data']['v1s'] = v['t0']
    ev('TRACKPADPAN', 'NOTHING', x - 200, y, alt=True)     # Option-swipe: scrub


def s_shift_pan_check():
    from mixxer import audioview
    sc = bpy.context.scene
    v = view()
    a = scope('TRACKS')
    lay = audioview.LAYOUT.get(a.as_pointer())
    D = audioview.song_data(sc)
    exp = 200 * v['span'] / (lay[2] - lay[1])
    moved = (sc.frame_current - S['data']['f1']) / D.fps
    check('Option-swipe scrubs: the playhead moves along the song (the visuals with it)',
          abs(moved - exp) < 1.5 / D.fps + 1e-3, round(moved, 3), 'expected', round(exp, 3))
    check('... and the view moves with it (the playhead stays put on screen)',
          abs((v['t0'] - S['data']['v1s']) - moved) < 1e-3, round(v['t0'] - S['data']['v1s'], 3), round(moved, 3))
    t0, span = S['data']['v0']
    x, y = S['data']['pan_xy']
    S['data']['v1'] = (v['t0'], v['span'])
    move(x, y)
    ev('TRACKPADZOOM', 'NOTHING', x + 40, y)        # pinch


def s_pinch_check():
    v = view()
    t0, span = S['data']['v1']
    check('pinch zooms', abs(v['span'] - span) > 0.05 * span, round(span, 2), '->', round(v['span'], 2))
    S['data']['v2'] = (v['t0'], v['span'])
    x, y = S['data']['pan_xy']
    move(x, y)
    ev('WHEELUPMOUSE', 'PRESS', x, y, ctrl=True, alt=True)       # Control-Option-wheel: Logic's zoom


def s_wheel_zoom_check():
    v = view()
    t0, span = S['data']['v2']
    check('Control-Option + wheel zooms at the pointer', v['span'] < span * 0.95, round(span, 2), '->',
          round(v['span'], 2))
    S['data']['v3'] = (v['t0'], v['span'])
    x, y = S['data']['pan_xy']
    ev('WHEELDOWNMOUSE', 'PRESS', x, y, shift=True)


def s_wheel_shift_check():
    v = view()
    t0, span = S['data']['v3']
    check('Shift + wheel scrolls along the song', v['t0'] > t0, round(t0, 2), '->', round(v['t0'], 2))
    x, y = S['data']['pan_xy']
    key('LEFT_ARROW', x, y, oskey=True)


def s_cmd_left_check():
    v = view()
    t0, span = S['data']['v3']
    check('Command-Left zooms out', v['span'] > span * 1.2, round(span, 2), '->', round(v['span'], 2))
    S['data']['v4'] = (v['t0'], v['span'])
    x, y = S['data']['pan_xy']
    key('Z', x, y)


def s_z_check():
    from mixxer import audioview
    v = view()
    D = audioview.song_data(bpy.context.scene)
    check('Z shows the whole song', v['t0'] <= 0.0 and v['t0'] + v['span'] >= D.dur, round(v['t0'], 2),
          round(v['span'], 2), round(D.dur, 2))
    nudge()
    shot('v5_04_zoom_whole_song')
    x, y = S['data']['pan_xy']
    key('Z', x, y)


def s_z_back_check():
    v = view()
    t0, span = S['data']['v4']
    check('Z again: back', abs(v['span'] - span) < 1e-3, round(span, 2), round(v['span'], 2))
    x, y = S['data']['pan_xy']
    for _ in range(4):
        key('DOWN_ARROW', x, y, oskey=True)          # taller tracks: they overflow the view


def s_tall_check():
    v = view()
    check('Command-Down makes the tracks taller (they scroll)', v.get('vz', 1.0) > 2.0 and
          v.get('content_h', 0) > v.get('avail_h', 1e9), round(v.get('vz', 1), 2), int(v.get('content_h', 0)),
          int(v.get('avail_h', 0)))
    a, z = find('TRACKS', 'vscroll')
    check('a vertical scroll bar shows', z is not None)
    S['data']['vy0'] = v.get('vy', 0.0)
    x, y = S['data']['pan_xy']
    ev('WHEELDOWNMOUSE', 'PRESS', x, y)
    ev('WHEELDOWNMOUSE', 'PRESS', x, y)


def s_wheel_vert_check():
    v = view()
    check('plain wheel scrolls through the tracks (like Logic)', v.get('vy', 0) > S['data']['vy0'],
          S['data']['vy0'], '->', round(v.get('vy', 0), 1))
    nudge()
    shot('v5_05_tall_tracks_scrolled')
    x, y = S['data']['pan_xy']
    move(x, y)
    ev('TRACKPADPAN', 'NOTHING', x, y + 60)          # two fingers: through the tracks too


def s_pan_vert_check():
    v = view()
    check('two-finger swipe up / down scrolls through the tracks', abs(v.get('vy', 0) - S['data']['vy0']) > 1,
          round(v.get('vy', 0), 1))
    x, y = S['data']['pan_xy']
    for _ in range(4):
        key('UP_ARROW', x, y, oskey=True)


def s_catch_prep():
    v = view()
    check('Command-Up: back to normal height', abs(v.get('vz', 1.0) - 1.0) < 0.05, round(v.get('vz', 1), 2))
    t = tree()
    t.mx_follow = True
    with bpy.context.temp_override(**ctx('NODE_EDITOR')):
        bpy.ops.screen.animation_play()


def s_catch_play_check():
    from mixxer import audioview
    sc = bpy.context.scene
    v = view()
    D = audioview.song_data(sc)
    now = audioview._now(sc, D)
    check('playing with Catch: the view follows the playhead', v['t0'] <= now <= v['t0'] + v['span'],
          round(v['t0'], 2), round(now, 2))
    x, y = S['data']['pan_xy']
    move(x, y)
    ev('TRACKPADPAN', 'NOTHING', x + 300, y, shift=True)      # scroll the view back while it plays


def s_catch_off_check():
    t = tree()
    check('scrolling while playing turns Catch off (like Logic)', not t.mx_follow, t.mx_follow)
    S['data']['v5'] = view()['t0']


def s_catch_stays():
    v = view()
    check('... and the view stays where you scrolled', abs(v['t0'] - S['data']['v5']) < 1e-3,
          round(S['data']['v5'], 2), round(v['t0'], 2))
    with bpy.context.temp_override(**ctx('NODE_EDITOR')):
        bpy.ops.screen.animation_cancel(restore_frame=False)
    tree().mx_follow = True
    S['data']['v6'] = view()['t0']
    from mixxer import audioview
    a = scope('TRACKS')
    z = next(z for z in zones('TRACKS')[1] if z.kind == 'ruler')
    lay = audioview.LAYOUT[a.as_pointer()]
    x, y = wxy(a, lay[1] + (lay[2] - lay[1]) * 0.6, z.y0 + (z.y1 - z.y0) * 0.2)
    S['data']['seek_f'] = bpy.context.scene.frame_current
    click(x, y)


def s_ruler_check():
    v = view()
    check('clicking the ruler moves the playhead, not the view', bpy.context.scene.frame_current != S['data']['seek_f']
          and abs(v['t0'] - S['data']['v6']) < 1e-3, round(S['data']['v6'], 2), round(v['t0'], 2))


def s_hscroll():
    a, z = find('TRACKS', 'hscroll')
    if z is None:
        check('horizontal scroll bar', False)
        return
    S['data']['v7'] = view()['t0']
    x, y = wxy(a, (z.d['a'] + z.d['b']) / 2, (z.y0 + z.y1) / 2)
    drag(x, y, 60, 0)


def s_hscroll_check():
    check('dragging the scroll bar scrolls', view()['t0'] > S['data'].get('v7', 1e9), S['data'].get('v7'),
          round(view()['t0'], 2))


# ---------------------------------------------------------------- dropping sounds
def _drop(path, x, y, mode='TRACKS', **kw):
    a = scope(mode)
    move(x, y)
    with bpy.context.temp_override(window=win(), screen=win().screen, area=a, region=region_of(a)):
        return bpy.ops.mixxer.drop_sounds('INVOKE_DEFAULT', filepath=path, **kw)


def s_drop_new():
    from mixxer import audioview, logicui
    sc = bpy.context.scene
    tree().mx_zoom = '8'
    a = scope('TRACKS')
    ak = a.as_pointer()
    v = view()
    rows = logicui.ROWS.get(ak, [])
    empty = next((r for r in rows if r[2] == 'empty'), None)
    lay = audioview.LAYOUT[ak]
    xr = lay[1] + (lay[2] - lay[1]) * 0.4
    yr = max(empty[0], 0) + 10 if empty else 20
    x, y = wxy(a, xr, yr)
    S['data']['drop_t'] = logicui._time_x(ak, xr)
    r = _drop(S['data']['clap'], x, y)
    log('drop', r, 'at', round(S['data']['drop_t'], 3), 'v', round(v['t0'], 2), round(v['span'], 2))


def s_drop_new_check():
    from mixxer import tracks
    sc = bpy.context.scene
    ut = tracks.user_tracks(sc)
    ok = len(ut) == 1
    check('a sound dropped under the tracks becomes a new audio track', ok, ut)
    if ok:
        key = ut[0]['key']
        S['data']['key'] = key
        a, b = tracks.region_time(sc, tracks.regions(sc, key)[0])
        exp = tracks.snap_beat(sc, S['data']['drop_t'])
        check('... starting on the beat where it was dropped', abs(a - exp) < 1.01 / sc.render.fps, round(a, 3),
              round(exp, 3))
        p = tracks.strip_path(tracks.regions(sc, key)[0])
        check('... copied into the song folder\'s Audio Files', os.sep + tracks.AUDIO_DIR + os.sep in p and
              os.path.exists(p), p)
    nudge()


def s_drop_on_track():
    from mixxer import audioview, logicui, tracks
    sc = bpy.context.scene
    a = scope('TRACKS')
    ak = a.as_pointer()
    key = S['data'].get('key', 'aud1')
    row = next((r for r in logicui.ROWS.get(ak, []) if r[2] == 'aud' and r[3] == key), None)
    if row is None:
        check('audio track row drawn', False)
        return
    lay = audioview.LAYOUT[ak]
    xr = lay[1] + (lay[2] - lay[1]) * 0.75
    x, y = wxy(a, xr, (row[0] + row[1]) / 2)
    S['data']['drop2_t'] = logicui._time_x(ak, xr)
    r = _drop(S['data']['clap'], x, y)
    log('drop on track', r)


def s_drop_on_track_check():
    from mixxer import tracks
    sc = bpy.context.scene
    key = S['data'].get('key', 'aud1')
    regs = tracks.regions(sc, key)
    check('dropped on the audio track: a second region on it', len(regs) == 2 and len(tracks.user_tracks(sc)) == 1,
          [s.name for s in regs])
    nudge()
    shot('v5_06_dropped_sounds')


def s_region_drag():
    from mixxer import tracks
    sc = bpy.context.scene
    key = S['data'].get('key', 'aud1')
    regs = tracks.regions(sc, key)
    a, zs = zones('TRACKS')
    z = next((z for z in zs if z.kind == 'aud_region' and z.d.get('name') == regs[0].name), None)
    if z is None:
        check('a region zone to drag', False)
        return
    S['data']['reg'] = (regs[0].name, tracks.region_time(sc, regs[0])[0])
    x, y = center(a, z, fy=0.4)
    drag(x, y, 160, 0, steps=8)


def s_region_drag_check():
    from mixxer import tracks
    sc = bpy.context.scene
    name, t_before = S['data'].get('reg', ('', 0))
    s = tracks.strip_named(sc, name)
    t_after = tracks.region_time(sc, s)[0] if s else None
    on_beat = t_after is not None and abs(tracks.snap_beat(sc, t_after) - t_after) < 1.01 / sc.render.fps
    check('dragging a region moves it later, on the beat', t_after is not None and t_after > t_before and on_beat,
          round(t_before, 3), '->', t_after and round(t_after, 3))
    a, zs = zones('TRACKS')
    z = next((z for z in zs if z.kind == 'aud_region' and z.d.get('name') == name), None)
    if z is not None:
        S['data']['n_regs'] = len(tracks.regions(sc, S['data'].get('key', 'aud1')))
        x, y = center(a, z, fy=0.4)
        drag(x, y, 120, 0, steps=8, alt=True)        # Option-drag: a copy


def s_region_copy_check():
    from mixxer import tracks
    sc = bpy.context.scene
    n = len(tracks.regions(sc, S['data'].get('key', 'aud1')))
    check('Option-drag copies a region', n == S['data'].get('n_regs', 0) + 1, S['data'].get('n_regs'), '->', n)
    a = scope('TRACKS')
    r = region_of(a)
    S['data']['n_regs2'] = n
    key('DEL', r.x + r.width // 2, r.y + r.height // 3)


def s_region_delete_check():
    from mixxer import tracks
    sc = bpy.context.scene
    n = len(tracks.regions(sc, S['data'].get('key', 'aud1')))
    check('Delete removes the selected region', n == S['data'].get('n_regs2', 0) - 1, n)


def s_region_menu():
    a, z = find('TRACKS', 'aud_region')
    if z is None:
        return
    x, y = center(a, z)
    move(x, y)
    S['data']['menu_t'] = time.time()
    ev('RIGHTMOUSE', 'PRESS', x, y)
    ev('RIGHTMOUSE', 'RELEASE', x, y)


def s_region_menu_check():
    from mixxer import logicui
    check('right-click a region: its menu', logicui.SEEN.get('audio_region', 0) > S['data'].get('menu_t', 1e18))
    nudge()
    shot('v5_07_region_menu')
    ev('ESC', 'PRESS', 10, 10)
    ev('ESC', 'RELEASE', 10, 10)


def s_drop_riser():
    """A second sound on a new track, dropped in the Mixer (at the playhead)."""
    a = scope('MIXER')
    r = region_of(a)
    x, y = r.x + r.width // 2, r.y + r.height // 2
    S['data']['play_t'] = bpy.context.scene.frame_current
    res = _drop(S['data']['riser'], x, y, mode='MIXER')
    log('drop in mixer', res)


def s_drop_riser_check():
    from mixxer import tracks
    sc = bpy.context.scene
    ut = tracks.user_tracks(sc)
    check('dropped in the Mixer: a new track at the playhead', len(ut) == 2, ut)
    hm = [z.d.get('lane') for z in zones('MIXER')[1] if z.kind == 'strip']
    check('the audio tracks get channel strips', all(t['key'] in hm for t in ut), hm)


def s_job_wait():
    if not _fx_idle() and time.time() - S['ts'] < 240:
        return 0.5
    ac = bpy.data.objects.get('AUDIO_CTRL')
    key = S['data'].get('key', 'aud1')
    check('the visuals measure the new tracks (channels on AUDIO_CTRL)', ac is not None and key + '_hit' in ac.keys(),
          [k for k in (ac.keys() if ac else []) if k.startswith('aud')])
    w = attr('wave_' + key)
    check('... and their waveforms', w is not None and float(np.abs(w).max()) > 0.1)
    return None


def s_aud_mute():
    key = S['data'].get('key', 'aud1')
    a, z = find('TRACKS', 'mute', lane=key)
    if z is None:
        check('audio track M button', False)
        return
    click_zone(a, z)


def s_aud_mute_check():
    key = S['data'].get('key', 'aud1')
    h = attr('ch_%s_hit' % key)
    check('muting an audio track silences its visuals at once', h is not None and float(np.abs(h).max()) == 0.0)
    a, z = find('TRACKS', 'mute', lane=key)
    click_zone(a, z)


def s_aud_unmute_check():
    key = S['data'].get('key', 'aud1')
    h = attr('ch_%s_hit' % key)
    check('... unmuting brings them back at once', h is not None and float(np.abs(h).max()) > 0.3)


def s_folder_fader():
    from mixxer import studio
    sc = bpy.context.scene
    S['data']['vols'] = {s.name: float(s.volume) for s in studio.strips(sc) if studio.is_song(s)}
    a, z = find('MIXER', 'fader', lane='folder')
    if z is None:
        check('folder fader', False)
        return
    x, y = center(a, z, fy=0.5)
    from mixxer import logicui, tracks
    cy = z.d['y0'] + logicui.db_to_pos(logicui.lin_to_db(tracks.folder_volume(sc))) * (z.d['y1'] - z.d['y0'])
    x, y = wxy(a, (z.x0 + z.x1) / 2, cy)
    drag(x, y, 0, -40, steps=6)


def s_folder_fader_check():
    from mixxer import studio, tracks
    sc = bpy.context.scene
    fv = tracks.folder_volume(sc)
    vols = {s.name: float(s.volume) for s in studio.strips(sc) if studio.is_song(s)}
    before = S['data'].get('vols', {})
    ok = fv < 0.95 and all(abs(vols[k] - before[k] * fv) < 1e-3 for k in before)
    check('the folder fader turns all of the song\'s tracks down together', ok, round(fv, 3), vols)
    nudge()
    shot('v5_08_mixer_folder_strip')
    from mixxer import tracks as T
    T.set_folder_volume(sc, 1.0)


def s_mixer_scroll():
    v = view('MIXER')
    S['data']['mx0'] = v.get('mx', 0.0)
    S['data']['mx_over'] = v.get('strips_w', 0) > v.get('avail_w', 1e9)
    a = scope('MIXER')
    r = region_of(a)
    x, y = r.x + r.width // 2, r.y + r.height // 2
    move(x, y)
    ev('TRACKPADPAN', 'NOTHING', x - 150, y)


def s_mixer_scroll_check():
    v = view('MIXER')
    if S['data'].get('mx_over'):
        check('the Mixer scrolls sideways when the strips don\'t fit', v.get('mx', 0) > S['data']['mx0'],
              S['data']['mx0'], '->', v.get('mx'))
    else:
        log('the strips fit: no mixer scroll', v.get('strips_w'), v.get('avail_w'))
    nudge()
    shot('v5_09_mixer_scrolled')
    v['mx'] = 0.0


def s_select_aud():
    key = S['data'].get('key', 'aud1')
    a, z = find('TRACKS', 'track', lane=key)
    if z is None:
        return
    x, y = wxy(a, z.x0 + 8, z.y1 - 4)
    click(x, y)


def s_select_aud_check():
    key = S['data'].get('key', 'aud1')
    check('clicking an audio track header selects it (the Inspector shows it)',
          bpy.context.scene.mixxer_studio.track == key, bpy.context.scene.mixxer_studio.track)
    nudge()
    shot('v5_10_inspector_audio_track')


# ---------------------------------------------------------------- v6: cycle snap, native render (no DreamSequence)
def s_no_dream():
    sc = bpy.context.scene
    a, z = find('CONTROL', 'tx_dream')
    _, za = find('CONTROL', 'tx_auto')
    check('the Studio\'s control bar has no Dream button (DreamSequence removed)', z is None and za is not None)
    hdr = bpy.types.VIEW3D_HT_header._dyn_ui_initialize()
    check('... nor the 3D view\'s header a DreamSequence switch, nor the scene its settings',
          not any('dreamcam' in getattr(f, '__module__', '') for f in hdr) and not hasattr(sc, 'mixxer_dream'))
    from mixxer import transport
    q = transport.bpb(sc)
    f = lambda bar: transport.frame_at(sc, transport.time_at_beat(sc, (bar - 1) * q))   # noqa: E731
    sc.use_preview_range = True
    sc.frame_preview_end = f(16) + 7
    sc.frame_preview_start = f(12) - 6                 # set like Blender's own tools would: off the grid


def s_cycle_snap_check():
    from mixxer import transport
    sc = bpy.context.scene
    a, b, n, on = transport.cycle_bars(sc)
    check('a cycle range set off the grid snaps to bar lines by itself', on and (a, b) == (12, 16),
          (a, b, n, on), sc.frame_preview_start, sc.frame_preview_end)
    sc.use_preview_range = False


def s_back3d():
    with bpy.context.temp_override(**ctx('NODE_EDITOR')):
        bpy.ops.mixxer.open_studio(back=True)


def s_back3d_shot():
    nudge()
    shot('v5_11_3d_view')


# ---------------------------------------------------------------- the Camera panel (the orbit, no DreamSequence)
def s_camera_panel():
    a = ctx()['area']
    x, y = a.x + int(a.width * 0.62), a.y + int(a.height * 0.82)
    move(x, y)
    with bpy.context.temp_override(**ctx()):
        from mixxer import ui                   # (v55: the panel is registered under the name ui._pid gives it)
        r = bpy.ops.wm.call_panel(name=ui._pid('PROPS', 'camera'), keep_open=True)
    log('camera panel', r)
    S['data']['cam_panel'] = 'FINISHED' in r or 'RUNNING_MODAL' in r or 'CANCELLED' not in r


def s_camera_panel_shot():
    shot('v5_13_camera_panel')
    check('the Camera panel opens (the orbit settings, no DreamSequence block)', S['data'].get('cam_panel'))
    a = ctx()['area']
    key('ESC', a.x + int(a.width * 0.62), a.y + int(a.height * 0.82))


def s_native_render():
    sc = bpy.context.scene
    from mixxer import output
    r = sc.render
    if sc.render.film_transparent:                # v7: the default file is the transparent template
        check('the song\'s output is preset for Blender\'s own render (transparent: ProRes 4444 + alpha + audio)',
              r.image_settings.file_format == 'FFMPEG' and r.ffmpeg.codec == 'PRORES' and
              r.image_settings.color_mode == 'RGBA' and r.ffmpeg.audio_codec != 'NONE' and
              sc.get(output.KEY) == 'ALPHA', r.filepath, r.ffmpeg.codec, r.ffmpeg.audio_codec)
    else:
        check('the song\'s output is preset for Blender\'s own render (MP4 with its audio)',
              r.image_settings.file_format == 'FFMPEG' and r.ffmpeg.codec == 'H264' and r.ffmpeg.audio_codec == 'AAC'
              and sc.get(output.KEY) == 'MP4', r.filepath)
    S['data']['render_keep'] = (r.filepath, r.resolution_percentage, sc.frame_start, sc.frame_end,
                                bpy.context.preferences.view.render_display_type)
    r.filepath = os.path.join(OUT, 'native_')
    r.resolution_percentage = 10
    f0 = sc.frame_current
    sc.frame_start, sc.frame_end = f0, f0 + 7
    bpy.context.preferences.view.render_display_type = 'NONE'
    with bpy.context.temp_override(**ctx()):
        res = bpy.ops.render.render('INVOKE_DEFAULT', animation=True)      # what Ctrl F12 does
    log('render', res)
    S['data']['render_t'] = time.time()


def s_native_render_wait():
    if bpy.app.is_job_running('RENDER') and time.time() - S['data']['render_t'] < 300:
        return 0.5
    sc = bpy.context.scene
    vids = [f for f in os.listdir(OUT) if f.startswith('native_') and f.endswith(('.mp4', '.mov'))]
    check('Ctrl F12 renders with Blender\'s own render, Mixxer running (8 frames, %s)' %
          ('ProRes' if sc.render.ffmpeg.codec == 'PRORES' else 'MP4'), bool(vids), vids,
          '%.1fs' % (time.time() - S['data']['render_t']))
    fp, pct, a, b, disp = S['data']['render_keep']
    sc.render.filepath, sc.render.resolution_percentage = fp, pct
    sc.frame_start, sc.frame_end = a, b
    bpy.context.preferences.view.render_display_type = disp
    return None


def s_end():
    log('RESULT pass %d fail %d' % (S['pass'], S['fail']))
    json.dump({'pass': S['pass'], 'fail': S['fail']}, open(os.path.join(OUT, 'result.json'), 'w'))
    LOG.close()
    with bpy.context.temp_override(**ctx()):
        bpy.ops.wm.quit_blender()


STEPS = [(s_start, 3.0), (s_import, 1.0), (s_wait_import, 2.0), (s_studio, 3.0), (s_visuals_check, 0.3),
         (s_folder_check, 0.8),
         (s_folder_close, 0.8), (s_folder_close_check, 0.8), (s_folder_open_check, 0.5),
         (s_song_mute, 0.6), (s_song_mute_check, 0.6), (s_song_unmute_check, 0.5),
         (s_solo_drums, 0.25), (s_solo_drums_check, 0.8), (s_solo_clear, 0.6), (s_solo_clear_check, 0.5),
         (s_scroll_prep, 0.6), (s_trackpad_pan, 0.5), (s_trackpad_pan_check, 0.5), (s_trackpad_back_check, 0.5),
         (s_shift_pan_check, 0.5),
         (s_pinch_check, 0.5), (s_wheel_zoom_check, 0.5), (s_wheel_shift_check, 0.5), (s_cmd_left_check, 0.5),
         (s_z_check, 0.8), (s_z_back_check, 0.8), (s_tall_check, 0.6), (s_wheel_vert_check, 0.8),
         (s_pan_vert_check, 0.6), (s_catch_prep, 1.2), (s_catch_play_check, 0.6), (s_catch_off_check, 0.8),
         (s_catch_stays, 0.6), (s_ruler_check, 0.5), (s_hscroll, 0.6), (s_hscroll_check, 0.5),
         (s_drop_new, 1.0), (s_drop_new_check, 0.8), (s_drop_on_track, 1.0), (s_drop_on_track_check, 0.8),
         (s_region_drag, 0.8), (s_region_drag_check, 0.8), (s_region_copy_check, 0.8),
         (s_region_delete_check, 0.5), (s_region_menu, 1.0), (s_region_menu_check, 0.8),
         (s_drop_riser, 1.0), (s_drop_riser_check, 1.0), (s_job_wait, 1.0), (s_aud_mute, 0.6),
         (s_aud_mute_check, 0.6), (s_aud_unmute_check, 0.5), (s_folder_fader, 0.8), (s_folder_fader_check, 0.8),
         (s_mixer_scroll, 0.6), (s_mixer_scroll_check, 0.8), (s_select_aud, 0.8), (s_select_aud_check, 0.8),
         (s_no_dream, 1.0), (s_cycle_snap_check, 0.5),
         (s_back3d, 1.5), (s_back3d_shot, 0.8),
         (s_camera_panel, 1.2), (s_camera_panel_shot, 0.8),
         (s_native_render, 1.0), (s_native_render_wait, 1.0), (s_end, 1.0)]


def tick():
    if time.time() - S['t0'] > 1200:
        log('TIMEOUT')
        s_end()
        return None
    if time.time() < S['ts'] + S['wait']:
        return 0.1
    if S['i'] >= len(STEPS):
        return None
    fn, wait = STEPS[S['i']]
    try:
        r = fn()
    except Exception:
        S['fail'] += 1
        log('ERROR in', fn.__name__, traceback.format_exc())
        r = None
    if isinstance(r, (int, float)) and r is not None:
        S['ts'], S['wait'] = time.time(), float(r)
        return 0.1
    S['i'] += 1
    S['ts'], S['wait'] = time.time(), wait
    return 0.1


bpy.app.timers.register(tick, first_interval=1.0, persistent=True)
