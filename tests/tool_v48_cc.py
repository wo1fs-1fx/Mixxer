"""Tool (not a test): v48's Color Corrections, before and after - for each base preset, a frame of the song as the
preset plays it (defaults.apply), then the same frame through each Color Correction on the Stereo Out (the round-20
batch by default), as JPEGs (1280 x 720 by default) and a JSON of what each shows and how long it took.

Blender -b --factory-startup --python tool_v48_cc.py -- <src> <analysis_dir> <out_dir>
        [--bases SM_KINETICRAIN@30,SM_STEMRIVER@30] [--keys CC_A,CC_B|new|all] [--width 1280] [--samples 32]

--keys new: the v48 ones (vfxpresets.CC2, in the lists' order); all: every listed one. Writes <out_dir>/<BASE>_NONE.jpg,
<BASE>_<CC>.jpg and cc_renders.json. The song's folder is copied first (without its stems), so its own folder is never
written to.
"""
import json
import os
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
OPT = {}
_rest = argv[3:]
i_ = 0
while i_ < len(_rest):
    a_ = _rest[i_]
    if a_.startswith('--'):
        k_, _, v_ = a_[2:].partition('=')
        if not v_ and i_ + 1 < len(_rest) and not _rest[i_ + 1].startswith('--'):
            v_ = _rest[i_ + 1]
            i_ += 1
        OPT[k_] = v_
    i_ += 1
sys.path.insert(0, SRC)
import bpy  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, '_cache')
if not os.path.exists(os.path.join(AD, 'analysis.json')):
    shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', 'stems', 'analyses',
                                                         '_camstrip', '_shots'), dirs_exist_ok=True)
RES_P = os.path.join(OUT, 'cc_renders.json')
res = {'items': {}, 'errors': [], 'bases': {}}


def log(*a):
    print('MXCC', *a, flush=True)


def save():
    with open(RES_P, 'w') as fh:
        json.dump(res, fh, indent=1)


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, defaults, output, vfx, vfxpresets
    from mixxer.viz import groups, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    fps = int(info['fps'])
    start = int(ctrl.get('mx_start', sc.frame_start)) if ctrl is not None else sc.frame_start
    bases = []
    for it in (OPT.get('bases') or 'SM_KINETICRAIN@30,SM_STEMRIVER@30').split(','):
        k, _, s = it.partition('@')
        bases.append((k, float(s or 30)))
    kk = OPT.get('keys', 'new')
    keys = (list(vfxpresets.CC_ORDER) if kk == 'all' else [k for k in vfxpresets.CC_ORDER if k in vfxpresets.CC2]
            if kk == 'new' else kk.split(','))
    width = int(OPT.get('width', 1280))
    for base, secs in bases:
        defaults.apply(base, sc)
        r = sc.render
        output._set(r.image_settings, 'media_type', 'IMAGE')
        r.image_settings.file_format = 'JPEG'
        r.image_settings.quality = 90
        r.image_settings.color_mode = 'RGB'
        r.resolution_x, r.resolution_y, r.resolution_percentage = width, int(round(width * 9 / 16)), 100
        sc.eevee.taa_render_samples = int(OPT.get('samples', 32))
        f = start + int(round(secs * fps))
        res['bases'][base] = {'label': defaults.PRESETS[base][0], 'secs': secs, 'frame': f}
        for k in ['NONE'] + keys:
            try:
                t0 = time.time()
                if k == 'NONE':
                    vfxpresets.clear('master', cc=True)
                    vfx.sync(sc)                    # (clear() leaves the relinking to its caller, as the app does)
                else:
                    vfxpresets.apply(k)
                sc.frame_set(f)
                p = os.path.join(OUT, '%s_%s.jpg' % (base, k))
                r.filepath = p
                bpy.ops.render.render(write_still=True)
                dt = round(time.time() - t0, 2)
                res['items']['%s_%s' % (base, k)] = {'base': base, 'cc': k, 'file': os.path.basename(p), 'secs': dt,
                                                    'label': vfxpresets.PRESETS[k][0] if k != 'NONE' else 'As it was'}
                log(base, k, '%.1f s' % dt)
            except Exception:
                res['errors'].append((base, k, traceback.format_exc()))
                log('ERROR', base, k, traceback.format_exc()[-300:])
            save()
        vfxpresets.clear('master', cc=True)
        vfx.sync(sc)
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
save()
log('DONE %d items, %d errors' % (len(res['items']), len(res['errors'])))
