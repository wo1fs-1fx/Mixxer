"""Make the viewport's welcome logo (src/mixxer/assets/wordmark.npz) and the splash from the Mixxer logo (v26).

    python3 build/make_logo_npz.py [branding/Mixxer_logo.png]      (any Python 3 with numpy and Pillow)

The logo PNG (RGBA, transparent background) is cropped to what is visible (alpha > 8, 12 px margin) and written as
`rgba` (uint8, premultiplied, rows bottom-up) for ui.py, which draws it above the drop zone with ALPHA_PREMULT.
The splash (branding/splash.png 501x250 and splash_2x.png 1002x500, Help > Splash Screen) is the logo on the app
icon's charcoal. The app icon itself is branding/Mixxer_1024.png as given (build_app.py makes the .icns from it).
"""
import os
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'branding', 'Mixxer_logo.png')
logo = Image.open(src).convert('RGBA')
a = np.asarray(logo)
ys, xs = np.where(a[..., 3] > 8)
m = 12
crop = logo.crop((max(0, xs.min() - m), max(0, ys.min() - m), min(a.shape[1], xs.max() + m + 1),
                  min(a.shape[0], ys.max() + m + 1)))
c = np.asarray(crop).astype(np.float32) / 255.0
pm = np.concatenate([c[..., :3] * c[..., 3:4], c[..., 3:4]], axis=2)
rgba = np.round(pm[::-1] * 255).astype(np.uint8)
out = os.path.join(ROOT, 'src', 'mixxer', 'assets', 'wordmark.npz')
np.savez_compressed(out, rgba=rgba)
print('logo', crop.size, '->', out)
for (W, H), name in (((1002, 500), 'splash_2x.png'), ((501, 250), 'splash.png')):
    yy = np.linspace(0.0, 1.0, H)[:, None]
    xx = np.linspace(-1.0, 1.0, W)[None, :]
    base = 0.105 + 0.03 * (1.0 - yy) - 0.025 * xx ** 2          # a soft charcoal, lighter at the top
    bg = np.clip(np.stack([base, base, base * 1.04], axis=2), 0, 1)
    img = Image.fromarray(np.round(bg * 255).astype(np.uint8), 'RGB').convert('RGBA')
    lh = int(H * 0.84)
    lw = int(crop.size[0] * lh / crop.size[1])
    img.alpha_composite(crop.resize((lw, lh), Image.LANCZOS), ((W - lw) // 2, (H - lh) // 2))
    img.convert('RGB').save(os.path.join(ROOT, 'branding', name))
    print(name, (W, H))
