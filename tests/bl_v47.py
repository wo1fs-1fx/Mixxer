"""Background test for v47 (the user, round 19: "can u continue building out new unique audio reactive presets"; on
the Song Machines 3 page Chladni Plate, Tesla Coil and Hit Galaxy dropped, the Accretion Disc "can u remove the blue
thing going in center top bottom", Laser Knots and Ferro Sphere "can we try to make some more variants that are my
synced to the beat"): four beat-locked Song Machines, the Beat panels of Laser Knots and Ferro Sphere and two variants
each, the jets off (viz/looks_v47.py, viz/groups_v47.py, viz/surfaces_v47.py; the Beat panels and the jets switch in
viz/groups_v46.py, the rooms Machine Hall and Backline in viz/rigs_list.py).

  the batch: 26 Song Machines in their group (last), 432 presets; Chladni Plate, Tesla Coil and Hit Galaxy off the
    presets and the Looks panel, their Looks, styles and rooms still there for the files that use them; each new one of
    its Look's kind, lit by a Song Machines room (two new); their Looks in the Song Machines section after the kept;
    the four styles, groups and surfaces registered, no knob a colour in one surface and a number in another
  the groups: the four new build clean; MX LaserKnots, MX FerroSphere and MX Horizon 2; the Beat panels off by
    default, and with them off the two machines exactly as round 18 built them (tests/ref/groups_v46_r18.py, the Mac's
    v46 file), every point and every attribute; the Horizon's jets gone at Jets 0 and as they were above it
  on Diluted 2, each new preset in turn: its layers in their surfaces, every driver simple, no NaN, Preset Settings
    with its colours and Its Technique
  the machines at work, against the song worked out here: Pendulum Wave's every bob and trail point and lining up on
    the phrase; Pipe Dream's every ball - one a hit, thrown from its pipe and landing on its target exactly on its
    frame; Beat Cube's every cubelet after the beat's moves, whole again at the cycle's end; Speaker Wall's cones'
    throws, its rings on the beat, its dust a ring a kick; Beat Lasers' and Knot Turns' every beam, their flash and
    chase; Pulse Sphere's and Clock Sphere's every point of the ball
  the Color Corrections ("can u also create a new series of 'color corrections' that range from vhs filters to oil
    paint to basic color corrections dither etc"): the ten new Visual FX build, the chains in their own section, one
    at a time last on the Stereo Out, listed by kind in the Library's Visual FX tab and the Visual FX Presets menu;
    each renders and changes the picture
  a frame of each renders lit; saved with a machine on and opened again

Blender -b --factory-startup --python bl_v47.py -- <src> <analysis_dir> <out_dir> [all|norender]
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
N_PRESETS = 498                 # (v51: Tile Turn dropped, 8 more Modular patches and 4 remixes; v50: Clockwork and Strandbeest dropped, the 11 Modular presets; v49: five more Song Machines and two beat Harmonographs; v46's 427, Chladni Plate, Tesla Coil and Hit Galaxy dropped, 4 machines, 4 variants; v48: Pipe Dream and Speaker Wall dropped, 5 more; v52: twelve more; v53: twelve more; v54: twelve more)
GROUP = 'Song Machines'
KEPT = ('SM_STEPCITY', 'SM_STEMRANGES', 'SM_SUMINAGASHI', 'SM_STEREOWINGS', 'SM_FERROBASS', 'SM_STEMRIVER',
        'SM_SOUNDKNOTS', 'SM_KICKSUNFLOWER', 'SM_SUMIPAPER', 'SM_MORPHOWINGS', 'SM_STEMTUNNEL', 'SM_EVENTHORIZON',
        'SM_KINETICRAIN', 'SM_WAVETUNNEL', 'SM_LASERKNOTS', 'SM_FERROSPHERE', 'SM_GLASSWING', 'SM_GOLDINK')
DROPPED = {'SM_CHLADNIPLATE': 'CHLADNI_PLATE', 'SM_TESLACOIL': 'TESLA_COIL', 'SM_HITGALAXY': 'HIT_GALAXY'}
# each new preset: its Look, its layers' surfaces, its room
TABLE = {
    'SM_PENDULUMWAVE': ('PENDULUM_WAVE', ['PENDULUM'], 'SM_VOID'),       # (v48: in the Void, hung from out of shot)
    'SM_PIPEDREAM': ('PIPE_DREAM', ['PIPEDREAM'], 'SM_MACHINEHALL'),
    'SM_BEATCUBE': ('BEAT_CUBE', ['BEATCUBE'], 'SM_STRIPS'),
    'SM_SPEAKERWALL': ('SPEAKER_WALL', ['SPEAKER'], 'SM_BACKLINE'),
    'SM_BEATLASERS': ('BEAT_LASERS', ['KNOTS'], 'SM_BLACKBOX'),
    'SM_KNOTTURNS': ('KNOT_TURNS', ['KNOTS'], 'SM_BLACKBOX'),
    'SM_PULSESPHERE': ('PULSE_SPHERE', ['FERRO'], 'SM_STRIPS'),
    'SM_CLOCKSPHERE': ('CLOCK_SPHERE', ['FERRO'], 'SM_STRIPS'),
}
GROUPS = {'MX PendulumWave': 2, 'MX PipeDream': 1, 'MX BeatCube': 2, 'MX SpeakerWall': 1, 'MX LaserKnots': 2,
          'MX FerroSphere': 2, 'MX Horizon': 2}
# (v48: Pipe Dream and Speaker Wall dropped as presets - their Looks kept for the files that use them, their machines
# checked through them; Pendulum Wave and Beat Cube 2, their new knobs off for round 19's checks here (bl_v48 checks
# them on); the group and the rooms hold v48's after these: bl_v48's)
DROPPED48 = {'SM_PIPEDREAM': 'PIPE_DREAM', 'SM_SPEAKERWALL': 'SPEAKER_WALL'}
KEPT48 = [k for k in TABLE if k not in DROPPED48]
NEW_OFF48 = {'MX PendulumWave': (('Level', 0.0), ('Equal Swing', 0.0), ('Beat Flash', 0.0), ('Pass on Beat', 0.0),
                                 ('Beat Push', 0.0)),
             'MX BeatCube': (('Snap', 0.0), ('Beat Flash', 0.0))}


def v1(gname):
    """(v48) A v2 machine's new knobs off on its layer: round 19's machine."""
    from mixxer.viz import layers
    o_, mo_ = mod_of(gname)
    for nm, v in NEW_OFF48.get(gname, ()):
        layers.set_input(mo_, nm, v)
    o_.update_tag()
    return o_, mo_
STYLE = {'PENDULUM_WAVE': 'MX PendulumWave', 'PIPE_DREAM': 'MX PipeDream', 'BEAT_CUBE': 'MX BeatCube',
         'SPEAKER_WALL': 'MX SpeakerWall'}
SURFACES = ('PENDULUM', 'PIPEDREAM', 'BEATCUBE', 'SPEAKER')
RIGS = ('SM_MACHINEHALL', 'SM_BACKLINE')
BEAT_OFF = {'MX LaserKnots': ('Beat Flash', 'Step Sweep', 'Chase', 'Spin per Beat'),
            'MX FerroSphere': ('Beat Pulse', 'Step Spin', 'Clock Hand')}
BEAT_SUB = {'MX LaserKnots': (('Flash Decay', 9.0), ('Downbeat', 3.0), ('Step Ease', 0.7)),
            'MX FerroSphere': (('Pulse Decay', 12.0), ('Downbeat', 2.0), ('Pulse Follows', 1.0), ('Step Ease', 0.6),
                               ('Hand Steps', 5), ('Hand Width', 1.2), ('Hand Trail', 0.6))}
TAU = 2.0 * math.pi


def log(*a):
    print('MXV47', *a, flush=True)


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


def ring_centres(co, nprof):
    """A tube's curve points: the middle of each ring of its profile's points (Curve to Mesh, no caps)."""
    n = len(co) // nprof
    return co[:n * nprof].reshape(n, nprof, 3).mean(1)


def flux(S, ft, bands):
    """_flux (InkPool's): the spectrum's rise over two frames, summed over the bands (frames floored, as spec_at)."""
    tot = 0.0
    for b in bands:
        tot = tot + np.maximum(spec_at(S, ft, b) - spec_at(S, np.asarray(ft, np.float64) - 2.0, b), 0.0)
    return tot


def eval_group_geo(build):
    """A small throwaway geometry-node tree (build(t, out) links its output) on an object: its evaluated mesh's
    points."""
    t = bpy.data.node_groups.new('T47', 'GeometryNodeTree')
    t.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    out = t.nodes.new('NodeGroupOutput')
    build(t, out)
    me = bpy.data.meshes.new('T47m')
    ob = bpy.data.objects.new('T47o', me)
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
    """Blender's own Random Value (a float, 0..1) for the IDs 0..n-1 at a seed, read off a throwaway tree - so the
    machines' scattered arcs and stars can be checked exactly."""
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


def wrap_pi(a):
    return (np.asarray(a, np.float64) + math.pi) % (2.0 * math.pi) - math.pi


def rot_z(p, ang):
    c, s = math.cos(ang), math.sin(ang)
    return np.stack([p[:, 0] * c - p[:, 1] * s, p[:, 0] * s + p[:, 1] * c, p[:, 2]], 1)



def rot_x(p, ang):
    c, s = math.cos(ang), math.sin(ang)
    return np.stack([p[:, 0], p[:, 1] * c - p[:, 2] * s, p[:, 1] * s + p[:, 2] * c], 1)


def frac(x):
    return x - np.floor(x)


def beat_np(CH, fr, ease):
    """_beat_clock at a whole frame, in float32 as the nodes work."""
    f32 = np.float32
    b = f32(at(CH['ch_beat'], fr))
    bar = f32(at(CH['ch_bar'], fr))
    ph = f32(b - np.floor(b))
    q = min(float(np.floor(f32((bar - np.floor(bar)) * f32(4.0) + f32(0.001)))), 3.0)
    e = min(max(float(ph) / max(ease, 0.01), 0.0), 1.0)
    return {'phase': float(ph), 'count': float(np.floor(b)), 'quarter': q, 'down': 1.0 - min(q, 1.0),
            'ease': e * e * (3.0 - 2.0 * e), 'bar': float(bar)}


def ref_module():
    """Round 18's groups_v46 (the Mac's v46 file), loaded as a module of the package: the machines as they were."""
    spec = importlib.util.spec_from_file_location('mixxer.viz.groups_v46_r18',
                                                  os.path.join(HERE, 'ref', 'groups_v46_r18.py'))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_ref(name, builder):
    """The round-18 group built beside the current one (as '<name> R18'), the current left as it was."""
    cur = bpy.data.node_groups.get(name)
    if cur is not None:
        cur.name = name + ' CUR'
    t = builder()
    t.name = name + ' R18'
    if cur is not None:
        cur.name = name
    return t


def copy_inputs(src_mod, dst_mod):
    """Every input the destination's group has, set by name from the source modifier's."""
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


try:
    import mixxer
    mixxer.register()
    from mixxer import adjust, bake, defaults, kinds
    from mixxer.viz import groups, layers, rigs, materials, surfaces, surfaces_v43, surfaces_v44, surfaces_v45
    from mixxer.viz import surfaces_v46, surfaces_v47, looks_v44, looks_v45, looks_v46, looks_v47
    from mixxer.viz import groups_v45 as G45, groups_v46 as G46, groups_v47 as G47, scene as stage
    P = defaults.PRESETS
    icons = set(bpy.types.UILayout.bl_rna.functions['label'].parameters['icon'].enum_items.keys())

    # ================================================================== the batch
    sm = [k for k in defaults.ORDER if P[k][1] == GROUP]
    bad = []
    for k, (look, _ks, room) in [(k_, v_) for k_, v_ in TABLE.items() if k_ not in DROPPED48]:
        sp = P[k][4] if k in P else {}
        rk = sp.get('rig') if isinstance(sp.get('rig'), str) else (sp.get('rig') or (None,))[0]
        if k not in P or sp.get('look') != look or kinds.preset_kind(k) != kinds.LOOK_KIND.get(look) or \
                P[k][2] not in icons or rk != room or rigs.RIGS[rk][1] != GROUP or len(P[k][3]) < 80 or \
                sp.get('blend_of') or sp.get('fuse'):
            bad.append((k, sp.get('look'), kinds.preset_kind(k) if k in P else None, rk))
    check('%d Song Machines in their group, last - the eighteen kept, then the eight new; %d presets in all; each new '
          'one of its Look\'s kind and lit by a Song Machines room' % (len(sm), len(P)),
          sm[:len(KEPT) + len(KEPT48)] == list(KEPT) + KEPT48 and len(P) == N_PRESETS and list(defaults.ARTISTS[-2:]) == [GROUP, 'Modular'] and
          [g for g, _k in defaults.GROUPS][-2:] == [GROUP, 'Modular'] and dict(defaults.GROUPS)[GROUP] == sm and not bad, bad[:3], sm)
    check('Chladni Plate, Tesla Coil and Hit Galaxy dropped: off the presets and the Looks panel; their Looks, styles, '
          'kinds and rooms (Plate Lab, Tesla Lab) still there for the files that use them',
          not any(k in P for k in DROPPED) and all(lk in layers.LOOKS and lk in kinds.LOOK_KIND and
                                                   all(lk not in ks for _t, ks in layers.LOOK_GROUPS)
                                                   for lk in DROPPED.values()) and
          looks_v46.DROPPED == tuple(DROPPED.values()) and
          all(layers.STYLES.get(s_, (None,))[0] == g_ for s_, g_ in (('CHLADNI', 'MX Chladni'), ('TESLA', 'MX Tesla'),
                                                                     ('GALAXY', 'MX Galaxy'))) and
          'SM_PLATELAB' in rigs.RIGS and 'SM_TESLALAB' in rigs.RIGS)
    rs = [k for k in rigs.ORDER if rigs.RIGS[k][1] == GROUP]
    check('the Song Machines\' fifteen rooms, the two new: %s' % ', '.join(rigs.RIGS[k][0] for k in RIGS),
          rs[-7:-5] == list(RIGS) and len(rs) == 20, rs)          # (v49: Factory Floor and Night Beach after them)
    lg = dict(layers.LOOK_GROUPS)
    looks = [TABLE[k][0] for k in KEPT48]
    kept46 = ['EVENT_HORIZON', 'KINETIC_RAIN', 'WAVE_TUNNEL', 'LASER_KNOTS', 'FERRO_SPHERE', 'GLASSWING', 'GOLD_INK']
    check('the eight Looks in the Song Machines section after the kept, each with its icon, kind and camera band; '
          'round 18\'s seven kept there before them',
          looks_v47.NEW == looks and looks_v46.NEW == kept46 and
          lg.get(GROUP)[:len(looks_v44.NEW) + len(looks_v45.NEW) + len(kept46) + len(looks)] ==
          list(looks_v44.NEW) + list(looks_v45.NEW) + kept46 + looks and
          all(k in layers.LOOKS and layers.LOOKS[k][2] in icons and k in layers.CAM_BAND and k in kinds.LOOK_KIND
              for k in looks), [k for k in looks if k not in layers.LOOKS], lg.get(GROUP))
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
            m = surfaces.make(kind, 'T47 ' + kind)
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
          sorted(surfaces_v47.TECH) == sorted(SURFACES) and not clash and not failed, clash[:4], failed[:3])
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
    dflt = {n: iface_default(bpy.data.node_groups[g_], n) for g_, ns in BEAT_OFF.items() for n in ns}
    dflt['Jets'] = iface_default(bpy.data.node_groups['MX Horizon'], 'Jets')
    check('the Beat panels off by default and the Accretion Disc\'s jets too (%s)' % dflt,
          all(v == 0.0 for v in dflt.values()))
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
                               'ch_beat', 'ch_bar', 'ch_drop', 'ch_kick_acc', 'ch_bass_hit', 'ch_other_hit',
                               'ch_energy', 'ch_vocals_gate')}
    kick = CH['ch_kick']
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
    log('song', info.get('name'), 'loud', FL, 'frames', nk, 'wave rate', rate)
    SPEC = {n: spec(n) for n in ('spec_mix', 'spec_bass', 'spec_vocals', 'spec_other', 'spec_drums')}
    f32 = np.float32
    SRC_SPEC = dict(groups.SPEC_SOURCES)

    def src_of(mo_, dflt):
        m_ = layers.get_input(mo_, 'Source')
        return SPEC[SRC_SPEC.get(str(m_), dflt)], str(m_)

    def cv(name, fr_):
        return float(at(CH[name], fr_))

    def bands_round(band):
        """A band rounded as spec_at, and its neighbour where the band lies within a hair of half way (float32 might
        round it the other way)."""
        band = np.asarray(band, np.float64)
        b_r = np.floor(band + 0.5)
        fb = band - np.floor(band)
        alt = np.where(np.abs(fb - 0.5) < 1e-3, np.where(fb < 0.5, b_r + 1.0, b_r - 1.0), b_r)
        return b_r, alt

    # ------------------------------------------------------------------ the dropped Looks still apply (old files)
    for lk, gname in (('CHLADNI_PLATE', 'MX Chladni'), ('TESLA_COIL', 'MX Tesla'), ('HIT_GALAXY', 'MX Galaxy')):
        layers.apply_look(lk)
        o_t, _m = mod_of(gname)
        check('the dropped %s Look still applies (files that use it)' % layers.LOOKS[lk][0], o_t is not None and
              mesh_at(o_t, FL)[0].shape[0] > 500)
    save()

    # ------------------------------------------------------------------ the Beat panels off: round 18's machines
    R18 = ref_module()
    refs = {'MX LaserKnots': build_ref('MX LaserKnots', R18.build_laser_knots),
            'MX FerroSphere': build_ref('MX FerroSphere', R18.build_ferro_sphere),
            'MX Horizon': build_ref('MX Horizon', R18.build_horizon)}
    check('round 18\'s three machines built from its own file beside this round\'s (version 1, not in use)',
          all(t_.get('mx_version') == 1 and t_.users == 0 for t_ in refs.values()) and
          all(bpy.data.node_groups[n_].get('mx_version') == 2 for n_ in refs),
          {n_: (t_.name, t_.get('mx_version'), t_.users) for n_, t_ in refs.items()})
    for key, gname in (('SM_LASERKNOTS', 'MX LaserKnots'), ('SM_FERROSPHERE', 'MX FerroSphere')):
        try:
            defaults.apply(key, sc)
            o, mo = mod_of(gname)
            o2, m2 = twin(o, refs[gname])
            same, why = [], []
            for f in (F12, FL, FL + 7):
                ok_, w_ = same_mesh(mesh_v(o, f), mesh_v(o2, f))
                same.append(ok_)
                why.append(w_)
            # (while off, the panel's other knobs move nothing)
            for nm, v in BEAT_SUB[gname]:
                layers.set_input(mo, nm, v)
            o.update_tag()
            ok_, w_ = same_mesh(mesh_v(o, FL), mesh_v(o2, FL))
            bpy.data.objects.remove(o2)
            check('%s with its Beat panel off: exactly round 18\'s machine, every point and attribute at three frames, '
                  'and the panel\'s other knobs move nothing while it is off' % layers.LOOKS[
                      P[key][4]['look']][0], all(same) and ok_, why, w_)
        except Exception:
            res['errors'].append((key, traceback.format_exc()))
            check('%s against round 18' % key, False, traceback.format_exc()[-400:])
        save()
    try:
        defaults.apply('SM_EVENTHORIZON', sc)
        o, mo = mod_of('MX Horizon')
        jets0 = float(layers.get_input(mo, 'Jets'))
        co0, at0 = mesh_v(o, FL)
        n_jet0 = int((np.abs(at0['mx_part'] - 4.0) < 0.1).sum())
        o2, m2 = twin(o, refs['MX Horizon'])
        layers.set_input(m2, 'Jets', 0.0)
        o2.update_tag()
        co_r, at_r = mesh_v(o2, FL)
        keep = np.abs(at_r['mx_part'] - 4.0) > 0.1
        same_rest = co_r[keep].shape == co0.shape and np.array_equal(co_r[keep], co0)
        layers.set_input(mo, 'Jets', 2.5)
        layers.set_input(m2, 'Jets', 2.5)
        o.update_tag()
        o2.update_tag()
        ok_j, w_j = same_mesh(mesh_v(o, FL), mesh_v(o2, FL))
        bpy.data.objects.remove(o2)
        check('the Accretion Disc without its jets (Jets %s): none of their %d points, the disc, halo, ring, shadow and '
              'stars exactly as round 18 drew them; with Jets up the jets back exactly as they were' % (
                  jets0, int((~keep).sum())), jets0 == 0.0 and n_jet0 == 0 and same_rest and ok_j and (~keep).sum() > 100,
              w_j, co0.shape, co_r[keep].shape)
    except Exception:
        res['errors'].append(('horizon', traceback.format_exc()))
        check('the Accretion Disc without its jets', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ each new preset in turn
    tech = dict(surfaces_v43.TECH, **surfaces_v44.TECH)
    for tm in (surfaces_v45.TECH, surfaces_v46.TECH, surfaces_v47.TECH):
        tech.update(tm)
    for k, (look, kinds_want, _room) in [(k_, v_) for k_, v_ in TABLE.items() if k_ not in DROPPED48]:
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

    # ------------------------------------------------------------------ Pendulum Wave: every bob, lining up
    try:
        defaults.apply('SM_PENDULUMWAVE', sc)
        o, mo = v1('MX PendulumWave')
        iv = {n: float(layers.get_input(mo, n)) for n in (
            'Pendulums', 'Spacing', 'Longest', 'Beam Height', 'Bob Size', 'Phrase Bars', 'Base Swings', 'Swing',
            'Follow', 'Trails', 'Trail Step')}
        N, M = int(iv['Pendulums']), max(iv['Base Swings'], 1.0)
        Ph = max(iv['Phrase Bars'], 0.01)
        K = int(iv['Trails'])
        ii = np.arange(N, dtype=np.float64)
        Lp = iv['Longest'] * M / (M + ii)
        xs = (ii - (N - 1) * 0.5) * iv['Spacing']

        def swing_np(i_, fq):
            u = frac(at_t(CH['ch_bar'], fq) / Ph)
            en = np.clip(at_t(CH['ch_energy'], fq) * 1.7, 0.0, 1.0)
            A = iv['Swing'] * ((1.0 - iv['Follow']) + iv['Follow'] * en)
            return A * np.cos(2.0 * math.pi * (M + i_) * u), A

        def bob_np(i_, fq):
            th, A = swing_np(i_, fq)
            L_ = iv['Longest'] * M / (M + i_)
            x_ = (i_ - (N - 1) * 0.5) * iv['Spacing']
            return np.stack([x_, L_ * np.sin(th), iv['Beam Height'] - L_ * np.cos(th)], -1), th, A
        bars_ = CH['ch_bar']
        ph_idx = np.where(np.floor(bars_[1:] / Ph) > np.floor(bars_[:-1] / Ph))[0]
        f_line = start + int(ph_idx[min(1, len(ph_idx) - 1)]) + 1 if len(ph_idx) else FL
        rep_ = {}
        for f in (F12, f_line, FL):
            fr = f - start
            co, at_ = mesh_v(o, f)
            bm = np.abs(at_['mx_part']) < 0.1
            cen = co[bm].reshape(N, -1, 3).mean(1)
            want, th, A = bob_np(ii, np.full(N, float(fr)))
            tm = np.abs(at_['mx_part'] - 2.0) < 0.1
            tc = ring_centres(co[tm], 6)
            jj = np.tile(np.arange(K, dtype=np.float64), N)
            ip = np.repeat(ii, K)
            tw, _t, _a = bob_np(ip, fr - jj * iv['Trail Step'])
            rep_[f] = {'bobs': int(len(cen)), 'off': float(np.abs(cen - want).max()),
                       'trail_off': float(np.abs(tc - tw).max()) if tc.shape == tw.shape else 9.0,
                       'spread': round(float(np.std(th / np.maximum(A, 1e-6))), 3),
                       'u': round(float(frac(at(bars_, fr) / Ph)), 4)}
        res['info']['pendulum'] = rep_
        check('Pendulum Wave: every bob (%d) where its swing puts it - pendulum i making %g + i swings a %g-bar phrase '
              '(%.4f mm off), every trail point where it was (%.4f mm off); all lined up as the phrase turns over (%s of '
              'the way in: spread %.3f, against %.3f mid-phrase)' % (
                  N, M, Ph, 1000.0 * max(r['off'] for r in rep_.values()),
                  1000.0 * max(r['trail_off'] for r in rep_.values()), rep_[f_line]['u'], rep_[f_line]['spread'],
                  rep_[FL]['spread']),
              all(r['bobs'] == N and r['off'] < 2e-4 and r['trail_off'] < 2e-4 for r in rep_.values()) and
              rep_[f_line]['spread'] < 0.25 and rep_[f_line]['u'] < 0.01, rep_)
    except Exception:
        res['errors'].append(('pendulum', traceback.format_exc()))
        check('Pendulum Wave', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Pipe Dream: a ball a hit, landing on it
    try:
        layers.apply_look('PIPE_DREAM')               # (v48: dropped as a preset, its Look kept for the files)
        o, mo = mod_of('MX PipeDream')
        iv = {n: float(layers.get_input(mo, n)) for n in (
            'Flight', 'Gravity', 'Bounce', 'Afterlife', 'Ball Size', 'Scatter', 'Seed', 'Low Note Band',
            'High Note Band')}
        seed = int(iv['Seed'])
        BR = iv['Ball Size']
        g_ = iv['Gravity']
        Sb = SPEC['spec_bass']

        def onsets(ch):
            f_ = np.arange(nk)
            if ch == 'kick':
                kc = np.floor(CH['ch_kick_acc'] + 0.5)
                kp = np.floor(at(CH['ch_kick_acc'], f_ - 1.0) + 0.5)
                return (kc > kp) | ((f_ < 0.5) & (kc > 0.5))
            v = CH[ch]
            return (v > 0.5) & (at(v, f_ - 1.0) <= 0.5)
        R = {s_: bl_rand(seed + s_, nk) for s_ in (1, 2, 3)}

        def balls_np(F):
            out = []
            for kind, ch in (('kick', 'kick'), ('snare', 'ch_snare'), ('hats', 'ch_hats'), ('bass', 'ch_bass_hit')):
                Tf = float(f32(f32(G47.PD_FLIGHT[kind] * max(iv['Flight'], 0.05)) * f32(fps)))
                lo = float(f32(F) - f32(f32(iv['Afterlife']) * f32(fps)))
                fh_ = np.where(onsets(ch))[0].astype(np.float64)
                fh_ = fh_[(fh_ >= lo) & (fh_ <= float(f32(F) + f32(Tf)))]
                for fh in fh_:
                    i_ = int(fh)
                    if kind == 'bass':
                        s_ = np.maximum(Sb[i_, :25], 0.0)
                        w_ = s_ ** 4
                        pk = ((w_ * np.arange(25)).sum() + 1e-6 * 12.0) / (w_.sum() + 1e-6)
                        bq = np.clip((pk - iv['Low Note Band']) / max(iv['High Note Band'] - iv['Low Note Band'], 0.5),
                                     0.0, 1.0)
                        b_ = math.floor(bq * 7.0 + 0.5)
                        pipe = G47.PD_BAR_PIPE[b_]
                        P_ = np.array([G47.PD_BAR0 + G47.PD_BAR_DX * b_, G47.PD_BAR_Y - 0.2 + 0.4 * R[3][i_],
                                       G47.PD_BAR_Z + BR])
                        edge = abs(bq * 7.0 - math.floor(bq * 7.0) - 0.5) < 1e-3
                    else:
                        pipe = G47.PD_TARGETS.index((kind, 0))
                        cx, cy, cz = G47._pd_centre(kind, 0)
                        ang = TAU * R[1][i_]
                        if kind == 'hats':
                            rr = (0.2 + 0.22 * R[2][i_]) * min(iv['Scatter'], 1.35)
                            top = cz + 0.025 - (rr - 0.07) / 0.51 * 0.05
                        else:
                            rr = math.sqrt(R[2][i_]) * {'kick': 0.32, 'snare': 0.18}[kind] * iv['Scatter']
                            top = cz
                        P_ = np.array([cx + rr * math.cos(ang), cy + rr * math.sin(ang), top + BR])
                        b_, edge = -1, False
                    Lx, Ly, Lz = G47._pd_mouth(pipe)
                    L_ = np.array([Lx, Ly, Lz])
                    s_ = min(max((F - fh + Tf) / Tf, 0.0), 1.0)
                    Ts = Tf / fps
                    Hh = g_ * Ts * Ts / 8.0
                    fly = L_ + (P_ - L_) * s_ + np.array([0.0, 0.0, 4.0 * Hh * s_ * (1.0 - s_)])
                    tau = max((F - fh) / fps, 0.0)
                    d_ = (P_ - L_) / Ts
                    vout = np.array([d_[0] * 0.32, d_[1] * 0.32, abs(d_[2] - 4.0 * Hh / Ts) * iv['Bounce']])
                    aft = P_ + vout * tau + np.array([0.0, 0.0, -0.5 * g_ * tau * tau])
                    out.append({'kind': kind, 'fh': fh, 'pos': aft if F > fh else fly, 'P': P_, 'L': L_, 's': s_,
                                'bar': b_, 'edge': edge})
            return out
        rep_ = {}
        landed_off, nl = [], 0
        hits_all = {kind: np.where(onsets(ch))[0] for kind, ch in (('kick', 'kick'), ('snare', 'ch_snare'),
                                                                     ('hats', 'ch_hats'), ('bass', 'ch_bass_hit'))}
        for f in (F12, FL, FL + 5):
            fr = f - start
            co, at_ = mesh_v(o, f)
            bm = np.abs(at_['mx_part'] - 5.0) < 0.1
            cen = co[bm].reshape(-1, 42, 3).mean(1) if bm.sum() % 42 == 0 else np.zeros((0, 3))
            want = balls_np(float(fr))
            wp = np.array([w['pos'] for w in want]) if want else np.zeros((0, 3))
            ok_n = len(cen) == len(wp)
            # (each ball worked out here against the nearest the machine made: the instruments' clouds join in an
            # order of Blender's own)
            err = np.array([float(np.linalg.norm(cen - w_, axis=1).min()) for w_ in wp]) if ok_n and len(wp) else \
                np.zeros(1)
            sus = np.array([w['edge'] for w in want], bool) if want else np.zeros(0, bool)
            err_c = err[~sus] if ok_n and len(sus) == len(err) else err
            for j, w in enumerate(want):
                if ok_n and w['fh'] == fr:
                    landed_off.append(float(np.linalg.norm(cen - w['P'], axis=1).min()))
                    nl += 1
            rep_[f] = {'balls': int(len(cen)), 'want': len(wp), 'off': float(err_c.max()) if len(err_c) else 0.0,
                       'by': {kd: sum(1 for w in want if w['kind'] == kd) for kd in ('kick', 'snare', 'hats', 'bass')},
                       'bars': sorted(set(w['bar'] for w in want if w['bar'] >= 0))}
        # (a hit's own frame: its ball on its target; a flight before it, at its pipe's mouth)
        kick_h = [int(h) for h in hits_all['kick'] if 40 < h < nk - 40]
        for h in kick_h[:3]:
            co, at_ = mesh_v(o, start + h)
            bm = np.abs(at_['mx_part'] - 5.0) < 0.1
            cen = co[bm].reshape(-1, 42, 3).mean(1)
            want = balls_np(float(h))
            for j, w in enumerate(want):
                if w['fh'] == h and len(cen) == len(want):
                    landed_off.append(float(np.linalg.norm(cen - w['P'], axis=1).min()))
                    nl += 1
        res['info']['pipe_dream'] = dict(rep_, landed=landed_off,
                                         hits={k_: len(v_) for k_, v_ in hits_all.items()})
        check('Pipe Dream: a ball for every hit in flight or bouncing off (%s at the loud kick), each where its flight '
              'puts it - thrown %s s before its hit from its pipe\'s mouth, arcing as gravity has it - (%.4f mm off at '
              'most); on its hit\'s own frame each on its target exactly (%d landings, %.5f mm off); the bass\'s notes '
              'on bars %s' % (
                  rep_[FL]['by'], {k_: round(v_ * iv['Flight'], 2) for k_, v_ in G47.PD_FLIGHT.items()},
                  1000.0 * max(r['off'] for r in rep_.values()), nl,
                  1000.0 * max(landed_off or [9.0]), sorted(set(b for r in rep_.values() for b in r['bars']))),
              all(r['balls'] == r['want'] and r['off'] < 5e-4 for r in rep_.values()) and nl >= 3 and
              max(landed_off) < 2e-4 and rep_[FL]['want'] >= 4, rep_)
    except Exception:
        res['errors'].append(('pipe_dream', traceback.format_exc()))
        check('Pipe Dream', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Beat Cube: a slice a beat, whole again
    try:
        defaults.apply('SM_BEATCUBE', sc)
        o, mo = v1('MX BeatCube')
        iv = {n: float(layers.get_input(mo, n)) for n in (
            'Size', 'Gap', 'Height', 'Spin', 'Tilt', 'Moves', 'Ease', 'Seed', 'Kick Burst')}
        mids = bool(layers.get_input(mo, 'Middle Slices'))
        Mv = int(min(max(math.floor(iv['Moves'] + 0.5), 1), G47.MAX_MOVES))
        Lc = 2 * Mv
        seed = int(iv['Seed'])
        RA, RL, RD = bl_rand(seed + 11, 4096), bl_rand(seed + 12, 4096), bl_rand(seed + 13, 4096)
        ci = np.arange(27)
        home = np.stack([ci % 3 - 1, (ci // 3) % 3 - 1, ci // 9 - 1], 1).astype(np.float64)

        def axis_rot(a, ang):
            c, s = math.cos(ang), math.sin(ang)
            if a == 0:
                return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
            if a == 1:
                return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
            return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])

        def cube_np(fr):
            bt = beat_np(CH, fr, iv['Ease'])
            cyc = math.floor(bt['count'] / Lc)
            step = bt['count'] - cyc * Lc
            pos = home.copy()
            rot = np.tile(np.eye(3), (27, 1, 1))
            turning = 0
            for k in range(Lc):
                m = k if k < Mv else Lc - 1 - k
                ident = int(cyc * 16 + m)
                a = min(int(math.floor(RA[ident] * 3.0)), 2)
                lay = min(math.floor(RL[ident] * 3.0), 2) - 1 if mids else (2.0 if RL[ident] > 0.5 else 0.0) - 1.0
                dsg = (1.0 if RD[ident] > 0.5 else -1.0) * (1.0 if k < Mv else -1.0)
                amount = min(max(step + bt['ease'] - k, 0.0), 1.0)
                sel = np.abs(pos[:, a] - lay) < 0.5
                if k == step:
                    turning = int(sel.sum())
                Rk = axis_rot(a, dsg * amount * math.pi / 2.0)
                pos[sel] = pos[sel] @ Rk.T
                rot[sel] = Rk @ rot[sel]
            pos = pos * (1.0 + iv['Kick Burst'] * max(float(at(CH['ch_kick'], fr)), 0.0))
            spin = bt['bar'] * iv['Spin'] * TAU + math.pi / 4.0
            p = rot_x(rot_z(pos, spin), iv['Tilt']) * iv['Size']
            p[:, 2] += iv['Height']
            return p, rot, step, bt, turning, spin
        beat_v = CH['ch_beat']
        fr_all = np.arange(60, nk - 2)
        ph_all = frac(beat_v[fr_all])
        cnt_all = np.floor(beat_v[fr_all])
        st_all = cnt_all - np.floor(cnt_all / Lc) * Lc
        solved_fr = fr_all[(st_all == Lc - 1) & (ph_all > iv['Ease'] + 0.1) & (ph_all < 0.95)]
        mid_fr = fr_all[(ph_all > 0.35 * iv['Ease']) & (ph_all < 0.65 * iv['Ease']) & (st_all == 2)]
        frames_ = [int(solved_fr[len(solved_fr) // 2]), int(mid_fr[len(mid_fr) // 2]), FL - start]
        rep_ = {}
        for fr in frames_:
            co, at_ = mesh_v(o, start + fr)
            body = np.abs(at_['mx_part']) < 0.1
            cen = co[body].reshape(27, -1, 3).mean(1) if body.sum() % 27 == 0 else np.zeros((0, 3))
            want, rot, step, bt, turning, spin = cube_np(fr)
            stm = ~body
            nst = int(stm.sum()) // 4
            stv = co[stm].reshape(-1, 4, 3)
            fid = np.floor(at_['mx_val'][stm].reshape(-1, 4)[:, 0] + 0.5).astype(int)
            # (each sticker's outward axis, as the cube is turned and leant)
            axes = np.zeros((len(fid), 3))
            axes[np.arange(len(fid)), fid // 2] = 1.0 - 2.0 * (fid % 2)
            if not np.allclose(rot, np.eye(3)):
                axes_w = None
            else:
                axes_w = rot_x(rot_z(axes, spin), iv['Tilt'])
            sc_ = stv.mean(1)
            ctr = np.array([0.0, 0.0, iv['Height']])
            out_ok = None
            if axes_w is not None:
                d_ = sc_ - ctr
                d_ /= np.linalg.norm(d_, axis=1, keepdims=True)
                out_ok = float(np.einsum('ij,ij->i', d_, axes_w).min())
            rep_[fr] = {'cubelets': int(len(cen)), 'off': float(np.abs(cen - want).max()) if len(cen) == 27 else 9.0,
                        'step': step, 'ease': round(bt['ease'], 3), 'turning': turning, 'stickers': nst,
                        'solved': bool(np.allclose(rot, np.eye(3), atol=1e-6)), 'outward': out_ok}
        res['info']['beat_cube'] = rep_
        r_s, r_m = rep_[frames_[0]], rep_[frames_[1]]
        check('Beat Cube: every cubelet (27) where the beat\'s moves have put it - a slice turning a quarter on each beat '
              '(%d turning half way into beat %d of the cycle), %d moves scrambling, the same undone (%.4f mm off at '
              'most); whole again at the cycle\'s end, every one of the %d stickers facing out on its own side (%.4f)' % (
                  r_m['turning'], r_m['step'] + 1, Mv, 1000.0 * max(r['off'] for r in rep_.values()), r_s['stickers'],
                  r_s['outward'] or 0.0),
              all(r['cubelets'] == 27 and r['off'] < 2e-4 and r['stickers'] == 54 for r in rep_.values()) and
              r_s['solved'] and (r_s['outward'] or 0.0) > 0.6 and r_m['turning'] == 9 and not r_m['solved'], rep_)
    except Exception:
        res['errors'].append(('beat_cube', traceback.format_exc()))
        check('Beat Cube', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Speaker Wall: the cones, the rings, the dust
    try:
        layers.apply_look('SPEAKER_WALL')             # (v48: dropped as a preset, its Look kept for the files)
        o, mo = mod_of('MX SpeakerWall')
        iv = {n: float(layers.get_input(mo, n)) for n in (
            'Columns', 'Cabinet Width', 'Sub Height', 'Mid Height', 'Sub Throw', 'Kick', 'Bass', 'Mid Throw',
            'Flutter', 'Dust', 'Dust Life', 'Ring Glow', 'Ring Decay', 'Downbeat', 'Rest Glow', 'Seed')}
        cols = int(iv['Columns'])
        W, Hs, Hm = iv['Cabinet Width'], iv['Sub Height'], iv['Mid Height']
        seed = int(iv['Seed'])
        x0 = -(cols - 1) * W * 0.5
        Rs, Rm = min(W, Hs) * 0.4, min(W * 0.5, Hm) * 0.4
        FV, FO = bl_rand(seed + 41, nk), bl_rand(seed + 42, nk)
        kicks_on = np.where((np.floor(CH['ch_kick_acc'] + 0.5) > np.floor(at(CH['ch_kick_acc'],
                                                                             np.arange(nk) - 1.0) + 0.5)))[0]
        rep_ = {}
        for f in (F12, FL, FL + 2):
            fr = f - start
            co, at_ = mesh_v(o, f)
            sub_x = iv['Sub Throw'] * min(max(min(max(cv('ch_kick', fr), 0.0), 1.0) * iv['Kick'] +
                                              min(max(cv('ch_bass', fr), 0.0), 1.0) * iv['Bass'], 0.0), 1.3)

            def mid_np(ch, hit, FR):
                lv = min(max(cv(ch, fr), 0.0), 1.0)
                flut = (FR[int(fr)] * 2.0 - 1.0) * lv * iv['Flutter']
                return iv['Mid Throw'] * min(max(lv * 0.75 + min(max(cv(hit, fr), 0.0), 1.0) * 0.5 + flut, -0.5), 1.3)
            mv_, mo_ = mid_np('ch_vocals', 'ch_vocals_gate', FV), mid_np('ch_other', 'ch_other_hit', FO)
            cones = []
            for k in range(cols):
                cones.append((x0 + k * W, Hs * 0.5, Rs, sub_x))
            for k in range(2 * cols):
                c_, s_ = k // 2, k % 2
                cones.append((x0 + c_ * W + (s_ - 0.5) * W * 0.5, Hs + Hm * 0.5, Rm, mv_ if s_ == 0 else mo_))
            cm = (np.abs(at_['mx_part'] - 1.0) < 0.1) & (at_['mx_val'] < 1.5)
            cc = co[cm]
            offs = []
            for (cx, cz, Rc, xx) in cones:
                j = int(np.argmin((cc[:, 0] - cx) ** 2 + (cc[:, 2] - cz) ** 2))
                offs.append(abs(cc[j, 1] - (Rc * (G47.CAP_D - G47.CAP_H) - xx)))
            bt = beat_np(CH, fr, 0.25)
            ring_w = iv['Ring Glow'] * math.exp(-bt['phase'] * iv['Ring Decay']) * (1.0 + bt['down'] * iv['Downbeat']) + \
                iv['Rest Glow']
            rm = np.abs(at_['mx_part'] - 3.0) < 0.1
            ring_off = float(np.abs(at_['mx_hit'][rm] - ring_w).max()) if rm.any() else 9.0
            dm = np.abs(at_['mx_part'] - 4.0) < 0.1
            lo = float(f32(fr) - f32(f32(iv['Dust Life']) * f32(fps)))
            n_k = int(((kicks_on >= lo) & (kicks_on <= fr)).sum())
            dpos = co[dm]
            rep_[f] = {'cones': len(cones), 'cap_off': float(max(offs)), 'sub_throw': round(sub_x, 4),
                       'mids': (round(mv_, 4), round(mo_, 4)), 'ring': round(ring_w, 4), 'ring_off': ring_off,
                       'grains': int(dm.sum()) // 4, 'want_grains': n_k * int(iv['Dust']) * cols, 'kicks': n_k,
                       'dust_front': bool((dpos[:, 1] < 0.02).all()) if len(dpos) else True}
        res['info']['speaker_wall'] = rep_
        check('Speaker Wall: every cone (%d) thrown out by its own stem - the subs by the kick and the bass (%s m), the '
              'mids by the voice and the rest, fluttering (%s) - its dust cap %.4f mm from where that puts it; the rings '
              'on the beat (%s, %.5f off); a ring of %d grains off each sub for every kick of the last %g s (%s grains), '
              'all of it out in front' % (
                  rep_[FL]['cones'], rep_[FL]['sub_throw'], rep_[FL]['mids'],
                  1000.0 * max(r['cap_off'] for r in rep_.values()), [r['ring'] for r in rep_.values()],
                  max(r['ring_off'] for r in rep_.values()), int(iv['Dust']), iv['Dust Life'],
                  [r['grains'] for r in rep_.values()]),
              all(r['cap_off'] < 2e-4 and r['ring_off'] < 1e-4 and r['grains'] == r['want_grains'] and r['dust_front']
                  for r in rep_.values()) and rep_[FL]['kicks'] >= 1 and rep_[FL]['sub_throw'] > 0.01, rep_)
    except Exception:
        res['errors'].append(('speaker_wall', traceback.format_exc()))
        check('Speaker Wall', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Beat Lasers and Knot Turns: every beam
    WV = [wave(w) for _c, _s, w in G45.STEMS]
    LVk = [CH[c] for c, _s, _w in G45.STEMS]

    def wave_at32(w, tq):          # (in float32 as the nodes work: a quarter of a million samples in)
        s_ = (tq * f32(rate)).astype(f32)
        s0 = np.floor(s_)
        fr_ = (s_ - s0).astype(np.float64)
        i0_ = np.clip(s0, 0, len(w) - 1).astype(int)
        i1_ = np.clip(s0 + f32(1.0), 0, len(w) - 1).astype(int)
        return w[i0_] * (1.0 - fr_) + w[i1_] * fr_

    def wave3(w, tq, hs):
        tq = np.asarray(tq, f32)
        return (wave_at32(w, (tq - hs).astype(f32)) + wave_at32(w, (tq + hs).astype(f32)) +
                2.0 * wave_at32(w, tq)) * 0.25

    def place32(cnt, step, off):
        return math.sin(float(f32(frac(f32(f32(cnt) * f32(step))))) * TAU + off)
    for key in ('SM_BEATLASERS', 'SM_KNOTTURNS'):
        try:
            defaults.apply(key, sc)
            o, mo = mod_of('MX LaserKnots')
            iv = {n: float(layers.get_input(mo, n)) for n in (
                'Throw', 'Projector Spacing', 'Projector Height', 'Figure Size', 'Figure Height', 'Spread', 'Sweep',
                'Sweep Bars', 'Points', 'Trails', 'Trail Step', 'Least Size', 'Smooth (ms)', 'Screen Glow',
                'Beat Flash', 'Flash Decay', 'Downbeat', 'Step Sweep', 'Chase', 'Spin per Beat', 'Step Ease')}
            for k, nm in enumerate(G46.STEM_NAMES):
                iv['D%d' % k] = float(layers.get_input(mo, '%s Delay (ms)' % nm))
                iv['W%d' % k] = float(layers.get_input(mo, '%s Window (ms)' % nm))
            o2, m2 = twin(o, refs['MX LaserKnots'])
            hs = f32(iv['Smooth (ms)']) / f32(1000.0)
            Pn, Tn = int(iv['Points']), int(iv['Trails'])
            offs, roots, ratios, nbeams = [], [], [], []
            for f in (F12, FL, FL + 3):
                fr = f - start
                now32 = f32(fr) / f32(fps)
                co, at_ = mesh_v(o, f)
                co2, at2 = mesh_v(o2, f)
                bt = beat_np(CH, fr, iv['Step Ease'])
                bar = bt['bar']
                turn = float(f32(frac(f32(f32(iv['Spin per Beat']) * f32(bt['count'] + bt['ease']))))) * TAU
                ct, st = math.cos(turn), math.sin(turn)
                flash = (1.0 - iv['Beat Flash']) + iv['Beat Flash'] * math.exp(-bt['phase'] * iv['Flash Decay']) * \
                    (1.0 + bt['down'] * iv['Downbeat'])
                for k in range(4):
                    sel = np.abs(at_['mx_stem'] - k) < 0.1
                    rings = ring_centres(co[sel], 3)
                    starts, ends = rings[0::2], rings[1::2]
                    j = np.repeat(np.arange(Tn, dtype=f32), Pn)
                    u = (np.tile(np.arange(Pn, dtype=f32), Tn) / f32(Pn - 1.0)).astype(f32)
                    tau = f32(iv['D%d' % k]) / f32(1000.0)
                    tt = (now32 - j * f32(iv['Trail Step']) / f32(fps) - (f32(1.0) - u) * (f32(iv['W%d' % k]) /
                                                                                           f32(1000.0))).astype(f32)
                    a = wave3(WV[k], tt, hs)
                    b = wave3(WV[k], (tt - tau).astype(f32), hs)
                    rms = max(float(np.std(a[:Pn])) * 2.2, 0.03)
                    lvl = float(np.clip(at(LVk[k], fr), 0.0, 1.0))
                    size = iv['Figure Size'] * (iv['Least Size'] + (1.0 - iv['Least Size']) * lvl)
                    qa0, qb0 = a / rms, b / rms
                    sk = st if k % 2 == 0 else -st
                    qa, qb = qa0 * ct - qb0 * sk, qa0 * sk + qb0 * ct
                    ql = np.maximum(np.hypot(qa, qb), 1e-6)
                    scl = np.tanh(ql) / ql * size
                    sw = iv['Sweep'] * math.sin(bar / max(iv['Sweep Bars'], 0.01) * TAU + k * 1.7)
                    e_ = bt['ease']
                    jump = (1.0 - e_) * place32(bt['count'] - 1.0, 0.381966, k * 1.7) + e_ * place32(
                        bt['count'], 0.381966, k * 1.7)
                    rise = (1.0 - e_) * place32(bt['count'] - 1.0, 0.618034, k * 2.3) + e_ * place32(
                        bt['count'], 0.618034, k * 2.3)
                    cx = iv['Spread'] * (k - 1.5) + (1.0 - iv['Step Sweep']) * sw + iv['Step Sweep'] * iv['Sweep'] * jump
                    fz = iv['Figure Height'] + iv['Step Sweep'] * 0.45 * iv['Sweep'] * rise
                    pred = np.stack([qa * scl + cx, np.full(len(qa), iv['Throw']), qb * scl + fz], 1)
                    src = np.array([iv['Projector Spacing'] * (k - 1.5), 0.0, iv['Projector Height']])
                    nbeams.append(len(ends))
                    offs.append(float(np.abs(ends - pred).max()) if len(ends) == len(pred) else 9.0)
                    roots.append(float(np.abs(starts - src).max()) if len(starts) else 9.0)
                    # (its light against round 18's: the beat's flash x the chase, this projector's beat of the bar)
                    sel2 = np.abs(at2['mx_stem'] - k) < 0.1
                    l1, l2 = at_['mx_lvl'][sel], at2['mx_lvl'][sel2]
                    mine = 1.0 - min(abs(bt['quarter'] - k), 1.0)
                    want = flash * ((1.0 - iv['Chase']) + iv['Chase'] * mine)
                    ok_ = l1.shape == l2.shape and (l2 > 1e-4).any()
                    r_ = float(np.median(l1[l2 > 1e-4] / l2[l2 > 1e-4])) if ok_ else -1.0
                    ratios.append((round(r_, 5), round(want, 5)))
            bpy.data.objects.remove(o2)
            res['info'][key] = {'off': offs, 'roots': roots, 'beams': nbeams, 'ratios': ratios}
            werr = max(abs(a_ - b_) for a_, b_ in ratios)
            what = {'SM_BEATLASERS': 'jumping to a new place on every beat (Step Sweep %g), flashing on it and '
                                     'chasing round the projectors (Chase %g)' % (iv['Step Sweep'], iv['Chase']),
                    'SM_KNOTTURNS': 'turned %g of a turn a beat, every other stem the other way, flashing on the beat' %
                                    iv['Spin per Beat']}[key]
            check('%s: every beam from its stem\'s projector (%.4f mm off) to its point of the figure, %s (%.3f mm off '
                  'at most; %d beams a stem); its light round 18\'s x the beat\'s flash and the chase (%.5f off)' % (
                      P[key][0], 1000.0 * max(roots), what, 1000.0 * max(offs), max(nbeams), werr),
                  max(offs) < 0.002 and max(roots) < 1e-4 and min(nbeams) == Pn * Tn and werr < 1e-3, ratios)
        except Exception:
            res['errors'].append((key, traceback.format_exc()))
            check(key, False, traceback.format_exc()[-400:])
        save()

    # ------------------------------------------------------------------ Pulse Sphere and Clock Sphere: every point
    for key in ('SM_PULSESPHERE', 'SM_CLOCKSPHERE'):
        try:
            defaults.apply(key, sc)
            o, mo = mod_of('MX FerroSphere')
            iv = {n: float(layers.get_input(mo, n)) for n in (
                'Radius', 'Spikes', 'Detail', 'Spin', 'Breathe', 'Spike Height', 'Sharpness', 'Spike Width', 'Bass',
                'Spectrum', 'Low Band', 'High Band', 'Threshold', 'Curve', 'Ripple', 'Ripple Speed', 'Ripple Spikes',
                'Beat Pulse', 'Pulse Decay', 'Downbeat', 'Pulse Follows', 'Step Spin', 'Step Ease', 'Clock Hand',
                'Hand Steps', 'Hand Width', 'Hand Trail')}
            S, srcm = src_of(mo, 'spec_bass')
            R = max(iv['Radius'], 0.01)
            nsp = int(iv['Spikes'])

            def build_ico(t_, out_):
                ico = t_.nodes.new('GeometryNodeMeshIcoSphere')
                ico.inputs['Radius'].default_value = 1.0
                ico.inputs['Subdivisions'].default_value = nsp
                t_.links.new(ico.outputs['Mesh'], out_.inputs[0])
            sites = eval_group_geo(build_ico)
            sdir = sites / np.linalg.norm(sites, axis=1, keepdims=True)
            wid = max(iv['Spike Width'] * 2.0 / 2.0 ** nsp, 0.001)

            def ripple(cz, fr_):
                te_ = fr_ - np.arccos(np.clip(cz, -1.0, 1.0)) * R / max(iv['Ripple Speed'], 0.01) * fps
                return at_t(CH['ch_kick'], te_) - at_t(CH['ch_kick'], te_ - 2.0)
            rep_ = {}
            for f in (F12, FL, FL + 3):
                fr = f - start
                bt = beat_np(CH, fr, iv['Step Ease'])
                bass_v = max(cv('ch_bass', fr), 0.0)
                spin = bt['bar'] * iv['Spin'] * TAU + iv['Step Spin'] * (bt['count'] + bt['ease']) * TAU
                pulse = math.exp(-bt['phase'] * iv['Pulse Decay']) * (1.0 + bt['down'] * iv['Downbeat']) * \
                    ((1.0 - iv['Pulse Follows']) + iv['Pulse Follows'] * min(max(cv('ch_drums', fr), 0.0), 1.0))
                hsteps = max(iv['Hand Steps'], 1.0)
                hand = math.floor(frac(bt['bar']) * hsteps) / hsteps
                ahead = frac(np.arctan2(sdir[:, 1], sdir[:, 0]) / TAU + spin / TAU - hand + 0.5) - 0.5
                lead = np.maximum(1.0 - np.abs(ahead) * TAU / max(iv['Hand Width'], 0.001), 0.0)
                trail = np.exp(np.minimum(ahead, 0.0) / max(iv['Hand Trail'], 0.001)) * (ahead < 0.0)
                mask = np.maximum(lead, trail)
                sz = sites[:, 2]
                b_r, b_a = bands_round(iv['Low Band'] + (iv['High Band'] - iv['Low Band']) * (1.0 - sz) * 0.5)
                rip_s = ripple(sz, fr)

                def h_of(bi):
                    lv_ = np.maximum(spec_at(S, fr, bi), 0.0) ** iv['Curve']
                    F_ = iv['Bass'] * bass_v + iv['Spectrum'] * lv_
                    return iv['Spike Height'] * (np.maximum(F_ - iv['Threshold'], 0.0) *
                                                 (1.0 + iv['Ripple Spikes'] * np.maximum(rip_s, 0.0)) +
                                                 iv['Beat Pulse'] * pulse + iv['Clock Hand'] * mask)
                h1, h2 = h_of(b_r), h_of(b_a)
                co, at_ = mesh_v(o, f)
                bm = at_['mx_part'] < 0.5
                p = rot_z(co[bm], -spin)
                rad = np.linalg.norm(p, axis=1)
                nn = p / rad[:, None]
                near = np.empty(len(nn), int)
                for c0 in range(0, len(nn), 4096):
                    near[c0:c0 + 4096] = np.argmax(nn[c0:c0 + 4096] @ sdir.T, axis=1)
                dd = np.linalg.norm(nn - sdir[near], axis=1)
                prof = np.maximum(1.0 - dd / wid, 0.0) ** iv['Sharpness']
                li = np.floor((1.0 - np.clip(nn[:, 2], -1.0, 1.0)) * 64.0 + 0.5).astype(int)
                rtab = ripple(1.0 - np.arange(129) / 64.0, fr)
                base_r = R + bass_v * iv['Breathe'] + rtab[np.clip(li, 0, 128)] * iv['Ripple']
                err = np.minimum(np.abs(rad - (base_r + h1[near] * prof)), np.abs(rad - (base_r + h2[near] * prof)))
                rep_[f] = {'off_max': float(err.max()), 'off_median': float(np.median(err)),
                           'pulse': round(iv['Beat Pulse'] * pulse * iv['Spike Height'], 4),
                           'hand_sites': int((iv['Clock Hand'] * mask > 0.5).sum()), 'hand': round(hand, 4),
                           'spin': round(spin, 4), 'tallest': round(float((rad - base_r).max()), 3)}
            res['info'][key] = rep_
            what = {'SM_PULSESPHERE': 'every spike stood up %s m on its beat (falling back over it, the downbeat '
                                      'tallest), the ball snapped round %g of a turn a beat' % (
                                          [r['pulse'] for r in rep_.values()], iv['Step Spin']),
                    'SM_CLOCKSPHERE': 'the clock hand %d spikes wide at %s of a turn round, stepping %d times a bar' % (
                        max(r['hand_sites'] for r in rep_.values()), [r['hand'] for r in rep_.values()],
                        int(iv['Hand Steps']))}[key]
            check('%s: every point of the ball lifted by its nearest spike, %s (%.5f mm off typically, %.3f at most)' % (
                P[key][0], what, 1000.0 * max(r['off_median'] for r in rep_.values()),
                1000.0 * max(r['off_max'] for r in rep_.values())),
                all(r['off_median'] < 1e-5 and r['off_max'] < 3e-3 for r in rep_.values()) and
                (key != 'SM_CLOCKSPHERE' or min(r['hand_sites'] for r in rep_.values()) >= 6) and
                (key != 'SM_PULSESPHERE' or max(r['pulse'] for r in rep_.values()) > 0.02), rep_)
        except Exception:
            res['errors'].append((key, traceback.format_exc()))
            check(key, False, traceback.format_exc()[-400:])
        save()

    # ------------------------------------------------------------------ the Color Corrections
    try:
        from mixxer import fx, vfx, vfxgrades, vfxpresets
        NEWFX = ('grade', 'split_tone', 'gradient_map', 'channel_mix', 'vhs', 'film', 'palette', 'oil', 'watercolor',
                 'pencil')
        cats = vfx.by_category()
        reg = all(k in vfx.VFX and k in vfx.ORDER and k in vfx.BUILD for k in NEWFX) and vfxgrades.NEW == list(NEWFX)
        bad_g, nodes_g = [], {}
        for k in NEWFX:
            try:
                nt = vfx.build_group('T47%s' % k, k)
                nodes_g[k] = len(nt.nodes)
                if any(not lk.is_valid for lk in nt.links) or not nt.nodes:
                    bad_g.append(k)
                bpy.data.node_groups.remove(nt)
            except Exception:
                bad_g.append((k, traceback.format_exc()[-200:]))
        check('the ten new Visual FX for the corrections registered and each builds its compositor group, every link '
              'valid (%s); Oil Paint, Watercolor and Pencil Sketch in a new Paint category' % nodes_g,
              reg and not bad_g and 'Paint' in vfx.CATS and (cats.get('Paint') or [])[:3] == ['oil', 'watercolor', 'pencil'] and
              all(k in cats['Color'] for k in ('grade', 'split_tone', 'gradient_map', 'channel_mix')) and
              all(k in cats['Retro'] for k in ('vhs', 'film', 'palette')), bad_g)
        CCK = vfxpresets.CC_ORDER
        bad_p = [k for k in CCK if k not in vfxpresets.PRESETS or k in vfxpresets.ORDER or
                 not all(e in vfx.VFX for e, _v in vfxpresets.PRESETS[k][2]) or len(vfxpresets.PRESETS[k][1]) < 30]
        # (v48: the eight dropped are off the lists, their chains kept: round 19's effects counted over all of them)
        used = sorted(set(e for k in vfxpresets.CC for e, _v in vfxpresets.PRESETS[k][2]))
        check('%d Color Corrections in five kinds (%s), a section of their own after the screen effects, each a chain of '
              'Visual FX there are; between them every new effect used (%s)' % (
                  len(CCK), ', '.join('%s %d' % (t, len(ks)) for t, ks in vfxpresets.CC_GROUPS), ', '.join(used)),
              len(CCK) == len(set(CCK)) >= 30 and not bad_p and all(k in used for k in NEWFX) and
              [t for t, _o in vfxpresets.SECTIONS] == ['Screen Effects', 'Color Corrections'], bad_p[:3])
        # (one at a time, last on the Stereo Out, staying when the screen effects change)
        vfxpresets.clear('master')
        vfxpresets.clear('master', cc=True)
        vfxpresets.apply('CLUB')
        vfxpresets.apply('CC_VHS')
        ch1 = [(it['type'], it.get('cc', '')) for it in fx.chain('master', 'visual')]
        vfxpresets.apply('CC_SEPIA')
        ch2 = [(it['type'], it.get('cc', '')) for it in fx.chain('master', 'visual')]
        vfxpresets.apply('GLITCH')
        ch3 = [(it['type'], it.get('cc', '')) for it in fx.chain('master', 'visual')]
        vfxpresets.clear('master')
        ch4 = [(it['type'], it.get('cc', '')) for it in fx.chain('master', 'visual')]
        vfxpresets.clear('master', cc=True)
        vfx.sync(sc)                    # (clear() leaves the relinking to its caller, as the app's buttons do)
        ch5 = fx.chain('master', 'visual')
        club = [e for e, _v in vfxpresets.PRESETS['CLUB'][2]]
        glitch = [e for e, _v in vfxpresets.PRESETS['GLITCH'][2]]
        vhs_ = [(e, 'CC_VHS') for e, _v in vfxpresets.PRESETS['CC_VHS'][2]]
        sep_ = [(e, 'CC_SEPIA') for e, _v in vfxpresets.PRESETS['CC_SEPIA'][2]]
        nt = vfx.comp_tree(sc)
        check('a Color Correction sits last on the Stereo Out after its screen effects, another replaces it, a new '
              'screen-effects chain leaves it last, clearing the screen effects leaves it and clearing it leaves them',
              ch1 == [(e, '') for e in club] + vhs_ and ch2 == [(e, '') for e in club] + sep_ and
              ch3 == [(e, '') for e in glitch] + sep_ and ch4 == sep_ and not ch5 and nt is not None,
              ch1, ch2, ch3, ch4)
        # (where you pick them: the Library's Visual FX tab and the Visual FX Presets menu)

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
        m1 = _Rec()
        vfxpresets.MIXXER_MT_vfx_presets.draw(_types.SimpleNamespace(layout=m1, bl_idname='MIXXER_MT_vfx_presets'),
                                              bpy.context)
        m2 = _Rec()
        vfxpresets.MIXXER_MT_cc_presets.draw(_types.SimpleNamespace(layout=m2), bpy.context)
        titles = [t for t, _ks in vfxpresets.CC_GROUPS]
        want_g = list(vfxpresets.ORDER) + ['CLEAR'] + list(vfxpresets.CC_ORDER) + ['CC_CLEAR']
        lab_g = [x for x in g_.labels() if x in titles]
        check('picked in the Library\'s Visual FX tab (the screen effects, then the %d Color Corrections under their '
              'five kinds, then No Color Correction) and in the Visual FX Presets menu (its Color Corrections '
              'submenu, by kind)' % len(vfxpresets.CC_ORDER),
              g_.keys() == want_g and lab_g == titles and
              any(x.startswith('Color Corrections') for x in g_.labels()) and
              ('menu', 'MIXXER_MT_cc_presets', None) in m1.items and
              m1.keys() == list(vfxpresets.ORDER) + ['CLEAR'] and
              m2.keys() == list(vfxpresets.CC_ORDER) + ['CC_CLEAR'] and
              [x for x in m2.labels() if x in titles] == titles,
              g_.keys()[-5:], lab_g, m2.keys()[-3:])
    except Exception:
        res['errors'].append(('cc', traceback.format_exc()))
        check('the Color Corrections', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ a frame of each renders lit
    if WHAT == 'all':
        lums, clip, secs_ = {}, {}, {}
        for k in KEPT48 + ['SM_EVENTHORIZON']:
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
        # (the Color Corrections on a frame: each changes it, none black or broken - round 19's corrections, v48's in
        # bl_v48. v48: on Kinetic Rain's frame, as bl_v48's - Pipe Dream was dropped, and its Look alone on the house
        # stage is too dark a frame for the subtle grades (Warm Grade changed it by 0.0028))
        from mixxer import vfxpresets
        defaults.apply('SM_KINETICRAIN', sc)
        vfxpresets.clear('master', cc=True)
        vfx.sync(sc)
        p0 = os.path.join(OUT, 'cc_NONE.png')
        frame_png(sc, p0, FL)
        a0 = pixels(p0)
        ccd, ccbad = {}, []
        CC47 = [k for k in vfxpresets.CC if k not in getattr(vfxpresets, 'CC2', {}) and
                k not in getattr(vfxpresets, 'CC3', {}) and       # (v49: round 21's CRT ones are bl_v49's;
                k not in getattr(vfxpresets, 'CC4', {}) and       # v50: round 22's screens and glitches bl_v50's;
                k not in getattr(vfxpresets, 'CC5', {})]          # v51: round 23's codes and signals bl_v51's)
        for k in CC47:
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
        check('every round-19 Color Correction (the eight dropped too) renders on the Kinetic Rain frame and changes '
              'it (%.3f to %.3f mean change), none black or broken' % (min(ccd.values() or [0]),
                                                                         max(ccd.values() or [0])),
              len(ccd) == len(CC47) == 35 and not ccbad, ccbad)
        res['info']['render'] = {'lum': lums, 'clipped': clip, 'secs': secs_}
        dark = {k: v for k, v in lums.items() if v < 0.01}
        blown = {k: v for k, v in clip.items() if v > 0.2}
        check('a frame of each new preset and the Accretion Disc renders lit, none blown out (mean %.3f to %.3f, %.1f %% '
              'clipped at most; %.1f to %.1f s at 20 %%)' % (
                  min(lums.values()), max(lums.values()), 100 * max(clip.values() or [0]), min(secs_.values() or [0]),
                  max(secs_.values() or [0])),
              len(lums) == len(KEPT48) + 1 and not dark and not blown, dark, blown)
        save()

    # ------------------------------------------------------------------ saved with a machine on and opened again
    defaults.apply('SM_BEATCUBE', sc)               # (v48: Pipe Dream dropped as a preset: Beat Cube instead)
    o, _mo = mod_of('MX BeatCube')
    n_before = mesh_at(o, FL)[3]
    fp = os.path.join(OUT, 'v47_saved.blend')
    bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True)
    bpy.ops.wm.open_mainfile(filepath=fp, load_ui=False)
    sc = bpy.context.scene
    o, mo = mod_of('MX BeatCube')
    m = layers.get_input(mo, 'Material') if mo is not None else None
    n_after = mesh_at(o, FL)[3] if o is not None else -1
    check('saved with Beat Cube on and opened again: its machine in the Beat Cube surface, the same %d faces of '
          'cubelets and stickers' % n_before, sc.get('mx_preset') == 'SM_BEATCUBE' and m is not None and
          m.get('mx_kind') == 'BEATCUBE' and n_after == n_before and n_before > 1000, n_after)
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
save()
n_ok = sum(1 for v in res['checks'].values() if v)
log('DONE %d/%d errors %d' % (n_ok, len(res['checks']), len(res['errors'])))
