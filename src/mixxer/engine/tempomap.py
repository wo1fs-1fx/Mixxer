"""Tempo maps for songs that change tempo and time signature (metal, prog, live drums), numpy only.

The beats a tracker found stay the source of truth for the visuals (beat, beat_pulse, bar_pulse, the orbits, Song
Scenes): everything sits on the real beats through every tempo change. The tempo map is built on top of them:

  bar lines     Beat This!'s downbeats (or Mixxer's own bar 1 + one time signature), cleaned of a missed or an
                extra downbeat
  signatures    the number of beats between two downbeats: 5/4, 7/8 ... (beats grouped 2+2+3 read as 7/8; a fast,
                odd-numbered pulse next to slower parts reads as eighth notes)
  segments      the tempo of every bar -> optimal change points (dynamic programming with a cost per change; a
                segment is at least one bar; a change of time signature always starts a new one) -> each segment's
                tempo in quarter notes per minute, snapped to a whole BPM when it is within about 0.25 %
  octave fixes  a part tracked at twice the tempo of its neighbours (blast beats) or at half of it: its beats are
                thinned to every other one or doubled, so its pulse matches the rest of the song
  edits         the user's changes per segment: a typed BPM (a steady grid at exactly that tempo from the segment's
                first downbeat), x2 / /2, a time signature, delete (merge into the segment before), split at a bar
  MIDI          the tempo and time-signature events of a .mid file (Logic's Smart Tempo export, a DAW, a tab program)
                as the whole grid, its bar 1 on the song's bar 1 plus an offset

Plain numpy: the analysis job, the Blender side and the tests share it.
"""
import math
import struct

import numpy as np

TOL = 0.07              # beats within 70 ms agree (the usual beat-tracking tolerance)
NEURAL_FPS = 50.0       # Beat This!'s frame rate (hop 441 at 22050 Hz)
AGREE = 0.8             # "agree on most bars"
GRID_PRIOR = 2.0        # how much Mixxer's own bar line counts in the bar tracker (a clear downbeat logit: ~8)
SIG_EIGHTHS = (5, 7, 9, 11, 13, 15)


# ====================================================================================== Beat This! output
def _dedup(frames, width=1):
    """Beat This!'s deduplicate_peaks: runs of peak frames at most `width` apart become their mean."""
    out = []
    it = iter(int(f) for f in frames)
    try:
        p = float(next(it))
    except StopIteration:
        return np.zeros(0)
    c = 1
    for p2 in it:
        if p2 - p <= width:
            c += 1
            p += (p2 - p) / c
        else:
            out.append(p)
            p = float(p2)
            c = 1
    out.append(p)
    return np.array(out, dtype=np.float64)


def logit_peaks(logits, thr=0.0, width=7):
    """Beat This!'s 'minimal' peak picking (the maximum of a `width`-frame window, above `thr`; adjacent peaks
    merged), each peak then placed between frames by a parabola through it and its neighbours. -> frame positions."""
    x = np.asarray(logits, dtype=np.float64).ravel()
    n = len(x)
    if n == 0:
        return np.zeros(0)
    h = width // 2
    pad = np.concatenate([np.full(h, -np.inf), x, np.full(h, -np.inf)])
    mx = np.lib.stride_tricks.sliding_window_view(pad, width).max(axis=1)
    idx = np.where((x >= mx) & (x > thr))[0]
    out = []
    for p in _dedup(idx):
        i = int(round(p))
        if abs(p - i) < 1e-9 and 0 < i < n - 1:
            a, b, c = x[i - 1], x[i], x[i + 1]
            den = a - 2.0 * b + c
            if den < -1e-12:
                p = i + float(np.clip(0.5 * (a - c) / den, -0.5, 0.5))
        out.append(p)
    return np.array(out, dtype=np.float64)


def neural_beats(beat_logits, down_logits, fps=NEURAL_FPS):
    """Beat This! logits -> (beat times, downbeat times) in seconds, as its minimal post-processing gives them (each
    downbeat moved onto the nearest beat), but between frames."""
    b = logit_peaks(beat_logits) / fps
    d = logit_peaks(down_logits) / fps
    if len(b) and len(d):
        j = np.clip(np.searchsorted(b, d), 0, len(b) - 1)
        jm = np.clip(j - 1, 0, len(b) - 1)
        near = np.where(np.abs(b[jm] - d) <= np.abs(b[j] - d), jm, j)
        d = np.unique(b[near])
    return b, d


def _refine(frames, logits):
    """Frame indices -> positions between frames (a parabola through each frame and its neighbours)."""
    x = np.asarray(logits, dtype=np.float64)
    out = []
    for i in frames:
        i = int(i)
        p = float(i)
        if 0 < i < len(x) - 1:
            a, b, c = x[i - 1], x[i], x[i + 1]
            den = a - 2.0 * b + c
            if den < -1e-12:
                p = i + float(np.clip(0.5 * (a - c) / den, -0.5, 0.5))
        out.append(p)
    return np.asarray(out, dtype=np.float64)


def clean_peaks(beats, logits, fps=NEURAL_FPS, strong=1.5):
    """Beat This!'s own peaks with its two usual slips fixed: a weak extra peak that splits one beat in two (a
    fill, a flam) is dropped, and a gap of whole beats (a break, a stop) is filled evenly (each new beat moved onto
    a nearby peak of the activation, if any)."""
    b = list(np.asarray(beats, dtype=np.float64))
    x = np.asarray(logits, dtype=np.float64)

    def val(t):
        i = int(round(t * fps))
        a, c = max(0, i - 1), min(len(x), i + 2)
        return float(x[a:c].max()) if c > a else -10.0
    for _ in range(6):
        if len(b) < 5:
            break
        bb = np.array(b)
        iv = np.diff(bb)
        ref = _running_median(iv, 4)
        drop = set()
        for i in range(1, len(bb) - 1):
            if i - 1 in drop:
                continue
            r = (bb[i + 1] - bb[i - 1]) / ref[i - 1]
            if 0.8 <= r <= 1.25 and min(iv[i - 1], iv[i]) < 0.8 * ref[i - 1]:
                v = val(bb[i])
                if v < strong or (v < val(bb[i - 1]) - 1.0 and v < val(bb[i + 1]) - 1.0):
                    drop.add(i)
        if not drop:
            break
        b = [t for i, t in enumerate(b) if i not in drop]
    bb = np.array(b)
    if len(bb) < 3:
        return bb
    iv = np.diff(bb)
    ref = _running_median(iv, 4)
    out = [bb[0]]
    for i in range(len(iv)):
        k = int(round(iv[i] / ref[i]))
        if k >= 2 and abs(iv[i] / ref[i] - k) < 0.2 * k:
            for j in range(1, k):
                t = bb[i] + iv[i] * j / k
                f = int(round(t * fps))
                a, c = max(0, f - 2), min(len(x), f + 3)
                if c > a and x[a:c].max() > -2.0:
                    t = (a + int(np.argmax(x[a:c]))) / fps
                out.append(t)
        out.append(bb[i + 1])
    return np.array(out)


def clean_eighths(beats, logits, down_logits=None, fps=NEURAL_FPS, max_run=12):
    """Eighth notes taken for beats in a short stretch where the beat around it runs in quarters (a snare roll or
    a fill tracked at twice the tempo: Beat This!'s usual slip in a build-up, a short blast): within a run of up to
    max_run half-length beats, with whole beats on both sides, a beat halfway between two beats a whole beat apart
    is dropped, the weakest first. A half-length beat left over between whole beats (the roll was 4 1/2 beats
    long) joins the beat next to it: a dotted beat, so the bar reads 2+2+2+3 (9/8) instead of breaking the grid.
    Longer stretches at twice the tempo are a part of their own (fix_octaves); parts that run in eighths all
    through (a fast 7/8) are left as they are."""
    b = np.asarray(beats, dtype=np.float64)
    if len(b) < 12:
        return b
    x = np.asarray(logits, dtype=np.float64)
    xd = np.asarray(down_logits, dtype=np.float64) if down_logits is not None else None

    def val(t):
        i = int(round(t * fps))
        a, c = max(0, i - 1), min(len(x), i + 2)
        v = float(x[a:c].max()) if c > a else -10.0
        if xd is not None and c > a:
            v += max(0.0, float(xd[a:c].max()))
        return v
    iv = np.diff(b)
    ref = _running_median(iv, 16)
    r = iv / np.maximum(ref, 1e-9)
    half = (r > 0.38) & (r < 0.62)
    full = (r > 0.8) & (r < 1.25)
    keep = np.ones(len(b), dtype=bool)
    n = len(iv)
    i = 0
    while i < n:
        if not half[i]:
            i += 1
            continue
        j = i
        while j < n and half[j]:
            j += 1
        # half-length intervals i .. j-1: beats i .. j, whole beats before beat i and after beat j
        if j - i <= max_run and i > 0 and j < n and full[i - 1] and full[j]:
            inner = sorted(range(i + 1, j), key=lambda k: val(b[k]))
            for k in inner:
                p = k - 1
                while p > i and not keep[p]:
                    p -= 1
                q = k + 1
                while q < j and not keep[q]:
                    q += 1
                gap = b[q] - b[p]
                if abs(gap / ref[k] - 1.0) < 0.15 and abs((b[k] - b[p]) / gap - 0.5) < 0.12:
                    keep[k] = False
            # more than one half-length beat left: no clean quarter grid through it, the run stays as tracked
            kk = [k for k in range(i, j + 1) if keep[k]]
            left = sum(1 for a, c in zip(kk[:-1], kk[1:]) if 0.38 < (b[c] - b[a]) / ref[a] < 0.62)
            if left > 1:
                keep[i:j + 1] = True
        i = j
    idx = np.where(keep)[0]
    if len(idx) < len(b):
        # a lone half-length beat left between whole beats inside a cleaned run: a dotted beat
        bb = b[idx]
        iv2 = np.diff(bb)
        ref2 = np.interp(bb[:-1], b[:-1], ref)
        r2 = iv2 / np.maximum(ref2, 1e-9)
        cleaned = np.zeros(len(b), dtype=bool)
        cleaned[np.where(~keep)[0]] = True
        drop = set()
        for m in range(1, len(iv2) - 1):
            if not (0.38 < r2[m] < 0.62) or not (0.8 < r2[m - 1] < 1.25) or not (0.8 < r2[m + 1] < 1.25):
                continue
            a, c = int(idx[m]), int(idx[m + 1])
            if not cleaned[max(0, a - 1):c + 2].any():
                continue                    # only where a roll was cleaned (an additive bar stays as tracked)
            if m in drop or m + 1 in drop or m - 1 in drop:
                continue
            drop.add(m if val(bb[m]) < val(bb[m + 1]) else m + 1)
        if drop:
            idx = np.array([k for t, k in enumerate(idx) if t not in drop])
    return b[idx]


WOBBLE = 0.08          # more than 8 % of Beat This!'s beats off the local beat length: track a beat through it


def wobble(beats):
    """Share of beat intervals more than 20 % off the local beat length (the median of the 17 around)."""
    iv = np.diff(np.asarray(beats, dtype=np.float64))
    if len(iv) < 4:
        return 0.0
    r = iv / np.maximum(_running_median(iv, 8), 1e-9)
    return float(np.mean((r < 0.8) | (r > 1.25)))


def _tracked(bl, cb, fps):
    """A tempo-continuous beat sequence through the beat activation: the same dynamic-programming tracker Mixxer
    runs on the spectral flux (at 100 frames per second), with the local tempo from the activation's periodicity
    over 8-second windows, held through stretches where the beat is weak (a drumless break)."""
    from . import beats as _beats
    from . import dsp as _dsp
    rate = 100.0
    n = int(len(bl) * rate / fps)
    tt = np.arange(n) / rate
    bl2 = np.interp(tt, np.arange(len(bl)) / fps, bl)
    act = 1.0 / (1.0 + np.exp(-np.clip(bl2, -30, 30)))
    g = 60.0 / float(np.median(np.diff(cb)))
    c, bpm = _beats.local_tempo(act, rate, g)
    if len(c) > 2:
        pk = _dsp.moving_max(act, int(0.35 * rate))
        strength = np.array([float(pk[max(0, int((x - 4.0) * rate)):int((x + 4.0) * rate)].mean()) for x in c])
        strong = strength >= 0.75 * float(np.percentile(strength, 75))
        if strong.any() and not strong.all():
            bpm = bpm.copy()
            bpm[~strong] = np.interp(c[~strong], c[strong], bpm[strong])
    per = 60.0 * rate / np.interp(tt, c, bpm) if len(c) else np.full(n, 60.0 * rate / g)
    fr = _beats.dp_beats(act, rate, per)
    b = _refine(fr, bl2) / rate
    ev = beat_activation(b, bl, fps)            # nothing before the first / after the last beat it heard
    heard = np.where(ev > -2.0)[0]
    return b[heard[0]:heard[-1] + 1] if len(heard) else b


def neural_result(beat_logits, down_logits, fps=NEURAL_FPS):
    """Beat This!'s logits -> its beats and bar lines as Mixxer uses them:
      raw_beats / raw_downbeats  its own 'minimal' post-processing (peaks above 0), between frames
      beats       its peaks with its two usual slips fixed (clean_peaks: a weak stray peak inside a beat dropped, a
                  gap of whole beats filled), as they are: Beat This! follows tempo changes and odd meters without
                  a tempo model, so its pulse changes (eighths in a 7/8 part) stay. When they still wobble (more
                  than 8 % of beats off the local beat length: a chaotic, polyrhythmic part) a beat is tracked
                  through its activation instead (_tracked), steady from beat to beat ('tracked': True).
      downbeats   bar lines over those beats from its downbeat activation (track_bars: meter changes allowed)
    All times in seconds."""
    bl = np.asarray(beat_logits, dtype=np.float64)
    dl = np.asarray(down_logits, dtype=np.float64)
    raw_b, raw_d = neural_beats(bl, dl, fps)
    out = {'raw_beats': raw_b, 'raw_downbeats': raw_d, 'beats': raw_b, 'downbeats': raw_d, 'tracked': False}
    if len(raw_b) < 8:
        return out
    b = clean_peaks(raw_b, bl, fps)
    if len(b) < 8:
        return out
    b = clean_eighths(b, bl, dl, fps)
    out['wobble'] = round(wobble(b), 4)
    if out['wobble'] > WOBBLE:
        tb = _tracked(bl, b, fps)
        if len(tb) >= 8:
            b = tb
            out['tracked'] = True
    downs = track_bars(beat_activation(b, dl, fps))
    out['beats'] = b
    out['downbeats'] = b[downs] if len(downs) else raw_d
    return out


# ====================================================================================== agreement
def _matches(ref, est, tol):
    i = j = h = 0
    while i < len(ref) and j < len(est):
        d = est[j] - ref[i]
        if d < -tol:
            j += 1
        elif d > tol:
            i += 1
        else:
            h += 1
            i += 1
            j += 1
    return h


def f_measure(ref, est, tol=TOL, overlap=True):
    """Beat-tracking F-measure (one-to-one matches within tol), over the time both sequences cover."""
    ref = np.sort(np.asarray(ref, dtype=np.float64))
    est = np.sort(np.asarray(est, dtype=np.float64))
    if overlap and len(ref) and len(est):
        lo, hi = max(ref[0], est[0]) - tol, min(ref[-1], est[-1]) + tol
        ref, est = ref[(ref >= lo) & (ref <= hi)], est[(est >= lo) & (est <= hi)]
    if not len(ref) or not len(est):
        return 0.0
    h = _matches(ref, est, tol)
    if not h:
        return 0.0
    p, r = h / float(len(est)), h / float(len(ref))
    return 2.0 * p * r / (p + r)


def doubled(bt):
    """Beats with one more in the middle of every interval (twice the tempo)."""
    bt = np.asarray(bt, dtype=np.float64)
    if len(bt) < 2:
        return bt.copy()
    out = np.empty(2 * len(bt) - 1)
    out[0::2] = bt
    out[1::2] = 0.5 * (bt[:-1] + bt[1:])
    return out


def relation(ref, est, tol=TOL):
    """How est's beats relate to ref's -> (name, F): 'same', 'double' (est twice as fast), 'half' (est half as
    fast) or 'none' when none of them reaches 0.5."""
    ref = np.asarray(ref, dtype=np.float64)
    f1 = f_measure(ref, est, tol)
    f2 = f_measure(doubled(ref), est, tol)
    fh = max(f_measure(ref[0::2], est, tol), f_measure(ref[1::2], est, tol)) if len(ref) > 3 else 0.0
    best = max((f1 + 1e-6, 'same', f1), (f2, 'double', f2), (fh, 'half', fh))
    return (best[1] if best[2] >= 0.5 else 'none'), float(best[2])


def downbeat_indices(beats, down_t, tol=None):
    """Indices of the beats nearest the downbeat times; a downbeat further than tol (default: 30 % of the local
    beat interval) from any beat is dropped."""
    b = np.asarray(beats, dtype=np.float64)
    d = np.asarray(down_t, dtype=np.float64)
    if len(b) < 2 or not len(d):
        return np.zeros(0, dtype=np.int64)
    j = np.clip(np.searchsorted(b, d), 0, len(b) - 1)
    jm = np.clip(j - 1, 0, len(b) - 1)
    pick = np.where(np.abs(b[jm] - d) <= np.abs(b[j] - d), jm, j)
    err = np.abs(b[pick] - d)
    iv = np.interp(d, 0.5 * (b[1:] + b[:-1]), np.diff(b))
    lim = 0.3 * iv if tol is None else np.minimum(float(tol), 0.45 * iv)
    return np.unique(pick[err <= lim]).astype(np.int64)


def bar_agreement(grid_down_t, other_down_t, tol=TOL):
    """How well two sets of bar lines agree: F-measure of the downbeats over the time both cover."""
    return f_measure(grid_down_t, other_down_t, tol)


def regularity(beats, down_t):
    """How settled a tracker's bars are: the share of bars as long (in beats) as the bar before."""
    idx = downbeat_indices(beats, down_t)
    c = np.diff(idx)
    if len(c) < 3:
        return 0.0
    return float(np.mean(c[1:] == c[:-1]))


def local_tempo_at(beats, times, half=4):
    """Tempo (BPM) of a beat sequence around each time: the median beat interval of the beats near it."""
    b = np.asarray(beats, dtype=np.float64)
    if len(b) < 3:
        return np.full(len(times), np.nan)
    iv = np.diff(b)
    sm = _running_median(iv, half)
    mids = 0.5 * (b[1:] + b[:-1])
    j = np.clip(np.searchsorted(mids, times), 0, len(sm) - 1)
    out = 60.0 / np.maximum(sm[j], 1e-6)
    out[(np.asarray(times) < b[0]) | (np.asarray(times) > b[-1])] = np.nan
    return out


def tempo_agreement(ref, est, tol=1.04):
    """Share of the song (sampled every second where both have beats) where the two trackers' local tempos agree
    within 4 %, in any octave."""
    ref = np.asarray(ref, dtype=np.float64)
    est = np.asarray(est, dtype=np.float64)
    if len(ref) < 3 or len(est) < 3:
        return 0.0
    t = np.arange(max(ref[0], est[0]), min(ref[-1], est[-1]), 1.0)
    if not len(t):
        return 0.0
    a, b = local_tempo_at(ref, t), local_tempo_at(est, t)
    ok = np.isfinite(a) & np.isfinite(b)
    if not ok.any():
        return 0.0
    r = np.abs(np.log2(b[ok] / a[ok]))
    d = np.minimum(r, np.abs(r - 1.0))
    return float(np.mean(d < math.log2(tol)))


def choose_neural(grid_beats, grid_down_t, cands):
    """Mix or drums stem: the Beat This! result that agrees best with Mixxer's own grid (its beats, its local tempo
    through the song in any octave, its bar lines) and has the more settled bars. A tie (within 0.02) goes to the
    drums stem. cands: {name: {'beats': [...], 'downbeats': [...]}} -> (name or None, {name: score})."""
    scores = {}
    for name, c in cands.items():
        b, d = np.asarray(c.get('beats') or [], float), np.asarray(c.get('downbeats') or [], float)
        if len(b) < 8 or len(d) < 2:
            continue
        _, fb = relation(grid_beats, b)
        ft = tempo_agreement(grid_beats, b)
        fd = bar_agreement(grid_down_t, d) if len(grid_down_t) > 1 else 0.0
        scores[name] = round(0.5 * fb + 0.5 * ft + 0.25 * fd + 0.5 * regularity(b, d), 4)
    if not scores:
        return None, scores
    best = max(scores, key=lambda k: scores[k])
    if 'drums' in scores and scores['drums'] >= scores[best] - 0.02:
        best = 'drums'
    return best, scores


# ====================================================================================== the neural vote
VOTE_STEP = 0.5          # s: the local tempos compared every half second
VOTE_TOL = 1.04          # tempos within 4 % agree
VOTE_SPAN = 4.0          # s: a disagreement this long or longer counts (shorter: where a tempo change falls)
VOTE_GAP = 1.0           # s: a shorter stretch of agreement inside one doesn't end it


def _fold(r):
    """An octave-folded tempo ratio's distance from 1 (in octaves: 140 vs 70 or 280 is 0)."""
    x = abs(math.log2(r)) % 1.0
    return min(x, 1.0 - x)


def neural_vote(own, cands, step=VOTE_STEP, tol=VOTE_TOL, min_span=VOTE_SPAN, default=None):
    """Beat This!'s two runs (cands: {'drums': {...}, 'mix': {...}} with beats and downbeats in seconds) against each
    other, with Mixxer's own tracker (own: its beat times) as the third opinion. `default`: the run for the whole
    song (choose_neural's pick: the one closer to Mixxer's own grid overall; else the one with the more settled bars,
    a tie within 0.05 going to the drums stem). Where the two runs hear different tempos for VOTE_SPAN seconds or
    more, the one Mixxer's own tracker agrees with (in any octave: it may count half or double) takes that stretch;
    when it agrees with neither (or both), the default keeps it and the stretch stays unresolved.
    -> dict(default, used ('drums', 'mix' or 'drums + mix'), pair_agree (the runs' beats F), pair_bars (their bar
    lines' F), spans [dict(t0, t1, bpm {name: median BPM}, winner, resolved)], confidence: 'high' (the runs agree
    on beats and bars and nowhere apart), 'medium' (they agree on most beats, or every stretch apart was resolved),
    'low')."""
    names = [n for n in ('drums', 'mix') if n in cands and len(cands[n].get('beats') or []) >= 8]
    if not names:
        return None
    b = {n: np.asarray(cands[n]['beats'], dtype=np.float64) for n in names}
    d = {n: np.asarray(cands[n].get('downbeats') or [], dtype=np.float64) for n in names}
    reg = {n: regularity(b[n], d[n]) for n in names}
    if len(names) == 1:
        return dict(default=names[0], used=names[0], pair_agree=None, pair_bars=None, spans=[],
                    regularity={k: round(v, 3) for k, v in reg.items()}, confidence='medium')
    A, B = names                                        # drums, mix
    if default not in names:
        default = A if reg[A] >= reg[B] - 0.05 else B
    _rel, fab = relation(b[A], b[B])
    fd = f_measure(d[A], d[B]) if len(d[A]) > 1 and len(d[B]) > 1 else 0.0
    own = np.asarray(own if own is not None else [], dtype=np.float64)
    t0 = max(b[A][0], b[B][0])
    t1 = min(b[A][-1], b[B][-1])
    spans = []
    if t1 - t0 > 2 * step:
        t = np.arange(t0, t1, step)
        ta, tb = local_tempo_at(b[A], t), local_tempo_at(b[B], t)
        to = local_tempo_at(own, t) if len(own) > 3 else np.full(len(t), np.nan)
        ok = np.isfinite(ta) & np.isfinite(tb)
        apart = ok & (np.abs(np.log2(np.where(ok, ta, 1.0) / np.where(ok, tb, 1.0))) >= math.log2(tol))
        runs, i = [], 0
        while i < len(t):                               # stretches apart (index runs)
            if not apart[i]:
                i += 1
                continue
            j = i
            while j + 1 < len(t) and apart[j + 1]:
                j += 1
            runs.append([i, j])
            i = j + 1
        merged = []
        for r in runs:                                  # a short stretch of agreement inside one doesn't end it
            if merged and (r[0] - merged[-1][1] - 1) * step < VOTE_GAP:
                merged[-1][1] = r[1]
            else:
                merged.append(r)
        runs = merged
        for i, j in runs:
            if t[j] - t[i] + step < min_span - 1e-9:
                continue
            sl = slice(i, j + 1)
            ma, mb = float(np.nanmedian(ta[sl])), float(np.nanmedian(tb[sl]))
            if abs(math.log2(ma / mb)) < math.log2(tol):
                continue                                # (apart only around a change both hear)
            mo = float(np.nanmedian(to[sl])) if np.isfinite(to[sl]).any() else float('nan')
            win, res = default, False
            if math.isfinite(mo) and mo > 0:
                ga, gb = _fold(mo / ma) < math.log2(tol), _fold(mo / mb) < math.log2(tol)
                if ga != gb:
                    win, res = (A if ga else B), True
            spans.append(dict(t0=round(float(t[i]), 3), t1=round(float(t[j] + step), 3),
                              bpm={A: round(ma, 1), B: round(mb, 1), 'own': round(mo, 1) if math.isfinite(mo) else None},
                              winner=win, resolved=res))
    if fab >= AGREE and fd >= AGREE and not spans:
        conf = 'high'
    elif fab >= AGREE or (spans and all(sp['resolved'] for sp in spans)):
        conf = 'medium'
    else:
        conf = 'low'
    used = default
    if any(sp['winner'] != default for sp in spans):
        used = '%s + %s' % (default, B if default == A else A)
    return dict(default=default, used=used, pair_agree=round(float(fab), 3), pair_bars=round(float(fd), 3),
                spans=spans, regularity={k: round(v, 3) for k, v in reg.items()}, confidence=conf)


def splice(cands, vote):
    """One neural result from the vote: the default run's beats, bar lines and downbeat logits, with the stretches
    another run won taken from that run (its beats inside, the default's outside, joined where they meet)."""
    base = dict(cands[vote['default']])
    take = [sp for sp in vote.get('spans') or [] if sp['winner'] != vote['default']]
    if not take:
        return base
    bt = np.asarray(base['beats'], dtype=np.float64)
    dn = np.asarray(base.get('downbeats') or [], dtype=np.float64)
    dl = base.get('down_logits')
    dl = np.array(dl, dtype=np.float64) if dl is not None else None
    for sp in take:
        o = cands[sp['winner']]
        ob = np.asarray(o['beats'], dtype=np.float64)
        od = np.asarray(o.get('downbeats') or [], dtype=np.float64)
        a, e = float(sp['t0']), float(sp['t1'])
        inside = ob[(ob >= a) & (ob < e)]
        if not len(inside):
            continue
        # where the two meet: the default's beats stop half a beat before the other's first inside beat and start
        # again half a beat after its last
        iv0 = float(np.median(np.diff(inside))) if len(inside) > 1 else 0.5
        lo, hi = inside[0] - 0.5 * iv0, inside[-1] + 0.5 * iv0
        bt = np.sort(np.concatenate([bt[(bt < lo) | (bt > hi)], inside]))
        dn = np.sort(np.concatenate([dn[(dn < lo) | (dn > hi)], od[(od >= inside[0] - 1e-6) &
                                                                  (od <= inside[-1] + 1e-6)]]))
        odl = o.get('down_logits')
        if dl is not None and odl is not None:
            odl = np.asarray(odl, dtype=np.float64)
            f0, f1 = max(0, int(lo * NEURAL_FPS)), min(len(dl), len(odl), int(hi * NEURAL_FPS) + 1)
            if f1 > f0:
                dl[f0:f1] = odl[f0:f1]
    out = dict(base, beats=bt.tolist(), downbeats=dn.tolist())
    if dl is not None:
        out['down_logits'] = dl
    return out


# ====================================================================================== bars
METERS = (2, 3, 4, 5, 6, 7, 8, 9)
# cost of a bar of each length (beats): 4 is the default, then 3; 2, 5, 6, 7 need some evidence; 8 and 9 (usually
# two bars with a downbeat the tracker barely marked) need a lot
METER_COST = {2: 2.5, 3: 0.6, 4: 0.0, 5: 1.5, 6: 1.5, 7: 1.5, 8: 5.0, 9: 5.0}


def beat_activation(beats, logits, fps=NEURAL_FPS, win=0.03):
    """The highest logit within +-win seconds of each beat."""
    x = np.asarray(logits, dtype=np.float64)
    n = len(x)
    w = max(1, int(round(win * fps)))
    out = np.full(len(beats), -12.0)
    for j, t in enumerate(beats):
        i = int(round(float(t) * fps))
        a, b = max(0, i - w), min(n, i + w + 1)
        if b > a:
            out[j] = float(x[a:b].max())
    return out


def track_bars(act, change=6.0, meters=METERS, cost=METER_COST, prior=None):
    """Bar lines over a beat sequence from a downbeat activation per beat (logits): the most likely sequence of
    bars (Viterbi over meter x beat-in-bar states). The evidence for a downbeat is the logit above the running
    median of the beats around it (so a stretch without any downbeat evidence, a break or a part where the neural
    tracker hears the beat elsewhere, keeps the bars going at 4 instead of stretching them); changing the number
    of beats per bar costs `change`, each bar costs METER_COST of its length, so a stray peak doesn't make an odd
    bar but a part in 7 or a lone 2/4 bar with clear downbeats does. prior: an extra score per beat for being a
    downbeat (Mixxer's own bar lines: where the network hears nothing, they stay). -> downbeat indices."""
    s = np.asarray(act, dtype=np.float64)
    n = len(s)
    if n == 0:
        return np.zeros(0, dtype=np.int64)
    ev = np.clip(s - _running_median(s, 8), -6.0, 9.0)
    if prior is not None and len(prior) == n:
        ev = ev + np.asarray(prior, dtype=np.float64)
    K = len(meters)
    V = []
    for k, m in enumerate(meters):        # the song may start anywhere in a bar (a pickup)
        v = np.full(m, -float(cost.get(m, 2.0)))
        v[0] += ev[0]
        V.append(v)
    back = np.zeros((n, K), dtype=np.int16)
    for i in range(1, n):
        ends = np.array([v[-1] for v in V])
        nv = []
        for k, m in enumerate(meters):
            cand = ends - change
            cand[k] = ends[k]
            j = int(np.argmax(cand))
            back[i, k] = j
            head = cand[j] - float(cost.get(m, 2.0)) + ev[i]
            nv.append(np.concatenate([[head], V[k][:-1]]))
        V = nv
    k = int(np.argmax([v.max() for v in V]))
    p = int(np.argmax(V[k]))
    downs = []
    for i in range(n - 1, -1, -1):
        if p == 0:
            downs.append(i)
            if i > 0:
                k = int(back[i, k])
                p = meters[k] - 1
        else:
            p -= 1
    return np.asarray(downs[::-1], dtype=np.int64)


def regular_downbeats(n_beats, beat0_index, bpb):
    """Bar lines of one time signature: every bpb beats through beat0_index."""
    bpb = max(1, int(bpb))
    first = int(beat0_index) % bpb
    return np.arange(first, int(n_beats), bpb, dtype=np.int64)


def clean_downbeats(downs, n_beats):
    """The usual slips of a downbeat tracker, fixed only where the bars around are settled: an extra downbeat (two
    short bars that add up to the bar length around them, one of them a single beat, become one bar), a misplaced
    one (3 + 5 beats between regular 4-beat bars become 4 + 4) and a missed one (a bar exactly twice the length of
    the bars on both sides is split in two). Real odd bars (a lone 2/4 or 6/4 bar) stay."""
    d = [int(x) for x in sorted(set(int(v) for v in downs)) if 0 <= int(x) < n_beats]
    if len(d) < 4:
        return np.asarray(d, dtype=np.int64)

    def typical(c, lo, hi):
        nb = [c[k] for k in range(lo, hi) if 0 <= k < len(c)]
        if len(nb) < 2:
            return None
        v = np.bincount(nb).argmax()
        return int(v) if sum(1 for x in nb if x == v) >= max(2, (len(nb) + 1) // 2) else None
    # extra downbeats
    i = 1
    while i < len(d) - 1:
        c = np.diff(d).tolist()
        a, b = c[i - 1], c[i]
        t = typical(c, i - 3, i - 1) or typical(c, i + 1, i + 3)
        if t and t >= 3 and min(a, b) == 1 and a + b == t:
            del d[i]
            continue
        i += 1
    # a misplaced downbeat: two bars that add up to two normal bars (3 + 5 in 4/4) become two normal bars
    c = np.diff(d).tolist()
    for k in range(2, len(c) - 3):
        t = c[k - 1]
        if t >= 2 and c[k] != t and c[k] + c[k + 1] == 2 * t and c[k - 2] == t and c[k + 2] == t and c[k + 3] == t:
            d[k + 1] = d[k] + t
            c = np.diff(d).tolist()
    # missed downbeats
    c = np.diff(d).tolist()
    out = [d[0]]
    for k in range(len(c)):
        before = [c[j] for j in (k - 2, k - 1) if 0 <= j < len(c)]
        after = [c[j] for j in (k + 1, k + 2) if 0 <= j < len(c)]
        t = before[-1] if before else (after[0] if after else None)
        if t and t >= 2 and c[k] == 2 * t and all(x == t for x in before + after) and before and after:
            out.append(d[k] + t)
        out.append(d[k + 1])
    return np.asarray(out, dtype=np.int64)


def grouping(iv):
    """Uneven beats grouped in eighth notes (2+2+3, 3+3+2 ...): the beats' lengths as whole eighths, or None when
    the beats are even."""
    iv = np.asarray(iv, dtype=np.float64)
    if len(iv) < 2 or iv.min() <= 0:
        return None
    if iv.max() < 1.3 * iv.min():
        return None
    unit = iv.min() / 2.0
    u = iv / unit
    r = np.round(u)
    # additive meters only: beats of two and three eighths (a beat twice as long as another is two beats)
    if np.all(np.abs(u - r) < 0.2) and np.all((r >= 2) & (r <= 3)):
        return [int(x) for x in r]
    return None


def bar_table(beats, downs):
    """One row per complete bar (between two downbeats): first beat index, beats, start, length (s), eighth-note
    grouping (None when the beats are even), pulses (beats, or eighths when grouped)."""
    b = np.asarray(beats, dtype=np.float64)
    rows = []
    for k in range(len(downs) - 1):
        i0, i1 = int(downs[k]), int(downs[k + 1])
        if i1 <= i0 or i1 >= len(b) + 1:
            continue
        iv = np.diff(b[i0:i1 + 1])
        g = grouping(iv) if i1 - i0 <= 6 else None
        rows.append({'i0': i0, 'i1': i1, 'beats': i1 - i0, 'start': float(b[i0]), 'dur': float(b[i1] - b[i0]),
                     'group': g, 'pulses': int(sum(g)) if g else i1 - i0})
    return rows


# ====================================================================================== segments
def _meter_key(row):
    return ('g', tuple(row['group'])) if row['group'] else ('n', row['beats'])


def _segment_block(x, w, beta):
    """Optimal piecewise-constant fit of x (weights w) with a cost of beta per segment -> [(start, end)]."""
    n = len(x)
    if n == 0:
        return []
    S0 = np.concatenate([[0.0], np.cumsum(w)])
    S1 = np.concatenate([[0.0], np.cumsum(w * x)])
    S2 = np.concatenate([[0.0], np.cumsum(w * x * x)])
    F = np.zeros(n + 1)
    back = np.zeros(n + 1, dtype=np.int64)
    for j in range(1, n + 1):
        i = np.arange(0, j)
        s0 = S0[j] - S0[i]
        s1 = S1[j] - S1[i]
        cost = (S2[j] - S2[i]) - s1 * s1 / np.maximum(s0, 1e-12)
        tot = F[i] + np.maximum(cost, 0.0) + beta
        k = int(np.argmin(tot))
        F[j], back[j] = tot[k], k
    segs = []
    j = n
    while j > 0:
        segs.append((int(back[j]), j))
        j = int(back[j])
    return segs[::-1]


def snap_bpm(q):
    """A clean tempo when the measured one is close: a whole BPM within about 0.25 %, else a half within 0.15 %,
    else two decimals."""
    q = float(q)
    r = round(q)
    if abs(q - r) <= max(0.05, 0.0025 * q):
        return float(r)
    h = round(q * 2.0) / 2.0
    if abs(q - h) <= max(0.03, 0.0015 * q):
        return float(h)
    return round(q, 2)


def _running_median(x, half):
    x = np.asarray(x, dtype=np.float64)
    if len(x) == 0 or half <= 0:
        return x.copy()
    pad = np.concatenate([np.full(half, x[0]), x, np.full(half, x[-1])])
    return np.median(np.lib.stride_tricks.sliding_window_view(pad, 2 * half + 1), axis=1)


MERGE = 1.04            # neighbours closer than 4 % in tempo (same time signature) are one tempo


def find_segments(beats, downs, jitter=0.012, beta=40.0, conf=None):
    """Tempo / time-signature segments of a beat grid with bar lines. The beat intervals are smoothed (a running
    median over five beats), each bar gets the tempo of its smoothed beats, then an optimal piecewise-constant fit
    (a cost of beta per change) cuts the song where the tempo really moves; a change of time signature always cuts.
    A segment is at least one bar; a one-bar blip within 8 % of a neighbour joins it (a fill), and neighbours
    within 4 % are one tempo (drift, not a change). conf: optional 0..1 per beat (how clearly the tracker heard
    it): weak bars count less. -> (bar rows, segments: bar0, bar1, key, rate (pulses per minute), dur, ...)."""
    rows = bar_table(beats, downs)
    if not rows:
        return rows, []
    b = np.asarray(beats, dtype=np.float64)
    iv = np.diff(b)
    sm = 60.0 / np.maximum(_running_median(iv, 2), 1e-6) if len(iv) else np.zeros(0)
    dur = np.array([r['dur'] for r in rows])
    pulses = np.array([r['pulses'] for r in rows], dtype=np.float64)
    rate = np.zeros(len(rows))
    for k, r in enumerate(rows):
        if r['group'] or r['i1'] - r['i0'] < 2:
            rate[k] = 60.0 * r['pulses'] / max(r['dur'], 1e-6)
        else:
            rate[k] = float(np.mean(sm[r['i0']:r['i1']]))
    x = np.log2(np.maximum(rate, 1e-6))
    sig2 = 2.0 * jitter * jitter / np.maximum(dur, 1e-3) ** 2 / (math.log(2.0) ** 2) + 0.006 ** 2
    w = 1.0 / sig2
    if conf is not None and len(conf) == len(b):
        cf = np.array([float(np.mean(conf[r['i0']:r['i1'] + 1])) for r in rows])
        w = w * np.clip(cf, 0.05, 1.0)
    keys = [_meter_key(r) for r in rows]
    segs = []
    k = 0
    while k < len(rows):
        e = k
        while e + 1 < len(rows) and keys[e + 1] == keys[k]:
            e += 1
        for a, bb in _segment_block(x[k:e + 1], w[k:e + 1], beta):
            segs.append([k + a, k + bb])
        k = e + 1

    def mean_x(a, bb):
        return float(np.average(x[a:bb], weights=w[a:bb] * dur[a:bb]))
    # one-bar blips (a fill, a fermata) join the closer neighbour of the same meter within 8 %;
    # then neighbours of the same meter within 4 % are one tempo (closest pair first)
    for lim, only_one in ((math.log2(1.08), True), (math.log2(MERGE), False)):
        while len(segs) > 1:
            best = None
            for i in range(len(segs) - 1):
                (a0, b0), (a1, b1) = segs[i], segs[i + 1]
                if keys[a0] != keys[a1]:
                    continue
                if only_one and (b0 - a0 != 1 and b1 - a1 != 1):
                    continue
                d = abs(mean_x(a0, b0) - mean_x(a1, b1))
                if d < lim and (best is None or d < best[1]):
                    best = (i, d)
            if best is None:
                break
            i = best[0]
            segs[i] = [segs[i][0], segs[i + 1][1]]
            del segs[i + 1]
    out = []
    for a, bb in segs:
        r_ = 60.0 * float(pulses[a:bb].sum()) / max(float(dur[a:bb].sum()), 1e-6)
        out.append({'bar0': a, 'bar1': bb, 'key': keys[a], 'rate': float(r_), 'dur': float(dur[a:bb].sum()),
                    'bar_dur': float(dur[a:bb].mean()),
                    'group': rows[a]['group'], 'beats': rows[a]['beats'], 'pulses': rows[a]['pulses'],
                    'even': all(rows[q]['beats'] % 2 == 0 and not rows[q]['group'] for q in range(a, bb))})
    return rows, out


def assign_meters(segs):
    """Each segment's time signature and quarter-note tempo. Grouped beats count eighths (2+2+3 = 7/8); an odd
    pulse of 5+ that runs much faster than the parts around it (or above 190 per minute in a song of one meter)
    is eighth notes; anything else counts its beats as quarters."""
    for s in segs:
        if s['group']:
            s['num'], s['den'] = int(sum(s['group'])), 8
        else:
            s['num'], s['den'] = int(s['beats']), 4
        s['q'] = s['rate'] * 4.0 / s['den'] if s['group'] is None else s['rate'] / 2.0
    for i, s in enumerate(segs):
        if s['group'] or s['beats'] not in SIG_EIGHTHS:
            continue
        others = [o for o in segs if o is not s and o['den'] == 4 and not (o['beats'] in SIG_EIGHTHS)]
        if others:
            ref = 2.0 ** float(np.average([math.log2(o['q']) for o in others], weights=[o['dur'] for o in others]))
            fast = s['rate'] >= 1.6 * ref
        else:
            fast = s['rate'] >= 190.0
        if fast:
            s['den'] = 8
            s['q'] = s['rate'] / 2.0
    return segs


def fix_octaves(segs):
    """Half / double-time slips per segment, toward the segments next to it (the longer one first). A tracker's slip
    shows as an exact octave:
      - the same bar with twice the beats (8 beats in a bar as long as the 4-beat bars next to it: blast beats
        tracked as eighths): the beats are thinned to every other one; half the beats: doubled
      - a whole part at twice the tempo of its neighbour (within 6 %) that would be an implausible 200+ BPM: thinned
        (and pairs of its bars joined when its bars were halved too); at half, under 60 BPM: doubled (bars split)
    A real tempo change (say 92 to 150) is left alone. Sets 'factor' (1, 2 or 0.5), 'bars' ('merge' / 'split' /
    None) and the fixed 'q'."""
    lim = math.log2(1.06)
    for s in segs:
        s.setdefault('factor', 1.0)
        s['q0'] = s['q']
    if len(segs) < 2:
        return segs
    for i, s in enumerate(segs):
        if s.get('locked') or s['group']:
            continue
        nbs = sorted([segs[j] for j in (i - 1, i + 1) if 0 <= j < len(segs)], key=lambda n: -n['dur'])
        fix = None
        for n in nbs:
            if n['group']:
                continue
            same_bar = abs(math.log2(max(s['bar_dur'], 1e-6) / max(n['bar_dur'], 1e-6))) < lim
            r = s['q0'] / n['q0']
            if s['even'] and s['beats'] == 2 * n['beats'] and same_bar:
                fix = (0.5, None)
            elif 2 * s['beats'] == n['beats'] and same_bar:
                fix = (2.0, None)
            elif s['even'] and s['q0'] >= 200.0 and abs(math.log2(r / 2.0)) < lim:
                fix = (0.5, 'merge' if s['beats'] == n['beats'] else None)
            elif s['q0'] <= 60.0 and abs(math.log2(r * 2.0)) < lim:
                fix = (2.0, 'split' if s['beats'] == n['beats'] else None)
            if fix:
                break
        if fix:
            s['factor'], s['bars'] = fix
            s['q'] = s['q0'] * fix[0]
            if fix[0] == 0.5 and fix[1] is None:
                s['num'] = s['beats'] // 2
            elif fix[0] == 2.0 and fix[1] is None:
                s['num'] = s['beats'] * 2
    return segs


# ====================================================================================== the grid after fixes / edits
def _locked_pulses(t0, t_end, period):
    n = int(math.floor((t_end - t0) / period - 0.35)) + 1
    return t0 + period * np.arange(max(1, n))


def realize(beats, downs, plan):
    """Beats and bar lines after per-segment changes. plan: [{'d0': index into downs of the segment's first bar
    line, 'factor': 1 | 2 | 0.5, 'bars': 'merge' | 'split' | None, 'lock': BPM or None, 'num', 'den',
    'rebar': bool}] in order; the first segment also takes the beats before the first bar line, the last one the
    beats after the last. -> (beats, downs, starts): starts = index (into the new downs) of each segment's first
    bar line."""
    b = np.asarray(beats, dtype=np.float64)
    downs = np.asarray(downs, dtype=np.int64)
    nb, nd = len(b), len(downs)
    out_b, out_d, firsts = [], [], []
    for si, p in enumerate(plan):
        d0 = int(p['d0'])
        d1 = int(plan[si + 1]['d0']) if si + 1 < len(plan) else nd
        i_first = int(downs[d0]) if d0 < nd else nb
        i0 = 0 if si == 0 else i_first
        i1 = int(downs[d1]) if d1 < nd else nb
        seg = b[i0:i1]
        rel = [int(x) - i0 for x in downs[d0:d1]]
        first = i_first - i0
        nxt = float(b[i1]) if i1 < nb else None
        f = float(p.get('factor', 1.0) or 1.0)
        num = int(p.get('num') or (rel[1] - rel[0] if len(rel) > 1 else 4))
        rebar = bool(p.get('rebar'))
        if p.get('lock'):
            per = 60.0 / float(p['lock']) * 4.0 / float(p.get('den') or 4)
            t0 = float(b[i_first]) if i_first < nb else (float(seg[0]) if len(seg) else 0.0)
            if nxt is not None:
                t_end = nxt
            else:
                t_end = float(b[-1]) + (float(b[-1] - b[-2]) if nb > 1 else per)
            fwd = _locked_pulses(t0, t_end, per)
            back = np.zeros(0)
            if si == 0 and first > 0 and len(seg):
                k = int(math.floor((t0 - float(seg[0])) / per + 0.35))
                back = t0 - per * np.arange(k, 0, -1, dtype=np.float64)
            new = np.concatenate([back, fwd])
            nfirst = len(back)
            rebar = True
        elif f == 0.5:
            keep = np.arange(first % 2, len(seg), 2)
            new = seg[keep]
            pos = {int(o): j for j, o in enumerate(keep)}
            sel = rel[0::2] if p.get('bars') == 'merge' else rel
            bars = [pos[x] for x in sel if x in pos]
            nfirst = pos.get(first, 0)
        elif f == 2.0:
            new = doubled(seg)
            if nxt is not None and len(seg):
                new = np.concatenate([new, [0.5 * (seg[-1] + nxt)]])
            bars = [2 * x for x in rel]
            nfirst = 2 * first
            if p.get('bars') == 'split' and bars:
                ext = bars + [len(new)]
                mids = [(ext[k] + ext[k + 1]) // 2 for k in range(len(bars)) if ext[k + 1] - ext[k] >= 2]
                bars = sorted(set(bars + mids))
        else:
            new = seg
            bars = list(rel)
            nfirst = first
        if rebar:
            bars = list(range(nfirst, len(new), num))
            if si == 0:
                bars = list(range(nfirst - num, -1, -num))[::-1] + bars
        base = len(out_b)
        out_b.extend(float(t) for t in new)
        out_d.extend(base + int(x) for x in bars if 0 <= x < len(new))
        firsts.append(base + nfirst)
    bt = np.asarray(out_b, dtype=np.float64)
    dn = np.asarray(sorted(set(out_d)), dtype=np.int64)
    fi = np.asarray(firsts, dtype=np.int64)
    if len(bt) > 1:                    # strictly increasing beats
        ok = np.concatenate([[True], np.diff(bt) > 1e-4])
        if not ok.all():
            remap = np.cumsum(ok) - 1
            bt, dn, fi = bt[ok], np.unique(remap[dn]), remap[np.minimum(fi, len(remap) - 1)]
    starts = [0] + [int(np.searchsorted(dn, x)) for x in fi[1:]]
    return bt, dn, starts


# ====================================================================================== bar positions
def bar_positions(n_beats, downs, beat0_index=None):
    """Continuous bar count at each beat: 0 at bar 1's downbeat (beat0_index; the first bar line by default),
    +1 per bar, linear in beats within a bar; before the first / after the last bar line at that bar's length."""
    n = int(n_beats)
    d = np.asarray(downs, dtype=np.int64)
    i = np.arange(n, dtype=np.float64)
    if n == 0:
        return i
    if len(d) == 0:
        b0 = int(beat0_index or 0)
        return (i - b0) / 4.0
    j0 = 0
    if beat0_index is not None:
        hit = np.where(d == int(beat0_index))[0]
        j0 = int(hit[0]) if len(hit) else int(np.searchsorted(d, int(beat0_index)))
    k = np.searchsorted(d, np.arange(n), side='right') - 1
    pos = np.zeros(n)
    c0 = float(d[1] - d[0]) if len(d) > 1 else 4.0
    cl = float(d[-1] - d[-2]) if len(d) > 1 else c0
    inside = (k >= 0) & (k < len(d) - 1)
    ki = k[inside]
    pos[inside] = (ki - j0) + (i[inside] - d[ki]) / (d[ki + 1] - d[ki])
    pre = k < 0
    pos[pre] = -j0 + (i[pre] - d[0]) / c0
    post = k >= len(d) - 1
    pos[post] = (len(d) - 1 - j0) + (i[post] - d[-1]) / cl
    return pos


def at_times(t, bt, vals):
    """vals (one per beat) at times t: linear between beats, continued at the first / last interval's slope."""
    bt = np.asarray(bt, dtype=np.float64)
    vals = np.asarray(vals, dtype=np.float64)
    t = np.asarray(t, dtype=np.float64)
    if len(bt) < 2:
        return np.zeros_like(t) + (vals[0] if len(vals) else 0.0)
    out = np.interp(t, bt, vals)
    s0 = (vals[1] - vals[0]) / max(bt[1] - bt[0], 1e-9)
    s1 = (vals[-1] - vals[-2]) / max(bt[-1] - bt[-2], 1e-9)
    out = np.where(t < bt[0], vals[0] + (t - bt[0]) * s0, out)
    out = np.where(t > bt[-1], vals[-1] + (t - bt[-1]) * s1, out)
    return out


def times_at(v, bt, vals):
    """Inverse of at_times for an increasing vals: the time where the count reaches v."""
    bt = np.asarray(bt, dtype=np.float64)
    vals = np.asarray(vals, dtype=np.float64)
    v = np.asarray(v, dtype=np.float64)
    if len(bt) < 2:
        return np.zeros_like(v)
    out = np.interp(v, vals, bt)
    s0 = (bt[1] - bt[0]) / max(vals[1] - vals[0], 1e-9)
    s1 = (bt[-1] - bt[-2]) / max(vals[-1] - vals[-2], 1e-9)
    out = np.where(v < vals[0], bt[0] + (v - vals[0]) * s0, out)
    out = np.where(v > vals[-1], bt[-1] + (v - vals[-1]) * s1, out)
    return out


# ====================================================================================== the map
def segment_table(beats, downs, plan, beat0_index, source='detected'):
    """The tempo map as stored: one entry per segment of a realized grid: start (s), bar (1 = bar 1), bpm (quarter
    notes, clean when close), num / den, beats (per bar in the grid), factor, locked, source (+ group, edited)."""
    b = np.asarray(beats, dtype=np.float64)
    d = np.asarray(downs, dtype=np.int64)
    j0 = int(np.searchsorted(d, int(beat0_index))) if len(d) else 0
    out = []
    for si, s in enumerate(plan):
        k = int(s['d0'])
        t = float(b[d[k]]) if k < len(d) else (float(b[-1]) if len(b) else 0.0)
        nbeats = int(d[k + 1] - d[k]) if k + 1 < len(d) else int(s.get('num') or 4)
        e = {'start': round(t, 4), 'bar': k - j0 + 1, 'bpm': float(snap_bpm(s['q'])), 'num': int(s['num']),
             'den': int(s['den']), 'beats': nbeats, 'factor': float(s.get('factor', 1.0)),
             'locked': bool(s.get('lock')), 'source': s.get('source', source)}
        if s.get('group'):
            e['group'] = list(s['group'])
        if s.get('edited'):
            e['edited'] = True
        out.append(e)
    return out


def build(beats, downs, beat0_index=0, octave_fix=True, jitter=0.012, beta=40.0, conf=None):
    """Tempo map of a beat grid with bar lines (before any edits) -> plan (one dict per segment: d0 = index into
    downs of its first bar line, num, den, q (quarter BPM), factor, group, pulses, dur, even)."""
    b = np.asarray(beats, dtype=np.float64)
    d = np.asarray(downs, dtype=np.int64)
    rows, segs = find_segments(b, d, jitter=jitter, beta=beta, conf=conf)
    if not segs:
        q = 60.0 / float(np.median(np.diff(b))) if len(b) > 1 else 120.0
        return [{'d0': 0, 'num': 4, 'den': 4, 'q': q, 'rate': q, 'factor': 1.0, 'group': None, 'pulses': 4,
                 'beats': 4, 'dur': 0.0, 'even': True}]
    assign_meters(segs)
    if octave_fix:
        fix_octaves(segs)
    # neighbours that now share a tempo and a time signature are one segment
    merged = [segs[0]]
    for s in segs[1:]:
        m = merged[-1]
        if (s['num'], s['den'], s.get('group')) == (m['num'], m['den'], m.get('group')) and \
                s.get('factor', 1.0) == m.get('factor', 1.0) and snap_bpm(s['q']) == snap_bpm(m['q']):
            tot = m['dur'] + s['dur']
            m['q'] = 2.0 ** ((math.log2(m['q']) * m['dur'] + math.log2(s['q']) * s['dur']) / max(tot, 1e-9))
            m['q0'] = m['q'] / m.get('factor', 1.0)
            m['dur'] = tot
            m['bar1'] = s['bar1']
            m['even'] = m['even'] and s['even']
        else:
            merged.append(s)
    plan = []
    for s in merged:
        r = rows[s['bar0']]
        d0 = int(np.searchsorted(d, r['i0']))
        plan.append(dict(s, d0=d0))
    plan[0]['d0'] = 0
    return plan


def _q_after(beats, downs, plan):
    """Quarter-note tempo of every segment of a realized grid: a least-squares line through its beats (from its
    first bar line to the next segment's), in quarter notes (eighths in x/8 count half, 2+2+3 beats their
    eighths)."""
    b = np.asarray(beats, dtype=np.float64)
    d = np.asarray(downs, dtype=np.int64)
    for si, p in enumerate(plan):
        if p.get('lock'):
            p['q'] = float(p['lock'])
            continue
        k0 = int(p['d0'])
        if k0 >= len(d):
            continue
        i0 = int(d[k0])
        i1 = int(d[int(plan[si + 1]['d0'])]) if si + 1 < len(plan) and int(plan[si + 1]['d0']) < len(d) \
            else len(b) - 1
        if i1 - i0 < 2:
            continue
        seg = b[i0:i1 + 1]
        if p.get('group'):
            g = list(p['group'])
            u = np.array([g[j % len(g)] / 2.0 for j in range(len(seg) - 1)])
        else:
            u = np.full(len(seg) - 1, 4.0 / float(p.get('den') or 4))
        Q = np.concatenate([[0.0], np.cumsum(u)])             # quarter notes from the segment's first bar line
        Qc = Q - Q.mean()
        slope = float((Qc * (seg - seg.mean())).sum() / max((Qc * Qc).sum(), 1e-12))   # seconds per quarter
        if slope > 0:
            p['q'] = 60.0 / slope
    return plan


SCALES = (0.25, 0.5, 1.0, 2.0, 4.0)        # x2 / /2 on the whole song: as far as it goes each way


def scale_of(edits):
    """The whole song's x2 / /2 in the user's tempo edits ({'op': 'scale', 'f': 2 or 0.5}, v21): their product,
    1.0 when there are none."""
    s = 1.0
    for e in edits or []:
        if isinstance(e, dict) and e.get('op') == 'scale':
            s *= float(e.get('f') or 1.0)
    return min(SCALES, key=lambda v: abs(math.log2(v) - math.log2(max(s, 1e-6))))


def scaled(beats, k0, scale):
    """Beats at `scale` (a power of two) times their tempo, exactly (x2 / /2 on the whole song outside a tempo map):
    x2 puts one more beat in the middle of every interval, /2 keeps every other beat, the one at index k0 (bar 1's)
    among them. -> (beats, the index k0's beat has now)."""
    b = np.asarray(beats, dtype=np.float64)
    k = int(k0)
    s = float(scale or 1.0)
    while s > 1.5 and len(b) >= 2:
        b, k, s = doubled(b), 2 * k, s / 2.0
    while s < 0.75 and len(b) >= 4:
        b, k, s = b[k % 2::2], k // 2, s * 2.0
    return b, k


def _bpm_edit(p, v):
    """A part's tempo set to v (the 'bpm' edit): about x2 / /2 of its tempo now doubles / thins its beats (back to
    the beats as detected when that undoes an earlier one), anything else is a steady grid at exactly v from its
    first bar line."""
    cur = float(p.get('lock') or p.get('q') or v)
    r = v / max(cur, 1e-6)
    f0 = float(p.get('factor', 1.0))
    f = None
    if 1.85 <= r <= 2.15 and not p.get('lock') and f0 < 2.0:
        f = f0 * 2.0
    elif 0.465 <= r <= 0.54 and not p.get('lock') and f0 > 0.5:
        f = f0 * 0.5
    if f is None:
        p['lock'] = v
        p['q'] = v
    elif f == 1.0:                       # back to the beats as detected
        p['factor'], p['bars'], p['num'] = 1.0, None, int(p.get('beats') or p['num'])
        p['q'] = p.get('q0', cur * r)
    else:                                # the tempo doubles / halves, the time signature stays
        p['factor'], p['bars'] = f, ('split' if f == 2.0 else 'merge')
        p['q'] = cur * (2.0 if f > f0 else 0.5)


def edit_plan(plan, edits, beats, downs):
    """The user's segment edits on top of the detected plan, in the order they were made. Each edit names its
    segment by the time of its first bar line ('at', seconds) and is matched to the nearest segment start:
      {'op': 'bpm', 'bpm': v}       about x2 / /2 of the current tempo: double / thin the beats; else a steady
                                    grid at exactly v from the segment's first bar line (until the next segment)
      {'op': 'sig', 'num', 'den'}   bar lines every num beats from the segment's first one
      {'op': 'delete'}              the segment joins the one before (the first one: the one after)
      {'op': 'split'}               a new segment from the bar line nearest 'at' (same tempo and signature)
      {'op': 'scale', 'f': 2 | 0.5} x2 / /2 on the whole song (v21): skipped here; resolve applies them to the grid
                                    the edits make (scale_realized), and reads the 'bpm' edits made after one at the
                                    tempo they had then
    -> (plan, notes): notes = edits that matched no segment."""
    b = np.asarray(beats, dtype=np.float64)
    d = np.asarray(downs, dtype=np.int64)
    plan = [dict(p) for p in plan]
    missed = []

    def start_t(p):
        k = int(p['d0'])
        return float(b[d[k]]) if k < len(d) else float('inf')

    for e in edits or []:
        at = float(e.get('at', 0.0))
        op = e.get('op')
        if op == 'scale':
            continue
        if op == 'split':
            if not len(d):
                continue
            k = int(np.argmin(np.abs(b[d] - at)))
            if any(int(p['d0']) == k for p in plan):
                continue
            idx = max(i for i, p in enumerate(plan) if int(p['d0']) <= k) if any(
                int(p['d0']) <= k for p in plan) else 0
            new = dict(plan[idx], d0=k, edited=True)
            plan.insert(idx + 1, new)
            continue
        starts = [start_t(p) for p in plan]
        i = int(np.argmin([abs(s - at) for s in starts]))
        bar_len = 2.5
        if len(d) > 1:
            k = int(plan[i]['d0'])
            if k + 1 < len(d):
                bar_len = float(b[d[k + 1]] - b[d[k]])
        if abs(starts[i] - at) > max(0.6 * bar_len, 0.25) and not (i == 0 and at <= starts[0] + 0.6 * bar_len):
            missed.append(e)
            continue
        p = plan[i]
        if op == 'delete':
            if len(plan) == 1:
                continue
            if i == 0:
                nxt = plan[1]
                plan[1] = dict(nxt, d0=0, edited=True)
                del plan[0]
            else:
                del plan[i]
                plan[i - 1]['edited'] = True
        elif op == 'sig':
            n, dd = int(e['num']), int(e['den'])
            pulse_den = int(p.get('den') or 4) if not p.get('group') else 4
            f = float(p.get('factor', 1.0)) * (dd / float(pulse_den) if dd in (4, 8) and pulse_den in (4, 8) else 1.0)
            if f in (0.5, 1.0, 2.0):
                p['factor'] = f
            p['num'], p['den'] = n, dd
            p['group'] = None
            p['rebar'] = True
            p['edited'] = True
        elif op == 'bpm':
            _bpm_edit(p, float(e['bpm']))
            p['edited'] = True
    plan[0]['d0'] = 0
    return plan, missed


def unscaled_edits(edits):
    """The user's edits without the whole song's x2 / /2 ('scale'), each 'bpm' edit at the tempo it means before
    them (a part typed at 280 after x2 is 140 under it), for edit_plan."""
    out, s = [], 1.0
    for e in edits or []:
        if not isinstance(e, dict):
            continue
        if e.get('op') == 'scale':
            s *= float(e.get('f') or 1.0)
            continue
        if e.get('op') == 'bpm' and s != 1.0:
            e = dict(e, bpm=float(e['bpm']) / s)
        out.append(e)
    return out


def scale_realized(beats, downs, plan, scale):
    """x2 / /2 on the whole song in a tempo map (v21): the grid the parts and their edits make, doubled (a beat in
    the middle of every two, each bar split in two) or thinned (every other beat from each part's first bar line, two
    bars made one) part by part, exactly, whatever each part is (as found, x2 or /2 by the octave fix or by you, a
    tempo you typed). -> (beats, downs, plan: d0 into the new downs, each part's tempo (q, a typed one's lock) times
    the same)."""
    s = float(scale or 1.0)
    b, d = np.asarray(beats, dtype=np.float64), np.asarray(downs, dtype=np.int64)
    out = [dict(p) for p in plan]
    while (s > 1.5 or s < 0.75) and len(b) >= 4 and out:
        f = 2.0 if s > 1.5 else 0.5
        step = [dict(p, factor=f, bars='split' if f == 2.0 else 'merge', lock=None, rebar=False) for p in out]
        b, d, starts = realize(b, d, step)
        for p, st in zip(out, starts):
            p['d0'] = int(st)
            for k in ('lock', 'q'):              # (exactly: measured again, a 2+2+3 part's eighths would miscount)
                if p.get(k):
                    p[k] = float(p[k]) * f
        out = [p for i, p in enumerate(out) if i == 0 or p['d0'] > out[i - 1]['d0']]
        out[0]['d0'] = 0
        s /= f
    return b, d, out


def apply_plan(beats, downs, plan):
    """Realize a plan -> (beats, downs, plan with d0 re-indexed into the new downs and q measured)."""
    nb, nd, starts = realize(beats, downs, plan)
    out = []
    for p, s in zip(plan, starts):
        q = dict(p, d0=int(s))
        q.pop('rebar', None)
        out.append(q)
    out = [p for i, p in enumerate(out) if i == 0 or p['d0'] > out[i - 1]['d0']]
    out[0]['d0'] = 0
    _q_after(nb, nd, out)
    return nb, nd, out


# ====================================================================================== MIDI tempo maps
def _vlq(buf, i):
    v = 0
    while True:
        c = buf[i]
        i += 1
        v = (v << 7) | (c & 0x7F)
        if not c & 0x80:
            return v, i


def read_midi(src):
    """Tempo (FF 51) and time-signature (FF 58) events of a Standard MIDI File (format 0 or 1, ticks per quarter)
    -> {'ppq', 'tempos': [(tick, microseconds per quarter)], 'sigs': [(tick, num, den)], 'end': last tick}."""
    data = open(src, 'rb').read() if isinstance(src, str) else bytes(src)
    if data[:4] != b'MThd':
        raise ValueError('not a MIDI file')
    hl = struct.unpack('>I', data[4:8])[0]
    fmt, ntrk, div = struct.unpack('>HHH', data[8:14])
    if div & 0x8000:
        raise ValueError('this MIDI file counts SMPTE frames, not beats (no tempo map in it)')
    pos = 8 + hl
    tempos, sigs, end = [], [], 0
    for _ in range(ntrk):
        while pos + 8 <= len(data) and data[pos:pos + 4] != b'MTrk':
            ln = struct.unpack('>I', data[pos + 4:pos + 8])[0]
            pos += 8 + ln
        if pos + 8 > len(data):
            break
        ln = struct.unpack('>I', data[pos + 4:pos + 8])[0]
        trk = data[pos + 8:pos + 8 + ln]
        pos += 8 + ln
        tick, i, status = 0, 0, 0
        while i < len(trk):
            delta, i = _vlq(trk, i)
            tick += delta
            if i >= len(trk):
                break
            c = trk[i]
            if c == 0xFF:
                typ = trk[i + 1]
                n, j = _vlq(trk, i + 2)
                pl = trk[j:j + n]
                i = j + n
                if typ == 0x51 and n == 3:
                    tempos.append((tick, int.from_bytes(pl, 'big')))
                elif typ == 0x58 and n >= 2:
                    sigs.append((tick, int(pl[0]), 2 ** int(pl[1])))
                elif typ == 0x2F:
                    break
            elif c in (0xF0, 0xF7):
                n, j = _vlq(trk, i + 1)
                i = j + n
            else:
                if c & 0x80:
                    status = c
                    i += 1
                i += 1 if (status & 0xF0) in (0xC0, 0xD0) else 2
        end = max(end, tick)
    tempos = sorted(set(tempos), key=lambda x: x[0])
    sigs = sorted(set(sigs), key=lambda x: x[0])
    return {'ppq': int(div), 'format': int(fmt), 'tempos': tempos, 'sigs': sigs, 'end': int(end)}


def _tick_seconds(tempos, ppq):
    """tick -> seconds from tick 0 under a tempo list (120 BPM until the first event)."""
    ev = [(0, 500000)] + [(int(t), int(u)) for t, u in tempos if int(t) > 0]
    if tempos and int(tempos[0][0]) == 0:
        ev[0] = (0, int(tempos[0][1]))
    ev = [e for i, e in enumerate(ev) if i == 0 or e[0] > ev[i - 1][0] or True]
    ticks = np.array([e[0] for e in ev], dtype=np.float64)
    us = np.array([e[1] for e in ev], dtype=np.float64)
    secs = np.concatenate([[0.0], np.cumsum(np.diff(ticks) * us[:-1] / 1e6 / ppq)])

    def f(t):
        t = np.asarray(t, dtype=np.float64)
        k = np.clip(np.searchsorted(ticks, t, side='right') - 1, 0, len(ticks) - 1)
        return secs[k] + (t - ticks[k]) * us[k] / 1e6 / ppq
    return f, ev


def midi_grid(m, t0, t_end, t_start=0.0):
    """The beats and bar lines of a MIDI tempo map with tick 0 (bar 1) at t0 seconds, from t_start to t_end.
    Beats are the time signature's note value (eighths in 7/8). Bars before tick 0 continue the first time
    signature and tempo backwards. -> (beats, downs, beat0_index, segments)."""
    ppq = max(1, int(m['ppq']))
    sec, tev = _tick_seconds(m['tempos'], ppq)
    sigs = [(int(t), int(n), int(d)) for t, n, d in m['sigs'] if n > 0 and d > 0]
    if not sigs or sigs[0][0] > 0:
        sigs = [(0, 4, 4)] + sigs
    ticks_b, downs_t = [], []          # pulse ticks, bar-line ticks
    tick = 0
    si = 0
    t_max = t_end + 1.0
    guard = 0
    while guard < 200000:
        guard += 1
        while si + 1 < len(sigs) and sigs[si + 1][0] <= tick:
            si += 1
        _, num, den = sigs[si]
        pulse = ppq * 4.0 / den
        bar = num * pulse
        nxt_sig = sigs[si + 1][0] if si + 1 < len(sigs) else None
        downs_t.append(tick)
        for k in range(num):
            pt = tick + k * pulse
            if nxt_sig is not None and pt >= nxt_sig - 1e-6 and k > 0:
                break
            ticks_b.append(pt)
        tick = tick + bar if nxt_sig is None or tick + bar <= nxt_sig else nxt_sig
        if t0 + float(sec(tick)) > t_max:
            break
    # before tick 0: the first signature and tempo backwards
    _, num0, den0 = sigs[0]
    pulse0 = ppq * 4.0 / den0
    us0 = tev[0][1]
    pre_b, pre_d = [], []
    k = 1
    while t0 - k * pulse0 * us0 / 1e6 / ppq >= t_start - 1e-6 and k < 100000:
        pre_b.append(-k * pulse0)
        if k % num0 == 0:
            pre_d.append(-k * pulse0)
        k += 1
    all_ticks = np.array(sorted(pre_b) + ticks_b, dtype=np.float64)

    def to_s(tk):
        tk = np.asarray(tk, dtype=np.float64)
        return np.where(tk < 0, t0 + tk * us0 / 1e6 / ppq, t0 + sec(np.maximum(tk, 0.0)))
    bt = to_s(all_ticks)
    keep = (bt >= t_start - 1e-6) & (bt <= t_end + 1e-6)
    tick_keep = all_ticks[keep]
    bt = bt[keep]
    dset = set(float(x) for x in pre_d + downs_t)
    downs = np.array([i for i, tk in enumerate(tick_keep) if float(tk) in dset], dtype=np.int64)
    zero = np.where(np.abs(tick_keep) < 1e-6)[0]
    beat0 = int(zero[0]) if len(zero) else (int(downs[0]) if len(downs) else 0)
    # segments: every tempo or signature change, at the bar (and beat) it falls on
    changes = sorted(set([0] + [int(t) for t, _ in m['tempos']] + [int(t) for t, _, _ in sigs]))
    segs = []
    d_ticks = np.array(sorted(pre_d + downs_t), dtype=np.float64)
    j0 = int(np.searchsorted(d_ticks, 0.0))
    for c in changes:
        k = int(np.searchsorted(d_ticks, c + 1e-6)) - 1
        k = max(k, 0)
        bar_tick = d_ticks[k]
        sidx = max(i for i, s in enumerate(sigs) if s[0] <= c)
        _, num, den = sigs[sidx]
        us = [u for t, u in tev if t <= c][-1]
        bpm = 60e6 / us
        beat_in = (c - bar_tick) / (ppq * 4.0 / den)
        e = {'start': round(float(to_s([c])[0]), 4), 'bar': int(k - j0 + 1), 'beat': round(float(beat_in) + 1, 3),
             'bpm': round(bpm, 3), 'num': num, 'den': den, 'pulses': num, 'factor': 1.0, 'locked': True,
             'source': 'midi'}
        if segs and abs(segs[-1]['bpm'] - e['bpm']) < 0.005 and (segs[-1]['num'], segs[-1]['den']) == (num, den):
            continue
        segs.append(e)
    return bt, downs, beat0, segs


def midi_summary(m):
    """A short description of a MIDI tempo map for the panel."""
    ts = [60e6 / u for _, u in m['tempos']] or [120.0]
    sg = sorted(set('%d/%d' % (n, d) for _, n, d in m['sigs'])) or ['4/4']
    lo, hi = min(ts), max(ts)
    tempo = ('%.2f' % lo).rstrip('0').rstrip('.') if abs(hi - lo) < 0.005 else '%.1f-%.1f' % (lo, hi)
    return '%s BPM, %s, %d tempo event%s' % (tempo, ' '.join(sg), len(m['tempos']), '' if len(m['tempos']) == 1
                                             else 's')


# ====================================================================================== the song's grid
def _sig_den(num):
    return 8 if num in (6, 7, 9, 12) else 4


def _shift_segment_phase(downs, n_beats, k, starts):
    """Bar lines of the segment that holds beat k moved by whole beats so that k is one (the user's 'Bar 1 here'
    in a tempo map). -> (downs, starts)."""
    d = np.asarray(downs, dtype=np.int64)
    if not len(d) or k in set(d.tolist()):
        return d, list(starts)
    j = int(np.searchsorted(d, k, side='right')) - 1
    jj = max(j, 0)
    st = sorted(set(int(x) for x in starts))
    si = max(i for i, x in enumerate(st) if x <= jj) if any(x <= jj for x in st) else 0
    a = st[si]
    b = st[si + 1] if si + 1 < len(st) else len(d)
    c = int(d[jj + 1] - d[jj]) if jj + 1 < len(d) else (int(d[jj] - d[jj - 1]) if jj > 0 else 4)
    delta = int(k - d[jj]) if j >= 0 else int(k - d[0])
    if c > 0:
        delta = ((delta + c // 2) % c) - c // 2 if j >= 0 else delta % c
    old_first = [int(d[x]) for x in st]
    d2 = d.copy()
    d2[a:b] = d2[a:b] + delta
    d2 = np.unique(d2[(d2 >= 0) & (d2 < n_beats)])
    firsts = [x + (delta if i == si else 0) for i, x in enumerate(old_first)]
    new_st = [0] + [int(np.searchsorted(d2, f)) for f in firsts[1:]]
    return d2, new_st


def _bpm_stats(beats, mode, plan, dsp):
    b = np.asarray(beats, dtype=np.float64)
    if mode == 'STEADY':
        v = float(dsp.get('bpm', 120.0))
        return v, v, v
    if mode == 'MAP' and plan:
        q = np.array([float(p['q']) for p in plan])
        w = np.array([max(float(p.get('dur', 0.0)), 1e-3) for p in plan])
        order = np.argsort(q)
        cw = np.cumsum(w[order])
        med = float(q[order][int(np.searchsorted(cw, 0.5 * cw[-1]))])
        return med, float(q.min()), float(q.max())
    if len(b) < 18:
        v = 60.0 / float(np.median(np.diff(b))) if len(b) > 1 else float(dsp.get('bpm', 120.0))
        return v, v, v
    k = np.arange(16, dtype=np.float64) - 7.5
    lb = []
    for s0 in range(0, len(b) - 15, 2):
        seg = b[s0:s0 + 16]
        T = float((k * (seg - seg.mean())).sum() / (k * k).sum())
        if T > 0:
            lb.append(60.0 / T)
    lb = np.array(lb) if lb else np.array([float(dsp.get('bpm', 120.0))])
    return float(np.median(lb)), float(np.percentile(lb, 5)), float(np.percentile(lb, 95))


def _durations(beats, downs, plan):
    b = np.asarray(beats, dtype=np.float64)
    d = np.asarray(downs, dtype=np.int64)
    for i, p in enumerate(plan):
        k0 = int(p['d0'])
        k1 = int(plan[i + 1]['d0']) if i + 1 < len(plan) else len(d) - 1
        t0 = float(b[d[k0]]) if k0 < len(d) else float(b[-1])
        t1 = float(b[d[k1]]) if 0 <= k1 < len(d) else float(b[-1])
        if i + 1 == len(plan):
            t1 = float(b[-1])
        p['dur'] = max(0.0, t1 - t0)
    return plan


def resolve(dsp, neural=None, opts=None):
    """The song's final beat grid, bar lines and tempo map, from Mixxer's own tracker (dsp: beats.track's dict),
    Beat This!'s result (neural: {'beats', 'downbeats', 'source', 'scores'} for the stem choose_neural picked, or
    None) and the user's choices (opts):
      force_mode   'STEADY' | 'TRACKED' | 'MAP' | None (a tempo map when it has more than one segment)
      user_tempo   the user set the tempo (typed, rounded, nudged, tapped, a hint): Mixxer's beats stay
      user_phase   time (s) of the user's 'Bar 1 here', or None
      user_meter   beats per bar the user chose, or None
      edits        the user's tempo map edits (edit_plan); their x2 / /2 on the whole song ('scale', v21) also
                   doubles / thins the beats exactly outside a tempo map (bar 1's beat kept), before Bar 1 here
      midi         {'map': read_midi(...), 'offset': seconds, 'name': file name}: the whole grid from the file
    -> the beats info (dsp's, updated): beat_times, beat0_index, beat0_time, downbeats, beats_per_bar, mode, bpm,
       bpm_min, bpm_max, tempo_map, map_source, downbeat_source, neural (the cross-check), warning, scale (the
       whole song's x2 / /2, only when not 1)."""
    o = dict(opts or {})
    force = o.get('force_mode')
    out = dict(dsp)
    bt_g = np.asarray(dsp.get('beat_times') or [], dtype=np.float64)
    bpb_g = max(1, int(dsp.get('beats_per_bar', 4) or 4))
    b0_g = int(dsp.get('beat0_index', 0))
    down_g = regular_downbeats(len(bt_g), b0_g, bpb_g)
    user_meter = int(o['user_meter']) if o.get('user_meter') else None
    user_phase = o.get('user_phase')
    user_tempo = bool(o.get('user_tempo'))
    scale = scale_of(o.get('edits'))            # x2 / /2 on the whole song (v21): exact, in every mode
    warning = None
    summ = None
    beats, base_downs, from_n = bt_g, down_g, False
    neural_downs = None
    if neural is not None and len(neural.get('beats') or []) >= 8 and len(bt_g) >= 2:
        bt_n = np.asarray(neural['beats'], dtype=np.float64)
        dn_t = np.asarray(neural.get('downbeats') or [], dtype=np.float64)
        dl = neural.get('down_logits')
        rel, fb = relation(bt_g, bt_n)
        same = rel == 'same' and fb >= AGREE
        # a steady grid at the tempo Beat This! hears (in some octave) stays: its phase is exact all through the
        # song, where a neural tracker can slip onto the off-beat for a while (heavy drum & bass)
        octave = None
        if dsp.get('mode') == 'STEADY' and len(bt_n) > 8 and float(dsp.get('bpm') or 0) > 0:
            r = 60.0 / float(np.median(np.diff(bt_n))) / float(dsp['bpm'])
            octave = next((f for f in (1.0, 2.0, 0.5) if abs(math.log2(r / f)) < math.log2(1.03)), None)
        steady_g = dsp.get('mode') == 'STEADY'
        if user_tempo:
            pass
        elif octave is not None:
            if octave != 1.0 and dsp.get('hint_source') != 'file name' and force != 'STEADY':
                if octave == 2.0:
                    beats = doubled(bt_g)
                    base_downs = regular_downbeats(len(beats), 2 * b0_g, 2 * bpb_g)
                else:
                    halves = (bt_g[0::2], bt_g[1::2])
                    k = int(np.argmax([f_measure(h, bt_n) for h in halves]))
                    beats = halves[k]
                    base_downs = regular_downbeats(len(beats), max(0, (b0_g - k) // 2), max(1, bpb_g // 2))
                out['bpm'] = out['bpm_min'] = out['bpm_max'] = float(dsp['bpm']) * octave
                warning = ('Beat This! hears the beat at %s Mixxer\'s tempo: a steady %.2f BPM'
                           % ('twice' if octave == 2.0 else 'half', float(dsp['bpm']) * octave))
            same = True
        elif force != 'STEADY' and (not steady_g or not same) and regularity(bt_n, dn_t) >= 0.5:
            # a song whose tempo moves: the neural tracker's beats (they follow tempo changes and odd meters
            # closer than the spectral-flux tracker)
            beats, from_n = bt_n, True
        if dl is not None and len(dl):
            # its bar lines on the beats in use; Mixxer's own bar lines count a little (GRID_PRIOR), so where the
            # network hears no downbeat (a break, a stretch it hears on the off-beat) they stay
            pri = np.zeros(len(beats))
            if len(down_g):
                gi = downbeat_indices(beats, bt_g[down_g], tol=TOL)
                pri[gi] = GRID_PRIOR
            neural_downs = track_bars(beat_activation(beats, dl), prior=pri)
        elif len(dn_t) > 1:
            neural_downs = clean_downbeats(downbeat_indices(beats, dn_t), len(beats))
        if neural_downs is not None and len(neural_downs) < 2:
            neural_downs = None
        fd = bar_agreement(bt_g[down_g], beats[neural_downs]) if neural_downs is not None and len(down_g) > 1 \
            else 0.0
        conf = 'high' if same and fd >= AGREE else 'low'
        summ = {'source': neural.get('source'), 'scores': neural.get('scores') or {},
                'device': neural.get('device'), 'beats_agree': round(fb, 3), 'relation': rel,
                'bars_agree': round(fd, 3), 'confidence': conf, 'beats_from': 'beat_this' if from_n else 'mixxer'}
        if neural.get('vote'):
            summ['vote'] = neural['vote']
        if from_n and not same:
            warning = ('Beat This! hears %s (%d %% of beats agree): using its beats and bar lines'
                       % ({'double': 'a beat twice as fast as Mixxer', 'half': 'a beat half as fast as Mixxer'}.get(
                           rel, 'other beats than Mixxer'), round(100 * fb)))
        elif warning:
            pass
        elif conf == 'low' and neural_downs is not None:
            warning = ('Beat This! puts the bar lines elsewhere (%d %% of bars agree with Mixxer\'s bar 1): using '
                       'its downbeats' % round(100 * fd))
    # ------------------------------------------------------------ MIDI: the whole grid from the file
    if o.get('midi'):
        mi = o['midi']
        t_end = float(o.get('duration') or (bt_g[-1] + 1.0 if len(bt_g) else 60.0))
        if user_phase is not None:
            t_bar1 = float(user_phase)
        elif neural_downs is not None and (from_n or (summ and summ['confidence'] == 'low')):
            t_bar1 = float(beats[neural_downs[0]])
        else:
            t_bar1 = float(bt_g[b0_g]) if len(bt_g) > b0_g else 0.0
        t0 = t_bar1 + float(mi.get('offset') or 0.0)
        mb, md, m0, segs = midi_grid(mi['map'], t0, t_end)
        match = f_measure(beats, mb) if len(beats) > 4 and len(mb) > 4 else 0.0
        for e in segs:
            e['bar'] = int(e['bar'])
        nums = [e['num'] for e in segs]
        out.update(beat_times=[float(x) for x in mb], beat0_index=int(m0),
                   beat0_time=float(mb[m0]) if len(mb) > m0 else 0.0, downbeats=[int(x) for x in md],
                   beats_per_bar=int(max(set(nums), key=nums.count)) if nums else 4, mode='MAP',
                   tempo_map=segs, map_source='midi', downbeat_source='midi',
                   midi={'name': mi.get('name', ''), 'offset': float(mi.get('offset') or 0.0),
                         'bar1': round(t0, 4), 'match': round(match, 3), 'summary': midi_summary(mi['map'])})
        q = [e['bpm'] for e in segs] or [120.0]
        out['bpm'] = float(np.median(q))
        out['bpm_min'], out['bpm_max'] = float(min(q)), float(max(q))
        out['neural'] = summ
        out['warning'] = None
        return out
    # ------------------------------------------------------------ the map
    map_downs = neural_downs if neural_downs is not None else base_downs
    plan = build(beats, map_downs, octave_fix=not user_tempo) if len(beats) > 2 and len(map_downs) > 1 else None
    if force:
        mode = force
    elif plan is not None and len(plan) > 1:
        mode = 'MAP'
    else:
        mode = 'TRACKED' if from_n else (dsp.get('mode') or 'TRACKED')
    if mode == 'STEADY' and from_n:
        beats, from_n = bt_g, False
    downbeat_source = 'mixxer'
    if mode == 'MAP' and plan is not None:
        if user_meter:
            for p in plan:
                p['num'], p['den'], p['group'], p['rebar'] = user_meter, _sig_den(user_meter), None, True
        if user_phase is not None and scale < 1.0 and len(beats):
            # /2 on the whole song keeps every other beat from each part's first bar line: the part with the beat
            # you marked as bar 1 gets its bar lines on that beat first, so it stays (v21)
            k = int(np.argmin(np.abs(np.asarray(beats) - float(user_phase))))
            map_downs, st = _shift_segment_phase(map_downs, len(beats), k, [p['d0'] for p in plan])
            for p, x in zip(plan, st):
                p['d0'] = int(x)
            plan = [p for i, p in enumerate(plan) if i == 0 or p['d0'] > plan[i - 1]['d0']]
        plan, _missed = edit_plan(plan, unscaled_edits(o.get('edits')), beats, map_downs)
        nb, nd, plan = apply_plan(beats, map_downs, plan)
        if scale != 1.0:                    # x2 / /2 on the whole song (v21): on the grid the parts make, exactly
            nb, nd, plan = scale_realized(nb, nd, plan, scale)
        if neural_downs is not None:
            downbeat_source = 'beat_this'
        if user_phase is not None and len(nb):
            k = int(np.argmin(np.abs(nb - float(user_phase))))
            nd, st = _shift_segment_phase(nd, len(nb), k, [p['d0'] for p in plan])
            for p, x in zip(plan, st):
                p['d0'] = int(x)
            plan = [p for i, p in enumerate(plan) if i == 0 or p['d0'] > plan[i - 1]['d0']]
            downbeat_source = 'user'
        _durations(nb, nd, plan)
        beats, downs = nb, nd
    else:
        low = summ is not None and summ['confidence'] == 'low'
        if user_meter:
            q = user_meter
        elif neural_downs is not None and plan and (from_n or low):
            q = int(max(plan, key=lambda p: p.get('dur', 0.0))['num'])
        else:
            q = bpb_g
        if neural_downs is not None and (from_n or low):
            b0 = int(np.bincount(np.asarray(neural_downs) % q, minlength=q).argmax())
            downbeat_source = 'beat_this'
        else:
            b0 = b0_g % q
        if scale != 1.0 and len(beats) >= 4:
            # x2 / /2 on the whole song (v21): these beats doubled or thinned exactly, bar 1's beat kept (a bar
            # becomes two / two become one; /2 keeps the beat nearest your Bar 1 here when you set one); Bar 1
            # here then picks from the beats as they are now
            keep = int(np.argmin(np.abs(np.asarray(beats) - float(user_phase)))) if user_phase is not None else b0
            beats, kk = scaled(beats, keep, scale)
            b0 = kk % q
            for k in ('bpm', 'bpm_min', 'bpm_max'):
                if out.get(k):
                    out[k] = float(out[k]) * scale
        if user_phase is not None and len(beats):
            b0 = int(np.argmin(np.abs(beats - float(user_phase)))) % q
            downbeat_source = 'user'
        downs = regular_downbeats(len(beats), b0, q)
        if mode == 'TRACKED' and len(beats) > 2 and len(downs) > 1:
            plan = build(beats, downs, octave_fix=False)
            for p in plan:
                p['num'], p['den'] = q, _sig_den(q)
            _q_after(beats, downs, plan)
        else:
            plan = [{'d0': 0, 'num': q, 'den': _sig_den(q), 'q': float(out.get('bpm', 120.0)), 'factor': 1.0,
                     'group': None}]
        _durations(beats, downs, plan)
    if dsp.get('downbeat_source') == 'user':
        downbeat_source = 'user'
    beats = np.asarray(beats, dtype=np.float64)
    downs = np.asarray(downs, dtype=np.int64)
    b0 = int(downs[0]) if len(downs) else 0
    steady_bpm = float(out.get('bpm', 120.0))
    bpm, lo, hi = _bpm_stats(beats, mode, plan, out)
    nums = [int(downs[i + 1] - downs[i]) for i in range(len(downs) - 1)]
    out.update(beat_times=[float(x) for x in beats], beat0_index=b0,
               beat0_time=float(beats[b0]) if len(beats) > b0 else 0.0, downbeats=[int(x) for x in downs],
               beats_per_bar=int(max(set(nums), key=nums.count)) if nums else (user_meter or bpb_g), mode=mode,
               bpm=float(bpm), bpm_min=float(lo), bpm_max=float(hi),
               tempo_map=segment_table(beats, downs, plan, b0, 'detected') if plan else [],
               map_source='detected', downbeat_source=downbeat_source, neural=summ, warning=warning)
    if mode == 'STEADY' and out['tempo_map']:
        out['tempo_map'][0]['bpm'] = steady_bpm
    if scale != 1.0:
        out['scale'] = scale
    else:
        out.pop('scale', None)
    return out


def beat_units(info):
    """Each beat's length in quarter notes under the song's tempo map (beats info with beat_times, downbeats,
    tempo_map): 1 for x/4 beats, 0.5 for x/8 eighths, a 2+2+3 bar's beats 1, 1, 1.5. None when every beat is a
    quarter (so quantizing works on beats as before)."""
    bt = info.get('beat_times') or []
    tm = info.get('tempo_map') or []
    d = info.get('downbeats') or []
    if len(bt) < 2 or not tm or all(int(e.get('den', 4)) == 4 and not e.get('group') for e in tm):
        return None
    starts = [float(e['start']) for e in tm]
    b = np.asarray(bt, dtype=np.float64)
    u = np.ones(len(b) - 1)
    seg = np.clip(np.searchsorted(starts, b[:-1] + 1e-6, side='right') - 1, 0, len(tm) - 1)
    dset = sorted(int(x) for x in d)
    for i in range(len(b) - 1):
        e = tm[int(seg[i])]
        g = e.get('group')
        if g:
            k = int(np.searchsorted(dset, i, side='right')) - 1
            j = i - dset[k] if k >= 0 else 0
            u[i] = g[j % len(g)] / 2.0
        else:
            u[i] = 4.0 / float(e.get('den', 4))
    return u

