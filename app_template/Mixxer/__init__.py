"""Mixxer app template: turns Blender into Mixxer.

Loads the bundled `mixxer` package (src/mixxer next to this file), opens the sidebar on the Mixxer tab, keeps
the viewport in the camera view with the rendered look and skips the splash (the viewport's welcome overlay is the
drop zone). Used with `Blender --app-template Mixxer` (the Mixxer.app launcher passes it).
"""
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, 'src')


def _ui_setup():
    """After the window exists: camera view with the rendered look, Mixxer tab in the sidebar."""
    try:
        from mixxer.ui import view_setup
        view_setup(rendered=True, frame_all=False)
    except Exception as e:
        print('Mixxer template UI setup:', e)
    try:
        from mixxer import audioview, props_tab
        props_tab.show_mixxer_tab()
        audioview.fix_spaces()
    except Exception as e:
        print('Mixxer template tabs:', e)
    return None


def _gpu_setup():
    """Cycles on this Mac's GPU: the preferences list GPUs by name, so on a Mac the app was copied to, its GPU is
    not in the list yet and Cycles would quietly render on the CPU. Refreshing the list adds it (switched on). Only
    in Mixxer's own settings folder."""
    try:
        cfg = bpy.utils.user_resource('CONFIG')
        if 'Mixxer' not in cfg or not os.path.isdir(cfg):
            return None
        c = bpy.context.preferences.addons['cycles'].preferences
        if c.compute_device_type == 'NONE' and sys.platform == 'darwin':
            c.compute_device_type = 'METAL'
        if c.compute_device_type != 'NONE':
            c.get_devices_for_type(c.compute_device_type)
    except Exception as e:
        print('Mixxer template GPU setup:', e)
    return None


def register():
    # Straight into the drop zone: Blender's splash is a modal popup and would swallow the first drag & drop.
    # (Help > Splash Screen still shows the Mixxer splash.)
    # Only in Mixxer's own settings folder (the Mixxer.app launcher sets it up): never change the preferences of a
    # regular Blender that happens to load this template.
    try:
        cfg = bpy.utils.user_resource('CONFIG')
        if 'Mixxer' in cfg and os.path.isdir(cfg) and bpy.context.preferences.view.show_splash:
            bpy.context.preferences.view.show_splash = False
    except Exception as e:
        print('Mixxer template prefs:', e)
    if SRC not in sys.path:
        sys.path.insert(0, SRC)
    import mixxer
    mixxer.register()
    bpy.app.timers.register(_ui_setup, first_interval=0.5)
    bpy.app.timers.register(_gpu_setup, first_interval=1.0)


def unregister():
    try:
        import mixxer
        mixxer.unregister()
    except Exception as e:
        print('Mixxer template unregister:', e)
