"""BPM Cameras inside Mixxer (a test build), with simulated clicks:

    Mixxer --enable-event-simulate --python gui_bpmcams.py
    env: MX_TEST_OUT (folder), MX_TEST_FILES (a song), MX_TEST_CACHE (its song folder for the test),
         MX_FAV_FILE (a test favourites file: never yours)

The library's BPM Cameras section: its groups, New Camera's length, a tile per camera playing its preview (the fisheye
ones greyed in EEVEE: a click says Cycles), a star. A tile dragged onto the camera tracks: a BPM camera New Camera long
on a new line, built from the song's beats there; Shift-dragged onto it: it becomes that one; Shift-click: another of
its group; its menu; a double-click on a tile: one at the playhead; a fisheye one refused in EEVEE; Delete and
Command-Z; a double-click on it: the Shot Library on the BPM Cameras; Auto Shots with BPM Cameras; playing with them.
Never saves the file. Results in bpm_log.txt (PASS / FAIL), screenshots next to it."""
import json
import os
import time
import traceback

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_bpmcams'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
CACHE = os.environ.get('MX_TEST_CACHE', '')
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'bpm_log.txt'), 'w')
S = {'pass': 0, 'fail': 0, 't0': time.time()}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXBPMGUI', *a, flush=True)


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
    p = os.path.join(OUT, name + '.png')
    try:
        with bpy.context.temp_override(**ctx()):
            bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=2)
            bpy.ops.screen.screenshot(filepath=p)
    except Exception as e:
        log('shot failed', name, repr(e))
    return p


def nudge():
    S['nx'] = S.get('nx', 300) + 3
    try:
        win().event_simulate('MOUSEMOVE', 'NOTHING', x=S['nx'], y=300)
    except Exception as e:
        log('nudge failed', repr(e))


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


def clickable(zs, mode='TRACKS', margin=8):
    """The zones whose middle is in view and is that zone for the mouse there (not scrolled away or under another
    zone)."""
    from mixxer import logicui
    a = scope(mode)
    if a is None:
        return []
    r = region_of(a)
    out = []
    for z in zs:
        cx, cy = (z.x0 + z.x1) / 2, (z.y0 + z.y1) / 2
        if not (margin <= cx <= r.width - margin and margin <= cy <= r.height - margin):
            continue
        h = logicui.hit(a.as_pointer(), cx, cy)
        if h is not None and h.kind == z.kind and h.d == z.d:
            out.append(z)
    return out


def wy(y, mode='TRACKS'):
    return region_of(scope(mode)).y + y


def unhover():
    """Nothing under the mouse in the Tracks view (a clean screenshot: no + left where the mouse was)."""
    from mixxer import logicui
    a = scope('TRACKS')
    if a is not None:
        logicui.HOVER_Z[a.as_pointer()] = None
        logicui.HOVER[a.as_pointer()] = None
        a.tag_redraw()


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


def row_y(kind, key=None):
    r = next((r_ for r_ in rows(kind) if key is None or r_[3] == key), None)
    return None if r is None else region_of(scope('TRACKS')).y + (r[0] + r[1]) / 2


def click_at(x, y, **mods):
    ev('MOUSEMOVE', 'NOTHING', x, y)
    ev('LEFTMOUSE', 'PRESS', x, y, **mods)
    ev('LEFTMOUSE', 'RELEASE', x, y, **mods)


def key(k, x, y, **mods):
    ev('MOUSEMOVE', 'NOTHING', x, y)
    ev(k, 'PRESS', x, y, **mods)
    ev(k, 'RELEASE', x, y, **mods)


def esc():
    w = win()
    w.event_simulate('ESC', 'PRESS')
    w.event_simulate('ESC', 'RELEASE')


def drag(x0, y0, x1, y1, steps=10, **mods):
    ev('MOUSEMOVE', 'NOTHING', x0, y0)
    ev('LEFTMOUSE', 'PRESS', x0, y0, **mods)
    yield 0.1
    for k in range(1, steps + 1):
        ev('MOUSEMOVE', 'NOTHING', x0 + (x1 - x0) * k / steps, y0 + (y1 - y0) * k / steps, **mods)
    yield 0.3
    ev('LEFTMOUSE', 'RELEASE', x1, y1, **mods)


def dbl(mode, x, y):
    """A double-click at window (x, y) over a Studio view (event_simulate can't make one: the operator is invoked)."""
    a = scope(mode)
    ev('MOUSEMOVE', 'NOTHING', x, y)
    with bpy.context.temp_override(window=win(), screen=win().screen, area=a, region=region_of(a)):
        return bpy.ops.mixxer.scope_double('INVOKE_DEFAULT')


def grab(uid, frac=0.3):
    """Window coordinates of a point on a camera that is the camera itself (not its ends or buttons)."""
    from mixxer import logicui
    a = scope('TRACKS')
    r = region_of(a)
    zs = zones('cam_block', uid=uid)
    if not zs:
        return None
    z = max(zs, key=lambda z_: z_.x1 - z_.x0)
    y = (z.y0 + z.y1) / 2 - 0.15 * (z.y1 - z.y0)
    for d in range(0, int(z.x1 - z.x0), 3):
        for x in (z.x0 + frac * (z.x1 - z.x0) + d, z.x0 + frac * (z.x1 - z.x0) - d):
            if z.x0 + 8 < x < z.x1 - 8:
                h = logicui.hit(a.as_pointer(), x, y)
                if h is not None and h.kind == 'cam_block' and h.d.get('uid') == uid:
                    return r.x + x, r.y + y
    return None


def tile_of(code, kind='lib_btile'):
    return next((z for z in zones(kind, 'SHOTS') if z.d.get('code') == code), None)


def find_tile(code, kind='lib_btile'):
    """A BPM camera's tile in view: when it isn't (scrolled out of view), the search is set to its code first."""
    from mixxer import audioview as av
    z = tile_of(code, kind)
    if z is None:
        bpy.context.window_manager.mixxer_shot_ui.search = code
        av.tag_scopes()
        yield 0.5
        nudge()
        yield 0.3
        z = tile_of(code, kind)
    return z


def magenta(path):
    """The share of a screenshot's pixels that are Blender's missing-texture magenta."""
    try:
        import numpy as np
        img = bpy.data.images.load(path, check_existing=False)
        try:
            px = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
            img.pixels.foreach_get(px)
        finally:
            bpy.data.images.remove(img)
        px = px.reshape(-1, 4)
        return float(((px[:, 0] > 0.85) & (px[:, 1] < 0.15) & (px[:, 2] > 0.85)).mean())
    except Exception as e:
        log('magenta failed', repr(e))
        return -1.0


def no_search():
    from mixxer import audioview as av
    bpy.context.window_manager.mixxer_shot_ui.search = ''
    av.tag_scopes()


def steps():
    yield 4.0
    sc = bpy.context.scene
    if CACHE:
        os.makedirs(CACHE, exist_ok=True)
        sc.mixxer.cache_dir = CACHE
    from mixxer import ui as UI
    log('window', win().width, win().height, UI.build_label())
    with bpy.context.temp_override(**ctx()):
        r = bpy.ops.mixxer.import_audio('EXEC_DEFAULT', filepath=FILES[0])
    log('import', r)
    yield 2.0
    while bpy.context.scene.mixxer.busy and time.time() - S['t0'] < 1700:
        yield 1.0
    sc = bpy.context.scene
    sc.audio_volume = 0.0
    log('imported in %.0f s |' % (time.time() - S['t0']), sc.mixxer.status)
    from mixxer import audioview as av, bpmcams as BC, logicui, sectioncams as SCM, transport
    from mixxer.shots import is_favourite
    st = sc.mixxer_shots
    sui = bpy.context.window_manager.mixxer_shot_ui
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.open_studio()
    for _k in range(8):
        yield 0.5
        nudge()
    # ------------------------------------------------------------------ the BPM Cameras section
    z = next((z for z in zones('lib_sec', 'SHOTS') if z.d['key'] == 'BPMCAMS'), None)
    if z is not None:
        click_at(*zc(z, 'SHOTS'))
    for _k in range(4):
        yield 0.4
        nudge()
    chips = [z.d['key'] for z in sorted(zones('lib_bcat', 'SHOTS'), key=lambda z: (-z.y1, z.x0))]
    lens = sorted(z.d['n'] for z in zones('lib_len', 'SHOTS'))
    tiles = [z.d['code'] for z in sorted(zones('lib_btile', 'SHOTS'), key=lambda z: (-z.y1, z.x0))]
    check('BPM Cameras: its groups, New Camera 1 / 2 / 4 / 8 bars, a tile per BPM camera in the catalogue\'s order',
          sui.section == 'BPMCAMS' and chips == ['ALL', 'FAV', 'BEST', 'BEAT', 'CALM', 'CRAZY', 'FISHEYE'] and
          lens == [1, 2, 4, 8] and len(tiles) >= 6 and tiles == BC.codes()[:len(tiles)] and
          not zones('lib_tile', 'SHOTS') and not zones('lib_ltile', 'SHOTS'), chips, lens, tiles[:8])
    shot('p01_bpm_cameras')
    z = next((z for z in zones('lib_bcat', 'SHOTS') if z.d['key'] == 'FISHEYE'), None)
    if z is not None:
        click_at(*zc(z, 'SHOTS'))
    yield 0.8
    nudge()
    yield 0.4
    ft = [z.d['code'] for z in zones('lib_btile', 'SHOTS')]
    check('Fisheye: the 14 MF ones (greyed: this song renders in %s)' % sc.render.engine, sui.bpm_cat == 'FISHEYE'
          and ft and all(c.startswith('MF') for c in ft) and not SCM.bpm_usable(sc, 'MF1'), ft[:6])
    shot('p02_fisheye_greyed')
    t1 = tile_of('MF2')
    if t1 is not None:
        click_at(*zc(t1, 'SHOTS'))
    yield 0.5
    check('...a click on one says it renders in Cycles only', 'Cycles' in sc.mixxer.status, sc.mixxer.status)
    z = next((z for z in zones('lib_bcat', 'SHOTS') if z.d['key'] == 'ALL'), None)
    if z is not None:
        click_at(*zc(z, 'SHOTS'))
    yield 0.8
    nudge()
    yield 0.3
    zs = yield from find_tile('MB15', 'lib_bstar')      # (the star shows on hover: its place is there all the same)
    if zs is not None:
        click_at(*zc(zs, 'SHOTS'))
    yield 0.6
    check('a star on MB15: one of your favourite BPM cameras (kept as "BPM:MB15")', is_favourite('BPM:MB15') and
          not is_favourite('MB15'), zs is not None)
    no_search()
    yield 0.4
    z = next((z for z in zones('lib_bcat', 'SHOTS') if z.d['key'] == 'FAV'), None)
    if z is not None:
        click_at(*zc(z, 'SHOTS'))
    yield 0.8
    nudge()
    yield 0.3
    fv = [z.d['code'] for z in zones('lib_btile', 'SHOTS')]
    check('...Favourites shows it', sui.bpm_cat == 'FAV' and fv == ['MB15'], fv)
    shot('p03_favourites')
    z = next((z for z in zones('lib_bcat', 'SHOTS') if z.d['key'] == 'ALL'), None)
    if z is not None:
        click_at(*zc(z, 'SHOTS'))
    z4 = next((z for z in zones('lib_len', 'SHOTS') if z.d['n'] == 4), None)
    if z4 is not None:
        click_at(*zc(z4, 'SHOTS'))
    yield 0.6
    check('New Camera: 4 bars', st.new_bars == '4', st.new_bars)
    # ------------------------------------------------------------------ onto the camera tracks
    ta = scope('TRACKS')
    tt = ta.spaces.active.node_tree
    tt.mx_follow = False
    D = av.song_data(sc)
    v = av.view_state(ta.as_pointer(), tt, D)
    v['t0'] = transport.time_at_bar(sc, 14.0)
    v['span'] = 24 * D.bar_len
    av.clamp_view(v, D)
    sc.frame_set(transport.start_frame(sc))
    ta.tag_redraw()
    yield 1.0
    nudge()
    yield 0.5
    n_blocks, n_lines = len(st.blocks), len(st.lines)
    t1 = yield from find_tile('MB15')
    y = row_y('cams')
    if t1 is not None and y is not None:
        x, y0 = zc(t1, 'SHOTS')
        yield from drag(x, y0, x_of_bar(20.4), y, steps=12)
    yield 1.5
    no_search()
    new = max(st.blocks, key=lambda it: it.uid) if len(st.blocks) > n_blocks else None
    cam = bpy.data.objects.get(SCM.CAM)
    check('MB15 dragged onto the Cameras track: a BPM camera 4 bars from the bar line, on a new line on top, keyed '
          '(no recording)', new is not None and SCM.is_bpm(new) and new.bpmcam == 'MB15' and (new.b0, new.b1) == (
              20.0, 24.0) and len(st.lines) == n_lines + 1 and SCM.line_by_uid(sc, new.line)[0] == 0 and
          cam is not None, new and (new.b0, new.b1, new.bpmcam, new.shot), sc.mixxer.status)
    uid = new.uid if new is not None else -1
    ev('MOUSEMOVE', 'NOTHING', win().width - 5, 5)
    ta.tag_redraw()
    yield 0.8
    shot('p04_on_the_track')
    t2 = yield from find_tile('M240-3')
    p = grab(uid, 0.5)
    if t2 is not None and p is not None:
        x, y0 = zc(t2, 'SHOTS')
        yield from drag(x, y0, p[0], p[1], steps=12, shift=True)
    yield 1.5
    no_search()
    it = SCM.by_uid(sc, uid)[1]
    check('M240-3 Shift-dragged onto it: it becomes M240-3 (a cut on every beat), its bars as they were',
          it is not None and it.bpmcam == 'M240-3' and SCM.is_bpm(it) and (it.b0, it.b1) == (20.0, 24.0),
          it and (it.bpmcam, it.b0, it.b1))
    ta.tag_redraw()
    yield 0.6
    shot('p05_cut_ticks')
    p = grab(uid, 0.4)
    if p:
        click_at(*p)
    yield 0.8
    check('a click on it: selected, the Inspector on the camera (its BPM page)', SCM.selection(sc) == [uid] and
          sc.mixxer_studio.track == 'camera', SCM.selection(sc), sc.mixxer_studio.track)
    ev('MOUSEMOVE', 'NOTHING', win().width - 5, 5)
    yield 0.6
    shot('p06_inspector')
    before = it.bpmcam
    p = grab(uid, 0.4)
    if p:
        click_at(*p, shift=True)
    yield 1.0
    it = SCM.by_uid(sc, uid)[1]
    check('Shift-click: another BPM camera of its group (Best)', it is not None and it.bpmcam != before and
          BC.group_of(it.bpmcam) == 'BEST', before, it and it.bpmcam)
    t_m = logicui.SEEN.get('shot_section', 0.0)
    p = grab(uid, 0.5)
    if p:
        ev('MOUSEMOVE', 'NOTHING', *p)
        ev('RIGHTMOUSE', 'PRESS', *p)
        ev('RIGHTMOUSE', 'RELEASE', *p)
    yield 1.0
    check('right-click it: its menu (BPM cameras of its group, Energy, Mirror)', logicui.SEEN.get('shot_section',
                                                                                                  0.0) > t_m)
    shot('p07_menu')
    esc()
    yield 0.5
    # ------------------------------------------------------------------ a double-click on a tile, a fisheye one
    sc.frame_set(int(transport.start_frame(sc) + transport.time_at_bar(sc, 28.3) * transport.fps(sc)))
    n_blocks = len(st.blocks)
    t3 = yield from find_tile('MB10')
    if t3 is not None:
        dbl('SHOTS', *zc(t3, 'SHOTS'))
    yield 1.0
    no_search()
    new = max(st.blocks, key=lambda it_: it_.uid) if len(st.blocks) > n_blocks else None
    check('double-click Tick Orbit: 4 bars of it at the playhead (bar 29) on a line of its own',
          new is not None and new.bpmcam == 'MB10' and (new.b0, new.b1) == (28.0, 32.0), new and (new.b0, new.b1))
    z = next((z for z in zones('lib_bcat', 'SHOTS') if z.d['key'] == 'FISHEYE'), None)
    if z is not None:
        click_at(*zc(z, 'SHOTS'))
    yield 0.8
    nudge()
    yield 0.3
    n_blocks = len(st.blocks)
    t4 = yield from find_tile('MF2')
    y = row_y('cams')
    if t4 is not None and y is not None:
        x, y0 = zc(t4, 'SHOTS')
        yield from drag(x, y0, x_of_bar(34.4), y, steps=12)
    yield 1.0
    check('a fisheye one dragged in (EEVEE): refused, nothing added, it says why', len(st.blocks) == n_blocks and
          'Cycles' in sc.mixxer.status, sc.mixxer.status)
    z = next((z for z in zones('lib_bcat', 'SHOTS') if z.d['key'] == 'ALL'), None)
    if z is not None:
        click_at(*zc(z, 'SHOTS'))
    yield 0.6
    # ------------------------------------------------------------------ Delete, Command-Z
    before = sorted((x_.uid, x_.b0, x_.b1, x_.bpmcam) for x_ in st.blocks)
    p = grab(uid, 0.4)
    if p:
        click_at(*p)
        yield 0.4
        key('DEL', *p)
    yield 0.8
    check('Delete: the BPM camera goes', SCM.by_uid(sc, uid)[1] is None, len(st.blocks))
    if p:
        key('Z', *p, oskey=True)
    yield 1.5
    sc = bpy.context.scene                           # (an undo reloads the file's data: fresh references)
    st = sc.mixxer_shots
    check('Command-Z: back', sorted((x_.uid, x_.b0, x_.b1, x_.bpmcam) for x_ in st.blocks) == before)
    for _k in range(3):
        yield 0.3
    it = SCM.by_uid(sc, uid)[1]
    p_, F0, F1 = SCM.bpm_plan(sc, it) if it is not None else (None, 0, 0)
    cam = bpy.data.objects.get(SCM.CAM)
    ok = False
    if p_ is not None and cam is not None:
        fcs = [f for f in SCM.bake._fcurves(cam) if f.data_path == 'location' and f.array_index == 0]
        if fcs:
            co = [k.co[0] for k in fcs[0].keyframe_points]
            ok = any(F0 - 0.3 <= t <= F0 + 0.1 for t in co) and any(F1 + 0.4 <= t <= F1 + 0.6 for t in co)
    check('...and it is keyed again', ok)
    from mixxer import camstrip
    img = bpy.data.images.get(camstrip.IMG)
    ev('MOUSEMOVE', 'NOTHING', win().width - 5, 5)
    for _k in range(3):
        yield 0.4
        nudge()
    mg = magenta(shot('p07b_after_undo'))
    check('...the camera tracks\' previews still there after Command-Z (none missing: no magenta)', 0.0 <= mg < 0.002 and
          (img is None or os.path.exists(bpy.path.abspath(img.filepath))), round(mg, 4),
          img and bpy.path.abspath(img.filepath))
    # ------------------------------------------------------------------ the Shot Library for it
    t_lib = logicui.SEEN.get('shot_library', 0.0)
    zb = grab(uid, 0.3)
    if zb:
        click_at(*zb)
        yield 0.3
        log('double-click camera', dbl('TRACKS', *zb))
    yield 2.0
    shot('p08_library_window')
    check('double-click it: the Shot Library, on the BPM Cameras', logicui.SEEN.get('shot_library', 0.0) > t_lib and
          sui.lib_kind == 'BPM', sui.lib_kind)
    esc()
    yield 0.5
    # ------------------------------------------------------------------ Auto Shots with BPM Cameras
    with bpy.context.temp_override(**ctx()):
        r = bpy.ops.mixxer.shots_auto('EXEC_DEFAULT', kind='BPM')
    yield 1.5
    autos = [x for x in st.blocks if SCM.line_by_uid(sc, x.line)[1] is not None and
             SCM.group_by_uid(sc, SCM.line_by_uid(sc, x.line)[1].group)[1] is not None and
             SCM.group_by_uid(sc, SCM.line_by_uid(sc, x.line)[1].group)[1].kind == 'AUTO']
    check('Auto Shots with BPM Cameras: a BPM camera on every stretch, none fisheye (EEVEE), the choice kept',
          r == {'FINISHED'} and autos and all(SCM.is_bpm(x) and not BC.is_fisheye(x.bpmcam) for x in autos) and
          st.auto_kind == 'BPM', len(autos), [x.bpmcam for x in autos][:8])
    v['t0'] = transport.time_at_bar(sc, 0.0)
    v['span'] = 64 * D.bar_len
    av.clamp_view(v, D)
    ta.tag_redraw()
    yield 1.0
    mg = magenta(shot('p09_auto_bpm'))
    check('...the camera tracks showing their previews (none missing: no magenta)', 0.0 <= mg < 0.002, round(mg, 4))
    # ------------------------------------------------------------------ playing with them
    f0 = transport.start_frame(sc) + int(transport.time_at_bar(sc, 16.0) * transport.fps(sc))
    sc.frame_set(f0)
    with bpy.context.temp_override(**ctx()):
        bpy.ops.screen.animation_play()
    t0 = time.time()
    yield 4.0
    dt = time.time() - t0
    fa = sc.frame_current
    with bpy.context.temp_override(**ctx()):
        bpy.ops.screen.animation_cancel(restore_frame=False)
    fps_ = (fa - f0) / dt
    check('playing with BPM cameras: %.1f frames a second (the song at %g)' % (fps_, transport.fps(sc)),
          fps_ > 0.5 * transport.fps(sc), fa - f0, round(dt, 2))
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
