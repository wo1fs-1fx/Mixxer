"""Beat This! (CPJKU, MIT; https://github.com/CPJKU/beat_this), Mixxer's second, neural beat and downbeat tracker.

Runs inside Mixxer's analysis job (Blender's bundled Python 3.13) with Beat This!'s own packages in
<runtime>/site_beats and the PyTorch the stem splitter installed in <runtime>/site (see install.py). The final0
checkpoint (about 78 MB) lives in <runtime>/torch_home like the Demucs weights.

Mixxer gives it decoded samples (MP3 / M4A went through afconvert to a WAV first, like the rest of the analysis), so
Beat This! never reads audio files itself. It returns its raw beat and downbeat logits at 50 frames per second; the
peaks are picked by engine/tempomap.py (the same 'minimal' post-processing, placed between frames), so cached
logits can be read again without PyTorch.

Device: the Apple GPU (MPS) when it gives the same beats as the CPU (tests/test_beatthis.py checks this), else the
CPU; a failure on the GPU falls back to the CPU.
"""
import glob
import os
import sys
import time

import numpy as np

CKPT = 'final0'
VERSION = 'beat_this-1.1.0/final0'


def checkpoint(torch_home):
    hits = sorted(glob.glob(os.path.join(torch_home or '', 'hub', 'checkpoints', '*%s.ckpt' % CKPT)))
    return hits[0] if hits else None


def available(site, beats_site, torch_home):
    return bool(site and beats_site and os.path.isdir(os.path.join(site, 'torch')) and
                os.path.isdir(os.path.join(beats_site, 'beat_this')) and checkpoint(torch_home))


def _setup(site, beats_site, torch_home):
    for p in (site, beats_site):          # beats_site ends up first
        if p and p not in sys.path:
            sys.path.insert(0, p)
    if torch_home:
        os.environ['TORCH_HOME'] = torch_home
    os.environ.setdefault('PYTORCH_ENABLE_MPS_FALLBACK', '1')


_MODELS = {}


def _model(device, site, beats_site, torch_home):
    _setup(site, beats_site, torch_home)
    if device not in _MODELS:
        from beat_this.inference import Audio2Frames
        _MODELS[device] = Audio2Frames(checkpoint_path=CKPT, device=device, float16=False)
    return _MODELS[device]


def pick_device(device='auto'):
    import torch
    if device == 'auto':
        return 'mps' if getattr(torch.backends, 'mps', None) and torch.backends.mps.is_available() else 'cpu'
    return device


def logits(x, sr, device='auto', site=None, beats_site=None, torch_home=None):
    """Samples (mono or [n, channels]) -> (beat logits, downbeat logits) at 50 fps (float32 numpy), the device
    used, seconds."""
    _setup(site, beats_site, torch_home)
    import torch
    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 2:
        x = x.mean(axis=1)
    dev = pick_device(device)
    t0 = time.time()
    try:
        a2f = _model(dev, site, beats_site, torch_home)
        with torch.no_grad():
            b, d = a2f(x, int(sr))
    except Exception as e:                 # MPS op gaps / memory: the CPU
        if dev == 'cpu':
            raise
        print('Beat This! on the %s failed (%s): using the CPU' % (dev, str(e).splitlines()[0][:120]), flush=True)
        dev = 'cpu'
        a2f = _model(dev, site, beats_site, torch_home)
        with torch.no_grad():
            b, d = a2f(x, int(sr))
    b = b.detach().float().cpu().numpy().astype(np.float32)
    d = d.detach().float().cpu().numpy().astype(np.float32)
    return b, d, dev, round(time.time() - t0, 2)


def fingerprint(paths):
    """Identity of the audio a result came from: file paths, sizes, modification times + the model."""
    import hashlib
    h = hashlib.sha1(VERSION.encode())
    for p in sorted(paths):
        try:
            st = os.stat(p)
            h.update(('%s|%d|%d' % (os.path.abspath(p), st.st_size, int(st.st_mtime))).encode())
        except OSError:
            h.update(str(p).encode())
    return h.hexdigest()[:16]
