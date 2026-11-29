"""Phase 2 inside Mixxer.app, with simulated input:

    Mixxer --enable-event-simulate --python gui_phase2.py
    env: MX_TEST_OUT (folder), MX_TEST_FILES (a song), MX_TEST_CACHE (song cache folder for the test: a copy of the
         song's analysed folder makes the drop instant)

Bass Notes (Find Bass Notes in the background, the channels in React To and on the Mixer's Bass strip, the popover,
the switch between Mixxer's own and Basic Pitch, Remove), Suggest Look (CLAP scores the song in the background,
nothing changes until Apply, Apply and Undo), Fit Shots to the Look (on for a new scene, Auto Shots stay inside the
Look's band), and playback. PASS / FAIL lines go to phase2_log.txt, screenshots next to it."""
import json
import math
import os
import time
import traceback

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_phase2'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
CACHE = os.environ.get('MX_TEST_CACHE', '')
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'phase2_log.txt'), 'w')
S = {'pass': 0, 'fail': 0, 't0': time.time()}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXP2GUI', *a, flush=True)


def check(name, ok, *info):
    S['pass' if ok else 'fail'] += 1
    log('PASS' if ok else 'FAIL', name, *info)


def win():
    return bpy.context.window_manager.windows[0]


def ctx(area_type='VIEW_3D'):
    w = win()
    area = next((a for a in w.screen.areas if a.type == area_type), None) or \
        max(w.screen.areas, key=lambda a: a.width * a.height)
    region = next((r for r in area.regions if r.type == 'WINDOW'), area.regions[0])
    return {'window': w, 'screen': w.screen, 'area': area, 'region': region}


def shot(name):
    try:
        with bpy.context.temp_override(**ctx()):
            bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=1)
            bpy.ops.screen.screenshot(filepath=os.path.join(OUT, name + '.png'))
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
    return a, (logicui.ZONES.get(a.as_pointer(), []) if a else [])


def ev(t, v, x, y):
    win().event_simulate(t, v, x=x, y=y)


def esc():
    w = win()
    w.event_simulate('ESC', 'PRESS')
    w.event_simulate('ESC', 'RELEASE')


def wait_busy(limit):
    t0 = time.time()
    while bpy.context.scene.mixxer.busy and time.time() - t0 < limit:
        yield 0.5


def wait_recording(limit=200):
    from mixxer.shots import sampler
    t0 = time.time()
    while (sampler.running() or sampler.WAITING) and time.time() - t0 < limit:
        yield 0.3


def chan(name):
    me = bpy.data.objects['MX_DATA_Chan'].data
    a = me.attributes.get('ch_' + name)
    if a is None:
        return None
    import numpy as np
    v = np.empty(len(me.vertices), np.float32)
    a.data.foreach_get('value', v)
    return v


def steps():
    yield 4.0
    sc = bpy.context.scene
    if CACHE:
        os.makedirs(CACHE, exist_ok=True)
        sc.mixxer.cache_dir = CACHE
    with bpy.context.temp_override(**ctx()):
        r = bpy.ops.mixxer.import_audio('EXEC_DEFAULT', filepath=FILES[0])
    log('import', r)
    yield 2.0
    yield from wait_busy(1200)
    sc = bpy.context.scene
    log('imported |', sc.mixxer.status, '| error', sc.mixxer.error)
    from mixxer import bake, logicui, songnotes, suggest, sectioncams as SCM, transport
    from mixxer.viz import groups, layers
    d = songnotes.song_dir(sc)
    check('the song stays out of ~/Music/Mixxer', not CACHE or d.startswith(CACHE), d)
    check('the panels are there: Track > Bass Notes, Optional Models',
          hasattr(bpy.types, 'MIXXER_PT_track_notes') and hasattr(bpy.types, 'MIXXER_PT_song_models'))
    # ------------------------------------------------------------------ Bass Notes
    check('Bass Notes: nothing until you ask', songnotes.load(d) is None and chan('bass_note') is None)
    t1 = time.time()
    with bpy.context.temp_override(**ctx()):
        r = bpy.ops.mixxer.bass_notes_find()
    yield 0.5
    check('Find Bass Notes runs in the background (Mixxer stays usable)', r == {'FINISHED'} and sc.mixxer.busy)
    yield from wait_busy(300)
    sc = bpy.context.scene
    res = songnotes.load(d) or {}
    srcs = res.get('sources') or {}
    log('bass notes in %.1f s' % (time.time() - t1), {k: v['summary'] for k, v in srcs.items()},
        res.get('basic_pitch_skipped'), '|', sc.mixxer.status)
    check('... found both ways (Basic Pitch installed: %s)' % songnotes.installed(), 'own' in srcs and
          ('basic_pitch' in srcs) == songnotes.installed(), list(srcs))
    check('... bass_note and bass_pitch baked from Mixxer\'s own notes (the default until you choose)',
          chan('bass_note') is not None and chan('bass_pitch') is not None and songnotes.pick(res) == 'own' and
          songnotes.on(sc))
    check('... in React To, Kinetic and on the Bass strip', 'ch_bass_note' in [c for _, c in groups.REACT_CHANNELS]
          and {'bass_note', 'bass_pitch'} <= set(logicui.channels_of(sc, 'bass')))
    t_p = logicui.SEEN.get('bass_notes_panel', 0.0)
    with bpy.context.temp_override(**ctx()):
        bpy.ops.wm.call_panel(name='MIXXER_PT_bass_notes_pop', keep_open=True)
    yield 1.0
    shot('p01_bass_notes_panel')
    check('the Bass Notes panel, drawn in full (the two ways, the switch, Remove)',
          logicui.SEEN.get('bass_notes_panel', 0.0) > t_p)
    esc()
    yield 0.3
    if 'basic_pitch' in srcs:
        v0 = chan('bass_note')
        with bpy.context.temp_override(**ctx()):
            bpy.ops.mixxer.bass_notes_use(use='basic_pitch')
        yield 0.5
        v1 = chan('bass_note')
        check('the switch: Basic Pitch\'s notes', songnotes.state(sc).get('use') == 'basic_pitch' and v1 is not None
              and (v1 != v0).any())
        with bpy.context.temp_override(**ctx()):
            bpy.ops.mixxer.bass_notes_use(use='own')
        yield 0.5
        check('... and back to Mixxer\'s own, exactly', (chan('bass_note') == v0).all())
    # ------------------------------------------------------------------ the Studio: the Bass strip's sends
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.open_studio()
    yield 3.0
    ta = scope('TRACKS')
    if ta is not None:
        tr = region_of(ta)
        x, y = tr.x + tr.width // 2, tr.y + tr.height // 2
        ev('MOUSEMOVE', 'NOTHING', x, y)
        ev('Z', 'PRESS', x, y)
        ev('Z', 'RELEASE', x, y)
    yield 1.0
    f_drop = transport.frame_at(sc, next((s['start'] for s in SCM.song_sections(sc) if s['label'] == 'Drop'), 30.0))
    sc.frame_set(f_drop + 40)
    yield 1.0
    shot('p02_studio_bass_sends')
    _a, zs = zones('MIXER')
    sends = sorted({z.d.get('ch') for z in zs if z.kind == 'send_name' and z.d.get('lane') == 'bass'})
    check('the Mixer\'s Bass strip sends bass_note and bass_pitch', {'bass_note', 'bass_pitch'} <= set(sends), sends)
    ta, tz = zones('TRACKS')
    zb = next((z for z in tz if z.kind == 'track' and z.d.get('lane') == 'bass'), None)
    t_m = logicui.SEEN.get('track_menu_bass', 0.0)
    if zb is not None:
        tr = region_of(ta)
        x, y = int(tr.x + (zb.x0 + zb.x1) / 2), int(tr.y + (zb.y0 + zb.y1) / 2)
        ev('MOUSEMOVE', 'NOTHING', x, y)
        ev('RIGHTMOUSE', 'PRESS', x, y)
        ev('RIGHTMOUSE', 'RELEASE', x, y)
        yield 1.0
        shot('p02b_bass_track_menu')
    check('the Bass track\'s menu (right-click) has Bass Notes… and draws in full',
          logicui.SEEN.get('track_menu_bass', 0.0) > t_m)
    esc()
    yield 0.3
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.bass_notes_remove()
    yield 0.5
    check('Remove: the channels go, the strip and menus forget them', chan('bass_note') is None and
          'bass_note' not in logicui.channels_of(sc, 'bass'))
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.bass_notes_on()
    yield 0.5
    check('... and come back', chan('bass_note') is not None)
    # ------------------------------------------------------------------ Suggest Look
    look0, env0, pal0 = sc.get('mx_look'), sc.get('mx_env'), sc.mixxer.palette
    if suggest.installed():
        t1 = time.time()
        with bpy.context.temp_override(**ctx()):
            r = bpy.ops.mixxer.suggest_look()
        yield 0.5
        yield from wait_busy(300)
        sc = bpy.context.scene
        rep = suggest.report(sc) or {}
        top = (rep.get('song') or [{}])[0]
        log('suggest in %.1f s' % (time.time() - t1), [(s['look'], s['env'], s['accent'], s['score'], s['prompt'])
                                                       for s in rep.get('song') or []])
        check('Suggest Look: three suggestions for the song and one set per section, in the background',
              r == {'FINISHED'} and len(rep.get('song') or []) == 3 and len(rep.get('sections') or []) ==
              len(SCM.song_sections(sc)))
        check('... and nothing changed by itself', (sc.get('mx_look'), sc.get('mx_env'), sc.mixxer.palette) ==
              (look0, env0, pal0))
        # (undo=True: undo steps, as clicks on the buttons would push them; the operators this test called before
        # pushed none, so the step before Apply is made here)
        with bpy.context.temp_override(**ctx()):
            bpy.ops.mixxer.bass_notes_use('EXEC_DEFAULT', True, use='own')
        yield 0.5
        with bpy.context.temp_override(**ctx()):
            bpy.ops.mixxer.suggest_apply('EXEC_DEFAULT', True, index=0, section=-1)
        yield 1.5
        sc = bpy.context.scene
        check('Apply: the suggestion\'s Look, set and accent', (sc.get('mx_look'), sc.get('mx_env'),
                                                                 sc.mixxer.palette) ==
              (top.get('look'), top.get('env'), top.get('accent')), sc.get('mx_look'), sc.get('mx_env'),
              sc.mixxer.palette)
        shot('p03_suggested_look_applied')
        v3 = ctx()['area']                             # Cmd+Z over the 3D view, as you'd press it
        r3 = next(r for r in v3.regions if r.type == 'WINDOW')
        x, y = r3.x + r3.width // 2, r3.y + r3.height // 2
        ev('MOUSEMOVE', 'NOTHING', x, y)
        win().event_simulate('Z', 'PRESS', x=x, y=y, oskey=True)
        win().event_simulate('Z', 'RELEASE', x=x, y=y, oskey=True)
        yield 2.0
        sc = bpy.context.scene
        check('... Undo takes it back (and only it: the song, its sections and its bass notes stay)',
              (sc.get('mx_look'), sc.get('mx_env'), sc.mixxer.palette) == (look0, env0, pal0) and
              len(SCM.song_sections(sc)) == len(rep.get('sections') or []) and chan('bass_note') is not None,
              sc.get('mx_look'), sc.get('mx_env'), sc.mixxer.palette, len(SCM.song_sections(sc)))
        with bpy.context.temp_override(**ctx()):
            bpy.ops.mixxer.suggest_apply(index=0, section=-1)
        yield 1.5
        sc = bpy.context.scene
    else:
        log('CLAP is not installed here: Suggest Look skipped')
    # ------------------------------------------------------------------ Fit Shots to the Look
    st = sc.mixxer_shots
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.shots_auto()
    yield 1.0
    yield from wait_recording()
    yield 1.0
    sc = bpy.context.scene
    st = sc.mixxer_shots
    check('Auto Shots in a new scene: Fit Shots to the Look on', st.fit_look and 'fit_look' in st.keys(),
          [(round(it.b0, 1), it.shot) for it in st.blocks])
    base, _heading, size = SCM.subject(sc)
    lo, hi = SCM.look_band(sc, size)
    c = (base.x, base.y, base.z + 0.45 * size[2])
    els = []
    secs = SCM.song_sections(sc)
    for s in secs:
        f0, f1 = transport.frame_at(sc, s['start']) + 2, transport.frame_at(sc, s['end']) - 2
        for k in range(8):
            sc.frame_set(int(f0 + (f1 - f0) * k / 7.0))
            cam = sc.camera
            if cam is None or cam.name != SCM.CAM:
                continue
            p = cam.matrix_world.translation
            els.append(math.degrees(math.atan2(p.z - c[2], math.hypot(p.x - c[0], p.y - c[1]))))
    check('... every section camera stays inside %s\'s band (%d to %d degrees, 1.5 degrees of give)' %
          (sc.get('mx_look'), lo, hi), els and lo - 1.5 <= min(els) and max(els) <= hi + 1.5,
          round(min(els or [0]), 1), round(max(els or [0]), 1))
    sc.frame_set(f_drop + 40)
    yield 1.0
    shot('p04_drop_with_fit_shots')
    # ------------------------------------------------------------------ plays
    sc.frame_set(f_drop)
    t1 = time.time()
    with bpy.context.temp_override(**ctx()):
        bpy.ops.screen.animation_play()
    yield 3.0
    with bpy.context.temp_override(**ctx()):
        bpy.ops.screen.animation_cancel(restore_frame=False)
    yield 0.5
    check('it plays (%d frames in %.1f s)' % (sc.frame_current - f_drop, time.time() - t1),
          sc.frame_current > f_drop + 10)
    log('RESULT pass %d fail %d' % (S['pass'], S['fail']))
    json.dump({'pass': S['pass'], 'fail': S['fail']}, open(os.path.join(OUT, 'result.json'), 'w'))
    LOG.close()
    with bpy.context.temp_override(**ctx()):
        bpy.ops.wm.quit_blender()


GEN = steps()


def tick():
    try:
        return next(GEN)
    except StopIteration:
        return None
    except Exception:
        log('ERROR', traceback.format_exc())
        try:
            log('RESULT pass %d fail %d (stopped)' % (S['pass'], S['fail']))
            LOG.close()
            with bpy.context.temp_override(**ctx()):
                bpy.ops.wm.quit_blender()
        except Exception:
            pass
        return None


bpy.app.timers.register(tick, first_interval=1.0)
