"""Plain-Python test (numpy only) of the cameras on the beat (v21): Auto Shots' own pools are music shots on the beat
(shots.sync_pool), a music shot's laps hold whole beats of its own (the ping-pong shots of 30 and 45 beats too, which
slid off the beat before), and a cut inside a Machine Shot lands on the frame nearest its moment (before: the first
frame at or after it, up to a frame late), on steady songs, tempo maps and tempo ramps.

    python3 test_autosync.py <src_dir>
"""
import math
import os
import sys

import numpy as np

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..', 'src')
sys.path.insert(0, os.path.abspath(SRC))
from mixxer import shots as SH  # noqa: E402
from mixxer.engine import tempomap  # noqa: E402
from mixxer.shots import retime as RT  # noqa: E402

RES = {'pass': 0, 'fail': 0}
STEPS = 8


def check(name, ok, *info):
    RES['pass' if ok else 'fail'] += 1
    print('PASS' if ok else 'FAIL', name, *info, flush=True)


def quat_z(deg):
    a = math.radians(deg) / 2
    return [math.cos(a), 0.0, 0.0, math.sin(a)]


def music_shot(code, n, bpm, beats_per_setup, loop=False):
    """A shot cut to a tempo: a new set-up every `beats_per_setup` of its beats (cuts on its own beats), each set-up
    drifting a little round the subject; rows every 1/8 frame from 1 to n + 1."""
    fpb = 24.0 * 60.0 / bpm
    cuts = [1.0 + k * fpb * beats_per_setup for k in range(1, int(n / (fpb * beats_per_setup)) + 1)
            if 1.0 + k * fpb * beats_per_setup < n + 1 - 1e-6]
    rows = []
    for k in range(n * STEPS + 1):
        t = 1.0 + k / STEPS
        j = sum(1 for c in cuts if t >= c - 1e-9)
        yaw = 40.0 * j + 0.2 * (t - (cuts[j - 1] if j else 1.0))
        a = math.radians(yaw)
        rows.append([6.0 * math.cos(a), 6.0 * math.sin(a), 1.2 + 0.1 * (j % 2)] + quat_z(yaw + 90.0) +
                    [24.0, 6.0, 0.0, 0.0, 0.0, 2.8])
    return RT.Shot(dict(code=code, n=n, steps=STEPS, rows=rows, loop=loop, cuts=cuts, size=[2.76, 0.94, 1.42],
                        radius=1.62, ortho=False, dof=False, sensor=36.0), bpm=bpm)


def grid_steady(bpm, fps=24.0, beat0=0.6, bars=64):
    return RT.Grid(bpm=bpm, bpb=4, fps=fps, start_frame=1, beat0_time=beat0)


def grid_map(parts, fps=24.0, t0=0.6):
    """[(bars, bpm)] as a tempo map with every beat's time."""
    bt, downs, t = [], [], t0
    for bars, q in parts:
        for _ in range(bars):
            downs.append(len(bt))
            for _k in range(4):
                bt.append(t)
                t += 60.0 / q
    bt.append(t)
    downs.append(len(bt) - 1)
    bt = np.asarray(bt)
    pos = tempomap.bar_positions(len(bt), np.asarray(downs), 0)
    return RT.Grid(bt=bt, pos=pos, b0=0, fps=fps, start_frame=1, bpm=parts[0][1], bpb=4, beat0_time=t0)


def grid_ramp(b0, b1, bars, fps=24.0, t0=0.6):
    """A tempo ramp from b0 to b1 BPM over `bars` bars."""
    n = 4 * bars
    bt, t = [], t0
    for i in range(n + 1):
        bt.append(t)
        q = b0 + (b1 - b0) * i / n
        t += 60.0 / q
    bt = np.asarray(bt)
    downs = np.arange(0, n + 1, 4)
    pos = tempomap.bar_positions(len(bt), downs, 0)
    return RT.Grid(bt=bt, pos=pos, b0=0, fps=fps, start_frame=1, bpm=b0, bpb=4, beat0_time=t0)


def cuts_on(G, shot, B0, B1, N=None, speed=1.0, beats=True, step=1.0):
    """A camera on bars B0..B1 (on the beat): (N, the frames it cuts on, the worst distance of a cut frame from the
    song beat (step 1; 0.5: or half beat) its moment is on, in frames, how many beats apart its cuts are)."""
    F0 = 1 + int(round(float(G.time_at_bar(B0)) * G.fps))
    F1 = 1 + int(round(float(G.time_at_bar(B1)) * G.fps)) - 1
    bar_s = G.bar_seconds(B0, min(B1 - B0, 8))
    N = N or RT.auto_bars(shot, bar_s, speed, beats=SH.shot_beats(shot.code) if beats else None)
    sec = RT.Section(shot, F0, F1, B0, N, beats=beats)
    keys, segs = RT.section_keys(G, sec)
    F = np.arange(F0, F1 + 1)
    frames, worst, kk = [], 0.0, []
    for i in range(1, len(segs)):
        if segs[i] != segs[i - 1] and RT.is_cut(shot, segs[i - 1], segs[i]):
            c = float(F[i])
            k = float(G.beats(G.time(c)))
            kq = round(k / step) * step                 # the nearest beat (or half beat)
            fq = float(G.frame(G.time_at_beat(kq)))
            worst = max(worst, abs(c - fq))
            frames.append(int(c))
            kk.append(kq)
    gaps = sorted(set(round(b - a, 3) for a, b in zip(kk[:-1], kk[1:])))
    return N, frames, worst, gaps, keys


# ====================================================================================== 1. Auto Shots' own pools
bad = []
for cls, t in SH.SYNC_AUTO.items():
    for lab, codes in t.items():
        for c in codes:
            s = SH.shot(c)
            if s is None or not s.get('bpm') or SH.shot_class(c) != cls or c in SH.SHOT_LIGHTS:
                bad.append((cls, lab, c))
check('Auto Shots\' own pools: every shot a music shot of its pace (calm 60, medium 120, fast 240 BPM), cut to a '
      'tempo so it goes on the beat, in the library, no hidden lights', not bad and len(SH.SYNC_AUTO) == 3, bad)
labels = ('Intro', 'Verse', 'Build', 'Drop', 'Main', 'Groove', 'Break', 'Bridge', 'Chorus', 'Outro', 'Weird')
ok = all(len(SH.sync_pool(lab, cls)) >= 5 and len(set(SH.sync_pool(lab, cls))) == len(SH.sync_pool(lab, cls))
         for lab in labels for cls in (0, 1, 2))
check('...every label at every pace has at least five to take turns with (its own first), none twice', ok,
      [(cls, SH.sync_pool('Drop', cls)[:3]) for cls in (0, 1, 2)])
check('...a build of each pace starts with a build-up shot, a drop at the fast pace with Half-Bar Cuts',
      SH.sync_pool('Build', 0)[0] == 'M60-10' and SH.sync_pool('Build', 1)[0] == 'M120-9' and
      SH.sync_pool('Build', 2)[0] == 'M240-8' and SH.sync_pool('Drop', 2)[0] == 'M240-3')
free = sorted(c for c in SH.AUTO_ALL if not SH.shot(c).get('bpm'))
check('the old per-section lists (left to Shift-click and the + button) are mostly free moves Auto Shots no longer '
      'places: %d of %d' % (len(free), len(SH.AUTO_ALL)), len(free) > 20, free[:8])

# ====================================================================================== 2. laps of whole beats
check('shot_beats: the 192-frame shots run 8, 16, 32 beats of their own tempo, the ping-pong ones 30 and 45',
      [SH.shot_beats(c) for c in ('M60-3', 'M120-18', 'M240-3', 'M240-10', 'M240-23', 'O1')] ==
      [8.0, 16.0, 32.0, 30.0, 45.0, None])


class Native:
    def __init__(self, n):
        self.n = n

    def native_seconds(self):
        return self.n / 24.0


same = all(RT.auto_bars(Native(n), 240.0 / bpm, sp) == RT.auto_bars(Native(n), 240.0 / bpm, sp, beats=b)
           for n, b in ((192, 32.0), (192, 16.0), (192, 8.0), (96, 8.0)) for bpm in range(50, 261)
           for sp in (0.5, 1.0, 2.0))
check('the 4/4 music shots: the same Bars per Lap as before at every tempo from 50 to 260 BPM and every felt speed',
      same)
laps = {bpm: RT.auto_bars(Native(180), 240.0 / bpm, 1.0, beats=30.0) for bpm in (85, 120, 140, 174, 200)}
check('a 30-beat ping-pong shot: laps of 3.75, 7.5 bars (15, 30 song beats: every beat of its own on a song beat or '
      'an eighth), never the 4 or 8 that slid it off the beat', all(abs(v / 3.75 - round(v / 3.75)) < 1e-9 for v in
                                                                    laps.values()), laps)

for bpm in (120, 140, 174):
    G = grid_steady(bpm)
    pp = music_shot('M240-10', 180, 240.0, 2)            # a cut every half bar of its own: 15 set-ups
    N, fr, worst, gaps, _k = cuts_on(G, pp, 4.0, 28.0)
    check('M240-10 (180 frames, 30 beats) on 24 bars at %d BPM: %g bars a lap, every cut (%d) within half a frame of '
          'its beat, all the same number of beats apart %s' % (bpm, N, len(fr), gaps), worst <= 0.5 + 1e-6 and
          len(gaps) == 1 and len(fr) > 20, round(worst, 3))
    N_old = 4.0 if bpm < 160 else 8.0
    _N, fr2, worst2, gaps2, _k = cuts_on(G, pp, 4.0, 28.0, N=N_old)
    if bpm == 140:
        check('...(before: %g bars a lap at %d BPM, its cuts up to %.1f frames off the beat, %s beats apart)' % (
            N_old, bpm, worst2, gaps2), worst2 > 3.0 and len(gaps2) > 1)
pp270 = music_shot('M240-23', 270, 240.0, 2)
N, fr, worst, gaps, _k = cuts_on(grid_steady(150), pp270, 2.0, 30.0)
check('M240-23 (270 frames, 45 beats) at 150 BPM: %g bars a lap (a whole number of beats: every lap starts on a '
      'beat), every cut on a beat %s' % (N, gaps), worst <= 0.5 + 1e-6 and abs(4 * N - round(4 * N)) < 1e-9,
      round(worst, 3))

# ====================================================================================== 3. cuts on the nearest frame
cs = music_shot('M120-8', 192, 120.0, 1)                 # a cut on every beat of its own
for bpm in (128, 140, 155, 174, 87):
    G = grid_steady(bpm)
    N, fr, worst, gaps, keys = cuts_on(G, cs, 2.0, 18.0)
    late = []
    for c in fr:
        k = float(G.beats(G.time(c)))
        late.append(c - float(G.frame(G.time_at_beat(round(k * 4) / 4))))
    check('a cut on every beat at %d BPM (%d cuts): each on the frame nearest its beat (from %.2f to %+.2f frames), '
          'never a frame late' % (bpm, len(fr), min(late), max(late)), worst <= 0.5 + 1e-6 and
          min(late) >= -0.5 - 1e-6 and max(late) <= 0.5 + 1e-6)
G = grid_steady(128)                                     # 11.25 frames a beat: beats on quarter frames
N, fr, worst, gaps, keys = cuts_on(G, cs, 2.0, 6.0)
kd = {round(k[0], 3): k for k in keys}
c = fr[1]
check('at 128 BPM a beat at a quarter past a frame: the cut on that frame, its Constant key half a frame before it '
      'the ending set-up, a quarter frame before it the new one', kd[c - 0.5][2] and not kd[c - 0.25][2] and
      (c - 0.25) in kd, c)
off = {}
for q in (0.0, 0.25, 0.5, 0.75):                        # beats a quarter, a half, three quarters past a frame
    Gq = grid_steady(120, beat0=(10.0 + q) / 24.0)
    _N, frq, _w, _g, _k = cuts_on(Gq, cs, 2.0, 6.0)
    off[q] = sorted(set(round(c - float(Gq.frame(Gq.time_at_beat(round(float(Gq.beats(Gq.time(c))))))), 3)
                        for c in frq))
check('...a beat on a frame: that frame; a quarter past: that frame; three quarters: the next; exactly halfway: the '
      'later', off == {0.0: [0.0], 0.25: [-0.25], 0.5: [0.5], 0.75: [0.25]}, off)
# the new set-up's first keys before its moment: run backwards from its first samples, never the old set-up
rows_ok = True
for c in fr[1:6]:
    old = kd[c - 0.5][1]
    new = kd[c - 0.25][1]
    if abs(math.degrees(math.atan2(new[1], new[0]) - math.atan2(old[1], old[0]))) < 20.0:
        rows_ok = False
check('...each cut clean: the quarter-frame key before it is already the new set-up (40 degrees round), the key '
      'half a frame before still the old one', rows_ok)

GM = grid_map([(8, 120.0), (8, 150.0), (4, 97.0), (8, 171.0)])
N, fr, worst, gaps, _k = cuts_on(GM, cs, 4.0, 28.0)
check('a tempo map (120, 150, 97, 171): every cut (%d) within half a frame of its beat' % len(fr),
      worst <= 0.5 + 1e-6 and len(fr) > 40, round(worst, 3))
GR = grid_ramp(95.0, 185.0, 32)
N, fr, worst, gaps, _k = cuts_on(GR, cs, 2.0, 30.0)
check('a tempo ramp from 95 to 185 BPM: every cut (%d) within half a frame of its beat' % len(fr),
      worst <= 0.5 + 1e-6 and len(fr) > 40, round(worst, 3))
G30 = grid_steady(140, fps=30.0)
N, fr, worst, gaps, _k = cuts_on(G30, cs, 2.0, 18.0)
check('30 fps: every cut within half a frame of its beat', worst <= 0.5 + 1e-6, round(worst, 3))

print('RESULT pass %d fail %d' % (RES['pass'], RES['fail']))
