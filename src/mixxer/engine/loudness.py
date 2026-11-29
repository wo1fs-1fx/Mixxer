"""ITU-R BS.1770-4 / EBU R128 loudness (numpy only).

K-weighting is the standard two-biquad cascade applied by FFT convolution with its impulse response; mean squares
are taken on 100 ms sub-blocks, so 400 ms momentary blocks step 100 ms (75 % overlap) and 3 s short-term blocks
are sums of 30 sub-blocks. Integrated loudness uses the
absolute (-70 LUFS) and relative (-10 LU) gates; loudness range (LRA) uses 3 s short-term blocks with the -20 LU
relative gate; true peak is estimated by 4x FFT oversampling around the loudest samples.
"""
import math

import numpy as np


def _biquad_resp(b, a, f, sr):
    z = np.exp(-1j * 2 * np.pi * f / sr)
    num = b[0] + b[1] * z + b[2] * z * z
    den = a[0] + a[1] * z + a[2] * z * z
    return num / den


def k_weighting_power(f, sr):
    """|H_K(f)|^2 for an arbitrary sample rate (pre-filter shelf + RLB high-pass, as in pyloudnorm)."""
    # stage 1: high shelf
    G, Q, fc = 3.999843853973347, 0.7071752369554196, 1681.974450955533
    K = math.tan(math.pi * fc / sr)
    Vh = 10 ** (G / 20.0)
    Vb = Vh ** 0.4996667741545416
    a0 = 1.0 + K / Q + K * K
    b1 = [(Vh + Vb * K / Q + K * K) / a0, 2.0 * (K * K - Vh) / a0, (Vh - Vb * K / Q + K * K) / a0]
    a1 = [1.0, 2.0 * (K * K - 1.0) / a0, (1.0 - K / Q + K * K) / a0]
    # stage 2: high-pass
    Q2, fc2 = 0.5003270373238773, 38.13547087602444
    K = math.tan(math.pi * fc2 / sr)
    a0 = 1.0 + K / Q2 + K * K
    b2 = [1.0, -2.0, 1.0]
    a2 = [1.0, 2.0 * (K * K - 1.0) / a0, (1.0 - K / Q2 + K * K) / a0]
    H = _biquad_resp(b1, a1, f, sr) * _biquad_resp(b2, a2, f, sr)
    return (H.real ** 2 + H.imag ** 2)


def _biquad_coeffs(sr):
    G, Q, fc = 3.999843853973347, 0.7071752369554196, 1681.974450955533
    K = math.tan(math.pi * fc / sr)
    Vh = 10 ** (G / 20.0)
    Vb = Vh ** 0.4996667741545416
    a0 = 1.0 + K / Q + K * K
    s1 = ([(Vh + Vb * K / Q + K * K) / a0, 2.0 * (K * K - Vh) / a0, (Vh - Vb * K / Q + K * K) / a0],
          [1.0, 2.0 * (K * K - 1.0) / a0, (1.0 - K / Q + K * K) / a0])
    Q2, fc2 = 0.5003270373238773, 38.13547087602444
    K = math.tan(math.pi * fc2 / sr)
    a0 = 1.0 + K / Q2 + K * K
    s2 = ([1.0, -2.0, 1.0], [1.0, 2.0 * (K * K - 1.0) / a0, (1.0 - K / Q2 + K * K) / a0])
    return s1, s2


def k_weighting_ir(sr, seconds=0.3):
    """Impulse response of the K-weighting cascade (direct-form biquads run on an impulse)."""
    n = int(seconds * sr)
    x = np.zeros(n)
    x[0] = 1.0
    for b, a in _biquad_coeffs(sr):
        y = [0.0] * n
        x1 = x2 = y1 = y2 = 0.0
        b0, b1, b2 = b
        a1, a2 = a[1], a[2]
        xs = x.tolist()
        for i in range(n):
            xi = xs[i]
            yi = b0 * xi + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
            x2, x1, y2, y1 = x1, xi, y1, yi
            y[i] = yi
        x = np.array(y)
    return x


def _subblock_ms(x, sr, sub_s=0.1):
    """K-weight each channel (FFT convolution with the cascade's impulse response), then the mean square per
    100 ms sub-block -> [n_sub, ch]. Momentary = mean of 4 sub-blocks, short-term = mean of 30."""
    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 1:
        x = x[:, None]
    from .dsp import fft_convolve
    h = k_weighting_ir(sr)
    S = int(round(sub_s * sr))
    n_sub = len(x) // S
    out = np.zeros((max(n_sub, 1), x.shape[1]))
    for c in range(x.shape[1]):
        y = fft_convolve(x[:, c], h)
        if n_sub:
            out[:, c] = (y[:n_sub * S].reshape(n_sub, S) ** 2).mean(axis=1)
    return out


def _block_ms(sub, n):
    """Mean over n consecutive sub-blocks, stepping one sub-block (75 % overlap for n = 4)."""
    if len(sub) < n:
        return sub.mean(axis=0, keepdims=True)
    c = np.vstack([np.zeros((1, sub.shape[1])), np.cumsum(sub, axis=0)])
    return (c[n:] - c[:-n]) / n


def _lufs(ms_sum):
    return -0.691 + 10.0 * np.log10(np.maximum(ms_sum, 1e-20))


def measure(x, sr):
    """x [n] or [n, ch] float audio. -> dict(integrated, lra, short_term_max, momentary_max, sample_peak_db,
    true_peak_db, momentary [array at 10 Hz])."""
    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 1:
        x = x[:, None]
    ch = x.shape[1]
    G = np.ones(ch)  # L, R (and mono) weights; surround weights would go here
    sub = _subblock_ms(x, sr)
    m = _block_ms(sub, 4) @ G
    lm = _lufs(m)
    abs_ok = lm > -70.0
    if abs_ok.any():
        rel = _lufs(m[abs_ok].mean()) - 10.0
        gated = abs_ok & (lm > rel)
        integrated = float(_lufs(m[gated].mean())) if gated.any() else float('-inf')
    else:
        integrated = float('-inf')
    st = _block_ms(sub, 30) @ G
    ls = _lufs(st)
    ok = ls > -70.0
    lra = 0.0
    if ok.any():
        rel = _lufs(st[ok].mean()) - 20.0
        g = ls[ok & (ls > rel)]
        if len(g) > 1:
            lra = float(np.percentile(g, 95) - np.percentile(g, 10))
    peak = float(np.max(np.abs(x))) if len(x) else 0.0
    return {'integrated': integrated, 'lra': lra,
            'short_term_max': float(ls.max()) if len(ls) else float('-inf'),
            'momentary_max': float(lm.max()) if len(lm) else float('-inf'),
            'sample_peak_db': 20 * math.log10(max(peak, 1e-12)),
            'true_peak_db': 20 * math.log10(max(true_peak(x), 1e-12)),
            'momentary': lm.astype(np.float32)}


def true_peak(x, n_peaks=48, half=64, over=4):
    """Estimate of the inter-sample peak: 4x band-limited upsampling around the loudest samples."""
    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 1:
        x = x[:, None]
    best = 0.0
    for c in range(x.shape[1]):
        v = x[:, c]
        if not len(v):
            continue
        k = min(n_peaks, len(v))
        idx = np.argpartition(-np.abs(v), k - 1)[:k]
        for i in idx:
            s, e = max(0, i - half), min(len(v), i + half)
            seg = v[s:e]
            n = len(seg)
            if n < 4:
                best = max(best, float(np.abs(seg).max()))
                continue
            F = np.fft.rfft(seg)
            up = np.fft.irfft(F, n * over) * over
            best = max(best, float(np.abs(up[over * 8:-over * 8] if n > 16 else up).max()))
    return best
