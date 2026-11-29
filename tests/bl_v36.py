"""Background test for v36: Cinematic Cookie's fourteen shots made into audio-reactive Looks and presets, the
round-9 changes (Neb Motion's storm cloud for the lightning, the bolts lighting it from within, Bloodshot's veins
further and without their glow, Four Doors as a floor of halls turned through on the bar, Tape Corners at one even
speed, Fusion Core dropped) and the variants asked for (a winding light tunnel, the tesseract on green and blue CRTs
and as a tunnel inside HUDs).

Checks the eleven new groups and the four changed ones build clean at their versions; the registries (the Looks in
Cinematic Cookie's section, the eleven new surfaces, the light rays effect and its chains, the dropped preset, the
new ones each in its artist's light, the kinds); the still fields baked into packed images; what the round-9 changes
do on a real song (the storm bank and its finer volumes put back after, the strike lights only round a fresh bolt, the
veins' reach, the maze turning both ways with a door on each wall, the tesseract tunnel's copies, the winding tunnel,
the feathers, the vortex's thin ribbons); every changed and new preset on the song (no NaN, every driver simple, its
Visual FX, its cost a frame).

Blender -b --factory-startup --python bl_v36.py -- <src> <analysis_dir> <out_dir> [render_pct] [what]
what: all (default) | build | looks | presets | renders. The analysis folder is copied.
Writes result.json (and v36_<KEY>.png with renders).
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
NEW_GROUPS = {'MX MemorySmear': 1, 'MX MemorySea': 1, 'MX MemoryScatter': 1, 'MX LightBurst': 1, 'MX LineWorld': 1,
              'MX PointScan': 1, 'MX WireTangle': 1, 'MX MoonSurface': 1, 'MX CloudSky': 1, 'MX PaintTown': 1,
              'MX Vortex': 1}
CHANGED = {'MX LightningTree': 4, 'MX DoorHall': 4, 'MX HairTunnel': 2, 'MX Tesseract': 2}
NEW_LOOKS = ('MEMORY_SMEAR', 'MEMORY_SEA', 'MEMORY_SCATTER', 'LIGHT_BURST', 'LINE_WORLD', 'POINT_SCAN', 'WIRE_TANGLE',
             'MOON_SURFACE', 'CLOUD_SKY', 'PAINT_TOWN', 'VORTEX')
SURFACES = ('MEMORY', 'SEA', 'COLLAGE', 'BURST', 'LINEART', 'SCANDOTS', 'WIRES', 'REGOLITH', 'CLOUDS', 'PAINTED',
            'VORTEX')
NEW_FX = ('CC_RAYS', 'CC_BURSTRAYS', 'CC_SUNRAYS')
DROPPED = ('NB_FUSIONCORE',)
CHANGED_PRESETS = ['MTR_LIGHTNING', 'MTR_STORMCLOUDS', 'WF_EYEBLOOD', 'WF_FOURDOORS', 'WF_TAPECORNERS']
SHOTS = {'Memory Smear': 'CC_MEMORYSMEAR', 'Projection Paint': 'CC_PAINTTOWN', 'Memory Sea': 'CC_MEMORYSEA',
         'Light Rays': 'CC_LIGHTRAYS', 'Light Burst': 'CC_LIGHTBURST', 'Line World': 'CC_LINEWORLD',
         'Point Cloud Scan': 'CC_POINTSCAN', 'Abstract Light Tunnel': 'CC_HYPERTUNNEL',
         'Sci-Fi Wire Abstract': 'CC_WIREPANO', 'Procedural Moon Surface': 'CC_MOONSURFACE',
         'Procedural Volumetric Sky': 'CC_CLOUDSKY', 'Lens Distortion': 'CC_LENSWIRES',
         'Memory Scatter': 'CC_MEMORYSCATTER', 'Particle Vortex': 'CC_VORTEX'}
ADDED = ['CC_MEMORYSMEAR', 'CC_MEMORYCRUMBLE', 'CC_MEMORYSEA', 'CC_MEMORYSEALOW', 'CC_MEMORYSEACOLD',
         'CC_MEMORYSCATTER', 'CC_LIGHTRAYS', 'CC_LIGHTBURST', 'CC_GOLDENBURST', 'CC_LINEWORLD', 'CC_LINEROOM',
         'CC_LINENEON', 'CC_POINTSCAN', 'CC_POINTEMBERS', 'CC_WIREPANO', 'CC_LENSWIRES', 'CC_FISHWIRES',
         'CC_STREAKWIRES', 'CC_MOONSURFACE', 'CC_MOONEARTH', 'CC_MOONRED', 'CC_CLOUDSKY', 'CC_SKYRAISED',
         'CC_NIGHTSKY', 'CC_PAINTTOWN', 'CC_PAINTNIGHT', 'CC_VORTEX', 'CC_VORTEXCYAN', 'CC_LIGHTWIND',
         'CC_HYPERTUNNEL', 'WF_EYEBLOODRAW', 'NB_TESSGREEN', 'NB_TESSBLUE', 'NB_TESSTUNNEL']
V37_DROPPED = ('CC_MEMORYSEA', 'CC_MEMORYSEACOLD', 'CC_MOONRED', 'CC_PAINTNIGHT', 'CC_PAINTTOWN', 'CC_VORTEX',
               'CC_VORTEXCYAN')               # (round 10)
ADDED = [k for k in ADDED if k not in V37_DROPPED]
SHOTS = {s_: ('CC_MEMORYSEALOW' if k == 'CC_MEMORYSEA' else k) for s_, k in SHOTS.items() if k not in
         ('CC_PAINTTOWN', 'CC_VORTEX')}
V38_DROPPED = ('CC_LINEWORLD', 'NB_TESSTUNNEL')       # (round 11: Line World's Look stays, in Twisted Room)
ADDED = [k for k in ADDED if k not in V38_DROPPED]
SHOTS = {s_: ('CC_LINEROOM' if k == 'CC_LINEWORLD' else k) for s_, k in SHOTS.items()}
N_PRESETS = 498                 # (v51: Tile Turn dropped, 8 more Modular patches and 4 remixes; v50: Clockwork and Strandbeest dropped, the 11 Modular presets; v49: five more Song Machines and two beat Harmonographs; v48: Pipe Dream and Speaker Wall dropped, 5 more Song Machines; v47: Chladni Plate, Tesla Coil and Hit Galaxy dropped, 4 more Song Machines and 4 variants; v46: Voice Brush and Step City Corners dropped, 4 more Song Machines and 6 variants; v45: Tempo Orrery dropped, 5 more Song Machines and 4 variants; v44: the 2 Fusion Blends, the 5 Song Machines; v43: 3 Fusion Mixes dropped, the 10 Fusion Blends; v42: the 13 Fusion Mixes; v41: the 30 Fusions; v40: 4 dropped, 5 combos and 6 simulations; v39: the 85 FX Playlist presets; v38: 28 more, 4 dropped; v37: 34 more, 7 dropped; v52: twelve more; v53: twelve more; v54: twelve more)


def log(*a):
    print('MXV36', *a, flush=True)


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
    from mixxer.viz import bakes_v36, groups, layers, rigs, surfaces
    from mixxer.viz import looks_v36  # noqa: F401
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
    ks = [i for i in range(i0, i0 + 30 * fps) if kick[i] > 0.6 and kick[i + 1:i + 14].max() < 0.4 * kick[i]]
    FK = start + (ks[0] if ks else i1)                                          # a lone kick
    bi = [i for i in range(i0, i0 + 20 * fps) if np.floor(beat[i]) > np.floor(beat[i - 1])]
    fpb = float(np.median(np.diff(bi))) if len(bi) > 2 else fps * 0.5          # frames a beat
    w_ = int(1.2 * fps)
    qq = [i for i in range(w_ + 1, len(kick) - 1) if kick[i - w_:i + 1].max() < 0.25 and snare[i - w_:i + 1].max() < 0.25]
    FQQ = start + (qq[len(qq) // 2] if qq else 1)                               # no hits for 1.2 s
    log('song', info.get('name'), 'loud', FL, 'quiet', FQ, 'lone kick', FK, 'fpb', fpb, 'no hits', FQQ)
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
        check('%s: builds, every link valid, every menu with its choices' % name, not bad and not nomenu,
              bad[:3], nomenu[:3])
    want = dict(NEW_GROUPS, **CHANGED)
    vers = {n: getattr(groups.BUILDERS.get(n), 'version', None) for n in want}
    check('the v36 groups at their versions (%s)' % ', '.join('%s %s' % (n[3:], v) for n, v in want.items()),
          all((vers[n] or 0) >= v for n, v in want.items()) and
          all(bpy.data.node_groups[n].get('mx_version') == vers[n] for n in vers if bpy.data.node_groups.get(n)),
          vers)
    save()
    if WHAT == 'build':
        raise SystemExit

    # ================================================================== registries
    lg = dict(layers.LOOK_GROUPS)
    check('the eleven new Looks in Cinematic Cookie\'s section, each with its icon, kind and camera band',
          all(k in looks_v36.NEW and k in layers.LOOKS and k in layers.CAM_BAND and layers.LOOKS[k][2] in icons and
              k in lg.get('Cinematic Cookie', []) and k in kinds.LOOK_KIND for k in NEW_LOOKS),
          [k for k in NEW_LOOKS if k not in lg.get('Cinematic Cookie', []) or k not in layers.CAM_BAND or
           k not in kinds.LOOK_KIND])
    skinds = [k for k, _l, _d in surfaces.KINDS]
    check('the eleven new surfaces on the Surface menu (%s)' % ', '.join(SURFACES),
          all(k in skinds and k in surfaces.BUILDERS for k in SURFACES))
    knob_kinds = {}
    for k in skinds:
        try:
            m = surfaces.make(k, 'MX_T36_' + k, 'STEEL')
        except Exception:
            continue
        for n in m.node_tree.nodes:
            if n.name.startswith('MX ') and n.bl_idname in ('ShaderNodeValue', 'ShaderNodeRGB'):
                knob_kinds.setdefault(n.name, set()).add(n.bl_idname)
        bpy.data.materials.remove(m)
    both = sorted(k for k, v in knob_kinds.items() if len(v) > 1)
    check('every surface knob one kind on every surface (a number or a colour, never both)', not both, both)
    fx_types = set(vfx.ORDER)
    check('the light rays effect and its chains (%s), every effect in them known' % ', '.join(
        vfxpresets.PRESETS[k][0] for k in NEW_FX if k in vfxpresets.PRESETS),
        'rays' in fx_types and all(k in vfxpresets.PRESETS and k in vfxpresets.ORDER and
                                   all(e in fx_types for e, _p in vfxpresets.PRESETS[k][2]) for k in NEW_FX))
    P = defaults.PRESETS
    check('the preset dropped in round 9 is gone (%s), its Look kept' % ', '.join(DROPPED),
          not any(k in P for k in DROPPED) and 'FUSION_CORE' in layers.LOOKS)
    wrong = []
    for k in ADDED + CHANGED_PRESETS:
        r = P[k][4].get('rig')
        rk = r if isinstance(r, str) else r[0]
        if rigs.RIGS[rk][1] != P[k][1]:
            wrong.append((k, rk))
    check('the %d new presets are there, icons valid, each (and every changed one) in its artist\'s own light' % len(
        ADDED), all(k in P for k in ADDED) and all(P[k][2] in icons for k in ADDED) and not wrong, wrong)
    check('every one of the fourteen shots is a Cinematic Cookie preset (%s)' % ', '.join(
        '%s %s' % (s_, k) for s_, k in SHOTS.items()),
        all(k in P and P[k][1] == 'Cinematic Cookie' for k in SHOTS.values()))
    vfxs = {k: P[k][4].get('vfx') for k in P if P[k][4].get('vfx')}
    check('every preset\'s Visual FX is a chain there is', all(v in vfxpresets.PRESETS for v in vfxs.values()),
          [k for k, v in vfxs.items() if v not in vfxpresets.PRESETS])
    ids = [k for k, _l, _d in kinds.KINDS]
    pk = {k: kinds.preset_kind(k) for k in P}
    listed = list(dict.fromkeys(k for _t, ks in layers.LOOK_GROUPS for k in ks if k in layers.LOOKS))
    lk = {k: kinds.look_kind(k) for k in listed}
    check('every preset (%d) and listed Look (%d) is of a kind; the kinds\' groups hold them all once' % (
        len(pk), len(lk)), all(v in ids for v in pk.values()) and all(v in ids for v in lk.values()) and
        sum(len(ks_) for _l, ks_ in kinds.preset_groups()) == len(P) and
        sum(len(ks_) for _l, ks_ in kinds.look_groups()) == len(listed))
    check('%d presets (%d new, %d dropped)' % (len(P), len(ADDED), len(DROPPED)), len(P) == N_PRESETS, len(P))
    save()

    def apply(key):
        defaults.apply(key, sc)
        return first_layer()

    def part_of(at):
        return np.round(at['mx_part'][1]).astype(int)

    def gpts(o):
        """(v36: Looks of instances and point clouds too) every evaluated place - the mesh's points, the point
        cloud's, each instance's (from its transform) - and the mx_glow on them."""
        dg = bpy.context.evaluated_depsgraph_get()
        gs = o.evaluated_get(dg).evaluated_geometry()
        pos, glow = [], []
        comps = [('m', gs.mesh), ('p', gs.pointcloud), ('i', gs.instances_pointcloud())]
        for nm, c in comps:
            if c is None:
                continue
            if nm == 'i':
                a = c.attributes.get('instance_transform')
                n = len(a.data) if a is not None else 0
                if n:
                    T = np.empty(n * 16, np.float32)
                    a.data.foreach_get('value', T)
                    pos.append(T.reshape(-1, 4, 4)[:, 3, :3])
            else:
                a = c.attributes.get('position')
                n = len(a.data) if a is not None else 0
                if n:
                    v = np.empty(n * 3, np.float32)
                    a.data.foreach_get('vector', v)
                    pos.append(v.reshape(-1, 3))
            gl_ = c.attributes.get('mx_glow')
            if gl_ is not None and len(gl_.data) and gl_.data_type == 'FLOAT':
                gv = np.empty(len(gl_.data), np.float32)
                gl_.data.foreach_get('value', gv)
                glow.append(gv)
        return (np.concatenate(pos) if pos else np.zeros((0, 3), np.float32),
                np.concatenate(glow) if glow else np.zeros(0, np.float32))

    def gpts_at(o, f):
        bpy.context.scene.frame_set(f)
        o.update_tag()
        return gpts(o)

    def light_instances(o):
        dg = bpy.context.evaluated_depsgraph_get()
        return sum(1 for inst in dg.object_instances if inst.is_instance and inst.object.type == 'LIGHT' and
                   inst.parent is not None and inst.parent.original == o)
    if WHAT in ('all', 'looks'):
        # ---- the still fields baked once into packed images (the smear and the moon too slow to play without)
        try:
            apply('CC_MEMORYSMEAR')
            apply('CC_MOONSURFACE')
            imgs = [bpy.data.images.get(n) for n in ('MX Memory Photo', 'MX Memory Fields', 'MX Moon Height')]
            ok = []
            for im in imgs:
                if im is None:
                    ok.append(False)
                    continue
                px = np.empty(im.size[0] * im.size[1] * 4, np.float32)
                im.pixels.foreach_get(px)
                ok.append(im.packed_file is not None and int(im.get('mx_bake', 0)) == bakes_v36.BAKE_VERSION and
                          float(np.abs(px.reshape(-1, 4)[:, :3]).max()) > 0.1)
            check('the memory photo, its fields and the moon\'s craters baked into packed images (%s)' % ok, all(ok))
        except Exception:
            res['errors'].append(('bakes', traceback.format_exc()))
            check('bakes', False, traceback.format_exc()[-400:])
        save()
        # ---- Earthrise: the sky's disc drawn as the Earth (a sphere lit by the rig's own sun), the other skies plain
        try:
            def sky_nodes():
                w = sc.world
                return [n.bl_idname for n in w.node_tree.nodes] if w is not None and w.node_tree else []
            apply('CC_MOONEARTH')
            ne = sky_nodes()
            sun = bpy.data.objects.get('MX_Rig_Sun') or next((o_ for o_ in bpy.data.objects if o_.get('mx_rig') and
                                                              o_.type == 'LIGHT' and o_.data.type == 'SUN'), None)
            sun = sun.name if sun is not None else None        # (the next preset's rig replaces the object)
            apply('CC_MOONSURFACE')              # (v37: Red Dust dropped - Moon Surface's sky has no planet either)
            nr = sky_nodes()
            check('Earthrise\'s Earth: the sky\'s disc as a planet (%d noises, %d nodes; the red sky %d noises, %d nodes), '
                  'the sun on the ground there too (%s)' % (ne.count('ShaderNodeTexNoise'), len(ne),
                                                             nr.count('ShaderNodeTexNoise'), len(nr), sun),
                  ne.count('ShaderNodeTexNoise') == 2 and nr.count('ShaderNodeTexNoise') == 0 and len(ne) > len(nr)
                  and sun is not None)
        except Exception:
            res['errors'].append(('earth', traceback.format_exc()))
            check('Earthrise', False, traceback.format_exc()[-400:])
        save()
        # ---- every new Look moves with the music: its glow or its shape differs between a quiet and a loud frame
        for lk_, key in (('MEMORY_SMEAR', 'CC_MEMORYSMEAR'), ('MEMORY_SEA', 'CC_MEMORYSEALOW'),
                         ('MEMORY_SCATTER', 'CC_MEMORYSCATTER'), ('LIGHT_BURST', 'CC_LIGHTBURST'),
                         ('LINE_WORLD', 'CC_LINEROOM'), ('POINT_SCAN', 'CC_POINTSCAN'),
                         ('WIRE_TANGLE', 'CC_WIREPANO'), ('MOON_SURFACE', 'CC_MOONSURFACE'),
                         ('CLOUD_SKY', 'CC_CLOUDSKY')):        # (v37: Painted Town's, the vortex's dropped)
            try:
                o = apply(key)
                co0, gl0 = gpts_at(o, FQQ)
                co1, gl1 = gpts_at(o, FL)
                g0 = float(gl0.mean()) if len(gl0) else 0.0
                g1 = float(gl1.mean()) if len(gl1) else 0.0
                moved = len(co0) != len(co1) or (len(co1) > 0 and float(np.abs(co0 - co1).max()) > 1e-3)
                res['values'][lk_] = {'glow quiet': round(g0, 3), 'glow loud': round(g1, 3), 'moved': bool(moved),
                                      'verts': len(co1)}
                check('%s moves with the music (glow %.3f in the quiet, %.3f on a kick in the drop; shape moved %s)'
                      % (lk_, g0, g1, moved), (abs(g1 - g0) > 0.02 or moved) and len(co1) > 0 and
                      not np.isnan(co1).any())
            except Exception:
                res['errors'].append((lk_, traceback.format_exc()))
                check('%s on the song' % lk_, False, traceback.format_exc()[-300:])
            save()
        # ---- round 9: the storm cloud - Neb Motion's bank, its finer volumes, put back when the rig goes
        try:
            ee = sc.eevee
            before = (ee.volumetric_tile_size, int(ee.volumetric_samples))
            for key in ('MTR_LIGHTNING', 'MTR_STORMCLOUDS'):
                o = apply(key)
                cl = bpy.data.objects.get('MX_Rig_Clouds')
                vol = cl is not None and cl.active_material is not None and \
                    any(n.bl_idname == 'ShaderNodeVolumePrincipled' for n in cl.active_material.node_tree.nodes)
                bad = bad_drivers(all_drivers([cl] if cl else []))
                q = (ee.volumetric_tile_size, int(ee.volumetric_samples), bool(ee.use_volumetric_shadows))
                check('%s: in Neb Motion\'s storm cloud bank (a volume of his thresholded noise), its drivers simple, '
                      'EEVEE\'s volumes finer (tile %s, %d samples, shadows %s)' % ((key,) + q),
                      vol and not bad and q == ('4', 96, True), bad[:2])
            apply('NB_TESSERACT')
            after = (ee.volumetric_tile_size, int(ee.volumetric_samples))
            check('the volume quality put back when the storm goes (%s -> %s)' % (before, after), after == before)
        except Exception:
            res['errors'].append(('storm', traceback.format_exc()))
            check('storm cloud', False, traceback.format_exc()[-400:])
        save()
        # ---- round 9: the bolts light the cloud round them - a light at each fresh strike, none in the quiet
        try:
            o = apply('MTR_STORMCLOUDS')
            lamp = bpy.data.objects.get('MX_Rig_Strike')
            m = layers.viz_mod(o)
            hooked = lamp is not None and layers.get_input(m, 'Strike Light') == lamp and lamp.hide_render
            nl = []
            for f in (FQQ, FK, FK + 1, FK + 2):
                sc.frame_set(f)
                o.update_tag()
                nl.append(light_instances(o))
            res['values']['strike lights'] = nl
            check('Lightning Clouds: the rig\'s strike light (hidden itself) put at each fresh bolt - %d in the quiet, '
                  '%s just after a lone kick' % (nl[0], nl[1:]), hooked and nl[0] == 0 and max(nl[1:]) >= 1, nl)
        except Exception:
            res['errors'].append(('strike', traceback.format_exc()))
            check('strike lights', False, traceback.format_exc()[-400:])
        save()
        # ---- round 9: Bloodshot's veins further, and Bloodshot Raw's without their glow
        try:
            o = apply('WF_EYEBLOOD')
            r1, g1 = knob(o, 'MX Vein Reach'), knob(o, 'MX Vein Glow')
            o = apply('WF_EYEBLOODRAW')
            r2, g2 = knob(o, 'MX Vein Reach'), knob(o, 'MX Vein Glow')
            check('Bloodshot: the veins reach further toward the iris (%.2f), glowing %.1f; Bloodshot Raw: the same '
                  'reach (%.2f), no glow (%.1f)' % (r1, g1, r2, g2), r1 > 0.5 and g1 > 1.0 and r2 > 0.5 and g2 == 0.0)
            # (v37: Bloodshot Raw's real vessels reach 0.75 - bl_v37)
        except Exception:
            res['errors'].append(('veins', traceback.format_exc()))
            check('veins', False, traceback.format_exc()[-400:])
        save()
        # ---- round 9: Four Doors - a door in each wall, turning left or right into the next hall on the bar
        try:
            o = apply('WF_FOURDOORS')
            ins = inputs_of(o)
            sides, turns = [], []
            nbars = 16
            fb0 = FL
            for k in range(nbars):
                f = int(round(fb0 + k * 4 * fpb + 0.5 * fpb))
                co, at, fc = ev_at(o, f)
                pa = part_of(at)
                dark = co[pa == 4]                    # (the dark openings of the side doors)
                near = dark[(dark[:, 1] > 0.5) & (dark[:, 1] < 6.0)]
                sides.append((int((near[:, 0] < 0).sum() > 0), int((near[:, 0] > 0).sum() > 0)))
                bulbs = co[pa == 2]
                far = bulbs[(bulbs[:, 1] > 9.0) & (bulbs[:, 1] < 16.0)]
                if len(far):
                    turns.append(float(np.median(far[:, 0])))
            both = sum(1 for a_, b_ in sides if a_ and b_)
            lr = (sum(1 for x in turns if x < -1.0), sum(1 for x in turns if x > 1.0))
            res['values']['four doors'] = {'both walls': both, 'left/right ahead': lr}
            check('Four Doors: doors on both walls near the camera in %d of %d bars; the hall ahead turning left %d and '
                  'right %d times (a coin a corner, one a bar, even turns)' % (both, nbars, lr[0], lr[1]),
                  ins.get('Maze') == 1.0 and ins.get('Both Walls') == 1.0 and ins.get('Even Turns') == 1.0 and
                  both >= nbars // 2 and lr[0] >= 2 and lr[1] >= 2, sides, turns)
        except Exception:
            res['errors'].append(('four doors', traceback.format_exc()))
            check('Four Doors', False, traceback.format_exc()[-400:])
        save()
        # ---- round 9: Tape Corners at one even speed (a turn as long as its arc at the straights' speed)
        try:
            o = apply('WF_TAPECORNERS')
            ins = inputs_of(o)
            sp_ = ins['Speed (frames per beat)'] * ins['Spacing']
            arc = ins['Corner Radius'] * np.pi / 2.0
            tb = arc / sp_
            # the bulbs hang on the path: the nearest ahead comes at the camera at the straights' speed, in the turns too
            dd = []
            for f in range(FL, FL + int(9 * fpb)):
                co, at, fc = ev_at(o, f)
                b_ = co[part_of(at) == 2]
                b_ = b_[b_[:, 1] > 0.3]
                dd.append(float(np.min(np.linalg.norm(b_[:, :2], axis=1))))
            st = np.diff(dd)
            st = st[st < 0]                        # (frames where the same bulb came nearer)
            spd = -st * fpb                        # metres a beat
            res['values']['tape corners speed'] = [round(float(x), 2) for x in np.percentile(spd, [5, 50, 95])]
            check('Tape Corners: even turns (%.2f beats a turn at %.2f m a beat); the nearest bulb comes at the camera '
                  'at %s m a beat (5/50/95 %%: no surge round the corners)' % (tb, sp_, res['values'][
                      'tape corners speed']), ins.get('Even Turns') == 1.0 and
                  np.percentile(spd, 95) < 1.6 * sp_ and np.percentile(spd, 50) > 0.6 * sp_)
        except Exception:
            res['errors'].append(('tape corners', traceback.format_exc()))
            check('Tape Corners', False, traceback.format_exc()[-400:])
        save()
        # ---- variants: the tesseract tunnel's copies inside the HUD cylinder; the winding tunnel; the feathers
        try:
            if 'NB_TESSTUNNEL' not in P:                 # (v38: dropped in round 11)
                raise StopIteration
            o = apply('NB_TESSTUNNEL')
            objs = layers.layer_objects()
            ts = layer('Tesseract')
            co, at, fc = ev_at(ts, FL)
            orbs = int((part_of(at) == 1).sum()) // 42
            ins = inputs_of(ts)
            want_orbs = ins['Copies'] * ins['Nested'] * 16
            check('Tesseract HUD Tunnel: %d tesseracts down the way (%d orbs), inside the HUD cylinder (%d '
                  'visualizers), on the green tube' % (ins['Copies'], orbs, len(objs)),
                  orbs == want_orbs and len(objs) >= 2 and sc.get('mx_vfx_preset', '') == 'HUD_GREEN')
        except StopIteration:
            log('Tesseract HUD Tunnel dropped in round 11')
        except Exception:
            res['errors'].append(('tess tunnel', traceback.format_exc()))
            check('tesseract tunnel', False, traceback.format_exc()[-400:])
        try:
            def centre_off(key):
                o = apply(key)
                offs = []
                for f in (FL, FL + int(8 * fpb), FL + int(16 * fpb)):
                    co, at, fc = ev_at(o, f)
                    h = co[(part_of(at) == 0) & (co[:, 1] > 20.0) & (co[:, 1] < 40.0)]
                    offs.append(float(np.hypot(np.median(h[:, 0]), np.median(h[:, 2]) - 0.0)) if len(h) else 0.0)
                return max(offs)
            w1, w0 = centre_off('CC_LIGHTWIND'), centre_off('CC_LIGHTTUNNEL')
            check('Winding Tunnel: the tunnel 20 to 40 m ahead swings %.1f m off the line (the straight one %.1f m)' % (
                w1, w0), w1 > 1.5 and w0 < 0.8)
            o = apply('CC_HYPERTUNNEL')
            ins = inputs_of(o)
            co, at, fc = ev_at(o, FL)
            hair = int((part_of(at) == 0).sum())
            check('Hyperspace Tunnel: every hair a flat feather (%d hair points: %d hairs x %d points x 2)' % (
                hair, ins['Hairs'], ins['Segments']), ins['Feathers'] == 1.0 and hair == ins['Hairs'] * ins['Segments'] * 2)
        except Exception:
            res['errors'].append(('tunnels', traceback.format_exc()))
            check('winding / feather tunnels', False, traceback.format_exc()[-400:])
        try:
            if 'CC_VORTEX' not in P:                     # (v37: dropped in round 10 - its Look on its own)
                layers.apply_look('VORTEX')
                o = first_layer()
            else:
                o = apply('CC_VORTEX')
            co, at, fc = ev_at(o, FL)
            rb = co[part_of(at) == 0].reshape(-1, 3, 3)
            wd = np.linalg.norm(rb[:, 0] - rb[:, 2], axis=1)
            check('Particle Vortex: thin ribbons (widest %.3f m)' % float(wd.max()), float(wd.max()) < 0.15)
        except Exception:
            res['errors'].append(('vortex', traceback.format_exc()))
            check('vortex ribbons', False, traceback.format_exc()[-400:])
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
                    sc.render.filepath = os.path.join(OUT, 'v36_%s.png' % key)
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
