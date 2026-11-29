"""Make the Lights' golden fixture from the Beat Lights lab: every approved plan (78: 23 templates and 3 kits at 60,
120 and 240) rebuilt with the lab's engine and checked against the approved clip's data first, then written to
tests/fixtures/beatlights_golden.json; the review band goes in as tests/beatlights_band.py (not bl_audio.py: Mixxer's
bl_ prefix means a Blender test).

    python3 make_lights_golden.py <lab> <tests dir>
"""
import json
import os
import shutil
import sys

LAB, TESTS = os.path.expanduser(sys.argv[1]), sys.argv[2]
sys.path.insert(0, os.path.join(LAB, 'lib'))
import beatlights as BL  # noqa: E402
import bl_audio as BA  # noqa: E402


def over_of(code, variant):
    v = variant or ''
    if code == 'L6' and 'depth' in v:                 # 'flutter depth 0.6 (the full flutter failed the flash meter)'
        return {'depth': float(v.split('depth ')[1].split()[0])}
    if code == 'L5' and 'every 2nd' in v:             # (if the meter ever refuses L5 on every beat at 240)
        return {'every_beat': False}
    return {}


golden = {}
for code in list(BL.CATALOG) + list(BL.KITS):
    for pace in (60, 120, 240):
        d = json.load(open(os.path.join(LAB, 'data', f'{code}_{pace:03d}.json')))
        s = BA.song(pace, 'drop' if code == 'L20' else 'band')
        p = BL.build(code, BL.Grid.steady(pace, bars=s['bars']), pace=pace, n=s['n_frames'], stems=s['stems'],
                     **over_of(code, d.get('variant')))
        hits = [[f + 1, k] for f, k in p.hits]
        assert hits == d['hits'] and (p.steps or []) == (d['steps'] or []) and p.report() == d['report'], (code, pace)
        golden[f'{code}_{pace}'] = dict(variant=d.get('variant'), hits=d['hits'], steps=d['steps'] or [],
                                        report=d['report'])
os.makedirs(os.path.join(TESTS, 'fixtures'), exist_ok=True)
json.dump(dict(engine=BL.VERSION, plans=golden), open(os.path.join(TESTS, 'fixtures', 'beatlights_golden.json'), 'w'))
shutil.copy(os.path.join(LAB, 'lib', 'bl_audio.py'), os.path.join(TESTS, 'beatlights_band.py'))
print(len(golden), 'approved plans rebuilt exactly')
