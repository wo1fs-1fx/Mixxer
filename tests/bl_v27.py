"""Background test for v27: the presets redone from the artists' skills, each lit by its artist's own rig with the
house stage off.

Checks the v27 node groups (the thirteen new Looks' visualizers, the three new sets' pieces, the rigs' dust) build
with every link valid and every menu's choices; the registries (the new Looks under their artists with their camera
bands, the new sets after the earlier ones, the thirteen rigs, one artist each); each new Look on a real song
(geometry, no NaN, the light attributes, a loud and a quiet frame differ, exact when scrubbed, its cost a frame);
each new set (built into MX_Env, every driver valid and a simple expression, following the music, exact when
scrubbed, nothing left behind by the next set, the house world back); each rig (the house stage off - its five
lights, the floor and the fog, the fog kept when the set dresses it as its own haze - its lights following the song,
every driver simple, its grade on, and everything back exactly with the next set: the house lights, floor, fog,
world, grade, compositor and knobs); the exposure driver's drop and build terms (an older file's driver learning
them); every default preset (what it names exists, it builds with its rig, the house off, the last preset's rig
gone); My Looks keeping a preset's rig and its knobs; House Stage Back; the Atmosphere & Light panel. Renders each
preset at the end (optional).

Blender -b --factory-startup --python bl_v27.py -- <src> <analysis_dir> <out_dir> [render_pct] [what]
what: all (default) | build | looks | sets | rigs | presets | renders. The analysis folder is copied first.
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
RIG_OF = {'FX Playlist Fusions': 'FX Playlist',    # (v41: a group lit by another artist's rig: the Fusions by FXP;
          'Modular': 'Song Machines'}             # v50: the Modular patches by the Song Machines' rooms)
MIXES = 'Fusion Mixes'                             # (v42: each lit by the rig of the preset it is made from)
BLENDS = 'Fusion Blends'                           # (v43: each lit by a rig of the artist it is drawn from)


def _artist_of(k):
    """The group whose rig lights preset k: its own, or (v42, a Fusion Mix) the preset it is made from's, or (v43, a
    Fusion Blend) the preset it is drawn from's."""
    from mixxer import defaults
    p = defaults.PRESETS[k]
    if p[4].get('mix_of') in defaults.PRESETS:
        return defaults.PRESETS[p[4]['mix_of']][1]
    if (p[4].get('blend_of') or (None,))[0] in defaults.PRESETS:
        return defaults.PRESETS[p[4]['blend_of'][0]][1]
    return p[1]


def log(*a):
    print('MXV27', *a, flush=True)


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
    for a in me.attributes:                        # (a visualizer may store its light per point or per face)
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


def house_state():
    """Everything a rig may change, as the house stage has it: compared before a rig and after the next set."""
    sc = bpy.context.scene
    vs = sc.view_settings
    nt = sc.compositing_node_group
    ins = {}
    for nm in ('MX Bloom', 'MX Saturation', 'MX Dispersion', 'MX Vignette', 'MX Grain'):
        n = nt.nodes.get(nm)
        if n is not None:
            ins[nm] = [s.default_value if s.type == 'MENU' else round(float(s.default_value), 5)
                       for s in n.inputs if s.enabled and s.type in ('VALUE', 'MENU')]
    from mixxer.viz import rigs
    return {'view': vs.view_transform, 'look': vs.look, 'gamma': round(vs.gamma, 4), 'curve': vs.use_curve_mapping,
            'exposure': round(float(sc.get('mx_exposure', 0.0)), 4), 'flash': round(float(sc.get('mx_flash', 0)), 4),
            'xd': round(float(sc.get('mx_exp_drop', 0.0)), 4), 'xb': round(float(sc.get('mx_exp_build', 0.0)), 4),
            'world': sc.world.name if sc.world else None, 'comp': ins,
            'nodes': sorted(n.name for n in nt.nodes if n.get('mx_rig')),
            'volsh': bool(sc.eevee.use_volumetric_shadows),
            'shown': {n: not bpy.data.objects[n].hide_render for n in rigs.HOUSE if bpy.data.objects.get(n)},
            'rig_objs': sorted(o.name for o in bpy.data.objects if o.name.startswith(rigs.PREFIX)),
            'rig_mats': sorted(m.name for m in bpy.data.materials if m.name.startswith(rigs.PREFIX) and m.users)}


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, defaults, presets, ui, vfxpresets
    from mixxer.viz import (effects, envs, envs_v27, groups, groups_rigs, groups_sets_v27, layers, materials, rigs,
                            surfaces)
    from mixxer.viz import groups_v27a, groups_v27b, groups_v27c, groups_v27d
    from mixxer.viz import looks_v27a, looks_v27b, looks_v27c, looks_v27d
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
    names = (list(groups_v27a.BUILDERS) + list(groups_v27b.BUILDERS) + list(groups_v27c.BUILDERS) +
             list(groups_v27d.BUILDERS) + list(groups_sets_v27.BUILDERS) + list(groups_rigs.BUILDERS))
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
    check('every v27 group is registered with a version (rebuilt when it changes)',
          all(n in groups.BUILDERS and getattr(groups.BUILDERS[n], 'version', None) is not None for n in names),
          [n for n in names if n not in groups.BUILDERS])
    save()
    if WHAT == 'build':
        raise SystemExit

    # ================================================================== registries
    NEWL = list(looks_v27a.NEW) + list(looks_v27b.NEW) + list(looks_v27c.NEW) + list(looks_v27d.NEW)
    check('the v27 Looks: thirteen, each a kind with its icon and a camera band',
          len(NEWL) == 13 and len(set(NEWL)) == 13 and all(k in layers.LOOKS and k in layers.CAM_BAND for k in NEWL)
          and all(layers.LOOKS[k][2] in icons for k in NEWL), NEWL)
    dropped = set(getattr(layers, 'DROPPED', ()))      # (v28: the Looks the user dropped are off the panel)
    check('the v27 Looks are listed under their artists (the ones dropped in the v27 review not at all)',
          all(any(k in ks for a_, ks in layers.LOOK_GROUPS if a_ in defaults.ARTISTS) for k in NEWL
              if k not in dropped) and not any(k in ks for _a, ks in layers.LOOK_GROUPS for k in dropped),
          [(a_, len(ks)) for a_, ks in layers.LOOK_GROUPS])
    newsets = list(envs_v27.ORDER)
    i_ = envs.ORDER.index(newsets[0]) if newsets else -1
    check('the three new sets, after the earlier ones, under their artists',
          len(newsets) == 3 and envs.ORDER[-3:] == newsets and all(k in envs.ENVS for k in newsets) and
          all(any(k in ks for a_, ks in envs.GROUPS if a_ in defaults.ARTISTS) for k in newsets) and
          all(envs.ENVS[k][2] in icons for k in newsets), newsets)
    check('the rigs: thirteen or more (v28: Ducky 3D\'s six for his single techniques), each an artist\'s, every '
          'artist with one (v41: the FX Playlist Fusions with FX Playlist\'s)',
          len(rigs.ORDER) >= 13 and all(rigs.RIGS[k][1] in defaults.ARTISTS for k in rigs.ORDER) and
          {RIG_OF.get(a, a) for a in defaults.ARTISTS if a not in (MIXES, BLENDS)} == {rigs.RIGS[k][1] for k in rigs.ORDER},
          rigs.ORDER)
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
                bad = bad_drivers(all_drivers(objs))
                check('Look %s: every driver valid and simple' % k, not bad, bad[:2])
            except Exception:
                res['errors'].append((k, traceback.format_exc()))
                check('Look %s builds' % k, False, traceback.format_exc()[-400:])
        save()

    # ================================================================== each new set
    if WHAT in ('all', 'sets'):
        envs.apply_env('VOID')
        layers.apply_look('CORONA')
        w0 = sc.world.name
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
        check('back to Void: the new sets clean up after themselves and the house world is back',
              not [o for o in envs.env_objects() if not o.name.startswith('MX_EnvCtrl')] and sc.world.name == w0,
              [o.name for o in envs.env_objects()][:5], sc.world.name)
        save()

    # ================================================================== the rigs
    if WHAT in ('all', 'rigs'):
        envs.apply_env('VOID')
        layers.apply_look('CORONA')
        base = house_state()
        check('(the house stage before any rig: all shown, no rig objects)', all(base['shown'].values()) and
              not base['rig_objs'], base['shown'], base['rig_objs'])
        for k in rigs.ORDER:
            try:
                envs.apply_env('VOID')
                layers.apply_look('CORONA')
                t0 = time.time()
                rigs.apply(k, {'style': 'mono'} if k == 'ED_PUNCHY' else None)
                res['timing']['rig ' + k] = round((time.time() - t0) * 1000, 1)
                st = house_state()
                objs = [o for o in envs.env_objects() if o.get('mx_rig')]
                lights = [o for o in objs if o.type == 'LIGHT']
                pairs = all_drivers(objs + [sc])
                bad = bad_drivers(pairs)
                check('rig %s: the house stage off (its lights, floor and fog), the rig on (%d objects, %d lights), '
                      'every driver valid and simple' % (k, len(objs), len(lights)),
                      not any(st['shown'].values()) and sc.get('mx_rig') == k and not bad, st['shown'], bad[:2])
                hit = [o for o in lights if o.get('channel')]
                if hit:
                    dg = bpy.context.evaluated_depsgraph_get()
                    sc.frame_set(FL)
                    el = [o.evaluated_get(dg).data.energy for o in hit]
                    sc.frame_set(FQ)
                    eq = [o.evaluated_get(dg).data.energy for o in hit]
                    check('rig %s: its lights follow the song (on a hit and between hits)' % k,
                          any(abs(x - y) > 1e-3 for x, y in zip(el, eq)) and all(x >= 0 for x in el + eq),
                          [round(x, 1) for x in el], [round(x, 1) for x in eq])
                check('rig %s: its grade is on (the view and look it names)' % k,
                      (st['view'], st['look']) != (base['view'], base['look']) or st['exposure'] != base['exposure']
                      or st['comp'] != base['comp'], st['view'], st['look'])
                envs.apply_env('VOID')
                layers.apply_look('CORONA')
                back = house_state()
                diff = {n: (base[n], back[n]) for n in base if base[n] != back[n]}
                check('rig %s: the next set brings everything back (lights, floor, fog, world, grade, compositor, '
                      'knobs; no rig objects left)' % k, not diff and not (envs.ctrl() or {}).get('mx_rig_knobs'),
                      diff)
            except Exception:
                res['errors'].append((k, traceback.format_exc()))
                check('rig %s' % k, False, traceback.format_exc()[-400:])
        # a set that dresses the house fog as its own haze keeps it; one with its own haze box gets no second one
        envs.apply_env('MONITORS')
        rigs.apply('MH_KEY', {'key': False})
        fog = bpy.data.objects['FX_Fog']
        check('a rig keeps the fog a set dressed as its own haze (Monitor Room)', not fog.hide_render and
              not bpy.data.objects.get(rigs.PREFIX + 'Haze') and bpy.data.objects['MX_Floor'].hide_render)
        envs.apply_env('TWIST')
        rigs.apply('DK_TUNNEL')
        check('a rig adds no haze to a set with its own (Twist Frames)', bpy.data.objects.get(rigs.PREFIX + 'Haze')
              is None and bpy.data.objects['FX_Fog'].hide_render)
        envs.apply_env('VOID')
        rigs.apply('CGM_LANTERN')
        check('a rig brings its own haze where the set has none (Shell Lantern light over Void)',
              bpy.data.objects.get(rigs.PREFIX + 'Haze') is not None and bpy.data.objects['FX_Fog'].hide_render)
        # the exposure driver: the drops and the builds, and an older file's driver learning them
        envs.apply_env('VOID')
        fc = next(f for f in sc.animation_data.drivers if f.data_path == 'view_settings.exposure')
        check('the exposure driver has the drop and build terms (0 = none)', 'xd' in fc.driver.expression and
              'xb' in fc.driver.expression and fc.driver.is_simple_expression and fc.driver.is_valid,
              fc.driver.expression)
        stage.drive(sc, 'view_settings.exposure', 'ex + fl * clamp(kick * kickg, 0, 1.5)',
                    dict(stage.audio_vars(['kick']), ex=(sc, '["mx_exposure"]'), fl=(sc, '["mx_flash"]')))
        for k_ in ('mx_exp_drop', 'mx_exp_build'):
            del sc[k_]
        rigs.apply('ED_PUNCHY', {'style': 'tunnel'})
        fc = next(f for f in sc.animation_data.drivers if f.data_path == 'view_settings.exposure')
        dgv = []
        for f_ in (FQ, FL):
            sc.frame_set(f_)
            dgv.append(sc.view_settings.exposure)
        check('an older file\'s exposure driver learns the drop and build terms from a rig that uses them',
              'xd' in fc.driver.expression and abs(float(sc.get('mx_exp_drop', 0)) - 0.55) < 1e-6, fc.driver.expression,
              dgv)
        envs.apply_env('VOID')
        save()

    # ================================================================== the default presets
    if WHAT in ('all', 'presets', 'renders'):
        P = defaults.PRESETS
        kinds = [k for k, _l, _d in surfaces.KINDS]
        check('the default presets: at least two for each of the nine artists (v28: Ducky 3D\'s single techniques '
              'more), in their order, every one lit by its artist\'s rig',
              [a for a, _ in defaults.GROUPS] == defaults.ARTISTS and
              all(len(ks) >= 2 for _a, ks in defaults.GROUPS) and len(P) == len(defaults.ORDER) and
              all(P[k][4].get('rig') and rigs.RIGS[P[k][4]['rig'] if isinstance(P[k][4]['rig'], str) else
                                                   P[k][4]['rig'][0]][1] == RIG_OF.get(_artist_of(k), _artist_of(k))
                  for k in defaults.ORDER),
              [(a, len(ks)) for a, ks in defaults.GROUPS])
        old = {'SPIRAL', 'ORB', 'FRACTAL', 'COMETS', 'HALO', 'DUO', 'THORN_HALO', 'EQ', 'HOLO_STACK', 'PHOSPHOR',
               'TUNNEL', 'CANDLES', 'CRYPT', 'TRITONE', 'RIM', 'VHS', 'NEON'}
        used = set()
        for k in defaults.ORDER:
            sp = P[k][4]
            used |= {sp.get('look'), sp.get('env'), sp.get('surface'), sp.get('vfx')}
        check('no preset uses the older Mixxer Looks, sets, surfaces or Visual FX chains', not (used & old),
              sorted(x for x in used & old if x))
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
        check('everything each preset names exists (Look, set, rig, accent, surface, effects, Visual FX, icon)',
              not missing, missing[:6])
        for k in defaults.ORDER:
            try:
                t0 = time.time()
                defaults.apply(k, sc)
                dt = time.time() - t0
                spec = P[k][4]
                rk = spec['rig'] if isinstance(spec['rig'], str) else spec['rig'][0]
                objs = layers.layer_objects()
                st = house_state()
                mine = [o.name for o in envs.env_objects() if o.get('mx_rig')]
                bad = bad_drivers(all_drivers(list(envs.env_objects()) + objs + [sc]))
                sc.frame_set(FL)
                geo = all(len(ev(o)[0]) > 0 or n_geo(o) > 0 for o in objs)   # (v36: instances, point clouds)
                res['timing']['preset ' + k] = round(dt, 2)
                lk = spec.get('look')
                ok = (sc.get('mx_preset') == k and sc.get('mx_env') == spec.get('env', 'VOID') and
                      sc.get('mx_look') == (lk if lk is not None else '') and (len(objs) > 0) == (lk is not None) and
                      sc.get('mx_rig') == rk and
                      not st['shown'].get('L_Key_Top', True) and not st['shown'].get('MX_Floor', True) and
                      sorted(mine) == st['rig_objs'])
                check('preset %s: its set, Look and rig (%s) with the house stage off (%.1f s), drivers valid, '
                      'nothing left of the last preset\'s rig' % (k, rk, dt), ok and not bad and geo,
                      sc.get('mx_env'), sc.get('mx_look'), sc.get('mx_rig'), st['shown'], bad[:2])
            except Exception:
                res['errors'].append((k, traceback.format_exc()))
                check('preset %s' % k, False, traceback.format_exc()[-400:])
        # back to a plain set: the house stage again
        envs.apply_env('VOID')
        layers.apply_look('CORONA')
        hs = house_state()
        check('after a preset, any other set brings the house stage back', all(hs['shown'].values()) and
              not hs['rig_objs'] and hs['world'] == 'MX_World' and not hs['nodes'] and not sc.get('mx_rig'), hs)
        # My Looks keep a preset's rig and its knobs
        k = defaults.ORDER[0]
        defaults.apply(k, sc)
        c = envs.ctrl()
        rk_ = list(c.get('mx_rig_knobs', []))
        if rk_:
            c[rk_[0]] = 2.5
        d = presets.capture(sc)
        other = next(x for x in defaults.ORDER if x != k and P[x][4]['rig'] != P[k][4]['rig'])
        defaults.apply(other, sc)
        presets.apply(sc, d)
        c = envs.ctrl()
        check('My Looks keep a preset\'s own light: its rig and the rig\'s knobs', sc.get('mx_rig') == d.get('rig') and
              (not rk_ or abs(float(c.get(rk_[0], 0)) - 2.5) < 1e-6) and bpy.data.objects['L_Key_Top'].hide_render,
              d.get('rig'), sc.get('mx_rig'), rk_)
        # House Stage Back: the rig goes, the set and the visualizers stay
        defaults.apply(k, sc)
        env0, look0, n0 = sc.get('mx_env'), sc.get('mx_look'), len(layers.layer_objects())
        r = bpy.ops.mixxer.house_stage()
        hs = house_state()
        check('House Stage Back: the rig goes, the house lights come back, the set and the Look stay',
              r == {'FINISHED'} and not hs['rig_objs'] and hs['shown'].get('L_Key_Top') and
              sc.get('mx_env') == env0 and sc.get('mx_look') == look0 and len(layers.layer_objects()) == n0 and
              not sc.get('mx_rig'), r, hs['shown'], hs['rig_objs'])
        # the Atmosphere & Light panel shows the rig while it is on
        defaults.apply(k, sc)
        pl = type('P', (), {})()
        pl.layout = _L()
        ui.draw_light(pl, bpy.context)
        on, ops_on = pl.layout.texts(), [x[1] for x in pl.layout.items if x[0] == 'op']
        envs.apply_env('VOID')
        pl.layout = _L()
        ui.draw_light(pl, bpy.context)
        off, ops_off = pl.layout.texts(), [x[1] for x in pl.layout.items if x[0] == 'op']
        check('the Atmosphere & Light panel shows the preset\'s own light and House Stage Back while a rig is on',
              any('own light' in t for t in on) and 'mixxer.house_stage' in ops_on and
              'mixxer.house_stage' not in ops_off and not any('own light' in t for t in off), on[:4])
        # the panels and menus list them
        L = _L()
        ctx = type('C', (), {'scene': sc, 'window_manager': bpy.context.window_manager})()
        defaults.draw(L, ctx)
        txt = L.texts()
        check('the Presets panel lists every preset under its artist, each artist once',
              all(txt.count(a) == 1 for a in defaults.ARTISTS) and all(P[k][0] in txt for k in defaults.ORDER))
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
