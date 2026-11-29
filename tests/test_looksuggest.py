"""Plain-Python test of Suggest Look's scoring (engine/looksuggest.py): no model, synthetic embeddings.

    python3 test_looksuggest.py <src>

Windows over the song, pooling (whole song and per section, weighted by overlap), cosine scores, the top 3 distinct
(look, set, accent) suggestions with their prompts, the prompts file (yours, the bundled one as a fallback, the
hash that tells when the prompts changed) and the report's shape. PASS / FAIL lines, then RESULT.
"""
import json
import os
import sys
import tempfile

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), '..', 'src')
sys.path.insert(0, SRC)
import numpy as np  # noqa: E402

from mixxer.engine import looksuggest as LS  # noqa: E402

R = {'pass': 0, 'fail': 0}


def check(name, ok, *info):
    R['pass' if ok else 'fail'] += 1
    print('PASS' if ok else 'FAIL', name, *info, flush=True)


# ---------------------------------------------------------------------------------------- windows
w = LS.windows(42.0)
check('windows: 10 s every 5 s, the last one ends at the end', w[0] == (0.0, 10.0) and w[1] == (5.0, 15.0) and
      abs(w[-1][1] - 42.0) < 1e-9 and abs(w[-1][0] - 32.0) < 1e-9, w)
check('... a song shorter than a window is one window', LS.windows(6.0) == [(0.0, 6.0)])
check('... every second of a 4-minute song is covered', all(any(a <= t < b + 1e-9 for a, b in LS.windows(240.0))
                                                         for t in np.arange(0, 240.0, 0.5)))

# ---------------------------------------------------------------------------------------- synthetic embeddings
rng = np.random.default_rng(3)
D = 512
base = rng.standard_normal((4, D))                       # four "kinds of music"
prompts = [{'text': 'metal', 'look': 'CITY', 'env': 'INDUSTRIAL', 'accent': 'BLOOD'},
           {'text': 'doom', 'look': 'TERRAIN', 'env': 'RUINS', 'accent': 'EMBER'},
           {'text': 'edm', 'look': 'SPIRAL', 'env': 'LASERS', 'accent': 'TOXIC'},
           {'text': 'ambient', 'look': 'STEM_RINGS', 'env': 'SPACE', 'accent': 'MOON'},
           {'text': 'metal again', 'look': 'CITY', 'env': 'INDUSTRIAL', 'accent': 'BLOOD'},
           {'text': 'metal in ruins', 'look': 'CITY', 'env': 'RUINS', 'accent': 'BLOOD'}]
text = np.vstack([base[0], base[1], base[2], base[3], base[0] + 0.3 * rng.standard_normal(D),
                  base[0] + 0.5 * rng.standard_normal(D)])
spans = LS.windows(120.0)
# the song: 0-40 s ambient, 40-120 s metal (with a little noise)
emb = np.vstack([(base[3] if b <= 45 else base[0]) + 0.4 * rng.standard_normal(D) for a, b in spans])
song = LS.pooled(emb, spans)
check('pooled embeddings are unit length', abs(np.linalg.norm(song) - 1.0) < 1e-9)
sc = LS.scores(song, text)
check('scores are cosines (-1..1), metal first for a mostly-metal song', np.all(np.abs(sc) <= 1.0 + 1e-9) and
      int(np.argmax(sc)) in (0, 4), np.round(sc, 3))
sug = LS.suggest(sc, prompts)
keys = [(s['look'], s['env'], s['accent']) for s in sug]
check('the top 3 suggestions are different combinations, best first, each with its prompt and score',
      len(sug) == 3 and len(set(keys)) == 3 and sug[0]['look'] == 'CITY' and
      all(sug[i]['score'] >= sug[i + 1]['score'] for i in range(2)) and all(s['prompt'] for s in sug), keys)
check('... a combination two prompts share appears once (the better prompt)', keys.count(('CITY', 'INDUSTRIAL', 'BLOOD'))
      == 1)
check('... "also": the next prompt that suggested the same look', sug[0]['also'] in ('metal', 'metal again',
                                                                                    'metal in ruins'), sug[0]['also'])
amb = LS.pooled(emb, spans, 0.0, 40.0)
check('a section is scored on the windows that overlap it: the ambient intro', int(np.argmax(LS.scores(amb, text))) == 3)
one = LS.pooled(emb, spans, 61.0, 61.5)
check('... a section shorter than a window still gets one', abs(np.linalg.norm(one) - 1.0) < 1e-9)
secs = [{'start': 0.0, 'end': 40.0, 'label': 'Intro'}, {'start': 40.0, 'end': 120.0, 'label': 'Drop'}]
rep = LS.report(emb, spans, text, prompts, secs)
check('the report: the song\'s suggestions, every prompt\'s score, each section\'s best prompt and suggestions',
      rep['song'][0]['look'] == 'CITY' and len(rep['scores']) == len(prompts) and len(rep['sections']) == 2 and
      rep['sections'][0]['best'] == 'ambient' and rep['sections'][1]['best'] in ('metal', 'metal again') and
      rep['windows'] == len(spans) and rep['prompts'] == LS.prompts_hash(prompts),
      [s['best'] for s in rep['sections']])
check('the report is plain JSON', json.loads(json.dumps(rep)) == rep)

# ---------------------------------------------------------------------------------------- the prompts file
bundled = os.path.join(SRC, 'mixxer', 'assets', 'look_prompts.json')
P = LS.load_prompts(bundled)
check('the bundled prompts: at least 20, each with a look, a set and an accent', len(P) >= 20 and
      all(p['look'] and p['env'] and p['accent'] for p in P), len(P))
check('... and the three the request named', any('death metal' in p['text'] for p in P) and
      any('doom' in p['text'] for p in P) and any('bright electronic' in p['text'] for p in P))
txt = open(os.path.join(SRC, 'mixxer', 'viz', 'layers.py')).read()
envs_txt = ''.join(open(os.path.join(SRC, 'mixxer', 'viz', f)).read() for f in os.listdir(os.path.join(SRC, 'mixxer', 'viz'))
                   if f.startswith('envs'))
mat = open(os.path.join(SRC, 'mixxer', 'viz', 'materials.py')).read()
check('... every look, set and accent they name exists', all("@look('%s'" % p['look'] in txt for p in P) and
      all("@env('%s'" % p['env'] in envs_txt for p in P) and all("'%s': (" % p['accent'] in mat for p in P),
      [p for p in P if "@look('%s'" % p['look'] not in txt or "@env('%s'" % p['env'] not in envs_txt])
td = tempfile.mkdtemp()
mine = os.path.join(td, 'look_prompts.json')
json.dump({'prompts': [{'text': 'only this', 'look': 'ORB', 'env': 'VOID', 'accent': 'MOON'}, {'text': ' '}]},
          open(mine, 'w'))
P2 = LS.load_prompts(mine, bundled)
check('your prompts file is read (empty prompts skipped)', [p['text'] for p in P2] == ['only this'])
open(mine, 'w').write('{ not json')
check('... a broken file falls back to the bundled prompts', len(LS.load_prompts(mine, bundled)) == len(P))
check('the prompts hash changes with the prompts\' words, not their looks',
      LS.prompts_hash(P) != LS.prompts_hash(P2) and
      LS.prompts_hash([dict(p, look='ORB') for p in P]) == LS.prompts_hash(P))
print('RESULT pass %d fail %d' % (R['pass'], R['fail']))
