"""Draw tool_bass_eval.py's results: one sheet per song (Basic Pitch over Mixxer's own, on the bass stem's low
spectrum, with the bar lines, Mixxer's bass hits and both bass_note / bass_pitch channels), and MP3s of the clips.

    python3 make_bass_sheets.py <eval_dir>        (numpy + Pillow; ffmpeg for the MP3s)
"""
import json
import os
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

D = sys.argv[1]
W, LEFT, RIGHT = 1400, 64, 24
BG, PANEL, GRID, TEXT, DIM = (15, 17, 21), (21, 24, 30), (255, 255, 255), (226, 230, 236), (140, 148, 160)
COL = {'basic_pitch': (56, 214, 255), 'own': (255, 138, 61)}
NAME = {'basic_pitch': 'A  Basic Pitch', 'own': 'B  Mixxer\'s own'}
NOTE = ('C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B')


def font(size, bold=False):
    for p in ('/usr/share/fonts/opentype/inter/Inter-%s.otf' % ('SemiBold' if bold else 'Regular'),
              '/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf' % ('-Bold' if bold else '')):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


F_T, F_H, F_S, F_X = font(22, True), font(16, True), font(13), font(11)


def name(m):
    m = int(round(m))
    return '%s%d' % (NOTE[m % 12], m // 12 - 1)


def ramp(v):
    """dB (already 0..1) -> a dark blue-grey ramp."""
    stops = np.array([[15, 17, 21], [32, 40, 54], [70, 88, 112], [150, 168, 190], [235, 240, 248]], np.float64)
    x = np.clip(v, 0, 1) * (len(stops) - 1)
    i = np.minimum(x.astype(int), len(stops) - 2)
    f = (x - i)[..., None]
    return (stops[i] * (1 - f) + stops[i + 1] * f).astype(np.uint8)


def spec_image(z, w, h):
    S = z['spec']
    top = np.percentile(S, 99.7)
    v = np.clip((S - (top - 60.0)) / 60.0, 0, 1) ** 1.3
    img = Image.fromarray(ramp(v[::-1]), 'RGB')          # high notes on top
    return img.resize((w, h), Image.BILINEAR)


def panel(dr, im, z, key, y0, h, ch_h, stats):
    x0, x1 = LEFT, W - RIGHT
    w = x1 - x0
    t0, ex = float(z['t0']), float(z['ex'])
    lo, hi = float(z['lo']), float(z['hi'])
    X = lambda t: x0 + (t - t0) / ex * w  # noqa: E731
    Y = lambda m: y0 + h - (m - lo) / (hi - lo) * h  # noqa: E731
    im.paste(spec_image(z, w, h), (x0, y0))
    ov = Image.new('RGBA', im.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    for b in z['beats']:
        od.line([(X(b), y0), (X(b), y0 + h)], fill=GRID + (22,), width=1)
    for b in z['bars']:
        od.line([(X(b), y0), (X(b), y0 + h)], fill=GRID + (70,), width=1)
    c = COL[key]
    for s, e, m, v in z['bp' if key == 'basic_pitch' else 'own']:
        xa, xb = max(X(s), x0), min(X(e), x1)
        ya, yb = Y(m + 0.5), Y(m - 0.5)
        od.rectangle([xa, ya, max(xa + 1, xb), yb], fill=c + (150,), outline=c + (255,))
        if xb - xa > 26:
            od.text((xa + 3, ya - 14), name(m), fill=c + (255,), font=F_X)
    for t in z['hits']:
        od.line([(X(t), y0 + h - 7), (X(t), y0 + h)], fill=(255, 255, 255, 220), width=2)
    im.alpha_composite(ov) if im.mode == 'RGBA' else im.paste(Image.alpha_composite(im.convert('RGBA'), ov)
                                                              .convert('RGB'))
    dr = ImageDraw.Draw(im)
    for m in range(int(np.ceil(lo)), int(hi) + 1):
        if m % 12 in (4, 9) or m % 12 == 2 and m < 40:            # E, A (and D low) as landmarks
            yy = Y(m)
            dr.line([(x0 - 6, yy), (x0, yy)], fill=DIM)
            dr.text((8, yy - 7), name(m), fill=DIM, font=F_X)
    st = stats[key]
    sync = st.get('sync') or {}
    dr.text((x0, y0 - 24), NAME[key], fill=c, font=F_H)
    dr.text((x0 + 150, y0 - 22), '%d notes in the song, %s to %s (mostly %s), %d a minute  ·  starts within 50 ms of '
            'a bass hit: %d %%  ·  %.1f s' % (st['count'], st['lo_name'], st['hi_name'], st['median_name'],
                                              round(st['per_minute']), round(100 * sync.get('within_50ms', 0)),
                                              st['seconds']), fill=TEXT, font=F_S)
    # the channels
    cy0 = y0 + h + 8
    dr.rectangle([x0, cy0, x1, cy0 + ch_h], fill=PANEL)
    note, pitch = z[key + '_note'], z[key + '_pitch']
    n = len(note)
    for i in range(n):
        xa, xb = x0 + i / n * w, x0 + (i + 1) / n * w
        dr.rectangle([xa, cy0 + ch_h - note[i] * (ch_h - 4), xb, cy0 + ch_h], fill=tuple(int(q * 0.8) for q in c))
    pts = [(x0 + (i + 0.5) / n * w, cy0 + ch_h - 2 - pitch[i] * (ch_h - 6)) for i in range(n)]
    dr.line(pts, fill=(245, 245, 245), width=2)
    dr.text((x1 - 300, cy0 + 3), 'bass_note (bars)  ·  bass_pitch (line, 0 %s .. 1 %s)' % (
        name(z[key + '_range'][0]), name(z[key + '_range'][1])), fill=DIM, font=F_X)
    return cy0 + ch_h


def sheet(key, stats):
    z = dict(np.load(os.path.join(D, '%s_roll.npz' % key)))
    st = stats[key]
    h, ch_h = 250, 56
    H = 70 + 2 * (h + ch_h + 52) + 46
    im = Image.new('RGB', (W, H), BG)
    dr = ImageDraw.Draw(im)
    t0, ex = float(z['t0']), float(z['ex'])
    dr.text((LEFT, 16), st['song'], fill=TEXT, font=F_T)
    dr.text((LEFT, 46), 'bass stem %s  ·  %s to %s, %s  ·  the same note where both hear one: %d %% (pitch class %d %%)'
            % (st['stem'][:60], tm(t0), tm(t0 + ex), st['excerpt']['why'], round(100 * st['agree']['same_note']),
               round(100 * st['agree']['same_pitch_class'])), fill=DIM, font=F_S)
    y = 100
    for key2 in ('basic_pitch', 'own'):
        y = panel(dr, im, z, key2, y, h, ch_h, st) + 52
    dr = ImageDraw.Draw(im)
    dr.text((LEFT, H - 34), 'Low spectrum of the bass stem (25 to 420 Hz), notes as bars, bar lines bright, beats '
            'faint, Mixxer\'s bass hits as white ticks at the bottom. Listen: %s_basic_pitch.mp3 and %s_own.mp3 '
            '(the stem with a synth playing the notes).' % (key, key), fill=DIM, font=F_X)
    p = os.path.join(D, '%s_sheet.png' % key)
    im.save(p)
    return p


def tm(s):
    return '%d:%04.1f' % (int(s // 60), s % 60)


def main():
    stats = json.load(open(os.path.join(D, 'stats.json')))
    ff = shutil.which('ffmpeg')
    for key in stats:
        print(sheet(key, stats))
        if ff:
            for nm in ('stem', 'basic_pitch', 'own'):
                w = os.path.join(D, '%s_%s.wav' % (key, nm))
                if os.path.exists(w):
                    subprocess.run([ff, '-y', '-loglevel', 'error', '-i', w, '-codec:a', 'libmp3lame', '-b:a', '128k',
                                    w[:-4] + '.mp3'], check=True)


if __name__ == '__main__':
    main()
