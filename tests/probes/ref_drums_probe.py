"""Probe: each model's drums of a song excerpt against a drums stem made elsewhere (Logic Pro's Stem Splitter, say):
how far the difference sits under the reference (dB, higher = closer).
    <python> ref_drums_probe.py <src> <song dir from tool_stems_check> <reference drums> <start_s> <dur_s> <runtime>"""
import os
import sys

import numpy as np

SRC, SONG, REF = sys.argv[1:4]
START, DUR = float(sys.argv[4]), float(sys.argv[5])
RT = sys.argv[6] if len(sys.argv) > 6 else ''
sys.path.insert(0, SRC)
if RT:
    sys.path.insert(0, os.path.join(RT, 'site'))          # (torch and julius for the resampling)
from mixxer.engine import audio_io, stemsets  # noqa: E402
from mixxer.sep import separate  # noqa: E402

x, sr = audio_io.load(REF)
ref = x[int(START * sr):int((START + DUR) * sr)]
tmp = os.path.join(SONG, '_ref_probe.wav')
audio_io.write_wav(tmp, ref, sr, 32)
ref44 = separate._read_stereo(tmp, 44100, audio_io.load).T            # (n, 2) at 44.1 kHz like the stems
os.remove(tmp)
for sid in ('htdemucs', 'htdemucs_6s', 'htdemucs_ft', 'bs_roformer_sw'):
    lst = stemsets.read_listing(SONG, sid)
    if not lst:
        continue
    d, dsr = audio_io.load(dict(lst['stems'])['DRUMS'])
    n = min(len(d), len(ref44))
    best = None
    for lag in range(-64, 65):                    # (a split can sit a few samples off)
        a = d[max(0, lag):n + min(0, lag)].astype(np.float64)
        b = ref44[max(0, -lag):n - max(0, lag)].astype(np.float64)
        m = min(len(a), len(b))
        e = 10 * np.log10(np.mean(b[:m] ** 2) / (np.mean((a[:m] - b[:m]) ** 2) + 1e-20))
        if best is None or e > best[0]:
            best = (e, lag)
    print('%-16s drums vs the reference: the difference is %.1f dB under it (lag %d samples)' % (sid, best[0], best[1]))
