"""Plain-Python test (numpy only) of how fast a song feels (engine/feel.py): the intensity channel, the perceived
tempo of every section and tempo-map part (as tracked / half / double), the feel and feel_bar channels, the
comparison with marks by ear and its weight fit, on synthetic songs whose drums are written out bar by bar: a death
metal song (a quiet intro, a blast beat and a half-time breakdown at 220, a rock groove at 120, a double-time punk
part at 90, doom at 60, a drumless outro), drum & bass at 174 with ghost notes, dubstep at 140, a 7/8 part, plus
the wiring helpers (bars per lap at a felt speed, Auto Shots by intensity).

    python3 test_feel.py <src_dir>
"""
import math
import os
import sys

import numpy as np

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..', 'src')
sys.path.insert(0, os.path.abspath(SRC))
from mixxer import shots  # noqa: E402
from mixxer.engine import feel, structure, tempomap  # noqa: E402
from mixxer.shots import retime as RT  # noqa: E402

RES = {'pass': 0, 'fail': 0}
FPS = 24
SR = 8000


def check(name, ok, *info):
    RES['pass' if ok else 'fail'] += 1
    print('PASS' if ok else 'FAIL', name, *info, flush=True)


# ====================================================================================== synthetic songs
from synth_drums import PATTERNS, make_song  # noqa: E402  (the synthetic songs, shared with test_projecttempo)


METAL = [dict(label='Intro', bars=8, bpm=220, pattern='none', lufs=-30, bright=0.3, bass=0.2, energy=0.1),
         dict(label='Drop', bars=16, bpm=220, pattern='blast', lufs=-7, bright=0.8, bass=0.8, energy=1.0),
         dict(label='Break', bars=16, bpm=220, pattern='half', lufs=-9, bright=0.6, bass=0.9, energy=0.7),
         dict(label='Groove', bars=16, bpm=120, pattern='rock', lufs=-10, bright=0.6, bass=0.6, energy=0.6),
         dict(label='Main', bars=16, bpm=90, pattern='punk', lufs=-8, bright=0.7, bass=0.7, energy=0.8),
         dict(label='Verse', bars=8, bpm=60, pattern='doom', lufs=-11, bright=0.4, bass=0.8, energy=0.5),
         dict(label='Outro', bars=8, bpm=60, pattern='none', lufs=-28, bright=0.2, bass=0.2, energy=0.05)]


def by_label(res, info):
    return {r['label']: r for r in res['sections']}


# ====================================================================================== the metal song
info, arrays = make_song(METAL, 'metal')
res = feel.compute(info, arrays)
S = by_label(res, info)
exp = {'Intro': None, 'Drop': 1.0, 'Break': 0.5, 'Groove': 1.0, 'Main': 2.0, 'Verse': 1.0}
for lab, f in exp.items():
    if f is None:
        continue
    r = S[lab]
    check('metal song: %s (%s) %s' % (lab, info['_rows'][[x['label'] for x in info['_rows']].index(lab)]['pattern'],
                                      r['text']), r['factor'] == f, r['factor'], r.get('why'))
check('the half-time breakdown reads "tracked 220 BPM, feels like 110, half time"',
      S['Break']['text'] == 'tracked 220 BPM, feels like 110, half time', S['Break']['text'])
check('the double-time part reads "tracked 90 BPM, feels like 180, double time"',
      S['Main']['text'] == 'tracked 90 BPM, feels like 180, double time', S['Main']['text'])
check('the blast beat stays as tracked (220; snare every half beat, too fast to double)',
      S['Drop']['text'] == 'tracked 220 BPM, feels like 220', S['Drop']['text'])
check('doom at 60 stays 60 (half would be 30)', S['Verse']['felt'] == 60.0, S['Verse']['felt'])
check('the drumless intro and outro follow their neighbours or stay as tracked',
      S['Intro']['factor'] in (1.0, 0.5) and S['Outro']['factor'] in (1.0, 0.5), S['Intro']['factor'],
      S['Outro']['factor'])
I = res['channels']['intensity']
m = {lab: S[lab]['intensity'] for lab in S}
check('intensity: the blast beat is the most intense, the intro and outro the least',
      m['Drop'] == max(m.values()) and min(m['Intro'], m['Outro']) == min(m.values()), m)
check('intensity: blast > double-time punk > rock groove > doom', m['Drop'] > m['Main'] > m['Groove'] > m['Verse'],
      m)
check('intensity: the half-time breakdown sits between the blast and the intro',
      m['Intro'] < m['Break'] < m['Drop'], m['Break'])
check('intensity runs 0..1 over the song (Song scale: its 5th..95th percentile)',
      float(I.min()) >= 0.0 and float(I.max()) <= 1.0 and np.percentile(I, 3) < 0.05 and np.percentile(I, 97) > 0.95,
      float(np.percentile(I, 3)), float(np.percentile(I, 97)))
step = float(np.abs(np.diff(I)).max())
check('intensity is smooth: at most %.3f a frame' % step, step < 0.09, step)
# within the steady blast (a second in, a second before the end) it barely moves
r = S['Drop']
a, b = int((r['start'] + 2.0) * FPS), int((r['end'] - 2.0) * FPS)
seg = I[a:b]
check('...and it does not jitter inside a steady part (range %.3f over the blast)' % float(np.ptp(seg)),
      float(np.ptp(seg)) < 0.08, float(np.ptp(seg)))
r = S['Drop']
k0 = int(r['start'] * FPS)
up = np.where(I[k0:] >= 0.8 * float(np.median(I[k0 + 2 * FPS:k0 + 6 * FPS])))[0]
check('...and rises to 80 %% of the blast within 1.5 s of it starting (%.2f s)' % (up[0] / FPS if len(up) else 99),
      len(up) and up[0] / FPS < 1.5)

# the feel channels
fch, fbar = res['channels']['feel'], res['channels']['feel_bar']
for lab, f in (('Break', 0.5), ('Main', 2.0), ('Groove', 1.0)):
    r = S[lab]
    mid = int(0.5 * (r['start'] + r['end']) * FPS)
    check('feel channel = %g in the %s' % (f, lab), abs(float(fch[mid]) - f) < 1e-6, float(fch[mid]))
dmax = float(np.abs(np.diff(fch)).max())
check('feel eases where it changes (at most %.3f a frame)' % dmax, dmax <= 1.5 / (feel.EASE * FPS) + 1e-6, dmax)
bar = arrays['ch_bar'].astype(np.float64)
r = S['Break']
a, b = int((r['start'] + 1) * FPS), int((r['end'] - 1) * FPS)
sl = (fbar[b] - fbar[a]) / max(bar[b] - bar[a], 1e-9)
check('feel_bar counts half a bar a bar in the half-time breakdown (%.3f)' % sl, abs(sl - 0.5) < 0.01, sl)
r = S['Main']
a, b = int((r['start'] + 1) * FPS), int((r['end'] - 1) * FPS)
sl = (fbar[b] - fbar[a]) / max(bar[b] - bar[a], 1e-9)
check('...and two bars a bar in the double-time part (%.3f)' % sl, abs(sl - 2.0) < 0.02, sl)
check('feel_bar never runs backwards', float(np.diff(fbar.astype(np.float64)).min()) >= -1e-4)
z0 = int(np.argmin(np.abs(bar)))
check('feel_bar is 0 on bar 1', abs(float(fbar[z0])) < 0.05, float(fbar[z0]))

# deterministic
res2 = feel.compute(info, arrays)
same = all(np.array_equal(res['channels'][k], res2['channels'][k]) for k in res['channels']) and \
    [u['factor'] for u in res['units']] == [u['factor'] for u in res2['units']]
check('the same song gives exactly the same channels and feel again', same)

# an override: the breakdown set to As tracked, the others unchanged
ov = {feel._key(S['Break']['start']): 1.0}
res3 = feel.compute(info, arrays, {'overrides': ov})
S3 = by_label(res3, info)
check('an override (the breakdown As tracked) sticks: tracked 220, feels like 220',
      S3['Break']['factor'] == 1.0 and S3['Break'].get('override') == 1.0, S3['Break']['text'])
check('...and the other sections keep their feel', all(S3[k]['factor'] == S[k]['factor'] for k in S if k != 'Break'))
ov = {feel._key(S['Groove']['start']): 0.5}
res4 = feel.compute(info, arrays, {'overrides': ov})
check('an override can make the rock groove half time ("feels like 60")',
      by_label(res4, info)['Groove']['text'] == 'tracked 120 BPM, feels like 60, half time',
      by_label(res4, info)['Groove']['text'])
check('a section found by its start time within a quarter second', feel.lookup({'12.30': 2.0}, 12.4) == 2.0 and
      feel.lookup({'12.30': 2.0}, 12.6) is None)

# neighbours: a one-bar tempo-map part inside the groove, and a two-bar fill inside the breakdown
parts = list(METAL)
parts = parts[:3] + [dict(parts[3], bars=7), dict(parts[3], bars=1, bpm=124), dict(parts[3], bars=8)] + parts[4:]
parts[2] = dict(parts[2], bars=7)
parts.insert(3, dict(METAL[2], bars=2, pattern='fill'))
parts.insert(4, dict(METAL[2], bars=7))
info_n, arrays_n = make_song(parts, 'metal with slivers')
# one section each for the groove (its three tempo parts) and the breakdown (with its fill)
secs = []
for s in info_n['sections']:
    if secs and secs[-1]['label'] == s['label']:
        secs[-1]['end'] = s['end']
    else:
        secs.append(dict(s))
info_n['sections'] = secs
resn = feel.compute(info_n, arrays_n)
Sn = by_label(resn, info_n)
fill_units = [u for u in resn['units'] if u['section'] == [s['label'] for s in secs].index('Break')]
check('a 2-bar fill (snare every half beat) inside the half-time breakdown does not flip it',
      all(u['factor'] == 0.5 for u in fill_units), [(round(u['start'], 1), u['factor']) for u in fill_units])
g_units = [u for u in resn['units'] if u['section'] == [s['label'] for s in secs].index('Groove')]
check('a 1-bar tempo part (124 BPM) inside the groove keeps the groove\'s feel (%d parts)' % len(g_units),
      len(g_units) >= 3 and all(u['factor'] == 1.0 for u in g_units), [(u['bpm'], u['factor']) for u in g_units])

# ====================================================================================== other styles
dnb, a_dnb = make_song([dict(label='Drop', bars=32, bpm=174, pattern='dnb', lufs=-8, bright=0.7, bass=0.9,
                             energy=1.0)], 'dnb')
r = feel.compute(dnb, a_dnb)['sections'][0]
check('drum & bass at 174 with ghost notes: as tracked (backbeat on 2 and 4)', r['factor'] == 1.0, r['text'],
      r.get('why'))
dub, a_dub = make_song([dict(label='Drop', bars=32, bpm=140, pattern='dub', lufs=-8, bright=0.7, bass=0.9,
                             energy=1.0)], 'dubstep')
r = feel.compute(dub, a_dub)['sections'][0]
check('dubstep at 140 (snare on 3): "feels like 70, half time"', r['text'] == 'tracked 140 BPM, feels like 70, half time',
      r['text'], r.get('why'))
rock, a_rock = make_song([dict(label='Verse', bars=32, bpm=128, pattern='rock', lufs=-9, energy=0.6)], 'rock')
r = feel.compute(rock, a_rock)['sections'][0]
check('a rock beat at 128: as tracked', r['text'] == 'tracked 128 BPM, feels like 128', r['text'])
seven, a_seven = make_song([dict(label='Verse', bars=8, bpm=120, pattern='rock', lufs=-9),
                            dict(label='Main', bars=16, bpm=120, pattern='rock', lufs=-9, num=7, den=8),
                            dict(label='Outro', bars=8, bpm=120, pattern='rock', lufs=-9)], '7/8')
r7 = feel.compute(seven, a_seven)
check('a 7/8 part (its beats are eighths) is measured in quarter notes: as tracked',
      [x['factor'] for x in r7['sections']] == [1.0, 1.0, 1.0], [x['text'] for x in r7['sections']])
ds, a_ds = make_song(METAL, 'metal, DrumSep pieces', piece_source='PIECES')
check('with DrumSep\'s pieces the snare counts at full weight', feel.snare_trust(ds) == 1.0 and
      feel.snare_trust(info) == 0.8)
rds = by_label(feel.compute(ds, a_ds), ds)
check('...and the feel comes out the same', all(rds[k]['factor'] == S[k]['factor'] for k in S))
nod, a_nod = make_song([dict(label='Intro', bars=16, bpm=100, pattern='none', lufs=-20),
                        dict(label='Main', bars=16, bpm=100, pattern='none', lufs=-12)], 'no drums')
rn = feel.compute(nod, a_nod)
check('a song without drums: intensity from the other inputs, the feel as tracked',
      'drums' not in rn['have'] and 'onsets' in rn['have'] and all(x['factor'] == 1.0 for x in rn['sections']) and
      rn['sections'][1]['intensity'] > rn['sections'][0]['intensity'], rn['have'],
      [x['intensity'] for x in rn['sections']])

# ====================================================================================== Song vs Absolute
quiet, a_quiet = make_song(METAL, 'metal, quieter', loud_offset=-14.0, strength_scale=0.6, seed=7)
for k in ('wave_mix',):
    a_quiet[k] = (a_quiet[k].astype(np.float32) * 0.2).astype(np.float16)
r_song = feel.compute(quiet, a_quiet, {'norm': 'SONG'})
r_abs = feel.compute(quiet, a_quiet, {'norm': 'ABSOLUTE'})
r_abs0 = feel.compute(info, arrays, {'norm': 'ABSOLUTE'})
qs = {r['label']: r['intensity'] for r in r_song['sections']}
check('Song scale: a quieter mix of the same song gets about the same intensity per section',
      all(abs(qs[k] - m[k]) < 0.15 for k in m), {k: (round(qs[k], 2), round(m[k], 2)) for k in m})
qa = float(np.mean(r_abs['channels']['intensity']))
la = float(np.mean(r_abs0['channels']['intensity']))
check('Absolute scale: the quieter mix is less intense overall (%.2f vs %.2f)' % (qa, la), qa < la - 0.1, qa, la)
ra = {r['label']: r['intensity'] for r in r_abs0['sections']}
check('Absolute scale keeps the order: blast > groove > intro', ra['Drop'] > ra['Groove'] > ra['Intro'], ra)

# ====================================================================================== the inputs
ot = feel.mix_onsets(arrays['wave_mix'], SR)
true_t = np.sort(np.concatenate([np.asarray(t) for t, _s in info['_hits'].values() if len(t)]))
true_t = true_t[np.concatenate([[True], np.diff(true_t) > 0.045])]
got = np.searchsorted(ot, true_t)
near = np.minimum(np.abs(ot[np.clip(got, 0, len(ot) - 1)] - true_t), np.abs(ot[np.clip(got - 1, 0, len(ot) - 1)] - true_t))
r_g = float(np.mean(near < 0.02))
check('mix onsets: %d found for %d bursts, %.0f %% of the bursts within 20 ms' % (len(ot), len(true_t), 100 * r_g),
      r_g > 0.85 and len(ot) < 1.25 * len(true_t), len(ot), len(true_t))
L = feel.short_term_lufs(np.r_[np.full(100, -20.0), np.full(100, -8.0)], 20 * FPS, FPS)
t_half = (np.where(L > -11.0)[0][0] + 0.5) / FPS
check('short-term loudness: -20 then -8 LUFS reads -20 / -8 and changes over about 3 s around the step (%.2f s)' %
      t_half, abs(L[2 * FPS] + 20) < 0.01 and abs(L[18 * FPS] + 8) < 0.01 and 9.0 < t_half < 11.2, t_half)
rc = feel.rate_curve(np.arange(0, 20, 0.25), 1.0, FPS, 20 * FPS)
check('a steady 4 hits a second reads 4 a second', abs(float(rc[10 * FPS]) - 4.0) < 0.05, float(rc[10 * FPS]))
ev, _ = feel.merged_events({'kick': (np.array([1.0, 2.0]), np.array([1.0, 1.0])),
                            'hats': (np.array([1.01, 1.5]), np.array([1.0, 1.0]))})
check('a kick and a hat 10 ms apart are one moment', len(ev) == 3, ev)

# ====================================================================================== the comparison and the fit
rows = res['sections']
marks = {'Intro': 'SLOW', 'Drop': 'FAST', 'Break': 'SLOW', 'Groove': 'MEDIUM', 'Main': 'FAST', 'Verse': 'SLOW',
         'Outro': 'SLOW'}
mk = {feel._key(r['start']): marks[r['label']] for r in rows}
rc_ = feel.compute(info, arrays, {'marks': mk})
rep = rc_['report']
check('the report counts %d marked sections, %d agree, rank correlation %s' % (rep['marked'], rep.get('agree', 0),
                                                                                rep.get('rho')),
      rep['marked'] == 7 and rep.get('rho') is not None and rep['rho'] > 0.5, rep)
fit = rep.get('fit') or {}
w_new = fit.get('weights') or {}
check('the fit suggests weights that put the half-time breakdown lower', bool(w_new) and
      by_label(feel.compute(info, arrays, {'weights': w_new}), info)['Break']['intensity'] < m['Break'],
      w_new, fit.get('changes'))
check('...that agree with the marks at least as well (%s -> %s of 7)' % (rep.get('agree'),
                                                                          (fit.get('after') or {}).get('agree')),
      (fit.get('after') or {}).get('agree', -1) >= rep.get('agree', 0), fit.get('after'))
check('...and say which weights to change: %s' % feel.suggestion_text(fit.get('changes')), bool(fit.get('changes')))
check('the fit keeps every weight 0 or more and they add up to 1',
      bool(w_new) and min(w_new.values()) >= 0.0 and abs(sum(w_new.values()) - 1.0) < 1e-3, w_new)
few = feel.fit_weights([dict(r, mark='FAST') for r in rows[:2]], feel.WEIGHTS)
check('fewer than 3 marks (or only one kind): no fit', few == (None, None))
A = np.array([[1.0, 0.0], [0.0, 1.0], [1.0, 1.0]])
x = feel.nnls(A, np.array([2.0, -1.0, 1.0]))
check('non-negative least squares: the negative coefficient is held at 0', abs(x[1]) < 1e-9 and abs(x[0] - 1.5) < 1e-6,
      x)
check('rank correlation', abs(feel.spearman([1, 2, 3, 4], [10, 20, 30, 40]) - 1.0) < 1e-9 and
      abs(feel.spearman([1, 2, 3, 4], [4, 3, 2, 1]) + 1.0) < 1e-9)

# ====================================================================================== wiring helpers
class _S:
    def __init__(self, sec):
        self.s = sec

    def native_seconds(self):
        return self.s


sh = _S(3.75)                   # a 90-frame shot: 2 bars at 128
bar_s = 4 * 60.0 / 128.0
check('Bars per Lap Auto at the shot\'s own speed: 2 bars at 128', RT.auto_bars(sh, bar_s) == 2.0)
check('...felt at half time: 4 bars', RT.auto_bars(sh, bar_s, speed=0.5) == 4.0, RT.auto_bars(sh, bar_s, speed=0.5))
check('...felt at double time: 1 bar', RT.auto_bars(sh, bar_s, speed=2.0) == 1.0)
check('...the felt speed of a section: feel x intensity (half time, calm 0.25 -> %.2f)' % RT.felt_speed(0.5, 0.25),
      abs(RT.felt_speed(0.5, 0.25) - 0.5 * 2 ** (-0.25)) < 1e-9 and RT.felt_speed(1.0, 0.5) == 1.0)
pool = shots.AUTO['Verse']
picks = [shots.auto_pick('Verse', t, 0) for t in ('low', 'mid', 'high')]
check('Auto Shots by intensity: a calm, a medium and a frantic verse get different shots %s' % picks,
      len(set(picks)) == 3 and all(p in shots.AUTO_ALL for p in picks), picks)
check('...a frantic verse gets a frantic shot', shots.AUTO_TIER.get(picks[2]) == 'high', picks[2])
check('...and the pick is the label\'s first shot of that tier', picks[0] == next(
    c for c in pool if shots.AUTO_TIER.get(c) == 'low'), picks[0])
seq = [shots.auto_pick('Drop', 'high', k) for k in range(4)]
check('...turns go round the label\'s shots of that tier without repeating at once', all(
    a != b for a, b in zip(seq, seq[1:])), seq)
check('every Auto Shots shot has an intensity tier', all(c in shots.AUTO_TIER for v in shots.AUTO.values() for c in v),
      [c for v in shots.AUTO.values() for c in v if c not in shots.AUTO_TIER])

print('RESULT pass %d fail %d' % (RES['pass'], RES['fail']))
