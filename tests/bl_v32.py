"""Background test for v32: the round-5 notes on the review sheet, the variants and fusions they asked for, two more
of Ducky 3D's tutorials, the presets by kind, the fly-through cameras and Preset Settings.

Checks the groups v32 added or changed build with every link valid (Crackle Plain, Shard Rings; the Ring Tunnel v4,
the Lattice and Hyperspace v3, the Wavy Tiles v2); the registries (the five new Looks under Ducky 3D with icons and
camera bands, the Crackle surface, HUD Fly-Through gone, the new presets each after the one it varies, every preset
and Look of a kind); what each note asked for, measured: Greeble Pulse without its glowing windows, the canyon without
its floor, the ring tunnel opaque with its corners on the beat, the tiles' CRT screens and HUD readouts, the storm's
CRT and dashes; the tutorials on a real song (the crackle's ring running out from the middle on the hit, the shards
broken away, pushed out on the kick and flashing a new few, the camera flying between the rings); every v32 preset
(no NaN, every driver simple, its cost a frame); the fly-through cameras (BPM Cameras in a tunnel: every key on the
tunnel camera's axis, the same times and cuts, rolls and lenses from the shots; outside with Fly-Through Inside off;
a Look that is looked at untouched); Preset Settings (every colour gathered, Hue / Saturation / Glow over all of them,
a colour changed by hand where the next turn starts, Reset; the terrain's customizer).

Blender -b --factory-startup --python bl_v32.py -- <src> <analysis_dir> <out_dir> [render_pct] [what]
what: all (default) | build | sheet | tutorials | presets | cameras | settings | renders. The analysis folder is copied.
Writes result.json (and v32_<KEY>.png with renders).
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
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', '_camstrip'))
res = {'errors': [], 'checks': {}, 'timing': {}, 'values': {}}
NEW_GROUPS = {'MX CracklePlain': 1, 'MX ShardRings': 1}
CHANGED = {'MX RingTunnel': 5, 'MX LatticeTunnel': 3, 'MX Hyperspace': 3, 'MX WavyTiles': 2}   # (v33: Ring Tunnel 5)
NEW32 = ['FIBER_HUD', 'ISO_HUD', 'LATTICE_ISO', 'CRACKLE_PLAIN', 'SHARD_RINGS']
DROPPED = ['DK_HUDTHROUGH']
ADDED = {'DK_TILEHAZE': 'DK_TILESURGE', 'DK_TILEFOG': 'DK_TILESURGE', 'DK_TILECLOUDS': 'DK_TILESURGE',
         'DK_STORMDATA': 'DK_HYPERSTORM', 'DK_STORMBOLTS': 'DK_HYPERSTORM', 'DK_STORMNEON': 'DK_HYPERSTORM',
         'DK_WISPEMBER': 'DK_DATAWISP', 'DK_WISPVIOLET': 'DK_DATAWISP', 'DK_WISPCLOUD': 'DK_DATAWISP',
         'DK_LATTICECOIL': 'DK_LATTICETWIST', 'DK_LATTICEEMBER': 'DK_LATTICETWIST', 'DK_LATTICEISO': 'DK_LATTICETWIST',
         'DK_HUDGATES': 'DK_HUDOPEN', 'DK_HUDCLOUDS': 'DK_HUDOPEN', 'DK_FIBERHUD': 'DK_HUDOPEN',
         'DK_ISODUNES': 'DK_ISOLINES', 'DK_ISOPEAKS': 'DK_ISOLINES', 'DK_ISOEMBER': 'DK_ISOLINES',
         'DK_ISOVORTEX': 'DK_ISOTUNNEL', 'DK_ISOGATES': 'DK_ISOTUNNEL',
         'DK_PLATES': None, 'DK_PLATESICE': None, 'DK_SHARDS': None, 'DK_SHARDCLOUD': None}
for _k in ('DK_HUDGATES', 'DK_PLATESICE', 'DK_SHARDS', 'DK_STORMNEON', 'DK_WISPEMBER'):     # (v33: dropped in round 6)
    ADDED.pop(_k, None)
CHANGED_PRESETS = ['DK_GREEBLEPULSE', 'DK_ISOCANYON', 'DK_RINGCORNERS', 'DK_RINGLOOP', 'DK_TILESURGE', 'DK_WAVYTILES',
                   'DK_HYPERSTORM']
V32_PRESETS = list(ADDED) + CHANGED_PRESETS


def log(*a):
    print('MXV32', *a, flush=True)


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
    from mixxer import adjust, bake, defaults, gallery, kinds, sectioncams as SCM, shotlib
    from mixxer.viz import groups, layers, materials, surfaces
    from mixxer.viz import looks_v32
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
    check('the v32 groups at their versions (%s)' % ', '.join('%s %s' % (n[3:], v) for n, v in want.items()),
          all((vers[n] or 0) >= v for n, v in want.items()) and
          all(bpy.data.node_groups[n].get('mx_version') == vers[n] for n in vers if bpy.data.node_groups.get(n)),
          vers)
    save()
    if WHAT == 'build':
        raise SystemExit

    # ================================================================== registries and kinds
    check('the v32 Looks: three fusions and two tutorials, each with its icon and a camera band',
          list(looks_v32.NEW) == NEW32 and all(k in layers.LOOKS and k in layers.CAM_BAND and
                                               layers.LOOKS[k][2] in icons for k in NEW32), looks_v32.NEW)
    dk = dict(layers.LOOK_GROUPS).get('Ducky 3D', [])
    check('the v32 Looks are listed under Ducky 3D, after his v31 ones', all(k in dk for k in NEW32) and
          min(dk.index(k) for k in NEW32) > dk.index('ISO_TUNNEL'), dk[-6:])
    skinds = [k for k, _l, _d in surfaces.KINDS]
    check('the Crackle Plates surface is on the Surface menu, with its Plates / Seam / Plate Flash knobs',
          'CRACKLE' in skinds and 'CRACKLE' in surfaces.BUILDERS and
          all(any(n == nm for n, _l in surfaces.EXTRA_VALUES) for nm in ('MX Plates', 'MX Seam', 'MX Plate Glow')))
    check('HUD Fly-Through is gone (round 5: "not quite it")',
          not any(k in defaults.PRESETS for k in DROPPED) and not any(k in defaults.ORDER for k in DROPPED))
    order = defaults.ORDER
    placed = [k for k, parent in ADDED.items() if parent and order.index(k) <= order.index(parent)]
    check('the %d new presets are there, each after the one its note was written on, icons valid' % len(ADDED),
          all(k in defaults.PRESETS for k in ADDED) and not placed and
          all(defaults.PRESETS[k][2] in icons for k in ADDED), placed)
    ids = [k for k, _l, _d in kinds.KINDS]
    pk = {k: kinds.preset_kind(k) for k in defaults.PRESETS}
    listed = list(dict.fromkeys(k for _t, ks in layers.LOOK_GROUPS for k in ks if k in layers.LOOKS))
    lk = {k: kinds.look_kind(k) for k in listed}
    check('every preset (%d) and listed Look (%d) is of a kind; the kinds\' groups hold them all once' % (
        len(pk), len(lk)), all(v in ids for v in pk.values()) and all(v in ids for v in lk.values()) and
        sum(len(ks) for _l, ks in kinds.preset_groups()) == len(defaults.PRESETS) and
        sum(len(ks) for _l, ks in kinds.look_groups()) == len(listed),
        {k: v for k, v in pk.items() if v not in ids})
    check('the new Looks\' kinds (Fibre HUD a HUD, the fusions tunnels, the crackle terrain, the shards rings)',
          lk.get('FIBER_HUD') == 'HUDS' and lk.get('ISO_HUD') == 'TUNNELS' and lk.get('LATTICE_ISO') == 'TUNNELS'
          and lk.get('CRACKLE_PLAIN') == 'TERRAIN' and lk.get('SHARD_RINGS') == 'RINGS', lk)
    gal = bpy.context.window_manager.mixxer_gallery
    gal.artist, gal.section, gal.search = 'Terrain', 'ALL', ''
    ter = gallery.preset_keys(gal)
    gal.artist = 'ALL'
    sui = bpy.context.window_manager.mixxer_shot_ui
    chips = [k for k, _l in shotlib._style_chips('PRESETS')]
    check('the gallery\'s filter and the Studio library\'s chips are the kinds (Terrain: %d presets, the crackle '
          'among them)' % len(ter), 'DK_PLATES' in ter and all(pk[k] == 'TERRAIN' for k in ter) and
          chips[0] == 'ALL' and set(chips[1:]) <= set(kinds.LABEL.values()), chips)
    check('%d presets, %d Looks in the panel' % (len(defaults.PRESETS), sum(len(k) for _t, k in layers.LOOK_GROUPS)),
          len(defaults.PRESETS) >= 91)     # (v32: 96; v33 dropped five and added more: bl_v33 counts them)
    save()

    # ================================================================== the round-5 notes
    if WHAT in ('all', 'sheet'):
        try:
            defaults.apply('DK_GREEBLEPULSE', sc)
            inp = inputs_of(first_layer())
            co, at, fc = ev_at(first_layer(), FL)
            check('Greeble Pulse: no glowing windows - none lit, none on the hit or in the drop (%s) - dark metal, '
                  'its own lights instead' % [inp[k] for k in ('Windows', 'Hit Windows', 'Drop Windows')],
                  inp['Windows'] == 0.0 and inp['Hit Windows'] == 0.0 and inp['Drop Windows'] == 0.0 and
                  any(o.get('mx_rig') and o.type == 'LIGHT' for o in bpy.data.objects))
            defaults.apply('DK_ISOCANYON', sc)
            co, at, fc = ev_at(first_layer(), FL)
            part = at.get('mx_part', (None, np.zeros(1)))[1]
            check('Isoline Canyon: the bottom layer gone - no floor under the land (Floor %.1f, %d floor elements)'
                  % (inputs_of(first_layer())['Floor'], int((part > 0.5).sum())),
                  inputs_of(first_layer())['Floor'] == 0.0 and int((part > 0.5).sum()) == 0)
            # the ring tunnel: an opaque sleeve round the rings; the corners on the beat and fast
            for key in ('DK_RINGCORNERS', 'DK_RINGLOOP'):
                defaults.apply(key, sc)
                o = first_layer()
                inp = inputs_of(o)
                n1 = len(ev_at(o, FL)[0])
                set_inputs(o, {'Sleeve': 0.0})
                n0 = len(ev_at(o, FL)[0])
                set_inputs(o, {'Sleeve': inp['Sleeve']})
                cb, tb = float(inp['Corner Every (beats)']), float(inp['Turn Beats'])
                ax = 2 if inp['Turn Up'] > 0.5 else 0
                lb = np.mod(beat, cb)
                turn = np.nonzero((lb > 0.3 * tb) & (lb < 0.7 * tb))[0]
                strt = np.nonzero((lb > tb + 0.3 * (cb - tb)) & (lb < tb + 0.7 * (cb - tb)))[0]

                def ahead(f):
                    c = ev_at(o, start + int(f))[0]
                    sel = (c[:, 1] > 2.0) & (c[:, 1] < 7.0)
                    return abs(float(c[sel, ax].mean())) if sel.any() else 0.0
                at_turn = [ahead(f) for f in turn[len(turn) // 3:len(turn) // 3 + 30:10]]
                at_str = [ahead(f) for f in strt[len(strt) // 3:len(strt) // 3 + 30:10]]
                res['values'][key] = {'turn': at_turn, 'straight': at_str, 'sleeve': (n0, n1)}
                check('%s: the rings in an opaque sleeve (%d vertices more), every corner on the beat - the first %.2g '
                      'of each %g beats - the tunnel just ahead bending %s mid-corner (%.2f m) and straight between '
                      '(%.2f m)' % (key, n1 - n0, tb, cb, 'up' if ax == 2 else 'aside', float(np.mean(at_turn)),
                                    float(np.mean(at_str))),
                      n1 > n0 and inp['Sleeve'] >= 0.5 and cb > 0 and tb <= 1.0 and float(np.mean(at_turn)) > 0.6
                      and float(np.mean(at_str)) < 0.35 * float(np.mean(at_turn)))
            # the tiles' CRT screens, the HUD readouts on a share of them
            for key, hud in (('DK_WAVYTILES', False), ('DK_TILESURGE', True)):
                defaults.apply(key, sc)
                o = first_layer()
                co, at, fc = ev_at(o, FL)
                me = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
                has_tuv = me.attributes.get('mx_tuv') is not None
                o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh_clear()
                gly = at.get('mx_glyph', (None, np.zeros(1)))[1]
                check('%s: CRT screens (MX CRT %.2f, each tile its own screen coordinates) %s' % (
                    key, knob(o, 'MX CRT') or 0.0, 'and HUD readouts on a share of them (%.0f %%)' % (
                        100.0 * float((gly > 0.5).mean())) if hud else 'and no readouts'),
                    (knob(o, 'MX CRT') or 0.0) >= 0.99 and has_tuv and
                    (0.05 < float((gly > 0.5).mean()) < 0.6 if hud else not (gly > 0.5).any()) and
                    inputs_of(o)['Speed (tiles per beat)'] >= 1.5)
            defaults.apply('DK_HYPERSTORM', sc)
            crt = knob(first_layer(), 'MX CRT') or 0.0
            defaults.apply('DK_STORMDATA', sc)
            dash = knob(first_layer(), 'MX Dash') or 0.0
            check('Hyperspace Storm: the light rays on a CRT (%.2f); Storm Data\'s rays broken into dashes (%.1f)'
                  % (crt, dash), crt > 0.5 and dash > 0.5)
        except Exception:
            res['errors'].append(('sheet', traceback.format_exc()))
            check('the round-5 notes', False, traceback.format_exc()[-400:])
        save()

    # ================================================================== the tutorials on the song
    if WHAT in ('all', 'tutorials'):
        try:
            defaults.apply('DK_PLATES', sc)
            o = first_layer()

            def ring_r(f):
                co, at, fc = ev_at(o, f)
                r = at['mx_ring'][1]
                d = np.hypot(co[:, 0] - o.location.x, co[:, 1] - o.location.y)
                bins = np.arange(0.0, 14.0, 0.5)
                prof = [float(r[(d >= b0) & (d < b0 + 0.5)].mean()) if ((d >= b0) & (d < b0 + 0.5)).any() else 0.0
                        for b0 in bins]
                return float(bins[int(np.argmax(prof))] + 0.25), float(max(prof))
            ra, pa = ring_r(FL + 2)
            rb, pb = ring_r(FL + 8)
            g_lo = float(ev_at(o, FQ)[1]['mx_glow'][1].max())
            res['values']['crackle_ring'] = (ra, pa, rb, pb)
            check('Crackle Plates: every hit a ring of light running out through the seams from the middle (brightest '
                  '%.1f m out 2 frames after the hit, %.1f m 6 frames later)' % (ra, rb),
                  rb > ra + 1.0 and pa > 0.2 and g_lo > 0.0)
            check('Crackle Plates: the plain under one cool light, the plates and seams in its surface',
                  any(o_.get('mx_rig') and o_.type == 'LIGHT' for o_ in bpy.data.objects) and
                  mat_of(o).get('mx_kind') in ('CRACKLE', 'CRACKLE_HUD') and knob(o, 'MX Accent') is not None)
            defaults.apply('DK_SHARDCLOUD', sc)     # (v33: Shard Rings dropped; Shard Clouds is its Look)
            o = first_layer()
            inp = inputs_of(o)
            co, at, fc = ev_at(o, FL)
            full = inp['Rings'] * inp['Layers'] * inp['Ring Segments'] * inp['Tube Segments']
            nf = len(fc) if fc is not None else 0
            # (each shard kept: its top, its base and its four sides - six faces)
            check('Shard Rings: three rings three high, %.0f %% of the tube left in shards (Keep %.1f)' % (
                100.0 * nf / 6.0 / full, inp['Keep']), abs(nf / 6.0 / full - inp['Keep']) < 0.08)
            set_inputs(o, {'Ring Step': 0.0, 'Bars per Lap': 512.0})
            a = ev_at(o, FL)[0]
            b = ev_at(o, FQ)[0]
            push = float(np.abs(a - b).max()) if a.shape == b.shape else -1.0
            gl_l = float((ev_at(o, FL)[1]['mx_glow'][1] > 0.5).mean())
            gl_q = float((ev_at(o, FQ)[1]['mx_glow'][1] > 0.5).mean())
            set_inputs(o, {'Ring Step': inp['Ring Step'], 'Bars per Lap': inp['Bars per Lap']})
            check('Shard Rings: the kick pushes the shards out (%.2f m) and flashes a new few (%.1f %% lit, %.1f %% '
                  'between hits)' % (push, 100 * gl_l, 100 * gl_q), push > 0.05 and gl_l > gl_q)
            cc = bpy.data.objects['MX_CamCtrl']
            camp = np.array((0.0, -0.15 * cc['radius'], cc['target_z']))
            centre = np.array((o.location.x - inp['Orbit Radius'], o.location.y))
            dist = float(np.hypot(*(camp[:2] - centre)))
            r_in, r_mid = inp['Ring Spacing'] + inp['Tube'], 2 * inp['Ring Spacing'] - inp['Tube']
            check('Shard Rings: the camera flies round between the inner and the middle ring (%.1f m from their middle,'
                  ' between %.1f and %.1f), on a 14 mm lens, the blue and red lights riding with it' % (
                      dist, r_in, r_mid), r_in < dist < r_mid and int(cc['mode']) == 3 and cc['lens'] <= 16.0 and
                  sum(1 for o_ in bpy.data.objects if o_.get('mx_rig') and o_.type == 'LIGHT' and o_.parent and
                      o_.parent.name == 'CAM_Mixxer') >= 2)
        except Exception:
            res['errors'].append(('tutorials', traceback.format_exc()))
            check('the tutorials', False, traceback.format_exc()[-400:])
        save()

    # ================================================================== the fly-through cameras
    if WHAT in ('all', 'cameras'):
        try:
            st = sc.mixxer_shots
            defaults.apply('DK_ISOTUNNEL', sc)
            home = SCM.fly_axis(sc)
            st.fit_look, st.fly_inside = True, True
            n = SCM.auto_fill(sc, overwrite=True, kind='BPM', wait=True)
            k_in = cam_keys()
            st.fly_inside = False
            SCM.apply(sc, wait=True)
            k_out = cam_keys()
            st.fly_inside = True
            SCM.apply(sc, wait=True)
            t, xyz, lens, const = k_in
            lo, hi = home['lens'] * 0.7 - 1e-3, home['lens'] * 2.0 + 1e-3
            check('in a tunnel the BPM Cameras (%d) stay inside: every key on the tunnel camera\'s axis (x %.2f..%.2f,'
                  ' y %.2f, z %.2f..%.2f), its lens %.0f..%.0f mm from the Look\'s %.0f' % (
                      n, xyz[:, 0].min(), xyz[:, 0].max(), xyz[:, 1].mean(), xyz[:, 2].min(), xyz[:, 2].max(),
                      lens.min(), lens.max(), home['lens']),
                  n > 0 and np.abs(xyz[:, 0]).max() < 1e-3 and np.abs(xyz[:, 1] - home['pos'][1]).max() < 1e-3 and
                  np.abs(xyz[:, 2] - home['pos'][2]).max() <= SCM.FLY_LIFT + 1e-3 and lens.min() >= lo and
                  lens.max() <= hi)
            t2, xyz2, _l2, const2 = k_out
            check('the same keys at the same times, the cuts where they were (%d keys, %d cuts); with Fly-Through '
                  'Inside off they go round the tunnel\'s box (%.0f m off its axis)' % (
                      len(t), int(const.sum()), float(np.abs(xyz2[:, 0]).max())),
                  len(t) == len(t2) and np.allclose(t, t2) and np.array_equal(const, const2) and
                  float(np.abs(xyz2[:, 0]).max()) > 2.0)
            cam = bpy.data.objects['CAM_MX_Shot']
            fcs = bake._fcurves(cam)
            q = np.stack([np.array([kp.co[1] for kp in fcs.find('rotation_quaternion', index=i).keyframe_points])
                          for i in range(4)], 1)
            from mathutils import Quaternion, Vector
            fw = np.array([tuple(Quaternion(r) @ Vector((0.0, 0.0, -1.0))) for r in q[::25]])
            up = np.array([tuple(Quaternion(r) @ Vector((0.0, 1.0, 0.0))) for r in q[::25]])
            roll = np.degrees(np.arctan2(up[:, 0], up[:, 2]))
            check('they look down the tunnel (forward %.2f at least) and roll round it with the shots (%.0f..%.0f '
                  'degrees)' % (float(fw[:, 1].min()), roll.min(), roll.max()),
                  float(fw[:, 1].min()) > 0.9 and roll.max() - roll.min() > 30.0)
            defaults.apply('DK_DATAWISP', sc)
            check('a Look that is looked at (Data Wisp) keeps the shots round it', SCM.fly_axis(sc) is None and
                  SCM.fly_home(sc) is None)
            defaults.apply('DK_ISOLINES', sc)
            h2 = SCM.fly_home(sc)
            check('the isoline land is flown from the front camera (looking down at it %.0f degrees)' % (
                math.degrees(h2['pitch']) if h2 else 0.0), h2 is not None and h2['pitch'] < 0.0)
            SCM.clear(sc)
        except Exception:
            res['errors'].append(('cameras', traceback.format_exc()))
            check('the fly-through cameras', False, traceback.format_exc()[-400:])
        save()

    # ================================================================== Preset Settings
    if WHAT in ('all', 'settings'):
        try:
            defaults.apply('DK_LATTICEISO', sc)
            adj = sc.mixxer_adj
            groups_ = list(dict.fromkeys(i.group for i in adj.items))
            kinds_ = set(i.kind for i in adj.items)
            check('Preset Settings gathers every colour: both visualizers\' (%s), the lights, the haze (%d in all)' % (
                ', '.join(g for g in groups_ if g not in ('Lights', 'Air')), len(adj.items)),
                {'MAT', 'LIGHT', 'VOL'} <= kinds_ and 'Lattice Tunnel' in groups_ and 'Isoline Land' in groups_ and
                adj.sig == adjust._signature(sc))
            before = [adjust._get(i) for i in adj.items]
            adj.hue = 90.0
            after = [adjust._get(i) for i in adj.items]
            moved = sum(1 for a, b in zip(before, after) if max(abs(x - y) for x, y in zip(a, b)) > 1e-3)
            coloured = sum(1 for a in before if max(a) - min(a) > 0.02)
            check('Hue turns every colour together (%d of the %d coloured ones), Saturation too' % (moved, coloured),
                  moved >= coloured)
            it = next(i for i in adj.items if i.kind == 'MAT' and i.knob == 'MX Accent')
            adjust._set(it, (1.0, 0.0, 0.0))
            adj.hue = 100.0
            c = adjust._get(it)
            e = adjust.shift((1.0, 0.0, 0.0), 10.0, 1.0)
            check('a colour changed by hand is where the next turn starts (%s, %s)' % (
                tuple(round(v, 3) for v in c), tuple(round(v, 3) for v in e)),
                max(abs(x - y) for x, y in zip(c, e)) < 2e-3)
            m = bpy.data.materials.get(it.target)
            g0 = materials.knob(m, 'MX Glow').default_value
            adj.glow = 1.5
            g1 = materials.knob(m, 'MX Glow').default_value
            bpy.ops.mixxer.adjust_reset()
            g2 = materials.knob(m, 'MX Glow').default_value
            check('Glow over every visualizer (%.2f -> %.2f), Reset back (%.2f)' % (g0, g1, g2),
                  abs(g1 - 1.5 * g0) < 1e-4 and abs(g2 - g0) < 1e-4 and adj.hue == 0.0)
            defaults.apply('DK_ISOLINES', sc)
            o = first_layer()
            m_ = layers.viz_mod(o)
            spec = adjust.SHAPE.get(m_.node_group.name)
            found = [nm for nm in (spec[1] if spec else ()) if any(i.name == nm for i in
                                                                   layers._iface_inputs(m_.node_group))]
            check('the terrain\'s customizer: %s' % ', '.join(found), spec and len(found) == len(spec[1]))
            for gname, (title, names) in adjust.SHAPE.items():
                t = bpy.data.node_groups.get(gname) or groups.ensure(gname)
                have = {i.name for i in layers._iface_inputs(t)}
                check('the %s customizer\'s settings are all %s\'s inputs' % (title, gname[3:]),
                      all(nm in have for nm in names), [nm for nm in names if nm not in have])
        except Exception:
            res['errors'].append(('settings', traceback.format_exc()))
            check('Preset Settings', False, traceback.format_exc()[-400:])
        save()

    # ================================================================== every v32 preset
    if WHAT in ('all', 'presets', 'renders'):
        bad_all = {}
        for key in V32_PRESETS:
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
                    sc.render.filepath = os.path.join(OUT, 'v32_%s.png' % key)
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
