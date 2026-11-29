"""StemSync-compatible audio channels, one value per video frame.

Channel kinds
  HITS   transients in a band (kick 30-150 Hz, snare 180-2500 Hz, hats 7-20 kHz ...): 1.0 exactly on the frame of
         the sound, then a decay over `release` seconds; optional `attack` pre-roll. Strength follows the hit's
         loudness (curve, db_range).
  LEVEL  smoothed loudness of a band or the whole source, 0..1.
  GATE   1 while the source is active (vocals_gate: "visible only while singing"), smoothed.
  ACC    running total of a HITS channel (+1 per full hit) - for rotation that keeps going.
  BEAT   beat (continuous beat count, 0 = first downbeat), beat_pulse, bar_pulse (on the bar lines: a tempo map's
         5/4 and 7/8 bars included), bar (continuous bar count, 0 = bar 1's downbeat, +1 per bar, linear in beats
         within a bar: 'one turn every N bars' lands on downbeats through tempo and meter changes).

Defaults follow StemSync: from drums kick/snare/hats hits + drums level; bass + bass_hit; vocals + vocals_gate;
synth/guitar/keys/other/fx + *_hit; mix; always kick_acc, beat, beat_pulse, bar_pulse. With only a full mix:
kick, snare, hats, bass, mids, highs, level (+ mix).
"""
import math

import numpy as np

from . import dsp
from .roles import channel_base

HIT_DEFAULTS = dict(attack=0.0, release=0.2, sensitivity=0.5, min_gap=0.08, method='MIX', curve=1.0, db_range=30.0,
                    min_rise=2.5, reject=None)
LEVEL_DEFAULTS = dict(attack=0.012, release=0.18, curve=1.4, db_range=36.0)
GATE_DEFAULTS = dict(attack=0.05, release=0.35, db_range=24.0)


# --------------------------------------------------------------------------------------------- sources
class Source:
    """One audio source (a stem or the mix) with a cached STFT at ~100 frames/s."""

    def __init__(self, role, audio, sr, name='', n_fft=2048):
        a = np.asarray(audio, dtype=np.float32)
        self.role, self.name, self.sr = role, name, int(sr)
        self.stereo = a if a.ndim == 2 else a[:, None]
        self.mono = self.stereo.mean(axis=1)
        self.n_fft = n_fft
        self.hop = int(round(sr / 100.0))
        self.rate = sr / float(self.hop)
        self._mag = None
        self._cache = {}

    @property
    def mag(self):
        if self._mag is None:
            self._mag = dsp.stft_mag(self.mono, self.n_fft, self.hop)
        return self._mag

    @property
    def n(self):
        return self.mag.shape[1]

    def band_power(self, lo, hi):
        k = ('p', lo, hi)
        if k not in self._cache:
            m = dsp.band_mask(self.sr, self.n_fft, lo, hi)
            self._cache[k] = (self.mag[m].astype(np.float64) ** 2).sum(axis=0) * (2.0 / (self.n_fft * 0.375 * self.n_fft))
        return self._cache[k]

    def band_flux(self, lo, hi, gamma=20.0, ref=None):
        """Spectral flux of a band; ref fixes the normalization (FX re-analysis keeps the original's)."""
        k = ('f', lo, hi, ref)
        if k not in self._cache:
            m = dsp.band_mask(self.sr, self.n_fft, lo, hi)
            sub = self.mag[m].astype(np.float64)
            r = (np.percentile(sub.max(axis=0), 99) + dsp.EPS) if ref is None else float(ref)
            self._cache[('fref', lo, hi)] = r
            lm = np.log1p(gamma * sub / r)
            fl = np.maximum(0.0, lm[:, 1:] - lm[:, :-1]).sum(axis=0)
            self._cache[k] = np.concatenate([[0.0], fl])
        return self._cache[k]

    def free(self):
        self._mag = None
        self._cache = {}


# --------------------------------------------------------------------------------------------- specs
def _spec(name, kind, source, low=20.0, high=20000.0, **kw):
    d = dict(HIT_DEFAULTS if kind == 'HITS' else LEVEL_DEFAULTS if kind == 'LEVEL' else GATE_DEFAULTS
             if kind == 'GATE' else {})
    d.update(name=name, kind=kind, source=source, low=float(low), high=float(high))
    d.update(kw)
    return d


def default_specs(roles, drumsep=False):
    """roles: list of roles present (MIX may or may not be among them). drumsep: the drum pieces (KICK, SNARE, HIHAT,
    TOMS, CYMBALS) are DrumSep's clean pieces of the drums stem: shorter gaps between hits, so a double kick or a
    blast beat at 250+ BPM keeps every hit."""
    rs = set(roles)
    stems = rs - {'MIX'}
    S = []
    if not stems:
        S += [_spec('kick', 'HITS', 'MIX', 30, 150, release=0.18, min_rise=3.0, min_gap=0.09),
              _spec('snare', 'HITS', 'MIX', 180, 2500, method='FLUX', release=0.2, min_rise=3.0,
                    reject=(30.0, 150.0, 4.0), min_gap=0.1),
              _spec('hats', 'HITS', 'MIX', 7000, 20000, method='FLUX', release=0.08, min_gap=0.05, min_rise=2.0),
              _spec('bass', 'LEVEL', 'MIX', 30, 250),
              _spec('mids', 'LEVEL', 'MIX', 250, 4000),
              _spec('highs', 'LEVEL', 'MIX', 4000, 16000),
              _spec('level', 'LEVEL', 'MIX'),
              _spec('mix', 'LEVEL', 'MIX')]
    else:
        if 'DRUMS' in rs:
            if 'KICK' not in rs:
                S.append(_spec('kick', 'HITS', 'DRUMS', 30, 150, release=0.18, min_rise=2.5))
            if 'SNARE' not in rs:
                S.append(_spec('snare', 'HITS', 'DRUMS', 180, 2500, release=0.2, min_rise=3.0,
                                reject=(30.0, 150.0, 4.0)))
            if 'HIHAT' not in rs:
                S.append(_spec('hats', 'HITS', 'DRUMS', 7000, 20000, method='FLUX', release=0.08, min_gap=0.05,
                                min_rise=2.0))
            S.append(_spec('drums', 'LEVEL', 'DRUMS'))
        gap = (lambda g, d: {'min_gap': g}) if drumsep else (lambda g, d: ({'min_gap': d} if d else {}))
        # DrumSep's pieces keep a little of the other drums (some 20-45 dB down): each piece's hits must reach a
        # level against the whole drums stem (measured on real songs: a tom piece's bleed sits 20-35 dB under the
        # kit's loud hits, its real hits within ~15 dB)
        fl = (lambda db: {'floor_src': 'DRUMS', 'floor_db': db}) if drumsep and 'DRUMS' in rs else (lambda db: {})
        if 'KICK' in rs:
            S.append(_spec('kick', 'HITS', 'KICK', 20, 250, release=0.18, **gap(0.045, None), **fl(26.0)))
        if 'SNARE' in rs:
            S.append(_spec('snare', 'HITS', 'SNARE', 150, 5000, release=0.2, **gap(0.06, None), **fl(26.0)))
        if 'HIHAT' in rs:
            S.append(_spec('hats', 'HITS', 'HIHAT', 3000, 20000, release=0.08, **gap(0.045, 0.05), **fl(34.0)))
        for r, nm in (('CYMBALS', 'cymbals'), ('TOMS', 'toms')):
            if r in rs:
                S.append(_spec(nm, 'HITS', r, release=0.35 if r == 'CYMBALS' else 0.2,
                               **gap(0.08 if r == 'CYMBALS' else 0.06, None),
                               **fl(30.0 if r == 'CYMBALS' else 16.0)))
        if 'BASS' in rs:
            S += [_spec('bass', 'LEVEL', 'BASS'), _spec('bass_hit', 'HITS', 'BASS', 20, 400, release=0.22, min_rise=3.0,
                        min_gap=0.1)]
        if 'VOCALS' in rs:
            S += [_spec('vocals', 'LEVEL', 'VOCALS'), _spec('vocals_gate', 'GATE', 'VOCALS')]
        for r in ('SYNTH', 'GUITAR', 'KEYS', 'OTHER', 'FX'):
            if r in rs:
                b = channel_base(r)
                S += [_spec(b, 'LEVEL', r), _spec(b + '_hit', 'HITS', r, 60, 12000, release=0.2, min_rise=3.0,
                                min_gap=0.1)]
        S.append(_spec('mix', 'LEVEL', 'MIX'))
    S.append(_spec('kick_acc', 'ACC', 'kick'))
    S += [_spec('beat', 'BEAT', 'beat'), _spec('beat_pulse', 'BEAT', 'beat'), _spec('bar_pulse', 'BEAT', 'beat'),
          _spec('bar', 'BEAT', 'beat')]
    return S


# --------------------------------------------------------------------------------------------- hits
def band_rise(src, lo, hi):
    """dB rise of a band's level over the previous two frames (half-wave rectified)."""
    k = ('r', lo, hi)
    if k not in src._cache:
        L = dsp.db(src.band_power(lo, hi))
        prev = np.maximum(np.concatenate([[L[0]], L[:-1]]), np.concatenate([[L[0], L[0]], L[:-2]]))
        src._cache[k] = np.maximum(0.0, L - prev)
    return src._cache[k]


def detect_hits(src, lo, hi, sensitivity=0.5, min_gap=0.08, method='MIX', db_range=30.0, curve=1.0,
                min_rise=2.5, reject=None, refs=None, out=None, floor=None):
    """Transients in a band -> (times [s], strengths 0..1).
    method: ENERGY (dB rise; pitch-swept 808s), FLUX (bin-wise spectral flux; snares in a mix), MIX (both).
    min_rise: a hit must raise the band level by at least this many dB (scaled by sensitivity).
    reject: (lo, hi, margin_db) - drop a hit when that other band rises more than margin_db above this one at the
    same moment (snare candidates that are really kick-beater clicks).
    floor: a level (dB, this band) a hit's body must reach: a drum piece's hits against the whole drums stem
    (DrumSep leaves the other drums in each piece some 20-45 dB down: no tom hits from the kick's bleed).
    refs: the normalization of an earlier detection (FX re-analysis: the processed sound is measured against the
    original, so a filtered-out band gives no hits); out: a dict that receives this detection's normalization."""
    rate = src.rate
    P = src.band_power(lo, hi)
    L = dsp.db(P)
    if refs:
        Lref = float(refs['Lref'])
    else:
        active = L[L > L.max() - 80.0]
        Lref = np.percentile(active, 99.5) if len(active) else L.max()
    on_e = band_rise(src, lo, hi)
    fl = src.band_flux(lo, hi, ref=refs.get('fref') if refs else None)
    used = {'Lref': float(Lref), 'fref': float(src._cache.get(('fref', lo, hi), 1.0))}

    def nz(v, key):
        if refs and key in refs:
            q = float(refs[key])
        else:
            q = np.percentile(v[v > 0], 90) if np.any(v > 0) else 1.0
        used[key] = float(q)
        return v / (q + dsp.EPS)
    if method == 'ENERGY':
        o = nz(on_e, 'q_e')
    elif method == 'FLUX':
        o = nz(fl, 'q_f')
    else:
        o = 0.5 * (nz(on_e, 'q_e') + nz(fl, 'q_f'))
    gate = L > (Lref - db_range)
    o = o * gate
    sens = float(np.clip(sensitivity, 0.0, 1.0))
    delta = 2.4 * (1.0 - sens) ** 1.5 + 0.15
    base = dsp.moving_median(o, int(0.4 * rate))
    spread = dsp.moving_average(np.abs(o - base), int(1.0 * rate))
    o99 = float(refs['o99']) if refs and 'o99' in refs else float(np.percentile(o, 99))
    used['o99'] = o99
    if out is not None:
        out.update(used)
    thr = base + delta * np.maximum(spread, 0.05 * o99)
    peaks = dsp.peak_pick(o, rate, thr, min_gap=min_gap)
    if not len(peaks):
        return np.zeros(0), np.zeros(0)
    w2 = 2
    r_at = np.array([on_e[max(0, p - w2):p + w2 + 1].max() for p in peaks])
    keep = r_at >= min_rise * (1.5 - sens)
    if reject:
        rr = band_rise(src, reject[0], reject[1])
        r_other = np.array([rr[max(0, p - w2):p + w2 + 1].max() for p in peaks])
        keep &= ~((r_other - r_at) > reject[2])
    peaks = peaks[keep]
    if not len(peaks):
        return np.zeros(0), np.zeros(0)
    # loudness right after the onset (the hit's body)
    w = max(1, int(0.03 * rate))
    Lpk = np.array([L[p:p + w + 1].max() for p in peaks])
    st = np.clip((Lpk - (Lref - db_range)) / db_range, 0.0, 1.0) ** max(curve, 0.05)
    keep = st > 0.05
    if refs and refs.get('Lfloor') is not None:
        floor = float(refs['Lfloor'])
    if floor is not None:
        used['Lfloor'] = float(floor)
        if out is not None:
            out.update(used)
        keep &= Lpk >= floor
    peaks, st = peaks[keep], st[keep]
    if len(st) or (refs and 'st90' in refs):
        s90 = float(refs['st90']) if refs and 'st90' in refs else max(float(np.percentile(st, 90)), 0.2)
        used['st90'] = s90
        if out is not None:
            out.update(used)
        st = np.clip(st / s90, 0.0, 1.0)
    return peaks / rate, st


def hit_floor(sp, sources):
    """The level a hit must reach (dB) for a spec with floor_src / floor_db (a drum piece measured against the
    whole drums stem): floor_db under that stem's loud level in the same band, scaled by Sensitivity (0.5: as set;
    1: half as far again, quieter hits count; 0: half of it). None without them."""
    fs = sp.get('floor_src')
    if not fs or sp.get('floor_db') is None or sources.get(fs) is None:
        return None
    L = dsp.db(sources[fs].band_power(sp['low'], sp['high']))
    act = L[L > L.max() - 80.0]
    ref = float(np.percentile(act, 99.5)) if len(act) else float(L.max())
    sens = float(np.clip(sp.get('sensitivity', 0.5), 0.0, 1.0))
    return ref - float(sp['floor_db']) * (0.5 + sens)


def floor_sources(specs):
    """The extra sources hit floors need (the drums stem for DrumSep's pieces)."""
    return {sp['floor_src'] for sp in specs if sp.get('kind') == 'HITS' and sp.get('floor_src')}


def hit_envelope(times, strengths, fps, n_frames, attack=0.0, release=0.2):
    """Frame values: the frame containing a hit = its strength (never later than the sound), then a decay that
    reaches ~0 after `release` s; attack > 0 ramps up over that pre-roll. Overlaps take the max."""
    out = np.zeros(n_frames)
    if not len(times):
        return out
    rel_f = max(release * fps, 1e-3)
    att_f = attack * fps
    n_rel = int(math.ceil(rel_f)) + 1
    n_att = int(math.ceil(att_f))
    for t, s in zip(times, strengths):
        i = int(math.floor(t * fps + 1e-6))
        if i >= n_frames:
            continue
        k = np.arange(n_rel)
        v = s * np.exp(-4.0 * k / rel_f) * (k <= rel_f)
        j1 = min(n_frames, i + n_rel)
        if i >= 0:
            out[i:j1] = np.maximum(out[i:j1], v[:j1 - i])
        if n_att > 0:
            ka = np.arange(1, n_att + 1)
            va = s * np.clip(1.0 - ka / max(att_f, 1e-6), 0.0, 1.0)
            idx = i - ka
            ok = (idx >= 0) & (idx < n_frames)
            out[idx[ok]] = np.maximum(out[idx[ok]], va[ok])
    return out


def accumulate(times, strengths, fps, n_frames, ease=0.15):
    """Running total (+strength per hit) with a short ease-out, for spins that keep going."""
    out = np.zeros(n_frames)
    if not len(times):
        return out
    f = np.arange(n_frames, dtype=np.float64)
    ef = max(ease * fps, 1.0)
    for t, s in zip(times, strengths):
        i = math.floor(t * fps + 1e-6)
        u = np.clip((f - i) / ef, 0.0, 1.0)
        out += s * (1.0 - (1.0 - u) ** 3) * (f >= i)
    return out


# --------------------------------------------------------------------------------------------- levels
def level_curve(src, lo, hi, fps, n_frames, attack=0.012, release=0.18, curve=1.4, db_range=36.0, ref=None):
    P = src.band_power(lo, hi) if (lo > 20.0 or hi < 20000.0) else (src.mag.astype(np.float64) ** 2).sum(axis=0) * \
        (2.0 / (src.n_fft * 0.375 * src.n_fft))
    L = dsp.db(P)
    if ref is None:
        active = L[L > L.max() - 70.0]
        ref = np.percentile(active, 99.5) if len(active) else L.max()
    v = np.clip((L - (ref - db_range)) / db_range, 0.0, 1.0)
    v = dsp.one_pole(v, src.rate, attack, release)
    v = dsp.to_video(v, src.rate, fps, n_frames, how='max')
    return np.clip(v, 0.0, 1.0) ** max(curve, 0.05), L, ref


def gate_curve(src, fps, n_frames, attack=0.05, release=0.35, db_range=24.0, lo=20.0, hi=20000.0, ref=None,
               out=None):
    _, L, ref = level_curve(src, lo, hi, fps, n_frames, ref=ref)
    if out is not None:
        out['ref'] = float(ref)
    on = (L > ref - db_range).astype(np.float64)
    # bridge gaps shorter than 0.25 s (breaths between words), drop blips shorter than 0.1 s
    k = int(0.25 * src.rate)
    on = (dsp.moving_max(on, 2 * k + 1) > 0.5).astype(np.float64)
    on = -dsp.moving_max(-on, 2 * k + 1)
    on = (dsp.moving_average(on, int(0.1 * src.rate)) > 0.5).astype(np.float64)
    v = dsp.to_video(on, src.rate, fps, n_frames, how='mean')
    return np.clip(dsp.one_pole(v, fps, attack, release), 0.0, 1.0)


# --------------------------------------------------------------------------------------------- beats
def beat_channels(beat_times, beat0_index, fps, n_frames, beats_per_bar=4, downbeats=None):
    """beat, beat_pulse, bar_pulse and bar per frame. downbeats: indices into beat_times of the bar lines (a tempo
    map's); None: every beats_per_bar beats through beat0_index."""
    from . import tempomap
    from .beats import beat_position
    t_end = (np.arange(n_frames) + 0.999) / fps
    beat = beat_position(t_end, beat_times, beat0_index)
    bt = np.asarray(beat_times, dtype=np.float64)
    if downbeats is None or not len(downbeats):
        downbeats = tempomap.regular_downbeats(len(bt), beat0_index, beats_per_bar)
    downs = set(int(x) for x in downbeats)
    bp = np.zeros(n_frames)
    barp = np.zeros(n_frames)
    if len(bt) >= 2:
        T = float(np.median(np.diff(bt)))
        for k, t in enumerate(bt):
            i = int(math.floor(t * fps + 1e-6))
            if i >= n_frames or i < 0:
                continue
            n_b = int(math.ceil(0.6 * T * fps)) + 1
            j = np.arange(n_b)
            v = np.clip(1.0 - j / (0.6 * T * fps), 0.0, 1.0) ** 2
            e = min(n_frames, i + n_b)
            bp[i:e] = np.maximum(bp[i:e], v[:e - i])
            if k in downs:
                n_r = int(math.ceil(T * fps)) + 1
                j = np.arange(n_r)
                v = np.clip(1.0 - j / (T * fps), 0.0, 1.0) ** 2
                e = min(n_frames, i + n_r)
                barp[i:e] = np.maximum(barp[i:e], v[:e - i])
    if len(bt) >= 2:
        bar = tempomap.at_times(t_end, bt, tempomap.bar_positions(len(bt), sorted(downs), beat0_index))
    else:
        bar = beat / float(max(1, beats_per_bar))
    return {'beat': beat, 'beat_pulse': bp, 'bar_pulse': barp, 'bar': bar}


# --------------------------------------------------------------------------------------------- top level
def quantize_hits(t, s, beat_times, div, strength=1.0, units=None, downbeats=None):
    """Logic's quantize for hits: pull each hit toward the nearest 1/div of a quarter note (div 1 = quarters, 2 =
    eighths, 4 = sixteenths, 3 / 6 = triplets) by `strength` (1 = right on the grid). The grid follows the beats
    (tracked tempo and tempo maps too). units: each beat's length in quarter notes (a tempo map's 7/8 counts
    eighths: 0.5; 2+2+3: 1, 1, 1.5), the grid then restarts on every bar line (downbeats); None: every beat is a
    quarter. Hits that land on the same grid point merge (the stronger one stays)."""
    t = np.asarray(t, dtype=np.float64)
    s = np.asarray(s, dtype=np.float64)
    bt = np.asarray(beat_times, dtype=np.float64)
    if div <= 0 or len(bt) < 2 or not len(t):
        return t, s
    if units is None:
        seg = np.arange(int(div), dtype=np.float64) / float(div)
        grid = np.concatenate([(bt[:-1, None] + np.diff(bt)[:, None] * seg[None, :]).ravel(), bt[-1:]])
        step = float(np.median(np.diff(bt))) / float(div)
    else:
        u = np.asarray(units, dtype=np.float64)[:len(bt) - 1]
        Q = np.concatenate([[0.0], np.cumsum(u)])
        d = sorted(set(int(x) for x in (downbeats if downbeats is not None and len(downbeats) else [0])
                       if 0 <= int(x) < len(bt)))
        starts = [Q[0]] + [Q[i] for i in d] + [Q[-1]]
        starts = sorted(set(starts))
        pts = []
        h = 1.0 / float(div)
        dq = [Q[i] for i in d] if d else [0.0]
        for a, b in zip(starts[:-1], starts[1:]):
            ref = max([x for x in dq if x <= a + 1e-9] or [dq[0]])
            k0 = int(math.ceil((a - ref) / h - 1e-6))
            q = ref + k0 * h
            while q < b - 1e-6:
                pts.append(q)
                q += h
        pts.append(Q[-1])
        grid = np.interp(np.array(sorted(set(np.round(pts, 9)))), Q, bt)
        step = float(np.median(np.diff(grid))) if len(grid) > 1 else 0.1
    inside = (t >= grid[0] - step) & (t <= grid[-1] + step)
    idx = np.clip(np.searchsorted(grid, t), 1, len(grid) - 1)
    left, right = grid[idx - 1], grid[idx]
    g = np.where(t - left <= right - t, left, right)
    tq = np.where(inside, t + float(strength) * (g - t), t)
    order = np.argsort(tq, kind='stable')
    tq, s = tq[order], s[order]
    if len(tq) > 1:
        keep = np.ones(len(tq), bool)
        for i in range(1, len(tq)):
            if tq[i] - tq[i - 1] < 1e-4:
                j = i - 1
                while j > 0 and not keep[j]:
                    j -= 1
                if s[i] > s[j]:
                    keep[j] = False
                else:
                    keep[i] = False
        tq, s = tq[keep], s[keep]
    return tq, s


def compute(specs, sources, fps, n_frames, beat_info, refs=None, out_refs=None):
    """sources: dict role -> Source. -> (values dict name -> float32[n_frames], meta dict name -> info).
    refs: {channel: normalization} from an earlier run (FX re-analysis); out_refs: filled with this run's."""
    vals, meta, hits = {}, {}, {}
    refs = refs or {}
    for sp in specs:
        k = sp['kind']
        nm = sp['name']
        if k == 'HITS':
            src = sources.get(sp['source'])
            if src is None:
                continue
            ro = {}
            t, s = detect_hits(src, sp['low'], sp['high'], sp['sensitivity'], sp['min_gap'], sp['method'],
                               sp['db_range'], sp['curve'], sp.get('min_rise', 2.5), sp.get('reject'),
                               refs=refs.get(nm), out=ro, floor=hit_floor(sp, sources))
            if out_refs is not None:
                out_refs[nm] = ro
            if sp.get('quantize'):
                from . import tempomap
                units = tempomap.beat_units(beat_info) if beat_info.get('tempo_map') else None
                t, s = quantize_hits(t, s, beat_info.get('beat_times', []), int(sp['quantize']),
                                     float(sp.get('q_strength', 1.0)), units=units,
                                     downbeats=beat_info.get('downbeats') if units is not None else None)
            hits[nm] = (t, s)
            vals[nm] = hit_envelope(t, s, fps, n_frames, sp['attack'], sp['release'])
            meta[nm] = dict(sp, hits=int(len(t)), hit_times=[round(float(x), 4) for x in t],
                            hit_strengths=[round(float(x), 3) for x in s])
        elif k == 'LEVEL':
            src = sources.get(sp['source'])
            if src is None:
                continue
            r0 = (refs.get(nm) or {}).get('ref')
            vals[nm], _, ref = level_curve(src, sp['low'], sp['high'], fps, n_frames, sp['attack'], sp['release'],
                                           sp['curve'], sp['db_range'], ref=r0)
            if out_refs is not None:
                out_refs[nm] = {'ref': float(ref)}
            meta[nm] = dict(sp)
        elif k == 'GATE':
            src = sources.get(sp['source'])
            if src is None:
                continue
            ro = {}
            vals[nm] = gate_curve(src, fps, n_frames, sp['attack'], sp['release'], sp['db_range'], sp['low'],
                                  sp['high'], ref=(refs.get(nm) or {}).get('ref'), out=ro)
            if out_refs is not None:
                out_refs[nm] = ro
            meta[nm] = dict(sp)
    for sp in specs:
        if sp['kind'] == 'ACC' and sp['source'] in hits:
            t, s = hits[sp['source']]
            vals[sp['name']] = accumulate(t, s, fps, n_frames)
            meta[sp['name']] = dict(sp)
    bc = beat_channels(beat_info['beat_times'], beat_info['beat0_index'], fps, n_frames,
                       beat_info.get('beats_per_bar', 4), beat_info.get('downbeats'))
    for sp in specs:
        if sp['kind'] == 'BEAT':
            vals[sp['name']] = bc[sp['name']]
            meta[sp['name']] = dict(sp)
    return {k: np.asarray(v, dtype=np.float32) for k, v in vals.items()}, meta
