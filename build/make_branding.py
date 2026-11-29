"""Render Mixxer's icon and splash from Mixxer itself (background Blender).

Blender -b --factory-startup --python make_branding.py -- <src> <analysis_dir> <out_dir>
-> out_dir/icon_raw.png (1024x1024: the waveform tunnel) and splash_raw.png (2004x1000: ribbons + MIXXER)
"""
import os
import sys

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD, OUT = argv[0], argv[1], argv[2]
sys.path.insert(0, SRC)
import bpy  # noqa: E402

import mixxer  # noqa: E402
mixxer.register()
from mixxer import bake  # noqa: E402
from mixxer.viz import groups, layers, materials, scene as stage  # noqa: E402

FONTS = ['/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf', '/System/Library/Fonts/Supplemental/Impact.ttf',
         '/System/Library/Fonts/Supplemental/Futura.ttc']

os.makedirs(OUT, exist_ok=True)
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc = bpy.context.scene
info, ctrl, data = bake.bake(sc, AD)
stage.build_stage('BLOOD', info['fps'])
groups.ensure_all()
drops = [s for s in info['sections'] if s.get('drop_start')]
t_drop = (drops[0]['start'] if drops else info['duration'] * 0.4) + 2.0
f = 1 + int(t_drop * info['fps'])
sc.eevee.taa_render_samples = 64
sc.render.resolution_percentage = 100

# ---------------------------------------------------------------- icon: inside the tunnel
layers.apply_look('TUNNEL')
o = layers.layer_objects()[0]
m = layers.viz_mod(o)
layers.set_input(m, 'Trails', 46)
layers.set_input(m, 'Thickness', 0.042)
layers.set_input(m, 'Trail Spacing', 0.62)
for ln_ in ('L_Rim_Accent_L', 'L_Rim_Accent_R', 'L_Strobe'):
    if bpy.data.objects.get(ln_):
        bpy.data.objects[ln_].hide_render = True
mat = layers.get_input(m, 'Material')
materials.knob(mat, 'MX Glow').default_value = 3.2
sc.render.resolution_x = sc.render.resolution_y = 1024
ctrl_cam = bpy.data.objects['MX_CamCtrl']
ctrl_cam['radius'] = 6.0
ctrl_cam['lens'] = 18.0
ctrl_cam['shake'] = 0.0
sc.frame_set(f)
sc.render.filepath = os.path.join(OUT, 'icon_raw.png')
bpy.ops.render.render(write_still=True)

# ---------------------------------------------------------------- splash: ribbons + wordmark
for ln_ in ('L_Rim_Accent_L', 'L_Rim_Accent_R', 'L_Strobe'):
    if bpy.data.objects.get(ln_):
        bpy.data.objects[ln_].hide_render = False
layers.apply_look('RIBBONS')
sc.render.resolution_x, sc.render.resolution_y = 2004, 1000
ctrl_cam['mode'] = 1
ctrl_cam['radius'] = 10.5
ctrl_cam['height'] = 1.6
ctrl_cam['target_z'] = 0.9
ctrl_cam['lens'] = 34.0
ctrl_cam['punch'] = 0.0
for ob in layers.layer_objects():
    if ob.name.startswith('MX_Ribbons'):
        ob.location.z = -0.3
cu = bpy.data.curves.new('MX_Wordmark', 'FONT')
cu.body = 'MIXXER'
cu.align_x, cu.align_y = 'CENTER', 'CENTER'
cu.extrude, cu.bevel_depth, cu.bevel_resolution = 0.12, 0.018, 3
cu.space_character = 1.12
for fp in FONTS:
    if os.path.exists(fp):
        try:
            cu.font = bpy.data.fonts.load(fp)
            break
        except Exception:
            pass
txt = bpy.data.objects.new('MX_Wordmark', cu)
sc.collection.objects.link(txt)
txt.rotation_euler = (1.5708, 0, 0)
txt.location = (0, -0.4, 2.15)
txt.scale = (1.55, 1.55, 1.55)
# dark metal faces, glowing red bevels (the edges catch the light like the visualizer tubes)
tm = bpy.data.materials.new('MX_Wordmark')
nt = tm.node_tree
N, Lk = nt.nodes, nt.links
N.clear()
out = N.new('ShaderNodeOutputMaterial')
bs = N.new('ShaderNodeBsdfPrincipled')
bs.inputs['Base Color'].default_value = materials.lin('#16181b') + (1.0,)
bs.inputs['Metallic'].default_value = 0.9
bs.inputs['Roughness'].default_value = 0.28
geo = N.new('ShaderNodeNewGeometry')
dot = N.new('ShaderNodeVectorMath')
dot.operation = 'DOT_PRODUCT'
dot.inputs[1].default_value = (0.0, -1.0, 0.0)
Lk.new(geo.outputs['Normal'], dot.inputs[0])
ab = N.new('ShaderNodeMath')
ab.operation = 'ABSOLUTE'
Lk.new(dot.outputs['Value'], ab.inputs[0])
inv = N.new('ShaderNodeMapRange')
inv.inputs['From Min'].default_value, inv.inputs['From Max'].default_value = 0.55, 0.98
inv.inputs['To Min'].default_value, inv.inputs['To Max'].default_value = 7.0, 0.12
Lk.new(ab.outputs[0], inv.inputs['Value'])
bs.inputs['Emission Color'].default_value = materials.lin('#ff2a10') + (1.0,)
Lk.new(inv.outputs[0], bs.inputs['Emission Strength'])
Lk.new(bs.outputs[0], out.inputs['Surface'])
cu.materials.append(tm)
# a thin red line under the wordmark
ln = bpy.data.objects.new('MX_Underline', bpy.data.meshes.new('MX_Underline'))
import bmesh  # noqa: E402
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)
bm.to_mesh(ln.data)
bm.free()
ln.scale = (3.2, 0.01, 0.012)
ln.location = (0, -0.42, 1.38)
sc.collection.objects.link(ln)
em = bpy.data.materials.new('MX_Underline')
ent = em.node_tree
ent.nodes.clear()
eo = ent.nodes.new('ShaderNodeOutputMaterial')
ee = ent.nodes.new('ShaderNodeEmission')
ee.inputs['Color'].default_value = materials.lin('#ff1a00') + (1.0,)
ee.inputs['Strength'].default_value = 18.0
ent.links.new(ee.outputs[0], eo.inputs['Surface'])
ln.data.materials.append(em)
sc.frame_set(f + 8)
sc.render.filepath = os.path.join(OUT, 'splash_raw.png')
bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, 'branding.blend'))
print('BRANDING_DONE', flush=True)
