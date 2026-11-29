"""The stem-splitting models Mixxer offers, and where their weights live.

Splitting models (one song in, stems out):
  htdemucs        Demucs Fast: drums, bass, vocals, other                          (MIT, Meta)
  htdemucs_6s     Demucs 6 stems (like Logic): adds guitar and piano                (MIT, Meta)
  htdemucs_ft     Demucs Best: a bag of four fine-tuned models, 4 stems             (MIT, Meta)
  bs_roformer_sw  BS-RoFormer SW: bass, drums, other, vocals, guitar, piano. Opt-in: no license is stated by anyone,
                  its trainer is unknown and it is most likely Apple's Logic Pro 11.2 Stem Splitter model
Drum splitting (a drums stem in, drum pieces out):
  mdx23c_drumsep  MDX23C DrumSep v0.1 (aufr33 & jarredou): kick, snare, toms, hi-hat, ride, crash. No formal license
                  (mirrors say MIT, another copy CC BY-NC-SA)

Demucs downloads its own weights into <runtime>/torch_home (as before). The others download on demand into
<runtime>/models/<model id>/ (sep/download.py), checked by size and SHA-256. Each split's time is measured and kept
in <runtime>/models/speeds.json, so the picker shows how long a 4-minute song takes on this Mac.

Pure Python (no torch): the add-on imports this for its menus.
"""
import json
import os

RELEASE = 'https://github.com/nomadkaraoke/python-audio-separator/releases/download/model-configs/'

SW_CONFIG = {
    'model': dict(dim=256, depth=12, stereo=True, num_stems=6, time_transformer_depth=1, freq_transformer_depth=1,
                  dim_head=64, heads=8, stft_n_fft=2048, stft_hop_length=512, stft_win_length=2048,
                  mask_estimator_depth=2, mlp_expansion_factor=4),
    'stems': ['bass', 'drums', 'other', 'vocals', 'guitar', 'piano'],
}
DRUMSEP_CONFIG = {
    'audio': dict(n_fft=2048, hop_length=512, dim_f=1024, num_channels=2),
    'model': dict(act='gelu', bottleneck_factor=4, growth=128, norm='InstanceNorm', num_blocks_per_scale=2,
                  num_channels=128, num_scales=5, num_subbands=4, scale=[2, 2]),
    'stems': ['kick', 'snare', 'toms', 'hh', 'ride', 'crash'],
}

# stem name -> Mixxer role, and the file label ('<song>_<Label>.wav')
ROLE_OF = {'drums': 'DRUMS', 'bass': 'BASS', 'vocals': 'VOCALS', 'other': 'OTHER', 'guitar': 'GUITAR',
           'piano': 'KEYS', 'kick': 'KICK', 'snare': 'SNARE', 'toms': 'TOMS', 'hh': 'HIHAT', 'cymbals': 'CYMBALS',
           'rest': 'DRUMREST'}
FILE_LABEL = {'drums': 'Drums', 'bass': 'Bass', 'vocals': 'Vocals', 'other': 'Other', 'guitar': 'Guitar',
              'piano': 'Piano', 'kick': 'Kick', 'snare': 'Snare', 'toms': 'Toms', 'hh': 'HiHat', 'ride': 'Ride',
              'crash': 'Crash', 'cymbals': 'Cymbals', 'rest': 'DrumsRest'}

MIT_DEMUCS = 'MIT (Meta, Demucs): fine for any use'
# est_s_min: seconds per minute of audio, measured on 4-minute songs on an M4 Pro (Apple GPU), shown until a split
# has run on this Mac (then speeds.json has the Mac's own)
MODELS = {
    'htdemucs': dict(label='Fast (4 stems)', short='Fast', family='demucs',
                     stems=('drums', 'bass', 'vocals', 'other'), mb=84, license=MIT_DEMUCS, est_s_min=2.2,
                     ckpts=['955717e8-8726e21a.th']),
    'htdemucs_6s': dict(label='6 stems (like Logic)', short='6 stems', family='demucs',
                        stems=('drums', 'bass', 'vocals', 'other', 'guitar', 'piano'), mb=55, license=MIT_DEMUCS,
                        est_s_min=2.8, ckpts=['5c90dfd2-34c22ccb.th']),
    'htdemucs_ft': dict(label='Best (4 stems)', short='Best', family='demucs',
                        stems=('drums', 'bass', 'vocals', 'other'), mb=336, license=MIT_DEMUCS, est_s_min=8.4,
                        ckpts=['f7e0c4bc-ba3fe64a.th', 'd12395a8-e57c48e6.th', '92cfc3b6-ef3bcb9c.th',
                               '04573f0d-f3cf25b2.th']),
    'bs_roformer_sw': dict(label='BS-RoFormer SW (6 stems)', short='RoFormer SW', family='roformer',
                           stems=tuple(SW_CONFIG['stems']), mb=699, est_s_min=24.0, opt_in=True,
                           files=[dict(name='BS-Roformer-SW.ckpt', url=RELEASE + 'BS-Roformer-SW.ckpt',
                                       size=699412152,
                                       sha256='24e7d35ee9c64415673d3fd33e06a67cac2c103c5df6267ba1576459c775916e')],
                           config=SW_CONFIG, chunk=588800, overlap=2, samplerate=44100,
                           license='No license stated by anyone; trainer unknown; most likely Apple\'s Logic Pro '
                                   '11.2 Stem Splitter model. Personal use at your own risk.'),
}
DRUM_MODELS = {
    'mdx23c_drumsep': dict(label='MDX23C DrumSep (aufr33 & jarredou)', short='DrumSep', family='mdx23c',
                           stems=tuple(DRUMSEP_CONFIG['stems']), mb=438, est_s_min=10.3,
                           files=[dict(name='MDX23C-DrumSep-aufr33-jarredou.ckpt',
                                       url=RELEASE + 'MDX23C-DrumSep-aufr33-jarredou.ckpt', size=437652699,
                                       sha256='d2a4aa53eb584d21eead358a4e66d1882ad182911be018f052b5da73be9096d0')],
                           config=DRUMSEP_CONFIG, chunk=130560, overlap=4, samplerate=44100,
                           license='No formal license (mirrors say MIT, another copy CC BY-NC-SA): fine for personal, '
                                   'non-commercial use as far as anyone states.'),
}
DRUMSEP = 'mdx23c_drumsep'
SPLIT_ORDER = ['htdemucs', 'htdemucs_6s', 'htdemucs_ft', 'bs_roformer_sw']
STEM_ORDER = ['drums', 'bass', 'vocals', 'guitar', 'piano', 'other']


def info(model_id):
    return MODELS.get(model_id) or DRUM_MODELS.get(model_id)


def model_dir(runtime, model_id):
    return os.path.join(runtime, 'models', model_id)


def weights_present(runtime, model_id, torch_home=None):
    """The model's weights are on this Mac (Demucs: in torch_home; the others: every file, at its size)."""
    m = info(model_id)
    if m is None:
        return False
    if m['family'] == 'demucs':
        d = os.path.join(torch_home or os.path.join(runtime, 'torch_home'), 'hub', 'checkpoints')
        try:
            have = set(os.listdir(d))
        except OSError:
            return False
        return all(f in have for f in m.get('ckpts', []))
    d = model_dir(runtime, model_id)
    for f in m.get('files', []):
        p = os.path.join(d, f['name'])
        if not os.path.exists(p) or (f.get('size') and os.path.getsize(p) != f['size']):
            return False
    return True


def checkpoint(runtime, model_id):
    m = info(model_id)
    return os.path.join(model_dir(runtime, model_id), m['files'][0]['name'])


def _speeds_path(runtime):
    return os.path.join(runtime, 'models', 'speeds.json')


def speeds(runtime):
    try:
        with open(_speeds_path(runtime)) as f:
            return json.load(f)
    except Exception:
        return {}


def record_speed(runtime, model_id, seconds, audio_seconds, device, load_s=None):
    """Remember how long a split took: seconds per minute of audio (smoothed over the last few runs) and the time
    to load the model (load_s, once per split), so a short excerpt doesn't make a long song look slow."""
    if audio_seconds <= 1.0 or seconds <= 0:
        return
    s = speeds(runtime)
    v = seconds / (audio_seconds / 60.0)
    old = s.get(model_id)
    same = isinstance(old, dict) and old.get('device') == device and old.get('s_per_min')
    # a whole song counts more than a short excerpt (whose start-up costs make it look slower per minute)
    a = min(0.8, max(0.1, audio_seconds / 300.0))
    if same:
        v = (1.0 - a) * float(old['s_per_min']) + a * v
    rec = {'s_per_min': round(v, 2), 'device': device, 'runs': int((old or {}).get('runs', 0)) + 1}
    if load_s is not None:
        ls = float(load_s)
        if same and old.get('load_s') is not None:
            ls = (1.0 - a) * float(old['load_s']) + a * ls
        rec['load_s'] = round(ls, 2)
    s[model_id] = rec
    try:
        os.makedirs(os.path.dirname(_speeds_path(runtime)), exist_ok=True)
        tmp = _speeds_path(runtime) + '.part'
        with open(tmp, 'w') as f:
            json.dump(s, f, indent=1)
        os.replace(tmp, _speeds_path(runtime))
    except OSError:
        pass


def speed_text(runtime, model_id, minutes=4.0, short=False):
    """'about 1 min 40 s for a 4-minute song (measured)' / '(estimate)'; short: '4-min song: about 1 min 40 s
    (measured)'."""
    m = info(model_id) or {}
    s = speeds(runtime).get(model_id) or {}
    per = s.get('s_per_min') or m.get('est_s_min')
    if not per:
        return ''
    t = float(per) * minutes + float(s.get('load_s') or 0.0)
    r = int(round(t))
    txt = ('%d s' % max(1, r)) if t < 90 else ('%d min %02d s' % (r // 60, r % 60) if t < 600
                                               else '%d min' % round(t / 60.0))
    how = 'measured' if s.get('s_per_min') else 'estimate'
    if short:
        return '%g-min song: about %s (%s)' % (minutes, txt, how)
    return 'about %s for a %g-minute song (%s)' % (txt, minutes, how)


def stems_text(model_id):
    m = info(model_id) or {}
    names = {'piano': 'keys', 'hh': 'hi-hat'}
    return ', '.join(names.get(s, s) for s in m.get('stems', ()))
