"""v29: lit from within - a light inside a dark structure cutting rays through the haze (Ducky 3D, CGMatter), as
geometry-node visualizers. The rig's near-point light (DK_CORE, CGM_LANTERN) sits at the Look's origin, inside each; the
structure is what it shines through. Each reads the baked audio like groups.py's (MX_DATA_*: plays, scrubs and
renders exactly, nothing running at render time) and stores mx_val / mx_age / mx_u / mx_kick / mx_glow; the parts
are marked by mx_part for their surfaces (surfaces_v29c.py), the core is 2.

  MX DataBloom      Ducky 3D's fibre-optic data tangle (his data_tubes): 420 tubes traced once out of a core through
                    his turbulence (seeded, kept on a hidden data object), opening toward the camera, a third
                    smoked-glass fibres, the rest dark metal. The song streams out of the core along the fibres as
                    light: the light d metres along a fibre is the music of d / Light Speed seconds ago, so every hit
                    is a pulse born at the core racing out, each fibre carrying its band, the beat's packets of traffic
                    between; the core blazes on the hit
  MX MengerLantern  CGMatter's Menger lantern: a level-3 sponge (built once in Python, as 400 closed pieces) round a
                    light at its hollow centre; a quarter turn on an eased step every bar sweeps its beams through the
                    haze, the bass pushes its blocks apart (cracks of light), a few cells glow with their bands
  MX GyroidCore     CGMatter's gyroid core: his gyroid sheet (sin 7x cos 7y + ...) clipped to a sphere round a hollow
                    for the light, meshed once (surface nets, on a hidden data object); the walls swell along their
                    normals with the bass and thin in the drop, the inner walls glow hot near the core, a wave of heat
                    rising out through them on every hit; it turns slowly, lurching on the beat
"""
import math
import random

import bpy
import numpy as np

from .groups import REACT_CHANNELS, SPEC_SOURCES, Ctx, _join, _menu_default, _rot_y, data_inputs
from .groups_art import _store_all
from .groups_v26 import _stepped
from .groups_v28c import _TURB_OFS, _acc, _at, _level, _paths_node, _paths_object, _rot_z, _smooth
from .nodes import NB, Iface, new_tree

V29C_VERSION = 3          # v30: Drift and Tumble (always moving), the Data Bloom's Sway, Fibre Width and Smooth
                          # Push, the Menger Lantern's Beat Lurch; v31: the Data Bloom's Light Motion and Dashes (its
                          # light still, the strands moving instead), Push Travel, Wave Speed and Hit Whip
TAU = 2 * math.pi


# ------------------------------------------------------------------------------------ shared
def _chan_t(nb, C, name, ft):
    """A channel at a fractional song frame, the frames either side mixed (the delay line's read: build_throat's
    chan_t). name: an attribute name or a socket (a React To menu's)."""
    f0 = nb.math('FLOOR', ft)
    if isinstance(name, str):
        a, b = C.chan_at(name, f0), C.chan_at(name, nb.add(f0, 1.0))
    else:
        a, b = C.chan_at_s(name, f0), C.chan_at_s(name, nb.add(f0, 1.0))
    return nb.mixf(nb.sub(ft, f0), a, b)


def _drop(nb, C):
    """The drop eased in and out over about half a second (the mean of the last 12 frames, as Core Bloom's)."""
    dsum = None
    for q in range(6):
        v = C.chan_at('ch_drop', nb.sub(C.frame, float(2 * q)))
        dsum = v if dsum is None else nb.add(dsum, v)
    return nb.mul(dsum, 1.0 / 6.0)


def _rotate(nb, vec, rot):
    return nb.node('FunctionNodeRotateVector', {'Vector': vec, 'Rotation': rot}).outputs[0]


def _tilt(nb, euler):
    return nb.node('FunctionNodeEulerToRotation', {'Euler': euler}).outputs[0]


def _hash(i, k):
    """A fixed random 0..1 of an integer pair (the same on every machine and session)."""
    return random.Random(i * 7919 + k * 104729 + 17).random()


def _mesh_object(name, version, make, smooth=False):
    """A hidden data mesh with faces in Mixxer's data collection (groups_v28c._paths_object's way, for a structure
    built once in Python: the sponge, the gyroid): make() -> (verts, quads, {attribute: (domain, values)}), made
    again after a newer version; saved with the file, so playing and rendering run no Python."""
    from .. import bake
    o = bpy.data.objects.get(name)
    if o is not None and o.get('mx_paths_version') == version and o.type == 'MESH' and o.data is not None and \
            len(o.data.polygons):
        bake.hide_data(o)                       # (v56: a file from before has it standing in the view)
        return o
    verts, quads, attrs = make()
    verts = np.ascontiguousarray(verts, dtype=np.float32).reshape(-1, 3)
    quads = np.ascontiguousarray(quads, dtype=np.int32).reshape(-1, 4)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(verts))
    me.vertices.foreach_set('co', verts.ravel())
    me.loops.add(len(quads) * 4)
    me.loops.foreach_set('vertex_index', quads.ravel())
    me.polygons.add(len(quads))
    me.polygons.foreach_set('loop_start', np.arange(0, len(quads) * 4, 4, dtype=np.int32))
    me.polygons.foreach_set('loop_total', np.full(len(quads), 4, dtype=np.int32))
    me.update(calc_edges=True)
    for an, (domain, arr) in attrs.items():
        arr = np.ascontiguousarray(arr, dtype=np.float32)
        vec = arr.ndim == 2
        a = me.attributes.new(an, 'FLOAT_VECTOR' if vec else 'FLOAT', domain)
        a.data.foreach_set('vector' if vec else 'value', arr.ravel())
    if smooth:
        me.shade_smooth()
    if o is None or o.type != 'MESH':
        o = bpy.data.objects.new(name, me)
        bake._coll(bake.DATA_COLL, hide=True).objects.link(o)
    else:
        old = o.data
        o.data = me
        if old is not None and old.users == 0:
            bpy.data.meshes.remove(old)
    me.name = name
    o.hide_render = True
    o.display_type = 'BOUNDS'
    o.hide_select = True
    bake.hide_data(o)                           # (v56: it has faces - off in the views too)
    o['mx_paths_version'] = version
    return o


# ------------------------------------------------------------------------------------ MX DataBloom (Ducky 3D)
DATA = {'count': 420, 'seed': 4, 'turbulence': 13.0, 'turbulence2': 6.0, 'size2': 2.0, 'vortex': 1.0, 'steps': 50,
        'dt': 0.04, 'sub': 2, 'size': 1.6, 'reach': 2.6, 'open': 55.0}
DATA_KEEP = 3                       # every third traced point (the Catmull-Rom sweep passes through them)
DATA_OBJ = 'MX_DATA_DataBloomPaths'
DATA_VERSION = 5
DATA_TILT = (math.radians(-12.0), 0.0, 0.0)      # (its opening tilted up to the camera)
_UP = (0.0, 0.0, 1.0)
_OFF2 = (7.31, -2.17, 4.43)


def _ico_starts(count, seed, subdiv=2, keep=None):
    """His emitter: random points on the faces of an Ico Sphere of 1 (Emit From Faces, Random), each leaving along
    its face's normal; keep(normal) -> False skips a point (count are kept). Seeded."""
    import bisect

    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    bm.normal_update()
    faces = [(f.calc_area(), [v.co.copy() for v in f.verts], f.normal.copy()) for f in bm.faces]
    bm.free()
    tot = sum(a for a, _v, _n in faces)
    cum, acc = [], 0.0
    for a, _v, _n in faces:
        acc += a / tot
        cum.append(acc)
    rnd = random.Random(seed)
    out = []
    while len(out) < count:
        k = min(bisect.bisect_left(cum, rnd.random()), len(faces) - 1)
        _a, vs, nrm = faces[k]
        a, b = rnd.random(), rnd.random()
        if a + b > 1.0:
            a, b = 1.0 - a, 1.0 - b
        if keep is None or keep(nrm):
            out.append((vs[0] + (vs[1] - vs[0]) * a + (vs[2] - vs[0]) * b, nrm.normalized()))
    return out


def _data_paths():
    """Ducky 3D's data tubes (his _t9u_tangle(650, seed 4) for _v9u_data_tubes, Q4nWer8eP6Y + wzRTGJXwYBg): 420
    particles (his 650 fill a close shot; an open bloom reads better a third lighter) leave the faces of an ico
    sphere of 1 along their normals at 1 m/s (gravity off) and fly 50 frames of 0.04 s (2 sub-steps) through a
    Turbulence of 13 (three octaves of Perlin, size 1, raised 1 m), a wider Turbulence of 6 (size 2) and a gentle
    Vortex of 1 round Z (Blender's: -s^2 r + s Z x p - v). The emitter leaves a cap of DATA['open'] degrees toward -Y
    empty, so the bloom opens toward the camera with the core at its heart; half the tubes are traced and half their
    copies turned 180 degrees about Y (it turns about that axis), so it stays balanced round the core. Scaled about
    the emitter - the core, at the origin - so the bulk is 1.6 m from it, each cut where it first leaves
    DATA['reach'] -> (positions, {mx_s: 0..1 along, mx_len: its length (m), mx_t: which tube, mx_r: a random a tube
    (the fibres are those under Fibres), mx_b: its band 0..1, mx_p: its phase, mx_g: its gauge 0.8..1.2})."""
    from mathutils import Vector, noise
    T = DATA
    up, off2 = Vector(_UP), Vector(_OFF2)
    ofs = [Vector(o) for o in _TURB_OFS]

    def turb(p, strength, size, offset=None):
        q = (p + offset if offset is not None else p) / size
        return Vector([noise.turbulence(q + o, 3, False, noise_basis='PERLIN_NEW') for o in ofs]) * strength

    def acc(p, v):
        a = turb(p + up, T['turbulence'], 1.0) + turb(p, T['turbulence2'], T['size2'], off2)
        rot = up.cross(p) * T['vortex']
        rperp = p - up * p.dot(up)
        return a + rperp * -(T['vortex'] ** 2) + (rot - v)
    h = T['dt'] / T['sub']
    paths = []
    cap = math.cos(math.radians(T['open']))
    for p0, n0 in _ico_starts(T['count'] // 2, T['seed'], keep=lambda n: -n.y < cap):
        p, v = p0.copy(), n0.copy()
        pts = [p.copy()]
        for _ in range(T['steps']):
            for _ in range(T['sub']):
                v = v + acc(p, v) * h
                p = p + v * h
            pts.append(p.copy())
        paths.append(np.array([tuple(x) for x in pts])[::DATA_KEEP])
    paths = paths + [pp * np.array([-1.0, 1.0, -1.0]) for pp in paths]       # (balanced round the core as it turns)
    every = np.concatenate([pp[::3] for pp in paths])
    k = T['size'] / max(float(np.quantile(np.linalg.norm(every, axis=1), 0.7)), 1e-6)
    rnd = random.Random(T['seed'] + 11)
    pts, attrs = [], {n: [] for n in ('mx_s', 'mx_len', 'mx_t', 'mx_r', 'mx_b', 'mx_p', 'mx_g')}
    t = 0
    for pp in paths:
        pp = pp * k
        out = np.nonzero(np.linalg.norm(pp, axis=1) > T['reach'])[0]
        if len(out):
            pp = pp[:max(int(out[0]) + 1, 2)]
        seg = np.linalg.norm(np.diff(pp, axis=0), axis=1)
        s = np.concatenate([[0.0], np.cumsum(seg)])
        r, b, ph, gg = rnd.random(), rnd.random(), rnd.random(), rnd.uniform(0.8, 1.2)
        if len(pp) < 3 or s[-1] < 0.05:
            continue
        n = len(pp)
        pts.append(pp)
        for nm, val in (('mx_s', s / s[-1]), ('mx_len', np.full(n, s[-1])), ('mx_t', np.full(n, float(t))),
                        ('mx_r', np.full(n, r)), ('mx_b', np.full(n, b)), ('mx_p', np.full(n, ph)),
                        ('mx_g', np.full(n, gg))):
            attrs[nm].append(val)
        t += 1
    return np.concatenate(pts), {nm: np.concatenate(v) for nm, v in attrs.items()}


def data_object():
    return _paths_object(DATA_OBJ, DATA_VERSION, _data_paths)


def _sweep(nb, g, pts, drop=(), smooth=True):
    """The traced points as tubes: one curve a tube (mx_t, in order along it), Catmull-Rom through them, swept round
    by a circle scaled by mx_th (his Convert > Curve + Geometry Depth, filled caps). drop: the points' helper
    attributes, removed before the sweep (it would carry each onto every vertex)."""
    p2c = nb.node('GeometryNodePointsToCurves', {'Points': pts, 'Curve Group ID': nb.float_to_int(nb.named('mx_t')),
                                                 'Weight': nb.named('mx_s')}).outputs[0]
    for an in drop:
        p2c = nb.node('GeometryNodeRemoveAttribute', {'Geometry': p2c, 'Name': an}).outputs[0]
    cr = nb.node('GeometryNodeCurveSplineType', props={'spline_type': 'CATMULL_ROM'},
                 inputs={'Curve': p2c}).outputs[0]
    cr = nb.node('GeometryNodeSetSplineResolution', {'Geometry': cr, 'Resolution': g.socket('Smooth')}).outputs[0]
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': g.socket('Sides'), 'Radius': 1.0})
    tubes = nb.node('GeometryNodeCurveToMesh', {'Curve': cr, 'Profile Curve': prof.outputs['Curve'],
                                                 'Scale': nb.named('mx_th'), 'Fill Caps': True}).outputs[0]
    tubes = nb.node('GeometryNodeRemoveAttribute', {'Geometry': tubes, 'Name': 'mx_th'}).outputs[0]
    return nb.node('GeometryNodeSetShadeSmooth', {'Geometry': tubes, 'Shade Smooth': smooth}).outputs[0]


def _core(nb, g, C, kick, drop, size, domain='POINT'):
    """The emissive core at the origin, where the rig's light sits: swelling and blazing on the hit, its plasma
    churning on a clock that surges with the bass (mx_w: the surface's noise W; mx_q: where on the core). domain:
    where its mx_glow lives (the structure's: they are joined)."""
    fps = g.socket('FPS')
    churn = _acc(nb, nb.div(nb.named('ch_bass'), fps))
    w = nb.madd(nb.div(C.frame, fps), g.socket('Churn'), nb.mul(_at(nb, C, churn, C.frame), g.socket('BassChurn')))
    r = nb.mul(nb.mul(g.socket('CoreR'), size), nb.madd(kick, g.socket('Swell'), 1.0))
    ico = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': 4}).outputs['Mesh']
    ico = nb.store(ico, 'mx_q', nb.position(), data_type='FLOAT_VECTOR')
    ico = nb.node('GeometryNodeTransform', {'Geometry': ico, 'Scale': nb.xyz(r, r, r)}).outputs[0]
    ico = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': ico, 'Shade Smooth': True}).outputs[0]
    core = _store_all(nb, ico, nb.madd(kick, 0.4, 0.8), 0.0, 0.5, kick)
    cg = nb.mul(nb.mul(g.socket('CoreGlow'), nb.madd(kick, g.socket('Blaze'), 1.0)), nb.madd(drop, 0.4, 0.8))
    core = nb.store(core, 'mx_glow', cg, domain=domain)
    return nb.store(nb.store(core, 'mx_part', 2.0), 'mx_w', w)


def _motion_inputs(g):
    """v30: the motion it always keeps, music or not (the beat drives it on top)."""
    g.inp('Drift (turns a minute)', 'FLOAT', 0.0, -20.0, 20.0, key='Drift', description='A slow turn it always keeps, '
          'whatever the music (the beat\'s turns come on top)')
    g.inp('Tumble', 'FLOAT', 0.0, 0.0, 60.0, key='Tumble', description='Degrees its axis slowly wanders, always')


def _drift(nb, g, C):
    """The Drift's angle now (radians): turns a minute on the song's clock."""
    return nb.mul(nb.mul(nb.div(C.frame, g.socket('FPS')), g.socket('Drift')), TAU / 60.0)


def _wander(nb, g, C, p):
    """p turned by the Tumble: two slow sines on co-prime periods (17 s, 23 s), so the axis never repeats a path."""
    t = nb.div(C.frame, g.socket('FPS'))
    a = nb.mul(g.socket('Tumble'), math.pi / 180.0)
    ax = nb.mul(a, nb.math('SINE', nb.mul(t, TAU / 17.0)))
    ay = nb.mul(a, nb.math('SINE', nb.madd(t, TAU / 23.0, 1.3)))
    return _rotate(nb, p, _tilt(nb, nb.xyz(ax, ay, 0.0)))


def _core_inputs(g, size, swell, blaze, glow, churn, bass_churn, size_desc):
    g.panel('Core')
    g.inp('Core Size', 'FLOAT', size, 0.0, 5.0, subtype='DISTANCE', key='CoreR', description=size_desc)
    g.inp('Kick Swell', 'FLOAT', swell, 0.0, 4.0, key='Swell', description='How much a hit swells the core')
    g.inp('Kick Blaze', 'FLOAT', blaze, 0.0, 20.0, key='Blaze', description='How much brighter the core blazes on a '
          'hit')
    g.inp('Core Glow', 'FLOAT', glow, 0.0, 50.0, key='CoreGlow', description='Its light')
    g.inp('Churn', 'FLOAT', churn, 0.0, 10.0, description='How fast its plasma churns at rest')
    g.inp('Bass Churn', 'FLOAT', bass_churn, 0.0, 20.0, key='BassChurn', description='How much faster it churns on '
          'the bass (added up as the song plays: it never runs backward)')


def build_data_bloom():
    t = new_tree('MX DataBloom')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum: each glass fibre carries its band')
    g.inp('React To', 'MENU', key='React', description='The hits that launch the pulses out of the core and make it '
          'blaze')
    g.panel('Tangle')
    g.inp('Size', 'FLOAT', 1.0, 0.0, 20.0, description='How big the bloom is (1: Ducky 3D\'s, the bulk of it 1.6 m '
          'from the core, nothing past 2.6 m)')
    g.inp('Tube Radius', 'FLOAT', 0.017, 0.0, 1.0, subtype='DISTANCE', key='TubeR', description='The tubes (x a '
          'gauge of their own, 0.8 to 1.2; Ducky 3D: 0.017)')
    g.inp('Fibres', 'FLOAT', 0.34, 0.0, 1.0, subtype='FACTOR', description='The share of the tubes that are glass '
          'fibres carrying the data (Ducky 3D: a third); the rest are dark metal')
    g.inp('Smooth', 'INT', 2, 1, 12, description='Points the sweep adds between the traced ones')
    g.inp('Root Taper', 'FLOAT', 1.8, 0.2, 6.0, key='Taper', description='How much thicker the tubes are where they '
          'leave the core (1: even): thick roots cut wide rays')
    g.inp('Tube Sides', 'INT', 5, 3, 16, key='Sides')
    g.inp('Fibre Width', 'FLOAT', 1.0, 0.0, 4.0, key='FibreW', description='The glass fibres\' thickness against the '
          'tubes\' (v30: under 1 thinner glowing strands)')
    g.inp('Show', 'MENU', key='Show', description='The whole bloom, only the tangle or only the core: the Look puts '
          'the core on a layer of its own that casts no shadow, so the light inside it gets out while every tube '
          'still cuts its ray')
    g.panel('Data')
    g.inp('Light Speed', 'FLOAT', 6.0, 0.1, 1000.0, key='Speed', description='How fast the data runs out along the '
          'fibres (m/s): the light d metres from the core is the music of d / speed seconds ago')
    g.inp('Pulse Glow', 'FLOAT', 2.5, 0.0, 50.0, key='PulseGlow', description='How bright the pulse of a hit is')
    g.inp('Snare Pulses', 'FLOAT', 0.7, 0.0, 4.0, key='SnareW', description='How much the snare launches pulses too '
          '(the hits of React To at 1)')
    g.inp('Traffic', 'FLOAT', 0.4, 0.0, 20.0, description='The light of each fibre\'s band streaming out between the '
          'hits, in packets')
    g.inp('Packets (per beat)', 'FLOAT', 4.0, 0.0, 64.0, key='Packets', description='Packets of data a fibre carries '
          'each beat (they ride the beat out along it)')
    g.inp('Packet Length', 'FLOAT', 0.3, 0.0, 1.0, subtype='FACTOR', key='PacketLen', description='How much of '
          'each packet\'s slot is lit')
    g.inp('Calm', 'FLOAT', 0.15, 0.0, 1.0, subtype='FACTOR', description='The share of the fibres carrying traffic '
          'when it is quiet (the energy and the drop light the rest)')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow', description='How much brighter the data is in the drop '
          '(and as the energy rises)')
    g.inp('Curve', 'FLOAT', 1.5, 0.25, 6.0, description='Shapes the levels: higher = only peaks glow')
    g.inp('Light Motion', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', key='LightMove', description='v31: 1: the data '
          'runs out along the fibres; 0: the light stays where it is - each fibre lit by its band and flashing on the '
          'hit as it plays, its packets fixed along it (Dashes) - and the strands themselves move (Push Travel, Hit '
          'Whip)')
    g.inp('Dashes', 'FLOAT', 5.0, 0.0, 64.0, description='v31: packets fixed along each fibre when the light stays '
          'still (Light Motion 0)')
    g.panel('Turn')
    g.inp('Turn (turns per bar)', 'FLOAT', 0.02, -4.0, 4.0, key='Turn', description='The slow turn about its tilted '
          'axis')
    g.inp('Beat Lurch', 'FLOAT', 0.015, -1.0, 1.0, key='Lurch', description='Turns the bloom lurches on each beat '
          '(an eased step)')
    g.inp('Drop Open', 'FLOAT', 0.1, 0.0, 2.0, key='Open', description='How far the drop pushes the tubes outward '
          '(the roots stay at the core)')
    g.inp('Kick Push', 'FLOAT', 0.025, 0.0, 1.0, key='Push', description='How far a hit pushes them')
    g.inp('Smooth Push', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='SmoothPush', description='1: the push of a '
          'hit eased in and out over a third of a second round it (still peaking on the hit), 0: as sharp as the hit')
    g.inp('Sway', 'FLOAT', 0.0, 0.0, 2.0, subtype='DISTANCE', key='Sway', description='How far the strands drift on '
          'their own, always, like weed in a slow current (most at their tips; the hits push them on top)')
    g.inp('Sway Speed', 'FLOAT', 0.25, 0.0, 4.0, key='SwaySpeed', description='How fast that current flows')
    g.inp('Push Travel', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='PushTravel', description='v31: 1: a hit\'s '
          'push leaves the core on the hit and runs out along the strands as a wave (the mesh rippling outward); 0: '
          'every point at once')
    g.inp('Wave Speed', 'FLOAT', 5.0, 0.1, 100.0, key='WaveSpeed', description='v31: how fast that wave runs out '
          'along the strands (m/s)')
    g.inp('Hit Whip', 'FLOAT', 0.0, 0.0, 2.0, subtype='DISTANCE', key='Whip', description='v31: how far the wave '
          'throws the strands sideways as it runs out along them (most at their tips)')
    _motion_inputs(g)
    _core_inputs(g, 0.3, 0.3, 2.5, 6.0, 0.2, 0.8, 'The core the tubes grow out of')
    g.inp('Material', 'MATERIAL', description='The metal tubes, the glass fibres (mx_part 1, their light in mx_glow) '
          'and the core (2): the Data Bloom surface')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    kick = C.chan_at_s(react, C.frame)
    bar = _smooth(nb, C, 'ch_bar')
    fps = g.socket('FPS')
    size = g.socket('Size')
    paths = _paths_node(nb, data_object())
    drop = _drop(nb, C)
    turn = nb.mul(nb.madd(g.socket('Turn'), bar, nb.mul(g.socket('Lurch'), _stepped(nb, C.chan_at('ch_beat', C.frame),
                                                                                     3.0))), TAU)
    turn = nb.add(turn, _drift(nb, g, C))
    # (v30: Smooth Push - the hit eased over the frames round it, a raised cosine four frames either side, so the
    # push rises into the hit and settles: every frame sampled, the hit's own spike spread out, not echoed)
    ks = None
    for off in range(-4, 5):
        w = (0.5 + 0.5 * math.cos(math.pi * off / 5.0)) / 5.0
        v = nb.mul(C.chan_at_s(react, nb.add(C.frame, float(off))), w)
        ks = v if ks is None else nb.add(ks, v)
    kpush = nb.mixf(g.socket('SmoothPush'), kick, ks)
    nb.next_col()
    # ---- the tubes: the traced paths turned about the bloom's open axis (it keeps facing the camera), pushed out by
    # the drop and the hit (the roots anchored at the core), tilted up to the camera
    S = nb.named('mx_s')
    # (v31: Push Travel - the hit's push leaving the core on the hit and running out along the strand at Wave Speed:
    # the point d metres out moves with the hit of d / speed ago, eased like Smooth Push over five taps)
    d0 = nb.mul(nb.mul(S, nb.named('mx_len')), size)
    fw = nb.sub(C.frame, nb.mul(nb.div(d0, nb.math('MAXIMUM', g.socket('WaveSpeed'), 0.01)), fps))
    kw = None
    for off, w in ((-2.0, 1.0 / 12.0), (-1.0, 0.25), (0.0, 1.0 / 3.0), (1.0, 0.25), (2.0, 1.0 / 12.0)):
        v = nb.mul(_chan_t(nb, C, react, nb.madd(nb.mul(g.socket('SmoothPush'), 1.5), off, fw)), w)
        kw = v if kw is None else nb.add(kw, v)
    kpush = nb.mixf(g.socket('PushTravel'), kpush, kw)
    push = nb.add(nb.mul(drop, g.socket('Open')), nb.mul(kpush, g.socket('Push')))
    p = nb.vmath('SCALE', nb.position(), scale=nb.mul(size, nb.madd(push, S, 1.0)))
    # (v31: Hit Whip - the wave throwing each strand sideways, its own way, most at the tip)
    wd = nb.node('ShaderNodeTexNoise', inputs={'Vector': nb.xyz(nb.mul(nb.named('mx_p'), 17.3), 0.37, 0.0),
                                                'Scale': 1.0, 'Detail': 0.0}).outputs['Color']
    wdir = nb.vmath('NORMALIZE', nb.vmath('SUBTRACT', wd, (0.5, 0.5, 0.5)))
    p = nb.vmath('ADD', p, nb.vmath('SCALE', wdir, scale=nb.mul(nb.mul(nb.mul(kw, g.socket('Whip')), size),
                                                                   nb.math('POWER', S, 1.3))))
    # (v30: the Sway - a slow 4D noise current through the strands, always flowing, most at the tips)
    cur = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '4D'},
                  inputs={'Vector': nb.position(), 'W': nb.mul(nb.div(C.frame, fps), g.socket('SwaySpeed')),
                          'Scale': 0.9, 'Detail': 1.0})
    sway = nb.vmath('SUBTRACT', nb.out(cur, 'Color'), (0.5, 0.5, 0.5))
    sway = nb.vmath('SCALE', sway, scale=nb.mul(nb.mul(g.socket('Sway'), 2.0),
                                                 nb.mul(size, nb.math('POWER', S, 1.5))))
    p = nb.vmath('ADD', p, sway)
    p = _rotate(nb, _rot_y(nb, p, turn), _tilt(nb, DATA_TILT))
    p = _wander(nb, g, C, p)
    geo = nb.node('GeometryNodeMeshToPoints', props={'mode': 'VERTICES'}, inputs={'Mesh': paths}).outputs[0]
    geo = nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Position': p}).outputs[0]
    taper = nb.madd(nb.math('POWER', nb.sub(1.0, S), 2.0), nb.sub(g.socket('Taper'), 1.0), 1.0)
    geo = nb.store(geo, 'mx_th', nb.mul(nb.mul(g.socket('TubeR'), taper), nb.mul(nb.named('mx_g'), size)))
    geo = nb.store(geo, 'mx_d', nb.mul(nb.mul(S, nb.named('mx_len')), size))        # metres out from the core
    sep = nb.node('GeometryNodeSeparateGeometry', props={'domain': 'POINT'},
                  inputs={'Geometry': geo, 'Selection': nb.compare('LESS_THAN', nb.named('mx_r'), g.socket('Fibres'))})
    nb.next_col()
    # ---- the fibres: a point d metres out along one shows the music of d / speed seconds ago - the hits of then as a
    # pulse (its band's level of then as its light, each fibre a little its own) and the band's traffic in packets
    # riding the beat of then, on a share of the fibres that grows with the energy and the drop of then
    fib = sep.outputs['Selection']
    fib = nb.store(fib, 'mx_th', nb.mul(nb.named('mx_th'), g.socket('FibreW')))      # (v30: thinner glowing strands)
    ft = nb.sub(C.frame, nb.mul(nb.mul(nb.div(nb.named('mx_d'), nb.math('MAXIMUM', g.socket('Speed'), 0.01)), fps),
                                g.socket('LightMove')))         # (v31: Light Motion 0 - the moment itself, in place)
    hit = nb.clamp(nb.madd(_chan_t(nb, C, 'ch_snare', ft), g.socket('SnareW'), _chan_t(nb, C, react, ft)), 0.0, 1.5)
    band = nb.mul(nb.named('mx_b'), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.85))
    lvl = nb.math('MINIMUM', _level(nb, g, C, src, band, ft), 1.2)
    fib = nb.store(fib, 'mx_lvl', lvl)
    fib = nb.store(fib, 'mx_hit', hit)
    ph = nb.named('mx_p')
    lm = g.socket('LightMove')
    q = nb.math('FRACT', nb.add(nb.mul(nb.mul(_chan_t(nb, C, 'ch_beat', ft), g.socket('Packets')), lm),
                                nb.madd(nb.mul(nb.named('mx_s'), g.socket('Dashes')), nb.sub(1.0, lm),
                                        nb.mul(ph, 7.31))))
    on = nb.map_range(nb.sub(g.socket('PacketLen'), q), -0.03, 0.03, 0.0, 1.0)
    lift = nb.math('MAXIMUM', _chan_t(nb, C, 'ch_drop', ft), _chan_t(nb, C, 'ch_energy', ft))
    share = nb.madd(lift, nb.sub(1.0, g.socket('Calm')), g.socket('Calm'))
    act = nb.map_range(nb.sub(share, nb.math('FRACT', nb.mul(ph, 13.7))), -0.06, 0.06, 0.0, 1.0)
    fib = nb.store(fib, 'mx_tr', nb.mul(on, act))
    fib = nb.store(fib, 'mx_lift', nb.madd(lift, g.socket('DropGlow'), 1.0))
    nb.next_col()
    lvl, hit = nb.named('mx_lvl'), nb.named('mx_hit')
    each = nb.madd(nb.math('FRACT', nb.mul(ph, 29.3)), 0.5, 0.75)
    pulse = nb.mul(nb.mul(g.socket('PulseGlow'), nb.math('POWER', hit, 3.0)), nb.madd(lvl, 0.92, 0.08))
    traffic = nb.mul(nb.mul(g.socket('Traffic'), lvl), nb.named('mx_tr'))
    fib = nb.store(fib, 'mx_glow', nb.mul(nb.mul(nb.add(pulse, traffic), each), nb.named('mx_lift')))
    fib = nb.store(_store_all(nb, fib, lvl, 0.0, S, kick), 'mx_part', 1.0)
    metal = _store_all(nb, sep.outputs['Inverted'], 0.0, 0.0, S, kick)
    metal = nb.store(nb.store(metal, 'mx_glow', 0.0), 'mx_part', 0.0)
    helpers = ('mx_lvl', 'mx_hit', 'mx_tr', 'mx_lift', 'mx_s', 'mx_len', 'mx_t', 'mx_r', 'mx_b', 'mx_p', 'mx_g')
    tubes = _join(nb, _sweep(nb, g, metal, helpers), _sweep(nb, g, fib, helpers))
    nb.next_col()
    core = _core(nb, g, C, kick, drop, size)
    show = nb.menu_switch(g.socket('Show'), [('All', _join(nb, tubes, core)), ('Tangle', tubes), ('Core', core)],
                          data_type='GEOMETRY')
    body = nb.node('GeometryNodeSetMaterial', {'Geometry': show, 'Material': g.socket('Material')})
    nb.link(body.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'Show', 'All')
    t['mx_version'] = V29C_VERSION
    return t


# ------------------------------------------------------------------------------------ MX MengerLantern (CGMatter)
MENGER = {'level': 3, 'seed': 8}
MENGER_OBJ = 'MX_DATA_MengerLantern'
MENGER_VERSION = 1
MENGER_TILT = (math.radians(24.0), math.radians(-12.0), math.radians(38.0))       # his demo's
_FACES = (((1, 0, 0), ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1))),
          ((-1, 0, 0), ((0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0))),
          ((0, 1, 0), ((0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0))),
          ((0, -1, 0), ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1))),
          ((0, 0, 1), ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1))),
          ((0, 0, -1), ((0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0))))


def _menger_mesh():
    """CGMatter's Menger sponge (his Repeat Zone 'keep the 20 of 27', three passes; the Fractal Cathedral builds its
    pillars the same way) of side 1 round the origin, as its 400 smallest sponges - the pieces the second pass leaves,
    20 cells each - every one a closed hull of its own (the faces between a cell and air or another piece), so the
    bass can push them apart without opening into the stone. Points: mx_o1 / mx_o2 (where the piece's block and
    sub-block sit, -1..1 a component). Faces: mx_c (a random a cell: the few that glow), mx_b (its band 0..1), mx_out
    (1 on the sponge's outside)."""
    cells = {(0, 0, 0)}
    for _ in range(MENGER['level']):
        cells = {(x * 3 + i, y * 3 + j, z * 3 + k) for (x, y, z) in cells for i in range(3) for j in range(3)
                 for k in range(3) if (i == 1) + (j == 1) + (k == 1) < 2}
    n = 3 ** MENGER['level']
    seed = MENGER['seed']
    verts, vid, quads, o1, o2, fc, fb, fo = [], {}, [], [], [], [], [], []
    for c in sorted(cells):
        pc = (c[0] // 3, c[1] // 3, c[2] // 3)
        ci = (c[0] * n + c[1]) * n + c[2]
        for d, quad in _FACES:
            nc = (c[0] + d[0], c[1] + d[1], c[2] + d[2])
            if nc in cells and (nc[0] // 3, nc[1] // 3, nc[2] // 3) == pc:
                continue
            ids = []
            for q in quad:
                key = (pc, c[0] + q[0], c[1] + q[1], c[2] + q[2])
                i = vid.get(key)
                if i is None:
                    i = vid[key] = len(verts)
                    verts.append(((key[1] / n) - 0.5, (key[2] / n) - 0.5, (key[3] / n) - 0.5))
                    o1.append(tuple(x // 3 - 1.0 for x in pc))
                    o2.append(tuple(x % 3 - 1.0 for x in pc))
                ids.append(i)
            quads.append(ids)
            fc.append(_hash(ci, seed))
            fb.append(_hash(ci, seed + 1))
            fo.append(1.0 if min(nc) < 0 or max(nc) >= n else 0.0)
    return np.array(verts), np.array(quads), {'mx_o1': ('POINT', np.array(o1)), 'mx_o2': ('POINT', np.array(o2)),
                                              'mx_c': ('FACE', np.array(fc)), 'mx_b': ('FACE', np.array(fb)),
                                              'mx_out': ('FACE', np.array(fo))}


def menger_object():
    return _mesh_object(MENGER_OBJ, MENGER_VERSION, _menger_mesh)


def build_menger_lantern():
    t = new_tree('MX MengerLantern')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum: the few glowing cells, each its band')
    g.inp('React To', 'MENU', key='React', description='The hits that make the core blaze and push the blocks out a '
          'little')
    g.panel('Sponge')
    g.inp('Size', 'FLOAT', 2.4, 0.0, 50.0, subtype='DISTANCE', description='Its side (CGMatter: 2.4 m)')
    g.inp('Show', 'MENU', key='Show', description='The whole lantern, only the sponge or only the core: the Look '
          'puts the core on a layer of its own that casts no shadow, so the light inside it gets out through the '
          'tunnels')
    g.panel('Turn')
    g.inp('Quarter Turns (per bar)', 'FLOAT', 1.0, -8.0, 8.0, key='Quarter', description='Quarter turns about its '
          'own axis each bar, each an eased step: its beams sweep the haze and settle')
    g.inp('Snap', 'FLOAT', 3.0, 1.0, 12.0, description='How hard each quarter turn eases in (1: an even turn)')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.01, -4.0, 4.0, key='Spin', description='The slow turn of its axis under '
          'the music')
    g.inp('Beat Lurch', 'FLOAT', 0.0, -1.0, 1.0, key='Lurch', description='Turns it lurches on each beat (an eased '
          'step), on top of the quarter turns')
    _motion_inputs(g)
    g.panel('Breath')
    g.inp('Bass Breath', 'FLOAT', 0.03, 0.0, 1.0, key='Breath', description='How far the bass pushes its 20 blocks '
          'apart (a share of the side): the cracks between them open and more light escapes')
    g.inp('Fine Breath', 'FLOAT', 0.4, 0.0, 2.0, subtype='FACTOR', key='Fine', description='How far the smaller '
          'blocks inside them part too (a share of that)')
    g.inp('Drop Open', 'FLOAT', 0.02, 0.0, 1.0, key='Open', description='How far the drop pushes them apart')
    g.inp('Kick Push', 'FLOAT', 0.006, 0.0, 1.0, key='Push', description='How far a hit pushes them')
    g.panel('Cells')
    g.inp('Glowing Cells', 'FLOAT', 0.006, 0.0, 1.0, subtype='FACTOR', key='Cells', description='The share of the '
          'outside cells that glow with their band')
    g.inp('Cell Glow', 'FLOAT', 2.5, 0.0, 50.0, key='CellGlow', description='How bright they glow at full band')
    g.inp('Drop Cells', 'FLOAT', 1.0, 0.0, 10.0, key='DropCells', description='How many more of them glow in the '
          'drop (x the share)')
    g.inp('Curve', 'FLOAT', 1.6, 0.25, 6.0, description='Shapes the levels: higher = only peaks glow')
    _core_inputs(g, 0.14, 0.35, 2.5, 8.0, 0.3, 0.8, 'The core of light in its hollow centre')
    g.inp('Material', 'MATERIAL', description='The stone (its glowing cells in mx_glow) and the core (mx_part 2): '
          'the Menger Lantern surface')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    kick = C.chan_at_s(react, C.frame)
    bar = _smooth(nb, C, 'ch_bar')
    bass = _smooth(nb, C, 'ch_bass')
    drop = _drop(nb, C)
    size = g.socket('Size')
    sponge = _paths_node(nb, menger_object())
    sponge = nb.store(sponge, 'mx_rest', nb.position(), data_type='FLOAT_VECTOR')     # (the stone's texture)
    nb.next_col()
    # ---- the pieces pushed apart from the centre (each block by the bass, the drop and the hit; the sub-blocks
    # inside it by a share of that), turned a quarter turn an eased step at a time about its own axis, tilted, and
    # the axis turned slowly
    a1 = nb.mul(size, nb.add(nb.madd(bass, g.socket('Breath'), nb.mul(drop, g.socket('Open'))),
                             nb.mul(kick, g.socket('Push'))))
    a2 = nb.mul(a1, g.socket('Fine'))
    p = nb.vmath('SCALE', nb.position(), scale=size)
    p = nb.vmath('ADD', p, nb.vmath('SCALE', nb.named('mx_o1', 'FLOAT_VECTOR'), scale=a1))
    p = nb.vmath('ADD', p, nb.vmath('SCALE', nb.named('mx_o2', 'FLOAT_VECTOR'), scale=a2))
    quarter = nb.mul(_stepped(nb, nb.mul(bar, g.socket('Quarter')), g.socket('Snap')), math.pi / 2.0)
    lurch = nb.mul(nb.mul(g.socket('Lurch'), _stepped(nb, C.chan_at('ch_beat', C.frame), 3.0)), TAU)
    quarter = nb.add(nb.add(quarter, lurch), _drift(nb, g, C))
    p = _rotate(nb, _rot_z(nb, p, quarter), _tilt(nb, MENGER_TILT))
    p = _wander(nb, g, C, p)
    p = _rot_z(nb, p, nb.mul(nb.mul(bar, g.socket('Spin')), TAU))
    geo = nb.node('GeometryNodeSetPosition', {'Geometry': sponge, 'Position': p}).outputs[0]
    nb.next_col()
    # ---- a few cells on the outside glow with their band (more of them in the drop)
    share = nb.mul(g.socket('Cells'), nb.madd(drop, g.socket('DropCells'), 1.0))
    lit = nb.mul(nb.named('mx_out'), nb.map_range(nb.sub(share, nb.named('mx_c')), -0.004, 0.004, 0.0, 1.0))
    band = nb.mul(nb.named('mx_b'), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.85))
    lvl = nb.math('MINIMUM', _level(nb, g, C, src, band), 1.2)
    geo = nb.store(geo, 'mx_glow', nb.mul(nb.mul(lit, lvl), g.socket('CellGlow')), domain='FACE')
    _x, _y, pz = nb.sep(nb.position())
    geo = _store_all(nb, geo, nb.mul(bass, 0.6), 0.0, nb.clamp(nb.madd(nb.div(pz, size), 1.0, 0.5)), kick)
    geo = nb.store(geo, 'mx_part', 0.0)
    for an in ('mx_o1', 'mx_o2', 'mx_c', 'mx_b', 'mx_out'):
        geo = nb.node('GeometryNodeRemoveAttribute', {'Geometry': geo, 'Name': an}).outputs[0]
    nb.next_col()
    core = _core(nb, g, C, kick, drop, 1.0, domain='FACE')
    show = nb.menu_switch(g.socket('Show'), [('All', _join(nb, geo, core)), ('Sponge', geo), ('Core', core)],
                          data_type='GEOMETRY')
    body = nb.node('GeometryNodeSetMaterial', {'Geometry': show, 'Material': g.socket('Material')})
    nb.link(body.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'Show', 'All')
    t['mx_version'] = V29C_VERSION
    return t


# ------------------------------------------------------------------------------------ MX GyroidCore (CGMatter)
GYROID = {'A': 7.0, 'thick': 0.28, 'radius': 1.0, 'hollow': 0.24, 'blend': 0.3, 'box': 1.1, 'res': 112,
          'thin': 0.02}             # (thin: the most the walls may thin, under the thinnest's half: 0.28 / (7 sqrt 3))
GYROID_OBJ = 'MX_DATA_GyroidCore'
GYROID_VERSION = 1
GYROID_TILT = (math.radians(18.0), math.radians(-10.0), math.radians(25.0))


def _smin(a, b, c):
    """Blender's Smooth Minimum (Math node): min(a, b) - h^3 c / 6, h = max(c - |a - b|, 0) / c."""
    h = np.maximum(c - np.abs(a - b), 0.0) / c
    return np.minimum(a, b) - h * h * h * c / 6.0


def _gyroid_field(p):
    """His density (equation_surface_tree, implicit): Thickness - |f| with f = sin(Ax) cos(Ay) + sin(Ay) cos(Az) +
    sin(Az) cos(Ax), A 7, smooth-minned (0.3) with 4 (Radius - |p|), and with 4 (|p| - hollow) for the light's
    chamber (his light sat in the wall; here it must shine out). p: (..., 3); solid where > 0."""
    G = GYROID
    A = G['A']
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    f = np.sin(A * x) * np.cos(A * y) + np.sin(A * y) * np.cos(A * z) + np.sin(A * z) * np.cos(A * x)
    r = np.sqrt(x * x + y * y + z * z)
    d = _smin(G['thick'] - np.abs(f), 4.0 * (G['radius'] - r), G['blend'])
    return _smin(d, 4.0 * (r - G['hollow']), G['blend'])


def _surface_nets(F, lo, h):
    """The surface F = 0 of samples F (n x n x n on a grid from lo, spacing h; solid where F > 0, empty at the
    border) as quads (naive surface nets): a vertex in each cell the surface crosses, at the mean of its edge
    crossings, and a quad round each grid edge it crosses, facing out of the solid -> (verts, quads)."""
    s = F > 0.0
    n = F.shape[0]
    nc = n - 1
    acc = np.zeros((nc, nc, nc, 3), np.float32)
    cnt = np.zeros((nc, nc, nc), np.int32)
    grid = (lo + h * np.arange(n)).astype(np.float32)
    lo_, hi_ = slice(0, n - 1), slice(1, n)
    for ax in range(3):
        a, b = [slice(None)] * 3, [slice(None)] * 3
        a[ax], b[ax] = lo_, hi_
        f0, f1 = F[tuple(a)], F[tuple(b)]
        x = s[tuple(a)] != s[tuple(b)]
        t = np.where(x, f0 / np.where(x, f0 - f1, 1.0), 0.0).astype(np.float32)
        shp = x.shape
        P = np.empty(shp + (3,), np.float32)
        for c in range(3):
            P[..., c] = np.broadcast_to(grid[:shp[c]].reshape([shp[c] if k == c else 1 for k in range(3)]), shp)
        P[..., ax] += t * h
        P *= x[..., None]
        xi = x.astype(np.int32)
        o = [k for k in range(3) if k != ax]
        for d0 in (lo_, hi_):
            for d1 in (lo_, hi_):
                idx = [slice(None)] * 3
                idx[o[0]], idx[o[1]] = d0, d1
                acc += P[tuple(idx)]
                cnt += xi[tuple(idx)]
    act = cnt > 0
    vid = np.full(cnt.shape, -1, np.int64)
    vid[act] = np.arange(int(act.sum()))
    V = acc[act] / cnt[act][:, None]
    quads = []
    for ax in range(3):
        a, b = [slice(None)] * 3, [slice(None)] * 3
        a[ax], b[ax] = lo_, hi_
        e = np.argwhere(s[tuple(a)] != s[tuple(b)])
        o = [k for k in range(3) if k != ax]
        e = e[(e[:, o[0]] >= 1) & (e[:, o[0]] <= n - 2) & (e[:, o[1]] >= 1) & (e[:, o[1]] <= n - 2)]
        solid_lo = s[tuple(a)][tuple(e.T)]
        q = []
        for d0, d1 in ((1, 1), (0, 1), (0, 0), (1, 0)):       # counter-clockwise round +ax in the (o0, o1) plane
            c = e.copy()
            c[:, o[0]] -= d0
            c[:, o[1]] -= d1
            q.append(vid[tuple(c.T)])
        q = np.stack(q, 1)
        keep = solid_lo if ax != 1 else ~solid_lo             # (x, z) round y is the clockwise way
        q[~keep] = q[~keep][:, ::-1]
        quads.append(q)
    return V, np.concatenate(quads)


def _gyroid_mesh():
    """His gyroid core (equation_surface_tree's implicit mode, demo_equation_surface: A 7, Thickness 0.28, Radius 1,
    a box of +-1.1) meshed once - surface nets on a grid of GYROID['res'] instead of his Volume to Mesh every frame -
    each vertex then moved onto the surface (a Newton step). Points: mx_n (the outward normal, from the field's
    gradient: the walls swell along it)."""
    G = GYROID
    n, L = G['res'] + 1, G['box']
    g1 = np.linspace(-L, L, n)
    X, Y, Z = np.meshgrid(g1, g1, g1, indexing='ij')
    F = _gyroid_field(np.stack([X, Y, Z], -1))
    V, Q = _surface_nets(F, -L, g1[1] - g1[0])
    V = V.astype(np.float64)
    e = 1e-3

    def grad(P):
        return np.stack([(_gyroid_field(P + np.array(d) * e) - _gyroid_field(P - np.array(d) * e)) / (2 * e)
                         for d in ((1, 0, 0), (0, 1, 0), (0, 0, 1))], -1)
    for _ in range(2):
        gr = grad(V)
        V = V - (_gyroid_field(V) / np.maximum((gr * gr).sum(-1), 1e-6))[:, None] * gr
    gr = grad(V)
    N = -gr / np.maximum(np.linalg.norm(gr, axis=1), 1e-9)[:, None]
    return V, Q, {'mx_n': ('POINT', N)}


def gyroid_object():
    return _mesh_object(GYROID_OBJ, GYROID_VERSION, _gyroid_mesh, smooth=True)


def build_gyroid_core():
    t = new_tree('MX GyroidCore')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('React To', 'MENU', key='React', description='The hits that make the core blaze and send a wave of heat '
          'out through the walls')
    g.panel('Lattice')
    g.inp('Size', 'FLOAT', 1.0, 0.0, 50.0, subtype='DISTANCE', description='Its radius (CGMatter: 1 m)')
    g.inp('Show', 'MENU', key='Show', description='The whole core, only the lattice or only the core: the Look puts '
          'the core on a layer of its own that casts no shadow, so its light gets out through the tunnels')
    g.panel('Turn')
    g.inp('Turn (turns per bar)', 'FLOAT', 0.03, -4.0, 4.0, key='Turn', description='The slow turn about its tilted '
          'axis')
    g.inp('Beat Lurch', 'FLOAT', 0.02, -1.0, 1.0, key='Lurch', description='Turns it lurches on each beat (an eased '
          'step)')
    _motion_inputs(g)
    g.panel('Walls')
    g.inp('Bass Swell', 'FLOAT', 0.035, 0.0, 0.3, key='BassSwell', description='How far the bass swells the walls (m, '
          'along their normals: the tunnels narrow on the wobble)')
    g.inp('Drop Open', 'FLOAT', 0.035, 0.0, 0.3, key='Open', description='How far the drop thins the walls (m): the '
          'tunnels open and more light gets out (never thinner than 0.04 x Size)')
    g.panel('Heat')
    g.inp('Heat', 'FLOAT', 4.0, 0.0, 50.0, description='How hot the inner walls glow (CGMatter: 5)')
    g.inp('Heat Inner', 'FLOAT', 0.25, 0.0, 1.0, subtype='FACTOR', key='Inner', description='Where the heat is full '
          '(a share of the radius; CGMatter: 0.25)')
    g.inp('Heat Outer', 'FLOAT', 0.85, 0.0, 1.0, subtype='FACTOR', key='Outer', description='Where it is gone '
          '(CGMatter: 0.85)')
    g.inp('Kick Heat', 'FLOAT', 1.5, 0.0, 20.0, key='KickHeat', description='How much hotter the walls glow on a hit')
    g.inp('Heat Speed', 'FLOAT', 4.0, 0.1, 1000.0, key='Speed', description='How fast a hit\'s heat rises out through '
          'the walls (m/s)')
    _core_inputs(g, 0.09, 0.35, 2.5, 8.0, 0.3, 0.8, 'The white-hot core in its hollow centre')
    g.inp('Material', 'MATERIAL', description='The ceramic (its heat in mx_glow) and the core (mx_part 2): the Gyroid '
          'Core surface')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    kick = C.chan_at_s(react, C.frame)
    bar = _smooth(nb, C, 'ch_bar')
    bass = _smooth(nb, C, 'ch_bass')
    drop = _drop(nb, C)
    fps = g.socket('FPS')
    size = g.socket('Size')
    lattice = _paths_node(nb, gyroid_object())
    turn = nb.mul(nb.madd(g.socket('Turn'), bar, nb.mul(g.socket('Lurch'), _stepped(nb, C.chan_at('ch_beat', C.frame),
                                                                                     3.0))), TAU)
    turn = nb.add(turn, _drift(nb, g, C))
    nb.next_col()
    # ---- the walls along their normals (the bass swells them, the drop thins them), scaled, turned, tilted
    lattice = nb.store(lattice, 'mx_r0', nb.vmath('LENGTH', nb.position()))
    disp = nb.math('MAXIMUM', nb.sub(nb.mul(bass, g.socket('BassSwell')), nb.mul(drop, g.socket('Open'))),
                   nb.mul(size, -GYROID['thin']))
    p = nb.vmath('ADD', nb.vmath('SCALE', nb.position(), scale=size),
                 nb.vmath('SCALE', nb.named('mx_n', 'FLOAT_VECTOR'), scale=disp))
    p = _wander(nb, g, C, _rotate(nb, _rot_z(nb, p, turn), _tilt(nb, GYROID_TILT)))
    geo = nb.node('GeometryNodeSetPosition', {'Geometry': lattice, 'Position': p}).outputs[0]
    nb.next_col()
    # ---- the heat: full near the core and gone toward the outside (his smoothstep, squared), banked low when it is
    # calm and high in the drop, a wave of it rising out from the chamber on every hit (a point r out shows the hit of
    # (r - hollow) / speed seconds ago)
    r0 = nb.named('mx_r0')
    hf = nb.map_range(r0, g.socket('Outer'), g.socket('Inner'), 0.0, 1.0, interp='SMOOTHSTEP')
    hf = nb.mul(hf, hf)
    dr = nb.mul(nb.math('MAXIMUM', nb.sub(r0, GYROID['hollow']), 0.0), size)
    ft = nb.sub(C.frame, nb.mul(nb.div(dr, nb.math('MAXIMUM', g.socket('Speed'), 0.01)), fps))
    k = nb.clamp(_chan_t(nb, C, react, ft), 0.0, 1.5)
    lift = nb.math('MAXIMUM', drop, C.chan_at('ch_energy', C.frame))
    heat = nb.mul(nb.mul(g.socket('Heat'), hf), nb.madd(k, g.socket('KickHeat'), nb.madd(lift, 0.65, 0.35)))
    geo = nb.store(geo, 'mx_glow', heat)
    geo = _store_all(nb, geo, nb.madd(k, 0.5, hf), 0.0, r0, kick)
    for an in ('mx_n', 'mx_r0'):
        geo = nb.node('GeometryNodeRemoveAttribute', {'Geometry': geo, 'Name': an}).outputs[0]
    geo = nb.store(geo, 'mx_part', 0.0)
    nb.next_col()
    core = _core(nb, g, C, kick, drop, size)
    show = nb.menu_switch(g.socket('Show'), [('All', _join(nb, geo, core)), ('Lattice', geo), ('Core', core)],
                          data_type='GEOMETRY')
    body = nb.node('GeometryNodeSetMaterial', {'Geometry': show, 'Material': g.socket('Material')})
    nb.link(body.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'Show', 'All')
    t['mx_version'] = V29C_VERSION
    return t


def repair():
    """The data objects (made again if a file lost them) and every group of this module that reads them pointed at
    them; returns how many groups were re-pointed."""
    n = 0
    for name, make in PATHS.items():
        t = bpy.data.node_groups.get(name)
        node = t.nodes.get('MX Paths') if t is not None else None
        if node is None:
            continue
        obj = make()
        s = node.inputs['Object']
        if s.default_value != obj:
            s.default_value = obj
            n += 1
    return n


PATHS = {'MX DataBloom': data_object, 'MX MengerLantern': menger_object, 'MX GyroidCore': gyroid_object}
BUILDERS = {'MX DataBloom': build_data_bloom, 'MX MengerLantern': build_menger_lantern,
            'MX GyroidCore': build_gyroid_core}
for _b in BUILDERS.values():
    _b.version = V29C_VERSION
