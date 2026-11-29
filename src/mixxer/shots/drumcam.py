"""Drum Cam: a new Machine Shot on the drums' strong moments, laid on the song's bars.

  KICK   Kick Cuts         a cut where a kick lands on the 1 (on the bar line)
  SNARE  Snare Snaps       a cut on a snare hit near the bar line (the backbeat), on its beat
  FILLS  Fills & Crashes   a cut on the downbeat after a drum fill, on a crash, or where the drums come back in
  BUSY   Busier = Faster   kick cuts that come quicker as the drums get busier (Change Every is the slowest)

Change Every (keyframable along the song: Mixxer reads it on every bar line) sets how far apart the cuts are: 1, 2,
4, 8 or 16 bars, the Section (one shot per section) or the Whole Song (no cuts). The cuts sit on that grid, counted
from each section's first bar line; a grid point with no drum moment near it keeps the shot going (a breakdown stays
on one shot). A section always starts on a new shot, unless Change Every is Whole Song there.

Shots: every preset has three pools, by how hard the drums play over the cut against the song's own drums (low,
mid, high). The pools take turns and every other cut is mirrored, so a song always gets the same cut. Only shots
without cuts of their own and with a perspective lens are used: every cut you see is a drum moment.

Pure numpy: plain-Python tests run it too.
"""
import math

import numpy as np

PRESETS = [('KICK', 'Kick Cuts', 'A new shot where a kick lands on the 1'),
           ('SNARE', 'Snare Snaps', 'A new shot on a snare hit (the backbeat), on its beat'),
           ('FILLS', 'Fills & Crashes', 'A new shot after a drum fill, on a crash, or where the drums come back in'),
           ('BUSY', 'Busier = Faster', 'Kick cuts that come quicker the busier the drums get (Change Every is the '
                                       'slowest they go)')]
PRESET_NAMES = {k: lab for k, lab, _d in PRESETS}
SECTION, SONG = 100, 200
# (identifier, label, description, number): the number is what a keyframe of Change Every holds
EVERY = [('1', '1 Bar', 'At most a cut every bar', 1), ('2', '2 Bars', 'At most a cut every 2 bars', 2),
         ('4', '4 Bars', 'At most a cut every 4 bars', 4), ('8', '8 Bars', 'At most a cut every 8 bars', 8),
         ('16', '16 Bars', 'At most a cut every 16 bars', 16),
         ('SECTION', 'Section', 'One shot per section: a cut where each section starts', SECTION),
         ('SONG', 'Whole Song', 'No cuts: the shot keeps going (across sections too)', SONG)]
EVERY_NUM = {k: n for k, _l, _d, n in EVERY}
EVERY_KEY = {n: k for k, _l, _d, n in EVERY}
EVERY_NAMES = {n: lab for _k, lab, _d, n in EVERY}

# shots by how hard the drums play: perspective moves with no cuts of their own
POOLS = {
    'KICK': {'low': ['O1', 'O7', 'A36-1', 'O6', 'A8', 'T1'],
             'mid': ['A33', 'A26-2', 'A30-3', 'A9', 'W14', 'O2b-1', 'A37-1'],
             'high': ['W1', 'W4', 'A3', 'A24-6', 'O2b-2', 'W13', 'W16', 'C8']},
    'SNARE': {'low': ['O2', 'A8', 'T2', 'O3'],
              'mid': ['A39-1', 'A39-5', 'A3', 'W9', 'O2b-4'],
              'high': ['P5', 'C17-3', 'A28-4', 'W11', 'A39-1', 'C8']},
    'FILLS': {'low': ['O4', 'T4', 'O8', 'T8', 'P3'],
              'mid': ['A25-1', 'A26-1', 'A40', 'A35', 'W5', 'W6', 'A34'],
              'high': ['A24-6', 'A27-2', 'A37-2', 'A9b', 'A33', 'A37-5']},
    'BUSY': {'low': ['O1', 'A36-1', 'A36-2', 'O6', 'T1', 'O7'],
             'mid': ['A33', 'A26-2', 'A30-3', 'A9', 'W14', 'A25-2'],
             'high': ['W1', 'W4', 'A3', 'A24-6', 'C8', 'A39-1']},
}
THRESH = {'KICK': 0.12, 'SNARE': 0.12, 'FILLS': 0.5, 'BUSY': 0.12}
TOL = 0.045           # a hit this close to a bar line or beat is on it (seconds)


def all_codes():
    out = []
    for p in POOLS.values():
        for v in p.values():
            out += [c for c in v if c not in out]
    return out


def nearest_every(v):
    """A keyframe's value (a float) -> the Change Every number it means."""
    v = float(v)
    return min(EVERY_KEY, key=lambda n: abs(n - v))


def fmt_every(n):
    return EVERY_NAMES.get(int(n), '%g bars' % n)


# ====================================================================================== the drums
class Drums:
    """The song's drums: hit times and strengths per channel (kick, snare, hats, toms, cymbals) and the drums level
    over time (normalised to the song's loud end)."""

    def __init__(self, hits=None, level_t=None, level_v=None):
        self.hits = {}
        for k, (t, s) in (hits or {}).items():
            t = np.asarray(t, dtype=np.float64)
            s = np.asarray(s if s is not None and len(s) == len(t) else np.ones(len(t)), dtype=np.float64)
            o = np.argsort(t, kind='stable')
            self.hits[k] = (t[o], s[o])
        self.lt = np.asarray(level_t if level_t is not None else [], dtype=np.float64)
        lv = np.asarray(level_v if level_v is not None else [], dtype=np.float64)
        top = float(np.percentile(lv, 95)) if len(lv) else 1.0
        self.lv = np.clip(lv / max(top, 1e-6), 0.0, 1.5) if len(lv) else lv

    def get(self, ch):
        return self.hits.get(ch, (np.zeros(0), np.zeros(0)))

    def has(self, ch):
        return len(self.get(ch)[0]) > 0

    def count(self, ch, a, b):
        t = self.get(ch)[0]
        return int(np.searchsorted(t, b, 'left') - np.searchsorted(t, a, 'left'))

    def rate(self, a, b):
        """Drum hits a second over [a, b): kicks and snares, hats at half weight."""
        n = self.count('kick', a, b) + self.count('snare', a, b) + 0.5 * self.count('hats', a, b) + \
            self.count('toms', a, b)
        return n / max(b - a, 1e-6)

    def level(self, a, b):
        """How hard the drums play over [a, b) (0 = silent, 1 = the song's loud end)."""
        if len(self.lt):
            i0, i1 = np.searchsorted(self.lt, a, 'left'), np.searchsorted(self.lt, b, 'left')
            if i1 > i0:
                return float(np.mean(self.lv[i0:i1]))
            j = min(max(i0, 0), len(self.lv) - 1)
            return float(self.lv[j])
        # no drums level (a song without a drums stem): the hits instead (8 a second is loud)
        return float(min(1.2, self.rate(a, b) / 8.0))


def _in(t, a, b):
    return np.arange(np.searchsorted(t, a, 'left'), np.searchsorted(t, b, 'left'))


def _time_at_beat(G, beat):
    if getattr(G, 'steady', True):
        return G.beat0 + beat * 60.0 / G.bpm
    idx = np.arange(len(G.bt), dtype=np.float64) - G.b0
    if beat <= idx[0]:
        return float(G.bt[0] + (beat - idx[0]) * (G.bt[1] - G.bt[0]))
    if beat >= idx[-1]:
        return float(G.bt[-1] + (beat - idx[-1]) * (G.bt[-1] - G.bt[-2]))
    return float(np.interp(beat, idx, G.bt))


# ====================================================================================== drum moments
def _hit_near(D, G, ch, k, w, snap):
    """The best hit of a channel within w bars of bar line k: (cut time, score) or None. Hits close to the bar line
    count for more; snap: put the cut on the bar line ('bar') or on the hit's beat ('beat') when it is that close."""
    t, s = D.get(ch)
    if not len(t):
        return None
    tk = float(G.time_at_bar(k))
    a, b = float(G.time_at_bar(k - w)), float(G.time_at_bar(k + w))
    idx = _in(t, a - TOL, b + TOL)
    if not len(idx):
        return None
    half = max(0.5 * (b - a), 1e-6)
    sc = s[idx] * (1.0 - 0.6 * np.clip(np.abs(t[idx] - tk) / half, 0.0, 1.0))
    j = idx[int(np.argmax(sc))]
    th = float(t[j])
    if snap == 'bar' and abs(th - tk) <= TOL:
        th = tk
    elif snap == 'beat':
        nb = round(float(G.beats(th)))
        tb = _time_at_beat(G, nb)
        if abs(tb - th) <= TOL:
            th = tb
    return th, float(np.max(sc))


def _fill_near(D, G, k, w, q):
    """The strongest fill end, crash or drums coming back in on a bar line within w bars of bar line k:
    (time, kind, score) or None."""
    best = None
    for j in range(int(math.ceil(k - w - 1e-9)), int(math.floor(k + w + 1e-9)) + 1):
        tj = float(G.time_at_bar(j))
        bar_s = float(G.time_at_bar(j + 1)) - tj
        beat_s = bar_s / max(q, 1)
        cand = []
        ct, cs = D.get('cymbals')
        if len(ct):
            idx = _in(ct, tj - TOL, tj + TOL)
            if len(idx):
                cand.append((0.6 + 0.4 * float(cs[idx].max()), 'crash'))
        else:                                  # no Split Drums: a big hit in the hats band on the 1
            ht, hs = D.get('hats')
            idx = _in(ht, tj - TOL, tj + TOL)
            if len(idx) and float(hs[idx].max()) >= 0.85:
                cand.append((0.55 * float(hs[idx].max()), 'crash'))
        n_t = D.count('toms', tj - beat_s, tj - TOL)
        n_s = D.count('snare', tj - beat_s, tj - TOL)
        if n_t >= 2 or n_t + n_s >= 3:
            cand.append((0.85, 'fill'))
        pre, post = D.level(tj - bar_s, tj), D.level(tj, tj + bar_s)
        if post > 0.35 and pre < 0.35 * post:
            cand.append((0.95, 'entry'))
        if not cand:
            continue
        sc, kind = max(cand)
        sc -= 0.02 * abs(j - k)                # a tie: the one nearest the grid point
        if best is None or sc > best[2]:
            best = (tj, kind, sc)
    return best


def moment(D, G, preset, k, R, q=4):
    """A drum moment for a cut at grid point bar k (R bars apart): (time, kind, score) or None."""
    if preset in ('KICK', 'BUSY'):
        m = _hit_near(D, G, 'kick', k, min(0.25, R / 4.0), 'bar')
        return None if m is None or m[1] < THRESH[preset] else (m[0], 'kick', m[1])
    if preset == 'SNARE':
        m = _hit_near(D, G, 'snare', k, min(0.5, R / 4.0), 'beat')
        return None if m is None or m[1] < THRESH[preset] else (m[0], 'snare', m[1])
    if preset == 'FILLS':
        m = _fill_near(D, G, k, max(0.5, min(4.0, R / 2.0)), q)
        return None if m is None or m[2] < THRESH[preset] else m
    return None


def _busy_scale(D, G, B_lo, B_hi):
    """Bar -> how many times quicker Busier = Faster cuts there (1, 2 or 4): the drums' hit rate over the two bars
    before it against the song's own (its 40th and 75th percentiles)."""
    bars = np.arange(int(math.floor(B_lo)), int(math.ceil(B_hi)) + 1)
    rates = np.asarray([D.rate(float(G.time_at_bar(b - 2)), float(G.time_at_bar(b))) for b in bars])
    if not len(rates):
        return lambda b: 1.0
    p40, p75 = np.percentile(rates, 40), np.percentile(rates, 75)
    table = {int(b): (1.0 if r <= p40 else 2.0 if r <= p75 else 4.0) for b, r in zip(bars, rates)}
    return lambda b: table.get(int(b), 1.0)


# ====================================================================================== the cuts
def regions(sections):
    """Drum Cam sections that follow each other -> runs of sections (a run is cut as one)."""
    out = []
    for s in sorted(sections, key=lambda s: s['start']):
        if out and abs(out[-1][-1]['end'] - s['start']) < 0.05:
            out[-1].append(s)
        else:
            out.append([s])
    return out


def place(sections, G, D, every_at, q=4):
    """Where the cuts go. sections: [dict(start, end, preset, index)] (the Drum Cam sections, seconds); G: the song's
    grid (retime.Grid); D: Drums; every_at(t): Change Every at time t (bars, SECTION or SONG).
    -> clips [dict(start, end, index, preset, kind, bar)] in song order."""
    clips = []
    busy = None
    if any(s['preset'] == 'BUSY' for s in sections):
        busy = _busy_scale(D, G, min(float(G.bars(s['start'])) for s in sections),
                           max(float(G.bars(s['end'])) for s in sections))
    for reg in regions(sections):
        cuts = []                                  # (time, kind, section index, preset, grid bar)
        last_B = None
        for si, s in enumerate(reg):
            Bs = int(round(float(G.bars(s['start']))))
            Be = float(G.bars(s['end']))
            if si == 0 or every_at(s['start']) != SONG:
                c = (float(s['start']), 'section', s['index'], s['preset'], float(Bs))
                if cuts and float(G.bars(s['start'])) - float(G.bars(cuts[-1][0])) < 0.5:
                    cuts[-1] = c                   # (a section starting just after a cut: the section's)
                else:
                    cuts.append(c)
                last_B = float(Bs)
            k = Bs + 1
            while k <= Be - 0.5 + 1e-9:
                tk = float(G.time_at_bar(k))
                R = every_at(tk)
                if R >= SECTION:
                    k += 1
                    continue
                R = float(R)
                if s['preset'] == 'BUSY':
                    R = max(1.0, R / busy(k))
                    due = k - last_B >= R - 1e-6
                else:
                    due = k - last_B >= R - 1e-6 and abs((k - Bs) / R - round((k - Bs) / R)) < 1e-6
                if due:
                    m = moment(D, G, s['preset'], k, R, q)
                    if m is not None:
                        t = m[0]
                        Bt = float(G.bars(t))
                        if Bt - float(G.bars(cuts[-1][0])) >= 0.5 - 1e-6 and Be - Bt >= 0.5 - 1e-6:
                            cuts.append((t, m[1], s['index'], s['preset'], float(k)))
                            last_B = float(k)
                k += 1
        end = float(reg[-1]['end'])
        for i, (t, kind, idx, preset, B) in enumerate(cuts):
            t1 = cuts[i + 1][0] if i + 1 < len(cuts) else end
            if t1 - t > 1e-3:
                clips.append(dict(start=float(t), end=float(t1), index=int(idx), preset=preset, kind=kind, bar=B))
    return clips


def choose(clips, D, pools=None, have=None):
    """A shot for every clip: the preset's pool for how hard the drums play over it (low / mid / high), in turn, never
    the same shot twice in a row; every other clip mirrored. have(code) -> bool: shots that can be used."""
    pools = pools or POOLS
    turn = {}
    out = []
    for i, c in enumerate(clips):
        lv = D.level(c['start'], c['end'])
        tier = 'low' if lv < 0.35 else 'mid' if lv < 0.7 else 'high'
        pool = [x for x in pools[c['preset']][tier] if have is None or have(x)] or \
            [x for t in ('mid', 'low', 'high') for x in pools[c['preset']][t] if have is None or have(x)]
        if not pool:
            continue
        key = (c['preset'], tier)
        n = turn.get(key, 0)
        code = pool[n % len(pool)]
        if out and code == out[-1]['code'] and len(pool) > 1:
            n += 1
            code = pool[n % len(pool)]
        turn[key] = n + 1
        out.append(dict(c, code=code, mirror=bool(i % 2), tier=tier, level=round(lv, 3)))
    return out


def lap_bars(native_s, clip_bars, bar_s, fit=False, choices=(0.5, 1.0, 2.0, 4.0, 8.0, 16.0, 32.0)):
    """Bars per lap of a shot in a clip: the one nearest the shot's own speed; fit: the clip's own length when that
    keeps it between 0.4x and 2.5x its own speed (the whole move in every cut)."""
    if fit and clip_bars > 0:
        sp = native_s / max(clip_bars * bar_s, 1e-6)
        if 0.4 <= sp <= 2.5:
            return float(clip_bars)
    want = native_s / max(bar_s, 1e-6)
    return float(min(choices, key=lambda N: abs(math.log(N / max(want, 1e-6)))))
