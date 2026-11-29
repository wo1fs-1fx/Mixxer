"""Beat This! inside Mixxer's runtime (on the Mac, with Blender's Python): the Apple GPU (MPS) against the CPU, the
time it takes, and its beats and tempo map on real songs and on a synthetic song with tempo changes and 7/8.

    <blender python3.13> -s -E test_beatthis.py <src_dir> <site> <site_beats> <torch_home> <out_dir>
                         [file.wav[:bpm] ...]

Each file: logits on the CPU and on MPS (largest difference), beats and downbeats from both (F-measure between
them), seconds per minute of audio, and the tempo map engine/tempomap.py builds from the beats. ':bpm' adds a
check that the beat is that tempo (or an octave of it). Prints PASS / FAIL lines and a RESULT line.
"""
import json
import math
import os
import sys
import time

import numpy as np

SRC, SITE, BSITE, TH, OUT = sys.argv[1:6]
FILES = sys.argv[6:]
sys.path.insert(0, SRC)
from mixxer.engine import audio_io, tempomap  # noqa: E402
from mixxer.sep import beatthis  # noqa: E402

RES = {'pass': 0, 'fail': 0}
REPORT = {}


def check(name, ok, *info):
    RES['pass' if ok else 'fail'] += 1
    print('PASS' if ok else 'FAIL', name, *info, flush=True)


# ------------------------------------------------------------------------------------ a synthetic song
def synth_song(path, sr=44100, seed=4):
    """Drums + a bass note per bar: 8 bars 4/4 at 120, 8 bars 4/4 at 150, 4 bars 7/8 at 150 (eighths), 8 bars 4/4
    at 150. -> (true beats, true downbeats) in seconds (7/8 beats are eighths)."""
    rng = np.random.default_rng(seed)
    parts = [(8, 120.0, 4, 4), (8, 150.0, 4, 4), (4, 150.0, 7, 8), (8, 150.0, 4, 4)]
    t = 1.0
    beats, downs, events = [], [], []
    for bars, q, num, den in parts:
        pulse = 60.0 / q * 4.0 / den
        for _ in range(bars):
            downs.append(t)
            for k in range(num):
                beats.append(t)
                if den == 4:
                    events.append((t, 'kick' if k in (0, 2) else 'snare'))
                    events.append((t, 'hat'))
                    events.append((t + pulse / 2, 'hat'))
                else:
                    events.append((t, 'kick' if k in (0, 2, 4) else 'snare' if k in (5,) else 'hat'))
                    events.append((t, 'hat'))
                if k == 0:
                    events.append((t, 'bass'))
                t += pulse
    n = int((t + 1.5) * sr)
    x = np.zeros(n)
    tt = np.arange(int(0.3 * sr)) / sr
    kick = np.sin(2 * np.pi * np.cumsum(45 + 90 * np.exp(-tt * 35)) / sr) * np.exp(-tt * 12)
    nz = rng.standard_normal(len(tt))
    snare = (np.convolve(nz, np.ones(3) / 3, 'same') * np.exp(-tt * 22) * 0.6 +
             0.4 * np.sin(2 * np.pi * 190 * tt) * np.exp(-tt * 30))
    hat = np.diff(np.concatenate([[0], rng.standard_normal(len(tt))])) * np.exp(-tt * 90) * 0.15
    bass = np.sin(2 * np.pi * 55 * tt) * np.minimum(1, tt * 50) * np.exp(-tt * 2.5) * 0.5
    snd = {'kick': kick, 'snare': snare, 'hat': hat, 'bass': bass}
    for et, kind in events:
        i = int(et * sr)
        s = snd[kind]
        e = min(n, i + len(s))
        x[i:e] += s[:e - i]
    x = x / np.abs(x).max() * 0.8
    audio_io.write_wav(path, np.stack([x, x], 1).astype(np.float32), sr, 16)
    return np.array(beats), np.array(downs)


def run(path, label, expect_bpm=None, truth=None):
    x, sr = audio_io.load(path, tmpdir=OUT)
    mins = len(x) / float(sr) / 60.0
    r = {'seconds_audio': round(len(x) / float(sr), 1)}
    out = {}
    for dev in ('cpu', 'mps'):
        try:
            b, d, used, secs = beatthis.logits(x, sr, device=dev, site=SITE, beats_site=BSITE, torch_home=TH)
            # a second run: the first one includes loading the model and warming up the device
            t0 = time.time()
            b, d, used, _ = beatthis.logits(x, sr, device=dev, site=SITE, beats_site=BSITE, torch_home=TH)
            secs2 = time.time() - t0
            out[dev] = (b, d, used)
            r[dev] = {'first_s': secs, 'warm_s': round(secs2, 2), 's_per_min': round(secs2 / max(mins, 1e-6), 2),
                      'device': used}
        except Exception as e:
            r[dev] = {'error': repr(e)[:300]}
            print('%s on %s failed: %r' % (label, dev, e), flush=True)
    print(label, json.dumps({k: v for k, v in r.items()}), flush=True)
    if 'cpu' in out and 'mps' in out and out['mps'][2] == 'mps':
        bc, dc, _ = out['cpu']
        bm, dm, _ = out['mps']
        n = min(len(bc), len(bm))
        diff = float(max(np.abs(bc[:n] - bm[:n]).max(), np.abs(dc[:n] - dm[:n]).max()))
        btc, dtc = tempomap.neural_beats(bc, dc)
        btm, dtm = tempomap.neural_beats(bm, dm)
        fb = tempomap.f_measure(btc, btm, tol=0.02)
        fd = tempomap.f_measure(dtc, dtm, tol=0.02) if len(dtc) and len(dtm) else 1.0
        r['mps_vs_cpu'] = {'max_logit_diff': round(diff, 4), 'beats_f': round(fb, 4), 'downbeats_f': round(fd, 4)}
        check('%s: MPS gives the CPU\'s beats (F %.3f) and downbeats (F %.3f), logits within %.3f' % (
            label, fb, fd, diff), fb >= 0.99 and fd >= 0.98)
    use = out.get('mps') or out.get('cpu')
    if use is None:
        check('%s: Beat This! ran' % label, False)
        return r
    bt, dt = tempomap.neural_beats(use[0], use[1])
    r['beats'], r['downbeats'] = len(bt), len(dt)
    if len(bt) > 8:
        ib = 60.0 / np.median(np.diff(bt))
        r['median_bpm'] = round(float(ib), 2)
        if expect_bpm:
            oct_ = min(abs(math.log2(ib / (expect_bpm * f))) for f in (0.5, 1.0, 2.0))
            check('%s: the beat is %.1f BPM (expected %g or an octave of it)' % (label, ib, expect_bpm),
                  oct_ < math.log2(1.03))
        dn = tempomap.clean_downbeats(tempomap.downbeat_indices(bt, dt), len(bt))
        if len(dn) > 2:
            plan = tempomap.build(bt, dn)
            nb, nd, plan = tempomap.apply_plan(bt, dn, plan)
            tab = tempomap.segment_table(nb, nd, plan, int(nd[0]))
            r['tempo_map'] = tab
            print('%s tempo map (%d segments):' % (label, len(tab)), flush=True)
            for e in tab[:40]:
                print('   bar %4d  %7.2fs  %7.2f BPM  %d/%d  beats %d%s%s' % (
                    e['bar'], e['start'], e['bpm'], e['num'], e['den'], e['beats'],
                    '  x%g' % e['factor'] if e['factor'] != 1 else '', '  %s' % e.get('group', '')
                    if e.get('group') else ''), flush=True)
    if truth is not None:
        tb, td = truth
        fb = tempomap.f_measure(tb, bt)
        fd = tempomap.f_measure(td, dt)
        r['truth'] = {'beats_f': round(fb, 3), 'downbeats_f': round(fd, 3)}
        print('%s against the truth: beats F %.3f, downbeats F %.3f' % (label, fb, fd), flush=True)
    return r


os.makedirs(OUT, exist_ok=True)
check('Beat This! is installed (packages + %s)' % os.path.basename(beatthis.checkpoint(TH) or '?'),
      beatthis.available(SITE, BSITE, TH))
syn = os.path.join(OUT, 'synth_tempo_78.wav')
truth = synth_song(syn)
REPORT['synthetic'] = run(syn, 'synthetic 120 > 150 > 7/8 > 150', truth=truth)
for spec in FILES:
    p, _, bpm = spec.partition(':')
    REPORT[os.path.basename(p)] = run(p, os.path.basename(p), float(bpm) if bpm else None)
with open(os.path.join(OUT, 'report.json'), 'w') as f:
    json.dump(REPORT, f, indent=1, default=float)
print('RESULT pass %d fail %d' % (RES['pass'], RES['fail']), flush=True)
