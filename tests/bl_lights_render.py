"""Renders of the Lights track's lights on a real song (Wraith, 174 BPM), EEVEE in the background:

  - 8 frames round a Ring Flash hit at 25 % with motion blur on (8 steps, the shutter at 0.5, Center): the lights'
    share of the picture (with them minus without them, Light Power 0) is brightest on the hit's own frame
  - 4 s of the Metal kit (K3) at 240, rendered small: the flash meter passes (broadcast; WCAG's word too)
  - a busy stretch (the drum kit, Kick & Snare and Phrase Flash at once) at 1920 x 1080: the same picture in Blender's
    usual 512 MB shadow pool as in the 2 GB Mixxer sets with light blocks, so even the usual pool holds every lit
    light's shadows (at Blender's 1 mm shadow pixels it can't, and the render comes out wrong)

Uses the GPU: not while something else renders.

Blender -b --factory-startup --python bl_lights_render.py -- <src> <analysis_dir> <out_dir>
"""
import json
import os
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
os.makedirs(OUT, exist_ok=True)
FAV = os.path.join(OUT, 'favourite_shots.json')
if os.path.exists(FAV):
    os.remove(FAV)
os.environ['MX_FAV_FILE'] = FAV
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', '_camstrip'))
res = {'errors': [], 'checks': {}}


def log(*a):
    print('MXLRENDER', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, sectioncams as SCM, transport
    from mixxer.lights import blocks as LB, build, flashmeter as FM, presets, rigs as RG
    from mixxer.viz import groups, layers, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    sc.mixxer.cache_dir = os.path.join(OUT, 'shotcache')
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    layers.apply_look('RIBBONS')
    SCM.sync(sc)
    SCM.fit_subject(sc)
    lt = sc.mixxer_lights
    fps = transport.fps(sc)
    r = sc.render
    r.engine = 'BLENDER_EEVEE'
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGB'
    sc.eevee.taa_render_samples = 8

    def lum(path):
        img = bpy.data.images.load(path, check_existing=False)
        try:
            w, h = img.size
            px = np.empty(w * h * 4, dtype=np.float32)
            img.pixels.foreach_get(px)
        finally:
            bpy.data.images.remove(img)
        return FM.luminance(px.reshape(-1, 4)[:, :3])

    def render(frame, tag):
        sc.frame_set(int(frame))
        p = os.path.join(OUT, '%s_%05d.png' % (tag, int(frame)))
        r.filepath = p
        bpy.ops.render.render(write_still=True)
        return p

    # ------------------------------------------------------------------ the hit's frame is the brightest
    u = LB.add_block(sc, 24.0, 28.0, {'code': 'L1', 'preset': '', 'trigger': 'OWN', 'pace': '120'})
    build.apply(sc)
    hits = sorted({f for f, k in build.hits_by_block(sc).get(u, []) if str(k).startswith('big')})
    f = hits[len(hits) // 2]
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1920, 1080, 25
    r.use_motion_blur = True
    r.motion_blur_shutter = 0.5
    r.motion_blur_position = 'CENTER'
    if hasattr(sc.eevee, 'motion_blur_steps'):
        sc.eevee.motion_blur_steps = 8
    t0 = time.time()
    on, off = [], []
    frames = list(range(f - 3, f + 5))
    for g in frames:
        lt.power = 1.0
        on.append(float(lum(render(g, 'on')).mean()))
        lt.power = 0.0
        off.append(float(lum(render(g, 'off')).mean()))
    lt.power = 1.0
    share = [a - b for a, b in zip(on, off)]
    log('frames', frames, 'hit', f, 'share', [round(x, 5) for x in share], '%.0f s' % (time.time() - t0))
    check('motion blur on (8 steps): the lights\' share of the picture brightest on the hit\'s own frame',
          frames[int(np.argmax(share))] == f and share[frames.index(f)] > 0.0,
          frames[int(np.argmax(share))], f)
    check('...and nothing rising in front of it (the frame before darker than the hit)',
          share[frames.index(f) - 1] < share[frames.index(f)])

    # ------------------------------------------------------------------ 4 s of the Metal kit at 240: the meter
    LB.clear(sc)
    b0 = 40.0
    b1 = b0 + 4.0
    u = LB.add_block(sc, b0, b1, {'code': 'K3', 'preset': '', 'trigger': 'OWN', 'pace': '240'})
    build.apply(sc)
    F0 = transport.start_frame(sc) + int(transport.time_at_bar(sc, b0) * fps)
    n = int(round(4.0 * fps))
    r.use_motion_blur = False
    r.resolution_x, r.resolution_y, r.resolution_percentage = 192, 108, 100
    t0 = time.time()
    Y = np.stack([lum(render(F0 + k, 'k3')) for k in range(n)])
    m = FM.meter(Y, fps)
    log('K3 at 240: %d frames in %.0f s' % (n, time.time() - t0), {k: v for k, v in m.items() if not k.endswith(
        '_curve')}, 'big hits', len([1 for f_, k in build.hits_by_block(sc).get(u, []) if str(k).startswith('big')]))
    check('4 s of the Metal kit at 240: the flash meter passes (broadcast)', m['broadcast'] == 'pass',
          m['area_over'], m['worst_flashes_per_s'], m['wcag'])
    # ------------------------------------------------------------------ a busy stretch at 1920 x 1080: the pool holds it
    LB.clear(sc)
    build.HOLD['on'] = True
    try:
        us = {pid: LB.add_block(sc, a, e, presets.fields_for(pid))
              for pid, a, e in (('D9', 80.0, 90.0), ('D4', 80.0, 90.0), ('L19', 82.0, 90.0))}
    finally:
        build.HOLD['on'] = False
    build.apply(sc)
    hb = sorted({f_ for f_, k in build.hits_by_block(sc).get(us['L19'], []) if str(k).startswith('big')})
    fb = hb[1] + 1
    sc.frame_set(fb)
    lit = sum(1 for o in RG.objects() if o.type == 'LIGHT' and o.get('mx_lev', 0.0) > 0.0)
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1920, 1080, 100
    pool_m = sc.eevee.shadow_pool_size                     # (Mixxer's, with light blocks: 2048 MB)
    t0 = time.time()
    sc.eevee.shadow_pool_size = '512'                      # (Blender's usual)
    y0 = lum(render(fb, 'busy'))
    sc.eevee.shadow_pool_size = pool_m
    y1 = lum(render(fb, 'busy_bigpool'))
    dy = np.abs(y0 - y1)
    log('busy frame', fb, 'lit', lit, 'pool 512 vs', pool_m, 'mean', round(float(y0.mean()), 4),
        round(float(y1.mean()), 4), 'diff mean %.5f p99 %.4f' % (dy.mean(), np.percentile(dy, 99)),
        '%.0f s' % (time.time() - t0))
    check('a busy stretch (%d lights lit) at 1920 x 1080: the same picture in Blender\'s usual 512 MB shadow pool as '
          'in Mixxer\'s 2 GB (the 10 cm shadow pixels fit it)' % lit, lit >= 15 and pool_m == '2048' and
          dy.mean() < 0.002 and np.percentile(dy, 99) < 0.02, round(float(dy.mean()), 5),
          round(float(np.percentile(dy, 99)), 4), pool_m)
    for p in os.listdir(OUT):
        if p.startswith(('k3_', 'off_', 'busy')) and p.endswith('.png'):
            os.remove(os.path.join(OUT, p))
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())

n_ok = sum(1 for v in res['checks'].values() if v)
log('RESULT pass %d fail %d errors %d' % (n_ok, len(res['checks']) - n_ok, len(res['errors'])))
with open(os.path.join(OUT, 'results.json'), 'w') as f:
    json.dump(res, f, indent=1)
