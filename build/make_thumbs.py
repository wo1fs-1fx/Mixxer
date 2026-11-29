"""The gallery's thumbnails (gallery.py): every Preset and Look rendered on a song's drop as a strip of 16 frames, one
every 3 frames of the song (2 s at 24 fps), 320 x 180 each, side by side in one JPEG:

    <src>/mixxer/assets/thumbs/presets/<KEY>.jpg     <src>/mixxer/assets/thumbs/looks/<KEY>.jpg     + thumbs.json

Blender -b --factory-startup --python build/make_thumbs.py -- <src> <analysis_dir> [--kind both|presets|looks]
        [--keys KEY,KEY] [--size 320x180] [--frames 16] [--step 3] [--samples 12] [--at 0.25] [--missing]

--at   bars into the song's first drop the strip starts; --missing  only the ones without a thumbnail yet.
The Looks go first (on the house stage, the Void set), then the Presets (each with its own set, rig and grade). The
song's folder is copied to a scratch folder first (it is never written to); the frames are rendered there too.
v50: a Look with no light of its own (LOOK_ROOM: Iris Wall's bare lenses) is shown in its preset's room, after the
other Looks (so the room's light and grade reach no other Look).
"""
import json
import os
import shutil
import sys
import tempfile
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0 = argv[0], argv[1]
OPT = {}
_rest = argv[2:]
_i = 0
while _i < len(_rest):
    _a = _rest[_i]
    if _a.startswith('--'):
        _k, _, _v = _a[2:].partition('=')
        if not _v and _i + 1 < len(_rest) and not _rest[_i + 1].startswith('--'):
            _v = _rest[_i + 1]
            _i += 1
        OPT[_k] = _v or '1'
    _i += 1
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

OUT = os.path.join(SRC, 'mixxer', 'assets', 'thumbs')
W, H = (int(v) for v in OPT.get('size', '320x180').split('x'))
NF, STEP = int(OPT.get('frames', 16)), int(OPT.get('step', 3))
TMP = tempfile.mkdtemp(prefix='mx_thumbs_')
AD = os.path.join(TMP, 'cache')
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', 'stems', 'analyses', '_camstrip',
                                                     '_shots'))
MAN = os.path.join(OUT, 'thumbs.json')
LOOK_ROOM = {'IRIS_WALL': 'SM_IRISWALL'}      # (v50: Looks lit only by their preset's room -> that preset)
try:
    man = json.load(open(MAN))
except Exception:
    man = {'presets': {}, 'looks': {}}


def log(*a):
    print('MXTHUMB', *a, flush=True)


def strip(kind, key, frames):
    """Render the frames and lay them side by side into <OUT>/<kind>/<key>.jpg (the PNGs as rendered, graded)."""
    sc = bpy.context.scene
    r = sc.render
    tiles = []
    for n, f in enumerate(frames):
        sc.frame_set(f)
        p = os.path.join(TMP, '%s_%02d.png' % (key, n))
        r.filepath = p
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(p, check_existing=False)
        px = np.empty(W * H * 4, np.float32)
        im.pixels.foreach_get(px)
        bpy.data.images.remove(im)
        tiles.append(px.reshape(H, W, 4))
    s = np.concatenate(tiles, axis=1)
    s[..., 3] = 1.0
    img = bpy.data.images.new('mx_thumb_strip', W * len(tiles), H, alpha=False, float_buffer=False)
    img.pixels.foreach_set(s.ravel())
    os.makedirs(os.path.join(OUT, kind), exist_ok=True)
    dst = os.path.join(OUT, kind, key + '.jpg')
    img.filepath_raw = dst + '.part.jpg'
    img.file_format = 'JPEG'
    img.save()
    bpy.data.images.remove(img)
    os.replace(dst + '.part.jpg', dst)
    lum = float((s[..., :3] @ np.array([0.2126, 0.7152, 0.0722], np.float32)).mean())
    return dst, lum


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, defaults, output
    from mixxer.viz import envs, groups, layers, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    fps = info['fps']
    start = int(bpy.data.objects['MX_DATA_Chan'].get('mx_start', sc.frame_start))
    bars = list(info.get('bars') or [])
    secs = info.get('sections', [])
    drops = [s for s in secs if s.get('drop_start') or s.get('label') == 'Drop'] or secs[1:2] or secs[:1]
    d0 = float(drops[0]['start']) if drops else 30.0
    bar_len = (bars[-1] - bars[1]) / max(1, len(bars) - 2) if len(bars) > 2 else 2.0
    f0 = start + int(round((d0 + float(OPT.get('at', 0.25)) * bar_len) * fps))
    frames = [f0 + n * STEP for n in range(NF)]
    man['window'] = {'song': info.get('name'), 'drop_s': round(d0, 3), 'frames': frames, 'fps': fps, 'size': [W, H],
                     'step': STEP}
    r = sc.render
    kinds = ['looks', 'presets'] if OPT.get('kind', 'both') == 'both' else [OPT['kind']]
    want = [k for k in (OPT.get('keys') or '').split(',') if k]
    for kind in kinds:
        if kind == 'looks':
            keys = [k for _t, ks in layers.LOOK_GROUPS for k in ks if k in layers.LOOKS]
            keys = list(dict.fromkeys(keys))
        else:
            keys = [k for k in defaults.ORDER if k in defaults.PRESETS]
        if want:
            keys = [k for k in keys if k in want]
        if kind == 'looks':                        # (v50: the ones shown in their preset's room last)
            keys = [k for k in keys if k not in LOOK_ROOM] + [k for k in keys if k in LOOK_ROOM]
        if OPT.get('missing'):
            keys = [k for k in keys if not os.path.exists(os.path.join(OUT, kind, k + '.jpg'))]
        log(kind, len(keys), 'to render')
        if kind == 'looks':
            envs.apply_env('VOID')
        for key in keys:
            t = time.time()
            try:
                if kind == 'looks':
                    layers.apply_look(key)
                    room = (defaults.PRESETS.get(LOOK_ROOM.get(key)) or (None,) * 5)[4]
                    if room and room.get('rig'):     # (v50: lit by its preset's room)
                        from mixxer.viz import rigs
                        r_ = room['rig']
                        rigs.apply(*((r_, None) if isinstance(r_, str) else (r_[0], r_[1])))
                    envs.apply_camera_hint()
                    layers.rewire_all()
                    label = layers.LOOKS[key][0]
                else:
                    defaults.apply(key, sc)
                    label = defaults.PRESETS[key][0]
                ta = time.time() - t
                output._set(r.image_settings, 'media_type', 'IMAGE')
                r.image_settings.file_format = 'PNG'
                r.image_settings.color_mode = 'RGB'
                r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, 100
                sc.eevee.taa_render_samples = int(OPT.get('samples', 12))
                dst, lum = strip(kind, key, frames)
                man.setdefault(kind, {})[key] = {'label': label, 'made': time.strftime('%Y-%m-%d %H:%M'),
                                                 'apply_s': round(ta, 2), 'secs': round(time.time() - t, 1),
                                                 'mean': round(lum, 4)}
                log(kind, key, 'in %.1f s' % (time.time() - t), 'mean %.3f' % lum)
            except Exception:
                man.setdefault('errors', []).append('%s %s: %s' % (kind, key, traceback.format_exc()[-600:]))
                log('ERROR', kind, key, traceback.format_exc())
            with open(MAN + '.part', 'w') as fh:
                json.dump(man, fh, indent=1)
            os.replace(MAN + '.part', MAN)
except Exception:
    log('ERROR', traceback.format_exc())
finally:
    shutil.rmtree(TMP, ignore_errors=True)
log('DONE')
