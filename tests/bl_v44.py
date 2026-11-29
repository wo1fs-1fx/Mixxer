"""Background test for v44 (the user, round 16: "great work, can u work on the edits and do another batch of new unique
audio reactive presets"; on the Fusion Blends page: Azulejo Corners "no turns make grey texture transparent", Damask
Corners "can we do a version without turns", Maki-e Canyon "can we make a version like this that has turns?"): the
Song Machines and the edits (viz/looks_v44.py, viz/groups_v44.py, viz/surfaces_v44.py, viz/groups_v30.py).

  the batch: 5 Song Machines in a group of their own (last), 2 more Fusion Blends (12), 411 presets in all; each
    machine of its kind, lit by one of the Song Machines' five rooms (Stem Ranges' Isoline Canyon's air); their Looks in
    a Song Machines section and the blends' in Fusion Blends; the four styles, groups and surfaces registered, no knob
    a colour in one surface and a number in another
  the groups: MX StepCity, MX Orrery, MX InkPool and MX Wings build clean; MX HoloTerrain 4, Corners and Stems off by
    default and inert while off
  on Diluted 2, each new preset in turn: its layers in their surfaces, every driver simple, no NaN, Preset Settings
    with its colours and Its Technique
  the machines at work, against the song worked out here: Step City's every building as tall as the hit on its step;
    Tempo Orrery's every ring lit by its channel's history and its planets where the beat clock puts them; Stem
    Ranges' four ranges each lit by its own stem; Suminagashi's every ring speed x its hit's age from its drop, one a
    hit; Stereo Wings folded as narrow as the sound is
  the edits: Azulejo Tunnel straight with its ground see-through; Damask Tunnel straight; Maki-e Corners turning, its
    land carrying the song where the flight reaches it round the corner
  a frame of each renders lit; saved with a machine on and opened again

Blender -b --factory-startup --python bl_v44.py -- <src> <analysis_dir> <out_dir> [all|norender]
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
N_PRESETS = 498                 # (v51: Tile Turn dropped, 8 more Modular patches and 4 remixes; v50: Clockwork and Strandbeest dropped, the 11 Modular presets; v49: five more Song Machines and two beat Harmonographs; v43's 404, the 2 Fusion Blends, the 5 Song Machines; v45: Tempo Orrery dropped, 9 more; v46: 2 dropped, 10 more; v47: Chladni Plate, Tesla Coil and Hit Galaxy dropped, 8 more; v48: Pipe Dream and Speaker Wall dropped, 5 more; v52: twelve more; v53: twelve more; v54: twelve more)
GROUP = 'Song Machines'
# each machine: its Look, its layers' surfaces, its room (a rig of the Song Machines)
TABLE = {
    'SM_STEPCITY': ('STEP_CITY', ['STEPS'], 'SM_STREET'),
    'SM_STEMRANGES': ('STEM_RANGES', ['STEMLINES'], 'SM_VALLEY'),
    'SM_SUMINAGASHI': ('SUMINAGASHI', ['SUMI'], 'SM_POOL'),
    'SM_STEREOWINGS': ('STEREO_WINGS', ['LEADLIGHT'], 'SM_LIGHTBOX'),
}
BLENDS = {'BL_DAMASKTUNNEL': ('DAMASK_TUNNEL', ['RINGTUNNEL'], 'DAMASK'),
          'BL_MAKIECORNERS': ('MAKIE_CORNERS', ['MAKIE'], None)}
GROUPS = {'MX StepCity': 2, 'MX Orrery': 1, 'MX InkPool': 1, 'MX Wings': 1}   # (v45: Step City's Corners)
STYLE = {'STEP_CITY': 'MX StepCity', 'ORRERY': 'MX Orrery', 'INK_POOL': 'MX InkPool', 'WINGS': 'MX Wings'}
SURFACES = ('STEPS', 'ORRERY', 'SUMI', 'STEMLINES')
RIGS = ('SM_STREET', 'SM_VALLEY', 'SM_LAMP', 'SM_POOL', 'SM_LIGHTBOX')
TERRAIN_OLD = ('DK_ISOCANYON', 'BL_MAKIECANYON')


def log(*a):
    print('MXV44', *a, flush=True)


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


def iface_default(t, name):
    for it in t.interface.items_tree:
        if it.item_type == 'SOCKET' and it.in_out == 'INPUT' and it.name == name:
            return it.default_value
    return None


def mod_of(name):
    from mixxer.viz import layers
    o = next((o for o in layers.layer_objects() if layers.viz_mod(o).node_group.name == name), None)
    return o, (layers.viz_mod(o) if o is not None else None)


def inputs_of(mo, names):
    from mixxer.viz import layers
    return {n: layers.get_input(mo, n) for n in names}


def at(v, f):
    """A channel at song frames f (floored, clamped: Ctx.chan_at)."""
    i = np.floor(np.clip(np.asarray(f, np.float64), 0.0, len(v) - 1)).astype(int)
    return v[i]


def spec_t(S, ft, band):
    """_spec_t: a band of a spectrum between two frames (each floored and clamped, the band rounded and clamped)."""
    ft = np.asarray(ft, np.float64)
    f0 = np.floor(ft)
    b = np.floor(np.clip(band, 0.0, S.shape[1] - 1) + 0.5).astype(int)
    i0 = np.clip(f0, 0, S.shape[0] - 1).astype(int)
    i1 = np.clip(f0 + 1.0, 0, S.shape[0] - 1).astype(int)
    fr = ft - f0
    return S[i0, b] * (1.0 - fr) + S[i1, b] * fr


def beat_corners(b, v, cb, tbs, rc):
    cbs = max(cb, 0.25)
    arc = rc * math.pi / 2.0
    tb = min(max(tbs, 0.05), 0.9 * cbs)
    kseg = math.floor(b / cbs)
    lb = b - kseg * cbs
    stl = max((cbs - tb) * v, 0.1)
    xt = min(max(lb / tb, 0.0), 1.0)
    x2, x3 = xt * xt, xt * xt * xt
    mt = v * tb
    s_turn = ((x3 - 2.0 * x2 + xt) + (x3 - x2)) * mt + (3.0 * x2 - 2.0 * x3) * arc
    s_str = (lb - tb) * v + arc
    return kseg * (arc + stl) + stl + (s_turn if lb < tb else s_str), stl


def loop_beat(s, v, cb, tbs, rc, stl):
    cbs = max(cb, 0.25)
    arc = rc * math.pi / 2.0
    tb = min(max(tbs, 0.05), 0.9 * cbs)
    seg = arc + stl
    s1 = np.asarray(s, np.float64) - stl
    k = np.floor(s1 / seg)
    rem = s1 - k * seg
    lb = np.where(rem < arc, rem / max(arc, 0.01) * tb, tb + (rem - arc) / max(abs(v), 0.01))
    return k * cbs + lb


try:
    import mixxer
    mixxer.register()
    from mixxer import adjust, bake, defaults, kinds
    from mixxer.viz import groups, layers, rigs, materials, surfaces, surfaces_v43, surfaces_v44, looks_v44
    from mixxer.viz import groups_v44 as G44, scene as stage
    P = defaults.PRESETS
    icons = set(bpy.types.UILayout.bl_rna.functions['label'].parameters['icon'].enum_items.keys())

    # ================================================================== the batch
    sm = [k for k in defaults.ORDER if P[k][1] == GROUP]
    bad = []
    for k in [k_ for k_ in sm if k_ in TABLE]:         # (v45: the group holds v45's machines too: bl_v45's)
        look, _ks, room = TABLE.get(k, (None, None, None))
        sp = P[k][4]
        rk = sp.get('rig') if isinstance(sp.get('rig'), str) else (sp.get('rig') or (None,))[0]
        if room in P:                                 # (borrowed: the rig of the preset it is drawn from, as it is)
            ok_rig = sp.get('rig') == P[room][4].get('rig')
        else:
            ok_rig = rk == room and rigs.RIGS[rk][1] == GROUP
        if look is None or sp.get('look') != look or kinds.preset_kind(k) != kinds.LOOK_KIND.get(look) or \
                P[k][2] not in icons or not ok_rig or len(P[k][3]) < 80 or sp.get('blend_of') or sp.get('fuse'):
            bad.append((k, sp.get('look'), kinds.preset_kind(k), rk))
    bl = dict(defaults.GROUPS).get('Fusion Blends', [])
    bad_b = [k for k in BLENDS if k not in bl or P[k][4].get('look') != BLENDS[k][0]]
    check('%d Song Machines in a group of their own, last; %d Fusion Blends (the two new: %s); %d presets in all; each '
          'machine of its Look\'s kind, lit by one of the Song Machines\' rooms' % (
              len(sm), len(bl), ', '.join(P[k][0] for k in BLENDS), len(P)),
          sm[:len(TABLE)] == list(TABLE) and len(P) == N_PRESETS and list(defaults.ARTISTS[-2:]) == [GROUP, 'Modular'] and
          [g for g, _k in defaults.GROUPS][-2:] == [GROUP, 'Modular'] and dict(defaults.GROUPS)[GROUP] == sm and len(bl) == 12 and
          not bad and not bad_b, bad[:3], bad_b)
    rs = [k for k in rigs.ORDER if rigs.RIGS[k][1] == GROUP]
    check('the Song Machines\' first five rooms (%s)' % ', '.join(rigs.RIGS[k][0] for k in rs[:5]), rs[:5] == list(RIGS))
    az = P['BL_AZULEJOCORNERS']
    check('Azulejo Corners is Azulejo Tunnel now (its key kept, so files and marks still find it)',
          az[0] == 'Azulejo Tunnel' and az[4].get('look') == 'AZULEJO_CORNERS' and
          layers.LOOKS['AZULEJO_CORNERS'][0] == 'Azulejo Tunnel')
    lg = dict(layers.LOOK_GROUPS)
    looks = [TABLE[k][0] for k in TABLE]
    blooks = [BLENDS[k][0] for k in BLENDS]
    check('the four Looks kept in a Song Machines section (Tempo Orrery dropped in v45) and the two blends\' in Fusion '
          'Blends, each with its icon, kind and camera band',
          looks_v44.NEW == looks and lg.get(GROUP)[:4] == looks_v44.NEW and
          all(k in lg.get('Fusion Blends', []) for k in blooks) and
          all(k in layers.LOOKS and layers.LOOKS[k][2] in icons and k in layers.CAM_BAND and k in kinds.LOOK_KIND
              for k in looks + blooks), [k for k in looks + blooks if k not in layers.LOOKS or k not in kinds.LOOK_KIND])
    check('the four styles (%s), each its node group' % ', '.join(sorted(STYLE)),
          all(layers.STYLES.get(k, (None,))[0] == v for k, v in STYLE.items()))
    ids = [k for k, _l, _d in kinds.KINDS]
    pk = {k: kinds.preset_kind(k) for k in P}
    check('every preset (%d) is of a kind; the kinds\' groups hold them all once' % len(pk),
          all(v in ids for v in pk.values()) and sum(len(ks_) for _l, ks_ in kinds.preset_groups()) == len(P))
    names_c = tuple(adjust.COLOR_KNOBS) + tuple(n for n in surfaces.EXTRA_COLORS if n[0] not in dict(adjust.COLOR_KNOBS))
    names_v = [n for n, _l in surfaces.EXTRA_VALUES]
    clash, built, failed = [], 0, []
    for kind in list(surfaces.BUILDERS):
        try:
            m = surfaces.make(kind, 'T44 ' + kind)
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
    check('the four new surfaces registered (%s), with labels and their knobs for Its Technique; all %d surfaces build, '
          'no knob a colour in one and a number in another' % (', '.join(SURFACES), built),
          all(k in surfaces.BUILDERS and k in surfaces.LABEL for k in SURFACES) and
          sorted(surfaces_v44.TECH) == sorted(SURFACES) and not clash and not failed, clash[:4], failed[:3])
    save()

    # ================================================================== the groups
    for name, ver in list(GROUPS.items()) + [('MX HoloTerrain', 4)]:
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
    ht = bpy.data.node_groups['MX HoloTerrain']
    dflt = {n: iface_default(ht, n) for n in ('Corners', 'Stems', 'Corner Every (beats)', 'Turn Beats', 'Corner Radius')}
    check('the canyon\'s Corners and Stems are off by default (%s)' % dflt,
          dflt['Corners'] == 0.0 and dflt['Stems'] == 0.0 and dflt['Corner Every (beats)'] > 0 and
          dflt['Turn Beats'] > 0 and dflt['Corner Radius'] > 0)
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
    CH = {n: chan(n) for n in ('ch_kick', 'ch_snare', 'ch_hats', 'ch_vocals', 'ch_bass_hit', 'ch_beat', 'ch_bar',
                               'ch_width', 'ch_drop')}
    kick, beat = CH['ch_kick'], CH['ch_beat']
    nk = len(kick)
    sp_o = bpy.data.objects['MX_DATA_Spec']
    nb_ = int(sp_o.get('mx_bands', 64))

    def spec(name):
        a = sp_o.data.attributes[name]
        v = np.empty(len(a.data), np.float32)
        a.data.foreach_get('value', v)
        return v.reshape(-1, nb_).astype(np.float64)
    secs = info.get('sections', [])
    drop = next((s for s in secs if s.get('drop_start') or s.get('label') == 'Drop'), secs[len(secs) // 2])
    i0 = max(min(int((drop['start'] + 2.0) * fps), nk - 12 * fps), 1)
    FL = start + i0 + int(np.argmax(kick[i0:i0 + 5 * fps]))                    # on a kick in the first drop
    bi = [i for i in range(i0, min(i0 + 20 * fps, nk)) if np.floor(beat[i]) > np.floor(beat[i - 1])]
    fpb_med = float(np.median(np.diff(bi))) if len(bi) > 2 else fps * 0.5
    log('song', info.get('name'), 'loud', FL, 'fpb', fpb_med, 'frames', nk)

    def fpb_at(fr):
        return float(np.clip(1.0 / max(at(beat, fr) - at(beat, fr - 1), 0.004), 2.0, 240.0))

    # the canyon while Corners and Stems are off: the new knobs move nothing
    defaults.apply('DK_ISOCANYON', sc)
    o, mo = mod_of('MX HoloTerrain')
    base_co = mesh_at(o, FL)[0].copy()
    for n, v in (('Corner Every (beats)', 3.0), ('Turn Beats', 0.7), ('Corner Radius', 9.0)):
        layers.set_input(mo, n, v)
    o.update_tag()
    co2 = mesh_at(o, FL)[0]
    check('Isoline Canyon has Corners and Stems off, and while off the corners\' knobs change nothing (the land the '
          'same to the bit with them moved)', layers.get_input(mo, 'Corners') == 0.0 and
          layers.get_input(mo, 'Stems') == 0.0 and co2.shape == base_co.shape and
          float(np.abs(co2 - base_co).max()) == 0.0)
    save()

    # ------------------------------------------------------------------ each new preset in turn
    for k in list(TABLE) + list(BLENDS):
        look, kinds_want, _x = TABLE[k] if k in TABLE else (BLENDS[k][0], BLENDS[k][1], None)
        sleeve_want = BLENDS[k][2] if k in BLENDS else None
        try:
            t0 = time.time()
            defaults.apply(k, sc)
            ta = time.time() - t0
            res['timing']['apply ' + k] = round(ta, 2)
            objs = list(layers.layer_objects())
            mk_ = []
            sk_ = []
            for o in objs:
                mo = layers.viz_mod(o)
                m = layers.get_input(mo, 'Material')
                mk_.append(m.get('mx_kind') if m is not None else None)
                ss = [i.name for i in layers._iface_inputs(mo.node_group)]
                if 'Sleeve Material' in ss and float(layers.get_input(mo, 'Sleeve Surface') or 0) >= 0.5:
                    sm_ = layers.get_input(mo, 'Sleeve Material')
                    sk_.append(sm_.get('mx_kind') if sm_ is not None else None)
            why = []
            if sorted(str(m) for m in mk_) != sorted(kinds_want):
                why.append(('surfaces', mk_))
            if (sleeve_want and sk_ != [sleeve_want]) or (not sleeve_want and sk_):
                why.append(('sleeve', sk_))
            nan = False
            for o in objs:
                for d in (0, 1):
                    nan = nan or bool(np.isnan(mesh_at(o, FL + d)[0]).any())
            bd = bad_drivers(all_drivers(list(bpy.data.objects)))
            if nan or bd:
                why.append(('nan/drivers', nan, bd[:2]))
            adjust.collect(sc)
            n_items = len(sc.mixxer_adj.items)
            out = []
            adjust._technique(_M(out), objs)
            tech = dict(surfaces_v43.TECH, **surfaces_v44.TECH)
            tk = [x for x in kinds_want + ([sleeve_want] if sleeve_want else []) if tech.get(x)]
            # (v55: Preset Settings lists only what can change the picture - a technique all of whose knobs wait on
            # something that is off is left out (Iris Wall's Light with its glow at 0), one that tested quiet sits
            # in the fold; and one colour to change, or the whole picture, is enough)
            mats_ = [m_ for o_ in objs for m_ in adjust._layer_mats(o_)]
            want_t = sorted(surfaces.LABEL[x] for x in tk if any(
                adjust.materials.knob_live(m_, nm_) for m_ in mats_ if str(m_.get('mx_kind', '')) == x
                for nm_, _lab in tech[x]))
            got_t = sorted(t[1].split(':')[0] for t in out if t[0] == 'label' and t[1] != 'Its Technique' and
                           not t[1].startswith(('No effect in this preset', 'Changed nothing')))
            n_knobs = sum(1 for t in out if t[0] == 'prop')
            if (n_items < 1 and not sc.mixxer_adj.picture) or got_t != want_t or (want_t and n_knobs < 1):
                why.append(('settings', n_items, got_t, want_t, n_knobs))
            res['info'][k] = {'apply': round(ta, 2), 'colours': n_items, 'technique': got_t, 'knobs': n_knobs}
            check('%s (%s): its layers in %s%s; no NaN, every driver simple; Preset Settings with %d colours%s (%.2f s)' % (
                k, P[k][0], ', '.join(sorted(str(m) for m in mk_)),
                ', the sleeve in %s' % sleeve_want if sleeve_want else '', n_items,
                ' and Its Technique (%s: %d knobs)' % (', '.join(got_t), n_knobs) if got_t else '', ta), not why, why[:3])
        except Exception:
            res['errors'].append((k, traceback.format_exc()))
            check('%s builds' % k, False, traceback.format_exc()[-400:])
        save()

    # ------------------------------------------------------------------ Step City: the beat as a skyline
    try:
        defaults.apply('SM_STEPCITY', sc)
        o, mo = mod_of('MX StepCity')
        iv = {n: float(layers.get_input(mo, n)) for n in (
            'Bars Ahead', 'Bars Behind', 'Steps', 'Bar Length', 'Kick Height', 'Snare Height', 'Hats Height', 'Base',
            'Threshold', 'Curve', 'Front', 'Block')}
        steps, behind = int(iv['Steps']), int(iv['Bars Behind'])
        rows = int(iv['Bars Ahead']) + behind + 1
        nbld = rows * steps * 6
        errs, cnt, hi = [], 0, 0
        for f in (FL, FL + int(fpb_med * 3.3), FL + int(fpb_med * 9.7)):
            co, at_, _first, _nf = mesh_at(o, f)
            part = at_['mx_part'][1]
            cc = co[part < 0.5]
            fr = f - start
            if len(cc) != nbld * 8:
                errs.append(('count', len(cc), nbld * 8))
                continue
            cc = cc.reshape(nbld, 8, 3)
            h_meas = cc[:, :, 2].max(1) - cc[:, :, 2].min(1)
            y_meas = cc[:, :, 1].mean(1)
            i = np.arange(nbld)
            r, rem = i // (steps * 6), i % (steps * 6)
            s, lane = rem // 6, (rem % 6) // 2
            bar = float(at(CH['ch_bar'], fr))
            tb = np.floor(bar) + r - behind + s / steps
            ago = bar - tb
            fs = fr - ago * 4.0 * fpb_at(fr)
            hit = np.zeros(nbld)
            for li, ch in enumerate(('ch_kick', 'ch_snare', 'ch_hats')):
                v = CH.get(ch) if ch in CH else chan(ch)
                best = np.zeros(nbld)
                for d in (-1.0, 0.0, 1.0):
                    best = np.maximum(best, np.maximum(at(v, fs + d) - at(v, fs + d - 1.0), 0.0))
                hit = np.where(lane == li, best, hit)
            hit = np.clip(hit * 1.6, 0.0, 1.0)
            up = np.power(hit, iv['Curve']) * (hit > iv['Threshold'])
            lh = np.choose(lane, [iv['Kick Height'], iv['Snare Height'], iv['Hats Height']])
            h_pred = up * lh + iv['Base']
            y_pred = iv['Front'] - ago * iv['Bar Length'] + iv['Bar Length'] / steps * 0.5
            ok = (np.abs(h_meas - h_pred) < 0.01) & (np.abs(y_meas - y_pred) < 0.01)
            errs.append(float(1.0 - ok.mean()))
            cnt += nbld
            hi += int((up > 0).sum())
        res['info']['stepcity'] = {'off': errs, 'buildings': cnt, 'raised': hi}
        check('Step City: every building where its step is and as tall as the hit on it (%d buildings over 3 frames, '
              '%d raised by a hit; %s of them off)' % (cnt, hi, ', '.join('%.2f %%' % (100 * e) for e in errs
                                                                           if isinstance(e, float))),
              len(errs) == 3 and all(isinstance(e, float) and e < 0.01 for e in errs) and hi > 50, errs)
    except Exception:
        res['errors'].append(('stepcity', traceback.format_exc()))
        check('Step City heights', False, traceback.format_exc()[-400:])

    # ------------------------------------------------------------------ Tempo Orrery: the beat clock
    try:
        layers.apply_look('TEMPO_ORRERY')             # (v45: dropped as a preset, its Look kept for the files)
        o, mo = mod_of('MX Orrery')
        iv = {n: float(layers.get_input(mo, n)) for n in ('Snare', 'Trail', 'Curve', 'Tilt')}
        worst, ang_err = [], 0.0
        cross = next((i for i in range(1, nk) if beat[i] >= 64.0 > beat[i - 1]), None)
        frames = [FL, FL + 7] + ([start + cross] if cross else [])
        for f in frames:
            co, at_, _first, _nf = mesh_at(o, f)
            fr = f - start
            part, u = at_['mx_part'][1], at_['mx_u'][1]
            b = float(at(beat, fr))
            fpb = fpb_at(fr)
            for kk, (period, ch, _ps) in enumerate(G44.ORBITS):
                sel = (np.abs(part - 1.0) < 0.1) & (np.abs(u - kk / 3.0) < 0.01)
                th = np.arctan2(co[sel, 1], co[sel, 0])
                phi = (b / period - math.floor(b / period)) * 2.0 * math.pi
                behind = (phi - th) / (2.0 * math.pi)
                behind -= np.floor(behind)
                f_then = fr - behind * period * fpb
                v = np.maximum(at(CH[ch] if ch in CH else chan(ch), f_then), 0.0)
                if kk == 1:
                    v = np.maximum(v, at(CH['ch_snare'], f_then) * iv['Snare'])
                pred = np.power(v, iv['Curve']) * (1.0 - behind * iv['Trail'])
                meas = at_['mx_lvl'][1][sel]
                worst.append(float(np.mean(np.abs(meas - pred) > 2e-3)))
                pl = (np.abs(part - 2.0) < 0.1) & (np.abs(u - kk / 3.0) < 0.01)
                pa = math.atan2(float(co[pl, 1].mean()), float(co[pl, 0].mean()))
                d_ = (pa - phi + math.pi) % (2.0 * math.pi) - math.pi
                ang_err = max(ang_err, abs(math.degrees(d_)))
        line_up = None
        if cross:
            co, at_, _f, _n = mesh_at(o, start + cross)
            part, u = at_['mx_part'][1], at_['mx_u'][1]
            line_up = [round(math.degrees(math.atan2(float(co[(np.abs(part - 2.0) < 0.1) & (np.abs(u - kk / 3.0) < 0.01), 1].mean()),
                                                     float(co[(np.abs(part - 2.0) < 0.1) & (np.abs(u - kk / 3.0) < 0.01), 0].mean()))), 1)
                       for kk in range(4)]
        res['info']['orrery'] = {'off': worst, 'planet_deg': ang_err, 'line_up': line_up}
        check('Tempo Orrery: each ring lit by its channel\'s history - the moment its planet passed each point (%.2f %% '
              'of the rings\' points off at most, over %d frames) - and every planet where the beat clock puts it '
              '(within %.2f degrees); on beat 64 they line up (%s degrees)' % (
                  100 * max(worst), len(frames), ang_err, line_up),
              iv['Tilt'] == 0.0 and max(worst) < 0.01 and ang_err < 0.5)
    except Exception:
        res['errors'].append(('orrery', traceback.format_exc()))
        check('Tempo Orrery rings', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ the land's level, worked out here
    def land_level(o, mo, f, corners=False, stems=False):
        """(measured, predicted) level of each land vertex at frame f: the Isolines' lvl from mx_val (less the hit's
        share), against the song at the moment its row carries (with Corners, the moment the flight gets there)."""
        names = ('Width', 'Length', 'Rows', 'Near End', 'Front', 'Speed (m/s)', 'Curve', 'Corner Every (beats)',
                 'Turn Beats', 'Corner Radius')
        iv = {n: float(layers.get_input(mo, n)) for n in names}
        if corners:                                   # (the land unbent: the same vertices with Corners off)
            layers.set_input(mo, 'Corners', 0.0)
            o.update_tag()
            co0, _a0, _f, _n = mesh_at(o, f)
            layers.set_input(mo, 'Corners', 1.0)
            o.update_tag()
        co, at_, _f, _n = mesh_at(o, f)
        if not corners:
            co0 = co
        land = at_['mx_part'][1] < 0.5
        x0, y0 = co0[land, 0], co0[land, 1]
        fr = f - start
        speed = max(iv['Speed (m/s)'], 0.01)
        dy = iv['Length'] / max(iv['Rows'] - 1.0, 1.0)
        ri = np.floor((y0 - iv['Near End']) / dy + 0.5)
        ry = iv['Near End'] + ri * dy
        now = fr / fps
        if corners:
            fpb = fpb_at(fr)
            v = speed * fpb / max(fps, 1.0)
            b_now = float(at(beat, fr))
            cam_m, stl = beat_corners(b_now, v, iv['Corner Every (beats)'], iv['Turn Beats'], iv['Corner Radius'])
            b_row = loop_beat(cam_m + (ry - iv['Front']), v, iv['Corner Every (beats)'], iv['Turn Beats'],
                              iv['Corner Radius'], stl)
            rt = now + (b_row - b_now) * fpb / max(fps, 1.0)
        else:
            rt = now + (ry - iv['Front']) / speed
        ft = rt * fps
        Wd = iv['Width']
        if stems:
            qx = (x0 + Wd * 0.5) / max(Wd * 0.25, 0.01)
            sk = np.clip(np.floor(qx), 0.0, 3.0)
            su = np.clip(qx - sk, 0.0, 1.0)
            band = np.abs(su - 0.5) * 2.0 * (nb_ - 1)
            pred = np.zeros(len(x0))
            for k_, name in enumerate(('spec_drums', 'spec_bass', 'spec_vocals', 'spec_other')):
                S = spec(name)
                s3 = sum(np.maximum(spec_t(S, ft, band + db), 0.0) for db in (-1.5, 0.0, 1.5))
                pred = np.where(sk == k_, np.minimum(np.power(s3 / 3.0, iv['Curve']), 1.3), pred)
        else:
            band = (1.0 - np.clip(np.abs(x0) / max(Wd * 0.5, 0.01), 0.0, 1.0)) * (nb_ - 1)
            S = spec('spec_mix')
            s3 = sum(np.maximum(spec_t(S, ft, band + db), 0.0) for db in (-1.5, 0.0, 1.5))
            pred = np.minimum(np.power(s3 / 3.0, iv['Curve']), 1.3)
        val, hit = at_['mx_val'][1][land], at_['mx_kick'][1][land]
        free = (val > 1e-4) & (val < 1.499)
        meas = (val - 0.5 * hit) / 0.7
        return meas[free], pred[free], at_, co, land

    # ------------------------------------------------------------------ Stem Ranges: four ranges, each its stem
    try:
        defaults.apply('SM_STEMRANGES', sc)
        o, mo = mod_of('MX HoloTerrain')
        wd = float(layers.get_input(mo, 'Width'))
        offs, n_v = [], 0
        for f in (FL, FL + int(fpb_med * 5.5)):
            meas, pred, at_, co, land = land_level(o, mo, f, stems=True)
            offs.append(float(np.mean(np.abs(meas - pred) > 2e-3)))
            n_v += len(meas)
        stem = at_['mx_stem'][1][land]
        x = co[land, 0]
        want = np.clip(np.floor((x + wd * 0.5) / (wd * 0.25)), 0.0, 3.0)
        # (and the mix instead: what the same land is without Stems)
        layers.set_input(mo, 'Stems', 0.0)
        o.update_tag()
        meas0, pred0, at_0, _c, land0 = land_level(o, mo, FL, stems=False)
        stem0 = at_0['mx_stem'][1][land0]
        layers.set_input(mo, 'Stems', 1.0)
        o.update_tag()
        res['info']['stems'] = {'off': offs, 'off_mix': float(np.mean(np.abs(meas0 - pred0) > 2e-3))}
        check('Stem Ranges: the land in four ranges side by side (each vertex\'s range by how far across it is: drums, '
              'bass, vocals, other), each lit by its own stem\'s spectrum at the moment its row carries (%d vertices, '
              '%s off); with Stems off it is the mix again, no ranges (%.2f %% off)' % (
                  n_v, ', '.join('%.2f %%' % (100 * e) for e in offs), 100 * res['info']['stems']['off_mix']),
              np.array_equal(stem, want) and max(offs) < 0.02 and res['info']['stems']['off_mix'] < 0.02 and
              (stem0 == -1.0).all() and len(set(stem.tolist())) == 4)
    except Exception:
        res['errors'].append(('stems', traceback.format_exc()))
        check('Stem Ranges', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Maki-e Corners: turning, its song in place
    try:
        defaults.apply('BL_MAKIECORNERS', sc)
        o, mo = mod_of('MX HoloTerrain')
        iv = inputs_of(mo, ('Corners', 'Corner Every (beats)', 'Turn Beats', 'Corner Radius', 'Width'))
        offs = []
        for f in (FL, FL + int(fpb_med * 1.0), FL + int(fpb_med * 4.6)):
            meas, pred, _a, _c, _l = land_level(o, mo, f, corners=True)
            offs.append(float(np.mean(np.abs(meas - pred) > 2e-3)))

        def swing_land(key):
            defaults.apply(key, sc)
            o_, mo_ = mod_of('MX HoloTerrain')
            out = []
            for i in range(16):
                co, at_, _f, _n = mesh_at(o_, FL + int(i * fpb_med * 0.5))
                ld = co[at_['mx_part'][1] < 0.5]
                band = ld[(ld[:, 1] > 30.0) & (ld[:, 1] < 50.0)]
                out.append(abs(float(band[:, 0].mean())) if len(band) else 99.0)
            return max(out)
        sw_c = swing_land('BL_MAKIECORNERS')
        sw_s = swing_land('BL_MAKIECANYON')
        res['info']['makie'] = {'off': offs, 'swing': sw_c, 'swing_canyon': sw_s, 'inputs': {k: norm(v) for k, v in iv.items()}}
        check('Maki-e Corners: the canyon turning (30 to 50 m ahead, %.1f m off its line over 8 beats; Maki-e Canyon %.1f '
              'm), its corner wider than the canyon (radius %.0f m, the canyon %.0f m across), and its land carrying the '
              'song where the flight reaches it round the loop (%s of the land off)' % (
                  sw_c, sw_s, iv['Corner Radius'], iv['Width'], ', '.join('%.2f %%' % (100 * e) for e in offs)),
              iv['Corners'] == 1.0 and iv['Corner Every (beats)'] == 8.0 and iv['Corner Radius'] > iv['Width'] * 0.5 and
              sw_c > 5.0 and sw_s < 1.0 and max(offs) < 0.02)
    except Exception:
        res['errors'].append(('makie', traceback.format_exc()))
        check('Maki-e Corners', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Suminagashi: a ring a hit
    try:
        defaults.apply('SM_SUMINAGASHI', sc)
        o, mo = mod_of('MX InkPool')
        keep = {n: layers.get_input(mo, n) for n in ('Warp', 'Comb')}
        layers.set_input(mo, 'Warp', 0.0)               # (the swirl and the comb off: every ring a true circle)
        layers.set_input(mo, 'Comb', 0.0)
        o.update_tag()
        iv = {n: float(layers.get_input(mo, n)) for n in ('Size', 'Spread', 'Ring Speed', 'Reach', 'Threshold',
                                                          'Vocal Gain', 'Points')}
        Sv = spec('spec_vocals')

        def sig(ch, f):
            f = np.asarray(f, np.float64)
            if ch == 'ch_vocals':
                ff = np.floor(np.clip(f, 0, Sv.shape[0] - 1)).astype(int)
                f2 = np.floor(np.clip(f - 2.0, 0, Sv.shape[0] - 1)).astype(int)
                return np.maximum(Sv[ff][:, list(G44.VOICE_BANDS)] - Sv[f2][:, list(G44.VOICE_BANDS)], 0.0).sum(1) * \
                    iv['Vocal Gain']
            v = CH[ch]
            return np.maximum(at(v, f) - at(v, f - 1.0), 0.0)
        report, ok_all, whole = [], True, {}
        for f in (FL, FL + int(fpb_med * 6.3)):
            co, at_, _first, _nf = mesh_at(o, f)
            fr = f - start
            z = co[:, 2]
            n_line = int(np.clip(math.ceil(min(iv['Reach'] * 2.5, iv['Size'] * 0.8 + 0.0) / max(iv['Ring Speed'], 0.001)
                                           * fps), 8, 20000))
            fi = math.floor(fr) - np.arange(n_line)
            for kk, (ch, ang) in enumerate(G44.DROPS):
                cx, cy = (0.0, 0.0) if ang is None else (iv['Spread'] * math.cos(math.radians(ang)),
                                                         iv['Spread'] * math.sin(math.radians(ang)))
                o_, op, on_ = sig(ch, fi), sig(ch, fi - 1.0), sig(ch, fi + 1.0)
                pk = (o_ > iv['Threshold']) & (o_ >= op) & (o_ > on_)
                rp = np.maximum((fr - fi[pk]) / fps * iv['Ring Speed'], 0.02)
                ink = at_['mx_i%d' % kk][1]
                sel = (ink > 1e-6) & (z > 1e-5) & (z < 0.02)
                d = np.hypot(co[sel, 0] - cx, co[sel, 1] - cy)
                stray = float(np.mean([np.abs(rp - x).min() > 1e-3 for x in d])) if len(d) and len(rp) else \
                    (1.0 if len(d) else 0.0)
                inside = rp[rp + math.hypot(cx, cy) < iv['Size'] * 0.5 - 0.1]
                got = [int((np.abs(d - r_) < 1e-3).sum()) for r_ in inside]
                missing = int(sum(1 for g_ in got if g_ < 0.9 * iv['Points']))
                report.append((ch[3:], len(rp), len(inside), missing, round(stray, 4)))
                ok_all = ok_all and stray < 0.005 and missing == 0
                whole[ch] = whole.get(ch, 0) + len(inside)
        ok_all = ok_all and all(v >= 1 for v in whole.values()) and len(whole) == 4
        for n, v in keep.items():
            layers.set_input(mo, n, v)
        o.update_tag()
        res['info']['sumi'] = report
        check('Suminagashi: one ring a hit, at its speed x its age from its drop - the kick\'s, the snare\'s, the hats\' '
              'and the voice\'s syllables\' (%s: rings, of them whole in the basin, missing, stray ink)' % report,
              ok_all, report)
    except Exception:
        res['errors'].append(('sumi', traceback.format_exc()))
        check('Suminagashi rings', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Stereo Wings: as wide as the sound
    try:
        defaults.apply('SM_STEREOWINGS', sc)
        o, mo = mod_of('MX Wings')
        keep = {n: layers.get_input(mo, n) for n in ('Flap', 'Curl')}
        layers.set_input(mo, 'Flap', 0.0)
        layers.set_input(mo, 'Curl', 0.0)
        o.update_tag()
        iv = {n: float(layers.get_input(mo, n)) for n in ('Span', 'Open', 'Closed', 'Fold At', 'Open At')}
        wv = CH['ch_width'].astype(np.float64)
        w_lo = wv.mean() + iv['Fold At'] * max(wv.std(), 0.02)       # (the song's own width: its mean and spread)
        w_hi = wv.mean() + iv['Open At'] * max(wv.std(), 0.02)
        errs, wl, fl_ = [], [], []
        for i in range(12):
            f = start + int((i + 0.5) / 12.0 * (nk - 20)) + 15
            co, _a, _f, _n = mesh_at(o, f)
            fr = f - start
            rr = np.hypot(co[:, 0], co[:, 1]) / iv['Span']
            sel = rr > 0.15
            ang = np.arctan2(co[sel, 1], np.abs(co[sel, 0]))
            meas = float(np.median(ang - 0.25 * rr[sel] ** 2))
            w = float(np.mean([at(CH['ch_width'], fr - d) for d in (0, 2, 4, 6, 8, 10, 12, 14)]))
            op = min(max((w - w_lo) / max(w_hi - w_lo, 0.01), 0.0), 1.0)
            op = op * op * (3.0 - 2.0 * op)
            pred = iv['Closed'] + (iv['Open'] - iv['Closed']) * op
            errs.append(abs(meas - pred))
            wl.append(w)
            fl_.append(meas)
        for n, v in keep.items():
            layers.set_input(mo, n, v)
        o.update_tag()
        cor = float(np.corrcoef(wl, fl_)[0, 1]) if np.std(wl) > 1e-6 and np.std(fl_) > 1e-6 else 0.0
        res['info']['wings'] = {'err': max(errs), 'corr': cor, 'fold': [round(x, 3) for x in fl_],
                                'width': [round(x, 3) for x in wl], 'lo_hi': [round(w_lo, 3), round(w_hi, 3)]}
        check('Stereo Wings: folded back as narrow as the sound is, by the song\'s own width (shut at %.2f, flat at %.2f: '
              'its mean %.2f and spread %.2f; 12 moments: the fold %.2f to %.2f rad, %.4f rad from the width\'s at most; '
              'r = %.2f against the width)' % (w_lo, w_hi, wv.mean(), wv.std(), min(fl_), max(fl_), max(errs), cor),
              max(errs) < 2e-3 and cor < -0.8 and max(fl_) - min(fl_) > 0.3)
    except Exception:
        res['errors'].append(('wings', traceback.format_exc()))
        check('Stereo Wings', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ the edits: straight, and see-through
    try:
        def swing(key):
            """How far the tunnel 25 to 40 m out swings off straight ahead over 8 beats (degrees)."""
            defaults.apply(key, sc)
            o, mo = mod_of('MX RingTunnel')
            zc = float(np.median(mesh_at(o, FL)[0][:, 2]))
            out = []
            for i in range(8):
                co = mesh_at(o, FL + int(i * fpb_med))[0]
                d = np.hypot(np.hypot(co[:, 0], co[:, 1]), co[:, 2] - zc)
                far = co[(d > 25.0) & (d < 40.0)]
                out.append(math.degrees(math.atan2(math.hypot(float(far[:, 0].mean()), float(far[:, 2].mean()) - zc),
                                                   float(far[:, 1].mean()))) if len(far) else 180.0)
            return max(out), mo
        sa, mo_a = swing('BL_AZULEJOCORNERS')
        sleeve = layers.get_input(mo_a, 'Sleeve Material')
        gk = materials.knob(sleeve, 'MX Ground') if sleeve is not None else None
        pr = [n for n in (sleeve.node_tree.nodes if sleeve is not None else []) if n.bl_idname == 'ShaderNodeBsdfPrincipled']
        alpha = bool(pr) and all(n.inputs['Alpha'].is_linked for n in pr)
        corners_a = (layers.get_input(mo_a, 'Corners'), layers.get_input(mo_a, 'Corner Every (beats)'))
        sd, mo_d = swing('BL_DAMASKTUNNEL')
        corners_d = (layers.get_input(mo_d, 'Corners'), layers.get_input(mo_d, 'Corner Every (beats)'))
        sc_, _m = swing('BL_DAMASKCORNERS')
        res['info']['straight'] = {'azulejo': sa, 'damask': sd, 'damask_corners': sc_}
        check('Azulejo Tunnel and Damask Tunnel straight (25 to 40 m out, %.1f and %.1f degrees off straight ahead at '
              'most over 8 beats; Damask Corners %.0f), Azulejo\'s tiles\' ground see-through (MX Ground %s, its alpha '
              '%s)' % (sa, sd, sc_, gk.default_value if gk is not None else None, 'linked' if alpha else 'not linked'),
              sa < 3.0 and sd < 3.0 and sc_ > 20.0 and corners_a == (0.0, 0.0) and corners_d == (0.0, 0.0) and
              gk is not None and gk.default_value == 0.0 and alpha)
    except Exception:
        res['errors'].append(('edits', traceback.format_exc()))
        check('the edits', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ a frame of each renders lit
    if WHAT == 'all':
        f_r = start + int(12.0 * fps)
        lums, clip, secs_ = {}, {}, {}
        for k in list(TABLE) + list(BLENDS) + ['BL_AZULEJOCORNERS']:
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
        check('a frame of each new preset (and Azulejo Tunnel) renders lit, none blown out (mean %.3f to %.3f, %.1f %% '
              'clipped at most; %.1f to %.1f s at 20 %%)' % (
                  min(lums.values()), max(lums.values()), 100 * max(clip.values() or [0]),
                  min(secs_.values() or [0]), max(secs_.values() or [0])),
              len(lums) == len(TABLE) + len(BLENDS) + 1 and not dark and not blown, dark, blown)
        save()

    # ------------------------------------------------------------------ saved with a machine on and opened again
    defaults.apply('SM_SUMINAGASHI', sc)
    o, _mo = mod_of('MX InkPool')
    n_before = mesh_at(o, FL)[3]
    fp = os.path.join(OUT, 'v44_saved.blend')
    bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True)
    bpy.ops.wm.open_mainfile(filepath=fp, load_ui=False)
    sc = bpy.context.scene
    o, mo = mod_of('MX InkPool')
    m = layers.get_input(mo, 'Material') if mo is not None else None
    n_after = mesh_at(o, FL)[3] if o is not None else -1
    check('saved with Suminagashi on and opened again: its pool in Sumi, the same %d faces of ink and water' % n_before,
          sc.get('mx_preset') == 'SM_SUMINAGASHI' and m is not None and m.get('mx_kind') == 'SUMI' and
          n_after == n_before and n_before > 1000, n_after)
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
save()
n_ok = sum(1 for v in res['checks'].values() if v)
log('DONE %d/%d errors %d' % (n_ok, len(res['checks']), len(res['errors'])))
