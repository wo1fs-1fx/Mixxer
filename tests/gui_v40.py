"""v40 inside Mixxer (a test build), on a real song: a simulation preset baked the first time it is put on, the way the
user meets it - in the background, the status bar following it - and what comes after.

    Mixxer --enable-event-simulate --python gui_v40.py
    env: MX_TEST_OUT (folder), MX_TEST_FILES (a song), MX_TEST_CACHE (its song folder's parent, for the test),
         MX_FAV_FILE (a test favourites file: never yours), MX_SIM_CACHE (a fresh folder for the bakes: never yours)

Fill a Shape with Smoke from its button: Cycles, a bake running in a Blender of its own while the window stays live,
the status bar and Preset Settings saying so (with its progress), then the song's links, the smoke there and playing
in the viewport (frames a second logged). Bake Again bakes it again. Another preset takes it all away (EEVEE again);
put on again it needs no bake. A bake left behind (Dry Ice, then straight on to another preset) finishes without
touching the scene. Command-Z. Screenshots of each. Never saves the file. Results in v40_log.txt (PASS / FAIL)."""
import json
import os
import shutil
import time
import traceback

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_v40'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
CACHE = os.environ.get('MX_TEST_CACHE', '')
SIMC = os.environ.get('MX_SIM_CACHE', '')
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'v40_log.txt'), 'w')
S = {'pass': 0, 'fail': 0, 't0': time.time(), 'rate': 0.0}
DRAWN = {'sims': 0, 'err': []}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXV40GUI', *a, flush=True)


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


def redraw_all():
    for a in win().screen.areas:
        a.tag_redraw()
    try:
        with bpy.context.temp_override(**ctx()):
            bpy.ops.wm.redraw_timer(type='DRAW_WIN', iterations=1)
    except Exception:
        pass


def props_search(text):
    for a in win().screen.areas:
        if a.type == 'PROPERTIES':
            try:
                a.spaces.active.search_filter = text
            except Exception as e:
                log('search filter', repr(e))
            a.tag_redraw()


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
    sc = bpy.context.scene
    f0, t0 = sc.frame_current, time.time()
    with bpy.context.temp_override(**ctx()):
        bpy.ops.screen.animation_play()
    yield secs
    with bpy.context.temp_override(**ctx()):
        bpy.ops.screen.animation_cancel(restore_frame=False)
    S['rate'] = (bpy.context.scene.frame_current - f0) / max(time.time() - t0, 1e-3)


def apply(k):
    with bpy.context.temp_override(**ctx()):
        return bpy.ops.mixxer.apply_preset('INVOKE_DEFAULT', True, key=k)


def _watch():
    """Count the simulation settings' draws and keep their errors (a panel's error only reaches the console)."""
    from mixxer.viz import fxp_sims
    orig = fxp_sims.draw_settings

    def draw(L, sc):
        DRAWN['sims'] += 1
        try:
            return orig(L, sc)
        except Exception:
            DRAWN['err'].append(traceback.format_exc()[-400:])
            raise
    fxp_sims.draw_settings = draw


def amount(sc, frame):
    """The smoke there on a frame: the domain's density, summed."""
    import numpy as np
    from mixxer.viz import fxp_sims
    sc.frame_set(frame)
    doms = fxp_sims._domains(sc)
    if not doms:
        return -1.0
    o, md = doms[0]
    dg = bpy.context.evaluated_depsgraph_get()
    ev_ = o.evaluated_get(dg)
    ds = ev_.modifiers[md.name].domain_settings
    if ds.domain_type == 'GAS':
        return float(np.asarray(ds.density_grid[:], np.float64).sum())
    return float(len(ev_.data.vertices))


def wait_bake(k, limit, seen):
    from mixxer.viz import fxp_sims
    t = time.time()
    while fxp_sims.baking(k) and time.time() - t < limit:
        st = bpy.context.scene.mixxer
        seen['status'].add(st.status)
        seen['progress'] = max(seen['progress'], float(st.progress))
        if len(seen['status']) <= 2 and 'shot' not in seen:
            props_search('Preset Settings')
            redraw_all()
            seen['shot'] = shot('sim_baking')
        yield 0.5
    seen['secs'] = time.time() - t


def steps():
    yield 4.0
    from mixxer.viz import fxp_sims
    sc = bpy.context.scene
    log('window', win().width, win().height, 'sim cache', fxp_sims.cache_root())
    ok_dir = bool(SIMC) and os.path.realpath(fxp_sims.cache_root()) == os.path.realpath(SIMC) and '_work' in SIMC
    check('the bakes go to the test\'s own folder (MX_SIM_CACHE), never the user\'s', ok_dir, fxp_sims.cache_root())
    if not ok_dir:
        return                                  # (never bake into the user's own folder)
    if os.path.isdir(SIMC):
        shutil.rmtree(SIMC, ignore_errors=True)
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
    _watch()
    x, y = v3d_centre()
    key_a, sk = 'FXP_SIM_SMOKE_FILL', 'sim_smoke_fill'
    # ------------------------------------------------------------------ the first time: baked in the background
    t = time.time()
    r = apply(key_a)
    dt = time.time() - t
    yield 0.5
    sc = bpy.context.scene
    check('Fill a Shape with Smoke from its button in %.1f s, the window not held up by the bake (Cycles: %s)' % (
        dt, sc.render.engine), r == {'FINISHED'} and sc.get('mx_preset') == key_a and dt < 15.0 and
        sc.render.engine == 'CYCLES')
    check('its bake runs in a Blender of its own, the status bar says so (%r)' % sc.mixxer.status,
          fxp_sims.baking(sk) and 'Baking' in sc.mixxer.status and not fxp_sims.baked(sk))
    pt = getattr(bpy.types, 'MIXXER_PT_preset_adjust', None)
    try:
        with bpy.context.temp_override(**ctx('PROPERTIES')):
            shown = pt is not None and bool(pt.poll(bpy.context))
    except Exception as e:
        shown = False
        log('poll', repr(e))
    check('Preset Settings is there for it (the panel under the Presets)', shown)
    seen = {'status': set(), 'progress': 0.0}
    yield from wait_bake(sk, 240.0, seen)
    sc = bpy.context.scene
    redraw_all()
    yield 1.0
    st = fxp_sims.stamp(sk) or {}
    log('statuses seen', sorted(seen['status']), 'progress up to', seen['progress'])
    check('the bake finished in %.0f s (its stamp: %.1f s), its progress shown on the way (up to %.0f %%)' % (
        seen['secs'], st.get('secs', 0.0), 100 * seen['progress']), fxp_sims.baked(sk) and seen['progress'] > 0.2)
    check('Preset Settings showed it baking and drew with no error (%d times)' % DRAWN['sims'],
          DRAWN['sims'] > 0 and not DRAWN['err'], DRAWN['err'][:1])
    sim = json.loads(sc.get('mx_fxp_sim', '{}') or '{}')
    doms = fxp_sims._domains(sc)
    d0 = doms[0][1].domain_settings if doms else None
    check('then the song\'s links, made by themselves (status %r; every %s bars)' % (sc.mixxer.status,
                                                                                   sim.get('bars')),
          'baked in' in sc.mixxer.status and d0 is not None and sim.get('song_dir') and
          d0.cache_directory.startswith(sim['song_dir']) and os.path.exists(os.path.join(sim['song_dir'], '.ready')))
    pairs, bars = fxp_sims.mapping(sc, sk)
    later = next((f for f, s in pairs if s == fxp_sims.SIMS[sk]['shot'][0] + 60), pairs[0][0] + 60)
    v = amount(sc, later)
    props_search('')
    redraw_all()
    yield 1.0
    shot('sim_baked')
    check('the smoke is there (density %.0f on frame %d, 60 frames into the shot)' % (v, later), v > 1.0)
    sc.frame_set(later)
    yield from play(3.0)
    shot('sim_playing')
    log('Fill a Shape with Smoke plays at %.1f frames a second in the viewport (Cycles)' % S['rate'])
    check('it plays in the viewport (%.1f frames a second, Cycles)' % S['rate'], S['rate'] > 0.5)
    # ------------------------------------------------------------------ Bake Again
    m0 = os.path.getmtime(fxp_sims.stamp_path(sk))
    with bpy.context.temp_override(**ctx()):
        r = bpy.ops.mixxer.fxp_sim_bake()
    yield 0.5
    check('Bake Again starts a bake (%s)' % r, r == {'FINISHED'} and fxp_sims.baking(sk))
    seen2 = {'status': set(), 'progress': 0.0, 'shot': True}
    yield from wait_bake(sk, 240.0, seen2)
    yield 1.0
    sc = bpy.context.scene
    v2 = amount(sc, later)
    check('baked again in %.0f s, the smoke there again (density %.0f; the same as before: %s)' % (
        seen2['secs'], v2, abs(v2 - v) <= 1e-3 * max(1.0, v)),
        fxp_sims.baked(sk) and os.path.getmtime(fxp_sims.stamp_path(sk)) > m0 and v2 > 1.0)
    # ------------------------------------------------------------------ another preset, then this one again
    r = apply('FXP_CIRCUIT')
    yield 1.0
    sc = bpy.context.scene
    check('another preset takes it away: EEVEE again, no fluid, no song links on the scene (%s)' % sc.render.engine,
          r == {'FINISHED'} and sc.render.engine != 'CYCLES' and not fxp_sims._domains(sc) and
          'mx_fxp_sim' not in sc.keys())
    t = time.time()
    r = apply(key_a)
    yield 0.5
    sc = bpy.context.scene
    check('put on again, no bake: the song\'s links at once (%.1f s)' % (time.time() - t),
          r == {'FINISHED'} and not fxp_sims.baking(sk) and fxp_sims._domains(sc) and
          bool(json.loads(sc.get('mx_fxp_sim', '{}') or '{}').get('song_dir')))
    # ------------------------------------------------------------------ a bake left behind
    r = apply('FXP_SIM_DRY_ICE')
    yield 0.5
    left = fxp_sims.baking('sim_dry_ice')
    r2 = apply('FXP_CIRCUIT')
    yield 0.5
    seen3 = {'status': set(), 'progress': 0.0, 'shot': True}
    yield from wait_bake('sim_dry_ice', 240.0, seen3)
    yield 1.0
    sc = bpy.context.scene
    check('a bake left behind (Dry Ice, then straight on to Circuit Pulse) finishes in %.0f s without touching the '
          'scene (%r)' % (seen3['secs'], sc.mixxer.status),
          left and r2 == {'FINISHED'} and fxp_sims.baked('sim_dry_ice') and sc.get('mx_preset') == 'FXP_CIRCUIT' and
          not fxp_sims._domains(sc) and sc.render.engine != 'CYCLES')
    shot('after_left_behind')
    # ------------------------------------------------------------------ Cancel, under the progress bar
    r = apply('FXP_SIM_STEAM')
    yield 2.0
    sc = bpy.context.scene
    was = fxp_sims.baking('sim_steam') and sc.mixxer.busy
    props_search('')
    redraw_all()
    yield 0.5
    shot('steam_baking')
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.cancel()
    yield 1.0
    sc = bpy.context.scene
    check('Cancel under the progress bar stops the bake (%r)' % sc.mixxer.status,
          was and not fxp_sims.baking('sim_steam') and not fxp_sims.baked('sim_steam') and not sc.mixxer.busy and
          'stopped' in sc.mixxer.status)
    r = apply('FXP_CIRCUIT')
    yield 1.0
    # ------------------------------------------------------------------ Command-Z
    r = apply(key_a)
    yield 1.0
    key('Z', x, y, oskey=True)
    yield 2.0
    sc = bpy.context.scene
    check('Command-Z: the preset before it is back (%s, %s)' % (sc.get('mx_preset'), sc.render.engine),
          sc.get('mx_preset') == 'FXP_CIRCUIT' and sc.render.engine != 'CYCLES')
    yield 0.5


def finish(stopped=False):
    log('RESULT pass %d fail %d%s (%.0f s)' % (S['pass'], S['fail'], ' (stopped)' if stopped else '',
                                              time.time() - S['t0']))
    json.dump({'pass': S['pass'], 'fail': S['fail'], 'rate': S['rate']},
              open(os.path.join(OUT, 'result.json'), 'w'))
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
