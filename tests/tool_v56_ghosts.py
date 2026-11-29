"""v56: what the 3D view shows that a render does not (and the other way round), preset by preset.

Blender 5.2's Rendered view draws every object that is visible in the view, whatever its Display As - an object shown
as Bounds or Wire is drawn as the solid it is (EEVEE Next took Cycles' behaviour in 4.2) - while F12 goes by
hide_render. Mixxer's source meshes sit in MX_Data with hide_render and Display As Bounds: the ones with faces stand
in the view, still and without a material, in every preset put on after the one that made them.

Blender -b --factory-startup --python tool_v56_ghosts.py -- <src> <analysis_dir> <out_dir> [--keys K1,K2 | --part i/n]
    [--eval 1]

Puts each preset on in turn, in one scene as the app does, and lists every object whose visibility in the view and in
a render differ and that has something to draw (faces, strands, points, a volume, a light), with whether the preset
that is on uses it (a node of its visualizers reads it) or it was left by an earlier one. Also every modifier shown
in one and not in the other, and every object in the view whose faces have no material (they would be white).
Writes <out_dir>/ghosts_<tag>.json after every preset."""
import json
import os
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
OPT = {}
for i, a in enumerate(argv[3:]):
    if a.startswith('--'):
        OPT[a[2:]] = argv[3 + i + 1] if 3 + i + 1 < len(argv) and not argv[3 + i + 1].startswith('--') else '1'
TAG = (OPT.get('part') or 'keys').replace('/', 'of')
sys.path.insert(0, SRC)
import bpy  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache_' + TAG)
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', 'stems', 'analyses', '_camstrip'))
RES_P = os.path.join(OUT, 'ghosts_%s.json' % TAG)
res = {'items': {}, 'errors': [], 'first': {}}


def log(*a):
    print('MXGHOST', *a, flush=True)


def save():
    tmp = RES_P + '.tmp'
    with open(tmp, 'w') as fh:
        json.dump(res, fh, indent=1, default=str)
    os.replace(tmp, RES_P)


def render_visible(sc, vl):
    """name -> True for the objects a render shows: not hide_render, and in a collection of the view layer that is
    neither excluded nor hide_render (nor under one that is)."""
    ok = set()

    def walk(lc, hidden):
        hidden = hidden or lc.exclude or lc.collection.hide_render
        if not hidden:
            for o in lc.collection.objects:
                if not o.hide_render:
                    ok.add(o.name)
        for c in lc.children:
            walk(c, hidden)
    walk(vl.layer_collection, False)
    return ok


def drawable(o, dg=None):
    """What of the object a renderer draws: '' for nothing."""
    try:
        if o.type == 'LIGHT':
            return 'light %s %.0f W' % (o.data.type.lower(), o.data.energy)
        if o.type == 'VOLUME':
            return 'volume'
        if o.type in ('EMPTY', 'CAMERA', 'ARMATURE', 'LATTICE', 'SPEAKER', 'LIGHT_PROBE'):
            return ''
        if dg is not None:
            oe = o.evaluated_get(dg)
            gs = oe.evaluated_geometry()
            bits = []
            if gs.mesh is not None and len(gs.mesh.polygons):
                bits.append('%d faces' % len(gs.mesh.polygons))
            if gs.curves is not None and len(gs.curves.curves):
                bits.append('%d strands' % len(gs.curves.curves))
            if gs.pointcloud is not None and len(gs.pointcloud.points):
                bits.append('%d points' % len(gs.pointcloud.points))
            if gs.volume is not None:
                bits.append('volume')
            try:
                ip = gs.instances_pointcloud()
                if ip is not None and len(ip.points):
                    bits.append('%d instances' % len(ip.points))
            except Exception:
                pass
            return ', '.join(bits)
        if o.type == 'MESH':
            n = len(o.data.polygons)
            mods = [m.type for m in o.modifiers]
            return ('%d faces' % n if n else '') or ('modifiers %s' % mods if mods else '')
        if o.type in ('CURVE', 'FONT', 'SURFACE', 'META', 'CURVES', 'POINTCLOUD', 'GREASEPENCIL'):
            return o.type.lower()
    except Exception as e:
        return 'ERR %r' % (e,)
    return ''


def bare(o, dg):
    """How many of the object's faces - its own and its instances' - have no material: they draw white."""
    n = [0]

    def mesh(me, slots=None):
        if me is None or not len(me.polygons):
            return
        mats = list(slots) if slots is not None else list(me.materials)
        if not mats or all(m is None for m in mats):
            n[0] += len(me.polygons)
        elif any(m is None for m in mats):
            import numpy as np
            idx = np.empty(len(me.polygons), np.int32)
            me.polygons.foreach_get('material_index', idx)
            empty = [i for i, m in enumerate(mats) if m is None]
            n[0] += int(np.isin(idx, empty).sum())

    def walk(gs, depth):
        if gs is None or depth > 4:
            return
        mesh(gs.mesh)
        try:
            refs = gs.instance_references()
        except Exception:
            refs = []
        for r in refs:
            if isinstance(r, bpy.types.GeometrySet):
                walk(r, depth + 1)
            elif isinstance(r, bpy.types.Object) and r.type == 'MESH':
                mesh(r.data, [sl.material for sl in r.material_slots])
    try:
        walk(o.evaluated_get(dg).evaluated_geometry(), 0)
    except Exception:
        return 0
    return n[0]


def groups_of(sc):
    """Every node tree the scene's modifiers and materials run, and the objects their nodes and inputs read."""
    seen, reads = set(), set()

    def tree(t):
        if t is None or t.name in seen:
            return
        seen.add(t.name)
        for n in t.nodes:
            if n.type == 'GROUP' and getattr(n, 'node_tree', None) is not None:
                tree(n.node_tree)
            for s in n.inputs:
                if s.type == 'OBJECT' and getattr(s, 'default_value', None) is not None:
                    reads.add(s.default_value.name)
            ob = getattr(n, 'object', None)
            if ob is not None and hasattr(ob, 'name'):
                reads.add(ob.name)
    for o in sc.objects:
        for m in o.modifiers:
            if m.type == 'NODES' and m.node_group is not None:
                tree(m.node_group)
                for it in m.node_group.interface.items_tree:
                    if getattr(it, 'item_type', '') == 'SOCKET' and \
                            getattr(it, 'socket_type', '') == 'NodeSocketObject':
                        try:
                            v = m[it.identifier]
                        except Exception:
                            v = None
                        if v is not None and hasattr(v, 'name'):
                            reads.add(v.name)
        for sl in getattr(o, 'material_slots', []):
            if sl.material is not None and sl.material.node_tree is not None:
                tree(sl.material.node_tree)
    return reads


def look(sc, vl, use_dg):
    # (the depsgraph first: a combo's cuts key hide_render and hide_viewport, and the keys are written when it is
    # worked out - read before and after, the two would disagree)
    dg = bpy.context.evaluated_depsgraph_get() if use_dg else None
    rv = render_visible(sc, vl)
    reads = groups_of(sc)
    ghosts, mods, white = [], [], []
    for o in sc.objects:
        v, r = bool(o.visible_get()), o.name in rv
        for m in o.modifiers:
            if m.show_viewport != m.show_render and (v or r):
                mods.append({'object': o.name, 'modifier': m.name, 'view': m.show_viewport, 'render': m.show_render})
        if v and use_dg and o.type in ('MESH', 'CURVE', 'FONT', 'SURFACE', 'META'):
            nb = bare(o, dg)
            if nb:
                white.append({'name': o.name, 'faces': nb, 'render': r, 'collections': [c.name for c in
                                                                                         o.users_collection]})
        if v == r:
            continue
        # (a hidden object is not worked out by the view's depsgraph unless something reads it: ask its own data)
        what = drawable(o, dg if (v and use_dg) else None)
        if not what:
            continue
        cols = [c.name for c in o.users_collection]
        mats = [sl.material.name for sl in getattr(o, 'material_slots', []) if sl.material is not None]
        d = o.dimensions
        ghosts.append({'name': o.name, 'type': o.type, 'where': 'view only' if v else 'render only', 'draws': what,
                       'display': o.display_type, 'hide_viewport': o.hide_viewport, 'hide_render': o.hide_render,
                       'collections': cols, 'materials': mats, 'used': o.name in reads,
                       'at': [round(x, 2) for x in o.matrix_world.translation], 'size': [round(x, 2) for x in d]})
    return ghosts, mods, white


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, defaults
    from mixxer.viz import groups
    from mixxer.viz import scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    vl = bpy.context.view_layer
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    g0, m0, w0 = look(sc, vl, True)
    res['stage'] = {'ghosts': g0, 'mods': m0, 'white': w0}
    log('stage', [(g['name'], g['where'], g['draws']) for g in g0])
    order = list(defaults.ORDER)
    if OPT.get('keys'):
        keys = [k for k in OPT['keys'].split(',') if k in defaults.PRESETS]
    elif OPT.get('part'):
        i, n = [int(x) for x in OPT['part'].split('/')]
        keys = order[i - 1::n]
    else:
        keys = order
    t_all = time.time()
    for ki, key in enumerate(keys):
        t = time.time()
        item = res['items'].setdefault(key, {})
        try:
            defaults.apply(key, sc)
            item['label'] = defaults.PRESETS[key][0]
            item['apply_s'] = round(time.time() - t, 2)
            # (an FX Playlist simulation's depsgraph is Mantaflow's: without a display it is left alone)
            use_dg = OPT.get('eval', '1') != '0' and not key.startswith('FXP_SIM_')
            item['ghosts'], item['mods'], item['white'] = look(sc, vl, use_dg)
            for g in item['ghosts']:
                res['first'].setdefault(g['name'], key)
            log('%d/%d' % (ki + 1, len(keys)), key, '%.1fs' % (time.time() - t),
                [(g['name'], g['where'], g['draws'], 'used' if g['used'] else 'left over') for g in item['ghosts']],
                ('mods %d' % len(item['mods'])) if item['mods'] else '',
                ('white %s' % [(w['name'], w['faces']) for w in item['white']]) if item['white'] else '')
        except Exception as e:
            item['error'] = repr(e)
            res['errors'].append([key, traceback.format_exc()[-1500:]])
            log('ERROR', key, repr(e))
        save()
    res['secs'] = round(time.time() - t_all, 1)
    save()
    log('DONE', len(keys), 'presets', 'errors', len(res['errors']), '%.0f s' % (time.time() - t_all))
except Exception:
    traceback.print_exc()
    res['errors'].append(['setup', traceback.format_exc()[-3000:]])
    save()
    log('FAILED')
shutil.rmtree(AD, ignore_errors=True)
