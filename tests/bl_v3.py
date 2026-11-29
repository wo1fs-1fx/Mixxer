"""Background test for Mixxer v3: new Looks and environments (renders), the transparent environment's alpha, My
Looks presets (capture -> save -> apply round trip), transport (position, click track), tempo engine (exact BPM,
3/4), hit quantize.

Blender -b --factory-startup --python bl_v3.py -- <src> <analysis_dir> <out_dir> [seconds] [what]
what: comma list of icons,looks,envs,alpha,presets,transport,tempo,quantize (default all)
"""
import json
import os
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD, OUT = argv[0], argv[1], argv[2]
T_SONG = float(argv[3]) if len(argv) > 3 else 44.0
WHAT = set((argv[4] if len(argv) > 4 else 'icons,looks,envs,alpha,presets,transport,tempo,quantize,logic').split(','))
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

os.makedirs(OUT, exist_ok=True)
res = {'errors': []}


def log(*a):
    print('MXV3', *a, flush=True)


def measure(path):
    im = bpy.data.images.load(path, check_existing=False)
    ch = im.channels
    a = np.empty(im.size[0] * im.size[1] * ch, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    a = a.reshape(-1, ch)
    Y = a[:, :3] @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    out = {'mean': round(float(Y.mean()), 3), 'p99.5': round(float(np.percentile(Y, 99.5)), 2)}
    if ch == 4:
        out['alpha_mean'] = round(float(a[:, 3].mean()), 3)
        out['alpha_0'] = round(float((a[:, 3] < 0.01).mean()), 3)
    return out


def render(name, rgba=False):
    sc = bpy.context.scene
    sc.render.filepath = os.path.join(OUT, name + '.png')
    sc.render.image_settings.color_mode = 'RGBA' if rgba else 'RGB'
    t = time.time()
    bpy.ops.render.render(write_still=True)
    m = measure(sc.render.filepath)
    log('render', name, '%.1fs' % (time.time() - t), m)
    return m


def step(name, fn):
    if name not in WHAT:
        return
    try:
        fn()
    except Exception:
        tb = traceback.format_exc()
        log('FAILED', name, tb)
        res['errors'].append((name, tb))


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, presets, transport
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
    sc.frame_set(F)
    log('song', info['name'], 'F', F)

    def icons():
        import re
        valid = set(bpy.types.UILayout.bl_rna.functions['label'].parameters['icon'].enum_items.keys())
        used = set()
        for root, _, files in os.walk(os.path.join(SRC, 'mixxer')):
            for fn in files:
                if fn.endswith('.py'):
                    used |= set(re.findall(r"icon=['\"]([A-Z0-9_]+)['\"]", open(os.path.join(root, fn)).read()))
        used |= {v[2] for v in layers.LOOKS.values()} | {v[2] for v in envs.ENVS.values()}
        bad = sorted(u for u in used if u not in valid and u != 'NONE')
        log('icons', len(used), 'invalid', bad)
        res['bad_icons'] = bad
    step('icons', icons)

    def looks():
        envs.apply_env('VOID')
        keys = os.environ.get('MX_LOOKS', 'TOWER,SPEC_TUNNEL,PLANET,EKG,LISSAJOUS,STEM_RINGS,CURTAIN,CROSS').split(',')
        for k in keys:
            layers.apply_look(k)
            sc.frame_set(F)
            res['look_' + k] = render('look_' + k)
    step('looks', looks)

    def envs_():
        layers.apply_look(os.environ.get('MX_ENV_LOOK', 'RIBBONS'))
        keys = os.environ.get('MX_ENVS', 'LASERS,CROWD,OCEAN,AURORA,DESERT').split(',')
        for k in keys:
            t = time.time()
            envs.apply_env(k)
            sc.frame_set(F)
            log('env', k, 'built %.2fs' % (time.time() - t), 'objects', len(envs.env_objects()))
            res['env_' + k] = render('env_' + k)
        envs.apply_env('VOID')
    step('envs', envs_)

    def alpha():
        layers.apply_look('RIBBONS')
        envs.apply_env('TRANSPARENT')
        sc.frame_set(F)
        nt = sc.compositing_node_group
        log('film transparent', sc.render.film_transparent, 'alpha node', nt.nodes.get('MX Alpha') is not None)
        res['alpha'] = render('env_TRANSPARENT', rgba=True)
        envs.apply_env('VOID')
        log('after VOID film transparent', sc.render.film_transparent)
        res['alpha_reset'] = sc.render.film_transparent
    step('alpha', alpha)

    def presets_():
        presets.PRESET_DIR = os.path.join(OUT, 'presets')
        layers.apply_look('DUO')
        envs.apply_env('BLOCKS')
        envs.ctrl()['block_glow'] = 4.5
        o = layers.layer_objects()[0]
        modulate.add(o, 'mat:MX Glow', 'kick', amount=2.5)
        layers.set_input(layers.viz_mod(o), 'Trails', 33)
        sc.mixxer.palette = 'EMBER'
        sc.frame_set(F)
        a = presets.capture(sc)
        p = presets.save(sc, 'Test Look')
        log('saved', p, 'layers', len(a['layers']), 'env', a['env'], 'mods', a['layers'][0]['mods'])
        layers.apply_look('RIBBONS')
        envs.apply_env('VOID')
        sc.mixxer.palette = 'BLOOD'
        log('listed', presets.list_presets())
        presets.apply(sc, presets.load('Test Look'))
        sc.frame_set(F)
        b = presets.capture(sc)
        diffs = []
        for la, lb in zip(a['layers'], b['layers']):
            for k, v in la['inputs'].items():
                if lb['inputs'].get(k) != v:
                    diffs.append((la['name'], k, v, lb['inputs'].get(k)))
            if la['mods'] != lb['mods']:
                diffs.append((la['name'], 'mods', la['mods'], lb['mods']))
        log('round trip: layers', len(a['layers']), len(b['layers']), 'env', a['env'], b['env'],
            'knob', a['env_knobs'].get('block_glow'), b['env_knobs'].get('block_glow'), 'palette', a['palette'],
            b['palette'], 'diffs', diffs[:6])
        res['preset_diffs'] = diffs
        res['look_preset'] = render('look_preset_roundtrip')
    step('presets', presets_)

    def transport_():
        sc.frame_set(F)
        log('position', transport.position(sc), 'bpb', transport.bpb(sc), 'bpm', transport.fmt_bpm(sc),
            'sig', transport.signature(sc))
        bt, b0 = transport.beat_times(sc)
        pth = os.path.join(OUT, 'click_test.wav')
        transport.write_click(pth, bt, b0, transport.bpb(sc), float(info['duration']))
        import wave
        w = wave.open(pth)
        log('click wav', w.getnframes() / w.getframerate(), 's', w.getnchannels(), 'ch')
        bpy.ops.mixxer.cycle(what='BARS', bars=4)
        log('cycle', sc.use_preview_range, sc.frame_preview_start, sc.frame_preview_end)
        bpy.ops.mixxer.goto(where='NEXT_BAR')
        log('next bar ->', transport.position(sc))
        res['position'] = transport.position(sc)
    step('transport', transport_)

    def tempo():
        from mixxer.engine import analyze
        src_info = json.load(open(os.path.join(AD, 'analysis.json')))
        items = [{'path': s['path'], 'role': s['role']} for s in src_info['sources'] if s.get('path')]
        tmp = os.path.join(OUT, 'tempo_run')
        if os.path.exists(tmp):
            shutil.rmtree(tmp)
        t = time.time()
        inf = analyze.run(items, tmp, fps=24, force_bpm=175.0, beats_per_bar=3)
        b = inf['beats']
        bt = np.asarray(b['beat_times'])
        log('forced 175 in 3/4: bpm', b['bpm'], 'mode', b['mode'], 'bpb', b['beats_per_bar'], 'period ms',
            round(float(np.median(np.diff(bt))) * 1000, 3), 'bars', len(inf['bars']), '%.1fs' % (time.time() - t))
        z = np.load(os.path.join(tmp, 'arrays.npz'))
        bp = z['ch_bar_pulse']
        peaks = np.where((bp[1:-1] > 0.99) & (bp[1:-1] >= bp[:-2]))[0]
        log('bar pulses', len(peaks), 'median gap frames', float(np.median(np.diff(peaks))) if len(peaks) > 2 else None,
            'expected', round(3 * 60 / 175 * 24, 2))
        res['tempo'] = (b['bpm'], b['beats_per_bar'])
    step('tempo', tempo)

    def logic():
        """The Studio's model without drawing: lanes, sends, Logic's solo / mute rules, React, automation, key
        commands, the Inspector's properties."""
        from mixxer import audioview, logicui, studio
        C = bpy.context
        sc.frame_set(F)
        D = audioview.song_data(sc)
        log('lanes', D.lanes, 'bpb', D.bpb, 'bar_len', round(D.bar_len, 3))
        for ln in D.lanes:
            log('lane', ln, 'sends', logicui.channels_of(sc, ln), 'fx', [o.name for i, o in logicui.layers_of(ln)])
        sts = audioview._strips(sc)
        nm = {k: s.name for k, s in sts.items()}
        a, b = ('drums', 'bass') if 'bass' in sts else (D.lanes[1], D.lanes[-1])

        def heard():
            return sorted(k for k, v in studio.heard_map(sc).items() if v)
        h0 = heard()
        studio.toggle_solo(sc, nm[a])
        h1 = heard()
        studio.toggle_solo(sc, nm[b])
        h2 = heard()
        studio.toggle_mute(sc, nm[b])               # while soloed: muting a soloed track silences it
        h3 = heard()
        studio.toggle_mute(sc, nm[b])
        studio.toggle_solo(sc, nm[a], exclusive=True)
        h4 = heard()
        studio.clear_solo(sc)
        h5 = heard()
        log('solo', a, h1, '+', b, h2, 'mute', b, h3, 'exclusive', a, h4, 'cleared', h5, 'monitor', studio.monitor(sc))
        stems = sorted(k for k in sts if k != 'mix')
        res['solo_rules'] = (h0 == ['mix'] and h1 == [a] and h2 == sorted([a, b]) and h3 == [a] and h4 == [a] and
                             h5 == stems and studio.monitor(sc) == 'STEMS')
        studio.set_monitor(sc, 'MIX')
        res['mute_restored'] = heard() == ['mix']
        # React: a lane's sends together, Stereo Out: everything
        ch_a = logicui.channels_of(sc, a)
        g0 = {c: logicui.gain(c) for c in ch_a}
        logicui.set_react(sc, a, 2.0)
        g1 = {c: logicui.gain(c) for c in ch_a}
        logicui.apply_react(C, '__all__', 0.5, write=False)
        g2 = {c: logicui.gain(c) for c in ch_a}
        log('react', a, g0, '-> x2', g1, '-> all x0.5', g2)
        res['react'] = all(abs(g1[c] - 2 * g0[c]) < 1e-6 and abs(g2[c] - g0[c]) < 1e-6 for c in ch_a)
        logicui.apply_react(C, '__all__', 1.0, write=False)
        logicui.set_react(sc, a, 1.0)
        # automation (Write)
        tx = sc.mixxer_tx
        tx.auto_write = True
        ac = logicui.ctrl()
        logicui.set_gain('kick', 1.5)
        logicui.auto_write(C, ac, logicui.gain_path('kick'))
        sc.frame_set(F + 48)
        logicui.set_gain('kick', 0.5)
        logicui.auto_write(C, ac, logicui.gain_path('kick'))
        autos = logicui.automation_map(sc)
        fc = autos.get(logicui.gain_path('kick'))
        sc.frame_set(F)
        v_f = logicui.gain('kick')
        sc.frame_set(F + 48)
        v_f48 = logicui.gain('kick')
        st = sts['mix']
        st.volume = 0.5
        logicui.auto_write(C, st, 'volume')
        autos = logicui.automation_map(sc)
        lane_paths = logicui.lane_auto_paths(sc, 'mix', autos)
        log('automation', sorted(autos), 'kick at F', v_f, 'at F+48', v_f48, 'keys',
            len(fc.keyframe_points) if fc else None, 'mix lane', lane_paths)
        res['automation'] = (fc is not None and abs(v_f - 1.5) < 1e-4 and abs(v_f48 - 0.5) < 1e-4 and
                             st.path_from_id('volume') in lane_paths)
        n = logicui.clear_automation(C, [logicui.gain_path('kick'), st.path_from_id('volume')])
        tx.auto_write = False
        logicui.set_gain('kick', 1.0)
        st.volume = 1.0
        res['automation_clear'] = n == 2 and not logicui.automation_map(sc)
        log('cleared', n, logicui.automation_map(sc))
        # key commands
        sc.frame_set(F)
        p0 = transport.position(sc)
        logicui.key_command(C, 'NEXT_BAR')
        p1 = transport.position(sc)
        sc.mixxer_studio.track = D.lanes[0]
        logicui.key_command(C, 'DOWN')
        log('keys: next bar', p0, '->', p1, 'down ->', sc.mixxer_studio.track)
        res['keys'] = p1[0] == p0[0] + 1 and p1[1] == 1 and sc.mixxer_studio.track == D.lanes[1]
        # Inspector properties
        sc.mixxer_studio.track = b
        sc.mixxer_studio.volume_db = -6.0
        v = float(sts[b].volume)
        sc.mixxer_studio.react = 1.5
        gb = {c: round(logicui.gain(c), 3) for c in logicui.channels_of(sc, b)}
        log('inspector', b, 'volume -6 dB ->', round(v, 4), 'react 1.5 ->', gb, 'read back',
            round(sc.mixxer_studio.volume_db, 2), sc.mixxer_studio.react)
        res['inspector'] = abs(v - 0.5012) < 1e-3 and all(abs(x - 1.5) < 1e-3 for x in gb.values())
        sc.mixxer_studio.react = 1.0
        sts[b].volume = 1.0
    step('logic', logic)

    def render_alpha():
        """A one-bar ProRes 4444 render of the transparent environment (the real job: a background Blender)."""
        from mixxer import jobs
        layers.apply_look('RIBBONS')
        envs.apply_env('TRANSPARENT')
        sc.frame_set(F)
        bpy.ops.mixxer.cycle(what='BARS', bars=1)
        st = sc.mixxer
        st.out_range, st.out_res, st.out_quality = 'PREVIEW', '720p', 'DRAFT'
        st.out_dir = os.path.join(OUT, 'renders')
        r = bpy.ops.mixxer.render(mode='ALPHA')
        j = list(jobs.JOBS.values())[-1]
        t = time.time()
        rc = j['proc'].wait(timeout=900)
        out = j['meta']['out']
        log('alpha render', r, 'rc', rc, '%.1fs' % (time.time() - t), out,
            os.path.getsize(out) if os.path.exists(out) else None, 'frames', j['meta']['start'], j['meta']['end'])
        res['alpha_mov'] = out
        sc.use_preview_range = False
        envs.apply_env('VOID')
    step('render', render_alpha)

    def quantize():
        from mixxer.engine import analyze
        tmp = os.path.join(OUT, 'q_copy')
        if os.path.exists(tmp):
            shutil.rmtree(tmp)
        shutil.copytree(AD, tmp, ignore=shutil.ignore_patterns('stems', '*.wav'))
        a = json.load(open(os.path.join(tmp, 'analysis.json')))
        meta = a['channels']['kick']
        spec = {k: v for k, v in meta.items() if k not in ('hits', 'hit_times', 'hit_strengths')}
        spec.update(quantize=4, q_strength=1.0)
        analyze.rechannel(tmp, [spec])
        a2 = json.load(open(os.path.join(tmp, 'analysis.json')))
        bt = np.asarray(a2['beats']['beat_times'])
        ht = np.asarray(a2['channels']['kick']['hit_times'])
        seg = np.arange(4) / 4.0
        grid = np.concatenate([(bt[:-1, None] + np.diff(bt)[:, None] * seg[None, :]).ravel(), bt[-1:]])
        inside = ht[(ht >= bt[0]) & (ht <= bt[-1])]
        off = np.abs(inside[:, None] - grid[None, :]).min(axis=1) if len(inside) else np.zeros(1)
        log('quantize 1/16: hits', meta['hits'], '->', a2['channels']['kick']['hits'], 'max offset ms',
            round(float(off.max()) * 1000, 3))
        res['quantize_max_off'] = float(off.max())
    step('quantize', quantize)
except Exception:
    tb = traceback.format_exc()
    log('FAILED', tb)
    res['errors'].append(('main', tb))
json.dump(res, open(os.path.join(OUT, 'result.json'), 'w'), indent=1, default=str)
log('DONE', 'errors', len(res['errors']))
