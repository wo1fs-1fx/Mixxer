"""Mixxer Audio FX: the DSP for every plug-in in fxdefs.PLUGINS (numpy only, offline).

    y = fxdsp.process_chain(x, sr, [{'type': 'autofilter', 'on': True, 'params': {...stored values...}}], ctx)

x is float32 [n, 2]. Filters whose settings move over time (AutoFilter, Phaser) work in the STFT domain; static
filters (Channel EQ, cuts, tone controls) are exact IIR responses turned into FIR filters and applied with FFT
convolution; delays and reverbs are linear networks solved in the frequency domain; dynamics run their envelope
followers at a block rate. Tempo-synced things (LFOs, gates, pumps, tape stops, stutters) follow the song's beat
grid from ctx, so they stay locked to the music even when the tempo drifts.
"""
import math

import numpy as np

from . import dsp, fxdefs

TWO_PI = 2.0 * math.pi


# ------------------------------------------------------------------------------------ context: the song's timing
class Ctx:
    """What the plug-ins know about the song: sample rate, beat grid, sections, some channels per video frame."""

    def __init__(self, sr, n, fps=24.0, beat_times=None, beat0=0, bpb=4, bpm=120.0, sections=None, chans=None,
                 kick_times=None, duration=None, seed=1):
        self.sr, self.n, self.fps = int(sr), int(n), float(fps)
        bt = np.asarray(beat_times if beat_times is not None else [], dtype=np.float64)
        if len(bt) < 2:
            T = 60.0 / max(float(bpm), 1.0)
            bt = np.arange(0.0, n / float(sr) + 2 * T, T)
            beat0 = 0
        self.bt = bt
        self.beat0 = int(beat0)
        self.bpb = max(1, int(bpb))
        d = np.diff(bt)
        self.T = float(np.median(d)) if len(d) else 0.5
        self.bpm = 60.0 / self.T
        self.sections = sections or []
        self.chans = chans or {}
        self.kick_times = np.asarray(kick_times if kick_times is not None else [], dtype=np.float64)
        self.duration = float(duration if duration is not None else n / float(sr))
        self.seed = int(seed)
        self._tcache = {}

    # beats ------------------------------------------------------------------------
    def beat_pos(self, t):
        """Continuous beat count since bar 1 (beat0) at times t (seconds); extrapolates past the ends."""
        t = np.asarray(t, dtype=np.float64)
        bt = self.bt
        k = np.interp(t, bt, np.arange(len(bt), dtype=np.float64))
        T0 = bt[1] - bt[0]
        T1 = bt[-1] - bt[-2]
        k = np.where(t < bt[0], (t - bt[0]) / T0, k)
        k = np.where(t > bt[-1], len(bt) - 1 + (t - bt[-1]) / T1, k)
        return k - self.beat0

    def time_of_beat(self, b):
        b = np.asarray(b, dtype=np.float64) + self.beat0
        bt = self.bt
        idx = np.arange(len(bt), dtype=np.float64)
        t = np.interp(b, idx, bt)
        T0 = bt[1] - bt[0]
        T1 = bt[-1] - bt[-2]
        t = np.where(b < 0, bt[0] + b * T0, t)
        t = np.where(b > len(bt) - 1, bt[-1] + (b - (len(bt) - 1)) * T1, t)
        return t

    def sample_times(self):
        if 't' not in self._tcache:
            self._tcache['t'] = np.arange(self.n, dtype=np.float64) / self.sr
        return self._tcache['t']

    def sample_beats(self):
        """beat_pos for every sample (cached: several plug-ins need it)."""
        if 'b' not in self._tcache:
            # beat position is smooth: interpolate it from a 200 Hz grid instead of per sample
            tg = np.arange(0.0, self.n / float(self.sr) + 0.01, 0.005)
            bg = self.beat_pos(tg)
            self._tcache['b'] = np.interp(self.sample_times(), tg, bg)
        return self._tcache['b']

    def chan(self, name, times):
        v = self.chans.get(name)
        if v is None or not len(v):
            return np.zeros(len(np.atleast_1d(times)))
        f = np.arange(len(v), dtype=np.float64) / self.fps
        return np.interp(times, f, np.asarray(v, dtype=np.float64))

    # anchors (where the Multi FX and SFX happen) -------------------------------------
    def bar_times(self):
        nb = int(math.floor(self.beat_pos(self.duration) / self.bpb)) + 1
        return self.time_of_beat(np.arange(0, nb + 1) * self.bpb)

    def anchors(self, where):
        dur = self.duration
        out = []
        if where == 'DROPS':
            out = [s['start'] for s in self.sections if s.get('label') == 'Drop' and s['start'] > 0.5]
        elif where == 'BUILDS':
            out = [s['start'] for s in self.sections if s.get('label') == 'Build' and s['start'] > 0.5]
        elif where == 'SECTIONS':
            out = [s['start'] for s in self.sections if s['start'] > 0.5]
        elif where.startswith('BARS') or where == 'BAR':
            every = 1 if where == 'BAR' else int(where[4:] or 4)
            bars = self.bar_times()
            out = [float(t) for i, t in enumerate(bars) if i > 0 and i % every == 0]
        return [float(a) for a in out if 0.0 < a <= dur + 1e-6]


# ------------------------------------------------------------------------------------ parameters
class Params:
    """Resolved plug-in values; automated ones are per-frame lists (song time 0 = frame 0)."""

    def __init__(self, plug, stored, fps=24.0):
        self.plug = plug
        self.v = fxdefs.resolve(plug, stored or {})
        self.fps = float(fps)

    def __getitem__(self, k):
        v = self.v[k]
        if isinstance(v, list):
            return float(v[0]) if v else fxdefs.param(self.plug, k)['default']
        return v

    def automated(self, k):
        return isinstance(self.v.get(k), list)

    def at(self, k, times):
        """Values at times (seconds): an array for automated parameters, else the scalar."""
        v = self.v[k]
        if not isinstance(v, list):
            return v
        f = np.arange(len(v), dtype=np.float64) / self.fps
        return np.interp(np.asarray(times, dtype=np.float64), f, np.asarray(v, dtype=np.float64))


def _db(v):
    return 10.0 ** (np.asarray(v, dtype=np.float64) / 20.0)


def _mix_law(mix):
    """Dry / wet gains: both full at 50 %, so a wet effect adds to the dry sound like a send would."""
    m = np.clip(np.asarray(mix, dtype=np.float64), 0.0, 1.0)
    return np.minimum(1.0, 2.0 * (1.0 - m)), np.minimum(1.0, 2.0 * m)


def _col(v, n):
    """Scalar or per-sample array -> something that broadcasts with [n, 2]."""
    if np.ndim(v) == 0:
        return float(v)
    return np.asarray(v, dtype=np.float32).reshape(-1, 1)[:n]


def _per_sample(P, k, ctx):
    return P.at(k, ctx.sample_times()) if P.automated(k) else P[k]


# ------------------------------------------------------------------------------------ FFT convolution / FIR
def convolve(x, h, keep_tail=False):
    """Linear convolution (overlap-add, float32 FFTs) of a long signal with a filter of any length."""
    x = np.asarray(x, dtype=np.float32)
    h = np.asarray(h, dtype=np.float32)
    n, m = len(x), len(h)
    if m == 0 or n == 0:
        return np.zeros(n + (max(m - 1, 0) if keep_tail else 0), np.float32)
    if m <= 48:
        y = np.convolve(x, h).astype(np.float32)
        return y if keep_tail else y[:n]
    block = max(1 << 16, 1 << int(math.ceil(math.log2(m))))
    nfft = 1 << int(math.ceil(math.log2(block + m - 1)))
    H = np.fft.rfft(h, nfft)
    y = np.zeros(n + m - 1, np.float32)
    for s in range(0, n, block):
        seg = x[s:s + block]
        Y = np.fft.irfft(np.fft.rfft(seg, nfft) * H, nfft)[:len(seg) + m - 1]
        y[s:s + len(seg) + m - 1] += Y.astype(np.float32)
    return y if keep_tail else y[:n]


def convolve_mimo(xs, H_of, m, n_out):
    """Several inputs through a matrix of filters: xs list of [n] signals, H_of[i][o] filters as spectra at the
    FFT size returned by mimo_size(m). Returns n_out outputs of length n."""
    n = len(xs[0])
    block, nfft = mimo_size(m)
    ys = [np.zeros(n + m - 1, np.float32) for _ in range(n_out)]
    for s in range(0, n, block):
        Xs = [np.fft.rfft(np.asarray(x[s:s + block], np.float32), nfft) for x in xs]
        L = min(block, n - s)
        for o in range(n_out):
            acc = None
            for i, X in enumerate(Xs):
                Hio = H_of[i][o]
                if Hio is None:
                    continue
                acc = X * Hio if acc is None else acc + X * Hio
            if acc is not None:
                ys[o][s:s + L + m - 1] += np.fft.irfft(acc, nfft)[:L + m - 1].astype(np.float32)
    return [y[:n] for y in ys]


def mimo_size(m):
    block = max(1 << 16, 1 << int(math.ceil(math.log2(max(m, 2)))))
    nfft = 1 << int(math.ceil(math.log2(block + m - 1)))
    return block, nfft


def ir_from_response(Hfun, sr, n_fft=1 << 16, tol=1e-9, max_len=None):
    """Impulse response of a (minimum-phase IIR) frequency response sampled on an FFT grid, cut where its
    energy has died away (with a short fade so the cut is silent)."""
    f = np.fft.rfftfreq(n_fft, 1.0 / sr)
    H = Hfun(f)
    h = np.fft.irfft(H, n_fft)
    e = np.cumsum(h.astype(np.float64) ** 2)
    tot = e[-1]
    if tot <= 0:
        return np.zeros(1, np.float32)
    L = int(np.searchsorted(e, tot * (1.0 - tol))) + 64
    L = min(max(L, 64), n_fft if max_len is None else min(n_fft, max_len))
    h = h[:L].copy()
    fade = max(8, L // 16)
    h[-fade:] *= np.cos(np.linspace(0, math.pi / 2, fade)) ** 2
    return h.astype(np.float32)


def apply_response(x, Hfun, sr, n_fft=1 << 16):
    h = ir_from_response(Hfun, sr, n_fft)
    if x.ndim == 1:
        return convolve(x, h)
    return np.stack([convolve(x[:, c], h) for c in range(x.shape[1])], 1)


# biquads (RBJ cookbook) evaluated on the unit circle --------------------------------------------
def biquad(kind, f0, sr, q=0.7071, gain_db=0.0):
    f0 = float(min(max(f0, 1.0), 0.49 * sr))
    A = 10.0 ** (gain_db / 40.0)
    w0 = TWO_PI * f0 / sr
    cs, sn = math.cos(w0), math.sin(w0)
    q = max(float(q), 1e-3)
    al = sn / (2.0 * q)
    if kind == 'lp':
        b = ((1 - cs) / 2, 1 - cs, (1 - cs) / 2)
        a = (1 + al, -2 * cs, 1 - al)
    elif kind == 'hp':
        b = ((1 + cs) / 2, -(1 + cs), (1 + cs) / 2)
        a = (1 + al, -2 * cs, 1 - al)
    elif kind == 'bp':
        b = (al, 0.0, -al)
        a = (1 + al, -2 * cs, 1 - al)
    elif kind == 'notch':
        b = (1.0, -2 * cs, 1.0)
        a = (1 + al, -2 * cs, 1 - al)
    elif kind == 'bell':
        b = (1 + al * A, -2 * cs, 1 - al * A)
        a = (1 + al / A, -2 * cs, 1 - al / A)
    elif kind == 'ls':
        sA = 2 * math.sqrt(A) * al
        b = (A * ((A + 1) - (A - 1) * cs + sA), 2 * A * ((A - 1) - (A + 1) * cs), A * ((A + 1) - (A - 1) * cs - sA))
        a = ((A + 1) + (A - 1) * cs + sA, -2 * ((A - 1) + (A + 1) * cs), (A + 1) + (A - 1) * cs - sA)
    elif kind == 'hs':
        sA = 2 * math.sqrt(A) * al
        b = (A * ((A + 1) + (A - 1) * cs + sA), -2 * A * ((A - 1) + (A + 1) * cs), A * ((A + 1) + (A - 1) * cs - sA))
        a = ((A + 1) - (A - 1) * cs + sA, 2 * ((A - 1) - (A + 1) * cs), (A + 1) - (A - 1) * cs - sA)
    else:
        raise ValueError(kind)
    return b, a


def biquad_resp(ba, f, sr):
    (b0, b1, b2), (a0, a1, a2) = ba
    z1 = np.exp(-1j * TWO_PI * np.asarray(f, dtype=np.float64) / sr)
    z2 = z1 * z1
    return (b0 + b1 * z1 + b2 * z2) / (a0 + a1 * z1 + a2 * z2)


BUTTER_Q = {2: [0.70711], 4: [0.54120, 1.30656], 6: [0.51764, 0.70711, 1.93185], 8: [0.50980, 0.60134, 0.89998,
                                                                                     2.56292]}


def cut_resp(kind, f0, slope_db, f, sr):
    """Butterworth high-pass ('hp') / low-pass ('lp') of 12 / 24 / 36 / 48 dB per octave."""
    order = {12: 2, 24: 4, 36: 6, 48: 8}.get(int(slope_db), 4)
    H = np.ones(len(f), np.complex128)
    for q in BUTTER_Q[order]:
        H = H * biquad_resp(biquad(kind, f0, sr, q), f, sr)
    return H


def tone_resp(f, sr, lo=None, hi=None, order=2):
    """Gentle band-limit (low cut and / or high cut, 12 dB/oct each) as a response."""
    H = np.ones(len(f), np.complex128)
    if lo is not None and lo > 15.0:
        H = H * cut_resp('hp', lo, 6 * order, f, sr)
    if hi is not None and hi < 0.45 * sr:
        H = H * cut_resp('lp', hi, 6 * order, f, sr)
    return H


def filt(x, sr, lo=None, hi=None, order=2):
    """Static band-limit filter of a signal ([n] or [n, c])."""
    if (lo is None or lo <= 15.0) and (hi is None or hi >= 0.45 * sr):
        return np.asarray(x, np.float32)
    return apply_response(x, lambda f: tone_resp(f, sr, lo, hi, order), sr)


def lin_lowpass(x, fc, sr, trans=None):
    """Linear-phase (zero delay) low-pass FIR: the complementary split for crossovers (x - low = high)."""
    trans = trans or max(20.0, 0.35 * fc)
    taps = int(min(32767, max(63, 4.0 * sr / trans))) | 1
    k = np.arange(taps) - taps // 2
    h = 2 * fc / sr * np.sinc(2 * fc / sr * k) * np.blackman(taps)
    h /= h.sum()
    d = taps // 2
    if x.ndim == 1:
        y = convolve(np.concatenate([x, np.zeros(d, np.float32)]), h)[d:]
        return y.astype(np.float32)
    return np.stack([lin_lowpass(x[:, c], fc, sr, trans) for c in range(x.shape[1])], 1)


# ------------------------------------------------------------------------------------ STFT engine
def _win(n_fft):
    return np.sqrt(np.hanning(n_fft + 1)[:-1]).astype(np.float32)


def stft_process(x, sr, fn, n_fft=2048, hop=512, chunk=1024):
    """Process a mono signal frame by frame in the STFT domain: fn(frame_times [k], X [k, bins]) -> Y.
    sqrt-Hann analysis and synthesis windows, normalized overlap-add (exact when fn changes nothing)."""
    x = np.asarray(x, dtype=np.float32)
    n = len(x)
    w = _win(n_fft)
    R = n_fft // hop
    pad = n_fft // 2
    total = n + 2 * pad
    nb = int(math.ceil(total / float(hop))) + R
    xp = np.zeros(nb * hop, np.float32)
    xp[pad:pad + n] = x
    F = nb - R + 1
    frames = np.lib.stride_tricks.sliding_window_view(xp, n_fft)[::hop][:F]
    out = np.zeros((nb, hop), np.float32)
    norm = np.zeros((nb, hop), np.float32)
    w2 = (w * w).reshape(R, hop)
    for s in range(0, F, chunk):
        e = min(F, s + chunk)
        X = np.fft.rfft(frames[s:e] * w, axis=1)
        t = (np.arange(s, e) * hop) / float(sr)
        Y = fn(t, X)
        y = np.fft.irfft(Y, n_fft, axis=1).astype(np.float32) * w
        yb = y.reshape(e - s, R, hop)
        for j in range(R):
            out[s + j:e + j] += yb[:, j]
            norm[s + j:e + j] += w2[j]
    o = out.reshape(-1)[pad:pad + n]
    nm = norm.reshape(-1)[pad:pad + n]
    return o / np.maximum(nm, 1e-6)


# ------------------------------------------------------------------------------------ envelopes
def block_env(x, B, kind='peak'):
    """Envelope of |x| per block of B samples -> (values, rate)."""
    x = np.asarray(x, dtype=np.float32)
    n = len(x) // B * B
    if n == 0:
        return np.zeros(1, np.float32), 1.0
    a = np.abs(x[:n]).reshape(-1, B)
    v = a.max(axis=1) if kind == 'peak' else np.sqrt((a * a).mean(axis=1))
    if len(x) > n:
        tail = np.abs(x[n:])
        v = np.concatenate([v, [tail.max() if kind == 'peak' else np.sqrt((tail * tail).mean())]])
    return v.astype(np.float64), None


def to_samples(v, B, n):
    """Block values (one per B samples, centered) -> per sample (linear)."""
    c = (np.arange(len(v)) + 0.5) * B
    return np.interp(np.arange(n), c, v).astype(np.float32)


def sliding_min_future(x, W):
    """y[i] = min(x[i : i + W]) (van Herk / Gil-Werman, vectorized)."""
    x = np.asarray(x, dtype=np.float64)
    n = len(x)
    W = max(1, int(W))
    if W == 1:
        return x.copy()
    m = int(math.ceil((n + W) / float(W))) * W
    xp = np.full(m, np.inf)
    xp[:n] = x
    blocks = xp.reshape(-1, W)
    pre = np.minimum.accumulate(blocks, axis=1).reshape(-1)
    suf = np.minimum.accumulate(blocks[:, ::-1], axis=1)[:, ::-1].reshape(-1)
    i = np.arange(n)
    j = np.minimum(i + W - 1, m - 1)
    return np.minimum(suf[i], pre[j])


def sliding_max_future(x, W):
    return -sliding_min_future(-np.asarray(x, dtype=np.float64), W)


# ------------------------------------------------------------------------------------ LFOs
def lfo(phase, shape, seed=1):
    """phase: cycles (any real); -> -1..1."""
    ph = np.asarray(phase, dtype=np.float64)
    fr = ph - np.floor(ph)
    if shape == 'SINE':
        return np.sin(TWO_PI * fr)
    if shape == 'TRI':
        return 1.0 - 4.0 * np.abs(fr - 0.5)
    if shape == 'SAWUP':
        return 2.0 * fr - 1.0
    if shape == 'SAWDN':
        return 1.0 - 2.0 * fr
    if shape == 'SQUARE':
        return np.where(fr < 0.5, 1.0, -1.0)
    if shape == 'RANDOM':
        cyc = np.floor(ph).astype(np.int64)
        h = (cyc * 2654435761 + seed * 40503) % 4294967296
        return (h / 4294967295.0) * 2.0 - 1.0
    return np.sin(TWO_PI * fr)


def lfo_phase(P, ctx, times, rate_key='rate', mode_key=None, hz_key=None):
    """Cycles at times: tempo-synced (from the beat grid, so 1/4 lands on every beat from bar 1) or free Hz."""
    if mode_key and P[mode_key] == 'FREE':
        return np.asarray(times, dtype=np.float64) * float(P[hz_key])
    beats = fxdefs.beats_of(P[rate_key], ctx.bpb)
    return ctx.beat_pos(times) / beats


# ====================================================================================== the plug-ins
FX = {}


def fx(key):
    def deco(fn):
        FX[key] = fn
        return fn
    return deco


def _out(y, P, ctx, n):
    g = _per_sample(P, 'out', ctx) if 'out' in P.v else 0.0
    if np.ndim(g) == 0 and abs(g) < 1e-9:
        return y
    return y * _col(_db(g), n)


def _dry_wet(x, wet, P, ctx, law='send'):
    """send: dry and wet both full at 50 % (delays, reverbs); xfade: linear crossfade (a processed copy of the
    same sound: distortion, crushers); power: constant power (modulated copies: chorus, flanger)."""
    n = len(x)
    mix = _per_sample(P, 'mix', ctx)
    if law == 'xfade':
        m = np.clip(np.asarray(mix, dtype=np.float64), 0.0, 1.0)
        d, w = 1.0 - m, m
    elif law == 'power':
        m = np.clip(np.asarray(mix, dtype=np.float64), 0.0, 1.0)
        d, w = np.cos(m * math.pi / 2), np.sin(m * math.pi / 2)
    else:
        d, w = _mix_law(mix)
    return x * _col(d, n) + wet * _col(w, n)


# EQ ---------------------------------------------------------------------------------
def eq_response(v, f, sr):
    """Complex response of the Channel EQ (resolved values v) at frequencies f."""
    f = np.asarray(f, dtype=np.float64)
    H = np.ones(len(f), np.complex128)
    if v.get('lc_on'):
        H = H * cut_resp('hp', v['lc_freq'], int(v['lc_slope']), f, sr)
    if v.get('ls_on') and abs(v['ls_gain']) > 1e-3:
        H = H * biquad_resp(biquad('ls', v['ls_freq'], sr, v['ls_q'], v['ls_gain']), f, sr)
    for i in range(1, 5):
        if v.get('p%d_on' % i) and abs(v['p%d_gain' % i]) > 1e-3:
            H = H * biquad_resp(biquad('bell', v['p%d_freq' % i], sr, v['p%d_q' % i], v['p%d_gain' % i]), f, sr)
    if v.get('hs_on') and abs(v['hs_gain']) > 1e-3:
        H = H * biquad_resp(biquad('hs', v['hs_freq'], sr, v['hs_q'], v['hs_gain']), f, sr)
    if v.get('hc_on'):
        H = H * cut_resp('lp', v['hc_freq'], int(v['hc_slope']), f, sr)
    return H * (10.0 ** (v.get('gain', 0.0) / 20.0))


def eq_curve_db(v, f, sr=48000):
    return 20.0 * np.log10(np.maximum(np.abs(eq_response(v, f, sr)), 1e-9))


@fx('channel_eq')
def _channel_eq(x, sr, P, ctx):
    v = {k: P[k] for k in P.v}
    flat = not v['lc_on'] and not v['hc_on'] and abs(v['gain']) < 1e-3 and \
        all(not v[b + '_on'] or abs(v[b + '_gain']) < 1e-3 for b in ('ls', 'p1', 'p2', 'p3', 'p4', 'hs'))
    if flat:
        return x
    return apply_response(x, lambda f: eq_response(v, f, sr), sr, n_fft=1 << 17)


# AutoFilter ----------------------------------------------------------------------------
def filter_resp(mode, fc, reso, f):
    """Analog-prototype response of the AutoFilter at frequencies f for cutoffs fc ([k] -> [k, bins])."""
    fc = np.atleast_1d(np.asarray(fc, dtype=np.float64))[:, None]
    s = 1j * (np.asarray(f, dtype=np.float64)[None, :] / np.maximum(fc, 1.0))
    r = float(np.clip(reso, 0.0, 1.0))
    if mode in ('LP24', 'HP24'):
        q1, q2 = 0.5412, 1.3066 + 11.0 * r ** 1.5
        d1 = s * s + s / q1 + 1.0
        d2 = s * s + s / q2 + 1.0
        if mode == 'LP24':
            return 1.0 / (d1 * d2)
        return (s * s) * (s * s) / (d1 * d2)
    if mode in ('LP12', 'HP12'):
        q = 0.7071 + 11.0 * r ** 1.5
        d = s * s + s / q + 1.0
        return 1.0 / d if mode == 'LP12' else (s * s) / d
    q = 0.6 + 8.0 * r
    d = s * s + s / q + 1.0
    if mode == 'BP':
        return (s / q) / d
    return (s * s + 1.0) / d


def filter_curve_db(mode, fc, reso, f):
    H = filter_resp(mode, [fc], reso, f)[0]
    return 20.0 * np.log10(np.maximum(np.abs(H), 1e-9))


def _level_env01(x, sr, times):
    """Track level 0..1 at times (for envelope modulation)."""
    m = np.abs(x).max(axis=1) if x.ndim == 2 else np.abs(x)
    B = max(1, int(sr * 0.005))
    v, _ = block_env(m, B, 'rms')
    vd = 20 * np.log10(np.maximum(v, 1e-6))
    ref = np.percentile(vd, 98) if len(vd) else 0.0
    e = np.clip((vd - (ref - 30.0)) / 30.0, 0.0, 1.0)
    e = dsp.one_pole(e, sr / float(B), 0.008, 0.12)
    return np.interp(times, (np.arange(len(e)) + 0.5) * B / float(sr), e)


def autofilter_cutoffs(P, ctx, times, x=None):
    """The modulated cutoff (Hz) at times."""
    base = np.asarray(P.at('cutoff', times), dtype=np.float64) * np.ones(len(times))
    depth = np.asarray(P.at('depth', times), dtype=np.float64)
    mod = P['mod']
    if mod == 'LFO':
        m = lfo(lfo_phase(P, ctx, times), P['shape'], ctx.seed) * 0.5
    elif mod == 'ENV':
        m = _level_env01(x, ctx.sr, times) if x is not None else np.zeros(len(times))
    elif mod == 'BUILD':
        m = np.clip(ctx.chan('build', times), 0.0, 1.0)
    elif mod == 'KICK':
        m = -np.clip(ctx.chan('kick', times), 0.0, 1.0)
    else:
        m = np.zeros(len(times))
    return np.clip(base * 2.0 ** (depth * m), 16.0, 0.48 * ctx.sr)


@fx('autofilter')
def _autofilter(x, sr, P, ctx):
    n = len(x)
    drive = _per_sample(P, 'drive', ctx)
    src = x
    if np.ndim(drive) > 0 or drive > 1e-3:
        g = 1.0 + 7.0 * np.asarray(drive)
        gc = _col(g, n)
        src = np.tanh(x * gc) / np.tanh(gc) * 0.8 + x * 0.2
    reso = P['reso']
    mode = P['mode']
    n_fft, hop = 2048, 256
    if sr > 60000:
        n_fft, hop = 4096, 512
    fbins = np.fft.rfftfreq(n_fft, 1.0 / sr)
    t_all = np.arange(int(math.ceil(n / float(hop))) + 8) * hop / float(sr)
    fc_all = autofilter_cutoffs(P, ctx, t_all, src)

    def fn(t, X):
        fc = fc_all[np.clip(np.round(t * sr / hop).astype(np.int64), 0, len(fc_all) - 1)]
        return X * filter_resp(mode, fc, reso, fbins).astype(np.complex64)
    y = np.stack([stft_process(src[:, c], sr, fn, n_fft, hop) for c in range(src.shape[1])], 1)
    mix = _per_sample(P, 'mix', ctx)
    y = y * _col(mix, n) + x * _col(1.0 - np.asarray(mix), n)
    return _out(y, P, ctx, n)


# Delays ---------------------------------------------------------------------------------
def _delay_seconds(note_or_ms, ctx, is_ms=False):
    if is_ms:
        return max(0.0005, float(note_or_ms) / 1000.0)
    return fxdefs.beats_of(note_or_ms, ctx.bpb) * ctx.T


def delay_network(x, sr, tl, tr, fb, cross, lo, hi, max_s=20.0):
    """Stereo feedback delay (exact, frequency domain): each side's delay feeds back into itself and (crossfeed)
    the other side, through a band-limit on every repeat. -> wet [n, 2]."""
    fb = float(np.clip(fb, 0.0, 0.97))
    tmax = max(tl, tr)
    # the echoes must die away inside the FFT frame (else they wrap around): very long, very high feedback gets
    # a little extra loss so the tail fits in ~40 s
    lim = 40.0
    if fb > 1e-4 and tmax * (math.log(1e-4) / math.log(fb) + 1.5) > lim:
        fb = min(fb, math.exp(math.log(1e-4) / max(lim / tmax - 1.5, 1.0)))
    reps = math.log(1e-4) / math.log(fb) if fb > 1e-4 else 1.0
    L_true = tmax * (reps + 1.5) + 0.05
    L = int(min(max_s, L_true) * sr)
    N = 1 << int(math.ceil(math.log2(int(min(L_true, lim + 2.0) * sr) + 16)))
    f = np.fft.rfftfreq(N, 1.0 / sr)
    w = TWO_PI * f
    F = tone_resp(f, sr, lo, hi)
    DL = np.exp(-1j * w * tl)
    DR = np.exp(-1j * w * tr)
    c = float(np.clip(cross, 0.0, 1.0))
    # Y = (I - fb F D C)^-1 F D X ; D = diag(DL, DR), C = [[1-c, c], [c, 1-c]]
    a = 1.0 - fb * F * DL * (1 - c)
    b = -fb * F * DL * c
    cc = -fb * F * DR * c
    d = 1.0 - fb * F * DR * (1 - c)
    det = a * d - b * cc
    det = np.where(np.abs(det) < 1e-9, 1e-9, det)
    i11, i12, i21, i22 = d / det, -b / det, -cc / det, a / det
    G11, G12 = i11 * F * DL, i12 * F * DR
    G21, G22 = i21 * F * DL, i22 * F * DR
    hs = [np.fft.irfft(G, N)[:L] for G in (G11, G12, G21, G22)]
    fade = max(16, L // 32)
    ramp = np.cos(np.linspace(0, math.pi / 2, fade)) ** 2
    for h in hs:
        h[-fade:] *= ramp
    # outputs: YL = G11 XL + G12 XR ; YR = G21 XL + G22 XR
    block, nfft = mimo_size(L)
    Hs = [np.fft.rfft(h.astype(np.float32), nfft) for h in hs]
    yl, yr = convolve_mimo([x[:, 0], x[:, 1]], [[Hs[0], Hs[2]], [Hs[1], Hs[3]]], L, 2)
    return np.stack([yl, yr], 1)


@fx('stereo_delay')
def _stereo_delay(x, sr, P, ctx):
    ms = P['time_mode'] == 'MS'
    tl = _delay_seconds(P['left_ms'] if ms else P['left'], ctx, ms)
    tr = _delay_seconds(P['right_ms'] if ms else P['right'], ctx, ms)
    wet = delay_network(x, sr, tl, tr, P['feedback'], P['crossfeed'], P['lowcut'], P['highcut'])
    return _out(_dry_wet(x, wet, P, ctx), P, ctx, len(x))


@fx('echo')
def _echo(x, sr, P, ctx):
    t = _delay_seconds(P['time'], ctx)
    wet = delay_network(x, sr, t, t, P['feedback'], 0.0, 80.0, 12000.0)
    return _out(_dry_wet(x, wet, P, ctx), P, ctx, len(x))


def mod_delay(x, sr, d_samples):
    """x[t - d(t)] with linear interpolation (d per sample, may vary)."""
    n = len(x)
    idx = np.arange(n, dtype=np.float64) - np.asarray(d_samples, dtype=np.float64)
    return np.interp(idx, np.arange(n, dtype=np.float64), x, left=0.0, right=0.0).astype(np.float32)


@fx('tape_delay')
def _tape_delay(x, sr, P, ctx):
    n = len(x)
    t = _delay_seconds(P['time'], ctx)
    wet = delay_network(x, sr, t, t * 1.003, P['feedback'], 0.12, 90.0, P['tone'])
    ts = ctx.sample_times()
    rng = np.random.default_rng(ctx.seed + 7)
    flut_noise = np.interp(ts, np.arange(0, ts[-1] + 1.0, 0.05), rng.standard_normal(int((ts[-1] + 1.0) / 0.05) + 1))
    d = (P['wow'] * 0.0025 * np.sin(TWO_PI * 0.55 * ts) + P['flutter'] * 0.00035 * (np.sin(TWO_PI * 6.3 * ts) +
                                                                                       0.5 * flut_noise)) * sr
    d = d - d.min() + 1.0
    wet = np.stack([mod_delay(wet[:, c], sr, d) for c in range(2)], 1)
    sat = P['sat']
    if sat > 1e-3:
        g = 1.0 + 4.0 * sat
        wet = np.tanh(wet * g) / g * (1.0 + 0.5 * sat)
    return _out(_dry_wet(x, wet, P, ctx), P, ctx, n)


# Reverb ---------------------------------------------------------------------------------
ROOM_SHAPE = {  # build-up (s), early reflection span (s at size 1), ER level, damping offset, decay scale, density
    'ROOM': (0.004, 0.035, 0.9, 0.05, 1.0), 'PLATE': (0.001, 0.0, 0.0, -0.25, 1.0),
    'HALL': (0.03, 0.08, 0.6, 0.0, 1.0), 'CHAMBER': (0.012, 0.05, 0.75, 0.05, 1.0),
    'CATHEDRAL': (0.08, 0.14, 0.5, 0.2, 1.0), 'AMBIENCE': (0.002, 0.025, 1.0, 0.1, 0.6)}


def reverb_ir(sr, room='HALL', decay=2.2, size=0.6, damping=0.5, lowcut=120.0, highcut=9000.0, width=1.0,
              predelay=0.02, seed=3):
    """Stereo impulse response: noise with a frequency-dependent exponential decay (highs die faster with
    damping), a build-up and early reflections that depend on the space and its size. -> [L, 2]."""
    build, er_span, er_lvl, dmp_off, dscale = ROOM_SHAPE.get(room, ROOM_SHAPE['HALL'])
    T = max(0.05, float(decay) * dscale)
    if room == 'AMBIENCE':
        T = min(T, 1.5)
    L = int(min(20.0, T * 1.35 + 0.08) * sr)
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal((L, 2)).astype(np.float32)
    damp = float(np.clip(damping + dmp_off, 0.0, 1.0))
    n_fft, hop = 1024, 256
    fb = np.fft.rfftfreq(n_fft, 1.0 / sr)
    T60 = T / (1.0 + 4.0 * damp * (np.maximum(fb, 1.0) / 6000.0) ** 1.3)
    T60 *= np.where(fb < 250.0, 1.0 + 0.15 * (1 - fb / 250.0), 1.0)

    def shape(t, X):
        return X * (10.0 ** (-3.0 * t[:, None] / T60[None, :])).astype(np.float32)
    ir = np.stack([stft_process(noise[:, c], sr, shape, n_fft, hop) for c in range(2)], 1)
    tt = np.arange(L) / float(sr)
    if build > 0:
        ir *= (1.0 - np.exp(-tt / (build * (0.5 + size))))[:, None].astype(np.float32)
    # early reflections
    if er_lvl > 0 and er_span > 0:
        span = er_span * (0.3 + 0.7 * size)
        k = 10 + int(10 * size)
        for c in range(2):
            ts = np.sort(rng.uniform(0.002, span, k))
            ref = float(np.sqrt(np.mean(ir[:int(0.3 * sr), c].astype(np.float64) ** 2)) + 1e-9)
            amps = er_lvl * np.exp(-ts / max(span, 1e-3)) * rng.choice([-1.0, 1.0], k) * ref * 8.0
            idx = (ts * sr).astype(np.int64)
            ok = idx < L
            col = ir[:, c].copy()
            np.add.at(col, idx[ok], amps[ok].astype(np.float32))
            ir[:, c] = col
    ir = filt(ir, sr, lowcut, highcut)
    if abs(width - 1.0) > 1e-3:
        m = 0.5 * (ir[:, 0] + ir[:, 1])
        s = 0.5 * (ir[:, 0] - ir[:, 1]) * width
        ir = np.stack([m + s, m - s], 1)
    e = np.sqrt((ir.astype(np.float64) ** 2).sum(axis=0).mean())
    ir = (ir / max(e, 1e-9) * 0.55).astype(np.float32)
    pd = int(max(0.0, predelay) * sr)
    if pd:
        ir = np.concatenate([np.zeros((pd, 2), np.float32), ir])
    return ir


@fx('space')
def _space(x, sr, P, ctx):
    n = len(x)
    ir = reverb_ir(sr, P['room'], P['decay'], P['size'], P['damping'], P['lowcut'], P['highcut'], P['width'],
                   P['predelay'] / 1000.0, seed=ctx.seed + 11)
    xm = (0.5 * (x[:, 0] + x[:, 1])).astype(np.float32)
    rev = bool(P['reverse'])
    if rev:
        xm = xm[::-1].copy()
    m = len(ir)
    block, nfft = mimo_size(m)
    H = [np.fft.rfft(ir[:, 0], nfft), np.fft.rfft(ir[:, 1], nfft)]
    yl, yr = convolve_mimo([xm], [[H[0], H[1]]], m, 2)
    wet = np.stack([yl, yr], 1)
    if rev:
        wet = wet[::-1].copy()
    return _out(_dry_wet(x, wet, P, ctx), P, ctx, n)


# Distortion -----------------------------------------------------------------------------
_HB = None


def _halfband():
    global _HB
    if _HB is None:
        taps = 47
        k = np.arange(taps) - taps // 2
        h = 0.5 * np.sinc(0.5 * k) * np.blackman(taps)
        _HB = (h / h.sum()).astype(np.float32)
    return _HB


def oversample2(fn, x):
    """Run a waveshaper at twice the sample rate (less aliasing)."""
    h = _halfband()
    d = len(h) // 2
    out = []
    for c in range(x.shape[1]):
        u = np.zeros(2 * len(x), np.float32)
        u[0::2] = x[:, c] * 2.0
        u = np.convolve(u, h)[d:d + len(u)]
        u = fn(u)
        u = np.convolve(u, h)[d:d + len(u)]
        out.append(u[0::2])
    return np.stack(out, 1).astype(np.float32)


def shaper(kind, g, bias=0.0):
    def f(u):
        v = u * g + bias
        if kind == 'TUBE':
            return np.tanh(v) - math.tanh(bias)
        if kind == 'HARD':
            return np.clip(v, -1.0, 1.0) - float(np.clip(bias, -1, 1))
        if kind == 'FUZZ':
            y = np.sign(v) * (1.0 - np.exp(-2.0 * np.abs(v)))
            return y + 0.25 * (np.abs(y) - 0.5)
        if kind == 'FOLD':
            return np.sin(0.5 * math.pi * v)
        if kind == 'RECT':
            return np.abs(np.tanh(v)) * 2.0 - 1.0
        if kind == 'TAPE':
            return (2.0 / math.pi) * np.arctan(v * 1.3) - (2.0 / math.pi) * math.atan(bias * 1.3)
        return np.tanh(v)
    return f


def _dc_block(y, sr):
    return filt(y, sr, lo=18.0, hi=None, order=1)


def _distort(x, sr, kind, drive_db, bias, tone, mix, out_db, ctx, P):
    n = len(x)
    g = float(_db(drive_db))
    y = oversample2(shaper(kind, g, bias), x)
    y = _dc_block(y, sr)
    pk = np.percentile(np.abs(y), 99.9) if n else 1.0
    if pk > 1.0:
        y = y / pk
    if tone < 0.45 * sr:
        y = filt(y, sr, None, tone)
    if np.ndim(mix) or mix < 0.999:
        m = np.clip(np.asarray(mix, dtype=np.float64), 0.0, 1.0)
        y = x * _col(1.0 - m, n) + y * _col(m, n)
    return y * _col(_db(out_db), n)


@fx('overdrive')
def _overdrive(x, sr, P, ctx):
    return _distort(x, sr, 'TUBE', P['drive'], 0.08, P['tone'], _per_sample(P, 'mix', ctx),
                    _per_sample(P, 'out', ctx), ctx, P)


@fx('distortion')
def _distortion(x, sr, P, ctx):
    return _distort(x, sr, P['type'], P['drive'], P['bias'], P['tone'], _per_sample(P, 'mix', ctx),
                    _per_sample(P, 'out', ctx), ctx, P)


@fx('saturation')
def _saturation(x, sr, P, ctx):
    n = len(x)
    g = float(_db(P['drive']))
    y = oversample2(shaper('TAPE', g, 0.25 * P['warmth']), x)
    y = _dc_block(y, sr) / max(1.0, g ** 0.5)
    t = P['tilt']
    if abs(t) > 1e-3:
        y = apply_response(y, lambda f: biquad_resp(biquad('ls', 1000.0, sr, 0.5, -4 * t), f, sr) *
                           biquad_resp(biquad('hs', 1000.0, sr, 0.5, 4 * t), f, sr), sr)
    y = _dry_wet(x, y, P, ctx, 'xfade') if P['mix'] < 0.999 or P.automated('mix') else y
    return _out(y, P, ctx, n)


AMP_MODEL = {'CLEAN': ('TUBE', 6.0, 0.02, 8000.0), 'CRUNCH': ('TUBE', 22.0, 0.10, 6500.0),
             'LEAD': ('TUBE', 34.0, 0.15, 5500.0), 'FUZZ': ('FUZZ', 38.0, 0.2, 4500.0)}


@fx('amp')
def _amp(x, sr, P, ctx):
    n = len(x)
    kind, gmax, bias, top = AMP_MODEL.get(P['model'], AMP_MODEL['CRUNCH'])
    pre = apply_response(x, lambda f: cut_resp('hp', 90.0, 12, f, sr) *
                         biquad_resp(biquad('bell', 800.0, sr, 0.8, 4.0), f, sr), sr)
    y = oversample2(shaper(kind, float(_db(gmax * P['gain'])), bias), pre)
    y = _dc_block(y, sr)
    pk = float(np.percentile(np.abs(y), 99.9)) if n else 1.0
    y = y / max(pk, 1e-6) * 0.8

    def stack(f):
        H = biquad_resp(biquad('ls', 120.0, sr, 0.7, P['bass']), f, sr)
        H = H * biquad_resp(biquad('bell', 700.0, sr, 0.9, P['mid']), f, sr)
        H = H * biquad_resp(biquad('hs', 3000.0, sr, 0.7, P['treble']), f, sr)
        H = H * biquad_resp(biquad('bell', 4000.0, sr, 1.2, 6.0 * P['presence']), f, sr)
        if P['cab']:
            H = H * cut_resp('lp', top, 24, f, sr) * cut_resp('hp', 75.0, 12, f, sr)
            H = H * biquad_resp(biquad('bell', 110.0, sr, 1.4, 3.0), f, sr)
        return H
    y = apply_response(y, stack, sr)
    y = _dry_wet(x, y, P, ctx, 'xfade') if P['mix'] < 0.999 or P.automated('mix') else y
    return _out(y.astype(np.float32), P, ctx, n)


@fx('bitcrusher')
def _bitcrusher(x, sr, P, ctx):
    n = len(x)
    ds = max(1, int(round(P['downsample'])))
    idx = (np.arange(n) // ds) * ds
    y = x[idx] * float(_db(P['drive']))
    q = 2.0 ** (max(1.0, P['bits']) - 1.0)
    y = np.round(y * q) / q
    mode = P['mode']
    if mode == 'CLIP':
        y = np.clip(y, -1.0, 1.0)
    elif mode == 'FOLD':
        y = 1.0 - np.abs(np.mod(y + 1.0, 4.0) - 2.0)
    else:
        y = np.mod(y + 1.0, 2.0) - 1.0
    y = _dry_wet(x, y.astype(np.float32), P, ctx, 'xfade') if P['mix'] < 0.999 or P.automated('mix') else y
    return _out(y.astype(np.float32), P, ctx, n)


# Dynamics ---------------------------------------------------------------------------------
def gain_computer(L, T, R, W):
    over = L - T
    k = 1.0 - 1.0 / max(R, 1.0)
    if W <= 1e-6:
        return np.maximum(0.0, over) * k
    return np.where(over <= -W / 2, 0.0, np.where(over >= W / 2, over * k, k * (over + W / 2) ** 2 / (2 * W)))


def comp_curve(T, R, W, L):
    return L - gain_computer(np.asarray(L, dtype=np.float64), T, R, W)


@fx('compressor')
def _compressor(x, sr, P, ctx):
    n = len(x)
    side = x
    if P['sc_hp'] > 25.0:
        side = filt(x, sr, P['sc_hp'], None)
    det = np.abs(side).max(axis=1)
    B = 32
    env, _ = block_env(det, B, 'peak')
    rate = sr / float(B)
    L = 20.0 * np.log10(np.maximum(env, 1e-9))
    T = P['threshold']
    gr = gain_computer(L, T, P['ratio'], P['knee'])
    gr = dsp.one_pole(gr, rate, P['attack'] / 1000.0, P['release'] / 1000.0)
    mk = P['makeup'] + (-T * (1.0 - 1.0 / P['ratio']) * 0.5 if P['auto_gain'] else 0.0)
    g = to_samples(10.0 ** ((mk - gr) / 20.0), B, n)
    y = x * g[:, None]
    mix = _per_sample(P, 'mix', ctx)
    if np.ndim(mix) or mix < 0.999:
        y = y * _col(mix, n) + x * _col(1.0 - np.asarray(mix), n)
    return _out(y, P, ctx, n)


@fx('limiter')
def _limiter(x, sr, P, ctx):
    n = len(x)
    x = x * float(_db(P['gain']))
    c = float(_db(P['ceiling']))
    pk = np.abs(x).max(axis=1).astype(np.float64)
    need = np.minimum(1.0, c / np.maximum(pk, 1e-9))
    W = max(1, int(P['lookahead'] / 1000.0 * sr))
    g = sliding_min_future(need, W)
    B = 16
    gb = g[:len(g) // B * B].reshape(-1, B).min(axis=1)
    if len(g) % B:
        gb = np.concatenate([gb, [g[len(g) // B * B:].min()]])
    gb = dsp.one_pole(gb, sr / float(B), 0.0, P['release'] / 1000.0)
    gs = np.minimum(to_samples(gb, B, n), g.astype(np.float32))
    y = x * gs[:, None]
    return np.clip(y, -c, c).astype(np.float32)


@fx('noise_gate')
def _noise_gate(x, sr, P, ctx):
    n = len(x)
    B = 32
    env, _ = block_env(np.abs(x).max(axis=1), B, 'peak')
    rate = sr / float(B)
    Ld = 20.0 * np.log10(np.maximum(env, 1e-9))
    op = (Ld > P['threshold']).astype(np.float64)
    hold = int(P['hold'] / 1000.0 * rate)
    if hold > 0:
        op = np.maximum(op, sliding_max_future(op[::-1], hold)[::-1])
    floor = float(_db(P['reduction']))
    tgt = floor + (1.0 - floor) * op
    gs = dsp.one_pole(tgt, rate, P['attack'] / 1000.0, P['release'] / 1000.0)
    return (x * to_samples(gs, B, n)[:, None]).astype(np.float32)


@fx('enveloper')
def _enveloper(x, sr, P, ctx):
    n = len(x)
    B = 16
    env, _ = block_env(np.abs(x).max(axis=1), B, 'peak')
    rate = sr / float(B)
    fast = dsp.one_pole(env, rate, 0.0005, 0.04)
    slow = dsp.one_pole(env, rate, 0.025, 0.04)
    longr = dsp.one_pole(env, rate, 0.001, 0.35)
    short = dsp.one_pole(env, rate, 0.001, 0.035)
    att = np.clip(fast / np.maximum(slow, 1e-7), 1.0, 8.0)
    sus = np.clip(longr / np.maximum(short, 1e-7), 1.0, 8.0)
    gdb = 12.0 * P['attack'] * np.log2(att) + 12.0 * P['sustain'] * np.log2(sus)
    gdb = np.clip(gdb, -30.0, 18.0)
    gdb = dsp.one_pole(gdb, rate, 0.0008, 0.0008)
    y = x * to_samples(10.0 ** (gdb / 20.0), B, n)[:, None]
    return _out(y.astype(np.float32), P, ctx, n)


@fx('multipressor')
def _multipressor(x, sr, P, ctx):
    n = len(x)
    lo = lin_lowpass(x, P['low_x'], sr)
    hi = x - lin_lowpass(x, P['high_x'], sr)
    mid = x - lo - hi
    depth, up, tm = P['depth'], P['upward'], P['time']
    B = 64
    rate = sr / float(B)
    out = np.zeros_like(x)
    for band, gk in ((lo, 'low_gain'), (mid, 'mid_gain'), (hi, 'high_gain')):
        env, _ = block_env(np.abs(band).max(axis=1), B, 'rms')
        Ld = 20.0 * np.log10(np.maximum(env, 1e-7))
        act = Ld[Ld > Ld.max() - 50.0]
        ref = np.percentile(act, 75) if len(act) else -20.0
        dlt = ref - Ld
        g = np.where(dlt < 0, 0.75 * depth * dlt, np.minimum(0.6 * up * depth * dlt, 18.0 * depth))
        g = np.where(Ld < ref - 45.0, 0.0, g)
        g = dsp.one_pole(g, rate, 0.004 * tm, 0.06 * tm)
        out += band * to_samples(10.0 ** ((g + P[gk]) / 20.0), B, n)[:, None]
    y = _dry_wet(x, out, P, ctx, 'xfade') if P['mix'] < 0.999 or P.automated('mix') else out
    return _out(y.astype(np.float32), P, ctx, n)


# Modulation -----------------------------------------------------------------------------
@fx('chorus')
def _chorus(x, sr, P, ctx):
    n = len(x)
    ts = ctx.sample_times()
    V = max(1, int(P['voices']))
    d0 = P['delay'] / 1000.0
    md = P['depth'] * 0.006
    wet = np.zeros_like(x)
    for v in range(V):
        for c in range(2):
            ph = TWO_PI * v / V + (c * 0.5 * math.pi * P['width'])
            d = (d0 + md * (0.5 + 0.5 * np.sin(TWO_PI * P['rate'] * (1 + 0.07 * v) * ts + ph))) * sr
            wet[:, c] += mod_delay(x[:, c], sr, d)
    wet /= V
    return _out(_dry_wet(x, wet, P, ctx, 'power'), P, ctx, n)


@fx('flanger')
def _flanger(x, sr, P, ctx):
    n = len(x)
    ts = ctx.sample_times()
    if P['rate_mode'] == 'FREE':
        ph = ts * P['rate_hz']
    else:
        ph = ctx.sample_beats() / fxdefs.beats_of(P['rate'], ctx.bpb)
    fbk = float(np.clip(P['feedback'], -0.75, 0.75))
    out = np.zeros_like(x)
    for c in range(2):
        m = 0.5 + 0.5 * np.sin(TWO_PI * ph + c * 0.4)
        d = (0.05 + P['delay'] * (1.0 - P['depth'] * 0.9 * m)) / 1000.0 * sr
        y = x[:, c].copy()
        for _ in range(4):
            y = x[:, c] + fbk * mod_delay(y, sr, d)
        out[:, c] = mod_delay(y, sr, d)
    y = _dry_wet(x, out, P, ctx, 'power') * 0.8
    return _out(y.astype(np.float32), P, ctx, n)


@fx('phaser')
def _phaser(x, sr, P, ctx):
    n = len(x)
    stages = int(P['stages'])
    fbk = float(np.clip(P['feedback'], 0.0, 0.9))
    n_fft, hop = 2048, 512
    fbins = np.fft.rfftfreq(n_fft, 1.0 / sr)
    mix = P['mix']
    out = []
    for c in range(2):
        def fn(t, X, c=c):
            if P['rate_mode'] == 'FREE':
                ph = t * P['rate_hz']
            else:
                ph = ctx.beat_pos(t) / fxdefs.beats_of(P['rate'], ctx.bpb)
            fc = P['center'] * 2.0 ** (2.0 * P['depth'] * np.sin(TWO_PI * ph + c * 0.25))
            r = 1j * fbins[None, :] / fc[:, None]
            A = ((1.0 - r) / (1.0 + r)) ** stages
            W = A / (1.0 - fbk * A)
            H = (1.0 - mix) + mix * 0.5 * (1.0 + W)
            return X * H.astype(np.complex64)
        out.append(stft_process(x[:, c], sr, fn, n_fft, hop))
    return _out(np.stack(out, 1), P, ctx, n)


def _lfo01(shape, ph, smooth=0.25):
    fr = ph - np.floor(ph)
    if shape == 'SINE':
        return 0.5 + 0.5 * np.sin(TWO_PI * fr - 0.5 * math.pi)
    if shape == 'TRI':
        return 1.0 - 2.0 * np.abs(fr - 0.5)
    if shape == 'SQUARE':
        k = 1.0 + 40.0 * (1.0 - smooth) ** 2
        return 0.5 + 0.5 * np.tanh(k * np.sin(TWO_PI * fr)) / math.tanh(k)
    if shape == 'SAWDN':
        return 1.0 - fr
    return 0.5 + 0.5 * np.sin(TWO_PI * fr)


@fx('tremolo')
def _tremolo(x, sr, P, ctx):
    n = len(x)
    if P['rate_mode'] == 'FREE':
        ph = ctx.sample_times() * P['rate_hz']
    else:
        ph = ctx.sample_beats() / fxdefs.beats_of(P['rate'], ctx.bpb)
    depth = _per_sample(P, 'depth', ctx)
    y = np.empty_like(x)
    for c in range(2):
        l01 = _lfo01(P['shape'], ph + c * P['stereo'] / 360.0, P['smooth'])
        g = 1.0 - np.asarray(depth) * (1.0 - l01)
        y[:, c] = x[:, c] * g.astype(np.float32)
    return y


@fx('ringmod')
def _ringmod(x, sr, P, ctx):
    n = len(x)
    car = np.sin(TWO_PI * P['freq'] * ctx.sample_times()).astype(np.float32)
    wet = x * car[:, None]
    m = _per_sample(P, 'mix', ctx)
    y = x * _col(1.0 - np.asarray(m), n) + wet * _col(m, n)
    return _out(y, P, ctx, n)


# Pitch ------------------------------------------------------------------------------------
def phase_vocoder(x, alpha, n_fft=2048, hop=512):
    """Time-stretch a mono signal by alpha (>1 = longer), keeping the pitch."""
    x = np.asarray(x, dtype=np.float32)
    w = np.hanning(n_fft + 1)[:-1].astype(np.float32)
    pad = n_fft // 2
    xp = np.pad(x, (pad, pad + n_fft))
    frames = np.lib.stride_tricks.sliding_window_view(xp, n_fft)[::hop]
    S = np.fft.rfft(frames * w, axis=1)
    F = S.shape[0]
    steps = np.arange(0.0, F - 1, 1.0 / alpha)
    omega = TWO_PI * hop * np.arange(n_fft // 2 + 1) / n_fft
    mag = np.abs(S)
    ang = np.angle(S)
    k = steps.astype(np.int64)
    fr = (steps - k)[:, None]
    m = (1.0 - fr) * mag[k] + fr * mag[np.minimum(k + 1, F - 1)]
    dphi = ang[np.minimum(k + 1, F - 1)] - ang[k] - omega
    dphi = dphi - TWO_PI * np.round(dphi / TWO_PI)
    phase = np.cumsum(omega + dphi, axis=0)
    phase = np.vstack([ang[:1], phase[:-1] + ang[:1]])
    Y = m * np.exp(1j * phase)
    yf = np.fft.irfft(Y, n_fft, axis=1).astype(np.float32) * w
    n_out = (len(steps) - 1) * hop + n_fft
    y = np.zeros(n_out + n_fft, np.float32)
    norm = np.zeros(n_out + n_fft, np.float32)
    w2 = w * w
    R = n_fft // hop
    yb = yf.reshape(len(steps), R, hop)
    nb = len(steps) + R
    ob = np.zeros((nb, hop), np.float32)
    nbm = np.zeros((nb, hop), np.float32)
    w2b = w2.reshape(R, hop)
    for j in range(R):
        ob[j:j + len(steps)] += yb[:, j]
        nbm[j:j + len(steps)] += w2b[j]
    y = ob.reshape(-1)
    norm = nbm.reshape(-1)
    y = y / np.maximum(norm, 1e-3)
    return y[pad:pad + int(round(len(x) * alpha))]


@fx('pitch_shifter')
def _pitch_shifter(x, sr, P, ctx):
    n = len(x)
    st = P['semitones'] + P['cents'] / 100.0
    if abs(st) < 1e-3:
        return _out(x, P, ctx, n)
    r = 2.0 ** (st / 12.0)
    out = []
    for c in range(2):
        s = phase_vocoder(x[:, c], r)
        if r > 1.0:
            s = lin_lowpass(s, 0.45 * sr / r, sr)
        t = np.arange(n, dtype=np.float64) * r
        out.append(np.interp(t, np.arange(len(s), dtype=np.float64), s, right=0.0).astype(np.float32))
    wet = np.stack(out, 1)
    m = _per_sample(P, 'mix', ctx)
    y = x * _col(1.0 - np.asarray(m), n) + wet * _col(m, n)
    return _out(y, P, ctx, n)


# Imaging / specialized / utility ---------------------------------------------------------------
@fx('stereo_imager')
def _stereo_imager(x, sr, P, ctx):
    n = len(x)
    y = x.copy()
    mb = P['mono_bass']
    if mb > 10.0:
        low = lin_lowpass(y, mb, sr)
        lm = 0.5 * (low[:, 0] + low[:, 1])
        y = y - low + lm[:, None]
    width = _per_sample(P, 'width', ctx)
    m = 0.5 * (y[:, 0] + y[:, 1])
    s = 0.5 * (y[:, 0] - y[:, 1])
    if np.ndim(width) or abs(width - 1.0) > 1e-3:
        s = s * (np.asarray(width, dtype=np.float32) if np.ndim(width) else float(width))
    sp = P['spread']
    if sp > 1e-3:
        n_fft, hop = 2048, 512
        fb = np.fft.rfftfreq(n_fft, 1.0 / sr)
        band = np.floor(np.log2(np.maximum(fb, 40.0) / 40.0) * 3.0)
        pan = np.where(band % 2 == 0, 1.0, -1.0) * sp * np.clip((fb - 150.0) / 300.0, 0.0, 1.0)

        def fn(t, X):
            return X * pan[None, :].astype(np.float32)
        s = s + stft_process(m, sr, fn, n_fft, hop)
    y = np.stack([m + s, m - s], 1)
    pan = P['pan']
    if abs(pan) > 1e-3:
        y[:, 0] *= min(1.0, 1.0 - pan)
        y[:, 1] *= min(1.0, 1.0 + pan)
    return y.astype(np.float32)


@fx('exciter')
def _exciter(x, sr, P, ctx):
    n = len(x)
    f0 = P['freq']
    hp = x - lin_lowpass(x, f0, sr)
    h = np.tanh(hp * (1.0 + 12.0 * P['harmonics'])) / (1.0 + 2.0 * P['harmonics'])
    h = h - lin_lowpass(h, f0, sr)
    return (x + h * _col(_per_sample(P, 'mix', ctx), n)).astype(np.float32)


@fx('subbass')
def _subbass(x, sr, P, ctx):
    n = len(x)
    f0 = P['freq']
    m = 0.5 * (x[:, 0] + x[:, 1])
    low = lin_lowpass(m, f0 * 2.0, sr, trans=f0 * 0.8)
    sgn = low > 0
    rise = np.flatnonzero(sgn[1:] & ~sgn[:-1]) + 1
    flip = np.zeros(n, np.int64)
    if len(rise):
        flip[rise] = 1
    sq = np.where(np.cumsum(flip) % 2 == 0, 1.0, -1.0).astype(np.float32)
    B = max(1, int(sr * 0.01))
    env, _ = block_env(low, B, 'rms')
    env = dsp.one_pole(env, sr / float(B), 0.01, 0.08)
    sub = sq * to_samples(env * 1.6, B, n)
    sub = lin_lowpass(sub, f0, sr, trans=f0 * 0.6)
    y = x + (P['amount'] * sub)[:, None]
    return _out(y.astype(np.float32), P, ctx, n)


@fx('lofi')
def _lofi(x, sr, P, ctx):
    n = len(x)
    y = filt(x, sr, 60.0, P['bandwidth'])
    ds = max(1, int(round(P['downsample'])))
    y = y[(np.arange(n) // ds) * ds]
    q = 2.0 ** (P['bits'] - 1.0)
    y = np.round(y * q) / q
    ts = ctx.sample_times()
    if P['wow'] > 1e-3:
        d = (P['wow'] * 0.003 * (1.0 + np.sin(TWO_PI * 0.45 * ts))) * sr + 1.0
        y = np.stack([mod_delay(y[:, c], sr, d) for c in range(2)], 1)
    rng = np.random.default_rng(ctx.seed + 23)
    if P['noise'] > 1e-3:
        hiss = filt(rng.standard_normal((n, 2)).astype(np.float32), sr, 500.0, 7000.0)
        y = y + hiss * (0.012 * P['noise'])
    if P['crackle'] > 1e-3:
        rate = 3.0 + 40.0 * P['crackle']
        k = rng.poisson(rate * n / float(sr))
        pos = rng.integers(0, max(1, n - 64), k)
        amp = rng.uniform(0.05, 0.4, k) * P['crackle']
        imp = np.zeros(n, np.float32)
        np.add.at(imp, pos, amp.astype(np.float32))
        imp = filt(imp, sr, 1500.0, 9000.0)
        y = y + imp[:, None]
    y = _dry_wet(x, y.astype(np.float32), P, ctx, 'xfade') if P['mix'] < 0.999 or P.automated('mix') else y
    return _out(y.astype(np.float32), P, ctx, n)


@fx('gain')
def _gain(x, sr, P, ctx):
    n = len(x)
    y = x.copy()
    if P['invert_l']:
        y[:, 0] = -y[:, 0]
    if P['invert_r']:
        y[:, 1] = -y[:, 1]
    if P['swap']:
        y = y[:, ::-1].copy()
    if P['mono']:
        m = 0.5 * (y[:, 0] + y[:, 1])
        y = np.stack([m, m], 1)
    g = _per_sample(P, 'gain', ctx)
    return (y * _col(_db(g), n)).astype(np.float32)


# Multi FX (tempo-locked) -----------------------------------------------------------------------
def _smooth_steps(edges, target, att, rel, n, sr):
    """Gain over samples for a piecewise-constant on / off target that changes at sample `edges`, eased with
    attack / release times (seconds)."""
    g = np.empty(n, np.float32)
    v = float(target[0]) if len(target) else 1.0
    for i in range(len(edges) - 1):
        a, b = int(edges[i]), int(edges[i + 1])
        if b <= a:
            continue
        tg = float(target[i])
        T = att if tg > v else rel
        k = np.arange(b - a, dtype=np.float64) / sr
        seg = tg + (v - tg) * np.exp(-k / max(T, 1e-5))
        g[a:b] = seg
        v = float(seg[-1])
    return g


@fx('trance_gate')
def _trance_gate(x, sr, P, ctx):
    n = len(x)
    spb = 1.0 / fxdefs.beats_of(P['rate'], ctx.bpb)
    steps_total = ctx.beat_pos(ctx.duration + 1.0) * spb
    k0 = int(math.floor(ctx.beat_pos(0.0) * spb)) - 1
    ks = np.arange(k0, int(math.ceil(steps_total)) + 2)
    t_edges = ctx.time_of_beat(ks / spb)
    e = np.clip(np.round(t_edges * sr).astype(np.int64), 0, n)
    pat = int(P['pattern']) & 0xFFFF
    on = np.array([(pat >> (int(k) % 16)) & 1 for k in ks], dtype=np.float64)
    edges = np.concatenate([[0], e[1:], [n]])
    edges = np.maximum.accumulate(edges)
    tgt = np.concatenate([on[:len(edges) - 1]])
    g = _smooth_steps(edges, tgt, P['attack'] / 1000.0 + 1e-4, P['release'] / 1000.0, n, sr)
    depth = _per_sample(P, 'depth', ctx)
    gain = 1.0 - np.asarray(depth) * (1.0 - g)
    return (x * np.asarray(gain, dtype=np.float32).reshape(-1, 1)).astype(np.float32)


def trigger_times(P, ctx):
    tr = P['trigger']
    if tr == 'KICK' and len(ctx.kick_times):
        return np.asarray(ctx.kick_times, dtype=np.float64)
    step = {'BEAT': 1.0, '8TH': 0.5, 'HALF': 2.0, 'BAR': float(ctx.bpb)}.get(tr, 1.0)
    b_end = ctx.beat_pos(ctx.duration) + 1
    b_start = ctx.beat_pos(0.0)
    bs = np.arange(math.floor(b_start / step) * step, b_end + step, step)
    return ctx.time_of_beat(bs)


@fx('sidechain')
def _sidechain(x, sr, P, ctx):
    n = len(x)
    trig = np.unique(trigger_times(P, ctx))
    if not len(trig):
        return x
    t = ctx.sample_times()
    i = np.searchsorted(trig, t, side='right') - 1
    valid = i >= 0
    ic = np.clip(i, 0, len(trig) - 1)
    tau = t - trig[ic]
    nxt = np.where(ic + 1 < len(trig), trig[np.minimum(ic + 1, len(trig) - 1)], trig[ic] + ctx.T)
    span = np.maximum(nxt - trig[ic], 1e-3)
    u = np.clip(tau / (np.maximum(P['release'], 0.05) * span), 0.0, 1.0)
    depth = np.asarray(_per_sample(P, 'depth', ctx))
    duck = (1.0 - u) ** max(P['curve'], 0.05)
    att = P['attack'] / 1000.0
    if att > 1e-4:
        duck = duck * np.clip(tau / att, 0.0, 1.0)
    g = np.where(valid, 1.0 - depth * duck, 1.0)
    return (x * g.astype(np.float32)[:, None]).astype(np.float32)


def _windows(ctx, where, length_beats, after=False):
    """[(start_s, end_s)] effect windows ending (or with after=True starting) at each anchor, non-overlapping."""
    out = []
    last = -1e9
    for a in sorted(ctx.anchors(where)):
        ba = ctx.beat_pos(a)
        if after:
            s, e = a, float(ctx.time_of_beat(ba + length_beats))
        else:
            s, e = float(ctx.time_of_beat(ba - length_beats)), a
        s = max(0.0, s)
        e = min(ctx.duration, e)
        if e - s < 0.01 or s < last:
            continue
        out.append((s, e))
        last = e
    return out


def _fade(L, sr, ms=3.0):
    f = max(2, int(sr * ms / 1000.0))
    k = np.arange(L, dtype=np.float32)
    return np.minimum(1.0, np.minimum((k + 1) / f, (L - k) / f)).astype(np.float32)


def _remap(x, sr, s, e, src_times, env=None):
    """Replace x between s and e (seconds) with x read at src_times (seconds), crossfaded at the edges."""
    a, b = int(round(s * sr)), int(round(e * sr))
    b = min(b, len(x))
    if b - a < 4:
        return
    src = np.asarray(src_times, dtype=np.float64)[:b - a] * sr
    idx = np.arange(len(x), dtype=np.float64)
    seg = np.stack([np.interp(src, idx, x[:, c]) for c in range(x.shape[1])], 1).astype(np.float32)
    if env is not None:
        seg *= np.asarray(env, dtype=np.float32)[:b - a, None]
    xf = _fade(b - a, sr, 4.0)[:, None]
    x[a:b] = seg * xf + x[a:b] * (1.0 - xf)


@fx('tape_stop')
def _tape_stop(x, sr, P, ctx):
    y = x.copy()
    L = P['length']
    c = max(P['curve'], 0.05)
    start = P['mode'] == 'START'
    for s, e in _windows(ctx, P['where'], L, after=start):
        Ls = e - s
        k = np.arange(int(round(Ls * sr)), dtype=np.float64) / sr
        u = np.clip(k / max(Ls, 1e-6), 0.0, 1.0)
        if start:
            pos = u ** (1.0 + 0.5 * c)
            env = np.minimum(1.0, u / 0.08)
        else:
            pos = (1.0 - (1.0 - u) ** (c + 1.0)) / (c + 1.0)
            env = np.clip((1.0 - u) / 0.12, 0.0, 1.0)
        _remap(y, sr, s, e, s + Ls * pos, env)
    return y


def _slice_beats(sl):
    return fxdefs.beats_of(sl)


@fx('stutter')
def _stutter(x, sr, P, ctx):
    y = x.copy()
    Lb = P['length']
    sb = _slice_beats(P['slice'])
    for s, e in _windows(ctx, P['where'], Lb):
        b0 = ctx.beat_pos(s)
        nS = int(round((e - s) * sr))
        tt = s + np.arange(nS) / float(sr)
        bb = ctx.beat_pos(tt) - b0                       # beats into the window
        if P['mode'] == 'ROLL':
            q = np.clip((bb / max(Lb, 1e-6) * 4.0).astype(np.int64), 0, 3)
            slen = sb / (2.0 ** q)
            start_q = np.array([0.0, 0.25, 0.5, 0.75]) * Lb
            local = bb - start_q[q]
            within = np.mod(local, slen)
        else:
            slen = np.full(nS, sb)
            within = np.mod(bb, sb)
        u = bb / max(Lb, 1e-6)
        rate = 2.0 ** (P['pitch'] * u / 12.0)
        rd = np.mod(within * rate, slen)
        src = ctx.time_of_beat(b0 + rd)
        env = np.ones(nS)
        g = P['gate']
        if g > 1e-3:
            env = np.where(within / slen > (1.0 - g), 0.0, 1.0)
        fl = 0.002 / max(ctx.T, 1e-3)
        env = env * np.clip(np.minimum(within / fl, (slen - within) / fl), 0.0, 1.0)
        _remap(y, sr, s, e, src, env)
    return y


@fx('reverse_fx')
def _reverse(x, sr, P, ctx):
    y = x.copy()
    for s, e in _windows(ctx, P['where'], P['length']):
        nS = int(round((e - s) * sr))
        tt = s + np.arange(nS) / float(sr)
        _remap(y, sr, s, e, e - (tt - s) - 1.0 / sr)
    return y


# ====================================================================================== chain
def process(x, sr, item, ctx):
    fn = FX.get(item['type'])
    if fn is None or not item.get('on', True):
        return x
    P = Params(item['type'], item.get('params', {}), ctx.fps)
    y = fn(np.ascontiguousarray(x, dtype=np.float32), sr, P, ctx)
    y = np.nan_to_num(np.asarray(y, dtype=np.float32), nan=0.0, posinf=0.0, neginf=0.0)
    if len(y) != len(x):
        y = y[:len(x)] if len(y) > len(x) else np.vstack([y, np.zeros((len(x) - len(y), y.shape[1]), np.float32)])
    return np.clip(y, -8.0, 8.0)


def stereo(x):
    x = np.asarray(x, dtype=np.float32)
    if x.ndim == 1:
        x = x[:, None]
    if x.shape[1] == 1:
        x = np.repeat(x, 2, axis=1)
    return x[:, :2]


def process_chain(x, sr, chain, ctx):
    y = stereo(x)
    for it in chain:
        y = process(y, sr, it, ctx)
    return y
