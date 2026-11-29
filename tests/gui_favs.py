"""v17 inside Mixxer.app with simulated clicks: the project tempo's confidence, the Tempo Check, your favourite shots
and Auto Shots by pace, a shot dragged in.

    Mixxer --enable-event-simulate --python gui_favs.py
    env: MX_TEST_OUT (folder), MX_TEST_FILES (a song), MX_TEST_CACHE (its song folder for the test),
         MX_FAV_FILE (a test favourites file: never yours), MX_TEMPOCHECK_DIR (where the Tempo Check writes)

Imports the song (Parasitic Autopsy: tempo changes, a blast beat, Beat This!'s runs apart for a while) and checks the
Track panel's confidence lines as the app draws them (which run won, how sure, how well the runs and Mixxer's own
tracker agree, the stretches they hear apart, a warning when one stays unsure), runs the Tempo Check from its button
and opens its table, then in the Studio: a star on a tile of the Shots view (the favourites file changes, the star
fills), the Favourites tab (only your starred shots), Auto Shots with your favourites (a group of lines, a camera per
stretch by pace, music shots on the beat), and a shot dragged onto the tracks (a new line where it is dropped, one
bar). Results in favs_log.txt (PASS / FAIL), screenshots next to it."""
import json
import os
import time
import traceback

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_favs'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
CACHE = os.environ.get('MX_TEST_CACHE', '')
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'favs_log.txt'), 'w')
S = {'pass': 0, 'fail': 0, 't0': time.time()}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXFAVGUI', *a, flush=True)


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
            bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=2)     # (the shot reads the frame before)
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


def zones(kind, mode='TRACKS', **match):
    from mixxer import logicui
    a = scope(mode)
    return [z for z in logicui.ZONES.get(a.as_pointer(), []) if z.kind == kind and
            all(z.d.get(k) == v for k, v in match.items())] if a else []


def rows(kind=None):
    from mixxer import logicui
    a = scope('TRACKS')
    return [r for r in logicui.ROWS.get(a.as_pointer(), []) if kind is None or r[2] == kind]


def ev(t, v, x, y, **kw):
    win().event_simulate(t, v, x=int(x), y=int(y), **kw)


def zc(z, mode='TRACKS'):
    r = region_of(scope(mode))
    return r.x + (z.x0 + z.x1) / 2, r.y + (z.y0 + z.y1) / 2


def x_of_bar(b):
    from mixxer import audioview as av, transport
    a = scope('TRACKS')
    r = region_of(a)
    lay = av.LAYOUT.get(a.as_pointer())
    t = transport.time_at_bar(bpy.context.scene, b)
    return r.x + lay[1] + (t - lay[3]) / (lay[4] - lay[3]) * (lay[2] - lay[1])


def click_at(x, y, **mods):
    ev('MOUSEMOVE', 'NOTHING', x, y)
    ev('LEFTMOUSE', 'PRESS', x, y, **mods)
    ev('LEFTMOUSE', 'RELEASE', x, y, **mods)


def drag(x0, y0, x1, y1, steps=10, **mods):
    ev('MOUSEMOVE', 'NOTHING', x0, y0)
    ev('LEFTMOUSE', 'PRESS', x0, y0, **mods)
    yield 0.1
    for k in range(1, steps + 1):
        ev('MOUSEMOVE', 'NOTHING', x0 + (x1 - x0) * k / steps, y0 + (y1 - y0) * k / steps, **mods)
    yield 0.3
    ev('LEFTMOUSE', 'RELEASE', x1, y1, **mods)


def esc():
    w = win()
    w.event_simulate('ESC', 'PRESS')
    w.event_simulate('ESC', 'RELEASE')


def wait_recording(limit=240):
    from mixxer.shots import sampler
    t0 = time.time()
    while (sampler.running() or sampler.WAITING) and time.time() - t0 < limit:
        yield 0.3


class _L:
    """A UILayout stand-in that records the labels a panel draws."""
    def __init__(self):
        self.items = []
        self.alert = False
        self.scale_y = self.scale_x = 1.0
        self.enabled = self.active = True

    def _sub(self, *a, **k):
        return self
    row = column = box = split = grid_flow = column_flow = _sub

    def label(self, text='', **k):
        self.items.append(text)

    def operator(self, *a, **k):
        class _O:
            def __setattr__(self, k_, v_):
                object.__setattr__(self, k_, v_)
        return _O()

    def prop(self, *a, **k):
        pass

    def separator(self, **k):
        pass

    def menu(self, *a, **k):
        pass

    def popover(self, *a, **k):
        pass

    def progress(self, *a, **k):
        pass


def steps():
    yield 4.0
    sc = bpy.context.scene
    if CACHE:
        os.makedirs(CACHE, exist_ok=True)
        sc.mixxer.cache_dir = CACHE
    log('favourites file', os.environ.get('MX_FAV_FILE'), 'tempo check', os.environ.get('MX_TEMPOCHECK_DIR'))
    with bpy.context.temp_override(**ctx()):
        r = bpy.ops.mixxer.import_audio('EXEC_DEFAULT', filepath=FILES[0])
    log('import', r)
    yield 2.0
    while bpy.context.scene.mixxer.busy and time.time() - S['t0'] < 1700:
        yield 1.0
    sc = bpy.context.scene
    sc.audio_volume = 0.0
    log('imported in %.0f s |' % (time.time() - S['t0']), sc.mixxer.status)
    from mixxer import bake, sectioncams as SCM, shots as SH, tempo_ui, tempocheck_ui, transport
    info = bake.song_cached(sc) or {}
    b = info.get('beats') or {}
    nr = b.get('neural') or {}
    vote = nr.get('vote') or {}
    log('tempo', b.get('mode'), round(float(b.get('bpm', 0)), 2), round(float(b.get('bpm_min', 0)), 1),
        round(float(b.get('bpm_max', 0)), 1), [(e['bar'], round(e['bpm'], 1), '%d/%d' % (e['num'], e['den']))
                                               for e in b.get('tempo_map') or []][:24])
    log('vote', json.dumps(vote)[:1500])
    log('neural', json.dumps({k: v for k, v in nr.items() if k != 'vote'})[:600])
    log('warning', b.get('warning'))
    try:
        from mixxer import songfeel
        log('feel', [(r_['label'], r_.get('text'), round(r_['intensity'], 2), r_.get('why'))
                     for r_ in songfeel.sections(sc)])
    except Exception as e:
        log('feel n/a', e)
    # ------------------------------------------------------------------ the confidence display
    L = _L()
    tempo_ui.draw_tempo(L, bpy.context)
    txt = [t for t in L.items if t]
    log('track panel', txt)
    check('the Track panel draws the tempo\'s confidence: which Beat This! run won, how sure', any(
        t.startswith('Tempo from Beat This!') and 'confidence' in t for t in txt), txt[:6])
    check('...how well its two runs agree, and Mixxer\'s own tracker', any('mix and drums runs agree' in t for t in txt)
          and any(t.startswith("Mixxer's own tracker") for t in txt))
    spans = vote.get('spans') or []
    if spans:
        check('...the stretches the runs hear apart, each with its tempos and which run is used there (%d)'
              % len(spans), any('hear different tempos here' in t for t in txt) and
              sum(1 for t in txt if t.endswith(' BPM') and ' - ' in t) >= len(spans) and
              sum(1 for t in txt if t.startswith(('using the', 'unsure: using the'))) >= len(spans),
              [t for t in txt if 'BPM' in t or 'using the' in t])
    pa = next((a for a in win().screen.areas if a.type == 'PROPERTIES'), None)
    if pa is not None:
        try:
            pa.spaces.active.context = 'SCENE'
        except Exception:
            pass
        pa.tag_redraw()
        yield 0.5
        px, py = pa.x + pa.width // 2, pa.y + pa.height // 2
        for _k in range(14):                           # scrolled down to the Track panel's Tempo
            ev('WHEELDOWNMOUSE', 'PRESS', px, py)
            ev('WHEELDOWNMOUSE', 'RELEASE', px, py)
            yield 0.05
    yield 1.5
    shot('g01_track_confidence')
    # ------------------------------------------------------------------ the Tempo Check
    with bpy.context.temp_override(**ctx()):
        r = bpy.ops.mixxer.tempo_check()
    log('tempo check', r)
    yield 1.0
    t1 = time.time()
    while tempocheck_ui.running() and time.time() - t1 < 600:
        yield 1.0
    rep = tempocheck_ui.report() or {}
    rows_ = rep.get('songs') or []
    me = next((r_ for r_ in rows_ if r_.get('song') == info.get('name')), None)
    log('tempo check report', json.dumps(rows_)[:2500])
    check('the Tempo Check (its button): a row for the song with Beat This! on the mix and the drums, Mixxer\'s own '
          'tracker, the file name\'s tempo and a verdict (%s)' % (me or {}).get('verdict'), me is not None and
          me.get('bt_mix') and me.get('bt_drums') and me.get('own') and me.get('verdict') in
          ('agree', 'octave', 'check') and os.path.exists(tempocheck_ui.report_path('csv')), me)
    check('...in Mixxer\'s folder for it (here the test one), the songs\' folders untouched',
          tempocheck_ui.report_path().startswith(os.environ.get('MX_TEMPOCHECK_DIR', '') or '~') and
          not any(f.startswith('tempo_check') for f in os.listdir(os.path.dirname(me['folder']) if me else OUT)))
    tr = tempocheck_ui.table_rows(rep)
    check('...its table: song, name, own, mix, drums, project and the verdict', tr and len(tr[0][0]) == 6, tr[:2])
    a3 = ctx()['area']
    ev('MOUSEMOVE', 'NOTHING', a3.x + a3.width // 2, a3.y + a3.height // 2)
    with bpy.context.temp_override(**ctx()):
        r = bpy.ops.mixxer.tempo_check_show('INVOKE_DEFAULT')
    log('tempo check show', r)
    yield 1.5
    shot('g02_tempo_check')
    esc()
    yield 0.5
    # ------------------------------------------------------------------ the Studio: stars, Favourites, Auto Shots
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.open_studio()
    yield 3.0
    sa = scope('SHOTS')
    check('the Studio opens with the Shots view under the monitor', sa is not None)
    yield 1.0
    favs0 = SH.favourites()
    za = [x for x in zones('lib_cat', 'SHOTS') if x.d.get('key') == 'ALL']      # (Suggested opens on your favourites)
    if za:
        click_at(*zc(za[0], 'SHOTS'))
    yield 1.0
    stars = [z for z in zones('lib_star', 'SHOTS') if z.d['code'] not in favs0]
    z = stars[0] if stars else None
    if z is not None:
        click_at(*zc(z, 'SHOTS'))
    yield 1.0
    code = z.d['code'] if z is not None else ''
    fav_file = os.environ.get('MX_FAV_FILE', '')
    on_disk = json.load(open(fav_file)).get('codes') if fav_file and os.path.exists(fav_file) else None
    check('a click on a tile\'s star: that shot is one of your favourites (the file: %s)' % fav_file,
          z is not None and SH.is_favourite(code) and on_disk == SH.favourites(), code, on_disk)
    shot('g03_star')
    zs = [x for x in zones('lib_star', 'SHOTS') if x.d['code'] == code]
    if zs:
        click_at(*zc(zs[0], 'SHOTS'))
    yield 1.0
    check('...again: no longer', not SH.is_favourite(code) and SH.favourites() == favs0)
    zc_ = [x for x in zones('lib_cat', 'SHOTS') if x.d.get('key') == 'FAV']
    if zc_:
        click_at(*zc(zc_[0], 'SHOTS'))
    yield 1.5
    from mixxer import shotlib
    shown = [x.d['code'] for x in zones('lib_tile', 'SHOTS') if x.d['code'] != shotlib.EMPTY]
    from mixxer import shots_ui
    tab = [s_['code'] for s_ in shots_ui.visible_shots(bpy.context.window_manager.mixxer_shot_ui)]
    check('the Favourites tab: your starred shots and nothing else (the tiles in view: the first %d of them)'
          % len(shown), bool(zc_) and shown and tab == SH.favourites() and shown == tab[:len(shown)] and
          bpy.context.window_manager.mixxer_shot_ui.category == 'FAV', shown, tab)
    shot('g04_favourites_tab')
    st = sc.mixxer_shots
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.shots_auto()
    yield 1.0
    yield from wait_recording()
    yield 1.0
    ag = [g for g in st.groups if g.kind == 'AUTO']
    lines = {ln.uid for ln in st.lines if ag and ln.group == ag[0].uid}
    au = sorted((it for it in st.blocks if it.line in lines), key=lambda it: it.b0)
    log('auto shots', [(round(it.b0, 2), round(it.b1, 2), it.shot, it.lights, it.trigger) for it in au])
    favs = SH.favourites()
    check('Auto Shots: a group of lines, a camera on every stretch from your favourites by pace (%d cameras)' % len(au),
          ag and len(au) >= len(SCM.song_sections(sc)) and all(it.shot in favs for it in au) and
          all(SH.shot_class(it.shot) == SCM.pace_at(sc, it.b0 + 1e-3, it.b1) for it in au) and
          all(a.shot != b_.shot for a, b_ in zip(au[:-1], au[1:])), [it.shot for it in au][:12])
    check('...music shots on the beat (Bars per Lap Auto)', all(it.lap_auto and it.beat_lock for it in au))
    zt = zones('cam_group_toggle', group=ag[0].uid) if ag else []
    if zt:
        click_at(*zc(zt[0]))
    yield 1.5
    shot('g05_auto_shots_open')
    # ------------------------------------------------------------------ a shot dragged in: a new line, one bar
    from mixxer import audioview as av
    ta = scope('TRACKS')
    tt = ta.spaces.active.node_tree
    tt.mx_follow = False
    D = av.song_data(sc)
    v = av.view_state(ta.as_pointer(), tt, D)
    v['t0'] = transport.time_at_bar(sc, 14.0)
    v['span'] = 24 * D.bar_len
    av.clamp_view(v, D)
    ta.tag_redraw()
    yield 1.0
    tiles = [x for x in zones('lib_tile', 'SHOTS') if x.d['code'] != shotlib.EMPTY]
    rc = rows('cams')
    n_lines, n_blocks = len(st.lines), len(st.blocks)
    bar = 20.4
    if tiles and rc:
        x, y = zc(tiles[0], 'SHOTS')
        yield from drag(x, y, x_of_bar(bar), region_of(scope('TRACKS')).y + (rc[0][0] + rc[0][1]) / 2, steps=12)
    yield 1.2
    yield from wait_recording()
    new = max(st.blocks, key=lambda it: it.uid) if len(st.blocks) > n_blocks else None
    check('a shot dragged onto the Cameras track: a new line on top, a one-bar camera from the bar line there',
          new is not None and len(st.lines) == n_lines + 1 and SCM.line_by_uid(sc, new.line)[0] == 0 and
          (new.b0, new.b1) == (20.0, 21.0) and new.shot == tiles[0].d['code'], new and (new.b0, new.b1, new.shot))
    shot('g06_dropped_one_bar')
    sc.frame_set(transport.frame_at(sc, transport.time_at_bar(sc, 20.5)))
    yield 0.8
    check('...it is on there (the latest-starting camera)', SCM.block_at(sc, 20.5)[1] is not None and
          SCM.block_at(sc, 20.5)[1].uid == (new.uid if new else -1))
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
