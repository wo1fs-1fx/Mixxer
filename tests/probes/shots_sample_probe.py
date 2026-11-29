"""Probe: sample a few Machine Shots in this background Blender and report loops, cuts and timings.

    Blender -b --factory-startup --enable-autoexec --python shots_sample_probe.py -- <src> <out_dir> [codes...]
"""
import json
import os
import sys
import time

a = sys.argv[sys.argv.index('--') + 1:]
SRC, OUT = a[0], a[1]
codes = a[2:] or ['O1', 'O2b-4', 'A16', 'H2', 'M120-16', 'C15-10', 'X1', 'A38-3', 'M240-9', 'A36-1', 'P1', 'T4']
sys.path.insert(0, os.path.join(SRC, 'mixxer', 'shots'))
import sample_job as SJ  # noqa: E402
import msk_kit.catalog as CAT  # noqa: E402
import msk_kit.shotlab as SL  # noqa: E402

os.makedirs(OUT, exist_ok=True)
print('kit', SL.KIT_VERSION, 'catalog', len(CAT.SHOTS))
lib = json.load(open(os.path.join(SRC, 'mixxer', 'shots', 'library.json')))
missing = [s['code'] for s in lib['shots'] if s['code'] not in CAT.SHOTS]
print('library codes not in the catalog:', missing)
for c in codes:
    spec = CAT.SHOTS[c]
    box = SL.BOX[SL.NEWEST.get(spec['machine'], spec['machine'])] if spec['machine'] in SL.BOX or \
        SL.NEWEST.get(spec['machine']) in SL.BOX else (2.756, 0.936, 1.42)
    t0 = time.time()
    try:
        r = SJ.sample(c, box, 8)
    except Exception as e:
        import traceback
        traceback.print_exc()
        print('FAIL', c, e)
        continue
    json.dump(r, open(os.path.join(OUT, c + '.json'), 'w'))
    rows = r['rows']
    print('SHOT %-8s machine %-8s n=%3d loop=%-5s cuts=%-3d ortho=%s dof=%s lens %.0f-%.0f mb=%s  %.2f s (build %.2f)'
          % (c, spec['machine'], r['n'], r['loop'], len(r['cuts']), r['ortho'], r['dof'],
             min(x[7] for x in rows), max(x[7] for x in rows), r['mb'], time.time() - t0, r['build_s']))
    if r['cuts']:
        print('   cuts at', r['cuts'][:24])
print('PROBE_DONE')
