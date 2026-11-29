"""Dump Beat This! logits (50 fps) for some files, for offline study of the tempo map:
    <blender python3.13> -s -E tool_bt_dump.py <src> <site> <site_beats> <torch_home> <out_dir> file.wav ...
-> <out_dir>/<file name>.npz with beat, down (float32 logits)."""
import os
import sys

import numpy as np

SRC, SITE, BSITE, TH, OUT = sys.argv[1:6]
sys.path.insert(0, SRC)
from mixxer.engine import audio_io  # noqa: E402
from mixxer.sep import beatthis  # noqa: E402

os.makedirs(OUT, exist_ok=True)
for p in sys.argv[6:]:
    x, sr = audio_io.load(p, tmpdir=OUT)
    b, d, dev, secs = beatthis.logits(x, sr, device='auto', site=SITE, beats_site=BSITE, torch_home=TH)
    name = os.path.splitext(os.path.basename(p))[0]
    np.savez(os.path.join(OUT, name + '.npz'), beat=b, down=d)
    print(name, len(b), dev, secs, flush=True)
