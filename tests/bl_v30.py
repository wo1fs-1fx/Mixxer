"""Background test for v30: the round-3 notes on the review sheet, and more of Ducky 3D's tutorials as Looks.

Checks the v30 node groups (the HUD Tunnel, Cable Bundle and Isoline Terrain, and the groups the notes changed: the
Data Bloom, Menger Lantern and Gyroid Core v2, the Greeble Tube v2, the Glitch Panels v3) build with every link valid
and every menu's choices; the registries (the three new Looks under Ducky 3D with icons and camera bands, on the Looks
menu, their surfaces, every surface knob one kind, My Looks keeping them, a preset's colour knob from '#rrggbb'); what
each note asked for, measured: the Gyroid and Menger always turning (a steady drift whatever the music, the beat's
turns on top), the Data Bloom's strands thinner and swaying on their own with the kick's push smoothed, the Glitch
Grid's lenses (a fisheye, a hard elliptical edge, a warp), the Glitch Tunnel as a cylinder and with panels lit on the
beat, the Greeble Tube's blocks moved by the music, the Ring Tunnel faster, the Lattice without its red lines, the
Hyperspace through clouds, the Core Ring's camera orbiting it all the time with the kicks pushing it on, the Streak
Tunnel's rings centred on the camera; each new Look on a real song (geometry, no NaN, a loud and a quiet frame differ,
every driver simple, exact when scrubbed, its cost a frame, the music in it - the HUD walls a delay line, the cables'
dashes and bulge racing down them by distance / Light Speed, the land carrying the song still to come and arriving
under the camera as it plays); every v30 preset (one technique each, its rig, icons); renders of them.

Blender -b --factory-startup --python bl_v30.py -- <src> <analysis_dir> <out_dir> [render_pct] [what]
what: all (default) | build | sheet | looks | presets | renders. The analysis folder is copied first.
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
NEW30 = ['HUD_TUNNEL', 'CABLE_BUNDLE', 'HOLO_TERRAIN']
NEW_GROUPS = ['MX HudTunnel', 'MX CableBundle', 'MX HoloTerrain']
CHANGED = {'MX DataBloom': 2, 'MX MengerLantern': 2, 'MX GyroidCore': 2, 'MX GreebleTube': 2,
           'MX RingTunnel': 2, 'MX HexTunnel': 2, 'MX GlitchPanels': 3}
# the presets the notes asked for (variations of the ones they were written on), and the new tutorials'
VARIANTS = {'DK_GLITCHFISH': 'DK_GLITCHGRID', 'DK_GLITCHLENS': 'DK_GLITCHGRID', 'DK_GLITCHWARP': 'DK_GLITCHGRID',
            'DK_GLITCHCYL': 'DK_GLITCHTUNNEL', 'DK_GLITCHPULSE': 'DK_GLITCHTUNNEL', 'DK_DATADRIFT': 'DK_DATABLOOM',
            'DK_DATAWISP': 'DK_DATABLOOM', 'DK_LATTICEICE': 'DK_LATTICE', 'DK_HYPERCLOUD': 'DK_HYPER',
            'DK_HYPERRUSH': 'DK_HYPER', 'DK_HYPEREMBER': 'DK_HYPER', 'DK_GREEBLEPULSE': 'DK_GREEBLE',
            'DK_GREEBLESHIFT': 'DK_GREEBLE', 'DK_RINGRUSH': 'DK_RINGTUNNEL', 'DK_RINGSURGE': 'DK_RINGTUNNEL',
            'CGM_MENGERDRIFT': 'CGM_MENGER', 'CGM_GYROIDDRIFT': 'CGM_GYROID'}
TUTORIALS = ['DK_HUDTUNNEL', 'DK_HUDOPEN', 'DK_CABLES', 'DK_CABLEWAVE', 'DK_ISOLINES']
DROPPED31 = ('DK_GLITCHWARP', 'DK_GREEBLESHIFT', 'DK_HYPEREMBER')      # (v31: dropped in round 4)
for _k in DROPPED31:
    VARIANTS.pop(_k, None)
V30_PRESETS = list(VARIANTS) + TUTORIALS


def log(*a):
    print('MXV30', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def save():
    with open(os.path.join(OUT, 'result.json'), 'w') as fh:
        json.dump(res, fh, indent=1, default=str)


def ev(o):
    """The evaluated mesh: vertex positions, its float attributes (point or face) and the y of each attribute's
    elements (a vertex's, or a face's centre)."""
    dg = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(dg)
    me = e.to_mesh()
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    at, ay, fc = {}, {}, None
    for a in me.attributes:
        if a.name.startswith('mx_') and a.data_type == 'FLOAT' and a.domain in ('POINT', 'FACE'):
            v = np.empty(len(a.data), np.float32)
            a.data.foreach_get('value', v)
            at[a.name] = v
            if a.domain == 'POINT':
                ay[a.name] = co[:, 1]
            else:
                if fc is None:
                    c = np.empty(len(me.polygons) * 3, np.float32)
                    me.polygons.foreach_get('center', c)
                    fc = c.reshape(-1, 3)
                ay[a.name] = fc[:, 1]
    if fc is not None:
        at['_fc'] = fc
    e.to_mesh_clear()
    return co, at, ay


def ev_at(o, f):
    bpy.context.scene.frame_set(f)
    o.update_tag()
    return ev(o)


def area(o, part_over=None):
    """The evaluated mesh's surface (of the faces whose first corner's mx_part is over part_over, with it)."""
    dg = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(dg)
    me = e.to_mesh()
    a = np.empty(len(me.polygons), np.float32)
    me.polygons.foreach_get('area', a)
    if part_over is not None and me.attributes.get('mx_part') is not None:
        pa = me.attributes['mx_part']
        v = np.empty(len(pa.data), np.float32)
        pa.data.foreach_get('value', v)
        ls = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get('loop_start', ls)
        lv = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get('vertex_index', lv)
        a = a[v[lv[ls]] > part_over] if pa.domain == 'POINT' else a[v > part_over]
    e.to_mesh_clear()
    return float(a.sum())


def same(a, b, tol=1e-5):
    (ca, aa, _ya), (cb, ab, _yb) = a, b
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
    act, ref = np.asarray(act, np.float64), np.asarray(ref, np.float64)
    n = len(act)
    for L in lags:
        a = act[max(0, L):n + min(0, L)]
        r = ref[max(0, -L):n - max(0, L)]
        if len(a) > 8 and a.std() > 1e-9 and r.std() > 1e-9:
            out[L] = float(np.corrcoef(a, r)[0, 1])
        else:
            out[L] = 0.0
    return out


def band(vals, ys, y0, y1, how='mean'):
    """One attribute in a band (y0 <= y < y1): its mean or sum (0 with nothing there)."""
    m = (ys >= y0) & (ys < y1)
    if not m.any():
        return 0.0
    return float(vals[m].mean() if how == 'mean' else vals[m].sum())


def kabsch(a, b):
    """The angle (degrees) of the rotation that best maps the points a onto b (each about its own centre)."""
    A, B = a - a.mean(0), b - b.mean(0)
    U, _S, Vt = np.linalg.svd(A.T @ B)
    d = np.sign(np.linalg.det(Vt.T @ U.T))
    R = Vt.T @ np.diag([1.0, 1.0, d]) @ U.T
    return math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(R) - 1.0) / 2.0))))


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


try:
    import mixxer
    mixxer.register()
    from mathutils import Vector
    from mixxer import addon, bake, defaults, presets
    from mixxer.viz import envs, groups, layers, materials, rigs, surfaces
    from mixxer.viz import groups_v30, looks_v30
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
    kick, snare, bass = chan('ch_kick'), chan('ch_snare'), chan('ch_bass')
    beatp, beat, bar = chan('ch_beat_pulse'), chan('ch_beat'), chan('ch_bar')
    secs = info.get('sections', [])
    drop = next((s for s in secs if s.get('drop_start') or s.get('label') == 'Drop'), secs[len(secs) // 2])
    i0 = int((drop['start'] + 2.0) * fps)
    FL = start + i0 + int(np.argmax(kick[i0:i0 + 5 * fps]))                     # on a kick in the first drop
    i1 = FL - start
    FQ = start + i1 - 12 + int(np.argmin(kick[i1 - 12:i1 - 2]))                 # between hits just before it
    FX_ = start + i1 + 3 * fps                                                    # somewhere else, for scrubbing
    D0, D1 = start + int(drop['start'] * fps), start + int((drop['start'] + 8.0) * fps)    # 8 s of the drop
    seg = slice(D0 - start, D1 - start)
    log('song', info.get('name'), 'loud', FL, 'quiet', FQ, 'drop', D0, D1, 'fps', fps)
    icons = set(bpy.types.UILayout.bl_rna.functions['label'].parameters['icon'].enum_items.keys())

    # ================================================================== the groups build clean
    for name in NEW_GROUPS + list(CHANGED):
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
    vers = {n: getattr(groups.BUILDERS.get(n), 'version', None) for n in NEW_GROUPS + list(CHANGED)}
    check('the v30 groups are registered at version 1 or later (v31: 2; v44: Isoline Terrain 4), the ones the notes '
          'changed at their v30 versions or later (%s)' % ', '.join('%s %s' % (n[3:], v) for n, v in CHANGED.items()),
          all(vers[n] == getattr(groups_v30, 'V30_CHANGED', {}).get(n, groups_v30.V30_VERSION) >= 1
              for n in NEW_GROUPS) and
          all(vers[n] >= v for n, v in CHANGED.items()) and
          all(bpy.data.node_groups[n].get('mx_version') == vers[n] for n in vers if bpy.data.node_groups.get(n)),
          vers)
    save()
    if WHAT == 'build':
        raise SystemExit

    # ================================================================== registries
    check('the v30 Looks: three, each a kind with its icon and a camera band',
          list(looks_v30.NEW) == NEW30 and all(k in layers.LOOKS and k in layers.CAM_BAND and k in layers.STYLES and
                                                layers.LOOKS[k][2] in icons for k in NEW30), looks_v30.NEW)
    dk = dict(layers.LOOK_GROUPS).get('Ducky 3D', [])
    check('the v30 Looks are listed under Ducky 3D, after his v29 tunnels', all(k in dk for k in NEW30) and
          min(dk.index(k) for k in NEW30) > dk.index('HEX_TUNNEL'), dk[-6:])

    class _M:
        def __init__(self):
            self.ops = []
            self.layout = self

        def operator(self, idname, text='', **k):
            self.ops.append(text)
            return type('Op', (), {})()
    m_ = _M()
    addon.MIXXER_MT_looks.draw(m_, bpy.context)
    check('the v30 Looks are on the Looks menu', all(layers.LOOKS[k][0] in m_.ops for k in NEW30),
          [k for k in NEW30 if layers.LOOKS[k][0] not in m_.ops])
    kinds = [k for k, _l, _d in surfaces.KINDS]
    check('the HUD, Isolines and Cable Bundle surfaces are on the Surface menu', all(k in kinds and
                                                                                   k in surfaces.BUILDERS
                                                                                   for k in ('HUD', 'ISOLINE',
                                                                                             'CABLE')), kinds[-5:])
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
    for k in NEW30:
        try:
            layers.apply_look(k)
            objs = layers.layer_objects()
            d_ = presets.capture(sc)
            if len(d_.get('layers') or []) != len(objs):
                caught.append((k, len(d_.get('layers') or []), len(objs)))
        except Exception as e:
            caught.append((k, str(e)[:120]))
    check('My Looks keep each of the v30 Looks (every layer captured)', not caught, caught)
    # a preset's colour knob from '#rrggbb' (Lattice Ice: the Lattice Tunnel's wire in blue, not orange)
    defaults.apply('DK_LATTICEICE', sc)
    mt = layers.get_input(layers.viz_mod(layers.layer_objects()[0]), 'Material')
    acc = tuple(materials.knob(mt, 'MX Accent').default_value)[:3]
    want = materials.lin('#2f6bff')
    check('a preset sets a colour knob from #rrggbb (Lattice Ice\'s wire blue: %s)' % (tuple(round(x, 3)
                                                                                         for x in acc),),
          max(abs(a - b) for a, b in zip(acc, want)) < 1e-4)
    save()

    # ================================================================== what the round-3 notes asked for
    if WHAT in ('all', 'sheet'):
        envs.apply_env('VOID')
        seg_q = slice(start + int(4.0 * fps), start + int(12.0 * fps))      # (a stretch before the drop)

        def motion_series(o, f0, f1):
            out, prev = [], None
            for f in range(f0, f1):
                c = ev_at(o, f)[0]
                out.append(float(np.abs(c - prev).mean()) if prev is not None and prev.shape == c.shape else 0.0)
                prev = c
            return np.array(out[1:])

        # ---- the Gyroid and the Menger: always turning, a steady drift whatever the music, the beat on top
        for k, lk, quiet in (('CGM_GYROIDDRIFT', 'GYROID_CORE', {'Turn (turns per bar)': 0.0, 'Beat Lurch': 0.0,
                                                                 'Tumble': 0.0, 'Bass Swell': 0.0, 'Drop Open': 0.0}),
                             ('CGM_MENGERDRIFT', 'MENGER_LANTERN', {'Quarter Turns (per bar)': 0.0, 'Beat Lurch': 0.0,
                                                                    'Spin (turns per bar)': 0.0, 'Tumble': 0.0,
                                                                    'Bass Breath': 0.0, 'Drop Open': 0.0,
                                                                    'Kick Push': 0.0})):
            try:
                defaults.apply(k, sc)
                o = layers.layer_objects()[0]
                inp = inputs_of(o)
                dr = float(inp['Drift (turns a minute)'])
                set_inputs(o, quiet)
                ang = []
                for f in (D0, D0 + int(fps)):
                    ang.append(ev_at(o, f)[0])
                a1 = kabsch(ang[0], ang[1]) if ang[0].shape == ang[1].shape else -1.0
                exp = abs(dr) * 360.0 / 60.0
                set_inputs(o, {'Drift (turns a minute)': 0.0})
                b0, b1 = ev_at(o, D0)[0], ev_at(o, D0 + int(fps))[0]
                a0 = kabsch(b0, b1) if b0.shape == b1.shape else -1.0
                res['values']['drift ' + k] = {'deg a second': round(a1, 3), 'expected': round(exp, 3),
                                               'without': round(a0, 3)}
                check('%s: turns steadily on its own, music or not - %.2f deg a second with only its drift (%.2f '
                      'expected), %.3f without' % (k, a1, exp, a0), abs(a1 - exp) <= 0.06 * exp and a0 < 0.05)
                # and with the preset's own beat turns on top it never stops: every frame of a quiet stretch moves
                defaults.apply(k, sc)
                o = layers.layer_objects()[0]
                mq = motion_series(o, seg_q.start, seg_q.start + 48)
                check('%s: never still (every frame of 2 s before the drop moves: least %.5f m)' % (k, mq.min()),
                      mq.min() > 1e-5)
            except Exception:
                res['errors'].append((k, traceback.format_exc()))
                check('%s drift' % k, False, traceback.format_exc()[-300:])
        save()

        # ---- the Data Bloom: thinner strands, swaying on their own, the kick's push smoothed
        try:
            defaults.apply('DK_DATABLOOM', sc)
            o = layers.layer_objects()[0]
            sc.frame_set(FL)
            a_full = area(o, 0.5)
            defaults.apply('DK_DATADRIFT', sc)
            o = layers.layer_objects()[0]
            inp = inputs_of(o)
            sc.frame_set(FL)
            a_thin = area(o, 0.5)
            check('Data Drift: the glowing strands thinner (Fibre Width %.2f: %.0f%% of the Data Bloom\'s strands\' '
                  'surface)' % (float(inp['Fibre Width']), 100.0 * a_thin / max(a_full, 1e-9)),
                  0.0 < a_thin < 0.75 * a_full)
            # moving on their own: with no kick push, no turn and no drift the strands still move (the sway)
            set_inputs(o, {'Kick Push': 0.0, 'Beat Lurch': 0.0, 'Turn (turns per bar)': 0.0,
                           'Drift (turns a minute)': 0.0, 'Tumble': 0.0, 'Drop Open': 0.0})
            def tips(o):                        # (the strands' tips move most: the 95th percentile of a frame's)
                cs = [ev_at(o, f)[0] for f in range(D0, D0 + 24)]
                return np.array([np.percentile(np.linalg.norm(cs[i + 1] - cs[i], axis=1), 95) for i in range(23)])
            m_sw = tips(o)
            set_inputs(o, {'Sway': 0.0})
            m_no = tips(o)
            check('Data Drift: the strands sway on their own (their tips %.2f mm a frame with the sway, %.2f without)'
                  % (1000 * m_sw.mean(), 1000 * m_no.mean()), m_sw.mean() > 3.0 * m_no.mean() + 5e-4 and
                  m_sw.min() > 0.0)
            # the kick's push smoothed: less jerk (frame-to-frame change of the motion) with Smooth Push 1
            defaults.apply('DK_DATADRIFT', sc)
            o = layers.layer_objects()[0]
            set_inputs(o, {'Sway': 0.0, 'Drift (turns a minute)': 0.0, 'Tumble': 0.0, 'Kick Push': 0.08,
                           'Drop Open': 0.0})

            def jerk(o):
                cs = [ev_at(o, f)[0] for f in range(D0, D0 + 48)]
                return float(np.mean([np.abs(cs[i + 1] - 2 * cs[i] + cs[i - 1]).mean() for i in range(1, 47)]))
            j_s = jerk(o)
            set_inputs(o, {'Smooth Push': 0.0})
            j_r = jerk(o)
            res['values']['data bloom jerk'] = {'smooth': round(j_s, 6), 'raw': round(j_r, 6)}
            check('Data Drift: the kick\'s push smoothed (jerk %.5f with Smooth Push 1, %.5f without)' % (j_s, j_r),
                  j_s < 0.4 * j_r)
        except Exception:
            res['errors'].append(('data bloom', traceback.format_exc()))
            check('Data Bloom variations', False, traceback.format_exc()[-300:])
        save()

        # ---- the Glitch Grid's lenses: the compositor's lens distortion as each preset says
        def lens():
            n = sc.compositing_node_group.nodes.get('MX Dispersion') if sc.compositing_node_group else None
            if n is None:
                return None
            ins = {s.name: s for s in n.inputs if s.enabled}
            return {k_: (ins[k_].default_value if k_ in ins else None) for k_ in ('Distortion', 'Dispersion', 'Fit')}
        for k in [k_ for k_ in ('DK_GLITCHFISH', 'DK_GLITCHLENS', 'DK_GLITCHWARP', 'DK_GLITCHGRID')
                  if k_ in defaults.PRESETS]:
            ro = defaults.PRESETS[k][4]['rig'][1]
            d, fit = float(ro.get('distortion', 0.0)), bool(ro.get('fit', False))
            defaults.apply(k, sc)
            ln = lens()
            check('%s: the lens distortion %+.2f, its edge %s' % (k, d, 'fitted to the frame' if fit else
                                                                 'hard (not fitted)'),
                  ln is not None and abs(float(ln['Distortion']) - d) < 1e-4 and bool(ln['Fit']) == fit, ln)
        # ---- the Glitch Tunnel as a cylinder, and lit on the beat
        try:
            defaults.apply('DK_GLITCHCYL', sc)
            o = layers.layer_objects()[0]
            sc.frame_set(FL)
            c, at, _ay = ev(o)
            part = at.get('mx_part')
            sel = (np.abs(part) < 0.5) if part is not None and len(part) == len(c) else slice(None)
            r = np.hypot(c[sel][:, 0], c[sel][:, 2] - float(o.matrix_world.translation.z) * 0.0)
            r_c = float(np.std(r) / max(np.mean(r), 1e-9))
            defaults.apply('DK_GLITCHTUNNEL', sc)
            o2 = layers.layer_objects()[0]
            sc.frame_set(FL)
            c2, at2, _ = ev(o2)
            p2 = at2.get('mx_part')
            s2 = (np.abs(p2) < 0.5) if p2 is not None and len(p2) == len(c2) else slice(None)
            r2 = np.hypot(c2[s2][:, 0], c2[s2][:, 2])
            r_s = float(np.std(r2) / max(np.mean(r2), 1e-9))
            res['values']['glitch round'] = {'cylinder spread': round(r_c, 4), 'square spread': round(r_s, 4)}
            check('Glitch Cylinder: the walls round the camera\'s path (distance from the axis varies %.1f%%, the '
                  'square tunnel\'s %.1f%%)' % (100 * r_c, 100 * r_s), r_c < 0.5 * r_s)
            defaults.apply('DK_GLITCHPULSE', sc)
            o = layers.layer_objects()[0]
            lt = []
            for f in range(D0, D1):
                _c, at, _ay = ev_at(o, f)
                lt.append(float((at['mx_glow'] * at['mx_val']).sum()) if 'mx_glow' in at else 0.0)
            cb = lagcorr(np.array(lt), beatp[seg], range(-2, 3))
            res['values']['glitch pulse vs beat'] = {L: round(x, 3) for L, x in cb.items()}
            check('Glitch Pulse: the holograms lit on the beat (r %.2f with the beat pulse at 0 frames)' % cb[0],
                  max(cb[0], cb[1]) >= 0.4)
        except Exception:
            res['errors'].append(('glitch', traceback.format_exc()))
            check('Glitch variations', False, traceback.format_exc()[-300:])
        save()
        # ---- the Greeble Tube's blocks moved by the music (more than the Greeble Tube's own)
        try:
            mv = {}
            for k in [k_ for k_ in ('DK_GREEBLE', 'DK_GREEBLEPULSE', 'DK_GREEBLESHIFT') if k_ in defaults.PRESETS]:
                defaults.apply(k, sc)
                o = layers.layer_objects()[0]
                set_inputs(o, {'Speed (tiles per beat)': 0.0})          # (the flight held: only the blocks move)
                m = motion_series(o, D0, D1)
                mv[k] = (float(m.mean()), lagcorr(m, (kick + 0.5 * snare)[seg][1:], range(-1, 3)))
            res['values']['greeble motion'] = {k: (round(a, 5), {L: round(x, 3) for L, x in r.items()})
                                               for k, (a, r) in mv.items()}
            # (v31: Greeble Pulse's bricks shift on the beat, the blocks still - bl_v31 checks the shift and the still
            # blocks; here: its motion comes on the beats)
            defaults.apply('DK_GREEBLEPULSE', sc)
            o = layers.layer_objects()[0]
            # (v33, round 6: the blocks shift at their own moments now - 'Shift Spread'; checked here at 0)
            set_inputs(o, {'Speed (tiles per beat)': 0.0, 'Shift Spread': 0.0})
            m = motion_series(o, D0, D1)
            cb = lagcorr(m, beatp[seg][1:], range(-1, 4))
            check('Greeble Pulse: moved by the music, on the beat (its motion r %.2f with the beat pulse)' %
                  max(cb.values()), m.mean() > 0.0 and max(cb.values()) >= 0.3, cb)
        except Exception:
            res['errors'].append(('greeble', traceback.format_exc()))
            check('Greeble variations', False, traceback.format_exc()[-300:])
        # ---- the Ring Tunnel faster toward the hole
        sp = {}
        for k in ('DK_RINGTUNNEL', 'DK_RINGRUSH', 'DK_RINGSURGE'):
            defaults.apply(k, sc)
            inp = inputs_of(layers.layer_objects()[0])
            sp[k] = (float(inp['Speed (rings per beat)']) * float(inp['Spacing']), float(inp['Ease']))
        check('Ring Rush and Ring Surge fly toward the hole faster (%.2f and %.2f m a beat, the Ring Tunnel %.2f; the '
              'Surge in a surge on each beat, Ease %.0f)' % (sp['DK_RINGRUSH'][0], sp['DK_RINGSURGE'][0],
                                                             sp['DK_RINGTUNNEL'][0], sp['DK_RINGSURGE'][1]),
              sp['DK_RINGRUSH'][0] >= 3.0 * sp['DK_RINGTUNNEL'][0] and sp['DK_RINGSURGE'][0] >= 2.0 *
              sp['DK_RINGTUNNEL'][0] and sp['DK_RINGSURGE'][1] > 1.0)
        # ---- the Lattice without its red lines: no orange-red in the wire's colours
        defaults.apply('DK_LATTICEICE', sc)
        mt = layers.get_input(layers.viz_mod(layers.layer_objects()[0]), 'Material')
        cols = {nm: tuple(materials.knob(mt, nm).default_value)[:3] for nm in ('MX Accent', 'MX Hot')}
        check('Lattice Ice: no red lines (the wire\'s colours blue to white: %s)' % {
            k_: tuple(round(x, 2) for x in v) for k_, v in cols.items()},
            all(v[2] >= v[0] for v in cols.values()))
        # ---- the Hyperspace through clouds: a cloud field in its haze, flown through on the beat
        defaults.apply('DK_HYPERCLOUD', sc)
        hz = bpy.data.objects.get(rigs.PREFIX + 'Haze')
        mt = hz.active_material if hz is not None else None
        names_ = {n.name for n in mt.node_tree.nodes} if mt is not None else set()
        bad = bad_drivers(all_drivers([hz])) if hz is not None else ['no haze']
        flights = [fc for _i, fc in all_drivers([hz])] if hz is not None else []
        flies = any('cloud' in fc.data_path.lower() or 'Flight' in fc.data_path for fc in flights)
        check('Hyperspace Clouds: clouds in the haze (a noise field with its own glow) flown through on the beat, '
              'every driver simple', hz is not None and 'MX Rig Cloud Glow' in names_ and
              'MX Rig Haze Density' in names_ and not bad and len(flights) >= 2, sorted(names_)[:8], bad[:2],
              flies)
        # ---- the Core Ring's camera orbiting all the time, the kicks pushing it on
        defaults.apply('DK_CORERING', sc)
        cam, cc = sc.camera, bpy.data.objects['MX_CamCtrl']
        az, tilt, steps, qp = [], [], [], None
        for f in range(D0, D1):
            sc.frame_set(f)
            p = cam.matrix_world.translation
            az.append(math.atan2(p.y, p.x))
            d_ = cam.matrix_world.to_3x3() @ Vector((0.0, 0.0, -1.0))
            tilt.append(math.degrees(d_.angle(Vector((0.0, 0.0, -1.0)))))
            q = cam.matrix_world.to_quaternion()
            if qp is not None:
                a_ = math.degrees(qp.rotation_difference(q).angle)
                steps.append(min(a_, 360.0 - a_))
            qp = q
        daz = np.degrees(np.diff(np.unwrap(np.array(az))))
        bars = float(bar[D1 - start] - bar[D0 - start])
        nb_ = float(cc['bars_per_orbit'])
        base = 360.0 * bars / nb_
        total = float(daz.sum())
        rk = lagcorr(daz - daz.mean(), np.diff(kick[seg]).clip(0.0), range(0, 4))
        res['values']['core ring orbit'] = {'deg a frame': [round(float(daz.min()), 3), round(float(daz.mean()), 3),
                                                            round(float(daz.max()), 3)],
                                            'turned': round(total, 1), 'steady part': round(base, 1),
                                            'kick r': {L: round(x, 3) for L, x in rk.items()},
                                            'max step': round(max(steps), 3), 'tilt': [round(min(tilt), 1),
                                                                                       round(max(tilt), 1)]}
        dirn = float(cc['orbit_dir'])
        check('Core Ring: the camera orbits the ring all the time - turning every frame (%.2f to %.2f deg), %.0f deg '
              'in 8 s (%.0f of it the steady turn, a turn every %g bars)' % (daz.min(), daz.max(), total, base, nb_),
              float(cc['mode']) == 0 and float(cc['orbit_range']) >= 359 and (daz * dirn).min() > 0.05 and
              total * dirn >= base - 1.0)
        check('Core Ring: the kicks push it on round (its speed follows the kicks, r %.2f within 3 frames), smoothly '
              '(at most %.2f deg a frame), seen from above %.0f-%.0f deg off the vertical' % (
                  max(rk.values()), max(steps), min(tilt), max(tilt)),
              max(rk.values()) >= 0.5 and max(steps) < 4.0 and total * dirn > base + 5.0 and
              10.0 <= min(tilt) and max(tilt) <= 30.0)
        # ---- the Streak Tunnel's rings centred on the camera
        defaults.apply('DK_STREAK', sc)
        o = layers.layer_objects()[0]
        cc = bpy.data.objects['MX_CamCtrl']
        lp = o.location
        check('Streak Tunnel: the tunnel\'s axis through the camera (the layer at x %.3f z %.3f, the tunnel camera at '
              'x 0 z %.3f looking down +y)' % (lp.x, lp.z, float(cc['target_z'])),
              int(cc['mode']) == 3 and abs(lp.x) < 1e-4 and abs(lp.z - float(cc['target_z'])) < 1e-4 and
              abs(o.rotation_euler.x) + abs(o.rotation_euler.z) < 1e-6)
        save()

    # ================================================================== each new Look on the song
    if WHAT in ('all', 'looks'):
        envs.apply_env('VOID')
        for k in NEW30:
            try:
                layers.apply_look(k)
                objs = layers.layer_objects()
                o = objs[0]
                ql, qq = ev_at(o, FL), ev_at(o, FQ)
                ok_geo = all(len(ev_at(x, FL)[0]) > 0 for x in objs) and not any(
                    np.isnan(ev_at(x, FL)[0]).any() for x in objs)
                check('Look %s: geometry, no NaN, the light attributes' % k, ok_geo and 'mx_val' in ql[1] and
                      'mx_glow' in ql[1])
                check('Look %s: a loud and a quiet frame differ' % k, not same(ql, qq, 1e-4))
                a1 = ev_at(o, FL)
                ev_at(o, FX_)
                a2 = ev_at(o, FL)
                t0 = time.time()
                for f in range(FL, FL + 6):
                    ev_at(o, f)
                ms = (time.time() - t0) / 6 * 1000
                res['timing']['look ' + k] = round(ms, 1)
                check('Look %s: exact when scrubbed (%.0f ms a frame)' % (k, ms), same(a1, a2, 1e-4))
                bad = bad_drivers(all_drivers(objs))
                check('Look %s: every driver valid and simple' % k, not bad, bad[:2])
                inp = inputs_of(o)
                val = {}
                if k == 'HUD_TUNNEL':
                    # walls a metre and a half apart (the Look's are 10 m: a test of the same delay line, finer)
                    set_inputs(o, {'Spacing': 1.5, 'Walls': 40, 'Columns': 8, 'Rows': 5, 'Width': 12.0,
                                   'Height': 7.0, 'Near Fade': 0.0, 'Fade (m)': 1000.0, 'Speed (walls per beat)': 0.0})
                    LS, LF = float(inp['Light Speed']), float(inp['Light From'])
                    near, deep = [], []
                    for f in range(D0, D1):
                        _c, at, ay = ev_at(o, f)
                        near.append(band(at['mx_hit'], ay['mx_hit'], LF - 0.75, LF + 0.75))     # (the wall at 0)
                        deep.append(band(at['mx_hit'], ay['mx_hit'], LF + 29.25, LF + 30.75))   # (the one at 30 m)
                    hits = (kick + float(inp['Snare Hits']) * snare)[seg]
                    cn = lagcorr(np.array(near), hits)
                    lags = lagcorr(np.array(deep), np.array(near), range(0, 25))
                    bl = max(lags, key=lags.get)
                    exp = 30.0 / LS * fps
                    val['hud'] = {'near r': {L: round(x, 3) for L, x in cn.items()}, 'deep lag': bl,
                                  'deep r': round(lags[bl], 3), 'expected': round(exp, 1)}
                    check('Look %s: the hits light the wall at the front on their frame (r %.2f at 0 frames)' %
                          (k, cn[0]), cn[0] >= 0.6 and cn[0] >= max(cn.values()) - 0.05, cn)
                    check('Look %s: and race away down the walls - 30 m in it follows by %d frames (%.1f expected, '
                          'r %.2f)' % (k, bl, exp, lags[bl]), abs(bl - exp) <= 1.5 and lags[bl] >= 0.6)
                    # the cells by their band, the rings turning a quarter turn on each beat
                    _c, at, ay = ev_at(o, FL)
                    kinds_ = set(np.round(at['mx_kind']).astype(int).tolist())
                    r0 = ev_at(o, FL)[1]['mx_rot']
                    bps = float(beat[i1 + int(fps)] - beat[i1])                 # (beats a second, from the clock)
                    r1 = ev_at(o, FL + int(round(fps / max(bps, 0.1))))[1]['mx_rot']
                    turned = float(np.median(np.abs(r1 - r0))) if len(r0) == len(r1) else 0.0
                    check('Look %s: plain cells, rings and panels (kinds %s), the rings turning about a quarter turn '
                          'a beat (%.2f rad)' % (k, sorted(kinds_), turned), kinds_ >= {0, 1, 2} and
                          0.5 * math.pi / 2 <= turned <= 1.5 * math.pi / 2)
                elif k == 'CABLE_BUNDLE':
                    # one light speed for every cable, no undulation but the kick's bulge, the snare's cables dark
                    set_inputs(o, {'Speed Spread': 0.0, 'Sway': 0.0, 'Kick Wave': 0.3, 'Snare Hits': 0.0,
                                   'Rest': 0.0, 'Band Glow': 0.0, 'Drop Glow': 0.0, 'Bulge Soft': 0.0})
                    LS = float(inp['Light Speed'])
                    LF = float(inp.get('Light From', 0.0))     # (v31: the light is born there, in view)
                    near, deep, zn, zd = [], [], [], []
                    for f in range(D0, D1):
                        c, at, _ay = ev_at(o, f)
                        w = at['mx_wave']
                        g = at['mx_glow']
                        near.append(band(g, w, LF, LF + 0.4))
                        deep.append(band(g, w, LF + 7.0, LF + 7.4))
                        zn.append(band(c[:, 2], w, LF, LF + 0.4))
                        zd.append(band(c[:, 2], w, LF + 7.0, LF + 7.4))
                    att = np.concatenate([[0.0], np.clip(np.diff(kick), 0.0, None)])[seg]
                    cn = lagcorr(np.array(near), att)
                    lags = lagcorr(np.array(deep), np.array(near), range(0, 25))
                    bl = max(lags, key=lags.get)
                    exp = 7.0 / LS * fps
                    cz = lagcorr(np.array(zn), kick[seg])
                    lz = lagcorr(np.array(zd), np.array(zn), range(0, 25))
                    bz = max(lz, key=lz.get)
                    val['cables'] = {'near r': {L: round(x, 3) for L, x in cn.items()}, 'deep lag': bl,
                                     'deep r': round(lags[bl], 3), 'expected': round(exp, 1),
                                     'bulge r': {L: round(x, 3) for L, x in cz.items()}, 'bulge lag': bz,
                                     'bulge deep r': round(lz[bz], 3)}
                    check('Look %s: a dash of light born at the start of the glass cables on the kick\'s attack (r '
                          '%.2f at 0 frames)' % (k, cn[0]), cn[0] >= 0.6 and cn[0] >= max(cn.values()) - 0.05, cn)
                    check('Look %s: racing down them - 7 m along it follows by %d frames (%.1f expected, r %.2f)' %
                          (k, bl, exp, lags[bl]), abs(bl - exp) <= 1.5 and lags[bl] >= 0.6)
                    check('Look %s: every kick a bulge at the start (r %.2f with the kick at 0 frames) travelling '
                          'down the bundle with its light (%d frames to 7 m, r %.2f)' % (k, cz[0], bz, lz[bz]),
                          cz[0] >= 0.8 and abs(bz - exp) <= 1.5 and lz[bz] >= 0.8)
                    # and it undulates on its own: with the music's motions off it still moves (the sway)
                    set_inputs(o, {'Sway': 0.7, 'Kick Wave': 0.0, 'Bass Swell': 0.0})
                    cs = [ev_at(o, f)[0] for f in range(D0, D0 + 12)]
                    mm = [float(np.abs(cs[i + 1] - cs[i]).mean()) for i in range(11)]
                    check('Look %s: undulates like cloth on its own, music or not (%.4f m a frame, least %.4f)' %
                          (k, float(np.mean(mm)), min(mm)), min(mm) > 1e-4)
                elif k == 'HOLO_TERRAIN':
                    LS, LF = float(inp['Speed (m/s)']), float(inp['Front'])
                    set_inputs(o, {'Kick Lift': 0.0, 'Beat Pulse': 0.0})    # (v31: on the whole land at once)
                    ahead_m = 12.0
                    lag_f = int(round(ahead_m / LS * fps))
                    front, ahead, light = [], [], []
                    for f in range(D0, D1 + lag_f):
                        c, at, _ay = ev_at(o, f)
                        land = at['mx_part'] < 0.5
                        y = c[:, 1]
                        front.append(band(at['mx_h'][land], y[land], LF - 0.6, LF + 0.6))
                        ahead.append(band(at['mx_h'][land], y[land], LF + ahead_m - 0.6, LF + ahead_m + 0.6))
                        light.append(band(at['mx_glow'][land], y[land], LF - 0.6, LF + 0.6))
                    front, ahead = np.array(front), np.array(ahead)
                    n_ = D1 - D0
                    rr = lagcorr(front[lag_f:lag_f + n_], ahead[:n_], range(-2, 3))
                    val['terrain'] = {'ahead vs front later': {L: round(x, 3) for L, x in rr.items()},
                                      'lag frames': lag_f}
                    check('Look %s: the song still to come is the land ahead - what is %g m ahead arrives under the '
                          'front %d frames later (r %.3f)' % (k, ahead_m, lag_f, rr[0]),
                          rr[0] >= 0.9 and rr[0] >= max(rr.values()) - 0.01, rr)
                    hits = (kick + float(inp['Snare Hits']) * snare)[seg]
                    cl = lagcorr(np.array(light[:n_]), hits)
                    val['terrain']['front light r'] = {L: round(x, 3) for L, x in cl.items()}
                    check('Look %s: the front flashes as the hits land (r %.2f at 0 frames)' % (k, cl[0]),
                          cl[0] >= 0.5 and cl[0] >= max(cl.values()) - 0.05, cl)
                    # the lows in the mountains at the sides, the highs on the valley floor
                    c, at, _ay = ev_at(o, FL)
                    land = at['mx_part'] < 0.5
                    ax_ = np.abs(c[land][:, 0])
                    hv = float(np.abs(at['mx_h'][land][ax_ < 3.0]).mean())
                    hm = float(at['mx_h'][land][(ax_ > 12.0) & (ax_ < 24.0)].mean())
                    check('Look %s: mountains at the sides (%.2f m) over a low valley the camera flies along '
                          '(%.2f m)' % (k, hm, hv), hm > 2.0 * hv)
                res['values']['sync ' + k] = val
                save()
            except Exception:
                res['errors'].append((k, traceback.format_exc()))
                check('Look %s builds' % k, False, traceback.format_exc()[-400:])
        save()

    # ================================================================== the presets
    if WHAT in ('all', 'presets', 'renders'):
        P = defaults.PRESETS
        check('the v30 presets are there (%d)' % len(V30_PRESETS), all(k in P for k in V30_PRESETS),
              [k for k in V30_PRESETS if k not in P])
        order = list(defaults.ORDER)
        badorder = [k for k, par in VARIANTS.items() if k in order and par in order and
                    not (order.index(par) < order.index(k) <= order.index(par) + 4)]
        check('each variation is listed right after the preset the note was on', not badorder, badorder)
        groups_ = {a_: ks for a_, ks in defaults.GROUPS}
        single, wrong_artist, badicon = [], [], []
        for k in V30_PRESETS:
            sp_ = P[k][4]
            if sp_.get('fx') or sp_.get('vfx') or sp_.get('hide') or sp_.get('env', 'VOID') != 'VOID' or \
                    not sp_.get('look'):
                single.append(k)
            rk = sp_['rig'] if isinstance(sp_['rig'], str) else sp_['rig'][0]
            if rigs.RIGS[rk][1] != P[k][1] or k not in groups_.get(P[k][1], []):
                wrong_artist.append((k, rk))
            if P[k][2] not in icons:
                badicon.append((k, P[k][2]))
        check('the v30 presets are one technique each (the Look alone in its light), in their artist\'s light, '
              'each with an icon', not single and not wrong_artist and not badicon, single, wrong_artist, badicon)
        for k in V30_PRESETS:
            try:
                t0 = time.time()
                defaults.apply(k, sc)
                dt = time.time() - t0
                spec = P[k][4]
                rk = spec['rig'] if isinstance(spec['rig'], str) else spec['rig'][0]
                objs = layers.layer_objects()
                bad = bad_drivers(all_drivers(list(envs.env_objects()) + objs + [sc]))
                sc.frame_set(FL)
                geo = all(len(ev(o)[0]) > 0 for o in objs)
                nan = any(np.isnan(ev(o)[0]).any() for o in objs)
                ok = (sc.get('mx_preset') == k and sc.get('mx_env') == 'VOID' and sc.get('mx_look') == spec['look']
                      and len(objs) > 0 and sc.get('mx_rig') == rk)
                lay = spec.get('layers') or {}
                lay = lay.get('*', lay) if isinstance(lay.get('*'), dict) else lay
                got = inputs_of(objs[0]) if objs else {}
                off = {n: (got.get(n), v) for n, v in lay.items() if not isinstance(v, dict) and n in got and
                       (abs(float(got[n]) - float(v)) > 1e-4 if isinstance(v, (int, float)) else got[n] != v)}
                res['timing']['preset ' + k] = round(dt, 2)
                check('preset %s: builds with its rig (%s, %.1f s), its inputs as it says, drivers valid, no NaN' %
                      (k, rk, dt), ok and not bad and geo and not nan and not off and
                      not [n for n in lay if n not in got], sc.get('mx_look'), sc.get('mx_rig'), bad[:2], off)
            except Exception:
                res['errors'].append((k, traceback.format_exc()))
                check('preset %s' % k, False, traceback.format_exc()[-400:])
        save()

    # ================================================================== renders
    if WHAT in ('all', 'renders'):
        sc.render.resolution_percentage = PCT
        sc.eevee.taa_render_samples = 16
        for k in V30_PRESETS:
            try:
                defaults.apply(k, sc)
                sc.frame_set(FL)
                sc.render.filepath = os.path.join(OUT, 'preset_%s.png' % k)
                t0 = time.time()
                bpy.ops.render.render(write_still=True)
                res['timing']['render ' + k] = round(time.time() - t0, 2)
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
