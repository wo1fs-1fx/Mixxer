"""
presets.py - named timing presets for Machine Shot Lab (round 3).

A preset turns a move v0 -> v1 between frames f0 and f1 into keys (shotlab.K) with exact handles.
Say a preset with a strength where it has one: "Landing 2", "Hard S 3", "Bounce 1". Strength 2 is the default.

  Linear        constant speed. Orbits and loops.
  Hard S 1-3    flat handles 0.7 / 0.85 / 0.9: long slow ends, fast middle (peak 3.3 / 6.7 / 10 x average). SX e = Hard S 2.
  Expo S        Interpolation Expo, Easing In and Out (peak 6.9 x). SX b.
  Inverse S 1-3 the opposite of an S: fast at both ends (2 / 2.6 / 4.4 x), slow through the middle (0.22 / 0.15 / 0.08 x). O2b = 3.
  Landing 1-3   fast start, long settle. Still moving at the end: 20 / 8 / 3 % of average speed.
  Glide 1-3     already moving on frame 1 (the move started before the cut), slows all the way: ends at 35 / 18 / 8 %.
  Launch 1-3    slow start, leaves at speed: ends at 1.4 / 1.8 / 2.4 x average. Exits, fly-outs.
  Overshoot 1-3 soft start, runs past the end value by 4 / 10 / 15 % of the move at 60 % of the shot, then eases back onto it.
  Bounce 1-3    spring settle: 1 / 2 / 3 rebounds after the overshoot, each about 40 % of the one before.
  Hitch         3 keys, Auto Clamped, smoothing None: two speed humps.
  Hold          3 keys, middle key flattened: stops on a beat, then carries on.
  Step          Constant interpolation: jumps at each key (cuts, not moves).
  Ratio         not a timing: wraps distance or focal length (shotlab.LOG) so size changes by the same ratio every frame.
  Shake 1-3     handheld noise on the camera rotation (shotlab.add_shake level 1 / 2 / 3.5 = HX a / b / c).

Usage
  ks, kw = spec('landing', 0.0, 1.0, 1, 90, strength=2)      # keys + extra anim() arguments
  SL.anim(obj, 'location', 0, ks, **kw)
  apply(obj, 'rotation_euler', 2, 'hard_s', -90, 90)           # same thing in one call
  p = progress('glide', 2)                                     # CTRL_Progress["p"] 0 -> 1 on a preset
"""
from . import shotlab as SL
from .shotlab import K

LANDING = {1: (0.15, 0.60, 0.20), 2: (0.15, 0.85, 0.08), 3: (0.15, 0.95, 0.03)}          # out, in, end slope (x average)
GLIDE = {1: (1.3, 0.30, 0.45, 0.35), 2: (1.6, 0.30, 0.55, 0.18), 3: (1.9, 0.30, 0.65, 0.08)}  # start slope, out, in, end slope
LAUNCH = {1: (0.50, 0.30, 1.4), 2: (0.65, 0.30, 1.8), 3: (0.75, 0.25, 2.4)}               # out, in, end slope
HARD_S = {1: 0.70, 2: 0.85, 3: 0.90}
INVERSE_S = {1: (2.0, 0.22, 0.22, 0.46), 2: (2.6, 0.15, 0.34, 0.34), 3: (4.4, 0.08, 0.19, 0.61)}     # end slope, middle slope (x average), end handle, middle handle
OVERSHOOT = {1: 0.04, 2: 0.10, 3: 0.15}                                                    # how far past the end value (fraction of move)
BOUNCE = {1: (0.11, [-0.045]), 2: (0.12, [-0.05, 0.021]), 3: (0.13, [-0.055, 0.023, -0.01])}  # overshoot, rebounds (fraction of move)
SHAKE = {1: 1.0, 2: 2.0, 3: 3.5}

INFO = [
    # key, name, strengths, what, use for
    ('linear', 'Linear', None, 'Constant speed from the first frame to the last.', 'Orbits, turntables, anything that loops or gets cut mid-move.'),
    ('hard_s', 'Hard S', {1: 'handles 0.7', 2: 'handles 0.85 (SX e)', 3: 'handles 0.9'},
     'Long slow ends and a fast middle. The stronger, the longer it lingers at each end.', 'Side-to-side orbits, crane moves, push-ins that should breathe at both ends.'),
    ('expo_s', 'Expo S', None, "Blender's Expo In-Out: an even longer hold at each end, then a whip.", 'The same jobs as Hard S when you want the ends almost still.'),
    ('inverse_s', 'Inverse S', {1: 'ends at 2x', 2: 'ends at 2.6x', 3: 'ends at 4.4x (O2b)'},
     'The opposite of an S: fast at both ends, slow through the middle, so the slowest moment sits on the hero angle.', 'Orbits that cut in and out at speed and linger on the best view (O2b).'),
    ('landing', 'Landing', {1: 'ends at 20 % speed', 2: 'ends at 8 % (your A3 pick)', 3: 'ends at 3 %'},
     'Gets going fast, then a long soft settle. Never quite stops.', 'Reveals, push-ins, pull-outs, tilts that land on the hero frame.'),
    ('glide', 'Glide', {1: 'ends at 35 %', 2: 'ends at 18 %', 3: 'ends at 8 %'},
     'Already moving on frame 1, slowing the whole way. No acceleration on screen.', 'Shots that cut in mid-move, cranes, anything that must not kick at the start.'),
    ('launch', 'Launch', {1: 'exits at 1.4x', 2: 'exits at 1.8x', 3: 'exits at 2.4x'},
     'Slow start that builds and leaves at speed.', 'Fly-outs, exits, moves that hand off to the next shot.'),
    ('overshoot', 'Overshoot', {1: '4 % past', 2: '10 % past', 3: '15 % past'},
     'Soft start, runs past the end value, then eases back onto it.', 'Punch-ins, snap moves, landing on a detail with weight.'),
    ('bounce', 'Bounce', {1: '1 rebound', 2: '2 rebounds', 3: '3 rebounds'},
     'Overshoots, then springs back and forth a little before it settles.', 'Punch-ins and snap zooms that should feel springy.'),
    ('hitch', 'Hitch', None, 'Three keys, Auto Clamped, smoothing None: the move eases a little at the middle key. Your A4 pick.', 'Two-part moves where each half should read.'),
    ('hold', 'Hold', None, 'The middle key is flat, so the camera stops on a beat, then carries on.', 'A deliberate pause on a hero angle.'),
    ('step', 'Step', None, 'Constant interpolation: the value jumps at each key.', 'Cut sequences from one camera (H2).'),
    ('ratio', 'Ratio', None, 'Not a timing. Distance or focal length runs as d0 x (d1 / d0)^p, so size changes by the same ratio every frame.', 'Every push, pull and zoom; pair it with any timing above.'),
    ('shake', 'Shake', {1: 'subtle (HX a)', 2: 'medium (HX b)', 3: 'strong (HX c)'},
     'Handheld noise on the camera rotation, on top of a clean move.', 'Handheld feel on any shot.'),
]
NAMES = {k: n for k, n, *_ in INFO}


def _two(f0, f1, v0, v1, out, inn, s0=0.0, s1=0.0, **kw):
    avg = (v1 - v0) / float(f1 - f0)
    return [K(f0, v0, vout=s0 * avg, out=out, **kw), K(f1, v1, vin=s1 * avg, inn=inn)]


def spec(name, v0, v1, f0=1, f1=90, strength=2):
    """Keys and extra anim() kwargs for preset `name` moving v0 -> v1 over f0..f1."""
    s = int(strength or 2)
    span, d = v1 - v0, float(f1 - f0)
    if name == 'linear':
        return [K(f0, v0, interp='LINEAR'), K(f1, v1)], {}
    if name == 'hard_s':
        a = HARD_S[s]
        return _two(f0, f1, v0, v1, a, a), {}
    if name == 'expo_s':
        return [K(f0, v0, interp='EXPO', easing='EASE_IN_OUT'), K(f1, v1)], {}
    if name == 'inverse_s':
        avg = span / d
        e, m, ho, hm = INVERSE_S[s]
        return [K(f0, v0, vout=e * avg, out=ho), K(f0 + d / 2, v0 + span / 2, vel=m * avg, inn=hm, out=hm),
                K(f1, v1, vin=e * avg, inn=ho)], {}
    if name == 'landing':
        o, i, e = LANDING[s]
        return _two(f0, f1, v0, v1, o, i, 0.0, e), {}
    if name == 'glide':
        g, o, i, e = GLIDE[s]
        return _two(f0, f1, v0, v1, o, i, g, e), {}
    if name == 'launch':
        o, i, e = LAUNCH[s]
        return _two(f0, f1, v0, v1, o, i, 0.0, e), {}
    if name == 'overshoot':
        a = OVERSHOOT[s]
        return [K(f0, v0, out=0.3), K(f0 + 0.6 * d, v1 + a * span, vel=0, inn=0.4, out=0.45), K(f1, v1, inn=0.6)], {}
    if name == 'bounce':
        a0, reb = BOUNCE[s]
        fp = f0 + 0.42 * d                       # first peak
        h = 0.115 * d                            # half-cycle
        ks = [K(f0, v0, out=0.3), K(fp, v1 + a0 * span, vel=0, inn=0.38, out=0.5)]
        f = fp
        for r in reb:
            f += h
            ks.append(K(f, v1 + r * span, vel=0, inn=0.5, out=0.5))
        ks.append(K(min(f + h, f1), v1, vel=0, inn=0.55))
        if ks[-1].f < f1:
            ks.append(K(f1, v1))
        return ks, {}
    if name == 'hitch':
        fm = (f0 + f1) / 2.0
        return [K(f0, v0, ht='AUTO_CLAMPED'), K(fm, (v0 + v1) / 2.0, ht='AUTO_CLAMPED'), K(f1, v1, ht='AUTO_CLAMPED')], {'smoothing': 'NONE'}
    if name == 'hold':
        fm = (f0 + f1) / 2.0
        return [K(f0, v0, out=0.5), K(fm, (v0 + v1) / 2.0, vel=0, inn=0.5, out=0.5), K(f1, v1, inn=0.5)], {}
    if name == 'step':
        n = 4
        return [K(f0 + d * k / (n - 1), v0 + span * k / (n - 1), interp='CONSTANT') for k in range(n)], {}
    raise KeyError(name)


def apply(obj, path, index, name, v0, v1, f0=1, f1=90, strength=2, deg=None):
    ks, kw = spec(name, v0, v1, f0, f1, strength)
    return SL.anim(obj, path, index, ks, deg=deg, **kw)


def progress(name, strength=2, f0=1, f1=90):
    """CTRL_Progress["p"] from 0 to 1 on a preset: drive every channel of a move from it (one curve, no drifting channels)."""
    ks, kw = spec(name, 0.0, 1.0, f0, f1, strength)
    return SL.progress(ks, **({'smoothing': kw['smoothing']} if 'smoothing' in kw else {}))


def label(name, strength=None):
    n = NAMES.get(name, name)
    has = next((st for k, _, st, *_ in INFO if k == name), None)
    return f'{n} {int(strength or 2)}' if has else n
