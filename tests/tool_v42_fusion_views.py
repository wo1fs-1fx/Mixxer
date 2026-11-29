"""Tool (not a test), v42: where each Fusion's camera stands against its card (assets/fxp/fxp_fusion_views.json), for
the Fusion Mixes (viz/fxp_fuse.py), which show a Fusion's world from Mixxer's camera through a window.

The camera of each Fusion scene in the all-in-one file, at rest (its FX Drive at nothing, so its sway is at its middle),
and the card its material is on: their world matrices, the lens, the card's material. Opens the file with its scripts
off; nothing of it is run or changed.

blender -b --factory-startup --python tool_v42_fusion_views.py -- <Fusions .blend> <fxp_fusions.json> <out json>
(or python3 -I with the bpy module)
"""
import json
import sys

import bpy

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
LIB, IDX, OUT = argv[0], argv[1], argv[2]
bpy.ops.wm.open_mainfile(filepath=LIB, load_ui=False, use_scripts=False)
idx = json.load(open(IDX))['presets']
out = {}
for e in idx:
    sc = bpy.data.scenes[e['scene']]
    drive = bpy.data.objects[e['drive_object']]
    if drive.animation_data is not None:
        drive.animation_data.action = None
    for k in list(drive.keys()):
        if isinstance(drive[k], (int, float)):
            drive[k] = 0.0
    bpy.context.window.scene = sc if bpy.context.window else None
    sc.frame_set(1)
    dg = bpy.context.evaluated_depsgraph_get()
    cam = bpy.data.objects[e['camera']].evaluated_get(dg)
    cards = [o for o in sc.objects if o.type == 'MESH' and o.material_slots and o.material_slots[0].material and
             o.material_slots[0].material.name.startswith('FX ') and not o.modifiers]
    card = cards[0].evaluated_get(dg) if cards else None
    out[e['key']] = {
        'scene': e['scene'], 'drawn': e.get('drawn'),
        'camera': [list(r) for r in cam.matrix_world], 'lens': cam.data.lens,
        'card': [list(r) for r in card.matrix_world] if card else None,
        'card_name': card.name if card else None,
        'material': card.material_slots[0].material.name if card else None,
        'card_size': list(card.dimensions) if card else None,
    }
with open(OUT, 'w') as f:
    json.dump({'about': 'v42: each Fusion\'s camera and card at rest (tests/tool_v42_fusion_views.py)', 'views': out}, f,
              indent=1)
print('wrote', OUT, len(out), 'views;', sum(1 for v in out.values() if v['card']), 'with a card')
