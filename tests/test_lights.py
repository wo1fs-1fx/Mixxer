"""Plain-Python test (numpy only) of the Lights: the drum presets and the library's catalogue, the song side's pure
parts (the clock: floor, never late; a stem the song lacks falling back to the grid, a 7/8 bar too; the toms' fill
order; phrases from the vocals' gate), and, when the engine is bundled (lights/beatlights.py), the approved plans:
every one of the 78 rebuilds exactly (tests/fixtures/beatlights_golden.json with the review band,
tests/beatlights_band.py), the flash cap, the grid templates answering the beats, and the copies matching the lab
(when the lab is on this computer).

    python3 test_lights.py <src_dir> [<Beat Lights lab>]
"""
import hashlib
import json
import math
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'src')
LAB = os.path.expanduser(sys.argv[2] if len(sys.argv) > 2 else '~/Desktop/Beat Lights')
sys.path.insert(0, os.path.abspath(SRC))
sys.path.insert(0, HERE)
from mixxer.lights import catalog, presets  # noqa: E402
from mixxer.lights import song as SG  # noqa: E402

RES = {'pass': 0, 'fail': 0, 'skip': 0}


def check(name, ok, *info):
    RES['pass' if ok else 'fail'] += 1
    print('PASS' if ok else 'FAIL', name, *info, flush=True)


def skip(name, why):
    RES['skip'] += 1
    print('SKIP', name, '(%s)' % why, flush=True)


CODES = ['L%d' % k for k in range(1, 24)] + ['K1', 'K2', 'K3']
TRIGGERS = ('OWN', 'CAMERA', 'KICK', 'SNARE', 'HATS', 'TOMS', 'CYMBALS', 'BASS', 'GUITAR', 'KEYS', 'OTHER')

# ---------------------------------------------------------------------------------------- the drum presets
ids = [p[0] for p in presets.PRESETS]
check('nine drum presets, D1-D9, each named once', ids == ['D%d' % k for k in range(1, 10)] and
      len({p[1] for p in presets.PRESETS}) == 9, ids)
check('each preset is a reviewed template or kit with a trigger a block knows', all(
    p[2] in CODES and presets.fields_for(p[0])['trigger'] in TRIGGERS for p in presets.PRESETS))
check('Kick Flash: Ring Flash (L1) on the kicks; Snare Backlight: Halo (L3) on the snares',
      presets.fields_for('D2') == {'code': 'L1', 'preset': 'D2', 'trigger': 'KICK'} and
      presets.fields_for('D3') == {'code': 'L3', 'preset': 'D3', 'trigger': 'SNARE'})
check('the drum kit preset is the K1 kit on its own stems', presets.fields_for('D9') == {
    'code': 'K1', 'preset': 'D9', 'trigger': 'OWN'})
check('a preset\'s trigger only on a grid template (stem templates and kits keep their own)', all(
    presets.fields_for(p[0])['trigger'] == 'OWN' or p[2] in ('L1', 'L3', 'L4', 'L5', 'L6', 'L7', 'L15', 'L21', 'L23')
    for p in presets.PRESETS))
check('the library\'s Drums: the presets in order', [e['id'] for e in catalog.entries('DRUMS')] == ids)
found = {e['id'] for e in catalog.search('snare')}
check('the search: "snare" finds the snare presets', {'D3', 'D4', 'D5'} <= found, sorted(found))
check('the groups: Drums first, All last', catalog.GROUPS[0][0] == 'DRUMS' and catalog.GROUPS[-1][0] == 'ALL')

# ---------------------------------------------------------------------------------------- the clock
fps = 24.0
late = 0
for k in range(5000):
    t = k * 0.0137
    f = SG.frame_index(t, fps)
    if f / fps > t + 1e-9:
        late += 1
check('a hit lands on the frame at or before its sound (5000 times: none late, at most a frame early)', late == 0 and
      all(0 <= k * 0.0137 - SG.frame_index(k * 0.0137, fps) / fps < 1 / fps + 1e-9 for k in range(5000)))
check('...and exactly on its frame when it falls on one (5/24 s: frame 5, not 4)', SG.frame_index(5 / 24.0, fps) == 5
      and SG.frame_index(1.0, 30.0) == 30)
rounds_late = sum(1 for k in range(5000) if round(k * 0.0137 * fps) / fps > k * 0.0137 + 1e-9)
check('(rounding, as frame_at does, would put about half of them a frame late)', rounds_late > 1500, rounds_late)

# ---------------------------------------------------------------------------------------- fallbacks on the grid
beat = 0.5
times = [k * beat for k in range(16)]                 # four 4/4 bars
downs = [0, 4, 8, 12]
kick = SG.grid_fallback(times, downs, 'kick')
snare = SG.grid_fallback(times, downs, 'snare')
hats = SG.grid_fallback(times, downs, 'hats')
check('no kick in the song: on beats 1 and 3 (the downbeat strongest)', [t for t, _s in kick] == [
    t for i, t in enumerate(times) if i % 4 in (0, 2)] and kick[0][1] == 1.0 and kick[1][1] < 1.0)
check('no snare: on beats 2 and 4', [t for t, _s in snare] == [t for i, t in enumerate(times) if i % 4 in (1, 3)])
check('no hats: on the 8ths', len(hats) == 2 * len(times) - 1 and all(
    abs(b[0] - a[0] - beat / 2) < 1e-9 for a, b in zip(hats[:-1], hats[1:])))
# a tempo map with a 7/8 bar: the kick starts again on each bar line
t78 = [k * beat for k in range(4 + 7 + 4)]
d78 = [0, 4, 11]
k78 = [round(t / beat) for t, _s in SG.grid_fallback(t78, d78, 'kick')]
check('a 7/8 bar: the kick on its 1, 3, 5 and 7, then on 1 again at the next bar line', k78 == [0, 2, 4, 6, 8, 10, 11,
                                                                                               13], k78)
check('bass and guitar with no stem: on the beats', len(SG.grid_fallback(times, downs, 'bass')) == len(times) and
      len(SG.grid_fallback(times, downs, 'guitar')) == len(times))

# ---------------------------------------------------------------------------------------- the toms, the vocals
fill = [(4.0 + 0.12 * k, 0.8) for k in range(6)] + [(6.0, 0.6)]
tm = SG.toms_in_fills(fill)
check('the toms: a fill runs high to low (thirds), a lone hit is the middle tom', [x[2] for x in tm] == [
    0, 0, 1, 1, 2, 2, 1] and all(abs(x[1] - min(1.0, 0.45 + 0.55 * w)) < 1e-9 for x, (_t, w) in zip(tm, fill)),
      [x[2] for x in tm])
gate = [0] * 24 + [1] * 48 + [0] * 4 + [1] * 30 + [0] * 30 + [1] * 8 + [0] * 24
ph = SG.phrases_from_gate(gate, fps, beat_s=0.5)
check('phrases from the vocals\' gate: a gap under half a beat joined, a span under a beat dropped',
      len(ph) == 1 and abs(ph[0][0] - 1.0) < 1e-9 and abs(ph[0][1] - (24 + 48 + 4 + 30) / fps) < 1e-9,
      [(round(a, 3), round(e, 3)) for a, e in ph])

# ---------------------------------------------------------------------------------------- the engine
BL = catalog.engine()
if BL is None:
    skip('the engine\'s plans', 'the engine is not bundled yet')
else:
    from mixxer import lights as LP
    print('engine', getattr(BL, 'VERSION', '?'), 'bundled', LP.ENGINE_VERSION, flush=True)
    path = os.path.join(SRC, 'mixxer', 'lights', 'beatlights.py')
    md5 = hashlib.md5(open(path, 'rb').read()).hexdigest()
    check('the bundled engine is the one lights/__init__.py names', md5 == LP.ENGINE_MD5 and
          str(getattr(BL, 'VERSION', '')) == LP.ENGINE_VERSION, md5, LP.ENGINE_MD5)
    lab_lib = os.path.join(LAB, 'lib')
    if os.path.isdir(lab_lib):
        for f in ('beatlights.py', 'flashmeter.py'):
            a = hashlib.md5(open(os.path.join(lab_lib, f), 'rb').read()).hexdigest()
            b = hashlib.md5(open(os.path.join(SRC, 'mixxer', 'lights', f), 'rb').read()).hexdigest()
            check('%s: the copy matches the lab\'s' % f, a == b, a, b)
    else:
        skip('the copies match the lab', 'no lab on this computer')
    check('the catalogue: L1-L23 and the kits K1-K3', set(getattr(BL, 'CATALOG', {})) == set(CODES[:23]) and
          set(getattr(BL, 'KITS', {})) == set(CODES[23:]), sorted(getattr(BL, 'CATALOG', {})))
    check('every template and kit in the library\'s groups', all(
        catalog.template(c) is not None for c in CODES), [c for c in CODES if catalog.template(c) is None])
    gold_p = os.path.join(HERE, 'fixtures', 'beatlights_golden.json')
    try:
        import beatlights_band as BA
    except Exception:
        BA = None
    if not os.path.exists(gold_p) or BA is None:
        skip('the approved plans', 'no golden fixture or review band in tests/')
    else:
        G = json.load(open(gold_p))

        def over_of(code, variant):
            v = variant or ''
            if code == 'L6' and 'depth' in v:
                return {'depth': float(v.split('depth ')[1].split()[0])}
            if code == 'L5' and 'every 2nd' in v:
                return {'every_beat': False}
            return {}
        bad, plans, songs = [], {}, {}
        for key, g in sorted(G['plans'].items()):
            code, pace = key.rsplit('_', 1)
            pace = int(pace)
            var = 'drop' if code == 'L20' else 'band'
            s = songs.get((pace, var)) or songs.setdefault((pace, var), BA.song(pace, var))
            p = BL.build(code, BL.Grid.steady(pace, bars=s['bars']), pace=pace, n=s['n_frames'], stems=s['stems'],
                         **over_of(code, g.get('variant')))
            plans[key] = (p, s)
            if [[f + 1, k] for f, k in p.hits] != g['hits'] or (p.steps or []) != (g['steps'] or []) or \
                    p.report() != g['report']:
                bad.append(key)
        check('golden: all %d approved plans rebuild exactly (hits, steps, the cap\'s report)' % len(G['plans']),
              len(G['plans']) == 78 and not bad, bad[:8])
        # the cap: big hits 9 frames apart at least (0.375 s at 24 fps), L5 at 240 the one exception
        capbad = []
        for key, (p, s) in plans.items():
            fr = sorted({f for f, k in p.hits if str(k).startswith('big')})
            gaps = [b - a for a, b in zip(fr[:-1], fr[1:])]
            if gaps and min(gaps) < 9 and key != 'L5_240':
                capbad.append((key, min(gaps)))
        check('the flash cap: big hits at least 9 frames apart in every plan (L5 at 240 the exception)', not capbad,
              capbad[:6])
        # the grid templates answer every beat at 60 and 120, every second beat at 240
        mv = []
        for code in ('L1', 'L3', 'L4', 'L5', 'L6', 'L7', 'L8', 'L15', 'L19', 'L21', 'L23'):
            for pace in (60, 120, 240):
                p, s = plans['%s_%d' % (code, pace)]
                hit_f = {f for f, _k in p.hits}
                step = 60.0 / pace * (2 if pace == 240 else 1)
                beats = [int(math.floor(k * step * 24.0 + 1e-6)) for k in range(int(s['n_frames'] / 24.0 / step))]
                miss = [f for f in beats if f not in hit_f]
                if miss:
                    mv.append(('%s_%d' % (code, pace), miss[:3]))
        check('the grid templates answer every beat (every second beat at 240)', not mv, mv[:6])
        # attack: weigh each light by E x its rig's multiplier x the plan's gain; on every big hit's frame the
        # biggest rise (or the biggest change) of frames f-1 .. f+3 (nothing rising in front of a hit)
        from mixxer.lights import layout as LY
        rv = BL.review_rigs()
        rv['RING_HAZE'] = rv['RING']
        late = []
        for key, (p, s) in plans.items():
            tot = np.zeros(p.n)
            for rig, v in p.levels.items():
                E = np.array([d['E'] for d in rv[rig]]) * LY.MULT.get(rig, 1.0) * p.gains.get(rig, 1.0)
                tot += E @ v
            d = np.diff(tot, prepend=tot[0])
            for f in sorted({f for f, k in p.hits if str(k).startswith('big')}):
                if not 1 <= f < p.n - 4:
                    continue
                win = range(f - 1, f + 4)
                if max(win, key=lambda g: d[g]) != f and max(win, key=lambda g: abs(d[g])) != f:
                    late.append((key, f))
        check('attack: every big hit at its brightest change on its own frame, in all 78 plans', not late, late[:6])

        # ------------------------------------------------------------------ v0.3's additions
        s120 = songs.get((120, 'band')) or BA.song(120)
        G120 = BL.Grid.steady(120, bars=s120['bars'])

        def bigs(p):
            return sorted({f for f, k in p.hits if not k.startswith('small')})
        p1 = BL.build('L1', G120, pace=120, n=s120['n_frames'], stems=s120['stems'])
        p05 = BL.build('L1', G120, pace=120, n=s120['n_frames'], stems=s120['stems'], energy=0.5)
        p15 = BL.build('L1', G120, pace=120, n=s120['n_frames'], stems=s120['stems'], energy=1.5)
        g1, g05, g15 = (set(np.diff(bigs(x)).tolist()) for x in (p1, p05, p15))
        check('energy 0.5: Ring Flash at 120 half as busy (twice the gap); 1.5 never under the cap',
              g05 == {2 * x for x in g1} and min(g15) >= 9, g1, g05, g15)
        ev = s120['stems']['kick']
        pe = BL.build('L1', G120, pace=120, n=s120['n_frames'], stems=s120['stems'], events=ev)
        kf = {int(math.floor(t * 24 + 1e-6)) for t, w in ev}
        check('events: Ring Flash on the kicks (the cap still holds)', bigs(pe) and set(bigs(pe)) <= kf and
              min(np.diff(bigs(pe))) >= 9, bigs(pe)[:6])
        n = s120['n_frames']
        az = np.where(np.arange(n) < n // 2, 35.0, 125.0)
        p3 = BL.build('L3', G120, pace=120, n=n, stems=s120['stems'], cam_az=az)
        angs = [d['ang'] for d in rv['RING']]
        ok3 = all(int(np.argmax(p3.levels['RING'][:, f])) == min(range(16), key=lambda i: BL.angdist(angs[i],
                                                                                                    az[f] + 180.0))
                  for f in bigs(p3))
        check('the camera\'s angle per frame: Halo\'s panel moves with the camera', ok3 and len(
            {int(np.argmax(p3.levels['RING'][:, f])) for f in bigs(p3)}) == 2)
        taken = set()
        a = BL.build('L1', G120, pace=240, n=n, stems=s120['stems'], taken=taken)
        b = BL.build('K1', G120, pace=240, n=n, stems=s120['stems'], taken=taken)
        allb = sorted(set(bigs(a)) | set(bigs(b)))
        check('a kit shares the cap with another plan (one taken set)', min(np.diff(allb)) >= 9, min(np.diff(allb)))
        m = BL.merge([('L17', BL.build('L17', G120, pace=120, n=n, stems=s120['stems'])),
                      ('L1', BL.build('L1', G120, pace=120, n=n, stems=s120['stems']))])
        check('merge(): two plans at once, a shared rig keeps the brighter light', set(m.levels) == {'BLINDER', 'RING'}
              and m.n == n)

# ---------------------------------------------------------------------------------------- the rigs round a subject
try:
    from mixxer.lights import layout as LY
except Exception as e:
    LY = None
    skip('the rigs round a subject', str(e))
if LY is not None and BL is not None:
    rv0 = BL.review_rigs(cam_az=0.0)
    worst = max(max(abs(a - b) for a, b in zip(LY.fit(d['pos'], LY.BOX0), d['pos'])) for r in rv0.values() for d in r)
    check('fit(): the review rigs unchanged on the KX033-4\'s box', worst < 1e-9, worst)
    big_box = tuple(2.0 * v for v in LY.BOX0)
    ring2 = LY.rigs(big_box)['RING']
    r0 = math.hypot(*rv0['RING'][4]['pos'][:2])
    r2 = math.hypot(*ring2[4]['pos'][:2])
    from mixxer.shots.beatlights import scale_of
    check('...a box twice the size: the ring further out, its panels bigger, at Mixxer\'s ring power (40 W x scale^2)',
          r2 > 1.8 * r0 and abs(ring2[0]['size'][0] - 2.0 * rv0['RING'][0]['size'][0]) < 1e-9 and
          abs(ring2[0]['E'] - 40.0 * scale_of(big_box) ** 2) < 1e-9, round(r0, 2), round(r2, 2))
    wash = LY.rigs(LY.BOX0)['WASH'][0]
    check('every other light keeps its review ratio to the ring (the wash: 1600 / 225 x 1.2)',
          abs(wash['E'] / LY.rigs(LY.BOX0)['RING'][0]['E'] - 1600.0 / 225.0 * 1.2) < 1e-9)
    lims = [LY.shadow_limit(tuple(f * v for v in LY.BOX0)) for f in (1.0, 2.0, 0.5, 0.01)]
    check('shadow pixels no smaller than 10 cm round the KX033-4\'s box (no coarser on a bigger one, finer on a '
          'smaller one, never under 1 cm)', [round(x, 6) for x in lims] == [0.1, 0.1, 0.05, 0.01], lims)
    ik, rv = LY.reach_keys([0.0, 0.0, 1.0, 0.3, 0.03, 0.0, 0.0, 0.5], 60.0)
    ik0, rv0_ = LY.reach_keys(np.zeros(10), 60.0)
    check('the reach: the whole reach from the frame a light lights to the frame it goes dark (keyed only there), '
          '0 while it\'s off', list(ik) == [0, 2, 5, 7] and list(rv) == [0.0, 60.0, 0.0, 60.0] and
          list(ik0) == [0] and list(rv0_) == [0.0], [int(i) for i in ik], [float(x) for x in rv])

print('RESULT pass %d fail %d skip %d' % (RES['pass'], RES['fail'], RES['skip']), flush=True)
sys.exit(1 if RES['fail'] else 0)
