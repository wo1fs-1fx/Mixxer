"""Stem separation on the Apple GPU (MPS), falling back to the CPU.

Runs inside Mixxer's job process (Blender's bundled Python 3.13) with torch + demucs installed in Mixxer's own
runtime folder (see install.py). Models (sep/models.py has the list):
  htdemucs        Demucs, 4 stems (drums, bass, vocals, other) - fast, the default
  htdemucs_ft     Demucs, 4 stems, fine-tuned bag of 4 models - ~4x slower
  htdemucs_6s     Demucs, 6 stems (adds guitar and piano)
  bs_roformer_sw  BS-RoFormer SW, 6 stems (sep/nets.py), weights downloaded on demand into <runtime>/models
  mdx23c_drumsep  MDX23C DrumSep on a drums stem: kick, snare, toms, hi-hat, cymbals (ride + crash) and the rest
Demucs weights download once from Meta's public server into <runtime>/torch_home.
"""
import os
import sys
import time
import types

import numpy as np

MODELS = {
    'htdemucs': ('Fast - 4 stems', 'drums, bass, vocals, other'),
    'htdemucs_ft': ('Best - 4 stems', 'fine-tuned, about 4x slower'),
    'htdemucs_6s': ('6 stems (like Logic)', 'adds guitar and piano'),
}
ROLE_OF = {'drums': 'DRUMS', 'bass': 'BASS', 'vocals': 'VOCALS', 'other': 'OTHER', 'guitar': 'GUITAR',
           'piano': 'KEYS'}
FILE_LABEL = {'drums': 'Drums', 'bass': 'Bass', 'vocals': 'Vocals', 'other': 'Other', 'guitar': 'Guitar',
              'piano': 'Piano'}


def available(site):
    return bool(site) and os.path.isdir(os.path.join(site, 'torch')) and os.path.isdir(os.path.join(site, 'demucs'))


def _setup(site, torch_home):
    if site and site not in sys.path:
        sys.path.insert(0, site)
    if torch_home:
        os.makedirs(torch_home, exist_ok=True)
        os.environ['TORCH_HOME'] = torch_home
    os.environ.setdefault('PYTORCH_ENABLE_MPS_FALLBACK', '1')
    os.environ.setdefault('OMP_NUM_THREADS', str(max(1, (os.cpu_count() or 4) - 2)))


class _Progress:
    """Stands in for tqdm inside demucs.apply: counts processed chunks across bag members and shifts."""
    passes = 0
    total = 1
    cb = None

    def __init__(self, iterable, *a, **k):
        self.items = list(iterable)
        _Progress.passes += 1
        self.p = _Progress.passes

    def __iter__(self):
        n = max(1, len(self.items))
        for i, x in enumerate(self.items):
            if _Progress.cb:
                _Progress.cb(min(1.0, (self.p - 1 + i / n) / _Progress.total))
            yield x
        if _Progress.cb:
            _Progress.cb(min(1.0, self.p / _Progress.total))


def load_model(name, site, torch_home):
    _setup(site, torch_home)
    from demucs.pretrained import get_model
    m = get_model(name)
    m.eval()
    return m


def run(mix_path, out_dir, model='htdemucs', device='auto', site=None, torch_home=None, progress=None,
        song_name=None, shifts=1, overlap=0.25, read_audio=None, write_wav=None):
    """Separate mix_path -> [(role, path)] written as 16-bit WAVs '<song>_<Stem>.wav' in out_dir."""
    _setup(site, torch_home)
    import torch
    import demucs.apply as dapply

    def say(f, msg):
        if progress:
            progress(f, msg)

    say(0.0, 'Loading the %s model' % model)
    m = load_model(model, site, torch_home)
    sr_m = m.samplerate
    x, sr = read_audio(mix_path)
    if x.ndim == 1:
        x = x[:, None]
    if x.shape[1] == 1:
        x = np.repeat(x, 2, axis=1)
    x = x[:, :2]
    if sr != sr_m:
        import julius
        t = torch.from_numpy(np.ascontiguousarray(x.T))
        t = julius.resample_frac(t, sr, sr_m)
        x = t.numpy().T
    wav = torch.from_numpy(np.ascontiguousarray(x.T.astype(np.float32)))
    ref = wav.mean(0)
    mu, sd = ref.mean(), ref.std() + 1e-8
    wav = (wav - mu) / sd

    if device == 'auto':
        device = 'mps' if getattr(torch.backends, 'mps', None) and torch.backends.mps.is_available() else 'cpu'
    n_models = len(getattr(m, 'models', [m]))
    _Progress.passes = 0
    _Progress.total = n_models * max(1, shifts)
    t0 = time.time()

    def cb(f):
        el = time.time() - t0
        eta = el / f * (1 - f) if f > 0.02 else None
        say(0.05 + 0.9 * f, 'Splitting stems on the %s %d%%%s' % (
            'Apple GPU' if device == 'mps' else 'CPU', int(100 * f), '' if eta is None else ', about %d s left' % eta))
    _Progress.cb = cb
    dapply.tqdm = types.SimpleNamespace(tqdm=_Progress)
    used = device
    try:
        with torch.no_grad():
            out = dapply.apply_model(m, wav[None], device=device, shifts=shifts, split=True, overlap=overlap,
                                     progress=True, num_workers=0)[0]
    except Exception as e:  # MPS op gaps / memory: retry on the CPU
        if device == 'cpu':
            raise
        say(0.05, 'Apple GPU failed (%s), splitting on the CPU' % str(e).splitlines()[0][:80])
        used = 'cpu'
        _Progress.passes = 0
        with torch.no_grad():
            out = dapply.apply_model(m, wav[None], device='cpu', shifts=shifts, split=True, overlap=overlap,
                                     progress=True, num_workers=0)[0]
    out = out * sd + mu
    try:
        resid = residual_db(np.ascontiguousarray(x.T), out.cpu().numpy())
    except Exception:
        resid = None
    os.makedirs(out_dir, exist_ok=True)
    song = song_name or os.path.splitext(os.path.basename(mix_path))[0]
    res = []
    for name, src in zip(m.sources, out):
        a = src.cpu().numpy().T
        p = os.path.join(out_dir, '%s_%s.wav' % (song, FILE_LABEL.get(name, name.title())))
        write_wav(p, a, sr_m, 16)
        res.append((ROLE_OF.get(name, 'OTHER'), p))
    say(1.0, 'Stems ready (%s, %.0f s)' % ('Apple GPU' if used == 'mps' else 'CPU', time.time() - t0))
    return res, {'model': model, 'device': used, 'seconds': round(time.time() - t0, 1), 'samplerate': sr_m,
                 'residual_db': resid}


# ====================================================================================== the other networks
_NET = {}


def _stem_wav(path, a, sr, write_wav):
    """16-bit like Demucs' stems, or 32-bit float when the stem goes over full scale (a mask can add a little)."""
    peak = float(np.abs(a).max()) if a.size else 0.0
    return write_wav(path, a, sr, 16 if peak <= 1.0 else 32)


def _load_net(model, runtime, device):
    import torch
    from mixxer.sep import models, nets
    key = (model, device)
    if _NET.get('key') == key:
        return _NET['net']
    _NET.clear()
    m = models.info(model)
    if not models.weights_present(runtime, model):
        raise RuntimeError('%s is not downloaded yet' % m['label'])
    net = nets.build(m['family'], m['config'])
    nets.load_weights(net, models.checkpoint(runtime, model))
    net.eval()
    net.to(device)
    if device == 'mps':
        torch.mps.empty_cache()
    _NET.update(key=key, net=net)
    return net


def release():
    """Free the loaded network (before another model runs in the same job)."""
    _NET.clear()
    try:
        import torch
        if torch.backends.mps.is_available():
            torch.mps.empty_cache()
    except Exception:
        pass


def _read_stereo(path, sr_m, read_audio):
    x, sr = read_audio(path)
    if x.ndim == 1:
        x = x[:, None]
    if x.shape[1] == 1:
        x = np.repeat(x, 2, axis=1)
    x = x[:, :2]
    if sr != sr_m:
        try:
            import torch
            import julius
            t = julius.resample_frac(torch.from_numpy(np.ascontiguousarray(x.T)), sr, sr_m)
            x = t.numpy().T
        except ImportError:                 # (no splitter installed: a plain linear resample)
            n = int(round(len(x) * sr_m / float(sr)))
            t_new, t_old = np.arange(n) / float(sr_m), np.arange(len(x)) / float(sr)
            x = np.stack([np.interp(t_new, t_old, x[:, c]) for c in range(2)], axis=1)
    return np.ascontiguousarray(x.T.astype(np.float32))                     # (2, n)


def run_net(mix_path, out_dir, model, device='auto', site=None, torch_home=None, runtime=None, progress=None,
            song_name=None, read_audio=None, write_wav=None):
    """A non-Demucs splitting model (BS-RoFormer SW) on mix_path -> ([(role, path)], info) with '<song>_<Stem>.wav'
    files in out_dir, like run()."""
    _setup(site, torch_home)
    import torch
    from mixxer.sep import models, nets
    m = models.info(model)

    def say(f, msg):
        if progress:
            progress(f, msg)
    if device == 'auto':
        device = 'mps' if getattr(torch.backends, 'mps', None) and torch.backends.mps.is_available() else 'cpu'
    say(0.0, 'Loading %s' % m['label'])
    x = _read_stereo(mix_path, m['samplerate'], read_audio)
    t0 = time.time()
    load = {'s': 0.0}

    def go(dev):
        tl = time.time()
        net = _load_net(model, runtime, dev)
        load['s'] += time.time() - tl

        def cb(f):
            el = time.time() - t0
            eta = el / f * (1 - f) if f > 0.03 else None
            say(0.05 + 0.9 * f, 'Splitting stems with %s on the %s %d%%%s' % (
                m['short'], 'Apple GPU' if dev == 'mps' else 'CPU', int(100 * f),
                '' if eta is None else ', about %d s left' % eta))
        return nets.demix(net, x, m['chunk'], m['overlap'], dev, progress=cb)
    used = device
    try:
        out = go(device)
    except Exception as e:
        if device == 'cpu':
            raise
        say(0.05, 'Apple GPU failed (%s), splitting on the CPU' % str(e).splitlines()[0][:80])
        release()
        used = 'cpu'
        out = go('cpu')
    os.makedirs(out_dir, exist_ok=True)
    song = song_name or os.path.splitext(os.path.basename(mix_path))[0]
    res = []
    for name, src in zip(m['stems'], out):
        p = os.path.join(out_dir, '%s_%s.wav' % (song, models.FILE_LABEL.get(name, name.title())))
        _stem_wav(p, src.T, m['samplerate'], write_wav)
        res.append((models.ROLE_OF.get(name, 'OTHER'), p))
    secs = round(time.time() - t0, 1)
    resid = residual_db(x, out)
    if runtime:
        models.record_speed(runtime, model, secs - load['s'], x.shape[1] / float(m['samplerate']), used,
                            load_s=load['s'])
    say(1.0, 'Stems ready (%s, %.0f s)' % ('Apple GPU' if used == 'mps' else 'CPU', secs))
    return res, {'model': model, 'device': used, 'seconds': secs, 'samplerate': m['samplerate'],
                 'residual_db': resid}


def residual_db(mix, stems):
    """How closely the stems add back up to the mix: the level of mix - sum(stems) against the mix, in dB (-60 dB:
    they sum to the mix almost exactly; -10 dB: a lot is missing or added). mix (2, n), stems (k, 2, n)."""
    s = np.sum(np.asarray(stems, dtype=np.float64), axis=0)
    n = min(s.shape[-1], mix.shape[-1])
    r = np.asarray(mix[..., :n], dtype=np.float64) - s[..., :n]
    e_mix = float(np.mean(np.square(np.asarray(mix[..., :n], dtype=np.float64)))) + 1e-20
    e_res = float(np.mean(np.square(r))) + 1e-20
    return round(10.0 * np.log10(e_res / e_mix), 1)


def run_drumsep(drums_path, out_dir, device='auto', site=None, torch_home=None, runtime=None, progress=None,
                song_name=None, read_audio=None, write_wav=None, model='mdx23c_drumsep'):
    """DrumSep on a drums stem -> ([(role, path)], info): Kick, Snare, Toms, HiHat, Cymbals (ride + crash) and
    DrumsRest (the drums minus all six, so the pieces add up to the drums stem exactly); Ride and Crash are kept
    beside them as files."""
    _setup(site, torch_home)
    import torch
    from mixxer.sep import models, nets
    m = models.info(model)

    def say(f, msg):
        if progress:
            progress(f, msg)
    if device == 'auto':
        device = 'mps' if getattr(torch.backends, 'mps', None) and torch.backends.mps.is_available() else 'cpu'
    say(0.0, 'Loading %s' % m['label'])
    x = _read_stereo(drums_path, m['samplerate'], read_audio)
    t0 = time.time()
    load = {'s': 0.0}

    def go(dev):
        tl = time.time()
        net = _load_net(model, runtime, dev)
        load['s'] += time.time() - tl

        def cb(f):
            el = time.time() - t0
            eta = el / f * (1 - f) if f > 0.03 else None
            say(0.05 + 0.9 * f, 'Splitting the drums on the %s %d%%%s' % (
                'Apple GPU' if dev == 'mps' else 'CPU', int(100 * f),
                '' if eta is None else ', about %d s left' % eta))
        return nets.demix(net, x, m['chunk'], m['overlap'], dev, progress=cb)
    used = device
    try:
        out = go(device)
    except Exception as e:
        if device == 'cpu':
            raise
        say(0.05, 'Apple GPU failed (%s), splitting on the CPU' % str(e).splitlines()[0][:80])
        release()
        used = 'cpu'
        out = go('cpu')
    parts = dict(zip(m['stems'], out))
    parts['cymbals'] = parts['ride'] + parts['crash']
    resid = residual_db(x, out)
    n = min(x.shape[-1], out.shape[-1])
    parts['rest'] = x[:, :n] - np.sum(out[..., :n], axis=0)
    os.makedirs(out_dir, exist_ok=True)
    song = song_name or os.path.splitext(os.path.basename(drums_path))[0]
    res, files = [], {}
    for name in ('kick', 'snare', 'toms', 'hh', 'cymbals', 'rest', 'ride', 'crash'):
        p = os.path.join(out_dir, '%s_%s.wav' % (song, models.FILE_LABEL[name]))
        _stem_wav(p, parts[name].T, m['samplerate'], write_wav)
        files[name] = p
        if name not in ('ride', 'crash'):
            res.append((models.ROLE_OF[name], p))
    secs = round(time.time() - t0, 1)
    if runtime:
        models.record_speed(runtime, model, secs - load['s'], x.shape[1] / float(m['samplerate']), used,
                            load_s=load['s'])
    say(1.0, 'Drum pieces ready (%s, %.0f s)' % ('Apple GPU' if used == 'mps' else 'CPU', secs))
    return res, {'model': model, 'device': used, 'seconds': secs, 'samplerate': m['samplerate'],
                 'residual_db': resid, 'files': files}
