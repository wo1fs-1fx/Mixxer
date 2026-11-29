"""Background test for v34: the round-7 changes and drops, the variants asked for, and two new Looks.

Checks the two new groups (Corona Tunnel, Radar Scope) and the five changed ones (Ring Tunnel's wander, lumps, quake and
roots; the Lightning Tree's main channel and branches; the Plasma Bridge's kick spread, beat jump, snare kick and band
reach; the Door Hall's partitions, mouldings, side doors and bulbs; the Glyph Street's corners and the floor's wave)
build clean at their versions; the registries (the Looks, the Real Eye surface, the five Visual FX chains, the six
presets dropped, the 26 new ones each in its artist's own light, 'plus' Looks); what each does with the music on a
real song; the changed presets' framing (the plasma's far pole out of the frame, the walls of sets seen at an angle
that moves); every changed and new preset on the song (no NaN, every driver simple, its Visual FX, its cost a frame).

Blender -b --factory-startup --python bl_v34.py -- <src> <analysis_dir> <out_dir> [render_pct] [what]
what: all (default) | build | looks | presets | renders. The analysis folder is copied.
Writes result.json (and v34_<KEY>.png with renders).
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
NEW_GROUPS = {'MX CoronaTunnel': 1, 'MX RadarScope': 1}
CHANGED = {'MX RingTunnel': 6, 'MX LightningTree': 2, 'MX PlasmaBridge': 2, 'MX DoorHall': 2, 'MX GlyphStreet': 3}
NEW_LOOKS = {'CORONA_TUNNEL': 'Iago Mota', 'RADAR_SCOPE': 'wo1fs'}
SURFACES = ('EYE_REAL',)
NEW_FX = ('CRT_BLUE', 'HUD_GREEN', 'HUD_AMBER', 'KALEIDO_TUBE', 'KALEIDO_SIX')
DROPPED = ('BN_RISINGHEAT', 'BN_SIDEWAYS', 'IM_BLASTERRED', 'IM_PLASMAEMBER', 'MF_BROADCAST', 'MTR_STORMTREE')
CHANGED_PRESETS = ['DK_BONETUNNEL', 'DK_ISOCITY', 'DK_ISORINGS', 'IM_PLASMA', 'MTR_LIGHTNING', 'WF_CCTV', 'WF_DOORHALL',
                   'WF_FOUNDTAPE', 'WF_REDCUT', 'WF_SCOPEWALL', 'WF_TVWALL']
ADDED = ['BN_MELTHUD', 'BN_MELTSCOPE', 'BN_DOMESRADAR', 'BN_SPHEREHUD', 'DK_KALEIDOHEX',
         'IM_CORONATUNNEL', 'IM_CORONAWARP', 'IM_CORONASPIRAL', 'IM_BLASTERHUD',
         'IM_KALEIDO', 'MF_CLASHHEX', 'MF_CLASHHUD', 'MTR_KALEIDO', 'WF_EYEREAL', 'WF_EYEBLUE',
         'WF_EYEBLOOD', 'WF_GLYPHCORNERS', 'WF_RADAR', 'WF_MIXRINGS', 'WF_MIXHEX', 'WF_MIXLATTICE']
# (v35, round 8: BN_KALEIDO, IM_CORONASMOKE, IM_BLASTERAMBER, WF_RADARAMBER dropped, MF_CLASHGREEBLE made Impact
# Lattice: bl_v35)
N_PRESETS = 498                 # (v51: Tile Turn dropped, 8 more Modular patches and 4 remixes; v50: Clockwork and Strandbeest dropped, the 11 Modular presets; v49: five more Song Machines and two beat Harmonographs; v48: Pipe Dream and Speaker Wall dropped, 5 more Song Machines; v47: Chladni Plate, Tesla Coil and Hit Galaxy dropped, 4 more Song Machines and 4 variants; v46: Voice Brush and Step City Corners dropped, 4 more Song Machines and 6 variants; v45: Tempo Orrery dropped, 5 more Song Machines and 4 variants; v44: the 2 Fusion Blends, the 5 Song Machines; v43: 3 Fusion Mixes dropped, the 10 Fusion Blends; v42: the 13 Fusion Mixes; v41: the 30 Fusions; v40: 4 dropped, 5 combos and 6 simulations; v39: the 85 FX Playlist presets; v38: 28 more, 4 dropped; v37: 34 more, 7 dropped; v35: 19 more, 5 dropped; v36: 34 more, 1 dropped; v52: twelve more; v53: twelve more; v54: twelve more)


def log(*a):
    print('MXV34', *a, flush=True)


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


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, defaults, kinds, vfx, vfxpresets
    from mixxer.viz import groups, layers, rigs, surfaces
    from mixxer.viz import looks_v34  # noqa: F401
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
    secs = info.get('sections', [])
    drop = next((s for s in secs if s.get('drop_start') or s.get('label') == 'Drop'), secs[len(secs) // 2])
    i0 = int((drop['start'] + 2.0) * fps)
    FL = start + i0 + int(np.argmax(kick[i0:i0 + 5 * fps]))                     # on a kick in the first drop
    i1 = FL - start
    FQ = start + i1 - 12 + int(np.argmin(kick[i1 - 12:i1 - 2]))                 # between hits just before it
    ks = [i for i in range(i0, i0 + 30 * fps) if kick[i] > 0.6 and kick[i + 1:i + 14].max() < 0.4 * kick[i]]
    FK = start + (ks[0] if ks else i1)                                          # a lone kick
    log('song', info.get('name'), 'loud', FL, 'quiet', FQ, 'lone kick', FK, 'fps', fps)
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
    check('the v34 groups at their versions or later (%s; v35 changed some: bl_v35)' % ', '.join(
        '%s %s' % (n[3:], v) for n, v in want.items()),
          all((vers[n] or 0) >= v for n, v in want.items()) and
          all(bpy.data.node_groups[n].get('mx_version') == vers[n] for n in vers if bpy.data.node_groups.get(n)),
          vers)
    save()
    if WHAT == 'build':
        raise SystemExit

    # ================================================================== registries
    lg = dict(layers.LOOK_GROUPS)
    check('the new Looks, each in its artist\'s section with its icon, kind and camera band (%s)' % ', '.join(
        NEW_LOOKS),
          all(k in looks_v34.NEW and k in layers.LOOKS and k in layers.CAM_BAND and layers.LOOKS[k][2] in icons and
              k in lg.get(a, []) and k in kinds.LOOK_KIND for k, a in NEW_LOOKS.items()),
          [k for k, a in NEW_LOOKS.items() if k not in lg.get(a, [])])
    skinds = [k for k, _l, _d in surfaces.KINDS]
    check('the Real Eye surface on the Surface menu', all(k in skinds and k in surfaces.BUILDERS for k in SURFACES))
    knob_kinds = {}
    for k in skinds:
        try:
            m = surfaces.make(k, 'MX_T34_' + k, 'STEEL')
        except Exception:
            continue
        for n in m.node_tree.nodes:
            if n.name.startswith('MX ') and n.bl_idname in ('ShaderNodeValue', 'ShaderNodeRGB'):
                knob_kinds.setdefault(n.name, set()).add(n.bl_idname)
        bpy.data.materials.remove(m)
    both = sorted(k for k, v in knob_kinds.items() if len(v) > 1)
    check('every surface knob one kind on every surface (a number or a colour, never both)', not both, both)
    fx_types = set(vfx.ORDER)
    check('the five new Visual FX chains (%s), every effect in them known' % ', '.join(
        vfxpresets.PRESETS[k][0] for k in NEW_FX if k in vfxpresets.PRESETS),
        all(k in vfxpresets.PRESETS and k in vfxpresets.ORDER and
            all(e in fx_types for e, _p in vfxpresets.PRESETS[k][2]) for k in NEW_FX))
    P = defaults.PRESETS
    check('the six presets dropped in round 7 are gone (%s)' % ', '.join(DROPPED), not any(k in P for k in DROPPED))
    wrong = []
    for k in ADDED + CHANGED_PRESETS:
        r = P[k][4].get('rig')
        rk = r if isinstance(r, str) else r[0]
        if rigs.RIGS[rk][1] != P[k][1]:
            wrong.append((k, rk))
    check('the %d new presets are there, icons valid, each (and every changed one) in its artist\'s own light' % len(
        ADDED), all(k in P for k in ADDED) and all(P[k][2] in icons for k in ADDED) and not wrong, wrong)
    plus = {k: P[k][4].get('plus') for k in P if P[k][4].get('plus')}
    check('the clash presets\' extra Looks are Looks (%s)' % ', '.join(plus),
          plus and all(x in layers.LOOKS for v in plus.values() for x in v))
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
    check('%d presets (v34: %d new, %d dropped; v35: bl_v35)' % (len(P), len(ADDED), len(DROPPED)),
          len(P) == N_PRESETS, len(P))
    save()

    def vec(at, name):
        a = at.get(name)
        return None if a is None else np.asarray(a[1])

    def apply(key):
        defaults.apply(key, sc)
        return first_layer()
    if WHAT in ('all', 'looks'):
        # ---- the Bone Tunnel: a burrow that wanders at random, lumpy walls, roots, no rings, shaken on the kick
        try:
            o = apply('DK_BONETUNNEL')
            inp = inputs_of(o)
            co, at, fc = ev_at(o, FL)
            part = at['mx_part'][1]
            sl = np.round(part) == 1
            R0 = inp['Radius'] * 1.04 + inp['Thickness'] * 3.0
            ys = co[sl, 1]
            bins = np.linspace(ys.min(), ys.max(), 30)
            cen, rad = [], []
            for a_, b_ in zip(bins[:-1], bins[1:]):
                m = sl.copy()
                m[sl] = (ys >= a_) & (ys < b_)
                if m.sum() > 20:
                    p_ = co[m]
                    c_ = p_.mean(0)
                    cen.append(c_)
                    rad.append(float(np.std(np.linalg.norm(p_[:, [0, 2]] - c_[[0, 2]], axis=1))))
            cen = np.array(cen)
            off = np.linalg.norm(cen[:, [0, 2]] - cen[0, [0, 2]], axis=1)
            check('Bone Tunnel: the burrow wanders (its middle %.2f m off the line at the far end, %.2f m near you)' % (
                float(off[-5:].max()), float(off[:3].max())), off[-5:].max() > 1.0 and off[:3].max() < 0.6)
            check('... its walls lumpy (the radius round each ring varies by %.2f m, a pipe 0)' % float(np.median(rad)),
                  float(np.median(rad)) > 0.04 * R0)
            co2 = ev_at(o, FL + 48)[0]
            sl2 = np.round(ev(o)[1]['mx_part'][1]) == 1
            c2 = co2[sl2]
            far1 = co[sl][co[sl][:, 1] > ys.max() - 4].mean(0)
            far2 = c2[c2[:, 1] > c2[:, 1].max() - 4].mean(0)
            check('... the bends change as you fly through them (the far end moves %.2f m in two seconds)' % float(
                np.linalg.norm(far2[[0, 2]] - far1[[0, 2]])), np.linalg.norm(far2[[0, 2]] - far1[[0, 2]]) > 0.5)
            roots = co[np.round(part) == 3]
            check('... roots hanging from the roof (%d points, their tips %.2f m above the floor)' % (
                len(roots), float(np.percentile(roots[:, 2], 10) - co[sl][:, 2].min()) if len(roots) else 0),
                len(roots) > 100)
            check('... no rings of light (only the earth, the bones and the roots)', not (np.round(part) == 0).any())
            res['values']['bone'] = {'off': off.tolist(), 'rad': rad}
        except Exception:
            res['errors'].append(('bone', traceback.format_exc()))
            check('Bone Tunnel', False, traceback.format_exc()[-400:])
        save()
        # ---- the Lightning Tree: one main channel to the ground, branches and twigs off it, tips at every height
        try:
            o = apply('MTR_LIGHTNING')
            set_inputs(o, {'Bolts': True})        # (v37: Lightning in the Clouds has its bolts off)
            inp = inputs_of(o)
            gen_ok, broom, ret = [], [], []
            for f in range(FL, FL + 4 * fps, 7):
                co, at, fc = ev_at(o, f)
                gen = np.round(at['mx_gen'][1]) if 'mx_gen' in at else None
                if gen is None:
                    break
                z = co[:, 2]
                if (gen == 0).any():
                    gen_ok.append(((gen == 1).sum() > 0, float(z[gen == 0].min()), float(np.ptp(z[gen == 0])),
                                   float(np.ptp(z[gen == 1])) if (gen == 1).any() else 0.0))
                tips = z[gen > 0]
                if len(tips) > 50:
                    lo = np.percentile(z[gen == 0], 2) if (gen == 0).any() else tips.min()
                    broom.append(float((tips < lo + 0.12 * inp['Height']).mean()))
            full = [g_ for g_ in gen_ok if g_[2] > 0.8 * inp['Height']]
            check('Lightning Tree: a main channel from the sky to the ground with branches off it (%d of %d frames '
                  'fully grown, lowest point %.2f m)' % (len(full), len(gen_ok),
                                                          min((g_[1] for g_ in full), default=9)),
                  full and all(g_[0] for g_ in full) and min(g_[1] for g_ in full) < 0.3)
            check('... the branches shorter than the channel and ending at every height - no broom at the bottom '
                  '(%.0f%% of the branch points in its lowest eighth)' % (100 * float(np.median(broom or [1]))),
                  broom and float(np.median(broom)) < 0.25)
            gl = []
            for f in range(FL, FL + 3 * fps):
                co, at, fc = ev_at(o, f)
                g0 = at['mx_gen'][1] < 0.5
                tr = np.round(at['mx_tree'][1])
                for t_ in np.unique(tr[g0]):            # (each bolt on its own: they strike at their own moments)
                    m = g0 & (tr == t_)
                    gl.append((f, float(np.ptp(co[m, 2])), float(np.percentile(at['mx_glow'][1][m], 90))))
            grow = [x for x in gl if x[1] < 0.6 * inp['Height']]
            land = [x for x in gl if x[1] > 0.95 * inp['Height']]
            check('... the channel flashing as it lands (glow %.2f while it steps down, %.2f as it touches the '
                  'ground)' % (max((x[2] for x in grow), default=0), max((x[2] for x in land), default=0)),
                  grow and land and max(x[2] for x in land) > 1.3 * max(x[2] for x in grow))
        except Exception:
            res['errors'].append(('lightning', traceback.format_exc()))
            check('Lightning Tree', False, traceback.format_exc()[-400:])
        save()
        # ---- the Plasma Bridge: one pole out of the frame; bursting open on the kick, snapping on the beat
        try:
            o = apply('IM_PLASMA')
            inp = inputs_of(o)
            co, at, fc = ev_at(o, FL)
            part = at['mx_part'][1]
            cam = bpy.data.objects['CAM_Mixxer']
            mw = o.matrix_world
            from mathutils import Vector
            poles = co[np.round(part) == 1]
            px = np.median(poles[:, 0])
            ends = [poles[poles[:, 0] < px].mean(0), poles[poles[:, 0] >= px].mean(0)]
            ndc = [world_to_camera_view(sc, cam, mw @ Vector(e.tolist())) for e in ends]
            inside = [0.0 <= v.x <= 1.0 and 0.0 <= v.y <= 1.0 and v.z > 0 for v in ndc]
            check('Plasma: seen from under one end - one pole in the frame, the other out of it (%s)' % [
                (round(v.x, 2), round(v.y, 2)) for v in ndc], sum(inside) == 1)

            def width(f):
                co, at, fc = ev_at(o, f)
                m = (np.round(at['mx_part'][1]) == 0) & (np.abs(at['mx_u'][1] - 0.5) < 0.1)
                p_ = co[m]
                return float(np.std(p_[:, 1]) + np.std(p_[:, 2])), p_
            wk, wq = width(FK)[0], width(FQ)[0]
            check('... the bundle bursting open on the kick (spread %.3f m, %.3f m between the hits)' % (wk, wq),
                  wk > 1.15 * wq)
            bt = [i for i in range(i0, i0 + 20 * fps) if np.floor(beat[i]) != np.floor(beat[i - 1])]
            acr, wit = [], []
            for b_i in bt[1:5]:
                b0 = start + b_i
                a_, b_, c_, d_ = (width(b0 + d)[1] for d in (-5, -3, -1, 1))
                n = min(len(a_), len(b_), len(c_), len(d_))
                wit.append(float(np.abs(b_[:n] - a_[:n]).mean()))
                acr.append(float(np.abs(d_[:n] - c_[:n]).mean()))
            within, across = float(np.median(wit)), float(np.median(acr))
            check('... the writhe snapping to a new shape on the beat (it moves %.3f m in two frames across the '
                  'beat, %.3f m in two frames before it)' % (across, within), across > 1.5 * within)
        except Exception:
            res['errors'].append(('plasma', traceback.format_exc()))
            check('Plasma', False, traceback.format_exc()[-400:])
        save()
        # ---- the Door Hall: partitions and mouldings, no glowing strips, bulbs carrying the hits, side doors
        try:
            o = apply('WF_DOORHALL')
            inp = inputs_of(o)
            co, at, fc = ev_at(o, FL)
            part = np.round(at['mx_part'][1])
            glow = at['mx_glow'][1]
            lit = set(np.unique(part[glow > 1e-4]).astype(int).tolist())
            check('Door Hall: nothing glows but the bulbs and the doorway at the end (lit parts %s)' % sorted(lit),
                  lit <= {2, 3})
            n_m, n_l, n_p = int((part == 0).sum()), int((part == 6).sum()), int((part == 7).sum())
            check('... the doorways moulded, side doors, papers on the tiles (%d moulding, %d door leaf, %d paper '
                  'points)' % (n_m, n_l, n_p), n_m > 1000 and n_l > 0 and n_p > 0)

            def bulb_wave(f):
                co, at, fc = ev_at(o, f)
                part = np.round(at['mx_part'][1])
                b = part == 2
                h, y = at['mx_kick'][1][b], co[b, 1]
                w = np.maximum(h - 0.5 * h.max(), 0.0)
                return float((w * y).sum() / max(w.sum(), 1e-6)), float(h.max())
            w1, w2 = bulb_wave(FK + 2), bulb_wave(FK + 10)
            check('... a hit\'s light racing away down the bulbs (%.1f m -> %.1f m)' % (w1[0], w2[0]),
                  w1[1] > 0.2 and w2[0] > w1[0] + 2.0)
            lights = [ob for ob in bpy.data.objects if ob.type == 'LIGHT' and ob.name.startswith('MX_Rig_Bolt')]
            check('... the light washing in from the left and the right on the hits (%d lights riding with the '
                  'camera, at rest dark)' % len(lights), len(lights) == 2 and all(
                      ob.get('rest', 1.0) == 0.0 and ob.parent is not None for ob in lights))
            o = apply('WF_CCTV')
            co, at, fc = ev_at(o, FL)
            part = np.round(at['mx_part'][1])
            fig = co[(part == 4) & (np.abs(co[:, 0]) < 0.4) & (co[:, 2] > 0.3) & (co[:, 2] < 2.2)]
            dg = at['mx_glow'][1][part == 3]
            check('Surveillance: no figure at the end of the hall, the doorway dark (%d figure points, door glow '
                  '%.2f)' % (len(fig), float(dg.max()) if len(dg) else 0.0),
                  len(fig) == 0 and (not len(dg) or float(dg.max()) < 1e-4))
        except Exception:
            res['errors'].append(('doorhall', traceback.format_exc()))
            check('Door Hall', False, traceback.format_exc()[-400:])
        save()
        # ---- the Glyph Street round the corners: the street turning on the beat, the floor's wave
        try:
            o = apply('WF_GLYPHCORNERS')
            inp = inputs_of(o)
            spans = []
            for f in range(FL, FL + 4 * fps, 6):
                co, at, fc = ev_at(o, f)
                spans.append(float(np.ptp(co[:, 0])))
            check('Glyph Corners: the street turning round the corners (it spans up to %.1f m across; straight, '
                  '%.1f)' % (max(spans), inp['Width'] + 2 * inp['Depth Jitter'] + 2.0),
                  max(spans) > 2.0 * (inp['Width'] + 2 * inp['Depth Jitter'] + 2.0))
            # (v34 v3: the walls bend with the street - flat end to end, they cut across the corner a metre from the
            # lens: the camera looking down the street, nothing straight ahead nearer than 3 m, frame after frame)
            from mathutils import Vector
            near_hit = []
            for f in range(FL, FL + 4 * fps, 4):
                sc.frame_set(f)
                o.update_tag()
                dg = bpy.context.evaluated_depsgraph_get()
                cm = sc.camera.matrix_world
                ahead = (cm.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()
                hit, loc, _n, _i, _ob, _m = sc.ray_cast(dg, cm.translation, ahead)
                near_hit.append((loc - cm.translation).length if hit else 1e9)
            check('... the view down it never blocked: nothing straight ahead nearer than %.1f m through the corners'
                  % min(near_hit), min(near_hit) > 3.0)
            o2 = apply('WF_GLYPHSTREET')
            co, at, fc = ev_at(o2, FL)
            check('... and straight without them (it spans %.1f m)' % float(np.ptp(co[:, 0])),
                  float(np.ptp(co[:, 0])) < 2.0 * (inputs_of(o2)['Width'] + 2 * inputs_of(o2)['Depth Jitter'] + 2.0))
        except Exception:
            res['errors'].append(('glyphcorners', traceback.format_exc()))
            check('Glyph Corners', False, traceback.format_exc()[-400:])
        save()
        # ---- the Corona Tunnel: wisps in and out of the rings, a hit's shell racing away, flown toward you
        try:
            o = apply('IM_CORONATUNNEL')
            inp = inputs_of(o)
            co, at, fc = ev_at(o, FL)
            r = np.linalg.norm(co[:, [0, 2]], axis=1)
            R = inp['Radius']
            check('Corona Tunnel: wisps flying in to the middle and out to the walls (%.0f%% inside the rings, %.0f%% '
                  'outside)' % (100 * float((r < 0.9 * R).mean()), 100 * float((r > 1.1 * R).mean())),
                  (r < 0.9 * R).mean() > 0.1 and (r > 1.1 * R).mean() > 0.1)

            def shell(f):
                co, at, fc = ev_at(o, f)
                h, y, a = at['mx_kick'][1], co[:, 1], at['mx_age'][1]
                # (the wisps just born (under an eighth of their life): they show their ring's moment now - the older
                # ones keep the hits they were born with, so the whole cloud's centre swung with the tuning)
                young = a < 0.12
                h, y = h[young], y[young]
                w = np.maximum(h - 0.6 * h.max(), 0.0)
                return float((w * y).sum() / max(w.sum(), 1e-6)), float(h.max())
            s1, s2 = shell(FK + 2), shell(FK + 10)
            check('... a hit\'s shell racing away down the tunnel (%.1f m -> %.1f m)' % (s1[0], s2[0]),
                  s1[1] > 0.2 and s2[0] > s1[0] + 2.0)
        except Exception:
            res['errors'].append(('corona', traceback.format_exc()))
            check('Corona Tunnel', False, traceback.format_exc()[-400:])
        save()
        # ---- the Radar Scope: the sweep turning once a bar, the blips fading after it, a kick's ping racing out
        try:
            o = apply('WF_RADAR')
            inp = inputs_of(o)

            def sweep(f):
                co, at, fc = ev_at(o, f)
                m = (at['mx_val'][1] > 0.55) & (at['mx_val'][1] < 0.65) & (np.linalg.norm(co[:, [0, 2]], axis=1) >
                                                                          0.8 * inp['Radius'])
                g_ = at['mx_glow'][1][m]
                p_ = co[m][g_ > 0.9 * g_.max()]
                return float(np.arctan2(p_[:, 2].mean(), p_[:, 0].mean()))
            fa, fb = FL, FL + 6
            da = (sweep(fa) - sweep(fb)) % (2 * np.pi)
            bars = float(bar[fb - start] - bar[fa - start])
            check('Radar: the sweep turning clockwise once a bar (%.1f degrees in 6 frames, %.3f of a bar)' % (
                np.degrees(da), bars), abs(da - bars * 2 * np.pi * inp['Sweeps per Bar']) < 0.1 + 0.2 * da)

            def ping(f):
                co, at, fc = ev_at(o, f)
                r_ = np.linalg.norm(co[:, [0, 2]], axis=1)
                h = at['mx_kick'][1]
                m = r_ < inp['Radius'] * 1.01
                w = np.maximum(h[m] - 0.5 * h[m].max(), 0.0)
                return float((w * r_[m]).sum() / max(w.sum(), 1e-6)), float(h[m].max())
            p1, p2 = ping(FK + 1), ping(FK + 6)
            check('... a kick\'s ping racing out from the middle (%.2f m -> %.2f m)' % (p1[0], p2[0]),
                  p1[1] > 0.2 and p2[0] > p1[0] + 0.3)
        except Exception:
            res['errors'].append(('radar', traceback.format_exc()))
            check('Radar', False, traceback.format_exc()[-400:])
        save()
        # ---- the walls of sets seen at an angle that moves (round 7: "some camera movement to induce perspective")
        try:
            apply('WF_TVWALL')
            cam = bpy.data.objects['CAM_Mixxer']
            pos = []
            for f in (FL, FL + 4 * fps, FL + 8 * fps):
                sc.frame_set(f)
                pos.append(np.array(cam.matrix_world.translation))
            mv = max(float(np.linalg.norm(pos[i] - pos[0])) for i in (1, 2))
            check('TV Wall: the camera moving across the wall (%.2f m over eight seconds)' % mv, mv > 1.0)
        except Exception:
            res['errors'].append(('tvwall', traceback.format_exc()))
            check('TV Wall camera', False, traceback.format_exc()[-400:])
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
                    sc.render.filepath = os.path.join(OUT, 'v34_%s.png' % key)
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
