"""v28: Ducky 3D's techniques as geometry-node visualizers, each the whole preset on its own - part c. Each reads the
baked audio like groups.py's (MX_DATA_*: plays, scrubs and renders exactly, nothing running at render time) and
stores mx_val / mx_age / mx_u / mx_kick / mx_glow, so it wears any Surface and takes any Visualizer Effect.

  MX VortexStrands  Ducky 3D's frozen particle paths, galaxy style: the flight paths of particles shot from a sphere
                    through a strong point vortex and a turbulence (traced once when the group is built, seeded, kept
                    on a hidden data object), squashed flat into a galaxy. Each strand is a slot launched along one of
                    the paths: its head runs out on a clock that surges on every hit and every beat, its tail follows,
                    and it carries the band and the hit of the moment it left (its length, light and width)
  MX PlasmaOrb      Ducky 3D's glass plasma orb as geometry (EEVEE's volumes are too soft for his crisp filaments):
                    tendrils from a white-hot electrode to the glass, each curling on his crossed noise, with wisps and
                    forks; every hit strikes them anew (new paths and ends from the count of hits, bright, settling),
                    a band each, the hats flicker them, the bass swells them, between hits they drift along the glass;
                    the clear glass and his machined collar (mx_part marks the parts for the Plasma Orb surface)
  MX CoreBloom      Ducky 3D's core bloom: his turbulence tangle wound into a cage by a vortex and a soft wall (traced
                    once, half the tubes turned 180 degrees so the cage stays centred) round a plasma core at the
                    origin, where the rig's point light sits; the core swells and blazes on the hit and churns on a
                    bass clock, each tube's root glows with its band, the cage lurches on the beat and opens in the drop
"""
import math
import random

import bpy
import numpy as np

from .groups import REACT_CHANNELS, SPEC_SOURCES, Ctx, _join, _menu_default, data_inputs
from .groups_art import _rand, _store_all
from .groups_v26 import _mirror_band, _stepped
from .nodes import NB, Iface, new_tree

V28C_VERSION = 2       # 2 (v28): Core Bloom's Show (the cage and the core as layers of their own)
TAU = 2 * math.pi


# ------------------------------------------------------------------------------------ shared: song clocks, hits
def _smooth(nb, C, name):
    """A channel between frames (the frames either side mixed by the fraction, as AUDIO_CTRL's linear keys)."""
    f0 = nb.math('FLOOR', C.frame)
    return nb.mixf(nb.sub(C.frame, f0), C.chan_at(name, f0), C.chan_at(name, nb.add(f0, 1.0)))


def _acc(nb, value):
    """The running sum of `value` (a field read on the channels' mesh: a point a frame), this frame included."""
    n = nb.node('GeometryNodeAccumulateField', props={'data_type': 'FLOAT', 'domain': 'POINT'}, inputs={'Value': value})
    return nb.out(n, 'Leading')


def _at(nb, C, field, frame):
    """A field of the channels' mesh (a running sum ...) at a song frame."""
    return nb.sample_index(C.chan, field, nb.float_to_int(nb.math('FLOOR', C.clamp_frame(frame))))


def _wn(nb, a, b, c, w):
    """Three random numbers 0..1 from (a, b, c, w): a White Noise 4D's Color."""
    n = nb.node('ShaderNodeTexWhiteNoise', props={'noise_dimensions': '4D'}, inputs={'Vector': nb.xyz(a, b, c), 'W': w})
    rgb = nb.node('FunctionNodeSeparateColor', {'Color': nb.out(n, 'Color')})
    return nb.out(rgb, 'Red'), nb.out(rgb, 'Green'), nb.out(rgb, 'Blue')


def _level(nb, g, C, src, band, frame=None):
    lv = C.spec_at(src, C.frame if frame is None else frame, band)
    return nb.math('POWER', nb.math('MAXIMUM', lv, 0.0), g.socket('Curve'))


def _keep(nb, geo, keep):
    sel = nb.out(nb.node('FunctionNodeBooleanMath', props={'operation': 'NOT'}, inputs={0: keep}))
    return nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT', 'mode': 'ALL'},
                   inputs={'Geometry': geo, 'Selection': sel}).outputs[0]


def _imul(nb, a, b):
    n = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY'})
    nb.set(n, 0, a)
    nb.set(n, 1, b)
    return n.outputs[0]


def _rot_z(nb, vec, angle):
    rot = nb.node('FunctionNodeAxisAngleToRotation', {'Axis': (0.0, 0.0, 1.0), 'Angle': angle})
    return nb.out(nb.node('FunctionNodeRotateVector', {'Vector': vec, 'Rotation': rot.outputs[0]}))


# ------------------------------------------------------------------------------------ traced paths (data objects)
def _paths_object(name, version, make):
    """A hidden data mesh of points in Mixxer's data collection (like the song's MX_DATA_* meshes and the Sim Lab's
    paths): made by make() -> (positions, {attribute: values}) the first time, and again after a newer version.
    Saved with the file, so playing and rendering run no Python."""
    from .. import bake
    o = bpy.data.objects.get(name)
    if o is not None and o.get('mx_paths_version') == version and o.type == 'MESH' and o.data is not None and \
            len(o.data.vertices):
        return o
    pts, attrs = make()
    pts = np.ascontiguousarray(pts, dtype=np.float32).reshape(-1, 3)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(pts))
    me.vertices.foreach_set('co', pts.ravel())
    for an, arr in attrs.items():
        a = me.attributes.new(an, 'FLOAT', 'POINT')
        a.data.foreach_set('value', np.ascontiguousarray(arr, dtype=np.float32).ravel())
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
    o['mx_paths_version'] = version
    return o


def _paths_node(nb, obj):
    n = nb.node('GeometryNodeObjectInfo', props={'transform_space': 'ORIGINAL'}, name='MX Paths')
    nb.set(n, 'Object', obj)
    return n.outputs['Geometry']


def repair():
    """The traced paths' data objects (made again if a file lost them) and every group of this module that reads
    them pointed at them; returns how many groups were re-pointed."""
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


def _resample(path, n):
    """A polyline (k x 3) -> n points evenly spaced along it."""
    seg = np.linalg.norm(np.diff(path, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    t = np.linspace(0.0, s[-1], n)
    return np.stack([np.interp(t, s, path[:, c]) for c in range(3)], 1)


# ------------------------------------------------------------------------------------ MX VortexStrands (Ducky 3D)
GALAXY = {'paths': 2000, 'steps': 64, 'dt': 0.05, 'v0': 1.0, 'vortex': 3.0, 'turb': 2.6, 'drag': 0.6, 'scale': 0.1,
          'seed': 3}
GALAXY_RES = 40                     # points a traced path keeps, evenly spaced along it
GALAXY_OBJ = 'MX_DATA_VortexPaths'
GALAXY_VERSION = 1
_TURB_OFS = ((0.0, 0.0, 0.0), (31.416, -17.32, 9.871), (-23.17, 41.93, -13.37))


def _galaxy_paths():
    """Ducky 3D's galaxy (his _n_trace_tree, jw2gQayadVM): 2000 particles leave a sphere of 1 along its normal at
    1 m/s and fly 64 steps of 0.05 s through a point vortex round Z (a tangential pull of 3 x the distance), a
    turbulence (signed Perlin noise of the position, 2.6 a component) and a drag of 0.6, integrated as his Repeat
    Zone does (velocity first, then position); scaled by his 0.1 (the group squashes Z). Each path is kept as
    GALAXY_RES points evenly spaced along it -> (positions, {'mx_a0': the azimuth it left at, 0..1})."""
    from mathutils import Vector, noise
    G = GALAXY
    rnd = random.Random(G['seed'])
    n = G['paths']
    d = np.array([[rnd.gauss(0.0, 1.0) for _ in range(3)] for _ in range(n)])
    d /= np.linalg.norm(d, axis=1)[:, None]
    p, v = d.copy(), d * G['v0']
    trace = [p.copy()]
    ofs = [Vector(o) for o in _TURB_OFS]
    for _ in range(G['steps']):
        r = np.linalg.norm(p, axis=1)
        az = np.stack([-p[:, 1], p[:, 0], np.zeros(n)], 1)
        az /= np.maximum(np.linalg.norm(az, axis=1), 1e-9)[:, None]
        tb = np.array([[noise.noise(Vector(q) + o, noise_basis='PERLIN_NEW') for o in ofs] for q in p])
        acc = az * (r * G['vortex'])[:, None] + tb * G['turb'] - v * G['drag']
        v = v + acc * G['dt']
        p = p + v * G['dt']
        trace.append(p.copy())
    P = np.stack(trace, 1) * G['scale']                      # (paths, steps + 1, 3)
    pts = np.concatenate([_resample(P[i], GALAXY_RES) for i in range(n)])
    a0 = np.repeat((np.arctan2(d[:, 1], d[:, 0]) / TAU) % 1.0, GALAXY_RES)
    return pts, {'mx_a0': a0}


def galaxy_object():
    return _paths_object(GALAXY_OBJ, GALAXY_VERSION, _galaxy_paths)


def build_vortex_strands():
    t = new_tree('MX VortexStrands')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum: each arm of the galaxy its band (by where its '
          'strands leave the core)')
    g.inp('React To', 'MENU', key='React', description='The hits that launch the bright waves and throw every head '
          'forward')
    g.panel('Galaxy')
    g.inp('Size', 'FLOAT', 1.0, 0.0, 50.0, subtype='DISTANCE', description='How big the galaxy is (1: Ducky 3D\'s, '
          'about 2 m across the middle)')
    g.inp('Flatten', 'FLOAT', 0.3, 0.0, 1.0, subtype='FACTOR', description='How flat it is squashed (Ducky 3D: 0.3)')
    g.inp('Bass Warp', 'FLOAT', 0.25, 0.0, 5.0, subtype='DISTANCE', key='Warp', description='How far the bass bends '
          'the disc up and down at its rim, like a warped galaxy')
    g.inp('Curve', 'FLOAT', 1.4, 0.25, 6.0, description='Shapes the levels: higher = only peaks reach far')
    g.panel('Strands')
    g.inp('Strands', 'INT', 2400, 10, 100000, description='Strands at once: each is launched along one of the 2000 '
          'traced paths, lives a while and is launched again along another')
    g.inp('Points', 'INT', 14, 2, 64, description='Points along each strand')
    g.inp('Life (s)', 'FLOAT', 1.6, 0.1, 20.0, key='Life', description='How long a strand lives (+-30 %): its head '
          'runs out, its tail follows in the second half of its life (Ducky 3D\'s draw-on)')
    g.inp('Spawn', 'FLOAT', 0.3, 0.0, 1.0, subtype='FACTOR', description='The share launched when it is quiet: the '
          'energy and the hits launch the rest')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.panel('Launch')
    g.inp('Draw', 'FLOAT', 0.3, 0.0, 10.0, description='Paths a head runs out each second at rest')
    g.inp('Kick Rush', 'FLOAT', 0.18, 0.0, 4.0, key='KickRush', description='How far every head jumps forward on a '
          'hit (paths, on the frame of the hit)')
    g.inp('Beat Rush', 'FLOAT', 0.08, 0.0, 4.0, key='BeatRush', description='How far every head surges on each beat '
          '(paths, an eased step)')
    g.inp('Drop Rush', 'FLOAT', 0.35, 0.0, 10.0, key='DropRush', description='Paths a head runs out each second more '
          'while the drop plays')
    g.inp('Launch', 'FLOAT', 0.45, 0.0, 1.0, subtype='FACTOR', description='How much of its path a strand launched on '
          'a hit shows at once')
    g.inp('Reach', 'FLOAT', 0.3, 0.0, 1.0, subtype='FACTOR', description='How far along its path a quiet strand gets')
    g.inp('Band Reach', 'FLOAT', 0.35, 0.0, 2.0, key='BandReach', description='How much further a loud band sends its '
          'strands')
    g.inp('Kick Reach', 'FLOAT', 0.45, 0.0, 2.0, key='KickReach', description='How much further a strand launched on '
          'a hit gets')
    g.inp('Drop Reach', 'FLOAT', 0.3, 0.0, 2.0, key='DropReach', description='How much further every strand gets in '
          'the drop')
    g.panel('Light')
    g.inp('Kick Flash', 'FLOAT', 3.0, 0.0, 20.0, key='Flash', description='How much brighter a strand launched on a '
          'hit is, settling as it flies')
    g.inp('Settle (s)', 'FLOAT', 0.3, 0.01, 10.0, key='Settle', description='How long the flash takes to settle')
    g.inp('Head Flash', 'FLOAT', 1.2, 0.0, 20.0, key='HeadFlash', description='How much the heads light up on a hit')
    g.inp('Drop Glow', 'FLOAT', 0.5, 0.0, 10.0, key='DropGlow', description='How much brighter the strands are in the '
          'drop')
    g.panel('Spin')
    g.inp('Spin (turns per bar)', 'FLOAT', 0.015, -4.0, 4.0, key='Spin', description='The slow turn under the music')
    g.inp('Beat Turn', 'FLOAT', 0.012, -1.0, 1.0, key='BeatTurn', description='Turns the galaxy surges on each beat '
          '(an eased step)')
    g.panel('Look')
    g.inp('Thickness', 'FLOAT', 0.0016, 0.0, 0.2, subtype='DISTANCE', description='How thick a strand is (a hit and '
          'a loud band thicken it)')
    g.inp('Tube Sides', 'INT', 3, 3, 8, key='Sides')
    g.inp('Material', 'MATERIAL')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    kick = C.chan_at_s(react, C.frame)
    bar = _smooth(nb, C, 'ch_bar')
    bass = _smooth(nb, C, 'ch_bass')
    fps = g.socket('FPS')
    seed = g.socket('Seed')
    tsec = nb.div(C.frame, fps)
    paths = _paths_node(nb, galaxy_object())
    NP, RES = float(GALAXY['paths']), float(GALAXY_RES)
    # the draw clock, in paths: seconds x Draw, the hits added up (jumping on the frame of each), an eased step on
    # every beat and the seconds of drop so far; every part only grows, so the heads never run backward
    hits = _acc(nb, nb.named_s(react))
    drops = _acc(nb, nb.div(nb.named('ch_drop'), fps))

    def clock(f):
        stp = _stepped(nb, C.chan_at('ch_beat', f), 3.0)
        a = nb.madd(nb.div(f, fps), g.socket('Draw'), nb.mul(_at(nb, C, hits, f), g.socket('KickRush')))
        return nb.add(a, nb.madd(stp, g.socket('BeatRush'), nb.mul(_at(nb, C, drops, f), g.socket('DropRush'))))
    now = clock(C.frame)
    spin = nb.mul(nb.madd(g.socket('Spin'), bar, nb.mul(g.socket('BeatTurn'),
                                                         _stepped(nb, C.chan_at('ch_beat', C.frame), 3.0))), TAU)
    nb.next_col()
    # ---- one point a strand (Iago's birth-frame trick, the Shock Corona's way): each slot lives Life (+-30 %), is
    # launched again every generation along another path and carries the music of its launch frame. Values are
    # stored in stages (a field is worked out again for every node that reads it)
    N = g.socket('Strands')
    i = nb.index()
    ii = nb.float_to_int(i)
    L = nb.mul(g.socket('Life'), _rand(nb, 0.7, 1.3, ii, nb.add(seed, 1.0)))
    u = nb.add(nb.div(tsec, L), _rand(nb, 0.0, 1.0, ii, nb.add(seed, 2.0)))
    heads = nb.node('GeometryNodePoints', {'Count': N, 'Radius': 0.01}).outputs[0]
    heads = nb.store(nb.store(heads, 'mx_gen', nb.math('FLOOR', u)), 'mx_age', nb.math('FRACT', u))
    heads = nb.store(heads, 'mx_L', L)
    gen, age, Ls = nb.named('mx_gen'), nb.named('mx_age'), nb.named('mx_L')
    w1, w2, _w3 = _wn(nb, i, gen, nb.mul(seed, 0.17), 0.5)
    base = nb.mul(nb.math('FLOOR', nb.mul(w1, NP - 0.001)), RES)
    heads = nb.store(heads, 'mx_base', base)
    heads = nb.store(heads, 'mx_fb', nb.sub(C.frame, nb.mul(nb.mul(age, Ls), fps)))
    heads = nb.store(heads, 'mx_gate', w2)
    nb.next_col()
    fb = nb.named('mx_fb')
    a0 = nb.sample_index(paths, nb.named('mx_a0'), nb.float_to_int(nb.named('mx_base')))
    band = _mirror_band(nb, g, nb.add(a0, 0.25))           # lows where the arm leaves toward the front
    heads = nb.store(heads, 'mx_kb', C.chan_at_s(react, fb))
    heads = nb.store(heads, 'mx_lvl', nb.math('MINIMUM', _level(nb, g, C, src, band, fb), 1.3))
    heads = nb.store(heads, 'mx_db', C.chan_at('ch_drop', fb))
    heads = nb.store(heads, 'mx_eb', C.chan_at('ch_energy', fb))
    heads = nb.store(heads, 'mx_prog', nb.sub(now, clock(fb)))
    nb.next_col()
    kb, lvl, db, eb = nb.named('mx_kb'), nb.named('mx_lvl'), nb.named('mx_db'), nb.named('mx_eb')
    sp = g.socket('Spawn')
    alive = nb.compare('LESS_THAN', nb.named('mx_gate'), nb.madd(nb.clamp(nb.madd(kb, 1.5, eb)), nb.sub(1.0, sp), sp))
    reach = nb.add(nb.madd(lvl, g.socket('BandReach'), g.socket('Reach')),
                   nb.madd(kb, g.socket('KickReach'), nb.mul(db, g.socket('DropReach'))))
    reach = nb.clamp(reach, 0.05, 1.0)
    # the head: launched part-way out on a hit, then running on the draw clock; the tail: Ducky's Trim Start, 0 -> the
    # reach over the second half of the life (eased)
    sh = nb.mul(reach, nb.clamp(nb.madd(kb, g.socket('Launch'), nb.named('mx_prog'))))
    tt = nb.clamp(nb.sub(nb.mul(age, 2.0), 1.0))
    st = nb.math('MINIMUM', nb.mul(reach, nb.mul(nb.mul(tt, tt), nb.madd(tt, -2.0, 3.0))), sh)
    heads = nb.store(nb.store(heads, 'mx_sh', sh), 'mx_st', st)
    settle = nb.math('EXPONENT', nb.div(nb.mul(nb.mul(age, Ls), -1.0), g.socket('Settle')))
    gl = nb.mul(nb.madd(lvl, 0.75, 0.25), nb.madd(db, g.socket('DropGlow'), 1.0))
    heads = nb.store(heads, 'mx_g', nb.mul(gl, nb.madd(nb.mul(kb, settle), g.socket('Flash'), 1.0)))
    heads = nb.store(heads, 'mx_v', nb.add(nb.madd(lvl, 0.3, 0.12), nb.mul(nb.mul(kb, settle), 0.8)))
    heads = nb.store(heads, 'mx_t', nb.mul(g.socket('Thickness'), nb.madd(kb, 0.6, nb.madd(lvl, 0.5, 0.6))))
    drawn = nb.compare('GREATER_THAN', nb.sub(sh, st), 0.002)
    heads = _keep(nb, heads, nb.out(nb.node('FunctionNodeBooleanMath', props={'operation': 'AND'},
                                            inputs={0: alive, 1: drawn})))
    nb.next_col()
    # ---- the strands: Points points from the tail to the head, read off the traced path (evenly spaced, so the head
    # runs at an even speed along it), squashed, bent by the bass and turned with the spin
    K = g.socket('Points')
    cnt = nb.out(nb.domain_size(heads, 'POINTCLOUD'), 'Point Count')
    si = nb.index()
    k = nb.math('FLOORED_MODULO', si, K)
    fi = nb.float_to_int(nb.math('FLOOR', nb.div(si, K)))

    def head(name):
        return nb.sample_index(heads, nb.named(name), fi)
    w = nb.div(k, nb.math('MAXIMUM', nb.sub(K, 1.0), 1.0))          # 0 the tail .. 1 the head
    sx = nb.mul(nb.mixf(w, head('mx_st'), head('mx_sh')), RES - 1.0)
    i0 = nb.math('FLOOR', sx)
    b0 = head('mx_base')
    p0 = nb.sample_index(paths, nb.position(), nb.float_to_int(nb.add(b0, i0)), data_type='FLOAT_VECTOR')
    p1 = nb.sample_index(paths, nb.position(), nb.float_to_int(nb.add(b0, nb.math('MINIMUM', nb.add(i0, 1.0),
                                                                                  RES - 1.0))),
                         data_type='FLOAT_VECTOR')
    px, py, pz = nb.sep(nb.mixv(nb.sub(sx, i0), p0, p1))
    S = g.socket('Size')
    rr = nb.mul(nb.math('SQRT', nb.madd(px, px, nb.mul(py, py))), 0.5)            # 1 near the rim
    warp = nb.mul(nb.mul(nb.mul(g.socket('Warp'), bass), nb.mul(rr, rr)),
                  nb.math('SINE', nb.add(nb.mul(nb.math('ARCTAN2', py, px), 2.0), nb.mul(bar, TAU * 0.25))))
    pos = nb.xyz(nb.mul(px, S), nb.mul(py, S), nb.madd(nb.mul(pz, S), g.socket('Flatten'), warp))
    pos = _rot_z(nb, pos, spin)
    pts = nb.node('GeometryNodePoints', {'Count': _imul(nb, cnt, K), 'Position': pos, 'Radius': 0.01})
    hf = nb.madd(nb.mul(nb.mul(w, w), nb.mul(w, w)), nb.mul(kick, g.socket('HeadFlash')), 1.0)
    geo = _store_all(nb, pts.outputs[0], head('mx_v'), head('mx_age'), w, head('mx_kb'))
    geo = nb.store(geo, 'mx_glow', nb.mul(nb.mul(head('mx_g'), nb.madd(nb.math('POWER', w, 1.5), 0.8, 0.2)), hf))
    geo = nb.store(geo, 'mx_th', nb.mul(head('mx_t'), nb.madd(w, 0.5, 0.5)))
    nb.next_col()
    p2c = nb.node('GeometryNodePointsToCurves', {'Points': geo, 'Curve Group ID': fi, 'Weight': k})
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': g.socket('Sides'), 'Radius': 1.0})
    c2m = nb.node('GeometryNodeCurveToMesh', {'Curve': p2c.outputs[0], 'Profile Curve': prof.outputs['Curve'],
                                               'Scale': nb.named('mx_th'), 'Fill Caps': False})
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': c2m.outputs[0], 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = V28C_VERSION
    return t


# ------------------------------------------------------------------------------------ MX PlasmaOrb (Ducky 3D)
# his machined collar (_t9t_stand: lip 0.47, outside 0.7, height 0.17 on an orb of 1), (r, z) from its base; the orb's
# centre is 1.054 above it, resting on the inner lip
COLLAR = ((0.42, 0.0), (0.42, 0.135), (0.432, 0.15), (0.47, 0.17), (0.482, 0.172), (0.54, 0.172), (0.552, 0.17),
          (0.665, 0.158), (0.688, 0.14), (0.7, 0.12), (0.7, 0.02), (0.696, 0.006), (0.684, 0.0))
COLLAR_Z = 1.054


def _onsets(nb, C, name_socket, thr):
    """1 on the frame a channel rises through thr (a field on the channels' mesh)."""
    prev = nb.sample_index(C.chan, nb.named_s(name_socket), nb.float_to_int(nb.sub(nb.index(), 1.0)))
    return nb.mul(nb.compare('GREATER_EQUAL', nb.named_s(name_socket), thr), nb.compare('LESS_THAN', prev, thr))


def _since(nb, C, counts, bits=6):
    """Frames since `counts` (a running count on the channels' mesh) last went up, up to 2^bits - 1 (found by
    halving: how far back it still has today's count); 0 on the frame it went up."""
    f0 = nb.math('FLOOR', C.frame)
    now = _at(nb, C, counts, f0)
    run = 0.0
    for b in reversed(range(bits)):
        cand = nb.add(run, float(2 ** b))
        same = nb.compare('GREATER_EQUAL', _at(nb, C, counts, nb.sub(f0, cand)), nb.sub(now, 0.5))
        run = nb.switch('FLOAT', same, run, cand)
    return run


def _lathe(nb, prof, segs, R, z0):
    """A surface of revolution round Z: profile points (r, z) x R, raised by z0, in `segs` segments (a grid bent
    round, its seam welded)."""
    n = len(prof)
    grid = nb.node('GeometryNodeMeshGrid', {'Size X': float(n - 1), 'Size Y': float(segs), 'Vertices X': n,
                                            'Vertices Y': segs + 1}).outputs['Mesh']
    px, py, _pz = nb.sep(nb.position())
    ix = nb.float_to_int(nb.add(px, (n - 1) / 2.0), 'ROUND')
    r = nb.mul(nb.index_switch(ix, [p[0] for p in prof]), R)
    z = nb.madd(nb.index_switch(ix, [p[1] for p in prof]), R, z0)
    a = nb.mul(nb.add(py, segs / 2.0), TAU / segs)
    pos = nb.xyz(nb.mul(r, nb.math('COSINE', a)), nb.mul(r, nb.math('SINE', a)), z)
    geo = nb.node('GeometryNodeSetPosition', {'Geometry': grid, 'Position': pos}).outputs[0]
    geo = nb.node('GeometryNodeMergeByDistance', {'Geometry': geo, 'Distance': 0.0001}).outputs[0]
    return nb.node('GeometryNodeSetShadeSmooth', {'Geometry': geo, 'Shade Smooth': True}).outputs[0]


def _part(nb, geo, part, glow, val=0.5):
    geo = _store_all(nb, geo, val, 0.0, 0.5, 0.0)
    return nb.store(nb.store(geo, 'mx_part', part), 'mx_glow', glow)


def build_plasma_orb():
    t = new_tree('MX PlasmaOrb')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum: each tendril its band, the lows first')
    g.inp('React To', 'MENU', key='React', description='The hits that strike the tendrils anew')
    g.panel('Orb')
    g.inp('Radius', 'FLOAT', 1.0, 0.0, 20.0, subtype='DISTANCE', description='The glass (Ducky 3D: 1); the collar\'s '
          'base is 1.054 x this below the centre')
    g.inp('Collar', 'BOOL', True, description='The machined collar the orb rests in, with its glowing line')
    g.inp('Show', 'MENU', key='Show', description='The whole orb, only the plasma (the tendrils, the electrode and '
          'the collar) or only the glass: the Look draws the glass as a layer of its own, so it can be blended')
    g.inp('Curve', 'FLOAT', 1.5, 0.25, 6.0, description='Shapes the levels: higher = only peaks light up')
    g.panel('Tendrils')
    g.inp('Tendrils', 'INT', 12, 1, 64, description='Tendrils from the electrode to the glass, a band each')
    g.inp('Points', 'INT', 36, 4, 256, description='Points along each tendril')
    g.inp('Wisps', 'INT', 2, 0, 6, description='Thin wisps curling round each tendril')
    g.inp('Forks', 'INT', 2, 0, 6, description='Branches each tendril splits into where it meets the glass')
    g.inp('Spread', 'FLOAT', 0.9, 0.0, 3.0, description='How far a tendril bends away from where it leaves the '
          'electrode')
    g.inp('Curl', 'FLOAT', 0.28, 0.0, 2.0, description='How much the tendrils curl (Ducky 3D\'s crossed noise bands)')
    g.inp('Drift', 'FLOAT', 0.03, 0.0, 2.0, description='Turns a second the tendrils drift along the glass between '
          'the hits (a fingertip on a plasma ball)')
    g.inp('Bass Wobble', 'FLOAT', 0.1, 0.0, 2.0, key='Wobble', description='How far the bass swells the tendrils '
          'sideways')
    g.inp('Calm', 'FLOAT', 0.45, 0.0, 1.0, subtype='FACTOR', description='The share of tendrils lit when it is quiet '
          '(the energy, the drop and each strike light the rest)')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.panel('Strike')
    g.inp('Threshold', 'FLOAT', 0.3, 0.0, 1.0, subtype='FACTOR', description='How loud a hit must be to strike the '
          'tendrils anew')
    g.inp('Strike Glow', 'FLOAT', 2.5, 0.0, 20.0, key='Strike', description='How bright a strike is')
    g.inp('Settle (s)', 'FLOAT', 0.3, 0.01, 4.0, key='Settle', description='How long a strike takes to settle')
    g.inp('Hats Flicker', 'FLOAT', 0.6, 0.0, 4.0, key='Flicker', description='How much the hats make the tendrils '
          'flicker')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow', description='How much brighter and thicker the '
          'tendrils are in the drop')
    g.panel('Core')
    g.inp('Electrode', 'FLOAT', 0.075, 0.0, 1.0, subtype='DISTANCE', description='The white-hot electrode (Ducky 3D: '
          '0.075 on an orb of 1)')
    g.inp('Kick Flare', 'FLOAT', 0.6, 0.0, 5.0, key='Flare', description='How much a hit swells the electrode')
    g.inp('Core Glow', 'FLOAT', 4.0, 0.0, 50.0, key='CoreGlow')
    g.panel('Look')
    g.inp('Thickness', 'FLOAT', 0.006, 0.0, 0.2, subtype='DISTANCE', description='The tendrils (a loud band, a strike '
          'and the drop thicken them)')
    g.inp('Wisp Thickness', 'FLOAT', 0.0022, 0.0, 0.2, subtype='DISTANCE', key='WispTh')
    g.inp('Tube Sides', 'INT', 4, 3, 12, key='Sides')
    g.inp('Material', 'MATERIAL', description='The tendrils, the glass (mx_part 1), the electrode (2), the collar (3) '
          'and its line (4): the Plasma Orb surface')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    kick = C.chan_at_s(react, C.frame)
    hats = C.chan_at('ch_hats', C.frame)
    bass = _smooth(nb, C, 'ch_bass')
    beat = _smooth(nb, C, 'ch_beat')
    drop = _smooth(nb, C, 'ch_drop')
    lift = nb.math('MAXIMUM', drop, C.chan_at('ch_energy', C.frame))
    fps = g.socket('FPS')
    seed = g.socket('Seed')
    tsec = nb.div(C.frame, fps)
    R = g.socket('Radius')
    # each strike: the hits that rise through the threshold, counted (a new count on the frame of the hit), and how
    # long ago the last one was: the tendrils' seed and their flash settling
    strikes = _acc(nb, _onsets(nb, C, react, g.socket('Threshold')))
    gen = _at(nb, C, strikes, C.frame)
    flash = nb.math('EXPONENT', nb.div(nb.mul(_since(nb, C, strikes), -1.0),
                                       nb.mul(nb.math('MAXIMUM', g.socket('Settle'), 0.01), fps)))
    flash = nb.mul(flash, nb.compare('GREATER_THAN', gen, 0.5))
    rel = nb.mul(g.socket('Electrode'), nb.madd(kick, g.socket('Flare'), 1.0))
    nb.next_col()
    # ---- every curve of every tendril in one point cloud: tendril j, curve c (0 the tendril, then its wisps, then
    # its forks), point k; a curve runs from s0 (0, or where a fork leaves) to the glass
    M, K = g.socket('Tendrils'), g.socket('Points')
    W, F = g.socket('Wisps'), g.socket('Forks')
    cpt = nb.add(nb.add(W, F), 1.0)
    idx = nb.index()
    k = nb.math('FLOORED_MODULO', idx, K)
    cid = nb.math('FLOOR', nb.div(idx, K))
    j = nb.math('FLOOR', nb.div(cid, cpt))
    c = nb.math('FLOORED_MODULO', cid, cpt)
    wisp = nb.mul(nb.compare('GREATER_THAN', c, 0.5), nb.compare('LESS_THAN', c, nb.add(W, 0.5)))
    fork = nb.compare('GREATER_THAN', c, nb.add(W, 0.5))
    s0 = nb.mul(fork, nb.madd(_rand(nb, 0.0, 1.0, nb.float_to_int(cid), nb.add(seed, 3.0)), 0.15, 0.62))
    s = nb.mixf(nb.div(k, nb.math('MAXIMUM', nb.sub(K, 1.0), 1.0)), s0, 1.0)
    # where it leaves the electrode and where it meets the glass: new on each strike, drifting slowly between them
    # about an axis of its own
    a1, a2, a3 = _wn(nb, j, gen, nb.mul(seed, 0.17), 0.5)
    b1, b2, b3 = _wn(nb, j, gen, nb.mul(seed, 0.17), 1.5)
    e1, e2, e3 = _wn(nb, j, gen, nb.mul(seed, 0.17), 2.5)
    d = nb.vmath('NORMALIZE', nb.vmath('SUBTRACT', nb.xyz(a1, a2, a3), (0.5, 0.5, 0.5)))
    e = nb.vmath('NORMALIZE', nb.vmath('ADD', d, nb.vmath('SCALE', nb.vmath('SUBTRACT', nb.xyz(b1, b2, b3),
                                                                              (0.5, 0.5, 0.5)),
                                                           scale=nb.mul(g.socket('Spread'), 2.0))))
    axis = nb.vmath('NORMALIZE', nb.vmath('SUBTRACT', nb.xyz(e1, e2, e3), (0.5, 0.5, 0.5)))
    turn = nb.node('FunctionNodeAxisAngleToRotation', {'Axis': axis, 'Angle': nb.mul(nb.mul(
        nb.mul(tsec, g.socket('Drift')), nb.madd(e1, 0.8, 0.6)), TAU)}).outputs[0]
    f1, f2, f3 = _wn(nb, cid, gen, nb.mul(seed, 0.29), 3.5)
    ef = nb.vmath('SCALE', nb.vmath('SUBTRACT', nb.xyz(f1, f2, f3), (0.5, 0.5, 0.5)), scale=0.55)
    nb.next_col()
    # the path: the direction eases from d to e (plus a fork's own end), curling sideways by a 4D noise (zero at both
    # ends), on a sphere growing from the electrode to the inside of the glass
    es = nb.mul(nb.mul(s, s), nb.madd(s, -2.0, 3.0))
    dirn = nb.vmath('ADD', nb.vmath('SCALE', d, scale=nb.sub(1.0, es)), nb.vmath('SCALE', e, scale=es))
    wf = nb.clamp(nb.div(nb.sub(s, s0), nb.math('MAXIMUM', nb.sub(1.0, s0), 0.01)))
    dirn = nb.vmath('ADD', dirn, nb.vmath('SCALE', ef, scale=nb.mul(fork, nb.mul(wf, wf))))
    env = nb.math('POWER', nb.math('SINE', nb.mul(s, math.pi)), 0.7)
    # (a wisp curls its own way, a fork as its tendril)
    q = nb.vmath('ADD', nb.vmath('SCALE', dirn, scale=1.7),
                 nb.xyz(nb.mul(j, 7.31), nb.mul(nb.mul(c, wisp), 3.17), nb.mul(gen, 1.93)))
    nz = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '4D'},
                 inputs={'Vector': q, 'W': nb.madd(tsec, 0.12, nb.mul(seed, 0.37)), 'Scale': 1.3, 'Detail': 2.0,
                         'Roughness': 0.55})
    curl = nb.vmath('SCALE', nb.vmath('SUBTRACT', nb.out(nz, 'Color'), (0.5, 0.5, 0.5)),
                    scale=nb.mul(nb.mul(g.socket('Curl'), 2.0), nb.mul(env, nb.madd(wisp, 1.2, 1.0))))
    # the bass: a swell running out along every tendril, sideways
    side = nb.vmath('NORMALIZE', nb.vmath('CROSS_PRODUCT', d, axis))
    wob = nb.mul(nb.mul(g.socket('Wobble'), bass),
                 nb.mul(nb.math('SINE', nb.mul(nb.sub(nb.mul(s, 1.3), nb.mul(beat, 0.5)), TAU)), env))
    dirn = nb.vmath('ADD', nb.vmath('ADD', dirn, curl), nb.vmath('SCALE', side, scale=wob))
    dirn = nb.node('FunctionNodeRotateVector', {'Vector': nb.vmath('NORMALIZE', dirn), 'Rotation': turn}).outputs[0]
    rad = nb.mixf(s, nb.mul(rel, 1.1), nb.mul(R, 0.975))
    pos = nb.vmath('SCALE', dirn, scale=rad)
    nb.next_col()
    # ---- its light: its band (the lows first), the strike settling, the hats' flicker on 2s, the drop; bright at the
    # electrode and where it meets the glass (Ducky 3D's gain along the radius); the quiet lights only a share
    band = nb.mul(nb.div(nb.add(j, 0.5), nb.math('MAXIMUM', M, 1.0)), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.85))
    lvl = nb.math('MINIMUM', _level(nb, g, C, src, band), 1.2)
    fl = nb.madd(nb.mul(nb.mul(hats, g.socket('Flicker')), nb.sub(nb.mul(
        _wn(nb, j, nb.math('FLOOR', nb.mul(C.frame, 0.5)), 4.4, 0.7)[0], 2.0), 1.0)), 1.0, 1.0)
    share = nb.math('MAXIMUM', nb.madd(lift, nb.sub(1.0, g.socket('Calm')), g.socket('Calm')), flash)
    lit = nb.map_range(nb.sub(share, _wn(nb, j, gen, 9.1, 0.3)[1]), -0.08, 0.08, 0.0, 1.0)
    gain = nb.add(nb.madd(nb.sub(1.0, nb.map_range(s, 0.04, 0.3, 0.0, 1.0)), 0.8, 0.45),
                  nb.mul(nb.map_range(s, 0.86, 1.0, 0.0, 1.0), 0.9))
    gl = nb.mul(nb.mul(nb.madd(lvl, 1.1, 0.3), nb.madd(flash, g.socket('Strike'), 1.0)),
                nb.mul(nb.clamp(fl, 0.15, 3.0), nb.madd(drop, g.socket('DropGlow'), 0.7)))
    gl = nb.mul(nb.mul(gl, gain), nb.mul(lit, nb.switch('FLOAT', nb.compare('GREATER_THAN', wisp, 0.5), 1.0, 0.3)))
    th = nb.mul(nb.mul(nb.switch('FLOAT', nb.compare('GREATER_THAN', wisp, 0.5), g.socket('Thickness'),
                                 g.socket('WispTh')), nb.madd(lvl, 0.7, 0.6)),
                nb.mul(nb.madd(flash, 0.5, 1.0), nb.madd(drop, nb.mul(g.socket('DropGlow'), 0.4), 1.0)))
    th = nb.mul(th, nb.madd(s, -0.45, 1.15))
    pts = nb.node('GeometryNodePoints', {'Count': _imul(nb, nb.float_to_int(nb.mul(nb.mul(M, cpt), 1.0)), K),
                                         'Position': pos, 'Radius': 0.01})
    geo = _store_all(nb, pts.outputs[0], nb.madd(lvl, 0.6, nb.mul(flash, 0.4)), 0.0, s, kick)
    geo = nb.store(nb.store(geo, 'mx_glow', gl), 'mx_th', th)
    geo = nb.store(nb.store(geo, 'mx_alt', wisp), 'mx_part', 0.0)
    geo = _keep(nb, geo, nb.compare('GREATER_THAN', lit, 0.001))
    p2c = nb.node('GeometryNodePointsToCurves', {'Points': geo, 'Curve Group ID': nb.float_to_int(cid), 'Weight': k})
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': g.socket('Sides'), 'Radius': 1.0})
    tend = nb.node('GeometryNodeCurveToMesh', {'Curve': p2c.outputs[0], 'Profile Curve': prof.outputs['Curve'],
                                                'Scale': nb.named('mx_th'), 'Fill Caps': True}).outputs[0]
    nb.next_col()
    # ---- the glass, the electrode, the collar and its line
    glass = nb.node('GeometryNodeMeshUVSphere', {'Segments': 64, 'Rings': 32, 'Radius': R}).outputs['Mesh']
    glass = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': glass, 'Shade Smooth': True}).outputs[0]
    glass = _part(nb, glass, 1.0, nb.madd(kick, 0.3, 1.0))
    ico = nb.node('GeometryNodeMeshIcoSphere', {'Radius': rel, 'Subdivisions': 3}).outputs['Mesh']
    ico = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': ico, 'Shade Smooth': True}).outputs[0]
    core = _part(nb, ico, 2.0, nb.mul(g.socket('CoreGlow'), nb.add(nb.madd(kick, 1.5, 1.0), nb.mul(flash, 0.8))),
                 val=1.2)
    z0 = nb.mul(R, -COLLAR_Z)
    collar = _part(nb, _lathe(nb, COLLAR, 128, R, z0), 3.0, 0.0)
    ring = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 160, 'Radius': nb.mul(R, 0.505)}).outputs[0]
    ring = nb.node('GeometryNodeTransform', {'Geometry': ring, 'Translation': nb.xyz(0.0, 0.0, nb.madd(R, 0.176,
                                                                                                    z0))}).outputs[0]
    lprof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 6, 'Radius': nb.mul(R, 0.0055)})
    line = nb.node('GeometryNodeCurveToMesh', {'Curve': ring, 'Profile Curve': lprof.outputs['Curve']}).outputs[0]
    line = _part(nb, line, 4.0, nb.madd(kick, 0.6, nb.madd(lift, 0.5, 0.6)))
    stand = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'},
                    inputs={'Switch': g.socket('Collar'), 'True': _join(nb, collar, line)}).outputs[0]
    plasma = _join(nb, tend, core, stand)
    body = nb.menu_switch(g.socket('Show'), [('All', _join(nb, plasma, glass)), ('Plasma', plasma), ('Glass', glass)],
                          data_type='GEOMETRY')
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': body, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'Show', 'All')
    t['mx_version'] = V28C_VERSION
    return t


# ------------------------------------------------------------------------------------ MX CoreBloom (Ducky 3D)
TANGLE = {'count': 120, 'seed': 12, 'turbulence': 13.0, 'turbulence2': 6.0, 'size2': 2.0, 'vortex': 2.5, 'flow': 1.5,
          'shell': 1.7, 'stiff': 25.0, 'steps': 50, 'dt': 0.04, 'sub': 2, 'size': 1.25}
TANGLE_KEEP = 2                     # every second traced point (the Catmull-Rom sweep passes through them)
TANGLE_OBJ = 'MX_DATA_CoreBloomPaths'
TANGLE_VERSION = 1
_UP = (0.0, 0.0, 1.0)
_OFF2 = (7.31, -2.17, 4.43)
CAGE_TILT = (math.radians(10.0), 0.0, math.radians(-12.0))


def _tangle_paths():
    """Ducky 3D's core bloom cage (his _t9u_tangle + _v9u_core_bloom, Q4nWer8eP6Y): 120 particles leave a sphere of
    1 along its normal at 1 m/s (gravity off) and fly 50 frames of 0.04 s (2 sub-steps) through a Turbulence of 13
    (three octaves of Perlin, size 1, raised 1 m), a wider Turbulence of 6 (size 2), a Vortex round Z of 2.5 with
    Flow 1.5 (Blender's: -s^2 r + (1 + flow)(s Z x p - v): the paths settle onto circles) and a soft wall at 1.7
    (pulled back 25 x past it); rescaled so the bulk is 1.25 m across the middle, the emitter (the core) at the
    origin; half the tubes traced and half their copies turned 180 degrees about Z, so the cage stays centred as it
    turns -> (positions, {'mx_s': 0..1 along, 'mx_r': a random a tube, 'mx_g': its gauge 0.8..1.3})."""
    from mathutils import Vector, noise
    T = TANGLE
    rnd = random.Random(T['seed'])
    up, off2 = Vector(_UP), Vector(_OFF2)
    ofs = [Vector(o) for o in _TURB_OFS]

    def turb(p, strength, size, offset=None):
        q = (p + offset if offset is not None else p) / size
        return Vector([noise.turbulence(q + o, 3, False, noise_basis='PERLIN_NEW') for o in ofs]) * strength

    def acc(p, v):
        a = turb(p + up, T['turbulence'], 1.0) + turb(p, T['turbulence2'], T['size2'], off2)
        rot = up.cross(p) * T['vortex']
        rperp = p - up * p.dot(up)
        a += rperp * -(T['vortex'] ** 2) + (rot - v) * (1.0 + T['flow'])
        r = p.length
        if r > T['shell']:
            a += p * (-(r - T['shell']) * T['stiff'] / r)
        return a
    h = T['dt'] / T['sub']
    paths = []
    for _ in range(T['count']):
        d = Vector([rnd.gauss(0.0, 1.0) for _ in range(3)]).normalized()
        p, v = d.copy(), d.copy()
        pts = [p.copy()]
        for _ in range(T['steps']):
            for _ in range(T['sub']):
                v = v + acc(p, v) * h
                p = p + v * h
            pts.append(p.copy())
        paths.append(np.array([tuple(x) for x in pts]))
    every = np.concatenate([pp[::3] for pp in paths])
    c = np.median(every, axis=0)
    k = T['size'] / max(float(np.quantile(np.linalg.norm(every - c, axis=1), 0.7)), 1e-6)
    paths = [pp[::TANGLE_KEEP] * k for pp in paths]                     # (scaled about the emitter: the core)
    paths = paths + [pp * np.array([-1.0, -1.0, 1.0]) for pp in paths]
    pts, S, Rr, G = [], [], [], []
    for pp in paths:
        seg = np.linalg.norm(np.diff(pp, axis=0), axis=1)
        s = np.concatenate([[0.0], np.cumsum(seg)])
        pts.append(pp)
        S.append(s / max(s[-1], 1e-9))
        Rr.append(np.full(len(pp), rnd.random()))
        G.append(np.full(len(pp), rnd.uniform(0.8, 1.3)))
    return np.concatenate(pts), {'mx_s': np.concatenate(S), 'mx_r': np.concatenate(Rr), 'mx_g': np.concatenate(G)}


def tangle_object():
    return _paths_object(TANGLE_OBJ, TANGLE_VERSION, _tangle_paths)


def build_core_bloom():
    t = new_tree('MX CoreBloom')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum: each tube\'s root glows with its band')
    g.inp('React To', 'MENU', key='React', description='The hits that swell the core and make it blaze')
    g.panel('Cage')
    g.inp('Size', 'FLOAT', 1.0, 0.0, 20.0, description='How big the cage is (1: Ducky 3D\'s, 2.5 m across the middle)')
    g.inp('Tube Radius', 'FLOAT', 0.022, 0.0, 1.0, subtype='DISTANCE', key='TubeR', description='The tubes (x a '
          'gauge of their own, 0.8 to 1.3)')
    g.inp('Smooth', 'INT', 3, 1, 12, description='Points the sweep adds between the traced ones')
    g.inp('Tube Sides', 'INT', 6, 3, 16, key='Sides')
    g.inp('Show', 'MENU', key='Show', description='The whole bloom, only the cage of tubes or only the core: the Look '
          'puts the core on a layer of its own that casts no shadow, so the light inside it gets out while every '
          'tube still cuts its ray (far cheaper to render than a see-through core in the shadows)')
    g.panel('Turn')
    g.inp('Turn (turns per bar)', 'FLOAT', 0.0625, -4.0, 4.0, key='Turn', description='The slow turn about its tilted '
          'axis (Ducky 3D: one whole turn a loop)')
    g.inp('Beat Lurch', 'FLOAT', 0.03, -1.0, 1.0, key='Lurch', description='Turns the cage lurches on each beat (an '
          'eased step)')
    g.inp('Drop Open', 'FLOAT', 0.12, 0.0, 2.0, key='Open', description='How far the drop pushes the tubes outward '
          '(the roots stay at the core)')
    g.inp('Kick Push', 'FLOAT', 0.03, 0.0, 1.0, key='Push', description='How far a hit pushes them')
    g.panel('Core')
    g.inp('Core Size', 'FLOAT', 0.32, 0.0, 5.0, subtype='DISTANCE', key='CoreR', description='The plasma core')
    g.inp('Kick Swell', 'FLOAT', 0.3, 0.0, 4.0, key='Swell', description='How much a hit swells the core')
    g.inp('Kick Blaze', 'FLOAT', 2.5, 0.0, 20.0, key='Blaze', description='How much brighter the core blazes on a hit')
    g.inp('Core Glow', 'FLOAT', 6.0, 0.0, 50.0, key='CoreGlow', description='Its light (Ducky 3D: 6)')
    g.inp('Churn', 'FLOAT', 0.15, 0.0, 10.0, description='How fast the plasma churns at rest')
    g.inp('Bass Churn', 'FLOAT', 0.9, 0.0, 20.0, key='BassChurn', description='How much faster it churns on the bass '
          '(added up as the song plays: it never runs backward)')
    g.panel('Roots')
    g.inp('Root Glow', 'FLOAT', 3.0, 0.0, 50.0, key='RootGlow', description='How bright a tube\'s root glows at full '
          'band (Ducky 3D: 3)')
    g.inp('Root Length', 'FLOAT', 0.12, 0.0, 1.0, subtype='FACTOR', key='RootLen', description='How far up the tube '
          'the glow reaches (Ducky 3D: 0.12)')
    g.inp('Curve', 'FLOAT', 1.6, 0.25, 6.0, description='Shapes the levels: higher = only peaks glow')
    g.inp('Material', 'MATERIAL', description='The tubes (dark metal, the roots glowing) and the core (mx_part 2): the '
          'Core Bloom surface')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    kick = C.chan_at_s(react, C.frame)
    bar = _smooth(nb, C, 'ch_bar')
    fps = g.socket('FPS')
    paths = _paths_node(nb, tangle_object())
    # the drop eased in and out over about half a second (the mean of the last 12 frames)
    dsum = None
    for q in range(6):
        v = C.chan_at('ch_drop', nb.sub(C.frame, float(2 * q)))
        dsum = v if dsum is None else nb.add(dsum, v)
    drop = nb.mul(dsum, 1.0 / 6.0)
    turn = nb.mul(nb.madd(g.socket('Turn'), bar, nb.mul(g.socket('Lurch'), _stepped(nb, C.chan_at('ch_beat', C.frame),
                                                                                     3.0))), TAU)
    tilt = nb.node('FunctionNodeEulerToRotation', {'Euler': CAGE_TILT}).outputs[0]
    nb.next_col()
    # ---- the tubes: the traced paths turned about the cage's axis, pushed out by the drop and the hit (the roots
    # anchored at the core), tilted; Catmull-Rom through the points and swept round
    S = nb.named('mx_s')
    tid = nb.math('FLOOR', nb.div(nb.index(), float(TANGLE['steps'] // TANGLE_KEEP + 1)))
    band = nb.mul(nb.named('mx_r'), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.85))
    lvl = nb.math('MINIMUM', _level(nb, g, C, src, band), 1.2)
    push = nb.add(nb.mul(drop, g.socket('Open')), nb.mul(kick, g.socket('Push')))
    p = nb.vmath('SCALE', nb.position(), scale=nb.mul(g.socket('Size'), nb.madd(push, S, 1.0)))
    p = _rot_z(nb, p, turn)
    p = nb.node('FunctionNodeRotateVector', {'Vector': p, 'Rotation': tilt}).outputs[0]
    geo = nb.node('GeometryNodeMeshToPoints', props={'mode': 'VERTICES'}, inputs={'Mesh': paths}).outputs[0]
    geo = nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Position': p}).outputs[0]
    lift = nb.madd(drop, 0.6, nb.madd(C.chan_at('ch_energy', C.frame), 0.3, 0.4))
    geo = _store_all(nb, geo, lvl, 0.0, S, kick)
    geo = nb.store(geo, 'mx_lv', nb.mul(g.socket('RootGlow'), nb.mul(lvl, lift)))
    geo = nb.store(nb.store(geo, 'mx_part', 0.0), 'mx_th', nb.mul(g.socket('TubeR'), nb.mul(nb.named('mx_g'),
                                                                                          g.socket('Size'))))
    p2c = nb.node('GeometryNodePointsToCurves', {'Points': geo, 'Curve Group ID': nb.float_to_int(tid),
                                                 'Weight': nb.index()})
    cr = nb.node('GeometryNodeCurveSplineType', props={'spline_type': 'CATMULL_ROM'},
                 inputs={'Curve': p2c.outputs[0]}).outputs[0]
    cr = nb.node('GeometryNodeSetSplineResolution', {'Geometry': cr, 'Resolution': g.socket('Smooth')}).outputs[0]
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': g.socket('Sides'), 'Radius': 1.0})
    tubes = nb.node('GeometryNodeCurveToMesh', {'Curve': cr, 'Profile Curve': prof.outputs['Curve'],
                                                 'Scale': nb.named('mx_th'), 'Fill Caps': True}).outputs[0]
    tubes = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': tubes, 'Shade Smooth': True}).outputs[0]
    # the roots' glow, worked out on the swept tubes (the sweep's curve would overshoot a falloff this short)
    root = nb.sub(1.0, nb.map_range(nb.named('mx_s'), 0.0, nb.math('MAXIMUM', g.socket('RootLen'), 0.001), 0.0, 1.0,
                                    interp='SMOOTHSTEP'))
    tubes = nb.store(tubes, 'mx_glow', nb.mul(root, nb.math('MAXIMUM', nb.named('mx_lv'), 0.0)))
    tubes = nb.node('GeometryNodeRemoveAttribute', {'Geometry': tubes, 'Name': 'mx_lv'}).outputs[0]
    nb.next_col()
    # ---- the core at the origin (where the rig's point light sits): swelling and blazing on the hit, its plasma
    # churning on a clock of its own that surges with the bass (mx_w: the surface's noise W; mx_q: where on the core)
    churn = _acc(nb, nb.div(nb.named('ch_bass'), fps))
    w = nb.madd(nb.div(C.frame, fps), g.socket('Churn'), nb.mul(_at(nb, C, churn, C.frame), g.socket('BassChurn')))
    cr_ = nb.mul(nb.mul(g.socket('CoreR'), g.socket('Size')), nb.madd(kick, g.socket('Swell'), 1.0))
    ico = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': 4}).outputs['Mesh']
    ico = nb.store(ico, 'mx_q', nb.position(), data_type='FLOAT_VECTOR')
    ico = nb.node('GeometryNodeTransform', {'Geometry': ico, 'Scale': nb.xyz(cr_, cr_, cr_)}).outputs[0]
    ico = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': ico, 'Shade Smooth': True}).outputs[0]
    core = _store_all(nb, ico, nb.madd(kick, 0.4, 0.8), 0.0, 0.5, kick)
    cg = nb.mul(nb.mul(g.socket('CoreGlow'), nb.madd(kick, g.socket('Blaze'), 1.0)), nb.madd(drop, 0.4, 0.8))
    core = nb.store(nb.store(nb.store(core, 'mx_glow', cg), 'mx_part', 2.0), 'mx_w', w)
    show = nb.menu_switch(g.socket('Show'), [('All', _join(nb, tubes, core)), ('Cage', tubes), ('Core', core)],
                          data_type='GEOMETRY')
    body = nb.node('GeometryNodeSetMaterial', {'Geometry': show, 'Material': g.socket('Material')})
    nb.link(body.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'Show', 'All')
    t['mx_version'] = V28C_VERSION
    return t


PATHS = {'MX VortexStrands': galaxy_object, 'MX CoreBloom': tangle_object}
BUILDERS = {'MX VortexStrands': build_vortex_strands, 'MX PlasmaOrb': build_plasma_orb,
            'MX CoreBloom': build_core_bloom}
for _b in BUILDERS.values():
    _b.version = V28C_VERSION
