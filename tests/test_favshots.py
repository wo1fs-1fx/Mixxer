"""Plain-Python test (numpy only) of the favourite shots and Auto Shots by pace (shots/__init__.py, shots/retime.py):
the timing math of the seven favourites at 90, 140 and 174 BPM (Bars per Lap Auto, on the beat: every cut lands on a
beat of the song, through a tempo change and a 3/4 bar too, and at the felt tempo's octave in half and double time),
the section-to-shot rules (a stretch's pace by its intensity, its label and its felt tempo; each shot's pace; the
favourites' pools with Prefer / Only; taking turns; where the tempo really changes; a stretch every 8 bars; Auto
Shots keeping clear of your own cameras), the favourites file (MX_FAV_FILE: never yours) and the Halo / Tubes
lights that come with the hidden-light shots.

    python3 test_favshots.py [src_dir]

Prints the timing table (README: 'Auto Shots by pace').
"""
import json
import math
import os
import sys
import tempfile

import numpy as np

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src')
sys.path.insert(0, os.path.abspath(SRC))
TMP = tempfile.mkdtemp(prefix='mx_favs_')
os.environ['MX_FAV_FILE'] = os.path.join(TMP, 'favourite_shots.json')     # never the user's own file
from mixxer import shots as SH  # noqa: E402
from mixxer.engine import tempomap  # noqa: E402
from mixxer.shots import beatlights as BL  # noqa: E402
from mixxer.shots import retime as RT  # noqa: E402

RES = {'pass': 0, 'fail': 0}


def check(name, ok, *info):
    RES['pass' if ok else 'fail'] += 1
    print('PASS' if ok else 'FAIL', name, *info, flush=True)


FAVS = ('M240-37', 'M120-19', 'M120-18', 'M240-3', 'M240-4', 'M60-3', 'M60-2')
# the favourites as the sampler recorded them (Machine Shots kit 2026-10-15.1): 192 frames, their cuts (frames),
# loops; the rows (the camera) don't matter for the timing
SAMPLED = {'M240-37': (False, [25 + 12 * k for k in range(14)]),
           'M120-19': (True, []),
           'M120-18': (False, [13 + 12 * k for k in range(15)]),
           'M240-3': (False, [13 + 12 * k for k in range(15)]),
           'M240-4': (True, []),
           'M60-3': (False, [25 + 24 * k for k in range(7)]),
           'M60-2': (False, [49, 97, 145])}


def shot_of(code):
    loop, cuts = SAMPLED[code]
    n, steps = 192, 8
    rows = np.zeros((n * steps + 1, 13))
    rows[:, 3] = 1.0                                    # a unit quaternion
    rows[:, 0] = np.arange(len(rows))                   # x moves (not used)
    return RT.Shot({'code': code, 'n': n, 'steps': steps, 'rows': rows.tolist(), 'loop': loop,
                    'cuts': [c - 0.0001 for c in cuts]}, bpm=SH.shot(code)['bpm'])


def grid_of(parts, t0=0.5, fps=24.0):
    """parts: [(bars, bpm, beats a bar)] -> RT.Grid (bar 1 at t0) and the beat times."""
    bt, downs, t = [], [], t0
    for bars, bpm, num in parts:
        for _ in range(bars):
            downs.append(len(bt))
            for _k in range(num):
                bt.append(t)
                t += 60.0 / bpm
    for _k in range(8):                                 # a little more song
        bt.append(t)
        t += 60.0 / parts[-1][1]
    bt = np.asarray(bt)
    pos = tempomap.bar_positions(len(bt), downs, 0)
    return RT.Grid(bt=bt, pos=pos, b0=0, fps=fps, start_frame=1, bpm=parts[0][1], bpb=parts[0][2],
                   beat0_time=t0), bt


def cut_beats(G, shot, B0, B1, factor=1.0, N=None):
    """The song beats (counts from bar 1) where the shot's set-ups change on a camera from bar B0 to B1, on the beat
    (Bars per Lap Auto at the felt tempo's octave `factor`) -> (N, [beat counts], all on a beat?)."""
    F0 = int(math.ceil(float(G.frame(G.time_at_bar(B0))) - 1e-9))
    F1 = int(math.ceil(float(G.frame(G.time_at_bar(B1))) - 1e-9)) - 1
    bar_s = G.bar_seconds(B0, min(B1 - B0, 8))
    N = N or RT.auto_bars(shot, bar_s, factor)
    sec = RT.Section(shot, F0, F1, B0, N, beats=True)
    _keys, segs = RT.section_keys(G, sec)
    F = np.arange(F0, F1 + 1)
    out, ok = [], True
    for i in range(1, len(segs)):
        if segs[i] != segs[i - 1] and RT.is_cut(shot, segs[i - 1], segs[i]):
            # the beat this cut is on: within half a frame of it (v21: a cut lands on the frame nearest its beat)
            kb = int(round(float(G.beats(G.time(F[i])))))
            ka = float(G.beats(G.time(F[i] - 0.5)))
            kz = float(G.beats(G.time(F[i] + 0.5)))
            ok = ok and ka - 1e-6 <= kb <= kz + 1e-6 and kb >= 0
            out.append(kb)
    return N, out, ok


def steps_of(ks):
    return sorted(set(int(round(b - a)) for a, b in zip(ks[:-1], ks[1:])))


def regular(ks, want):
    """Cuts every `want` beats (a shot's first set-up may hold for longer: a multiple of it)."""
    d = [int(round(b - a)) for a, b in zip(ks[:-1], ks[1:])]
    return bool(d) and all(x % want == 0 for x in d) and max(set(d), key=d.count) == want


# ====================================================================================== 1. the timing table
print('\nTiming of the favourites, on the beat (Bars per Lap Auto at the felt tempo):')
print('%-8s %-24s %6s %6s %6s   %s' % ('shot', 'name', 'BPM', 'bars', 'speed', 'cuts land'))
EXPECT_N = {90: 4.0, 140: 4.0, 174: 8.0}
CUT_EVERY = {'M240-37': 12, 'M120-18': 12, 'M240-3': 12, 'M60-3': 24, 'M60-2': 48}   # frames between its cuts
WORDS = {1: 'on every beat', 2: 'every half bar (2 beats)', 4: 'every bar', 8: 'every 2 bars'}
table = []
for code in FAVS:
    sh = shot_of(code)
    for bpm in (90, 140, 174):
        G, _bt = grid_of([(24, bpm, 4)])
        N, ks, ok = cut_beats(G, sh, 4.0, 20.0)
        sp = RT.speed_of(sh, N, G.bar_seconds(4.0, 8))
        if code in CUT_EVERY:
            want = CUT_EVERY[code] * N / 48.0             # 48 / N shot frames a song beat
            st = steps_of(ks)
            good = ok and N == EXPECT_N[bpm] and regular(ks, int(want))
            land = WORDS.get(int(want), 'every %g beats' % want)
            check('%s at %d BPM: %g bars a lap, every cut on a beat of the song, %s' % (code, bpm, N, land), good,
                  N, st, ks[:6])
        else:
            land = 'loops (%s a lap)' % ('16 beats' if N == 4 else '%d beats' % (4 * N))
            check('%s at %d BPM (a loop): %g bars a lap, no cuts' % (code, bpm, N), N == EXPECT_N[bpm] and not ks,
                  N, ks[:4])
        table.append((code, bpm, N, sp, land))
        print('%-8s %-24s %6d %6g %5.2fx   %s' % (code, SH.shot(code)['title'][:24], bpm, N, sp, land))

# the beat count is the design's: a 240 shot's own beats on the song's beats at 174 (N 8: 6 shot frames a beat)
sh = shot_of('M240-37')
G, _bt = grid_of([(24, 174, 4)])
N, ks, ok = cut_beats(G, sh, 0.0, 16.0)
check('a 240 BPM shot at 174: one of its beats per beat of the song (its half bars on the song\'s half bars)',
      N == 8.0 and ok and regular(ks, 2) and all(k % 2 == 0 for k in ks), ks[:5])

# ------------------------------------------------------------------------------------ through a tempo change
G, bt = grid_of([(8, 140, 4), (8, 174, 4)])
for code, want in (('M240-37', 1), ('M120-18', 1), ('M60-3', 2)):
    N, ks, ok = cut_beats(G, shot_of(code), 4.0, 12.0)
    before, after = [k for k in ks if k <= 32], [k for k in ks if k >= 32]
    check('%s from 140 into 174 BPM (bars 5-12, the change at bar 9): every cut on a beat, as many beats apart '
          'after the change as before' % code, ok and regular(before, want) and regular(after, want), N, ks)

# ------------------------------------------------------------------------------------ a 3/4 bar in a tempo map
G, bt = grid_of([(4, 120, 4), (1, 120, 3), (7, 120, 4)])
for code in ('M240-3', 'M120-18'):
    N, ks, ok = cut_beats(G, shot_of(code), 2.0, 10.0)
    check('%s over a 3/4 bar: every cut on a beat, the same number of beats apart (counted in beats, not bars)'
          % code, ok and steps_of(ks) == [1] and 16 in ks and 17 in ks and 18 in ks, N, ks)
    # counted in bars (a shot that isn't on the beat) the 3/4 bar squeezes them off the beats
sec_b = RT.Section(shot_of('M120-18'), 1, 2000, 2.0, 4.0, beats=False)
ub = sec_b.u(G, np.asarray([G.frame(G.time_at_beat(k)) for k in (16.0, 17.0, 18.0, 19.0)]))
check('(counted in bars instead, the shot\'s beats would slip off the song\'s in the 3/4 bar: why music shots go '
      'on the beat)', not np.allclose((ub * 16.0) % 1.0, 0.0, atol=1e-3), (ub * 16.0).round(3).tolist())

# ------------------------------------------------------------------------------------ the felt tempo's octave
sh = shot_of('M120-18')
G, _bt = grid_of([(24, 174, 4)])
n1 = RT.auto_bars(sh, G.bar_seconds(0.0, 8), 1.0)
nh = RT.auto_bars(sh, G.bar_seconds(0.0, 8), 0.5)
nd = RT.auto_bars(sh, G.bar_seconds(0.0, 8), 2.0)
check('felt in half time the laps take twice the bars, in double time half (%g, %g, %g bars)' % (nh, n1, nd),
      nh == 2 * n1 and nd == n1 / 2)
for f in (0.5, 2.0):
    N, ks, ok = cut_beats(G, sh, 4.0, 20.0, factor=f)
    check('...and the cuts still land on the song\'s beats (felt x%g: %g bars a lap)' % (f, N), ok and ks, ks[:5])
check('the octave only: a blast felt at its tracked tempo (x1) keeps the laps of the tempo, intensity doesn\'t '
      'stretch a music shot off the beat', RT.auto_bars(sh, G.bar_seconds(0.0, 8), 1.0) == 8.0)

# ====================================================================================== 2. section-to-shot rules
check('design bars: a 240 shot is 8 bars of its tempo, 120 four, 60 two',
      [SH.design_bars(c) for c in ('M240-37', 'M120-18', 'M60-3')] == [8.0, 4.0, 2.0])
check('each favourite\'s pace from its tempo: 60 calm, 120 medium, 240 fast',
      [SH.shot_class(c) for c in FAVS] == [2, 1, 1, 2, 2, 0, 0], [SH.shot_class(c) for c in FAVS])
check('a shot cut to no tempo: its pace from how frantic Auto Shots rates it',
      SH.shot_class('O1') == {'low': 0, 'mid': 1, 'high': 2}.get(SH.AUTO_TIER.get('O1', 'mid'), 1))
cases = [(('Intro', None, 1.0), 0), (('Break', None, 1.0), 0), (('Verse', None, 1.0), 1), (('Main', None, 1.0), 1),
         (('Drop', None, 1.0), 2), (('Build', None, 1.0), 2),
         (('Verse', 0.2, 1.0), 0), (('Verse', 0.5, 1.0), 1), (('Intro', 0.8, 1.0), 2), (('Drop', 0.1, 1.0), 1),
         (('Verse', 0.5, 0.5), 0), (('Verse', 0.5, 2.0), 2), (('Drop', 0.9, 2.0), 2), (('Intro', 0.1, 0.5), 0)]
bad = [(a, want, SH.pace_class(*a)) for a, want in cases if SH.pace_class(*a) != want]
check('a stretch\'s pace: its intensity when measured (calm under 0.36, fast from 0.66, a drop never calm), else '
      'its label; felt half time a step calmer, double time a step faster', not bad, bad)
favs = list(FAVS)
pools = [SH.pace_pool(c, favs) for c in (0, 1, 2)]
check('favourites by pace: calm M60-3, M60-2; medium M120-19, M120-18; fast M240-37, M240-3, M240-4',
      pools == [['M60-3', 'M60-2'], ['M120-19', 'M120-18'], ['M240-37', 'M240-3', 'M240-4']], pools)
few = ['M240-37', 'M240-3']
check('Prefer my favourites, none of that pace: the usual shots', SH.pace_pool(0, few, fallback=['O1']) == ['O1'])
check('Only use favourites, none of that pace: the nearest pace\'s favourites',
      SH.pace_pool(0, ['M120-18', 'M240-3'], only=True) == ['M120-18'] and SH.pace_pool(0, few, only=True) == few)
check('neither option: the usual shots', SH.pace_pool(2, favs, prefer=False, only=False, fallback=['A9']) == ['A9'])
check('a favourite that isn\'t in the library is left out', SH.pace_pool(1, ['M120-18', 'NOPE-1']) == ['M120-18'])
# a song's stretches: taking turns, never the same shot twice in a row
seq = ['Intro', 'Verse', 'Verse', 'Drop', 'Drop', 'Drop', 'Break', 'Drop', 'Drop', 'Outro', 'Outro']
used, prev, picks = {}, '', []
for lab in seq:
    c = SH.pace_class(lab)
    pool = SH.pace_pool(c, favs)
    k = used.get(c, 0)
    code = SH.take_turn(pool, k, avoid={prev})
    used[c] = k + 1
    picks.append(code)
    prev = code
check('Auto Shots take turns: neighbours always differ, each pace\'s favourites all used (%s)' % ' '.join(picks),
      all(a != b for a, b in zip(picks[:-1], picks[1:])) and
      {'M240-37', 'M240-3', 'M240-4'} <= set(picks) and {'M60-3', 'M60-2'} <= set(picks))
check('a pool of one: that shot (nothing else to take)', SH.take_turn(['M60-3'], 5, avoid={'M60-3'}) == 'M60-3')

# ------------------------------------------------------------------------------------ the stretches
check('where the tempo really changes: 140 -> 174 at bar 17', SH.tempo_changes([(0, 140.0), (16, 174.0)]) == [16.0])
check('...a wobble under 8 % is no change', SH.tempo_changes([(0, 140.0), (8, 143.0), (16, 141.0)]) == [])
check('...a part under 4 bars joins the neighbour nearest in tempo (100 joins 140: the change is at 174\'s start)',
      SH.tempo_changes([(0, 140.0), (16, 100.0), (18, 174.0)]) == [18.0], SH.tempo_changes([(0, 140.0), (16, 100.0),
                                                                                             (18, 174.0)]))
check('...steady: nothing', SH.tempo_changes([(0, 128.0)]) == [])
sp = SH.split_parts([(0.0, 20.0, 'A'), (20.0, 38.0, 'B')], every=8.0)
check('a new camera every 8 bars of a section, a piece under 4 bars at the end joins the one before',
      [(a, e) for a, e, _ in sp] == [(0, 8), (8, 16), (16, 20), (20, 28), (28, 38)], sp)
sp = SH.split_parts([(0.0, 20.0, 'A')], cuts=[10.0], every=8.0)
check('...counted again from a tempo change', [(a, e) for a, e, _ in sp] == [(0, 10), (10, 20)], sp)
check('...Every Section: one per section', SH.split_parts([(0.0, 20.0, 'A')], every=0) == [(0.0, 20.0, 'A')])
parts = [(0.0, 8.0, 'a'), (8.0, 16.0, 'b'), (16.0, 24.0, 'c')]
r1 = SH.around_yours(parts, [(6.0, 12.0)])
r2 = SH.around_yours(parts, [(6.0, 20.0)])
r3 = SH.around_yours(parts, [(8.0, 16.0)])
r4 = SH.around_yours(parts, [(0.0, 4.0), (10.0, 30.0)])
check('Auto Shots never start inside your own camera: the next starts where yours ends, the one before runs on '
      'under it', [p[:2] for p in r1] == [(0, 12), (12, 16), (16, 24)], r1)
check('...one all under yours goes', [p[:2] for p in r2] == [(0, 20), (20, 24)], r2)
check('...one starting with yours stays (yours, on a higher line, is on)', r3 == parts, r3)
check('...yours over the end: the last one runs to the end under it',
      [p[:2] for p in r4] == [(0, 8), (8, 24)] and r4[1][2] == 'b', r4)

# ====================================================================================== 3. favourites file, lights
p = os.environ['MX_FAV_FILE']
check('no favourites file yet: the seven to start with', SH.favourites() == list(FAVS) and not os.path.exists(p))
SH.set_favourite('O1', True)
d = json.load(open(p))
check('starring a shot writes the file (MX_FAV_FILE, here a test folder)', d.get('codes') == list(FAVS) + ['O1'] and
      d.get('version') == 1, d)
SH.set_favourite('M60-2', False)
check('unstarring takes it out', SH.favourites() == [c for c in FAVS if c != 'M60-2'] + ['O1'] and
      not SH.is_favourite('M60-2') and SH.is_favourite('O1'))
SH.set_favourite('O1', True)
check('starring twice keeps one', SH.favourites().count('O1') == 1)
check('the hidden-light favourites bring their lights: M240-37 and M120-19 Halo, M120-18 Tubes',
      [SH.SHOT_LIGHTS.get(c) for c in ('M240-37', 'M120-19', 'M120-18', 'M240-3', 'M60-3')] ==
      ['HALO', 'HALO', 'TUBES', None, None])
check('the lights\' new trigger (the shot\'s own beats) is the last in the list (saved files keep their choice)',
      BL.TRIGGERS[-1][0] == 'SHOT' and [t[0] for t in BL.TRIGGERS[:18]][:5] == ['BEAT', 'HALF', 'BAR', 'BAR2', 'KICK'])
ok_all = all(SH.shot(c) is not None and SH.shot(c)['cat'] == 'MUSIC' and SH.shot(c)['frames'] == 192 for c in FAVS)
check('the seven favourites are in the bundled library: music shots of 192 frames', ok_all)

print('RESULT pass %d fail %d' % (RES['pass'], RES['fail']))
sys.exit(1 if RES['fail'] else 0)
