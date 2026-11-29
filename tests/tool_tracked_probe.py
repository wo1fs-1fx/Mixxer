"""Probe: the synthetic tempo song of bl_bpmtempo.py analysed through the same chain of Track panel edits, in plain
Python, watching memory and time (the Tracked step after /2 was killed). Stops itself over a memory limit.

    python3 tool_tracked_probe.py <src> <out_dir> [limit GB]
"""
import json
import os
import resource
import sys
import threading
import time
import traceback
import wave

SRC, OUT = sys.argv[1], sys.argv[2]
LIMIT = float(sys.argv[3]) if len(sys.argv) > 3 else 6.0
sys.path.insert(0, SRC)
import numpy as np  # noqa: E402

os.makedirs(OUT, exist_ok=True)
FPS_N = 50.0
PARTS = [(16, 120.0), (16, 150.0)]
PEAK = {'gb': 0.0, 'stage': ''}


def log(*a):
    print('MXTP', *a, flush=True)


def rss_gb():
    r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return r / (1024.0 ** 3) if sys.platform == 'darwin' else r / (1024.0 ** 2)


def watch():
    import subprocess
    while True:
        time.sleep(0.25)
        try:
            out = subprocess.run(['ps', '-o', 'rss=', '-p', str(os.getpid())], capture_output=True, text=True).stdout
            gb = float(out.strip()) / (1024.0 ** 2)
        except Exception:
            continue
        PEAK['gb'] = max(PEAK['gb'], gb)
        if gb > LIMIT:
            print('MXTP OVER THE LIMIT: %.2f GB in %s' % (gb, PEAK['stage']), flush=True)
            traceback.print_stack(sys._current_frames()[threading.main_thread().ident])
            sys.stdout.flush()
            os._exit(3)


def truth(t0=0.6):
    beats, downs, t = [], [], t0
    for bars, q in PARTS:
        for _ in range(bars):
            downs.append(len(beats))
            for _k in range(4):
                beats.append(t)
                t += 60.0 / q
    beats.append(t)
    downs.append(len(beats) - 1)
    return np.array(beats), np.array(downs)


def bumps(times, n, peak=6.0, width=1.2, base=-8.0):
    t = np.arange(n) / FPS_N
    x = np.full(n, base)
    for c in times:
        x = np.maximum(x, base + (peak - base) * np.exp(-0.5 * ((t - c) * FPS_N / width) ** 2))
    return x


def render_song(path, bt, dn, seconds, sr=44100):
    rng = np.random.default_rng(11)
    n = int(seconds * sr)
    x = np.zeros(n)
    tt = np.arange(int(0.25 * sr)) / sr
    kick = np.sin(2 * np.pi * np.cumsum(45 + 90 * np.exp(-tt * 35)) / sr) * np.exp(-tt * 12)
    snare = np.convolve(rng.standard_normal(len(tt)), np.ones(3) / 3, 'same') * np.exp(-tt * 22) * 0.5
    bass = np.sin(2 * np.pi * 55 * tt) * np.exp(-tt * 3) * 0.5
    dset = set(int(i) for i in dn)
    for k, t in enumerate(bt[:-1]):
        i = int(t * sr)
        s = kick if (k in dset or k % 2 == 0) else snare
        e = min(n, i + len(s))
        x[i:e] += s[:e - i]
        if k in dset:
            x[i:e] += bass[:e - i]
    x = x / max(1e-9, np.abs(x).max()) * 0.8
    pcm = (np.clip(x, -1, 1) * 32767).astype('<i2')
    with wave.open(path, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(np.repeat(pcm[:, None], 2, axis=1).tobytes())


threading.Thread(target=watch, daemon=True).start()
from mixxer.engine import analyze, tempomap  # noqa: E402

bt, dn = truth()
dur = float(bt[-1]) + 1.5
wav = os.path.join(OUT, 'probe_song.wav')
render_song(wav, bt, dn, dur)
nfr = int(dur * FPS_N)


def neural(srcs):
    out = {}
    for k, j in (('mix', 0.002), ('drums', 0.0015)):
        b_ = bt + np.random.default_rng(len(k)).normal(0.0, j, len(bt))
        bl, dl = bumps(b_, nfr), bumps(bt[dn], nfr, peak=5.0)
        r = tempomap.neural_result(bl, dl)
        out[k] = dict(beats=r['beats'].tolist(), downbeats=r['downbeats'].tolist(), beat_logits=bl,
                      down_logits=dl, fingerprint='test-' + k, device='cpu', seconds=0.0, cached=False)
    return out


AD = os.path.join(OUT, 'analysis')
edits = [{'at': 32.6017, 'op': 'bpm', 'bpm': 160.0}, {'at': 1.0983, 'op': 'bpm', 'bpm': 240.0}]
steps = [('as analysed', {}),
         ('half (steady 76)', dict(force_mode='STEADY', downbeat_time=1.0833333333333333, hint_bpm=76.37594338201588,
                                   grid={'map_edits': edits})),
         ('tracked after half', dict(force_mode='TRACKED', downbeat_time=1.0833333333333333,
                                     hint_bpm=76.37594338201588, grid={'map_edits': edits})),
         ('tracked plain hint 76', dict(force_mode='TRACKED', hint_bpm=76.4)),
         ('tracked plain', dict(force_mode='TRACKED')),
         ('reset', {})]
res = {}
for name, kw in steps:
    PEAK['stage'] = name
    t0 = time.time()
    try:
        info = analyze.run([{'path': wav, 'role': 'MIX'}], AD, fps=24, neural_fn=neural, **kw)
        b = info['beats']
        res[name] = dict(secs=round(time.time() - t0, 2), mode=b.get('mode'), bpm=round(float(b.get('bpm') or 0), 2),
                         beats=len(b.get('beat_times') or []), peak_gb=round(PEAK['gb'], 2))
    except Exception:
        res[name] = dict(error=traceback.format_exc()[-600:], secs=round(time.time() - t0, 2))
    log(name, json.dumps(res[name]))
json.dump(res, open(os.path.join(OUT, 'probe.json'), 'w'), indent=1)
log('DONE peak %.2f GB' % PEAK['gb'])
