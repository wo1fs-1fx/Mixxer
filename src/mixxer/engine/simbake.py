"""v40: bake one of the FX Playlist simulation presets (viz/fxp_sims.py), in a Blender of its own.

Blender -b --factory-startup --disable-autoexec --python simbake.py -- <All.blend> <scene> <out_dir> <stamp.json>

Appends the scene from the package's all-in-one file (as it was made: its own frames, its own animation - the flows
going on and off, the tube lifting), points every fluid domain's cache at <out_dir>/<domain>, frees and bakes it
(Bake All: data, noise, mesh as the domain has them), and writes the stamp (what was baked, how long it took, how
many files) - the stamp is written last, so a bake that stopped half way has none and is baked again. Run it with
<out_dir> as the working folder: Mantaflow writes its noise tile there.
"""
import json
import os
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
LIB, SCENE, OUT, STAMP = argv[0], argv[1], argv[2], argv[3]
import bpy  # noqa: E402


def log(*a):
    print('MXSIMBAKE', *a, flush=True)


def main():
    os.makedirs(OUT, exist_ok=True)
    with bpy.data.libraries.load(LIB, link=False) as (src, dst):
        if SCENE not in src.scenes:
            raise RuntimeError('no scene %r in %s' % (SCENE, LIB))
        dst.scenes = [SCENE]
    sc = dst.scenes[0]
    for s in list(bpy.data.scenes):
        if s != sc:
            bpy.data.scenes.remove(s)
    vl = sc.view_layers[0]
    doms = [(o, m) for o in sc.objects for m in o.modifiers if m.type == 'FLUID' and m.fluid_type == 'DOMAIN']
    if not doms:
        raise RuntimeError('no fluid domain in %r' % SCENE)
    out = {'scene': SCENE, 'lib': os.path.basename(LIB), 'lib_size': os.path.getsize(LIB),
           'blender': bpy.app.version_string, 'domains': {}, 'frames': [sc.frame_start, sc.frame_end]}
    t_all = time.time()
    for dom, md in doms:
        d = md.domain_settings
        name = bpy.path.clean_name(dom.name)
        cdir = os.path.join(OUT, name)
        if os.path.isdir(cdir):
            shutil.rmtree(cdir)
        os.makedirs(cdir)
        if d.cache_type != 'ALL':           # (its update frees the cache folder: set it before the folder)
            d.cache_type = 'ALL'
        d.cache_directory = cdir
        t0 = time.time()
        for o in sc.objects:
            o.select_set(o == dom)
        vl.objects.active = dom
        log('baking', dom.name, d.domain_type, d.resolution_max, d.cache_frame_start, d.cache_frame_end)
        with bpy.context.temp_override(scene=sc, view_layer=vl, object=dom, active_object=dom,
                                       selected_objects=[dom], selected_editable_objects=[dom]):
            bpy.ops.fluid.free_all()
            r = bpy.ops.fluid.bake_all()
        files = {}
        for sub in sorted(os.listdir(cdir)):
            p = os.path.join(cdir, sub)
            if os.path.isdir(p):
                files[sub] = len([f for f in os.listdir(p) if not f.startswith('.')])
        nbytes = sum(os.path.getsize(os.path.join(dp, f)) for dp, _dn, fs in os.walk(cdir) for f in fs)
        out['domains'][dom.name] = {'dir': name, 'type': d.domain_type, 'resolution': d.resolution_max,
                                    'frames': [d.cache_frame_start, d.cache_frame_end], 'result': list(r),
                                    'secs': round(time.time() - t0, 1), 'files': files,
                                    'mb': round(nbytes / 1e6, 1)}
        log('baked', json.dumps(out['domains'][dom.name]))
    out['secs'] = round(time.time() - t_all, 1)
    tmp = STAMP + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(out, f, indent=1)
    os.replace(tmp, STAMP)
    log('DONE', out['secs'], 's')


try:
    main()
except Exception:
    log('ERROR', traceback.format_exc())
    sys.exit(1)
