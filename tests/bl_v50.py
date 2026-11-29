"""v50 (round 22): Modular - two modules, the Cloner and the Screen, and eleven presets made of them and of Mixxer's
own pieces; Clockwork and Strandbeest dropped, the Iris Wall bare, the Press Line built heavy; and ten Visual FX in
fifteen new Color Corrections: screens and glitches.

  the batch: the eleven Modular presets last (the eight patches, then the three remixes), 451 in all; the Song
    Machines without the two dropped (their Looks off the panel, their pieces kept); the eight Looks in a Modular
    section with their kinds, icons and cameras; the two styles; the five new surfaces and Press Line's new knobs, no
    knob a colour in one surface and a number in another
  the groups: MX Cloner and MX Screen (1), MX PressLine (2, its Industrial Detail a group of its own), MX IrisWall (3)
    build, every link valid, nothing simulated; the changed machines' new knobs at round 21's by default, and with
    them so the machines are exactly round 21's, point for point (built from tests/ref)
  each new and changed preset applies: its surfaces, no NaN, every driver simple, Preset Settings and Its Technique
  the modules at work against numpy: Cube Wave's every column as tall as its drive; Twist Tunnel's every frame at its
    depth, turned and sized; Phase Rings' every bead round its ring; Tile Turn's every tile turned, shrunk and lifted;
    the Screen carrying the song exactly
  Press Line's Industrial Detail in every material, a press off taking its pieces, the stack lights lit by the strikes;
    the Iris Wall just the lenses, nothing glowing
  the remixes put on their favourite with its chain, the next preset takes it off
  the Color Corrections: the ten new Visual FX build, the Screens and Glitches kinds (80 in nine kinds), one at a time
    last on the Stereo Out; each new one renders and changes the picture
  a frame of each renders lit, none blown out; saved with a module on and opened again

Blender -b --factory-startup --python bl_v50.py -- <src> <analysis_dir> <out_dir> [all|norender]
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
N_PRESETS = 498                 # (v49's 442, less Clockwork and Strandbeest, and the eleven Modular presets; v51:
#                                 Tile Turn dropped, eight more patches and four remixes; v52, v53, v54: twelve more each)
DROPPED51 = ('MD_TILETURN',)    # (v51, round 23: dropped on the Modular 1 page - its Look off the panel, kept)
DROPPED_CC51 = ('CC_EPAPERCOLOUR', 'CC_CRACKED')     # (v51: off the lists, their chains kept)
GROUP = 'Modular'
TAU = 2.0 * math.pi
HALF_PI = 0.5 * math.pi
SM_KEPT = ('SM_STEPCITY', 'SM_STEMRANGES', 'SM_SUMINAGASHI', 'SM_STEREOWINGS', 'SM_FERROBASS', 'SM_STEMRIVER',
           'SM_SOUNDKNOTS', 'SM_KICKSUNFLOWER', 'SM_SUMIPAPER', 'SM_MORPHOWINGS', 'SM_STEMTUNNEL', 'SM_EVENTHORIZON',
           'SM_KINETICRAIN', 'SM_WAVETUNNEL', 'SM_LASERKNOTS', 'SM_FERROSPHERE', 'SM_GLASSWING', 'SM_GOLDINK',
           'SM_PENDULUMWAVE', 'SM_BEATCUBE', 'SM_BEATLASERS', 'SM_KNOTTURNS', 'SM_PULSESPHERE', 'SM_CLOCKSPHERE',
           'SM_FLIPWALL', 'SM_RIPPLETANK', 'SM_HARMONOGRAPH', 'SM_IRISWALL', 'SM_GIMBAL', 'SM_PRESSLINE',
           'SM_MUSICBOX', 'SM_WAVEMACHINE', 'SM_HARMONOBAR', 'SM_HARMONO2BAR')
# each new patch: its Look, its layers' surfaces, its room
TABLE = {
    'MD_CUBEWAVE': ('CUBE_WAVE', ['CLONE'], 'SM_STRIPS'),
    'MD_TWISTTUNNEL': ('TWIST_TUNNEL', ['CLONE'], 'SM_BLACKBOX'),
    'MD_PHASERINGS': ('PHASE_RINGS', ['CLONE'], 'SM_BLACKBOX'),
    'MD_TILETURN': ('TILE_TURN', ['CLONE'], 'SM_DISPLAY'),
    'MD_PLASMALINES': ('PLASMA_LINES', ['PLASMALINES'], 'SM_BLACKBOX'),
    'MD_MOIRE': ('MOIRE', ['MOIRE'], 'SM_BLACKBOX'),
    'MD_VIDEOSYNTH': ('VIDEO_SYNTH', ['VIDSYNTH'], 'SM_BLACKBOX'),
    'MD_RASTERBARS': ('RASTER_BARS', ['RASTERBARS'], 'SM_BLACKBOX'),
}
# each remix: the favourite it is, the screen-effects chain it adds
REMIX = {'MD_MOSHCORNERS': ('DK_RINGCORNERS', 'MOSH_BAR'),
         'MD_SORTEDCORONA': ('IM_CORONABURST', 'SORT_HITS'),
         'MD_EINKHARMONO': ('SM_HARMONOBAR', 'EINK_DRAW')}
CHANGED = {'SM_IRISWALL': ('IRIS_WALL', ['IRIS'], 'SM_VOID'),
           'SM_PRESSLINE': ('PRESS_LINE', ['PRESSLINE'], 'SM_FACTORY')}
GROUPS = {'MX Cloner': 4, 'MX Screen': 3, 'MX PressLine': 2, 'MX IrisWall': 3}   # (the Cloner: v51 2, v52 3, v53 4;
#                                                                                  the Screen: v53 2, v54 3)
SURFACES = ('CLONE', 'PLASMALINES', 'MOIRE', 'VIDSYNTH', 'RASTERBARS')
# (the changed machines' new knobs at round 21's: the machine exactly as it was)
NEW_OFF = {'MX PressLine': (('Industrial Detail', False),), 'MX IrisWall': (('Back Light', True),)}
NEWFX = ('lcd', 'eink', 'plasma_panel', 'led_board', 'cracked', 'jpeg', 'datamosh', 'bitcrush', 'pixel_sort', 'corrupt')
SCREENS = ['CC_LAPTOP', 'CC_EINK', 'CC_EINKSKETCH', 'CC_EPAPERCOLOUR', 'CC_PLASMATV', 'CC_STADIUM', 'CC_LEDSIGN',
           'CC_CRACKED']
GLITCHES = ['CC_JPEG', 'CC_DEEPFRIED', 'CC_DATAMOSH', 'CC_BITCRUSH', 'CC_PIXELSORT', 'CC_CORRUPT', 'CC_GLITCHPOP']


def log(*a):
    print('MXV50', *a, flush=True)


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
    """The round-21 group built beside the current one (as '<name> R21'), the current left as it was."""
    cur = bpy.data.node_groups.get(name)
    if cur is not None:
        cur.name = name + ' CUR'
    t = builder()
    t.name = name + ' R21'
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
    from mixxer import adjust, bake, defaults, fx, kinds, vfx, vfxpresets
    from mixxer.viz import groups, layers, rigs, materials, surfaces, surfaces_v43, surfaces_v44, surfaces_v45
    from mixxer.viz import surfaces_v46, surfaces_v47, surfaces_v48, surfaces_v49, surfaces_v50
    from mixxer.viz import groups_v48, groups_v49, groups_v50, looks_v48, looks_v49, looks_v50  # noqa: F401
    from mixxer.viz import scene as stage
    P = defaults.PRESETS
    icons = set(bpy.types.UILayout.bl_rna.functions['label'].parameters['icon'].enum_items.keys())

    # ================================================================== the batch
    md = [k for k in defaults.ORDER if P[k][1] == GROUP]
    sm = [k for k in defaults.ORDER if P[k][1] == 'Song Machines']
    bad = []
    for k, (look, _ks, room) in [(k_, v_) for k_, v_ in TABLE.items() if k_ not in DROPPED51] + list(CHANGED.items()):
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
    check('%d Modular presets in their group, last - the eight patches of the two modules, then the three remixes; %d '
          'presets in all (Clockwork and Strandbeest gone); each patch of its Look\'s kind and lit by its room, each '
          'remix its favourite with a screen-effects chain' % (len(md), len(P)),
          [k for k in md if k in TABLE or k in REMIX] == [k for k in TABLE if k not in DROPPED51] + list(REMIX) and
          len(P) == N_PRESETS and defaults.ARTISTS[-1] == GROUP and 'MD_TILETURN' not in P and
          [g for g, _k in defaults.GROUPS][-1] == GROUP and dict(defaults.GROUPS)[GROUP] == md and not bad, bad[:3], md)
    check('the Song Machines without Clockwork and Strandbeest (%d), their Looks off the panel but still there, '
          'their groups, surfaces and rooms kept' % len(sm),
          sm == list(SM_KEPT) and 'SM_CLOCKWORK' not in P and 'SM_STRANDBEEST' not in P and
          looks_v49.DROPPED == ('CLOCKWORK', 'STRANDBEEST') and
          all(k in layers.LOOKS and k not in dict(layers.LOOK_GROUPS).get('Song Machines', []) for k in
              looks_v49.DROPPED) and 'MX Clockwork' in groups.BUILDERS and 'MX Strandbeest' in groups.BUILDERS and
          'CLOCKWORK' in surfaces.BUILDERS and 'SM_BEACH' in rigs.RIGS, sm[-6:])
    lg = dict(layers.LOOK_GROUPS)
    looks = [TABLE[k][0] for k in TABLE]
    shown50 = [TABLE[k][0] for k in TABLE if k not in DROPPED51]      # (v51: Tile Turn off the panel, kept)
    check('the eight Looks in a Modular section, last, each with its icon, kind and camera band; the screens kept in '
          'front by their camera fronts (v51: Tile Turn off the panel, still there; v51\'s after them)',
          looks_v50.NEW == shown50 and lg.get(GROUP)[:len(shown50)] == shown50 and 'TILE_TURN' in layers.LOOKS and [t for t, _k in layers.LOOK_GROUPS][-1] == GROUP and
          all(k in layers.LOOKS and layers.LOOKS[k][2] in icons and k in layers.CAM_BAND and k in kinds.LOOK_KIND
              for k in looks) and all(layers.CAM_FRONT.get(k) == 8 for k in looks[4:]),
          [k for k in looks if k not in layers.LOOKS], lg.get(GROUP))
    check('the two styles (CLONER, SCREEN), each its module\'s group',
          layers.STYLES.get('CLONER', (None,))[0] == 'MX Cloner' and layers.STYLES.get('SCREEN', (None,))[0] ==
          'MX Screen')
    ids = [k for k, _l, _d in kinds.KINDS]
    pk = {k: kinds.preset_kind(k) for k in P}
    check('every preset (%d) is of a kind; the kinds\' groups hold them all once' % len(pk),
          all(v in ids for v in pk.values()) and sum(len(ks_) for _l, ks_ in kinds.preset_groups()) == len(P))
    names_c = tuple(adjust.COLOR_KNOBS) + tuple(n for n in surfaces.EXTRA_COLORS if n[0] not in dict(adjust.COLOR_KNOBS))
    names_v = [n for n, _l in surfaces.EXTRA_VALUES]
    clash, built, failed = [], 0, []
    for kind in list(surfaces.BUILDERS):
        try:
            m = surfaces.make(kind, 'T50 ' + kind)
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
    check('the five new surfaces registered (%s), with labels and their knobs for Its Technique; Press Line\'s with '
          'its new knobs; all %d surfaces build, no knob a colour in one and a number in another' % (
              ', '.join(SURFACES), built),
          all(k in surfaces.BUILDERS and k in surfaces.LABEL for k in SURFACES) and
          sorted(surfaces_v50.TECH) == sorted(SURFACES) and
          [n for n, _l in surfaces_v49.TECH['PRESSLINE']] == ['MX Belt Stripes', 'MX Grime', 'MX Lamp Light'] and
          not clash and not failed, clash[:4], failed[:3])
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
            check('%s: builds (%d nodes, %.1f s), every link valid, every menu with its choices, nothing simulated; '
                  'version %s' % (name, len(t.nodes), res['timing']['build ' + name], v_),
                  not bl_ and not nomenu and not sim and v_ == ver and t.get('mx_version') == ver, bl_[:3], nomenu[:3],
                  sim[:2])
        except Exception:
            res['errors'].append((name, traceback.format_exc()))
            check('%s: builds' % name, False, traceback.format_exc()[-300:])
    kit = bpy.data.node_groups.get('MX PressLine Kit')
    pl = bpy.data.node_groups.get('MX PressLine')
    kn_ = [n for n in pl.nodes if n.bl_idname == 'GeometryNodeGroup'] if pl else []
    check('MX PressLine\'s Industrial Detail a group of its own (MX PressLine Kit, %d nodes) used in it once, every '
          'link valid' % (len(kit.nodes) if kit else 0),
          kit is not None and len(kn_) == 1 and kn_[0].node_tree == kit and kit.get('mx_version') == 2 and
          not [lk for lk in kit.links if not lk.is_valid])
    dflt = {(g_, n): iface_default(bpy.data.node_groups[g_], n) for g_, ns in NEW_OFF.items() for n, _v in ns}
    check('the changed machines\' new knobs at round 21\'s by default (%s)' % ', '.join(
          '%s %s' % (n, v) for (_g, n), v in dflt.items()),
          all(v == want for (g_, n), v in dflt.items() for n2, want in NEW_OFF[g_] if n2 == n))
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

    # ------------------------------------------------------------------ the new knobs at round 21's: its machines
    R48 = ref_module('groups_v48_r21.py')
    R49 = ref_module('groups_v49_r21.py')
    refs = {'MX PressLine': build_ref('MX PressLine', R49.build_press_line),
            'MX IrisWall': build_ref('MX IrisWall', R48.build_iris_wall)}
    check('round 21\'s Press Line and Iris Wall built from their own files beside this round\'s (versions 1 and 2, '
          'not in use)', refs['MX PressLine'].get('mx_version') == 1 and refs['MX IrisWall'].get('mx_version') == 2 and
          all(t_.users == 0 for t_ in refs.values()) and bpy.data.node_groups['MX PressLine'].get('mx_version') == 2 and
          bpy.data.node_groups['MX IrisWall'].get('mx_version') == 3,
          {n_: (t_.name, t_.get('mx_version'), t_.users) for n_, t_ in refs.items()})
    for key, gname in (('SM_PRESSLINE', 'MX PressLine'), ('SM_IRISWALL', 'MX IrisWall')):
        try:
            defaults.apply(key, sc)
            o, mo = mod_of(gname)
            for nm, v in NEW_OFF[gname]:
                layers.set_input(mo, nm, v)
            o.update_tag()
            o2, m2 = twin(o, refs[gname])
            same, why = [], []
            for f in (F12, FL, FL + 7):
                ok_, w_ = same_mesh(mesh_v(o, f), mesh_v(o2, f))
                same.append(ok_)
                why.append(w_)
            bpy.data.objects.remove(o2)
            check('%s with its new knob at round 21\'s (%s): exactly round 21\'s machine, every point and attribute at '
                  'three frames' % (P[key][0], ', '.join('%s %s' % nv for nv in NEW_OFF[gname])), all(same), why)
        except Exception:
            res['errors'].append((key, traceback.format_exc()))
            check('%s against round 21' % key, False, traceback.format_exc()[-400:])
        save()

    # ------------------------------------------------------------------ each new and changed preset in turn
    tech = dict(surfaces_v43.TECH, **surfaces_v44.TECH)
    for tm in (surfaces_v45.TECH, surfaces_v46.TECH, surfaces_v47.TECH, surfaces_v48.TECH, surfaces_v49.TECH,
               surfaces_v50.TECH):
        tech.update(tm)
    for k, (look, kinds_want, _room) in [(k_, v_) for k_, v_ in TABLE.items() if k_ not in DROPPED51] + \
            list(CHANGED.items()):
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

    def cloner_state(mo_, fr, d_, k_, copy_=0.0):
        """The Cloner's sums for clones at distance d_, index k_ (numpy), at song frame fr: the moment, level,
        drive, turn, mid and the phase's bars."""
        iv = inputs_of(mo_, ('Delay', 'Trail Step', 'Low Band', 'High Band', 'Curve', 'Gain', 'Snap', 'Base',
                             'Spectrum', 'Wave', 'Waves a Beat', 'Wave Bass', 'Ripple', 'Snare Ripple', 'Turn',
                             'Turns a Beat', 'Turn Ease', 'Turn Snap', 'Turn Shrink', 'Phase Turns', 'Phase Step',
                             'Phrase Bars', 'Beat Step'))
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

    # ------------------------------------------------------------------ Cube Wave: every column as tall as its drive
    try:
        defaults.apply('MD_CUBEWAVE', sc)
        o, mo = mod_of('MX Cloner')
        nx, ny = int(layers.get_input(mo, 'Count')), int(layers.get_input(mo, 'Count 2'))
        sp_ = float(layers.get_input(mo, 'Spacing'))
        H0 = float(layers.get_input(mo, 'Height'))
        i_ = np.arange(nx * ny)
        gx = (np.mod(i_, nx) - (nx - 1) * 0.5) * sp_
        gy = (np.floor(i_ / nx) - (ny - 1) * 0.5) * sp_
        gd = np.hypot(gx, gy)
        gu = gd / max(0.5 * sp_ * math.hypot(nx - 1, ny - 1), 0.001)
        rep, good = {}, True
        for f in (FL, FL + 3, start + int(later[2]) if len(later) > 2 else FL + 9):
            fr = float(f - start)
            iv, S_, bd, fd = cloner_state(mo, fr, gd, i_)
            lv, D, theta, mid = cloner_drive(iv, S_, bd, fd, np.clip(gu, 0.0, 1.0))
            co, at_ = mesh_v(o, f)
            cm = at_['mx_part'] < 0.5
            cols = co[cm].reshape(nx * ny, 8, 3)
            top = cols[:, :, 2].max(axis=1)
            cxy = cols[:, :, :2].mean(axis=1)
            err_h = np.abs(top - (H0 + np.maximum(D, 0.001)))
            e_xy = float(np.abs(cxy - np.stack([gx, gy], axis=1)).max())
            lvm = at_['mx_val'][cm].reshape(nx * ny, 8)[:, 0]
            err_lv = np.abs(lvm - lv)
            ok_h, nb_h = mostly(err_h, 2e-3)
            ok_l, nb_l = mostly(err_lv, 2e-3)
            rep[f] = (round(float(np.median(err_h)), 6), nb_h, round(e_xy, 6), nb_l, round(float(D.min()), 3),
                      round(float(D.max()), 3))
            good = good and ok_h and ok_l and e_xy < 1e-4
        res['info']['cubewave'] = rep
        check('Cube Wave: every one of its %d columns where the grid puts it and as tall as its drive worked out here - '
              'its band (by its distance out, snapped to the 16th) at its moment a third of a beat a metre later, the '
              'wave on the beat and the kick racing out - at three frames (median height error, columns off, place '
              'error, levels off, drive range)' % (nx * ny), good, rep)
    except Exception:
        res['errors'].append(('cubewave', traceback.format_exc()))
        check('Cube Wave at work', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Twist Tunnel: every frame's turn and depth
    try:
        defaults.apply('MD_TWISTTUNNEL', sc)
        o, mo = mod_of('MX Cloner')
        K = int(layers.get_input(mo, 'Count'))
        sp_ = float(layers.get_input(mo, 'Spacing'))
        size = float(layers.get_input(mo, 'Size'))
        fly = float(layers.get_input(mo, 'Fly'))
        twist = float(layers.get_input(mo, 'Twist'))
        H0 = float(layers.get_input(mo, 'Height'))
        k_ = np.arange(K, dtype=np.float64)
        rep, good = {}, True
        for f in (FL, FL + 4, start + int(later[1]) + 2 if len(later) > 1 else FL + 7):
            fr = float(f - start)
            beat_now = float(at_t(BEAT, fr))
            s_ = np.mod(k_ * sp_ - fly * beat_now * sp_, K * sp_)
            iv, S_, bd, fd = cloner_state(mo, fr, s_, k_)
            lv, D, theta, mid = cloner_drive(iv, S_, bd, fd, s_ / (K * sp_))
            co, at_ = mesh_v(o, f)
            cm = at_['mx_part'] < 0.5
            fv = co[cm].reshape(K, -1, 3)
            cen = fv.mean(axis=1)
            rel = fv - cen[:, None, :]
            far = np.argmax(np.hypot(rel[:, :, 0], rel[:, :, 2]), axis=1)
            cx_, cz_ = rel[np.arange(K), far, 0], rel[np.arange(K), far, 2]
            got = np.mod(np.arctan2(cz_, cx_), HALF_PI)
            ey = twist * k_ + theta
            # (Euler y turns x toward -z: the corner at +45 deg in x-z lands at 45 deg - ey)
            want = np.mod(math.pi / 4.0 - ey, HALF_PI)
            dang = np.abs(np.mod(got - want + math.pi / 4.0, HALF_PI) - math.pi / 4.0)
            wf = 1.0 - float(layers.get_input(mo, 'Turn Shrink')) * mid
            ratio = np.hypot(cx_, cz_) / (wf * np.maximum(D, 0.001))      # (the corner's reach at scale 1)
            r_med = float(np.median(ratio))
            ok_d, nb_d = mostly(np.abs(cen[:, 1] - s_), 1e-3)
            ok_a, nb_a = mostly(dang, 2e-3)
            ok_s, nb_s = mostly(np.abs(ratio / r_med - 1.0), 1e-3)
            # (a frame's outer corner at scale 1: S / sqrt 2 + T / 2 with Blender's unmitred corners, (S + T) / sqrt 2
            # mitred)
            thick = float(layers.get_input(mo, 'Thickness'))
            unit = min(abs(r_med - (size / math.sqrt(2.0) + 0.5 * thick)), abs(r_med - (size + thick) / math.sqrt(2.0)))
            rep[f] = (nb_d, nb_a, nb_s, round(r_med, 5), round(float(np.abs(cen[:, 2] - H0).max()), 6))
            good = good and ok_d and ok_a and ok_s and unit < 2e-3 and float(np.abs(cen[:, 2] - H0).max()) < 1e-4
        res['info']['twisttunnel'] = rep
        check('Twist Tunnel: every one of its %d frames at its depth as it flies (half a frame a beat) and turned as worked '
              'out here - a quarter a beat at its moment an eighth of a beat a metre down the tunnel, eased from the '
              'beat, plus its twist - and as big as its drive (the kick racing down it) (frames off in depth, turn, '
              'size; corner reach; height error)' % K, good, rep)
    except Exception:
        res['errors'].append(('twisttunnel', traceback.format_exc()))
        check('Twist Tunnel at work', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Phase Rings: every bead round its ring
    try:
        defaults.apply('MD_PHASERINGS', sc)
        o, mo = mod_of('MX Cloner')
        K = int(layers.get_input(mo, 'Count'))
        T = int(layers.get_input(mo, 'Trail')) + 1
        sp_ = float(layers.get_input(mo, 'Spacing'))
        R0 = float(layers.get_input(mo, 'Inner Radius'))
        H0 = float(layers.get_input(mo, 'Height'))
        n_dot = 42                                          # (an ico sphere, two subdivisions)
        k_ = np.repeat(np.arange(K, dtype=np.float64), T)
        c_ = np.tile(np.arange(T, dtype=np.float64), K)
        rad = R0 + k_ * sp_
        rep, good = {}, True
        for f in (FL, FL + 5, start + int(later[3]) if len(later) > 3 else FL + 11):
            fr = float(f - start)
            iv, S_, bd, fd = cloner_state(mo, fr, rad, k_, c_)
            bar_d = at_t(BAR, fd)
            bar_step = (np.floor(bar_d * 4.0) + snap_np(frac(bar_d * 4.0) / max(iv['Turn Ease'], 0.01),
                                                         iv['Turn Snap'])) / 4.0
            bars = bar_d + iv['Beat Step'] * (bar_step - bar_d)
            turns = (iv['Phase Turns'] + k_ * iv['Phase Step']) * bars / max(iv['Phrase Bars'], 0.01)
            lv, D, theta, mid = cloner_drive(iv, S_, bd, fd, np.clip(k_ / max(K - 1, 1), 0.0, 1.0))
            ang = frac(turns) * TAU + theta
            rr = rad + float(layers.get_input(mo, 'Push')) * (D - iv['Base'])
            co, at_ = mesh_v(o, f)
            cm = at_['mx_part'] < 0.5
            dots = co[cm].reshape(K * T, n_dot, 3).mean(axis=1)
            want = np.stack([rr * np.cos(ang), np.zeros_like(rr), H0 + rr * np.sin(ang)], axis=1)
            err = np.abs(dots - want).max(axis=1)
            e_all = float(err.max())
            e_head = float(err[c_ == 0].max())
            spread = float(np.ptp(np.mod(ang[c_ == 0] + math.pi, TAU)))
            rep[f] = (round(e_head, 5), round(e_all, 5), round(float(frac(bar_d[0] / 8.0)), 3))
            good = good and e_all < 2e-3
        res['info']['phaserings'] = rep
        check('Phase Rings: every bead of its %d rings (and its %d trail copies) round its ring as worked out here - ring k '
              '(1 + k) turns a phrase of eight bars, the copies where it was a twentieth of a beat apart' % (K, T - 1),
              good, rep)
    except Exception:
        res['errors'].append(('phaserings', traceback.format_exc()))
        check('Phase Rings at work', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Tile Turn: every tile's turn and lift
    try:
        layers.apply_look('TILE_TURN')                   # (v51: its preset dropped, its Look kept)
        o, mo = mod_of('MX Cloner')
        nx, ny = int(layers.get_input(mo, 'Count')), int(layers.get_input(mo, 'Count 2'))
        sp_ = float(layers.get_input(mo, 'Spacing'))
        size = float(layers.get_input(mo, 'Size'))
        H0 = float(layers.get_input(mo, 'Height'))
        tlift = float(layers.get_input(mo, 'Turn Lift'))
        i_ = np.arange(nx * ny)
        gx = (np.mod(i_, nx) - (nx - 1) * 0.5) * sp_
        gy = (np.floor(i_ / nx) - (ny - 1) * 0.5) * sp_
        gd = np.hypot(gx, gy)
        gu = gd / max(0.5 * sp_ * math.hypot(nx - 1, ny - 1), 0.001)
        rep, good = {}, True
        for f in (FL, FL + 2, FL + 5):
            fr = float(f - start)
            iv, S_, bd, fd = cloner_state(mo, fr, gd, i_)
            lv, D, theta, mid = cloner_drive(iv, S_, bd, fd, np.clip(gu, 0.0, 1.0))
            co, at_ = mesh_v(o, f)
            cm = at_['mx_part'] < 0.5
            tv = co[cm].reshape(nx * ny, 8, 3)
            cen = tv.mean(axis=1)
            rel = tv[:, :, :2] - cen[:, None, :2]
            ang_ = np.mod(np.arctan2(rel[:, :, 1], rel[:, :, 0]) - math.pi / 4.0, HALF_PI)
            got = ang_[:, 0]
            want = np.mod(theta, HALF_PI)
            dang = np.abs(np.mod(got - want + math.pi / 4.0, HALF_PI) - math.pi / 4.0)
            wf = 1.0 - iv['Turn Shrink'] * mid
            half = np.hypot(rel[:, 0, 0], rel[:, 0, 1]) / math.sqrt(2.0)
            ok_a, nb_a = mostly(dang, 2e-3)
            ok_s, nb_s = mostly(np.abs(half - 0.5 * size * wf), 1e-3)
            ok_z, nb_z = mostly(np.abs(cen[:, 2] - (H0 + tlift * mid + np.maximum(D, 0.001))), 1e-3)
            turning = int((mid > 0.05).sum())
            rep[f] = (nb_a, nb_s, nb_z, turning)
            good = good and ok_a and ok_s and ok_z
        res['info']['tileturn'] = rep
        check('Tile Turn: every one of its %d tiles turned, shrunk and lifted as worked out here - a quarter on every '
              'beat at its moment a sixth of a beat a metre out from the middle, eased from the beat, shrinking and '
              'rising half way through (tiles off in turn, size, height; tiles turning)' % (nx * ny), good, rep)
    except Exception:
        res['errors'].append(('tileturn', traceback.format_exc()))
        check('Tile Turn at work', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ the Screen: the song it carries
    try:
        defaults.apply('MD_PLASMALINES', sc)
        o, mo = mod_of('MX Screen')
        iv = inputs_of(mo, ('Width', 'Height', 'Columns', 'Rows', 'Low Band', 'High Band', 'Curve', 'Gain', 'Tick Ease',
                            'Tick Snap'))
        S_, srcn = src_of(mo, 'spec_mix')
        rep, good = {}, True
        for f in (FL, FL + 3):
            fr = float(f - start)
            co, at_ = mesh_v(o, f, ('mx_', 'mxs_'))
            beat = float(at_t(BEAT, fr))
            tick = math.floor(beat) + float(snap_np(frac(beat) / iv['Tick Ease'], iv['Tick Snap']))
            want = {'mxs_b': beat, 'mxs_tk': tick, 'mxs_bar': float(at_t(BAR, fr)), 'mxs_t': fr / fps,
                    'mxs_k': max(float(at_t(kick.astype(np.float64), fr)), 0.0),
                    'mxs_bass': min(max(float(at_t(CH['ch_bass'].astype(np.float64), fr)), 0.0), 1.5)}
            errs = {n: float(np.abs(at_[n] - v).max()) for n, v in want.items()}
            u_ = at_['mx_u']
            band = iv['Low Band'] + (iv['High Band'] - iv['Low Band']) * u_
            e16 = float(snap_np(frac(beat * 4.0) / 0.6, 1.0))
            lvp = level_np(S_, sixteenth_np(BEAT, fr, 1.0), band, iv)
            lvc = level_np(S_, sixteenth_np(BEAT, fr), band, iv)
            e_lv = float(np.abs(at_['mx_lvl'] - (lvp + e16 * (lvc - lvp))).max())
            ext = np.ptp(co, axis=0)
            rep[f] = ({n: round(v, 6) for n, v in errs.items()}, round(e_lv, 5), [round(float(x), 3) for x in ext])
            good = good and all(v < 2e-3 for v in errs.values()) and e_lv < 2e-3 and abs(ext[0] - iv['Width']) < 1e-4 \
                and abs(ext[2] - iv['Height']) < 1e-4 and ext[1] < 1e-5
        res['info']['screen'] = rep
        check('the Screen: a flat %g x %g m screen facing the camera carrying the song exactly - the beat, the beat '
              'stepped, the bar, the seconds, the kick and the bass - and the spectrum across it (%s), each column '
              'snapped to its band on the 16th' % (iv['Width'], iv['Height'], srcn), good, rep)
    except Exception:
        res['errors'].append(('screen', traceback.format_exc()))
        check('the Screen at work', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Press Line built heavy; Iris Wall bare
    try:
        defaults.apply('SM_PRESSLINE', sc)
        o, mo = mod_of('MX PressLine')
        co, at_ = mesh_v(o, FL)
        inds = sorted(set(int(round(float(x))) for x in at_.get('mx_ind', np.zeros(1))))
        n_on = len(co)
        layers.set_input(mo, 'Kick Press', False)
        o.update_tag()
        co2, at2 = mesh_v(o, FL)
        layers.set_input(mo, 'Kick Press', True)
        layers.set_input(mo, 'Industrial Detail', False)
        o.update_tag()
        co3, _a3 = mesh_v(o, FL)
        layers.set_input(mo, 'Industrial Detail', True)
        o.update_tag()
        lamp = (np.abs(at_['mx_part'] - 5.0) < 0.1) & (np.abs(at_['mx_u'] - 0.5) < 0.01)
        amber = sorted(set(round(float(x), 3) for x in at_['mx_lvl'][lamp] if abs(float(x) - 0.9) > 1e-3))
        check('Press Line built heavy (Industrial Detail on in its Look): %d points against round 21\'s %d, in every '
              'material (%s); a press switched off takes its pieces with it (%d fewer); the stack lights\' amber lit by '
              'the strikes (%s)' % (n_on, len(co3), inds, n_on - len(co2), amber[:4]),
              inds == [0, 1, 2, 3, 4, 5, 6, 7] and n_on > 2.5 * len(co3) and n_on - len(co2) > 1500 and
              len(amber) >= 2 and max(amber) > 0.3 and min(amber) > 0.039)
        defaults.apply('SM_IRISWALL', sc)
        o, mo = mod_of('MX IrisWall')
        co, at_ = mesh_v(o, FL)
        parts_ = sorted(set(int(round(float(x))) for x in at_['mx_part']))
        mat = layers.get_input(mo, 'Material')
        kn_g = materials.knob(mat, 'MX Glow')
        glow = float(kn_g.default_value) if kn_g is not None else -1.0
        check('Iris Wall just the lenses: no faceplate (part 1) and no light behind (part 2) - parts %s - and nothing '
              'glowing (Glow %g, Light Glow and Ring Flash 0)' % (parts_, glow),
              1 not in parts_ and 2 not in parts_ and 0 in parts_ and 4 in parts_ and glow == 0.0 and
              float(layers.get_input(mo, 'Light Glow')) == 0.0 and float(layers.get_input(mo, 'Ring Flash')) == 0.0)
    except Exception:
        res['errors'].append(('pressline_iris', traceback.format_exc()))
        check('Press Line and Iris Wall', False, traceback.format_exc()[-400:])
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
        defaults.apply('MD_CUBEWAVE', sc)
        left = [it['type'] for it in fx.chain('master', 'visual') if not it.get('cc')]
        check('the three remixes each put their favourite on with its chain of screen effects (%s); the next preset '
              'without one takes it off (%s left)' % ('; '.join('%s: %s' % (P[k][0], ', '.join(v[0])) for k, v in
                                                             rep.items()), left), good and not left, rep)
    except Exception:
        res['errors'].append(('remix', traceback.format_exc()))
        check('the remixes', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ the Color Corrections, round 4: screens, glitches
    try:
        reg = all(k in vfx.VFX and k in vfx.BUILD and k in vfx.ORDER for k in NEWFX)
        cats = {}
        for k in vfx.ORDER:
            cats.setdefault(vfx.VFX[k]['cat'], []).append(k)
        bad_g, nodes_g = [], {}
        for k in NEWFX:
            try:
                nt = vfx.build_group('T50%s' % k, k)
                nodes_g[k] = len(nt.nodes)
                if any(not lk.is_valid for lk in nt.links) or not nt.nodes:
                    bad_g.append(k)
                bpy.data.node_groups.remove(nt)
            except Exception:
                bad_g.append((k, traceback.format_exc()[-200:]))
        check('the ten new Visual FX registered and each builds its compositor group, every link valid (%s); the five '
              'screens in a new Screens category, the glitches with the others' % nodes_g,
              reg and not bad_g and 'Screens' in vfx.CATS and cats.get('Screens') == list(NEWFX[:5]) and
              all(vfx.VFX[k]['cat'] == 'Glitch' for k in NEWFX[5:]), bad_g, cats.get('Screens'))
        CCK = vfxpresets.CC_ORDER
        bad_p = [k for k in CCK if k not in vfxpresets.PRESETS or k in vfxpresets.ORDER or
                 not all(e in vfx.VFX for e, _v in vfxpresets.PRESETS[k][2]) or len(vfxpresets.PRESETS[k][1]) < 30]
        groups_cc = dict(vfxpresets.CC_GROUPS)
        used = sorted(set(e for k in SCREENS + GLITCHES for e, _v in vfxpresets.PRESETS[k][2]))
        check('%d Color Corrections in ten kinds (%s): the %d screens and %d glitches in two new kinds (v51: before Codes & Signals; two screens dropped), every new '
              'effect used (%s); all 17 CRT ones kept' % (
                  len(CCK), ', '.join('%s %d' % (t, len(ks)) for t, ks in vfxpresets.CC_GROUPS), len(SCREENS),
                  len(GLITCHES), ', '.join(used)),
              len(CCK) == len(set(CCK)) == 93 and groups_cc.get('Screens') == [k for k in SCREENS if k not in DROPPED_CC51] and
              groups_cc.get('Glitches') == list(GLITCHES) and len(groups_cc.get('CRT', [])) == 17 and
              [t for t, _ks in vfxpresets.CC_GROUPS][-3:-1] == ['Screens', 'Glitches'] and
              len(vfxpresets.CC_GROUPS) == 10 and all(k in used for k in NEWFX) and not bad_p, bad_p[:3])
        vfxpresets.clear('master')
        vfxpresets.clear('master', cc=True)
        vfxpresets.apply('CLUB')
        vfxpresets.apply('CC_EINK')
        ch1 = [(it['type'], it.get('cc', '')) for it in fx.chain('master', 'visual')]
        vfxpresets.apply('CC_DATAMOSH')
        ch2 = [(it['type'], it.get('cc', '')) for it in fx.chain('master', 'visual')]
        vfxpresets.apply('MOSH_BAR')
        ch3 = [(it['type'], it.get('cc', '')) for it in fx.chain('master', 'visual')]
        vfxpresets.clear('master', cc=True)
        vfxpresets.clear('master')
        vfx.sync(sc)
        club = [e for e, _v in vfxpresets.PRESETS['CLUB'][2]]
        mosh = [e for e, _v in vfxpresets.PRESETS['MOSH_BAR'][2]]
        ek = [(e, 'CC_EINK') for e, _v in vfxpresets.PRESETS['CC_EINK'][2]]
        dm = [(e, 'CC_DATAMOSH') for e, _v in vfxpresets.PRESETS['CC_DATAMOSH'][2]]
        check('a new Color Correction sits last on the Stereo Out after its screen effects, another replaces it, a '
              'remix\'s chain replaces the screen effects and leaves it last',
              ch1 == [(e, '') for e in club] + ek and ch2 == [(e, '') for e in club] + dm and
              ch3 == [(e, '') for e in mosh] + dm and not fx.chain('master', 'visual'), ch1, ch3)
    except Exception:
        res['errors'].append(('cc', traceback.format_exc()))
        check('the Color Corrections', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ a frame of each renders lit
    if WHAT == 'all':
        lums, clip, secs_ = {}, {}, {}
        for k in [k_ for k_ in TABLE if k_ not in DROPPED51] + list(REMIX) + list(CHANGED):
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
        defaults.apply('SM_KINETICRAIN', sc)
        vfxpresets.clear('master', cc=True)
        vfx.sync(sc)
        p0 = os.path.join(OUT, 'cc_NONE.png')
        frame_png(sc, p0, FL, pct=50)
        a0 = pixels(p0)
        ccd, ccbad = {}, []
        for k in SCREENS + GLITCHES:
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
        check('every new Color Correction renders on the Kinetic Rain frame and changes it (%.3f to %.3f mean change), '
              'none black or broken' % (min(ccd.values() or [0]), max(ccd.values() or [0])),
              len(ccd) == len(SCREENS) + len(GLITCHES) and not ccbad, ccbad)
        res['info']['render'] = {'lum': lums, 'clipped': clip, 'secs': secs_}
        dark = {k: v for k, v in lums.items() if v < 0.01}
        blown = {k: v for k, v in clip.items() if v > 0.2}
        check('a frame of each new and changed preset renders lit, none blown out (mean %.3f to %.3f, %.1f %% clipped at '
              'most; %.1f to %.1f s at 20 %%)' % (
                  min(lums.values()), max(lums.values()), 100 * max(clip.values() or [0]), min(secs_.values() or [0]),
                  max(secs_.values() or [0])),
              len(lums) == len(TABLE) - len(DROPPED51) + len(REMIX) + len(CHANGED) and not dark and not blown, dark, blown)
        save()

    # ------------------------------------------------------------------ saved with a module on and opened again
    defaults.apply('MD_TWISTTUNNEL', sc)
    o, _mo = mod_of('MX Cloner')
    n_before = mesh_at(o, FL)[3]
    fp = os.path.join(OUT, 'v50_saved.blend')
    bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True)
    bpy.ops.wm.open_mainfile(filepath=fp, load_ui=False)
    sc = bpy.context.scene
    o, mo = mod_of('MX Cloner')
    m = layers.get_input(mo, 'Material') if mo is not None else None
    n_after = mesh_at(o, FL)[3] if o is not None else -1
    check('saved with the Twist Tunnel on and opened again: in the Clone surface, the same %d faces of frames, the '
          'arrangement still the tunnel' % n_before, sc.get('mx_preset') == 'MD_TWISTTUNNEL' and m is not None and
          m.get('mx_kind') == 'CLONE' and n_after == n_before and n_before > 500 and
          str(layers.get_input(mo, 'Arrangement')) == 'Tunnel', n_after)
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
save()
n_ok = sum(1 for v in res['checks'].values() if v)
log('DONE %d/%d errors %d' % (n_ok, len(res['checks']), len(res['errors'])))
