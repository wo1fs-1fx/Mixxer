"""Background test for the artists' styles (v23): the six sets (envs_art.py), the nine Looks and their visualizers
(groups_art.py), the layer surfaces (surfaces.py), My Looks with a surface, and that only Void and Transparent
are left of the old sets. Renders one still per set (with its artist's Look) and one per Look (in Void).

Blender -b --factory-startup --python bl_styles.py -- <src> <analysis_dir> <out_dir> [render_pct] [what]
what: all (default) | sets | looks | build (no renders). The analysis folder is copied into out_dir first.
Writes set_<KEY>.png, look_<KEY>.png and result.json.
"""
import json
import os
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
PCT = int(argv[3]) if len(argv) > 3 else 35
WHAT = argv[4] if len(argv) > 4 else 'all'
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', 'stems', 'analyses'))
res = {'errors': [], 'checks': {}, 'renders': {}, 'timing': {}}


def log(*a):
    print('MXST', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def img_stats(path):
    im = bpy.data.images.load(path, check_existing=False)
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    a = a.reshape(-1, 4)[:, :3]
    lum = 0.2126 * a[:, 0] + 0.7152 * a[:, 1] + 0.0722 * a[:, 2]
    sat = a.max(axis=1) - a.min(axis=1)
    return {'lum': round(float(lum.mean()), 3), 'p995': round(float(np.percentile(lum, 99.5)), 3),
            'clip': round(float((lum > 0.98).mean()), 4), 'black': round(float((lum < 0.04).mean()), 3),
            'sat': round(float(sat.mean()), 3)}


def drivers_of(idb):
    ad = getattr(idb, 'animation_data', None)
    return list(ad.drivers) if ad is not None else []


def all_drivers(objs):
    """Every driver on these objects, their data, their materials' node trees and modifiers' groups."""
    out, seen = [], set()

    def add(idb):
        if idb is None or idb.as_pointer() in seen:
            return
        seen.add(idb.as_pointer())
        out.extend((idb, fc) for fc in drivers_of(idb))
    for o in objs:
        add(o)
        add(getattr(o, 'data', None))
        for slot in getattr(o, 'material_slots', []):
            if slot.material is not None:
                add(slot.material.node_tree)
        for m in o.modifiers:
            if m.type == 'NODES':
                for it in m.node_group.interface.items_tree if m.node_group else []:
                    if getattr(it, 'item_type', '') == 'SOCKET' and it.socket_type == 'NodeSocketMaterial':
                        try:
                            mat = getattr(m.properties.inputs, it.identifier).value
                        except Exception:
                            mat = None
                        if mat is not None:
                            add(mat.node_tree)
    return out


def bad_drivers(pairs):
    bad = []
    for idb, fc in pairs:
        d = fc.driver
        if not d.is_valid or not d.is_simple_expression or fc.mute:
            bad.append('%s %s[%d]: %r valid=%s simple=%s' % (idb.name, fc.data_path, fc.array_index, d.expression,
                                                            d.is_valid, d.is_simple_expression))
    return bad


def ev_verts(o):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg)
    try:
        me = ev.to_mesh()
        n = len(me.vertices)
        ev.to_mesh_clear()
        return n
    except Exception:
        return 0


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

    def __getattr__(self, name):
        if name.startswith('_'):
            raise AttributeError(name)
        return lambda *a, **k: self

    def texts(self):
        return [x[-1] for x in self.items if x[0] in ('label', 'op', 'menu_enum', 'prop')]


def render(name, F):
    sc = bpy.context.scene
    sc.frame_set(F)
    p = os.path.join(OUT, name + '.png')
    sc.render.filepath = p
    t = time.time()
    bpy.ops.render.render(write_still=True)
    st = img_stats(p)
    st['secs'] = round(time.time() - t, 1)
    res['renders'][name] = st
    log('render', name, st)
    return st


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, presets
    from mixxer.viz import envs, envs_art, groups, layers, materials, modulate, scene as stage, surfaces
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    layers.apply_look('RIBBONS')
    sc.render.resolution_percentage = PCT
    sc.eevee.taa_render_samples = 16
    fps = info['fps']
    secs = info.get('sections', [])
    drop = next((s for s in secs if s.get('drop_start') or s.get('label') == 'Drop'),
                secs[len(secs) // 2] if secs else None)
    F = sc.frame_start + int(((drop['start'] + 3.0) if drop else 40.0) * fps)
    log('song', info.get('bpm'), 'fps', fps, 'drop frame', F, 'bars channel', stage.has_bars(bpy.data.objects.get(
        'AUDIO_CTRL')))
    # ------------------------------------------------------------------ only Void and Transparent are left
    old = [k for k in ('GRID', 'STAGE', 'INDUSTRIAL', 'RUINS', 'SPACE', 'CITY', 'TUNNEL', 'LASERS', 'OCEAN',
                       'AURORA', 'CROWD', 'DESERT', 'WHITE', 'CANDY', 'SKY', 'MEADOW', 'DISCO', 'CHROME')
           if k in envs.ENVS]
    check('the old sets are gone (only Void and Transparent stay)', not old and 'VOID' in envs.ENVS and
          'TRANSPARENT' in envs.ENVS, old)
    check('the six artists\' sets are listed by artist (v26\'s after them)',
          envs.ORDER[:2 + len(envs_art.ORDER)] == ['VOID', 'TRANSPARENT'] + envs_art.ORDER and
          [g for g, _ in envs.GROUPS][:7] == ['Basics', 'Max Hay', 'Ducky 3D', 'CGMatter', 'Y2K', 'XVNI', 'wo1fs'],
          envs.ORDER, [g for g, _ in envs.GROUPS])
    envs.apply_env('INDUSTRIAL')
    check('an old set\'s key (a file from before) falls back to Void', sc.get('mx_env') == 'VOID', sc.get('mx_env'))
    ee = sc.eevee
    vol0 = bool(ee.use_volumetric_shadows)
    fogm = bpy.data.materials['MX_VOL_Fog'].node_tree.nodes['MX Fog']
    an0 = float(fogm.inputs['Anisotropy'].default_value)
    col0 = tuple(round(x, 4) for x in fogm.inputs['Color'].default_value)
    key0 = float(bpy.data.objects['L_Key_Top']['base_W'])
    post0 = envs._post_get(['exposure', 'look', 'bloom', 'threshold', 'saturation', 'vignette', 'grain', 'dispersion'])
    # ------------------------------------------------------------------ the six sets
    PAIR = {'MONOLITH': 'HOLO_STACK', 'BLOCKS': 'COMETS', 'FRACTAL': 'NUMBERS', 'BLACKSUN': 'SIGIL',
            'CRYPT': 'CANDLES', 'TUBES': 'PHOSPHOR'}
    for k in envs_art.ORDER:
        t = time.time()
        try:
            layers.apply_look(PAIR[k])
            envs.apply_env(k)
        except Exception:
            tb = traceback.format_exc()
            log('ERROR set', k, tb)
            res['errors'].append((k, tb))
            continue
        dt = time.time() - t
        res['timing']['set_' + k] = round(dt, 2)
        objs = envs.env_objects()
        bad = bad_drivers(all_drivers(objs))
        pieces = [o for o in objs if o.get('mx_style')]
        geo = {o.name: ev_verts(o) for o in pieces}
        meshes = sum(len(o.data.polygons) for o in objs if o.type == 'MESH' and not o.get('mx_style'))
        check('set %s builds' % k, sc.get('mx_env') == k and len(objs) > 3, len(objs), 'objects', meshes, 'faces',
              '%.2fs' % dt)
        check('set %s: every driver a simple expression' % k, not bad, bad[:6])
        if pieces:
            check('set %s: its geometry-node pieces make geometry' % k, all(v > 0 for v in geo.values()), geo)
        ctrl_o = envs.ctrl()
        knobs = list(ctrl_o.get('mx_knobs', [])) if ctrl_o else []
        check('set %s: knobs on the panel' % k, len(knobs) >= 4, knobs)
        if WHAT in ('all', 'sets'):
            sc.frame_set(F)
            render('set_' + k, F)
    # ------------------------------------------------------------------ the sets count the song's bars
    envs.apply_env('BLACKSUN')
    th = bpy.data.objects.get('MX_Env_SunThorns')
    fc = next((f for f in drivers_of(th) if f.data_path == 'rotation_euler'), None) if th else None
    uses_bar = fc is not None and any(v.name == 'B' for v in fc.driver.variables)
    check('Black Sun: the thorns step on the song\'s bars (its bar channel)', uses_bar,
          fc.driver.expression if fc else None)
    vals = []
    for f in (F, F + int(fps * 4)):
        sc.frame_set(f)
        vals.append(round(float(th.matrix_world.to_euler()[1]), 4))
    check('... and they turn as the song plays', vals[0] != vals[1], vals)
    envs_art.relink()
    fc2 = next((f for f in drivers_of(th) if f.data_path == 'rotation_euler'), None)
    check('relink (after a bake) keeps them on the bars', fc2 is not None and fc2.driver.is_valid and
          any(v.name == 'B' for v in fc2.driver.variables))
    envs.apply_env('TUBES')
    scr = bpy.data.materials.get('MX_Env_TVScreens')
    states = []
    for f in (F, F + int(fps * 60 / max(float(info.get('bpm') or 120), 1) * 4 * 2)):   # two bars later
        sc.frame_set(f)
        m = scr.evaluated_get(bpy.context.evaluated_depsgraph_get()) if scr else None
        states.append(float(m.node_tree.nodes['MX Bar'].outputs[0].default_value) if m else None)
    check('Tube Graveyard: the live sets change with the bar', None not in states and states[0] != states[1], states)
    # ------------------------------------------------------------------ leaving a set puts the stage back
    envs.apply_env('MONOLITH')
    check('Monolith Hall shadows the fog (shafts)', bool(ee.use_volumetric_shadows))
    envs.apply_env('VOID')
    check('back to Void: volumetric shadows as before', bool(ee.use_volumetric_shadows) == vol0, vol0)
    check('... the fog scatters as before', abs(float(fogm.inputs['Anisotropy'].default_value) - an0) < 1e-6 and
          tuple(round(x, 4) for x in fogm.inputs['Color'].default_value) == col0,
          float(fogm.inputs['Anisotropy'].default_value))
    check('... the house top light as before', abs(float(bpy.data.objects['L_Key_Top']['base_W']) - key0) < 1e-6)
    post1 = envs._post_get(list(post0))
    check('... the house grade as before', all(abs(post1[k] - v) < 1e-6 if isinstance(v, float) else post1[k] == v
                                               for k, v in post0.items()), post0, post1)
    check('... the house accent as before', sc.get('mx_palette') == 'BLOOD', sc.get('mx_palette'))
    check('... and the black world', not sc.get('mx_sky') and sc.world.node_tree.nodes.get('MX Reflections'))
    envs.apply_env('TUBES')
    envs.apply_env('FRACTAL')
    check('set to set: the fog follows the new set', abs(float(fogm.inputs['Anisotropy'].default_value) - 0.55) <
          1e-6 and tuple(round(x, 4) for x in fogm.inputs['Color'].default_value) != tuple(
              round(x, 4) for x in materials.lin('#5b5e62')))
    envs.apply_env('VOID')
    envs.apply_env('MONOLITH')
    sc.mixxer.palette = 'TOXIC'                    # an accent picked by hand inside a set ...
    envs.apply_env('FRACTAL')
    p1 = sc.get('mx_palette')
    envs.apply_env('BLACKSUN')
    check('an accent picked in a set is the one that comes back', p1 == 'EMBER' and sc.get('mx_palette') == 'TOXIC',
          p1, sc.get('mx_palette'))
    sc.mixxer.palette = 'MOON'
    sc.mixxer.palette = 'CUSTOM' if 'CUSTOM' in materials.PALETTES else 'MOON'
    p2 = sc.get('mx_palette')
    envs.apply_env('CRYPT')
    check('a set never replaces a custom accent', p2 != 'CUSTOM' or sc.get('mx_palette') == 'CUSTOM', p2,
          sc.get('mx_palette'))
    sc.mixxer.palette = 'BLOOD'
    envs.apply_env('VOID')
    # ------------------------------------------------------------------ the nine Looks
    NEW = ['HOLO_STACK', 'COMETS', 'ASCII', 'NUMBERS', 'SIGIL', 'THORN_HALO', 'CANDLES', 'STIPPLE', 'PHOSPHOR']
    from mixxer.viz import looks_v26, looks_v27a, looks_v27b, looks_v27c, looks_v27d
    from mixxer.viz import looks_v28a, looks_v28b, looks_v28c
    from mixxer.viz import looks_v29a, looks_v29b, looks_v29c, looks_v30, looks_v31, looks_v32, looks_v33
    from mixxer.viz import looks_v34, looks_v35, looks_v36, looks_v37, looks_v38, looks_v43, looks_v44, looks_v45
    from mixxer.viz import looks_v46, looks_v47, looks_v48, looks_v49, looks_v50, looks_v51, looks_v52, looks_v53
    from mixxer.viz import looks_v54
    NEW27 = looks_v27a.NEW + looks_v27b.NEW + looks_v27c.NEW + looks_v27d.NEW
    NEW28 = looks_v28a.NEW + looks_v28b.NEW + looks_v28c.NEW
    NEW29 = looks_v28b.NEW29 + looks_v29a.NEW + looks_v29b.NEW + looks_v29c.NEW
    shown = [k for k in NEW + looks_v26.NEW + NEW27 + NEW28 + NEW29 + looks_v30.NEW + looks_v31.NEW + looks_v32.NEW +
             looks_v33.NEW + looks_v34.NEW + looks_v35.NEW + looks_v36.NEW + looks_v37.NEW + looks_v38.NEW +
             looks_v43.NEW +              # (v43: the Fusion Blends, a section of their own after the artists')
             looks_v44.NEW_BLENDS + looks_v44.NEW +  # (v44: two more blends; the Song Machines, a section after)
             looks_v45.NEW +                         # (v45: more Song Machines, in their section)
             looks_v46.NEW +                         # (v46: more again, after them)
             looks_v47.NEW +                         # (v47: and more)
             looks_v48.NEW +                         # (v48: five more again)
             looks_v49.NEW +                         # (v49: five more and two beat Harmonographs; v50: two off)
             looks_v50.NEW +                         # (v50: the Modular section, after them; v51: Tile Turn off)
             looks_v51.NEW +                         # (v51: eight more in it)
             looks_v52.NEW +                         # (v52: nine more)
             looks_v53.NEW +                         # (v53: nine more again)
             looks_v54.NEW                           # (v54: twelve - the patches, then the time-slipped three)
             if k not in getattr(layers, 'DROPPED', ())]
    check('the Looks are grouped by artist (v26\'s to v35\'s added to them and after them; the ones dropped in the '
          'v27 review off the panel)',
          [g for g, _ in layers.LOOK_GROUPS][1:7] == ['Max Hay', 'Ducky 3D', 'CGMatter', 'Y2K', 'XVNI', 'wo1fs'] and
          sorted(k for _, ks in layers.LOOK_GROUPS[1:] for k in ks) == sorted(shown),
          [(g, ks) for g, ks in layers.LOOK_GROUPS[1:]])
    for k in NEW:
        t = time.time()
        try:
            layers.apply_look(k)
        except Exception:
            tb = traceback.format_exc()
            log('ERROR look', k, tb)
            res['errors'].append((k, tb))
            continue
        res['timing']['look_' + k] = round(time.time() - t, 2)
        sc.frame_set(F)
        lays = layers.layer_objects()
        geo = {o.name: ev_verts(o) for o in lays}
        kinds = {o.name: surfaces.kind_of(layers.get_input(layers.viz_mod(o), 'Material')) for o in lays}
        check('Look %s builds and draws' % k, lays and all(v > 0 for v in geo.values()), geo, kinds)
        bad = bad_drivers(all_drivers(lays))
        check('Look %s: every driver a simple expression' % k, not bad, bad[:6])
        if WHAT in ('all', 'looks'):
            render('look_' + k, F)
    # ------------------------------------------------------------------ the panels draw them
    import types
    from mixxer import ui
    icons = set(bpy.types.UILayout.bl_rna.functions['label'].parameters['icon'].enum_items.keys())
    bad_icons = [(k, v[2]) for k, v in envs.ENVS.items() if v[2] not in icons] + \
        [(k, v[2]) for k, v in layers.LOOKS.items() if v[2] not in icons] + \
        [(k, v) for k, v in layers.ICONS.items() if v not in icons]
    check('every set, Look and visualizer has a real icon', not bad_icons, bad_icons)
    envs.apply_env('CRYPT')
    d = _L()
    ui.draw_env(types.SimpleNamespace(layout=d), bpy.context)
    t = d.texts()
    want = ['Basics', 'Max Hay', 'Ducky 3D', 'CGMatter', 'Y2K', 'XVNI', 'wo1fs'] + \
        [envs.ENVS[k][0] for k in envs.ORDER]
    check('the Environment panel: the sets by artist, and the set\'s knobs', all(w in t for w in want) and
          'Flames' in t and 'Candle power' in t, [x for x in t][:40])
    # (v31: the Looks panel is a gallery of thumbnails; its List view shows the Looks by artist as before)
    gal = getattr(bpy.context.window_manager, 'mixxer_gallery', None)
    if gal is not None:
        gal.view, gal.search, gal.section = 'LIST', '', 'ALL'
    d = _L()
    ui.draw_look(types.SimpleNamespace(layout=d), bpy.context)
    t = d.texts()
    want = [g for g, _ in layers.LOOK_GROUPS] + [layers.LOOKS[k][0] for k in NEW]
    check('the Looks panel: the Looks by artist', all(w in t for w in want), [w for w in want if w not in t])
    if gal is not None:
        from mixxer import gallery
        gal.view, gal.size, gal.page_looks = 'THUMBS', 'SMALL', 0
        d = _L()
        ui.draw_look(types.SimpleNamespace(layout=d), bpy.context)
        t = d.texts()
        first = gallery.look_keys(gal)[:8]
        check('the Looks panel as a gallery (v31): the first page\'s eight Looks under their thumbnails, the pages',
              len(first) == 8 and all(layers.LOOKS[k][0] in t for k in first) and
              any(isinstance(x, str) and x.startswith('1 / ') for x in t), [x for x in t][:20])
        gal.view = 'LIST'
    envs.apply_env('VOID')
    # ------------------------------------------------------------------ the surfaces
    layers.apply_look('RIBBONS')
    o = layers.layer_objects()[0]
    sc.mixxer.active_layer = 0
    mat = layers.get_input(layers.viz_mod(o), 'Material')
    materials.knob(mat, 'MX Glow').default_value = 3.3
    modulate.add(o, 'mat:MX Base Glow', 'kick', 0.4)
    ok_all = []
    for kind, _lab, _d in surfaces.KINDS:
        r = bpy.ops.mixxer.layer_surface(kind=kind)
        m2 = layers.get_input(layers.viz_mod(o), 'Material')
        bg = materials.knob(m2, 'MX Base Glow')
        drv = [f for f in drivers_of(m2.node_tree) if 'MX Base Glow' in f.data_path]
        flat = kind in getattr(surfaces, 'FLAT_GLOW', ())     # (v27: Toon Bands keeps its own glow, about 1)
        good = (r == {'FINISHED'} and m2 == mat and surfaces.kind_of(m2) == kind and
                (flat or abs(float(materials.knob(m2, 'MX Glow').default_value) - 3.3) < 1e-5) and bg is not None and
                len(drv) == 1 and drv[0].driver.is_valid)
        ok_all.append((kind, good))
        if flat:
            materials.knob(m2, 'MX Glow').default_value = 3.3
        sc.frame_set(F)
        if ev_verts(o) <= 0:
            ok_all.append((kind + ' draws', False))
    check('Surface: every kind, in place, glow and reactions kept', all(g for _, g in ok_all), ok_all)
    bpy.ops.mixxer.layer_surface(kind='CHROME')
    dl = _L()
    ui.draw_layer_color(types.SimpleNamespace(layout=dl), bpy.context)
    t = dl.texts()
    check('the layer\'s colours: its Surface and the surface\'s own knobs', 'Surface' in t and 'Chrome' in t and
          'Thin Film (nm)' in t and 'Chrome' in t, t[:30])
    d = presets.capture(sc)
    lay = d['layers'][0]
    check('My Looks remember a layer\'s surface', lay.get('surface') == 'CHROME', lay.get('surface'))
    layers.apply_look('ORB')
    presets.apply(sc, d)
    o = layers.layer_objects()[0]
    m3 = layers.get_input(layers.viz_mod(o), 'Material')
    check('... and bring it back', surfaces.kind_of(m3) == 'CHROME' and
          materials.knob(m3, 'MX Film') is not None, surfaces.kind_of(m3))
except Exception:
    tb = traceback.format_exc()
    log('ERROR', tb)
    res['errors'].append(('main', tb))
fails = [k for k, v in res['checks'].items() if not v]
json.dump(res, open(os.path.join(OUT, 'result.json'), 'w'), indent=1)
log('RESULT', 'PASS' if not fails and not res['errors'] else 'FAIL', fails, len(res['errors']))
