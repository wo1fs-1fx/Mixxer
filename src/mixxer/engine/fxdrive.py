"""FX Drive (v39): the fifteen values the FX Playlist presets listen to, made from a song.

The 85 audio-reactive presets of FX Playlist Presets 1.15 (viz/fxplaylist.py) move only by the fifteen custom
properties of their `FX Drive` empty. They were tuned on values made the way their handoff describes ("Making the
values the way the demo does"), so Mixxer makes them the same way:

  every frame, the sound from that frame's start: a 2048-sample Hann window (1024 below 32 kHz)
  level           the window's loudness (RMS)
  bass, mid, high the spectrum's strength in 30-150 Hz, 300 Hz-3 kHz and 5-16 kHz
  s1 .. s8        eight octave bands from 40 Hz (s8 takes 5.12-16 kHz)
                  each divided by its own 98th percentile over the song (1 = loud for this song), then an instant
                  attack with a release (level 0.12 s, bass 0.10, mid 0.08, high 0.05, s1..s8 0.09 down to 0.055),
                  then raised to the power 0.85
  beat            1 on a beat - a sharp rise of the low band, helped by a rise of the level, that stands out from the
                  second around it, at least 0.18 s after the last - then e^(-t / 0.14 s)
  count           the beats so far (it steps)
  phase           the running total of level, scaled to gain half a unit a second on average (faster while loud);
                  192 comes off whenever it reaches 384 (192 further on, everything in the presets is where it was)

compute(x, sr, fps, n_frames) -> {name: float32[n_frames]}, pure numpy. The analysis job stores them in the song's
arrays.npz as fxp_<name> (analyze.py); a song analysed before v39 gets them the first time one of these presets is
put on it (for_cache: read the song again, compute, keep them in arrays.npz).

v40, on the beat ("seems off beat", on seven of the presets): the package's beat is a rise of the low band, and its
phase a running total of loudness, so its steps (Truchet's turns, the Automaton's ticks, the Cymatics' changes) fell
anywhere in the bar. The presets were made for a phase of one unit a bar (a quarter unit a beat; Truchet turns at
every quarter, the Automaton ticks four times a unit). Mixxer knows the song's beats and bar lines, so when it has
them (grid(): eight beats or more) the drive is put on them:

  beat            1 on the frame of each of the song's beats, then e^(-t / 0.14 s)
  count           the beats so far
  phase           a quarter unit a beat, whole units on the bar lines (0.25 x Mixxer's beat count from the first
                  downbeat, 4 added until the start is not below 0), between beats linear; wrapped as before
and four more values, for the presets changed in v40:
  snap            the phase moving on the beats: the quarter step taken in the first 35 % of each beat (smootherstep),
                  still between
  kick            1 (x the hit's strength) on the frame of each kick Mixxer heard, then e^(-t / 0.14 s)
  kcount          the kicks so far (those at least 0.35 strong)
  kago            seconds since the last strong kick (0.55 or more), up to 8
v42 (the user on Quasi: "can we time the shifts with the drum"):
  kstep           kcount moving on the kicks: each kick's step of 1 taken over the 0.15 s from its frame
                  (smootherstep; steps that overlap add up, so it never jumps)
Level, bass, mid, high and s1..s8 are as before. Without a grid (fewer than eight beats) the v39 values stay, and the
four new ones come from them (kick = beat).
"""
import json
import math
import os

import numpy as np

NAMES = ('level', 'bass', 'mid', 'high', 'beat', 'phase', 'count', 's1', 's2', 's3', 's4', 's5', 's6', 's7', 's8')
BANDS = {'bass': (30.0, 150.0), 'mid': (300.0, 3000.0), 'high': (5000.0, 16000.0)}
OCTAVES = (40.0, 80.0, 160.0, 320.0, 640.0, 1280.0, 2560.0, 5120.0, 16000.0)
RELEASE = {'level': 0.12, 'bass': 0.10, 'mid': 0.08, 'high': 0.05}
S_RELEASE = tuple(float(r) for r in np.linspace(0.09, 0.055, 8))
CURVE = 0.85
PCT = 98.0
BEAT_DECAY = 0.14           # s: beat = e^(-t / 0.14)
BEAT_GAP = 0.18             # s: no closer than this to the last beat
BEAT_AROUND = 1.0           # s: a beat stands out from the second around it
PHASE_RATE = 0.5            # units a second, on average
PHASE_WRAP, PHASE_ABOVE = 192.0, 384.0
VERSION = 1
# v40: on the song's beat grid
EXTRA = ('kick', 'kcount', 'kago', 'snap', 'kstep')
ALL = NAMES + EXTRA
GRID_MIN_BEATS = 8
PHASE_PER_BEAT = 0.25       # whole units on the bar lines
SNAP_IN = 0.35              # snap: the step in the first 35 % of the beat
KICK_COUNT_MIN = 0.35       # kcount counts kicks at least this strong
KICK_STRONG = 0.55          # kago: since the last kick at least this strong
KAGO_MAX = 8.0
KSTEP_IN = 0.15             # v42: kstep - each kick's step in 0.15 s


def _windows(x, sr, fps, n_frames, n):
    """[n_frames, n] views of x: frame i's window starts at round(i * sr / fps) (zeros past the end)."""
    xp = np.concatenate([np.asarray(x, np.float32), np.zeros(n + int(sr / fps) + 2, np.float32)])
    starts = np.round(np.arange(n_frames) * (sr / float(fps))).astype(np.int64)
    starts = np.minimum(starts, len(xp) - n)
    view = np.lib.stride_tricks.sliding_window_view(xp, n)
    return view, starts


def _measure(x, sr, fps, n_frames):
    """The raw per-frame measures: level (RMS) and the strength of each band (root of the summed power)."""
    n = 2048 if sr >= 32000 else 1024
    win = np.hanning(n + 1)[:-1].astype(np.float32)
    view, starts = _windows(x, sr, fps, n_frames, n)
    freqs = np.arange(n // 2 + 1) * (sr / float(n))
    masks = {k: (freqs >= lo) & (freqs < hi) for k, (lo, hi) in BANDS.items()}
    for i in range(8):
        lo, hi = OCTAVES[i], OCTAVES[i + 1]
        masks['s%d' % (i + 1)] = (freqs >= lo) & (freqs < (hi if i < 7 else hi + 1e-6))
    out = {k: np.zeros(n_frames, np.float64) for k in ('level',) + tuple(masks)}
    step = 2048
    for s in range(0, n_frames, step):
        e = min(n_frames, s + step)
        fr = view[starts[s:e]] * win
        out['level'][s:e] = np.sqrt(np.mean(fr.astype(np.float64) ** 2, axis=1))
        p = np.abs(np.fft.rfft(fr, axis=1)) ** 2
        for k, m in masks.items():
            out[k][s:e] = np.sqrt(p[:, m].sum(axis=1)) if m.any() else 0.0
    return out


def _norm(v):
    ref = float(np.percentile(v, PCT)) if len(v) else 0.0
    return v / ref if ref > 1e-12 else np.zeros_like(v)


def _release(v, fps, rel):
    """Rises at once, falls away with time constant `rel` (s)."""
    a = float(np.exp(-1.0 / (fps * rel)))
    y = np.empty_like(v)
    last = 0.0
    for i, x in enumerate(v):
        last = x if x > last else last * a
        y[i] = last
    return y


def _beats(low, lev, fps):
    """Frames of the beats: sharp rises of the low band (helped by the level's) that stand out from the second
    around them, at least BEAT_GAP apart."""
    n = len(low)
    if n < 3:
        return []
    rise = np.maximum(0.0, np.diff(low, prepend=low[:1])) + 0.5 * np.maximum(0.0, np.diff(lev, prepend=lev[:1]))
    w = max(3, int(round(BEAT_AROUND * fps)) | 1)
    k = np.ones(w) / w
    pad = np.pad(rise, (w // 2, w // 2), mode='reflect')
    mean = np.convolve(pad, k, mode='valid')[:n]
    sq = np.convolve(pad ** 2, k, mode='valid')[:n]
    std = np.sqrt(np.maximum(0.0, sq - mean ** 2))
    floor = 0.08 * max(float(np.percentile(rise, 99)), 1e-9)
    thr = np.maximum(mean + 1.0 * std, floor)
    gap = max(1, int(np.ceil(BEAT_GAP * fps - 1e-6)))
    out = []
    last = -10 ** 9
    for i in range(1, n):
        if rise[i] <= thr[i] or rise[i] < rise[i - 1] or (i + 1 < n and rise[i] < rise[i + 1]):
            continue
        if i - last < gap:
            if out and rise[i] > rise[out[-1]] and i - (out[-2] if len(out) > 1 else -10 ** 9) >= gap:
                out[-1] = last = i      # (a stronger rise just after: the beat is that one)
            continue
        out.append(i)
        last = i
    return out


def compute(x, sr, fps, n_frames):
    """The fifteen values for every frame of a song (x: mono samples at sr) -> {name: float32[n_frames]}."""
    fps = float(fps)
    n_frames = int(n_frames)
    return _finish(_measure(x, int(sr), fps, n_frames), fps, n_frames)


def _finish(raw, fps, n_frames):
    """From the raw measures to the fifteen values (normalised, released, curved; the beats, count and phase)."""
    normed = {k: _norm(v) for k, v in raw.items()}
    out = {}
    for k in ('level', 'bass', 'mid', 'high'):
        out[k] = _release(normed[k], fps, RELEASE[k]) ** CURVE
    for i in range(8):
        k = 's%d' % (i + 1)
        out[k] = _release(normed[k], fps, S_RELEASE[i]) ** CURVE
    bf = _beats(normed['bass'], normed['level'], fps)
    beat = np.zeros(n_frames)
    count = np.zeros(n_frames)
    if bf:
        idx = np.searchsorted(np.asarray(bf), np.arange(n_frames), side='right') - 1
        has = idx >= 0
        since = np.where(has, np.arange(n_frames) - np.asarray(bf)[np.maximum(idx, 0)], 0)
        beat = np.where(has, np.exp(-since / (fps * BEAT_DECAY)), 0.0)
        count = (idx + 1).astype(np.float64)
    out['beat'] = beat
    out['count'] = count
    lev = out['level']
    m = float(lev.mean()) if n_frames else 0.0
    step = (PHASE_RATE / fps / m) * lev if m > 1e-9 else np.full(n_frames, PHASE_RATE / fps)
    phase = np.concatenate([[0.0], np.cumsum(step)[:-1]]) if n_frames else np.zeros(0)
    out['phase'] = _wrap(phase)
    return {k: np.asarray(out[k], np.float32) for k in NAMES}


def _wrap(phase):
    """192 off whenever it reaches 384 (192 further on, everything in the presets is where it was)."""
    phase = np.asarray(phase, np.float64)
    over = phase >= PHASE_ABOVE
    if over.any():
        phase = np.where(over, phase - PHASE_WRAP * (np.floor((phase - PHASE_ABOVE) / PHASE_WRAP) + 1), phase)
    return phase


# ------------------------------------------------------------------------------------ v40: the song's beat grid
def snap_of(phase):
    """The phase moving on the beats: each quarter step taken in the first SNAP_IN of its beat (smootherstep)."""
    q = np.asarray(phase, np.float64) * 4.0
    k = np.floor(q)
    x = np.clip((q - k) / SNAP_IN, 0.0, 1.0)
    return (k + x * x * x * (x * (6.0 * x - 15.0) + 10.0)) / 4.0


def _pulse(frames_of, strengths, n, fps):
    """1 (x strength) on the frame of each hit, then e^(-t / BEAT_DECAY) - the stronger of two overlapping."""
    out = np.zeros(n)
    if not len(frames_of):
        return out
    rel = int(math.ceil(6.0 * BEAT_DECAY * fps)) + 1
    k = np.exp(-np.arange(rel) / (fps * BEAT_DECAY))
    for f, s in zip(frames_of, strengths):
        if 0 <= f < n:
            e = min(n, f + rel)
            out[f:e] = np.maximum(out[f:e], s * k[:e - f])
    return out


def _so_far(frames_of, n):
    """How many of these frames are at or before each frame."""
    if not len(frames_of):
        return np.zeros(n)
    return np.searchsorted(np.sort(np.asarray(frames_of)), np.arange(n), side='right').astype(np.float64)


def _ago(frames_of, n, fps):
    """Seconds since the last of these frames (KAGO_MAX before the first, and at most that)."""
    out = np.full(n, KAGO_MAX)
    if not len(frames_of):
        return out
    fr = np.sort(np.asarray(frames_of))
    idx = np.searchsorted(fr, np.arange(n), side='right') - 1
    has = idx >= 0
    out[has] = np.minimum(KAGO_MAX, (np.arange(n)[has] - fr[idx[has]]) / float(fps))
    return out


def _smoother(x):
    return x * x * x * (x * (6.0 * x - 15.0) + 10.0)


def _steps(frames_of, n, fps, secs=KSTEP_IN):
    """v42: how many of these frames are at or before each frame, each one's 1 coming in over `secs` from its own
    frame (smootherstep): a count that moves on smoothly and never jumps."""
    out = _so_far(frames_of, n)
    if not len(frames_of):
        return out
    w = max(float(secs) * float(fps), 1.0)
    reach = int(math.ceil(w))
    for f0 in np.asarray(frames_of, np.int64):
        for d in range(reach):
            f = f0 + d
            if 0 <= f < n:
                out[f] -= 1.0 - _smoother(min(1.0, (d + 1) / w))
    return out


def _kicks(info):
    """(times, strengths) of the kicks Mixxer heard in the song (its channels' meta), or None."""
    ch = (info.get('channels') or {}).get('kick') or {}
    t = ch.get('hit_times')
    if not t:
        return None
    s = ch.get('hit_strengths') or [1.0] * len(t)
    return np.asarray(t, np.float64), np.clip(np.asarray(s, np.float64), 0.0, 1.0)


def grid(info, fps, n_frames):
    """beat, count, phase and snap from the song's beat grid, kick, kcount and kago from its kicks
    -> {name: float32[n_frames]}, or None (fewer than GRID_MIN_BEATS beats: no grid)."""
    from .beats import beat_position
    b = info.get('beats') or {}
    bt = np.asarray(b.get('beat_times') or [], np.float64)
    fps = float(fps)
    n = int(n_frames)
    if len(bt) < GRID_MIN_BEATS or n <= 0:
        return None
    bf = np.floor(bt * fps + 1e-6).astype(np.int64)           # the frame each beat sounds in
    out = {'beat': _pulse(bf, np.ones(len(bf)), n, fps), 'count': _so_far(bf, n)}
    pos = beat_position((np.arange(n) + 0.999) / fps, bt, int(b.get('beat0_index') or 0))
    phase = PHASE_PER_BEAT * pos
    if phase[0] < 0.0:
        phase = phase + 4.0 * math.ceil(-phase[0] / 4.0)
    out['phase'] = _wrap(phase)
    out['snap'] = snap_of(out['phase'])
    kk = _kicks(info)
    if kk is None:                                           # (no kicks heard: the beats stand in)
        kf, ks = bf, np.ones(len(bf))
    else:
        kf, ks = np.floor(kk[0] * fps + 1e-6).astype(np.int64), kk[1]
    out['kick'] = _pulse(kf, ks, n, fps)
    out['kcount'] = _so_far(kf[ks >= KICK_COUNT_MIN], n)
    out['kago'] = _ago(kf[ks >= KICK_STRONG], n, fps)
    out['kstep'] = _steps(kf[ks >= KICK_COUNT_MIN], n, fps)
    return {k: np.asarray(v, np.float32) for k, v in out.items()}


def with_grid(vals, info, fps):
    """The values on the song's beat grid where it has one (grid()); without one, the four new values from the v39
    ones (kick = beat). -> vals, updated."""
    if vals is None:
        return None
    n = min(len(v) for v in vals.values())
    g = grid(info, fps, n) if info else None
    if g is not None:
        vals.update(g)
        return vals
    beat = np.asarray(vals['beat'], np.float64)[:n]
    bf = np.flatnonzero(beat >= 0.999)
    vals['kick'] = np.asarray(beat, np.float32)
    vals['kcount'] = np.asarray(_so_far(bf, n), np.float32)
    vals['kago'] = np.asarray(_ago(bf, n, fps), np.float32)
    vals['snap'] = np.asarray(snap_of(vals['phase'][:n]), np.float32)
    vals['kstep'] = np.asarray(_steps(bf, n, fps), np.float32)
    return vals


def summary(vals, fps):
    """A line for the log: beats a minute, phase at the end, how often each value is up."""
    n = len(vals['level'])
    secs = n / float(fps) if fps else 0.0
    beats = int(vals['count'][-1]) if n else 0
    return ('FX Drive: %d beats (%.0f a minute), phase 0 -> %.1f, level mean %.2f, bass %.2f, high %.2f'
            % (beats, beats * 60.0 / secs if secs else 0.0, float(vals['phase'][-1]) if n else 0.0,
               float(vals['level'].mean()), float(vals['bass'].mean()), float(vals['high'].mean())))


def from_arrays(arrays, fps, n_frames):
    """Without the song's audio (moved, or a cache from another Mac): the values worked out from what the cache
    keeps - the mix's 64-band spectrum (its tilt and dB scale undone) for the bands, Mixxer's mix level for level.
    Close to compute(), not the same (the spectrum is peak-held): the last resort."""
    sp = arrays.get('spec_mix')
    if sp is None:
        return None
    sp = np.asarray(sp, np.float64)[:n_frames]
    nb = sp.shape[1]
    centers = np.geomspace(30.0, 16000.0, nb + 1)
    centers = np.sqrt(centers[:-1] * centers[1:])
    p = 10.0 ** (((sp * 60.0 - 60.0) - 4.5 * np.log2(centers / 1000.0)[None, :]) / 10.0)
    p = np.where(sp > 0.0, p, 0.0)

    def band(lo, hi):
        m = (centers >= lo) & (centers < hi)
        return np.sqrt(p[:, m].sum(axis=1)) if m.any() else np.zeros(len(p))
    raw = {k: band(lo, hi) for k, (lo, hi) in BANDS.items()}
    for i in range(8):
        raw['s%d' % (i + 1)] = band(OCTAVES[i], OCTAVES[i + 1] + (1e-6 if i == 7 else 0.0))
    lev = arrays.get('ch_mix')
    raw['level'] = np.asarray(lev, np.float64)[:n_frames] if lev is not None else np.sqrt(p.sum(axis=1))
    n = min(len(v) for v in raw.values())
    return _finish({k: v[:n] for k, v in raw.items()}, float(fps), n)


# ------------------------------------------------------------------------------------ a song analysed before v39
def arrays_of(arrays):
    """{name: values} of an arrays.npz dict that holds them (fxp_<name>), else None."""
    if all(('fxp_' + k) in arrays for k in NAMES):
        return {k: np.asarray(arrays['fxp_' + k], np.float32) for k in NAMES}
    return None


def _mix_of(analysis_dir, info):
    from . import analyze
    paths = {s['role']: s.get('path') for s in info.get('sources', [])}
    if paths.get('MIX') and os.path.exists(paths['MIX']) and not info.get('mix_is_stem_sum'):
        items = [{'path': paths['MIX'], 'role': 'MIX'}]
    else:
        items = [{'path': p, 'role': r} for r, p in paths.items() if r != 'MIX' and p and os.path.exists(p)]
    if not items:
        return None
    tmp = os.path.join(analysis_dir, '_tmp')
    os.makedirs(tmp, exist_ok=True)
    srcs = analyze.load_sources(items, tmpdir=tmp)
    if not srcs:
        return None
    if 'MIX' in srcs:
        return srcs['MIX']
    analyze._align(srcs)
    return analyze._make_mix(srcs)


def for_cache(analysis_dir, keep=True):
    """The values for the song in this cache folder: from its arrays.npz, else made from its audio (and kept there
    when keep), then put on the song's beat grid (with_grid: v40) -> {name: values} or None (no audio to read)."""
    info = json.load(open(os.path.join(analysis_dir, 'analysis.json')))
    vals = _for_cache(analysis_dir, info, keep)
    return with_grid(vals, info, int(info['fps'])) if vals is not None else None


def _for_cache(analysis_dir, info, keep):
    p = os.path.join(analysis_dir, 'arrays.npz')
    z = np.load(p)
    try:
        vals = arrays_of({k: z[k] for k in z.files if k.startswith('fxp_')})
    finally:
        z.close()
    if vals is not None and len(vals['level']) == int(info['n_frames']):
        return vals                             # (kept values that no longer fit the song are made again)
    try:
        src = _mix_of(analysis_dir, info)
    except Exception as e:                      # (a file that will not decode: the cache's own arrays instead)
        print('Mixxer FX Drive: could not read the song again: %r' % e, flush=True)
        src = None
    if src is None:
        z = np.load(p)
        try:
            vals = from_arrays({k: z[k] for k in ('spec_mix', 'ch_mix') if k in z.files}, int(info['fps']),
                               int(info['n_frames']))
        finally:
            z.close()
        return vals                             # (not kept: the song's own sound makes better ones next time)
    vals = compute(src.mono, src.sr, int(info['fps']), int(info['n_frames']))
    if keep:
        try:
            z = np.load(p)
            arrays = {k: z[k] for k in z.files}
            z.close()
            arrays.update({'fxp_' + k: v for k, v in vals.items()})
            tmp = p + '.fxp.npz'
            np.savez(tmp, **arrays)
            os.replace(tmp, p)
        except OSError as e:
            print('Mixxer FX Drive: could not keep the values with the song: %r' % e, flush=True)
    return vals


# ------------------------------------------------------------------------------------ live mode
class Live:
    """The fifteen values a frame at a time from live audio (live.py): the same measures, release, curve, beats and
    clock as compute(), but each measure is divided by a running reference instead of the song's 98th percentile -
    0.85 x the loudest of the last half minute or so (falling 3 % a second), so 1 still means "loud for this music" -
    and a beat can only look back (a sharp rise that stands out from the second before it).

    step(P, freqs, win_rms, dt) -> {name: value}: P the power spectrum of the newest window, freqs its bins' Hz,
    win_rms the window's RMS, dt the seconds since the last step."""
    REF_FALL = 0.03
    REF_SHARE = 0.85
    MEAN_TAU = 30.0

    def __init__(self, fps=24.0):
        self.fps = float(fps)
        self.reset()

    def reset(self):
        self.ref, self.env, self.prev = {}, {}, {}
        self.rises = []
        self.t = 0.0
        self.last_beat = None
        self.count = 0
        self.phase = 0.0
        self.mean = 0.5
        self._mk = None
        self.kcount = 0
        self._kt = []                   # (v42: the counted kicks whose step is still moving - kstep)
        self._kick_t = -1e9
        self._kprev = 0.0
        self._lock_off = None           # (lock(): whole units added so the clock goes on from where it was)
        self._count_off = 0
        self._lock_ph = 0.0

    def _masks(self, freqs):
        if self._mk is None or self._mk[0] != len(freqs):
            f = np.asarray(freqs, np.float64)
            m = {k: (f >= lo) & (f < hi) for k, (lo, hi) in BANDS.items()}
            for i in range(8):
                m['s%d' % (i + 1)] = (f >= OCTAVES[i]) & (f < (OCTAVES[i + 1] + (1e-6 if i == 7 else 0.0)))
            self._mk = (len(freqs), m)
        return self._mk[1]

    def step(self, P, freqs, win_rms, dt):
        dt = max(float(dt), 1e-4)
        self.t += dt
        P = np.asarray(P, np.float64)
        raw = {'level': float(win_rms)}
        for k, m in self._masks(freqs).items():
            raw[k] = float(np.sqrt(P[m].sum())) if m.any() else 0.0
        fall = float(np.exp(-self.REF_FALL * dt))
        norm = {}
        for k, v in raw.items():
            r = self.ref.get(k, 0.0) * fall
            if v * self.REF_SHARE > r:
                r = v * self.REF_SHARE
            self.ref[k] = r
            norm[k] = v / r if r > 1e-9 else 0.0
        out = {}
        for k in ('level', 'bass', 'mid', 'high'):
            e = max(norm[k], self.env.get(k, 0.0) * float(np.exp(-dt / RELEASE[k])))
            self.env[k] = e
            out[k] = e ** CURVE
        for i in range(8):
            k = 's%d' % (i + 1)
            e = max(norm[k], self.env.get(k, 0.0) * float(np.exp(-dt / S_RELEASE[i])))
            self.env[k] = e
            out[k] = e ** CURVE
        # a beat: the low band's rise (and half the level's) standing out from the second before it
        rise = max(0.0, norm['bass'] - self.prev.get('bass', 0.0)) + \
            0.5 * max(0.0, norm['level'] - self.prev.get('level', 0.0))
        self.prev = {'bass': norm['bass'], 'level': norm['level']}
        past = [r for t, r in self.rises if t > self.t - BEAT_AROUND]
        long_ = [r for t, r in self.rises]
        thr = (float(np.mean(past)) + float(np.std(past))) if len(past) >= 3 else 0.5
        thr = max(thr, 0.08 * (max(long_) if long_ else 0.0))
        if rise > thr and rise > 1e-3 and (self.last_beat is None or self.t - self.last_beat >= BEAT_GAP):
            self.last_beat = self.t
            self.count += 1
        self.rises.append((self.t, rise))
        self.rises = [p for p in self.rises if p[0] > self.t - 8.0]
        out['beat'] = float(np.exp(-(self.t - self.last_beat) / BEAT_DECAY)) if self.last_beat is not None else 0.0
        out['count'] = float(self.count)
        # the clock: level's running total, half a unit a second on average
        a = 1.0 - float(np.exp(-dt / self.MEAN_TAU))
        self.mean += (out['level'] - self.mean) * a
        self.phase += PHASE_RATE * dt * out['level'] / max(self.mean, 0.05)
        if self.phase >= PHASE_ABOVE:
            self.phase -= PHASE_WRAP * (int((self.phase - PHASE_ABOVE) // PHASE_WRAP) + 1)
        out['phase'] = self.phase
        # v40: the four new values from these (kick = beat), until lock() puts them on the live tempo
        if out['beat'] >= 0.999 and self.t - self._kick_t > 1e-6:
            self.kcount += 1
            self._kt.append(self.t)
            self._kick_t = self.t
        out['kick'] = out['beat']
        out['kcount'] = float(self.kcount)
        out['kago'] = min(KAGO_MAX, self.t - self._kick_t) if self._kick_t > -1e8 else KAGO_MAX
        out['snap'] = float(snap_of(self.phase))
        out['kstep'] = self._kstep()
        return out

    def _kstep(self):
        """v42: kcount with its newest steps still moving, each over KSTEP_IN from its kick (as _steps for a song)."""
        self._kt = [tk for tk in self._kt if self.t - tk < KSTEP_IN]
        v = float(self.kcount)
        for tk in self._kt:
            v -= 1.0 - _smoother(min(1.0, (self.t - tk) / KSTEP_IN + 1.0 / (self.fps * KSTEP_IN)))
        return v

    def lock(self, out, ch_beat, bpm, kick):
        """v40: once Mixxer's live tempo has locked on, the beat, count, phase and snap from its beat clock (ch_beat:
        the beat count, phase-locked, never going back) and the kick values from its kick hits (kick: the live kick
        channel, 1 on the frame of a hit then falling) - the same as grid() does for a song. -> out, updated."""
        b = float(ch_beat)
        k = math.floor(b)
        since = (b - k) * 60.0 / max(float(bpm), 30.0)
        out['beat'] = float(np.exp(-since / BEAT_DECAY))
        ph = PHASE_PER_BEAT * b
        if self._lock_off is None:      # (the first locked frame: the clock and the count go on from where they were
            self._lock_off = max(0.0, float(math.ceil(self.phase - ph - 1e-9)))     # - whole units, so the bar lines
            self._count_off = max(0, self.count - k)                               # stay on whole units - never back)
        ph = max(ph + self._lock_off, self._lock_ph)
        self._lock_ph = ph
        out['count'] = float(k + self._count_off)
        if ph >= PHASE_ABOVE:
            ph -= PHASE_WRAP * (int((ph - PHASE_ABOVE) // PHASE_WRAP) + 1)
        out['phase'] = ph
        out['snap'] = float(snap_of(ph))
        kick = float(kick)
        if kick > self._kprev + 0.2 and kick >= KICK_COUNT_MIN:        # (a new hit: the channel jumped up)
            self.kcount += 1
            self._kt.append(self.t)
            if kick >= KICK_STRONG:
                self._kick_t = self.t
        self._kprev = kick
        out['kick'] = min(1.0, kick)
        out['kcount'] = float(self.kcount)
        out['kago'] = min(KAGO_MAX, self.t - self._kick_t) if self._kick_t > -1e8 else KAGO_MAX
        out['kstep'] = self._kstep()
        return out
