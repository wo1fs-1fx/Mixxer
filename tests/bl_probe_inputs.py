"""Probe the GN modifier input API (Blender 5.2): what owns the input pointers, and which writes re-evaluate.
Blender -b <app_template/Mixxer/startup.blend> --python bl_probe_inputs.py -- <src>"""
import sys
argv = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, argv[0])
import bpy
import numpy as np
def log(*a): print('MXPROBE', *a, flush=True)
import mixxer
mixxer.register()
from mixxer.viz import layers
o = layers.layer_objects()[0]
m = layers.viz_mod(o)
log('mod', m.name, type(m).__name__)
p = m.properties
log('properties', type(p).__name__, getattr(p, 'bl_rna', None) and p.bl_rna.identifier, 'id_data', p.id_data)
try:
    log('properties path', p.path_from_id())
except Exception as e:
    log('properties path ERR', e)
ins = p.inputs
log('inputs', type(ins).__name__, ins.bl_rna.identifier, 'id_data', ins.id_data)
it = layers.input_item(m, 'Amplitude')
slot = getattr(ins, it.identifier)
log('slot', it.identifier, type(slot).__name__, slot.bl_rna.identifier, 'id_data', slot.id_data)
try:
    log('slot path', slot.path_from_id())
except Exception as e:
    log('slot path ERR', e)
log('slot props', [pp.identifier for pp in slot.bl_rna.properties])
log('value prop', slot.bl_rna.properties['value'].type if 'value' in slot.bl_rna.properties else None)
log('dir properties', [d for d in dir(p) if not d.startswith('__')][:40])
log('dir inputs', [d for d in dir(ins) if not d.startswith('__')][:60])
# path_resolve from the object
try:
    path = slot.path_from_id('value')
    log('resolve', path, o.path_resolve(path))
except Exception as e:
    log('resolve ERR', e)
def zmax():
    dg = bpy.context.evaluated_depsgraph_get()
    eo = o.evaluated_get(dg); me = eo.to_mesh()
    co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co)
    eo.to_mesh_clear()
    return float(co.reshape(-1, 3)[:, 1].max())
log('y max (trail depth)', zmax())
tr = getattr(ins, layers.input_item(m, 'Trails').identifier)
tr.value = 5
log('after Trails=5 via slot (no tag)', zmax())
try:
    path = tr.path_from_id('value')
    o.path_resolve(path)  # just to see
    exec('o.%s = 7' % path) if not path.startswith('[') else None
    log('after Trails=7 via object path', path, zmax())
except Exception as e:
    log('object path set ERR', e)
o.update_tag()
log('after update_tag', zmax())
