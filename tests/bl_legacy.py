"""Background test: an older file that used the DreamSequence camera (removed in v14) opens cleanly.

Blender -b --factory-startup --python bl_legacy.py -- <src> <out_dir>

Builds a file the way the DreamSequence camera left it (CAM_MX_Dream keyed, its markers, your own camera marker it had
taken, its settings), saves it, opens it again (Mixxer's load handler runs) and checks: the camera, its data and
action are gone, its markers too, your marker has its camera back, the scene looks through the orbit camera again, no
settings are left, the file on disk is unchanged (nothing is saved), a file without it is left alone, and nothing of
DreamSequence is left in Mixxer itself.
"""
import json
import os
import shutil
import sys
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, OUT = argv[0], argv[1]
sys.path.insert(0, SRC)
import bpy  # noqa: E402

os.makedirs(OUT, exist_ok=True)
res = {'errors': [], 'checks': {}}


def log(*a):
    print('MXLEGACY', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def camera(name, loc):
    o = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    return o


try:
    import mixxer
    mixxer.register()
    from mixxer import legacy
    # ------------------------------------------------------------------ nothing of it left in Mixxer
    pkg = os.path.join(SRC, 'mixxer')
    check('no DreamSequence in Mixxer: no module, no moves file, no settings, operator, panel or header button',
          not os.path.exists(os.path.join(pkg, 'dreamcam.py')) and
          not os.path.exists(os.path.join(pkg, 'assets', 'dreamseq_moves.json')) and
          not hasattr(bpy.types.Scene, 'mixxer_dream') and not hasattr(bpy.types, 'MIXXER_PT_dream') and
          'dream_bake' not in dir(bpy.ops.mixxer) and
          not any('dreamcam' in getattr(f, '__module__', '') for f in bpy.types.VIEW3D_HT_header._dyn_ui_initialize()))
    # ------------------------------------------------------------------ a file the DreamSequence camera left behind
    # scene A: no camera markers of your own (the Dream camera ran the song, with its own markers)
    # scene B: your own camera markers (the orbit camera from frame 1, a cut to UserCam at 50), taken by it
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sa = bpy.context.scene
    sa.name = 'A'
    sb = bpy.data.scenes.new('B')
    rig = camera('CAM_Mixxer', (0.0, -12.0, 2.0))
    user = camera('UserCam', (6.0, -6.0, 1.0))
    dream = camera('CAM_MX_Dream', (2.0, -9.0, 3.0))
    for o in (rig, user, dream):
        sb.collection.objects.link(o)
    for f, x in ((1, 2.0), (120, -2.0)):
        dream.location.x = x
        dream.keyframe_insert('location', frame=f)
        dream.data.lens = 35.0 if f == 1 else 16.0
        dream.data.keyframe_insert('lens', frame=f)
    for sc in (sa, sb):
        sc.frame_start, sc.frame_end, sc.frame_current = 1, 240, 1
        m1 = sc.timeline_markers.new('cam ◆ Dream', frame=10)
        m1.camera = dream
        m2 = sc.timeline_markers.new('cam ◇ Orbit', frame=180)
        m2.camera = rig
        sc['mx_dream_markers'] = [m1.name, m2.name]
        sc['mixxer_dream'] = {'enabled': 1, 'move': 3, 'where': 1}
        sc.camera = dream
    sa.timeline_markers.new('intro', frame=1)                      # a marker without a camera: stays
    mo = sb.timeline_markers.new('orbit', frame=1)
    mc = sb.timeline_markers.new('cut', frame=50)
    mo.camera = mc.camera = dream                                  # (taken by the Dream camera while it was on)
    sb['mx_dream_saved'] = json.dumps({'orbit@1': 'CAM_Mixxer', 'cut@50': 'UserCam'})
    n_act = len(bpy.data.actions)
    path = os.path.join(OUT, 'old_dream.blend')
    bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
    mtime = os.path.getmtime(path)
    # ------------------------------------------------------------------ open it: Mixxer's load handler cleans it
    bpy.ops.wm.open_mainfile(filepath=path)
    sa, sb = bpy.data.scenes['A'], bpy.data.scenes['B']
    check('opening it: the DreamSequence camera, its camera data and its keys are gone',
          bpy.data.objects.get('CAM_MX_Dream') is None and bpy.data.cameras.get('CAM_MX_Dream') is None and
          len(bpy.data.actions) < n_act and not [a for a in bpy.data.actions if a.name.startswith('CAM_MX_Dream')],
          [o.name for o in bpy.data.objects], [a.name for a in bpy.data.actions], n_act)
    na, nb = [m.name for m in sa.timeline_markers], [m.name for m in sb.timeline_markers]
    check('... its markers too, your own markers stay', na == ['intro'] and sorted(nb) == ['cut', 'orbit'], na, nb)
    cams = []
    for sc, f in ((sa, 1), (sa, 100), (sb, 1), (sb, 60)):
        sc.frame_set(f)
        cams.append(sc.camera.name if sc.camera else None)
    check('... a scene without camera markers of yours looks through Mixxer\'s orbit camera again',
          cams[:2] == ['CAM_Mixxer', 'CAM_Mixxer'], cams[:2])
    check('... your own camera markers have their cameras back (the orbit camera, then UserCam at the cut)',
          cams[2:] == ['CAM_Mixxer', 'UserCam'], cams[2:])
    check('... and no DreamSequence settings are left', not [k for sc in (sa, sb) for k in sc.keys() if 'dream' in k])
    disk = os.path.join(OUT, 'old_dream_on_disk.blend')
    shutil.copyfile(path, disk)                     # (a library can't be the open file itself)
    with bpy.data.libraries.load(disk) as (src, _):
        on_disk = list(src.objects)
    check('nothing was saved: the file on disk is as it was', 'CAM_MX_Dream' in on_disk and
          os.path.getmtime(path) == mtime, on_disk)
    # ------------------------------------------------------------------ a file without it is left alone
    before = [(sc.name, sorted((m.name, m.frame, m.camera.name if m.camera else '') for m in sc.timeline_markers),
               sc.camera.name if sc.camera else '') for sc in bpy.data.scenes]
    n = legacy.clean()
    after = [(sc.name, sorted((m.name, m.frame, m.camera.name if m.camera else '') for m in sc.timeline_markers),
              sc.camera.name if sc.camera else '') for sc in bpy.data.scenes]
    check('a file without it: nothing to do, nothing changed', n == 0 and before == after, n)
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
with open(os.path.join(OUT, 'result.json'), 'w') as fh:
    json.dump(res, fh, indent=1)
ok = sum(res['checks'].values())
log('RESULT %d/%d checks, %d errors' % (ok, len(res['checks']), len(res['errors'])))
