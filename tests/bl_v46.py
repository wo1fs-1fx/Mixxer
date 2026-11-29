"""Background test for v46 (the user, round 18: "can u continue making new presets"; on the Song Machines 2 page
Voice Brush and Step City Corners dropped, Stem River "can this be more audio reactive", the rest kept, Sound Knots and
Stem Tunnel "sick"): Stem River's Reaction, four more Song Machines and a variant of each of the six kept
(viz/looks_v46.py, viz/groups_v46.py, viz/surfaces_v46.py; Stem River in viz/groups_v45.py and viz/surfaces_v45.py,
Sumi's Gilding in viz/surfaces_v44.py, their rooms in viz/rigs_list.py).

  the batch: 21 Song Machines in their group (last), 427 presets; Voice Brush and Step City Corners off the presets
    and the Looks panel, their Looks, styles and rooms still there for the files that use them; each new one of its
    Look's kind, lit by a Song Machines room (three new); their Looks in the Song Machines section after the kept;
    the eight styles, groups and six surfaces registered, no knob a colour in one surface and a number in another
  the groups: the eight new build clean; MX StemRiver 2, its Reaction off by default and inert while off; the River
    surface's Dashes and Sumi's Gilding off by default
  on Diluted 2, each new preset in turn: its layers in their surfaces, every driver simple, no NaN, Preset Settings
    with its colours and Its Technique
  the machines at work, against the song worked out here: Stem River's crests, jumps, flashes and rushing light;
    Chladni Plate's sand on the nodal lines of the figure its segment's loudest band picks, the plate's glow; Tesla
    Coil's arcs as many as the hits, rooted on the toroid; Accretion Disc's disc and halo; Kinetic Rain's every drop;
    Wave Tunnel's every ring point; Laser Knots' every beam; Ferro Sphere's every point; Hit Galaxy's every star;
    Glasswing folding as Stereo Wings; Gold Ink's rings as Suminagashi Paper's, in metal leaf
  a frame of each renders lit; saved with a machine on and opened again
  (v47: Chladni Plate, Tesla Coil and Hit Galaxy dropped as presets - their machines checked through their Looks, the
  rows of each preset in turn and its render without them; the Accretion Disc's jets turned on at their v46 strength
  for its check; saved and opened again with Kinetic Rain on)

Blender -b --factory-startup --python bl_v46.py -- <src> <analysis_dir> <out_dir> [all|norender]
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
N_PRESETS = 498                 # (v51: Tile Turn dropped, 8 more Modular patches and 4 remixes; v50: Clockwork and Strandbeest dropped, the 11 Modular presets; v49: five more Song Machines and two beat Harmonographs; v45's 419, Voice Brush and Step City Corners dropped, 4 machines and 6 variants; v47: Chladni Plate, Tesla Coil and Hit Galaxy dropped, 8 more; v48: Pipe Dream and Speaker Wall dropped, 5 more; v52: twelve more; v53: twelve more; v54: twelve more)
GROUP = 'Song Machines'
KEPT = ('SM_STEPCITY', 'SM_STEMRANGES', 'SM_SUMINAGASHI', 'SM_STEREOWINGS', 'SM_FERROBASS', 'SM_STEMRIVER',
        'SM_SOUNDKNOTS', 'SM_KICKSUNFLOWER', 'SM_SUMIPAPER', 'SM_MORPHOWINGS', 'SM_STEMTUNNEL')
DROPPED = {'SM_VOICEBRUSH': 'VOICE_BRUSH', 'SM_STEPCITYCORNERS': 'STEP_CITY_CORNERS'}
# (v47: Chladni Plate, Tesla Coil and Hit Galaxy dropped as presets - their Looks kept for the files that use them,
# their machines checked through them; the group holds v47's eight after v46's seven: bl_v47's. The Accretion Disc's
# jets off by default: turned on at their v46 strength for its check here)
DROPPED47 = {'SM_CHLADNIPLATE': 'CHLADNI_PLATE', 'SM_TESLACOIL': 'TESLA_COIL', 'SM_HITGALAXY': 'HIT_GALAXY'}
# each new preset: its Look, its layers' surfaces, its room
TABLE = {
    'SM_CHLADNIPLATE': ('CHLADNI_PLATE', ['CHLADNI'], 'SM_PLATELAB'),
    'SM_TESLACOIL': ('TESLA_COIL', ['TESLA'], 'SM_TESLALAB'),
    'SM_EVENTHORIZON': ('EVENT_HORIZON', ['HORIZON'], 'SM_BLACKBOX'),
    'SM_KINETICRAIN': ('KINETIC_RAIN', ['KINETIC'], 'SM_GALLERY'),
    'SM_WAVETUNNEL': ('WAVE_TUNNEL', ['KNOTS'], 'SM_BLACKBOX'),
    'SM_LASERKNOTS': ('LASER_KNOTS', ['KNOTS'], 'SM_BLACKBOX'),
    'SM_FERROSPHERE': ('FERRO_SPHERE', ['FERRO'], 'SM_STRIPS'),
    'SM_HITGALAXY': ('HIT_GALAXY', ['GALAXY'], 'SM_BLACKBOX'),
    'SM_GLASSWING': ('GLASSWING', ['GLASSWING'], 'SM_LIGHTBOX'),
    'SM_GOLDINK': ('GOLD_INK', ['SUMI'], 'SM_POOL'),
}
KEPT47 = [k for k in TABLE if k not in DROPPED47]
GROUPS = {'MX WaveTunnel': 1, 'MX LaserKnots': 2, 'MX Chladni': 1, 'MX Tesla': 1, 'MX FerroSphere': 2, 'MX Galaxy': 1,
          'MX Horizon': 2, 'MX KineticRain': 1, 'MX StemRiver': 2}
# (v47: MX LaserKnots and MX FerroSphere 2, their Beat panels - off by default, the v46 machines to the bit; MX Horizon
# 2, its jets off at Jets 0)
STYLE = {'WAVE_TUNNEL': 'MX WaveTunnel', 'LASER_KNOTS': 'MX LaserKnots', 'CHLADNI': 'MX Chladni', 'TESLA': 'MX Tesla',
         'FERRO_SPHERE': 'MX FerroSphere', 'GALAXY': 'MX Galaxy', 'HORIZON': 'MX Horizon',
         'KINETIC_RAIN': 'MX KineticRain'}
SURFACES = ('CHLADNI', 'TESLA', 'GALAXY', 'HORIZON', 'KINETIC', 'GLASSWING')
RIGS = ('SM_PLATELAB', 'SM_TESLALAB', 'SM_GALLERY')
SQ3 = math.sqrt(3.0)


def log(*a):
    print('MXV46', *a, flush=True)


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
    t = bpy.data.node_groups.new('T46', 'GeometryNodeTree')
    t.interface.new_socket('Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
    out = t.nodes.new('NodeGroupOutput')
    build(t, out)
    me = bpy.data.meshes.new('T46m')
    ob = bpy.data.objects.new('T46o', me)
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


try:
    import mixxer
    mixxer.register()
    from mixxer import adjust, bake, defaults, kinds
    from mixxer.viz import groups, layers, rigs, materials, surfaces, surfaces_v43, surfaces_v44, surfaces_v45
    from mixxer.viz import surfaces_v46, looks_v44, looks_v45, looks_v46, groups_v44 as G44, groups_v45 as G45
    from mixxer.viz import groups_v46 as G46, scene as stage
    P = defaults.PRESETS
    icons = set(bpy.types.UILayout.bl_rna.functions['label'].parameters['icon'].enum_items.keys())

    # ================================================================== the batch
    sm = [k for k in defaults.ORDER if P[k][1] == GROUP]
    bad = []
    for k, (look, _ks, room) in [(k_, v_) for k_, v_ in TABLE.items() if k_ not in DROPPED47]:
        sp = P[k][4] if k in P else {}
        rk = sp.get('rig') if isinstance(sp.get('rig'), str) else (sp.get('rig') or (None,))[0]
        if k not in P or sp.get('look') != look or kinds.preset_kind(k) != kinds.LOOK_KIND.get(look) or \
                P[k][2] not in icons or rk != room or rigs.RIGS[rk][1] != GROUP or len(P[k][3]) < 80 or \
                sp.get('blend_of') or sp.get('fuse'):
            bad.append((k, sp.get('look'), kinds.preset_kind(k) if k in P else None, rk))
    check('%d Song Machines in their group, last - the eleven kept, then v46\'s seven kept (three dropped in v47); %d '
          'presets in all; each of its Look\'s kind and lit by a Song Machines room' % (len(sm), len(P)),
          sm[:len(KEPT) + len(KEPT47)] == list(KEPT) + KEPT47 and len(P) == N_PRESETS and
          list(defaults.ARTISTS[-2:]) == [GROUP, 'Modular'] and
          [g for g, _k in defaults.GROUPS][-2:] == [GROUP, 'Modular'] and dict(defaults.GROUPS)[GROUP] == sm and not bad, bad[:3], sm)
    check('Voice Brush and Step City Corners dropped: off the presets and the Looks panel; their Looks, styles, kinds '
          'and rooms (Scroll Room, Street) still there for the files that use them',
          not any(k in P for k in DROPPED) and all(lk in layers.LOOKS and lk in kinds.LOOK_KIND and
                                                   all(lk not in ks for _t, ks in layers.LOOK_GROUPS)
                                                   for lk in DROPPED.values()) and
          looks_v45.DROPPED == tuple(DROPPED.values()) and
          layers.STYLES.get('VOICE_BRUSH', (None,))[0] == 'MX VoiceBrush' and 'SM_SCROLLROOM' in rigs.RIGS and
          'SM_STREET' in rigs.RIGS)
    rs = [k for k in rigs.ORDER if rigs.RIGS[k][1] == GROUP]
    check('the Song Machines\' rooms, v46\'s three: %s' % ', '.join(rigs.RIGS[k][0] for k in RIGS),
          rs[10:13] == list(RIGS) and len(rs) >= 13, rs)
    lg = dict(layers.LOOK_GROUPS)
    looks = [TABLE[k][0] for k in KEPT47]
    n_lk = len(looks_v44.NEW) + len(looks_v45.NEW) + len(looks)
    check('v46\'s seven Looks kept in the Song Machines section after the kept (three dropped in v47: off the panel), '
          'each with its icon, kind and camera band',
          looks_v46.NEW == looks and lg.get(GROUP)[:n_lk] == list(looks_v44.NEW) + list(looks_v45.NEW) + looks and
          len(looks_v45.NEW) == 7 and not any(lk in lg.get(GROUP) for lk in DROPPED47.values()) and
          all(k in layers.LOOKS and layers.LOOKS[k][2] in icons and k in layers.CAM_BAND and k in kinds.LOOK_KIND
              for k in looks), [k for k in looks if k not in layers.LOOKS], lg.get(GROUP))
    check('the eight styles (%s), each its node group' % ', '.join(sorted(STYLE)),
          all(layers.STYLES.get(k, (None,))[0] == v for k, v in STYLE.items()))
    ids = [k for k, _l, _d in kinds.KINDS]
    pk = {k: kinds.preset_kind(k) for k in P}
    check('every preset (%d) is of a kind; the kinds\' groups hold them all once' % len(pk),
          all(v in ids for v in pk.values()) and sum(len(ks_) for _l, ks_ in kinds.preset_groups()) == len(P))
    names_c = tuple(adjust.COLOR_KNOBS) + tuple(n for n in surfaces.EXTRA_COLORS if n[0] not in dict(adjust.COLOR_KNOBS))
    names_v = [n for n, _l in surfaces.EXTRA_VALUES]
    clash, built, failed, dflt_k = [], 0, [], {}
    for kind in list(surfaces.BUILDERS):
        try:
            m = surfaces.make(kind, 'T46 ' + kind)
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
        for kind_, nm in (('SUMI', 'MX Gilding'), ('SUMI', 'MX Gloss'), ('RIVER', 'MX Dashes')):
            if kind == kind_:
                kn = materials.knob(m, nm)
                dflt_k[nm] = kn.default_value if kn is not None else None
        bpy.data.materials.remove(m)
    check('the six new surfaces registered (%s), with labels and their knobs for Its Technique; all %d surfaces build, '
          'no knob a colour in one and a number in another; Sumi\'s new Gilding 0 and the River\'s Dashes 0 by default '
          '(as they were) %s' % (', '.join(SURFACES), built, dflt_k),
          all(k in surfaces.BUILDERS and k in surfaces.LABEL for k in SURFACES) and
          sorted(surfaces_v46.TECH) == sorted(SURFACES) and not clash and not failed and
          dflt_k.get('MX Gilding') == 0.0 and dflt_k.get('MX Gloss') == 1.0 and dflt_k.get('MX Dashes') == 0.0 and
          ('MX Gilding', 'Metal Leaf') in surfaces_v44.TECH['SUMI'] and ('MX Dashes', 'Dashes') in
          surfaces_v45.TECH['RIVER'], clash[:4], failed[:3])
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
    rv_g = bpy.data.node_groups['MX StemRiver']
    dflt = {n: iface_default(rv_g, n) for n in ('Crest', 'Jump', 'Flash', 'Rush (m/s)')}
    check('Stem River\'s Reaction off by default (%s)' % dflt, all(v == 0.0 for v in dflt.values()))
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
                               'ch_beat', 'ch_bar', 'ch_drop', 'ch_kick_acc', 'ch_section', 'ch_bass_hit',
                               'ch_other_hit')}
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
    log('song', info.get('name'), 'loud', FL, 'frames', nk, 'wave rate', rate)
    SPEC = {n: spec(n) for n in ('spec_mix', 'spec_bass', 'spec_vocals', 'spec_other', 'spec_drums')}
    VB = tuple(G44.VOICE_BANDS)
    f32 = np.float32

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

    def stem_hit(k, ft, vgain, onset=False):
        """_stem_hit / StemRiver's hits: the drums the kick and snare, the bass its notes, the vocals and the rest
        their spectrum rising."""
        def env(ch, f_):
            if not onset:
                return at_t(CH[ch], f_)
            return np.maximum(at_t(CH[ch], f_) - at_t(CH[ch], np.asarray(f_, np.float64) - 1.0), 0.0)
        if k == 0:
            return np.maximum(env('ch_kick', ft), 0.8 * env('ch_snare', ft))
        if k == 1:
            return env('ch_bass_hit', ft)
        S = SPEC['spec_vocals' if k == 2 else 'spec_other']
        h = np.clip((flux(S, ft, VB) - 0.4) * vgain, 0.0, 1.0)
        if k == 3:
            h = np.maximum(h, env('ch_other_hit', ft))
        return h

    # ------------------------------------------------------------------ the dropped Looks still apply
    for lk, gname in (('VOICE_BRUSH', 'MX VoiceBrush'), ('STEP_CITY_CORNERS', 'MX StepCity')):
        layers.apply_look(lk)
        o_t, _m = mod_of(gname)
        check('the dropped %s Look still applies (files that use it)' % layers.LOOKS[lk][0], o_t is not None and
              mesh_at(o_t, F12)[0].shape[0] > 1000)
    save()

    # ------------------------------------------------------------------ each new preset in turn
    tech = dict(surfaces_v43.TECH, **surfaces_v44.TECH)
    tech.update(surfaces_v45.TECH)
    tech.update(surfaces_v46.TECH)
    for k, (look, kinds_want, _room) in [(k_, v_) for k_, v_ in TABLE.items() if k_ not in DROPPED47]:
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
            # (its cost a frame: the geometry worked out at two frames)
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

    # ------------------------------------------------------------------ Stem River: more audio reactive
    try:
        defaults.apply('SM_STEMRIVER', sc)
        o, mo = mod_of('MX StemRiver')
        iv = {n: float(layers.get_input(mo, n)) for n in (
            'Speed (m/s)', 'Front', 'Round', 'Crest', 'Crest Speed (m/s)', 'Crest Reach (m)', 'Jump', 'Jump Reach (m)',
            'Flash', 'Rush (m/s)', 'Vocal Gain')}
        LV = [CH['ch_drums'], CH['ch_bass'], CH['ch_vocals'], CH['ch_other']]
        # (each stem's level summed in float32, one frame after another, as the nodes' Accumulate Field)
        played = [np.cumsum(v.astype(np.float32), dtype=np.float32).astype(np.float64) for v in LV]
        rep_ = {}
        for f in (F12, FL, FL + 7):
            fr = f - start
            now = fr / fps
            co, at_ = mesh_v(o, f)
            sel = at_['mx_part'] < 0.5
            # (the same river without its crests and jumps: the difference is theirs alone)
            layers.set_input(mo, 'Crest', 0.0)
            layers.set_input(mo, 'Jump', 0.0)
            o.update_tag()
            co0, _a0 = mesh_v(o, f)
            layers.set_input(mo, 'Crest', iv['Crest'])
            layers.set_input(mo, 'Jump', iv['Jump'])
            o.update_tag()
            k_ = np.round(at_['mx_stem'][sel]).astype(int)
            s_ = at_['mx_u'][sel].astype(np.float64)
            y = co[sel, 1]
            t = (y - iv['Front']) / iv['Speed (m/s)'] + now
            dist = np.abs(t - now) * iv['Speed (m/s)']
            fl_ = (now - dist / max(iv['Crest Speed (m/s)'], 0.01)) * fps
            att = np.exp(-dist / max(iv['Crest Reach (m)'], 0.01))
            # (a crest's moment on a whole frame: float32 may floor it to the frame before - the vocals' and the rest's
            # spectrum rising steps from frame to frame - so either is right there)
            on_f = np.abs(fl_ - np.round(fl_)) < 1e-3
            fl_a = np.where(on_f, np.round(fl_) + 1e-4, fl_)
            fl_b = np.where(on_f, np.round(fl_) - 1e-4, fl_)
            crest, crest_b = np.zeros(len(t)), np.zeros(len(t))
            hit_now = np.zeros(len(t))
            for kk in range(4):
                m_ = k_ == kk
                crest[m_] = stem_hit(kk, fl_a[m_], iv['Vocal Gain'], onset=True) * att[m_]
                crest_b[m_] = stem_hit(kk, fl_b[m_], iv['Vocal Gain'], onset=True) * att[m_]
                hit_now[m_] = float(np.asarray(stem_hit(kk, np.array([float(fr)]), iv['Vocal Gain'])).ravel()[0])
            c2 = 2.0 * s_ - 1.0
            bump = np.maximum(1.0 - c2 * c2, 0.0) ** iv['Round']
            jq = dist / max(iv['Jump Reach (m)'], 0.01)
            jump_ = iv['Jump'] * hit_now * np.exp(-jq * jq)
            dzm = co[sel, 2] - co0[sel, 2]
            off_z = float(np.minimum(np.abs(dzm - bump * (iv['Crest'] * crest + jump_)),
                                     np.abs(dzm - bump * (iv['Crest'] * crest_b + jump_))).max())
            near_f = 0.35 + 0.65 * np.exp(-0.5 * dist / max(iv['Jump Reach (m)'], 0.01))
            fm_ = at_['mx_flash'][sel]
            off_f = float(np.minimum(np.abs(fm_ - iv['Flash'] * (hit_now * near_f + crest)),
                                     np.abs(fm_ - iv['Flash'] * (hit_now * near_f + crest_b))).max())
            fi = int(np.floor(np.clip(fr, 0, nk - 1)))
            pl = np.array([played[kk][fi] / fps for kk in range(4)])
            off_w = float(np.abs(at_['mx_flow'][sel] - (t * iv['Speed (m/s)'] + iv['Rush (m/s)'] * pl[k_])).max())
            rep_[round(now, 2)] = {'off_z': off_z, 'off_flash': off_f, 'off_flow': off_w,
                                   'crest_max': round(float((iv['Crest'] * crest).max()), 3),
                                   'jumps': [round(float(hit_now[k_ == kk].max()) * iv['Jump'], 3) for kk in range(4)],
                                   'flash_max': round(float(at_['mx_flash'][sel].max()), 2)}
        # (while off, the reaction's other knobs move nothing)
        for n in ('Crest', 'Jump', 'Flash', 'Rush (m/s)'):
            layers.set_input(mo, n, 0.0)
        o.update_tag()
        base_co, base_at = mesh_v(o, FL)
        for n, v in (('Crest Speed (m/s)', 3.0), ('Crest Reach (m)', 4.0), ('Jump Reach (m)', 9.0), ('Vocal Gain', 7.0)):
            layers.set_input(mo, n, v)
        o.update_tag()
        co2, at2 = mesh_v(o, FL)
        inert = co2.shape == base_co.shape and float(np.abs(co2 - base_co).max()) == 0.0 and \
            float(np.abs(at2['mx_flash']).max()) == 0.0
        res['info']['stem_river'] = rep_
        worst = max(max(r['off_z'] for r in rep_.values()), max(r['off_flash'] for r in rep_.values()) * 0.1)
        check('Stem River, more audio reactive: every band vertex raised by its stem\'s crests (each hit\'s rise, Crest '
              'Speed out from now, dying over Crest Reach) and its jump round now (%.4f mm off at most), its flash and '
              'its light rushing on with its stem\'s level summed (%.4f and %.4f m off); crests up to %s m; with the '
              'Reaction off its other knobs move nothing' % (
                  1000.0 * max(r['off_z'] for r in rep_.values()), max(r['off_flash'] for r in rep_.values()),
                  max(r['off_flow'] for r in rep_.values()), ', '.join(str(r['crest_max']) for r in rep_.values())),
              worst < 2e-4 and max(r['off_flow'] for r in rep_.values()) < 2e-3 and inert and
              max(r['crest_max'] for r in rep_.values()) > 0.05, rep_)
    except Exception:
        res['errors'].append(('stem_river', traceback.format_exc()))
        check('Stem River reaction', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Wave Tunnel: rings of the stems' waves
    try:
        defaults.apply('SM_WAVETUNNEL', sc)
        o, mo = mod_of('MX WaveTunnel')
        iv = {n: float(layers.get_input(mo, n)) for n in (
            'Radius', 'Seconds Ahead', 'Seconds Behind', 'Rings a Second', 'Speed (m/s)', 'Front', 'Points',
            'Twist (turns per 100 m)', 'Roll (turns per bar)', 'Amplitude', 'Gain', 'Smooth (ms)')}
        for k, nm in enumerate(G46.STEM_NAMES):
            iv['W%d' % k] = float(layers.get_input(mo, '%s Window (ms)' % nm))
        WV = [wave(w) for _c, _s, w in G45.STEMS]
        hs = f32(iv['Smooth (ms)']) / f32(1000.0)
        offs, nrings = [], []
        for f in (F12, FL):
            fr = f - start
            now32 = f32(fr) / f32(fps)
            co, at_ = mesh_v(o, f)
            rps = max(iv['Rings a Second'], 1.0)
            nring = int(math.ceil(f32(f32(iv['Seconds Ahead'] + iv['Seconds Behind']) * f32(rps)))) + 2
            k0 = math.floor(f32(now32 * f32(rps))) - math.ceil(f32(f32(iv['Seconds Behind']) * f32(rps)))
            Pn = int(iv['Points'])
            bar = float(at(CH['ch_bar'], fr))
            nrings.append(nring)
            for k in range(4):
                sel = np.abs(at_['mx_stem'] - k) < 0.1
                pts = ring_centres(co[sel], 5)
                i_ = np.arange(nring, dtype=f32)[:, None]
                v = (np.arange(Pn, dtype=f32)[None, :] / f32(Pn - 1.0)).astype(f32)
                ti = ((f32(k0) + i_) / f32(rps)).astype(f32)
                tw = (ti + (v - f32(0.5)) * (f32(iv['W%d' % k]) / f32(1000.0))).astype(f32)
                w = wave3(WV[k], tw, hs)
                taper = np.sin(v.astype(np.float64) * math.pi)
                r = iv['Radius'] - iv['Amplitude'] * np.tanh(w * iv['Gain']) * taper
                y = (ti.astype(np.float64) - float(now32)) * iv['Speed (m/s)'] + iv['Front']
                y = np.broadcast_to(y, r.shape)
                ang = (v.astype(np.float64) + k) * math.pi / 2.0 - math.pi + \
                    (y * 0.01 * iv['Twist (turns per 100 m)'] + bar * iv['Roll (turns per bar)']) * 2.0 * math.pi
                pred = np.stack([r * np.sin(ang), y, -r * np.cos(ang)], -1).reshape(-1, 3)
                ok_n = len(pts) == len(pred)
                offs.append(float(np.abs(pts - pred).max()) if ok_n else 9.0)
        res['info']['wave_tunnel'] = {'off': offs, 'rings': nrings}
        check('Wave Tunnel: every point of every ring (%s rings, 4 quarters of %d) where its stem\'s waveform round the '
              'ring\'s moment puts it - reaching in from the wall, tapered to it at the quarter\'s ends, wrapped and '
              'twisted round the tunnel (%.3f mm off at most)' % ('/'.join(str(n) for n in nrings), int(iv['Points']),
                                                                  1000.0 * max(offs)), max(offs) < 0.002)
    except Exception:
        res['errors'].append(('wave_tunnel', traceback.format_exc()))
        check('Wave Tunnel', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Laser Knots: the knots in beams
    try:
        defaults.apply('SM_LASERKNOTS', sc)
        o, mo = mod_of('MX LaserKnots')
        iv = {n: float(layers.get_input(mo, n)) for n in (
            'Throw', 'Projector Spacing', 'Projector Height', 'Figure Size', 'Figure Height', 'Spread', 'Sweep',
            'Sweep Bars', 'Points', 'Trails', 'Trail Step', 'Least Size', 'Smooth (ms)', 'Screen Glow')}
        for k, nm in enumerate(G46.STEM_NAMES):
            iv['D%d' % k] = float(layers.get_input(mo, '%s Delay (ms)' % nm))
            iv['W%d' % k] = float(layers.get_input(mo, '%s Window (ms)' % nm))
        WV = [wave(w) for _c, _s, w in G45.STEMS]
        LVk = [CH[c] for c, _s, _w in G45.STEMS]
        hs = f32(iv['Smooth (ms)']) / f32(1000.0)
        Pn, Tn = int(iv['Points']), int(iv['Trails'])
        offs, roots, nbeams = [], [], []
        for f in (F12, FL):
            fr = f - start
            now32 = f32(fr) / f32(fps)
            co, at_ = mesh_v(o, f)
            bar = float(at(CH['ch_bar'], fr))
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
                qa, qb = a / rms, b / rms
                ql = np.maximum(np.hypot(qa, qb), 1e-6)
                scl = np.tanh(ql) / ql * size
                cx = iv['Spread'] * (k - 1.5) + iv['Sweep'] * math.sin(bar / max(iv['Sweep Bars'], 0.01) * 2.0 *
                                                                       math.pi + k * 1.7)
                pred = np.stack([qa * scl + cx, np.full(len(qa), iv['Throw']), qb * scl + iv['Figure Height']], 1)
                src = np.array([iv['Projector Spacing'] * (k - 1.5), 0.0, iv['Projector Height']])
                nbeams.append(len(ends))
                offs.append(float(np.abs(ends - pred).max()) if len(ends) == len(pred) else 9.0)
                roots.append(float(np.abs(starts - src).max()) if len(starts) else 9.0)
        res['info']['laser'] = {'off': offs, 'roots': roots, 'beams': nbeams}
        check('Laser Knots: every beam from its stem\'s projector (%.4f mm off) to the point of its figure on the far '
              'plane - (w(t), w(t - d)) of its own waveform over its loudness, soft-limited, sized to its level, swept '
              'on the bars (%.3f mm off at most; %d beams a stem)' % (1000.0 * max(roots), 1000.0 * max(offs),
                                                                     max(nbeams)),
              max(offs) < 0.002 and max(roots) < 1e-4 and min(nbeams) == Pn * Tn)
    except Exception:
        res['errors'].append(('laser', traceback.format_exc()))
        check('Laser Knots', False, traceback.format_exc()[-400:])
    save()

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
    i_s = max(min(int((drop['start'] + 2.0) * fps), nk - 12 * fps), 1)
    FS = start + i_s + int(np.argmax(CH['ch_snare'][i_s:i_s + 5 * fps]))          # (on a snare in the later section)
    log('snare frame', FS, float(CH['ch_snare'][FS - start]))

    # ------------------------------------------------------------------ Chladni Plate: sand on the nodal lines
    try:
        layers.apply_look('CHLADNI_PLATE')            # (v47: dropped as a preset, its Look kept for the files)
        o, mo = mod_of('MX Chladni')
        iv = {n: float(layers.get_input(mo, n)) for n in (
            'Size', 'Grains', 'Grain Size', 'Change Every (beats)', 'Form Beats', 'Figures', 'Offset', 'Low Band',
            'High Band', 'Bounce', 'Shimmer', 'Plate Glow')}
        S, srcm = src_of(mo, 'spec_other')
        L = max(iv['Size'], 0.01)
        every = max(iv['Change Every (beats)'], 0.25)
        nfig = int(min(max(iv['Figures'], 1.0), len(G46.CHLADNI_MODES)))
        lo_b, hi_b = int(iv['Low Band']), int(iv['High Band'])
        beat64 = beat.astype(np.float64)

        def mode_for(seg_k):
            """The figure of a segment: the source's loudest band over three frames half a beat into it."""
            fs_ = int(np.argmin(np.abs(beat64 - (seg_k * every + 0.5))))
            bands = np.arange(lo_b, lo_b + max(hi_b - lo_b + 1, 1), dtype=np.float64)
            lv_ = spec_at(S, fs_ - 1, bands) + spec_at(S, fs_, bands) + spec_at(S, fs_ + 1, bands)
            return int((lo_b + int(np.argmax(lv_)) + int(iv['Offset'])) % nfig)

        def chf(m, u, v):
            n_, m_, s_g = G46.CHLADNI_MODES[m]
            a_, b_ = n_ * math.pi, m_ * math.pi
            return np.cos(a_ * u) * np.cos(b_ * v) + s_g * np.cos(b_ * u) * np.cos(a_ * v)

        def phase(f_):
            b_ = float(at(beat, f_ - start))
            sg_ = math.floor(b_ / every)
            return b_ - sg_ * every, sg_
        fb_ = iv['Form Beats']
        f_form = next(f for f in range(FL, FL + 12 * fps) if fb_ + 0.3 < phase(f)[0] < every - 0.3)
        f_mid = next(f for f in range(FL, FL + 12 * fps) if 0.3 * fb_ < phase(f)[0] < 0.6 * fb_)
        rep_ = {}
        for tag, f in (('formed', f_form), ('forming', f_mid), ('kick', FL)):
            fr = f - start
            into, sg_ = phase(f)
            mc, mp = mode_for(sg_), mode_for(sg_ - 1)
            co, at_ = mesh_v(o, f)
            part = at_['mx_part']
            gm = part < 0.5
            ng = int(gm.sum()) // 4
            gco = co[gm][:ng * 4].reshape(ng, 4, 3)
            gxy = gco[:, :, :2].mean(1)
            u_, v_ = (gxy[:, 0] / L + 1.0) * 0.5, (gxy[:, 1] / L + 1.0) * 0.5
            gval = at_['mx_val'][gm][:ng * 4].reshape(ng, 4)[:, 0]
            off_v = float(np.abs(gval - np.clip(np.abs(chf(mc, u_, v_)), 0.0, 1.0)).max())
            meds = [float(np.median(np.abs(chf(m, u_, v_)))) for m in range(len(G46.CHLADNI_MODES))]
            pm = np.abs(part - 1.0) < 0.1
            pu, pv = (co[pm, 0] / L + 1.0) * 0.5, (co[pm, 1] / L + 1.0) * 0.5
            s_ = min(max(into / max(fb_, 0.01), 0.0), 1.0)
            ease = s_ * s_ * (3.0 - 2.0 * s_)
            amp = np.abs(chf(mp, pu, pv)) + (np.abs(chf(mc, pu, pv)) - np.abs(chf(mp, pu, pv))) * ease
            off_p = float(np.abs(at_['mx_val'][pm] - np.clip(amp * 0.5, 0.0, 1.0)).max())
            kick_v, hats_v = max(cv('ch_kick', fr), 0.0), max(cv('ch_hats', fr), 0.0)
            bass_v = min(max(cv('ch_bass', fr), 0.0), 1.0)
            off_l = float(np.abs(at_['mx_lvl'][pm] - (kick_v * 0.7 + bass_v * 0.3) * iv['Plate Glow']).max())
            # (a grain's points' middle lies 0.2 of its size under the grain: on average 0.19 of Grain Size)
            gz = float(gco[:, :, 2].mean()) + 0.19 * iv['Grain Size']
            want_z = iv['Grain Size'] + 0.625 * iv['Bounce'] * kick_v + 0.5 * iv['Shimmer'] * hats_v
            rep_[tag] = {'frame': f, 'into': round(into, 2), 'ease': round(ease, 3), 'mode': mc, 'prev': mp,
                         'grains': ng, 'off_val': off_v, 'off_plate': off_p, 'off_lvl': off_l,
                         'median_f': round(meds[mc], 4), 'next_best': round(sorted(meds)[1], 4),
                         'best': int(np.argmin(meds)), 'z': round(gz, 4), 'want_z': round(want_z, 4),
                         'on_plate': bool(np.abs(gxy).max() <= L + 1e-4), 'kick': round(kick_v, 2)}
        res['info']['chladni'] = dict(rep_, source=srcm)
        fo = rep_['formed']
        check('Chladni Plate: every bar its figure the note playing (the %s\'s loudest band half a beat in: %s); once '
              'formed every grain (%d) on the figure\'s nodal lines (|f| %.3f typically, the next best figure %.3f), '
              'each its |f| (%.4f off); the plate glowing on the figures as they cross (%.4f off) and with the kick '
              'and bass; the sand thrown up %.3f m on the kick (%.3f wanted)' % (
                  srcm, '/'.join('%s %d' % (t_, r['mode']) for t_, r in rep_.items()), fo['grains'],
                  fo['median_f'], fo['next_best'], max(r['off_val'] for r in rep_.values()),
                  max(r['off_plate'] for r in rep_.values()), rep_['kick']['z'], rep_['kick']['want_z']),
              all(r['grains'] == int(iv['Grains']) and r['off_val'] < 2e-3 and r['off_plate'] < 2e-3 and
                  r['off_lvl'] < 1e-4 and r['on_plate'] and abs(r['z'] - r['want_z']) < 0.002 + 0.03 * r['want_z']
                  for r in rep_.values()) and fo['best'] == fo['mode'] and fo['median_f'] < 0.5 * fo['next_best'] and
              0.05 < rep_['forming']['ease'] < 0.95, rep_)
    except Exception:
        res['errors'].append(('chladni', traceback.format_exc()))
        check('Chladni Plate', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Tesla Coil: arcs as many as the hits
    try:
        layers.apply_look('TESLA_COIL')               # (v47: dropped as a preset, its Look kept for the files)
        o, mo = mod_of('MX Tesla')
        iv = {n: float(layers.get_input(mo, n)) for n in (
            'Coil Height', 'Toroid Radius', 'Toroid Thickness', 'Cage Radius', 'Posts', 'Post Height', 'Arcs',
            'Sparks', 'Points', 'Branches', 'Strike Every (frames)', 'Seed', 'Rest Arcs', 'Kick Arcs', 'Snare Arcs',
            'Strike', 'Hat Sparks', 'Corona')}
        ztor = iv['Coil Height'] + 0.6 * iv['Toroid Thickness']
        R0 = iv['Toroid Radius'] + iv['Toroid Thickness']
        Pn = int(max(iv['Points'], 2.0))
        B1 = int(iv['Branches']) + 1
        NA, NS = int(iv['Arcs']), int(iv['Sparks'])
        npost = max(iv['Posts'], 1.0)
        rep_ = {}
        for tag, f in (('quiet', F12), ('kick', FL), ('snare', FS)):
            fr = f - start
            kick_v, snare_v = max(cv('ch_kick', fr), 0.0), max(cv('ch_snare', fr), 0.0)
            hats_v = max(cv('ch_hats', fr), 0.0)
            bass_v = min(max(cv('ch_bass', fr), 0.0), 1.0)
            vox_v = min(max(cv('ch_vocals', fr), 0.0), 1.0)
            n_long = (iv['Kick Arcs'] * kick_v + iv['Rest Arcs'] + iv['Snare Arcs'] * snare_v) * (0.4 + 0.6 * bass_v)
            n_spark = iv['Hat Sparks'] * hats_v
            live = [a for a in range(NA) if a < n_long]
            live_s = [s for s in range(NS) if s < n_spark]
            fseed = math.floor(fr / max(iv['Strike Every (frames)'], 0.25)) + iv['Seed'] * 1000.0
            u1 = bl_rand(fseed + 1, 1000 + NS)
            u5 = bl_rand(fseed + 5, max(NA, 1))
            co, at_ = mesh_v(o, f)
            part = at_['mx_part']
            am = part < 0.5
            nc = len(live) * B1 + len(live_s)
            n_ok = int(am.sum()) == nc * Pn * 4
            rings = ring_centres(co[am], 4).reshape(-1, Pn, 3) if n_ok and nc else np.zeros((0, Pn, 3))
            ids = live + [1000 + s for s in live_s]
            phi = 2.0 * math.pi * u1[ids]
            want_root = np.stack([R0 * np.cos(phi), R0 * np.sin(phi), np.full(len(ids), ztor)], 1)
            off_root = 9.0
            if n_ok and len(rings):
                roots = np.concatenate([rings[0:len(live) * B1:B1, 0], rings[len(live) * B1:, 0]])
                off_root = float(np.abs(roots - want_root).max())
            elif n_ok:
                off_root = 0.0
            strike = [a for a in live if u5[a] < snare_v * iv['Strike'] and iv['Posts'] > 0.5]
            off_st, wrong_post = 0.0, 0
            if n_ok and len(rings):
                ends = rings[0:len(live) * B1:B1, -1]
                for j, a in enumerate(live):
                    pp = math.floor(phi[j] / (2.0 * math.pi) * npost + 0.5) / npost * 2.0 * math.pi
                    top = np.array([iv['Cage Radius'] * math.cos(pp), iv['Cage Radius'] * math.sin(pp),
                                    iv['Post Height']])
                    d_ = float(np.abs(ends[j] - top).max())
                    if a in strike:
                        off_st = max(off_st, d_)
                    elif d_ < 1e-3:
                        wrong_post += 1
            tm = np.abs(part - 2.0) < 0.1
            off_c = float(np.abs(at_['mx_lvl'][tm] - vox_v * iv['Corona']).max()) if tm.any() else 9.0
            rep_[tag] = {'frame': f, 'arcs': len(live), 'want_arcs': round(n_long, 2), 'sparks': len(live_s),
                         'strikes': len(strike), 'counts_ok': n_ok, 'off_root': off_root, 'off_strike': off_st,
                         'free_on_post': wrong_post, 'off_corona': off_c, 'snare': round(snare_v, 2),
                         'kick': round(kick_v, 2)}
        res['info']['tesla'] = rep_
        check('Tesla Coil: as many arcs as the hits and the bass make (%s), each with its forks, the hats\' sparks (%s); '
              'every arc and spark rooted on the toroid\'s rim where its frame\'s seed puts it (%.4f mm off at most); '
              'on the snare %d of %d arcs striking the nearest post\'s top (%.4f mm off), none otherwise on a post; the '
              'toroid\'s corona the voice' % (
                  ', '.join('%d %s' % (r['arcs'], t_) for t_, r in rep_.items()),
                  ', '.join(str(r['sparks']) for r in rep_.values()), 1000.0 * max(r['off_root'] for r in
                                                                                    rep_.values()),
                  rep_['snare']['strikes'], rep_['snare']['arcs'], 1000.0 * max(r['off_strike'] for r in
                                                                                 rep_.values())),
              all(r['counts_ok'] and r['off_root'] < 1e-4 and r['off_strike'] < 1e-4 and r['free_on_post'] == 0 and
                  r['off_corona'] < 1e-5 for r in rep_.values()) and rep_['snare']['strikes'] >= 1 and
              rep_['kick']['arcs'] > rep_['quiet']['arcs'], rep_)
    except Exception:
        res['errors'].append(('tesla', traceback.format_exc()))
        check('Tesla Coil', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Hit Galaxy: a star a hit
    try:
        layers.apply_look('HIT_GALAXY')               # (v47: dropped as a preset, its Look kept for the files)
        o, mo = mod_of('MX Galaxy')
        iv = {n: float(layers.get_input(mo, n)) for n in (
            'Radius', 'Core', 'Fill', 'Wind', 'Arm Width', 'Thickness', 'Spin', 'Dust', 'Vocal Threshold', 'Seed',
            'Flash', 'Glow Hits', 'Rest', 'Core Glow')}
        R = max(iv['Radius'], 0.01)
        Rc = R * iv['Core']
        sd = int(iv['Seed'])
        fidx = np.arange(nk, dtype=np.float64)
        kc = np.floor(CH['ch_kick_acc'].astype(np.float64) + 0.5)
        kp = np.concatenate([kc[:1], kc[:-1]])
        ons = [(kc > kp) | ((fidx < 0.5) & (kc > 0.5))]
        for _lab, ch_, _a0 in G46.GALAXY_ARMS:
            if ch_.startswith('spec_'):
                f0_, fm_, fp_ = (flux(SPEC[ch_], fidx + d_, VB) for d_ in (0.0, -1.0, 1.0))
                ons.append((f0_ > iv['Vocal Threshold']) & (f0_ >= fm_) & (f0_ > fp_))
            else:
                c_ = CH[ch_].astype(np.float64)
                ons.append((c_ > 0.5) & (np.concatenate([c_[:1], c_[:-1]]) <= 0.5))
        rep_ = {}
        for f in (F12, FL):
            fr = f - start
            spin = cv('ch_bar', fr) * iv['Spin'] * 2.0 * math.pi
            co, at_ = mesh_v(o, f)
            cou = rot_z(co, -spin)
            part, stem = at_['mx_part'], at_['mx_stem']
            offs, cnts, rests = [], [], []
            for k in range(5):
                on = ons[k]
                tot = float(on.sum())
                cnt = int(on[:int(math.floor(fr)) + 1].sum())
                n_eff = max(tot + (cnt - tot) * iv['Fill'], 1.0)
                fk = np.nonzero(on[:int(math.floor(fr)) + 1])[0].astype(np.float64)
                n = np.arange(1, cnt + 1, dtype=np.float64)
                ni = n.astype(int)
                sel = (part < 0.5) & (np.abs(stem - k) < 0.1)
                nv = int(sel.sum())
                cnts.append((nv // 42, cnt))
                if nv != 42 * cnt:
                    offs.append(9.0)
                    continue
                if cnt == 0:
                    offs.append(0.0)
                    continue
                cen = cou[sel].reshape(-1, 42, 3).mean(1)
                if k == 0:
                    rr = Rc * np.sqrt(np.maximum(n - 0.5, 0.0) / n_eff)
                    th = n * G46.GOLDEN
                    uz = bl_rand(sd + 21, cnt + 1)[ni]
                    zz = (-1.0 + 2.0 * uz) * iv['Thickness'] * (1.0 - rr / max(Rc, 0.001))
                    want = np.stack([rr * np.cos(th), rr * np.sin(th), 2.0 * zz], 1)
                else:
                    a0 = G46.GALAXY_ARMS[k - 1][2]
                    q = np.sqrt(np.maximum(n - 0.5, 0.0) / n_eff)
                    jr = -0.06 + 0.12 * bl_rand(sd + 31 + k - 1, cnt + 1)[ni]
                    rr = Rc + (R - Rc) * np.clip(q + jr, 0.0, 1.0)
                    th = a0 + iv['Wind'] * np.log(rr / max(Rc, 0.001)) + \
                        (-1.0 + 2.0 * bl_rand(sd + 41 + k - 1, cnt + 1)[ni]) * iv['Arm Width']
                    zz = (-1.0 + 2.0 * bl_rand(sd + 51 + k - 1, cnt + 1)[ni]) * iv['Thickness']
                    want = np.stack([rr * np.cos(th), rr * np.sin(th), zz], 1)
                offs.append(float(np.abs(cen - want).max()))
                age = (fr - fk) / fps
                rest_w = iv['Rest'] + np.exp(-3.0 * age) * iv['Flash'] + np.exp(-(cnt - n) / iv['Glow Hits'])
                rests.append(float(np.abs(at_['mx_rest'][sel].reshape(-1, 42)[:, 0] - rest_w).max()))
            # (the dust: the same every frame, strewn along the arms)
            dm = np.abs(part - 1.0) < 0.1
            ND = int(iv['Dust'])
            off_d = 9.0
            if int(dm.sum()) == 42 * ND and ND:
                dcen = cou[dm].reshape(-1, 42, 3).mean(1)
                u61, u62, u63, u64 = (bl_rand(sd + s_, ND) for s_ in (61, 62, 63, 64))
                drr = 0.4 * Rc + (1.08 * R - 0.4 * Rc) * u61 ** 0.7
                dth = np.floor(3.999 * u62) * math.pi / 2.0 + iv['Wind'] * np.log(
                    np.maximum(drr / max(Rc, 0.001), 0.05)) + (-1.0 + 2.0 * u63) * iv['Arm Width'] * 1.6
                want_d = np.stack([drr * np.cos(dth), drr * np.sin(dth), (-1.0 + 2.0 * u64) * iv['Thickness']], 1)
                off_d = float(np.abs(dcen - want_d).max())
            gm_ = np.abs(part - 2.0) < 0.1
            bass_v = min(max(cv('ch_bass', fr), 0.0), 1.0)
            off_g = float(np.abs(at_['mx_rest'][gm_] - (0.4 + 0.6 * bass_v) * iv['Core Glow']).max()) if gm_.any() \
                else 9.0
            rep_[f] = {'stars': cnts, 'off': offs, 'off_rest': rests, 'off_dust': off_d, 'off_glow': off_g}
        res['info']['galaxy'] = rep_
        last = rep_[FL]
        check('Hit Galaxy: a star every hit so far - the kicks in the core on the golden angle, the snare\'s, the hats\', '
              'the bass notes\' and the voice\'s syllables each along an arm (at %.1f s: %s), each where its count and '
              'its seed put it (%.4f mm off at most), lit as its hit lands; the dust where it was, the core\'s glow the '
              'bass' % ((FL - start) / fps, ', '.join('%d' % c[0] for c in last['stars']),
                        1000.0 * max(max(r['off']) for r in rep_.values())),
              all(all(a_ == b_ for a_, b_ in r['stars']) and max(r['off']) < 1e-4 and
                  (not r['off_rest'] or max(r['off_rest']) < 1e-3) and r['off_dust'] < 1e-4 and r['off_glow'] < 1e-5
                  for r in rep_.values()) and sum(c[0] for c in last['stars']) > sum(c[0] for c in rep_[F12]['stars'])
              and min(c[0] for c in last['stars']) > 0, rep_)
    except Exception:
        res['errors'].append(('galaxy', traceback.format_exc()))
        check('Hit Galaxy', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Accretion Disc: the disc the spectrum
    try:
        defaults.apply('SM_EVENTHORIZON', sc)
        o, mo = mod_of('MX Horizon')
        layers.set_input(mo, 'Jets', 2.5)             # (v47: the jets off by default; on at their v46 strength here)
        iv = {n: float(layers.get_input(mo, n)) for n in (
            'Low Band', 'High Band', 'Curve', 'Shadow', 'Inner Edge', 'Outer Edge', 'Orbit', 'Doppler',
            'View Elevation', 'Halo', 'Flare', 'Flare Speed', 'Jets')}
        S, srcm = src_of(mo, 'spec_mix')
        rs = max(iv['Shadow'], 0.001)
        rin = rs * iv['Inner Edge']
        rout = rs * max(iv['Outer Edge'], iv['Inner Edge'] + 0.1)
        el = iv['View Elevation']
        rep_ = {}
        for f in (F12, FL):
            fr = f - start
            now = fr / fps
            co, at_ = mesh_v(o, f)
            part = at_['mx_part']
            dm = part < 0.5
            d_ = co[dm]
            rr = np.hypot(d_[:, 0], d_[:, 1])
            uu = np.clip((rr - rin) / (rout - rin), 0.0, 1.0)
            phi = np.arctan2(d_[:, 1], d_[:, 0]) % (2.0 * math.pi)
            b_r, b_a = bands_round(iv['Low Band'] + (iv['High Band'] - iv['Low Band']) * uu ** 0.8)
            lv1 = np.maximum(spec_at(S, fr, b_r), 0.0) ** iv['Curve']
            lv2 = np.maximum(spec_at(S, fr, b_a), 0.0) ** iv['Curve']
            off_l = float(np.minimum(np.abs(at_['mx_lvl'][dm] - lv1), np.abs(at_['mx_lvl'][dm] - lv2)).max())
            om = iv['Orbit'] * 2.0 * math.pi * (rin / rr) ** 1.5
            off_fl = float(np.abs(wrap_pi(at_['mx_flow'][dm] - (phi - om * now))).max())
            dopp = np.maximum(1.0 + iv['Doppler'] * np.sqrt(rin / rr) * -np.cos(phi), 0.05)
            off_dp = float(np.abs(at_['mx_dopp'][dm] - dopp).max())
            te = fr - (rr - rin) / max(iv['Flare Speed'], 0.01) * fps
            hit = iv['Flare'] * np.maximum(at_t(CH['ch_kick'], te) - at_t(CH['ch_kick'], te - 1.5), 0.0)
            off_h = float(np.abs(at_['mx_hit'][dm] - hit).max())
            # (its lensed image, point for point the disc's, wrapped round the shadow in the plane facing you)
            hm = np.abs(part - 1.0) < 0.1
            rho = rs * (uu ** 0.6 * 0.6 + 1.3)
            hw = np.stack([rho * np.cos(phi), rho * np.sin(phi) * math.sin(el), rho * np.sin(phi) * math.cos(el)], 1)
            off_halo = float(np.abs(co[hm] - hw).max()) if int(hm.sum()) == int(dm.sum()) else 9.0
            jm = np.abs(part - 4.0) < 0.1
            vox_v = min(max(cv('ch_vocals', fr), 0.0), 1.0)
            off_j = float(np.abs(at_['mx_rest'][jm] - vox_v * iv['Jets']).max()) if jm.any() else 9.0
            hole = np.abs(part - 3.0) < 0.1
            off_hole = float(np.abs(np.linalg.norm(co[hole], axis=1) - rs).max()) if hole.any() else 9.0
            rep_[f] = {'off_lvl': off_l, 'off_flow': off_fl, 'off_dopp': off_dp, 'off_flare': off_h,
                       'off_halo': off_halo, 'off_jets': off_j, 'off_hole': off_hole, 'disc': int(dm.sum()),
                       'lit': round(float(at_['mx_lvl'][dm].mean()), 3), 'flare_max': round(float(hit.max()), 3)}
        res['info']['horizon'] = dict(rep_, source=srcm)
        check('Accretion Disc: each ring of the disc its band of the %s (%.5f off), turning as an orbit does - the inner '
              'faster (%.5f rad off), the side coming toward you brighter (%.5f off), each kick\'s flare running out '
              'through it (%.5f off); its lensed image round the shadow point for point (%.4f mm off); the jets the '
              'voice' % (srcm, max(r['off_lvl'] for r in rep_.values()), max(r['off_flow'] for r in rep_.values()),
                         max(r['off_dopp'] for r in rep_.values()), max(r['off_flare'] for r in rep_.values()),
                         1000.0 * max(r['off_halo'] for r in rep_.values())),
              all(r['off_lvl'] < 1e-4 and r['off_flow'] < 2e-3 and r['off_dopp'] < 1e-4 and r['off_flare'] < 1e-4 and
                  r['off_halo'] < 1e-4 and r['off_jets'] < 1e-5 and r['off_hole'] < 1e-4 for r in rep_.values()) and
              max(r['flare_max'] for r in rep_.values()) > 0.05, rep_)
    except Exception:
        res['errors'].append(('horizon', traceback.format_exc()))
        check('Accretion Disc', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Kinetic Rain: every drop at its height
    try:
        defaults.apply('SM_KINETICRAIN', sc)
        o, mo = mod_of('MX KineticRain')
        iv = {n: float(layers.get_input(mo, n)) for n in (
            'Low Band', 'High Band', 'Curve', 'Drops', 'Spacing', 'Ceiling', 'Rest Height', 'Drop Size', 'Round',
            'Spectrum Height', 'Wave', 'Wave Speed', 'Swirl', 'Swell', 'Smooth')}
        S, srcm = src_of(mo, 'spec_mix')
        N = int(max(iv['Drops'], 2.0))
        half = (N - 1) * iv['Spacing'] * 0.5
        Rmax = max(half, 0.01)
        ix_, iy_ = np.divmod(np.arange(N * N), N)
        gx_, gy_ = ix_ * iv['Spacing'] - half, iy_ * iv['Spacing'] - half
        r_ = np.hypot(gx_, gy_)
        keep = ~((r_ > 1.02 * Rmax) & (iv['Round'] > 0.5))
        gx_, gy_, r_ = gx_[keep], gy_[keep], r_[keep]
        rq = np.clip(r_ / Rmax, 0.0, 1.0)
        b_r, b_a = bands_round(iv['Low Band'] + (iv['High Band'] - iv['Low Band']) * rq)
        sm_ = max(iv['Smooth'], 0.0)

        def lvl_at(fr_, bi):
            acc = np.zeros(len(bi))
            for o_ in (-1.0, -0.5, 0.0, 0.5, 1.0):
                for db in (-1.0, 0.0, 1.0):
                    acc = acc + np.maximum(spec_at(S, fr_ + sm_ * o_, bi + db), 0.0)
            return (acc / 15.0) ** iv['Curve']
        rep_ = {}
        for tag, f in (('quiet', F12), ('kick', FL), ('snare', FS)):
            fr = f - start
            now = fr / fps
            snare_v = max(cv('ch_snare', fr), 0.0)
            vox_v = min(max(cv('ch_vocals', fr), 0.0), 1.0)
            te = fr - rq * Rmax / max(iv['Wave Speed'], 0.01) * fps
            wave_ = (at_t(CH['ch_kick'], te) - at_t(CH['ch_kick'], te - 2.0)) * np.exp(-1.2 * rq)
            ang = np.arctan2(gy_, gx_)
            swirl = snare_v * np.sin(2.0 * ang + 7.0 * rq - 3.0 * now) * rq * (1.0 - 0.5 * rq)
            swell = vox_v * np.exp(-6.0 * rq * rq)
            base = iv['Rest Height'] + iv['Wave'] * wave_ + iv['Swirl'] * swirl + iv['Swell'] * swell
            h1 = np.minimum(base + iv['Spectrum Height'] * (lvl_at(fr, b_r) - 0.35), iv['Ceiling'] - 0.3)
            h2 = np.minimum(base + iv['Spectrum Height'] * (lvl_at(fr, b_a) - 0.35), iv['Ceiling'] - 0.3)
            co, at_ = mesh_v(o, f)
            part = at_['mx_part']
            dm = part < 0.5
            nd = int(dm.sum()) // 146
            ok_n = nd == len(gx_) and int(dm.sum()) == 146 * nd
            off_h = off_xy = off_w = 9.0
            if ok_n:
                dco = co[dm].reshape(nd, 146, 3)
                dz = dco[:, :, 2].min(1) + iv['Drop Size']
                off_h = float(np.minimum(np.abs(dz - h1), np.abs(dz - h2)).max())
                off_xy = float(np.abs(dco[:, :, :2].mean(1) - np.stack([gx_, gy_], 1)).max())
                wm = np.abs(part - 1.0) < 0.1
                if int(wm.sum()) == 10 * nd:
                    wco = co[wm].reshape(nd, 10, 3)
                    wb = wco[:, :, 2].min(1) - 1.9 * iv['Drop Size']
                    off_w = float(max(np.minimum(np.abs(wb - h1), np.abs(wb - h2)).max(),
                                      np.abs(wco[:, :, 2].max(1) - iv['Ceiling']).max()))
            rep_[tag] = {'frame': f, 'drops': nd, 'count_ok': ok_n, 'off_h': off_h, 'off_xy': off_xy, 'off_wire': off_w,
                         'range': [round(float(h1.min()), 2), round(float(h1.max()), 2)],
                         'wave_max': round(float(np.abs(wave_).max()), 3),
                         'ceiling': bool((np.abs(part - 2.0) < 0.1).any())}
        res['info']['kinetic'] = dict(rep_, source=srcm)
        check('Kinetic Rain: every drop (%d, the grid cut round) at the height its ring\'s band of the %s, each kick\'s '
              'wave running out, the snare\'s swirl and the voice\'s swell put it (%.4f mm off at most; %s m), its wire '
              'from its top to the ceiling; no ceiling panel by default' % (
                  rep_['kick']['drops'], srcm, 1000.0 * max(r['off_h'] for r in rep_.values()),
                  ', '.join('%s %s..%s' % (t_, r['range'][0], r['range'][1]) for t_, r in rep_.items())),
              all(r['count_ok'] and r['off_h'] < 1e-4 and r['off_xy'] < 1e-4 and r['off_wire'] < 1e-4 and
                  not r['ceiling'] for r in rep_.values()) and rep_['kick']['wave_max'] > 0.05, rep_)
    except Exception:
        res['errors'].append(('kinetic', traceback.format_exc()))
        check('Kinetic Rain', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Ferro Sphere: every point of the ball
    try:
        defaults.apply('SM_FERROSPHERE', sc)
        o, mo = mod_of('MX FerroSphere')
        iv = {n: float(layers.get_input(mo, n)) for n in (
            'Radius', 'Spikes', 'Detail', 'Spin', 'Breathe', 'Spike Height', 'Sharpness', 'Spike Width', 'Bass',
            'Spectrum', 'Low Band', 'High Band', 'Threshold', 'Curve', 'Ripple', 'Ripple Speed', 'Ripple Spikes',
            'Stand')}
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
            bass_v = max(cv('ch_bass', fr), 0.0)
            spin = cv('ch_bar', fr) * iv['Spin'] * 2.0 * math.pi
            sz = sites[:, 2]
            b_r, b_a = bands_round(iv['Low Band'] + (iv['High Band'] - iv['Low Band']) * (1.0 - sz) * 0.5)
            rip_s = ripple(sz, fr)

            def h_of(bi):
                lv_ = np.maximum(spec_at(S, fr, bi), 0.0) ** iv['Curve']
                F_ = iv['Bass'] * bass_v + iv['Spectrum'] * lv_
                return iv['Spike Height'] * np.maximum(F_ - iv['Threshold'], 0.0) * \
                    (1.0 + iv['Ripple Spikes'] * np.maximum(rip_s, 0.0))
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
            ns_ = 2 ** (int(iv['Detail']) + 1)
            rep_[f] = {'points': int(bm.sum()), 'want_points': ns_ * (ns_ // 2 - 1) + 2,
                       'off_max': float(err.max()), 'off_median': float(np.median(err)),
                       'tallest': round(float((rad - base_r).max()), 3), 'sites': len(sites),
                       'spiked': int((h1 > 1e-4).sum())}
        res['info']['ferro_sphere'] = dict(rep_, source=srcm)
        check('Ferro Sphere: every point of the ball (%d) lifted by its nearest spike (%d spikes, each belt its band of '
              'the %s, the bass and the kick\'s ripple running down) and the ripple itself (%.5f mm off typically, '
              '%.3f at most, where two spikes meet); spikes up to %s m' % (
                  rep_[FL]['points'], rep_[FL]['sites'], srcm, 1000.0 * max(r['off_median'] for r in rep_.values()),
                  1000.0 * max(r['off_max'] for r in rep_.values()), ', '.join(str(r['tallest']) for r in
                                                                                rep_.values())),
              all(r['points'] == r['want_points'] and r['off_median'] < 1e-5 and r['off_max'] < 3e-3 for r in
                  rep_.values()) and rep_[FL]['tallest'] > 0.05 and rep_[FL]['sites'] == 10 * 4 ** (nsp - 1) + 2, rep_)
    except Exception:
        res['errors'].append(('ferro_sphere', traceback.format_exc()))
        check('Ferro Sphere', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ Glasswing and Gold Ink: the kept machines anew
    try:
        got = {}
        for k in ('SM_MORPHOWINGS', 'SM_GLASSWING', 'SM_SUMIPAPER', 'SM_GOLDINK'):
            defaults.apply(k, sc)
            objs = list(layers.layer_objects())
            mo = layers.viz_mod(objs[0])
            co, _at = mesh_v(objs[0], FL)
            m = layers.get_input(mo, 'Material')
            kn = {}
            for nm in ('MX Gilding', 'MX Gloss', 'MX Ink Body', 'MX Water'):
                s_ = materials.knob(m, nm) if m is not None else None
                if s_ is not None:
                    v_ = s_.default_value
                    kn[nm] = round(float(sum(v_[:3])), 4) if hasattr(v_, '__len__') else round(float(v_), 4)
            got[k] = (mo.node_group.name, co, m.get('mx_kind') if m is not None else None, kn, len(objs))
        gw, mw, gi, sp_ = got['SM_GLASSWING'], got['SM_MORPHOWINGS'], got['SM_GOLDINK'], got['SM_SUMIPAPER']
        same_w = gw[0] == mw[0] and gw[1].shape == mw[1].shape and float(np.abs(gw[1] - mw[1]).max()) == 0.0
        same_i = gi[0] == sp_[0] and gi[1].shape == sp_[1].shape and float(np.abs(gi[1] - sp_[1]).max()) == 0.0
        res['info']['variants'] = {k: (v[0], v[1].shape[0], v[2], v[3]) for k, v in got.items()}
        check('Glasswing folds exactly as Morpho Wings (%s, %d points the same), in clear glass (%s); Gold Ink\'s rings '
              'exactly Suminagashi Paper\'s (%s, %d points), in metal leaf on black water (%s)' % (
                  gw[0], gw[1].shape[0], gw[2], gi[0], gi[1].shape[0], gi[3]),
              same_w and same_i and gw[2] == 'GLASSWING' and mw[2] == 'MORPHO' and gi[2] == 'SUMI' and
              gi[3].get('MX Gilding') == 1.0 and gi[3].get('MX Gloss') == 1.0 and gi[3].get('MX Water', 1.0) < 0.01 and
              sp_[3].get('MX Gilding') == 0.0 and gw[4] == 1 and gi[4] == 1, res['info']['variants'])
    except Exception:
        res['errors'].append(('variants', traceback.format_exc()))
        check('Glasswing and Gold Ink', False, traceback.format_exc()[-400:])
    save()

    # ------------------------------------------------------------------ a frame of each renders lit
    if WHAT == 'all':
        lums, clip, secs_ = {}, {}, {}
        for k in KEPT47 + ['SM_STEMRIVER']:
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
        res['info']['render'] = {'lum': lums, 'clipped': clip, 'secs': secs_}
        dark = {k: v for k, v in lums.items() if v < 0.015}
        blown = {k: v for k, v in clip.items() if v > 0.2}
        check('a frame of each new preset and the reacting Stem River renders lit, none blown out (mean %.3f to %.3f, '
              '%.1f %% clipped at most; %.1f to %.1f s at 20 %%)' % (
                  min(lums.values()), max(lums.values()), 100 * max(clip.values() or [0]), min(secs_.values() or [0]),
                  max(secs_.values() or [0])),
              len(lums) == len(KEPT47) + 1 and not dark and not blown, dark, blown)
        save()

    # ------------------------------------------------------------------ saved with a machine on and opened again
    defaults.apply('SM_KINETICRAIN', sc)               # (v47: Tesla Coil dropped as a preset - Kinetic Rain instead)
    o, _mo = mod_of('MX KineticRain')
    n_before = mesh_at(o, FL)[3]
    fp = os.path.join(OUT, 'v46_saved.blend')
    bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True)
    bpy.ops.wm.open_mainfile(filepath=fp, load_ui=False)
    sc = bpy.context.scene
    o, mo = mod_of('MX KineticRain')
    m = layers.get_input(mo, 'Material') if mo is not None else None
    n_after = mesh_at(o, FL)[3] if o is not None else -1
    check('saved with Kinetic Rain on and opened again: its drops in the Kinetic surface, the same %d faces of drops '
          'and wires' % n_before, sc.get('mx_preset') == 'SM_KINETICRAIN' and m is not None and
          m.get('mx_kind') == 'KINETIC' and n_after == n_before and n_before > 1000, n_after)
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
save()
n_ok = sum(1 for v in res['checks'].values() if v)
log('DONE %d/%d errors %d' % (n_ok, len(res['checks']), len(res['errors'])))
