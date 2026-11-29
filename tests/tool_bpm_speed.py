"""Probe: how long the scene takes to evaluate a frame (scene.frame_set: the animation, drivers and the visualiser's
nodes, no drawing) with Auto Shots of Machine Shots and of BPM Cameras, with and without the cameras' own beat
lights, and what each puts in the scene (F-curves, keys, drivers, the camera's clip range and lens).

Blender -b --factory-startup --python tool_bpm_speed.py -- <src> <analysis_dir> <out_dir>
"""
import json
import os
import shutil
import statistics
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
os.makedirs(OUT, exist_ok=True)
os.environ['MX_FAV_FILE'] = os.path.join(OUT, 'favourite_shots.json')     # (never the user's own favourites)
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', '_camstrip'))
rep = {'errors': [], 'phases': {}}


def log(*a):
    print('MXSPEED', *a, flush=True)


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, sectioncams as SCM, transport
    from mixxer.viz import groups, layers, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    sc.mixxer.cache_dir = os.path.join(OUT, 'shotcache')
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    layers.apply_look('RIBBONS')
    SCM.sync(sc)
    SCM.fit_subject(sc)
    st = sc.mixxer_shots
    secs = SCM.song_sections(sc)
    drop = next((s for s in secs if s['label'].lower().startswith('drop')), secs[len(secs) // 2])
    F0 = transport.frame_at(sc, float(drop['start']))
    FR = list(range(F0, F0 + 240))
    log('song', info.get('name'), 'drop at', F0, 'sections', [(s['label'], round(s['start'], 1)) for s in secs])

    def inventory():
        ids = []
        for coll in (bpy.data.objects, bpy.data.cameras, bpy.data.lights, bpy.data.materials, bpy.data.node_groups,
                     bpy.data.worlds, bpy.data.scenes, bpy.data.meshes, bpy.data.shape_keys):
            for idb in coll:
                ad = getattr(idb, 'animation_data', None)
                if ad is None:
                    continue
                n_fc = n_k = 0
                if ad.action is not None:
                    try:
                        fcs = list(bake._fcurves(idb))
                    except Exception:
                        fcs = []
                    n_fc = len(fcs)
                    n_k = sum(len(fc.keyframe_points) for fc in fcs)
                drv = list(ad.drivers)
                slow = [d.data_path for d in drv if d.driver.type == 'SCRIPTED' and not d.driver.is_simple_expression]
                ids.append((idb.name, type(idb).__name__, n_fc, n_k, len(drv), slow[:3], len(slow)))
        ids.sort(key=lambda r: -r[3])
        tot = dict(ids=len(ids), fcurves=sum(r[2] for r in ids), keys=sum(r[3] for r in ids),
                   drivers=sum(r[4] for r in ids), python_drivers=sum(r[6] for r in ids))
        cams = {}
        for name in ('CAM_MX_Shot', 'CAM_MX_ShotFlat', 'CAM_MX_ShotFisheye'):
            o = bpy.data.objects.get(name)
            if o is None:
                continue
            cd = o.data
            lens = [fc for fc in bake._fcurves(cd) if fc.data_path == 'lens'] if cd.animation_data else []
            lv = [k.co[1] for k in lens[0].keyframe_points] if lens else [cd.lens]
            loc = [fc for fc in bake._fcurves(o) if fc.data_path == 'location'] if o.animation_data else []
            dmax = 0.0
            if len(loc) == 3:
                xyz = np.array([[k.co[1] for k in fc.keyframe_points] for fc in loc])
                dmax = float(np.linalg.norm(xyz, axis=0).max())
            cams[name] = dict(clip=[round(cd.clip_start, 3), round(cd.clip_end, 1)], lens=[round(min(lv), 1),
                              round(max(lv), 1)], lens_keys=len(lv), dist_max=round(dmax, 1),
                              shift=[fc.data_path for fc in bake._fcurves(cd) if 'shift' in fc.data_path]
                              if cd.animation_data else [], dof=cd.dof.use_dof)
        return tot, ids[:8], cams

    def measure(name):
        for f in FR[:24]:
            sc.frame_set(f)
        ts = []
        for f in FR:
            t0 = time.perf_counter()
            sc.frame_set(f)
            ts.append(1000.0 * (time.perf_counter() - t0))
        tot, top, cams = inventory()
        lit = {}
        for it in st.blocks:
            lit[it.lights] = lit.get(it.lights, 0) + 1
        d = dict(ms_mean=round(statistics.mean(ts), 2), ms_median=round(statistics.median(ts), 2),
                 ms_p90=round(sorted(ts)[int(0.9 * len(ts))], 2), ms_max=round(max(ts), 2), blocks=len(st.blocks),
                 lights=lit, motion_blur=sc.render.use_motion_blur, totals=tot, top=top, cams=cams,
                 lights_objects=sum(1 for o in bpy.data.objects if o.type == 'LIGHT'))
        rep['phases'][name] = d
        log('PHASE', name, json.dumps(d))

    def lights_off():
        g0 = SCM._GUARD['on']
        SCM._GUARD['on'] = True
        try:
            for it in st.blocks:
                it.lights = 'OFF'
        finally:
            SCM._GUARD['on'] = g0
        SCM.apply(sc, wait=True)

    measure('no_cameras')
    t0 = time.time()
    SCM.auto_fill(sc, overwrite=True, kind='MACHINE', wait=True)
    SCM.apply(sc, wait=True)
    log('machine auto shots in %.1f s' % (time.time() - t0))
    measure('machine')
    lights_off()
    measure('machine_no_lights')
    t0 = time.time()
    SCM.auto_fill(sc, overwrite=True, kind='BPM', wait=True)
    SCM.apply(sc, wait=True)
    log('bpm auto shots in %.1f s' % (time.time() - t0))
    measure('bpm')
    lights_off()
    measure('bpm_no_lights')
    # the same BPM camera keys a frame apart instead of every half frame (does the number of keys matter?)
    cam = bpy.data.objects.get('CAM_MX_Shot')
    if cam is not None:
        for idb in (cam, cam.data):
            for fc in bake._fcurves(idb):
                kp = fc.keyframe_points
                n = len(kp)
                co = np.empty(2 * n, np.float32)
                kp.foreach_get('co', co)
                ip = np.empty(n, np.int32)
                kp.foreach_get('interpolation', ip)
                keep = np.abs(co[0::2] - np.round(co[0::2])) < 1e-3
                if keep.all():
                    continue
                co2 = co.reshape(n, 2)[keep].ravel()
                ip2 = ip[keep]
                kp.clear()
                kp.add(len(ip2))
                kp.foreach_set('co', co2)
                kp.foreach_set('interpolation', ip2)
                fc.update()
        measure('bpm_no_lights_whole_frame_keys')
except Exception:
    rep['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
with open(os.path.join(OUT, 'speed.json'), 'w') as f:
    json.dump(rep, f, indent=1)
log('DONE', 'errors', len(rep['errors']))
