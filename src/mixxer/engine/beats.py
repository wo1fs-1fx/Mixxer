"""Tempo, beat and downbeat tracking (numpy only).

Onset envelope -> tempo (windowed autocorrelation with a log-tempo prior and an optional hint) -> dynamic-programming
beat tracker (Ellis 2007) -> STEADY grid fit (fine BPM/phase search, integer snap) or TRACKED beats with a local
tempo curve -> downbeat phase (kick/bass onsets + harmonic change + energy jumps).
"""
import math
import re

import numpy as np

from . import dsp

BPM_LO, BPM_HI = 50.0, 220.0


# --------------------------------------------------------------------------------------------- onset envelope
def onset_envelope(mag, sr, n_fft, fmin=30.0, fmax=11000.0, n_mels=64):
    """Log-mel spectral flux, one value per STFT frame. mag: [bins, frames] magnitude."""
    W = dsp.mel_bank(sr, n_fft, n_mels, fmin, min(fmax, sr / 2))
    mel = W @ (mag.astype(np.float64) ** 2)
    L = np.log10(1.0 + 1e4 * mel / max(mel.max(), dsp.EPS))
    d = np.maximum(0.0, L[:, 1:] - L[:, :-1])
    o = np.concatenate([[0.0], d.mean(axis=0)])
    return o


def band_onset(mag, sr, n_fft, lo, hi):
    """Energy-rise onset in one band (dB rise vs the previous two frames, half-wave rectified)."""
    m = dsp.band_mask(sr, n_fft, lo, hi)
    e = (mag[m].astype(np.float64) ** 2).sum(axis=0)
    L = dsp.db(e)
    prev = np.maximum(np.concatenate([[L[0]], L[:-1]]), np.concatenate([[L[0], L[0]], L[:-2]]))
    return np.maximum(0.0, L - prev)


def _detrend(o, rate, sec=1.0):
    o = np.asarray(o, dtype=np.float64)
    o = np.maximum(0.0, o - dsp.moving_average(o, int(sec * rate)))
    s = o.std()
    return o / s if s > dsp.EPS else o


# --------------------------------------------------------------------------------------------- tempo
def bpm_hint_from_name(name):
    """Pick a tempo out of a file name such as '174 Wraith chopped main bass' or 'drums 100bpm'. None if absent."""
    base = re.sub(r'\.[A-Za-z0-9]+$', '', name)
    m = re.search(r'(\d{2,3}(?:\.\d+)?)\s*-?\s*bpm', base, re.I)
    if m and BPM_LO <= float(m.group(1)) <= BPM_HI:
        return float(m.group(1))
    for tok in re.findall(r'(?<![\d.:])(\d{2,3})(?![\d.:])', base):
        v = float(tok)
        if 60 <= v <= 200:
            return v
    return None


def acf_tempogram(o, rate, win_sec=8.0, max_bpm=BPM_HI, min_bpm=BPM_LO):
    """Average normalized autocorrelation over windows -> (lags, acf). Robust to breaks/silence."""
    o = np.asarray(o, dtype=np.float64)
    win = int(win_sec * rate)
    max_lag = int(math.ceil(60.0 * rate / min_bpm)) + 2
    win = max(win, 2 * max_lag)
    if len(o) < win:
        win = len(o)
    hop = max(1, win // 2)
    acc = np.zeros(max_lag + 1)
    cnt = 0
    w = np.hanning(win)
    nfft = 1 << int(math.ceil(math.log2(2 * win)))
    for s in range(0, max(1, len(o) - win + 1), hop):
        seg = o[s:s + win]
        if len(seg) < win:
            break
        seg = (seg - seg.mean()) * w
        if seg.std() < dsp.EPS:
            continue
        F = np.fft.rfft(seg, nfft)
        ac = np.fft.irfft(F.real ** 2 + F.imag ** 2, nfft)[:max_lag + 1]
        if ac[0] <= dsp.EPS:
            continue
        acc += ac / ac[0]
        cnt += 1
    if cnt:
        acc /= cnt
    return np.arange(max_lag + 1), acc


def _acf_at(acf, lag):
    lag = float(lag)
    i = int(math.floor(lag))
    if i + 1 >= len(acf) or i < 1:
        return 0.0
    f = lag - i
    return acf[i] * (1 - f) + acf[i + 1] * f


def estimate_tempo(o, rate, hint=None, prior_center=125.0, prior_sigma=1.0, lo=BPM_LO, hi=BPM_HI):
    """Global tempo in BPM. hint (BPM) narrows the prior to +-0.15 octave around it."""
    lags, acf = acf_tempogram(o, rate, min_bpm=lo, max_bpm=hi)
    cands = np.arange(lo, hi + 0.01, 0.25)
    sc = np.zeros(len(cands))
    for i, b in enumerate(cands):
        L = 60.0 * rate / b
        # periodicity at the beat and its multiples supports the beat (harmonic sum)
        sc[i] = _acf_at(acf, L) + 0.5 * _acf_at(acf, 2 * L) + 0.25 * _acf_at(acf, 4 * L) + 0.15 * _acf_at(acf, 3 * L)
    sc = np.maximum(sc, 0)
    c, s = (hint, 0.12) if hint else (prior_center, prior_sigma)
    prior = np.exp(-0.5 * (np.log2(cands / c) / s) ** 2)
    tot = sc * prior
    k = int(np.argmax(tot))
    # parabolic refinement
    if 0 < k < len(cands) - 1:
        a, b_, c_ = tot[k - 1], tot[k], tot[k + 1]
        den = a - 2 * b_ + c_
        off = 0.5 * (a - c_) / den if abs(den) > 1e-12 else 0.0
        bpm = cands[k] + off * (cands[1] - cands[0])
    else:
        bpm = cands[k]
    return float(bpm), {'cands': cands, 'score': tot}


def local_tempo(o, rate, global_bpm, win_sec=8.0, hop_sec=1.0, spread=1.6):
    """Tempo curve (bpm per window centre) restricted to [global/spread, global*spread] to avoid octave jumps."""
    o = np.asarray(o, dtype=np.float64)
    win, hop = int(win_sec * rate), int(hop_sec * rate)
    centers, bpms = [], []
    lo, hi = global_bpm / spread, min(BPM_HI * 1.2, global_bpm * spread)
    cands = np.arange(lo, hi, 0.5)
    for s in range(0, max(1, len(o) - win + 1), hop):
        seg = o[s:s + win]
        if len(seg) < win // 2:
            break
        lags, acf = acf_tempogram(seg, rate, win_sec=win_sec, min_bpm=max(BPM_LO * 0.8, lo * 0.9), max_bpm=hi)
        sc = np.array([_acf_at(acf, 60.0 * rate / b) + 0.5 * _acf_at(acf, 120.0 * rate / b) for b in cands])
        pri = np.exp(-0.5 * (np.log2(cands / global_bpm) / 0.35) ** 2)
        centers.append((s + win / 2) / rate)
        bpms.append(cands[int(np.argmax(sc * pri))] if np.any(sc > 0) else global_bpm)
    if not bpms:
        return np.array([0.0]), np.array([global_bpm])
    bpms = dsp.moving_median(np.array(bpms), 5)
    return np.array(centers), bpms


# --------------------------------------------------------------------------------------------- beat tracking
def dp_beats(o, rate, period, tightness=100.0):
    """Ellis dynamic-programming beat tracker. period: frames per beat (scalar or per-frame array). -> beat frames."""
    o = np.asarray(o, dtype=np.float64)
    n = len(o)
    if n < 4:
        return np.array([], dtype=np.int64)
    P = np.broadcast_to(np.asarray(period, dtype=np.float64), (n,))
    loc = o / (o.std() + dsp.EPS)
    loc = loc - 0.1 * loc.mean()
    score = np.zeros(n)
    back = -np.ones(n, dtype=np.int64)
    for t in range(n):
        p = P[t]
        lo, hi = int(round(t - 2.0 * p)), int(round(t - 0.5 * p))
        if hi < 0:
            score[t] = loc[t]
            continue
        lo = max(lo, 0)
        prev = np.arange(lo, hi + 1)
        pen = -tightness * np.log((t - prev) / p) ** 2
        cand = score[lo:hi + 1] + pen
        k = int(np.argmax(cand))
        if cand[k] > 0:
            score[t] = loc[t] + cand[k]
            back[t] = prev[k]
        else:
            score[t] = loc[t]
    # last beat: strongest local max within the final beat period
    tail = int(max(1, round(P[-1] * 1.5)))
    seg = score[n - tail:]
    t = n - tail + int(np.argmax(seg))
    beats = [t]
    while back[t] >= 0:
        t = back[t]
        beats.append(t)
    beats = np.array(beats[::-1], dtype=np.int64)
    # trim weak beats at the edges (silence before the music starts / after it ends)
    if len(beats) > 8:
        env = dsp.moving_max(o, int(rate * 2.0))
        strong = env[beats] > 0.05 * env.max()
        idx = np.where(strong)[0]
        if len(idx):
            beats = beats[idx[0]:idx[-1] + 1]
    return beats


def comb_score(o, rate, bpm, t0, t_end):
    T = 60.0 / bpm
    k = np.arange(int(math.floor((t_end - t0) / T)) + 1)
    f = (t0 + k * T) * rate
    f = f[(f >= 0) & (f < len(o) - 1)]
    i = np.floor(f).astype(np.int64)
    a = f - i
    return float((o[i] * (1 - a) + o[i + 1] * a).sum())


def fit_steady(o, rate, bpm0, beat_times, search=0.02):
    """Best constant grid near bpm0: fine BPM search (+-2 %) x phase, then snap to an integer BPM when within
    0.03. -> (bpm, t0) with t0 the first grid beat >= 0."""
    o = np.asarray(o, dtype=np.float64)
    t_end = len(o) / rate
    # a ~25 ms smoothing makes the score vary smoothly with BPM, so the search and the integer snap are stable
    k = max(1, int(round(0.025 * rate)))
    g = np.exp(-0.5 * (np.arange(-3 * k, 3 * k + 1) / float(k)) ** 2)
    on = np.convolve(o, g / g.sum(), mode='same')
    on = on / (on.max() + dsp.EPS)

    def best_phase(b):
        T = 60.0 / b
        phases = np.linspace(0, T, 192, endpoint=False)
        k = np.arange(int(t_end / T) + 1)
        F = (phases[:, None] + k[None, :] * T) * rate
        valid = F < len(on) - 1
        Fi = np.clip(np.floor(F).astype(np.int64), 0, len(on) - 2)
        a = F - Fi
        v = (on[Fi] * (1 - a) + on[Fi + 1] * a) * valid
        s = v.sum(axis=1)
        j = int(np.argmax(s))
        return s[j], phases[j]

    grid = np.linspace(bpm0 * (1 - search), bpm0 * (1 + search), 121)
    res = [best_phase(b) for b in grid]
    k = int(np.argmax([r[0] for r in res]))
    fine = np.linspace(grid[max(0, k - 1)], grid[min(len(grid) - 1, k + 1)], 41)
    res2 = [best_phase(b) for b in fine]
    k2 = int(np.argmax([r[0] for r in res2]))
    bpm, ph = float(fine[k2]), float(res2[k2][1])
    for snap in (round(bpm), round(bpm * 2) / 2.0):
        if abs(bpm - snap) < 0.03 * (1 if snap == round(bpm) else 0.5):
            s_snap, ph_snap = best_phase(snap)
            if s_snap >= 0.92 * res2[k2][0]:
                bpm, ph = float(snap), float(ph_snap)
            break
    # refine phase with the DP beats (median residual), keeps sub-frame accuracy
    T = 60.0 / bpm
    if len(beat_times) > 8:
        r = ((np.asarray(beat_times) - ph + T / 2) % T) - T / 2
        ph = ph + float(np.median(r))
    ph = ph % T
    return bpm, ph


def steady_phase(o, rate, bpm, beat_times=()):
    """Phase of a constant grid at exactly `bpm` (a tempo the user typed): best comb fit, refined with the DP
    beats when they agree with it. -> t0 in [0, 60/bpm)."""
    o = np.asarray(o, dtype=np.float64)
    t_end = len(o) / rate
    k = max(1, int(round(0.025 * rate)))
    g = np.exp(-0.5 * (np.arange(-3 * k, 3 * k + 1) / float(k)) ** 2)
    on = np.convolve(o, g / g.sum(), mode='same')
    on = on / (on.max() + dsp.EPS)
    T = 60.0 / bpm
    phases = np.linspace(0, T, 384, endpoint=False)
    kk = np.arange(int(t_end / T) + 1)
    F = (phases[:, None] + kk[None, :] * T) * rate
    valid = F < len(on) - 1
    Fi = np.clip(np.floor(F).astype(np.int64), 0, len(on) - 2)
    a = F - Fi
    s = ((on[Fi] * (1 - a) + on[Fi + 1] * a) * valid).sum(axis=1)
    ph = float(phases[int(np.argmax(s))])
    if len(beat_times) > 8:
        r = ((np.asarray(beat_times) - ph + T / 2) % T) - T / 2
        r = r[np.abs(r) < 0.12 * T]     # only DP beats that sit on this grid
        if len(r) > 8:
            ph += float(np.median(r))
    return ph % T


def steadiness(beat_times, win=16, step=4):
    """Relative spread (p90-p10 over median) of the local beat period, each from a least-squares line through
    `win` consecutive beats (sub-frame precise). Small (< ~0.02) means a constant tempo."""
    bt = np.asarray(beat_times, dtype=np.float64)
    if len(bt) < win + 4:
        return 0.0
    k = np.arange(win, dtype=np.float64)
    kc = k - k.mean()
    T = []
    for s in range(0, len(bt) - win + 1, step):
        seg = bt[s:s + win]
        T.append(float((kc * (seg - seg.mean())).sum() / (kc * kc).sum()))
    T = np.array(T)
    q1, q9 = np.percentile(T, [10, 90])
    return float((q9 - q1) / np.median(T))


def mean_bpm(beat_times):
    bt = np.asarray(beat_times, dtype=np.float64)
    if len(bt) < 3:
        return None
    k = np.arange(len(bt), dtype=np.float64)
    kc = k - k.mean()
    T = (kc * (bt - bt.mean())).sum() / (kc * kc).sum()
    return 60.0 / T if T > 0 else None


# --------------------------------------------------------------------------------------------- downbeats
def downbeat_phase(beat_times, evidence, rate, beats_per_bar=4):
    """Choose which beat (mod beats_per_bar) is the downbeat. evidence: list of per-frame arrays or (array, weight)
    pairs (kick/bass onsets and harmonic change positive, snare negative: it sits on the backbeat).
    -> phase index (0..beats_per_bar-1) into beat_times."""
    bt = np.asarray(beat_times)
    if len(bt) < beats_per_bar * 2:
        return 0, [0.0] * beats_per_bar
    n_ev = len(evidence[0][0] if isinstance(evidence[0], tuple) else evidence[0])
    fr = np.clip(np.round(bt * rate).astype(np.int64), 0, n_ev - 1)
    w = int(max(1, 0.05 * rate))
    scores = np.zeros(beats_per_bar)
    for ev in evidence:
        ev, wt = (ev if isinstance(ev, tuple) else (ev, 1.0))
        ev = np.asarray(ev, dtype=np.float64)
        mx = dsp.moving_max(ev, 2 * w + 1)[fr]
        mx = mx / (mx.mean() + dsp.EPS)
        for p in range(beats_per_bar):
            scores[p] += wt * mx[p::beats_per_bar].mean()
    return int(np.argmax(scores)), scores.tolist()


# --------------------------------------------------------------------------------------------- top level
def track(o, rate, hint=None, evidence=None, beats_per_bar=4, force_mode=None, prior_center=125.0, force_bpm=None):
    """Full beat analysis. o: onset envelope at `rate` Hz. evidence: per-frame arrays for downbeat picking.
    force_bpm: a tempo the user set: a steady grid at exactly that BPM (only its phase is fitted).
    Returns dict(mode, bpm, bpm_min, bpm_max, beat_times, beat0_index, beat0_time, beats_per_bar, steadiness)."""
    o = _detrend(o, rate)
    duration = len(o) / rate
    bpm, _ = estimate_tempo(o, rate, hint=force_bpm or hint, prior_center=prior_center)
    if force_bpm:
        bpm = float(force_bpm)
    period = 60.0 * rate / bpm
    beats_f = dp_beats(o, rate, period)
    beat_times = beats_f / rate
    st = steadiness(beat_times)
    mode = 'STEADY' if force_bpm else (force_mode or ('STEADY' if st < 0.02 else 'TRACKED'))
    if mode == 'STEADY':
        if force_bpm:
            bpm_s, t0 = float(force_bpm), steady_phase(o, rate, float(force_bpm), beat_times)
        else:
            bpm_s, t0 = fit_steady(o, rate, mean_bpm(beat_times) or bpm, beat_times)
        T = 60.0 / bpm_s
        first = beat_times[0] if len(beat_times) else t0
        last = beat_times[-1] if len(beat_times) else duration
        k0 = int(math.ceil((first - t0) / T - 0.5))
        k1 = int(math.floor((last - t0) / T + 0.5))
        grid = t0 + np.arange(k0, k1 + 1) * T
        grid = grid[(grid >= -1e-6) & (grid <= duration + 1e-6)]
        beat_times = grid
        bpm_min = bpm_max = bpm = bpm_s
    else:
        c, b = local_tempo(o, rate, bpm)
        per = 60.0 * rate / np.interp(np.arange(len(o)) / rate, c, b)
        beats_f = dp_beats(o, rate, per)
        beat_times = beats_f / rate
        # local tempo from least-squares lines through 16-beat windows (sub-frame precise)
        lb = []
        k = np.arange(16, dtype=np.float64) - 7.5
        for s0 in range(0, len(beat_times) - 15, 2):
            seg = beat_times[s0:s0 + 16]
            T = float((k * (seg - seg.mean())).sum() / (k * k).sum())
            if T > 0:
                lb.append(60.0 / T)
        lb = np.array(lb) if lb else np.array([bpm])
        bpm = float(np.median(lb))
        bpm_min, bpm_max = float(np.percentile(lb, 5)), float(np.percentile(lb, 95))
    phase, ph_scores = (0, [])
    if evidence:
        phase, ph_scores = downbeat_phase(beat_times, evidence, rate, beats_per_bar)
    return {'mode': mode, 'bpm': float(bpm), 'bpm_min': float(bpm_min), 'bpm_max': float(bpm_max),
            'beat_times': [float(t) for t in beat_times], 'beat0_index': int(phase),
            'beat0_time': float(beat_times[phase]) if len(beat_times) > phase else 0.0,
            'beats_per_bar': beats_per_bar, 'steadiness': st, 'downbeat_scores': ph_scores,
            'forced_bpm': bool(force_bpm)}


def beat_position(times, beat_times, beat0_index):
    """Continuous beat count at arbitrary times: 0 at beat0 (a downbeat), +1 per beat, linear between beats and
    extrapolated with the first/last interval outside the tracked range."""
    bt = np.asarray(beat_times, dtype=np.float64)
    t = np.asarray(times, dtype=np.float64)
    if len(bt) < 2:
        return np.zeros_like(t)
    idx = np.arange(len(bt), dtype=np.float64) - beat0_index
    pos = np.interp(t, bt, idx)
    T0, T1 = bt[1] - bt[0], bt[-1] - bt[-2]
    pos = np.where(t < bt[0], idx[0] + (t - bt[0]) / T0, pos)
    pos = np.where(t > bt[-1], idx[-1] + (t - bt[-1]) / T1, pos)
    return pos


def regrid(bpm, offset, duration, beats_per_bar=4):
    """A steady grid by hand: beats every 60/bpm from `offset` seconds (offset = a downbeat)."""
    T = 60.0 / bpm
    k0 = -int(math.floor(offset / T))
    k1 = int(math.ceil((duration - offset) / T))
    bt = offset + np.arange(k0, k1 + 1) * T
    keep = (bt >= -1e-6) & (bt <= duration + 1e-6)
    bt = bt[keep]
    idx = np.arange(k0, k1 + 1)[keep]
    b0 = int(np.argmin(np.abs(idx))) if len(idx) else 0
    return {'mode': 'STEADY', 'bpm': float(bpm), 'bpm_min': float(bpm), 'bpm_max': float(bpm),
            'beat_times': [float(t) for t in bt], 'beat0_index': b0, 'beat0_time': float(bt[b0]) if len(bt) else 0.0,
            'beats_per_bar': beats_per_bar, 'steadiness': 0.0, 'downbeat_scores': []}
