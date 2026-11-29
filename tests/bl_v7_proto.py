"""Prototype check for v7's new visualizers (MX Spline, MX Pyro): build, evaluate, render a few stills.

Blender -b --factory-startup --python bl_v7_proto.py -- <src> <analysis_dir> <out_dir> [what]
"""
import os
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
WHAT = argv[3] if len(argv) > 3 else 'all'
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache')
if not os.path.exists(AD):
    shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files'))


def log(*a):
    print('MXP7', *a, flush=True)


def warnings(o):
    m = o.modifiers[0]
    out = []
    for w in getattr(m, 'node_warnings', []) or []:
        out.append('%s: %s' % (getattr(w, 'type', ''), getattr(w, 'message', '')))
    return out


def volumes_of(o):
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for inst in dg.object_instances:
        if inst.is_instance and inst.parent is not None and inst.parent.original == o and \
                inst.object.type == 'VOLUME':
            v = inst.object.data
            try:
                v.grids.load()
            except Exception:
                pass
            out.append([(g.name, g.data_type) for g in v.grids])
    return out


def render(path, pct=50):
    sc = bpy.context.scene
    sc.render.resolution_percentage = pct
    sc.render.filepath = path
    sc.render.image_settings.file_format = 'PNG'
    t = time.time()
    bpy.ops.render.render(write_still=True)
    return time.time() - t


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, transport
    from mixxer.viz import envs, groups, layers, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    envs.apply_env('VOID')
    sc.eevee.taa_render_samples = 8
    z = np.load(os.path.join(AD, 'arrays.npz'))
    kick = z['ch_kick']
    drop = next((s['start'] for s in info['sections'] if s.get('drop_start')), 40.0)
    f0 = int(drop * info['fps']) + 30
    hits = [i for i in range(f0, f0 + 200) if kick[i] > 0.7 and kick[i - 1] < 0.5]
    fk = hits[0] + 1 if hits else f0
    log('kick frame', fk, 'hits', hits[:6])
    if WHAT in ('all', 'spline'):
        lay = layers.add_layer('SPLINE', 'Logo', loc=(0, 0, 0.6))
        sc.frame_set(fk)
        dg = bpy.context.evaluated_depsgraph_get()
        me = lay.evaluated_get(dg).data
        log('spline verts', len(me.vertices), 'warnings', warnings(lay))
        for mode in ('Waveform', 'Spectrum', 'Spikes', 'Glow'):
            layers.set_input(layers.viz_mod(lay), 'Mode', mode)
            sc.frame_set(fk)
            dg = bpy.context.evaluated_depsgraph_get()
            me = lay.evaluated_get(dg).data
            log('spline', mode, 'verts', len(me.vertices), warnings(lay))
            log('render', mode, '%.1fs' % render(os.path.join(OUT, 'spline_%s' % mode.lower())))
        layers.set_input(layers.viz_mod(lay), 'Mode', 'Waveform')
    if WHAT in ('all', 'pyro'):
        if WHAT == 'pyro':
            pass
        for o in list(layers.layer_objects()):
            o.hide_render = True
        py = layers.add_layer('PYRO', 'Pyro', loc=(0, 2.0, -1.6))
        for dt in (1, 4, 10, 24, 40):
            sc.frame_set(hits[0] + dt if hits else f0 + dt)
            log('pyro +%d' % dt, 'volumes', volumes_of(py), 'warnings', warnings(py))
            log('render pyro +%d' % dt, '%.1fs' % render(os.path.join(OUT, 'pyro_%02d' % dt)))
        m = layers.viz_mod(py)
        for style in ('Fireball', 'Smoke Jet'):
            layers.set_input(m, 'Style', style)
            sc.frame_set(hits[0] + 8 if hits else f0 + 8)
            log('pyro', style, volumes_of(py), warnings(py))
            log('render', style, '%.1fs' % render(os.path.join(OUT, 'pyro_%s' % style.split()[0].lower())))
    log('RESULT done')
except Exception:
    log('ERROR', traceback.format_exc())
