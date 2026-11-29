"""The Visualizer Effects inside Mixxer (a test build), on a real song:

    Mixxer --enable-event-simulate --python gui_vizfx.py
    env: MX_TEST_OUT (folder), MX_TEST_FILES (a song), MX_TEST_CACHE (its song folder for the test),
         MX_FAV_FILE (a test favourites file: never yours)

On Waveform Ribbons: every effect (Ducky 3D's, CGMatter's and the Sim Lab's) added from its button (with an undo step)
to the active visualizer, the viewport playing it (frames a second), a screenshot, then Command-Z: gone again. Three stacked at once, playing.
A knob moved as its slider does: the viewport follows (the slider watcher). Move and remove from their buttons, and
Command-Z. The Visualizer Effects panel is there. Never saves the file. Results in vizfx_log.txt (PASS / FAIL),
screenshots next to it."""
import os
import time
import traceback

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_vizfx'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
CACHE = os.environ.get('MX_TEST_CACHE', '')
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'vizfx_log.txt'), 'w')
S = {'pass': 0, 'fail': 0, 't0': time.time()}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXVFXGUI', *a, flush=True)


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
    """Frames played per second in the 3D view."""
    sc = bpy.context.scene
    f0, t0 = sc.frame_current, time.time()
    with bpy.context.temp_override(**ctx()):
        bpy.ops.screen.animation_play()
    yield secs
    with bpy.context.temp_override(**ctx()):
        bpy.ops.screen.animation_cancel(restore_frame=False)
    S['fps'] = (bpy.context.scene.frame_current - f0) / max(time.time() - t0, 1e-3)


def positions(o):
    import numpy as np
    dg = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(dg)
    me = e.to_mesh()
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', co)
    e.to_mesh_clear()
    return co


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
    from mixxer.viz import effects, layers
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.apply_look('INVOKE_DEFAULT', True, look='RIBBONS')
    yield 1.0
    sc.mixxer.active_layer = 0
    o = layers.layer_objects()[0]
    pt = [c for c in bpy.types.Panel.__subclasses__() if getattr(c, 'mx_spec', None) is not None and
          c.mx_spec.key == 'layer_fx']
    check('the Visualizer Effects panel is registered (sidebar and properties)', len(pt) >= 1,
          [c.__name__ for c in pt])
    yield from play(3.0)
    base = round(S['fps'], 1)
    log('Waveform Ribbons alone: %.1f frames a second' % base)
    x, y = v3d_centre()
    # ------------------------------------------------------------------ each effect from its button, then undo
    rates = {}
    for k in effects.ORDER:
        with bpy.context.temp_override(**ctx()):
            r = bpy.ops.mixxer.layer_fx_add('INVOKE_DEFAULT', True, kind=k)
        yield 0.5
        o = layers.layer_objects()[0]
        on = [effects.kind_of(m) for m in effects.fx_mods(o)]
        yield from play(2.5)
        rates[k] = round(S['fps'], 1)
        shot('fx_%s' % k)
        key('Z', x, y, oskey=True)
        yield 1.5
        o = layers.layer_objects()[0]
        after = [effects.kind_of(m) for m in effects.fx_mods(o)]
        check('%s: added from its button, plays at %.1f frames a second, Command-Z takes it off' % (k, S['fps']),
              r == {'FINISHED'} and on == [k] and after == [], on, after)
    log('frames a second with each effect', rates)
    check('every effect keeps the viewport playing (at least 12 frames a second here)',
          min(rates.values()) >= 12.0, min(rates.values()), base)
    # ------------------------------------------------------------------ three stacked
    for k in ('PUMP', 'PULSE', 'ZOOM'):
        with bpy.context.temp_override(**ctx()):
            bpy.ops.mixxer.layer_fx_add('INVOKE_DEFAULT', True, kind=k)
        yield 0.3
    o = layers.layer_objects()[0]
    yield from play(3.0)
    shot('fx_stack')
    check('three stacked (Pump a Few, Pulse Travel, Zoom Echoes) play at %.1f frames a second' % S['fps'],
          [effects.kind_of(m) for m in effects.fx_mods(o)] == ['PUMP', 'PULSE', 'ZOOM'] and S['fps'] >= 10.0)
    # ------------------------------------------------------------------ a knob moved as its slider does
    sc = bpy.context.scene                               # (undo reloads the scene: never keep the old one)
    o = layers.layer_objects()[0]
    pm = effects.fx_mods(o)[0]
    import numpy as np
    chan = bpy.data.objects['MX_DATA_Chan']
    a = chan.data.attributes['ch_kick']
    kick = np.empty(len(a.data), np.float32)
    a.data.foreach_get('value', kick)
    i = next((i for i in range(len(kick) // 3, len(kick)) if kick[i] >= 0.9), len(kick) // 2)
    sc.frame_set(int(chan.get('mx_start', sc.frame_start)) + i)     # on a kick: Pump a Few is pumping
    yield 0.5
    p0 = positions(o)
    layers.input_slot(pm, 'Share').value = 1.0          # (a slider writes the value; nothing else tags the object)
    layers.input_slot(pm, 'Push').value = 1.5
    yield 0.8
    p1 = positions(o)
    check('a knob moved: the viewport follows it (the slider watcher)', len(p0) != len(p1) or
          float(abs(p1 - p0).max()) > 1e-4)
    # ------------------------------------------------------------------ move and remove from their buttons
    names = [m.name for m in effects.fx_mods(o)]
    with bpy.context.temp_override(**ctx()):
        r1 = bpy.ops.mixxer.layer_fx_move('INVOKE_DEFAULT', True, mod=names[2], step=-1)
    yield 0.5
    order = [effects.kind_of(m) for m in effects.fx_mods(layers.layer_objects()[0])]
    with bpy.context.temp_override(**ctx()):
        r2 = bpy.ops.mixxer.layer_fx_remove('INVOKE_DEFAULT', True, mod=names[0])
    yield 0.5
    o = layers.layer_objects()[0]
    left = [effects.kind_of(m) for m in effects.fx_mods(o)]
    key('Z', x, y, oskey=True)
    yield 1.5
    back = [effects.kind_of(m) for m in effects.fx_mods(layers.layer_objects()[0])]
    check('move and remove from their buttons; Command-Z puts the removed one back',
          r1 == r2 == {'FINISHED'} and order == ['PUMP', 'ZOOM', 'PULSE'] and left == ['ZOOM', 'PULSE'] and
          back == ['PUMP', 'ZOOM', 'PULSE'], order, left, back)
    # ------------------------------------------------------------------ the panel, for the record
    for m in effects.fx_mods(layers.layer_objects()[0]):
        m.show_expanded = effects.kind_of(m) == 'PUMP'
    shots = []
    try:
        c = ctx('PROPERTIES')
        reg = next(r for r in c['area'].regions if r.type == 'WINDOW')
        px, py = reg.x + reg.width // 2, reg.y + reg.height // 2
        for k in range(30):                     # scroll down the music-note tab, a screenshot a step
            yield 0.4
            p = os.path.join(OUT, 'panel_%02d.png' % k)
            with bpy.context.temp_override(**ctx()):
                bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=1)
                bpy.ops.screen.screenshot(filepath=p)
            shots.append(p)
            ev('MOUSEMOVE', 'NOTHING', px, py)
            for _ in range(6):
                ev('WHEELDOWNMOUSE', 'PRESS', px, py)
    except Exception as e:
        log('panel pages', repr(e))
    log('panel pages', len(shots))
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.apply_look('INVOKE_DEFAULT', True, look='RIBBONS')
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
