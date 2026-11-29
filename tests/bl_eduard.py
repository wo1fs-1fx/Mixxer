"""Background test of Auto Shots with Eduard's timing (Use: Eduard; bpmcams/eduard.py, ported from the /eduard skill's
kit): a synthetic 140 BPM song of 48 bars (intro 8, build 8, drop 16, break 8, a fast main 8), analysed here, at
Mixxer's 24 fps.

  his cut plan on the camera lines: a line per section in the Auto Shots group, his shots back to back over the song,
  every cut on a beat, intros and breaks in 8s, the drop 6, 8, 4, 6, 8, 4, the build ending 4, 2, 1, 1 on the drop,
  the drop's first shot the Drop Punch (none on the main), never the same move twice in a row, Mirror the other way
  each shot; keyed: every cut on the frame nearest its beat, plain keys, no drivers, the camera above the floor and
  framing the subject, his shake on the kicks (small, bigger on kicks); his numbers from the keyed camera (push, roll,
  drift, the drop's lunge); Shift-click another of his moves, Energy, the description; x2 on the whole song: the
  same bars, keyed again on the new beats; today's Auto Shots (Machine Shots) unchanged by it.

Blender -b --factory-startup --python bl_eduard.py -- <src> <out_dir> [shot cache to copy]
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
BPM = 140.0
BARS = 48
SECS = [('Intro', 0, 8), ('Build', 8, 16), ('Drop', 16, 32), ('Break', 32, 40), ('Main', 40, 48)]


def log(*a):
    print('MXED', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def truth(t0=0.5):
    spb = 60.0 / BPM
    beats = [t0 + k * spb for k in range(BARS * 4 + 1)]
    return np.array(beats), np.arange(0, BARS * 4 + 1, 4)


def bumps(times, n, peak=6.0, width=1.2, base=-8.0):
    t = np.arange(n) / FPS_N
    x = np.full(n, base)
    for c in times:
        x = np.maximum(x, base + (peak - base) * np.exp(-0.5 * ((t - c) * FPS_N / width) ** 2))
    return x


def render_song(path, bt, dn, seconds, sr=44100):
    """Kicks on every beat in the build, the drop and the main, every second beat elsewhere; a snare on 2 and 4."""
    rng = np.random.default_rng(3)
    n = int(seconds * sr)
    x = np.zeros(n)
    tt = np.arange(int(0.25 * sr)) / sr
    kick = np.sin(2 * np.pi * np.cumsum(45 + 90 * np.exp(-tt * 35)) / sr) * np.exp(-tt * 12)
    snare = np.convolve(rng.standard_normal(len(tt)), np.ones(3) / 3, 'same') * np.exp(-tt * 22) * 0.5
    bass = np.sin(2 * np.pi * 55 * tt) * np.exp(-tt * 3) * 0.6
    for k, t in enumerate(bt[:-1]):
        bar = k // 4
        hot = 8 <= bar < 32 or bar >= 40
        i = int(t * sr)
        s = kick if (k % 2 == 0 or (hot and k % 4 != 1 and k % 4 != 3)) else snare
        if not hot and k % 2 == 1:
            s = snare * 0.6
        e = min(n, i + len(s))
        x[i:e] += s[:e - i]
        if 16 <= bar < 32 or bar >= 40:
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
    from mixxer.bpmcams import eduard as ED
    from mixxer.engine import analyze, tempomap
    from mixxer.viz import groups, layers, scene as stage

    bt, dn = truth()
    dur = float(bt[-1]) + 1.0
    wav = os.path.join(OUT, 'eduard_song.wav')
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
    log('analysed', B['mode'], round(float(B['bpm']), 2), [(e['bar'], e['bpm']) for e in B['tempo_map']])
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
    check('the song at Mixxer\'s 24 fps', abs(fps - 24.0) < 1e-6, fps)
    G = SCM.grid(sc)
    # the arrangement as a producer would mark it (the detector's own sections differ on a synthetic song)
    song = json.loads(sc['mixxer_song'])
    song['sections'] = [dict(label=lab, start=float(G.time_at_bar(a)), end=float(G.time_at_bar(e)), energy=0.5)
                        for lab, a, e in SECS]
    song['sections'][0]['start'] = 0.0
    sc['mixxer_song'] = json.dumps(song)
    st = sc.mixxer_shots
    SCM.sync(sc)
    SCM.fit_subject(sc)
    secs_ed = SCM.ed_sections(sc)
    from mixxer import shots as SH
    main_cls = SH.pace_class('Main', SCM._part_intensity(sc, 40.0, 48.0), 1.0)
    main_kind = ED.kind_of('Main', main_cls)
    check('his section kinds: intro, build, drop (with the punch), break, and the main by its pace (%s: %s, no '
          'punch)' % (('calm', 'medium', 'fast')[main_cls], main_kind),
          [(x[2], x[3]) for x in secs_ed] == [('intro', False), ('build', False), ('drop', True), ('brk', False),
                                              (main_kind, False)], [(x[2], x[3]) for x in secs_ed])
    st.auto_kind = 'EDUARD'
    st.fit_look = False                 # (his moves as built: Fit Shots to the Look bends them as it does any shot)
    t0 = time.time()
    n = SCM.auto_fill(sc, overwrite=True, wait=True)
    log('Auto Shots (Eduard) in %.1f s' % (time.time() - t0), n)
    blocks = sorted(st.blocks, key=lambda x: x.b0)
    grp = [g for g in st.groups if g.kind == 'AUTO']
    lines = [ln for ln in st.lines if grp and ln.group == grp[0].uid]
    check('a line per section in a closed Auto Shots group, every camera an Eduard camera',
          len(grp) == 1 and len(lines) == len(SECS) and all(BC.is_eduard(it.bpmcam) for it in blocks) and blocks,
          len(lines), len(blocks))
    gaps = [round(blocks[j + 1].b0 - blocks[j].b1, 6) for j in range(len(blocks) - 1)]
    song_b0 = float(G.bars(0.0))
    check('his shots back to back from the song\'s start to its end', all(abs(g) < 1e-6 for g in gaps) and
          abs(blocks[0].b0 - song_b0) < 1e-4 and abs(blocks[-1].b1 - BARS) < 1e-4, blocks[0].b0, blocks[-1].b1)

    def beat_of(b):
        return float(G.beats(G.time_at_bar(b)))
    cuts_k = [beat_of(it.b0) for it in blocks[1:]]
    check('every cut on a beat (%d cuts)' % len(cuts_k), all(abs(k - round(k)) < 1e-3 for k in cuts_k),
          [round(k, 3) for k in cuts_k][:10])
    lens = {}
    for it in blocks:
        lab = next(lab_ for lab_, a, e in SECS if a - 1e-4 <= max(it.b0, 0.0) < e)
        lens.setdefault(lab, []).append((round(beat_of(it.b1) - beat_of(max(it.b0, 0.0)), 3), it.bpmcam))
    first_k = beat_of(blocks[0].b0)
    check('the intro and the break in 8-beat shots (the song\'s pickup and a leftover beat join the shots next to '
          'them)', [L for L, _c in lens['Intro']][1:] == [8.0, 8.0, 9.0] and
          abs(beat_of(blocks[0].b1) - first_k - (7.0 - first_k)) < 1e-6 and
          [L for L, _c in lens['Break']] == [8.0] * 4, round(first_k, 3), lens['Intro'], lens['Break'])
    check('the build: 8s, then 4, 2, 1, 1 on the drop', [L for L, _c in lens['Build']] == [8.0, 8.0, 8.0, 4.0, 2.0, 1.0,
                                                                                         1.0], lens['Build'])
    check('the drop: 6, 8, 4, 6, 8, 4, ..., its first shot the Drop Punch', [L for L, _c in lens['Drop']][:6] ==
          [6.0, 8.0, 4.0, 6.0, 8.0, 4.0] and lens['Drop'][0][1] == 'ED2', lens['Drop'])
    want_main = [6.0, 8.0, 4.0, 6.0, 8.0] if main_kind == 'drop' else [8.0, 6.0, 8.0, 6.0, 4.0]
    check('the main: shots of its kind (%s), no punch' % main_kind, 'ED2' not in [c for _L, c in lens['Main']] and
          [L for L, _c in lens['Main']] == want_main, lens['Main'])
    check('never the same move twice in a row', all(blocks[j].bpmcam != blocks[j + 1].bpmcam
                                                    for j in range(len(blocks) - 1)))
    check('Mirror the other way each shot (his direction)', all(blocks[j].mirror != blocks[j + 1].mirror
                                                                for j in range(len(blocks) - 1)))
    rate = (len(blocks) - 1) / (dur - 0.5)
    check('%.2f cuts a second (his 0.28-0.5 in 3D)' % rate, 0.28 <= rate <= 0.55, len(blocks))

    # ---------------------------------------------------------------- keyed
    cam = bpy.data.objects.get(SCM.CAM)
    fcs = {(f.data_path, f.array_index): f for f in bake._fcurves(cam)} if cam and cam.animation_data else {}
    check('keyed on the shot camera: plain keys, no drivers', fcs and not list(cam.animation_data.drivers),
          sorted(set(k[0] for k in fcs)))
    fx = fcs.get(('location', 0))
    co = np.empty(2 * len(fx.keyframe_points), np.float32)
    fx.keyframe_points.foreach_get('co', co)
    ip = np.empty(len(fx.keyframe_points), np.int32)
    fx.keyframe_points.foreach_get('interpolation', ip)
    kt = co[0::2]
    keyed_cuts = sorted(int(round(float(kt[i]) + 0.5)) for i in range(len(kt) - 1) if ip[i] == 0 and
                        abs(float(kt[i + 1]) - float(kt[i]) - 0.25) < 1e-3)
    want = [transport.frame_at(sc, float(G.time_at_bar(it.b0))) for it in blocks[1:]]
    want = [f for f in want if sf < f <= sc.frame_end]
    check('every cut keyed on the frame nearest its beat (%d), clean (a Constant key, the new set-up a quarter frame '
          'on)' % len(want), keyed_cuts == want, keyed_cuts[:8], want[:8])
    runs = [tuple(r) for r in json.loads(sc.get('mx_shot_runs', '[]'))]
    check('each Eduard camera keyed on its own frames', len(runs) == len(blocks) and
          all(r[3] == it.bpmcam for r, it in zip(sorted(runs), blocks)), len(runs))
    base, heading, size = SCM.subject(sc)
    R, H = ED.subject_of(size)

    def ev(path, i, f):
        fc = fcs.get((path, i))
        return float(fc.evaluate(f)) if fc is not None else 0.0
    rot = 'rotation_quaternion' if ('rotation_quaternion', 0) in fcs else None
    fl = SCM._floor()
    lows, outs, bad = [], [], []
    ch, shh = math.cos(-heading), math.sin(-heading)
    samples = []
    lens_fc = None
    if cam.data.animation_data and cam.data.animation_data.action:
        lens_fc = next((f for f in bake._fcurves(cam.data) if f.data_path == 'lens'), None)
    run_of = []
    for r in sorted(runs):
        run_of += [(f, r) for f in range(int(r[0]), int(r[1]) + 1)]
    for f, r in run_of:
        p = [ev('location', i, f) for i in range(3)]
        q = [ev(rot, i, f) for i in range(4)] if rot else [1, 0, 0, 0]
        nq = math.sqrt(sum(v * v for v in q)) or 1.0
        q = tuple(v / nq for v in q)
        if not all(math.isfinite(v) for v in p + list(q)):
            bad.append(f)
            continue
        x0, y0 = p[0] - base[0], p[1] - base[1]
        lx, ly, lz = ch * x0 - shh * y0, shh * x0 + ch * y0, p[2] - base[2]
        rr = math.hypot(lx, ly)
        lows.append(p[2] - (fl if fl is not None else base[2]))
        outs.append(rr / R)
        # the camera in the subject's frame for the telemetry
        qh = (math.cos(-heading / 2), 0.0, 0.0, math.sin(-heading / 2))
        ql = ED.qmul(qh, q)
        lensv = float(lens_fc.evaluate(f)) if lens_fc is not None else cam.data.lens
        vz = ED.qmul(ED.qmul(ql, (0.0, 0.0, 0.0, -1.0)), (ql[0], -ql[1], -ql[2], -ql[3]))[1:]
        L_, W_, H_ = size
        lo_, hi_ = (-L_ / 2, -W_ / 2, 0.0), (L_ / 2, W_ / 2, H_)
        o = (lx, ly, lz)
        ta, tb_ = -1e9, 1e9
        for a in range(3):
            if abs(vz[a]) < 1e-12:
                if o[a] < lo_[a] or o[a] > hi_[a]:
                    ta, tb_ = 1, 0
                continue
            u0, u1 = (lo_[a] - o[a]) / vz[a], (hi_[a] - o[a]) / vz[a]
            ta, tb_ = max(ta, min(u0, u1)), min(tb_, max(u0, u1))
        dist = max(ta, 1e-3) if tb_ >= max(ta, 0) and tb_ > 0 else (-lz / vz[2] if vz[2] < -1e-6 else
                                                                    math.sqrt(lx * lx + ly * ly + (lz - H_ / 2) ** 2))
        samples.append((r[0], o, ql, lensv, dist, (0.0, 0.0, H_ / 2)))
    check('the camera above the floor all the way, never inside the subject\'s reach (%.2f m lowest, %.2f-%.2f R from '
          'its axis)' % (min(lows), min(outs), max(outs)), not bad and min(lows) >= -1e-4 and min(outs) >= 0.95 and
          max(outs) <= 8.0, bad[:3])
    tel = ED.telemetry(samples, fps, aspect=sc.render.resolution_x / float(sc.render.resolution_y))
    log('telemetry', json.dumps(tel))
    check('his numbers from the keyed camera: push median %.2f /s (his 0.09-0.43), p90 %.2f (0.54-1.16), moving '
          '%d %% (59-91), roll median %.0f deg/s (10-20), p90 %.0f (30-50), drift %.2f / %.2f short sides a second '
          '(0.05-0.12 / 0.21-0.52)' % (tel['push_median'], tel['push_p90'], round(100 * tel['moving_frac']),
                                       tel['roll_median'], tel['roll_p90'], tel['drift_median'], tel['drift_p90']),
          0.09 <= tel['push_median'] <= 0.55 and 0.45 <= tel['push_p90'] <= 1.4 and 0.55 <= tel['moving_frac'] <= 0.97
          and 8 <= tel['roll_median'] <= 26 and 22 <= tel['roll_p90'] <= 60 and 0.04 <= tel['drift_median'] <= 0.2
          and 0.12 <= tel['drift_p90'] <= 0.6, tel)
    # the drop lunge, on the distance to the subject's axis, as his 0.5 s bins read it
    punch = next(it for it in blocks if it.bpmcam == 'ED2')
    pr = next(r for r in sorted(runs) if r[3] == 'ED2')
    ax = {}
    for f in range(int(pr[0]), int(pr[1]) + 1):
        x0, y0 = ev('location', 0, f) - base[0], ev('location', 1, f) - base[1]
        ax[f] = math.hypot(x0, y0)
    fpb = int(round(0.5 * fps))
    reads = []
    for ph in range(0, fpb, 2):
        best = None
        for k in range(3):
            a0 = pr[0] - ph + k * fpb
            v = sorted((math.log(ax[f]) - math.log(ax[f + 1])) * fps for f in range(a0, a0 + fpb) if f in ax and
                       f + 1 in ax)
            if len(v) >= fpb // 2:
                best = max(best if best is not None else -9.0, v[len(v) // 2])
        if best is not None:
            reads.append(best)
    lunge = sum(reads) / len(reads) if reads else 0.0
    check('the Drop Punch lunges on the drop\'s downbeat: %.2f /s as his bins read it (his 1.3-2.4), from about 4.7 R '
          'in to 1.15 R (%.1f R -> %.2f R)' % (lunge, ax[pr[0]] / R, ax[pr[1]] / R), 1.3 <= lunge <= 2.5 and
          pr[0] == transport.frame_at(sc, float(G.time_at_bar(16.0))) and 3.8 <= ax[pr[0]] / R <= 5.2,
          punch.b0, pr[:2])
    # his shake: the keyed orientation against the same keys without it (a drop shot past the drop's first bar)
    sh4 = [it_ for it_ in blocks if 18.0 - 1e-4 <= it_.b0 < 32.0][1]
    r4 = next(r for r in sorted(runs) if r[0] == transport.frame_at(sc, float(G.time_at_bar(sh4.b0))))
    p_, F0b, F1b = SCM.bpm_plan(sc, sh4, G)
    plain, _az = SCM._bpm_keys(p_, F0b, int(r4[0]), int(r4[1]), base, heading, size, sh4.mirror, st.distance,
                               SCM._floor(), None)
    devs = []
    for t, row, _c in plain:
        if not float(t).is_integer() or not r4[0] < t < r4[1]:
            continue
        qk = [ev(rot, i, t) for i in range(4)]
        nq = math.sqrt(sum(v * v for v in qk))
        qk = [v / nq for v in qk]
        dot = abs(sum(float(a) * b for a, b in zip(row[3:7], qk)))
        devs.append((math.degrees(2 * math.acos(min(1.0, dot))), float(SCM._channel_raw(sc, 'kick', [int(t)])[0])))
    on_k = [d_ for d_, k in devs if k > 0.5]
    off_k = [d_ for d_, k in devs if k < 0.05]
    check('his shake on the camera: small (%.2f degrees at most), larger around the kicks (%.2f) than between them '
          '(%.2f)' % (max(d_ for d_, _k in devs), np.mean(on_k) if on_k else 0, np.mean(off_k) if off_k else 0),
          max(d_ for d_, _k in devs) < 3.0 and on_k and off_k and np.mean(on_k) > np.mean(off_k), len(on_k),
          len(off_k))

    # ---------------------------------------------------------------- the camera's own controls
    it = blocks[5]
    old_code = it.bpmcam
    new = SCM.swap(sc, it.uid)
    check('Shift-click: another of his moves (%s -> %s)' % (old_code, new), BC.is_eduard(new) and new != old_code)
    d_ = SCM.describe(sc, it.uid)
    check('the Inspector says what it is (%s)' % d_, d_.startswith('Eduard:') and 'bpm' in d_)
    pA = SCM.bpm_plan(sc, it, G)[0]
    it.energy = 0.5
    pB = SCM.bpm_plan(sc, it, G)[0]
    check('Energy 0.5: his section energy halved (%.2f -> %.2f)' % (pA.info['energy'], pB.info['energy']),
          abs(pB.info['energy'] - 0.5 * pA.info['energy']) < 1e-6)
    it.energy = 1.0

    # ---------------------------------------------------------------- x2 on the whole song
    bars_before = [(round(x.b0, 4), round(x.b1, 4), x.bpmcam) for x in sorted(st.blocks, key=lambda x: x.b0)]
    got = {}

    def fake_start(context, files, report=None, grid=None, **k2):
        got['grid'] = grid or {}
        return {'FINISHED'}
    real = ops.start_import
    ops.start_import = fake_start
    try:
        bpy.ops.mixxer.reanalyze('EXEC_DEFAULT', action='DOUBLE')
    finally:
        ops.start_import = real
    gs = ops.grid_state(sc)
    for k, v in (got.get('grid') or {}).items():
        if v is None:
            gs.pop(k, None)
        else:
            gs[k] = v
    sc['mixxer_grid'] = json.dumps(gs)
    analyze.run([{'path': wav, 'role': 'MIX'}], AD, fps=24, neural_fn=neural, grid={k: gs[k] for k in (
        'beats_per_bar', 'map_edits', 'midi') if gs.get(k)})
    ops._after_analysis(sc, {'meta': {'dir': AD}}, {'result': {}})
    song = json.loads(sc['mixxer_song'])
    G = SCM.grid(sc)
    song['sections'] = [dict(label=lab, start=float(G.time_at_bar(a)), end=float(G.time_at_bar(e)), energy=0.5)
                        for lab, a, e in SECS]
    song['sections'][0]['start'] = 0.0
    sc['mixxer_song'] = json.dumps(song)
    SCM.apply(sc, wait=True)
    b2 = (bake.song_cached(sc) or {}).get('beats') or {}
    bars_after = [(round(x.b0, 4), round(x.b1, 4), x.bpmcam) for x in sorted(st.blocks, key=lambda x: x.b0)]
    G = SCM.grid(sc)
    ok_beats = all(abs(float(G.beats(G.time_at_bar(x.b0))) - round(float(G.beats(G.time_at_bar(x.b0))))) < 1e-3
                   for x in st.blocks if x.b0 > 0.01)
    runs2 = [tuple(r) for r in json.loads(sc.get('mx_shot_runs', '[]'))]
    check('x2 on the whole song (%.0f BPM): the Eduard cameras keep their bars, their cuts on the new beats, keyed '
          'again' % float(b2.get('bpm', 0)), bars_after == bars_before and ok_beats and runs2 and
          abs(float(b2.get('bpm', 0)) - 2 * BPM) < 0.5, len(runs2))

    # ---------------------------------------------------------------- today's Auto Shots, unchanged by it
    st.auto_kind = 'MACHINE'
    SCM.auto_fill(sc, overwrite=True, wait=True)
    mach = list(st.blocks)
    check('Auto Shots with Machine Shots as before: music shots on the beat, no Eduard camera, one a stretch',
          mach and all(x.shot and x.beat_lock and not x.bpmcam for x in mach) and len(mach) < 12, len(mach))
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())

n_ok = sum(1 for v in res['checks'].values() if v)
log('RESULT pass %d fail %d errors %d' % (n_ok, len(res['checks']) - n_ok, len(res['errors'])))
with open(os.path.join(OUT, 'results.json'), 'w') as f:
    json.dump(res, f, indent=1)
