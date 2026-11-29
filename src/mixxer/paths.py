"""Where Mixxer keeps things.

  Mixxer.app/Contents/Resources/mixxer_runtime/            the stem splitter and the beat tracker, packed into the
      site, site_beats, torch_home                         app (build/build_app.py): a copy of the three folders
                                                           below, so the app works on any Mac with nothing to
                                                           install; never written to (your installs and downloads
                                                           go into your runtime folder, and win when both exist)
  ~/Library/Application Support/Mixxer/runtime/site        PyTorch + Demucs (the stem splitter), installed once
  ~/Library/Application Support/Mixxer/runtime/site_beats  Beat This! (the neural beat tracker), uses site's PyTorch
  ~/Library/Application Support/Mixxer/runtime/torch_home  Demucs model weights and the Beat This! checkpoint (the
                                                           app's own weights show up here as links: link_bundled)
  ~/Library/Application Support/Mixxer/runtime/models      other splitting models' weights (downloaded on demand)
  ~/Library/Application Support/Mixxer/runtime/site_pitch  Basic Pitch + ONNX Runtime (bass notes), optional
  ~/Library/Application Support/Mixxer/runtime/site_clap   Hugging Face Transformers for CLAP (Suggest Look), optional
  ~/Library/Application Support/Mixxer/look_prompts.json   Suggest Look's prompts (edit them freely)
  ~/Library/Application Support/Mixxer/favourite_shots.json   your starred camera shots
  ~/Library/Application Support/Mixxer/tempo_check/        the Tempo Check's last report (json + csv)
  ~/Music/Mixxer/<song>/                                   stems, analysis.json, arrays.npz per song (a cache)
"""
import hashlib
import os
import re
import sys

PKG_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_DIR = os.path.dirname(PKG_DIR)          # folder that contains the `mixxer` package
APP_SUPPORT = os.path.expanduser('~/Library/Application Support/Mixxer')
RUNTIME = os.path.join(APP_SUPPORT, 'runtime')        # yours (writable): installs and downloads go here
USER_SITE = os.path.join(RUNTIME, 'site')
USER_TORCH_HOME = os.path.join(RUNTIME, 'torch_home')
USER_SITE_BEATS = os.path.join(RUNTIME, 'site_beats')
MODELS_DIR = os.path.join(RUNTIME, 'models')


def _bundled_runtime():
    """The runtime packed into Mixxer.app (Contents/Resources/mixxer_runtime), or None (the source tree, a plain
    Blender). MX_BUNDLED_RUNTIME points tests elsewhere ('' = none)."""
    env = os.environ.get('MX_BUNDLED_RUNTIME')
    if env is not None:
        return env if env and os.path.isdir(env) else None
    d = PKG_DIR
    for _ in range(12):
        up = os.path.dirname(d)
        if up == d:
            break
        d = up
        if os.path.basename(d) == 'Contents':
            p = os.path.join(d, 'Resources', 'mixxer_runtime')
            return p if os.path.isdir(p) else None
    return None


def _has(site, *pkgs):
    return bool(site) and all(os.path.isdir(os.path.join(site, p)) for p in pkgs)


def _pick(user, bundled, *pkgs):
    """Your own install when it is there, else the app's copy when that has it, else yours (where an install goes)."""
    if _has(user, *pkgs) or not _has(bundled, *pkgs):
        return user
    return bundled


BUNDLED = _bundled_runtime()
BUNDLED_SITE = os.path.join(BUNDLED, 'site') if BUNDLED else None
BUNDLED_SITE_BEATS = os.path.join(BUNDLED, 'site_beats') if BUNDLED else None
BUNDLED_TORCH_HOME = os.path.join(BUNDLED, 'torch_home') if BUNDLED else None
SITE = _pick(USER_SITE, BUNDLED_SITE, 'torch', 'demucs')            # what the jobs run with
SITE_BEATS = _pick(USER_SITE_BEATS, BUNDLED_SITE_BEATS, 'beat_this')
TORCH_HOME = USER_TORCH_HOME        # always yours: the app's weights are linked in (link_bundled), downloads land here


def link_bundled():
    """Make the app's packed model weights show up in your torch_home, as symbolic links (nothing is copied and the
    app is never written to): Demucs and Beat This! look for their weights there, and whatever else they download
    lands next to them in your runtime folder. A link left by a copy of the app that moved is pointed at this one;
    your own files are never touched. Returns the number of links made."""
    src = BUNDLED_TORCH_HOME
    if not src or not os.path.isdir(src):
        return 0
    made = 0
    for root, _, files in os.walk(src):
        dst_dir = os.path.normpath(os.path.join(USER_TORCH_HOME, os.path.relpath(root, src)))
        for f in files:
            s, t = os.path.join(root, f), os.path.join(dst_dir, f)
            try:
                if os.path.islink(t):
                    if os.readlink(t) == s:
                        continue
                    os.remove(t)                      # an older copy of the app (moved, renamed or replaced)
                elif os.path.exists(t):
                    continue                          # your own download
                os.makedirs(dst_dir, exist_ok=True)
                os.symlink(s, t)
                made += 1
            except OSError as e:
                print('Mixxer: could not link %s: %s' % (f, e))
    return made


def py_cmd(script, *args):
    """A background job on Blender's Python: -B writes no .pyc anywhere (the app's own files stay as signed), -s -E
    keep your own Python settings and packages out."""
    return [python_exe(), '-B', '-s', '-E', script] + [str(a) for a in args]
INSTALL_STATUS = os.path.join(RUNTIME, 'install_status.json')
BEATS_STATUS = os.path.join(RUNTIME, 'install_beats_status.json')
BEATS_CKPT = 'final0'
DEFAULT_CACHE = os.path.expanduser('~/Music/Mixxer')
PIPELINE = os.path.join(PKG_DIR, 'engine', 'pipeline.py')
NOTESJOB = os.path.join(PKG_DIR, 'engine', 'notesjob.py')
CLAPJOB = os.path.join(PKG_DIR, 'engine', 'clapjob.py')
TEMPOCHECK = os.path.join(PKG_DIR, 'engine', 'tempocheck.py')
PROMPTS = os.path.join(APP_SUPPORT, 'look_prompts.json')           # Suggest Look's prompts (yours to edit)


def tempo_check_dir():
    """Where the Tempo Check writes its report (tempo_check.json, .csv): Mixxer's Application Support folder (tests
    point MX_TEMPOCHECK_DIR elsewhere)."""
    return os.environ.get('MX_TEMPOCHECK_DIR') or os.path.join(APP_SUPPORT, 'tempo_check')
INSTALLER = os.path.join(PKG_DIR, 'sep', 'install.py')
DOWNLOADER = os.path.join(PKG_DIR, 'sep', 'download.py')


def python_exe():
    """Blender's bundled Python (has numpy). sys.executable is that binary in Blender 2.92+."""
    exe = sys.executable
    if exe and os.path.basename(exe).startswith('python') and os.path.exists(exe):
        return exe
    import bpy
    base = os.path.join(os.path.dirname(bpy.app.binary_path), '..', 'Resources')
    for root, _, files in os.walk(base):
        for f in files:
            if re.match(r'python3\.\d+$', f):
                return os.path.join(root, f)
    return exe


def splitter_installed():
    return _has(SITE, 'torch', 'demucs')


def splitter_bundled():
    """The stem splitter Mixxer runs with is the one packed into the app (nothing was installed on this Mac)."""
    return bool(BUNDLED_SITE) and os.path.normpath(SITE) == os.path.normpath(BUNDLED_SITE)


def beats_bundled():
    """Beat This! runs from the app's packed copy."""
    return bool(BUNDLED_SITE_BEATS) and os.path.normpath(SITE_BEATS) == os.path.normpath(BUNDLED_SITE_BEATS)


def _ckpt_dirs():
    """Where the weights are: your torch_home, then the app's (before link_bundled has linked them in)."""
    return [os.path.join(d, 'hub', 'checkpoints') for d in (TORCH_HOME, BUNDLED_TORCH_HOME) if d]


def _ckpt_names():
    have = set()
    for d in _ckpt_dirs():
        try:
            have |= set(f for f in os.listdir(d) if os.path.exists(os.path.join(d, f)))   # (no dangling links)
        except OSError:
            pass
    return have


def beats_checkpoint():
    """The Beat This! checkpoint torch.hub saved ('beat_this-final0.ckpt'), or None."""
    for d in _ckpt_dirs():
        try:
            hits = sorted(f for f in os.listdir(d) if f.endswith(BEATS_CKPT + '.ckpt')
                          and os.path.exists(os.path.join(d, f)))
        except OSError:
            continue
        if hits:
            return os.path.join(d, hits[0])
    return None


def beat_this_installed():
    """Beat This! is ready: its packages, the shared PyTorch and the final0 checkpoint."""
    return _has(SITE_BEATS, 'beat_this') and _has(SITE, 'torch') and beats_checkpoint() is not None


def models_present():
    have = _ckpt_names()
    sig = {'htdemucs': ['955717e8-8726e21a.th'], 'htdemucs_6s': ['5c90dfd2-34c22ccb.th'],
           'htdemucs_ft': ['f7e0c4bc-ba3fe64a.th', 'd12395a8-e57c48e6.th', '92cfc3b6-ef3bcb9c.th',
                           '04573f0d-f3cf25b2.th']}
    return {m: all(f in have for f in fs) for m, fs in sig.items()}


def slug(name):
    s = re.sub(r'[^A-Za-z0-9 _\-\.\(\)]+', '', name).strip()
    return (s or 'song')[:60]


def song_dir(cache_root, paths, extra=''):
    """Cache folder for a set of input files: '<song name> <hash of paths+sizes+mtimes>'."""
    h = hashlib.sha1()
    for p in sorted(paths):
        try:
            st = os.stat(p)
            h.update(('%s|%d|%d' % (os.path.abspath(p), st.st_size, int(st.st_mtime))).encode())
        except OSError:
            h.update(p.encode())
    h.update(extra.encode())
    base = os.path.splitext(os.path.basename(sorted(paths, key=len)[0]))[0]
    return os.path.join(cache_root or DEFAULT_CACHE, '%s %s' % (slug(base), h.hexdigest()[:8])), h.hexdigest()
