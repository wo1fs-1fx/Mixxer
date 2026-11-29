"""Run Mixxer's analysis job on real songs with Beat This! (on the Mac, Blender's Python), twice per song: the second
run changes a tempo setting, so the analysis runs again but Beat This!'s results come from the cache.

    <blender python3.13> -s -E tool_pipeline_check.py <src> <runtime_dir> <out_dir> <name>=<file>[,<file>...] ...

Prints per song: the time, the mode, the tempo map, Beat This!'s cross-check, whether its results were cached.
"""
import json
import os
import sys
import time

SRC, RT, OUT = sys.argv[1:4]
sys.path.insert(0, SRC)
from mixxer.engine import analyze, pipeline, roles  # noqa: E402

RES = {'pass': 0, 'fail': 0}


def check(name, ok, *info):
    RES['pass' if ok else 'fail'] += 1
    print('PASS' if ok else 'FAIL', name, *info, flush=True)


def job_for(name, files, extra=None):
    out = os.path.join(OUT, name)
    items = roles.assign_roles(files)
    job = {'inputs': items, 'out_dir': out, 'status': os.path.join(out, 'status.json'), 'fps': 24,
           'separate': False, 'model': 'htdemucs', 'device': 'auto', 'sep_site': os.path.join(RT, 'site'),
           'torch_home': os.path.join(RT, 'torch_home'), 'beats_site': os.path.join(RT, 'site_beats'),
           'hint_bpm': None, 'song_name': None, 'force_mode': None, 'downbeat_time': None, 'cache_key': None,
           'channel_overrides': None, 'force_bpm': None, 'beats_per_bar': 4, 'neural': True, 'grid': {}}
    job.update(extra or {})
    os.makedirs(out, exist_ok=True)
    return job


def show(info, secs, tag):
    b = info['beats']
    bt = info.get('beat_this') or {}
    print('---- %s: %.1f s  %s' % (tag, secs, analyze.summary_text(info)), flush=True)
    print('     neural:', json.dumps(b.get('neural')), flush=True)
    print('     beat_this:', {k: (v.get('device'), v.get('seconds'), v.get('cached')) for k, v in bt.items()},
          flush=True)
    print('     warning:', b.get('warning'), flush=True)
    for e in (b.get('tempo_map') or [])[:16]:
        print('       bar %4d %7.2fs %7.2f BPM %d/%d beats %d x%g' % (e['bar'], e['start'], e['bpm'], e['num'],
                                                                      e['den'], e.get('beats', 0),
                                                                      e.get('factor', 1)), flush=True)
    if len(b.get('tempo_map') or []) > 16:
        print('       ... %d segments' % len(b['tempo_map']), flush=True)


for spec in sys.argv[4:]:
    name, _, fl = spec.partition('=')
    files = [f for f in fl.split(',') if f]
    job = job_for(name, files)
    t0 = time.time()
    pipeline.run(job)
    info = json.load(open(os.path.join(job['out_dir'], 'analysis.json')))
    t1 = time.time() - t0
    show(info, t1, name + ' (first run)')
    bt1 = info.get('beat_this') or {}
    check('%s: Beat This! ran on %s' % (name, ', '.join(sorted(bt1))), bool(bt1) and
          all(not v.get('cached') for v in bt1.values()))
    job2 = job_for(name, files, {'force_mode': 'MAP', 'grid': {}})
    t0 = time.time()
    pipeline.run(job2)
    info2 = json.load(open(os.path.join(job2['out_dir'], 'analysis.json')))
    t2 = time.time() - t0
    show(info2, t2, name + ' (Tempo Map, again)')
    bt2 = info2.get('beat_this') or {}
    check('%s: the second analysis read Beat This! from the cache (%.1f s vs %.1f s)' % (name, t2, t1),
          bool(bt2) and all(v.get('cached') for v in bt2.values()) and set(bt2) == set(bt1))
print('RESULT pass %d fail %d' % (RES['pass'], RES['fail']))
