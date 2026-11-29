"""v56 on screen: the 3D view of the app itself, with and without what a render leaves out.

    Mixxer --enable-event-simulate --python gui_v56_view.py
    env: MX_TEST_OUT (folder), MX_TEST_FILES (a song), MX_TEST_CACHE (its song folder's parent),
         MX_V56_PRESETS (keys, comma separated), MX_FAV_FILE, MX_TEMPOCHECK_DIR (test copies: never the user's)

The song comes in (from its cache). For each preset, in turn and in one file as a user goes through them: put on
from its operator, the 3D view photographed as it is (<KEY>_now.png) and half a second of song later
(<KEY>_later.png); then every source the app keeps off in the views switched on for a moment - the view as it was
before v56 (<KEY>_before.png) - and off again (<KEY>_again.png). Checks: the view is Rendered; no object with
something to draw is in the view and not in a render; each visualizer is built in the app's own depsgraph; the
picture moves; where the preset - or one put on before it - has such a source, the view with it differs from the
view without, and comes back. Writes v56_view.json and prints MXV56GUI RESULT. Never saves the file."""
import json
import os
import time
import traceback

import bpy
import numpy as np

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_v56_view'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
CACHE = os.environ.get('MX_TEST_CACHE', '')
KEYS = [k for k in os.environ.get('MX_V56_PRESETS', 'DK_LATTICEISO,CGM_GYROID,MD_ROLLINGHUD,FXP_SIM_MELT,'
                                                  'FXP_SIM_CRYO_TUBE').split(',') if k]
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'v56_view_log.txt'), 'w')
S = {'t0': time.time(), 'pass': 0, 'fail': 0, 'checks': [], 'info': {}}
PARKED = ('MX_Rig_Strike', 'MX_Rig_End')


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXV56GUI', *a, flush=True)


def check(name, ok, *info):
    S['pass' if ok else 'fail'] += 1
    S['checks'].append([name, bool(ok)])
    log('PASS' if ok else 'FAIL', name, *info)


def win():
    return bpy.context.window_manager.windows[0]


def area(t):
    return next((a for a in win().screen.areas if a.type == t), None)


def region(a):
    return next((r for r in a.regions if r.type == 'WINDOW'), a.regions[0])


def over(t='VIEW_3D'):
    a = area(t) or max(win().screen.areas, key=lambda x: x.width * x.height)
    return {'window': win(), 'screen': win().screen, 'area': a, 'region': region(a)}


def redraw(n=2):
    for a in win().screen.areas:
        a.tag_redraw()
    try:
        with bpy.context.temp_override(**over()):
            bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=n)
    except Exception as e:
        log('redraw', repr(e))


def shot(name):
    """The 3D view as the window shows it -> its luminance (or None)."""
    p = os.path.join(OUT, '%s.png' % name)
    try:
        redraw()
        with bpy.context.temp_override(**over('VIEW_3D')):
            bpy.ops.screen.screenshot_area(filepath=p)
        im = bpy.data.images.load(p)
        w, h = im.size
        a = np.empty(w * h * 4, np.float32)
        im.pixels.foreach_get(a)
        bpy.data.images.remove(im)
        a = a.reshape(h, w, 4)[..., :3]
        # (the header and the gizmos at the top are the same in every picture: the lower nine tenths)
        a = a[:int(h * 0.9)]
        log('shot', name, w, h)
        return 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]
    except Exception as e:
        log('shot failed', name, repr(e))
        return None


def diff(a, b):
    if a is None or b is None or a.shape != b.shape:
        return -1.0
    return float(np.abs(a - b).mean())


def render_visible():
    ok = set()

    def walk(lc, hidden):
        hidden = hidden or lc.exclude or lc.collection.hide_render
        if not hidden:
            ok.update(o.name for o in lc.collection.objects if not o.hide_render)
        for c in lc.children:
            walk(c, hidden)
    walk(bpy.context.view_layer.layer_collection, False)
    return ok


def draws(o):
    if o.type == 'MESH':
        return len(o.data.polygons) > 0 or any(m.type == 'NODES' for m in o.modifiers)
    return o.type in ('LIGHT', 'VOLUME', 'CURVE', 'FONT', 'SURFACE', 'META', 'CURVES', 'POINTCLOUD')


def differ():
    rv = render_visible()
    return sorted((o.name, 'view only' if o.visible_get() else 'render only') for o in bpy.context.scene.objects
                  if bool(o.visible_get()) != (o.name in rv) and draws(o) and o.name not in PARKED)


def sources():
    """What the app keeps off in the views and off in a render, with faces: its source meshes, a simulation's
    source and collider."""
    sc = bpy.context.scene
    out = []
    c = bpy.data.collections.get('MX_Data')
    for o in (c.objects if c is not None else ()):
        if o.type == 'MESH' and len(o.data.polygons) and o.hide_viewport and o.hide_render:
            out.append(o)
    for o in sc.objects:
        if o.get('mx_fxp') and o.type == 'MESH' and len(o.data.polygons) and o.hide_viewport and o.hide_render \
                and not (o.animation_data and o.animation_data.action):
            out.append(o)
    return out


def built():
    from mixxer.viz import layers
    dg = bpy.context.evaluated_depsgraph_get()
    out = {}
    for o in layers.layer_objects():
        gs = o.evaluated_get(dg).evaluated_geometry()
        n = len(gs.mesh.polygons) if gs.mesh is not None else 0
        n += len(gs.curves.curves) if gs.curves is not None else 0
        try:
            ip = gs.instances_pointcloud()
            n += len(ip.points) if ip is not None else 0
        except Exception:
            pass
        out[o.name] = n
    return out


def steps():
    yield 4.0
    sc = bpy.context.scene
    if CACHE:
        os.makedirs(CACHE, exist_ok=True)
        sc.mixxer.cache_dir = CACHE
    with bpy.context.temp_override(**over()):
        r = bpy.ops.mixxer.import_audio('EXEC_DEFAULT', filepath=FILES[0])
    log('import', r)
    yield 2.0
    while bpy.context.scene.mixxer.busy and time.time() - S['t0'] < 900:
        yield 1.0
    sc = bpy.context.scene
    sc.audio_volume = 0.0
    log('imported in %.0f s |' % (time.time() - S['t0']), sc.mixxer.status)
    a3 = area('VIEW_3D')
    shading = a3.spaces.active.shading.type if a3 is not None else None
    check('the app\'s 3D view is Rendered', shading == 'RENDERED', shading)
    from mixxer import defaults
    seen = []
    for key in KEYS:
        if key not in defaults.PRESETS:
            log('no preset', key)
            continue
        with bpy.context.temp_override(**over()):
            r = bpy.ops.mixxer.apply_preset('INVOKE_DEFAULT', True, key=key)
        label = defaults.PRESETS[key][0]
        sim = key.startswith('FXP_SIM_')
        yield 3.0
        while bpy.context.scene.mixxer.busy and time.time() - S['t0'] < 900:
            yield 1.0
        sc = bpy.context.scene
        f0 = sc.frame_start + 24 * 20
        sc.frame_set(f0)
        yield 4.0 if sim else 2.0                   # (Cycles in the view takes its samples)
        df = differ()
        check('%s: nothing with something to draw is in the view and not in a render' % label, df == [], df)
        if not sim:
            b = built()
            check('%s: its visualizers are built in the app\'s own view' % label, bool(b) and all(v > 0 for v in
                                                                                             b.values()), b)
        now = shot(key + '_now')
        sc.frame_set(f0 + 12)
        yield 4.0 if sim else 1.5
        later = shot(key + '_later')
        d_move = diff(now, later)
        if not sim:                                 # (a simulation's shot may hold still for a while: written down)
            check('%s: the view moves with the song (half a second later it is another picture)' % label,
                  d_move > 0.002, round(d_move, 5))
        sc.frame_set(f0)
        yield 4.0 if sim else 1.5
        same = shot(key + '_same')
        noise = diff(now, same)
        src = sources()
        names = [o.name for o in src]
        for o in src:
            o.hide_viewport = False
        yield 5.0 if sim else 2.5
        before = shot(key + '_before')
        for o in src:
            o.hide_viewport = True
        yield 5.0 if sim else 2.5
        again = shot(key + '_again')
        d_before, d_again = diff(now, before), diff(now, again)
        S['info'][key] = {'sources': names, 'moves': d_move, 'noise': noise, 'with_sources': d_before,
                          'back': d_again, 'seen_before': list(seen)}
        if names:
            check('%s: with %s in the view - the view before v56 - the picture is another one, and it comes back '
                  'when they are off' % (label, ', '.join(names)),
                  d_before > max(4.0 * noise, 0.004) and d_again <= max(2.0 * noise, 0.004),
                  'noise %.5f with %.5f back %.5f' % (noise, d_before, d_again))
        seen.append(key)
        yield 0.5
    yield 0.5


def finish():
    S['info']['secs'] = round(time.time() - S['t0'], 1)
    json.dump({'pass': S['pass'], 'fail': S['fail'], 'checks': S['checks'], 'info': S['info']},
              open(os.path.join(OUT, 'v56_view.json'), 'w'), indent=1)
    log('RESULT pass %d fail %d (%.0f s)' % (S['pass'], S['fail'], time.time() - S['t0']))
    LOG.close()
    with bpy.context.temp_override(**over()):
        bpy.ops.wm.quit_blender()


GEN = steps()


def tick():
    if time.time() - S['t0'] > 900:
        log('TIMEOUT')
        finish()
        return None
    try:
        return next(GEN)
    except StopIteration:
        finish()
        return None
    except Exception:
        log('ERROR', traceback.format_exc())
        S['fail'] += 1
        try:
            finish()
        except Exception:
            pass
        return None


bpy.app.timers.register(tick, first_interval=1.0)
