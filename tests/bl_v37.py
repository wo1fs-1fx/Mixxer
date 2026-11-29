"""Background test for v37: Bad Normals' fourteen shots made into audio-reactive Looks and presets ("can u do the same
thing but with these bad normal presets"), the round-10 changes (Point Cloud Scan's own 3D models, Lightning in the
Clouds without bolts, the wrecked HUD tube, the real vessels, Four Doors shut and never folding back, the moon's
meteors, Memory Smear's own pictures; seven presets dropped) and the extras asked for (the flash flight and six cloud
flights, his other skies, the smear with other effects).

Checks the ten new groups and the changed ones build clean at their versions; the registries (the Looks in Bad
Normals' and MTR's sections, the new surfaces, the dropped presets, the new ones each in its artist's light, the
kinds); the stand-ins (Suzanne, the hand, the poster); what the changes do on a real song (a model loaded from a file
as the scan, a picture with see-through parts as the memory, the bolts left out, tiles missing and loose, the doors
shut, the meteor and its trail) and what the new Looks do (the wedges, the Julia morphing, the morph from A to B, the
layers opening, the trails, the seams sliding, the glass heart beating, the hologram glitching, the domes launched on
the beat, the tentacles reaching); every new and changed preset on the song (no NaN, every driver simple, its Visual
FX, its cost a frame).

Blender -b --factory-startup --python bl_v37.py -- <src> <analysis_dir> <out_dir> [render_pct] [what]
what: all (default) | build | looks | presets | renders. The analysis folder is copied.
Writes result.json (and v37_<KEY>.png with renders).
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
NEW_GROUPS = {'MX KaleidoCity': 1, 'MX Julia4D': 1, 'MX SdfMorph': 1, 'MX LayeredType': 1, 'MX TextTrail': 1,
              'MX GradientArt': 1, 'MX GlassFlower': 1, 'MX HoloProjector': 1, 'MX ShockVolume': 1, 'MX Symbiote': 1}
CHANGED = {'MX LightningTree': 5, 'MX DoorHall': 5, 'MX RingTunnel': 7, 'MX FractalBloom': 3, 'MX PixelSort': 2,
           'MX PointScan': 2, 'MX MemorySmear': 2, 'MX CloudSky': 2, 'MX MoonSurface': 2, 'MX WireTangle': 2,
           'MX LineWorld': 2, 'MX MemoryScatter': 2, 'MX HairTunnel': 3}
NEW_LOOKS = ('KALEIDO_CITY', 'JULIA_4D', 'SDF_MORPH', 'LAYERED_TYPE', 'TEXT_TRAIL', 'GRADIENT_ART', 'GLASS_FLOWER',
             'HOLO_PROJECTOR', 'SHOCK_VOLUME', 'SYMBIOTE', 'PIXEL_HAND')
SURFACES = ('KALEIDO', 'JULIA', 'MORPH', 'LAYERS', 'TRAIL', 'GRADIENT', 'GLASSFLOWER', 'HOLOSLICE', 'SHOCK', 'GOO')
DROPPED = ('CC_MEMORYSEA', 'CC_MEMORYSEACOLD', 'CC_MOONRED', 'CC_PAINTNIGHT', 'CC_PAINTTOWN', 'CC_VORTEX',
           'CC_VORTEXCYAN')
CHANGED_PRESETS = ['CC_LENSWIRES', 'CC_LIGHTWIND', 'CC_LINENEON', 'CC_LINEROOM', 'CC_LINEWORLD', 'CC_MEMORYSCATTER',
                   'CC_MOONEARTH', 'CC_MOONSURFACE', 'CC_POINTSCAN', 'CC_WIREPANO', 'MTR_LIGHTNING', 'NB_TESSTUNNEL',
                   'WF_EYEBLOODRAW', 'WF_FOURDOORS']
SHOTS = {'Morph anything into anything': 'BN_MORPH', 'Symbiote tentacles': 'BN_SYMBIOTE',
         'Particle orb': 'BN_PARTICLEORB', '4D Julia fractal': 'BN_JULIA', 'Projector hologram': 'BN_HOLOGRAM',
         'Volumetric shockwave': 'BN_SHOCKWAVE', 'Layered type': 'BN_LAYERS', 'Fractal Ball': 'BN_FRACTALBALL',
         'Onion Dome': 'BN_ONIONDOME', 'Pentagon': 'BN_PENTAGON', 'Octagon': 'BN_OCTAGON', 'Hex City': 'BN_HEXCITY',
         'Folded Crown': 'BN_FOLDCROWN', 'Flat Mandala': 'BN_FLATMANDALA', 'Stone Hexagon': 'BN_STONEHEX',
         'Text trails': 'BN_TEXTTRAIL', 'Luminous glass flower': 'BN_GLASSFLOWER',
         '2D-looking gradient art': 'BN_GRADIENT', '3D pixel sorting': 'BN_PIXELHAND'}
ADDED = ['MTR_STORMFLASH', 'MTR_CLOUDDAY', 'MTR_CLOUDGOLD', 'MTR_CLOUDDAWN', 'MTR_CLOUDGREY', 'MTR_CLOUDMOON',
         'MTR_CLOUDSEA', 'CC_SKYFAST', 'CC_CONTRAILS', 'CC_SKYOVERCAST', 'CC_SKYDAWN', 'CC_SMEARTAPE', 'CC_SMEARCRT',
         'CC_SMEARRAYS', 'CC_SMEARKALEIDO'] + list(dict.fromkeys(SHOTS.values()))
V38_DROPPED = ('BN_GLASSFLOWER', 'CC_CONTRAILS', 'CC_LINEWORLD', 'NB_TESSTUNNEL')     # (round 11)
ADDED = [k for k in ADDED if k not in V38_DROPPED]
CHANGED_PRESETS = [k for k in CHANGED_PRESETS if k not in V38_DROPPED]
SHOTS = {s_: k for s_, k in SHOTS.items() if k not in V38_DROPPED}
N_PRESETS = 498                 # (v51: Tile Turn dropped, 8 more Modular patches and 4 remixes; v50: Clockwork and Strandbeest dropped, the 11 Modular presets; v49: five more Song Machines and two beat Harmonographs; v48: Pipe Dream and Speaker Wall dropped, 5 more Song Machines; v47: Chladni Plate, Tesla Coil and Hit Galaxy dropped, 4 more Song Machines and 4 variants; v46: Voice Brush and Step City Corners dropped, 4 more Song Machines and 6 variants; v45: Tempo Orrery dropped, 5 more Song Machines and 4 variants; v44: the 2 Fusion Blends, the 5 Song Machines; v43: 3 Fusion Mixes dropped, the 10 Fusion Blends; v42: the 13 Fusion Mixes; v41: the 30 Fusions; v40: 4 dropped, 5 combos and 6 simulations; v39: the 85 FX Playlist presets; v38: 28 more, 4 dropped; v52: twelve more; v53: twelve more; v54: twelve more)


def log(*a):
    print('MXV37', *a, flush=True)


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
    from mixxer import bake, defaults, kinds, vfxpresets
    from mixxer import yours
    from mixxer.viz import bakes_v37, groups, layers, rigs, surfaces
    from mixxer.viz import looks_v37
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
    check('the v37 groups at their versions (%s)' % ', '.join('%s %s' % (n[3:], v) for n, v in want.items()),
          all((vers[n] or 0) >= v for n, v in want.items()) and          # (v38: a few changed again)
          all(bpy.data.node_groups[n].get('mx_version') == vers[n] for n in vers if bpy.data.node_groups.get(n)),
          vers)
    save()
    if WHAT == 'build':
        raise SystemExit

    # ================================================================== registries
    lg = dict(layers.LOOK_GROUPS)
    check('the new Looks in Bad Normals\' section (and Cloud Light in MTR\'s), each with its icon, kind and camera band',
          all(k in looks_v37.NEW and k in layers.LOOKS and k in layers.CAM_BAND and layers.LOOKS[k][2] in icons and
              k in lg.get('Bad Normals', []) and k in kinds.LOOK_KIND for k in NEW_LOOKS) and
          'CLOUD_LIGHT' in lg.get('MTR Animation', []) and 'CLOUD_LIGHT' in kinds.LOOK_KIND,
          [k for k in NEW_LOOKS if k not in lg.get('Bad Normals', []) or k not in layers.CAM_BAND or
           k not in kinds.LOOK_KIND or layers.LOOKS[k][2] not in icons])
    skinds = [k for k, _l, _d in surfaces.KINDS]
    check('the new surfaces on the Surface menu (%s)' % ', '.join(SURFACES),
          all(k in skinds and k in surfaces.BUILDERS for k in SURFACES))
    knob_kinds = {}
    for k in skinds:
        try:
            m = surfaces.make(k, 'MX_T37_' + k, 'STEEL')
        except Exception:
            continue
        for n in m.node_tree.nodes:
            if n.name.startswith('MX ') and n.bl_idname in ('ShaderNodeValue', 'ShaderNodeRGB'):
                knob_kinds.setdefault(n.name, set()).add(n.bl_idname)
        bpy.data.materials.remove(m)
    both = sorted(k for k, v in knob_kinds.items() if len(v) > 1)
    check('every surface knob one kind on every surface (a number or a colour, never both)', not both, both)
    P = defaults.PRESETS
    check('the seven presets dropped in round 10 are gone (%s), their Looks kept' % ', '.join(DROPPED),
          not any(k in P for k in DROPPED) and all(k in layers.LOOKS for k in ('MEMORY_SEA', 'PAINT_TOWN', 'VORTEX')))
    wrong = []
    for k in ADDED + CHANGED_PRESETS:
        r = P[k][4].get('rig')
        rk = r if isinstance(r, str) else r[0]
        if rigs.RIGS[rk][1] != P[k][1]:
            wrong.append((k, rk))
    check('the %d new presets are there, icons valid, each (and every changed one) in its artist\'s own light' % len(
        ADDED), all(k in P for k in ADDED) and all(P[k][2] in icons for k in ADDED) and not wrong, wrong,
        [k for k in ADDED if k in P and P[k][2] not in icons])
    check('every one of his fourteen shots (and each card of the two card shots) is a Bad Normals preset (%d)' % len(
        SHOTS), all(k in P and P[k][1] == 'Bad Normals' for k in SHOTS.values()))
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
    # the stand-ins
    suz, hand, hup, post = bakes_v37.suzanne(), bakes_v37.hand(), bakes_v37.hand_up(), bakes_v37.poster()
    hd = np.array(hand.dimensions)
    check('the stand-ins made once and kept out of the scene: Suzanne (%d faces), the hand (%d faces, %.2f m long), '
          'raised, the poster (%dx%d)' % (len(suz.data.polygons), len(hand.data.polygons), hd.max(), post.size[0],
                                           post.size[1]),
          len(suz.data.polygons) > 1500 and len(hand.data.polygons) > 2000 and 1.0 < hd.max() < 1.8 and
          hup.dimensions[2] > hup.dimensions[0] and tuple(post.size) == (690, 540) and
          not any(o.name in sc.objects for o in (suz, hand, hup)) and bakes_v37.suzanne() == suz, hd)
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

    # ================================================================== the round-10 changes
    if WHAT in ('all', 'looks'):
        try:
            # Point Cloud Scan: a model from a file - an OBJ written here, two materials - is its scan
            me = bpy.data.meshes.new('T37 Monkey')
            import bmesh
            bm = bmesh.new()
            bmesh.ops.create_monkey(bm)
            bm.to_mesh(me)
            bm.free()
            for nm_, col_ in (('T37 Red', (0.8, 0.05, 0.05, 1.0)), ('T37 Blue', (0.05, 0.1, 0.8, 1.0))):
                mt_ = bpy.data.materials.new(nm_)
                mt_.diffuse_color = col_
                try:
                    mt_.use_nodes = True
                except Exception:
                    pass
                bs_ = next((n_ for n_ in mt_.node_tree.nodes if n_.type == 'BSDF_PRINCIPLED'), None) \
                    if mt_.node_tree is not None else None
                if bs_ is not None:                     # (the OBJ writes the Principled colour as its Kd)
                    bs_.inputs['Base Color'].default_value = col_
                me.materials.append(mt_)
            for p_ in me.polygons:
                p_.material_index = 1 if p_.center.x > 0 else 0
            tob = bpy.data.objects.new('T37 Monkey', me)
            sc.collection.objects.link(tob)
            bpy.ops.object.select_all(action='DESELECT')
            tob.select_set(True)
            bpy.context.view_layer.objects.active = tob
            objp = os.path.join(OUT, 't37_monkey.obj')
            bpy.ops.wm.obj_export(filepath=objp, export_selected_objects=True, export_materials=True)
            bpy.data.objects.remove(tob)
            o = apply('CC_POINTSCAN')
            n_bust = counts(o, FL)[1]
            check('Point Cloud Scan: finer dots (Dot Size %.4f, %d dots)' % (
                inputs_of(o)['Dot Size'], n_bust), inputs_of(o)['Dot Size'] < 0.002 and n_bust > 80000)
            check('a Look with "Your Object" takes a dropped 3D file (the file handler, the button)',
                  bool(yours.model_targets()) and hasattr(bpy.types, 'MIXXER_FH_model') and
                  hasattr(bpy.ops.mixxer, 'load_model'))
            mo = yours.load_model(objp)
            cols = np.empty(len(mo.data.color_attributes['mx_model_col'].data) * 4, np.float32)
            mo.data.color_attributes['mx_model_col'].data.foreach_get('color', cols)
            cols = cols.reshape(-1, 4)
            set_inputs(o, {'Your Object': mo})
            n_m = counts(o, FL)[1]
            mc = attr_of(o, FL, 'mx_col', 'points')
            pos = attr_of(o, FL, 'position', 'points')
            red = mc[:, 0] > mc[:, 2]
            check('the OBJ loaded as one object out of the scene with its materials\' colours baked (%d faces, %.0f%% '
                  'red corners), the scan its dots (%d, %d before) in its colours - red on one side, blue on the '
                  'other - fitted into the shot (%.2f m high)' % (
                      len(mo.data.polygons), 100 * (cols[:, 0] > cols[:, 2]).mean(), n_m, n_bust,
                      float(np.ptp(pos[:, 2]))),
                  mo.name not in sc.objects and len(mo.data.polygons) == 500 and
                  0.3 < (cols[:, 0] > cols[:, 2]).mean() < 0.7 and abs(n_m - 90000) < 9000 and
                  0.25 < red.mean() < 0.75 and np.mean(pos[red, 0]) < np.mean(pos[~red, 0]) and
                  0.15 < float(np.ptp(pos[:, 2])) < 0.6)
            save()
            # Memory Smear: a picture of yours with a see-through half
            img = bpy.data.images.new('T37 Pic', 300, 150, alpha=True)
            px = np.zeros((150, 300, 4), np.float32)
            px[..., 0], px[..., 1], px[..., 3] = 0.9, 0.3, 1.0
            px[:, 150:, 3] = 0.0
            img.pixels.foreach_set(px.ravel())
            o = apply('CC_MEMORYSMEAR')
            n0 = counts(o, FQ)[0]
            set_inputs(o, {'Your Picture': img})
            n1 = counts(o, FQ)[0]
            mcol = attr_of(o, FQ, 'mx_col')
            cols_in = int(inputs_of(o)['Columns'])
            check('Memory Smear takes your picture: its own shape (%d pixels across, %d before), its see-through half '
                  'left out (%d points, %d before), its colours (red %.2f, blue %.2f)' % (
                      cols_in, cols_in, n1, n0, float(np.median(mcol[:, 0])), float(np.median(mcol[:, 2]))),
                  n1 < n0 * 0.8 and float(np.median(mcol[:, 0])) > 0.5 and float(np.median(mcol[:, 2])) < 0.1)
            save()
            # Lightning in the Clouds: no bolts, the light flashing on the hits
            o = apply('MTR_LIGHTNING')
            nb_q = counts(o, FQ)[0]
            nb_l = counts(o, FL)[0]
            nl = layer('Cloud Light')
            check('Lightning in the Clouds: a Cloud Light layer, no bolts drawn (%d points loud, %d quiet), no dust, '
                  'the strike light a rig light' % (nb_l, nb_q),
                  nl is not None and nb_l == 0 and nb_q == 0 and not any('Dust' in o_.name for o_ in sc.objects
                                                                         if o_.get('mx_rig')) and
                  bpy.data.objects.get('MX_Rig_Strike') is not None)
            # the wrecked tube: tiles missing and loose (v38: Tesseract HUD Tunnel dropped in round 11 - its tube's
            # broken tiles checked on the HUD Cylinder Look of its own)
            if 'NB_TESSTUNNEL' in P:
                o = apply('NB_TESSTUNNEL')
                hud = layer('HUD Cylinder')
            else:
                layers.apply_look('HUD_CYLINDER')
                hud = first_layer()
                set_inputs(hud, {'Broken Tiles': 0.35, 'Loose Tiles': 0.25})
            iv = inputs_of(hud)
            set_inputs(hud, {'Broken Tiles': 0.0, 'Loose Tiles': 0.0})
            n_whole = counts(hud, FQ)[0]
            set_inputs(hud, {'Broken Tiles': iv['Broken Tiles'], 'Loose Tiles': iv['Loose Tiles']})
            n_wreck = counts(hud, FQ)[0]
            check('The HUD tube: tiles missing and loose (Broken %.2f, Loose %.2f: %d points, %d whole)' % (
                iv['Broken Tiles'], iv['Loose Tiles'], n_wreck, n_whole),
                iv['Broken Tiles'] > 0.1 and iv['Loose Tiles'] > 0.1 and n_wreck != n_whole)
            # the veins: real vessels on Bloodshot Raw
            o = apply('WF_EYEBLOODRAW')
            check('Bloodshot Raw: real vessels (Vein Style %.0f), no glow' % knob(o, 'MX Vein Style'),
                  knob(o, 'MX Vein Style') == 1.0 and knob(o, 'MX Vein Glow') == 0.0)
            # Four Doors: every door shut
            o = apply('WF_FOURDOORS')
            check('Four Doors: the side doors shut (Doors Ajar %.1f)' % inputs_of(o)['Doors Ajar'],
                  inputs_of(o)['Doors Ajar'] == 0.0)
            # the moon's meteor and its trail
            o = apply('CC_MOONEARTH')
            seen = 0
            for f in range(FL - 20, FL + 20, 2):
                pa = attr_of(o, f, 'mx_part')
                if pa is not None and (np.round(pa) == 3).any() and (np.round(pa) == 4).any():
                    seen += 1
            check('Earthrise: a meteor and its fading trail coming in before the hits (%d of 20 frames)' % seen,
                  seen > 0)
        except Exception:
            res['errors'].append(('round 10', traceback.format_exc()))
            check('round 10', False, traceback.format_exc()[-500:])
        save()

    # ================================================================== the new Looks on the song
    if WHAT in ('all', 'looks'):
        def two(key, name, fa=FQ, fb=FL):
            o = apply(key)
            return o, counts(o, fa)[0], counts(o, fb)[0]
        try:
            o, a, b = two('BN_HEXCITY', 'Kaleido City')
            kk = attr_of(o, FL, 'mxk_k')
            check('Hex City: six copies of the city, each its wedge number (%s), the windows\' share' % sorted(
                set(np.round(kk).astype(int).tolist())), sorted(set(np.round(kk).astype(int).tolist())) ==
                list(range(6)) and a > 1000)
            o, a, b = two('BN_JULIA', '4D Julia')
            check('4D Julia: meshed (%d / %d points), morphing between the quiet and the loud frame' % (a, b),
                  a > 500 and b > 500 and a != b)
            ao = attr_of(o, FL, 'mxj_ao')
            band = knob(o, 'MX Band')                    # (v38: the preset sets its own cut - 0.65)
            band = 0.8 if band is None else band
            lit = 0.0 if ao is None else float((ao > band).mean())
            amb = sc.world.node_tree.nodes.get('MX Ambient') if sc.world else None
            check('4D Julia: his AO bands worked out from the set (%.0f%% of it white, the rest in its folds black), '
                  'his grey world lighting it from all round' % (100 * lit), ao is not None and 0.2 < lit < 0.95 and
                  amb is not None)
            o = apply('BN_MORPH')
            set_inputs(o, {'Morph Bars': 0.0, 'Morph': 0.0})
            ab0 = attr_of(o, FQ, 'mx_ab')
            set_inputs(o, {'Morph': 1.0})
            ab1 = attr_of(o, FQ, 'mx_ab')
            check('Morph Anything: the monkey at 0 (its share, mx_ab %.2f), the hand at 1 (%.2f)' % (
                float(ab0.mean()), float(ab1.mean())), ab0 is not None and ab1 is not None and
                ab0.mean() > 0.65 and ab1.mean() < 0.35)
            o = apply('BN_LAYERS')
            g0 = attr_of(o, FQQ, 'position')
            g1 = attr_of(o, FL, 'position')
            check('Layered Type: the stack opens on the loud frame (%.2f m wide, %.2f quiet)' % (
                float(np.ptp(g1[:, 0])), float(np.ptp(g0[:, 0]))), np.ptp(g1[:, 0]) > np.ptp(g0[:, 0]))
            o, a, b = two('BN_TEXTTRAIL', 'Text Trail')
            check('Text Trails: four letters on their trails (%d points)' % b, b > 5000)
            o = apply('BN_GRADIENT')
            p0 = attr_of(o, FQQ, 'position')
            p1 = attr_of(o, FL, 'position')
            check('Gradient Capsules: sixteen capsules, their seams moved by the music (%d points)' % len(p1),
                  len(p0) == len(p1) and float(np.abs(p0 - p1).max()) > 0.02)
            for key, nm in (('BN_GLASSFLOWER', 'Glass Flower'), ('BN_HOLOGRAM', 'Projector Hologram'),
                            ('BN_SHOCKWAVE', 'Shockwave'), ('BN_SYMBIOTE', 'Symbiote')):
                if key not in P:                        # (v38: Glass Flower dropped in round 11 - its Look stays)
                    layers.apply_look('GLASS_FLOWER')
                    o = first_layer()
                else:
                    o = apply(key)
                gq = attr_of(o, FQQ, 'mx_glow')
                gl_ = attr_of(o, FL, 'mx_glow')
                check('%s: built (%d points), brighter or changed on the loud frame (glow %.2f, %.2f quiet)' % (
                    nm, 0 if gl_ is None else len(gl_), 0 if gl_ is None else float(gl_.mean()),
                    0 if gq is None else float(gq.mean())),
                    gl_ is not None and gq is not None and len(gl_) > 100 and
                    (len(gl_) != len(gq) or float(gl_.mean()) != float(gq.mean())))
            o = apply('BN_PIXELHAND')
            from mixxer.viz import bakes_v38             # (v38: the kit thumbnail's arm and hand - bl_v38)
            check('Pixel Sort Hand: the hand is its stone', inputs_of(o).get('Your Object') in (
                bakes_v37.hand(), bakes_v38.arm_hand()))
        except Exception:
            res['errors'].append(('new looks', traceback.format_exc()))
            check('new looks', False, traceback.format_exc()[-500:])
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
                    sc.render.filepath = os.path.join(OUT, 'v37_%s.png' % key)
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
