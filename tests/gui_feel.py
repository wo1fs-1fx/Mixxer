"""How fast the song feels, inside Mixxer.app, with simulated clicks:

    Mixxer --enable-event-simulate --python gui_feel.py
    env: MX_TEST_OUT (folder), MX_TEST_FILES (a song), MX_TEST_CACHE (song cache folder for the test)

Imports a song Mixxer has never analysed (so Feel-based timing starts on), opens the Studio: the Feel track over the
arrangement (the intensity, a block per section), a click on a section opens its Feel menu, a section set to Half
time shows in the track and in the Track panel's line, marks by ear (Slow / Medium / Fast) and the comparison, the
Feel & Intensity panel, Feel-based timing off and on again with Auto Shots, playback. Results go to feel_log.txt
(PASS / FAIL lines) and screenshots next to it."""
import json
import os
import time
import traceback

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_feel'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
CACHE = os.environ.get('MX_TEST_CACHE', '')
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'feel_log.txt'), 'w')
S = {'pass': 0, 'fail': 0, 't0': time.time()}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXFEELGUI', *a, flush=True)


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


def find(mode, kind, **match):
    from mixxer import logicui
    a = scope(mode)
    for z in logicui.ZONES.get(a.as_pointer(), []) if a else []:
        if z.kind == kind and all(z.d.get(k) == v for k, v in match.items()):
            return a, z
    return a, None


def ev(t, v, x, y):
    win().event_simulate(t, v, x=x, y=y)


def click(mode, kind, button='LEFTMOUSE', **match):
    a, z = find(mode, kind, **match)
    if z is None:
        log('no zone', mode, kind, match)
        return False
    r = region_of(a)
    x, y = int(r.x + (z.x0 + z.x1) / 2), int(r.y + (z.y0 + z.y1) / 2)
    ev('MOUSEMOVE', 'NOTHING', x, y)
    ev(button, 'PRESS', x, y)
    ev(button, 'RELEASE', x, y)
    return True


def esc():
    w = win()
    w.event_simulate('ESC', 'PRESS')
    w.event_simulate('ESC', 'RELEASE')


def wait_recording(limit=150):
    from mixxer.shots import sampler
    t0 = time.time()
    while (sampler.running() or sampler.WAITING) and time.time() - t0 < limit:
        yield 0.3
    log('  recordings done after %.1f s' % (time.time() - t0))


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
    while bpy.context.scene.mixxer.busy and time.time() - S['t0'] < 900:
        yield 1.0
    sc = bpy.context.scene
    log('imported |', sc.mixxer.status, '| error', sc.mixxer.error)
    from mixxer import logicui, sectioncams as SCM, songfeel, transport
    from mixxer.engine import feel as FE
    secs = SCM.song_sections(sc)
    ctrl = bpy.data.objects.get('AUDIO_CTRL')
    check('the song stays out of ~/Music/Mixxer', not CACHE or str(sc.get('mixxer_dir', '')).startswith(CACHE),
          sc.get('mixxer_dir'))
    check('a song Mixxer never analysed: measured, Feel-based timing on, intensity / feel / feel_bar baked',
          songfeel.measured(sc) and songfeel.timing_on(sc) and sc.mixxer_feel.timing and ctrl is not None and
          all(k in ctrl.keys() for k in songfeel.CHANNELS), songfeel.timing_on(sc))
    rows = songfeel.sections(sc)
    log('feel', [(r['label'], r['intensity'], r.get('text')) for r in rows])
    # ------------------------------------------------------------------ the Studio's Feel track
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.open_studio()
    yield 3.0
    ta = scope('TRACKS')                          # Z over the tracks: the whole song (the Studio opens on 8 bars)
    if ta is not None:
        tr = region_of(ta)
        x, y = tr.x + tr.width // 2, tr.y + tr.height // 2
        ev('MOUSEMOVE', 'NOTHING', x, y)
        ev('Z', 'PRESS', x, y)
        ev('Z', 'RELEASE', x, y)
    yield 1.0
    shot('f01_studio_feel_track')
    a, z = find('TRACKS', 'feel_section', index=1)
    nz = len([q for q in logicui.ZONES.get(a.as_pointer(), []) if q.kind == 'feel_section']) if a else 0
    zs = [q for q in logicui.ZONES.get(a.as_pointer(), []) if q.kind == 'section'] if a else []
    check('the Studio\'s Feel track: a block per section', z is not None and nz == len(secs), nz, len(secs))
    zsec = next((q for q in zs if q.d.get('index') == 1), None)
    check('... right under the arrangement lane, lined up with its sections', z is not None and zsec is not None and
          abs(z.y1 - zsec.y0) < 2.0 and abs(z.x0 - zsec.x0) < 1.0 and abs(z.x1 - zsec.x1) < 1.0,
          z and (z.y1, z.x0, z.x1), zsec and (zsec.y0, zsec.x0, zsec.x1))
    t_menu = logicui.SEEN.get('MIXXER_MT_feel_section_full', 0.0)
    click('TRACKS', 'feel_section', index=1)
    yield 1.0
    shot('f02_feel_menu')
    check('a click on a section opens its Feel menu (drawn in full: feel, marks, the switch)',
          logicui.SEEN.get('MIXXER_MT_feel_section_full', 0.0) > t_menu and sc.get('mx_sel_section') == 1)
    esc()
    yield 0.5
    # ------------------------------------------------------------------ a section felt half time
    j = next((i for i, r in enumerate(rows) if r.get('factor') == 1.0 and r['end'] - r['start'] > 6.0), 1)
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.feel_set(index=j, factor='0.5')
    yield 1.0
    r = songfeel.sections(sc)[j]
    check('section %d set to Half time: "%s"' % (j + 1, r.get('text')), r.get('factor') == 0.5 and
          r.get('override') == 0.5 and 'half time' in r.get('text', ''))
    sc.frame_set(transport.frame_at(sc, 0.5 * (secs[j]['start'] + secs[j]['end'])))
    yield 0.5
    line = songfeel.feel_line(sc)
    check('the Track panel\'s line under the playhead: "%s"' % line, 'half time' in line)
    check('the feel channel is 0.5 there', abs(float(ctrl['feel']) - 0.5) < 1e-4, float(ctrl['feel']))
    shot('f03_half_time_in_the_feel_track')
    # ------------------------------------------------------------------ marks by ear
    order = sorted(range(len(rows)), key=lambda i: rows[i]['intensity'])
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.feel_mark(index=order[0], mark='SLOW')
        bpy.ops.mixxer.feel_mark(index=order[-1], mark='FAST')
        bpy.ops.mixxer.feel_mark(index=order[len(order) // 2], mark='MEDIUM')
    yield 1.0
    rep = songfeel.report(sc)
    check('3 marks by ear: the comparison reports them (%s agree)' % rep.get('agree'), rep.get('marked') == 3 and
          'agree' in rep)
    shot('f04_marks_in_the_feel_track')
    t_p = logicui.SEEN.get('feel_panel', 0.0)
    with bpy.context.temp_override(**ctx()):
        bpy.ops.wm.call_panel(name='MIXXER_PT_feel_pop', keep_open=True)
    yield 1.0
    shot('f05_feel_panel')
    check('the Feel & Intensity panel, drawn in full (switch, sections with S / M / F, comparison, weights)',
          logicui.SEEN.get('feel_panel', 0.0) > t_p)
    sc.mixxer_feel.show_weights = True
    t_p = logicui.SEEN.get('feel_panel', 0.0)
    with bpy.context.temp_override(**ctx()):
        bpy.ops.wm.call_panel(name='MIXXER_PT_feel_pop', keep_open=True)
    yield 1.0
    shot('f05b_feel_panel_weights')
    check('... with its weight sliders open', logicui.SEEN.get('feel_panel', 0.0) > t_p)
    esc()
    yield 0.3
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.feel_mark(index=order[0], mark='NONE')
    yield 0.5
    check('Not marked takes a mark away', songfeel.report(sc).get('marked') == 2, songfeel.report(sc).get('marked'))
    esc()
    yield 0.5
    # ------------------------------------------------------------------ Feel-based timing and Auto Shots
    # (one camera per section, the shots of its label and intensity: your favourites in gui_favs.py)
    sc.mixxer_shots.auto_prefer_favs, sc.mixxer_shots.auto_every = False, '0'
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.shots_auto()
    yield 1.0
    yield from wait_recording()
    yield 1.0
    st = sc.mixxer_shots
    tiers = [FE.tier(r['intensity']) for r in songfeel.sections(sc)]
    from mixxer import shots as SH
    paces = [SCM.pace_at(sc, it.b0 + 1e-3, it.b1) for it in st.blocks]
    check('Auto Shots with Feel-based timing: shots by the pace its intensity and feel give, and its label, every one '
          'a music shot on the beat (v21) %s' % [it.shot for it in st.blocks],
          len(st.blocks) == len(tiers) and
          all(it.shot in SH.sync_pool((s_['label'] or 'Main').title(), p_) and it.beat_lock
              for it, p_, s_ in zip(st.blocks, paces, secs)), tiers, paces)
    G = SCM.grid(sc)
    uid_j = st.blocks[j].uid
    it = st.blocks[j]
    _f0, _f1, _b0, N_on, bar_s = SCM.plan(sc, it, G, SCM._Native(it.shot))
    sc.mixxer_feel.timing = False
    yield 1.5
    it = SCM.by_uid(sc, uid_j)[1]
    _f0, _f1, _b0, N_off, _bs = SCM.plan(sc, it, G, SCM._Native(it.shot))
    from mixxer.shots import retime as RT
    check('Feel-based timing off: the half-time section\'s Auto laps go back to the shot\'s own speed (%s -> %s '
          'bars)' % (N_on, N_off), not songfeel.timing_on(sc) and
          N_off == RT.auto_bars(SCM._Native(it.shot), bar_s, 1.0, beats=SH.shot_beats(it.shot) if it.beat_lock else None)
          and N_on >= N_off)
    sc.mixxer_feel.timing = True
    yield 1.5
    check('... and on again', songfeel.timing_on(sc) and (songfeel.load_settings(songfeel.song_dir(sc)) or {}).get(
        'timing') is True)
    shot('f06_studio_with_feel_shots')
    # ------------------------------------------------------------------ plays with it all
    sc.frame_set(transport.frame_at(sc, secs[0]['start']) + 2)
    t1 = time.time()
    with bpy.context.temp_override(**ctx()):
        bpy.ops.screen.animation_play()
    yield 3.0
    with bpy.context.temp_override(**ctx()):
        bpy.ops.screen.animation_cancel(restore_frame=False)
    yield 0.5
    check('it plays (%d frames in %.1f s)' % (sc.frame_current, time.time() - t1), sc.frame_current > 10)
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.shots_clear()
    yield 0.5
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
