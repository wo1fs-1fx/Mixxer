"""Mixxer SFX: one-shot sound effects synthesized with numpy and placed on the song's structure.

    y, hits = fxsynth.render_track(events, ctx)     # y: [n, 2] float32, hits: [(seconds, strength)]

events: [{'id', 'type' (fxdefs.SFX key), 'on', 'params': stored values, 'at': seconds (PLAYHEAD only)}].
Risers, snare rolls and reverse crashes end on their anchor (they lead into the drop); impacts, sub drops,
downlifters, lasers and air horns start on it. Lengths are in beats, so everything sits on the grid.
"""
import math

import numpy as np

from . import fxdefs, fxdsp

TWO_PI = 2.0 * math.pi


def _env_fade(L, sr, a_ms=3.0, r_ms=8.0):
    k = np.arange(L, dtype=np.float32)
    a = max(1, int(sr * a_ms / 1000.0))
    r = max(1, int(sr * r_ms / 1000.0))
    return np.clip(np.minimum((k + 1) / a, (L - k) / r), 0.0, 1.0)


def _sweep_filter(x, sr, f0, f1, q=2.0, curve='exp'):
    """Band-pass whose center glides from f0 to f1 over the sound (STFT domain)."""
    L = len(x)
    dur = max(L / float(sr), 1e-3)
    n_fft, hop = 1024, 256
    fb = np.fft.rfftfreq(n_fft, 1.0 / sr)

    def fn(t, X):
        u = np.clip(t / dur, 0.0, 1.0)
        fc = f0 * (f1 / f0) ** u if curve == 'exp' else f0 + (f1 - f0) * u
        s = 1j * fb[None, :] / fc[:, None]
        H = (s / q) / (s * s + s / q + 1.0)
        return X * H.astype(np.complex64)
    return fxdsp.stft_process(x, sr, fn, n_fft, hop)


def _saws(freq, sr, detune=(0.0, -0.12, 0.12), seed=0):
    """Naive detuned saw stack along a frequency curve (Hz per sample)."""
    rng = np.random.default_rng(seed)
    out = np.zeros(len(freq), np.float32)
    for d in detune:
        f = freq * 2.0 ** (d / 12.0)
        ph = np.cumsum(f / sr) + rng.uniform(0, 1)
        out += (2.0 * (ph - np.floor(ph)) - 1.0).astype(np.float32)
    return out / len(detune)


def _stereo(m, rng, width=0.3):
    """Mono -> stereo with a little decorrelation."""
    d = int(0.0007 * 44100 * width)
    r = np.concatenate([np.zeros(d, np.float32), m[:len(m) - d]]) if d > 0 else m
    return np.stack([m, 0.85 * r + 0.15 * m], 1).astype(np.float32)


def riser(sr, dur, P, rng):
    L = max(16, int(dur * sr))
    u = np.linspace(0.0, 1.0, L, dtype=np.float32)
    noise = rng.standard_normal(L).astype(np.float32)
    nz = _sweep_filter(noise, sr, 250.0, 9500.0, q=1.6) * 2.2
    f = 110.0 * 2.0 ** (P['pitch'] * u / 12.0)
    tone = _saws(f, sr, seed=int(rng.integers(1 << 30)))
    tone = _sweep_filter(tone, sr, 300.0, 12000.0, q=0.9) * 1.6
    m = (1.0 - P['tone']) * nz + P['tone'] * tone
    amp = u ** 2.2
    y = m * amp * _env_fade(L, sr, 2.0, 6.0)
    return _stereo(y, rng, 1.0)


def downlifter(sr, dur, P, rng):
    L = max(16, int(dur * sr))
    u = np.linspace(0.0, 1.0, L, dtype=np.float32)
    noise = rng.standard_normal(L).astype(np.float32)
    nz = _sweep_filter(noise, sr, 9000.0, 200.0, q=1.4) * 2.2
    f = 880.0 * 2.0 ** (-24.0 * u / 12.0)
    tone = _sweep_filter(_saws(f, sr), sr, 9000.0, 300.0, q=0.9) * 1.5
    m = (1.0 - P['tone']) * nz + P['tone'] * tone
    y = m * (1.0 - u) ** 1.8 * _env_fade(L, sr, 2.0, 20.0)
    return _stereo(y, rng, 1.0)


def impact(sr, dur, P, rng):
    tail = max(0.5, dur)
    L = int(tail * sr)
    t = np.arange(L, dtype=np.float32) / sr
    w = P['weight']
    f = 38.0 + 80.0 * np.exp(-t / 0.09)
    boom = np.sin(TWO_PI * np.cumsum(f) / sr) * np.exp(-t / (0.35 + 0.6 * w))
    boom = np.tanh(boom * (1.5 + 2.0 * w)) * 0.9
    noise = rng.standard_normal((L, 2)).astype(np.float32)
    crash = fxdsp.filt(noise, sr, 1800.0, 14000.0) * np.exp(-t / 0.9)[:, None] * 0.55
    click = np.zeros(L, np.float32)
    click[:int(0.004 * sr)] = np.hanning(int(0.008 * sr))[int(0.004 * sr):] * 0.6
    dry = boom[:, None] * (0.6 + 0.6 * w) + crash + click[:, None]
    ir = fxdsp.reverb_ir(sr, 'HALL', 2.6, 0.8, 0.5, 80.0, 9000.0, 1.2, 0.01, seed=int(rng.integers(1 << 30)))
    m = (dry[:, 0] + dry[:, 1]) * 0.5
    wl = fxdsp.convolve(m, ir[:, 0])
    wr = fxdsp.convolve(m, ir[:, 1])
    y = dry + 0.35 * np.stack([wl, wr], 1)
    return (y * _env_fade(L, sr, 0.3, 200.0)[:, None]).astype(np.float32)


def subdrop(sr, dur, P, rng):
    L = max(16, int(dur * sr))
    t = np.arange(L, dtype=np.float32) / sr
    u = t / max(dur, 1e-3)
    f = P['pitch'] * 2.0 ** (-1.2 * u)
    y = np.sin(TWO_PI * np.cumsum(f) / sr) * np.exp(-u * 1.5)
    y = np.tanh(y * 1.8) * 0.9
    return np.stack([y, y], 1).astype(np.float32) * _env_fade(L, sr, 2.0, 60.0)[:, None]


def _crash(sr, L, rng):
    t = np.arange(L, dtype=np.float32) / sr
    noise = fxdsp.filt(rng.standard_normal((L, 2)).astype(np.float32), sr, 3000.0, 15000.0)
    part = np.zeros(L, np.float32)
    for f in rng.uniform(3200.0, 9000.0, 14):
        part += np.sin(TWO_PI * f * t + rng.uniform(0, TWO_PI)).astype(np.float32)
    part *= 0.06
    y = (noise * 0.6 + part[:, None]) * np.exp(-t / 1.1)[:, None]
    return y.astype(np.float32)


def reverse_crash(sr, dur, P, rng):
    L = max(16, int(dur * sr))
    full = _crash(sr, max(L, int(2.5 * sr)), rng)[::-1]
    y = full[-L:].copy()
    return y * _env_fade(L, sr, 4.0, 3.0)[:, None]


def _snare_hit(sr, rng, pitch=1.0):
    L = int(0.18 * sr)
    t = np.arange(L, dtype=np.float32) / sr
    n = fxdsp.filt(rng.standard_normal(L).astype(np.float32), sr, 900.0, 9000.0) * np.exp(-t / 0.06)
    body = np.sin(TWO_PI * 190.0 * pitch * t) * np.exp(-t / 0.035)
    return (0.9 * n + 0.6 * body).astype(np.float32)


def snare_roll(sr, dur, P, rng, ctx=None, start=0.0):
    L = max(16, int(dur * sr))
    y = np.zeros(L, np.float32)
    hits = []
    if ctx is not None:
        b0 = ctx.beat_pos(start)
        b1 = ctx.beat_pos(start + dur)
        span = b1 - b0
        bts = []
        for q, step in enumerate((1.0, 0.5, 0.25, 0.125)):
            a, e = b0 + span * q / 4.0, b0 + span * (q + 1) / 4.0
            k = a
            while k < e - 1e-6:
                bts.append(k)
                k += step
        ts = ctx.time_of_beat(np.array(bts)) - start
    else:
        ts = np.linspace(0, dur, 16, endpoint=False)
    for i, tt in enumerate(ts):
        u = tt / max(dur, 1e-3)
        h = _snare_hit(sr, rng, 2.0 ** (P['pitch'] * u / 12.0))
        a = int(tt * sr)
        if a >= L:
            continue
        v = 0.35 + 0.65 * u
        e = min(L, a + len(h))
        y[a:e] += h[:e - a] * v
        hits.append((float(tt), float(v)))
    return _stereo(y * _env_fade(L, sr, 1.0, 4.0), rng, 0.6), hits


def laser(sr, dur, P, rng):
    L = max(16, int(max(dur, 0.1) * sr))
    t = np.arange(L, dtype=np.float32) / sr
    u = t / max(dur, 1e-3)
    f = P['pitch'] * (60.0 / P['pitch']) ** np.clip(u, 0, 1)
    y = np.sin(TWO_PI * np.cumsum(f) / sr) * np.exp(-u * 2.5)
    y = np.tanh(2.0 * y) * 0.7
    d = int(0.09 * sr)
    y2 = y.copy()
    if d < L:
        y2[d:] += 0.45 * y[:-d]
    return _stereo(y2.astype(np.float32) * _env_fade(L, sr, 1.0, 10.0), rng, 1.0)


def air_horn(sr, dur, P, rng, ctx=None, start=0.0):
    L = max(16, int(dur * sr))
    y = np.zeros(L, np.float32)
    sixteenth = (ctx.T if ctx is not None else 0.5) / 4.0
    blasts = [(0.0, sixteenth * 0.9), (sixteenth * 1.5, sixteenth * 0.9), (sixteenth * 3.0, sixteenth * 0.9),
              (sixteenth * 4.5, max(sixteenth, dur - sixteenth * 4.5))]
    hits = []
    for a_s, d_s in blasts:
        a = int(a_s * sr)
        n = int(d_s * sr)
        if a >= L or n < 8:
            continue
        n = min(n, L - a)
        t = np.arange(n, dtype=np.float32) / sr
        bend = 2.0 ** (-0.6 * np.clip(t / max(d_s, 1e-3) - 0.7, 0, 1) / 12.0)
        f = 415.0 * bend
        s = _saws(f, sr, (0.0, -0.08, 0.1, 12.0 - 0.05)) + 0.6 * _saws(f * 1.5, sr, (0.0, 0.07))
        s = np.tanh(2.5 * s)
        y[a:a + n] += s * _env_fade(n, sr, 6.0, 25.0)
        hits.append((a_s, 1.0))
    y = fxdsp.filt(y, sr, 300.0, 4500.0)
    return _stereo(y.astype(np.float32) * 0.5, rng, 1.0), hits


SYNTH = {'riser': riser, 'downlifter': downlifter, 'impact': impact, 'subdrop': subdrop,
         'reverse_crash': reverse_crash, 'snare_roll': snare_roll, 'laser': laser, 'air_horn': air_horn}
HIT_TYPES = {'impact': 1.0, 'subdrop': 0.8, 'laser': 0.7}


def placements(ev, ctx):
    """[(start_s, end_s, anchor_s)] where this event sounds."""
    d = fxdefs.SFX[ev['type']]
    P = {k: v for k, v in fxdefs.resolve_sfx(ev['type'], ev.get('params', {})).items()}
    where = P['where']
    if where == 'PLAYHEAD':
        anchors = [float(ev.get('at', 0.0))]
    else:
        anchors = ctx.anchors(where)
    out = []
    for a in anchors:
        ba = ctx.beat_pos(a) + P['offset']
        ta = float(ctx.time_of_beat(ba))
        if d['placement'] == 'end':
            s, e = float(ctx.time_of_beat(ba - P['length'])), ta
        else:
            s, e = ta, float(ctx.time_of_beat(ba + P['length']))
        if e <= 0 or s >= ctx.duration:
            continue
        out.append((s, e, ta))
    return out


def render_track(events, ctx):
    """All SFX events summed into one stereo track as long as the song. -> (y, hits)."""
    sr, n = ctx.sr, ctx.n
    y = np.zeros((n, 2), np.float32)
    hits = []
    for i, ev in enumerate(events):
        if not ev.get('on', True) or ev.get('type') not in SYNTH:
            continue
        P = fxdefs.resolve_sfx(ev['type'], ev.get('params', {}))
        g = 10.0 ** (P['gain'] / 20.0)
        for j, (s, e, ta) in enumerate(placements(ev, ctx)):
            rng = np.random.default_rng(1000 + 37 * i + j)
            dur = e - s
            fn = SYNTH[ev['type']]
            hs = []
            if ev['type'] in ('snare_roll', 'air_horn'):
                snd, hs = fn(sr, dur, P, rng, ctx, s)
            else:
                snd = fn(sr, dur, P, rng)
            a = int(round(s * sr))
            k0 = max(0, -a)
            a = max(0, a)
            m = min(n - a, len(snd) - k0)
            if m <= 0:
                continue
            y[a:a + m] += snd[k0:k0 + m] * g
            if ev['type'] in HIT_TYPES:
                hits.append((s, HIT_TYPES[ev['type']]))
            for ht, hv in hs:
                hits.append((s + ht, hv))
            if ev['type'] in ('riser', 'reverse_crash'):
                hits.append((ta, 0.8))
    return y, sorted(hits)
