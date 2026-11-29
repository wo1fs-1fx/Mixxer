"""Stem sets: the stems a song can use, cached per splitting model, plus sets assembled stem by stem, the drum pieces
DrumSep makes from a set's drums, and how closely a set adds back up to the mix. Pure Python + numpy (runs in the
job process and in the add-on).

In the song's folder (~/Music/Mixxer/<song> <id>/):
  stems/<model>/<song>_<Stem>.wav       one model's split (Demucs wrote these before; the layout is unchanged)
  stems/stems_<set id>.json             a set's listing: {'stems': [[role, path]], 'info': {...}}
  stems/custom_<hash>/                  a set assembled stem by stem (copies of the chosen models' stems, and
                                        'the rest of the mix' as Other)
  stems/drumsep_<hash>/                 DrumSep's pieces of one drums stem (keyed by the drums audio itself, so the
                                        same drums from two sets split once): drumsep.json + the pieces
  analyses/<hash>/                      a finished analysis (analysis.json, arrays.npz, cache_key.txt) per set of
                                        settings, so switching back to a set is instant

A set id is a model id ('htdemucs', 'htdemucs_6s', 'htdemucs_ft', 'bs_roformer_sw') or 'custom_<hash of the picks>'.
Picks map a stem ('drums', 'bass', 'vocals', 'guitar', 'piano', 'other') to the model it comes from; 'other' may be
'rest' (the mix minus every other chosen stem, so the set adds up to the song exactly), and guitar / piano may be
missing (their sound stays in Other).
"""
import hashlib
import json
import os
import shutil

import numpy as np

ROLE_OF = {'drums': 'DRUMS', 'bass': 'BASS', 'vocals': 'VOCALS', 'other': 'OTHER', 'guitar': 'GUITAR',
           'piano': 'KEYS'}
STEM_OF = {v: k for k, v in ROLE_OF.items()}
LABEL = {'drums': 'Drums', 'bass': 'Bass', 'vocals': 'Vocals', 'other': 'Other', 'guitar': 'Guitar', 'piano': 'Piano'}
DRUM_ROLES = ('KICK', 'SNARE', 'TOMS', 'HIHAT', 'CYMBALS', 'DRUMREST')
PICK_ORDER = ('drums', 'bass', 'vocals', 'guitar', 'piano', 'other')
KEEP_ANALYSES = 8


# ------------------------------------------------------------------------------------ ids and listings
def custom_id(picks):
    norm = {k: picks[k] for k in PICK_ORDER if picks.get(k)}
    return 'custom_' + hashlib.sha1(json.dumps(norm, sort_keys=True).encode()).hexdigest()[:8]


def stem_dir(song_dir):
    return os.path.join(song_dir, 'stems')


def listing_path(song_dir, set_id):
    return os.path.join(stem_dir(song_dir), 'stems_%s.json' % set_id)


def read_listing(song_dir, set_id):
    """{'stems': [(role, path)], 'info': {...}} when every file of the set is there, else None."""
    p = listing_path(song_dir, set_id)
    try:
        with open(p) as f:
            d = json.load(f)
        stems = [tuple(x) for x in d['stems']]
        if stems and all(os.path.exists(path) for _, path in stems):
            return {'stems': stems, 'info': dict(d.get('info') or {})}
    except Exception:
        pass
    return None


def write_listing(song_dir, set_id, stems, info):
    os.makedirs(stem_dir(song_dir), exist_ok=True)
    p = listing_path(song_dir, set_id)
    tmp = p + '.part'
    with open(tmp, 'w') as f:
        json.dump({'stems': [list(x) for x in stems], 'info': info}, f, indent=1)
    os.replace(tmp, p)
    return p


def sets(song_dir):
    """Every complete set of the song: [{'id', 'stems', 'info'}], models in the picker's order, then custom sets."""
    out = []
    d = stem_dir(song_dir)
    try:
        names = sorted(os.listdir(d))
    except OSError:
        return out
    order = {m: i for i, m in enumerate(['htdemucs', 'htdemucs_6s', 'htdemucs_ft', 'bs_roformer_sw'])}
    for n in names:
        if not (n.startswith('stems_') and n.endswith('.json')):
            continue
        sid = n[len('stems_'):-len('.json')]
        lst = read_listing(song_dir, sid)
        if lst:
            out.append(dict(lst, id=sid))
    out.sort(key=lambda s: (order.get(s['id'], 99), s['id']))
    return out


# ------------------------------------------------------------------------------------ assembling a set
def needed_models(picks):
    """The splitting models a set of picks needs (in order)."""
    seen = []
    for k in PICK_ORDER:
        m = picks.get(k)
        if m and m != 'rest' and m not in seen:
            seen.append(m)
    return seen


def _link_or_copy(src, dst):
    if os.path.exists(dst):
        os.remove(dst)
    try:
        os.link(src, dst)                     # same disk: no copy
    except OSError:
        shutil.copy2(src, dst)


def assemble(song_dir, picks, model_sets, mix, sr, song_name, write_wav, read_audio):
    """A set from picks: each stem from its model's set (model_sets: {model: [(role, path)]}); 'other' = 'rest' is
    the mix minus every chosen stem. mix: (n, 2) float at sr. -> (set id, [(role, path)], info)."""
    sid = custom_id(picks)
    out_dir = os.path.join(stem_dir(song_dir), sid)
    os.makedirs(out_dir, exist_ok=True)
    stems, used = [], {}
    total = None
    for k in PICK_ORDER:
        m = picks.get(k)
        if not m or m == 'rest':
            continue
        role = ROLE_OF[k]
        src = dict(model_sets.get(m) or []).get(role)
        if not src:
            raise ValueError('%s has no %s stem' % (m, k))
        dst = os.path.join(out_dir, '%s_%s.wav' % (song_name, LABEL[k]))
        _link_or_copy(src, dst)
        stems.append((role, dst))
        used[k] = m
        if picks.get('other') == 'rest':
            x, s_sr = read_audio(dst)
            x = _fit(x, mix.shape[0], s_sr, sr)
            total = x if total is None else total + x
    if picks.get('other') == 'rest':
        rest = mix - (total if total is not None else 0.0)
        dst = os.path.join(out_dir, '%s_%s.wav' % (song_name, LABEL['other']))
        peak = float(np.abs(rest).max()) if rest.size else 0.0
        write_wav(dst, rest, sr, 16 if peak <= 1.0 else 32)
        stems.append(('OTHER', dst))
        used['other'] = 'rest'
    info = {'kind': 'custom', 'picks': used, 'samplerate': sr}
    return sid, stems, info


def _fit(x, n, sr_x, sr):
    """x (m, ch) at sr_x -> (n, 2) at sr (linear resampling when the rates differ; stems are at the mix's rate
    in practice)."""
    x = np.asarray(x, dtype=np.float32)
    if x.ndim == 1:
        x = x[:, None]
    if x.shape[1] == 1:
        x = np.repeat(x, 2, axis=1)
    x = x[:, :2]
    if sr_x != sr and len(x) > 1:
        t_new = np.arange(int(round(len(x) * sr / float(sr_x)))) / float(sr)
        t_old = np.arange(len(x)) / float(sr_x)
        x = np.stack([np.interp(t_new, t_old, x[:, c]) for c in range(2)], axis=1).astype(np.float32)
    if len(x) >= n:
        return x[:n]
    return np.concatenate([x, np.zeros((n - len(x), 2), dtype=np.float32)])


def wav_seconds(path):
    """A WAV file's length in seconds from its header (None when it can't tell)."""
    import struct
    try:
        with open(path, 'rb') as f:
            if f.read(12)[8:12] != b'WAVE':
                return None
            sr = block = None
            while True:
                head = f.read(8)
                if len(head) < 8:
                    return None
                cid, size = head[:4], struct.unpack('<I', head[4:])[0]
                if cid == b'fmt ':
                    fmt = f.read(size)
                    sr, block = struct.unpack('<I', fmt[4:8])[0], struct.unpack('<H', fmt[12:14])[0]
                elif cid == b'data':
                    return size / float(block) / float(sr) if sr and block else None
                else:
                    f.seek(size + (size & 1), 1)
    except (OSError, struct.error):
        return None


# ------------------------------------------------------------------------------------ how closely a set adds up
def residual_db(mix, stems):
    """The level of mix - sum(stems) against the mix's, in dB. mix (n, 2); stems [(n, 2)]."""
    s = None
    for x in stems:
        s = x.astype(np.float64) if s is None else s + x
    m = mix.astype(np.float64)
    if s is None:
        return 0.0
    n = min(len(s), len(m))
    r = m[:n] - s[:n]
    return round(10.0 * np.log10((float(np.mean(r * r)) + 1e-20) / (float(np.mean(m[:n] * m[:n])) + 1e-20)), 1)


def set_residual(stems, mix, sr, read_audio):
    xs = []
    for _, p in stems:
        x, s_sr = read_audio(p)
        xs.append(_fit(x, len(mix), s_sr, sr))
    return residual_db(mix, xs)


def residual_text(db):
    """'adds up to the mix within -41 dB': the residual level as words (not a quality score)."""
    if db is None:
        return 'not measured yet'
    return 'adds up to the mix within %.0f dB' % db


# ------------------------------------------------------------------------------------ drum pieces
def audio_fingerprint(path):
    """A hash of the file's bytes (the same drums from two sets, or a copy, hash alike)."""
    h = hashlib.sha1()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 22), b''):
            h.update(block)
    return h.hexdigest()


def drumsep_dir(song_dir, fingerprint):
    return os.path.join(stem_dir(song_dir), 'drumsep_%s' % fingerprint[:10])


def read_drumsep(song_dir, fingerprint):
    p = os.path.join(drumsep_dir(song_dir, fingerprint), 'drumsep.json')
    try:
        with open(p) as f:
            d = json.load(f)
        stems = [tuple(x) for x in d['stems']]
        if stems and all(os.path.exists(path) for _, path in stems):
            return {'stems': stems, 'info': dict(d.get('info') or {})}
    except Exception:
        pass
    return None


def write_drumsep(song_dir, fingerprint, stems, info):
    d = drumsep_dir(song_dir, fingerprint)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, 'drumsep.json')
    tmp = p + '.part'
    with open(tmp, 'w') as f:
        json.dump({'stems': [list(x) for x in stems], 'info': info}, f, indent=1)
    os.replace(tmp, p)


# ------------------------------------------------------------------------------------ analyses kept per settings
def _analysis_dir(song_dir, key):
    return os.path.join(song_dir, 'analyses', hashlib.sha1(key.encode()).hexdigest()[:12])


FILES = ('analysis.json', 'arrays.npz', 'cache_key.txt')


def save_analysis(song_dir, key):
    """Keep a copy of the song's finished analysis under its settings' key (the newest KEEP_ANALYSES)."""
    if not key:
        return None
    d = _analysis_dir(song_dir, key)
    os.makedirs(d, exist_ok=True)
    for f in FILES:
        src = os.path.join(song_dir, f)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(d, f))
    os.utime(d)                               # (the newest, even when this key was saved before)
    root = os.path.join(song_dir, 'analyses')
    try:
        kept = sorted((os.path.getmtime(os.path.join(root, n)), n) for n in os.listdir(root))
        for _, n in kept[:-KEEP_ANALYSES]:
            shutil.rmtree(os.path.join(root, n), ignore_errors=True)
    except OSError:
        pass
    return d


def restore_analysis(song_dir, key):
    """The analysis kept for this key back into the song's folder -> True (or False when there is none)."""
    if not key:
        return False
    d = _analysis_dir(song_dir, key)
    try:
        with open(os.path.join(d, 'cache_key.txt')) as f:
            if f.read().strip() != key:
                return False
    except OSError:
        return False
    if not all(os.path.exists(os.path.join(d, f)) for f in FILES):
        return False
    for f in FILES:
        tmp = os.path.join(song_dir, f + '.part')
        shutil.copy2(os.path.join(d, f), tmp)
        os.replace(tmp, os.path.join(song_dir, f))
    os.utime(d)
    return True
