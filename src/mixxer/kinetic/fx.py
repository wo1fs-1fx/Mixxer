"""
kinetic.fx - Sanctus spin-off effects: animated shader groups that WRAP an object's existing materials.

Every effect is a shader node group "KFX_<Name>" (plus "_<Pattern>" for the pattern variants) with the same front end:
    Shader    the material's own surface shader (the wrapper plugs it in)
    Vector    machine-space coordinates, 0..1 across the machine's bounding box (from the KFX_Space empty)
    Size      the bounding box size in metres (so noise keeps real-world scale)
    Progress  0..1, driven from one control property (KFX_Control["progress"]) - one curve runs the effect
and returns one Shader. wrap() inserts the group between each material's shader and its output, so the original
material is untouched underneath and unwrap() restores it exactly.

Settings: wrap() also adds one shared "<group> Settings" node group per effect. Its values feed every wrapped
material, so one colour or slider change (in the add-on panel or in the Settings group) updates the whole machine.

Why machine space: Sanctus effects such as Digital Desintegration and the GN reveals work per object (Generated
coordinates), so a machine made of 200+ parts dissolves part by part. These spin-offs sweep across the whole
machine at once.

The builders live in fx_reveal (scan / dissolve / wire / blueprint / hologram / glitch), fx_weather (rust, peel,
mud, wet, heat, overgrowth) and fx_light (colour shift, strobe, caustics, LED skin, thin film).
"""
import math

import bpy
from mathutils import Vector

from . import core
from .fxlib import PATTERNS, PATTERN_KEYS, BASE_NAMES  # noqa: F401
from . import fx_reveal as R, fx_weather as W, fx_light as L

VERSION = '2026-10-15.r6'

# ---------------------------------------------------------------------------- registry
FX = {
    # key: label, builder, inspired by (Sanctus ids), target ('all' / 'paint' / 'lights'), uses transparency,
    # time-driven, patterns (build variants; the first is the default)
    'scan_reveal': dict(label='Scan Reveal', build=R.build_scan_reveal, target='all', transparent=True, time=False,
                        patterns=PATTERN_KEYS, inspired=['materials/Effects/digital_desintegration', 'gnassets/effects/wire_reveal']),
    'dissolve': dict(label='Dissolve In', build=R.build_dissolve, target='all', transparent=True, time=True,
                     patterns=PATTERN_KEYS, inspired=['materials/Effects/digital_desintegration', 'gnassets/effects/voxelizer']),
    'wire_reveal': dict(label='Wire Reveal', build=R.build_wire_reveal, target='all', transparent=True, time=False,
                        patterns=PATTERN_KEYS, inspired=['gnassets/effects/wire_reveal', 'gnassets/tools/wireframe']),
    'hologram': dict(label='Hologram', build=R.build_hologram, target='all', transparent=True, time=True,
                     inspired=['gnassets/effects/holo_tool', 'materials/Effects/crt_monitor', 'gnassets/effects/screen_it']),
    'blueprint': dict(label='Blueprint Reveal', build=R.build_blueprint, target='all', transparent=False, time=False,
                      patterns=PATTERN_KEYS, inspired=['gnassets/tools/wireframe', 'gnassets/effects/wire_reveal']),
    'rust_over': dict(label='Rust Over Time', build=W.build_rust_over, target='all', transparent=False, time=False,
                      inspired=['materials/Metals Worn/rusty_metal', 'materials/Metals Worn/smart_metal_v3']),
    'paint_peel': dict(label='Paint Peel', build=W.build_paint_peel, target='paint', transparent=False, time=False,
                       inspired=['materials/Metals Worn/painted_metal', 'smodules/smart modules/paint_peeling']),
    'mud_rise': dict(label='Mud Rise', build=W.build_mud_rise, target='all', transparent=False, time=False,
                     inspired=['materials/Experimental/dirt', 'smodules/smart modules/splatter']),
    'wet_down': dict(label='Wet Down', build=W.build_wet_down, target='all', transparent=False, time=True,
                     inspired=['materials/Water/rainy_window', 'materials/Water/rain_shader', 'materials/Fabrics/neoprene']),
    'heat_up': dict(label='Heat Up', build=W.build_heat_up, target='all', transparent=True, time=True,
                    inspired=['materials/Experimental/lava']),
    'overgrowth': dict(label='Overgrowth', build=W.build_overgrowth, target='all', transparent=False, time=False,
                       inspired=['smodules/smart modules/lichen_b', 'smodules/smart modules/moss_ao']),
    'color_shift': dict(label='Color Shift Paint', build=L.build_color_shift, target='paint', transparent=False, time=True,
                        inspired=['materials/Emission/led_hue_gradient', 'materials/Emission/led_spectrum', 'materials/Others/iridescent']),
    'strobe': dict(label='Beacon Strobe', build=L.build_strobe, target='lights', transparent=False, time=True,
                   inspired=['materials/Emission/led_pulse', 'materials/Emission/led_failing']),
    'glitch': dict(label='Glitch', build=R.build_glitch, target='all', transparent=True, time=True,
                   inspired=['materials/Effects/crt_monitor', 'materials/Effects/digital_desintegration']),
    'caustic_wash': dict(label='Caustic Wash', build=L.build_caustic_wash, target='all', transparent=False, time=True,
                         inspired=['materials/Water/caustics', 'stools/Textures/caustics_texture']),
    'led_skin': dict(label='LED Skin', build=L.build_led_skin, target='all', transparent=False, time=True,
                     patterns=[p[0] for p in L.LED_CELLS],
                     inspired=['materials/Emission/led_pulse', 'materials/Emission/led_shift', 'stools/Lights/led_failing']),
    'thin_film': dict(label='Thin-Film Iridescence', build=L.build_thin_film, target='paint', transparent=False, time=False,
                      inspired=['materials/Others/iridescent', 'materials/Others/soap_bubble']),
}
FX_ITEMS = [(k, v['label'], ', '.join(i.split('/')[-1] for i in v['inspired'])) for k, v in FX.items()]


def pattern_items(key):
    pats = FX.get(key, {}).get('patterns')
    if not pats:
        return [('', 'Default', '')]
    names = {p[0]: (p[1], p[2]) for p in PATTERNS + L.LED_CELLS}
    return [(p, names.get(p, (p.title(), ''))[0], names.get(p, ('', ''))[1]) for p in pats]


def group_name(key, pattern=None):
    base = 'KFX_' + ''.join(p.title() for p in key.split('_'))
    pats = FX.get(key, {}).get('patterns')
    if pattern and pats and pattern != pats[0]:
        base += '_' + pattern.title()
    return base


def ensure_group(key, pattern=None, rebuild=False):
    """The effect's node group (built on first use; rebuild=True replaces it). pattern: one of FX[key]['patterns']."""
    info = FX[key]
    pats = info.get('patterns')
    if pats:
        pattern = pattern or pats[0]
        if pattern not in pats:
            raise ValueError(f'{key}: unknown pattern {pattern!r} (one of {pats})')
    else:
        pattern = None
    name = group_name(key, pattern)
    g = bpy.data.node_groups.get(name)
    if g is not None and not rebuild and g.get('kfx_version') == VERSION:
        return g
    g = info['build'](name, pattern) if pattern else info['build'](name)
    g['kfx_version'] = VERSION
    g['kfx_key'] = key
    if pattern:
        g['kfx_pattern'] = pattern
    return g


# ---------------------------------------------------------------------------- settings (one block per effect)
_KIND = {'VALUE': 'float', 'INT': 'int', 'RGBA': 'color', 'VECTOR': 'vector', 'BOOLEAN': 'bool'}


def effect_inputs(grp):
    """[(name, interface item)] of an effect group's own settings (everything except Shader / Vector / Size / Progress)."""
    return [(it.name, it) for it in grp.interface.items_tree
            if it.item_type == 'SOCKET' and it.in_out == 'INPUT' and it.name not in BASE_NAMES]


def ensure_settings(grp, params=None, rebuild=False):
    """Shared settings group for an effect group: one Value / RGB / Combine XYZ node per input, named after it.
    Returns the settings node group (params set its values)."""
    sname = grp.name + ' Settings'
    sg = bpy.data.node_groups.get(sname)
    if sg is None or rebuild or sg.get('kfx_version') != VERSION:
        old = {}
        if sg is not None:
            for n in sg.nodes:
                if n.get('kfx_param'):
                    old[n['kfx_param']] = _node_value(n)
            bpy.data.node_groups.remove(sg)
        sg = bpy.data.node_groups.new(sname, 'ShaderNodeTree')
        sg['kfx_version'] = VERSION
        sg['kfx_for'] = grp.name
        sg.description = f'Settings shared by every material wrapped with {grp.name}'
        out = sg.nodes.new('NodeGroupOutput')
        out.location = (500, 0)
        y = 0
        for nm, it in effect_inputs(grp):
            st = it.socket_type
            sg.interface.new_socket(nm, in_out='OUTPUT', socket_type=st)
            if st == 'NodeSocketColor':
                n = sg.nodes.new('ShaderNodeRGB')
                n.outputs[0].default_value = tuple(it.default_value)
            elif st == 'NodeSocketVector':
                n = sg.nodes.new('ShaderNodeCombineXYZ')
                for i in range(3):
                    n.inputs[i].default_value = it.default_value[i]
            else:
                n = sg.nodes.new('ShaderNodeValue')
                n.outputs[0].default_value = float(it.default_value)
            n.name = n.label = nm
            n['kfx_param'] = nm
            n.location = (0, y)
            y -= 170 if st == 'NodeSocketVector' else 110
            sg.links.new(n.outputs[0], out.inputs[nm])
        for k, v in old.items():
            _set_node_value(sg, k, v)
    for k, v in (params or {}).items():
        _set_node_value(sg, k, v)
    return sg


def _node_value(n):
    if n.bl_idname == 'ShaderNodeCombineXYZ':
        return tuple(n.inputs[i].default_value for i in range(3))
    v = n.outputs[0].default_value
    return tuple(v) if hasattr(v, '__len__') else float(v)


def _set_node_value(sg, name, v):
    n = sg.nodes.get(name)
    if n is None or not n.get('kfx_param'):
        return False
    if n.bl_idname == 'ShaderNodeCombineXYZ':
        for i in range(3):
            n.inputs[i].default_value = v[i]
    elif n.bl_idname == 'ShaderNodeRGB':
        n.outputs[0].default_value = (*v[:3], 1.0) if len(v) == 3 else tuple(v)
    else:
        n.outputs[0].default_value = float(v)
    return True


def settings_nodes(sg):
    """The value nodes of a settings group, in interface order (for UI drawing)."""
    order = [it.name for it in sg.interface.items_tree if it.item_type == 'SOCKET' and it.in_out == 'OUTPUT']
    by = {n.name: n for n in sg.nodes if n.get('kfx_param')}
    return [by[k] for k in order if k in by]


def active_settings(objs=None):
    """Settings groups of the effects wrapped on objs (or anywhere in the file)."""
    out = []
    mats = _materials(objs, 'all') if objs else list(bpy.data.materials)
    for m in mats:
        if not m or not m.use_nodes:
            continue
        for n in m.node_tree.nodes:
            if n.get('kfx_role') == 'settings' and n.node_tree is not None and n.node_tree not in out:
                out.append(n.node_tree)
    return out


# ---------------------------------------------------------------------------- machine space + wrapping
def bbox_of(objs):
    from .preview import world_bbox
    return world_bbox(objs)


def ensure_space(objs, name='KFX_Space', forward=(1, 0, 0), collection=None):
    """Empty whose Object coordinates are 0..1 across the objects' bounding box (scaled to the box)."""
    mn, mx = bbox_of(objs)
    if mn is None:
        raise ValueError('no renderable objects to measure')
    size = mx - mn
    size = Vector((max(size.x, 1e-3), max(size.y, 1e-3), max(size.z, 1e-3)))
    sp = bpy.data.objects.get(name)
    if sp is None:
        sp = bpy.data.objects.new(name, None)
        sp.empty_display_type = 'CUBE'
        sp.empty_display_size = 0.5
        (collection or bpy.context.scene.collection).objects.link(sp)
    F = Vector(forward).normalized()
    if abs(F.x) > 0.999 and F.x > 0:
        sp.rotation_euler = (0, 0, 0)
        sp.location = mn + size * 0.5
        sp.scale = size
    else:
        # rotated machine: align the box to the machine's forward direction
        heading = math.atan2(F.y, F.x)
        sp.rotation_euler = (0, 0, heading)
        bpy.context.view_layer.update()
        R_ = sp.matrix_world.to_3x3()
        pts = []
        for o in objs:
            if o.type in {'MESH', 'CURVE', 'SURFACE', 'FONT'} and not o.hide_render:
                for c in o.bound_box:
                    pts.append(R_.transposed() @ (o.matrix_world @ Vector(c)))
        lmn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        lmx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        size = lmx - lmn
        sp.location = R_ @ ((lmn + lmx) * 0.5)
        sp.scale = size
    # the empty's origin is the box centre and its size is 1 unit, so Object coords run -0.5..0.5: shift by 0.5 in wrap()
    sp['kfx_size'] = list(size)
    sp.hide_render = True
    return sp


def _materials(objs, target='all', names=None):
    mats = []
    for o in objs or []:
        for s in getattr(o, 'material_slots', []):
            m = s.material
            if m is None or m in mats or not m.use_nodes or m.library is not None:
                continue
            if names is not None and m.name not in names:
                continue
            mats.append(m)
    if names is None and target in ('paint', 'lights'):
        mats = [m for m in mats if classify(m) == target]
    return mats


def classify(mat):
    """'lights' for lenses / LEDs / beacons, 'paint' for coloured or painted non-metals, else 'other'."""
    n = mat.name.lower()
    if any(k in n for k in ('lens', 'led', 'beacon', 'lamp', 'light', 'bulb', 'emiss')):
        return 'lights'
    if 'paint' in n:
        return 'paint'
    nt = mat.node_tree
    out = nt.get_output_node('ALL') or nt.get_output_node('EEVEE') if nt else None
    if out and out.inputs['Surface'].is_linked:
        b = out.inputs['Surface'].links[0].from_node
        if b.bl_idname == 'ShaderNodeBsdfPrincipled':
            bc = b.inputs['Base Color']
            met = b.inputs['Metallic']
            if not bc.is_linked and (met.is_linked or met.default_value < 0.5):
                r, g_, bl = bc.default_value[:3]
                if max(r, g_, bl) - min(r, g_, bl) > 0.25:
                    return 'paint'
            elif bc.is_linked and not met.is_linked and met.default_value < 0.5:
                return 'paint'
    return 'other'


def _outputs(nt):
    return [n for n in nt.nodes if n.bl_idname == 'ShaderNodeOutputMaterial' and n.inputs['Surface'].is_linked]


def wrap(objs, key, space=None, control=None, target=None, names=None, params=None, prop='progress', pattern=None,
         materials=None):
    """Insert effect `key` into every material on objs (or the ones in `names`, or `materials`).
    pattern: one of FX[key]['patterns'] (sweep, radial, cells ...). params set the shared Settings group.
    Progress is driven by control[prop] (KFX_Control by default) so one keyframed property runs the effect.
    Returns the wrapped materials."""
    info = FX[key]
    grp = ensure_group(key, pattern)
    sg = ensure_settings(grp, params)
    space = space or ensure_space(objs)
    ctrl = control or core.ensure_control('KFX_Control', {prop: 0.0})
    if prop not in ctrl.keys():
        ctrl[prop] = 0.0
    size = list(space.get('kfx_size', (4, 2, 2)))
    mats = materials if materials is not None else _materials(objs, target or info['target'], names)
    for m in mats:
        nt = m.node_tree
        for out in _outputs(nt):
            link = out.inputs['Surface'].links[0]
            src = link.from_socket
            gn = nt.nodes.new('ShaderNodeGroup')
            gn.node_tree = grp
            gn.name = gn.label = f'KFX {info["label"]}'
            gn['kfx'] = key
            gn['kfx_role'] = 'effect'
            gn.location = out.location + Vector((-220, 140))
            gn.width = 200
            tc = nt.nodes.new('ShaderNodeTexCoord')
            tc.object = space
            tc.name = tc.label = 'KFX Coords'
            tc['kfx'] = key
            tc.location = gn.location + Vector((-420, -120))
            off = nt.nodes.new('ShaderNodeVectorMath')
            off.operation = 'ADD'
            off.inputs[1].default_value = (0.5, 0.5, 0.5)
            off.name = off.label = 'KFX Coords 0..1'
            off['kfx'] = key
            off.location = gn.location + Vector((-220, -120))
            nt.links.new(tc.outputs['Object'], off.inputs[0])
            nt.links.new(src, gn.inputs['Shader'])
            nt.links.new(off.outputs[0], gn.inputs['Vector'])
            gn.inputs['Size'].default_value = size
            st = nt.nodes.new('ShaderNodeGroup')
            st.node_tree = sg
            st.name = st.label = f'KFX {info["label"]} Settings'
            st['kfx'] = key
            st['kfx_role'] = 'settings'
            st.location = gn.location + Vector((-420, 260))
            st.hide = True
            for s in st.outputs:
                if s.name in gn.inputs:
                    nt.links.new(s, gn.inputs[s.name])
            nt.links.new(gn.outputs['Shader'], out.inputs['Surface'])
            core.driver(nt, core.socket_path(gn, gn.inputs['Progress']), -1, 'p', [('p', ctrl, f'["{prop}"]')])
        if info['transparent'] and hasattr(m, 'use_transparent_shadow'):
            m.use_transparent_shadow = True
    return mats


def unwrap(objs=None, key=None, materials=None):
    """Remove effect `key` (or every KFX effect) and reconnect the original shaders."""
    mats = materials or _materials(objs or [], 'all')
    n = 0
    for m in mats:
        nt = m.node_tree
        for gn in [x for x in nt.nodes if x.get('kfx') and x.bl_idname == 'ShaderNodeGroup'
                   and x.get('kfx_role', 'effect') == 'effect' and 'Shader' in x.inputs
                   and (key is None or x.get('kfx') == key)]:
            src = gn.inputs['Shader'].links[0].from_socket if gn.inputs['Shader'].is_linked else None
            dsts = [l.to_socket for l in gn.outputs['Shader'].links]
            path = core.socket_path(gn, gn.inputs['Progress'])
            try:
                nt.driver_remove(path)
            except Exception:
                pass
            nt.nodes.remove(gn)
            if src is not None:
                for d in dsts:
                    nt.links.new(src, d)
            n += 1
        for x in [x for x in nt.nodes if x.get('kfx') and (key is None or x.get('kfx') == key)]:
            nt.nodes.remove(x)
    return n


def key_progress(control=None, preset='hard_s', f0=1, f1=90, v0=0.0, v1=1.0, strength=2, prop='progress', cycles=None):
    """Keyframe the effect progress on the control empty with a named timing preset."""
    ctrl = control or core.ensure_control('KFX_Control', {prop: 0.0})
    return core.key_preset(ctrl, f'["{prop}"]', 0, preset, v0, v1, f0, f1, strength, deg=False, cycles=cycles)


def build_all(rebuild=True, patterns=False):
    """Build every effect group (for the asset library .blend); patterns=True also builds every pattern variant."""
    out = []
    for k, info in FX.items():
        pats = info.get('patterns') or [None]
        for p in (pats if patterns else pats[:1]):
            g = ensure_group(k, p, rebuild=rebuild)
            g.asset_mark()
            g.asset_data.description = g.description
            try:
                g.asset_data.tags.new('Kinetic')
                g.asset_data.tags.new('Sanctus spin-off')
            except Exception:
                pass
            out.append(g)
    return out
