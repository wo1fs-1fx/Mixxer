"""Optional analysis models (Phase 2): each one opt-in, installed by Mixxer's Install flow into its own folder of the
runtime (like site_beats), so nothing it brings can change the PyTorch / Demucs the splitter uses, or touch Blender's
or any other Python. If an install fails or a model is switched off, Mixxer works on with its own result.

  basic_pitch   Basic Pitch (Spotify; Apache-2.0): notes from the bass stem -> the bass_note and bass_pitch channels.
                Runs its ICASSP 2022 model with ONNX Runtime (MIT) on the CPU: no TensorFlow. About 22 MB.
  clap          CLAP, LAION larger_clap_general (Apache-2.0): audio and text in one embedding space -> Suggest Look
                scores the song and its sections against editable prompts. Runs with Hugging Face Transformers
                (Apache-2.0) on the existing PyTorch, on the Apple GPU. About 60 MB of packages + 776 MB of weights.

Pure Python (no Blender): the add-on imports this for its menus; install.py for what to install.
"""
import json
import os

# every package pinned: wheels only (nothing is ever compiled here), --no-deps (the list is the whole closure, minus
# numpy and PyTorch, which come from the runtime's site), versions at least two weeks old when they were picked
PITCH_PACKAGES = ['onnxruntime==1.30.0', 'flatbuffers==25.12.19', 'packaging==26.3', 'protobuf==7.36.2',
                  'basic-pitch==0.4.0']
CLAP_PACKAGES = ['transformers==5.18.0', 'huggingface-hub==2.1.1', 'tokenizers==0.23.2', 'safetensors==0.8.0',
                 'regex==2026.9.29', 'pyyaml==6.0.3', 'tqdm==4.70.1', 'packaging==26.3', 'filelock==4.0.9',
                 'fsspec==2026.9.0', 'typing-extensions==4.16.0', 'click==8.5.0', 'hf-xet==1.6.0',
                 'httpx2==2.13.1', 'httpcore2==2.13.1', 'anyio==4.15.1', 'h11==0.16.0', 'idna==3.20',
                 'truststore==0.10.4', 'typer==0.27.2', 'annotated-doc==0.0.5', 'rich==15.0.0', 'pygments==2.21.0',
                 'markdown-it-py==4.2.0', 'mdurl==0.1.2', 'shellingham==1.5.4']
CLAP_REPO = 'https://huggingface.co/laion/larger_clap_general/resolve/ada0c23a36c4e8582805bb38fec3905903f18b41/'
CLAP_FILES = [
    dict(name='pytorch_model.bin', size=776444665,
         sha256='314eb00cce6ad68d25237b8446b659ccdb136ed4672c1bca470f142f72455026'),
    dict(name='config.json', size=643), dict(name='preprocessor_config.json', size=541),
    dict(name='merges.txt', size=456318), dict(name='vocab.json', size=798293),
    dict(name='tokenizer.json', size=2108774), dict(name='tokenizer_config.json', size=1362),
    dict(name='special_tokens_map.json', size=280),
]
for _f in CLAP_FILES:
    _f['url'] = CLAP_REPO + _f['name']

EXTRAS = {
    'basic_pitch': dict(
        label='Basic Pitch (bass notes)', short='Basic Pitch', what='pitch', site='site_pitch', mb=22,
        license='Apache-2.0 (Spotify); ONNX Runtime MIT', packages=PITCH_PACKAGES,
        model=os.path.join('basic_pitch', 'saved_models', 'icassp_2022', 'nmp.onnx'),
        about='Notes from the bass stem: the bass_note and bass_pitch channels (Audio Reactions, React To)'),
    'clap': dict(
        label='CLAP (Suggest Look)', short='CLAP', what='clap', site='site_clap', mb=840,
        license='Apache-2.0 (LAION larger_clap_general; Hugging Face Transformers)', packages=CLAP_PACKAGES,
        files=CLAP_FILES, folder='clap_larger_general',
        about='Scores the song and its sections against prompts you can edit, and suggests a Look, a set and '
              'an accent (never applied by itself)'),
}
# checked and not installed (Phase 2 a and d): what they need, for the README and the panel
NOT_OFFERED = {
    'allin1': 'All-In-One structure (MIT, weights MIT): waits for your answer (a 2026 fork without NATTEN or '
              'madmom builds, but librosa, scipy, scikit-learn and matplotlib come with it)',
    'essentia': 'Essentia arousal / valence (CC BY-NC-SA 4.0, TensorFlow graphs only): waits for your answer',
}


def info(key):
    return EXTRAS.get(key)


def site_dir(runtime, key):
    return os.path.join(runtime, EXTRAS[key]['site'])


def status_path(runtime, key):
    return os.path.join(runtime, 'install_%s_status.json' % EXTRAS[key]['what'])


def model_path(runtime, key):
    """basic_pitch: the ONNX file; clap: the folder with its weights and tokenizer."""
    m = EXTRAS[key]
    if key == 'clap':
        return os.path.join(runtime, 'models', m['folder'])
    return os.path.join(site_dir(runtime, key), m['model'])


def _marker(runtime, key):
    return os.path.join(site_dir(runtime, key), 'mixxer_installed.json')


def installed(runtime, key):
    """Installed and checked (the install's last step writes the marker after the model loaded)."""
    if key not in EXTRAS:
        return False
    if not os.path.exists(_marker(runtime, key)):
        return False
    if key == 'clap':
        d = model_path(runtime, key)
        for f in CLAP_FILES:
            p = os.path.join(d, f['name'])
            if not os.path.exists(p) or os.path.getsize(p) != f['size']:
                return False
        return True
    return os.path.exists(model_path(runtime, key))


def installed_info(runtime, key):
    try:
        with open(_marker(runtime, key)) as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def write_marker(runtime, key, extra=None):
    d = dict(key=key, packages=EXTRAS[key]['packages'])
    d.update(extra or {})
    p = _marker(runtime, key)
    with open(p + '.part', 'w') as fh:
        json.dump(d, fh, indent=1)
    os.replace(p + '.part', p)
