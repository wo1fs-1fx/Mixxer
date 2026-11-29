"""v56: nothing in the view that a render does not show ("there is like a white mesh that is static that seems to be
apart of the preset, can u ensure there arent any others like this").

Blender's Rendered view draws every object that is visible in the view, whatever its Display As (since 4.2 an object
shown as Bounds or Wire is drawn as the solid it is), while a render goes by hide_render. Mixxer's source meshes were
kept out of sight with hide_render and Display As Bounds: the three with faces - the lattice's tile, the sponge, the
gyroid - stood in the view white and still, in the presets that read them and in every preset put on afterwards; and
three FX Playlist simulations brought their source and collider meshes, hidden only in a render.

  the rule (bake.hide_data, bake.tidy_data): a data object with something to draw is off in the views; the song's
    data meshes, which are points, stay as they were
  the sixteen presets that read a source mesh: nothing shows in the view that a render leaves out, their visualizers
    are built as before (the same geometry with the source shown and off), and they still move with the song
  nothing is left standing under the next preset; a Look put on by itself; a file from before v56 opened
  the simulations: their sources and colliders off in the view (fxplaylist.hide_unrendered), an object whose showing
    is keyed left alone (the Fractal Rooms' cuts, the same in the view and in a render)
  a sample of all the presets: nothing view-only or render-only but the two parked lamps (Strike, End: sources of
    the lights at the bolts, a kilometre below), no face without a material in the view
  rendered (all): a render is the same picture as before; the view, rendered with what it used to show let in, is not

Blender -b --factory-startup --python bl_v56.py -- <src> <analysis_dir> <out_dir> [all|norender]
"""
import json
import os
import shutil
import sys
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
WHAT = argv[3] if len(argv) > 3 else 'all'
sys.path.insert(0, SRC)
os.makedirs(OUT, exist_ok=True)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', '_camstrip', 'stems', 'analyses'))
res = {'errors': [], 'checks': {}, 'info': {}}
SOURCES = {'MX_DATA_LatticeTunnel': ('DK_LATTICE', 'DK_LATTICEICE', 'DK_LATTICETWIST', 'DK_LATTICECOIL',
                                     'DK_LATTICEEMBER', 'DK_LATTICEISO', 'DK_LATTICEGUT', 'DK_LATTICEDITHER',
                                     'DK_ISOLATTICE', 'MF_CLASHLATTICE', 'WF_CYANIDE', 'WF_MIXLATTICE'),
           'MX_DATA_MengerLantern': ('CGM_MENGER', 'CGM_MENGERDRIFT'),
           'MX_DATA_GyroidCore': ('CGM_GYROID', 'CGM_GYROIDDRIFT')}
SIM_HELPERS = {'FXP_SIM_CRYO_TUBE': ('Cryo Collider', 'Cryo Source'), 'FXP_SIM_MELT': ('Melting Head',),
               'FXP_SIM_SMOKE_FILL': ('Smoke Source',)}
PARKED = ('MX_Rig_Strike', 'MX_Rig_End')            # (lamps the bolts' lights are copies of: a kilometre below)


def log(*a):
    print('MXV56', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def save():
    with open(os.path.join(OUT, 'result.json'), 'w') as fh:
        json.dump(res, fh, indent=1, default=str)


def render_visible(vl):
    ok = set()

    def walk(lc, hidden):
        hidden = hidden or lc.exclude or lc.collection.hide_render
        if not hidden:
            ok.update(o.name for o in lc.collection.objects if not o.hide_render)
        for c in lc.children:
            walk(c, hidden)
    walk(vl.layer_collection, False)
    return ok


def draws(o):
    """Has the object, as it is kept, something a renderer draws?"""
    if o.type == 'MESH':
        return len(o.data.polygons) > 0 or any(m.type == 'NODES' for m in o.modifiers)
    return o.type in ('LIGHT', 'VOLUME', 'CURVE', 'FONT', 'SURFACE', 'META', 'CURVES', 'POINTCLOUD')


def differ(sc, evaluate=True):
    """[(name, 'view only' | 'render only')] for the objects with something to draw that the view and a render
    do not both show (the depsgraph first: keyed showing is written when it is worked out)."""
    if evaluate:
        bpy.context.evaluated_depsgraph_get()
    rv = render_visible(bpy.context.view_layer)
    out = []
    for o in sc.objects:
        v, r = bool(o.visible_get()), o.name in rv
        if v != r and draws(o):
            out.append((o.name, 'view only' if v else 'render only'))
    return sorted(out)


def geo(o):
    """What the visualizer is built as, in numbers: (faces, points, strands, instances, sum of |position|)."""
    dg = bpy.context.evaluated_depsgraph_get()
    gs = o.evaluated_get(dg).evaluated_geometry()
    out = [0, 0, 0, 0, 0.0]
    if gs.mesh is not None:
        out[0], out[1] = len(gs.mesh.polygons), len(gs.mesh.vertices)
        if out[1]:
            a = np.empty(out[1] * 3, np.float32)
            gs.mesh.vertices.foreach_get('co', a)
            out[4] = round(float(np.abs(a.astype(np.float64)).sum()), 2)
    if gs.curves is not None:
        out[2] = len(gs.curves.curves)
    try:
        ip = gs.instances_pointcloud()
        out[3] = len(ip.points) if ip is not None else 0
    except Exception:
        pass
    return tuple(out)


try:
    import mixxer
    mixxer.register()
    from mixxer import addon, bake, defaults
    from mixxer.viz import fxplaylist, groups, layers
    from mixxer.viz import scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    start = int(bpy.data.objects['MX_DATA_Chan'].get('mx_start', sc.frame_start))
    F0 = start + int(round(20.0 * info['fps']))
    D = bpy.data.objects

    # ------------------------------------------------------------------ the rule
    c = bpy.data.collections[bake.DATA_COLL]
    me = bpy.data.meshes.new('v56 faces')
    me.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
    a = bpy.data.objects.new('v56 faces', me)
    me2 = bpy.data.meshes.new('v56 points')
    me2.vertices.add(8)
    b = bpy.data.objects.new('v56 points', me2)
    c.objects.link(a)
    c.objects.link(b)
    r1, r2, r3 = bake.hide_data(a), bake.hide_data(a), bake.hide_data(b)
    check('a data mesh with faces is switched off in the views, once; one that is only points is left as it was',
          r1 is True and r2 is False and r3 is False and a.hide_viewport and not b.hide_viewport and
          bake.hide_data(None) is False, r1, r2, r3)
    a.hide_viewport = False
    n = bake.tidy_data()
    check('the data collection tidied: the mesh with faces off again, the song\'s own data meshes - points - untouched',
          n == 1 and a.hide_viewport and not b.hide_viewport and
          all(not D[nm].hide_viewport and not len(D[nm].data.polygons)
              for nm in ('MX_DATA_Chan', 'MX_DATA_Spec', 'MX_DATA_Wave')), n)
    for o_ in (a, b):
        bpy.data.objects.remove(o_)

    # ------------------------------------------------------------------ Lattice Isolines, the preset in the picture
    defaults.apply('DK_LATTICEISO', sc)
    sc.frame_set(F0)
    src = D.get('MX_DATA_LatticeTunnel')
    lays = {o.name: o for o in layers.layer_objects()}
    d0 = differ(sc)
    check('Lattice Isolines: the lattice\'s source tile (its faces without a material) is off in the views as in a '
          'render, and nothing in the view that a render leaves out',
          src is not None and len(src.data.polygons) > 10000 and not src.material_slots and src.hide_viewport and
          src.hide_render and not src.visible_get() and d0 == [], d0)
    g_off = {n_: geo(o) for n_, o in lays.items()}
    src.hide_viewport = False
    sc.frame_set(F0)
    g_on = {n_: geo(o) for n_, o in lays.items()}
    shown = differ(sc)
    src.hide_viewport = True
    sc.frame_set(F0)
    check('its visualizers are built the same with the source off as with it shown (the nodes read it all the same); '
          'shown, it is what the view had and a render had not',
          g_off == g_on and all(g[0] > 1000 for g in g_off.values()) and len(g_off) == 2 and
          shown == [('MX_DATA_LatticeTunnel', 'view only')], g_off, shown)
    sc.frame_set(F0 + 12)
    g_later = {n_: geo(o) for n_, o in lays.items()}
    sc.frame_set(F0)
    check('and they still move with the song: both are different half a second later',
          all(g_later[n_] != g_off[n_] for n_ in g_off), g_later)

    # ------------------------------------------------------------------ the sixteen presets that read a source mesh
    bad, built = [], {}
    for src_name, keys in SOURCES.items():
        for key in keys:
            defaults.apply(key, sc)
            sc.frame_set(F0)
            s_ = D.get(src_name)
            df = [x for x in differ(sc) if x[0] not in PARKED]
            gs_ = [geo(o) for o in layers.layer_objects()]
            built[key] = gs_
            if s_ is None or not s_.hide_viewport or not s_.hide_render or df or not gs_ or \
                    not all(g[0] + g[2] + g[3] > 0 for g in gs_):
                bad.append((key, df, gs_))
    check('the %d presets that read a source mesh with faces (the lattice 12, the sponge 2, the gyroid 2): the source '
          'off in the views, nothing view-only, every visualizer built' % sum(len(k) for k in SOURCES.values()),
          not bad and len(built) == 16, bad[:3])
    # (the sponge and the gyroid: the same with the source shown)
    same = []
    for key, src_name in (('CGM_MENGER', 'MX_DATA_MengerLantern'), ('CGM_GYROID', 'MX_DATA_GyroidCore')):
        defaults.apply(key, sc)
        sc.frame_set(F0)
        g1 = [geo(o) for o in layers.layer_objects()]
        D[src_name].hide_viewport = False
        sc.frame_set(F0)
        g2 = [geo(o) for o in layers.layer_objects()]
        D[src_name].hide_viewport = True
        same.append((key, g1 == g2, g1))
    check('the sponge and the gyroid are built the same with their source off as with it shown',
          all(s[1] for s in same), same)

    # ------------------------------------------------------------------ nothing left standing
    defaults.apply('MD_ROLLINGHUD', sc)
    sc.frame_set(F0)
    left = [o.name for o in sc.objects if o.name in SOURCES and o.visible_get()]
    check('under the next preset (Rolling HUD, after the lattice, the sponge and the gyroid) their sources are still '
          'in the file and none of them in the view', left == [] and all(nm in D for nm in SOURCES) and
          differ(sc) == [], left, differ(sc))

    # ------------------------------------------------------------------ a file from before v56
    for nm in SOURCES:
        D[nm].hide_viewport = False                 # (as every file saved before v56 has them)
    before = differ(sc)
    addon._on_load(None)
    after = differ(sc)
    check('a file from before v56 (its three sources in the view): opening it puts them out of the views',
          sorted(n_ for n_, _w in before) == sorted(SOURCES) and after == [] and
          all(D[nm].hide_viewport for nm in SOURCES), before, after)
    for nm in SOURCES:
        D[nm].hide_viewport = False
    layers.apply_look('LATTICE_ISO')
    check('and so does putting a Look on by itself', differ(sc) == [] and all(D[nm].hide_viewport for nm in SOURCES),
          differ(sc))
    for nm in SOURCES:
        D[nm].hide_viewport = False
    fp = os.path.join(OUT, 'v56_before.blend')
    bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True)
    for nm in SOURCES:
        D[nm].hide_viewport = True
    bpy.ops.wm.open_mainfile(filepath=fp, load_ui=False)
    sc = bpy.context.scene
    D = bpy.data.objects
    lays = layers.layer_objects()
    sc.frame_set(F0)
    check('saved that way and opened: the sources out of the views, the Look\'s visualizers built',
          all(D[nm].hide_viewport for nm in SOURCES) and differ(sc) == [] and len(lays) == 2 and
          all(geo(o)[0] > 1000 for o in lays), differ(sc), [geo(o) for o in lays])

    # ------------------------------------------------------------------ FX Playlist: the simulations' helpers
    me = bpy.data.meshes.new('v56 helper')
    me.from_pydata([(0, 0, 0), (1, 0, 0), (0, 1, 0)], [], [(0, 1, 2)])
    h1 = bpy.data.objects.new('v56 helper', me)
    h2 = bpy.data.objects.new('v56 keyed', me)
    h3 = bpy.data.objects.new('v56 shown', me)
    h4 = bpy.data.objects.new('v56 empty', None)
    for o_ in (h1, h2, h3, h4):
        sc.collection.objects.link(o_)
    h1.hide_render = h2.hide_render = h4.hide_render = True
    h2.keyframe_insert('hide_render', frame=1)
    n = fxplaylist.hide_unrendered([h1, h2, h3, h4, None])
    check('hide_unrendered: what is kept out of a render goes out of the views; not what a render shows, not an '
          'object whose showing is keyed, not an empty',
          n == 1 and h1.hide_viewport and not h2.hide_viewport and not h3.hide_viewport and not h4.hide_viewport, n)
    for o_ in (h1, h2, h3, h4):
        bpy.data.objects.remove(o_)
    sims = []
    for key, names in SIM_HELPERS.items():
        defaults.apply(key, sc)
        hs = [D.get(nm) for nm in names]
        ok1 = all(h is not None and h.hide_render and h.hide_viewport and not h.visible_get() for h in hs)
        df = differ(sc, evaluate=False)             # (a simulation's depsgraph is Mantaflow's: left alone here)
        doms = [o for o in sc.objects if any(m.type == 'FLUID' and m.fluid_type == 'DOMAIN' for m in o.modifiers)]
        ok2 = bool(doms) and all(o.visible_get() and not o.hide_render for o in doms)
        # a file from before: the helpers in the view again, then tidied
        for h in hs:
            if h is not None:
                h.hide_viewport = False
        n = fxplaylist.tidy(sc)
        ok3 = n == len(names) and all(h is not None and h.hide_viewport for h in hs)
        sims.append((key, ok1, df, ok2, ok3))
    check('the three simulations that bring source and collider meshes (Cryo Tube 2, Melt 1, Fill a Shape with Smoke '
          '1): off in the views, the fluid itself shown in both, nothing view-only; a file from before is tidied',
          all(s[1] and s[2] == [] and s[3] and s[4] for s in sims), sims)
    defaults.apply('FXP_X_ROOMS', sc)
    sc.frame_set(F0)
    keyed = []
    for o_ in sc.objects:
        fcs = {fc.data_path: [tuple(k.co) for k in fc.keyframe_points] for fc in bake._fcurves(o_)
               if fc.data_path in ('hide_render', 'hide_viewport')} if o_.animation_data and \
            o_.animation_data.action else {}
        if fcs:
            keyed.append((o_.name, fcs.get('hide_render') == fcs.get('hide_viewport') and len(fcs) == 2))
    check('Fractal Rooms: its rooms\' cuts keyed the same for the view and for a render (%d objects), left as they '
          'were, and the two agree' % len(keyed), len(keyed) >= 3 and all(k[1] for k in keyed) and differ(sc) == [],
          differ(sc), keyed[:4])

    # ------------------------------------------------------------------ the parked lamps, and a sample of everything
    defaults.apply('MTR_LIGHTNING', sc)
    sc.frame_set(F0)
    lamp = D.get('MX_Rig_Strike')
    check('Lightning in the Clouds: the one thing in the view a render leaves out is the lamp the bolts\' lights are '
          'copies of, parked a kilometre below (its own light reaches nothing)',
          lamp is not None and lamp.type == 'LIGHT' and lamp.hide_render and lamp.matrix_world.translation.z < -900 and
          differ(sc) == [('MX_Rig_Strike', 'view only')], differ(sc))
    order = list(defaults.ORDER)
    sample = order[5::12] + ['DK_THROAT', 'BN_LAYERS', 'MD_VIDEOSYNTH', 'CC_LIGHTWIND', 'FXP_SIM_DRY_ICE',
                             'FXP_X_HOLE', 'SM_IRISWALL', 'WF_EYEREAL']
    sample = list(dict.fromkeys(k for k in sample if k in defaults.PRESETS))
    bad = []
    for key in sample:
        try:
            defaults.apply(key, sc)
            sim = key.startswith('FXP_SIM_')
            if not sim:
                sc.frame_set(F0)
            df = [x for x in differ(sc, evaluate=not sim) if x[0] not in PARKED]
            if df:
                bad.append((key, df))
        except Exception as e:
            bad.append((key, repr(e)))
    check('%d presets through the whole list: the view and a render show the same objects (the two parked lamps '
          'aside)' % len(sample), not bad and len(sample) >= 45 and len(order) == 498, bad[:4])

    # ------------------------------------------------------------------ rendered
    if WHAT == 'all':
        def shot(tag):
            p = os.path.join(OUT, 'v56_%s.png' % tag)
            sc.render.filepath = p
            bpy.ops.render.render(write_still=True)
            im = bpy.data.images.load(p)
            w, h = im.size
            a_ = np.empty(w * h * 4, np.float32)
            im.pixels.foreach_get(a_)
            bpy.data.images.remove(im)
            return a_.reshape(h, w, 4)[..., :3].astype(np.float64)

        defaults.apply('DK_LATTICEISO', sc)
        sc.render.resolution_percentage = 25
        sc.render.image_settings.file_format = 'PNG'
        sc.frame_set(F0)
        src = D['MX_DATA_LatticeTunnel']
        r_a, r_b = shot('render_a'), shot('render_b')
        noise = float(np.abs(r_a - r_b).mean())
        src.hide_viewport = False                   # (a render does not look at it)
        sc.frame_set(F0)
        r_c = shot('render_source_in_view')
        src.hide_viewport = True
        d_render = float(np.abs(r_c - r_a).mean())
        # what the view used to show: the source let into the render for a frame
        coll = bpy.data.collections[bake.DATA_COLL]
        src.hide_render = False
        coll.hide_render = False
        sc.frame_set(F0)
        r_v = shot('view_before')
        src.hide_render = True
        coll.hide_render = True
        sc.frame_set(F0)
        r_d = shot('render_back')
        d_view, d_back = float(np.abs(r_v - r_a).mean()), float(np.abs(r_d - r_a).mean())
        res['info']['render'] = {'noise': noise, 'source_in_view': d_render, 'view_before': d_view, 'back': d_back}
        thr = max(3.0 * noise, 2.5e-4)
        check('rendered, Lattice Isolines: a render is the same picture whether its source is in the view or not; '
              'with the source let in - what the view used to show - the picture is another one; and back',
              d_render <= thr and d_view > 0.01 and d_view > 20 * thr and d_back <= thr,
              'noise %.5f, source in view %.5f, view before %.4f, back %.5f' % (noise, d_render, d_view, d_back))
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
save()
shutil.rmtree(AD, ignore_errors=True)
n_ok = sum(1 for v in res['checks'].values() if v)
log('DONE %d/%d errors %d' % (n_ok, len(res['checks']), len(res['errors'])))
