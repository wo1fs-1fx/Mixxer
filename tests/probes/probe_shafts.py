"""Probe: are the sets' shafts visible (Monolith Hall / Fractal Cathedral)? Renders variations.
Blender -b --factory-startup --python probe_shafts.py -- <src> <analysis_dir> <out_dir> <set>"""
import os, shutil, sys, json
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
sc.frame_set(F)
c = envs.ctrl()
keep = {'MONOLITH': ('L_Env_Key',), 'FRACTAL': ('L_Env_Beam_0', 'L_Env_Beam_1', 'L_Env_Beam_2', 'L_Env_Beam_3')}[SET]


def shot(name):
    sc.render.filepath = os.path.join(OUT, name + '.png')
    bpy.ops.render.render(write_still=True)
    print('PROBE', name, flush=True)


shot('a_default')
saved = {}
for o in bpy.data.objects:
    if o.type == 'LIGHT' and o.name not in keep:
        if o.data.animation_data:
            for fc in o.data.animation_data.drivers:
                fc.mute = True
        saved[o.name] = o.data.energy
        o.data.energy = 0.0
for n in ('MX_Env_GlowAir',):
    g = bpy.data.objects.get(n)
    if g:
        g.hide_render = True
for m in bpy.data.materials:
    if m.name.startswith('MX_Env_Screens') or m.name.startswith('MX_Env_HeroScreen'):
        nd = m.node_tree.nodes.get('MX Glow')
        if m.node_tree.animation_data:
            for fc in m.node_tree.animation_data.drivers:
                fc.mute = True
        if nd:
            nd.outputs[0].default_value = 0.0
for o in layers.layer_objects():
    o.hide_render = True
sc.frame_set(F)
shot('b_key_only')
c['haze'] = 0.03
c.update_tag()
sc.frame_set(F)
shot('c_key_only_haze03')
sc.eevee.use_volumetric_shadows = False
sc.frame_set(F)
shot('d_key_only_haze03_noshadow')
sc.eevee.use_volumetric_shadows = True
sc.eevee.volumetric_tile_size = '4'
sc.frame_set(F)
shot('e_key_only_haze03_tile4')
print('PROBE done', sc.eevee.use_volumetric_shadows, sc.eevee.volumetric_shadow_samples, flush=True)
