"""Turn the branding renders into the app icon (macOS squircle, 1024) and splash images (PIL)."""
import sys
from PIL import Image, ImageDraw, ImageFilter
import numpy as np
src_icon, src_splash, out_dir = sys.argv[1], sys.argv[2], sys.argv[3]
S = 1024
im = Image.open(src_icon).convert('RGB').resize((S, S), Image.LANCZOS)
# superellipse (squircle) mask, 824 px body with the macOS 100 px margin
n = 5.0
body = 824
off = (S - body) / 2
yy, xx = np.mgrid[0:S, 0:S].astype(np.float64)
u = np.abs((xx + 0.5 - S / 2) / (body / 2))
v = np.abs((yy + 0.5 - S / 2) / (body / 2))
d = u ** n + v ** n
mask = np.clip((1.0 - d) * 60.0 + 0.5, 0, 1)  # ~1 px soft edge
# content: scale the render a bit beyond the body so the tunnel fills it
content = im.resize((int(body * 1.08), int(body * 1.08)), Image.LANCZOS)
canvas = Image.new('RGB', (S, S), (0, 0, 0))
o = int((S - content.size[0]) / 2)
canvas.paste(content, (o, o))
a = np.asarray(canvas).astype(np.float64) / 255.0
# inner vignette + a thin dark-red rim
rr = np.sqrt(((xx - S / 2) / (body / 2)) ** 2 + ((yy - S / 2) / (body / 2)) ** 2)
a *= np.clip(1.15 - 0.35 * rr ** 2, 0.55, 1.0)[..., None]
rim = np.clip(1.0 - np.abs(d - 0.93) * 40.0, 0, 1) * (d < 1.0)
a = a * (1 - 0.6 * rim[..., None]) + rim[..., None] * np.array([0.35, 0.03, 0.02]) * 0.6
rgba = np.dstack([np.clip(a, 0, 1), mask])
icon = Image.fromarray((rgba * 255).astype(np.uint8), 'RGBA')
icon.save(out_dir + '/Mixxer_1024.png')
icon.resize((256, 256), Image.LANCZOS).save(out_dir + '/Mixxer_256.png')
sp = Image.open(src_splash).convert('RGB')
sp.resize((1002, 500), Image.LANCZOS).save(out_dir + '/splash_2x.png')
sp.resize((501, 250), Image.LANCZOS).save(out_dir + '/splash.png')
print('ok')
