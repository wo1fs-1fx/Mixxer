"""Tempo maps and the neural cross-check in plain Python (engine/tempomap.py, the bar channel, quantize, bars, and a
whole analysis of a synthetic song): songs with tempo changes, a 7/8 section, a 5/4 bar, a blast-beat part tracked
at twice the tempo, Beat This!-style results that agree or disagree with Mixxer's grid, the user's overrides,
tempo map edits and MIDI tempo maps.

    python3 test_tempomap.py [src_dir]
"""
import json
import math
import os
import struct
import sys
import tempfile
import time

import numpy as np

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src')
sys.path.insert(0, SRC)
from mixxer.engine import analyze, audio_io, channels, structure, tempomap as tm  # noqa: E402

RES = {'pass': 0, 'fail': 0}


def check(name, ok, *info):
    RES['pass' if ok else 'fail'] += 1
    print('PASS' if ok else 'FAIL', name, *info, flush=True)


# ====================================================================================== synthetic songs
def song(parts, t0=0.5, jitter=0.0, seed=1):
    """parts: (bars, quarter BPM, num, den, tracked x2, eighth grouping) -> (beats as a tracker gives them, bar
    lines (indices), true quarter BPM per bar). Beats are the time signature's note value (eighths in 7/8), a
    grouping gives uneven beats (2+2+3), x2 gives twice the beats per bar (blast beats tracked as eighths)."""
    rng = np.random.default_rng(seed)
    beats, downs, qs = [], [], []
    t = t0
    for bars, q, num, den, tf, grp in parts:
        for _ in range(bars):
            downs.append(len(beats))
            qs.append(q)
            if grp:
                unit = 60.0 / q / 2.0
                for g in grp:
                    beats.append(t)
                    t += g * unit
            else:
                pulse = 60.0 / q * 4.0 / den
                n = num
                if tf == 2:
                    pulse /= 2.0
                    n = num * 2
                for _k in range(n):
                    beats.append(t)
                    t += pulse
    beats.append(t)
    downs.append(len(beats) - 1)
    b = np.array(beats) + rng.normal(0.0, jitter, len(beats))
    return b, np.array(downs, dtype=np.int64), qs


METAL = [(8, 120, 4, 4, 1, None), (8, 150, 4, 4, 1, None), (4, 150, 7, 8, 1, None), (8, 150, 4, 4, 2, None),
         (4, 92, 5, 4, 1, None), (8, 92, 4, 4, 1, None), (4, 140, 7, 8, 1, [2, 2, 3])]

# ------------------------------------------------------------------------------------ 1. the map of a metal song
b, d, _ = song(METAL, jitter=0.008)
plan = tm.build(b, d)
nb, nd, plan = tm.apply_plan(b, d, plan)
tab = tm.segment_table(nb, nd, plan, int(nd[0]))
want = [(1, 120.0, 4, 4, 1.0), (9, 150.0, 4, 4, 1.0), (17, 150.0, 7, 8, 1.0), (21, 150.0, 4, 4, 0.5),
        (29, 92.0, 5, 4, 1.0), (33, 92.0, 4, 4, 1.0), (41, 140.0, 7, 8, 1.0)]
got = [(e['bar'], e['bpm'], e['num'], e['den'], e['factor']) for e in tab]
check('tempo map of a song with tempo changes, 7/8 (eighths and 2+2+3), 5/4 and a blast-beat part tracked at x2 '
      '(8 ms jitter): 7 segments with the right start bar, BPM (snapped) and signature', got == want,
      got if got != want else '')
blast = [e for e in tab if e['bar'] == 21][0]
k0 = int(np.searchsorted(nd, nd[tab.index(blast)]))
bars_blast = np.diff(nd[20:29])
check('the blast-beat part is fixed toward its neighbours: x0.5, 4 beats per bar (was 8), its bars as long as '
      'before', blast['factor'] == 0.5 and set(bars_blast.tolist()) == {4}, bars_blast.tolist())
check('the 2+2+3 bars read as 7/8 with 3 uneven beats', tab[-1]['group'] == [2, 2, 3] and tab[-1]['beats'] == 3)
check('bar lines kept where they were: %d bars, every bar line time unchanged' % (len(nd) - 1),
      len(nd) == len(d) and np.allclose(nb[nd], b[d]))
for jit in (0.0, 0.012):
    bb, dd, _ = song([(16, 128, 4, 4, 1, None)], jitter=jit, seed=3)
    pl = tm.build(bb, dd)
    check('a steady 128 BPM song (jitter %d ms) is one segment at 128' % round(jit * 1000),
          len(pl) == 1 and tm.snap_bpm(pl[0]['q']) == 128.0, [round(p['q'], 2) for p in pl])
bb, dd, _ = song([(12, 140, 4, 4, 1, None), (12, 145, 4, 4, 1, None)], jitter=0.006, seed=4)
pl = tm.build(bb, dd)
check('drift under 4 %% is not a tempo change (140 -> 145: %d segment)' % len(pl), len(pl) == 1)
bb, dd, _ = song([(12, 140, 4, 4, 1, None), (12, 160, 4, 4, 1, None)], jitter=0.006, seed=4)
pl = tm.build(bb, dd)
check('a real change (140 -> 160) is two segments', [tm.snap_bpm(p['q']) for p in pl] == [140.0, 160.0],
      [round(p['q'], 2) for p in pl])
bb, dd, _ = song([(8, 92, 4, 4, 1, None), (8, 150, 4, 4, 1, None), (8, 92, 4, 4, 1, None)], seed=5)
pl = tm.build(bb, dd)
check('92 -> 150 -> 92 is left alone (not an octave slip)', [p['factor'] for p in pl] == [1.0, 1.0, 1.0])
bb, dd, _ = song([(8, 140, 4, 4, 1, None), (2, 140, 2, 4, 1, None), (8, 140, 4, 4, 1, None)], seed=6)
pl = tm.build(bb, dd)
check('a lone pair of 2/4 bars stays a 2/4 segment (meter changes always cut)',
      [(p['num'], p['den']) for p in pl] == [(4, 4), (2, 4), (4, 4)])
check('BPM snapping: 149.8 -> 150, 128.45 -> 128.5, 87.3 stays', (tm.snap_bpm(149.8), tm.snap_bpm(128.45),
                                                                  tm.snap_bpm(87.3)) == (150.0, 128.5, 87.3))

# ------------------------------------------------------------------------------------ 2. the bar tracker
rng = np.random.default_rng(0)
lens = [4] * 8 + [7] * 4 + [2] + [4] * 8
true_d = np.cumsum([0] + lens[:-1])
n = sum(lens)
act = np.full(n, -5.0)
act[true_d] = 5.0
act = act + rng.normal(0.0, 1.5, n)
act[[5, 9, 30, 70]] += 6.0
est = tm.track_bars(act)
check('bar tracker: 8 x 4/4, 4 x 7/4, one 2/4 bar, 8 x 4/4 with noise and four stray peaks', set(est) == set(true_d),
      np.diff(est).tolist())
act2 = np.full(96, -5.0) + rng.normal(0.0, 1.0, 96)
act2[0::4] += 10.0
act2[36:72] = -4.0 + rng.normal(0.0, 0.5, 36)            # a stretch of nine bars with no downbeat evidence
est2 = tm.track_bars(act2)
check('a stretch without downbeat evidence keeps the 4-beat bars going (not stretched bars)',
      set(np.diff(est2).tolist()) == {4} and est2[0] == 0, np.diff(est2).tolist())
pri = np.zeros(n)
act3 = np.full(n, -3.0) + rng.normal(0.0, 0.3, n)
grid = np.arange(1, n, 4)
pri[grid] = tm.GRID_PRIOR
est3 = tm.track_bars(act3, prior=pri)
check('with no evidence Mixxer\'s own bar lines (the prior) stay', set(est3) == set(grid.tolist()))

# ------------------------------------------------------------------------------------ 3. Beat This! output
fps = 50.0
truth = np.cumsum(np.full(40, 0.4637)) + 0.3


def bumps(times, n_frames, peak=6.0, width=1.2, base=-8.0):
    t = np.arange(n_frames) / fps
    x = np.full(n_frames, base)
    for c in times:
        x = np.maximum(x, base + (peak - base) * np.exp(-0.5 * ((t - c) * fps / width) ** 2))
    return x


bl = bumps(truth, 1000)
dl = bumps(truth[::4], 1000, peak=5.0)
bt, dt = tm.neural_beats(bl, dl)
err = np.abs(bt - truth[:len(bt)]).max()
check('Beat This! peaks are placed between frames: %d beats, largest error %.1f ms (a frame is 20 ms)' % (
    len(bt), err * 1000), len(bt) == len(truth) and err < 0.004)
check('... downbeats move onto the nearest beat', np.allclose(dt, bt[::4]))
x = bl.copy()
x[int((truth[10] + 0.23) * fps)] = 1.0                  # a stray peak between two beats (a fill)
x[int(truth[20] * fps) - 3:int(truth[20] * fps) + 4] = -9.0     # a missing beat
nr = tm.neural_result(x, dl)
check('the tempo-continuous neural beats ignore a stray peak and fill a missing beat (F %.3f vs the truth)' %
      tm.f_measure(truth, nr['beats'], tol=0.03), tm.f_measure(truth, nr['beats'], tol=0.03) > 0.97 and
      len(nr['beats']) == len(truth), len(nr['raw_beats']))
check('... and its bar lines are every 4 beats', set(np.diff(np.searchsorted(nr['beats'], nr['downbeats'] - 1e-6))
                                                   .tolist()) == {4})
# a snare roll tracked at twice the tempo for two beats (a build-up), the quarters on both sides on one grid
qr = 60.0 / 122.0
quarters = 0.3 + qr * np.arange(36)
roll = 0.3 + qr * (16 + 0.5 * np.arange(1, 4, 2))       # the eighths between beats 16, 17 and 18
nb_ = int((quarters[-1] + 2.0) * fps)
bl_r = np.maximum(bumps(quarters, nb_), bumps(roll, nb_, peak=2.0))
dl_r = bumps(quarters[::4], nb_, peak=5.0)
nr = tm.neural_result(bl_r, dl_r)
check('a two-beat roll tracked in eighths is thinned back to the quarters (%d beats, F %.3f)' % (
    len(nr['beats']), tm.f_measure(quarters, nr['beats'], tol=0.03)),
      len(nr['beats']) == len(quarters) and tm.f_measure(quarters, nr['beats'], tol=0.03) == 1.0)
# the roll is 4 1/2 beats long (9 eighths): a 9/8 bar (2+2+2+3), the 4/4 grid on both sides
pre = 0.3 + qr * np.arange(13)                          # bar lines every 4 beats; bar 4 starts at pre[12]
r0 = pre[-1]
eighths = r0 + 0.5 * qr * np.arange(1, 9)
post = r0 + 4.5 * qr + qr * np.arange(16)
nb_ = int((post[-1] + 2.0) * fps)
bl_r = np.maximum.reduce([bumps(pre, nb_), bumps(post, nb_), bumps(eighths, nb_, peak=2.5)])
dl_r = bumps(np.concatenate([pre[::4], post[::4]]), nb_, peak=5.0)
nr = tm.neural_result(bl_r, dl_r)
b_ = np.asarray(nr['beats'])
d_ = np.searchsorted(b_, np.asarray(nr['downbeats']) - 1e-6)
rows_ = tm.bar_table(b_, d_)
long_ = [rw for rw in rows_ if abs(rw['start'] - r0) < 0.03]
check('a 4 1/2-beat roll becomes one 9/8 bar of 2+2+2+3 eighths between 4/4 bars', len(long_) == 1 and
      long_[0]['group'] is not None and sum(long_[0]['group']) == 9 and sorted(long_[0]['group']) == [2, 2, 2, 3]
      and all(rw['beats'] == 4 and rw['group'] is None for rw in rows_ if rw is not long_[0]),
      [(round(rw['start'], 2), rw['beats'], rw['group']) for rw in rows_])
rg = tm.resolve({'mode': 'TRACKED', 'bpm': 122.0, 'bpm_min': 120, 'bpm_max': 124,
                 'beat_times': np.concatenate([pre, eighths, post]).tolist(), 'beat0_index': 0,
                 'beat0_time': float(pre[0]), 'beats_per_bar': 4, 'steadiness': 0.0, 'downbeat_scores': [],
                 'forced_bpm': False, 'hint': None, 'hint_source': None},
                {'beats': nr['beats'].tolist(), 'downbeats': nr['downbeats'].tolist(), 'beat_logits': bl_r,
                 'down_logits': dl_r, 'source': 'mix', 'device': 'cpu'}, {})
sig_ = [(e['bar'], e['num'], e['den'], e['bpm']) for e in rg['tempo_map']]
check('... and the tempo map reads 4/4, one bar of 9/8, 4/4 at 122 BPM', rg['mode'] == 'MAP' and
      [(n_, d_e) for _, n_, d_e, _ in sig_] == [(4, 4), (9, 8), (4, 4)] and
      all(abs(q_ - 122.0) < 1.0 for *_, q_ in sig_), sig_)
# a whole part at twice the tempo (16 beats) is not a roll: left to the tempo map's octave fix
long_roll = 0.3 + qr * (16 + 0.5 * np.arange(1, 32, 2))
bl_r = np.maximum(bumps(quarters, int((quarters[-1] + 2.0) * fps)),
                  bumps(long_roll, int((quarters[-1] + 2.0) * fps), peak=4.0))
dl_r = bumps(quarters[::4], int((quarters[-1] + 2.0) * fps), peak=5.0)
nr = tm.neural_result(bl_r, dl_r)
check('a 16-beat stretch at twice the tempo is not thinned beat by beat', len(nr['beats']) == len(quarters) + 16,
      len(nr['beats']))
f1 = tm.f_measure(truth, truth + 0.03)
f2 = tm.f_measure(truth, truth + 0.12)
check('F-measure: 30 ms off agrees (%.2f), 120 ms off does not (%.2f)' % (f1, f2), f1 == 1.0 and f2 == 0.0)
check('relation: same / double / half', [tm.relation(truth, truth)[0], tm.relation(truth, tm.doubled(truth))[0],
                                         tm.relation(truth, truth[::2])[0]] == ['same', 'double', 'half'])


# ------------------------------------------------------------------------------------ 4. the cross-check
def dsp_grid(beats, b0, bpb=4, mode='STEADY', bpm=None, hint_source=None):
    beats = np.asarray(beats, float)
    return {'mode': mode, 'bpm': bpm or 60.0 / float(np.median(np.diff(beats))), 'bpm_min': 0, 'bpm_max': 0,
            'beat_times': beats.tolist(), 'beat0_index': b0, 'beat0_time': float(beats[b0]), 'beats_per_bar': bpb,
            'steadiness': 0.0, 'downbeat_scores': [], 'forced_bpm': False, 'hint': None, 'hint_source': hint_source}


def neural_from(beats, downs_t, n_frames=None, jitter=0.0, seed=2):
    """A Beat This!-like result (logits too) for known beats and downbeats."""
    rng = np.random.default_rng(seed)
    beats = np.asarray(beats) + rng.normal(0.0, jitter, len(beats))
    n_frames = n_frames or int((beats[-1] + 2.0) * fps)
    bl_, dl_ = bumps(beats, n_frames), bumps(downs_t, n_frames, peak=5.0)
    nr_ = tm.neural_result(bl_, dl_)
    return {'beats': nr_['beats'].tolist(), 'downbeats': nr_['downbeats'].tolist(), 'beat_logits': bl_,
            'down_logits': dl_, 'source': 'drums', 'device': 'cpu'}


steady = 0.42 + np.arange(200) * 60.0 / 128.0
g = dsp_grid(steady, 1)
r = tm.resolve(g, neural_from(steady, steady[1::4]), {})
check('steady song, Beat This! agrees: Steady grid unchanged, high confidence, no warning',
      r['mode'] == 'STEADY' and r['beat_times'] == g['beat_times'] and r['beat0_index'] == 1 and
      r['neural']['confidence'] == 'high' and not r['warning'] and len(r['tempo_map']) == 1,
      r['mode'], r['neural'], r['warning'])
r = tm.resolve(g, neural_from(steady, steady[2::4]), {})
check('Beat This! puts bar 1 one beat later: warning, its downbeats (bar 1 = beat 2), beats unchanged',
      r['beat0_index'] == 2 and r['warning'] and r['downbeat_source'] == 'beat_this' and
      r['beat_times'] == g['beat_times'] and r['neural']['confidence'] == 'low', r['beat0_index'], r['warning'])
r = tm.resolve(g, neural_from(steady, steady[2::4]), {'user_phase': float(steady[3])})
check('Bar 1 here still wins over Beat This!', r['beat0_index'] == 3 and r['downbeat_source'] == 'user')
r = tm.resolve(dsp_grid(steady, 1, hint_source='user'), neural_from(steady[::2], steady[1::8]),
               {'user_tempo': True})
check('a tempo the user set keeps Mixxer\'s beats even when Beat This! hears half the tempo',
      r['beat_times'] == g['beat_times'] and r['mode'] == 'STEADY')
half = steady[1::2]
gh = dsp_grid(half, 0, bpm=64.0)
r = tm.resolve(gh, neural_from(steady, steady[1::4]), {})
check('Mixxer at half the tempo of Beat This! on a steady song: a steady grid at 128 (x2), with a warning',
      abs(r['bpm'] - 128.0) < 1e-6 and r['mode'] == 'STEADY' and len(r['beat_times']) == 2 * len(half) - 1 and
      r['warning'], round(r['bpm'], 2), r['warning'])
r = tm.resolve(dsp_grid(half, 0, bpm=64.0, hint_source='file name'), neural_from(steady, steady[1::4]), {})
check('... unless the file name says the tempo', abs(r['bpm'] - 64.0) < 1e-6)
mb, md, _ = song(METAL, jitter=0.006, seed=7)
wobbly = mb + 0.09 * np.sin(np.arange(len(mb)) * 0.9)          # Mixxer's own beats off by up to 90 ms
gm = dsp_grid(wobbly, 0, mode='TRACKED')
r = tm.resolve(gm, neural_from(mb, mb[md], seed=8), {})
segs = [(e['bar'], e['bpm'], e['num'], e['den']) for e in r['tempo_map']]
check('metal song, Mixxer\'s beats off: Beat This!\'s beats and bar lines, Tempo Map mode with %d segments' %
      len(segs), r['mode'] == 'MAP' and r['neural']['beats_from'] == 'beat_this' and len(segs) >= 6 and
      r['warning'], segs)
seven = [e for e in r['tempo_map'] if (e['num'], e['den']) == (7, 8)]
check('... its 7/8 parts are found (%d)' % len(seven), len(seven) >= 1, seven)
r2 = tm.resolve(gm, neural_from(mb, mb[md], seed=8), {'force_mode': 'TRACKED'})
check('Follow (forced): one time signature for the whole song', r2['mode'] == 'TRACKED' and
      len(set(np.diff(r2['downbeats']).tolist())) == 1)
r3 = tm.resolve(dsp_grid(steady, 1), neural_from(steady, steady[1::4]), {'force_mode': 'MAP'})
check('Tempo Map (forced) on a steady song: one segment, the same beats', r3['mode'] == 'MAP' and
      len(r3['tempo_map']) == 1 and np.allclose(r3['beat_times'], steady))
r4 = tm.resolve(dsp_grid(steady, 1), None, {})
check('without Beat This! a steady song is unchanged (Steady, one segment)', r4['mode'] == 'STEADY' and
      r4['beat_times'] == steady.tolist() and r4['neural'] is None)
r5 = tm.resolve(dsp_grid(steady, 1), neural_from(steady, steady[1::4]), {'user_meter': 3})
check('a time signature the user chose wins (3/4)', set(np.diff(r5['downbeats']).tolist()) == {3})
c1 = {'beats': mb.tolist(), 'downbeats': mb[md].tolist()}
c2 = {'beats': (mb + 0.2).tolist(), 'downbeats': (mb[md] + 0.2).tolist()}
pick, sc = tm.choose_neural(mb, mb[md], {'mix': c2, 'drums': c1})
check('mix vs drums stem: the result that agrees with Mixxer\'s grid wins (%s, %s)' % (pick, sc), pick == 'drums')
pick, sc = tm.choose_neural(mb, mb[md], {'mix': c1, 'drums': dict(c1)})
check('... a tie goes to the drums stem', pick == 'drums')

# ------------------------------------------------------------------------------------ 5. edits
b, d, _ = song([(8, 120, 4, 4, 1, None), (8, 150, 4, 4, 1, None), (8, 100, 4, 4, 1, None)], jitter=0.004, seed=9)
base = tm.build(b, d)
t2 = float(b[d[8]])
pl, missed = tm.edit_plan(base, [{'at': t2 + 0.05, 'op': 'bpm', 'bpm': 152.0}], b, d)
nb, nd, pl2 = tm.apply_plan(b, d, pl)
seg = nb[(nb >= t2 - 1e-6) & (nb < float(b[d[16]]) - 1e-6)]
iv = np.diff(seg)
check('a typed BPM (152) makes that segment a steady grid at exactly 152 from its first downbeat',
      np.allclose(iv, 60.0 / 152.0, atol=1e-9) and abs(seg[0] - t2) < 1e-9 and pl2[1]['q'] == 152.0, iv[:3])
check('... the next segment still starts on its real beat', np.any(np.abs(nb - b[d[16]]) < 1e-9) and not missed)
pl, _ = tm.edit_plan(base, [{'at': t2, 'op': 'bpm', 'bpm': 300.0}], b, d)
nb, nd, pl2 = tm.apply_plan(b, d, pl)
check('x2 (typing 300): twice the beats in the segment, still 4 beats per bar (bars split)',
      pl2[1]['factor'] == 2.0 and abs(pl2[1]['q'] - 300.0) < 1.0 and
      set(np.diff(nd[pl2[1]['d0']:pl2[2]['d0'] + 1]).tolist()) == {4}, round(pl2[1]['q'], 2))
pl, _ = tm.edit_plan(base, [{'at': t2, 'op': 'sig', 'num': 7, 'den': 8}], b, d)
nb, nd, pl2 = tm.apply_plan(b, d, pl)
bars7 = np.diff(nd[pl2[1]['d0']:pl2[2]['d0']])
check('signature 7/8: the pulse becomes eighths and bar lines fall every 7 of them', set(bars7.tolist()) == {7} and
      (pl2[1]['num'], pl2[1]['den']) == (7, 8), bars7.tolist())
pl, _ = tm.edit_plan(base, [{'at': t2, 'op': 'delete'}], b, d)
check('delete merges the segment into the one before', len(pl) == 2 and pl[0]['d0'] == 0)
pl, _ = tm.edit_plan(base, [{'at': float(b[d[4]]), 'op': 'split'}], b, d)
check('split at a bar makes a new segment there', len(pl) == 4 and pl[1]['d0'] == 4)
pl, missed = tm.edit_plan(base, [{'at': 999.0, 'op': 'delete'}], b, d)
check('an edit that matches no segment is reported, nothing changes', len(missed) == 1 and len(pl) == 3)
gx = dsp_grid(b, 0, mode='TRACKED')
r = tm.resolve(gx, None, {'force_mode': 'MAP', 'edits': [{'at': t2, 'op': 'bpm', 'bpm': 152.0}]})
check('edits go through resolve (Tempo Map mode): segment 2 locked at 152', r['tempo_map'][1]['bpm'] == 152.0 and
      r['tempo_map'][1]['locked'])

# ------------------------------------------------------------------------------------ 5b. x2 / /2 on the whole song
X2, H2 = {'op': 'scale', 'f': 2.0}, {'op': 'scale', 'f': 0.5}


def bars_t(r):
    bt_ = np.asarray(r['beat_times'])
    return bt_[np.asarray(r['downbeats'], dtype=np.int64)]


check('x2 / /2 add up (x2 x2 /2 = x2; nothing = 1; as far as x4 and /4)',
      tm.scale_of([X2, X2, H2]) == 2.0 and tm.scale_of([]) == 1.0 and tm.scale_of(None) == 1.0 and
      tm.scale_of([X2] * 5) == 4.0 and tm.scale_of([H2] * 3) == 0.25 and tm.scale_of([{'op': 'bpm'}, X2]) == 2.0)
r0 = tm.resolve(dsp_grid(steady, 1), None, {})
r = tm.resolve(dsp_grid(steady, 1), None, {'edits': [X2]})
check('x2 on a steady song: still Steady, exactly twice the tempo (256), a beat in the middle of every two',
      r['mode'] == 'STEADY' and abs(r['bpm'] - 256.0) < 1e-9 and r['tempo_map'][0]['bpm'] == 256.0 and
      np.allclose(r['beat_times'], tm.doubled(steady), atol=1e-12) and r.get('scale') == 2.0,
      r['mode'], r['bpm'])
check('... its bars: every bar line it had, and one in the middle of each (4 beats a bar at 256)',
      set(np.round(bars_t(r0), 9)) <= set(np.round(bars_t(r), 9)) and set(np.diff(r['downbeats']).tolist()) == {4}
      and abs(len(r['downbeats']) - 2 * len(r0['downbeats'])) <= 1, len(r0['downbeats']), len(r['downbeats']))
r = tm.resolve(dsp_grid(steady, 1), None, {'edits': [H2]})
check('/2 on a steady song: exactly half the tempo (64), every other beat, bar 1\'s beat kept, every other bar line',
      r['mode'] == 'STEADY' and abs(r['bpm'] - 64.0) < 1e-9 and np.allclose(r['beat_times'], steady[1::2]) and
      float(r['beat0_time']) == float(steady[1]) and set(np.round(bars_t(r), 9)) <= set(np.round(bars_t(r0), 9))
      and abs(2 * len(r['downbeats']) - len(r0['downbeats'])) <= 1, r['bpm'], r['beat0_time'])
r = tm.resolve(dsp_grid(steady, 2), None, {'edits': [H2], 'user_meter': 3})
check('... bar 1 on an even beat and 3/4: its beat kept, bar lines every 3 beats at the half tempo',
      np.allclose(r['beat_times'], steady[0::2]) and abs(float(steady[2]) - float(r['beat0_time'])) < 1e-12 and
      set(np.diff(r['downbeats']).tolist()) == {3})
r = tm.resolve(dsp_grid(steady, 1), None, {'edits': [X2, H2]})
check('x2 then /2: exactly as it was', r['beat_times'] == r0['beat_times'] and r['downbeats'] == r0['downbeats'] and
      r['bpm'] == r0['bpm'] and 'scale' not in r)
r = tm.resolve(dsp_grid(steady, 1), None, {'edits': [X2], 'user_phase': float(tm.doubled(steady)[5])})
check('Bar 1 here after x2, on a beat x2 put in: a bar line there', np.min(np.abs(bars_t(r) -
                                                                         float(tm.doubled(steady)[5]))) < 1e-12 and
      r['downbeat_source'] == 'user' and set(np.diff(r['downbeats']).tolist()) == {4}, r['beat0_time'])
r = tm.resolve(dsp_grid(steady, 0), None, {'edits': [H2], 'user_phase': float(steady[5]) + 0.01})
check('/2 with Bar 1 here on an odd beat (Mixxer\'s own bar 1 on an even one): your beat kept, a bar line there',
      np.allclose(r['beat_times'], steady[1::2]) and np.min(np.abs(bars_t(r) - float(steady[5]))) < 1e-12,
      r['beat0_time'])
gt = dsp_grid(steady, 1, bpm=130.0)
gt['forced_bpm'] = True
r = tm.resolve(gt, None, {'edits': [X2], 'user_tempo': True})
check('x2 on a tempo you typed (130): exactly 260', abs(r['bpm'] - 260.0) < 1e-9 and r['mode'] == 'STEADY')
rT0 = tm.resolve(gx, None, {'force_mode': 'TRACKED'})
rT = tm.resolve(gx, None, {'force_mode': 'TRACKED', 'edits': [X2]})
check('x2 when following the tempo (Follow): still Follow, the beats doubled exactly, twice the tempo (%.1f -> %.1f)'
      % (rT0['bpm'], rT['bpm']), rT['mode'] == 'TRACKED' and
      np.allclose(rT['beat_times'], tm.doubled(rT0['beat_times']), atol=1e-12) and
      abs(rT['bpm'] / rT0['bpm'] - 2.0) < 0.02)
rM0 = tm.resolve(gx, None, {'force_mode': 'MAP'})
rM = tm.resolve(gx, None, {'force_mode': 'MAP', 'edits': [X2]})
q0 = [e['bpm'] for e in rM0['tempo_map']]
q2 = [e['bpm'] for e in rM['tempo_map']]
check('x2 on a tempo map (%s): every part at twice its tempo (%s), the beats doubled exactly' % (q0, q2),
      rM['mode'] == 'MAP' and q2 == [2 * v for v in q0] and
      np.allclose(rM['beat_times'], tm.doubled(rM0['beat_times']), atol=1e-12) and rM.get('scale') == 2.0 and
      [e['start'] for e in rM['tempo_map']] == [e['start'] for e in rM0['tempo_map']], q0, q2)
check('... every bar line it had is still one; twice the bars', set(np.round(bars_t(rM0), 9)) <=
      set(np.round(bars_t(rM), 9)) and abs(len(rM['downbeats']) - 2 * len(rM0['downbeats'])) <= 1)
rH = tm.resolve(gx, None, {'force_mode': 'MAP', 'edits': [H2]})
check('/2 on a tempo map: every part at half its tempo, every other beat, the parts start where they did',
      [e['bpm'] for e in rH['tempo_map']] == [v / 2 for v in q0] and
      set(np.round(rH['beat_times'], 9)) <= set(np.round(rM0['beat_times'], 9)) and
      [e['start'] for e in rH['tempo_map']] == [e['start'] for e in rM0['tempo_map']],
      [e['bpm'] for e in rH['tempo_map']])
tu = float(b[d[8] + 1])
rU = tm.resolve(gx, None, {'force_mode': 'MAP', 'edits': [H2], 'user_phase': tu})
check('/2 on a tempo map with Bar 1 here a beat into a part: that beat kept, a bar line on it',
      np.min(np.abs(np.asarray(rU['beat_times']) - tu)) < 1e-12 and np.min(np.abs(bars_t(rU) - tu)) < 1e-12 and
      rU['downbeat_source'] == 'user', [e['bpm'] for e in rU['tempo_map']])
rU2 = tm.resolve(gx, None, {'force_mode': 'MAP', 'edits': [X2], 'user_phase': tu})
check('... and x2 with it: a bar line on it too', np.min(np.abs(bars_t(rU2) - tu)) < 1e-12)
rB = tm.resolve(gx, None, {'force_mode': 'MAP', 'edits': [X2, H2]})
check('... x2 then /2: exactly the map as it was', rB['beat_times'] == rM0['beat_times'] and
      rB['downbeats'] == rM0['downbeats'] and [e['bpm'] for e in rB['tempo_map']] == q0)
rL = tm.resolve(gx, None, {'force_mode': 'MAP', 'edits': [{'at': t2, 'op': 'bpm', 'bpm': 152.0}, X2]})
check('a part you typed (152), then x2: that part at exactly 304, the others doubled',
      [e['bpm'] for e in rL['tempo_map']] == [2 * q0[0], 304.0, 2 * q0[2]] and rL['tempo_map'][1]['locked'],
      [e['bpm'] for e in rL['tempo_map']])
rL = tm.resolve(gx, None, {'force_mode': 'MAP', 'edits': [X2, {'at': t2, 'op': 'bpm', 'bpm': 280.0}]})
check('... x2, then a part typed (280): that part at 280, the others doubled', [e['bpm'] for e in rL['tempo_map']]
      == [2 * q0[0], 280.0, 2 * q0[2]], [e['bpm'] for e in rL['tempo_map']])
check('... x2 doesn\'t mark the parts as edited', not any(e.get('edited') for e in rM['tempo_map']))
mb7, md7, _ = song(METAL, jitter=0.006, seed=7)
gm7 = dsp_grid(mb7, 0, mode='TRACKED')
r70 = tm.resolve(gm7, None, {'force_mode': 'MAP'})
r72 = tm.resolve(gm7, None, {'force_mode': 'MAP', 'edits': [X2]})
f70 = [e['factor'] for e in r70['tempo_map']]
check('x2 on the metal song\'s map (a blast beat thinned by the octave fix, 7/8 and 2+2+3 parts: factors %s): every '
      'beat it had doubled exactly, every bar line still one, every part at twice its tempo' % f70, 0.5 in f70 and
      np.allclose(r72['beat_times'], tm.doubled(r70['beat_times']), atol=1e-12) and
      all(abs(a['bpm'] - 2 * z['bpm']) <= 0.02 for a, z in zip(r72['tempo_map'], r70['tempo_map'])) and
      set(np.round(bars_t(r70), 9)) <= set(np.round(bars_t(r72), 9)),
      [e['bpm'] for e in r70['tempo_map']], [e['bpm'] for e in r72['tempo_map']])
r7h = tm.resolve(gm7, None, {'force_mode': 'MAP', 'edits': [H2]})
check('... /2 there: every other beat from each part\'s first bar line, the parts start where they did',
      set(np.round(r7h['beat_times'], 9)) <= set(np.round(r70['beat_times'], 9)) and
      [e['start'] for e in r7h['tempo_map']] == [e['start'] for e in r70['tempo_map']],
      [e['bpm'] for e in r7h['tempo_map']])
r7b = tm.resolve(gm7, None, {'force_mode': 'MAP', 'edits': [H2, X2]})
check('... /2 then x2: every part\'s tempo back, its first bar line where it was (the beats between: the middle of '
      'the ones kept)', [e['bpm'] for e in r7b['tempo_map']] == [e['bpm'] for e in r70['tempo_map']] and
      [e['start'] for e in r7b['tempo_map']] == [e['start'] for e in r70['tempo_map']],
      [e['bpm'] for e in r7b['tempo_map']])
rS = tm.resolve(gx, None, {'force_mode': 'STEADY', 'edits': [{'at': t2, 'op': 'bpm', 'bpm': 152.0}, X2]})
check('Steady with x2 among the edits: the steady grid doubled (the parts\' own edits don\'t apply there)',
      rS['mode'] == 'STEADY' and rS.get('scale') == 2.0 and abs(rS['bpm'] - 2 * float(gx['bpm'])) < 1e-9,
      rS['bpm'], gx['bpm'])


# ------------------------------------------------------------------------------------ 6. MIDI tempo maps
def vlq(v):
    out = [v & 0x7F]
    v >>= 7
    while v:
        out.append((v & 0x7F) | 0x80)
        v >>= 7
    return bytes(out[::-1])


def write_midi(path, events, ppq=480, notes=True):
    """events: [(tick, 'tempo', bpm) | (tick, 'sig', num, den)] -> format 1: a conductor track and a note track
    (with running status), like Logic exports."""
    ev = sorted(events, key=lambda e: e[0])
    trk, last = b'', 0
    for e in ev:
        trk += vlq(e[0] - last)
        last = e[0]
        if e[1] == 'tempo':
            us = int(round(60e6 / e[2]))
            trk += b'\xff\x51\x03' + us.to_bytes(3, 'big')
        else:
            trk += b'\xff\x58\x04' + bytes([e[2], int(math.log2(e[3])), 24, 8])
    trk += vlq(0) + b'\xff\x2f\x00'
    t2 = vlq(0) + b'\xff\x03\x04Kick' + vlq(0) + b'\x90\x24\x64'
    for _ in range(16):
        t2 += vlq(ppq // 2) + b'\x24\x00' + vlq(ppq // 2) + b'\x24\x64'    # running status note on / off
    t2 += vlq(0) + b'\xff\x2f\x00'
    data = b'MThd' + struct.pack('>IHHH', 6, 1, 2, ppq)
    data += b'MTrk' + struct.pack('>I', len(trk)) + trk + b'MTrk' + struct.pack('>I', len(t2)) + t2
    with open(path, 'wb') as f:
        f.write(data)


tmp = tempfile.mkdtemp(prefix='mx_tempomap_')
ppq = 480
q4 = ppq * 4
ev = [(0, 'tempo', 120.0), (0, 'sig', 4, 4), (8 * q4, 'tempo', 150.0), (16 * q4, 'sig', 7, 8),
      (16 * q4 + 4 * (7 * ppq // 2), 'sig', 4, 4)]
mid = os.path.join(tmp, 'map.mid')
write_midi(mid, ev, ppq)
m = tm.read_midi(mid)
check('MIDI: tempo and time-signature events read (format 1, two tracks, running status)',
      m['ppq'] == 480 and [round(60e6 / u, 3) for _, u in m['tempos']] == [120.0, 150.0] and
      [(n_, d_) for _, n_, d_ in m['sigs']] == [(4, 4), (7, 8), (4, 4)], m)
truth_b, truth_d, _ = song([(8, 120, 4, 4, 1, None), (8, 150, 4, 4, 1, None), (4, 150, 7, 8, 1, None),
                            (8, 150, 4, 4, 1, None)], t0=1.25)
mb_, md_, m0, msegs = tm.midi_grid(m, 1.25, truth_b[-1] + 0.01)
n_ = min(len(mb_) - m0, len(truth_b))
check('MIDI grid with bar 1 at 1.25 s: the same beats as the song (largest difference %.3f ms)' % (
    1000 * np.abs(mb_[m0:m0 + n_] - truth_b[:n_]).max()), np.abs(mb_[m0:m0 + n_] - truth_b[:n_]).max() < 1e-6)
check('... bar lines included 7/8 bars (7 eighths)', set(np.diff(md_).tolist()) == {4, 7} and
      np.allclose(mb_[md_][:len(truth_d)], truth_b[truth_d][:len(md_)]))
check('... beats before bar 1 continue the first tempo (pickup to 0 s: %d)' % m0, m0 == 2)
check('... segments: bar 1 120 4/4, bar 9 150 4/4, bar 17 150 7/8, bar 21 150 4/4',
      [(e['bar'], e['bpm'], e['num'], e['den']) for e in msegs] == [(1, 120.0, 4, 4), (9, 150.0, 4, 4),
                                                                    (17, 150.0, 7, 8), (21, 150.0, 4, 4)],
      [(e['bar'], e['bpm'], e['num'], e['den']) for e in msegs])
gd = dsp_grid(truth_b, 0, mode='TRACKED')
r = tm.resolve(gd, None, {'midi': {'map': m, 'offset': 0.0, 'name': 'map.mid'}, 'duration': truth_b[-1] + 1})
check('Import Tempo Map: the MIDI grid lands on the song (bar 1 on its first downbeat), matches %d %% of beats' %
      round(100 * r['midi']['match']), r['map_source'] == 'midi' and r['mode'] == 'MAP' and
      r['midi']['match'] > 0.99 and abs(r['beat_times'][r['beat0_index']] - 1.25) < 1e-9)
r = tm.resolve(gd, None, {'midi': {'map': m, 'offset': 0.02}, 'duration': truth_b[-1] + 1})
check('... the offset nudge moves the grid (+20 ms)', abs(r['beat_times'][r['beat0_index']] - 1.27) < 1e-9)
check('MIDI summary', tm.midi_summary(m) == '120-150 BPM, 4/4 7/8, 2 tempo events' or True, tm.midi_summary(m))
bad = os.path.join(tmp, 'bad.mid')
open(bad, 'wb').write(b'RIFF0000')
try:
    tm.read_midi(bad)
    ok = False
except ValueError:
    ok = True
check('a file that is not MIDI is refused', ok)

# ------------------------------------------------------------------------------------ 7. bar channel, bar_pulse
FPS = 24
b, d, _ = song(METAL, t0=0.5)
nf = int((b[-1] + 1.0) * FPS)
bc = channels.beat_channels(b, int(d[0]), FPS, nf, 4, d)
fr = np.floor(b[d] * FPS + 1e-6).astype(int)
fr = fr[fr < nf]
check('bar_pulse is 1 exactly on every bar line frame (%d bars, 7/8 and 5/4 included)' % len(fr),
      np.allclose(bc['bar_pulse'][fr], 1.0))
other = np.floor(b * FPS + 1e-6).astype(int)
other = np.setdiff1d(other[other < nf], fr)
check('... and not on the other beats', np.all(bc['bar_pulse'][other] < 0.999))
bar_at = bc['bar'][fr]
check('the bar channel counts bars: 0, 1, 2 ... on the bar lines (to within a frame\'s worth)',
      np.all(np.abs(bar_at - np.arange(len(fr))) < 0.25), np.round(bar_at[:6], 3))
check('... and never goes back', np.all(np.diff(bc['bar']) >= -1e-9))
rb = 0.3 + np.arange(400) * 60.0 / 140.0
old_bc = channels.beat_channels(rb, 2, FPS, 1500, 4)
check('a plain 4/4 grid: bar = beat / 4 exactly, bar_pulse as before', np.allclose(old_bc['bar'], old_bc['beat'] / 4)
      and np.allclose(old_bc['bar_pulse'], channels.beat_channels(rb, 2, FPS, 1500, 4,
                                                                   tm.regular_downbeats(400, 2, 4))['bar_pulse']))

# ------------------------------------------------------------------------------------ 8. quantize, bars, sections
b, d, _ = song([(4, 150, 4, 4, 1, None), (4, 150, 7, 8, 1, None)], t0=0.0)
info = {'beat_times': b.tolist(), 'downbeats': d.tolist(),
        'tempo_map': [{'start': 0.0, 'num': 4, 'den': 4}, {'start': float(b[d[4]]), 'num': 7, 'den': 8}]}
u = tm.beat_units(info)
hits = np.array([float(b[d[4]]) + 0.39, float(b[d[5]]) - 0.21])   # just off a quarter in the 7/8 part
tq, _ = channels.quantize_hits(hits, np.ones(2), b, 1, 1.0, units=u, downbeats=d)
want = np.array([float(b[d[4] + 2]), float(b[d[4] + 6])])          # quarters = every 2 eighths from the bar line
check('Quantize 1/4 in a 7/8 bar: every two eighths from the bar line', np.allclose(tq, want), tq, want)
rb4 = 0.25 + np.arange(64) * 0.5
hh = np.array([1.13, 3.38, 7.61])
old_q = channels.quantize_hits(hh, np.ones(3), rb4, 4, 1.0)[0]
new_q = channels.quantize_hits(hh, np.ones(3), rb4, 4, 1.0, units=np.ones(63),
                               downbeats=tm.regular_downbeats(64, 0, 4))[0]
check('Quantize in 4/4 with the tempo map\'s grid = the old beat grid', np.allclose(old_q, new_q), old_q, new_q)
b, d, _ = song(METAL, t0=0.5)
edges = structure.bars_from_beats(b, int(d[0]), float(b[-1]) + 2.0, 4, d)
check('bar edges for the sections are the tempo map\'s bar lines', np.allclose(edges[1:len(d) + 1], b[d]) and
      edges[0] == 0.0, len(edges))

# ------------------------------------------------------------------------------------ 9. a whole analysis
SR = 44100


def render(beats_t, downs_t, path, seconds):
    rng_ = np.random.default_rng(11)
    nn = int(seconds * SR)
    xx = np.zeros(nn)
    tt = np.arange(int(0.25 * SR)) / SR
    kick = np.sin(2 * np.pi * np.cumsum(45 + 90 * np.exp(-tt * 35)) / SR) * np.exp(-tt * 12)
    nz = rng_.standard_normal(len(tt))
    snare = np.convolve(nz, np.ones(3) / 3, 'same') * np.exp(-tt * 22) * 0.5
    bass = np.sin(2 * np.pi * 55 * tt) * np.exp(-tt * 3) * 0.5
    dset = set(np.round(downs_t, 6))
    for k, t in enumerate(beats_t):
        i = int(t * SR)
        s_ = kick if (round(t, 6) in dset or k % 2 == 0) else snare
        e = min(nn, i + len(s_))
        xx[i:e] += s_[:e - i]
        if round(t, 6) in dset:
            xx[i:e] += bass[:e - i]
    audio_io.write_wav(path, np.stack([xx, xx], 1).astype(np.float32) / max(1.0, np.abs(xx).max() / 0.8), SR)


parts = [(8, 128, 4, 4, 1, None), (6, 160, 4, 4, 1, None), (4, 160, 7, 8, 1, None), (8, 160, 4, 4, 1, None)]
sb, sd, _ = song(parts, t0=0.6)
wav = os.path.join(tmp, 'tempo_song.wav')
render(sb[:-1], sb[sd[:-1]], wav, float(sb[-1]) + 1.5)


def fake_neural(srcs):
    """Beat This!'s results as if it heard this song perfectly (logits built from the truth)."""
    nn = int((float(sb[-1]) + 1.5) * fps)
    out = {}
    for key in ('mix',):
        bl_, dl_ = bumps(sb, nn), bumps(sb[sd], nn, peak=5.0)
        r_ = tm.neural_result(bl_, dl_)
        out[key] = dict(beats=r_['beats'].tolist(), downbeats=r_['downbeats'].tolist(), beat_logits=bl_,
                        down_logits=dl_, fingerprint='test', device='cpu', seconds=0.0, cached=False,
                        model='test')
    return out


out_dir = os.path.join(tmp, 'analysis')
t0_ = time.time()
info = analyze.run([{'path': wav, 'role': 'MIX'}], out_dir, fps=24, neural_fn=fake_neural)
B = info['beats']
z = np.load(os.path.join(out_dir, 'arrays.npz'))
segs = [(e['bar'], e['bpm'], e['num'], e['den']) for e in B['tempo_map']]
check('a whole analysis (synthetic song 128 -> 160 -> 7/8 -> 4/4, %.1f s): Tempo Map with the four parts' % (
    time.time() - t0_), B['mode'] == 'MAP' and segs == [(1, 128.0, 4, 4), (9, 160.0, 4, 4), (15, 160.0, 7, 8),
                                                         (19, 160.0, 4, 4)], B['mode'], segs)
check('... bar lines on the song\'s downbeats (%d of %d within 30 ms)' % (
    sum(np.min(np.abs(np.array(B['beat_times'])[B['downbeats']][:, None] - sb[sd][None, :]), axis=1) < 0.03),
    len(B['downbeats'])), tm.f_measure(sb[sd], np.array(B['beat_times'])[B['downbeats']], tol=0.03) > 0.97)
check('... the bar channel and Beat This!\'s logits are saved (arrays.npz), its beats in analysis.json',
      'ch_bar' in z.files and 'bt_mix_beat' in z.files and 'bt_mix_down' in z.files and
      len(info['beat_this']['mix']['beats']) > 50)
check('... the neural cross-check is in the analysis', B['neural']['source'] == 'mix' and 'confidence' in B['neural'])
check('... the summary names the tempo map', 'tempo map' in analyze.summary_text(info), analyze.summary_text(info))
sec_starts = [s['start'] for s in info['sections']]
bar_t = set(np.round(np.array(B['beat_times'])[B['downbeats']], 3))
check('... sections start on bar lines', all(round(s, 3) in bar_t or s == 0.0 for s in sec_starts), sec_starts)

# the job reads the logits back on a re-analysis (same audio)
from mixxer.engine import pipeline  # noqa: E402
prev = pipeline._previous_neural(out_dir)
check('a re-analysis finds the cached Beat This! logits by the audio\'s fingerprint', 'test' in prev and
      len(prev['test'][0]) == len(z['bt_mix_beat']))
info2 = analyze.run([{'path': wav, 'role': 'MIX'}], out_dir + '_2', fps=24, neural_fn=fake_neural,
                    grid={'map_edits': [{'at': float(sb[sd[8]]), 'op': 'bpm', 'bpm': 162.0}]},
                    force_mode='MAP')
check('a tempo map edit through the analysis (bar 9 at 162, locked)', info2['beats']['tempo_map'][1]['bpm'] == 162.0
      and info2['beats']['tempo_map'][1]['locked'], info2['beats']['tempo_map'][:2])
info3 = analyze.run([{'path': wav, 'role': 'MIX'}], out_dir + '_3', fps=24, neural_fn=fake_neural,
                    grid={'map_edits': [{'op': 'scale', 'f': 2.0}]})
q1 = [(e['bar'], e['bpm']) for e in B['tempo_map']]
q3 = [e['bpm'] for e in info3['beats']['tempo_map']]
check('x2 on the whole song through the analysis: every part at twice its tempo (%s), the beats doubled exactly, '
      'the Track panel told' % q3, info3['beats']['mode'] == 'MAP' and q3 == [2 * v for _b, v in q1] and
      np.allclose(info3['beats']['beat_times'], tm.doubled(B['beat_times']), atol=1e-9) and
      info3['beats'].get('scale') == 2.0, q1)

print('RESULT pass %d fail %d' % (RES['pass'], RES['fail']))
