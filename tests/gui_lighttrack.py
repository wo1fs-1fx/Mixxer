"""The library's sections and the Lights track inside Mixxer (a test build), with simulated clicks:

    Mixxer --enable-event-simulate --python gui_lighttrack.py
    env: MX_TEST_OUT (folder), MX_TEST_FILES (a song), MX_TEST_CACHE (its song folder for the test),
         MX_FAV_FILE (a test favourites file: never yours)

The library (the Shots view) opens on Cameras as before, with Lights and BPM Cameras beside it (BPM Cameras: their
own tiles, gui_bpmcams.py);
Lights shows the drum presets first, the light groups and New Lights' length (8 bars to start with). Presets dragged
onto the Lights track (under the camera tracks) come in New Lights long on a new light line where they are dropped, in
a colour of their own; Shift-drop onto lights gives them the preset; a double-click puts lights at the playhead. On
the track: click, drag along the bars, drag an end, Delete, Command-Z, the right-click menus, + and a line's M. The
layers panel: line headers clicked and Command-clicked, Command-G (a group), the group closed (its lights in one row)
and opened, its M, line headers dragged to the top and into the group, the group's header dragged, a box over empty
space, S / M / L, the group's menu, a preset dropped into the group. While the song plays the lights have no shadows;
F12 while it plays stops it first, so the render has them; stopped, they're back. The cameras behave as before (a shot
dragged onto the camera tracks). Never saves the file. Results in lights_log.txt (PASS / FAIL), screenshots next to
it."""
import json
import os
import time
import traceback

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_lighttrack'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
CACHE = os.environ.get('MX_TEST_CACHE', '')
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'lights_log.txt'), 'w')
S = {'pass': 0, 'fail': 0, 't0': time.time()}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXLTGUI', *a, flush=True)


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


def grab(uid, frac=0.4):
    """Window coordinates of a point on a light block that is the block itself (not its ends)."""
    from mixxer import logicui
    a = scope('TRACKS')
    r = region_of(a)
    zs = zones('lt_block', uid=uid)
    if not zs:
        return None
    z = max(zs, key=lambda z_: z_.x1 - z_.x0)
    y = (z.y0 + z.y1) / 2
    for d in range(0, int(z.x1 - z.x0), 3):
        for x in (z.x0 + frac * (z.x1 - z.x0) + d, z.x0 + frac * (z.x1 - z.x0) - d):
            if z.x0 + 8 < x < z.x1 - 8:
                h = logicui.hit(a.as_pointer(), x, y)
                if h is not None and h.kind == 'lt_block' and h.d.get('uid') == uid:
                    return r.x + x, r.y + y
    return None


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
    from mixxer import audioview as av, logicui, sectioncams as SCM, transport
    from mixxer.lights import blocks as LB
    st, lt = sc.mixxer_shots, sc.mixxer_lights
    sui = bpy.context.window_manager.mixxer_shot_ui
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.open_studio()
    for _k in range(8):
        yield 0.5
        nudge()
    # ------------------------------------------------------------------ the library's sections
    secs = [z.d['key'] for z in sorted(zones('lib_sec', 'SHOTS'), key=lambda z: z.x0)]
    check('the library: Lights, BPM Cameras, Cameras across its top, on Cameras to start with',
          secs == ['LIGHTS', 'BPMCAMS', 'CAMERAS'] and sui.section == 'CAMERAS', secs, sui.section)
    lens = sorted(z.d['n'] for z in zones('lib_len', 'SHOTS'))
    tiles = zones('lib_tile', 'SHOTS')
    check('Cameras as before: the shots playing, New Camera 1 / 2 / 4 / 8 bars', lens == [1, 2, 4, 8] and
          len(tiles) > 4 and not zones('lib_ltile', 'SHOTS'), lens, len(tiles))
    shot('l01_library_cameras')
    z = next((z for z in zones('lib_sec', 'SHOTS') if z.d['key'] == 'BPMCAMS'), None)
    if z is not None:
        click_at(*zc(z, 'SHOTS'))
    for _k in range(3):
        yield 0.3
        nudge()
    check('BPM Cameras: their own tiles (not the Machine Shots\' or the lights\')', sui.section == 'BPMCAMS' and
          zones('lib_btile', 'SHOTS') and not zones('lib_tile', 'SHOTS') and not zones('lib_ltile', 'SHOTS'),
          sui.section, len(zones('lib_btile', 'SHOTS')))
    shot('l02_library_bpm_cameras')
    z = next((z for z in zones('lib_sec', 'SHOTS') if z.d['key'] == 'LIGHTS'), None)
    if z is not None:
        click_at(*zc(z, 'SHOTS'))
    for _k in range(4):
        yield 0.3
        nudge()
    lt_tiles = [z.d['id'] for z in sorted(zones('lib_ltile', 'SHOTS'), key=lambda z: (-z.y1, z.x0))]
    cats = [z.d['key'] for z in zones('lib_lcat', 'SHOTS')]
    llens = sorted(z.d['n'] for z in zones('lib_llen', 'SHOTS'))
    check('Lights: the drum presets (D1 Kick Pump first), the light groups, New Lights 1-16 bars (8 to start with)',
          sui.section == 'LIGHTS' and lt_tiles[:3] == ['D1', 'D2', 'D3'] and cats[:2] == ['DRUMS', 'A'] and
          llens == [1, 2, 4, 8, 16] and lt.new_bars == '8' and not zones('lib_tile', 'SHOTS'),
          lt_tiles[:9], cats, llens, lt.new_bars)
    shot('l03_library_lights')
    # ------------------------------------------------------------------ the Lights track under the cameras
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
    from mixxer import camlines_ui as CL
    rl, rc = rows('lights'), [r for r in rows() if r[2] in CL.ROW_KINDS]
    check('the Lights track: under the camera tracks', rl and rc and rl[0][1] <= min(r[0] for r in rc) + 1,
          rl and rl[0][:2], rc and [r[:3] for r in rc])
    # presets dragged onto the Lights track
    news = []
    for k, (pid, bar) in enumerate((('D4', 20.4), ('D1', 30.4))):
        tz = next((z for z in zones('lib_ltile', 'SHOTS') if z.d['id'] == pid), None)
        y = row_y('lights')
        if tz is None or y is None:
            check('preset %s dragged onto the Lights track' % pid, False, tz, y)
            continue
        n_lines, n_blocks = len(lt.lines), len(lt.blocks)
        x, y0 = zc(tz, 'SHOTS')
        yield from drag(x, y0, x_of_bar(bar), y, steps=12)
        yield 1.0
        new = max(lt.blocks, key=lambda it: it.uid) if len(lt.blocks) > n_blocks else None
        news.append(new.uid if new else -1)
        check('%s dragged onto the Lights track: 8 bars from the bar line, on a new light line on top' % pid,
              new is not None and len(lt.lines) == n_lines + 1 and LB.line_by_uid(sc, new.line)[0] == 0 and
              (new.b0, new.b1) == (float(int(bar)), float(int(bar)) + 8.0) and new.preset == pid,
              new and (new.b0, new.b1, new.preset, new.code))
    cols = [SCM.color_id(ln, i) for i, ln in enumerate(lt.lines)]
    check('each new light line a colour of its own', len(cols) == 2 and cols[0] != cols[1], cols)
    from mixxer.lights import build as LTB, rigs as RG
    for _k in range(6):
        yield 0.3
    hb = {u: [f for f, k in LTB.hits_by_block(sc).get(u, []) if str(k).startswith('big')] for u in news if u > 0}
    check('the lights are made and keyed a moment later (their hits on the track)', RG.collection() is not None and
          all(hb.get(u) for u in hb) and any(o.type == 'LIGHT' for o in RG.objects()),
          {u: len(v) for u, v in hb.items()}, len(RG.objects()))
    ev('MOUSEMOVE', 'NOTHING', win().width - 5, 5)
    ta.tag_redraw()
    yield 0.8
    shot('l04_presets_on_the_track')
    # Shift-drop onto lights: they get the preset
    if len(news) == 2 and news[1] > 0:
        tz = next((z for z in zones('lib_ltile', 'SHOTS') if z.d['id'] == 'D6'), None)
        it = LB.by_uid(sc, news[1])[1]
        y = row_y('lightline', it.line)
        if tz is not None and y is not None:
            n_blocks = len(lt.blocks)
            x, y0 = zc(tz, 'SHOTS')
            yield from drag(x, y0, x_of_bar(it.b0 + 3.5), y, steps=12, shift=True)
            yield 1.0
            it = LB.by_uid(sc, news[1])[1]
            check('Shift-drop Hat Sparkle onto lights: they get it (same place, no new block)', it is not None and
                  it.preset == 'D6' and it.code == 'L13' and len(lt.blocks) == n_blocks and (it.b0, it.b1) == (
                      30.0, 38.0), it and (it.preset, it.b0, it.b1))
    # New Lights 2 bars, a double-click on a tile: lights at the playhead
    z2 = next((z for z in zones('lib_llen', 'SHOTS') if z.d['n'] == 2), None)
    if z2 is not None:
        click_at(*zc(z2, 'SHOTS'))
    yield 0.6
    check('a click on 2 bars: new lights are 2 bars long', lt.new_bars == '2', lt.new_bars)
    sc.frame_set(int(transport.start_frame(sc) + transport.time_at_bar(sc, 50.3) * transport.fps(sc)))
    tz = next((z for z in zones('lib_ltile', 'SHOTS') if z.d['id'] == 'D5'), None)
    n_blocks = len(lt.blocks)
    if tz is not None:
        dbl('SHOTS', *zc(tz, 'SHOTS'))
    yield 0.8
    new = max(lt.blocks, key=lambda it: it.uid) if len(lt.blocks) > n_blocks else None
    check('double-click Snare Strobe: 2 bars of it at the playhead (bar 51) on a line of its own',
          new is not None and (new.b0, new.b1) == (50.0, 52.0) and new.preset == 'D5', new and (new.b0, new.b1))
    # ------------------------------------------------------------------ on the track: select, drag, an end, Delete
    u = news[0] if news else -1
    p = grab(u)
    if p:
        click_at(*p)
    yield 0.6
    check('a click on lights: selected, the Inspector on the Lights track', LB.selection(sc) == [u] and
          sc.mixxer_studio.track == 'lights' and sc.get(LB.FOCUS) == 'light', LB.selection(sc),
          sc.mixxer_studio.track)
    ta.tag_redraw()
    yield 0.5
    shot('l05_selected_inspector')
    it = LB.by_uid(sc, u)[1]
    a0, e0 = it.b0, it.b1
    p = grab(u, 0.3)
    if p:
        yield from drag(p[0], p[1], p[0] + (x_of_bar(a0 + 2.0) - x_of_bar(a0)), p[1], steps=10)
    yield 0.8
    it = LB.by_uid(sc, u)[1]
    check('drag lights 2 bars on: on the bars', it is not None and (it.b0, it.b1) == (a0 + 2.0, e0 + 2.0),
          it and (it.b0, it.b1))
    ze = next((z for z in zones('lt_edge', uid=u) if z.d.get('side') == 'R'), None)
    if ze is not None:
        x, y = zc(ze)
        yield from drag(x - 1, y, x - 1 + (x_of_bar(e0 + 4.0) - x_of_bar(e0 + 2.0)), y, steps=8)
    yield 0.8
    it = LB.by_uid(sc, u)[1]
    check('drag its end: 2 bars longer', it is not None and (it.b0, it.b1) == (a0 + 2.0, e0 + 4.0),
          it and (it.b0, it.b1))
    shot('l06_moved_longer')
    before = sorted((x_.uid, x_.b0, x_.b1) for x_ in lt.blocks)
    p = grab(u)
    if p:
        click_at(*p)
        yield 0.4
        key('DEL', *p)
    yield 0.8
    check('Delete: the lights go', LB.by_uid(sc, u)[1] is None, len(lt.blocks))
    if p:
        key('Z', *p, oskey=True)
    yield 1.5
    sc = bpy.context.scene                           # (an undo reloads the file's data: fresh references)
    lt, st = sc.mixxer_lights, sc.mixxer_shots
    check('Command-Z: back', sorted((x_.uid, x_.b0, x_.b1) for x_ in lt.blocks) == before)
    for _k in range(4):
        yield 0.3
    from mixxer.lights import build as LTB
    check('...and its lights keyed again for it', bool(LTB.hits_by_block(sc).get(u)), u)
    # ------------------------------------------------------------------ the menus, +, M
    for kind, menu, label in (('lt_block', 'light_block', 'lights'), ('lt_line_head', 'light_line', 'a light line'),
                              ('lt_head', 'lights_track', 'the Lights track')):
        t_m = logicui.SEEN.get(menu, 0.0)
        zs = zones(kind)
        if zs:
            pt = (grab(zs[0].d['uid']) or zc(zs[0])) if kind == 'lt_block' else zc(zs[0])
            ev('MOUSEMOVE', 'NOTHING', *pt)
            ev('RIGHTMOUSE', 'PRESS', *pt)
            ev('RIGHTMOUSE', 'RELEASE', *pt)
        yield 1.0
        check('right-click %s: its menu' % label, bool(zs) and logicui.SEEN.get(menu, 0.0) > t_m)
        if kind == 'lt_block':
            shot('l07_lights_menu')
        esc()
        yield 0.5
    sc.frame_set(int(transport.start_frame(sc) + transport.time_at_bar(sc, 60.2) * transport.fps(sc)))
    n_blocks, n_lines = len(lt.blocks), len(lt.lines)
    za = zones('lt_add_here')
    if za:
        click_at(*zc(za[0]))
    yield 0.8
    new = max(lt.blocks, key=lambda it: it.uid) if len(lt.blocks) > n_blocks else None
    check('+ on the Lights track: lights at the playhead on a line of their own (the preset picked last)',
          new is not None and new.b0 == 60.0 and len(lt.lines) == n_lines + 1 and new.preset == 'D5',
          new and (new.b0, new.preset))
    zm = zones('lt_line_mute')
    luid = zm[0].d['line'] if zm else None
    if zm:
        click_at(*zc(zm[0]))
    yield 0.6
    ln = LB.line_by_uid(sc, luid)[1] if luid else None
    check('M on a light line: muted', ln is not None and ln.mute)
    ta.tag_redraw()
    yield 0.5
    shot('l08_track')
    zm = clickable(zones('lt_line_mute', line=luid)) if luid else []
    if zm:
        click_at(*zc(zm[0]))
    yield 0.6
    check('...M again: on', luid and not LB.line_by_uid(sc, luid)[1].mute)
    # ------------------------------------------------------------------ the layers panel: headers, groups, moves
    def show_lights():
        """Scroll the Tracks view so the Lights track is at the top (when the tracks overflow it)."""
        vv = av.VIEW.get(ta.as_pointer())
        rl = rows('lights')
        if vv is not None and rl:                       # (the rows above it: the camera tracks)
            vv['vy'] = max(r_[1] for r_ in rows()) - rl[0][1]
        ta.tag_redraw()

    def header_ys():
        return sorted(clickable(zones('lt_line_head')), key=lambda z_: -z_.y1)

    def settle(n=3):
        for _k in range(n):
            yield 0.3
            nudge()
            ta.tag_redraw()
    show_lights()
    yield from settle()
    hs = header_ys()
    l0, l1 = (hs[0].d['line'], hs[1].d['line']) if len(hs) > 1 else (0, 0)
    if len(hs) > 1:
        click_at(*zc(hs[0]))
        yield 0.4
        click_at(*zc(hs[1]), oskey=True)
    yield 0.6
    check('click a light line\'s header, Command-click another: both lines selected (the Inspector: the line)',
          len(hs) > 1 and set(LB.line_selection(sc)) == {l0, l1} and not LB.selection(sc), LB.line_selection(sc))
    ev('MOUSEMOVE', 'NOTHING', win().width - 5, 5)
    unhover()
    yield 0.5
    shot('l09_lines_selected')
    ng = len(lt.groups)
    if len(hs) > 1:
        key('G', *zc(hs[1]), oskey=True)
    yield 1.0
    gid = max((g_.uid for g_ in lt.groups), default=0)
    yield from settle()
    rk = [(r_[2], r_[3]) for r_ in rows()]
    check('Command-G: the two lines in a new group (a folder row over them)', len(lt.groups) == ng + 1 and
          LB.line_by_uid(sc, l0)[1].group == gid == LB.line_by_uid(sc, l1)[1].group and ('lightgroup', gid) in rk,
          [(g_.uid, g_.name) for g_ in lt.groups])
    shot('l10_grouped')
    zt = clickable(zones('lt_group_toggle', group=gid))
    if zt:
        click_at(*zc(zt[0]))
    yield from settle()
    rk = [(r_[2], r_[3]) for r_ in rows()]
    check('the group\'s triangle: closed, one row with its lines\' lights in it', bool(zt) and
          not LB.group_by_uid(sc, gid)[1].open and ('lightgroup', gid) in rk and ('lightline', l0) not in rk and
          ('lightline', l1) not in rk, rk[-8:])
    zb = [z for it in list(lt.blocks) if it.line in (l0, l1) for z in clickable(zones('lt_block', uid=it.uid))]
    ub_ = zb[0].d['uid'] if zb else -1
    if zb:
        click_at(*zc(zb[0]))
    yield 0.6
    check('...a click on lights in the closed group: selected', bool(zb) and LB.selection(sc) == [ub_],
          LB.selection(sc), len(zb))
    ev('MOUSEMOVE', 'NOTHING', win().width - 5, 5)
    unhover()
    yield 0.5
    shot('l11_group_closed')
    zt = clickable(zones('lt_group_toggle', group=gid))
    if zt:
        click_at(*zc(zt[0]))
    yield from settle()
    check('...the triangle again: open', LB.group_by_uid(sc, gid)[1].open)
    mine = [it.uid for it in lt.blocks if it.line in (l0, l1)]
    zgm = clickable(zones('lt_group_mute', group=gid))
    if zgm:
        click_at(*zc(zgm[0]))
    yield from settle(6)
    hb = LTB.hits_by_block(sc)
    check('M on the group: its lines\' lights are left out (the others still play)', bool(zgm) and
          LB.group_by_uid(sc, gid)[1].mute and mine and not any(u_ in hb for u_ in mine) and
          any(it.uid in hb for it in lt.blocks if it.line not in (l0, l1)), mine, sorted(hb))
    zgm = clickable(zones('lt_group_mute', group=gid))
    if zgm:
        click_at(*zc(zgm[0]))
    yield from settle(6)
    hb = LTB.hits_by_block(sc)
    check('...M again: on', not LB.group_by_uid(sc, gid)[1].mute and all(u_ in hb for u_ in mine))
    # drag a line's header onto the Lights track: to the top; onto the top half of a grouped line: into the group
    hs = header_ys()
    la_ = hs[-1].d['line'] if hs else 0
    yl = row_y('lights')
    if hs and yl is not None:
        x, y = zc(hs[-1])
        yield from drag(x, y, x, yl, steps=10)
    yield from settle()
    check('drag the lowest line\'s header onto the Lights track: that line to the top', la_ and
          LB.line_by_uid(sc, la_)[0] == 0 and LB.line_by_uid(sc, la_)[1].group == 0, LB.line_by_uid(sc, la_)[0])
    hs = header_ys()
    lb_ = hs[-1].d['line'] if hs else 0
    rC = next((r_ for r_ in rows('lightline') if r_[3] == l1), None)
    if hs and rC is not None:
        x, y = zc(hs[-1])
        yield from drag(x, y, x, wy(rC[1] - 0.25 * (rC[1] - rC[0])), steps=10)
    yield from settle()
    check('...the next lowest onto the top half of a grouped line: into the group, just before it', lb_ and
          LB.line_by_uid(sc, lb_)[1].group == gid and LB.line_by_uid(sc, lb_)[0] == LB.line_by_uid(sc, l1)[0] - 1,
          [(ln_.uid, ln_.group) for ln_ in lt.lines])
    zg = clickable(zones('lt_group_head', group=gid))
    yl = row_y('lights')
    if zg and yl is not None:
        x, y = zc(zg[0])
        yield from drag(x, y, x, yl, steps=10)
    yield from settle()
    order = [ln_.uid for ln_ in lt.lines]
    gl = [ln_.uid for ln_ in LB.group_lines(sc, gid)]
    check('drag the group\'s header onto the Lights track: the whole group to the top, its lines in their order',
          bool(zg) and len(gl) == 3 and order[:3] == gl and order[3] == la_, order, gl)
    shot('l12_moved')
    # a box over empty space: the lights it touches on the lines it spans
    rC, rA = (next((r_ for r_ in rows('lightline') if r_[3] == u_), None) for u_ in (l1, la_))
    hk = None
    if rC is not None and rA is not None:
        x0p, y0p = x_of_bar(26.95), wy((rC[0] + rC[1]) / 2)
        h_ = logicui.hit(ta.as_pointer(), x0p - region_of(ta).x, y0p - region_of(ta).y)     # (empty space there)
        hk = h_.kind if h_ is not None else None
        yield from drag(x0p, y0p, x_of_bar(51.0), wy((rA[0] + rA[1]) / 2), steps=10)
    yield 0.8
    want = {it.uid for it in lt.blocks if it.line in (l1, la_) and it.b0 < 51.0 and it.b1 > 26.95}
    check('drag over empty space: a box selects the lights it touches, on the lines it spans', hk == 'lt_gap' and
          len(want) == 2 and set(LB.selection(sc)) == want, hk, sorted(LB.selection(sc)), sorted(want))
    ev('MOUSEMOVE', 'NOTHING', win().width - 5, 5)
    unhover()
    yield 0.5
    shot('l13_box_select')
    # the + over empty space on a line follows the mouse along the bars (as on a camera line)
    rA = next((r_ for r_ in rows('lightline') if r_[3] == la_), None)
    bars_ = []
    if rA is not None:
        for b in (40.5, 44.5):
            ev('MOUSEMOVE', 'NOTHING', x_of_bar(b), wy((rA[0] + rA[1]) / 2))
            yield 0.5
            za = zones('lt_gap_add', line=la_)
            bars_.append(za[0].d['bar'] if za else None)
    check('the + over empty space on a light line follows the mouse along the bars', bars_ == [40.0, 44.0], bars_)
    ev('MOUSEMOVE', 'NOTHING', win().width - 5, 5)
    unhover()
    yield 0.3
    # S / M / L
    h0 = next((r_[1] - r_[0] for r_ in rows('lightline')), 0)
    zs_ = clickable(zones('lt_size'))
    if zs_:
        click_at(*zc(zs_[0]))
    yield from settle()
    h1 = next((r_[1] - r_[0] for r_ in rows('lightline')), 0)
    check('the S / M / L button: the light tracks larger (M -> L)', lt.lane_size == 'L' and h1 > h0, h0, h1)
    show_lights()
    yield from settle()
    shot('l14_large')
    for _k in range(2):                                   # (L -> S -> M)
        zs_ = clickable(zones('lt_size'))
        if zs_:
            click_at(*zc(zs_[0]))
        yield 0.6
    check('...round again: M', lt.lane_size == 'M', lt.lane_size)
    yield from settle()
    # the group's menu, a preset dropped under the group's header: on a new line at the top of the group
    t_m = logicui.SEEN.get('light_group', 0.0)
    zg = clickable(zones('lt_group_head', group=gid))
    if zg:
        pt = zc(zg[0])
        ev('MOUSEMOVE', 'NOTHING', *pt)
        ev('RIGHTMOUSE', 'PRESS', *pt)
        ev('RIGHTMOUSE', 'RELEASE', *pt)
    yield 1.0
    check('right-click the group\'s header: its menu', bool(zg) and logicui.SEEN.get('light_group', 0.0) > t_m)
    shot('l15_group_menu')
    esc()
    yield 0.5
    tz = next((z for z in zones('lib_ltile', 'SHOTS') if z.d['id'] == 'D2'), None)
    rg = next((r_ for r_ in rows('lightgroup') if r_[3] == gid), None)
    n_blocks = len(lt.blocks)
    if tz is not None and rg is not None:
        x, y0 = zc(tz, 'SHOTS')
        yield from drag(x, y0, x_of_bar(40.4), wy(rg[0] + 0.25 * (rg[1] - rg[0])), steps=12)
    yield 1.0
    new = max(lt.blocks, key=lambda it: it.uid) if len(lt.blocks) > n_blocks else None
    gl = [ln_.uid for ln_ in LB.group_lines(sc, gid)]
    check('Kick Flash dropped under the group\'s header: on a new line at the top of the group', new is not None and
          new.preset == 'D2' and len(gl) == 4 and new.line == gl[0], new and (new.preset, new.line), gl)
    ev('MOUSEMOVE', 'NOTHING', win().width - 5, 5)
    unhover()
    yield from settle()
    shot('l16_dropped_in_group')
    # ------------------------------------------------------------------ shadows while playing, F12 while playing
    wm = bpy.context.window_manager

    def playing():
        return any(w.screen is not None and w.screen.is_animation_playing for w in wm.windows)

    def lights_shadow():
        return [o.data.use_shadow for o in RG.objects() if o.type == 'LIGHT']
    n_win = len(wm.windows)
    with bpy.context.temp_override(**ctx()):
        bpy.ops.screen.animation_play()
    yield 1.0
    sh = lights_shadow()
    check('playing: the lights without their shadows (playback at full speed)', playing() and sh and not any(sh),
          playing(), sum(sh))
    r_ = sc.render
    pct = r_.resolution_percentage
    r_.resolution_percentage = 10
    with bpy.context.temp_override(**ctx()):
        bpy.ops.render.render('INVOKE_DEFAULT')
    yield 0.3
    stopped, sh = not playing(), lights_shadow()
    t1 = time.time()
    while bpy.app.is_job_running('RENDER') and time.time() - t1 < 120:
        yield 0.5
    check('F12 while playing: playback stops first, so the render has every shadow', stopped and sh and all(sh),
          stopped, sum(sh), len(sh))
    yield 0.5
    for w in list(wm.windows)[n_win:]:                      # (the render's own window)
        try:
            with bpy.context.temp_override(window=w):
                bpy.ops.wm.window_close()
        except Exception as e:
            log('render window', repr(e))
    r_.resolution_percentage = pct
    yield 0.5
    with bpy.context.temp_override(**ctx()):
        bpy.ops.screen.animation_play()
    yield 1.0
    with bpy.context.temp_override(**ctx()):
        bpy.ops.screen.animation_cancel(restore_frame=False)
    yield 0.5
    sh = lights_shadow()
    check('...stopped: every shadow back', not playing() and sh and all(sh), sum(sh), len(sh))
    # ------------------------------------------------------------------ the cameras: as before
    z = next((z for z in zones('lib_sec', 'SHOTS') if z.d['key'] == 'CAMERAS'), None)
    if z is not None:
        click_at(*zc(z, 'SHOTS'))
    for _k in range(3):
        yield 0.3
        nudge()
    tiles = [x_ for x_ in zones('lib_tile', 'SHOTS') if x_.d['code'] != '__empty__']
    yc = row_y('cams')
    if tiles and yc is not None:
        n_lines, n_blocks = len(st.lines), len(st.blocks)
        x, y0 = zc(tiles[0], 'SHOTS')
        yield from drag(x, y0, x_of_bar(24.4), yc, steps=12)
        yield 1.5
        from mixxer.shots import sampler
        t1 = time.time()
        while (sampler.running() or sampler.WAITING) and time.time() - t1 < 240:
            yield 0.3
        new = max(st.blocks, key=lambda it: it.uid) if len(st.blocks) > n_blocks else None
        check('Cameras: a shot dragged onto the camera tracks, a one-bar camera on a new camera line (as before)',
              new is not None and len(st.lines) == n_lines + 1 and (new.b0, new.b1) == (24.0, 25.0) and
              new.shot == tiles[0].d['code'], new and (new.b0, new.b1, new.shot))
    shot('l17_cameras_as_before')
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
