"""End-to-end in background Blender: register Mixxer, 'drop' audio files, wait for the job, bake, render frames.
Blender -b --factory-startup --python bl_e2e.py -- <src> <out_dir> <fps> <file1> [file2 ...]"""
import sys, os, time, json, traceback
argv = sys.argv[sys.argv.index('--') + 1:]
SRC, OUT, FPS, FILES = argv[0], argv[1], argv[2], argv[3:]
sys.path.insert(0, SRC)
import bpy
def log(*a): print('MXE2E', *a, flush=True)
res = {'errors': []}
try:
    import mixxer
    mixxer.register()
    sc = bpy.context.scene
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    st = sc.mixxer
    st.fps = FPS
    st.cache_dir = os.path.join(OUT, 'cache')
    from mixxer import ops, jobs
    class Ctx: pass
    c = Ctx(); c.scene = sc
    t0 = time.time()
    r = ops.start_import(c, FILES, report=lambda t, m: log('REPORT', t, m))
    log('start', r, st.status)
    last = ''
    while jobs.JOBS:
        jobs._poll()
        if st.status != last:
            log('%5.1fs %3d%% %s' % (time.time() - t0, 100 * st.progress, st.status)); last = st.status
        time.sleep(0.25)
    jobs._poll()
    log('job done in %.1fs' % (time.time() - t0), 'error:', st.error)
    log('status:', st.status)
    res['status'] = st.status; res['error'] = st.error; res['secs'] = round(time.time() - t0, 1)
    from mixxer.viz import layers
    log('layers', [o.name for o in layers.layer_objects()], 'look', sc.get('mx_look'), 'frame', sc.frame_current, 'range', sc.frame_start, sc.frame_end)
    sc.render.resolution_percentage = 50
    sc.eevee.taa_render_samples = 16
    os.makedirs(OUT, exist_ok=True)
    f0 = sc.frame_current
    for i, df in enumerate((0, 6, 12)):
        sc.frame_set(f0 + df)
        sc.render.filepath = os.path.join(OUT, 'e2e_%d.png' % i)
        bpy.ops.render.render(write_still=True)
    log('rendered')
    bad = []
    for idb in list(bpy.data.objects) + list(bpy.data.lights) + list(bpy.data.cameras) + list(bpy.data.materials) + list(bpy.data.node_groups):
        ad = getattr(idb, 'animation_data', None)
        if ad:
            for fc in ad.drivers:
                if not fc.driver.is_simple_expression or not fc.driver.is_valid:
                    bad.append((idb.name, fc.data_path, fc.array_index, fc.driver.expression[:80], fc.driver.is_valid))
    log('drivers not simple/valid:', bad)
    res['bad_drivers'] = bad
    # every look at the same frame
    for key in list(layers.LOOKS)[:int(os.environ.get('MX_LOOKS', '0'))]:
        layers.apply_look(key); sc.frame_set(f0)
        sc.render.filepath = os.path.join(OUT, 'look_%s.png' % key)
        bpy.ops.render.render(write_still=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'e2e.blend'))
    log('saved')
except Exception:
    tb = traceback.format_exc(); log('FAILED', tb); res['errors'].append(tb)
json.dump(res, open(os.path.join(OUT, 'result.json'), 'w'), indent=1)
log('DONE')
