"""Background test for v33: the round-6 notes, the variants they asked for, wo1fs' look and places, more of the
artists' tutorials.

Checks the groups v33 added or changed build with every link valid (Shard Field, Field Cage, Shock Domes, Plasma
Bridge, Lightning Tree, Impact Burst; the Ring Tunnel v5 - its sleeve's own surface, layers and bone piles - the
Greeble Tube's Shift Spread / Wall Jitter / Tilt Jitter, the HUD's Round and Burst); the registries (the new Looks in
their artists' sections with icons and camera bands, the new surfaces, the wo1fs Visual FX and their rig, the dropped
presets gone, every new preset in its artist's light); what the notes asked for, measured (the clouds, fog and haze
cranked, Lattice Ember darker, Isoline Peaks faster, the gritty CRT on Isoline Peaks / Ember and Shard Clouds, the
Fibre HUD's fibres in the HUD's blue and moving, the Greeble Pulse less flat, the round HUD in Isoline Gates shooting
its cells out on the beat, the Crackle Plates reworked); the new Looks on a real song (the bone piles on the tunnel's
floor and round its corners, the cloud walls, the HUD cylinder's cells, the shards flying at you, a kick's dome
swelling out, the light running out along the field lines, the lightning growing, the impact star punched out); every
v33 preset (no NaN, every driver simple, its cost a frame).

Blender -b --factory-startup --python bl_v33.py -- <src> <analysis_dir> <out_dir> [render_pct] [what]
what: all (default) | build | sheet | looks | presets | renders. The analysis folder is copied.
Writes result.json (and v33_<KEY>.png with renders).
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
NEW_GROUPS = {'MX ShardField': 1, 'MX FieldCage': 1, 'MX ShockDomes': 1, 'MX PlasmaBridge': 1,
              'MX LightningTree': 1, 'MX ImpactBurst': 1, 'MX DoorHall': 1}
CHANGED = {'MX RingTunnel': 5, 'MX GreebleTube': 5, 'MX HexTunnel': 5, 'MX HudTunnel': 3, 'MX CableBundle': 3,
           'MX HoloTerrain': 3}
NEW33 = {'BONE_TUNNEL': 'Ducky 3D', 'CLOUD_TUNNEL': 'Ducky 3D', 'HUD_CYLINDER': 'Ducky 3D', 'SHARD_FIELD': 'Ducky 3D',
         'STORM_HUD': 'Ducky 3D', 'FIELD_CAGE': 'wo1fs', 'SHOCK_DOMES': 'Bad Normals', 'PLASMA_BRIDGE': 'Iago Mota',
         'LIGHTNING_TREE': 'MTR Animation', 'IMPACT_BURST': 'TheMathewFlames', 'DOOR_HALL': 'wo1fs'}
SURFACES = ('CONTOUR', 'CONTOUR_SOLID', 'CLOUDWALL', 'DIRT', 'CRACKLE_HUD', 'HALL')
WOLFS_FX = ('CRT_GRIT', 'WOLFS', 'WOLFS_CUT', 'WOLFS_CYANIDE', 'WOLFS_DEAD', 'WOLFS_KALEIDO')
DROPPED = ('DK_HUDGATES', 'DK_PLATESICE', 'DK_SHARDS', 'DK_STORMNEON', 'DK_WISPEMBER')
ADDED = ['DK_BONETUNNEL', 'DK_CLOUDTUNNEL', 'DK_HUDCYL', 'DK_ISOSHARDS', 'DK_ISOCITY', 'DK_ISORINGS', 'DK_ISOLATTICE',
         'DK_ISOHEX', 'DK_ISOBOLTS', 'DK_STORMHUD', 'DK_STORMGLITCH', 'DK_STORMIMPACT', 'DK_STORMKALEIDO',
         'DK_LATTICEGUT', 'WF_FIELDCAGE', 'WF_STEELSTORM', 'WF_CYANIDE', 'WF_REDCUT', 'WF_DEADCHANNEL', 'WF_KALEIDO',
         'WF_DOORHALL',
         'BN_SHOCKDOMES', 'BN_SHOCKSPHERE', 'IM_PLASMA', 'IM_PLASMAEMBER', 'IM_CORONABURST', 'IM_CORONAEMBER',
         'IM_VORTEXICE', 'MTR_LIGHTNING', 'MTR_STORMTREE', 'MTR_BLOOMICE', 'MF_IMPACT', 'MF_IMPACTCYAN',
         'MF_WARPIMPACT']
CHANGED_PRESETS = ['DK_HUDCLOUDS', 'DK_STORMBOLTS', 'DK_STORMDATA', 'DK_TILEFOG', 'DK_TILEHAZE', 'DK_LATTICEEMBER',
                   'DK_ISOPEAKS', 'DK_ISOEMBER', 'DK_SHARDCLOUD', 'DK_FIBERHUD', 'DK_GREEBLEPULSE', 'DK_ISOGATES',
                   'DK_PLATES']
V33_PRESETS = ADDED + CHANGED_PRESETS
N_PRESETS = 498                 # (v51: Tile Turn dropped, 8 more Modular patches and 4 remixes; v50: Clockwork and Strandbeest dropped, the 11 Modular presets; v49: five more Song Machines and two beat Harmonographs; v48: Pipe Dream and Speaker Wall dropped, 5 more Song Machines; v47: Chladni Plate, Tesla Coil and Hit Galaxy dropped, 4 more Song Machines and 4 variants; v46: Voice Brush and Step City Corners dropped, 4 more Song Machines and 6 variants; v45: Tempo Orrery dropped, 5 more Song Machines and 4 variants; v44: the 2 Fusion Blends, the 5 Song Machines; v43: 3 Fusion Mixes dropped, the 10 Fusion Blends; v42: the 13 Fusion Mixes; v41: the 30 Fusions; v40: 4 dropped, 5 combos and 6 simulations; v39: the 85 FX Playlist presets; v38: 28 more, 4 dropped; v37: 34 more, 7 dropped; 125 after the first wave; the second wave's 19: bl_v33b; v34: 26 more, 6 dropped;
                                # v35: 19 more, 5 dropped; v36: 34 more, 1 dropped)
DROPPED34 = ('BN_RISINGHEAT', 'BN_SIDEWAYS', 'IM_BLASTERRED', 'IM_PLASMAEMBER', 'MF_BROADCAST', 'MTR_STORMTREE')
ADDED = [k for k in ADDED if k not in DROPPED34]              # (round 7 dropped two of them: bl_v34)
V33_PRESETS = ADDED + CHANGED_PRESETS


def log(*a):
    print('MXV33', *a, flush=True)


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
    from mixxer import bake, defaults, kinds, vfx, vfxpresets
    from mixxer.viz import groups, layers, rigs, surfaces
    from mixxer.viz import looks_v33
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
    check('the v33 groups at their versions or later (%s; v34 changed some: bl_v34)' % ', '.join(
        '%s %s' % (n[3:], v) for n, v in want.items()),
          all((vers[n] or 0) >= v for n, v in want.items()) and
          all(bpy.data.node_groups[n].get('mx_version') == vers[n] for n in vers if bpy.data.node_groups.get(n)),
          vers)
    save()
    if WHAT == 'build':
        raise SystemExit

    # ================================================================== registries
    lg = dict(layers.LOOK_GROUPS)
    check('the v33 Looks, each in its artist\'s section with its icon and a camera band',
          set(NEW33) <= set(looks_v33.NEW) and all(k in layers.LOOKS and k in layers.CAM_BAND and
                                                   layers.LOOKS[k][2] in icons and k in lg.get(a, [])
                                                   for k, a in NEW33.items()),
          [k for k, a in NEW33.items() if k not in lg.get(a, [])])
    skinds = [k for k, _l, _d in surfaces.KINDS]
    check('the new surfaces on the Surface menu (CRT Outline, its solid kind, Cloud Wall, Dirt and Bone, Crackle '
          'HUD, Plaster Hall)', all(k in skinds and k in surfaces.BUILDERS for k in SURFACES))
    check('the wo1fs Visual FX: Reds Only and CRT Tube effects, six chains', 'red_key' in vfx.ORDER and
          'tube' in vfx.ORDER and all(k in vfxpresets.PRESETS and k in vfxpresets.ORDER for k in WOLFS_FX))
    check('wo1fs is an artist, with their own light (Dead Signal) and presets', 'wo1fs' in defaults.ARTISTS and
          rigs.RIGS.get('WF_SIGNAL', (None, None))[1] == 'wo1fs' and
          len(dict(defaults.GROUPS).get('wo1fs', [])) >= 6 and
          set(defaults.ARTISTS) - {'FX Playlist Fusions', 'Fusion Mixes', 'Fusion Blends', 'Modular'} == {rigs.RIGS[k][1] for k in rigs.ORDER})
    # (v41: the FX Playlist Fusions, a second group of FX Playlist's, are lit by its rig, FXP: no rig of their own;
    # v42: the Fusion Mixes by the rigs of the presets they are made from; v43: the Fusion Blends likewise)
    check('the dropped presets are gone (%s)' % ', '.join(DROPPED),
          not any(k in defaults.PRESETS or k in defaults.ORDER for k in DROPPED))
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
    check('%d presets (%d new in the first wave, %d dropped; 19 more in the second)' % (len(P), len(ADDED), len(DROPPED)),
          len(P) == N_PRESETS, len(P))
    save()

    # ================================================================== the round-6 notes
    if WHAT in ('all', 'sheet'):
        try:
            def rig_opts(k):
                r = P[k][4]['rig']
                return {} if isinstance(r, str) else dict(r[1])
            hc, sb, tf, th = (rig_opts(k) for k in ('DK_HUDCLOUDS', 'DK_STORMBOLTS', 'DK_TILEFOG', 'DK_TILEHAZE'))
            check('the clouds cranked up (HUD Clouds cover %.2f glow %.2f, Storm Bolts / Data air %.2f glow %.2f), '
                  'the fog (%.2f) and the haze (%.2f) glowing of their own' % (
                      hc['cloud_cover'], hc['cloud_glow'], sb['haze'], sb['cloud_glow'], tf['haze'], th['haze']),
                  hc['clouds'] >= 1.0 and hc['cloud_glow'] >= 0.1 and sb['haze'] >= 0.15 and sb['cloud_glow'] >= 0.15
                  and tf['haze'] >= 0.08 and tf['cloud_glow'] > 0 and th['haze'] >= 0.03 and th['cloud_glow'] > 0 and
                  rig_opts('DK_STORMDATA')['cloud_glow'] == sb['cloud_glow'])
            le = rig_opts('DK_LATTICEEMBER')
            check('Lattice Ember: more black (the smoke greyer and in patches %.2f, the lights whiter)' % (
                le['cloud_cover']), le['cloud_cover'] <= 0.45 and le['haze_color'] != '#ffc8a8')
            check('Isoline Peaks faster (%.0f m/s) and on a gritty CRT; Isoline Ember on it too; Shard Clouds in '
                  'wo1fs\' steel tube' % P['DK_ISOPEAKS'][4]['layers']['Speed (m/s)'],
                  P['DK_ISOPEAKS'][4]['layers']['Speed (m/s)'] >= 12.0 and P['DK_ISOPEAKS'][4].get('vfx') == 'CRT_GRIT'
                  and P['DK_ISOEMBER'][4].get('vfx') == 'CRT_GRIT' and P['DK_SHARDCLOUD'][4].get('vfx') == 'WOLFS')
            defaults.apply('DK_ISOPEAKS', sc)
            check('applying Isoline Peaks brings its Visual FX (%s)' % sc.get('mx_vfx_preset'),
                  sc.get('mx_vfx_preset') == 'CRT_GRIT')
            defaults.apply('DK_FIBERHUD', sc)
            fl = layer('Fibres Floor')
            fi = inputs_of(fl)
            check('Fibre HUD: the fibres all glass in the HUD\'s blue (%s), glowing between the hits (%.2f), waving '
                  'on the beat (kick wave %.2f, bass swell %.2f)' % (
                      tuple(round(v, 2) for v in knob(fl, 'MX Accent')[:3]), fi['Rest'], fi['Kick Wave'],
                      fi['Bass Swell']), fi['Glass'] >= 0.99 and fi['Rest'] >= 0.2 and fi['Kick Wave'] >= 0.3 and
                  fi['Bass Swell'] >= 0.8)
            a = ev_at(fl, FQ)[0]
            b = ev_at(fl, FL + 2)[0]
            mv = float(np.abs(a - b).max()) if a.shape == b.shape else -1.0
            check('... the fibres move with the music (%.2f m between a quiet frame and a kick)' % mv, mv > 0.05)
            defaults.apply('DK_GREEBLEPULSE', sc)
            o = first_layer()
            gi = inputs_of(o)
            check('Greeble Pulse: each block shifting at its own moment (spread %.1f), standing out of its wall its own '
                  'way (%.1f m), leaning its own way (%.0f degrees)' % (gi['Shift Spread'], gi['Wall Jitter'],
                                                                         gi['Tilt Jitter']),
                  gi['Shift Spread'] > 0.3 and gi['Wall Jitter'] > 0.4 and gi['Tilt Jitter'] > 10.0)
            defaults.apply('DK_ISOGATES', sc)
            hud = layer('HUD Gates')
            hi = inputs_of(hud)
            bt = beat
            mids = [i for i in range(i0, i0 + 8 * fps) if 0.55 < (bt[i] % 1.0) < 0.75]
            rmax, rmed = [], []
            for f in mids[:4]:
                co, at, fc = ev_at(hud, start + f)
                rr = np.hypot(co[:, 0], co[:, 2])
                rmax.append(float(rr.max()))
                rmed.append(float(np.median(rr)))
            check('Isoline Gates: one round HUD in the middle (Round %.0f m, half its cells within %.1f m) shooting '
                  'cells out on the beat (the furthest %.1f m out)' % (hi['Round'], float(np.mean(rmed)),
                                                                       float(np.mean(rmax))),
                  hi['Round'] > 0 and hi['Burst'] > 0 and float(np.mean(rmed)) < hi['Round'] * 0.5 and
                  float(np.mean(rmax)) > hi['Round'] * 0.5 + 0.5)
            defaults.apply('DK_PLATES', sc)
            o = first_layer()
            m = mat_of(o)
            check('Crackle Plates reworked: CRT-blue seams, smoked see-through glass, HUD marks (%s, %s)' % (
                m.get('mx_kind'), m.surface_render_method), m.get('mx_kind') == 'CRACKLE_HUD' and
                m.surface_render_method == 'BLENDED' and (knob(o, 'MX HUD') or 0) > 0 and
                knob(o, 'MX Accent')[2] > knob(o, 'MX Accent')[0])
            defaults.apply('DK_RINGCORNERS', sc)
            o = first_layer()
            co, at, fc = ev_at(o, FL)
            part = at.get('mx_part', (None, np.zeros(len(co))))[1]
            gl = at['mx_glow'][1]
            check('Ring Corners unchanged: its sleeve black (no glow on the %d sleeve points), no bone piles' % int(
                (part > 0.5).sum()), (part > 0.5).any() and float(gl[part > 0.5].max()) == 0.0 and
                not (part > 1.5).any())
        except Exception:
            res['errors'].append(('sheet', traceback.format_exc()))
            check('the round-6 notes', False, traceback.format_exc()[-400:])
        save()

    # ================================================================== the new Looks on the song
    if WHAT in ('all', 'looks'):
        try:
            defaults.apply('DK_BONETUNNEL', sc)
            o = first_layer()
            co, at, fc = ev_at(o, FL)
            part = at['mx_part'][1]
            sl = mat_of(o)
            smat = layers.get_input(layers.viz_mod(o), 'Sleeve Material')
            ninp = inputs_of(o)
            pile = co[part > 1.5]
            ring_floor = o.location.z - ninp['Radius']
            check('Bone Tunnel: the sleeve in Dirt and Bone, %d points of bone piles on its floor (lowest %.2f m, the '
                  'floor %.2f m)' % (len(pile), float(pile[:, 2].min() + o.location.z) if len(pile) else 0.0,
                                     ring_floor),
                  smat is not None and smat.get('mx_kind') == 'DIRT' and len(pile) > 500 and
                  float(pile[:, 2].min()) < -ninp['Radius'] * 0.8)
            co2 = ev_at(o, FL + 6)[0]
            check('... the piles fly with the tunnel (they move %.2f m in 6 frames)' % (
                float(np.abs(co2[part > 1.5][:50] - pile[:50]).mean()) if len(co2) == len(co) else -1),
                len(co2) != len(co) or float(np.abs(co2[part > 1.5][:50] - pile[:50]).mean()) > 0.05)
            defaults.apply('DK_CLOUDTUNNEL', sc)
            o = first_layer()
            co, at, fc = ev_at(o, FL)
            lay_ = at.get('mx_layer', (None, np.zeros(1)))[1]
            smat = layers.get_input(layers.viz_mod(o), 'Sleeve Material')
            check('Cloud Tunnel: three walls of cloud (layers 0..%d) in the Cloud Wall surface' % int(lay_.max()),
                  int(round(float(lay_.max()))) == 2 and smat is not None and smat.get('mx_kind') == 'CLOUDWALL')
            defaults.apply('DK_HUDCYL', sc)
            o = first_layer()
            co, at, fc = ev_at(o, FL)
            kd = at.get('mx_kind', (None, np.zeros(1)))[1]
            smat = layers.get_input(layers.viz_mod(o), 'Sleeve Material')
            check('HUD Cylinder: the sleeve drawn as the HUD, quartered rings in %.1f %% of its cells, panels in %.1f %%'
                  % (100 * float((np.round(kd) == 1).mean()), 100 * float((np.round(kd) == 2).mean())),
                  smat is not None and smat.get('mx_kind') == 'HUD' and (np.round(kd) == 1).any() and
                  (np.round(kd) == 2).any())
            defaults.apply('DK_ISOSHARDS', sc)
            o = first_layer()
            a, ata, _f = ev_at(o, FQ)
            b, atb, _f = ev_at(o, FQ + 3)
            dy = float(np.median(b[:400, 1] - a[:400, 1])) if a.shape == b.shape else 0.0
            check('Contour Shards: shards flying at you (%.2f m in 3 frames) in the CRT outline (%s)' % (
                dy, mat_of(o).get('mx_kind')), dy < -0.05 and mat_of(o).get('mx_kind') == 'CONTOUR')
            defaults.apply('BN_SHOCKDOMES', sc)
            o = first_layer()
            inp = inputs_of(o)

            def dome_r(f):
                co, at, fc = ev_at(o, f)
                h = at['mx_kick'][1]
                r = np.linalg.norm(co, axis=1)
                w = np.maximum(h - 0.5 * h.max(), 0.0)
                return float((w * r).sum() / max(w.sum(), 1e-6)), float(h.max())
            # (a kick a little before a quiet stretch: its dome alone in the shells)
            ks = [i for i in range(i0, i0 + 20 * fps) if kick[i] > 0.6 and kick[i + 1:i + 10].max() < 0.5 * kick[i]]
            f0 = start + (ks[0] if ks else i1)
            r1, h1 = dome_r(f0 + 1)
            r2, h2 = dome_r(f0 + 7)
            check('Shock Domes: a kick is born at the core as a dome and swells out (brightest shell %.2f m, then %.2f '
                  'm)' % (r1, r2), r2 > r1 + 0.3 and h1 > 0.2)
            defaults.apply('WF_FIELDCAGE', sc)
            o = first_layer()
            co, at, fc = ev_at(o, FL + 2)
            pt = at['mx_part'][1]
            u = at['mx_u'][1]
            hk = at['mx_kick'][1]
            ln = pt < 0.5
            nearp = ln & (np.minimum(u, 1 - u) < 0.12)
            bowp = ln & (np.minimum(u, 1 - u) > 0.4)
            check('Field Cage: the field lines, the ropes, the rays, a chrome core; a kick\'s light leaving the core '
                  'first (near it %.2f, at the bows %.2f two frames after)' % (float(hk[nearp].mean()),
                                                                               float(hk[bowp].mean())),
                  set(np.round(pt).astype(int)) >= {0, 1, 2, 3} and float(hk[nearp].mean()) > float(hk[bowp].mean()))
            defaults.apply('MTR_LIGHTNING', sc)
            o = first_layer()
            # (v35: the preset strikes on the hits now - round 8, bl_v35 - its beat mode checked here; v37: its bolts
            # off - Lightning in the Clouds - so on again here, and one bolt: the preset's six, each struck on its own
            # sixth of the beat, average the growth out)
            set_inputs(o, {'Strike On Hits': 0.0, 'Bolts': True, 'Trees': 1})
            ph = (beat % 1.0)
            early = [i for i in range(i0, i0 + 6 * fps) if 0.02 < ph[i] < 0.06][:3]
            late = [i for i in range(i0, i0 + 6 * fps) if 0.5 < ph[i] < 0.7][:3]
            ne = np.mean([len(ev_at(o, start + f)[0]) for f in early]) if early else 0
            nl = np.mean([len(ev_at(o, start + f)[0]) for f in late]) if late else 0
            check('Lightning Tree: struck on the beat, growing down (%.0f points just after the beat, %.0f later)' % (
                ne, nl), nl > ne * 1.3 and nl > 0)
            defaults.apply('MF_IMPACT', sc)
            o = first_layer()
            a = ev_at(o, FL + 1)[0]
            b = ev_at(o, FQ)[0]
            ra = float(np.abs(a[:, [0, 2]]).max()) if len(a) else 0.0
            rb = float(np.abs(b[:, [0, 2]]).max()) if len(b) else 0.0
            check('Impact Burst: the star punched out on the kick (reach %.2f m, %.2f m between hits), toon (%s)' % (
                ra, rb, mat_of(o).get('mx_kind')), ra > rb * 1.2 and mat_of(o).get('mx_kind') == 'TOON')
            defaults.apply('WF_DOORHALL', sc)
            o = first_layer()
            co, at, fc = ev_at(o, FL + 2)
            pt = at['mx_part'][1]
            gl = at['mx_glow'][1]
            strips = pt == 2
            yy = co[:, 1]
            near_s = strips & (yy < 8.0)
            far_s = strips & (yy > 16.0)
            check('Door Hall: mouldings, walls, the lights (v34: bulbs, not strips), the doorway and the figure (%s); '
                  'the lights lit by the music (near %.2f, far %.2f) and the doorway glowing' % (
                      sorted(set(np.round(pt).astype(int))),
                                                                    float(gl[near_s].mean()) if near_s.any() else 0,
                                                                    float(gl[far_s].mean()) if far_s.any() else 0),
                  set(np.round(pt).astype(int)) >= {0, 1, 2, 3, 4} and float(gl[strips].max()) > 0.2 and
                  float(gl[pt == 3].max()) > 0.5)
            defaults.apply('IM_PLASMA', sc)
            o = first_layer()
            a = ev_at(o, FQ)[0]
            b = ev_at(o, FQ + 4)[0]
            check('Plasma Bridge: the filaments writhe (%.2f m in 4 frames)' % (
                float(np.abs(a - b).max()) if a.shape == b.shape else -1.0),
                a.shape == b.shape and float(np.abs(a - b).max()) > 0.02)
        except Exception:
            res['errors'].append(('looks', traceback.format_exc()))
            check('the new Looks', False, traceback.format_exc()[-400:])
        save()

    # ================================================================== every v33 preset
    if WHAT in ('all', 'presets', 'renders'):
        bad_all = {}
        for key in V33_PRESETS:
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
                    sc.render.filepath = os.path.join(OUT, 'v33_%s.png' % key)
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
