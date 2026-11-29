"""Tests of the live analysis (engine/live_dsp.py) in plain Python: synthetic beats with known timing, then any WAV
excerpts given (real songs) as a report.

    python3 test_live_dsp.py <src_dir> [excerpt.wav:expected_bpm ...]
"""
import math
import os
import sys
import time
import wave

import numpy as np

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src")
sys.path.insert(0, SRC)
from mixxer.engine.live_dsp import LiveAnalyzer  # noqa: E402

FPS = 24.0
RESULTS = {'pass': 0, 'fail': 0}


def check(name, ok, *info):
    RESULTS['pass' if ok else 'fail'] += 1
    print('PASS' if ok else 'FAIL', name, *info, flush=True)


# ------------------------------------------------------------------------------------ synthetic songs
def synth(bpm, seconds, sr=48000, pattern='four', seed=1):
    rng = np.random.default_rng(seed)
    n = int(seconds * sr)
    x = np.zeros(n, np.float64)
    T = 60.0 / bpm
    kicks, snares = [], []
    t = 0.25
    b = 0
    while t < seconds - 0.5:
        i = int(t * sr)
        kick = pattern == 'four' or (pattern == 'dnb' and b % 4 in (0,)) or (pattern == 'dnb' and b % 4 == 2)
        snare = (pattern == 'four' and b % 2 == 1) or (pattern == 'dnb' and b % 2 == 1)
        if kick:
            L = int(0.18 * sr)
            tt = np.arange(L) / sr
            f = 50 + 70 * np.exp(-tt * 30)
            ph = 2 * np.pi * np.cumsum(f) / sr
            amp = (1.0 if b % 4 == 0 else 0.8) * np.exp(-tt * 14)
            x[i:i + L] += 0.9 * amp * np.sin(ph)
            kicks.append(t)
        if pattern == 'dnb' and b % 4 == 2:          # the kick on 3&
            j = int((t + T * 0.5) * sr)
            L = int(0.18 * sr)
            tt = np.arange(L) / sr
            f = 50 + 70 * np.exp(-tt * 30)
            x[j:j + L] += 0.8 * np.exp(-tt * 14) * np.sin(2 * np.pi * np.cumsum(f) / sr)
            kicks.append(t + T * 0.5)
        if snare:
            L = int(0.12 * sr)
            nz = rng.standard_normal(L)
            nz = np.convolve(nz, np.ones(4) / 4, mode='same') - np.convolve(nz, np.ones(40) / 40, mode='same')
            x[i:i + L] += 0.5 * nz * np.exp(-np.arange(L) / sr * 25)
            snares.append(t)
        for h in (0.0, 0.5):                          # hats on the 8ths
            j = int((t + h * T) * sr)
            L = int(0.03 * sr)
            nz = rng.standard_normal(L)
            nz = nz - np.convolve(nz, np.ones(3) / 3, mode='same')
            x[j:j + L] += 0.15 * nz * np.exp(-np.arange(L) / sr * 120)
        t += T
        b += 1
    # a bass note under it all, and a soft pad
    tt = np.arange(n) / sr
    x += 0.2 * np.sin(2 * np.pi * 55 * tt) * (0.6 + 0.4 * np.sin(2 * np.pi * tt / (4 * T)))
    x += 0.05 * np.sin(2 * np.pi * 440 * tt) * np.sin(2 * np.pi * 0.1 * tt)
    st = np.stack([x, x * 0.95 + 0.02 * rng.standard_normal(n)], axis=1).astype(np.float32)
    return st, sr, np.array(kicks), np.array(snares)


def run(x, sr, jitter=True, seed=2):
    """Feed x like the live mode does: a video frame's worth at a time (sometimes 2 frames at once: a dropped
    frame). -> per-frame records."""
    rng = np.random.default_rng(seed)
    an = LiveAnalyzer(sr, FPS)
    pos = 0.0
    recs = []
    t_cpu = []
    frame = 0
    while True:
        dtf = 2 if (jitter and rng.random() < 0.08) else 1
        n = dtf * sr / FPS
        a, b = int(pos), int(pos + n)
        if b > len(x):
            break
        c0 = time.perf_counter()
        out = an.step(x[a:b], dtf)
        t_cpu.append(time.perf_counter() - c0)
        pos += n
        frame += dtf
        recs.append({'t': b / sr, 'frame': frame, **{k: out['ch'][k] for k in out['ch']}, 'bpm': out['bpm'],
                     'wave': out['wave'], 'spec': out['spec'], 'locked': out['locked']})
    return recs, np.array(t_cpu), an


def frac_at(recs, times):
    """Fractional beat (0..1) at the given times, from the per-frame beat values."""
    t = np.array([r['t'] for r in recs])
    b = np.array([r['beat'] for r in recs])
    v = np.interp(times, t, b)
    return v - np.floor(v + 0.5)       # -0.5..0.5 around the nearest whole beat


def hit_times(recs, key, thr=0.95):
    out = []
    prev = 0.0
    for r in recs:
        v = r[key]
        if v >= thr * 0.999 and v > prev + 0.05:
            out.append(r['t'])
        prev = v
    return np.array(out)


def synthetic_tests():
    for bpm, pattern in ((128.0, 'four'), (122.0, 'four'), (140.0, 'four'), (174.0, 'dnb')):
        x, sr, kicks, snares = synth(bpm, 40.0, pattern=pattern)
        recs, cpu, an = run(x, sr)
        late = [r for r in recs if r['t'] > 12.0]
        est = np.median([r['bpm'] for r in late])
        ok_t = abs(est - bpm) / bpm < 0.015
        check('synthetic %s at %.0f BPM: tempo %.2f' % (pattern, bpm, est), ok_t or (pattern == 'dnb' and
                                                                                      abs(est * 2 - bpm) / bpm < 0.015),
              'per frame %.2f ms (max %.1f)' % (cpu.mean() * 1000, cpu.max() * 1000))
        # kick hits: every kick seen within a frame, few extra
        kt = np.array([r['t'] for r in recs])
        hk = []
        prev = 0.0
        for r in recs:
            if r['kick'] > prev + 0.2:
                hk.append(r['t'])
            prev = r['kick']
        hk = np.array(hk)
        real = kicks[(kicks > 2.0) & (kicks < kt[-1] - 0.2)]
        found = sum(1 for k in real if np.any((hk >= k - 0.002) & (hk <= k + 2.2 / FPS)))
        extra = sum(1 for h in hk if h > 2.0 and not np.any(np.abs(kicks - h) < 2.5 / FPS))
        check('... kicks: %d of %d on the frame of the sound (or the next), %d extra' % (found, len(real), extra),
              found >= 0.9 * len(real) and extra <= 0.1 * len(real))
        # the beat locks: whole beats at the kicks on the beat
        on_beat = np.array([k for k in kicks if k > 15.0 and k < kt[-1] - 0.5])
        if pattern == 'dnb':
            T = 60.0 / bpm
            on_beat = np.array([k for k in on_beat if abs(((k - 0.25) / T) - round((k - 0.25) / T)) < 0.05])
        fr = frac_at(recs, on_beat)
        err = float(np.median(np.abs(fr))) if len(fr) else 9.0
        check('... the beat count locks on the beat (median phase error %.3f beat)' % err, err < 0.12)
        b = np.array([r['beat'] for r in recs])
        check('... and never goes back', float(np.diff(b).min()) > 0.0, round(float(np.diff(b).min()), 4))
        sp = np.array([r['spec'] for r in recs])
        w = np.concatenate([r['wave'] for r in recs])
        check('... spectrum 0..1 with the lows up on kicks, waveform near full scale',
              sp.min() >= 0 and sp.max() <= 1 and sp[:, :8].mean() > sp[:, 40:].mean() and
              0.8 < float(np.abs(w[len(w) // 2:, 2]).max()) <= 1.5)


def read_wav(path):
    with wave.open(path) as f:
        n, ch, sr, sw = f.getnframes(), f.getnchannels(), f.getframerate(), f.getsampwidth()
        raw = f.readframes(n)
    x = np.frombuffer(raw, dtype='<i2' if sw == 2 else '<i4').astype(np.float32)
    x /= 32768.0 if sw == 2 else 2147483648.0
    x = x.reshape(-1, ch)
    if ch == 1:
        x = np.repeat(x, 2, axis=1)
    return x[:, :2], sr


def excerpt_report(path, expect):
    x, sr = read_wav(path)
    recs, cpu, an = run(x, sr)
    late = [r for r in recs if r['t'] > 12.0]
    est = float(np.median([r['bpm'] for r in late]))
    hk = hit_times(recs, 'kick', 0.3)
    kps = len([h for h in hk if h > 5]) / max(recs[-1]['t'] - 5, 1)
    kb = np.array(an.kick_beats[len(an.kick_beats) // 3:])      # kicks once the tempo has settled
    fr = kb - np.floor(kb + 0.5)
    near = float(np.mean(np.abs(fr) < 0.15)) if len(fr) else 0.0
    ok = expect <= 0 or min(abs(est - expect), abs(est * 2 - expect), abs(est / 2 - expect)) / expect < 0.02
    if expect > 0:          # and it stays there: no flip to another reading of the groove (116 or 139 for 174)
        held = np.mean([min(abs(r['bpm'] - expect), abs(r['bpm'] * 2 - expect), abs(r['bpm'] / 2 - expect)) / expect
                        < 0.04 for r in late])
        ok = ok and held >= 0.97
        print('   ... tempo within 4 %% of %.1f on %.1f %% of the frames after 12 s' % (expect, held * 100))
    check('%s: tempo %.2f (expected %s), %.1f kicks/s, %.0f%% of kicks within 0.15 beat of the grid, locked %.2f, '
          '%.2f ms a frame' % (os.path.basename(path), est, expect or '?', kps, near * 100, recs[-1]['locked'],
                               cpu.mean() * 1000), ok,
          'tempo over time', [round(r['bpm'], 1) for r in recs[::int(FPS * 4)]])


if __name__ == '__main__':
    synthetic_tests()
    for a in sys.argv[2:]:
        p, _, e = a.partition(':')
        excerpt_report(p, float(e or 0))
    print('RESULT pass %d fail %d' % (RESULTS['pass'], RESULTS['fail']))
