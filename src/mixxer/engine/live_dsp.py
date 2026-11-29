"""Live analysis: what Mixxer bakes for a song, worked out a video frame at a time from a stream (the audio this Mac
is playing). Pure numpy, so it is tested outside Blender (tests/test_live_dsp.py).

Each frame gets, shaped like the baked data so every visualizer, environment, driver and Visual FX works:
  wave     the newest audio at 8 kHz (left, right, mono), normalized by a slow automatic gain
  spec     64 log-frequency bands, 0..1, with the analyzer tilt and peak hold of vizdata.spectrum
  ch       StemSync channels of a full mix: kick, snare, hats (hits: 1 on the frame of the sound, then a decay),
           bass, mids, highs, level, mix (levels), kick_acc, beat / beat_pulse / bar_pulse (from a live tempo),
           energy, drop, build, section, bright, width
Tempo: an autocorrelation of the onset strength over the last 8 s every second (70-185 BPM, a prior around 125),
held unless a new tempo is confirmed twice; the beat count is a phase-locked loop, so it never jumps back (the
camera's beat-synced orbits stay smooth) and locks to the onsets within a couple of bars.
"""
import math

import numpy as np

EPS = 1e-12
WAVE_SR = 8000
N_BANDS = 64


def _hann(n):
    return (0.5 - 0.5 * np.cos(2.0 * np.pi * np.arange(n) / n)).astype(np.float32)


def log_bank(sr, n_fft, n_bands=N_BANDS, fmin=30.0, fmax=16000.0):
    """Triangular log-frequency filters [bands, bins] and their centres (Hz) (as dsp.log_bank)."""
    f = np.fft.rfftfreq(n_fft, 1.0 / sr)
    fmax = min(fmax, sr * 0.5 * 0.98)
    edges = np.geomspace(fmin, fmax, n_bands + 2)
    W = np.zeros((n_bands, len(f)), np.float32)
    for b in range(n_bands):
        lo, c, hi = edges[b], edges[b + 1], edges[b + 2]
        up = (f - lo) / max(c - lo, EPS)
        dn = (hi - f) / max(hi - c, EPS)
        W[b] = np.clip(np.minimum(up, dn), 0.0, None)
        if W[b].sum() <= 0:                      # narrower than a bin: the nearest one
            W[b, int(np.argmin(np.abs(f - c)))] = 1.0
    W /= np.maximum(W.sum(axis=1, keepdims=True), EPS)
    return W, edges[1:-1]


class Ring:
    """A float32 ring of the last `n` samples (any number of channels)."""

    def __init__(self, n, ch):
        self.buf = np.zeros((n, ch), np.float32)
        self.n, self.w = n, 0          # w: samples written in all

    def push(self, x):
        x = np.asarray(x, np.float32)
        if x.ndim == 1:
            x = x[:, None]
        k = len(x)
        if k >= self.n:
            self.buf[:] = x[-self.n:]
            self.w += k
            return
        i = self.w % self.n
        e = min(self.n, i + k)
        self.buf[i:e] = x[:e - i]
        if e - i < k:
            self.buf[:k - (e - i)] = x[e - i:]
        self.w += k

    def last(self, k):
        k = int(min(k, self.n, self.w))
        if k <= 0:
            return np.zeros((0, self.buf.shape[1]), np.float32)
        i = self.w % self.n
        s = i - k
        if s >= 0:
            return self.buf[s:i].copy()
        return np.concatenate([self.buf[s:], self.buf[:i]])


class Hits:
    """Onsets of one band, like channels.detect_hits' MIX method a hop at a time: the onset strength is the band's
    level rise and its spectral flux (each against its recent peak); a hit is a rising edge of it over an adaptive
    threshold (the recent median and spread, and a share of the recent peak) that also raised the band's level by at
    least `min_rise` dB (a bass note changing pitch doesn't, a kick does), with a minimum gap. Its strength is the
    band's loudness against its recent top (db_range); the envelope is channels.hit_envelope's (strength on the
    frame, then exp(-4 k / release))."""

    def __init__(self, hop_rate, min_gap, release, min_rise=3.0, k=1.6, rel=0.3, db_range=30.0, peak_half_s=2.5):
        self.hop_rate, self.min_gap, self.release, self.min_rise, self.k = hop_rate, min_gap, release, min_rise, k
        self.rel, self.db_range = rel, db_range
        self.decay = 0.5 ** (1.0 / max(peak_half_s * hop_rate, 1.0))
        self.slow = 0.5 ** (1.0 / max(20.0 * hop_rate, 1.0))
        self.ema = 1.0 - math.exp(-1.0 / (0.75 * hop_rate))
        self.mean, self.dev = 0.0, 0.0
        self.prev = 0.0
        self.rises = [0.0, 0.0, 0.0]
        self.armed = 0
        self.last_t = -1e9
        self.q_f = 0.05
        self.q_e = 3.0
        self.peak = 0.5
        self.Lref = None
        self.env = 0.0
        self.count = 0

    def feed(self, flux, rise, level_db, t):
        """One hop: spectral flux, dB rise and level of the band at time t (s) -> strength of a new hit (0: none)."""
        self.q_f = max(flux, self.q_f * self.decay, 1e-3)
        self.q_e = max(rise, self.q_e * self.decay, 1.0)
        o = 0.5 * (flux / (0.5 * self.q_f) + rise / (0.5 * self.q_e))
        self.Lref = level_db if self.Lref is None else max(level_db, self.Lref - 0.5 / self.hop_rate)
        thr = max(self.mean + self.k * self.dev + 0.05, self.rel * self.peak)
        self.mean += (o - self.mean) * self.ema            # (about the last 0.75 s)
        self.dev += (abs(o - self.mean) - self.dev) * self.ema
        self.peak = max(o, self.peak * self.decay, 0.2)
        self.rises = self.rises[1:] + [rise]
        hit = 0.0
        if o > thr:
            if self.prev <= thr:
                self.armed = 4               # a rising edge: the level rise may take a few hops to show
            if self.armed > 0 and t - self.last_t >= self.min_gap and max(self.rises) >= self.min_rise:
                st = (level_db - (self.Lref - self.db_range)) / self.db_range
                hit = float(np.clip(st, 0.3, 1.0))
                self.last_t = t
                self.count += 1
                self.armed = 0
            else:
                self.armed -= 1
        else:
            self.armed = 0
        self.prev = o
        return hit

    def frame(self, strength, dt_frames, fps):
        """The envelope for this video frame (decay first, then any new hit)."""
        rel_f = max(self.release * fps, 1e-3)
        self.env *= math.exp(-4.0 * dt_frames / rel_f)
        if strength > 0:
            self.env = max(self.env, strength)
        return self.env


class Level:
    """A band's loudness, 0..1 (channels.level_curve): dB against a slowly falling reference, a one-pole attack /
    release, and a curve."""

    def __init__(self, db_range=36.0, attack=0.012, release=0.18, curve=1.4, fall_db_s=1.5):
        self.db_range, self.attack, self.release, self.curve, self.fall = db_range, attack, release, curve, fall_db_s
        self.ref = None
        self.v = 0.0

    def frame(self, power, dt):
        L = 10.0 * math.log10(power + EPS)
        if self.ref is None:
            self.ref = max(L, -60.0)
        self.ref = max(L, self.ref - self.fall * dt)
        x = min(max((L - (self.ref - self.db_range)) / self.db_range, 0.0), 1.0)
        tau = self.attack if x > self.v else self.release
        a = 1.0 - math.exp(-dt / max(tau, 1e-4))
        self.v += (x - self.v) * a
        return min(max(self.v, 0.0), 1.0) ** self.curve


class LiveAnalyzer:
    def __init__(self, rate, fps, n_bands=N_BANDS, wave_sr=WAVE_SR, fmin=30.0, fmax=16000.0, bpb=4, wave_hist_s=6.0):
        self.rate, self.fps, self.wave_sr, self.bpb = float(rate), float(fps), float(wave_sr), int(bpb)
        self.n_bands = n_bands
        # input history (stereo) and the continuous 8 kHz stream
        self.hist = Ring(int(self.rate * 4), 2)
        self.wave = Ring(int(self.wave_sr * max(wave_hist_s, 1.0)), 2)
        self.dec_pos = 0.0          # next 8 kHz output position, in input samples
        self.dec_tail = np.zeros((1, 2), np.float32)
        self.box = max(1, int(round(self.rate / self.wave_sr)))
        self.box_tail = np.zeros((self.box - 1, 2), np.float32)
        self.agc = 1e-3
        # onsets: hop ~10.7 ms at 48 kHz
        self.n_fft = 2048
        self.hop = 256 if self.rate > 30000 else 128
        self.hop_rate = self.rate / self.hop
        self.win = _hann(self.n_fft)
        f = np.fft.rfftfreq(self.n_fft, 1.0 / self.rate)
        self.bands_on = {'kick': (f >= 30) & (f <= 150), 'snare': (f >= 180) & (f <= 2500),
                         'hats': (f >= 7000) & (f <= 20000), 'all': (f >= 30) & (f <= 16000)}
        self.prev_log = None
        self.next_hop = self.n_fft      # sample index (absolute) where the next onset frame ends
        # (channels.default_specs for a full mix: kick 30-150 Hz, snare 180-2500 Hz, hats 7-20 kHz)
        self.hits = {'kick': Hits(self.hop_rate, 0.09, 0.18, min_rise=3.0, rel=0.3),
                     'snare': Hits(self.hop_rate, 0.10, 0.20, min_rise=3.0, rel=0.3),
                     'hats': Hits(self.hop_rate, 0.05, 0.08, min_rise=2.0, rel=0.25)}
        self.prev_L = {k: [None, None] for k in self.hits}
        self.pending = {k: 0.0 for k in self.hits}
        self.onset = np.zeros(int(self.hop_rate * 12), np.float32)     # tempo novelty, newest last
        self.kick_times = []
        self.kick_beats = []        # the beat count at each kick (on the grid: whole numbers)
        self.flux_peak = {k: 0.05 for k in ('kick', 'snare', 'all')}
        # spectrum
        self.s_fft = 4096
        self.s_win = _hann(self.s_fft)
        self.W, self.centers = log_bank(self.rate, self.s_fft, n_bands, fmin, fmax)
        self.tilt = (4.5 * np.log2(self.centers / 1000.0)).astype(np.float32)
        self.s_ref = None
        self.s_cur = np.zeros(n_bands, np.float32)
        fs = np.fft.rfftfreq(self.s_fft, 1.0 / self.rate)
        self.bands_lv = {'bass': (fs >= 30) & (fs <= 250), 'mids': (fs >= 250) & (fs <= 4000),
                         'highs': (fs >= 4000) & (fs <= 16000), 'level': (fs >= 20) & (fs <= 20000)}
        self.cent_mask = (fs >= 60) & (fs <= 12000)
        self.fs = fs
        self.levels = {k: Level() for k in ('bass', 'mids', 'highs', 'level')}
        self.bright = 0.0
        self.width = 0.0
        # tempo and beat
        self.bpm = 120.0
        self.bpm_conf = 0.0
        self.n_tempo = 0
        self._scores = (np.array([70.0, 185.0]), np.zeros(2))
        self.cand = None
        self.cand_n = 0
        self.H = None               # tempo evidence over the last seconds (see _update_tempo)
        self.h_decay = math.exp(-1.0 / 6.0)
        self._raw = self._scores
        self.factor = 1.0           # x2 / /2 from the user
        self.since_tempo = 0.0
        self.beat = 0.0
        self.trim = 0.0             # tempo correction from the phase lock (fraction)
        self.locked = 0.0
        self.down = np.zeros(self.bpb, np.float64)
        self.down_off = 0
        self.kick_acc_t = 0.0
        self.kick_acc = 0.0
        # energy / sections
        self.e_fast = None
        self.e_slow = None
        self.e_ref = None
        self.drop_on = False
        self.drop_v = 0.0
        self.e_hist = []
        self.t = 0.0                # audio time consumed (s)
        self.silent_for = 0.0

    # ------------------------------------------------------------------------------------ the 8 kHz stream
    def _decimate(self, x):
        """Box filter + linear interpolation to wave_sr, continuous across calls."""
        if self.box > 1:
            xx = np.concatenate([self.box_tail, x])
            c = np.cumsum(np.concatenate([np.zeros((1, 2), np.float32), xx]), axis=0, dtype=np.float64)
            y = ((c[self.box:] - c[:-self.box]) / self.box).astype(np.float32)
            self.box_tail = xx[-(self.box - 1):] if self.box > 1 else self.box_tail
        else:
            y = x
        # y[i] is the (filtered) input sample with absolute index g0 + i
        g0 = self.hist.w - len(x)
        step = self.rate / self.wave_sr
        yy = np.concatenate([self.dec_tail, y])          # yy[0] = sample g0 - 1
        pos = np.arange(self.dec_pos, g0 + len(y) - 1 + 1e-9, step)
        if len(pos):
            idx = pos - (g0 - 1)
            i0 = np.clip(np.floor(idx).astype(np.int64), 0, len(yy) - 1)
            i1 = np.clip(i0 + 1, 0, len(yy) - 1)
            fr = (idx - np.floor(idx)).astype(np.float32)[:, None]
            out = yy[i0] * (1.0 - fr) + yy[i1] * fr
            self.wave.push(out)
            self.dec_pos = float(pos[-1] + step)
        self.dec_tail = y[-1:].copy() if len(y) else self.dec_tail

    # ------------------------------------------------------------------------------------ onsets (hop rate)
    def _onsets(self, n_new):
        """Onset frames whose end fell inside the newest n_new samples."""
        w = self.hist.w
        ends = []
        while self.next_hop <= w:
            ends.append(self.next_hop)
            self.next_hop += self.hop
        if not ends:
            return
        if len(ends) > int(self.hop_rate * 3):        # after a stall: only the last 3 s
            ends = ends[-int(self.hop_rate * 3):]
        span = w - (ends[0] - self.n_fft)
        x = self.hist.last(span).mean(axis=1)
        if len(x) < span:                               # (the very start)
            x = np.concatenate([np.zeros(span - len(x), np.float32), x])
        base = w - span
        fr = np.stack([x[e - self.n_fft - base:e - base] for e in ends])
        mag = np.abs(np.fft.rfft(fr * self.win, axis=1)) / (self.n_fft / 4.0)
        lg = np.log1p(100.0 * mag)
        pw = mag.astype(np.float64) ** 2
        prev = self.prev_log if self.prev_log is not None else lg[0]
        d = np.maximum(np.diff(np.vstack([prev[None, :], lg]), axis=0), 0.0)     # flux per hop and bin
        self.prev_log = lg[-1]
        names = ('kick', 'snare', 'hats', 'all')
        FL = {k_: (d[:, self.bands_on[k_]].mean(axis=1) if self.bands_on[k_].any() else np.zeros(len(ends)))
              for k_ in names}
        LV = {k_: (10.0 * np.log10(pw[:, self.bands_on[k_]].sum(axis=1) + EPS) if self.bands_on[k_].any()
                   else np.full(len(ends), -120.0)) for k_ in names[:3]}
        lat = (self.n_fft / 2.0) / self.rate            # an onset frame is centred half a window before its end
        for j, e in enumerate(ends):
            t = e / self.rate - lat
            vals = {}
            for k_ in ('kick', 'snare', 'hats'):
                L = float(LV[k_][j])
                p1, p2 = self.prev_L[k_]
                rise = max(0.0, L - max(p1 if p1 is not None else L, p2 if p2 is not None else L))
                self.prev_L[k_] = [L, p1]
                vals[k_] = (float(FL[k_][j]), rise, L)
            fk, rk, Lk = vals['kick']
            fsn, rsn, Lsn = vals['snare']
            fh, rh, Lh = vals['hats']
            fa = float(FL['all'][j])
            hk = self.hits['kick'].feed(fk, rk, Lk, t)
            # a snare is not the kick's own attack spreading up (channels: reject=(30, 150, 4))
            hs = self.hits['snare'].feed(fsn, rsn if rk - rsn <= 4.0 else 0.0, Lsn, t)
            hh = self.hits['hats'].feed(fh, rh, Lh, t)
            for k_, h_ in (('kick', hk), ('snare', hs), ('hats', hh)):
                if h_ > 0:
                    self.pending[k_] = max(self.pending[k_], h_)
            if hk > 0:
                self.kick_times.append(t)
                self.kick_acc_t += hk
                b = self.beat_at(t)
                if b is not None:
                    ph = int(math.floor(b + 0.5)) % self.bpb
                    self.down *= 0.97
                    self.down[ph] += hk
                    self.kick_beats.append(b)
                    if len(self.kick_beats) > 512:
                        del self.kick_beats[:256]
            for k_, v_ in (('kick', fk), ('snare', fsn), ('all', fa)):
                self.flux_peak[k_] = max(v_, self.flux_peak[k_] * 0.9997)
            nov = (fk / self.flux_peak['kick'] + 0.7 * fsn / self.flux_peak['snare'] +
                   0.4 * fa / self.flux_peak['all'])
            self.onset[:-1] = self.onset[1:]
            self.onset[-1] = nov
        self.kick_times = [t for t in self.kick_times if t > self.t - 8.0]

    # ------------------------------------------------------------------------------------ tempo
    def _acf_tempo(self):
        o = self.onset[-int(self.hop_rate * 8):].astype(np.float64)
        if o.std() < 1e-6:
            return None
        o = o - o.mean()
        n = len(o)
        F = np.fft.rfft(o, 2 * n)
        r = np.fft.irfft(F * np.conj(F))[:n]
        r /= max(r[0], EPS)
        bpms = np.arange(70.0, 185.0, 0.25)
        L = 60.0 * self.hop_rate / bpms

        def at(lag):
            lag = np.asarray(lag)
            i0 = np.clip(np.floor(lag).astype(int), 0, n - 2)
            fr = lag - i0
            return r[i0] * (1 - fr) + r[i0 + 1] * fr
        sc = at(L) + 0.5 * at(2 * L) + 0.25 * at(4 * L) + 0.25 * at(np.maximum(L / 2.0, 1.0))
        prior = np.exp(-0.5 * (np.log2(bpms / 125.0) / 0.65) ** 2)
        s = sc * prior
        self._scores = (bpms, s)
        self._raw = (bpms, sc)
        i = int(np.argmax(s))
        conf = float((s[i] - np.median(s)) / (np.std(s) + EPS))     # how much the best stands out
        b = float(bpms[i])
        if 0 < i < len(s) - 1:                                        # between the 0.25 BPM steps
            den = s[i - 1] - 2 * s[i] + s[i + 1]
            if abs(den) > EPS:
                b += 0.25 * float(np.clip(0.5 * (s[i - 1] - s[i + 1]) / den, -0.5, 0.5))
        # drum & bass: 85-95 BPM with the double nearly as strong is 170-190 felt in half time
        if 80.0 <= b <= 95.0:
            j = int(np.argmin(np.abs(bpms - 2 * b)))
            if abs(bpms[j] - 2 * b) < 1.0 and sc[j] >= 0.7 * sc[i]:
                b = 2 * b
        return b, conf

    def _evidence_at(self, b):
        bpms, _ = self._raw
        if self.H is None or b < bpms[0] or b > bpms[-1]:
            return 0.0
        return float(np.interp(b, bpms, self.H))

    def _update_tempo(self):
        res = self._acf_tempo()
        if res is None:
            return
        b, conf = res
        # the evidence for each tempo over the last several seconds, without the prior (the prior picks the first
        # tempo; an established one isn't pushed toward 125 BPM by it), clear seconds counting more
        bpms, raw = self._raw
        e = np.maximum(raw - np.median(raw), 0.0)
        w = min(max((conf - 1.0) / 3.0, 0.0), 1.0)
        self.H = w * e if self.H is None else self.H * self.h_decay + w * e
        if conf < 2.0:
            return
        if self.n_tempo == 0:                 # the first estimate
            self.bpm, self.n_tempo, self.bpm_conf = b, 1, conf
            return
        self.n_tempo += 1
        if abs(b - self.bpm) / self.bpm < 0.03:
            self.bpm = 0.8 * self.bpm + 0.2 * b
            self.cand, self.cand_n = None, 0
            self.bpm_conf = conf
            return
        # another tempo: its evidence over the last seconds must beat the current one's clearly, in a row: a
        # nearby tempo (the next song, up to 10 % off) by 15 %, twice; the same music counted in double or half time
        # by 30 %, twice; another reading of the same groove (3:2, 4:3, 5:4: a syncopated drum & bass part heard at
        # 116 or 139 instead of 174) or anything else by 60 %, three times - the beat the camera turns to stays put
        # through a few ambiguous bars
        r = b / self.bpm
        if abs(r - 1.0) <= 0.10:
            margin, need = 1.15, 2
        elif any(abs(r - q) / q < 0.04 for q in (2.0, 0.5, 3.0, 1.0 / 3.0)):
            margin, need = 1.3, 2
        else:
            margin, need = 1.6, 3
        cur = self._evidence_at(self.bpm)
        best = self._evidence_at(b)
        if best < margin * max(cur, 1e-6):
            self.cand, self.cand_n = None, 0
            return
        if self.cand is not None and abs(b - self.cand) / self.cand < 0.03:
            self.cand_n += 1
        else:
            self.cand, self.cand_n = b, 1
        if self.cand_n >= need:
            self.bpm = b                    # a new tempo, confirmed
            self.trim = 0.0
            self.cand, self.cand_n = None, 0
            self.bpm_conf = conf

    def tempo(self):
        return self.bpm * self.factor

    def shown_bpm(self):
        return self.tempo() * (1.0 + self.trim)

    def _phase(self):
        """-> (fraction of the beat elapsed now, confidence) from a comb over the last 4 s of onsets."""
        P = 60.0 / (self.tempo() * (1.0 + self.trim)) * self.hop_rate      # beat period in onset frames
        if P < 4:
            return None
        o = self.onset[-int(self.hop_rate * 4):]
        n = len(o)
        phis = np.arange(int(P))
        ks = np.arange(8)
        idx = np.rint(n - 1 - phis[:, None] - ks[None, :] * P).astype(np.int64)
        w = np.exp(-ks * 0.15)[None, :] * (idx >= 0)
        sc = (o[np.clip(idx, 0, n - 1)] * w).sum(axis=1)
        if not len(sc):
            return None
        i = int(np.argmax(sc))
        conf = float((sc[i] - sc.mean()) / (sc.std() + EPS))
        lat = (self.n_fft / 2.0) / self.hop           # (onset frames lag the sound by half a window)
        return ((i + lat) / P) % 1.0, conf

    def beat_at(self, t):
        """The beat count at audio time t (s), from the current lock (t near now)."""
        return self.beat - (self.t - t) * self.shown_bpm() / 60.0

    # ------------------------------------------------------------------------------------ a video frame
    def step(self, x, dt_frames, k_wave=None):
        """x: the stereo audio [n, 2] that arrived since the last frame; dt_frames: video frames since then;
        k_wave: how many wave samples to return (default: dt_frames' worth).
        -> dict(wave=[k, 3] (left, right, mono) at wave_sr ending now, spec=[bands], ch={...}, bpm, level_db)."""
        x = np.asarray(x, np.float32)
        if x.ndim == 1:
            x = np.stack([x, x], axis=1)
        if len(x) > int(self.rate * 3):
            x = x[-int(self.rate * 3):]
        dt_frames = max(1, int(dt_frames))
        dt = len(x) / self.rate if len(x) else dt_frames / self.fps
        if len(x):
            self.hist.push(x)
            self._decimate(x)
            self._onsets(len(x))
        self.t += dt
        # tempo every second
        self.since_tempo += dt
        if self.since_tempo >= 1.0:
            self.since_tempo = 0.0
            self._update_tempo()
        # the beat count: phase-locked to the onsets (and a slow tempo trim from the phase error), never backwards
        adv = dt * self.tempo() * (1.0 + self.trim) / 60.0
        nb = self.beat + adv
        ph = self._phase()
        if ph is not None:
            frac_meas, conf = ph
            if conf > 1.5:
                err = ((frac_meas - (nb % 1.0)) + 0.5) % 1.0 - 0.5
                nb += 0.12 * err
                self.trim = float(np.clip(self.trim + 0.004 * err * dt * self.fps, -0.03, 0.03))
                self.locked = min(1.0, self.locked + 0.05)
            else:
                self.locked = max(0.0, self.locked - 0.02)
        self.beat = max(nb, self.beat + 0.25 * adv)
        # spectrum + levels from the newest 4096 samples
        h = self.hist.last(self.s_fft)
        if len(h) < self.s_fft:
            h = np.concatenate([np.zeros((self.s_fft - len(h), 2), np.float32), h])
        m = h.mean(axis=1)
        mw = m * self.s_win
        mag = np.abs(np.fft.rfft(mw)) / (self.s_fft / 4.0)
        P = mag.astype(np.float64) ** 2
        self.last_P = P                     # (v39: the FX Playlist presets' FX Drive reads these - fxdrive.Live)
        self.last_rms = float(np.sqrt(np.mean(mw.astype(np.float64) ** 2)))
        Lb = 10.0 * np.log10(self.W @ P + EPS) + self.tilt
        top = float(Lb.max())
        if self.s_ref is None:
            self.s_ref = max(top, -50.0)
        self.s_ref = max(top, self.s_ref - 1.0 * dt)
        v = np.clip((Lb - (self.s_ref - 60.0)) / 60.0, 0.0, 1.0).astype(np.float32)
        self.s_cur = np.maximum(v, self.s_cur - 1.6 * dt)
        ch = {}
        for k, msk in self.bands_lv.items():
            ch[k] = self.levels[k].frame(float(P[msk].sum()), dt)
        ch['mix'] = ch['level']
        rms_db = 10.0 * math.log10(float((h[-int(self.rate / self.fps):] ** 2).mean()) + EPS)
        # hits (on this frame), kick_acc
        for k, H in self.hits.items():
            ch[k] = H.frame(self.pending[k], dt_frames, self.fps)
            self.pending[k] = 0.0
        a = 1.0 - math.exp(-dt / 0.05)
        self.kick_acc += (self.kick_acc_t - self.kick_acc) * a
        ch['kick_acc'] = self.kick_acc
        # beat channels (channels.beat_channels' shapes)
        if self.down.max() > 0.5:
            self.down_off = int(np.argmax(self.down))
        fb = self.beat % 1.0
        ch['beat'] = self.beat
        ch['beat_pulse'] = max(0.0, 1.0 - fb / 0.6) ** 2
        bi = int(math.floor(self.beat))
        ch['bar_pulse'] = (1.0 - fb) ** 2 if (bi - self.down_off) % self.bpb == 0 else 0.0
        # brightness, width
        Pc = P[self.cent_mask]
        if Pc.sum() > EPS:
            c = float((Pc * self.fs[self.cent_mask]).sum() / Pc.sum())
            bv = min(max((math.log2(max(c, 60.0)) - math.log2(250.0)) / (math.log2(5000.0) - math.log2(250.0)),
                         0.0), 1.0)
        else:
            bv = 0.0
        self.bright += (bv - self.bright) * (1.0 - math.exp(-dt / 0.15))
        seg = h[-int(self.rate / self.fps):].astype(np.float64)
        mid, side = (seg[:, 0] + seg[:, 1]) * 0.5, (seg[:, 0] - seg[:, 1]) * 0.5
        em, es = float((mid ** 2).mean()), float((side ** 2).mean())
        wv = min(max((es / (em + es) if em + es > 1e-10 else 0.0) / 0.5, 0.0), 1.0)
        self.width += (wv - self.width) * (1.0 - math.exp(-dt / 0.2))
        ch['bright'], ch['width'] = self.bright, self.width
        # energy, drop, build
        e = rms_db
        self.e_fast = e if self.e_fast is None else self.e_fast + (e - self.e_fast) * (1.0 - math.exp(-dt / 0.6))
        self.e_slow = e if self.e_slow is None else self.e_slow + (e - self.e_slow) * (1.0 - math.exp(-dt / 3.0))
        self.e_ref = self.e_slow if self.e_ref is None else max(self.e_slow, self.e_ref - 0.15 * dt)
        energy = min(max((self.e_slow - (self.e_ref - 18.0)) / 18.0, 0.0), 1.0)
        kicks = sum(1 for t in self.kick_times if t > self.t - 4.0) / 4.0
        if not self.drop_on and energy > 0.78 and kicks > 1.0:
            self.drop_on = True
        elif self.drop_on and (energy < 0.6 or kicks < 0.4):
            self.drop_on = False
        tau = 0.25 if self.drop_on else 2.0
        self.drop_v += ((1.0 if self.drop_on else 0.0) - self.drop_v) * (1.0 - math.exp(-dt / tau))
        self.e_hist.append((self.t, energy))
        self.e_hist = [p for p in self.e_hist if p[0] > self.t - 6.0]
        slope = (energy - self.e_hist[0][1]) / max(self.t - self.e_hist[0][0], 1e-3) if self.e_hist else 0.0
        ch['energy'] = energy
        ch['drop'] = self.drop_v
        ch['build'] = min(max(slope * 6.0, 0.0), 1.0) * (1.0 - self.drop_v)
        ch['section'] = 0.0
        # the waveform: newest audio at wave_sr, automatic gain (slow), silence stays silent
        k = max(1, int(round(dt_frames / self.fps * self.wave_sr))) if k_wave is None else max(0, int(k_wave))
        blk = float(np.abs(x).max()) if len(x) else 0.0
        self.agc = max(blk, self.agc * math.exp(-dt / 8.0), 1e-4)
        if rms_db < -70.0:
            self.silent_for += dt
        else:
            self.silent_for = 0.0
        # bpm: the detected tempo (x2 / /2 applied); the beat count also follows the phase lock's small trim
        return {'wave': self.wave_newest(k), 'spec': self.s_cur.copy(), 'ch': ch, 'bpm': self.tempo(),
                'level_db': rms_db, 'locked': self.locked, 'silent_for': self.silent_for}

    def gain(self):
        """The waveform's automatic gain (0 while it is all but silent)."""
        return 1.0 / self.agc if self.agc > 2e-3 else 0.0

    def wave_newest(self, k):
        """The newest k samples of the 8 kHz stream [k, 3] (left, right, mono), at the current gain."""
        wv8 = self.wave.last(k)
        g = self.gain()
        wl = np.clip(wv8[:, 0] * g, -1.5, 1.5)
        wr = np.clip(wv8[:, 1] * g, -1.5, 1.5)
        wave = np.stack([wl, wr, (wl + wr) * 0.5], axis=1).astype(np.float32)
        if len(wave) < k:
            wave = np.concatenate([np.zeros((k - len(wave), 3), np.float32), wave])
        return wave

    def lookahead(self, k):
        """The newest k samples of the 8 kHz stream, mirrored in time: filler for the slots just after 'now' (a
        window reaching past the playhead shows a continuation, not silence)."""
        return self.wave_newest(k)[::-1].copy()


class BandWave:
    """A frequency band of the live waveform, for visualizers set to a stem (live audio is one mix): a linear-phase
    FIR band-pass (Hamming-windowed sinc, 161 taps at 8 kHz: about 10 ms late) and the band's own slow automatic gain.

      low / high   the band's edges in Hz (0: open)"""

    def __init__(self, rate, low=0.0, high=0.0, taps=161, max_gain=4.0):
        self.rate = float(rate)
        self.L = int(taps) | 1
        n = np.arange(self.L) - (self.L - 1) / 2.0
        win = np.hamming(self.L)

        def lp(fc):
            w = 2.0 * fc / self.rate
            return w * np.sinc(w * n) * win
        h = np.zeros(self.L)
        h[(self.L - 1) // 2] = 1.0                      # all-pass
        if high > 0:
            h = lp(high)
        if low > 0:
            h = h - lp(low)
        self.h = h.astype(np.float32)
        self.peak = 1e-3
        self.max_gain = max_gain

    def step(self, hist, k, dt):
        """hist: the newest mono samples of the stream (at the mix's gain), at least k + taps - 1 of them ->
        the band's newest k samples."""
        k = int(k)
        if k <= 0:
            return np.zeros(0, np.float32)
        need = k + self.L - 1
        x = np.asarray(hist, np.float32)[-need:]
        if len(x) < need:
            x = np.concatenate([np.zeros(need - len(x), np.float32), x])
        y = np.convolve(x, self.h, mode='valid')[-k:]
        self.peak = max(float(np.abs(y).max()) if len(y) else 0.0, self.peak * math.exp(-dt / 8.0), 1e-4)
        g = min(1.0 / self.peak, self.max_gain)
        return np.clip(y * g, -1.5, 1.5).astype(np.float32)


class LiveBuffers:
    """What live mode writes into the MX_DATA_* meshes. Frames [0 .. M] are the last `hist_s` seconds with 'now' at
    M, then `ahead` frames after it (now held); the visualizers' Start Frame is the playhead - M, so they read 'now'
    at the playhead whatever frame the timeline is on. The waveform: `wave_sr` samples with 'now' at
    ns = M * wave_sr / fps (then the newest samples mirrored)."""

    def __init__(self, fps, n_ch, hist_s=16.0, ahead=6, n_bands=N_BANDS, wave_sr=WAVE_SR):
        self.fps = float(fps)
        self.M = int(round(hist_s * self.fps))
        self.A = int(ahead)
        self.nF = self.M + 1 + self.A
        self.spf = float(wave_sr) / self.fps
        self.ns = int(math.floor(self.M * self.spf))
        self.nA = int(math.ceil(self.A * self.spf)) + 2
        self.nW = self.ns + 1 + self.nA
        self.C = np.zeros((int(n_ch), self.nF), np.float32)
        self.S = np.zeros((self.nF, int(n_bands)), np.float32)
        self.W = {k: np.zeros(self.nW, np.float32) for k in ('wave_mix', 'wave_mix_l', 'wave_mix_r')}
        self.acc = 0.0

    def wave_samples(self, d):
        """How many wave samples d more frames take (fractional samples per frame carried over)."""
        k = int(math.floor((self.acc + d) * self.spf)) - int(math.floor(self.acc * self.spf))
        self.acc += d
        return k

    def shift_frames(self, d, ch_vals, spec):
        """d frames went by: history moves back d frames (frames skipped in between hold the last values), the new
        values go in at 'now' and the frames after it."""
        M = self.M
        s = min(int(d), M + 1)
        C, S = self.C, self.S
        oc, osp = C[:, M].copy(), S[M].copy()
        if s <= M:
            C[:, :M + 1 - s] = C[:, s:M + 1]
            S[:M + 1 - s] = S[s:M + 1]
            if s > 1:
                C[:, M + 1 - s:M] = oc[:, None]
                S[M + 1 - s:M] = osp[None, :]
        else:
            C[:, :M] = oc[:, None]
            S[:M] = osp[None, :]
        C[:, M:] = np.asarray(ch_vals, np.float32)[:, None]
        S[M:] = np.asarray(spec, np.float32)[None, :]

    def push_wave(self, key, new, ahead=None):
        """The newest samples go in ending at 'now'; after it: `ahead`, or the newest mirrored."""
        if key not in self.W:
            self.W[key] = np.zeros(self.nW, np.float32)
        a = self.W[key]
        ns, k = self.ns, len(new)
        if k:
            k = min(k, ns + 1)
            a[:ns + 1 - k] = a[k:ns + 1]
            a[ns + 1 - k:ns + 1] = new[-k:]
        if ahead is None:
            ahead = a[ns + 1 - self.nA:ns + 1][::-1]
        a[ns + 1:] = ahead[:self.nA] if len(ahead) >= self.nA else np.pad(ahead, (0, self.nA - len(ahead)))


def frame_delta(f, last, frame_start, frame_end, max_jump=48):
    """Frames since the last live frame: through the loop point (frame_end -> frame_start) as a step forward; a
    jump back or far ahead (scrubbing) counts as one frame; the same frame again: 0."""
    if last is None:
        return 1
    if f == last:
        return 0
    d = f - last
    if d < 0 and last > frame_end - 60 and f < frame_start + 60:
        d += frame_end - frame_start + 1
    if d <= 0 or d > max_jump:
        d = 1
    return d
