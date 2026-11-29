"""Keeps the visualizers live while their sliders move.

Blender 5.2 keeps the evaluated copy of a geometry-nodes modifier until its object is tagged for an update, and
writing a modifier input through `modifier.properties.inputs` (from a script, or from a slider drawn on it) does not
tag the object. Without help, a slider change would only show after something else touched the object.
`layers.set_input` tags the object itself; for edits made in the sidebar, this light timer compares each layer's
input values with the last ones it saw and tags the object when they differ.
"""
import bpy

from .viz import layers

_SEEN = {}
INTERVAL = 0.12


def _key(v):
    if isinstance(v, (str, int, float, bool)) or v is None:
        return v
    if isinstance(v, bpy.types.ID):
        return ('ID', v.name_full)
    try:
        return tuple(v)  # colours and vectors
    except TypeError:
        return repr(v)


def snapshot(obj):
    vm = layers.viz_mod(obj)
    if vm is None or vm.node_group is None:
        return None
    driven = set()
    raw = obj.get('mx_mods')
    if raw:
        import json
        try:
            driven = {r['target'][6:] for r in json.loads(raw) if r['target'].startswith('input:')}
        except Exception:
            driven = set()
    vals = []
    for m in [vm] + [x for x in layers.data_mods(obj) if x != vm]:   # the visualizer, Balls, Visualizer Effects
        ins = m.properties.inputs
        vals += [m.name, m.node_group.name, m.show_viewport]
        for it in layers._iface_inputs(m.node_group):
            if m == vm and it.name in driven:  # drivers move these every frame; they re-evaluate on their own
                continue
            slot = getattr(ins, it.identifier, None)
            if slot is None:
                continue
            try:
                vals.append(_key(slot.value))
            except Exception:
                pass
    return tuple(vals)


_N = [0]


def _tick():
    from .output import rendering
    if rendering():
        return INTERVAL
    _N[0] += 1
    try:                                       # the Drums track's fader moves its drum pieces (Split Drums)
        from . import studio
        studio.follow_drum_group(bpy.context.scene)
    except Exception:
        pass
    if _N[0] % 4 == 0:
        try:
            from . import audioview, workspace
            audioview.fix_spaces()
            workspace.ensure_monitors()
        except Exception:
            pass
    try:
        objs = layers.layer_objects()
        alive = set()
        for o in objs:
            k = o.as_pointer()
            alive.add(k)
            s = snapshot(o)
            if k in _SEEN and _SEEN[k] != s:
                o.update_tag()
            _SEEN[k] = s
        for k in list(_SEEN):
            if k not in alive:
                del _SEEN[k]
    except Exception:
        pass  # never let a draw-time hiccup stop the timer
    return INTERVAL


def register():
    if not bpy.app.timers.is_registered(_tick):
        bpy.app.timers.register(_tick, first_interval=1.0, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    _SEEN.clear()
