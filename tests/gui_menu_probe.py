"""Menu probe (Mixxer.app, --enable-event-simulate): opens the Studio menus with simulated clicks and takes
screenshots right after, to see which stay open. env: MX_TEST_OUT, MX_TEST_FILES."""
import os
import time
import traceback

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_menu'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'menu_log.txt'), 'w')
T0 = time.time()


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXMENU', *a, flush=True)


def win():
    return bpy.context.window_manager.windows[0]


def ctx(area_type='VIEW_3D'):
    w = win()
    area = next((a for a in w.screen.areas if a.type == area_type), None) or \
        max(w.screen.areas, key=lambda a: a.width * a.height)
    region = next((r for r in area.regions if r.type == 'WINDOW'), area.regions[0])
    return {'window': w, 'screen': w.screen, 'area': area, 'region': region}


def shot(name):
    with bpy.context.temp_override(**ctx()):
        bpy.ops.screen.screenshot(filepath=os.path.join(OUT, name + '.png'))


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


def center(a, z, fx=0.5, fy=0.5):
    r = region_of(a)
    return int(r.x + z.x0 + (z.x1 - z.x0) * fx), int(r.y + z.y0 + (z.y1 - z.y0) * fy)


def ev(t, v, x, y, **kw):
    win().event_simulate(t, v, x=x, y=y, **kw)


def seen():
    from mixxer import logicui
    return {k: round(v - T0, 2) for k, v in logicui.SEEN.items()}


def steps():
    yield 4.0
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.import_audio('EXEC_DEFAULT', filepath=FILES[0])
    yield 2.0
    while bpy.context.scene.mixxer.busy:
        yield 1.0
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.open_studio()
    yield 2.5
    from mixxer import audioview
    audioview.DEBUG['events'] = []
    from mixxer import fx, logicfx, logicui
    sc = bpy.context.scene
    orig = logicfx._menu
    MODE = {'defer': False}

    def patched(name):
        if not MODE['defer']:
            return orig(name)
        c = dict(window=bpy.context.window, screen=bpy.context.screen, area=bpy.context.area,
                 region=bpy.context.region)

        def later():
            with bpy.context.temp_override(**c):
                r = bpy.ops.wm.call_menu(name=name)
            log('  deferred call_menu', name, r)
            return None
        bpy.app.timers.register(later, first_interval=0.02)
    logicfx._menu = patched

    def key(k, at):
        ev(k, 'PRESS', *at)
        ev(k, 'RELEASE', *at)

    cases = [('A_tracks_left_sfx_add', 'TRACKS', 'sfx_add', 'LEFTMOUSE', 0.5, 'menu_click'),
             ('B_mixer_left_afx_empty', 'MIXER', 'afx_empty', 'LEFTMOUSE', 0.5, 'menu_click'),
             ('C_tracks_right_sfx_lane', 'TRACKS', 'sfx_lane', 'RIGHTMOUSE', 0.7, 'menu_click'),
             ('D_tracks_left_sfx_add_deferred', 'TRACKS', 'sfx_add', 'LEFTMOUSE', 0.5, 'defer'),
             ('E_tracks_left_sfx_add_onpress', 'TRACKS', 'sfx_add', 'LEFTMOUSE', 0.5, 'press'),
             ('F_tracks_left_sfx_lane', 'TRACKS', 'sfx_lane', 'LEFTMOUSE', 0.7, 'menu_click'),
             ('G_mixer_left_fx_add', 'MIXER', 'fx_add', 'LEFTMOUSE', 0.5, 'menu_click')]
    for name, mode, kind, button, fxx, how in cases:
        SHOT = True
        MODE['defer'] = how == 'defer'
        if how == 'press':
            logicui.MENU_KINDS.discard(kind)
        else:
            logicui.MENU_KINDS.add(kind)
        sc.mixxer_studio.track = 'mix'
        a, z = find(mode, kind)
        if z is None:
            log(name, 'no zone')
            continue
        x, y = center(a, z, fx=fxx)
        ev('MOUSEMOVE', 'NOTHING', x, y)
        ev(button, 'PRESS', x, y)
        ev(button, 'RELEASE', x, y)
        yield 0.4
        if SHOT:
            ev('MOUSEMOVE', 'NOTHING', x + 2, y - 2)
            yield 0.3
            shot(name)
            yield 0.2
        t_open = time.time()
        key('DOWN_ARROW', (x, y))
        yield 0.4
        tr = logicui.selected_track(sc)
        refreshed = {k: round(v - t_open, 2) for k, v in logicui.SEEN.items() if v > t_open}
        log(name, '-> menu open' if tr == 'mix' else '-> NO menu (DOWN selected %s)' % tr, 'menu redrew', refreshed)
        key('ESC', (x, y))
        yield 0.6
    logicui.MENU_KINDS.add('sfx_add')
    log('DONE')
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
        return None


bpy.app.timers.register(tick, first_interval=1.0)
