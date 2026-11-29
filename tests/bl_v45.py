"""Background test for v45 (the user, round 17: "can u continue building out new presets"; on the Song Machines page
every machine kept but Tempo Orrery, dropped): five more Song Machines and a variant of each of the four kept
(viz/looks_v45.py, viz/groups_v45.py, viz/surfaces_v45.py; Step City's Corners in viz/groups_v44.py, Sumi's Gloss in
viz/surfaces_v44.py, their rooms in viz/rigs_list.py).

  the batch: 13 Song Machines in their group (last), 419 presets; Tempo Orrery off the presets and the Looks panel,
    its Look, style and room still there for the files that use it; each new machine of its Look's kind, lit by a
    Song Machines room (five new); their Looks in the Song Machines section after the four kept; the five styles,
    groups and six surfaces registered, no knob a colour in one surface and a number in another
  the groups: MX Ferro, MX StemRiver, MX VoiceBrush, MX SoundKnots and MX Phyllo build clean; MX StepCity 2, its
    Corners off by default and inert while off; Sumi's Gloss 1 by default (the dark water as it was)
  on Diluted 2, each new preset in turn: its layers in their surfaces, every driver simple, no NaN, Preset Settings
    with its colours and Its Technique
  the machines at work, against the song worked out here: Ferro Bass's every spike tip as high as its ring's band,
    the bass and the kick's ripple make it; Stem River's every band as wide as its stem's share of the river at its
    row's moment; Voice Brush's stroke where the voice sings and nowhere else, climbing with its brightness, dry as
    far into its phrase as it is, a flick of ink a syllable, a seal a section; Sound Knots' every point (w(t),
    w(t - d), w(t - 2d)) of its stem; Kick Sunflower's every kick so far a floret on the golden angle in its section
  the variants: Step City Corners' buildings round the loop where the flight reaches their steps; Suminagashi Paper
    pale and matt; Morpho Wings folding as Stereo Wings do; Stem Tunnel's four stems a quarter of the round each
  a frame of each renders lit; saved with a machine on and opened again

Blender -b --factory-startup --python bl_v45.py -- <src> <analysis_dir> <out_dir> [all|norender]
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
N_PRESETS = 498                 # (v51: Tile Turn dropped, 8 more Modular patches and 4 remixes; v50: Clockwork and Strandbeest dropped, the 11 Modular presets; v49: five more Song Machines and two beat Harmonographs; v44's 411, Tempo Orrery dropped, the 5 machines and the 4 variants; v46: Voice Brush and Step City Corners dropped, 10 more; v47: Chladni Plate, Tesla Coil and Hit Galaxy dropped, 8 more; v48: Pipe Dream and Speaker Wall dropped, 5 more; v52: twelve more; v53: twelve more; v54: twelve more)
GROUP = 'Song Machines'
KEPT = ('SM_STEPCITY', 'SM_STEMRANGES', 'SM_SUMINAGASHI', 'SM_STEREOWINGS')
# each new preset: its Look, its layers' surfaces, its room
TABLE = {
    'SM_FERROBASS': ('FERRO_BASS', ['FERRO'], 'SM_STRIPS'),
    'SM_STEMRIVER': ('STEM_RIVER', ['RIVER'], 'SM_RIVERNIGHT'),
    'SM_VOICEBRUSH': ('VOICE_BRUSH', ['SUMIE'], 'SM_SCROLLROOM'),
    'SM_SOUNDKNOTS': ('SOUND_KNOTS', ['KNOTS'], 'SM_BLACKBOX'),
    'SM_KICKSUNFLOWER': ('KICK_SUNFLOWER', ['FLORETS'], 'SM_GARDEN'),
    'SM_STEPCITYCORNERS': ('STEP_CITY_CORNERS', ['STEPS'], 'SM_STREET'),
    'SM_SUMIPAPER': ('SUMI_PAPER', ['SUMI'], 'SM_POOL'),
    'SM_MORPHOWINGS': ('MORPHO_WINGS', ['MORPHO'], 'SM_LIGHTBOX'),
    'SM_STEMTUNNEL': ('STEM_TUNNEL', ['STEMLINES'], 'SM_VALLEY'),
}
# (v46: Voice Brush and Step City Corners dropped as presets - their Looks kept for the files that use them, their
# machines checked through them; the group holds v46's ten after v45's seven: bl_v46's)
DROPPED46 = {'SM_VOICEBRUSH': 'VOICE_BRUSH', 'SM_STEPCITYCORNERS': 'STEP_CITY_CORNERS'}
KEPT46 = [k for k in TABLE if k not in DROPPED46]
GROUPS = {'MX Ferro': 1, 'MX StemRiver': 2, 'MX VoiceBrush': 1, 'MX SoundKnots': 1, 'MX Phyllo': 1, 'MX StepCity': 2}
# (v46: MX StemRiver 2, its Reaction)
STYLE = {'FERRO': 'MX Ferro', 'STEM_RIVER': 'MX StemRiver', 'VOICE_BRUSH': 'MX VoiceBrush',
         'SOUND_KNOTS': 'MX SoundKnots', 'PHYLLO': 'MX Phyllo'}
SURFACES = ('FERRO', 'RIVER', 'SUMIE', 'KNOTS', 'FLORETS', 'MORPHO')
RIGS = ('SM_STRIPS', 'SM_RIVERNIGHT', 'SM_SCROLLROOM', 'SM_BLACKBOX', 'SM_GARDEN')
SQ3 = math.sqrt(3.0)


def log(*a):
    print('MXV45', *a, flush=True)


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




def mesh_v(o, f):
    """mesh_at with the vector attributes too (mx_uv): (positions, {name: values}), each per point."""
    sc_ = bpy.context.scene
    sc_.frame_set(f)
    o.update_tag()
    dg = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(dg)
    me = e.to_mesh()
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', co)
    at_ = {}
    for a in me.attributes:
        if not a.name.startswith('mx_') or a.domain != 'POINT':
            continue
        if a.data_type == 'FLOAT':
            v = np.empty(len(a.data), np.float32)
            a.data.foreach_get('value', v)
            at_[a.name] = v
        elif a.data_type == 'FLOAT_VECTOR':
            v = np.empty(len(a.data) * 3, np.float32)
            a.data.foreach_get('vector', v)
            at_[a.name] = v.reshape(-1, 3)
    e.to_mesh_clear()
    return co.reshape(-1, 3).astype(np.float64), at_


def at_t(v, ft):
    """_at_t: a channel between frames (each floored and clamped, mixed by the fraction)."""
    ft = np.asarray(ft, np.float64)
    f0 = np.floor(ft)
    return at(v, f0) * (1.0 - (ft - f0)) + at(v, f0 + 1.0) * (ft - f0)


def spec_at(S, f, band):
    """Ctx.spec_at: the frame floored and clamped, the band rounded and clamped."""
    i = np.floor(np.clip(np.asarray(f, np.float64), 0, S.shape[0] - 1)).astype(int)
    b = np.floor(np.clip(np.asarray(band, np.float64), 0.0, S.shape[1] - 1) + 0.5).astype(int)
    return S[i, b]


def beat_corners_v(b, v, cb, tbs, rc):
    """beat_corners over an array of beat clocks."""
    b = np.asarray(b, np.float64)
    cbs = max(cb, 0.25)
    arc = rc * math.pi / 2.0
    tb = min(max(tbs, 0.05), 0.9 * cbs)
    kseg = np.floor(b / cbs)
    lb = b - kseg * cbs
    stl = max((cbs - tb) * v, 0.1)
    xt = np.clip(lb / tb, 0.0, 1.0)
    x2, x3 = xt * xt, xt * xt * xt
    mt = v * tb
    s_turn = ((x3 - 2.0 * x2 + xt) + (x3 - x2)) * mt + (3.0 * x2 - 2.0 * x3) * arc
    s_str = (lb - tb) * v + arc
    return kseg * (arc + stl) + stl + np.where(lb < tb, s_turn, s_str), stl


def loop_pose(s, straight, rc):
    """_loop_pose: a place s metres round the square loop -> (x, y, heading)."""
    s = np.asarray(s, np.float64)
    seg = rc * math.pi / 2.0 + straight
    u = s - np.floor(s / (4.0 * seg)) * 4.0 * seg
    i = np.minimum(np.floor(u / seg), 3.0)
    t = u - i * seg
    arc = t > straight
    phi = np.clip((t - straight) / rc, 0.0, math.pi / 2.0)
    lx = np.where(arc, straight + rc * np.sin(phi), t)
    ly = np.where(arc, rc * (1.0 - np.cos(phi)), 0.0)
    a = i * math.pi / 2.0
    A = straight + rc
    ii = i.astype(int)
    sx = np.choose(ii, [0.0, A, A - rc, -rc])
    sy = np.choose(ii, [0.0, rc, A + rc, A])
    return sx + lx * np.cos(a) - ly * np.sin(a), sy + lx * np.sin(a) + ly * np.cos(a), a + phi * arc


def corner_bend(p, cam_s, straight, rc):
    """_corner_bend on points laid along +y."""
    cx, cy0, ch = loop_pose(cam_s, straight, rc)
    qx, qy, qh = loop_pose(cam_s + p[:, 1], straight, rc)
    dx, dy = qx - cx, qy - cy0
    fwd = dx * math.cos(ch) + dy * math.sin(ch)
    left = dy * math.cos(ch) - dx * math.sin(ch)
    th = qh - ch
    return np.stack([p[:, 0] * np.cos(th) - left, p[:, 0] * np.sin(th) + fwd, p[:, 2]], 1)

try:
    import mixxer
    mixxer.register()
    from mixxer import adjust, bake, defaults, kinds
    from mixxer.viz import groups, layers, rigs, materials, surfaces, surfaces_v43, surfaces_v44, surfaces_v45
    from mixxer.viz import looks_v44, looks_v45, groups_v44 as G44, groups_v45 as G45, scene as stage
    P = defaults.PRESETS
    icons = set(bpy.types.UILayout.bl_rna.functions['label'].parameters['icon'].enum_items.keys())

    # ================================================================== the batch
    sm = [k for k in defaults.ORDER if P[k][1] == GROUP]
    bad = []
    for k, (look, _ks, room) in [(k_, v_) for k_, v_ in TABLE.items() if k_ not in DROPPED46]:
        sp = P[k][4] if k in P else {}
        rk = sp.get('rig') if isinstance(sp.get('rig'), str) else (sp.get('rig') or (None,))[0]
        if k not in P or sp.get('look') != look or kinds.preset_kind(k) != kinds.LOOK_KIND.get(look) or \
                P[k][2] not in icons or rk != room or rigs.RIGS[rk][1] != GROUP or len(P[k][3]) < 80 or \
                sp.get('blend_of') or sp.get('fuse'):
            bad.append((k, sp.get('look'), kinds.preset_kind(k) if k in P else None, rk))
    check('%d Song Machines in their group, last - the four kept, then v45\'s seven kept (two dropped in v46); %d '
          'presets in all; each of its Look\'s kind and lit by a Song Machines room' % (len(sm), len(P)),
          sm[:len(KEPT) + len(KEPT46)] == list(KEPT) + KEPT46 and len(P) == N_PRESETS and
          list(defaults.ARTISTS[-2:]) == [GROUP, 'Modular'] and
          [g for g, _k in defaults.GROUPS][-2:] == [GROUP, 'Modular'] and dict(defaults.GROUPS)[GROUP] == sm and not bad, bad[:3], sm)
    check('Tempo Orrery dropped: off the presets and the Looks panel; its Look, style, kind and room (Brass Lamp) still '
          'there for the files that use it',
          'SM_TEMPOORRERY' not in P and 'TEMPO_ORRERY' in layers.LOOKS and
          all('TEMPO_ORRERY' not in ks for _t, ks in layers.LOOK_GROUPS) and 'TEMPO_ORRERY' in kinds.LOOK_KIND and
          layers.STYLES.get('ORRERY', (None,))[0] == 'MX Orrery' and 'SM_LAMP' in rigs.RIGS)
    rs = [k for k in rigs.ORDER if rigs.RIGS[k][1] == GROUP]
    check('the Song Machines\' rooms, v45\'s five: %s' % ', '.join(rigs.RIGS[k][0] for k in RIGS),
          rs[5:10] == list(RIGS) and len(rs) >= 10, rs)
    lg = dict(layers.LOOK_GROUPS)
    looks = [TABLE[k][0] for k in KEPT46]
    check('v45\'s seven Looks kept in the Song Machines section after the four (two dropped in v46: off the panel), '
          'each with its icon, kind and camera band',
          looks_v45.NEW == looks and lg.get(GROUP)[:4 + len(looks)] == list(looks_v44.NEW) + looks and
          len(looks_v44.NEW) == 4 and not any(lk in lg.get(GROUP) for lk in DROPPED46.values()) and
          all(k in layers.LOOKS and layers.LOOKS[k][2] in icons and k in layers.CAM_BAND and k in kinds.LOOK_KIND
              for k in looks), [k for k in looks if k not in layers.LOOKS], lg.get(GROUP))
    check('the five styles (%s), each its node group' % ', '.join(sorted(STYLE)),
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
            m = surfaces.make(kind, 'T45 ' + kind)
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
        if kind == 'SUMI':
            gk = materials.knob(m, 'MX Gloss')
            res['info']['sumi_gloss'] = gk.default_value if gk is not None else None
        bpy.data.materials.remove(m)
    check('the six new surfaces registered (%s), with labels and their knobs for Its Technique; all %d surfaces build, '
          'no knob a colour in one and a number in another; Sumi\'s new Gloss 1 by default (its dark water as it was)'
          % (', '.join(SURFACES), built),
          all(k in surfaces.BUILDERS and k in surfaces.LABEL for k in SURFACES) and
          sorted(surfaces_v45.TECH) == sorted(SURFACES) and not clash and not failed and
          res['info'].get('sumi_gloss') == 1.0 and ('MX Gloss', 'Gloss') in surfaces_v44.TECH['SUMI'],
          clash[:4], failed[:3])
    save()

    # ================================================================== the groups
    for name, ver in GROUPS.items():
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
    st_g = bpy.data.node_groups['MX StepCity']
    dflt = {n: iface_default(st_g, n) for n in ('Corners', 'Corner Every (beats)', 'Turn Beats', 'Corner Radius')}
    check('Step City\'s Corners off by default (%s)' % dflt, dflt['Corners'] == 0.0 and
          dflt['Corner Every (beats)'] > 0 and dflt['Turn Beats'] > 0 and dflt['Corner Radius'] > 0)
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
    CH = {n: chan(n) for n in ('ch_kick', 'ch_snare', 'ch_hats', 'ch_vocals', 'ch_bass', 'ch_drums', 'ch_other',
                               'ch_beat', 'ch_bar', 'ch_drop', 'ch_kick_acc', 'ch_section')}
    kick, beat = CH['ch_kick'], CH['ch_beat']
    nk = len(kick)
    sp_o = bpy.data.objects['MX_DATA_Spec']
    nb_ = int(sp_o.get('mx_bands', 64))

    def spec(name):
        a = sp_o.data.attributes[name]
        v = np.empty(len(a.data), np.float32)
        a.data.foreach_get('value', v)
        return v.reshape(-1, nb_).astype(np.float64)
    wv_o = bpy.data.objects['MX_DATA_Wave']
    rate = float(chn.get('mx_wave_sr', 8000.0))

    def wave(name):
        a = wv_o.data.attributes[name]
        v = np.empty(len(a.data), np.float32)
        a.data.foreach_get('value', v)
        return v.astype(np.float64)
    secs = info.get('sections', [])
    drop = next((s for s in secs if s.get('drop_start') or s.get('label') == 'Drop'), secs[len(secs) // 2])
    i0 = max(min(int((drop['start'] + 2.0) * fps), nk - 12 * fps), 1)
    FL = start + i0 + int(np.argmax(kick[i0:i0 + 5 * fps]))                    # on a kick in the later section
    F12 = start + int(12.0 * fps)                                               # (in the first, the voice singing)
    bi = [i for i in range(i0, min(i0 + 20 * fps, nk)) if np.floor(beat[i]) > np.floor(beat[i - 1])]
    fpb_med = float(np.median(np.diff(bi))) if len(bi) > 2 else fps * 0.5
    log('song', info.get('name'), 'loud', FL, 'fpb', fpb_med, 'frames', nk, 'wave rate', rate)

    def fpb_at(fr):
        return float(np.clip(1.0 / max(at(beat, fr) - at(beat, fr - 1), 0.004), 2.0, 240.0))

    # Step City while Corners is off: the new knobs move nothing
    defaults.apply('SM_STEPCITY', sc)
    o, mo = mod_of('MX StepCity')
    base_co = mesh_at(o, FL)[0].copy()
    for n, v in (('Corner Every (beats)', 3.0), ('Turn Beats', 0.7), ('Corner Radius', 9.0)):
        layers.set_input(mo, n, v)
    o.update_tag()
    co2 = mesh_at(o, FL)[0]
    check('Step City has Corners off, and while off the corners\' knobs change nothing (the city the same to the bit '
          'with them moved)', layers.get_input(mo, 'Corners') == 0.0 and co2.shape == base_co.shape and
          float(np.abs(co2 - base_co).max()) == 0.0)
    # the dropped Look still applies (files that use it)
    layers.apply_look('TEMPO_ORRERY')
    o_t, _m = mod_of('MX Orrery')
    check('the dropped Tempo Orrery Look still applies (its orrery and dial)', o_t is not None and
          mesh_at(o_t, FL)[0].shape[0] > 1000)
    save()

    # ------------------------------------------------------------------ each new preset in turn
    tech = dict(surfaces_v43.TECH, **surfaces_v44.TECH)
    tech.update(surfaces_v45.TECH)
    for k, (look, kinds_want, _room) in [(k_, v_) for k_, v_ in TABLE.items() if k_ not in DROPPED46]:
        try:
            t0 = time.time()
            defaults.apply(k, sc)
            ta = time.time() - t0
            res['timing']['apply ' + k] = round(ta, 2)
            objs = list(layers.layer_objects())
            mk_ = []
            for o in objs:
                m = layers.get_input(layers.viz_mod(o), 'Material')
                mk_.append(m.get('mx_kind') if m is not None else None)
            why = []
            if sorted(str(m) for m in mk_) != sorted(kinds_want):
                why.append(('surfaces', mk_))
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
            tk = [x for x in kinds_want if tech.get(x)]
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
            check('%s (%s): its layer in %s; no NaN, every driver simple; Preset Settings with %d colours%s (%.2f s)' % (
                k, P[k][0], ', '.join(sorted(str(m) for m in mk_)), n_items,
                ' and Its Technique (%s: %d knobs)' % (', '.join(got_t), n_knobs) if got_t else '', ta), not why, why[:3])
        except Exception:
            res['errors'].append((k, traceback.format_exc()))
            check('%s builds' % k, False, traceback.format_exc()[-400:])
        save()

    # ------------------------------------------------------------------ Ferro Bass: the bass the magnet
    try:
        from mathutils import kdtree
        defaults.apply('SM_FERROBASS', sc)
        o, mo = mod_of('MX Ferro')
        iv = {n: float(layers.get_input(mo, n)) for n in (
            'Radius', 'Spacing', 'Resolution', 'Depth', 'Mound', 'Spike Height', 'Sharpness', 'Spike Width', 'Field',
            'Bass', 'Spectrum', 'Low Band', 'High Band', 'Threshold', 'Curve', 'Ripple', 'Ripple Speed',
            'Ripple Spikes')}
        srcm = layers.get_input(mo, 'Source')
        Sb = spec('spec_bass')
        R, a = iv['Radius'], iv['Spacing']
        sig_ = max(iv['Field'] * R, 0.01)

        def ffield(r, fr, bass):
            fall = np.exp(-(r / sig_) ** 2)
            band = iv['Low Band'] + (iv['High Band'] - iv['Low Band']) * np.clip(r / (sig_ * 2.2), 0.0, 1.0)
            lvl = np.power(np.maximum(spec_at(Sb, fr, band), 0.0), iv['Curve'])
            return fall * (iv['Bass'] * bass + iv['Spectrum'] * lvl)

        def fripple(r, fr):
            te = fr - r / max(iv['Ripple Speed'], 0.01) * fps
            return (at_t(kick, te) - at_t(kick, te - 2.0)) * np.exp(-r / (R * 0.9))

        def finside(r):
            return np.clip((R * 0.92 - r) / (R * 0.14), 0.0, 1.0)
        jv, ju = np.meshgrid(np.arange(-40, 41), np.arange(-40, 41))
        cx, cy = (ju + jv * 0.5) * a, jv * SQ3 / 2.0 * a
        rc = np.hypot(cx, cy)
        keep = rc < R * 0.85
        cx, cy, rc = cx[keep], cy[keep], rc[keep]
        worst, raised, n_tips, tall, far = [], 0, 0, [], 0.0
        for f in (F12, FL, FL + int(fpb_med * 5.5)):
            fr = f - start
            bass = max(float(at(CH['ch_bass'], fr)), 0.0)
            co, at_ = mesh_v(o, f)
            fl_ = co[at_['mx_part'] < 0.5]
            kd = kdtree.KDTree(len(fl_))
            for i_, p_ in enumerate(fl_):
                kd.insert((float(p_[0]), float(p_[1]), 0.0), i_)
            kd.balance()
            found = [kd.find((float(x_), float(y_), 0.0)) for x_, y_ in zip(cx, cy)]
            far = max(far, max(d_ for _c, _i, d_ in found))
            zt = fl_[np.asarray([i_ for _c, i_, _d in found]), 2]
            F = ffield(rc, fr, bass)
            rip = fripple(rc, fr)
            fs = np.maximum(F - iv['Threshold'], 0.0) * (1.0 + iv['Ripple Spikes'] * np.maximum(rip, 0.0))
            h = iv['Spike Height'] * fs * finside(rc)
            lift = iv['Depth'] * np.maximum(1.0 - (rc / R) ** 2, 0.0) ** 2 + iv['Mound'] * F * finside(rc) + \
                iv['Ripple'] * rip * np.clip((R - rc) / (R * 0.2), 0.0, 1.0)
            worst.append(float(np.abs(zt - (lift + h)).max()))
            raised += int((h > 0.05).sum())
            n_tips += len(rc)
            tall.append(round(float(h.max()), 3))
        res['info']['ferro'] = {'off': worst, 'raised': raised, 'tips': n_tips, 'tallest': tall, 'grid_off': far,
                                'source': srcm}
        check('Ferro Bass: every spike\'s tip (%d over 3 frames, %d raised) as high as the field there makes it - its '
              'ring\'s band of the bass (the lows in the middle), the bass and the kick\'s ripple of r / speed ago - '
              '(%.2f mm off at most; the tallest %s m), every tip a point of the grid' % (
                  n_tips, raised, 1000.0 * max(worst), ', '.join('%.2f' % x for x in tall)),
              max(worst) < 0.002 and raised > 20 and far < 1e-3 and srcm == 'Bass')
    except Exception:
        res['errors'].append(('ferro', traceback.format_exc()))
        check('Ferro Bass spikes', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Stem River: each stem's share of the river
    try:
        defaults.apply('SM_STEMRIVER', sc)
        o, mo = mod_of('MX StemRiver')
        iv = {n: float(layers.get_input(mo, n)) for n in ('Speed (m/s)', 'Width', 'Least Width', 'Loud At', 'Gap',
                                                          'Smooth', 'Front')}
        LV = [CH['ch_drums'], CH['ch_bass'], CH['ch_vocals'], CH['ch_other']]
        offs, widths = [], {}
        posn = {k: j for j, k in enumerate(G45.RIVER_ORDER)}
        for f in (F12, FL, start + int(40.0 * fps)):
            fr = f - start
            now = fr / fps
            co, at_ = mesh_v(o, f)
            sel = at_['mx_part'] < 0.5
            st_ = np.round(at_['mx_stem'][sel]).astype(int)
            u_ = at_['mx_u'][sel]
            tt = at_['mx_uv'][sel, 1].astype(np.float64) / iv['Speed (m/s)']
            ft = tt * fps
            sm_ = max(iv['Smooth'], 0.0)
            lv = [np.clip(sum(at_t(LV[k], ft + sm_ * o_) for o_ in (-1.0, -0.5, 0.0, 0.5, 1.0)) * 0.2, 0.0, 1.0)
                  for k in range(4)]
            tot = lv[0] + lv[1] + lv[2] + lv[3]
            wt = iv['Width'] * (iv['Least Width'] + (1.0 - iv['Least Width']) * np.clip(tot / iv['Loud At'], 0.0, 1.0))
            totp = np.maximum(tot, 0.0001)
            edges = [wt * -0.5]
            for k in G45.RIVER_ORDER:
                edges.append(edges[-1] + wt * lv[k] / totp)
            jj = np.array([posn[k] for k in st_])
            el = np.choose(jj, edges[:4]) + iv['Gap'] * 0.5
            er = np.choose(jj, edges[1:]) - iv['Gap'] * 0.5
            mid = (el + er) * 0.5
            el2, er2 = np.minimum(el, mid), np.maximum(er, mid)
            xp = el2 + (er2 - el2) * u_
            yp = (tt - now) * iv['Speed (m/s)'] + iv['Front']
            offs.append(float(max(np.abs(co[sel, 0] - xp).max(), np.abs(co[sel, 1] - yp).max())))
            near = np.abs(tt - now) < 0.07
            vw = er2 - el2
            widths[round(now, 1)] = {nm: round(float(vw[near & (st_ == k)].mean()), 2)
                                     for k, nm in enumerate(('drums', 'bass', 'vocals', 'other'))
                                     if (near & (st_ == k)).any()}
        res['info']['river'] = {'off': offs, 'widths_now': widths}
        w_sing = widths[round((F12 - start) / fps, 1)].get('vocals', 0.0)
        w_gone = widths[round(40.0 * fps / fps, 1)].get('vocals', 0.0)
        check('Stem River: every band as wide as its stem\'s share of the river at its row\'s moment and the river as '
              'wide as the song is loud (%.1f mm off at most, over 3 frames); the vocals\' band %.2f m wide as the '
              'singer sings, %.2f m in the groove without them' % (1000.0 * max(offs), w_sing, w_gone),
              max(offs) < 0.004 and w_sing > 1.0 and w_gone < 0.4, widths)
    except Exception:
        res['errors'].append(('river', traceback.format_exc()))
        check('Stem River bands', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Voice Brush: the voice's stroke
    try:
        layers.apply_look('VOICE_BRUSH')              # (v46: dropped as a preset, its Look kept for the files)
        o, mo = mod_of('MX VoiceBrush')
        iv = {n: float(layers.get_input(mo, n)) for n in (
            'Seconds', 'Speed', 'Brush At', 'Paper Height', 'Points a Second', 'Height', 'Centre', 'Range', 'Width',
            'Lift', 'Curve', 'Run Out', 'Smooth', 'Threshold', 'Drops', 'Vocal Gain')}
        menus = (layers.get_input(mo, 'Source'), layers.get_input(mo, 'Level'))
        Sv = spec('spec_vocals')
        LV, SEC = CH['ch_vocals'], CH['ch_section']
        rep_ = {}
        for f in (F12, start + int(21.0 * fps) + 5, start + int(33.0 * fps)):
            fr = f - start
            now = fr / fps
            pps = iv['Points a Second']
            npts = int(math.ceil((iv['Seconds'] + 4.0) * pps)) + 1
            k0 = math.floor(now * pps)
            i = np.arange(npts)
            t = (k0 - (npts - 1 - i)) / pps
            t[-1] = now
            fk = t * fps
            L = np.clip(0.5 * (at_t(LV, fk) + at_t(LV, fk - 1.0)), 0.0, 1.0) ** iv['Curve']
            num, den = np.zeros(npts), np.zeros(npts)
            for b in G45.CENTROID_BANDS:
                sv = np.maximum(spec_at(Sv, fk, b), 0.0)
                num += sv * b
                den += sv
            c = num / np.maximum(den, 0.0001)
            w = L + 0.002
            smn = max(float(np.floor(iv['Smooth'] + 0.5)), 0.0)
            hi = np.minimum(i + smn, npts - 1).astype(int)
            lo = (i - smn - 1).astype(int)

            def window(v):              # (the running-sum window: every point within Smooth either side, by weight)
                A, B = np.cumsum(w * v), np.cumsum(w)
                sa = A[hi] - np.where(lo >= 0, A[np.maximum(lo, 0)], 0.0)
                sb = B[hi] - np.where(lo >= 0, B[np.maximum(lo, 0)], 0.0)
                return sa / np.maximum(sb, 1e-6)
            yp = iv['Height'] * np.tanh((window(window(c)) - iv['Centre']) / max(iv['Range'], 0.01))
            xp = iv['Brush At'] - (now - t) * iv['Speed']
            voiced = L > iv['Lift']
            run, cnt = np.zeros(npts), 0
            for q in range(npts):
                cnt = cnt + 1 if voiced[q] else 0
                run[q] = cnt
            dry = np.clip(run / pps / max(iv['Run Out'], 0.01), 0.0, 1.0) ** 1.5
            fl = np.zeros(npts)
            for b in G44.VOICE_BANDS:
                fl += np.maximum(spec_at(Sv, fk, b) - spec_at(Sv, fk - 2.0, b), 0.0)
            fl *= iv['Vocal Gain']
            peak = (fl > iv['Threshold']) & (fl >= fl[np.clip(i - 1, 0, npts - 1)]) & \
                (fl > fl[np.clip(i + 1, 0, npts - 1)]) & voiced
            secp = (at(SEC, fk) != at(SEC, fk - fps / pps)) | ((fk >= 0.0) & (fk < fps / pps))
            co, at_ = mesh_v(o, f)
            part, uv = at_['mx_part'], at_['mx_uv']
            cl = (part < 0.5) & (np.abs(uv[:, 1]) < 1e-4)
            tm = uv[cl, 0].astype(np.float64) / iv['Speed']
            qi = np.clip(np.floor((tm - t[0]) * pps + 0.5), 0, npts - 1).astype(int)
            qi = np.where(np.abs(tm - now) < 1e-4, npts - 1, qi)
            singles = int(sum(1 for q in range(npts) if voiced[q] and (q == 0 or not voiced[q - 1]) and
                              (q == npts - 1 or not voiced[q + 1])))
            off_xy = float(max(np.abs(co[cl, 0] - xp[qi]).max(), np.abs(co[cl, 1] - yp[qi]).max())) if cl.any() else 9.0
            off_dry = float(np.abs(at_['mx_dry'][cl] - dry[qi]).max()) if cl.any() else 9.0
            n_drops = int((np.abs(part - 1.0) < 0.1).sum())
            n_seal = int((np.abs(part - 4.0) < 0.1).sum())
            rep_[round(now, 1)] = {
                'points': npts, 'sung': int(voiced.sum()), 'centre_line': int(cl.sum()), 'singles': singles,
                'all_sung': bool(voiced[qi].all()), 'off_xy': off_xy, 'off_dry': off_dry,
                'flicks': [int(peak.sum()), n_drops / (iv['Drops'] * 13.0)], 'seals': [int(secp.sum()), n_seal / 4.0],
                'climb': [round(float(yp[voiced].min()), 2), round(float(yp[voiced].max()), 2)] if voiced.any() else None}
        res['info']['brush'] = rep_
        okb = all(r_['all_sung'] and r_['off_xy'] < 0.002 and r_['off_dry'] < 0.002 and
                  r_['centre_line'] in (r_['sung'], r_['sung'] - r_['singles']) and
                  abs(r_['flicks'][0] - r_['flicks'][1]) < 1e-6 and abs(r_['seals'][0] - r_['seals'][1]) < 1e-6
                  for r_ in rep_.values())
        check('Voice Brush: its stroke only where the voice sings, climbing with its brightness (%s m) and as dry as '
              'far into its phrase it is (%.2f mm and %.4f off at most), a flick of ink each syllable (%s) and a seal '
              'where each section starts (%s), over 3 frames' % (
                  ', '.join('%s..%s' % tuple(r_['climb']) for r_ in rep_.values() if r_['climb']),
                  1000.0 * max(r_['off_xy'] for r_ in rep_.values()), max(r_['off_dry'] for r_ in rep_.values()),
                  ', '.join(str(r_['flicks'][0]) for r_ in rep_.values()),
                  ', '.join(str(r_['seals'][0]) for r_ in rep_.values())),
              okb and menus == ('Vocals', 'Vocals') and sum(r_['seals'][0] for r_ in rep_.values()) >= 1, rep_)
    except Exception:
        res['errors'].append(('brush', traceback.format_exc()))
        check('Voice Brush stroke', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Sound Knots: the waveforms' portraits
    try:
        defaults.apply('SM_SOUNDKNOTS', sc)
        o, mo = mod_of('MX SoundKnots')
        iv = {n: float(layers.get_input(mo, n)) for n in ('Points', 'Size', 'Spread', 'Trails', 'Spin', 'Least Size',
                                                          'Smooth (ms)')}
        for k, nm in enumerate(('Drums', 'Bass', 'Vocals', 'Other')):
            iv['D%d' % k] = float(layers.get_input(mo, '%s Delay (ms)' % nm))
            iv['W%d' % k] = float(layers.get_input(mo, '%s Window (ms)' % nm))
        WV = [wave(w) for _c, _s, w in G45.STEMS]
        LVk = [CH[c] for c, _s, _w in G45.STEMS]

        f32 = np.float32

        def wave_at(w, tq):            # (in float32 as the nodes work: a quarter of a million samples in, a sample's
            s_ = (tq * f32(rate)).astype(f32)                       # hundredth matters on the drums' edges)
            s0 = np.floor(s_)
            fr_ = (s_ - s0).astype(np.float64)
            i0 = np.clip(s0, 0, len(w) - 1).astype(int)
            i1 = np.clip(s0 + f32(1.0), 0, len(w) - 1).astype(int)
            return w[i0] * (1.0 - fr_) + w[i1] * fr_
        hs = f32(iv['Smooth (ms)'] / 1000.0)

        def wvs(w, tq):
            return (wave_at(w, (tq - hs).astype(f32)) + wave_at(w, (tq + hs).astype(f32)) + 2.0 * wave_at(w, tq)) * 0.25
        offs, meds, sizes = [], [], []
        Pn = int(iv['Points'])
        for f in (F12, FL):
            fr = f - start
            now = fr / fps
            co, at_ = mesh_v(o, f)
            bar = float(at(CH['ch_bar'], fr))
            for k in range(4):
                sel = (at_['mx_part'] < 0.5) & (np.abs(at_['mx_stem'] - k) < 0.1) & (at_['mx_age'] < 1e-6)
                ring = co[sel][:Pn * 6].reshape(Pn, 6, 3).mean(1)
                u = (np.arange(Pn, dtype=f32) / f32(Pn - 1.0)).astype(f32)
                tau = f32(iv['D%d' % k]) / f32(1000.0)
                now32 = f32(fr) / f32(fps)
                tt = (now32 - (f32(1.0) - u) * (f32(iv['W%d' % k]) / f32(1000.0))).astype(f32)
                q = np.stack([wvs(WV[k], tt), wvs(WV[k], (tt - tau).astype(f32)),
                              wvs(WV[k], (tt - tau * f32(2.0)).astype(f32))], 1)
                rms = max(float(np.std(q[:, 0])) * 2.2, 0.03)
                lvl = float(np.clip(at(LVk[k], fr), 0.0, 1.0))
                size = iv['Size'] * (iv['Least Size'] + (1.0 - iv['Least Size']) * lvl)
                q = q / rms
                ql = np.maximum(np.linalg.norm(q, axis=1), 1e-6)
                p = q * (np.tanh(ql) / ql * size)[:, None]
                ang = bar * iv['Spin'] * 2.0 * math.pi + k * 1.3
                ca, sa = math.cos(ang), math.sin(ang)
                p = np.stack([p[:, 0] * ca - p[:, 1] * sa + iv['Spread'] * (k - 1.5), p[:, 0] * sa + p[:, 1] * ca,
                              p[:, 2]], 1)
                dd = np.abs(ring - p).max(1)
                offs.append(float(dd.max()))
                meds.append(float(np.median(dd)))
                sizes.append(round(float(np.linalg.norm(p[:, :2] - p[:, :2].mean(0), axis=1).max()), 2))
        res['info']['knots'] = {'off': offs, 'median': meds, 'reach': sizes}
        # (worked out in float32 where the nodes are - the moments a quarter of a million samples in - or the drums'
        # steepest edges would slip a hundredth of a sample)
        check('Sound Knots: every point of each stem\'s knot (w(t), w(t - d), w(t - 2d)) of its own waveform, d its '
              'own delay, sized to its loudness and turning on the bar (%.3f mm off typically, %.3f at most, 4 knots '
              'over 2 frames; reaching %s m)' % (1000.0 * max(meds), 1000.0 * max(offs),
                                                 ', '.join(str(x) for x in sizes)),
              max(offs) < 0.002 and max(meds) < 0.0005)
    except Exception:
        res['errors'].append(('knots', traceback.format_exc()))
        check('Sound Knots', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Kick Sunflower: a floret a kick
    try:
        defaults.apply('SM_KICKSUNFLOWER', sc)
        o, mo = mod_of('MX Phyllo')
        iv = {n: float(layers.get_input(mo, n)) for n in ('Radius', 'Fill', 'Floret Size', 'Dome')}
        acc, secv = CH['ch_kick_acc'], CH['ch_section']
        nr = np.floor(acc.astype(np.float64) + 0.5)
        n_all = max(float(np.floor(acc[-1] + 0.5)), 1.0)
        kick_f = [f_ for f_ in range(len(acc)) if (f_ == 0 and nr[0] > 0.5) or (f_ > 0 and nr[f_] > nr[f_ - 1])]
        rep_ = {}
        for f in (F12, FL, start + nk - 2):
            fr = f - start
            n_now = float(np.floor(at(acc, fr) + 0.5))
            n_eff = max(n_all + (n_now - n_all) * iv['Fill'], 1.0)
            ks = [f_ for f_ in kick_f if f_ <= math.floor(fr)]
            co, at_ = mesh_v(o, f)
            sel = at_['mx_part'] < 0.5
            fl_ = co[sel]
            nfl = len(fl_) // 62
            cen = fl_[:nfl * 62].reshape(nfl, 62, 3).mean(1)
            n = nr[ks]
            rr = iv['Radius'] * np.sqrt(np.maximum(n - 0.5, 0.0) / n_eff)
            th = n * G45.GOLDEN
            pred = np.stack([rr * np.cos(th), rr * np.sin(th), iv['Dome'] * (1.0 - (rr / iv['Radius']) ** 2)], 1)
            sec_m = at_['mx_sec'][sel][:nfl * 62].reshape(nfl, 62)[:, 0] if nfl else np.zeros(0)
            ok_n = nfl == len(ks) and len(fl_) == nfl * 62
            rep_[round(fr / fps, 1)] = {
                'florets': nfl, 'kicks': len(ks), 'off': float(np.abs(cen - pred).max()) if ok_n and nfl else 9.0,
                'sections': sorted(set(int(x) for x in np.round(sec_m))) if nfl else [],
                'sec_ok': bool(ok_n and np.array_equal(np.round(sec_m), np.round(secv[ks]))),
                'head': round(float(rr.max()), 2) if nfl else 0.0}
        res['info']['sunflower'] = {'n_all': n_all, 'by_time': rep_}
        check('Kick Sunflower: every kick so far a floret (%s) at the golden angle and sqrt(n / the song\'s %d kicks) '
              'of the way out (%.2f mm off at most), in its section\'s colour (%s), the head full grown (%.2f of %.1f m) '
              'as the song ends' % (', '.join('%d' % r_['florets'] for r_ in rep_.values()), n_all,
                                    1000.0 * max(r_['off'] for r_ in rep_.values()),
                                    list(rep_.values())[-1]['sections'], list(rep_.values())[-1]['head'],
                                    iv['Radius']),
              all(r_['florets'] == r_['kicks'] and r_['off'] < 0.002 and r_['sec_ok'] for r_ in rep_.values()) and
              list(rep_.values())[-1]['kicks'] >= int(n_all) - 2 and list(rep_.values())[-1]['head'] > iv['Radius'] * 0.98,
              rep_)
    except Exception:
        res['errors'].append(('sunflower', traceback.format_exc()))
        check('Kick Sunflower', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Step City Corners: the street round the loop
    try:
        layers.apply_look('STEP_CITY_CORNERS')        # (v46: dropped as a preset, its Look kept for the files)
        o, mo = mod_of('MX StepCity')
        iv = {n: float(layers.get_input(mo, n)) for n in (
            'Bars Ahead', 'Bars Behind', 'Steps', 'Bar Length', 'Kick Height', 'Snare Height', 'Hats Height', 'Base',
            'Threshold', 'Curve', 'Front', 'Block', 'Street', 'Kick Width', 'Snare Width', 'Hats Width', 'Row Gap',
            'Corners',
            'Corner Every (beats)', 'Turn Beats', 'Corner Radius')}
        steps, behind = int(iv['Steps']), int(iv['Bars Behind'])
        rows = int(iv['Bars Ahead']) + behind + 1
        nbld = rows * steps * 6
        v_ = iv['Bar Length'] * 0.25
        cb, tbs, rc_ = iv['Corner Every (beats)'], iv['Turn Beats'], iv['Corner Radius']
        bars = CH['ch_bar']
        turn_f = [fr_ for fr_ in range(int(8 * fps), nk - 2) if 0.3 < (4.0 * bars[fr_]) % cb < tbs - 0.3]
        frames = ([start + turn_f[0], start + turn_f[len(turn_f) // 2]] if turn_f else []) + [FL]
        half = iv['Street'] * 0.5
        wk, ws_, wh, gap = iv['Kick Width'], iv['Snare Width'], iv['Hats Width'], iv['Row Gap']
        x_lane = [half + wh + gap + ws_ + gap + wk * 0.5, half + wh + gap + ws_ * 0.5, half + wh * 0.5]
        errs, moved, hoff = [], 0.0, 0.0
        for f in frames:
            co, at_, _first, _nf = mesh_at(o, f)
            cc = co[at_['mx_part'][1] < 0.5]
            fr = f - start
            if len(cc) != nbld * 8:
                errs.append(('count', len(cc), nbld * 8))
                continue
            cc = cc.reshape(nbld, 8, 3).astype(np.float64)
            h_meas = cc[:, :, 2].max(1) - cc[:, :, 2].min(1)
            i = np.arange(nbld)
            r, rem = i // (steps * 6), i % (steps * 6)
            s_, rem6 = rem // 6, rem % 6
            lane = rem6 // 2
            side = (rem6 - lane * 2) * 2 - 1
            bar = float(at(bars, fr))
            tb = np.floor(bar) + r - behind + s_ / steps
            ago = bar - tb
            fs_ = fr - ago * 4.0 * fpb_at(fr)
            hit = np.zeros(nbld)
            for li, ch in enumerate(('ch_kick', 'ch_snare', 'ch_hats')):
                v = CH[ch]
                best = np.zeros(nbld)
                for d in (-1.0, 0.0, 1.0):
                    best = np.maximum(best, np.maximum(at(v, fs_ + d) - at(v, fs_ + d - 1.0), 0.0))
                hit = np.where(lane == li, best, hit)
            hit = np.clip(hit * 1.6, 0.0, 1.0)
            up = np.power(hit, iv['Curve']) * (hit > iv['Threshold'])
            h_pred = up * np.choose(lane, [iv['Kick Height'], iv['Snare Height'], iv['Hats Height']]) + iv['Base']
            cam_m, stl = beat_corners_v(np.array([4.0 * bar]), v_, cb, tbs, rc_)
            s_b, _st = beat_corners_v(4.0 * (bar - ago), v_, cb, tbs, rc_)
            y_c = iv['Front'] + (s_b - float(cam_m[0])) + iv['Bar Length'] / steps * 0.5
            lw = np.choose(lane, [wk, ws_, wh])
            sy = iv['Bar Length'] / steps * iv['Block']
            corners = []
            for cx_ in (-0.5, 0.5):
                for cy_ in (-0.5, 0.5):
                    for cz_ in (0.0, 1.0):
                        corners.append(np.stack([side * np.choose(lane, x_lane) + cx_ * lw, y_c + cy_ * sy,
                                                 h_pred * cz_], 1))
            straight = np.stack(corners, 1).reshape(-1, 3)
            pred = corner_bend(straight, float(cam_m[0]), stl, rc_).reshape(nbld, 8, 3)
            dmat = np.linalg.norm(cc[:, :, None, :] - pred[:, None, :, :], axis=3)      # (each measured corner to
            errs.append(float(dmat.min(2).max()))                                       # its nearest predicted)
            hoff = max(hoff, float(np.abs(h_meas - h_pred).max()))
            moved = max(moved, float(np.abs(pred.reshape(-1, 3)[:, :2] - straight[:, :2]).max()))
        res['info']['stepcity_corners'] = {'off': errs, 'height_off': hoff, 'bent': moved, 'frames': frames}
        check('Step City Corners: every building where the flight reaches its step round the loop - the street '
              'turning a corner every %.0f beats on the beat, radius %.0f m - (each corner of it %s mm off at most '
              'over %d frames, two in a turn; the loop moving them up to %.0f m) and as tall as its hit (%.3f m off)' % (
                  cb, rc_, ', '.join('%.2f' % (1000.0 * e) for e in errs if isinstance(e, float)), len(frames), moved,
                  hoff),
              iv['Corners'] == 1.0 and len(turn_f) > 0 and all(isinstance(e, float) and e < 0.003 for e in errs) and
              hoff < 0.01 and moved > 1.0 and rc_ > x_lane[0] + wk * 0.5, errs)
    except Exception:
        res['errors'].append(('stepcity_corners', traceback.format_exc()))
        check('Step City Corners', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Suminagashi Paper, Morpho Wings, Stem Tunnel
    try:
        defaults.apply('SM_SUMINAGASHI', sc)
        _o, mo_s = mod_of('MX InkPool')
        g_dark = materials.knob(layers.get_input(mo_s, 'Material'), 'MX Gloss').default_value
        defaults.apply('SM_SUMIPAPER', sc)
        _o, mo_p = mod_of('MX InkPool')
        mp = layers.get_input(mo_p, 'Material')
        g_pale = materials.knob(mp, 'MX Gloss').default_value
        body = materials.knob(mp, 'MX Ink Body').default_value
        wcol = tuple(materials.knob(mp, 'MX Water').default_value)[:3]
        icol = tuple(materials.knob(mp, 'MX Ink 1').default_value)[:3]
        wl = 0.2126 * wcol[0] + 0.7152 * wcol[1] + 0.0722 * wcol[2]
        il = 0.2126 * icol[0] + 0.7152 * icol[1] + 0.0722 * icol[2]
        check('Suminagashi Paper: pale water (%.2f) and black ink (%.3f), the ink dyeing it wholly (%.1f), matt (Gloss '
              '%.2f); Suminagashi\'s dark water as glossy as it was (Gloss %.1f)' % (wl, il, body, g_pale, g_dark),
              wl > 0.5 and il < 0.01 and body == 1.0 and g_pale < 0.3 and g_dark == 1.0)
    except Exception:
        res['errors'].append(('sumi_paper', traceback.format_exc()))
        check('Suminagashi Paper', False, traceback.format_exc()[-400:])
    try:
        defaults.apply('SM_STEREOWINGS', sc)
        o, _m = mod_of('MX Wings')
        co_s = [mesh_at(o, f)[0].copy() for f in (F12, FL)]
        defaults.apply('SM_MORPHOWINGS', sc)
        o, mo = mod_of('MX Wings')
        co_m = [mesh_at(o, f)[0] for f in (F12, FL)]
        mk = layers.get_input(mo, 'Material').get('mx_kind')
        dd = max(float(np.abs(a_ - b_).max()) for a_, b_ in zip(co_s, co_m)) if all(
            a_.shape == b_.shape for a_, b_ in zip(co_s, co_m)) else 9.0
        check('Morpho Wings: folding and beating exactly as Stereo Wings do (%.1g m apart over 2 frames), in Morpho' % dd,
              dd < 1e-5 and mk == 'MORPHO')
    except Exception:
        res['errors'].append(('morpho', traceback.format_exc()))
        check('Morpho Wings', False, traceback.format_exc()[-400:])
    try:
        defaults.apply('SM_STEMTUNNEL', sc)
        o, mo = mod_of('MX HoloTerrain')
        iv = {n: float(layers.get_input(mo, n)) for n in ('Wrap', 'Stems', 'Width')}
        co, at_, first, _nf = mesh_at(o, FL)
        land = at_['mx_part'][1] < 0.5 if at_['mx_part'][0] == 'POINT' else np.ones(len(co), bool)
        stem = at_['mx_stem'][1] if at_['mx_stem'][0] == 'POINT' else np.zeros(len(co))
        band = land & (co[:, 1] > 18.0) & (co[:, 1] < 24.0)
        spans, centres = [], []
        for k in range(4):
            sel = band & (np.abs(stem - k) < 0.1)
            ang = np.arctan2(co[sel, 0], -co[sel, 2])
            m_ = math.atan2(float(np.sin(ang).mean()), float(np.cos(ang).mean()))
            d_ = (ang - m_ + math.pi) % (2.0 * math.pi) - math.pi
            spans.append(round(math.degrees(float(d_.max() - d_.min())), 1))
            centres.append(m_)
        gaps_ = sorted(round(math.degrees((centres[(k + 1) % 4] - centres[k]) % (2.0 * math.pi)), 1) for k in range(4))
        rad = np.hypot(co[band, 0], co[band, 2])
        res['info']['stem_tunnel'] = {'spans': spans, 'gaps': gaps_, 'radius': [float(rad.min()), float(rad.max())]}
        check('Stem Tunnel: the land curled into a tunnel (radius %.1f to %.1f m), the four stems a quarter of the round '
              'each (%s degrees across, %s apart)' % (rad.min(), rad.max(), spans, gaps_),
              iv['Wrap'] == 1.0 and iv['Stems'] == 1.0 and all(75.0 < sp_ < 100.0 for sp_ in spans) and
              all(80.0 < gp < 100.0 for gp in gaps_) and rad.max() <= iv['Width'] / (2.0 * math.pi) + 0.5)
    except Exception:
        res['errors'].append(('stem_tunnel', traceback.format_exc()))
        check('Stem Tunnel', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ a frame of each renders lit
    if WHAT == 'all':
        lums, clip, secs_ = {}, {}, {}
        for k in KEPT46:
            try:
                defaults.apply(k, sc)
                p = os.path.join(OUT, 'frame_%s.png' % k)
                secs_[k] = round(frame_png(sc, p, F12), 2)
                a = pixels(p)
                lums[k] = round(lum(a), 4)
                clip[k] = round(float((a.max(axis=2) > 0.995).mean()), 4)
            except Exception:
                res['errors'].append((k, traceback.format_exc()))
                lums[k] = -1.0
        res['info']['render'] = {'lum': lums, 'clipped': clip, 'secs': secs_}
        dark = {k: v for k, v in lums.items() if v < 0.015}
        blown = {k: v for k, v in clip.items() if v > 0.2}
        check('a frame of each new preset renders lit, none blown out (mean %.3f to %.3f, %.1f %% clipped at most; '
              '%.1f to %.1f s at 20 %%)' % (min(lums.values()), max(lums.values()), 100 * max(clip.values() or [0]),
                                            min(secs_.values() or [0]), max(secs_.values() or [0])),
              len(lums) == len(KEPT46) and not dark and not blown, dark, blown)
        save()

    # ------------------------------------------------------------------ saved with a machine on and opened again
    defaults.apply('SM_FERROBASS', sc)
    o, _mo = mod_of('MX Ferro')
    n_before = mesh_at(o, FL)[3]
    fp = os.path.join(OUT, 'v45_saved.blend')
    bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True)
    bpy.ops.wm.open_mainfile(filepath=fp, load_ui=False)
    sc = bpy.context.scene
    o, mo = mod_of('MX Ferro')
    m = layers.get_input(mo, 'Material') if mo is not None else None
    n_after = mesh_at(o, FL)[3] if o is not None else -1
    check('saved with Ferro Bass on and opened again: its pool in Ferrofluid, the same %d faces of fluid and plate' %
          n_before, sc.get('mx_preset') == 'SM_FERROBASS' and m is not None and m.get('mx_kind') == 'FERRO' and
          n_after == n_before and n_before > 10000, n_after)
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
save()
n_ok = sum(1 for v in res['checks'].values() if v)
log('DONE %d/%d errors %d' % (n_ok, len(res['checks']), len(res['errors'])))
