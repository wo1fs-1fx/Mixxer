import sys
argv = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, argv[0])
import bpy
import mixxer
mixxer.register()
from mixxer import bake
from mixxer.viz import envs, groups, layers, scene as stage
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc = bpy.context.scene
info, ctrl, data = bake.bake(sc, argv[1])
groups.ensure_all(force=True)
stage.build_stage('BLOOD', info['fps'])
layers.apply_look('RIBBONS')
envs.apply_env('OCEAN')
sc.frame_set(1057)
o = bpy.data.objects['MX_Env_Ocean']
dg = bpy.context.evaluated_depsgraph_get()
eo = o.evaluated_get(dg)
me = eo.to_mesh()
import numpy as np
co = np.empty(len(me.vertices) * 3, np.float32)
me.vertices.foreach_get('co', co)
co = co.reshape(-1, 3)
print('OCEAN verts', len(co), 'min', co.min(0), 'max', co.max(0), 'loc', tuple(o.location))
m = o.modifiers['Ocean']
print('OCEAN mod', m.resolution, m.spatial_size, m.repeat_x, m.repeat_y, m.wave_scale, m.time, m.size)
print('EEVEE rt', getattr(sc.eevee, 'use_raytracing', None))
cam = sc.camera
print('CAM', tuple(cam.matrix_world.translation), cam.data.lens)
