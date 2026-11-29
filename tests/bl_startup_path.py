"""Background test of the app's own path: open the template's startup.blend (its Ribbons layer waits for a song),
register Mixxer, 'drop' audio, wait for the job, then check that the existing layer reads the song's data.

Blender -b <app_template/Mixxer/startup.blend> --python bl_startup_path.py -- <src> <out_dir> <cache_dir> <file> [...]
"""
import json
import os
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, OUT, CACHE, FILES = argv[0], argv[1], argv[2], argv[3:]
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

res = {'errors': []}


def log(*a):
    print('MXSTART', *a, flush=True)


def geo_stats(tag):
    from mixxer.viz import layers
    dg = bpy.context.evaluated_depsgraph_get()
    out = {}
    for o in layers.layer_objects():
        m = layers.viz_mod(o)
        ins = {}
        for k in ('Wave Data', 'Spec Data', 'Chan Data', 'Start Frame', 'FPS', 'Wave Rate', 'Bands', 'Source'):
            try:
                v = layers.get_input(m, k)
                ins[k] = v.name if hasattr(v, 'name') else v
            except Exception as e:
                ins[k] = 'ERR %s' % e
        eo = o.evaluated_get(dg)
        me = eo.to_mesh()
        co = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get('co', co)
        co = co.reshape(-1, 3)
        zr = (round(float(co[:, 2].min()), 3), round(float(co[:, 2].max()), 3)) if len(co) else None
        eo.to_mesh_clear()
        out[o.name] = {'verts': len(co), 'z': zr, 'inputs': ins, 'group': m.node_group.name if m.node_group else None}
        log(tag, o.name, out[o.name])
    for n in ('MX_DATA_Chan', 'MX_DATA_Spec', 'MX_DATA_Wave'):
        ob = bpy.data.objects.get(n)
        if ob is not None:
            log(tag, n, 'verts', len(ob.data.vertices), 'attrs', len(ob.data.attributes), 'users_collection',
                [c.name for c in ob.users_collection])
    return out


try:
    import mixxer
    mixxer.register()
    sc = bpy.context.scene
    st = sc.mixxer
    st.cache_dir = CACHE
    log('file', bpy.data.filepath, 'scene', sc.name, 'frame', sc.frame_current)
    res['before'] = geo_stats('before')
    from mixxer import jobs, ops

    class Ctx:
        pass

    c = Ctx()
    c.scene = sc
    t0 = time.time()
    r = ops.start_import(c, FILES, report=lambda t, m: log('REPORT', t, m))
    log('start', r, st.status)
    while jobs.JOBS:
        jobs._poll()
        time.sleep(0.25)
    jobs._poll()
    log('job done in %.1fs' % (time.time() - t0), 'error:', st.error, 'status:', st.status[:120])
    log('frame', sc.frame_current)
    res['after'] = geo_stats('after')
    sc.frame_set(sc.frame_current + 3)
    res['after_frame'] = geo_stats('after+3')
    from mixxer.viz import layers as _L
    if os.environ.get('MX_PROBE'):
        bpy.context.view_layer.update()
        geo_stats('probe view_layer.update')
        for o in _L.layer_objects():
            o.update_tag()
        geo_stats('probe obj.update_tag')
        for o in _L.layer_objects():
            m = _L.viz_mod(o)
            m.show_viewport = False
            m.show_viewport = True
        geo_stats('probe toggle show_viewport')
        for o in _L.layer_objects():
            m = _L.viz_mod(o)
            m.node_group = m.node_group
        geo_stats('probe node_group reassign')
        for o in _L.layer_objects():
            m = _L.viz_mod(o)
            _L.input_slot(m, 'Amplitude').value = 3.0
        geo_stats('probe amplitude 3.0 (no tag)')
        for o in _L.layer_objects():
            m = _L.viz_mod(o)
            _L.input_slot(m, 'Amplitude').value = 1.15
        geo_stats('probe amplitude 1.15 (no tag)')
        for o in _L.layer_objects():
            m = _L.viz_mod(o)
            _L.input_slot(m, 'Wave Data').value = None
        geo_stats('probe wave data None (no tag)')
    os.makedirs(OUT, exist_ok=True)
    sc.render.resolution_percentage = 50
    sc.eevee.taa_render_samples = 16
    sc.render.filepath = os.path.join(OUT, 'startup_path.png')
    bpy.ops.render.render(write_still=True)
    cam = sc.camera
    log('camera', cam.name if cam else None, [round(v, 2) for v in cam.matrix_world.translation] if cam else None)
except Exception:
    tb = traceback.format_exc()
    log('FAILED', tb)
    res['errors'].append(tb)
os.makedirs(OUT, exist_ok=True)
json.dump(res, open(os.path.join(OUT, 'result.json'), 'w'), indent=1, default=str)
log('DONE')
