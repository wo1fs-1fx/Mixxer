"""Background test for v48 (the user, round 20: "can u continue building out new color correction type presets and
make changes to new audio reactive presets + a batch of new unique ones"; on the Song Machines 4 page Pipe Dream and
Speaker Wall dropped, Pendulum Wave "can we sync a bit more to beat ... is it possible to have the balls hanging from
something we cant see on screen? to make it more of a transparent/black background?", Beat Cube "may already be on beat
but looks slightly off beat", eight Color Corrections dropped): five more Song Machines (viz/looks_v48.py,
viz/groups_v48.py, viz/surfaces_v48.py, the rooms Void, Display Hall and Tank Room in viz/rigs_list.py), Pendulum Wave
and Beat Cube version 2 (viz/groups_v47.py), 26 more Color Corrections (vfxgrades2.py, vfxpresets.py).

  the batch: 29 Song Machines in their group (last), 435 presets; Pipe Dream and Speaker Wall off the presets and the
    Looks panel, their Looks, styles and rooms still there; each new one of its Look's kind, lit by its room (the
    three newest rooms last); their Looks in the Song Machines section after the kept; the styles, groups and surfaces
    registered, no knob a colour in one surface and a number in another
  the groups: the five new build clean (version 1); MX PendulumWave and MX BeatCube 2, their new knobs off by default
    and with them off exactly round 19's machines (tests/ref/groups_v47_r19.py, the Mac's v47 file), every point and
    attribute
  on Diluted 2, each new and changed preset in turn: its layers in their surfaces, every driver simple, no NaN, Preset
    Settings with its colours and Its Technique
  the machines at work, against the song worked out here: Flip Dots' every disc - its pattern's state, how far over it
    is and its angle - in every pattern; Ripple Tank's water at every point and its falling drops; Harmonograph's pen,
    line, beads and brightness; Iris Wall's every iris's opening, light and ring; Gimbal's every ring's turn about its
    pin and its flash; Pendulum Wave hung level from out of shot, its swing pushed and lit on the beat; Beat Cube's
    turns snapping from the beat and flashing on it
  the Color Corrections: the 13 new Visual FX build, 26 new chains in the six kinds (Graphic new), the eight dropped off
    the lists but kept; one at a time last on the Stereo Out; listed in the Library's Visual FX tab and the menu; each
    new one renders and changes the picture
  a frame of each renders lit; saved with a machine on and opened again

Blender -b --factory-startup --python bl_v48.py -- <src> <analysis_dir> <out_dir> [all|norender]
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
N_PRESETS = 498                 # (v51: Tile Turn dropped, 8 more Modular patches and 4 remixes; v50: Clockwork and Strandbeest dropped, the 11 Modular presets; v47's 432, Pipe Dream and Speaker Wall dropped, five machines; v49: five more machines, two beat Harmonographs; v52: twelve more; v53: twelve more; v54: twelve more)
GROUP = 'Song Machines'
KEPT = ('SM_STEPCITY', 'SM_STEMRANGES', 'SM_SUMINAGASHI', 'SM_STEREOWINGS', 'SM_FERROBASS', 'SM_STEMRIVER',
        'SM_SOUNDKNOTS', 'SM_KICKSUNFLOWER', 'SM_SUMIPAPER', 'SM_MORPHOWINGS', 'SM_STEMTUNNEL', 'SM_EVENTHORIZON',
        'SM_KINETICRAIN', 'SM_WAVETUNNEL', 'SM_LASERKNOTS', 'SM_FERROSPHERE', 'SM_GLASSWING', 'SM_GOLDINK',
        'SM_PENDULUMWAVE', 'SM_BEATCUBE', 'SM_BEATLASERS', 'SM_KNOTTURNS', 'SM_PULSESPHERE', 'SM_CLOCKSPHERE')
DROPPED = {'SM_PIPEDREAM': 'PIPE_DREAM', 'SM_SPEAKERWALL': 'SPEAKER_WALL'}
# each new preset: its Look, its layers' surfaces, its room
TABLE = {
    'SM_FLIPWALL': ('FLIP_WALL', ['FLIPDISC'], 'SM_DISPLAY'),
    'SM_RIPPLETANK': ('RIPPLE_TANK', ['RIPPLE'], 'SM_TANK'),
    'SM_HARMONOGRAPH': ('HARMONOGRAPH', ['PENLIGHT'], 'SM_BLACKBOX'),
    'SM_IRISWALL': ('IRIS_WALL', ['IRIS'], 'SM_VOID'),
    'SM_GIMBAL': ('GIMBAL', ['GIMBAL'], 'SM_STRIPS'),
}
CHANGED = {'SM_PENDULUMWAVE': ('PENDULUM_WAVE', ['PENDULUM'], 'SM_VOID'),
           'SM_BEATCUBE': ('BEAT_CUBE', ['BEATCUBE'], 'SM_STRIPS')}
GROUPS = {'MX FlipWall': 1, 'MX RippleTank': 1, 'MX Harmonograph': 2, 'MX IrisWall': 3, 'MX Gimbal': 2,  # (v49: 2; v50: Iris Wall 3)
          'MX PendulumWave': 2, 'MX BeatCube': 2}
STYLE = {'FLIP_WALL': 'MX FlipWall', 'RIPPLE_TANK': 'MX RippleTank', 'HARMONOGRAPH': 'MX Harmonograph',
         'IRIS_WALL': 'MX IrisWall', 'GIMBAL': 'MX Gimbal'}
SURFACES = ('FLIPDISC', 'RIPPLE', 'PENLIGHT', 'IRIS', 'GIMBAL')
RIGS = ('SM_VOID', 'SM_DISPLAY', 'SM_TANK')
# (the v2 machines' new knobs, off by default)
NEW_OFF = {'MX PendulumWave': (('Level', 0.0), ('Equal Swing', 0.0), ('Beat Flash', 0.0), ('Pass on Beat', 0.0),
                               ('Beat Push', 0.0)),
           'MX BeatCube': (('Snap', 0.0), ('Beat Flash', 0.0))}
NEW_SUB = {'MX PendulumWave': (('Bob Height', 2.2), ('Flash Decay', 9.0), ('Downbeat', 2.0)),
           'MX BeatCube': (('Flash Decay', 11.0),)}
CC_DROPPED = ('CC_WARM', 'CC_VHS', 'CC_VHS_WORN', 'CC_16MM', 'CC_SEPIA', 'CC_GOLD', 'CC_PENCIL', 'CC_INKPAPER')
NEWFX = ('tones', 'levels', 'selective', 'light_leak', 'iridescent', 'lines', 'stained_glass', 'tiles', 'engrave',
         'cel', 'popart', 'dots', 'palette16')
TAU = 2.0 * math.pi
HALF_PI = 0.5 * math.pi
FW_DIGITS = ((4, 12, 4, 4, 4, 4, 14), (14, 17, 1, 2, 4, 8, 31), (14, 17, 1, 6, 1, 17, 14), (2, 6, 10, 18, 31, 2, 2))
HG_RATIOS = ((1.0, 2.0), (2.0, 3.0), (3.0, 4.0), (1.0, 3.0), (3.0, 5.0), (2.0, 5.0), (4.0, 5.0), (1.0, 1.0))


def log(*a):
    print('MXV48', *a, flush=True)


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
    """Round 19's groups_v47 (the Mac's v47 file), loaded as a module of the package: the machines as they were."""
    spec = importlib.util.spec_from_file_location('mixxer.viz.groups_v47_r19',
                                                  os.path.join(HERE, 'ref', 'groups_v47_r19.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_ref(name, builder):
    """The round-19 group built beside the current one (as '<name> R19'), the current left as it was."""
    cur = bpy.data.node_groups.get(name)
    if cur is not None:
        cur.name = name + ' CUR'
    t = builder()
    t.name = name + ' R19'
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
    from mixxer.viz import surfaces_v46, surfaces_v47, surfaces_v48, looks_v47
    from mixxer.viz import looks_v48, scene as stage
    P = defaults.PRESETS
    icons = set(bpy.types.UILayout.bl_rna.functions['label'].parameters['icon'].enum_items.keys())

    # ================================================================== the batch
    sm = [k for k in defaults.ORDER if P[k][1] == GROUP]
    bad = []
    for k, (look, _ks, room) in list(TABLE.items()) + list(CHANGED.items()):
        sp = P[k][4] if k in P else {}
        rk = sp.get('rig') if isinstance(sp.get('rig'), str) else (sp.get('rig') or (None,))[0]
        if k not in P or sp.get('look') != look or kinds.preset_kind(k) != kinds.LOOK_KIND.get(look) or \
                P[k][2] not in icons or rk != room or rigs.RIGS[rk][1] != GROUP or len(P[k][3]) < 80 or \
                sp.get('blend_of') or sp.get('fuse'):
            bad.append((k, sp.get('look'), kinds.preset_kind(k) if k in P else None, rk))
    check('%d Song Machines in their group, last - the twenty-four kept, then the five new; %d presets in all; each new '
          'one of its Look\'s kind and lit by its room, Pendulum Wave in the Void' % (len(sm), len(P)),
          sm[:len(KEPT) + len(TABLE)] == list(KEPT) + list(TABLE) and len(P) == N_PRESETS and
          list(defaults.ARTISTS[-2:]) == [GROUP, 'Modular'] and                     # (v49: round 21's seven after them)
          [g for g, _k in defaults.GROUPS][-2:] == [GROUP, 'Modular'] and dict(defaults.GROUPS)[GROUP] == sm and not bad, bad[:3], sm)
    check('Pipe Dream and Speaker Wall dropped: off the presets and the Looks panel; their Looks, styles, kinds and '
          'rooms (Machine Hall, Backline) still there for the files that use them',
          not any(k in P for k in DROPPED) and all(lk in layers.LOOKS and lk in kinds.LOOK_KIND and
                                                   all(lk not in ks for _t, ks in layers.LOOK_GROUPS)
                                                   for lk in DROPPED.values()) and
          looks_v47.DROPPED == tuple(DROPPED.values()) and
          all(layers.STYLES.get(s_, (None,))[0] == g_ for s_, g_ in (('PIPE_DREAM', 'MX PipeDream'),
                                                                     ('SPEAKER_WALL', 'MX SpeakerWall'))) and
          'SM_MACHINEHALL' in rigs.RIGS and 'SM_BACKLINE' in rigs.RIGS)
    rs = [k for k in rigs.ORDER if rigs.RIGS[k][1] == GROUP]
    check('the Song Machines\' eighteen rooms, the three newest last: %s' % ', '.join(rigs.RIGS[k][0] for k in RIGS),
          rs[-5:-2] == list(RIGS) and len(rs) == 20, rs)          # (v49: Factory Floor and Night Beach after them)
    lg = dict(layers.LOOK_GROUPS)
    looks = [TABLE[k][0] for k in TABLE]
    from mixxer.viz import looks_v49
    N49 = len(looks_v49.NEW)                    # (v49: round 21's seven Looks after them)
    kept47 = ['PENDULUM_WAVE', 'BEAT_CUBE', 'BEAT_LASERS', 'KNOT_TURNS', 'PULSE_SPHERE', 'CLOCK_SPHERE']
    check('the five Looks in the Song Machines section after the kept, each with its icon, kind and camera band; '
          'round 19\'s six kept there before them',
          looks_v48.NEW == looks and [k for k in looks_v47.NEW if k not in looks_v47.DROPPED] == kept47 and
          lg.get(GROUP)[-(len(looks) + len(kept47) + N49):len(lg.get(GROUP)) - N49] == kept47 + looks and
          all(k in layers.LOOKS and layers.LOOKS[k][2] in icons and k in layers.CAM_BAND and k in kinds.LOOK_KIND
              for k in looks), [k for k in looks if k not in layers.LOOKS], lg.get(GROUP)[-12:])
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
            m = surfaces.make(kind, 'T48 ' + kind)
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
          sorted(surfaces_v48.TECH) == sorted(SURFACES) and not clash and not failed, clash[:4], failed[:3])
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
    secs = info.get('sections', [])
    drop = next((s for s in secs if s.get('drop_start') or s.get('label') == 'Drop'), secs[len(secs) // 2])
    i0 = max(min(int((drop['start'] + 2.0) * fps), nk - 12 * fps), 1)
    FL = start + i0 + int(np.argmax(kick[i0:i0 + 5 * fps]))                    # on a kick in the later section
    F12 = start + int(12.0 * fps)
    log('song', info.get('name'), 'loud', FL, 'frames', nk)
    SPEC = {n: spec(n) for n in ('spec_mix', 'spec_bass', 'spec_vocals', 'spec_other', 'spec_drums')}
    SRC_SPEC = dict(groups.SPEC_SOURCES)
    BEAT, BAR = CH['ch_beat'].astype(np.float64), CH['ch_bar'].astype(np.float64)
    beat_frames = np.nonzero(np.floor(BEAT[1:]) > np.floor(BEAT[:-1]))[0] + 1      # (the frames a beat starts on)
    later = beat_frames[beat_frames > (FL - start)]

    def src_of(mo_, dflt_):
        m_ = layers.get_input(mo_, 'Source')
        return SPEC[SRC_SPEC.get(str(m_), dflt_)], str(m_)

    def level_np(S, f, band, iv):
        return np.clip(np.maximum(spec_at(S, f, band), 0.0) ** iv['Curve'] * iv['Gain'], 0.0, 1.0)

    # ------------------------------------------------------------------ the dropped Looks still apply (old files)
    for lk, gname in (('PIPE_DREAM', 'MX PipeDream'), ('SPEAKER_WALL', 'MX SpeakerWall')):
        layers.apply_look(lk)
        o_t, _m = mod_of(gname)
        check('the dropped %s Look still applies (files that use it)' % layers.LOOKS[lk][0], o_t is not None and
              mesh_at(o_t, FL)[0].shape[0] > 500)
    save()

    # ------------------------------------------------------------------ the new knobs off: round 19's machines
    R19 = ref_module()
    refs = {'MX PendulumWave': build_ref('MX PendulumWave', R19.build_pendulum_wave),
            'MX BeatCube': build_ref('MX BeatCube', R19.build_beat_cube)}
    check('round 19\'s Pendulum Wave and Beat Cube built from its own file beside this round\'s (version 1, not in use)',
          all(t_.get('mx_version') == 1 and t_.users == 0 for t_ in refs.values()) and
          all(bpy.data.node_groups[n_].get('mx_version') == 2 for n_ in refs),
          {n_: (t_.name, t_.get('mx_version'), t_.users) for n_, t_ in refs.items()})
    for key, gname in (('SM_PENDULUMWAVE', 'MX PendulumWave'), ('SM_BEATCUBE', 'MX BeatCube')):
        try:
            defaults.apply(key, sc)
            o, mo = mod_of(gname)
            for nm, v in NEW_OFF[gname]:
                layers.set_input(mo, nm, v)
            if gname == 'MX PendulumWave':            # (round 19's look: on its beam, on its floor)
                for nm, v in (('Frame', True), ('Floor', True), ('Longest', 2.5), ('Swing', 0.42),
                              ('Pass Glow', 0.6), ('Trails', 10), ('Trail Glow', 0.7)):
                    layers.set_input(mo, nm, v)
            else:
                layers.set_input(mo, 'Ease', 0.35)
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
            check('%s with its new knobs off: exactly round 19\'s machine, every point and attribute at three frames, and '
                  'their companions (%s) move nothing while they are off' % (
                      P[key][0], ', '.join(n for n, _v in NEW_SUB[gname])), all(same) and ok_, why, w_)
        except Exception:
            res['errors'].append((key, traceback.format_exc()))
            check('%s against round 19' % key, False, traceback.format_exc()[-400:])
        save()

    # ------------------------------------------------------------------ each new and changed preset in turn
    tech = dict(surfaces_v43.TECH, **surfaces_v44.TECH)
    for tm in (surfaces_v45.TECH, surfaces_v46.TECH, surfaces_v47.TECH, surfaces_v48.TECH):
        tech.update(tm)
    for k, (look, kinds_want, _room) in list(TABLE.items()) + list(CHANGED.items()):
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

    # ------------------------------------------------------------------ Flip Wall: every disc in every pattern
    try:
        defaults.apply('SM_FLIPWALL', sc)
        o, mo = mod_of('MX FlipWall')
        iv = {n: float(layers.get_input(mo, n)) for n in (
            'Low Band', 'High Band', 'Curve', 'Gain', 'Columns', 'Rows', 'Pitch', 'Disc Size', 'Height', 'Pattern',
            'Pattern Bars', 'Flip Time', 'Stagger', 'Bounce', 'Ring Speed', 'Ring Width', 'Ring Life', 'Wipe Beats',
            'Spiral Arms', 'Spiral Twist', 'On Glow', 'Glint', 'Kick')}
        S_fw, srcn = src_of(mo, 'spec_mix')
        cols, rows = int(iv['Columns']), int(iv['Rows'])
        n_d = cols * rows
        di = np.arange(n_d, dtype=np.float64)
        c_ = np.floor(di / rows)
        r_ = di - c_ * rows
        X = c_ - (cols - 1) * 0.5
        Y = r_ - (rows - 1) * 0.5
        d_ = np.sqrt(X * X + Y * Y)
        ux, uy = c_ / (cols - 1), r_ / (rows - 1)
        dmax = math.hypot((cols - 1) * 0.5, (rows - 1) * 0.5)
        sc_g = max(math.floor(min(cols / 5.5, rows / 7.2)), 1)
        gc = np.floor((c_ - math.floor((cols - 5 * sc_g) * 0.5)) / sc_g)
        gr = 6.0 - np.floor((r_ - math.floor((rows - 7 * sc_g) * 0.5)) / sc_g)
        in_g = (gc >= 0) & (gc <= 4) & (gr >= 0) & (gr <= 6)
        band_fw = iv['Low Band'] + (iv['High Band'] - iv['Low Band']) * ux ** 1.3
        K_on = onsets(CH, 'kick')
        win = (iv['Ring Life'] + iv['Flip Time'] + iv['Stagger']) * fps

        def fw_state(fq, now, pat_held):
            bar = at_t(BAR, fq)
            beat = at_t(BEAT, fq)
            pat = np.mod(np.floor(bar / max(iv['Pattern Bars'], 0.01)), 6.0) if pat_held < 0.5 else \
                np.full_like(fq, pat_held - 1.0)
            s_eq = ((r_ + 0.5) / rows < level_np(S_fw, sixteenth_np(BEAT, fq), band_fw, iv)).astype(float)
            ks = near(K_on, now, -win - 2.0, 0.0)[-4:]
            s_ring = np.zeros(n_d)
            for fk in ks:
                age = (fq - fk) / fps
                s_ring = np.maximum(s_ring, ((age >= 0) & (age < iv['Ring Life']) &
                                             (np.abs(d_ - age * iv['Ring Speed']) < iv['Ring Width'] * 0.5)))
            q = np.minimum(np.floor(frac(bar) * 4.0 + 0.001), 3.0)
            down = 1.0 - np.minimum(q, 1.0)
            rb = np.array(FW_DIGITS, np.float64)[q.astype(int), np.clip(gr, 0, 6).astype(int)]
            bit = np.mod(np.floor(rb / 2.0 ** (4.0 - np.clip(gc, 0, 4))), 2.0)
            s_count = np.abs(bit * in_g - down)
            k = np.floor(beat)
            front = frac(beat) / max(iv['Wipe Beats'], 0.01)
            proj = np.choose(np.mod(k, 4).astype(int), [ux, uy, 1.0 - ux, 1.0 - uy])
            stripes = np.mod(np.floor((c_ + r_) / 3.0), 2.0)
            s_wipe = np.abs(np.abs(stripes - np.mod(k, 2.0)) - (front > proj))
            delay = (c_ + r_) * 0.5 / max(cols + rows - 2, 1)
            s_check = np.mod(np.floor(c_ * 0.5) + np.floor(r_ * 0.5) + np.floor(beat - delay), 2.0)
            v = (np.arctan2(Y, X) / TAU + 0.5) * iv['Spiral Arms'] + d_ / max(dmax, 0.5) * iv['Spiral Twist'] + \
                k * 0.5
            s_spiral = np.mod(np.floor(v), 2.0)
            return np.choose(pat.astype(int), [s_eq, s_ring, s_count, s_wipe, s_check, s_spiral]), pat

        def fw_model(f, pat_held):
            now = float(f - start)
            stag = iv['Stagger'] * fps * ux
            flf = iv['Flip Time'] * fps
            sts = [fw_state(now - stag - flf * (kq + 0.5) / 4.0, now, pat_held) for kq in range(4)]
            s0, pat0 = sts[0]
            x = sum(s for s, _p in sts) / 4.0
            c1 = iv['Bounce']

            def back(v):
                w = v - 1.0
                return 1.0 + (c1 + 1.0) * w ** 3 + c1 * w * w
            e = np.where(s0 > 0.5, back(x), 1.0 - back(1.0 - x))
            return s0, x, e * math.pi, pat0

        def fw_mesh(f):
            co, at_ = mesh_v(o, f)
            dm = at_['mx_part'] < 2.5
            nv = int(dm.sum()) // n_d
            cd = co[dm].reshape(n_d, nv, 3)
            pd = at_['mx_part'][dm].reshape(n_d, nv)
            cen = cd.mean(1)
            off = np.stack([cd[i][pd[i] < 0.5].mean(0) for i in range(n_d)]) - cen
            ang = np.arctan2(-off[:, 2], -off[:, 1])
            ang = np.where(ang < -HALF_PI, ang + TAU, ang)
            return {k_: at_[k_][dm].reshape(n_d, nv)[:, 0] for k_ in ('mx_val', 'mx_age', 'mx_hit', 'mx_lvl', 'mx_u')}, \
                ang, cen
        # (a frame half way through a beat in each pattern's stretch, and one a frame after a beat, discs turning)
        pats_f = {}
        bar_now = BAR
        for p_ in range(6):
            idx = np.nonzero(np.mod(np.floor(bar_now / max(iv['Pattern Bars'], 0.01)), 6.0) == p_)[0]
            idx = idx[(idx > 2 * fps) & (idx < nk - 2)]
            bf = beat_frames[(beat_frames > (idx[len(idx) // 2] if len(idx) else 0))]
            if len(idx) and len(bf) > 1:
                pats_f[p_] = (start + int((bf[0] + bf[1]) // 2), start + int(bf[0]) + 1)
        rep = {}
        good = len(pats_f) == 6
        for p_, (fm, f1) in sorted(pats_f.items()):
            for f in (fm, f1):
                at_m, ang_m, cen = fw_mesh(f)
                s0, x, ang, pat0 = fw_model(f, iv['Pattern'])
                agree = float((np.abs(at_m['mx_val'] - s0) < 0.5).mean())
                xa = float((np.abs(at_m['mx_age'] - x) < 1e-4).mean())
                ok_x = np.abs(at_m['mx_age'] - x) < 1e-4
                da = float(np.abs(ang_m - ang)[ok_x].max()) if ok_x.any() else 9.0
                turning = int(((x > 0.01) & (x < 0.99)).sum())
                glint = float(np.abs(at_m['mx_hit'] - iv['Glint'] * np.sin(ang_m) ** 2)[ok_x].max()) if ok_x.any() \
                    else 9.0
                rep['%d@%d' % (p_, f)] = (round(agree, 4), round(xa, 4), round(da, 4), turning, round(glint, 4),
                                          int(pat0[0]))
                good = good and agree >= 0.985 and xa >= 0.985 and da < 0.02 and glint < 0.02 and \
                    int(pat0[0]) == p_ and (f == fm or turning > 0)
        # (Count: on four beats in a row the digits 1 2 3 4, each settled; Pattern held at Count)
        layers.set_input(mo, 'Pattern', 3)
        o.update_tag()
        iv['Pattern'] = 3.0
        digits_ok = []
        for b_ in later[:4]:
            f = start + int(b_) + int(0.5 / max(float(rate_np(BEAT, b_)), 0.002) * 1.0)
            at_m, ang_m, _cen = fw_mesh(f)
            s0, x, ang, _p = fw_model(f, 3.0)
            q = int(np.minimum(np.floor(frac(at(BAR, f - start)) * 4.0 + 0.001), 3.0))
            on = at_m['mx_val'] > 0.5
            digits_ok.append((q + 1, bool(np.array_equal(on, s0 > 0.5)), round(float(np.abs(ang_m - ang).max()), 4)))
        layers.set_input(mo, 'Pattern', 0)
        o.update_tag()
        rep['count'] = digits_ok
        res['info']['flipwall'] = rep
        check('Flip Dots: every disc of its %d x %d in each of the six patterns (EQ, Rings, Count, Wipe, Checker, Spiral '
              'in turn every %g bars, %s) - its state, how far over it is from its last %g s and its angle (eased past '
              'and back), half way through a beat and a frame after one (the change sweeping over); held on Count, the '
              'beat counted 1 2 3 4 on four beats running' % (cols, rows, iv['Pattern Bars'], srcn, iv['Flip Time']),
              good and len(digits_ok) == 4 and all(ok and da < 0.02 for _q, ok, da in digits_ok) and
              sorted(q for q, _o, _d in digits_ok) == sorted(set(q for q, _o, _d in digits_ok)), rep)
    except Exception:
        res['errors'].append(('flipwall', traceback.format_exc()))
        check('Flip Dots at work', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Ripple Tank: the water and its drops
    try:
        defaults.apply('SM_RIPPLETANK', sc)
        o, mo = mod_of('MX RippleTank')
        iv = {n: float(layers.get_input(mo, n)) for n in (
            'Size X', 'Size Y', 'Water Level', 'Speed', 'Wavelength', 'Packet', 'Decay', 'Amplitude', 'Life',
            'Kick Drop', 'Snare Drop', 'Hat Drop', 'Snare Gap', 'Hat Spread', 'Fall Time', 'Fall Height', 'Seed',
            'Dipper Waves', 'Dipper Gap', 'Waves a Beat')}
        seed = int(iv['Seed'])
        SX, SY, amp = iv['Size X'], iv['Size Y'], iv['Amplitude']
        lam, pk_, dec = max(iv['Wavelength'], 0.01), max(iv['Packet'], 0.01), max(iv['Decay'], 0.01)
        life_f, fall_f = iv['Life'] * fps, iv['Fall Time'] * fps
        KINDS = (('kick', 'kick', 7, 'Kick Drop', 0), ('snare', 'ch_snare', 5, 'Snare Drop', 10),
                 ('hats', 'ch_hats', 6, 'Hat Drop', 20))
        ON = {kd: onsets(CH, ch) for kd, ch, _n, _k, _s in KINDS}
        RND = {s_: bl_rand(seed + s_, nk + 2) for s_ in (10, 20, 21)}

        def drop_xy(kd, fh):
            fi = np.round(fh).astype(int)
            if kd == 'kick':
                return np.zeros_like(fh), np.zeros_like(fh)
            if kd == 'snare':
                side = np.where(RND[10][fi] > 0.5, 1.0, -1.0)
                return side * iv['Snare Gap'] * 0.5, np.full_like(fh, SY * 0.08)
            return (-0.5 + RND[20][fi]) * SX * iv['Hat Spread'], (-0.5 + RND[21][fi]) * SY * iv['Hat Spread']

        def water_np(f, px, py):
            now = float(f - start)
            h = np.zeros_like(px)
            for kd, ch, n_s, knob, _s in KINDS:
                hi = fall_f if kd != 'hats' else 0.0
                fl = near(ON[kd], now, -life_f, hi)[-n_s:]
                if not len(fl):
                    continue
                xs, ys = drop_xy(kd, fl)
                lev = np.clip(at(CH['ch_kick' if kd == 'kick' else ch], fl), 0.35, 1.0)
                A = lev * iv[knob] * amp
                for j in range(len(fl)):
                    tau = (now - fl[j]) / fps
                    if tau < 0:
                        continue
                    rr = np.hypot(px - xs[j], py - ys[j])
                    uu = rr - iv['Speed'] * tau
                    env = np.exp(-(uu / pk_) ** 2 - tau / dec) / np.sqrt(1.0 + rr / lam)
                    h = h - A[j] * env * np.cos(uu / lam * TAU)
            for sx in (-0.5, 0.5):
                rr = np.hypot(px - iv['Dipper Gap'] * sx, py - SY * 0.42)
                fr = now - rr / max(iv['Speed'], 0.01) * fps
                a_ = iv['Dipper Waves'] * amp * np.clip(at_t(CH['ch_bass'], fr) * 1.5, 0.0, 1.0)
                h = h + a_ * np.sin(at_t(BEAT, fr) * iv['Waves a Beat'] * TAU) / np.sqrt(1.0 + rr / lam)
            return h

        def drops_np(f):
            now = float(f - start)
            out = []
            for kd, _ch, _n, _k, _s in KINDS[:2]:
                fl = near(ON[kd], now, -life_f, fall_f)
                tau = (now - fl) / fps
                keep = (tau < 0) & (tau >= -iv['Fall Time'])
                fl, tau = fl[keep], tau[keep]
                xs, ys = drop_xy(kd, fl)
                tq = tau / max(iv['Fall Time'], 0.01)
                out += list(zip(xs, ys, iv['Water Level'] + tq * tq * iv['Fall Height']))
            return np.array(sorted(out)) if out else np.zeros((0, 3))
        rep, good = {}, True
        k_land = K_on = onsets(CH, 'kick')
        k_land = K_on[K_on > FL - start + 4]
        frames = [FL, FL + 3, start + int(k_land[0]) - 5 if len(k_land) else FL + 9]
        for f in frames:
            co, at_ = mesh_v(o, f)
            wm = at_['mx_part'] < 0.5
            hz = co[wm, 2] - iv['Water Level']
            hn = water_np(f, co[wm, 0], co[wm, 1])
            err = float(np.abs(hz - hn).max())
            dm = np.abs(at_['mx_part'] - 2.0) < 0.1
            nv_ = 16 * 7 + 2
            dc = co[dm].reshape(-1, nv_, 3).mean(1) if dm.any() else np.zeros((0, 3))
            dc = np.array(sorted(map(tuple, dc))) if len(dc) else dc
            dn = drops_np(f)
            derr = float(np.abs(dc - dn).max()) if len(dc) == len(dn) and len(dn) else (0.0 if len(dc) == len(dn)
                                                                                        else 9.0)
            rep[f] = (round(err, 6), round(float(np.abs(hn).max()), 4), len(dn), round(derr, 5))
            good = good and err < 2e-4 + 2e-3 * float(np.abs(hn).max()) and derr < 1e-3
        res['info']['rippletank'] = rep
        check('Ripple Tank: the water at every point (%d) the drops\' rings and the dippers\' waves worked out here - '
              'kicks in the middle, snares left or right, the hats scattered, each as loud as its hit - and every '
              'falling drop where it should be, landing on its hit' % int(wm.sum()),
              good and any(v[2] > 0 for v in rep.values()), rep)
    except Exception:
        res['errors'].append(('rippletank', traceback.format_exc()))
        check('Ripple Tank at work', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Harmonograph: the pen, the line, the beads
    try:
        defaults.apply('SM_HARMONOGRAPH', sc)
        o, mo = mod_of('MX Harmonograph')
        iv = {n: float(layers.get_input(mo, n)) for n in (
            'Bars per Figure', 'Cycles a Beat', 'Detune', 'Decay', 'Size', 'Height', 'Depth', 'Table Turn',
            'Points a Beat', 'Seed', 'Ink Glow', 'Beat Ink', 'Fresh Ink', 'Fresh Beats', 'Ghost', 'Ghost Bars',
            'Bead Flash', 'Kick', 'Pen Glow')}
        seed = int(iv['Seed'])
        FB = max(iv['Bars per Figure'], 0.01)
        Lb = FB * 4.0
        RNDH = {s_: bl_rand(seed + s_, 4096) for s_ in (1, 2, 3, 4, 5, 6, 9, 10)}

        def params_np(fig):
            i_ = int(round(fig)) % 4096
            ri = min(int(math.floor(RNDH[1][i_] * 8.0)), 7)
            a_, b_ = HG_RATIOS[ri]
            ps = [TAU * RNDH[2 + j][i_] for j in range(5)]
            ps[2] = ps[0] + (HALF_PI - 0.5) + RNDH[9][i_]
            ps[3] = ps[1] + (HALF_PI - 0.5) + RNDH[10][i_]
            return a_, b_, ps

        def pen_np(s, prm, s_ref):
            a_, b_, ps = prm
            s = np.asarray(s, np.float64)
            d1 = -math.log(max(iv['Decay'], 0.001)) / Lb
            e1, e2 = np.exp(-d1 * s), np.exp(-1.4 * d1 * s)
            ws = iv['Cycles a Beat'] * TAU * s
            dt = iv['Detune']
            x = (e1 * np.sin(ws * a_ + ps[0]) + 0.6 * e2 * np.sin(ws * (b_ + dt) + ps[1])) / 1.6
            y = (e1 * np.sin(ws * (a_ + dt) + ps[2]) + 0.6 * e2 * np.sin(ws * b_ + ps[3])) / 1.6
            z = e1 * np.sin(ws * (a_ + b_) * 0.5 + ps[4])
            th = iv['Table Turn'] * TAU * (s_ref - s) / Lb
            xr, yr = x * np.cos(th) - y * np.sin(th), x * np.sin(th) + y * np.cos(th)
            return np.stack([xr * iv['Size'], z * iv['Depth'], yr * iv['Size'] + iv['Height']], -1)
        rep, good = {}, True
        for f in (F12, FL, FL + 11):
            fr = f - start
            bar = float(at(BAR, fr))
            fig = math.floor(bar / FB)
            s_now = (bar - fig * FB) * 4.0
            prm = params_np(fig)
            co, at_ = mesh_v(o, f)
            tip = co[np.abs(at_['mx_part'] - 3.0) < 0.1].mean(0)
            e_tip = float(np.abs(tip - pen_np(s_now, prm, s_now)).max())
            nbead = int((np.abs(at_['mx_part'] - 2.0) < 0.1).sum()) // 42
            lm = at_['mx_part'] < 0.5
            rings_ = co[lm].reshape(-1, 6, 3).mean(1)
            ppb = iv['Points a Beat']
            n_line = math.floor(s_now * ppb) + 2
            s_i = np.minimum(np.arange(n_line) / ppb, s_now)
            want = pen_np(s_i, prm, s_now)
            e_line = float(np.abs(rings_ - want).max()) if len(rings_) == n_line else 9.0
            ago = s_now - s_i
            fpb = 1.0 / float(rate_np(BEAT, float(fr)))
            en = np.clip(at_t(CH['ch_energy'], fr - ago * fpb) * 1.6, 0.0, 1.0)
            lvl = iv['Ink Glow'] * (0.3 + 0.9 * en) + iv['Beat Ink'] * np.exp(-5.0 * frac(s_i)) * (en + 0.5) + \
                iv['Fresh Ink'] * np.exp(-ago / max(iv['Fresh Beats'], 0.01))
            lv_m = at_['mx_lvl'][lm].reshape(-1, 6)[:, 0]
            e_lvl = float(np.abs(lv_m - lvl).max() / max(float(lvl.max()), 1e-6)) if len(lv_m) == n_line else 9.0
            rep[f] = (round(s_now, 3), 'ratio %g:%g' % prm[:2], round(e_tip, 5), nbead, len(rings_), n_line,
                      round(e_line, 5), round(e_lvl, 5))
            good = good and e_tip < 2e-3 and nbead == math.floor(s_now) + 1 and e_line < 2e-3 and e_lvl < 2e-3
        res['info']['harmonograph'] = rep
        check('Harmonograph: the pen where the two pendulums put it, the figure\'s ratio and phases its own (the line '
              'from the figure\'s start to the pen, every point of it and as bright as the song was as it was drawn), '
              'a bead for every beat so far, a new figure every %g bars' % FB, good, rep)
    except Exception:
        res['errors'].append(('harmonograph', traceback.format_exc()))
        check('Harmonograph at work', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Iris Wall: every iris's opening
    try:
        defaults.apply('SM_IRISWALL', sc)
        o, mo = mod_of('MX IrisWall')
        layers.set_input(mo, 'Lens Detail', False)      # (v49: round 20's irises - the lens details are bl_v49's)
        layers.set_input(mo, 'Back Light', True)        # (v50: the Look bare - no lights, no glow: round 20's here)
        for nm_ in ('Light Glow', 'Ring Flash'):
            layers.set_input(mo, nm_, iface_default(mo.node_group, nm_))
        o.update_tag()
        iv = {n: float(layers.get_input(mo, n)) for n in (
            'Low Band', 'High Band', 'Curve', 'Gain', 'Columns', 'Rows', 'Blades', 'Closed', 'Open', 'Snap', 'Ease',
            'Blink', 'Blink Decay', 'Light Glow', 'Ring Flash', 'Flash Decay', 'Kick')}
        S_ir, srcn = src_of(mo, 'spec_mix')
        n_ir = int(iv['Columns'] * iv['Rows'])
        nbl = int(iv['Blades'])
        ui = np.arange(n_ir) / max(n_ir - 1, 1)
        band = iv['Low Band'] + (iv['High Band'] - iv['Low Band']) * ui ** 1.2
        rep, good = {}, True
        fs_ = [FL, FL + 2, start + int(later[1]) if len(later) > 1 else FL + 5]
        dbs = beat_frames[(np.mod(np.floor(at(BAR, beat_frames) * 4.0 + 0.001), 4.0) == 0) & (beat_frames > FL - start)]
        if len(dbs):
            fs_.append(start + int(dbs[0]))                         # (a downbeat: the blink)
        for f in fs_:
            fr = float(f - start)
            beat = float(at(BEAT, fr))
            e16 = float(snap_np(frac(beat * 4.0) / max(iv['Ease'], 0.01), iv['Snap']))
            lvc = level_np(S_ir, sixteenth_np(BEAT, fr), band, iv)
            lvp = level_np(S_ir, sixteenth_np(BEAT, fr, 1.0), band, iv)
            lv = lvp + e16 * (lvc - lvp)
            bt = beat_np(CH, fr, 0.3)
            blink = iv['Blink'] * bt['down'] * math.exp(-bt['phase'] * iv['Blink Decay'])
            opn = (iv['Closed'] + lv * (iv['Open'] - iv['Closed'])) * (1.0 - blink)
            co, at_ = mesh_v(o, f)
            bm = at_['mx_part'] < 0.5
            ov = at_['mx_val'][bm].reshape(n_ir, nbl, -1)[:, :, 0]
            e_open = float(np.abs(ov - opn[:, None]).max())
            lm = np.abs(at_['mx_part'] - 2.0) < 0.1
            kick_ = float(at(kick, fr))
            lw = lv * iv['Light Glow'] * (1.0 + max(kick_, 0.0) * iv['Kick'])
            lv_m = at_['mx_lvl'][lm].reshape(n_ir, -1)[:, 0]
            e_light = float(np.abs(lv_m - lw).max())
            rm = np.abs(at_['mx_part'] - 3.0) < 0.1
            ring_w = iv['Ring Flash'] * math.exp(-bt['phase'] * iv['Flash Decay']) * (1.0 + 0.8 * bt['down'])
            e_ring = float(np.abs(at_['mx_hit'][rm] - ring_w).max())
            rep[f] = (round(e_open, 6), round(e_light, 6), round(e_ring, 6), round(blink, 3),
                      [round(float(x), 2) for x in opn[:5]])
            good = good and e_open < 2e-4 and e_light < 2e-3 * max(1.0, float(lw.max())) and e_ring < 1e-3
        res['info']['iriswall'] = rep
        check('Iris Wall: each of its %d irises as open as its band (%s) at the 16th note, snapped there from the last; '
              'all of them blinking shut on the downbeat; every one of its %d blades at that opening; the lights '
              'behind by their bands, the rings flashing on the beat' % (n_ir, srcn, nbl), good, rep)
    except Exception:
        res['errors'].append(('iriswall', traceback.format_exc()))
        check('Iris Wall at work', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Gimbal: every ring's turn
    try:
        defaults.apply('SM_GIMBAL', sc)
        o, mo = mod_of('MX Gimbal')
        for nm_ in ('Land', 'Weight', 'Bounce'):      # (v49: round 20's steps - landing on the beat is bl_v49's)
            layers.set_input(mo, nm_, 0.0)
        o.update_tag()
        iv = {n: float(layers.get_input(mo, n)) for n in (
            'Rings', 'Turn', 'Divide', 'Ease', 'Snap', 'Alternate', 'Spin', 'Step Flash', 'Flash Decay')}
        K = int(iv['Rings'])

        def angles_np(fr):
            B = float(at(BEAT, fr))
            out = []
            for k in range(K):
                per = max(iv['Divide'], 1.0) ** (K - 1 - k)
                n = math.floor(B / per)
                since = B - n * per
                e = float(snap_np(since / max(iv['Ease'], 0.01), iv['Snap']))
                sgn = (-1.0 if k % 2 else 1.0) if iv['Alternate'] > 0.5 else 1.0
                out.append((iv['Turn'] * TAU * sgn * (n + e), iv['Step Flash'] * math.exp(-since * iv['Flash Decay'])))
            return out
        rep, good = {}, True
        fs_ = [FL, start + int(later[0]) + 1 if len(later) else FL + 1, start + int(later[2]) + 3 if len(later) > 2
               else FL + 4]
        for f in fs_:
            fr = float(f - start)
            angs = angles_np(fr)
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
        check('Gimbal: each of its %d rings turned about its pin by its steps so far - the innermost a %g turn every '
              'beat, each ring out every %g times as many - eased from the beat; each flashing as its step starts' % (
                  K, iv['Turn'], iv['Divide']), good, rep)
    except Exception:
        res['errors'].append(('gimbal', traceback.format_exc()))
        check('Gimbal at work', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Pendulum Wave 2: level, out of shot, on the beat
    try:
        defaults.apply('SM_PENDULUMWAVE', sc)
        o, mo = mod_of('MX PendulumWave')
        iv = {n: float(layers.get_input(mo, n)) for n in (
            'Pendulums', 'Spacing', 'Longest', 'Beam Height', 'Bob Size', 'Phrase Bars', 'Base Swings', 'Swing',
            'Follow', 'Level', 'Bob Height', 'Equal Swing', 'Beat Flash', 'Flash Decay', 'Downbeat', 'Beat Push',
            'Kick', 'Line Up Flash', 'Pass Glow', 'Pass on Beat')}
        fr_on = {n: bool(layers.get_input(mo, n)) for n in ('Frame', 'Floor')}
        N, M = int(iv['Pendulums']), max(iv['Base Swings'], 1.0)
        Ph = max(iv['Phrase Bars'], 0.01)
        ii = np.arange(N, dtype=np.float64)
        Lp = iv['Longest'] * M / (M + ii)

        def bob_np(fq):
            ph = frac(at_t(BEAT, fq))
            eo = 1.0 - (1.0 - ph) ** 3
            pb = at_t(BAR, fq) + iv['Beat Push'] * 0.25 * (eo - ph)
            u = frac(pb / Ph)
            en = np.clip(at_t(CH['ch_energy'], fq) * 1.7, 0.0, 1.0)
            A = iv['Swing'] * (1.0 + iv['Follow'] * (en - 1.0))
            wide = np.arcsin(np.minimum(iv['Longest'] * np.sin(A) / Lp, 0.95))
            A = A + iv['Equal Swing'] * (wide - A)
            th = A * np.cos(TAU * (M + ii) * u)
            piv = iv['Beam Height'] + iv['Level'] * (iv['Bob Height'] + Lp - iv['Beam Height'])
            x_ = (ii - (N - 1) * 0.5) * iv['Spacing']
            return np.stack([x_, Lp * np.sin(th), piv - Lp * np.cos(th)], -1), th, A, piv
        rep, good = {}, True
        bf_ = [start + int(b_) for b_ in later[:3]]
        for f in [F12, FL] + bf_:
            fr = float(f - start)
            co, at_ = mesh_v(o, f)
            bm = np.abs(at_['mx_part']) < 0.1
            cen = co[bm].reshape(N, -1, 3).mean(1)
            want, th, A, piv = bob_np(np.full(N, fr))
            e_pos = float(np.abs(cen - want).max())
            bt = beat_np(CH, fr, 0.25)
            flash = math.exp(-bt['phase'] * iv['Flash Decay']) * (1.0 + bt['down'] * iv['Downbeat'])
            u_now = float(frac(at(BAR, fr) / Ph))
            line_up = iv['Line Up Flash'] * math.exp(-u_now * Ph * 4.8)
            hit_w = iv['Beat Flash'] * flash + max(float(at(kick, fr)), 0.0) * iv['Kick'] + line_up
            e_hit = float(np.abs(at_['mx_hit'][bm].reshape(N, -1)[:, 0] - hit_w).max())
            rep[f] = (round(e_pos, 5), round(e_hit, 5), round(float(piv.min()), 2), round(bt['phase'], 3))
            good = good and e_pos < 2e-3 and e_hit < 2e-3 * max(1.0, hit_w)
        tops = Lp + iv['Bob Height']
        res['info']['pendulum2'] = rep
        check('Pendulum Wave 2: the bobs level at %g m, each hung from its own point %.1f to %.1f m up (out of shot), no '
              'beam or floor; every bob where its swing puts it, the swing pushed on each beat; every bob flashing on '
              'the beat, the downbeat brighter' % (iv['Bob Height'], tops.min(), tops.max()),
              good and iv['Level'] == 1.0 and not fr_on['Frame'] and not fr_on['Floor'] and tops.min() > 3.5, rep)
    except Exception:
        res['errors'].append(('pendulum2', traceback.format_exc()))
        check('Pendulum Wave 2', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Beat Cube 2: turns snapping from the beat
    try:
        defaults.apply('SM_BEATCUBE', sc)
        o, mo = mod_of('MX BeatCube')
        iv = {n: float(layers.get_input(mo, n)) for n in ('Ease', 'Snap', 'Beat Flash', 'Flash Decay')}
        rep, good = {}, True
        for b_ in later[:3]:
            for d in (1, 2, 4):
                f = start + int(b_) + d
                fr = float(f - start)
                bt = beat_np(CH, fr, iv['Ease'])
                xs = min(max(bt['phase'] / max(iv['Ease'], 0.01), 0.0), 1.0)
                e = (1.0 - iv['Snap']) * bt['ease'] + iv['Snap'] * (1.0 - (1.0 - xs) ** 3)
                co, at_ = mesh_v(o, f)
                e_m = float(np.abs(at_['mx_age'] - e).max())
                st = at_['mx_part'] > 0.5
                bfl = iv['Beat Flash'] * math.exp(-bt['phase'] * iv['Flash Decay']) * (1.0 + 0.6 * bt['down'])
                lo = float(at_['mx_hit'][st].min())
                rep['%d+%d' % (b_, d)] = (round(bt['phase'], 3), round(e, 3), round(e_m, 6), round(bfl, 3),
                                          round(lo, 3))
                good = good and e_m < 1e-4 and lo >= bfl - 1e-3
        res['info']['beatcube2'] = rep
        check('Beat Cube 2: each turn at full speed from the beat (snapping: %s of a quarter one frame after it), '
              'every sticker flashing as it starts' % ', '.join(str(v[1]) for k_, v in rep.items() if k_.endswith('+1')),
              good and iv['Snap'] == 1.0, rep)
    except Exception:
        res['errors'].append(('beatcube2', traceback.format_exc()))
        check('Beat Cube 2', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ the Color Corrections, round 2
    try:
        reg = all(k in vfx.VFX and k in vfx.BUILD and k in vfx.ORDER for k in NEWFX)
        cats = {}
        for k in vfx.ORDER:
            cats.setdefault(vfx.VFX[k]['cat'], []).append(k)
        bad_g, nodes_g = [], {}
        for k in NEWFX:
            try:
                nt = vfx.build_group('T48%s' % k, k)
                nodes_g[k] = len(nt.nodes)
                if any(not lk.is_valid for lk in nt.links) or not nt.nodes:
                    bad_g.append(k)
                bpy.data.node_groups.remove(nt)
            except Exception:
                bad_g.append((k, traceback.format_exc()[-200:]))
        check('the 13 new Visual FX for the corrections registered and each builds its compositor group, every link valid '
              '(%s); Line Art, Stained Glass, Mosaic, Engraving, Cel Shade and Pop Art in a new Graphic category' % nodes_g,
              reg and not bad_g and 'Graphic' in vfx.CATS and
              cats.get('Graphic') == ['lines', 'stained_glass', 'tiles', 'engrave', 'cel', 'popart'], bad_g, cats.get(
                  'Graphic'))
        CCK = vfxpresets.CC_ORDER
        bad_p = [k for k in CCK if k not in vfxpresets.PRESETS or k in vfxpresets.ORDER or
                 not all(e in vfx.VFX for e, _v in vfxpresets.PRESETS[k][2]) or len(vfxpresets.PRESETS[k][1]) < 30]
        new_cc = [k for k in CCK if k in vfxpresets.CC2]
        # (v49: five more dropped on the Song Machines 5 page, X-Ray rebuilt and the CRT kind last - round 20's effects
        # counted over all its chains, listed or not)
        used = sorted(set(e for k in vfxpresets.CC2 for e, _v in vfxpresets.PRESETS[k][2]))
        titles_ = [t for t, _ks in vfxpresets.CC_GROUPS]
        check('%d Color Corrections in ten kinds (%s; v49: CRT, v50: Screens and Glitches after them, v51: Codes & Signals), the %d of round 20 '
              'still listed among them, Graphic sixth; the '
              'dropped off the lists, their chains kept; between round 20\'s every new effect used (%s)' % (
                  len(CCK), ', '.join('%s %d' % (t, len(ks)) for t, ks in vfxpresets.CC_GROUPS), len(new_cc),
                  ', '.join(used)),
              len(CCK) == len(set(CCK)) == 93 and len(new_cc) == 21 and not bad_p and
              all(k in used for k in NEWFX) and titles_.index('Graphic') == 5 and
              len(vfxpresets.CC_GROUPS) == 10 and not any(k in CCK for k in CC_DROPPED) and
              all(k in vfxpresets.PRESETS for k in CC_DROPPED), bad_p[:3])
        vfxpresets.clear('master')
        vfxpresets.clear('master', cc=True)
        vfxpresets.apply('CLUB')
        vfxpresets.apply('CC_STAINEDGLASS')
        ch1 = [(it['type'], it.get('cc', '')) for it in fx.chain('master', 'visual')]
        vfxpresets.apply('CC_NEONNOIR')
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
        sg_ = [(e, 'CC_STAINEDGLASS') for e, _v in vfxpresets.PRESETS['CC_STAINEDGLASS'][2]]
        nn_ = [(e, 'CC_NEONNOIR') for e, _v in vfxpresets.PRESETS['CC_NEONNOIR'][2]]
        check('a new Color Correction sits last on the Stereo Out after its screen effects, another replaces it, a new '
              'screen-effects chain leaves it last, clearing the screen effects leaves it and clearing it leaves them',
              ch1 == [(e, '') for e in club] + sg_ and ch2 == [(e, '') for e in club] + nn_ and
              ch3 == [(e, '') for e in glitch] + nn_ and ch4 == nn_ and not ch5, ch1, ch2, ch3, ch4)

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
        check('picked in the Library\'s Visual FX tab (the %d Color Corrections under their six kinds, Graphic last) and '
              'in the Visual FX Presets menu\'s Color Corrections submenu' % len(vfxpresets.CC_ORDER),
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
        for k in list(TABLE) + list(CHANGED):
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
        ccd, ccbad = {}, []
        for k in [k for k in vfxpresets.CC_ORDER if k in vfxpresets.CC2]:
            try:
                vfxpresets.apply(k)
                p = os.path.join(OUT, 'cc_%s.png' % k)
                frame_png(sc, p, FL)
                a = pixels(p)
                ccd[k] = round(float(np.abs(a - a0).mean()), 4)
                if not np.isfinite(a).all() or ccd[k] < 0.003 or lum(a) < 0.004:
                    ccbad.append((k, ccd[k], round(lum(a), 4)))
            except Exception:
                res['errors'].append((k, traceback.format_exc()))
                ccbad.append((k, 'error'))
        vfxpresets.clear('master', cc=True)
        vfx.sync(sc)
        res['info']['cc_render'] = ccd
        check('every new Color Correction renders on the Kinetic Rain frame and changes it (%.3f to %.3f mean change), '
              'none black or broken' % (min(ccd.values() or [0]), max(ccd.values() or [0])),
              len(ccd) == len([k for k in vfxpresets.CC_ORDER if k in vfxpresets.CC2]) and not ccbad, ccbad)
        res['info']['render'] = {'lum': lums, 'clipped': clip, 'secs': secs_}
        # (the Harmonograph is thin lines of light on black - at a new figure's start a short stroke: lit, but dimmer)
        dark = {k: v for k, v in lums.items() if v < (0.004 if k == 'SM_HARMONOGRAPH' else 0.01)}
        blown = {k: v for k, v in clip.items() if v > 0.2}
        check('a frame of each new and changed preset renders lit, none blown out (mean %.3f to %.3f, %.1f %% clipped at '
              'most; %.1f to %.1f s at 20 %%)' % (
                  min(lums.values()), max(lums.values()), 100 * max(clip.values() or [0]), min(secs_.values() or [0]),
                  max(secs_.values() or [0])),
              len(lums) == len(TABLE) + len(CHANGED) and not dark and not blown, dark, blown)
        save()

    # ------------------------------------------------------------------ saved with a machine on and opened again
    defaults.apply('SM_FLIPWALL', sc)
    o, _mo = mod_of('MX FlipWall')
    n_before = mesh_at(o, FL)[3]
    fp = os.path.join(OUT, 'v48_saved.blend')
    bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True)
    bpy.ops.wm.open_mainfile(filepath=fp, load_ui=False)
    sc = bpy.context.scene
    o, mo = mod_of('MX FlipWall')
    m = layers.get_input(mo, 'Material') if mo is not None else None
    n_after = mesh_at(o, FL)[3] if o is not None else -1
    check('saved with Flip Dots on and opened again: its board in the Flip Disc surface, the same %d faces of discs and '
          'panel' % n_before, sc.get('mx_preset') == 'SM_FLIPWALL' and m is not None and
          m.get('mx_kind') == 'FLIPDISC' and n_after == n_before and n_before > 1000, n_after)
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
save()
n_ok = sum(1 for v in res['checks'].values() if v)
log('DONE %d/%d errors %d' % (n_ok, len(res['checks']), len(res['errors'])))
