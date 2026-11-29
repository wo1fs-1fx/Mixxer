"""Tool (not a test): the FX Playlist presets that need a simulation cache (v39 follow-up, "render those additional
frames that need to be cached onto the ssd in a folder that will be deleted after review ... have some sort of
marking in the name so that i know it requires a cache to work"). They are not Mixxer presets yet: each is played
from the package's own file, as it was made.

Blender -b --factory-startup --disable-autoexec --python tool_v39_sims.py -- <package_blends_dir> <out_dir> <song.wav>
        --key KEY [--pct 50] [--samples N] [--poster-pct 100] [--poster-samples N] [--what both|clips|posters|bake]
(--samples / --poster-samples: the preset's own samples when left out.) Run it with the output folder as the working
folder: Mantaflow writes its noise tile (waveletNoiseTile.bin) into the working folder.

For the preset KEY (its entry in <package_blends_dir>/manifest.json):
  - its .blend is copied to <out_dir>/blends/KEY.blend (the package's own file is never opened for writing), opened
    (no scripts run: factory startup), every fluid domain's cache pointed at <out_dir>/caches/KEY/<domain>, baked
    (Bake All: data, noise, mesh, particles as the domain has them), and the copy saved with those paths
  - its whole frame range rendered as it was made (its engine, camera, grade and compositor; Cycles on the Mac's
    GPU), half size, with the song from its start laid under it: NEEDS-CACHE_<Name>.mp4
  - a full-size still 60 % of the way in: NEEDS-CACHE_<Name>.png
  - sims.json: what was baked (seconds, frames, files, bytes) and rendered (seconds a frame, brightness)
"""
import glob
import json
import os
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
PKG, OUT, SONG = argv[0], argv[1], argv[2]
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
import bpy  # noqa: E402

bpy.context.preferences.filepaths.save_version = 0      # (no .blend1 next to the baked copy)

KEY = OPT['key']
MARK = 'NEEDS-CACHE_'
RES_P = os.path.join(OUT, 'sims.json')
os.makedirs(OUT, exist_ok=True)
res = {'items': {}, 'errors': []}
item = res['items'].setdefault(KEY, {})


def log(*a):
    print('MXSIM', KEY, *a, flush=True)


def save():
    """The results, merged with what is on disk (one job a preset writes into one file)."""
    try:
        disk = json.load(open(RES_P))
    except Exception:
        disk = {}
    items = dict(disk.get('items') or {})
    items.update(res['items'])
    out = {'items': items, 'errors': list(dict.fromkeys(list(disk.get('errors') or []) + res['errors']))}
    tmp = RES_P + '.%d.tmp' % os.getpid()
    with open(tmp, 'w') as fh:
        json.dump(out, fh, indent=1)
    os.replace(tmp, RES_P)


def bright(path):
    import numpy as np
    im = bpy.data.images.load(path, check_existing=False)
    try:
        px = np.empty(im.size[0] * im.size[1] * 4, np.float32)
        im.pixels.foreach_get(px)
    finally:
        bpy.data.images.remove(im)
    lum = px.reshape(-1, 4)[:, :3] @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    return round(float(lum.mean()), 4), round(float((lum > 0.05).mean()), 4)


def gpu():
    """Cycles on the Mac's GPU (Metal) when there is one -> the device used."""
    try:
        pr = bpy.context.preferences.addons['cycles'].preferences
        for kind in ('METAL', 'OPTIX', 'CUDA', 'HIP', 'ONEAPI'):
            try:
                pr.compute_device_type = kind
            except Exception:
                continue
            pr.get_devices()
            devs = [d for d in pr.devices if d.type != 'CPU']
            if devs:
                for d in pr.devices:
                    d.use = d.type != 'CPU'
                return kind
    except Exception as e:
        log('gpu', e)
    return 'CPU'


def video(r):
    im, f = r.image_settings, r.ffmpeg
    for obj, attr, v in ((im, 'media_type', 'VIDEO'), (im, 'file_format', 'FFMPEG'), (f, 'format', 'MPEG4'),
                         (f, 'codec', 'H264'), (f, 'constant_rate_factor', 'HIGH'), (f, 'ffmpeg_preset', 'GOOD'),
                         (im, 'color_mode', 'RGB'), (f, 'audio_codec', 'AAC'), (f, 'audio_bitrate', 320),
                         (f, 'audio_mixrate', 48000), (f, 'audio_channels', 'STEREO')):
        try:
            setattr(obj, attr, v)
        except Exception:
            pass


def still(r):
    for obj, attr, v in ((r.image_settings, 'media_type', 'IMAGE'), (r.image_settings, 'file_format', 'PNG'),
                         (r.image_settings, 'color_mode', 'RGB')):
        try:
            setattr(obj, attr, v)
        except Exception:
            pass


try:
    man = json.load(open(os.path.join(PKG, 'manifest.json')))
    e = next(p for p in man['presets'] if p['key'] == KEY)
    name = os.path.splitext(os.path.basename(e['file']))[0]            # ('Dry Ice - Mist': no slash)
    item.update({'name': e['name'], 'file': e['file'], 'category': e.get('category_label'), 'engine': e.get('engine'),
                 'desc': e.get('description', ''), 'sources': e.get('sources', []), 'notes': e.get('notes', []),
                 'clip': MARK + name + '.mp4', 'poster': MARK + name + '.png'})
    src = os.path.join(PKG, e['file'])
    os.makedirs(os.path.join(OUT, 'blends'), exist_ok=True)
    work = os.path.join(OUT, 'blends', KEY + '.blend')
    what = OPT.get('what', 'both')
    fresh = not os.path.exists(work) or what in ('both', 'bake')
    if fresh:
        shutil.copyfile(src, work)
    bpy.ops.wm.open_mainfile(filepath=work, load_ui=False)
    sc = bpy.context.scene
    vl = bpy.context.view_layer
    item['frames'] = [sc.frame_start, sc.frame_end]
    item['fps'] = sc.render.fps
    item['own_samples'] = sc.cycles.samples if sc.render.engine == 'CYCLES' else sc.eevee.taa_render_samples
    # ------------------------------------------------------------------ the cache: baked into the review folder
    doms = [o for o in sc.objects for m in o.modifiers if m.type == 'FLUID' and m.fluid_type == 'DOMAIN']
    item['domains'] = []
    if what in ('both', 'bake'):
        for dom in doms:
            md = next(m for m in dom.modifiers if m.type == 'FLUID' and m.fluid_type == 'DOMAIN')
            d = md.domain_settings
            cdir = os.path.join(OUT, 'caches', KEY, bpy.path.clean_name(dom.name))
            if os.path.isdir(cdir):
                shutil.rmtree(cdir)
            os.makedirs(cdir, exist_ok=True)
            d.cache_directory = cdir
            d.cache_type = 'ALL'
            d.cache_frame_start = min(d.cache_frame_start, sc.frame_start)
            d.cache_frame_end = max(d.cache_frame_end, sc.frame_end)
            t0 = time.time()
            for o in sc.objects:
                o.select_set(o == dom)
            vl.objects.active = dom
            with bpy.context.temp_override(scene=sc, view_layer=vl, object=dom, active_object=dom,
                                           selected_objects=[dom], selected_editable_objects=[dom]):
                bpy.ops.fluid.free_all()
                rr = bpy.ops.fluid.bake_all()
            secs = time.time() - t0
            files = [p for p in glob.glob(os.path.join(cdir, '**', '*'), recursive=True) if os.path.isfile(p)]
            nbytes = sum(os.path.getsize(p) for p in files)
            info = {'domain': dom.name, 'type': d.domain_type, 'resolution': d.resolution_max, 'result': list(rr),
                    'secs': round(secs, 1), 'files': len(files), 'mb': round(nbytes / 1e6, 1),
                    'frames': [d.cache_frame_start, d.cache_frame_end], 'dir': cdir}
            item['domains'].append(info)
            log('baked', json.dumps(info))
            save()
        bpy.ops.wm.save_mainfile()
    # ------------------------------------------------------------------ the renders
    r = sc.render
    item['device'] = gpu() if r.engine == 'CYCLES' else 'GPU'
    if r.engine == 'CYCLES':
        sc.cycles.device = 'GPU' if item['device'] != 'CPU' else 'CPU'
    f_post = sc.frame_start + int(round((sc.frame_end - sc.frame_start) * 0.6))
    if e.get('showcase_frame'):
        f_post = int(e['showcase_frame'])
    if what in ('both', 'posters'):
        t0 = time.time()
        still(r)
        r.resolution_percentage = int(OPT.get('poster-pct', 100))
        if OPT.get('poster-samples'):
            if r.engine == 'CYCLES':
                sc.cycles.samples = int(OPT['poster-samples'])
            else:
                sc.eevee.taa_render_samples = int(OPT['poster-samples'])
        sc.frame_set(f_post)
        p = os.path.join(OUT, MARK + name + '.png')
        r.filepath = p
        bpy.ops.render.render(write_still=True)
        item['poster_s'] = round(time.time() - t0, 1)
        item['poster_frame'] = f_post
        item['poster_bright'] = bright(p)
        log('poster', item['poster_s'], 's', item['poster_bright'])
        save()
    if what in ('both', 'clips'):
        t0 = time.time()
        if os.path.exists(SONG):
            se = sc.sequence_editor_create()
            for s in list(se.strips):
                if s.type == 'SOUND':
                    se.strips.remove(s)
            se.strips.new_sound('Diluted 2', SONG, 1, sc.frame_start)
        r.resolution_percentage = int(OPT.get('pct', 50))
        if OPT.get('samples'):
            if r.engine == 'CYCLES':
                sc.cycles.samples = int(OPT['samples'])
            else:
                sc.eevee.taa_render_samples = int(OPT['samples'])
        else:
            if r.engine == 'CYCLES':
                sc.cycles.samples = item['own_samples']
            else:
                sc.eevee.taa_render_samples = item['own_samples']
        video(r)
        base = os.path.join(OUT, '_clip_' + KEY + '_')
        r.filepath = base
        bpy.ops.render.render(animation=True)
        made = sorted(glob.glob(base + '*.mp4'), key=os.path.getmtime)
        if made:
            os.replace(made[-1], os.path.join(OUT, MARK + name + '.mp4'))
        n = sc.frame_end - sc.frame_start + 1
        item['clip_s'] = round(time.time() - t0, 1)
        item['per_frame_s'] = round(item['clip_s'] / max(1, n), 3)
        item['clip_mb'] = round(os.path.getsize(os.path.join(OUT, MARK + name + '.mp4')) / 1e6, 2) if made else None
        log('clip', item['clip_s'], 's', item['per_frame_s'], 's/frame')
except Exception:
    item['error'] = traceback.format_exc()
    res['errors'].append(KEY + ': ' + item['error'])
    log('ERROR', item['error'])
save()
log('DONE', 'errors %d' % len(res['errors']))
