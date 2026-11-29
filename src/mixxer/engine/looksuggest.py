"""Suggest Look: CLAP's audio and text embeddings -> the best Look, set and accent for a song (only ever suggested).

CLAP (LAION larger_clap_general, Apache-2.0) maps 10-second stretches of audio and short texts into one space where
a matching pair points the same way. The CLAP job (engine/clapjob.py) embeds the song in 10 s windows every 5 s and
every prompt of the prompts file; this module (numpy only, no model) does the rest:

  song      the windows' embeddings averaged (each normalised first), normalised again
  section   the same over the windows that overlap it, weighted by the overlap
  score     cosine similarity of the song (or a section) and a prompt, 0..1 like CLAP's own (about 0.1 to 0.5)
  suggest   prompts in order of score; each brings its look / set / accent; the top 3 different ones are the
            suggestions, each with the prompt that matched and how well (and the next best for the same look)

The prompts file (look_prompts.json, editable) is read every time; its hash tells whether the text embeddings in the
song's cache still belong to it.
"""
import hashlib
import json
import os

import numpy as np

VERSION = 1
WINDOW = 10.0            # seconds of audio per embedding (CLAP's own input length)
HOP = 5.0                # seconds between windows
TOP = 3


def load_prompts(path, fallback=None):
    """[{text, look, env, accent}] from the prompts file (the bundled one when it can't be read)."""
    for p in (path, fallback):
        if not p:
            continue
        try:
            with open(p, encoding='utf-8') as fh:
                d = json.load(fh)
            out = []
            for e in d.get('prompts', []):
                t = str(e.get('text', '')).strip()
                if t:
                    out.append({'text': t, 'look': str(e.get('look', '') or ''), 'env': str(e.get('env', '') or ''),
                                'accent': str(e.get('accent', '') or '')})
            if out:
                return out
        except (OSError, ValueError, AttributeError):
            continue
    return []


def prompts_hash(prompts):
    return hashlib.sha1(json.dumps([p['text'] for p in prompts]).encode('utf-8')).hexdigest()[:12]


def windows(duration, window=WINDOW, hop=HOP):
    """[(t0, t1)] covering the song: every `hop` seconds a `window` long stretch (the last one ends at the end)."""
    if duration <= window:
        return [(0.0, float(duration))]
    out = []
    t = 0.0
    while t + window < duration - 1e-6:
        out.append((t, t + window))
        t += hop
    out.append((max(0.0, duration - window), float(duration)))
    return out


def _norm(v):
    v = np.asarray(v, dtype=np.float64)
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-12)


def pooled(emb, spans, t0=None, t1=None):
    """The normalised mean of the windows' embeddings, each weighted by how much of it lies in t0..t1 (all: the
    whole song)."""
    E = _norm(emb)
    if t0 is None:
        w = np.ones(len(E))
    else:
        w = np.array([max(0.0, min(b, t1) - max(a, t0)) for a, b in spans])
        if w.sum() <= 0:
            mid = 0.5 * (t0 + t1)
            w = np.array([1.0 if a <= mid <= b else 0.0 for a, b in spans])
            if w.sum() <= 0:
                w = np.ones(len(E))
    return _norm((E * w[:, None]).sum(axis=0))


def scores(audio_vec, text_emb):
    """Cosine similarity of one pooled audio embedding with every prompt's."""
    return _norm(text_emb) @ np.asarray(audio_vec, dtype=np.float64)


def suggest(sc, prompts, top=TOP):
    """Top suggestions from a score per prompt: [{look, env, accent, prompt, score, rank, also}] -- different
    (look, set, accent) combinations, best first; 'also' is the next prompt that suggested the same look."""
    order = np.argsort(-np.asarray(sc), kind='stable')
    out, seen = [], set()
    for i in order:
        p = prompts[int(i)]
        key = (p['look'], p['env'], p['accent'])
        if key in seen:
            continue
        seen.add(key)
        also = next((prompts[int(j)]['text'] for j in order if int(j) != int(i) and
                     prompts[int(j)]['look'] == p['look']), '')
        out.append({'look': p['look'], 'env': p['env'], 'accent': p['accent'], 'prompt': p['text'],
                    'score': float(sc[int(i)]), 'rank': len(out) + 1, 'also': also})
        if len(out) >= top:
            break
    return out


def report(emb, spans, text_emb, prompts, sections, top=TOP):
    """Everything the panel shows: the song's suggestions and, per section, its best prompt and suggestions."""
    sv = pooled(emb, spans)
    s_song = scores(sv, text_emb)
    secs = []
    for s in sections or []:
        a, b = float(s['start']), float(s['end'])
        v = pooled(emb, spans, a, b)
        sc = scores(v, text_emb)
        best = int(np.argmax(sc))
        secs.append({'start': a, 'end': b, 'label': s.get('label', ''), 'best': prompts[best]['text'],
                     'score': float(sc[best]), 'suggest': suggest(sc, prompts, top)})
    return {'version': VERSION, 'prompts': prompts_hash(prompts), 'n_prompts': len(prompts),
            'song': suggest(s_song, prompts, top), 'scores': [float(x) for x in s_song], 'sections': secs,
            'windows': len(spans)}


def save(path, data):
    tmp = path + '.part'
    with open(tmp, 'w') as fh:
        json.dump(data, fh, indent=1)
    os.replace(tmp, path)
