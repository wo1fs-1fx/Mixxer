"""Plain-Python test of BPM Cameras (src/mixxer/bpmcams): the Music Catalogue's engine as Mixxer bundles it and the
song side's pure parts, no Blender.

  the copy       beatloop.py and music_catalog.json are the approved 1.3 (their md5s), the same as the lab's when the
                 lab is on this computer, and the copy builds all 210 golden plans exactly
                 (tests/fixtures/beatloop_golden.json, the lab's check_golden.py logic)
  the catalogue  35 shots in five groups, the dropped tempos, labels, search, what a shot does at a tempo, previews
  a song         a camera block's beats from a song's beat list (a tempo glide, a 7-beat and a 3-beat bar, a jump, a
                 block starting mid-bar, one running past the analysed beats): its frames as Mixxer's, every cut on
                 the scene frame nearest its beat, every hit within half a frame of a beat, nothing past its end,
                 Energy 0.5 about half as busy
  keys           every half frame plus a quarter frame after each cut's last old key (Constant): with motion blur no
                 frame shows two set-ups; the camera's view and roll as the plan's
  Auto Shots     the pools: never a shot turned down at the tempo, fisheye only in Cycles, favourites first

    python3 test_bpmcams.py <src_dir> [<Music Catalogue folder>]
"""
import hashlib
import json
import math
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'src')
LAB = os.path.expanduser(sys.argv[2] if len(sys.argv) > 2 else '~/Desktop/Machine Shot Lab/Music Catalogue')
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.abspath(SRC))
from mixxer import bpmcams as BC  # noqa: E402

BL = BC.engine()
RES = {'pass': 0, 'fail': 0, 'skip': 0}


def check(name, ok, *info):
    RES['pass' if ok else 'fail'] += 1
    print('PASS' if ok else 'FAIL', name, *info, flush=True)


def skip(name, why):
    RES['skip'] += 1
    print('SKIP', name, '(%s)' % why, flush=True)


def md5(p):
    with open(p, 'rb') as f:
        return hashlib.md5(f.read()).hexdigest()


# ---------------------------------------------------------------------------------------- the copy
ENG = os.path.join(BC.HERE, 'beatloop.py')
CAT = os.path.join(BC.HERE, 'music_catalog.json')
check('the engine is the approved 1.3 (md5 %s)' % BC.ENGINE_MD5[:8], md5(ENG) == BC.ENGINE_MD5 and
      BL.VERSION == BC.ENGINE_VERSION == '1.3', md5(ENG), BL.VERSION)
check('the catalogue is the approved one (md5 %s)' % BC.CATALOG_MD5[:8], md5(CAT) == BC.CATALOG_MD5 and
      BC.catalog().get('version') == '1.3', md5(CAT))
if os.path.isdir(LAB):
    same = [f for f in ('beatloop.py', 'music_catalog.json') if os.path.exists(os.path.join(LAB, f)) and
            md5(os.path.join(LAB, f)) == md5(os.path.join(BC.HERE, f))]
    check('the copies are the lab\'s (a change there: review it, then copy it here again)', len(same) == 2, same)
    lp = os.path.join(LAB, 'previews')
    if os.path.isdir(lp):
        diff = [c for c in BC.codes() if not os.path.exists(os.path.join(lp, c + '.jpg')) or
                md5(os.path.join(lp, c + '.jpg')) != md5(os.path.join(BC.PREVIEWS, c + '.jpg'))]
        check('the preview strips are the lab\'s', not diff, diff[:5])
else:
    skip('the copies are the lab\'s', 'no lab at %s' % LAB)

GP = os.path.join(HERE, 'fixtures', 'beatloop_golden.json')
check('the golden file is the lab\'s (md5 250f7203)', md5(GP) == '250f72036aa0b5e6196883d57fc8b53d', md5(GP))
GOLD = json.load(open(GP))


def g_grid(name):
    s = GOLD['grids'][name]
    if 'bpm' in s:
        return BL.Grid.steady(s['bpm'], bars=s['bars'], fps=24)
    if 'map' in s:
        return BL.Grid.tempo_map([tuple(p) for p in s['map']], fps=24)
    return BL.Grid.from_beats(s['beats'], downbeats=s['downbeats'])


def g_subject(machine):
    size, d0 = GOLD['subjects'][machine]
    return BL.Subject(tuple(size), d0=d0, scale=1.0, machine=machine)


grids = {k: g_grid(k) for k in GOLD['grids']}
bad, worst = [], 0.0
for key, want in sorted(GOLD['plans'].items()):          # (the lab's check_golden.py, as it is)
    try:
        p = BL.build(want['code'], grids[want['grid']], g_subject(want['machine']))
    except Exception as e:
        bad.append((key, 'does not build: %r' % e))
        continue
    why = []
    if p.n != want['n']:
        why.append('frames %d vs %d' % (p.n, want['n']))
    if p.cuts != want['cuts']:
        why.append('cuts differ')
    if [[round(f, 3), k] for f, k in p.hits] != want['hits']:
        why.append('hits differ')
    if (p.info.get('steps') or None) != (want['steps'] or None):
        why.append('steps differ')
    if (p.info.get('camera') or None) != (want['camera'] or None):
        why.append('camera differs')
    err = 0.0
    for row in want['samples']:
        pos, look, roll, lens = p.state(row[0])
        got = list(pos) + list(look) + [roll, lens]
        err = max(err, max(abs(a - b) for a, b in zip(got, row[1:])))
    worst = max(worst, err)
    if err > 1e-5:
        why.append('camera off by %.2e' % err)
    if why:
        bad.append((key, '; '.join(why)))
check('the golden check: Mixxer\'s copy builds all %d approved plans exactly (worst camera difference %.1e)' % (
    len(GOLD['plans']), worst), not bad and len(GOLD['plans']) == 210, bad[:4])

# ---------------------------------------------------------------------------------------- the catalogue
codes = BC.codes()
GROUP_CODES = {
    'BEST': ['M240-3', 'M240-4', 'M60-3', 'M60-2', 'M240-9', 'C15-10'],
    'BEAT': ['MB2', 'MB3', 'MB6', 'MB7', 'MB8', 'MB8h'],
    'CALM': ['MB9', 'MB10', 'MB21'],
    'CRAZY': ['MB15', 'MB16b', 'MB17', 'MB18', 'MB19', 'MB20'],
    'FISHEYE': ['MF1', 'MF2', 'MF3', 'MF4', 'MF5', 'MF6', 'MF7b', 'MF8', 'MF9', 'MF10', 'MF11', 'MF12', 'MF13', 'MF14']}
check('35 shots, each in one of the five groups (best, beat, calm, crazy, fisheye), in the catalogue\'s order',
      len(codes) == 35 and all([s['code'] for s in BC.entries(k)] == v for k, v in GROUP_CODES.items()) and
      sum(len(v) for v in GROUP_CODES.values()) == 35, [(k, len(BC.entries(k))) for k in GROUP_CODES])
check('the library\'s groups: All, Favourites, then the five', [g[0] for g in BC.GROUPS] == [
    'ALL', 'FAV', 'BEST', 'BEAT', 'CALM', 'CRAZY', 'FISHEYE'] and len(BC.entries('ALL')) == 35)
check('the dropped ones are not offered (MB16, MF7, MB11 to MB14)', not {'MB16', 'MF7', 'MB11', 'MB12', 'MB13',
                                                                        'MB14'} & set(codes))
check('Favourites: the starred ones in the order they were starred',
      [s['code'] for s in BC.entries('FAV', ['MB15', 'nope', 'M240-3'])] == ['MB15', 'M240-3'])
DROPS = {'M240-9': ['174'], 'MB6': ['174'], 'MB7': ['128', '174'], 'MB18': ['085']}
got = {c: [b for b in ('085', '128', '174') if BC.dropped(c, {'085': 85, '128': 128, '174': 174}[b])] for c in codes}
check('turned down in review: M240-9 and MB6 at 174, MB7 at 128 and 174, MB18 at 85 (no others)',
      {c: v for c, v in got.items() if v} == DROPS, {c: v for c, v in got.items() if v})
check('the tempo bands: under 105 bpm is 85, under 150 is 128, faster is 174', [BC.band(b) for b in (
    60, 104.9, 105, 149.9, 150, 200)] == ['085', '085', '128', '128', '174', '174'])
check('only the MF shots need Cycles (a panoramic fisheye: Equisolid 14.6 mm, 180 degrees)', all(
    BC.is_fisheye(c) == c.startswith('MF') == bool(BL.needs_cycles(c)) for c in codes) and all(
    BL.RECIPES.get(c, BL.CAMERAS_ONLY.get(c, {})).get('camera', {}).get('lens') == 14.6 for c in codes if
    c.startswith('MF')))
check('labels: "MB15  Slingshot", a fisheye one says so', BC.label('MB15') == 'MB15  Slingshot' and
      BC.label('BPM:MB15') == 'MB15  Slingshot' and all('isheye' in BC.label(c) for c in GROUP_CODES['FISHEYE']),
      BC.label('MF13'))
check('the prefix: "BPM:MB15" is a BPM camera, "MB15" and a Machine Shot\'s code are not', BC.is_bpm('BPM:MB15') and
      not BC.is_bpm('MB15') and not BC.is_bpm('BPM:O1') and BC.strip('BPM:M240-3') == 'M240-3' and
      BC.shot('BPM:M240-3')['name'] == 'Half-Bar Cuts')
found = [s['code'] for s in BC.search('slingshot')]
check('the search: "slingshot" finds MB15 and MF11; "fisheye roll" MF7b', found == ['MB15', 'MF11'] and
      [s['code'] for s in BC.search('fisheye barrel')] == ['MF7b'], found)
t = BC.tempo_text('M240-3', 140)
check('what it does here: its review line for the band, the times worked out at the tempo', t ==
      'a cut every beat (0.43 s)' and BC.tempo_text('M60-3', 174) == 'a cut every bar (1.38 s)' and
      BC.tempo_text('M60-3', 90, 4) == 'a cut every 2 beats (1.33 s)', t, BC.tempo_text('M60-3', 90))
check('one loop: 4 bars for most, 8 for M240-4', BC.natural_loop('M240-4', 128) == 8.0 and
      BC.natural_loop('MB2', 128) == 4.0, BC.natural_loop('M240-4', 128), BC.natural_loop('MB15', 128))


def jpeg_size(p):
    with open(p, 'rb') as f:
        d = f.read()
    i = 2
    while i < len(d) - 9:
        if d[i] != 0xFF:
            i += 1
            continue
        m = d[i + 1]
        if m in (0xC0, 0xC1, 0xC2):
            h, w = struct.unpack('>HH', d[i + 5:i + 9])
            return w, h
        i += 2 + struct.unpack('>H', d[i + 2:i + 4])[0]
    return None


pj = json.load(open(os.path.join(BC.PREVIEWS, 'previews.json')))
sizes = {c: jpeg_size(os.path.join(BC.PREVIEWS, c + '.jpg')) if os.path.exists(os.path.join(BC.PREVIEWS, c + '.jpg'))
         else None for c in codes}
check('a preview strip per shot: 16 frames of 224 x 126 (as the Machine Shots\')', all(
    v == (3584, 126) for v in sizes.values()) and pj.get('frames') == 16 and set(pj.get('shots', {})) >= set(codes),
      [c for c, v in sizes.items() if v != (3584, 126)][:5])

# ---------------------------------------------------------------------------------------- the subject
subs = {m: BC.bpm_subject(tuple(GOLD['subjects'][m][0])) for m in GOLD['subjects']}
check('the review machines are framed as reviewed (scale 1)', all(abs(s.scale - 1.0) < 1e-9 for s in subs.values()),
      {m: round(s.scale, 3) for m, s in subs.items()})
small, big = BC.bpm_subject((1.0, 0.6, 0.8)), BC.bpm_subject((14.0, 4.0, 6.0))
check('a smaller box scales down, a bigger one up (from the review range\'s ends)', small.scale < 1.0 < big.scale and
      abs(small.scale - 0.5 * math.sqrt(1 + 0.36 + 0.64) / 1.6) < 1e-9, round(small.scale, 3), round(big.scale, 3))


# ---------------------------------------------------------------------------------------- a song
def song():
    """A song's beat list as Mixxer's analysis keeps it: two pickup beats, 4 bars at 128, 4 bars gliding to 150, a
    7-beat bar, a 3-beat bar, 4 bars at 174, 4 bars at 90 (a jump), then the analysis stops. -> (bt, downs, bar
    lines' beat counts)."""
    bt, downs, t = [], [], 0.0
    beats = [(2, 128.0, 128.0, 'pickup')] + [(4, 128.0, 128.0, '')] * 4
    beats += [(4, 128.0 + 22.0 * k / 4, 128.0 + 22.0 * (k + 1) / 4, '') for k in range(4)]
    beats += [(7, 150.0, 150.0, ''), (3, 150.0, 150.0, '')] + [(4, 174.0, 174.0, '')] * 4 + [(4, 90.0, 90.0, '')] * 4
    counts = []
    for nb, b0, b1, kind in beats:
        if kind != 'pickup':
            downs.append(len(bt))
            counts.append(nb)
        for k in range(nb):
            bt.append(t)
            t += 60.0 / (b0 + (b1 - b0) * (k + 0.5) / nb)
    bt.append(t)                                       # (the beat that closes the last bar)
    return bt, downs, counts


BT, DOWNS, COUNTS = song()


def bar_time(b):
    """The song's time at bar position b (0: bar 1), linear in beats inside a bar (as Mixxer's grid)."""
    i = int(math.floor(b))
    if i >= len(DOWNS):
        d = BT[-1] - BT[-2]
        return BT[-1] + (b - len(DOWNS)) * 4 * d
    i0 = DOWNS[i]
    nb = COUNTS[i]
    x = i0 + (b - i) * nb
    k = int(math.floor(x))
    return BT[k] + (x - k) * (BT[k + 1] - BT[k]) if k + 1 < len(BT) else BT[k]


def block(code, b0, b1, fps=24.0, sf=1, energy=1.0, size=(4.416, 1.674, 2.82)):
    """A camera on bars b0..b1 as Mixxer builds it: its beats (bpmcams.beats_for), its frames (transport.frame_at
    rounds), plan frame 1 on its first frame."""
    t0, t1 = bar_time(b0), bar_time(b1)
    times, downs = BC.beats_for(BT, DOWNS, 4, t0, t1)
    F0 = sf + int(round(t0 * fps))
    F1 = sf + int(round(t1 * fps)) - 1
    p = BC.plan(code, times, downs, 4, size, fps, energy, (F0 - sf) / fps, F1 - F0 + 1)
    return p, times, downs, F0, F1, t0, t1


times, downs = BC.beats_for(BT, DOWNS, 4, bar_time(0), bar_time(4))
check('a block on bars 1-4: the beats from its bar line to the next block\'s, bar lines every 4 beats',
      times == BT[2:19] and downs == [0, 4, 8, 12], len(times), downs)
times, downs = BC.beats_for(BT, DOWNS, 4, bar_time(6), bar_time(12))
check('bars 7-12: the glide, the 7-beat bar and the 3-beat bar, their own bar lines',
      times == BT[DOWNS[6]:DOWNS[12] + 1] and downs == [0, 4, 8, 15, 18, 22], downs)
times, downs = BC.beats_for(BT, DOWNS, 4, bar_time(9.5), bar_time(12))
check('a block starting mid-bar (half way through the 3-beat bar): its first beat the one at or after its start, '
      'the bar lines inside it', abs(times[0] - BT[DOWNS[9] + 2]) < 1e-9 and downs == [1, 5], downs)
times, downs = BC.beats_for(BT, DOWNS, 4, bar_time(18), bar_time(22))
d90 = 60.0 / 90.0
check('past the analysed beats: on at the last beat\'s length, a bar line every bar',
      abs(times[-1] - times[-2] - d90) < 1e-6 and downs == [0, 4, 8, 12] and abs(times[-1] - bar_time(22)) < 1e-6,
      len(times), downs)
times, downs = BC.beats_for([], [], 4, 2.0, 4.0, steady=(0.5, 120.0))
check('no beat list: a steady grid from bar 1\'s downbeat (2.0 s: beat 4 of bar 1, bar 2 at 2.5 s)',
      times == [2.0, 2.5, 3.0, 3.5, 4.0] and downs == [1], times, downs)
g = BC.make_grid(BT[DOWNS[6]:DOWNS[12] + 1], [0, 4, 8, 15, 18, 22], 4)
check('the engine\'s grid: the bars as the song has them (4, 4, 7, 3, 4, 4)', [nb for _b, nb in g.bars()] == [
    4, 4, 7, 3, 4, 4], g.bars())
try:
    import numpy as np
    g2 = BC.make_grid(BT[DOWNS[6]:DOWNS[12] + 1], np.asarray([0, 4, 8, 15, 18, 22]), 4)
    check('...from numpy bar lines too (plain ints: the engine reads anything else as a time)', g2.bars() == g.bars())
except ImportError:
    skip('numpy bar lines', 'no numpy')

checked = dict(blocks=0, cuts=0, hits=0)
problems = []
for code in codes:
    for (b0, b1), fps, sf in (((0, 4), 24.0, 1), ((6, 12), 24.0, 1), ((9.5, 14), 30.0, 101), ((14, 20), 25.0, 1)):
        p, times, downs, F0, F1, t0, t1 = block(code, b0, b1, fps, sf)
        n = F1 - F0 + 1
        fs, org, nn = BL.section_frames(t0, t1, fps, first_frame=sf, t_song=0.0)
        if (fs, nn) != (F0, n) or abs(org - (F0 - sf) / fps) > 1e-9 or p.n != n:
            problems.append((code, b0, 'frames', (fs, nn, p.n), (F0, n)))
            continue
        for c in p.cuts:                       # (a beat half way between two frames: either is the nearest)
            checked['cuts'] += 1
            C = c + F0 - 1
            if not 1 <= c <= n or min(abs((C - sf) / fps - t) for t in times) > 0.5 / fps + 1e-9:
                problems.append((code, b0, 'cut', c, C))
        org = (F0 - sf) / fps
        for h, kind in BC.hits(p):
            checked['hits'] += 1
            th = org + (h - 1.0) / fps
            if not 0.5 - 1e-6 <= h <= n + 0.5 + 1e-6 or min(abs(th - t) for t in times) > 0.5 / fps + 1e-3:
                problems.append((code, b0, 'hit', h, kind))
        for f in (0.0, 1.0, n / 2.0, float(n), n + 1.0):
            pos, look, roll, lens = p.state(f)
            if not all(math.isfinite(v) for v in list(pos) + list(look) + [roll, lens]) or lens <= 0:
                problems.append((code, b0, 'state', f))
        checked['blocks'] += 1
check('every shot on a song (steady, a glide with 7- and 3-beat bars, mid-bar at 30 fps from frame 101, a jump at 25 '
      'fps): its frames as Mixxer\'s, every cut on the frame nearest a beat, every hit within half a frame of one',
      not problems and checked['blocks'] == 4 * 35, checked, problems[:6])

p1, *_ = block('MB2', 0, 4)
p05, *_ = block('MB2', 0, 4, energy=0.5)
n1, n05 = len(p1.hits), len(p05.hits)
check('Energy 0.5: about half as busy (MB2 at 128: %d hits, %d at 0.5)' % (n1, n05), 0.35 <= n05 / float(n1) <= 0.65)
p15, *_ = block('MB10', 0, 4, energy=1.5)
pm, *_ = block('MB10', 0, 4, energy=1.0)
check('Energy 1.5: busier, never more than a hit a beat', len(pm.hits) <= len(p15.hits) <= 17, len(pm.hits),
      len(p15.hits))
pa, *_ = block('MB15', 0, 4)
pb, *_ = block('MB15', 0, 4)
check('a plan is built once (the same block: the same plan)', pa is pb)

# ---------------------------------------------------------------------------------------- the lights' weights
p, times, downs, F0, F1, t0, t1 = block('MB2', 0, 4)
w = {}
for h, kind in BC.hits(p):
    b = p.grid.beat(p.grid.clock0 + (h - 1.0) / p.fps)
    pos = int(round(b)) % 4
    w.setdefault(pos, set()).add(BC.beat_weight(p, h, kind))
check('the camera\'s hits for the lights: downbeats and beat 4 at full, beats 2 and 3 at 0.6, cuts at full',
      w.get(0) == {1.0} and w.get(3) == {1.0} and w.get(1) == {0.6} and w.get(2) == {0.6} and
      BC.beat_weight(p, 7.3, 'cut') == 1.0, {k: sorted(v) for k, v in w.items()})


class _P:
    n = 96
    hits = [(1.0, 'kick'), (48.5, 'snap'), (96.8, 'kick')]


check('a hit past n + 0.5 is the loop\'s copy of one at its start (taken at h - n)', BC.hits(_P()) == [
    (0.8000000000000043, 'kick'), (1.0, 'kick'), (48.5, 'snap')] or [round(h, 6) for h, _k in BC.hits(_P())] == [
    0.8, 1.0, 48.5], BC.hits(_P()))



# ---------------------------------------------------------------------------------------- keys
def setup_of(plan, pf):
    import bisect
    return bisect.bisect_right(plan.cuts, pf + 1e-9)


def frames_clean(plan, F0b, Fa, Fb):
    """Every frame's shutter (Center, 0.5: a quarter frame either side) sees one set-up, as Blender evaluates the keys
    (Linear between keys, a Constant key holding to the next)."""
    kt = BC.key_times(plan.cuts, F0b, Fa, Fb)
    ts = [k[0] for k in kt]
    import bisect
    bad_ = []
    for F in range(Fa, Fb + 1):
        seen = set()
        for j in range(11):
            s = F - 0.25 + 0.05 * j
            i = bisect.bisect_right(ts, s + 1e-9) - 1
            if i < 0 or i >= len(kt):
                continue
            t, pf, const = kt[i]
            if abs(s - t) < 1e-9 or const or i + 1 >= len(kt):
                seen.add(setup_of(plan, pf))
            else:
                a, b = setup_of(plan, pf), setup_of(plan, kt[i + 1][1])
                if a != b:
                    seen.add(('smear', a, b))
                seen.add(a)
        if len(seen) != 1:
            bad_.append((F, sorted(map(str, seen))))
    return bad_


ok_keys, bad_keys, n_cuts = 0, [], 0
for code in codes:
    p, times, downs, F0, F1, t0, t1 = block(code, 6, 12)
    kt = BC.key_times(p.cuts, F0, F0, F1)
    ts = [k[0] for k in kt]
    halves = [F0 - 0.25] + [F0 + 0.5 * k for k in range(2 * (F1 - F0) + 2)]
    cuts = [c + F0 - 1 for c in p.cuts if 1 < c <= p.n]
    extra = sorted(set(ts) - set(halves))
    n_cuts += len(cuts)
    if not set(halves) <= set(ts) or extra != [C - 0.25 for C in cuts]:
        bad_keys.append((code, 'times', extra[:3], cuts[:3]))
        continue
    for C in cuts:
        k_old = kt[ts.index(C - 0.5)]
        k_new = kt[ts.index(C - 0.25)]
        if not k_old[2] or k_new[2] or k_new[1] != C - F0 + 1 or setup_of(p, k_old[1]) == setup_of(p, k_new[1]):
            bad_keys.append((code, 'cut', C, k_old, k_new))
    bf = frames_clean(p, F0, F0, F1)
    if bf:
        bad_keys.append((code, 'shutter', bf[:2]))
    else:
        ok_keys += 1
check('keys every half frame, a quarter frame after each cut\'s last old key (Constant): no frame shows two set-ups '
      '(%d cuts)' % n_cuts, not bad_keys and ok_keys == 35, bad_keys[:4])
p, times, downs, F0, F1, t0, t1 = block('M240-3', 6, 12)
cf = [c + F0 - 1 for c in p.cuts]
oks = []
for Fa in (F0 + 15, cf[2]):                            # (a frame between cuts, a cut frame)
    kt = BC.key_times(p.cuts, F0, Fa, F1 - 10)
    want0 = Fa - F0 + 1.0 if Fa in cf else Fa - 0.25 - F0 + 1.0
    oks.append(kt[0][0] == Fa - 0.25 and abs(kt[0][1] - want0) < 1e-9 and kt[-1][0] == F1 - 10 + 0.5 and kt[-1][2]
               and not frames_clean(p, F0, Fa, F1 - 10))
check('...a part of a camera that shows (another covers the rest): keys from a quarter frame before it to half a '
      'frame after, on the plan\'s own frames (starting on a cut: the new set-up)', all(oks), oks)


def rot(q):
    w_, x, y, z = q
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - w_ * z), 2 * (x * z + w_ * y)],
            [2 * (x * y + w_ * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w_ * x)],
            [2 * (x * z - w_ * y), 2 * (y * z + w_ * x), 1 - 2 * (x * x + y * y)]]


def apply_(m, v):
    return [sum(m[i][j] * v[j] for j in range(3)) for i in range(3)]


import random  # noqa: E402
rnd = random.Random(7)
errs = []
for k in range(400):
    look = [rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-1, 0.6)]
    roll = rnd.uniform(-60, 60) if k % 2 else 0.0
    q, up0 = BC.view_quat(look, roll)
    m = rot(q)
    n_ = math.sqrt(sum(v * v for v in look))
    d = [v / n_ for v in look]
    fwd = apply_(m, [0, 0, -1])
    right = apply_(m, [1, 0, 0])
    up = apply_(m, [0, 1, 0])
    e = max(abs(a - b) for a, b in zip(fwd, d))
    e = max(e, abs(math.sqrt(sum(v * v for v in q)) - 1.0))
    if roll == 0.0:
        e = max(e, abs(right[2]))                            # a level horizon
    else:
        ang = math.degrees(math.atan2(sum(a * b for a, b in zip(up, [d[1] * up0[2] - d[2] * up0[1],
                                                                     d[2] * up0[0] - d[0] * up0[2],
                                                                     d[0] * up0[1] - d[1] * up0[0]])),
                                      sum(a * b for a, b in zip(up, up0))))
        e = max(e, abs(ang - roll) / 100.0)
    errs.append(e)
check('the camera\'s view: along the plan\'s look, a level horizon turned by its roll (400 views)', max(errs) < 1e-9,
      '%.1e' % max(errs))
q1, u1 = BC.view_quat((0.3, 0.0, -1.0), 0.0)
q2, u2 = BC.view_quat((0.0, 0.0, -1.0), 0.0, prev_up=u1)
q3, _u3 = BC.view_quat((0.0, 0.0, -1.0), 0.0)
up2 = apply_(rot(q2), [0, 1, 0])
up3 = apply_(rot(q3), [0, 1, 0])
check('looking straight down: the last key\'s up (no spin), on its own the front', max(
    abs(a - b) for a, b in zip(up2, (1.0, 0.0, 0.0))) < 1e-9 and max(abs(a - b) for a, b in zip(up3, (1.0, 0.0, 0.0)))
      < 1e-9, [round(v, 6) for v in up2], [round(v, 6) for v in up3])

# ---------------------------------------------------------------------------------------- Auto Shots
for cls, bpm in ((0, 85), (1, 128), (2, 174), (2, 128)):
    pool = BC.auto_pool(cls, 'Main', bpm, cycles=False)
    check('Auto Shots, pace %d at %d bpm: no shot turned down there, no fisheye in EEVEE' % (cls, bpm), pool and all(
        not BC.dropped(c, bpm) and not BC.is_fisheye(c) for c in pool), pool)
pool = BC.auto_pool(2, 'Drop', 174, cycles=True)
check('...a drop: its own first (MB15, MB16b, M240-3); in Cycles the fisheye ones join',
      pool[:3] == ['MB15', 'MB16b', 'M240-3'] and any(BC.is_fisheye(c) for c in pool) and 'MB7' not in pool and
      'M240-9' not in pool, pool)
pool = BC.auto_pool(1, 'Main', 128, favs=['BPM:MB21', 'BPM:MB3', 'BPM:MF1'], prefer=True)
check('...your starred ones of the pace first (a fisheye one only in Cycles)', pool[0] == 'MB3' and 'MF1' not in pool,
      pool[:3])
pool = BC.auto_pool(1, 'Main', 128, favs=['BPM:MB21'], prefer=True, only=True)
check('...Only Use Favourites: nothing else (the nearest pace when none fits)', pool == ['MB21'], pool)
check('...every pool shot is in the catalogue', all(BC.shot(c) is not None for k in (0, 1, 2) for c in
                                                     BC.AUTO_PACE[k] + BC.AUTO_FISHEYE[k]))

print('RESULT pass %d fail %d skip %d' % (RES['pass'], RES['fail'], RES['skip']), flush=True)
sys.exit(1 if RES['fail'] else 0)
