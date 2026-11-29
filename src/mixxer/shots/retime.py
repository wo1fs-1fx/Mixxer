"""Machine Shots on the song's bars: a recorded shot (sample_job.py) re-timed so its moves land on the song's beats.

A shot runs over N bars of the song, starting on its section's first bar line. Auto picks the N (a half, 1, 2, 4, 8,
16 or 32 bars) that keeps the shot closest to its own speed at the song's tempo: a 90-frame shot is two bars at 128
BPM, a 120 BPM music cut (192 frames, four bars) stays four bars from about 85 to 170 BPM. Time inside the shot runs
linear in the song's bars, tempo maps included (tempo changes, 5/4 and 7/8 bars), so every move keeps its curve shape
- whips, Inverse S, landings - and every beat cut of a music shot lands on a beat.

  loops        (turntables, chase orbits, cut loops) go round seamlessly, one lap every N bars
  other shots  start again every N bars on the bar line: a cut on the downbeat
  cuts         a cut inside a shot stays a cut, on the frame nearest it: the frames before show the ending set-up,
               the frames from it the new one, and the key between them is Constant, so motion blur (Center or
               Start) never smears two set-ups together (the round-11 rule: the key half a frame before a cut belongs
               to the set-up that is ending)
  keys         on every half frame, so fast whips blur along their arc, plus a quarter frame after every cut

Pure numpy: runs inside Blender and in plain Python tests.
"""
import math

import numpy as np

FIELDS = ('x', 'y', 'z', 'qw', 'qx', 'qy', 'qz', 'lens', 'ortho', 'shift_x', 'shift_y', 'focus', 'fstop')
N_CHOICES = (0.5, 1.0, 2.0, 4.0, 8.0, 16.0, 32.0)
SHOT_FPS = 24.0
CUT_TOL = 1e-6           # shot frames: a song frame this close before a cut already shows the new set-up
HALF_TOL = 1e-4          # song frames: a cut exactly halfway between two frames goes to the later one


# ====================================================================================== the song's clock
def _at(t, bt, vals):
    bt = np.asarray(bt, dtype=np.float64)
    vals = np.asarray(vals, dtype=np.float64)
    t = np.asarray(t, dtype=np.float64)
    out = np.interp(t, bt, vals)
    s0 = (vals[1] - vals[0]) / max(bt[1] - bt[0], 1e-9)
    s1 = (vals[-1] - vals[-2]) / max(bt[-1] - bt[-2], 1e-9)
    out = np.where(t < bt[0], vals[0] + (t - bt[0]) * s0, out)
    return np.where(t > bt[-1], vals[-1] + (t - bt[-1]) * s1, out)


class Grid:
    """The song's bars and beats against time. bt: beat times (s); pos: each beat's bar position (0 at bar 1's
    downbeat, +1 per bar, linear in beats within a bar); without beats a steady grid at bpm from beat0_time."""

    def __init__(self, bt=(), pos=(), b0=0, fps=24.0, start_frame=1, bpm=120.0, bpb=4, beat0_time=0.0):
        self.bt = np.asarray(bt, dtype=np.float64)
        self.pos = np.asarray(pos, dtype=np.float64)
        self.b0 = int(b0)
        self.fps = float(fps)
        self.sf = int(start_frame)
        self.bpm = float(bpm or 120.0)
        self.bpb = max(1, int(bpb or 4))
        self.beat0 = float(beat0_time)
        self.steady = len(self.bt) < 2 or len(self.pos) != len(self.bt)

    def bars(self, t):
        if self.steady:
            return (np.asarray(t, dtype=np.float64) - self.beat0) * self.bpm / 60.0 / self.bpb
        return _at(t, self.bt, self.pos)

    def beats(self, t):
        if self.steady:
            return (np.asarray(t, dtype=np.float64) - self.beat0) * self.bpm / 60.0
        return _at(t, self.bt, np.arange(len(self.bt), dtype=np.float64) - self.b0)

    def time_at_bar(self, B):
        if self.steady:
            return self.beat0 + np.asarray(B, dtype=np.float64) * self.bpb * 60.0 / self.bpm
        return _at(B, self.pos, self.bt)

    def time_at_beat(self, k):
        """Seconds of a beat count (0 = bar 1's downbeat; fractions between beats)."""
        if self.steady:
            return self.beat0 + np.asarray(k, dtype=np.float64) * 60.0 / self.bpm
        return _at(k, np.arange(len(self.bt), dtype=np.float64) - self.b0, self.bt)

    def time(self, F):
        return (np.asarray(F, dtype=np.float64) - self.sf) / self.fps

    def frame(self, t):
        return self.sf + np.asarray(t, dtype=np.float64) * self.fps

    def bar_seconds(self, B0, bars=4):
        bars = max(1, int(round(bars)))
        return float(self.time_at_bar(B0 + bars) - self.time_at_bar(B0)) / bars

    def bpm_at(self, B0, bars=4):
        """Quarter-note-ish tempo over bars from B0: beats per minute of the song's own beats."""
        bars = max(1, int(round(bars)))
        t0, t1 = float(self.time_at_bar(B0)), float(self.time_at_bar(B0 + bars))
        nb = float(self.beats(t1) - self.beats(t0))
        return 60.0 * nb / max(t1 - t0, 1e-6)


# ====================================================================================== a recorded shot
def _nlerp(q0, q1, a):
    """Quaternion rows q0 -> q1 at a (arrays (m, 4); a (m,), may lie outside 0..1 to extrapolate a little)."""
    d = np.sum(q0 * q1, axis=1, keepdims=True)
    q1 = np.where(d < 0.0, -q1, q1)
    q = q0 + (q1 - q0) * a[:, None]
    return q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-12)


class Shot:
    """One shot as the sampler recorded it: rows (13 values) every 1/steps frame from frame 1 to n + 1, in the frame
    of the box it was built round (x forward from the subject's front, y left, z up from its floor)."""

    def __init__(self, data, bpm=None):
        self.code = data['code']
        self.n = int(data['n'])
        self.steps = int(data['steps'])
        self.rows = np.asarray(data['rows'], dtype=np.float64)
        self.loop = bool(data.get('loop'))
        self.ortho = bool(data.get('ortho'))
        self.dof = bool(data.get('dof'))
        self.size = tuple(float(v) for v in data.get('size', (1.0, 1.0, 1.0)))
        self.radius = float(data.get('radius', 1.0))
        self.sensor = float(data.get('sensor', 36.0))
        self.bpm = bpm
        st = float(self.steps)
        # a cut at 10.9999 is the set-up starting on frame 11: snap to the sample grid
        self.cuts = np.asarray(sorted(round((c - 1.0) * st) / st + 1.0 for c in data.get('cuts', [])
                                      if 1.0 < c < self.n + 1.0 - 1e-6), dtype=np.float64)
        self.t = 1.0 + np.arange(len(self.rows)) / st
        # set-up k covers shot time [lo[k], hi[k]): sample indices first[k] .. last[k]
        edges = [1.0] + list(self.cuts) + [self.n + 1.0 + 1.0 / st]
        self.lo = np.asarray(edges[:-1])
        self.hi = np.asarray(edges[1:])
        self.first = np.ceil((self.lo - 1.0) * st - 1e-6).astype(np.int64)
        self.last = np.minimum(np.ceil((self.hi - 1.0) * st - 1e-6).astype(np.int64) - 1, len(self.rows) - 1)

    @property
    def setups(self):
        return len(self.lo)

    def native_seconds(self):
        return self.n / SHOT_FPS

    def setup_of(self, s):
        return np.clip(np.searchsorted(self.cuts, np.asarray(s, dtype=np.float64), side='right'), 0, self.setups - 1)

    def pose(self, s, setup=None):
        """Rows at shot times s (array). setup: the set-up each time must show (default: the one playing there).
        Before a set-up starts it is run backwards from its first two samples (a short extrapolation: the quarter
        frame of blur before a cut); past its end it holds its last sample (the old set-up's last moment)."""
        s = np.atleast_1d(np.asarray(s, dtype=np.float64))
        k = self.setup_of(s) if setup is None else np.broadcast_to(np.asarray(setup, dtype=np.int64), s.shape)
        st = float(self.steps)
        x = (s - 1.0) * st                               # sample index, fractional
        f0, l0 = self.first[k], self.last[k]
        i = np.floor(x).astype(np.int64)
        a = x - i
        before = x < f0
        after = x >= l0
        # inside: interpolate between i and i + 1, both within the set-up
        i = np.clip(i, f0, np.maximum(l0 - 1, f0))
        a = np.where(before, (x - f0), a)                # extrapolate back from the set-up's first samples
        i = np.where(before, f0, i)
        a = np.where(after, 0.0, a)
        i = np.where(after, l0, i)
        j = np.minimum(i + 1, len(self.rows) - 1)
        lone = (l0 <= f0)                                # a set-up of a single sample just holds it
        a = np.where(lone, 0.0, a)
        r0, r1 = self.rows[i], self.rows[j]
        out = r0 + (r1 - r0) * a[:, None]
        out[:, 3:7] = _nlerp(r0[:, 3:7], r1[:, 3:7], a)
        return out


# ====================================================================================== a shot on a section
def auto_bars(shot, bar_s, speed=1.0, beats=None):
    """The bars per lap that keep the shot nearest its own speed (log distance), from the N_CHOICES. speed: how
    much faster than its own speed it should go (Feel-based timing: felt_speed), 1 = as made. beats: a music shot on
    the beat, the beats of its own tempo it runs (shots.shot_beats): its lap is then those beats times a power of two
    in the song's beats (4 beats a bar), so every one of them lands on a song beat (or a half or a quarter of one when
    it plays at double speed): for the 4/4 shots that is the N_CHOICES as before; a ping-pong shot of 30 beats takes
    7.5 bars a lap (v21: it had 8, and its cuts slid off the beat a little more every set-up)."""
    want = shot.native_seconds() / max(bar_s * max(float(speed), 1e-6), 1e-6)
    if beats:
        # (and a whole number of song beats a lap, so the next lap starts on a beat too: a 45-beat shot never takes
        # 22.5 beats a lap)
        base = float(beats) / 4.0
        choices = [base * 2.0 ** m for m in range(-8, 9) if 0.5 - 1e-9 <= base * 2.0 ** m <= 64.0 + 1e-9 and
                   abs(4.0 * base * 2.0 ** m - round(4.0 * base * 2.0 ** m)) < 1e-6]
        if choices:
            return min(choices, key=lambda N: abs(math.log(N / max(want, 1e-6))))
    return min(N_CHOICES, key=lambda N: abs(math.log(N / max(want, 1e-6))))


def felt_speed(factor, intensity, depth=1.0):
    """How fast a section's camera goes against a shot's own speed with Feel-based timing: the section's feel (0.5
    half time, 1, 2 double time) times 2 ^ ((intensity - 0.5) x depth): 0.71x for the calmest to 1.41x for the most
    intense."""
    return float(factor) * 2.0 ** ((float(intensity) - 0.5) * float(depth))


def speed_of(shot, N, bar_s):
    """How fast the shot plays against its own timing on N bars of bar_s seconds (1 = as made)."""
    return shot.native_seconds() / max(N * bar_s, 1e-6)


class Section:
    """A shot on frames F0 .. F1 of the song (inclusive), starting on bar line B0, one lap every N bars. beats: time
    inside the shot counted in the song's beats (4 N beats a lap, the 4/4 the music shots were cut in), so its own
    beats land on the song's beats in any bar (3/4, 5/4, 7/8 too); else in bars (linear in beats within a bar)."""

    def __init__(self, shot, F0, F1, B0, N, offset=0.0, beats=False):
        self.shot, self.F0, self.F1, self.B0, self.N, self.offset = shot, int(F0), int(F1), float(B0), float(N), \
            float(offset)
        self.beats = bool(beats)
        self._k0 = None

    def u(self, grid, F):
        """Laps since the section's start at song frames F (float)."""
        if self.beats:
            if self._k0 is None:
                self._k0 = float(grid.beats(grid.time_at_bar(self.B0 + self.offset)))
            return (grid.beats(grid.time(F)) - self._k0) / (4.0 * self.N)
        return (grid.bars(grid.time(F)) - self.B0 - self.offset) / self.N


def is_cut(shot, a, b):
    """Two (lap, set-up) segments in a row: does the camera jump between them?"""
    if a == b:
        return False
    if shot.loop and b[0] == a[0] + 1 and a[1] == shot.setups - 1 and b[1] == 0:
        return False                                     # a loop going round: frame n + 1 is frame 1
    return True


def section_keys(grid, sec):
    """[(song frame, row, constant)] for one section: every half frame from a quarter frame before F0 to half a frame
    after F1, plus a key a quarter frame after each cut."""
    shot = sec.shot
    n = float(shot.n)
    F = np.arange(sec.F0, sec.F1 + 1, dtype=np.float64)
    # the set-up a song frame shows: the one playing just before the moment halfway to the next frame, so a cut (or
    # a lap starting again) lands on the frame nearest it, as the cameras' own starts (frame_at) and the BPM Cameras'
    # cuts do (v21; before, the first frame at or after it: up to a frame late). A cut on a frame cuts on that frame;
    # one exactly halfway between two frames on the later one. The new set-up's first keys may come a little before
    # its moment: it is run backwards from its first samples (Shot.pose), as for the quarter frame of blur.
    uF = sec.u(grid, F + 0.5 - HALF_TOL)
    lap = np.floor(uF + 1e-9)
    lap = np.maximum(lap, 0.0)
    sF = 1.0 + (uF - lap) * n
    setup = shot.setup_of(sF + CUT_TOL)
    segs = list(zip(lap.astype(np.int64).tolist(), setup.tolist()))
    tau, own, const = [sec.F0 - 0.25], [0], [False]
    for i in range(len(F)):
        tau += [F[i], F[i] + 0.5]
        own += [i, i]
        const += [False, False]
        last = i == len(F) - 1
        if last or is_cut(shot, segs[i], segs[i + 1]):
            const[-1] = True
            if not last:
                tau.append(F[i] + 0.75)
                own.append(i + 1)
                const.append(False)
    tau = np.asarray(tau)
    own = np.asarray(own)
    u = sec.u(grid, tau)
    lap_k = np.asarray([segs[o][0] for o in own], dtype=np.float64)
    set_k = np.asarray([segs[o][1] for o in own], dtype=np.int64)
    s = 1.0 + (u - lap_k) * n
    if shot.loop:                                        # going round: the next lap's start, the last lap's end
        wrap_hi = s >= n + 1.0
        s = np.where(wrap_hi, s - n, s)
        set_k = np.where(wrap_hi, 0, set_k)
        wrap_lo = (s < 1.0) & (lap_k > 0)
        s = np.where(wrap_lo, s + n, s)
        set_k = np.where(wrap_lo, shot.setups - 1, set_k)
    rows = shot.pose(s, set_k)
    return [(float(t), rows[k], bool(c)) for k, (t, c) in enumerate(zip(tau, const))], segs


# ====================================================================================== into the scene
def quat_mul(a, b):
    w1, x1, y1, z1 = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    w2, x2, y2, z2 = b[..., 0], b[..., 1], b[..., 2], b[..., 3]
    return np.stack([w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2, w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                     w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2], axis=-1)


def to_world(rows, base, heading, scale, mirror=False, distance=1.0, aim_z=0.0, floor=None):
    """Rows in a box frame (made at `1 / scale` of the subject's size) -> the subject in the world: its floor centre
    `base`, its front `heading` (radians from +X). mirror: the move the other way round (left and right swapped).
    distance: the camera's distance from the aim point (the box centre at aim_z) times this. floor: the lowest the
    camera may go (world z)."""
    r = np.array(rows, dtype=np.float64, copy=True)
    if mirror:
        r[:, 1] = -r[:, 1]
        r[:, 4] = -r[:, 4]
        r[:, 6] = -r[:, 6]
        r[:, 9] = -r[:, 9]                               # shift_x: the picture is mirrored too
    if distance != 1.0:
        c = np.array([0.0, 0.0, aim_z])
        r[:, 0:3] = c + (r[:, 0:3] - c) * distance
        r[:, 11] = np.where(r[:, 11] > 0, r[:, 11] * distance, r[:, 11])
    ch, shh = math.cos(heading), math.sin(heading)
    x, y = r[:, 0].copy(), r[:, 1].copy()
    r[:, 0] = base[0] + scale * (ch * x - shh * y)
    r[:, 1] = base[1] + scale * (shh * x + ch * y)
    r[:, 2] = base[2] + scale * r[:, 2]
    qh = np.array([math.cos(heading / 2), 0.0, 0.0, math.sin(heading / 2)])
    r[:, 3:7] = quat_mul(np.broadcast_to(qh, (len(r), 4)), r[:, 3:7])
    r[:, 8] *= scale                                     # orthographic scale: world size
    r[:, 11] = np.where(r[:, 11] > 0, r[:, 11] * scale, 0.0)
    r[:, 12] = r[:, 12] * scale                          # the same blur at any size: f-stop with the distances
    if floor is not None:
        r[:, 2] = np.maximum(r[:, 2], floor)
    return r


def continuous(quats):
    """Flip quaternion signs so each key is on the same side as the one before (no spins through 360)."""
    q = np.array(quats, dtype=np.float64, copy=True)
    for i in range(1, len(q)):
        if np.dot(q[i], q[i - 1]) < 0.0:
            q[i] = -q[i]
    return q


def azimuth(rows):
    """The camera's angle round the subject (degrees, 0 = in front, +90 = its left), per row (box frame)."""
    return np.degrees(np.arctan2(rows[:, 1], rows[:, 0]))
