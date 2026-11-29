import sys, os, json, traceback
argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD = argv[0], argv[1]
sys.path.insert(0, SRC)
import bpy, numpy as np
def log(*a): print('MXDBG', *a, flush=True)
try:
    from mixxer import bake
    from mixxer.viz import groups, layers
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    wv = bpy.data.objects['MX_DATA_Wave']
    log('wave verts', len(wv.data.vertices), [a.name for a in wv.data.attributes])
    a = wv.data.attributes['wave_mix']; arr = np.empty(len(wv.data.vertices), np.float32); a.data.foreach_get('value', arr)
    log('wave_mix stats', float(arr.min()), float(arr.max()), float(np.abs(arr).mean()))
    groups.ensure_all(force=True)
    o = layers.add_layer('SCOPE', 'Dbg', inputs={'Shape': 'Line', 'Trails': 1, 'Points': 64})
    m = layers.viz_mod(o)
    for it in layers._iface_inputs(m.node_group):
        try: v = layers.get_input(m, it.name)
        except Exception as e: v = 'ERR %s' % e
        log('input', it.name, it.identifier, repr(v)[:60])
    sc.frame_set(sc.frame_start + 2400)
    dg = bpy.context.evaluated_depsgraph_get()
    eo = o.evaluated_get(dg)
    me = eo.to_mesh()
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    log('verts', n, 'x', co[:, 0].min(), co[:, 0].max(), 'z', co[:, 2].min(), co[:, 2].max())
    for an in ('mx_val', 'mx_age', 'mx_u'):
        if an in me.attributes:
            v = np.empty(n, np.float32); me.attributes[an].data.foreach_get('value', v)
            log(an, float(v.min()), float(v.max()))
    eo.to_mesh_clear()
except Exception:
    log('FAILED', traceback.format_exc())
log('DONE')
