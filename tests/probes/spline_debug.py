"""Debug MX Spline's fit: bounds of the text curves before and after the fit transform."""
import os, shutil, sys, traceback
argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402
os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache')
if not os.path.exists(AD):
    shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files'))
try:
    import mixxer
    mixxer.register()
    from mixxer import bake
    from mixxer.viz import groups, layers, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    stage.build_stage('BLOOD', info['fps'])
    lay = layers.add_layer('SPLINE', 'Logo')
    m = layers.viz_mod(lay)
    for it in layers._iface_inputs(m.node_group):
        try:
            print('MXSD input', it.name, layers.get_input(m, it.name))
        except Exception as e:
            print('MXSD input', it.name, 'ERR', e)
    t = m.node_group
    out = next(n for n in t.nodes if n.bl_idname == 'NodeGroupOutput')
    tr = [n for n in t.nodes if n.bl_idname == 'GeometryNodeTransform']
    bbn = next(n for n in t.nodes if n.bl_idname == 'GeometryNodeBoundBox')
    print('MXSD transforms', [(n.name, [(s.name, s.is_linked) for s in n.inputs]) for n in tr])
    for label, sock in (('src', bbn.inputs['Geometry'].links[0].from_socket), ('fitted', tr[0].outputs[0])):
        c2m = t.nodes.new('GeometryNodeCurveToMesh')
        t.links.new(sock, c2m.inputs['Curve'])
        t.links.new(c2m.outputs[0], out.inputs[0])
        sc.frame_set(100)
        dg = bpy.context.evaluated_depsgraph_get()
        me = lay.evaluated_get(dg).data
        n = len(me.vertices)
        co = np.empty(3 * n, np.float32)
        me.vertices.foreach_get('co', co)
        co = co.reshape(-1, 3)
        print('MXSD', label, n, co.min(0).round(3), co.max(0).round(3))
        t.nodes.remove(c2m)
    print('MXSD done')
except Exception:
    print('MXSD ERROR', traceback.format_exc())
