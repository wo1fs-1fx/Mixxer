"""Probe: memory and time of one split (BS-RoFormer SW, DrumSep or a Demucs model) on the Apple GPU, in a process of
its own. Prints the peak GPU memory (MPS driver allocation, sampled during the split), the process's peak resident
memory and the seconds.
    <python> model_memory_probe.py <src> <runtime> <work dir> <model id> <wav> <start_s> <dur_s>"""
import os
import resource
import sys
import time

SRC, RT, WORK, MODEL, WAV = sys.argv[1:6]
START, DUR = float(sys.argv[6]), float(sys.argv[7])
sys.path.insert(0, SRC)
sys.path.insert(0, os.path.join(RT, 'site'))
from mixxer.engine import audio_io  # noqa: E402
from mixxer.sep import models, separate  # noqa: E402

os.makedirs(WORK, exist_ok=True)
x, sr = audio_io.load(WAV, tmpdir=WORK)
cut = os.path.join(WORK, 'cut_%s.wav' % MODEL)
audio_io.write_wav(cut, x[int(START * sr):int((START + DUR) * sr)], sr, 16)
import torch  # noqa: E402
peak = {'gpu': 0}


def progress(f, msg):
    try:
        peak['gpu'] = max(peak['gpu'], torch.mps.driver_allocated_memory())
    except Exception:
        pass


kw = dict(device='mps', site=os.path.join(RT, 'site'), torch_home=os.path.join(RT, 'torch_home'), progress=progress,
          read_audio=lambda p: audio_io.load(p, tmpdir=WORK), write_wav=audio_io.write_wav)
t0 = time.time()
out = os.path.join(WORK, MODEL)
fam = (models.info(MODEL) or {}).get('family')
if MODEL == models.DRUMSEP:
    separate.run_drumsep(cut, out, runtime=RT, song_name='cut', **kw)
elif fam == 'demucs':
    separate.run(cut, out, model=MODEL, song_name='cut', **kw)
else:
    separate.run_net(cut, out, MODEL, runtime=RT, song_name='cut', **kw)
secs = time.time() - t0
progress(1, '')
rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss          # bytes on macOS
print('MEM %s: %.0f s of audio in %.1f s | GPU peak %.2f GB | process peak %.2f GB' % (
    MODEL, DUR, secs, peak['gpu'] / 1e9, rss / 1e9), flush=True)
