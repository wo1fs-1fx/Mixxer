"""Background test for v31: the round-4 notes on the review sheet, more of Ducky 3D's tutorials, the gallery.

Checks the groups v31 added or changed build with every link valid (the Wavy Tiles; the Cable Bundle, Isoline Terrain
and HUD Tunnel v2; the Data Bloom v3; the Greeble Tube and Ring Tunnel v3; the Lattice Tunnel and Hyperspace v2); the
registries (the two new Looks under Ducky 3D, their surface, the three dropped presets gone, the ten new ones there,
icons); what each note asked for, measured: the light in sight on the beat (the cables' dashes and bulge appear in
view on the hit, every HUD wall in sight lit by the same moment, the isolines brightening and the land jumping on the
hit as it plays), the cables smoother (more points and sides, the bulge eased), Data Wisp's light standing still while
its strands move (the push leaving the core on the hit and reaching the tips later), Greeble Pulse's bricks shifting on
the beat while the blocks stand still; the variants (the HUD flown through, the storm's lightning lights and jagged
bolts, the isoline tunnel curled round the axis, the canyon, the lattice wrung back and forth on the beat, the ring
tunnel turning a corner and climbing one, the fog); the Wavy Tiles on a real song (tiles, the glowing few, more on the
kick, the ripple starting under the camera on the hit); every v31 preset (no NaN, every driver simple, its cost a
frame); the gallery's filters and the Studio library's Presets and Looks sections; the packed runtime (test_pack.py).

Blender -b --factory-startup --python bl_v31.py -- <src> <analysis_dir> <out_dir> [render_pct] [what]
what: all (default) | build | sheet | variants | tiles | presets | gallery | renders. The analysis folder is copied.
Writes result.json (and v31_<KEY>.png with renders).
"""
import json
import math
import os
import shutil
import subprocess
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
NEW_GROUPS = {'MX WavyTiles': 1}
CHANGED = {'MX CableBundle': 2, 'MX HoloTerrain': 2, 'MX HudTunnel': 2, 'MX DataBloom': 3, 'MX GreebleTube': 3,
           'MX RingTunnel': 3, 'MX LatticeTunnel': 2, 'MX Hyperspace': 2}
NEW31 = ['WAVY_TILES', 'ISO_TUNNEL']
DROPPED = ['DK_GLITCHWARP', 'DK_GREEBLESHIFT', 'DK_HYPEREMBER']
ADDED = {'DK_LATTICETWIST': 'DK_LATTICEICE', 'DK_HYPERSTORM': 'DK_HYPERCLOUD', 'DK_RINGCORNERS': 'DK_RINGRUSH',
         'DK_RINGLOOP': 'DK_RINGRUSH', 'DK_RINGFOG': 'DK_RINGRUSH',
         'DK_ISOTUNNEL': 'DK_ISOLINES', 'DK_ISOCANYON': 'DK_ISOLINES', 'DK_WAVYTILES': None, 'DK_TILESURGE': None}
CHANGED_PRESETS = ['DK_CABLES', 'DK_CABLEWAVE', 'DK_HUDTUNNEL', 'DK_HUDOPEN', 'DK_ISOLINES', 'DK_DATAWISP',
                   'DK_GREEBLEPULSE']
V31_PRESETS = list(ADDED) + CHANGED_PRESETS


def log(*a):
    print('MXV31', *a, flush=True)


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
        if a.name.startswith('mx_') and a.data_type == 'FLOAT' and a.domain in ('POINT', 'FACE'):
            v = np.empty(len(a.data), np.float32)
            a.data.foreach_get('value', v)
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


try:
    import mixxer
    mixxer.register()
    from mixxer import addon, bake, defaults, gallery, paths, shotlib
    from mixxer.viz import envs, groups, layers, materials, surfaces
    from mixxer.viz import looks_v31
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
    D0 = start + int(drop['start'] * fps)
    log('song', info.get('name'), 'loud', FL, 'quiet', FQ, 'drop', D0, 'fps', fps)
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
    vers = {n: getattr(groups.BUILDERS.get(n), 'version', None) for n in list(NEW_GROUPS) + list(CHANGED)}
    want = dict(NEW_GROUPS, **CHANGED)
    check('the v31 groups at their versions or later (%s)' % ', '.join('%s %s' % (n[3:], v) for n, v in want.items()),
          all((vers[n] or 0) >= v for n, v in want.items()) and
          all(bpy.data.node_groups[n].get('mx_version') == vers[n] for n in vers if bpy.data.node_groups.get(n)),
          vers)
    save()
    if WHAT == 'build':
        raise SystemExit

    # ================================================================== registries
    check('the v31 Looks: Wavy Tiles and Isoline Tunnel, each with its icon and a camera band',
          list(looks_v31.NEW) == NEW31 and all(k in layers.LOOKS and k in layers.CAM_BAND and
                                               layers.LOOKS[k][2] in icons for k in NEW31), looks_v31.NEW)
    dk = dict(layers.LOOK_GROUPS).get('Ducky 3D', [])
    check('the v31 Looks are listed under Ducky 3D, after his v30 ones', all(k in dk for k in NEW31) and
          min(dk.index(k) for k in NEW31) > dk.index('HOLO_TERRAIN'), dk[-4:])
    kinds = [k for k, _l, _d in surfaces.KINDS]
    check('the Wavy Tiles surface is on the Surface menu', 'WAVYTILES' in kinds and 'WAVYTILES' in surfaces.BUILDERS)
    check('the three presets dropped in round 4 are gone (Glitch Warp, Greeble Shift, Hyperspace Ember)',
          not any(k in defaults.PRESETS for k in DROPPED) and
          not any(k in ks for _a, ks in defaults.GROUPS for k in DROPPED))
    order = defaults.ORDER
    placed = [k for k, parent in ADDED.items() if parent and order.index(k) <= order.index(parent)]
    check('the ten new presets are there, each after the one its note was written on, icons valid',
          all(k in defaults.PRESETS for k in ADDED) and not placed and
          all(defaults.PRESETS[k][2] in icons for k in ADDED), placed)
    check('%d presets, %d Looks in the panel' % (len(defaults.PRESETS), sum(len(k) for _t, k in layers.LOOK_GROUPS)),
          len(defaults.PRESETS) >= 72)          # (73 in v31; v32 drops one and adds its own)

    class _M:
        def __init__(self):
            self.ops = []
            self.layout = self

        def operator(self, idname, text='', **k):
            self.ops.append(text)
            return type('Op', (), {})()

        def label(self, **k):
            pass

        def separator(self, **k):
            pass

        def menu(self, *a, **k):
            pass
    m_ = _M()
    addon.MIXXER_MT_looks.draw(m_, bpy.context)
    check('the v31 Looks are on the Looks menu', all(layers.LOOKS[k][0] in m_.ops for k in NEW31))
    save()

    # ================================================================== round 4: on the beat
    if WHAT in ('all', 'sheet'):
        envs.apply_env('VOID')
        # ---- the cables: the light born at Light From (in view): the dash and the bulge appear on the hit
        try:
            defaults.apply('DK_CABLES', sc)
            o = first_layer()
            inp = inputs_of(o)
            check('Cable Bundle smoother (%d points a cable, %d sides) and its light born %.1f m along, in view' % (
                inp['Points'], inp['Tube Sides'], inp['Light From']),
                inp['Points'] >= 400 and inp['Tube Sides'] >= 10 and 5.0 <= inp['Light From'] <= 9.0)

            def in_view(f):
                co, at, _fc = ev_at(o, f)
                dom, g = at['mx_glow']
                vis = np.abs(co[:, 0]) < 3.5
                return float(g[vis].mean())
            rows = {}
            for frm in (0.0, inp['Light From']):
                set_inputs(o, {'Light From': frm})
                rows[frm] = [in_view(FL + d) for d in range(-2, 13)]
            r0, r7 = np.array(rows[0.0]), np.array(rows[inp['Light From']])
            # (the dashes in view: their light at the hit and the next frame against the two frames before it)
            g7 = r7[2:4].mean() - r7[:2].mean()
            g0 = r0[2:4].mean() - r0[:2].mean()
            late0 = int(np.argmax(r0[2:])) if r0.std() > 1e-6 else -1
            res['values']['cables in view'] = {'from 0': [round(x, 3) for x in r0], 'from': [round(x, 3) for x in r7]}
            check('the cables\' dashes appear in view on the hit (the light in view +%.3f on the hit, born in view; '
                  '+%.3f when born off-frame, its peak %d frames late)' % (g7, g0, late0), g7 > 0.0 and g7 > g0)
            # the bulge eased: how sharply the bundle bends at the bulge's front, with and without Bulge Soft
            set_inputs(o, {'Light From': inp['Light From']})

            def kink(soft):
                # (the tubes' vertices: a ring of Sides round each point, cable by cable - their rings' middles are
                # the cables' lines; the sharpest bend is the largest second difference of z along one)
                set_inputs(o, {'Bulge Soft': soft, 'Sway': 0.0, 'Kick Wave': 0.4})
                co = ev_at(o, FL + 2)[0]
                ii = inputs_of(o)
                n_c, p_, s_ = int(ii['Cables']), int(ii['Points']), int(ii['Tube Sides'])
                c = co[:n_c * p_ * s_].reshape(n_c, p_, s_, 3).mean(2)
                return float(np.abs(np.diff(c[..., 2], 2, axis=1)).max())
            k0, k3 = kink(0.0), kink(3.0)
            set_inputs(o, {'Bulge Soft': inp['Bulge Soft'], 'Sway': inp['Sway'], 'Kick Wave': inp['Kick Wave']})
            res['values']['bulge kink'] = {'sharp': k0, 'soft 3': k3}
            check('the kick\'s bulge eased (the sharpest bend %.4f against %.4f unsoftened)' % (k3, k0), k3 <= k0)
        except Exception:
            res['errors'].append(('cables', traceback.format_exc()))
            check('cables on the beat', False, traceback.format_exc()[-400:])
        save()

        # ---- the HUD: every wall in sight lit by the moment itself (one moment for all of them)
        try:
            for key, frm_want in (('DK_HUDTUNNEL', 24.0), ('DK_HUDOPEN', 40.0)):     # (v32: HUD Fly-Through dropped)
                defaults.apply(key, sc)
                o = first_layer()
                inp = inputs_of(o)
                co, at, fc = ev_at(o, FL)
                dom, hit = at['mx_hit']
                ys = fc[:, 1] if dom == 'FACE' else co[:, 1]
                frm = float(inp['Light From'])
                near = (ys > 0.5) & (ys < frm - 1.0)
                vals = hit[near]
                spread = float(vals.max() - vals.min()) if len(vals) else -1.0
                res['values']['hud ' + key] = {'from': frm, 'walls in sight': int(near.sum()), 'spread': spread,
                                              'hit': float(vals.mean()) if len(vals) else 0.0}
                check('%s: every wall within %.0f m lit by the same moment (the hit spread %.4f over them)' % (
                    key, frm, spread), abs(frm - frm_want) < 1e-3 and len(vals) and spread < 1e-3)
            if 'DK_HUDTHROUGH' in defaults.PRESETS:       # (v32: dropped in round 5 - its place taken by HUD Gates)
                defaults.apply('DK_HUDTHROUGH', sc)
                inp = inputs_of(first_layer())
                check('HUD Fly-Through: the walls reach the camera (Near Fade %.2f m) and come every %.1f m' % (
                    inp['Near Fade'], inp['Spacing']), inp['Near Fade'] <= 0.3 and inp['Spacing'] <= 6.0)
        except Exception:
            res['errors'].append(('hud', traceback.format_exc()))
            check('HUD on the beat', False, traceback.format_exc()[-400:])
        save()

        # ---- the isolines: the lines in sight brighten and the land jumps on the hit as it plays
        try:
            defaults.apply('DK_ISOLINES', sc)
            o = first_layer()
            inp = inputs_of(o)

            def glow_z(f, pulse, lift):
                set_inputs(o, {'Beat Pulse': pulse, 'Kick Lift': lift})
                co, at, _fc = ev_at(o, f)
                return float(at['mx_glow'][1].mean()), float(co[:, 2].mean())
            g_on, z_on = glow_z(FL, inp['Beat Pulse'], inp['Kick Lift'])
            g_off, z_off = glow_z(FL, 0.0, 0.0)
            gq_on, zq_on = glow_z(FQ, inp['Beat Pulse'], inp['Kick Lift'])
            set_inputs(o, {'Beat Pulse': inp['Beat Pulse'], 'Kick Lift': inp['Kick Lift']})
            res['values']['isolines'] = {'glow hit': g_on, 'glow hit no pulse': g_off, 'glow quiet': gq_on,
                                         'z hit': z_on, 'z hit no lift': z_off, 'z quiet': zq_on}
            check('Isoline Terrain on the beat: on the hit the lines glow %.2f x as bright (Beat Pulse %.1f) and the '
                  'land stands %.2f m higher (Kick Lift %.1f)' % (g_on / max(g_off, 1e-6), inp['Beat Pulse'],
                                                                  z_on - z_off, inp['Kick Lift']),
                  g_on > 1.15 * g_off and z_on - z_off > 0.25 * inp['Kick Lift'])
        except Exception:
            res['errors'].append(('isolines', traceback.format_exc()))
            check('isolines on the beat', False, traceback.format_exc()[-400:])
        save()

        # ---- Data Wisp: the light stands still, the strands move
        try:
            defaults.apply('DK_DATAWISP', sc)
            o = first_layer()
            inp = inputs_of(o)
            check('Data Wisp: Light Motion %.1f, Push Travel %.1f, Hit Whip %.2f' % (
                inp['Light Motion'], inp['Push Travel'], inp['Hit Whip']),
                inp['Light Motion'] == 0.0 and inp['Push Travel'] == 1.0 and inp['Hit Whip'] > 0.0)

            def overlap(lm):
                # the lit stretches of the fibres in two frames 3 apart: how many of them are the same (1: the light
                # stood still; it moves out along the fibres, the overlap drops)
                set_inputs(o, {'Light Motion': lm, 'Pulse Glow': 0.0})
                a = ev_at(o, FQ)[1]['mx_glow'][1]
                b = ev_at(o, FQ + 3)[1]['mx_glow'][1]
                if a.shape != b.shape or a.max() <= 0 or b.max() <= 0:
                    return -1.0
                la, lb = a > 0.1 * a.max(), b > 0.1 * b.max()
                return float((la & lb).sum()) / max(float((la | lb).sum()), 1.0)
            s_still, s_move = overlap(0.0), overlap(1.0)
            set_inputs(o, {'Light Motion': 0.0, 'Pulse Glow': inp['Pulse Glow']})
            res['values']['wisp light'] = {'still': s_still, 'moving': s_move}
            check('Data Wisp\'s light stands still (%.0f%% of its lit stretches the same three frames later, %.0f%% '
                  'when it runs out along the fibres)' % (100 * s_still, 100 * s_move), s_still > 0.8 and
                  s_still > s_move + 0.1)
            # the strands move: the push leaves the core on the hit and reaches the tips later
            c_prev = ev_at(o, FL - 2)[0]
            rr = np.linalg.norm(c_prev, axis=1)
            inner, outer = rr < np.percentile(rr, 30), rr > np.percentile(rr, 85)
            mi, mo = [], []
            for d in range(-1, 10):
                c = ev_at(o, FL + d)[0]
                if c.shape != c_prev.shape:
                    break
                mv = np.linalg.norm(c - c_prev, axis=1)
                mi.append(float(mv[inner].mean()))
                mo.append(float(mv[outer].mean()))
                c_prev = c
            pi_, po_ = int(np.argmax(mi)), int(np.argmax(mo))
            res['values']['wisp motion'] = {'inner': mi, 'outer': mo}
            check('Data Wisp\'s strands move with the hit, the push running out along them (fastest near the core %d '
                  'frames after the hit, at the tips %d)' % (pi_ - 1, po_ - 1), max(mo) > 1e-4 and po_ >= pi_)
        except Exception:
            res['errors'].append(('wisp', traceback.format_exc()))
            check('Data Wisp', False, traceback.format_exc()[-400:])
        save()

        # ---- Greeble Pulse: the bricks shift on the beat, the blocks stand still
        try:
            defaults.apply('DK_GREEBLEPULSE', sc)
            o = first_layer()
            inp = inputs_of(o)
            # (v33, round 6: "can we have the individual tiles move uniquely a bit more?" - each block shifts at its
            # own moment now, 'Shift Spread'; checked here at 0, the v31 mechanism; bl_v33 checks the spread)
            set_inputs(o, {'Speed (tiles per beat)': 0.0, 'Hit Shift': 0.0, 'Shift Spread': 0.0})
            bi = np.nonzero(np.diff(np.floor(beat[i1:i1 + 8 * fps])) > 0)[0]
            fa = start + i1 + int(bi[1]) + 1                            # just after a beat
            fb = start + i1 + int(bi[2]) - 1                            # just before the next
            fc_ = start + i1 + int(bi[2]) + 4                           # into the one after
            a, b, c = ev_at(o, fa)[0], ev_at(o, fb)[0], ev_at(o, fc_)[0]
            same_n = a.shape == b.shape == c.shape
            hold = float(np.abs(b - ev_at(o, fb - 1)[0]).max()) if same_n else -1.0
            shift = float(np.abs(c - b).max()) if same_n else -1.0
            # the blocks still: the middle of all the vertices (their mean) hardly moves while the bricks do
            centre = float(np.abs(c.mean(0) - b.mean(0)).max()) if same_n else -1.0
            set_inputs(o, {'Speed (tiles per beat)': inp['Speed (tiles per beat)'], 'Hit Shift': inp['Hit Shift'],
                           'Shift Spread': inp.get('Shift Spread', 0.0)})
            res['values']['greeble'] = {'hold': hold, 'shift': shift, 'centre': centre, 'verts': len(a)}
            check('Greeble Pulse: the same mesh every frame (%d vertices), its bricks still between beats (%.4f m) '
                  'and shifting on the next (%.3f m), the blocks themselves in place (their middle moves %.4f m)' % (
                      len(a), hold, shift, centre),
                  same_n and hold < 0.01 and shift > 0.05 and centre < 0.1 * shift and inp['Shape Shift'] > 0 and
                  inp['Spin (turns per bar)'] == 0.0)
        except Exception:
            res['errors'].append(('greeble', traceback.format_exc()))
            check('Greeble Pulse', False, traceback.format_exc()[-400:])
        save()

    # ================================================================== round 4: the variants
    if WHAT in ('all', 'variants'):
        try:
            # the storm: lightning lights in the clouds on the kick and the snare, jagged bolts among the streaks
            defaults.apply('DK_HYPERSTORM', sc)
            bolts = [o for o in bpy.data.objects if o.type == 'LIGHT' and 'Bolt' in o.name]
            fx = [fc.driver.expression for o in bolts for _i, fc in drivers_of(o.data)]
            check('Hyperspace Storm: %d lightning lights in the clouds, flashing on the kick and the snare' % len(bolts),
                  len(bolts) == 3 and all('kick' in e or 'snare' in e for e in fx))
            o = first_layer()
            co0 = ev_at(o, FL)[0]
            set_inputs(o, {'Bolts': 0.0})
            co1 = ev_at(o, FL)[0]
            set_inputs(o, {'Bolts': 0.12})
            off = float(np.abs(co0 - co1).max()) if co0.shape == co1.shape else -1.0
            check('Hyperspace Storm: its bolts zig-zag off the streaks\' lines (up to %.2f m)' % off, off > 0.05)
            # the isoline tunnel: the land curled round the axis
            defaults.apply('DK_ISOTUNNEL', sc)
            o = first_layer()
            inp = inputs_of(o)
            co = ev_at(o, FL)[0]
            r = np.hypot(co[:, 0], co[:, 2])
            rw = inp['Width'] / (2 * math.pi)
            check('Isoline Tunnel: the land curled into a tunnel round you (its points %.1f to %.1f m from the axis, '
                  'the round %.1f m)' % (r.min(), r.max(), rw), inp['Wrap'] == 1.0 and r.max() < rw + 2.0 and
                  r.min() > 0.5 and r.max() - r.min() > 1.0)
            # the lattice twist: wrung one way on a beat and back on the next
            defaults.apply('DK_LATTICETWIST', sc)
            o = first_layer()
            inp = inputs_of(o)
            bi = np.nonzero(np.diff(np.floor(beat[i1:i1 + 8 * fps])) > 0)[0]
            turns = []
            for fb_ in (start + i1 + int(bi[1]) + 6, start + i1 + int(bi[2]) + 6):
                set_inputs(o, {'Beat Twist': 1e-5, 'Kick Twist': 0.0})        # (still realized: the same mesh)
                sc.frame_set(fb_ + 1)
                a = ev_at(o, fb_)[0]
                set_inputs(o, {'Beat Twist': inp['Beat Twist'], 'Kick Twist': inp['Kick Twist']})
                sc.frame_set(fb_ + 1)
                b = ev_at(o, fb_)[0]
                far = (a[:, 1] > 30.0) & (np.hypot(a[:, 0], a[:, 2]) > 1.0)
                d_ = (np.degrees(np.arctan2(b[far, 2], b[far, 0]) - np.arctan2(a[far, 2], a[far, 0])) + 180.0) \
                    % 360.0 - 180.0 if a.shape == b.shape and far.any() else np.zeros(1)
                turns.append(float(np.median(d_)))
            hz = next((o_ for o_ in bpy.data.objects if 'Haze' in o_.name and o_.get('mx_rig')), None)
            check('Lattice Twist: the far end wrung %.1f deg on one beat and %.1f on the next (back the other way), '
                  'in fog' % tuple(turns), abs(turns[0]) > 3.0 and abs(turns[1]) > 3.0 and turns[0] * turns[1] < 0
                  and hz is not None and hz.get('cloud_flow', 0) > 0)
            # the ring corners: mid-corner the rings stand turned off the axis; Ring Loop climbs instead
            for key, ax in (('DK_RINGCORNERS', 0), ('DK_RINGLOOP', 2)):
                defaults.apply(key, sc)
                o = first_layer()
                inp = inputs_of(o)
                sp, ls, rc = inp['Speed (rings per beat)'] * inp['Spacing'], inp['Straight'], inp['Corner Radius']
                cb = float(inp.get('Corner Every (beats)', 0.0) or 0.0)
                if cb > 0.001:                       # (v32: the corners on the beat - the first Turn Beats of each
                    tb = min(max(float(inp['Turn Beats']), 0.05), 0.9 * cb)     # Corner Every beats)
                    lb = np.mod(beat, cb)
                    cand = np.nonzero((lb > 0.35 * tb) & (lb < 0.65 * tb))[0]
                else:
                    seg = ls + rc * math.pi / 2
                    s_ = beat * sp
                    tt = np.mod(s_, seg)
                    cand = np.nonzero((tt > ls + 0.5 * rc) & (tt < ls + 1.2 * rc))[0]
                f = start + int(cand[0]) if len(cand) else FL
                co = ev_at(o, f)[0]
                off_ax = float(np.percentile(np.abs(co[:, ax]), 99))
                other = float(np.percentile(np.abs(co[:, 2 - ax]), 99))
                check('%s: mid-corner the tunnel turns %s (the rings reach %.1f m off its line that way, %.1f the '
                      'other)' % (key, 'to the side' if ax == 0 else 'upward', off_ax, other),
                      off_ax > 1.5 * other and off_ax > 5.0)
            defaults.apply('DK_RINGFOG', sc)
            hz = bpy.data.objects.get('MX_Rig_Haze') or next((o for o in bpy.data.objects if 'Haze' in o.name and
                                                               o.get('mx_rig')), None)
            check('Ring Fog: clouds in the air', hz is not None and hz.get('cloud_flow', 0) > 0)
            defaults.apply('DK_ISOCANYON', sc)
            inp = inputs_of(first_layer())
            mat = layers.get_input(layers.viz_mod(first_layer()), 'Material')
            kl, kg = materials.knob(mat, 'MX Lines'), materials.knob(mat, 'MX Glow')
            check('Isoline Canyon: a narrow, deep valley flown fast, its steep walls\' lines sparser and dimmer (%.1f '
                  'a metre, glow %.1f) so they don\'t bloom into a white sheet' % (kl.default_value, kg.default_value),
                  inp['Valley'] < 8.0 and inp['Relief'] > 5.0 and inp['Speed (m/s)'] > 6.0 and
                  kl.default_value < 2.0 and kg.default_value <= 1.0)
        except Exception:
            res['errors'].append(('variants', traceback.format_exc()))
            check('the variants', False, traceback.format_exc()[-400:])
        save()

    # ================================================================== the Wavy Tiles on the song
    if WHAT in ('all', 'tiles'):
        try:
            defaults.apply('DK_WAVYTILES', sc)
            o = first_layer()
            inp = inputs_of(o)
            co, at, fc = ev_at(o, FL)
            n_tiles = int(inp['Columns']) * int(inp['Rows']) * 2
            nf = len(fc)
            check('Wavy Tiles: %d tiles, floor and ceiling, each a slab (%d faces: 5 a tile), no NaN' % (
                n_tiles, nf), nf == 5 * n_tiles and not np.isnan(co).any())
            _d, glow = at['mx_glow']
            lit = float((glow > 1e-3).mean())

            def lit_share(f):
                return float((ev_at(o, f)[1]['mx_glow'][1] > 1e-3).mean())
            lq, ll = lit_share(FQ), lit_share(FL)
            res['values']['tiles lit'] = {'quiet': lq, 'loud': ll}
            check('Wavy Tiles: a sparse few glow between the hits (%.1f%% of the faces), more on the kick (%.1f%%)' % (
                100 * lq, 100 * ll), 0.0 < lq < 0.2 and ll > lq)
            # the ripple starts under the camera on the hit: the tiles right under you stand higher in the frames
            # of the hit than they would without it
            def near_z(f, rv):
                set_inputs(o, {'Swell': 0.0, 'Kick Ripple': rv, 'Speed (tiles per beat)': 0.0})
                sc.frame_set(f + 20)                                      # (a frame change: evaluated anew)
                c_ = ev_at(o, f)[0]
                near = (np.hypot(c_[:, 0], c_[:, 1]) < 2.0) & (c_[:, 2] < 0)
                return float(c_[near, 2].mean())
            rises = [near_z(FL + d, inp['Kick Ripple']) - near_z(FL + d, 0.0) for d in range(0, 4)]
            set_inputs(o, {'Swell': inp['Swell'], 'Kick Ripple': inp['Kick Ripple'],
                           'Speed (tiles per beat)': inp['Speed (tiles per beat)']})
            res['values']['ripple'] = rises
            check('Wavy Tiles: every kick lifts the tiles right under you as it lands (%.2f m on average over the '
                  'hit\'s first frames, Kick Ripple %.1f)' % (float(np.mean(rises)), inp['Kick Ripple']),
                  float(np.mean(rises)) > 0.15 * inp['Kick Ripple'])
            del lit
        except Exception:
            res['errors'].append(('tiles', traceback.format_exc()))
            check('Wavy Tiles', False, traceback.format_exc()[-400:])
        save()

    # ================================================================== every v31 preset on the song
    if WHAT in ('all', 'presets', 'renders'):
        bad_all = {}
        for key in V31_PRESETS:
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
                if bad:
                    bad_all[key] = bad[:3]
                res['timing'][key] = {'apply': round(ta, 2), 'frame': round(min(tt), 3)}
                check('%s builds on the song (%d visualizers, %.2f s, %.3f s a frame here), no NaN, every driver '
                      'simple' % (key, len(objs), ta, min(tt)), objs and not nan and not bad, bad[:2])
                if WHAT == 'renders':
                    sc.render.resolution_percentage = PCT
                    sc.eevee.taa_render_samples = 16
                    try:
                        sc.render.image_settings.media_type = 'IMAGE'
                    except Exception:
                        pass
                    sc.render.image_settings.file_format = 'PNG'
                    sc.frame_set(FL)
                    sc.render.filepath = os.path.join(OUT, 'v31_%s.png' % key)
                    bpy.ops.render.render(write_still=True)
            except Exception:
                res['errors'].append((key, traceback.format_exc()))
                check('%s builds' % key, False, traceback.format_exc()[-300:])
            save()

    # ================================================================== the gallery
    if WHAT in ('all', 'gallery'):
        try:
            gal = bpy.context.window_manager.mixxer_gallery
            gal.artist, gal.section, gal.search = 'ALL', 'ALL', ''
            n_p, n_l = len(gallery.preset_keys(gal)), len(gallery.look_keys(gal))
            gal.search = 'storm'
            hits = gallery.preset_keys(gal)
            gal.search = ''
            gal.artist = 'HUDs'                    # (v32: the filter is by kind, round 5)
            from mixxer import kinds
            cgm = gallery.preset_keys(gal)
            gal.artist = 'ALL'
            check('the gallery lists every preset (%d) and Look (%d), finds by words (storm: %s) and by kind' % (
                n_p, n_l, hits), n_p == len(defaults.PRESETS) and n_l >= 70 and 'DK_HYPERSTORM' in hits and
                cgm and all(kinds.preset_kind(k) == 'HUDS' for k in cgm))
            have = [k for k in defaults.PRESETS if gallery.has_thumb('presets', k)]
            have_l = [k for k in layers.LOOKS if gallery.has_thumb('looks', k)]
            listed = list(dict.fromkeys(k for _t, ks in layers.LOOK_GROUPS for k in ks if k in layers.LOOKS))
            res['values']['thumbs'] = {'presets': len(have), 'looks': len(have_l)}
            if os.path.isdir(gallery.THUMBS):
                # (in the tree since v31: every preset and every listed Look has its strip, 16 frames side by side)
                miss = [k for k in defaults.PRESETS if k not in have] + [k for k in listed if k not in have_l]
                bad = []
                for kind, ks in (('presets', have), ('looks', have_l)):
                    for k in ks:
                        im = bpy.data.images.load(gallery.strip_path(kind, k), check_existing=False)
                        if tuple(im.size) != (gallery.NF * 320, 180):
                            bad.append((k, tuple(im.size)))
                        bpy.data.images.remove(im)
                check('thumbnails: every preset (%d of %d) and listed Look (%d of %d) has its strip of %d frames' % (
                    len(have), len(defaults.PRESETS), len([k for k in listed if k in have_l]), len(listed),
                    gallery.NF), not miss and not bad, miss[:8], bad[:4])
            else:
                check('thumbnails: %d of %d presets, %d Looks (none in this tree)' % (
                    len(have), len(defaults.PRESETS), len(have_l)), True)
            sui = bpy.context.window_manager.mixxer_shot_ui
            sui.search = ''
            sui.style_artist, sui.look_section = 'ALL', 'ALL'
            sp = shotlib.style_items(sui, 'PRESETS')
            sl = shotlib.style_items(sui, 'LOOKS')
            secs_ = [k for k, _l in shotlib.SEC_ITEMS]
            check('the Studio library has Presets (%d) and Looks (%d) sections, their strips where the gallery\'s are'
                  % (len(sp), len(sl)), 'PRESETS' in secs_ and 'LOOKS' in secs_ and len(sp) == len(defaults.PRESETS)
                  and shotlib._path('P:DK_CABLES') == gallery.strip_path('presets', 'DK_CABLES'))
        except Exception:
            res['errors'].append(('gallery', traceback.format_exc()))
            check('the gallery', False, traceback.format_exc()[-400:])
        # the packed runtime: where paths.py looks (a fake app and home, in a plain Python)
        try:
            tp = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test_pack.py')
            r = subprocess.run([sys.executable, '-I', tp, SRC], capture_output=True, text=True, timeout=120)
            ok = 'ALL True' in r.stdout
            check('the packed runtime: the app\'s copy when yours lacks it, yours when you have it, its weights '
                  'linked into your runtime folder (test_pack.py)', ok, r.stdout.strip().splitlines()[-3:],
                  r.stderr[-300:])
            check('this tree runs without a packed runtime (BUNDLED %s)' % paths.BUNDLED, paths.BUNDLED is None
                  or os.path.isdir(paths.BUNDLED))
        except Exception:
            res['errors'].append(('pack', traceback.format_exc()))
            check('the packed runtime', False, traceback.format_exc()[-400:])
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
