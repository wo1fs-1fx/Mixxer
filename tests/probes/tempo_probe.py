"""Tempo diagnostics for a song (its drum and bass stems): ACF candidates, DP beats, steadiness per stretch, steady
fits. Blender -b --factory-startup --python tempo_probe.py -- <src> <drums.wav> [<bass.wav>] <out_dir>"""
import os
import sys
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC = argv[0]
sys.path.insert(0, SRC)
import numpy as np  # noqa: E402

try:
    from mixxer.engine import analyze, beats
    files = argv[1:-1]
    out = argv[-1]
    os.makedirs(out, exist_ok=True)
    items = [{'path': files[0], 'role': 'DRUMS'}] + ([{'path': files[1], 'role': 'BASS'}] if len(files) > 1 else [])
    srcs = analyze.load_sources(items, tmpdir=out)
    d = srcs['DRUMS']
    o = beats.onset_envelope(d.mag, d.sr, d.n_fft)
    if 'BASS' in srcs:
        b = srcs['BASS']
        ob = beats.onset_envelope(b.mag, b.sr, b.n_fft)
        o = o / (o.std() + 1e-9) + 0.35 * ob / (ob.std() + 1e-9)
    rate = d.rate
    od = beats._detrend(o, rate)
    bpm, inf = beats.estimate_tempo(od, rate)
    sc = inf['score']
    top = np.argsort(sc)[::-1][:12]
    print('MXTP acf best', round(bpm, 2), 'top', [(float(inf['cands'][i]), round(float(sc[i]), 3)) for i in top])
    lags, acf = beats.acf_tempogram(od, rate)
    raw = [(b_, round(beats._acf_at(acf, 60 * rate / b_), 3)) for b_ in (64, 96, 110, 120, 125, 126, 127, 128, 129, 130,
                                                                        132, 140, 150, 174)]
    print('MXTP raw acf', raw)
    per = 60.0 * rate / bpm
    bf = beats.dp_beats(od, rate, per)
    bt = bf / rate
    print('MXTP dp beats', len(bt), 'mean bpm', round(beats.mean_bpm(bt) or 0, 2), 'steadiness',
          round(beats.steadiness(bt), 4), 'first', round(float(bt[0]), 2), 'last', round(float(bt[-1]), 2))
    # local period per 16-beat window
    k = np.arange(16) - 7.5
    loc = []
    for s in range(0, len(bt) - 15, 8):
        seg = bt[s:s + 16]
        T = float((k * (seg - seg.mean())).sum() / (k * k).sum())
        env = float(od[int(seg[0] * rate):int(seg[-1] * rate)].mean())
        loc.append((round(float(seg[0]), 1), round(60 / T, 2), round(env, 2)))
    print('MXTP local', loc)
    for b_ in (bpm, beats.mean_bpm(bt), 128.0, 127.0, 126.0, 110.0):
        if not b_:
            continue
        fb, ph = beats.fit_steady(od, rate, b_, bt)
        T = 60.0 / fb
        r = ((bt - ph + T / 2) % T) - T / 2
        frac = float((np.abs(r) < 0.1 * T).mean())
        print('MXTP fit near %.2f -> %.3f phase %.3f on-grid %.2f comb %.1f' % (
            b_, fb, ph, frac, beats.comb_score(od, rate, fb, ph, len(od) / rate)))
    full = beats.track(o, rate)
    print('MXTP track', full['mode'], round(full['bpm'], 2), round(full['bpm_min'], 2), round(full['bpm_max'], 2),
          'steadiness', round(full['steadiness'], 4))
except Exception:
    print('MXTP ERROR', traceback.format_exc())
