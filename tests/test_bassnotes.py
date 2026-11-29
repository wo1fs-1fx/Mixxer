"""Plain-Python test (numpy only) of the bass notes (engine/bassnotes.py): the own tracker on a synthetic bass line
written out note by note (E1, A1, D2, G2, a 16th-note run, legato notes, a 2-semitone slide, rests, a quieter note,
low and high notes, saw and sine tones with decaying envelopes over white noise at -50 dB); Basic Pitch's note
decoding (the numpy port) on small hand-made activations (an onset and its sustain, inferred onsets, the frequency
limits, the melodia trick, the minimum note length), scipy's argrelmax semantics, the model's frame times and
unwrapping; the bass line's overlap rules; the bass_note / bass_pitch channels and the summary; and, only when
onnxruntime imports and MX_BP_MODEL points to Basic Pitch's nmp.onnx, the real model on the synthetic line.

    python3 test_bassnotes.py <src_dir>
"""
import math
import os
import sys
import time

import numpy as np

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..', 'src')
sys.path.insert(0, os.path.abspath(SRC))
from mixxer.engine import bassnotes as bn  # noqa: E402

RES = {'pass': 0, 'fail': 0}
SR = 44100


def check(name, ok, *info):
    RES['pass' if ok else 'fail'] += 1
    print('PASS' if ok else 'FAIL', name, *info, flush=True)


# ====================================================================================== a synthetic bass line
def midi_hz(m):
    return 440.0 * 2.0 ** ((np.asarray(m, dtype=np.float64) - 69.0) / 12.0)


def tone(freq, timbre):
    """A tone following a frequency curve (Hz per sample) with a continuous phase: a band-limited saw (10
    harmonics) or a sine with a few harmonics."""
    ph = 2 * np.pi * np.cumsum(freq) / SR
    amps = [1.0 / h for h in range(1, 11)] if timbre == 'saw' else [1.0, 0.45, 0.25, 0.12]
    y = np.zeros(len(freq))
    for h, a in enumerate(amps, 1):
        y += a * np.sin(h * ph) * (h * freq < 0.45 * SR)
    return y


def envelope(n, decay=0.6, attack=0.004, release=0.015):
    t = np.arange(n) / SR
    e = np.exp(-t / decay) * np.clip(t / attack, 0.0, 1.0)
    r = int(release * SR)
    if n > r:
        e[-r:] *= np.linspace(1.0, 0.0, r)
    return e


# (start s, [(duration s, MIDI), ...] played legato (one attack), gain dB, timbre, slides up to MIDI or None)
LINE = [(0.50, [(0.42, 28)], 0, 'saw', None),            # E1
        (1.00, [(0.42, 33)], 0, 'saw', None),            # A1
        (1.50, [(0.42, 38)], 0, 'saw', None),            # D2
        (2.00, [(0.90, 43)], 0, 'saw', None),            # G2
        ] + [(3.0 + 0.125 * i, [(0.11, m)], 0, 'saw', None)  # a 16th-note run at 120 BPM
             for i, m in enumerate([28, 28, 31, 28, 33, 28, 35, 38])] + [
        # (a rest 4.0 .. 4.5)
        (4.50, [(0.25, 33), (0.25, 36), (0.25, 38), (0.50, 40)], 0, 'saw', None),   # legato A1 C2 D2 E2
        # (a rest 5.75 .. 6.0)
        (6.00, [(0.68, 33)], 0, 'saw', 35),              # A1 that slides up 2 semitones to B1
        (7.00, [(0.42, 40)], -12, 'saw', None),          # a quieter E2
        (7.50, [(0.42, 30)], 0, 'saw', None),            # F#1
        (8.00, [(0.42, 48)], 0, 'saw', None),            # C3
        (8.50, [(0.90, 31)], 0, 'saw', None),            # G1
        (9.50, [(0.42, 26)], 0, 'saw', None),            # D1
        (10.00, [(0.42, 45)], 0, 'sine', None),          # A2
        (10.50, [(0.42, 52)], 0, 'sine', None),          # E3
        (11.00, [(0.90, 36)], 0, 'saw', None)]           # C2
SLIDE_AT, SLIDE_LEN = 0.20, 0.08
RESTS = [(4.0, 4.5), (5.75, 6.0), (6.68, 7.0)]


def render(line=LINE, noise_db=-50.0, seed=5, tail=1.0):
    """-> (signal float32, true notes [(start s, MIDI, length s)], the slide's end (start s, MIDI), duration s)."""
    end = max(t0 + sum(d for d, _m in parts) for t0, parts, _g, _tb, _sl in line) + tail
    y = np.zeros(int(end * SR))
    truth, slide_end = [], None
    for t0, parts, gain, timbre, slide in line:
        n = int(round(sum(d for d, _m in parts) * SR))
        f = np.concatenate([np.full(int(round(d * SR)), midi_hz(m)) for d, m in parts])
        f = np.pad(f, (0, max(0, n - len(f))), mode='edge')[:n]
        t = t0
        for d, m in parts:
            truth.append((round(t, 4), m, d))
            t += d
        if slide is not None:
            a, b = int(SLIDE_AT * SR), int((SLIDE_AT + SLIDE_LEN) * SR)
            mm = np.full(n, float(slide))
            mm[:a] = parts[0][1]
            mm[a:b] = np.linspace(parts[0][1], slide, b - a)
            f = midi_hz(mm)
            slide_end = (t0 + SLIDE_AT + SLIDE_LEN, slide)
        i = int(round(t0 * SR))
        y[i:i + n] += tone(f, timbre) * envelope(n) * 10.0 ** (gain / 20.0)
    y *= 0.8 / np.max(np.abs(y))
    y += np.random.default_rng(seed).normal(0.0, 0.8 * 10.0 ** (noise_db / 20.0), len(y))
    return y.astype(np.float32), truth, slide_end, end


def score(found, truth, tol=0.05, optional=None):
    """found notes vs the truth -> (share found: right pitch, start within tol; extra notes; misses; extras). A note
    at the slide's end (optional) is neither a miss nor an extra."""
    used, miss = set(), []
    for t, m, _d in truth:
        best = None
        for j, q in enumerate(found):
            if j not in used and q[2] == m and abs(q[0] - t) <= tol and (
                    best is None or abs(q[0] - t) < abs(found[best][0] - t)):
                best = j
        if best is None:
            miss.append((t, bn.note_name(m)))
        else:
            used.add(best)
    extra = [q for j, q in enumerate(found) if j not in used and not (
        optional and q[2] == optional[1] and abs(q[0] - optional[0]) <= 0.12)]
    return 1.0 - len(miss) / float(len(truth)), len(extra), miss, extra


def short(notes):
    return [(round(a, 3), round(b, 3), bn.note_name(m), round(amp, 2)) for a, b, m, amp in notes]


Y, TRUTH, SLIDE_END, DUR = render()

# ====================================================================================== the own tracker
t = time.time()
own = bn.own_notes(Y, SR)
dt = time.time() - t
hit, n_extra, miss, extra = score(own, TRUTH, optional=SLIDE_END)
check('own tracker: %d of %d notes found (right pitch, start within 50 ms), %d extra, %.2f s for %.1f s of audio' % (
    round(hit * len(TRUTH)), len(TRUTH), n_extra, dt, DUR), hit >= 0.9 and n_extra <= 3, miss, short(extra))
run = [q for q in TRUTH if 3.0 <= q[0] < 4.0]
check('...the 16th-note run (8 notes 125 ms apart, E1 E1 G1 E1 A1 E1 B1 D2) is all there',
      score(own, run)[0] == 1.0, score(own, run)[2])
leg = [q for q in TRUTH if 4.5 <= q[0] < 5.75]
check('...the legato notes (no new attack: A1 C2 D2 E2) are cut where the pitch changes', score(own, leg)[0] == 1.0,
      score(own, leg)[2])
sl = [q for q in own if 5.9 < q[0] < 6.7]
check('...the slide starts as the A1 that is struck (it may end on a B1 too)',
      len(sl) in (1, 2) and abs(sl[0][0] - 6.0) <= 0.05 and sl[0][2] == 33 and all(q[2] in (33, 35) for q in sl),
      short(sl))
in_rest = [q for q in own if any(a + 0.05 < q[0] < b - 0.02 for a, b in RESTS)]
check('...no note starts in a rest', not in_rest, short(in_rest))
over = [q for q in own if any(q[0] < a and q[1] > a + 0.12 for a, b in RESTS)]
check('...and no note rings on into one', not over, short(over))
quiet = [q for q in own if abs(q[0] - 7.0) < 0.05]
check('...the quieter note (-12 dB) is the quietest: amplitude %.2f' % (quiet[0][3] if quiet else -1),
      len(quiet) == 1 and quiet[0][3] == min(q[3] for q in own) and quiet[0][3] < 0.4 and max(
          q[3] for q in own) == 1.0)
check('...the notes come one at a time, in order, each at least 60 ms long',
      all(a[1] <= b[0] + 1e-9 for a, b in zip(own, own[1:])) and all(q[1] - q[0] >= bn.MIN_OWN - 1e-9 for q in own))
check('...and the same sound gives exactly the same notes again', bn.own_notes(Y, SR) == own)
stereo = np.stack([Y, Y], axis=1)
check('a stereo stem is mixed down: the same notes', bn.own_notes(stereo, SR) == own)
y48 = np.interp(np.arange(int(len(Y) * 48000 / SR)) * (SR / 48000.0), np.arange(len(Y)), Y).astype(np.float32)
s48 = score(bn.own_notes(y48, 48000), TRUTH, optional=SLIDE_END)
check('a 48 kHz stem: %.0f %% found, %d extra' % (100 * s48[0], s48[1]), s48[0] >= 0.9 and s48[1] <= 3, s48[2])
on_true = [t for t, _m, _d in TRUTH]
given = bn.own_notes(Y, SR, onset_times=on_true)
sg = score(given, TRUTH, optional=SLIDE_END)
check('with the onsets given (as Mixxer\'s bass hits): %.0f %% found, %d extra' % (100 * sg[0], sg[1]),
      sg[0] >= 0.9 and sg[1] <= 3, sg[2], short(sg[3]))
check('...and the notes start on them', all(min(abs(q[0] - t) for t in on_true) < 0.03 for q in given
                                            if not (SLIDE_END and abs(q[0] - SLIDE_END[0]) < 0.12)))
tr = bn.own_track(Y, SR)
ons = bn.own_onsets(tr)
attacks = sorted({g[0] for g in LINE})
err = [min(abs(o - a) for o in ons) for a in attacks]
check('own onsets: every attack found within 40 ms (worst %.0f ms), %d onsets for %d attacks' % (
    1000 * max(err), len(ons), len(attacks)), max(err) <= 0.04 and len(ons) <= len(attacks) + 2)
p = bn.pitch_path(tr, ons)
check('the pitch track is nan where it is not voiced, MIDI 24..67 where it is',
      np.all(np.isnan(p[~tr['voiced']])) and np.nanmin(p) >= bn.PITCH_LO - 0.5 and np.nanmax(p) <= bn.PITCH_HI + 0.5)
k = int(round(2.4 * tr['rate']))
check('...a held G2 reads 43 (%.2f)' % p[k], abs(p[k] - 43.0) < 0.3)
check('silence: no notes', bn.own_notes(np.zeros(SR * 3, np.float32), SR) == [])
noise = np.random.default_rng(2).normal(0.0, 0.8 * 10.0 ** (-50.0 / 20.0), SR * 3).astype(np.float32)
check('the noise floor alone: no more than one note', len(bn.own_notes(noise, SR)) <= 1)
check('a very short sound: no crash, no notes', bn.own_notes(Y[:1000], SR) == [])


# ====================================================================================== Basic Pitch's decoding
def acts_with(n, notes=(), onsets=()):
    """Hand-made activations: notes [(first frame, end frame, MIDI, value)] fill 'note', onsets [(frame, MIDI,
    value)] 'onset'."""
    fr = np.zeros((n, 88), dtype=np.float32)
    on = np.zeros((n, 88), dtype=np.float32)
    for a, b, m, v in notes:
        fr[a:b, m - bn.MIDI_OFFSET] = v
    for f, m, v in onsets:
        on[f, m - bn.MIDI_OFFSET] = v
    return {'note': fr, 'onset': on, 'contour': np.zeros((n, 264), dtype=np.float32)}


def poly(acts, **kw):
    a = dict(onset_thresh=0.5, frame_thresh=0.3, min_note_len=11, infer_onsets=True, max_freq=400.0, min_freq=30.0)
    a.update(kw)
    return bn.output_to_notes_polyphonic(acts['note'], acts['onset'], a['onset_thresh'], a['frame_thresh'],
                                         a['min_note_len'], a['infer_onsets'], a['max_freq'], a['min_freq'],
                                         a.get('melodia_trick', True))


T = bn.model_frames_to_time(400)
A = acts_with(300, [(50, 101, 40, 0.8)], [(49, 40, 0.2), (50, 40, 0.9), (51, 40, 0.3)])
keep = {k: v.copy() for k, v in A.items()}
ev = poly(A)
check('decoding: an onset (0.9) and its sustain (0.8, frames 50..100) give one note: frames 50..101, E2, 0.8',
      len(ev) == 1 and ev[0][:3] == (50, 101, 40) and abs(ev[0][3] - 0.8) < 1e-6, ev)
check('...the activations are not changed', all(np.array_equal(A[k], keep[k]) for k in A))
dn = bn.decode(A)
check('...in seconds: %.4f..%.4f s (frame x 256 / 22050)' % (dn[0][0], dn[0][1]),
      len(dn) == 1 and abs(dn[0][0] - 50 * 256 / 22050.0) < 1e-9 and abs(dn[0][1] - 101 * 256 / 22050.0) < 1e-9)
check('model frame times: 256 / 22050 apart, less the window offset from frame 172 on',
      abs(T[1] - 256 / 22050.0) < 1e-12 and abs(T[172] - (172 * 256 / 22050.0 - (
          (256 / 22050.0) * (172 - 43844 / 256.0) + 0.0018))) < 1e-12 and abs(T[344] - (344 * 256 / 22050.0 - 2 * (
              (256 / 22050.0) * (172 - 43844 / 256.0) + 0.0018))) < 1e-12, T[[1, 171, 172]])
B = acts_with(300, [(50, 81, 33, 0.8), (81, 86, 33, 0.1), (86, 121, 33, 0.8)], [(50, 33, 0.9)])
check('a 5-frame dip under the frame threshold inside a note: one note without inferred onsets (frames 50..121)',
      [e[:3] for e in poly(B, infer_onsets=False)] == [(50, 121, 33)], poly(B, infer_onsets=False))
check('...with them, the jump back up is an inferred onset: two notes (50..81 and 86..121)',
      sorted(e[:3] for e in poly(B)) == [(50, 81, 33), (86, 121, 33)], poly(B))
C = acts_with(300, [(20, 60, 22, 0.8), (80, 120, 23, 0.8), (140, 180, 66, 0.8), (200, 240, 67, 0.8)],
              [(20, 22, 0.9), (80, 23, 0.9), (140, 66, 0.9), (200, 67, 0.9)])
got = sorted(e[2] for e in poly(C))
check('frequency limits 30..400 Hz in whole keys as Basic Pitch rounds them: B0 (30.9 Hz) and F#4 (370 Hz) stay, '
      'A#0 (29.1 Hz) and G4 (392 Hz) go', got == [23, 66], got)
got = sorted(e[2] for e in poly(C, min_freq=None, max_freq=None))
check('...without limits all four stay', got == [22, 23, 66, 67], got)
D = acts_with(300, [(30, 121, 33, 0.6), (75, 76, 33, 0.7)])
check('no onset at all: nothing without the melodia trick', poly(D, melodia_trick=False) == [])
ev = poly(D)
check('...the melodia trick follows the sustained contour both ways from its strongest frame: frames 30..120, A1',
      len(ev) == 1 and ev[0][:3] == (30, 120, 33) and abs(ev[0][3] - (89 * 0.6 + 0.7) / 90.0) < 1e-5, ev)
E = acts_with(300, [(50, 60, 40, 0.8), (150, 164, 45, 0.8)], [(50, 40, 0.9), (150, 45, 0.9)])
check('the minimum note length (11 frames, 127.7 ms): a 10-frame blip is dropped, a 14-frame note stays',
      [e[:3] for e in poly(E)] == [(150, 164, 45)], poly(E))
check('...a 50 ms minimum keeps the blip too', sorted(q[2] for q in bn.decode(E, min_note_ms=50.0)) == [40, 45])
check('decode() uses Basic Pitch\'s defaults: onset 0.5, frame 0.3, 127.7 ms = 11 frames, bass 30..400 Hz',
      (bn.ONSET_THRESH, bn.FRAME_THRESH, bn.MIN_FREQ, bn.MAX_FREQ) == (0.5, 0.3, 30.0, 400.0) and
      int(np.round(bn.MIN_NOTE_MS / 1000.0 * (22050 / 256.0))) == 11)
check('decode() of no frames: no notes', bn.decode(acts_with(0)) == [])

# argrelmax with scipy's semantics (axis 0, strict, never the first or last row)
a = np.array([[0, 5, 2], [1, 1, 2], [0, 1, 3], [2, 1, 1], [1, 0, 4]], dtype=np.float64)
r = bn.argrelmax(a)
check('argrelmax: strict local maxima down each column (rows 1 and 3, row 2), not a plateau, never the first or '
      'last row (5 and 4 at the edges)', [(int(i), int(j)) for i, j in zip(*r)] == [(1, 0), (2, 2), (3, 0)],
      [(int(i), int(j)) for i, j in zip(*r)])
check('...a 1-D peak in the middle: [0, 2, 1] -> 1; [1, 0, 1] and [0, 1, 1, 0] -> none',
      list(bn.argrelmax(np.array([0.0, 2.0, 1.0]))[0]) == [1] and not len(bn.argrelmax(np.array([1.0, 0, 1]))[0]) and
      not len(bn.argrelmax(np.array([0.0, 1, 1, 0]))[0]))
check('...fewer than three rows: none', not len(bn.argrelmax(np.ones((2, 4)))[0]))
check('...nan never counts', not len(bn.argrelmax(np.array([0.0, np.nan, 0.0]))[0]))
out = np.arange(3 * 172 * 2, dtype=np.float32).reshape(3, 172, 2)
u = bn.unwrap(out, 22050 * 4)
check('unwrap: half the overlap (15 frames) off both ends of each window, trimmed to the audio (4 s -> 344 frames)',
      u.shape == (344, 2) and u[0, 0] == out[0, 15, 0] and u[141, 0] == out[0, 156, 0] and
      u[142, 0] == out[1, 15, 0] and bn.unwrap(out, 22050).shape == (86, 2), u.shape)

# ====================================================================================== the bass line
L = bn.bass_line([(1.0, 1.5, 40, 0.5), (1.0, 1.5, 28, 0.9)])
check('the line: two notes starting together, the louder one stays', L == [(1.0, 1.5, 28, 0.9)], L)
L = bn.bass_line([(1.0, 1.5, 40, 0.7), (1.0, 1.5, 28, 0.7)])
check('...as loud: the lower one', L == [(1.0, 1.5, 28, 0.7)], L)
L = bn.bass_line([(1.0, 2.0, 28, 0.5), (1.5, 2.5, 33, 0.8)])
check('...a louder note starting inside an earlier one: the earlier one ends where it starts',
      L == [(1.0, 1.5, 28, 0.5), (1.5, 2.5, 33, 0.8)], L)
L = bn.bass_line([(1.0, 2.0, 28, 0.8), (1.5, 2.5, 33, 0.5)])
check('...a quieter one starting inside it is dropped', L == [(1.0, 2.0, 28, 0.8)], L)
L = bn.bass_line([(1.0, 1.52, 28, 0.8), (1.5, 2.0, 33, 0.5)])
check('...a 20 ms overlap (legato): both stay, the earlier trimmed', L == [(1.0, 1.5, 28, 0.8), (1.5, 2.0, 33, 0.5)],
      L)
L = bn.bass_line([(1.5, 2.0, 33, 0.5), (3.0, 3.5, 31, 0.1), (1.0, 1.4, 28, 0.8)])
check('...notes that don\'t overlap stay as they are, sorted by start',
      L == [(1.0, 1.4, 28, 0.8), (1.5, 2.0, 33, 0.5), (3.0, 3.5, 31, 0.1)], L)
messy = [(1.0, 2.0, 28, 0.5), (1.01, 1.4, 40, 0.3), (1.2, 1.9, 35, 0.9), (1.8, 2.6, 28, 0.6), (2.5, 3.0, 47, 0.2)]
L = bn.bass_line(messy)
check('...one note at a time, and the line of a line is itself',
      all(a[1] <= b[0] + 1e-9 for a, b in zip(L, L[1:])) and bn.bass_line(L) == L, L)
check('...Basic Pitch-style octave doubles (an octave up, quieter, same start) go',
      bn.bass_line([(0.5, 0.9, 28, 0.7), (0.5, 0.6, 40, 0.4)]) == [(0.5, 0.9, 28, 0.7)])

# ====================================================================================== channels
notes = [(1.02, 1.5, 28, 1.0), (2.0, 2.4, 40, 0.25), (2.1, 2.3, 33, 0.1), (3.0, 3.2, 35, 0.04)]
fps = 24
ch = bn.channels(notes, 5.0, fps)
nb, pb = ch['bass_note'], ch['bass_pitch']
check('channels: ceil(duration x fps) + 1 frames of float32 (121 for 5 s at 24 fps)',
      len(nb) == len(pb) == 121 and nb.dtype == np.float32 and pb.dtype == np.float32, len(nb))
check('...both run 0..1', float(nb.min()) >= 0.0 and float(nb.max()) <= 1.0 and float(pb.min()) >= 0.0 and
      float(pb.max()) <= 1.0)
check('bass_note: the loudest note hits 1.0 on the frame it starts in (1.02 s -> frame 24), nothing before',
      abs(float(nb[24]) - 1.0) < 1e-6 and float(nb[:24].max()) == 0.0, nb[22:26])
check('...and falls to 1/e a release (0.25 s = 6 frames) later', abs(float(nb[30]) - math.exp(-1.0)) < 1e-5,
      float(nb[30]))
check('...a note at a quarter of the loudest amplitude hits 0.5 ((1/4) ** 0.5)', abs(float(nb[48]) - 0.5) < 1e-6,
      float(nb[48]))
check('...the quieter note inside it (overlapping, not in the line) makes no hit', float(nb[50]) < float(nb[49]),
      nb[48:52])
ch2 = bn.channels([(1.02, 1.08, 28, 1.0), (1.09, 1.5, 31, 0.09)], 3.0, fps)
check('...a quieter note while it decays doesn\'t pull it down (%.3f at the second note)' % ch2['bass_note'][26],
      abs(float(ch2['bass_note'][26]) - math.exp(-2.0 / 6.0)) < 1e-5)
lo, hi = ch['range']
check('bass_pitch: the range spans an octave or more (%.1f..%.1f)' % (lo, hi), hi - lo >= 12.0 - 1e-9)
check('...a note\'s value is held from its start to the next note\'s start, through the rest between them',
      np.ptp(pb[24:48]) == 0 and np.ptp(pb[48:72]) == 0 and pb[47] != pb[48])
check('...before the first note: the first note\'s value', np.all(pb[:24] == pb[24]))
check('...higher notes read higher: E1 < B1 < E2', pb[24] < pb[72] < pb[48], pb[[24, 48, 72]])
ch3 = bn.channels([(0.5, 1.0, 28, 0.5), (1.5, 2.0, 28, 0.6)], 3.0, 30)
check('...notes all on E1: the range is E1 +- 6 semitones and bass_pitch 0.5', ch3['range'] == (22.0, 34.0) and
      np.all(np.abs(ch3['bass_pitch'] - 0.5) < 1e-6), ch3['range'])
wide = [(i * 0.5, i * 0.5 + 0.4, m, 1.0) for i, m in enumerate([28, 30, 31, 33, 35, 36, 38, 40, 43, 45, 47, 52])]
lo, hi = bn.channels(wide, 7.0, 24)['range']
check('...a wide line: the 5th..95th percentile (%.2f..%.2f)' % (lo, hi), abs(lo - np.percentile(
    [q[2] for q in wide], 5)) < 1e-9 and abs(hi - np.percentile([q[2] for q in wide], 95)) < 1e-9)
ch0 = bn.channels([], 2.0, 24)
check('no notes: flat zero channels', len(ch0['bass_note']) == 49 and not ch0['bass_note'].any() and
      not ch0['bass_pitch'].any())
cho = bn.channels(own, DUR, fps)
starts = sorted({int(math.floor(q[0] * fps + 1e-6)) for q in own})
check('the own tracker\'s notes as channels: a hit on every note\'s start frame',
      all(cho['bass_note'][i] >= cho['bass_note'][i - 1] - 1e-6 and cho['bass_note'][i] > 0.3 for i in starts))
check('note names: 60 C4, 28 E1, 21 A0, 61 C#4, 23 B0',
      [bn.note_name(m) for m in (60, 28, 21, 61, 23)] == ['C4', 'E1', 'A0', 'C#4', 'B0'])

# ====================================================================================== summary and either way
s = bn.summary([(0.0, 1.0, 28, 1.0), (1.0, 2.0, 40, 1.0), (2.0, 3.0, 33, 1.0)])
check('summary: count, lowest, highest and median note, notes a minute (over the notes\' span)',
      (s['count'], s['lo_name'], s['hi_name'], s['median_name'], s['per_minute']) == (3, 'E1', 'E2', 'A1', 60.0), s)
check('...over the song\'s duration when it is given', bn.summary(own, DUR)['per_minute'] == round(
    len(own) / (DUR / 60.0), 1), bn.summary(own, DUR))
check('...no notes', bn.summary([])['count'] == 0)
nts, how = bn.detect(Y, SR, model_path=None)
check('detect() without a model: the own tracker, and why (%s)' % how, nts == own and how.startswith('own ('))
check('...switched off: the own tracker', bn.detect(Y, SR, model_path='/nowhere/nmp.onnx', use_model=False)[1] == 'own')

# ====================================================================================== the real model (optional)
MODEL = os.environ.get('MX_BP_MODEL', '')
if not bn.have_runtime():
    print('NOTE onnxruntime does not import: the Basic Pitch model checks are skipped', flush=True)
elif not MODEL or not os.path.exists(MODEL):
    print('NOTE MX_BP_MODEL does not point to nmp.onnx: the Basic Pitch model checks are skipped', flush=True)
else:
    t = time.time()
    acts = bn.model_activations(Y, SR, MODEL)
    dt = time.time() - t
    n22 = int(round(len(Y) * 22050.0 / SR))
    nf = int(np.floor(n22 * (86 / 22050.0)))
    check('model: activations note / onset [%d, 88], contour [%d, 264] (%.2f s for %.1f s)' % (nf, nf, dt, DUR),
          acts['note'].shape == (nf, 88) and acts['onset'].shape == (nf, 88) and acts['contour'].shape == (nf, 264))
    a1 = bn.model_activations(Y[:SR * 6], SR, MODEL, batch=1)
    a16 = bn.model_activations(Y[:SR * 6], SR, MODEL, batch=16)
    dmax = max(float(np.abs(a1[k] - a16[k]).max()) for k in a1)
    check('...one window at a time or 16 at once: the same activations (%.1e)' % dmax, dmax < 1e-4)
    line = bn.bass_line(bn.decode(acts))
    long_notes = [q for q in TRUTH if q[2] > bn.MIN_NOTE_MS / 1000.0]
    sm = score(line, long_notes, tol=0.06)
    check('...Basic Pitch\'s line finds %d of the %d notes longer than its 127.7 ms minimum (pitch right, start '
          'within 60 ms)' % (round(sm[0] * len(long_notes)), len(long_notes)), sm[0] >= 0.8, sm[2])
    check('...detect() with the model: Basic Pitch', bn.detect(Y, SR, model_path=MODEL)[1] == 'basic_pitch')

print('RESULT pass %d fail %d' % (RES['pass'], RES['fail']))
