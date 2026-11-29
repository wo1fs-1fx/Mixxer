"""The Studio's camera tracks, Shots view and scrolling inside Mixxer.app, with simulated mouse, trackpad and keys:

    Mixxer --enable-event-simulate --python gui_blocks.py
    env: MX_TEST_OUT (folder), MX_TEST_FILES (a song), MX_TEST_CACHE (a copy of its analysed folder)

The view under the monitor opens on the Shots library; Auto Shots makes a closed group (one row), opened with its
triangle (a line per section); on the lines: drag a camera along the bars (the camera that started last is on),
Cmd-Z, Shift-click for another shot, ×2 and ½, drag its end, box-select over empty space, move the selection, Cmd-click,
Delete; line headers: select, Cmd-click, Cmd-G groups them, drag a line up, M mutes; + on the Cameras track (a line of
its own); drag shots from the Shots view onto a line, onto a camera (it gets the shot) and onto the Cameras track (a
new line); the Empty Camera tile; double-click for the library; right-click menus; then the Tracks view's two-finger
swipe, Option-swipe and the wheel. Results in blocks_log.txt (PASS / FAIL), screenshots next to it."""
import json
import os
import time
import traceback

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_blocks'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
CACHE = os.environ.get('MX_TEST_CACHE', '')
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'blocks_log.txt'), 'w')
S = {'pass': 0, 'fail': 0, 't0': time.time()}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXBLKGUI', *a, flush=True)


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
    """The zones whose middle is in view and is that zone for the mouse there (not scrolled out of the view, under
    the ruler, a scroll bar or another zone)."""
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


def ev(t, v, x, y, **kw):
    win().event_simulate(t, v, x=int(x), y=int(y), **kw)


def x_of_bar(b):
    """Window x of a bar position in the Tracks view."""
    from mixxer import audioview as av, transport
    a = scope('TRACKS')
    r = region_of(a)
    lay = av.LAYOUT.get(a.as_pointer())
    t = transport.time_at_bar(bpy.context.scene, b)
    return r.x + lay[1] + (t - lay[3]) / (lay[4] - lay[3]) * (lay[2] - lay[1])


def zc(z, mode='TRACKS'):
    """Window coordinates of a zone's middle."""
    r = region_of(scope(mode))
    return r.x + (z.x0 + z.x1) / 2, r.y + (z.y0 + z.y1) / 2


def wy(y, mode='TRACKS'):
    return region_of(scope(mode)).y + y


def drag(x0, y0, x1, y1, steps=8, **mods):
    """A drag (a generator: yield from it)."""
    ev('MOUSEMOVE', 'NOTHING', x0, y0)
    ev('LEFTMOUSE', 'PRESS', x0, y0, **mods)
    yield 0.1
    for k in range(1, steps + 1):
        ev('MOUSEMOVE', 'NOTHING', x0 + (x1 - x0) * k / steps, y0 + (y1 - y0) * k / steps, **mods)
    yield 0.3
    ev('LEFTMOUSE', 'RELEASE', x1, y1, **mods)


def grab(uid, frac=0.3):
    """Window coordinates of a point on a camera that is the camera itself (not its loop handle, ends or buttons),
    about frac of the way across what is shown of it."""
    from mixxer import logicui
    a = scope('TRACKS')
    r = region_of(a)
    zs = zones('cam_block', uid=uid)
    if not zs:
        return None
    z = zs[0]
    y = (z.y0 + z.y1) / 2 - 0.15 * (z.y1 - z.y0)
    xs = [z.x0 + frac * (z.x1 - z.x0) + d for d in range(0, int(z.x1 - z.x0), 3)] + \
        [z.x0 + frac * (z.x1 - z.x0) - d for d in range(0, int(z.x1 - z.x0), 3)]
    for x in xs:
        if z.x0 + 8 < x < z.x1 - 8:
            h = logicui.hit(a.as_pointer(), x, y)
            if h is not None and h.kind == 'cam_block' and h.d.get('uid') == uid:
                return r.x + x, r.y + y
    return None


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


def dbl(mode, x, y):
    """A double-click at window (x, y) over a Studio view (event_simulate can't make one: the operator is invoked
    there, as gui_v3_test does)."""
    a = scope(mode)
    ev('MOUSEMOVE', 'NOTHING', x, y)
    with bpy.context.temp_override(window=win(), screen=win().screen, area=a, region=region_of(a)):
        return bpy.ops.mixxer.scope_double('INVOKE_DEFAULT')


def wait_recording(limit=180):
    from mixxer.shots import sampler
    t0 = time.time()
    while (sampler.running() or sampler.WAITING) and time.time() - t0 < limit:
        yield 0.3


def spans(sc):
    return [(round(it.b0, 3), round(it.b1, 3), it.shot) for it in sc.mixxer_shots.blocks]


def gap_point(luid, b_lo, b_hi):
    """Window coordinates of empty space on a camera line between two bar positions (or None)."""
    from mixxer import logicui
    a = scope('TRACKS')
    r = region_of(a)
    row = next((x for x in rows('camline') if x[3] == luid), None)
    if row is None:
        return None
    y = (row[0] + row[1]) / 2
    for k in range(1, 20):
        b = b_lo + (b_hi - b_lo) * k / 20.0
        x = x_of_bar(b) - r.x
        h = logicui.hit(a.as_pointer(), x, y)
        if h is not None and h.kind == 'cam_gap':
            return r.x + x, r.y + y
    return None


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
    sc.audio_volume = 0.0
    log('imported |', sc.mixxer.status)
    from mixxer import audioview as av, logicui, sectioncams as SCM, transport
    # one camera per section, the shots of its label (your favourites and a camera every 8 bars: gui_favs.py)
    sc.mixxer_shots.auto_prefer_favs, sc.mixxer_shots.auto_every = False, '0'
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.shots_auto('EXEC_DEFAULT', True)          # (as the button does: an undo step)
    yield 1.0
    yield from wait_recording()
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.open_studio()
    yield 3.0
    st = sc.mixxer_shots
    secs = SCM.song_sections(sc)
    ta = scope('TRACKS')
    t = ta.spaces.active.node_tree
    t.mx_follow = False
    D = av.song_data(sc)
    v = av.view_state(ta.as_pointer(), t, D)
    G = SCM.grid(sc)
    # ------------------------------------------------------------------ the Studio opens on the Shots library
    sa = scope('SHOTS')
    check('the view under the monitor opens on the Shots library (moving previews)', sa is not None and
          scope('SPECTRUM') is None, [(a.type, getattr(getattr(a.spaces.active, 'node_tree', None), 'mx_mode', ''))
                                      for a in win().screen.areas])
    yield 1.5
    tiles = zones('lib_tile', 'SHOTS')
    from mixxer import shotlib
    check('... the Empty Camera first, then the shots, their previews loading as GPU textures', bool(tiles) and
          tiles[0].d['code'] == shotlib.EMPTY and len(tiles) > 3 and len(shotlib.TEX) > 0, len(tiles), len(shotlib.TEX))
    # the view: from a bar before the second section, 24 bars wide
    b1 = float(G.bars(secs[1]['start']))
    v['t0'] = transport.time_at_bar(sc, b1 - 1.0)
    v['span'] = 24 * D.bar_len
    av.clamp_view(v, D)
    ta.tag_redraw()
    yield 1.0
    shot('b01_studio')
    gk = [g for g in st.groups if g.kind == 'AUTO']
    check('Auto Shots: a closed group ("Auto Shots"), one row with its cameras, under the Cameras track',
          len(gk) == 1 and not gk[0].open and [r_[2] for r_ in rows()][:2] == ['cams', 'camgroup'] and
          len(zones('cam_block')) >= 2 and len(zones('cam_prog')) >= 2, [r_[2] for r_ in rows()][:4],
          len(zones('cam_block')))
    gid = gk[0].uid if gk else 0
    zt = zones('cam_group_toggle', group=gid)
    if zt:
        click_at(*zc(zt[0]))
    yield 1.0
    nl = len(rows('camline'))
    check('its triangle opens it: a line per section', bool(zt) and st.groups[0].open and nl == len(secs), nl)
    shot('b02_group_open')
    sp = zones('cam_speed')
    check('×2 and ½ on the cameras', any(z.d['f'] == 2.0 for z in sp) and any(z.d['f'] == 0.5 for z in sp), len(sp))
    # ------------------------------------------------------------------ drag a camera 2 bars later
    it1 = SCM.block_at(sc, b1 + 0.01)[1]
    uid1, a1, e1 = it1.uid, it1.b0, it1.b1
    nxt = SCM.block_at(sc, e1 + 0.01)[1]
    n_uid = nxt.uid if nxt is not None else -1        # (keep uids: references go stale as the list changes)
    x, y = grab(uid1, 0.25)
    before = spans(sc)
    yield from drag(x, y, x + (x_of_bar(a1 + 2.0) - x_of_bar(a1)), y)
    yield 1.0
    yield from wait_recording()
    yield 0.5
    it1 = SCM.by_uid(sc, uid1)[1]
    nb = SCM.by_uid(sc, n_uid)[1] if n_uid >= 0 else None
    check('drag a camera: it moves 2 bars along its line, on the bars', it1 is not None and
          abs(it1.b0 - (a1 + 2.0)) < 1e-4 and abs(it1.b1 - (e1 + 2.0)) < 1e-4, spans(sc)[:4])
    on_next = SCM.block_at(sc, e1 + 0.5)[1]
    check('... the next section\'s camera (it started later) is on from its own start; nothing where it was',
          (nb is None or (abs(nb.b0 - e1) < 1e-4 and on_next is not None and on_next.uid == n_uid)) and
          SCM.block_at(sc, a1 + 0.5)[1] is None, spans(sc)[:4])
    r_ = [tuple(x_) for x_ in json.loads(sc.get('mx_shot_runs', '[]'))]
    F0 = transport.frame_at(sc, transport.time_at_bar(sc, a1 + 2.0))
    check('... and keyed there', any(x_[0] == F0 for x_ in r_), F0, r_[:4])
    shot('b03_dragged')
    key('Z', x, y, oskey=True)
    yield 1.5
    sc = bpy.context.scene                           # (an undo reloads the file's data: fresh references)
    st = sc.mixxer_shots
    t = ta.spaces.active.node_tree
    check('Cmd-Z puts it back', spans(sc) == before, spans(sc)[:4], before[:4])
    # ------------------------------------------------------------------ Shift-click: another shot
    it1 = SCM.by_uid(sc, uid1)[1]
    s0, auto0 = it1.shot, it1.lap_auto
    x, y = grab(uid1, 0.4)
    click_at(x, y, shift=True)
    yield 1.0
    yield from wait_recording()
    yield 0.5
    s1 = SCM.by_uid(sc, uid1)[1].shot
    click_at(x, y, shift=True)
    yield 1.0
    yield from wait_recording()
    yield 0.5
    it1 = SCM.by_uid(sc, uid1)[1]
    s2 = it1.shot
    auto_want = auto0                  # (laps as they were; Auto for a music shot after another kind, 1 bar a lap
    for x_, y_ in ((s0, s1), (s1, s2)):  # the other way: sectioncams.swap. v21: Auto Shots places music shots only)
        if SCM.is_music(x_) != SCM.is_music(y_):
            auto_want = SCM.is_music(y_)
    check('Shift-click: another shot, and another (%s > %s > %s), the laps as they were (Auto for a music shot after '
          'another kind, 1 bar a lap the other way)' % (s0, s1, s2),
          len({s0, s1, s2}) == 3 and it1.lap_auto == auto_want and abs(it1.b0 - a1) < 1e-4, s0, s1, s2,
          it1.lap_auto, auto_want)
    check('... keyed: the shot camera has the new shot there', any(x_[3] == s2 for x_ in
                                                                  json.loads(sc.get('mx_shot_runs', '[]'))))
    # ------------------------------------------------------------------ ×2 / ½
    yield 0.5
    N0 = SCM.lap_now(sc, SCM.by_uid(sc, uid1)[1])
    zz = zones('cam_speed', uid=uid1, f=2.0)
    if zz:
        click_at(*zc(zz[0]))
    yield 1.0
    N1 = SCM.lap_now(sc, SCM.by_uid(sc, uid1)[1])
    zz = zones('cam_speed', uid=uid1, f=0.5)
    if zz:
        click_at(*zc(zz[0]))
        yield 1.0
        click_at(*zc(zones('cam_speed', uid=uid1, f=0.5)[0]))
    yield 1.0
    N2 = SCM.lap_now(sc, SCM.by_uid(sc, uid1)[1])
    check('×2: twice as fast (%s -> %s bars a lap), ½ twice: %s' % (N0, N1, N2), bool(zz) and
          N1 == max(0.5, N0 / 2.0) and N2 == N1 * 4.0, N0, N1, N2)
    shot('b04_speed')
    # ------------------------------------------------------------------ its end: shorter
    ze = [z for z in zones('cam_edge', uid=uid1) if z.d['side'] == 'R']
    if ze:
        x, y = zc(ze[0])
        yield from drag(x, y, x_of_bar(e1 - 1.0), y)
    yield 1.0
    yield from wait_recording()
    it1 = SCM.by_uid(sc, uid1)[1]
    check('drag a camera\'s end: shorter, on a bar line', bool(ze) and it1 is not None and
          abs(it1.b1 - (e1 - 1.0)) < 1e-4, it1 and it1.b1, e1)
    # ------------------------------------------------------------------ box-select over empty space, move, delete
    line1 = it1.line
    l_rows = rows('camline')
    i1 = next(i for i, r_ in enumerate(l_rows) if r_[3] == line1)
    a0 = float(G.bars(secs[0]['start']))
    p0 = gap_point(line1, max(a0, b1 - 1.0) + 0.1, b1 - 0.05)
    it2 = SCM.by_uid(sc, n_uid)[1]
    uid2 = it2.uid if it2 is not None else -1
    row2 = l_rows[i1 + 1] if i1 + 1 < len(l_rows) else None
    if p0 is not None and row2 is not None:
        xe = x_of_bar(e1 + 0.5)
        ye = wy(row2[0] + 4)
        yield from drag(p0[0], p0[1], xe, ye, steps=10)
    yield 0.8
    sel = set(SCM.selection(sc))
    want = {uid1, uid2} if uid2 >= 0 else {uid1}
    check('drag over empty space: a box selects the cameras it touches, on the lines it spans', p0 is not None and
          sel == want, sorted(sel), sorted(want))
    shot('b05_box_select')
    x, y = grab(uid1, 0.5)
    b_before = {u: (SCM.by_uid(sc, u)[1].b0, SCM.by_uid(sc, u)[1].b1) for u in sel}
    yield from drag(x, y, x + (x_of_bar(a1 + 1.0) - x_of_bar(a1)), y)
    yield 1.0
    yield from wait_recording()
    moved = all(abs(SCM.by_uid(sc, u)[1].b0 - (b_before[u][0] + 1.0)) < 1e-4 for u in b_before)
    check('dragging one of them moves the whole selection', moved and len(b_before) == len(want),
          [(u, SCM.by_uid(sc, u)[1].b0) for u in b_before])
    x2 = grab(uid2, 0.5) if uid2 >= 0 else None
    if x2:
        click_at(*x2, oskey=True)
    yield 0.6
    check('Command-click: a camera out of the selection', set(SCM.selection(sc)) == {uid1}, SCM.selection(sc))
    if x2:
        click_at(*x2, oskey=True)
    yield 0.6
    n_lines = len(st.lines)
    key('DEL', x, y)
    yield 1.0
    check('Delete: the selected cameras go, and the lines they leave empty', SCM.by_uid(sc, uid1)[1] is None and
          (uid2 < 0 or SCM.by_uid(sc, uid2)[1] is None) and len(st.lines) == n_lines - len(want),
          len(st.lines), n_lines)
    shot('b06_deleted')
    # ------------------------------------------------------------------ line headers: select, group, move, mute
    hs = clickable(zones('cam_line_head'))
    la, lb = (hs[0].d['line'], hs[1].d['line']) if len(hs) > 1 else (0, 0)
    if len(hs) > 1:
        click_at(*zc(hs[0]))
        yield 0.3
        click_at(*zc(hs[1]), oskey=True)
    yield 0.5
    check('click a line\'s header, Command-click another: both lines selected', set(SCM.line_selection(sc)) ==
          {la, lb}, SCM.line_selection(sc))
    n_groups = len(st.groups)
    key('G', *zc(hs[1]) if len(hs) > 1 else (x, y), oskey=True)
    yield 1.0
    ng = [g for g in st.groups if g.kind == '']
    check('Command-G: they are grouped (a new group, their lines together)', len(st.groups) == n_groups + 1 and
          ng and SCM.line_by_uid(sc, la)[1].group == ng[0].uid == SCM.line_by_uid(sc, lb)[1].group,
          [(g.name, g.kind) for g in st.groups])
    shot('b07_grouped')
    lh = clickable(zones('cam_line_head'))          # the lowest line header in view
    last_l = lh[-1].d['line'] if lh else 0
    i_last = SCM.line_by_uid(sc, last_l)[0]
    top_row = rows('cams')[0] if rows('cams') else None
    if lh and top_row is not None:
        x, y = zc(lh[-1])
        yield from drag(x, y, x, wy(top_row[0] - 3), steps=10)
    yield 1.0
    check('drag a line\'s header up: the line moves (to the top)', i_last > 0 and
          SCM.line_by_uid(sc, last_l)[0] == 0, i_last, SCM.line_by_uid(sc, last_l)[0])
    zm = clickable(zones('cam_line_mute', line=last_l))
    on0 = [u for a, e, u in SCM.resolve(sc)]
    mine = [it.uid for it in SCM.line_blocks(sc, last_l)]
    if zm:
        click_at(*zc(zm[0]))
    yield 1.0
    on1 = [u for a, e, u in SCM.resolve(sc)]
    check('M on a line: its cameras are left out', bool(zm) and SCM.line_by_uid(sc, last_l)[1].mute and
          not any(u in on1 for u in mine), mine, on1[:6])
    zm2 = clickable(zones('cam_line_mute', line=last_l))
    if zm2:
        click_at(*zc(zm2[0]))
    yield 1.0
    check('... and back', [u for a, e, u in SCM.resolve(sc)] == on0)
    # ------------------------------------------------------------------ + on the Cameras track: a line of its own
    bp = b1 + 4.5
    sc.frame_set(transport.frame_at(sc, transport.time_at_bar(sc, bp)))
    ta.tag_redraw()
    yield 0.8
    zh = zones('cam_add_here')
    n_lines = len(st.lines)
    if zh:
        click_at(*zc(zh[0]))
    yield 1.0
    yield from wait_recording()
    new_ = SCM.block_at(sc, bp)[1]
    check('+ on the Cameras track: a one-bar camera from the bar line at the playhead, on a new line on top (it is '
          'on there)', bool(zh) and new_ is not None and abs(new_.b0 - float(int(bp))) < 1e-4 and
          abs(new_.b1 - new_.b0 - 1.0) < 1e-4 and len(st.lines) == n_lines + 1 and
          SCM.line_by_uid(sc, new_.line)[0] == 0 and new_.lap == 1.0, spans(sc)[:4])
    shot('b08_plus')
    uidn, shotn, b1n, line_new = new_.uid, new_.shot, new_.b1, new_.line
    # ------------------------------------------------------------------ the Shots view: drag shots onto the tracks
    sa = scope('SHOTS')
    tiles = zones('lib_tile', 'SHOTS')
    tile = next((z for z in tiles if z.d['code'] not in (shotlib.EMPTY, shotn)), None)
    gp = gap_point(line_new, b1n + 1.2, b1n + 6.0)
    n_before, n_lines0 = len(st.blocks), len(st.lines)
    i_new = SCM.line_by_uid(sc, line_new)[0]
    if tile is not None and gp is not None:
        x, y = zc(tile, 'SHOTS')
        yield from drag(x, y, gp[0], gp[1] + 2, steps=12)      # (just over the line's middle: the line under it)
    yield 1.2
    yield from wait_recording()
    made = [it for it in st.blocks if it.line != line_new and it.shot == (tile.d['code'] if tile else '') and
            SCM.line_by_uid(sc, it.line)[1] is not None and len(SCM.line_blocks(sc, it.line)) == 1]
    check('drag a shot from the Shots view onto the tracks: a new line where it is dropped, a one-bar camera with '
          'that shot from the bar line there', tile is not None and gp is not None and len(st.blocks) ==
          n_before + 1 and len(st.lines) == n_lines0 + 1 and made and abs(made[0].b1 - made[0].b0 - 1.0) < 1e-4 and
          abs(SCM.line_by_uid(sc, made[0].line)[0] - i_new) <= 1, tile and tile.d['code'],
          [(it.b0, it.b1, it.shot) for it in made], i_new)
    shot('b09_lib_drop_newline')
    if made:
        SCM.remove_block(sc, made[0].uid)
        SCM.apply(sc)
    yield 1.0
    gp = gap_point(line_new, b1n + 1.2, b1n + 6.0)
    n_before = len(st.blocks)
    if tile is not None and gp is not None:
        x, y = zc(tile, 'SHOTS')
        yield from drag(x, y, gp[0], gp[1], steps=12, shift=True)
    yield 1.2
    yield from wait_recording()
    got = [it for it in SCM.line_blocks(sc, line_new) if it.uid != uidn]
    check('Shift-drag a shot onto empty space on a line: a one-bar camera there, on that line, with that shot',
          tile is not None and gp is not None and len(st.blocks) == n_before + 1 and got and
          got[0].shot == tile.d['code'] and abs(got[0].b1 - got[0].b0 - 1.0) < 1e-4, tile and tile.d['code'],
          [(it.b0, it.b1, it.shot) for it in got])
    shot('b09_lib_drop_line')
    tile2 = next((z for z in zones('lib_tile', 'SHOTS') if z.d['code'] not in (shotlib.EMPTY, shotn,
                                                                                tile.d['code'] if tile else '')), None)
    tgt = grab(uidn, 0.5)
    if tile2 is not None and tgt is not None:
        x, y = zc(tile2, 'SHOTS')
        yield from drag(x, y, tgt[0], tgt[1], steps=12, shift=True)
    yield 1.2
    yield from wait_recording()
    check('... Shift onto a camera: it gets that shot (its bars as they were)', tile2 is not None and tgt is not None and
          SCM.by_uid(sc, uidn)[1].shot == tile2.d['code'] and abs(SCM.by_uid(sc, uidn)[1].b0 -
                                                                   float(int(bp))) < 1e-4,
          SCM.by_uid(sc, uidn)[1].shot)
    # ------------------------------------------------------------------ a camera dragged onto another line
    uid_g = got[0].uid if got else -1
    b0_g = got[0].b0 if got else 0.0
    pg = grab(uid_g, 0.5) if uid_g >= 0 else None
    rc = rows('cams')
    n_lines = len(st.lines)
    if pg is not None and rc:
        yield from drag(pg[0], pg[1], pg[0], wy((rc[0][0] + rc[0][1]) / 2), steps=10)
    yield 1.0
    yield from wait_recording()
    itg = SCM.by_uid(sc, uid_g)[1]
    line_g = itg.line if itg is not None else -1
    check('drag a camera onto the Cameras track: it goes onto a new line on top, on the same bars', pg is not None and
          itg is not None and line_g != line_new and SCM.line_by_uid(sc, line_g)[0] == 0 and
          abs(itg.b0 - b0_g) < 1e-4 and len(st.lines) == n_lines + 1, line_g, line_new)
    shot('b09b_new_line')
    pg = grab(uid_g, 0.5)
    rl = next((r_ for r_ in rows('camline') if r_[3] == line_new), None)
    if pg is not None and rl is not None:
        yield from drag(pg[0], pg[1], pg[0], wy((rl[0] + rl[1]) / 2), steps=10)
    yield 1.0
    yield from wait_recording()
    itg = SCM.by_uid(sc, uid_g)[1]
    check('... and down onto another line: it goes there, the line it left (now empty) goes', itg is not None and
          itg.line == line_new and SCM.line_by_uid(sc, line_g)[1] is None and len(st.lines) == n_lines,
          itg and itg.line, len(st.lines), n_lines)
    zp = rows('cams')
    n_lines = len(st.lines)
    tile_e = next((z for z in zones('lib_tile', 'SHOTS') if z.d['code'] == shotlib.EMPTY), None)
    be = b1 + 10.0
    if tile_e is not None and zp:
        x, y = zc(tile_e, 'SHOTS')
        yield from drag(x, y, x_of_bar(be + 0.3), wy((zp[0][0] + zp[0][1]) / 2), steps=12)
    yield 1.5
    em = [it for it in st.blocks if it.empty]
    check('the Empty Camera tile dropped on the Cameras track: an Empty Camera there on a line of its own (no keys)',
          len(em) == 1 and len(st.lines) == n_lines + 1 and abs(em[0].b0 - float(int(be))) < 1e-4 and
          em[0].cam is not None and em[0].cam.animation_data is None, [(it.b0, it.cam and it.cam.name) for it in em])
    sc.frame_set(transport.frame_at(sc, transport.time_at_bar(sc, float(int(be)) + 0.5)))
    yield 0.8
    check('... the song cuts to it there', em and sc.camera == em[0].cam, sc.camera and sc.camera.name)
    shot('b10_empty_camera')
    if em:
        uid_e = em[0].uid
        with bpy.context.temp_override(**ctx()):
            bpy.ops.mixxer.cam_empty(action='SELECT', uid=uid_e)
        yield 0.5
        ite = SCM.by_uid(sc, uid_e)[1]
        check('the Inspector\'s Select It: the Empty Camera is the active object (to move it)',
              bpy.context.view_layer.objects.active == ite.cam and ite.cam.select_get(),
              bpy.context.view_layer.objects.active and bpy.context.view_layer.objects.active.name)
        sc.mixxer_studio.track = 'camera'
        SCM.select(sc, uid_e)
        yield 1.0
        shot('b10b_inspector_empty')
    tiles = zones('lib_tile', 'SHOTS')
    t3 = tiles[2] if len(tiles) > 2 else None
    n_before = len(st.blocks)
    if t3 is not None:
        r3 = dbl('SHOTS', *zc(t3, 'SHOTS'))
        log('double-click tile', r3)
    yield 1.2
    yield from wait_recording()
    check('double-click a tile: a camera with that shot at the playhead (a line of its own)', t3 is not None and
          len(st.blocks) == n_before + 1 and max(st.blocks, key=lambda it: it.uid).shot == t3.d['code'],
          t3 and t3.d['code'])
    # ------------------------------------------------------------------ double-click: the library; right-click: menus
    t_lib = logicui.SEEN.get('shot_library', 0.0)
    zb = grab(uidn, 0.3)
    if zb:
        click_at(*zb)
        yield 0.3
        log('double-click camera', dbl('TRACKS', *zb))
    yield 2.0
    shot('b11_library')
    check('double-click a camera: the shot library for it', logicui.SEEN.get('shot_library', 0.0) > t_lib)
    esc()
    yield 0.5
    for kind, menu, label in (('cam_block', 'shot_section', 'a camera'), ('cam_line_head', 'cam_line', 'a line'),
                              ('cam_group_head', 'cam_group', 'a group'), ('cams_head', 'cam_track',
                                                                         'the Cameras track')):
        t_m = logicui.SEEN.get(menu, 0.0)
        z = zones(kind)
        if z:
            if kind == 'cam_block':
                p = grab(z[0].d['uid'], 0.5) or zc(z[0])
            else:
                p = zc(z[0])
            ev('MOUSEMOVE', 'NOTHING', *p)
            ev('RIGHTMOUSE', 'PRESS', *p)
            ev('RIGHTMOUSE', 'RELEASE', *p)
        yield 1.0
        check('right-click %s: its menu' % label, bool(z) and logicui.SEEN.get(menu, 0.0) > t_m)
        if kind == 'cam_line_head':
            shot('b12_line_menu')
        esc()
        yield 0.5
    # ------------------------------------------------------------------ scrolling the Tracks view
    r = region_of(ta)
    lay = av.LAYOUT.get(ta.as_pointer())
    x, y = r.x + r.width // 2, r.y + r.height // 3
    f0 = sc.frame_current
    tv0 = v['t0']
    ev('MOUSEMOVE', 'NOTHING', x, y)
    ev('TRACKPADPAN', 'NOTHING', x - 150, y)
    yield 0.5
    exp = 150 * v['span'] / (lay[2] - lay[1])
    check('two-finger swipe: the view scrolls along the song, the playhead stays (no frame change)',
          abs((v['t0'] - tv0) - exp) < 0.02 * exp + 1e-3 and sc.frame_current == f0, round(v['t0'] - tv0, 3),
          round(exp, 3), sc.frame_current, f0)
    yield 0.5                                         # (a new gesture)
    vy0 = v.get('vy', 0.0)
    tv0 = v['t0']
    ev('MOUSEMOVE', 'NOTHING', x, y)
    ev('TRACKPADPAN', 'NOTHING', x - 40, y)          # a sideways swipe ...
    ev('TRACKPADPAN', 'NOTHING', x - 40, y + 12)      # ... that drifts down a little
    yield 0.4
    check('... a sideways swipe stays sideways (it doesn\'t drift through the tracks)', v['t0'] > tv0 and
          abs(v.get('vy', 0.0) - vy0) < 1e-6, round(v['t0'] - tv0, 3), v.get('vy', 0.0), vy0)
    yield 0.5
    f1 = sc.frame_current
    tv1 = v['t0']
    ev('MOUSEMOVE', 'NOTHING', x, y)
    ev('TRACKPADPAN', 'NOTHING', x - 120, y, alt=True)
    yield 0.6
    moved = (sc.frame_current - f1) / D.fps
    exp = 120 * v['span'] / (lay[2] - lay[1])
    check('Option-swipe scrubs: the playhead moves with the fingers, the view with it', abs(moved - exp) <
          1.5 / D.fps + 1e-3 and abs((v['t0'] - tv1) - moved) < 1e-3, round(moved, 3), round(exp, 3))
    sv = shotlib.VIEWS.get(sa.as_pointer(), {})
    vy_s = sv.get('vy', 0.0)
    rs = region_of(sa)
    ev('MOUSEMOVE', 'NOTHING', rs.x + rs.width // 2, rs.y + rs.height // 2)
    ev('WHEELDOWNMOUSE', 'PRESS', rs.x + rs.width // 2, rs.y + rs.height // 2)
    yield 0.6
    check('the wheel scrolls the Shots view', shotlib.VIEWS.get(sa.as_pointer(), {}).get('vy', 0.0) > vy_s,
          vy_s, shotlib.VIEWS.get(sa.as_pointer(), {}).get('vy'))
    shot('b13_scrolled')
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
