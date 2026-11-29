"""v54 (round 26): Modular 5 - techniques ("hey could u do another round of new audio reactive technique presets?").
Two new modules - MX Chaos (iterated maps: Neb Motion's fractal flame, Clifford's attractor, a Julia set's edge) and
MX Automaton (cellular automata: Conway's Life, Brian's Brain, a Wolfram rule) - three patches of each; MX Screen v3
(the time slip: History By Radial and Blocks, Slip Steps); three more pictures on the Screen (a twister, a vector
monitor, an arrow field); three favourites in time slip.

  the batch: the 58 Modular presets (v50's to v53's patches, the nine new ones; v50's to v53's remixes, the three
    slips), 498 in all; the twelve Looks after v53's in the Modular section with their kinds, icons and cameras; no key
    of this round used before; the eight new surfaces, no knob a colour in one surface and a number in another
  the groups: MX Chaos and MX Automaton build, every link valid, their menus, three repeat zones each, nothing
    simulated; MX Screen version 3 with its new inputs at round 25's by default - and so round 25's Screen exactly,
    value for value (tests/ref), on four older pictures; the Cloner untouched
  each new preset applies: its surfaces, no NaN, every driver simple, Preset Settings and Its Technique
  Chaos against numpy: each mode's cloud one more time through its maps is the cloud at one more iteration; the light
  Automaton against numpy: from an epoch's start every frame the seed run on exactly, generation by generation; the
    kicks' drops each in one box, in the generation they land in; the same frame the same cells
  the time slip against numpy: each point's moment and the song then; Radial lags by the distance; Blocks sharp at
    their edges, one lag a block, dealt again a beat later
  the beat: the six module patches' light, from their geometry as the camera sees it, following the kick and the beat
    like the ones kept
  the Screen's three new pictures and the three slips read only what the Screen carries; the slips on their own Looks
  a frame of each renders lit, none blown out; saved with Life Bar on and opened again

Blender -b --factory-startup --python bl_v54.py -- <src> <analysis_dir> <out_dir> [all|norender]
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
N_PRESETS = 498                 # (v53's 486, the nine new patches and the three time-slipped favourites)
GROUP = 'Modular'
TAU = 2.0 * math.pi
HALF_PI = 0.5 * math.pi
MD50 = ['MD_CUBEWAVE', 'MD_TWISTTUNNEL', 'MD_PHASERINGS', 'MD_PLASMALINES', 'MD_MOIRE', 'MD_VIDEOSYNTH',
        'MD_RASTERBARS']
MD51 = ['MD_SPECTRUMTUBE', 'MD_SPECTROGRAM', 'MD_WAVEDOTS', 'MD_HEXTWIST', 'MD_POLARTUNNEL', 'MD_METABALLS',
        'MD_KALEIDOFRACTAL', 'MD_MATRIXRAIN']
MD52 = ['MD_RADARSWEEP', 'MD_LISSAJOUS', 'MD_CIRCUITTRACES', 'MD_HEXHUD', 'MD_DATAWALL', 'MD_WARPGRID',
        'MD_PULSARRIDGES', 'MD_LINETUNNEL', 'MD_SONARRINGS']
MD53 = ['MD_WATERFALL', 'MD_STRIPCHART', 'MD_COLLIDER', 'MD_CONSTELLATION', 'MD_TERMINAL', 'MD_EYEDIAGRAM',
        'MD_WIRETERRAIN', 'MD_WIRETUNNEL', 'MD_POLARWEB']
REMIX50 = ['MD_MOSHCORNERS', 'MD_SORTEDCORONA', 'MD_EINKHARMONO']
REMIX51 = ['MD_SORTEDSTORM', 'MD_SORTEDTWIST', 'MD_MOSHCANYON', 'MD_CRUSHEDWISP']
REMIX52 = ['MD_ROLLINGHUD', 'MD_RISINGCORE', 'MD_MOSHEDWAVE']
REMIX53 = ['MD_HOLOTUNNEL', 'MD_SORTEDTRACES', 'MD_STATICPANELS']
LOOKS_OLD = ['CUBE_WAVE', 'TWIST_TUNNEL', 'PHASE_RINGS', 'PLASMA_LINES', 'MOIRE', 'VIDEO_SYNTH', 'RASTER_BARS',
             'SPECTRUM_TUBE', 'SPECTROGRAM', 'WAVE_DOTS', 'HEX_TWIST', 'POLAR_TUNNEL', 'METABALL_LINES',
             'KALEIDO_FRACTAL', 'MATRIX_RAIN', 'RADAR_SWEEP', 'LISSAJOUS_SCOPE', 'CIRCUIT_TRACES', 'HEX_HUD',
             'DATA_WALL', 'WARP_GRID', 'PULSAR_RIDGES', 'LINE_TUNNEL', 'SONAR_RINGS', 'SIGNAL_WATERFALL',
             'STRIP_CHART', 'COLLIDER', 'CONSTELLATION', 'TERMINAL', 'EYE_DIAGRAM', 'WIRE_TERRAIN', 'WIRE_TUNNEL',
             'POLAR_WEB']
# each new patch: its Look, its layers' surfaces, its room
TABLE = {
    'MD_FRACTALFLAME': ('FRACTAL_FLAME', ['DUST'], 'SM_BLACKBOX'),
    'MD_CLIFFORDDUST': ('CLIFFORD_DUST', ['DUST'], 'SM_BLACKBOX'),
    'MD_JULIADUST': ('JULIA_DUST', ['DUST'], 'SM_BLACKBOX'),
    'MD_LIFEBAR': ('LIFE_BAR', ['CELLS'], 'SM_BLACKBOX'),
    'MD_BRAINSTORM': ('BRAIN_STORM', ['CELLS'], 'SM_BLACKBOX'),
    'MD_RULE30': ('RULE_30', ['CELLS'], 'SM_BLACKBOX'),
    'MD_TWISTER': ('TWISTER', ['TWISTER'], 'SM_BLACKBOX'),
    'MD_VECTORMON': ('VECTOR_MONITOR', ['VECTORMON'], 'SM_BLACKBOX'),
    'MD_ARROWFIELD': ('ARROW_FIELD', ['ARROWS'], 'SM_BLACKBOX'),
}
# each favourite in time slip: the favourite, its Look, its surface
SLIP = {'MD_SLIPTRACES': ('MD_CIRCUITTRACES', 'SLIPPED_TRACES', ['TRACESLIP']),
        'MD_ECHOHEX': ('MD_HEXHUD', 'ECHO_HEX', ['HEXSLIP']),
        'MD_SPIRALRADAR': ('MD_RADARSWEEP', 'SPIRAL_RADAR', ['RADARSLIP'])}
SURFACES = ('DUST', 'CELLS', 'TRACESLIP', 'HEXSLIP', 'RADARSLIP', 'TWISTER', 'VECTORMON', 'ARROWS')
CHAOS = {'MD_FRACTALFLAME': 'Flame', 'MD_CLIFFORDDUST': 'Clifford', 'MD_JULIADUST': 'Julia'}
AUTO = {'MD_LIFEBAR': 'Life', 'MD_BRAINSTORM': 'Brain', 'MD_RULE30': 'Rule'}
# (the Screen's new inputs and their defaults: round 25's Screen exactly)
SCREEN_IN = (('History', 0.0), ('History By', 'Down'), ('Now At', 1.0), ('History Span', 1.0), ('Slip Steps', 0),
             ('Blocks', 12), ('Slip Share', 0.4), ('Re-roll', 1.0), ('Slip Seed', 0))
SCREEN_ATTRS = {'mxs_xy', 'mxs_b', 'mxs_tk', 'mxs_bar', 'mxs_k', 'mxs_s', 'mxs_h', 'mxs_bass', 'mxs_e', 'mx_lvl',
                'mx_glow', 'mx_val', 'mx_age'}
HIST_ATTRS = {'mxs_bh', 'mxs_kh', 'mxs_sh', 'mxs_hh', 'mxs_bah', 'mxs_eh', 'mxs_vh', 'mxs_lh', 'mxs_v'}
SLIP_ATTRS = {'mxs_tkh', 'mxs_barh', 'mxs_lag'}
SYNC_N = 240                    # (frames from the song's start for the beat measure: ten seconds)
SYNC_MIN = (0.5, 0.25)          # (the light's correlation with the kick, its share of power on the beat: like the kept)
WINDOW = 1536




def log(*a):
    print('MXV54', *a, flush=True)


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
    v = np.zeros(len(me.vertices), np.float32) if a is None else np.empty(len(a.data), np.float32)  # (missing: 0)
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


def snap_np(x, snap):
    x = np.clip(x, 0.0, 1.0)
    return (1.0 - snap) * x * x * (3.0 - 2.0 * x) + snap * (1.0 - (1.0 - x) ** 3)


def rate_np(beat, fq):
    return np.maximum(at_t(beat, fq) - at_t(beat, np.asarray(fq, np.float64) - 1.0), 0.002)


def sixteenth_np(beat, fq, back=0.0):
    ph = frac(at_t(beat, fq) * 4.0)
    return np.asarray(fq, np.float64) - (ph + back) * 0.25 / rate_np(beat, fq)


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




def polys(o, f):
    """The evaluated mesh's faces as lists of vertex indices, and its point attributes (as mesh_v)."""
    sc_ = bpy.context.scene
    sc_.frame_set(f)
    o.update_tag()
    dg = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(dg)
    me = e.to_mesh()
    ls = np.empty(len(me.polygons), np.int32)
    lt = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get('loop_start', ls)
    me.polygons.foreach_get('loop_total', lt)
    lv = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get('vertex_index', lv)
    faces = [lv[a:a + b] for a, b in zip(ls, lt)]
    e.to_mesh_clear()
    return faces


def cloud(o, f):
    """The evaluated point cloud at frame f: positions and its float point attributes."""
    sc_ = bpy.context.scene
    sc_.frame_set(f)
    o.update_tag()
    dg = bpy.context.evaluated_depsgraph_get()
    gs = o.evaluated_get(dg).evaluated_geometry()
    pc = gs.pointcloud
    if pc is None:
        return np.zeros((0, 3)), {}
    a = pc.attributes['position']
    co = np.empty(len(a.data) * 3, np.float32)
    a.data.foreach_get('vector', co)
    at_ = {}
    for an in pc.attributes:
        if an.name.startswith('mx_') and an.data_type == 'FLOAT' and an.domain == 'POINT':
            v = np.empty(len(an.data), np.float32)
            an.data.foreach_get('value', v)
            at_[an.name] = v.astype(np.float64)
    return co.reshape(-1, 3).astype(np.float64), at_


def cells_of(o, f, W, H):
    """An automaton's cells at frame f (4 points a cell, in the cells' order): their states (1 alive or firing, 2
    dying, 0 off) as a Rows x Columns array, and their light."""
    _co, at_ = mesh_v(o, f)
    v = at_['mx_val'].reshape(-1, 4)[:, 0]
    s = np.where(v > 0.75, 1, np.where(v > 0.25, 2, 0)).reshape(H, W)
    return s, at_['mx_lvl'].reshape(-1, 4)[:, 0].reshape(H, W)


def nb8(a):
    return sum(np.roll(np.roll(a.astype(int), dy, 0), dx, 1) for dy in (-1, 0, 1) for dx in (-1, 0, 1)
               if (dx, dy) != (0, 0))


def auto_step(s, rule, rn):
    if rule == 'Life':
        n = nb8(s == 1)
        return ((n == 3) | ((s == 1) & (n == 2))).astype(int)
    if rule == 'Brain':
        n = nb8(s == 1)
        return np.where((s == 0) & (n == 2), 1, np.where(s == 1, 2, 0))
    new = s.copy()
    new[:-1] = s[1:]
    b = s[-1]
    k = 4 * np.roll(b, 1) + 2 * b + np.roll(b, -1)
    new[-1] = (int(rn) >> k) & 1
    return new


def in_one_box(diff, size, W, H):
    """Every cell of diff (a bool array) inside one size x size box (wrapping round)."""
    ys, xs = np.nonzero(diff)
    if not len(ys):
        return True
    for y0 in set(ys.tolist()):
        for x0 in set(xs.tolist()):
            if all(((y - y0) % H) < size and ((x - x0) % W) < size for y, x in zip(ys, xs)):
                return True
    return False


try:
    import mixxer
    mixxer.register()
    from mixxer import adjust, bake, defaults, fx, kinds, vfx, vfxpresets  # noqa: F401
    from mixxer.viz import groups, layers, materials, surfaces, surfaces_v43, surfaces_v44, surfaces_v45
    from mixxer.viz import surfaces_v46, surfaces_v47, surfaces_v48, surfaces_v49, surfaces_v50, surfaces_v51
    from mixxer.viz import surfaces_v52, surfaces_v53, surfaces_v54
    from mixxer.viz import groups_v50, groups_v54, looks_v54  # noqa: F401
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
                P[k][2] not in icons or rk != room or len(P[k][3]) < 80 or sp.get('blend_of') or sp.get('vfx') or \
                sp.get('env') != 'VOID':
            bad.append((k, sp.get('look'), kinds.preset_kind(k) if k in P else None, rk))
    for k, (base, look, _ks) in SLIP.items():
        sp = P[k][4] if k in P else {}
        bsp = P[base][4]
        if k not in P or sp.get('mix_of') != base or sp.get('look') != look or sp.get('vfx') or \
                sp.get('rig') != bsp.get('rig') or sp.get('env') != bsp.get('env') or \
                kinds.preset_kind(k) != kinds.preset_kind(base) or len(P[k][3]) < 80 or P[k][2] not in icons:
            bad.append((k, base, look))
    check('%d Modular presets in their group, last - the patches (v50\'s to v53\'s, then the nine new ones), then the '
          'remixes (v50\'s to v53\'s, then the three time-slipped favourites); %d presets in all; each patch of its '
          'Look\'s kind on the Void in the black box, each slip its favourite on a Look of its own' % (len(md), len(P)),
          md == MD50 + MD51 + MD52 + MD53 + list(TABLE) + REMIX50 + REMIX51 + REMIX52 + REMIX53 + list(SLIP) and
          len(P) == N_PRESETS and defaults.ARTISTS[-1] == GROUP and [g for g, _k in defaults.GROUPS][-1] == GROUP and
          dict(defaults.GROUPS)[GROUP] == md and not bad, bad[:3], md[-14:])
    lg = dict(layers.LOOK_GROUPS)
    looks = [TABLE[k][0] for k in TABLE] + [SLIP[k][1] for k in SLIP]
    check('the twelve Looks after v53\'s in the Modular section, last - the patches, then the slips - each with its '
          'icon, kind and camera band; all but the flame straight on; the two new modules\' styles',
          looks_v54.NEW == looks and lg.get(GROUP) == LOOKS_OLD + looks and
          [t for t, _k in layers.LOOK_GROUPS][-1] == GROUP and
          all(k in layers.LOOKS and layers.LOOKS[k][2] in icons and k in layers.CAM_BAND and k in kinds.LOOK_KIND
              for k in looks) and all(layers.CAM_FRONT.get(k) == 8 for k in looks if k != 'FRACTAL_FLAME') and
          'FRACTAL_FLAME' not in layers.CAM_FRONT and layers.STYLES.get('CHAOS', ('',))[0] == 'MX Chaos' and
          layers.STYLES.get('AUTOMATON', ('',))[0] == 'MX Automaton',
          [k for k in looks if k not in layers.LOOKS], lg.get(GROUP)[-14:])
    import glob as glob_
    import re as re_
    VIZ = os.path.join(SRC, 'mixxer', 'viz')
    older = '\n'.join(open(f_).read() for f_ in glob_.glob(os.path.join(VIZ, '*.py'))
                      if not f_.endswith(('looks_v54.py', 'surfaces_v54.py', 'groups_v54.py')))
    used_l = [k for k in looks if "@look('%s'" % k in older]
    used_s = [k for k in SURFACES if re_.search(r"\(\s*'%s'\s*,\s*[a-z_][a-z0-9_]*\s*," % k, older) or
              "BUILDERS['%s']" % k in older]
    used_g = [g_ for g_ in ('MX Chaos', 'MX Automaton') if "'%s'" % g_ in older and
              re_.search(r"new_tree\('%s'\)" % g_, older)]
    used_st = [k for k in ('CHAOS', 'AUTOMATON') if "STYLES['%s']" % k in older]
    dl_ = open(os.path.join(SRC, 'mixxer', 'defaults_list.py')).read()
    used_p = [k for k in list(TABLE) + list(SLIP) if dl_.count("preset('%s'" % k) + dl_.count("_slip('%s'" % k) != 1]
    labs = [v[0] for v in P.values()]
    llabs = [v[0] for v in layers.LOOKS.values()]
    dup = [P[k][0] for k in list(TABLE) + list(SLIP) if labs.count(P[k][0]) > 1] + \
        [layers.LOOKS[k][0] for k in looks if llabs.count(layers.LOOKS[k][0]) > 1]
    own = all(layers.LOOKS[k][3].__module__.endswith('looks_v54') for k in looks) and \
        all(surfaces.BUILDERS[k] is fn_ for k, fn_, _l, _d in surfaces_v54._REG)
    taken = [k for k, v in layers.LOOKS.items() if k not in looks and v[3].__module__.endswith('looks_v54')] + \
        [k for k, fn_, _l, _d in surfaces_v53._REG + surfaces_v52._REG + surfaces_v51._REG
         if surfaces.BUILDERS.get(k) is not fn_]
    check('no key of this round used before: its Looks (%d), surfaces (%d), presets (%d), groups and styles new, their '
          'names not another\'s, no older Look or surface taken over; %d surfaces in all' % (
              len(looks), len(SURFACES), len(TABLE) + len(SLIP), len(surfaces.BUILDERS)),
          not used_l and not used_s and not used_p and not used_g and not used_st and not dup and own and not taken and
          surfaces.BUILDERS['CIRCUIT'].__module__.endswith('surfaces_v28b'), used_l, used_s, used_p, used_g, used_st,
          dup, taken, own)
    ids = [k for k, _l, _d in kinds.KINDS]
    pk = {k: kinds.preset_kind(k) for k in P}
    check('every preset (%d) is of a kind; the kinds\' groups hold them all once' % len(pk),
          all(v in ids for v in pk.values()) and sum(len(ks_) for _l, ks_ in kinds.preset_groups()) == len(P))
    names_c = tuple(adjust.COLOR_KNOBS) + tuple(n for n in surfaces.EXTRA_COLORS
                                                if n[0] not in dict(adjust.COLOR_KNOBS))
    names_v = [n for n, _l in surfaces.EXTRA_VALUES]
    clash, built, failed, blended = [], 0, [], {}
    for kind in list(surfaces.BUILDERS):
        try:
            m = surfaces.make(kind, 'T54 ' + kind)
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
        if kind in SURFACES:
            blended[kind] = m.surface_render_method
        bpy.data.materials.remove(m)
    check('the eight new surfaces registered (%s), with labels and their knobs for Its Technique - the Dust additive '
          '(Blended), the others emission (%s); all %d surfaces build, no knob a colour in one and a number in '
          'another' % (', '.join(SURFACES), ', '.join('%s %s' % kv for kv in blended.items()), built),
          all(k in surfaces.BUILDERS and k in surfaces.LABEL for k in SURFACES) and
          sorted(surfaces_v54.TECH) == sorted(SURFACES) and
          sorted(surfaces_v54.DRAW) == sorted(['TWISTER', 'VECTORMON', 'ARROWS', 'TRACESLIP', 'HEXSLIP', 'RADARSLIP'])
          and blended.get('DUST') == 'BLENDED' and all(blended.get(k) == 'DITHERED' for k in SURFACES if k != 'DUST')
          and not clash and not failed, clash[:4], failed[:3])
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
        return all(str(dflt[n]) == str(v) if isinstance(v, str) else abs(float(dflt[n]) - v) < 1e-6 for n, v in want)
    try:
        rep = {}
        for name, menu, want in (('MX Chaos', 'Mode', ['Flame', 'Clifford', 'Julia']),
                                 ('MX Automaton', 'Rule', ['Life', 'Brain', 'Rule'])):
            t0 = time.time()
            t = groups.ensure(name, force=True)
            dt = round(time.time() - t0, 2)
            bl_ = [(lk.from_node.name, lk.to_node.name) for lk in t.links if not lk.is_valid]
            nomenu = [n.name for n in t.nodes if n.bl_idname == 'GeometryNodeMenuSwitch' and not len(n.enum_items)]
            sim = [n.name for n in t.nodes if n.bl_idname in ('GeometryNodeSimulationInput',
                                                              'GeometryNodeSimulationOutput')]
            reps = [n for n in t.nodes if n.bl_idname == 'GeometryNodeRepeatInput']
            items = menus_of(t)
            rep[name] = (len(t.nodes), dt, len(reps), items.get(menu))
            check('%s: builds (%d nodes, %.1f s), every link valid, its %s menu (%s) and Source, three repeat zones '
                  '(one for each), nothing simulated; version 1' % (name, len(t.nodes), dt, menu,
                                                               ', '.join(items.get(menu) or [])),
                  not bl_ and not nomenu and not sim and len(reps) == 3 and items.get(menu) == want and
                  'Source' in items and t.get('mx_version') == 1 and
                  getattr(groups.BUILDERS.get(name), 'version', None) == 1, bl_[:3], nomenu[:3], items)
        res['info']['groups'] = rep
        t0 = time.time()
        ts_ = groups.ensure('MX Screen', force=True)
        res['timing']['build MX Screen'] = round(time.time() - t0, 2)
        bl_s = [(lk.from_node.name, lk.to_node.name) for lk in ts_.links if not lk.is_valid]
        items_s = menus_of(ts_)
        dflt_s = {n: iface_default(ts_, n) for n, _v in SCREEN_IN}
        tc = groups.ensure('MX Cloner')
        check('MX Screen: builds (%d nodes, %.1f s), every link valid; version 3; History By %s; its inputs at round '
              '25\'s by default (%s); MX Cloner still version 4' % (
                  len(ts_.nodes), res['timing']['build MX Screen'], ', '.join(items_s.get('History By') or []),
                  ', '.join('%s %s' % kv for kv in dflt_s.items())),
              not bl_s and ts_.get('mx_version') == 3 and
              getattr(groups.BUILDERS.get('MX Screen'), 'version', None) == 3 and
              items_s.get('History By') == ['Down', 'Across', 'Radial', 'Blocks'] and same_default(dflt_s, SCREEN_IN)
              and tc.get('mx_version') == 4, bl_s[:3], items_s, dflt_s)
    except Exception:
        res['errors'].append(('groups', traceback.format_exc()))
        check('the groups build', False, traceback.format_exc()[-300:])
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
    CH = {n: chan(n) for n in ('ch_kick', 'ch_snare', 'ch_hats', 'ch_vocals', 'ch_bass', 'ch_beat', 'ch_bar',
                               'ch_drop', 'ch_kick_acc', 'ch_energy')}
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
    save()

    def src_of(mo_, dflt_):
        m_ = layers.get_input(mo_, 'Source')
        nm_ = SRC_SPEC.get(str(m_), dflt_)
        if nm_ not in SPEC:
            SPEC[nm_] = spec(nm_)
        return SPEC[nm_], str(m_)

    def mostly(err, tol, share=0.004):
        err = np.asarray(err, np.float64)
        n_bad = int((err > tol).sum())
        return n_bad <= max(2, int(share * err.size)), n_bad

    def level_np(S, f, band, iv):
        return np.clip(np.maximum(spec_at(S, f, band), 0.0) ** iv['Curve'] * iv['Gain'], 0.0, 1.0)

    def inputs_of(mo_, names):
        return {n: float(layers.get_input(mo_, n)) for n in names}

    def flash_np(iv, fr):
        b = float(at_t(BEAT, fr))
        downb = float(frac(float(at_t(BAR, fr))) < 0.249)
        return iv['Beat Flash'] * math.exp(-frac(b) * iv['Flash Decay']) * (1.0 + 0.8 * downb)

    def seen_light(objs, f0, n):
        """The light the layers carry (mx_lvl + mx_hit / 2) each frame from f0 for n frames, summed over the points
        (a cloud's or a mesh's) the camera sees, weighted by 1 / depth^2 (as v53's, with point clouds too)."""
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
                gs = ev.evaluated_geometry()
                for comp, poskey in ((gs.pointcloud, 'position'), (gs.mesh, 'position')):
                    if comp is None:
                        continue
                    pa = comp.attributes.get(poskey)
                    if pa is None or not len(pa.data):
                        continue
                    nv = len(pa.data)
                    co = np.empty(nv * 3, np.float32)
                    pa.data.foreach_get('vector', co)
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
                        a = comp.attributes.get(an)
                        if a is not None and a.domain == 'POINT' and len(a.data) == nv:
                            tmp = np.empty(nv, np.float32)
                            a.data.foreach_get('value', tmp)
                            st = st + wt * tmp.astype(np.float64)
                    tot += float((st * vis / np.maximum(w, 0.05) ** 2).sum())
            L[i] = tot
        return L

    def beat_of(L, i0_):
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

    # ------------------------------------------------------------------ round 25's Screen, value for value
    try:
        R25 = ref_module('groups_v50_r25.py')
        refs = build_ref('MX Screen', R25.build_screen, 'R25')
        refc = build_ref('MX Cloner', R25.build_cloner, 'R25')
        check('round 25\'s Screen and Cloner built from its own file beside this round\'s (versions 2 and 4, not in '
              'use)', refs.get('mx_version') == 2 and refc.get('mx_version') == 4 and refs.users == 0 and
              refc.users == 0 and bpy.data.node_groups['MX Screen'].get('mx_version') == 3,
              (refs.name, refs.get('mx_version'), refc.name))
        rep = {}
        for key in ('MD_PLASMALINES', 'MD_HEXHUD', 'MD_WATERFALL', 'MD_STRIPCHART'):
            defaults.apply(key, sc)
            o, mo = mod_of('MX Screen')
            o.update_tag()
            o2, m2 = twin(o, refs)
            same, why, ext = [], [], []
            for f in (F12, FL):
                ok_, w_, x_ = same_common(mesh_v(o, f, ('mx_', 'mxs_')), mesh_v(o2, f, ('mx_', 'mxs_')))
                same.append(ok_)
                why.append(w_)
                ext = x_
            bpy.data.objects.remove(o2)
            rep[key] = (all(same) and sorted(ext) == sorted(SLIP_ATTRS), why, ext)
        check('four older pictures (Plasma Lines, Hex HUD, the Waterfall\'s History Down, the Strip Chart\'s Across) '
              'on this round\'s Screen: exactly round 25\'s in every point and value it had, at two frames, the time '
              'slip\'s three values beside them', all(v[0] for v in rep.values()), rep)
        rep = {}
        for key in ('MD_CUBEWAVE', 'MD_WIRETERRAIN', 'MD_SONARRINGS'):
            defaults.apply(key, sc)
            o, mo = mod_of('MX Cloner')
            o.update_tag()
            o2, m2 = twin(o, refc)
            ok_, w_ = same_mesh(mesh_v(o, FL, ('mx_', 'mxc_')), mesh_v(o2, FL, ('mx_', 'mxc_')))
            bpy.data.objects.remove(o2)
            rep[key] = (ok_, w_)
        check('the Cloner untouched: three of its patches exactly round 25\'s, every point and attribute',
              all(v[0] for v in rep.values()), rep)
    except Exception:
        res['errors'].append(('r25', traceback.format_exc()))
        check('the Screen and Cloner against round 25', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ each new preset in turn
    tech = dict(surfaces_v43.TECH, **surfaces_v44.TECH)
    for tm in (surfaces_v45.TECH, surfaces_v46.TECH, surfaces_v47.TECH, surfaces_v48.TECH, surfaces_v49.TECH,
               surfaces_v50.TECH, surfaces_v51.TECH, surfaces_v52.TECH, surfaces_v53.TECH, surfaces_v54.TECH):
        tech.update(tm)
    for k, kinds_want in [(k_, v_[1]) for k_, v_ in TABLE.items()] + [(k_, v_[2]) for k_, v_ in SLIP.items()]:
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
                    co_, _a = cloud(o, FL + d)
                    nan = nan or bool(np.isnan(co_).any()) or bool(np.isnan(mesh_at(o, FL + d)[0]).any())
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
            check('%s (%s): its layer in %s; no NaN, every driver simple; Preset Settings with %d colours%s (%.2f s; '
                  '%.0f ms a frame)' % (k, P[k][0], ', '.join(sorted(str(m) for m in mk_)), n_items,
                                   ' and Its Technique (%s: %d knobs)' % (', '.join(got_t), n_knobs) if got_t else '',
                                   ta, res['info'][k]['frame_ms']), not why, why[:3])
        except Exception:
            res['errors'].append((k, traceback.format_exc()))
            check('%s builds' % k, False, traceback.format_exc()[-400:])
        save()

    # ------------------------------------------------------------------ Chaos: the maps, step by step
    def chaos_phase(iv, fr):
        """The shape's phase (turns) at song frame fr: Step x the beats stepped + Bass Bend x the bass + Drift x the
        beats."""
        b = float(at_t(BEAT, fr)) * iv['Steps a Beat']
        tick = math.floor(b) + float(snap_np((b - math.floor(b)) / max(iv['Step Ease'], 0.01), iv['Step Snap']))
        bass = min(max(float(at_t(K64['ch_bass'], fr)), 0.0), 1.5)
        return iv['Step'] * tick + iv['Bass Bend'] * bass + iv['Drift'] * float(at_t(BEAT, fr))

    def rz(p, a):
        c, s = math.cos(a), math.sin(a)
        return np.stack([c * p[:, 0] - s * p[:, 1], s * p[:, 0] + c * p[:, 1], p[:, 2]], 1)

    def rx(p, a):
        c, s = math.cos(a), math.sin(a)
        return np.stack([p[:, 0], c * p[:, 1] - s * p[:, 2], s * p[:, 1] + c * p[:, 2]], 1)

    def flame_maps(p, ph, swing):
        def aff(v, a_z, sc_, off, a_x):
            return rx(rz(v, a_z), a_x) * sc_ + np.array(off)

        def sph(v):
            return v / ((v * v).sum(1, keepdims=True) + 0.05)
        s_, c_ = math.sin(ph * TAU), math.cos(ph * TAU)
        a0 = aff(p, 0.6 + swing * s_, 0.62, (0.45, 0.10, 0.0), 0.5)
        a1 = aff(p, -1.9, 0.55, (-0.40, 0.30, 0.15), -0.7)
        a2 = aff(p, 2.6 + swing * 0.7 * c_, 0.50, (0.05, -0.50, -0.10), 1.1)
        return [0.55 * a0 + 0.45 * sph(a0), np.sin(1.6 * a1), 0.7 * a2 + 0.3 * sph(a2)]

    try:
        rep, good = {}, True
        for key, mode in CHAOS.items():
            defaults.apply(key, sc)
            o, mo = mod_of('MX Chaos')
            for nm, v in (('Size', 1.0), ('Spin', 0.0), ('Beat Turn', 0.0), ('Kick Throw', 0.0), ('Height', 0.0),
                          ('Depth', 1.0)):
                layers.set_input(mo, nm, v)
            iv = inputs_of(mo, ('Iterations', 'Points', 'Steps a Beat', 'Step', 'Step Ease', 'Step Snap', 'Bass Bend',
                                'Drift', 'Swing', 'A', 'B', 'C', 'D', 'Morph', 'Julia Scale', 'Julia Angle',
                                'Low Band', 'High Band', 'Curve', 'Gain', 'Rest Light', 'Light', 'Kick Light',
                                'Beat Flash', 'Flash Decay'))
            K = int(iv['Iterations'])
            fr = float(FL - start)
            ph = chaos_phase(iv, fr)
            co0, at0 = cloud(o, FL)
            co0b, _a = cloud(o, FL)                                 # (again: the same frame, the same cloud)
            layers.set_input(mo, 'Iterations', K + 1)
            co1, _a = cloud(o, FL)
            layers.set_input(mo, 'Iterations', K)
            if mode == 'Clifford':
                p0 = np.stack([co0[:, 0] * (1 + abs(iv['C'])), co0[:, 2] * (1 + abs(iv['D']))], 1)
                p1 = np.stack([co1[:, 0] * (1 + abs(iv['C'])), co1[:, 2] * (1 + abs(iv['D']))], 1)
                a_ = iv['A'] + iv['Morph'] * math.sin(ph * TAU)
                b_ = iv['B'] + iv['Morph'] * math.cos(ph * TAU)
                pred = np.stack([np.sin(a_ * p0[:, 1]) + iv['C'] * np.cos(a_ * p0[:, 0]),
                                 np.sin(b_ * p0[:, 0]) + iv['D'] * np.cos(b_ * p0[:, 1])], 1)
                err = np.abs(pred - p1).max(1)
            elif mode == 'Julia':
                z0 = (co0[:, 0] + 1j * co0[:, 2]) * 1.6
                z1 = (co1[:, 0] + 1j * co1[:, 2]) * 1.6
                th = TAU * (iv['Julia Angle'] + ph)
                e_ = complex(math.cos(th), math.sin(th))
                c_ = iv['Julia Scale'] * (e_ / 2.0 - e_ * e_ / 4.0)
                err = np.abs(z1 * z1 + c_ - z0)
            else:
                p0 = np.stack([co0[:, 0], co0[:, 2], co0[:, 1]], 1) * 1.3
                p1 = np.stack([co1[:, 0], co1[:, 2], co1[:, 1]], 1) * 1.3
                maps = flame_maps(p0, ph, iv['Swing'])
                err = np.min(np.stack([np.abs(m_ - p1).max(1) for m_ in maps], 1), 1)
            ok_map, n_off = mostly(err, 2e-3 if mode != 'Flame' else 5e-3)
            # (the light: rest + the band of its colour + the kick + the beat's flash)
            S_, _n = src_of(mo, 'spec_mix')
            u = at0['mx_u']
            band = iv['Low Band'] + (iv['High Band'] - iv['Low Band']) * u
            kk = max(float(at_t(K64['ch_kick'], fr)), 0.0)
            want = iv['Rest Light'] + iv['Light'] * level_np(S_, fr, band, iv) + iv['Kick Light'] * kk + \
                flash_np(iv, fr)
            ok_l, n_l = mostly(np.abs(at0['mx_lvl'] - want), 2e-3)
            same = co0.shape == co0b.shape and np.array_equal(co0, co0b)
            rep[mode] = (len(co0), int(iv['Points']), K, n_off, round(float(np.median(err)), 6), n_l, same,
                         bool(np.isfinite(co0).all()))
            good = good and len(co0) == int(iv['Points']) and ok_map and ok_l and same and np.isfinite(co0).all()
        res['info']['chaos'] = rep
        check('Chaos: each mode\'s cloud one more time through its maps is exactly the cloud at one more iteration - '
              'Clifford\'s x\' = sin(a y) + c cos(a x), y\' = sin(b x) + d cos(b y) with a and b at the shape\'s '
              'phase; the Julia cloud squared plus c the cloud before it (c on the cardioid at the phase); every flame '
              'point one of Neb Motion\'s three maps of its last place - and every point lit by the band of its '
              'colour, the kick and the beat\'s flash; the same frame twice the same cloud (points, wanted, '
              'iterations, off, median error, light off, same, finite: %s)' % '; '.join(
                  '%s %s' % kv for kv in rep.items()), good, rep)
    except Exception:
        res['errors'].append(('chaos', traceback.format_exc()))
        check('Chaos', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Automaton: the rules, generation by generation
    def epoch_np(fr, eb, stn):
        """(the epoch's first frame, the generations so far) at whole song frame fr, as the module finds them."""
        f0 = int(math.floor(fr + 0.0001))
        ep = math.floor(BAR[f0] / eb)
        k_ = 0
        while k_ < WINDOW - 1 and f0 - k_ - 1 >= 0 and math.floor(BAR[f0 - k_ - 1] / eb) == ep:
            k_ += 1
        f_ep = f0 - k_
        return f_ep, max(int(math.floor((float(at_t(BEAT, fr)) - BEAT[f_ep]) * stn + 0.0001)), 0)

    try:
        rep, good = {}, True
        for key, rule in AUTO.items():
            defaults.apply(key, sc)
            o, mo = mod_of('MX Automaton')
            W_, H_ = int(layers.get_input(mo, 'Columns')), int(layers.get_input(mo, 'Rows'))
            eb = int(layers.get_input(mo, 'Epoch Bars'))
            stn = float(layers.get_input(mo, 'Steps a Beat'))
            rn = int(layers.get_input(mo, 'Rule Number'))
            # (an epoch's start after the loud kick, and its first 70 frames)
            fr0 = FL - start
            ep0 = math.floor(BAR[fr0] / eb)
            fs = fr0
            while math.floor(BAR[fs] / eb) == ep0:
                fs += 1
            frames = list(range(fs, min(fs + 70, nk - 2)))
            # A: the kicks' drops off - every frame the seed run on, exactly
            layers.set_input(mo, 'Kick Drops', 0.0)
            s0, _l = cells_of(o, start + fs, W_, H_)
            f_ep, g0 = epoch_np(fs, eb, stn)
            st = {0: s0}
            off_a, gens_seen = 0, set()
            for fq in frames:
                _fe, g = epoch_np(fq, eb, stn)
                while max(st) < g:
                    st[max(st) + 1] = auto_step(st[max(st)], rule, rn)
                sq, _l = cells_of(o, start + fq, W_, H_)
                off_a += int((sq != st[g]).sum())
                gens_seen.add(g)
            # B: the kicks' drops on - each generation the one before it run on, the cells a kick dropped (in the
            # generation it landed in) all in one box
            layers.set_input(mo, 'Kick Drops', 1.0)
            last = {}
            for fq in frames:
                _fe, g = epoch_np(fq, eb, stn)
                last[g] = cells_of(o, start + fq, W_, H_)[0]
            acc = np.round(K64['ch_kick_acc'])
            kick_g = set()
            for fk in range(f_ep, frames[-1] + 1):
                if fk > 0 and acc[fk] > acc[fk - 1]:
                    kick_g.add(int(math.floor((BEAT[fk] - BEAT[f_ep]) * stn + 0.0001)))
            box = {'Life': 3, 'Brain': 2, 'Rule': 3}[rule]
            most = {'Life': 5, 'Brain': 4, 'Rule': 3}[rule]
            off_b, kicks_b, stray = 0, 0, []
            gs_ = sorted(last)
            for ga, gb in zip(gs_, gs_[1:]):
                if gb != ga + 1:
                    continue
                d_ = auto_step(last[ga], rule, rn) != last[gb]
                if gb in kick_g:
                    kicks_b += 1
                    if d_.sum() > most or not in_one_box(d_, box, W_, H_):
                        stray.append((gb, int(d_.sum())))
                else:
                    off_b += int(d_.sum())
            # C: the same frame again after others - the same cells
            sa = cells_of(o, start + frames[10], W_, H_)[0]
            cells_of(o, start + frames[40], W_, H_)
            sb = cells_of(o, start + frames[10], W_, H_)[0]
            rep[rule] = {'cells': W_ * H_, 'epoch from': f_ep, 'gens': len(gens_seen), 'off A': off_a, 'off B': off_b,
                         'kick gens': kicks_b, 'stray': stray[:3], 'again': bool(np.array_equal(sa, sb)),
                         'alive': int((s0 == 1).sum())}
            # (Rule's board printed full from the start: its top rows and bottom rows both alive)
            full = rule != 'Rule' or ((s0 == 1).sum() > 0.25 * W_ * H_ and (s0[:H_ // 4] == 1).mean() > 0.2 and
                                      (s0[-(H_ // 4):] == 1).mean() > 0.2)
            good = good and off_a == 0 and off_b == 0 and not stray and np.array_equal(sa, sb) and \
                len(gens_seen) > 20 and kicks_b > 0 and f_ep == fs and full
        res['info']['automaton'] = rep
        check('Automaton: from an epoch\'s start (found on the song\'s bars), every frame the seed run on exactly '
              'generation by generation - Life, Brian\'s Brain and Rule 30 as numpy runs them - at a generation every '
              '16th; with the kicks dropping in, each generation the one before it run on but for the cells a kick '
              'dropped, all in one box, only in the generation it landed in; the same frame the same cells after '
              'others; Rule 30\'s board already printed full at the epoch\'s start (%s)' % '; '.join(
                  '%s %s' % kv for kv in rep.items()), good, rep)
    except Exception:
        res['errors'].append(('automaton', traceback.format_exc()))
        check('Automaton', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ the Screen's time slip
    try:
        rep, good = {}, True
        for key in SLIP:
            defaults.apply(key, sc)
            o, mo = mod_of('MX Screen')
            hb = str(layers.get_input(mo, 'History By'))
            iv = inputs_of(mo, ('History', 'Now At', 'History Span', 'Slip Steps', 'Blocks', 'Slip Share', 'Re-roll',
                                'Width', 'Height', 'Columns', 'Rows'))
            sn = int(iv['Slip Steps'])
            out_ = {}
            for f in (FL, FL + 3):
                fr = float(f - start)
                co_, at_ = mesh_v(o, f, ('mx_', 'mxs_'))
                lag = at_['mxs_lag'].astype(np.float64)
                beat = float(at_t(BEAT, fr))
                back = beat - at_['mxs_bh'].astype(np.float64)
                ok_bh, n_bh = mostly(np.abs(back - iv['History'] * lag), 2e-3)
                rate = float(rate_np(BEAT, fr))
                fdh = fr - iv['History'] * lag / rate
                ok_k, n_k = mostly(np.abs(at_['mxs_kh'] - np.maximum(at_t(K64['ch_kick'], fdh), 0.0)), 2e-3)
                xy = at_['mxs_xy']
                if hb == 'Radial':
                    r = np.sqrt(xy[:, 0] ** 2 + xy[:, 1] ** 2) / (iv['Height'] * 0.5)
                    sh = np.clip((iv['Now At'] - (1.0 - r)) / iv['History Span'], 0.0, 1.0)
                    if sn > 0:
                        sh = np.minimum(np.floor(sh * (sn + 1)), sn) / sn
                    ok_lag, n_lag = mostly(np.abs(lag - sh), 2e-3, 0.01)
                    extra = {'lags': sorted(set(np.round(lag, 3).tolist()))[:6]}
                else:
                    faces = polys(o, f)
                    mixed = sum(1 for fc in faces if np.ptp(lag[fc]) > 1e-6)
                    nbx = max(round(iv['Blocks']), 1)
                    nby = max(round(nbx * iv['Height'] / iv['Width']), 1)
                    cen = np.array([xy[fc].mean(0) for fc in faces])
                    flag = np.array([lag[fc[0]] for fc in faces])
                    bx = np.floor((cen[:, 0] / iv['Width'] + 0.5) * nbx)
                    by = np.floor((cen[:, 1] / iv['Height'] + 0.5) * nby)
                    blocks = {}
                    for x_, y_, l_ in zip(bx, by, flag):
                        blocks.setdefault((x_, y_), set()).add(round(float(l_), 5))
                    one = all(len(v) == 1 for v in blocks.values())
                    lags = sorted({next(iter(v)) for v in blocks.values()})
                    share = sum(1 for v in blocks.values() if next(iter(v)) > 0) / max(len(blocks), 1)
                    ok_lag = mixed == 0 and one and set(lags) <= {0.0, 0.5, 1.0} and 0.15 < share < 0.65 and \
                        len(co_) > iv['Columns'] * iv['Rows']
                    n_lag = mixed
                    extra = {'blocks': len(blocks), 'slipped': round(share, 2), 'lags': lags, 'points': len(co_)}
                    out_['deal %d' % f] = {k_: next(iter(v)) for k_, v in blocks.items()}
                out_[f] = dict(extra, bh=n_bh, kh=n_k, lag=n_lag)
                good = good and ok_bh and ok_k and ok_lag
            if hb == 'Blocks':
                # (a beat later the blocks dealt again)
                fb_ = FL
                while math.floor(float(at_t(BEAT, fb_ - start))) == math.floor(float(at_t(BEAT, FL - start))):
                    fb_ += 1
                fr = float(fb_ - start)
                co_, at_ = mesh_v(o, fb_, ('mx_', 'mxs_'))
                faces = polys(o, fb_)
                xy = at_['mxs_xy']
                lag = at_['mxs_lag'].astype(np.float64)
                nbx = max(round(iv['Blocks']), 1)
                nby = max(round(nbx * iv['Height'] / iv['Width']), 1)
                deal2 = {}
                for fc in faces:
                    c_ = xy[fc].mean(0)
                    deal2[(math.floor((c_[0] / iv['Width'] + 0.5) * nbx), math.floor((c_[1] / iv['Height'] + 0.5) *
                                                                                    nby))] = round(float(lag[fc[0]]), 5)
                d1 = out_['deal %d' % FL]
                changed = sum(1 for k_ in d1 if k_ in deal2 and d1[k_] != deal2[k_])
                out_['re-dealt'] = changed
                good = good and changed > 3
                for k_ in [k_ for k_ in out_ if isinstance(k_, str) and k_.startswith('deal')]:
                    del out_[k_]
            rep[P[key][0]] = (hb, sn, out_)
        res['info']['slip'] = rep
        check('the Screen\'s time slip: every point\'s moment its lag\'s share of History beats ago and the song then; '
              'Radial - the lag by the distance from the middle (in whole steps on Echo Hex, smooth on Spiral Radar); '
              'Blocks - the grid split so no face spans two blocks, each block one lag (now, or one or two of Slip '
              'Steps\' steps back), about Slip Share of them slipped, dealt again a beat later (%s)' % rep, good, rep)
    except Exception:
        res['errors'].append(('slip', traceback.format_exc()))
        check('the time slip', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ the beat: the modules' light
    try:
        rep, good = {}, True
        for key in list(CHAOS) + list(AUTO):
            defaults.apply(key, sc)
            objs = list(layers.layer_objects())
            t0 = time.time()
            L = seen_light(objs, start, SYNC_N)
            lk, sh = beat_of(L, 0)
            rep[P[key][0]] = (lk, sh, round(time.time() - t0, 1))
            good = good and lk >= SYNC_MIN[0] and sh >= SYNC_MIN[1]
        res['info']['beat'] = rep
        check('the beat: the light of the six module patches as the camera sees it (from their geometry, %d frames) '
              'following the kick (correlation %g or more) with %g or more of its changes on the beat, like the ones '
              'kept (correlation, beat share, seconds: %s)' % (
                  SYNC_N, SYNC_MIN[0], SYNC_MIN[1], '; '.join('%s %s %s' % (k_, v[0], v[1]) for k_, v in rep.items())),
              good, rep)
    except Exception:
        res['errors'].append(('beat', traceback.format_exc()))
        check('the beat', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ the Screen's new pictures and the slips
    try:
        rep, good = {}, True
        for k in ['MD_TWISTER', 'MD_VECTORMON', 'MD_ARROWFIELD'] + list(SLIP):
            defaults.apply(k, sc)
            o, mo = mod_of('MX Screen')
            m = layers.get_input(mo, 'Material')
            nt_ = m.node_tree
            bad_l = [lk for lk in nt_.links if not lk.is_valid]
            outn = [n for n in nt_.nodes if n.bl_idname == 'ShaderNodeOutputMaterial']
            kind = m.get('mx_kind')
            knobs_ = [nm for nm, _l in surfaces_v54.TECH[kind] if materials.knob(m, nm) is not None]
            attrs = sorted(set(n.attribute_name for n in nt_.nodes if n.bl_idname == 'ShaderNodeAttribute'))
            rep[k] = (kind, len(nt_.nodes), len(knobs_), attrs)
            ok_ = not bad_l and len(outn) == 1 and len(knobs_) == len(surfaces_v54.TECH[kind]) and \
                set(attrs) <= SCREEN_ATTRS | HIST_ATTRS | SLIP_ATTRS and 'mxs_xy' in attrs and len(nt_.nodes) < 1500
            if k in SLIP:
                ok_ = ok_ and {'mxs_bh', 'mxs_lag', 'mxs_k'} <= set(attrs) and 'mxs_b' not in attrs
            else:
                ok_ = ok_ and not (set(attrs) & (HIST_ATTRS | SLIP_ATTRS))
            good = good and ok_
        check('the Screen\'s three new pictures and the three slips: each its surface on MX Screen, every link valid, '
              'its Technique\'s knobs in it, reading only what the Screen carries - the slips its values at each '
              'point\'s moment, the lag and the kick now, never now\'s beats; the pictures none of the History - '
              'under 1,500 nodes each (%s)' % '; '.join('%s %s: %d nodes' % (P[k_][0], v_[0], v_[1]) for k_, v_ in
                                                         rep.items()), good, rep)
        rep, good = {}, True
        defaults.apply('MD_SORTEDTRACES', sc)
        had = [it['type'] for it in fx.chain('master', 'visual') if not it.get('cc')]
        for k, (base, look, _ks) in SLIP.items():
            defaults.apply(k, sc)
            left = [it['type'] for it in fx.chain('master', 'visual') if not it.get('cc')]
            rep[k] = (sc.get('mx_look'), sc.get('mx_env'), left)
            good = good and sc.get('mx_look') == look and sc.get('mx_env') == P[base][4].get('env') and not left
        check('the slips each put their own Look on, in their favourite\'s room, with no screen-effects chain (a '
              'remix\'s %s taken off)' % ', '.join(had), good and bool(had), rep)
    except Exception:
        res['errors'].append(('screens', traceback.format_exc()))
        check('the Screen\'s pictures', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ a frame of each renders lit
    if WHAT == 'all':
        lums, clip, secs_ = {}, {}, {}
        for k in list(TABLE) + list(SLIP):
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
        check('a frame of each new preset renders lit, none blown out (mean %.3f to %.3f, %.1f %% clipped at most; '
              '%.1f to %.1f s at 20 %%)' % (min(lums.values()), max(lums.values()), 100 * max(clip.values() or [0]),
                                       min(secs_.values() or [0]), max(secs_.values() or [0])),
              len(lums) == len(TABLE) + len(SLIP) and not dark and not blown, dark, blown)
        save()

    # ------------------------------------------------------------------ saved with Life Bar on and opened again
    defaults.apply('MD_LIFEBAR', sc)
    o, _mo = mod_of('MX Automaton')
    n_before = mesh_at(o, FL)[3]
    s_before = cells_of(o, FL, 96, 54)[0]
    fp = os.path.join(OUT, 'v54_saved.blend')
    bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True)
    bpy.ops.wm.open_mainfile(filepath=fp, load_ui=False)
    sc = bpy.context.scene
    o, mo = mod_of('MX Automaton')
    m = layers.get_input(mo, 'Material') if mo is not None else None
    n_after = mesh_at(o, FL)[3] if o is not None else -1
    s_after = cells_of(o, FL, 96, 54)[0] if o is not None else None
    check('saved with Life Bar on and opened again: in the Cells surface, the same %d cells alive in the same %d '
          'faces, the rule still Life' % (int((s_before == 1).sum()), n_before),
          sc.get('mx_preset') == 'MD_LIFEBAR' and m is not None and m.get('mx_kind') == 'CELLS' and
          n_after == n_before == 96 * 54 and s_after is not None and np.array_equal(s_before, s_after) and
          str(layers.get_input(mo, 'Rule')) == 'Life' and mo.node_group.get('mx_version') == 1, n_after)
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
save()
n_ok = sum(1 for v in res['checks'].values() if v)
log('DONE %d/%d errors %d' % (n_ok, len(res['checks']), len(res['errors'])))
