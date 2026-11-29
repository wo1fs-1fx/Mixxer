"""Tool (not a test): render v27's default Presets on a song for the review page: per preset a poster (PNG) and a
clip (MP4 with the song's audio) over the same window of the song, by default from one bar before its first drop to
a few seconds into it, so every clip shows the build turning into the drop.

Blender -b --factory-startup --python tool_v27_previews.py -- <src> <analysis_dir> <out_dir>
        [--keys KEY,KEY,...] [--pct 50] [--samples 16] [--secs 7] [--before 1] [--drop 1]
        [--poster-pct 100] [--poster-samples 48] [--poster-at 1.5] [--what both|posters|clips]
        [--looks KEY,KEY,... [--env VOID]]   (Looks instead of presets: each Look in one set)
        [--specs FILE.json]   ({KEY: {"label": ..., "artist": ..., spec ...}}: draft presets, rendered like the rest)
        [--shots BPM|AUTO|DRUM [--inside 1|0] [--suffix _CAMS]]   (v32: with section cameras on the clip - Auto
        Shots' BPM Cameras, Auto Shots, or Drum Cam on the kicks - Fly-Through Inside on or off; the files named
        <KEY><suffix>)

--before  bars before the drop the clip starts; --drop which drop (1: the first); --poster-at bars into the drop.
Writes <out_dir>/<KEY>.mp4, <KEY>.png and previews.json (what each file shows, how long it took). The song's
folder is copied first (without its stems: the sound strips read the song where it is), so it is never written to.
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
RES_P = os.path.join(OUT, 'previews.json')
try:
    res = json.load(open(RES_P))
except Exception:
    res = {'items': {}, 'errors': []}


def log(*a):
    print('MXPREV', *a, flush=True)


def save():
    with open(RES_P, 'w') as fh:
        json.dump(res, fh, indent=1)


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
    chan = bpy.data.objects['MX_DATA_Chan']
    start = int(chan.get('mx_start', sc.frame_start))
    bars = list(info.get('bars') or [])
    secs = info.get('sections', [])
    drops = [s for s in secs if s.get('drop_start') or s.get('label') == 'Drop'] or secs[1:2] or secs[:1]
    dn = max(1, int(OPT.get('drop', 1)))
    d0 = float(drops[min(dn, len(drops)) - 1]['start']) if drops else 30.0
    bar_len = (bars[-1] - bars[1]) / max(1, len(bars) - 2) if len(bars) > 2 else 2.0
    t0 = max(0.0, d0 - float(OPT.get('before', 1)) * bar_len)
    t1 = t0 + float(OPT.get('secs', 7))
    tp = d0 + float(OPT.get('poster-at', 1.5)) * bar_len
    f0, f1, fpost = start + int(round(t0 * fps)), start + int(round(t1 * fps)), start + int(round(tp * fps))
    res['window'] = {'drop_s': round(d0, 3), 'clip_s': [round(t0, 3), round(t1, 3)], 'poster_s': round(tp, 3),
                     'frames': [f0, f1], 'poster_frame': fpost, 'fps': fps, 'bar_s': round(bar_len, 4),
                     'song': info.get('name')}
    from mixxer.viz import envs, layers
    LOOKS = [k for k in (OPT.get('looks') or '').split(',') if k in layers.LOOKS]
    if LOOKS:
        envs.apply_env(OPT.get('env', 'VOID'))
    if OPT.get('specs'):                                   # draft presets (the rigs and presets being tuned)
        for k_, sp_ in json.load(open(OPT['specs'])).items():
            sp_ = dict(sp_)
            defaults.preset(k_, sp_.pop('label', k_), sp_.pop('artist', 'Draft'), sp_.pop('icon', 'NONE'),
                            sp_.pop('desc', ''), **sp_)
    keys = LOOKS or [k for k in (OPT.get('keys') or ','.join(defaults.ORDER)).split(',') if k in defaults.PRESETS]
    what = OPT.get('what', 'both')
    log('song', info.get('name'), 'drop', round(d0, 2), 'clip', round(t0, 2), round(t1, 2), 'keys', keys)
    SUF = OPT.get('suffix', '_CAMS' if OPT.get('shots') else '')
    for key in keys:
        t = time.time()
        item = res['items'].setdefault(key + SUF, {})
        try:
            if LOOKS:
                layers.apply_look(key)
                envs.apply_camera_hint()
                layers.rewire_all()
                item.update({'label': layers.LOOKS[key][0], 'desc': layers.LOOKS[key][1], 'look': True,
                             'apply_s': round(time.time() - t, 2)})
            else:
                defaults.apply(key, sc)
                item.update({'label': defaults.PRESETS[key][0], 'artist': defaults.PRESETS[key][1],
                             'desc': defaults.PRESETS[key][3], 'apply_s': round(time.time() - t, 2)})
            if OPT.get('shots'):                      # (v32: the section cameras on it)
                from mixxer import sectioncams as SCM
                st_ = sc.mixxer_shots
                st_.fit_look = True
                st_.fly_inside = OPT.get('inside', '1') != '0'
                if OPT['shots'] == 'DRUM':
                    n_ = SCM.drum_fill(sc, preset='KICK', overwrite=True, wait=True)
                else:
                    n_ = SCM.auto_fill(sc, overwrite=True, kind=None if OPT['shots'] == 'AUTO' else OPT['shots'],
                                       wait=True)
                SCM.apply(sc, wait=True)
                item.update({'shots': OPT['shots'], 'inside': bool(st_.fly_inside), 'cameras': n_,
                             'fly': SCM.fly_axis(sc) is not None})
            r = sc.render
            if what in ('both', 'posters'):
                t2 = time.time()
                output._set(r.image_settings, 'media_type', 'IMAGE')
                r.image_settings.file_format = 'PNG'
                r.image_settings.color_mode = 'RGB'
                r.resolution_percentage = int(OPT.get('poster-pct', 100))
                sc.eevee.taa_render_samples = int(OPT.get('poster-samples', 48))
                sc.frame_set(fpost)
                r.filepath = os.path.join(OUT, key + SUF + '.png')
                bpy.ops.render.render(write_still=True)
                item['poster'] = key + SUF + '.png'
                item['poster_s'] = round(time.time() - t2, 1)
                log('poster', key, item['poster_s'], 's')
            if what in ('both', 'clips'):
                t3 = time.time()
                r.resolution_percentage = int(OPT.get('pct', 50))
                sc.eevee.taa_render_samples = int(OPT.get('samples', 16))
                output._video(r, False)
                sc.frame_start, sc.frame_end = f0, f1
                base = os.path.join(OUT, '_clip_' + key + SUF + '_')
                for p in glob.glob(base + '*'):
                    os.replace(p, p + '.old')
                r.filepath = base
                bpy.ops.render.render(animation=True)
                made = sorted(glob.glob(base + '*.mp4'), key=os.path.getmtime)
                if made:
                    os.replace(made[-1], os.path.join(OUT, key + SUF + '.mp4'))
                    item['clip'] = key + SUF + '.mp4'
                item['clip_s'] = round(time.time() - t3, 1)
                item['per_frame_s'] = round(item['clip_s'] / max(1, f1 - f0 + 1), 3)
                log('clip', key, item['clip_s'], 's')
            if OPT.get('shots'):
                SCM.clear(sc)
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
