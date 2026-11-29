"""Background test: bake an analysis, build the stage and every Look, render one frame of each.
Blender -b --factory-startup --python bl_looks.py -- <src> <analysis_dir> <out_dir> [seconds_into_song]"""
import sys, os, time, json, traceback
argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD, OUT = argv[0], argv[1], argv[2]
T_SONG = float(argv[3]) if len(argv) > 3 else 100.0
sys.path.insert(0, SRC)
import bpy
res = {'errors': []}
def log(*a):
    print('MXTEST', *a, flush=True)
try:
    from mixxer import bake
    from mixxer.viz import groups, layers, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    t = time.time(); info, ctrl, data = bake.bake(sc, AD); res['bake_s'] = round(time.time() - t, 2)
    log('baked', res['bake_s'], 's frames', sc.frame_start, sc.frame_end, 'channels', len(ctrl['mx_channels']))
    t = time.time(); groups.ensure_all(force=True); res['groups_s'] = round(time.time() - t, 2)
    log('groups', res['groups_s'])
    stage.build_stage('BLOOD', info['fps'])
    sc.render.resolution_percentage = 50
    sc.eevee.taa_render_samples = 16
    f = sc.frame_start + int(T_SONG * info['fps'])
    os.makedirs(OUT, exist_ok=True)
    keys = argv[4].split(',') if len(argv) > 4 else list(layers.LOOKS)
    for key in keys:
        try:
            t = time.time()
            layers.apply_look(key)
            sc.frame_set(f)
            dg = bpy.context.evaluated_depsgraph_get()
            counts = {}
            for o in layers.layer_objects():
                eo = o.evaluated_get(dg)
                me = eo.to_mesh()
                counts[o.name] = (len(me.vertices), len(me.polygons))
                eo.to_mesh_clear()
            te = time.time() - t
            cam = sc.camera
            log('cam', key, [round(v, 2) for v in cam.matrix_world.translation], 'target',
                [round(v, 2) for v in bpy.data.objects['MX_CamTarget'].matrix_world.translation], 'lens', round(cam.data.lens, 1))
            sc.render.filepath = os.path.join(OUT, 'look_%s%s.png' % (key, os.environ.get('MX_SUFFIX', '')))
            t = time.time()
            bpy.ops.render.render(write_still=True)
            import numpy as np
            im = bpy.data.images.load(sc.render.filepath, check_existing=False)
            a = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im)
            a = a.reshape(-1, 4)[:, :3]; Y = a @ np.array([0.2126, 0.7152, 0.0722], np.float32)
            meas = {'mean': round(float(Y.mean()), 3), 'dark<.15': round(float((Y < 0.15).mean()), 2),
                    'p99.5': round(float(np.percentile(Y, 99.5)), 2), 'bright>.8': round(float((Y > 0.8).mean()), 3)}
            log('look', key, 'eval %.2fs' % te, 'render %.1fs' % (time.time() - t), counts, meas)
            res[key] = {'counts': counts, 'eval_s': round(te, 2), 'render_s': round(time.time() - t, 1)}
        except Exception:
            tb = traceback.format_exc()
            log('LOOK_FAILED', key, tb)
            res['errors'].append(tb)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'looks_test.blend'))
except Exception:
    tb = traceback.format_exc()
    log('FAILED', tb)
    res['errors'].append(tb)
json.dump(res, open(os.path.join(OUT, 'result.json'), 'w'), indent=1)
log('DONE')
