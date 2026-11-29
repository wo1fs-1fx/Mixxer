"""
beatlights.py - beat lights built from a song's beats (the light catalogue). Pure Python + numpy, no Blender: the same
code runs in Blender, in Mixxer and in plain checks. Round 1 of the separate beat-lights tool (beatloop.py's cameras
leave lights to it).

A template stores a pace and a pattern, never frames. The song's beats place every hit, so tempo maps and feel need
no retiming:

  pace    60 (calm), 120 (medium) or 240 (fast): how busy the light is. Big hits aim for about 1 s, 0.5 s and 0.375 s
          apart; small layers for 0.5, 0.25 and 0.125 s. Each bar takes the step (a half, 1, 2 or 4 beats; small layers
          also a quarter) nearest its aim by ratio, keeping the last bar's step unless another is clearly nearer.
  cap     big hits never closer than 9 frames at 24 fps (0.375 s), counted over every layer together (hits on the same
          frame are one flash): at most 3 a second, which clears WCAG 2.3.1 and ITU-R BT.1702's 334/360 ms spacing.
          Multi-pulse hits (a fluorescent start, lightning) are isolated. L5 at 240 is the one exception, left to the
          flash meter (each side may be under a quarter of the picture).
  frames  every hit lands on the frame at or before its time (0-42 ms early at 24 fps, never late).
  attack  every hit is at its brightest on its own frame: no rise, crossfade or smoothing in front of a hit, and any
          flutter or second strike comes within two frames (round 2, the sync pass; round 1's fluorescent starts,
          crossfades and level followers peaked 2-5 frames after the beat and read as late).
  moves   every template answers the music at least once a beat (big lights every second beat at 240, the cap); a
          stem template keeps a quieter beat under it while its stem plays, so no clip sits still.
  levels  0..1 of each light's full power on every frame; the low light between hits rides on every 4th light.

    import beatlights as BL
    grid = BL.Grid.steady(120, bars=4)                       # or beatloop.Grid / BL.Grid.from_beats(times, downbeats)
    plan = BL.build('L1', grid, pace=120, n=192, stems=stems) # stems: hit lists and level curves (see build)
    plan.levels['RING']                                       # array (16 lights, 192 frames)

v0.3 (for Mixxer's Lights track; with their defaults every approved plan is unchanged, all 78):
  energy  0..1.5 (default 1): how busy, not how bright. Every aim a template steps by (the pace's big and small aims,
          and the fixed aims in L4, L5, L7 and L21) times 4 ** (1 - energy): 0.5 half as busy, 1.5 busier. The
          envelopes stay on the pace's own beat and the cap still holds.
  events  [(t, strength)] (default None): hits that replace the grid's steps in L1, L3, L4, L5, L6, L7, L15, L21 and
          L23 (a stem's hits, or a camera's cuts and beats). Big hits still go through the cap; small layers are
          thinned to 0.125 s. Ctx.steps is the one place the grid's steps or the events come from.
  cam_az  a number or an array with a value per frame: Ctx.az(t) is the camera's angle on the hit's frame, so L2
          (front and back halves), L3 (the panel behind), L4 (the chase, counted from the panel nearest the camera)
          and L5 (left and right) pick their panels per hit when the camera moves.
  taken   kits pass the shared set to their parts (a kit starts a fresh one only when none is given), so a kit
          shares the cap with whatever else is lit at the same time.
  merge   merge(parts): a kit's merge as a function of its own (accents duck the rest, a shared rig keeps the
          brighter light, PART_GAIN), for plans that play at the same time.
"""
import bisect
import math
import random

import numpy as np

VERSION = '0.3'
FPS = 24.0
WHITE = (1.0, 0.98, 0.95)              # the machine shots' white
BIG_GAP = 0.375                         # s: 9 frames at 24 fps
SMALL_GAP = 0.125                       # s: 3 frames at 24 fps
PACES = {60: dict(big=1.0, small=0.5), 120: dict(big=0.5, small=0.25), 240: dict(big=0.375, small=0.125)}
BIG_STEPS = (0.5, 1, 2, 4)
SMALL_STEPS = (0.25, 0.5, 1, 2, 4)
MARGIN = 0.1                            # octaves: keep the last bar's step unless another is this much nearer
FLICK = (1.0, 0.3, 0.92)                # a fluorescent strike, a value a frame: full on the hit, one flutter, settled
CULL = 0.03                             # a light under 3 % is off (exactly 0: costs no render time in EEVEE)
BASE_EVERY = 4
EVENTS_OK = ('L1', 'L3', 'L4', 'L5', 'L6', 'L7', 'L15', 'L21', 'L23')    # the templates events can drive


# ============================================================================================ the beat grid
class Grid:
    """Beat times in seconds (t[0] is a downbeat; t[-1] closes the last beat), bars as (first beat, beats).
    The same reading interface as beatloop.Grid, so either can be passed to build()."""

    def __init__(self, times, bar_starts=None, beats_per_bar=4, label=''):
        t = [float(x) for x in times]
        if len(t) < 2 or any(b <= a for a, b in zip(t, t[1:])):
            raise ValueError('a grid needs two or more rising beat times')
        self.t = t
        n = len(t) - 1
        if bar_starts is None:
            bar_starts = range(0, n, beats_per_bar)
        bs = sorted({int(b) for b in bar_starts if 0 <= int(b) < n} | {0})
        self.bar_list = [(b0, (bs[i + 1] if i + 1 < len(bs) else n) - b0) for i, b0 in enumerate(bs)]
        self.label = label

    @classmethod
    def steady(cls, bpm, bars=4, beats_per_bar=4):
        spb = 60.0 / float(bpm)
        nb = int(bars * beats_per_bar)
        return cls([k * spb for k in range(nb + 1)], beats_per_bar=beats_per_bar, label=f'{bpm:g} bpm')

    @classmethod
    def from_beats(cls, times, downbeats=None, beats_per_bar=4):
        times = [float(x) for x in times]
        bars = None
        if downbeats is not None:
            bars = [d if isinstance(d, int) else min(range(len(times)), key=lambda i: abs(times[i] - float(d)))
                    for d in downbeats]
        return cls(times, bar_starts=bars, beats_per_bar=beats_per_bar)

    def bars(self):
        return list(self.bar_list)

    def bar_beat(self, i):
        b0, nb = self.bar_list[i]
        return (self.t[b0 + nb] - self.t[b0]) / nb

    def time(self, b):
        t, n = self.t, len(self.t) - 1
        if b <= 0:
            return t[0] + b * (t[1] - t[0])
        if b >= n:
            return t[n] + (b - n) * (t[n] - t[n - 1])
        i = int(b)
        return t[i] + (b - i) * (t[i + 1] - t[i])

    def beat(self, x):
        t, n = self.t, len(self.t) - 1
        if x <= t[0]:
            return (x - t[0]) / (t[1] - t[0])
        if x >= t[n]:
            return n + (x - t[n]) / (t[n] - t[n - 1])
        i = bisect.bisect_right(t, x) - 1
        return i + (x - t[i]) / (t[i + 1] - t[i])


def _bars(grid):
    return grid.bars() if hasattr(grid, 'bars') else list(grid.bar_list)


def _bar_beat(grid, i):
    if hasattr(grid, 'bar_beat'):
        return grid.bar_beat(i)
    b0, nb = grid.bar_list[i]
    return (grid.t[b0 + nb] - grid.t[b0]) / nb


# ============================================================================================ steps on the beat
def pick_steps(grid, aim, gap, options):
    """Beats between hits for each bar: the option nearest `aim` seconds by ratio, never closer than `gap` seconds,
    keeping the last bar's choice unless another is MARGIN octaves nearer (so a drifting tempo never flickers)."""
    out, cur = [], None
    for i, _ in enumerate(_bars(grid)):
        B = _bar_beat(grid, i)
        ok = [s for s in options if s * B >= gap - 1e-9] or [max(options)]
        cost = lambda s: abs(math.log2(s * B / aim))
        best = min(ok, key=lambda s: (cost(s), -s))
        pick = cur if (cur in ok and cost(cur) <= cost(best) + MARGIN) else best
        out.append(pick)
        cur = pick
    return out


def weight_of(pos):
    """Hit strength by where it falls in the bar: downbeat 1, other beats 0.6, 8ths 0.35, 16ths 0.25."""
    if abs(pos) < 1e-9:
        return 1.0
    if abs(pos - round(pos)) < 1e-9:
        return 0.6
    if abs(pos * 2 - round(pos * 2)) < 1e-9:
        return 0.35
    return 0.25


def grid_events(grid, aim, gap, options=BIG_STEPS, every=None):
    """[(time s, weight, bar, position in beats)] for the steps across the grid, and the step of each bar.
    every: a fixed step in beats instead of picking one."""
    bars = _bars(grid)
    steps = pick_steps(grid, aim, gap, options) if every is None else [every] * len(bars)
    out = []
    for i, (b0, nb) in enumerate(bars):
        s = steps[i]
        if s >= nb:                             # a step a bar or longer: the downbeats it lands on
            if i % max(1, int(round(s / nb))) == 0:
                out.append((grid.time(b0), 1.0, i, 0.0))
            continue
        k = 0
        while k * s < nb - 1e-9:
            p = k * s
            if k == 0 or s < 1 or p <= nb - s + 1e-9:   # odd bars group as 2 + 3, 2 + 2 + 3 ... (beatloop)
                out.append((grid.time(b0 + p), weight_of(p), i, p))
            k += 1
    return out, steps


def thin(events, gap):
    """Keep hits at least `gap` s apart; a much stronger hit inside the gap replaces the one kept before it."""
    out = []
    for e in sorted(events, key=lambda e: e[0]):
        if not out or e[0] - out[-1][0] >= gap - 1e-9:
            out.append(e)
        elif e[1] > 1.25 * out[-1][1] and (len(out) < 2 or e[0] - out[-2][0] >= gap - 1e-9):
            out[-1] = e
    return out


def gap_after(ev, k, fallback):
    return (ev[k + 1][0] - ev[k][0]) if k + 1 < len(ev) else fallback


# ============================================================================================ envelopes (frames)
def env_flash(tau, length=None):
    tau = max(float(tau), 0.6)
    n = int(length or math.ceil(5.0 * tau)) + 1
    return np.exp(-np.arange(n) / tau)


def env_strobe():
    return np.array([1.0])


def env_flick(depth=1.0, hold=0.0, fade=4.0):
    """A fluorescent strike: full on the hit's own frame, one flutter (FLICK's dip scaled by depth: 1 = a hard
    flutter, 0 = a clean strike), settled by the second frame, then a hold and a fade."""
    f = FLICK
    seq = [f[0], f[0] - depth * (f[0] - f[1]), f[2]]
    tail = np.concatenate([np.full(int(round(hold)), f[2]), f[2] * env_flash(fade)[1:]])
    return np.concatenate([np.array(seq), tail])


def env_halogen(tau):
    """A blinder: full on the hit's own frame, a frame's glow, then a slow fade (the filament cooling)."""
    return np.concatenate([[1.0], 0.9 * env_flash(tau)])


def env_lightning(seed=0):
    """A double strike inside two frames, so the eye takes both as one hit on the beat, then a short tail."""
    r = random.Random(seed)
    seq = [1.0, 0.12, 0.85] if r.random() < 0.5 else [0.9, 0.1, 1.0]
    return np.concatenate([np.array(seq), seq[-1] * env_flash(2.5)[1:]])


def _env_add(v, f0, env, f_end=None):
    """v = max(v, env from frame f0), stopping at f_end."""
    n = len(v) if f_end is None else min(len(v), f_end)
    if f0 >= n or f0 + len(env) <= 0:
        return
    a, b = max(0, f0), min(n, f0 + len(env))
    v[a:b] = np.maximum(v[a:b], env[a - f0:b - f0])


def env_cross(step):
    """Up over one step, down over the next: a chase that rolls round instead of flashing."""
    step = max(float(step), 1.0)
    n = int(math.ceil(2 * step)) + 1
    x = np.arange(n) / step
    return np.where(x <= 1.0, 0.5 - 0.5 * np.cos(np.pi * x), 0.5 + 0.5 * np.cos(np.pi * (x - 1.0)))


def smooth(level, attack, release):
    """One-pole follower in frames: up in `attack`, down in `release`."""
    a = 1.0 - math.exp(-1.0 / max(attack, 0.25))
    r = 1.0 - math.exp(-1.0 / max(release, 0.25))
    out = np.zeros(len(level))
    v = 0.0
    for i, x in enumerate(level):
        v += (a if x > v else r) * (x - v)
        out[i] = v
    return out


# ============================================================================================ the rigs
def ring_angles(n=16):
    return [-90.0 + 360.0 * i / n for i in range(n)]


def angdist(a, b):
    return abs(((a - b) + 180.0) % 360.0 - 180.0)


def review_rigs(cam_az=35.0):
    """Light layouts for the review scene round the KX033-4, in the machine's frame (x forward, y left, z up, floor
    centre at the origin): {rig: [light dict]}. RING and TUBES are round 16's hidden rigs for the excavator
    (shots_r16c.HALO / TUBES 'K'); the rest are new. cam_az: the locked-off camera's angle round the machine (deg,
    0 = its front, +90 = its left). E is each light's full power (W) for the review stills."""
    a = math.radians(cam_az)
    cdir = (math.cos(a), math.sin(a))                     # towards the camera
    right = (-math.sin(a), math.cos(a))                   # screen right
    W = 1.674
    rigs = {}
    out = []
    for i, th in enumerate(ring_angles(16)):              # 16 soft panels on an oval 5.2 m up, aimed in
        t = math.radians(th)
        p = (3.4 * math.cos(t), 2.5 * math.sin(t), 5.2)
        out.append(dict(name=f'BL_RING_{i:02d}', type='AREA', shape='RECTANGLE', size=(1.0, 0.5), pos=p,
                        aim=(0.3 * p[0], 0.0, 1.2), E=225.0, ang=math.degrees(math.atan2(p[1], p[0]))))
    rigs['RING'] = out
    out = []
    xs = [-2.7 + 5.4 * j / 3 for j in range(4)]           # four rows of four thin strips 5 m up
    for r, y in enumerate((-2.4, -0.42, 0.42, 2.4)):
        outer = abs(y) > W / 2.0
        for j, x in enumerate(xs):
            q = (0.9 * x, 0.0, 1.2) if outer else (x, 0.5 * y, 0.0)
            out.append(dict(name=f'BL_TUBE_{r}{j}', type='AREA', shape='RECTANGLE', size=(1.2, 0.06), pos=(x, y, 5.0),
                            aim=q, E=250.0, along=True, row=r, col=j, carrier=(r + j) % 4 == 0))
    rigs['TUBES'] = out
    rigs['WASH'] = [dict(name='BL_WASH', type='AREA', shape='DISK', size=(2.6, 2.6),
                         pos=(1.1 * cdir[0], 1.1 * cdir[1], 5.8), aim=(0.0, 0.0, 1.0), E=1600.0)]
    ka, ke, kd = a + math.radians(20.0), math.radians(32.0), 5.5
    tgt = (0.0, 0.0, 1.4)
    rigs['KEY'] = [dict(name='BL_KEY', type='AREA', shape='ELLIPSE', size=(1.8, 1.0),
                        pos=(tgt[0] + kd * math.cos(ke) * math.cos(ka), tgt[1] + kd * math.cos(ke) * math.sin(ka),
                             tgt[2] + kd * math.sin(ke)), aim=tgt, E=600.0)]
    out = []
    for r, y in enumerate([-1.9 + 3.8 * k / 3 for k in range(4)]):     # 20 bare bulbs overhead
        for j, x in enumerate([-2.6 + 5.2 * k / 4 for k in range(5)]):
            out.append(dict(name=f'BL_BULB_{r}{j}', type='POINT', radius=0.04, pos=(x, y, 4.8), E=220.0, row=r, col=j))
    rigs['BULBS'] = out
    c = (-0.8 * cdir[0], -0.8 * cdir[1])                  # 8 bulbs from screen left (0) to screen right (7)
    rigs['ROW'] = [dict(name=f'BL_ROW_{k}', type='POINT', radius=0.04, E=350.0,
                        pos=(c[0] + right[0] * 0.85 * (k - 3.5), c[1] + right[1] * 0.85 * (k - 3.5), 4.4))
                   for k in range(8)]
    c = (0.3 * cdir[0], 0.3 * cdir[1])                    # screen left (0) and right (1): hard shadows
    rigs['SIDES'] = [dict(name=f'BL_SIDE_{k}', type='POINT', radius=0.03, E=1200.0,
                          pos=(c[0] + right[0] * s * 3.4, c[1] + right[1] * s * 3.4, 3.6))
                     for k, s in enumerate((-1.0, 1.0))]

    def polar(az, el, d, t=(0.0, 0.0, 1.2)):
        return (t[0] + d * math.cos(el) * math.cos(az), t[1] + d * math.cos(el) * math.sin(az), t[2] + d * math.sin(el))
    rigs['STROBE'] = [dict(name='BL_STROBE_0', type='AREA', shape='RECTANGLE', size=(1.6, 0.22),
                           pos=polar(a, math.radians(50.0), 5.8), aim=(0.0, 0.0, 1.2), E=3000.0),
                      dict(name='BL_STROBE_1', type='AREA', shape='RECTANGLE', size=(1.6, 0.22),
                           pos=polar(a + math.pi, math.radians(48.0), 5.4), aim=(0.0, 0.0, 1.2), E=3000.0)]
    rigs['BLINDER'] = [dict(name=f'BL_BLINDER_{k}', type='AREA', shape='SQUARE', size=(0.6, 0.6),
                            pos=polar(a + math.radians(s * 22.0), math.radians(18.0), 6.5), aim=(0.0, 0.0, 1.2),
                            E=1800.0) for k, s in enumerate((-1.0, 1.0))]
    rigs['LIGHTNING'] = [dict(name='BL_LIGHTNING', type='AREA', shape='RECTANGLE', size=(4.5, 2.2),
                              pos=(-0.6 * cdir[0], -0.6 * cdir[1], 7.5), aim=(0.0, 0.0, 0.0), E=9000.0)]
    c = (-4.2 * cdir[0], -4.2 * cdir[1])                  # option L21: visible bars behind the machine
    rigs['BARS'] = [dict(name=f'BL_BAR_{k}', type='BAR', pos=(c[0] + right[0] * 1.15 * (k - 3.5),
                                                             c[1] + right[1] * 1.15 * (k - 3.5), 1.55),
                         height=2.6, thick=0.07, emit=25.0, E=250.0, aim=(0.0, 0.0, 1.3)) for k in range(8)]
    rigs['SPECIAL'] = [dict(name='BL_SPECIAL', type='SPOT', spot=35.0, blend=1.0, radius=0.15,
                            pos=polar(a - math.radians(15.0), math.radians(55.0), 6.5, (0.0, 0.0, 1.6)),
                            aim=(0.0, 0.0, 1.6), E=2500.0, linked=True)]
    return rigs


def carriers(rig_lights, every=BASE_EVERY):
    c = [i for i, d in enumerate(rig_lights) if d.get('carrier')]
    return c or list(range(0, len(rig_lights), every))


# ============================================================================================ building a plan
def _az0(cam_az):
    """The camera's angle as one number (an array's first value)."""
    if np.ndim(cam_az) == 0:
        return float(cam_az)
    a = np.asarray(cam_az, dtype=float).ravel()
    return float(a[0]) if len(a) else 35.0


class Ctx:
    """What a template sees: the grid, the pace, frames, the rigs, the stems and helpers to place hits."""

    def __init__(self, grid, pace, n, fps, stems, rigs, cam_az, seed, taken=None, energy=1.0, events=None, code=''):
        self.grid, self.pace, self.n, self.fps = grid, int(pace), int(n), float(fps)
        self.stems = stems or {}
        self.rigs = rigs
        self.cam_az = _az0(cam_az)
        self.cam_az_arr = None if np.ndim(cam_az) == 0 else np.asarray(cam_az, dtype=float).ravel()
        self.seed = seed
        self.code = code
        self.energy = float(energy)
        self.aim_k = 4.0 ** (1.0 - self.energy)      # beatloop's feel rule: 0.5 doubles every aim, 1.5 halves it
        self.events = None if events is None else sorted((float(e[0]), float(e[1])) for e in events)
        self.P = PACES[self.pace]
        self.own_beat = 60.0 / self.pace          # the pace's own beat (s): envelopes are measured against it
        self.taken = taken if taken is not None else set()
        self.gapf = int(round(BIG_GAP * self.fps))
        self.levels, self.hits, self.notes = {}, [], []

    def frame(self, t):
        """Index of the frame at or before time t (index 0 = scene frame 1 = time 0)."""
        return int(math.floor(t * self.fps + 1e-6))

    def az(self, t):
        """The camera's angle round the subject on the frame of time t (deg, 0 = its front, +90 = its left)."""
        if self.cam_az_arr is None or not len(self.cam_az_arr):
            return self.cam_az
        return float(self.cam_az_arr[min(max(self.frame(t), 0), len(self.cam_az_arr) - 1)])

    def steps(self, aim, gap, options=BIG_STEPS, every=None, small=False):
        """The steps a template hits on: the grid's (grid_events, aim x the energy's factor), or, for the templates
        events can drive (EVENTS_OK), the events [(t, strength, None, None)] (a small layer's thinned to SMALL_GAP;
        big hits still go through big(), the cap). -> (events, the step of each bar or None)."""
        if self.events is not None and self.code in EVENTS_OK:
            ev = [(t, w, None, None) for t, w in self.events]
            return (thin(ev, SMALL_GAP) if small else ev), None
        return grid_events(self.grid, aim * self.aim_k, gap, options, every)

    def frames(self, s):
        return s * self.fps

    def rig(self, name):
        if name not in self.levels:
            self.levels[name] = np.zeros((len(self.rigs[name]), self.n))
        return self.levels[name]

    def hit(self, rig, i, t, env, w=1.0):
        lev = self.rig(rig)
        f0 = self.frame(t)
        if f0 >= self.n or f0 + len(env) <= 0:
            return
        a, b = max(0, f0), min(self.n, f0 + len(env))
        lev[i, a:b] = np.maximum(lev[i, a:b], w * env[a - f0:b - f0])

    def base(self, rig, level, gain=1.0):
        """The low light between hits, carried by every 4th light so most lights can be exactly 0."""
        lights = self.rigs[rig]
        car = carriers(lights)
        b_on = level * len(lights) / max(1, len(car)) / max(gain, 1e-6)
        lev = self.rig(rig)
        for i in car:
            lev[i] = np.maximum(lev[i], b_on)

    def big(self, t, kind='big'):
        """Book a big hit at time t. Refused when another big hit (this template's or an earlier kit part's) lands 1-8
        frames away; hits on the same frame are one flash."""
        f = self.frame(t)
        if any(0 < abs(f - g) < self.gapf for g in self.taken):
            return False
        self.taken.add(f)
        self.hits.append((f, kind))
        return True

    def small(self, t, kind):
        self.hits.append((self.frame(t), 'small ' + kind))

    def grid_big(self, aim=None):
        return self.steps(aim or self.P['big'], BIG_GAP, BIG_STEPS)

    def grid_small(self, aim=None):
        return self.steps(aim or self.P['small'], SMALL_GAP, SMALL_STEPS, small=True)

    def stem(self, name):
        return list(self.stems.get(name) or [])

    def level(self, name):
        v = (self.stems.get('levels') or {}).get(name)
        if v is None:
            return np.zeros(self.n)
        v = np.asarray(v, dtype=float)
        if len(v) < self.n:
            v = np.concatenate([v, np.zeros(self.n - len(v))])
        return v[:self.n]

    def near(self, rig, az, half):
        angs = [d['ang'] for d in self.rigs[rig]]
        out = [j for j in range(len(angs)) if angdist(angs[j], az) <= half]
        return out or [min(range(len(angs)), key=lambda j: angdist(angs[j], az))]


def finish(levels):
    """The cull: a light under 3 % of its full power is exactly 0."""
    for v in levels.values():
        np.clip(v, 0.0, None, out=v)
        v[v < CULL] = 0.0
    return levels


class Plan:
    def __init__(self, code, pace, n, fps, levels, gains, hits, notes, steps=None):
        self.code, self.pace, self.n, self.fps = code, pace, n, fps
        self.levels = levels                    # {rig: array (lights, n)} 0..1 of each light's full power
        self.gains = gains                      # {rig: x} the pattern's gain (fewer lights burn brighter)
        self.hits = sorted(hits)                # [(frame index, kind)]
        self.notes = notes
        self.steps = steps or []

    def report(self):
        """The cap's own count over the big hits: the most in any 24-frame window and the smallest gap."""
        big = sorted({f for f, k in self.hits if not k.startswith('small')})
        worst = max([sum(1 for g in big[i:] if g - f < self.fps) for i, f in enumerate(big)] or [0])
        gaps = [b - a for a, b in zip(big, big[1:])]
        return dict(big_hits=len(big), worst_per_second=worst, min_gap_frames=min(gaps) if gaps else None)


# ============================================================================================ the templates
CATALOG = {}


def template(code, name, group, trigger, rigs, what):
    def deco(fn):
        CATALOG[code] = dict(code=code, name=name, group=group, trigger=trigger, rigs=rigs, what=what, fn=fn)
        return fn
    return deco


def _flash_all(c, rig, t, env, w, count=16):
    for i in range(count):
        c.hit(rig, i, t, env, w)


# ---------------------------------------------------------------------------------------- A. hidden panels
@template('L1', 'Ring Flash', 'A', 'Grid', ['RING'],
          'Every panel flashes, the downbeat at 100 % and other hits at 60 %, fading over a third of the gap; '
          '15 % between hits.')
def _l1(c, rig='RING'):
    ev, steps = c.grid_big()
    k_tau = 0.22 if c.pace == 240 else 0.33
    for k, (t, w, *_) in enumerate(ev):
        if c.big(t):
            _flash_all(c, rig, t, env_flash(c.frames(k_tau * gap_after(ev, k, c.P['big']))), w)
    c.base(rig, 0.15)
    return {rig: 1.0}, steps


@template('L2', 'Kick & Snare Split', 'A', 'Kick + snare', ['RING'],
          'The kick lights the camera-side half of the ring, the snare the back half (rim and silhouette).')
def _l2(c):
    kick = [(t, w, 'kick') for t, w, *_ in c.stem('kick')]
    snare = [(t, w, 'snare') for t, w, *_ in c.stem('snare')]
    if c.pace == 240:                         # the accents only
        kick = [e for e in kick if e[1] >= 0.8]
        snare = [e for e in snare if e[1] >= 0.8]
    bl = c.own_beat
    for t, w, kind in sorted(kick + snare, key=lambda e: (e[0], -e[1])):
        if not c.big(t, 'big ' + kind):
            continue
        if kind == 'kick':
            for i in c.near('RING', c.az(t), 62.0):            # the camera's half, where the camera is on this hit
                c.hit('RING', i, t, env_flash(c.frames(0.4 * bl)), w)
        else:
            for i in c.near('RING', c.az(t) + 180.0, 50.0):
                c.hit('RING', i, t, env_flash(c.frames(0.3 * bl)), min(1.0, 1.25 * w))
    c.base('RING', 0.12, 1.5)
    return dict(RING=1.5), None


@template('L3', 'Halo', 'A', 'Grid', ['RING'],
          'The panel behind the machine flashes, its neighbours at 35 %: a rim and a silhouette.')
def _l3(c):
    ev, steps = c.grid_big()
    for k, (t, w, *_) in enumerate(ev):
        if c.big(t):
            i0 = c.near('RING', c.az(t) + 180.0, 12.0)[0]          # the panel behind, from the camera on this hit
            env = env_flash(c.frames(0.4 * gap_after(ev, k, c.P['big'])))
            c.hit('RING', i0, t, env, w)
            for j in (i0 - 1, i0 + 1):
                c.hit('RING', j % 16, t, env, 0.35 * w)
    c.base('RING', 0.08, 3.2)
    return dict(RING=3.2), steps


@template('L4', 'Ring Chase', 'A', 'Grid', ['RING'],
          'One panel per step round the ring (8ths at 60, beats at 120 and 240), each at full on its step and fading '
          'into the next, so the light runs round on the beat.')
def _l4(c):
    aim = {60: 0.5, 120: 0.5, 240: 0.25}[c.pace]
    ev, steps = c.steps(aim, SMALL_GAP, (0.5, 1, 2, 4), small=True)
    tail = 1.1 if c.pace == 240 else 0.7
    for k, (t, w, *_) in enumerate(ev):
        gap = gap_after(ev, k, aim)
        i0 = c.near('RING', c.az(t), 12.0)[0]                  # counted from the panel nearest the camera
        c.hit('RING', (i0 - k) % 16, t, env_flash(c.frames(tail * gap)), 1.0)
        c.small(t, 'step')
    c.base('RING', 0.05, 2.2)
    return dict(RING=2.2), steps


@template('L5', 'Ping-Pong Sides', 'A', 'Grid', ['RING'],
          'Screen left on 1 and 3, screen right on 2 and 4; at 240 on every beat if the flash meter passes it.')
def _l5(c, every_beat=True):
    every_beat = every_beat and c.events is None          # (events always go through the cap)
    if c.pace == 240 and every_beat:
        ev, steps = c.steps(0.25, 0.2, (1, 2, 4))
    else:
        ev, steps = c.grid_big()
    for k, (t, w, *_) in enumerate(ev):
        side = k % 2
        left, right = c.near('RING', c.az(t) - 90.0, 46.0), c.near('RING', c.az(t) + 90.0, 46.0)
        if c.pace == 240 and every_beat:
            c.hits.append((c.frame(t), 'side ' + ('left' if side == 0 else 'right')))
        elif not c.big(t, 'big ' + ('left' if side == 0 else 'right')):
            continue
        env = env_flash(c.frames(0.45 * gap_after(ev, k, c.P['big'])))
        for i in (left if side == 0 else right):
            c.hit('RING', i, t, env, w)
    c.base('RING', 0.08, 1.7)
    return dict(RING=1.7), steps


# ---------------------------------------------------------------------------------------- B. hidden tubes
@template('L6', 'Tube Flicker', 'B', 'Grid', ['TUBES'],
          'A third of the tubes strike like fluorescents on each hit (full on the beat, one flutter), all of them on '
          'the downbeat.')
def _l6(c, depth=1.0):
    ev, steps = c.grid_big()
    for k, (t, w, *_) in enumerate(ev):
        if not c.big(t):
            continue
        gap = gap_after(ev, k, c.P['big'])
        env = env_flick(depth, max(0, round(c.frames(0.2 * gap))), c.frames(0.4 * gap))
        for i in range(16):
            if w >= 0.99 or random.Random(131 * k + 17 * i + c.seed).random() < 0.34:
                c.hit('TUBES', i, t, env, 1.0)
    c.base('TUBES', 0.06)
    return dict(TUBES=1.0), steps


@template('L7', 'Tube Wave', 'B', 'Grid + bass level', ['TUBES'],
          'A wave steps one column along the tubes on every beat (8ths at 60), back to front, standing taller when '
          'the bass is loud.')
def _l7(c):
    aim = {60: 0.5, 120: 0.5, 240: 0.25}[c.pace]
    ev, steps = c.steps(aim, SMALL_GAP, (0.5, 1, 2), small=True)
    tubes = c.rigs['TUBES']
    cols = sorted({d['col'] for d in tubes})
    bass = c.level('bass')
    for k, (t, w, *_) in enumerate(ev):
        f = c.frame(t)
        b = float(bass[max(0, f):f + 3].max()) if 0 <= f < c.n else 0.0
        h = 0.45 + 0.55 * b
        col, prev = cols[k % len(cols)], cols[(k - 1) % len(cols)]
        env = env_flash(c.frames(0.8 * gap_after(ev, k, aim)))
        for i, d in enumerate(tubes):
            if d['col'] == col:
                c.hit('TUBES', i, t, env, h)
            elif d['col'] == prev:
                c.hit('TUBES', i, t, env, 0.3 * h)
        c.small(t, 'wave')
    if steps:
        c.notes.append(f'one column a step, a pass every {len(cols) * steps[0]:g} beats')
    c.base('TUBES', 0.06)
    return dict(TUBES=1.0), steps


@template('L8', 'Tube Stack', 'B', 'Grid', ['TUBES'],
          'Rows strike on one by one on the beats of each bar, all on at its end, off on the downbeat.')
def _l8(c):
    cycle = 4
    lev = c.rig('TUBES')
    beats = np.array([c.grid.beat(f / c.fps + 1e-6) for f in range(c.n)])
    k = np.floor(np.mod(beats, cycle)).astype(int)
    for i, d in enumerate(c.rigs['TUBES']):
        lev[i] = np.where(d['row'] <= k, 0.8, 0.0)
    strike = 0.8 + 0.2 * env_flash(2.0)
    b = 0
    while c.grid.time(b) < c.n / c.fps:
        t = c.grid.time(b)
        row = b % cycle
        if row == 0:
            c.big(t, 'big reset')
        else:
            c.small(t, 'row')
        for i, d in enumerate(c.rigs['TUBES']):
            if d['row'] == row:
                c.hit('TUBES', i, t, strike, 1.0)
        b += 1
    c.base('TUBES', 0.06)
    return dict(TUBES=1.0), None


@template('L9', 'Bass Ladder', 'B', 'Bass notes + pitch', ['TUBES'],
          'On each bass note the tube pair nearest its pitch strikes, low notes at the back, high at the front.')
def _l9(c):
    tubes = c.rigs['TUBES']
    inner = sorted([i for i, d in enumerate(tubes) if d['row'] in (1, 2)], key=lambda i: (tubes[i]['pos'][0], tubes[i]['row']))
    notes = thin([(t, w, m) for t, w, m in c.stem('bass_notes')], SMALL_GAP)
    if notes:
        lo, hi = min(m for *_, m in notes), max(m for *_, m in notes)
        for t, w, m in notes:
            k = 0 if hi == lo else int(round((m - lo) / (hi - lo) * (len(inner) - 1)))
            col = tubes[inner[k]]['col']
            fast = c.pace == 240                # quick notes: one tube a note, so the picture never pumps as a whole
            env = env_flash(c.frames((0.6 if fast else 0.4) * c.own_beat))
            for i in inner:
                if i == inner[k]:
                    c.hit('TUBES', i, t, env, (0.5 + 0.3 * w) if fast else (0.6 + 0.4 * w))
                elif tubes[i]['col'] == col and not fast:
                    c.hit('TUBES', i, t, env, 0.6 * (0.6 + 0.4 * w))
            c.small(t, 'note')
    c.base('TUBES', 0.05)
    return dict(TUBES=2.4), None


# ---------------------------------------------------------------------------------------- C. washes and key
@template('L10', 'Wash Pump', 'C', 'Kick', ['WASH'],
          'A big overhead disk punches to full on each kick and falls back to a quarter before the next.')
def _l10(c):
    v = np.full(c.n, 0.25)
    for t, w, *_ in sorted(c.stem('kick')):
        if c.big(t, 'big pump'):
            _env_add(v, c.frame(t), 0.25 + 0.75 * (0.6 + 0.4 * w) * env_flash(c.frames(0.35 * c.own_beat)))
    c.rig('WASH')[0] = v
    return dict(WASH=1.0), None


@template('L11', 'Bass Breathe', 'C', 'Bass notes', ['WASH'],
          'The wash swells on each bass note it can take (one at most every 9 frames, so on the beat at 120) and '
          'sinks while the note rings; never under 15 %.')
def _l11(c):
    v = np.full(c.n, 0.15)
    notes = sorted(c.stem('bass_notes'))
    kept = [(t, w) for t, w, m in notes if c.big(t, 'big bass')]
    for k, (t, w) in enumerate(kept):
        nxt = kept[k + 1][0] if k + 1 < len(kept) else t + c.own_beat
        _env_add(v, c.frame(t), 0.15 + 0.85 * (0.5 + 0.5 * w) * env_flash(c.frames(0.55 * max(nxt - t, 0.5 * c.own_beat))))
    c.rig('WASH')[0] = v
    return dict(WASH=1.0), None


@template('L12', 'Vocal Key', 'C', 'Vocal notes', ['KEY'],
          'A soft ellipse from the camera side snaps up on each sung note, pulses on the beat while the singer holds, '
          'and is gone half a beat after the phrase ends.')
def _l12(c):
    v = np.zeros(c.n)
    notes = sorted(c.stem('vocal_notes'))
    phrases = sorted(c.stems.get('vocal_phrases') or [])
    for p0, p1 in phrases:
        ns = [nt for nt in notes if p0 - 1e-6 <= nt[0] < p1]
        if not ns:
            continue
        fs, fe = c.frame(ns[0][0]), c.frame(p1)
        v[max(0, fs):max(0, min(c.n, fe))] = np.maximum(v[max(0, fs):max(0, min(c.n, fe))], 0.62)
        for t, w, m in ns:
            if c.big(t, 'big note'):
                _env_add(v, c.frame(t), 0.62 + 0.38 * w * env_flash(c.frames(0.35 * c.own_beat)), fe)
        b = math.ceil(c.grid.beat(ns[0][0]) - 1e-6)
        while c.grid.time(b) < p1 - 1e-6:
            t = c.grid.time(b)
            if all(abs(t - nt[0]) > 0.05 for nt in ns) and c.big(t, 'big pulse'):
                _env_add(v, c.frame(t), 0.62 + 0.25 * env_flash(c.frames(0.25 * c.own_beat)), fe)
            b += 1
        _env_add(v, fe, 0.62 * env_flash(c.frames(0.12 * c.own_beat)))
    c.rig('KEY')[0] = v
    return dict(KEY=1.0), None


# ---------------------------------------------------------------------------------------- D. bulbs
@template('L13', 'Bulb Sparkle', 'D', 'Hi-hats', ['BULBS'],
          '20 bulbs overhead: each hat pops 2-4 random bulbs at half power for 3 frames, six at full on each downbeat.')
def _l13(c):
    r = random.Random(c.seed)
    tick = np.array([1.0, 0.5, 0.2])
    for t, w in thin([(t, w) for t, w, *_ in c.stem('hats')], SMALL_GAP):
        for i in r.sample(range(20), r.choice((2, 3, 4))):
            c.hit('BULBS', i, t, tick, 0.5)
        c.small(t, 'hat')
    ev, _ = grid_events(c.grid, 4 * c.own_beat, SMALL_GAP, (4,))
    for t, *_ in ev:
        for i in r.sample(range(20), 6):
            c.hit('BULBS', i, t, env_flash(c.frames(0.3 * c.own_beat)), 1.0)
    return dict(BULBS=1.0), None


@template('L14', 'Tom Run', 'D', 'Toms + kick', ['ROW'],
          'A row of 8 bulbs: high toms light the screen-right end, the floor tom the left, so a fill travels; '
          'between fills one bulb walks the row on each kick.')
def _l14(c):
    home = {0: 6.5, 1: 3.5, 2: 0.5}
    last, run = None, 0
    fast = c.pace == 240                       # quick fills: softer, longer hits so the run rolls instead of flickering
    tau = c.frames((0.6 if fast else 0.4) * c.own_beat)
    toms = thin([(t, w, k) for t, w, k in c.stem('toms')], SMALL_GAP)
    for t, w, k in toms:
        run = run + 1 if k == last else 0
        last = k
        pos = int(round(home.get(k, 3.5) + (0.5 if run % 2 else -0.5)))
        c.hit('ROW', max(0, min(7, pos)), t, env_flash(tau), (0.35 + 0.25 * w) if fast else (0.6 + 0.4 * w))
        c.small(t, 'tom')
    pos, step = 3, 1
    for t, w in thin([(t, w) for t, w, *_ in c.stem('kick')], SMALL_GAP):
        if any(abs(t - x[0]) < 0.06 for x in toms):
            continue
        c.hit('ROW', pos, t, env_flash(c.frames(0.3 * c.own_beat)), (0.3 + 0.2 * w) if fast else (0.4 + 0.3 * w))
        c.small(t, 'walk')
        pos += step
        if pos in (0, 7):
            step = -step
    c.base('ROW', 0.05)
    return dict(ROW=1.0), None


@template('L15', 'Shadow Swing', 'D', 'Grid', ['SIDES'],
          'Two bulbs high at screen left and right swap sides on each step, cutting on the beat: the hard shadow '
          'swings.')
def _l15(c):
    ev, steps = c.grid_big()
    ev = [e for e in ev if c.big(e[0], 'big swap')]
    lev = c.rig('SIDES')
    lev[:] = 0.1
    for k, (t, w, *_) in enumerate(ev):
        f0 = max(0, c.frame(t))
        f1 = min(c.n, c.frame(ev[k + 1][0]) if k + 1 < len(ev) else c.n)
        if f1 <= f0:
            continue
        on = k % 2
        lev[on, f0:f1] = 0.85 + 0.15 * np.exp(-np.arange(f1 - f0) / 2.0)
        lev[1 - on, f0:f1] = 0.1
    return dict(SIDES=1.0), steps


# ---------------------------------------------------------------------------------------- E. accents
def _accents(c, down_only=False):
    acc = [(t, max(w, 0.9), 'crash') for t, w, *_ in c.stem('crash')]
    acc += [(t, w, 'snare') for t, w, *_ in c.stem('snare') if w >= 0.75]
    if down_only:
        downs = [c.grid.time(b0) for b0, nb in _bars(c.grid)]
        acc = [a for a in acc if a[2] == 'crash' or any(abs(a[0] - d) < 0.02 for d in downs)]
    return sorted(acc)


@template('L16', 'Strobe Accent', 'E', 'Snares and crashes', ['STROBE'],
          'Front-high and back-high strobes for one frame on every snare and crash (one at most every 9 frames).')
def _l16(c):
    acc = [(t, 1.0, 'crash') for t, w, *_ in c.stem('crash')]
    acc += [(t, w, 'snare') for t, w, *_ in c.stem('snare') if w >= 0.6]
    for t, w, kind in sorted(acc, key=lambda a: (a[0], -a[1])):
        if c.big(t, 'big strobe'):
            for i in (0, 1):
                c.hit('STROBE', i, t, env_strobe(), 1.0 if kind == 'crash' else 0.8)
    return dict(STROBE=1.0), None


@template('L17', 'Blinder', 'E', 'Crashes + beats', ['BLINDER'],
          'Camera-side panels hit at full on crashes, with a slow halogen fade, and at half power on beats 1 and 3 '
          '(every beat at 60).')
def _l17(c):
    tau = {60: 0.5, 120: 0.3, 240: 0.2}[c.pace]
    crashes = sorted(t for t, w, *_ in c.stem('crash'))
    for t in crashes:
        if c.big(t, 'big blinder'):
            for i in (0, 1):
                c.hit('BLINDER', i, t, env_halogen(c.frames(tau)), 1.0)
    for b0, nb in _bars(c.grid):
        for p in (range(nb) if c.pace == 60 else (0, 2)):
            t = c.grid.time(b0 + p)
            if p < nb and all(abs(t - x) > 0.02 for x in crashes) and c.big(t, 'big beat'):
                for i in (0, 1):
                    c.hit('BLINDER', i, t, env_halogen(c.frames(0.35 * c.own_beat)), 0.5)
    return dict(BLINDER=1.0), None


@template('L18', 'Lightning', 'E', 'Snare or crash accents', ['LIGHTNING'],
          'A big source overhead fires a double strike inside two frames on the heaviest accents, at most one a second.')
def _l18(c):
    kept = []
    for a in sorted(_accents(c), key=lambda a: (-a[1], a[0])):
        if all(abs(a[0] - k[0]) >= 1.0 - 1e-6 for k in kept):
            kept.append(a)
    for k, (t, w, kind) in enumerate(sorted(kept)):
        if c.big(t, 'big lightning'):
            c.hit('LIGHTNING', 0, t, env_lightning(c.seed + k), 1.0)
    return dict(LIGHTNING=1.0), None


@template('L19', 'Phrase Flash', 'E', 'Grid (phrases, bars, beats)', ['RING'],
          'Every panel at full on the downbeat that starts each phrase, 60 % on the other downbeats and 30 % on the '
          'other beats (every second beat at 240), each gone before the next.')
def _l19(c):
    bars_per = {60: 4, 120: 8, 240: 16}[c.pace]
    for i, (b0, nb) in enumerate(_bars(c.grid)):
        for p in range(nb):
            t = c.grid.time(b0 + p)
            if p == 0 and i % bars_per == 0:
                w, tau, kind = 1.0, 0.6, 'big phrase'
            elif p == 0:
                w, tau, kind = 0.6, 0.4, 'big bar'
            else:
                w, tau, kind = 0.3, 0.3, 'big beat'
            if c.big(t, kind):
                _flash_all(c, 'RING', t, env_flash(c.frames(tau * c.own_beat)), w)
    c.base('RING', 0.1, 1.2)
    return dict(RING=1.2), None


# ---------------------------------------------------------------------------------------- F. structure
@template('L20', 'Riser to Drop', 'F', 'Grid + build and drop', ['RING', 'STROBE'],
          'Through the build the flashes halve their step each segment down to the cap, then the level ramps up; '
          'the drop hits everything with a one-frame strobe, then Ring Flash.')
def _l20(c):
    drop_t = float(c.stems.get('drop', 0.5 * c.n / c.fps))
    drop_b = c.grid.beat(drop_t)
    nseg = max(2, int(round(drop_b / 4.0)))                 # a segment a bar (two half bars for a one-bar build)
    seg = drop_b / nseg
    step = seg
    ramp_from = None
    for s in range(nseg):
        b0 = s * seg
        B = (c.grid.time(b0 + seg) - c.grid.time(b0)) / seg
        if step * B < BIG_GAP - 1e-9:                         # the cap: keep the last allowed step, ramp the level
            step *= 2.0
            ramp_from = c.grid.time(b0) if ramp_from is None else ramp_from
        p = 0.0
        while p < seg - 1e-9:
            t = c.grid.time(b0 + p)
            if c.big(t, 'big build'):
                _flash_all(c, 'RING', t, env_flash(c.frames(0.3 * step * B)), 0.45 + 0.45 * (b0 + p) / drop_b)
            p += step
        step /= 2.0
    lev = c.rig('RING')
    if ramp_from is not None:
        f0, f1 = c.frame(ramp_from), c.frame(drop_t)
        for f in range(f0, min(f1, c.n)):
            u = (f - f0) / max(1, f1 - f0)
            lev[:, f] = np.maximum(lev[:, f], 0.2 + 0.55 * u * u)
        c.notes.append(f'cap reached: the level ramps from {ramp_from:.2f} s')
    if c.big(drop_t, 'big drop'):
        for i in (0, 1):
            c.hit('STROBE', i, drop_t, env_strobe(), 1.0)
        _flash_all(c, 'RING', drop_t, env_flash(c.frames(0.6 * c.own_beat)), 1.0)
    ev, _ = c.grid_big()
    ev = [e for e in ev if e[0] > drop_t + 1e-6]
    for k, (t, w, *_) in enumerate(ev):
        if c.big(t):
            _flash_all(c, 'RING', t, env_flash(c.frames(0.33 * gap_after(ev, k, c.P['big']))), w)
    c.base('RING', 0.12)
    return dict(RING=1.0, STROBE=1.0), None


# ---------------------------------------------------------------------------------------- G. options
@template('L21', 'LED Bar Wall', 'G', 'Grid', ['BARS'],
          'Eight visible bars behind the machine: centre-out at 60, a bouncing chase at 120, all-flash plus a quick '
          'chase at 240.')
def _l21(c):
    if c.pace == 60:
        ev, _ = c.steps(1.0, SMALL_GAP, (1,), small=True)
        pairs = [(3, 4), (2, 5), (1, 6), (0, 7)]
        for k, (t, w, *_) in enumerate(ev):
            for i in pairs[k % 4]:
                c.hit('BARS', i, t, env_flash(c.frames(0.6 * c.own_beat)), 0.6 + 0.4 * w)
            c.small(t, 'wings')
    elif c.pace == 120:
        ev, _ = c.steps(0.5, SMALL_GAP, (1,), small=True)
        seq = [0, 1, 2, 3, 4, 5, 6, 7, 6, 5, 4, 3, 2, 1]
        for k, (t, w, *_) in enumerate(ev):
            c.hit('BARS', seq[k % len(seq)], t, env_flash(c.frames(0.5 * c.own_beat)), 1.0)
            c.small(t, 'chase')
    else:
        ev, _ = c.grid_big()
        for k, (t, w, *_) in enumerate(ev):
            if c.big(t):
                for i in range(8):
                    c.hit('BARS', i, t, env_flash(c.frames(0.3 * gap_after(ev, k, c.P['big']))), w)
        ev2, _ = c.steps(0.125, SMALL_GAP, (0.5,), small=True)
        for k, (t, w, *_) in enumerate(ev2):
            c.hit('BARS', k % 8, t, env_flash(1.5), 0.35)
    c.base('BARS', 0.05)
    return dict(BARS=1.0), None


@template('L22', 'Linked Special', 'G', 'Guitar hits and level', ['SPECIAL'],
          'A soft spot linked to the machine only (no pool on the floor): a stab on each guitar hit, a smaller pulse '
          'on the beat while the guitar rings.')
def _l22(c):
    ring = smooth(c.level('guitar'), 1.0, c.frames(0.5 * c.own_beat))
    top = max(1e-6, float(np.percentile(ring, 99)))
    lev = c.rig('SPECIAL')
    lev[0] = 0.08 + 0.3 * np.clip(ring / top, 0.0, 1.0)
    hits = sorted(c.stem('guitar_hits'))
    for t, w, *_ in hits:
        if c.big(t, 'big stab'):
            c.hit('SPECIAL', 0, t, env_flash(c.frames(0.35 * c.own_beat)), 0.7 + 0.3 * w)
    b = 0
    while c.grid.time(b) < c.n / c.fps:
        t = c.grid.time(b)
        f = c.frame(t)
        if f < c.n and ring[f] > 0.3 * top and all(abs(t - h[0]) > 0.05 for h in hits) and c.big(t, 'big pulse'):
            c.hit('SPECIAL', 0, t, env_flash(c.frames(0.3 * c.own_beat)), 0.55)
        b += 1
    return dict(SPECIAL=1.0), None


@template('L23', 'Haze Glow', 'G', 'Grid', ['RING_HAZE'],
          'Ring Flash with haze in the room, so every hit lights the air round the machine.')
def _l23(c):
    gains, steps = _l1(c, rig='RING_HAZE')
    return gains, steps


# ============================================================================================ kits
KITS = {
    'K1': dict(name='Drums', parts=['L17', 'L2', 'L13', 'L14'],
               what='Blinder on crashes, kick and snare split, hat sparkle and the tom run.'),
    'K2': dict(name='Full Band', parts=['L17', 'L2', 'L13', 'L14', 'L11', 'L12', 'L7'],
               what='The drums kit, the bass breathing in the wash, the vocal key and the tube wave.'),
    'K3': dict(name='Metal', parts=['L19', 'L16', 'L17', 'L2', 'L12'],
               what='Phrase flashes, strobes and blinders on the accents, kick and snare split, the key under the vocals.'),
}
ACCENTS = ('L16', 'L17', 'L18', 'L19')
PART_GAIN = {'L7': 0.45, 'L11': 0.6, 'L12': 0.8}           # quieter layers inside a kit


def build(code, grid, pace=120, n=None, fps=FPS, stems=None, rigs=None, cam_az=35.0, seed=7, taken=None,
          energy=1.0, events=None, **over):
    """A light plan for template or kit `code` on the grid at a pace (60, 120 or 240).
    stems: {'kick'/'snare'/'hats'/'crash'/'guitar_hits': [(t, strength)], 'toms': [(t, strength, 0 high .. 2 floor)],
            'bass_notes': [(t, strength, midi)], 'vocal_notes': [(t, strength, midi)], 'vocal_phrases': [(t0, t1)],
            'drop': t s,
            'levels': {'bass'/'vocals'/'guitar'/'keys'/'drums': 0..1 per frame}}, times in s from the grid's start.
    cam_az: the camera's angle (deg), or an array with one a frame. taken: the frames of big hits already lit (a set
    shared with whatever plays at the same time; the plan adds its own). energy 0..1.5: how busy. events:
    [(t, strength)] for the grid's steps in EVENTS_OK.
    Returns a Plan: levels {rig: (lights, n)}, gains {rig: x}, hits [(frame index, kind)]."""
    rigs = dict(rigs or review_rigs(cam_az=_az0(cam_az)))
    rigs.setdefault('RING_HAZE', rigs['RING'])
    n = int(n or round((grid.t[-1] - grid.t[0]) * fps))
    if code in KITS:
        return _kit(code, grid, pace, n, fps, stems, rigs, cam_az, seed, taken, energy, events)
    c = Ctx(grid, pace, n, fps, stems, rigs, cam_az, seed, taken, energy, events, code)
    gains, steps = CATALOG[code]['fn'](c, **over)
    return Plan(code, pace, n, fps, finish(c.levels), gains, c.hits, c.notes, steps)


def _kit(code, grid, pace, n, fps, stems, rigs, cam_az, seed, taken=None, energy=1.0, events=None):
    """A kit's parts built in order (accents first), sharing one big-hit budget (taken: shared with whatever else
    plays at the same time, else a fresh one), so the cap counts them together; merged as merge() does."""
    taken = set() if taken is None else taken
    parts = [(p, build(p, grid, pace, n, fps, stems, rigs, cam_az, seed, taken, energy, events))
             for p in KITS[code]['parts']]
    return merge(parts, code)


def merge(parts, code='merge'):
    """Plans that play at the same time as one ([(code, plan)], in the order they were built, all n frames long).
    Accents duck every other part by up to half while they are bright (over 40 %), so a blinder's slow fade never
    hides the next beat; two parts on one rig keep the brighter light; L7, L11 and L12 sit lower (PART_GAIN)."""
    n = parts[0][1].n
    assert all(pl.n == n for _p, pl in parts), 'merge: the plans must be the same length'
    accent = np.zeros(n)
    for p, pl in parts:
        if p in ACCENTS:
            for rig, v in pl.levels.items():
                accent = np.maximum(accent, np.clip(v.max(axis=0), 0.0, 1.0))
    levels, gains, hits, notes = {}, {}, [], []
    for p, pl in parts:
        duck = 1.0 if p in ACCENTS else (1.0 - 0.5 * np.clip((accent - 0.4) / 0.6, 0.0, 1.0))
        for rig, v in pl.levels.items():
            g = pl.gains.get(rig, 1.0) * PART_GAIN.get(p, 1.0)
            if rig in levels:
                G = max(gains[rig], g)
                levels[rig] = np.maximum(levels[rig] * gains[rig], v * duck * g) / G
                gains[rig] = G
            else:
                levels[rig], gains[rig] = v * duck, g
        hits += pl.hits
        notes += [f'{p}: {s}' for s in pl.notes]
    first = parts[0][1]
    return Plan(code, first.pace, n, first.fps, finish(levels), gains, hits, notes)


def catalogue():
    out = [dict((k, v) for k, v in e.items() if k != 'fn') for e in CATALOG.values()]
    out += [dict(code=k, name=v['name'], group='K', trigger='Stems', rigs=[], what=v['what'], parts=v['parts'])
            for k, v in KITS.items()]
    return out
