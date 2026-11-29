"""How fast a song feels: an intensity channel and the perceived tempo of every section. Plain numpy.

Everything comes from what the analysis already keeps (analysis.json and arrays.npz): no audio is read again, no
model runs, and the same song always gives the same result.

Intensity  (the 'intensity' channel, 0..1 on every frame)
  inputs     drums    drum hits a second: kick, snare and hats (plus toms and cymbals with Split Drums), a loud
                      hit counting more than a ghost note (0.5 + 0.5 x its strength), over a 1.5 s window
             onsets   onsets a second in the mix: the spectral flux of the mix waveform Mixxer keeps (8 kHz),
                      peaks above a running threshold
             loud     short-term loudness: 3 s of the momentary loudness (LUFS)
             bright   the 'bright' channel (where the sound's centre of gravity sits)
             bass     the 'bass' channel (the bass stem's level), else the mix's low end (the spectrum under 150 Hz)
             energy, drop, build   the section channels
  Song       (the default) the measured inputs (drums, onsets, loud, bass) are stretched over the song's own 5th to
             95th percentile, the weighted mean of all inputs is smoothed and stretched the same way: every song
             runs from 0 (its calmest moments) to 1 (its most intense)
  Absolute   fixed scales instead: drums 1 - exp(-hits a second / 12), onsets 1 - exp(-onsets a second / 6),
             loudness -40 LUFS = 0 to -8 LUFS = 1; the song-relative inputs (bright, bass, energy, drop, build)
             count in proportion to the loudness, so a quiet song stays low
  smoothing  quick to rise (0.12 s), slow to fall (0.9 s), then a quarter-second average: it doesn't jitter

Perceived tempo  (per unit: the song cut at every section line and every tempo-map part)
  For every unit Mixxer scores three ways to hear it: the tracked tempo T, half (T / 2) and double (2 T). A
  felt tempo F costs
    tempo     1.5 x how far F sits outside 58..190 BPM (in octaves)
    backbeat  1.0 x how far the snare's period sits outside 1.5..2.6 felt beats (a backbeat on 2 and 4 repeats
              every 2 beats; half time every 4; a blast every half beat), times how clearly it repeats: the period
              is the shortest of half a beat, 1, 2 or 4 beats at which the snare's loud hits (strength squared)
              find a partner, measured on the beat grid in quarter notes; it counts where the snare plays (at
              least 6 hits, one every 6 beats) and repeats clearly (35 % of its weight or more), at full weight
              for DrumSep's snare, 0.8 for a drums stem's and 0.4 for one found in the full mix
    density   0.6 x how far the groove's hits per felt beat sit outside 0.5..3: kick, snare and toms (hats and
              cymbals keep time without setting the pulse: in a half-time groove they often keep going), hits
              closer than 35 ms one moment; with no kick or snare there, every drum hit outside 1..4.5; without
              drums, 0.3 x the mix's onsets per felt beat outside 0.5..4
    tracked   0.12 for half or double (ties go to the tracked tempo)
  scaled by the unit's length (16 beats count 1, at most 3). Going from one unit to the next costs
  0.8 inside a section and 0.4 at a section line, times the smaller of the change in feel (half <-> as tracked is
  one step, half <-> double two) and the change in felt tempo (in octaves): a feel can stay the same across a real
  tempo change, or the felt tempo can stay put while the map's tempo halves, for free. The cheapest path through
  the whole song wins (dynamic programming), so the answer is exact, deterministic, and doesn't flip bar to bar.
  A section you set by hand (Auto / As tracked / Half time / Double time) is fixed, and its neighbours are chosen
  around it.

  'feel'      the speed multiplier F / T on every frame (0.5, 1 or 2; eased over half a second where it changes)
  'feel_bar'  bars counted at the felt speed (0 at bar 1): one turn every N felt bars never jumps

Comparison  mark sections Slow / Medium / Fast by ear: how many agree with the intensity, the rank correlation, and a
  non-negative least-squares fit of the weights (pulled toward the current ones, so a few marks can't swing them
  wildly), with the changes it suggests.
"""
import math

import numpy as np

from . import dsp

VERSION = 1

INPUTS = [('drums', 'Drum hits', 'Drum hits a second: kick, snare, hats (toms and cymbals with Split Drums)'),
          ('onsets', 'Mix onsets', 'Onsets a second in the mix'),
          ('loud', 'Loudness', 'Short-term loudness (3 s)'),
          ('bright', 'Brightness', 'The bright channel'),
          ('bass', 'Bass', 'Bass energy'),
          ('energy', 'Energy', 'The section energy channel'),
          ('drop', 'Drop', 'The drop channel (heavy sections)'),
          ('build', 'Build', 'The build channel')]
KEYS = [k for k, _l, _d in INPUTS]
LABELS = {k: lab for k, lab, _d in INPUTS}
WEIGHTS = {'drums': 0.28, 'onsets': 0.10, 'loud': 0.20, 'bright': 0.08, 'bass': 0.10, 'energy': 0.14,
           'drop': 0.06, 'build': 0.04}
MEASURED = ('drums', 'onsets', 'loud', 'bass')          # stretched over the song's own range (Song)
RELATIVE = ('bright', 'bass', 'energy', 'drop', 'build')  # already song-relative: x loudness (Absolute)
NORMS = ('SONG', 'ABSOLUTE')
PIECES = ('kick', 'snare', 'hats', 'toms', 'cymbals')

RATE_WINDOW = 1.5           # seconds: the window the hit and onset rates are counted over
PCT = (5.0, 95.0)           # the Song scale's percentiles
ATTACK, RELEASE, AVERAGE = 0.12, 0.9, 0.25
ACTIVE_LUFS = -55.0         # quieter frames (silent intros and tails) don't set the Song scale

FACTORS = (1.0, 0.5, 2.0)   # the order breaks ties: as tracked, then half, then double
TEMPO_BAND = (58.0, 190.0)
SNARE_BAND = (1.5, 2.6)     # the snare's period in felt beats (a backbeat on 2 and 4: 2)
BACKBEAT_LAGS = (0.5, 1.0, 2.0, 4.0)
BACKBEAT_TOL = 0.15         # quarter notes: a partner this close to the lag counts (linearly less further off)
BACKBEAT_MIN = 0.35         # a period this clear (0..1) or clearer counts
GROOVE_BAND = (0.5, 3.0)    # kick, snare and toms hits per felt beat
GROOVE = ('kick', 'snare', 'toms')
DENSITY_BAND = (1.0, 4.5)   # every drum hit per felt beat (no kick or snare there)
ONSET_BAND = (0.5, 4.0)
W_TEMPO, W_SNARE, W_DENSITY, W_ONSET, PRIOR = 1.5, 1.0, 0.6, 0.3, 0.12
BLAST_PERIOD = 0.5          # quarter notes: a blast's snare every half beat (or faster)
BLAST_RATE = 3.5            # kick, snare and tom hits per tracked beat, or more
W_BLAST = 2.0               # a blast heard in double time: never (cameras doing laps at twice the speed)
SWITCH_INSIDE, SWITCH_SECTION = 0.8, 0.4
SNARE_MIN = 0.35            # a snare hit this strong (0..1) counts toward the backbeat
EVENT_MIN = 0.2             # a drum hit this strong counts toward the density
MERGE = 0.035               # hits closer than this are one moment
SNARE_TRUST = {'SNARE': 1.0, 'DRUMS': 0.8, 'MIX': 0.4}
EASE = 0.5                  # seconds: the feel channel eases over this where it changes

MARKS = {'SLOW': 0.0, 'MEDIUM': 0.5, 'FAST': 1.0}
MARK_LABELS = {'SLOW': 'Slow', 'MEDIUM': 'Medium', 'FAST': 'Fast'}
TIERS = ((0.36, 'low'), (0.66, 'mid'), (9.0, 'high'))   # intensity -> calm / medium / frantic
FEEL_LABEL = {1.0: 'as tracked', 0.5: 'half time', 2.0: 'double time'}


# ====================================================================================== small helpers
def tier(v):
    for top, name in TIERS:
        if v < top:
            return name
    return 'high'


def mark_of(v):
    """An intensity (0..1) as a mark: Slow under 0.36, Fast from 0.66."""
    t = tier(v)
    return {'low': 'SLOW', 'mid': 'MEDIUM', 'high': 'FAST'}[t]


def fmt_bpm(v):
    v = float(v)
    return ('%d' % round(v)) if abs(v - round(v)) < 0.05 else ('%.1f' % v)


def feel_text(tracked, factor, short=False):
    """'tracked 220 BPM, feels like 110, half time'."""
    f = float(factor)
    felt = float(tracked) * f
    if short:
        return '%s → %s%s' % (fmt_bpm(tracked), fmt_bpm(felt), {0.5: ' ½', 2.0: ' ×2'}.get(f, ''))
    s = 'tracked %s BPM, feels like %s' % (fmt_bpm(tracked), fmt_bpm(felt))
    if f != 1.0:
        s += ', ' + FEEL_LABEL.get(f, 'x%g' % f)
    return s


def _key(t):
    """A section's key in the per-song settings: its start time (s), to the hundredth."""
    return '%.2f' % float(t)


def lookup(d, t, tol=0.25):
    """The value stored for a section starting at t (a start within tol seconds counts)."""
    if not d:
        return None
    k = _key(t)
    if k in d:
        return d[k]
    best, bd = None, tol
    for kk, v in d.items():
        try:
            dd = abs(float(kk) - float(t))
        except ValueError:
            continue
        if dd <= bd:
            best, bd = v, dd
    return best


def _band_cost(x, lo, hi):
    if x <= 0.0:
        return 4.0
    return max(0.0, math.log2(lo / x), math.log2(x / hi))


# ====================================================================================== the inputs
def drum_hits(info, arrays=None):
    """{piece: (times, strengths)} of the song's drum hit channels: the hit times kept in analysis.json, or for a
    channel without them (a StemSync curve) the frames where its curve jumps up."""
    out = {}
    chans = info.get('channels') or {}
    fps = float(info.get('fps') or 24)
    for k in PIECES:
        m = chans.get(k)
        if not isinstance(m, dict) or m.get('kind', 'HITS') != 'HITS':
            continue
        t = m.get('hit_times')
        if t:
            s = m.get('hit_strengths') or []
            s = s if len(s) == len(t) else [1.0] * len(t)
            out[k] = (np.asarray(t, dtype=np.float64), np.asarray(s, dtype=np.float64))
        elif arrays is not None and ('ch_' + k) in arrays:
            v = np.asarray(arrays['ch_' + k], dtype=np.float64)
            if len(v) > 2:
                up = np.where((v[1:] > v[:-1] + 0.3) & (v[1:] > 0.3))[0] + 1
                out[k] = (up / fps, v[up])
    return out


def snare_trust(info):
    """How far the snare's hits can be trusted for the backbeat: DrumSep's snare 1, a drums stem's 0.8, the full
    mix's 0.4."""
    m = (info.get('channels') or {}).get('snare') or {}
    return SNARE_TRUST.get(str(m.get('source', 'MIX')), 0.6)


def merged_events(hits, min_strength=EVENT_MIN, tol=MERGE):
    """Every drum piece's hits as one list of moments (hits closer than tol are one): (times, strengths)."""
    ts, ss = [], []
    for k, (t, s) in hits.items():
        keep = np.asarray(s) >= min_strength
        ts.append(np.asarray(t)[keep])
        ss.append(np.asarray(s)[keep])
    if not ts:
        return np.zeros(0), np.zeros(0)
    t = np.concatenate(ts)
    s = np.concatenate(ss)
    o = np.argsort(t, kind='stable')
    t, s = t[o], s[o]
    if not len(t):
        return t, s
    out_t, out_s = [t[0]], [s[0]]
    for a, b in zip(t[1:], s[1:]):
        if a - out_t[-1] < tol:
            out_s[-1] = max(out_s[-1], b)
        else:
            out_t.append(a)
            out_s.append(b)
    return np.asarray(out_t), np.asarray(out_s)


def mix_onsets(wave, sr):
    """Onset times (s) in the mix: the log-magnitude spectral flux of the waveform (32 ms frames every 10 ms), peaks
    above a running median + 1.2 x the running spread, at least 45 ms apart, where the mix is no more than 50 dB
    under its loud end."""
    x = np.asarray(wave, dtype=np.float32)
    sr = float(sr)
    if len(x) < int(sr):
        return np.zeros(0)
    n_fft = 256 if sr <= 12000 else (512 if sr <= 24000 else 1024)
    hop = max(1, int(round(sr / 100.0)))
    M = dsp.stft_mag(x, n_fft, hop)
    ref = float(np.percentile(M.max(axis=0), 99)) + dsp.EPS
    L = np.log1p(10.0 * M / ref)
    fl = np.concatenate([[0.0], np.maximum(0.0, L[:, 1:] - L[:, :-1]).sum(axis=0)])
    rate = sr / hop
    base = dsp.moving_median(fl, int(0.3 * rate))
    spread = dsp.moving_average(np.abs(fl - base), int(1.0 * rate))
    p99 = float(np.percentile(fl, 99)) if len(fl) else 1.0
    thr = base + 1.2 * np.maximum(spread, 0.04 * p99)
    pw = dsp.db((M.astype(np.float64) ** 2).sum(axis=0))
    loud = pw > float(np.percentile(pw, 99.5)) - 50.0
    pk = dsp.peak_pick(np.where(loud, fl, 0.0), rate, thr, min_gap=0.045)
    return pk / rate


def rate_curve(times, weights, fps, n, width=RATE_WINDOW):
    """Events a second at every frame: each event spread by a Hann window `width` seconds wide with an area of 1,
    so a steady r events a second reads r."""
    acc = np.zeros(int(n))
    if n <= 0:
        return acc
    t = np.asarray(times, dtype=np.float64)
    w = np.broadcast_to(np.asarray(weights, dtype=np.float64), t.shape) if len(t) else np.zeros(0)
    idx = np.floor(t * fps).astype(np.int64)
    ok = (idx >= 0) & (idx < n)
    np.add.at(acc, idx[ok], w[ok])
    L = max(3, int(round(width * fps)) | 1)
    k = np.hanning(L + 2)[1:-1]
    k = k / k.sum() * float(fps)
    return np.convolve(acc, k, mode='same')


def short_term_lufs(momentary, n, fps, rate=10.0, seconds=3.0):
    """Short-term loudness (LUFS) on every frame: the momentary loudness (400 ms blocks every 100 ms) averaged as
    power over `seconds`, centred."""
    m = np.asarray(momentary, dtype=np.float64)
    if not len(m):
        return np.full(int(n), -70.0)
    P = 10.0 ** (np.clip(m, -70.0, 10.0) / 10.0)
    Ps = dsp.moving_average(P, int(round(seconds * rate)))
    Ls = 10.0 * np.log10(np.maximum(Ps, 1e-7))
    tc = np.arange(len(Ls)) / rate + 0.2                    # the centre of each 400 ms block
    tf = (np.arange(int(n)) + 0.5) / float(fps)
    return np.interp(tf, tc, Ls)


def _bass(info, arrays, n):
    if 'ch_bass' in arrays:
        return np.asarray(arrays['ch_bass'], dtype=np.float64)[:n], 'bass channel'
    sp = arrays.get('spec_bass')
    src = 'bass spectrum'
    if sp is None:
        sp = arrays.get('spec_mix')
        src = 'the mix under 150 Hz'
    if sp is None:
        return None, None
    c = np.asarray((info.get('spectrum') or {}).get('centers_hz') or [], dtype=np.float64)
    sp = np.asarray(sp, dtype=np.float64)
    if sp.ndim == 1:
        B = int((info.get('spectrum') or {}).get('bands') or 64)
        sp = sp[:(len(sp) // B) * B].reshape(-1, B)
    lo = np.where(c < 150.0)[0] if len(c) == sp.shape[1] else np.arange(min(8, sp.shape[1]))
    if not len(lo):
        lo = np.arange(min(4, sp.shape[1]))
    v = sp[:n, lo].mean(axis=1)
    return v, src


def _fit(v, n):
    v = np.asarray(v, dtype=np.float64)[:n]
    if len(v) < n:
        v = np.pad(v, (0, n - len(v)), mode='edge' if len(v) else 'constant')
    return v


def raw_inputs(info, arrays, hits=None, onsets=None):
    """The measured inputs on every frame before any scaling -> dict:
       drums (hits a second), onsets (onsets a second), loud (LUFS), bright, bass, energy, drop, build (0..1),
       plus 'have' (which inputs the song has) and 'onset_times' (s)."""
    fps = float(info.get('fps') or 24)
    n = int(info.get('n_frames') or len(arrays.get('ch_beat', [])))
    hits = drum_hits(info, arrays) if hits is None else hits
    out = {'have': {}}
    nh = sum(len(t) for t, _s in hits.values())
    if nh >= 8:
        t = np.concatenate([np.asarray(t) for t, _s in hits.values()])
        s = np.concatenate([np.asarray(s) for _t, s in hits.values()])
        out['drums'] = rate_curve(t, 0.5 + 0.5 * np.clip(s, 0.0, 1.0), fps, n)
        out['have']['drums'] = 'drum hits (%s)' % ', '.join(k for k in PIECES if k in hits)
    if onsets is None:
        w = arrays.get('wave_mix')
        onsets = mix_onsets(w, float(info.get('wave_sr') or 8000)) if w is not None else np.zeros(0)
    out['onset_times'] = np.asarray(onsets, dtype=np.float64)
    if len(onsets) >= 8:
        out['onsets'] = rate_curve(onsets, 1.0, fps, n)
        out['have']['onsets'] = 'mix onsets'
    mom = arrays.get('loud_momentary')
    if mom is not None and len(mom):
        out['loud'] = short_term_lufs(mom, n, fps)
        out['have']['loud'] = 'loudness'
    elif 'ch_mix' in arrays:                    # (no loudness kept: the mix level, as dB-ish)
        out['loud'] = -40.0 + 32.0 * _fit(arrays['ch_mix'], n)
        out['have']['loud'] = 'the mix level'
    if 'ch_bright' in arrays:
        out['bright'] = _fit(arrays['ch_bright'], n)
        out['have']['bright'] = 'bright'
    b, src = _bass(info, arrays, n)
    if b is not None:
        out['bass'] = _fit(b, n)
        out['have']['bass'] = src
    for k in ('energy', 'drop', 'build'):
        if 'ch_' + k in arrays:
            out[k] = _fit(arrays['ch_' + k], n)
            out['have'][k] = k
    out['n'], out['fps'] = n, fps
    return out


def _stretch(x, mask, pct=PCT):
    v = x[mask] if mask is not None and np.count_nonzero(mask) > 10 else x
    if not len(v):
        return np.zeros_like(x), (0.0, 1.0)
    lo, hi = (float(p) for p in np.percentile(v, pct))
    if hi - lo < 1e-6:
        return np.where(x > lo, 1.0, 0.0) if hi > 1e-6 else np.zeros_like(x), (lo, hi)
    return np.clip((x - lo) / (hi - lo), 0.0, 1.0), (lo, hi)


def scaled_inputs(raw, norm='SONG'):
    """The inputs on 0..1 -> (dict key -> array, scales used)."""
    n = raw['n']
    loud = raw.get('loud')
    mask = loud > ACTIVE_LUFS if loud is not None else None
    F, scales = {}, {}
    if norm == 'ABSOLUTE':
        la = np.clip((loud + 40.0) / 32.0, 0.0, 1.0) if loud is not None else np.ones(n)
        if 'drums' in raw:
            F['drums'] = 1.0 - np.exp(-np.maximum(raw['drums'], 0.0) / 12.0)
        if 'onsets' in raw:
            F['onsets'] = 1.0 - np.exp(-np.maximum(raw['onsets'], 0.0) / 6.0)
        if loud is not None:
            F['loud'] = la
        for k in RELATIVE:
            if k in raw:
                F[k] = np.clip(raw[k], 0.0, 1.0) * la
    else:
        for k in MEASURED:
            if k in raw:
                F[k], scales[k] = _stretch(np.asarray(raw[k], dtype=np.float64), mask)
        for k in RELATIVE:
            if k in raw and k not in F:
                F[k] = np.clip(raw[k], 0.0, 1.0)
    return F, {'mask': mask, 'scales': scales}


def weights_of(w=None):
    out = dict(WEIGHTS)
    for k, v in (w or {}).items():
        if k in out:
            try:
                out[k] = max(0.0, float(v))
            except (TypeError, ValueError):
                pass
    return out


def combine(F, weights, keys=None):
    """The weighted mean of the scaled inputs (inputs the song doesn't have drop out)."""
    w = weights_of(weights)
    n = len(next(iter(F.values()))) if F else 0
    num, den = np.zeros(n), 0.0
    for k in (keys or KEYS):
        if k in F and w.get(k, 0.0) > 0.0:
            num += w[k] * F[k]
            den += w[k]
    return num / den if den > 0 else num


def intensity(F, weights, norm, fps, mask=None):
    """Scaled inputs -> the intensity channel (0..1), smoothed; Song: stretched over the song's 5th..95th
    percentile."""
    S = combine(F, weights)
    if not len(S):
        return S.astype(np.float32)
    S = dsp.one_pole(S, fps, ATTACK, RELEASE)
    S = dsp.moving_average(S, max(1, int(round(AVERAGE * fps))))
    if norm == 'ABSOLUTE':
        return np.clip(S, 0.0, 1.0).astype(np.float32)
    I, _ = _stretch(S, mask)
    return I.astype(np.float32)


# ====================================================================================== perceived tempo
def tempo_parts(info):
    """[(start s, tracked BPM, part index)] of the song: the tempo map's parts, or one part at the song's tempo
    (Follow: each unit measures its own beats instead)."""
    b = info.get('beats') or {}
    tm = b.get('tempo_map') or []
    if b.get('mode') == 'MAP' and len(tm) > 0:
        out = [(0.0 if i == 0 else float(e['start']), float(e['bpm']), i) for i, e in enumerate(tm)]
        return out
    return [(0.0, float(b.get('bpm', 120.0) or 120.0), 0)]


def _local_bpm(bt, a, b, fallback):
    i0, i1 = np.searchsorted(bt, a, 'left'), np.searchsorted(bt, b, 'left')
    seg = bt[max(0, i0 - 1):min(len(bt), i1 + 1)]
    if len(seg) < 4:
        return fallback
    d = np.diff(seg)
    d = d[d > 1e-3]
    return 60.0 / float(np.median(d)) if len(d) else fallback


def units(info, sections=None):
    """The song cut at every section line and every tempo-map part -> [{start, end, section, part, bpm}]. A sliver
    shorter than a beat joins the unit before it."""
    dur = float(info.get('duration') or 0.0)
    secs = sections if sections is not None else (info.get('sections') or [])
    if not secs:
        secs = [{'start': 0.0, 'end': dur, 'label': 'Main'}]
    secs = sorted(secs, key=lambda s: float(s['start']))
    parts = tempo_parts(info)
    b = info.get('beats') or {}
    follow = b.get('mode') not in ('MAP', 'STEADY')
    bt = np.asarray(b.get('beat_times') or [], dtype=np.float64)
    cuts = sorted(set([0.0, dur] + [min(max(float(s['start']), 0.0), dur) for s in secs]))
    for p in parts:                     # a tempo part starting within 0.1 s of a section line starts on it
        x = min(max(p[0], 0.0), dur)
        if min(abs(x - c) for c in cuts) > 0.1:
            cuts = sorted(cuts + [x])
    starts = [float(s['start']) for s in secs]
    pstarts = [p[0] for p in parts]
    out = []
    for a, z in zip(cuts[:-1], cuts[1:]):
        if z - a <= 1e-6:
            continue
        mid = 0.5 * (a + z)
        si = max(0, int(np.searchsorted(starts, mid + 0.1, 'right')) - 1)
        pi = max(0, int(np.searchsorted(pstarts, mid, 'right')) - 1)
        T = parts[pi][1]
        if follow and len(bt) > 4:
            T = _local_bpm(bt, a, z, T)
        out.append({'start': a, 'end': z, 'section': si, 'part': parts[pi][2], 'bpm': float(T)})
    # a sliver shorter than a beat joins the unit before it in its section (or the one after)
    i = 0
    while i < len(out):
        u = out[i]
        if (u['end'] - u['start']) < 60.0 / max(u['bpm'], 1.0) and len(out) > 1:
            if i > 0 and out[i - 1]['section'] == u['section']:
                out[i - 1]['end'] = u['end']
                del out[i]
                continue
            if i + 1 < len(out) and out[i + 1]['section'] == u['section']:
                out[i + 1]['start'] = u['start']
                del out[i]
                continue
        i += 1
    return out


def _count(t, a, b):
    return int(np.searchsorted(t, b, 'left') - np.searchsorted(t, a, 'left'))


def quarter_clock(info):
    """(beat times, each beat's position in quarter notes): the beat grid as a clock in quarter notes (a tempo map's
    x/8 beats are eighths: half a quarter each), or None without a grid."""
    b = info.get('beats') or {}
    bt = np.asarray(b.get('beat_times') or [], dtype=np.float64)
    if len(bt) < 4:
        return None
    try:
        from . import tempomap
        u = tempomap.beat_units(b)
    except Exception:
        u = None
    u = np.ones(len(bt) - 1) if u is None or len(u) != len(bt) - 1 else np.asarray(u, dtype=np.float64)
    return bt, np.concatenate([[0.0], np.cumsum(u)])


def _quarters(clock, t):
    bt, Q = clock
    t = np.asarray(t, dtype=np.float64)
    x = np.interp(t, bt, Q)
    s0 = (Q[1] - Q[0]) / max(bt[1] - bt[0], 1e-9)
    s1 = (Q[-1] - Q[-2]) / max(bt[-1] - bt[-2], 1e-9)
    x = np.where(t < bt[0], Q[0] + (t - bt[0]) * s0, x)
    return np.where(t > bt[-1], Q[-1] + (t - bt[-1]) * s1, x)


def backbeat(xq, w, i0, i1, lags=BACKBEAT_LAGS, tol=BACKBEAT_TOL):
    """The snare's period over its hits i0..i1-1 (positions xq in quarter notes, weights w = strength squared):
    for each lag, how much of the hits' weight finds a partner that far on (anywhere in the song, linearly less
    the further it is from the lag, up to tol) -> (period in quarter notes or None, its clarity 0..1, {lag:
    clarity}). The period is the shortest lag at least 60 % as clear as the clearest one."""
    if i1 - i0 < 6:
        return None, 0.0, {}
    tot = float(w[i0:i1].sum())
    if tot <= 1e-9:
        return None, 0.0, {}
    ac = {}
    for L in lags:
        acc = 0.0
        for i in range(i0, i1):
            j0 = int(np.searchsorted(xq, xq[i] + L - tol, 'left'))
            j1 = int(np.searchsorted(xq, xq[i] + L + tol, 'right'))
            if j1 > j0:                         # the best partner: as loud or louder, right on the lag
                d = np.abs(xq[j0:j1] - xq[i] - L)
                match = np.minimum(w[j0:j1] / max(w[i], 1e-9), 1.0) * (1.0 - d / tol)
                acc += w[i] * float(np.max(match))
        ac[L] = acc / tot
    top = max(ac.values())
    if top < BACKBEAT_MIN:
        return None, top, ac
    P = min(L for L in lags if ac[L] >= 0.6 * top)
    return P, ac[P], ac


def unit_rates(us, hits, onsets, trust=0.8, clock=None):
    """Per unit: snare hits, drum moments and mix onsets a minute, the snare's period (backbeat) and whether the
    snare and the drums count there."""
    st, ss = hits.get('snare', (np.zeros(0), np.zeros(0)))
    st, ss = np.asarray(st, dtype=np.float64), np.asarray(ss, dtype=np.float64)
    keep = ss >= SNARE_MIN
    st, ss = st[keep], ss[keep]
    o = np.argsort(st, kind='stable')
    st, ss = st[o], ss[o]
    xq = _quarters(clock, st) if clock is not None and len(st) else None
    wq = ss ** 2
    et, _es = merged_events(hits)
    gt, _gs = merged_events({k: v for k, v in hits.items() if k in GROOVE})
    ot = np.sort(np.asarray(onsets, dtype=np.float64))
    for u in us:
        a, b = u['start'], u['end']
        mins = max(b - a, 1e-6) / 60.0
        beats = (b - a) * u['bpm'] / 60.0
        ns, ne, no, ng = _count(st, a, b), _count(et, a, b), _count(ot, a, b), _count(gt, a, b)
        u['beats'] = beats
        u['snare_rate'] = ns / mins
        u['event_rate'] = ne / mins
        u['groove_rate'] = ng / mins
        u['onset_rate'] = no / mins
        u['n_snare'], u['n_events'], u['n_onsets'], u['n_groove'] = ns, ne, no, ng
        u['groove_ok'] = ng >= max(4, beats / 4.0)
        u['drums_ok'] = ne >= max(4, beats / 4.0)
        u['trust'] = float(trust)
        u['period'], u['clarity'] = None, 0.0
        if xq is not None and ns >= max(6, beats / 6.0):
            i0, i1 = int(np.searchsorted(st, a, 'left')), int(np.searchsorted(st, b, 'left'))
            P, cl, _ac = backbeat(xq, wq, i0, i1)
            u['period'], u['clarity'] = P, round(float(cl), 4)
        u['snare_ok'] = u['period'] is not None
    return us


def is_blast(u):
    """A blast beat: the snare every half beat or faster, clearly, with the kicks, snares and toms at BLAST_RATE or
    more a beat. It is heard at its tracked tempo (a 16th-note blast at 120 is not 240 BPM), never in double time."""
    if not u.get('snare_ok') or u.get('period') is None or float(u['period']) > BLAST_PERIOD + 1e-6:
        return False
    if not u.get('groove_ok'):
        return False
    return float(u.get('groove_rate', 0.0)) / max(float(u['bpm']), 1.0) >= BLAST_RATE


def unit_costs(u, f):
    """The cost of hearing unit u at f x its tracked tempo, and its parts (for the explanation)."""
    T = max(float(u['bpm']), 1.0)
    F = f * T
    c = {'tempo': W_TEMPO * _band_cost(F, *TEMPO_BAND)}
    if f > 1.0 and is_blast(u):
        c['blast'] = W_BLAST
    if u.get('snare_ok'):
        c['backbeat'] = W_SNARE * u.get('trust', 0.8) * min(1.0, u.get('clarity', 0.0) / 0.7) * \
            _band_cost(u['period'] * f, *SNARE_BAND)
    if u.get('groove_ok'):
        c['density'] = W_DENSITY * _band_cost(u['groove_rate'] / F, *GROOVE_BAND)
    elif u.get('drums_ok'):
        c['density'] = W_DENSITY * _band_cost(u['event_rate'] / F, *DENSITY_BAND)
    elif u.get('n_onsets', 0) >= max(4, u.get('beats', 0) / 8.0):
        c['density'] = W_ONSET * _band_cost(u['onset_rate'] / F, *ONSET_BAND)
    c['tracked'] = PRIOR * abs(math.log2(f))
    return sum(c.values()), c


def _unit_weight(u):
    return float(np.clip(u.get('beats', 16.0) / 16.0, 0.05, 3.0))


def perceive(us, overrides=None, sections=None):
    """The felt tempo of every unit (dynamic programming over the song, see the module's notes). overrides:
    {section start key: factor} (sections: the song's sections, to find each unit's start). Sets factor, felt,
    label, costs, forced on every unit; returns us."""
    if not us:
        return us
    K = len(FACTORS)
    INF = 1e9
    starts = [float(s['start']) for s in (sections or [])]
    node = np.zeros((len(us), K))
    detail = []
    for i, u in enumerate(us):
        forced = None
        if overrides and sections and 0 <= u['section'] < len(starts):
            v = lookup(overrides, starts[u['section']])
            if v is not None:
                try:
                    forced = float(v)
                except (TypeError, ValueError):
                    forced = None
                if forced not in FACTORS:
                    forced = None
        u['forced'] = forced
        w = _unit_weight(u)
        row = []
        for k, f in enumerate(FACTORS):
            c, parts = unit_costs(u, f)
            row.append(parts)
            node[i, k] = round(w * c, 9) if forced is None else (0.0 if f == forced else INF)
        detail.append(row)
    lf = np.log2(np.asarray(FACTORS))
    D = node[0].copy()
    back = np.zeros((len(us), K), dtype=np.int64)
    for i in range(1, len(us)):
        lam = SWITCH_SECTION if us[i]['section'] != us[i - 1]['section'] else SWITCH_INSIDE
        lt0, lt1 = math.log2(max(us[i - 1]['bpm'], 1.0)), math.log2(max(us[i]['bpm'], 1.0))
        new = np.empty(K)
        for k2 in range(K):
            best, bk = INF * 10, 0
            for k1 in range(K):
                dF = abs((lt1 + lf[k2]) - (lt0 + lf[k1]))
                dfac = abs(lf[k2] - lf[k1])
                c = D[k1] + round(lam * min(dF, dfac), 9)
                if c < best - 1e-12:
                    best, bk = c, k1
            new[k2] = best + node[i, k2]
            back[i, k2] = bk
        D = new
    k = int(np.argmin(D))
    path = [k]
    for i in range(len(us) - 1, 0, -1):
        k = int(back[i, k])
        path.append(k)
    path.reverse()
    for u, k, row in zip(us, path, detail):
        f = FACTORS[k]
        u['factor'] = f
        u['felt'] = u['bpm'] * f
        u['label'] = FEEL_LABEL[f]
        u['costs'] = {('%g' % FACTORS[j]): round(float(sum(row[j].values())), 3) for j in range(K)}
        u['why'] = why(u)
    return us


def why(u):
    """A short reason: the snare and drum hits per felt beat."""
    F = max(u.get('felt', u['bpm']), 1.0)
    bits = []
    if u.get('forced') is not None:
        bits.append('set by hand')
    if is_blast(u):
        bits.append('a blast beat')
    if u.get('snare_ok'):
        p = u['period'] * u.get('factor', 1.0)
        bits.append('snare every %s felt beat%s' % (('%g' % p), '' if p == 1 else 's'))
    if u.get('groove_ok'):
        bits.append('%.1f kick / snare hits a beat' % (u['groove_rate'] / F))
    elif u.get('drums_ok'):
        bits.append('%.1f drum hits a beat' % (u['event_rate'] / F))
    elif u.get('n_onsets'):
        bits.append('%.1f onsets a beat' % (u['onset_rate'] / F))
    return ', '.join(bits)


def feel_channels(us, n, fps, bar=None):
    """'feel' (the speed multiplier, eased over EASE seconds where it changes) and 'feel_bar' (bars at the felt
    speed, 0 at bar 1) on every frame."""
    f = np.ones(int(n))
    t = (np.arange(int(n)) + 0.5) / float(fps)
    for u in us:
        m = (t >= u['start']) & (t < u['end'])
        f[m] = u.get('factor', 1.0)
    if us:
        f[t >= us[-1]['end']] = us[-1].get('factor', 1.0)
    f = dsp.moving_average(f, max(1, int(round(EASE * fps))))
    if bar is None or len(bar) < 2:
        fb = np.cumsum(f) / float(fps) * 0.5        # (no bars: about a bar every 2 s)
        return f.astype(np.float32), fb.astype(np.float32)
    bar = np.asarray(bar, dtype=np.float64)[:int(n)]
    if len(bar) < n:
        bar = np.pad(bar, (0, int(n) - len(bar)), mode='edge')
    db = np.diff(bar, prepend=bar[0])
    fb = np.cumsum(f * db) + f[0] * bar[0]
    # 0 where the bar count is 0 (bar 1's downbeat)
    if bar[0] <= 0.0 <= bar[-1]:
        z = float(np.interp(0.0, bar, fb)) if np.all(np.diff(bar) >= 0) else 0.0
        fb = fb - z
    return f.astype(np.float32), fb.astype(np.float32)


# ====================================================================================== sections and the comparison
def section_rows(sections, I, F, us, fps, overrides=None, marks=None):
    """Per section: its intensity (mean), tier, the mean of every scaled input, its feel (the longest unit's, and
    whether it varies inside), the override and the mark set for it."""
    out = []
    n = len(I)
    for i, s in enumerate(sections):
        a = int(max(0, math.floor(float(s['start']) * fps)))
        b = int(min(n, max(a + 1, math.floor(float(s['end']) * fps))))
        seg = I[a:b] if b > a else I[max(0, min(a, n - 1)):max(1, min(a, n - 1) + 1)]
        mean = float(np.mean(seg)) if len(seg) else 0.0
        feats = {k: round(float(np.mean(v[a:b])) if b > a else 0.0, 4) for k, v in F.items()}
        mine = [u for u in us if u['section'] == i]
        row = {'index': i, 'start': float(s['start']), 'end': float(s['end']), 'label': s.get('label', ''),
               'intensity': round(mean, 4), 'peak': round(float(np.max(seg)) if len(seg) else 0.0, 4),
               'tier': tier(mean), 'feats': feats}
        if mine:
            # the feel most of the section has (ties: as tracked), its tracked tempo the parts' middle one by time
            took = {}
            for u in mine:
                took[u['factor']] = took.get(u['factor'], 0.0) + (u['end'] - u['start'])
            fac = max(took, key=lambda f: (round(took[f], 6), -abs(math.log2(f))))
            same = sorted((u for u in mine if u['factor'] == fac), key=lambda u: u['bpm'])
            w = np.cumsum([u['end'] - u['start'] for u in same])
            T = same[int(np.searchsorted(w, 0.5 * w[-1]))]['bpm']
            main = max(same, key=lambda u: u['end'] - u['start'])
            lo, hi = min(u['bpm'] for u in mine), max(u['bpm'] for u in mine)
            row.update(bpm=round(T, 3), factor=fac, felt=round(T * fac, 3), label_feel=FEEL_LABEL[fac],
                       why=main.get('why', ''), varies=len(took) > 1,
                       bpm_range=[round(lo, 2), round(hi, 2)] if hi > lo * 1.08 else None,
                       text=feel_text(T, fac))
        ov = lookup(overrides or {}, s['start'])
        if ov is not None:
            row['override'] = float(ov)
        mk = lookup(marks or {}, s['start'])
        if mk in MARKS:
            row['mark'] = mk
        out.append(row)
    return out


def _ranks(x):
    x = np.asarray(x, dtype=np.float64)
    o = np.argsort(x, kind='stable')
    r = np.empty(len(x))
    r[o] = np.arange(len(x), dtype=np.float64)
    for v in np.unique(x):                      # ties share their mean rank
        m = x == v
        if m.sum() > 1:
            r[m] = r[m].mean()
    return r


def spearman(a, b):
    if len(a) < 3:
        return None
    ra, rb = _ranks(a), _ranks(b)
    sa, sb = ra.std(), rb.std()
    if sa < 1e-9 or sb < 1e-9:
        return None
    return float(np.mean((ra - ra.mean()) * (rb - rb.mean())) / (sa * sb))


def nnls(A, y, iters=500):
    """Non-negative least squares (Lawson-Hanson): argmin |A x - y| with x >= 0."""
    A = np.asarray(A, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    m, n = A.shape
    x = np.zeros(n)
    P = np.zeros(n, dtype=bool)
    w = A.T @ (y - A @ x)
    it = 0
    while (~P).any() and w[~P].max() > 1e-10 and it < iters:
        it += 1
        j = int(np.argmax(np.where(~P, w, -np.inf)))
        P[j] = True
        while True:
            it += 1
            z = np.zeros(n)
            idx = np.where(P)[0]
            z[idx] = np.linalg.lstsq(A[:, idx], y, rcond=None)[0]
            if (z[idx] > 1e-12).all() or it >= iters:
                x = z
                break
            neg = idx[z[idx] <= 1e-12]
            alpha = min(x[k] / (x[k] - z[k]) for k in neg if x[k] - z[k] > 1e-15) if any(
                x[k] - z[k] > 1e-15 for k in neg) else 0.0
            x = x + alpha * (z - x)
            P &= x > 1e-12
        w = A.T @ (y - A @ x)
    return np.maximum(x, 0.0)


FIT_PULLS = (0.35, 1.0, 3.0)      # how hard each fit is pulled toward the current weights (the best one is kept)


def fit_weights(rows, weights, keys=None, pull=1.0):
    """Weights that make the marked sections' scores follow the marks (Slow 0, Medium 0.5, Fast 1): non-negative
    least squares on the sections' mean inputs with a free offset, pulled toward the current weights (pull x the
    number of marks) so a few marks move them gently. -> (weights, fitted scores) or (None, None)."""
    w0 = weights_of(weights)
    marked = [r for r in rows if r.get('mark') in MARKS]
    keys = [k for k in (keys or KEYS) if marked and all(k in r['feats'] for r in marked)]
    if len(marked) < 3 or len({r['mark'] for r in marked}) < 2 or not keys:
        return None, None
    X = np.array([[r['feats'][k] for k in keys] for r in marked], dtype=np.float64)
    y = np.array([MARKS[r['mark']] for r in marked], dtype=np.float64)
    Xc, yc = X - X.mean(axis=0), y - y.mean()
    v0 = np.array([w0[k] for k in keys], dtype=np.float64)
    v0 = v0 / max(v0.sum(), 1e-9)
    g = Xc @ v0
    beta = float(g @ yc / (g @ g)) if g @ g > 1e-12 else 1.0
    beta = max(beta, 0.25)
    alpha = pull * len(marked) / float(len(keys))
    A = np.vstack([Xc, math.sqrt(alpha) * np.eye(len(keys))])
    b = np.concatenate([yc, math.sqrt(alpha) * beta * v0])
    v = nnls(A, b)
    if v.sum() <= 1e-9:
        return None, None
    w = {k: 0.0 for k in KEYS}
    for k, x in zip(keys, v / v.sum()):
        w[k] = round(float(x), 4)
    return w, (X @ (v / v.sum())).tolist()


def agreement(rows, values):
    """How many marked sections the values (one per row, 0..1) put in the mark's band; and the rank correlation."""
    pairs = [(r['mark'], v) for r, v in zip(rows, values) if r.get('mark') in MARKS]
    if not pairs:
        return {'marked': 0}
    same = sum(1 for m, v in pairs if mark_of(v) == m)
    near = sum(1 for m, v in pairs if abs(MARKS[mark_of(v)] - MARKS[m]) <= 0.5)
    rho = spearman([MARKS[m] for m, _ in pairs], [v for _, v in pairs])
    return {'marked': len(pairs), 'agree': same, 'near': near, 'rho': None if rho is None else round(rho, 3)}


def _score(a):
    return (a.get('agree', 0), a.get('near', 0), round(a.get('rho') if a.get('rho') is not None else -1.0, 3))


def best_fit(rows, rep, F, weights, norm, fps, mask, secs, us):
    """The weights to suggest: fits pulled more and less toward the current weights, each measured the way the
    report measures (the intensity made with them, its sections against your marks); the one that agrees best is
    suggested, and only when it agrees better than the current weights. -> {'weights' (or None), 'after',
    'changes', 'better'} or None (too few marks)."""
    keys = [k for k in KEYS if k in F]
    best = None
    for pull in FIT_PULLS:
        w_fit, _ = fit_weights(rows, weights, keys=keys, pull=pull)
        if w_fit is None:
            continue
        I2 = intensity(F, w_fit, norm, fps, mask)
        rows2 = section_rows(secs, I2, F, us, fps)
        after = agreement([dict(r2, mark=r.get('mark')) for r, r2 in zip(rows, rows2)],
                          [r2['intensity'] for r2 in rows2])
        if best is None or _score(after) > _score(best[1]):
            best = (w_fit, after)
    if best is None:
        return None
    better = _score(best[1]) > _score(rep)
    return {'weights': best[0] if better else None, 'after': best[1], 'better': better,
            'changes': suggestions(weights, best[0]) if better else []}


def suggestions(w_old, w_new, top=3, min_delta=0.02):
    """[(key, old, new)] of the weights that changed most."""
    a, b = weights_of(w_old), weights_of(w_new)
    sa, sb = sum(a.values()) or 1.0, sum(b.values()) or 1.0
    d = sorted(((k, a[k] / sa, b[k] / sb) for k in KEYS), key=lambda x: -abs(x[2] - x[1]))
    return [(k, round(o, 3), round(n, 3)) for k, o, n in d if abs(n - o) >= min_delta][:top]


def suggestion_text(sug):
    if not sug:
        return 'the weights already fit your marks'
    return ', '.join('%s %s (%.2f → %.2f)' % ('raise' if n > o else 'lower', LABELS[k].lower(), o, n)
                     for k, o, n in sug)


# ====================================================================================== everything at once
def compute(info, arrays, settings=None, sections=None, raw=None, onsets=None):
    """The whole feel of a song -> dict:
       channels   {'intensity', 'feel', 'feel_bar'}: float32 arrays, one value per frame
       units      every unit's tracked and felt tempo (perceive)
       sections   per section: intensity, tier, inputs, feel, override, mark (section_rows)
       report     the comparison with the marks (and the fitted weights), or {'marked': 0}
       have       which inputs the song has; raw: the unscaled inputs (to keep for a later recompute)
    settings: {'norm', 'weights', 'overrides', 'marks'}; onsets: the mix's onset times measured before (kept
    with the song: they only change with the audio)."""
    st = dict(settings or {})
    norm = st.get('norm') if st.get('norm') in NORMS else 'SONG'
    weights = weights_of(st.get('weights'))
    secs = sorted(sections if sections is not None else (info.get('sections') or []), key=lambda s: float(s['start']))
    hits = drum_hits(info, arrays)
    if raw is None:
        raw = raw_inputs(info, arrays, hits=hits, onsets=onsets)
    fps, n = raw['fps'], raw['n']
    F, sc = scaled_inputs(raw, norm)
    I = intensity(F, weights, norm, fps, sc['mask'])
    us = unit_rates(units(info, secs), hits, raw.get('onset_times', np.zeros(0)), snare_trust(info),
                    quarter_clock(info))
    perceive(us, st.get('overrides'), secs)
    bar = arrays.get('ch_bar')
    if bar is None and 'ch_beat' in arrays:
        q = max(1, int((info.get('beats') or {}).get('beats_per_bar', 4) or 4))
        bar = np.asarray(arrays['ch_beat'], dtype=np.float64) / float(q)
    fch, fbar = feel_channels(us, n, fps, bar)
    rows = section_rows(secs, I, F, us, fps, st.get('overrides'), st.get('marks'))
    rep = agreement(rows, [r['intensity'] for r in rows])
    if rep.get('marked'):
        rep['fit'] = best_fit(rows, rep, F, weights, norm, fps, sc['mask'], secs, us)
    return {'channels': {'intensity': I, 'feel': fch, 'feel_bar': fbar}, 'units': us, 'sections': rows,
            'report': rep, 'have': raw.get('have', {}), 'raw': raw, 'scaled': F, 'norm': norm,
            'weights': weights, 'version': VERSION}


def summary(res):
    """A JSON-safe copy of compute()'s result without the arrays (what the scene and feel.json keep)."""
    us = []
    for u in res['units']:
        us.append({k: (round(v, 4) if isinstance(v, float) else v) for k, v in u.items()
                   if k in ('start', 'end', 'section', 'part', 'bpm', 'factor', 'felt', 'label', 'forced', 'why',
                            'snare_rate', 'event_rate', 'groove_rate', 'onset_rate', 'beats', 'costs',
                            'period', 'clarity')})
    return {'version': VERSION, 'norm': res['norm'], 'weights': res['weights'], 'units': us,
            'sections': res['sections'], 'report': res['report'], 'have': res['have']}
