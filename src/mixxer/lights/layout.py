"""The Beat Lights rigs fitted round Mixxer's subject, and their power (pure: no Blender, so the plain tests check it).

The review rigs (BL.review_rigs) sit round the KX033-4's box, 4.416 x 1.674 x 2.82 m, in the subject's frame: x its
front, y its left, z up, the floor centre at 0. fit() moves a point onto another box: a point inside the review box
scales with the box, a point beyond it keeps its margin, scaled by the diagonals (exact on the review box itself).
Aims fit the same way; light sizes scale by the diagonals.

The rigs that turn with the camera (WASH, KEY, ROW, SIDES, STROBE, BLINDER, LIGHTNING, SPECIAL) are built from the
camera's direction with every aim on the subject's vertical axis, so they are taken at cam_az = 0 and one pivot turns
them; RING, TUBES, BULBS (and RING_HAZE, the ring lighting the fog) never depend on the camera; L21's BARS are placed
once per block behind the subject, from the camera.

Power: a light's full power = E x the rig's multiplier from review (review/calibration.json) x 40 / 225 x
scale_of(size) ** 2, so a RING panel has exactly the power of Mixxer's own ring panel (40 W x scale_of ** 2: Mixxer's
stage, fog and exposure are not the review's and its lights were tuned there) and every other rig keeps its review
ratio to the ring. Light Power is the knob after that.
"""
import math

import numpy as np

from ..shots.beatlights import scale_of
from . import beatlights as BL

BOX0 = (4.416, 1.674, 2.82)            # the KX033-4's box: the review rigs were placed round it
MULT = {'RING': 1.0, 'TUBES': 1.0, 'WASH': 1.2, 'KEY': 1.3, 'BULBS': 4.0, 'ROW': 8.0, 'SIDES': 3.0, 'STROBE': 1.0,
        'BLINDER': 1.0, 'LIGHTNING': 1.0, 'SPECIAL': 8.0, 'BARS': 1.0, 'RING_HAZE': 0.7}     # review/calibration.json
HOUSE_BASE = 0.06                      # the ring's carriers between hits while a block has no ring (6 % of the ring)
MIXXER_K = 40.0 / 225.0                # a review RING panel (225 W) -> Mixxer's ring panel (40 W x scale ** 2)
FIXED = ('RING', 'RING_HAZE', 'TUBES', 'BULBS')
TURNING = ('WASH', 'KEY', 'ROW', 'SIDES', 'STROBE', 'BLINDER', 'LIGHTNING', 'SPECIAL')
PLACED = ('BARS',)
NAMES = {'RING': 'Ring', 'RING_HAZE': 'RingHaze', 'TUBES': 'Tubes', 'BULBS': 'Bulbs', 'WASH': 'Wash', 'KEY': 'Key',
         'ROW': 'Row', 'SIDES': 'Sides', 'STROBE': 'Strobe', 'BLINDER': 'Blinder', 'LIGHTNING': 'Lightning',
         'SPECIAL': 'Special', 'BARS': 'Bars'}


def diag(size):
    return math.sqrt(sum(float(v) * float(v) for v in size))


def k_of(size):
    """The subject's box against the review box, by their diagonals."""
    return diag(size) / diag(BOX0)


def fit(p, size):
    """A review-rig point (subject frame, floor centre at 0) on a subject box `size` (length, width, height)."""
    k = k_of(size)
    return tuple(math.copysign(h + (abs(v) - h0) * k, v) if abs(v) > h0 else v * h / h0
                 for v, h0, h in zip(p, (BOX0[0] / 2, BOX0[1] / 2, BOX0[2]),
                                     (size[0] / 2, size[1] / 2, size[2])))


def power(rig, E, size):
    """A light's full power (W) in Mixxer."""
    return float(E) * MULT.get(rig, 1.0) * MIXXER_K * scale_of(size) ** 2


def bar_emission(size):
    """L21's bars: their glow at full (review: emission 25 at the ring's ratio)."""
    return 25.0 * MULT['BARS'] * MIXXER_K


def cutoff(size):
    """Every light's reach while it's on (custom distance; 0 while it's off, reach_keys): fixed, so a dim level never
    shrinks it (60 m in review; at least 4 x the subject's diagonal)."""
    return max(60.0, 4.0 * diag(size))


def shadow_limit(size):
    """Every light's smallest shadow pixel (EEVEE's Resolution Limit): 10 cm round the KX033-4's box or bigger, finer
    round a smaller subject (never under 1 cm). At Blender's 1 mm, 20-odd lit lights need about three times EEVEE's
    shadow pool (512 MB) at 1920 x 1080 and the render comes out wrong (shadows and light missing); at 10 cm the pool
    holds the busiest kit (Full Band, 40 lights lit), renders look the same as at 1 mm with a pool big enough (wide,
    close up, the side bulbs' hard shadow on its own: 5, 10 and 20 cm all alike), and playback is much quicker."""
    return min(0.1, max(0.01, 0.1 * k_of(size)))


def reach_keys(v, reach):
    """A light's reach per its levels v (one a frame): `reach` while it's on, 0 while it's off, so EEVEE skips a light
    that's off (no shading, no shadow: nothing to draw while playing) and a lit one keeps its whole reach.
    -> (frame indices, values) where it changes, the first frame too."""
    on = (np.asarray(v, dtype=np.float64) > 0.0).astype(np.float64)
    ch = np.ones(len(on), dtype=bool)
    ch[1:] = on[1:] != on[:-1]
    idx = np.nonzero(ch)[0]
    return idx, on[idx] * float(reach)


def rigs(size):
    """{rig: [light dict]} for a subject box: the review lights fitted round it (the turning rigs and the bars at
    cam_az = 0, in the subject's frame), each with pos, aim, its sizes scaled, E (Mixxer's full power) and its name
    (L_Lights_<Rig>_<nn>)."""
    rv = BL.review_rigs(cam_az=0.0)
    rv['RING_HAZE'] = [dict(d) for d in rv['RING']]
    k = k_of(size)
    out = {}
    for rig, lights in rv.items():
        made = []
        for i, d in enumerate(lights):
            e = dict(d)
            e['rig'], e['i'] = rig, i
            e['name'] = 'L_Lights_%s_%02d' % (NAMES[rig], i)
            e['pos'] = fit(d['pos'], size)
            if 'aim' in d:
                e['aim'] = fit(d['aim'], size)
            if 'size' in d:
                e['size'] = tuple(float(v) * k for v in d['size'])
            for key in ('radius', 'height', 'thick'):
                if key in d:
                    e[key] = float(d[key]) * k
            e['E'] = power(rig, d['E'], size)
            made.append(e)
        out[rig] = made
    return out


def carriers(rig_lights):
    """The lights that carry a rig's low light between hits (every 4th: BL.carriers)."""
    return BL.carriers(rig_lights)
