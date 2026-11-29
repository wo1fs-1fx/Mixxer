"""Bring the Mixxer template's startup.blend up to date without building it again: its Studio loses the Scope under
the Shots view (mixxer.workspace.drop_scope, v18), so a new song opens with the Shots view in the whole column under
the monitor. The file is opened as Mixxer opens it (its load handlers run) and saved again with nothing else changed;
a copy of it as it was goes into the backup folder first.

Blender --factory-startup --python patch_startup.py -- <src> <startup.blend> <backup folder>

Run it WITHOUT -b (it opens a Blender window for a few seconds): areas can only be joined on screen.
"""
import os
import shutil
import sys
import time

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, BLEND, BAK = argv[0], argv[1], argv[2]
sys.path.insert(0, SRC)
import bpy  # noqa: E402

os.makedirs(BAK, exist_ok=True)
COPY = os.path.join(BAK, 'startup_pre_v18_%s.blend' % time.strftime('%Y%m%d_%H%M%S'))
shutil.copy2(BLEND, COPY)
print('PATCH backup', COPY, flush=True)

import mixxer  # noqa: E402
mixxer.register()
from mixxer import workspace  # noqa: E402

ST = {'phase': 'open', 'n': 0, 'main': None, 't0': time.time()}


def log(*a):
    print('PATCH', *a, flush=True)


def scope_modes(w):
    out = []
    for a in w.screen.areas:
        t = getattr(a.spaces.active, 'node_tree', None) if a.type == 'NODE_EDITOR' else None
        if t is not None and getattr(t, 'bl_idname', '') == 'MixxerScopeTree':
            out.append((t.name, t.mx_mode, a.x, a.y, a.width, a.height))
    return out


def nudge(w):
    ST['n'] += 1
    try:
        w.event_simulate('MOUSEMOVE', 'NOTHING', x=300 + ST['n'] % 7, y=300)
    except Exception:
        pass


def quit_(code=0):
    def q():
        try:
            with bpy.context.temp_override(window=bpy.context.window_manager.windows[0]):
                bpy.ops.wm.quit_blender()
        except Exception as e:
            log('quit:', e)
            os._exit(code)
        return None
    bpy.app.timers.register(q, first_interval=0.3)


def tick():
    try:
        return _tick()
    except Exception:
        import traceback
        traceback.print_exc()
        log('PATCH_FAILED')
        quit_(3)
        return None


def _tick():
    if time.time() - ST['t0'] > 120:
        log('PATCH_TIMEOUT', ST['phase'])
        quit_(3)
        return None
    wm = bpy.context.window_manager
    w = wm.windows[0] if wm and wm.windows else None
    ph = ST['phase']
    if ph == 'open':
        ST['phase'] = 'loaded'
        bpy.ops.wm.open_mainfile(filepath=BLEND, load_ui=True)
        return 0.5
    if w is None:
        return 0.2
    if ph == 'loaded':
        ST['main'] = w.workspace.name if w.workspace else 'Mixxer'
        studio = bpy.data.workspaces.get(workspace.STUDIO)
        log('opened', bpy.data.filepath, 'workspace', ST['main'], 'studio', studio is not None)
        if studio is None:
            log('PATCH_DONE no Studio in the file: nothing to do')
            quit_(0)
            return None
        w.workspace = studio
        ST['phase'] = 'studio'
        return 0.3
    if ph == 'studio':
        nudge(w)
        if w.workspace is None or w.workspace.name != workspace.STUDIO:
            return 0.2
        log('studio before', scope_modes(w))
        ws = w.workspace
        if workspace.SCOPE_GONE in ws.keys():
            del ws[workspace.SCOPE_GONE]          # (look again whatever a session before said)
        ST['phase'] = 'drop'
        return 0.3
    if ph == 'drop':
        nudge(w)
        r = workspace.drop_scope(w, log=log)
        if r is None:
            return 0.2
        ST['phase'] = 'check'
        return 0.5
    if ph == 'check':
        nudge(w)
        after = scope_modes(w)
        log('studio after', after)
        if any(m == 'SCOPE' for _n, m, _x, _y, _w, _h in after):
            log('PATCH_FAILED the Scope is still there')
            quit_(3)
            return None
        ws = w.workspace
        ws[workspace.SCOPE_GONE] = 1
        w.workspace = bpy.data.workspaces.get(ST['main']) or w.workspace
        ST['phase'] = 'back'
        return 0.3
    if ph == 'back':
        nudge(w)
        if w.workspace is None or w.workspace.name != ST['main']:
            return 0.2
        bpy.ops.wm.save_as_mainfile(filepath=BLEND, compress=True)
        log('PATCH_DONE saved', BLEND, 'workspace', w.workspace.name)
        quit_(0)
        return None
    return None


if bpy.app.background:
    log('PATCH_FAILED no window (-b): run it without -b')
    sys.exit(3)
bpy.app.timers.register(tick, first_interval=1.0, persistent=True)
