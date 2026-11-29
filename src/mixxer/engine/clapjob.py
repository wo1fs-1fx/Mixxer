"""Suggest Look's job: CLAP (LAION larger_clap_general, Apache-2.0) embeds the song and the prompts.

    <python3.13 with numpy> -s -E clapjob.py job_clap.json

job: {"song_dir", "status", "runtime", "site" (the splitter's PyTorch: the app's packed one or your runtime's),
      "prompts" (the prompts file), "fallback" (the bundled one), "device": "auto" |
      "mps" | "cpu", "sections": [{start, end, label}]}

The song's audio (its mix, or its stems summed when it came as stems) at 48 kHz in 10 s windows every 5 s; each
window's CLAP audio embedding, and each prompt's text embedding, run with Hugging Face Transformers on the stem
splitter's PyTorch (the Apple GPU when there is one). The audio embeddings are cached in the song's folder
(clap.npz, with a fingerprint of the audio), so editing the prompts and scoring again only embeds the prompts.
Writes clap_report.json (engine/looksuggest.py: the suggestions for the song and each section).
"""
import hashlib
import json
import os
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(os.path.dirname(HERE))
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import numpy as np  # noqa: E402

from mixxer.engine import audio_io, dsp, looksuggest as LS  # noqa: E402

SR = 48000
MODEL_ID = 'laion/larger_clap_general@ada0c23'
BATCH = 8


class Status:
    """The job's status file ({stage, progress, message, done, error, result}) for the add-on's poller."""
    def __init__(self, path):
        self.path = path
        self.t0 = time.time()

    def set(self, stage, progress, message, done=False, error=None, result=None):
        d = {'stage': stage, 'progress': round(float(progress), 4), 'message': message, 'done': done,
             'error': error, 'result': result, 'elapsed': round(time.time() - self.t0, 1), 'pid': os.getpid()}
        tmp = self.path + '.part'
        with open(tmp, 'w') as f:
            json.dump(d, f)
        os.replace(tmp, self.path)
        print('[%5.1fs] %-6s %3d%%  %s' % (d['elapsed'], stage, int(100 * progress), message), flush=True)


def song_audio(song_dir):
    """The song as one mono signal: its mix, else its stems summed (a song imported as stems)."""
    info = json.load(open(os.path.join(song_dir, 'analysis.json')))
    srcs = info.get('sources') or []
    mix = [s for s in srcs if s.get('role') == 'MIX' and s.get('path') and os.path.exists(s['path'])]
    paths = [mix[0]['path']] if mix else [s['path'] for s in srcs if s.get('path') and os.path.exists(s['path'])]
    if not paths:
        raise RuntimeError('the song\'s audio files are not where they were')
    tmp = os.path.join(song_dir, '_tmp')
    acc, sr = None, None
    for p in paths:
        x, r = audio_io.load(p, tmpdir=tmp)
        x = audio_io.to_mono(x)
        if sr is None:
            acc, sr = x.astype(np.float64), r
        else:
            if r != sr:
                x = dsp.resample(x, r, sr)
            n = min(len(acc), len(x))
            acc = acc[:n] + x[:n]
    fp = hashlib.sha1(('|'.join('%s:%d' % (p, os.path.getsize(p)) for p in paths)).encode()).hexdigest()[:16]
    return acc, sr, fp, float(info.get('duration') or len(acc) / float(sr))


def _tensor(out):
    """Transformers returns the features as a tensor (or, in newer versions, an output object holding them)."""
    import torch
    if torch.is_tensor(out):
        return out
    for k in ('pooler_output', 'audio_embeds', 'text_embeds', 'last_hidden_state'):
        v = getattr(out, k, None)
        if v is not None:
            return v
    return out[0]


def main(jp):
    job = json.load(open(jp))
    st = Status(job['status'])
    d = job['song_dir']
    try:
        rt = job['runtime']
        sys.path[:0] = [job.get('site') or os.path.join(rt, 'site'), os.path.join(rt, 'site_clap')]
        st.set('clap', 0.02, 'Reading the song')
        prompts = LS.load_prompts(job.get('prompts'), job.get('fallback'))
        if not prompts:
            raise RuntimeError('no prompts in the prompts file')
        x, sr, fp, dur = song_audio(d)
        spans = LS.windows(dur)
        cache = os.path.join(d, 'clap.npz')
        emb = None
        try:
            z = np.load(cache)
            if str(z['model']) == MODEL_ID and str(z['fingerprint']) == fp and len(z['spans']) == len(spans):
                emb = z['audio'].astype(np.float32)
        except Exception:
            emb = None
        st.set('clap', 0.06, 'Loading CLAP')
        import torch
        from transformers import ClapModel, ClapProcessor
        mdir = os.path.join(rt, 'models', 'clap_larger_general')
        dev = job.get('device', 'auto')
        if dev == 'auto':
            dev = 'mps' if torch.backends.mps.is_available() else 'cpu'
        t0 = time.time()
        model = ClapModel.from_pretrained(mdir).eval().to(dev)
        proc = ClapProcessor.from_pretrained(mdir)
        fe = proc.feature_extractor
        with torch.no_grad():
            if emb is None:
                y = dsp.resample(x, sr, SR).astype(np.float32)
                out = []
                for i in range(0, len(spans), BATCH):
                    chunk = []
                    for a, b in spans[i:i + BATCH]:
                        w = y[int(a * SR):int(b * SR)]
                        chunk.append(w if len(w) else np.zeros(SR, np.float32))
                    f = fe(chunk, sampling_rate=SR, return_tensors='pt')
                    kw = {k: v.to(dev) for k, v in f.items() if k in ('input_features', 'is_longer')}
                    e = _tensor(model.get_audio_features(**kw))
                    out.append(e.float().cpu().numpy())
                    st.set('clap', 0.1 + 0.8 * min(1.0, (i + BATCH) / float(len(spans))),
                           'CLAP: %d of %d stretches of the song' % (min(i + BATCH, len(spans)), len(spans)))
                emb = np.concatenate(out).astype(np.float32)
                tmp = cache + '.part.npz'
                np.savez(tmp, audio=emb, spans=np.asarray(spans, np.float32), model=np.str_(MODEL_ID),
                         fingerprint=np.str_(fp))
                os.replace(tmp, cache)
            st.set('clap', 0.92, 'CLAP: the %d prompts' % len(prompts))
            tk = proc.tokenizer([p['text'] for p in prompts], padding=True, return_tensors='pt')
            tk = {k: v.to(dev) for k, v in tk.items()}
            te = _tensor(model.get_text_features(**tk)).float().cpu().numpy()
        rep = LS.report(emb, spans, te, prompts, job.get('sections') or [])
        rep.update(model=MODEL_ID, device=dev, seconds=round(time.time() - t0, 1), fingerprint=fp)
        LS.save(os.path.join(d, 'clap_report.json'), rep)
        best = rep['song'][0] if rep['song'] else {}
        st.set('done', 1.0, 'Suggest Look: %s (%.2f, "%s")' % (best.get('look', '?'), best.get('score', 0.0),
                                                              best.get('prompt', '')),
               done=True, result={'report': os.path.join(d, 'clap_report.json')})
    except Exception as e:
        traceback.print_exc()
        st.set('error', 0.0, 'Suggest Look failed: %s' % e, done=True, error=str(e))
        sys.exit(1)


if __name__ == '__main__':
    main(sys.argv[1])
