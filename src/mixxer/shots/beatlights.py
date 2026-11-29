"""Beat lights: the hidden lights of Machine Shot Lab's round 16, on the song's beat or on a stem's hits.

No floor lamps, no spot lights and no cones: every beat light is a soft area panel the camera never sees, high above
the subject and outside its footprint, aimed in at it, so the picture only shows the light landing on the subject and
the floor (the user's round-16 rule). Two hidden rigs:
  the ring    16 soft panels on an oval above and round the subject
  the tubes   long thin strips in four rows above and beside it, like a ceiling of fluorescent tubes

Patterns (several follow the camera: on each hit they pick the panels by where the camera is)
  Ring Flash         every panel flashes on each hit, the downbeats strongest
  Strobe             every panel at full for one frame on each hit, black in between
  Tubes Flicker      tubes flicker on like fluorescent tubes, about a third of them on each hit, all of them on the
                     downbeats (or the strongest hits)
  Halo               the panel behind the subject, opposite the camera, plus a little of its two neighbours
  Kick & Snare       the kick from the camera's side, the snare from the far side (the hats, if on, all panels low)
  Chase              one panel per hit stepping round the ring the other way from the camera
  Ping-Pong          screen left, then screen right, hit after hit
Triggers: the song's grid (every beat, half beat, bar, two bars) or a stem's hits (kick, snare, hats, toms, cymbals,
bass notes ...); a level channel (bass, vocals, drums, energy) makes the lights breathe with it.
Between hits a few panels stay on low so the subject still reads in the dark (flash 15 %, kick & snare 12 %, the
rest 5-8 %), carried by every 4th light; a light whose level falls below 3 % is switched right off (a light at
exactly zero costs no render time).

Pure numpy: levels are computed here and keyed per frame (Constant) by sectioncams.py.
"""
import math
import random

import numpy as np

WHITE = (1.0, 0.98, 0.95)
FLICK = [0.55, 0.05, 0.9, 0.12, 1.0]          # a fluorescent tube starting: on, off, on, off, on (a value a frame)
GAIN = dict(FLASH=1.0, STROBE=1.0, CHASE=2.2, HALO=3.2, DRUMS=1.5, SIDES=1.7, TUBES=1.0)
BASE = dict(FLASH=0.15, STROBE=0.0, CHASE=0.05, HALO=0.08, DRUMS=0.12, SIDES=0.08, TUBES=0.06)
CULL = 0.03
BASE_EVERY = 4

PATTERNS = [('OFF', 'Off', 'No beat lights in this section'),
            ('FLASH', 'Ring Flash', 'A ring of hidden panels above flashes on every hit, the downbeats strongest'),
            ('STROBE', 'Strobe', 'Every panel at full for one frame on every hit, black in between'),
            ('TUBES', 'Tubes Flicker', 'Hidden tubes above flicker on like fluorescent tubes, a third at a time, all '
                                       'of them on the downbeat'),
            ('HALO', 'Halo', 'The light behind the subject, opposite the camera, on every hit'),
            ('DRUMS', 'Kick & Snare', 'The kick lights it from the camera\'s side, the snare from the far side'),
            ('CHASE', 'Chase', 'One panel per hit, stepping round the ring the other way from the camera'),
            ('SIDES', 'Ping-Pong', 'Screen left, then screen right, hit after hit')]
RING_PATTERNS = ('FLASH', 'STROBE', 'HALO', 'DRUMS', 'CHASE', 'SIDES')

# (key, label, description, kind, channel): kind GRID (the song's beats), HITS (a channel's hit times), LEVEL (a
# channel's level, frame by frame)
TRIGGERS = [('BEAT', 'Every Beat', 'On every beat of the song, the downbeats strongest', 'GRID', ''),
            ('HALF', 'Every Half Beat', 'On every beat and every half beat (eighth notes)', 'GRID', ''),
            ('BAR', 'Every Bar', 'On every downbeat', 'GRID', ''),
            ('BAR2', 'Every 2 Bars', 'On every second downbeat', 'GRID', ''),
            ('KICK', 'Kick', 'On every kick', 'HITS', 'kick'),
            ('SNARE', 'Snare', 'On every snare', 'HITS', 'snare'),
            ('HATS', 'Hi-hats', 'On every hi-hat', 'HITS', 'hats'),
            ('TOMS', 'Toms', 'On every tom (Split Drums)', 'HITS', 'toms'),
            ('CYMBALS', 'Cymbals', 'On every cymbal (Split Drums)', 'HITS', 'cymbals'),
            ('BASS_HIT', 'Bass Notes', 'On every bass note', 'HITS', 'bass_hit'),
            ('VOCALS_HIT', 'Vocal Phrases', 'When the vocals come in', 'HITS', 'vocals_hit'),
            ('GUITAR_HIT', 'Guitar', 'On the guitar\'s hits', 'HITS', 'guitar_hit'),
            ('KEYS_HIT', 'Keys', 'On the keys\' hits', 'HITS', 'keys_hit'),
            ('OTHER_HIT', 'Other / Synth', 'On the other stem\'s hits', 'HITS', 'other_hit'),
            ('BASS', 'Bass Level', 'Breathes with the bass', 'LEVEL', 'bass'),
            ('VOCALS', 'Vocals Level', 'Breathes with the vocals', 'LEVEL', 'vocals'),
            ('DRUMS_LEVEL', 'Drums Level', 'Breathes with the drums', 'LEVEL', 'drums'),
            ('ENERGY', 'Energy', 'Follows the song\'s energy', 'LEVEL', 'energy'),
            # (new triggers go at the end: files keep their choice by its place in this list)
            ('SHOT', 'The Shot\'s Beats', 'On the beats a music shot was cut to, where they fall in the song at the '
                                        'laps the camera plays, its downbeats strongest (another shot: every beat)',
             'SHOT', '')]
TRIG = {t[0]: t for t in TRIGGERS}


# ====================================================================================== the rigs
def scale_of(size):
    """How big the subject is against the loader the round-16 rig was made for (its box diagonal)."""
    L, W, H = size
    return max(0.25, math.sqrt(L * L + W * W + H * H) / math.sqrt(2.756 ** 2 + 0.936 ** 2 + 1.42 ** 2))


def ring_layout(size, n=16):
    """The hidden ring round a box (length along its front, width, height; floor at z 0): panel positions, aim points,
    angles round the subject (deg, 0 = its front, +90 = its left), panel size and full energy (W)."""
    L, W, H = size
    k = scale_of(size)
    a, b, h = L / 2.0 + 1.1 * k, W / 2.0 + 1.5 * k, H + 2.2 * k
    pos, aim, ang = [], [], []
    for i in range(n):
        th = math.radians(-90.0 + 360.0 * i / n)
        p = (a * math.cos(th), b * math.sin(th), h)
        pos.append(p)
        aim.append((0.2 * p[0], 0.0, 0.4 * H))
        ang.append(math.degrees(math.atan2(p[1], p[0])))
    return dict(pos=pos, aim=aim, ang=ang, size=(0.85 * k, 0.42 * k), E=40.0 * k * k)


def tube_layout(size):
    """The hidden tubes: four rows (two over the subject, two outside it), angled in."""
    L, W, H = size
    k = scale_of(size)
    nx = max(3, min(6, int(round(L / (1.2 * k))) + 1))
    xs = [-0.65 * L + 1.3 * L * i / (nx - 1) for i in range(nx)]
    rows = (-(W / 2.0 + 1.1 * k), -0.16 * W, 0.16 * W, W / 2.0 + 1.1 * k)
    pos, aim, carriers = [], [], []
    h = H + 2.0 * k
    for r, y in enumerate(rows):
        outer = r in (0, 3)
        for j, x in enumerate(xs):
            pos.append((x, y, h))
            aim.append((0.9 * x, 0.0, 0.4 * H) if outer else (x, 0.5 * y, 0.0))
            if (r + j) % 4 == 0:
                carriers.append(len(pos) - 1)
    return dict(pos=pos, aim=aim, carriers=carriers, size=(min(1.3 * k, 1.3 * L / nx), 0.06 * k), E=50.0 * k * k)


# ====================================================================================== hits
def grid_events(beat_frames, bar_frames, kind):
    """(frame, weight) for a grid trigger. beat_frames: [(frame, is_downbeat)]."""
    out = []
    if kind == 'BEAT':
        out = [(f, 1.0 if d else 0.6) for f, d in beat_frames]
    elif kind == 'HALF':
        for i, (f, d) in enumerate(beat_frames):
            out.append((f, 1.0 if d else 0.6))
            if i + 1 < len(beat_frames):
                out.append((0.5 * (f + beat_frames[i + 1][0]), 0.35))
    elif kind == 'BAR':
        out = [(f, 1.0) for f in bar_frames]
    elif kind == 'BAR2':
        out = [(f, 1.0) for i, f in enumerate(bar_frames) if i % 2 == 0]
    return out


def flash_env(tau):
    return lambda i: np.where(i < 0, 0.0, np.exp(-np.maximum(i, 0.0) / max(tau, 1e-6)))


def flick_env(hold, fade):
    fl = np.asarray(FLICK)

    def e(i):
        i = np.rint(i).astype(np.int64)
        out = np.zeros(len(i))
        on = (i >= 0) & (i < len(fl))
        out[on] = fl[i[on]]
        t = i - len(fl) - hold
        tail = i >= len(fl)
        out[tail] = np.where(t[tail] < 0, 1.0, np.exp(-np.maximum(t[tail], 0) / max(fade, 1e-6)))
        return out
    return e


def strobe_env():
    return lambda i: np.where(np.abs(i) < 0.5, 1.0, 0.0)


def _angdist(a, b):
    return np.abs(((np.asarray(a) - b) + 180.0) % 360.0 - 180.0)


def _nearest(angs, a):
    return int(np.argmin(_angdist(angs, a)))


def _around(angs, a, half):
    out = [j for j in range(len(angs)) if _angdist(angs[j], a) <= half]
    return out or [_nearest(angs, a)]


# ====================================================================================== levels
def levels(pattern, frames, events, beat_len, ang=None, cam_az=None, n=None, carriers=None, seed=7, second=None,
           level=None, hats=None):
    """Levels 0..1 of each light on each frame (array lights x frames), before the pattern's gain.

    frames      the song frames (integers)
    events      [(frame, weight)] hits (rounded to the frame they land on); ignored when `level` is given
    beat_len    frames per beat (the flash and flicker lengths follow the tempo)
    ang         the ring's panel angles (deg) - ring patterns
    cam_az      the camera's angle round the subject on each frame (deg), for the patterns that follow it
    n           how many lights (tubes)
    second      a second hit list (Kick & Snare: the snares; without it every other hit is a snare)
    level       a level 0..1 per frame (the lights breathe with it; ring patterns still pick panels on each beat
                event, so `events` should then be the beats)
    hats        hits for the optional low all-panel tick of Kick & Snare"""
    frames = np.asarray(frames, dtype=np.float64)
    nf = len(frames)
    f0 = frames[0] if nf else 0.0
    bl = max(float(beat_len), 1.0)
    count = len(ang) if ang is not None else int(n or 16)
    lev = np.zeros((count, nf))
    if nf == 0 or pattern == 'OFF':
        return lev
    ev = [(int(round(f)), float(w)) for f, w in events]
    ev = [(f, w) for f, w in ev if frames[0] - 4 * bl <= f <= frames[-1]]

    def cam(f):
        if cam_az is None:
            return 0.0
        i = int(min(max(round(f + 0.25 * bl - f0), 0), nf - 1))
        return float(cam_az[i])

    def add(i, b, w, env):
        k0 = int(max(0, b - f0))
        if k0 >= nf:
            return
        seg = env(frames[k0:] - b) * w
        lev[i, k0:] = np.maximum(lev[i, k0:], seg)

    if pattern == 'FLASH':
        env = flash_env(0.33 * bl)
        for b, w in ev:
            for i in range(count):
                add(i, b, w, env)
    elif pattern == 'STROBE':
        env = strobe_env()
        for b, w in ev:
            for i in range(count):
                add(i, b, 1.0, env)
    elif pattern == 'TUBES':
        env = flick_env(0, 0.45 * bl)
        for k, (b, w) in enumerate(ev):
            for i in range(count):
                if w >= 0.99 or random.Random(131 * k + 17 * i + seed).random() < 0.34:
                    add(i, b, 1.0, env)
    elif pattern == 'CHASE':
        env = flick_env(max(0, int(round(0.3 * bl)) - 1), 0.75 * bl)
        i0 = _nearest(ang, cam(frames[0]))
        # against the camera: one place a hit the other way from the way the camera travels round
        travel = 1.0
        if cam_az is not None and nf > 2:
            d = ((np.diff(np.asarray(cam_az)) + 180.0) % 360.0) - 180.0
            travel = 1.0 if float(np.sum(d)) >= 0.0 else -1.0
        for k, (b, w) in enumerate(ev):
            add(int(i0 - travel * k) % count, b, max(w, 0.8), env)
    elif pattern == 'HALO':
        env = flash_env(0.4 * bl)
        for b, w in ev:
            i = _nearest(ang, cam(b) + 180.0)
            add(i, b, w, env)
            for j in (i - 1, i + 1):
                add(j % count, b, 0.35 * w, env)
    elif pattern == 'DRUMS':
        kick, snare = flash_env(0.4 * bl), flash_env(0.3 * bl)
        if second is not None:
            ks = [(int(round(f)), w, 0) for f, w in events] + [(int(round(f)), w, 1) for f, w in second]
        else:
            ks = [(b, w, k % 2) for k, (b, w) in enumerate(ev)]
        for b, w, which in ks:
            if not frames[0] - 4 * bl <= b <= frames[-1]:
                continue
            a = cam(b)
            if which == 0:
                for i in _around(ang, a, 62.0):
                    add(i, b, w, kick)
            else:
                for i in _around(ang, a + 180.0, 50.0):
                    add(i, b, 1.25 * w, snare)
        for b, w in (hats or []):
            b = int(round(b))
            if frames[0] - bl <= b <= frames[-1]:
                for i in range(count):
                    add(i, b, 0.25, flash_env(0.15 * bl))
    elif pattern == 'SIDES':
        env = flash_env(0.45 * bl)
        for k, (b, w) in enumerate(ev):
            side = -90.0 if k % 2 == 0 else 90.0         # the camera's right is at its angle - 90 deg
            for i in _around(ang, cam(b) + side, 46.0):
                add(i, b, w, env)
    if level is not None:
        lv = np.clip(np.asarray(level, dtype=np.float64), 0.0, 1.0)
        if pattern in ('FLASH', 'STROBE', 'TUBES'):
            lev = np.broadcast_to(lv, lev.shape).copy() if pattern != 'TUBES' else np.maximum(lev * lv, 0.0)
        else:
            lev = lev * lv
    return lev


def finish(lev, pattern, base=None, carriers=None):
    """The low light between hits on every BASE_EVERY-th light (or the given carriers), and the cull: a light below
    3 % is off (exactly 0)."""
    lev = np.array(lev, dtype=np.float64, copy=True)
    b = BASE.get(pattern, 0.0) if base is None else base
    lev[lev < CULL] = 0.0
    count = lev.shape[0]
    if b > 0 and count:
        car = list(carriers) if carriers else list(range(0, count, BASE_EVERY))
        b_on = b * count / max(1, len(car)) / GAIN.get(pattern, 1.0)
        for i in car:
            lev[i] = np.maximum(lev[i], b_on)
    return lev
