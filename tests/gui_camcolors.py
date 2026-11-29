"""v18 inside Mixxer.app with simulated clicks: the Studio's Shots view with the column to itself (no Scope under it;
an older Studio loses its Scope on its own), New Camera's length (the Shots view's 1 / 2 / 4 / 8 bars), shots dragged
onto the camera tracks (as long as that, each on a new line in a colour of its own, the camera wearing its line's
colour: checked on the screen's pixels), a camera's Length, and the note when Mixxer was updated while open.

    Mixxer --enable-event-simulate --python gui_camcolors.py
    env: MX_TEST_OUT (folder), MX_TEST_FILES (a song), MX_TEST_CACHE (its song folder for the test),
         MX_FAV_FILE (a test favourites file: never yours)

Never saves the file. Results in colors_log.txt (PASS / FAIL), screenshots next to it."""
import json
import os
import time
import traceback

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_camcolors'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
CACHE = os.environ.get('MX_TEST_CACHE', '')
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'colors_log.txt'), 'w')
S = {'pass': 0, 'fail': 0, 't0': time.time()}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXCOLGUI', *a, flush=True)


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
            bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=2)     # (the shot reads the frame before)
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


def modes():
    out = []
    for a in win().screen.areas:
        t = getattr(a.spaces.active, 'node_tree', None) if a.type == 'NODE_EDITOR' else None
        if t is not None and getattr(t, 'bl_idname', '') == 'MixxerScopeTree':
            out.append(t.mx_mode)
    return sorted(out)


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


def wait_recording(limit=240):
    from mixxer.shots import sampler
    t0 = time.time()
    while (sampler.running() or sampler.WAITING) and time.time() - t0 < limit:
        yield 0.3


def pixels(path):
    """(width, height, flat RGBA floats) of a screenshot."""
    img = bpy.data.images.load(path, check_existing=False)
    try:
        w, h = img.size
        px = list(img.pixels)
    finally:
        bpy.data.images.remove(img)
    return w, h, px


def px_at(P, x, y):
    """The colour at window pixel (x, y) (the areas' own pixels: on a Retina screen twice the window's size in points),
    or None outside the screenshot."""
    w, h, px = P
    full = max(a.x + a.width for a in win().screen.areas) + 4.0      # (the window in the areas' pixels)
    s = w / full if full > w * 1.2 or full < w * 0.8 else 1.0
    xi, yi = int(x * s), int(y * s)
    if not (0 <= xi < w and 0 <= yi < h):
        return None
    i = (yi * w + xi) * 4
    return tuple(round(v, 3) for v in px[i:i + 3])


def near(c, want, tol=0.035):
    return c is not None and len(c) == 3 and all(abs(a - b) <= tol for a, b in zip(c, want))


class _L:
    """A UILayout stand-in that records the labels a panel draws."""
    def __init__(self):
        self.items = []
        self.alert = False

    def _sub(self, *a, **k):
        return self
    row = column = box = _sub

    def label(self, text='', **k):
        self.items.append(text)


def steps():
    yield 4.0
    sc = bpy.context.scene
    if CACHE:
        os.makedirs(CACHE, exist_ok=True)
        sc.mixxer.cache_dir = CACHE
    log('window', win().width, win().height, 'favourites file', os.environ.get('MX_FAV_FILE'))
    from mixxer import ui as UI
    log('build', UI.build_label(), 'newer on disk:', UI.newer_build())
    check('Mixxer knows its build and sees no newer one on disk', UI.newer_build() is None, UI.build_label())
    with bpy.context.temp_override(**ctx()):
        r = bpy.ops.mixxer.import_audio('EXEC_DEFAULT', filepath=FILES[0])
    log('import', r)
    yield 2.0
    while bpy.context.scene.mixxer.busy and time.time() - S['t0'] < 1700:
        yield 1.0
    sc = bpy.context.scene
    sc.audio_volume = 0.0
    log('imported in %.0f s |' % (time.time() - S['t0']), sc.mixxer.status)
    from mixxer import audioview as av, camlines_ui as CL, sectioncams as SCM, shotlib, transport
    from mixxer import workspace as W
    st = sc.mixxer_shots
    # ------------------------------------------------------------------ the Studio: the Shots view has the column
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.open_studio()
    for _k in range(8):
        yield 0.5
        nudge()
    m = modes()
    sa, mon = scope('SHOTS'), next((a for a in win().screen.areas if a.type == 'VIEW_3D'), None)
    log('studio areas', [(a.type, getattr(getattr(a.spaces.active, 'node_tree', None), 'mx_mode', ''), a.x, a.y,
                          a.width, a.height) for a in win().screen.areas])
    foot = min(a.y for a in win().screen.areas)
    gap = 4.0 * float(bpy.context.preferences.system.pixel_size or 1.0) + 2.0     # (the screen's edges between areas)
    check('the Studio: no Scope, the Shots view under the monitor down to the window\'s foot', 'SCOPE' not in m and
          sa is not None and mon is not None and sa.y <= foot + 3 and abs((sa.y + sa.height) - mon.y) <= gap and
          abs(sa.x - mon.x) <= 2, m, sa and (sa.y, sa.height), mon and mon.y, foot)
    shot('c01_studio')
    # an older Studio: the Scope under the Shots view goes on its own (its room to the Shots view)
    ws = win().workspace
    h_full = sa.height if sa is not None else 0
    if sa is not None:
        _top, bot = W._split(win(), sa, 'HORIZONTAL', 0.44)
        W.scope_area(bot, 'Scope Vector', 'SCOPE')
    for _k in range(4):
        yield 0.25
        nudge()
    had = 'SCOPE' in modes()
    for _k in range(3):
        yield 0.3
        nudge()
    shot('c02_old_studio_with_scope')
    if W.SCOPE_GONE in ws.keys():
        del ws[W.SCOPE_GONE]
    for _k in range(10):
        yield 0.4
        nudge()
        if 'SCOPE' not in modes():
            break
    for _k in range(4):                              # (the areas get their new sizes on the next redraws)
        yield 0.3
        nudge()
    sa2 = scope('SHOTS')
    check('an older Studio (the Scope under the Shots view): the Scope goes on its own, the Shots view takes its '
          'room', had and 'SCOPE' not in modes() and sa2 is not None and abs(sa2.height - h_full) <= 6 and
          ws.get(W.SCOPE_GONE), had, modes(), sa2 and sa2.height, h_full)
    check('...and the Scope is still a click away (the view\'s header)', any(
        it[0] == 'SCOPE' for it in av.MODES))
    shot('c03_scope_gone')
    # ------------------------------------------------------------------ New Camera: 1 / 2 / 4 / 8 bars
    yield 0.5
    lz = zones('lib_len', 'SHOTS')
    check('the Shots view: New Camera 1 / 2 / 4 / 8 bars, 1 bar lit to start with', sorted(z.d['n'] for z in lz) ==
          [1, 2, 4, 8] and st.new_bars == '1', [z.d['n'] for z in lz], st.new_bars)
    z8 = next((z for z in lz if z.d['n'] == 8), None)
    if z8 is not None:
        click_at(*zc(z8, 'SHOTS'))
    yield 0.8
    check('a click on 8 bars: new cameras are 8 bars long', st.new_bars == '8' and SCM.new_bars(sc) == 8.0,
          st.new_bars, sc.mixxer.status)
    p = shot('c04_new_camera_8_bars')
    # ------------------------------------------------------------------ shots dragged in: 8 bars, colours
    ta = scope('TRACKS')
    tt = ta.spaces.active.node_tree
    tt.mx_follow = False
    D = av.song_data(sc)
    v = av.view_state(ta.as_pointer(), tt, D)
    v['t0'] = transport.time_at_bar(sc, 14.0)
    v['span'] = 40 * D.bar_len
    av.clamp_view(v, D)
    sc.frame_set(transport.start_frame(sc))
    ta.tag_redraw()
    yield 1.0
    nudge()
    yield 0.5
    tiles = [x for x in zones('lib_tile', 'SHOTS') if x.d['code'] != shotlib.EMPTY]
    news = []
    for k, bar in enumerate((20.4, 28.4)):
        rc = rows('cams')
        if not (tiles and rc):
            break
        n_lines, n_blocks = len(st.lines), len(st.blocks)
        x, y = zc(tiles[k], 'SHOTS')
        yield from drag(x, y, x_of_bar(bar), region_of(scope('TRACKS')).y + (rc[0][0] + rc[0][1]) / 2, steps=12)
        yield 1.2
        yield from wait_recording()
        new = max(st.blocks, key=lambda it: it.uid) if len(st.blocks) > n_blocks else None
        news.append(new.uid if new else -1)
        check('shot %d dragged onto the Cameras track: an 8-bar camera from the bar line, on a new line on top' % (k + 1),
              new is not None and len(st.lines) == n_lines + 1 and SCM.line_by_uid(sc, new.line)[0] == 0 and
              (new.b0, new.b1) == (float(int(bar)), float(int(bar)) + 8.0) and new.shot == tiles[k].d['code'],
              new and (new.b0, new.b1, new.shot))
    cols = [SCM.color_id(ln, i) for i, ln in enumerate(st.lines)]
    check('each new line a colour of its own, never its neighbour\'s', len(cols) >= 2 and
          all(a != b for a, b in zip(cols[:-1], cols[1:])), cols)
    SCM.set_selection(sc, [], -1, lines=False)                     # (no white handles over the pixels read below)
    SCM.set_line_selection(sc, [])
    ev('MOUSEMOVE', 'NOTHING', win().width - 5, 5)
    ta.tag_redraw()
    yield 1.0
    p = shot('c05_dropped_in_colour')
    P = pixels(p)
    log('screenshot', P[0], P[1], 'window', win().width, win().height)
    ui = av._ui_scale(bpy.context)
    rg = region_of(scope('TRACKS'))
    for uid in news:
        it = SCM.by_uid(sc, uid)[1]
        zb = [z for z in zones('cam_block', uid=uid)]
        if it is None or not zb:
            check('camera %s drawn' % uid, False)
            continue
        z = max(zb, key=lambda z_: z_.x1 - z_.x0)
        rgb = SCM.line_rgb(sc, it.line)
        want_bar = tuple(c * CL.BAR_K for c in rgb)
        got = px_at(P, rg.x + z.x1 - 4 * ui, rg.y + z.y1 - 9 * ui)
        row = next((r_ for r_ in rows('camline') if r_[3] == it.line), None)
        got_h = px_at(P, rg.x + 8.5 * ui, rg.y + (row[0] + row[1]) / 2) if row else None
        check('camera %s wears its line\'s colour: its name bar %s (want %s), the line\'s stripe %s (want %s)' % (
            it.shot, got, tuple(round(c, 3) for c in want_bar), got_h, rgb), near(got, want_bar) and
            got_h is not None and near(got_h, rgb))
    # a camera on the Cameras track (the program): its cut's name bar in the same colour
    rc = rows('cams')
    it = SCM.by_uid(sc, news[-1])[1] if news else None
    zp = [z for z in zones('cam_prog') if it is not None and z.d.get('uid') == it.uid]
    if zp and it is not None:
        z = zp[0]
        got = px_at(P, rg.x + z.x1 - 4 * ui, rg.y + z.y1 - 9 * ui)
        want = tuple(c * CL.BAR_K for c in SCM.line_rgb(sc, it.line))
        check('...and its cut on the Cameras track (the program) the same colour: %s (want %s)' % (
            got, tuple(round(c, 3) for c in want)), near(got, want))
    # ------------------------------------------------------------------ a camera's Length (right-click > Length)
    u0 = news[0] if news else -1
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.cam_length(uid=u0, bars=1.0)
    it0 = SCM.by_uid(sc, u0)[1]
    check('Length > 1 Bar on a camera: one bar from where it starts', it0 is not None and it0.b1 - it0.b0 == 1.0,
          it0 and (it0.b0, it0.b1))
    st.new_bars = '1'
    tip = CL.HINTS['cam_gap_add'](sc)
    check('back to 1 bar: the hints say a one-bar camera', 'one-bar' in tip, tip)
    yield 0.5
    # ------------------------------------------------------------------ Mixxer updated while open: the note
    UI._RUNNING -= 3600.0
    UI._BUILD['at'] = 0.0
    L = _L()
    UI.draw_update_note(L)
    check('Mixxer updated while it is open: a note to quit and reopen it (the panel)', UI.newer_build() is not None
          and any('quit' in t.lower() for t in L.items), L.items)
    ev('MOUSEMOVE', 'NOTHING', win().width - 5, 5)
    av.tag_scopes()
    yield 1.0
    shot('c06_update_note')
    UI._RUNNING += 3600.0
    UI._BUILD['at'] = 0.0
    check('...and none once it runs the newest', UI.newer_build() is None)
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
