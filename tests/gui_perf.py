"""Playback speed probe, run inside Mixxer.app like gui_v3_test.py:

    Mixxer --enable-event-simulate --python gui_perf.py
    env: MX_TEST_OUT (folder), MX_TEST_FILES (an audio file), MX_TEST_CACHE (its song folder for the test)

Imports the song, then plays 4 s in several setups (Mixxer / Studio workspace, viewport compositor on / off, Visual
FX, Audio FX, timers off, light blocks, BPM Cameras) and logs for each: frames processed per second, 3D view and Studio redraws per second, and
the milliseconds Mixxer's Python spends drawing each Studio view, in timers and in frame handlers. The sound is
played at volume 0."""
import json
import os
import time
import traceback

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_perf'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
CACHE = os.environ.get('MX_TEST_CACHE', '')      # (the song's folder for the test: never ~/Music/Mixxer)
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'perf_log.txt'), 'w')
S = {'i': 0, 'ts': time.time(), 't0': time.time(), 'res': [], 'data': {}}
P = {}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXPERF', *a, flush=True)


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
            bpy.ops.screen.screenshot(filepath=os.path.join(OUT, name + '.png'))
    except Exception as e:
        log('shot failed', name, repr(e))


def reset():
    P.clear()
    P.update(frames=0, v3d=0, scope_n={}, scope_ms={}, overlay_ms=0.0, overlay_n=0, timer_ms={}, timer_n={},
             handler_ms={}, t=time.time(), f=bpy.context.scene.frame_current)


# ------------------------------------------------------------------------------------ instrumentation
def _acc(d, k, v):
    d[k] = d.get(k, 0) + v


def instrument():
    from mixxer import audioview, fx, ui as mui, vfx
    # the Studio views
    for h in list(audioview._HANDLES):
        bpy.types.SpaceNodeEditor.draw_handler_remove(h, 'WINDOW')
    audioview._HANDLES.clear()
    orig = audioview.draw_callback

    def scope_draw():
        t = time.perf_counter()
        try:
            orig()
        finally:
            sp = bpy.context.space_data
            m = getattr(getattr(sp, 'node_tree', None), 'mx_mode', '?')
            if P:
                _acc(P['scope_ms'], m, (time.perf_counter() - t) * 1000.0)
                _acc(P['scope_n'], m, 1)
    audioview._HANDLES.append(bpy.types.SpaceNodeEditor.draw_handler_add(scope_draw, (), 'WINDOW', 'POST_PIXEL'))
    # the 3D view overlay
    if getattr(mui, '_HANDLE', None) is not None:
        bpy.types.SpaceView3D.draw_handler_remove(mui._HANDLE, 'WINDOW')
        o2 = mui._draw_overlay

        def overlay():
            t = time.perf_counter()
            try:
                o2()
            finally:
                if P:
                    P['overlay_ms'] += (time.perf_counter() - t) * 1000.0
                    P['overlay_n'] += 1
        mui._HANDLE = bpy.types.SpaceView3D.draw_handler_add(overlay, (), 'WINDOW', 'POST_PIXEL')

    def v3d_count():
        if P:
            P['v3d'] += 1
    S['data']['v3d_h'] = bpy.types.SpaceView3D.draw_handler_add(v3d_count, (), 'WINDOW', 'POST_PIXEL')

    # frame handlers
    for name in ('frame_change_pre', 'frame_change_post'):
        lst = getattr(bpy.app.handlers, name)
        for i, fn in enumerate(list(lst)):
            def wrap(*a, _fn=fn, _k='%s:%s' % (name[13:], getattr(fn, '__module__', '?') + '.' +
                                               getattr(fn, '__name__', '?'))):
                t = time.perf_counter()
                try:
                    return _fn(*a)
                finally:
                    if P:
                        _acc(P['handler_ms'], _k, (time.perf_counter() - t) * 1000.0)
            lst[i] = bpy.app.handlers.persistent(wrap)

    @bpy.app.handlers.persistent
    def count(*a):
        if P:
            P['frames'] += 1
    bpy.app.handlers.frame_change_post.append(count)

    # timers
    from mixxer import workspace, watch, jobs
    for mod, nm in ((fx, '_tick'), (fx, '_poll'), (vfx, '_resync_timer'), (watch, '_tick'), (jobs, '_poll')):
        fn = getattr(mod, nm, None)
        if fn is None:
            continue
        key = mod.__name__.split('.')[-1] + '.' + nm

        def tw(_fn=fn, _k=key):
            t = time.perf_counter()
            try:
                return _fn()
            finally:
                if P:
                    _acc(P['timer_ms'], _k, (time.perf_counter() - t) * 1000.0)
                    _acc(P['timer_n'], _k, 1)
        tw.__name__ = nm
        if bpy.app.timers.is_registered(fn):
            bpy.app.timers.unregister(fn)
            bpy.app.timers.register(tw, first_interval=0.1, persistent=True)
            S['data'].setdefault('timers', {})[key] = (fn, tw)
    log('instrumented: timers', sorted(S['data'].get('timers', {})), 'handlers',
        [getattr(f, '__name__', '?') for f in bpy.app.handlers.frame_change_post])


def timers_off():
    for k, (fn, tw) in S['data'].get('timers', {}).items():
        if k in ('fx._tick', 'vfx._resync_timer') and bpy.app.timers.is_registered(tw):
            bpy.app.timers.unregister(tw)


def timers_on():
    for k, (fn, tw) in S['data'].get('timers', {}).items():
        if k in ('fx._tick', 'vfx._resync_timer') and not bpy.app.timers.is_registered(tw):
            bpy.app.timers.register(tw, first_interval=0.1, persistent=True)


def play(on=True):
    c = ctx('NODE_EDITOR') if any(a.type == 'NODE_EDITOR' for a in win().screen.areas) else ctx('VIEW_3D')
    with bpy.context.temp_override(**c):
        if on:
            bpy.ops.screen.animation_play()
        else:
            bpy.ops.screen.animation_cancel(restore_frame=False)


def set_comp(mode):
    for a in win().screen.areas:
        if a.type == 'VIEW_3D':
            a.spaces.active.shading.use_compositor = mode


def comp_modes():
    return [a.spaces.active.shading.use_compositor for a in win().screen.areas if a.type == 'VIEW_3D']


def v3d_sizes():
    return [(a.width, a.height) for a in win().screen.areas if a.type == 'VIEW_3D']


def drop_frame():
    from mixxer import bake
    info = bake.song(bpy.context.scene) or {}
    fps = info.get('fps', 24)
    for s in info.get('sections', []):
        if s.get('label') == 'Drop':
            return bpy.context.scene.frame_start + int((s['start'] + 4.0) * fps)
    return bpy.context.scene.frame_start + int(60 * fps)


def fx_idle():
    from mixxer import fx
    sc = bpy.context.scene
    return not fx.busy() and fx.last(sc).get('sig') == fx.signature(fx.desired(sc))


# ------------------------------------------------------------------------------------ phases
def go_workspace(name):
    w = win()
    if name == 'Studio':
        with bpy.context.temp_override(**ctx()):
            bpy.ops.mixxer.open_studio()
    else:
        w.workspace = bpy.data.workspaces[name]


def mixer_ctx():
    for a in win().screen.areas:
        t = getattr(a.spaces.active, 'node_tree', None) if a.type == 'NODE_EDITOR' else None
        if t is not None and getattr(t, 'mx_mode', '') == 'MIXER':
            return dict(window=win(), screen=win().screen, area=a,
                        region=next(r for r in a.regions if r.type == 'WINDOW'))
    return ctx()


def add_vfx():
    with bpy.context.temp_override(**mixer_ctx()):
        r = [bpy.ops.mixxer.vfx_add(vtype='rgb_split', lane='drums'),
             bpy.ops.mixxer.vfx_add(vtype='zoom_punch', lane='drums'),
             bpy.ops.mixxer.vfx_add(vtype='strobe', lane='song')]
    log('vfx_add', r)


def add_afx():
    with bpy.context.temp_override(**mixer_ctx()):
        r = bpy.ops.mixxer.afx_add(ptype='autofilter', lane='drums', index=0)
    from mixxer import logicfx
    logicfx.close_window()
    log('afx_add', r)


def add_sfx():
    with bpy.context.temp_override(**mixer_ctx()):
        r = [bpy.ops.mixxer.sfx_add(stype='riser', where='DROPS'), bpy.ops.mixxer.sfx_add(stype='impact', where='DROPS')]
    log('sfx_add', r)


PHASES = [
    ('mixxer_default', lambda: go_workspace('Mixxer')),
    ('mixxer_comp_on', lambda: set_comp('ALWAYS')),
    ('mixxer_comp_off', lambda: set_comp('DISABLED')),
    ('studio_default', lambda: go_workspace('Studio')),
    ('studio_comp_off', lambda: set_comp('DISABLED')),
    ('studio_comp_on', lambda: set_comp('ALWAYS')),
    ('studio_vfx', add_vfx),
    ('studio_vfx_comp_off', lambda: set_comp('DISABLED')),
    ('studio_vfx_timers_off', lambda: (set_comp('ALWAYS'), timers_off())),
    ('studio_vfx_afx_sfx', lambda: (timers_on(), add_afx(), add_sfx())),
    ('studio_all_comp_off', lambda: set_comp('DISABLED')),
    ('mixxer_all', lambda: (go_workspace('Mixxer'), set_comp('ALWAYS'))),
    ('mixxer_all_comp_off', lambda: set_comp('DISABLED')),
    # v19: the Lights track (the same setup with and without light blocks round the drop; the big view with the
    # viewport compositor on too)
    ('studio_before_lights', lambda: go_workspace('Studio')),
    ('studio_lights', lambda: add_lights()),
    ('mixxer_lights', lambda: go_workspace('Mixxer')),
    ('mixxer_lights_comp_on', lambda: set_comp('ALWAYS')),
    # v20: BPM Cameras (Auto Shots with BPM Cameras on the whole song: their keys, the camera tracks' cut and hit
    # ticks)
    ('studio_bpm', lambda: add_bpm()),
    ('mixxer_bpm', lambda: go_workspace('Mixxer')),
    ('mixxer_bpm_blur_off', lambda: blur(False)),
    ('studio_bpm_blur_off', lambda: go_workspace('Studio')),
    ('studio_bpm_blur_on', lambda: blur(True)),
    # the same with the Machine Shots (Auto Shots as before), then the BPM Cameras again and from further away
    ('studio_machine', lambda: add_auto('MACHINE')),
    ('mixxer_machine', lambda: go_workspace('Mixxer')),
    ('mixxer_bpm_again', lambda: add_auto('BPM')),
    ('mixxer_bpm_far', lambda: distance(2.0)),
    # what costs the frames: the cameras' own beat lights' shadows, the lights themselves, the camera?
    ('mixxer_bpm_no_beat_shadows', lambda: (distance(1.0), beat_shadows(False))),
    ('mixxer_bpm_no_lights', lambda: (beat_shadows(True), add_auto('BPM', lights=False))),
    ('mixxer_machine_no_lights', lambda: add_auto('MACHINE', lights=False)),
    ('mixxer_machine_bpm_lights', lambda: copy_lights()),
]
BPM_LIGHTS = {}


def beat_shadows(on):
    """The cameras' own beat lights' shadows on or off (a test of what they cost while playing)."""
    n = 0
    for o in bpy.data.objects:
        if o.type == 'LIGHT' and o.name.startswith('L_Beat_') and o.data.use_shadow != on:
            o.data.use_shadow = on
            n += 1
    log('beat light shadows', on, n)


def copy_lights():
    """The beat lights Auto Shots gave the BPM Cameras, on the Machine Shots of the same stretches."""
    from mixxer import sectioncams as SCM
    sc = bpy.context.scene
    g0 = SCM._GUARD['on']
    SCM._GUARD['on'] = True
    n = 0
    try:
        for it in sc.mixxer_shots.blocks:
            k = (round(it.b0, 3), round(it.b1, 3))
            if k in BPM_LIGHTS:
                it.lights, it.trigger, it.power = BPM_LIGHTS[k][0], BPM_LIGHTS[k][1], BPM_LIGHTS[k][2]
                it.color = BPM_LIGHTS[k][3]
                n += 1
    finally:
        SCM._GUARD['on'] = g0
    SCM.apply(sc)
    log('copied the BPM Cameras\' beat lights onto %d Machine Shots' % n)


def played_info():
    """The cameras on through the stretch that plays, their beat lights, and how many beat lights are lit a frame."""
    from mixxer import sectioncams as SCM, transport
    sc = bpy.context.scene
    fa = drop_frame()
    fb = fa + int(4.0 * transport.fps(sc))
    G = SCM.grid(sc)
    cams = []
    for it in sc.mixxer_shots.blocks:
        F0 = transport.frame_at(sc, float(G.time_at_bar(float(it.b0))))
        F1 = transport.frame_at(sc, float(G.time_at_bar(float(it.b1)))) - 1
        if F1 >= fa and F0 <= fb:
            cams.append([it.bpmcam or it.shot or ('drum' if it.drum else 'empty' if it.empty else '-'), it.lights,
                         it.trigger, round(it.b0, 2), round(it.b1, 2)])
    from mixxer import bake
    lit = []
    objs = [o for o in bpy.data.objects if o.type == 'LIGHT' and o.name.startswith('L_Beat_')]
    fcs = []
    for o in objs:
        if o.animation_data is not None and o.animation_data.action is not None:
            fc = next((c for c in bake._fcurves(o) if c.data_path == '["mx_lev"]'), None)
            if fc is not None:
                fcs.append(fc)
    for f in range(fa, fb + 1):
        lit.append(sum(1 for fc in fcs if fc.evaluate(f) > 0.03))
    return dict(window=[fa, fb], cameras=cams, beat_lights=len(objs),
                lit_mean=round(sum(lit) / max(len(lit), 1), 1), lit_max=max(lit) if lit else 0,
                shadows=sum(1 for o in objs if o.data.use_shadow))


def add_auto(kind, lights=True):
    """Auto Shots on the whole song with Machine Shots or BPM Cameras (the Machine Shots recorded first); lights
    False: no beat lights under them (the cameras' own beat lights off)."""
    from mixxer import sectioncams as SCM
    sc = bpy.context.scene
    sc.mixxer_shots.distance = 1.0
    t0 = time.time()
    SCM.auto_fill(sc, overwrite=True, kind=kind, lights=lights)
    if not lights:
        g0 = SCM._GUARD['on']
        SCM._GUARD['on'] = True
        try:
            for it in sc.mixxer_shots.blocks:
                it.lights = 'OFF'
        finally:
            SCM._GUARD['on'] = g0
        SCM.apply(sc)
    lit = {}
    for it in sc.mixxer_shots.blocks:
        lit[it.lights] = lit.get(it.lights, 0) + 1
        if kind == 'BPM' and lights:
            BPM_LIGHTS[(round(it.b0, 3), round(it.b1, 3))] = (it.lights, it.trigger, it.power, tuple(it.color))
    log('auto shots %s: %d cameras in %.2f s, beat lights %s' % (kind, len(sc.mixxer_shots.blocks), time.time() - t0,
                                                                 lit))


def distance(d):
    sc = bpy.context.scene
    sc.mixxer_shots.distance = d
    log('distance', d)


def blur(on):
    """The section cameras' Motion Blur switch (on while they run; off: as it was)."""
    sc = bpy.context.scene
    sc.mixxer_shots.motion_blur = on
    log('motion blur', sc.render.use_motion_blur, sc.render.motion_blur_shutter, getattr(sc.eevee, 'motion_blur_steps',
                                                                                         None))


def add_bpm():
    """Auto Shots with BPM Cameras on the whole song (a BPM camera on every stretch), in the Studio."""
    from mixxer import sectioncams as SCM
    sc = bpy.context.scene
    go_workspace('Studio')
    t0 = time.time()
    SCM.auto_fill(sc, overwrite=True, kind='BPM')
    nb = sum(1 for it in sc.mixxer_shots.blocks if SCM.is_bpm(it))
    log('bpm cameras: %d keyed in %.2f s' % (nb, time.time() - t0))


def add_lights():
    """The drum kit, Kick & Snare and Phrase Flash on three light lines over the stretch that plays."""
    from mixxer import transport
    from mixxer.lights import blocks as LB, build, presets
    sc = bpy.context.scene
    f = drop_frame()
    B = float(int(transport.bar_position(sc, (f - transport.start_frame(sc)) / transport.fps(sc))))
    build.HOLD['on'] = True
    try:
        for pid, a, e in (('D9', B - 2, B + 10), ('D4', B - 2, B + 10), ('L19', B, B + 8)):
            LB.add_block(sc, a, e, presets.fields_for(pid) or {'code': pid, 'preset': '', 'trigger': 'OWN'})
    finally:
        build.HOLD['on'] = False
    t0 = time.time()
    n = build.apply(sc)
    log('lights: %d blocks keyed in %.2f s' % (n, time.time() - t0))


def report(name):
    sc = bpy.context.scene
    dt = max(time.time() - P['t'], 1e-3)
    fd = sc.frame_current - P['f']
    r = {'phase': name, 'secs': round(dt, 2), 'frame_advance_per_s': round(fd / dt, 1),
         'frames_processed_per_s': round(P['frames'] / dt, 1), 'v3d_draws_per_s': round(P['v3d'] / dt, 1),
         'comp': comp_modes(), 'v3d_size': v3d_sizes(), 'workspace': win().workspace.name,
         'scope_draws_per_s': {k: round(v / dt, 1) for k, v in P['scope_n'].items()},
         'scope_ms_per_draw': {k: round(P['scope_ms'][k] / max(P['scope_n'][k], 1), 2) for k in P['scope_n']},
         'scope_ms_per_s': round(sum(P['scope_ms'].values()) / dt, 1),
         'overlay_ms_per_draw': round(P['overlay_ms'] / max(P['overlay_n'], 1), 2),
         'timer_ms_per_s': {k: round(v / dt, 1) for k, v in P['timer_ms'].items()},
         'timer_ms_per_call': {k: round(P['timer_ms'][k] / max(P['timer_n'][k], 1), 2) for k in P['timer_ms']},
         'handler_ms_per_frame': {k: round(v / max(P['frames'], 1), 2) for k, v in P['handler_ms'].items()},
         'sync': sc.sync_mode}
    S['res'].append(r)
    log('PHASE', json.dumps(r))


# ------------------------------------------------------------------------------------ the state machine
def steps():
    yield 4.0
    w = win()
    log('window', w.width, w.height, 'ui scale', bpy.context.preferences.system.ui_scale)
    if CACHE:
        os.makedirs(CACHE, exist_ok=True)
        bpy.context.scene.mixxer.cache_dir = CACHE
    with bpy.context.temp_override(**ctx()):
        r = bpy.ops.mixxer.import_audio('EXEC_DEFAULT', filepath=FILES[0])
    log('import', r)
    yield 2.0
    while bpy.context.scene.mixxer.busy and time.time() - S['t0'] < 600:
        yield 1.0
    sc = bpy.context.scene
    log('imported |', sc.mixxer.status)
    sc.audio_volume = 0.0
    instrument()
    yield 1.0
    for name, setup in PHASES:
        try:
            setup()
        except Exception:
            log('setup failed', name, traceback.format_exc())
        yield 1.5
        if name.startswith('studio_vfx_afx'):
            t0 = time.time()
            while not fx_idle() and time.time() - t0 < 120:
                yield 0.5
            log('fx idle after %.1f s' % (time.time() - t0))
        if name == 'studio_machine':                 # (the shots are recorded in a background Blender first)
            from mixxer.shots import sampler
            t0 = time.time()
            while (sampler.running() or sampler.WAITING) and time.time() - t0 < 300:
                yield 0.5
            yield 3.0
            log('shots recorded after %.1f s' % (time.time() - t0))
        if name.startswith(('studio_bpm', 'mixxer_bpm', 'studio_machine', 'mixxer_machine')):
            try:
                log('played', name, json.dumps(played_info()))
            except Exception:
                log('played info failed', traceback.format_exc())
        sc.frame_set(drop_frame())
        yield 0.5
        reset()
        play(True)
        yield 4.0
        play(False)
        report(name)
        shot('perf_' + name)
        yield 0.5
    json.dump(S['res'], open(os.path.join(OUT, 'perf.json'), 'w'), indent=1)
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
        LOG.close()
        return None


bpy.app.timers.register(tick, first_interval=1.0)
