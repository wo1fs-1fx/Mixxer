"""Probe: tom (and other piece) hits from DrumSep, with and without a bleed rule, on a few drum stems.
    <python> drumsep_bleed_probe.py <src> <runtime> <work dir> <name>=<drums wav>[@start,dur] ...
A pieces folder per name is kept in the work dir (DrumSep runs once per drums file)."""
import os
import sys

import numpy as np

SRC, RT, WORK = sys.argv[1:4]
sys.path.insert(0, SRC)
from mixxer.engine import audio_io, channels, dsp  # noqa: E402
from mixxer.sep import separate  # noqa: E402

os.makedirs(WORK, exist_ok=True)
ROLE = {'kick': 'KICK', 'snare': 'SNARE', 'toms': 'TOMS', 'hats': 'HIHAT', 'cymbals': 'CYMBALS'}
for arg in sys.argv[4:]:
    name, spec = arg.split('=', 1)
    path, _, rng = spec.partition('@')
    d = os.path.join(WORK, name)
    os.makedirs(d, exist_ok=True)
    src_wav = os.path.join(d, 'drums.wav')
    if not os.path.exists(src_wav):
        x, sr = audio_io.load(path, tmpdir=d)
        if rng:
            a, b = [float(v) for v in rng.split(',')]
            x = x[int(a * sr):int((a + b) * sr)]
        audio_io.write_wav(src_wav, x, sr, 16)
    if not os.path.exists(os.path.join(d, 'pieces', 'drums_Kick.wav')):
        separate.run_drumsep(src_wav, os.path.join(d, 'pieces'), runtime=RT, site=os.path.join(RT, 'site'),
                             torch_home=os.path.join(RT, 'torch_home'), song_name='drums',
                             read_audio=lambda p: audio_io.load(p, tmpdir=d), write_wav=audio_io.write_wav)
        separate.release()
    files = {'KICK': 'Kick', 'SNARE': 'Snare', 'TOMS': 'Toms', 'HIHAT': 'HiHat', 'CYMBALS': 'Cymbals',
             'DRUMREST': 'DrumsRest'}
    srcs = {}
    for r, lab in files.items():
        x, sr = audio_io.load(os.path.join(d, 'pieces', 'drums_%s.wav' % lab))
        srcs[r] = channels.Source(r, x, sr)
    x, sr = audio_io.load(src_wav)
    srcs['DRUMS'] = channels.Source('DRUMS', x, sr)
    dur = len(x) / float(sr)
    roles = ['MIX', 'DRUMS'] + list(files)
    specs = {s['name']: s for s in channels.default_specs(roles, drumsep=True)}
    rate = srcs['KICK'].rate
    L = {r: dsp.db(s.band_power(20, 20000)) for r, s in srcs.items()}
    ref = {r: np.percentile(v[v > v.max() - 80], 99.5) for r, v in L.items()}
    hits = {}
    for k, r in ROLE.items():
        sp = specs[k]
        t, s = channels.detect_hits(srcs[r], sp['low'], sp['high'], sp['sensitivity'], sp['min_gap'], sp['method'],
                                    sp['db_range'], sp['curve'], sp.get('min_rise', 2.5), sp.get('reject'))
        hits[k] = (t, s)
    print('== %s: %.0f s of drums' % (name, dur))
    for k, (t, s) in hits.items():
        r = ROLE[k]
        rel = np.array([L[r][int(x * rate):int(x * rate) + 4].max() for x in t]) - ref[r]
        out = []
        for margin in (9, 12, 15):
            drop = 0
            for x, a_p in zip(t, rel):
                i = int(x * rate)
                bleed = False
                for k2 in ('kick', 'snare') if k == 'toms' else ('kick', 'snare', 'toms'):
                    if k2 == k:
                        continue
                    t2 = hits[k2][0]
                    if len(t2) and np.min(np.abs(t2 - x)) < 0.025:
                        a_q = L[ROLE[k2]][i:i + 4].max() - ref[ROLE[k2]]
                        if a_q - a_p > margin:
                            bleed = True
                drop += bleed
            out.append('margin %d dB: -%d' % (margin, drop))
        print('  %-8s %4d hits (%.1f/s) | strengths p50 %.2f | under loud hits p50 %.1f dB | bleed rule %s' % (
            k, len(t), len(t) / dur, float(np.median(s)) if len(s) else 0, float(np.median(rel)) if len(rel) else 0,
            ', '.join(out)))
