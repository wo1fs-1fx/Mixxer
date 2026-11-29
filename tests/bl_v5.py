"""Background test for the sets (each builds; leaving one puts the house look back), Visual FX presets, Song Scenes
and chord colours (v23: the old bright sets are gone; the artists' sets render in bl_styles.py).

Blender -b --factory-startup --python bl_v5.py -- <src> <analysis_dir> <out_dir> [render_pct]
The analysis folder is copied into out_dir first. Writes vfx_GLITCH.png, chord_colors.png and result.json.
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
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files'))
res = {'errors': [], 'checks': {}, 'renders': {}}


def log(*a):
    print('MXV5', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def img_stats(path):
    im = bpy.data.images.load(path, check_existing=False)
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    a = a.reshape(-1, 4)[:, :3]
    lum = 0.2126 * a[:, 0] + 0.7152 * a[:, 1] + 0.0722 * a[:, 2]
    sat = a.max(axis=1) - a.min(axis=1)
    return float(lum.mean()), float(sat.mean())


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, fx, scenes, vfx, vfxpresets
    from mixxer.viz import envs, groups, layers, materials, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    layers.apply_look('RIBBONS')
    sc.render.resolution_percentage = PCT
    sc.eevee.taa_render_samples = 12
    fps = info['fps']
    secs = info.get('sections', [])
    drop = next((s for s in secs if s.get('label') == 'Drop'), secs[len(secs) // 2] if secs else None)
    F = sc.frame_start + int(((drop['start'] + 4.0) if drop else 40.0) * fps)
    exp0 = float(sc.get('mx_exposure', -0.2))
    # ------------------------------------------------------------------ every set builds (the artists' sets render in
    # bl_styles.py); leaving one puts the house world, grade and accent back
    for k in envs.ORDER:
        t = time.time()
        envs.apply_env(k)
        n = len(envs.env_objects())
        ok = sc.get('mx_env') == k
        check('set %s builds' % k, ok and (n > 0 or k in ('VOID', 'TRANSPARENT')), n, '%.2fs' % (time.time() - t))
    layers.apply_look('RIBBONS')
    envs.apply_env('VOID')
    check('back to Void: the black world again', not sc.get('mx_sky') and sc.world.node_tree.nodes.get('MX Sky') is None
          and sc.world.node_tree.nodes.get('MX Reflections') is not None)
    check('... the house grade again', abs(float(sc.get('mx_exposure', -0.2)) - exp0) < 1e-6 and
          'mx_post_before' not in sc.keys(), sc.get('mx_exposure'))
    check('... and the house accent again', sc.get('mx_palette') == 'BLOOD', sc.get('mx_palette'))
    envs.apply_env('CRYPT')
    check('Candle Crypt brings the ember accent', sc.get('mx_palette') == 'EMBER', sc.get('mx_palette'))
    envs.apply_env('MONOLITH')
    check('Monolith Hall: the steel accent (from the ember one)', sc.get('mx_palette') == 'STEEL', sc.get('mx_palette'))
    envs.apply_env('VOID')
    check('Void again: the house accent comes back', sc.get('mx_palette') == 'BLOOD', sc.get('mx_palette'))
    # ------------------------------------------------------------------ Visual FX presets
    for k in vfxpresets.ORDER:
        made = vfxpresets.apply(k)
        nt = vfx.comp_tree(sc)
        nodes = [n for n in nt.nodes if n.name.startswith('MXV ')] if nt else []
        want = len(vfxpresets.PRESETS[k][2])
        chans = [str(fx.fx_obj().get(fx.pkey(it['id'], 'ch'), '')) for it in made]
        ac = bpy.data.objects['AUDIO_CTRL']
        check('VFX preset %s' % k, len(made) == want and len(nodes) == want and
              all(c in ac.keys() or c == '' for c in chans), len(made), len(nodes), chans)
    vfxpresets.apply('GLITCH')
    sc.frame_set(F)
    p = os.path.join(OUT, 'vfx_GLITCH.png')
    sc.render.filepath = p
    bpy.ops.render.render(write_still=True)
    vfxpresets.clear()
    vfx.sync(sc)
    nt = vfx.comp_tree(sc)
    check('no Visual FX after Clear', not [n for n in nt.nodes if n.name.startswith('MXV ')])
    # ------------------------------------------------------------------ Song Scenes: camera follows the arrangement
    cam = bpy.data.objects['MX_CamCtrl']
    base_r = float(cam['radius'])
    n = scenes.section_cameras(sc, True)
    by = {}
    for s in secs:
        f = sc.frame_start + int((s['start'] + 0.5) * fps)
        sc.frame_set(f)
        by.setdefault(s['label'], []).append((int(cam.evaluated_get(bpy.context.evaluated_depsgraph_get())['mode']),
                                              round(float(cam.evaluated_get(
                                                  bpy.context.evaluated_depsgraph_get())['radius']), 2)))
    log('shots', by)
    drops = by.get('Drop', [])
    brk = by.get('Break', [])
    check('camera: one shot per section', n == len(secs), n, len(secs))
    check('the drop orbits close', drops and all(m == 0 and r < base_r for m, r in drops), drops, base_r)
    check('a break holds still and wide', not brk or all(m == 1 and r > base_r for m, r in brk), brk)
    scenes.section_cameras(sc, False)
    from mixxer.logicui import _fcurves_ro
    check('off: no camera keys, the Look\'s framing back', not [f for f in _fcurves_ro(cam)
                                                                if f.data_path.startswith('["')] and
          abs(float(cam['radius']) - base_r) < 1e-6)
    # ------------------------------------------------------------------ chord colours
    chords = [c for c in (bake.song_cached(sc) or {}).get('chords', []) if c.get('chord') not in ('N', None)]
    n = scenes.chord_colors(sc, True)
    mats = [m for m in bpy.data.materials if m.name.startswith('MX_Viz') and m.users]
    cols = set()
    want_n = len({scenes.chord_rgb(c['chord']) for c in chords})
    for c in chords:
        sc.frame_set(sc.frame_start + int((c['start'] + 0.3) * fps))
        m = mats[0].evaluated_get(bpy.context.evaluated_depsgraph_get())
        v = tuple(round(x, 3) for x in m.node_tree.nodes['MX Accent'].outputs[0].default_value[:3])
        cols.add(v)
    log('chords', len(chords), 'distinct', want_n, 'seen', len(cols))
    check('chord colours: the accent follows the chords', n > 0 and len(cols) >= min(2, want_n), n, len(cols))
    sc.frame_set(F)
    p = os.path.join(OUT, 'chord_colors.png')
    sc.render.filepath = p
    bpy.ops.render.render(write_still=True)
    scenes.chord_colors(sc, False)
    acc = tuple(round(x, 3) for x in mats[0].node_tree.nodes['MX Accent'].outputs[0].default_value[:3])
    want = tuple(round(x, 3) for x in materials.lin(materials.PALETTES['BLOOD'][0]))
    check('off: the accent colour again', acc == want and not [f for f in _fcurves_ro(mats[0].node_tree)],
          acc, want)
except Exception:
    tb = traceback.format_exc()
    log('ERROR', tb)
    res['errors'].append(('main', tb))
fails = [k for k, v in res['checks'].items() if not v]
json.dump(res, open(os.path.join(OUT, 'result.json'), 'w'), indent=1)
log('RESULT', 'PASS' if not fails and not res['errors'] else 'FAIL', fails, len(res['errors']))
