"""Write short WAV excerpts of songs for the live-analysis tests (any Python 3 with numpy; macOS decodes with afconvert).

    python3 tool_excerpt.py <src_dir_with_mixxer> <out_dir> <file> <start_s> <dur_s> <name> [...more file start dur name]
"""
import os
import sys

argv = sys.argv[1:]
sys.path.insert(0, argv[0])
from mixxer.engine import audio_io  # noqa: E402

out = argv[1]
os.makedirs(out, exist_ok=True)
rest = argv[2:]
for i in range(0, len(rest), 4):
    path, s0, dur, name = rest[i], float(rest[i + 1]), float(rest[i + 2]), rest[i + 3]
    x, sr = audio_io.load(path, tmpdir=os.path.join(out, '_tmp'))
    a, b = int(s0 * sr), int((s0 + dur) * sr)
    audio_io.write_wav(os.path.join(out, name), x[a:b], sr, bits=16)
    print('EXCERPT', name, sr, x.shape, '->', b - a, flush=True)
