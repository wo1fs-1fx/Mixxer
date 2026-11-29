"""Background probe: can a workspace's areas be retyped without a window (for building the Studio workspace)?
Blender -b --factory-startup --python bl_probe_workspace.py"""
import bpy, traceback
def log(*a): print('MXWS', *a, flush=True)
class MixxerProbeTree(bpy.types.NodeTree):
    bl_idname = 'MixxerProbeTree'
    bl_label = 'Audio Scope'
    bl_icon = 'SOUND'
bpy.utils.register_class(MixxerProbeTree)
log('workspaces', [w.name for w in bpy.data.workspaces])
ws = bpy.data.workspaces.get('Animation')
for scr in ws.screens:
    log('screen', scr.name, [(a.type, a.ui_type, a.width, a.height, a.x, a.y) for a in scr.areas])
    for a in scr.areas:
        if a.type == 'VIEW_3D' and a.width > 900:
            try:
                a.type = 'NODE_EDITOR'
                log('retyped to', a.type)
                a.ui_type = 'MixxerProbeTree'
                log('ui_type', a.ui_type, a.spaces.active.tree_type)
            except Exception:
                log('FAIL', traceback.format_exc())
    log('after', [(a.type, a.ui_type) for a in scr.areas])
log('window', bpy.context.window, 'screen', bpy.context.screen)
