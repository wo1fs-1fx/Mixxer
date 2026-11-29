"""Plain-Python test (numpy only) of Machine Shots on the song's bars (shots/retime.py) and the beat lights
(shots/beatlights.py): bars per lap, loops going round, shots starting again on the downbeat, cuts inside a shot
(the frame before shows the ending set-up, the key between them Constant, a key a quarter frame after), tempo maps,
mirror, the move into the world, and every light pattern.

    python3 test_shots.py <src_dir>
"""
import math
import os
import sys

import numpy as np

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..', 'src')
sys.path.insert(0, os.path.abspath(SRC))
from mixxer import shots  # noqa: E402
from mixxer.shots import beatlights as BL  # noqa: E402
from mixxer.shots import retime as RT  # noqa: E402

RES = {'pass': 0, 'fail': 0}


def check(name, ok, *info):
    RES['pass' if ok else 'fail'] += 1
    print('PASS' if ok else 'FAIL', name, *info, flush=True)


STEPS = 8


def quat_z(deg):
    a = math.radians(deg) / 2
    return [math.cos(a), 0.0, 0.0, math.sin(a)]


def make_shot(code, n, fn, loop, cuts=()):
    """fn(t) -> (x, y, z, yaw deg, lens): rows every 1/8 frame from 1 to n + 1."""
    rows = []
    for k in range(n * STEPS + 1):
        t = 1.0 + k / STEPS
        x, y, z, yaw, lens = fn(t)
        rows.append([x, y, z] + quat_z(yaw) + [lens, 6.0, 0.0, 0.0, 0.0, 2.8])
    return dict(code=code, n=n, steps=STEPS, rows=rows, loop=loop, cuts=list(cuts), size=[2.76, 0.94, 1.42],
                radius=1.62, ortho=False, dof=False, sensor=36.0)


def orbit(t, n=90, r=6.0):
    a = math.radians(360.0 * (t - 1.0) / n)
    return (r * math.cos(a), r * math.sin(a), 1.2, math.degrees(a) + 90.0, 24.0)


def setups(t):
    """Three set-ups (frames 1-30, 31-60, 61-90): each drifts along x from its own start."""
    k = 0 if t < 31 else 1 if t < 61 else 2
    return (10.0 * k + 0.01 * (t - (1, 31, 61)[k]), 5.0, 1.0 + k, 30.0 * k, 24.0 + 10 * k)


# ====================================================================================== library
L = shots.library()
check('the bundled library has all 369 shots in 10 categories', len(L['shots']) == 369 and
      len(L['categories']) == 10, len(L['shots']))
check('music shots know their tempo (M120-16: 120, M240-9: 240, C15-10 from its description: 120)',
      shots.shot('M120-16')['bpm'] == 120 and shots.shot('M240-9')['bpm'] == 240 and
      shots.shot('C15-10')['bpm'] == 120)
check('every Auto Shots pick is in the library', all(shots.shot(c) for v in shots.AUTO.values() for c in v))
check('previews for every shot', all(os.path.exists(os.path.join(shots.PREVIEWS, s['code'] + '.jpg'))
                                     for s in L['shots']))

# ====================================================================================== bars per lap
loop = RT.Shot(make_shot('O1', 90, orbit, True))
G128 = RT.Grid(bpm=128.0, bpb=4, fps=24.0, start_frame=1)
bar128 = G128.bar_seconds(0, 4)
check('a bar at 128 BPM is 1.875 s', abs(bar128 - 1.875) < 1e-9, bar128)
check('Auto: a 90-frame shot is two bars at 128 BPM (exactly its own speed)',
      RT.auto_bars(loop, bar128) == 2.0 and abs(RT.speed_of(loop, 2.0, bar128) - 1.0) < 1e-9)
for bpm, want in ((90, 1.0), (174, 2.0), (60, 1.0), (200, 4.0), (240, 4.0)):
    G = RT.Grid(bpm=bpm, bpb=4)
    N = RT.auto_bars(loop, G.bar_seconds(0, 4))
    check('Auto at %d BPM: %g bar(s), %.2fx the shot\'s speed' % (bpm, N, RT.speed_of(loop, N, G.bar_seconds(0, 4))),
          N == want and 0.66 < RT.speed_of(loop, N, G.bar_seconds(0, 4)) < 1.5)
m120 = RT.Shot(make_shot('M120-16', 192, lambda t: orbit(t, 192), False))
for bpm, want in ((120, 4.0), (128, 4.0), (100, 4.0), (174, 8.0), (87, 4.0), (80, 2.0)):
    N = RT.auto_bars(m120, RT.Grid(bpm=bpm, bpb=4).bar_seconds(0, 4))
    check('a 120 BPM music cut (four bars) at %d BPM: %g bars' % (bpm, N), N == want)

# ====================================================================================== a loop going round
F0, F1 = 1, 1 + 45 * 8 - 1                       # eight bars at 128 BPM from bar 1
sec = RT.Section(loop, F0, F1, 0.0, 2.0)
keys, segs = RT.section_keys(G128, sec)
tk = np.asarray([k[0] for k in keys])
rows = np.asarray([k[1] for k in keys])
check('keys on every half frame, a quarter frame before the start, half a frame past the end',
      tk[0] == F0 - 0.25 and tk[-1] == F1 + 0.5 and np.allclose(np.diff(tk[1:]), 0.5), len(keys))
az = np.degrees(np.arctan2(rows[:, 1], rows[:, 0]))
expect = (360.0 * ((tk - 1.0) / 24.0 / 1.875) / 2.0 + 180.0) % 360.0 - 180.0
err = np.abs(((az - expect) + 180.0) % 360.0 - 180.0)
check('the turntable goes round once every two bars, linear in the bars (worst %.4f deg)' % err.max(),
      err.max() < 0.05)
check('a loop never cuts: no Constant key until the section\'s end', not any(k[2] for k in keys[:-1]) and
      keys[-1][2])
check('one lap is 90 song frames at 128 BPM: frame 91 is frame 1', np.allclose(rows[tk == 91][0][:3],
                                                                              rows[tk == 1][0][:3], atol=1e-6))

# ====================================================================================== cuts
cutshot = RT.Shot(make_shot('A16', 90, setups, False, cuts=[30.9999, 60.9999]))
check('cut times snap to the frame the next set-up starts on (31, 61)', list(cutshot.cuts) == [31.0, 61.0])
p = cutshot.pose(np.array([30.5, 30.99, 31.0, 31.2]))
check('inside a shot: up to the cut the ending set-up, from it the new one (never a blend of the two)',
      p[0][0] < 1.0 and p[1][0] < 1.0 and abs(p[2][0] - 10.0) < 1e-9 and abs(p[3][0] - 10.002) < 1e-6,
      [round(x, 4) for x in p[:, 0]])
pe = cutshot.pose(np.array([30.95]), setup=np.array([1]))
check('a set-up run backwards a little before it starts (the blur before a cut)', abs(pe[0][0] - 9.9995) < 1e-6,
      pe[0][0])
ph = cutshot.pose(np.array([31.4]), setup=np.array([0]))
check('a set-up past its end holds its last moment', abs(ph[0][0] - cutshot.pose(np.array([30.875]))[0][0]) < 1e-9)
sec2 = RT.Section(cutshot, 1, 180, 0.0, 2.0)     # 2 bars a lap at 128 BPM: shot frames = song frames
keys2, segs2 = RT.section_keys(G128, sec2)
k2 = {round(k[0], 2): k for k in keys2}
check('song cut at frame 31: the key half a frame before is Constant and still the ending set-up',
      k2[30.5][2] and k2[30.5][1][0] < 1.0 and not k2[30.0][2])
check('... a key a quarter frame before the new set-up\'s first frame, already the new set-up',
      30.75 in k2 and abs(k2[30.75][1][0] - 9.9975) < 1e-6 and abs(k2[31.0][1][0] - 10.0) < 1e-9)
check('the shot starts again on the downbeat two bars later (frame 91): a cut, the start set-up again',
      k2[90.5][2] and k2[90.5][1][0] > 20.0 and abs(k2[91.0][1][0] - 0.0) < 1e-9 and 90.75 in k2)
Gs = RT.Grid(bpm=96.0, bpb=4)                    # slower: 90 shot frames over 2 bars of 2.5 s = 120 song frames
sec3 = RT.Section(cutshot, 1, 240, 0.0, 2.0)
k3 = {round(k[0], 2): k for k in RT.section_keys(Gs, sec3)[0]}
cut_song = 1 + 30.0 * 120.0 / 90.0               # shot frame 31 at song frame 41
check('slower tempo: the cut moves to song frame %g, the frame before still the ending set-up' % cut_song,
      k3[40.5][2] and k3[40.5][1][0] < 1.0 and abs(k3[41.0][1][0] - 10.0) < 1e-6)

# ====================================================================================== tempo map
bt = []
t = 0.0
for i in range(64):                               # 8 bars of 4 at 120, then 8 bars of 7 at 160 (7/8)
    bt.append(t)
    t += 0.5 if i < 32 else 60.0 / 160.0
for i in range(56):
    bt.append(t)
    t += 60.0 / 160.0
bt = np.asarray(bt[:120])
pos = np.concatenate([np.arange(32) / 4.0, 8.0 + np.arange(88) / 7.0])
GM = RT.Grid(bt=bt, pos=pos, b0=0, fps=24.0, start_frame=1)
F_bar9 = GM.frame(GM.time_at_bar(8.0))
sec4 = RT.Section(cutshot, int(round(F_bar9)), int(round(GM.frame(GM.time_at_bar(16.0)))) - 1, 8.0, 1.0)
k4, s4 = RT.section_keys(GM, sec4)
cuts4 = [k[0] for k in k4 if k[2]]
lines = [float(GM.frame(GM.time_at_bar(8.0 + j))) for j in range(1, 8)]
near = all(any(abs((c + 0.5) - math.ceil(l - 1e-6)) < 1e-6 for c in cuts4) for l in lines)
check('a tempo map\'s 7/8 bars: the shot starts again on every bar line (one bar a lap)', near,
      [round(l, 2) for l in lines[:3]], cuts4[:6])

# ====================================================================================== into the world
r = rows[:1].copy()
w = RT.to_world(r, (10.0, 0.0, -1.6), math.radians(90.0), 2.0)
check('into the world: turned to the subject\'s front, scaled to its size, on its floor centre',
      np.allclose(w[0][:3], (10.0 + 2.0 * -r[0][1], 2.0 * r[0][0], -1.6 + 2.0 * r[0][2]), atol=1e-9))
wm = RT.to_world(rows[100:101], (0, 0, 0), 0.0, 1.0, mirror=True)
check('mirror: the same move the other way round', np.isclose(wm[0][1], -rows[100][1]) and
      np.isclose(RT.azimuth(wm)[0], -RT.azimuth(rows[100:101])[0]))
wf = RT.to_world(np.asarray([[0.0, -3.0, 0.0] + quat_z(0) + [24, 6, 0, 0, 0, 2.8]]), (0, 0, -1.6), 0.0, 1.0,
                 floor=-1.48)
check('never below the floor', wf[0][2] == -1.48)
wd = RT.to_world(np.asarray([[4.0, 0.0, 1.0] + quat_z(0) + [24, 6, 0, 0, 3.0, 2.8]]), (0, 0, 0), 0.0, 1.0,
                 distance=2.0, aim_z=1.0)
check('Distance 2: twice as far from the aim point, focus too', np.allclose(wd[0][:3], (8.0, 0.0, 1.0)) and
      wd[0][11] == 6.0)
q = RT.continuous(np.asarray([[1, 0, 0, 0], [-1, 0, 0, 0.01], [0.99, 0, 0, 0.02]], dtype=float))
check('quaternions stay on one side (no spins through 360)', all(np.dot(q[i], q[i - 1]) > 0 for i in (1, 2)))

# ====================================================================================== beat lights
ring = BL.ring_layout((2.756, 0.936, 1.42))
check('the ring: 16 panels above the subject, outside its footprint', len(ring['pos']) == 16 and
      all(abs(p[0]) > 1.378 or abs(p[1]) > 0.468 for p in ring['pos']) and all(p[2] > 1.42 for p in ring['pos']))
big = BL.ring_layout((11.0, 3.7, 5.7))
check('a bigger subject: the ring scales up, its panels stronger', abs(big['pos'][0][1]) > abs(ring['pos'][0][1]) * 2.5 and
      big['E'] > ring['E'] * 10)
tubes = BL.tube_layout((2.756, 0.936, 1.42))
check('the tubes: four rows, carriers spread over them', len(tubes['pos']) % 4 == 0 and
      len(tubes['carriers']) >= len(tubes['pos']) // 4)
frames = np.arange(1, 97)
beats = [(1.0 + 12.0 * k, k % 4 == 0) for k in range(8)]          # 120 BPM: a beat every 12 frames
bars = [f for f, d in beats if d]
ev = BL.grid_events(beats, bars, 'BEAT')
fl = BL.levels('FLASH', frames, ev, 12.0, ang=ring['ang'])
check('Ring Flash: every panel full on the downbeat, 0.6 on the other beats, gone before the next',
      np.allclose(fl[:, 0], 1.0) and np.allclose(fl[:, 12], 0.6) and fl[0, 11] < 0.07)
fin = BL.finish(BL.levels('FLASH', frames, BL.grid_events(beats, bars, 'BAR'), 12.0, ang=ring['ang']), 'FLASH')
check('between hits every 4th light stays on low (15 % of the ring in all), the others exactly off',
      abs(fin[0, 30] - 0.6) < 1e-9 and fin[1, 30] == 0.0 and fin[2, 30] == 0.0 and fin[1, 0] == 1.0,
      round(fin[0, 30], 3))
st = BL.levels('STROBE', frames, ev, 12.0, ang=ring['ang'])
check('Strobe: one frame at full on each hit, black in between', st[0, 0] == 1.0 and st[0, 1] == 0.0 and
      st[0, 12] == 1.0 and st[0, 13] == 0.0)
ha = BL.levels('HALO', frames, ev, 12.0, ang=ring['ang'], cam_az=np.zeros(len(frames)))
lit = int(np.argmax(ha[:, 0]))
check('Halo: the panel behind the subject, opposite the camera (camera in front -> the back panel)',
      abs(abs(ring['ang'][lit]) - 180.0) < 12.0, ring['ang'][lit])
ch = BL.levels('CHASE', frames, ev, 12.0, ang=ring['ang'], cam_az=np.linspace(0, 90, len(frames)))
order = [int(np.argmax(ch[:, int(b - 1) + 4])) for b, w in ev[:4]]
steps_ = [((order[i + 1] - order[i]) % 16) for i in range(3)]
check('Chase: one panel a hit, stepping round against the camera (camera going left -> chase going right)',
      steps_ == [15, 15, 15], order)
sd = BL.levels('SIDES', frames, ev, 12.0, ang=ring['ang'], cam_az=np.zeros(len(frames)))
l0 = [ring['ang'][i] for i in range(16) if sd[i, 0] > 0.9]
l1 = [ring['ang'][i] for i in range(16) if sd[i, 12] > 0.5]
check('Ping-Pong: screen left on one hit, screen right on the next (camera in front: right = -90, left = +90)',
      all(a < 0 for a in l0) and all(a > 0 for a in l1), l0[:2], l1[:2])
kicks = [(1.0, 1.0), (25.0, 1.0)]
snares = [(13.0, 1.0), (37.0, 1.0)]
dr = BL.levels('DRUMS', frames, kicks, 12.0, ang=ring['ang'], cam_az=np.zeros(len(frames)), second=snares,
               hats=[(7.0, 0.25)])
kick_side = [ring['ang'][i] for i in range(16) if dr[i, 0] > 0.9]
snare_side = [ring['ang'][i] for i in range(16) if dr[i, 12] > 0.9]
check('Kick & Snare: the kick from the camera\'s side, the snare from the far side, hats a low tick on all',
      all(abs(a) <= 62.5 for a in kick_side) and all(abs(a) >= 129.0 for a in snare_side) and
      np.all(dr[:, 6] >= 0.25 - 1e-9))
tu = BL.levels('TUBES', frames, ev, 12.0, n=len(tubes['pos']))
check('Tubes: all of them flicker on with the downbeat, about a third on the other beats',
      np.all(tu[:, 4] == 1.0) and 0.1 < np.mean(tu[:, 16] > 0.9) < 0.7, round(float(np.mean(tu[:, 16] > 0.9)), 2))
check('the flicker starts like a fluorescent tube (on, off, on, off, on)', list(tu[0, 0:5]) == BL.FLICK)
lv = BL.levels('FLASH', frames, ev, 12.0, ang=ring['ang'], level=np.linspace(0, 1, len(frames)))
check('a level trigger: the lights breathe with the channel', np.allclose(lv[3], np.linspace(0, 1, len(frames))))
half = BL.grid_events(beats, bars, 'HALF')
check('triggers: half beats add the eighths, bars only the downbeats, 2 bars every other one',
      len(half) == 15 and len(BL.grid_events(beats, bars, 'BAR')) == 2 and
      len(BL.grid_events(beats, bars, 'BAR2')) == 1)

# ====================================================================================== Drum Cam
from mixxer.shots import drumcam as DC  # noqa: E402

check('every Drum Cam shot is in the library, with a perspective lens',
      all(shots.shot(c) and shots.shot(c)['cat'] != 'FLAT' for c in DC.all_codes()),
      [c for c in DC.all_codes() if not shots.shot(c)])
G = RT.Grid(bpm=128.0, bpb=4, fps=24.0, start_frame=1)
BAR = 1.875
loud = [b for b in range(32) if not 16 <= b < 24]                # bars 17-24 (16..23): a breakdown, no drums


def at(b, beat=0.0):
    return (b + beat / 4.0) * BAR


kick = [(at(b, q), 1.0 if q == 0 else 0.8) for b in loud for q in (0, 2)]
snare = [(at(b, q), 0.9) for b in loud for q in (1, 3)]
hats = [(at(b, q / 2.0), 0.5) for b in loud if b < 24 for q in range(8)] + \
    [(at(b, q / 4.0), 0.5) for b in loud if b >= 24 for q in range(16)]
toms = [(at(11, 3) + 0.1 * j, 0.8) for j in range(4)]                  # a fill into bar 13 (12)
cym = [(at(24), 1.0), (at(28), 1.0)]                                   # crashes on bars 25 and 29
lt = np.arange(0, 32 * BAR, 1 / 24.0)
lvv = np.where((lt >= 16 * BAR) & (lt < 24 * BAR), 0.0, np.where(lt >= 24 * BAR, 1.0, 0.8))
D = DC.Drums({k: ([t for t, _ in v], [w for _, w in v]) for k, v in
              (('kick', kick), ('snare', snare), ('hats', hats), ('toms', toms), ('cymbals', cym))}, lt, lvv)
SECS = [dict(start=at(a), end=at(b), index=i, preset='KICK') for i, (a, b) in enumerate(((0, 8), (8, 16), (16, 24),
                                                                                        (24, 32)))]


def cuts(preset, every):
    secs = [dict(s, preset=preset) for s in SECS]
    return DC.place(secs, G, D, every if callable(every) else (lambda t: every), q=4)


def bars_of(cl):
    return [round(float(G.bars(c['start'])), 3) for c in cl]


c1 = cuts('KICK', 1)
want1 = [float(b) for b in range(16)] + [16.0] + [float(b) for b in range(24, 32)]
check('Kick Cuts, Change Every 1 bar: a cut on every bar line with a kick; the breakdown holds one shot',
      bars_of(c1) == want1, bars_of(c1))
br = [c for c in c1 if c['index'] == 2]
check('... the breakdown (no drums) is one shot, from its first bar line to the next section',
      len(br) == 1 and abs(br[0]['end'] - at(24)) < 1e-9 and br[0]['kind'] == 'section')
check('... the cuts are on the bar lines (kicks on the 1), each clip ends where the next starts',
      all(abs(c['end'] - n['start']) < 1e-9 for c, n in zip(c1, c1[1:])) and
      all(abs(float(G.bars(c['start'])) - round(float(G.bars(c['start'])))) < 1e-6 for c in c1))
c4 = cuts('KICK', 4)
check('Change Every 4 bars: the cuts on a 4-bar grid from each section\'s start (none in the breakdown)',
      bars_of(c4) == [0.0, 4.0, 8.0, 12.0, 16.0, 24.0, 28.0], bars_of(c4))
cs = cuts('KICK', DC.SECTION)
check('Change Every Section: one shot per section', bars_of(cs) == [0.0, 8.0, 16.0, 24.0], bars_of(cs))
cw = cuts('KICK', DC.SONG)
check('Change Every Whole Song: one shot for the whole run of sections', len(cw) == 1 and
      abs(cw[0]['end'] - at(32)) < 1e-9)
ck = cuts('KICK', lambda t: 8 if t < at(16) else 1)
check('keyed Change Every: every 8 bars, then from bar 17 every bar (the breakdown still holds)',
      bars_of(ck) == [0.0, 8.0, 16.0] + [float(b) for b in range(24, 32)], bars_of(ck))
cn = cuts('SNARE', 1)
snare_t = np.asarray([t for t, _ in snare])
ok_sn = [c for c in cn if c['kind'] == 'snare']
check('Snare Snaps: the cuts land on snare hits (on their beat), not on the bar lines',
      len(ok_sn) >= 20 and all(np.min(np.abs(snare_t - c['start'])) < 1e-6 for c in ok_sn) and
      all(abs(float(G.bars(c['start'])) % 1.0) > 0.1 for c in ok_sn), len(ok_sn))
cf = cuts('FILLS', 4)
kinds = [(round(float(G.bars(c['start'])), 2), c['kind']) for c in cf]
check('Fills & Crashes: a cut where the fill ends (bar 13) and on the crash (bar 29), the sections\' starts',
      kinds == [(0.0, 'section'), (8.0, 'section'), (12.0, 'fill'), (16.0, 'section'), (24.0, 'section'),
                (28.0, 'crash')], kinds)
cb = cuts('BUSY', 4)
per = [sum(1 for c in cb if c['index'] == i) for i in range(4)]
check('Busier = Faster: every 4 bars while the drums are steady, every bar once the hats double (bars 26-32)',
      per == [2, 2, 1, 7] and bars_of([c for c in cb if c['index'] == 3]) == [24.0] + [float(b) for b in
                                                                                     range(26, 32)], per)
ch = DC.choose(c1, D)
check('shots for the cuts: never the same twice in a row, every other one mirrored',
      all(a['code'] != b['code'] for a, b in zip(ch, ch[1:])) and all(c['mirror'] == bool(i % 2)
                                                                      for i, c in enumerate(ch)))
tiers = {c['index']: c['tier'] for c in ch}
check('... calm shots for the breakdown, hard ones where the drums play loudest',
      tiers[2] == 'low' and tiers[3] == 'high' and tiers[0] == 'high', tiers)
check('... the same song always gets the same cut', [c['code'] for c in DC.choose(c1, D)] == [c['code'] for c in ch])
check('lap of a cut: the shot\'s own speed (90 frames = 2 bars at 128 BPM); Whole Move: the cut\'s length',
      DC.lap_bars(3.75, 1.0, BAR) == 2.0 and DC.lap_bars(3.75, 1.0, BAR, fit=True) == 1.0 and
      DC.lap_bars(3.75, 16.0, BAR, fit=True) == 2.0)
check('Change Every keys: a value from a keyframe means its setting', DC.nearest_every(3.9) == 4 and
      DC.nearest_every(199.0) == DC.SONG and DC.fmt_every(DC.SECTION) == 'Section')
print('RESULT pass %d fail %d' % (RES['pass'], RES['fail']))
