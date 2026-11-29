"""How the Studio's Tracks view feels, measured inside Mixxer.app (a probe, not a test):

    Mixxer --enable-event-simulate --python gui_studio_probe.py
    env: MX_TEST_OUT (folder), MX_TEST_FILES (a song), MX_TEST_CACHE (a copy of its analysed folder: an instant drop),
         MX_PROBE_SHOTS=1 (Auto Shots first, so the Camera track has blocks)

Imports the song and opens the Studio, then measures:
  draw        milliseconds per redraw of the Tracks view at 8 bars, 32 bars and the whole song (and the Mixer, the
              control bar), with a cProfile of the whole-song redraws (the 25 slowest functions)
  scrub       milliseconds a frame change takes (what a sideways swipe costs on every event), at the drop
  swipes      simulated two-finger swipes (sideways, up / down, Shift) and wheel steps: how long the event queue takes
              to swallow 40 of them, and how many redraws that made
Writes probe.json and screenshots next to it. Never saves anything."""
import cProfile
import io
import json
import os
import pstats
import time
import traceback

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_studio_probe'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
CACHE = os.environ.get('MX_TEST_CACHE', '')
SHOTS = os.environ.get('MX_PROBE_SHOTS', '1') == '1'
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'probe_log.txt'), 'w')
R = {'draw': {}, 'scrub': {}, 'swipes': {}, 'profile': {}}
P = {'on': False, 'ms': [], 'prof': None}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXPROBE', *a, flush=True)


def win():
    return bpy.context.window_manager.windows[0]


def ctx(area_type='VIEW_3D'):
    w = win()
    area = next((a for a in w.screen.areas if a.type == area_type), None) or \
        max(w.screen.areas, key=lambda a: a.width * a.height)
    region = next((r for r in area.regions if r.type == 'WINDOW'), area.regions[0])
    return {'window': w, 'screen': w.screen, 'area': area, 'region': region}


def scope(mode):
    for a in win().screen.areas:
        t = getattr(a.spaces.active, 'node_tree', None) if a.type == 'NODE_EDITOR' else None
        if t is not None and getattr(t, 'bl_idname', '') == 'MixxerScopeTree' and t.mx_mode == mode:
            return a
    return None


def region_of(a):
    return next(r for r in a.regions if r.type == 'WINDOW')


def shot(name):
    try:
        with bpy.context.temp_override(**ctx()):
            bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=1)
            bpy.ops.screen.screenshot(filepath=os.path.join(OUT, name + '.png'))
    except Exception as e:
        log('shot failed', name, repr(e))


def instrument():
    from mixxer import audioview
    for h in list(audioview._HANDLES):
        bpy.types.SpaceNodeEditor.draw_handler_remove(h, 'WINDOW')
    audioview._HANDLES.clear()
    orig = audioview.draw_callback

    def timed():
        if not P['on']:
            return orig()
        t = time.perf_counter()
        pr = P['prof']
        if pr is not None:
            pr.enable()
        try:
            orig()
        finally:
            if pr is not None:
                pr.disable()
            sp = bpy.context.space_data
            m = getattr(getattr(sp, 'node_tree', None), 'mx_mode', '?')
            P['ms'].append((m, (time.perf_counter() - t) * 1000.0))
    audioview._HANDLES.append(bpy.types.SpaceNodeEditor.draw_handler_add(timed, (), 'WINDOW', 'POST_PIXEL'))


def redraws(area, n=12):
    """n redraws of one area, timed by mode -> mean / max ms for the area's own mode."""
    P['ms'] = []
    P['on'] = True
    r = region_of(area)
    with bpy.context.temp_override(window=win(), screen=win().screen, area=area, region=r):
        bpy.ops.wm.redraw_timer(type='DRAW', iterations=n)
    P['on'] = False
    mode = area.spaces.active.node_tree.mx_mode
    ms = [m for k, m in P['ms'] if k == mode]
    return {'n': len(ms), 'mean': round(sum(ms) / max(len(ms), 1), 2), 'max': round(max(ms or [0]), 2)}


def set_span(area, bars=None, song=False):
    from mixxer import audioview as av, bake
    D = av.song_data(bpy.context.scene)
    t = area.spaces.active.node_tree
    v = av.view_state(area.as_pointer(), t, D)
    if song:
        v['t0'], v['span'] = -0.02 * D.dur, D.dur * 1.04
    else:
        v['span'] = bars * D.bar_len
        v['t0'] = max(0.0, av._now(bpy.context.scene, D) - 0.25 * v['span'])
    av.clamp_view(v, D)
    area.tag_redraw()


def ev(t, v, x, y, **kw):
    win().event_simulate(t, v, x=x, y=y, **kw)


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
    t0 = time.time()
    while bpy.context.scene.mixxer.busy and time.time() - t0 < 900:
        yield 1.0
    sc = bpy.context.scene
    sc.audio_volume = 0.0
    log('imported |', sc.mixxer.status)
    if SHOTS:
        from mixxer.shots import sampler
        with bpy.context.temp_override(**ctx()):
            bpy.ops.mixxer.shots_auto()
        yield 1.0
        t1 = time.time()
        while (sampler.running() or sampler.WAITING) and time.time() - t1 < 300:
            yield 0.5
        log('auto shots', [(round(it.b0, 1), it.shot) for it in sc.mixxer_shots.blocks])
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.open_studio()
    yield 3.0
    instrument()
    from mixxer import bake, transport
    secs = (bake.song_cached(sc) or {}).get('sections') or []
    drop = next((s for s in secs if s['label'] == 'Drop'), secs[len(secs) // 2] if secs else {'start': 30.0})
    f_drop = transport.frame_at(sc, drop['start'] + 4.0)
    sc.frame_set(f_drop)
    yield 1.0
    ta = scope('TRACKS')
    log('areas', [(a.type, getattr(getattr(a.spaces.active, 'node_tree', None), 'mx_mode', ''), a.width, a.height)
                  for a in win().screen.areas])
    # ---------------------------------------------------------------- redraw cost
    for name, kw in (('8_bars', {'bars': 8}), ('32_bars', {'bars': 32}), ('song', {'song': True})):
        set_span(ta, **kw)
        yield 0.5
        R['draw']['tracks_' + name] = redraws(ta)
        shot('probe_tracks_' + name)
        log('draw tracks', name, R['draw']['tracks_' + name])
    for mode in ('MIXER', 'CONTROL'):
        a = scope(mode)
        if a is not None:
            R['draw'][mode.lower()] = redraws(a)
            log('draw', mode, R['draw'][mode.lower()])
    # a profile of the whole-song redraws
    set_span(ta, song=True)
    yield 0.3
    P['prof'] = cProfile.Profile()
    redraws(ta, 10)
    s = io.StringIO()
    pstats.Stats(P['prof'], stream=s).sort_stats('cumulative').print_stats(30)
    P['prof'] = None
    R['profile']['song'] = s.getvalue()[-6000:]
    set_span(ta, bars=8)
    yield 0.3
    P['prof'] = cProfile.Profile()
    redraws(ta, 10)
    s = io.StringIO()
    pstats.Stats(P['prof'], stream=s).sort_stats('tottime').print_stats(25)
    P['prof'] = None
    R['profile']['8_bars'] = s.getvalue()[-6000:]
    # ---------------------------------------------------------------- the scrub cost (a frame change)
    ms = []
    for k in range(20):
        t = time.perf_counter()
        sc.frame_set(f_drop + k)
        ms.append((time.perf_counter() - t) * 1000.0)
    R['scrub']['frame_set_ms'] = {'mean': round(sum(ms) / len(ms), 2), 'max': round(max(ms), 2)}
    log('frame change', R['scrub'])
    sc.frame_set(f_drop)
    yield 0.5
    # ---------------------------------------------------------------- simulated swipes
    r = region_of(ta)
    x, y = r.x + r.width // 2, r.y + r.height // 3
    ev('MOUSEMOVE', 'NOTHING', x, y)
    yield 0.3
    for name, gen in (('sideways', lambda k: dict(dx=-6, dy=0)), ('updown', lambda k: dict(dx=0, dy=5)),
                      ('shift_sideways', lambda k: dict(dx=-6, dy=0, shift=True))):
        P['ms'] = []
        P['on'] = True
        f0 = sc.frame_current
        t = time.perf_counter()
        cx, cy = x, y
        for k in range(40):
            g = gen(k)
            cx += g['dx']
            cy += g['dy']
            ev('TRACKPADPAN', 'NOTHING', cx, cy, shift=g.get('shift', False))
        yield 0.05
        t_q = time.perf_counter()
        while time.perf_counter() - t_q < 8.0:                # until the queue is empty: a short idle tick
            yield 0.05
            break
        el = (time.perf_counter() - t) * 1000.0
        P['on'] = False
        draws = [m for k2, m in P['ms'] if k2 == 'TRACKS']
        R['swipes'][name] = {'events': 40, 'elapsed_ms': round(el, 1), 'tracks_redraws': len(draws),
                             'draw_ms_mean': round(sum(draws) / max(len(draws), 1), 2),
                             'frames_moved': sc.frame_current - f0}
        log('swipe', name, R['swipes'][name])
        sc.frame_set(f_drop)
        ev('MOUSEMOVE', 'NOTHING', x, y)
        yield 0.5
    P['ms'] = []
    P['on'] = True
    t = time.perf_counter()
    for k in range(20):
        ev('WHEELDOWNMOUSE', 'PRESS', x, y)
    yield 0.05
    el = (time.perf_counter() - t) * 1000.0
    P['on'] = False
    draws = [m for k2, m in P['ms'] if k2 == 'TRACKS']
    R['swipes']['wheel'] = {'events': 20, 'elapsed_ms': round(el, 1), 'tracks_redraws': len(draws),
                            'draw_ms_mean': round(sum(draws) / max(len(draws), 1), 2)}
    log('wheel', R['swipes']['wheel'])
    shot('probe_end')
    json.dump(R, open(os.path.join(OUT, 'probe.json'), 'w'), indent=1)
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
        try:
            json.dump(R, open(os.path.join(OUT, 'probe.json'), 'w'), indent=1)
            LOG.close()
            with bpy.context.temp_override(**ctx()):
                bpy.ops.wm.quit_blender()
        except Exception:
            pass
        return None


bpy.app.timers.register(tick, first_interval=1.0)
