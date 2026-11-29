"""v36: the still parts of two Looks baked once, when their groups are built, into packed float images their
geometry nodes sample (a field the music never changes, worked out every frame, made them too slow to play):

  MX Memory Photo   Cinematic Cookie's stand-in family photo for the memory smear (his garden at FRAGMENTS 3:49:
                    dark trees, golden-green leaf clumps, a grey tiled roof, grass, an orange post, a figure in a white
                    shirt): RGB its colour, A its depth (0 near .. 1 far)
  MX Memory Fields  the smear's still noises: R his curtain noise (u x 240, v x 10), G his dissolve noise, B a white
                    noise
  MX Moon Height    his moon: R the height (his three crater layers with the rim profile and a Hetero-Terrain-like
                    noise, in units of his Z), G the big crater's curve, B the small craters', A the noise

Value noise and Voronoi are numpy here (not Blender's own), seeded, so the images are the same on every build.
Nothing here runs at render time: the images are made once and packed in the file.
"""
import numpy as np

import bpy

BAKE_VERSION = 2          # 2: the pixels written after the colour space (v36 fix)


def _hash(ix, iy, seed):
    return np.modf(np.abs(np.sin(ix * 127.1 + iy * 311.7 + seed * 74.7) * 43758.5453))[0]


def vnoise(x, y, cell, seed, octaves=3, pers=0.5, spread=True):
    """Fractal value noise at places x, y (any units) with cells `cell` across -> 0..1 (spread like _nf)."""
    total = np.zeros_like(x, dtype=np.float64)
    amp, norm, c = 1.0, 0.0, float(cell)
    for o in range(int(octaves)):
        gx, gy = x / c, y / c
        x0, y0 = np.floor(gx), np.floor(gy)
        fx, fy = gx - x0, gy - y0
        sx, sy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        s_ = seed + o * 13.1
        a = _hash(x0, y0, s_)
        b = _hash(x0 + 1, y0, s_)
        cc = _hash(x0, y0 + 1, s_)
        d = _hash(x0 + 1, y0 + 1, s_)
        total += amp * ((a + (b - a) * sx) * (1 - sy) + (cc + (d - cc) * sx) * sy)
        norm += amp
        amp *= pers
        c /= 2.0
    v = total / norm
    if spread:
        v = np.clip((v - 0.28) / 0.44, 0.0, 1.0)
    return v


def _blob(x, y, cx, cy, rx, ry):
    return np.exp(-(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2))


def _ell(x, y, cx, cy, rx, ry):
    return (((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2) < 1.0


def _ramp(v, stops):
    v = np.clip(v, 0.0, 1.0)
    ps = [s[0] for s in stops]
    return np.stack([np.interp(v, ps, [s[1][c] for s in stops]) for c in range(3)], -1)


def _put(rgb, dep, mask, col, d):
    m = mask.astype(np.float64)[..., None]
    col = np.asarray(col, np.float64)
    if col.ndim == 1:
        col = np.broadcast_to(col, rgb.shape)
    rgb = rgb * (1.0 - m) + col * m
    dep = np.where(mask > 0.5, d, dep)
    return rgb, dep


def garden(W=1152, H=486):
    """The memory photo (his garden), in his frame's pixels (960 x 405 inside the 1152 x 486 image, y down) ->
    (rgb, depth), rows from the bottom (Blender's order)."""
    j, i = np.mgrid[0:H, 0:W].astype(np.float64)
    u = (i + 0.5) / W
    v = (j + 0.5) / H
    x = u * 1152.0 - 96.0
    y = (1.0 - v) * 486.0 - 40.5
    k = [0]

    def n(cell, octaves=3, pers=0.5):
        k[0] += 1
        return vnoise(x, y, cell, k[0] * 7.31, octaves, pers)
    leaf = [(0.0, (0.012, 0.022, 0.018)), (0.38, (0.09, 0.09, 0.02)), (0.6, (0.46, 0.39, 0.07)),
            (0.8, (0.84, 0.7, 0.2)), (1.0, (0.95, 0.88, 0.55))]
    rgb = _ramp(n(36.0), [(0.0, (0.01, 0.02, 0.02)), (1.0, (0.06, 0.09, 0.07))])
    dep = 0.92 + 0.08 * n(20.0)
    w = (1.3 * _blob(x, y, 150, 185, 260, 85) + 1.1 * _blob(x, y, 390, 70, 190, 55) +
         1.2 * _blob(x, y, 870, 80, 170, 110) + 1.2 * _blob(x, y, 520, 330, 320, 90) +
         0.4 * _blob(x, y, 60, 340, 170, 90) + 0.8 * _blob(x, y, 700, 220, 110, 80) +
         0.6 * _blob(x, y, 250, 260, 120, 60))
    clump = n(42.0, 4, 0.55)
    fol = np.clip((w * (0.35 + clump) - 0.54) / 0.04, 0.0, 1.0)
    lit = 0.55 * n(2.4, 3, 0.6) + 0.55 * clump + 0.25 * n(9.0) - 0.36
    m = fol[..., None]
    rgb = rgb * (1 - m) + _ramp(lit, leaf) * m
    dep = dep * (1 - fol) + (0.22 + 0.42 * (1.0 - clump) + 0.25 * (n(3.0) - 0.5)) * fol
    roof = (np.abs((x - 495.0) / 205.0) ** 3 + np.abs((y - 180.0) / 92.0) ** 2.2) < 1.0
    rows = np.mod(y + 3.0 * np.sin(x * 0.03), 9.0) < 2.2
    ribs = 0.86 + 0.18 * (np.sin(x * 1.05) > 0)
    g = (0.2 + 0.42 * n(14.0) ** 1.5) * ribs * np.where(rows, 0.45, 1.0) * (1.08 - 0.3 * np.clip((y - 90) / 180, 0, 1))
    g = g * np.where(n(10.0) > 0.62, 0.35, 1.0)
    rgb, dep = _put(rgb, dep, roof, np.stack([g, g * 1.01, g * 0.98], -1), 0.5 + 0.08 * n(8.0))
    gy = 262.0 + 18.0 * n(30.0)
    grass = (y > gy) & ((_blob(x, y, 500, 340, 300, 140) + 0.25 * n(25.0)) > 0.42)
    gl = 0.8 * (0.5 * n(1.8, 2) + 0.35 * n(12.0) + 0.2 - 0.3 * (n(4.0) > 0.6))
    rgb, dep = _put(rgb, dep, grass, _ramp(gl, leaf),
                    np.clip(0.42 - 0.3 * (y - gy) / 160.0, 0.08, 0.5) + 0.08 * (n(2.5, 2) - 0.5))
    post = (np.abs(x - 783) < 17) & (y < 262)
    pc = (0.75 + 0.25 * np.cos((x - 783) / 17 * 1.4))[..., None] * np.asarray((0.75, 0.37, 0.1))
    rgb, dep = _put(rgb, dep, post, pc * (0.85 + 0.3 * n(4.0, 2))[..., None], 0.3)
    rgb, dep = _put(rgb, dep, _ell(x, y, 782, 306, 20, 26), (0.86, 0.76, 0.72), 0.3)
    skin, shirt, dress, hair = (0.74, 0.52, 0.4), (0.74, 0.74, 0.7), (0.05, 0.06, 0.09), (0.16, 0.09, 0.05)
    t_ = np.clip((y - 222.0) / 130.0, 0.0, 1.0)
    drs = (y > 222) & (y < 353) & (x > 456 - 10 * t_) & (x < 512 + 12 * t_)
    for msk, col in ((drs, dress), ((x > 452) & (x < 517) & (y > 208) & (y < 262), shirt),
                     (_ell(x, y, 444, 240, 9, 27), skin), ((x > 508) & (x < 523) & (y > 214) & (y < 277), skin),
                     ((x > 461) & (x < 475) & (y > 350) & (y < 382), skin),
                     ((x > 490) & (x < 504) & (y > 350) & (y < 382), skin),
                     (_ell(x, y, 468, 384, 10, 5), (0.08, 0.06, 0.05)), (_ell(x, y, 497, 384, 10, 5), (0.08, 0.06, 0.05)),
                     (_ell(x, y, 485, 178, 27, 31), hair), (_ell(x, y, 483, 193, 17, 19), skin),
                     (_ell(x, y, 485, 166, 25, 12), hair)):
        rgb, dep = _put(rgb, dep, msk, col, 0.12)
    rgb = rgb * (0.78 + 0.35 * _blob(x, y, 500, 220, 520, 260))[..., None] * np.asarray((1.04, 1.0, 0.86))
    return np.clip(rgb, 0.0, 4.0), np.clip(dep, 0.0, 1.0)


def memory_fields(W=1152, H=486):
    """The smear's still noises: his curtain noise (u x 240 across, v x 10 down), his dissolve noise (5 cells down
    the photo's height, 2.37 x across), a white noise."""
    j, i = np.mgrid[0:H, 0:W].astype(np.float64)
    u = (i + 0.5) / W
    v = (j + 0.5) / H
    jm = np.clip((vnoise(u * 240.0, v * 10.0, 1.0, 3.1, 3, 0.55, spread=False) - 0.3) / 0.4, 0.0, 1.0)
    m = np.clip((vnoise(u * 2.37 * 5.0, v * 5.0, 1.0, 9.7, 4, 0.6, spread=False) - 0.32) / 0.36, 0.0, 1.0)
    wn = _hash(i, j, 3.3)
    return jm, m, wn


# ------------------------------------------------------------------------------------ the moon
RIM = ((0.0, 0.0), (0.397, 0.27), (0.72, 1.0), (0.8187, 0.6336), (1.0, 0.5))


def _rim(x):
    return np.interp(np.clip(x, 0.0, 1.0), [p[0] for p in RIM], [p[1] for p in RIM])


def _voronoi_f1(qx, qy, seed):
    """Distance to the nearest of one jittered point per unit cell (Blender's Voronoi F1 at scale 1, randomness 1)."""
    cx, cy = np.floor(qx), np.floor(qy)
    best = np.full(qx.shape, 9.0)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            ix, iy = cx + dx, cy + dy
            px = ix + _hash(ix, iy, seed)
            py = iy + _hash(ix, iy, seed + 5.31)
            best = np.minimum(best, np.hypot(qx - px, qy - py))
    return best


MOON_VERSION = 3        # 3 (v37, round 10: "can we make the craters way bigger ... the moon more detailed"): his
                        # two crater layers at a third of their scale (25 m and 12 m cells, deeper) plus a fine one,
                        # baked at 1024


def moon(N=1024, size=150.0, div=300.0, offset=(1.18, -0.21), scales=(12.0, 24.0, 110.0),
         depths=(0.16, 0.07, 0.012)):
    """His crater field over the plain (size metres, N x N samples, rows from the bottom) -> (height in his Z units,
    big crater curve, small craters' curves, noise). The big layer is placed so one crater sits in the middle."""
    j, i = np.mgrid[0:N, 0:N].astype(np.float64)
    x = ((i + 0.5) / N - 0.5) * size
    y = ((j + 0.5) / N - 0.5) * size
    qx, qy = x / div, y / div
    wob = 0.005 * 2.0
    wx = qx + offset[0] + wob * (vnoise(qx * 5.0, qy * 5.0, 1.0, 1.7, 5, 0.55, spread=False) - 0.5)
    wy = qy + offset[1] + wob * (vnoise(qx * 5.0, qy * 5.0, 1.0, 2.9, 5, 0.55, spread=False) - 0.5)
    # (the big layer: the crater in the middle of the plain - his Offset puts one there)
    d1 = np.hypot(x, y) / (size * 0.37) * 0.2 + 0.1
    c1 = _rim((d1 - 0.1) / 0.2)
    c2 = _rim((_voronoi_f1(wx * scales[0], wy * scales[0], 4.1) - 0.1) / 0.2)
    c3 = _rim((_voronoi_f1(wx * scales[1], wy * scales[1], 8.3) - 0.1) / 0.2)
    c4 = _rim((_voronoi_f1(wx * scales[2], wy * scales[2], 2.7) - 0.1) / 0.2)
    nz = (vnoise(qx * 5.0, qy * 5.0, 1.0, 6.6, 9, 0.551, spread=False) - 0.5) * 0.3 * 2.0
    h = c1 + nz + c2 * depths[0] + c3 * depths[1] + c4 * depths[2]
    return h, c1, np.clip(c2 + c3 * 0.6 + c4 * 0.3, 0.0, 2.0), nz


# ------------------------------------------------------------------------------------ the images
def _image(name, W, H, rgba, data=True):
    img = bpy.data.images.get(name)
    if img is not None and (tuple(img.size) != (W, H) or int(img.get('mx_bake', 0)) != BAKE_VERSION):
        bpy.data.images.remove(img)
        img = None
    if img is None:
        img = bpy.data.images.new(name, W, H, alpha=True, float_buffer=True)
        # (every setting before the pixels: changing the colour space of a made image throws its pixels away)
        img.file_format = 'OPEN_EXR'
        img.alpha_mode = 'CHANNEL_PACKED'              # (alpha is data here - depth, noise - never a cut-out)
        if data:
            try:
                img.colorspace_settings.name = 'Non-Color'
            except Exception:
                pass
        img.pixels.foreach_set(np.ascontiguousarray(rgba, dtype=np.float32).ravel())
        try:
            img.pack()
        except Exception as e:                       # (unpacked it still works in this session)
            print('Mixxer bake %s: %s' % (name, e))
        img['mx_bake'] = BAKE_VERSION
        img['mixxer'] = 1
        img.use_fake_user = False
    return img


def memory_images():
    """-> (the photo, the fields) as packed images, made on first use."""
    W, H = 1152, 486
    ph = bpy.data.images.get('MX Memory Photo')
    if ph is None or int(ph.get('mx_bake', 0)) != BAKE_VERSION:
        rgb, dep = garden(W, H)
        ph = _image('MX Memory Photo', W, H, np.concatenate([rgb, dep[..., None]], -1), data=False)
    fl = bpy.data.images.get('MX Memory Fields')
    if fl is None or int(fl.get('mx_bake', 0)) != BAKE_VERSION:
        jm, m, wn = memory_fields(W, H)
        fl = _image('MX Memory Fields', W, H, np.stack([jm, m, wn, np.ones_like(jm)], -1))
    return ph, fl


def moon_image():
    img = bpy.data.images.get('MX Moon Height')
    if img is None or int(img.get('mx_bake_moon', 0)) != MOON_VERSION:
        if img is not None:
            bpy.data.images.remove(img)          # (an older field: made again)
        h, c1, cs, nz = moon()
        img = _image('MX Moon Height', 1024, 1024, np.stack([h, c1, cs, nz], -1))
        img['mx_bake_moon'] = MOON_VERSION
    return img
