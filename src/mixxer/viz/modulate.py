"""Modulation: any slider of a visualizer layer (or its glow, size, turn, height) driven by any audio channel.

Each link is a simple-expression driver   value = base + amount * channel * channel_gain
reading AUDIO_CTRL (StemSync channels) and two live custom properties on the layer object (mxm_<id>_b and
mxm_<id>_a), so Base and Amount are sliders, can be keyframed, and need no Auto Run. Links are listed in the
object's 'mx_mods' property (JSON) so the panel can show and edit them.
"""
import json

import bpy

from . import layers, materials, scene as stage

DATA_INPUTS = {'Spec Data', 'Wave Data', 'Chan Data', 'Start Frame', 'FPS', 'Wave Rate', 'Bands'}
OBJ_TARGETS = [('obj:scale', 'Size (whole layer)'), ('obj:rot_z', 'Turn (around Z)'), ('obj:loc_z', 'Height')]
MAT_TARGETS = [('mat:MX Glow', 'Glow'), ('mat:MX Base Glow', 'Base Glow'), ('mat:MX Gamma', 'Peak Focus')]


def mods(o):
    try:
        return json.loads(o.get('mx_mods', '[]'))
    except Exception:
        return []


def _save(o, lst):
    o['mx_mods'] = json.dumps(lst)


def target_items(o):
    """[(key, label)] for every numeric input of the layer, then glow and object targets."""
    out = []
    m = layers.viz_mod(o)
    if m is not None and m.node_group is not None:
        for it in layers._iface_inputs(m.node_group):
            if it.name in DATA_INPUTS:
                continue
            if it.socket_type in ('NodeSocketFloat', 'NodeSocketInt'):
                out.append(('input:' + it.name, it.name))
    return out + MAT_TARGETS + OBJ_TARGETS


def label(target):
    kind, _, name = target.partition(':')
    if kind == 'input':
        return name
    return dict(MAT_TARGETS + OBJ_TARGETS).get(target, target)


def channel_items():
    ctrl = bpy.data.objects.get('AUDIO_CTRL')
    names = list(ctrl.get('mx_channels', [])) if ctrl is not None else []
    names = [n for n in names if n not in ('section',)]
    return names or ['kick', 'snare', 'bass', 'mix']


def _material(o):
    m = layers.viz_mod(o)
    try:
        return layers.get_input(m, 'Material') if m else None
    except Exception:
        return None


def _current(o, target):
    kind, _, name = target.partition(':')
    if kind == 'input':
        return float(layers.get_input(layers.viz_mod(o), name))
    if kind == 'mat':
        s = materials.knob(_material(o), name)
        return float(s.default_value) if s is not None else 1.0
    if target == 'obj:scale':
        return float(o.scale[0])
    if target == 'obj:rot_z':
        return float(o.rotation_euler[2])
    if target == 'obj:loc_z':
        return float(o.location[2])
    return 0.0


def _default_amount(target, cur, ch):
    acc = ch.endswith('_acc') or ch == 'beat'
    if target == 'obj:rot_z':
        return 0.25 if acc else 0.35
    if target == 'obj:scale':
        return 0.15
    if target == 'obj:loc_z':
        return 0.4
    if target.startswith('mat:'):
        return max(abs(cur), 0.5) * 1.5
    return max(abs(cur), 0.05) * (0.1 if acc else 1.0)


def _paths(o, target):
    """[(idb, data_path, index)] the driver(s) for a target."""
    kind, _, name = target.partition(':')
    if kind == 'input':
        slot = layers.input_slot(layers.viz_mod(o), name)
        return [(o, slot.path_from_id('value'), -1)]
    if kind == 'mat':
        s = materials.knob(_material(o), name)
        return [(s, 'default_value', -1)] if s is not None else []
    if target == 'obj:scale':
        return [(o, 'scale', i) for i in range(3)]
    if target == 'obj:rot_z':
        return [(o, 'rotation_euler', 2)]
    if target == 'obj:loc_z':
        return [(o, 'location', 2)]
    return []


def _props(o, mid, base, amount):
    for k, v, lo, hi in (('mxm_%s_b' % mid, base, -1000.0, 1000.0), ('mxm_%s_a' % mid, amount, -1000.0, 1000.0)):
        o[k] = float(v)
        soft = max(1.0, abs(float(v)) * 4.0)
        o.id_properties_ui(k).update(min=lo, max=hi, soft_min=-soft, soft_max=soft)


def _apply(o, rec):
    ch = rec['ch']
    stage._ensure_channel_props([ch])
    ctrl = bpy.data.objects['AUDIO_CTRL']
    mid = rec['id']
    v = {'c': (ctrl, '["%s"]' % ch), 'g': (ctrl, '["%s_gain"]' % ch),
         'b': (o, '["mxm_%s_b"]' % mid), 'a': (o, '["mxm_%s_a"]' % mid)}
    for idb, path, index in _paths(o, rec['target']):
        stage.drive(idb, path, 'b + a * c * g', v, index)


def add(o, target, ch, amount=None):
    lst = mods(o)
    for r in lst:  # one link per target: replace the old one
        if r['target'] == target:
            remove(o, r['id'])
            lst = mods(o)
            break
    cur = _current(o, target)
    n = max([int(r['id'][1:]) for r in lst if r['id'][1:].isdigit()] + [0]) + 1
    rec = {'id': 'm%d' % n, 'target': target, 'ch': ch}
    _props(o, rec['id'], cur, _default_amount(target, cur, ch) if amount is None else amount)
    _apply(o, rec)
    lst.append(rec)
    _save(o, lst)
    o.update_tag()
    return rec


def remove(o, mid):
    lst = mods(o)
    rec = next((r for r in lst if r['id'] == mid), None)
    if rec is None:
        return
    base = o.get('mxm_%s_b' % mid)
    for idb, path, index in _paths(o, rec['target']):
        try:
            if index >= 0:
                idb.driver_remove(path, index)
            else:
                idb.driver_remove(path)
        except Exception:
            pass
        if base is not None:
            try:
                if index >= 0:
                    getattr(idb, path)[index] = base
                elif rec['target'].startswith('input:'):
                    layers.set_input(layers.viz_mod(o), rec['target'][6:], base)
                else:
                    setattr(idb, path, base)
            except Exception:
                pass
    for k in ('mxm_%s_b' % mid, 'mxm_%s_a' % mid):
        if k in o.keys():
            del o[k]
    _save(o, [r for r in lst if r['id'] != mid])
    o.update_tag()


def set_channel(o, mid, ch):
    lst = mods(o)
    for r in lst:
        if r['id'] == mid:
            r['ch'] = ch
            _apply(o, r)
    _save(o, lst)
    o.update_tag()


def reapply(o):
    """After copying a layer: point every link's driver at this object (and its own material)."""
    for r in mods(o):
        try:
            _apply(o, r)
        except Exception as e:
            print('Mixxer: modulation %s: %s' % (r, e))
