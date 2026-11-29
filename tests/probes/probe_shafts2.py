"""Probe 2: how strong must the sets' key / beam lights be for shafts in the fog (EEVEE, volumetric shadows)?
Blender -b --factory-startup --python probe_shafts2.py -- <src> <analysis_dir> <out_dir> <set>"""
import os, shutil, sys
argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT, SET = argv[0], argv[1], argv[2], argv[3]
sys.path.insert(0, SRC)
import bpy
os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', 'stems', 'analyses'))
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
layers.apply_look('RIBBONS')
envs.apply_env(SET)
sc.render.resolution_percentage = 30
sc.eevee.taa_render_samples = 16
secs = info.get('sections', [])
drop = next((s for s in secs if s.get('drop_start') or s.get('label') == 'Drop'), secs[len(secs) // 2])
F = sc.frame_start + int((drop['start'] + 3.0) * info['fps'])
c = envs.ctrl()
knob = {'MONOLITH': 'key_power', 'FRACTAL': 'back_power'}[SET]
keep = {'MONOLITH': ('L_Env_Key',), 'FRACTAL': ('L_Env_Beam_0', 'L_Env_Beam_1', 'L_Env_Beam_2', 'L_Env_Beam_3')}[SET]
for o in layers.layer_objects():
    o.hide_render = True
for o in bpy.data.objects:
    if o.type == 'LIGHT' and o.name not in keep:
        if o.data.animation_data:
            for fc in o.data.animation_data.drivers:
                fc.mute = True
        o.data.energy = 0.0
for o in bpy.data.objects:
    if o.type == 'LIGHT' and o.name in keep:
        o.data.spot_blend = 0.3
        print('PROBE light', o.name, tuple(round(x, 2) for x in o.location), o.data.energy, o.data.volume_factor,
              o.data.use_shadow, flush=True)
base = float(c[knob])
for mult in (1, 5, 25):
    c[knob] = base * mult
    c.update_tag()
    sc.frame_set(F)
    sc.render.filepath = os.path.join(OUT, 'p_x%02d.png' % mult)
    bpy.ops.render.render(write_still=True)
    print('PROBE', mult, flush=True)
fog = bpy.data.objects['FX_Fog']
print('PROBE fog', fog.evaluated_get(bpy.context.evaluated_depsgraph_get())['base_density'],
      bpy.data.materials['MX_VOL_Fog'].node_tree.nodes['MX Fog'].inputs['Anisotropy'].default_value, flush=True)
