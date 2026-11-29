"""Renders one frame on a kick in the drop with no Visual FX and with several Visual FX combinations (for a
before / after sheet).

Blender -b --factory-startup --python bl_vfx_showcase.py -- <src> <analysis_dir> <out_dir>
The analysis folder is copied into out_dir first. Writes vfx_<n>.png and sheet.json (labels)."""
import json
import os
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp'))

COMBOS = [
    ('No Visual FX', []),
    ('RGB Split + Zoom Punch', [('drums', 'rgb_split', {}), ('drums', 'zoom_punch', {})]),
    ('Glitch Slices + Scanlines', [('drums', 'glitch', {}), ('song', 'scanlines', {})]),
    ('Kaleidoscope + Hue Shift', [('drums', 'kaleido', {}), ('drums', 'hue_shift', {})]),
    ('Mirror (four ways) + Edge Glow', [('song', 'mirror', {'p1': 2}), ('drums', 'edges', {})]),
    ('Strobe + Light Streaks', [('drums', 'strobe', {'p1': 1.2}), ('drums', 'streaks', {'p1': 1.2})]),
    ('Pixelate + Posterize', [('drums', 'pixelate', {}), ('drums', 'posterize', {})]),
    ('Lens Warp + Zoom Blur', [('drums', 'lens_warp', {'p1': 0.6}), ('drums', 'zoom_blur', {})]),
    ('Tint + Letterbox + Vignette', [('drums', 'tint', {}), ('song', 'letterbox', {'base': 1.0}),
                                     ('drums', 'vignette', {})]),
]


def log(*a):
    print('MXSHOW', *a, flush=True)


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, fx, vfx
    from mixxer.viz import groups, layers, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    layers.apply_look('RIBBONS')
    sc.render.resolution_percentage = 50
    sc.eevee.taa_render_samples = 16
    # a kick in the drop
    fps = info['fps']
    drop = next((s['start'] for s in info.get('sections', []) if s.get('label') == 'Drop'), info['duration'] * 0.3)
    kicks = [float(t) for t in json.load(open(os.path.join(AD, 'analysis.json')))['channels']['kick']
             .get('hit_times', [])]
    t = drop + 6.0
    F = sc.frame_start + int(round(t * fps))
    ac = bpy.data.objects['AUDIO_CTRL']
    best = (-1.0, F)
    for f in range(F, F + 24):                    # the frame where the kick channel peaks
        sc.frame_set(f)
        best = max(best, (float(ac.get('kick', 0.0)), f))
    F = best[1]
    sc.frame_set(F)
    log('frame', F, 't', round(t, 3), 'kick', round(float(bpy.data.objects['AUDIO_CTRL'].get('kick', 0)), 3))
    sheet = []
    for n, (label, items) in enumerate(COMBOS):
        for it in list(fx.view().get('visual', {}).get('drums', [])) + \
                list(fx.view().get('visual', {}).get('song', [])):
            fx.remove(it['id'])
        vfx.sync(sc)
        for lane, vt, vals in items:
            it = vfx.add(lane, vt)
            specs = {p['key']: p for p in vfx.param_specs(vt)}
            for k, v in vals.items():
                fx.set_value(it['id'], k, v, specs.get(k))
        vfx.sync(sc)
        sc.frame_set(F)
        path = os.path.join(OUT, 'vfx_%d.png' % n)
        sc.render.filepath = path
        t0 = time.time()
        bpy.ops.render.render(write_still=True)
        log('render', n, label, '%.2f s' % (time.time() - t0))
        sheet.append({'file': os.path.basename(path), 'label': label})
    json.dump({'frame': F, 'time': t, 'renders': sheet}, open(os.path.join(OUT, 'sheet.json'), 'w'), indent=1)
    log('DONE')
except Exception:
    log('ERROR', traceback.format_exc())
