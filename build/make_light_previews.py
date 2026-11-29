"""Light previews for Mixxer's library: from each approved Beat Lights clip at 120 (renders/<code>_120.mp4), bars 3
and 4 (frames 96-191: a crash, the fill, the chugs; L20's drop) as a 24-frame strip at 224 x 126, each frame the
brightest of 4 (so a one-frame flash always shows), played at 6 frames a second: the clip's own time.

    python3 make_light_previews.py <Beat Lights dir> <out dir>
"""
import os
import subprocess
import sys

import numpy as np
from PIL import Image

LAB, OUT = sys.argv[1], sys.argv[2]
W, H, F0, N, POOL = 224, 126, 96, 96, 4
os.makedirs(OUT, exist_ok=True)
codes = ['L%d' % k for k in range(1, 24)] + ['K1', 'K2', 'K3']
for code in codes:
    src = os.path.join(LAB, 'renders', '%s_120.mp4' % code)
    cmd = ['ffmpeg', '-v', 'error', '-i', src, '-vf', "select='between(n\\,%d\\,%d)',scale=%d:%d:flags=area" %
           (F0, F0 + N - 1, W, H), '-vsync', '0', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    fr = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)
    lum = (fr.astype(np.float32) / 255.0) @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    lum = lum.reshape(len(fr), -1).mean(axis=1)
    picks = [g * POOL + int(np.argmax(lum[g * POOL:(g + 1) * POOL])) for g in range(len(fr) // POOL)]
    strip = np.concatenate([fr[i] for i in picks], axis=1)
    Image.fromarray(strip).save(os.path.join(OUT, code + '.jpg'), quality=86)
    print(code, len(fr), 'frames ->', len(picks), 'tiles', strip.shape, flush=True)
