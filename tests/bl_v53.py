"""v53 (round 25): Modular 4 - Pulsar Ridges and Sonar Rings re-timed ("this one doesnt seem to be synced to
anything"), the Cloner v4 (Line Along: rows, columns or both, a wire mesh; Fly on the grid; Light Fade; Light Now),
MX Screen v2 (History: each point the song its share of History beats ago; Band From / Band To), six more pictures on
the Screen (a waterfall, a strip chart, a collider, a constellation, a terminal, an eye diagram), three wire patches,
three more remixes.

  the batch: the 43 Modular presets (the patches: v50's seven, v51's eight, v52's nine, the nine new ones; the remixes:
    v50's three, v51's four, v52's three, the three new ones), 486 in all; the nine Looks after v52's in the Modular
    section with their kinds, icons and cameras; no key of this round used before; the six new surfaces, no knob a
    colour in one surface and a number in another; the terminal's 3 x 5 font
  the groups: MX Cloner version 4 builds, every link valid, its menus with their choices (Line Along: Rows, Columns,
    Both), the new inputs at round 24's by default - and so round 24's Cloner exactly, point for point (tests/ref), on
    the nine older patches and on Pulsar Ridges and Sonar Rings at their v52 settings; MX Screen version 2, at its
    defaults round 24's exactly on three of the older pictures
  each new preset applies: its surfaces, no NaN, every driver simple, Preset Settings and Its Technique
  the Screen's History against numpy: the Waterfall's (Down) and the Strip Chart's (Across) moments and the song then
  the wire mesh against numpy: Wire Terrain's every point (its row flown to where it is now, its moment the beat it
    reaches the front), the lines along its rows and down its columns, its fill, and Line Along Columns alone; Wire
    Tunnel's rings and the lines along it, Polar Web's rings and spokes; the re-timed Pulsar Ridges' and Sonar Rings'
    lines; the light of all five (Light Now, Light Fade, the flown rows' ends, the tube's ends) point by point
  the beat: the five Line patches' light, from their geometry as the camera sees it, following the kick and the beat
    like the ones kept (Pulsar Ridges and Sonar Rings measured at v52's settings too)
  the Screen's six new pictures read only what the Screen carries; the remixes put on their favourite with its chain;
    the remixes' three chains registered; the Color Corrections as they were (93 in ten kinds)
  a frame of each renders lit, none blown out; saved with Wire Terrain on and opened again

Blender -b --factory-startup --python bl_v53.py -- <src> <analysis_dir> <out_dir> [all|norender]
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
N_PRESETS = 498                 # (v52's 474, the nine new patches and the three new remixes; v54: twelve more)
GROUP = 'Modular'
TAU = 2.0 * math.pi
HALF_PI = 0.5 * math.pi
MD50 = ['MD_CUBEWAVE', 'MD_TWISTTUNNEL', 'MD_PHASERINGS', 'MD_PLASMALINES', 'MD_MOIRE', 'MD_VIDEOSYNTH',
        'MD_RASTERBARS']
MD51 = ['MD_SPECTRUMTUBE', 'MD_SPECTROGRAM', 'MD_WAVEDOTS', 'MD_HEXTWIST', 'MD_POLARTUNNEL', 'MD_METABALLS',
        'MD_KALEIDOFRACTAL', 'MD_MATRIXRAIN']
MD52 = ['MD_RADARSWEEP', 'MD_LISSAJOUS', 'MD_CIRCUITTRACES', 'MD_HEXHUD', 'MD_DATAWALL', 'MD_WARPGRID',
        'MD_PULSARRIDGES', 'MD_LINETUNNEL', 'MD_SONARRINGS']
REMIX50 = ['MD_MOSHCORNERS', 'MD_SORTEDCORONA', 'MD_EINKHARMONO']
REMIX51 = ['MD_SORTEDSTORM', 'MD_SORTEDTWIST', 'MD_MOSHCANYON', 'MD_CRUSHEDWISP']
REMIX52 = ['MD_ROLLINGHUD', 'MD_RISINGCORE', 'MD_MOSHEDWAVE']
LOOKS50 = ['CUBE_WAVE', 'TWIST_TUNNEL', 'PHASE_RINGS', 'PLASMA_LINES', 'MOIRE', 'VIDEO_SYNTH', 'RASTER_BARS']
LOOKS51 = ['SPECTRUM_TUBE', 'SPECTROGRAM', 'WAVE_DOTS', 'HEX_TWIST', 'POLAR_TUNNEL', 'METABALL_LINES',
           'KALEIDO_FRACTAL', 'MATRIX_RAIN']
LOOKS52 = ['RADAR_SWEEP', 'LISSAJOUS_SCOPE', 'CIRCUIT_TRACES', 'HEX_HUD', 'DATA_WALL', 'WARP_GRID', 'PULSAR_RIDGES',
           'LINE_TUNNEL', 'SONAR_RINGS']
# each new patch: its Look, its layers' surfaces, its room
TABLE = {
    'MD_WATERFALL': ('SIGNAL_WATERFALL', ['WATERFALL'], 'SM_BLACKBOX'),
    'MD_STRIPCHART': ('STRIP_CHART', ['STRIPCHART'], 'SM_BLACKBOX'),
    'MD_COLLIDER': ('COLLIDER', ['COLLIDER'], 'SM_BLACKBOX'),
    'MD_CONSTELLATION': ('CONSTELLATION', ['CONSTELL'], 'SM_BLACKBOX'),
    'MD_TERMINAL': ('TERMINAL', ['TERMINAL'], 'SM_BLACKBOX'),
    'MD_EYEDIAGRAM': ('EYE_DIAGRAM', ['EYEDIAGRAM'], 'SM_BLACKBOX'),
    'MD_WIRETERRAIN': ('WIRE_TERRAIN', ['CLONE'], 'SM_BLACKBOX'),
    'MD_WIRETUNNEL': ('WIRE_TUNNEL', ['CLONE'], 'SM_BLACKBOX'),
    'MD_POLARWEB': ('POLAR_WEB', ['CLONE'], 'SM_BLACKBOX'),
}
# each new remix: the favourite it is, the screen-effects chain it adds
REMIX = {'MD_HOLOTUNNEL': ('MD_LINETUNNEL', 'HOLO_SNARE'),
         'MD_SORTEDTRACES': ('MD_CIRCUITTRACES', 'SORT_DRIP'),
         'MD_STATICPANELS': ('DK_GLITCH', 'RF_SNARE')}
SURFACES = ('WATERFALL', 'STRIPCHART', 'COLLIDER', 'CONSTELL', 'TERMINAL', 'EYEDIAGRAM')
# (the Cloner's new inputs and their defaults: round 24's Cloner exactly; the Screen's: round 24's Screen exactly)
NEW_IN = (('Line Along', 'Rows'), ('Light Fade', 0.0), ('Light Now', 0.0), ('Delay Offset', 0.0), ('Fly', 0.0),
          ('Shape', 'Column'))
SCREEN_IN = (('History', 0.0), ('History By', 'Down'), ('Now At', 1.0), ('History Span', 1.0), ('Band From', 0.0),
             ('Band To', 1.0))
# (Pulsar Ridges and Sonar Rings as v52 set them - with the inputs v53 added at their defaults, round 24's Cloner)
V52_SET = {'MD_PULSARRIDGES': {'Delay': 2.78, 'Light': 0.3, 'Rest Light': 0.45, 'Kick Light': 0.3, 'Beat Flash': 0.15},
           'MD_SONARRINGS': {'Delay': 0.84, 'Light': 0.9, 'Rest Light': 0.2, 'Kick Light': 0.5, 'Beat Flash': 0.5}}
V52_RESET = ('Light Now', 'Light Fade', 'Flash Decay', 'Ripple')
# (the Screen's values for its pictures: v50's, and v53's History)
SCREEN_ATTRS = {'mxs_xy', 'mxs_b', 'mxs_tk', 'mxs_bar', 'mxs_k', 'mxs_s', 'mxs_h', 'mxs_bass', 'mxs_e', 'mx_lvl',
                'mx_glow', 'mx_val', 'mx_age'}
HIST_ATTRS = {'mxs_bh', 'mxs_kh', 'mxs_sh', 'mxs_hh', 'mxs_bah', 'mxs_eh', 'mxs_vh', 'mxs_lh', 'mxs_v'}
SYNC_N = 240                    # (frames from the song's start for the beat measure: ten seconds)
SYNC_MIN = (0.5, 0.25)          # (the light's correlation with the kick, its share of power on the beat: like the kept)


def log(*a):
    print('MXV53', *a, flush=True)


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


def build_ref(name, builder, tag='R24'):
    """An older round's group built beside the current one (as '<name> R24'), the current left as it was."""
    cur = bpy.data.node_groups.get(name)
    if cur is not None:
        cur.name = name + ' CUR'
    t = builder()
    t.name = name + ' ' + tag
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


def same_common(a, b):
    """Two mesh_v results the same, bit for bit, in every point and every point attribute both have: (same, why, the
    attributes only the first has)."""
    (ca, aa), (cb, ab) = a, b
    extra = sorted(set(aa) - set(ab))
    if ca.shape != cb.shape:
        return False, ('shape', ca.shape, cb.shape), extra
    if not np.array_equal(ca, cb):
        return False, ('points', float(np.abs(ca - cb).max())), extra
    for k in sorted(set(aa) & set(ab)):
        if aa[k].shape != ab[k].shape or not np.array_equal(aa[k], ab[k]):
            return False, ('attr', k), extra
    return not (set(ab) - set(aa)), None, extra


def line_net(o, f):
    """The Line at frame f: the middle of each ring of six (a curve point's profile) in the mesh's order, the light and
    the hit it carries (mx_lvl, mx_hit), the pairs of rings the mesh's edges join (each pair once), and the fill's
    points."""
    sc_ = bpy.context.scene
    sc_.frame_set(f)
    o.update_tag()
    dg = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(dg)
    me = e.to_mesh()
    nv = len(me.vertices)
    co = np.empty(nv * 3, np.float32)
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3).astype(np.float64)
    vals = {}
    for an in ('mxc_s', 'mx_lvl', 'mx_hit'):
        a = me.attributes.get(an)
        v = np.zeros(nv, np.float32)
        if a is not None and a.domain == 'POINT':
            a.data.foreach_get('value', v)
        vals[an] = v.astype(np.float64)
    ed = np.empty(len(me.edges) * 2, np.int32)
    me.edges.foreach_get('vertices', ed)
    e.to_mesh_clear()
    ed = ed.reshape(-1, 2)
    li = np.nonzero(np.abs(vals['mxc_s'] - 6.0) < 0.5)[0]
    ring = np.full(nv, -1, np.int64)
    ring[li] = np.arange(len(li)) // 6
    cen = co[li].reshape(-1, 6, 3).mean(axis=1)
    lv = vals['mx_lvl'][li].reshape(-1, 6)[:, 0]
    ht = vals['mx_hit'][li].reshape(-1, 6)[:, 0]
    ra, rb = ring[ed[:, 0]], ring[ed[:, 1]]
    m = (ra >= 0) & (rb >= 0) & (ra != rb)
    pairs = np.unique(np.sort(np.stack([ra[m], rb[m]], axis=1), axis=1), axis=0) if m.any() else \
        np.zeros((0, 2), np.int64)
    fill = co[np.abs(vals['mxc_s'] - 7.0) < 0.5]
    return cen, lv, ht, pairs, fill


def wrap_pi(a):
    return (np.asarray(a, np.float64) + math.pi) % TAU - math.pi


def link_kinds(pairs, ka, ja, n_j, cyclic):
    """The mesh's links between rings sorted by the places they join (ka: the ring or row of each, ja: its place along
    it): 'along' - the same ring, neighbours along it (round it, closed, when cyclic); 'across' - the same place, the
    next ring; anything else."""
    a, b = pairs[:, 0], pairs[:, 1]
    same_k, same_j = ka[a] == ka[b], ja[a] == ja[b]
    dj = np.abs(ja[a] - ja[b])
    along = same_k & ((dj == 1) | (cyclic & (dj == n_j - 1) & (n_j > 2)))
    across = same_j & (np.abs(ka[a] - ka[b]) == 1)
    return int(along.sum()), int(across.sum()), int((~along & ~across).sum())


try:
    import mixxer
    mixxer.register()
    from mixxer import adjust, bake, defaults, fx, glyphs, kinds, vfx, vfxpresets
    from mixxer.viz import groups, layers, materials, surfaces, surfaces_v43, surfaces_v44, surfaces_v45
    from mixxer.viz import surfaces_v46, surfaces_v47, surfaces_v48, surfaces_v49, surfaces_v50, surfaces_v51
    from mixxer.viz import surfaces_v52, surfaces_v53
    from mixxer.viz import groups_v50, looks_v50, looks_v51, looks_v52, looks_v53  # noqa: F401
    from mixxer.viz import scene as stage
    P = defaults.PRESETS
    icons = set(bpy.types.UILayout.bl_rna.functions['label'].parameters['icon'].enum_items.keys())

    # ================================================================== the batch
    # (v54: the round-26 presets after these - the check holds for v53's own, the later rounds' filtered out)
    OWN = set(MD50 + MD51 + MD52 + list(TABLE) + REMIX50 + REMIX51 + REMIX52 + list(REMIX))
    md_all = [k for k in defaults.ORDER if P[k][1] == GROUP]
    md = [k for k in md_all if k in OWN]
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
    check('%d Modular presets in their group, last - the patches (v50\'s seven, v51\'s eight, v52\'s nine, then the '
          'nine new ones), then the remixes (v50\'s three, v51\'s four, v52\'s three, the three new ones); %d presets '
          'in all; each patch of its Look\'s kind and lit by its room, each remix its favourite with a screen-effects '
          'chain' % (len(md), len(P)),
          md == MD50 + MD51 + MD52 + list(TABLE) + REMIX50 + REMIX51 + REMIX52 + list(REMIX) and
          len(P) == N_PRESETS and defaults.ARTISTS[-1] == GROUP and [g for g, _k in defaults.GROUPS][-1] == GROUP and
          dict(defaults.GROUPS)[GROUP] == md_all and not bad, bad[:3], md)
    lg = dict(layers.LOOK_GROUPS)
    looks = [TABLE[k][0] for k in TABLE]
    check('the nine Looks after v52\'s in the Modular section, last, each with its icon, kind and camera band; the six '
          'screens straight on, the terrain from the front',
          looks_v53.NEW == looks and lg.get(GROUP)[:len(LOOKS50 + LOOKS51 + LOOKS52 + looks)] == LOOKS50 + LOOKS51 +
          LOOKS52 + looks and
          [t for t, _k in layers.LOOK_GROUPS][-1] == GROUP and
          all(k in layers.LOOKS and layers.LOOKS[k][2] in icons and k in layers.CAM_BAND and k in kinds.LOOK_KIND
              for k in looks) and all(layers.CAM_FRONT.get(k) == 8 for k in looks[:6]) and
          layers.CAM_FRONT.get('WIRE_TERRAIN') == 6,
          [k for k in looks if k not in layers.LOOKS], lg.get(GROUP))
    import glob as glob_
    import re as re_
    VIZ = os.path.join(SRC, 'mixxer', 'viz')
    older = '\n'.join(open(f_).read() for f_ in glob_.glob(os.path.join(VIZ, '*.py'))
                      if not f_.endswith(('looks_v53.py', 'surfaces_v53.py')))
    used_l = [k for k in looks if "@look('%s'" % k in older]
    # (a surface kind is taken where an older _REG holds (kind, builder, ...) or BUILDERS['kind'] is set)
    used_s = [k for k in SURFACES if re_.search(r"\(\s*'%s'\s*,\s*[a-z_][a-z0-9_]*\s*," % k, older) or
              "BUILDERS['%s']" % k in older]
    dl_ = open(os.path.join(SRC, 'mixxer', 'defaults_list.py')).read()
    used_p = [k for k in list(TABLE) + list(REMIX) if dl_.count("preset('%s'" % k) + dl_.count("_remix('%s'" % k) != 1]
    vp_ = open(os.path.join(SRC, 'mixxer', 'vfxpresets.py')).read()
    chains = [c for _b, c in REMIX.values()]
    used_c = [c for c in chains if vp_.count("'%s': (" % c) != 1]
    labs = [v[0] for v in P.values()]
    llabs = [v[0] for v in layers.LOOKS.values()]
    dup = [P[k][0] for k in list(TABLE) + list(REMIX) if labs.count(P[k][0]) > 1] + \
        [layers.LOOKS[k][0] for k in looks if llabs.count(layers.LOOKS[k][0]) > 1]
    # (the v53 builders are surfaces_v53's own; every older kind v52 and v51 registered still theirs; the Looks the
    # same - their functions from their own files)
    own = all(layers.LOOKS[k][3].__module__.endswith('looks_v53') for k in looks) and \
        all(surfaces.BUILDERS[k] is fn_ for k, fn_, _l, _d in surfaces_v53._REG)
    taken = [k for k, v in layers.LOOKS.items() if k not in looks and v[3].__module__.endswith('looks_v53')] + \
        [k for k, fn_, _l, _d in surfaces_v52._REG + surfaces_v51._REG if surfaces.BUILDERS.get(k) is not fn_]
    check('no key of this round used before: its Looks (%d), surfaces (%d), presets (%d) and chains (%d) new, their '
          'names not another\'s, no older Look or surface taken over (v52\'s lesson); %d surfaces in all' % (
              len(looks), len(SURFACES), len(TABLE) + len(REMIX), len(chains), len(surfaces.BUILDERS)),
          not used_l and not used_s and not used_p and not used_c and not dup and own and not taken and
          surfaces.BUILDERS['CIRCUIT'].__module__.endswith('surfaces_v28b'), used_l, used_s, used_p, used_c, dup, taken,
          own)
    ids = [k for k, _l, _d in kinds.KINDS]
    pk = {k: kinds.preset_kind(k) for k in P}
    check('every preset (%d) is of a kind; the kinds\' groups hold them all once' % len(pk),
          all(v in ids for v in pk.values()) and sum(len(ks_) for _l, ks_ in kinds.preset_groups()) == len(P))
    names_c = tuple(adjust.COLOR_KNOBS) + tuple(n for n in surfaces.EXTRA_COLORS if n[0] not in dict(adjust.COLOR_KNOBS))
    names_v = [n for n, _l in surfaces.EXTRA_VALUES]
    clash, built, failed, line_fill = [], 0, [], None
    for kind in list(surfaces.BUILDERS):
        try:
            m = surfaces.make(kind, 'T53 ' + kind)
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
            cmp_ = [n.inputs[1].default_value for n in m.node_tree.nodes if n.bl_idname == 'ShaderNodeMath' and
                    n.operation == 'COMPARE' and not n.inputs[1].is_linked]
            line_fill = (6.0 in cmp_, 7.0 in cmp_)
        bpy.data.materials.remove(m)
    check('the six new surfaces registered (%s), with labels and their knobs for Its Technique; the Clone surface '
          'lighting the Line (6) and leaving its fill (7) dark (%s); all %d surfaces build, no knob a colour in one '
          'and a number in another' % (', '.join(SURFACES), line_fill, built),
          all(k in surfaces.BUILDERS and k in surfaces.LABEL for k in SURFACES) and
          sorted(surfaces_v53.TECH) == sorted(SURFACES) and sorted(surfaces_v53.DRAW) == sorted(SURFACES) and
          line_fill == (True, True) and not clash and not failed, clash[:4], failed[:3])
    dec = []
    for gl_, cd_ in zip(glyphs.TERM, glyphs.TERM_CODES):
        rows_ = [''.join('#' if (cd_ >> (r * 3 + c)) & 1 else '.' for c in range(3)) for r in range(5)]
        dec.append(tuple(rows_) == tuple(gl_))
    check('the terminal\'s 3 x 5 font: %d glyphs - the ten digits (their codes as before), the letters and signs it '
          'types - all different, every code decoding to its glyph, the S not the 5' % len(glyphs.TERM),
          all(dec) and len(set(glyphs.TERM_CODES)) == len(glyphs.TERM_CODES) == 40 and
          glyphs.TERM_CODES[:10] == glyphs.DIGIT_CODES and tuple(surfaces_v53.TERM) == tuple(glyphs.TERM_CODES) and
          sorted(surfaces_v53.TCODE.values()) == sorted(glyphs.TERM_CODES) and
          surfaces_v53.TCODE['S'] != surfaces_v53.TCODE['5'] and len(glyphs.RAIN_CODES) == 16)
    save()

    # ================================================================== the groups
    def menus_of(t):
        items = {}
        for n in t.nodes:
            if n.bl_idname == 'GeometryNodeMenuSwitch':
                nm_ = [lk.from_socket.name for lk in t.links if lk.to_node == n and lk.to_socket.name == 'Menu']
                items[nm_[0] if nm_ else n.name] = [it.name for it in n.enum_items]
        return items

    def same_default(dflt, want):
        return all(str(dflt[n]) == str(v) if isinstance(v, str) else abs(float(dflt[n]) - v) < 1e-9 for n, v in want)
    try:
        t0 = time.time()
        t = groups.ensure('MX Cloner', force=True)
        res['timing']['build MX Cloner'] = round(time.time() - t0, 2)
        bl_ = [(lk.from_node.name, lk.to_node.name) for lk in t.links if not lk.is_valid]
        nomenu = [n.name for n in t.nodes if n.bl_idname == 'GeometryNodeMenuSwitch' and not len(n.enum_items)]
        sim = [n.name for n in t.nodes if n.bl_idname in ('GeometryNodeSimulationInput', 'GeometryNodeSimulationOutput')]
        v_ = getattr(groups.BUILDERS.get('MX Cloner'), 'version', None)
        items = menus_of(t)
        dflt = {n: iface_default(t, n) for n, _v in NEW_IN}
        check('MX Cloner: builds (%d nodes, %.1f s), every link valid, every menu with its choices (%s), nothing '
              'simulated; version %s; its new inputs at round 24\'s by default (%s)' % (
                  len(t.nodes), res['timing']['build MX Cloner'], '; '.join('%s: %s' % (k_, ', '.join(v__)) for
                                                                            k_, v__ in items.items()), v_,
                  ', '.join('%s %s' % kv for kv in dflt.items())),
              not bl_ and not nomenu and not sim and v_ == 4 and t.get('mx_version') == 4 and
              items.get('Arrangement') == ['Grid', 'Rings', 'Tunnel', 'Tube'] and
              items.get('Shape') == ['Column', 'Tile', 'Dot', 'Frame', 'Bar', 'Line'] and
              items.get('Band By') == ['Distance', 'Across', 'Around', 'Middle Out'] and
              items.get('Delay By') == ['Distance', 'Depth'] and
              items.get('Line Along') == ['Rows', 'Columns', 'Both'] and same_default(dflt, NEW_IN),
              bl_[:3], nomenu[:3], items, dflt)
        t0 = time.time()
        ts_ = groups.ensure('MX Screen', force=True)
        res['timing']['build MX Screen'] = round(time.time() - t0, 2)
        bl_s = [(lk.from_node.name, lk.to_node.name) for lk in ts_.links if not lk.is_valid]
        items_s = menus_of(ts_)
        dflt_s = {n: iface_default(ts_, n) for n, _v in SCREEN_IN}
        check('MX Screen: builds (%d nodes, %.1f s), every link valid; version 2 (v54: 3); its menus (%s); its new inputs at '
              'round 24\'s by default (%s)' % (
                  len(ts_.nodes), res['timing']['build MX Screen'], '; '.join('%s: %s' % (k_, ', '.join(v__)) for
                                                                              k_, v__ in items_s.items()),
                  ', '.join('%s %s' % kv for kv in dflt_s.items())),
              not bl_s and ts_.get('mx_version') in (2, 3) and
              getattr(groups.BUILDERS.get('MX Screen'), 'version', None) == ts_.get('mx_version') and
              (items_s.get('History By') or [])[:2] == ['Down', 'Across'] and same_default(dflt_s, SCREEN_IN), bl_s[:3],
              items_s,
              dflt_s)
    except Exception:
        res['errors'].append(('groups', traceback.format_exc()))
        check('MX Cloner and MX Screen build', False, traceback.format_exc()[-300:])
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
    K64 = {n: v.astype(np.float64) for n, v in CH.items()}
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
    BEAT, BAR = K64['ch_beat'], K64['ch_bar']
    beat_frames = np.nonzero(np.floor(BEAT[1:]) > np.floor(BEAT[:-1]))[0] + 1      # (the frames a beat starts on)
    later = beat_frames[beat_frames > (FL - start)]
    FB = start + int(later[2]) if len(later) > 2 else FL + 9                      # (a frame a beat starts on)
    FRAMES = (FL, FL + 3, FB)
    save()

    def src_of(mo_, dflt_):
        m_ = layers.get_input(mo_, 'Source')
        nm_ = SRC_SPEC.get(str(m_), dflt_)
        if nm_ not in SPEC:
            SPEC[nm_] = spec(nm_)
        return SPEC[nm_], str(m_)

    def mostly(err, tol, share=0.004):
        """Nearly every point within tol: a clone whose moment falls right on a frame or a 16th can read the frame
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
                             'Orbits a Beat', 'Orbit Drive', 'Twist', 'Fly', 'Taper', 'Delay Offset'))
        S_, _n = src_of(mo_, 'spec_mix')
        beat_now = float(at_t(BEAT, fr))
        rate = float(rate_np(BEAT, fr))
        back = iv['Delay'] * d_ + copy_ * iv['Trail Step'] + iv['Delay Offset']
        bd = beat_now - back
        fd = fr - back / rate
        return iv, S_, bd, fd

    def lv_np(S_, iv, fq, bq, band):
        """The band's level at song frames fq (the beats then bq), snapped to the 16th by Snap."""
        e16 = snap_np(frac(np.asarray(bq, np.float64) * 4.0) / 0.6, 1.0)
        l1 = level_np(S_, sixteenth_np(BEAT, fq, 1.0), band, iv)
        lv16 = l1 + e16 * (level_np(S_, sixteenth_np(BEAT, fq), band, iv) - l1)
        l0 = level_np(S_, fq, band, iv)
        return l0 + iv['Snap'] * (lv16 - l0)

    def cloner_drive(iv, S_, bd, fd, u_, ux_=None):
        band = iv['Low Band'] + (iv['High Band'] - iv['Low Band']) * u_
        lv = lv_np(S_, iv, fd, bd, band)
        bass = np.clip(at_t(K64['ch_bass'], fd), 0.0, 1.5)
        wave = np.cos(bd * iv['Waves a Beat'] * TAU) * (1.0 + iv['Wave Bass'] * (bass - 1.0))
        kk = np.maximum(at_t(K64['ch_kick'], fd), 0.0)
        sn = np.maximum(at_t(K64['ch_snare'], fd), 0.0)
        D = iv['Base'] + iv['Spectrum'] * lv + iv['Wave'] * wave + iv['Ripple'] * kk + iv['Snare Ripple'] * sn
        if ux_ is not None:                                  # (v52: Taper)
            D = D * (1.0 - iv['Taper'] * (1.0 - 2.0 * ux_) ** 2)
        tb = bd * iv['Turns a Beat']
        prog = snap_np(frac(tb) / max(iv['Turn Ease'], 0.01), iv['Turn Snap'])
        theta = np.mod(iv['Turn'] * np.floor(tb), TAU) + iv['Turn'] * prog
        mid = np.sin(prog * math.pi) * (iv['Turn'] != 0.0)
        return lv, D, theta, mid

    def cloner_light(mo_, fr, d_, u_, fade_u, ge=1.0, endf=1.0):
        """v53: the Cloner's light (mx_lvl) and hit (mx_hit) for clones at delay distance d_ and band place u_ (numpy),
        at song frame fr - rest + band + kick + the beat's flash at the clone's moment, the song now mixed in by Light
        Now; Light Fade toward the far end (fade_u), the flown grid's ends (ge), the tube's ends (endf)."""
        iv = inputs_of(mo_, ('Delay', 'Low Band', 'High Band', 'Curve', 'Gain', 'Snap', 'Rest Light', 'Light',
                             'Kick Light', 'Beat Flash', 'Flash Decay', 'Light Now', 'Light Fade', 'Delay Offset'))
        S_, _n = src_of(mo_, 'spec_mix')
        beat_now = float(at_t(BEAT, fr))
        rate = float(rate_np(BEAT, fr))
        back = iv['Delay'] * np.asarray(d_, np.float64) + iv['Delay Offset']
        bd = beat_now - back
        fd = fr - back / rate
        band = iv['Low Band'] + (iv['High Band'] - iv['Low Band']) * np.asarray(u_, np.float64)

        def flash_at(bq, barq):
            downb = (frac(np.asarray(barq, np.float64)) < 0.249).astype(np.float64)
            return iv['Beat Flash'] * np.exp(-frac(np.asarray(bq, np.float64)) * iv['Flash Decay']) * \
                (1.0 + 0.8 * downb)
        lv_m = lv_np(S_, iv, fd, bd, band)
        lv_n = lv_np(S_, iv, fr, beat_now, band)
        k_m = np.maximum(at_t(K64['ch_kick'], fd), 0.0)
        k_n = max(float(at_t(K64['ch_kick'], fr)), 0.0)
        fl_m = flash_at(bd, at_t(BAR, fd))
        fl_n = flash_at(beat_now, at_t(BAR, fr))
        ln = iv['Light Now']
        lv_l = lv_m + ln * (lv_n - lv_m)
        k_l = k_m + ln * (k_n - k_m)
        fl_l = fl_m + ln * (fl_n - fl_m)
        lfade = (1.0 - iv['Light Fade'] * np.asarray(fade_u, np.float64)) * ge
        lvl = (iv['Rest Light'] + iv['Light'] * lv_l + iv['Kick Light'] * k_l + fl_l) * lfade * endf
        hit = (fl_l + k_l * iv['Kick Light']) * endf * lfade
        return lvl, hit

    def flat(mo_):
        """The drive off (Spectrum, Wave, Ripple, Snare Ripple 0): every clone at its own place, the Line just Base
        off it - so where each point is tells which clone it is. The mesh's order is the drive's own (its curves go
        by place, not by drive), so the points can be read back by index with the drive on. Returns how to undo it."""
        was = {n: float(layers.get_input(mo_, n)) for n in ('Spectrum', 'Wave', 'Ripple', 'Snare Ripple')}
        for n in was:
            layers.set_input(mo_, n, 0.0)
        return was

    def unflat(mo_, was):
        for n, v in was.items():
            layers.set_input(mo_, n, v)

    def seen_light(objs, f0, n):
        """The light the layers' points carry (mx_lvl + mx_hit / 2, the Clone surface's line strength) each frame from
        f0 for n frames, summed over what the camera sees, weighted by 1 / depth^2 (as tools' cloner_sync.py)."""
        cam = sc.camera
        rx, ry = sc.render.resolution_x, sc.render.resolution_y
        L = np.zeros(n)
        for i in range(n):
            sc.frame_set(f0 + i)
            dg = bpy.context.evaluated_depsgraph_get()
            P_ = np.array(cam.calc_matrix_camera(dg, x=rx, y=ry)) @ np.array(cam.matrix_world.inverted())
            tot = 0.0
            for o_ in objs:
                ev = o_.evaluated_get(dg)
                me = ev.to_mesh()
                nv = len(me.vertices)
                if nv:
                    co = np.empty(nv * 3, np.float32)
                    me.vertices.foreach_get('co', co)
                    co = co.reshape(-1, 3).astype(np.float64)
                    W = np.array(o_.matrix_world)
                    h = np.c_[co @ W[:3, :3].T + W[:3, 3], np.ones(nv)] @ P_.T
                    w = h[:, 3]
                    ok = w > 1e-4
                    x = np.where(ok, h[:, 0] / np.where(ok, w, 1.0), 9.0)
                    y = np.where(ok, h[:, 1] / np.where(ok, w, 1.0), 9.0)
                    vis = ok & (np.abs(x) < 1.0) & (np.abs(y) < 1.0)
                    st = np.zeros(nv)
                    for an, wt in (('mx_lvl', 1.0), ('mx_hit', 0.5)):
                        a = me.attributes.get(an)
                        if a is not None and a.domain == 'POINT':
                            tmp = np.empty(nv, np.float32)
                            a.data.foreach_get('value', tmp)
                            st = st + wt * tmp.astype(np.float64)
                    tot += float((st * vis / np.maximum(w, 0.05) ** 2).sum())
                ev.to_mesh_clear()
            L[i] = tot
        return L

    def beat_of(L, i0_):
        """The light's best correlation with the kick (within 3 frames) and its share of power on the beat (and at
        double and half), as sync_measure.py takes them from a clip."""
        n = len(L)
        kk = K64['ch_kick'][i0_:i0_ + n]

        def corr(a, b):
            a = a - a.mean()
            b = b - b.mean()
            d = math.sqrt((a * a).sum() * (b * b).sum())
            return float((a * b).sum() / d) if d > 0 else 0.0
        lag = max((corr(L[g:], kk[:n - g]) if g >= 0 else corr(L[:g], kk[-g:]), g) for g in range(-3, 4))
        bt = BEAT[i0_:i0_ + n]
        bpm = 60.0 * (bt[-1] - bt[0]) / ((n - 1) / float(fps))
        f = np.fft.rfftfreq(n, 1.0 / fps)
        S = np.abs(np.fft.rfft(L - L.mean())) ** 2
        b = bpm / 60.0

        def band(c):
            return S[(f > c * 0.97) & (f < c * 1.03)].sum()
        share = (band(b) + band(2.0 * b) + band(b / 2.0)) / max(S[f > 0.3].sum(), 1e-12)
        return round(lag[0], 3), round(float(share), 3)

    # ------------------------------------------------------------------ round 24's Cloner and Screen, point for point
    try:
        R24 = ref_module('groups_v50_r24.py')
        refc = build_ref('MX Cloner', R24.build_cloner)
        refs = build_ref('MX Screen', R24.build_screen)
        check('round 24\'s Cloner and Screen built from its own file beside this round\'s (versions 3 and 1, not in '
              'use)', refc.get('mx_version') == 3 and refs.get('mx_version') == 1 and refc.users == 0 and
              refs.users == 0 and bpy.data.node_groups['MX Cloner'].get('mx_version') == 4 and
              bpy.data.node_groups['MX Screen'].get('mx_version') in (2, 3),
              (refc.name, refc.get('mx_version'), refs.name, refs.get('mx_version')))
        rep = {}
        for key in ('MD_CUBEWAVE', 'MD_TWISTTUNNEL', 'MD_PHASERINGS', 'LOOK:TILE_TURN', 'MD_SPECTRUMTUBE',
                    'MD_SPECTROGRAM', 'MD_WAVEDOTS', 'MD_HEXTWIST', 'MD_LINETUNNEL', 'MD_PULSARRIDGES',
                    'MD_SONARRINGS'):
            if key.startswith('LOOK:'):
                layers.apply_look(key[5:])
            else:
                defaults.apply(key, sc)
            o, mo = mod_of('MX Cloner')
            if key in V52_SET:                               # (as v52 had them: the new inputs at their defaults)
                for nm, v in V52_SET[key].items():
                    layers.set_input(mo, nm, v)
                for nm in V52_RESET:
                    layers.set_input(mo, nm, iface_default(mo.node_group, nm))
            o.update_tag()
            o2, m2 = twin(o, refc)
            same, why = [], []
            for f in (F12, FL, FL + 7):
                ok_, w_ = same_mesh(mesh_v(o, f, ('mx_', 'mxc_')), mesh_v(o2, f, ('mx_', 'mxc_')))
                same.append(ok_)
                why.append(w_)
            bpy.data.objects.remove(o2)
            rep[key] = (all(same), why)
        check('the nine older patches (Cube Wave, Twist Tunnel, Phase Rings, Tile Turn\'s Look, Spectrum Tube, '
              'Spectrogram, Wave Dots, Hex Twist, Line Tunnel) and Pulsar Ridges and Sonar Rings at their v52 settings '
              'on this round\'s Cloner: exactly round 24\'s, every point and attribute at three frames',
              all(v[0] for v in rep.values()), rep)
        rep = {}
        for key in ('MD_PLASMALINES', 'MD_MATRIXRAIN', 'MD_HEXHUD'):
            defaults.apply(key, sc)
            o, mo = mod_of('MX Screen')
            if o is None:
                rep[key] = (False, 'no Screen')
                continue
            o.update_tag()
            o2, m2 = twin(o, refs)
            same, why, ext = [], [], []
            for f in (F12, FL):
                ok_, w_, x_ = same_common(mesh_v(o, f, ('mx_', 'mxs_')), mesh_v(o2, f, ('mx_', 'mxs_')))
                same.append(ok_)
                why.append(w_)
                ext = x_
            bpy.data.objects.remove(o2)
            # (v54: the Screen's time slip stores three more beside them)
            rep[key] = (all(same) and HIST_ATTRS <= set(ext) <= HIST_ATTRS | {'mxs_tkh', 'mxs_barh', 'mxs_lag'}, why,
                        ext)
        check('three older pictures (Plasma Lines, Matrix Rain, Hex HUD) on this round\'s Screen at its defaults: '
              'exactly round 24\'s in every point and value it had, at two frames, and the History values beside them',
              all(v[0] for v in rep.values()), rep)
    except Exception:
        res['errors'].append(('r24', traceback.format_exc()))
        check('the Cloner and the Screen against round 24', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ each new preset in turn
    tech = dict(surfaces_v43.TECH, **surfaces_v44.TECH)
    for tm in (surfaces_v45.TECH, surfaces_v46.TECH, surfaces_v47.TECH, surfaces_v48.TECH, surfaces_v49.TECH,
               surfaces_v50.TECH, surfaces_v51.TECH, surfaces_v52.TECH, surfaces_v53.TECH):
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

    # ------------------------------------------------------------------ the Screen's History
    try:
        rep, good = {}, True
        for k in ('MD_WATERFALL', 'MD_STRIPCHART'):
            defaults.apply(k, sc)
            o, mo = mod_of('MX Screen')
            iv = inputs_of(mo, ('History', 'Now At', 'History Span', 'Band From', 'Band To', 'Low Band', 'High Band',
                                'Curve', 'Gain'))
            hb = str(layers.get_input(mo, 'History By'))
            S_, srcn = src_of(mo, 'spec_mix')
            for f in (FL, FL + 5):
                fr = float(f - start)
                _co, at_ = mesh_v(o, f, ('mx_', 'mxs_'))
                xu, yu = at_['mx_u'].astype(np.float64), at_['mx_val'].astype(np.float64)
                hback = iv['History'] * np.clip((iv['Now At'] - (yu if hb == 'Down' else xu)) / iv['History Span'],
                                                0.0, 1.0)
                beat = float(at_t(BEAT, fr))
                fdh = fr - hback / float(rate_np(BEAT, fr))
                bu = np.clip((xu - iv['Band From']) / max(iv['Band To'] - iv['Band From'], 0.001), 0.0, 1.0)
                band = iv['Low Band'] + (iv['High Band'] - iv['Low Band']) * bu
                want = {'mxs_bh': beat - hback, 'mxs_kh': np.maximum(at_t(K64['ch_kick'], fdh), 0.0),
                        'mxs_sh': np.maximum(at_t(K64['ch_snare'], fdh), 0.0),
                        'mxs_hh': np.maximum(at_t(K64['ch_hats'], fdh), 0.0),
                        'mxs_bah': np.clip(at_t(K64['ch_bass'], fdh), 0.0, 1.5),
                        'mxs_eh': np.clip(at_t(K64['ch_energy'], fdh), 0.0, 1.5),
                        'mxs_vh': np.clip(at_t(K64['ch_vocals'], fdh), 0.0, 1.5),
                        'mxs_lh': level_np(S_, fdh, band, iv),
                        'mxs_v': np.full(len(xu), min(max(float(at_t(K64['ch_vocals'], fr)), 0.0), 1.5))}
                errs = {n: mostly(np.abs(at_[n] - v), 2e-3) for n, v in want.items()}
                back_got = beat - at_['mxs_bh']
                span = (round(float(back_got.min()), 4), round(float(back_got.max()), 3))
                now_n = int((hback < 1e-9).sum())
                rep['%s %d' % (k, f)] = ({n: v[1] for n, v in errs.items()}, span, now_n, hb)
                good = good and all(v[0] for v in errs.values()) and abs(span[0]) < 1e-3 and \
                    abs(span[1] - iv['History']) < 1e-3 and 0 < now_n < len(xu)
        res['info']['history'] = rep
        check('the Screen\'s History: on the Waterfall (Down) and the Strip Chart (Across) every point\'s moment its '
              'share of History beats ago - now at Now At, the oldest History Span back - and the song then (the kick, '
              'snare, hats, bass, energy, vocals and its band of the spectrum, Band From to Band To) as worked out '
              'here (points off; the moments\' span; the points at now)', good, rep)
    except Exception:
        res['errors'].append(('history', traceback.format_exc()))
        check('the Screen\'s History', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Wire Terrain: the grid flown, the mesh
    try:
        defaults.apply('MD_WIRETERRAIN', sc)
        o, mo = mod_of('MX Cloner')
        NX, NY = int(layers.get_input(mo, 'Count')), int(layers.get_input(mo, 'Count 2'))
        sp_ = float(layers.get_input(mo, 'Spacing'))
        H0 = float(layers.get_input(mo, 'Height'))
        FLY = float(layers.get_input(mo, 'Fly'))
        DEL = float(layers.get_input(mo, 'Delay'))
        rep, good = {}, True
        for f in FRAMES:
            fr = float(f - start)
            cen, lv_got, ht_got, pairs, F = line_net(o, f)
            phi = float(frac(-FLY * float(at_t(BEAT, fr))))
            col = np.round(cen[:, 0] / sp_ + (NX - 1) * 0.5)
            gr = cen[:, 1] / sp_ + (NY - 1) * 0.5               # (where its row is now, 0 at the front)
            slot = np.round(gr - phi)
            e_xy = np.maximum(np.abs(cen[:, 0] - (col - (NX - 1) * 0.5) * sp_), np.abs(gr - (slot + phi)) * sp_)
            ux = col / max(NX - 1, 1)
            u_ = np.abs(1.0 - 2.0 * ux)
            iv, S_, bd, fd = cloner_state(mo, fr, gr * sp_)
            edge = float(np.minimum(frac(bd), 1.0 - frac(bd)).min())     # (every moment clear of a beat's edge)
            lv, D, theta, mid = cloner_drive(iv, S_, bd, fd, u_, ux)
            ok_z, nb_z = mostly(np.abs(cen[:, 2] - (H0 + np.maximum(D, 0.001))), 2e-3)
            ge = np.clip(gr / 2.0, 0.0, 1.0) * (1.0 - np.clip((gr / NY - 0.7) / 0.3, 0.0, 1.0))
            want_l, want_h = cloner_light(mo, fr, gr * sp_, u_, np.clip(gr / max(NY - 1, 1), 0.0, 1.0), ge)
            ok_l, nb_l = mostly(np.abs(lv_got - want_l), 2e-3)
            ok_h, nb_h = mostly(np.abs(ht_got - want_h), 2e-3)
            place = slot * 1000.0 + col
            _u, cnt = np.unique(place, return_counts=True)
            n_row, n_col, n_odd = link_kinds(pairs, slot.astype(np.int64), col.astype(np.int64), NX, False)
            low = int((np.abs(F[:, 2] - H0) < 1e-4).sum())
            rep[f] = (len(cen), len(_u), int(cnt.min()), int(cnt.max()), round(float(e_xy.max()), 5), round(edge, 4),
                      nb_z, nb_l, nb_h, n_row, n_col, n_odd, len(F), low)
            good = good and len(cen) == 2 * NX * NY and len(_u) == NX * NY and cnt.min() == cnt.max() == 2 and \
                edge > 0.01 and \
                e_xy.max() < 1e-4 and ok_z and ok_l and ok_h and n_row == (NX - 1) * NY and n_col == NX * (NY - 1) and \
                n_odd == 0 and len(F) == 2 * NX * NY and low == NX * NY
        moment = abs(DEL * sp_ * FLY + 1.0) < 1e-6                    # (each row the beat it reaches the front)
        res['info']['wireterrain'] = rep
        check('Wire Terrain: its %d x %d grid flown at you %g row a beat - every point where its row is now and its '
              'column, its height its band from the middle out at its row\'s moment (Delay x Spacing x Fly = -1: the '
              'beat the row reaches the front, Delay Offset %g after it, clear of the beat\'s edge), its light the '
              'song then and now (Light Now) faded toward the back (Light Fade) and at both ends where the rows come '
              'and go; each place twice, the lines along every row and down every column - a mesh - and the fill down '
              'to the floor (points, places, twice, twice, place error, nearest a beat\'s edge, heights off, light '
              'off, hits off, links along rows, down columns, others, fill, fill on the floor)' % (
                  NX, NY, FLY, -float(layers.get_input(mo, 'Delay Offset'))), good and moment, rep)
        layers.set_input(mo, 'Line Along', 'Columns')
        cen, lv_got, ht_got, pairs, F = line_net(o, FL)
        fr = float(FL - start)
        phi = float(frac(-FLY * float(at_t(BEAT, fr))))
        col = np.round(cen[:, 0] / sp_ + (NX - 1) * 0.5)
        slot = np.round(cen[:, 1] / sp_ + (NY - 1) * 0.5 - phi)
        n_row, n_col, n_odd = link_kinds(pairs, slot.astype(np.int64), col.astype(np.int64), NX, False)
        nplace = len(np.unique(slot * 1000.0 + col))
        check('Line Along Columns alone: just the %d lines down the columns, each place once, no fill (points %d, '
              'places %d, links along rows %d, down columns %d, others %d, fill %d)' % (
                  NX, len(cen), nplace, n_row, n_col, n_odd, len(F)),
              len(cen) == NX * NY and nplace == NX * NY and n_row == 0 and n_col == NX * (NY - 1) and n_odd == 0 and
              len(F) == 0)
    except Exception:
        res['errors'].append(('wireterrain', traceback.format_exc()))
        check('Wire Terrain at work', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Wire Tunnel and Polar Web: rings and lines
    def ring_places(cen, H0, R0, sp_, n_k, n_j, tube, fly=0.0, beat_now=0.0, twist=0.0, theta_of=None, dp=0.001):
        """On the flat Line: each point's ring (round the tube: its slot down it, 0 nearest; a web: out from the middle)
        and its place round it, and how far off its own place it is."""
        if tube:
            phi = float(frac(-fly * beat_now))
            ys = cen[:, 1] / sp_
            slot = np.round(ys - phi)
            k_ = np.mod(np.round(ys + fly * beat_now), n_k)          # (the ring itself)
            ang = np.arctan2(cen[:, 2] - H0, cen[:, 0])
            j_ = np.mod(np.round((ang - twist * k_) / TAU * n_j), n_j)
            r_ = np.hypot(cen[:, 0], cen[:, 2] - H0)
            e_ = np.maximum(np.abs(ys - (slot + phi)) * sp_, np.maximum(
                np.abs(wrap_pi(ang - twist * k_ - j_ * TAU / n_j)) * r_, np.abs(r_ - (R0 - dp))))
            return slot, k_, j_, e_
        r_ = np.hypot(cen[:, 0], cen[:, 2] - H0)
        k_ = np.round((r_ - dp - R0) / sp_)
        ang = np.arctan2(cen[:, 2] - H0, cen[:, 0])
        th = theta_of(k_) if theta_of is not None else 0.0
        j_ = np.mod(np.round(wrap_pi(ang - th) / TAU * n_j), n_j)
        e_ = np.maximum(np.abs(r_ - (R0 + k_ * sp_ + dp)), np.abs(wrap_pi(ang - th - j_ * TAU / n_j)) * r_)
        return k_, k_, j_, e_

    def around(j_, n_j):
        return 1.0 - np.abs(1.0 - 2.0 * frac(j_ / n_j + 0.25))

    for key in ('MD_WIRETUNNEL', 'MD_POLARWEB', 'MD_SONARRINGS'):
        try:
            defaults.apply(key, sc)
            o, mo = mod_of('MX Cloner')
            tube = str(layers.get_input(mo, 'Arrangement')) == 'Tube'
            both = str(layers.get_input(mo, 'Line Along')) == 'Both'
            NK, NJ = int(layers.get_input(mo, 'Count')), int(layers.get_input(mo, 'Count 2'))
            sp_ = float(layers.get_input(mo, 'Spacing'))
            R0 = float(layers.get_input(mo, 'Inner Radius'))
            H0 = float(layers.get_input(mo, 'Height'))
            FLY = float(layers.get_input(mo, 'Fly'))
            TW = float(layers.get_input(mo, 'Twist'))
            LF = float(layers.get_input(mo, 'Line Fill'))
            base = float(layers.get_input(mo, 'Base'))
            DL = float(layers.get_input(mo, 'Delay'))
            rep, good = {}, True
            for f in FRAMES:
                fr = float(f - start)
                beat_now = float(at_t(BEAT, fr))

                def theta_of(k_):
                    iv_, S_, bd_, fd_ = cloner_state(mo, fr, R0 + k_ * sp_)
                    return cloner_drive(iv_, S_, bd_, fd_, np.zeros_like(k_))[2]
                was = flat(mo)
                cen0, lv_got, ht_got, pairs, F0 = line_net(o, f)
                unflat(mo, was)
                slot, k_, j_, e_pl = ring_places(cen0, H0, R0, sp_, NK, NJ, tube, FLY, beat_now, TW,
                                                 None if tube else theta_of, max(base, 0.001))
                # (the moment: down the tube its depth, out on the web its ring's radius - Delay By Distance)
                d_ = cen0[:, 1] if tube else R0 + k_ * sp_
                u_ = np.clip(around(j_, NJ), 0.0, 1.0)
                iv, S_, bd, fd = cloner_state(mo, fr, d_)
                edge = float(np.minimum(frac(bd), 1.0 - frac(bd)).min()) if tube else 1.0
                lv, D, theta, mid = cloner_drive(iv, S_, bd, fd, u_)
                cen, _l, _h, _p, F = line_net(o, f)
                r_got = np.hypot(cen[:, 0], cen[:, 2] - H0)
                if tube:
                    bl_ = NK * sp_
                    u_d = np.clip(d_ / bl_, 0.0, 1.0)
                    endf = np.clip(d_ / (2.0 * sp_), 0.0, 1.0) * (1.0 - np.clip((u_d - 0.7) / 0.3, 0.0, 1.0))
                    r_want = R0 + iv['Push'] * (D - iv['Base']) - np.maximum(D, 0.001)
                    want_l, want_h = cloner_light(mo, fr, d_, u_, u_d, 1.0, endf)
                else:
                    r_want = R0 + k_ * sp_ + iv['Push'] * (D - iv['Base']) + np.maximum(D, 0.001)
                    want_l, want_h = cloner_light(mo, fr, d_, u_, np.clip(k_ / max(NK - 1, 1), 0.0, 1.0))
                ok_r, nb_r = mostly(np.abs(r_got - r_want), 2e-3)
                ok_l, nb_l = mostly(np.abs(lv_got - want_l), 2e-3)
                ok_h, nb_h = mostly(np.abs(ht_got - want_h), 2e-3)
                _u, cnt = np.unique(slot * 1000.0 + j_, return_counts=True)
                n_ring, n_line, n_odd = link_kinds(pairs, slot.astype(np.int64), j_.astype(np.int64), NJ, True)
                twice = 2 if both else 1
                rep[f] = (len(cen), len(_u), int(cnt.min()), int(cnt.max()), round(float(e_pl.max()), 5),
                          round(edge, 4), nb_r, nb_l, nb_h, n_ring, n_line, n_odd, len(F))
                good = good and len(cen) == twice * NK * NJ and len(_u) == NK * NJ and edge > 0.01 and \
                    cnt.min() == cnt.max() == twice \
                    and e_pl.max() < 1e-3 and ok_r and ok_l and ok_h and n_ring == NK * NJ and \
                    n_line == (NJ * (NK - 1) if both else 0) and n_odd == 0 and len(F) == 0 and LF < 0.5
            res['info'][key + ' net'] = rep
            if key == 'MD_WIRETUNNEL':
                what = ('Wire Tunnel: its %d rings of %d flown at you %g a beat, each a little further round (Twist), '
                        'every point in from the wall by its drive at its ring\'s moment (the beat it reaches you: '
                        'Delay x Spacing x Fly = -1, and a sixteenth of a beat after it, clear of the edge), lit as '
                        'worked out here (the song now mixed in, faded down the tube and at its ends); each ring '
                        'closed and the lines along the tube, a mesh' % (NK, NJ, FLY))
            elif key == 'MD_POLARWEB':
                what = ('Polar Web: its %d rings of %d, every point out from its ring by its drive at its ring\'s '
                        'moment, turned with it on the beat, lit as worked out here (faded out from the middle); each '
                        'ring closed and the spokes out from the middle, a web' % (NK, NJ))
            else:
                what = ('Sonar Rings re-timed: its %d rings of %d, every point out from its ring by its drive at its '
                        'ring\'s moment, now %g beats a ring, lit as worked out here (faded out from the middle); each '
                        'ring closed, no spokes' % (NK, NJ, round(DL * sp_, 4)))
            tub_ok = abs(DL * sp_ * FLY + 1.0) < 1e-4 if key == 'MD_WIRETUNNEL' else True
            check(what + ' (points, places, each once or twice, place error on the flat Line, nearest a beat\'s edge, '
                  'radii off, light off, hits off, links round rings, along, others, fill)', good and tub_ok, rep)
        except Exception:
            res['errors'].append((key, traceback.format_exc()))
            check('%s at work' % key, False, traceback.format_exc()[-400:])
        save()

    # ------------------------------------------------------------------ Pulsar Ridges re-timed: its lines and light
    try:
        defaults.apply('MD_PULSARRIDGES', sc)
        o, mo = mod_of('MX Cloner')
        NX, NY = int(layers.get_input(mo, 'Count')), int(layers.get_input(mo, 'Count 2'))
        sp_ = float(layers.get_input(mo, 'Spacing'))
        H0 = float(layers.get_input(mo, 'Height'))
        rep, good = {}, True
        for f in FRAMES:
            fr = float(f - start)
            cen, lv_got, ht_got, pairs, F = line_net(o, f)
            col = np.round(cen[:, 0] / sp_ + (NX - 1) * 0.5)
            row = np.round(cen[:, 1] / sp_ + (NY - 1) * 0.5)
            ux = col / max(NX - 1, 1)
            u_ = np.abs(1.0 - 2.0 * ux)
            iv, S_, bd, fd = cloner_state(mo, fr, row * sp_)
            lv, D, theta, mid = cloner_drive(iv, S_, bd, fd, u_, ux)
            ok_z, nb_z = mostly(np.abs(cen[:, 2] - (H0 + np.maximum(D, 0.001))), 2e-3)
            want_l, want_h = cloner_light(mo, fr, row * sp_, u_, np.clip(row / max(NY - 1, 1), 0.0, 1.0))
            ok_l, nb_l = mostly(np.abs(lv_got - want_l), 2e-3)
            ok_h, nb_h = mostly(np.abs(ht_got - want_h), 2e-3)
            n_row, n_col, n_odd = link_kinds(pairs, row.astype(np.int64), col.astype(np.int64), NX, False)
            rep[f] = (len(cen), nb_z, nb_l, nb_h, n_row, n_col, n_odd, len(F))
            good = good and len(cen) == NX * NY and ok_z and ok_l and ok_h and n_row == (NX - 1) * NY and \
                n_col == 0 and n_odd == 0 and len(F) == 2 * NX * NY
        res['info']['pulsar'] = rep
        check('Pulsar Ridges re-timed: its %d x %d line points at their columns\' tops, the rows a sixteenth apart '
              'coming at you (Delay %g), lit by the song now (Light Now %g) and brighter in front (Light Fade %g) as '
              'worked out here; the lines along the rows only, the fill (points, heights off, light off, hits off, '
              'links along rows, down columns, others, fill)' % (
                  NX, NY, float(layers.get_input(mo, 'Delay')), float(layers.get_input(mo, 'Light Now')),
                  float(layers.get_input(mo, 'Light Fade'))), good, rep)
    except Exception:
        res['errors'].append(('pulsar', traceback.format_exc()))
        check('Pulsar Ridges at work', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ the beat: the Line patches' light
    try:
        rep, good = {}, True
        for key in ('MD_PULSARRIDGES', 'MD_SONARRINGS', 'MD_WIRETERRAIN', 'MD_WIRETUNNEL', 'MD_POLARWEB'):
            for when in (('v52', 'now') if key in V52_SET else ('now',)):
                defaults.apply(key, sc)
                o, mo = mod_of('MX Cloner')
                if when == 'v52':
                    for nm, v in V52_SET[key].items():
                        layers.set_input(mo, nm, v)
                    for nm in V52_RESET:
                        layers.set_input(mo, nm, iface_default(mo.node_group, nm))
                t0 = time.time()
                L = seen_light([o], start, SYNC_N)
                lk, sh = beat_of(L, 0)
                rep['%s %s' % (P[key][0], when)] = (lk, sh, round(time.time() - t0, 1))
                if when == 'now':
                    good = good and lk >= SYNC_MIN[0] and sh >= SYNC_MIN[1]
        bef = {k_: v for k_, v in rep.items() if k_.endswith('v52')}
        aft = {k_.replace(' v52', ' now'): rep[k_.replace(' v52', ' now')] for k_ in bef}
        better = all(aft[k_.replace(' v52', ' now')][0] > bef[k_][0] + 0.2 and
                     aft[k_.replace(' v52', ' now')][1] > bef[k_][1] + 0.1 for k_ in bef)
        res['info']['beat'] = rep
        check('the beat: the light of the five Line patches as the camera sees it (from their geometry, %d frames) '
              'following the kick (correlation %g or more) with %g or more of its changes on the beat, like the ones '
              'kept; Pulsar Ridges and Sonar Rings far more than at v52\'s settings (correlation, beat share, seconds: '
              '%s)' % (SYNC_N, SYNC_MIN[0], SYNC_MIN[1], '; '.join('%s %s %s' % (k_, v[0], v[1]) for k_, v in
                                                                rep.items())), good and better, rep)
    except Exception:
        res['errors'].append(('beat', traceback.format_exc()))
        check('the beat', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ the Screen's six new pictures
    try:
        rep, good = {}, True
        for k in list(TABLE)[:6]:
            defaults.apply(k, sc)
            o, mo = mod_of('MX Screen')
            m = layers.get_input(mo, 'Material')
            nt_ = m.node_tree
            bad_l = [lk for lk in nt_.links if not lk.is_valid]
            outn = [n for n in nt_.nodes if n.bl_idname == 'ShaderNodeOutputMaterial']
            kind = m.get('mx_kind')
            knobs_ = [nm for nm, _l in surfaces_v53.TECH[kind] if materials.knob(m, nm) is not None]
            attrs = sorted(set(n.attribute_name for n in nt_.nodes if n.bl_idname == 'ShaderNodeAttribute'))
            rep[k] = (kind, len(nt_.nodes), len(knobs_), attrs)
            good = good and not bad_l and len(outn) == 1 and len(knobs_) == len(surfaces_v53.TECH[kind]) and \
                set(attrs) <= SCREEN_ATTRS | HIST_ATTRS and 'mxs_xy' in attrs and len(nt_.nodes) < 1000
        hist_used = {k: sorted(set(v[3]) & HIST_ATTRS) for k, v in rep.items()}
        want_h = {'MD_WATERFALL': ['mxs_bh', 'mxs_kh', 'mxs_lh'],
                  'MD_STRIPCHART': ['mxs_bah', 'mxs_bh', 'mxs_hh', 'mxs_kh', 'mxs_sh', 'mxs_v', 'mxs_vh']}
        check('the Screen\'s six new pictures: each its surface on MX Screen, every link valid, its Technique\'s knobs '
              'in it, reading only what the Screen carries and of it only what it draws - the waterfall and the strip '
              'chart their History (%s), the others none of it - under a thousand nodes each (%s)' % (
                  '; '.join('%s: %s' % (P[k_][0], ', '.join(v_)) for k_, v_ in hist_used.items() if v_),
                  '; '.join('%s %s: %d nodes' % (P[k_][0], v_[0], v_[1]) for k_, v_ in rep.items())),
              good and all(hist_used[k_] == want_h.get(k_, []) for k_ in hist_used), rep)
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
        defaults.apply('MD_WATERFALL', sc)
        left = [it['type'] for it in fx.chain('master', 'visual') if not it.get('cc')]
        check('the three remixes each put their favourite on with its chain of screen effects (%s); the next preset '
              'without one takes it off (%s left)' % ('; '.join('%s: %s' % (P[k][0], ', '.join(v[0])) for k, v in
                                                             rep.items()), left), good and not left, rep)
        bad_c = [c for c in chains if c not in vfxpresets.PRESETS or c not in vfxpresets.ORDER or
                 not all(e in vfx.VFX for e, _v in vfxpresets.PRESETS[c][2])]
        CCK = vfxpresets.CC_ORDER
        check('the remixes\' three chains (%s) among the Visual FX Presets, last, every effect in them known; the '
              'Color Corrections as they were (%d in %d kinds)' % (', '.join(chains), len(CCK),
                                                                   len(vfxpresets.CC_GROUPS)),
              not bad_c and vfxpresets.ORDER[-3:] == chains and len(CCK) == len(set(CCK)) == 93 and
              len(vfxpresets.CC_GROUPS) == 10, bad_c)
    except Exception:
        res['errors'].append(('remix', traceback.format_exc()))
        check('the remixes', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ a frame of each renders lit
    if WHAT == 'all':
        lums, clip, secs_ = {}, {}, {}
        for k in list(TABLE) + list(REMIX) + ['MD_PULSARRIDGES', 'MD_SONARRINGS']:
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
        vfxpresets.clear('master', cc=True)
        vfxpresets.clear('master')
        vfx.sync(sc)
        res['info']['render'] = {'lum': lums, 'clipped': clip, 'secs': secs_}
        dark = {k: v for k, v in lums.items() if v < 0.01}
        blown = {k: v for k, v in clip.items() if v > 0.2}
        check('a frame of each new preset and the two re-timed renders lit, none blown out (mean %.3f to %.3f, %.1f %% '
              'clipped at most; %.1f to %.1f s at 20 %%)' % (
                  min(lums.values()), max(lums.values()), 100 * max(clip.values() or [0]), min(secs_.values() or [0]),
                  max(secs_.values() or [0])),
              len(lums) == len(TABLE) + len(REMIX) + 2 and not dark and not blown, dark, blown)
        save()

    # ------------------------------------------------------------------ saved with Wire Terrain on and opened again
    defaults.apply('MD_WIRETERRAIN', sc)
    o, _mo = mod_of('MX Cloner')
    n_before = mesh_at(o, FL)[3]
    fp = os.path.join(OUT, 'v53_saved.blend')
    bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True)
    bpy.ops.wm.open_mainfile(filepath=fp, load_ui=False)
    sc = bpy.context.scene
    o, mo = mod_of('MX Cloner')
    m = layers.get_input(mo, 'Material') if mo is not None else None
    n_after = mesh_at(o, FL)[3] if o is not None else -1
    check('saved with Wire Terrain on and opened again: in the Clone surface, the same %d faces of the mesh and its '
          'fill, its lines still along both, the rows still flying' % n_before,
          sc.get('mx_preset') == 'MD_WIRETERRAIN' and m is not None and m.get('mx_kind') == 'CLONE' and
          n_after == n_before and n_before > 5000 and str(layers.get_input(mo, 'Line Along')) == 'Both' and
          float(layers.get_input(mo, 'Fly')) == 1.0 and mo.node_group.get('mx_version') == 4, n_after)
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
save()
n_ok = sum(1 for v in res['checks'].values() if v)
log('DONE %d/%d errors %d' % (n_ok, len(res['checks']), len(res['errors'])))
