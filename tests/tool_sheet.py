"""Contact sheet of test renders (plain Python 3 + Pillow): python3 tool_sheet.py <folder> <out.jpg> [cols]
Transparent (RGBA) renders are shown over a checkerboard; each tile gets its name."""
import glob
import os
import sys

from PIL import Image, ImageDraw

folder, out = sys.argv[1], sys.argv[2]
cols = int(sys.argv[3]) if len(sys.argv) > 3 else 4
NAMES = {'look_TOWER': 'Ring Tower', 'look_SPEC_TUNNEL': 'Spectrum Tunnel', 'look_PLANET': 'Planet Rings',
         'look_EKG': 'Heartbeat', 'look_LISSAJOUS': 'Lissajous', 'look_STEM_RINGS': 'Stem Rings',
         'look_CURTAIN': 'Spectrum Wall', 'look_CROSS': 'Crossfire', 'env_LASERS': 'Laser Show',
         'env_CROWD': 'Concert Crowd', 'env_OCEAN': 'Night Ocean', 'env_AURORA': 'Aurora',
         'env_DESERT': 'Desert Moon', 'env_TRANSPARENT': 'Transparent (alpha)'}
order = list(NAMES)
fs = sorted(glob.glob(os.path.join(folder, '*.png')),
            key=lambda f: order.index(os.path.basename(f)[:-4]) if os.path.basename(f)[:-4] in order else 99)
fs = [f for f in fs if os.path.basename(f)[:-4] in NAMES]
w, h, bar = 640, 360, 26
rows = (len(fs) + cols - 1) // cols
sheet = Image.new('RGB', (cols * w, rows * (h + bar)), (14, 14, 15))
d = ImageDraw.Draw(sheet)


def checker(size, n=16):
    c = Image.new('RGB', size, (60, 60, 64))
    dc = ImageDraw.Draw(c)
    for y in range(0, size[1], n):
        for x in range(0, size[0], n):
            if (x // n + y // n) % 2 == 0:
                dc.rectangle([x, y, x + n - 1, y + n - 1], fill=(92, 92, 98))
    return c


for i, f in enumerate(fs):
    im = Image.open(f)
    key = os.path.basename(f)[:-4]
    if im.mode == 'RGBA' and key == 'env_TRANSPARENT':
        bg = checker(im.size)
        bg.paste(im, (0, 0), im)
        im = bg
    im = im.convert('RGB').resize((w, h))
    x, y = (i % cols) * w, (i // cols) * (h + bar)
    sheet.paste(im, (x, y + bar))
    d.text((x + 8, y + 7), NAMES[key], fill=(235, 235, 235))
sheet.save(out, quality=90)
print(out, sheet.size, len(fs))
