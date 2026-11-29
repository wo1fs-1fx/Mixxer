"""Why do Visual FX drivers stop working after one is removed? Prints the compositor's drivers after each step.

Blender -b --factory-startup --python bl_vfx_drivers.py -- <src> <analysis_dir> <out_dir>"""
import os
import shutil
import sys
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
sys.path.insert(0, SRC)
import bpy  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp'))


def log(*a):
    print('MXDRV', *a, flush=True)


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, fx, vfx
    from mixxer.viz import groups, layers, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    layers.apply_look('RIBBONS')
    ac = bpy.data.objects['AUDIO_CTRL']
    F = 1105
    sc.frame_set(F)
    log('kick at F', ac.get('kick'))
    nt = vfx.comp_tree(sc)

    def dump(tag):
        sc.frame_set(F - 1)
        sc.frame_set(F)
        ad = nt.animation_data
        log('---', tag, 'drivers', len(ad.drivers) if ad else 0)
        for n in nt.nodes:
            if n.name.startswith('MXV '):
                log('  node', n.name, 'Amount', round(float(n.inputs['Amount'].default_value), 3),
                    'path', n.inputs['Amount'].path_from_id('default_value'))
        for fc in (ad.drivers if ad else []):
            d = fc.driver
            val = ''
            log('  ', fc.data_path, 'fc.valid', fc.is_valid, 'drv.valid', d.is_valid, 'expr', d.expression,
                'value', val, 'vars', [(v.name, v.targets[0].id and v.targets[0].id.name,
                                        v.targets[0].data_path) for v in d.variables])

    a = vfx.add('drums', 'rgb_split')
    dump('add rgb_split ' + a['id'])
    b = vfx.add('drums', 'glitch')
    dump('add glitch ' + b['id'])
    fx.remove(a['id'])
    vfx.sync(sc)
    dump('removed rgb_split')
    c = vfx.add('drums', 'pixelate')
    dump('add pixelate ' + c['id'])
    bpy.context.view_layer.update()
    dump('after view_layer.update')
    log('DONE')
except Exception:
    log('ERROR', traceback.format_exc())
