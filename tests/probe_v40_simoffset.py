"""Probe (v40): can a baked fluid be played at another time by keying its domain's cache_frame_offset? Which way does
the offset go, does a key change what is read frame by frame, and does setting it from Python free the bake?

Blender -b --factory-startup --disable-autoexec --python probe_v40_simoffset.py -- <All.blend> <out_dir>
"""
import json
import os
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
LIB, OUT = argv[0], argv[1]
import bpy  # noqa: E402
import numpy as np  # noqa: E402

res = {'checks': {}, 'info': {}, 'errors': []}


def log(*a):
    print('MXPROBE', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


try:
    os.makedirs(OUT, exist_ok=True)
    os.chdir(OUT)
    with bpy.data.libraries.load(LIB, link=False) as (src, dst):
        dst.scenes = ['Fill a Shape with Smoke']
    sc = dst.scenes[0]
    for s in list(bpy.data.scenes):
        if s != sc:
            bpy.data.scenes.remove(s)
    win = bpy.context.window
    vl = sc.view_layers[0]
    dom = next(o for o in sc.objects for m in o.modifiers if m.type == 'FLUID' and m.fluid_type == 'DOMAIN')
    md = next(m for m in dom.modifiers if m.type == 'FLUID')
    d = md.domain_settings
    cdir = os.path.join(OUT, 'cache')
    if os.path.isdir(cdir):
        shutil.rmtree(cdir)
    os.makedirs(cdir)
    d.cache_directory = cdir
    d.cache_frame_start, d.cache_frame_end = 1, 40
    t0 = time.time()
    with bpy.context.temp_override(scene=sc, view_layer=vl, object=dom, active_object=dom, selected_objects=[dom]):
        bpy.ops.fluid.bake_all()
    res['info']['bake_s'] = round(time.time() - t0, 1)
    files = sorted(os.listdir(os.path.join(cdir, 'data')))
    res['info']['files'] = len(files)
    log('baked', res['info'])

    def dens(frame):
        sc.frame_set(frame)
        dg = vl.depsgraph or bpy.context.evaluated_depsgraph_get()
        ev = dom.evaluated_get(dg)
        g = np.asarray(ev.modifiers[md.name].domain_settings.density_grid[:], np.float64)
        return float(g.sum())
    base = {f: dens(f) for f in (5, 10, 20, 30, 40)}
    res['info']['density'] = base
    check('the bake reads back frame by frame (density grows)', base[10] > base[5] > 0 and base[30] > base[10],
          base)
    # set from Python: does it free the bake?
    d.cache_frame_offset = 10
    n_after = len(os.listdir(os.path.join(cdir, 'data'))) if os.path.isdir(os.path.join(cdir, 'data')) else 0
    res['info']['files_after_set'] = n_after
    check('setting the offset from Python keeps the bake on disk', n_after == len(files), n_after, len(files))
    v = dens(30)
    res['info']['offset10_frame30'] = v
    which = min(base, key=lambda f: abs(base[f] - v))
    res['info']['offset10_reads'] = which
    log('offset 10 at frame 30 reads like frame', which, v)
    d.cache_frame_offset = 0
    # keyed: an F-curve on the offset (made directly, no RNA update), frame 30 -> offset 20 (or -20)
    ad = dom.animation_data_create()
    act = bpy.data.actions.new('probe')
    ad.action = act
    slot = act.slots.new(id_type='OBJECT', name=dom.name)
    ad.action_slot = slot
    from bpy_extras.anim_utils import action_ensure_channelbag_for_slot
    fcs = action_ensure_channelbag_for_slot(act, slot).fcurves
    path = 'modifiers["%s"].domain_settings.cache_frame_offset' % md.name
    fc = fcs.new(path)
    sign = 1 if which == 20 else -1
    for f, off in ((1, 0), (29, 0), (30, 20 * sign), (35, 25 * sign), (40, 0)):
        k = fc.keyframe_points.insert(f, off)
        k.interpolation = 'CONSTANT'
    got = {f: dens(f) for f in (29, 30, 35, 40)}
    res['info']['keyed'] = got
    near = {f: min(base, key=lambda g: abs(base[g] - v)) for f, v in got.items()}
    res['info']['keyed_reads'] = near
    check('a keyed offset changes what is read, frame by frame (29 reads ~29/30, 30 reads 10, 35 reads 10)',
          near[30] == 10 and near[35] == 10, near)
    res['info']['sign'] = 'read = frame - offset' if which == 20 else 'read = frame + offset'
    res['info']['files_end'] = len(os.listdir(os.path.join(cdir, 'data')))
    check('the bake is still on disk at the end', res['info']['files_end'] == len(files))
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
json.dump(res, open(os.path.join(OUT, 'result.json'), 'w'), indent=1)
log('DONE', sum(res['checks'].values()), '/', len(res['checks']), 'errors', len(res['errors']))
