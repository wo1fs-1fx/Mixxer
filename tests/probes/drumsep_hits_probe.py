"""Probe: DrumSep pieces' hits on a song folder from tool_stems_check (which analysis: the one with drumsep).
For each piece channel: hits, strengths, how many coincide (+-20 ms) with a louder piece's hit, the piece's level at
its hits vs its loud hits, and the other pieces' level at the same moment (bleed check).

    <python> drumsep_hits_probe.py <src> <song dir>
"""
import glob
import json
import os
import sys

import numpy as np

SRC, SONG = sys.argv[1:3]
sys.path.insert(0, SRC)
from mixxer.engine import audio_io, channels, dsp  # noqa: E402

an = None
for p in sorted(glob.glob(os.path.join(SONG, 'analyses', '*', 'analysis.json'))):
    d = json.load(open(p))
    if d.get('drumsep') and (d.get('separation') or {}).get('set') == 'bs_roformer_sw':
        an = d
        break
assert an, 'no SW + DrumSep analysis'
srcs = {s['role']: s['path'] for s in an['sources']}
ch = an['channels']
src = {}
for r in ('KICK', 'SNARE', 'TOMS', 'HIHAT', 'CYMBALS', 'DRUMREST', 'DRUMS'):
    x, sr = audio_io.load(srcs[r])
    src[r] = channels.Source(r, x, sr)
lvl = {r: dsp.db(s.band_power(20, 20000)) for r, s in src.items()}
rate = src['KICK'].rate
times = {k: np.asarray(ch[k]['hit_times']) for k in ('kick', 'snare', 'toms', 'hats', 'cymbals')}
role = {'kick': 'KICK', 'snare': 'SNARE', 'toms': 'TOMS', 'hats': 'HIHAT', 'cymbals': 'CYMBALS'}
for k, t in times.items():
    r = role[k]
    L = lvl[r]
    ref = np.percentile(L[L > L.max() - 80], 99.5)
    at = np.array([L[int(x * rate):int(x * rate) + 4].max() for x in t]) - ref
    others = {}
    for k2, t2 in times.items():
        if k2 == k or not len(t2):
            continue
        near = np.array([np.min(np.abs(t2 - x)) < 0.02 for x in t]) if len(t) else np.zeros(0, bool)
        others[k2] = int(near.sum())
    # the loudest other piece at the hit (relative to this piece's own level there)
    dom = []
    for x in t:
        i = int(x * rate)
        me = L[i:i + 4].max()
        best = max(lvl[role[k2]][i:i + 4].max() for k2 in role if k2 != k)
        dom.append(best - me)
    dom = np.array(dom)
    st = np.asarray(ch[k].get('hit_strengths') or [])
    print('%-8s %4d hits | level at hit vs loud hits (dB) p10 %.1f p50 %.1f p90 %.1f | coincide %s | another piece '
          'louder by >10 dB at %d hits, >6 dB at %d' % (k, len(t), *(np.percentile(at, [10, 50, 90]) if len(at) else
                                                                     (0, 0, 0)), others, int((dom > 10).sum()),
                                                      int((dom > 6).sum())))
    if len(at):
        h, e = np.histogram(at, bins=[-60, -40, -30, -25, -20, -15, -10, -5, 0, 5])
        print('          level histogram:', ' '.join('%d..%d:%d' % (e[i], e[i + 1], h[i]) for i in range(len(h))))
# energy share of each piece in the drums
tot = {r: float(np.mean(src[r].mono.astype(np.float64) ** 2)) for r in src}
print('energy share of the drums:', {r: round(10 * np.log10(tot[r] / tot['DRUMS']), 1) for r in tot})
