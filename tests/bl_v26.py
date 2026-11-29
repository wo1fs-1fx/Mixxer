"""Background test for v26: the artists' patterns, tunnels and repeats, and Mixxer's default presets.

Checks the v26 node groups (the eight Looks' visualizers, the new sets' pieces, the four Visualizer Effects) build with
every link valid and every menu's choices; the registries (Looks by artist with their camera bands, the sets and
effects listed after the earlier ones, the Halftone and Veil surfaces, the Visual FX and their two chains); each new
Look on a real song (geometry, no NaN, the light attributes every surface reads, different on a loud and a quiet
frame, exact when scrubbed, its cost a frame); each new set (built into MX_Env, every driver valid and a simple
expression, something in it following the music, exact when scrubbed); each new effect on Waveform Ribbons (on vs off
at the same frame); the surfaces; the Visual FX in the compositor; every default preset (what it names exists, it
builds, its effects and Visual FX chain, the next preset taking a chain it brought off, My Looks keeping it); the
panels and menus that list them; the new logo and icon. Renders each preset at the end (optional).

Blender -b --factory-startup --python bl_v26.py -- <src> <analysis_dir> <out_dir> [render_pct] [what]
what: all (default) | build | looks | sets | effects | presets | renders. The analysis folder is copied first.
Writes result.json (and preset_<KEY>.png with renders).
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
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', 'stems', 'analyses', '_camstrip'))
res = {'errors': [], 'checks': {}, 'timing': {}, 'values': {}}


def log(*a):
    print('MXV26', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def save():
    with open(os.path.join(OUT, 'result.json'), 'w') as fh:
        json.dump(res, fh, indent=1, default=str)


class _L:
    """A layout that records what a panel draws (labels, operators, properties)."""

    def __init__(self):
        self.items = []

    def _sub(self, *a, **k):
        return self
    row = column = box = split = grid_flow = column_flow = _sub

    def label(self, text='', **k):
        self.items.append(('label', text))

    def operator(self, idname, text='', **k):
        self.items.append(('op', idname, text))
        return type('Op', (), {})()

    def operator_menu_enum(self, idname, prop, text='', **k):
        self.items.append(('menu_enum', idname, text))

    def prop(self, data, name, text='', **k):
        self.items.append(('prop', name, text))

    def menu(self, idname, text='', **k):
        self.items.append(('menu', idname, text))

    def __getattr__(self, name):
        if name.startswith('_'):
            raise AttributeError(name)
        return lambda *a, **k: self

    def texts(self):
        return [x[-1] for x in self.items if x[0] in ('label', 'op', 'menu_enum', 'prop', 'menu')]


def ev(o):
    dg = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(dg)
    me = e.to_mesh()
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get('co', co)
    at = {}
    for a in me.attributes:
        if a.name.startswith('mx_') and a.data_type == 'FLOAT' and a.domain == 'POINT':
            v = np.empty(n, np.float32)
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


def driven_values(pairs):
    out = []
    for idb, fc in pairs:
        try:
            out.append(float(fc.evaluate(bpy.context.scene.frame_current)))
        except Exception:
            out.append(0.0)
    return np.array(out, np.float64)


def env_state():
    """What the set shows now: its driven values and its geometry-node pieces' geometry."""
    from mixxer.viz import envs
    objs = envs.env_objects()
    pairs = all_drivers(objs)
    bpy.context.view_layer.update()
    vals = []
    for idb, fc in pairs:                          # the driven properties' current values
        try:
            v = idb.path_resolve(fc.data_path)
            v = v[fc.array_index] if hasattr(v, '__len__') and not isinstance(v, str) else v
            vals.append(float(v))
        except Exception:
            vals.append(0.0)
    geo = []
    for o in objs:
        if o.type == 'MESH' and any(m.type == 'NODES' for m in o.modifiers):
            c, a = ev(o)
            geo.append((c, a))
    return np.array(vals, np.float64), geo


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, defaults, presets, ui, vfx, vfxpresets
    from mixxer.viz import (effects, effects_v26, envs, envs_v26a, envs_v26b, groups, groups_sets_v26a,
                            groups_sets_v26b, groups_v26, layers, looks_v26, materials, surfaces)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    from mixxer.viz import scene as stage
    stage.build_stage('BLOOD', info['fps'])
    fps = info['fps']
    chan = bpy.data.objects['MX_DATA_Chan']
    start = int(chan.get('mx_start', sc.frame_start))
    a = chan.data.attributes['ch_kick']
    kick = np.empty(len(a.data), np.float32)
    a.data.foreach_get('value', kick)
    secs = info.get('sections', [])
    drop = next((s for s in secs if s.get('drop_start') or s.get('label') == 'Drop'), secs[len(secs) // 2])
    i0 = int((drop['start'] + 2.0) * fps)
    FL = start + i0 + int(np.argmax(kick[i0:i0 + 5 * fps]))                     # on a kick in the first drop
    i1 = FL - start
    FQ = start + i1 - 12 + int(np.argmin(kick[i1 - 12:i1 - 2]))                 # between hits just before it
    FX_ = start + i1 + 3 * fps                                                    # somewhere else, for scrubbing
    log('song', info.get('name'), 'loud', FL, 'quiet', FQ)
    icons = set(bpy.types.UILayout.bl_rna.functions['label'].parameters['icon'].enum_items.keys())

    # ================================================================== the groups build clean
    names = list(groups_v26.BUILDERS) + list(groups_sets_v26a.BUILDERS) + list(groups_sets_v26b.BUILDERS) + \
        [effects.group_of(k) for k in effects_v26.ORDER]
    for name in names:
        try:
            t = groups.ensure(name, force=True)
        except Exception:
            res['errors'].append((name, traceback.format_exc()))
            check('%s: builds' % name, False, traceback.format_exc()[-300:])
            continue
        bad = [(lk.from_node.name, lk.from_socket.name, lk.to_node.name, lk.to_socket.name) for lk in t.links
               if not lk.is_valid]
        nomenu = [it.name for it in groups._menus(t) if not groups._first_item(t, it.identifier)]
        check('%s: builds, every link valid, every menu with its choices' % name, not bad and not nomenu,
              bad[:3], nomenu)
    check('every v26 group has a version (rebuilt when it changes)',
          all(getattr(groups.BUILDERS[n], 'version', None) is not None for n in names if n in groups.BUILDERS))
    save()
    if WHAT == 'build':
        raise SystemExit

    # ================================================================== registries
    NEWL = list(looks_v26.NEW)
    check('the v26 Looks: eight, each a kind with its icon and a camera band',
          len(NEWL) == 8 and all(k in layers.LOOKS and k in layers.CAM_BAND for k in NEWL) and
          all(layers.LOOKS[k][2] in icons for k in NEWL), NEWL)
    lg = dict(layers.LOOK_GROUPS)
    check('the v26 Looks are listed under their artists',
          all(any(k in ks for _a, ks in layers.LOOK_GROUPS[1:]) for k in NEWL) and
          lg.get('Ducky 3D', [])[:1] == ['COMETS'] and 'RIPPLES' in lg.get('Ducky 3D', []), layers.LOOK_GROUPS[1:])
    newsets = list(envs_v26a.ORDER) + list(envs_v26b.ORDER)
    check('the eight new sets, after the earlier ones, by artist',
          len(newsets) == 8 and envs.ORDER[envs.ORDER.index(newsets[0]):envs.ORDER.index(newsets[0]) + 8] ==
          newsets and all(k in envs.ENVS for k in newsets) and
          all(any(k in ks for _a, ks in envs.GROUPS) for k in newsets) and
          all(envs.ENVS[k][2] in icons for k in newsets), newsets, [g for g, _ in envs.GROUPS])
    v26fx = list(effects_v26.ORDER)
    check('the four new Visualizer Effects come after the Sim Lab\'s',
          len(v26fx) == 4 and effects.ORDER[-4:] == v26fx and [a for a, _ in effects.GROUPS][:3] ==
          ['Ducky 3D', 'CGMatter', 'Sim Lab'] and all(effects.EFFECTS[k][2] in icons for k in v26fx), v26fx)
    kinds = [k for k, _l, _d in surfaces.KINDS]
    check('the Halftone and Veil surfaces are in the Surface menu', 'HALFTONE' in kinds and 'VEIL' in kinds, kinds)
    newvfx = [k for k in ('focus_lines', 'halftone', 'impact', 'dither') if k in vfx.VFX]
    check('the four new Visual FX and their two chains', len(newvfx) == 4 and 'MANGA' in vfxpresets.PRESETS and
          'PRINT' in vfxpresets.PRESETS and vfxpresets.ORDER[:11] == ['CLUB', 'VHS', 'GLITCH', 'KALEIDO', 'DREAM',
                                                                      'CINEMA', 'NEON', 'MIRROR', 'ARCADE', 'NOIR',
                                                                      'IMPACT'], newvfx)
    save()

    # ================================================================== each new Look on the song
    if WHAT in ('all', 'looks'):
        envs.apply_env('VOID')
        for k in NEWL:
            try:
                layers.apply_look(k)
                objs = layers.layer_objects()
                ok_geo, ok_attr, ok_diff, ok_scrub, ms = True, True, True, True, 0.0
                for o in objs:
                    ev_at(o, FL - 1)                        # (warm: the first evaluation builds the group)
                    t0 = time.time()
                    L = ev_at(o, FL)
                    ms = max(ms, (time.time() - t0) * 1000)
                    Q = ev_at(o, FQ)
                    ev_at(o, FX_)
                    L2 = ev_at(o, FL)
                    ok_geo &= len(L[0]) > 0 and not np.isnan(L[0]).any()
                    ok_attr &= all(n in L[1] for n in ('mx_val', 'mx_glow', 'mx_age'))
                    ok_diff &= not same(L, Q)
                    ok_scrub &= same(L, L2)
                res['timing']['look ' + k] = round(ms, 1)
                check('Look %s: geometry, no NaN, the light attributes' % k, ok_geo and ok_attr)
                check('Look %s: a loud and a quiet frame differ' % k, ok_diff)
                check('Look %s: exact when scrubbed (%.0f ms a frame)' % (k, ms), ok_scrub)
            except Exception:
                res['errors'].append((k, traceback.format_exc()))
                check('Look %s builds' % k, False, traceback.format_exc()[-400:])
        save()

    # ================================================================== each new set
    if WHAT in ('all', 'sets'):
        layers.apply_look('RIBBONS')
        for k in newsets:
            try:
                t0 = time.time()
                envs.apply_env(k)
                res['timing']['set ' + k] = round(time.time() - t0, 2)
                objs = envs.env_objects()
                pairs = all_drivers(objs)
                bad = bad_drivers(pairs)
                check('set %s: built (%d objects), every driver valid and simple (%d)' % (k, len(objs), len(pairs)),
                      len(objs) > 2 and not bad and sc.get('mx_env') == k, bad[:3])
                sc.frame_set(FL)
                vl, gl = env_state()
                sc.frame_set(FQ)
                vq, gq = env_state()
                moves = (len(vl) and float(np.abs(vl - vq).max()) > 1e-4) or \
                    any(not same(a_, b_) for a_, b_ in zip(gl, gq))
                check('set %s: follows the music (a loud and a quiet frame differ)' % k, moves)
                sc.frame_set(FX_)
                env_state()
                sc.frame_set(FL)
                vl2, gl2 = env_state()
                check('set %s: exact when scrubbed' % k, np.allclose(vl, vl2) and
                      all(same(a_, b_) for a_, b_ in zip(gl, gl2)))
            except Exception:
                res['errors'].append((k, traceback.format_exc()))
                check('set %s builds' % k, False, traceback.format_exc()[-400:])
        envs.apply_env('VOID')
        check('back to Void: the sets clean up after themselves',
              not [o for o in envs.env_objects() if not o.name.startswith('MX_EnvCtrl')], [o.name for o in
                                                                                            envs.env_objects()][:5])
        save()

    # ================================================================== each new effect
    if WHAT in ('all', 'effects'):
        for look in ('RIBBONS', 'ORB', 'OPART'):
            for k in v26fx:
                try:
                    layers.apply_look(look)
                    o = layers.layer_objects()[0]
                    m = effects.add(o, k)
                    m.show_viewport = False
                    ev_at(o, FL - 1)                        # (warm: the first evaluation builds the group)
                    t0 = time.time()
                    off = ev_at(o, FL)
                    t_off = time.time() - t0
                    m.show_viewport = True
                    ev_at(o, FL - 1)
                    t0 = time.time()
                    on = ev_at(o, FL)
                    ms = max(0.0, time.time() - t0 - t_off) * 1000      # what the effect adds to a frame
                    ok = len(on[0]) > 0 and not np.isnan(on[0]).any()
                    check('effect %s on %s: runs, no NaN, changes it (%.0f ms)' % (k, look, ms),
                          ok and not same(off, on))
                    if look == 'RIBBONS':
                        res['timing']['effect ' + k] = round(ms, 1)
                        ev_at(o, FX_)
                        check('effect %s: exact when scrubbed' % k, same(on, ev_at(o, FL)))
                except Exception:
                    res['errors'].append((k + '@' + look, traceback.format_exc()))
                    check('effect %s on %s' % (k, look), False, traceback.format_exc()[-400:])
        layers.apply_look('RIBBONS')
        sc.mixxer.active_layer = 0
        P_ = type('P', (), {})()
        P_.layout = _L()
        ui.draw_layer_fx(P_, bpy.context)
        tx = P_.layout.texts()
        heads = [t for t in tx if t.startswith('Add: ')]
        check('the Visualizer Effects panel: each artist once, every v26 effect a button', len(heads) == len(set(heads))
              and all(effects.EFFECTS[k][0] in tx for k in v26fx), heads)
        save()

    # ================================================================== surfaces and Visual FX
    if WHAT in ('all', 'effects', 'presets'):
        for kind in ('HALFTONE', 'VEIL'):
            try:
                mat = surfaces.make(kind, 'MX_Test_' + kind, 'BLOOD')
                ok = surfaces.kind_of(mat) == kind and all(materials.knob(mat, nm) is not None for nm in
                                                           surfaces.SHARED_VALUES + surfaces.SHARED_COLORS)
                layers.apply_look('RIBBONS')
                o = layers.layer_objects()[0]
                vm = layers.viz_mod(o)
                lm = layers.get_input(vm, 'Material')
                materials.knob(lm, 'MX Glow').default_value = 3.3
                sw = surfaces.swap(lm, kind)
                check('surface %s: built with the shared knobs, a layer swaps to it keeping its glow' % kind,
                      ok and surfaces.kind_of(sw) == kind and
                      abs(materials.knob(sw, 'MX Glow').default_value - 3.3) < 1e-6)
            except Exception:
                res['errors'].append((kind, traceback.format_exc()))
                check('surface %s' % kind, False, traceback.format_exc()[-300:])
        try:                                     # My Looks keep the Halftone's own knobs
            layers.apply_look('RIBBONS')
            o = layers.layer_objects()[0]
            lm = surfaces.swap(layers.get_input(layers.viz_mod(o), 'Material'), 'HALFTONE')
            materials.knob(lm, 'MX Dots').default_value = 44.0
            materials.knob(lm, 'MX Ink').default_value = 0.7
            d = presets.capture(sc)
            layers.apply_look('RIBBONS')
            presets.apply(sc, d)
            m2 = layers.get_input(layers.viz_mod(layers.layer_objects()[0]), 'Material')
            check('My Looks keep a Halftone layer: its kind, Dot Cells and Ink', surfaces.kind_of(m2) == 'HALFTONE' and
                  abs(materials.knob(m2, 'MX Dots').default_value - 44.0) < 1e-4 and
                  abs(materials.knob(m2, 'MX Ink').default_value - 0.7) < 1e-4, surfaces.kind_of(m2))
        except Exception:
            res['errors'].append(('halftone my looks', traceback.format_exc()))
            check('My Looks keep a Halftone layer', False, traceback.format_exc()[-300:])
        for vt in newvfx:
            try:
                it = vfx.add('master', vt)
                vfx.sync(sc)
                nt = vfx.comp_tree(sc)
                bad = [lk for lk in nt.links if not lk.is_valid]
                grp = [n for n in nt.nodes if n.type == 'GROUP' and n.node_tree is not None and
                       n.node_tree.get('mx_fid') == it['id']] or [n for n in nt.nodes if n.type == 'GROUP']
                badg = [lk for n in grp for lk in n.node_tree.links if not lk.is_valid]
                check('Visual FX %s: builds in the compositor, every link valid' % vt, not bad and not badg)
                vfx.remove_node(it['id'])
                from mixxer import fx as fxm
                fxm.remove(it['id'])
            except Exception:
                res['errors'].append((vt, traceback.format_exc()))
                check('Visual FX %s' % vt, False, traceback.format_exc()[-300:])
        save()

    # ================================================================== the default presets
    if WHAT in ('all', 'presets', 'renders'):
        P = defaults.PRESETS
        check('the default presets: at least two for each of the nine artists, in their order',
              [a for a, _ in defaults.GROUPS] == defaults.ARTISTS and all(len(ks) >= 2 for _a, ks in defaults.GROUPS)
              and len(P) == len(defaults.ORDER) == len(set(defaults.ORDER)), [(a, len(ks)) for a, ks in
                                                                             defaults.GROUPS])
        missing = []
        for k in defaults.ORDER:
            label, artist, icon, desc, spec = P[k]
            if icon not in icons:
                missing.append((k, 'icon', icon))
            if spec.get('look') is not None and spec.get('look') not in layers.LOOKS:    # (v28: None = no Look)
                missing.append((k, 'look', spec.get('look')))
            if spec.get('env', 'VOID') not in envs.ENVS:
                missing.append((k, 'env', spec.get('env')))
            if spec.get('palette') and spec['palette'] not in materials.PALETTES:
                missing.append((k, 'palette', spec['palette']))
            if spec.get('surface') and spec['surface'] not in kinds:
                missing.append((k, 'surface', spec['surface']))
            if spec.get('vfx') and spec['vfx'] not in vfxpresets.PRESETS:
                missing.append((k, 'vfx', spec['vfx']))
            for _n, fk, _v in spec.get('fx') or []:
                if fk not in effects.EFFECTS:
                    missing.append((k, 'effect', fk))
        check('everything each preset names exists (Look, set, accent, surface, effects, Visual FX, icon)',
              not missing, missing[:6])
        for k in defaults.ORDER:
            try:
                t0 = time.time()
                defaults.apply(k, sc)
                dt = time.time() - t0
                spec = P[k][4]
                objs = layers.layer_objects()
                stack = [effects.kind_of(m) for o in objs for m in effects.fx_mods(o)]
                want = [fk for _n, fk, _v in spec.get('fx') or []]
                ok = (sc.get('mx_preset') == k and sc.get('mx_env') == spec.get('env', 'VOID') and
                      sc.get('mx_look') == (spec.get('look') or '') and
                      (len(objs) > 0) == (spec.get('look') is not None) and
                      all(w in stack for w in want) and
                      (not spec.get('palette') or sc.get('mx_palette') == spec['palette']) and
                      (sc.get('mx_vfx_preset', '') == (spec.get('vfx') or '')))
                bad = bad_drivers(all_drivers(list(envs.env_objects()) + objs))
                sc.frame_set(FL)
                geo = all(len(ev(o)[0]) > 0 or n_geo(o) > 0 for o in objs)   # (v36: instances, point clouds)
                res['timing']['preset ' + k] = round(dt, 2)
                check('preset %s: builds its set, Look, accent, effects and Visual FX (%.1f s), drivers valid' % (k, dt),
                      ok and not bad and geo, sc.get('mx_env'), sc.get('mx_look'), sc.get('mx_vfx_preset'), stack,
                      bad[:2])
            except Exception:
                res['errors'].append((k, traceback.format_exc()))
                check('preset %s' % k, False, traceback.format_exc()[-400:])
        # a chain a preset brought goes with the next preset that has none; one you picked stays
        withv = next(k for k in defaults.ORDER if P[k][4].get('vfx'))
        without = next(k for k in defaults.ORDER if not P[k][4].get('vfx'))
        defaults.apply(withv, sc)
        defaults.apply(without, sc)
        took_off = sc.get('mx_vfx_preset', '') == ''
        defaults.apply(withv, sc)
        vfxpresets.apply('CINEMA')
        sc['mx_vfx_preset'] = 'CINEMA'
        defaults.apply(without, sc)
        check('a Visual FX chain a preset brought goes with the next preset; one you picked stays',
              took_off and sc.get('mx_vfx_preset') == 'CINEMA')
        # a preset's grade and kick flash go with the next preset (they never leak into it)

        def grade():
            g = envs._post_get(['exposure', 'bloom', 'threshold', 'saturation', 'vignette', 'grain', 'dispersion'])
            g['flash'] = float(sc.get('mx_flash', 0.0))
            return g
        k1 = next(k for k in defaults.ORDER if P[k][4].get('flash') is not None and P[k][4].get('post'))
        k2 = next(k for k in defaults.ORDER if P[k][4].get('flash') is None and not P[k][4].get('post'))
        defaults.apply(k2, sc)
        g0 = grade()
        defaults.apply(k1, sc)
        g1 = grade()
        defaults.apply(k2, sc)
        g2 = grade()
        check('a preset\'s grade and kick flash go with the next preset (%s, then %s again)' % (k1, k2),
              g1 != g0 and all(abs(g0[n] - g2.get(n, 1e9)) < 1e-5 for n in g0), g0, g1, g2)
        # My Looks keep a preset (its layers, their effects, the set)
        k = next(k for k in defaults.ORDER if P[k][4].get('fx'))
        defaults.apply(k, sc)
        d = presets.capture(sc)
        defaults.apply('CGM_ASCII' if k != 'CGM_ASCII' else 'ED_RAZOR', sc)
        presets.apply(sc, d)
        st2 = [effects.kind_of(m) for o in layers.layer_objects() for m in effects.fx_mods(o)]
        check('My Looks keep a preset: its layers, their effects and its set', sc.get('mx_env') == P[k][4]['env'] and
              all(fk in st2 for _n, fk, _v in P[k][4]['fx']) and len(d['layers']) == len(layers.layer_objects()),
              st2)
        # the panels and menus list them
        L = _L()
        ctx = type('C', (), {'scene': sc, 'window_manager': bpy.context.window_manager})()
        defaults.draw(L, ctx)
        txt = L.texts()
        check('the Presets panel lists every preset under its artist',
              all(a in txt for a in defaults.ARTISTS) and all(P[k][0] in txt for k in defaults.ORDER))
        m = type('M', (), {})()
        m.layout = _L()
        from mixxer import addon
        addon.MIXXER_MT_presets.draw(m, ctx)
        check('the Mixxer menu has a Presets submenu with them all',
              len([x for x in m.layout.items if x[0] == 'op' and x[1] == 'mixxer.apply_preset']) == len(P))
        check('the Library has a Presets tab', 'PRESETS' in [i.identifier for i in
                                                             ui.MixxerUI.bl_rna.properties['lib_tab'].enum_items])
        save()

    # ================================================================== the logo and the icon
    if WHAT in ('all', 'presets'):
        npz = os.path.join(SRC, 'mixxer', 'assets', 'wordmark.npz')
        rgba = np.load(npz)['rgba']
        check('the welcome logo: premultiplied RGBA, about as tall as wide', rgba.dtype == np.uint8 and
              rgba.shape[2] == 4 and 0.6 < rgba.shape[0] / float(rgba.shape[1]) < 1.4 and
              int((rgba[..., :3].max(axis=2) > rgba[..., 3]).sum()) == 0, rgba.shape)
        br = os.path.join(os.path.dirname(SRC), 'branding')
        im = bpy.data.images.load(os.path.join(br, 'Mixxer_1024.png'))
        sz = tuple(im.size)
        bpy.data.images.remove(im)
        check('the app icon is the new 1024 x 1024 tile, the splash 1002 x 500',
              sz == (1024, 1024) and os.path.exists(os.path.join(br, 'splash_2x.png')))
        save()

    # ================================================================== renders
    if WHAT in ('all', 'renders'):
        sc.render.resolution_percentage = PCT
        sc.eevee.taa_render_samples = 16
        sc.render.image_settings.file_format = 'PNG'
        for k in defaults.ORDER:
            try:
                defaults.apply(k, sc)
                sc.frame_set(FL + int(fps))
                sc.render.filepath = os.path.join(OUT, 'preset_%s.png' % k)
                t0 = time.time()
                bpy.ops.render.render(write_still=True)
                res['timing']['render ' + k] = round(time.time() - t0, 2)
            except Exception:
                res['errors'].append(('render ' + k, traceback.format_exc()))
except SystemExit:
    pass
except Exception:
    res['errors'].append(('main', traceback.format_exc()))
    log('ERROR', traceback.format_exc())
save()
n_ok = sum(1 for v in res['checks'].values() if v)
log('RESULT %d/%d checks ok, %d errors' % (n_ok, len(res['checks']), len(res['errors'])))
