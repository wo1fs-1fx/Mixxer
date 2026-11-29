"""Make a demo project the way you would, inside Mixxer.app (simulated, no clicks needed):

    Mixxer --enable-event-simulate --python tool_demo_make.py
    env: MX_DEMO_SONG (the song), MX_DEMO_CACHE (its analysis folder root, kept out of ~/Music/Mixxer),
         MX_DEMO_BLEND (the .blend to save), MX_DEMO_LOOK / MX_DEMO_ENV / MX_DEMO_ACCENT (keys; 'SUGGEST': Suggest
         Look's best match, when CLAP is installed), MX_DEMO_LOG (a log file)

Drops the song (split, analysed, the stage and a Look built, Feel-based timing on for a song Mixxer never saw),
applies the Look / set / accent, Auto Shots with beat lights (recorded right away), then saves the project and quits.
Nothing renders here: the render is a separate background Blender with no add-on (no Python at render time)."""
import json
import os
import time
import traceback

import bpy

SONG = os.environ.get('MX_DEMO_SONG', '')
CACHE = os.environ.get('MX_DEMO_CACHE', '')
BLEND = os.environ.get('MX_DEMO_BLEND', '')
LOOK = os.environ.get('MX_DEMO_LOOK', 'SUGGEST')
ENV = os.environ.get('MX_DEMO_ENV', 'SUGGEST')
ACCENT = os.environ.get('MX_DEMO_ACCENT', 'SUGGEST')
LOGP = os.environ.get('MX_DEMO_LOG', os.path.join(os.path.dirname(BLEND or '.'), 'demo_log.txt'))
os.makedirs(os.path.dirname(LOGP), exist_ok=True)
LOG = open(LOGP, 'w')
T0 = time.time()


def log(*a):
    LOG.write('[%6.1f] ' % (time.time() - T0) + ' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXDEMO', *a, flush=True)


def win():
    return bpy.context.window_manager.windows[0]


def ctx(area_type='VIEW_3D'):
    w = win()
    area = next((a for a in w.screen.areas if a.type == area_type), None) or \
        max(w.screen.areas, key=lambda a: a.width * a.height)
    region = next((r for r in area.regions if r.type == 'WINDOW'), area.regions[0])
    return {'window': w, 'screen': w.screen, 'area': area, 'region': region}


def op(fn, **kw):
    with bpy.context.temp_override(**ctx()):
        return fn(**kw)


def wait_busy(limit):
    t0 = time.time()
    while bpy.context.scene.mixxer.busy and time.time() - t0 < limit:
        yield 1.0


def steps():
    yield 4.0
    sc = bpy.context.scene
    if CACHE:
        os.makedirs(CACHE, exist_ok=True)
        sc.mixxer.cache_dir = CACHE
    log('import', op(bpy.ops.mixxer.import_audio, filepath=SONG))
    yield 2.0
    yield from wait_busy(1800)
    sc = bpy.context.scene
    log('imported |', sc.mixxer.status, '| error', sc.mixxer.error)
    from mixxer import sectioncams as SCM, songfeel, suggest
    from mixxer.shots import sampler
    log('feel timing', songfeel.timing_on(sc), [(r['label'], round(r['intensity'], 2), r.get('text'))
                                                for r in songfeel.sections(sc)])
    pick = {}
    if 'SUGGEST' in (LOOK, ENV, ACCENT) and suggest.installed():
        log('suggest', op(bpy.ops.mixxer.suggest_look))
        yield 2.0
        yield from wait_busy(600)
        rep = suggest.report(sc) or {}
        top = (rep.get('song') or [{}])[0]
        log('suggested', [(s['look'], s['env'], s['accent'], round(s['score'], 3), s['prompt'])
                          for s in rep.get('song') or []])
        pick = {'look': top.get('look'), 'env': top.get('env'), 'accent': top.get('accent')}
    look = pick.get('look') if LOOK == 'SUGGEST' else LOOK
    env = pick.get('env') if ENV == 'SUGGEST' else ENV
    acc = pick.get('accent') if ACCENT == 'SUGGEST' else ACCENT
    if env:
        log('env', env, op(bpy.ops.mixxer.apply_env, env=env))
    if look:
        log('look', look, op(bpy.ops.mixxer.apply_look, look=look))
    if acc:
        log('accent', acc, op(bpy.ops.mixxer.palette, name=acc))
    yield 1.0
    sc = bpy.context.scene
    st = sc.mixxer_shots
    log('fit shots to the look', st.fit_look)
    t1 = time.time()
    log('auto shots', op(bpy.ops.mixxer.shots_auto, overwrite=True))     # the button: records in the background
    yield 1.0
    while (sampler.running() or sampler.WAITING) and time.time() - t1 < 600:
        yield 0.5
    sc = bpy.context.scene
    n = SCM.apply(sc)
    log('auto shots: %d sections in %.1f s' % (n, time.time() - t1),
        [(SCM.block_label(sc, it), it.shot, it.lights, it.trigger) for it in st.blocks])
    sc.frame_set(sc.frame_start)
    if BLEND:
        os.makedirs(os.path.dirname(BLEND), exist_ok=True)
        with bpy.context.temp_override(**ctx()):
            r = bpy.ops.wm.save_as_mainfile(filepath=BLEND, check_existing=False)
        log('saved', r, BLEND, 'frames', sc.frame_start, sc.frame_end, 'fps', sc.render.fps,
            'out', sc.render.filepath)
    json.dump({'look': look, 'env': env, 'accent': acc, 'frames': [sc.frame_start, sc.frame_end],
               'fps': sc.render.fps, 'blend': BLEND, 'cameras': [(SCM.block_label(sc, it), it.shot, it.lights) for it in st.blocks]},
              open(os.path.join(os.path.dirname(LOGP), 'demo_result.json'), 'w'), indent=1)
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
            LOG.close()
            with bpy.context.temp_override(**ctx()):
                bpy.ops.wm.quit_blender()
        except Exception:
            pass
        return None


bpy.app.timers.register(tick, first_interval=1.0)
