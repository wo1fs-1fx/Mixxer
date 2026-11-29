"""Background test for v43 (the user, round 15, on the Fusion Mixes: "not my favorite batch as it really is just 2 of
the different ones layered on top of each other. instead can u try to blend the techniques learned from the 2 rather
than just doing the 2 over the top of each other?"; and on the Fusion Mixes page: Cloisonne Ring, Lacquer Corona and
Sierra Canyon dropped, Blocks Corners "could we not have the tunnel take the turns and have the tunnel walls be a lot
larger so we can see the rest of the blocks"): the Fusion Blends (viz/looks_v43.py, viz/surfaces_v43.py,
viz/groups_v43.py).

  the batch: 10 presets in a group of their own (Fusion Blends, last), 404 in all; each drawn from a favourite
    (blend_of: the preset, the Fusion), of that preset's kind and lit by a rig of its artist; the three mixes gone;
    their Looks in a Fusion Blends section, each with its icon, kind and camera band; the nine surfaces registered,
    no knob a colour in one surface and a number in another
  the groups: MX HopfCorona and MX GuillocheDial build clean (every link valid, nothing simulated); MX RingTunnel 8
    with Spiral and Hit Burn, both off by default and inert when off
  on Diluted 2, each blend in turn: its layers in their surfaces (the sleeve's for the corners), the favourite's
    structure and flight as they were (the inputs that move it, its camera), every driver simple, no NaN, Preset
    Settings with its colours and Its Technique (the technique's knobs)
  the techniques at work: Nautilus Rings coiled (130 m of tunnel in a few metres); Azulejo's burn taking inner tiles
    on the hits, never the outer wall; Hopf Corona's wisps on their tori (the Hopf fibration, projected); Guilloche's
    dial under the circuit, its ripple the Core Ring's delay line
  Blocks Corners straight and wide; the next preset takes a blend back; a frame of each renders lit; saved with a
    blend on and opened again

Blender -b --factory-startup --python bl_v43.py -- <src> <analysis_dir> <out_dir> [all|norender]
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
import bpy  # noqa: E402
import numpy as np  # noqa: E402

AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', '_camstrip', 'stems', 'analyses'))
res = {'errors': [], 'checks': {}, 'timing': {}, 'info': {}}
N_PRESETS = 498                 # (v51: Tile Turn dropped, 8 more Modular patches and 4 remixes; v50: Clockwork and Strandbeest dropped, the 11 Modular presets; v49: five more Song Machines and two beat Harmonographs; v48: Pipe Dream and Speaker Wall dropped, 5 more Song Machines; v47: Chladni Plate, Tesla Coil and Hit Galaxy dropped, 4 more Song Machines and 4 variants; v46: Voice Brush and Step City Corners dropped, 4 more Song Machines and 6 variants; v45: Tempo Orrery dropped, 5 more Song Machines and 4 variants; v44: the 2 Fusion Blends, the 5 Song Machines; v42's 397, 3 Fusion Mixes dropped, the 10 Fusion Blends; v52: twelve more; v53: twelve more; v54: twelve more)
GROUP = 'Fusion Blends'
# each blend: its Look, the favourite it is made from, the Fusion it is drawn as, its layers' surfaces, its sleeve's
TABLE = {
    'BL_LEADEDCORNERS': ('LEADED_CORNERS', 'DK_RINGCORNERS', 'fu_leadlight', ['RINGTUNNEL'], 'LEADLIGHT'),
    'BL_DAMASKCORNERS': ('DAMASK_CORNERS', 'DK_RINGCORNERS', 'fu_jacquard', ['RINGTUNNEL'], 'DAMASK'),
    'BL_CLOISONNEHUD': ('CLOISONNE_HUD', 'DK_HUDOPEN', 'fu_cloisonne', ['CLOISONNE'], None),
    'BL_MAKIECANYON': ('MAKIE_CANYON', 'DK_ISOCANYON', 'fu_lacquer', ['MAKIE'], None),
    'BL_FILMWISP': ('FILM_WISP', 'DK_DATAWISP', 'fu_membrane', ['SOAPFILM', 'SOAPFILM'], None),
    'BL_PAPERCANYON': ('PAPER_CANYON', 'DK_ISOCANYON', 'fu_papercut', ['PAPERCUT'], None),
    'BL_HOPFCORONA': ('HOPF_CORONA', 'IM_CORONABURST', 'fu_halo', ['SHELLS'], None),
    'BL_GUILLOCHECORE': ('GUILLOCHE_CORE', 'DK_CORERING', 'fu_guilloche', ['CIRCUIT', 'GUILLOCHE'], None),
    'BL_AZULEJOCORNERS': ('AZULEJO_CORNERS', 'DK_RINGCORNERS', 'fu_azulejo', ['RINGTUNNEL'], 'AZULEJO'),
    'BL_NAUTILUSRINGS': ('NAUTILUS_RINGS', 'DK_RINGRUSH', 'fu_nautilus', ['RINGTUNNEL'], None),
    # (v44, round 16: Damask Corners without its turns, Maki-e Canyon with them)
    'BL_DAMASKTUNNEL': ('DAMASK_TUNNEL', 'DK_RINGCORNERS', 'fu_jacquard', ['RINGTUNNEL'], 'DAMASK'),
    'BL_MAKIECORNERS': ('MAKIE_CORNERS', 'DK_ISOCANYON', 'fu_lacquer', ['MAKIE'], None),
}
SURFACES = ('LEADLIGHT', 'DAMASK', 'CLOISONNE', 'MAKIE', 'SOAPFILM', 'PAPERCUT', 'SHELLS', 'GUILLOCHE', 'AZULEJO')
CORNERS = ('Corners', 'Corner Every (beats)', 'Corner Radius', 'Radius', 'Spacing', 'Rings', 'Points', 'Bass Sway',
           'Ease', 'Near End', 'Sleeve')
# the inputs that give the favourite its structure and flight, as they were ('*': all of them but the material, and
# but the names after it, changed for the look)
# (v44: Azulejo Corners straight - Azulejo Tunnel - and Damask Tunnel: the tunnel but its corners)
STRAIGHT = tuple(n for n in CORNERS if n not in ('Corners', 'Corner Every (beats)', 'Corner Radius'))
KEPT = {'BL_LEADEDCORNERS': CORNERS, 'BL_DAMASKCORNERS': CORNERS, 'BL_AZULEJOCORNERS': STRAIGHT,
        'BL_DAMASKTUNNEL': STRAIGHT,
        'BL_MAKIECORNERS': ('*', 'Corners', 'Corner Every (beats)', 'Turn Beats', 'Corner Radius'),
        'BL_CLOISONNEHUD': ('Walls', 'Spacing', 'Width', 'Height', 'Open Middle', 'Speed (walls per beat)',
                            'Roll (turns per bar)', 'Ease', 'Near End', 'Light Speed'),
        'BL_MAKIECANYON': ('*',), 'BL_PAPERCANYON': ('*',), 'BL_GUILLOCHECORE': ('*',),
        'BL_FILMWISP': ('*', 'Fibres', 'Fibre Width')}
# its camera as the favourite's, but for these (the corners' lens a little longer to show the walls, Nautilus Rings'
# for the coil, the Hopf corona seen from over its tilt)
CAM_FREE = {'BL_LEADEDCORNERS': ('lens',), 'BL_DAMASKCORNERS': ('lens',), 'BL_AZULEJOCORNERS': ('lens',),
            'BL_DAMASKTUNNEL': ('lens',),
            'BL_NAUTILUSRINGS': ('lens',), 'BL_HOPFCORONA': ('height', 'lens')}
DROPPED = ('MIX_CLOISONNERING', 'MIX_LACQUERCORONA', 'MIX_SIERRACANYON')
RING_OLD = ('DK_RINGCORNERS', 'DK_RINGRUSH')


def log(*a):
    print('MXV43', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def save():
    with open(os.path.join(OUT, 'result.json'), 'w') as fh:
        json.dump(res, fh, indent=1, default=str)


class _M:
    """A stand-in layout: what a panel would draw."""
    def __init__(self, out):
        self.out = out

    def label(self, text='', **k):
        self.out.append(('label', text))

    def column(self, **k):
        return self

    def row(self, **k):
        return self

    def box(self, **k):
        return self

    def grid_flow(self, **k):
        return self

    def panel(self, *a, **k):
        return self, self

    def separator(self, **k):
        pass

    def operator(self, idname, text='', **k):
        self.out.append(('op', idname, text))
        return type('Op', (), {})()

    def prop(self, data, path, text='', **k):
        self.out.append(('prop', path, text))

    def __getattr__(self, n):
        return lambda *a, **k: self


def frame_png(sc, path, f, pct=20):
    from mixxer import output
    r = sc.render
    output._set(r.image_settings, 'media_type', 'IMAGE')
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGB'
    r.resolution_percentage = pct
    sc.eevee.taa_render_samples = 16
    sc.frame_set(f)
    r.filepath = path
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    return time.time() - t0


def pixels(path):
    img = bpy.data.images.load(path, check_existing=False)
    px = np.asarray(img.pixels[:], np.float32).reshape(img.size[1], img.size[0], 4)[..., :3]
    bpy.data.images.remove(img)
    return px


def lum(px):
    return float((0.2126 * px[..., 0] + 0.7152 * px[..., 1] + 0.0722 * px[..., 2]).mean())


def chan(name):
    a = bpy.data.objects['MX_DATA_Chan'].data.attributes.get(name)
    v = np.zeros(len(a.data), np.float32) if a is None else np.empty(len(a.data), np.float32)
    if a is not None:
        a.data.foreach_get('value', v)
    return v


def mesh_at(o, f):
    """The evaluated mesh at frame f: vertex positions, its float attributes (point or face), each face's first
    vertex, and the number of faces."""
    sc_ = bpy.context.scene
    sc_.frame_set(f)
    o.update_tag()
    dg = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(dg)
    me = e.to_mesh()
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', co)
    at = {}
    for a in me.attributes:
        if a.name.startswith('mx_') and a.data_type in ('FLOAT', 'INT') and a.domain in ('POINT', 'FACE'):
            v = np.empty(len(a.data), np.float32 if a.data_type == 'FLOAT' else np.int32)
            a.data.foreach_get('value', v)
            at[a.name] = (a.domain, v.astype(np.float32))
    ls = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get('loop_start', ls)
    lv = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get('vertex_index', lv)
    first = lv[ls] if len(ls) else np.zeros(0, np.int32)
    nf = len(me.polygons)
    e.to_mesh_clear()
    return co.reshape(-1, 3), at, first, nf


def face_attr(at, first, name):
    dom, v = at[name]
    return v if dom == 'FACE' else v[first]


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
    for m in bpy.data.materials:
        if m.node_tree is not None and m.users:
            add(m.node_tree)
    return out


def bad_drivers(pairs):
    return ['%s %s[%d]: %r' % (idb.name, fc.data_path, fc.array_index, fc.driver.expression) for idb, fc in pairs
            if not fc.driver.is_valid or not fc.driver.is_simple_expression or fc.mute]


def norm(v):
    if isinstance(v, bpy.types.ID):
        return v.name
    if v is None:
        return None
    try:
        return round(float(v), 5)
    except Exception:
        try:
            return tuple(round(float(x), 5) for x in v)
        except Exception:
            return str(v)


def snap():
    """The camera's knobs and each layer: (object, node group, its inputs, its material's kind, its sleeve's)."""
    from mixxer.viz import layers
    c = bpy.data.objects.get('MX_CamCtrl')
    cam = {k: norm(c[k]) for k in c.keys() if not k.startswith('_')} if c is not None else {}
    lays = []
    for o in layers.layer_objects():
        mo = layers.viz_mod(o)
        iv = {i.name: layers.get_input(mo, i.name) for i in layers._iface_inputs(mo.node_group)}
        mat, sm = iv.get('Material'), iv.get('Sleeve Material')
        on = iv.get('Sleeve Surface') is not None and float(iv['Sleeve Surface']) >= 0.5
        lays.append((o.name, mo.node_group.name, {k: norm(v) for k, v in iv.items()},
                     mat.get('mx_kind') if mat is not None else None,
                     sm.get('mx_kind') if sm is not None and on else None))
    return cam, lays


def iface_default(t, name):
    for it in t.interface.items_tree:
        if it.item_type == 'SOCKET' and it.in_out == 'INPUT' and it.name == name:
            return it.default_value
    return None


try:
    import mixxer
    mixxer.register()
    from mixxer import adjust, bake, defaults, kinds
    from mixxer.viz import groups, layers, rigs, materials, surfaces, surfaces_v43, looks_v43, looks_v44
    from mixxer.viz import scene as stage, fxplaylist as F, fxp_fuse as X
    P = defaults.PRESETS
    icons = set(bpy.types.UILayout.bl_rna.functions['label'].parameters['icon'].enum_items.keys())

    # ================================================================== the batch
    bl = [k for k in defaults.ORDER if P[k][1] == GROUP]
    bad = []
    for k in bl:
        look, base, fu, _ks, _sl = TABLE.get(k, (None,) * 5)
        sp = P[k][4]
        brig = P.get(base, (None,) * 5)[4].get('rig') if base in P else None
        rk = sp.get('rig') if isinstance(sp.get('rig'), str) else (sp.get('rig') or (None,))[0]
        bk = brig if isinstance(brig, str) else (brig or (None,))[0]
        if look is None or sp.get('look') != look or tuple(sp.get('blend_of') or ()) != (base, fu) or \
                base not in P or kinds.preset_kind(k) != kinds.preset_kind(base) or P[k][2] not in icons or \
                rk not in rigs.RIGS or bk not in rigs.RIGS or rigs.RIGS[rk][1] != rigs.RIGS[bk][1] or \
                len(P[k][3]) < 80 or sp.get('fuse') or sp.get('mix_of'):
            bad.append((k, sp.get('look'), sp.get('blend_of'), kinds.preset_kind(k), rk, bk))
    check('%d Fusion Blends in a group of their own (last but the Song Machines, v44), %d presets in all; each drawn '
          'from a favourite '
          '(blend_of), of its kind, lit by a rig of its artist, nothing of the Fusions\' file in it (no fuse, no '
          'mix_of)' % (len(bl), len(P)),
          sorted(bl) == sorted(TABLE) and len(P) == N_PRESETS and defaults.ARTISTS[-3:] == [GROUP, 'Song Machines', 'Modular'] and
          [g for g, _k in defaults.GROUPS][-3] == GROUP and dict(defaults.GROUPS)[GROUP] == bl and not bad, bad[:3])
    fus = {e['key'] for e in F.entries()}
    check('each blend\'s Fusion is one of the Fusions (%d of them listed)' % len(fus),
          not fus or all(TABLE[k][2] in fus for k in bl), [TABLE[k][2] for k in bl if fus and TABLE[k][2] not in fus])
    mk = [m[0] for m in X.MIXES]
    check('the three Fusion Mixes dropped (%s) are gone; %d mixes left, Blocks Corners among them' % (
        ', '.join(DROPPED), len(mk)),
        not any(k in P for k in DROPPED) and not any(k in mk for k in DROPPED) and len(mk) == 10 and
        'MIX_BLOCKSCORNERS' in mk and len(dict(defaults.GROUPS)['Fusion Mixes']) == 10)
    lg = dict(layers.LOOK_GROUPS)
    looks = [TABLE[k][0] for k in TABLE]
    check('the %d Looks in a Fusion Blends section (v44: two more), each with its icon, kind and camera band' % len(looks),
          sorted(looks_v43.NEW + looks_v44.NEW_BLENDS) == sorted(looks) and
          lg.get('Fusion Blends') == looks_v43.NEW + looks_v44.NEW_BLENDS and
          all(k in layers.LOOKS and layers.LOOKS[k][2] in icons and k in layers.CAM_BAND and k in kinds.LOOK_KIND
              for k in looks), [k for k in looks if k not in layers.LOOKS or k not in kinds.LOOK_KIND])
    ids = [k for k, _l, _d in kinds.KINDS]
    pk = {k: kinds.preset_kind(k) for k in P}
    check('every preset (%d) is of a kind; the kinds\' groups hold them all once' % len(pk),
          all(v in ids for v in pk.values()) and sum(len(ks_) for _l, ks_ in kinds.preset_groups()) == len(P))
    # the surfaces: registered, and no knob's name a colour in one and a number in another
    names_c = tuple(adjust.COLOR_KNOBS) + tuple(n for n in surfaces.EXTRA_COLORS if n[0] not in dict(adjust.COLOR_KNOBS))
    names_v = [n for n, _l in surfaces.EXTRA_VALUES]
    clash, built, failed = [], 0, []
    for kind in list(surfaces.BUILDERS):
        try:
            m = surfaces.make(kind, 'T43 ' + kind)
        except Exception:
            failed.append(kind)
            continue
        if not isinstance(m, bpy.types.Material):
            continue
        built += 1
        for nm, _l in names_c:
            kn = materials.knob(m, nm)
            if kn is not None and not hasattr(kn.default_value, '__len__'):
                clash.append((kind, nm, 'colour'))
        for nm in names_v:
            kn = materials.knob(m, nm)
            if kn is not None and hasattr(kn.default_value, '__len__'):
                clash.append((kind, nm, 'number'))
        bpy.data.materials.remove(m)
    check('the nine new surfaces registered (%s), with labels and their technique\'s knobs; all %d surfaces build, '
          'no knob a colour in one and a number in another' % (', '.join(SURFACES), built),
          all(k in surfaces.BUILDERS and k in surfaces.LABEL for k in SURFACES) and
          sorted(surfaces_v43.TECH) == sorted(SURFACES) and not clash and not failed, clash[:4], failed[:3])
    save()

    # ================================================================== the groups
    for name, ver in (('MX HopfCorona', 1), ('MX GuillocheDial', 1), ('MX RingTunnel', 8)):
        try:
            t0 = time.time()
            t = groups.ensure(name, force=True)
            res['timing']['build ' + name] = round(time.time() - t0, 2)
            bl_ = [(lk.from_node.name, lk.to_node.name) for lk in t.links if not lk.is_valid]
            nomenu = [n.name for n in t.nodes if n.bl_idname == 'GeometryNodeMenuSwitch' and not len(n.enum_items)]
            sim = [n.name for n in t.nodes if n.bl_idname in ('GeometryNodeSimulationInput',
                                                              'GeometryNodeSimulationOutput')]
            v_ = getattr(groups.BUILDERS.get(name), 'version', None)
            check('%s: builds (%d nodes), every link valid, every menu with its choices, nothing simulated; version %s' % (
                name, len(t.nodes), v_), not bl_ and not nomenu and not sim and v_ == ver and t.get('mx_version') == ver,
                bl_[:3], nomenu[:3], sim[:2])
        except Exception:
            res['errors'].append((name, traceback.format_exc()))
            check('%s: builds' % name, False, traceback.format_exc()[-300:])
    rt = bpy.data.node_groups['MX RingTunnel']
    dflt = {n: iface_default(rt, n) for n in ('Spiral', 'Spiral Turn', 'Spiral Shrink', 'Hit Burn', 'Burn Layers')}
    check('the Ring Tunnel\'s Spiral and Hit Burn are off by default (%s)' % dflt,
          dflt['Spiral'] == 0.0 and dflt['Hit Burn'] == 0.0 and dflt['Spiral Turn'] > 0 and
          0.0 < dflt['Spiral Shrink'] < 1.0 and dflt['Burn Layers'] >= 1)
    save()

    # ================================================================== on a song
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    fps = int(info['fps'])
    chn = bpy.data.objects['MX_DATA_Chan']
    start = int(chn.get('mx_start', sc.frame_start))
    kick, snare, beat = chan('ch_kick'), chan('ch_snare'), chan('ch_beat')
    secs = info.get('sections', [])
    drop = next((s for s in secs if s.get('drop_start') or s.get('label') == 'Drop'), secs[len(secs) // 2])
    nk = len(kick)
    i0 = max(min(int((drop['start'] + 2.0) * fps), nk - 12 * fps), 1)          # (a short song: room after it)
    FL = start + i0 + int(np.argmax(kick[i0:i0 + 5 * fps]))                    # on a kick in the first drop
    bi = [i for i in range(i0, min(i0 + 20 * fps, nk)) if np.floor(beat[i]) > np.floor(beat[i - 1])]
    fpb = float(np.median(np.diff(bi))) if len(bi) > 2 else fps * 0.5          # frames a beat
    w_ = int(1.2 * fps)
    qq = [i for i in range(w_ + 1, len(kick) - 1) if kick[i - w_:i + 1].max() < 0.25 and
          snare[i - w_:i + 1].max() < 0.25]
    FQQ = start + (qq[len(qq) // 2] if qq else 1)                              # no hits for 1.2 s
    log('song', info.get('name'), 'loud', FL, 'fpb', fpb, 'no hits', FQQ)

    def first_ring():
        return next((o for o in layers.layer_objects() if layers.viz_mod(o).node_group.name == 'MX RingTunnel'), None)

    # the old Ring Tunnel presets: the new options there and off; inert while off
    ref = {}
    for k in RING_OLD:
        defaults.apply(k, sc)
        o = first_ring()
        ref[k] = mesh_at(o, FL)[0].copy()
    o = first_ring()
    mo = layers.viz_mod(o)
    vals = {n: layers.get_input(mo, n) for n in ('Spiral', 'Hit Burn')}
    base_co, _a, _f, base_nf = mesh_at(o, FL)
    for n, v in (('Spiral Turn', 7.0), ('Spiral Shrink', 0.2), ('Burn Layers', 4)):
        layers.set_input(mo, n, v)
    o.update_tag()
    co2, _a, _f, nf2 = mesh_at(o, FL)
    check('the old Ring Tunnel presets (%s) have Spiral and Hit Burn off (%s), and while off the new knobs change '
          'nothing (the tunnel the same to the bit with Spiral Turn, Shrink and Burn Layers moved)' % (
              ', '.join(RING_OLD), vals),
          vals['Spiral'] == 0.0 and vals['Hit Burn'] == 0.0 and co2.shape == base_co.shape and nf2 == base_nf and
          float(np.abs(co2 - base_co).max()) == 0.0)
    save()

    # ------------------------------------------------------------------ each blend in turn
    fails = []
    for k in bl:
        look, base, fu, kinds_want, sleeve_want = TABLE[k]
        try:
            defaults.apply(base, sc)
            cb, lb = snap()
            t0 = time.time()
            defaults.apply(k, sc)
            ta = time.time() - t0
            res['timing']['blend ' + k] = round(ta, 2)
            ck, lk = snap()
            objs = list(layers.layer_objects())
            mk_ = [m for _n, _g, _iv, m, _s in lk]
            sk_ = [s for _n, _g, _iv, _m, s in lk if s]
            why = []
            if sorted(str(m) for m in mk_) != sorted(kinds_want):
                why.append(('surfaces', mk_))
            if (sleeve_want and sk_ != [sleeve_want]) or (not sleeve_want and sk_):
                why.append(('sleeve', sk_))
            # the favourite's structure and flight
            kept = KEPT.get(k, ())
            moved = []
            if kept:
                left = list(lk)                       # (each of the favourite's layers against the blend's of its group)
                for nb_, gb, ib, _m, _s in lb:
                    other = next((x for x in left if x[1] == gb), None)
                    if other is None:
                        moved.append(('no layer like', nb_))
                        continue
                    left.remove(other)
                    ik = other[2]
                    names = [n for n in ib if n not in ('Material', 'Sleeve Material', 'Logo Material') and
                             n not in kept[1:]] if kept[0] == '*' else list(kept)
                    for n in names:
                        if n not in ib or n not in ik or ib[n] != ik[n]:
                            moved.append((nb_, n, ib.get(n), ik.get(n)))
            if moved:
                why.append(('moved', moved[:3]))
            free = CAM_FREE.get(k, ())
            camd = {x: (cb.get(x), ck.get(x)) for x in set(cb) | set(ck) if x not in free and cb.get(x) != ck.get(x)}
            if camd:
                why.append(('camera', camd))
            # no NaN, every driver simple
            nan = False
            for o in objs:
                for d in (0, 1):
                    nan = nan or bool(np.isnan(mesh_at(o, FL + d)[0]).any())
            bd = bad_drivers(all_drivers(list(bpy.data.objects)))
            if nan or bd:
                why.append(('nan/drivers', nan, bd[:2]))
            # Preset Settings: its colours, and Its Technique
            adjust.collect(sc)
            n_items = len(sc.mixxer_adj.items)
            out = []
            adjust._technique(_M(out), objs)
            tk = [x for x in kinds_want + ([sleeve_want] if sleeve_want else []) if surfaces_v43.TECH.get(x)]
            # (v55: Preset Settings lists only what can change the picture - a technique all of whose knobs wait on
            # something that is off is left out (Iris Wall's Light with its glow at 0), one that tested quiet sits
            # in the fold; and one colour to change, or the whole picture, is enough)
            mats_ = [m_ for o_ in objs for m_ in adjust._layer_mats(o_)]
            want_t = sorted(surfaces.LABEL[x] for x in tk if any(
                adjust.materials.knob_live(m_, nm_) for m_ in mats_ if str(m_.get('mx_kind', '')) == x
                for nm_, _lab in surfaces_v43.TECH[x]))
            got_t = sorted(t[1].split(':')[0] for t in out if t[0] == 'label' and t[1] != 'Its Technique' and
                           not t[1].startswith(('No effect in this preset', 'Changed nothing')))
            n_knobs = sum(1 for t in out if t[0] == 'prop')
            sleeve_grp = [it.group for it in sc.mixxer_adj.items if it.group.endswith(' Sleeve')]
            if (n_items < 1 and not sc.mixxer_adj.picture) or got_t != want_t or (want_t and n_knobs < 3) or \
                    bool(sleeve_want) != bool(sleeve_grp):
                why.append(('settings', n_items, got_t, want_t, n_knobs, sleeve_grp[:1]))
            res['info'][k] = {'apply': round(ta, 2), 'colours': n_items, 'technique': got_t, 'knobs': n_knobs,
                              'camera_free': {x: (cb.get(x), ck.get(x)) for x in free}}
            check('%s (%s): %s drawn as %s - its layers in %s%s; the favourite\'s structure and flight as they were%s; '
                  'no NaN, every driver simple; Preset Settings with %d colours (the sleeve\'s by themselves)%s (%.2f s)' % (
                      k, P[k][0], P[base][0], fu[3:].title(), ', '.join(sorted(str(m) for m in mk_)),
                      ', the sleeve in %s' % sleeve_want if sleeve_want else '',
                      ' (but its %s)' % ', '.join(free) if free else '', n_items,
                      ' and Its Technique (%s: %d knobs)' % (', '.join(got_t), n_knobs) if got_t else '', ta),
                  not why, why[:3])
            if why:
                fails.append(k)
        except Exception:
            res['errors'].append((k, traceback.format_exc()))
            check('%s builds' % k, False, traceback.format_exc()[-400:])
        save()

    # ------------------------------------------------------------------ the techniques at work
    # Nautilus Rings: the ring tunnel coiled into a logarithmic spiral
    try:
        defaults.apply('BL_NAUTILUSRINGS', sc)
        o = first_ring()
        mo = layers.viz_mod(o)
        iv = {n: layers.get_input(mo, n) for n in ('Rings', 'Spacing', 'Spiral', 'Spiral Turn', 'Spiral Shrink')}
        co = mesh_at(o, FL)[0]
        ext = float(np.ptp(co, axis=0).max())
        layers.set_input(mo, 'Spiral', 0.0)
        o.update_tag()
        cs = mesh_at(o, FL)[0]
        ext_s = float(np.ptp(cs, axis=0).max())
        layers.set_input(mo, 'Spiral', 1.0)
        o.update_tag()
        length = iv['Rings'] * iv['Spacing']
        check('Nautilus Rings: %d rings %.0f m of tunnel coiled into %.1f m (straight: %.0f m), every turn %.0f %% '
              'the size of the last' % (iv['Rings'], length, ext, ext_s, 100 * iv['Spiral Shrink']),
              iv['Spiral'] == 1.0 and ext < 0.25 * length and ext_s > 0.7 * length and len(co) == len(cs))
    except Exception:
        res['errors'].append(('nautilus', traceback.format_exc()))
        check('Nautilus Rings coiled', False, traceback.format_exc()[-400:])
    # Azulejo Corners (v44: Azulejo Tunnel): the hits burn the inner walls' tiles away, never the outer wall's
    try:
        defaults.apply('BL_AZULEJOCORNERS', sc)
        o = first_ring()
        mo = layers.viz_mod(o)
        hb, nl = layers.get_input(mo, 'Hit Burn'), int(layers.get_input(mo, 'Sleeve Layers'))
        frames = [FL + int(i * fpb / 2) for i in range(4)]
        on_c, off_c = [], []
        for f in frames:
            _co, at, first, nf = mesh_at(o, f)
            ly = np.round(face_attr(at, first, 'mx_layer')).astype(int)
            on_c.append([int((ly == i).sum()) for i in range(nl)])
        layers.set_input(mo, 'Hit Burn', 0.0)
        o.update_tag()
        for f in frames:
            _co, at, first, nf = mesh_at(o, f)
            ly = np.round(face_attr(at, first, 'mx_layer')).astype(int)
            off_c.append([int((ly == i).sum()) for i in range(nl)])
        layers.set_input(mo, 'Hit Burn', hb)
        o.update_tag()
        on_c, off_c = np.array(on_c), np.array(off_c)
        gone = 1.0 - on_c.sum(0) / np.maximum(off_c.sum(0), 1)
        res['info']['azulejo_burn'] = {'on': on_c.tolist(), 'off': off_c.tolist()}
        check('Azulejo Corners: the hits burn tiles away (Hit Burn %.1f: %s of each wall\'s gone over half a beat '
              'from a kick, inmost first), the outer wall whole' % (hb, ', '.join('%.1f %%' % (100 * g) for g in gone)),
              nl == 3 and gone[0] > 0.01 and gone[0] >= gone[1] >= 0.0 and on_c[:, -1].tolist() == off_c[:, -1].tolist()
              and (on_c <= off_c).all())
    except Exception:
        res['errors'].append(('azulejo', traceback.format_exc()))
        check('Azulejo Corners burns', False, traceback.format_exc()[-400:])
    # Hopf Corona: every wisp on its torus - (rho / s - 1 / cos eta)^2 + (z / s)^2 = tan^2 eta, the Clifford torus
    # projected from the 3-sphere, untilted
    try:
        defaults.apply('BL_HOPFCORONA', sc)
        o = next(o for o in layers.layer_objects() if layers.viz_mod(o).node_group.name == 'MX HopfCorona')
        mo = layers.viz_mod(o)
        iv = {n: float(layers.get_input(mo, n)) for n in ('Inner', 'Outer', 'Size', 'Tilt', 'Thickness')}
        co, at, _f, _nf = mesh_at(o, FL)
        u = at['mx_u'][1]
        ct, st = math.cos(iv['Tilt']), math.sin(iv['Tilt'])
        qx = co[:, 0]
        qz = co[:, 1] * ct + co[:, 2] * st
        qy = -co[:, 1] * st + co[:, 2] * ct
        S = iv['Size']
        eta = iv['Inner'] + u * (iv['Outer'] - iv['Inner'])
        rho = np.hypot(qx, qy) / S
        z = qz / S
        resid = np.abs(np.hypot(rho - 1.0 / np.cos(eta), z) - np.tan(eta)) * S
        near = np.hypot(np.hypot(qx, qy), qz) < 5.5 * S                      # (away from the pole's clamp)
        tori = len(np.unique(np.round(u, 4)))
        p99 = float(np.percentile(resid[near], 99)) if near.any() else 9.9
        _co, atq, _f, _n = mesh_at(o, FQQ)
        check('Hopf Corona: %d wisp vertices on %d tori, 99 %% within %.4f m of their torus (the Hopf fibration '
              'projected: R = 1 / cos eta, r = tan eta), %d vertices on a quiet frame' % (
                  len(co), tori, p99, len(_co)), len(co) > 3000 and tori == 8 and p99 < 0.012 and near.mean() > 0.9)
    except Exception:
        res['errors'].append(('hopf', traceback.format_exc()))
        check('Hopf Corona on its tori', False, traceback.format_exc()[-400:])
    # Guilloche Core: the dial under the circuit, its ripple the Core Ring's delay line
    try:
        defaults.apply('BL_GUILLOCHECORE', sc)
        ring = next(o for o in layers.layer_objects() if layers.viz_mod(o).node_group.name == 'MX Circuit')
        dial = next(o for o in layers.layer_objects() if layers.viz_mod(o).node_group.name == 'MX GuillocheDial')
        mr, md = layers.viz_mod(ring), layers.viz_mod(dial)
        same = [n for n in ('Travel (beats)', 'Burst', 'Fade', 'Kick', 'Band Glow', 'Curve')
                if norm(layers.get_input(mr, n)) != norm(layers.get_input(md, n))]
        iv = {n: float(layers.get_input(md, n)) for n in ('Inner', 'Outer', 'Depth', 'Travel (beats)', 'Burst', 'Kick')}
        cors, uerr = [], 0.0
        for f in (FL, FL + 3, FL + 7):
            co, at, _f, _n = mesh_at(dial, f)
            r = np.hypot(co[:, 0], co[:, 1])
            S_ = np.clip((r - iv['Inner']) / (iv['Outer'] - iv['Inner']), 0.0, 1.0)
            uerr = max(uerr, float(np.abs(at['mx_u'][1] - S_).max()))      # (its mx_u how far out: lit in rings)
            i = f - start
            fpb_ = float(np.clip(1.0 / max(beat[i] - beat[i - 1], 0.004), 2.0, 240.0))
            f1 = np.clip(i - iv['Travel (beats)'] * fpb_ * S_ ** iv['Burst'], 0.0, len(kick) - 1.001)
            j0 = np.floor(f1).astype(int)
            fr = f1 - j0
            pred = (kick[j0] * (1 - fr) + kick[np.minimum(j0 + 1, len(kick) - 1)] * fr) * iv['Kick']
            hit = at['mx_hit'][1]
            cors.append(float(np.corrcoef(pred, hit)[0, 1]) if np.std(hit) > 1e-6 else 0.0)
            zr = (float(np.abs(co[:, 2] - iv['Depth']).max()), float(r.min()), float(r.max()))
        check('Guilloche Core: the dial under the circuit (%.2f m down, %.2f to %.2f m out), lit in rings (mx_u its '
              'distance out to %.1g), its light the Core Ring\'s delay line - every hit a ring rippling out (its kick '
              'against the song\'s at Travel x S^Burst beats back: r = %s), the ripple the wires\' own (%s)' % (
                  -iv['Depth'], zr[1], zr[2], uerr, ', '.join('%.3f' % c for c in cors), 'the same Travel, Burst, '
                  'Fade, Kick, Band Glow and Curve' if not same else 'differs: %s' % same),
              zr[0] < 1e-4 and abs(zr[1] - iv['Inner']) < 0.01 and abs(zr[2] - iv['Outer']) < 0.01 and
              uerr < 1e-3 and min(cors) > 0.95 and not same)
    except Exception:
        res['errors'].append(('guilloche', traceback.format_exc()))
        check('Guilloche Core ripple', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Blocks Corners: straight, its walls wide
    try:
        def swing(key):
            defaults.apply(key, sc)
            o = first_ring()
            mo = layers.viz_mod(o)
            R = float(layers.get_input(mo, 'Radius'))
            out = []
            for i in range(8):
                co = mesh_at(o, FL + int(i * fpb))[0]
                far = co[co[:, 1] > 25.0]
                out.append(float(np.hypot(far[:, 0], far[:, 2]).max()) / R if len(far) else 0.0)
            return R, max(out), {n: norm(layers.get_input(mo, n)) for n in ('Corners', 'Corner Every (beats)',
                                                                            'Sleeve', 'Spacing')}
        Rb, sb, ivb = swing('MIX_BLOCKSCORNERS')
        Rc, scn, _iv = swing('DK_RINGCORNERS')
        res['info']['blocks'] = {'radius': Rb, 'swing': sb, 'corners_radius': Rc, 'corners_swing': scn}
        check('Blocks Corners: the tunnel straight (25 m on, its walls never more than %.1f x its radius off the line '
              'over 8 beats; Ring Corners\' swing %.1f x) and three times as wide (%.0f m, Ring Corners %.0f m) - %s' % (
                  sb, scn, Rb, Rc, ivb),
              ivb['Corners'] == 0.0 and ivb['Corner Every (beats)'] == 0.0 and ivb['Sleeve'] == 1.0 and
              Rb >= 2.5 * Rc and sb < 1.6 and scn > 2.0)
    except Exception:
        res['errors'].append(('blocks', traceback.format_exc()))
        check('Blocks Corners straight', False, traceback.format_exc()[-400:])
    # the next preset takes a blend back: the old ones as they were
    try:
        again = {}
        for k in RING_OLD:
            defaults.apply('BL_AZULEJOCORNERS', sc)
            defaults.apply('BL_NAUTILUSRINGS', sc)
            defaults.apply(k, sc)
            o = first_ring()
            mo = layers.viz_mod(o)
            co = mesh_at(o, FL)[0]
            again[k] = (co.shape == ref[k].shape and float(np.abs(co - ref[k]).max()) == 0.0,
                        layers.get_input(mo, 'Spiral'), layers.get_input(mo, 'Hit Burn'),
                        layers.get_input(mo, 'Sleeve Material'))
        check('after a blend the old Ring Tunnel presets come back to the bit (%s)' % ', '.join(RING_OLD),
              all(v[0] and v[1] == 0.0 and v[2] == 0.0 for v in again.values()), again)
    except Exception:
        res['errors'].append(('back', traceback.format_exc()))
        check('the next preset takes a blend back', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ a frame of each renders lit
    if WHAT == 'all':
        f_r = start + int(12.0 * fps)
        lums, clip, secs_ = {}, {}, {}
        for k in bl + ['MIX_BLOCKSCORNERS']:
            try:
                defaults.apply(k, sc)
                p = os.path.join(OUT, 'frame_%s.png' % k)
                secs_[k] = round(frame_png(sc, p, f_r), 2)
                a = pixels(p)
                lums[k] = round(lum(a), 4)
                clip[k] = round(float((a.max(axis=2) > 0.995).mean()), 4)
            except Exception:
                res['errors'].append((k, traceback.format_exc()))
                lums[k] = -1.0
        res['info']['render'] = {'lum': lums, 'clipped': clip, 'secs': secs_}
        dark = {k: v for k, v in lums.items() if v < 0.015}
        blown = {k: v for k, v in clip.items() if v > 0.2}
        check('a frame of each blend (and Blocks Corners) renders lit, none blown out (mean %.3f to %.3f, %.1f %% '
              'clipped at most; %.1f to %.1f s at 20 %%)' % (
                  min(lums.values()), max(lums.values()), 100 * max(clip.values() or [0]),
                  min(secs_.values() or [0]), max(secs_.values() or [0])),
              len(lums) == len(bl) + 1 and not dark and not blown, dark, blown)
        save()

    # ------------------------------------------------------------------ saved with a blend on and opened again
    defaults.apply('BL_AZULEJOCORNERS', sc)
    o = first_ring()
    n_before = mesh_at(o, FL)[3]
    fp = os.path.join(OUT, 'v43_saved.blend')
    bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True)
    bpy.ops.wm.open_mainfile(filepath=fp, load_ui=False)
    sc = bpy.context.scene
    o = first_ring()
    mo = layers.viz_mod(o) if o is not None else None
    sm = layers.get_input(mo, 'Sleeve Material') if mo is not None else None
    n_after = mesh_at(o, FL)[3] if o is not None else -1
    check('saved with a blend on and opened again: its tunnel, its sleeve in Azulejo, its burn, the same %d faces' %
          n_before, sc.get('mx_preset') == 'BL_AZULEJOCORNERS' and sm is not None and sm.get('mx_kind') == 'AZULEJO'
          and abs(float(layers.get_input(mo, 'Hit Burn')) - 1.3) < 1e-6 and n_after == n_before, n_after)
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
save()
n_ok = sum(1 for v in res['checks'].values() if v)
log('DONE %d/%d errors %d' % (n_ok, len(res['checks']), len(res['errors'])))
