"""Render the MIXXER wordmark alone on black, for the viewport welcome overlay (background Blender):

    Blender -b _work/branding/branding.blend --python make_wordmark.py -- <out_png> <out_npz> [width]

branding.blend is saved by make_branding.py. Everything but the wordmark, its underline and the lights is hidden; an
orthographic camera frames the letters. The npz holds `rgba` (uint8, rows bottom-up, premultiplied: the black
background becomes transparent) that ui.py draws as a texture.
"""
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:]
OUT_PNG, OUT_NPZ = argv[0], argv[1]
WIDTH = int(argv[2]) if len(argv) > 2 else 1600

sc = bpy.context.scene
keep = {'MX_Wordmark', 'MX_Underline'}
for ob in sc.objects:
    if ob.type == 'LIGHT':
        continue
    ob.hide_render = ob.name not in keep

# world-space box of the letters and the underline
dg = bpy.context.evaluated_depsgraph_get()
pts = []
for name in keep:
    ob = bpy.data.objects[name].evaluated_get(dg)
    pts += [ob.matrix_world @ Vector(c) for c in ob.bound_box]
xs, zs = [p.x for p in pts], [p.z for p in pts]
x0, x1, z0, z1 = min(xs), max(xs), min(zs), max(zs)
w, h = x1 - x0, z1 - z0
scale = w * 1.16
res_y = int(round(WIDTH * (h + 0.16 * w) / scale / 2) * 2)

cam_data = bpy.data.cameras.new('CAM_Wordmark')
cam_data.type = 'ORTHO'
cam_data.ortho_scale = scale
cam = bpy.data.objects.new('CAM_Wordmark', cam_data)
sc.collection.objects.link(cam)
cam.location = ((x0 + x1) / 2, min(p.y for p in pts) - 20.0, (z0 + z1) / 2)
cam.rotation_euler = (math.radians(90), 0.0, 0.0)
sc.camera = cam

r = sc.render
r.resolution_x, r.resolution_y, r.resolution_percentage = WIDTH, res_y, 100
r.film_transparent = False
r.image_settings.file_format = 'PNG'
r.image_settings.color_depth = '8'
r.image_settings.color_mode = 'RGB'
try:
    sc.eevee.taa_render_samples = 64
except Exception:
    pass
nt = getattr(sc, 'compositing_node_group', None)
if nt is not None:
    for n in nt.nodes:
        if n.name in ('MX Grain', 'MX Vignette'):
            n.mute = True  # no noise or corner shading on a texture that is laid over the viewport
r.filepath = OUT_PNG
bpy.ops.render.render(write_still=True)

im = bpy.data.images.load(OUT_PNG, check_existing=False)
px = np.empty(im.size[0] * im.size[1] * 4, np.float32)
im.pixels.foreach_get(px)
W, H = im.size
a = px.reshape(H, W, 4)[:, :, :3]  # rows bottom-up, like the GPU texture
floor = 0.03
a = np.clip((a - floor) / (1.0 - floor), 0.0, 1.0)
# feather the borders so no edge of the texture can show over the scene
fx = np.clip(np.minimum(np.arange(W), W - 1 - np.arange(W)) / (0.05 * W), 0, 1)
fy = np.clip(np.minimum(np.arange(H), H - 1 - np.arange(H)) / (0.08 * H), 0, 1)
m = (fy[:, None] * fx[None, :])
m = m * m * (3 - 2 * m)
a = a * m[:, :, None]
alpha = a.max(axis=2)
rgba = np.concatenate([a, alpha[:, :, None]], axis=2)
rgba = np.round(rgba * 255).astype(np.uint8)
os.makedirs(os.path.dirname(OUT_NPZ), exist_ok=True)
np.savez_compressed(OUT_NPZ, rgba=rgba)
print('WORDMARK_DONE', W, H, 'box', round(w, 3), round(h, 3), 'npz', os.path.getsize(OUT_NPZ), flush=True)
