"""v26 inside Mixxer (a test build), on a real song:

    Mixxer --enable-event-simulate --python gui_v26.py
    env: MX_TEST_OUT (folder), MX_TEST_FILES (a song), MX_TEST_CACHE (its song folder's parent, for the test),
         MX_FAV_FILE (a test favourites file: never yours), MX_TEST_PRESETS (optional: KEY,KEY,... instead of all)

Before a song: the welcome screen with the new chrome logo above DROP AUDIO HERE (its textures load, about as tall as
wide; a screenshot). After the import: every default preset from its button (an undo step each): its Look, set, accent,
effects and Visual FX chain are there, the viewport playing it (frames a second), a screenshot; Command-Z puts the one
before back. The Presets panel and the Library's Presets tab are registered. Never saves the file. Results in
v26_log.txt (PASS / FAIL), screenshots next to it."""
import json
import os
import time
import traceback

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_v26'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
CACHE = os.environ.get('MX_TEST_CACHE', '')
ONLY = [k for k in os.environ.get('MX_TEST_PRESETS', '').split(',') if k]
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'v26_log.txt'), 'w')
S = {'pass': 0, 'fail': 0, 't0': time.time(), 'fps': {}}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXV26GUI', *a, flush=True)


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
    r = ctx()['region']
    return r.x + r.width // 2, r.y + r.height // 2


def play(secs):
    """Frames played per second in the 3D view (from a loud part of the song)."""
    sc = bpy.context.scene
    f0, t0 = sc.frame_current, time.time()
    with bpy.context.temp_override(**ctx()):
        bpy.ops.screen.animation_play()
    yield secs
    with bpy.context.temp_override(**ctx()):
        bpy.ops.screen.animation_cancel(restore_frame=False)
    S['rate'] = (bpy.context.scene.frame_current - f0) / max(time.time() - t0, 1e-3)


def steps():
    yield 4.0
    from mixxer import defaults, ui as UI
    from mixxer.viz import effects, layers
    log('window', win().width, win().height, UI.build_label())
    # ------------------------------------------------------------------ the welcome screen: the new logo
    lv = UI._wordmark_levels()
    shot('welcome')
    check('the welcome screen\'s logo loads (the chrome logo, about as tall as wide)',
          bool(lv) and 0.6 < lv[0][1] / float(lv[0][0]) < 1.4, [x[:2] for x in lv] if lv else lv)
    sc = bpy.context.scene
    if CACHE:
        os.makedirs(CACHE, exist_ok=True)
        sc.mixxer.cache_dir = CACHE
    with bpy.context.temp_override(**ctx()):
        r = bpy.ops.mixxer.import_audio('EXEC_DEFAULT', filepath=FILES[0])
    log('import', r)
    yield 2.0
    while bpy.context.scene.mixxer.busy and time.time() - S['t0'] < 1700:
        yield 1.0
    sc = bpy.context.scene
    sc.audio_volume = 0.0
    log('imported in %.0f s |' % (time.time() - S['t0']), sc.mixxer.status)
    pt = [c for c in bpy.types.Panel.__subclasses__() if getattr(c, 'mx_spec', None) is not None and
          c.mx_spec.key == 'presets']
    check('the Presets panel is registered', len(pt) >= 1, [c.__name__ for c in pt])
    check('the Library has a Presets tab', 'PRESETS' in [i.identifier for i in
                                                         UI.MixxerUI.bl_rna.properties['lib_tab'].enum_items])
    # a loud stretch: a second into the first drop
    from mixxer import bake
    info = bake.song_cached(sc) or {}
    chan = bpy.data.objects.get('MX_DATA_Chan')
    start = int(chan.get('mx_start', sc.frame_start)) if chan else sc.frame_start
    secs = info.get('sections') or []
    drop = next((s for s in secs if s.get('drop_start') or s.get('label') == 'Drop'), None)
    f_loud = start + int(((drop['start'] + 1.0) if drop else 30.0) * sc.render.fps)
    x, y = v3d_centre()
    keys = [k for k in (ONLY or defaults.ORDER) if k in defaults.PRESETS]
    prev = None
    for k in keys:
        label, artist, _icon, _d, spec = defaults.PRESETS[k]
        sc = bpy.context.scene
        sc.frame_set(f_loud)
        t = time.time()
        with bpy.context.temp_override(**ctx()):
            r = bpy.ops.mixxer.apply_preset('INVOKE_DEFAULT', True, key=k)
        dt = time.time() - t
        yield 1.0
        sc = bpy.context.scene
        objs = layers.layer_objects()
        stack = [effects.kind_of(m) for o in objs for m in effects.fx_mods(o)]
        want = [fk for _n, fk, _v in spec.get('fx') or []]
        ok = (r == {'FINISHED'} and sc.get('mx_preset') == k and sc.get('mx_env') == spec.get('env', 'VOID') and
              sc.get('mx_look') == (spec.get('look') or '') and all(w in stack for w in want) and
              (not spec.get('palette') or sc.get('mx_palette') == spec['palette']) and
              sc.get('mx_vfx_preset', '') == (spec.get('vfx') or ''))
        sc.frame_set(f_loud)
        yield from play(2.5)
        S['fps'][k] = round(S['rate'], 1)
        shot('preset_%s' % k)
        check('%s (%s): built from its button in %.1f s, plays at %.1f frames a second' % (label, artist, dt,
                                                                                            S['rate']),
              ok, sc.get('mx_env'), sc.get('mx_look'), sc.get('mx_palette'), sc.get('mx_vfx_preset'), stack)
        prev, last = k, prev
    log('frames a second with each preset', S['fps'])
    if len(keys) >= 2:
        key('Z', x, y, oskey=True)
        yield 2.0
        sc = bpy.context.scene
        check('Command-Z: the preset before it is back', sc.get('mx_preset') == last, sc.get('mx_preset'), last)
    slow = {k: v for k, v in S['fps'].items() if v < 8.0}
    check('every preset keeps the viewport playing (at least 8 frames a second here)', not slow, slow)
    yield 1.0


def finish(stopped=False):
    log('RESULT pass %d fail %d%s (%.0f s)' % (S['pass'], S['fail'], ' (stopped)' if stopped else '',
                                              time.time() - S['t0']))
    json.dump({'pass': S['pass'], 'fail': S['fail'], 'fps': S['fps']}, open(os.path.join(OUT, 'result.json'), 'w'))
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
