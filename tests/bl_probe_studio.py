"""Print the Studio workspace's areas as saved in a .blend:  Blender -b file.blend --python bl_probe_studio.py"""
import bpy
for ws in bpy.data.workspaces:
    for scr in ws.screens:
        for a in scr.areas:
            sp = a.spaces.active
            extra = ''
            if a.type == 'VIEW_3D':
                extra = 'shading=%s persp=%s header=%s overlays=%s' % (sp.shading.type, sp.region_3d.view_perspective,
                                                                      sp.show_region_header, sp.overlay.show_overlays)
            elif a.type == 'NODE_EDITOR':
                extra = 'tree=%s header=%s' % (sp.node_tree.name if sp.node_tree else None, sp.show_region_header)
            print('MXPROBE', ws.name, scr.name, a.type, a.ui_type, a.width, a.height, extra)
