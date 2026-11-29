"""v51 (round 23): Modular 2 - the Cloner's v51 options (the Tube, Band By, Delay By, a frame's Sides, the Orbit and
Orbit Drive) and four patches of it, four more pictures on the Screen, four more remixes; Tile Turn, Colour E-Paper and
Cracked Screen dropped; and nine Visual FX in fifteen new Color Corrections: codes and signals.

  the batch: the 22 Modular presets (v50's seven patches, the eight new ones, v50's three remixes, the four new ones),
    462 in all; Tile Turn gone (its Look off the panel, kept); the eight Looks after v50's in the Modular section with
    their kinds, icons and cameras; the four new surfaces and the Clone surface's Lacquer, no knob a colour in one
    surface and a number in another; the 3 x 5 font
  the group: MX Cloner version 2 builds, every link valid, its menus with their choices (Tube; Band By; Delay By), the
    new inputs at round 22's by default - and with them, round 22's Cloner exactly, point for point (tests/ref), on
    the four v50 patches
  each new preset applies: its surfaces, no NaN, every driver simple, Preset Settings and Its Technique
  the Cloner's new options at work against numpy: Spectrum Tube's every column round the tube, in from the wall as
    long as its drive (its band round the ring, its moment down the tube); Spectrogram's every column as tall as its
    band across at its row's moment; Wave Dots' every dot round its orbit, as wide as its drive, and its size; Hex
    Twist's every hexagon at its depth, round its orbit and turned
  the remixes put on their favourite with its chain
  the Color Corrections: the nine new Visual FX build (a Signals category), at Amount 0 each the picture exactly; the
    Codes & Signals kind (93 in ten kinds; Colour E-Paper and Cracked Screen off the lists, their chains kept), one at
    a time last on the Stereo Out; each new one renders and changes the picture
  a frame of each renders lit, none blown out; saved with the tube on and opened again

Blender -b --factory-startup --python bl_v51.py -- <src> <analysis_dir> <out_dir> [all|norender]
"""
import importlib.util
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
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SRC)
os.makedirs(OUT, exist_ok=True)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', '_camstrip', 'stems', 'analyses'))
res = {'errors': [], 'checks': {}, 'timing': {}, 'info': {}}
N_PRESETS = 498                 # (v50's 451, less Tile Turn, the eight new patches and the four new remixes; v52: twelve more; v53: twelve more; v54: twelve more)
GROUP = 'Modular'
TAU = 2.0 * math.pi
HALF_PI = 0.5 * math.pi
MD50 = ['MD_CUBEWAVE', 'MD_TWISTTUNNEL', 'MD_PHASERINGS', 'MD_PLASMALINES', 'MD_MOIRE', 'MD_VIDEOSYNTH',
        'MD_RASTERBARS']
REMIX50 = ['MD_MOSHCORNERS', 'MD_SORTEDCORONA', 'MD_EINKHARMONO']
LOOKS50 = ['CUBE_WAVE', 'TWIST_TUNNEL', 'PHASE_RINGS', 'PLASMA_LINES', 'MOIRE', 'VIDEO_SYNTH', 'RASTER_BARS']
# each new patch: its Look, its layers' surfaces, its room
TABLE = {
    'MD_SPECTRUMTUBE': ('SPECTRUM_TUBE', ['CLONE'], 'SM_BLACKBOX'),
    'MD_SPECTROGRAM': ('SPECTROGRAM', ['CLONE'], 'SM_BLACKBOX'),
    'MD_WAVEDOTS': ('WAVE_DOTS', ['CLONE'], 'SM_BLACKBOX'),
    'MD_HEXTWIST': ('HEX_TWIST', ['CLONE'], 'SM_BLACKBOX'),
    'MD_POLARTUNNEL': ('POLAR_TUNNEL', ['POLARTUNNEL'], 'SM_BLACKBOX'),
    'MD_METABALLS': ('METABALL_LINES', ['METABALLS'], 'SM_BLACKBOX'),
    'MD_KALEIDOFRACTAL': ('KALEIDO_FRACTAL', ['KALIFRACT'], 'SM_BLACKBOX'),
    'MD_MATRIXRAIN': ('MATRIX_RAIN', ['MATRIXRAIN'], 'SM_BLACKBOX'),
}
# each new remix: the favourite it is, the screen-effects chain it adds
REMIX = {'MD_SORTEDSTORM': ('DK_HYPERSTORM', 'SORT_STORM'),
         'MD_SORTEDTWIST': ('MD_TWISTTUNNEL', 'SORT_SIDE'),
         'MD_MOSHCANYON': ('DK_ISOCANYON', 'MOSH_BAR'),
         'MD_CRUSHEDWISP': ('DK_DATAWISP', 'CRUSH_KICK')}
SURFACES = ('POLARTUNNEL', 'METABALLS', 'KALIFRACT', 'MATRIXRAIN')
# (the Cloner's new inputs and their defaults: round 22's Cloner exactly)
NEW_IN = (('Sides', 4), ('Band By', 'Distance'), ('Delay By', 'Distance'), ('Orbit', 0.0), ('Orbits a Beat', 1.0),
          ('Orbit Drive', 0.0))
NEWFX = ('ascii', 'anaglyph', 'interlace', 'rolling_shutter', 'bayer', 'lidar', 'scanner', 'hologram', 'packet_loss')
CODES = ['CC_ASCII', 'CC_ASCIICOLOUR', 'CC_MATRIXCODE', 'CC_ANAGLYPH', 'CC_INTERLACED', 'CC_ROLLING', 'CC_BAYER',
         'CC_LIDAR', 'CC_SCANNER', 'CC_HOLOGRAM', 'CC_PACKETLOSS', 'CC_SORTRISE', 'CC_SORTSIDE', 'CC_SORTMELT',
         'CC_SORTGLITCH']
DROPPED_CC = ('CC_EPAPERCOLOUR', 'CC_CRACKED')


def log(*a):
    print('MXV51', *a, flush=True)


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
    me = bpy.data.objects['MX_DATA_Chan'].data
    a = me.attributes.get(name)
    v = np.zeros(len(me.vertices), np.float32) if a is None else np.empty(len(a.data), np.float32)   # (a missing one: 0)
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
    at_ = {}
    for a in me.attributes:
        if a.name.startswith('mx_') and a.data_type in ('FLOAT', 'INT') and a.domain in ('POINT', 'FACE'):
            v = np.empty(len(a.data), np.float32 if a.data_type == 'FLOAT' else np.int32)
            a.data.foreach_get('value', v)
            at_[a.name] = (a.domain, v.astype(np.float32))
    ls = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get('loop_start', ls)
    lv = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get('vertex_index', lv)
    first = lv[ls] if len(ls) else np.zeros(0, np.int32)
    nf = len(me.polygons)
    e.to_mesh_clear()
    return co.reshape(-1, 3), at_, first, nf


def mesh_v(o, f, prefixes=('mx_',)):
    """mesh_at with the vector attributes too: (positions, {name: values}), each per point (those whose names start
    with one of the prefixes)."""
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
        if not a.name.startswith(tuple(prefixes)) or a.domain != 'POINT':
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


def iface_default(t, name):
    for it in t.interface.items_tree:
        if it.item_type == 'SOCKET' and it.in_out == 'INPUT' and it.name == name:
            return it.default_value
    return None


def mod_of(name):
    from mixxer.viz import layers
    o = next((o for o in layers.layer_objects() if layers.viz_mod(o).node_group.name == name), None)
    return o, (layers.viz_mod(o) if o is not None else None)


def at(v, f):
    """A channel at song frames f (floored, clamped: Ctx.chan_at)."""
    i = np.floor(np.clip(np.asarray(f, np.float64), 0.0, len(v) - 1)).astype(int)
    return v[i]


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


def frac(x):
    return x - np.floor(x)


def eval_group_geo(build):
    """A small throwaway geometry-node tree (build(t, out) links its output) on an object: its evaluated mesh's
    points."""
    t = bpy.data.node_groups.new('T48', 'GeometryNodeTree')
    t.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    out = t.nodes.new('NodeGroupOutput')
    build(t, out)
    me = bpy.data.meshes.new('T48m')
    ob = bpy.data.objects.new('T48o', me)
    bpy.context.scene.collection.objects.link(ob)
    mod = ob.modifiers.new('g', 'NODES')
    mod.node_group = t
    dg = bpy.context.evaluated_depsgraph_get()
    e = ob.evaluated_get(dg)
    m2 = e.to_mesh()
    co = np.empty(len(m2.vertices) * 3, np.float32)
    m2.vertices.foreach_get('co', co)
    e.to_mesh_clear()
    bpy.data.objects.remove(ob)
    bpy.data.node_groups.remove(t)
    return co.reshape(-1, 3).astype(np.float64)


_RAND = {}


def bl_rand(seed, n):
    """Blender's own Random Value (a float, 0..1) for the IDs 0..n-1 at a seed, read off a throwaway tree."""
    key = (int(seed), int(n))
    if key not in _RAND:
        def build(t, out):
            pts = t.nodes.new('GeometryNodePoints')
            pts.inputs['Count'].default_value = int(n)
            idx = t.nodes.new('GeometryNodeInputIndex')
            rv = t.nodes.new('FunctionNodeRandomValue')
            rv.data_type = 'FLOAT'
            ins = {s.name: s for s in rv.inputs if s.enabled}
            ins['Min'].default_value = 0.0
            ins['Max'].default_value = 1.0
            ins['Seed'].default_value = int(seed)
            t.links.new(idx.outputs[0], ins['ID'])
            xyz = t.nodes.new('ShaderNodeCombineXYZ')
            t.links.new(next(s for s in rv.outputs if s.enabled), xyz.inputs[0])
            sp = t.nodes.new('GeometryNodeSetPosition')
            t.links.new(pts.outputs[0], sp.inputs['Geometry'])
            t.links.new(xyz.outputs[0], sp.inputs['Position'])
            pv = t.nodes.new('GeometryNodePointsToVertices')
            t.links.new(sp.outputs[0], pv.inputs['Points'])
            t.links.new(pv.outputs[0], out.inputs[0])
        _RAND[key] = eval_group_geo(build)[:, 0]
    return _RAND[key]


def beat_np(CH, fr, ease):
    """_beat_clock at a whole frame."""
    f32 = np.float32
    b = f32(at(CH['ch_beat'], fr))
    bar = f32(at(CH['ch_bar'], fr))
    ph = f32(b - np.floor(b))
    q = min(float(np.floor(f32((bar - np.floor(bar)) * f32(4.0) + f32(0.001)))), 3.0)
    e = min(max(float(ph) / max(ease, 0.01), 0.0), 1.0)
    return {'phase': float(ph), 'count': float(np.floor(b)), 'quarter': q, 'down': 1.0 - min(q, 1.0),
            'ease': e * e * (3.0 - 2.0 * e), 'bar': float(bar), 'beat': float(b)}


def snap_np(x, snap):
    x = np.clip(x, 0.0, 1.0)
    return (1.0 - snap) * x * x * (3.0 - 2.0 * x) + snap * (1.0 - (1.0 - x) ** 3)


def rate_np(beat, fq):
    return np.maximum(at_t(beat, fq) - at_t(beat, np.asarray(fq, np.float64) - 1.0), 0.002)


def sixteenth_np(beat, fq, back=0.0):
    ph = frac(at_t(beat, fq) * 4.0)
    return np.asarray(fq, np.float64) - (ph + back) * 0.25 / rate_np(beat, fq)


def onsets(CH, ch):
    """_onset: the song frames a hit starts on ('kick': the kicks counted)."""
    if ch == 'kick':
        kc = np.round(CH['ch_kick_acc'].astype(np.float64))
        kp = np.concatenate([[kc[0]], kc[:-1]])
        on = kc > kp
        on[0] = on[0] or kc[0] > 0.5
    else:
        v = CH[ch].astype(np.float64)
        vp = np.concatenate([[v[0]], v[:-1]])
        on = (v > 0.5) & (vp <= 0.5)
    return np.nonzero(on)[0].astype(np.float64)


def near(fr_list, now, lo, hi):
    """_hits_near: the hits from lo to hi frames from now, in frame order."""
    return fr_list[(fr_list >= now + lo) & (fr_list <= now + hi)]


def ref_module(fname):
    """A round's groups file kept in tests/ref (the Mac's file as it was), loaded as a module of the package."""
    spec = importlib.util.spec_from_file_location('mixxer.viz.' + fname[:-3], os.path.join(HERE, 'ref', fname))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_ref(name, builder):
    """The round-22 group built beside the current one (as '<name> R22'), the current left as it was."""
    cur = bpy.data.node_groups.get(name)
    if cur is not None:
        cur.name = name + ' CUR'
    t = builder()
    t.name = name + ' R22'
    if cur is not None:
        cur.name = name
    return t


def copy_inputs(src_mod, dst_mod):
    from mixxer.viz import layers
    names = [it.name for it in dst_mod.node_group.interface.items_tree
             if it.item_type == 'SOCKET' and it.in_out == 'INPUT' and it.socket_type != 'NodeSocketGeometry']
    n = 0
    for nm in names:
        try:
            v = layers.get_input(src_mod, nm)
        except Exception:
            continue
        layers.set_input(dst_mod, nm, v)
        n += 1
    return n


def twin(o, tree):
    """A copy of a layer object wearing another group, with the same inputs."""
    from mixxer.viz import layers
    o2 = o.copy()
    o2.data = o.data.copy()
    for c in o.users_collection:
        c.objects.link(o2)
    o2.name = o.name + ' twin'
    m2 = layers.viz_mod(o2) or next(m for m in o2.modifiers if m.type == 'NODES')
    src = layers.viz_mod(o)
    m2.node_group = tree
    copy_inputs(src, m2)
    o2.update_tag()
    return o2, m2


def same_mesh(a, b):
    """Two mesh_v results the same, bit for bit: every point and every point attribute."""
    (ca, aa), (cb, ab) = a, b
    if ca.shape != cb.shape or sorted(aa) != sorted(ab):
        return False, ('shape', ca.shape, cb.shape, sorted(set(aa) ^ set(ab)))
    if not np.array_equal(ca, cb):
        return False, ('points', float(np.abs(ca - cb).max()))
    for k in aa:
        if aa[k].shape != ab[k].shape or not np.array_equal(aa[k], ab[k]):
            return False, ('attr', k)
    return True, None


def rot(axis, ang):
    c, s = math.cos(ang), math.sin(ang)
    if axis == 'x':
        return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]])
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


try:
    import mixxer
    mixxer.register()
    from mixxer import adjust, bake, defaults, fx, glyphs, kinds, vfx, vfxpresets
    from mixxer.viz import groups, layers, materials, surfaces, surfaces_v43, surfaces_v44, surfaces_v45
    from mixxer.viz import surfaces_v46, surfaces_v47, surfaces_v48, surfaces_v49, surfaces_v50, surfaces_v51
    from mixxer.viz import groups_v50, looks_v50, looks_v51  # noqa: F401
    from mixxer.viz import scene as stage
    P = defaults.PRESETS
    icons = set(bpy.types.UILayout.bl_rna.functions['label'].parameters['icon'].enum_items.keys())

    # ================================================================== the batch
    md = [k for k in defaults.ORDER if P[k][1] == GROUP]
    bad = []
    for k, (look, _ks, room) in TABLE.items():
        sp = P[k][4] if k in P else {}
        rk = sp.get('rig') if isinstance(sp.get('rig'), str) else (sp.get('rig') or (None,))[0]
        if k not in P or sp.get('look') != look or kinds.preset_kind(k) != kinds.LOOK_KIND.get(look) or \
                P[k][2] not in icons or rk != room or len(P[k][3]) < 80 or sp.get('blend_of') or sp.get('fuse'):
            bad.append((k, sp.get('look'), kinds.preset_kind(k) if k in P else None, rk))
    for k, (base, chain) in REMIX.items():
        sp = P[k][4] if k in P else {}
        bsp = P[base][4]
        if k not in P or sp.get('mix_of') != base or sp.get('vfx') != chain or sp.get('look') != bsp.get('look') or \
                sp.get('rig') != bsp.get('rig') or kinds.preset_kind(k) != kinds.preset_kind(base) or \
                chain not in vfxpresets.PRESETS or chain not in vfxpresets.ORDER or len(P[k][3]) < 80:
            bad.append((k, base, chain))
    check('%d Modular presets in their group, last - the patches (v50\'s seven, then the eight new ones), then the '
          'remixes (v50\'s three, the four new ones); %d presets in all (Tile Turn gone); each patch of its Look\'s '
          'kind and lit by its room, each remix its favourite with a screen-effects chain' % (len(md), len(P)),
          [k for k in md if k in MD50 or k in TABLE or k in REMIX50 or k in REMIX] ==      # (v52: v52's after them)
          MD50 + list(TABLE) + REMIX50 + list(REMIX) and len(P) == N_PRESETS and
          defaults.ARTISTS[-1] == GROUP and [g for g, _k in defaults.GROUPS][-1] == GROUP and
          dict(defaults.GROUPS)[GROUP] == md and 'MD_TILETURN' not in P and not bad, bad[:3], md)
    lg = dict(layers.LOOK_GROUPS)
    looks = [TABLE[k][0] for k in TABLE]
    check('the eight Looks after v50\'s in the Modular section, last, each with its icon, kind and camera band; the '
          'screens and the Spectrogram kept in front; Tile Turn off the panel but still there',
          looks_v51.NEW == looks and lg.get(GROUP)[:len(LOOKS50) + len(looks)] == LOOKS50 + looks and
          [t for t, _k in layers.LOOK_GROUPS][-1] == GROUP and
          all(k in layers.LOOKS and layers.LOOKS[k][2] in icons and k in layers.CAM_BAND and k in kinds.LOOK_KIND
              for k in looks) and all(layers.CAM_FRONT.get(k) == 8 for k in looks[4:]) and
          layers.CAM_FRONT.get('SPECTROGRAM') == 70 and 'TILE_TURN' in layers.LOOKS and
          'TILE_TURN' not in looks_v50.NEW and looks_v50.DROPPED == ('TILE_TURN',),
          [k for k in looks if k not in layers.LOOKS], lg.get(GROUP))
    ids = [k for k, _l, _d in kinds.KINDS]
    pk = {k: kinds.preset_kind(k) for k in P}
    check('every preset (%d) is of a kind; the kinds\' groups hold them all once' % len(pk),
          all(v in ids for v in pk.values()) and sum(len(ks_) for _l, ks_ in kinds.preset_groups()) == len(P))
    names_c = tuple(adjust.COLOR_KNOBS) + tuple(n for n in surfaces.EXTRA_COLORS if n[0] not in dict(adjust.COLOR_KNOBS))
    names_v = [n for n, _l in surfaces.EXTRA_VALUES]
    clash, built, failed, coat = [], 0, [], None
    for kind in list(surfaces.BUILDERS):
        try:
            m = surfaces.make(kind, 'T51 ' + kind)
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
        if kind == 'CLONE':
            kn = materials.knob(m, 'MX Clone Coat')
            coat = round(float(kn.default_value), 4) if kn is not None else None
        bpy.data.materials.remove(m)
    check('the four new surfaces registered (%s), with labels and their knobs for Its Technique; the Clone surface\'s '
          'Lacquer (%s, round 22\'s by default); all %d surfaces build, no knob a colour in one and a number in another'
          % (', '.join(SURFACES), coat, built),
          all(k in surfaces.BUILDERS and k in surfaces.LABEL for k in SURFACES) and
          sorted(surfaces_v51.TECH) == sorted(SURFACES) and sorted(surfaces_v51.DRAW) == sorted(SURFACES) and
          ('MX Clone Coat', 'Lacquer') in surfaces_v50.TECH['CLONE'] and coat == 0.4 and not clash and not failed,
          clash[:4], failed[:3])
    dec = []
    for gl_, cd_ in list(zip(glyphs.RAIN, glyphs.RAIN_CODES)) + list(zip(glyphs.RAMP, glyphs.RAMP_CODES)):
        rows_ = [''.join('#' if (cd_ >> (r * 3 + c)) & 1 else '.' for c in range(3)) for r in range(5)]
        dec.append(tuple(rows_) == tuple(gl_))
    lit = [bin(c).count('1') for c in glyphs.RAMP_CODES]
    check('the 3 x 5 font: sixteen signs for the rain, all different, and ten for ASCII art from a space to a block, '
          'each lighting more of its cell (%s); every code decodes to its glyph' % lit,
          all(dec) and len(set(glyphs.RAIN_CODES)) == 16 and len(glyphs.RAMP_CODES) == 10 and lit == sorted(lit) and
          lit[0] == 0 and lit[-1] == 15 and surfaces_v51.MR_CODES == glyphs.RAIN_CODES)
    save()

    # ================================================================== the group
    try:
        t0 = time.time()
        t = groups.ensure('MX Cloner', force=True)
        res['timing']['build MX Cloner'] = round(time.time() - t0, 2)
        bl_ = [(lk.from_node.name, lk.to_node.name) for lk in t.links if not lk.is_valid]
        nomenu = [n.name for n in t.nodes if n.bl_idname == 'GeometryNodeMenuSwitch' and not len(n.enum_items)]
        sim = [n.name for n in t.nodes if n.bl_idname in ('GeometryNodeSimulationInput', 'GeometryNodeSimulationOutput')]
        v_ = getattr(groups.BUILDERS.get('MX Cloner'), 'version', None)
        items = {}
        for n in t.nodes:
            if n.bl_idname == 'GeometryNodeMenuSwitch':
                nm_ = [lk.from_socket.name for lk in t.links if lk.to_node == n and lk.to_socket.name == 'Menu']
                items[nm_[0] if nm_ else n.name] = [it.name for it in n.enum_items]
        dflt = {n: iface_default(t, n) for n, _v in NEW_IN}
        check('MX Cloner: builds (%d nodes, %.1f s), every link valid, every menu with its choices (%s), nothing '
              'simulated; version %s; its new inputs at round 22\'s by default (%s)' % (
                  len(t.nodes), res['timing']['build MX Cloner'], '; '.join('%s: %s' % (k_, ', '.join(v__)) for
                                                                            k_, v__ in items.items()), v_,
                  ', '.join('%s %s' % kv for kv in dflt.items())),
              not bl_ and not nomenu and not sim and v_ in (2, 3, 4) and t.get('mx_version') == v_ and  # (v52 3, v53 4)
              items.get('Arrangement') == ['Grid', 'Rings', 'Tunnel', 'Tube'] and
              items.get('Band By')[:3] == ['Distance', 'Across', 'Around'] and
              items.get('Delay By') == ['Distance', 'Depth'] and
              all(str(dflt[n]) == str(v) if isinstance(v, str) else abs(float(dflt[n]) - v) < 1e-9 for n, v in NEW_IN),
              bl_[:3], nomenu[:3], items, dflt)
        mscreen = groups.ensure('MX Screen', force=True)
        check('MX Screen unchanged (version 1; v53: 2, its History; v54: 3, its time slip)',
              mscreen.get('mx_version') in (1, 2, 3) and
              getattr(groups.BUILDERS.get('MX Screen'), 'version', None) == mscreen.get('mx_version'))
    except Exception:
        res['errors'].append(('cloner', traceback.format_exc()))
        check('MX Cloner: builds', False, traceback.format_exc()[-300:])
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
                               'ch_beat', 'ch_bar', 'ch_drop', 'ch_kick_acc', 'ch_bass_hit', 'ch_energy')}
    kick = CH['ch_kick']
    nk = len(kick)
    sp_o = bpy.data.objects['MX_DATA_Spec']
    nb_ = int(sp_o.get('mx_bands', 64))

    def spec(name):
        a = sp_o.data.attributes[name]
        v = np.empty(len(a.data), np.float32)
        a.data.foreach_get('value', v)
        return v.reshape(-1, nb_).astype(np.float64)
    SPEC = {}
    SRC_SPEC = dict(groups.SPEC_SOURCES)
    secs = info.get('sections', [])
    drop = next((s for s in secs if s.get('drop_start') or s.get('label') == 'Drop'), secs[len(secs) // 2])
    i0 = max(min(int((drop['start'] + 2.0) * fps), nk - 12 * fps), 1)
    FL = start + i0 + int(np.argmax(kick[i0:i0 + 5 * fps]))                    # on a kick in the later section
    F12 = start + int(12.0 * fps)
    log('song', info.get('name'), 'loud', FL, 'frames', nk)
    BEAT, BAR = CH['ch_beat'].astype(np.float64), CH['ch_bar'].astype(np.float64)
    beat_frames = np.nonzero(np.floor(BEAT[1:]) > np.floor(BEAT[:-1]))[0] + 1      # (the frames a beat starts on)
    later = beat_frames[beat_frames > (FL - start)]
    save()

    def src_of(mo_, dflt_):
        m_ = layers.get_input(mo_, 'Source')
        nm_ = SRC_SPEC.get(str(m_), dflt_)
        if nm_ not in SPEC:
            SPEC[nm_] = spec(nm_)
        return SPEC[nm_], str(m_)

    def mostly(err, tol, share=0.004):
        """Nearly every clone within tol: a clone whose moment falls right on a frame or a 16th can read the frame
        either side in Blender's single precision - a few such are allowed (how many is reported)."""
        err = np.asarray(err, np.float64)
        n_bad = int((err > tol).sum())
        return n_bad <= max(2, int(share * err.size)), n_bad

    def level_np(S, f, band, iv):
        return np.clip(np.maximum(spec_at(S, f, band), 0.0) ** iv['Curve'] * iv['Gain'], 0.0, 1.0)

    def inputs_of(mo_, names):
        return {n: float(layers.get_input(mo_, n)) for n in names}

    def cloner_state(mo_, fr, d_, copy_=0.0):
        """The Cloner's moment for clones at delay distance d_ (numpy), at song frame fr."""
        iv = inputs_of(mo_, ('Delay', 'Trail Step', 'Low Band', 'High Band', 'Curve', 'Gain', 'Snap', 'Base',
                             'Spectrum', 'Wave', 'Waves a Beat', 'Wave Bass', 'Ripple', 'Snare Ripple', 'Turn',
                             'Turns a Beat', 'Turn Ease', 'Turn Snap', 'Turn Shrink', 'Push', 'Orbit',
                             'Orbits a Beat', 'Orbit Drive', 'Twist', 'Fly'))
        S_, _n = src_of(mo_, 'spec_mix')
        beat_now = float(at_t(BEAT, fr))
        rate = float(rate_np(BEAT, fr))
        back = iv['Delay'] * d_ + copy_ * iv['Trail Step']
        bd = beat_now - back
        fd = fr - back / rate
        return iv, S_, bd, fd

    def cloner_drive(iv, S_, bd, fd, u_):
        band = iv['Low Band'] + (iv['High Band'] - iv['Low Band']) * u_
        e16 = snap_np(frac(bd * 4.0) / 0.6, 1.0)
        lv16 = level_np(S_, sixteenth_np(BEAT, fd, 1.0), band, iv) + e16 * (
            level_np(S_, sixteenth_np(BEAT, fd), band, iv) - level_np(S_, sixteenth_np(BEAT, fd, 1.0), band, iv))
        lv = level_np(S_, fd, band, iv) + iv['Snap'] * (lv16 - level_np(S_, fd, band, iv))
        bass = np.clip(at_t(CH['ch_bass'].astype(np.float64), fd), 0.0, 1.5)
        wave = np.cos(bd * iv['Waves a Beat'] * TAU) * (1.0 + iv['Wave Bass'] * (bass - 1.0))
        kk = np.maximum(at_t(kick.astype(np.float64), fd), 0.0)
        sn = np.maximum(at_t(CH['ch_snare'].astype(np.float64), fd), 0.0)
        D = iv['Base'] + iv['Spectrum'] * lv + iv['Wave'] * wave + iv['Ripple'] * kk + iv['Snare Ripple'] * sn
        tb = bd * iv['Turns a Beat']
        prog = snap_np(frac(tb) / max(iv['Turn Ease'], 0.01), iv['Turn Snap'])
        theta = np.mod(iv['Turn'] * np.floor(tb), TAU) + iv['Turn'] * prog
        mid = np.sin(prog * math.pi) * (iv['Turn'] != 0.0)
        return lv, D, theta, mid

    def ang_err(a_, b_):
        return np.abs(np.mod(a_ - b_ + math.pi, TAU) - math.pi)

    # ------------------------------------------------------------------ round 22's Cloner, point for point
    try:
        R22 = ref_module('groups_v50_r22.py')
        ref = build_ref('MX Cloner', R22.build_cloner)
        check('round 22\'s Cloner built from its own file beside this round\'s (version 1, not in use)',
              ref.get('mx_version') == 1 and ref.users == 0 and
              bpy.data.node_groups['MX Cloner'].get('mx_version') in (2, 3, 4), (ref.name, ref.get('mx_version'),
                                                                               ref.users))
        rep = {}
        for key in ('MD_CUBEWAVE', 'MD_TWISTTUNNEL', 'MD_PHASERINGS', 'LOOK:TILE_TURN'):
            if key.startswith('LOOK:'):
                layers.apply_look(key[5:])
            else:
                defaults.apply(key, sc)
            o, mo = mod_of('MX Cloner')
            for nm, v in NEW_IN:
                layers.set_input(mo, nm, v)
            o.update_tag()
            o2, m2 = twin(o, ref)
            same, why = [], []
            for f in (F12, FL, FL + 7):
                ok_, w_ = same_mesh(mesh_v(o, f, ('mx_', 'mxc_')), mesh_v(o2, f, ('mx_', 'mxc_')))
                same.append(ok_)
                why.append(w_)
            bpy.data.objects.remove(o2)
            rep[key] = (all(same), why)
        check('the v50 patches (Cube Wave, Twist Tunnel, Phase Rings and Tile Turn\'s Look) on this round\'s Cloner with '
              'its new inputs at their defaults: exactly round 22\'s, every point and attribute at three frames',
              all(v[0] for v in rep.values()), rep)
    except Exception:
        res['errors'].append(('r22', traceback.format_exc()))
        check('the Cloner against round 22', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ each new preset in turn
    tech = dict(surfaces_v43.TECH, **surfaces_v44.TECH)
    for tm in (surfaces_v45.TECH, surfaces_v46.TECH, surfaces_v47.TECH, surfaces_v48.TECH, surfaces_v49.TECH,
               surfaces_v50.TECH, surfaces_v51.TECH):
        tech.update(tm)
    for k, (look, kinds_want, _room) in TABLE.items():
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
            bd_ = bad_drivers(all_drivers(list(bpy.data.objects)))
            if nan or bd_:
                why.append(('nan/drivers', nan, bd_[:2]))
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
            got_t = sorted(t_[1].split(':')[0] for t_ in out if t_[0] == 'label' and t_[1] != 'Its Technique' and
                           not t_[1].startswith(('No effect in this preset', 'Changed nothing')))
            n_knobs = sum(1 for t_ in out if t_[0] == 'prop')
            if (n_items < 1 and not sc.mixxer_adj.picture) or got_t != want_t or (want_t and n_knobs < 1):
                why.append(('settings', n_items, got_t, want_t, n_knobs))
            ts_ = []
            for d in (2, 3, 4):
                t1 = time.time()
                sc.frame_set(FL + d)
                dg_ = bpy.context.evaluated_depsgraph_get()
                for o in objs:
                    o.evaluated_get(dg_)
                ts_.append(time.time() - t1)
            res['info'][k] = {'apply': round(ta, 2), 'colours': n_items, 'technique': got_t, 'knobs': n_knobs,
                              'frame_ms': round(1000.0 * float(np.median(ts_)), 1)}
            check('%s (%s): its layer in %s; no NaN, every driver simple; Preset Settings with %d colours%s (%.2f s; %.0f '
                  'ms a frame)' % (k, P[k][0], ', '.join(sorted(str(m) for m in mk_)), n_items,
                                   ' and Its Technique (%s: %d knobs)' % (', '.join(got_t), n_knobs) if got_t else '',
                                   ta, res['info'][k]['frame_ms']), not why, why[:3])
        except Exception:
            res['errors'].append((k, traceback.format_exc()))
            check('%s builds' % k, False, traceback.format_exc()[-400:])
        save()

    # ------------------------------------------------------------------ Spectrum Tube: every column round the tube
    try:
        defaults.apply('MD_SPECTRUMTUBE', sc)
        o, mo = mod_of('MX Cloner')
        NR, NA = int(layers.get_input(mo, 'Count')), int(layers.get_input(mo, 'Count 2'))
        sp_ = float(layers.get_input(mo, 'Spacing'))
        R0 = float(layers.get_input(mo, 'Inner Radius'))
        H0 = float(layers.get_input(mo, 'Height'))
        size = float(layers.get_input(mo, 'Size'))
        i_ = np.arange(NR * NA)
        bk, bj = np.floor(i_ / NA), np.mod(i_, NA)
        b_f = bj / NA
        u_ = 1.0 - np.abs(1.0 - 2.0 * frac(b_f + 0.25))
        rep, good = {}, True
        for f in (FL, FL + 3, start + int(later[2]) if len(later) > 2 else FL + 9):
            fr = float(f - start)
            beat_now = float(at_t(BEAT, fr))
            fly = float(layers.get_input(mo, 'Fly'))
            bs = np.mod(bk * sp_ - fly * beat_now * sp_, NR * sp_)
            iv, S_, bd, fd = cloner_state(mo, fr, bs)
            lv, D, theta, mid = cloner_drive(iv, S_, bd, fd, np.clip(u_, 0.0, 1.0))
            ang = b_f * TAU + theta + iv['Twist'] * bk
            co, at_ = mesh_v(o, f)
            cv = co.reshape(NR * NA, 8, 3)
            cen = cv.mean(axis=1)
            rr = np.hypot(cen[:, 0], cen[:, 2] - H0)
            d_got = 2.0 * (R0 + iv['Push'] * (D - iv['Base']) - rr)
            e_ang = ang_err(np.arctan2(cen[:, 2] - H0, cen[:, 0]), ang)
            e_y = np.abs(cen[:, 1] - bs)
            ok_d, nb_d = mostly(np.abs(d_got - np.maximum(D, 0.001)), 2e-3)
            ok_a, nb_a = mostly(e_ang, 1e-3)
            ok_y, nb_y = mostly(e_y, 1e-3)
            # (the columns' sides: Size across, round the tube)
            wid = np.linalg.norm(cv[:, 1] - cv[:, 0], axis=1)
            low, up = u_ < 0.2, u_ > 0.8
            rep[f] = (nb_d, nb_a, nb_y, round(float(D[low].mean()), 3), round(float(D[up].mean()), 3),
                      round(float(np.median(wid)), 4))
            good = good and ok_d and ok_a and ok_y
        res['info']['spectrumtube'] = rep
        check('Spectrum Tube: every one of its %d columns where the tube puts it - ring by ring along it as they fly, '
              'round it at its place - and standing in from the wall as long as its drive worked out here: its band by '
              'its place round the ring (the lows at the bottom, mirrored), at its moment a fifth of a beat a metre '
              'ahead down the tube (columns off in length, angle, depth; mean drive low and high, column width)'
              % (NR * NA), good, rep)
    except Exception:
        res['errors'].append(('spectrumtube', traceback.format_exc()))
        check('Spectrum Tube at work', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Spectrogram: every column by band and row
    try:
        defaults.apply('MD_SPECTROGRAM', sc)
        o, mo = mod_of('MX Cloner')
        nx, ny = int(layers.get_input(mo, 'Count')), int(layers.get_input(mo, 'Count 2'))
        sp_ = float(layers.get_input(mo, 'Spacing'))
        H0 = float(layers.get_input(mo, 'Height'))
        i_ = np.arange(nx * ny)
        gcol, grow = np.mod(i_, nx), np.floor(i_ / nx)
        gx = (gcol - (nx - 1) * 0.5) * sp_
        gy = (grow - (ny - 1) * 0.5) * sp_
        u_ = gcol / max(nx - 1, 1)
        rep, good = {}, True
        for f in (FL, FL + 3, start + int(later[2]) if len(later) > 2 else FL + 9):
            fr = float(f - start)
            iv, S_, bd, fd = cloner_state(mo, fr, grow * sp_)
            lv, D, theta, mid = cloner_drive(iv, S_, bd, fd, u_)
            co, at_ = mesh_v(o, f)
            cols = co.reshape(nx * ny, 8, 3)
            top = cols[:, :, 2].max(axis=1)
            cxy = cols[:, :, :2].mean(axis=1)
            err_h = np.abs(top - (H0 + np.maximum(D, 0.001)))
            e_xy = float(np.abs(cxy - np.stack([gx, gy], axis=1)).max())
            lvm = at_['mx_val'].reshape(nx * ny, 8)[:, 0]
            ok_h, nb_h = mostly(err_h, 2e-3)
            ok_l, nb_l = mostly(np.abs(lvm - lv), 2e-3)
            # (the front row now, each row behind a sixteenth before it at a beat a metre: rows' moments)
            rep[f] = (round(float(np.median(err_h)), 6), nb_h, round(e_xy, 6), nb_l,
                      round(float(D.reshape(ny, nx)[0, :8].mean()), 3), round(float(D.reshape(ny, nx)[0, -8:].mean()), 3))
            good = good and ok_h and ok_l and e_xy < 1e-4
        res['info']['spectrogram'] = rep
        check('Spectrogram: every one of its %d columns where the grid puts it and as tall as its band across (the lows '
              'on the left) at its row\'s moment - the front row now, each row behind a fifth of a beat earlier - at '
              'three frames (median height error, columns off, place error, levels off, the front row\'s lows and '
              'highs)' % (nx * ny), good, rep)
    except Exception:
        res['errors'].append(('spectrogram', traceback.format_exc()))
        check('Spectrogram at work', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Wave Dots: every dot round its orbit
    try:
        defaults.apply('MD_WAVEDOTS', sc)
        o, mo = mod_of('MX Cloner')
        nx, ny = int(layers.get_input(mo, 'Count')), int(layers.get_input(mo, 'Count 2'))
        sp_ = float(layers.get_input(mo, 'Spacing'))
        H0 = float(layers.get_input(mo, 'Height'))
        size = float(layers.get_input(mo, 'Size'))
        i_ = np.arange(nx * ny)
        gx = (np.mod(i_, nx) - (nx - 1) * 0.5) * sp_
        gy = (np.floor(i_ / nx) - (ny - 1) * 0.5) * sp_
        gd = np.hypot(gx, gy)
        gu = gd / max(0.5 * sp_ * math.hypot(nx - 1, ny - 1), 0.001)
        n_dot = 42
        rep, good = {}, True
        for f in (FL, FL + 4, start + int(later[1]) + 2 if len(later) > 1 else FL + 7):
            fr = float(f - start)
            iv, S_, bd, fd = cloner_state(mo, fr, gd)
            lv, D, theta, mid = cloner_drive(iv, S_, bd, fd, np.clip(gu, 0.0, 1.0))
            ro = iv['Orbit'] + iv['Orbit Drive'] * (D - iv['Base'])
            pa = bd * iv['Orbits a Beat'] * TAU
            want = np.stack([gx + ro * np.cos(pa), gy + ro * np.sin(pa), np.full_like(gx, H0)], axis=1)
            co, at_ = mesh_v(o, f)
            dv = co.reshape(nx * ny, n_dot, 3)
            cen = dv.mean(axis=1)
            rad = np.linalg.norm(dv - cen[:, None, :], axis=2).max(axis=1)
            ok_c, nb_c = mostly(np.abs(cen - want).max(axis=1), 1e-3)
            ok_r, nb_r = mostly(np.abs(rad - 0.5 * size * np.maximum(D, 0.001)), 5e-4)
            rep[f] = (nb_c, nb_r, round(float(ro.min()), 4), round(float(ro.max()), 4),
                      round(float(np.ptp(np.mod(pa, TAU))), 3))
            good = good and ok_c and ok_r and float(ro.max()) > iv['Orbit'] + 1e-3
        res['info']['wavedots'] = rep
        check('Wave Dots: every one of its %d dots round its own little circle as worked out here - half a turn a beat at '
              'its moment, a beat a metre later out from the middle, the circle wider by its drive above the rest - and '
              'as big as its drive (dots off in place, size; orbit radius range; phase spread)' % (nx * ny), good, rep)
    except Exception:
        res['errors'].append(('wavedots', traceback.format_exc()))
        check('Wave Dots at work', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Hex Twist: every hexagon at its depth, orbiting
    try:
        defaults.apply('MD_HEXTWIST', sc)
        o, mo = mod_of('MX Cloner')
        K = int(layers.get_input(mo, 'Count'))
        sides = int(layers.get_input(mo, 'Sides'))
        sp_ = float(layers.get_input(mo, 'Spacing'))
        H0 = float(layers.get_input(mo, 'Height'))
        k_ = np.arange(K, dtype=np.float64)
        sector = TAU / sides
        rep, good = {}, True
        for f in (FL, FL + 4, start + int(later[1]) + 2 if len(later) > 1 else FL + 7):
            fr = float(f - start)
            beat_now = float(at_t(BEAT, fr))
            fly = float(layers.get_input(mo, 'Fly'))
            s_ = np.mod(k_ * sp_ - fly * beat_now * sp_, K * sp_)
            iv, S_, bd, fd = cloner_state(mo, fr, s_)
            lv, D, theta, mid = cloner_drive(iv, S_, bd, fd, s_ / (K * sp_))
            pa = bd * iv['Orbits a Beat'] * TAU
            want = np.stack([iv['Orbit'] * np.cos(pa), s_, H0 + iv['Orbit'] * np.sin(pa)], axis=1)
            co, at_ = mesh_v(o, f)
            nv = len(co) // K
            fv = co.reshape(K, nv, 3)
            cen = fv.mean(axis=1)
            rel = fv - cen[:, None, :]
            far = np.argmax(np.hypot(rel[:, :, 0], rel[:, :, 2]), axis=1)
            got = np.mod(np.arctan2(rel[np.arange(K), far, 2], rel[np.arange(K), far, 0]), sector)
            ey = iv['Twist'] * k_ + theta
            want_a = np.mod(-ey, sector)
            dang = np.abs(np.mod(got - want_a + 0.5 * sector, sector) - 0.5 * sector)
            ok_c, nb_c = mostly(np.abs(cen - want).max(axis=1), 1e-3)
            ok_a, nb_a = mostly(dang, 2e-3)
            rep[f] = (nv, nb_c, nb_a, round(float(np.hypot(cen[:, 0], cen[:, 2] - H0).mean()), 4))
            good = good and ok_c and ok_a and nv == sides * 4
        res['info']['hextwist'] = rep
        check('Hex Twist: every one of its %d frames a hexagon (%d points: six corners round a square profile), at its '
              'depth as it flies, its middle round the orbit at its moment (a turn every two bars, a tenth of a beat a '
              'metre down the tunnel) and turned a sixth on the beat as it reaches it (points a frame, frames off in '
              'place, turn; mean orbit radius)' % (K, sides * 4), good, rep)
    except Exception:
        res['errors'].append(('hextwist', traceback.format_exc()))
        check('Hex Twist at work', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ the Screen's four new pictures
    try:
        rep, good = {}, True
        for k in ('MD_POLARTUNNEL', 'MD_METABALLS', 'MD_KALEIDOFRACTAL', 'MD_MATRIXRAIN'):
            defaults.apply(k, sc)
            o, mo = mod_of('MX Screen')
            m = layers.get_input(mo, 'Material')
            nt_ = m.node_tree
            bad_l = [lk for lk in nt_.links if not lk.is_valid]
            outn = [n for n in nt_.nodes if n.bl_idname == 'ShaderNodeOutputMaterial']
            kind = m.get('mx_kind')
            knobs_ = [nm for nm, _l in surfaces_v51.TECH[kind] if materials.knob(m, nm) is not None]
            attrs = sorted(set(n.attribute_name for n in nt_.nodes if n.bl_idname == 'ShaderNodeAttribute'))
            rep[k] = (kind, len(nt_.nodes), len(knobs_), attrs)
            good = good and not bad_l and len(outn) == 1 and len(knobs_) == len(surfaces_v51.TECH[kind]) and \
                set(attrs) <= {'mxs_xy', 'mxs_b', 'mxs_tk', 'mxs_bar', 'mxs_k', 'mxs_s', 'mxs_h', 'mxs_bass', 'mxs_e',
                               'mx_lvl', 'mx_glow', 'mx_val', 'mx_age'} and 'mxs_xy' in attrs
        check('the Screen\'s four new pictures: each its surface on MX Screen, every link valid, its Technique\'s knobs '
              'in it, reading only what the Screen carries (%s)' % '; '.join(
                  '%s %s: %d nodes' % (P[k_][0], v_[0], v_[1]) for k_, v_ in rep.items()), good, rep)
    except Exception:
        res['errors'].append(('screens', traceback.format_exc()))
        check('the Screen\'s pictures', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ the remixes: a favourite and its chain
    try:
        rep, good = {}, True
        for k, (base, chain) in REMIX.items():
            defaults.apply(k, sc)
            got = [it['type'] for it in fx.chain('master', 'visual') if not it.get('cc')]
            want = [e for e, _v in vfxpresets.PRESETS[chain][2]]
            lay_b = sorted(o.name for o in layers.layer_objects())
            rep[k] = (got, sc.get('mx_vfx_preset'), len(lay_b))
            good = good and got == want and len(lay_b) >= 1
        defaults.apply('MD_SPECTROGRAM', sc)
        left = [it['type'] for it in fx.chain('master', 'visual') if not it.get('cc')]
        check('the four remixes each put their favourite on with its chain of screen effects (%s); the next preset '
              'without one takes it off (%s left)' % ('; '.join('%s: %s' % (P[k][0], ', '.join(v[0])) for k, v in
                                                             rep.items()), left), good and not left, rep)
    except Exception:
        res['errors'].append(('remix', traceback.format_exc()))
        check('the remixes', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ the Color Corrections, round 5: codes and signals
    try:
        reg = all(k in vfx.VFX and k in vfx.BUILD and k in vfx.ORDER for k in NEWFX)
        cats = {}
        for k in vfx.ORDER:
            cats.setdefault(vfx.VFX[k]['cat'], []).append(k)
        bad_g, nodes_g = [], {}
        for k in NEWFX:
            try:
                nt = vfx.build_group('T51%s' % k, k)
                nodes_g[k] = len(nt.nodes)
                if any(not lk.is_valid for lk in nt.links) or not nt.nodes:
                    bad_g.append(k)
                bpy.data.node_groups.remove(nt)
            except Exception:
                bad_g.append((k, traceback.format_exc()[-200:]))
        check('the nine new Visual FX registered and each builds its compositor group, every link valid (%s); eight in '
              'a new Signals category, Packet Loss with the glitches' % nodes_g,
              reg and not bad_g and 'Signals' in vfx.CATS and cats.get('Signals') == list(NEWFX[:8]) and
              vfx.VFX['packet_loss']['cat'] == 'Glitch', bad_g, cats.get('Signals'))
        CCK = vfxpresets.CC_ORDER
        bad_p = [k for k in CCK if k not in vfxpresets.PRESETS or k in vfxpresets.ORDER or
                 not all(e in vfx.VFX for e, _v in vfxpresets.PRESETS[k][2]) or len(vfxpresets.PRESETS[k][1]) < 30]
        groups_cc = dict(vfxpresets.CC_GROUPS)
        used = sorted(set(e for k in CODES for e, _v in vfxpresets.PRESETS[k][2]))
        check('%d Color Corrections in ten kinds (%s): the %d codes and signals last in a new kind, every new effect used '
              '(%s); Colour E-Paper and Cracked Screen off the lists, their chains kept' % (
                  len(CCK), ', '.join('%s %d' % (t_, len(ks)) for t_, ks in vfxpresets.CC_GROUPS), len(CODES),
                  ', '.join(used)),
              len(CCK) == len(set(CCK)) == 93 and groups_cc.get('Codes & Signals') == list(CODES) and
              [t_ for t_, _ks in vfxpresets.CC_GROUPS][-1] == 'Codes & Signals' and len(vfxpresets.CC_GROUPS) == 10 and
              all(k in used for k in NEWFX) and not bad_p and all(k not in CCK and k in vfxpresets.PRESETS for k in
                                                                    DROPPED_CC) and
              len(groups_cc.get('Screens', [])) == 6 and len(groups_cc.get('Glitches', [])) == 7, bad_p[:3])
        vfxpresets.clear('master')
        vfxpresets.clear('master', cc=True)
        vfxpresets.apply('CLUB')
        vfxpresets.apply('CC_ASCII')
        ch1 = [(it['type'], it.get('cc', '')) for it in fx.chain('master', 'visual')]
        vfxpresets.apply('CC_SORTGLITCH')
        ch2 = [(it['type'], it.get('cc', '')) for it in fx.chain('master', 'visual')]
        vfxpresets.apply('SORT_SIDE')
        ch3 = [(it['type'], it.get('cc', '')) for it in fx.chain('master', 'visual')]
        vfxpresets.clear('master', cc=True)
        vfxpresets.clear('master')
        vfx.sync(sc)
        club = [e for e, _v in vfxpresets.PRESETS['CLUB'][2]]
        side = [e for e, _v in vfxpresets.PRESETS['SORT_SIDE'][2]]
        ek = [(e, 'CC_ASCII') for e, _v in vfxpresets.PRESETS['CC_ASCII'][2]]
        sg = [(e, 'CC_SORTGLITCH') for e, _v in vfxpresets.PRESETS['CC_SORTGLITCH'][2]]
        check('a new Color Correction sits last on the Stereo Out after its screen effects, another replaces it, a '
              'remix\'s chain replaces the screen effects and leaves it last',
              ch1 == [(e, '') for e in club] + ek and ch2 == [(e, '') for e in club] + sg and
              ch3 == [(e, '') for e in side] + sg and not fx.chain('master', 'visual'), ch1, ch3)
    except Exception:
        res['errors'].append(('cc', traceback.format_exc()))
        check('the Color Corrections', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ a frame of each renders lit
    if WHAT == 'all':
        lums, clip, secs_ = {}, {}, {}
        for k in list(TABLE) + list(REMIX):
            try:
                defaults.apply(k, sc)
                p = os.path.join(OUT, 'frame_%s.png' % k)
                secs_[k] = round(frame_png(sc, p, FL), 2)
                a = pixels(p)
                lums[k] = round(lum(a), 4)
                clip[k] = round(float((a.max(axis=2) > 0.995).mean()), 4)
            except Exception:
                res['errors'].append((k, traceback.format_exc()))
                lums[k] = -1.0
        defaults.apply('MD_CUBEWAVE', sc)
        vfxpresets.clear('master', cc=True)
        vfxpresets.clear('master')
        vfx.sync(sc)
        p0 = os.path.join(OUT, 'cc_NONE.png')
        frame_png(sc, p0, FL, pct=50)
        a0 = pixels(p0)
        # (each new effect at Amount 0: the picture exactly)
        zero = {}
        for k in NEWFX:
            try:
                key = 'T51_' + k
                vfxpresets.PRESETS[key] = ('t', 'd', [(k, {'base': 0.0, 'depth': 0.0})])
                vfxpresets.apply(key)
                p = os.path.join(OUT, 'zero_%s.png' % k)
                frame_png(sc, p, FL, pct=50)
                zero[k] = round(float(np.abs(pixels(p) - a0).max()), 5)
                vfxpresets.clear('master')
                vfx.sync(sc)
                del vfxpresets.PRESETS[key]
            except Exception:
                res['errors'].append((k, traceback.format_exc()))
                zero[k] = -1.0
        res['info']['amount0'] = zero
        check('each new Visual FX at Amount 0 leaves the picture exactly as it was (largest change %s)' % max(
              zero.values() or [0]), len(zero) == len(NEWFX) and all(0.0 <= v < 2e-3 for v in zero.values()), zero)
        ccd, ccbad = {}, []
        for k in CODES:
            try:
                vfxpresets.apply(k)
                p = os.path.join(OUT, 'cc_%s.png' % k)
                frame_png(sc, p, FL, pct=50)
                a = pixels(p)
                ccd[k] = round(float(np.abs(a - a0).mean()), 4)
                if not np.isfinite(a).all() or ccd[k] < 0.002 or lum(a) < 0.004:
                    ccbad.append((k, ccd[k], round(lum(a), 4)))
            except Exception:
                res['errors'].append((k, traceback.format_exc()))
                ccbad.append((k, 'error'))
        vfxpresets.clear('master', cc=True)
        vfx.sync(sc)
        res['info']['cc_render'] = ccd
        check('every new Color Correction renders on the Cube Wave frame and changes it (%.3f to %.3f mean change), '
              'none black or broken' % (min(ccd.values() or [0]), max(ccd.values() or [0])),
              len(ccd) == len(CODES) and not ccbad, ccbad)
        res['info']['render'] = {'lum': lums, 'clipped': clip, 'secs': secs_}
        dark = {k: v for k, v in lums.items() if v < 0.01}
        blown = {k: v for k, v in clip.items() if v > 0.2}
        check('a frame of each new preset renders lit, none blown out (mean %.3f to %.3f, %.1f %% clipped at most; %.1f '
              'to %.1f s at 20 %%)' % (
                  min(lums.values()), max(lums.values()), 100 * max(clip.values() or [0]), min(secs_.values() or [0]),
                  max(secs_.values() or [0])),
              len(lums) == len(TABLE) + len(REMIX) and not dark and not blown, dark, blown)
        save()

    # ------------------------------------------------------------------ saved with the tube on and opened again
    defaults.apply('MD_SPECTRUMTUBE', sc)
    o, _mo = mod_of('MX Cloner')
    n_before = mesh_at(o, FL)[3]
    fp = os.path.join(OUT, 'v51_saved.blend')
    bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True)
    bpy.ops.wm.open_mainfile(filepath=fp, load_ui=False)
    sc = bpy.context.scene
    o, mo = mod_of('MX Cloner')
    m = layers.get_input(mo, 'Material') if mo is not None else None
    n_after = mesh_at(o, FL)[3] if o is not None else -1
    check('saved with the Spectrum Tube on and opened again: in the Clone surface, the same %d faces of columns, the '
          'arrangement still the tube, its band round it' % n_before,
          sc.get('mx_preset') == 'MD_SPECTRUMTUBE' and m is not None and m.get('mx_kind') == 'CLONE' and
          n_after == n_before and n_before > 5000 and str(layers.get_input(mo, 'Arrangement')) == 'Tube' and
          str(layers.get_input(mo, 'Band By')) == 'Around', n_after)
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
save()
n_ok = sum(1 for v in res['checks'].values() if v)
log('DONE %d/%d errors %d' % (n_ok, len(res['checks']), len(res['errors'])))
