"""Tool (not a test): v49's Color Corrections as short videos, for the review page's before/after slider (the user,
round 21: "can u render out quick test videos with the same slider effect"). For each base preset, a few seconds of the
song as the preset plays it are rendered once (defaults.apply, no Color Correction) as linear EXRs - the picture as the
grade leaves it at the compositor's 'MX VFX In'; then, with nothing else rendered (every object hidden from the render,
one sample), those frames go into 'MX VFX In' in its place and through each Color Correction on the Stereo Out, its
Amount driven by the song as it would be, as PNGs. 'NONE' is the same pass with no Color Correction: the before side.

Blender -b --factory-startup --python tool_v49_ccvid.py -- <src> <analysis_dir> <out_dir>
        [--bases SM_KINETICRAIN@30,SM_STEMRIVER@30] [--keys CC_A,CC_B|crt|all] [--secs 4] [--width 960] [--samples 32]

--keys crt: the CRT kind and the rebuilt X-Ray (the default); all: every listed one. Writes <out_dir>/<BASE>/_exr/,
<out_dir>/<BASE>/<CC>/00001.png ... and ccvid.json (what each shows, its frames and how long it took). The song's folder
is copied first (without its stems), so its own folder is never written to.
"""
import json
import os
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
OPT = {}
_rest = argv[3:]
i_ = 0
while i_ < len(_rest):
    a_ = _rest[i_]
    if a_.startswith('--'):
        k_, _, v_ = a_[2:].partition('=')
        if not v_ and i_ + 1 < len(_rest) and not _rest[i_ + 1].startswith('--'):
            v_ = _rest[i_ + 1]
            i_ += 1
        OPT[k_] = v_
    i_ += 1
sys.path.insert(0, SRC)
import bpy  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, '_cache')
if not os.path.exists(os.path.join(AD, 'analysis.json')):
    shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', 'stems', 'analyses',
                                                         '_camstrip', '_shots'), dirs_exist_ok=True)
RES_P = os.path.join(OUT, 'ccvid.json')
res = {'items': {}, 'errors': [], 'bases': {}}


def log(*a):
    print('MXCCV', *a, flush=True)


def save():
    with open(RES_P, 'w') as fh:
        json.dump(res, fh, indent=1)


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, defaults, output, vfx, vfxpresets
    from mixxer.viz import groups, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    fps = int(info['fps'])
    start = int(ctrl.get('mx_start', sc.frame_start)) if ctrl is not None else sc.frame_start
    bases = []
    for it in (OPT.get('bases') or 'SM_KINETICRAIN@30,SM_STEMRIVER@30').split(','):
        k, _, s = it.partition('@')
        bases.append((k, float(s or 30)))
    kk = OPT.get('keys', 'crt')
    keys = (list(vfxpresets.CC_ORDER) if kk == 'all' else
            list(dict(vfxpresets.CC_GROUPS).get('CRT', [])) + ['CC_XRAY'] if kk == 'crt' else kk.split(','))
    width = int(OPT.get('width', 960))
    n = max(int(round(float(OPT.get('secs', 4)) * fps)), 1)
    r = sc.render
    for base, secs in bases:
        t_b = time.time()
        defaults.apply(base, sc)
        vfxpresets.clear('master', cc=True)
        vfx.sync(sc)
        f0 = start + int(round(secs * fps))
        bdir = os.path.join(OUT, base)
        edir = os.path.join(bdir, '_exr')
        os.makedirs(edir, exist_ok=True)
        output._set(r.image_settings, 'media_type', 'IMAGE')
        r.image_settings.file_format = 'OPEN_EXR'
        r.image_settings.color_depth = '16'
        r.image_settings.color_mode = 'RGBA'
        r.resolution_x, r.resolution_y, r.resolution_percentage = width, int(round(width * 9 / 16)), 100
        sc.eevee.taa_render_samples = int(OPT.get('samples', 32))
        # ---- the base, once: the picture as the grade leaves it, at 'MX VFX In'
        nt = sc.compositing_node_group
        N, L = nt.nodes, nt.links
        rin = N['MX VFX In']
        out_n = next(nd for nd in N if nd.bl_idname == 'NodeGroupOutput')
        keep_out = out_n.inputs[0].links[0].from_socket
        L.new(rin.outputs[0], out_n.inputs[0])
        for i in range(n):
            p = os.path.join(edir, '%05d.exr' % (i + 1))
            if not os.path.exists(p):
                sc.frame_set(f0 + i)
                r.filepath = p
                bpy.ops.render.render(write_still=True)
        L.new(keep_out, out_n.inputs[0])
        t_base = round(time.time() - t_b, 1)
        res['bases'][base] = {'label': defaults.PRESETS[base][0], 'secs': secs, 'frame': f0, 'frames': n, 'fps': fps,
                              'render_s': t_base}
        log(base, 'base frames', n, '%.1f s' % t_base)
        # ---- the passes: those frames into 'MX VFX In', through each Color Correction
        hidden = {o.name: o.hide_render for o in bpy.data.objects}
        for o in bpy.data.objects:
            o.hide_render = True
        samples = sc.eevee.taa_render_samples
        sc.eevee.taa_render_samples = 1
        keep_in = rin.inputs[0].links[0].from_socket
        img = bpy.data.images.load(os.path.join(edir, '00001.exr'), check_existing=False)
        img.source = 'SEQUENCE'
        inode = N.new('CompositorNodeImage')
        inode.name = 'MX CCV Frames'
        inode.image = img
        inode.frame_duration = n
        inode.frame_start = f0
        inode.frame_offset = 0
        L.new(inode.outputs['Image'], rin.inputs[0])
        r.image_settings.file_format = 'PNG'
        r.image_settings.color_mode = 'RGB'
        r.image_settings.color_depth = '8'
        for k in ['NONE'] + keys:
            try:
                t0 = time.time()
                if k == 'NONE':
                    vfxpresets.clear('master', cc=True)
                    vfx.sync(sc)
                else:
                    vfxpresets.apply(k)
                kdir = os.path.join(bdir, k)
                os.makedirs(kdir, exist_ok=True)
                for i in range(n):
                    sc.frame_set(f0 + i)
                    r.filepath = os.path.join(kdir, '%05d.png' % (i + 1))
                    bpy.ops.render.render(write_still=True)
                dt = round(time.time() - t0, 2)
                res['items']['%s_%s' % (base, k)] = {'base': base, 'cc': k, 'dir': '%s/%s' % (base, k), 'frames': n,
                                                    'secs': dt, 'label': vfxpresets.PRESETS[k][0] if k != 'NONE'
                                                    else 'As it was'}
                log(base, k, '%d frames %.1f s' % (n, dt))
            except Exception:
                res['errors'].append((base, k, traceback.format_exc()))
                log('ERROR', base, k, traceback.format_exc()[-300:])
            save()
        vfxpresets.clear('master', cc=True)
        vfx.sync(sc)
        L.new(keep_in, rin.inputs[0])
        N.remove(inode)
        bpy.data.images.remove(img)
        sc.eevee.taa_render_samples = samples
        for o in bpy.data.objects:
            o.hide_render = hidden.get(o.name, o.hide_render)
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
save()
log('DONE %d items, %d errors' % (len(res['items']), len(res['errors'])))
