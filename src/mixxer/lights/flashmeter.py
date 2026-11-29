"""
flashmeter.py - a photosensitive-flash check for a clip, in the spirit of WCAG 2.3.1, ITU-R BT.1702 and the Harding
test (not a certified test). Pure numpy.

Input: relative luminance (0..1, display-referred: sRGB decoded to linear, Y = 0.2126 R + 0.7152 G + 0.0722 B) for every
frame, at low resolution (each pixel is a small patch of the picture).

A flash at a pixel is a pair of opposing changes of 0.1 or more (10 % of the maximum relative luminance) where the
darker state is under 0.8. Transitions are found with a 0.1 hysteresis, so a slow fade counts once, not per frame.
For every frame, the share of the picture that has made more than 6 transitions (more than 3 flashes) in the second
ending there is the area over the limit. Broadcast rules (Ofcom, BT.1702) fail a clip when that share is over 25 %
of the screen; WCAG's area is smaller (25 % of a 10-degree field), so anything over about 10 % is worth a look.
"""
import numpy as np

STEP = 0.1          # a change of 10 % of max relative luminance
DARK = 0.8          # the darker state of a flash is under this
LIMIT = 3           # flashes in any one second


def srgb_to_linear(c):
    c = np.asarray(c, dtype=np.float32)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def luminance(rgb_display):
    """rgb_display: (..., 3) sRGB-encoded 0..1 -> relative luminance 0..1."""
    lin = srgb_to_linear(np.clip(rgb_display, 0.0, 1.0))
    return lin[..., 0] * 0.2126 + lin[..., 1] * 0.7152 + lin[..., 2] * 0.0722


def transitions(Y):
    """Y: (frames, pixels). True where a pixel completes a change of STEP or more from its last turning point (a peak
    or a trough found with STEP hysteresis), the darker side under DARK."""
    T, P = Y.shape
    out = np.zeros((T, P), dtype=bool)
    lo = Y[0].copy()
    hi = Y[0].copy()
    d = np.zeros(P, dtype=np.int8)          # +1 rising, -1 falling, 0 not known yet
    for f in range(1, T):
        y = Y[f]
        hi = np.where(d >= 0, np.maximum(hi, y), hi)
        lo = np.where(d <= 0, np.minimum(lo, y), lo)
        down = (d >= 0) & (hi - y >= STEP) & (y < DARK)
        up = (d <= 0) & (y - lo >= STEP) & (lo < DARK) & ~down
        out[f] = up | down
        d = np.where(down, -1, np.where(up, 1, d)).astype(np.int8)
        lo = np.where(down, y, lo)
        hi = np.where(up, y, hi)
    return out


def meter(Y, fps=24.0):
    """Y: (frames, pixels) relative luminance. Returns a dict: per-frame share of the picture over the limit, its
    maximum, the most flashes a second at any pixel, and the verdicts."""
    T, P = Y.shape
    tr = transitions(Y).astype(np.int16)
    w = int(round(fps))
    c = np.cumsum(np.concatenate([np.zeros((1, P), dtype=np.int32), tr.astype(np.int32)]), axis=0)
    win = c[w:] - c[:-w] if T >= w else c[-1:] - c[:1]           # transitions in each 1 s window
    flashes = win // 2
    over = (flashes > LIMIT).mean(axis=1)                           # share of the picture over the limit
    area = float(over.max()) if len(over) else 0.0
    # how much of the picture flashes at all (any flash in a second)
    any_flash = (flashes >= 1).mean(axis=1)
    worst = int(flashes.max()) if flashes.size else 0
    big = (flashes >= 1).mean(axis=1)
    return dict(area_over=round(area, 4), worst_flashes_per_s=worst,
                flashing_area_max=round(float(any_flash.max()) if len(any_flash) else 0.0, 4),
                broadcast='pass' if area <= 0.25 else 'fail', wcag='pass' if area <= 0.10 else 'look',
                over_curve=[round(float(x), 4) for x in over], flashing_curve=[round(float(x), 4) for x in big])
