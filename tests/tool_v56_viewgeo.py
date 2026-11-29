"""v56: is the 3D view given the same things to draw as a render? Preset by preset.

tool_v56_ghosts.py compares the objects' own switches (shown in the view, shown in a render). This one compares what
the two are handed: everything the view's depsgraph holds against everything a render's holds - the same objects, the
same faces, points, strands, volumes and lights - so a difference made any other way is seen as well: an emitter
shown in the view only, a node tree that asks Is Viewport, a modifier with other levels for the view, a view that is
simplified, particles shown in part.

Blender -b --factory-startup --python tool_v56_viewgeo.py -- <src> <analysis_dir> <out_dir> [--keys K1,K2 | --part i/n]
    [--frame 469] [--sims 1] [--unhide NAME1,NAME2] [--selftest 1]

Puts each preset on in turn, in one scene as the app does, goes to the frame, counts what the view's depsgraph gives a
renderer (per object, with its instances: faces, points, strands, volumes, lights, particles) and what a render's
gives it (a render engine of this tool's own that draws nothing and only counts: no picture is made), and lists every
object that is drawn in one and not in the other, or drawn in both from different amounts. Also three switches that
can make such a difference: Simplify, Is Viewport nodes in the trees the scene runs, and objects whose instancer shows
in one and not the other. The six simulations are left out of --part (asked with --keys or --sims 1 they are done).
--unhide puts the named objects back in the view after each preset (the view before v56: the tool must list them);
--selftest makes four small objects that differ between the view and a render in the four ways and checks that each
is found. Writes <out_dir>/viewgeo_<tag>.json after every preset."""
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
TAG = (OPT.get('tag') or OPT.get('part') or ('selftest' if OPT.get('selftest') else 'keys')).replace('/', 'of')
FRAME = int(OPT.get('frame', 469))
sys.path.insert(0, SRC)
import bpy  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache_' + TAG)
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', 'stems', 'analyses', '_camstrip'))
RES_P = os.path.join(OUT, 'viewgeo_%s.json' % TAG)
res = {'items': {}, 'errors': [], 'frame': FRAME}
KEYS = ('f', 'p', 'c', 'v', 'l', 'g', 'ps')        # faces, points, strands, volumes, lights, grease pencil, particles
GOT = {}


def log(*a):
    print('MXVGEO', *a, flush=True)


def save():
    tmp = RES_P + '.tmp'
    with open(tmp, 'w') as fh:
        json.dump(res, fh, indent=1, default=str)
    os.replace(tmp, RES_P)


def collect(dg):
    """{object: {'f': faces, 'p': points, 'c': strands, 'v': volumes, 'l': lights, 'g': grease pencil, 'ps':
    particles, 'n': how many things}}: what the depsgraph hands a renderer, an object's instances counted with it.
    (The iterator gives an object once for each kind of geometry it comes to, and once for every instance.)"""
    out = {}
    for inst in dg.object_instances:
        ob = inst.object
        if inst.is_instance:
            top = inst.parent.original.name if inst.parent is not None else '?'
        else:
            if not inst.show_self:
                # (an instancer that is not shown itself: its particles may still be)
                if inst.show_particles and len(ob.particle_systems):
                    st = out.setdefault(ob.original.name, dict.fromkeys(KEYS + ('n',), 0))
                    st['ps'] += sum(len(ps.particles) for ps in ob.particle_systems)
                continue
            top = ob.original.name
        st = out.setdefault(top, dict.fromkeys(KEYS + ('n',), 0))
        st['n'] += 1
        t = ob.type
        d = ob.data
        if t == 'MESH' and d is not None:
            st['f'] += len(d.polygons)
        elif t == 'POINTCLOUD' and d is not None:
            st['p'] += len(d.points)
        elif t == 'CURVES' and d is not None:
            st['c'] += len(d.curves)
        elif t == 'VOLUME':
            st['v'] += 1
        elif t == 'LIGHT':
            st['l'] += 1
        elif t == 'GREASEPENCIL':
            st['g'] += 1
        if not inst.is_instance and inst.show_particles and len(ob.particle_systems):
            st['ps'] += sum(len(ps.particles) for ps in ob.particle_systems)
    return out


class MXV56Probe(bpy.types.RenderEngine):
    """Draws nothing: counts what a render is given."""
    bl_idname = 'MX_V56_PROBE'
    bl_label = 'Mixxer v56 probe'
    bl_use_preview = False

    def render(self, depsgraph):
        try:
            GOT['mode'] = depsgraph.mode
            GOT['stats'] = collect(depsgraph)
        except Exception as e:
            GOT['error'] = repr(e)
        sc = depsgraph.scene
        s = sc.render.resolution_percentage / 100.0
        r = self.begin_result(0, 0, max(1, int(sc.render.resolution_x * s)), max(1, int(sc.render.resolution_y * s)))
        self.end_result(r)


def drawn(st):
    return st is not None and any(st[k] for k in KEYS)


def both(sc):
    """(what the view is given, what a render is given) on the frame the scene is on."""
    view = collect(bpy.context.evaluated_depsgraph_get())
    r = sc.render
    keep = (r.engine, r.use_compositing, r.use_sequencer, r.resolution_percentage, r.filepath)
    GOT.clear()
    try:
        r.engine = 'MX_V56_PROBE'
        r.use_compositing = r.use_sequencer = False
        r.resolution_percentage = 10
        bpy.ops.render.render(write_still=False)
    finally:
        r.engine, r.use_compositing, r.use_sequencer, r.resolution_percentage, r.filepath = keep
    if GOT.get('error') or GOT.get('mode') != 'RENDER' or 'stats' not in GOT:
        raise RuntimeError('the probe render gave nothing: %r' % ({k: v for k, v in GOT.items() if k != 'stats'},))
    return view, GOT['stats']


def compare(view, rend):
    view_only, render_only, differs = [], [], []
    for nm in sorted(set(view) | set(rend)):
        a, b = view.get(nm), rend.get(nm)
        da, db = drawn(a), drawn(b)
        if da and not db:
            view_only.append({'name': nm, 'view': a})
        elif db and not da:
            render_only.append({'name': nm, 'render': b})
        elif da and db and any(a[k] != b[k] for k in KEYS + ('n',)):
            differs.append({'name': nm, 'view': a, 'render': b})
    tot = {w: {k: sum(st[k] for st in d.values()) for k in KEYS} for w, d in (('view', view), ('render', rend))}
    return view_only, render_only, differs, tot


def switches(sc):
    """Simplify; the Is Viewport nodes in the trees the scene's modifiers run; objects whose instancer shows in one
    and not in the other."""
    seen, isv = set(), []

    def tree(t):
        if t is None or t.name in seen:
            return
        seen.add(t.name)
        for n in t.nodes:
            if n.bl_idname == 'GeometryNodeIsViewport':
                isv.append(t.name)
            if n.type == 'GROUP' and getattr(n, 'node_tree', None) is not None:
                tree(n.node_tree)
    inst = []
    for o in sc.objects:
        for m in o.modifiers:
            if m.type == 'NODES' and m.node_group is not None:
                tree(m.node_group)
        if o.show_instancer_for_viewport != o.show_instancer_for_render and \
                (len(o.particle_systems) or o.instance_type != 'NONE'):
            inst.append(o.name)
    return {'simplify': bool(sc.render.use_simplify), 'is_viewport': sorted(set(isv)), 'instancer': inst}


def selftest(sc):
    """Four objects that differ between the view and a render, each in one way: the tool has to find each."""
    import bmesh

    def cube(name, x):
        me = bpy.data.meshes.new(name)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new(name, me)
        o.location = (x, 0.0, 0.0)
        sc.collection.objects.link(o)
        return o
    a = cube('T_render_hidden', 0.0)
    a.hide_render = True                                        # 1: the object's own switch (v56's case)
    b = cube('T_is_viewport', 2.0)                              # 2: a tree that asks Is Viewport
    ng = bpy.data.node_groups.new('T_IsViewport', 'GeometryNodeTree')
    ng.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
    ng.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    n_out = ng.nodes.new('NodeGroupOutput')
    n_isv = ng.nodes.new('GeometryNodeIsViewport')
    n_sw = ng.nodes.new('GeometryNodeSwitch')
    n_sw.input_type = 'GEOMETRY'
    n_c = ng.nodes.new('GeometryNodeMeshCube')
    n_s = ng.nodes.new('GeometryNodeMeshIcoSphere')
    ng.links.new(n_isv.outputs[0], n_sw.inputs['Switch'])
    ng.links.new(n_c.outputs['Mesh'], n_sw.inputs['False'])
    ng.links.new(n_s.outputs['Mesh'], n_sw.inputs['True'])
    ng.links.new(n_sw.outputs[0], n_out.inputs[0])
    b.modifiers.new('T', 'NODES').node_group = ng
    c = cube('T_subsurf', 4.0)                                  # 3: other levels for the view
    m = c.modifiers.new('T', 'SUBSURF')
    m.levels, m.render_levels = 1, 2
    d = cube('T_emitter', 6.0)                                  # 4: an emitter shown in the view only
    d.modifiers.new('T', 'PARTICLE_SYSTEM')
    d.show_instancer_for_render = False
    e = cube('T_same', 8.0)                                     # and one that is the same in both
    sc.frame_set(FRAME)
    view, rend = both(sc)
    vo, ro, df, tot = compare(view, rend)
    sw = switches(sc)
    names = lambda L: sorted(x['name'] for x in L)              # noqa: E731
    checks = [
        ('an object kept out of a render is found as view only', 'T_render_hidden' in names(vo)),
        ('a tree that asks Is Viewport is found: drawn from different amounts, and its node named',
         'T_is_viewport' in names(df) and 'T_IsViewport' in sw['is_viewport']),
        ('a modifier with other levels for the view is found', 'T_subsurf' in names(df)),
        ('an emitter shown in the view only is found, and named among the instancers',
         ('T_emitter' in names(vo) or 'T_emitter' in names(df)) and 'T_emitter' in sw['instancer']),
        ('an object that is the same in both is not listed', 'T_same' not in names(vo) + names(ro) + names(df)),
    ]
    for nm, ok in checks:
        log('CHECK', nm, 'ok' if ok else 'FAIL')
    res['selftest'] = {'checks': [[n, bool(k)] for n, k in checks], 'view_only': vo, 'render_only': ro, 'differs': df,
                       'switches': sw}
    for o in (a, b, c, d, e):
        bpy.data.objects.remove(o)
    save()
    log('SELFTEST', 'DONE %d/%d' % (sum(1 for _n, k in checks if k), len(checks)))


try:
    bpy.utils.register_class(MXV56Probe)
    import mixxer
    mixxer.register()
    from mixxer import bake, defaults
    from mixxer.viz import groups
    from mixxer.viz import scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    if OPT.get('selftest'):
        selftest(sc)
        keys = []
    else:
        order = list(defaults.ORDER)
        if OPT.get('keys'):
            keys = [k for k in OPT['keys'].split(',') if k in defaults.PRESETS]
        elif OPT.get('part'):
            i, n = [int(x) for x in OPT['part'].split('/')]
            keys = order[i - 1::n]
        else:
            keys = order
        if not OPT.get('keys') and not OPT.get('sims'):
            keys = [k for k in keys if not k.startswith('FXP_SIM_')]
    unhide = [x for x in OPT.get('unhide', '').split(',') if x]
    t_all = time.time()
    for ki, key in enumerate(keys):
        t = time.time()
        item = res['items'].setdefault(key, {})
        try:
            defaults.apply(key, sc)
            item['label'] = defaults.PRESETS[key][0]
            for nm in unhide:
                o = bpy.data.objects.get(nm)
                if o is not None:
                    o.hide_viewport = False
            sc.frame_set(FRAME)
            view, rend = both(sc)
            item['view_only'], item['render_only'], item['differs'], item['totals'] = compare(view, rend)
            item['switches'] = switches(sc)
            item['objects'] = [len(view), len(rend)]
            item['secs'] = round(time.time() - t, 2)
            sw = item['switches']
            log('%d/%d' % (ki + 1, len(keys)), key, '%.1fs' % (time.time() - t),
                'view', item['totals']['view']['f'], 'render', item['totals']['render']['f'],
                ('VIEW ONLY %s' % [(x['name'], {k: v for k, v in x['view'].items() if v}) for x in item['view_only']])
                if item['view_only'] else '',
                ('RENDER ONLY %s' % [(x['name'], {k: v for k, v in x['render'].items() if v})
                                     for x in item['render_only']]) if item['render_only'] else '',
                ('DIFFERS %s' % [(x['name'], {k: (x['view'][k], x['render'][k]) for k in KEYS + ('n',)
                                              if x['view'][k] != x['render'][k]}) for x in item['differs']])
                if item['differs'] else '',
                ('SWITCHES %s' % {k: v for k, v in sw.items() if v}) if any(sw.values()) else '')
        except Exception as e:
            item['error'] = repr(e)
            res['errors'].append([key, traceback.format_exc()[-1500:]])
            log('ERROR', key, repr(e))
        save()
    res['secs'] = round(time.time() - t_all, 1)
    save()
    if not OPT.get('selftest'):
        log('DONE', len(keys), 'presets', 'errors', len(res['errors']), '%.0f s' % (time.time() - t_all))
except Exception:
    traceback.print_exc()
    res['errors'].append(['setup', traceback.format_exc()[-3000:]])
    save()
    log('FAILED')
shutil.rmtree(AD, ignore_errors=True)
