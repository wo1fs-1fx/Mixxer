"""Background test for v28: one technique, driven by the music - Ducky 3D's single-technique presets and the v27
review's changes.

Checks the v28 node groups (the nine new Looks' visualizers, the Cable Throat's cables carrying the waveform) build
with every link valid and every menu's choices; the registries (the new Looks under Ducky 3D with their icons and
camera bands, the Looks the user dropped off the panel and the Looks menu, Ducky's six new rigs); each new Look on a
real song: geometry, no NaN, the light attributes, a loud and a quiet frame differ, every driver simple, exact when
scrubbed, its cost a frame, and the music in it: one "activity" number a frame (the light it stores, and how far it
moves) over 8 s of the first drop compared with the hits - the best correlation, the lag (0 or 1 frame) and the
drop / verse ratio; the Cable Throat's jolts (born on the hit, racing into the depth); every preset (the dropped ones
gone, Ducky's the Look alone or the set alone, the review's changes: Laser Corridor one colour, the cube and the
floor alone, Grave Rows without the headstones, the skyline's moon clear of the spires and the railing's top at the
foot of the frame, the Blood Moon's halo, more and smaller beads on Music Rings); renders of the v28 presets.

Blender -b --factory-startup --python bl_v28.py -- <src> <analysis_dir> <out_dir> [render_pct] [what]
what: all (default) | build | looks | presets | renders. The analysis folder is copied first.
Writes result.json (and preset_<KEY>.png with renders).
"""
import json
import math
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
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', 'stems', 'analyses', '_camstrip'))
res = {'errors': [], 'checks': {}, 'timing': {}, 'values': {}}
NEW_KEYS = ['SPIKY_BALL', 'CIRCUIT_BOARD', 'CORE_RING', 'GLITCH_PANELS', 'VORTEX_STRANDS', 'PLASMA_ORB',
            'NETWORK_SPHERE', 'RING_CASCADE', 'CORE_BLOOM']
DK_RIGS = ['DK_VOID', 'DK_POOLS', 'DK_SUN', 'DK_CONCERT', 'DK_CORE', 'DK_ORB']
GONE = ['DK_TWIST', 'ED_HEXSUN', 'IM_SPARKS', 'MTR_STORM']
V28_PRESETS = ['DK_SPIKY', 'DK_CIRCUIT', 'DK_CORERING', 'DK_GLITCH', 'DK_STRANDS', 'DK_PLASMA', 'DK_NETWORK',
               'DK_CASCADE', 'DK_BLOOM', 'DK_CRACKLE', 'DK_OPART', 'DK_THROAT', 'ED_LASER', 'MH_MONITORS',
               'MH_TEMPLE', 'MTR_RINGS', 'XV_GRAVES', 'XV_BLOODMOON', 'XV_SKYLINE']


def log(*a):
    print('MXV28', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def save():
    with open(os.path.join(OUT, 'result.json'), 'w') as fh:
        json.dump(res, fh, indent=1, default=str)


def ev(o):
    dg = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(dg)
    me = e.to_mesh()
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get('co', co)
    at = {}
    for a in me.attributes:
        if a.name.startswith('mx_') and a.data_type == 'FLOAT' and a.domain in ('POINT', 'FACE'):
            v = np.empty(len(a.data), np.float32)
            a.data.foreach_get('value', v)
            at[a.name] = v
    e.to_mesh_clear()
    return co.reshape(-1, 3), at


def n_geo(o):
    """(v36) points of every kind a Look evaluates to: the mesh's, a point cloud's, its instances."""
    dg = bpy.context.evaluated_depsgraph_get()
    gs = o.evaluated_get(dg).evaluated_geometry()
    n = 0
    for c in (gs.mesh, gs.pointcloud, gs.instances_pointcloud()):
        a = c.attributes.get('position') if c is not None else None
        n += len(a.data) if a is not None else 0
    return n


def ev_at(o, f):
    bpy.context.scene.frame_set(f)
    o.update_tag()
    return ev(o)


def same(a, b, tol=1e-5):
    (ca, aa), (cb, ab) = a, b
    if ca.shape != cb.shape:
        return False
    if len(ca) and float(np.abs(ca - cb).max()) > tol:
        return False
    for k in aa:
        if k in ab and len(aa[k]) == len(ab[k]) and len(aa[k]) and float(np.abs(aa[k] - ab[k]).max()) > tol:
            return False
    return True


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
        for m in getattr(o, 'modifiers', []):
            if m.type == 'NODES' and m.node_group is not None:
                for it in m.node_group.interface.items_tree:
                    if getattr(it, 'item_type', '') == 'SOCKET' and it.socket_type == 'NodeSocketMaterial':
                        try:
                            mat = getattr(m.properties.inputs, it.identifier).value
                        except Exception:
                            mat = None
                        if mat is not None:
                            add(mat.node_tree)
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


def lagcorr(act, ref, lags=range(-3, 4)):
    """Correlation of act and ref with act shifted by each lag (positive: act comes later). -> {lag: r}"""
    out = {}
    n = len(act)
    for L in lags:
        a = act[max(0, L):n + min(0, L)]
        r = ref[max(0, -L):n - max(0, L)]
        if len(a) > 8 and a.std() > 1e-9 and r.std() > 1e-9:
            out[L] = float(np.corrcoef(a, r)[0, 1])
        else:
            out[L] = 0.0
    return out


def house_state():
    from mixxer.viz import rigs
    return {'shown': {n: not bpy.data.objects[n].hide_render for n in rigs.HOUSE if bpy.data.objects.get(n)},
            'rig_objs': sorted(o.name for o in bpy.data.objects if o.name.startswith(rigs.PREFIX))}


try:
    import mixxer
    mixxer.register()
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector
    from mixxer import addon, bake, defaults
    from mixxer.viz import envs, groups, groups_sets_v26a, layers, materials, rigs
    from mixxer.viz import groups_v28a, groups_v28b, groups_v28c, looks_v28a, looks_v28b, looks_v28c
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    from mixxer.viz import scene as stage
    stage.build_stage('BLOOD', info['fps'])
    fps = info['fps']
    chn = bpy.data.objects['MX_DATA_Chan']
    start = int(chn.get('mx_start', sc.frame_start))
    kick, snare, beatp = chan('ch_kick'), chan('ch_snare'), chan('ch_beat_pulse')
    secs = info.get('sections', [])
    drop = next((s for s in secs if s.get('drop_start') or s.get('label') == 'Drop'), secs[len(secs) // 2])
    i0 = int((drop['start'] + 2.0) * fps)
    FL = start + i0 + int(np.argmax(kick[i0:i0 + 5 * fps]))                     # on a kick in the first drop
    i1 = FL - start
    FQ = start + i1 - 12 + int(np.argmin(kick[i1 - 12:i1 - 2]))                 # between hits just before it
    FX_ = start + i1 + 3 * fps                                                    # somewhere else, for scrubbing
    D0, D1 = start + int(drop['start'] * fps), start + int((drop['start'] + 8.0) * fps)    # 8 s of the drop
    V0, V1 = start + int(10.0 * fps), start + int(18.0 * fps)                              # 8 s before it
    log('song', info.get('name'), 'loud', FL, 'quiet', FQ, 'drop', D0, D1)
    icons = set(bpy.types.UILayout.bl_rna.functions['label'].parameters['icon'].enum_items.keys())

    # ================================================================== the groups build clean
    names = list(groups_v28a.BUILDERS) + list(groups_v28b.BUILDERS) + list(groups_v28c.BUILDERS) + ['MX Env Throat']
    for name in names:
        try:
            t = groups.ensure(name, force=True)
        except Exception:
            res['errors'].append((name, traceback.format_exc()))
            check('%s: builds' % name, False, traceback.format_exc()[-300:])
            continue
        bad = [(lk.from_node.name, lk.to_node.name) for lk in t.links if not lk.is_valid]
        nomenu = [n.name for n in t.nodes if n.bl_idname == 'GeometryNodeMenuSwitch' and not len(n.enum_items)]
        check('%s: builds, every link valid, every menu with its choices' % name, not bad and not nomenu,
              bad[:3], nomenu[:3])
    check('every v28 group is registered with a version (rebuilt when it changes; the Cable Throat at 2)',
          all(n in groups.BUILDERS and getattr(groups.BUILDERS[n], 'version', None) is not None for n in names) and
          groups.BUILDERS['MX Env Throat'].version == groups_sets_v26a.THROAT_VERSION >= 2,
          [n for n in names if n not in groups.BUILDERS])
    save()
    if WHAT == 'build':
        raise SystemExit

    # ================================================================== registries
    NEWL = list(looks_v28a.NEW) + list(looks_v28b.NEW) + list(looks_v28c.NEW)
    check('the v28 Looks: nine, each a kind with its icon and a camera band', sorted(NEWL) == sorted(NEW_KEYS) and
          all(k in layers.LOOKS and k in layers.CAM_BAND for k in NEWL) and
          all(layers.LOOKS[k][2] in icons for k in NEWL), NEWL)
    dk = next((ks for a_, ks in layers.LOOK_GROUPS if a_ == 'Ducky 3D'), [])
    at_ = [dk.index(k) if k in dk else -1 for k in NEWL]
    among = [k for k in dk[min(at_):max(at_) + 1] if k not in NEWL] if at_ and min(at_) >= 0 else ['missing']
    check('the v28 Looks are listed under Ducky 3D in order (v29\'s Glitch Grid, Wall and Tunnel among them, next to '
          'the Glitch Panels)', at_ and min(at_) >= 0 and at_ == sorted(at_) and
          all(k in looks_v28b.NEW29 for k in among), dk, among)

    class _M:
        def __init__(self):
            self.ops = []
            self.layout = self

        def operator(self, idname, text='', **k):
            self.ops.append(text)
            return type('Op', (), {})()
    m_ = _M()
    addon.MIXXER_MT_looks.draw(m_, bpy.context)
    dropped = list(layers.DROPPED)
    check('the Looks dropped in the v27 review are off the Looks panel and the Looks menu, still there for the '
          'presets', not any(k in ks for _a, ks in layers.LOOK_GROUPS for k in dropped) and
          not any(layers.LOOKS[k][0] in m_.ops for k in dropped) and all(k in layers.LOOKS for k in dropped),
          dropped)
    check('Ducky 3D\'s six new rigs, his own', all(k in rigs.RIGS and rigs.RIGS[k][1] == 'Ducky 3D' for k in DK_RIGS),
          [k for k in DK_RIGS if k not in rigs.RIGS])
    # a surface knob's name means one kind of knob (a number or a colour) on every surface: My Looks keep them by
    # name, and the panel draws them by name
    from mixxer import presets
    from mixxer.viz import surfaces
    vn = set(n for n, _l in surfaces.EXTRA_VALUES) | set(presets.MAT_VALUES)
    cn = set(n for n, _l in surfaces.EXTRA_COLORS) | set(presets.MAT_COLORS)
    wrong = []
    for sk, _lab, _d in surfaces.KINDS:
        try:
            mt = surfaces.make(sk, 'MXT_' + sk, 'BLOOD')
        except Exception as e:
            wrong.append((sk, str(e)[:80]))
            continue
        for nm in vn | cn:
            kn = materials.knob(mt, nm)
            if kn is not None and hasattr(kn.default_value, '__len__') != (nm in cn):
                wrong.append((sk, nm))
        bpy.data.materials.remove(mt)
    check('every surface knob is one kind on every surface (a number or a colour, never both)',
          not (vn & cn) and not wrong, sorted(vn & cn), wrong[:6])
    caught = []
    for k in NEWL:
        try:
            layers.apply_look(k)
            d_ = presets.capture(sc)
            if not d_.get('layers'):
                caught.append((k, 'no layers'))
        except Exception as e:
            caught.append((k, str(e)[:120]))
    check('My Looks keep each of the v28 Looks (captured with every surface knob)', not caught, caught)
    save()

    # ================================================================== each new Look on the song
    if WHAT in ('all', 'looks'):
        envs.apply_env('VOID')
        ref = {'kick': kick, 'snare': snare, 'kick+snare': kick + 0.7 * snare, 'beat': beatp}
        for k in NEWL:
            try:
                layers.apply_look(k)
                objs = layers.layer_objects()
                o = objs[0]
                ql, qq = ev_at(o, FL), ev_at(o, FQ)
                ok_geo = all(len(ev_at(x, FL)[0]) > 0 for x in objs) and not any(
                    np.isnan(ev_at(x, FL)[0]).any() for x in objs)
                ok_attr = 'mx_val' in ql[1] and 'mx_glow' in ql[1]
                ok_diff = not same(ql, qq, 1e-4)
                a1 = ev_at(o, FL)
                ev_at(o, FX_)
                a2 = ev_at(o, FL)
                ok_scrub = same(a1, a2, 1e-4)
                t0 = time.time()
                for f in range(FL, FL + 6):
                    ev_at(o, f)
                ms = (time.time() - t0) / 6 * 1000
                res['timing']['look ' + k] = round(ms, 1)
                check('Look %s: geometry, no NaN, the light attributes' % k, ok_geo and ok_attr)
                check('Look %s: a loud and a quiet frame differ' % k, ok_diff)
                check('Look %s: exact when scrubbed (%.0f ms a frame)' % (k, ms), ok_scrub)
                bad = bad_drivers(all_drivers(objs))
                check('Look %s: every driver valid and simple' % k, not bad, bad[:2])
                # the music in it: the light it stores and how far it moves, frame by frame, against the hits
                glow, motion, prev = [], [], None
                for f in range(D0, D1):
                    c, at = ev_at(o, f)
                    g = at.get('mx_glow')
                    v = at.get('mx_val')
                    glow.append(float((g * (v if v is not None and len(v) == len(g) else 1.0)).sum())
                                if g is not None else 0.0)
                    motion.append(float(np.abs(c - prev).mean()) if prev is not None and prev.shape == c.shape
                                  else 0.0)
                    prev = c
                glow, motion = np.array(glow), np.array(motion)
                best = (-1.0, None, None, None)
                for an, act in (('light', glow), ('motion', motion)):
                    for rn, r in ref.items():
                        rr = r[D0 - start:D1 - start]
                        for L, cc in lagcorr(act, rr).items():
                            if L in (0, 1) and cc > best[0]:
                                best = (cc, an, rn, L)
                vg = []
                for f in range(V0, V1, 4):
                    _c, at = ev_at(o, f)
                    g = at.get('mx_glow')
                    vg.append(float(g.sum()) if g is not None else 0.0)
                dg_ = [float(ev_at(o, f)[1].get('mx_glow', np.zeros(1)).sum()) for f in range(D0, D1, 4)]
                ratio = float(np.mean(dg_)) / max(float(np.mean(vg)), 1e-6)
                res['values']['sync ' + k] = {'r': round(best[0], 3), 'of': best[1], 'with': best[2], 'lag': best[3],
                                             'drop/verse': round(ratio, 2)}
                check('Look %s: the music in it - %s follows the %s (r %.2f at %s frames), drop / verse %.2f' %
                      (k, best[1], best[2], best[0], best[3], ratio), best[0] >= 0.3)
            except Exception:
                res['errors'].append((k, traceback.format_exc()))
                check('Look %s builds' % k, False, traceback.format_exc()[-400:])
        save()

    # ================================================================== the presets
    if WHAT in ('all', 'presets', 'renders'):
        P = defaults.PRESETS
        check('the dropped presets are gone (Twist Frames, Hex Sun, Spark Orb, Storm Rings)',
              not any(k in P for k in GONE) and all(k in P for k in V28_PRESETS),
              [k for k in GONE if k in P], [k for k in V28_PRESETS if k not in P])
        dkp = next((ks for a_, ks in defaults.GROUPS if a_ == 'Ducky 3D'), [])
        single = []
        # (v33, round 6: the user asked for these with Visual FX - "variations with different preset effects" on
        # Hyperspace Storm, "a gritty crt" on the isoline land, "the wo1fs effects" on Shard Clouds, the hologram
        # cylinder "crt")
        fx_asked = {'DK_STORMGLITCH', 'DK_STORMIMPACT', 'DK_STORMKALEIDO', 'DK_HUDCYL', 'DK_ISOPEAKS', 'DK_ISOEMBER',
                    'DK_SHARDCLOUD',
                    # (v34, round 7: Contour City and Rings "more crt look", the Kaleido "on other artists' presets")
                    'DK_ISOCITY', 'DK_ISORINGS', 'DK_KALEIDOHEX',
                    # (v38, round 11: "new variations of the ones I've rated super highly with this new instant
                    # dither effect" - his Look under an Instant Dither chain, by request)
                    'DK_ISOTUNNELDITHER', 'DK_HYPERSTORMDITHER', 'DK_ISOCANYONDITHER', 'DK_RINGCORNERSDITHER',
                    'DK_LATTICEDITHER', 'DK_BLOOMDITHER'}
        for k in dkp:
            sp = P[k][4]
            ok = not sp.get('fx') and (not sp.get('vfx') or k in fx_asked) and not sp.get('hide')
            ok = ok and ((sp.get('env', 'VOID') == 'VOID' and sp.get('look')) or (k == 'DK_THROAT' and
                                                                                   sp.get('look') is None))
            if not ok:
                single.append(k)
        check('Ducky 3D\'s presets are one technique each: the Look alone in his light, or the set alone (no '
              'effects, no Visual FX)', not single and len(dkp) >= 12, single, len(dkp))
        for k in defaults.ORDER:
            try:
                t0 = time.time()
                defaults.apply(k, sc)
                dt = time.time() - t0
                spec = P[k][4]
                rk = spec['rig'] if isinstance(spec['rig'], str) else spec['rig'][0]
                objs = layers.layer_objects()
                st = house_state()
                bad = bad_drivers(all_drivers(list(envs.env_objects()) + objs + [sc]))
                sc.frame_set(FL)
                geo = all(len(ev(o)[0]) > 0 or n_geo(o) > 0 for o in objs)   # (v36: instances, point clouds)
                lk = spec.get('look')
                ok = (sc.get('mx_preset') == k and sc.get('mx_env') == spec.get('env', 'VOID') and
                      sc.get('mx_look') == (lk if lk is not None else '') and (len(objs) > 0) == (lk is not None)
                      and sc.get('mx_rig') == rk and not st['shown'].get('L_Key_Top', True) and
                      not st['shown'].get('MX_Floor', True))
                res['timing']['preset ' + k] = round(dt, 2)
                check('preset %s: builds with its rig (%s), the house stage off (%.1f s), drivers valid' % (k, rk, dt),
                      ok and not bad and geo, sc.get('mx_env'), sc.get('mx_look'), sc.get('mx_rig'), bad[:2])
            except Exception:
                res['errors'].append((k, traceback.format_exc()))
                check('preset %s' % k, False, traceback.format_exc()[-400:])
        # Cable Throat: the set alone, the glowing cables carrying the waveform
        defaults.apply('DK_THROAT', sc)
        th = bpy.data.objects.get('MX_Env_Throat')
        near, deep = [], []
        jf = float(layers.get_input(th.modifiers[0], 'Jolts From'))
        js = float(layers.get_input(th.modifiers[0], 'Jolt Speed'))
        for f in range(D0, D1):
            c, at = ev_at(th, f)
            j = at.get('mx_jolt')
            m0 = c[:, 1] < jf + 6.0
            m1 = (c[:, 1] > jf + 30.0) & (c[:, 1] < jf + 36.0)
            near.append(float(j[m0].mean()) if j is not None and m0.any() else 0.0)
            deep.append(float(j[m1].mean()) if j is not None and m1.any() else 0.0)
        near, deep = np.array(near), np.array(deep)
        rr = (kick + 0.7 * snare)[D0 - start:D1 - start]
        cn = lagcorr(near, rr)
        lag_d = max(range(0, 12), key=lambda L: lagcorr(deep, near, [L])[L])
        exp_lag = 33.0 / js * fps
        res['values']['throat'] = {'near r': {L: round(v, 2) for L, v in cn.items()}, 'deep lag': lag_d,
                                   'expected': round(exp_lag, 1)}
        check('Cable Throat: no visualizer, the glowing cables carry the hits as light on the frame of the hit '
              '(r %.2f at 0 frames)' % cn[0], not layers.layer_objects() and cn[0] >= 0.6 and
              cn[0] >= max(cn.values()) - 0.05, cn)
        check('Cable Throat: the jolts race into the depth (%d frames to 33 m, %.1f expected)' % (lag_d, exp_lag),
              abs(lag_d - exp_lag) <= 2.0)
        # Laser Corridor in one colour: the razor's accent is the corridor's
        defaults.apply('ED_LASER', sc)
        mats = [layers.get_input(layers.viz_mod(o), 'Material') for o in layers.layer_objects()]
        acc = [tuple(round(x, 3) for x in materials.knob(m, 'MX Accent').default_value[:3]) for m in mats
               if m is not None and materials.knob(m, 'MX Accent') is not None]
        blood = tuple(round(x, 3) for x in materials.lin(materials.PALETTES['BLOOD'][0]))
        check('Laser Corridor: the razor tunnel in the corridor\'s red', acc and all(a == blood for a in acc),
              acc, blood)
        # the cube alone, the floor alone, Grave Rows without the headstones
        defaults.apply('MH_MONITORS', sc)
        check('Kaleidoscope Cube: the cube alone in the side key\'s beam (no Monitor Room)',
              sc.get('mx_env') == 'VOID' and sc.get('mx_look') == 'KALEIDO_CUBE' and
              bpy.data.objects.get(rigs.PREFIX + 'Key') is not None)
        defaults.apply('MH_TEMPLE', sc)
        check('Temple Floor: the wells alone (no hall)', sc.get('mx_env') == 'VOID' and
              sc.get('mx_look') == 'RING_WELLS')
        defaults.apply('XV_GRAVES', sc)
        hs = bpy.data.objects.get('MX_Env_Headstones')
        check('Grave Rows: the headstones hidden, the ground, glow and aurora there',
              hs is not None and hs.hide_render and bpy.data.objects.get('MX_Env_GraveGround') is not None and
              not bpy.data.objects['MX_Env_GraveGround'].hide_render and sc.get('mx_look') == 'AURORA')
        # Music Rings: more and smaller beads
        defaults.apply('MTR_RINGS', sc)
        m = layers.viz_mod(layers.layer_objects()[0])
        check('Music Rings: more and smaller beads', layers.get_input(m, 'Rings') >= 30 and
              layers.get_input(m, 'Beads') >= 140 and layers.get_input(m, 'Bead Size') <= 0.06)
        # the skyline: the moon clear of the spires, the railing's top at the foot of the frame
        defaults.apply('XV_SKYLINE', sc)
        sc.frame_set(FL)
        bpy.context.view_layer.update()
        cam = sc.camera
        moon = next(o for o in layers.layer_objects() if o.get('mx_style') == 'BLOOD_MOON')
        mr = float(layers.get_input(layers.viz_mod(moon), 'Radius'))
        mc = world_to_camera_view(sc, cam, moon.location)
        me_ = world_to_camera_view(sc, cam, moon.location + Vector((mr, 0.0, 0.0)))
        rad = abs(me_.x - mc.x)
        asp = sc.render.resolution_x / sc.render.resolution_y
        inside = 0
        for nm in ('MX_Env_Spires',):
            ob = bpy.data.objects[nm]
            mw = ob.matrix_world
            for v in ob.data.vertices:
                p = world_to_camera_view(sc, cam, mw @ v.co)
                if p.z > 0 and ((p.x - mc.x) ** 2 + ((p.y - mc.y) / asp) ** 2) ** 0.5 < rad * 1.0:
                    inside += 1
        rail = bpy.data.objects['MX_Env_PaleRailing']
        top = max((rail.matrix_world @ v.co).z for v in rail.data.vertices)
        ry = world_to_camera_view(sc, cam, Vector((0.0, (rail.matrix_world @ rail.data.vertices[0].co).y, top))).y
        check('Paleblood Skyline: no spire in front of the moon, the railing\'s top at the foot of the frame '
              '(%.2f up)' % ry, inside == 0 and 0.0 < ry < 0.2, inside, round(ry, 3))
        # the Blood Moon alone: its halo, no red light, the house off
        defaults.apply('XV_BLOODMOON', sc)
        check('Blood Moon: the moon alone with a cold halo behind it, no red practical, the house stage off',
              bpy.data.objects.get(rigs.PREFIX + 'Halo') is not None and
              bpy.data.objects.get(rigs.PREFIX + 'Practical') is None and sc.get('mx_env') == 'VOID' and
              bpy.data.objects['L_Rim_Accent_L'].hide_render)
        # a rig over a rig replaces it (nothing doubled up), with its new options
        defaults.apply('DK_NETWORK', sc)
        before = sorted(o.name for o in envs.env_objects() if o.get('mx_rig'))
        rigs.apply('DK_CONCERT', {'bloom': 0.1})
        rigs.apply('DK_CONCERT', {'bloom': 0.1})
        after = sorted(o.name for o in envs.env_objects() if o.get('mx_rig'))
        bl = rigs._comp_sock('bloom')
        check('a rig applied over a rig replaces it: the same %d lights and haze, the new options' % len(after),
              before == after and bl is not None and abs(bl.default_value - 0.1) < 1e-6, before, after)
        # Ducky's lights: the board's pools turned with the board, the ring's three, the sun from front-right above
        defaults.apply('DK_CIRCUIT', sc)
        brd = layers.layer_objects()[0]
        key_ = bpy.data.objects.get(rigs.PREFIX + 'Key')
        rz = brd.rotation_euler.z
        want = Vector((math.cos(rz) * 2.5 + math.sin(rz) * 4.5, math.sin(rz) * 2.5 - math.cos(rz) * 4.5, 7.0))
        ok_b = key_ is not None and (key_.location - brd.location - want).length < 0.6
        defaults.apply('DK_CORERING', sc)
        ring_l = sorted(o.name[len(rigs.PREFIX):] for o in envs.env_objects() if o.get('mx_rig') and o.type == 'LIGHT')
        m = layers.viz_mod(layers.layer_objects()[0])
        check('Soft Pools: the board\'s key and fill turned with the board, the ring\'s key, cool light and rim',
              ok_b and ring_l == ['Cool', 'Key', 'Rim'] and layers.get_input(m, 'Layout') == 'Ring', ring_l)
        defaults.apply('DK_CASCADE', sc)
        sun = bpy.data.objects.get(rigs.PREFIX + 'Sun')
        d_ = (sun.rotation_euler.to_matrix() @ Vector((0.0, 0.0, -1.0))) if sun is not None else Vector()
        check('Sun Key: his sun from front-right above (shining %s)' % str(tuple(round(x, 2) for x in d_)),
              sun is not None and d_.x < 0 and d_.y > 0 and d_.z < 0)
        # Core Bloom: the cage and the core as layers of their own, the core casting no shadow (the rig's light is
        # inside it) and no see-through shadows anywhere (they made a frame take ~10 s on the Mac)
        defaults.apply('DK_BLOOM', sc)
        cb = layers.layer_objects()
        shows = sorted(str(layers.get_input(layers.viz_mod(o), 'Show')) for o in cb)
        core_o = [o for o in cb if layers.get_input(layers.viz_mod(o), 'Show') == 'Core']
        tsh = [o.name for o in cb if getattr(layers.get_input(layers.viz_mod(o), 'Material'), 'use_transparent_shadow',
                                              False)]
        check('Core Bloom: the cage and the core on layers of their own, the core casting no shadow, no see-through '
              'shadows', shows == ['Cage', 'Core'] and core_o and not core_o[0].visible_shadow and
              all(o.visible_shadow for o in cb if o not in core_o) and not tsh, shows, tsh)
        # Core Ring from the Add Visualizer menus is laid out as the ring (its own starting inputs)
        o_ = layers.add_layer('CORE_RING')
        ok_r = layers.get_input(layers.viz_mod(o_), 'Layout') == 'Ring'
        layers.remove_layer(o_)
        check('Core Ring added from a menu comes laid out as the ring', ok_r)
        save()

    # ================================================================== renders
    if WHAT in ('all', 'renders'):
        sc.render.resolution_percentage = PCT
        sc.eevee.taa_render_samples = 16
        for k in V28_PRESETS:
            try:
                defaults.apply(k, sc)
                sc.frame_set(FL)
                sc.render.filepath = os.path.join(OUT, 'preset_%s.png' % k)
                bpy.ops.render.render(write_still=True)
            except Exception:
                res['errors'].append(('render ' + k, traceback.format_exc()))
        save()
except SystemExit:
    pass
except Exception:
    res['errors'].append(('main', traceback.format_exc()))
    log('ERROR', traceback.format_exc())
save()
n_ok = sum(1 for v in res['checks'].values() if v)
log('RESULT %d/%d checks ok, %d errors' % (n_ok, len(res['checks']), len(res['errors'])))
