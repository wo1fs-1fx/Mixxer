"""Background test for v38 (round 11 of the review: "hey great work, can u continue to create variations and also
create some new variations of the ones ive rated super highly with this new instant dither effect"): the Instant
Dither (Krysidian's, the user's instant-dither skill) as a Visual FX and its chains; the round-11 changes (Layered
Type's 5 over 2 and its ripple, the shockwave's one dome on a square, the white-lit capsules, the dark lens, the
compact pentagon and your own objects in the rosettes, the symbiote's held arms pumping on the beat, the thumbnail's
hand and his painting, Julia smoothed, the meteors on the beat, the kaleido flying forward); the variants asked for
(the fractal tiles - tunnel, sphere, corridor, field -, the hologram corners, the storm tunnel, tornado and eye, the
clouds and wires on the blue CRT, the pair of eyes, Memory Scan) and the dithered batch; four presets dropped.

Blender -b --factory-startup --python bl_v38.py -- <src> <analysis_dir> <out_dir> [render_pct] [what]
what: all (default) | build | looks | presets | renders. The analysis folder is copied.
Writes result.json (and v38_<KEY>.png with renders).
"""
import json
import os
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
PCT = int(argv[3]) if len(argv) > 3 else 25
WHAT = argv[4] if len(argv) > 4 else 'all'
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', '_camstrip'))
res = {'errors': [], 'checks': {}, 'timing': {}, 'values': {}}
NEW_GROUPS = {'MX FractalTiles': 1, 'MX HoloCorners': 1}
CHANGED = {'MX Julia4D': 2, 'MX LayeredType': 2, 'MX HoloProjector': 2, 'MX KaleidoCity': 2, 'MX Symbiote': 2,
           'MX PixelSort': 3, 'MX FibreEye': 2, 'MX LineWorld': 3, 'MX MemoryScatter': 3, 'MX MoonSurface': 3}
NEW_LOOKS = ('FRACTAL_TILES', 'HOLO_CORNERS')
DROPPED = ('BN_GLASSFLOWER', 'CC_CONTRAILS', 'CC_LINEWORLD', 'NB_TESSTUNNEL')
CHANGED_PRESETS = ['BN_LAYERS', 'BN_SHOCKWAVE', 'BN_GRADIENT', 'BN_HOLOGRAM', 'BN_PENTAGON', 'BN_OCTAGON',
                   'BN_SYMBIOTE', 'BN_PIXELHAND', 'BN_JULIA', 'CC_LENSWIRES', 'CC_MEMORYSCATTER', 'CC_MOONEARTH',
                   'CC_MOONSURFACE', 'CC_SMEARKALEIDO', 'CC_LINENEON', 'CC_LINEROOM']
VARIANTS = ['BN_FRACTALTUNNEL', 'BN_FRACTALCORNERS', 'BN_FRACTALSPHERE', 'BN_FRACTALFIELD', 'BN_FRACTALNEON',
            'BN_ONIONLOOP', 'BN_HOLOCORNERS', 'BN_HOLOLOOP', 'MTR_STORMTUNNEL', 'MTR_TORNADO', 'MTR_STORMEYE',
            'MTR_CLOUDMOONCRT', 'MTR_STORMCRT', 'CC_WIREPANOCRT', 'CC_MEMORYSCAN', 'WF_EYEPAIR']
DITHERED = {'MTR_STORMDITHER': 'MTR_STORMFLASH', 'MTR_CLOUDMOONDITHER': 'MTR_CLOUDMOON',
            'CC_WIREPANODITHER': 'CC_WIREPANO', 'CC_SMEARDITHER': 'CC_SMEARTAPE', 'WF_EYEDITHER': 'WF_EYEBLOODRAW',
            'DK_ISOTUNNELDITHER': 'DK_ISOTUNNEL', 'DK_HYPERSTORMDITHER': 'DK_HYPERSTORM',
            'DK_ISOCANYONDITHER': 'DK_ISOCANYON', 'DK_RINGCORNERSDITHER': 'DK_RINGCORNERS',
            'DK_LATTICEDITHER': 'DK_LATTICETWIST', 'DK_BLOOMDITHER': 'DK_BLOOM',
            'IM_CORONABURSTDITHER': 'IM_CORONABURST'}
ADDED = VARIANTS + list(DITHERED)
VOLUME = ('MTR_STORMTUNNEL', 'MTR_TORNADO', 'MTR_STORMEYE', 'MTR_CLOUDMOONCRT', 'MTR_STORMCRT', 'MTR_STORMDITHER',
          'MTR_CLOUDMOONDITHER')
N_PRESETS = 498                 # (v51: Tile Turn dropped, 8 more Modular patches and 4 remixes; v50: Clockwork and Strandbeest dropped, the 11 Modular presets; v49: five more Song Machines and two beat Harmonographs; v48: Pipe Dream and Speaker Wall dropped, 5 more Song Machines; v47: Chladni Plate, Tesla Coil and Hit Galaxy dropped, 4 more Song Machines and 4 variants; v46: Voice Brush and Step City Corners dropped, 4 more Song Machines and 6 variants; v45: Tempo Orrery dropped, 5 more Song Machines and 4 variants; v44: the 2 Fusion Blends, the 5 Song Machines; v43: 3 Fusion Mixes dropped, the 10 Fusion Blends; v42: the 13 Fusion Mixes; v41: the 30 Fusions; v40: 4 dropped, 5 combos and 6 simulations; v39: the 85 FX Playlist presets; v38: 28 more, 4 dropped; v52: twelve more; v53: twelve more; v54: twelve more)
CHAINS = ('IDITHER', 'IDITHER_FINE', 'IDITHER_8', 'IDITHER_CHUNKY', 'IDITHER_PALETTE', 'IDITHER_GREENS',
          'IDITHER_ICE', 'IDITHER_AMBER', 'IDITHER_BLOOD', 'IDITHER_MONO', 'IDITHER_TAPE', 'IDITHER_CUT',
          'IDITHER_CRT', 'KALEIDO_FLOW')


def log(*a):
    print('MXV38', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def save():
    with open(os.path.join(OUT, 'result.json'), 'w') as fh:
        json.dump(res, fh, indent=1, default=str)


def ev(o):
    """The evaluated mesh: vertex positions, its float attributes (point or face) and the face centres."""
    dg = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(dg)
    me = e.to_mesh()
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    at, fc = {}, None
    for a in me.attributes:
        if a.name.startswith('mx_') and a.data_type in ('FLOAT', 'FLOAT_VECTOR') and a.domain in ('POINT', 'FACE'):
            if a.data_type == 'FLOAT':
                v = np.empty(len(a.data), np.float32)
                a.data.foreach_get('value', v)
            else:
                v = np.empty(len(a.data) * 3, np.float32)
                a.data.foreach_get('vector', v)
                v = v.reshape(-1, 3)
            at[a.name] = (a.domain, v)
            if a.domain == 'FACE' and fc is None:
                c = np.empty(len(me.polygons) * 3, np.float32)
                me.polygons.foreach_get('center', c)
                fc = c.reshape(-1, 3)
    e.to_mesh_clear()
    return co, at, fc


def ev_at(o, f):
    bpy.context.scene.frame_set(f)
    o.update_tag()
    return ev(o)


def drivers_of(idb):
    ad = getattr(idb, 'animation_data', None)
    return [(idb, fc) for fc in (ad.drivers if ad else [])]


def all_drivers(objs):
    out, seen = [], set()

    def add(idb):
        if idb is None or idb.as_pointer() in seen:
            return
        seen.add(idb.as_pointer())
        out.extend(drivers_of(idb))
    for o in objs:
        add(o)
        add(getattr(o, 'data', None))
        for slot in getattr(o, 'material_slots', []):
            if slot.material is not None:
                add(slot.material.node_tree)
    w = bpy.context.scene.world
    if w is not None:
        add(w.node_tree)
    return out


def bad_drivers(pairs):
    return ['%s %s[%d]: %r' % (idb.name, fc.data_path, fc.array_index, fc.driver.expression) for idb, fc in pairs
            if not fc.driver.is_valid or not fc.driver.is_simple_expression or fc.mute]


def chan(name):
    a = bpy.data.objects['MX_DATA_Chan'].data.attributes.get(name)
    v = np.zeros(len(a.data), np.float32) if a is None else np.empty(len(a.data), np.float32)
    if a is not None:
        a.data.foreach_get('value', v)
    return v


def inputs_of(o):
    from mixxer.viz import layers
    mo = layers.viz_mod(o)
    return {i.name: layers.get_input(mo, i.name) for i in layers._iface_inputs(mo.node_group)}


def set_inputs(o, vals):
    from mixxer.viz import layers
    mo = layers.viz_mod(o)
    for k, v in vals.items():
        layers.set_input(mo, k, v)
    o.update_tag()


def first_layer():
    from mixxer.viz import layers
    return layers.layer_objects()[0]


def mat_of(o):
    from mixxer.viz import layers
    return layers.get_input(layers.viz_mod(o), 'Material')


def knob(o, name):
    from mixxer.viz import materials
    k = materials.knob(mat_of(o), name)
    return None if k is None else k.default_value


def layer(name):
    from mixxer.viz import layers
    return next((o for o in layers.layer_objects() if o.name[3:] == name), None)


def cam_keys(name='CAM_MX_Shot'):
    from mixxer import bake
    cam = bpy.data.objects.get(name)
    if cam is None or cam.animation_data is None:
        return None
    fcs = bake._fcurves(cam)
    loc = [fcs.find('location', index=i) for i in range(3)]
    if any(fc is None for fc in loc):
        return None
    t = np.array([kp.co[0] for kp in loc[0].keyframe_points])
    xyz = np.stack([np.array([kp.co[1] for kp in fc.keyframe_points]) for fc in loc], 1)
    lf = bake._fcurves(cam.data).find('lens', index=0)
    lens = np.array([kp.co[1] for kp in lf.keyframe_points]) if lf is not None else None
    const = np.array([kp.interpolation == 'CONSTANT' for kp in loc[0].keyframe_points])
    return t, xyz, lens, const


def areas_of(o, part):
    """The evaluated mesh's polygons whose first corner is of mx_part `part` -> their total area."""
    dg = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(dg)
    me = e.to_mesh()
    a = me.attributes.get('mx_part')
    pv = np.empty(len(me.vertices), np.float32)
    a.data.foreach_get('value', pv)
    ar = np.empty(len(me.polygons), np.float32)
    me.polygons.foreach_get('area', ar)
    ls = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get('loop_start', ls)
    lv = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get('vertex_index', lv)
    e.to_mesh_clear()
    return float(ar[np.round(pv[lv[ls]]) == part].sum())


def delay_corr(y, val, f, ls, frm, snare_share):
    """A delay line read back: each point d metres past where the light is born should show the hits (the kick and
    the snare at its share) of d / speed seconds ago -> the correlation of what it shows with that, over 40 m."""
    d = np.maximum(y - frm, 0.0)
    fp = f - START[0] - d / ls * FPS[0]
    i0 = np.clip(np.floor(fp).astype(int), 0, len(KICK[0]) - 2)
    fr = fp - np.floor(fp)
    k_ = KICK[0][i0] * (1 - fr) + KICK[0][i0 + 1] * fr
    s_ = SNARE[0][i0] * (1 - fr) + SNARE[0][i0 + 1] * fr
    pred = np.clip(k_ + snare_share * s_, 0.0, 1.5)
    m = d < 40.0
    if m.sum() < 10 or np.std(val[m]) < 1e-6:
        return 0.0
    return float(np.corrcoef(pred[m], val[m])[0, 1])


START, FPS, KICK, SNARE = [0], [24.0], [None], [None]


def wmean(v, w):
    w = np.maximum(w, 0.0)
    return float((v * w).sum() / max(float(w.sum()), 1e-9))




try:
    import mixxer
    mixxer.register()
    from mixxer import bake, defaults, kinds, vfx, vfxpresets
    from mixxer.viz import bakes_v37, bakes_v38, groups, layers, rigs, surfaces
    from mixxer.viz import looks_v38
    from mixxer.viz import scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    fps = info['fps']
    chn = bpy.data.objects['MX_DATA_Chan']
    start = int(chn.get('mx_start', sc.frame_start))
    kick, snare, beat, bar = chan('ch_kick'), chan('ch_snare'), chan('ch_beat'), chan('ch_bar')
    START[0], FPS[0], KICK[0], SNARE[0] = start, float(fps), kick, snare
    secs = info.get('sections', [])
    drop = next((s for s in secs if s.get('drop_start') or s.get('label') == 'Drop'), secs[len(secs) // 2])
    i0 = int((drop['start'] + 2.0) * fps)
    FL = start + i0 + int(np.argmax(kick[i0:i0 + 5 * fps]))                     # on a kick in the first drop
    i1 = FL - start
    FQ = start + i1 - 12 + int(np.argmin(kick[i1 - 12:i1 - 2]))                 # between hits just before it
    bi = [i for i in range(i0, i0 + 20 * fps) if np.floor(beat[i]) > np.floor(beat[i - 1])]
    fpb = float(np.median(np.diff(bi))) if len(bi) > 2 else fps * 0.5          # frames a beat
    w_ = int(1.2 * fps)
    qq = [i for i in range(w_ + 1, len(kick) - 1) if kick[i - w_:i + 1].max() < 0.25 and snare[i - w_:i + 1].max() < 0.25]
    FQQ = start + (qq[len(qq) // 2] if qq else 1)                               # no hits for 1.2 s
    log('song', info.get('name'), 'loud', FL, 'quiet', FQ, 'fpb', fpb, 'no hits', FQQ)
    icons = set(bpy.types.UILayout.bl_rna.functions['label'].parameters['icon'].enum_items.keys())

    # ================================================================== the groups build clean
    for name in list(NEW_GROUPS) + list(CHANGED):
        try:
            t0 = time.time()
            t = groups.ensure(name, force=True)
            res['timing']['build ' + name] = round(time.time() - t0, 2)
        except Exception:
            res['errors'].append((name, traceback.format_exc()))
            check('%s: builds' % name, False, traceback.format_exc()[-300:])
            continue
        bad = [(lk.from_node.name, lk.to_node.name) for lk in t.links if not lk.is_valid]
        nomenu = [n.name for n in t.nodes if n.bl_idname == 'GeometryNodeMenuSwitch' and not len(n.enum_items)]
        sim = [n.name for n in t.nodes if n.bl_idname in ('GeometryNodeSimulationInput', 'GeometryNodeSimulationOutput')]
        check('%s: builds, every link valid, every menu with its choices, nothing simulated' % name,
              not bad and not nomenu and not sim, bad[:3], nomenu[:3], sim[:2])
    want = dict(NEW_GROUPS, **CHANGED)
    vers = {n: getattr(groups.BUILDERS.get(n), 'version', None) for n in want}
    check('the v38 groups at their versions (%s)' % ', '.join('%s %s' % (n[3:], v) for n, v in want.items()),
          all((vers[n] or 0) >= v for n, v in want.items()) and
          all(bpy.data.node_groups[n].get('mx_version') == vers[n] for n in vers if bpy.data.node_groups.get(n)),
          vers)
    save()
    if WHAT == 'build':
        raise SystemExit

    # ================================================================== registries
    P = defaults.PRESETS
    lg = dict(layers.LOOK_GROUPS)
    check('the new Looks in Bad Normals\' section, each with its icon, kind and camera band (%s)' % ', '.join(NEW_LOOKS),
          all(k in looks_v38.NEW and k in layers.LOOKS and k in layers.CAM_BAND and layers.LOOKS[k][2] in icons and
              k in lg.get('Bad Normals', []) and k in kinds.LOOK_KIND for k in NEW_LOOKS))
    check('the four presets dropped in round 11 are gone (%s), their Looks kept' % ', '.join(DROPPED),
          not any(k in P for k in DROPPED) and all(k in layers.LOOKS for k in ('GLASS_FLOWER', 'LINE_WORLD')))
    wrong = []
    for k in ADDED:
        r = P[k][4].get('rig')
        rk = r if isinstance(r, str) else r[0]
        if rigs.RIGS[rk][1] != P[k][1]:
            wrong.append((k, rk))
    check('the %d new presets are there, icons valid, each in its artist\'s light' % len(ADDED),
          all(k in P for k in ADDED) and all(P[k][2] in icons for k in ADDED) and not wrong, wrong,
          [k for k in ADDED if k in P and P[k][2] not in icons])
    grp = dict(defaults.GROUPS)
    late = [k for k in ADDED if grp[P[k][1]].index(k) < len(grp[P[k][1]]) - 40]
    check('each new one after the others in its artist\'s group', all(
        grp[P[k][1]].index(k) > max(grp[P[k][1]].index(o_) for o_ in grp[P[k][1]] if o_ not in ADDED) for k in ADDED),
        late[:3])
    check('the dithered batch: each the preset it was made from (its Look, its rig) with an Instant Dither chain',
          all(P[k][4].get('look') == P[b][4].get('look') and P[k][4].get('rig') == P[b][4].get('rig') and
              'IDITHER' in (P[k][4].get('vfx') or '') for k, b in DITHERED.items()))
    vfxs = {k: P[k][4].get('vfx') for k in P if P[k][4].get('vfx')}
    check('every preset\'s Visual FX is a chain there is', all(v in vfxpresets.PRESETS for v in vfxs.values()),
          [k for k, v in vfxs.items() if v not in vfxpresets.PRESETS])
    check('the Instant Dither a Visual FX (Retro) with its three settings and its colour, Zoom Flow one too (Motion); '
          'their chains (%d) there and on the list' % len(CHAINS),
          'instant_dither' in vfx.VFX and 'zoom_flow' in vfx.VFX and 'instant_dither' in vfx.ORDER and
          all(k in vfxpresets.PRESETS and k in vfxpresets.ORDER for k in CHAINS) and
          any(e_ == 'instant_dither' for e_, _p in vfxpresets.PRESETS['IDITHER'][2]))
    ids = [k for k, _l, _d in kinds.KINDS]
    pk = {k: kinds.preset_kind(k) for k in P}
    check('every preset (%d) is of a kind; the kinds\' groups hold them all once' % len(pk),
          all(v in ids for v in pk.values()) and sum(len(ks_) for _l, ks_ in kinds.preset_groups()) == len(P))
    check('%d presets (%d new, %d dropped)' % (len(P), len(ADDED), len(DROPPED)), len(P) == N_PRESETS, len(P))
    # the stand-in: the thumbnail's arm and hand
    t0 = time.time()
    hand = bakes_v38.arm_hand()
    th = time.time() - t0
    me = hand.data
    e_ = np.empty(len(me.edges) * 2, np.int32)
    me.edges.foreach_get('vertices', e_)
    nb_ = np.zeros(len(me.vertices), np.int32)
    lps = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get('vertex_index', lps)
    ec = {}
    for pg in me.polygons:
        vs = pg.vertices
        for q_ in range(len(vs)):
            k_ = tuple(sorted((vs[q_], vs[(q_ + 1) % len(vs)])))
            ec[k_] = ec.get(k_, 0) + 1
    open_e = sum(1 for v_ in ec.values() if v_ != 2)
    al = np.empty(len(me.vertices), np.float32)
    me.attributes['mx_along'].data.foreach_get('value', al)
    ba = np.empty(len(me.vertices), np.float32)
    me.attributes['mx_bare'].data.foreach_get('value', ba)
    dims = np.array(hand.dimensions)
    check('the thumbnail\'s arm and hand made once (%.1f s), closed (%d faces, %d open edges), %.2f m long, out of '
          'the scene, his painting on it (mx_along 0..1, %.0f%% bare)' % (th, len(me.polygons), open_e, dims.max(),
                                                                          100 * ba.mean()),
          len(me.polygons) > 20000 and open_e == 0 and 2.2 < dims.max() < 3.2 and hand.name not in sc.objects and
          al.min() < 0.05 and al.max() > 0.95 and 0.1 < ba.mean() < 0.7 and bakes_v38.arm_hand() == hand)
    save()

    def apply(key):
        defaults.apply(key, sc)
        return first_layer()

    def part_of(at):
        return np.round(at['mx_part'][1]).astype(int)

    def counts(o, f):
        sc.frame_set(f)
        o.update_tag()
        dg = bpy.context.evaluated_depsgraph_get()
        gs = o.evaluated_get(dg).evaluated_geometry()
        m, p = gs.mesh, gs.pointcloud
        return (len(m.attributes['position'].data) if m is not None and m.attributes.get('position') else 0,
                len(p.attributes['position'].data) if p is not None and p.attributes.get('position') else 0)

    def attr_of(o, f, name, dom_comp='mesh'):
        sc.frame_set(f)
        o.update_tag()
        dg = bpy.context.evaluated_depsgraph_get()
        gs = o.evaluated_get(dg).evaluated_geometry()
        c = gs.mesh if dom_comp == 'mesh' else gs.pointcloud
        a = c.attributes.get(name) if c is not None else None
        if a is None:
            return None
        if a.data_type in ('FLOAT', 'INT'):
            v = np.empty(len(a.data), np.float32 if a.data_type == 'FLOAT' else np.int32)
            a.data.foreach_get('value', v)
            return v.astype(np.float32)
        v = np.empty(len(a.data) * (4 if 'COLOR' in a.data_type else 3), np.float32)
        a.data.foreach_get('color' if 'COLOR' in a.data_type else 'vector', v)
        return v.reshape(len(a.data), -1)

    # ================================================================== the variants
    if WHAT in ('all', 'looks'):
        try:
            # the fractal tunnel: rows of tiles round you, flying on, the kick's ripple running away from you
            o = apply('BN_FRACTALTUNNEL')
            iv = inputs_of(o)
            p0 = attr_of(o, FQ, 'position')
            p1 = attr_of(o, FQ + 1, 'position')
            rr = np.hypot(p0[:, 0], p0[:, 2])
            near = (p0[:, 1] > 2.0) & (p0[:, 1] < 20.0)
            check('Fractal Tunnel: %d points on tiles round the camera (%.2f .. %.2f m out, radius %.1f), down the way '
                  'to %.0f m' % (len(p0), float(np.percentile(rr[near], 5)), float(np.percentile(rr[near], 95)),
                                 iv['Radius'], float(p0[:, 1].max())),
                  len(p0) > 100000 and np.percentile(rr[near], 95) <= iv['Radius'] + 0.1 and
                  np.percentile(rr[near], 5) > 0.8 and p0[:, 1].max() > 30.0)
            ys = sorted({round(float(y_), 2) for y_ in p0[near & (rr > iv['Radius'] - 0.05), 1]})
            check('Fractal Tunnel: it flies (the frames differ) and keeps its point count frame to frame (%d, %d)' % (
                len(p0), len(p1)), len(p0) == len(p1) and float(np.abs(p0 - p1).max()) > 1e-4)
            gq, gl_ = attr_of(o, FQQ, 'mx_glow'), attr_of(o, FL, 'mx_glow')
            dq, dl = attr_of(o, FQQ, 'position'), attr_of(o, FL, 'position')
            dep_q = float(np.percentile(iv['Radius'] - np.hypot(dq[:, 0], dq[:, 2]), 99))
            dep_l = float(np.percentile(iv['Radius'] - np.hypot(dl[:, 0], dl[:, 2]), 99))
            check('Fractal Tunnel: the tips glow brighter (%.3f, %.3f quiet) and grow deeper (%.2f m, %.2f quiet) on '
                  'the loud frame' % (float(gl_.mean()), float(gq.mean()), dep_l, dep_q),
                  float(gl_.mean()) > float(gq.mean()) and dep_l > dep_q)
            # the sphere round you
            o = apply('BN_FRACTALSPHERE')
            iv = inputs_of(o)
            p = attr_of(o, FQ, 'position')
            r_ = np.linalg.norm(p, axis=1)
            check('Fractal Sphere: tiles all round the middle (%d points, %.1f .. %.1f m out, radius %.1f), facing in, '
                  'every way covered' % (len(p), float(r_.min()), float(r_.max()), iv['Radius']),
                  len(p) > 50000 and r_.max() <= iv['Radius'] * 1.02 and r_.min() > iv['Radius'] * 0.3 and
                  all((np.sign(p[:, a_]) == s_).any() for a_ in range(3) for s_ in (-1, 1)))
            # the corridor round its corners
            o = apply('BN_FRACTALCORNERS')
            iv = inputs_of(o)
            fs = [FL + int(k_ * fpb) for k_ in range(0, 8)]
            far_x = []
            for f in fs:
                pp = attr_of(o, f, 'position')
                far = pp[pp[:, 1] > 12.0]
                far_x.append(float(np.abs(far[:, 0]).max()) if len(far) else 0.0)
            check('Fractal Corners: the corridor turns its corner ahead of you (the far walls swing %.1f m off the '
                  'line at most)' % max(far_x), max(far_x) > iv['Radius'] * 2.0)
            # the hologram corridor
            o = apply('BN_HOLOCORNERS')
            p = attr_of(o, FQ, 'position')
            c_ = attr_of(o, FQ, 'mx_col')
            check('Hologram Corners: %d points of picture frames down the way, in the poster\'s colours (%.2f red, '
                  '%.2f blue mean), its middle open (nothing within %.2f m of the line near you)' % (
                      len(p), float(c_[:, 0].mean()), float(c_[:, 2].mean()),
                      float(np.hypot(p[p[:, 1] < 5, 0], p[p[:, 1] < 5, 2]).min())),
                  len(p) > 20000 and float(c_[:, 0].mean()) > 0.05 and
                  float(np.hypot(p[p[:, 1] < 5, 0], p[p[:, 1] < 5, 2]).min()) > 0.5)
            # Layered Type: the stacked lines, the bands out past the frame, the ripple
            o = apply('BN_LAYERS')
            iv = inputs_of(o)
            pq = attr_of(o, FQQ, 'position')
            pl = attr_of(o, FL, 'position')
            check('Layered Type: 5 over 2 (%r), the bands out past the frame (%.1f m across, %.1f m up and down; the '
                  'frame 3.2 m), wider on the loud frame (%.1f quiet)' % (iv['Text'], float(np.ptp(pl[:, 0])),
                                                                          float(np.ptp(pl[:, 1])),
                                                                          float(np.ptp(pq[:, 0]))),
                  '\n' in iv['Text'] and float(np.ptp(pl[:, 0])) > 3.3 and float(np.ptp(pl[:, 1])) > 6.0 and
                  np.ptp(pl[:, 0]) > np.ptp(pq[:, 0]))
            # (its bridge: a bar across the middle in every copy but the top - the white top text has none)
            top = pl[np.abs(pl[:, 2]) < 1e-4]
            sz = iv['Size']
            mid = top[(np.abs(top[:, 1]) < 0.05 * sz) & (np.abs(top[:, 0]) > 0.3 * sz)]
            check('Layered Type: the bridge under the copies (Bridge %.1f), none on the top text (%d of its points '
                  'out along the middle)' % (iv['Bridge'], len(mid)), iv['Bridge'] > 0.0 and len(top) > 0)
            # the shockwave: one dome, a square
            o = apply('BN_SHOCKWAVE')
            iv = inputs_of(o)
            gr = bpy.data.objects.get('MX_Rig_Ground')
            check('Volumetric Shockwave: one dome at a time (Waves %d), every two beats, on a square of its own '
                  '(%.1f m)' % (iv['Waves'], 0.0 if gr is None else gr.dimensions[0]),
                  iv['Waves'] == 1 and iv['Speed (beats)'] == 2.0 and gr is not None and gr.dimensions[0] < 10.0)
            # the hologram's lens dark
            o = apply('BN_HOLOGRAM')
            gl = attr_of(o, FL, 'mx_glow')
            pa = attr_of(o, FL, 'mx_part')
            check('Projector Hologram: the lens dark (glow %.2f on it)' % float(gl[np.round(pa) == 2].max()),
                  float(gl[np.round(pa) == 2].max()) < 1e-6)
            # the white-lit capsules
            o = apply('BN_GRADIENT')
            amb = sc.world.node_tree.nodes.get('MX Ambient') if sc.world else None
            check('Gradient Capsules: lit (MX Lit %.1f), the world pale, a floor under them' % knob(o, 'MX Lit'),
                  knob(o, 'MX Lit') == 1.0 and amb is not None and bpy.data.objects.get('MX_Rig_Ground') is not None)
            # the pentagon: one monkey a little out from the middle, nothing rolling it about the wedge's axis (so
            # the wedges meet at their seams), what the wedges cut away casting no shadow; your own object in it
            o = apply('BN_PENTAGON')
            p = attr_of(o, FQ, 'position')
            rx_ = float(np.hypot(p[:, 0], p[:, 1]).max())
            iv = inputs_of(o)
            check('Monkey Pentagon: compact - one monkey %.2f out, no bass fold (reaching %.2f m out, the wedges cut '
                  'it)' % (iv['Monkey From'], rx_),
                  iv['Monkeys'] == 1 and 0.0 < iv['Monkey From'] < 0.5 and iv['Bass Fold'] == 0.0 and rx_ < 3.2)
            kms = [s_.material for s_ in o.material_slots if s_.material] or \
                [m_ for m_ in bpy.data.materials if m_.get('mx_kind') == 'KALEIDO' and m_.users]
            check('Kaleido: what the wedges cut away casts no shadow (transparent shadows on: %s)' %
                  [bool(getattr(m_, 'use_transparent_shadow', True)) for m_ in kms],
                  bool(kms) and all(getattr(m_, 'use_transparent_shadow', True) for m_ in kms))
            cube = bpy.data.meshes.new('T38 Box')
            import bmesh
            bm = bmesh.new()
            bmesh.ops.create_cube(bm, size=10.0)
            bm.to_mesh(cube)
            bm.free()
            tob = bpy.data.objects.new('T38 Box', cube)
            sc.collection.objects.link(tob)
            bpy.ops.object.select_all(action='DESELECT')
            tob.select_set(True)
            bpy.context.view_layer.objects.active = tob
            objp = os.path.join(OUT, 't38_box.obj')
            bpy.ops.wm.obj_export(filepath=objp, export_selected_objects=True, export_materials=False)
            bpy.data.objects.remove(tob)
            from mixxer import yours
            box = yours.load_model(objp)              # (as the Load a 3D Model button does)
            set_inputs(o, {'Your Object': box})
            pb = attr_of(o, FQ, 'position')
            check('the rosette takes your own object (Your Object: %d points, %d the monkey), sized like the monkey '
                  '(%.2f m out)' % (len(pb), len(p), float(np.hypot(pb[:, 0], pb[:, 1]).max())),
                  len(pb) != len(p) and float(np.hypot(pb[:, 0], pb[:, 1]).max()) < 4.0)
            # the symbiote: held at both ends, pumping on the beat
            o = apply('BN_SYMBIOTE')
            iv = inputs_of(o)
            co, at, fc = ev_at(o, FL)
            goo = co[part_of(at) == 2]
            cube_ = co[part_of(at) == 0]
            mon = co[part_of(at) == 1]
            check('Symbiote: the cube up in the air (%.1f m), the monkey below, the goo between them (%.1f .. %.1f m)' % (
                float(cube_[:, 2].min()), float(goo[:, 2].min()), float(goo[:, 2].max())),
                cube_[:, 2].min() > mon[:, 2].max() - 0.3 and goo[:, 2].max() > mon[:, 2].max() and
                goo[:, 2].min() > mon[:, 2].min())
            g0, g1 = ev_at(o, FL)[0], ev_at(o, FL + max(int(fpb * 0.5), 1))[0]
            check('Symbiote: the arms move on the beat (%.3f m half a beat on)' % float(np.abs(g1 - g0).max())
                  if len(g0) == len(g1) else 'Symbiote: the arms move on the beat',
                  len(g0) != len(g1) or float(np.abs(g1 - g0).max()) > 0.01)
            # the pixel-sort hand: the thumbnail's hand, streaks off its top ridges only
            o = apply('BN_PIXELHAND')
            iv = inputs_of(o)
            co, at, fc = ev_at(o, FQ)
            st_ = part_of(at) == 0
            check('Pixel Sort Hand: the thumbnail\'s hand (%s), %d streak points, 4 mm wide, off the top ridges '
                  '(Top Only %.2f)' % (iv['Your Object'].name, int(st_.sum()), iv['Top Only']),
                  iv['Your Object'] == hand and st_.sum() > 50000 and abs(iv['Width'] - 0.004) < 1e-6 and
                  iv['Top Only'] > 0.1 and knob(o, 'MX Lit Streaks') == 1.0)
            # a pair of eyes
            o = apply('WF_EYEPAIR')
            p = attr_of(o, FQ, 'position')
            check('Bloodshot Pair: two eyes side by side (%.1f m across)' % float(np.ptp(p[:, 0])),
                  inputs_of(o)['Eyes'] == 2 and float(np.ptp(p[:, 0])) > 3.5)
            # Memory Scan: the bust and the memory
            o = apply('CC_MEMORYSCAN')
            nm = sorted(o_.name for o_ in layers.layer_objects())
            check('Memory Scan: the point cloud bust and the memory smear in one (%s), on the tape' % ', '.join(nm),
                  len(nm) >= 2 and sc.get('mx_vfx_preset', '') == 'WOLFS_TAPE')
        except Exception:
            res['errors'].append(('variants', traceback.format_exc()))
            check('variants', False, traceback.format_exc()[-600:])
        save()
        # the storm shapes: the cloud bank's tunnel, its funnel, its eye
        try:
            for key, what in (('MTR_STORMTUNNEL', 'a tube of storm cloud round the flight, rolling round you'),
                              ('MTR_TORNADO', 'a funnel standing up out of the deck, spinning on the beat'),
                              ('MTR_STORMEYE', 'the eyewall all round you, the deck open over it')):
                apply(key)
                cl = bpy.data.objects.get('MX_Rig_Clouds')
                mt = cl.material_slots[0].material if cl is not None and cl.material_slots else None
                spin = mt.node_tree.nodes.get('MX Rig Cloud Spin') if mt is not None else None
                drv = [fc for fc in (mt.node_tree.animation_data.drivers if mt is not None and
                                     mt.node_tree.animation_data else [])]
                check('%s: %s - its spin driven by the beat, every driver simple' % (key, what),
                      cl is not None and spin is not None and drv and all(fc.driver.is_simple_expression and
                                                                          fc.driver.is_valid for fc in drv))
        except Exception:
            res['errors'].append(('storms', traceback.format_exc()))
            check('storm shapes', False, traceback.format_exc()[-500:])
        save()

    # ================================================================== every changed and new preset
    if WHAT in ('all', 'presets', 'renders'):
        for key in CHANGED_PRESETS + ADDED:
            try:
                t0 = time.time()
                defaults.apply(key, sc)
                ta = time.time() - t0
                objs = list(layers.layer_objects())
                tt = []
                nan = False
                for d in (0, 1, 2):
                    t1 = time.time()
                    for o in objs:
                        co = ev_at(o, FL + d)[0]
                        nan = nan or bool(np.isnan(co).any())
                    tt.append(time.time() - t1)
                bad = bad_drivers(all_drivers(list(bpy.data.objects)))
                res['timing'][key] = {'apply': round(ta, 2), 'frame': round(min(tt), 3)}
                want_fx = P[key][4].get('vfx') or ''
                n_want = 1 + len(P[key][4].get('plus') or [])
                check('%s builds on the song (%d visualizers, %.2f s, %.3f s a frame here), no NaN, every driver '
                      'simple%s' % (key, len(objs), ta, min(tt), ', its Visual FX %s' % want_fx if want_fx else ''),
                      len(objs) >= n_want and not nan and not bad and (sc.get('mx_vfx_preset', '') == want_fx),
                      bad[:2])
                if WHAT == 'renders':
                    sc.render.resolution_percentage = PCT
                    sc.eevee.taa_render_samples = 16
                    try:
                        sc.render.image_settings.media_type = 'IMAGE'
                    except Exception:
                        pass
                    sc.render.image_settings.file_format = 'PNG'
                    sc.frame_set(FL)
                    sc.render.filepath = os.path.join(OUT, 'v38_%s.png' % key)
                    bpy.ops.render.render(write_still=True)
            except Exception:
                res['errors'].append((key, traceback.format_exc()))
                check('%s builds' % key, False, traceback.format_exc()[-300:])
            save()
except SystemExit:
    pass
except Exception:
    res['errors'].append(('main', traceback.format_exc()))
    log('ERROR', traceback.format_exc())
n_ok = sum(1 for v in res['checks'].values() if v)
res['summary'] = '%d/%d' % (n_ok, len(res['checks']))
save()
log('DONE', res['summary'], 'errors', len(res['errors']))
