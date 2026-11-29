"""End to end on the Mac (Blender's Python, Mixxer's runtime): a song excerpt through the job process with stem sets,
the way the add-on asks for them. Each step is one job, like a drop, a Compare Models, a set switch or Split Drums:

  A  Fast (htdemucs) - a drop as before (the cache key and the stem listing keep their old form)
  B  Compare Models: htdemucs + BS-RoFormer SW - Fast is reused, SW splits, the current analysis stays
  C  switch to the SW set - the split is reused, the analysis runs on SW's six stems
  D  per stem: drums + bass SW, vocals Best (htdemucs_ft), Other = the rest of the mix - Best splits, nothing else
  E  D + Split Drums - DrumSep on D's drums; kick / snare / hats / toms / cymbals from the pieces
  F  the SW set + Split Drums - the same drums audio: DrumSep's pieces are reused
  G  back to Fast without Split Drums - the analysis kept for it comes back, no new analysis

    <blender python3.13> -s -E tool_stems_check.py <src> <runtime_dir> <out_dir> <song file> <start_s> <dur_s>
"""
import json
import os
import shutil
import sys
import time

import numpy as np

SRC, RT, OUT, SONG = sys.argv[1:5]
START, DUR = float(sys.argv[5]), float(sys.argv[6])
sys.path.insert(0, SRC)
from mixxer.engine import audio_io, pipeline, stemsets  # noqa: E402
from mixxer.sep import models  # noqa: E402

RES = {'pass': 0, 'fail': 0}


def check(name, ok, *info):
    RES['pass' if ok else 'fail'] += 1
    print('PASS' if ok else 'FAIL', name, *info, flush=True)


os.makedirs(OUT, exist_ok=True)
song_dir = os.path.join(OUT, 'Excerpt 0000test')
shutil.rmtree(song_dir, ignore_errors=True)
x, sr = audio_io.load(SONG, tmpdir=os.path.join(OUT, '_tmp'))
a = int(START * sr)
mix = os.path.join(OUT, 'Excerpt.wav')
audio_io.write_wav(mix, x[a:a + int(DUR * sr)], sr, 16)
print('excerpt %.0f s at %d Hz' % (DUR, sr), flush=True)


def make_job(tag, stemset, key, drums_split=False):
    return {'inputs': [{'path': mix, 'role': 'MIX', 'use': True}], 'out_dir': song_dir,
            'status': os.path.join(OUT, 'status_%s.json' % tag), 'fps': 24, 'separate': True,
            'model': stemset.get('id') or 'htdemucs', 'device': 'auto', 'sep_site': os.path.join(RT, 'site'),
            'torch_home': os.path.join(RT, 'torch_home'), 'beats_site': os.path.join(RT, 'site_beats'),
            'runtime': RT, 'hint_bpm': None, 'song_name': 'Excerpt', 'force_mode': None, 'downbeat_time': None,
            'cache_key': key, 'channel_overrides': None, 'force_bpm': None, 'beats_per_bar': 4, 'neural': True,
            'grid': {}, 'stemset': stemset, 'drums_split': drums_split}


def job(tag, stemset, key, drums_split=False):
    d = make_job(tag, stemset, key, drums_split)
    t0 = time.time()
    pipeline.run(d)
    secs = time.time() - t0
    stt = json.load(open(d['status']))
    info = json.load(open(os.path.join(song_dir, 'analysis.json')))
    print('--- %s: %.1f s, %s' % (tag, secs, stt['message'][:110]), flush=True)
    return secs, stt, info


def roles_of(info):
    return [s['role'] for s in info['sources']]


def hits(info, name):
    return (info['channels'].get(name) or {}).get('hits')


# A: a drop with Fast, as before
ta, sa, ia = job('A', {'id': 'htdemucs'}, 'key|htdemucs')
la = stemsets.read_listing(song_dir, 'htdemucs')
check('A: Fast splits the song into its own folder, listed as before (stems/stems_htdemucs.json)',
      la is not None and all(os.path.dirname(p).endswith(os.path.join('stems', 'htdemucs')) for _, p in la['stems']))
check('A: the four Demucs stems, analysed (kick / snare / hats from the drums stem)',
      sorted(roles_of(ia)) == ['BASS', 'DRUMS', 'MIX', 'OTHER', 'VOCALS'] and
      ia['channels']['kick']['source'] == 'DRUMS' and 'toms' not in ia['channels'], roles_of(ia))
ra = (ia.get('separation') or {}).get('residual_db')
check('A: its residual level is shown (%s dB)' % ra, ra is not None and ra < -15)

# B: Compare Models
tb, sb, ib = job('B', {'id': 'htdemucs', 'compare': ['htdemucs', 'bs_roformer_sw']}, 'key|htdemucs')
lb = stemsets.read_listing(song_dir, 'bs_roformer_sw')
check('B: Compare Models: both sets are the song\'s (%s)' % [s['id'] for s in stemsets.sets(song_dir)],
      [s['id'] for s in stemsets.sets(song_dir)] == ['htdemucs', 'bs_roformer_sw'])
check('B: SW made its six stems', lb is not None and sorted(r for r, _ in lb['stems']) ==
      ['BASS', 'DRUMS', 'GUITAR', 'KEYS', 'OTHER', 'VOCALS'])
check('B: each set has its residual level (Fast %s dB, SW %s dB)' % (
    la['info'].get('residual_db'), lb['info'].get('residual_db')),
    la['info'].get('residual_db') is not None and lb['info'].get('residual_db') is not None)
check('B: the song keeps its stems and analysis (Fast is the current set)', sb['result'].get('cached') and
      ib['separation']['set'] == 'htdemucs')
check('B: SW\'s time on this Mac is remembered for the picker: %s' % models.speed_text(RT, 'bs_roformer_sw'),
      models.speed_text(RT, 'bs_roformer_sw').endswith('(measured)'))

# C: one click to the SW set
tc, sc_, ic = job('C', {'id': 'bs_roformer_sw'}, 'key|bs_roformer_sw')
check('C: switching to SW re-uses its split (%.1f s, analysis only)' % tc, ic['separation'].get('reused') and
      ic['separation']['set'] == 'bs_roformer_sw')
check('C: the analysis runs on SW\'s stems: guitar and keys channels', 'GUITAR' in roles_of(ic) and
      'KEYS' in roles_of(ic) and hits(ic, 'guitar_hit') is not None and hits(ic, 'keys_hit') is not None)

# D: a model per stem
picks = {'drums': 'bs_roformer_sw', 'bass': 'bs_roformer_sw', 'vocals': 'htdemucs_ft', 'other': 'rest'}
cid = stemsets.custom_id(picks)
td, sd, idd = job('D', {'id': cid, 'picks': picks}, 'key|' + cid)
ld = stemsets.read_listing(song_dir, cid)
check('D: per stem: drums and bass from SW, vocals from Best, Other the rest (%s)' % idd['separation']['label'],
      ld is not None and idd['separation']['set'] == cid and sorted(roles_of(idd)) ==
      ['BASS', 'DRUMS', 'MIX', 'OTHER', 'VOCALS'])
check('D: ... only Best had to split (SW re-used)', stemsets.read_listing(song_dir, 'htdemucs_ft') is not None and
      stemsets.read_listing(song_dir, 'bs_roformer_sw')['info'].get('seconds') == lb['info'].get('seconds'))
check('D: ... the set adds up to the song (Other is the rest): %s dB' % ld['info'].get('residual_db'),
      ld['info'].get('residual_db') is not None and ld['info']['residual_db'] < -60)
same = audio_io.load(dict(ld['stems'])['DRUMS'])[0]
check('D: ... its drums are SW\'s drums', abs(same - audio_io.load(dict(lb['stems'])['DRUMS'])[0]).max() < 1e-6)

# E: Split Drums
te, se, ie = job('E', {'id': cid, 'picks': picks}, 'key|' + cid + '+ds', drums_split=True)
ds = ie.get('drumsep') or {}
check('E: Split Drums: DrumSep\'s pieces of the drums (%s)' % ', '.join(r for r in roles_of(ie) if r in
                                                                         stemsets.DRUM_ROLES),
      all(r in roles_of(ie) for r in stemsets.DRUM_ROLES))
check('E: kick, snare, hats, toms and cymbals come from their pieces (kick %s, snare %s, hats %s, toms %s, '
      'cymbals %s hits)' % tuple(hits(ie, k) for k in ('kick', 'snare', 'hats', 'toms', 'cymbals')),
      [ie['channels'][k]['source'] for k in ('kick', 'snare', 'hats', 'toms', 'cymbals')] ==
      ['KICK', 'SNARE', 'HIHAT', 'TOMS', 'CYMBALS'] and all(hits(ie, k) for k in ('kick', 'snare')))
check('E: the drums stem\'s level channel stays (drums), and the stem sum counts the drums once',
      ie['channels']['drums']['source'] == 'DRUMS' and not ie['mix_is_stem_sum'])
pcs = dict(stemsets.read_drumsep(song_dir, ds['fingerprint'])['stems'])
dr_x, dr_sr = audio_io.load(dict(ld['stems'])['DRUMS'])
tot = sum(audio_io.load(pcs[r])[0].astype(np.float64)[:len(dr_x)] for r in stemsets.DRUM_ROLES)
r_all = stemsets.residual_db(dr_x, [tot])
check('E: DrumSep\'s six pieces cover the drums within %s dB; with Drums (rest) they add up to them (%.0f dB)' % (
    ds.get('residual_db'), r_all), ds.get('residual_db') is not None and ds['residual_db'] < -10 and r_all < -60)
k_dr, k_pc = hits(idd, 'kick'), hits(ie, 'kick')
print('    kick hits: drums-stem band %s -> kick piece %s; snare %s -> %s' % (
    k_dr, k_pc, hits(idd, 'snare'), hits(ie, 'snare')), flush=True)

# F: the SW set with Split Drums: the same drums, so the same pieces
tf, sf, if_ = job('F', {'id': 'bs_roformer_sw'}, 'key|bs_roformer_sw+ds', drums_split=True)
check('F: the SW set\'s drums are D\'s drums: DrumSep is not run again (%.1f s)' % tf,
      (if_.get('drumsep') or {}).get('reused') and if_['drumsep']['fingerprint'] == ds.get('fingerprint'))

# G: back to Fast, drums in one stem
tg, sg, ig = job('G', {'id': 'htdemucs'}, 'key|htdemucs')
check('G: back to Fast: the analysis made for it comes back (%.1f s, no new analysis)' % tg,
      sg['result'].get('cached') and ig['separation']['set'] == 'htdemucs' and 'drumsep' not in ig and tg < 10)
check('G: ... it is A\'s analysis', ig['channels']['kick']['hit_times'] == ia['channels']['kick']['hit_times'])
n_an = len(os.listdir(os.path.join(song_dir, 'analyses')))
check('G: one kept analysis per settings (%d)' % n_an, n_an == 5)

# H: a song from an earlier Mixxer: its stem listing has no residual level; a tempo change runs in a fresh job
# process (as the add-on starts it), where nothing is split and no splitter package has been loaded yet
import subprocess  # noqa: E402
lp = stemsets.listing_path(song_dir, 'htdemucs')
old = json.load(open(lp))
old['info'].pop('residual_db', None)
json.dump(old, open(lp, 'w'))
before = open(lp).read()
jh = make_job('H', {'id': 'htdemucs'}, 'key|htdemucs|hint130')
jh['hint_bpm'] = 130.0
jp = os.path.join(OUT, 'job_H.json')
json.dump(jh, open(jp, 'w'))
r = subprocess.run([sys.executable, '-s', '-E', os.path.join(SRC, 'mixxer', 'engine', 'pipeline.py'), jp],
                   capture_output=True, text=True, timeout=900)
sth = json.load(open(jh['status']))
check('H: an earlier song\'s tempo change re-analyses in a fresh job, its stem listing left as it was',
      r.returncode == 0 and sth.get('done') and not sth.get('error') and open(lp).read() == before,
      sth.get('message'), (r.stdout + r.stderr)[-400:] if r.returncode else '')
print('times: A %.0f s  B %.0f s  C %.0f s  D %.0f s  E %.0f s  F %.0f s  G %.1f s' % (ta, tb, tc, td, te, tf, tg))
print('RESULT pass %d fail %d' % (RES['pass'], RES['fail']))
