"""Debug MX Pyro: bounds of the volume, points count, grids; variants with the grid steps bypassed.

Blender -b --factory-startup --python pyro_debug.py -- <src> <analysis_dir> <out_dir>
"""
import os
import shutil
import sys
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache')
if not os.path.exists(AD):
    shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files'))


def log(*a):
    print('MXPD', *a, flush=True)


def vol_info(o):
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for inst in dg.object_instances:
        if inst.is_instance and inst.parent is not None and inst.parent.original == o:
            ob = inst.object
            bb = [inst.matrix_world @ Vector(c) for c in ob.bound_box]
            lo = [min(v[i] for v in bb) for i in range(3)]
            hi = [max(v[i] for v in bb) for i in range(3)]
            out.append((ob.type, [round(x, 2) for x in lo], [round(x, 2) for x in hi]))
    return out


try:
    import mixxer
    mixxer.register()
    from mixxer import bake
    from mixxer.viz import envs, groups, layers, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    envs.apply_env('VOID')
    sc.eevee.taa_render_samples = 8
    z = np.load(os.path.join(AD, 'arrays.npz'))
    kick = z['ch_kick']
    drop = next((s['start'] for s in info['sections'] if s.get('drop_start')), 40.0)
    f0 = int(drop * info['fps']) + 30
    hits = [i for i in range(f0, f0 + 200) if kick[i] > 0.7 and kick[i - 1] < 0.5]
    py = layers.add_layer('PYRO', 'Pyro', loc=(0, 2.0, -1.6))
    t = layers.viz_mod(py).node_group
    out = next(n for n in t.nodes if n.bl_idname == 'NodeGroupOutput')
    setmat = out.inputs[0].links[0].from_node
    p2v = next(n for n in t.nodes if n.bl_idname == 'GeometryNodePointsToVolume')
    DT = int(os.environ.get('MX_DT', '10'))
    for dt in (DT,):
        sc.frame_set(hits[0] + dt)
        log('full +%d' % dt, vol_info(py))
        sc.render.resolution_percentage = 25
        sc.render.filepath = os.path.join(OUT, 'pyro_full_%02d' % dt)
        bpy.ops.render.render(write_still=True)
    # the points before the volume: count and extent
    pts_src = p2v.inputs['Points'].links[0].from_socket
    t.links.new(pts_src, out.inputs[0])
    sc.frame_set(hits[0] + DT)
    dg = bpy.context.evaluated_depsgraph_get()
    ev = py.evaluated_get(dg)
    log('points-only instances', vol_info(py))
    try:
        pc = [inst.object for inst in dg.object_instances if inst.is_instance and inst.parent and
              inst.parent.original == py]
        for ob in pc:
            d = ob.data
            n = len(getattr(d, 'points', []) or [])
            log('pointcloud', ob.type, n)
            if n:
                co = np.empty(n * 3, np.float32)
                d.points.foreach_get('co', co)
                co = co.reshape(-1, 3)
                log('  extent', co.min(0).round(2), co.max(0).round(2))
                for an in ('p_rad', 'p_heat', 'p_smoke', 'b_age', 'b_str'):
                    a = d.attributes.get(an)
                    if a is not None:
                        v = np.empty(n, np.float32)
                        a.data.foreach_get('value', v)
                        log('  ', an, 'min', round(float(v.min()), 3), 'max', round(float(v.max()), 3))
    except Exception:
        log('pc err', traceback.format_exc())
    # the raw volume (no grid steps)
    t.links.new(p2v.outputs[0], setmat.inputs['Geometry'])
    t.links.new(setmat.outputs[0], out.inputs[0])
    sc.frame_set(hits[0] + DT)
    log('raw volume', vol_info(py))
    sc.render.resolution_percentage = 25
    sc.render.filepath = os.path.join(OUT, 'pyro_raw')
    bpy.ops.render.render(write_still=True)
    log('RESULT done')
except Exception:
    log('ERROR', traceback.format_exc())
