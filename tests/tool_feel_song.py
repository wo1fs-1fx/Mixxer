"""Real songs through Mixxer's analysis, then the feel engine: what intensity and perceived tempo come out per
section (for checking by ear). On the Mac, Blender's Python:

    <python3.13> -s -E tool_feel_song.py <src> <runtime_dir> <out_dir> <name>=<file>[,<file>...] ... [--split-drums]
                 [--reuse]

--split-drums  DrumSep on the drums stem (its clean kick, snare, toms, hi-hat and cymbals pieces)
--separate     split a full mix into stems first (htdemucs, as a drop with the default settings does)
--reuse        a song folder that already has an analysis is not analysed again

Prints a table per song and writes <out_dir>/<name>/feel_report.json.
"""
import json
import os
import sys
import time

SRC, RT, OUT = sys.argv[1:4]
sys.path.insert(0, SRC)
from mixxer.engine import feel, pipeline, roles  # noqa: E402

FLAGS = {a for a in sys.argv[4:] if a.startswith('--')}
SPECS = [a for a in sys.argv[4:] if not a.startswith('--')]


def job_for(name, files):
    out = os.path.join(OUT, name)
    items = roles.assign_roles(files)
    os.makedirs(out, exist_ok=True)
    return {'inputs': items, 'out_dir': out, 'status': os.path.join(out, 'status.json'), 'fps': 24,
            'separate': '--separate' in FLAGS, 'model': 'htdemucs', 'stemset': {'id': 'htdemucs'},
            'device': 'auto', 'sep_site': os.path.join(RT, 'site'),
            'torch_home': os.path.join(RT, 'torch_home'), 'beats_site': os.path.join(RT, 'site_beats'),
            'runtime': RT, 'hint_bpm': None, 'song_name': None, 'force_mode': None, 'downbeat_time': None,
            'cache_key': None, 'channel_overrides': None, 'force_bpm': None, 'beats_per_bar': 4, 'neural': True,
            'grid': {}, 'drums_split': '--split-drums' in FLAGS}


def report(out):
    import numpy as np
    info = json.load(open(os.path.join(out, 'analysis.json')))
    z = np.load(os.path.join(out, 'arrays.npz'))
    arrays = {k: z[k] for k in z.files if not k.startswith('bt_')}
    t0 = time.time()
    res = feel.compute(info, arrays)
    secs = time.time() - t0
    b = info['beats']
    print('==== %s  (%.0f s, %s, %.1f BPM, %d tempo parts; feel in %.2f s)' % (
        info['name'], info['duration'], b['mode'], b['bpm'], len(b.get('tempo_map') or []), secs), flush=True)
    print('     inputs: %s' % ', '.join('%s (%s)' % (k, v) for k, v in res['have'].items()), flush=True)
    print('     snare from: %s' % (info['channels'].get('snare') or {}).get('source'), flush=True)
    for r in res['sections']:
        f = r['feats']
        print('  %2d  %5.1f-%5.1f  %-7s intensity %.2f %-4s  %-48s  %s' % (
            r['index'] + 1, r['start'], r['end'], r['label'], r['intensity'], r['tier'], r.get('text', ''),
            r.get('why', '')), flush=True)
        print('                         inputs: ' + '  '.join('%s %.2f' % (k, v) for k, v in f.items()), flush=True)
    for u in res['units']:
        print('       part %6.1f-%6.1f  section %d  tracked %6.1f  felt %6.1f  %-11s  snare period %s (%.2f)  '
              'drum hits/beat %.2f  costs %s' % (u['start'], u['end'], u['section'] + 1, u['bpm'], u['felt'],
                                                 u['label'], u.get('period'), u.get('clarity', 0.0),
                                                 u['event_rate'] / max(u['bpm'], 1.0), u['costs']), flush=True)
    with open(os.path.join(out, 'feel_report.json'), 'w') as fh:
        json.dump(feel.summary(res), fh, indent=1, default=float)


for spec in SPECS:
    name, _, fl = spec.partition('=')
    files = [f for f in fl.split(',') if f]
    job = job_for(name, files)
    if not ('--reuse' in FLAGS and os.path.exists(os.path.join(job['out_dir'], 'analysis.json'))):
        t0 = time.time()
        pipeline.run(job)
        print('analysed %s in %.1f s' % (name, time.time() - t0), flush=True)
    report(job['out_dir'])
print('RESULT done', flush=True)
