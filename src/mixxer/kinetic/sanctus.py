"""
kinetic.sanctus - load and animate Sanctus Library assets from code (no add-on UI needed, works in background Blender).

How the library is laid out (Sanctus-Library 3.3.3, lib/):
  materials/<Category>/<stem>.blend + <stem>.json (meta) + <stem>.jpg or <stem>_01.jpg .. _NN.jpg (presets)
      one material datablock per preset, named like the thumbnail (rusty_metal_01 ... rusty_metal_08)
  smodules/ (masks, shaders, smart modules, texture modules)   node groups that stack as PBR layers
  stools/   (Coordinates, Textures, Utils, Patterns, Lights, Complements, World Shaders)   shader node tools
  gnassets/ geometry-node assets (effects, tools, cables, nature, hair ...)
  gntools/  easeInBack_function (a GN easing function)
  stickers/ decal images
Meta json: engine ['C'] = Cycles only (Bevel / AO / Light Path ...), require_uvs, use_displacement, complexity,
gn_type (APPLY_MESH, ADD_NEW, DRAW_SURFACE ...).

Animation in Sanctus assets comes in five shapes (see the catalog's "anim" field):
  time (driver=material)  a Value node driven by `frame` feeds the group's Animate / Animation input
  time (driver=group)     the frame driver lives inside the node group (water_mass, rain_shader, sf2_panel)
  time (driver=None)      an Animate / Animation input waiting for a driver (crt_monitor, soap_bubble, iridescent ...)
  progress                a 0..1 input to keyframe (Rust Progress, Peel Progress, Lava level, Level, Wet, Animate ...)
  gn_time / simulation    Scene Time or a simulation zone inside a geometry-node asset
"""
import bpy
import os
import json
import glob
import addon_utils
from mathutils import Vector

from . import core

HERE = os.path.dirname(os.path.abspath(__file__))
CATALOG_PATH = os.path.join(HERE, 'data', 'sanctus_catalog.json')
_cat = None


# ---------------------------------------------------------------------------- library + catalog
def library_path():
    """lib/ folder of the installed Sanctus-Library add-on (or None)."""
    for m in addon_utils.modules():
        if 'sanctus' in m.__name__.lower():
            p = os.path.join(os.path.dirname(m.__file__), 'lib')
            if os.path.isdir(p):
                return p
    ver = '%d.%d' % bpy.app.version[:2]
    pats = [f'~/Library/Application Support/Blender/{ver}/scripts/addons/Sanctus-Library/lib',
            f'~/Library/Application Support/Blender/{ver}/extensions/*/Sanctus-Library/lib',
            '~/Library/Application Support/Blender/*/scripts/addons/Sanctus-Library/lib',
            f'~/.config/blender/{ver}/scripts/addons/Sanctus-Library/lib',
            f'~/AppData/Roaming/Blender Foundation/Blender/{ver}/scripts/addons/Sanctus-Library/lib']
    for p in pats:
        hits = sorted(glob.glob(os.path.expanduser(p)), reverse=True)
        if hits:
            return hits[0]
    return None


def catalog():
    global _cat
    if _cat is None:
        with open(CATALOG_PATH) as f:
            _cat = json.load(f)
    return _cat


def find(q='', kind=None, category=None, animated=None, engine=None, limit=30):
    """Search the catalog. q: words matched against stem, category and parameter names.
    kind: material / smart_module / mask / shader_base / texture_module / shader_tool / gn_asset / gn_tool.
    animated: None (any), True (any animation), or 'time' / 'progress' / 'gn_time'. engine: 'E' keeps EEVEE-capable."""
    words = [w.lower() for w in q.split()]
    rows = []
    for e in catalog()['assets']:
        if kind and e['kind'] != kind:
            continue
        if category and category.lower() not in e['category'].lower():
            continue
        ak = e['anim'].get('kind')
        if animated is True and not ak:
            continue
        if isinstance(animated, str) and ak != animated:
            continue
        if engine and engine not in e['engine']:
            continue
        hay = ' '.join([e['stem'], e['category'], e.get('group', '') or '', e.get('desc', '')] +
                       [p['n'] for p in e.get('params', [])]).lower().replace('_', ' ')
        if all(w.replace('_', ' ') in hay for w in words):
            score = sum(3 if w in e['stem'].lower() else 1 for w in words)
            rows.append((score, e))
    rows.sort(key=lambda r: (-r[0], r[1]['id']))
    return [e for _, e in rows[:limit]]


def entry(name):
    """Catalog entry by id ('materials/Metals Worn/rusty_metal'), stem ('rusty_metal') or preset ('rusty_metal_03')."""
    for e in catalog()['assets']:
        if name in (e['id'], e['stem']) or name in e.get('datablocks', []):
            return e
    low = name.lower()
    for e in catalog()['assets']:
        if e['stem'].lower() == low:
            return e
    raise KeyError(f'{name!r} is not in the Sanctus catalog')


def describe(name):
    e = entry(name)
    lines = [f"{e['id']}  [{e['kind']}]  engine {''.join(e['engine'])}" + ('  UV' if e['uv'] else '') +
             ('  displacement' if e['displacement'] else ''),
             f"  presets: {', '.join(e.get('datablocks', []))}", f"  group: {e.get('group')}"]
    a = e['anim']
    if a.get('kind'):
        lines.append(f"  anim: {a}")
    for p in e.get('params', []):
        lines.append(f"    {p.get('p', ''):>10} | {p['n']} ({p['t']}) = {p.get('v')}")
    return '\n'.join(lines)


# ---------------------------------------------------------------------------- loading
def _tag(idd, e, preset):
    idd['sanctus'] = dict(id=e['id'], preset=preset)


def load(name, preset=None, link=False, reuse=True):
    """Append a Sanctus asset. Materials: preset is an index (1-based) or a datablock name; default = first preset.
    Node-group kinds return the node group. Returns the datablock."""
    e = entry(name)
    lib = library_path()
    if lib is None:
        raise FileNotFoundError('Sanctus Library not found (install the add-on or set the path)')
    path = os.path.join(lib, e['blend'])
    if e['kind'] == 'material':
        dbs = e['datablocks']
        if isinstance(preset, int):
            db = dbs[max(0, min(len(dbs) - 1, preset - 1))]
        elif isinstance(preset, str):
            db = preset
        else:
            db = name if name in dbs else dbs[0]
        if reuse:
            for m in bpy.data.materials:
                tag = m.get('sanctus')
                if tag and tag.get('preset') == db and m.library is None:
                    return m
        before = set(bpy.data.materials)
        with bpy.data.libraries.load(path, link=link) as (src, dst):
            if db not in src.materials:
                raise KeyError(f'{db} not in {path}')
            dst.materials = [db]
        m = dst.materials[0]
        _tag(m, e, db)
        return m
    gname = e.get('group') or e['stem']
    if reuse:
        for g in bpy.data.node_groups:
            tag = g.get('sanctus')
            if tag and tag.get('id') == e['id'] and g.library is None:
                return g
    with bpy.data.libraries.load(path, link=link) as (src, dst):
        if gname not in src.node_groups:
            raise KeyError(f'{gname} not in {path}')
        dst.node_groups = [gname]
    g = dst.node_groups[0]
    _tag(g, e, gname)
    return g


def load_scene_objects(name):
    """Append the example objects of a GN asset (its demo object carries the configured modifier)."""
    e = entry(name)
    path = os.path.join(library_path(), e['blend'])
    with bpy.data.libraries.load(path) as (src, dst):
        dst.objects = list(src.objects)
    return [o for o in dst.objects if o is not None]


# ---------------------------------------------------------------------------- parameters
def main_node(mat):
    """The Sanctus group node in a material (the group with the most inputs feeding the output)."""
    best, nbest = None, -1
    for n in mat.node_tree.nodes:
        if n.bl_idname == 'ShaderNodeGroup' and n.node_tree is not None and not n.get('kfx'):
            k = len(n.inputs)
            if k > nbest:
                best, nbest = n, k
    return best


def socket(mat_or_node, pname, occurrence=0):
    node = main_node(mat_or_node) if isinstance(mat_or_node, bpy.types.Material) else mat_or_node
    hits = [s for s in node.inputs if s.name == pname]
    if not hits:
        low = pname.lower()
        hits = [s for s in node.inputs if s.name.lower() == low]
    if not hits:
        raise KeyError(f'{node.node_tree.name} has no input {pname!r}: {[s.name for s in node.inputs]}')
    return node, hits[min(occurrence, len(hits) - 1)]


def set_params(mat, **params):
    """set_params(mat, Rust_Progress=0.4, Scale=2) - underscores stand for spaces."""
    for k, v in params.items():
        _, s = socket(mat, k.replace('_', ' '))
        if s.type == 'RGBA' and len(v) == 3:
            v = (*v, 1.0)
        s.default_value = v


def key_param(mat, pname, v0, v1, f0=1, f1=90, preset='hard_s', strength=2, cycles=None):
    """Keyframe a parameter of the material's Sanctus group with a timing preset."""
    node, s = socket(mat, pname)
    return core.key_preset(mat.node_tree, core.socket_path(node, s), 0 if not hasattr(s.default_value, '__len__') else 0,
                           preset, v0, v1, f0, f1, strength, deg=False, cycles=cycles)


def drive_time(mat, pname=None, scale=1.0, offset=0.0, every=None):
    """Drive a Sanctus Animate / Animation input with the frame (seconds at 24 fps * scale + offset).
    every=N steps it every N frames (stop-motion). Returns the input name driven."""
    e = None
    try:
        e = entry(mat.get('sanctus', {}).get('id', mat.name))
    except KeyError:
        pass
    if pname is None:
        cands = (e or {}).get('anim', {}).get('time_input') or []
        pname = cands[0] if cands else None
    node = main_node(mat)
    if pname is None:
        for s in node.inputs:
            if s.name.lower() in ('animate', 'animation', 'time', 'iridescence animation', 'animate caustics'):
                pname = s.name
                break
    if pname is None:
        raise KeyError(f'{mat.name}: no Animate / Animation input')
    _, s = socket(node, pname)
    nt = mat.node_tree
    if s.is_linked:
        src = s.links[0].from_node
        if src.bl_idname == 'ShaderNodeValue':
            path = f'nodes["{src.name}"].outputs[0].default_value'
            expr = _time_expr(scale, offset, every)
            core.driver(nt, path, -1, expr)
            return pname
    core.driver(nt, core.socket_path(node, s), -1, _time_expr(scale, offset, every))
    return pname


def _time_expr(scale, offset, every):
    f = f'floor(frame / {int(every)}) * {int(every)}' if every else 'frame'
    return f'{f} / 24 * {scale:g} + {offset:g}'


def drive_param(mat, pname, control, prop='progress', expr='p'):
    """Drive a Sanctus parameter from a control property (expr may use p, e.g. 'p * 0.8 + 0.1')."""
    node, s = socket(mat, pname)
    if prop not in control.keys():
        control[prop] = 0.0
    return core.driver(mat.node_tree, core.socket_path(node, s), -1, expr, [('p', control, f'["{prop}"]')])


def step_seed(mat, pname='Seed', every=2, f0=1, f1=90, jump=7.31):
    """Stop-motion 'boil': the seed jumps every `every` frames (constant keys)."""
    node, s = socket(mat, pname)
    base = s.default_value
    keys = [core.K(f, base + jump * i, interp='CONSTANT') for i, f in enumerate(range(f0, f1 + 1, every))]
    return core.anim(mat.node_tree, core.socket_path(node, s), 0, keys, deg=False)


# ---------------------------------------------------------------------------- applying
def assign(objs, mat, names=None, slot_filter=None):
    """Put `mat` into material slots of objs: every slot (names=None) or slots whose material is in names."""
    n = 0
    for o in objs:
        if not hasattr(o, 'material_slots'):
            continue
        if not o.material_slots and o.type == 'MESH' and names is None:
            o.data.materials.append(mat)
            n += 1
            continue
        for s in o.material_slots:
            if names is None or (s.material is not None and s.material.name in names):
                if slot_filter and not slot_filter(s):
                    continue
                s.link = 'OBJECT' if o.library is None and o.data.library is not None else s.link
                s.material = mat
                n += 1
    return n


def set_coords(mat, space, socket_name=None):
    """Feed the group's Vector / Replace Vector input with Object coordinates of a shared empty, so the texture is
    continuous across parts and needs no UVs (3D procedural materials)."""
    node = main_node(mat)
    cands = [socket_name] if socket_name else ['Vector', 'Replace Vector', 'vector', 'Replace Coords', 'replace coords']
    for c in cands:
        hits = [s for s in node.inputs if s.name == c]
        if hits:
            nt = mat.node_tree
            tc = nt.nodes.new('ShaderNodeTexCoord')
            tc.object = space
            tc.location = node.location + Vector((-260, -200))
            tc.label = 'Shared space'
            nt.links.new(tc.outputs['Object'], hits[0])
            return c
    return None


def ensure_uvs(objs, scale=1.0, name='UVMap'):
    """Give meshes without a UV map a box projection in object space (metres * scale), for Sanctus materials that
    need UVs. Uses bmesh, so it works in background Blender and on any number of objects."""
    import bmesh
    done = 0
    for o in objs:
        if o.type != 'MESH' or o.data.library is not None or o.data.uv_layers:
            continue
        me = o.data
        bm = bmesh.new()
        bm.from_mesh(me)
        uv = bm.loops.layers.uv.new(name)
        sx, sy, sz = (abs(v) for v in o.matrix_world.to_scale())
        for f in bm.faces:
            nx, ny, nz = (abs(c) for c in f.normal)
            for lp in f.loops:
                co = lp.vert.co
                if nz >= nx and nz >= ny:
                    lp[uv].uv = (co.x * sx * scale, co.y * sy * scale)
                elif nx >= ny:
                    lp[uv].uv = (co.y * sy * scale, co.z * sz * scale)
                else:
                    lp[uv].uv = (co.x * sx * scale, co.z * sz * scale)
        bm.to_mesh(me)
        bm.free()
        done += 1
    return done


def engine_notes(name):
    e = entry(name)
    notes = []
    if e['cycles_only']:
        notes.append('Cycles only (uses ' + ', '.join(e.get('special', []) or ['Cycles nodes']) + '); EEVEE shows an approximation')
    if e['uv']:
        notes.append('needs UVs (run ensure_uvs on meshes without them)')
    if e['displacement']:
        notes.append('uses displacement: set material displacement to Displacement and Bump and add subdivision (Cycles)')
    return notes


# ---------------------------------------------------------------------------- smart layers over any material
def output_node(nt):
    outs = [n for n in nt.nodes if n.bl_idname == 'ShaderNodeOutputMaterial']
    act = [n for n in outs if getattr(n, 'is_active_output', False)]
    return (act or outs or [None])[0]


def upstream_principled(nt):
    """The Principled BSDF nodes that feed the active output (through mix / add shaders and reroutes)."""
    out = output_node(nt)
    if out is None or not out.inputs['Surface'].is_linked:
        return []
    found, seen, stack = [], set(), [out.inputs['Surface'].links[0].from_node]
    while stack:
        n = stack.pop()
        if n.name in seen:
            continue
        seen.add(n.name)
        if n.bl_idname == 'ShaderNodeBsdfPrincipled':
            found.append(n)
            continue
        if n.bl_idname in ('ShaderNodeMixShader', 'ShaderNodeAddShader', 'NodeReroute'):
            for s in n.inputs:
                if s.is_linked and (s.type in ('SHADER', 'CUSTOM') or n.bl_idname == 'NodeReroute'):
                    stack.append(s.links[0].from_node)
    return found


CHANNELS = (('Base Color', 'Color Input', 'Color Bake'), ('Metallic', 'Metallic Input', 'Metallic Bake'),
            ('Roughness', 'Roughness Input', 'Roughness Bake'), ('Normal', 'Normal Input', 'Normal Bake'))


# the scratches smart module shares its stem with a texture tool, so it is named by its catalog id
SCRATCHES = ('smodules/smart modules/scratches_texture', {'Scale': 1.2})
SMART_PRESETS = {
    'worn': [('edge_wear', {}), SCRATCHES, ('dirt_ao', {'Strength': 0.9}), ('dust_ao', {'Strength': 0.3}),
             ('roughness_grunge_a', {})],
    'dusty': [('dust_normal', {'Strength': 1.0}), ('dust_ao', {'Strength': 1.0}), ('dirt_ao', {'Strength': 0.5}),
              ('edge_wear', {})],
    'crevice_rust': [('rust_ao', {'Strength': 0.8}), ('dirt_ao', {'Strength': 0.6})],
    'grime': [('dirt_ao', {'Strength': 1.0}), ('roughness_grunge_a', {})],
}


def smart_stack(mat, modules, space=None):
    """Layer Sanctus smart modules over the material's own Principled BSDF(s), in order: each module takes the colour,
    metallic, roughness and normal so far and passes them on; the last feeds the Principled, so its coat, IOR,
    subsurface etc. stay. modules: [(stem, {param: value}), ...] or a SMART_PRESETS key ('worn', 'dusty',
    'crevice_rust', 'grime'). Cycles (the modules use AO / bevel). Returns how many Principled nodes were layered."""
    if isinstance(modules, str):
        modules = SMART_PRESETS[modules]
    nt = mat.node_tree
    done = 0
    for p in upstream_principled(nt):
        src = {}
        for pin, _, _ in CHANNELS:
            s = p.inputs[pin]
            src[pin] = s.links[0].from_socket if s.is_linked else None
        if src['Normal'] is None:
            geo = nt.nodes.new('ShaderNodeNewGeometry')
            geo.location = p.location + Vector((-1400, -400))
            src['Normal'] = geo.outputs['Normal']
        x = p.location.x - 300 * (len(modules) + 1)
        for i, (stem, params) in enumerate(modules):
            g = nt.nodes.new('ShaderNodeGroup')
            g.node_tree = load(stem)
            g.location = (x + 300 * i, p.location.y - 200)
            g['kfx'] = True
            for pin, gin, _ in CHANNELS:
                if gin not in g.inputs:
                    continue
                if src[pin] is not None:
                    nt.links.new(src[pin], g.inputs[gin])
                else:
                    dv = p.inputs[pin].default_value
                    try:
                        g.inputs[gin].default_value = dv
                    except Exception:
                        try:
                            g.inputs[gin].default_value = (dv[0], dv[1], dv[2], 1.0)
                        except Exception:
                            pass
            for k, v in (params or {}).items():
                hits = [s for s in g.inputs if s.name == k]
                if hits:
                    hits[0].default_value = (*v, 1.0) if (hasattr(v, '__len__') and len(v) == 3 and hits[0].type == 'RGBA') else v
            if space is not None:
                for vn in ('Vector', 'vector', 'Replace Vector'):
                    if vn in g.inputs:
                        tc = nt.nodes.new('ShaderNodeTexCoord')
                        tc.object = space
                        tc.location = g.location + Vector((-200, -300))
                        nt.links.new(tc.outputs['Object'], g.inputs[vn])
                        break
            for pin, _, gout in CHANNELS:
                if gout in g.outputs:
                    src[pin] = g.outputs[gout]
        for pin, _, _ in CHANNELS:
            if src[pin] is not None:
                nt.links.new(src[pin], p.inputs[pin])
        done += 1
    return done
