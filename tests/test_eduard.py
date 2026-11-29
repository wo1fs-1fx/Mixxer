"""Eduard cameras in plain Python (bpmcams/eduard.py): his cut timing and his camera moves, ported from the /eduard
skill's kit (Eduard Lab, kit 2026-10-20.7), at Mixxer's 24 fps.

  the cut plan: shot lengths by section (drops 6, 8, 4, 6, 8, 4 beats; verses 8, 6; intros, breaks, outros 8), a
  build's 8s ending 4, 2, 1, 1 on the drop, the drop's first shot the punch, never the same move twice in a row,
  the direction the other way each shot, every cut on a whole beat (a pickup at the song's start kept whole);
  his moves: every one of the 14 finite, above the floor, framed round the subject, the right lens, his numbers
  (the punch's lunge, the whip's 150 degrees a second settling, a rush from up to 4 R to 1.15 R, the skim and the
  underbelly on the floor, the build's push speeding up), the tilt's sway turning on beats, the shake;
  telemetry of a 20-bar plan at 140 BPM (intro, build, drop, break, as the kit's test song) against his ranges.

    python3 test_eduard.py [src_dir]
"""
import math
import os
import sys

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src')
sys.path.insert(0, SRC)
from mixxer import bpmcams as BC  # noqa: E402
from mixxer.bpmcams import eduard as ED  # noqa: E402

RES = {'pass': 0, 'fail': 0}
FPS = 24.0


def check(name, ok, *info):
    RES['pass' if ok else 'fail'] += 1
    print('PASS' if ok else 'FAIL', name, *info, flush=True)


# ====================================================================================== the cut plan
secs = [dict(kind='intro', k0=-1.6, k1=16), dict(kind='build', k0=16, k1=32), dict(kind='drop', k0=32, k1=64,
                                                                                    punch=True),
        dict(kind='brk', k0=64, k1=80), dict(kind='verse', k0=80, k1=112), dict(kind='outro', k0=112, k1=127.4)]
P = ED.cut_plan(secs, seed=11)
by = {}
for s in P:
    by.setdefault(s['sec'], []).append(s)
lens = {i: [round(s['k1'] - s['k0'], 3) for s in v] for i, v in by.items()}
check('back to back over every stretch, from its start to its end', all(abs(P[j + 1]['k0'] - P[j]['k1']) < 1e-9
                                                                         for j in range(len(P) - 1)) and
      P[0]['k0'] == -1.6 and P[-1]['k1'] == 127.4, P[0]['k0'], P[-1]['k1'])
check('every cut on a whole beat (the song\'s start and end as they are)', all(abs(s['k0'] - round(s['k0'])) < 1e-9
                                                                               for s in P[1:]), lens)
check('intro: 8-beat shots (the pickup at the song\'s start joins the first, a leftover beat the last)',
      lens[0] == [8.6, 9.0], lens[0])
check('a leftover beat joins the shot before it (the kit\'s _fill wrote it one shot further back)',
      ED.fill([8], 33) == [8, 8, 8, 9] and ED.fill([6, 8, 4, 6, 8, 4], 33) == [6, 8, 4, 6, 9] and
      sum(ED.fill([6, 8, 4, 6, 8, 4], 33)) == 33, ED.fill([6, 8, 4, 6, 8, 4], 33))
check('build: 8s, then 4, 2, 1, 1 into the drop', lens[1] == [8.0, 4.0, 2.0, 1.0, 1.0], lens[1])
check('drop: 6, 8, 4, 6, 8 and what is left (his 6, 8, 4, 6, 8, 4)', lens[2] == [6.0, 8.0, 4.0, 6.0, 8.0], lens[2])
check('break 8s, verse 8 and 6 in turn, outro 8s (the last runs to the song\'s end)',
      lens[3] == [8.0, 8.0] and lens[4] == [8.0, 6.0, 8.0, 6.0, 4.0] and lens[5] == [8.0, 7.4], lens[3], lens[4],
      lens[5])
check('the drop\'s first shot is the punch, no other', by[2][0]['code'] == 'ED2' and
      sum(1 for s in P if s['code'] == 'ED2') == 1)
check('never the same move twice in a row', all(P[j]['code'] != P[j + 1]['code'] for j in range(len(P) - 1)),
      [s['code'] for s in P])
check('the direction the other way each shot', all(P[j]['dir'] == -P[j + 1]['dir'] for j in range(len(P) - 1)))
pools = {k: set(ED.CODE_OF[m] for m, _w in v) for k, v in ED.POOLS.items()}
check('each shot\'s move from its section\'s pool (his weights; an outro after its one move: the verse pool)',
      all(s['code'] in pools[s['kind']] or s['code'] == 'ED2' or
          (pools[s['kind']] <= {P[j - 1]['code']} and s['code'] in pools['verse']) for j, s in enumerate(P)))
check('the same song plans the same (a seed per song)', ED.cut_plan(secs, seed=11) == P and
      ED.cut_plan(secs, seed=12) != P)
check('his section kinds from Mixxer\'s labels and paces', [ED.kind_of(lab, c) for lab, c in (
    ('Drop', 0), ('Build', 2), ('Intro', 2), ('Outro', 1), ('Break', 2), ('Bridge', 1), ('Main', 2), ('Chorus', 1),
    ('Groove', 0), ('Verse', 1))] == ['drop', 'build', 'intro', 'outro', 'brk', 'brk', 'drop', 'verse', 'brk',
                                      'verse'])
short = ED.cut_plan([dict(kind='build', k0=0, k1=6), dict(kind='drop', k0=6, k1=7, punch=True)])
check('a short build: 2, 1, 1 at its end; a one-beat drop: one punch', [round(s['k1'] - s['k0']) for s in short] ==
      [2, 2, 1, 1, 1] and short[-1]['code'] == 'ED2', [(s['k0'], s['k1'], s['code']) for s in short])

# ====================================================================================== the moves
BOX = (4.4, 1.7, 2.8)                      # the KX033's box
R, H = ED.subject_of(BOX)
bpm = 140.0
beat = 60.0 / bpm
bar = 4 * beat


def frames_of(beats):
    return int(round(beats * beat * FPS))


bad = {}
for code in ED.codes():
    for kind in ('intro', 'build', 'drop', 'brk'):
        n = frames_of(8)
        p = ED.plan(code, BOX, FPS, n, 1.0, dict(kind=kind, pos_in=0.5, span=8 * bar, bar=bar, seed=5, dir=1))
        probs = []
        for f in range(0, n + 2):
            pos, look, roll, lens = p.state(f)
            vals = list(pos) + list(look) + [roll, lens]
            if not all(math.isfinite(v) for v in vals):
                probs.append('not finite at %d' % f)
                break
            if pos[2] < 0.029 * H - 1e-9 and pos[2] < 0.03 - 1e-9:
                probs.append('under the floor at %d (%.3f)' % (f, pos[2]))
                break
            r = math.hypot(pos[0], pos[1])
            if r < 1.0 * R - 1e-6 or r > 7.5 * R:
                probs.append('%.2f R out at %d' % (r / R, f))
                break
            if math.sqrt(sum(v * v for v in look)) < 1e-6:
                probs.append('no view at %d' % f)
                break
        if p.state(1)[3] not in (14.0, 15.0, 16.0, 18.0, 28.0):
            probs.append('lens %s' % p.state(1)[3])
        if probs:
            bad['%s %s' % (code, kind)] = probs
check('all 14 moves, in every kind of section: finite, above the floor, 1 to 7.5 R from the subject\'s axis (his '
      'framing 1.15-3.6 R, his pull-backs out to about 7), '
      'looking somewhere, on his lenses (14-28 mm)', not bad and len(ED.codes()) == 14, bad)


def dist_at(p, f):
    pos = p.state(f)[0]
    return math.hypot(pos[0], pos[1])


ctx = dict(kind='drop', pos_in=0.0, span=16 * bar, bar=bar, seed=3, dir=1)
pp = ED.plan('ED2', BOX, FPS, frames_of(8), 1.0, ctx)
d = [dist_at(pp, f) for f in range(1, pp.n + 1)]
rate1 = math.log(d[0] / d[1]) * FPS
rate0 = math.log(d[0] / d[int(0.25 * FPS)]) / 0.25
rate_late = math.log(d[int(1.5 * FPS)] / d[int(2.0 * FPS)]) / 0.5
check('Drop Punch: lunges in at about 4 x a second off the downbeat, dying with 0.35 s (%.2f /s on its first frame, '
      '%.2f over the first quarter second, %.2f by 1.5 s), from about 4.7 R to 1.15 R (%.1f R to %.2f R)' % (
          rate1, rate0, rate_late, d[0] / R, d[-1] / R),
      3.3 <= rate1 <= 4.0 and 2.6 <= rate0 <= 3.1 and rate_late <= 0.25 and 4.2 <= d[0] / R <= 5.0 and
      d[-1] / R < 1.3)
pw = ED.plan('ED6', BOX, FPS, frames_of(6), 1.0, dict(ctx, seed=4))
ang = [math.atan2(pw.state(f)[0][1], pw.state(f)[0][0]) for f in range(1, pw.n + 1)]
dang = [math.degrees(abs(math.atan2(math.sin(b - a), math.cos(b - a)))) * FPS for a, b in zip(ang, ang[1:])]
check('Orbit Whip: 150 degrees a second off the cut, down to about 22 x energy (35) by its end (%.0f -> %.0f deg/s), '
      'no jump on its first frame' % (dang[0], dang[-1]), 110 <= dang[0] <= 150 and 25 <= dang[-1] <= 45 and
      max(dang[:3]) <= 150, [round(x) for x in dang[:4]])
pr = ED.plan('ED3', BOX, FPS, frames_of(6), 1.0, dict(ctx, seed=6))
check('Rush In: from up to 4 R straight in to 1.15 R (%.2f R -> %.2f R)' % (dist_at(pr, 1) / R, dist_at(pr, pr.n + 1)
                                                                          / R),
      dist_at(pr, 1) <= 4.0 * R + 1e-6 and abs(dist_at(pr, pr.n + 1) / R - 1.15) < 0.02)
ps = ED.plan('ED7', BOX, FPS, frames_of(6), 1.0, dict(ctx, seed=7))
pu = ED.plan('ED8', BOX, FPS, frames_of(6), 1.0, dict(ctx, seed=8))
check('Ground Skim and Underbelly: on the floor (3 cm or 0.03 H up), 14 mm', all(abs(p.state(f)[0][2] -
                                                                                     max(0.03 * H, 0.03)) < 1e-9
                                                                                 for p in (ps, pu)
                                                                                 for f in (1, 10, 20)) and
      ps.state(1)[3] == 14.0 and pu.state(1)[3] == 14.0)
early = ED.plan('ED1', BOX, FPS, frames_of(8), 1.0, dict(kind='build', pos_in=0.0, span=16 * bar, bar=bar, seed=9))
late = ED.plan('ED1', BOX, FPS, frames_of(2), 1.0, dict(kind='build', pos_in=0.875, span=16 * bar, bar=bar, seed=9))


def push_rate(p, f0, f1):
    return math.log(dist_at(p, f0) / dist_at(p, f1)) / ((f1 - f0) / FPS)


q4 = early.n // 4
re_, rl_ = push_rate(early, 1, early.n), push_rate(late, 1, late.n)
a1, a4 = push_rate(early, 1, 1 + q4), push_rate(early, early.n - q4, early.n)
e1 = push_rate(late, late.n - late.n // 4, late.n)
check('Worm Push in a build: speeding up through each shot (%.2f -> %.2f /s), the shots near the drop (shorter) '
      'pushing faster (%.2f /s 8 beats out, %.2f in the last 2, %.2f at its end: his 0.3 -> 0.9 over a build)' % (
          a1, a4, re_, rl_, e1), a1 < a4 and 0.25 <= re_ < rl_ and rl_ >= 0.7 and 0.8 <= e1 <= 1.0)
sw = ED.plan('ED5', BOX, FPS, frames_of(8), 1.0, dict(kind='verse', pos_in=0, span=8 * bar, bar=bar, seed=2))
rolls = [sw.state(1 + k * 0.5)[2] for k in range(2 * frames_of(8))]
turns = [k for k in range(1, len(rolls) - 1) if (rolls[k] - rolls[k - 1]) * (rolls[k + 1] - rolls[k]) < 0]
tb = [(k * 0.5) / FPS / beat for k in turns]
check('the tilt sways over 2 bars and turns on a beat (%s beats in)' % [round(x, 2) for x in tb],
      len(turns) >= 1 and all(abs(x - round(x)) < 0.15 for x in tb), [round(x, 2) for x in tb])
pm = ED.plan('ED5', BOX, FPS, 100, 1.0, dict(kind='verse', seed=2, dir=-1))
p1 = ED.plan('ED5', BOX, FPS, 100, 1.0, dict(kind='verse', seed=2, dir=1))
check('dir -1 orbits the other way and tilts to the other side', (math.atan2(pm.state(50)[0][1], pm.state(50)[0][0]) -
                                                                   math.atan2(pm.state(1)[0][1], pm.state(1)[0][0]))
      * (math.atan2(p1.state(50)[0][1], p1.state(50)[0][0]) - math.atan2(p1.state(1)[0][1], p1.state(1)[0][0])) < 0)
lo = ED.plan('ED5', BOX, FPS, 100, 0.5, dict(kind='verse', seed=2))
check('Energy scales his: 0.5 orbits half as fast', abs(lo.info['energy'] - 0.5 * p1.info['energy']) < 1e-9 and
      lo.info['energy'] == 0.5)
check('his section energies (intro 0.7, verse 1, build 1 -> 2.2, drop 1.6, break and outro 0.6)',
      [ED.section_energy(k, 1.0) for k in ('intro', 'verse', 'build', 'drop', 'brk', 'outro')] ==
      [0.7, 1.0, 2.2, 1.6, 0.6, 0.6] and ED.section_energy('build', 0.0) == 1.0)
ph = ED.shake_phases(5)
idle = max(abs(math.degrees(ED.shake_angles(f, 0.0, ph)[0])) for f in range(200))
hit = max(abs(math.degrees(ED.shake_angles(f, 1.0, ph)[0])) for f in range(200))
check('his shake: about 0.15 degrees idle, about 1 more on a kick (%.2f, %.2f; x 1.6 at the sines\' peaks)' % (
    idle, hit), 0.15 <= idle <= 0.26 and 1.1 <= hit <= 1.9 and ED.shake_value(1, 1, 1, True) == 1.2)

# ====================================================================================== through BC (BPM camera path)
check('Eduard cameras in the BPM Cameras\' terms: found, named, not in the library, not fisheye, never dropped',
      BC.shot('ED6') is not None and BC.label('ED6') == 'ED6  Orbit Whip' and 'ED6' not in BC.codes() and
      not BC.is_fisheye('ED6') and not BC.dropped('ED6', 300) and BC.what('ED6').startswith('Whips'))
times = [k * beat for k in range(9)]
pb = BC.plan('ED7', times, [0, 4], 4, BOX, FPS, 1.0, 0.0, frames_of(8), ctx=dict(kind='drop', seed=1))
check('BC.plan builds them (cached), no cuts inside, no hits', pb.n == frames_of(8) and pb.cuts == [] and
      BC.hits(pb) == [] and BC.plan('ED7', times, [0, 4], 4, BOX, FPS, 1.0, 0.0, frames_of(8),
                                    ctx=dict(kind='drop', seed=1)) is pb)


# ====================================================================================== telemetry, like his
def box_hit(o, dvec):
    """Distance along a view ray to the subject's box or the floor (or the subject's centre)."""
    L, W, Hh = BOX
    lo_, hi_ = (-L / 2, -W / 2, 0.0), (L / 2, W / 2, Hh)
    t0, t1 = -1e9, 1e9
    for a in range(3):
        if abs(dvec[a]) < 1e-12:
            if o[a] < lo_[a] or o[a] > hi_[a]:
                t0, t1 = 1, 0
            continue
        ta, tb_ = (lo_[a] - o[a]) / dvec[a], (hi_[a] - o[a]) / dvec[a]
        t0, t1 = max(t0, min(ta, tb_)), min(t1, max(ta, tb_))
    if t1 >= max(t0, 0) and t1 > 0:
        return max(t0, 1e-3)
    if dvec[2] < -1e-6:
        return -o[2] / dvec[2]
    return math.sqrt(o[0] ** 2 + o[1] ** 2 + (o[2] - Hh / 2) ** 2)


song = [dict(kind='intro', k0=0, k1=16), dict(kind='build', k0=16, k1=32), dict(kind='drop', k0=32, k1=64,
                                                                                punch=True),
        dict(kind='brk', k0=64, k1=80)]
plan20 = ED.cut_plan(song, seed=7)
t_drop = 32 * beat


def kick_at(t):
    """A kick on every beat in the build and the drop, every second beat elsewhere (0.12 s decay, as his)."""
    k = t / beat
    hot = 16 <= k < 64
    step = 1 if hot else 2
    last = math.floor(k / step) * step
    return math.exp(-(t - last * beat) / 0.12)


samples, pk, axis = [], [], []
for i, s in enumerate(plan20):
    sec = song[s['sec']]
    n = int(round(s['k1'] * beat * FPS)) - int(round(s['k0'] * beat * FPS))
    c = dict(kind=s['kind'], pos_in=(s['k0'] - sec['k0']) / (sec['k1'] - sec['k0']),
             span=(sec['k1'] - sec['k0']) * beat, bar=bar, seed=100 + i, dir=s['dir'])
    p = ED.plan(s['code'], BOX, FPS, n, 1.0, c)
    phs = ED.shake_phases(100 + i)
    f0 = int(round(s['k0'] * beat * FPS))
    for f in range(1, n + 1):
        pos, look, roll, lens = p.state(f)
        q, _up = BC.view_quat(look, roll)
        t = (f0 + f - 1) / FPS
        hot = 32 <= t / beat < 64
        sv = ED.shake_value(kick_at(t), math.exp(-(t - t_drop) / (0.5 * bar)) if t >= t_drop else 0.0,
                            0.7 if hot else 0.3, hot)
        q = ED.qmul(q, ED.shake_quat(*ED.shake_angles(f0 + f - 1, sv, phs)))
        ln = math.sqrt(sum(v * v for v in look))
        dvec = tuple(v / ln for v in look)
        samples.append((i, pos, q, lens, box_hit(pos, dvec), (0.0, 0.0, H / 2)))
        axis.append((i, math.hypot(pos[0], pos[1])))
    if s['code'] == 'ED2':
        pk.append(len(samples) - n)
tel = ED.telemetry(samples, FPS)
his = ED.HIS
dur = plan20[-1]['k1'] * beat
cps = (len(plan20) - 1) / dur
check('20 bars at 140 BPM (intro, build, drop, break), 24 fps: %.2f cuts a second (his 0.28-0.5)' % cps,
      0.28 <= cps <= 0.6, len(plan20))
check('push like his: median %.2f /s (his 0.09-0.43), p90 %.2f (0.54-1.16), pushing or pulling %d %% of the time '
      '(59-91)' % (tel['push_median'], tel['push_p90'], round(100 * tel['moving_frac'])),
      0.09 <= tel['push_median'] <= 0.5 and 0.5 <= tel['push_p90'] <= 1.3 and 0.59 <= tel['moving_frac'] <= 0.95,
      tel)
check('roll like his: median %.1f deg/s (10-20), p90 %.1f (30-50)' % (tel['roll_median'], tel['roll_p90']),
      8 <= tel['roll_median'] <= 25 and 25 <= tel['roll_p90'] <= 60, tel)
check('the subject drifts like his (his shake on: 0.15 degrees, about 1 more on kicks): median %.2f of the frame\'s '
      'short side a second (his 9:16 frame widths: 0.05-0.12; the kit reads 0.13 exact), p90 %.2f (0.21-0.52)' % (
          tel['drift_median'], tel['drift_p90']),
      0.04 <= tel['drift_median'] <= 0.16 and 0.15 <= tel['drift_p90'] <= 0.6, tel)
reads = []
fpb = int(round(0.5 * FPS))
for st0 in pk:
    for ph_ in range(0, fpb, 2):
        best = None
        for k in range(3):
            a0 = st0 - ph_ + k * fpb
            v = []
            for j in range(a0, a0 + fpb):
                if st0 <= j < len(axis) - 1 and axis[j][0] == axis[j + 1][0]:
                    v.append((math.log(axis[j][1]) - math.log(axis[j + 1][1])) * FPS)
            if len(v) >= fpb // 2:
                v.sort()
                best = max(best if best is not None else -9.0, v[len(v) // 2])
        if best is not None:
            reads.append(best)
peak = sum(reads) / len(reads) if reads else 0.0
check('the drop lunge as his 0.5 s bins read it (on the distance to the subject\'s axis): %.2f /s (his 1.3-2.4)' %
      peak, 1.3 <= peak <= 2.4, len(reads))

print('RESULT pass %d fail %d' % (RES['pass'], RES['fail']))
