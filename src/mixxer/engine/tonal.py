"""Chroma, key and chord estimation (numpy only)."""
import numpy as np

from . import dsp

NOTES = ['C', 'C#', 'D', 'Eb', 'E', 'F', 'F#', 'G', 'Ab', 'A', 'Bb', 'B']
# Krumhansl-Kessler probe-tone profiles
KK_MAJOR = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
KK_MINOR = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
# Temperley (Kostka-Payne) profiles: less biased to major on rock/pop
TP_MAJOR = np.array([5.0, 2.0, 3.5, 2.0, 4.5, 4.0, 2.0, 4.5, 2.0, 3.5, 1.5, 4.0])
TP_MINOR = np.array([5.0, 2.0, 3.5, 4.5, 2.0, 4.0, 2.0, 4.5, 3.5, 2.0, 1.5, 4.0])
CAMELOT_MAJOR = {0: '8B', 7: '9B', 2: '10B', 9: '11B', 4: '12B', 11: '1B', 6: '2B', 1: '3B', 8: '4B', 3: '5B',
                 10: '6B', 5: '7B'}
CAMELOT_MINOR = {9: '8A', 4: '9A', 11: '10A', 6: '11A', 1: '12A', 8: '1A', 3: '2A', 10: '3A', 5: '4A', 0: '5A',
                 7: '6A', 2: '7A'}


def chroma_matrix(sr, n_fft, fmin=55.0, fmax=2100.0, tuning=0.0):
    """[12, n_bins] weights mapping an FFT power spectrum to pitch classes (triangular within +-0.5 semitone)."""
    f = dsp.fft_freqs(sr, n_fft)
    W = np.zeros((12, len(f)), dtype=np.float32)
    ok = (f >= fmin) & (f <= fmax)
    midi = 69.0 + 12.0 * np.log2(np.maximum(f[ok], 1e-6) / 440.0) - tuning
    near = np.round(midi)
    w = np.maximum(0.0, 1.0 - 2.0 * np.abs(midi - near))
    pc = (near.astype(np.int64)) % 12
    cols = np.where(ok)[0]
    W[pc, cols] = w
    return W


def estimate_tuning(power, sr, n_fft, fmin=80.0, fmax=2000.0):
    """Global tuning offset in semitones (-0.5..0.5) from the strongest spectral peaks."""
    f = dsp.fft_freqs(sr, n_fft)
    ok = np.where((f >= fmin) & (f <= fmax))[0]
    if not len(ok):
        return 0.0
    P = power[ok].mean(axis=1)
    peaks = ok[1:-1][(P[1:-1] > P[:-2]) & (P[1:-1] > P[2:])]
    if not len(peaks):
        return 0.0
    vals = power[peaks].mean(axis=1)
    top = peaks[np.argsort(-vals)[:60]]
    # parabolic peak refinement in bins
    a, b, c = (power[top - 1].mean(axis=1), power[top].mean(axis=1), power[top + 1].mean(axis=1))
    den = a - 2 * b + c
    off = np.where(np.abs(den) > 1e-12, 0.5 * (a - c) / den, 0.0)
    fr = (top + off) * sr / float(n_fft)
    midi = 69.0 + 12.0 * np.log2(fr / 440.0)
    dev = midi - np.round(midi)
    ang = np.angle(np.exp(2j * np.pi * dev).sum()) / (2 * np.pi)
    return float(np.clip(ang, -0.5, 0.5))


def chroma(power, sr, n_fft, tuning=0.0):
    """Log-compressed, per-frame normalized chroma [12, frames] from a power spectrogram."""
    C = chroma_matrix(sr, n_fft, tuning=tuning) @ power.astype(np.float64)
    C = np.log1p(100.0 * C / max(C.max(), dsp.EPS))
    n = C.max(axis=0, keepdims=True)
    return C / np.maximum(n, 1e-9), C.sum(axis=0)


def _zs(v):
    v = np.asarray(v, dtype=np.float64)
    return (v - v.mean()) / (v.std() + 1e-12)


def estimate_key(chroma_mean, bass_mean=None, bass_weight=0.35):
    """Key from the average chroma (Krumhansl-Kessler + Temperley profiles, averaged). bass_mean: average chroma of
    the low end (bass stem, 40-260 Hz); the tonic usually dominates it, so it votes for the tonic.
    -> dict(name, tonic, mode, camelot, score, confidence)."""
    c = _zs(chroma_mean)
    b = None
    if bass_mean is not None and np.std(bass_mean) > 1e-9:
        b = np.asarray(bass_mean, dtype=np.float64)
        b = (b - b.mean()) / (b.std() + 1e-12)
    scores = []
    for mode, profs in (('major', (KK_MAJOR, TP_MAJOR)), ('minor', (KK_MINOR, TP_MINOR))):
        ps = [_zs(p) for p in profs]
        for t in range(12):
            sc = float(np.mean([(c * np.roll(p, t)).mean() for p in ps]))
            if b is not None:
                sc += bass_weight * float(b[t]) / 3.0
            scores.append((sc, t, mode))
    scores.sort(key=lambda s: -s[0])
    best, second = scores[0], scores[1]
    sc, t, mode = best
    conf = (best[0] - second[0]) / (abs(best[0]) + 1e-9)
    cam = (CAMELOT_MAJOR if mode == 'major' else CAMELOT_MINOR)[t]
    return {'name': '%s %s' % (NOTES[t], mode), 'tonic': t, 'mode': mode, 'camelot': cam, 'score': sc,
            'confidence': float(np.clip(conf, 0, 1))}


# --------------------------------------------------------------------------------------------- chords
def chord_templates():
    labels, T = [], []
    for r in range(12):
        for q, iv in (('', (0, 4, 7)), ('m', (0, 3, 7))):
            v = np.zeros(12)
            v[[(r + i) % 12 for i in iv]] = 1.0
            v[r] += 0.3  # root emphasis
            T.append(v / np.linalg.norm(v))
            labels.append(NOTES[r] + q)
    return labels, np.array(T)


def estimate_chords(seg_chroma, seg_energy, stay=0.85):
    """Chord label per segment (usually per beat). seg_chroma [n, 12]; seg_energy [n] (silence -> 'N').
    Template matching + Viterbi smoothing. -> list of labels."""
    labels, T = chord_templates()
    labels = labels + ['N']
    X = np.asarray(seg_chroma, dtype=np.float64)
    n = len(X)
    if n == 0:
        return []
    Xn = X / np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-9)
    sim = Xn @ T.T  # [n, 24]
    e = np.asarray(seg_energy, dtype=np.float64)
    quiet = e < (np.percentile(e, 90) * 0.02 if n > 4 else 0)
    obs = np.concatenate([sim, np.full((n, 1), 0.35)], axis=1)
    obs[quiet, :24] = 0.0
    obs[quiet, 24] = 1.0
    logp = np.log(np.maximum(np.exp(6.0 * obs), 1e-12))
    K = obs.shape[1]
    trans = np.full((K, K), np.log((1 - stay) / (K - 1)))
    np.fill_diagonal(trans, np.log(stay))
    dp = logp[0].copy()
    bp = np.zeros((n, K), dtype=np.int64)
    for i in range(1, n):
        cand = dp[:, None] + trans
        bp[i] = np.argmax(cand, axis=0)
        dp = cand[bp[i], np.arange(K)] + logp[i]
    path = [int(np.argmax(dp))]
    for i in range(n - 1, 0, -1):
        path.append(int(bp[i, path[-1]]))
    path = path[::-1]
    return [labels[k] for k in path]


def segments(labels, times):
    """Merge consecutive equal labels -> [(start, end, label)] with times[i] the start of segment i (len n+1)."""
    out = []
    for i, lab in enumerate(labels):
        if out and out[-1][2] == lab:
            out[-1] = (out[-1][0], times[i + 1], lab)
        else:
            out.append((times[i], times[i + 1], lab))
    return out
