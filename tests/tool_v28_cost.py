"""Render cost of a preset's frames with variants (EEVEE, the Mac): what makes a preset slow.

Blender -b --factory-startup --python tool_v28_cost.py -- <src> <analysis_dir> <out_dir> KEY variant,variant ...
variants: base, shadowres=<m> (the rig lights' shadow resolution limit), notransshadow (no material's transparent
shadows), lightnoshadow, novolshadows, nohaze, tile=<2|4|8|16>, volsamples=<n>, volshadowsamples=<n>; several
joined with '+' (applied on top of the preset, then undone).
Writes cost_<KEY>.json: seconds a frame at half size and 16 samples over 6 frames round the first drop's kick.
"""
import json
import os
import shutil
import sys
import time

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT, KEY, VARS = argv[0], argv[1], argv[2], argv[3], argv[4].split(',')
sys.path.insert(0, SRC)
import bpy  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', 'stems', 'analyses', '_camstrip'))
import mixxer  # noqa: E402
mixxer.register()
from mixxer import bake, defaults  # noqa: E402
from mixxer.viz import groups, scene as stage  # noqa: E402

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc = bpy.context.scene
info, ctrl, data = bake.bake(sc, AD)
groups.ensure_all(force=True)
stage.build_stage('BLOOD', info['fps'])
defaults.apply(KEY, sc)
start = int(bpy.data.objects['MX_DATA_Chan'].get('mx_start', sc.frame_start))
f0 = start + int(round(27.76 * info['fps']))
frames = [f0 + i for i in range(-2, 4)]
sc.render.engine = 'BLENDER_EEVEE'
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1920, 1080, 50
sc.eevee.taa_render_samples = 16
ee = sc.eevee
lights = [o for o in sc.objects if o.type == 'LIGHT' and not o.hide_render]
res = {'key': KEY, 'frames': frames, 'eevee': {'tile': ee.volumetric_tile_size, 'vol_samples': ee.volumetric_samples,
       'vol_shadows': ee.use_volumetric_shadows, 'vol_shadow_samples': ee.volumetric_shadow_samples},
       'lights': {o.name: [o.data.type, o.data.energy, getattr(o.data, 'shadow_maximum_resolution', None)]
                  for o in lights}, 'variants': {}}


def setv(v):
    undo = []
    for part in v.split('+'):
        k, _, val = part.partition('=')
        if k == 'shadowres':
            for o in lights:
                undo.append((o.data, 'shadow_maximum_resolution', o.data.shadow_maximum_resolution))
                o.data.shadow_maximum_resolution = float(val)
        elif k == 'notransshadow':
            for mt in bpy.data.materials:
                if getattr(mt, 'use_transparent_shadow', False):
                    undo.append((mt, 'use_transparent_shadow', True))
                    mt.use_transparent_shadow = False
        elif k == 'lightnoshadow':
            for o in lights:
                undo.append((o.data, 'use_shadow', o.data.use_shadow))
                o.data.use_shadow = False
        elif k == 'novolshadows':
            undo.append((ee, 'use_volumetric_shadows', ee.use_volumetric_shadows))
            ee.use_volumetric_shadows = False
        elif k == 'nohaze':
            for o in sc.objects:
                if 'Haze' in o.name and not o.hide_render:
                    undo.append((o, 'hide_render', False))
                    o.hide_render = True
        elif k == 'tile':
            undo.append((ee, 'volumetric_tile_size', ee.volumetric_tile_size))
            ee.volumetric_tile_size = val
        elif k == 'volsamples':
            undo.append((ee, 'volumetric_samples', ee.volumetric_samples))
            ee.volumetric_samples = int(val)
        elif k == 'volshadowsamples':
            undo.append((ee, 'volumetric_shadow_samples', ee.volumetric_shadow_samples))
            ee.volumetric_shadow_samples = int(val)
    return undo


for v in VARS:
    undo = setv(v)
    times = []
    for i, f in enumerate(frames):
        sc.frame_set(f)
        sc.render.filepath = os.path.join(OUT, '%s_%s_%d.png' % (KEY, v.replace('=', '').replace('+', '_'), i))
        t = time.time()
        bpy.ops.render.render(write_still=(i in (2, 3)))
        times.append(round(time.time() - t, 3))
    res['variants'][v] = {'per_frame_s': round(sum(times[1:]) / (len(times) - 1), 3), 'times': times}
    print('MXCOST %s %s %.3f s a frame %s' % (KEY, v, res['variants'][v]['per_frame_s'], times))
    for obj, attr, val in reversed(undo):
        setattr(obj, attr, val)
json.dump(res, open(os.path.join(OUT, 'cost_%s.json' % KEY), 'w'), indent=1)
print('MXCOST DONE')
