"""Live mode's data layout outside Blender (engine/live_dsp.py: LiveBuffers, frame_delta, BandWave): what the
visualizers read at the playhead is what was just heard, frame by frame, through dropped frames and the loop point.

    python3 test_live_buffers.py [src_dir]
"""
import math
import os
import sys
import time

import numpy as np

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src')
sys.path.insert(0, SRC)
from mixxer.engine.live_dsp import BandWave, LiveAnalyzer, LiveBuffers, frame_delta  # noqa: E402

RES = {'pass': 0, 'fail': 0}


def check(name, ok, *info):
    RES['pass' if ok else 'fail'] += 1
    print('PASS' if ok else 'FAIL', name, *info, flush=True)


# ------------------------------------------------------------------------------------ the loop point
cases = [((5, None, 1, 1080), 1), ((7, 7, 1, 1080), 0), ((8, 7, 1, 1080), 1), ((9, 7, 1, 1080), 2),
         ((1, 1080, 1, 1080), 1), ((2, 1079, 1, 1080), 3), ((200, 500, 1, 1080), 1), ((400, 100, 1, 1080), 1),
         ((1, 2, 1, 1080), 1)]
bad = [(a, frame_delta(*a), want) for a, want in cases if frame_delta(*a) != want]
check('frame steps: +1, +2 (a dropped frame), through the loop point (1080 -> 1 is one frame), scrubbing = 1',
      not bad, bad)

# ------------------------------------------------------------------------------------ the pipeline
FPS, SR = 24.0, 48000
rng = np.random.default_rng(3)
dur = 30.0
n = int(dur * SR)
x = 0.01 * rng.standard_normal((n, 2)).astype(np.float32)
clicks = np.arange(1.0, dur - 0.5, 0.75) + 0.013          # off the frame grid
tb = np.arange(int(0.002 * SR)) / SR                         # a 2 ms burst at 3 kHz: no energy in the kick band
burst = (0.9 * np.sin(2 * np.pi * 3000 * tb) * np.hanning(len(tb))).astype(np.float32)
for c in clicks:
    i = int(round(c * SR)) - len(tb) // 2
    x[i:i + len(tb)] += burst[:, None]
kicks = np.arange(0.5, dur - 0.5, 60.0 / 128.0)              # a 128 BPM kick
for k in kicks:
    i = int(k * SR)
    L_ = int(0.15 * SR)
    t = np.arange(L_) / SR
    x[i:i + L_, :] += (0.8 * np.exp(-t * 18) * np.sin(2 * np.pi * np.cumsum(55 + 60 * np.exp(-t * 30)) / SR))[:, None]
CH = ['kick', 'level', 'beat']
an = LiveAnalyzer(SR, FPS, wave_hist_s=4.0)
B = LiveBuffers(FPS, len(CH), hist_s=16.0, ahead=6)
check('sizes: %d frames (16 s + now + 6 ahead), %d wave samples with now at %d' % (B.nF, B.nW, B.ns),
      B.nF == 384 + 1 + 6 and B.ns == 128000 and B.nW == B.ns + 1 + B.nA)
frame, pos = 0, 0
cpu = []
history = {}          # frame -> kick value written at that frame
drops = 0
while True:
    d = 2 if rng.random() < 0.07 else 1
    drops += d == 2
    t1 = (frame + d) / FPS
    b = int(round(t1 * SR))
    if b > n:
        break
    c0 = time.perf_counter()
    k = B.wave_samples(d)
    out = an.step(x[pos:b], d, k_wave=k)
    vals = np.array([out['ch'][c] for c in CH], np.float32)
    B.shift_frames(d, vals, out['spec'])
    w = out['wave']
    la = an.lookahead(B.nA)
    B.push_wave('wave_mix', w[:, 2], la[:, 2])
    cpu.append(time.perf_counter() - c0)
    frame += d
    pos = b
    history[frame] = float(vals[0])
now_t = frame / FPS
check('%d frames (%d dropped), %.2f ms a frame for the analysis and the buffers' % (frame, drops,
                                                                                    np.mean(cpu) * 1000),
      np.mean(cpu) < 0.010)
# the waveform: each click sits where the visualizers look for 'that long ago'
W = B.W['wave_mix']
Wh = W - np.convolve(W, np.ones(5) / 5.0, mode='same')        # the bursts, not the kicks
errs = []
for c in clicks:
    age = now_t - c
    if age < 0.2 or age > 15.5:
        continue
    want = B.ns - age * 8000.0
    lo, hi = int(want) - 40, int(want) + 40
    env = np.convolve(np.abs(Wh[lo:hi]), np.ones(9) / 9.0, mode='same')
    errs.append(lo + int(np.argmax(env)) - want)
errs = np.array(errs)
check('the waveform: %d clicks of the last 16 s each at now - its age (error %.1f samples median, %.1f max; '
      '1 sample = 0.125 ms)' % (len(errs), np.median(np.abs(errs)), np.abs(errs).max()),
      len(errs) >= 18 and np.abs(errs).max() <= 8)
# the channels: a frame's kick value sits at M - (frames since)
C = B.C
ok_k = []
for f, v in history.items():
    age = frame - f
    if 0 <= age <= B.M - 2:
        ok_k.append(abs(C[0, B.M - age] - v) < 1e-6 or (f - 1) not in history)
check('the channels: the kick written %d frames ago is at index M - %d (all %d frames of history)' % (B.M, B.M,
                                                                                                   len(ok_k)),
      all(ok_k) and len(ok_k) > 300, sum(ok_k))
hv = np.array([history[f] for f in sorted(history)])
print('kick channel: max %.2f, frames over 0.3: %d, kicks %d' % (hv.max(), int((hv > 0.3).sum()), len(kicks)))
fs_ = sorted(history)
hits = [f for i, f in enumerate(fs_) if i and history[f] > 0.25 and history[f] > history[fs_[i - 1]] + 0.1]
near = [f for f in hits if np.min(np.abs(kicks - f / FPS)) <= 2.2 / FPS]
check('kick hits land on the frame of the kick (or the next): %d of %d' % (len(near), len(hits)),
      len(hits) > 0.9 * len(kicks) and len(near) >= 0.95 * len(hits))
check('after now: the channels hold now, the waveform continues mirrored',
      np.allclose(C[:, B.M:], C[:, B.M][:, None]) and np.allclose(W[B.ns + 1:B.ns + 50], W[B.ns - 48:B.ns + 1][::-1]))
bt = np.array([C[2, B.M - j] for j in range(0, 300)])
check('the beat count runs on frame by frame (never back)', bool(np.all(np.diff(bt[::-1]) >= 0)),
      round(float(bt[0]), 2))
# a dropped frame: the frame in between holds the last values
B2 = LiveBuffers(FPS, 1, hist_s=1.0, ahead=2)
B2.shift_frames(1, np.array([0.5]), np.zeros(64))
B2.shift_frames(3, np.array([1.0]), np.zeros(64))
check('frames skipped in between hold the last values (0.5, 0.5, 0.5, 1.0)',
      list(np.round(B2.C[0, B2.M - 3:B2.M + 1], 3)) == [0.5, 0.5, 0.5, 1.0])

# ------------------------------------------------------------------------------------ stem bands
t = np.arange(8000 * 4) / 8000.0
mono = (0.5 * np.sin(2 * np.pi * 80 * t) + 0.5 * np.sin(2 * np.pi * 1500 * t)).astype(np.float32)


def band_of(lo, hi):
    bw = BandWave(8000, lo, hi)
    out = np.concatenate([bw.step(mono[:i + 333], len(mono[i:i + 333]), 1 / 24.0) for i in range(0, len(mono), 333)])
    y = out[8000:]
    tt = t[8000:len(out)]
    a80 = abs(np.mean(y * np.exp(-2j * np.pi * 80 * tt))) * 2
    a1k = abs(np.mean(y * np.exp(-2j * np.pi * 1500 * tt))) * 2
    return a80, a1k, float(np.abs(np.diff(y)).max())


b80, b1k, _ = band_of(0.0, 220.0)
v80, v1k, _ = band_of(300.0, 3000.0)
check('stem bands: "Bass" keeps the 80 Hz and drops the 1.5 kHz (%.2f vs %.2f), "Vocals" the reverse (%.2f vs %.2f)'
      % (b80, b1k, v1k, v80), b80 > 4 * b1k and v1k > 4 * v80)
_, _, jump = band_of(0.0, 220.0)
check('... and the band is continuous across the blocks (largest step %.3f)' % jump, jump < 0.2)

print('RESULT pass %d fail %d' % (RES['pass'], RES['fail']))
