"""Install Mixxer's stem splitter (PyTorch + Demucs), its neural beat tracker (Beat This!) or one of the optional
analysis models (Basic Pitch, CLAP: sep/extras.py) into Mixxer's own runtime folder.

    <blender python3.13> -s install.py --site DIR --torch-home DIR --status FILE [--models htdemucs,htdemucs_6s]
    <blender python3.13> -s install.py --what beats --site DIR --beats-site DIR --torch-home DIR --status FILE
    <blender python3.13> -s install.py --what pitch|clap --runtime DIR --status FILE [--site DIR]

The optional models each go into their own folder (<runtime>/site_pitch, <runtime>/site_clap) from pinned wheels
only (--only-binary, --no-deps: nothing is compiled, pip never touches the splitter's PyTorch or numpy); CLAP's
weights download into <runtime>/models/clap_larger_general, checked by size and SHA-256 (a stopped download resumes).
The last step loads the model; only then is it marked installed.

Nothing goes into Blender's own Python: packages land in --site (a plain --target folder), model weights in
--torch-home. demucs 4.0.1 pins an old torchaudio, so it is installed with --no-deps after its real runtime deps.

Beat This! (CPJKU, MIT; https://github.com/CPJKU/beat_this) shares PyTorch, torchaudio, einops and tqdm with the stem
splitter (installed into --site first when they are missing). Its own three small packages (beat-this,
rotary-embedding-torch, soxr) go with --no-deps into a separate --beats-site folder, so pip never changes the torch
or numpy the splitter uses and reinstalling the splitter (which replaces --site) leaves them alone. The final0
checkpoint (about 78 MB) downloads into --torch-home like the Demucs weights.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time

DEPS = ['torch', 'torchaudio', 'dora-search', 'einops', 'julius', 'openunmix', 'pyyaml', 'tqdm', 'omegaconf']
BASE = ['torch', 'torchaudio', 'einops', 'tqdm']           # what Beat This! needs from the splitter's runtime
BEATS = ['beat-this==1.1.0', 'rotary-embedding-torch', 'soxr']
BEATS_CKPT = 'final0'


def status(path, stage, progress, message, done=False, error=None):
    if not path:
        print(stage, progress, message, flush=True)
        return
    tmp = path + '.part'
    with open(tmp, 'w') as f:
        json.dump({'stage': stage, 'progress': progress, 'message': message, 'done': done, 'error': error,
                   'time': time.time()}, f)
    os.replace(tmp, path)


def pip(args, st, base, span, log):
    cmd = [sys.executable, '-s', '-m', 'pip', '--disable-pip-version-check', 'install', '--no-warn-script-location',
           '--progress-bar', 'off'] + args
    log.write('$ ' + ' '.join(cmd) + '\n')
    log.flush()
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    seen = 0
    for line in p.stdout:
        log.write(line)
        log.flush()
        m = re.match(r'\s*(Collecting|Downloading|Using cached|Installing collected packages)\s*(.*)', line)
        if m:
            seen += 1
            what = m.group(2).strip()
            what = re.sub(r'https?://\S+/', '', what)[:70]
            status(st, 'install', min(base + span * 0.95, base + span * (1 - 1.0 / (1 + 0.15 * seen))),
                   '%s %s' % (m.group(1), what))
    rc = p.wait()
    if rc != 0:
        raise RuntimeError('pip failed (exit %d), see install.log' % rc)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--site', default='')
    ap.add_argument('--torch-home', default='')
    ap.add_argument('--status', default='')
    ap.add_argument('--models', default='htdemucs')
    ap.add_argument('--what', default='splitter', choices=['splitter', 'beats', 'pitch', 'clap'])
    ap.add_argument('--beats-site', default='')
    ap.add_argument('--runtime', default='')
    a = ap.parse_args()
    site, th, st = a.site, a.torch_home, a.status
    if a.what == 'beats':
        return install_beats(a)
    if a.what in ('pitch', 'clap'):
        return install_extra(a)
    os.makedirs(os.path.dirname(site), exist_ok=True)
    log = open(os.path.join(os.path.dirname(site), 'install.log'), 'a')
    log.write('\n==== %s  python %s\n' % (time.ctime(), sys.version))
    try:
        tmp = site + '.installing'
        if not (os.path.isdir(os.path.join(site, 'torch')) and os.path.isdir(os.path.join(site, 'demucs'))):
            shutil.rmtree(tmp, ignore_errors=True)
            status(st, 'install', 0.02, 'Downloading PyTorch and Demucs (about 300 MB)')
            pip(['--target', tmp] + DEPS, st, 0.02, 0.7, log)
            pip(['--target', tmp, '--no-deps', 'demucs==4.0.1'], st, 0.72, 0.08, log)
            if os.path.isdir(site):
                shutil.rmtree(site)
            os.replace(tmp, site)
        status(st, 'install', 0.82, 'Checking PyTorch')
        chk = subprocess.run([sys.executable, '-B', '-s', '-c',
                              'import sys; sys.path.insert(0, %r); import torch, demucs.pretrained, demucs.apply; '
                              'print(torch.__version__, torch.backends.mps.is_available())' % site],
                             capture_output=True, text=True)
        log.write(chk.stdout + chk.stderr)
        if chk.returncode != 0:
            raise RuntimeError('torch/demucs import failed: ' + (chk.stderr.strip().splitlines() or ['?'])[-1])
        ver = chk.stdout.strip()
        models = [m for m in a.models.split(',') if m]
        for i, m in enumerate(models):
            status(st, 'install', 0.85 + 0.13 * i / len(models), 'Downloading the %s model' % m)
            r = subprocess.run([sys.executable, '-B', '-s', '-c',
                                'import os, sys; sys.path.insert(0, %r); os.environ["TORCH_HOME"] = %r; '
                                'from demucs.pretrained import get_model; get_model(%r); print("ok")' % (site, th, m)],
                               capture_output=True, text=True)
            log.write(r.stdout + r.stderr)
            if r.returncode != 0:
                raise RuntimeError('model download failed: ' + (r.stderr.strip().splitlines() or ['?'])[-1])
        status(st, 'install', 1.0, 'Stem splitter ready (torch %s)' % ver, done=True)
    except Exception as e:
        log.write('ERROR %r\n' % e)
        status(st, 'install', 0.0, str(e), done=True, error=str(e))
        sys.exit(1)


def install_beats(a):
    """Beat This! next to the splitter's PyTorch: base packages into --site when missing, the three small packages
    into --beats-site (--no-deps; soxr only as a ready-made wheel, never compiled here), the final0 checkpoint into
    --torch-home, then a check that it loads."""
    site, bsite, th, st = a.site, a.beats_site, a.torch_home, a.status
    os.makedirs(os.path.dirname(site), exist_ok=True)
    log = open(os.path.join(os.path.dirname(site), 'install.log'), 'a')
    log.write('\n==== %s  Beat This!  python %s\n' % (time.ctime(), sys.version))
    try:
        if not os.path.isdir(os.path.join(site, 'torch')):
            tmp = site + '.installing'
            shutil.rmtree(tmp, ignore_errors=True)
            status(st, 'install', 0.02, 'Downloading PyTorch (about 250 MB)')
            pip(['--target', tmp] + BASE, st, 0.02, 0.6, log)
            if os.path.isdir(site):
                shutil.rmtree(site)
            os.replace(tmp, site)
        tmp = bsite + '.installing'
        shutil.rmtree(tmp, ignore_errors=True)
        status(st, 'install', 0.62, 'Downloading Beat This! (under 1 MB)')
        pip(['--target', tmp, '--no-deps', '--only-binary', 'soxr'] + BEATS, st, 0.62, 0.1, log)
        if os.path.isdir(bsite):
            shutil.rmtree(bsite)
        os.replace(tmp, bsite)
        status(st, 'install', 0.74, 'Downloading the Beat This! model (%s, about 78 MB)' % BEATS_CKPT)
        code = ('import os, sys; sys.path[:0] = [%r, %r]; os.environ["TORCH_HOME"] = %r; import torch; '
                'from beat_this.inference import load_model; load_model(%r, device="cpu"); '
                'print(torch.__version__, torch.backends.mps.is_available())' % (bsite, site, th, BEATS_CKPT))
        r = subprocess.run([sys.executable, '-B', '-s', '-c', code], capture_output=True, text=True)
        log.write(r.stdout + r.stderr)
        if r.returncode != 0:
            raise RuntimeError('Beat This! check failed: ' + (r.stderr.strip().splitlines() or ['?'])[-1])
        ver = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else '?'
        status(st, 'install', 1.0, 'Beat This! ready (torch %s)' % ver, done=True)
    except Exception as e:
        log.write('ERROR %r\n' % e)
        status(st, 'install', 0.0, str(e), done=True, error=str(e))
        sys.exit(1)


def install_extra(a):
    """Basic Pitch or CLAP: pinned wheels into their own site folder, CLAP's weights, then a check that loads the
    model (with the splitter's PyTorch and numpy first on the path) and the marker that says it is installed."""
    import extras
    import download
    key = 'basic_pitch' if a.what == 'pitch' else 'clap'
    m = extras.EXTRAS[key]
    rt, st = a.runtime, a.status
    os.makedirs(rt, exist_ok=True)
    log = open(os.path.join(rt, 'install.log'), 'a')
    log.write('\n==== %s  %s  python %s\n' % (time.ctime(), m['label'], sys.version))
    try:
        base = a.site or os.path.join(rt, 'site')     # the splitter's PyTorch (the app's packed one, or yours)
        if key == 'clap' and not os.path.isdir(os.path.join(base, 'torch')):
            raise RuntimeError('CLAP runs on the stem splitter\'s PyTorch: install the stem splitter first')
        site = extras.site_dir(rt, key)
        tmp = site + '.installing'
        shutil.rmtree(tmp, ignore_errors=True)
        status(st, 'install', 0.02, 'Downloading %s (about %d MB)' % (m['short'], 22 if key != 'clap' else 60))
        span = 0.5 if key == 'clap' else 0.8
        pip(['--target', tmp, '--no-deps', '--only-binary', ':all:'] + m['packages'], st, 0.02, span, log)
        if os.path.isdir(site):
            shutil.rmtree(site)
        os.replace(tmp, site)
        if key == 'clap':
            d = extras.model_path(rt, key)
            files = m['files']
            total = float(sum(f['size'] for f in files))
            done = [0.0]
            for f in files:
                def prog(have, tot, f=f):
                    status(st, 'install', 0.55 + 0.35 * (done[0] + have) / total,
                           'Downloading CLAP\'s weights: %d of %d MB' % ((done[0] + have) / 1e6, total / 1e6))
                dest = os.path.join(d, f['name'])
                if not (os.path.exists(dest) and os.path.getsize(dest) == f['size']):    # (there from before)
                    download.fetch(f['url'], dest, size=f['size'], sha256=f.get('sha256'), progress=prog)
                done[0] += f['size']
        status(st, 'install', 0.92, 'Checking %s' % m['short'])
        if key == 'clap':
            code = ('import sys; sys.path[:0] = [%r, %r]; import torch; '
                    'from transformers import ClapModel, ClapProcessor; '
                    'm = ClapModel.from_pretrained(%r).eval(); p = ClapProcessor.from_pretrained(%r); '
                    'import transformers; '
                    'e = m.get_text_features(**p.tokenizer(["a test"], return_tensors="pt", padding=True)); '
                    'e = getattr(e, "pooler_output", e); '
                    'print(transformers.__version__, torch.__version__, tuple(e.shape))'
                    % (base, site, extras.model_path(rt, key), extras.model_path(rt, key)))
        else:
            code = ('import sys; sys.path[:0] = [%r]; import numpy as np, onnxruntime as ort; '
                    's = ort.InferenceSession(%r, providers=["CPUExecutionProvider"]); '
                    'o = s.run(None, {s.get_inputs()[0].name: np.zeros((1, 43844, 1), np.float32)}); '
                    'print(ort.__version__, [x.shape for x in o])' % (site, extras.model_path(rt, key)))
        r = subprocess.run([sys.executable, '-B', '-s', '-E', '-c', code], capture_output=True, text=True)
        log.write(r.stdout + r.stderr)
        if r.returncode != 0:
            raise RuntimeError('%s check failed: ' % m['short'] + (r.stderr.strip().splitlines() or ['?'])[-1])
        ver = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else '?'
        extras.write_marker(rt, key, {'check': ver, 'time': time.time()})
        status(st, 'install', 1.0, '%s ready (%s)' % (m['short'], ver), done=True)
    except Exception as e:
        log.write('ERROR %r\n' % e)
        status(st, 'install', 0.0, str(e), done=True, error=str(e))
        sys.exit(1)


if __name__ == '__main__':
    main()
