"""
bl_audio.py - the review band: an 8-second synthetic song per pace (60, 120, 240 BPM) with its stems' exact hits and
per-frame levels, so every review clip has music to judge the sync by. Pure numpy; no Blender, no files besides the WAV.
Round 2 adds the vocal note onsets and phrase spans to the stems (the audio is unchanged).

    import bl_audio as BA
    song = BA.song(120)                    # dict(audio (N, 2) float32, sr, bpm, bars, stems={...}, n_frames)
    BA.write_wav(path, song['audio'], song['sr'])

Patterns (beats from the first downbeat):
  60   2 bars: a slow backbeat with a pickup kick, 8th hats, crashes on both downbeats, a 16th tom fill on the last beat
  120  4 bars: a rock beat, 8th hats, crashes on bars 1 and 3, an 8th/16th tom fill, 8th bass, chugs in bars 3-4
  240  8 bars: a thrash beat (bars 1-4), a blast (5-6), double kick (7), a tom fill (8); screamed vocal phrases
"""
import math
import wave

import numpy as np

SR = 48000
FPS = 24.0
BARS = {60: 2, 120: 4, 240: 8}


def _hz(m):
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


def _box(x, k):
    """Moving average over k samples (a cheap low-pass)."""
    if k <= 1:
        return x
    c = np.cumsum(np.concatenate([[0.0], x]))
    y = (c[k:] - c[:-k]) / k
    return np.concatenate([y, np.full(k - 1, y[-1])])


class _Track:
    def __init__(self, n):
        self.x = np.zeros(n)

    def add(self, t, sig, gain=1.0):
        i = int(round(t * SR))
        if i >= len(self.x):
            return
        j = min(len(self.x), i + len(sig))
        self.x[i:j] += gain * sig[:j - i]


def _rng(seed):
    return np.random.default_rng(seed)


def kick(seed=0):
    t = np.arange(int(0.42 * SR)) / SR
    ph = 2 * np.pi * (46.0 * t + 90.0 * 0.035 * (1 - np.exp(-t / 0.035)))
    click = _rng(seed).standard_normal(len(t)) * np.exp(-t / 0.003) * 0.35
    return np.sin(ph) * np.exp(-t / 0.22) + click


def snare(seed=0):
    t = np.arange(int(0.32 * SR)) / SR
    n = _rng(seed).standard_normal(len(t))
    n = n - _box(n, 6)
    return 0.5 * np.sin(2 * np.pi * 190.0 * t) * np.exp(-t / 0.07) + 0.85 * n * np.exp(-t / 0.13)


def hat(seed=0, open_=False):
    t = np.arange(int((0.3 if open_ else 0.09) * SR)) / SR
    n = _rng(seed).standard_normal(len(t))
    n = n - _box(n, 3)
    return n * np.exp(-t / (0.12 if open_ else 0.022))


def crash(seed=0):
    t = np.arange(int(2.2 * SR)) / SR
    n = _rng(seed).standard_normal(len(t))
    n = n - _box(n, 4)
    return n * np.exp(-t / 0.9) * (1 - np.exp(-t / 0.002))


def tom(idx, seed=0):
    f0 = (210.0, 150.0, 105.0)[idx]
    t = np.arange(int(0.6 * SR)) / SR
    ph = 2 * np.pi * (f0 * t + f0 * 0.25 * 0.05 * (1 - np.exp(-t / 0.05)))
    click = _rng(seed).standard_normal(len(t)) * np.exp(-t / 0.004) * 0.2
    return np.sin(ph) * np.exp(-t / 0.28) + click


def _additive(f, t, weights):
    out = np.zeros(len(t))
    ph = 2 * np.pi * np.cumsum(f) / SR if np.ndim(f) else 2 * np.pi * f * t
    for k, w in enumerate(weights, start=1):
        if w:
            out += w * np.sin(k * ph)
    return out


def bass_note(m, dur):
    t = np.arange(int((dur + 0.06) * SR)) / SR
    env = np.minimum(1.0, t / 0.005) * np.where(t < dur, np.exp(-t / 0.9), np.exp(-dur / 0.9) * np.exp(-(t - dur) / 0.025))
    return _additive(_hz(m), t, [1.0 / k ** 1.3 for k in range(1, 9)]) * env


def vocal_phrase(notes, dur, scream=False, seed=0):
    """notes: [(start s within the phrase, midi)] - a sung 'ah' on each note, slurred."""
    t = np.arange(int((dur + 0.2) * SR)) / SR
    f = np.full(len(t), _hz(notes[0][1]))
    for s, m in notes:
        f[t >= s] = _hz(m)
    f = _box(f, int(0.03 * SR))
    vib = 1 + 0.012 * np.sin(2 * np.pi * 5.5 * t) * np.minimum(1.0, t / 0.25)
    f = f * vib
    f0 = float(np.median(f))
    w = []
    for k in range(1, 16):
        fk = k * f0
        w.append(math.exp(-((fk - 750) / 260) ** 2) + 0.7 * math.exp(-((fk - 1150) / 300) ** 2)
                 + 0.35 * math.exp(-((fk - 2600) / 420) ** 2) + 0.12 / k)
    v = _additive(f, t, w)
    env = np.minimum(1.0, t / 0.06) * np.where(t < dur, 1.0, np.exp(-(t - dur) / 0.08))
    if scream:
        n = _rng(seed).standard_normal(len(t))
        n = _box(n, 3) - _box(n, 24)
        v = np.tanh(2.5 * (v / (np.abs(v).max() + 1e-9) + 0.8 * n / (np.abs(n).max() + 1e-9)))
    return v / (np.abs(v).max() + 1e-9) * env


def guitar(m, dur, palm=False, seed=0):
    t = np.arange(int((dur + 0.08) * SR)) / SR
    x = np.zeros(len(t))
    for dm, g in ((0, 1.0), (7, 0.8), (12, 0.5)):
        detune = 1.0 + 0.002 * (dm % 5)
        x += g * _additive(_hz(m + dm) * detune, t, [1.0 / k for k in range(1, 17)])
    x = np.tanh(3.0 * x / (np.abs(x).max() + 1e-9))
    if palm:
        x = _box(x, 12)
        env = np.minimum(1.0, t / 0.003) * np.exp(-t / 0.07)
    else:
        env = np.minimum(1.0, t / 0.004) * np.where(t < dur, np.exp(-t / 2.5), np.exp(-dur / 2.5) * np.exp(-(t - dur) / 0.05))
    return x * env


def pad(ms, dur):
    t = np.arange(int((dur + 0.5) * SR)) / SR
    x = sum(np.sin(2 * np.pi * _hz(m) * t) + 0.3 * np.sin(4 * np.pi * _hz(m) * t) for m in ms)
    env = np.minimum(1.0, t / 0.45) * np.where(t < dur, 1.0, np.exp(-(t - dur) / 0.3))
    return x * env / len(ms)


def riser(dur, seed=0):
    t = np.arange(int(dur * SR)) / SR
    n = _rng(seed).standard_normal(len(t))
    hi = n - _box(n, 3)
    lo = n - _box(n, 40)
    u = t / dur
    return ((1 - u) * lo + u * hi) * (u ** 2)


# ============================================================================================ the patterns
def pattern(pace):
    """Hits in beats: dict(kick/snare/hats/crash=[(beat, strength)], toms=[(beat, strength, idx)],
    bass=[(beat, dur beats, midi, strength)], vocals=[(beat0, beat1, [(beat, midi)])], guitar=[(beat, dur, midi, palm, strength)],
    keys=[(beat0, beat1, [midi])])."""
    P = dict(kick=[], snare=[], hats=[], crash=[], toms=[], bass=[], vocals=[], guitar=[], keys=[])
    if pace == 60:
        P['kick'] = [(0, 1.0), (2, 0.85), (2.5, 0.7), (4, 1.0), (6, 0.85), (6.5, 0.7)]
        P['snare'] = [(1, 0.85), (3, 0.85), (5, 0.85)]
        P['hats'] = [(b / 2, 0.6 if b % 2 == 0 else 0.45) for b in range(14)]
        P['crash'] = [(0, 1.0), (4, 0.9)]
        P['toms'] = [(7, 0.8, 0), (7.25, 0.75, 0), (7.5, 0.85, 1), (7.75, 0.9, 2)]
        P['bass'] = [(0, 1.4, 40, 1.0), (1.5, 0.45, 43, 0.7), (2, 0.9, 45, 0.85), (3, 0.45, 40, 0.7), (3.5, 0.45, 50, 0.7),
                     (4, 1.4, 40, 1.0), (5.5, 0.45, 43, 0.7), (6, 0.9, 45, 0.85), (7, 0.45, 47, 0.7), (7.5, 0.45, 50, 0.7)]
        P['vocals'] = [(0.5, 3.4, [(0.5, 64), (1.5, 67), (2.5, 69)]), (4.5, 6.75, [(4.5, 67), (5.5, 64)])]
        P['guitar'] = [(0, 2, 52, False, 0.8), (2, 2, 55, False, 0.8), (4, 2, 52, False, 0.8), (6, 2, 57, False, 0.8)]
        P['keys'] = [(0, 8, [64, 67, 71])]
    elif pace == 120:
        for bar in range(3):
            o = 4 * bar
            P['kick'] += [(o, 1.0), (o + 2, 0.85), (o + 2.5, 0.7)]
            P['snare'] += [(o + 1, 0.85), (o + 3, 0.85)]
        P['kick'] += [(12, 1.0), (14, 0.85)]
        P['snare'] += [(13, 0.85)]
        P['hats'] = [(b / 2, 0.6 if b % 2 == 0 else 0.45) for b in range(29)]
        P['crash'] = [(0, 1.0), (8, 0.9)]
        P['toms'] = [(14.5, 0.8, 0), (15, 0.8, 0), (15.25, 0.75, 1), (15.5, 0.85, 1), (15.75, 0.9, 2)]
        roots = [40, 43, 45, 38]
        for k in range(32):
            b = k / 2
            P['bass'].append((b, 0.42, roots[int(b // 4)] + (12 if k % 8 == 7 else 0), 0.85 if k % 2 == 0 else 0.6))
        P['vocals'] = [(0.5, 3.0, [(0.5, 64), (1.5, 67), (2.25, 69)]), (4.5, 7.5, [(4.5, 67), (6, 71), (7, 69)]),
                       (12.5, 15.5, [(12.5, 64), (13.5, 62), (14.5, 64)])]
        P['guitar'] = [(0, 4, 52, False, 0.8), (4, 4, 55, False, 0.8)]
        P['guitar'] += [(8 + k / 2, 0.22, 45 if k < 8 else 50, True, 0.85 if k % 2 == 0 else 0.7) for k in range(16)]
        P['keys'] = [(0, 8, [64, 67, 71]), (8, 16, [62, 66, 69])]
    else:
        for bar in range(4):
            o = 4 * bar
            P['kick'] += [(o, 1.0), (o + 2, 0.7)]
            P['snare'] += [(o + 1, 0.85), (o + 3, 0.85)]
        for b in range(16, 24):
            P['kick'].append((b, 1.0 if b % 4 == 0 else 0.7))
            P['snare'].append((b + 0.5, 0.7))
        for k in range(8):
            P['kick'].append((24 + k / 2, 1.0 if k == 0 else 0.65))
        P['snare'] += [(25, 0.9), (27, 0.9)]
        P['kick'].append((28, 1.0))
        P['toms'] = [(28.5, 0.8, 0), (29, 0.8, 0), (29.5, 0.8, 1), (30, 0.85, 1), (30.5, 0.85, 2), (31, 0.9, 2), (31.5, 0.9, 2)]
        P['hats'] = [(b, 0.5) for b in range(0, 28)]
        P['crash'] = [(0, 1.0), (8, 0.9), (16, 1.0), (24, 0.9)]
        roots = [40, 40, 43, 45, 40, 41, 40, 38]
        for b, s in P['kick']:
            P['bass'].append((b, 0.45 if b >= 24 else 0.9, roots[int(b // 4)], s))
        P['vocals'] = [(1, 6, [(1, 64), (3, 62)]), (9, 14, [(9, 65), (11, 64)]), (17, 22, [(17, 64)]),
                       (25, 27.5, [(25, 67)])]
        P['guitar'] = [(k / 2, 0.2, 40 + (3 if 8 <= k / 2 < 12 else 0), True, 0.85 if k % 2 == 0 else 0.7)
                       for k in range(32)]
        P['guitar'] += [(16 + k / 2, 0.24, 40 if k < 8 else 41, False, 0.75) for k in range(16)]
        P['guitar'] += [(24 + k / 2, 0.2, 40, True, 0.85 if k % 2 == 0 else 0.7) for k in range(8)]
    return P


DROP = {60: 4.0, 120: 6.0, 240: 4.0}          # seconds: where the L20 version's drop lands (a downbeat)


def song(pace, variant='band', seed=11):
    """The review band at its own tempo, 8 s (192 frames at 24 fps). variant 'drop' adds a riser into the drop."""
    bpm = float(pace)
    spb = 60.0 / bpm
    dur = BARS[pace] * 4 * spb
    n = int(round(dur * SR))
    P = pattern(pace)
    tr = {k: _Track(n) for k in ('kick', 'snare', 'hats', 'crash', 'toms', 'bass', 'vocals', 'guitar', 'keys', 'fx')}
    for i, (b, s) in enumerate(P['kick']):
        tr['kick'].add(b * spb, kick(seed + i), s)
    for i, (b, s) in enumerate(P['snare']):
        tr['snare'].add(b * spb, snare(seed + 100 + i), s)
    for i, (b, s) in enumerate(P['hats']):
        tr['hats'].add(b * spb, hat(seed + 200 + i), s)
    for i, (b, s) in enumerate(P['crash']):
        tr['crash'].add(b * spb, crash(seed + 300 + i), s)
    for i, (b, s, idx) in enumerate(P['toms']):
        tr['toms'].add(b * spb, tom(idx, seed + 400 + i), s)
    for b, d, m, s in P['bass']:
        tr['bass'].add(b * spb, bass_note(m - 12, d * spb), s)
    for i, (b0, b1, notes) in enumerate(P['vocals']):
        tr['vocals'].add(b0 * spb, vocal_phrase([((bb - b0) * spb, m) for bb, m in notes], (b1 - b0) * spb,
                                                scream=pace == 240, seed=seed + 500 + i))
    for i, (b, d, m, palm, s) in enumerate(P['guitar']):
        tr['guitar'].add(b * spb, guitar(m - 12, d * spb, palm, seed + 600 + i), s)
    for b0, b1, ms in P['keys']:
        tr['keys'].add(b0 * spb, pad(ms, (b1 - b0) * spb))
    stems = {}
    drop = None
    if variant == 'drop':
        drop = DROP[pace]
        tr['fx'].add(0.5 * drop, riser(0.5 * drop, seed + 700), 1.0)
        tr['fx'].add(drop, kick(seed + 701), 1.2)
        tr['crash'].add(drop, crash(seed + 702), 1.0)
        stems['drop'] = drop
    gains = dict(kick=0.95, snare=0.7, hats=0.22, crash=0.28, toms=0.6, bass=0.42, vocals=0.3, guitar=0.2, keys=0.1, fx=0.25)
    L = np.zeros(n)
    R = np.zeros(n)
    pan = dict(hats=0.3, crash=-0.3, guitar=0.0, keys=0.0)
    for k, t_ in tr.items():
        x = t_.x
        p = pan.get(k, 0.0)
        g = gains[k] / (np.abs(x).max() + 1e-9) if k in ('vocals', 'guitar', 'keys', 'fx', 'bass') else gains[k]
        L += g * x * (1 - p)
        R += g * x * (1 + p)
    if 'guitar' in tr:                        # a doubled guitar, wide
        gx = tr['guitar'].x / (np.abs(tr['guitar'].x).max() + 1e-9) * gains['guitar']
        d = int(0.012 * SR)
        L += 0.5 * np.concatenate([np.zeros(d), gx[:-d]])
        R += 0.5 * gx
    peak = max(np.abs(L).max(), np.abs(R).max(), 1e-9)
    audio = (np.stack([L, R], axis=1) * (0.89 / peak)).astype(np.float32)
    # ---- what the light plans see: hits in seconds, levels per frame
    s = lambda lst: [(b * spb, st) for b, st, *_ in lst]
    stems.update(kick=s(P['kick']), snare=s(P['snare']), hats=s(P['hats']), crash=s(P['crash']),
                 toms=[(b * spb, st, idx) for b, st, idx in P['toms']],
                 bass_notes=[(b * spb, st, m) for b, d, m, st in P['bass']],
                 guitar_hits=[(b * spb, st) for b, d, m, palm, st in P['guitar']],
                 vocal_notes=sorted((b * spb, 1.0 if b == b0 else 0.8, m) for b0, b1, notes in P['vocals']
                                    for b, m in notes),
                 vocal_phrases=[(b0 * spb, b1 * spb) for b0, b1, _ in P['vocals']])
    if variant == 'drop':
        stems['crash'] = sorted(stems['crash'] + [(drop, 1.0)])
    nf = int(round(dur * FPS))
    lv = {}
    for k in ('bass', 'vocals', 'guitar', 'keys'):
        lv[k] = frame_level(tr[k].x, nf)
    drums = sum(tr[k].x * gains[k] for k in ('kick', 'snare', 'hats', 'crash', 'toms'))
    lv['drums'] = frame_level(drums, nf)
    stems['levels'] = lv
    return dict(audio=audio, sr=SR, bpm=bpm, bars=BARS[pace], beats=BARS[pace] * 4, duration=dur, n_frames=nf,
                stems=stems, pattern=P, variant=variant)


def frame_level(x, nf):
    """RMS per 1/24 s frame, normalised to its loud end (99th percentile), 0..1."""
    hop = SR / FPS
    out = np.zeros(nf)
    for f in range(nf):
        a, b = int(f * hop), int((f + 1) * hop)
        seg = x[a:b]
        out[f] = math.sqrt(float(np.mean(seg * seg))) if len(seg) else 0.0
    top = np.percentile(out, 99) if out.max() > 0 else 1.0
    return np.clip(out / max(top, 1e-9), 0.0, 1.0)


def write_wav(path, audio, sr=SR):
    pcm = (np.clip(audio, -1.0, 1.0) * 32767.0).astype('<i2')
    with wave.open(path, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
