"""Plain-Python test (numpy only) of the project tempo (engine/tempomap.py, analyze.py, feel.py, tempocheck.py) on
synthetic songs: a song whose tempo changes (120 -> 150), Beat This!'s two runs (mix and drums) agreeing or hearing
3:2 apart with Mixxer's own tracker as the referee, a blast-beat section that must not be felt (and laid out by the
cameras) at double time, your overrides (a typed tempo, Bar 1 here, a MIDI map) winning over all of it, a whole
analysis keeping Mixxer's own tracker for the Tempo Check, and the Tempo Check itself on a folder of songs.

    python3 test_projecttempo.py [src_dir]
"""
import csv
import json
import os
import shutil
import sys
import tempfile
import time

import numpy as np

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src')
sys.path.insert(0, os.path.abspath(SRC))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mixxer.engine import analyze, audio_io, feel, tempocheck, tempomap as tm  # noqa: E402
from mixxer.shots import retime as RT  # noqa: E402
from synth_drums import make_song  # noqa: E402

RES = {'pass': 0, 'fail': 0}
TMP = tempfile.mkdtemp(prefix='mx_projtempo_')
FPS_N = 50.0                            # Beat This!'s frames a second


def check(name, ok, *info):
    RES['pass' if ok else 'fail'] += 1
    print('PASS' if ok else 'FAIL', name, *info, flush=True)


def beats_of(parts, t0=0.5):
    """parts: [(bars, bpm)] in 4/4 -> (beat times, downbeat indices)."""
    bt, downs, t = [], [], t0
    for bars, bpm in parts:
        for _ in range(bars):
            downs.append(len(bt))
            for _k in range(4):
                bt.append(t)
                t += 60.0 / bpm
    bt.append(t)
    downs.append(len(bt) - 1)
    return np.asarray(bt), np.asarray(downs, dtype=np.int64)


def bumps(times, n, peak=6.0, width=1.2, base=-8.0):
    t = np.arange(n) / FPS_N
    x = np.full(n, base)
    for c in times:
        x = np.maximum(x, base + (peak - base) * np.exp(-0.5 * ((t - c) * FPS_N / width) ** 2))
    return x


def run_of(beats, downs_t, end, jitter=0.0, seed=2):
    """A Beat This!-like run (its logits too) that hears these beats and bar lines."""
    rng = np.random.default_rng(seed)
    b = np.asarray(beats) + rng.normal(0.0, jitter, len(beats))
    n = int((end + 2.0) * FPS_N)
    bl, dl = bumps(b, n), bumps(downs_t, n, peak=5.0)
    r = tm.neural_result(bl, dl)
    return {'beats': r['beats'].tolist(), 'downbeats': r['downbeats'].tolist(), 'beat_logits': bl,
            'down_logits': dl, 'device': 'cpu'}


def own_grid(beats, b0=0, mode='TRACKED', bpm=None, hint_source=None, forced=False):
    """Mixxer's own tracker's result (beats.track's dict) for these beats."""
    beats = np.asarray(beats, float)
    return {'mode': mode, 'bpm': bpm or 60.0 / float(np.median(np.diff(beats))), 'bpm_min': 0, 'bpm_max': 0,
            'beat_times': beats.tolist(), 'beat0_index': b0, 'beat0_time': float(beats[b0]), 'beats_per_bar': 4,
            'steadiness': 0.0, 'downbeat_scores': [], 'forced_bpm': forced, 'hint': None, 'hint_source': hint_source}


# ====================================================================================== 1. a tempo change
bt, dn = beats_of([(16, 120.0), (16, 150.0)])
end = float(bt[-1])
rng = np.random.default_rng(5)
own = own_grid(bt + rng.normal(0.0, 0.004, len(bt)))
runs = {'mix': run_of(bt, bt[dn], end, 0.003, 3), 'drums': run_of(bt, bt[dn], end, 0.002, 4)}
nr = analyze.neural_cross_check(own, runs)
v = nr['vote']
check('a song 120 -> 150, both Beat This! runs agree: no stretch apart, high confidence, the drums run used',
      v['confidence'] == 'high' and not v['spans'] and v['used'] == 'drums' and nr['source'] == 'drums', v)
r = tm.resolve(own, nr, {})
segs = [(e['bar'], round(e['bpm'])) for e in r['tempo_map']]
check('...the project tempo is a tempo map of two parts: bar 1 at 120, bar 17 at 150 (Tempo Map on its own)',
      r['mode'] == 'MAP' and segs == [(1, 120), (17, 150)], r['mode'], segs)
check('...the confidence the Track panel shows is kept with the grid (beats_info.neural.vote)',
      r['neural']['vote']['confidence'] == 'high' and r['neural']['source'] == 'drums')
bars = np.asarray(r['beat_times'])[r['downbeats']]
check('...its bar lines on the song\'s downbeats (all 32 within 30 ms)',
      tm.f_measure(bt[dn], bars, tol=0.03) > 0.98, len(bars))

# ====================================================================================== 2. the runs hear 3:2 apart
# 32 bars at 120; from 0:24 to 0:44 (bars 13-22) the drums run hears 180 (three beats where the mix hears two)
bt2, dn2 = beats_of([(32, 120.0)])
end2 = float(bt2[-1])
t_a, t_b = float(bt2[dn2[12]]), float(bt2[dn2[22]])
three = np.concatenate([bt2[bt2 < t_a], np.arange(t_a, t_b, 60.0 / 180.0), bt2[bt2 >= t_b]])
run_mix = run_of(bt2, bt2[dn2], end2, 0.002, 6)
run_drums = run_of(three, bt2[dn2], end2, 0.002, 7)
for who, own_beats, winner in (('the mix', bt2, 'mix'), ('the drums', three, 'drums')):
    o = own_grid(own_beats + np.random.default_rng(8).normal(0.0, 0.003, len(own_beats)))
    vv = tm.neural_vote(np.asarray(o['beat_times']), {'mix': run_mix, 'drums': run_drums}, default='mix')
    sp = vv['spans']
    ok = len(sp) == 1 and abs(sp[0]['t0'] - t_a) < 1.5 and abs(sp[0]['t1'] - t_b) < 1.5 and \
        sp[0]['winner'] == winner and sp[0]['resolved']
    check('3:2 apart for 20 s, Mixxer\'s own tracker hears %s\'s tempo: one stretch (%.1f-%.1f s), %s takes it, '
          'resolved' % (who, sp[0]['t0'] if sp else -1, sp[0]['t1'] if sp else -1, winner), ok,
          [(s['t0'], s['t1'], s['bpm'], s['winner']) for s in sp])
    if winner == 'drums':
        sl = tm.splice({'mix': run_mix, 'drums': run_drums}, vv)
        b_ = np.asarray(sl['beats'])
        inside = b_[(b_ > t_a + 1.0) & (b_ < t_b - 1.0)]
        outside = b_[b_ < t_a - 1.0]
        check('...the spliced beats: the drums run\'s inside the stretch (180), the mix\'s outside (120)',
              abs(60.0 / np.median(np.diff(inside)) - 180.0) < 2.0 and abs(60.0 / np.median(np.diff(outside)) -
                                                                         120.0) < 1.0 and vv['used'] == 'mix + drums',
              round(60.0 / np.median(np.diff(inside)), 1), vv['used'])
o = own_grid(bt2 * 1.0 + 0.0)
o['beat_times'] = (np.arange(len(bt2)) * 60.0 / 100.0 + 0.5).tolist()            # it hears neither (100)
vv = tm.neural_vote(np.asarray(o['beat_times']), {'mix': run_mix, 'drums': run_drums}, default='mix')
check('...Mixxer\'s own tracker hears neither: the stretch stays the default run\'s and is flagged unsure, not '
      'high confidence', len(vv['spans']) == 1 and not vv['spans'][0]['resolved'] and vv['spans'][0]['winner'] ==
      'mix' and vv['confidence'] != 'high', vv['confidence'], vv['spans'])
short = np.concatenate([bt2[bt2 < t_a], np.arange(t_a, t_a + 2.0, 60.0 / 180.0), bt2[bt2 >= t_a + 2.0]])
vv = tm.neural_vote(bt2, {'mix': run_mix, 'drums': run_of(short, bt2[dn2], end2, 0.002, 9)}, default='mix')
check('...a 2 s disagreement (a fill, a change both hear) is no stretch', not vv['spans'], vv['spans'])

# ====================================================================================== 3. a blast beat
SONG = [dict(label='Verse', bars=8, bpm=120, pattern='rock', lufs=-10, bright=0.5, bass=0.6, energy=0.6),
        dict(label='Drop', bars=16, bpm=120, pattern='blast', lufs=-7, bright=0.8, bass=0.8, energy=1.0),
        dict(label='Main', bars=16, bpm=150, pattern='rock', lufs=-9, bright=0.6, bass=0.6, energy=0.7)]
info, arrays = make_song(SONG, 'blast song')
res = feel.compute(info, arrays)
S = {s['label']: s for s in res['sections']}
check('a blast beat at 120 (kick every 16th, snare every 8th) is felt at 120, not 240: "%s"' % S['Drop']['text'],
      S['Drop']['factor'] == 1.0 and 'blast' in (S['Drop'].get('why') or ''), S['Drop'].get('why'))
check('...the parts round it as tracked (120, then 150 after the tempo change)',
      S['Verse']['factor'] == 1.0 and S['Main']['factor'] == 1.0 and S['Main']['felt'] == 150.0)
w0 = feel.W_BLAST
feel.W_BLAST = 0.0
S0 = {s['label']: s for s in feel.compute(info, arrays)['sections']}
feel.W_BLAST = w0
check('(without the blast rule it would be felt at double time: what Parasitic Autopsy got before)',
      S0['Drop']['factor'] == 2.0, S0['Drop']['factor'])


class _Shot:
    n = 192

    def native_seconds(self):
        return 8.0


bar_s = 240.0 / 120.0
check('...so a camera on the blast laps as at 120: a 192-frame music shot 4 bars a lap, not 2',
      RT.auto_bars(_Shot(), bar_s, S['Drop']['factor']) == 4.0 and RT.auto_bars(_Shot(), bar_s, 2.0) == 2.0)

# ====================================================================================== 4. your overrides win
r = tm.resolve(own_grid(bt2, hint_source='user', mode='STEADY', bpm=120.0),
               analyze.neural_cross_check(own_grid(bt2), {'mix': run_mix, 'drums': run_drums}), {'user_tempo': True})
check('a tempo you set (typed, tapped, a hint) keeps its beats whatever Beat This! hears (the 3:2 stretch too)',
      r['beat_times'] == own_grid(bt2)['beat_times'] and r['mode'] == 'STEADY', r['mode'])
nr2 = analyze.neural_cross_check(own_grid(bt2), {'mix': run_mix, 'drums': run_drums})
r = tm.resolve(own_grid(bt2), nr2, {'user_phase': float(bt2[6])})
check('Bar 1 here wins over both runs\' bar lines', r['downbeat_source'] == 'user' and
      np.abs(np.asarray(r['beat_times'])[r['downbeats']] - bt2[6]).min() < 0.02, r['downbeat_source'])
mid = {'ppq': 480, 'tempos': [(0, 600000)], 'sigs': [(0, 4, 4)], 'end': 480 * 4 * 40}      # 100 BPM
r = tm.resolve(own_grid(bt2), nr2, {'midi': {'map': mid, 'offset': 0.0, 'name': 'map.mid'}, 'duration': end2})
check('a MIDI tempo map wins over everything (the grid from the file: 100 BPM)', r['map_source'] == 'midi' and
      r['mode'] == 'MAP' and abs(r['bpm'] - 100.0) < 0.01, r['map_source'], r['bpm'])

# ====================================================================================== 5. a whole analysis
SR = 22050


def render(beats_t, downs_t, path, seconds):
    rng_ = np.random.default_rng(11)
    nn = int(seconds * SR)
    xx = np.zeros(nn)
    tt = np.arange(int(0.2 * SR)) / SR
    kick = np.sin(2 * np.pi * np.cumsum(45 + 90 * np.exp(-tt * 35)) / SR) * np.exp(-tt * 14)
    snare = np.convolve(rng_.standard_normal(len(tt)), np.ones(3) / 3, 'same') * np.exp(-tt * 24) * 0.5
    dset = set(np.round(downs_t, 6))
    for k, t in enumerate(beats_t):
        i = int(t * SR)
        s_ = kick if (round(t, 6) in dset or k % 2 == 0) else snare
        e = min(nn, i + len(s_))
        xx[i:e] += s_[:e - i]
    audio_io.write_wav(path, np.stack([xx, xx], 1).astype(np.float32) / max(1.0, np.abs(xx).max() / 0.8), SR)


sb, sd = beats_of([(12, 120.0), (12, 150.0)], t0=0.6)
wav = os.path.join(TMP, 'Tempo Song 120.wav')
render(sb[:-1], sb[sd[:-1]], wav, float(sb[-1]) + 1.5)


def fake_neural(srcs):
    out = {}
    for k, seed in (('mix', 21), ('drums', 22)):
        rr = run_of(sb, sb[sd], float(sb[-1]) + 1.0, 0.002, seed)
        out[k] = dict(rr, raw_beats=rr['beats'], raw_downbeats=rr['downbeats'], fingerprint='test-' + k,
                      seconds=0.0, cached=False, model='test')
    return out


root = os.path.join(TMP, 'songs')
song_a = os.path.join(root, 'Tempo Song 120 0001')
t0_ = time.time()
info = analyze.run([{'path': wav, 'role': 'MIX'}], song_a, fps=24, neural_fn=lambda s: {'mix': fake_neural(s)['mix']})
B = info['beats']
segs = [(e['bar'], round(e['bpm'])) for e in B['tempo_map']]
check('a whole analysis of a synthetic song 120 -> 150 (%.1f s): Tempo Map, bar 13 at 150' % (time.time() - t0_),
      B['mode'] == 'MAP' and segs == [(1, 120), (13, 150)], B['mode'], segs)
own_t = info.get('own_tracker') or {}
check('...Mixxer\'s own tracker is kept with the analysis (for the Tempo Check), its beats and tempo',
      len(own_t.get('beats') or []) > 40 and own_t.get('bpm', 0) > 60, own_t.get('bpm'), own_t.get('mode'))
check('...the vote is kept with the grid (one run here: medium confidence, the mix)',
      (B.get('neural') or {}).get('vote', {}).get('used') == 'mix', (B.get('neural') or {}).get('vote'))

# ====================================================================================== 6. the Tempo Check
def fake_song(name, folder, bpm, mix=None, drums=None, own=None, hint_name=None, vote=None, user=False, n=200):
    d = os.path.join(root, folder)
    os.makedirs(d, exist_ok=True)
    beat = lambda q: (0.5 + np.arange(n) * 60.0 / q).round(4).tolist() if q else []
    b = {'mode': 'STEADY', 'bpm': float(bpm), 'bpm_min': float(bpm), 'bpm_max': float(bpm), 'beat_times': beat(bpm),
         'tempo_map': [{'bar': 1, 'bpm': float(bpm)}], 'neural': {'source': 'drums', 'confidence': 'high',
                                                                 'vote': vote or {'used': 'drums', 'spans': [],
                                                                                  'confidence': 'high'}}}
    if user:
        b['forced_bpm'] = True
    info_ = {'name': hint_name or name, 'beats': b, 'sources': [{'role': 'MIX', 'name': hint_name or name, 'path': ''}],
             'beat_this': {k: {'beats': beat(q)} for k, q in (('mix', mix), ('drums', drums)) if q},
             'own_tracker': {'bpm': own or 0, 'beats': beat(own)} if own else {}}
    with open(os.path.join(d, 'analysis.json'), 'w') as f:
        json.dump(info_, f)
    return d


fake_song('Agree Song', 'Agree Song 0002', 128, mix=128, drums=128, own=128)
fake_song('Double Song', 'Double Song 0003', 87, mix=87, drums=87, own=174)
fake_song('174 Wraith', '174 Wraith 0004', 128, mix=128, drums=128, own=128)
fake_song('Split Song', 'Split Song 0005', 140, mix=140, drums=140, own=140,
          vote={'used': 'drums', 'confidence': 'low', 'spans': [{'t0': 30.0, 't1': 52.0, 'resolved': False,
                                                                  'winner': 'drums', 'bpm': {}}]})
fake_song('Yours', 'Yours 0006', 100, mix=200, drums=200, own=200, user=True)
fake_song('Old Song', 'Old Song 0007', 120)
os.makedirs(os.path.join(root, '_jobs'), exist_ok=True)                 # Mixxer's own folders are left alone
before = {p: os.path.getmtime(p) for p in [os.path.join(dp, f) for dp, _, fs in os.walk(root) for f in fs]}
out = os.path.join(TMP, 'report')
job = os.path.join(TMP, 'tc_job.json')
with open(job, 'w') as f:
    json.dump({'root': root, 'out': out, 'status': os.path.join(out, 'status.json'), 'rerun': True}, f)
tempocheck.main([job])
rep = json.load(open(os.path.join(out, 'tempo_check.json')))
by = {r['song']: r for r in rep['songs']}
check('the Tempo Check reads every song folder (7) and nothing else', len(rep['songs']) == 7, sorted(by))
check('...a song all detectors agree on: agree', by['Agree Song']['verdict'] == 'agree', by['Agree Song'])
check('...one where Mixxer\'s own tracker counts double: half / double, saying so',
      by['Double Song']['verdict'] == 'octave' and 'double' in by['Double Song']['why'], by['Double Song']['why'])
check('...a file name that says another tempo (174 vs 128): check, saying so',
      by['174 Wraith']['verdict'] == 'check' and '174' in by['174 Wraith']['why'], by['174 Wraith']['why'])
check('...a stretch Beat This!\'s runs disagree on that stayed unsure: check',
      by['Split Song']['verdict'] == 'check' and 'disagree for 22 s' in by['Split Song']['why'], by['Split Song']['why'])
check('...a tempo you set: yours (whatever the detectors say)', by['Yours']['verdict'] == 'yours')
check('...a song analysed before Beat This! (no runs, no own tracker kept, its files gone): no data',
      by['Old Song']['verdict'] == 'n/a', by['Old Song'])
check('...the synthetic analysed song: Mixxer\'s own tracker read from the analysis, the mix run, agree',
      by[info['name']]['own_from'] == 'analysis' and by[info['name']]['bt_mix'] and
      by[info['name']]['verdict'] in ('agree', 'octave'), by[info['name']])
check('...the ones to check first', [r['verdict'] for r in rep['songs']][:2] == ['check', 'check'],
      [r['verdict'] for r in rep['songs']])
rows = list(csv.DictReader(open(os.path.join(out, 'tempo_check.csv'))))
check('...a CSV with every song (song, verdict, why, hint, own, Beat This! mix and drums, project ...)',
      len(rows) == 7 and {'song', 'verdict', 'why', 'hint', 'own', 'bt_mix', 'bt_drums', 'project'} <= set(rows[0]),
      list(rows[0])[:8])
after = {p: os.path.getmtime(p) for p in [os.path.join(dp, f) for dp, _, fs in os.walk(root) for f in fs]}
check('...read only: no file in the song folders was written or added', before == after,
      sorted(set(after) - set(before)))
# a song analysed before v17: its own tracker run again from its audio (without the file-name hint)
d_old = os.path.join(root, 'Tempo Song 120 0001')
ai = json.load(open(os.path.join(d_old, 'analysis.json')))
ai.pop('own_tracker', None)
d2 = os.path.join(TMP, 'songs2', 'Before v17 0008')
os.makedirs(d2)
with open(os.path.join(d2, 'analysis.json'), 'w') as f:
    json.dump(ai, f)
row = tempocheck.song_row(d2, rerun=True, tmp=TMP)
check('a song analysed before v17: Mixxer\'s own tracker run again from its audio (%s BPM, %s)' % (
    row['own'], row['own_from']), row['own_from'] == 'run again' and row['own'] and
      (abs(row['own'] - 120) < 3 or abs(row['own'] - 150) < 3 or abs(row['own'] - 135) < 10), row['why'])
check('the hint comes from the file name ("Tempo Song 120")', row['hint'] == 120.0, row['hint'])

shutil.rmtree(TMP, ignore_errors=True)
print('RESULT pass %d fail %d' % (RES['pass'], RES['fail']))
sys.exit(1 if RES['fail'] else 0)
