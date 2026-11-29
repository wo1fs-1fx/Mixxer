"""Background test of an FX Playlist preset in live mode (v39): the helper streams a file in real time (--file: no
permission prompt, no sound); the preset's FX Drive must follow the stream a frame at a time (fxdrive.Live), and
Stop must key it from the song again.

Blender -b --factory-startup --python bl_live_fxp.py -- <src> <analysis_dir> <out_dir> <helper> <excerpt.wav>
"""
import json
import os
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT, HELPER, WAV = argv[:5]
sys.path.insert(0, SRC)
os.environ['MX_AUDIOTAP'] = HELPER
os.environ['MX_LIVE_TEST_FILE'] = WAV
import bpy  # noqa: E402
import numpy as np  # noqa: E402

os.makedirs(OUT, exist_ok=True)
res = {'errors': [], 'checks': {}, 'info': {}}
VALUES = ('level', 'bass', 'mid', 'high', 'beat', 'phase', 'count')


def log(*a):
    print('MXLIVEFXP', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def play(sc, seconds, fps=24.0):
    """Real-time playback with dropped frames, looping the frame range; the drive's values every frame."""
    from mixxer import live
    from mixxer.viz import fxplaylist as F
    f0 = sc.frame_current
    loop = sc.frame_end - sc.frame_start + 1
    t0 = time.perf_counter()
    rec = []
    last_abs = 0
    while True:
        el = time.perf_counter() - t0
        if el >= seconds:
            break
        n_abs = max(last_abs + 1, int(el * fps))
        f = sc.frame_start + (f0 - sc.frame_start + n_abs) % loop
        sc.frame_set(f)
        last_abs = n_abs
        if n_abs % 5 == 0:
            live._watch()
        d = F.drive_object(sc)
        rec.append({k: float(d[k]) for k in VALUES} if d is not None else {})
        w = t0 + (n_abs + 1) / fps - time.perf_counter()
        if w > 0:
            time.sleep(w)
    return rec


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, defaults, live
    from mixxer.viz import groups, fxplaylist as F, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    sc.render.fps = 24
    ctx = bpy.context
    AD = os.path.join(OUT, 'cache')
    if os.path.exists(AD):
        shutil.rmtree(AD)
    shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', 'stems', 'analyses'))
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    defaults.apply('FXP_PLEXUS', sc)
    d0 = F.drive_object(sc)
    n_keys = len(d0.animation_data.action.layers[0].strips[0].channelbags[0].fcurves[0].keyframe_points) \
        if d0 is not None and d0.animation_data and d0.animation_data.action else 0
    check('Plexus Pulse on the song: its FX Drive keyed from it (%d keys)' % n_keys,
          d0 is not None and n_keys == int(info['n_frames']))
    sc.mixxer_live.loop_frames = 240
    ok, msg = live.start(ctx, 'FILE:' + WAV)
    log('start', ok, msg)
    t0 = time.time()
    while live.L.an is None and time.time() - t0 < 10:
        live._watch()
        time.sleep(0.1)
    rec = play(sc, 12.0)
    d = F.drive_object(sc)
    v = {k: np.array([r.get(k, 0.0) for r in rec]) for k in VALUES}
    res['info']['live'] = {k: [round(float(v[k].min()), 3), round(float(v[k].mean()), 3), round(float(v[k].max()), 3)]
                           for k in VALUES}
    ph = v['phase']
    check('Live: the song\'s keys set aside, the FX Drive follows the stream (level up to %.2f, %d beats in 12 s, '
          'the clock %.2f -> %.2f, never back)' % (float(v['level'].max()), int(v['count'].max() - v['count'].min()),
                                                   float(ph[0]), float(ph[-1])),
          d is not None and (d.animation_data is None or d.animation_data.action is None) and
          float(v['level'].max()) > 0.3 and float(v['level'].std()) > 0.02 and float(v['beat'].max()) > 0.9 and
          v['count'].max() - v['count'].min() >= 4 and float(ph[-1]) > float(ph[0]) + 2.0 and
          bool((np.diff(ph) >= -1e-6).all()), res['info']['live'])
    # the preset follows: a driven input moves with the live bass
    po = next(o for o in bpy.data.collections[F.COLL].all_objects if o.type == 'MESH' and o.modifiers)
    md = po.modifiers[0]
    ident = next(it.identifier for it in md.node_group.interface.items_tree
                 if it.item_type == 'SOCKET' and it.in_out == 'INPUT' and it.name == 'Link Distance')
    sc.frame_set(sc.frame_current + 1)
    bpy.context.view_layer.update()            # (the values live wrote on this frame, through the drivers)
    ld = float(getattr(md.properties.inputs, ident).value)
    check('... and Plexus Pulse follows the live drive (Link Distance %.3f = 0.60 + 0.55 x bass %.3f)' % (
        ld, float(d['bass'])), abs(ld - (0.60 + 0.55 * float(d['bass']))) < 0.02)
    live.stop(sc, restore=True)
    d = F.drive_object(sc)
    n2 = len(d.animation_data.action.layers[0].strips[0].channelbags[0].fcurves[0].keyframe_points) \
        if d is not None and d.animation_data and d.animation_data.action else 0
    check('Stop: the FX Drive plays the song\'s values again (%d keys), the preset still on' % n2,
          n2 == int(info['n_frames']) and sc.get('mx_fxp') == 'rx_plexus' and not live.active(sc))
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
try:
    from mixxer import live as _lv
    _lv.stop(bpy.context.scene, restore=True)
except Exception:
    pass
with open(os.path.join(OUT, 'result.json'), 'w') as fh:
    json.dump(res, fh, indent=1, default=str)
n_ok = sum(1 for x in res['checks'].values() if x)
log('DONE %d/%d errors %d' % (n_ok, len(res['checks']), len(res['errors'])))
