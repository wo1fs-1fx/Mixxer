"""Tool (not a test): a few frames of some presets on a song, small, to look at before the long renders (v40).

Blender -b --factory-startup --python tool_v40_probe.py -- <src> <analysis_dir> <out_dir> --keys K1,K2
        [--times 4,8,12,16] [--pct 30] [--samples 16]
Writes <out_dir>/<KEY>_<t>.png and probe.json (seconds a frame). The song's folder is copied first (no stems).
MX_SIM_CACHE: where the simulations bake (default: <out_dir>/sim_cache).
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
_i = 0
while _i < len(_rest):
    _a = _rest[_i]
    if _a.startswith('--'):
        _k, _, _v = _a[2:].partition('=')
        if not _v and _i + 1 < len(_rest) and not _rest[_i + 1].startswith('--'):
            _v = _rest[_i + 1]
            _i += 1
        OPT[_k] = _v
    _i += 1
sys.path.insert(0, SRC)
os.makedirs(OUT, exist_ok=True)
os.environ.setdefault('MX_SIM_CACHE', os.path.join(OUT, 'sim_cache'))
import bpy  # noqa: E402

AD = os.path.join(OUT, '_cache')
if not os.path.exists(os.path.join(AD, 'analysis.json')):
    shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', 'stems', 'analyses',
                                                         '_camstrip', '_shots'), dirs_exist_ok=True)
res = {'items': {}, 'errors': []}


def log(*a):
    print('MXPROBE', *a, flush=True)


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, defaults, output
    from mixxer.viz import groups, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    fps = info['fps']
    start = int(bpy.data.objects['MX_DATA_Chan'].get('mx_start', sc.frame_start))
    times = [float(t) for t in OPT.get('times', '4,8,12,16').split(',')]
    for key in OPT['keys'].split(','):
        it = res['items'].setdefault(key, {})
        try:
            t0 = time.time()
            defaults.apply(key, sc)
            it['apply_s'] = round(time.time() - t0, 2)
            r = sc.render
            output._set(r.image_settings, 'media_type', 'IMAGE')
            r.image_settings.file_format = 'PNG'
            r.image_settings.color_mode = 'RGB'
            r.resolution_percentage = int(OPT.get('pct', 30))
            if r.engine == 'CYCLES':
                sc.cycles.samples = int(OPT.get('csamples', 32))
            else:
                sc.eevee.taa_render_samples = int(OPT.get('samples', 16))
            it['engine'] = r.engine
            it['frames'] = []
            for t in times:
                f = start + int(round(t * fps))
                sc.frame_set(f)
                p = os.path.join(OUT, '%s_%05.1f.png' % (key, t))
                r.filepath = p
                t1 = time.time()
                bpy.ops.render.render(write_still=True)
                it['frames'].append([t, round(time.time() - t1, 2)])
            log(key, it)
        except Exception:
            it['error'] = traceback.format_exc()
            res['errors'].append(key)
            log('ERROR', key, it['error'])
        json.dump(res, open(os.path.join(OUT, 'probe.json'), 'w'), indent=1)
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
json.dump(res, open(os.path.join(OUT, 'probe.json'), 'w'), indent=1)
log('DONE', len(res['items']), 'errors', len(res['errors']))
