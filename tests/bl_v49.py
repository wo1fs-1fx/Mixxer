"""Background test for v49 (the user, round 21: "hey great work can u do another batch just like last round? for the
CCs this time can u try to do some CRT stuff and can u render out quick test videos with the same slider effect"; on
the Song Machines 5 page Harmonograph "this looks sick, could u try some where the timing is more on beat for the
reset", Iris Wall "can we make one color and have the lens iris more detailed", Gimbal "the outer most ring flipping
that throws it off a bit, maybe it can land on beat a bit more", X-Ray "could we make this look more like an xray?",
five Color Corrections dropped): five more Song Machines (viz/looks_v49.py, viz/groups_v49.py, viz/surfaces_v49.py,
the rooms Factory Floor and Night Beach in viz/rigs_list.py), two beat-locked Harmonographs, Harmonograph, Iris Wall
and Gimbal version 2 (viz/groups_v48.py), 17 CRT Color Corrections and X-Ray rebuilt (vfxcrt.py, vfxpresets.py).

  the batch: 36 Song Machines in their group (last), 442 presets; each new one of its Look's kind, lit by its room (the
    two newest rooms last); their Looks in the Song Machines section after the kept; the styles, groups and surfaces
    registered, no knob a colour in one surface and a number in another
  the groups: the five new build clean (version 1); MX Harmonograph, MX IrisWall and MX Gimbal 2, their new knobs off
    by default and with them off exactly round 20's machines (tests/ref/groups_v48_r20.py), every point and attribute
  on Diluted 2, each new and changed preset in turn: its layers in their surfaces, every driver simple, no NaN, Preset
    Settings with its colours and Its Technique
  the machines at work, against the song worked out here: Clockwork's escape wheel a tooth a beat, still after its
    tick, its balance through the middle on every beat; Press Line's rams landing exactly on their hits and lifting
    between, the blanks stepping a pitch a beat; Strandbeest's every foot where Jansen's linkage puts it, landing on
    the beat and half beat; Music Box's pins reaching the comb on their hits, its teeth lifted, let go and ringing as
    worked out; Wave Machine's every rod turned by the pulses, ripples and standing wave; the beat Harmonographs
    starting a new figure on the downbeat and drawing a beat at a time; Gimbal 2's rings landing on their beats
  the Color Corrections: the nine new Visual FX build, 17 new chains in a CRT kind, X-Ray's new chain, the five dropped
    off the lists but kept; one at a time last on the Stereo Out; listed in the Library's Visual FX tab and the menu;
    each new one renders and changes the picture, the CRT ones with their screen's corners dark
  a frame of each renders lit; saved with a machine on and opened again

Blender -b --factory-startup --python bl_v49.py -- <src> <analysis_dir> <out_dir> [all|norender]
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
N_PRESETS = 498                 # (v51: Tile Turn dropped, 8 more Modular patches and 4 remixes; v50: Clockwork and Strandbeest dropped, the 11 Modular presets; v48's 435 and seven: five machines, two beat Harmonographs; v52: twelve more; v53: twelve more; v54: twelve more)
GROUP = 'Song Machines'
KEPT = ('SM_STEPCITY', 'SM_STEMRANGES', 'SM_SUMINAGASHI', 'SM_STEREOWINGS', 'SM_FERROBASS', 'SM_STEMRIVER',
        'SM_SOUNDKNOTS', 'SM_KICKSUNFLOWER', 'SM_SUMIPAPER', 'SM_MORPHOWINGS', 'SM_STEMTUNNEL', 'SM_EVENTHORIZON',
        'SM_KINETICRAIN', 'SM_WAVETUNNEL', 'SM_LASERKNOTS', 'SM_FERROSPHERE', 'SM_GLASSWING', 'SM_GOLDINK',
        'SM_PENDULUMWAVE', 'SM_BEATCUBE', 'SM_BEATLASERS', 'SM_KNOTTURNS', 'SM_PULSESPHERE', 'SM_CLOCKSPHERE',
        'SM_FLIPWALL', 'SM_RIPPLETANK', 'SM_HARMONOGRAPH', 'SM_IRISWALL', 'SM_GIMBAL')
# each new preset: its Look, its layers' surfaces, its room
TABLE = {
    'SM_CLOCKWORK': ('CLOCKWORK', ['CLOCKWORK'], 'SM_DISPLAY'),
    'SM_PRESSLINE': ('PRESS_LINE', ['PRESSLINE'], 'SM_FACTORY'),
    'SM_STRANDBEEST': ('STRANDBEEST', ['STRANDBEEST'], 'SM_BEACH'),
    'SM_MUSICBOX': ('MUSIC_BOX', ['MUSICBOX'], 'SM_LAMP'),
    'SM_WAVEMACHINE': ('WAVE_MACHINE', ['WAVEMACHINE'], 'SM_STRIPS'),
    'SM_HARMONOBAR': ('HARMONO_BAR', ['PENLIGHT'], 'SM_BLACKBOX'),
    'SM_HARMONO2BAR': ('HARMONO_2BAR', ['PENLIGHT'], 'SM_BLACKBOX'),
}
CHANGED = {'SM_HARMONOGRAPH': ('HARMONOGRAPH', ['PENLIGHT'], 'SM_BLACKBOX'),
           'SM_IRISWALL': ('IRIS_WALL', ['IRIS'], 'SM_VOID'),
           'SM_GIMBAL': ('GIMBAL', ['GIMBAL'], 'SM_STRIPS')}
GROUPS = {'MX Clockwork': 1, 'MX PressLine': 2, 'MX Strandbeest': 1, 'MX MusicBox': 1, 'MX WaveMachine': 1,
          'MX Harmonograph': 2, 'MX IrisWall': 3, 'MX Gimbal': 2}       # (v50: Press Line 2, Iris Wall 3 - bl_v50's)
# (v50: Clockwork and Strandbeest dropped as presets on the Song Machines 6 page - their Looks, machines, surfaces and
# rooms kept for the files that use them, and checked here through their Looks)
DROPPED50 = {'SM_CLOCKWORK': 'CLOCKWORK', 'SM_STRANDBEEST': 'STRANDBEEST'}
STYLE = {'CLOCKWORK': 'MX Clockwork', 'PRESS_LINE': 'MX PressLine', 'STRANDBEEST': 'MX Strandbeest',
         'MUSIC_BOX': 'MX MusicBox', 'WAVE_MACHINE': 'MX WaveMachine'}
SURFACES = ('CLOCKWORK', 'PRESSLINE', 'STRANDBEEST', 'MUSICBOX', 'WAVEMACHINE')
RIGS = ('SM_VOID', 'SM_DISPLAY', 'SM_TANK', 'SM_FACTORY', 'SM_BEACH')
# (the v2 machines' new knobs, off by default; and their companions, which move nothing while those are off)
NEW_OFF = {'MX Harmonograph': (('Beat Draw', 0.0), ('Reset Flash', 0.0), ('Ghost Grow', 0.0)),
           'MX IrisWall': (('Lens Detail', False), ('Back Light', True)),      # (v50: Back Light, on as before)
           'MX Gimbal': (('Land', 0.0), ('Weight', 0.0), ('Bounce', 0.0))}
NEW_SUB = {'MX Harmonograph': (('Draw Ease', 0.6),),
           'MX IrisWall': (('Glass', False), ('Knurls', 30)),
           'MX Gimbal': (('Bounce', 0.6),)}
CC_DROPPED = ('CC_WARM', 'CC_VHS', 'CC_VHS_WORN', 'CC_16MM', 'CC_SEPIA', 'CC_GOLD', 'CC_PENCIL', 'CC_INKPAPER',
              'CC_CELSHADE', 'CC_CHALK', 'CC_ENGRAVING', 'CC_HOLOFOIL', 'CC_POINTILLISM')
NEW_DROPPED = ('CC_CELSHADE', 'CC_CHALK', 'CC_ENGRAVING', 'CC_HOLOFOIL', 'CC_POINTILLISM')
NEWFX = ('crt_mask', 'crt_beam', 'crt_screen', 'crt_signal', 'crt_rf', 'crt_glow', 'crt_mono', 'crt_degauss', 'xray')
CRT = ('CC_TRINITRON', 'CC_ARCADE', 'CC_LIVINGROOM', 'CC_COMPOSITE', 'CC_BADRECEPTION', 'CC_DEGAUSS', 'CC_50STV',
       'CC_GREENTERMINAL', 'CC_MACCLASSIC', 'CC_VECTOR', 'CC_PROJECTIONTV', 'CC_CCTV', 'CC_16BIT', 'CC_BROADCAST',
       'CC_NEONCRT', 'CC_VERTHOLD', 'CC_OFFICEVGA')
TAU = 2.0 * math.pi
HALF_PI = 0.5 * math.pi
# (Jansen's linkage, as groups_v49)
SBL = dict(a=38.0, b=41.5, c=39.3, d=40.1, e=55.8, f=39.4, g=36.7, h=65.7, i=49.0, j=50.0, k=61.9, l=7.8, m=15.0)


def log(*a):
    print('MXV49', *a, flush=True)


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


def mesh_v(o, f):
    """mesh_at with the vector attributes too: (positions, {name: values}), each per point."""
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


def ref_module():
    """Round 20's groups_v48 (the Mac's v48 file), loaded as a module of the package: the machines as they were."""
    spec = importlib.util.spec_from_file_location('mixxer.viz.groups_v48_r20',
                                                  os.path.join(HERE, 'ref', 'groups_v48_r20.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_ref(name, builder):
    """The round-20 group built beside the current one (as '<name> R20'), the current left as it was."""
    cur = bpy.data.node_groups.get(name)
    if cur is not None:
        cur.name = name + ' CUR'
    t = builder()
    t.name = name + ' R20'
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




def circ_np(c1, r1, c2, r2, side):
    """_circ over arrays of centres (n x 2): where the circles cross, on the left of c1 -> c2 (side 1) or right (-1)."""
    dv = c2 - c1
    d = np.maximum(np.hypot(dv[:, 0], dv[:, 1]), 1e-6)
    a = (r1 * r1 - r2 * r2 + d * d) / (2.0 * d)
    h = np.sqrt(np.maximum(r1 * r1 - a * a, 0.0))
    ux, uy = dv[:, 0] / d, dv[:, 1] / d
    return np.stack([c1[:, 0] + ux * a - uy * h * side, c1[:, 1] + uy * a + ux * h * side], axis=1)


def jansen_np(psi):
    """Each leg's joints (in its plane) for its crank angles psi: A, C, D, E, F, G."""
    n = len(psi)
    A = np.stack([SBL['m'] * np.cos(psi), SBL['m'] * np.sin(psi)], axis=1)
    B = np.tile([-SBL['a'], -SBL['l']], (n, 1))
    C = circ_np(A, SBL['j'], B, SBL['b'], -1.0)
    D = circ_np(B, SBL['d'], C, SBL['e'], 1.0)
    E = circ_np(A, SBL['k'], B, SBL['c'], 1.0)
    F = circ_np(D, SBL['f'], E, SBL['g'], -1.0)
    G = circ_np(F, SBL['h'], E, SBL['i'], -1.0)
    return {'A': A, 'C': C, 'D': D, 'E': E, 'F': F, 'G': G}


def blocks(co, at_, part, n_per):
    """The centres of a part's pieces (n_per points each, in order)."""
    pts = co[np.abs(at_['mx_part'] - part) < 0.5]
    n = len(pts) // n_per
    return pts[:n * n_per].reshape(n, n_per, 3).mean(axis=1), len(pts) % n_per == 0


try:
    import mixxer
    mixxer.register()
    from mixxer import adjust, bake, defaults, fx, kinds, vfx, vfxpresets
    from mixxer.viz import groups, layers, rigs, materials, surfaces, surfaces_v43, surfaces_v44, surfaces_v45
    from mixxer.viz import surfaces_v46, surfaces_v47, surfaces_v48, surfaces_v49, groups_v49, looks_v48, looks_v49
    from mixxer.viz import scene as stage
    P = defaults.PRESETS
    icons = set(bpy.types.UILayout.bl_rna.functions['label'].parameters['icon'].enum_items.keys())

    # ================================================================== the batch
    sm = [k for k in defaults.ORDER if P[k][1] == GROUP]
    bad = []
    for k, (look, _ks, room) in [(k_, v_) for k_, v_ in TABLE.items() if k_ not in DROPPED50] + list(CHANGED.items()):
        sp = P[k][4] if k in P else {}
        rk = sp.get('rig') if isinstance(sp.get('rig'), str) else (sp.get('rig') or (None,))[0]
        if k not in P or sp.get('look') != look or kinds.preset_kind(k) != kinds.LOOK_KIND.get(look) or \
                P[k][2] not in icons or rk != room or rigs.RIGS[rk][1] != GROUP or len(P[k][3]) < 80 or \
                sp.get('blend_of') or sp.get('fuse'):
            bad.append((k, sp.get('look'), kinds.preset_kind(k) if k in P else None, rk))
    check('%d Song Machines in their group, last - the twenty-nine kept, then the seven new; %d presets in all; each '
          'new one of its Look\'s kind and lit by its room' % (len(sm), len(P)),
          sm == list(KEPT) + [k for k in TABLE if k not in DROPPED50] and len(P) == N_PRESETS and list(defaults.ARTISTS[-2:]) == [GROUP, 'Modular'] and
          [g for g, _k in defaults.GROUPS][-2:] == [GROUP, 'Modular'] and dict(defaults.GROUPS)[GROUP] == sm and not bad, bad[:3], sm)
    rs = [k for k in rigs.ORDER if rigs.RIGS[k][1] == GROUP]
    check('the Song Machines\' twenty rooms, the five newest last: %s' % ', '.join(rigs.RIGS[k][0] for k in RIGS),
          rs[-5:] == list(RIGS) and len(rs) == 20, rs)
    lg = dict(layers.LOOK_GROUPS)
    looks = [TABLE[k][0] for k in TABLE if k not in DROPPED50]        # (v50: Clockwork and Strandbeest off the panel)
    kept48 = list(looks_v48.NEW)
    check('the seven Looks in the Song Machines section after the kept, each with its icon, kind and camera band; '
          'round 20\'s five there before them',
          looks_v49.NEW == looks and lg.get(GROUP)[-(len(looks) + len(kept48)):] == kept48 + looks and
          all(k in layers.LOOKS and layers.LOOKS[k][2] in icons and k in layers.CAM_BAND and k in kinds.LOOK_KIND
              for k in looks) and all(lk in layers.LOOKS and lk not in lg.get(GROUP) for lk in DROPPED50.values()),
          [k for k in looks if k not in layers.LOOKS], lg.get(GROUP)[-12:])
    check('the five styles (%s), each its node group; the beat Harmonographs on Harmonograph\'s' % ', '.join(
          sorted(STYLE)), all(layers.STYLES.get(k, (None,))[0] == v for k, v in STYLE.items()) and
          'HARMONO_BAR' not in layers.STYLES)
    ids = [k for k, _l, _d in kinds.KINDS]
    pk = {k: kinds.preset_kind(k) for k in P}
    check('every preset (%d) is of a kind; the kinds\' groups hold them all once' % len(pk),
          all(v in ids for v in pk.values()) and sum(len(ks_) for _l, ks_ in kinds.preset_groups()) == len(P))
    names_c = tuple(adjust.COLOR_KNOBS) + tuple(n for n in surfaces.EXTRA_COLORS if n[0] not in dict(adjust.COLOR_KNOBS))
    names_v = [n for n, _l in surfaces.EXTRA_VALUES]
    clash, built, failed = [], 0, []
    for kind in list(surfaces.BUILDERS):
        try:
            m = surfaces.make(kind, 'T49 ' + kind)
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
    check('the five new surfaces registered (%s), with labels and their knobs for Its Technique; all %d surfaces build, '
          'no knob a colour in one and a number in another' % (', '.join(SURFACES), built),
          all(k in surfaces.BUILDERS and k in surfaces.LABEL for k in SURFACES) and
          sorted(surfaces_v49.TECH) == sorted(SURFACES) and not clash and not failed, clash[:4], failed[:3])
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
    dflt = {(g_, n): iface_default(bpy.data.node_groups[g_], n) for g_, ns in NEW_OFF.items() for n, _v in ns}
    check('the v2 machines\' new knobs off by default (%s)' % ', '.join('%s %s' % (n, v) for (_g, n), v in dflt.items()),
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
                               'ch_beat', 'ch_bar', 'ch_drop', 'ch_kick_acc', 'ch_bass_hit', 'ch_energy',
                               'ch_bass_pitch')}
    kick = CH['ch_kick']
    nk = len(kick)
    secs = info.get('sections', [])
    drop = next((s for s in secs if s.get('drop_start') or s.get('label') == 'Drop'), secs[len(secs) // 2])
    i0 = max(min(int((drop['start'] + 2.0) * fps), nk - 12 * fps), 1)
    FL = start + i0 + int(np.argmax(kick[i0:i0 + 5 * fps]))                    # on a kick in the later section
    F12 = start + int(12.0 * fps)
    log('song', info.get('name'), 'loud', FL, 'frames', nk)
    BEAT, BAR = CH['ch_beat'].astype(np.float64), CH['ch_bar'].astype(np.float64)
    beat_frames = np.nonzero(np.floor(BEAT[1:]) > np.floor(BEAT[:-1]))[0] + 1      # (the frames a beat starts on)
    later = beat_frames[beat_frames > (FL - start)]
    ON = {c: onsets(CH, c) for c in ('kick', 'ch_snare', 'ch_hats', 'ch_bass')}
    save()

    # ------------------------------------------------------------------ the new knobs off: round 20's machines
    R20 = ref_module()
    refs = {'MX Harmonograph': build_ref('MX Harmonograph', R20.build_harmonograph),
            'MX IrisWall': build_ref('MX IrisWall', R20.build_iris_wall),
            'MX Gimbal': build_ref('MX Gimbal', R20.build_gimbal)}
    check('round 20\'s Harmonograph, Iris Wall and Gimbal built from its own file beside this round\'s (version 1, not '
          'in use)', all(t_.get('mx_version') == 1 and t_.users == 0 for t_ in refs.values()) and
          all(bpy.data.node_groups[n_].get('mx_version') == GROUPS[n_] for n_ in refs),
          {n_: (t_.name, t_.get('mx_version'), t_.users) for n_, t_ in refs.items()})
    for key, gname in (('SM_HARMONOGRAPH', 'MX Harmonograph'), ('SM_IRISWALL', 'MX IrisWall'),
                       ('SM_GIMBAL', 'MX Gimbal')):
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
            for nm, v in NEW_SUB[gname]:           # (with them off, their companions move nothing)
                layers.set_input(mo, nm, v)
            o.update_tag()
            ok_, w_ = same_mesh(mesh_v(o, FL), mesh_v(o2, FL))
            bpy.data.objects.remove(o2)
            check('%s with its new knobs off: exactly round 20\'s machine, every point and attribute at three frames, and '
                  'their companions (%s) move nothing while they are off' % (
                      P[key][0], ', '.join(n for n, _v in NEW_SUB[gname])), all(same) and ok_, why, w_)
        except Exception:
            res['errors'].append((key, traceback.format_exc()))
            check('%s against round 20' % key, False, traceback.format_exc()[-400:])
        save()

    # ------------------------------------------------------------------ each new and changed preset in turn
    tech = dict(surfaces_v43.TECH, **surfaces_v44.TECH)
    for tm in (surfaces_v45.TECH, surfaces_v46.TECH, surfaces_v47.TECH, surfaces_v48.TECH, surfaces_v49.TECH):
        tech.update(tm)
    for k, (look, kinds_want, _room) in [(k_, v_) for k_, v_ in TABLE.items() if k_ not in DROPPED50] + \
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

    # ------------------------------------------------------------------ Clockwork: a tooth a beat
    try:
        layers.apply_look('CLOCKWORK')              # (v50: dropped as a preset, its Look kept for the files)
        o, mo = mod_of('MX Clockwork')
        iv = {n: float(layers.get_input(mo, n)) for n in ('Tick Ease', 'Snap', 'Balance Swing', 'Size', 'Height')}
        Z = iv['Size']
        cxz = (0.45 * Z, 0.2 * Z + iv['Height'])                    # (the escape wheel's arbor)
        bxz = (1.4 * Z, 0.82 * Z + iv['Height'])                    # (the balance's)

        def tick_np(fr):
            b = float(at(BEAT, fr))
            return math.floor(b) + float(snap_np((b - math.floor(b)) / max(iv['Tick Ease'], 0.01), iv['Snap']))

        def cw_angles(f):
            co, at_ = mesh_v(o, f)
            v0 = co[(np.abs(at_['mx_part']) < 0.5) & (np.abs(at_['mx_u'] - 0.55) < 1e-4)][0]    # (the escape wheel)
            sel = (np.abs(at_['mx_part']) < 0.5) & (np.abs(at_['mx_u'] - 0.8) < 1e-4)          # (the balance)
            vb = co[sel][0]
            return math.atan2(v0[2] - cxz[1], v0[0] - cxz[0]), math.atan2(vb[2] - bxz[1], vb[0] - bxz[0])
        e0, b0 = cw_angles(FL)
        err_e, err_b, still = [], [], []
        for f in range(FL + 1, FL + 1 + 2 * fps, 2):
            e, bb = cw_angles(f)
            fr0, fr = float(FL - start), float(f - start)
            want_e = -(tick_np(fr) - tick_np(fr0)) * TAU / 16.0
            err_e.append(abs((e - e0 - want_e + math.pi) % TAU - math.pi))
            want_b = -iv['Balance Swing'] * (math.sin(math.pi * float(at(BEAT, fr))) -
                                             math.sin(math.pi * float(at(BEAT, fr0))))
            err_b.append(abs((bb - b0 - want_b + math.pi) % TAU - math.pi))
        for bf in later[:4]:                                        # (late in each beat: the wheel still)
            nxt = beat_frames[beat_frames > bf]
            if not len(nxt):
                continue
            fa, fb = start + int(bf + 0.6 * (nxt[0] - bf)), start + int(nxt[0]) - 1
            if fb > fa:
                still.append(abs((cw_angles(fb)[0] - cw_angles(fa)[0] + math.pi) % TAU - math.pi))
        res['info']['clockwork'] = {'escape': round(max(err_e), 6), 'balance': round(max(err_b), 6),
                                    'still': [round(x, 7) for x in still]}
        check('Clockwork: its escape wheel turned a tooth (1/16 of a turn) on every beat - snapping round from the beat '
              'over its first %g and still after it - and the train with it; the balance swinging through its middle '
              'on every beat, out to %.2f rad between (%d frames over two seconds; off by %.1e rad at most)' % (
                  iv['Tick Ease'], iv['Balance Swing'], len(err_e), max(err_e + err_b)),
              max(err_e) < 2e-3 and max(err_b) < 2e-3 and len(still) >= 3 and max(still) < 1e-4,
              res['info']['clockwork'])
    except Exception:
        res['errors'].append(('clockwork', traceback.format_exc()))
        check('Clockwork at work', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Press Line: the strikes and the steps
    try:
        defaults.apply('SM_PRESSLINE', sc)
        o, mo = mod_of('MX PressLine')
        layers.set_input(mo, 'Industrial Detail', False)    # (v50: round 21's line - its heavy build is bl_v50's)
        o.update_tag()
        iv = {n: float(layers.get_input(mo, n)) for n in ('Pitch', 'Blanks', 'Step Ease', 'Snap', 'Height', 'Stroke',
                                                         'Approach', 'Recovery')}
        die_top = iv['Height'] + 0.96
        PRESS = (('hats', 'ch_hats', -2.2, 0.55, 0.32, 0.06, 0.07), ('kick', 'kick', 0.0, 1.0, 0.75, 0.12, 0.22),
                 ('snare', 'ch_snare', 2.2, 0.75, 0.5, 0.09, 0.15))

        def ram_np(ch, st, app, rec, fr):
            win = 2.0 * fps
            hs = near(ON[ch], fr, -win, win)
            past, fut = hs[hs <= fr], hs[hs > fr]
            fall = 1.0 if not len(fut) else min(max((fut.min() - fr) / (app * iv['Approach'] * fps), 0.0), 1.0) ** 2
            rise = 1.0
            if len(past):
                x = min(max((fr - past.max()) / (rec * iv['Recovery'] * fps), 0.0), 1.0)
                rise = x * x * (3.0 - 2.0 * x)
            return st * iv['Stroke'] * min(fall, rise)
        nbk = max(int(round(iv['Blanks'])), 2)
        Lb = nbk * iv['Pitch']

        def blanks_np(fr):
            b = float(at(BEAT, fr))
            tick = math.floor(b) + float(snap_np((b - math.floor(b)) / max(iv['Step Ease'], 0.01), iv['Snap']))
            return np.mod(np.arange(nbk) * iv['Pitch'] + tick * iv['Pitch'] + 0.5 * Lb, Lb) - 0.5 * Lb
        err_r, err_b, down, n_hits = {}, [], [], 0
        fs = sorted(set(list(range(FL - 24, FL + 48, 2)) + [start + int(h) for c in ('kick', 'ch_snare', 'ch_hats')
                                                            for h in near(ON[c], FL - start, -24, 48)]))
        for f in fs:
            co, at_ = mesh_v(o, f)
            fr = float(f - start)
            for nm, ch, x0, size, st, app, rec in PRESS:
                sel = (np.abs(at_['mx_part'] - 1.0) < 0.5) & (np.abs(co[:, 0] - x0) < 0.45 * size + 1e-3) & \
                    (co[:, 2] > die_top + 0.02)
                face = float(co[sel][:, 2].min())
                want = die_top + ram_np(ch, st, app, rec, fr) + 0.04
                err_r[nm] = max(err_r.get(nm, 0.0), abs(face - want))
                if fr in ON[ch]:
                    n_hits += 1
                    down.append(abs(face - (die_top + 0.04)))
            ctr, ok_ = blocks(co, at_, 3, 169)
            m_ = blanks_np(fr)
            if not ok_ or len(ctr) != nbk:
                err_b.append(9.0)
            else:
                err_b.append(float(np.abs(((ctr[:, 0] - m_) + 0.5 * Lb) % Lb - 0.5 * Lb).max()))
        res['info']['pressline'] = {'rams': {k_: round(v, 6) for k_, v in err_r.items()}, 'hits': n_hits,
                                    'down': round(max(down or [9.0]), 6), 'blanks': round(max(err_b), 6)}
        check('Press Line: each press\'s ram where its hits put it over %d frames - falling faster and faster onto each '
              'hit, down on it (%d strikes), lifting off after - and the %d blanks stepped a pitch (%.2f m) on every '
              'beat (off by %.1e m at most)' % (len(fs), n_hits, nbk, iv['Pitch'], max(list(err_r.values()) + err_b)),
              max(err_r.values()) < 2e-3 and n_hits >= 6 and max(down) < 2e-3 and max(err_b) < 2e-3,
              res['info']['pressline'])
    except Exception:
        res['errors'].append(('pressline', traceback.format_exc()))
        check('Press Line at work', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Strandbeest: every foot
    try:
        layers.apply_look('STRANDBEEST')            # (v50: dropped as a preset, its Look kept for the files)
        o, mo = mod_of('MX Strandbeest')
        iv = {n: float(layers.get_input(mo, n)) for n in ('Size', 'Pairs', 'Spacing', 'Height', 'Beats a Turn',
                                                         'Ripple')}
        S_ = groups_v49.SB_SCALE * iv['Size']
        T_ = iv['Beats a Turn']
        npairs = max(int(round(iv['Pairs'])), 1)
        li = np.arange(2 * npairs)
        p_, s_ = np.floor(li / 2.0), li % 2
        tau = p_ * iv['Ripple']
        ground = (groups_v49.SB_FOOT + 0.5 - (groups_v49.SB_FOOT - 1.2)) * S_ + iv['Height']

        def feet_np(fr):
            beat = float(at(BEAT, fr))
            phi = TAU / T_ * (beat - tau)
            psi = np.where(s_ > 0.5, math.pi + groups_v49.SB_LIFT - phi, phi + groups_v49.SB_LAND)
            G = jansen_np(psi)['G']
            depth = (p_ - (npairs - 1) * 0.5) * iv['Spacing']
            pos = np.stack([G[:, 0] * (1.0 - 2.0 * s_) * S_, depth, (G[:, 1] - (groups_v49.SB_FOOT - 1.2)) * S_ +
                            iv['Height']], axis=1)
            return pos, np.mod(beat - tau - s_ * 0.5 * T_, T_)
        err, landed = 0.0, []
        for f in list(range(FL, FL + 2 * fps, 3)) + [start + int(b) for b in later[:6]]:
            co, at_ = mesh_v(o, f)
            ctr, ok_ = blocks(co, at_, 3, 114)
            want, tl = feet_np(float(f - start))
            if not ok_ or ctr.shape != want.shape:
                err = 9.0
                continue
            err = max(err, float(np.abs(ctr - want).max()))
            if f - start in later[:6]:
                rate = float(rate_np(BEAT, float(f - start)))
                just = tl < rate + 1e-6                             # (landed since the last frame)
                landed.append((int(just.sum()), round(float((ctr[just, 2] - ground).max()) if just.any() else 9.0, 4)))
        res['info']['strandbeest'] = {'feet': round(err, 6), 'landed': landed}
        check('Strandbeest: every one of its %d feet where Jansen\'s linkage puts it for its crank angle (off by %.1e m '
              'at most) - the crank once every %g beats, each pair %g beat after the one in front, so feet land on '
              'every beat (%s) and are on the sand as they do' % (
                  2 * npairs, err, T_, iv['Ripple'], ', '.join(str(n) for n, _z in landed)),
              err < 2e-3 and len(landed) >= 4 and all(n >= 3 and z < 0.012 for n, z in landed), landed)
    except Exception:
        res['errors'].append(('strandbeest', traceback.format_exc()))
        check('Strandbeest at work', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Music Box: the pins and the teeth
    try:
        defaults.apply('SM_MUSICBOX', sc)
        o, mo = mod_of('MX MusicBox')
        iv = {n: float(layers.get_input(mo, n)) for n in ('Size', 'Height', 'Drum Beats', 'Lift', 'Lift Height',
                                                         'Ring Time', 'Swing Rate')}
        Z, zc = iv['Size'], iv['Height']
        R_ = groups_v49.MB_R * Z
        NT = groups_v49.MB_TEETH
        x0 = -0.5 * (NT - 1) * groups_v49.MB_PITCH
        om = TAU / iv['Drum Beats']
        LANES = {'kick': 'kick', 'ch_bass': 'ch_bass', 'ch_snare': 'ch_snare', 'ch_hats': 'ch_hats'}

        def box_np(fr):
            rate = float(rate_np(BEAT, fr))
            half = iv['Drum Beats'] * 0.5 / rate
            beat = float(at(BEAT, fr))
            hits = []
            for ch, first, n, how in groups_v49.MB_LANES:
                lane = 'ch_bass' if ch == 'ch_bass' else ch
                on_ = ON[lane] if lane in ON else onsets(CH, lane)
                for fh in near(on_, fr, -half, half):
                    bh = float(at(BEAT, fh))
                    if how == 'bar':
                        pick = math.floor(frac((bh + 0.02) / 4.0) * n)
                    elif how == 'two':
                        pick = math.floor(frac((bh + 0.02) / 2.0) * n)
                    else:
                        pick = math.floor(frac((bh + 0.02) / 4.0 + float(at(CH['ch_bass_pitch'], fh))) * n)
                    lv = min(max(float(at(CH['ch_kick' if ch == 'kick' else ch], fh)), 0.35), 1.0)
                    hits.append((fh, bh, first + min(max(pick, 0), n - 1), lv))
            bend = np.zeros(NT)
            for k in range(NT):
                mine = [h for h in hits if h[2] == k]
                past = [h for h in mine if h[1] <= beat]
                fut = [h for h in mine if h[1] > beat]
                u = k / float(NT - 1)
                approach = 0.0
                if fut:
                    approach = min(max(1.0 - (min(h[1] for h in fut) - beat) / iv['Lift'], 0.0), 1.0)
                lift = approach * approach * iv['Lift Height']
                swing = 0.0
                if past:
                    dt = (beat - max(h[1] for h in past)) / (rate * fps)
                    env = math.exp(-dt / max(iv['Ring Time'], 0.01) * 3.0)
                    swing = env * iv['Lift Height'] * math.cos(dt * TAU * iv['Swing Rate'] * (0.5 + 0.5 * u))
                bend[k] = swing * (1.0 - approach) + lift
            pins = []
            for fh, bh, k, _lv in hits:
                gam = om * (beat - bh)
                base = np.array([(x0 + k * groups_v49.MB_PITCH) * Z, -R_ * math.cos(gam), zc + R_ * math.sin(gam)])
                pins.append(base + 0.025 * Z * np.array([0.0, -math.cos(gam), math.sin(gam)]))
            return bend, np.array(pins), hits
        err_t, err_p, n_pins, plucks = 0.0, 0.0, [], 0
        for f in range(FL - 10, FL + 2 * fps, 2):
            fr = float(f - start)
            co, at_ = mesh_v(o, f)
            bend, pins, hits = box_np(fr)
            comb = co[np.abs(at_['mx_part'] - 1.0) < 0.5]
            y_tip = -R_ - 0.03 * Z
            tips = comb[np.abs(comb[:, 1] - y_tip) < 1e-4]           # (the teeth's tips, against the drum)
            for k in range(NT):
                tk = tips[np.abs(tips[:, 0] - (x0 + k * groups_v49.MB_PITCH) * Z) < 0.05 * Z]
                err_t = max(err_t, abs(float(tk[:, 2].mean()) - zc - bend[k]) if len(tk) == 4 else 9.0)
            ctr, ok_ = blocks(co, at_, 3, 20)
            n_pins.append(len(ctr))
            if not ok_ or ctr.shape != pins.shape:
                err_p = 9.0
            else:                                   # (each pin against the nearest worked out, and back)
                dm = np.linalg.norm(ctr[:, None, :] - pins[None, :, :], axis=2)
                err_p = max(err_p, float(dm.min(axis=1).max()), float(dm.min(axis=0).max()))
            plucks += sum(1 for h in hits if h[0] == fr)
        res['info']['musicbox'] = {'teeth': round(err_t, 6), 'pins': round(err_p, 6), 'n_pins': [min(n_pins),
                                                                                                 max(n_pins)],
                                   'plucks': plucks}
        check('Music Box: the song\'s hits within half a turn (%d to %d) as pins on the drum, each reaching the comb '
              'exactly on its hit; every tooth lifted by its next pin, let go on the hit and ringing as worked out (%d '
              'plucks over two seconds; off by %.1e m at most)' % (min(n_pins), max(n_pins), plucks, max(err_t, err_p)),
              err_t < 2e-3 and err_p < 2e-3 and min(n_pins) > 10 and plucks >= 4, res['info']['musicbox'])
    except Exception:
        res['errors'].append(('musicbox', traceback.format_exc()))
        check('Music Box at work', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Wave Machine: every rod
    try:
        defaults.apply('SM_WAVEMACHINE', sc)
        o, mo = mod_of('MX WaveMachine')
        iv = {n: float(layers.get_input(mo, n)) for n in ('Rods', 'Length', 'Rod Length', 'Height', 'Crossing',
                                                         'Pulse Width', 'Pulse', 'Fade', 'Reflect', 'Hats', 'Bass',
                                                         'Bass Mode', 'Seed')}
        nr = max(int(round(iv['Rods'])), 2)
        xi = np.arange(nr) / float(nr - 1)
        cross, w_ = max(iv['Crossing'], 0.05), max(iv['Pulse Width'], 0.005)
        RF = iv['Reflect']
        hat_r = bl_rand(int(iv['Seed']), nk + 2)

        def gauss(d, wd):
            return np.exp(-(d * d) / (wd * wd))

        def wave_np(fr):
            rate = float(rate_np(BEAT, fr))
            beat = float(at(BEAT, fr))
            th = np.zeros(nr)
            for ch, n_s, end in groups_v49.WM_SLOTS:
                hs = near(ON['kick' if ch == 'kick' else ch], fr, -3.0 * cross / rate, 0.0)[-n_s:]
                for fh in hs:
                    db = max(beat - float(at(BEAT, fh)), 0.0)
                    sc_ = db / cross
                    lv = min(max(float(at(CH['ch_kick' if ch == 'kick' else ch], fh)), 0.35), 1.0)
                    amp = lv * iv['Pulse'] * math.exp(-db * iv['Fade'])
                    x_ = 1.0 - xi if end else xi
                    th += amp * (gauss(x_ - sc_, w_) + RF * gauss(x_ - (2.0 - sc_), w_) + RF * RF *
                                 gauss(x_ - (sc_ - 2.0), w_))
            for fh in near(ON['ch_hats'], fr, -2.0 / rate, 0.0)[-groups_v49.WM_HATS:]:
                db = max(beat - float(at(BEAT, fh)), 0.0)
                at_h = 0.1 + 0.8 * float(hat_r[int(round(fh))])
                sp_ = db / cross * 3.0
                a_h = iv['Hats'] * math.exp(-2.5 * db)
                th += a_h * (gauss(xi - at_h - sp_, w_ * 0.45) + gauss(xi - at_h + sp_, w_ * 0.45))
            bass = min(max(float(at(CH['ch_bass'], fr)), 0.0), 1.0)
            th += bass * iv['Bass'] * np.sin(xi * iv['Bass Mode'] * math.pi) * math.sin(beat * math.pi)
            return th
        err, thrown = 0.0, 0.0
        for f in range(FL - 6, FL + 2 * fps, 3):
            co, at_ = mesh_v(o, f)
            tips, ok_ = blocks(co, at_, 2, 62)
            th = wave_np(float(f - start))
            if not ok_ or len(tips) != 2 * nr:
                err = 9.0
                continue
            side = np.where(np.arange(2 * nr) % 2 == 1, 1.0, -1.0)
            rl = 0.5 * iv['Rod Length'] * side
            thr = np.repeat(th, 2)
            want = np.stack([np.repeat((xi - 0.5) * iv['Length'], 2), rl * np.cos(thr), iv['Height'] + rl * np.sin(thr)],
                            axis=1)
            err = max(err, float(np.abs(tips - want).max()))
            thrown = max(thrown, float(np.abs(th).max()))
        res['info']['wavemachine'] = {'tips': round(err, 6), 'thrown': round(thrown, 3)}
        check('Wave Machine: every one of its %d rods turned by the waves as worked out - each kick\'s pulse in from the '
              'left and each snare\'s from the right crossing in %g beats and back off the far end (turned over), the '
              'hats\' ripples, the bass\'s standing wave on the beat - its tips where that puts them (off by %.1e m at '
              'most; thrown up to %.2f rad)' % (nr, cross, err, thrown), err < 2e-3 and thrown > 0.2,
              res['info']['wavemachine'])
    except Exception:
        res['errors'].append(('wavemachine', traceback.format_exc()))
        check('Wave Machine at work', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ the beat Harmonographs: reset on the downbeat
    for key, FB in (('SM_HARMONOBAR', 1.0), ('SM_HARMONO2BAR', 2.0)):
        try:
            defaults.apply(key, sc)
            o, mo = mod_of('MX Harmonograph')
            iv = {n: float(layers.get_input(mo, n)) for n in ('Bars per Figure', 'Beat Draw', 'Draw Ease')}

            def s_np(fr):
                bar = float(at(BAR, fr))
                fig = math.floor(bar / FB)
                s_real = (bar - fig * FB) * 4.0
                return math.floor(s_real) + float(snap_np(frac(s_real) / max(iv['Draw Ease'], 0.01), 1.0)), fig
            errs, resets, figs = [], 0, set()
            bar_starts = np.nonzero(np.floor(BAR[1:]) > np.floor(BAR[:-1]))[0] + 1
            bars = bar_starts[bar_starts > (FL - start)][:4]
            fs = sorted(set(list(range(FL, FL + 2 * fps, 3)) + [start + int(b) + d for b in bars for d in (-1, 0)]))
            for f in fs:
                co, at_ = mesh_v(o, f)
                sel = np.abs(at_['mx_part']) < 0.5
                s_m = float(at_['mx_u'][sel].max()) * FB * 4.0
                want, fig = s_np(float(f - start))
                figs.add(fig)
                errs.append(abs(s_m - want))
            for b in bars:
                a0, _f0 = s_np(float(b - 1))
                a1, _f1 = s_np(float(b))
                resets += int(a1 < a0)
            res['info'][key] = {'err': round(max(errs), 6), 'resets': resets, 'figures': len(figs)}
            want_resets = sum(1 for b in bars if math.floor(float(at(BAR, float(b))) / FB) >
                              math.floor(float(at(BAR, float(b - 1))) / FB))
            check('%s: the pen drawn a beat at a time - each beat\'s stretch shot out over the first %g of the beat, '
                  'then still - and a new figure started on the downbeat every %g bar(s) (%d of the next %d downbeats; '
                  'off by %.1e beats at most)' % (P[key][0], iv['Draw Ease'], FB, resets, len(bars), max(errs)),
                  iv['Beat Draw'] == 1.0 and iv['Bars per Figure'] == FB and max(errs) < 2e-3 and
                  resets == want_resets and resets >= 1, res['info'][key])
        except Exception:
            res['errors'].append((key, traceback.format_exc()))
            check('%s at work' % key, False, traceback.format_exc()[-400:])
        save()

    # ------------------------------------------------------------------ Gimbal 2: every step landing on its beat
    try:
        defaults.apply('SM_GIMBAL', sc)
        o, mo = mod_of('MX Gimbal')
        iv = {n: float(layers.get_input(mo, n)) for n in (
            'Rings', 'Turn', 'Divide', 'Ease', 'Snap', 'Alternate', 'Spin', 'Step Flash', 'Flash Decay', 'Land',
            'Weight', 'Bounce')}
        K = int(iv['Rings'])

        def gimbal_np(fr):
            B = float(at(BEAT, fr))
            out = []
            for k in range(K):
                per = max(iv['Divide'], 1.0) ** (K - 1 - k)
                n = math.floor(B / per)
                since = B - n * per
                ease_k = iv['Ease'] * per ** iv['Weight']
                e_s = float(snap_np(since / ease_k, iv['Snap']))
                ease_l = min(ease_k, per)
                x = min(max((since - (per - ease_l)) / ease_l, 0.0), 1.0)
                e_l = (1.0 - iv['Snap']) * x * x * (3.0 - 2.0 * x) + iv['Snap'] * x ** 3
                rock = iv['Bounce'] * iv['Land'] * -0.16 * math.exp(-12.0 * since) * math.sin(since * TAU * 2.5)
                e = (1.0 - iv['Land']) * e_s + iv['Land'] * e_l + rock
                sgn = (-1.0 if k % 2 else 1.0) if iv['Alternate'] > 0.5 else 1.0
                out.append((iv['Turn'] * TAU * sgn * (n + e), iv['Step Flash'] * math.exp(-since * iv['Flash Decay'])))
            return out
        rep, good = {}, True
        fs_ = [FL] + [start + int(b) + d for b in later[:3] for d in (-2, 0, 1)]
        for f in fs_:
            fr = float(f - start)
            angs = gimbal_np(fr)
            spin = float(at(BAR, fr)) * iv['Spin'] * TAU
            co, at_ = mesh_v(o, f)
            Mtx = rot('z', spin)
            errs = []
            for k in range(K):
                Mtx = Mtx @ rot('z' if k % 2 == 0 else 'x', angs[k][0])
                sel = (at_['mx_part'] < 0.5) & (np.abs(at_['mx_u'] - k / max(K - 1, 1)) < 1e-4)
                pts = co[sel]
                pts = pts - pts.mean(0)
                nrm = np.linalg.svd(pts, full_matrices=False)[2][-1]
                want = Mtx @ np.array([0.0, 1.0, 0.0])
                fl = at_['mx_hit'][sel]
                errs.append((round(1.0 - abs(float(nrm @ want)), 7), round(float(np.abs(fl - angs[k][1]).max()), 6)))
            rep[f] = errs
            good = good and all(a_ < 1e-5 and b_ < 1e-3 for a_, b_ in errs)
        res['info']['gimbal'] = rep
        check('Gimbal 2: each of its %d rings turned about its pin as worked out with Land %g, Weight %g, Bounce %g - '
              'every quarter turn coming in over the end of its step and landing on its beat, the bigger rings swinging '
              'in longer, rocking back as they land - and flashing as they land' % (
                  K, iv['Land'], iv['Weight'], iv['Bounce']), good and iv['Land'] == 1.0, rep)
    except Exception:
        res['errors'].append(('gimbal', traceback.format_exc()))
        check('Gimbal 2 at work', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ the Color Corrections, round 3: the tube
    try:
        reg = all(k in vfx.VFX and k in vfx.BUILD and k in vfx.ORDER for k in NEWFX)
        cats = {}
        for k in vfx.ORDER:
            cats.setdefault(vfx.VFX[k]['cat'], []).append(k)
        bad_g, nodes_g = [], {}
        for k in NEWFX:
            try:
                nt = vfx.build_group('T49%s' % k, k)
                nodes_g[k] = len(nt.nodes)
                if any(not lk.is_valid for lk in nt.links) or not nt.nodes:
                    bad_g.append(k)
                bpy.data.node_groups.remove(nt)
            except Exception:
                bad_g.append((k, traceback.format_exc()[-200:]))
        check('the nine new Visual FX registered and each builds its compositor group, every link valid (%s); the eight '
              'of the tube in a new CRT category' % nodes_g,
              reg and not bad_g and 'CRT' in vfx.CATS and cats.get('CRT') == list(NEWFX[:-1]) and
              vfx.VFX['xray']['cat'] == 'Color', bad_g, cats.get('CRT'))
        CCK = vfxpresets.CC_ORDER
        bad_p = [k for k in CCK if k not in vfxpresets.PRESETS or k in vfxpresets.ORDER or
                 not all(e in vfx.VFX for e, _v in vfxpresets.PRESETS[k][2]) or len(vfxpresets.PRESETS[k][1]) < 30]
        groups_cc = dict(vfxpresets.CC_GROUPS)
        used = sorted(set(e for k in CRT for e, _v in vfxpresets.PRESETS[k][2]))
        xr = [e for e, _v in vfxpresets.PRESETS['CC_XRAY'][2]]
        check('%d Color Corrections in ten kinds (%s), the %d CRT ones before v50\'s Screens and Glitches (and v51\'s Codes & Signals); X-Ray\'s chain '
              'the new radiograph (%s); '
              'the five dropped on the page off the lists, their chains kept; the CRT ones use every effect of the '
              'tube (%s)' % (len(CCK), ', '.join('%s %d' % (t, len(ks)) for t, ks in vfxpresets.CC_GROUPS), len(CRT),
                             ', '.join(xr), ', '.join(used)),
              len(CCK) == len(set(CCK)) == 93 and groups_cc.get('CRT') == list(CRT) and not bad_p and
              [t for t, _ks in vfxpresets.CC_GROUPS][-4:-1] == ['CRT', 'Screens', 'Glitches'] and
              len(vfxpresets.CC_GROUPS) == 10 and
              all(k in used for k in NEWFX[:-1]) and xr[0] == 'xray' and 'CC_XRAY' in CCK and
              not any(k in CCK for k in CC_DROPPED) and all(k in vfxpresets.PRESETS for k in CC_DROPPED), bad_p[:3])
        vfxpresets.clear('master')
        vfxpresets.clear('master', cc=True)
        vfxpresets.apply('CLUB')
        vfxpresets.apply('CC_TRINITRON')
        ch1 = [(it['type'], it.get('cc', '')) for it in fx.chain('master', 'visual')]
        vfxpresets.apply('CC_GREENTERMINAL')
        ch2 = [(it['type'], it.get('cc', '')) for it in fx.chain('master', 'visual')]
        vfxpresets.apply('GLITCH')
        ch3 = [(it['type'], it.get('cc', '')) for it in fx.chain('master', 'visual')]
        vfxpresets.clear('master')
        ch4 = [(it['type'], it.get('cc', '')) for it in fx.chain('master', 'visual')]
        vfxpresets.clear('master', cc=True)
        vfx.sync(sc)
        ch5 = fx.chain('master', 'visual')
        club = [e for e, _v in vfxpresets.PRESETS['CLUB'][2]]
        glitch = [e for e, _v in vfxpresets.PRESETS['GLITCH'][2]]
        tr_ = [(e, 'CC_TRINITRON') for e, _v in vfxpresets.PRESETS['CC_TRINITRON'][2]]
        gt_ = [(e, 'CC_GREENTERMINAL') for e, _v in vfxpresets.PRESETS['CC_GREENTERMINAL'][2]]
        check('a CRT Color Correction sits last on the Stereo Out after its screen effects, another replaces it, a new '
              'screen-effects chain leaves it last, clearing the screen effects leaves it and clearing it leaves them',
              ch1 == [(e, '') for e in club] + tr_ and ch2 == [(e, '') for e in club] + gt_ and
              ch3 == [(e, '') for e in glitch] + gt_ and ch4 == gt_ and not ch5, ch1, ch2, ch3, ch4)

        class _Rec:
            """A layout that records what is drawn: labels, the operators' keys, the menus."""
            def __init__(self):
                self.items = []

            def _sub(self, *a, **k):
                return self
            row = column = box = split = grid_flow = column_flow = _sub

            def label(self, text='', **k):
                self.items.append(('label', text, None))

            def operator(self, idname, text='', **k):
                op = type('Op', (), {})()
                self.items.append(('op', text, op))
                return op

            def menu(self, idname, **k):
                self.items.append(('menu', idname, None))

            def __getattr__(self, name):
                if name.startswith('_'):
                    raise AttributeError(name)
                return lambda *a, **k: self

            def keys(self):
                return [getattr(o, 'key', None) for t, _x, o in self.items if t == 'op']

            def labels(self):
                return [x for t, x, _o in self.items if t == 'label']
        import types as _types
        g_ = _Rec()
        vfxpresets.draw_grid(g_, bpy.context)
        m2 = _Rec()
        vfxpresets.MIXXER_MT_cc_presets.draw(_types.SimpleNamespace(layout=m2), bpy.context)
        titles = [t for t, _ks in vfxpresets.CC_GROUPS]
        want_g = list(vfxpresets.ORDER) + ['CLEAR'] + list(vfxpresets.CC_ORDER) + ['CC_CLEAR']
        lab_g = [x for x in g_.labels() if x in titles]
        check('picked in the Library\'s Visual FX tab (the %d Color Corrections under their %d kinds) and in the Visual FX '
              'Presets menu\'s Color Corrections submenu' % (len(vfxpresets.CC_ORDER), len(vfxpresets.CC_GROUPS)),
              g_.keys() == want_g and lab_g == titles and
              m2.keys() == list(vfxpresets.CC_ORDER) + ['CC_CLEAR'] and
              [x for x in m2.labels() if x in titles] == titles, g_.keys()[-5:], lab_g)
    except Exception:
        res['errors'].append(('cc', traceback.format_exc()))
        check('the Color Corrections', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ a frame of each renders lit
    if WHAT == 'all':
        lums, clip, secs_ = {}, {}, {}
        for k in [k_ for k_ in TABLE if k_ not in DROPPED50] + list(CHANGED):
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
        frame_png(sc, p0, FL)
        a0 = pixels(p0)
        ccd, ccbad, corners = {}, [], {}
        for k in list(CRT) + ['CC_XRAY']:
            try:
                vfxpresets.apply(k)
                p = os.path.join(OUT, 'cc_%s.png' % k)
                frame_png(sc, p, FL)
                a = pixels(p)
                ccd[k] = round(float(np.abs(a - a0).mean()), 4)
                corners[k] = round(float(a[:3, :3].mean() + a[-3:, -3:].mean()), 4)
                if not np.isfinite(a).all() or ccd[k] < 0.003 or lum(a) < 0.004:
                    ccbad.append((k, ccd[k], round(lum(a), 4)))
            except Exception:
                res['errors'].append((k, traceback.format_exc()))
                ccbad.append((k, 'error'))
        vfxpresets.clear('master', cc=True)
        vfx.sync(sc)
        res['info']['cc_render'] = ccd
        res['info']['cc_corners'] = corners
        rounded = [k for k in CRT if any(e == 'crt_screen' and v.get('p2', 0) >= 0.3 for e, v in
                                         vfxpresets.PRESETS[k][2])]
        check('every CRT Color Correction and the new X-Ray render on the Kinetic Rain frame and change it (%.3f to '
              '%.3f mean change), none black or broken; those with rounded tubes (%d) dark in the corners' % (
                  min(ccd.values() or [0]), max(ccd.values() or [0]), len(rounded)),
              len(ccd) == len(CRT) + 1 and not ccbad and all(corners.get(k, 1.0) < 0.03 for k in rounded), ccbad,
              {k: corners.get(k) for k in rounded if corners.get(k, 1.0) >= 0.03})
        res['info']['render'] = {'lum': lums, 'clipped': clip, 'secs': secs_}
        dark = {k: v for k, v in lums.items() if v < (0.004 if 'HARMONO' in k else 0.01)}
        blown = {k: v for k, v in clip.items() if v > 0.2}
        check('a frame of each new and changed preset renders lit, none blown out (mean %.3f to %.3f, %.1f %% clipped at '
              'most; %.1f to %.1f s at 20 %%)' % (
                  min(lums.values()), max(lums.values()), 100 * max(clip.values() or [0]), min(secs_.values() or [0]),
                  max(secs_.values() or [0])),
              len(lums) == len(TABLE) - len(DROPPED50) + len(CHANGED) and not dark and not blown, dark, blown)
        save()

    # ------------------------------------------------------------------ saved with a machine on and opened again
    layers.apply_look('STRANDBEEST')                # (v50: dropped as a preset, its Look kept for the files)
    o, _mo = mod_of('MX Strandbeest')
    n_before = mesh_at(o, FL)[3]
    fp = os.path.join(OUT, 'v49_saved.blend')
    bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True)
    bpy.ops.wm.open_mainfile(filepath=fp, load_ui=False)
    sc = bpy.context.scene
    o, mo = mod_of('MX Strandbeest')
    m = layers.get_input(mo, 'Material') if mo is not None else None
    n_after = mesh_at(o, FL)[3] if o is not None else -1
    check('saved with the Strandbeest on and opened again: in the Strandbeest surface, the same %d faces of legs, sand '
          'and sprays' % n_before, sc.get('mx_look') == 'STRANDBEEST' and m is not None and
          m.get('mx_kind') == 'STRANDBEEST' and n_after == n_before and n_before > 1000, n_after)
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
save()
n_ok = sum(1 for v in res['checks'].values() if v)
log('DONE %d/%d errors %d' % (n_ok, len(res['checks']), len(res['errors'])))
