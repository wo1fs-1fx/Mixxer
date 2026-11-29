"""Background test for v29: tunnels whose light the music drives down them, pieces lit from within, the Glitch Panels
iterated and the Core Ring's fixes.

Checks the v29 node groups (the nine new Looks' visualizers, the Glitch Panels v2, the Circuit v2, the Warp Tunnel's
own Start) build with every link valid and every menu's choices, and that an input key can't be used twice; the
registries (the new Looks in their sections with icons and camera bands, the Glitch kinds and the Core Ring from the
menus laid out as their Looks, every surface knob one kind, My Looks keeping every layer); each new Look on a real
song: geometry, no NaN, a loud and a quiet frame differ, every driver simple, exact when scrubbed, its cost a frame,
bl_v28's activity number, and each one's own proof of the music in it: in the tunnels the light at the front against
the hits on the frame of the hit and the light deeper in following it by depth / Light Speed (a delay line); in the
pieces lit from within the pulse born at the core racing out (Data Bloom, Gyroid Core) and the bass breathing the
sponge apart (Menger Lantern); the Glitch Looks flying at a constant speed from the tempo; every v29 preset (its Look
alone in its light, the tunnels' lights as their options say, the cores' light on the kick, every preset starting from
the house camera, the Core Ring without the board, tilted off the vertical, with a smooth camera); renders of them.

Blender -b --factory-startup --python bl_v29.py -- <src> <analysis_dir> <out_dir> [render_pct] [what]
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
NEW29 = ['GLITCH_GRID', 'GLITCH_WALL', 'GLITCH_TUNNEL', 'LATTICE_TUNNEL', 'STREAK_TUNNEL', 'HYPERSPACE',
         'GREEBLE_TUBE', 'RING_TUNNEL', 'HEX_TUNNEL', 'DATA_BLOOM', 'MENGER_LANTERN', 'GYROID_CORE']
GLITCH = ['GLITCH_PANELS', 'GLITCH_GRID', 'GLITCH_WALL', 'GLITCH_TUNNEL']
V29_PRESETS = ['DK_GLITCH', 'DK_GLITCHGRID', 'DK_GLITCHWALL', 'DK_GLITCHTUNNEL', 'DK_CORERING', 'DK_LATTICE',
               'DK_STREAK', 'DK_HYPER', 'DK_GREEBLE', 'DK_RINGTUNNEL', 'DK_HEX', 'DK_DATABLOOM', 'CGM_MENGER',
               'CGM_GYROID']
TUNNEL_PRESETS = ['DK_LATTICE', 'DK_STREAK', 'DK_HYPER', 'DK_GREEBLE', 'DK_RINGTUNNEL', 'DK_HEX']
CORE_PRESETS = ['DK_DATABLOOM', 'CGM_MENGER', 'CGM_GYROID']
# the DK_TUNNEL rig's lights when an option leaves them out (the Cable Throat's light)
TUNNEL_LIGHTS = (('Lens', 'lens', 40.0, '#3f6dff'), ('Ahead', 'ahead', 200.0, '#ff2a12'),
                 ('Far', 'far', 1200.0, '#ff3416'), ('Beacon', 'beacon', 0.0, '#ff5a3a'))


def log(*a):
    print('MXV29', *a, flush=True)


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
    at, ay, fy = {}, {}, None
    for a in me.attributes:
        if a.name.startswith('mx_') and a.data_type == 'FLOAT' and a.domain in ('POINT', 'FACE'):
            v = np.empty(len(a.data), np.float32)
            a.data.foreach_get('value', v)
            at[a.name] = v
            if a.domain == 'POINT':
                ay[a.name] = co[:, 1]
            else:
                if fy is None:
                    c = np.empty(len(me.polygons) * 3, np.float32)
                    me.polygons.foreach_get('center', c)
                    fy = c.reshape(-1, 3)[:, 1]
                ay[a.name] = fy
    e.to_mesh_clear()
    return co, at, ay


def ev_at(o, f):
    bpy.context.scene.frame_set(f)
    o.update_tag()
    return ev(o)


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
    """The light in a band of depth (y0 <= y < y1) of one attribute (mean or sum; 0 with nothing there)."""
    m = (ys >= y0) & (ys < y1)
    if not m.any():
        return 0.0
    return float(vals[m].mean() if how == 'mean' else vals[m].sum())


def house_state():
    from mixxer.viz import rigs
    return {'shown': {n: not bpy.data.objects[n].hide_render for n in rigs.HOUSE if bpy.data.objects.get(n)},
            'rig_objs': sorted(o.name for o in bpy.data.objects if o.name.startswith(rigs.PREFIX))}


try:
    import mixxer
    mixxer.register()
    from mathutils import Vector
    from mixxer import addon, bake, defaults, presets
    from mixxer.viz import envs, groups, layers, materials, nodes, rigs, surfaces
    from mixxer.viz import groups_v27c, groups_v29a, groups_v29b, groups_v29c
    from mixxer.viz import looks_v28b, looks_v29a, looks_v29b, looks_v29c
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
    beatp, beat = chan('ch_beat_pulse'), chan('ch_beat')
    secs = info.get('sections', [])
    drop = next((s for s in secs if s.get('drop_start') or s.get('label') == 'Drop'), secs[len(secs) // 2])
    i0 = int((drop['start'] + 2.0) * fps)
    FL = start + i0 + int(np.argmax(kick[i0:i0 + 5 * fps]))                     # on a kick in the first drop
    i1 = FL - start
    FQ = start + i1 - 12 + int(np.argmin(kick[i1 - 12:i1 - 2]))                 # between hits just before it
    FX_ = start + i1 + 3 * fps                                                    # somewhere else, for scrubbing
    D0, D1 = start + int(drop['start'] * fps), start + int((drop['start'] + 8.0) * fps)    # 8 s of the drop
    V0, V1 = start + int(10.0 * fps), start + int(18.0 * fps)                              # 8 s before it
    seg = slice(D0 - start, D1 - start)
    log('song', info.get('name'), 'loud', FL, 'quiet', FQ, 'drop', D0, D1)
    icons = set(bpy.types.UILayout.bl_rna.functions['label'].parameters['icon'].enum_items.keys())

    # ================================================================== the groups build clean
    names = (list(groups_v29a.BUILDERS) + list(groups_v29b.BUILDERS) + list(groups_v29c.BUILDERS) +
             ['MX GlitchPanels', 'MX Circuit', 'MX WarpTunnel'])
    for name in names:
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
    vers = {n: getattr(groups.BUILDERS.get(n), 'version', None) for n in names}
    check('every v29 group is registered with a version (the Glitch Panels and the Circuit at 2 or more, the Warp '
          'Tunnel at 2)', all(v is not None for v in vers.values()) and vers['MX GlitchPanels'] >= 2 and
          vers['MX Circuit'] >= 2 and vers['MX WarpTunnel'] == groups_v27c.VERSIONS['MX WarpTunnel'] == 2 and
          all(bpy.data.node_groups[n].get('mx_version') == vers[n] for n in names if bpy.data.node_groups.get(n)),
          vers)
    # an input key used twice wired one input to the other's nodes (the Gyroid's Bass Swell, the Warp Tunnel's
    # Start): the interface now refuses it
    tt = bpy.data.node_groups.new('MXT_Keys', 'GeometryNodeTree')
    g_ = nodes.Iface(tt)
    g_.inp('A', 'FLOAT', 0.0, key='K')
    try:
        g_.inp('B', 'FLOAT', 0.0, key='K')
        refused = False
    except ValueError:
        refused = True
    bpy.data.node_groups.remove(tt)
    check('an input key used twice in a group is refused when it is built', refused)
    save()
    if WHAT == 'build':
        raise SystemExit

    # ================================================================== registries
    N29 = list(looks_v28b.NEW29) + list(looks_v29a.NEW) + list(looks_v29b.NEW) + list(looks_v29c.NEW)
    check('the v29 Looks: twelve, each a kind with its icon and a camera band', sorted(N29) == sorted(NEW29) and
          all(k in layers.LOOKS and k in layers.CAM_BAND and k in layers.STYLES for k in N29) and
          all(layers.LOOKS[k][2] in icons for k in N29), N29)
    sect = {a_: list(ks) for a_, ks in layers.LOOK_GROUPS}
    dk, cg = sect.get('Ducky 3D', []), sect.get('CGMatter', [])
    gi = dk.index('GLITCH_PANELS') if 'GLITCH_PANELS' in dk else -1
    check('the Glitch Grid, Wall and Tunnel right after the Glitch Panels under Ducky 3D, his tunnels and the Data '
          'Bloom with him, the Menger Lantern and the Gyroid Core under CGMatter after his Shell Lantern',
          gi >= 0 and dk[gi:gi + 4] == GLITCH and
          all(k in dk for k in ('LATTICE_TUNNEL', 'STREAK_TUNNEL', 'HYPERSPACE', 'GREEBLE_TUBE', 'RING_TUNNEL',
                                'HEX_TUNNEL', 'DATA_BLOOM')) and
          'LANTERN' in cg and cg[cg.index('LANTERN') + 1:cg.index('LANTERN') + 3] == ['MENGER_LANTERN', 'GYROID_CORE'],
          dk, cg)

    class _M:
        def __init__(self):
            self.ops = []
            self.layout = self

        def operator(self, idname, text='', **k):
            self.ops.append(text)
            return type('Op', (), {})()
    m_ = _M()
    addon.MIXXER_MT_looks.draw(m_, bpy.context)
    check('the v29 Looks are on the Looks menu', all(layers.LOOKS[k][0] in m_.ops for k in N29),
          [k for k in N29 if layers.LOOKS[k][0] not in m_.ops])
    # the kinds that share a group come from any menu laid out as their Look
    lay = {}
    for k, want in (('GLITCH_GRID', {'Size': 0.33, 'Open Middle': True}), ('GLITCH_WALL', {'Layout': 'Wall'}),
                    ('GLITCH_TUNNEL', {'Layout': 'Tunnel', 'Light Speed': 90.0}),
                    ('CORE_RING', {'Layout': 'Ring', 'Board': False})):
        o_ = layers.add_layer(k)
        mo = layers.viz_mod(o_)
        got = {n: layers.get_input(mo, n) for n in want}
        lay[k] = got
        layers.remove_layer(o_)
        check('%s added from a menu comes laid out as its Look (%s)' % (k, ', '.join('%s %s' % kv for kv in
                                                                                      want.items())),
              all((abs(float(got[n]) - float(v)) < 1e-3) if isinstance(v, float) else got[n] == v
                  for n, v in want.items()), got)
    # the Glitch Panels v2: more detail on each panel (Detail 0 takes the HUD dressing away)
    o_ = layers.add_layer('GLITCH_PANELS')
    mo = layers.viz_mod(o_)
    sc.frame_set(FL)
    n1 = len(ev(o_)[0])
    layers.set_input(mo, 'Detail', 0.0)
    o_.update_tag()
    n0 = len(ev(o_)[0])
    layers.remove_layer(o_)
    check('Glitch Panels: the panels dressed with the HUD detail (%d points with it, %d without)' % (n1, n0),
          n1 > n0 + 1000)
    # the Warp Tunnel's Start is its own (it read the song's start frame: a song starting at frame 1001 put the
    # tunnel a kilometre away)
    o_ = layers.add_layer('WARP_TUNNEL')
    mo = layers.viz_mod(o_)
    s0 = float(layers.get_input(mo, 'Start'))
    sc.frame_set(FL)
    c0 = ev(o_)[0]
    layers.set_input(mo, 'Start', s0 + 3.0)
    o_.update_tag()
    c1 = ev(o_)[0]
    layers.remove_layer(o_)
    dy_ = float(c1[:, 1].mean() - c0[:, 1].mean()) if c0.shape == c1.shape and len(c0) else 0.0
    check('Warp Tunnel: its Start moves the whole tunnel (3 m further: %.3f m)' % dy_, abs(dy_ - 3.0) < 0.05)
    # a surface knob's name means one kind of knob (a number or a colour) on every surface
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
    # no see-through shadows on the v29 Looks' surfaces (they made Core Bloom take ~10 s a frame)
    caught, tsh = [], []
    for k in N29:
        try:
            layers.apply_look(k)
            objs = layers.layer_objects()
            for o in objs:
                mt = layers.get_input(layers.viz_mod(o), 'Material')
                if k not in GLITCH and mt is not None and getattr(mt, 'use_transparent_shadow', False):
                    tsh.append((k, mt.name))    # (the Glitch Looks keep the Phosphor's: no light where they fly)
            d_ = presets.capture(sc)
            if len(d_.get('layers') or []) != len(objs):
                caught.append((k, len(d_.get('layers') or []), len(objs)))
        except Exception as e:
            caught.append((k, str(e)[:120]))
    check('My Looks keep each of the v29 Looks (every layer captured)', not caught, caught)
    check('no see-through shadows on the v29 Looks lit by a light (the tunnels and the cores)', not tsh, tsh)
    save()

    # ================================================================== each new Look on the song
    if WHAT in ('all', 'looks'):
        envs.apply_env('VOID')
        ref = {'kick': kick, 'snare': snare, 'kick+snare': kick + 0.7 * snare, 'beat': beatp}
        for k in NEW29 + ['GLITCH_PANELS']:
            try:
                layers.apply_look(k)
                objs = layers.layer_objects()
                o = objs[0]
                mo = layers.viz_mod(o)
                inp = {i.name: layers.get_input(mo, i.name) for i in layers._iface_inputs(mo.node_group)}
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
                if k != 'GLITCH_PANELS':
                    check('Look %s: geometry, no NaN, the light attributes' % k, ok_geo and ok_attr)
                    check('Look %s: a loud and a quiet frame differ' % k, ok_diff)
                    check('Look %s: exact when scrubbed (%.0f ms a frame)' % (k, ms), ok_scrub)
                    bad = bad_drivers(all_drivers(objs))
                    check('Look %s: every driver valid and simple' % k, not bad, bad[:2])
                # one pass over 8 s of the drop: bl_v28's activity number and each Look's own measures
                LF = float(inp.get('Light From', 0.0))
                LS = float(inp.get('Light Speed', 0.0) or 0.0)
                glow, motion, prev = [], [], None
                S = {}                                   # series of this Look's own measures

                def put(name, v):
                    S.setdefault(name, []).append(v)
                for f in range(D0, D1):
                    c, at, ay = ev_at(o, f)
                    g = at.get('mx_glow')
                    v = at.get('mx_val')
                    glow.append(float((g * (v if v is not None and len(v) == len(g) else 1.0)).sum())
                                if g is not None else 0.0)
                    motion.append(float(np.abs(c - prev).mean()) if prev is not None and prev.shape == c.shape
                                  else 0.0)
                    prev = c
                    part = at.get('mx_part')
                    y = c[:, 1]
                    if k in ('LATTICE_TUNNEL', 'HYPERSPACE'):           # (Helper P's method: p_sync.py)
                        keep = ((part < 0.5) | (part > 1.5)) if k == 'LATTICE_TUNNEL' else (part < 0.5)
                        lt = at['mx_val'] * at['mx_glow']
                        put('near', band(lt[keep], y[keep], -1e9, LF + 6.0))
                        put('deep', band(lt[keep], y[keep], LF + 30.0, LF + 36.0))
                    elif k == 'STREAK_TUNNEL':
                        keep = part < 0.5
                        for cl, (sh, li) in (('white', ('mx_sw', 'mx_lw')), ('orange', ('mx_so', 'mx_lo')),
                                             ('blue', ('mx_sb', 'mx_lb'))):
                            lt = at[sh] * at[li]
                            put('near ' + cl, band(lt[keep], y[keep], -1e9, LF + 6.0))
                            put('deep ' + cl, band(lt[keep], y[keep], LF + 30.0, LF + 36.0))
                    elif k in ('GREEBLE_TUBE', 'RING_TUNNEL', 'HEX_TUNNEL'):   # (Helper Q's method: q_sync.py)
                        put('near', band(at['mx_glow'], ay['mx_glow'], LF - 3.0, LF + 1.5))
                        put('near hits', band(at['mx_kick'], ay['mx_kick'], LF - 3.0, LF + 1.5))
                        put('deep hits', band(at['mx_kick'], ay['mx_kick'], LF + 20.0, LF + 23.0))
                    elif k == 'GLITCH_TUNNEL':                       # (Helper G's method: g_final.py, object space)
                        w = np.abs(part) < 0.5
                        put('near', band((at['mx_glow'] * at['mx_val'])[w], y[w], 0.0, 2.0, 'sum'))
                        put('near hits', band(at['mx_kick'][w], y[w], 0.0, 2.0))
                        put('deep hits', band(at['mx_kick'][w], y[w], 20.0, 22.0))
                    elif k == 'DATA_BLOOM':                          # (Helper R's method: r_sync.py)
                        fib = part > 0.5
                        put('near', band(g[fib], at['mx_d'][fib], -1e9, 0.3, 'sum'))
                        put('deep', band(g[fib], at['mx_d'][fib], 1.2, 1.5, 'sum'))
                    elif k == 'GYROID_CORE':
                        put('near', band(g, at['mx_u'], 0.24, 0.34, 'sum'))
                        put('deep', band(g, at['mx_u'], 0.55, 0.65, 'sum'))
                    elif k == 'MENGER_LANTERN':
                        put('spread', float(np.linalg.norm(c - c.mean(0), axis=1).mean()))
                    if k in GLITCH:                                  # the wires' place along the flight
                        put('wires y', y[np.abs(part) < 0.5])
                    if len(objs) > 1:                                # the core layer's own light
                        put('core', float(ev(objs[1])[1]['mx_glow'].mean()))
                glow, motion = np.array(glow), np.array(motion)
                best = (-1.0, None, None, None)
                for an, act in (('light', glow), ('motion', motion)):
                    for rn, r in ref.items():
                        for L, cc in lagcorr(act, r[seg]).items():
                            if L in (0, 1) and cc > best[0]:
                                best = (cc, an, rn, L)
                vg = []
                for f in range(V0, V1, 4):
                    _c, at, _ay = ev_at(o, f)
                    g = at.get('mx_glow')
                    vg.append(float(g.sum()) if g is not None else 0.0)
                dg_ = [float(ev_at(o, f)[1].get('mx_glow', np.zeros(1)).sum()) for f in range(D0, D1, 4)]
                ratio = float(np.mean(dg_)) / max(float(np.mean(vg)), 1e-6)
                val = {'r': round(best[0], 3), 'of': best[1], 'with': best[2], 'lag': best[3],
                       'drop/verse': round(ratio, 2)}
                if k not in ('GLITCH_PANELS', 'MENGER_LANTERN'):     # (the sponge's music is the bass breathing
                    check('Look %s: the music in it - %s follows the %s (r %.2f at %s frames), drop / verse %.2f' %
                          (k, best[1], best[2], best[0], best[3], ratio), best[0] >= 0.3)    # it and its core: below)

                # ---- the delay line: the light at the front on the frame of the hit, deeper in it follows
                def delay_line(label, near, hits, lag_near, lag_deep, depth, speed):
                    cn = lagcorr(np.array(near), hits)
                    lags = lagcorr(np.array(lag_deep), np.array(lag_near), range(0, 25))
                    bl = max(lags, key=lags.get)
                    exp = depth / max(speed, 1e-6) * fps
                    val[label] = {'near r': {L: round(x, 3) for L, x in cn.items()}, 'deep lag': bl,
                                  'deep r': round(lags[bl], 3), 'expected': round(exp, 1)}
                    check('Look %s: %s at the front on the frame of the hit (r %.2f at 0 frames)' % (k, label, cn[0]),
                          cn[0] >= 0.6 and cn[0] >= max(cn.values()) - 0.05, cn)
                    check('Look %s: %s races down it - deeper in it follows by %d frames (%.1f expected, r %.2f)' %
                          (k, label, bl, exp, lags[bl]), abs(bl - exp) <= 2.0 and lags[bl] >= 0.5)
                hits = (kick + 0.7 * snare)[seg]
                if k in ('LATTICE_TUNNEL', 'HYPERSPACE'):
                    hp = (kick + float(inp.get('Snare', 0.7)) * snare)[seg]
                    delay_line('the light', S['near'], hp, S['near'], S['deep'], 33.0, LS)
                elif k == 'STREAK_TUNNEL':
                    for cl, ch_ in (('white', kick), ('orange', snare), ('blue', bass)):
                        delay_line('the %s streaks\' light (its %s)' % (cl, {'white': 'kick', 'orange': 'snare',
                                                                             'blue': 'bass'}[cl]),
                                   S['near ' + cl], ch_[seg], S['near ' + cl], S['deep ' + cl], 33.0, LS)
                elif k in ('GREEBLE_TUBE', 'RING_TUNNEL', 'HEX_TUNNEL'):
                    hq = (kick + float(inp.get('Snare Hits', 0.7)) * snare)[seg]
                    delay_line('the light', S['near'], hq, S['near hits'], S['deep hits'], 21.125, LS)
                elif k == 'GLITCH_TUNNEL':
                    delay_line('the wires\' light', S['near'], kick[seg], S['near hits'], S['deep hits'], 20.0, LS)
                elif k == 'DATA_BLOOM':
                    hd = (kick + float(inp.get('Snare Pulses', 0.7)) * snare)[seg]
                    delay_line('the pulse in the fibres', S['near'], hd, S['near'], S['deep'], 1.35, LS)
                elif k == 'GYROID_CORE':
                    sz, hs = float(inp.get('Size', 1.0)), float(inp.get('Heat Speed', 1.0))
                    delay_line('the heat in the walls', S['near'], kick[seg], S['near'], S['deep'],
                               (0.6 - 0.29) * sz, hs)
                elif k == 'MENGER_LANTERN':
                    cs = lagcorr(np.array(S['spread']), bass[seg])
                    sp_ = np.array(S['spread'])
                    val['spread vs bass'] = {L: round(x, 3) for L, x in cs.items()}
                    check('Look %s: the bass breathes the sponge apart on the frame (r %.2f at 0 frames, %.2f..%.2f m)'
                          % (k, cs[0], sp_.min(), sp_.max()), cs[0] >= 0.6 and cs[0] >= max(cs.values()) - 0.05, cs)
                if 'core' in S:                                      # the light at the heart blazes on the kick
                    cc_ = lagcorr(np.array(S['core']), kick[seg])
                    val['core vs kick'] = {L: round(x, 3) for L, x in cc_.items()}
                    check('Look %s: the core blazes on the kick, on its frame (r %.2f at 0 frames)' % (k, cc_[0]),
                          cc_[0] >= 0.8 and cc_[0] >= max(cc_.values()) - 0.05, cc_)
                # ---- the Glitch Looks fly at a constant speed from the tempo (the panels a beat)
                if k in GLITCH:
                    sp = float(inp['Spacing'])
                    ph = []
                    for yy in S['wires y']:
                        hg, ed = np.histogram(np.mod(yy, sp), bins=2000, range=(0.0, sp))
                        ph.append(ed[int(np.argmax(hg))] + sp / 4000.0)
                    ph = np.unwrap(np.array(ph) / sp * 2 * np.pi) / (2 * np.pi) * sp
                    dy = -np.diff(ph)
                    db = np.diff(beat[seg])
                    ok_ = db > 1e-6
                    mpb = dy[ok_] / db[ok_]
                    want = float(inp['Speed']) * sp
                    val['flight'] = {'m a beat': round(float(np.median(mpb)), 3), 'mean': round(float(mpb.mean()), 3),
                                     'spread (90%)': round(float(np.percentile(np.abs(mpb - want), 90)), 3),
                                     'expected': round(want, 3)}
                    check('Look %s: flies at a constant speed from the tempo - %.3f m a beat (%.3f expected), 90%% of '
                          'the frames within %.3f m' % (k, float(np.median(mpb)), want,
                                                       float(np.percentile(np.abs(mpb - want), 90))),
                          abs(float(np.median(mpb)) - want) <= 0.02 * want and
                          float(np.percentile(np.abs(mpb - want), 90)) <= 0.1 * want)
                res['values']['sync ' + k] = val
                save()
            except Exception:
                res['errors'].append((k, traceback.format_exc()))
                check('Look %s builds' % k, False, traceback.format_exc()[-400:])
        save()

    # ================================================================== the presets
    if WHAT in ('all', 'presets', 'renders'):
        P = defaults.PRESETS
        check('the v29 presets are there', all(k in P for k in V29_PRESETS), [k for k in V29_PRESETS if k not in P])
        dkp = next((ks for a_, ks in defaults.GROUPS if a_ == 'Ducky 3D'), [])
        cgp = next((ks for a_, ks in defaults.GROUPS if a_ == 'CGMatter'), [])
        single = []
        for k in V29_PRESETS:
            sp = P[k][4]
            if sp.get('fx') or sp.get('vfx') or sp.get('hide') or sp.get('env', 'VOID') != 'VOID' or not sp.get('look'):
                single.append(k)
        check('the v29 presets are one technique each: the Look alone in its light (no effects, no Visual FX, no set)',
              not single and all(k in dkp for k in V29_PRESETS if k.startswith('DK_')) and
              all(k in cgp for k in V29_PRESETS if k.startswith('CGM_')), single)
        for k in V29_PRESETS:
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
                geo = all(len(ev(o)[0]) > 0 for o in objs)
                ok = (sc.get('mx_preset') == k and sc.get('mx_env') == 'VOID' and sc.get('mx_look') == spec['look']
                      and len(objs) > 0 and sc.get('mx_rig') == rk and not st['shown'].get('L_Key_Top', True) and
                      not st['shown'].get('MX_Floor', True))
                res['timing']['preset ' + k] = round(dt, 2)
                check('preset %s: builds with its rig (%s), the house stage off (%.1f s), drivers valid' % (k, rk, dt),
                      ok and not bad and geo, sc.get('mx_env'), sc.get('mx_look'), sc.get('mx_rig'), bad[:2])
            except Exception:
                res['errors'].append((k, traceback.format_exc()))
                check('preset %s' % k, False, traceback.format_exc()[-400:])
        # the tunnels' lights as their options say: each light there with its colour and power or not there at all,
        # the haze as thick as it says (none when 0)

        def rig_lights_as_said(opts):
            wrong = []
            for nm, op, dW, dcol in TUNNEL_LIGHTS:
                W = float(opts.get(op + '_W', dW) or 0.0)
                o = bpy.data.objects.get(rigs.PREFIX + nm)
                if not W:
                    if o is not None:
                        wrong.append((nm, 'there'))
                    continue
                if o is None or o.type != 'LIGHT':
                    wrong.append((nm, 'missing'))
                    continue
                want = materials.lin(opts.get(op + '_color', dcol))
                if abs(float(o['base_W']) - W) > 1e-3 or max(abs(a - b) for a, b in zip(o.data.color, want)) > 1e-3:
                    wrong.append((nm, float(o['base_W']), tuple(round(x, 3) for x in o.data.color)))
            hz = float(opts.get('haze', 0.012) or 0.0)
            ho = bpy.data.objects.get(rigs.PREFIX + 'Haze')
            if (ho is None) != (not hz) or (ho is not None and abs(float(ho['base_density']) - hz) > 1e-6):
                wrong.append(('Haze', None if ho is None else float(ho['base_density']), hz))
            return wrong
        for k in TUNNEL_PRESETS:
            defaults.apply(k, sc)
            opts = P[k][4]['rig'][1]
            wr = rig_lights_as_said(opts)
            check('%s: the tunnel\'s lights and haze as its options say (%s)' % (k, ', '.join(
                '%s %g' % (nm, float(opts.get(op + '_W', dW) or 0.0)) for nm, op, dW, _c in TUNNEL_LIGHTS)),
                not wr, wr)
        rigs.apply('DK_TUNNEL', None)
        wr = rig_lights_as_said({})
        check('Tunnel Lights without options is the Cable Throat\'s light (lens 40 W, ahead 200 W, far 1200 W, haze)',
              not wr, wr)
        # the cores: the light inside each piece blazes on the kick, its power as the preset says, the core casting
        # no shadow, a whole number of watts fine
        for k in CORE_PRESETS:                  # (Ducky 3D's Core Light; CGMatter's own Lantern Light inside his)
            defaults.apply(k, sc)
            rk_, opts = P[k][4]['rig']
            lname, wkey = ('Lantern', 'lantern_W') if rk_ == 'CGM_LANTERN' else ('Core', 'core_W')
            core = bpy.data.objects.get(rigs.PREFIX + lname)
            objs = layers.layer_objects()
            noshadow = [o for o in objs if not o.visible_shadow]
            en = []
            for f in range(D0, D1):
                sc.frame_set(f)
                en.append(float(core.data.energy) if core is not None else 0.0)
            ce = lagcorr(np.array(en), kick[seg])
            res['values']['core light ' + k] = {L: round(x, 3) for L, x in ce.items()}
            check('%s: the light inside (%s) blazes on the kick (r %.2f at 0 frames), %g W, the core layer casting '
                  'no shadow, no floor' % (k, rigs.RIGS[rk_][0], ce[0], float(opts.get(wkey, 0))),
                  core is not None and ce[0] >= 0.9 and abs(float(core['base_W']) - float(opts[wkey])) < 1e-3 and
                  len(objs) == 2 and len(noshadow) == 1 and rigs.RIGS[rk_][1] == P[k][1] and
                  not any(o.name.startswith(rigs.PREFIX + 'Ground') for o in bpy.data.objects),
                  len(objs), len(noshadow), rk_)
        try:
            rigs.apply('DK_CORE', {'core_W': 1500})
            ok_int = abs(float(bpy.data.objects[rigs.PREFIX + 'Core']['base_W']) - 1500.0) < 1e-3
        except Exception:
            ok_int = False
            res['errors'].append(('int W', traceback.format_exc()))
        check('a rig\'s light takes a whole number of watts from a preset', ok_int)
        # the Glitch presets: the Looks in the black void with a thin haze down the flight
        for k, lk in (('DK_GLITCH', 'Row'), ('DK_GLITCHGRID', 'Row'), ('DK_GLITCHWALL', 'Wall'),
                      ('DK_GLITCHTUNNEL', 'Tunnel')):
            defaults.apply(k, sc)
            mo = layers.viz_mod(layers.layer_objects()[0])
            ho = bpy.data.objects.get(rigs.PREFIX + 'Haze')
            check('%s: laid out as %s, flown at a steady speed (Ease 1), in the black void with a thin haze' % (k, lk),
                  layers.get_input(mo, 'Layout') == lk and abs(float(layers.get_input(mo, 'Ease')) - 1.0) < 1e-6 and
                  sc.get('mx_rig') == 'DK_VOID' and ho is not None, layers.get_input(mo, 'Layout'))
        # every preset starts from the house camera: a knob the Look doesn't set is back at its default (the Core
        # Ring's camera high above, without punch or zoom, stayed behind)
        defaults.apply('DK_CORERING', sc)
        defaults.apply('DK_GLITCH', sc)
        cc = bpy.data.objects['MX_CamCtrl']
        dflt = {k_: d for k_, d, _lo, _hi, _de in stage.CAM_KNOBS}
        got = {k_: round(float(cc[k_]), 4) for k_ in ('height', 'punch', 'drop_zoom', 'drift')}
        check('every preset starts from the house camera (after the Core Ring: height, punch, drop zoom and drift '
              'back at their defaults)', all(abs(got[k_] - dflt[k_]) < 1e-4 for k_ in got), got)
        # the Core Ring: no board under it, the camera tilted off the vertical, no shake, punch or zoom, smooth
        defaults.apply('DK_CORERING', sc)
        ring = layers.layer_objects()[0]
        mo = layers.viz_mod(ring)
        sc.frame_set(FL)
        nv0 = len(ev(ring)[0])
        layers.set_input(mo, 'Board', True)
        ring.update_tag()
        nv1 = len(ev(ring)[0])
        layers.set_input(mo, 'Board', False)
        ring.update_tag()
        check('Core Ring: no board under it (%d points; %d with the board)' % (nv0, nv1), nv1 > nv0 and
              not layers.get_input(mo, 'Board'))
        cam = sc.camera
        tilt, steps, qp = [], [], None
        for f in range(D0, D1):
            sc.frame_set(f)
            q = cam.matrix_world.to_quaternion()
            d_ = cam.matrix_world.to_3x3() @ Vector((0.0, 0.0, -1.0))
            tilt.append(math.degrees(d_.angle(Vector((0.0, 0.0, -1.0)))))
            if qp is not None:                  # (a quaternion's angle runs 0..360: a small turn back reads ~360)
                a_ = math.degrees(qp.rotation_difference(q).angle)
                steps.append(min(a_, 360.0 - a_))
            qp = q
        knobs = {k_: round(float(cc[k_]), 3) for k_ in ('mode', 'height', 'shake', 'punch', 'drop_zoom')}
        res['values']['core ring camera'] = {'tilt': [round(min(tilt), 1), round(max(tilt), 1)],
                                             'max step': round(max(steps), 3), 'knobs': knobs}
        # (v30: the camera orbits the ring all the time, the kicks pushing it on - bl_v30 measures the orbit; here it
        # stays smooth: a few degrees a frame at most, no roll from a near-vertical camera)
        check('Core Ring: seen from above tilted %.0f-%.0f deg off the vertical, the camera turning at most %.2f deg a '
              'frame (no shake, punch or zoom)' % (min(tilt), max(tilt), max(steps)),
              10.0 <= min(tilt) and max(tilt) <= 30.0 and max(steps) < 4.0 and knobs['shake'] == 0.0 and
              knobs['punch'] == 0.0 and knobs['drop_zoom'] == 0.0, knobs)
        save()

    # ================================================================== renders
    if WHAT in ('all', 'renders'):
        sc.render.resolution_percentage = PCT
        sc.eevee.taa_render_samples = 16
        for k in V29_PRESETS:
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
