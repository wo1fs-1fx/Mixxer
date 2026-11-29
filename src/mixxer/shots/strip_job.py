"""The Studio's camera previews (camstrip.py), rendered in a background Blender: the scene's camera in Solid mode
(Workbench) at the frames it is given, into one image (an atlas) next to an index the Studio reads as it fills.

    Blender -b --factory-startup <copy of the scene.blend> --python strip_job.py -- <spec.json>

The .blend is a copy of the scene Mixxer wrote for this job (bpy.data.libraries.write): your own file is never
opened. The job sets its copy up for Solid previews (Workbench, Standard view, no compositing, the fog and other
bounds-only objects out of the picture, each material's viewport colour from its shader) and deletes the copy when
it is done.
"""
import json
import os
import sys
import time
import traceback

import bpy
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:]
SPEC = json.load(open(argv[0]))
OUT = SPEC['out_dir']
W, H, COLS = int(SPEC['w']), int(SPEC['h']), int(SPEC['cols'])
FRAMES = [int(f) for f in SPEC['frames']]
N = len(FRAMES)
ROWS = max(1, (N + COLS - 1) // COLS)
ATLAS = os.path.join(OUT, SPEC['atlas'])
INDEX = os.path.join(OUT, SPEC['index'])
TMP = os.path.join(OUT, '_tile_%s.png' % SPEC['sig'])
T0 = time.time()
ERR = []


def write_index(done, finished=False):
    d = dict(sig=SPEC['sig'], atlas=SPEC['atlas'], w=W, h=H, cols=COLS, rows=ROWS, n=N, done=done,
             finished=finished, frames=FRAMES, map=SPEC.get('map', {}), secs=round(time.time() - T0, 2),
             errors=ERR[:5], gen=SPEC.get('gen', 0))
    tmp = INDEX + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(d, f)
    os.replace(tmp, INDEX)


def _color_of(mat):
    """A material's colour for Solid mode, from its shader: a glow's emission colour, else its base colour (dark
    materials stay dark: the hidden-line surfaces and the wet floor), else an RGB node's; None if all are wired."""
    nt = mat.node_tree if mat.use_nodes else None
    if nt is None:
        return None
    emit = base = None

    def unlinked(n, name):
        s = n.inputs.get(name)
        return tuple(s.default_value)[:3] if s is not None and not s.is_linked and hasattr(s, 'default_value') \
            else None

    def strength(n, name):
        s = n.inputs.get(name)
        return 1.0 if s is None or s.is_linked else float(s.default_value)
    for n in nt.nodes:
        if n.bl_idname == 'ShaderNodeEmission':
            c = unlinked(n, 'Color')
            if c is not None and strength(n, 'Strength') > 0.0 and emit is None:
                emit = c
        elif n.bl_idname == 'ShaderNodeBsdfPrincipled':
            c = unlinked(n, 'Base Color')
            if c is not None and base is None:
                base = c
            e = unlinked(n, 'Emission Color')
            if e is not None and strength(n, 'Emission Strength') > 0.0 and max(e) > 0.05 and emit is None:
                emit = e
        elif n.bl_idname == 'ShaderNodeBsdfDiffuse':
            c = unlinked(n, 'Color')
            if c is not None and base is None:
                base = c
    c = emit if emit is not None and max(emit) > 0.05 else base
    if c is None:
        for n in nt.nodes:
            if n.bl_idname == 'ShaderNodeRGB':
                c = tuple(n.outputs[0].default_value)[:3]
                break
    return tuple(max(0.018, float(v)) for v in c) if c is not None else None


def _volume_only(o):
    """Objects whose materials are all volumes (fog): solid boxes in Solid mode, so they stay out."""
    mats = [s.material for s in getattr(o, 'material_slots', []) if s.material is not None]
    if not mats:
        return False
    for m in mats:
        nt = m.node_tree if m.use_nodes else None
        out = next((n for n in nt.nodes if n.bl_idname == 'ShaderNodeOutputMaterial'), None) if nt else None
        if out is None or out.inputs['Surface'].is_linked or not out.inputs['Volume'].is_linked:
            return False
    return True


def setup(sc):
    r = sc.render
    r.engine = 'BLENDER_WORKBENCH'
    r.resolution_x, r.resolution_y, r.resolution_percentage = W, H, 100
    r.pixel_aspect_x = r.pixel_aspect_y = 1.0
    r.film_transparent = False
    r.use_compositing = False
    r.use_sequencer = False
    r.use_motion_blur = False
    r.use_border = False
    try:
        r.use_stamp = False
    except Exception:
        pass
    try:
        r.image_settings.media_type = 'IMAGE'         # (a song's output preset is a video: MP4 or ProRes)
    except Exception:
        pass
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGB'
    r.image_settings.color_depth = '8'
    vs = sc.view_settings
    try:
        vs.view_transform = 'Standard'
        vs.look = 'None'
    except Exception:
        pass
    vs.exposure, vs.gamma = 0.0, 1.0
    sh = sc.display.shading
    sh.light = 'STUDIO'
    sh.color_type = 'MATERIAL'
    sh.show_shadows = False
    try:
        sh.show_cavity = True
        sh.cavity_type = 'WORLD'
    except Exception:
        pass
    try:
        sc.display.render_aa = '8'
    except Exception:
        pass
    w = sc.world or bpy.data.worlds.new('MX_StripWorld')
    sc.world = w
    w.color = (0.026, 0.026, 0.03)              # Blender's dark viewport grey (about 0.18 on screen)
    for m in bpy.data.materials:
        c = _color_of(m)
        if c is not None:
            m.diffuse_color = (c[0], c[1], c[2], 1.0)
    for o in sc.objects:
        if o.type in ('LIGHT', 'CAMERA', 'EMPTY', 'SPEAKER', 'LIGHT_PROBE', 'LATTICE', 'ARMATURE'):
            continue
        if o.display_type in ('BOUNDS', 'WIRE') or o.name.startswith(('MX_DATA', 'AUDIO_CTRL')) or _volume_only(o):
            o.hide_render = True


def main():
    sc = bpy.data.scenes.get(SPEC.get('scene', '')) or bpy.data.scenes[0]
    try:
        bpy.context.window.scene = sc
    except Exception:
        pass
    setup(sc)
    marks = sorted((m.frame, m.camera) for m in sc.timeline_markers if m.camera is not None)
    base_cam = sc.camera

    def cam_at(f):
        best = None
        for fr, cam in marks:
            if fr <= f:
                best = cam
        return best or base_cam

    atlas = np.zeros((ROWS * H, COLS * W, 4), dtype=np.float32)
    atlas[..., 3] = 1.0
    img = bpy.data.images.new('MX_Strip_Atlas', COLS * W, ROWS * H, alpha=False)
    try:
        img.colorspace_settings.name = 'sRGB'
    except Exception:
        pass
    last_save = 0.0

    def save(done, finished=False):
        img.pixels.foreach_set(atlas.ravel())
        tmp = ATLAS[:-4] + '_tmp.jpg'
        img.filepath_raw = tmp
        img.file_format = 'JPEG'
        try:
            img.save(filepath=tmp, quality=88)
        except TypeError:
            img.save()
        os.replace(tmp, ATLAS)
        write_index(done, finished)

    write_index(0)
    for i, f in enumerate(FRAMES):
        try:
            sc.frame_set(f)
            cam = cam_at(f)
            if cam is not None and sc.camera != cam:
                sc.camera = cam
            sc.render.filepath = TMP
            bpy.ops.render.render(write_still=True, scene=sc.name)
            im = bpy.data.images.load(TMP, check_existing=False)
            try:
                px = np.empty(W * H * 4, dtype=np.float32)
                im.pixels.foreach_get(px)
            finally:
                bpy.data.images.remove(im)
            r, c = divmod(i, COLS)
            atlas[r * H:(r + 1) * H, c * W:(c + 1) * W, :] = px.reshape(H, W, 4)
        except Exception:
            ERR.append('frame %d: %s' % (f, traceback.format_exc().strip().splitlines()[-1]))
        now = time.time()
        # the first frames show quickly, then a save every second or so
        if i + 1 in (4, 12) or now - last_save > 1.2 or i + 1 == N:
            save(i + 1, finished=(i + 1 == N))
            last_save = now
    try:
        os.remove(TMP)
    except OSError:
        pass
    print('MXSTRIP done %d frames in %.1f s (%.0f ms a frame), %d errors' % (N, time.time() - T0,
                                                                          1000.0 * (time.time() - T0) / max(N, 1),
                                                                          len(ERR)), flush=True)


try:
    main()
except Exception:
    ERR.append(traceback.format_exc())
    print('MXSTRIP failed', traceback.format_exc(), flush=True)
    try:
        write_index(0, finished=True)
    except Exception:
        pass
finally:
    if SPEC.get('delete_blend'):
        try:
            os.remove(bpy.data.filepath)
        except OSError:
            pass
