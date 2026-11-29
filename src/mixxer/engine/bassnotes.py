"""Bass notes: the notes a bass stem plays, one at a time, and two channels made from them. Plain numpy.

Two ways to find the notes, one result: a list of notes (start s, end s, MIDI note, amplitude 0..1).

Basic Pitch  (Spotify's note model, nmp.onnx, when onnxruntime is installed and it's switched on)
  model      the stem, mono at 22050 Hz, cut into windows of 43844 samples (2 s) that overlap by 30 model frames,
             with half the overlap of silence in front; onnxruntime runs a batch of windows at a time and the
             outputs are stitched back as basic_pitch.inference does: 'note' (how sure each of the 88 piano keys
             sounds), 'onset' (a key starts) and 'contour' (thirds of a semitone), 86 frames a second
  notes      a straight port of basic_pitch.note_creation (the defaults of its predict()): an onset peak of 0.5 or
             more starts a note that lasts until its key's activation stays under 0.3 for 11 frames; onsets are also
             inferred where a key's activation jumps up; the 'melodia trick' then follows whatever is left from its
             strongest point both ways (notes that come in without an onset); notes of 11 frames (127.7 ms) or less
             are dropped; for the bass only 30..400 Hz counts
Own tracker  (no model needed: the fallback)
  spectrum   mono at 11025 Hz, a 186 ms window in a 4096-point FFT (2.7 Hz bins) every 128 samples (86 frames a
             second)
  salience   every candidate pitch from C1 to G4 in thirds of a semitone scores the weighted sum of its first five
             harmonics (1, 0.8, 0.64, 0.51, 0.41) in the compressed spectrum (magnitude ** 0.5), less when its
             fundamental is more than 18 dB under its strongest harmonic: a distorted power chord's root, fifth and
             octave are also harmonics 2, 3 and 4 of a 'note' an octave under the root that isn't there
  voiced     the low band (30..400 Hz) no more than 30 dB under its 90th percentile and a clear winner (its score
             at least 1.6 x the mean over all candidates)
  onsets     Mixxer's bass hits when they're given, else peaks of the low band's spectral flux (70 ms windows; each
             bin against the louder of its two frames before, as a low note's harmonics beat in so short a window)
             where the band gets at least 2 dB louder
  pitch      the best path through each voiced stretch's salience (Viterbi on each frame's log score against its
             best): staying costs nothing, a third of a semitone up or down 0.15, any other jump 1, nothing from a
             frame before an onset to 8 after it; then a 5-frame median
  notes      the pitch is cut at onsets, at voicing gaps and where it settles 0.75 semitone or more away from the
             note's median for 3 frames (after an onset that median counts from 5 frames on: the window still hears
             the note before); a piece under 60 ms joins the next one; a note's pitch is the median of its frames,
             its amplitude the low band's RMS against the loudest note's
The line     overlapping notes become one note at a time: the louder one stays (a tie: the lower one), and a note
             ends where the next one starts (notes overlapping by less than 30 ms simply follow each other)
Channels     bass_note   on each note's start frame its loudness ((amplitude / the loudest) ** 0.5), then an
                         exponential decay: 1/e of it `release` seconds later; a note never pulls it down
             bass_pitch  where the note sits in the song's bass range, 0..1, held until the next note starts: the
                         range is the notes' 5th to 95th percentile, widened to an octave or more
"""
import math
import os

import numpy as np

from . import audio_io, dsp

VERSION = 1

# ====================================================================================== Basic Pitch
BP_SR = 22050
BP_HOP = 256                            # FFT_HOP
BP_FPS = BP_SR // BP_HOP                # ANNOTATIONS_FPS: 86
BP_WINDOW_FRAMES = BP_FPS * 2           # ANNOT_N_FRAMES: 172 frames a window
BP_N_SAMPLES = BP_SR * 2 - BP_HOP       # AUDIO_N_SAMPLES: 43844 samples a window
BP_OVERLAP_FRAMES = 30
BP_OVERLAP = BP_OVERLAP_FRAMES * BP_HOP     # 7680 samples
BP_STEP = BP_N_SAMPLES - BP_OVERLAP     # 36164 samples from one window to the next
BP_INPUT = 'serving_default_input_2:0'
BP_OUTPUTS = (('note', 'StatefulPartitionedCall:1'), ('onset', 'StatefulPartitionedCall:2'),
              ('contour', 'StatefulPartitionedCall:0'))
MIDI_OFFSET = 21                        # key 0 = A0
MAX_FREQ_IDX = 87
ONSET_THRESH = 0.5                      # predict()'s defaults
FRAME_THRESH = 0.3
MIN_NOTE_MS = 127.7                     # = 11 frames
ENERGY_TOL = 11
MIN_FREQ, MAX_FREQ = 30.0, 400.0        # the bass

# ====================================================================================== the own tracker
OWN_SR = 11025
OWN_FFT = 4096                          # 2.7 Hz bins
OWN_WIN = 2048                          # the window inside it: 186 ms
OWN_HOP = 128                           # 86 frames a second
LEVEL_FFT = 768                         # 70 ms: the low band's level and onsets
PITCH_LO, PITCH_HI = 24, 67             # the candidates: C1 .. G4
STEPS = 3                               # candidates a semitone
HARMONICS = (1.0, 0.8, 0.64, 0.51, 0.41)
COMPRESS = 0.5                          # the spectrum's magnitude to this power
FUNDAMENTAL = 18.0                      # dB: a candidate whose fundamental is further under its strongest harmonic
                                        # scores less in proportion (a power chord isn't a note an octave lower)
LOW_BAND = (30.0, 400.0)
VOICE_DB = 30.0                         # voiced: the low band at most this far under its 90th percentile ...
CLEAR = 1.6                             # ... and the best candidate's score this many times the mean
JUMP = 1.0                              # the pitch path: a jump costs this ...
DRIFT = 0.15                            # ... a step of a third of a semitone this (slides, vibrato) ...
FREE = 8                                # ... and a jump nothing from a frame before an onset to this many after it
GUARD = 5                               # frames after an onset before its note's pitch counts for a pitch cut
SMOOTH = 5                              # frames: the pitch track's median
SPLIT = 0.75                            # semitones: a pitch change that starts a new note ...
SETTLE = 3                              # ... once it lasts this many frames
MIN_OWN = 0.06                          # s: a shorter piece joins the next one
SNAP = 0.06                             # s: a voiced stretch starting this close to an onset starts on it
ONSET_GAP = 0.07                        # s: onsets at least this far apart ...
MIN_RISE = 2.0                          # ... where the low band gets this many dB louder

# ====================================================================================== the line and the channels
LINE_TOL = 0.03                         # s: notes overlapping less than this follow each other (legato)
RELEASE = 0.25
NAMES = ('C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B')

_SESSIONS = {}


# ====================================================================================== small helpers
def hz_to_midi(f):
    """librosa.hz_to_midi: 12 x log2(f / 440) + 69."""
    return 12.0 * (np.log2(np.asarray(f, dtype=np.float64)) - np.log2(440.0)) + 69.0


def midi_to_hz(m):
    return 440.0 * 2.0 ** ((np.asarray(m, dtype=np.float64) - 69.0) / 12.0)


def note_name(m):
    """A MIDI note's name: 60 -> 'C4', 28 -> 'E1'."""
    m = int(round(float(m)))
    return '%s%d' % (NAMES[m % 12], m // 12 - 1)


def _clean(notes):
    """Notes as (start, end, MIDI int, amplitude) tuples, without empty or broken ones."""
    out = []
    for n in notes or []:
        t0, t1, m, a = float(n[0]), float(n[1]), int(round(float(n[2]))), float(n[3])
        if t1 > t0 and math.isfinite(t0) and math.isfinite(t1):
            out.append((t0, t1, m, a))
    return out


# ====================================================================================== Basic Pitch: the model
# the windowing and unwrap_output follow basic_pitch/inference.py, Apache-2.0, Copyright 2022 Spotify AB
def have_runtime():
    """Whether onnxruntime can be imported (Basic Pitch needs it)."""
    try:
        import onnxruntime  # noqa: F401
    except Exception:
        return False
    return True


def session(model_path, providers=None):
    """An onnxruntime session for the model (one is kept per model file and providers)."""
    import onnxruntime as ort
    prov = tuple(providers or ('CPUExecutionProvider',))
    key = (os.path.abspath(str(model_path)), prov)
    if key not in _SESSIONS:
        _SESSIONS[key] = ort.InferenceSession(str(model_path), providers=list(prov))
    return _SESSIONS[key]


def unwrap(output, n_samples):
    """basic_pitch.inference.unwrap_output: the windows' outputs [windows, 172, bins] -> [frames, bins], half the
    overlap cut from both ends of every window, trimmed to the audio's length (n_samples at 22050 Hz)."""
    n_olap = int(0.5 * BP_OVERLAP_FRAMES)
    if n_olap > 0:
        output = output[:, n_olap:-n_olap, :]
    n_out = int(np.floor(n_samples * (BP_FPS / BP_SR)))
    return output.reshape(output.shape[0] * output.shape[1], output.shape[2])[:n_out, :]


def model_activations(x, sr, model_path, batch=16, providers=None):
    """Basic Pitch's activations for a sound (any rate, mono or not) -> {'note', 'onset': [frames, 88],
    'contour': [frames, 264]} (float32, 86 frames a second), exactly as basic_pitch.inference.run_inference makes
    them; onnxruntime runs `batch` windows at a time."""
    y = dsp.resample(audio_io.to_mono(x), sr, BP_SR).astype(np.float32)
    n0 = len(y)
    y = np.concatenate([np.zeros(BP_OVERLAP // 2, dtype=np.float32), y])
    starts = np.arange(0, len(y), BP_STEP)
    if not n0:
        return {'note': np.zeros((0, 88), np.float32), 'onset': np.zeros((0, 88), np.float32),
                'contour': np.zeros((0, 264), np.float32)}
    sess = session(model_path, providers)
    names = [nm for _k, nm in BP_OUTPUTS]
    out = {k: [] for k, _nm in BP_OUTPUTS}
    for b in range(0, len(starts), max(1, int(batch))):
        st = starts[b:b + max(1, int(batch))]
        win = np.zeros((len(st), BP_N_SAMPLES, 1), dtype=np.float32)
        for j, s in enumerate(st):
            seg = y[s:s + BP_N_SAMPLES]
            win[j, :len(seg), 0] = seg
        for (k, _nm), v in zip(BP_OUTPUTS, sess.run(names, {BP_INPUT: win})):
            out[k].append(v)
    return {k: unwrap(np.concatenate(v), n0) for k, v in out.items()}


# ====================================================================================== Basic Pitch: the notes
# ported from basic_pitch/note_creation.py, Apache-2.0, Copyright 2022 Spotify AB
# (http://www.apache.org/licenses/LICENSE-2.0); scipy.signal.argrelmax and librosa's conversions done in numpy
def argrelmax(a):
    """scipy.signal.argrelmax(a, axis=0): strict local maxima along the first axis; the first and last rows never
    count (mode 'clip')."""
    a = np.asarray(a)
    m = np.zeros(a.shape, dtype=bool)
    if a.shape[0] >= 3:
        m[1:-1] = (a[1:-1] > a[:-2]) & (a[1:-1] > a[2:])
    return np.nonzero(m)


def inferred_onsets(onsets, frames, n_diff=2):
    """get_infered_onsets: onsets also where a key's activation jumps up (the smaller of its rise over 1 and 2
    frames, scaled to the onsets' peak); the larger of the two counts."""
    diffs = []
    for n in range(1, n_diff + 1):
        fa = np.concatenate([np.zeros((n, frames.shape[1])), frames])
        diffs.append(fa[n:, :] - fa[:-n, :])
    fd = np.min(diffs, axis=0)
    fd[fd < 0] = 0
    fd[:n_diff, :] = 0
    top = np.max(fd)
    if top > 0:                         # (the original divides by zero when nothing rises)
        fd = np.max(onsets) * fd / top
    return np.max([onsets, fd], axis=0)


def constrain_frequency(onsets, frames, max_freq, min_freq):
    """Zero the keys above max_freq and below min_freq (Hz; None: no limit), in place. (The key is clamped to
    0..88: in the original a limit under 26.7 Hz gives a negative index that cuts from the top.)"""
    if max_freq is not None:
        i = min(max(int(np.round(hz_to_midi(max_freq) - MIDI_OFFSET)), 0), frames.shape[1])
        onsets[:, i:] = 0
        frames[:, i:] = 0
    if min_freq is not None:
        i = min(max(int(np.round(hz_to_midi(min_freq) - MIDI_OFFSET)), 0), frames.shape[1])
        onsets[:, :i] = 0
        frames[:, :i] = 0
    return onsets, frames


def model_frames_to_time(n_frames):
    """Each model frame's time (s): frame x 256 / 22050 less the windows' offset (with Basic Pitch's 1.8 ms)."""
    original = (np.arange(n_frames) * BP_HOP).astype(int) / float(BP_SR)
    windows = np.floor(np.arange(n_frames) / BP_WINDOW_FRAMES)
    offset = (BP_HOP / BP_SR) * (BP_WINDOW_FRAMES - (BP_N_SAMPLES / BP_HOP)) + 0.0018
    return original - offset * windows


def _follow(col, i, stop, step, thresh, tol):
    """Walk a key's activations from frame i by `step` while i is short of `stop` and fewer than tol frames in a
    row fell under thresh -> (where it stopped, how many in a row were under)."""
    k = 0
    while (i < stop if step > 0 else i > stop) and k < tol:
        k = k + 1 if col[i] < thresh else 0
        i += step
    return i, k


def output_to_notes_polyphonic(frames, onsets, onset_thresh, frame_thresh, min_note_len, infer_onsets, max_freq,
                               min_freq, melodia_trick=True, energy_tol=ENERGY_TOL):
    """The model's activations [frames, 88] -> notes [(start frame, end frame, MIDI, amplitude)] in Basic Pitch's
    order (the onsets' notes from the last to the first, then the melodia trick's). The inputs are not changed."""
    n_frames = frames.shape[0]
    onsets, frames = constrain_frequency(np.array(onsets), np.array(frames), max_freq, min_freq)
    if infer_onsets:
        onsets = inferred_onsets(onsets, frames)
    peak_thresh_mat = np.zeros(onsets.shape)
    peaks = argrelmax(onsets)
    peak_thresh_mat[peaks] = onsets[peaks]
    t_idx, f_idx = np.where(peak_thresh_mat >= onset_thresh)
    remaining = np.zeros(frames.shape)
    remaining[:, :] = frames[:, :]
    notes = []
    for s, f in zip(t_idx[::-1], f_idx[::-1]):      # backwards in time
        s, f = int(s), int(f)
        if s >= n_frames - 1:
            continue
        i, k = _follow(remaining[:, f], s + 1, n_frames - 1, 1, frame_thresh, energy_tol)
        i -= k                                      # back to the last frame above the threshold
        if i - s <= min_note_len:
            continue
        remaining[s:i, max(f - 1, 0):min(f + 2, MAX_FREQ_IDX + 1)] = 0
        notes.append((s, i, f + MIDI_OFFSET, float(np.mean(frames[s:i, f]))))
    if melodia_trick and n_frames:
        # the strongest frame left first; every row's maximum is kept so finding it doesn't scan the whole matrix
        row_max = remaining.max(axis=1)
        while row_max.max() > frame_thresh:
            i_mid = int(np.argmax(row_max))
            f = int(np.argmax(remaining[i_mid]))
            remaining[i_mid, f] = 0
            col = remaining[:, f]
            fs = slice(max(f - 1, 0), min(f + 2, MAX_FREQ_IDX + 1))
            i, k = _follow(col, i_mid + 1, n_frames - 1, 1, frame_thresh, energy_tol)
            remaining[i_mid + 1:i, fs] = 0          # (the walk reads each frame before it's cleared)
            i_end, hi = i - 1 - k, i
            i, k = _follow(col, i_mid - 1, 0, -1, frame_thresh, energy_tol)
            remaining[i + 1:i_mid, fs] = 0
            i_start, lo = i + 1 + k, i + 1
            row_max[lo:hi] = remaining[lo:hi].max(axis=1)
            if i_end - i_start <= min_note_len:
                continue
            notes.append((i_start, i_end, f + MIDI_OFFSET, float(np.mean(frames[i_start:i_end, f]))))
    return notes


# ====================================================================================== Basic Pitch: everything
def decode(acts, onset_thresh=ONSET_THRESH, frame_thresh=FRAME_THRESH, min_note_ms=MIN_NOTE_MS, min_freq=MIN_FREQ,
           max_freq=MAX_FREQ, melodia_trick=True, infer_onsets=True):
    """Basic Pitch's activations -> notes [(start s, end s, MIDI, amplitude)] sorted by start (they can overlap)."""
    n = int(acts['note'].shape[0])
    if n == 0:
        return []
    min_len = int(np.round(min_note_ms / 1000.0 * (BP_SR / BP_HOP)))
    ev = output_to_notes_polyphonic(acts['note'], acts['onset'], onset_thresh, frame_thresh, min_len, infer_onsets,
                                    max_freq, min_freq, melodia_trick)
    ts = model_frames_to_time(acts['contour'].shape[0] if 'contour' in acts else n)
    return sorted((float(ts[a]), float(ts[b]), int(m), float(amp)) for a, b, m, amp in ev)


def model_notes(x, sr, model_path, batch=16, providers=None, **kw):
    """The notes Basic Pitch finds in a sound (see decode for the settings)."""
    return decode(model_activations(x, sr, model_path, batch, providers), **kw)


# ====================================================================================== the own tracker
def _spectra(y, n_fft, win, hop, n_bins, chunk=512):
    """Magnitude spectra of y, frames centred on k x hop (as dsp.stft_mag), a Hann window of `win` samples in the
    middle of n_fft, only the first n_bins -> yields (first frame, float32 [frames, n_bins]) a chunk at a time."""
    w = np.zeros(n_fft, dtype=np.float32)
    a = (n_fft - win) // 2
    w[a:a + win] = np.hanning(win + 1)[:-1]
    yp = np.pad(np.asarray(y, dtype=np.float32), (n_fft // 2, n_fft // 2 + n_fft))
    n = dsp.frame_count(len(y), hop)
    view = np.lib.stride_tricks.sliding_window_view(yp, n_fft)[::hop]
    for s in range(0, n, chunk):
        e = min(n, s + chunk)
        yield s, np.abs(np.fft.rfft(view[s:e] * w, axis=1)[:, :n_bins]).astype(np.float32)


def _plan(sr=OWN_SR, n_fft=OWN_FFT):
    """Where the salience reads the spectrum: a grid in thirds of a semitone from the lowest candidate to the
    highest one's fifth harmonic; each grid point reads the bins within a sixth of a semitone of it (their maximum)
    and the spectrum interpolated right at it (low down a bin is wider than the grid)."""
    top = PITCH_HI + 12.0 * math.log2(len(HARMONICS))
    m = PITCH_LO + np.arange(int(math.ceil((top - PITCH_LO) * STEPS)) + 2) / float(STEPS)
    df = sr / float(n_fft)
    b = midi_to_hz(m) / df
    k0 = np.floor(b).astype(np.int64)
    edges = np.ceil(midi_to_hz(np.r_[m - 0.5 / STEPS, m[-1] + 0.5 / STEPS]) / df).astype(np.int64)
    return {'k0': k0, 'a': (b - k0).astype(np.float32), 'edges': edges, 'wide': edges[1:] > edges[:-1],
            'n_bins': int(max(edges[-1], k0[-1] + 1)) + 2, 'n_cand': (PITCH_HI - PITCH_LO) * STEPS + 1,
            'offs': [int(round(12 * STEPS * math.log2(h + 1))) for h in range(len(HARMONICS))]}


def salience(M, plan):
    """Spectra [frames, bins] -> each candidate's score [frames, candidates]."""
    C = M ** COMPRESS
    k0, a = plan['k0'], plan['a']
    G = C[:, k0] * (1.0 - a) + C[:, k0 + 1] * a
    red = np.maximum.reduceat(C, plan['edges'], axis=1)[:, :len(k0)]
    G = np.where(plan['wide'], np.maximum(G, red), G)
    nc = plan['n_cand']
    S = np.zeros((len(M), nc), dtype=np.float32)
    top = np.zeros((len(M), nc), dtype=np.float32)
    for w, o in zip(HARMONICS, plan['offs']):
        S += w * G[:, o:o + nc]
        top = np.maximum(top, G[:, o:o + nc])
    if FUNDAMENTAL:                     # (in the compressed scale: 10 ** (-dB / 20 x COMPRESS))
        S *= np.minimum(G[:, :nc] / (top * 10.0 ** (-FUNDAMENTAL * COMPRESS / 20.0) + 1e-12), 1.0)
    return S


def _runs(mask):
    """[(start, end)] of the True stretches."""
    d = np.diff(np.concatenate([[0], np.asarray(mask, dtype=np.int8), [0]]))
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))


def _shift(a, k):
    """a's rows k later (the first row repeated in front)."""
    return np.concatenate([np.repeat(a[:1], k, axis=0), a])[:len(a)]


def own_track(x, sr):
    """The own tracker's frames -> dict: rate (frames a second; frame k at k / rate s), salience [frames,
    candidates], best (each frame's best candidate as MIDI), voiced, clear (the best score over the mean), level
    (dB, the low band), loud and flux (the low band's onset strength)."""
    y = dsp.resample(audio_io.to_mono(x), sr, OWN_SR)
    rate = OWN_SR / float(OWN_HOP)
    n = dsp.frame_count(len(y), OWN_HOP)
    # the low band's level and flux (70 ms windows); a low note's harmonics beat at its pitch in so short a window,
    # so its level wobbles frame to frame: each bin is measured against the louder of its two frames before
    f = dsp.fft_freqs(OWN_SR, LEVEL_FFT)
    band = np.where((f >= LOW_BAND[0] - 10.0) & (f <= LOW_BAND[1]))[0]
    Ml = np.concatenate([m for _s, m in _spectra(y, LEVEL_FFT, LEVEL_FFT, OWN_HOP, int(band[-1]) + 1, 4096)])
    Ml = Ml[:, band].astype(np.float64)
    level = dsp.db((Ml ** 2).sum(axis=1))
    ref = float(np.percentile(Ml.max(axis=1), 99)) + dsp.EPS
    L = np.log1p(20.0 * Ml / ref)
    prev = np.maximum(_shift(L, 1), _shift(L, 2))
    flux = np.maximum(0.0, L - prev).sum(axis=1)
    # the pitch (186 ms windows in a 4096-point FFT)
    plan = _plan()
    sal = np.zeros((n, plan['n_cand']), dtype=np.float32)
    for s, M in _spectra(y, OWN_FFT, OWN_WIN, OWN_HOP, plan['n_bins']):
        sal[s:s + len(M)] = salience(M, plan)
    clear = sal.max(axis=1) / (sal.mean(axis=1) + 1e-9)
    loud = level > max(float(np.percentile(level, 90)) - VOICE_DB, -100.0)
    return {'rate': rate, 'salience': sal, 'best': _refine(sal, np.argmax(sal, axis=1)),
            'voiced': loud & (clear >= CLEAR), 'clear': clear, 'level': level, 'flux': flux, 'loud': loud}


def _refine(S, c):
    """Candidates -> MIDI, each moved to the top of the parabola through its score and its neighbours'."""
    r = np.arange(len(S))
    nc = S.shape[1]
    y0, y1, y2 = S[r, np.maximum(c - 1, 0)], S[r, c], S[r, np.minimum(c + 1, nc - 1)]
    den = y0 - 2.0 * y1 + y2
    ok = (c > 0) & (c < nc - 1) & (den < -1e-12)
    off = np.zeros(len(S))
    off[ok] = np.clip(0.5 * (y0[ok] - y2[ok]) / den[ok], -0.5, 0.5)
    return PITCH_LO + (c + off) / float(STEPS)


def _path(L, free, jump=JUMP, drift=DRIFT):
    """The best way through a stretch of frames' scores L [frames, candidates] (log, 0 = the frame's best): staying
    costs nothing, a step to a neighbouring candidate `drift`, any other jump `jump` (nothing on the `free` frames)
    -> a candidate per frame (Viterbi)."""
    n, nc = L.shape
    idx = np.arange(nc)
    src_off = np.array([0, -1, 1])
    P = np.full((4, nc), -np.inf)
    back = np.zeros((n, nc), dtype=np.int16)
    D = L[0].astype(np.float64)
    for t in range(1, n):
        P[0] = D                                    # (ties keep to this order: stay, a step, a jump)
        P[1, 1:], P[2, :-1] = D[:-1] - drift, D[1:] - drift
        g = int(np.argmax(D))
        P[3] = D[g] - (0.0 if free[t] else jump)
        k = np.argmax(P, axis=0)
        back[t] = np.where(k == 3, g, idx + src_off[np.minimum(k, 2)])
        D = P[k, idx] + L[t]
        D -= D.max()
    c = np.empty(n, dtype=np.int64)
    c[-1] = int(np.argmax(D))
    for t in range(n - 1, 0, -1):
        c[t - 1] = back[t, c[t]]
    return c


def pitch_path(tr, onset_times=None):
    """The pitch (MIDI) on every voiced frame, nan elsewhere: the best path through each voiced stretch's salience
    (_path), free to jump from a frame before an onset to FREE after it, then a SMOOTH-frame median."""
    rate, S, v = tr['rate'], tr['salience'], tr['voiced']
    n = len(v)
    free = np.zeros(n, dtype=bool)
    for t in np.asarray(onset_times if onset_times is not None else [], dtype=np.float64):
        k = int(round(t * rate))
        free[max(0, k - 1):max(0, min(n, k + FREE + 1))] = True
    out = np.full(n, np.nan)
    h = SMOOTH // 2
    for a, b in _runs(v):
        L = np.log(np.maximum(S[a:b] / (S[a:b].max(axis=1, keepdims=True) + 1e-12), 1e-3))
        q = _refine(S[a:b], _path(L, free[a:b], JUMP, DRIFT))
        if b - a >= SMOOTH:
            q = np.median(np.lib.stride_tricks.sliding_window_view(np.pad(q, (h, h), mode='edge'), SMOOTH), axis=1)
        out[a:b] = q
    return out


def own_onsets(tr):
    """Onset times (s) from the low band's spectral flux: peaks above a running median + 1.5 x the running spread,
    ONSET_GAP apart, where the band is loud and gets MIN_RISE dB louder (its quietest of the 3 frames before
    against its loudest of the 4 from there)."""
    fl, rate, lev = tr['flux'], tr['rate'], tr['level']
    if len(fl) < 3:
        return np.zeros(0)
    base = dsp.moving_median(fl, int(0.3 * rate))
    spread = dsp.moving_average(np.abs(fl - base), int(1.0 * rate))
    p99 = float(np.percentile(fl, 99))
    thr = base + 1.5 * np.maximum(spread, 0.04 * p99)
    pk = dsp.peak_pick(np.where(tr['loud'], fl, 0.0), rate, thr, min_gap=ONSET_GAP)
    rise = np.array([lev[p:p + 4].max() - lev[max(0, p - 3):max(1, p)].min() for p in pk])
    return pk[rise >= MIN_RISE] / rate if len(pk) else np.zeros(0)


def _cuts(p, a, b, ons, start_t, onset_start, rate):
    """Where a voiced stretch [a, b) of the pitch track p is cut -> [(frame, time)]: its start (at start_t), every
    onset in ons ({frame: time}) at least MIN_OWN after the last cut, and every pitch change of SPLIT semitones or
    more that holds for SETTLE frames, measured against the note's median so far; after an onset that median
    counts from GUARD frames on (until then the window still hears the note before)."""
    min_len = max(2, int(round(MIN_OWN * rate)))
    cuts = [(a, start_t)]
    s0, r0, ref = a, (a + GUARD if onset_start else a), None
    for t in range(a + 1, b):
        if t in ons and t - s0 >= min_len:
            cuts.append((t, ons[t]))
            s0, r0, ref = t, t + GUARD, None
        elif t - r0 >= SETTLE and t + SETTLE <= b:
            if ref is None or (t - r0) % 8 == 0:
                ref = float(np.median(p[r0:t]))
            if abs(p[t] - ref) >= SPLIT - 0.25:         # (only then is the note's median worth measuring)
                ref = float(np.median(p[r0:t]))
                d = p[t:t + SETTLE] - ref
                if (np.all(d >= SPLIT) or np.all(d <= -SPLIT)) and np.ptp(p[t:t + SETTLE]) < SPLIT:
                    cuts.append((t, t / rate))
                    s0, r0, ref = t, t, None
    return cuts


def segment(tr, p, onset_times):
    """The pitch track p (MIDI on every voiced frame) cut into notes at the onsets, at voicing gaps and at pitch
    changes (_cuts) -> [(start s, end s, MIDI, amplitude)]. A voiced stretch starting within SNAP of an onset starts
    on it; a piece shorter than MIN_OWN joins the next one in its stretch (it keeps its start), the last one joins
    the one before, a stretch shorter than that is dropped."""
    rate, v = tr['rate'], tr['voiced']
    on = np.sort(np.asarray(onset_times if onset_times is not None else [], dtype=np.float64))
    of = np.round(on * rate).astype(np.int64)
    snap = int(round(SNAP * rate))
    notes = []
    for a, b in _runs(v):
        i0, i1 = np.searchsorted(of, a - snap), np.searchsorted(of, b)
        cand = list(zip(of[i0:i1].tolist(), on[i0:i1].tolist()))
        onset_start = bool(cand) and cand[0][0] <= a + snap
        start_t = cand.pop(0)[1] if onset_start else a / rate
        ons = {}
        for f, t in cand:
            if f > a and f not in ons:
                ons[f] = t
        cuts = _cuts(p, a, b, ons, start_t, onset_start, rate)
        pieces = [[c0, c1, t0, t1] for (c0, t0), (c1, t1) in zip(cuts, cuts[1:] + [(b, b / rate)])]
        i = 0
        while i < len(pieces):
            q = pieces[i]
            if q[3] - q[2] >= MIN_OWN or len(pieces) == 1:
                i += 1
            elif i + 1 < len(pieces):                   # into the next piece, keeping this start
                pieces[i + 1][0], pieces[i + 1][2] = q[0], q[2]
                del pieces[i]
            else:                                       # the last piece: into the one before
                pieces[i - 1][1], pieces[i - 1][3] = q[1], q[3]
                del pieces[i]
        for c0, c1, t0, t1 in pieces:
            if t1 - t0 < MIN_OWN or c1 <= c0:
                continue
            m = int(round(float(np.median(p[c0:c1]))))
            rms = math.sqrt(float(np.mean(10.0 ** (tr['level'][c0:c1] / 10.0))))
            notes.append([t0, t1, m, rms])
    top = max([q[3] for q in notes] or [1.0])
    return [(float(t0), float(t1), int(m), float(r / top) if top > 0 else 0.0) for t0, t1, m, r in notes]


def own_notes(x, sr, onset_times=None):
    """The own tracker's notes [(start s, end s, MIDI, amplitude)]. onset_times: where notes may start (Mixxer's
    bass hits); None: the low band's own onsets."""
    tr = own_track(x, sr)
    on = own_onsets(tr) if onset_times is None else np.asarray(onset_times, dtype=np.float64)
    return segment(tr, pitch_path(tr, on), on)


# ====================================================================================== the line
def _wins(n, p):
    """Whether note n beats note p: louder, or as loud and lower."""
    return (n[3], -n[2]) > (p[3], -p[2])


def bass_line(notes, tol=LINE_TOL):
    """Notes that may overlap -> one note at a time, sorted by start: where two overlap the louder one stays (a
    tie: the lower one) and the earlier one ends where the next one it keeps starts; notes overlapping by less
    than tol seconds simply follow each other (the earlier one trimmed)."""
    out = []
    for n in sorted(_clean(notes), key=lambda q: (q[0], -q[3], q[2])):
        if out and n[0] < out[-1][1] - tol:         # it starts while the kept note still sounds
            p = out[-1]
            if not _wins(n, p):
                continue
            out.pop()
            if n[0] - p[0] >= tol:                  # what's left of the earlier note before this one
                out.append((p[0], n[0], p[2], p[3]))
        elif out and n[0] < out[-1][1]:
            p = out.pop()
            out.append((p[0], n[0], p[2], p[3]))
        out.append(n)
    return out


# ====================================================================================== channels
def pitch_range(notes):
    """(lo, hi) MIDI: the notes' 5th and 95th percentile, widened evenly to an octave or more."""
    m = np.asarray([q[2] for q in notes], dtype=np.float64)
    if not len(m):
        return 28.0, 40.0
    lo, hi = (float(v) for v in np.percentile(m, [5.0, 95.0]))
    if hi - lo < 12.0:
        c = 0.5 * (lo + hi)
        lo, hi = c - 6.0, c + 6.0
    return lo, hi


def channels(notes, duration, fps, release=RELEASE):
    """The bass line of the notes as two channels, frame i at i / fps, ceil(duration x fps) + 1 frames ->
    {'bass_note', 'bass_pitch': float32 arrays, 'range': (lo, hi) MIDI}.
    bass_note   on the frame a note starts in (never after it): its loudness, (amplitude / the loudest) ** 0.5;
                then it decays to 1/e after `release` seconds (5 % after 3 x release); a quieter note on the way
                down doesn't pull it down
    bass_pitch  (MIDI - lo) / (hi - lo) clipped to 0..1, held from a note's start frame to the next one's (before
                the first note: the first note's)"""
    n = int(math.ceil(float(duration) * fps)) + 1
    line = bass_line(notes)
    lo, hi = pitch_range(line)
    note = np.zeros(n)
    pitch = np.zeros(n)
    if not line:
        return {'bass_note': note.astype(np.float32), 'bass_pitch': pitch.astype(np.float32), 'range': (lo, hi)}
    top = max(q[3] for q in line)
    idx = np.array([max(0, int(math.floor(q[0] * fps + 1e-6))) for q in line], dtype=np.int64)
    loud = np.array([(q[3] / top) ** 0.5 if top > 0 else 1.0 for q in line])
    hit = np.zeros(n)
    ok = idx < n
    np.maximum.at(hit, idx[ok], loud[ok])
    k = math.exp(-1.0 / max(float(release) * fps, 1e-6))
    v = 0.0
    for i in range(n):
        v = max(v * k, hit[i])
        note[i] = v
    val = np.clip((np.array([q[2] for q in line], dtype=np.float64) - lo) / (hi - lo), 0.0, 1.0)
    j = np.searchsorted(idx, np.arange(n), side='right') - 1
    pitch = val[np.maximum(j, 0)]
    return {'bass_note': note.astype(np.float32), 'bass_pitch': pitch.astype(np.float32), 'range': (lo, hi)}


def summary(notes, duration=None):
    """For the UI -> {'count', 'lo_name', 'hi_name', 'median_name', 'per_minute', 'lo', 'hi', 'median'}: the lowest,
    highest and median note and the notes a minute (over `duration`, else from the first note to the last)."""
    ns = _clean(notes)
    if not ns:
        return {'count': 0, 'lo_name': '', 'hi_name': '', 'median_name': '', 'per_minute': 0.0, 'lo': None,
                'hi': None, 'median': None}
    m = [q[2] for q in ns]
    span = float(duration) if duration else max(q[1] for q in ns) - min(q[0] for q in ns)
    med = int(round(float(np.median(m))))
    return {'count': len(ns), 'lo_name': note_name(min(m)), 'hi_name': note_name(max(m)),
            'median_name': note_name(med), 'per_minute': round(len(ns) / max(span / 60.0, 1e-9), 1),
            'lo': min(m), 'hi': max(m), 'median': med}


# ====================================================================================== either way
def detect(x, sr, model_path=None, use_model=True, onset_times=None, batch=16, providers=None):
    """The notes of a bass stem -> (notes, how): Basic Pitch when it's switched on, onnxruntime imports and the
    model file is there ('basic_pitch'), else the own tracker ('own', with the reason when the model was wanted)."""
    why = ''
    if use_model:
        if not model_path or not os.path.exists(str(model_path)):
            why = 'no Basic Pitch model'
        elif not have_runtime():
            why = 'onnxruntime is not installed'
        else:
            try:
                return model_notes(x, sr, model_path, batch, providers), 'basic_pitch'
            except Exception as e:
                why = 'Basic Pitch failed: %s' % e
    return own_notes(x, sr, onset_times), ('own (%s)' % why if why else 'own')
