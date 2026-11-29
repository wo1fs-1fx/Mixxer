"""The new splitting models on the Mac (Blender's Python, Mixxer's runtime): download, strict loading, a split on the
Apple GPU against the CPU, timing, the residual check, and DrumSep on a drums stem.

    <blender python3.13> -s -E tool_models_check.py <src> <runtime> <out_dir> <mix.wav> <reference drums.wav>
                         [start_s] [seconds]

Prints PASS / FAIL lines and a RESULT line; the excerpt's stems are written to out_dir.
"""
import json
import os
import sys
import time

import numpy as np

SRC, RT, OUT, MIX, REF_DRUMS = sys.argv[1:6]
START = float(sys.argv[6]) if len(sys.argv) > 6 else 60.0
SECS = float(sys.argv[7]) if len(sys.argv) > 7 else 30.0
sys.path.insert(0, SRC)
sys.path.insert(1, os.path.join(RT, 'site'))          # torch (Mixxer's runtime) before nets imports it
from mixxer.engine import audio_io  # noqa: E402
from mixxer.sep import download, models, nets, separate  # noqa: E402

SITE, TH = os.path.join(RT, 'site'), os.path.join(RT, 'torch_home')
RES = {'pass': 0, 'fail': 0}
REPORT = {}
os.makedirs(OUT, exist_ok=True)


def check(name, ok, *info):
    RES['pass' if ok else 'fail'] += 1
    print('PASS' if ok else 'FAIL', name, *info, flush=True)


def excerpt(path, out):
    x, sr = audio_io.load(path, tmpdir=OUT)
    a, b = int(START * sr), int((START + SECS) * sr)
    audio_io.write_wav(out, x[a:b], sr, 32)
    return out, sr


def agreement(ref, est):
    """10 log10(|ref|^2 / |ref - est|^2): how close est is to ref (dB)."""
    n = min(ref.shape[-1], est.shape[-1])
    r, e = ref[..., :n].astype(np.float64), est[..., :n].astype(np.float64)
    return 10 * np.log10((np.sum(r * r) + 1e-12) / (np.sum((r - e) ** 2) + 1e-12))


separate._setup(SITE, TH)
import torch  # noqa: E402

# ------------------------------------------------------------------------------------ 1. downloads
for mid in ('bs_roformer_sw', models.DRUMSEP):
    t0 = time.time()
    if not models.weights_present(RT, mid):
        seen = [-1]

        def show(f, msg, seen=seen):
            if int(f * 10) != seen[0]:
                seen[0] = int(f * 10)
                print('   ', msg, flush=True)
        download.download_model(RT, mid, show)
    d = models.model_dir(RT, mid)
    f = models.info(mid)['files'][0]
    p = os.path.join(d, f['name'])
    sha = download.sha256_of(p)
    REPORT['sha256_' + mid] = sha
    check('%s downloaded into the runtime: %.0f MB in %.0f s, sha256 %s...' % (mid, os.path.getsize(p) / 1e6,
                                                                             time.time() - t0, sha[:12]),
          models.weights_present(RT, mid) and (not f.get('sha256') or sha == f['sha256']))

# ------------------------------------------------------------------------------------ 2. strict loading
for mid in ('bs_roformer_sw', models.DRUMSEP):
    m = models.info(mid)
    net = nets.build(m['family'], m['config'])
    try:
        nets.load_weights(net, models.checkpoint(RT, mid))
        ok, err = True, ''
    except Exception as e:
        ok, err = False, str(e)[:300]
    n = sum(p.numel() for p in net.parameters())
    REPORT['params_' + mid] = n
    check('%s: every weight of the checkpoint fits the network (strict), %.1f M parameters' % (mid, n / 1e6), ok, err)
    del net

# ------------------------------------------------------------------------------------ 3. SW on an excerpt
mix_x, sr = excerpt(MIX, os.path.join(OUT, 'excerpt_mix.wav'))
ref_x, _ = excerpt(REF_DRUMS, os.path.join(OUT, 'excerpt_ref_drums.wav'))
read = lambda p: audio_io.load(p, tmpdir=OUT)  # noqa: E731
t0 = time.time()
stems, info = separate.run_net(mix_x, os.path.join(OUT, 'sw'), 'bs_roformer_sw', device='mps', site=SITE,
                               torch_home=TH, runtime=RT, song_name='excerpt', read_audio=read,
                               write_wav=audio_io.write_wav)
secs = time.time() - t0
REPORT['sw'] = dict(info, wall=round(secs, 1))
check('SW split %g s of the song on the %s in %.1f s (%.1f s per minute of audio)' % (
    SECS, info['device'], info['seconds'], info['seconds'] / (SECS / 60.0)), info['device'] == 'mps' and
    len(stems) == 6, [r for r, _ in stems])
check('... its six stems add back up to the mix within %.1f dB (residual level)' % info['residual_db'],
      info['residual_db'] < -15.0)
sw = {r: audio_io.load(p)[0].T for r, p in stems}
# the reference at the stems' rate (the models run at 44.1 kHz; the song may be 48 kHz)
ref = separate._read_stereo(os.path.join(OUT, 'excerpt_ref_drums.wav'), 44100, read)
ag = agreement(ref, sw['DRUMS'])
REPORT['sw_drums_vs_reference'] = round(float(ag), 2)
check('... its drums are close to the reference drums stem (%.1f dB)' % ag, ag > 6.0)
# the Apple GPU against the CPU on 6 s
x6 = separate._read_stereo(mix_x, 44100, read)[:, :int(6 * 44100)]
net = separate._load_net('bs_roformer_sw', RT, 'mps')
y_mps = nets.demix(net, x6, models.info('bs_roformer_sw')['chunk'], 2, 'mps')
separate.release()
net = separate._load_net('bs_roformer_sw', RT, 'cpu')
t1 = time.time()
y_cpu = nets.demix(net, x6, models.info('bs_roformer_sw')['chunk'], 2, 'cpu')
cpu_s = time.time() - t1
separate.release()
diff = float(np.abs(y_mps - y_cpu).max())
check('... the Apple GPU gives the CPU\'s stems (largest difference %.2e; the CPU took %.1f s for 6 s)' % (
    diff, cpu_s), diff < 2e-3)

# ------------------------------------------------------------------------------------ 4. DrumSep on the drums
t0 = time.time()
pieces, dinfo = separate.run_drumsep(os.path.join(OUT, 'excerpt_ref_drums.wav'), os.path.join(OUT, 'drumsep'),
                                     device='mps', site=SITE, torch_home=TH, runtime=RT, song_name='excerpt',
                                     read_audio=read, write_wav=audio_io.write_wav)
REPORT['drumsep'] = dinfo
roles = [r for r, _ in pieces]
check('DrumSep split %g s of drums on the %s in %.1f s: %s' % (SECS, dinfo['device'], dinfo['seconds'],
                                                              ', '.join(roles)),
      roles == ['KICK', 'SNARE', 'TOMS', 'HIHAT', 'CYMBALS', 'DRUMREST'])
check('... the six pieces add back up to the drums within %.1f dB (the Rest track holds the difference)' %
      dinfo['residual_db'], dinfo['residual_db'] < -10.0)
P = {r: audio_io.load(p)[0].T for r, p in pieces}
tot = sum(P.values())
ag2 = agreement(ref, tot)
check('... kick + snare + toms + hi-hat + cymbals + rest = the drums stem exactly (%.0f dB)' % ag2, ag2 > 60.0)
en = {r: float(np.mean(v.astype(np.float64) ** 2)) for r, v in P.items()}
etot = sum(en.values()) or 1.0
REPORT['drumsep_energy_share'] = {r: round(v / etot, 3) for r, v in en.items()}


def band_energy(x, lo, hi):
    X = np.abs(np.fft.rfft(x.mean(axis=0)))
    f = np.fft.rfftfreq(x.shape[-1], 1.0 / 44100)
    return float(np.sum(X[(f >= lo) & (f < hi)] ** 2))
low_k = band_energy(P['KICK'], 30, 120) / (band_energy(P['KICK'], 2000, 16000) + 1e-9)
high_h = band_energy(P['HIHAT'], 6000, 16000) / (band_energy(P['HIHAT'], 30, 120) + 1e-9)
check('... the kick is low (30-120 Hz : 2-16 kHz %.1f) and the hi-hat high (6-16 kHz : 30-120 Hz %.1f)' % (
    low_k, high_h), low_k > 1.0 and high_h > 1.0)
print('REPORT', json.dumps(REPORT), flush=True)
print('RESULT pass %d fail %d' % (RES['pass'], RES['fail']), flush=True)
