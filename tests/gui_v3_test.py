"""GUI test for Mixxer v3's Studio, run inside Mixxer.app with simulated input:

    Mixxer --enable-event-simulate --python gui_v3_test.py
    env: MX_TEST_OUT (folder), MX_TEST_FILES (os.pathsep-separated audio files), MX_TEST_CACHE (optional song
    cache folder, instead of ~/Music/Mixxer)

Imports a song, opens the Studio and drives it like a user: hover (Quick Help), mute / solo in the track headers and
the mixer, fader / send / React drags, double-click resets, mouse wheel, ruler drags (the playhead), seeking, a
section edge drag, transport buttons, click, automation write, the Visual FX popup, key commands, the monitor
buttons, a tempo drag on the LCD, then back to the 3D view. Every check is logged as PASS / FAIL in gui_log.txt;
window screenshots go next to it."""
import json
import os
import time
import traceback

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_v3'))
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


def drag(x, y, dx, dy, steps=6):
    move(x, y)
    ev('LEFTMOUSE', 'PRESS', x, y)
    for k in range(1, steps + 1):
        move(int(x + dx * k / steps), int(y + dy * k / steps))
    ev('LEFTMOUSE', 'RELEASE', int(x + dx), int(y + dy))


def key(k, x, y, **kw):
    move(x, y)
    ev(k, 'PRESS', x, y, **kw)
    ev(k, 'RELEASE', x, y, **kw)


def dbl(mode):
    """A double-click at the mouse (event_simulate can't make one: Blender's own double-click detection runs only on
    real input, so the double-click operator is invoked with the scope as its context)."""
    a = scope(mode)
    with bpy.context.temp_override(window=win(), screen=win().screen, area=a, region=region_of(a)):
        return bpy.ops.mixxer.scope_double('INVOKE_DEFAULT')


def strips():
    from mixxer import audioview
    return audioview._strips(bpy.context.scene)


def gain(ch):
    ac = bpy.data.objects.get('AUDIO_CTRL')
    return float(ac.get(ch + '_gain', 1.0)) if ac else None


def drop_frame():
    from mixxer import bake
    info = bake.song(bpy.context.scene) or {}
    fps = info.get('fps', 24)
    for s in info.get('sections', []):
        if s.get('label') == 'Drop':
            return bpy.context.scene.frame_start + int((s['start'] + 4.0) * fps)
    return bpy.context.scene.frame_start + int(60 * fps)


def first_lane_with(kind_ch):
    from mixxer import logicui
    sc = bpy.context.scene
    for ln in ('drums', 'bass', 'vocals', 'other', 'mix'):
        if kind_ch in logicui.channels_of(sc, ln):
            return ln
    return None


# ------------------------------------------------------------------------------------ the steps
# each step: (name, function, seconds to wait before the next step); a function may return a number to wait longer
def s_start():
    w = win()
    log('workspace', w.workspace.name, 'workspaces', [x.name for x in bpy.data.workspaces])
    log('window', w.width, w.height, 'ui scale', bpy.context.preferences.system.ui_scale)
    shot('01_startup')


def s_import():
    if not FILES:
        log('no test files')
        return
    cache = os.environ.get('MX_TEST_CACHE', '')
    if cache:                      # keep the test song's cache (and its fx renders) out of ~/Music/Mixxer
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
    sc.frame_set(drop_frame())
    from mixxer import bake
    S['data']['sections'] = [dict(x) for x in (bake.song(sc) or {}).get('sections', [])]
    with bpy.context.temp_override(**ctx()):
        r = bpy.ops.mixxer.open_studio()
    log('open_studio', r)


def s_studio_check():
    w = win()
    log('studio', w.workspace.name, [(a.type, a.ui_type, a.x, a.y, a.width, a.height) for a in w.screen.areas])
    modes = [a.spaces.active.node_tree.mx_mode for a in w.screen.areas if a.type == 'NODE_EDITOR'
             and getattr(a.spaces.active, 'node_tree', None) is not None]
    check('studio layout', w.workspace.name.startswith('Studio') and {'CONTROL', 'TRACKS', 'MIXER'} <= set(modes),
          modes)
    props = [a for a in w.screen.areas if a.type == 'PROPERTIES']
    ctl = scope('CONTROL')
    check('inspector left of tracks', bool(props) and scope('TRACKS') is not None and
          props[0].x < scope('TRACKS').x, [(a.x, a.width) for a in props])
    check('control bar on top', ctl is not None and all(ctl.y >= a.y for a in w.screen.areas), ctl and ctl.y)
    for m in ('CONTROL', 'TRACKS', 'MIXER'):
        a, zs = zones(m)
        log('zones', m, len(zs), sorted({z.kind for z in zs}))
    shot('02_studio')


def s_hover():
    a, z = find('TRACKS', 'mute', lane='drums')
    if z is None:
        a, z = find('TRACKS', 'mute')
    S['data']['hover'] = (a.as_pointer(), z.key())
    move(*center(a, z))


def s_hover_check():
    from mixxer import logicui
    ap, k = S['data']['hover']
    check('hover highlights the control', logicui.HOVER.get(ap) == k, logicui.HOVER.get(ap), k)
    shot('03_hover_quick_help')


def s_ctl_hover():
    a, z = find('CONTROL', 'tx_click')
    move(*center(a, z))


def s_ctl_hover_check():
    from mixxer import logicui
    a = scope('CONTROL')
    log('hover state', {('CONTROL' if k == a.as_pointer() else k): v for k, v in logicui.HOVER.items()},
        logicui.HOVER_MODE.get(a.as_pointer()))
    check('control bar hover', (logicui.HOVER.get(a.as_pointer()) or ('',))[0] == 'tx_click',
          logicui.HOVER.get(a.as_pointer()))
    shot('03b_control_bar_help')


def s_send_menu():
    a, z = find('MIXER', 'send', ch='kick')
    if z is None:
        return
    x, y = center(a, z)
    move(x, y)
    ev('RIGHTMOUSE', 'PRESS', x, y)
    ev('RIGHTMOUSE', 'RELEASE', x, y)


def s_send_menu_check():
    from mixxer import logicui
    last = logicui.MENU.get('last')
    log('menu zone', last and (last[1].kind, last[1].d))
    shot('05b_send_menu')
    ev('ESC', 'PRESS', 10, 10)
    ev('ESC', 'RELEASE', 10, 10)


def s_track_menu():
    a, z = find('MIXER', 'track', lane='drums')
    if z is None:
        return
    x, y = center(a, z)
    move(x, y)
    ev('RIGHTMOUSE', 'PRESS', x, y)
    ev('RIGHTMOUSE', 'RELEASE', x, y)


def s_track_menu_check():
    shot('05c_track_menu')
    ev('ESC', 'PRESS', 10, 10)
    ev('ESC', 'RELEASE', 10, 10)


def s_mute():
    a, z = find('TRACKS', 'mute', lane='drums')
    if z is None:
        a, z = find('TRACKS', 'mute')
    ln = z.d['lane']
    from mixxer import studio
    st = strips()[ln]
    S['data']['mute'] = (ln, studio.user_mute(st))
    click(*center(a, z))


def s_mute_check():
    from mixxer import studio
    ln, before = S['data']['mute']
    after = studio.user_mute(strips()[ln])
    check('track header M toggles mute', after != before, ln, before, '->', after)


def s_solo():
    a, z = find('MIXER', 'solo', lane='bass')
    if z is None:
        a, z = find('MIXER', 'solo')
    S['data']['solo'] = z.d['lane']
    click(*center(a, z))


def s_solo_check():
    ln = S['data']['solo']
    sts = strips()
    soloed = [k for k, s in sts.items() if s.get('mx_solo')]
    heard = [k for k, s in sts.items() if not s.mute]
    check('mixer S solos the stem', soloed == [ln] and heard == [ln], 'soloed', soloed, 'heard', heard)
    shot('04_solo')
    a, z = find('CONTROL', 'tx_solo')
    click(*center(a, z))


def s_solo_clear_check():
    sts = strips()
    check('control bar Solo clears every solo', not any(s.get('mx_solo') for s in sts.values()),
          [(k, s.mute) for k, s in sts.items()])


def s_fader():
    a, z = find('MIXER', 'fader', lane='vocals')
    if z is None:
        a, z = find('MIXER', 'fader', lane='mix')
    ln = z.d['lane']
    st = strips()[ln]
    S['data']['fader'] = (ln, float(st.volume))
    from mixxer import logicui
    cy = z.d['y0'] + logicui.db_to_pos(logicui.lin_to_db(float(st.volume))) * (z.d['y1'] - z.d['y0'])
    x, y = wxy(a, (z.x0 + z.x1) / 2, cy)
    drag(x, y, 0, -60)


def s_fader_check():
    ln, before = S['data']['fader']
    after = float(strips()[ln].volume)
    check('fader drag lowers the volume', after < before - 0.05, ln, round(before, 3), '->', round(after, 3))


def s_fader_double():
    ln, _ = S['data']['fader']
    a, z = find('MIXER', 'fader', lane=ln)
    move(*center(a, z))


def s_fader_double2():
    log('double-click', dbl('MIXER'))


def s_fader_double_check():
    ln, _ = S['data']['fader']
    v = float(strips()[ln].volume)
    check('double-click resets the fader to 0 dB', abs(v - 1.0) < 1e-4, ln, v)


def s_send():
    ln = first_lane_with('kick') or 'mix'
    a, z = find('MIXER', 'send', ch='kick')
    if z is None:
        log('no kick send drawn (blocks hidden?)')
        return
    S['data']['send'] = ('kick', gain('kick'))
    x, y = center(a, z)
    drag(x, y, 0, 50)


def s_send_check():
    if 'send' not in S['data']:
        check('send knob drag', False, 'no kick send')
        return
    ch, before = S['data']['send']
    after = gain(ch)
    check('send knob drag raises the gain', after > before + 0.2, ch, round(before, 3), '->', round(after, 3))
    shot('05_send_drag')


def s_send_double():
    a, z = find('MIXER', 'send', ch='kick')
    if z is None:
        return
    move(*center(a, z))


def s_send_double2():
    log('double-click', dbl('MIXER'))


def s_send_double_check():
    check('double-click resets the send to 1.0', abs(gain('kick') - 1.0) < 1e-4, gain('kick'))


def s_wheel():
    a, z = find('MIXER', 'send', ch='kick')
    if z is None:
        return
    x, y = center(a, z)
    S['data']['wheel'] = gain('kick')
    move(x, y)
    ev('WHEELUPMOUSE', 'PRESS', x, y)
    ev('WHEELUPMOUSE', 'PRESS', x, y)


def s_wheel_check():
    before = S['data'].get('wheel', 1.0)
    check('mouse wheel nudges the send', abs(gain('kick') - (before + 0.10)) < 0.011, before, '->', gain('kick'))


def s_react():
    ln = 'bass' if 'bass' in strips() else 'mix'
    a, z = find('MIXER', 'react', lane=ln)
    if z is None:
        log('no react knob drawn')
        return
    from mixxer import logicui
    chans = logicui.channels_of(bpy.context.scene, ln)
    S['data']['react'] = (ln, {c: gain(c) for c in chans})
    x, y = center(a, z)
    drag(x, y, 0, 40)


def s_react_check():
    if 'react' not in S['data']:
        check('react drag', False, 'no react knob')
        return
    ln, before = S['data']['react']
    after = {c: gain(c) for c in before}
    ok = all(after[c] > before[c] + 0.1 for c in before) and len(before) > 0
    check('React scales every send of the track', ok, ln, before, '->', after)
    a, z = find('MIXER', 'react', lane=ln)
    move(*center(a, z))


def s_react_double():
    log('double-click', dbl('MIXER'))


def s_react_reset_check():
    ln, before = S['data'].get('react', ('', {}))
    check('double-click resets React', all(abs(gain(c) - 1.0) < 1e-3 for c in before), {c: gain(c) for c in before})


def s_cycle():
    """The ruler's upper half, where the cycle range used to be, moves the playhead like the rest of it: a drag
    there scrubs to where it lets go, and no cycle (loop) range is set."""
    sc = bpy.context.scene
    sc.use_preview_range = False
    a, z = find('TRACKS', 'ruler')
    x0 = z.x0 + (z.x1 - z.x0) * 0.30
    y = z.y0 + (z.y1 - z.y0) * 0.85
    x, yy = wxy(a, x0, y)
    dx = int((z.x1 - z.x0) * 0.25)
    S['data']['ruler_end'] = (a.as_pointer(), x0 + dx)
    drag(x, yy, dx, 0, steps=8)


def _bar_off(frame):
    """How far (in frames) a frame is from the nearest bar line."""
    from mixxer import transport
    sc = bpy.context.scene
    fps = transport.fps(sc)
    t = (frame - transport.start_frame(sc)) / fps
    q = transport.bpb(sc)
    bv = transport.beat_position(sc, t)
    tb = transport.time_at_beat(sc, round(bv / q) * q)
    return abs(t - tb) * fps


def s_cycle_check():
    sc = bpy.context.scene
    from mixxer import logicui, transport
    ak, xr = S['data']['ruler_end']
    t = logicui._time_x(ak, xr)
    want = transport.frame_at(sc, t) if t is not None else None
    check('the ruler\'s upper half moves the playhead (no cycle range)', not sc.use_preview_range and
          want is not None and abs(sc.frame_current - want) <= 2, sc.frame_current, want, sc.use_preview_range)
    shot('06_ruler_seek')


def s_seek():
    sc = bpy.context.scene
    S['data']['seek'] = sc.frame_current
    a, z = find('TRACKS', 'ruler')
    x, y = wxy(a, z.x0 + (z.x1 - z.x0) * 0.8, z.y0 + (z.y1 - z.y0) * 0.2)
    click(x, y)


def s_seek_check():
    sc = bpy.context.scene
    check('click in the ruler moves the playhead', sc.frame_current != S['data']['seek'], S['data']['seek'], '->',
          sc.frame_current)


def s_section_prep():
    """Put a section start in view: the playhead a second after section 2 starts."""
    from mixxer import bake, transport
    sc = bpy.context.scene
    secs = (bake.song(sc) or {}).get('sections', [])
    if len(secs) > 1:
        sc.frame_set(transport.frame_at(sc, secs[1]['start'] + 1.0))


def s_section():
    from mixxer import bake
    sc = bpy.context.scene
    secs = (bake.song(sc) or {}).get('sections', [])
    a, zs = zones('TRACKS')
    edges = [z for z in zs if z.kind == 'section_edge']
    if not edges:
        log('no section edge in view')
        return
    z = edges[0]
    i = z.d['index']
    S['data']['edge'] = (i, secs[i]['start'])
    from mixxer import audioview
    D = audioview.song_data(sc)
    lay = audioview.LAYOUT[a.as_pointer()]
    px_per_s = (lay[2] - lay[1]) / (lay[4] - lay[3])
    x, y = center(a, z)
    drag(x, y, int(px_per_s * D.bar_len * 1.05), 0, steps=8)


def s_section_check():
    from mixxer import bake
    if 'edge' not in S['data']:
        check('section edge drag', False, 'no edge')
        return
    i, before = S['data']['edge']
    secs = (bake.song(bpy.context.scene) or {}).get('sections', [])
    after = secs[i]['start'] if i < len(secs) else None
    check('dragging a section edge moves the section (a bar)', after is not None and after > before + 0.5, before,
          '->', after)


def s_transport():
    a, z = find('CONTROL', 'tx_play')
    click(*center(a, z))


def s_transport_check():
    playing = bpy.context.screen.is_animation_playing
    check('control bar Play starts playback', playing)
    shot('07_playing')
    a, z = find('CONTROL', 'tx_stop')
    click(*center(a, z))


def s_transport_stop_check():
    check('control bar Stop stops', not bpy.context.screen.is_animation_playing)


def s_click():
    a, z = find('CONTROL', 'tx_click')
    S['data']['click'] = bpy.context.scene.mixxer_tx.click
    click(*center(a, z))


def s_click_check():
    from mixxer import transport
    sc = bpy.context.scene
    on = sc.mixxer_tx.click
    check('control bar click button toggles the metronome', on != S['data']['click'],
          [s.name for s in transport.click_strips(sc)])
    if on:
        a, z = find('CONTROL', 'tx_click')
        click(*center(a, z))


def s_auto():
    sc = bpy.context.scene
    a, z = find('CONTROL', 'tx_auto')
    click(*center(a, z))


def s_auto_drag():
    sc = bpy.context.scene
    check('A turns automation write on', sc.mixxer_tx.auto_write)
    a, z = find('MIXER', 'send', ch='snare')
    if z is None:
        a, z = find('MIXER', 'send')
    S['data']['auto_ch'] = z.d['ch']
    x, y = center(a, z)
    drag(x, y, 0, -30)


def s_auto_check():
    from mixxer import logicui
    sc = bpy.context.scene
    ch = S['data']['auto_ch']
    autos = logicui.automation_map(sc)
    check('moving a send with Write on records a keyframe', logicui.gain_path(ch) in autos, sorted(autos))
    shot('08_automation')
    a, z = find('CONTROL', 'tx_auto')
    click(*center(a, z))
    with bpy.context.temp_override(**ctx('NODE_EDITOR')):
        bpy.ops.mixxer.scope_auto(action='CLEAR', path=logicui.gain_path(ch))
    logicui.set_gain(ch, 1.0)


def s_auto_clear_check():
    from mixxer import logicui
    ch = S['data']['auto_ch']
    check('automation cleared', logicui.gain_path(ch) not in logicui.automation_map(bpy.context.scene) and
          not bpy.context.scene.mixxer_tx.auto_write)


def s_select():
    a, z = find('TRACKS', 'track', lane='vocals')
    if z is None:
        a, z = find('TRACKS', 'track')
    S['data']['sel'] = z.d['lane']
    x, y = wxy(a, z.x0 + 8, z.y1 - 4)        # the header's top-left corner: no button there
    click(x, y)


def s_select_check():
    sc = bpy.context.scene
    check('clicking a track header selects it', sc.mixxer_studio.track == S['data']['sel'], sc.mixxer_studio.track)
    shot('09_inspector')
    a = scope('TRACKS')
    r = region_of(a)
    key('DOWN_ARROW', r.x + r.width // 2, r.y + r.height // 2)


def s_key_check():
    from mixxer import audioview
    sc = bpy.context.scene
    lanes = audioview.song_data(sc).lanes
    i = lanes.index(S['data']['sel'])
    exp = lanes[min(i + 1, len(lanes) - 1)]
    check('Down arrow selects the next track', sc.mixxer_studio.track == exp, sc.mixxer_studio.track, exp)
    S['data']['f_bar'] = sc.frame_current
    a = scope('TRACKS')
    r = region_of(a)
    key('PERIOD', r.x + r.width // 2, r.y + r.height // 2)


def s_key_bar_check():
    sc = bpy.context.scene
    check('period moves forward a bar', sc.frame_current > S['data']['f_bar'], S['data']['f_bar'], '->',
          sc.frame_current)


def s_monitor():
    a, z = find('MIXER', 'monitor', what='STEMS')
    click(*center(a, z))


def s_monitor_check():
    sc = bpy.context.scene
    ok = sc.mixxer.stems_audible
    check('Stereo Out Stems monitor', ok, [(k, s.mute) for k, s in strips().items()])
    a, z = find('MIXER', 'monitor', what='MIX')
    click(*center(a, z))


def seen(name):
    from mixxer import logicui
    return logicui.SEEN.get(name, 0.0) > S['data'].get('click_t', time.time())


def click_zone(a, z, **kw):
    """Click the middle of zone z (logs which zone is really under that point)."""
    from mixxer import logicui
    x, y = center(a, z)
    r = region_of(a)
    h = logicui.hit(a.as_pointer(), x - r.x, y - r.y)
    if h is None or h.kind != z.kind:
        log('note: under the click is', h and (h.kind, h.d), 'not', z.kind)
    S['data']['click_t'] = time.time()
    S['data']['click_xy'] = (x, y)
    click(x, y, **kw)


def menu_key():
    """DOWN at the mouse: an open menu takes it (its highlight moves, so it redraws); with no menu the Studio
    would select the next track."""
    S['data']['track_before'] = bpy.context.scene.mixxer_studio.track
    S['data']['key_t'] = time.time()
    x, y = S['data'].get('click_xy', (10, 10))
    ev('DOWN_ARROW', 'PRESS', x, y)
    ev('DOWN_ARROW', 'RELEASE', x, y)


def menu_open(name):
    from mixxer import logicui
    tr = bpy.context.scene.mixxer_studio.track
    return tr == S['data'].get('track_before') and logicui.SEEN.get(name, 0.0) > S['data'].get('key_t', 1e18)


def s_fx():
    a, z = find('MIXER', 'fx')
    if z is None:
        log('no Visual FX slot drawn')
        return
    S['data']['fx'] = z.d['layer']
    click_zone(a, z)


def s_fx_nudge():
    x, y = S['data'].get('click_xy', (10, 10))
    move(x + 3, y - 3)


def s_fx_check():
    sc = bpy.context.scene
    if 'fx' in S['data']:
        check('Visual FX slot opens its visualizer window', sc.mixxer.active_layer == S['data']['fx'] and
              seen('viz_open'), dict((k, round(v - S['data']['click_t'], 2)) for k, v in
                                     __import__('mixxer').logicui.SEEN.items()))
    shot('10_fx_window')
    w = win()
    ev('ESC', 'PRESS', 10, 10)
    ev('ESC', 'RELEASE', 10, 10)


# ------------------------------------------------------------------------------------ Audio FX, Visual FX, SFX
def _fx_idle():
    from mixxer import fx
    sc = bpy.context.scene
    return not fx.busy() and fx.last(sc).get('sig') == fx.signature(fx.desired(sc))


def s_afx_menu():
    a, z = find('MIXER', 'afx_empty', lane='drums')
    if z is None:
        a, z = find('MIXER', 'afx_empty')
    S['data']['afx_lane'] = z.d['lane'] if z else None
    if z is not None:
        click_zone(a, z)


def s_afx_menu_check():
    check('a click on an empty Audio FX slot opens the plug-in menu (it takes the arrow keys)',
          menu_open('MIXXER_MT_afx_add'))
    shot('14_audio_fx_menu')
    ev('ESC', 'PRESS', 10, 10)
    ev('ESC', 'RELEASE', 10, 10)


def s_afx_add():
    ln = S['data'].get('afx_lane') or 'drums'
    a = scope('MIXER')
    with bpy.context.temp_override(window=win(), screen=win().screen, area=a, region=region_of(a)):
        r = bpy.ops.mixxer.afx_add(ptype='autofilter', lane=ln, index=0)
    log('afx_add', r)


def s_afx_check():
    from mixxer import fx, logicfx, studio
    sc = bpy.context.scene
    ln = S['data'].get('afx_lane') or 'drums'
    ch = fx.chain(ln, 'audio')
    check('Audio FX slot: AutoFilter inserted', bool(ch) and ch[0]['type'] == 'autofilter', ch)
    check('its plug-in window opens over the mixer', logicfx.PW.get('fid') == (ch[0]['id'] if ch else None),
          dict(logicfx.PW))
    check('a stem plug-in switches the monitor to Stems', studio.monitor(sc) == 'STEMS', studio.monitor(sc))
    S['data']['afx'] = ch[0]['id'] if ch else None
    shot('15_autofilter_window')


def s_afx_knob():
    a, z = find('MIXER', 'pw_knob', key='cutoff')
    if z is None:
        log('no cutoff knob')
        return
    from mixxer import fx
    S['data']['cutoff'] = fx.get(S['data']['afx'], 'cutoff')
    x, y = center(a, z, fy=0.7)
    ui = bpy.context.preferences.system.ui_scale
    drag(x, y, 0, -int(60 * ui), steps=6)


def s_afx_knob_check():
    from mixxer import fx
    v = fx.get(S['data']['afx'], 'cutoff')
    check('plug-in knob drag lowers the cutoff', v < S['data'].get('cutoff', 0) * 0.8, S['data'].get('cutoff'), '->', v)


def s_afx_wait():
    if not _fx_idle() and time.time() - S['ts'] < 120:
        return 0.5
    from mixxer import fx
    sc = bpy.context.scene
    ln = S['data'].get('afx_lane') or 'drums'
    st = strips().get(ln)
    p = bpy.path.abspath(st.sound.filepath) if st is not None and st.sound else ''
    check('the track plays its processed sound', (os.sep + 'fx' + os.sep) in p, p, fx.STATUS)
    o = bpy.data.objects.get('MX_DATA_Chan')
    check('visuals follow the filter (original kept aside)', o is not None and
          o.data.attributes.get('o_ch_hats') is not None, sorted(fx.overridden(sc))[:8])
    shot('16_autofilter_rendered')
    return None


def s_afx_bypass():
    a, z = find('MIXER', 'pw_power')
    if z is not None:
        click(*center(a, z))


def s_afx_bypass_check():
    from mixxer import fx
    kind, lane, i, it = fx.find(S['data']['afx'])
    check('the power button bypasses the plug-in', it is not None and not it.get('on', True))
    a, z = find('MIXER', 'pw_close')
    if z is not None:
        click(*center(a, z))


def s_afx_close_check():
    from mixxer import logicfx
    check('the window closes', not logicfx.PW, dict(logicfx.PW))


def s_eq():
    a, z = find('MIXER', 'eq', lane='bass')
    if z is None:
        a, z = find('MIXER', 'eq')
    S['data']['eq_lane'] = z.d['lane'] if z else None
    if z is not None:
        click(*center(a, z))


def s_eq_check():
    from mixxer import fx, logicfx
    ln = S['data'].get('eq_lane')
    it = next((i for i in fx.chain(ln, 'audio') if i['type'] == 'channel_eq'), None) if ln else None
    check('clicking the EQ display inserts and opens a Channel EQ', it is not None and logicfx.PW.get('fid') ==
          it['id'], ln, dict(logicfx.PW))
    S['data']['eq'] = it['id'] if it else None
    shot('17_channel_eq')
    a, z = find('MIXER', 'pw_eqband', band='p2')
    if z is not None:
        x, y = center(a, z)
        ui = bpy.context.preferences.system.ui_scale
        drag(x, y, int(10 * ui), int(40 * ui), steps=5)


def s_eq_band_check():
    from mixxer import fx
    g = fx.get(S['data'].get('eq'), 'p2_gain') if S['data'].get('eq') else 0.0
    check('dragging an EQ band up boosts it', g > 2.0, g)
    shot('18_channel_eq_band')
    a, z = find('MIXER', 'pw_close')
    if z is not None:
        click(*center(a, z))


def s_vfx_menu():
    a, z = find('MIXER', 'fx_add', lane='drums')
    if z is None:
        a, z = find('MIXER', 'fx_add')
    if z is not None:
        click_zone(a, z)


def s_vfx_menu_check():
    check('a click on an empty Visual FX slot opens the effects menu (it takes the arrow keys)',
          menu_open('MIXXER_MT_vfx_add'))
    shot('19_visual_fx_menu')
    ev('ESC', 'PRESS', 10, 10)
    ev('ESC', 'RELEASE', 10, 10)


def s_vfx_add():
    a = scope('MIXER')
    with bpy.context.temp_override(window=win(), screen=win().screen, area=a, region=region_of(a)):
        r1 = bpy.ops.mixxer.vfx_add(vtype='rgb_split', lane='drums')
        r2 = bpy.ops.mixxer.vfx_add(vtype='zoom_punch', lane='drums')
        r3 = bpy.ops.mixxer.vfx_add(vtype='strobe', lane='song')
    log('vfx_add', r1, r2, r3)
    bpy.context.scene.frame_set(drop_frame())


def s_vfx_check():
    from mixxer import fx, logicfx, vfx
    sc = bpy.context.scene
    nt = vfx.comp_tree(sc)
    names = [n.name for n in nt.nodes if n.name.startswith('MXV ')] if nt else []
    check('Visual FX become compositor nodes', len(names) == 3, names)
    v3d = [a.spaces.active.shading.use_compositor for w in bpy.context.window_manager.windows for a in w.screen.areas
           if a.type == 'VIEW_3D']
    check('the 3D views show the compositor', v3d and all(u == 'ALWAYS' for u in v3d), v3d)
    check('a Visual FX window opens', logicfx.PW.get('kind') == 'visual', dict(logicfx.PW))
    shot('20_visual_fx_window')


def s_sfx_fit():
    """Z over the tracks: every track in view, the SFX track too (the global tracks above them - tempo, chords,
    camera, feel, arrangement - leave a short window less room)."""
    a = scope('TRACKS')
    if a is None:
        return
    r = region_of(a)
    x, y = r.x + r.width // 2, r.y + r.height // 3
    move(x, y)
    key('Z', x, y)


def s_sfx_menu():
    a, z = find('TRACKS', 'sfx_add')
    if z is not None:
        click_zone(a, z)


def s_sfx_menu_check():
    check('+ Add SFX opens the SFX menu (it takes the arrow keys)', menu_open('MIXXER_MT_sfx_add'))
    shot('21_sfx_menu')
    ev('ESC', 'PRESS', 10, 10)
    ev('ESC', 'RELEASE', 10, 10)
    a = scope('TRACKS')
    with bpy.context.temp_override(window=win(), screen=win().screen, area=a, region=region_of(a)):
        r1 = bpy.ops.mixxer.sfx_add(stype='riser', where='DROPS')
        r2 = bpy.ops.mixxer.sfx_add(stype='impact', where='DROPS')
    log('sfx_add', r1, r2)


def s_sfx_wait():
    S['data'].setdefault('sfx_t0', time.time())
    if not _fx_idle() and time.time() - S['data']['sfx_t0'] < 180:
        return 0.5
    sts = strips()
    check('the SFX track plays', 'sfx' in sts, sorted(sts))
    ac = bpy.data.objects.get('AUDIO_CTRL')
    check('the visuals get sfx channels', ac is not None and 'sfx_hit' in ac.keys())
    sc = bpy.context.scene
    from mixxer import bake
    info = bake.song(sc) or {}
    drop = next((s['start'] for s in info.get('sections', []) if s.get('label') == 'Drop'), None)
    bpm = float(info.get('beats', {}).get('bpm', 120) or 120)
    if drop is not None:      # the riser before the drop and the impact on it in view
        sc.frame_set(sc.frame_start + int((drop - 8 * 60.0 / bpm) * info.get('fps', 24)))
    return None


def s_sfx_regions_check():
    # the SFX are on the drops: checked once the view has moved there and drawn (zones register as they draw)
    with bpy.context.temp_override(**ctx()):
        bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=1)
    a, z = find('TRACKS', 'sfx_ev')
    check('SFX regions in the Tracks view', z is not None)


def s_sfx_shot():
    shot('22_sfx_track')


PERF = {'n': 0}


@bpy.app.handlers.persistent
def _perf_count(*a):
    PERF['n'] += 1


def s_perf():
    """Viewport speed with the compositor (grade + Visual FX) on: play 3 s in the Studio (cycle off; frames are
    counted as they are drawn)."""
    sc = bpy.context.scene
    S['data']['cycle'] = sc.use_preview_range
    sc.use_preview_range = False
    sc.frame_set(drop_frame())
    PERF['n'] = 0
    if _perf_count not in bpy.app.handlers.frame_change_post:
        bpy.app.handlers.frame_change_post.append(_perf_count)
    S['data']['perf'] = time.time()
    with bpy.context.temp_override(**ctx('NODE_EDITOR')):
        bpy.ops.screen.animation_play()


def s_perf_check():
    sc = bpy.context.scene
    t0 = S['data']['perf']
    with bpy.context.temp_override(**ctx('NODE_EDITOR')):
        bpy.ops.screen.animation_cancel(restore_frame=False)
    fps = PERF['n'] / max(time.time() - t0, 1e-3)
    if _perf_count in bpy.app.handlers.frame_change_post:
        bpy.app.handlers.frame_change_post.remove(_perf_count)
    sc.use_preview_range = S['data'].get('cycle', False)
    log('PERF studio playback fps %.1f (scene %d)' % (fps, sc.render.fps))
    check('Studio plays in real time with the effects', fps > 0.8 * sc.render.fps, round(fps, 1))
    shot('23_studio_effects_playing')


def s_menu():
    a, z = find('TRACKS', 'section')
    if z is None:
        return
    x, y = center(a, z)
    move(x, y)
    ev('RIGHTMOUSE', 'PRESS', x, y)
    ev('RIGHTMOUSE', 'RELEASE', x, y)


def s_menu_check():
    shot('11_section_menu')
    ev('ESC', 'PRESS', 10, 10)
    ev('ESC', 'RELEASE', 10, 10)


def s_tempo():
    from mixxer import bake
    sc = bpy.context.scene
    b = (bake.song(sc) or {}).get('beats', {})
    S['data']['bpm'] = float(b.get('bpm', 0))
    a, z = find('CONTROL', 'lcd_tempo')
    x, y = center(a, z)
    ui = bpy.context.preferences.system.ui_scale
    drag(x, y, 0, int(10 * ui), steps=5)       # +1.0 BPM


def s_tempo_wait():
    st = bpy.context.scene.mixxer
    if st.busy and time.time() - S['ts'] < 300:
        return 1.0
    return None


def s_tempo_check():
    from mixxer import bake
    sc = bpy.context.scene
    b = (bake.song(sc) or {}).get('beats', {})
    check('dragging the LCD tempo sets an exact tempo', abs(float(b.get('bpm', 0)) - (S['data']['bpm'] + 1.0)) < 0.051
          and b.get('forced_bpm'), S['data']['bpm'], '->', b.get('bpm'), b.get('mode'))
    shot('12_tempo_set')
    with bpy.context.temp_override(**ctx('NODE_EDITOR')):
        bpy.ops.mixxer.reanalyze('EXEC_DEFAULT', action='RESET')


def s_restore():
    from mixxer import bake
    sc = bpy.context.scene
    secs = S['data'].get('sections')
    if secs:
        bake.set_sections(sc, secs)
        log('sections restored')
    sc.use_preview_range = False


def s_back():
    a, z = find('CONTROL', 'tx_back')
    click(*center(a, z))


def s_back_check():
    w = win()
    check('3D button goes back to the Mixxer workspace', w.workspace.name == 'Mixxer', w.workspace.name)
    shot('13_back')


def s_end():
    log('RESULT pass %d fail %d' % (S['pass'], S['fail']))
    json.dump({'pass': S['pass'], 'fail': S['fail']}, open(os.path.join(OUT, 'result.json'), 'w'))
    LOG.close()
    with bpy.context.temp_override(**ctx()):
        bpy.ops.wm.quit_blender()


STEPS = [(s_start, 4.0), (s_import, 1.0), (s_wait_import, 2.0), (s_studio, 2.5), (s_studio_check, 0.8),
         (s_hover, 0.8), (s_hover_check, 0.5), (s_ctl_hover, 0.8), (s_ctl_hover_check, 0.5), (s_mute, 0.8), (s_mute_check, 0.3), (s_solo, 0.8), (s_solo_check, 0.8),
         (s_solo_clear_check, 0.3), (s_fader, 0.8), (s_fader_check, 0.3), (s_fader_double, 0.8), (s_fader_double2, 0.5),
         (s_fader_double_check, 0.3), (s_send, 0.8), (s_send_check, 0.5), (s_send_double, 0.8), (s_send_double2, 0.5),
         (s_send_double_check, 0.3), (s_send_menu, 1.0), (s_send_menu_check, 0.8), (s_track_menu, 1.0), (s_track_menu_check, 0.8), (s_wheel, 0.8), (s_wheel_check, 0.3), (s_react, 0.8), (s_react_check, 0.8), (s_react_double, 0.5),
         (s_react_reset_check, 0.3), (s_cycle, 1.0), (s_cycle_check, 0.5), (s_seek, 0.8), (s_seek_check, 0.3),
         (s_section_prep, 1.0), (s_section, 1.2), (s_section_check, 0.5), (s_transport, 1.5), (s_transport_check, 0.8),
         (s_transport_stop_check, 0.3), (s_click, 1.0), (s_click_check, 0.8), (s_auto, 0.6), (s_auto_drag, 0.8),
         (s_auto_check, 0.8), (s_auto_clear_check, 0.3), (s_select, 0.8), (s_select_check, 0.8), (s_key_check, 0.8),
         (s_key_bar_check, 0.3), (s_monitor, 0.8), (s_monitor_check, 0.8), (s_fx, 1.0), (s_fx_nudge, 0.5), (s_fx_check, 0.8),
         (s_afx_menu, 1.0), (menu_key, 0.6), (s_afx_menu_check, 0.8), (s_afx_add, 1.0), (s_afx_check, 0.8), (s_afx_knob, 1.0),
         (s_afx_knob_check, 0.5), (s_afx_wait, 1.0), (s_afx_bypass, 0.8), (s_afx_bypass_check, 0.8),
         (s_afx_close_check, 0.3), (s_eq, 1.2), (s_eq_check, 1.0), (s_eq_band_check, 0.8), (s_vfx_menu, 1.0), (menu_key, 0.6),
         (s_vfx_menu_check, 0.8), (s_vfx_add, 1.5), (s_vfx_check, 0.8), (s_sfx_fit, 1.0), (s_sfx_menu, 1.0), (menu_key, 0.6), (s_sfx_menu_check, 1.0),
         (s_sfx_wait, 1.0), (s_sfx_regions_check, 0.3), (s_sfx_shot, 0.5), (s_perf, 3.0), (s_perf_check, 1.0),
         (s_menu, 1.0), (s_menu_check, 0.8), (s_tempo, 2.0), (s_tempo_wait, 1.0), (s_tempo_check, 2.0),
         (s_tempo_wait, 1.0), (s_restore, 1.0), (s_back, 1.5), (s_back_check, 0.5), (s_end, 1.0)]


def tick():
    if time.time() - S['t0'] > 1500:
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
        S['ts'], S['wait'] = time.time(), float(r)       # the same step again after r seconds
        return 0.1
    S['i'] += 1
    S['ts'], S['wait'] = time.time(), wait
    return 0.1


bpy.app.timers.register(tick, first_interval=1.0, persistent=True)
