"""Background test for v35: the round-8 changes and drops, the variants asked for, and seven new Looks from the
artists studied least (Neb Motion, Cinematic Cookie, Eduard_ov, Max Hay, XVNI, CGMatter).

Checks the seven new groups (Tesseract, Fusion Core, Hair Tunnel, LED Cathedral, Shaft, Dungeon, Hologram Globe) and the
four changed ones (the Greeble Tube's floor, the Lightning Tree's strikes on the hits and scatter, the Door Hall's
corners, the TV Wall's audio inspectors) build clean at their versions; the registries (the Looks in their artists'
sections, the five new surfaces, the two Visual FX chains and the tile's mirror, the two new rigs, the five presets
dropped, the 19 new ones each in its artist's own light, the two new artists in the presets' order); what each new
Look does with the music on a real song; the round-8 changes (no floor under Contour City, a bolt on every hit then
dark, no figure, no side doors, no bone piles, the bloodshot eye in the frame, the inspectors on the sets, the corners
of the tape hall); every changed and new preset on the song (no NaN, every driver simple, its Visual FX, its cost a
frame).

Blender -b --factory-startup --python bl_v35.py -- <src> <analysis_dir> <out_dir> [render_pct] [what]
what: all (default) | build | looks | presets | renders. The analysis folder is copied.
Writes result.json (and v35_<KEY>.png with renders).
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
NEW_GROUPS = {'MX Tesseract': 1, 'MX FusionCore': 1, 'MX HairTunnel': 1, 'MX LEDCathedral': 1, 'MX Shaft': 1,
              'MX Dungeon': 1, 'MX HoloGlobe': 1}
CHANGED = {'MX GreebleTube': 7, 'MX LightningTree': 3, 'MX DoorHall': 3, 'MX TVWall': 2}
NEW_LOOKS = {'TESSERACT': 'Neb Motion', 'FUSION_CORE': 'Neb Motion', 'HAIR_TUNNEL': 'Cinematic Cookie',
             'LED_CATHEDRAL': 'Eduard_ov', 'SHAFT': 'Max Hay', 'DUNGEON': 'XVNI', 'HOLO_GLOBE': 'CGMatter'}
SURFACES = ('FUSION', 'HAIRLIGHT', 'CATHEDRAL', 'SHAFT', 'DUNGEON')
NEW_FX = ('WOLFS_QUAD', 'XVNI_DUNGEON')
NEW_RIGS = {'NB_NEON': 'Neb Motion', 'CC_TWOTONE': 'Cinematic Cookie'}
DROPPED = ('BN_KALEIDO', 'IM_BLASTERAMBER', 'IM_CORONASMOKE', 'WF_RADARAMBER', 'MF_CLASHGREEBLE')
CHANGED_PRESETS = ['DK_ISOCITY', 'MTR_LIGHTNING', 'WF_DOORHALL', 'WF_EYEBLOOD', 'WF_FOUNDTAPE', 'WF_REDCUT',
                   'WF_SCOPEWALL']
ADDED = ['MF_CLASHLATTICE', 'MTR_STORMCLOUDS', 'WF_FOURDOORS', 'WF_TAPECORNERS',
         'CGM_HOLOGLOBE', 'CGM_HOLOGLOBERED', 'CC_LIGHTTUNNEL', 'CC_AMBERTUNNEL', 'CC_WIRES', 'ED_G6', 'ED_G6GOLD',
         'MH_SHAFT', 'MH_SHAFTRED', 'NB_TESSERACT', 'NB_TESSERACT3', 'NB_FUSIONCORE', 'NB_FUSIONICE', 'XV_DUNGEON',
         'XV_DUNGEONTEAL']
DROPPED36 = ('NB_FUSIONCORE',)                                  # (round 9 dropped one of them: bl_v36)
ADDED = [k for k in ADDED if k not in DROPPED36]
N_PRESETS = 498                 # (v51: Tile Turn dropped, 8 more Modular patches and 4 remixes; v50: Clockwork and Strandbeest dropped, the 11 Modular presets; v49: five more Song Machines and two beat Harmonographs; v48: Pipe Dream and Speaker Wall dropped, 5 more Song Machines; v47: Chladni Plate, Tesla Coil and Hit Galaxy dropped, 4 more Song Machines and 4 variants; v46: Voice Brush and Step City Corners dropped, 4 more Song Machines and 6 variants; v45: Tempo Orrery dropped, 5 more Song Machines and 4 variants; v44: the 2 Fusion Blends, the 5 Song Machines; v43: 3 Fusion Mixes dropped, the 10 Fusion Blends; v42: the 13 Fusion Mixes; v41: the 30 Fusions; v40: 4 dropped, 5 combos and 6 simulations; v39: the 85 FX Playlist presets; v38: 28 more, 4 dropped; v37: 34 more, 7 dropped; v36: 34 more, 1 dropped; v52: twelve more; v53: twelve more; v54: twelve more)


def log(*a):
    print('MXV35', *a, flush=True)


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
    from mixxer.viz import groups, layers, rigs, surfaces
    from mixxer.viz import looks_v35  # noqa: F401
    from mixxer.viz import scene as stage
    from bpy_extras.object_utils import world_to_camera_view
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
    i2 = FK - start
    FS = start + i2 + int(np.argmax(snare[i2:i2 + 2 * fps]))                    # a snare after it
    bi = [i for i in range(i0, i0 + 20 * fps) if np.floor(beat[i]) > np.floor(beat[i - 1])]
    FB = start + (bi[0] if bi else i1)                                          # the first frame of a beat
    fpb = float(np.median(np.diff(bi))) if len(bi) > 2 else fps * 0.5          # frames a beat
    w_ = int(1.2 * fps)
    qq = [i for i in range(w_ + 1, len(kick) - 1) if kick[i - w_:i + 1].max() < 0.25]
    FQQ = start + (qq[len(qq) // 2] if qq else 1)                               # no kick for 1.2 s
    log('song', info.get('name'), 'loud', FL, 'quiet', FQ, 'lone kick', FK, 'snare', FS, 'beat', FB, 'fpb', fpb,
        'no kicks', FQQ)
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
    check('the v35 groups at their versions (%s)' % ', '.join('%s %s' % (n[3:], v) for n, v in want.items()),
          all((vers[n] or 0) >= v for n, v in want.items()) and          # (v36: or later)
          all(bpy.data.node_groups[n].get('mx_version') == vers[n] for n in vers if bpy.data.node_groups.get(n)),
          vers)
    save()
    if WHAT == 'build':
        raise SystemExit

    # ================================================================== registries
    lg = dict(layers.LOOK_GROUPS)
    check('the seven new Looks, each in its artist\'s section with its icon, kind and camera band (%s)' % ', '.join(
        NEW_LOOKS),
          all(k in looks_v35.NEW and k in layers.LOOKS and k in layers.CAM_BAND and layers.LOOKS[k][2] in icons and
              k in lg.get(a, []) and k in kinds.LOOK_KIND for k, a in NEW_LOOKS.items()),
          [k for k, a in NEW_LOOKS.items() if k not in lg.get(a, [])])
    skinds = [k for k, _l, _d in surfaces.KINDS]
    check('the five new surfaces on the Surface menu (%s)' % ', '.join(SURFACES),
          all(k in skinds and k in surfaces.BUILDERS for k in SURFACES))
    knob_kinds = {}
    for k in skinds:
        try:
            m = surfaces.make(k, 'MX_T35_' + k, 'STEEL')
        except Exception:
            continue
        for n in m.node_tree.nodes:
            if n.name.startswith('MX ') and n.bl_idname in ('ShaderNodeValue', 'ShaderNodeRGB'):
                knob_kinds.setdefault(n.name, set()).add(n.bl_idname)
        bpy.data.materials.remove(m)
    both = sorted(k for k, v in knob_kinds.items() if len(v) > 1)
    check('every surface knob one kind on every surface (a number or a colour, never both)', not both, both)
    fx_types = set(vfx.ORDER)
    tile = next((e for e in vfx.EFFECTS if e[0] == 'tile'), None) if hasattr(vfx, 'EFFECTS') else None
    check('the new Visual FX chains (%s), every effect in them known; the tile mirrors in Four Doors' % ', '.join(
        vfxpresets.PRESETS[k][0] for k in NEW_FX if k in vfxpresets.PRESETS),
        all(k in vfxpresets.PRESETS and k in vfxpresets.ORDER and
            all(e in fx_types for e, _p in vfxpresets.PRESETS[k][2]) for k in NEW_FX) and
        any(e == 'tile' and p.get('p2') == 1 for e, p in vfxpresets.PRESETS['WOLFS_QUAD'][2]))
    check('the two new rigs, each its artist\'s (%s)' % ', '.join(NEW_RIGS),
          all(k in rigs.RIGS and rigs.RIGS[k][1] == a for k, a in NEW_RIGS.items()))
    P = defaults.PRESETS
    check('the presets dropped in round 8 are gone (%s)' % ', '.join(DROPPED), not any(k in P for k in DROPPED))
    wrong = []
    for k in ADDED + CHANGED_PRESETS:
        r = P[k][4].get('rig')
        rk = r if isinstance(r, str) else r[0]
        if rigs.RIGS[rk][1] != P[k][1]:
            wrong.append((k, rk))
    check('the %d new presets are there, icons valid, each (and every changed one) in its artist\'s own light' % len(
        ADDED), all(k in P for k in ADDED) and all(P[k][2] in icons for k in ADDED) and not wrong, wrong)
    order = [a for a, _ks in defaults.GROUPS]
    check('Neb Motion and Cinematic Cookie in the presets\' artists, in order (%s)' % ', '.join(order),
          'Neb Motion' in order and 'Cinematic Cookie' in order and
          order == sorted(order, key=lambda a: defaults.ARTISTS.index(a) if a in defaults.ARTISTS else 99))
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
    if WHAT in ('all', 'looks'):
        # ---- round 8: Contour City without its floor (the Greeble Tube's Floor), the inputs asked off
        try:
            def up_faces(o):
                """faces facing up, in the world (the floor's tops): the floor's faces go, their corners stay shared"""
                bpy.context.scene.frame_set(FL)
                o.update_tag()
                dg = bpy.context.evaluated_depsgraph_get()
                e = o.evaluated_get(dg)
                me = e.to_mesh()
                nz = np.empty(len(me.polygons) * 3, np.float32)
                me.polygons.foreach_get('normal', nz)
                nz = nz.reshape(-1, 3) @ np.array(o.matrix_world)[:3, :3].T
                e.to_mesh_clear()
                return int((nz[:, 2] > 0.5).sum()), len(nz)
            o = apply('DK_ISOCITY')
            f0 = inputs_of(o).get('Floor')
            u0, a0 = up_faces(o)
            set_inputs(o, {'Floor': 1.0})
            u1, a1 = up_faces(o)
            check('Contour City: no floor under the light (Floor %s: %d faces, %d of them facing up; with the floor %d '
                  'more, all facing up)' % (f0, a0, u0, a1 - a0), f0 == 0.0 and a1 - a0 > 20 and u1 - u0 == a1 - a0)
            for key, inp, v in (('WF_DOORHALL', 'Figure', 0.0), ('WF_FOUNDTAPE', 'Side Doors', 0.0),
                                ('WF_REDCUT', 'Bone Piles', 0.0)):
                o = apply(key)
                vals = {nm: inputs_of(ob).get(inp) for ob in layers.layer_objects() for nm in (ob.name,)
                        if inp in inputs_of(ob)}
                check('%s: %s %s (round 8)' % (key, inp, v), vals and all(x == v for x in vals.values()), vals)
        except Exception:
            res['errors'].append(('round8 inputs', traceback.format_exc()))
            check('round-8 inputs', False, traceback.format_exc()[-400:])
        save()
        # ---- the bloodshot eye whole in the frame (round 8: "the blood shot part is a bit off screen")
        try:
            o = apply('WF_EYEBLOOD')
            cam = bpy.data.objects['CAM_Mixxer']
            fr = []
            for f in (FQ, FL, FL + 5):
                co, at, fc = ev_at(o, f)
                w = np.array(o.matrix_world)
                p = co @ w[:3, :3].T + w[:3, 3]
                ball = p[part_of(at) == 1]
                uv = np.array([world_to_camera_view(sc, cam, __import__('mathutils').Vector(q))[:2] for q in ball[::7]])
                fr.append(float(((uv > 0.01) & (uv < 0.99)).all(1).mean()))
            check('Bloodshot: the whole eye in the frame (%s of the eyeball\'s points inside)' % fr, min(fr) > 0.995)
        except Exception:
            res['errors'].append(('eye', traceback.format_exc()))
            check('Bloodshot eye', False, traceback.format_exc()[-400:])
        save()
        # ---- the lightning: a bolt on every hit, flashing and gone (round 8: "these still seem not fast enough")
        try:
            o = apply('MTR_LIGHTNING')
            set_inputs(o, {'Bolts': True})        # (v37: Lightning in the Clouds has its bolts off)
            gl = []
            for f in range(FK - 2, FK + 14):
                co, at, fc = ev_at(o, f)
                g_ = at['mx_glow'][1]
                gl.append(float(np.percentile(g_, 99.5)) if len(g_) else 0.0)
            gl = np.array(gl)
            pk_ = float(gl[2:5].max())
            later = float(gl[8:].min())
            res['values']['lightning glow'] = gl.round(2).tolist()
            check('Lightning: a bolt flashing on the lone kick (%.2f) and dying away within half a second (%.2f)' % (
                pk_, later), pk_ > 0.5 and later < 0.5 * pk_)
            o = apply('MTR_STORMCLOUDS')
            co, at, fc = ev_at(o, FL + 1)
            x = co[:, 0][at['mx_glow'][1] > 0.05] if len(co) else np.zeros(1)
            check('Lightning Clouds: the bolts out to the sides (%.1f m to %.1f m across)' % (x.min(), x.max()),
                  len(x) > 10 and x.max() - x.min() > 8.0)
        except Exception:
            res['errors'].append(('lightning', traceback.format_exc()))
            check('Lightning', False, traceback.format_exc()[-400:])
        save()
        # ---- the scope wall's sets showing audio inspectors (round 8: "an audio inspector instead of the noise")
        try:
            o = apply('WF_SCOPEWALL')
            co, at, fc = ev_at(o, FL)
            tvb = at['mx_tvb'][1]
            uvz = at['mx_uv'][1][:, 2]
            scr = np.round(tvb[:, 2]) == 0
            sets = {}
            for j_, k_ in zip(np.round(tvb[scr, 1]).astype(int).tolist(), np.round(uvz[scr]).astype(int).tolist()):
                sets[j_] = k_
            kinds_ = np.array(list(sets.values()))
            ks_ = sorted(set(kinds_.tolist()))
            stat = float((kinds_ == 1).mean())
            check('Scope Wall: the sets show the inspectors - spectrum, meters, waterfall, phase - (kinds %s of %d '
                  'sets), only a few static (%d of them)' % (ks_, len(kinds_), int((kinds_ == 1).sum())),
                  {6, 7, 8, 9} <= set(ks_) and stat < 0.2)
        except Exception:
            res['errors'].append(('scopewall', traceback.format_exc()))
            check('Scope Wall', False, traceback.format_exc()[-400:])
        save()
        # ---- the tape hall's corners: 90-degree turns on the beat (round 8)
        try:
            from mathutils import Vector
            o = apply('WF_TAPECORNERS')
            cam = bpy.data.objects['CAM_Mixxer']
            spans, hits = [], []
            for k in range(0, 17):
                f = int(FB + k * fpb)
                co = ev_at(o, f)[0]
                spans.append(float(co[:, 0].max() - co[:, 0].min()))
                dg = bpy.context.evaluated_depsgraph_get()
                mi = o.matrix_world.inverted()
                org = mi @ cam.matrix_world.translation
                dr = (mi.to_3x3() @ (cam.matrix_world.to_3x3() @ Vector((0.0, 0.0, -1.0)))).normalized()
                ok_, loc_, _n, _i = o.ray_cast(org, dr, distance=200.0, depsgraph=dg)
                hits.append(float((loc_ - org).length) if ok_ else 200.0)
            set_inputs(o, {'Corners': 0.0})
            co = ev_at(o, FB)[0]
            straight = float(co[:, 0].max() - co[:, 0].min())
            check('Tape Corners: the hall turns (it spans %.1f m across round its corners, %.1f m straight); straight '
                  'ahead the nearest wall is never nearer than %.1f m' % (min(spans), straight, min(hits)),
                  min(spans) > 2.0 * straight and min(hits) > 1.5, [round(x, 1) for x in hits])
        except Exception:
            res['errors'].append(('corners', traceback.format_exc()))
            check('Tape Corners', False, traceback.format_exc()[-400:])
        save()
        # ---- the Tesseract: turning through the fourth dimension in a step on the beat, the orbs flashing on hits
        try:
            o = apply('NB_TESSERACT')
            inp = inputs_of(o)
            set_inputs(o, {'Kick Wrench': 0.0})                 # (the step alone: the kick wrenches it as well)

            def orbs(f):
                co, at, fc = ev_at(o, f)
                m = part_of(at) == 1
                return co[m], at['mx_glow'][1][m]
            a0, _g = orbs(FB)
            a1, _g = orbs(FB + 2)
            b0, _g = orbs(int(FB + fpb) - 3)
            b1, _g = orbs(int(FB + fpb) - 1)
            d1 = float(np.linalg.norm(a1 - a0, axis=1).mean())
            d2 = float(np.linalg.norm(b1 - b0, axis=1).mean())
            check('Tesseract: %d orbs (16 a tesseract, %d nested)' % (len(a0) // 42, inp['Nested']),
                  len(a0) == 16 * 42 * inp['Nested'])
            check('... turning through the fourth dimension in a step on the beat (%.3f m in the beat\'s first two '
                  'frames, %.3f in its last two)' % (d1, d2), d1 > 0.01 and d1 > 1.5 * d2)
            set_inputs(o, {'Kick Wrench': inp['Kick Wrench']})
            gk = float(orbs(FK)[1].mean())
            gq = float(orbs(FQ)[1].mean())
            check('... the orbs flashing on the hits (%.2f on the kick, %.2f between)' % (gk, gq), gk > 1.3 * gq)
        except Exception:
            res['errors'].append(('tesseract', traceback.format_exc()))
            check('Tesseract', False, traceback.format_exc()[-400:])
        save()
        # ---- the Fusion Core: the iris opening on the kick, the core swelling on it and breaking into holes
        try:
            o = apply('NB_FUSIONICE')                           # (v36: Fusion Core's preset dropped, its Look kept)
            ev_at(o, FQ)
            aq = areas_of(o, 0)
            ev_at(o, FK)
            ak = areas_of(o, 0)
            check('Fusion Core: the cage opening on the kick (the plates %.2f m2 between hits, %.2f on the kick)' % (
                aq, ak), ak < 0.9 * aq)

            def core(f):
                co, at, fc = ev_at(o, f)
                m = part_of(at) == 2
                c_ = co[m]
                return float(np.linalg.norm(c_ - c_.mean(0), axis=1).mean()), float(at['mx_core'][1][m][:, 1].mean())
            rq, dq = core(FQ)
            rk, dk = core(FK)
            rs, ds = core(FS)
            check('... the core swelling on the kick (%.3f m -> %.3f m)' % (rq, rk), rk > rq * 1.02)
            check('... and breaking into holes on the snare (dissolve %.2f between hits, %.2f on the snare)' % (dq, ds),
                  ds > dq + 0.05)
        except Exception:
            res['errors'].append(('fusion', traceback.format_exc()))
            check('Fusion Core', False, traceback.format_exc()[-400:])
        save()
        # ---- the Hair Tunnel: flown down, every hit racing away down it as lit tips, the disc flaring on the kick
        try:
            o = apply('CC_LIGHTTUNNEL')
            co0, at0, _f = ev_at(o, FL)
            co1, at1, _f = ev_at(o, FL + 2)
            p0 = part_of(at0)
            roots = (p0 == 0) & (at0['mx_u'][1] < 0.01)
            dy = co1[roots, 1] - co0[roots, 1]
            dy = dy[np.abs(dy) < 5.0]
            check('Hair Tunnel: flown down the tunnel (the roots %.2f m nearer in two frames)' % -float(np.median(dy)),
                  float(np.median(dy)) < -0.05)

            inp = inputs_of(o)

            def tips(f):
                co, at, fc = ev_at(o, f)
                m = (part_of(at) == 0) & (at['mx_u'][1] < 0.01)        # (the roots: where each hair's moment is read)
                return delay_corr(co[m, 1], at['mx_kick'][1][m], f, inp['Light Speed'], inp['Light From'],
                                  inp['Snare Hits'])
            t1, t2 = tips(FK + 1), tips(FK + 8)
            check('... every hit racing away down it as lit tips: each hair shows the hits of its distance / %.0f m/s '
                  'ago (correlation %.2f, %.2f)' % (inp['Light Speed'], t1, t2), t1 > 0.9 and t2 > 0.9)

            def disc(f):
                co, at, fc = ev_at(o, f)
                return float(at['mx_glow'][1][part_of(at) == 1].mean())
            dk_, dq_ = disc(FK), disc(FQ)
            check('... the disc at the end flaring on the kick (%.1f, %.1f between)' % (dk_, dq_), dk_ > 1.1 * dq_)
        except Exception:
            res['errors'].append(('hair', traceback.format_exc()))
            check('Hair Tunnel', False, traceback.format_exc()[-400:])
        save()
        # ---- the LED Cathedral: its wall's graphic, the arches lit one after another, the sparks on the kick
        try:
            o = apply('ED_G6')

            def screen(f):
                co, at, fc = ev_at(o, f)
                m = part_of(at) == 2
                return co[m], at['mx_glow'][1][m]
            c0, g0 = screen(FL)
            c4, g4 = screen(int(FL + 4 * fpb))
            l0, l4 = g0 > 0.5, g4 > 0.5
            diff = float((l0 != l4).mean())
            check('LED Cathedral: the wall showing a graphic (%.0f %% of it lit) and another a bar on (%.0f %% of the '
                  'pixels changed)' % (100 * l0.mean(), 100 * diff), 0.03 < l0.mean() < 0.8 and diff > 0.05)

            inp = inputs_of(o)

            def arches(f):
                co, at, fc = ev_at(o, f)
                m = part_of(at) == 1
                return delay_corr(co[m, 1], at['mx_kick'][1][m], f, inp['Light Speed'], inp['Light From'],
                                  inp['Snare Hits'])
            y1, y2 = arches(FK + 1), arches(FK + 8)
            check('... every hit running down the arches one after another: each arch shows the hits of its distance / '
                  '%.0f m/s ago (correlation %.2f, %.2f)' % (inp['Light Speed'], y1, y2), y1 > 0.9 and y2 > 0.9)

            def sparks(f):
                at = ev_at(o, f)[1]
                return int((part_of(at) == 4).sum())
            sk, sq = sparks(FK + 4), sparks(FQQ)
            check('... sparks flying on the kick (%d points a few frames after it, %d with no kick for a while)' % (
                sk, sq), sk > 50 and sq < 0.2 * sk)
        except Exception:
            res['errors'].append(('cathedral', traceback.format_exc()))
            check('LED Cathedral', False, traceback.format_exc()[-400:])
        save()
        # ---- the Shaft: flown up it, the lamps carrying a hit up the shaft, lighting the walls round them
        try:
            o = apply('MH_SHAFT')

            def lamps(f):
                co, at, fc = ev_at(o, f)
                m = part_of(at) == 2
                return co[m], at['mx_glow'][1][m], at['mx_kick'][1][m]
            a0, _g, _k = lamps(FL)
            a1, _g, _k = lamps(FL + 2)
            dy = a1[:, 1] - a0[:, 1]
            dy = dy[np.abs(dy) < 3.0]
            check('Shaft: flown up it (the lamps %.2f m nearer in two frames)' % -float(np.median(dy)),
                  float(np.median(dy)) < -0.02)
            inp = inputs_of(o)
            c1, g1, k1 = lamps(FK + 1)
            c2, g2, k2 = lamps(FK + 8)
            y1 = delay_corr(c1[:, 1], k1, FK + 1, inp['Light Speed'], inp['Light From'], inp['Snare Hits'])
            y2 = delay_corr(c2[:, 1], k2, FK + 8, inp['Light Speed'], inp['Light From'], inp['Snare Hits'])
            check('... every hit climbing the shaft lamp by lamp: each level\'s lamps show the hits of its height / '
                  '%.0f m/s ago (correlation %.2f, %.2f)' % (inp['Light Speed'], y1, y2), y1 > 0.9 and y2 > 0.9)
            co, at, fc = ev_at(o, FK)
            wall = part_of(at) == 0
            lit = at['mx_lamp'][1][wall]
            p10, p90 = float(np.percentile(lit, 10)), float(np.percentile(lit, 90))
            check('... the lamps lighting the rusty walls in pools round them (the light %.2f to %.2f over most of the '
                  'wall)' % (p10, p90), p90 > 0.05 and p90 > 2.0 * p10)
        except Exception:
            res['errors'].append(('shaft', traceback.format_exc()))
            check('Shaft', False, traceback.format_exc()[-400:])
        save()
        # ---- the Dungeon: walked a step a beat, the head bobbing, a hit running down the torches
        try:
            o = apply('XV_DUNGEON')

            def flames(f):
                co, at, fc = ev_at(o, f)
                m = part_of(at) == 4
                return co[m], at['mx_glow'][1][m], at['mx_kick'][1][m]
            f0 = flames(FB)[0]
            f1 = flames(FB + int(fpb * 0.5))[0]
            f2 = flames(int(FB + fpb) - 1)[0]
            d1 = float(np.median(f1[:, 1] - f0[:, 1]))
            d2 = float(np.median(f2[:, 1] - f1[:, 1]))
            check('Dungeon: walked a step a beat (%.2f m in the first half of the beat, %.2f in the second)' % (
                -d1, -d2), d1 < -0.1 and abs(d2) < 0.6 * abs(d1))
            zf = []
            for k in range(0, 5):
                co, at, fc = ev_at(o, int(FB + k * fpb / 4.0))
                zf.append(float(co[part_of(at) == 1, 2].mean()))
            check('... the head bobbing (the floor rising and falling %.3f m in a beat)' % (max(zf) - min(zf)),
                  0.01 < max(zf) - min(zf) < 0.2)
            inp = inputs_of(o)
            c1, g1, k1 = flames(FK + 1)
            c2, g2, k2 = flames(FK + 12)
            y1 = delay_corr(c1[:, 1], k1, FK + 1, inp['Light Speed'], inp['Light From'], inp['Snare Hits'])
            y2 = delay_corr(c2[:, 1], k2, FK + 12, inp['Light Speed'], inp['Light From'], inp['Snare Hits'])
            check('... every hit running down the corridor torch by torch: each torch shows the hits of its distance / '
                  '%.0f m/s ago (correlation %.2f, %.2f)' % (inp['Light Speed'], y1, y2), y1 > 0.9 and y2 > 0.9)
            co, at, fc = ev_at(o, FK)
            st = part_of(at) == 0
            lit = at['mx_lamp'][1][st]
            check('... the torches lighting the stone round them (%.0f %% of it lit)' % (
                100 * float((lit > 0.05).mean())), 0.05 < float((lit > 0.05).mean()) < 0.98)
        except Exception:
            res['errors'].append(('dungeon', traceback.format_exc()))
            check('Dungeon', False, traceback.format_exc()[-400:])
        save()
        # ---- the Hologram Globe: edges re-rolled on the beat, a scan sweeping up it, the nodes pushed by their bands
        try:
            o = apply('CGM_HOLOGLOBE')

            def net(f):
                co, at, fc = ev_at(o, f)
                return co[part_of(at) == 0]
            n0 = net(FB + 1)
            n1 = net(int(FB + fpb) - 2)
            n2 = net(int(FB + fpb) + 1)
            check('Hologram Globe: the edges re-rolled on the beat (%d points of network, %d before the next beat, %d '
                  'after it)' % (len(n0), len(n1), len(n2)), len(n0) == len(n1) and len(n2) != len(n1))
            ks2 = [i for i in bi if kick[i] > 0.5]
            fb2 = start + ks2[0] if ks2 else FB

            def scan(f):
                co, at, fc = ev_at(o, f)
                m = part_of(at) == 1
                return wmean(co[m, 2], at['mx_glow'][1][m] - np.percentile(at['mx_glow'][1][m], 50))
            s1, s2 = scan(fb2 + 1), scan(fb2 + 4)
            check('... a scan sweeping up it on a kicked beat (%.2f m -> %.2f m)' % (s1, s2), s2 > s1 + 0.2)
        except Exception:
            res['errors'].append(('globe', traceback.format_exc()))
            check('Hologram Globe', False, traceback.format_exc()[-400:])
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
                    sc.render.filepath = os.path.join(OUT, 'v35_%s.png' % key)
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
