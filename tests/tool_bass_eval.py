"""Bass notes by ear: Basic Pitch against Mixxer's own tracker on a few real songs (Phase 2 c's comparison).

    <python3.13 with numpy> -s -E tool_bass_eval.py <src> <out_dir> <model.onnx> <site_pitch> KEY=analysis.json ...

For each song: its bass stem and Mixxer's bass hits from its analysis.json (read only: nothing is written next to
the song), the notes both ways (as notesjob.py finds them: the line, one note at a time), and
  stats.json            counts, notes a minute, how often both hear the same note (on a 10 ms grid), how close the
                        note starts sit to Mixxer's bass hits, run times
  <KEY>_stem.wav        20 s of the bass stem (the first drop, else its loudest 20 s)
  <KEY>_basic_pitch.wav the same 20 s with a synth playing Basic Pitch's notes on top
  <KEY>_own.wav         ... with a synth playing Mixxer's own notes
  <KEY>_roll.npz        the excerpt's low spectrum (log frequency), both ways' notes, the bass hits, the bar lines
                        and both ways' bass_note / bass_pitch channels at 24 fps (make_bass_sheets.py draws them)
The synth is a bright saw (it reads on laptop speakers, where a 41 Hz sine is silent) at the notes' own pitch.
"""
import json
import math
import os
import sys
import time

SRC = sys.argv[1]
sys.path.insert(0, SRC)
import numpy as np  # noqa: E402

from mixxer.engine import audio_io, bassnotes as BN, dsp  # noqa: E402

OUT, MODEL, SITE = sys.argv[2], sys.argv[3], sys.argv[4]
sys.path.insert(0, SITE)
SONGS = [a.split('=', 1) for a in sys.argv[5:]]
EX = 20.0
FPS = 24
SR_OUT = 44100
os.makedirs(OUT, exist_ok=True)


def log(*a):
    print('MXBASS', *a, flush=True)


def excerpt_start(info, x, sr, dur):
    for s in info.get('sections') or []:
        if s.get('label') == 'Drop' and s['end'] - s['start'] >= 8.0 and s['start'] + 4.0 < dur:
            return max(0.0, min(float(s['start']), dur - EX)), 'the first drop (%s)' % _t(s['start'])
    hop = sr
    e = np.convolve(x.astype(np.float64) ** 2, np.ones(hop) / hop, mode='valid')[::hop]
    w = int(EX)
    if len(e) <= w:
        return 0.0, 'the start'
    c = np.convolve(e, np.ones(w), mode='valid')
    t = float(np.argmax(c))
    return t, 'the loudest 20 s (%s)' % _t(t)


def _t(s):
    return '%d:%04.1f' % (int(s // 60), s % 60)


def grid_agreement(a, b, t1, step=0.01):
    """On a 10 ms grid: frames where both hear a note, and how often it's the same note (and the same pitch
    class, an octave apart counted as the same)."""
    n = int(math.ceil(t1 / step)) + 1
    pa, pb = np.full(n, -1, np.int32), np.full(n, -1, np.int32)
    for arr, notes in ((pa, a), (pb, b)):
        for s, e, m, _v in notes:
            arr[int(s / step):int(e / step) + 1] = int(m)
    both = (pa >= 0) & (pb >= 0)
    nb = int(both.sum())
    same = int((both & (pa == pb)).sum())
    pc = int((both & ((pa - pb) % 12 == 0)).sum())
    return {'both_s': round(nb * step, 1), 'only_bp_s': round(float(((pa >= 0) & (pb < 0)).sum()) * step, 1),
            'only_own_s': round(float(((pb >= 0) & (pa < 0)).sum()) * step, 1),
            'same_note': round(same / max(nb, 1), 3), 'same_pitch_class': round(pc / max(nb, 1), 3)}


def onset_sync(notes, hits):
    """How far each note's start is from the nearest bass hit (s; + = after the hit)."""
    if not notes or hits is None or not len(hits):
        return {}
    h = np.sort(np.asarray(hits, np.float64))
    st = np.array([q[0] for q in notes])
    j = np.clip(np.searchsorted(h, st), 1, len(h) - 1)
    d0, d1 = st - h[j - 1], st - h[j]
    d = np.where(np.abs(d0) < np.abs(d1), d0, d1)
    return {'median_ms': round(1000 * float(np.median(d)), 1), 'within_50ms': round(float(np.mean(np.abs(d) <= 0.05)),
                                                                                     3),
            'within_100ms': round(float(np.mean(np.abs(d) <= 0.1)), 3)}


def synth(notes, t0, n, sr):
    """A bright saw (12 harmonics, softly rolled off) per note, 4 ms attack, 40 ms release."""
    y = np.zeros(n, np.float64)
    top = max([q[3] for q in notes] or [1.0])
    for s, e, m, v in notes:
        a, b = int((s - t0) * sr), int((e - t0) * sr)
        if b <= 0 or a >= n:
            continue
        rel = int(0.04 * sr)
        a0, b0 = max(a, 0), min(b + rel, n)
        t = (np.arange(a0, b0) - a) / sr
        f = BN.midi_to_hz(m)
        tone = sum(math.pow(0.72, k - 1) / k * np.sin(2 * np.pi * f * k * t) for k in range(1, 13)
                   if f * k < 6000.0)
        env = np.minimum(1.0, t / 0.004)
        tail = (np.arange(a0, b0) - b) / float(rel)
        env = env * np.where(tail > 0, np.clip(1.0 - tail, 0.0, 1.0), 1.0)
        y[a0:b0] += (v / top) ** 0.5 * env * tone
    return y


def roll(x, sr, t0):
    """The excerpt's spectrum from 25 to 420 Hz on a log axis (4 rows a semitone), 100 frames a second, in dB."""
    y = dsp.resample(x, sr, 11025)
    seg = y[int(t0 * 11025):int((t0 + EX) * 11025)]
    hop = 110
    mags = []
    for _s, m in BN._spectra(seg, 8192, 4096, hop, 8192 // 2 + 1):
        mags.append(m)
    M = np.concatenate(mags, axis=0)               # [frames, bins]
    f = np.arange(M.shape[1]) * 11025.0 / 8192
    lo, hi = BN.hz_to_midi(25.0), BN.hz_to_midi(420.0)
    rows = np.arange(lo, hi, 0.25)
    fr = BN.midi_to_hz(rows)
    S = np.stack([np.interp(fr, f, M[i]) for i in range(M.shape[0])], axis=1)   # [rows, frames]
    S = 20 * np.log10(S + 1e-7)
    return S.astype(np.float32), float(lo), float(hi), hop / 11025.0


def main():
    stats = {}
    for key, ap in SONGS:
        info = json.load(open(ap))
        stem = next(s['path'] for s in info['sources'] if s.get('role') == 'BASS')
        hits = ((info.get('channels') or {}).get('bass_hit') or {}).get('hit_times')
        x, sr = audio_io.load(stem, tmpdir=os.path.join(OUT, '_tmp'))
        x = audio_io.to_mono(x)
        dur = len(x) / float(sr)
        t = time.time()
        own = BN.bass_line(BN.own_notes(x, sr, hits))
        t_own = time.time() - t
        t = time.time()
        bp = BN.bass_line(BN.model_notes(x, sr, MODEL))
        t_bp = time.time() - t
        st = {'song': info.get('name', key), 'stem': os.path.basename(stem), 'duration': round(dur, 1),
              'bass_hits': len(hits or []),
              'basic_pitch': dict(BN.summary(bp, dur), seconds=round(t_bp, 2), sync=onset_sync(bp, hits)),
              'own': dict(BN.summary(own, dur), seconds=round(t_own, 2), sync=onset_sync(own, hits)),
              'agree': grid_agreement(bp, own, dur)}
        t0, why = excerpt_start(info, x, sr, dur)
        st['excerpt'] = {'start': round(t0, 2), 'why': why}
        stats[key] = st
        log(key, json.dumps(st))
        n = int(EX * sr)
        seg = x[int(t0 * sr):int(t0 * sr) + n].astype(np.float64)
        seg = seg / max(np.max(np.abs(seg)), 1e-9)
        inside = lambda ns: [q for q in ns if q[1] > t0 and q[0] < t0 + EX]  # noqa: E731
        outs = {'stem': seg}
        for name, ns in (('basic_pitch', bp), ('own', own)):
            s = synth(inside(ns), t0, len(seg), sr)
            s = s / max(np.max(np.abs(s)), 1e-9)
            outs[name] = 0.55 * seg + 0.5 * s
        for name, y in outs.items():
            y = y / max(np.max(np.abs(y)), 1e-9) * 0.9
            if sr != SR_OUT:
                y = dsp.resample(y, sr, SR_OUT)
            audio_io.write_wav(os.path.join(OUT, '%s_%s.wav' % (key, name)), np.asarray(y, np.float32), SR_OUT)
        S, lo, hi, dt = roll(x, sr, t0)
        chans = {}
        for name, ns in (('basic_pitch', bp), ('own', own)):
            ch = BN.channels(ns, dur, FPS)
            a, b = int(t0 * FPS), int((t0 + EX) * FPS)
            chans[name + '_note'] = ch['bass_note'][a:b]
            chans[name + '_pitch'] = ch['bass_pitch'][a:b]
            chans[name + '_range'] = np.asarray(ch['range'], np.float32)
        bt = np.asarray((info.get('beats') or {}).get('beat_times') or [], np.float64)
        dn = (info.get('beats') or {}).get('downbeats') or []
        bars = bt[[i for i in dn if 0 <= i < len(bt)]] if len(bt) else np.zeros(0)
        np.savez_compressed(os.path.join(OUT, '%s_roll.npz' % key), spec=S, lo=lo, hi=hi, dt=dt, t0=t0, ex=EX,
                            bp=np.asarray(inside(bp), np.float32).reshape(-1, 4),
                            own=np.asarray(inside(own), np.float32).reshape(-1, 4),
                            hits=np.asarray([h for h in (hits or []) if t0 <= h < t0 + EX], np.float32),
                            bars=np.asarray([b for b in bars if t0 <= b < t0 + EX], np.float32),
                            beats=np.asarray([b for b in bt if t0 <= b < t0 + EX], np.float32), **chans)
    with open(os.path.join(OUT, 'stats.json'), 'w') as f:
        json.dump(stats, f, indent=1)
    log('DONE', len(stats))


if __name__ == '__main__':
    main()
