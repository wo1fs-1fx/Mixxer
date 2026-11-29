"""The artists' sets, Looks and Surfaces inside Mixxer (a test build), on a real song:

    Mixxer --enable-event-simulate --python gui_styles.py
    env: MX_TEST_OUT (folder), MX_TEST_FILES (a song), MX_TEST_CACHE (its song folder for the test),
         MX_FAV_FILE (a test favourites file: never yours)

Each of the six sets picked as its button does (with an undo step): built, the viewport playing it (frames a second),
a screenshot; Command-Z after a set: the set before it again. Each of the nine Looks the same way. A layer's Surface
switched as its menu does, and Command-Z: the Dark Metal again. Never saves the file. Results in styles_log.txt
(PASS / FAIL), screenshots next to it."""
import os
import time
import traceback

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_styles'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
CACHE = os.environ.get('MX_TEST_CACHE', '')
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'styles_log.txt'), 'w')
S = {'pass': 0, 'fail': 0, 't0': time.time()}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXSTGUI', *a, flush=True)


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


def ev(t, v, x, y, **kw):
    win().event_simulate(t, v, x=int(x), y=int(y), **kw)


def key(k, x, y, **mods):
    ev('MOUSEMOVE', 'NOTHING', x, y)
    ev(k, 'PRESS', x, y, **mods)
    ev(k, 'RELEASE', x, y, **mods)


def v3d_centre():
    c = ctx()
    r = c['region']
    return r.x + r.width // 2, r.y + r.height // 2


def play(secs):
    """Frames played per second in the 3D view (the set and Look drawing live)."""
    sc = bpy.context.scene
    f0, t0 = sc.frame_current, time.time()
    with bpy.context.temp_override(**ctx()):
        bpy.ops.screen.animation_play()
    yield secs
    with bpy.context.temp_override(**ctx()):
        bpy.ops.screen.animation_cancel(restore_frame=False)
    S['fps'] = (bpy.context.scene.frame_current - f0) / max(time.time() - t0, 1e-3)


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
    from mixxer.viz import envs, envs_art, layers, surfaces
    shading = [a.spaces.active.shading.type for a in win().screen.areas if a.type == 'VIEW_3D']
    log('3D view shading', shading)
    # ------------------------------------------------------------------ the six sets, as their buttons
    rates = {}
    for k in envs_art.ORDER:
        with bpy.context.temp_override(**ctx()):
            r = bpy.ops.mixxer.apply_env('INVOKE_DEFAULT', True, env=k)
        yield 1.0
        ok = r == {'FINISHED'} and bpy.context.scene.get('mx_env') == k and len(envs.env_objects()) > 3
        yield from play(4.0)
        rates[k] = round(S['fps'], 1)
        shot('set_%s' % k)
        check('set %s: built from its button, plays at %.1f frames a second' % (k, S['fps']), ok, len(envs.env_objects()))
    x, y = v3d_centre()
    key('Z', x, y, oskey=True)
    yield 2.0
    check('Command-Z after a set: the set before it again', bpy.context.scene.get('mx_env') == envs_art.ORDER[-2],
          bpy.context.scene.get('mx_env'))
    log('sets: frames a second', rates)
    # ------------------------------------------------------------------ the nine Looks
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.apply_env('INVOKE_DEFAULT', True, env='VOID')
    yield 1.0
    NEW = [k for _, ks in layers.LOOK_GROUPS[1:] for k in ks]
    lrates = {}
    for k in NEW:
        with bpy.context.temp_override(**ctx()):
            r = bpy.ops.mixxer.apply_look('INVOKE_DEFAULT', True, look=k)
        yield 1.0
        ok = r == {'FINISHED'} and bpy.context.scene.get('mx_look') == k and layers.layer_objects()
        yield from play(3.0)
        lrates[k] = round(S['fps'], 1)
        shot('look_%s' % k)
        check('Look %s: applied, plays at %.1f frames a second' % (k, S['fps']), ok)
    log('Looks: frames a second', lrates)
    # ------------------------------------------------------------------ a Surface, and Command-Z
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.apply_look('INVOKE_DEFAULT', True, look='RIBBONS')
    yield 1.0
    bpy.context.scene.mixxer.active_layer = 0

    def kind():
        o = layers.layer_objects()[0]
        return surfaces.kind_of(layers.get_input(layers.viz_mod(o), 'Material'))
    k0 = kind()
    with bpy.context.temp_override(**ctx()):
        r = bpy.ops.mixxer.layer_surface('INVOKE_DEFAULT', True, kind='HOLOGRAM')
    yield 1.0
    k1 = kind()
    shot('surface_hologram')
    key('Z', x, y, oskey=True)
    yield 2.0
    k2 = kind()
    check('Surface: Hologram from its menu, Command-Z: Dark Metal again', r == {'FINISHED'} and k0 == 'METAL' and
          k1 == 'HOLOGRAM' and k2 == 'METAL', k0, k1, k2)
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.apply_env('INVOKE_DEFAULT', True, env='VOID')
    yield 1.0


def finish(stopped=False):
    import json
    log('RESULT pass %d fail %d%s (%.0f s)' % (S['pass'], S['fail'], ' (stopped)' if stopped else '',
                                              time.time() - S['t0']))
    json.dump({'pass': S['pass'], 'fail': S['fail']}, open(os.path.join(OUT, 'result.json'), 'w'))
    LOG.close()
    with bpy.context.temp_override(**ctx()):
        bpy.ops.wm.quit_blender()


GEN = steps()


def tick():
    try:
        return next(GEN)
    except StopIteration:
        finish()
        return None
    except Exception:
        log('ERROR', traceback.format_exc())
        S['fail'] += 1
        try:
            finish(True)
        except Exception:
            pass
        return None


bpy.app.timers.register(tick, first_interval=1.0)
