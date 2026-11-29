"""Per-frame arrays for the 3D visualizers: log-frequency spectrum per source, decimated waveforms (the 2D audio
that the scope / XY / tunnel visualizers lift into 3D), and extra Mixxer channels (bright, width, vocals_pitch)."""
import math

import numpy as np

from . import dsp

N_BANDS = 64
WAVE_SR = 8000


def spectrum(src, fps, n_frames, n_bands=N_BANDS, fmin=30.0, fmax=16000.0, tilt_db_oct=4.5, range_db=60.0,
             fall_per_s=1.6, ref=None, out=None):
    """[n_frames, n_bands] in 0..1: band power (dB) with an analyzer-style tilt, peak-held per frame and falling
    at fall_per_s (full scale per second). ref: a fixed 0 dB point (FX re-analysis keeps the original's);
    out: a dict that receives the one used."""
    W, centers = dsp.log_bank(src.sr, src.n_fft, n_bands, fmin, fmax)
    P = W @ (src.mag.astype(np.float64) ** 2)  # [bands, frames]
    L = dsp.db(P) + tilt_db_oct * np.log2(centers / 1000.0)[:, None]
    if ref is None:
        active = L[:, (L.max(axis=0) > L.max() - 60.0)]
        ref = np.percentile(active, 99.7) if active.size else L.max()
    if out is not None:
        out['ref'] = float(ref)
    v = np.clip((L - (ref - range_db)) / range_db, 0.0, 1.0)
    vf = dsp.to_video(v.T, src.rate, fps, n_frames, how='max')  # [frames, bands]
    out = np.empty_like(vf)
    step = fall_per_s / fps
    cur = np.zeros(vf.shape[1])
    for i in range(len(vf)):
        cur = np.maximum(vf[i], cur - step)
        out[i] = cur
    return out.astype(np.float32), centers


def waveform(x_mono, sr, wave_sr=WAVE_SR, peak_pct=99.97, with_peak=False, peak=None):
    """Band-limited, decimated waveform normalized to a robust peak (-> about -1..1).
    with_peak: also return that peak (the original level, so views can show stems at their real size).
    peak: normalize by this instead (FX re-analysis: the processed sound at the original's scale)."""
    y = dsp.resample(x_mono, sr, wave_sr)
    pk = 1.0
    if peak is not None and peak > 1e-9:
        y = np.clip(y / float(peak), -1.5, 1.5).astype(np.float32)
        return (y, float(peak)) if with_peak else y
    if len(y):
        p = float(np.percentile(np.abs(y), peak_pct))
        if p > 1e-6:
            pk = p
            y = y / pk
        else:
            pk = 0.0
    y = np.clip(y, -1.5, 1.5).astype(np.float32)
    return (y, pk) if with_peak else y


def stereo_waveform(x_stereo, sr, wave_sr=WAVE_SR, peak_pct=99.97, with_peak=False, peak=None):
    x = np.asarray(x_stereo, dtype=np.float32)
    if x.ndim == 1 or x.shape[1] == 1:
        m, pk = waveform(x.reshape(-1), sr, wave_sr, peak_pct, with_peak=True, peak=peak)
        return (m, m.copy(), pk) if with_peak else (m, m.copy())
    L = dsp.resample(x[:, 0], sr, wave_sr)
    R = dsp.resample(x[:, 1], sr, wave_sr)
    if peak is not None and peak > 1e-9:
        pk = float(peak)
    else:
        pk = float(np.percentile(np.abs(np.concatenate([L, R])), peak_pct)) if len(L) else 1.0
        pk = pk if pk > 1e-6 else 1.0
    L = np.clip(L / pk, -1.5, 1.5).astype(np.float32)
    R = np.clip(R / pk, -1.5, 1.5).astype(np.float32)
    return (L, R, pk) if with_peak else (L, R)


def brightness(src, fps, n_frames, refs=None, out=None):
    f = dsp.fft_freqs(src.sr, src.n_fft)
    m = (f >= 60) & (f <= 12000)
    P = src.mag[m].astype(np.float64) ** 2
    tot = P.sum(axis=0)
    c = (P * f[m][:, None]).sum(axis=0) / np.maximum(tot, dsp.EPS)
    c = np.log2(np.maximum(c, 60.0))
    top = float(refs['top']) if refs else float(dsp.db(tot).max())
    loud = dsp.db(tot) > top - 50
    if refs:
        lo, hi = float(refs['lo']), float(refs['hi'])
    else:
        lo, hi = (np.percentile(c[loud], [5, 95]) if loud.any() else (c.min(), c.max()))
    if out is not None:
        out.update(top=top, lo=float(lo), hi=float(hi))
    v = np.clip((c - lo) / max(hi - lo, 1e-6), 0, 1)
    v[~loud] = 0.0
    v = dsp.one_pole(v, src.rate, 0.05, 0.3)
    return dsp.to_video(v, src.rate, fps, n_frames, how='mean').astype(np.float32)


def stereo_width(stereo, sr, fps, n_frames):
    x = np.asarray(stereo, dtype=np.float64)
    if x.ndim == 1 or x.shape[1] < 2:
        return np.zeros(n_frames, dtype=np.float32)
    hop = int(round(sr / 100.0))
    n = len(x) // hop
    mid = ((x[:n * hop, 0] + x[:n * hop, 1]) * 0.5).reshape(n, hop)
    side = ((x[:n * hop, 0] - x[:n * hop, 1]) * 0.5).reshape(n, hop)
    em, es = (mid ** 2).mean(1), (side ** 2).mean(1)
    w = np.where(em + es > 1e-9, es / np.maximum(em + es, 1e-12), 0.0)
    w = np.clip(w / 0.5, 0, 1)  # 0.5 = fully decorrelated
    w = dsp.one_pole(w, sr / hop, 0.05, 0.4)
    return dsp.to_video(w, sr / hop, fps, n_frames, how='mean').astype(np.float32)


def pitch_track(x_mono, sr, fps, n_frames, fmin=70.0, fmax=1000.0, thresh=0.18, active=None):
    """YIN f0 -> normalized pitch 0..1 (MIDI 40..84), held through unvoiced frames, smoothed."""
    x = np.asarray(x_mono, dtype=np.float64)
    target_sr = 16000
    if sr != target_sr:
        x = dsp.resample(x, sr, target_sr).astype(np.float64)
        sr = target_sr
    W = 1024
    hop = int(round(sr / 100.0))
    tmax = int(sr / fmin)
    tmin = int(sr / fmax)
    n = max(0, (len(x) - W - tmax) // hop)
    f0 = np.zeros(n)
    conf = np.zeros(n)
    nfft = 1 << int(math.ceil(math.log2(W + tmax)))
    for s in range(0, n, 2048):
        e = min(n, s + 2048)
        idx = (np.arange(s, e) * hop)[:, None] + np.arange(W + tmax)[None, :]
        fr = x[idx]
        a = fr[:, :W]
        F1 = np.fft.rfft(fr, nfft)
        F2 = np.fft.rfft(a, nfft)
        r = np.fft.irfft(F1 * np.conj(F2), nfft)[:, :tmax + 1]  # cross-correlation of window with lagged frame
        e0 = (a ** 2).sum(1)
        c2 = np.cumsum(fr ** 2, axis=1)
        et = c2[:, W - 1 + np.arange(tmax + 1)] - np.concatenate([np.zeros((len(fr), 1)), c2[:, :tmax]], 1)
        d = e0[:, None] + et - 2 * r
        d[:, 0] = 0.0
        cm = np.cumsum(d[:, 1:], axis=1) / np.arange(1, tmax + 1)
        cmnd = np.ones_like(d)
        cmnd[:, 1:] = d[:, 1:] / np.maximum(cm, 1e-12)
        for j in range(len(fr)):
            row = cmnd[j]
            below = np.where(row[tmin:tmax] < thresh)[0]
            if not len(below):
                continue
            t = tmin + below[0]
            while t + 1 < tmax and row[t + 1] < row[t]:
                t += 1
            if 1 <= t < tmax:
                a_, b_, c_ = row[t - 1], row[t], row[t + 1]
                den = a_ - 2 * b_ + c_
                off = 0.5 * (a_ - c_) / den if abs(den) > 1e-12 else 0.0
                f0[s + j] = sr / (t + off)
                conf[s + j] = 1.0 - row[t]
    rate = sr / hop
    voiced = f0 > 0
    if active is not None:
        act = np.interp(np.arange(n) / rate, np.arange(len(active)) / fps, active)
        voiced &= act > 0.3
    midi = np.where(voiced, 69 + 12 * np.log2(np.maximum(f0, 1.0) / 440.0), np.nan)
    # hold through gaps
    last = np.nan
    for i in range(n):
        if np.isnan(midi[i]):
            midi[i] = last
        else:
            last = midi[i]
    midi = np.where(np.isnan(midi), 60.0, midi)
    v = np.clip((midi - 40.0) / 44.0, 0, 1)
    v = dsp.moving_median(v, 5)
    v = dsp.one_pole(v, rate, 0.03, 0.08)
    return dsp.to_video(v, rate, fps, n_frames, how='mean').astype(np.float32)
