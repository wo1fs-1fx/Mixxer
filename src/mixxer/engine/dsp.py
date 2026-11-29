"""DSP building blocks (numpy only): STFT, filter banks, envelopes, FIR filtering, resampling, peak picking."""
import math

import numpy as np

EPS = 1e-10


# --------------------------------------------------------------------------------------------- STFT
def frame_count(n, hop):
    return 1 + n // hop


def stft_mag(x, n_fft=2048, hop=512, window=None, chunk=2048, power=False, out_dtype=np.float32):
    """Magnitude (or power) STFT of a mono signal, centered frames (frame k is centered on sample k*hop).
    Returns [n_bins, n_frames]. Computed in chunks of frames to bound memory."""
    x = np.asarray(x, dtype=np.float32)
    if window is None:
        window = np.hanning(n_fft + 1)[:-1].astype(np.float32)
    pad = n_fft // 2
    xp = np.pad(x, (pad, pad + n_fft), mode='constant')
    n_frames = frame_count(len(x), hop)
    out = np.empty((n_fft // 2 + 1, n_frames), dtype=out_dtype)
    view = np.lib.stride_tricks.sliding_window_view(xp, n_fft)[::hop]
    for s in range(0, n_frames, chunk):
        e = min(n_frames, s + chunk)
        fr = view[s:e] * window
        spec = np.fft.rfft(fr, axis=1)
        m = (spec.real ** 2 + spec.imag ** 2) if power else np.abs(spec)
        out[:, s:e] = m.T
    return out


def fft_freqs(sr, n_fft):
    return np.arange(n_fft // 2 + 1) * (sr / float(n_fft))


# --------------------------------------------------------------------------------------------- filter banks
def hz_to_mel(f):
    return 2595.0 * np.log10(1.0 + np.asarray(f, dtype=np.float64) / 700.0)


def mel_to_hz(m):
    return 700.0 * (10.0 ** (np.asarray(m, dtype=np.float64) / 2595.0) - 1.0)


def tri_bank(sr, n_fft, edges_hz):
    """Triangular filters between consecutive edge triples. edges_hz has n_bands+2 entries. -> [n_bands, n_bins]."""
    f = fft_freqs(sr, n_fft)
    nb = len(edges_hz) - 2
    W = np.zeros((nb, len(f)), dtype=np.float32)
    for i in range(nb):
        lo, c, hi = edges_hz[i], edges_hz[i + 1], edges_hz[i + 2]
        up = (f - lo) / max(c - lo, EPS)
        dn = (hi - f) / max(hi - c, EPS)
        W[i] = np.maximum(0.0, np.minimum(up, dn))
        if W[i].sum() < EPS:  # band narrower than a bin: take the nearest bin
            W[i, int(np.argmin(np.abs(f - c)))] = 1.0
    return W


def mel_bank(sr, n_fft, n_mels=64, fmin=30.0, fmax=None):
    fmax = fmax or sr / 2.0
    edges = mel_to_hz(np.linspace(hz_to_mel(fmin), hz_to_mel(fmax), n_mels + 2))
    W = tri_bank(sr, n_fft, edges)
    W /= np.maximum(W.sum(axis=1, keepdims=True), EPS)
    return W


def log_bank(sr, n_fft, n_bands=64, fmin=30.0, fmax=16000.0):
    """Log-spaced triangular bands (the visual spectrum). Each band sums power (weights sum to 1 -> mean power)."""
    fmax = min(fmax, sr / 2.0 * 0.98)
    edges = np.geomspace(fmin, fmax, n_bands + 2)
    W = tri_bank(sr, n_fft, edges)
    W /= np.maximum(W.sum(axis=1, keepdims=True), EPS)
    return W, edges[1:-1]


def band_mask(sr, n_fft, lo, hi):
    f = fft_freqs(sr, n_fft)
    m = (f >= lo) & (f <= hi)
    if not m.any():
        m[int(np.argmin(np.abs(f - 0.5 * (lo + hi))))] = True
    return m


# --------------------------------------------------------------------------------------------- envelopes
def one_pole(x, rate, attack=0.01, release=0.2):
    """Asymmetric one-pole follower (attack/release in seconds) on a sequence sampled at `rate` Hz."""
    x = np.asarray(x, dtype=np.float64)
    a_up = 1.0 - math.exp(-1.0 / max(attack * rate, 1e-6)) if attack > 0 else 1.0
    a_dn = 1.0 - math.exp(-1.0 / max(release * rate, 1e-6)) if release > 0 else 1.0
    y = np.empty_like(x)
    v = x[0] if len(x) else 0.0
    for i in range(len(x)):
        xi = x[i]
        v += (xi - v) * (a_up if xi > v else a_dn)
        y[i] = v
    return y


def moving_average(x, n):
    n = max(1, int(n))
    if n == 1:
        return np.asarray(x, dtype=np.float64)
    c = np.cumsum(np.pad(np.asarray(x, dtype=np.float64), (n // 2, n - 1 - n // 2), mode='edge'))
    c = np.concatenate([[0.0], c])
    return (c[n:] - c[:-n]) / n


def moving_median(x, n):
    n = max(1, int(n) | 1)
    if n == 1:
        return np.asarray(x, dtype=np.float64)
    xp = np.pad(np.asarray(x, dtype=np.float64), (n // 2, n // 2), mode='edge')
    v = np.lib.stride_tricks.sliding_window_view(xp, n)
    out = np.empty(len(x))
    for s in range(0, len(x), 65536):  # chunks bound the temporary
        out[s:s + 65536] = np.median(v[s:s + 65536], axis=1)
    return out


def moving_max(x, n):
    n = max(1, int(n) | 1)
    xp = np.pad(np.asarray(x, dtype=np.float64), (n // 2, n // 2), mode='edge')
    return np.lib.stride_tricks.sliding_window_view(xp, n).max(axis=1)


def db(x, floor=-120.0):
    return np.maximum(10.0 * np.log10(np.maximum(x, EPS)), floor)


def normalize_robust(x, pct=99.0):
    x = np.asarray(x, dtype=np.float64)
    ref = np.percentile(x, pct) if len(x) else 1.0
    return x / ref if ref > EPS else x


# --------------------------------------------------------------------------------------------- filtering / resampling
def fft_convolve(x, h, block=1 << 18):
    """Linear convolution of a long signal with a short filter (overlap-add). Output length len(x) (same, causal)."""
    x = np.asarray(x, dtype=np.float64)
    h = np.asarray(h, dtype=np.float64)
    m = len(h)
    nfft = 1 << int(math.ceil(math.log2(block + m - 1)))
    H = np.fft.rfft(h, nfft)
    y = np.zeros(len(x) + m - 1)
    for s in range(0, len(x), block):
        seg = x[s:s + block]
        Y = np.fft.irfft(np.fft.rfft(seg, nfft) * H, nfft)[:len(seg) + m - 1]
        y[s:s + len(seg) + m - 1] += Y
    return y[:len(x)]


def fir_lowpass(cutoff, sr, taps=255):
    """Windowed-sinc low-pass FIR (Blackman). cutoff in Hz."""
    taps = int(taps) | 1
    n = np.arange(taps) - taps // 2
    fc = cutoff / sr
    h = 2 * fc * np.sinc(2 * fc * n) * np.blackman(taps)
    return h / h.sum()


def lowpass_zero_phase(x, cutoff, sr, taps=255):
    h = fir_lowpass(cutoff, sr, taps)
    y = fft_convolve(x, h)
    d = len(h) // 2
    return np.concatenate([y[d:], np.zeros(d)])


def resample(x, sr_in, sr_out, taps=255):
    """Band-limited resample of a mono signal (FIR low-pass + linear interpolation). Good for analysis/visuals."""
    x = np.asarray(x, dtype=np.float64)
    if sr_in == sr_out:
        return x.astype(np.float32)
    if sr_out < sr_in:
        x = lowpass_zero_phase(x, 0.45 * sr_out, sr_in, taps)
    n_out = int(round(len(x) * sr_out / float(sr_in)))
    t = np.arange(n_out) * (sr_in / float(sr_out))
    return np.interp(t, np.arange(len(x)), x).astype(np.float32)


# --------------------------------------------------------------------------------------------- frame mapping
def to_video(values, rate, fps, n_frames, how='max'):
    """Aggregate a feature sequence at `rate` Hz into n_frames video frames (frame i spans [i/fps, (i+1)/fps))."""
    v = np.asarray(values, dtype=np.float64)
    if v.ndim == 1:
        v = v[:, None]
        squeeze = True
    else:
        squeeze = False
    edges = np.floor(np.arange(n_frames + 1) / float(fps) * rate + 0.5).astype(np.int64)
    edges = np.clip(edges, 0, len(v))
    out = np.zeros((n_frames, v.shape[1]))
    starts, ends = edges[:-1], np.maximum(edges[1:], edges[:-1] + 1)
    ends = np.minimum(ends, len(v))
    valid = starts < len(v)
    if how == 'max':
        # reduceat needs strictly valid starts
        idx = np.where(valid)[0]
        if len(idx):
            red = np.maximum.reduceat(v, starts[idx], axis=0)
            out[idx] = red
    else:
        cs = np.vstack([np.zeros((1, v.shape[1])), np.cumsum(v, axis=0)])
        cnt = np.maximum(ends - starts, 1)[:, None]
        out[valid] = (cs[ends[valid]] - cs[starts[valid]]) / cnt[valid]
    return out[:, 0] if squeeze else out


def peak_pick(o, rate, threshold, min_gap=0.05):
    """Indices of local maxima of o above threshold (array or scalar) at least min_gap seconds apart
    (when two are closer, the stronger wins)."""
    o = np.asarray(o, dtype=np.float64)
    thr = np.broadcast_to(np.asarray(threshold, dtype=np.float64), o.shape)
    w = max(1, int(round(min_gap * rate)))
    lm = (o >= np.concatenate([[-np.inf], o[:-1]])) & (o > np.concatenate([o[1:], [-np.inf]])) & (o > thr)
    cand = np.where(lm)[0]
    if not len(cand):
        return cand
    order = cand[np.argsort(-o[cand], kind='stable')]
    taken = np.zeros(len(o), dtype=bool)
    keep = []
    for i in order:
        lo, hi = max(0, i - w + 1), min(len(o), i + w)
        if not taken[lo:hi].any():
            keep.append(i)
            taken[i] = True
    return np.array(sorted(keep), dtype=np.int64)
