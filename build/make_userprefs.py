"""Write Mixxer's own preferences (run inside Mixxer's Blender with BLENDER_USER_CONFIG set to Mixxer's existing
config folder, background):
no splash (it would swallow the first drag & drop; the viewport shows the Mixxer welcome instead), Cycles on the
Metal GPU, autosave of preferences on. Avoids Blender's first-run Quick Setup screen."""
import os
import sys

import bpy

# Only ever write Mixxer's own preferences: Blender saves to BLENDER_USER_CONFIG only when that folder exists, and
# otherwise to your own Blender's config folder (these are factory settings: they would replace your preferences).
CFG = os.environ.get('BLENDER_USER_CONFIG', '')
if not CFG or 'Mixxer' not in CFG or not os.path.isdir(CFG) or \
        os.path.normpath(bpy.utils.user_resource('CONFIG')) != os.path.normpath(CFG):
    print('USERPREF_REFUSED: not Mixxer\'s own config folder (%r, %r)' % (CFG, bpy.utils.user_resource('CONFIG')),
          flush=True)
    sys.exit(0)
p = bpy.context.preferences
p.view.show_splash = False
p.use_preferences_save = True
try:
    p.view.show_tooltips_python = False
    p.filepaths.use_relative_paths = True
    p.edit.undo_steps = 48
except Exception as e:
    print('prefs:', e)
try:
    c = p.addons['cycles'].preferences
    c.compute_device_type = 'METAL'
    c.get_devices()
    for d in c.devices:
        d.use = d.type != 'CPU'
except Exception as e:
    print('cycles prefs:', e)
bpy.ops.wm.save_userpref()
print('USERPREF_SAVED', bpy.utils.user_resource('CONFIG'), flush=True)
