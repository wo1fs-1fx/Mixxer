"""BPM Cameras and Auto Shots when the tempo shifts, inside Mixxer (a test build), through the Track panel's own
buttons and the analysis job behind them:

    Mixxer --enable-event-simulate --python gui_bpmtempo.py
    env: MX_TEST_OUT (folder), MX_TEST_FILES (a song), MX_TEST_CACHE (its song folder for the test),
         MX_FAV_FILE (a test favourites file: never yours)

Auto Shots with BPM Cameras on the song as analysed; then x2, /2, a typed tempo, Bar 1 here and Reset (each a new
analysis in the background, then the cameras keyed again): x2 and /2 exact (v21: the beats doubled, then exactly as
they were); every time every BPM camera keeps its bars, is built from the beats now, its keyed cuts are its plan's,
each on the frame nearest a beat, its hits on beats, never more than a cut a beat (the cut shots every second beat in
bars quicker than 200 BPM, 210 once cutting on every beat, as the engine's rule). Then Auto Shots with Machine Shots:
every camera on the beat, every cut on the frame nearest a beat, before and after x2. Never saves the file. Results in
tempo_log.txt (PASS / FAIL)."""
import json
import os
import time
import traceback

import bpy
import numpy as np

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_bpmtempo'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
CACHE = os.environ.get('MX_TEST_CACHE', '')
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'tempo_log.txt'), 'w')
S = {'pass': 0, 'fail': 0, 't0': time.time()}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXTEMPOGUI', *a, flush=True)


def check(name, ok, *info):
    S['pass' if ok else 'fail'] += 1
    log('PASS' if ok else 'FAIL', name, *info)


def win():
    return bpy.context.window_manager.windows[0]


def ctx(area_type='VIEW_3D'):
    w = win()
    area = next((a for a in w.screen.areas if a.type == area_type), None) or \
        max(w.screen.areas, key=lambda a: a.width * a.height)
    region = next((r for r in area.regions if r.type == 'WINDOW'), area.regions[0])
    return {'window': w, 'screen': w.screen, 'area': area, 'region': region}


def shot(name):
    p = os.path.join(OUT, name + '.png')
    try:
        with bpy.context.temp_override(**ctx()):
            bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=2)
            bpy.ops.screen.screenshot(filepath=p)
    except Exception as e:
        log('shot failed', name, repr(e))
    return p


def keyed_cuts():
    from mixxer import bake, sectioncams as SCM
    out = set()
    for name in (SCM.CAM, SCM.CAM_FISH, SCM.CAM_FLAT):
        cam = bpy.data.objects.get(name)
        if cam is None or cam.animation_data is None or cam.animation_data.action is None:
            continue
        fc = next((f for f in bake._fcurves(cam) if f.data_path == 'location' and f.array_index == 0), None)
        if fc is None:
            continue
        n = len(fc.keyframe_points)
        co = np.empty(2 * n, np.float32)
        fc.keyframe_points.foreach_get('co', co)
        ip = np.empty(n, np.int32)
        fc.keyframe_points.foreach_get('interpolation', ip)
        t = co[0::2]
        for i in range(n - 1):
            if ip[i] == 0 and abs(float(t[i + 1]) - float(t[i]) - 0.25) < 1e-3:
                out.add(int(round(float(t[i]) + 0.5)))
    return sorted(out)


def grid_frames():
    """Every beat's frame on the grid the cameras follow (the detected beats and the grid carried on past them)."""
    from mixxer import sectioncams as SCM, transport
    sc = bpy.context.scene
    G = SCM.grid(sc)
    bt, b0 = transport.beat_times(sc)
    sf, fps = transport.start_frame(sc), transport.fps(sc)
    return G, np.asarray([sf + float(G.time_at_beat(k - b0)) * fps for k in range(-64, len(bt) + 64)])


def bpm_check(tag, bars0):
    """Every BPM camera on the grid as it is now."""
    from mixxer import bpmcams as BC, sectioncams as SCM, transport
    sc = bpy.context.scene
    st = sc.mixxer_shots
    G, bF = grid_frames()
    kc = keyed_cuts()
    rr = [tuple(r) for r in json.loads(sc.get('mx_shot_runs', '[]') or '[]')]
    bpms = sorted((it for it in st.blocks if SCM.is_bpm(it)), key=lambda x: x.b0)
    bars = [(round(it.b0, 3), round(it.b1, 3), it.bpmcam) for it in bpms]
    check('%s: the BPM cameras keep their bars and shots (%d)' % (tag, len(bars)), bars == bars0, bars[:4])
    bad, n_c, n_h, gaps_all = {}, 0, 0, set()
    sf = transport.start_frame(sc)
    for it in bpms:
        p, F0, F1 = SCM.bpm_plan(sc, it, G)
        if F1 < max(F0, sf):
            continue
        run = next((r for r in rr if r[3] == it.bpmcam and r[0] == max(F0, sf)), None)
        probs = []
        if p is None or run is None:
            bad[it.bpmcam + '@%g' % it.b0] = 'no plan / not keyed (%s)' % (run,)
            continue
        if F0 != transport.frame_at(sc, float(G.time_at_bar(float(it.b0)))):    # (its plan from its first bar
            probs.append('starts at %d' % F0)                                     # line, before the song too)
        times, _d = SCM.block_beats(sc, it.b0, it.b1, G)
        tt = np.asarray(times, dtype=np.float64)
        bt = np.asarray(transport.beat_times(sc)[0])
        inside = bt[(bt >= tt[0] - 1e-6) & (bt <= tt[-1] + 1e-6)]
        mine_t = tt[(tt >= inside[0] - 1e-6) & (tt <= inside[-1] + 1e-6)] if len(inside) else tt[:0]
        if len(inside) >= 2 and (len(mine_t) != len(inside) or not np.allclose(mine_t, inside, atol=1e-6)):
            probs.append('not built from the beats now')
        cuts = [int(c + F0 - 1) for c in p.cuts]
        mine = [c for c in kc if run[0] < c <= run[1]]
        want = [c for c in cuts if run[0] < c <= run[1]]
        if mine != want:
            probs.append('keyed cuts %s != plan %s' % (mine[:5], want[:5]))
        off = [float(np.min(np.abs(bF - c))) for c in cuts]
        if off and max(off) > 0.5 + 1e-6:
            probs.append('a cut %.2f frames off its beat' % max(off))
        hs = [h + F0 - 1 for h, _k in BC.hits(p)]
        offh = [float(np.min(np.abs(bF - h))) for h in hs]
        if offh and max(offh) > 0.5 + 1e-6:
            probs.append('a hit %.2f frames off a beat' % max(offh))
        kb = [int(round(float(G.beats(G.time(c))))) for c in cuts]
        gaps = set(kb[i + 1] - kb[i] for i in range(len(kb) - 1))
        gaps_all |= set((it.bpmcam, g) for g in gaps)
        if gaps and min(gaps) < 1:
            probs.append('two cuts on one beat (%s)' % sorted(gaps))
        steps = (p.info or {}).get('steps') or []
        if it.bpmcam in ('M240-3', 'MB8') and steps:      # (their cut on every beat up to 200 BPM, kept to 210)
            quick = []
            for i, stp in enumerate(steps):
                B = float(p.grid.bar_beat(i))
                lim = 0.285 if i > 0 and steps[i - 1] == 1 else 0.3
                if stp == 1 and B < lim - 1e-9:
                    quick.append((i, round(60.0 / B)))
            if quick:
                probs.append('a cut every beat in bars at %s bpm' % quick[:4])
        n_c += len(cuts)
        n_h += len(hs)
        if probs:
            bad[it.bpmcam + '@%g' % it.b0] = probs
    check('%s: every BPM camera built from the beats now, its keyed cuts its plan\'s on the frames nearest their '
          'beats, its hits on beats, never more than a cut a beat (over 200 BPM every second beat for the cut shots) '
          '(%d cuts, %d hits)' % (tag, n_c, n_h), not bad and n_c > 20, bad, sorted(gaps_all)[:12])


def machine_check(tag):
    """Every Auto Shot a music shot on the beat; every cut of theirs on the frame nearest a beat (or eighth)."""
    from mixxer import shots as SH
    sc = bpy.context.scene
    st = sc.mixxer_shots
    G, bF = grid_frames()
    kc = keyed_cuts()
    rr = [tuple(r) for r in json.loads(sc.get('mx_shot_runs', '[]') or '[]')]
    au = sorted((it for it in st.blocks if it.shot), key=lambda x: x.b0)
    free = [it.shot for it in au if not (it.beat_lock and SH.shot(it.shot).get('bpm'))]
    half = np.sort(np.concatenate([bF, 0.5 * (bF[:-1] + bF[1:])]))
    bad, n = [], 0
    for r in rr:
        if not r[3] or r[3].startswith('CAM') or SH.shot(r[3]) is None:
            continue
        for c in kc:
            if r[0] < c <= r[1]:
                n += 1
                if float(np.min(np.abs(half - c))) > 0.5 + 1e-6:
                    bad.append((r[3], c))
    check('%s: every Auto Shot a music shot on the beat (%d), every cut (%d) on the frame nearest a beat or eighth'
          % (tag, len(au), n), au and not free and not bad and n > 10, free[:4], bad[:4])


def steps():
    yield 4.0
    sc = bpy.context.scene
    if CACHE:
        os.makedirs(CACHE, exist_ok=True)
        sc.mixxer.cache_dir = CACHE
    with bpy.context.temp_override(**ctx()):
        r = bpy.ops.mixxer.import_audio('EXEC_DEFAULT', filepath=FILES[0])
    log('import', r)
    yield 2.0
    while bpy.context.scene.mixxer.busy and time.time() - S['t0'] < 1700:
        yield 1.0
    sc = bpy.context.scene
    sc.audio_volume = 0.0
    log('imported in %.0f s |' % (time.time() - S['t0']), sc.mixxer.status)
    from mixxer import bake, sectioncams as SCM, transport
    from mixxer.shots import sampler
    st = sc.mixxer_shots

    def song_bpm():
        b = (bake.song_cached(sc) or {}).get('beats') or {}
        return float(b.get('bpm') or 0), b.get('mode'), [(e.get('bar'), round(float(e.get('bpm', 0)), 1))
                                                         for e in b.get('tempo_map') or []][:6]

    def tempo(action, **kw):
        """A Track panel button: Mixxer's own operator, the analysis in the background, the cameras keyed again."""
        t0 = time.time()
        with bpy.context.temp_override(**ctx()):
            r_ = bpy.ops.mixxer.reanalyze('EXEC_DEFAULT', action=action, **kw)
        log(action, kw, r_)
        yield 2.0
        while sc.mixxer.busy and time.time() - t0 < 900:
            yield 1.0
        yield 3.0
        while (sampler.running() or sampler.WAITING) and time.time() - t0 < 1200:
            yield 1.0
        yield 1.0
        log(action, 'analysed and keyed again in %.0f s |' % (time.time() - t0), song_bpm(), sc.mixxer.status)

    # ------------------------------------------------------------------ BPM Cameras on the song as analysed
    bpm0 = song_bpm()
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.shots_auto('EXEC_DEFAULT', kind='BPM')
    yield 2.0
    bars0 = [(round(it.b0, 3), round(it.b1, 3), it.bpmcam) for it in sorted(st.blocks, key=lambda x: x.b0)
             if SCM.is_bpm(it)]
    log('auto BPM', bars0[:8], bpm0)
    bpm_check('as analysed (%.0f)' % bpm0[0], bars0)
    shot('t01_as_analysed')
    from mixxer.engine import tempomap

    def bar_lines():
        bt_ = np.asarray(transport.beat_times(sc)[0], dtype=np.float64)
        return bt_[np.asarray(transport.downbeats(sc), dtype=np.int64)]

    def within(a, b, tol=1e-4):
        """Every time in a has one in b within tol (two analyses of the same audio differ by a few microseconds:
        Beat This! on the GPU)."""
        b = np.sort(np.asarray(b, dtype=np.float64))
        return len(b) > 0 and all(float(np.min(np.abs(b - x))) <= tol for x in np.asarray(a, dtype=np.float64))
    bt_a = np.asarray(transport.beat_times(sc)[0], dtype=np.float64)
    dn_a = bar_lines()
    yield from tempo('DOUBLE')
    b1 = song_bpm()
    bt_x = np.asarray(transport.beat_times(sc)[0], dtype=np.float64)
    check('x2: the song\'s tempo exactly doubled (%.1f -> %.1f), every part (%s; each snapped to a clean BPM on its '
          'own), a beat in the middle of every two, every bar line still one' % (bpm0[0], b1[0], b1[2]),
          abs(b1[0] - 2 * bpm0[0]) < 0.01 and b1[1] == bpm0[1] and len(b1[2]) == len(bpm0[2]) and
          all(abs(q2 - 2 * q1) <= 0.006 * 2 * q1 for (_b2, q2), (_b1, q1) in zip(b1[2], bpm0[2])) and
          len(bt_x) == 2 * len(bt_a) - 1 and np.allclose(bt_x, tempomap.doubled(bt_a), atol=1e-4) and
          within(dn_a, bar_lines()), b1, len(bt_a), len(bt_x))
    bpm_check('x2 (%.0f)' % b1[0], bars0)
    shot('t02_x2')
    yield from tempo('HALF')
    b2 = song_bpm()
    bt_h = np.asarray(transport.beat_times(sc)[0], dtype=np.float64)
    check('/2: exactly as analysed again (%.1f), the same beats and bar lines' % b2[0], abs(b2[0] - bpm0[0]) < 0.01
          and b2[1:] == bpm0[1:] and len(bt_h) == len(bt_a) and np.allclose(bt_h, bt_a, atol=1e-4) and
          len(bar_lines()) == len(dn_a) and within(dn_a, bar_lines()), b2)
    bpm_check('/2 (%.0f)' % b2[0], bars0)
    yield from tempo('SET_BPM', bpm=170.0)
    b3 = song_bpm()
    check('a typed tempo: 170, steady', abs(b3[0] - 170.0) < 1e-3 and b3[1] == 'STEADY', b3)
    bpm_check('typed 170', bars0)
    shot('t03_typed_170')
    bt, b0 = transport.beat_times(sc)
    d0 = transport.downbeats(sc)
    sc.frame_set(transport.frame_at(sc, float(bt[d0[0] + 1])))
    yield 0.5
    t_bar1 = float(bt[d0[0] + 1])
    yield from tempo('DOWNBEAT')
    bt2, _b = transport.beat_times(sc)
    d2 = transport.downbeats(sc)
    bl2 = np.asarray(bt2, dtype=np.float64)[np.asarray(d2, dtype=np.int64)]
    check('Bar 1 here: the bar lines a beat later, one where the playhead was', float(np.min(np.abs(bl2 - t_bar1))) <
          0.03 and float(np.min(np.abs(bl2 - float(bt[d0[0]])))) > 0.1, round(float(bt2[d2[0]]), 3), round(t_bar1, 3))
    bpm_check('bar 1 a beat later', bars0)
    yield from tempo('RESET')
    b4 = song_bpm()
    check('Reset: Mixxer\'s own tempo again (%.1f)' % b4[0], abs(b4[0] - bpm0[0]) < 0.5, b4)
    bpm_check('reset', bars0)
    # ------------------------------------------------------------------ Auto Shots with Machine Shots
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.shots_auto('EXEC_DEFAULT', kind='MACHINE')
    yield 2.0
    t0 = time.time()
    while (sampler.running() or sampler.WAITING) and time.time() - t0 < 900:
        yield 1.0
    yield 2.0
    log('auto Machine', [(round(it.b0, 2), it.shot, it.beat_lock) for it in sorted(st.blocks, key=lambda x: x.b0)][:8])
    machine_check('Machine Shots as analysed')
    shot('t04_machine')
    yield from tempo('DOUBLE')
    machine_check('Machine Shots at x2 (%.0f)' % song_bpm()[0])
    yield from tempo('RESET')
    machine_check('Machine Shots after Reset')
    log('RESULT pass %d fail %d' % (S['pass'], S['fail']))
    json.dump({'pass': S['pass'], 'fail': S['fail']}, open(os.path.join(OUT, 'result.json'), 'w'))
    LOG.close()
    with bpy.context.temp_override(**ctx()):
        bpy.ops.wm.quit_blender()


GEN = steps()


def tick():
    try:
        return next(GEN)
    except StopIteration:
        return None
    except Exception:
        log('ERROR', traceback.format_exc())
        try:
            log('RESULT pass %d fail %d (stopped)' % (S['pass'], S['fail']))
            LOG.close()
            with bpy.context.temp_override(**ctx()):
                bpy.ops.wm.quit_blender()
        except Exception:
            pass
        return None


bpy.app.timers.register(tick, first_interval=1.0)
