"""Probe: a turntable (O1) on 1½ bars a lap - the camera's angle round the subject along the first laps.

Blender -b --factory-startup --python lap_probe.py -- <src> <analysis_dir> <out_dir>
"""
import math
import os
import shutil
import sys

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
sys.path.insert(0, SRC)
import bpy  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files'))
import mixxer  # noqa: E402
mixxer.register()
from mixxer import bake, sectioncams as SCM, transport  # noqa: E402
from mixxer.viz import groups, layers, scene as stage  # noqa: E402
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
sc = bpy.context.scene
sc.mixxer.cache_dir = os.path.join(OUT, 'shotcache')
info, ctrl, data = bake.bake(sc, AD)
groups.ensure_all(force=True)
stage.build_stage('BLOOD', info['fps'])
layers.apply_look('RIBBONS')
base, heading, size = SCM.fit_subject(sc)
st = sc.mixxer_shots
SCM.sync(sc)
_s, b0_, b1_ = SCM._section_spans(sc)[0]
uid_ = SCM.add_block(sc, b0_, b1_, dict(shot='O1'), select_it=False)
for N in (2.0, 1.5, 1.0):
    SCM._GUARD['on'] = True
    it = SCM.by_uid(sc, uid_)[1]
    it.shot = 'O1'
    it.lap_auto = False
    it.lap = N
    SCM._GUARD['on'] = False
    SCM.apply(sc, wait=True)
    cam = bpy.data.objects[SCM.CAM]
    B0, NN, Be = SCM.lap_info(sc, uid_)
    G = SCM.grid(sc)
    rows = []
    prev = None
    tot = 0.0
    for k in range(13):
        B = B0 + k * 0.125
        f = float(G.frame(G.time_at_bar(B)))
        sc.frame_set(int(f), subframe=f - int(f))
        p = cam.matrix_world.translation
        a = math.degrees(math.atan2(p.y - base[1], p.x - base[0]))
        if prev is not None:
            tot += ((a - prev) + 180.0) % 360.0 - 180.0
        prev = a
        rows.append((round(B - B0, 3), round(f, 2), round(a, 1), round(tot, 1), round(p.z, 2)))
    print('PROBE N', N, 'lap_info', round(B0, 3), NN, 'expect per 1/8 bar', round(45.0 / N, 2))
    for r in rows:
        print('PROBE   ', r)
