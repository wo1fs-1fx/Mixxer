"""Background test for v33's second wave: more of wo1fs' places and themes, more of Iago Mota, Bad Normals, MTR
Animation and TheMathewFlames, each with the music bound to the effect.

Checks the five new groups build with every link valid (Blaster, Glyph Street, TV Wall, Pixel Sort, Fibre Eye); the
registries (the new Looks in their artists' sections with icons, kinds and camera bands, the four new surfaces, the eight
new Visual FX chains, the 19 new presets each in its artist's own light, 144 in all); what each Look does with the music,
measured on a real song (a kick's bolt flying down the beam and the muzzle's rings, the glyph columns lit to their bands
and the hits racing away down the street, each set's power its band and a few bursting on a kick, the scopes tracing
the waveform, the streaks longer when their bands are loud, the pupil opening on the kick and the hits' ring running
out through the iris, the eye looking round on the beat); every new preset on the song (no NaN, every driver simple,
its Visual FX, its cost a frame).

Blender -b --factory-startup --python bl_v33b.py -- <src> <analysis_dir> <out_dir> [render_pct] [what]
what: all (default) | build | looks | presets | renders. The analysis folder is copied.
Writes result.json (and v33b_<KEY>.png with renders).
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
NEW_GROUPS = {'MX Blaster': 1, 'MX GlyphStreet': 1, 'MX TVWall': 1, 'MX PixelSort': 1, 'MX FibreEye': 1}
NEW_LOOKS = {'ENERGY_BLASTER': 'Iago Mota', 'GLYPH_STREET': 'wo1fs', 'TV_WALL': 'wo1fs', 'PIXEL_SORT': 'Bad Normals',
             'FIBRE_EYE': 'MTR Animation'}
SURFACES = ('GLYPHS', 'TVSET', 'SORT', 'EYE')
NEW_FX = ('WOLFS_TAPE', 'WOLFS_CCTV', 'WOLFS_TERMINAL', 'WOLFS_RUST', 'WOLFS_BLOOD', 'WOLFS_MIX', 'MF_REDROOM',
          'MF_BROADCAST')
ADDED = ['IM_BLASTERGOLD', 'IM_BLASTERBLUE', 'IM_BLASTERRED', 'BN_MELTDOWN', 'BN_RISINGHEAT', 'BN_SIDEWAYS',
         'MTR_FIBREEYE', 'MTR_EMBEREYE', 'MF_REDROOM', 'MF_BROADCAST', 'WF_GLYPHSTREET', 'WF_GLYPHCANYON',
         'WF_TVWALL', 'WF_SCOPEWALL', 'WF_FOUNDTAPE', 'WF_CCTV', 'WF_VISUALMIX', 'WF_EYE', 'WF_BLOODSORT']
N_PRESETS = 498                 # (v51: Tile Turn dropped, 8 more Modular patches and 4 remixes; v50: Clockwork and Strandbeest dropped, the 11 Modular presets; v49: five more Song Machines and two beat Harmonographs; v48: Pipe Dream and Speaker Wall dropped, 5 more Song Machines; v47: Chladni Plate, Tesla Coil and Hit Galaxy dropped, 4 more Song Machines and 4 variants; v46: Voice Brush and Step City Corners dropped, 4 more Song Machines and 6 variants; v45: Tempo Orrery dropped, 5 more Song Machines and 4 variants; v44: the 2 Fusion Blends, the 5 Song Machines; v43: 3 Fusion Mixes dropped, the 10 Fusion Blends; v42: the 13 Fusion Mixes; v41: the 30 Fusions; v40: 4 dropped, 5 combos and 6 simulations; v39: the 85 FX Playlist presets; v38: 28 more, 4 dropped; v37: 34 more, 7 dropped; v34: 26 more, 6 dropped - four of them this wave's: bl_v34; v35: 19 more, 5 dropped;
                                # v36: 34 more, 1 dropped)
DROPPED34 = ('BN_RISINGHEAT', 'BN_SIDEWAYS', 'IM_BLASTERRED', 'IM_PLASMAEMBER', 'MF_BROADCAST', 'MTR_STORMTREE')
ADDED = [k for k in ADDED if k not in DROPPED34]


def log(*a):
    print('MXV33B', *a, flush=True)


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
    from mixxer.viz import looks_v33, looks_v33b  # noqa: F401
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
    kick, snare, beat = chan('ch_kick'), chan('ch_snare'), chan('ch_beat')
    secs = info.get('sections', [])
    drop = next((s for s in secs if s.get('drop_start') or s.get('label') == 'Drop'), secs[len(secs) // 2])
    i0 = int((drop['start'] + 2.0) * fps)
    FL = start + i0 + int(np.argmax(kick[i0:i0 + 5 * fps]))                     # on a kick in the first drop
    i1 = FL - start
    FQ = start + i1 - 12 + int(np.argmin(kick[i1 - 12:i1 - 2]))                 # between hits just before it
    log('song', info.get('name'), 'loud', FL, 'quiet', FQ, 'fps', fps)
    icons = set(bpy.types.UILayout.bl_rna.functions['label'].parameters['icon'].enum_items.keys())

    # ================================================================== the groups build clean
    for name in list(NEW_GROUPS):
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
    vers = {n: getattr(groups.BUILDERS.get(n), 'version', None) for n in NEW_GROUPS}
    check('the wave-2 groups at their versions or later (%s; v34: Glyph Street 3)' % ', '.join(
        '%s %s' % (n[3:], v) for n, v in NEW_GROUPS.items()),
          all((vers[n] or 0) >= v for n, v in NEW_GROUPS.items()) and
          all(bpy.data.node_groups[n].get('mx_version') == vers[n] for n in vers if bpy.data.node_groups.get(n)),
          vers)
    save()
    if WHAT == 'build':
        raise SystemExit

    # ================================================================== registries
    lg = dict(layers.LOOK_GROUPS)
    check('the new Looks, each in its artist\'s section with its icon, kind and camera band (%s)' % ', '.join(NEW_LOOKS),
          all(k in looks_v33.NEW and k in layers.LOOKS and k in layers.CAM_BAND and layers.LOOKS[k][2] in icons and
              k in lg.get(a, []) and k in kinds.LOOK_KIND for k, a in NEW_LOOKS.items()),
          [k for k, a in NEW_LOOKS.items() if k not in lg.get(a, [])])
    skinds = [k for k, _l, _d in surfaces.KINDS]
    check('the new surfaces on the Surface menu (Glyph Walls, TV Sets, Pixel Sort, Fibre Eye)',
          all(k in skinds and k in surfaces.BUILDERS for k in SURFACES))
    knob_kinds = {}
    for k in skinds:
        try:
            m = surfaces.make(k, 'MX_T33B_' + k, 'STEEL')
        except Exception:
            continue
        for n in m.node_tree.nodes:
            if n.name.startswith('MX ') and n.bl_idname in ('ShaderNodeValue', 'ShaderNodeRGB'):
                knob_kinds.setdefault(n.name, set()).add(n.bl_idname)
        bpy.data.materials.remove(m)
    both = sorted(k for k, v in knob_kinds.items() if len(v) > 1)
    check('every surface knob one kind on every surface (a number or a colour, never both)', not both, both)
    fx_types = set(vfx.ORDER)
    check('the eight new Visual FX chains (%s), every effect in them known' % ', '.join(
        vfxpresets.PRESETS[k][0] for k in NEW_FX if k in vfxpresets.PRESETS),
        all(k in vfxpresets.PRESETS and k in vfxpresets.ORDER and
            all(e in fx_types for e, _p in vfxpresets.PRESETS[k][2]) for k in NEW_FX))
    P = defaults.PRESETS
    wrong = []
    for k in ADDED:
        r = P[k][4].get('rig')
        rk = r if isinstance(r, str) else r[0]
        if rigs.RIGS[rk][1] != P[k][1]:
            wrong.append((k, rk))
    check('the %d new presets are there, icons valid, each in its artist\'s own light' % len(ADDED),
          all(k in P for k in ADDED) and all(P[k][2] in icons for k in ADDED) and not wrong, wrong)
    ids = [k for k, _l, _d in kinds.KINDS]
    pk = {k: kinds.preset_kind(k) for k in P}
    listed = list(dict.fromkeys(k for _t, ks in layers.LOOK_GROUPS for k in ks if k in layers.LOOKS))
    lk = {k: kinds.look_kind(k) for k in listed}
    check('every preset (%d) and listed Look (%d) is of a kind; the kinds\' groups hold them all once' % (
        len(pk), len(lk)), all(v in ids for v in pk.values()) and all(v in ids for v in lk.values()) and
        sum(len(ks) for _l, ks in kinds.preset_groups()) == len(P) and
        sum(len(ks) for _l, ks in kinds.look_groups()) == len(listed))
    check('%d presets (%d new in the second wave, still there; v34: bl_v34)' % (len(P), len(ADDED)),
          len(P) == N_PRESETS, len(P))
    save()

    # ================================================================== the new Looks on the song
    def vec(at, name):
        a = at.get(name)
        return None if a is None else np.asarray(a[1])
    FQ2 = FQ
    if WHAT in ('all', 'looks'):
        # ---- the Energy Blaster: a kick fires a bolt that flies down the beam, rings round the muzzle
        try:
            defaults.apply('IM_BLASTERGOLD', sc)
            o = first_layer()
            inp = inputs_of(o)
            ks = [i for i in range(i0, i0 + 20 * fps) if kick[i] > 0.6 and kick[i + 1:i + 12].max() < 0.4 * kick[i]]
            fk = start + (ks[0] if ks else i1)

            def bolt_at(f, near=None):
                co, at, fc = ev_at(o, f)
                part, h = at['mx_part'][1], at['mx_kick'][1]
                b = part < 0.5
                x, hh = co[b, 0], h[b]
                if near is not None:                    # (the muzzle's end: a bolt leaving it)
                    m = x < x.min() + near
                    x, hh = x[m], hh[m]
                w = np.maximum(hh - 0.5 * hh.max(), 0.0)
                rg = at['mx_glow'][1][(part > 1.5) & (part < 2.5)]
                return float((w * x).sum() / max(w.sum(), 1e-6)), float(hh.max()), float(rg.max()) if len(rg) else 0.0
            b1, h1, r1 = bolt_at(fk + 2)
            b2, h2, r2 = bolt_at(fk + 6)
            want = inp['Light Speed'] * 4.0 / fps
            res['values']['blaster'] = {'x2': b1, 'x6': b2, 'want': want, 'hit': (h1, h2), 'rings': (r1, r2)}
            check('Energy Blaster: a kick\'s bolt flies down the beam (%.2f m in 4 frames, the light speed says %.2f), '
                  'the rings at the muzzle lit by it (%.2f)' % (b2 - b1, want, r1),
                  abs((b2 - b1) - want) < 0.35 * want and h1 > 0.3 and r1 > 0.2)
            q, k_ = bolt_at(FQ2, 0.6), bolt_at(fk, 0.6)
            check('... a bolt leaving the muzzle on the kick, none between the hits (%.2f vs %.2f)' % (k_[1], q[1]),
                  q[1] < 0.5 * k_[1])
        except Exception:
            res['errors'].append(('blaster', traceback.format_exc()))
            check('Energy Blaster', False, traceback.format_exc()[-400:])
        save()
        # ---- the Glyph Street: columns lit to their bands, flown toward you, the hits racing away down the street
        try:
            defaults.apply('WF_GLYPHSTREET', sc)
            o = first_layer()
            inp = inputs_of(o)

            def street(f):
                co, at, fc = ev_at(o, f)
                ga = vec(at, 'mx_gla')
                gd = vec(at, 'mx_gld')
                return co, ga, gd, fc
            co, ga, gd, fc = street(FL)
            lit = ga[:, 0]
            colpts = gd is not None
            check('Glyph Street: every column lit to its own band (lit heights %.2f..%.2f, %d levels)' % (
                float(lit.min()), float(lit.max()), len(np.unique(np.round(lit, 2)))),
                float(lit.max() - lit.min()) > 0.3 and len(np.unique(np.round(lit, 2))) > 10 and colpts)
            co2 = street(FL + 6)[0]
            fwd = float(np.median(co2[:, 1] - co[:, 1])) if co2.shape == co.shape else 0.0
            check('... the street flown down (the columns come %.2f m toward you in 6 frames)' % -fwd, fwd < -0.05)
            ks = [i for i in range(i0, i0 + 20 * fps) if kick[i] > 0.6 and kick[i + 1:i + 14].max() < 0.4 * kick[i]]
            fk = start + (ks[0] if ks else i1)

            def wave(f):                                # (the nearest wave: the street holds a few kicks' worth)
                co, ga, gd, fc = street(f)
                m = (co[:, 1] > inp['Light From'] - 1.0) & (co[:, 1] < inp['Light From'] + 24.0)
                h, y = ga[m, 1], co[m, 1]
                w = np.maximum(h - 0.6 * h.max(), 0.0)
                return float((w * y).sum() / max(w.sum(), 1e-6)), float(h.max())
            w1, w2 = wave(fk + 2), wave(fk + 8)
            want = inp['Light Speed'] * 6.0 / fps
            res['values']['glyph wave'] = (w1, w2, want)
            check('... a hit\'s light racing away down the walls (%.1f m in 6 frames, its speed says about %.1f m '
                  'less the flight)' % (w2[0] - w1[0], want), w1[1] > 0.3 and (w2[0] - w1[0]) > 0.5 * want)
            face = gd[:, 1] if gd is not None and len(gd) == len(fc) else None
            check('... glyphs only on the columns\' faces to the street (%d faces of %d)' % (
                int((face > 0.5).sum()) if face is not None else -1, len(fc)),
                face is not None and 0.05 < float((face > 0.5).mean()) < 0.6)   # (v34: the walls in rows)
        except Exception:
            res['errors'].append(('glyphs', traceback.format_exc()))
            check('Glyph Street', False, traceback.format_exc()[-400:])
        save()
        # ---- the TV Wall: each set's power its band, a few bursting on a kick, the scopes tracing the waveform
        try:
            defaults.apply('WF_TVWALL', sc)
            o = first_layer()
            inp = inputs_of(o)
            co, at, fc = ev_at(o, FL)
            tva, tvb = vec(at, 'mx_tva'), vec(at, 'mx_tvb')
            part = tvb[:, 2]
            scr = np.round(part) == 0
            sid = np.round(tvb[scr, 1]).astype(int)
            pw = {}
            for s_, p_ in zip(sid, tva[scr, 0]):
                pw[s_] = p_
            vals = np.array(list(pw.values()))
            co_q, at_q, _f = ev_at(o, FQ2)
            tq = vec(at_q, 'mx_tva')
            pq = float(tq[np.round(vec(at_q, 'mx_tvb')[:, 2]) == 0, 0].mean())
            check('TV Wall: %d sets, each its band (power %.2f..%.2f on a kick, mean %.2f; %.2f between the hits)' % (
                len(pw), float(vals.min()), float(vals.max()), float(vals.mean()), pq),
                len(pw) == inp['Columns'] * inp['Rows'] and float(vals.max() - vals.min()) > 0.2 and
                float(vals.mean()) > pq)
            bursts = []
            ks = [i for i in range(i0, i0 + 30 * fps) if kick[i] > 0.6 and kick[i - 1] < 0.4]
            for i in ks[:6]:
                co_, at_, _f = ev_at(o, start + i)
                ta, tb = vec(at_, 'mx_tva'), vec(at_, 'mx_tvb')
                s_ = np.round(tb[:, 2]) == 0
                bursts.append(frozenset(np.unique(np.round(tb[s_ & (ta[:, 1] > 0.05), 1]).astype(int)).tolist()))
            n_b = [len(b) for b in bursts]
            check('... a few sets burst into static on each kick (%s of %d), a different few each time' % (
                n_b, len(pw)), bursts and all(0 < n < 0.7 * len(pw) for n in n_b) and len(set(bursts)) > 1)
            tr = co[np.round(part) == 4]
            px, pz = inp['Set Width'] + inp['Gap'], inp['Set Height'] + inp['Gap'] + 0.05
            cl_ = {}
            nc_, nr_ = inp['Columns'], inp['Rows']
            for p_ in tr:                       # (one trace a set: grouped by the set it is on - its column, its row)
                cl_.setdefault((int(round(p_[0] / px + (nc_ - 1) / 2.0)), int(np.floor((p_[2] + nr_ * pz / 2.0) / pz))),
                               []).append(p_[2])
            sw = [float(np.ptp(v)) for v in cl_.values() if len(v) > 10]
            check('... %d scopes tracing the waveform (their traces swing up to %.3f m)' % (len(sw), max(sw or [0])),
                  len(sw) > 0 and max(sw) > 0.02)
        except Exception:
            res['errors'].append(('tvwall', traceback.format_exc()))
            check('TV Wall', False, traceback.format_exc()[-400:])
        save()
        # ---- the Pixel Sort: streaks longer when loud, on the kick; their light dripping down
        try:
            defaults.apply('BN_MELTDOWN', sc)
            o = first_layer()
            inp = inputs_of(o)

            def lengths(f):
                co, at, fc = ev_at(o, f)
                part = at['mx_part'][1]
                al = at['mx_age'][1]
                s_ = part < 0.5
                root = co[s_ & (al < 0.01)]
                tip = co[s_ & (al > 0.99)]
                n = min(len(root), len(tip))
                return np.linalg.norm(tip[:n] - root[:n], axis=1), co[s_], al[s_]
            Ll, cl, al = lengths(FL)
            Lq = lengths(FQ2)[0]
            step = inp['Step']
            q = np.abs(Ll / step - np.round(Ll / step))
            check('Pixel Sort: %d streaks, longer on the kick (mean %.2f m) than between the hits (%.2f m), in steps '
                  'of %.3f m' % (len(Ll), float(Ll.mean()), float(Lq.mean()), step),
                  len(Ll) > 100 and float(Ll.mean()) > 1.15 * float(Lq.mean()) and float(np.median(q)) < 0.05)
            dz = float(np.median(cl[al > 0.99][:, 2] - cl[al < 0.01][:len(cl[al > 0.99])][:, 2]))
            check('... they hang down from the stone (the tips %.2f m below the roots)' % -dz, dz < -0.1)
        except Exception:
            res['errors'].append(('pixelsort', traceback.format_exc()))
            check('Pixel Sort', False, traceback.format_exc()[-400:])
        save()
        # ---- the Fibre Eye: the pupil opening on the kick, the hits' ring running out, looking round on the beat
        try:
            defaults.apply('MTR_FIBREEYE', sc)
            o = first_layer()
            inp = inputs_of(o)

            def pupil(f):
                co, at, fc = ev_at(o, f)
                part = at['mx_part'][1]
                p = co[np.round(part) == 3]
                c = p.mean(0)
                return float(np.linalg.norm(p - c, axis=1).max()), c, co, at
            ks = [i for i in range(i0, i0 + 20 * fps) if kick[i] > 0.6 and kick[i + 1:i + 12].max() < 0.4 * kick[i]]
            fk = start + (ks[0] if ks else i1)
            rk, ck, co, at = pupil(fk)
            rq = pupil(FQ2)[0]
            check('Fibre Eye: the pupil opening on the kick (%.3f m, %.3f m between the hits)' % (rk, rq),
                  rk > 1.08 * rq)

            def ring(f):
                r_, c_, co, at = pupil(f)
                part = at['mx_part'][1]
                fb = np.round(part) == 0
                h = at['mx_kick'][1][fb]
                d = np.linalg.norm(co[fb] - c_, axis=1)
                w = np.maximum(h - 0.5 * h.max(), 0.0)
                return float((w * d).sum() / max(w.sum(), 1e-6)), float(h.max())
            g1, g2 = ring(fk + 1), ring(fk + 6)
            check('... a hit\'s ring of light running out through the iris (from %.3f m to %.3f m off the middle)' % (
                g1[0], g2[0]), g1[1] > 0.2 and g2[0] > g1[0] + 0.02)
            cs = []
            jb = inp['Jump Every (beats)']
            bt = [i for i in range(i0, i0 + 30 * fps) if np.floor(beat[i] / jb) != np.floor(beat[i - 1] / jb)]
            for i in bt[:4]:
                cs.append(pupil(start + i - 2)[1])
            moves = [float(np.linalg.norm(cs[j + 1] - cs[j])) for j in range(len(cs) - 1)]
            check('... looking round in jumps on the beat (the pupil moves %s m between jumps)' % [
                round(m, 3) for m in moves], moves and max(moves) > 0.03)
        except Exception:
            res['errors'].append(('eye', traceback.format_exc()))
            check('Fibre Eye', False, traceback.format_exc()[-400:])
        save()

    # ================================================================== every new preset
    if WHAT in ('all', 'presets', 'renders'):
        for key in ADDED:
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
                check('%s builds on the song (%d visualizers, %.2f s, %.3f s a frame here), no NaN, every driver '
                      'simple%s' % (key, len(objs), ta, min(tt), ', its Visual FX %s' % want_fx if want_fx else ''),
                      objs and not nan and not bad and (sc.get('mx_vfx_preset', '') == want_fx), bad[:2])
                if WHAT == 'renders':
                    sc.render.resolution_percentage = PCT
                    sc.eevee.taa_render_samples = 16
                    try:
                        sc.render.image_settings.media_type = 'IMAGE'
                    except Exception:
                        pass
                    sc.render.image_settings.file_format = 'PNG'
                    sc.frame_set(FL)
                    sc.render.filepath = os.path.join(OUT, 'v33b_%s.png' % key)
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
