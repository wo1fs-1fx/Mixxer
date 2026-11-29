"""Background test of the project tempo in Blender (v17): a synthetic song, 16 bars at 120 BPM then 16 at 150, analysed
here with Beat This!-style runs on the mix and the drums stem. Checks the grid kept with the scene
(scene['mixxer_beats']: the bars stay right with the song's folder gone; an older scene without it reads
analysis.json), the confidence lines the Track panel shows, and that changing the project tempo re-keys the cameras
on the same bars: a typed tempo for the second part (the tempo map), Bar 1 here, x2 on the first part, and a typed
steady tempo, each through Mixxer's own operator (mixxer.reanalyze), the analysis and what follows it. Each time:
every camera keeps its bars, its keys start on its first bar line's new frame, a music shot's cuts land on the new
grid's beats, plain keys (no drivers).

Blender -b --factory-startup --python bl_projecttempo.py -- <src> <out_dir> [shot cache to copy]
"""
import json
import os
import shutil
import sys
import time
import traceback
import wave

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, OUT = argv[0], argv[1]
CACHE0 = argv[2] if len(argv) > 2 else ''
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

os.makedirs(OUT, exist_ok=True)
res = {'errors': [], 'checks': {}}
FPS_N = 50.0
PARTS = [(16, 120.0), (16, 150.0)]


def log(*a):
    print('MXPT', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def truth(t0=0.6):
    beats, downs, t = [], [], t0
    for bars, q in PARTS:
        for _ in range(bars):
            downs.append(len(beats))
            for _k in range(4):
                beats.append(t)
                t += 60.0 / q
    beats.append(t)
    downs.append(len(beats) - 1)
    return np.array(beats), np.array(downs)


def bumps(times, n, peak=6.0, width=1.2, base=-8.0):
    t = np.arange(n) / FPS_N
    x = np.full(n, base)
    for c in times:
        x = np.maximum(x, base + (peak - base) * np.exp(-0.5 * ((t - c) * FPS_N / width) ** 2))
    return x


def render_song(path, bt, dn, seconds, sr=44100):
    rng = np.random.default_rng(11)
    n = int(seconds * sr)
    x = np.zeros(n)
    tt = np.arange(int(0.25 * sr)) / sr
    kick = np.sin(2 * np.pi * np.cumsum(45 + 90 * np.exp(-tt * 35)) / sr) * np.exp(-tt * 12)
    snare = np.convolve(rng.standard_normal(len(tt)), np.ones(3) / 3, 'same') * np.exp(-tt * 22) * 0.5
    bass = np.sin(2 * np.pi * 55 * tt) * np.exp(-tt * 3) * 0.5
    dset = set(int(i) for i in dn)
    for k, t in enumerate(bt[:-1]):
        i = int(t * sr)
        s = kick if (k in dset or k % 2 == 0) else snare
        e = min(n, i + len(s))
        x[i:e] += s[:e - i]
        if k in dset:
            x[i:e] += bass[:e - i]
    x = x / max(1e-9, np.abs(x).max()) * 0.8
    pcm = (np.clip(x, -1, 1) * 32767).astype('<i2')
    with wave.open(path, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(np.repeat(pcm[:, None], 2, axis=1).tobytes())


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, ops, sectioncams as SCM, tempo_ui, transport
    from mixxer.engine import analyze, tempomap
    from mixxer.viz import groups, layers, scene as stage

    bt, dn = truth()
    dur = float(bt[-1]) + 1.5
    wav = os.path.join(OUT, 'project_tempo_song.wav')
    render_song(wav, bt, dn, dur)
    nfr = int(dur * FPS_N)

    def neural(srcs):
        out = {}
        for k, j in (('mix', 0.002), ('drums', 0.0015)):
            b_ = bt + np.random.default_rng(len(k)).normal(0.0, j, len(bt))
            bl, dl = bumps(b_, nfr), bumps(bt[dn], nfr, peak=5.0)
            r = tempomap.neural_result(bl, dl)
            out[k] = dict(beats=r['beats'].tolist(), downbeats=r['downbeats'].tolist(), beat_logits=bl,
                          down_logits=dl, fingerprint='test-' + k, device='cpu', seconds=0.0, cached=False)
        return out

    AD = os.path.join(OUT, 'analysis')
    if os.path.exists(AD):
        shutil.rmtree(AD)
    info = analyze.run([{'path': wav, 'role': 'MIX'}], AD, fps=24, neural_fn=neural)
    B = info['beats']
    tmap = [(e['bar'], round(e['bpm'])) for e in B['tempo_map']]
    check('analysis: a tempo map, bar 1 at 120 and bar 17 at 150 (Tempo Map on its own)', B['mode'] == 'MAP' and
          tmap == [(1, 120), (17, 150)], B['mode'], tmap)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    SHOTCACHE = os.path.join(OUT, 'shotcache')
    if CACHE0 and os.path.isdir(CACHE0) and not os.path.exists(SHOTCACHE):
        shutil.copytree(CACHE0, SHOTCACHE, ignore=shutil.ignore_patterns('_jobs'))
    sc.mixxer.cache_dir = SHOTCACHE
    sc['mixxer_inputs'] = json.dumps([wav])
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    layers.apply_look('RIBBONS')
    sf, fps = transport.start_frame(sc), transport.fps(sc)

    # ------------------------------------------------------------------ the grid kept with the scene
    g = sc.get('mixxer_beats')
    t_ = np.asarray(g['t'].to_list() if g is not None else [])
    check('the project tempo is kept with the scene: every beat and bar line (scene["mixxer_beats"])',
          g is not None and len(t_) == len(B['beat_times']) and np.allclose(t_, B['beat_times'], atol=1e-5) and
          list(g['d']) == list(B['downbeats']), len(t_))
    bars0 = [round(float(transport.time_at_bar(sc, b)), 5) for b in (1.0, 9.0, 17.0, 25.0)]
    away = AD + '_away'
    os.rename(AD, away)
    transport._BT.clear()
    bars1 = [round(float(transport.time_at_bar(sc, b)), 5) for b in (1.0, 9.0, 17.0, 25.0)]
    pos1 = transport.position(sc, float(B['beat_times'][B['downbeats'][16]]) + 0.002)
    os.rename(away, AD)
    check('...the song\'s folder gone (another Mac): the bars and the position read from the scene, the same',
          bars1 == bars0 and pos1[:2] == (17, 1), bars0, bars1, pos1)
    keep = dict(g.to_dict())
    del sc['mixxer_beats']
    transport._BT.clear()
    bars2 = [round(float(transport.time_at_bar(sc, b)), 5) for b in (1.0, 9.0, 17.0, 25.0)]
    sc['mixxer_beats'] = keep
    transport._BT.clear()
    check('...a scene from before v17 (no grid kept): read from analysis.json, the same bars',
          np.allclose(bars2, bars0, atol=2e-5), bars2)

    # ------------------------------------------------------------------ the confidence the Track panel shows
    bi = bake.song_cached(sc)['beats']
    nr = bi.get('neural') or {}
    lines = tempo_ui.vote_lines(bi, nr, nr.get('vote') or {}) if nr.get('vote') else []
    log('track panel', [x[0] for x in lines])
    check('the Track panel\'s confidence lines: which run won, how sure, how well the runs and Mixxer\'s own '
          'tracker agree', len(lines) >= 3 and lines[0][0].startswith('Tempo from Beat This!') and
          'confidence' in lines[0][0] and 'mix and drums runs agree' in lines[1][0] and
          lines[2][0].startswith("Mixxer's own tracker"), [x[0] for x in lines])

    # ------------------------------------------------------------------ cameras on the bars
    st = sc.mixxer_shots
    SCM.sync(sc)
    SCM.fit_subject(sc)
    uA = SCM.add_block(sc, 4.0, 8.0, dict(shot='O1', lap_auto=False, lap=1.0))
    uB = SCM.add_block(sc, 13.0, 21.0, dict(shot='M120-18', lap_auto=True, beat_lock=True))
    uC = SCM.add_block(sc, 24.0, 28.0, dict(shot='M240-3', lap_auto=True, beat_lock=True))
    t0 = time.time()
    SCM.apply(sc, wait=True)
    log('keyed in %.1f s' % (time.time() - t0))

    def runs():
        return [tuple(r) for r in json.loads(sc.get('mx_shot_runs', '[]') or '[]')]

    def fcurves(idb):
        ad = getattr(idb, 'animation_data', None)
        return list(bake._fcurves(idb)) if ad is not None and ad.action is not None else []

    def cut_frames(F0, F1):
        """Frames where the shot camera cuts inside frames F0..F1 (its Constant keys: the frame after one shows
        the new set-up)."""
        cam = bpy.data.objects.get(SCM.CAM)
        fc = next((f for f in fcurves(cam) if f.data_path == 'location' and f.array_index == 0), None)
        if fc is None:
            return []
        n = len(fc.keyframe_points)
        co = np.empty(2 * n, np.float32)
        fc.keyframe_points.foreach_get('co', co)
        ip = np.empty(n, np.int32)
        fc.keyframe_points.foreach_get('interpolation', ip)
        t = co[0::2]
        return [int(round(float(t[i]) + 0.5)) for i in range(n - 1) if ip[i] == 0 and F0 <= t[i] < F1 - 0.6 and
                abs(float(t[i + 1]) - float(t[i]) - 0.25) < 1e-3]

    def on_beats(F0, F1):
        """Every cut in F0..F1 lands on a beat of the song's grid now: the frame nearest it (v21; before, the first
        frame at or after it)."""
        G = SCM.grid(sc)
        cs = cut_frames(F0, F1)
        bad = []
        for c in cs:
            kb = int(round(float(G.beats(G.time(c)))))
            k0, k1 = float(G.beats(G.time(c - 0.5))), float(G.beats(G.time(c + 0.5)))
            if not (k0 - 1e-6 <= kb <= k1 + 1e-6):
                bad.append((c, round(k0, 3), round(k1, 3)))
        return cs, bad

    def keyed_on_bars(tag):
        """Every camera keeps its bars, its keys start on its first bar line's frame now; music shots' cuts on the
        beats."""
        rr = runs()
        by = {it.uid: it for it in st.blocks}
        want = {u: (round(by[u].b0, 4), round(by[u].b1, 4)) for u in (uA, uB, uC)}
        firsts = sorted(r[0] for r in rr)
        need = sorted(transport.frame_at(sc, SCM.bar_time(sc, by[u].b0)) for u in (uA, uB, uC))
        check('%s: every camera keeps its bars (4-8, 13-21, 24-28)' % tag,
              want == {uA: (4.0, 8.0), uB: (13.0, 21.0), uC: (24.0, 28.0)}, want)
        check('%s: ...its keys start on its first bar line\'s frame on the grid now %s' % (tag, firsts),
              firsts == need, need, rr)
        rb = next((r for r in rr if r[3] == 'M120-18'), None)
        cs, bad = on_beats(rb[0], rb[1]) if rb else ([], ['no run'])
        check('%s: ...the music shot\'s cuts on the song\'s beats (%d cuts)' % (tag, len(cs)), len(cs) >= 8 and
              not bad, bad[:4], cs[:8])
        cam = bpy.data.objects.get(SCM.CAM)
        drv = list(cam.animation_data.drivers) if cam is not None and cam.animation_data else []
        check('%s: ...plain keys, no drivers (nothing runs at render time)' % tag, cam is not None and not drv)
        return firsts

    first0 = keyed_on_bars('as analysed')
    rb = next(r for r in runs() if r[3] == 'M120-18')
    cs = cut_frames(rb[0], rb[1])
    G = SCM.grid(sc)
    ks = [int(round(float(G.beats(G.time(c))))) for c in cs]       # (each cut's beat: the frame nearest it, v21)
    check('...across the tempo change at bar 17 (120 -> 150) the cuts stay a beat apart',
          sorted(set(np.diff(ks).tolist())) == [1] and any(k >= 64 for k in ks) and any(k < 64 for k in ks), ks)

    # ------------------------------------------------------------------ Kinetic's timing on the bars
    ks = sc.kinetic
    sc.frame_set(transport.frame_at(sc, transport.time_at_bar(sc, 18.0) + 0.02))
    bpy.ops.mixxer.kin_timing(which='BARS4')

    def kin_want():
        f0 = transport.frame_at(sc, transport.time_at_bar(sc, 18.0))
        return f0, transport.frame_at(sc, transport.time_at_bar(sc, 22.0)) - f0
    kin0 = (int(ks.start), int(ks.duration))
    check('Kinetic\'s Timing: 4 Bars from the playhead (bars 19-22)', kin0 == kin_want(), kin0, kin_want())

    # ------------------------------------------------------------------ changing the project tempo
    def reanalyze(tag, **kw):
        """Mixxer's own operator, then the analysis with what it asked for, then what follows an analysis."""
        got = {}

        def fake_start(context, files, report=None, grid=None, **k2):
            got['grid'] = grid or {}
            return {'FINISHED'}
        real = ops.start_import
        ops.start_import = fake_start
        try:
            r = bpy.ops.mixxer.reanalyze('EXEC_DEFAULT', **kw)
        finally:
            ops.start_import = real
        gs = ops.grid_state(sc)
        for k, v in (got.get('grid') or {}).items():
            if v is None:
                gs.pop(k, None)
            else:
                gs[k] = v
        sc['mixxer_grid'] = json.dumps(gs)
        log(tag, r, gs)
        t1 = time.time()
        analyze.run([{'path': wav, 'role': 'MIX'}], AD, fps=24, neural_fn=neural,
                    hint_bpm=gs.get('hint_bpm'), force_mode=gs.get('force_mode'),
                    downbeat_time=gs.get('downbeat_time'), force_bpm=gs.get('force_bpm'),
                    beats_per_bar=int(gs.get('beats_per_bar') or 4),
                    grid={k: gs[k] for k in ('beats_per_bar', 'map_edits', 'midi') if gs.get(k)})
        ops._after_analysis(sc, {'meta': {'dir': AD}}, {'result': {}})
        SCM.apply(sc, wait=True)
        b_ = (bake.song_cached(sc) or {}).get('beats') or {}
        log(tag, 'analysed and keyed in %.1f s' % (time.time() - t1), b_.get('mode'),
            [(e['bar'], round(e['bpm'], 1)) for e in b_.get('tempo_map') or []])
        return b_

    b_ = reanalyze('typed tempo for bar 17\'s part', action='SEG_BPM', seg=1, bpm=160.0)
    check('a typed tempo for bar 17\'s part (160): the tempo map has it', [round(e['bpm']) for e in
                                                                          b_.get('tempo_map') or []] == [120, 160],
          b_.get('tempo_map'))
    first1 = keyed_on_bars('160 from bar 17')
    check('...the cameras after bar 17 move with their bars, the ones before stay',
          first1[0] == first0[0] and first1[1] == first0[1] and first1[2] != first0[2], first0, first1)
    kin1 = (int(ks.start), int(ks.duration))
    check('...Kinetic\'s 4 bars follow: the same bars 19-22 at 160 (frames %d +%d, were %d +%d)' % (kin1 + kin0),
          kin1 == kin_want() and kin1 != kin0, kin1, kin_want())
    i1 = int(b_.get('downbeats', [0])[0]) if b_.get('downbeats') else None
    bt_now = transport.beat_times(sc)[0]
    d_now = transport.downbeats(sc)
    sc.frame_set(transport.frame_at(sc, float(bt_now[d_now[0] + 1])))
    b_ = reanalyze('Bar 1 here', action='DOWNBEAT')
    first2 = keyed_on_bars('Bar 1 a beat later')
    bt2 = transport.beat_times(sc)[0]
    d2 = transport.downbeats(sc)
    beat_f = int(round(60.0 / 120.0 * fps))
    check('...Bar 1 here: bar 1 a beat later; the cameras in its part a beat later on their same bars, the one in '
          'the next part (bar 17 on: its own bar lines) where it was',
          b_.get('downbeat_source') == 'user' and abs(float(bt2[d2[0]]) - float(bt_now[d_now[0] + 1])) < 0.03 and
          [f2 - f1 for f1, f2 in zip(first1, first2)] == [beat_f, beat_f, 0], first1, first2)
    b_ = reanalyze('x2 on the first part', action='SEG_X2', seg=0)
    tm = [(e['bar'], round(e['bpm'])) for e in b_.get('tempo_map') or []]
    check('x2 on the first part: 240 BPM there, so twice the bars before the change', tm and tm[0][1] == 240 and
          any(bar > 17 and q == 160 for bar, q in tm), tm)
    keyed_on_bars('x2')
    b_ = reanalyze('a typed steady tempo', action='SET_BPM', bpm=130.0)
    check('a typed tempo (130): a steady grid at exactly 130', b_.get('mode') == 'STEADY' and
          abs(float(b_.get('bpm', 0)) - 130.0) < 1e-6, b_.get('mode'), b_.get('bpm'))
    keyed_on_bars('130 steady')
    lines = tempo_ui.vote_lines(b_, b_.get('neural') or {}, (b_.get('neural') or {}).get('vote') or {}) \
        if (b_.get('neural') or {}).get('vote') else []
    check('...and the Track panel says your tempo stands', any('Your tempo stands' in x[0] for x in lines),
          [x[0] for x in lines])
    g2 = sc.get('mixxer_beats')
    check('...kept with the scene again (the new grid)', g2 is not None and
          abs(60.0 / float(np.median(np.diff(np.asarray(g2['t'].to_list())))) - 130.0) < 0.05)
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())

n_ok = sum(1 for v in res['checks'].values() if v)
log('RESULT pass %d fail %d errors %d' % (n_ok, len(res['checks']) - n_ok, len(res['errors'])))
with open(os.path.join(OUT, 'results.json'), 'w') as f:
    json.dump(res, f, indent=1)
