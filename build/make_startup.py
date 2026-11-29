"""Build the Mixxer app template's startup.blend.

Blender --factory-startup --python make_startup.py -- <src> <out startup.blend>

The transparent template: the Waveform Ribbons look on the Transparent set (no background, floor or fog: the
visualizers on alpha, rendered as ProRes 4444 with alpha), the beat camera and the post grade, waiting for a song, workspaces trimmed to Mixxer / Nodes / Post, the 3D view in camera + rendered shading
with the Mixxer sidebar tab open, and the Studio workspace (Logic-style tracks, mixer, LCD).

Run it WITHOUT -b (it opens a Blender window for a few seconds): the Studio's editors can only be built on screen.
"""
import os
import sys

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, OUT = argv[0], argv[1]
sys.path.insert(0, SRC)
import bpy  # noqa: E402

import mixxer  # noqa: E402
mixxer.register()
from mixxer.viz import groups, layers, scene as stage  # noqa: E402

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
for c in list(bpy.data.collections):
    bpy.data.collections.remove(c)
for me in list(bpy.data.meshes):
    if me.users == 0:
        bpy.data.meshes.remove(me)

keep = {'Layout': 'Mixxer', 'Geometry Nodes': 'Nodes', 'Compositing': 'Post'}
drop = [ws for ws in bpy.data.workspaces if ws.name not in keep]
bpy.data.batch_remove(drop)
for k, v in keep.items():
    ws = bpy.data.workspaces.get(k)
    if ws:
        ws.name = v

sc = bpy.context.scene
sc.name = 'Mixxer'
sc.frame_start, sc.frame_end, sc.frame_current = 1, 240, 1
stage.build_stage('BLOOD', 24)
groups.ensure_all()
layers.apply_look('RIBBONS')
from mixxer.viz import envs  # noqa: E402
envs.apply_env('TRANSPARENT')        # the default file is the transparent template: visualizers on alpha
sc.mixxer.status = ''

for scr in bpy.data.screens:
    for a in scr.areas:
        if a.type == 'VIEW_3D':
            sp = a.spaces.active
            sp.shading.type = 'RENDERED'
            sp.show_region_ui = False
            sp.show_region_toolbar = False
            sp.show_gizmo = False
            sp.overlay.show_overlays = False
            sp.region_3d.view_perspective = 'CAMERA'
            sp.lock_camera = False
            for r in a.regions:
                if r.type == 'UI':
                    try:
                        r.active_panel_category = 'Mixxer'
                    except Exception:
                        pass  # read-only in 5.x: the sidebar opens on its first tab, which is Mixxer's
        elif a.type == 'DOPESHEET_EDITOR':
            try:
                a.spaces.active.ui_mode = 'TIMELINE'
            except Exception:
                pass
# ---------------------------------------------------------------- Studio: Logic's control bar, tracks, mixer, inspector
# Blender switches workspaces between event-loop iterations and only builds editors in areas that are on screen, so
# the Studio is laid out in a real window (run this script without -b): timers duplicate the Mixxer workspace, lay
# the copy out (mixxer.workspace.layout_studio), switch back to Mixxer, save and quit.
from mixxer import workspace  # noqa: E402


def _finish(ok=True):
    try:
        for w in bpy.context.window_manager.windows:
            for a in w.screen.areas:
                if a.type == 'PROPERTIES':
                    a.spaces.active.context = 'SCENE'
        print('workspaces:', [w.name for w in bpy.data.workspaces], 'studio ok' if ok else 'STUDIO FAILED')
        st = bpy.data.workspaces.get('Studio')
        if st is not None:
            for scr in st.screens:
                print('studio screen:', [(a.type, a.ui_type, a.width, a.height) for a in scr.areas])
        bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
        print('STARTUP_DONE', OUT, 'studio' if ok else 'no studio', flush=True)
    except Exception:
        import traceback
        traceback.print_exc()
    finally:
        bpy.app.timers.register(_quit, first_interval=0.3)


def _quit():
    try:
        with bpy.context.temp_override(window=bpy.context.window_manager.windows[0]):
            bpy.ops.wm.quit_blender()
    except Exception as e:
        print('quit:', e, flush=True)
        os._exit(0)
    return None


def _watchdog():
    print('STARTUP_TIMEOUT', flush=True)
    os._exit(3)


_MAIN = {'step': None, 'done': False}


def _start_studio():
    win = bpy.context.window_manager.windows[0]
    if win.workspace.name != 'Mixxer':
        win.workspace = bpy.data.workspaces['Mixxer']
        return 0.1
    if not _MAIN['done']:
        # the 3D view's sidebar is gone: the Properties editor (Mixxer's music tab) gets a wider column instead
        if _MAIN['step'] is None:
            _MAIN['step'] = workspace.layout_main(win, 0.27)
        try:
            if not _MAIN['step']():
                return 0.1
        except Exception:
            import traceback
            traceback.print_exc()
        _MAIN['done'] = True
        print('Mixxer workspace:', [(a.type, a.width, a.height) for a in win.screen.areas], flush=True)
        for a in win.screen.areas:
            if a.type == 'VIEW_3D':
                sp = a.spaces.active
                sp.shading.type = 'RENDERED'
                sp.show_region_ui = False
                sp.show_region_toolbar = False
                sp.show_gizmo = False
                sp.overlay.show_overlays = False
                sp.region_3d.view_perspective = 'CAMERA'
        return 0.3
    workspace.build_studio(win, done=_finish, back_to_main=True)
    return None


if bpy.app.background:
    print('make_startup: no window (-b), so no Studio workspace; run without -b to build it')
    _finish(False)
else:
    bpy.app.timers.register(_start_studio, first_interval=0.5)
    bpy.app.timers.register(_watchdog, first_interval=90.0)
