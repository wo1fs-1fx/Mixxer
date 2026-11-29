"""Background test for v40 (the user's notes on the FX Playlist review page, round 13: "make the adjusted edits via the
notes and maybe make a few custom ones that combine multiple of the favorites ... as for the cache, lets just have
it load blank and users have to generated it the first time maybe- tbh u make the call"):

  the FX Drive on the song's beat grid (engine/fxdrive.py: beat, count, phase, snap, kick, kcount, kago)
  the six changes (viz/fxp_edits.py), the four drops, the five combos
  the six simulations (viz/fxp_sims.py): baked the first time into the sim cache, the song's cache made of links,
    the shot starting again on the bar lines  [what=all only: Mantaflow runs on the Mac, not in the cloud's bpy]

Blender -b --factory-startup --python bl_v40.py -- <src> <analysis_dir> <out_dir> [what]
what: all (default) | nosims. MX_SIM_CACHE is set to <out_dir>/sim_cache (a fresh one: the bake is tested).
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
WHAT = argv[3] if len(argv) > 3 else 'all'
sys.path.insert(0, SRC)
os.makedirs(OUT, exist_ok=True)
SIMC = os.path.join(OUT, 'sim_cache')
if os.path.isdir(SIMC):
    shutil.rmtree(SIMC)
os.environ['MX_SIM_CACHE'] = SIMC
import bpy  # noqa: E402
import numpy as np  # noqa: E402

AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', '_camstrip', 'stems', 'analyses'))
res = {'errors': [], 'checks': {}, 'timing': {}, 'info': {}}
N_PRESETS = 498                 # (v51: Tile Turn dropped, 8 more Modular patches and 4 remixes; v50: Clockwork and Strandbeest dropped, the 11 Modular presets; v49: five more Song Machines and two beat Harmonographs; v48: Pipe Dream and Speaker Wall dropped, 5 more Song Machines; v47: Chladni Plate, Tesla Coil and Hit Galaxy dropped, 4 more Song Machines and 4 variants; v46: Voice Brush and Step City Corners dropped, 4 more Song Machines and 6 variants; v45: Tempo Orrery dropped, 5 more Song Machines and 4 variants; v44: the 2 Fusion Blends, the 5 Song Machines; v43: 3 Fusion Mixes dropped, the 10 Fusion Blends; v42: the 13 Fusion Mixes; v41: the 30 Fusions; v40: 347 - 4 dropped + 5 combos + 6 simulations; v52: twelve more; v53: twelve more; v54: twelve more)
DROPPED = ('FXP_CORE', 'FXP_SHOAL', 'FXP_TAPE', 'FXP_TITLE')
COMBOS = ('FXP_X_ROOMS', 'FXP_X_PORTAL', 'FXP_X_WINDOW', 'FXP_X_CRYSTAL', 'FXP_X_HOLE')
SIMS = ('FXP_SIM_CRYO_TUBE', 'FXP_SIM_DRY_ICE', 'FXP_SIM_MELT', 'FXP_SIM_SMOKE_FILL', 'FXP_SIM_SPOOKY_SMOKE',
        'FXP_SIM_STEAM')


def log(*a):
    print('MXV40', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def save():
    with open(os.path.join(OUT, 'result.json'), 'w') as fh:
        json.dump(res, fh, indent=1, default=str)


def drivers_reading(idbs, prop):
    n = 0
    for i in idbs:
        ad = getattr(i, 'animation_data', None)
        if ad is None:
            continue
        for fc in ad.drivers:
            for v in fc.driver.variables:
                if v.targets[0].data_path == '["%s"]' % prop:
                    n += 1
    return n


def fxp_ids():
    from mixxer.viz import fxplaylist as F
    return F._tagged()


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, defaults
    from mixxer.engine import fxdrive
    from mixxer.viz import groups, layers, scene as stage, fxplaylist as F, fxp_edits as E
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    fps = int(info['fps'])
    start = F._start(sc)
    # ------------------------------------------------------------------------------------ presets
    keys = list(defaults.PRESETS)
    check('%d presets (347 - 4 dropped + 5 combos + 6 simulations; v41: + 30 Fusions), got %d' % (N_PRESETS, len(keys)),
          len(keys) == N_PRESETS)
    check('the four dropped are gone (%s)' % ', '.join(DROPPED), not any(k in defaults.PRESETS for k in DROPPED))
    check('the five combos and six simulations are presets', all(k in defaults.PRESETS for k in COMBOS + SIMS),
          [k for k in COMBOS + SIMS if k not in defaults.PRESETS])
    # ------------------------------------------------------------------------------------ the FX Drive on the grid
    vals = F.song_values(sc)
    a = json.load(open(os.path.join(AD, 'analysis.json')))
    bt = np.asarray(a['beats']['beat_times'])
    bf = np.floor(bt * fps + 1e-6).astype(int)
    ph = np.asarray(vals['phase'], np.float64)
    q = np.floor(ph * 4.0 + 1e-6)
    steps = np.flatnonzero(np.diff(q) != 0) + 1
    inside = steps[steps <= bf[-1]]
    check('phase: a quarter step on every beat of the song (%d of %d steps inside the tracked beats are beat frames)'
          % (int(np.isin(inside, bf).sum()), len(inside)), len(inside) > 20 and bool(np.isin(inside, bf).all()))
    downs = bf[np.asarray(a['beats'].get('downbeats') or [], int)] if a['beats'].get('downbeats') else bf[::4]
    whole = np.flatnonzero(np.diff(np.floor(ph + 1e-6)) != 0) + 1
    whole = whole[whole <= bf[-1]]
    check('phase: whole units on the bar lines (%d of %d)' % (int(np.isin(whole, downs).sum()), len(whole)),
          len(whole) > 4 and bool(np.isin(whole, downs).all()))
    b1 = np.flatnonzero(np.asarray(vals['beat']) >= 0.999)
    check('beat: 1 on the frame of each beat (%d beats)' % len(b1), np.array_equal(b1, bf[bf < len(ph)]))
    check('count: the beats so far (%d at the end)' % int(vals['count'][-1]), int(vals['count'][-1]) == len(bf))
    kk = a['channels']['kick']
    kf = np.floor(np.asarray(kk['hit_times']) * fps + 1e-6).astype(int)
    kon = np.flatnonzero(np.asarray(vals['kick']) > 0.0)
    check('kick: up on the frames of the kicks Mixxer heard (%d kicks)' % len(kf), bool(np.isin(kf[kf < len(ph)],
                                                                                         kon).all()))
    check('snap: the quarter step made in the first 35 %% of the beat, still between',
          float(np.abs(np.asarray(vals['snap'])[1:] - np.asarray(vals['snap'])[:-1]).max()) <= 0.2 and
          abs(float(vals['snap'][-1]) - float(vals['phase'][-1])) < 0.26)
    res['info']['values'] = {k: [round(float(np.min(v)), 3), round(float(np.max(v)), 3)] for k, v in vals.items()}
    # ------------------------------------------------------------------------------------ the six changes
    ed = {}
    for k in ('FXP_TRUCHET', 'FXP_NET', 'FXP_FORMATION', 'FXP_FLIP', 'FXP_CIRCUIT', 'FXP_SPEAKER'):
        t0 = time.time()
        defaults.apply(k, sc)
        st = json.loads(sc.get('mx_fxp_before', '{}'))
        ed[k] = st.get('edit', '')
        d = F.drive_object(sc)
        ids = fxp_ids()
        res['timing'][k] = round(time.time() - t0, 2)
        log(k, ed[k])
        if k == 'FXP_TRUCHET':
            md = next(m for o in ids if isinstance(o, bpy.types.Object) for m in o.modifiers
                      if m.name.startswith('FX Truchet'))
            check('Truchet: its turns take a third of a beat (Snap %.2f)' % getattr(
                md.properties.inputs, E._ident(md, 'Snap')).value,
                abs(getattr(md.properties.inputs, E._ident(md, 'Snap')).value - 0.33) < 1e-4)
        if k == 'FXP_NET':
            check('Net Wave: its ripples read the kick (%d drivers), none the beat' % drivers_reading(ids, 'kick'),
                  drivers_reading(ids, 'kick') >= 2 and drivers_reading(ids, 'beat') == 0)
        if k == 'FXP_FORMATION':
            check('Formation: the knot and its patch read snap (%d drivers)' % drivers_reading(ids, 'snap'),
                  drivers_reading(ids, 'snap') >= 4)
        if k == 'FXP_FLIP':
            mats = [m for m in ids if isinstance(m, bpy.types.Material) and m.node_tree and
                    m.node_tree.nodes.get('MX Beats') is not None]
            ok = bool(mats)
            if ok:
                t = mats[0].node_tree
                fc = next(f for f in t.animation_data.drivers if 'MX Beats' in f.data_path)
                ok = fc.driver.variables[0].targets[0].data_path == '["count"]' and \
                    t.nodes['Math.004'].inputs[1].default_value == 0.0
            check('Flip Wall: its tiles take the next colour on each beat (count drives the tone), no white ring',
                  ok)
        if k == 'FXP_CIRCUIT':
            md = next(m for o in ids if isinstance(o, bpy.types.Object) for m in o.modifiers
                      if m.name.startswith('FX Circuit'))
            t = md.node_group
            st_c = [n for n in t.nodes if n.bl_idname == 'GeometryNodeStoreNamedAttribute' and
                    n.inputs['Name'].default_value == 'crest']
            head = t.nodes['Math.030'].inputs[0].links[0].from_node
            check('Circuit Pulse: no ring from the middle (%d crest stores at 0), the pulses on the beat' % len(st_c),
                  st_c and all(not n.inputs['Value'].is_linked and n.inputs['Value'].default_value == 0.0
                               for n in st_c) and head.operation == 'SUBTRACT')
            # the lit traces change from one beat to the next
            ob = next(o for o in ids if isinstance(o, bpy.types.Object) and md.name in o.modifiers)

            def lit(frame):
                sc.frame_set(frame)
                dg = bpy.context.evaluated_depsgraph_get()
                ev = ob.evaluated_get(dg)
                att = ev.data.attributes.get('pulse')
                if att is None:
                    return None
                v = np.empty(len(att.data), np.float32)
                att.data.foreach_get('value', v)
                return v
            f1, f2 = int(start + bf[8] + 2), int(start + bf[9] + 2)
            v1, v2 = lit(f1), lit(f2)
            ok = v1 is not None and v2 is not None and v1.max() > 0.2 and v2.max() > 0.2 and \
                float(np.corrcoef((v1 > 0.05).astype(float), (v2 > 0.05).astype(float))[0, 1]) < 0.5
            check('Circuit Pulse: other traces light up on the next beat (lit %.0f %% / %.0f %%)' % (
                100 * float((v1 > 0.05).mean()) if v1 is not None else -1,
                100 * float((v2 > 0.05).mean()) if v2 is not None else -1), ok)
        if k == 'FXP_SPEAKER':
            o = next(o for o in ids if isinstance(o, bpy.types.Object) and any(m.name.startswith('FX Speaker')
                                                                              for m in o.modifiers))
            fc = next(f for f in o.animation_data.drivers if 'properties.inputs' in f.data_path and
                      f.driver.variables and f.driver.variables[0].targets[0].data_path == '["kick"]')
            check('Speaker Build: its explode reads the kick (%s)' % fc.driver.expression, 'kick' in
                  fc.driver.expression)
    res['info']['edits'] = ed
    # Preset Settings shows for an FX Playlist preset (it has no Mixxer layers: the panel's poll looked only at those)
    pt = getattr(bpy.types, 'MIXXER_PT_preset_adjust', None)
    check('Preset Settings shows for an FX Playlist preset (%s on, %d Mixxer layers)' % (
        sc.get('mx_preset'), len(layers.layer_objects())),
        pt is not None and sc.get('mx_fxp') and bool(pt.poll(bpy.context)))
    # ------------------------------------------------------------------------------------ combos
    for k in COMBOS:
        t0 = time.time()
        defaults.apply(k, sc)
        res['timing'][k] = round(time.time() - t0, 2)
        st = json.loads(sc.get('mx_fxp_before', '{}'))
        d = F.drive_object(sc)
        drives = [o for o in sc.objects if F.DRIVE_TAG in o.keys()]
        cams = [o for o in sc.objects if o.type == 'CAMERA' and o.get(F.TAG)]
        ids = fxp_ids()
        other = 0
        for i in ids:
            ad = getattr(i, 'animation_data', None)
            for fc in (ad.drivers if ad else []):
                for v in fc.driver.variables:
                    t = v.targets[0].id
                    if t is not None and isinstance(t, bpy.types.Object) and F.DRIVE_TAG in t.keys() and t != d:
                        other += 1
        spec = E.COMBOS[k]
        res['info'][k] = {'notes': st.get('combo'), 'objects': len([o for o in ids if isinstance(o,
                                                                                               bpy.types.Object)])}
        check('%s (%s): in, one FX Drive (%d), one camera of its own (%d), every driver on that drive (%d others)' % (
            k, spec['name'], len(drives), len(cams), other), len(drives) == 1 and len(cams) == 1 and other == 0 and
            sc.get(F.TAG) == spec['main'] and not any('failed' in str(x) for x in (st.get('combo') or [])),
            st.get('combo'))
        if spec['kind'] == 'medley':
            groups_ = json.loads(sc['mx_fxp_combo'])['groups']
            o2 = bpy.data.objects.get(groups_[1][0])
            fc = next(f for f in o2.animation_data.action.layers[0].strips[0].channelbags[0].fcurves
                      if f.data_path == 'hide_render')
            cuts = [int(p.co[0]) for p in fc.keyframe_points][1:]
            # (a cut is on the frame the bar line sounds in: the first frame whose phase reached the 4-bar mark)
            phc = [(float(ph[c - start - 1]), float(ph[c - start])) for c in cuts if 1 <= c - start < len(ph)]
            ok = len(cuts) >= 2 and all(math.floor(b_) % 4 == 0 and math.floor(a_) < math.floor(b_)
                                        for a_, b_ in phc)
            check('%s: cut on the bar lines, every 4 bars (%d cuts, phase there %s)' % (
                k, len(cuts), [round(x[1], 2) for x in phc[:4]]), ok)
        if spec['kind'] == 'portal':
            mats = [m for m in ids if isinstance(m, bpy.types.Material) and m.node_tree and
                    m.node_tree.nodes.get('MX Window') is not None]
            ok = len(mats) == 1 and mats[0].surface_render_method == 'BLENDED'
            if ok:
                scr = next(o for o in ids if isinstance(o, bpy.types.Object) and o.type == 'MESH' and
                           o.material_slots and o.material_slots[0].material == mats[0])
                main_scr = next(o for o in ids if isinstance(o, bpy.types.Object) and o.type == 'MESH' and
                                o != scr and not o.modifiers and o.material_slots)
                c = E.world(sc.camera).translation
                ok = (E.world(scr).translation - c).length < (E.world(main_scr).translation - c).length
            check('%s: the window (%s) is in front of the main screen, see-through outside its round' % (
                k, mats[0].name if mats else None), ok)
        if spec['kind'] == 'object':
            check('%s: the object\'s world (%s)' % (k, sc.world.name if sc.world else None),
                  sc.world is not None and 'Crystal' in sc.world.name)
        # every frame of the song evaluates (a few of them)
        try:
            for f in (start + 10, start + 400, start + 900):
                sc.frame_set(int(f))
            bpy.context.view_layer.update()
            ev_ok = True
        except Exception as e:
            ev_ok = False
            log('eval', e)
        check('%s: plays (frames evaluate)' % k, ev_ok)
    # back out: nothing of it stays
    defaults.apply('FXP_PLEXUS', sc)
    stage_back = getattr(bpy.ops.mixxer, 'house_stage', None)
    from mixxer.viz import rigs
    rigs.restore()
    left = fxp_ids()
    check('House Stage Back after the combos: nothing of them stays (%d tagged left)' % len(left), not left and
          bpy.data.collections.get(F.COLL) is None and not sc.get('mx_fxp_combo'), [i.name for i in left][:8])
    # ------------------------------------------------------------------------------------ live: the grid's lock
    L = fxdrive.Live(24.0)
    P = np.ones(1025)
    fq = np.linspace(0, 24000, 1025)
    out = L.step(P, fq, 0.1, 1 / 24.0)
    k0 = out['kcount']
    out = L.lock(out, 16.0, 120.0, 1.0)
    check('Live: locked on, the beat count 16 is phase 4, a beat now, a kick now (%s)' % {
        k: round(out[k], 3) for k in ('phase', 'beat', 'count', 'kick', 'kcount')},
        abs(out['phase'] - 4.0) < 1e-6 and out['beat'] > 0.99 and out['count'] == 16 and out['kick'] == 1.0 and
        out['kcount'] == k0 + 1 and out['kago'] == 0.0)
    save()
    # ------------------------------------------------------------------------------------ the simulations
    if WHAT == 'all':
        from mixxer.viz import fxp_sims
        for k in ('FXP_SIM_SMOKE_FILL', 'FXP_SIM_MELT'):
            sk = defaults.PRESETS[k][4]['fxp']
            check('%s: not baked before (a fresh cache)' % k, not fxp_sims.baked(sk))
            t0 = time.time()
            defaults.apply(k, sc)
            res['timing'][k] = round(time.time() - t0, 2)
            st = fxp_sims.stamp(sk)
            check('%s: baked the first time it is put on (%.0f s, %s)' % (k, res['timing'][k], st and {
                n: (dd['files'], dd['mb']) for n, dd in st['domains'].items()}), fxp_sims.baked(sk))
            sim = json.loads(sc.get('mx_fxp_sim', '{}'))
            doms = fxp_sims._domains(sc)
            d0 = doms[0][1].domain_settings if doms else None
            check('%s: its domain reads the song\'s folder of links (%s, every %s bars)' % (
                k, sim.get('song_dir', '')[-40:], sim.get('bars')), d0 is not None and
                d0.cache_directory.startswith(sim.get('song_dir', '?')) and sim.get('bars') in (2, 4, 8, 16))
            pairs, bars = fxp_sims.mapping(sc, sk)
            s0 = fxp_sims.SIMS[sk]['shot'][0]
            restarts = [i for i in range(1, len(pairs)) if pairs[i][1] == s0 and pairs[i - 1][1] != s0]
            # (on the frame the bar line sounds in: the first frame whose phase reached it)
            phr = [(float(ph[pairs[i][0] - start - 1]), float(ph[pairs[i][0] - start])) for i in restarts]
            check('%s: the shot starts again on the bar lines (%d times, every %d bars; phase there %s)' % (
                k, len(restarts), bars, [round(x[1], 2) for x in phr[:4]]),
                restarts and all(math.floor(b_) > math.floor(a_) and
                                 (math.floor(b_) - math.ceil(float(ph[0]) - 1e-6)) % bars == 0 for a_, b_ in phr))
            # what is read: right after a restart the start of the shot, later the shot's later frames
            dom = doms[0][0]

            def amount(frame):
                sc.frame_set(frame)
                dg = bpy.context.evaluated_depsgraph_get()
                ev = dom.evaluated_get(dg)
                ds = ev.modifiers[doms[0][1].name].domain_settings
                if ds.domain_type == 'GAS':
                    return float(np.asarray(ds.density_grid[:], np.float64).sum())
                return float(len(ev.data.vertices))
            r = restarts[0] if restarts else 0
            fa, fb_ = pairs[r][0] + 1, pairs[min(len(pairs) - 1, r + 60)][0]
            va, vb = amount(fa), amount(fb_)
            vc = amount(pairs[min(len(pairs) - 1, r + 60)][0] - (pairs[r][0] - pairs[0][0]))
            res['info'][k] = {'a': va, 'b': vb, 'same_shot_frame_first_play': vc, 'restarts': restarts[:6]}
            check('%s: plays the shot again after the restart (%.0f just after, %.0f 60 frames on = %.0f the first '
                  'time through)' % (k, va, vb, vc), vb > 0 and abs(vb - vc) <= 1e-3 * max(1.0, vc) and va != vb)
        # the second time: no bake (kept), the song's links again
        t0 = time.time()
        defaults.apply('FXP_SIM_SMOKE_FILL', sc)
        check('the second time it is put on, no bake (%.1f s)' % (time.time() - t0), time.time() - t0 < 20)
        rigs.restore()
        check('the simulation preset goes cleanly (engine back to %s)' % sc.render.engine,
              not fxp_ids() and sc.render.engine == 'BLENDER_EEVEE')
        # Cancel (under the progress bar) stops a bake that is running: left unbaked, its part-files gone
        started = fxp_sims.bake('sim_steam', sc, wait=False)
        time.sleep(4.0)
        running = fxp_sims.baking('sim_steam')
        n_stop = fxp_sims.cancel(sc)
        check('Cancel stops a bake that is running (%d stopped: Coffee Steam left unbaked, its part-files gone; '
              'status %r)' % (n_stop, sc.mixxer.status),
              started and running and n_stop == 1 and not fxp_sims.baking('sim_steam') and
              not fxp_sims.baked('sim_steam') and not os.path.isdir(fxp_sims.shot_dir('sim_steam')) and
              not sc.mixxer.busy)
        # saved with one on and opened again: its smoke, the song's links made again when they are gone
        defaults.apply('FXP_SIM_SMOKE_FILL', sc)
        sim0 = json.loads(sc.get('mx_fxp_sim', '{}'))
        fp = os.path.join(OUT, 'sim_saved.blend')
        bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True)
        moved = sim0['song_dir'] + '_gone'
        if os.path.isdir(moved):
            shutil.rmtree(moved)
        os.replace(sim0['song_dir'], moved)
        bpy.ops.wm.open_mainfile(filepath=fp, load_ui=False)
        sc = bpy.context.scene
        doms = fxp_sims._domains(sc)
        sim1 = json.loads(sc.get('mx_fxp_sim', '{}'))
        pairs, _bars = fxp_sims.mapping(sc, 'sim_smoke_fill')
        later = next((f for f, s_ in pairs if s_ == fxp_sims.SIMS['sim_smoke_fill']['shot'][0] + 60), pairs[0][0])
        sc.frame_set(later)
        dg = bpy.context.evaluated_depsgraph_get()
        ev = doms[0][0].evaluated_get(dg) if doms else None
        dens = float(np.asarray(ev.modifiers[doms[0][1].name].domain_settings.density_grid[:], np.float64).sum()) \
            if ev is not None else -1.0
        check('saved with Fill a Shape with Smoke on, its song links gone, opened again: the links made again and the '
              'smoke there (density %.0f on frame %d)' % (dens, later),
              doms and sim1.get('song_dir') == sim0['song_dir'] and
              os.path.exists(os.path.join(sim0['song_dir'], '.ready')) and
              doms[0][1].domain_settings.cache_directory.startswith(sim0['song_dir']) and dens > 1.0)
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
save()
n_ok = sum(1 for v in res['checks'].values() if v)
log('DONE %d/%d errors %d' % (n_ok, len(res['checks']), len(res['errors'])))
