"""Background test of BPM Cameras when the tempo shifts (v21): a synthetic song, 16 bars at 120 BPM then 16 at 150
(analysed here: a tempo map), with four BPM cameras on it, one across the tempo change, and a music Machine Shot on
the beat. Then the project tempo is changed through Mixxer's own operator (mixxer.reanalyze), the analysis and what
follows it, as the Track panel does: x2 and /2 on the whole song's tempo map, a typed tempo for bar 17's part, Bar 1
here, x2 on the first part, a typed steady tempo, x2, /2 and /2 again on the whole song, Follow and x2 there, and Reset
(x2 / /2 exact since v21: the beats doubled or thinned, in every mode). Each time every BPM camera:

  keeps its bars; starts on its first bar line's frame on the grid now; is built from the song's beats now (its
  plan's beats are the grid's); its keyed cuts are its plan's, each on the frame nearest a beat; its hits within half
  a frame of a beat; consecutive cuts a whole number of beats apart; quicker songs never give it more than a cut a
  beat; The Camera's Hits follow its new hits; plain keys only. The Machine Shot on the beat cuts on the beats too.

Blender -b --factory-startup --python bl_bpmtempo.py -- <src> <out_dir> [shot cache to copy]
"""
import json
import math
import os
import shutil
import sys
import time
import traceback
import wave

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, OUT = argv[0], argv[1]
CACHE0 = argv[2] if len(argv) > 2 else ''
os.makedirs(OUT, exist_ok=True)
FAV = os.path.join(OUT, 'favourite_shots.json')
if os.path.exists(FAV):
    os.remove(FAV)
os.environ['MX_FAV_FILE'] = FAV                 # (never the user's own favourites)
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

res = {'errors': [], 'checks': {}}
FPS_N = 50.0
PARTS = [(16, 120.0), (16, 150.0)]
STAGE = {'now': 'start', 'peak': 0.0}


def _watch(limit_gb=8.0):
    """Memory watch: the stage and the main thread's stack when this Blender passes 2, 4 and 8 GB (it stops itself at
    8 rather than let the system kill it)."""
    import subprocess
    import threading
    warned = set()
    while True:
        time.sleep(0.5)
        try:
            gb = float(subprocess.run(['ps', '-o', 'rss=', '-p', str(os.getpid())], capture_output=True,
                                      text=True).stdout.strip()) / (1024.0 ** 2)
        except Exception:
            continue
        STAGE['peak'] = max(STAGE['peak'], gb)
        for lim in (2.0, 4.0, limit_gb):
            if gb > lim and lim not in warned:
                warned.add(lim)
                print('MXBT MEMORY %.2f GB in %s' % (gb, STAGE['now']), flush=True)
                traceback.print_stack(sys._current_frames()[threading.main_thread().ident])
                sys.stdout.flush()
        if gb > limit_gb:
            print('MXBT stopping: over %.0f GB in %s' % (limit_gb, STAGE['now']), flush=True)
            os._exit(3)


__import__('threading').Thread(target=_watch, daemon=True).start()


def log(*a):
    print('MXBT', *a, flush=True)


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
    from mixxer import bake, bpmcams as BC, ops, sectioncams as SCM, transport
    from mixxer.engine import analyze, tempomap
    from mixxer.viz import groups, layers, scene as stage

    bt, dn = truth()
    dur = float(bt[-1]) + 1.5
    wav = os.path.join(OUT, 'bpm_tempo_song.wav')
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
    check('analysis: a tempo map, bar 1 at 120 and bar 17 at 150', B['mode'] == 'MAP' and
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
    st = sc.mixxer_shots
    SCM.sync(sc)
    SCM.fit_subject(sc)
    CAMS = [(3.0, 7.0, 'MB15'), (12.0, 20.0, 'M240-3'), (23.0, 27.0, 'MB8'), (27.0, 31.0, 'MB10')]
    uids = {}
    for b0, b1, code in CAMS:
        uids[code] = SCM.add_block(sc, b0, b1, dict(shot='', bpmcam=code, energy=1.0, lap_auto=False, lap=1.0),
                                   select_it=False)
    uM = SCM.add_block(sc, 8.0, 12.0, dict(shot='M120-18', lap_auto=True, beat_lock=True), select_it=False)
    t0 = time.time()
    SCM.apply(sc, wait=True)
    log('keyed in %.1f s' % (time.time() - t0))

    def fcurves(idb):
        ad = getattr(idb, 'animation_data', None)
        return list(bake._fcurves(idb)) if ad is not None and ad.action is not None else []

    def keyed_cuts():
        """Song frames where CAM_MX_Shot cuts: a Constant key with the next a quarter frame later (the first frame of
        the new set-up is that key's frame + 0.5)."""
        cam = bpy.data.objects.get(SCM.CAM)
        fc = next((f for f in fcurves(cam) if f.data_path == 'location' and f.array_index == 0), None) if cam else None
        if fc is None:
            return []
        n = len(fc.keyframe_points)
        co = np.empty(2 * n, np.float32)
        fc.keyframe_points.foreach_get('co', co)
        ip = np.empty(n, np.int32)
        fc.keyframe_points.foreach_get('interpolation', ip)
        t = co[0::2]
        return sorted(int(round(float(t[i]) + 0.5)) for i in range(n - 1) if ip[i] == 0 and
                      abs(float(t[i + 1]) - float(t[i]) - 0.25) < 1e-3)

    def runs():
        return [tuple(r) for r in json.loads(sc.get('mx_shot_runs', '[]') or '[]')]

    def song_beats():
        g = transport.grid_cache(sc)
        return np.asarray(g['bt'], dtype=np.float64)

    def grid_frames(G):
        """Every beat's song frame on the grid the cameras follow: the detected beats, and the grid carried on at its
        tempo before and after them (a camera past the last detected beat keeps going on it)."""
        bts = song_beats()
        b0 = int(transport.beat_times(sc)[1])
        return np.asarray([sf + float(G.time_at_beat(k - b0)) * fps for k in range(-64, len(bts) + 64)])

    def check_all(tag):
        """Every BPM camera on the grid as it is now."""
        G = SCM.grid(sc)
        bts = song_beats()
        bF = grid_frames(G)
        kc = keyed_cuts()
        rr = runs()
        by = {it.uid: it for it in st.blocks}
        bars_ok = all(abs(by[uids[c]].b0 - b0) < 1e-6 and abs(by[uids[c]].b1 - b1) < 1e-6 for b0, b1, c in CAMS)
        check('%s: every BPM camera keeps its bars' % tag, bars_ok,
              [(round(by[uids[c]].b0, 3), round(by[uids[c]].b1, 3)) for _a, _e, c in CAMS])
        bad = {}
        rep = {}
        for b0, b1, code in CAMS:
            it = by[uids[code]]
            p, F0, F1 = SCM.bpm_plan(sc, it, G)
            run = next((r for r in rr if r[3] == code), None)
            want_F0 = transport.frame_at(sc, float(G.time_at_bar(b0)))
            if F1 < F0 and want_F0 > sc.frame_end and run is None:
                rep[code] = 'past the song\'s end at this tempo: no frames, no keys'
                continue
            if p is None or run is None:
                bad[code] = 'no plan / no run'
                continue
            # built from the song's beats now
            times, downs = SCM.block_beats(sc, it.b0, it.b1, G)
            t_a, t_b = float(G.time_at_bar(b0)), float(G.time_at_bar(b1))
            grid_bt = [float(t) for t in bts if t_a - 1e-6 <= t <= t_b + 1e-6]
            same_beats = len(times) >= 2 and np.allclose(times[:len(grid_bt)], grid_bt[:len(times)], atol=1e-6)
            cuts = [int(c + F0 - 1) for c in p.cuts]
            hits = [h + F0 - 1 for h, _k in BC.hits(p)]
            mine = [c for c in kc if F0 < c <= F1]
            near = [min(abs(c - f) for f in bF) for c in cuts]
            near_h = [min(abs(h - f) for f in bF) for h in hits]
            kb = [int(round(float(G.beats(G.time(c))))) for c in cuts]     # (each cut's beat: checked just below)
            gaps = [kb[i + 1] - kb[i] for i in range(len(kb) - 1)]
            ev = SCM.shot_beat_events(sc, it, G)
            want_ev = [float(math.floor(h + 1e-6)) for h in hits]
            loc_bpm = 60.0 * (len(times) - 1) / max(times[-1] - times[0], 1e-6) if len(times) >= 2 else 0.0
            rep[code] = dict(F0=F0, run=run[:2], cuts=len(cuts), hits=len(hits), bpm=round(loc_bpm, 1),
                             worst_cut=round(max(near or [0]), 3), worst_hit=round(max(near_h or [0]), 3),
                             gaps=sorted(set(gaps)))
            probs = []
            if run[0] != want_F0 or F0 != want_F0:
                probs.append('starts at %s, the bar line is at %d' % (run[:2], want_F0))
            if not same_beats:
                probs.append('not built from the grid\'s beats')
            if mine != [c for c in cuts if F0 < c <= F1]:
                probs.append('keyed cuts %s != plan %s' % (mine[:6], cuts[:6]))
            if near and max(near) > 0.5 + 1e-6:
                probs.append('a cut %.2f frames off its beat' % max(near))
            if near_h and max(near_h) > 0.5 + 1e-6:
                probs.append('a hit %.2f frames off a beat' % max(near_h))
            if any(g < 1 for g in gaps):
                probs.append('two cuts on one beat: %s' % sorted(set(gaps)))
            if [f for f, _w in ev] != want_ev:
                probs.append('The Camera\'s Hits not its hits')
            if probs:
                bad[code] = probs
        log(tag, json.dumps(rep))
        check('%s: every BPM camera built from the beats now: its run on its first bar line\'s frame, its plan on '
              'the grid\'s beats, its keyed cuts its plan\'s on the frames nearest their beats, its hits on beats, '
              'its cuts whole beats apart, The Camera\'s Hits its hits' % tag, not bad, bad)
        cam = bpy.data.objects.get(SCM.CAM)
        drv = list(cam.animation_data.drivers) if cam is not None and cam.animation_data else []
        check('%s: ...plain keys, no drivers' % tag, cam is not None and not drv)
        # the music Machine Shot on the beat: its cuts on the beats
        itM = by[uM]
        runM = next((r for r in rr if r[3] == 'M120-18'), None)
        csM = [c for c in kc if runM and runM[0] < c <= runM[1]]
        badM = []
        NM = SCM.plan(sc, itM, G, SCM._Native('M120-18'))[3]
        eighths = 4.0 * NM / 16.0 < 1.0 - 1e-9       # (a slow song: a lap of fewer song beats than its own 16)
        step = 0.5 if eighths else 1.0
        for c in csM:                                    # (on the frame nearest its beat, or eighth)
            kb_ = round(float(G.beats(G.time(c))) / step) * step
            k0, k1 = float(G.beats(G.time(c - 0.5))), float(G.beats(G.time(c + 0.5)))
            if not (k0 - 1e-6 <= kb_ <= k1 + 1e-6):
                badM.append((c, round(k0, 3), round(k1, 3)))
        check('%s: ...the music Machine Shot on the beat (M120-18, bars 9-12, %s a lap): its cuts (%d) on the '
              '%s' % (tag, SCM.fmt_bars(NM), len(csM), 'eighths (double time: the song is slow for it)' if eighths
                      else 'beats'), len(csM) >= 2 and not badM and itM.b0 == 8.0, badM[:4])
        return rep

    rep0 = check_all('as analysed (120, then 150 from bar 17)')
    across = rep0.get('M240-3', {})
    check('...M240-3 across the change (bars 13-20): a cut on every beat at 120 and at 150',
          across.get('gaps') == [1.0], across)

    def beats_now():
        return np.asarray(transport.beat_times(sc)[0], dtype=np.float64)

    def bars_now():
        return set(np.round(beats_now()[np.asarray(transport.downbeats(sc), dtype=np.int64)], 6))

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
        t1 = time.time()
        STAGE['now'] = tag + ': the analysis'
        analyze.run([{'path': wav, 'role': 'MIX'}], AD, fps=24, neural_fn=neural,
                    hint_bpm=gs.get('hint_bpm'), force_mode=gs.get('force_mode'),
                    downbeat_time=gs.get('downbeat_time'), force_bpm=gs.get('force_bpm'),
                    beats_per_bar=int(gs.get('beats_per_bar') or 4),
                    grid={k: gs[k] for k in ('beats_per_bar', 'map_edits', 'midi') if gs.get(k)})
        STAGE['now'] = tag + ': what follows an analysis'
        log(tag, 'analysed in %.1f s, peak %.2f GB so far' % (time.time() - t1, STAGE['peak']))
        ops._after_analysis(sc, {'meta': {'dir': AD}}, {'result': {}})
        STAGE['now'] = tag + ': the cameras keyed'
        log(tag, 'after the analysis in %.1f s' % (time.time() - t1))
        SCM.apply(sc, wait=True)
        STAGE['now'] = tag + ': checks'
        b_ = (bake.song_cached(sc) or {}).get('beats') or {}
        log(tag, r, gs, 'analysed and keyed in %.1f s' % (time.time() - t1), b_.get('mode'),
            round(float(b_.get('bpm') or 0), 2), [(e['bar'], round(e['bpm'], 1)) for e in b_.get('tempo_map') or []])
        return b_

    bt_a, bars_a = beats_now(), bars_now()
    b_ = reanalyze('x2 on the whole song (the tempo map)', action='DOUBLE')
    tmx = [(e['bar'], round(e['bpm'], 3)) for e in b_.get('tempo_map') or []]
    check('x2 on the whole song, a tempo map: every part at exactly twice its tempo, the beats doubled exactly (one '
          'in the middle of every two), every bar line still one', b_.get('mode') == 'MAP' and
          [q for _b, q in tmx] == [240.0, 300.0] and np.allclose(beats_now(), tempomap.doubled(bt_a), atol=1e-6) and
          bars_a <= bars_now(), tmx, len(bt_a), len(beats_now()))
    rep = check_all('x2 on the tempo map (240, 300)')
    m3 = rep.get('M240-3', {})
    check('...M240-3 at 240 and 300 bpm: a cut every second beat', bool(m3) and min(m3.get('gaps') or [1]) >= 2, m3)
    b_ = reanalyze('/2 on the whole song (the tempo map)', action='HALF')
    check('/2 after x2: the tempo map exactly as analysed (120, 150), the same beats and bar lines',
          b_.get('mode') == 'MAP' and [round(e['bpm'], 3) for e in b_.get('tempo_map') or []] == [120.0, 150.0] and
          np.allclose(beats_now(), bt_a, atol=1e-9) and bars_now() == bars_a and
          not ops.grid_state(sc).get('map_edits'), b_.get('tempo_map'))
    check_all('x2 then /2 (as analysed)')
    b_ = reanalyze('typed tempo 160 for bar 17\'s part', action='SEG_BPM', seg=1, bpm=160.0)
    check('a typed tempo for bar 17\'s part: the map is 120, 160', [round(e['bpm']) for e in
                                                                   b_.get('tempo_map') or []] == [120, 160],
          b_.get('tempo_map'))
    check_all('160 from bar 17')
    btn = song_beats()
    d_now = transport.downbeats(sc)
    sc.frame_set(transport.frame_at(sc, float(btn[d_now[0] + 1])))
    b_ = reanalyze('Bar 1 here (a beat later)', action='DOWNBEAT')
    check('Bar 1 here: bar 1 a beat later', b_.get('downbeat_source') == 'user', b_.get('downbeat_source'))
    check_all('bar 1 a beat later')
    b_ = reanalyze('x2 on the first part', action='SEG_X2', seg=0)
    tm = [(e['bar'], round(e['bpm'])) for e in b_.get('tempo_map') or []]
    check('x2 on the first part: 240 there', bool(tm) and tm[0][1] == 240, tm)
    rep = check_all('240 on the first part')
    m15 = rep.get('MB15', {})
    check('...MB15 in the 240 part (bars 4-7): its hits follow the doubled beats', m15.get('bpm', 0) > 200, m15)
    b_ = reanalyze('a typed steady tempo 130', action='SET_BPM', bpm=130.0)
    check('a typed tempo (130): a steady grid at exactly 130', b_.get('mode') == 'STEADY' and
          abs(float(b_.get('bpm', 0)) - 130.0) < 1e-6, b_.get('mode'), b_.get('bpm'))
    rep = check_all('130 steady')
    bt_s, bars_s = beats_now(), bars_now()
    b_ = reanalyze('x2 on the whole song', action='DOUBLE')
    bpm2 = float(b_.get('bpm') or 0)
    log('x2 gave', round(bpm2, 2), b_.get('mode'))
    ut = float(ops.grid_state(sc).get('downbeat_time'))
    bn, dn_ = beats_now(), np.asarray(transport.downbeats(sc), dtype=np.int64)
    ku = int(np.argmin(np.abs(bn - ut)))
    check('x2 on the typed steady 130: exactly 260, steady, the beats doubled exactly, a bar every 4 beats with one '
          'on the beat nearest your Bar 1 here (%.3f s)' % ut, b_.get('mode') == 'STEADY' and
          abs(bpm2 - 260.0) < 1e-6 and np.allclose(bn, tempomap.doubled(bt_s), atol=1e-6) and
          set(np.diff(dn_).tolist()) == {4} and (ku - int(dn_[0])) % 4 == 0, b_.get('mode'), bpm2, ku, dn_[:3])
    rep2 = check_all('x2 (%.0f)' % bpm2)
    m3 = rep2.get('M240-3', {})
    check('...M240-3 at %.0f bpm: never more than a cut a beat (over 200 bpm every second beat)' % bpm2,
          bool(m3) and min(m3.get('gaps') or [1]) >= (2 if bpm2 > 200.5 else 1), m3)
    b_ = reanalyze('/2 on the whole song', action='HALF')
    log('/2 gave', round(float(b_.get('bpm') or 0), 2), b_.get('mode'))
    check('/2 after x2: exactly 130 again, the same beats and bar lines', abs(float(b_.get('bpm') or 0) - 130.0) <
          1e-6 and np.allclose(beats_now(), bt_s, atol=1e-9) and bars_now() == bars_s, b_.get('bpm'))
    check_all('/2 (%.0f)' % float(b_.get('bpm') or 0))
    b_ = reanalyze('/2 again', action='HALF')
    k1 = int(transport.downbeats(sc)[0]) if len(transport.downbeats(sc)) else 0
    check('/2 again: exactly 65, every other beat of 130\'s with bar 1\'s among them, every other bar line',
          abs(float(b_.get('bpm') or 0) - 65.0) < 1e-6 and set(np.round(beats_now(), 6)) <= set(np.round(bt_s, 6))
          and bars_now() <= bars_s and abs(2 * len(beats_now()) - len(bt_s)) <= 1, b_.get('bpm'), k1)
    check_all('/2 again (65)')
    itP = next(it for it in st.blocks if it.uid == uids['M240-3'])
    pP, F0P, F1P = SCM.bpm_plan(sc, itP)
    runP = next((r for r in json.loads(sc.get('mx_shot_runs', '[]') or '[]') if r[3] == 'M240-3'), None)
    endP = transport.frame_at(sc, float(SCM.grid(sc).time_at_bar(float(itP.b1)))) - 1
    check('...M240-3 running past the song\'s end at this tempo: planned to its own end bar line (%d frames), keyed '
          'to the song\'s end (frame %d) (v21: planned on the song\'s frames only, a cut shot there could run away)'
          % (endP - F0P + 1, sc.frame_end), pP is not None and endP > sc.frame_end and pP.n == endP - F0P + 1 and
          runP is not None and runP[1] == sc.frame_end, runP, pP and pP.n)
    b_ = reanalyze('x2 (back to 130)', action='DOUBLE')
    check('x2 after /2: exactly 130, the same beats again', abs(float(b_.get('bpm') or 0) - 130.0) < 1e-6 and
          np.allclose(beats_now(), bt_s, atol=1e-9), b_.get('bpm'))
    b_ = reanalyze('Tracked', action='TRACKED')
    check_all('tracked (%s)' % b_.get('mode'))
    bt_t, q_t = beats_now(), float(b_.get('bpm') or 0)
    b_ = reanalyze('x2 when following the tempo', action='DOUBLE')
    check('x2 when following the tempo (%.1f): still Follow, the beats doubled exactly (%.1f)' % (
        q_t, float(b_.get('bpm') or 0)), b_.get('mode') == 'TRACKED' and
          np.allclose(beats_now(), tempomap.doubled(bt_t), atol=1e-6), b_.get('mode'))
    check_all('x2 when following')
    b_ = reanalyze('/2 when following', action='HALF')
    check('/2 there: as it was', np.allclose(beats_now(), bt_t, atol=1e-9), b_.get('mode'))
    b_ = reanalyze('Reset', action='RESET')
    check('Reset: Mixxer\'s own tempo map again (120, 150)', b_.get('mode') == 'MAP' and
          [round(e['bpm']) for e in b_.get('tempo_map') or []] == [120, 150], b_.get('mode'), b_.get('tempo_map'))
    check_all('reset')
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())

n_ok = sum(1 for v in res['checks'].values() if v)
log('RESULT pass %d fail %d errors %d' % (n_ok, len(res['checks']) - n_ok, len(res['errors'])))
with open(os.path.join(OUT, 'results.json'), 'w') as f:
    json.dump(res, f, indent=1)
