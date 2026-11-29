"""Every Visual FX on its own, rendered on a kick in the drop and compared with no FX (does each one change the
picture?).

Blender -b --factory-startup --python bl_vfx_sweep.py -- <src> <analysis_dir> <out_dir>"""
import json
import os
import shutil
import sys
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
ONLY = argv[3].split(',') if len(argv) > 3 else None
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp'))


def log(*a):
    print('MXSWEEP', *a, flush=True)


def img(path):
    im = bpy.data.images.load(path, check_existing=False)
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    return a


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
    sc.render.resolution_percentage = 25
    sc.eevee.taa_render_samples = 4
    fps = info['fps']
    drop = next((s['start'] for s in info.get('sections', []) if s.get('label') == 'Drop'), info['duration'] * 0.3)
    ac = bpy.data.objects['AUDIO_CTRL']
    F0 = sc.frame_start + int((drop + 6.0) * fps)
    best = (-1.0, F0)
    for f in range(F0, F0 + 24):
        sc.frame_set(f)
        best = max(best, (float(ac.get('kick', 0.0)), f))
    F = best[1]
    log('frame', F, 'kick', round(best[0], 3))

    def render(name):
        sc.frame_set(F)
        p = os.path.join(OUT, name + '.png')
        sc.render.filepath = p
        bpy.ops.render.render(write_still=True)
        return img(p)

    base = render('none')
    res = {}
    for vt in (ONLY or vfx.ORDER):
        for kind in ('visual',):
            for lane, ch in list(fx.view().get(kind, {}).items()):
                for it in list(ch):
                    fx.remove(it['id'])
        vfx.sync(sc)
        lane = 'song' if vt in ('scanlines', 'letterbox', 'mirror') else 'drums'
        it = vfx.add(lane, vt)
        vfx.sync(sc)
        sc.frame_set(F)
        nt = vfx.comp_tree(sc)
        n = nt.nodes.get('MXV ' + it['id'])
        amt = n.inputs['Amount'].default_value if n is not None else None
        linked = n is not None and n.inputs['Image'].is_linked and n.outputs['Image'].is_linked
        a = render('v_' + vt)
        d = float(np.abs(a - base).mean())
        res[vt] = {'diff': round(d, 5), 'amount': None if amt is None else round(float(amt), 3), 'linked': linked,
                   'ch': str(fx.fx_obj().get(fx.pkey(it['id'], 'ch'), ''))}
        log(vt, res[vt])
    json.dump(res, open(os.path.join(OUT, 'sweep.json'), 'w'), indent=1)
    dead = [k for k, v in res.items() if v['diff'] < 1e-4]
    log('DONE dead', dead)
except Exception:
    log('ERROR', traceback.format_exc())
