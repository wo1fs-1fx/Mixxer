"""Song structure: bar-level features -> section boundaries (self-similarity novelty + energy jumps, snapped to
4/8-bar phrases) -> labels (Intro / Build / Drop / Break / Verse / Groove / Outro) and the drop / build / energy
channels used to switch a visualizer into its heavy look at the drop."""
import math

import numpy as np

from . import dsp


def bars_from_beats(beat_times, beat0_index, duration, beats_per_bar=4, downbeats=None):
    """Bar edges (s) from the beat grid; the grid is extended with whole bars to cover the whole file (silent
    intros/tails become bars too), the first edge is 0 and the last is the duration. downbeats: the bar lines
    (indices into beat_times) of a tempo map, else every beats_per_bar beats through beat0_index."""
    bt = np.asarray(beat_times, dtype=np.float64)
    if downbeats is not None and len(downbeats) >= 2:
        down = [float(bt[int(i)]) for i in downbeats if 0 <= int(i) < len(bt)]
        T0 = down[1] - down[0]
        T1 = down[-1] - down[-2]
    else:
        if len(bt) < beats_per_bar + 1:
            return np.array([0.0, duration])
        down = list(bt[beat0_index::beats_per_bar])
        T0 = T1 = float(np.median(np.diff(bt))) * beats_per_bar
    if len(down) < 2 or T0 <= 0 or T1 <= 0:
        return np.array([0.0, duration])
    while down[0] - T0 > 0.25 * T0:
        down.insert(0, down[0] - T0)
    while down[-1] + T1 < duration - 0.25 * T1:
        down.append(down[-1] + T1)
    if down[0] > 0.05:
        down.insert(0, 0.0)
    edges = np.array(down + [duration])
    edges = edges[np.concatenate([[True], np.diff(edges) > 0.05])]
    return edges


def _seg_mean(values, rate, edges):
    v = np.asarray(values, dtype=np.float64)
    out = np.zeros(len(edges) - 1)
    for i in range(len(edges) - 1):
        a, b = int(edges[i] * rate), max(int(edges[i] * rate) + 1, int(edges[i + 1] * rate))
        seg = v[a:b]
        out[i] = seg.mean() if len(seg) else (v[min(a, len(v) - 1)] if len(v) else 0.0)
    return out


def foote_novelty(F, L=4):
    """Checkerboard-kernel novelty over the self-similarity matrix of row features F [n, d]."""
    n = len(F)
    if n < 3:
        return np.zeros(n)
    Fz = (F - F.mean(0)) / (F.std(0) + 1e-9)
    D = ((Fz[:, None, :] - Fz[None, :, :]) ** 2).sum(-1)
    S = np.exp(-D / (np.median(D) + 1e-9))
    g = np.exp(-0.5 * (np.linspace(-1, 1, 2 * L) / 0.6) ** 2)
    K = np.outer(g, g) * np.outer(np.sign(np.arange(2 * L) - L + 0.5), np.sign(np.arange(2 * L) - L + 0.5))
    Sp = np.pad(S, L, mode='reflect')
    nov = np.array([(Sp[i:i + 2 * L, i:i + 2 * L] * K).sum() for i in range(n)])
    return np.maximum(0.0, nov)


def analyze(edges, energy_db, feats, vocals_active=None, min_bars=8, min_sec=7.0):
    """edges: bar edges (s). energy_db: per-bar loudness (dB, drums+bass weighted). feats: per-bar feature
    matrix [n_bars, d]. -> list of sections with labels.

    Labels: sections within 2.5 dB of the loudest are high energy: 'Drop' when they arrive with a jump of 3 dB or
    more (or follow a Drop), else 'Main'. Sections 9 dB or more below are 'Intro' / 'Break' / 'Outro'; the rest
    'Verse' (vocals) or 'Groove'. A quieter section right before a Drop is its 'Build'."""
    nb = len(edges) - 1
    if nb < 2:
        return [{'start': float(edges[0]), 'end': float(edges[-1]), 'bar_start': 0, 'bar_end': nb, 'label': 'Main',
                 'energy': 1.0, 'energy_db': 0.0, 'drop_start': False}]
    E = np.asarray(energy_db, dtype=np.float64)
    F = np.column_stack([feats, 2.0 * E[:, None]]) if feats is not None and len(feats) else E[:, None]
    nov = foote_novelty(F, L=4)
    jump = np.zeros(nb)
    for b in range(1, nb):
        a0, a1 = E[max(0, b - 2):b].mean(), E[b:min(nb, b + 2)].mean()
        jump[b] = abs(a1 - a0)
    score = nov / (nov.max() + 1e-9) + jump / (max(jump.max(), 3.0))
    bar_len = float(np.median(np.diff(edges)))
    min_bars = max(min_bars if bar_len * min_bars >= min_sec else int(np.ceil(min_sec / bar_len)), 2)
    first = 1 if edges[1] - edges[0] < 0.75 * bar_len else 0
    phr = np.array([1.35 if (b - first) % 8 == 0 else 1.12 if (b - first) % 4 == 0 else 0.9 for b in range(nb)])
    score = score * phr
    score[0] = 0.0
    thr = score.mean() + 0.5 * score.std()
    max_secs = max(2, int(edges[-1] / 12.0))
    bounds = [0]
    for b in np.argsort(-score):
        if score[b] < thr or len(bounds) >= max_secs:
            break
        if all(abs(b - x) >= min_bars for x in bounds) and nb - b >= min(min_bars, 4):
            bounds.append(int(b))
    bounds = sorted(set(bounds)) + [nb]
    secs = []
    for i in range(len(bounds) - 1):
        a, b = bounds[i], bounds[i + 1]
        secs.append({'bar_start': a, 'bar_end': b, 'start': float(edges[a]), 'end': float(edges[b]),
                     'energy_db': float(E[a:b].mean()),
                     'slope': float(np.polyfit(np.arange(b - a), E[a:b], 1)[0]) if b - a >= 2 else 0.0,
                     'vocals': float(np.mean(vocals_active[a:b])) if vocals_active is not None else 0.0})
    es = np.array([x['energy_db'] for x in secs])
    top = es.max()
    live = es[es > top - 24.0]  # near-silent sections (tails, gaps) don't stretch the scale
    bot = live.min() if len(live) else es.min()
    n = len(secs)
    for x in secs:
        x['energy'] = float(np.clip((x['energy_db'] - bot) / max(top - bot, 6.0), 0, 1))
        d = top - x['energy_db']
        x['tier'] = 'high' if d <= 2.5 else 'low' if d >= 9.0 else 'mid'
    for i, x in enumerate(secs):
        if x['tier'] == 'high':
            prev = secs[i - 1] if i else None
            if prev is not None and (prev.get('label') == 'Drop' or x['energy_db'] - prev['energy_db'] >= 3.0):
                x['label'] = 'Drop'
            else:
                x['label'] = 'Main'
        elif x['tier'] == 'low':
            x['label'] = 'Intro' if i == 0 else 'Outro' if i == n - 1 else 'Break'
        else:
            x['label'] = 'Intro' if i == 0 and n > 2 else ('Verse' if x['vocals'] > 0.35 else 'Groove')
    if n > 2 and secs[-1]['tier'] != 'high' and secs[-1]['energy_db'] < secs[-2]['energy_db'] - 1.0:
        secs[-1]['label'] = 'Outro'
    for i in range(n - 1):
        if secs[i + 1]['label'] == 'Drop' and secs[i]['tier'] != 'high':
            if not (i == 0 and secs[i]['bar_end'] - secs[i]['bar_start'] > 16):
                secs[i]['label'] = 'Build'
    # merge neighbours with the same label
    merged = []
    for x in secs:
        if merged and merged[-1]['label'] == x['label'] and x['label'] in ('Drop', 'Main'):
            m = merged[-1]
            w0, w1 = m['bar_end'] - m['bar_start'], x['bar_end'] - x['bar_start']
            m['energy_db'] = (m['energy_db'] * w0 + x['energy_db'] * w1) / (w0 + w1)
            m['energy'] = (m['energy'] * w0 + x['energy'] * w1) / (w0 + w1)
            m['bar_end'], m['end'] = x['bar_end'], x['end']
        else:
            merged.append(dict(x))
    for i, x in enumerate(merged):
        x['drop_start'] = x['label'] == 'Drop'
    return merged


def section_channels(secs, fps, n_frames, bar_len_s):
    drop = np.zeros(n_frames)
    build = np.zeros(n_frames)
    section = np.zeros(n_frames)
    energy = np.zeros(n_frames)
    f = np.arange(n_frames) / float(fps)
    for i, s in enumerate(secs):
        m = (f >= s['start']) & (f < s['end'])
        section[m] = i
        energy[m] = s['energy']
        if s['label'] in ('Drop', 'Main'):
            drop[m] = 1.0
            # fade out over one bar after the drop section ends
            m2 = (f >= s['end']) & (f < s['end'] + bar_len_s)
            drop[m2] = np.maximum(drop[m2], 1.0 - (f[m2] - s['end']) / bar_len_s)
        if s['label'] == 'Build':
            u = (f[m] - s['start']) / max(s['end'] - s['start'], 1e-6)
            build[m] = u ** 1.5
    energy = dsp.one_pole(energy, fps, 0.05, 0.6)
    return {'drop': drop.astype(np.float32), 'build': build.astype(np.float32),
            'section': section.astype(np.float32), 'energy': np.clip(energy, 0, 1).astype(np.float32)}
