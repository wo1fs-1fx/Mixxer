"""Background test for Split Drums in Blender: a song split with BS-RoFormer SW and its drums split by DrumSep
(tests/tool_stems_check.py made it), baked into a scene. Checks the new channels (kick, snare, hats from their pieces;
toms and cymbals) on AUDIO_CTRL and the data meshes, the visualizer menus (Source, React To, Pyro triggers), Audio
Reactions and Visual FX on them, the Studio's sub-tracks inside the Drums track (shown / hidden, M / S, the Drums
fader moving them, their own meters), Visuals Follow and the Drums folder's Audio FX on the pieces, Hit Detection on
a piece (Sensitivity, Min gap, Quantize, Re-detect, Reset), then the same song with its drums in one stem (all as
before: no pieces, kick / snare / hats from the drums stem, the pieces' channels silent).

Blender -b --factory-startup --python bl_drumsep.py -- <src> <song folder from tool_stems_check> <out_dir>
"""
import json
import os
import shutil
import subprocess
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, SONG, OUT = argv[0], argv[1], argv[2]
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

KEY_DS, KEY_SW = 'key|bs_roformer_sw+ds', 'key|bs_roformer_sw'
PIECES = ('kick', 'snare', 'toms', 'hats', 'cymbals', 'drumrest')
os.makedirs(OUT, exist_ok=True)
res = {'errors': [], 'checks': {}}


def log(*a):
    print('MXDRUM', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def step(name, fn):
    try:
        fn()
    except Exception:
        tb = traceback.format_exc()
        log('ERROR in', name, tb)
        res['errors'].append((name, tb))


def attr(name):
    for nm in ('MX_DATA_Spec', 'MX_DATA_Wave', 'MX_DATA_Chan'):
        o = bpy.data.objects.get(nm)
        if o is not None and o.data.attributes.get(name) is not None:
            a = o.data.attributes[name]
            v = np.empty(len(o.data.vertices), np.float32)
            a.data.foreach_get('value', v)
            return v
    return None


def wait_jobs(timeout=600):
    from mixxer import jobs
    t0 = time.time()
    while jobs.JOBS and time.time() - t0 < timeout:
        for j in list(jobs.JOBS.values()):
            try:
                j['proc'].wait(timeout=0.5)
            except subprocess.TimeoutExpired:
                pass
        jobs._poll()
    return not jobs.JOBS


def run_fx(sc, timeout=900):
    from mixxer import fx
    dsr = fx.desired(sc)
    sig = fx.signature(dsr)
    if fx.is_original(dsr):
        fx.apply_original(sc, sig)
        return dsr
    assert fx.launch(sc, dsr, sig), 'launch failed'
    fx.JOB['proc'].wait(timeout=timeout)
    while fx._poll() is not None:
        time.sleep(0.05)
    return dsr


def copy_song(tag, key):
    from mixxer.engine import stemsets
    ad = os.path.join(OUT, tag)
    if os.path.exists(ad):
        shutil.rmtree(ad)
    shutil.copytree(SONG, ad, ignore=shutil.ignore_patterns('stems', 'fx', '_tmp', 'Audio Files'))
    ok = stemsets.restore_analysis(ad, key)
    return ad, ok


def simple_drivers():
    bad = []
    for coll in (bpy.data.objects, bpy.data.materials, bpy.data.node_groups, bpy.data.scenes, bpy.data.worlds,
                 bpy.data.lights, bpy.data.cameras, bpy.data.meshes):
        for idb in coll:
            ad = getattr(idb, 'animation_data', None)
            for d in (ad.drivers if ad else []):
                if d.driver.type == 'SCRIPTED' and not d.driver.is_simple_expression:
                    bad.append('%s %s: %s' % (idb.name, d.data_path, d.driver.expression[:60]))
    return bad


try:
    import mixxer
    mixxer.register()
    from mixxer import audioview as av
    from mixxer import bake, fx, logicui, studio, tracks, vfx
    from mixxer.engine import channels as chmod, fxdefs
    from mixxer.viz import groups, groups_extra, layers, modulate, scene as stage
    AD, ok = copy_song('song_ds', KEY_DS)
    check('the song with Split Drums comes back from its kept analysis', ok)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    layers.apply_look('RIBBONS')
    fps, start = info['fps'], int(ctrl['mx_start'])
    z = np.load(os.path.join(AD, 'arrays.npz'))
    log('song', info['name'], 'sources', [s['role'] for s in info['sources']])

    # ------------------------------------------------------------------ the channels
    def channels():
        meta = info['channels']
        src = {k: meta[k]['source'] for k in ('kick', 'snare', 'hats', 'toms', 'cymbals')}
        check('kick, snare, hats, toms and cymbals are detected on their own pieces', src ==
              {'kick': 'KICK', 'snare': 'SNARE', 'hats': 'HIHAT', 'toms': 'TOMS', 'cymbals': 'CYMBALS'}, src)
        names = list(ctrl.get('mx_channels', []))
        check('AUDIO_CTRL has the toms and cymbals channels (with kick, snare, hats, drums)',
              all(n in names and n in ctrl.keys() and n + '_gain' in ctrl.keys()
                  for n in ('kick', 'snare', 'hats', 'toms', 'cymbals', 'drums')), names)
        fcs = bake._fcurves(ctrl)
        frames = np.arange(int(info['n_frames']))
        for nm in ('toms', 'cymbals', 'kick'):
            fc = fcs.find('["%s"]' % nm)
            want = np.asarray(z['ch_' + nm], np.float32)
            got = np.array([fc.evaluate(start + f) for f in frames[::7]]) if fc else None
            ht = meta[nm].get('hit_times') or []
            hs = meta[nm].get('hit_strengths') or []
            on = [int(np.floor(t * fps + 1e-6)) for t in ht]
            # each hit reaches its strength on the frame of its sound, never later (with a double kick at 24 fps
            # two hits can share a frame: the frame then holds the stronger)
            ok_f = sum(1 for f, st_ in zip(on, hs) if f < len(want) and want[f] >= st_ - 2e-3)
            check('%s: keyed on every frame like the analysis, %d hits, each on the frame of its sound' % (
                nm, len(ht)), fc is not None and np.abs(got - want[::7]).max() < 1e-4 and len(ht) > 0 and
                ok_f == len(ht), ok_f)
        check('the data meshes have the pieces\' channels, waveforms and spectra',
              all(attr(k) is not None for k in ('ch_toms', 'ch_cymbals', 'wave_kick', 'wave_toms', 'wave_hats',
                                                'wave_cymbals', 'spec_kick', 'spec_toms', 'spec_cymbals')))
    step('channels', channels)

    # ------------------------------------------------------------------ visualizers, reactions, pyro, Visual FX
    def menus():
        def items(group, socket):
            ng = groups.ensure(group)
            for it in ng.interface.items_tree:
                if it.item_type == 'SOCKET' and it.in_out == 'INPUT' and it.name == socket:
                    return it
            return None
        o = layers.add_layer('SCOPE', name='ToSource', inputs={'Source': 'Toms', 'React To': 'None'})
        m = layers.viz_mod(o)

        def size(f):
            sc.frame_set(f)
            dg2 = bpy.context.evaluated_depsgraph_get()
            ev = o.evaluated_get(dg2)
            me = ev.to_mesh()
            n = len(me.vertices)
            co = np.empty(3 * n, np.float32)
            me.vertices.foreach_get('co', co)
            ev.to_mesh_clear()
            return n, float(np.ptp(co.reshape(-1, 3)[:, 2])) if n else 0.0
        # the loudest and the quietest moment of the toms piece (its waveform, per frame)
        wv = np.abs(np.asarray(z['wave_toms'], np.float32))
        per = max(1, int(round(float(info['wave_sr']) / fps)))
        nfr = min(int(info['n_frames']), len(wv) // per)
        env = wv[:nfr * per].reshape(nfr, per).max(axis=1)
        env[:12] = np.inf
        quiet_f = start + int(np.argmin(env))
        env[:12] = -1
        loud = start + int(np.argmax(env))
        n1, h1 = size(loud)
        n0, h0 = size(quiet_f)
        check('a waveform visualizer on the Toms piece draws it (taller on a tom hit than in its quietest moment)',
              str(layers.get_input(m, 'Source')) == 'Toms' and n1 > 0 and h1 > h0, round(h1, 3), round(h0, 3))
        layers.set_input(m, 'React To', 'Cymbals')
        check('... React To takes Cymbals', str(layers.get_input(m, 'React To')) == 'Cymbals')
        layers.remove_layer(o)
        sp = layers.add_layer('SPECTRUM', name='SpecKick', inputs={'Source': 'Kick'})
        check('a spectrum visualizer takes the Kick piece as its Source',
              str(layers.get_input(layers.viz_mod(sp), 'Source')) == 'Kick')
        check('... and is listed under the Kick sub-track', any(x is sp for _, x in logicui.layers_of('kick')))
        bpy.data.objects.remove(sp)
        py = layers.add_layer('PYRO', name='PyroToms', inputs={'Trigger': 'Toms'})
        check('Pyro & Smoke fires on Toms (and belongs to the Toms sub-track)',
              str(layers.get_input(layers.viz_mod(py), 'Trigger')) == 'Toms' and
              any(x is py for _, x in logicui.layers_of('toms')))
        check('... a new pyro on the Cymbals sub-track triggers on Cymbals',
              groups_extra.lane_trigger('cymbals') == 'Cymbals' and groups_extra.lane_trigger('drums') == 'Kick')
        bpy.data.objects.remove(py)
        check('the menus list the pieces (Source: Kick, Snare, Toms, Hi-hat, Cymbals; React To: Toms, Cymbals)',
              all(k in dict(groups.WAVE_SOURCES) for k in ('Kick', 'Snare', 'Toms', 'Hi-hat', 'Cymbals')) and
              all(k in dict(groups.SPEC_SOURCES) for k in ('Kick', 'Toms')) and
              all(k in dict(groups.REACT_CHANNELS) for k in ('Toms', 'Cymbals')) and
              all(k in dict(groups_extra.PYRO_TRIGGERS) for k in ('Toms', 'Cymbals')))
        lay = layers.layer_objects()[0]
        check('Audio Reactions offer toms and cymbals', 'toms' in modulate.channel_items() and
              'cymbals' in modulate.channel_items())
        rec = modulate.add(lay, 'obj:scale', 'toms')
        drv = [d for d in (lay.animation_data.drivers if lay.animation_data else []) if 'scale' in d.data_path]
        check('... a reaction on the toms drives the size with a simple expression',
              drv and all(d.driver.is_simple_expression for d in drv) and
              any('toms' in v.targets[0].data_path for d in drv for v in d.driver.variables), rec)
        modulate.remove(lay, rec['id'])
        it = vfx.add('toms', 'zoom_punch')
        ch = str(fx.fx_obj().get(fx.pkey(it['id'], 'ch'), ''))
        check('a Visual FX on the Toms sub-track reacts to the toms', ch == 'toms', ch)
        fx.remove(it['id'])
        vfx.sync(sc)
        bad = simple_drivers()
        check('every driver is a simple expression (no Python at render time)', not bad, bad[:3])
    step('menus', menus)

    # ------------------------------------------------------------------ the Studio's sub-tracks
    def subtracks():
        sts = studio.strips(sc)
        drums, pieces = studio.drum_group(sts)
        roles = [s['mixxer'] for s in sts]
        check('the pieces are tracks right after Drums', drums is not None and len(pieces) == 6 and
              roles[roles.index('DRUMS') + 1:roles.index('DRUMS') + 7] ==
              ['KICK', 'SNARE', 'TOMS', 'HIHAT', 'CYMBALS', 'DRUMREST'], roles)
        D = av.song_data(sc)
        check('the Studio has a lane per piece (waveform, hits)', all(k in D.lanes for k in PIECES) and
              sorted(D.pieces) == sorted(PIECES), D.lanes)
        tracks.set_drums_open(sc, True)
        rows = [k for kind, k, _ in logicui.track_rows(sc, D) if kind == 'lane']
        check('Drums open: its sub-tracks are shown under it', rows[rows.index('drums') + 1:rows.index('drums') + 7]
              == list(PIECES), rows)
        tracks.set_drums_open(sc, False)
        rows2 = [k for kind, k, _ in logicui.track_rows(sc, D) if kind == 'lane']
        nums = [n for kind, k, n in logicui.track_rows(sc, D) if kind == 'lane']
        check('Drums closed: hidden (the tracks after keep their numbers)', not any(k in rows2 for k in PIECES) and
              'drums' in rows2 and nums[rows2.index('drums') + 1] == nums[rows2.index('drums')] + 7, rows2, nums)
        mx = logicui.mixer_lanes(D, av._strips(sc), sc)
        check('... and in the Mixer', not any(k in mx for k in PIECES))
        tracks.set_drums_open(sc, True)
        check('the Mixer shows them again when open', all(k in logicui.mixer_lanes(D, av._strips(sc), sc)
                                                          for k in PIECES))
        studio.set_monitor(sc, 'STEMS')
        h = studio.heard_map(sc)
        check('Stems: the pieces play, the Drums stem itself stays silent (the pieces replace it)',
              all(h[k] for k in PIECES) and h['drums'] and drums.mute and not drums.get('mx_group_silent') and
              not any(p.mute for p in pieces), h)
        by = {fx.lane_of(s): s for s in sts}
        studio.toggle_mute(sc, by['drums'].name)
        h = studio.heard_map(sc)
        check('M on Drums silences all of its pieces', not any(h[k] for k in PIECES) and not h['drums'] and
              all(p.mute for p in pieces) and drums.get('mx_group_silent') and h['bass'], h)
        studio.toggle_mute(sc, by['drums'].name)
        studio.toggle_solo(sc, by['drums'].name)
        h = studio.heard_map(sc)
        check('S on Drums: only the drums (all pieces) play', all(h[k] for k in PIECES) and not h['bass'] and
              not h['vocals'], h)
        studio.clear_solo(sc)
        studio.toggle_solo(sc, by['kick'].name)
        h = studio.heard_map(sc)
        check('S on Kick: only the kick plays (Drums lit as its folder)', h['kick'] and h['drums'] and
              not h['snare'] and not h['bass'] and by['snare'].mute and not by['kick'].mute, h)
        studio.clear_solo(sc)
        studio.toggle_mute(sc, by['snare'].name)
        h = studio.heard_map(sc)
        check('M on Snare: the rest of the kit plays', not h['snare'] and h['kick'] and h['drums'], h)
        studio.toggle_mute(sc, by['snare'].name)
        v0 = [float(p.volume) for p in pieces]
        by['kick'].volume = 0.5
        drums.volume = float(drums.volume) * 0.5
        moved = studio.follow_drum_group(sc)
        v1 = [float(p.volume) for p in pieces]
        check('the Drums fader moves its pieces with it (their balance stays)', moved and
              abs(v1[0] - 0.25) < 1e-4 and all(abs(b - a * 0.5) < 1e-4 for a, b in zip(v0[1:], v1[1:])), v0, v1)
        drums.volume = float(drums.volume) * 2.0
        studio.follow_drum_group(sc)
        by['kick'].volume = v0[0]
        rms = {}
        t = float(info['channels']['kick']['hit_times'][3]) + 0.01
        for k in PIECES:
            rms[k] = logicui.strip_level(D, k, t, by[k])[0]
        check('each sub-track has its own meter (the kick meters on a kick)', rms['kick'] > 0 and
              len(set(round(v, 5) for v in rms.values())) > 1, {k: round(v, 4) for k, v in rms.items()})
        check('the Inspector\'s track list names them: Kick, Snare, Toms, Hi-hat, Cymbals, Drums (rest)',
              [logicui.stem_title(k) for k in PIECES][:5] == ['Kick', 'Snare', 'Toms', 'Hi-hat', 'Cymbals'],
              [logicui.stem_title(k) for k in PIECES])
    step('subtracks', subtracks)

    # ------------------------------------------------------------------ Visuals Follow, the Drums folder's FX
    def follow():
        sts = studio.strips(sc)
        by = {fx.lane_of(s): s for s in sts}
        studio.set_monitor(sc, 'STEMS')
        studio.toggle_mute(sc, by['kick'].name)
        dsr = fx.desired(sc)
        fx.mute_viz_now(sc, dsr)
        k, s_ = attr('ch_kick'), attr('ch_snare')
        check('mute Kick: the kick visuals go quiet at once, the snare\'s stay',
              k is not None and float(np.abs(k).max()) == 0.0 and float(np.abs(s_).max()) > 0)
        run_fx(sc)
        dr, dr0 = attr('ch_drums'), attr('o_ch_drums')
        check('... the Drums folder\'s visuals become the pieces you hear (its level drops a little)',
              dr is not None and dr0 is not None and float(np.abs(dr - dr0).max()) > 0.005)
        studio.toggle_mute(sc, by['kick'].name)
        run_fx(sc)
        check('unmute: all back', not fx.overridden(sc), fx.overridden(sc))
        it = fx.add('drums', 'autofilter')
        fid = it['id']
        p = fxdefs.param('autofilter', 'mod')
        fx.set_value(fid, 'mod', 4, p)                       # Off: a plain low-pass
        fx.set_value(fid, 'cutoff', 250.0, fxdefs.param('autofilter', 'cutoff'))
        dsr = fx.desired(sc)
        check('a plug-in on the Drums folder works on each piece', all(k in dsr['renders'] for k in PIECES),
              sorted(dsr['renders']))
        run_fx(sc)
        f = fx.last(sc).get('files', {})
        snd = {k: os.path.normpath(bpy.path.abspath(by[k].sound.filepath)) for k in PIECES}
        check('... each piece plays its processed file', all(k in f and snd[k] == os.path.normpath(f[k])
                                                            for k in PIECES), sorted(f))
        h, h0 = attr('ch_hats'), attr('o_ch_hats')
        check('... low-passed drums lose their hats in the visuals too', h is not None and h0 is not None and
              float(h.max()) < 0.5 * max(float(h0.max()), 1e-6), float(h.max()), float(h0.max()))
        fx.remove(fid)
        run_fx(sc)
        check('plug-in removed: the pieces play their own files again',
              all(os.path.normpath(bpy.path.abspath(by[k].sound.filepath)) ==
                  os.path.normpath(by[k].get('mx_src_path', '')) for k in PIECES) and not fx.overridden(sc))
    step('follow', follow)

    # ------------------------------------------------------------------ Hit Detection on a piece
    def detect():
        st = sc.mixxer_studio
        logicui.select_track(bpy.context, 'kick')
        check('selecting the Kick sub-track picks its channel for Hit Detection', st.channel == 'kick' and
              st.source == 'KICK', st.channel, st.source)
        m0 = json.load(open(os.path.join(AD, 'analysis.json')))['channels']['kick']
        st.sensitivity = 0.15
        st.min_gap = 0.2
        assert bpy.ops.mixxer.redetect() == {'FINISHED'}
        check('re-detect runs (fewer hits: lower Sensitivity, longer Min gap)', wait_jobs())
        m1 = json.load(open(os.path.join(AD, 'analysis.json')))['channels']['kick']
        ht = np.asarray(m1['hit_times'])
        check('... %d -> %d kick hits, none closer than 0.2 s' % (m0['hits'], m1['hits']),
              m1['hits'] < m0['hits'] and (len(ht) < 2 or float(np.diff(ht).min()) >= 0.2 - 1e-6) and
              m1['source'] == 'KICK')
        fc = bake._fcurves(ctrl).find('["kick"]')
        z1 = np.load(os.path.join(AD, 'arrays.npz'))['ch_kick']
        check('... AUDIO_CTRL\'s kick is re-keyed', max(abs(fc.evaluate(start + f) - z1[f])
                                                         for f in range(0, len(z1), 11)) < 1e-4)
        st.sensitivity = m0['sensitivity']
        st.min_gap = m0['min_gap']
        st.quantize = '4'
        st.q_strength = 1.0
        bpy.ops.mixxer.redetect()
        wait_jobs()
        m2 = json.load(open(os.path.join(AD, 'analysis.json')))['channels']['kick']
        bt = np.asarray(json.load(open(os.path.join(AD, 'analysis.json')))['beats']['beat_times'])
        grid = np.concatenate([(bt[:-1, None] + np.diff(bt)[:, None] * (np.arange(12) / 12.0)[None, :]).ravel(),
                               bt[-1:]])

        def on_grid(ts):
            ts = np.asarray(ts)
            if not len(ts):
                return 0.0
            d = np.abs(ts[:, None] - grid[None, :]).min(axis=1) if len(ts) < 4000 else None
            return float(np.mean(d < 0.0015))
        g0, g2 = on_grid(m0['hit_times']), on_grid(m2['hit_times'])
        check('Quantize 1/16: the kick piece\'s hits land on the grid (%.0f%% -> %.0f%%)' % (100 * g0, 100 * g2),
              g2 >= 0.97 and g2 > g0 and m2.get('quantize') == 4)
        assert bpy.ops.mixxer.detect_reset() == {'FINISHED'}
        wait_jobs()
        m3 = json.load(open(os.path.join(AD, 'analysis.json')))['channels']['kick']
        want = next(sp for sp in chmod.default_specs([s['role'] for s in info['sources']], drumsep=True)
                    if sp['name'] == 'kick')
        check('Reset: the kick piece is back to DrumSep\'s detection (%d hits, min gap %.3f s)' % (
            m3['hits'], m3['min_gap']), m3['hits'] == m0['hits'] and abs(m3['min_gap'] - want['min_gap']) < 1e-9 and
            not m3.get('quantize') and 'kick' not in studio.overrides(sc))
    step('detect', detect)

    # ------------------------------------------------------------------ the song's folder, My Looks
    def folder_looks():
        from mixxer import presets
        sts = studio.strips(sc)
        drums, pieces = studio.drum_group(sts)
        studio.set_monitor(sc, 'STEMS')
        studio.toggle_song_mute(sc)
        h = studio.heard_map(sc)
        check('the song folder\'s M silences the drum pieces too', not any(h[k] for k in PIECES) and
              all(p.mute for p in pieces))
        studio.toggle_song_mute(sc)
        v0 = {p['mixxer']: float(p.volume) for p in pieces}
        d0 = float(drums.volume)
        tracks.set_folder_volume(sc, 0.5)
        again = studio.follow_drum_group(sc)            # (the watcher's next tick: nothing more to move)
        v1 = {p['mixxer']: float(p.volume) for p in pieces}
        check('the song folder\'s fader moves the pieces once (with the Drums track)', not again and
              abs(float(drums.volume) - 0.5 * d0) < 1e-4 and all(abs(v1[r] - 0.5 * v0[r]) < 1e-4 for r in v0),
              v0, v1)
        tracks.set_folder_volume(sc, 1.0)
        presets.PRESET_DIR = os.path.join(OUT, 'presets')          # (never your own My Looks)
        o = layers.add_layer('SCOPE', name='TomScope', inputs={'Source': 'Toms', 'React To': 'Cymbals'})
        modulate.add(o, 'obj:scale', 'cymbals', amount=0.4)
        presets.save(sc, 'Drum Pieces Look')
        layers.apply_look('RIBBONS')
        presets.apply(sc, presets.load('Drum Pieces Look'))
        back = [x for x in layers.layer_objects()
                if str(layers.get_input(layers.viz_mod(x), 'Source')) == 'Toms']
        mods = [r['ch'] for x in back for r in modulate.mods(x)]
        check('My Looks keep a visualizer on the Toms piece and a reaction to the cymbals',
              len(back) == 1 and str(layers.get_input(layers.viz_mod(back[0]), 'React To')) == 'Cymbals' and
              mods == ['cymbals'], mods)
        layers.apply_look('RIBBONS')
    step('folder_looks', folder_looks)

    # ------------------------------------------------------------------ the same song, drums in one stem
    def one_stem():
        AD2, ok2 = copy_song('song_sw', KEY_SW)
        info2, ctrl2, _ = bake.bake(sc, AD2)
        sts = studio.strips(sc)
        roles = [s['mixxer'] for s in sts]
        drums, pieces = studio.drum_group(sts)
        check('drums in one stem: no pieces, the Drums track plays itself', ok2 and drums is None and
              not any(r in roles for r in ('KICK', 'SNARE', 'TOMS', 'HIHAT', 'CYMBALS', 'DRUMREST')) and
              not next(s for s in sts if s['mixxer'] == 'DRUMS').get('mx_group'), roles)
        meta = info2['channels']
        check('... kick, snare and hats come from the drums stem\'s bands as before',
              [meta[k]['source'] for k in ('kick', 'snare', 'hats')] == ['DRUMS'] * 3 and 'toms' not in meta)
        names = list(ctrl2.get('mx_channels', []))
        fcs = bake._fcurves(ctrl2)
        check('... the pieces\' channels are gone and silent (no curve left from the split drums)',
              'toms' not in names and 'cymbals' not in names and fcs.find('["toms"]') is None and
              float(ctrl2.get('toms', 0.0)) == 0.0 and attr('ch_toms') is None)
        D = av.song_data(sc)
        rows = [k for kind, k, _ in logicui.track_rows(sc, D) if kind == 'lane']
        check('... and the Studio shows no sub-tracks', not any(k in rows for k in PIECES) and 'drums' in rows,
              rows)
        studio.set_monitor(sc, 'STEMS')
        by = {fx.lane_of(s): s for s in sts}
        studio.toggle_mute(sc, by['drums'].name)
        h = studio.heard_map(sc)
        check('... M on Drums mutes the drums stem', not h['drums'] and by['drums'].mute and h['bass'])
        studio.toggle_mute(sc, by['drums'].name)
        check('... and every driver is still a simple expression', not simple_drivers())
    step('one_stem', one_stem)
except Exception:
    tb = traceback.format_exc()
    log('ERROR', tb)
    res['errors'].append(('main', tb))
fails = [k for k, v in res['checks'].items() if not v]
json.dump(res, open(os.path.join(OUT, 'result.json'), 'w'), indent=1, default=str)
log('RESULT', 'PASS' if not fails and not res['errors'] else 'FAIL', fails, len(res['errors']))
