"""Engine tests for the Audio FX (plain Python + numpy): python3 tests/test_fx_engine.py [src_dir] [seconds]"""
import math
import os
import sys
import time

import numpy as np

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src')
DUR = float(sys.argv[2]) if len(sys.argv) > 2 else 8.0
sys.path.insert(0, SRC)
from mixxer.engine import fxdefs, fxdsp  # noqa: E402

SR = 44100
BPM = 120.0
n = int(DUR * SR)
t = np.arange(n) / SR
rng = np.random.default_rng(0)
beat = 60.0 / BPM
# test signal: kick (low thump) on beats, noise hat on offbeats, a bass sine, a mid tone
x = np.zeros(n)
for k in range(int(DUR / beat) + 1):
    a = int(k * beat * SR)
    L = int(0.25 * SR)
    seg = np.sin(2 * np.pi * 55 * np.arange(L) / SR) * np.exp(-np.arange(L) / (0.08 * SR))
    x[a:a + L] += seg[:max(0, min(L, n - a))]
    h = int((k + 0.5) * beat * SR)
    Lh = int(0.04 * SR)
    if h < n:
        x[h:h + Lh] += 0.3 * rng.standard_normal(min(Lh, n - h)) * np.exp(-np.arange(min(Lh, n - h)) / (0.01 * SR))
x += 0.15 * np.sin(2 * np.pi * 110 * t) + 0.08 * np.sin(2 * np.pi * 1000 * t)
X = np.stack([x, 0.9 * x], 1).astype(np.float32) * 0.5
bt = np.arange(0, DUR + 2, beat)
secs = [{'start': 0.0, 'end': DUR / 2, 'label': 'Build'}, {'start': DUR / 2, 'end': DUR, 'label': 'Drop'}]
nfr = int(DUR * 24)
build = np.clip(np.arange(nfr) / (nfr / 2.0), 0, 1) * (np.arange(nfr) < nfr / 2)
kick = np.zeros(nfr)
for k in range(int(DUR / beat) + 1):
    f = int(k * beat * 24)
    if f < nfr:
        kick[f:f + 5] = np.maximum(kick[f:f + 5], np.exp(-np.arange(min(5, nfr - f)) / 1.5))
ctx = fxdsp.Ctx(SR, n, fps=24, beat_times=bt, beat0=0, bpb=4, bpm=BPM, sections=secs,
                chans={'build': build, 'kick': kick}, kick_times=bt[bt < DUR])

fails = []


def check(name, cond, info=''):
    print('%-44s %s %s' % (name, 'ok ' if cond else 'FAIL', info))
    if not cond:
        fails.append(name)


def band_energy(y, lo, hi):
    Y = np.abs(np.fft.rfft(y[:, 0]))
    f = np.fft.rfftfreq(len(y), 1 / SR)
    m = (f >= lo) & (f < hi)
    return float((Y[m] ** 2).sum())


def run(plug, **params):
    st = fxdefs.defaults(plug)
    for k, v in params.items():
        p = fxdefs.param(plug, k)
        if p['kind'] == 'enum' and isinstance(v, str):
            v = [i[0] for i in p['items']].index(v)
        st[k] = v
    t0 = time.time()
    y = fxdsp.process(X, SR, {'type': plug, 'on': True, 'params': st}, ctx)
    dt = time.time() - t0
    return y, dt


times = {}
for plug in fxdefs.ORDER:
    y, dt = run(plug)
    times[plug] = dt
    ok = y.shape == X.shape and np.isfinite(y).all() and float(np.abs(y).max()) < 8.0
    check('default %s' % plug, ok, '%.2fs  rms %.3f -> %.3f' % (dt, float(np.sqrt((X ** 2).mean())),
                                                            float(np.sqrt((y ** 2).mean()))))
    for pname, pv in fxdefs.PLUGINS[plug]['presets'].items():
        st = fxdefs.defaults(plug)
        st.update(pv)
        y2 = fxdsp.process(X, SR, {'type': plug, 'on': True, 'params': st}, ctx)
        if not (np.isfinite(y2).all() and y2.shape == X.shape):
            check('preset %s / %s' % (plug, pname), False)

# specific behaviour
y, _ = run('channel_eq', hs_gain=12.0, hs_freq=4000.0)
check('EQ high shelf +12 boosts highs', band_energy(y, 6000, 16000) > 8 * band_energy(X, 6000, 16000))
y, _ = run('channel_eq', lc_on=1, lc_freq=600.0, lc_slope=3)
check('EQ low cut removes 110 Hz', band_energy(y, 100, 120) < 1e-3 * band_energy(X, 100, 120))
y, _ = run('channel_eq')
check('EQ flat is transparent', float(np.abs(y - X).max()) < 1e-5)
y, _ = run('autofilter', mode='LP24', cutoff=300.0, mod='OFF', reso=0.2)
check('AutoFilter LP300 cuts 1 kHz', band_energy(y, 950, 1050) < 0.01 * band_energy(X, 950, 1050))
check('AutoFilter LP300 keeps 110 Hz', band_energy(y, 100, 120) > 0.5 * band_energy(X, 100, 120))
y, _ = run('autofilter', mode='HP24', cutoff=30.0, mod='BUILD', depth=6.0)
e1 = band_energy(y[:int(0.4 * n)], 100, 120)
e0 = band_energy(X[:int(0.4 * n)], 100, 120)
y_late = band_energy(y[int(0.4 * n):int(0.5 * n)], 100, 120)
x_late = band_energy(X[int(0.4 * n):int(0.5 * n)], 100, 120)
check('AutoFilter build sweep thins the bass late in the build', y_late / x_late < 0.5 * (e1 / e0),
      '%.3f vs %.3f' % (y_late / x_late, e1 / e0))
y, _ = run('stereo_delay', time_mode='MS', left_ms=250.0, right_ms=250.0, feedback=0.0, mix=1.0, lowcut=20.0,
           highcut=20000.0)
imp = np.zeros((n, 2), np.float32)
imp[1000] = 1.0
yi = fxdsp.process(imp, SR, {'type': 'stereo_delay', 'on': True,
                             'params': dict(fxdefs.defaults('stereo_delay'), time_mode=1, left_ms=250.0,
                                            right_ms=250.0, feedback=0.0, mix=1.0, lowcut=20.0, highcut=20000.0)},
                   ctx)
pk = int(np.argmax(np.abs(yi[2000:, 0]))) + 2000
check('Stereo Delay echo lands at 250 ms', abs(pk - (1000 + int(0.25 * SR))) < 30, 'peak at %d' % pk)
yi = fxdsp.process(imp, SR, {'type': 'space', 'on': True, 'params': dict(fxdefs.defaults('space'), mix=1.0)}, ctx)
tail = float(np.sqrt((yi[int(0.5 * SR):int(1.5 * SR)] ** 2).mean()))
check('Reverb has a tail after an impulse', tail > 1e-4, '%.5f' % tail)
y, _ = run('compressor', threshold=-30.0, ratio=8.0, attack=1.0, release=50.0, auto_gain=0, makeup=0.0)
cf_x = float(np.abs(X).max() / np.sqrt((X ** 2).mean()))
cf_y = float(np.abs(y).max() / np.sqrt((y ** 2).mean()))
check('Compressor lowers the crest factor', cf_y < cf_x, '%.2f -> %.2f' % (cf_x, cf_y))
y, _ = run('limiter', gain=12.0, ceiling=-1.0)
check('Limiter keeps peaks under the ceiling', float(np.abs(y).max()) <= 10 ** (-1 / 20) + 1e-4,
      '%.4f' % float(np.abs(y).max()))
y, _ = run('trance_gate', pattern=0x5555, depth=1.0, attack=1.0, release=5.0)   # eighths on, offs between
check('Trance Gate silences the off steps', float(np.abs(y[int(0.15 * SR):int(0.24 * SR)]).max()) < 0.02,
      '%.4f' % float(np.abs(y[int(0.15 * SR):int(0.24 * SR)]).max()))
y, _ = run('sidechain', depth=0.9)
g0 = float(np.abs(y[int(1.0 * SR) + 200:int(1.0 * SR) + 600]).mean() / (np.abs(X[int(1.0 * SR) + 200:int(1.0 * SR) + 600]).mean() + 1e-9))
check('Sidechain ducks right after the beat', g0 < 0.4, '%.3f' % g0)
y, _ = run('tape_stop', where='DROPS', length=1.0)
a = int((DUR / 2 - 0.4) * SR)
check('Tape Stop changes the beat before the drop', float(np.abs(y[a:a + 2000] - X[a:a + 2000]).max()) > 1e-3)
check('Tape Stop leaves the start alone', float(np.abs(y[:SR] - X[:SR]).max()) < 1e-6)
y, _ = run('stutter', where='DROPS', length=1.0)
check('Stutter changes the beat before the drop', float(np.abs(y[a:a + 4000] - X[a:a + 4000]).max()) > 1e-3)
y, _ = run('reverse_fx', where='DROPS', length=1.0)
check('Reverse changes the beat before the drop', float(np.abs(y[a:a + 4000] - X[a:a + 4000]).max()) > 1e-3)
sine = np.stack([np.sin(2 * np.pi * 440 * t)] * 2, 1).astype(np.float32) * 0.3
yp = fxdsp.process(sine, SR, {'type': 'pitch_shifter', 'on': True,
                              'params': dict(fxdefs.defaults('pitch_shifter'), semitones=12.0)}, ctx)
Yf = np.abs(np.fft.rfft(yp[SR:3 * SR, 0]))
fpk = np.fft.rfftfreq(2 * SR, 1 / SR)[int(np.argmax(Yf))]
check('Pitch Shifter +12 st: 440 -> 880 Hz', abs(fpk - 880) < 6, '%.1f Hz' % fpk)
y, _ = run('stereo_imager', width=0.0)
check('Imager width 0 = mono', float(np.abs(y[:, 0] - y[:, 1]).max()) < 1e-5)
y, _ = run('gain', gain=-6.0)
check('Gain -6 dB', abs(float(np.abs(y).max() / np.abs(X).max()) - 10 ** (-6 / 20)) < 1e-3)
y, _ = run('noise_gate', threshold=-12.0, reduction=-60.0)
check('Gate lowers the quiet parts', float(np.sqrt((y ** 2).mean())) < float(np.sqrt((X ** 2).mean())))
# automation: a per-frame list for the gain
st = fxdefs.defaults('gain')
st['gain'] = list(np.linspace(-40, 0, nfr))
y = fxdsp.process(X, SR, {'type': 'gain', 'on': True, 'params': st}, ctx)
check('Automated gain fades in', float(np.abs(y[:SR // 2]).max()) < 0.1 * float(np.abs(y[-SR:]).max()))
# UI helpers
v = fxdefs.resolve('channel_eq', dict(fxdefs.defaults('channel_eq'), p2_gain=6.0))
c = fxdsp.eq_curve_db(v, np.array([100.0, 800.0, 5000.0]))
check('EQ curve shows the +6 dB bell', abs(c[1] - 6.0) < 0.3 and abs(c[0]) < 1.0, str(np.round(c, 2)))
print()
print('slowest:', sorted(times.items(), key=lambda kv: -kv[1])[:8])
print('TOTAL %.1fs for %.0fs of audio' % (sum(times.values()), DUR))
print('RESULT', 'PASS' if not fails else 'FAIL %s' % fails)
