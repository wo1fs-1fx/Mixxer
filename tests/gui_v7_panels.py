"""Screenshots of the v7 panels in the music tab (a probe, not a test): the Unison stems imported (cache), a Logo
and a Pyro layer, the orbit following the song; the Properties editor scrolled a page at a time.

    Mixxer --enable-event-simulate --python gui_v7_panels.py
    env: MX_TEST_OUT (folder), MX_TEST_UNISON (the Unison folder), MX_TEST_CACHE (song cache)
Never saves anything."""
import os
import time
import traceback

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_v7_panels'))
UNISON = os.environ.get('MX_TEST_UNISON', os.path.expanduser('~/Desktop/Mixxer/Unison'))
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'gui_log.txt'), 'w')
S = {'t0': time.time(), 'i': 0, 'ts': time.time(), 'wait': 0.0, 'page': 0, 'data': {}}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXPAN', *a, flush=True)


def win():
    return bpy.context.window_manager.windows[0]


def area(t):
    return next((a for a in win().screen.areas if a.type == t), None)


def region(a):
    return next((r for r in a.regions if r.type == 'WINDOW'), a.regions[0])


def shot(name):
    try:
        with bpy.context.temp_override(window=win()):
            bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=2)
            bpy.ops.screen.screenshot(filepath=os.path.join(OUT, name + '.png'))
        log('shot', name)
    except Exception as e:
        log('shot failed', name, repr(e))


def nudge():
    a = area('VIEW_3D')
    S['data']['nx'] = S['data'].get('nx', a.x + 300) + 3
    win().event_simulate('MOUSEMOVE', 'NOTHING', x=S['data']['nx'], y=a.y + 300)


def s_import():
    from mixxer import ops
    from mixxer.engine import roles
    sc = bpy.context.scene
    cache = os.environ.get('MX_TEST_CACHE', '')
    if cache:
        sc.mixxer.cache_dir = cache
    files = sorted(os.path.join(UNISON, f) for f in os.listdir(UNISON) if f.lower().endswith(('.wav', '.mp3')))
    rm = {i['path']: i['role'] for i in roles.assign_roles(files)}
    with bpy.context.temp_override(window=win(), area=area('VIEW_3D'), region=region(area('VIEW_3D'))):
        r = ops.start_import(bpy.context, files, separate=False, role_map=rm)
    log('import', r)
    S['data']['t'] = time.time()


def s_wait():
    sc = bpy.context.scene
    if sc.mixxer.busy or (not sc.get('mixxer_song') and time.time() - S['data']['t'] < 30):
        return 1.0
    log('imported', sc.mixxer.status)


def s_layers():
    from mixxer.viz import layers
    sc = bpy.context.scene
    with bpy.context.temp_override(window=win(), area=area('VIEW_3D'), region=region(area('VIEW_3D'))):
        bpy.ops.mixxer.add_layer(style='SPLINE')
        bpy.ops.mixxer.add_layer(style='PYRO')
    objs = layers.layer_objects()
    lay = next(o for o in objs if o.get('mx_style') == 'SPLINE')
    layers.set_input(layers.viz_mod(lay), 'Text', 'UNISON')
    sc.mixxer_orbit.preset = 'AUTO'
    S['data']['logo'] = lay.name
    sc.mixxer.active_layer = objs.index(next(o for o in objs if o.get('mx_style') == 'PYRO'))
    nudge()


def s_page():
    """Screenshot, then scroll the Properties editor one page down (10 pages: the pyro layer active)."""
    a = area('PROPERTIES')
    shot('pan_pyro_%02d' % S['page'])
    with bpy.context.temp_override(window=win(), area=a, region=region(a)):
        try:
            bpy.ops.view2d.scroll_down(page=True)
        except Exception as e:
            log('scroll', repr(e))
    S['page'] += 1
    nudge()
    if S['page'] < 10:
        return 0.6


def s_logo_active():
    from mixxer.viz import layers
    sc = bpy.context.scene
    objs = layers.layer_objects()
    sc.mixxer.active_layer = objs.index(bpy.data.objects[S['data']['logo']])
    a = area('PROPERTIES')
    with bpy.context.temp_override(window=win(), area=a, region=region(a)):
        for _ in range(12):
            try:
                bpy.ops.view2d.scroll_up(page=True)
            except Exception:
                pass
    S['page'] = 0
    nudge()


def s_page_logo():
    a = area('PROPERTIES')
    shot('pan_logo_%02d' % S['page'])
    with bpy.context.temp_override(window=win(), area=a, region=region(a)):
        try:
            bpy.ops.view2d.scroll_down(page=True)
        except Exception as e:
            log('scroll', repr(e))
    S['page'] += 1
    nudge()
    if S['page'] < 6:
        return 0.6


def s_end():
    log('done')
    LOG.close()
    with bpy.context.temp_override(window=win()):
        bpy.ops.wm.quit_blender()


STEPS = [(s_import, 1.0), (s_wait, 1.0), (s_layers, 2.0), (s_page, 0.6), (s_logo_active, 1.0), (s_page_logo, 0.6),
         (s_end, 1.0)]


def tick():
    if time.time() - S['t0'] > 300:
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
        log('ERROR in', fn.__name__, traceback.format_exc())
        r = None
    if isinstance(r, (int, float)) and r is not None:
        S['ts'], S['wait'] = time.time(), float(r)
        return 0.1
    S['i'] += 1
    S['ts'], S['wait'] = time.time(), wait
    return 0.1


bpy.app.timers.register(tick, first_interval=1.5, persistent=True)
