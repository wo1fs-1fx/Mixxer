"""Background test of how fast a song feels in Blender (songfeel.py + engine/feel.py): the intensity, feel and
feel_bar channels baked on AUDIO_CTRL and MX_DATA_Chan, a song analysed before keeping its cameras exactly (its
cache only gains feel.json and feel.npz), Feel-based timing per song (Bars per Lap Auto, Auto Shots, the song
orbit), overrides and marks by ear, the weight fit, the channels in Audio Reactions, Visual FX, React To and
Kinetic, simple drivers only (nothing runs at render time), section edits, a new song from the analysis job, and a
tempo-map song with DrumSep's pieces.

Blender -b --factory-startup --python bl_feel.py -- <src> <old song cache> <out_dir> [<a tempo-map song cache>]
"""
import hashlib
import json
import os
import shutil
import sys
import traceback
import wave

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
MAP0 = argv[3] if len(argv) > 3 else ''
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache', 'old song')
if os.path.exists(os.path.join(OUT, 'cache')):
    shutil.rmtree(os.path.join(OUT, 'cache'))
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', 'feel.json', 'feel.npz',
                                                       '_camstrip', '_shots'))
res = {'errors': [], 'checks': {}}


def log(*a):
    print('MXFEEL', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def md5(p):
    return hashlib.md5(open(p, 'rb').read()).hexdigest()


def fcurve(idb, path):
    from mixxer import bake
    return next((f for f in bake._fcurves(idb) if f.data_path == path), None)


def _score_ok(after, rep):
    after = after or {}
    return (after.get('agree', 0), after.get('rho') or -1) >= (rep.get('agree', 0), rep.get('rho') or -1)


def attr(name):
    o = bpy.data.objects['MX_DATA_Chan']
    a = o.data.attributes.get('ch_' + name)
    if a is None:
        return None
    v = np.empty(len(o.data.vertices), np.float32)
    a.data.foreach_get('value', v)
    return v


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, orbits, sectioncams as SCM, songfeel, transport  # noqa: F401
    from mixxer import shots as SH
    from mixxer.engine import feel as FE
    from mixxer.shots import retime as RT
    from mixxer.viz import groups, layers, modulate, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    sc.mixxer.cache_dir = os.path.join(OUT, 'cache')
    before = {f: md5(os.path.join(AD, f)) for f in ('analysis.json', 'arrays.npz')}
    # ------------------------------------------------------------------ a song analysed before
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    layers.apply_look('RIBBONS')
    n = int(info['n_frames'])
    start = int(ctrl['mx_start'])
    ok = all(k in ctrl.keys() and fcurve(ctrl, '["%s"]' % k) is not None and
             len(fcurve(ctrl, '["%s"]' % k).keyframe_points) == n and attr(k) is not None and len(attr(k)) == n
             for k in songfeel.CHANNELS)
    check('intensity, feel and feel_bar baked on AUDIO_CTRL (keyed every frame) and MX_DATA_Chan', ok,
          [k for k in songfeel.CHANNELS if k not in ctrl.keys()])
    st0 = songfeel.load_settings(AD) or {}
    check('a song analysed before: Feel-based timing off (feel.json written, origin "analysed before")',
          st0.get('timing') is False and st0.get('origin') == 'analysed before' and not songfeel.timing_on(sc),
          st0.get('timing'), st0.get('origin'))
    check('... its cache only gained feel.json and feel.npz: analysis.json and arrays.npz unchanged',
          all(md5(os.path.join(AD, f)) == h for f, h in before.items()) and
          os.path.exists(os.path.join(AD, 'feel.npz')), sorted(os.listdir(AD)))
    I = attr('intensity')
    check('intensity runs 0..1 and is smooth (at most %.3f a frame)' % float(np.abs(np.diff(I)).max()),
          float(I.min()) >= 0 and float(I.max()) <= 1.0 and float(I.max()) > 0.9 and
          float(np.abs(np.diff(I)).max()) < 0.12)
    rows = songfeel.sections(sc)
    secs = SCM.song_sections(sc)
    log('sections', [(r['label'], r['intensity'], r.get('text')) for r in rows])
    check('every section measured: its intensity and "tracked ... BPM, feels like ..."',
          len(rows) == len(secs) and all('feels like' in r.get('text', '') for r in rows))
    f_mid = int(0.5 * (secs[0]['start'] + secs[0]['end']) * info['fps'])
    fc = fcurve(ctrl, '["intensity"]')
    check('AUDIO_CTRL["intensity"] on a frame = the baked value (F-curve keys, no Python at render time)',
          abs(fc.evaluate(start + f_mid) - float(I[f_mid])) < 1e-5)
    # ------------------------------------------------------------------ the cameras as before (timing off)
    st = sc.mixxer_shots
    SCM.sync(sc)
    # (your favourites off and a camera per section: the shots of its label; with them: bl_favshots.py)
    st.auto_prefer_favs, st.auto_only_favs, st.auto_every = False, False, '0'
    SCM.auto_fill(sc, overwrite=True, lights=True, wait=True)
    labels = [(secs[i]['label'] or 'Main').title() for i, it in enumerate(st.blocks)]

    def sync_picks(timing):
        """What Auto Shots puts on each section with none of your favourites (v21): the music shots of its pace
        (its intensity; with Feel-based timing its feel too) and label, on the beat, taking turns, never the one
        before."""
        exp, used, prev, G_ = [], {}, '', SCM.grid(sc)
        for i, it in enumerate(st.blocks):
            lab = labels[i]
            inten = SCM._part_intensity(sc, it.b0, it.b1) if songfeel.measured(sc) else None
            f_ = songfeel.feel_at(sc, float(G_.time_at_bar(it.b0)), float(G_.time_at_bar(it.b1))) if timing else 1.0
            cls = SH.pace_class(lab, inten, f_)
            pool = [c for c in SH.sync_pool(lab, cls) if SH.shot(c) is not None]
            k = used.get((cls, lab), 0)
            used[(cls, lab)] = k + 1
            exp.append(SH.take_turn(pool, k, avoid={prev}))
            prev = exp[-1]
        return exp
    exp_shots = sync_picks(False)
    check('timing off: Auto Shots picks by pace and label, music shots on the beat (never the same shot twice in a '
          'row)', [it.shot for it in st.blocks] == exp_shots and all(it.beat_lock and it.lap_auto for it in st.blocks),
          [it.shot for it in st.blocks], exp_shots)
    G = SCM.grid(sc)
    N_off = []
    ok = True
    for i, it in enumerate(st.blocks):
        sh = SCM._Native(it.shot)
        F0, F1, B0, N, bar_s = SCM.plan(sc, it, G, sh)
        N_off.append(N)
        ok &= N == RT.auto_bars(sh, bar_s, 1.0, beats=SH.shot_beats(it.shot) if it.beat_lock else None)
    check('timing off: Bars per Lap Auto exactly as before (a music shot: laps of its whole beats) %s' % N_off, ok)
    so = sc.mixxer_orbit
    so.preset = 'AUTO'
    fr, ph_off = orbits.phase_curve(sc)
    xs, phi = orbits.speed_plan(orbits._sections(sc), 1, so.calm_bars, so.main_bars, so.drop_bars,
                                so.ramp_beats / float(max(1, transport.bpb(sc))), so.front_on_drop,
                                x_end=float(orbits._bar_curve(sc, (np.arange(n) + 0.999) / info['fps'])[-1]),
                                dx=1.0 / (32.0 * max(1, transport.bpb(sc))))
    ph_ref = np.interp(orbits._bar_curve(sc, (np.arange(n) + 0.999) / info['fps']), xs, phi)
    check('timing off: the song-following orbit exactly as before', np.allclose(ph_off, ph_ref, atol=1e-9))
    # ------------------------------------------------------------------ Feel-based timing on
    sc.mixxer_feel.timing = True
    check('Feel-based timing on: kept with the song (feel.json) and in the scene',
          songfeel.timing_on(sc) and (songfeel.load_settings(AD) or {}).get('timing') is True)
    G = SCM.grid(sc)
    N_on, ok = [], True
    for i, it in enumerate(st.blocks):
        sh = SCM._Native(it.shot)
        F0, F1, B0, N, bar_s = SCM.plan(sc, it, G, sh)
        f, inten = songfeel.section_feel(sc, secs[i])
        N_on.append(N)
        # (a music shot on the beat: the felt tempo's octave only, so its cuts stay on the song's beats)
        ok &= N == RT.auto_bars(sh, bar_s, SCM.felt_factor_at(sc, it.b0 + SCM.EPS) if it.beat_lock else
                                RT.felt_speed(f, inten), beats=SH.shot_beats(it.shot) if it.beat_lock else None)
    ff = [SCM.felt_factor_at(sc, it.b0 + SCM.EPS) for it in st.blocks]
    felt = any(abs(x - 1.0) > 1e-6 for x in ff)
    # (every Auto Shot is a music shot on the beat since v21: its laps change only where a section is felt in half or
    # double time; before, the free moves went at feel x intensity everywhere)
    check('timing on: Bars per Lap Auto at each section\'s felt speed (a music shot on the beat: the felt octave; '
          'changed only where a section is felt in half or double time) %s' % N_on,
          ok and (N_on != N_off) == felt, N_off, ff)
    calm = min(range(len(rows)), key=lambda i: rows[i]['intensity'])
    hot = max(range(len(rows)), key=lambda i: rows[i]['intensity'])
    check('... the calmest section\'s laps get longer, the most intense\'s shorter (or stay)',
          N_on[calm] >= N_off[calm] and N_on[hot] <= N_off[hot], (calm, N_off[calm], N_on[calm]),
          (hot, N_off[hot], N_on[hot]))
    d = SCM.describe(sc, st.blocks[hot].uid)
    check('... and the Camera track says so ("Auto, felt 1.3x"; a music shot: "Auto, on the beat")',
          'felt' in d or 'on the beat' in d, d)
    fr, ph_on = orbits.phase_curve(sc)
    check('timing on: the song orbit\'s speed comes from the intensity (and still never turns back)',
          not np.allclose(ph_on, ph_off) and float(np.diff(ph_on).min()) >= -1e-9)
    sp = orbits.feel_speeds(sc, orbits._sections(sc, full=True), so.calm_bars, so.main_bars, so.drop_bars)
    check('... calm sections turn slower than intense ones (%.3f vs %.3f turns a bar)' % (sp[calm], sp[hot]),
          sp[calm] < sp[hot])
    SCM.auto_fill(sc, overwrite=True, lights=True, wait=True)
    exp = sync_picks(True)
    check('timing on: Auto Shots picks by the feel and intensity as well as label, on the beat %s' %
          [it.shot for it in st.blocks], [it.shot for it in st.blocks] == exp and
          all(it.beat_lock for it in st.blocks), exp)
    check('... and the most intense sections light up',
          all(st.blocks[i].lights != 'OFF' for i in range(len(rows)) if rows[i]['tier'] == 'high'),
          [(rows[i]['label'], st.blocks[i].lights) for i in range(len(rows))])
    # ------------------------------------------------------------------ an override
    j = next(i for i in range(len(rows)) if rows[i]['factor'] == 1.0 and secs[i]['end'] - secs[i]['start'] > 8)
    songfeel.set_override(sc, j, 0.5)
    r = songfeel.sections(sc)[j]
    fm = int(0.5 * (secs[j]['start'] + secs[j]['end']) * info['fps'])
    check('an override: section %d Half time ("%s"), the feel channel 0.5 there' % (j + 1, r.get('text')),
          r['factor'] == 0.5 and r.get('override') == 0.5 and 'half time' in r.get('text', '') and
          abs(float(attr('feel')[fm]) - 0.5) < 1e-6 and abs(fcurve(ctrl, '["feel"]').evaluate(start + fm) - 0.5) < 1e-5)
    G = SCM.grid(sc)
    it = st.blocks[j]
    sh = SCM._Native(it.shot)
    F0, F1, B0, N, bar_s = SCM.plan(sc, it, G, sh)
    check('... and its Auto laps follow (%s bars, was %s)' % (N, N_on[j]),
          N == RT.auto_bars(sh, bar_s, RT.felt_speed(0.5, r['intensity'])) and N >= N_on[j])
    fb = attr('feel_bar').astype(np.float64)
    bar = attr('bar').astype(np.float64)
    a, b = int((secs[j]['start'] + 1.0) * info['fps']), int((secs[j]['end'] - 1.0) * info['fps'])
    check('... feel_bar counts half a bar a bar there', abs((fb[b] - fb[a]) / (bar[b] - bar[a]) - 0.5) < 0.02)
    check('... kept with the song', any(abs(float(k) - secs[j]['start']) < 0.25 and v == 0.5 for k, v in
                                        (songfeel.load_settings(AD) or {}).get('overrides', {}).items()))
    songfeel.set_override(sc, j, None)
    check('... and back to Auto', songfeel.sections(sc)[j].get('override') is None and
          songfeel.sections(sc)[j]['factor'] == rows[j]['factor'])
    # ------------------------------------------------------------------ marks by ear and the fit
    # marks by an ear that follows the drums (what a drums-led weighting would say about each section)
    a_info = json.load(open(os.path.join(AD, 'analysis.json')))
    z = np.load(os.path.join(AD, 'arrays.npz'))
    a_arr = {k: z[k] for k in z.files if not k.startswith('bt_')}
    bake._ensure_bar(a_info, a_arr)
    alt = {'drums': 0.6, 'onsets': 0.3, 'loud': 0.0, 'bright': 0.1, 'bass': 0.0, 'energy': 0.0, 'drop': 0.0,
           'build': 0.0}
    by_ear = FE.compute(a_info, a_arr, {'weights': alt}, sections=SCM.song_sections(sc))['sections']
    marks = {i: FE.mark_of(r['intensity']) for i, r in enumerate(by_ear)}
    for i, m in marks.items():
        songfeel.set_mark(sc, i, m)
    rep = songfeel.report(sc)
    log('report', json.dumps(rep)[:500])
    check('marks by ear: %d marked, %d agree, order %.2f' % (rep.get('marked', 0), rep.get('agree', 0),
                                                            rep.get('rho') or 0),
          rep.get('marked') == len(marks) and rep.get('rho') is not None)
    I0 = attr('intensity').copy()
    fit = rep.get('fit') or {}
    w_fit = fit.get('weights')
    check('... the fit suggests more weight on the drums: %s' % FE.suggestion_text(fit.get('changes')),
          bool(w_fit) and fit.get('better') and w_fit['drums'] > FE.WEIGHTS['drums'] and
          _score_ok(fit.get('after'), rep), fit.get('after'))
    bpy.ops.mixxer.feel_weights(action='USE_FIT')
    w_now = (songfeel.load_settings(AD) or {}).get('weights') or {}
    check('Use Suggested Weights: the song\'s weights and its intensity change',
          all(abs(w_now.get(k, 0) - w_fit.get(k, 0)) < 1e-6 for k in FE.KEYS) and
          not np.allclose(attr('intensity'), I0) and abs(sc.mixxer_feel.w_drums - w_fit['drums']) < 1e-6)
    bpy.ops.mixxer.feel_weights(action='RESET')
    check('Reset Weights: Mixxer\'s own weights, the intensity as it was',
          np.allclose(attr('intensity'), I0, atol=1e-6) and
          FE.weights_of((songfeel.load_settings(AD) or {}).get('weights')) == FE.weights_of(None))
    bpy.ops.mixxer.feel_weights(action='DEFAULT')
    check('Make Default: new songs start with these weights (feel_defaults.json in the cache folder)',
          os.path.exists(songfeel.defaults_path(sc)))
    # ------------------------------------------------------------------ the scale
    songfeel._change(sc, norm='ABSOLUTE')
    Ia = attr('intensity')
    check('Absolute scale: a different intensity, still 0..1', not np.allclose(Ia, I0) and float(Ia.min()) >= 0 and
          float(Ia.max()) <= 1.0)
    songfeel._change(sc, norm='SONG')
    # ------------------------------------------------------------------ the channels in the menus
    chans = modulate.channel_items()
    check('Audio Reactions can follow intensity, feel and feel_bar', all(k in chans for k in songfeel.CHANNELS))
    t = bpy.data.node_groups.get('MX Scope')
    items = []
    for nd in t.nodes:
        if nd.bl_idname == 'GeometryNodeMenuSwitch':
            names = [e.name for e in nd.enum_items]
            if 'Kick' in names and 'Energy' in names:
                items = names
    i_in = items.index('Intensity') if 'Intensity' in items else -1
    check('the visualizers\' React To menu has Intensity and Feel (after the others, so choices keep their meaning)',
          i_in > 0 and items[i_in - 1] == 'Cymbals' and items[i_in + 1] == 'Feel', items[i_in - 1:i_in + 4])
    from mixxer import kinsync
    check('Kinetic\'s Sync to the Music can use Intensity and Feel',
          {'intensity', 'feel'} <= {k for k, _l, _d in kinsync.CHANNELS})
    from mixxer import logicui
    check('Visual FX: intensity and feel among the song\'s channels', {'intensity', 'feel'} <= set(logicui.SONG_CHANNELS))
    lay = layers.layer_objects()[0]
    modulate.add(lay, 'obj:scale', 'intensity', amount=0.5)
    drv = [d for d in (lay.animation_data.drivers if lay.animation_data else []) if d.data_path == 'scale']
    hi_f = start + int(np.argmax(I0))
    lo_f = start + int(np.argmin(I0[: int(len(I0) * 0.9)]))
    sc.frame_set(hi_f)
    s_hi = float(lay.scale[0])
    sc.frame_set(lo_f)
    s_lo = float(lay.scale[0])
    check('an Audio Reaction on intensity: a simple-expression driver, bigger where it is more intense',
          drv and all(d.driver.is_simple_expression for d in drv) and s_hi > s_lo + 0.1, round(s_lo, 3), round(s_hi, 3))
    from mixxer import vfx
    item = vfx.add('song', next(iter(vfx.VFX)))
    vfx.set_channel(item['id'], 'intensity')
    nt = vfx.comp_tree(sc)
    ok = False
    if nt is not None and nt.animation_data is not None:
        for d in nt.animation_data.drivers:
            vs = [v.targets[0].data_path for v in d.driver.variables]
            if any('intensity' in p for p in vs):
                ok = d.driver.is_simple_expression
    check('a Visual FX driven by intensity: a simple-expression driver reading AUDIO_CTRL["intensity"]', ok)
    bad = []
    for idb in list(bpy.data.objects) + list(bpy.data.node_groups) + list(bpy.data.materials) + \
            list(bpy.data.lights) + list(bpy.data.scenes):
        ad = getattr(idb, 'animation_data', None)
        for d in (ad.drivers if ad else []):
            if not d.driver.is_simple_expression:
                bad.append((idb.name, d.data_path, d.driver.expression))
    check('nothing needs Python at render time: every driver is a simple expression', not bad, bad[:5])
    # ------------------------------------------------------------------ a section edit
    secs = [dict(x) for x in SCM.song_sections(sc)]
    k = max(range(len(secs)), key=lambda i: secs[i]['end'] - secs[i]['start'])
    mid = transport.time_at_bar(sc, round(transport.bar_position(sc, 0.5 * (secs[k]['start'] + secs[k]['end']))))
    secs.insert(k + 1, dict(secs[k], start=float(mid)))
    bake.set_sections(sc, secs)
    check('a section split: the feel follows (%d sections measured)' % len(songfeel.sections(sc)),
          len(songfeel.sections(sc)) == len(secs))
    # ------------------------------------------------------------------ settings survive a new analysis
    p = os.path.join(AD, 'analysis.json')
    a = json.load(open(p))
    with open(p, 'w') as f:
        json.dump(a, f)
    songfeel.set_mark(sc, 0, 'SLOW')
    marks_before = dict((songfeel.load_settings(AD) or {}).get('marks') or {})
    bake.bake(sc, AD)
    stx = songfeel.load_settings(AD) or {}
    check('a new analysis of the song keeps its switch, marks and weights (and measures again)',
          stx.get('timing') is True and stx.get('marks') == marks_before and songfeel.timing_on(sc))
    # ------------------------------------------------------------------ a new song from the analysis job
    from mixxer.engine import pipeline
    nd = os.path.join(OUT, 'cache', 'new song')
    os.makedirs(nd, exist_ok=True)
    wav = os.path.join(OUT, 'new_song.wav')
    sr = 22050
    tt = np.arange(int(sr * 12.0)) / sr
    x = 0.05 * np.sin(2 * np.pi * 110 * tt)
    for b in np.arange(0, 12.0, 0.5):               # a kick on every beat at 120
        i = int(b * sr)
        L = min(int(0.12 * sr), len(x) - i)
        x[i:i + L] += 0.8 * np.exp(-np.arange(L) / (0.03 * sr)) * np.sin(2 * np.pi * 60 * np.arange(L) / sr)
    with wave.open(wav, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(x, -1, 1) * 32000).astype('<i2').tobytes())
    job = {'inputs': [{'path': wav, 'role': 'MIX', 'use': True}], 'out_dir': nd,
           'status': os.path.join(nd, 'status.json'), 'fps': 24, 'separate': False, 'neural': False,
           'grid': {}, 'cache_key': None}
    pipeline.run(job)
    stn = songfeel.load_settings(nd) or {}
    check('a new song (first analysis): the job leaves Feel-based timing on', stn.get('timing') is True and
          stn.get('origin') == 'new song', stn)
    pipeline.run(job)
    check('... a second analysis of it doesn\'t touch its settings', (songfeel.load_settings(nd) or {}) == stn)
    od = os.path.join(OUT, 'cache', 'old song 2')
    shutil.copytree(nd, od)
    os.remove(os.path.join(od, 'feel.json'))
    job2 = dict(job, out_dir=od, status=os.path.join(od, 'status.json'))
    pipeline.run(job2)
    check('... and an older song analysed again gets no feel.json from the job (timing stays off)',
          not os.path.exists(os.path.join(od, 'feel.json')))
    bake.bake(sc, nd)
    check('... baked, the new song has Feel-based timing on', songfeel.timing_on(sc) and
          sc.mixxer_feel.timing)
    # ------------------------------------------------------------------ a tempo-map song with DrumSep's pieces
    if MAP0 and os.path.exists(os.path.join(MAP0, 'analysis.json')):
        md = os.path.join(OUT, 'cache', 'map song')
        shutil.copytree(MAP0, md, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', 'feel.json',
                                                                'feel.npz', 'stems', 'analyses', '_camstrip'))
        sc3 = sc
        info3, _c, _d = bake.bake(sc3, md)
        us = songfeel.units(sc3)
        tm = (info3.get('beats') or {}).get('tempo_map') or []
        check('a tempo-map song: a unit for every part and section (%d parts, %d units), DrumSep\'s snare trusted'
              % (len(tm), len(us)), len(us) >= len(tm) and FE.snare_trust(info3) == 1.0 and
              all(u['bpm'] > 0 for u in us))
        t = 0.5 * (info3['sections'][0]['start'] + info3['sections'][0]['end'])
        line = songfeel.feel_line(sc3, t)
        check('... the Track panel\'s line: "%s"' % line, 'tracked' in line and 'feels like' in line)
except Exception:
    tb = traceback.format_exc()
    log('ERROR', tb)
    res['errors'].append(tb)
json.dump(res, open(os.path.join(OUT, 'result.json'), 'w'), indent=1)
ok = sum(res['checks'].values())
log('RESULT %d/%d checks, %d errors' % (ok, len(res['checks']), len(res['errors'])))
