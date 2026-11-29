"""Tool (not a test): v39's FX Playlist presets on a song, from its start - per preset a clip (MP4 with the song's
audio) of the first --secs seconds and a poster (PNG) - as Mixxer plays them (defaults.apply: the preset's own
camera, world, grade and glow, its FX Drive keyed from the song).

Blender -b --factory-startup --python tool_v39_fxp.py -- <src> <analysis_dir> <out_dir>
        [--keys FXP_A,FXP_B,...|all] [--t0 0] [--secs 30] [--pct 50] [--samples 32] [--poster-t 20]
        [--poster-pct 100] [--poster-samples 64] [--what both|clips|posters|probe] [--probe-pct 25]

--what probe: one frame of each at --probe-pct, timed, with its brightness (a quick look before the long renders).
Writes <out_dir>/<KEY>.mp4, <KEY>.png and fxp_renders.json (what each file shows, how long it took, how bright it
is). The song's folder is copied first (without its stems: the sound strips read the song where it is) and the FX
Drive values are made in the copy, so the song's own folder is never written to.
"""
import glob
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
RES_P = os.path.join(OUT, 'fxp_renders.json')
try:
    res = json.load(open(RES_P))
except Exception:
    res = {'items': {}, 'errors': []}


def log(*a):
    print('MXFXP', *a, flush=True)


def save():
    """Write the results, merged with what is on disk (two of these may render into one folder at once)."""
    try:
        disk = json.load(open(RES_P))
    except Exception:
        disk = {}
    items = dict(disk.get('items') or {})
    items.update(res['items'])
    out = dict(res, items=items, errors=list(dict.fromkeys(list(disk.get('errors') or []) + res['errors'])))
    tmp = RES_P + '.%d.tmp' % os.getpid()
    with open(tmp, 'w') as fh:
        json.dump(out, fh, indent=1)
    os.replace(tmp, RES_P)


def bright(path):
    """Mean luminance and the share of pixels lit (> 0.05) of a PNG."""
    import numpy as np
    im = bpy.data.images.load(path, check_existing=False)
    try:
        px = np.empty(im.size[0] * im.size[1] * 4, np.float32)
        im.pixels.foreach_get(px)
    finally:
        bpy.data.images.remove(im)
    a = px.reshape(-1, 4)[:, :3]
    lum = a @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    return round(float(lum.mean()), 4), round(float((lum > 0.05).mean()), 4), round(float((lum > 0.95).mean()), 4)


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, defaults, output
    from mixxer.viz import groups, scene as stage, fxplaylist
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    fps = info['fps']
    start = int(bpy.data.objects['MX_DATA_Chan'].get('mx_start', sc.frame_start))
    t0 = float(OPT.get('t0', 0.0))
    secs = float(OPT.get('secs', 30.0))
    f0 = start + int(round(t0 * fps))
    f1 = min(f0 + int(round(secs * fps)) - 1, start + int(info['n_frames']) - 1)
    fpost = start + int(round(float(OPT.get('poster-t', 20.0)) * fps))
    t = time.time()
    vals = fxplaylist.song_values(sc)                  # (made once in the copy: every preset reads the same)
    from mixxer.engine import fxdrive
    res['window'] = {'song': info.get('name'), 'clip_s': [t0, round(t0 + (f1 - f0 + 1) / fps, 3)],
                     'frames': [f0, f1], 'poster_frame': fpost, 'fps': fps, 'values_s': round(time.time() - t, 2),
                     'values': fxdrive.summary(vals, fps) if vals else None}
    keys = OPT.get('keys') or 'all'
    keys = [k for k in defaults.ORDER if k.startswith('FXP_')] if keys == 'all' else \
        [k for k in keys.split(',') if k in defaults.PRESETS]
    what = OPT.get('what', 'both')
    log('song', info.get('name'), 'frames', f0, f1, 'keys', len(keys), res['window']['values'])
    for key in keys:
        t = time.time()
        item = res['items'].setdefault(key, {})
        try:
            defaults.apply(key, sc)
            st = json.loads(sc.get('mx_fxp_before', '{}'))
            item.update({'label': defaults.PRESETS[key][0], 'artist': defaults.PRESETS[key][1],
                         'desc': defaults.PRESETS[key][3], 'fxp': sc.get('mx_fxp', ''),
                         'apply_s': round(time.time() - t, 2), 'keyed': st.get('keyed'),
                         'comp_nodes': st.get('comp_nodes'), 'camera': sc.camera.name if sc.camera else None})
            r = sc.render
            if what == 'probe':
                t2 = time.time()
                output._set(r.image_settings, 'media_type', 'IMAGE')
                r.image_settings.file_format = 'PNG'
                r.image_settings.color_mode = 'RGB'
                r.resolution_percentage = int(OPT.get('probe-pct', 25))
                sc.eevee.taa_render_samples = int(OPT.get('samples', 32))
                sc.frame_set(fpost)
                p = os.path.join(OUT, 'probe_' + key + '.png')
                r.filepath = p
                bpy.ops.render.render(write_still=True)
                item['probe_s'] = round(time.time() - t2, 2)
                item['probe'] = os.path.basename(p)
                item['probe_bright'] = bright(p)
                log('probe', key, item['probe_s'], 's', item['probe_bright'])
            if what in ('both', 'posters'):
                t2 = time.time()
                output._set(r.image_settings, 'media_type', 'IMAGE')
                r.image_settings.file_format = 'PNG'
                r.image_settings.color_mode = 'RGB'
                r.resolution_percentage = int(OPT.get('poster-pct', 100))
                sc.eevee.taa_render_samples = int(OPT.get('poster-samples', 64))
                sc.frame_set(fpost)
                p = os.path.join(OUT, key + '.png')
                r.filepath = p
                bpy.ops.render.render(write_still=True)
                item['poster'] = key + '.png'
                item['poster_s'] = round(time.time() - t2, 1)
                item['poster_bright'] = bright(p)
                log('poster', key, item['poster_s'], 's', item['poster_bright'])
            if what in ('both', 'clips'):
                t3 = time.time()
                r.resolution_percentage = int(OPT.get('pct', 50))
                sc.eevee.taa_render_samples = int(OPT.get('samples', 32))
                output._video(r, False)
                sc.frame_start, sc.frame_end = f0, f1
                base = os.path.join(OUT, '_clip_' + key + '_')
                for p in glob.glob(base + '*'):
                    os.replace(p, p + '.old')
                r.filepath = base
                bpy.ops.render.render(animation=True)
                made = sorted(glob.glob(base + '*.mp4'), key=os.path.getmtime)
                if made:
                    os.replace(made[-1], os.path.join(OUT, key + '.mp4'))
                    item['clip'] = key + '.mp4'
                    item['clip_mb'] = round(os.path.getsize(os.path.join(OUT, key + '.mp4')) / 1e6, 2)
                item['clip_s'] = round(time.time() - t3, 1)
                item['clip_frames'] = [f0, f1]
                item['per_frame_s'] = round(item['clip_s'] / max(1, f1 - f0 + 1), 3)
                log('clip', key, item['clip_s'], 's', item['per_frame_s'], 's/frame')
        except Exception:
            item['error'] = traceback.format_exc()
            res['errors'].append(key + ': ' + item['error'])
            log('ERROR', key, item['error'])
        save()
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
save()
log('DONE %d items, %d errors' % (len(res.get('items', {})), len(res.get('errors', []))))
