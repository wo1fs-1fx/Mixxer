"""Background test for Mixxer v2: new Looks, environments, audio reactions, section edits, channel re-detect,
icon names. Renders one frame per Look / environment.

Blender -b --factory-startup --python bl_v2.py -- <src> <analysis_dir> <out_dir> [seconds] [what]
what: comma list of looks,envs,mods,sections,rechannel,icons (default all)
"""
import json
import os
import re
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD, OUT = argv[0], argv[1], argv[2]
T_SONG = float(argv[3]) if len(argv) > 3 else 44.0
WHAT = set((argv[4] if len(argv) > 4 else 'looks,envs,mods,sections,rechannel,icons').split(','))
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

os.makedirs(OUT, exist_ok=True)
res = {'errors': []}


def log(*a):
    print('MXV2', *a, flush=True)


def measure(path):
    im = bpy.data.images.load(path, check_existing=False)
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    a = a.reshape(-1, 4)[:, :3]
    Y = a @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    return {'mean': round(float(Y.mean()), 3), 'dark<.15': round(float((Y < 0.15).mean()), 2),
            'p99.5': round(float(np.percentile(Y, 99.5)), 2)}


def render(name):
    sc = bpy.context.scene
    sc.render.filepath = os.path.join(OUT, name + '.png')
    t = time.time()
    bpy.ops.render.render(write_still=True)
    m = measure(sc.render.filepath)
    log('render', name, '%.1fs' % (time.time() - t), m)
    return m


def zmax(o):
    dg = bpy.context.evaluated_depsgraph_get()
    eo = o.evaluated_get(dg)
    me = eo.to_mesh()
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', co)
    eo.to_mesh_clear()
    co = co.reshape(-1, 3)
    return (round(float(co[:, 2].max()), 3), round(float(np.abs(co[:, 0]).max()), 3)) if len(co) else (0, 0)


try:
    import mixxer
    mixxer.register()
    from mixxer import bake
    from mixxer.viz import envs, groups, layers, modulate, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    sc.render.resolution_percentage = 50
    sc.eevee.taa_render_samples = 16
    F = sc.frame_start + int(T_SONG * info['fps'])
    log('song', info['name'], 'frames', sc.frame_start, sc.frame_end, 'F', F)

    if 'icons' in WHAT:
        valid = set(bpy.types.UILayout.bl_rna.functions['label'].parameters['icon'].enum_items.keys())
        used = set()
        for root, _, files in os.walk(os.path.join(SRC, 'mixxer')):
            for fn in files:
                if fn.endswith('.py'):
                    txt = open(os.path.join(root, fn)).read()
                    used |= set(re.findall(r"icon=['\"]([A-Z0-9_]+)['\"]", txt))
                    used |= set(re.findall(r"icon_value", txt) and [])
        for k, v in layers.LOOKS.items():
            used.add(v[2])
        for k, v in envs.ENVS.items():
            used.add(v[2])
        from mixxer import audioview, ui
        used |= {m[3] for m in audioview.MODES} | {s[3] for s in ui.SECTIONS} | {'IPO_SINE'}
        bad = sorted(u for u in used if u not in valid and u != 'NONE')
        log('icons used', len(used), 'invalid', bad)
        res['bad_icons'] = bad

    if 'looks' in WHAT:
        envs.apply_env('VOID')
        keys = [k for k in layers.LOOKS] if os.environ.get('MX_ALL_LOOKS') else \
            ['SPIRAL', 'WALL', 'PULSE', 'TERRAIN', 'HALO', 'STEREO', 'DUO', 'EQ']
        for k in keys:
            try:
                layers.apply_look(k)
                sc.frame_set(F)
                counts = {o.name: zmax(o) for o in layers.layer_objects()}
                cam = sc.camera
                log('look', k, counts, 'cam', [round(v, 2) for v in cam.matrix_world.translation])
                res['look_' + k] = render('look_' + k)
            except Exception:
                tb = traceback.format_exc()
                log('LOOK_FAILED', k, tb)
                res['errors'].append(tb)

    if 'envs' in WHAT:
        layers.apply_look(os.environ.get('MX_ENV_LOOK', 'RIBBONS'))
        only = [x for x in os.environ.get('MX_ENVS', '').split(',') if x]
        for k in (only or envs.ORDER):
            try:
                t = time.time()
                envs.apply_env(k)
                sc.frame_set(F)
                log('env', k, 'built %.2fs' % (time.time() - t), 'objects', len(envs.env_objects()),
                    'knobs', list(envs.ctrl().get('mx_knobs', [])) if envs.ctrl() else None)
                res['env_' + k] = render('env_' + k)
                if os.environ.get('MX_ENV_FRAMED'):
                    c = bpy.data.objects['MX_CamCtrl']
                    keep = {kk: c[kk] for kk in ('height', 'target_z', 'radius', 'lens')}
                    bpy.ops.mixxer.frame_env()
                    sc.frame_set(F)
                    res['envf_' + k] = render('envf_' + k)
                    for kk, vv in keep.items():
                        c[kk] = vv
                    c.update_tag()
            except Exception:
                tb = traceback.format_exc()
                log('ENV_FAILED', k, tb)
                res['errors'].append(tb)
        envs.apply_env('VOID')

    if 'mods' in WHAT:
        layers.apply_look('RIBBONS')
        o = layers.layer_objects()[0]
        m = layers.viz_mod(o)
        ch = np.empty(len(bpy.data.objects['MX_DATA_Chan'].data.vertices), np.float32)
        bpy.data.objects['MX_DATA_Chan'].data.attributes['ch_kick'].data.foreach_get('value', ch)
        f_hi = int(np.argmax(ch[int(T_SONG * info['fps']):int(T_SONG * info['fps']) + 96])) + \
            int(T_SONG * info['fps']) + sc.frame_start
        f_lo = f_hi + 4
        th0 = layers.get_input(m, 'Thickness')
        rec = modulate.add(o, 'input:Thickness', 'kick', amount=0.08)
        rec2 = modulate.add(o, 'obj:scale', 'bass', amount=0.2)
        rec3 = modulate.add(o, 'mat:MX Glow', 'snare')
        sc.frame_set(f_hi)
        v_hi = layers.get_input(m, 'Thickness')
        sc.frame_set(f_lo)
        v_lo = layers.get_input(m, 'Thickness')
        log('mods', modulate.mods(o), 'thickness at kick', round(v_hi, 4), 'after', round(v_lo, 4), 'base',
            round(th0, 4), 'scale', tuple(round(x, 3) for x in o.scale))
        res['mod_thickness'] = (v_hi, v_lo)
        bad = []
        for idb in [o, layers.get_input(m, 'Material').node_tree]:
            ad = idb.animation_data
            if ad:
                for fc in ad.drivers:
                    if not fc.driver.is_valid or not fc.driver.is_simple_expression:
                        bad.append((idb.name, fc.data_path, fc.driver.expression))
        log('mod drivers invalid', bad)
        res['mod_bad'] = bad
        modulate.remove(o, rec['id'])
        modulate.remove(o, rec2['id'])
        modulate.remove(o, rec3['id'])
        sc.frame_set(f_hi)
        log('mods removed', modulate.mods(o), 'thickness', round(layers.get_input(m, 'Thickness'), 4), 'scale',
            tuple(round(x, 3) for x in o.scale))

    if 'sections' in WHAT:
        song = bake.song(sc)
        secs = [dict(s) for s in song['sections']]
        log('sections before', [(round(s['start'], 1), s['label']) for s in secs])
        f_test = sc.frame_start + int(secs[1]['start'] * info['fps']) + 10 if len(secs) > 1 else F
        sc.frame_set(f_test)
        drop_before = float(bpy.data.objects['AUDIO_CTRL']['drop'])
        secs[1]['label'] = 'Drop' if secs[1]['label'] != 'Drop' else 'Break'
        bake.set_sections(sc, secs)
        sc.frame_set(f_test + 1)
        sc.frame_set(f_test)
        drop_after = float(bpy.data.objects['AUDIO_CTRL']['drop'])
        log('section 2 relabelled', secs[1]['label'], 'drop channel', drop_before, '->', drop_after,
            'markers', [m.name for m in sc.timeline_markers][:6])
        res['sections_drop'] = (drop_before, drop_after)

    if 'rechannel' in WHAT:
        from mixxer.engine import analyze
        tmp = os.path.join(OUT, 'rechannel_copy')
        if os.path.exists(tmp):
            shutil.rmtree(tmp)
        shutil.copytree(AD, tmp, ignore=shutil.ignore_patterns('stems', '*.wav'))
        meta = json.load(open(os.path.join(tmp, 'analysis.json')))['channels']['kick']
        out = {}
        for sens in (0.2, 0.85):
            spec = {k: v for k, v in meta.items() if k not in ('hits', 'hit_times', 'hit_strengths')}
            spec['sensitivity'] = sens
            t = time.time()
            names = analyze.rechannel(tmp, [spec])
            hits = json.load(open(os.path.join(tmp, 'analysis.json')))['channels']['kick']['hits']
            out[sens] = hits
            log('rechannel kick sensitivity', sens, '->', hits, 'hits', names, '%.1fs' % (time.time() - t))
        res['rechannel'] = out
except Exception:
    tb = traceback.format_exc()
    log('FAILED', tb)
    res['errors'].append(tb)
json.dump(res, open(os.path.join(OUT, 'result.json'), 'w'), indent=1, default=str)
log('DONE', 'errors', len(res['errors']))
