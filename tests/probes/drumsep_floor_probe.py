"""Probe: each DrumSep piece's hits measured against the whole drums stem's loud level (same band), per song in a
drumsep_bleed_probe work dir.  <python> drumsep_floor_probe.py <src> <work dir> <name> ..."""
import os
import sys

import numpy as np

SRC, WORK = sys.argv[1:3]
sys.path.insert(0, SRC)
from mixxer.engine import audio_io, channels, dsp  # noqa: E402

ROLE = {'kick': 'KICK', 'snare': 'SNARE', 'toms': 'TOMS', 'hats': 'HIHAT', 'cymbals': 'CYMBALS'}
LAB = {'KICK': 'Kick', 'SNARE': 'Snare', 'TOMS': 'Toms', 'HIHAT': 'HiHat', 'CYMBALS': 'Cymbals', 'DRUMREST': 'DrumsRest'}
for name in sys.argv[3:]:
    d = os.path.join(WORK, name)
    srcs = {r: channels.Source(r, *audio_io.load(os.path.join(d, 'pieces', 'drums_%s.wav' % lab)))
            for r, lab in LAB.items()}
    srcs['DRUMS'] = channels.Source('DRUMS', *audio_io.load(os.path.join(d, 'drums.wav')))
    specs = {s['name']: s for s in channels.default_specs(['MIX', 'DRUMS'] + list(LAB), drumsep=True)}
    rate = srcs['KICK'].rate
    print('== %s' % name)
    sp_list = [specs[k] for k in ROLE]
    bt = {'beat_times': [0.0, 1.0], 'beat0_index': 0, 'beats_per_bar': 4}
    _, mf = channels.compute(sp_list, srcs, 24, int(len(srcs['DRUMS'].mono) / srcs['DRUMS'].sr * 24), bt)
    print('  with the floor (defaults):', {k: mf[k]['hits'] for k in ROLE})
    for k, r in ROLE.items():
        sp = specs[k]
        t, s = channels.detect_hits(srcs[r], sp['low'], sp['high'], sp['sensitivity'], sp['min_gap'], sp['method'],
                                    sp['db_range'], sp['curve'], sp.get('min_rise', 2.5), sp.get('reject'))
        Lp = dsp.db(srcs[r].band_power(sp['low'], sp['high']))
        Ld = dsp.db(srcs['DRUMS'].band_power(sp['low'], sp['high']))
        ref = np.percentile(Ld[Ld > Ld.max() - 80], 99.5)
        w = max(1, int(0.03 * rate))
        rel = np.array([Lp[int(x * rate):int(x * rate) + w + 1].max() for x in t]) - ref
        h, e = np.histogram(rel, bins=[-80, -40, -35, -30, -25, -20, -15, -10, -5, 0, 10])
        print('  %-8s %4d hits | vs the drums\' loud level p10 %.1f p50 %.1f p90 %.1f | %s' % (
            k, len(t), *(np.percentile(rel, [10, 50, 90]) if len(rel) else (0, 0, 0)),
            ' '.join('%d..%d:%d' % (e[i], e[i + 1], h[i]) for i in range(len(h)) if h[i])))
