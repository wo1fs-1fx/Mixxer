"""Tool (not a test): render a short clip of every Visualizer Effect on the Look it suits, all over the same three
seconds of the song's drop, as numbered JPEGs, for a review reel (encoded elsewhere, with the song).

Blender -b --factory-startup --python tool_vizfx_clips.py -- <src> <analysis_dir> <out_dir> [pct] [seconds] [keys]
keys: KEY,KEY,... (KEY@LOOK: on another Look). Writes <out_dir>/<KEY>/0001.jpg ... and clips.json (the window:
first frame, song seconds, fps).
"""
import json
import os
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
PCT = int(argv[3]) if len(argv) > 3 else 40
SECS = float(argv[4]) if len(argv) > 4 else 3.0
KEYS = argv[5].split(',') if len(argv) > 5 and argv[5] else None
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', 'stems', 'analyses'))

SHOW = {'PUMP': 'THORN_HALO', 'FEWLIT': 'CITY', 'TWINKLE': 'PLANET', 'BASSWARP': 'ORB', 'SPIN': 'COMETS',
        'PULSE': 'RIBBONS', 'SPHERE': 'EKG', 'ZOOM': 'SIGIL', 'ECHO': 'LISSAJOUS', 'RINGS': 'TERRAIN', 'DRAW': 'DUO',
        'HUM': 'LINES',
        # the Sim Lab's, on the line Looks
        'CURL': 'SPIRAL', 'TRAILS': 'SCOPE', 'ATTRACTOR': 'RIBBONS', 'CHAOS': 'WALL', 'PENWAVE': 'DUO',
        'WHIP': 'CROSS', 'KELP': 'STEMS', 'CHLADNI': 'LINES', 'GUSTS': 'RIBBONS', 'TESLA': 'EKG'}


# the slow ones get longer clips, starting where they start over (Chaos Pendulums let go every 8 bars, the Pendulum
# Wave lines up every 4)
SECS_OF = {'CHAOS': 7.0, 'PENWAVE': 6.0, 'KELP': 4.5, 'ATTRACTOR': 4.5}
ALIGN = {'CHAOS': 8, 'PENWAVE': 4}


def log(*a):
    print('MXCLIP', *a, flush=True)


try:
    import mixxer
    mixxer.register()
    from mixxer import bake
    from mixxer.viz import effects, groups, layers, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    fps = info['fps']
    sc.render.resolution_percentage = PCT
    sc.eevee.taa_render_samples = 16
    sc.render.image_settings.file_format = 'JPEG'
    sc.render.image_settings.quality = 90
    chan = bpy.data.objects['MX_DATA_Chan']
    start = int(chan.get('mx_start', sc.frame_start))
    a = chan.data.attributes['ch_kick']
    kick = np.empty(len(a.data), np.float32)
    a.data.foreach_get('value', kick)
    secs = info.get('sections', [])
    drop = next((s for s in secs if s.get('drop_start') or s.get('label') == 'Drop'),
                secs[len(secs) // 2] if secs else None)
    i0 = int(((drop['start'] + 4.0) if drop else 40.0) * fps)
    i0 = next((i for i in range(i0, len(kick)) if kick[i] >= 0.9), i0) - 3     # just before a kick
    n = int(round(SECS * fps))
    ab = chan.data.attributes['ch_bar']
    bar = np.empty(len(ab.data), np.float32)
    ab.data.foreach_get('value', bar)
    clips = {}
    log('window', start + i0, 'song s %.2f' % (i0 / float(fps)), n, 'frames')
    for kk in KEYS or effects.ORDER:
        k, look = (kk.split('@') + [None])[:2]          # KEY@LOOK: the effect on another Look
        look = look or SHOW[k]
        c0, cn = i0, int(round(SECS_OF.get(k, SECS) * fps)) if k in SECS_OF else n
        if k in ALIGN:                                   # two frames before it starts over
            c0 = next((i for i in range(i0 - int(4 * fps), len(bar)) if i > 0 and
                       int(np.floor(bar[i])) % ALIGN[k] == 0 and np.floor(bar[i]) != np.floor(bar[i - 1])), i0) - 2
        clips[kk] = {'first': start + c0, 'song_s': c0 / float(fps), 'frames': cn, 'look': look}
        json.dump({'first': start + i0, 'song_s': i0 / float(fps), 'fps': fps, 'frames': n, 'show': SHOW,
                   'clips': clips}, open(os.path.join(OUT, 'clips.json'), 'w'), indent=1)
        t = time.time()
        layers.apply_look(look)
        for o in layers.layer_objects():
            if o.get('mx_style') != 'PYRO':
                effects.add(o, k)
        d = os.path.join(OUT, kk.replace('@', '_'))
        os.makedirs(d, exist_ok=True)
        for j in range(cn):
            sc.frame_set(start + c0 + j)
            sc.render.filepath = os.path.join(d, '%04d.jpg' % (j + 1))
            bpy.ops.render.render(write_still=True)
        log('clip', k, look, '%.0f s' % (time.time() - t))
except Exception:
    log('ERROR', traceback.format_exc())
log('DONE')
