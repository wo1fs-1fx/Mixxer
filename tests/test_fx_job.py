"""End-to-end test of the FX job on a synthetic song (plain Python + numpy):
python3 tests/test_fx_job.py [src_dir] [work_dir]"""
import json
import os
import shutil
import subprocess
import sys
import time

import numpy as np

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'src')
WORK = sys.argv[2] if len(sys.argv) > 2 else '/tmp/mx_fxjob_test'
sys.path.insert(0, SRC)
from mixxer.engine import analyze, audio_io, fxdefs  # noqa: E402

shutil.rmtree(WORK, ignore_errors=True)
os.makedirs(WORK)
SR, DUR, BPM = 44100, 16.0, 120.0
n = int(SR * DUR)
t = np.arange(n) / SR
rng = np.random.default_rng(0)
beat = 60.0 / BPM
drums = np.zeros(n)
for k in range(int(DUR / beat) + 1):
    a = int(k * beat * SR)
    L = int(0.25 * SR)
    seg = np.sin(2 * np.pi * 55 * np.arange(L) / SR) * np.exp(-np.arange(L) / (0.07 * SR))
    drums[a:a + L] += 0.8 * seg[:max(0, min(L, n - a))]
    h = int((k + 0.5) * beat * SR)
    Lh = int(0.03 * SR)
    if h < n:
        m = min(Lh, n - h)
        drums[h:h + m] += 0.35 * rng.standard_normal(m) * np.exp(-np.arange(m) / (0.008 * SR))
    if k % 2 == 1:
        Ls = int(0.12 * SR)
        m = min(Ls, n - a)
        drums[a:a + m] += 0.3 * rng.standard_normal(m) * np.exp(-np.arange(m) / (0.04 * SR))
bass = 0.25 * np.sin(2 * np.pi * 55 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.5 * t)) * (t > 8.0)
pad = 0.06 * (np.sin(2 * np.pi * 330 * t) + np.sin(2 * np.pi * 415 * t)) * (t > 4.0)
mix = drums + bass + pad
for nm, sig in (('song.wav', mix), ('song_Drums.wav', drums), ('song_Bass.wav', bass), ('song_Other.wav', pad)):
    audio_io.write_wav(os.path.join(WORK, nm), np.stack([sig, sig * 0.95], 1) * 0.7, SR)
items = [{'path': os.path.join(WORK, 'song.wav'), 'role': 'MIX'},
         {'path': os.path.join(WORK, 'song_Drums.wav'), 'role': 'DRUMS'},
         {'path': os.path.join(WORK, 'song_Bass.wav'), 'role': 'BASS'},
         {'path': os.path.join(WORK, 'song_Other.wav'), 'role': 'OTHER'}]
adir = os.path.join(WORK, 'cache')
t0 = time.time()
info = analyze.run(items, adir, fps=24, hint_bpm=120)
print('analysis %.1fs  bpm %.1f  sections %s' % (time.time() - t0, info['beats']['bpm'],
                                                  [(s['label'], round(s['start'], 1)) for s in info['sections']]))
fxd = os.path.join(adir, 'fx')
os.makedirs(fxd, exist_ok=True)


def item(plug, **kw):
    st = fxdefs.defaults(plug)
    for k, v in kw.items():
        p = fxdefs.param(plug, k)
        if p['kind'] == 'enum' and isinstance(v, str):
            v = [i[0] for i in p['items']].index(v)
        st[k] = v
    return {'type': plug, 'on': True, 'params': st}


master = [item('sidechain', depth=0.6)]
drum_chain = [item('autofilter', mode='LP24', cutoff=250.0, mod='OFF'), item('space', mix=0.2)]
renders = [
    {'lane': 'drums', 'role': 'DRUMS', 'src': items[1]['path'], 'chain': drum_chain + master,
     'out': os.path.join(fxd, 'drums_a.wav'), 'key': 'a'},
    {'lane': 'bass', 'role': 'BASS', 'src': items[2]['path'], 'chain': master,
     'out': os.path.join(fxd, 'bass_a.wav'), 'key': 'b'},
    {'lane': 'other', 'role': 'OTHER', 'src': items[3]['path'], 'chain': master,
     'out': os.path.join(fxd, 'other_a.wav'), 'key': 'c'},
]
ev = [{'id': 's1', 'type': 'riser', 'on': True, 'params': fxdefs.sfx_defaults('riser')},
      {'id': 's2', 'type': 'impact', 'on': True, 'params': fxdefs.sfx_defaults('impact')}]
for e in ev:
    e['params']['where'] = [a[0] for a in fxdefs.SFX_ANCHORS].index('BARS4')
job = {'mode': 'fx', 'status': os.path.join(fxd, 'status.json'), 'analysis_dir': adir, 'fx_dir': fxd,
       'renders': renders, 'sfx': {'events': ev, 'chain': master, 'out': os.path.join(fxd, 'sfx_a.wav')},
       'viz': {'out': os.path.join(fxd, 'viz_a.npz'), 'monitor': 'STEMS',
               'heard': {'drums': True, 'bass': True, 'other': False, 'sfx': True}, 'mixchain': []},
       'chans': {}, 'kick_times': [], 'fps': 24, 'n_frames': info['n_frames']}
jp = os.path.join(fxd, 'job.json')
json.dump(job, open(jp, 'w'))
t0 = time.time()
r = subprocess.run([sys.executable, '-s', os.path.join(SRC, 'mixxer', 'engine', 'pipeline.py'), jp],
                   capture_output=True, text=True)
print(r.stdout[-1500:], r.stderr[-1500:])
st = json.load(open(job['status']))
print('job %.1fs' % (time.time() - t0), st['message'], st.get('error'))
res = st['result']
z = np.load(res['viz']['file'])
orig = np.load(os.path.join(adir, 'arrays.npz'))
fails = []


def check(name, cond, info=''):
    print('%-50s %s %s' % (name, 'ok ' if cond else 'FAIL', info))
    if not cond:
        fails.append(name)


check('processed files written', all(os.path.exists(p) for p in res['files'].values()), str(res['files']))
check('sfx file written', os.path.exists(res['sfx']['file']))
check('sfx placed every 4 bars', len(res['sfx']['places']['s1']) >= 1, str(res['sfx']['places']))
keys = res['viz']['keys']
print('viz keys', keys)
check('muted Other -> zero spectrum', float(np.abs(z['spec_other'].astype(np.float32)).max()) == 0.0)
check('muted Other -> zero waveform', float(np.abs(z['wave_other'].astype(np.float32)).max()) == 0.0)
hats_o = orig['ch_hats'].astype(np.float32)
hats_n = z['ch_hats'].astype(np.float32)
check('low-passed drums -> hats channel emptied', hats_n.max() < 0.3 * max(hats_o.max(), 1e-6),
      '%.3f -> %.3f' % (hats_o.max(), hats_n.max()))
kick_o, kick_n = orig['ch_kick'], z['ch_kick']
check('kick channel survives the low-pass', kick_n.max() > 0.3, '%.3f -> %.3f' % (kick_o.max(), kick_n.max()))
check('mix spectrum recomputed', 'spec_mix' in keys and 'wave_mix_l' in keys)
check('sfx channels present', 'ch_sfx' in keys and 'ch_sfx_hit' in keys and float(z['ch_sfx_hit'].max()) > 0.5)
check('kick_acc recomputed', 'ch_kick_acc' in keys)
y, sr = audio_io.load(res['files']['drums'])
check('drum file same length as source', abs(len(y) - n) < 2, '%d vs %d' % (len(y), n))
# second run: everything cached -> fast
t0 = time.time()
r = subprocess.run([sys.executable, '-s', os.path.join(SRC, 'mixxer', 'engine', 'pipeline.py'), jp],
                   capture_output=True, text=True)
st2 = json.load(open(job['status']))
check('second run uses the cached renders', st2['result']['elapsed'] < st['result']['elapsed'] + 0.5,
      '%.2fs vs %.2fs' % (st2['result']['elapsed'], st['result']['elapsed']))

# audio tracks dropped into the song: a clap at 22.05 kHz on track 1 (two regions), a tone on muted track 2
sr2 = 22050
Lc = int(0.25 * sr2)
clap = 0.8 * rng.standard_normal(Lc) * np.exp(-np.arange(Lc) / (0.03 * sr2))
clap_p = os.path.join(WORK, 'clap.wav')
audio_io.write_wav(clap_p, np.stack([clap, clap], 1), sr2)
tone_p = os.path.join(WORK, 'tone.wav')
tt = np.arange(int(2.0 * SR)) / SR
audio_io.write_wav(tone_p, np.stack([0.5 * np.sin(2 * np.pi * 880 * tt)] * 2, 1), SR)
trk = [{'key': 'aud1', 'regions': [[clap_p, 4.0, 0.0, 0.25], [clap_p, 10.0, 0.0, 0.25]]},
       {'key': 'aud2', 'regions': [[tone_p, 6.0, 0.5, 1.0]]}]
job3 = dict(job, renders=[], sfx=None,
            viz={'out': os.path.join(fxd, 'viz_t.npz'), 'monitor': 'STEMS', 'follow': True, 'tracks': trk,
                 'heard': {'drums': True, 'bass': True, 'other': True, 'aud1': True, 'aud2': False}, 'mixchain': []})
jp3 = os.path.join(fxd, 'job3.json')
json.dump(job3, open(jp3, 'w'))
r = subprocess.run([sys.executable, '-s', os.path.join(SRC, 'mixxer', 'engine', 'pipeline.py'), jp3],
                   capture_output=True, text=True)
st3 = json.load(open(job3['status']))
print('tracks job', st3['message'], st3.get('error'), r.stderr[-800:])
z3 = np.load(st3['result']['viz']['file'])
k3 = st3['result']['viz']['keys']
check('track channels present', all(('ch_' + k) in k3 for k in ('aud1', 'aud1_hit', 'aud2', 'aud2_hit')), str(k3))
h1 = z3['ch_aud1_hit'].astype(np.float32)
fr = lambda s: int(round(s * 24))  # noqa: E731
check('track hits at 4 s and 10 s', h1[fr(4.0) - 1:fr(4.0) + 3].max() > 0.5 and h1[fr(10.0) - 1:fr(10.0) + 3].max() > 0.5
      and h1[fr(6.0):fr(9.0)].max() < 0.2, '%.2f %.2f' % (h1[fr(4.0) - 1:fr(4.0) + 3].max(), h1[fr(6.0):fr(9.0)].max()))
check('muted track -> zero channels', float(np.abs(z3['ch_aud2'].astype(np.float32)).max()) == 0.0)
w1 = z3['wave_aud1'].astype(np.float32)
wsr = 8000.0 * len(w1) / max(len(z3['wave_aud1']), 1)
check('track waveform present', float(np.abs(w1).max()) > 0.2)
wm = z3['wave_mix'].astype(np.float32) if 'wave_mix' in k3 else None
wo = orig['wave_mix'].astype(np.float32)
a, b = int(4.0 * 8000), int(4.12 * 8000)
check('the mix the visualizers read includes the track', wm is not None and
      float(np.abs(wm[a:b] - wo[a:b]).max()) > 0.05)
job4 = dict(job3, viz=dict(job3['viz'], follow=False, out=os.path.join(fxd, 'viz_t2.npz')))
jp4 = os.path.join(fxd, 'job4.json')
json.dump(job4, open(jp4, 'w'))
subprocess.run([sys.executable, '-s', os.path.join(SRC, 'mixxer', 'engine', 'pipeline.py'), jp4],
               capture_output=True, text=True)
st4 = json.load(open(job4['status']))
z4 = np.load(st4['result']['viz']['file'])
check('Visuals Follow off: a muted track still drives its channels', float(z4['ch_aud2'].max()) > 0.3)
check('Visuals Follow off: the song lanes keep the originals', 'spec_drums' not in st4['result']['viz']['keys'])
print('RESULT', 'PASS' if not fails else 'FAIL %s' % fails)
