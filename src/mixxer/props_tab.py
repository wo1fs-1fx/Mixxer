"""The Mixxer tab in the Properties editor: a music icon at the top of the editor's tab column.

Blender's Python API can't add a new Properties tab, but the tab column is drawn by a Python panel
(PROPERTIES_PT_navigation_bar). Mixxer redraws that column: its own music-icon tab first, then Blender's tabs.
The Mixxer tab is the editor's Scene context: Mixxer's panels live there (bl_context = 'scene') and Blender's own
scene panels are hidden while Mixxer is running, so the Scene tab itself is not listed separately.
"""
import re

import bpy

_ORIG_DRAW = None
_HIDDEN = []          # (class, had_own_poll, original poll)
DATA_ICONS = {'MESH': 'MESH_DATA', 'CURVE': 'CURVE_DATA', 'SURFACE': 'SURFACE_DATA', 'META': 'META_DATA',
              'FONT': 'FONT_DATA', 'CURVES': 'CURVES_DATA', 'POINTCLOUD': 'POINTCLOUD_DATA',
              'VOLUME': 'VOLUME_DATA', 'GREASEPENCIL': 'OUTLINER_DATA_GREASEPENCIL', 'ARMATURE': 'ARMATURE_DATA',
              'LATTICE': 'LATTICE_DATA', 'EMPTY': 'EMPTY_DATA', 'LIGHT': 'LIGHT_DATA', 'LIGHT_PROBE':
              'OUTLINER_DATA_LIGHTPROBE', 'CAMERA': 'CAMERA_DATA', 'SPEAKER': 'OUTLINER_DATA_SPEAKER'}


def available_tabs(view):
    """The tabs Blender shows right now, in order (the enum is dynamic; its error message lists the valid ones)."""
    try:
        view.context = '__mixxer__'
    except TypeError as e:
        m = re.search(r'not found in \(([^)]*)\)', str(e))
        if m:
            return [x.strip().strip("'\"") for x in m.group(1).split(',') if x.strip()]
    except Exception:
        pass
    return None


def nav_draw(self, context):
    layout = self.layout
    view = context.space_data
    try:
        if not view.show_properties_scene:
            view.show_properties_scene = True  # the Mixxer tab is the scene context
        tabs = available_tabs(view)
        if tabs is None or view.search_filter:
            raise RuntimeError
        layout.scale_x = 1.4
        layout.scale_y = 1.4
        col = layout.column(align=True)
        if 'SCENE' in tabs:
            col.prop_enum(view, 'context', 'SCENE', text='', icon='SOUND')
            col.separator(factor=1.2)
        icons = {i.identifier: i.icon for i in view.bl_rna.properties['context'].enum_items}
        ob = context.object
        for t in tabs:
            if t == 'SCENE':
                continue
            icon = icons.get(t, 'NONE')
            if t == 'DATA' and ob is not None:
                icon = DATA_ICONS.get(ob.type, icon)
            col.prop_enum(view, 'context', t, text='', icon=icon)
        sub = layout.row(align=True)
        sub.alignment = 'CENTER'
        sub.emboss = 'NONE'
        sub.scale_x = 0.8
        sub.scale_y = 0.8
        sub.separator(factor=0.7)
        sub.popover(panel='PROPERTIES_PT_visibility', text='', direction='HORIZONTAL')
    except Exception:
        layout.scale_x = 1.4
        layout.scale_y = 1.4
        col = layout.column(align=True)
        col.prop_enum(view, 'context', 'SCENE', text='', icon='SOUND')
        col.separator()
        _ORIG_DRAW(self, context)


def _scene_panels():
    seen, out = set(), []

    def walk(c):
        for sub in c.__subclasses__():
            if sub in seen:
                continue
            seen.add(sub)
            walk(sub)
            if getattr(sub, 'bl_space_type', None) == 'PROPERTIES' and getattr(sub, 'bl_context', None) == 'scene' \
                    and not getattr(sub, 'bl_idname', sub.__name__).startswith('MIXXER') \
                    and not getattr(sub, 'bl_parent_id', '') and getattr(sub, 'is_registered', False):
                out.append(sub)
    walk(bpy.types.Panel)
    return out


def _hidden_poll(cls, context):
    return False


def hide_scene_panels():
    """Blender's own Scene panels (Units, Gravity, Keying Sets ...) step aside in the Mixxer tab."""
    for cls in _scene_panels():
        children = [c for c in _all_panels() if getattr(c, 'bl_parent_id', '') == getattr(cls, 'bl_idname',
                                                                                             cls.__name__)]
        try:
            for c in children:
                bpy.utils.unregister_class(c)
            bpy.utils.unregister_class(cls)
            had = 'poll' in cls.__dict__
            _HIDDEN.append((cls, had, cls.__dict__.get('poll'), children))
            cls.poll = classmethod(_hidden_poll)
            bpy.utils.register_class(cls)
            for c in children:
                bpy.utils.register_class(c)
        except Exception as e:
            print('Mixxer: could not hide %s: %s' % (cls.__name__, e))


def _all_panels():
    out, seen = [], set()

    def walk(c):
        for sub in c.__subclasses__():
            if sub not in seen:
                seen.add(sub)
                out.append(sub)
                walk(sub)
    walk(bpy.types.Panel)
    return [c for c in out if getattr(c, 'is_registered', False)]


def restore_scene_panels():
    for cls, had, orig, children in reversed(_HIDDEN):
        try:
            for c in children:
                if c.is_registered:
                    bpy.utils.unregister_class(c)
            if cls.is_registered:
                bpy.utils.unregister_class(cls)
            if had:
                cls.poll = orig
            else:
                del cls.poll
            bpy.utils.register_class(cls)
            for c in children:
                bpy.utils.register_class(c)
        except Exception as e:
            print('Mixxer: could not restore %s: %s' % (cls.__name__, e))
    _HIDDEN.clear()


def show_mixxer_tab(screen_only=None):
    """Point every Properties editor at the Mixxer tab (startup, after a song loads)."""
    wm = bpy.context.window_manager
    if wm is None:
        return
    for w in wm.windows:
        for a in w.screen.areas:
            if a.type == 'PROPERTIES':
                sp = a.spaces.active
                try:
                    sp.show_properties_scene = True
                    sp.context = 'SCENE'
                except Exception:
                    pass


def register():
    global _ORIG_DRAW
    if _ORIG_DRAW is None:
        _ORIG_DRAW = bpy.types.PROPERTIES_PT_navigation_bar.draw
        bpy.types.PROPERTIES_PT_navigation_bar.draw = nav_draw
    hide_scene_panels()


def unregister():
    global _ORIG_DRAW
    if _ORIG_DRAW is not None:
        bpy.types.PROPERTIES_PT_navigation_bar.draw = _ORIG_DRAW
        _ORIG_DRAW = None
    restore_scene_panels()
