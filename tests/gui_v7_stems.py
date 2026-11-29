"""GUI test: Import Stems end to end inside Mixxer.app (simulated input), the way a user does it:

    Mixxer --enable-event-simulate --python gui_v7_stems.py
    env: MX_TEST_OUT (folder), MX_TEST_UNISON (the Unison folder: 4 stems + the song), MX_TEST_CACHE (song cache)

Import Stems -> the file browser -> the Unison folder, every file selected at once -> the browser's Import Stems
button -> the roles dialog (screenshots) -> Return -> the stems are imported as they are. Never saves anything."""
import json
import os
import time
import traceback

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_v7_stems'))
UNISON = os.environ.get('MX_TEST_UNISON', os.path.expanduser('~/Desktop/Mixxer/Unison'))
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'gui_log.txt'), 'w')
S = {'t0': time.time(), 'i': 0, 'ts': time.time(), 'wait': 0.0, 'pass': 0, 'fail': 0, 'data': {}}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXGUIS', *a, flush=True)


def check(name, ok, *info):
    S['pass' if ok else 'fail'] += 1
    log('PASS' if ok else 'FAIL', name, *info)


def win():
    return bpy.context.window_manager.windows[0]


def view3d(w=None):
    w = w or win()
    area = next((a for a in w.screen.areas if a.type == 'VIEW_3D'), None) or \
        max(w.screen.areas, key=lambda a: a.width * a.height)
    region = next((r for r in area.regions if r.type == 'WINDOW'), area.regions[0])
    return {'window': w, 'screen': w.screen, 'area': area, 'region': region}


def browser():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == 'FILE_BROWSER':
                r = next((r for r in a.regions if r.type == 'WINDOW'), a.regions[0])
                return {'window': w, 'area': a, 'region': r}     # (no screen: a temporary one can't be overridden)
    return None


def shot(name, w=None, swaps=2):      # (2 swaps: the screenshot reads the frame before the last one)
    try:
        with bpy.context.temp_override(window=w or win()):
            bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=swaps)
            bpy.ops.screen.screenshot(filepath=os.path.join(OUT, name + '.png'))
        log('shot', name)
    except Exception as e:
        log('shot failed', name, repr(e))


def ev(t, v, x, y, w=None, **kw):
    (w or win()).event_simulate(t, v, x=x, y=y, **kw)


# ------------------------------------------------------------------------------------ steps
def s_start():
    cache = os.environ.get('MX_TEST_CACHE', '')
    if cache:
        os.makedirs(cache, exist_ok=True)
        bpy.context.scene.mixxer.cache_dir = cache
    c = view3d()
    a = c['area']
    S['data']['xy'] = (a.x + a.width // 2, a.y + a.height // 2)
    ev('MOUSEMOVE', 'NOTHING', *S['data']['xy'])


def s_open_browser():
    with bpy.context.temp_override(**view3d()):
        r = bpy.ops.mixxer.import_stems('INVOKE_DEFAULT')
    log('import stems', r)
    S['data']['open'] = r


def s_browser_dir():
    b = browser()
    check('Import Stems opens the file browser', b is not None and 'RUNNING_MODAL' in S['data'].get('open', ()))
    if b is None:
        return
    p = b['area'].spaces.active.params
    d = UNISON.rstrip('/') + '/'
    p.directory = d.encode() if isinstance(p.directory, bytes) else d      # (refreshes the list by itself)
    a = b['area']
    ev('MOUSEMOVE', 'NOTHING', a.x + a.width // 2, a.y + a.height // 2, w=b['window'])


def s_browser_select():
    b = browser()
    if b is None:
        return
    names = []
    try:
        with bpy.context.temp_override(**b):
            bpy.ops.file.select_all(action='SELECT')
            names = sorted(f.relative_path for f in (bpy.context.selected_files or []))
    except Exception as e:                          # the user's way: A over the file list
        log('select_all override failed, pressing A', repr(e))
        a = b['area']
        x, y = a.x + a.width // 2, a.y + a.height // 2
        ev('A', 'PRESS', x, y, w=b['window'])
        ev('A', 'RELEASE', x, y, w=b['window'])
    S['data']['selected'] = names
    log('selected in the browser', names)
    if names:
        check('... several files selected at once (the 4 Unison stems + the song)',
              len(names) == 5 and sum(n.lower().endswith('.wav') for n in names) == 4, names)
    a = b['area']
    ev('MOUSEMOVE', 'NOTHING', a.x + a.width // 2, a.y + a.height // 2, w=b['window'])


def s_browser_shot():
    b = browser()
    if b is not None:
        shot('v7s_01_browser_selected', w=b['window'])


def s_browser_exec():
    b = browser()
    if b is None:
        return
    try:
        with bpy.context.temp_override(**b):
            r = bpy.ops.file.execute()
    except Exception as e:                          # the user's way: Return (the browser's Import Stems button)
        log('execute override failed, pressing Return', repr(e))
        a = b['area']
        x, y = a.x + a.width // 2, a.y + a.height // 2
        ev('RET', 'PRESS', x, y, w=b['window'])
        ev('RET', 'RELEASE', x, y, w=b['window'])
        r = 'RET'
    log('browser execute', r)
    S['data']['t_exec'] = time.time()


def s_dialog_shot1():
    check('... the browser closes and the roles dialog opens (the main window again)', browser() is None,
          [w.screen.name for w in bpy.context.window_manager.windows])
    shot('v7s_02_roles_dialog_a', swaps=2)
    x, y = S['data']['xy']
    ev('MOUSEMOVE', 'NOTHING', x + 2, y + 2)


def s_dialog_shot2():
    shot('v7s_03_roles_dialog_b', swaps=3)
    x, y = S['data']['xy']
    ev('MOUSEMOVE', 'NOTHING', x, y)


def s_dialog_shot3():
    shot('v7s_04_roles_dialog_c', swaps=2)


def s_confirm():
    x, y = S['data']['xy']
    S['data']['t_import'] = time.time()
    ev('RET', 'PRESS', x, y)
    ev('RET', 'RELEASE', x, y)


def s_wait_import():
    st = bpy.context.scene.mixxer
    if st.busy or (not bpy.context.scene.get('mixxer_song') and time.time() - S['data']['t_import'] < 20):
        return 1.0 if time.time() - S['ts'] < 600 else None
    log('import finished |', st.status, '| error', st.error, '%.1fs' % (time.time() - S['data']['t_import']))
    return None


def s_check():
    from mixxer import bake
    sc = bpy.context.scene
    info = bake.song(sc) or {}
    srcs = sorted(s['role'] for s in info.get('sources', []))
    check('Return in the roles dialog imports the selected stems as they are (no splitting)',
          srcs == ['BASS', 'DRUMS', 'KEYS', 'MIX', 'SYNTH'] and not sc.mixxer.error, srcs, sc.mixxer.error)
    ev('MOUSEMOVE', 'NOTHING', *S['data']['xy'])


def s_imported_shot():
    shot('v7s_05_imported')


def s_end():
    log('RESULT pass %d fail %d' % (S['pass'], S['fail']))
    json.dump({'pass': S['pass'], 'fail': S['fail']}, open(os.path.join(OUT, 'result.json'), 'w'))
    LOG.close()
    with bpy.context.temp_override(**view3d()):
        bpy.ops.wm.quit_blender()


STEPS = [(s_start, 1.5), (s_open_browser, 2.0), (s_browser_dir, 1.0), (s_browser_select, 1.5),
         (s_browser_shot, 1.0), (s_browser_exec, 1.5), (s_dialog_shot1, 1.0), (s_dialog_shot2, 1.5),
         (s_dialog_shot3, 0.5), (s_confirm, 2.0), (s_wait_import, 2.0), (s_check, 2.0), (s_imported_shot, 0.5),
         (s_end, 1.0)]


def tick():
    if time.time() - S['t0'] > 600:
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
        S['ts'], S['wait'] = time.time(), float(r)
        return 0.1
    S['i'] += 1
    S['ts'], S['wait'] = time.time(), wait
    return 0.1


bpy.app.timers.register(tick, first_interval=1.5, persistent=True)
