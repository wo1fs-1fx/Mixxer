"""Synthetic songs with their drums written out bar by bar, for the plain-Python tests (test_feel.py,
test_projecttempo.py): an analysis as Mixxer writes it (beats, tempo map, sections, hit channels, the mix waveform,
the loudness and the section channels), without any audio decoding.
"""
import math

import numpy as np

from mixxer.engine import feel, structure, tempomap

FPS = 24
SR = 8000


# 16 sixteenths a 4/4 bar: x = a hit, o = a ghost note (strength 0.4)
PATTERNS = {
    'blast': {'kick': 'xxxxxxxxxxxxxxxx', 'snare': 'x.x.x.x.x.x.x.x.', 'cymbals': 'x.x.x.x.x.x.x.x.'},
    'half': {'kick': 'x.....x.........', 'snare': '........x.......', 'hats': 'x...x...x...x...'},
    'rock': {'kick': 'x.......x.......', 'snare': '....x.......x...', 'hats': 'x.x.x.x.x.x.x.x.'},
    'punk': {'kick': '..x...x...x...x.', 'snare': 'x...x...x...x...', 'hats': 'x.x.x.x.x.x.x.x.'},
    'doom': {'kick': 'x...............', 'snare': '........x.......', 'hats': 'x...x...x...x...'},
    'dnb': {'kick': 'x.........x.....', 'snare': '..o.x..o..o.x.oo', 'hats': 'x.x.x.x.x.x.x.x.'},
    'dub': {'kick': 'x.........x.....', 'snare': '........x.......', 'hats': 'xxxxxxxxxxxxxxxx'},
    'fill': {'kick': 'x...x...x...x...', 'snare': 'x.x.x.x.x.x.x.x.', 'toms': '.x.x.x.x.x.x.x.x'},
    'none': {},
}


def make_song(parts, name='synthetic', seed=7, piece_source='DRUMS', loud_offset=0.0, strength_scale=1.0):
    """parts: [{label, bars, bpm, pattern, lufs, bright, bass, energy, num (beats a bar), den}] -> (info, arrays):
    an analysis as Mixxer writes it (beats, tempo map, sections, hit channels, the mix waveform with a burst on
    every hit, the momentary loudness, bright / bass / energy / drop / build / bar channels)."""
    rng = np.random.default_rng(seed)
    beat_times, downs, tmap, secs = [], [], [], []
    hits = {k: ([], []) for k in feel.PIECES}
    t = 0.0
    bar_i = 0
    sec_rows = []
    for p in parts:
        num = int(p.get('num', 4))
        den = int(p.get('den', 4))
        q = 4.0 / den                        # a beat in quarter notes (x/8: eighths)
        bpm = float(p['bpm'])
        beat_s = 60.0 / bpm * q
        t0 = t
        tmap.append({'start': round(t, 4), 'bar': bar_i + 1, 'bpm': bpm, 'num': num, 'den': den, 'beats': num,
                     'factor': 1.0, 'locked': False, 'source': 'detected'})
        pat = PATTERNS[p['pattern']]
        steps = 4 * num if den == 4 else 2 * num   # sixteenths in the bar
        for b in range(int(p['bars'])):
            downs.append(len(beat_times))
            for k in range(num):
                beat_times.append(t + k * beat_s)
            six = beat_s / (4.0 if den == 4 else 2.0)
            for piece, s in pat.items():
                for j in range(steps):
                    ch = s[j % len(s)]
                    if ch in 'xo':
                        tt = t + j * six + float(rng.normal(0.0, 0.002))
                        st = (1.0 if ch == 'x' else 0.4) * (0.92 + 0.08 * float(rng.random())) * strength_scale
                        hits[piece][0].append(max(0.0, tt))
                        hits[piece][1].append(min(1.0, st))
            t += num * beat_s
            bar_i += 1
        sec_rows.append({'start': t0, 'end': t, 'label': p['label'], 'energy': p.get('energy', 0.5),
                         'lufs': p['lufs'] + loud_offset, 'bright': p.get('bright', 0.5), 'bass': p.get('bass', 0.5),
                         'pattern': p['pattern']})
    dur = t + 0.5
    n = int(math.ceil(dur * FPS))
    bt = np.asarray(beat_times)
    pos = tempomap.bar_positions(len(bt), downs, 0)
    tf = (np.arange(n) + 0.999) / FPS
    bar = tempomap.at_times(tf, bt, pos)
    secs = [{'start': s['start'], 'end': s['end'], 'label': s['label'], 'energy': s['energy'],
             'drop_start': s['label'] == 'Drop'} for s in sec_rows]
    secs[0]['start'] = 0.0
    sc = structure.section_channels(secs, FPS, n, 2.0)
    bright, bass = np.zeros(n), np.zeros(n)
    mom = np.full(int(dur * 10) + 1, -70.0)
    for s in sec_rows:
        m = (tf >= s['start']) & (tf < s['end'])
        bright[m], bass[m] = s['bright'], s['bass']
        k0, k1 = int(s['start'] * 10), int(s['end'] * 10)
        mom[k0:k1] = s['lufs']
    # the mix: a short burst on every hit (louder sections louder), a soft pad onset on every beat of drumless parts
    w = np.zeros(int(dur * SR) + SR)
    burst = (np.exp(-np.arange(int(0.025 * SR)) / (0.006 * SR)) *
             rng.normal(0.0, 1.0, int(0.025 * SR))).astype(np.float64)
    for piece, (ts, ss) in hits.items():
        for tt, st in zip(ts, ss):
            sec = next((s for s in sec_rows if s['start'] <= tt < s['end']), sec_rows[-1])
            g = 10.0 ** ((sec['lufs'] + 10.0) / 20.0) * st
            i = int(tt * SR)
            w[i:i + len(burst)] += g * burst[:len(w) - i]
    for s in sec_rows:
        if s['pattern'] == 'none':
            g = 10.0 ** ((s['lufs'] + 10.0) / 20.0) * 0.5
            bpm = next(p['bpm'] for p in parts if p['label'] == s['label'])
            tt = s['start']
            while tt < s['end']:
                i = int(tt * SR)
                w[i:i + len(burst)] += g * burst[:len(w) - i]
                tt += 60.0 / bpm
    w += rng.normal(0.0, 1e-4, len(w))
    w = w / max(float(np.percentile(np.abs(w), 99.97)), 1e-9)
    chans = {}
    for k, (ts, ss) in hits.items():
        if ts:
            o = np.argsort(ts)
            chans[k] = {'name': k, 'kind': 'HITS', 'source': piece_source if piece_source != 'PIECES' else
                        k.upper().replace('HATS', 'HIHAT'), 'hits': len(ts),
                        'hit_times': [round(float(x), 4) for x in np.asarray(ts)[o]],
                        'hit_strengths': [round(float(x), 3) for x in np.asarray(ss)[o]]}
    bpms = [p['bpm'] for p in parts]
    info = {'version': 2, 'name': name, 'duration': dur, 'fps': FPS, 'n_frames': n, 'wave_sr': SR,
            'beats': {'mode': 'MAP' if len(set(bpms)) > 1 or len(parts) > 1 else 'STEADY', 'bpm': float(np.median(bpms)),
                      'bpm_min': min(bpms), 'bpm_max': max(bpms), 'beat_times': [float(x) for x in bt],
                      'beat0_index': 0, 'beat0_time': 0.0, 'downbeats': downs, 'beats_per_bar': 4,
                      'tempo_map': tmap},
            'sections': secs, 'channels': chans, 'spectrum': {'bands': 64, 'centers_hz': []}}
    arrays = {'ch_bar': bar.astype(np.float32), 'ch_beat': (bar * 4).astype(np.float32),
              'ch_bright': bright.astype(np.float32), 'ch_bass': bass.astype(np.float32),
              'loud_momentary': mom.astype(np.float32), 'wave_mix': w.astype(np.float16)}
    for k, v in sc.items():
        arrays['ch_' + k] = v
    info['_rows'] = sec_rows
    info['_hits'] = hits
    return info, arrays
