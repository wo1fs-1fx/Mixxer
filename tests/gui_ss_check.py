"""A StemSync scene opened in Mixxer.app (the panel, Open in the Studio, the Mixer and the Inspector's links):

    Mixxer <SS_Wraith.blend> --enable-event-simulate --python gui_ss_check.py
    env: MX_TEST_OUT (folder), MX_TEST_CACHE (song cache folder for the test)

Never saves the file. PASS / FAIL lines go to ss_log.txt, screenshots next to it."""
import json
import os
import time
import traceback

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_ss'))
CACHE = os.environ.get('MX_TEST_CACHE', '')
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'ss_log.txt'), 'w')
S = {'pass': 0, 'fail': 0, 't0': time.time()}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXSSGUI', *a, flush=True)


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


def nudge():
    """The window draws (and switches workspaces) on events: a small mouse move."""
    S['nx'] = S.get('nx', 300) + 3
    try:
        win().event_simulate('MOUSEMOVE', 'NOTHING', x=S['nx'], y=300)
    except Exception as e:
        log('nudge failed', repr(e))


def scope_modes():
    out = []
    for a in win().screen.areas:
        t = getattr(a.spaces.active, 'node_tree', None) if a.type == 'NODE_EDITOR' else None
        if t is not None and getattr(t, 'bl_idname', '') == 'MixxerScopeTree':
            out.append(t.mx_mode)
    return sorted(out)


def end():
    log('RESULT pass %d fail %d' % (S['pass'], S['fail']))
    json.dump({'pass': S['pass'], 'fail': S['fail']}, open(os.path.join(OUT, 'result.json'), 'w'))
    LOG.close()
    with bpy.context.temp_override(**ctx()):
        bpy.ops.wm.quit_blender()


def steps():
    yield 4.0
    from mixxer import logicui, ssbridge
    sc = bpy.context.scene
    log('file', bpy.data.filepath, 'window', win().width, win().height)
    check('opened in Mixxer: a StemSync scene', ssbridge.is_stemsync_scene(sc))
    # the music tab of the Properties editor shows the StemSync box: make it the active tab
    for a in win().screen.areas:
        if a.type == 'PROPERTIES':
            try:
                a.spaces.active.context = 'SCENE'
            except Exception:
                pass
    shot('ss_01_opened')
    if CACHE:
        os.makedirs(CACHE, exist_ok=True)
        sc.mixxer.cache_dir = CACHE
    with bpy.context.temp_override(**ctx()):
        r = bpy.ops.mixxer.ss_connect()
    log('connect', r)
    yield 2.0
    while sc.mixxer.busy and time.time() - S['t0'] < 900:
        yield 1.0
    log('status |', sc.mixxer.status, '| error', sc.mixxer.error)
    check('Open in the Studio: connected, its channels kept', ssbridge.connected(sc) and
          len(bpy.data.objects['AUDIO_CTRL'].get('mx_ss_channels', [])) >= 15, sc.mixxer.status)
    check('the 3D view keeps the scene\'s camera and frame', sc.camera.name == 'SS_Cam')
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.open_studio()
    for _ in range(6):
        yield 0.5
        nudge()
    modes = scope_modes()
    check('the Studio appended into the file has its views (control bar, tracks, mixer, the Shots view under the '
          'monitor with the column to itself: no vectorscope since v18)',
          win().workspace.name == 'Studio' and
          {'CONTROL', 'TRACKS', 'MIXER', 'SHOTS'} <= set(modes) and 'SCOPE' not in modes, win().workspace.name, modes)
    sc.mixxer_studio.track = 'drums'
    sc.frame_set(1 + int(60 * sc.render.fps))
    yield 1.0
    nudge()
    yield 0.5
    shot('ss_02_studio')                   # draws the views now (the Mixer's zones come from its drawing)
    a = next((x for x in win().screen.areas if x.type == 'NODE_EDITOR' and
              getattr(x.spaces.active.node_tree, 'mx_mode', '') == 'MIXER'), None)
    zs = logicui.ZONES.get(a.as_pointer(), []) if a else []
    sends = sorted({z.d.get('ch') for z in zs if z.kind == 'send' and z.d.get('ch')})
    check('the Mixer shows StemSync\'s channels as sends', {'kick', 'snare', 'hats'} <= set(sends) and
          'synth' in logicui.channels_of(sc, 'other'), sends)
    sc.mixxer_studio.track = 'other'
    yield 1.0
    nudge()
    yield 0.3
    shot('ss_03_inspector_other')
    lk = [x for x in ssbridge.links(max_age=0) if x['channel'] == 'kick']
    check('the Inspector names a material\'s link by its material', lk and lk[0].get('label') == 'SS_Emit',
          [x.get('label') for x in lk])
    with bpy.context.temp_override(**ctx('NODE_EDITOR')):
        bpy.ops.mixxer.open_studio(back=True)
    for _ in range(4):
        yield 0.4
        nudge()
    check('"3D View" goes back to the workspace it came from (Layout)', win().workspace.name == 'Layout',
          win().workspace.name)
    shot('ss_04_back')
    end()


GEN = steps()


def tick():
    try:
        return next(GEN)
    except StopIteration:
        return None
    except Exception:
        log('ERROR', traceback.format_exc())
        S['fail'] += 1
        try:
            end()
        except Exception:
            pass
        return None


bpy.app.timers.register(tick, first_interval=1.0)
