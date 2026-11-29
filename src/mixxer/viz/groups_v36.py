"""v36 visualizers (geometry nodes), the music read like groups.py's (MX_DATA_*: plays, scrubs and renders exactly,
nothing running at render time) - Cinematic Cookie's shots, one Look each (round 9: "make each of these screenshots
into its own audio reactive preset from cinematic cookie"), and the round-9 variants:

  MX MemorySmear  his FRAGMENTS memory (3:49): a photo pushed out along its depth, filmed from just above the point it
                  is projected from, so every pulled pixel hangs down as a streak; the bass lifts the camera (the
                  streaks grow), the kick pulls the curtains further, the snare dissolves a share into drifting points
  MX MemorySea    his FRAGMENTS aerial (6:31): a sea of open-top rooms round dark holes, each lit from inside by a warm
                  or white lamp; each room its band, every hit a ring of lamps spreading out from the middle
  MX MemoryScatter his abstraction of memories: low-poly furniture floating on the walls of a long corridor, flown down,
                  a checker of them pushed out on the beat, each glowing faintly with its band (his Light Rays shot is
                  the same scatter in a cold shaft with rays)
  MX LightBurst   his THOUGHT EXPERIENCE burst (0:22): a blinding light inside rolling grey-blue smoke over a black
                  mirror floor, dust as bokeh; the burst swelling on the kick and in the drop, the smoke rolling with
                  the bass and tearing open on the snare
  MX LineWorld    his DISCONNECTED HEAD line world (5:41): a sci-fi corridor reduced to white lines, twisted round its
                  axis and seen through a fisheye; every hit a ring of lines racing down it, the twist breathing with
                  the bass, the view rolling on the beat
  MX PointScan    his point cloud: a bust as fifty thousand dots of its own colour, a share of them flung sideways into
                  drifting streaks by a noise - the bass flinging more, the kick further, the snare re-rolling them
  MX WireTangle   his lens-distortion wires and dark sci-fi abstract: bundles of turbulent wires round a camera seen
                  through a panoramic lens (equirectangular, fisheye or the latitude-0 streaks), lit only by two
                  coloured lights flaring on the kick and the snare

The panoramic lenses (_lens_warp) are done in geometry: EEVEE draws only a perspective camera, so every point is
moved along its ray to where the perspective camera shows the panorama (the active camera read with Camera Info).
"""
import math

from .groups import REACT_CHANNELS, SPEC_SOURCES, WAVE_SOURCES, Ctx, _join, _menu_default, data_inputs  # noqa: F401
from .groups_art import _rand, _store_all
from .groups_v26 import _fpb, _mirror_band, _stepped  # noqa: F401
from .groups_v29b import _at_t, _bass_avg, _euler_rot, _flight_inputs, _hits, _imul, _keep, _light_inputs, \
    _moment, _smooth, _spec_t, _travel  # noqa: F401
from .groups_v35 import _band_inputs, _band_of, _drop_attr, _glow_inputs, _hitnow, _lvl, _menus, _rot_xy, \
    _source_inputs, _tubes  # noqa: F401
from .nodes import NB, Iface, new_tree

V36_VERSION = 1
V37_CHANGED = {'MX WireTangle': 2, 'MX LineWorld': 3, 'MX MemoryScatter': 3, 'MX PointScan': 2,
               'MX MemorySmear': 2, 'MX MoonSurface': 3, 'MX CloudSky': 2}     # (v37, round 10: changed since v36;
#                                                       v38, round 11: LineWorld, MemoryScatter, MoonSurface 3)
TAU = 2 * math.pi


def _defaults(g, t):
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'WSource', 'Mix')
    t['mx_version'] = V37_CHANGED.get(t.name, V36_VERSION)


# ------------------------------------------------------------------------------------ small helpers
def _noise(nb, vec, scale=1.0, detail=2.0, rough=0.5, w=None, dims=None, distortion=0.0, ntype=None):
    dims = dims or ('4D' if w is not None else '3D')
    props = {'noise_dimensions': dims}
    if ntype:
        props['noise_type'] = ntype
    ins = {'Vector': vec, 'Scale': scale, 'Detail': detail, 'Roughness': rough, 'Distortion': distortion}
    if w is not None:
        ins['W'] = w
    return nb.node('ShaderNodeTexNoise', props=props, inputs=ins)


def _nf(nb, vec, scale=1.0, detail=2.0, rough=0.5, w=None, lo=0.28, hi=0.72):
    """A noise spread over 0..1 (Blender's sits round 0.5)."""
    return nb.map_range(_noise(nb, vec, scale, detail, rough, w).outputs['Fac'], lo, hi, 0.0, 1.0)


def _white(nb, vec, w=None, dims='3D'):
    ins = {'Vector': vec}
    if w is not None:
        ins['W'] = w
        dims = '4D'
    return nb.node('ShaderNodeTexWhiteNoise', props={'noise_dimensions': dims}, inputs=ins).outputs['Value']


def _lt(nb, a, b):
    return nb.compare('LESS_THAN', a, b)


def _gt(nb, a, b):
    return nb.compare('GREATER_THAN', a, b)


def _and(nb, *xs):
    out = xs[0]
    for x in xs[1:]:
        out = nb.mul(out, x)
    return out


def _sq(nb, x):
    return nb.mul(x, x)


def _blob(nb, x, y, cx, cy, rx, ry):
    return nb.math('EXPONENT', nb.mul(nb.add(_sq(nb, nb.div(nb.sub(x, cx), rx)), _sq(nb, nb.div(nb.sub(y, cy), ry))),
                                      -1.0))


def _ell(nb, x, y, cx, cy, rx, ry):
    return _lt(nb, nb.add(_sq(nb, nb.div(nb.sub(x, cx), rx)), _sq(nb, nb.div(nb.sub(y, cy), ry))), 1.0)


def _box2(nb, x, y, x0, x1, y0, y1):
    return _and(nb, _gt(nb, x, x0), _lt(nb, x, x1), _gt(nb, y, y0), _lt(nb, y, y1))


def _ramp(nb, v, stops, interp='LINEAR'):
    """A colour ramp in the tree: stops [(pos, (r, g, b)), ...] -> its colour (as a vector)."""
    n = nb.node('ShaderNodeValToRGB', {'Fac': v})
    cr = n.color_ramp
    cr.interpolation = interp
    els = cr.elements
    while len(els) > 2:
        els.remove(els[-1])
    els[0].position = stops[0][0]
    els[1].position = stops[-1][0]
    for p, _c in stops[1:-1]:
        els.new(p)
    for e, (_p, c) in zip(sorted(els, key=lambda e_: e_.position), stops):
        e.color = (c[0], c[1], c[2], 1.0)
    return n.outputs['Color']


def _mixc(nb, fac, a, b):
    return nb.mixv(fac, a, b)


def _inst(nb, pts, geo, rot=None, scale=None, pick=False, idx=None):
    ins = {'Points': pts, 'Instance': geo}
    if rot is not None:
        ins['Rotation'] = rot
    if scale is not None:
        ins['Scale'] = scale
    if pick:
        ins['Pick Instance'] = True
        ins['Instance Index'] = idx
    return nb.node('GeometryNodeInstanceOnPoints', ins).outputs[0]


def _realize(nb, geo):
    return nb.node('GeometryNodeRealizeInstances', {'Geometry': geo}).outputs[0]


def _cube(nb, size, at=(0.0, 0.0, 0.0), rot=None):
    c = nb.node('GeometryNodeMeshCube', {'Size': size}).outputs['Mesh']
    ins = {'Geometry': c, 'Translation': at}
    if rot is not None:
        ins['Rotation'] = rot
    return nb.node('GeometryNodeTransform', ins).outputs[0]


def _to_instance(nb, geos):
    """Geometries -> one instance each, in order (for Pick Instance)."""
    n = nb.node('GeometryNodeGeometryToInstance')
    for gg in geos:
        nb.link(gg, n.inputs[0])
    return n.outputs[0]


def _pts(nb, count):
    return nb.node('GeometryNodePoints', {'Count': count, 'Radius': 0.01}).outputs[0]


def _setpos(nb, geo, pos=None, offset=None, sel=None):
    ins = {'Geometry': geo}
    if pos is not None:
        ins['Position'] = pos
    if offset is not None:
        ins['Offset'] = offset
    if sel is not None:
        ins['Selection'] = sel
    return nb.node('GeometryNodeSetPosition', ins).outputs[0]


def _del(nb, geo, sel, domain='POINT', mode='ALL'):
    return nb.node('GeometryNodeDeleteGeometry', props={'domain': domain, 'mode': mode},
                   inputs={'Geometry': geo, 'Selection': sel}).outputs[0]


def _storev(nb, geo, name, v, domain='POINT'):
    return nb.store(geo, name, v, data_type='FLOAT_VECTOR', domain=domain)


def _img(nb, img, uvw):
    """An image (v36: the baked still fields, bakes_v36) sampled at a 0..1 place -> (its colour, its alpha)."""
    n = nb.node('GeometryNodeImageTexture', props={'interpolation': 'Linear', 'extension': 'EXTEND'},
                inputs={'Image': img, 'Vector': uvw})
    return n.outputs['Color'], n.outputs['Alpha']


def _bass_slow(nb, C, secs=2.0, taps=16):
    """v37 (round 10: "the motion on this feels quite jittery"): the bass over the last `secs` seconds, weighted toward
    now (a triangle over `taps` frames): it breathes, it never jumps from one frame to the next."""
    step = nb.div(nb.mul(C.g.socket('FPS'), secs), float(taps))
    b = None
    tot = sum(taps - q for q in range(taps))
    for q in range(taps):
        v = nb.mul(C.chan_at('ch_bass', nb.sub(C.frame, nb.mul(step, float(q)))), float(taps - q) / tot)
        b = v if b is None else nb.add(b, v)
    return b


def _dropg(nb, g, C):
    return nb.madd(_smooth(nb, C, 'ch_drop'), g.socket('DropGlow'), 1.0)


# ------------------------------------------------------------------------------------ the panoramic lens
def _cam_rel(nb):
    """The active camera in this object's space -> (its transform, the inverse, focal length mm, sensor width)."""
    cam = nb.node('GeometryNodeInputActiveCamera').outputs[0]
    oi = nb.node('GeometryNodeObjectInfo', props={'transform_space': 'RELATIVE'}, inputs={'Object': cam})
    M = oi.outputs['Transform']
    Mi = nb.node('FunctionNodeInvertMatrix', {'Matrix': M}).outputs['Matrix']
    ci = nb.node('GeometryNodeCameraInfo', {'Camera': cam})
    return M, Mi, ci.outputs['Focal Length'], nb.sep(ci.outputs['Sensor'])[0]


def _xp(nb, v, M):
    return nb.node('FunctionNodeTransformPoint', {'Vector': v, 'Transform': M}).outputs[0]


def _lens_inputs(g, mode=2, lens=10.5, fov=360.0):
    g.inp('Lens', 'INT', mode, 0, 3, description='v36: a panoramic lens done in the geometry (EEVEE has none): 0 the '
          'camera as it is, 1 fisheye equisolid, 2 equirectangular (the whole sphere across the frame), 3 '
          'equirectangular at latitude 0 (every column a vertical streak: Cinematic Cookie\'s "Netflix intro")')
    g.inp('Fisheye Lens', 'FLOAT', lens, 1.0, 200.0, key='FishLens', description='The fisheye\'s focal length (mm, '
          'Cycles\' Fisheye Lens): longer bends less')
    g.inp('Fisheye FOV', 'FLOAT', fov, 10.0, 360.0, key='FishFOV', description='The fisheye\'s field of view '
          '(degrees): 180 a mirror ball, 360 the whole sphere')
    g.inp('Frame Aspect', 'FLOAT', 16.0 / 9.0, 0.3, 4.0, key='Aspect', description='The frame\'s width over its '
          'height (the panorama fills it)')
    g.inp('Streak Band', 'FLOAT', 0.06, 0.005, 1.0, key='StreakBand', description='Lens 3: how far either side of '
          'the horizon (radians) stretches into each column\'s streak')
    g.inp('Near Clip', 'FLOAT', 0.12, 0.0, 10.0, subtype='DISTANCE', key='NearClip', description='What is nearer the '
          'camera than this is left out (a panorama sees all round, so whatever brushes the lens fills it)')
    g.inp('Edge Max', 'FLOAT', 2.6, 0.05, 6.3, key='EdgeMax', description='The equirectangular lenses: an edge '
          'swinging further round than this (radians) is left out - near the poles one is drawn as a long straight '
          'line across the frame')


def _lens_warp(nb, g, geo, mesh=True):
    """v36: every point of geo moved along its ray from the active camera so its perspective shows the panorama: the
    point keeps its distance (so what is nearer still hides what is farther), only its direction is remapped. The
    fisheye drops what lies outside its field of view; the equirectangular lenses drop the edges that cross the seam
    behind the camera (mesh=True)."""
    mode = g.socket('Lens')
    M, Mi, focal, sensor = _cam_rel(nb)
    q = _xp(nb, nb.position(), Mi)                                  # (camera space: x right, y up, -z ahead)
    qx, qy, qz = nb.sep(q)
    dist = nb.math('MAXIMUM', nb.vmath('LENGTH', q), 1e-4)
    tx = nb.div(nb.mul(sensor, 0.5), nb.math('MAXIMUM', focal, 0.1))  # (the frame's half width as a tangent)
    ty = nb.div(tx, g.socket('Aspect'))
    nz_ = nb.mul(qz, -1.0)
    th = nb.math('ARCCOSINE', nb.clamp(nb.div(nz_, dist), -1.0, 1.0))
    psi = nb.math('ARCTAN2', qy, qx)
    rr = nb.div(nb.mul(nb.mul(g.socket('FishLens'), 2.0), nb.math('SINE', nb.mul(th, 0.5))),
                nb.math('MAXIMUM', focal, 0.1))
    fu, fv = nb.mul(rr, nb.math('COSINE', psi)), nb.mul(rr, nb.math('SINE', psi))
    lon = nb.math('ARCTAN2', qx, nz_)
    lat = nb.math('ARCTAN2', qy, nb.math('SQRT', nb.madd(qx, qx, nb.mul(qz, qz))))
    eu = nb.mul(nb.div(lon, math.pi), tx)
    ev = nb.mul(nb.div(lat, math.pi / 2.0), ty)
    sv = nb.mul(nb.clamp(nb.div(lat, g.socket('StreakBand')), -1.0, 1.0), nb.mul(ty, 1.4))
    mi = nb.float_to_int(nb.clamp(mode, 0.0, 3.0))
    u = nb.index_switch(mi, [0.0, fu, eu, eu])
    v = nb.index_switch(mi, [0.0, fv, ev, sv])
    warped = _xp(nb, nb.xyz(nb.mul(u, dist), nb.mul(v, dist), nb.mul(dist, -1.0)), M)
    on = _gt(nb, mode, 0.5)
    geo = nb.store(geo, 'mxw_lon', lon)
    # what the lens doesn't see: behind the fisheye's field of view, the edges across the seam behind the camera
    out_fov = _and(nb, nb.compare('EQUAL', mode, 1.0),
                   _gt(nb, th, nb.mul(g.socket('FishFOV'), math.pi / 360.0)))
    geo = _del(nb, geo, nb.mul(nb.math('MAXIMUM', out_fov, _lt(nb, dist, g.socket('NearClip'))), on))
    if mesh:
        ev_ = nb.node('GeometryNodeInputMeshEdgeVertices')
        l1 = nb.sample_index(geo, nb.named('mxw_lon'), ev_.outputs['Vertex Index 1'])
        l2 = nb.sample_index(geo, nb.named('mxw_lon'), ev_.outputs['Vertex Index 2'])
        # (and, past Edge Max, any edge drawn as one long straight line across the panorama - near the poles a short
        # edge swings far round: drawn straight it would cut across the frame)
        seam = _and(nb, _gt(nb, nb.math('ABSOLUTE', nb.sub(l1, l2)), nb.math('MINIMUM', g.socket('EdgeMax'), 2.6)),
                    _gt(nb, mode, 1.5))
        geo = _del(nb, geo, seam, domain='EDGE')
    geo = nb.node('GeometryNodeRemoveAttribute', {'Geometry': geo, 'Name': 'mxw_lon'}).outputs[0]
    return _setpos(nb, geo, pos=nb.switch('VECTOR', on, nb.position(), warped))


# ------------------------------------------------------------------------------------ MX MemorySmear
def _garden_photo(nb, x, y):
    """Cinematic Cookie's stand-in for the family photo at FRAGMENTS 3:49 (his memory_smear's garden), painted as fields
    of a place in his frame (960 x 405 px, y down): dark trees, golden-green leaf clumps, a grey tiled roof, grass, an
    orange post and a figure in a white shirt -> (colour, depth 0 near .. 1 far)."""
    k = [0]

    def n(cell, detail=3.0, rough=0.5):
        k[0] += 1
        return _nf(nb, nb.xyz(nb.div(x, cell), nb.div(y, cell), k[0] * 7.31), 1.0, detail, rough)
    leaf = [(0.0, (0.012, 0.022, 0.018)), (0.38, (0.09, 0.09, 0.02)), (0.6, (0.46, 0.39, 0.07)),
            (0.8, (0.84, 0.7, 0.2)), (1.0, (0.95, 0.88, 0.55))]
    col = _ramp(nb, n(36.0), [(0.0, (0.01, 0.02, 0.02)), (1.0, (0.06, 0.09, 0.07))])
    dep = nb.madd(n(20.0), 0.08, 0.92)
    # foliage: clumps where region weights x a clump noise pass 0.56, lit by a leaf texture
    w = None
    for cx, cy, rx, ry, wt in ((150, 185, 260, 85, 1.3), (390, 70, 190, 55, 1.1), (870, 80, 170, 110, 1.2),
                               (520, 330, 320, 90, 1.2), (60, 340, 170, 90, 0.4), (700, 220, 110, 80, 0.8),
                               (250, 260, 120, 60, 0.6)):
        b = nb.mul(_blob(nb, x, y, float(cx), float(cy), float(rx), float(ry)), wt)
        w = b if w is None else nb.add(w, b)
    clump = n(42.0, 4.0, 0.55)
    fol = nb.map_range(nb.mul(w, nb.add(clump, 0.35)), 0.54, 0.58, 0.0, 1.0)
    lit = nb.add(nb.add(nb.mul(n(2.4, 3.0, 0.6), 0.55), nb.mul(clump, 0.55)), nb.sub(nb.mul(n(9.0), 0.25), 0.36))
    col = _mixc(nb, fol, col, _ramp(nb, nb.clamp(lit), leaf))
    dep = nb.mixf(fol, dep, nb.add(nb.madd(nb.sub(1.0, clump), 0.42, 0.22), nb.mul(nb.sub(n(3.0, 3.0), 0.5), 0.25)))
    # the grey tiled roof in the middle: rows every 9 px, ribs
    roof = _lt(nb, nb.add(nb.math('POWER', nb.math('ABSOLUTE', nb.div(nb.sub(x, 495.0), 205.0)), 3.0),
                          nb.math('POWER', nb.math('ABSOLUTE', nb.div(nb.sub(y, 180.0), 92.0)), 2.2)), 1.0)
    rows = _lt(nb, nb.math('FLOORED_MODULO', nb.madd(nb.math('SINE', nb.mul(x, 0.03)), 3.0, y), 9.0), 2.2)
    ribs = nb.madd(_gt(nb, nb.math('SINE', nb.mul(x, 1.05)), 0.0), 0.18, 0.86)
    gg = nb.mul(nb.madd(nb.math('POWER', n(14.0), 1.5), 0.42, 0.2), ribs)
    gg = nb.mul(gg, nb.sub(1.0, nb.mul(rows, 0.55)))
    gg = nb.mul(gg, nb.sub(1.08, nb.mul(nb.clamp(nb.div(nb.sub(y, 90.0), 180.0)), 0.3)))
    gg = nb.mul(gg, nb.sub(1.0, nb.mul(_gt(nb, n(10.0), 0.62), 0.65)))
    col = _mixc(nb, roof, col, nb.xyz(gg, nb.mul(gg, 1.01), nb.mul(gg, 0.98)))
    dep = nb.mixf(roof, dep, nb.madd(n(8.0), 0.08, 0.5))
    # grass in front
    gy = nb.madd(n(30.0), 18.0, 262.0)
    grass = _and(nb, _gt(nb, y, gy), _gt(nb, nb.madd(n(25.0), 0.25, _blob(nb, x, y, 500.0, 340.0, 300.0, 140.0)),
                                         0.42))
    gl = nb.mul(nb.sub(nb.madd(n(1.8, 2.0), 0.5, nb.madd(n(12.0), 0.35, 0.2)), nb.mul(_gt(nb, n(4.0), 0.6), 0.3)), 0.8)
    col = _mixc(nb, grass, col, _ramp(nb, nb.clamp(gl), leaf))
    dep = nb.mixf(grass, dep, nb.add(nb.clamp(nb.sub(0.42, nb.mul(nb.div(nb.sub(y, gy), 160.0), 0.3)), 0.08, 0.5),
                                     nb.mul(nb.sub(n(2.5, 2.0), 0.5), 0.08)))
    # the orange post on the right, a pale patch under it
    post = _and(nb, _lt(nb, nb.math('ABSOLUTE', nb.sub(x, 783.0)), 17.0), _lt(nb, y, 262.0))
    pf = nb.mul(nb.madd(nb.math('COSINE', nb.mul(nb.div(nb.sub(x, 783.0), 17.0), 1.4)), 0.25, 0.75),
                nb.madd(n(4.0, 2.0), 0.3, 0.85))
    col = _mixc(nb, post, col, nb.vmath('SCALE', (0.75, 0.37, 0.1), scale=pf))
    dep = nb.mixf(post, dep, 0.3)
    patch = _ell(nb, x, y, 782.0, 306.0, 20.0, 26.0)
    col = _mixc(nb, patch, col, (0.86, 0.76, 0.72))
    dep = nb.mixf(patch, dep, 0.3)
    # the figure: a pinafore over a white shirt, arms, legs, dark hair
    skin, shirt, dress, hair = (0.74, 0.52, 0.4), (0.74, 0.74, 0.7), (0.05, 0.06, 0.09), (0.16, 0.09, 0.05)
    t_ = nb.clamp(nb.div(nb.sub(y, 222.0), 130.0))
    drs = _and(nb, _gt(nb, y, 222.0), _lt(nb, y, 353.0), _gt(nb, x, nb.madd(t_, -10.0, 456.0)),
               _lt(nb, x, nb.madd(t_, 12.0, 512.0)))
    parts = [(drs, dress), (_box2(nb, x, y, 452.0, 517.0, 208.0, 262.0), shirt),
             (_ell(nb, x, y, 444.0, 240.0, 9.0, 27.0), skin), (_box2(nb, x, y, 508.0, 523.0, 214.0, 277.0), skin),
             (_box2(nb, x, y, 461.0, 475.0, 350.0, 382.0), skin), (_box2(nb, x, y, 490.0, 504.0, 350.0, 382.0), skin),
             (_ell(nb, x, y, 468.0, 384.0, 10.0, 5.0), (0.08, 0.06, 0.05)),
             (_ell(nb, x, y, 497.0, 384.0, 10.0, 5.0), (0.08, 0.06, 0.05)),
             (_ell(nb, x, y, 485.0, 178.0, 27.0, 31.0), hair), (_ell(nb, x, y, 483.0, 193.0, 17.0, 19.0), skin),
             (_ell(nb, x, y, 485.0, 166.0, 25.0, 12.0), hair)]
    fig = None
    for m_, c_ in parts:
        col = _mixc(nb, m_, col, c_)
        fig = m_ if fig is None else nb.math('MAXIMUM', fig, m_)
    dep = nb.mixf(fig, dep, 0.12)
    # the photo's finish: a warm cast, its light falling off toward the edges
    col = nb.vmath('MULTIPLY', nb.vmath('SCALE', col, scale=nb.madd(_blob(nb, x, y, 500.0, 220.0, 520.0, 260.0), 0.35,
                                                                     0.78)), (1.04, 1.0, 0.86))
    return col, nb.clamp(dep)


def build_memory_smear():
    t = new_tree('MX MemorySmear')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum (unused)', 'The hits that pull the curtains and flash the photo',
                   'The waveform (unused)')
    g.panel('Photo')
    g.inp('Columns', 'INT', 480, 16, 2000, description='Pixels across the photo (Cinematic Cookie: 720)')
    g.inp('Rows', 'INT', 202, 8, 1000, description='Pixels down (Cinematic Cookie: 304)')
    g.inp('Field of View', 'FLOAT', 58.4, 5.0, 170.0, key='FOV', description='The projector\'s (degrees across)')
    g.inp('Aspect', 'FLOAT', 2.37, 0.3, 4.0, description='The photo\'s width over its height')
    g.inp('Near', 'FLOAT', 4.0, 0.1, 100.0, subtype='DISTANCE', description='Where the nearest of the photo stands')
    g.inp('Far', 'FLOAT', 6.5, 0.1, 500.0, subtype='DISTANCE', description='Where its farthest stands')
    g.inp('Your Picture', 'IMAGE', key='YourPic', description='v37 (round 10: "is it possible to be able to upload your '
          'own custom PNG for this one as a preset?"): a picture of yours instead of his photo - load one with the '
          'button below. Its own shape (rows follow it), its depth from its brightness (the dark further back), its '
          'see-through parts left out')
    g.panel('Smear')
    g.inp('Pull', 'FLOAT', 2.5, 0.0, 20.0, description='How far the curtains of pixels are pulled toward the projector '
          '(Cinematic Cookie\'s Jitter)')
    g.inp('Kick Pull', 'FLOAT', 0.8, 0.0, 10.0, key='KickPull', description='How much further the kick pulls them')
    g.inp('Curtains', 'FLOAT', 1.4, 0.0, 10.0, description='How many curtains run down each column')
    g.inp('Streak Width', 'FLOAT', 2.5, 0.5, 50.0, key='SW', description='Pixels to a curtain\'s column')
    g.inp('Curtain Slide', 'FLOAT', 0.25, -4.0, 4.0, key='Slide', description='How far the curtains slide down each '
          'beat (of one)')
    g.inp('Lift', 'FLOAT', 0.35, 0.0, 5.0, subtype='DISTANCE', description='How far above the projector the camera '
          'looks from: 0 the clean photo, higher - longer streaks (Cinematic Cookie: 0.9 -> 0.05)')
    g.inp('Bass Lift', 'FLOAT', 0.6, 0.0, 5.0, subtype='DISTANCE', key='BassLift', description='How much the bass '
          'lifts it (the memory pulls apart on the bass, comes together in the quiet)')
    g.inp('Dissolve', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='A share of the photo crumbled into '
          'drifting points')
    g.inp('Snare Dissolve', 'FLOAT', 0.35, 0.0, 1.0, key='SnareDiss', description='How much the snare crumbles')
    g.panel('Light')
    g.inp('Photo Flash', 'FLOAT', 0.35, 0.0, 5.0, key='Flash', description='How much brighter the photo is on a hit')
    g.inp('Motes', 'INT', 40, 0, 2000, description='Dark blobs hanging in front of the photo')
    g.inp('Specks', 'INT', 50, 0, 5000, description='Glowing specks, flaring on the hits')
    g.inp('Speck Glow', 'FLOAT', 6.0, 0.0, 100.0, key='SpeckGlow')
    _glow_inputs(g, hit=1.0, rest=0.4, band=0.0)
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Memory: the photo pure light in its own colours, the motes dark, the '
          'specks warm')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    seed = g.socket('Seed')
    hit = _hitnow(nb, g, C, react)
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    snare = nb.math('MINIMUM', _smooth(nb, C, 'ch_snare'), 1.5)
    bass = _bass_avg(nb, C)
    bclk = _smooth(nb, C, 'ch_beat')
    tsec = nb.div(C.frame, g.socket('FPS'))
    cols, rows = g.socket('Columns'), g.socket('Rows')
    yinfo = nb.node('GeometryNodeImageInfo', inputs={'Image': g.socket('YourPic')})
    yours = _gt(nb, yinfo.outputs['Width'], 0.5)
    asp = nb.switch('FLOAT', yours, g.socket('Aspect'), nb.div(yinfo.outputs['Width'], nb.math(
        'MAXIMUM', yinfo.outputs['Height'], 1.0)))
    rows = nb.switch('INT', yours, rows, nb.float_to_int(nb.math('MAXIMUM', nb.math('ROUND', nb.div(cols, asp)), 8.0)))
    sx = nb.mul(nb.math('TANGENT', nb.mul(g.socket('FOV'), math.pi / 360.0)), 2.0)
    sy = nb.div(sx, asp)
    grid = nb.node('GeometryNodeMeshGrid', {'Size X': sx, 'Size Y': sy, 'Vertices X': cols,
                                            'Vertices Y': rows}).outputs['Mesh']
    gx, gy, _gz = nb.sep(nb.position())
    u = nb.add(nb.div(gx, sx), 0.5)
    v = nb.add(nb.div(gy, sy), 0.5)
    nb.next_col()
    # the photo and its still noises, baked once into packed images (bakes_v36: worked out every frame they made the
    # Look too slow to play); _garden_photo is the same photo in nodes
    from . import bakes_v36
    ph_img, fl_img = bakes_v36.memory_images()
    uvw = nb.xyz(u, v, 0.0)
    col4, R = _img(nb, ph_img, uvw)
    ycol, yal = _img(nb, g.socket('YourPic'), uvw)                   # (v37: yours - its depth its brightness)
    ylum = nb.vmath('DOT_PRODUCT', ycol, (0.2126, 0.7152, 0.0722))
    R = nb.switch('FLOAT', yours, R, nb.clamp(nb.madd(ylum, -0.8, 0.9)))
    col = nb.vmath('ADD', nb.switch('VECTOR', yours, col4, ycol), (0.0, 0.0, 0.0))
    fcol, _fa = _img(nb, fl_img, uvw)
    f_jm, f_m, f_w = nb.sep(fcol)
    nb.next_col()
    # the curtains: each column of Streak Width pixels pulled by a sawtooth running down it
    cid = nb.math('FLOOR', nb.div(nb.mul(u, cols), g.socket('SW')))
    L = _white(nb, nb.xyz(cid, seed, 0.0))
    phi = _white(nb, nb.xyz(nb.add(cid, 0.5731), nb.add(seed, 17.3), 0.0))
    saw = nb.math('FRACT', nb.sub(nb.sub(phi, nb.mul(v, g.socket('Curtains'))), nb.mul(bclk, g.socket('Slide'))))
    jc = nb.mul(nb.math('POWER', L, 1.4), _sq(nb, saw))
    j = nb.mixf(0.05, nb.mixf(0.15, jc, f_jm), f_w)
    d = nb.madd(R, nb.sub(g.socket('Far'), g.socket('Near')), g.socket('Near'))
    pull = nb.mul(g.socket('Pull'), nb.madd(kick, g.socket('KickPull'), 1.0))
    dist = nb.div(d, nb.add(1.0, nb.mul(nb.mul(pull, j), nb.mixf(0.9, 1.0, R))))
    lift = nb.madd(nb.math('MINIMUM', bass, 1.5), g.socket('BassLift'), g.socket('Lift'))
    # (the projector aimed up so its axis meets the view's at the photo's middle distance: the photo stays framed
    # however high the camera is lifted, and only the pulled pixels hang down - his camera's lens shift)
    dref = nb.mul(nb.add(g.socket('Near'), g.socket('Far')), 0.5)
    pos = nb.xyz(nb.mul(gx, dist), dist, nb.add(nb.mul(gy, dist), nb.mul(lift, nb.sub(nb.div(dist, dref), 1.0))))
    # the dissolve: a noise's low share crumbles into points drifting off
    m = nb.add(f_m, nb.mul(nb.sub(f_w, 0.5), 0.2))
    diss = nb.clamp(nb.madd(snare, g.socket('SnareDiss'), g.socket('Dissolve')))
    # (everything made from the grid's place is stored before the grid is moved: a field is worked out where it is
    # used, and after Set Position the place is the pulled one)
    grid = _storev(nb, grid, 'mx_col', col)
    grid = nb.store(nb.store(grid, 'mxs_m', m), 'mxs_d', dist)
    grid = nb.store(grid, 'mxs_cut', _and(nb, yours, _lt(nb, yal, 0.5)))  # (your picture's see-through pixels)
    flash = nb.madd(hit, g.socket('Flash'), 1.0)
    grid = _store_all(nb, grid, nb.clamp(nb.mul(hit, 0.6)), 0.0, u, hit)
    grid = nb.store(nb.store(grid, 'mx_glow', flash), 'mx_part', 0.0)
    grid = _setpos(nb, grid, pos=pos)
    gone = _lt(nb, nb.named('mxs_m'), diss)
    nb.next_col()
    dust = nb.node('GeometryNodeMeshToPoints', {'Mesh': grid, 'Selection': gone,
                                                'Radius': nb.mul(nb.named('mxs_d'), 0.0012)}).outputs[0]
    wd = _white(nb, nb.position(), w=seed)
    drift = nb.mul(nb.mul(nb.math('MAXIMUM', nb.sub(diss, nb.named('mxs_m')), 0.0), 4.0), nb.add(wd, 0.4))
    dust = _setpos(nb, dust, offset=nb.vmath('SCALE', (0.0, -0.6, 0.35), scale=drift))
    dust = nb.store(dust, 'mx_part', 1.0)
    smear = _del(nb, grid, nb.math('MAXIMUM', gone, nb.named('mxs_cut')))
    # motes: dark blobs and warm specks hanging between the camera and the photo, drifting slowly
    nmo, nsp = g.socket('Motes'), g.socket('Specks')
    mp = _pts(nb, nb.add(nmo, nsp))
    i = nb.index()
    isp = nb.compare('GREATER_EQUAL', i, nmo)
    rx = _rand(nb, -2.5, 2.5, i, nb.add(seed, 11))
    ry = _rand(nb, 1.2, 6.0, i, nb.add(seed, 12))
    rz = _rand(nb, -1.2, 1.2, i, nb.add(seed, 13))
    ph = _rand(nb, 0.0, TAU, i, nb.add(seed, 14))
    mpos = nb.xyz(nb.add(rx, nb.mul(nb.math('SINE', nb.madd(tsec, 0.13, ph)), 0.25)), ry,
                  nb.sub(nb.add(rz, nb.mul(nb.math('SINE', nb.madd(tsec, 0.09, nb.mul(ph, 1.7))), 0.18)), lift))
    mp = _setpos(nb, mp, pos=mpos)
    rr = _rand(nb, 0.0, 1.0, i, nb.add(seed, 15))
    mrad = nb.switch('FLOAT', isp, nb.madd(nb.math('POWER', rr, 3.0), 0.04, 0.008), nb.madd(rr, 0.004, 0.002))
    mp = nb.node('GeometryNodeSetPointRadius', {'Points': mp, 'Radius': mrad}).outputs[0]
    sglow = nb.mul(nb.madd(hit, g.socket('HitGlow'), g.socket('Rest')),
                   nb.mul(g.socket('SpeckGlow'), _rand(nb, 0.5, 1.2, i, nb.add(seed, 16))))
    mp = _store_all(nb, mp, nb.clamp(hit), 0.0, rr, hit)
    mp = nb.store(nb.store(mp, 'mx_part', nb.switch('FLOAT', isp, 2.0, 3.0)), 'mx_glow',
                  nb.switch('FLOAT', isp, 0.0, sglow))
    mp = _storev(nb, mp, 'mx_col', (0.004, 0.004, 0.004))
    geo = _join(nb, smear, dust, mp)
    geo = _drop_attr(nb, geo, 'mxs_m', 'mxs_d', 'mxs_cut')
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _defaults(g, t)
    return t


# ------------------------------------------------------------------------------------ MX MemorySea
def _room_kit(nb, seed=4, variants=10):
    """Cinematic Cookie's room kit (memory_sea), fixed at build time: floor slabs with walls (each kept 4 in 5, low
    one time in four, a door gap, a divider), and a few props in each -> instances to pick from. Box parts: mx_part 0
    walls, 1 props, 2 floors."""
    import random
    rng = random.Random(seed)
    out = []
    for _v in range(variants):
        W, D = rng.uniform(3.2, 4.8), rng.uniform(3.0, 4.6)
        H = rng.uniform(1.9, 2.5)
        if rng.random() < 0.25:
            H *= rng.uniform(0.35, 0.6)
        boxes = [((W, D, 0.12), (0.0, 0.0, 0.06), 2.0)]
        for side in range(4):
            if rng.random() > 0.8:
                continue
            along = W if side < 2 else D
            sg = 1.0 if side % 2 else -1.0
            gap = rng.random() < 0.35
            segs = [(-along / 2.0, -0.45), (0.45, along / 2.0)] if gap else [(-along / 2.0, along / 2.0)]
            off = rng.uniform(-along * 0.25, along * 0.25) if gap else 0.0
            for a0, a1 in segs:
                a0, a1 = max(a0 + off, -along / 2.0), min(a1 + off, along / 2.0)
                ln, mid = a1 - a0, (a0 + a1) / 2.0
                if ln < 0.2:
                    continue
                if side < 2:
                    boxes.append(((ln, 0.1, H), (mid, sg * (D / 2.0 - 0.05), 0.12 + H / 2.0), 0.0))
                else:
                    boxes.append(((0.1, ln, H), (sg * (W / 2.0 - 0.05), mid, 0.12 + H / 2.0), 0.0))
        if rng.random() < 0.3:
            boxes.append(((0.1, D * 0.6, H * 0.9), (rng.uniform(-W * 0.2, W * 0.2), -D * 0.2, 0.12 + H * 0.45), 0.0))
        for _p in range(rng.randint(2, 4)):
            sx, sy, sz = rng.uniform(0.4, 1.4), rng.uniform(0.4, 1.0), rng.uniform(0.3, 1.6)
            if rng.random() < 0.5:
                sx, sy = sy, sx
            boxes.append(((sx, sy, sz), (rng.uniform(-W / 2.0 + 0.6, W / 2.0 - 0.6),
                                         rng.uniform(-D / 2.0 + 0.6, D / 2.0 - 0.6), 0.12 + sz / 2.0), 1.0))
        parts = [nb.store(_cube(nb, s, at), 'mx_part', p) for s, at, p in boxes]
        out.append(_join(nb, *parts))
    return out


def build_memory_sea():
    t = new_tree('MX MemorySea')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: each room its band', 'The hits that spread out as rings of lamps',
                   'The waveform (unused)')
    g.panel('Sea')
    g.inp('Field', 'FLOAT', 230.0, 10.0, 2000.0, subtype='DISTANCE', description='How far the rooms reach either way '
          'from the middle of the view')
    g.inp('Spacing', 'FLOAT', 4.6, 1.0, 50.0, subtype='DISTANCE', description='From one room to the next (Cinematic '
          'Cookie: Poisson, 3.7 m apart at least)')
    g.inp('Hole Scale', 'FLOAT', 0.008, 0.0001, 1.0, key='HoleScale', description='The dark holes\' scale (smaller: '
          'fewer, bigger holes)')
    g.inp('Hole Size', 'FLOAT', 0.45, 0.0, 1.0, subtype='FACTOR', key='HoleSize')
    g.inp('Hole Breath', 'FLOAT', 0.15, 0.0, 2.0, key='HoleBreath', description='How much the holes open with the bass')
    g.inp('Lit Share', 'FLOAT', 0.85, 0.0, 2.0, key='LitShare', description='How many rooms have a lamp on')
    g.inp('Warm Share', 'FLOAT', 0.7, 0.0, 1.0, subtype='FACTOR', key='WarmShare', description='The share of warm '
          'lamps (the rest cold white)')
    g.panel('Light')
    _light_inputs(g, 160.0, 1.6, 0.6, 'How fast a hit spreads out across the rooms (metres a second)')
    _band_inputs(g, band=1.2)
    _flight_inputs(g, 2.0, 'metres', 'How fast the sea of rooms slides under you')
    g.inp('Heading', 'FLOAT', 0.4, -math.pi, math.pi, subtype='ANGLE', description='The way you drift over it')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Memory Sea: grey walls, brown floors, photo props, each room lit by its '
          'lamp')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    seed = g.socket('Seed')
    sp = g.socket('Spacing')
    F = g.socket('Field')
    n1 = nb.float_to_int(nb.math('CEIL', nb.div(nb.mul(F, 2.0), sp)))
    pts = _pts(nb, _imul(nb, n1, n1))
    i = nb.index()
    ci = nb.math('FLOORED_MODULO', i, n1)
    cj = nb.math('FLOOR', nb.div(i, n1))
    trav = _travel(nb, g, C)
    hd = g.socket('Heading')
    ox, oy = nb.mul(trav, nb.math('SINE', hd)), nb.mul(trav, nb.math('COSINE', hd))   # (metres slid so far)
    bx, by = nb.math('FLOOR', nb.div(ox, sp)), nb.math('FLOOR', nb.div(oy, sp))
    wi = nb.add(ci, bx)                                        # (the room's own cell in the world)
    wj = nb.add(cj, by)
    rid = nb.float_to_int(nb.madd(wj, 7919.0, wi))
    jx = _rand(nb, -0.18, 0.18, rid, nb.add(seed, 1))
    jy = _rand(nb, -0.18, 0.18, rid, nb.add(seed, 2))
    half = nb.mul(nb.mul(n1, sp), 0.5)
    wx = nb.mul(nb.add(wi, jx), sp)
    wy = nb.mul(nb.add(wj, jy), sp)
    px = nb.sub(nb.sub(wx, ox), half)
    py = nb.sub(nb.sub(wy, oy), half)
    pts = _setpos(nb, pts, pos=nb.xyz(px, py, 0.0))
    nb.next_col()
    # the holes: a Voronoi on the world place (fixed), its near cells dark, opening with the bass
    hp = nb.vmath('ADD', nb.vmath('SCALE', nb.xyz(wx, wy, 0.0), scale=g.socket('HoleScale')),
                  nb.vmath('SCALE', nb.vmath('SUBTRACT', _noise(nb, nb.vmath('SCALE', nb.xyz(wx, wy, 0.0), scale=0.024),
                                                                1.0, 3.0).outputs['Color'], (0.5, 0.5, 0.5)),
                           scale=0.15))
    vo = nb.node('ShaderNodeTexVoronoi', {'Vector': hp, 'Scale': 1.0, 'Randomness': 0.9})
    bass = _bass_avg(nb, C)
    hs = nb.mul(g.socket('HoleSize'), nb.madd(nb.math('MINIMUM', bass, 1.5), g.socket('HoleBreath'), 1.0))
    hole = _lt(nb, vo.outputs['Distance'], nb.mul(hs, nb.add(0.35, nb.sep(vo.outputs['Color'])[0])))
    pts = _del(nb, pts, hole)
    # each room: lit or not, warm or cold, its band; every hit a ring of lamps spreading out from the middle
    r1 = _rand(nb, 0.0, 1.0, rid, nb.add(seed, 3))
    lnz = _noise(nb, nb.vmath('SCALE', nb.xyz(wx, wy, 0.0), scale=0.02), 1.0, 2.0).outputs['Fac']
    lit = nb.mul(_lt(nb, nb.add(r1, nb.mul(nb.sub(lnz, 0.5), 3.0)), g.socket('LitShare')),
                 _sq(nb, _rand(nb, 0.1, 1.0, rid, nb.add(seed, 4))))
    warm = _lt(nb, _rand(nb, 0.0, 1.0, rid, nb.add(seed, 5)), g.socket('WarmShare'))
    dd = nb.math('SQRT', nb.madd(px, px, nb.mul(py, py)))
    _d, tt, ft = _moment(nb, g, C, dd)
    hit = _hits(nb, g, C, react, ft)
    band = nb.mul(_rand(nb, 0.0, 1.0, rid, nb.add(seed, 6)), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.8))
    lvl = _lvl(nb, g, _spec_t(nb, C, src, ft, band))
    glow = nb.mul(nb.mul(lit, nb.add(nb.madd(lvl, g.socket('BandGlow'), g.socket('Rest')),
                                     nb.mul(hit, g.socket('HitGlow')))), _dropg(nb, g, C))
    nb.next_col()
    kit = _to_instance(nb, _room_kit(nb))
    rot = _euler_rot(nb, 0.0, 0.0, nb.add(nb.mul(nb.math('FLOOR', _rand(nb, 0.0, 3.999, rid, nb.add(seed, 7))),
                                                 math.pi / 2.0), _rand(nb, -0.12, 0.12, rid, nb.add(seed, 8))))
    pts = nb.store(nb.store(pts, 'mx_glow', glow), 'mx_warm', warm)
    pts = _storev(nb, pts, 'mx_ctr', nb.position())
    pts = _store_all(nb, pts, nb.clamp(nb.madd(lvl, 0.6, nb.mul(hit, 0.6)), 0.0, 1.5), 0.0, r1, hit)
    rooms = _inst(nb, pts, kit, rot=rot, pick=True,
                  idx=nb.float_to_int(_rand(nb, 0.0, 9.999, rid, nb.add(seed, 9))))
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': rooms, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _defaults(g, t)
    return t


# ------------------------------------------------------------------------------------ MX MemoryScatter
def _prop_kit(nb):
    """Low-poly furniture of boxes (Cinematic Cookie's memory props: chair, table, lamp, books, frame, box, door,
    shelf, wardrobe, cabinet), each about a metre, standing on z = 0."""
    kits = [
        # chair
        [((0.45, 0.45, 0.06), (0, 0, 0.45)), ((0.45, 0.06, 0.5), (0, 0.2, 0.73)), ((0.05, 0.05, 0.45), (-0.2, -0.2, 0.22)),
         ((0.05, 0.05, 0.45), (0.2, -0.2, 0.22)), ((0.05, 0.05, 0.45), (-0.2, 0.2, 0.22)),
         ((0.05, 0.05, 0.45), (0.2, 0.2, 0.22))],
        # table
        [((1.1, 0.7, 0.05), (0, 0, 0.74)), ((0.06, 0.06, 0.72), (-0.5, -0.3, 0.36)), ((0.06, 0.06, 0.72), (0.5, -0.3, 0.36)),
         ((0.06, 0.06, 0.72), (-0.5, 0.3, 0.36)), ((0.06, 0.06, 0.72), (0.5, 0.3, 0.36))],
        # lamp
        [((0.25, 0.25, 0.04), (0, 0, 0.02)), ((0.03, 0.03, 1.2), (0, 0, 0.62)), ((0.35, 0.35, 0.28), (0, 0, 1.3))],
        # books
        [((0.22, 0.16, 0.05), (0, 0, 0.025)), ((0.2, 0.15, 0.04), (0.01, 0.0, 0.07)), ((0.24, 0.17, 0.05), (-0.01, 0, 0.115))],
        # frame
        [((0.6, 0.04, 0.45), (0, 0, 0.6)), ((0.5, 0.05, 0.35), (0, -0.01, 0.6))],
        # box
        [((0.6, 0.45, 0.4), (0, 0, 0.2)), ((0.62, 0.47, 0.03), (0, 0, 0.41))],
        # door
        [((0.85, 0.05, 2.0), (0, 0, 1.0)), ((0.1, 0.05, 0.03), (0.32, -0.04, 1.0))],
        # shelf
        [((0.9, 0.3, 0.03), (0, 0, z)) for z in (0.02, 0.45, 0.9, 1.35)] +
        [((0.03, 0.3, 1.4), (-0.45, 0, 0.7)), ((0.03, 0.3, 1.4), (0.45, 0, 0.7))],
        # wardrobe
        [((1.0, 0.55, 1.9), (0, 0, 0.95)), ((0.02, 0.02, 1.7), (0.0, -0.28, 0.95))],
        # cabinet
        [((0.8, 0.45, 0.8), (0, 0, 0.4)), ((0.76, 0.02, 0.35), (0, -0.23, 0.6)), ((0.76, 0.02, 0.35), (0, -0.23, 0.2))],
    ]
    out = []
    for k, boxes in enumerate(kits):
        parts = [_cube(nb, s, at) for s, at in boxes]
        out.append(nb.store(_join(nb, *parts), 'mx_kind', float(k)))
    return out


def build_memory_scatter():
    t = new_tree('MX MemoryScatter')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: each prop its band', 'The hits that run down the corridor as light',
                   'The waveform (unused)')
    g.panel('Corridor')
    g.inp('Width', 'FLOAT', 6.0, 0.5, 100.0, subtype='DISTANCE', description='The inner box\'s (Cinematic Cookie: a '
          '6 x 24 x 6 m corridor, three layers, no floor or ends)')
    g.inp('Layers', 'INT', 3, 1, 4, description='Boxes one inside another, each a metre wider')
    g.inp('Length', 'FLOAT', 40.0, 2.0, 500.0, subtype='DISTANCE', description='How far down the props reach')
    g.inp('Near End', 'FLOAT', -3.0, -100.0, 100.0, subtype='DISTANCE', key='Near')
    g.inp('Spacing', 'FLOAT', 1.05, 0.2, 10.0, subtype='DISTANCE', description='Between props (Cinematic Cookie: '
          'Poisson, 1.01 m)')
    g.inp('Keep', 'FLOAT', 0.85, 0.0, 1.0, subtype='FACTOR', description='The share of places with a prop')
    g.inp('Prop Scale', 'FLOAT', 0.5, 0.05, 5.0, key='PropScale', description='(Cinematic Cookie: 0.5)')
    g.inp('Tumble', 'FLOAT', 1.0, 0.0, 6.3, description='Their random turn on every axis (radians; Cinematic Cookie: '
          '0..1)')
    g.inp('Checker', 'FLOAT', 1.6, 0.1, 50.0, subtype='DISTANCE', description='The size of the checker that pushes '
          'props out')
    g.inp('Push', 'FLOAT', 0.5, -5.0, 5.0, subtype='DISTANCE', description='How far the checker\'s props stand out '
          'from the walls (it moves on every beat)')
    g.inp('Kick Push', 'FLOAT', 0.35, -5.0, 5.0, subtype='DISTANCE', key='KickPush', description='How much further '
          'on the kick')
    g.inp('Glow Share', 'FLOAT', 0.15, 0.0, 1.0, subtype='FACTOR', key='GlowShare', description='The share of props '
          'that glow (his Light Rays: the cyan ones)')
    g.panel('Float & Spin')
    g.inp('Float', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='v37 (round 10: "less objects on the side and '
          'have them floating, and then the audio drives their rotation"): how far the props leave the walls to hang '
          'in the corridor\'s air (0: on the walls)')
    g.inp('Bob', 'FLOAT', 0.25, 0.0, 5.0, subtype='DISTANCE', description='How far a floating prop drifts, slowly')
    g.inp('Spin', 'FLOAT', 0.0, -5.0, 5.0, description='Their own slow turn (turns a second, each its own way and '
          'speed)')
    g.inp('Kick Spin', 'FLOAT', 0.0, -5.0, 5.0, key='KickSpin', description='How far every kick turns them (turns a '
          'kick, each round its own axis; it never runs back)')
    g.inp('Band Rock', 'FLOAT', 0.0, 0.0, 3.0, key='BandRock', description='How far each one rocks with its band '
          '(radians; v38: a rock on every beat, falling back before the next)')
    g.inp('Beat Turn', 'FLOAT', 0.0, -2.0, 2.0, key='BeatTurn', description='v38 (round 11: "timing seems off from the '
          'music"): turns each one snaps round on every beat, each its own way, held till the next')
    g.inp('Beat Snap', 'FLOAT', 4.0, 1.0, 12.0, key='BeatSnap', description='How sharply a beat\'s turn lands (1: '
          'evenly through the beat; higher: at once, then held)')
    g.panel('Floor')
    g.inp('Floor', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', description='His floor of tiles under the corridor')
    g.inp('Floor Height', 'FLOAT', -3.2, -100.0, 100.0, subtype='DISTANCE', key='FloorZ')
    g.inp('Tile', 'FLOAT', 0.8, 0.05, 20.0, subtype='DISTANCE', description='The floor\'s checker tiles')
    g.panel('Light')
    _light_inputs(g, 30.0, 1.6, 0.25, 'How fast a hit runs down the corridor (metres a second)')
    _band_inputs(g, band=1.0)
    _flight_inputs(g, 1.5, 'metres', 'How fast you fly down the corridor')
    g.panel('Look')
    g.inp('Fade (m)', 'FLOAT', 36.0, 1.0, 1000.0, key='Fade')
    g.inp('Material', 'MATERIAL', description='Collage: each prop a photo of a thing (wood, cloth, paint, paper), the '
          'glowing ones lit by the music')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    seed = g.socket('Seed')
    sp = g.socket('Spacing')
    L = g.socket('Length')
    W0 = g.socket('Width')
    NL = g.socket('Layers')
    # places: layers x 4 walls x columns across x rows along; each wall's grid
    ncross = nb.float_to_int(nb.math('CEIL', nb.div(nb.add(W0, 3.0), sp)))
    nrow = nb.float_to_int(nb.math('CEIL', nb.div(L, sp)))
    per_wall = _imul(nb, ncross, nrow)
    per_layer = _imul(nb, per_wall, 4)
    pts = _pts(nb, _imul(nb, per_layer, nb.float_to_int(NL)))
    i = nb.index()
    layer = nb.math('FLOOR', nb.div(i, per_layer))
    wl = nb.math('FLOORED_MODULO', i, per_layer)
    wall = nb.math('FLOOR', nb.div(wl, per_wall))
    cl = nb.math('FLOORED_MODULO', wl, per_wall)
    cx = nb.math('FLOORED_MODULO', cl, ncross)
    cy = nb.math('FLOOR', nb.div(cl, ncross))
    trav = _travel(nb, g, C)
    rows_flown = nb.div(trav, sp)
    fl = nb.math('FLOOR', rows_flown)
    fr = nb.sub(rows_flown, fl)
    wrow = nb.add(cy, fl)                                     # (the row's own number, kept as it flies)
    pid = nb.float_to_int(nb.add(nb.add(nb.mul(wrow, 977.0), nb.mul(nb.add(nb.mul(layer, 4.0), wall), 131.0)), cx))
    hw = nb.mul(nb.add(W0, layer), 0.5)                       # (each layer a metre wider)
    acr = nb.mul(nb.sub(nb.mul(nb.div(nb.add(cx, _rand(nb, 0.1, 0.9, pid, nb.add(seed, 1))), ncross), 2.0), 1.0), hw)
    y = nb.madd(nb.sub(nb.add(cy, _rand(nb, 0.0, 0.9, pid, nb.add(seed, 2))), fr), sp, g.socket('Near'))
    keep = _lt(nb, _rand(nb, 0.0, 1.0, pid, nb.add(seed, 3)), g.socket('Keep'))
    # (with his floor, nothing floats on the bottom wall: the floor shows under the scatter)
    keep = nb.mul(keep, nb.sub(1.0, nb.mul(nb.compare('EQUAL', wall, 0.0), _gt(nb, g.socket('Floor'), 0.5))))
    # the checker (in the wall's own coordinates), moved a cell on every beat, pushes its props in from the wall
    bclk = _smooth(nb, C, 'ch_beat')
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    ck = g.socket('Checker')
    cpos = nb.add(nb.math('FLOOR', nb.div(acr, ck)), nb.math('FLOOR', nb.div(nb.add(y, trav), ck)))
    on = _lt(nb, nb.math('FLOORED_MODULO', nb.add(cpos, nb.math('FLOOR', bclk)), 2.0), 1.0)
    push = nb.mul(on, nb.madd(kick, g.socket('KickPush'), g.socket('Push')))
    # (v37: floating - each prop let go of its wall to hang somewhere in the corridor's air, drifting slowly)
    inset = nb.sub(hw, push)
    inset = nb.mul(inset, nb.sub(1.0, nb.mul(g.socket('Float'), _rand(nb, 0.15, 0.9, pid, nb.add(seed, 11)))))
    wsel = nb.float_to_int(wall)
    px = nb.index_switch(wsel, [acr, acr, nb.mul(inset, -1.0), inset])
    pz = nb.index_switch(wsel, [nb.mul(inset, -1.0), inset, acr, acr])
    tsec_ = nb.div(C.frame, g.socket('FPS'))
    bob = nb.mul(g.socket('Bob'), g.socket('Float'))

    def drift(n_, f_):
        # (v38: the drift swings once a bar or two - each its own - so it breathes with the song, not a clock)
        nbar = nb.math('FLOOR', _rand(nb, 1.0, 2.999, pid, nb.add(seed, n_)))
        bars = nb.div(bclk, nb.mul(nbar, 4.0))
        return nb.mul(bob, nb.math('SINE', nb.madd(bars, TAU, _rand(nb, 0.0, TAU, pid, nb.add(seed, n_ + 1)))))
    pts = _setpos(nb, pts, pos=nb.xyz(nb.add(px, drift(12, 0.31)), nb.add(y, drift(14, 0.23)),
                                      nb.add(pz, drift(16, 0.27))))
    pts = _keep(nb, pts, keep)
    nb.next_col()
    # the light: each prop its band, every hit running down the corridor; a share of them glow (the rays catch them)
    _d, tt, ft = _moment(nb, g, C, y)
    hit = _hits(nb, g, C, react, ft)
    band = nb.mul(_rand(nb, 0.0, 1.0, pid, nb.add(seed, 4)), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.8))
    lvl = _lvl(nb, g, _spec_t(nb, C, src, ft, band))
    gl_on = _lt(nb, _rand(nb, 0.0, 1.0, pid, nb.add(seed, 5)), g.socket('GlowShare'))
    fade = nb.sub(1.0, nb.map_range(nb.sub(y, g.socket('Near')), nb.mul(g.socket('Fade'), 0.6), g.socket('Fade'),
                                    0.0, 1.0))
    glow = nb.mul(nb.mul(nb.add(nb.madd(lvl, g.socket('BandGlow'), g.socket('Rest')), nb.mul(hit, g.socket('HitGlow'))),
                         _dropg(nb, g, C)), fade)
    pts = nb.store(nb.store(pts, 'mx_glow', nb.mul(glow, gl_on)), 'mx_glowing', gl_on)
    pts = nb.store(pts, 'mx_tint', _rand(nb, 0.0, 1.0, pid, nb.add(seed, 6)))
    pts = _store_all(nb, pts, nb.clamp(nb.madd(lvl, 0.6, nb.mul(hit, 0.6)), 0.0, 1.5), 0.0,
                     nb.clamp(nb.div(nb.sub(y, g.socket('Near')), L)), hit)
    tb = g.socket('Tumble')
    rot = _euler_rot(nb, nb.mul(_rand(nb, 0.0, 1.0, pid, nb.add(seed, 7)), tb),
                     nb.mul(_rand(nb, 0.0, 1.0, pid, nb.add(seed, 8)), tb),
                     nb.mul(_rand(nb, 0.0, 1.0, pid, nb.add(seed, 9)), tb))
    # (v37: the music turns them - every kick a turn round each one's own axis (the kicks' running total, so it eases
    # on and never runs back), their own slow spin, and a rock with their band)
    axis = nb.vmath('NORMALIZE', nb.node('FunctionNodeRandomValue', props={'data_type': 'FLOAT_VECTOR'},
                                         inputs={'Min': (-1.0, -1.0, -1.0), 'Max': (1.0, 1.0, 1.0), 'ID': pid,
                                                 'Seed': nb.add(seed, 18)}).outputs['Value'])
    kacc = C.chan_at('ch_kick_acc', C.frame)
    sgn = nb.math('SIGN', _rand(nb, -1.0, 1.0, pid, nb.add(seed, 19)))
    # (v38, round 11: "timing seems off from the music" - the slow spin and a rock on a clock of its own: now a turn
    # snapped on each beat and a rock that kicks on the beat and falls back before the next)
    bturn = nb.mul(_stepped(nb, bclk, g.socket('BeatSnap')), g.socket('BeatTurn'))
    ang = nb.mul(nb.add(nb.add(nb.mul(kacc, g.socket('KickSpin')), bturn),
                        nb.mul(tsec_, nb.mul(g.socket('Spin'), _rand(nb, 0.4, 1.0, pid, nb.add(seed, 20))))),
                 nb.mul(sgn, TAU))
    bph = nb.sub(bclk, nb.math('FLOOR', bclk))
    rock = nb.math('POWER', nb.sub(1.0, bph), 3.0)
    ang = nb.add(ang, nb.mul(nb.mul(lvl, g.socket('BandRock')), rock))
    spin_r = nb.node('FunctionNodeAxisAngleToRotation', {'Axis': axis, 'Angle': ang}).outputs[0]
    rot = nb.node('FunctionNodeRotateRotation', {'Rotation': rot, 'Rotate By': spin_r}).outputs[0]
    kit = _to_instance(nb, _prop_kit(nb))
    props = _inst(nb, pts, kit, rot=rot, scale=g.socket('PropScale'), pick=True,
                  idx=nb.float_to_int(_rand(nb, 0.0, 9.999, pid, nb.add(seed, 10))))
    # the floor: his tiles (photos of floor textures), flown with the corridor
    fw = nb.add(W0, nb.sub(NL, 1.0))
    floor = nb.node('GeometryNodeMeshGrid', {'Size X': fw, 'Size Y': nb.add(L, 6.0), 'Vertices X': 2,
                                             'Vertices Y': 2}).outputs['Mesh']
    floor = nb.node('GeometryNodeTransform', {'Geometry': floor, 'Translation': nb.xyz(
        0.0, nb.add(g.socket('Near'), nb.mul(L, 0.5)), g.socket('FloorZ'))}).outputs[0]
    fx_, fy_, _fz = nb.sep(nb.position())
    tl = nb.math('MAXIMUM', g.socket('Tile'), 0.05)
    floor = _storev(nb, floor, 'mx_tile', nb.xyz(nb.div(fx_, tl), nb.div(nb.add(fy_, trav), tl), 0.0))
    floor = nb.store(floor, 'mx_part', 1.0)
    floor = _keep(nb, floor, _gt(nb, g.socket('Floor'), 0.5))
    props = _join(nb, props, floor)
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': props, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _defaults(g, t)
    return t


# ------------------------------------------------------------------------------------ MX LightBurst
def build_light_burst():
    t = new_tree('MX LightBurst')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum (unused)', 'The hits that swell the burst', 'The waveform (unused)')
    g.panel('Burst')
    g.inp('Light At', 'VECTOR', (0.0, 30.0, 0.9), subtype='TRANSLATION', key='LAt', description='Where the light '
          'bursts (Cinematic Cookie: 30 m off, just above the horizon)')
    g.inp('Burst', 'FLOAT', 0.3, 0.0, 10.0, description='Its glow between the hits (Cinematic Cookie keys 0.25 -> 1 -> '
          '0.35)')
    g.inp('Kick Burst', 'FLOAT', 0.7, 0.0, 10.0, key='KickBurst', description='How much the kick swells it')
    g.inp('Bass Burst', 'FLOAT', 0.4, 0.0, 10.0, key='BassBurst', description='How much the bass swells it')
    g.inp('Drop Burst', 'FLOAT', 0.6, 0.0, 10.0, key='DropBurst', description='How much more in the drop')
    g.inp('Core Size', 'FLOAT', 6.0, 0.1, 100.0, subtype='DISTANCE', key='CoreSize')
    g.inp('Core Glow', 'FLOAT', 42.0, 0.0, 1000.0, key='CoreGlow')
    g.panel('Smoke')
    g.inp('Cards', 'INT', 11, 1, 64, description='Smoke cards across the light (Cinematic Cookie: 11)')
    g.inp('Card Size', 'FLOAT', 31.0, 1.0, 500.0, subtype='DISTANCE', key='CardSize')
    g.inp('Roll', 'FLOAT', 0.006, 0.0, 1.0, description='How fast the smoke rolls (per frame; Cinematic Cookie: 1.5 '
          'over 240 frames)')
    g.inp('Bass Roll', 'FLOAT', 1.0, 0.0, 10.0, key='BassRoll', description='How much faster on the bass')
    g.inp('Snare Tear', 'FLOAT', 0.12, 0.0, 1.0, key='Tear', description='How far the snare tears the smoke open')
    g.inp('Breathe', 'FLOAT', 0.12, 0.0, 2.0, description='How much the cards swell with the bass')
    g.panel('Floor & Dust')
    g.inp('Floor', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', description='The black mirror floor')
    g.inp('Floor Height', 'FLOAT', -1.2, -100.0, 100.0, subtype='DISTANCE', key='FloorZ')
    g.inp('Dust', 'INT', 30, 0, 5000, description='Motes drifting near the camera (bokeh)')
    g.inp('Dust Glow', 'FLOAT', 0.7, 0.0, 100.0, key='DustGlow')
    _glow_inputs(g, hit=1.0, rest=0.4, band=0.0)
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Burst: the smoke lit by the light it rolls round, the core, the floor')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    seed = g.socket('Seed')
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    snare = nb.math('MINIMUM', _smooth(nb, C, 'ch_snare'), 1.5)
    bass = _bass_avg(nb, C)
    drop = _smooth(nb, C, 'ch_drop')
    hit = _hitnow(nb, g, C, react)
    burst = nb.add(nb.add(g.socket('Burst'), nb.mul(kick, g.socket('KickBurst'))),
                   nb.add(nb.mul(nb.math('MINIMUM', bass, 1.5), g.socket('BassBurst')), nb.mul(drop, g.socket('DropBurst'))))
    roll = nb.mul(nb.mul(C.frame, g.socket('Roll')), nb.madd(nb.math('MINIMUM', bass, 1.5), g.socket('BassRoll'), 1.0))
    lx, ly, lz = nb.sep(g.socket('LAt'))
    # the cards: planes facing the camera, strewn round the light
    nc = g.socket('Cards')
    cards = nb.node('GeometryNodeMeshGrid', {'Size X': 2.0, 'Size Y': 2.0, 'Vertices X': 2,
                                             'Vertices Y': 2}).outputs['Mesh']
    cards = _storev(nb, cards, 'mx_cuv', nb.vmath('ADD', nb.vmath('SCALE', nb.position(), scale=0.5), (0.5, 0.5, 0.0)))
    cp = _pts(nb, nc)
    i = nb.index()
    cy_ = nb.add(nb.add(ly, -12.0), nb.mul(nb.div(nb.add(i, _rand(nb, 0.0, 1.0, i, nb.add(seed, 1))), nc), 24.0))
    cx_ = nb.add(lx, _rand(nb, -11.0, 11.0, i, nb.add(seed, 2)))
    cz_ = nb.add(lz, _rand(nb, -1.6, 4.0, i, nb.add(seed, 3)))
    cp = _setpos(nb, cp, pos=nb.xyz(cx_, cy_, cz_))
    s = nb.mul(nb.mul(g.socket('CardSize'), _rand(nb, 0.65, 1.35, i, nb.add(seed, 4))),
               nb.madd(nb.math('MINIMUM', bass, 1.5), g.socket('Breathe'), 1.0))
    sc = nb.xyz(nb.mul(s, 0.5), nb.mul(nb.mul(s, 0.5), _rand(nb, 0.45, 0.7, i, nb.add(seed, 5))), 1.0)
    rot = _euler_rot(nb, math.pi / 2.0, _rand(nb, -0.25, 0.25, i, nb.add(seed, 6)), 0.0)
    cp = nb.store(cp, 'mx_card', _rand(nb, 0.0, 100.0, i, nb.add(seed, 7)))
    smoke = _realize(nb, _inst(nb, cp, cards, rot=rot, scale=sc))
    smoke = nb.store(smoke, 'mx_part', 0.0)
    nb.next_col()
    # the core: a glow card at the light, the burst's heart
    core = nb.node('GeometryNodeMeshGrid', {'Size X': 2.0, 'Size Y': 2.0, 'Vertices X': 2,
                                            'Vertices Y': 2}).outputs['Mesh']
    core = _storev(nb, core, 'mx_cuv', nb.vmath('ADD', nb.vmath('SCALE', nb.position(), scale=0.5), (0.5, 0.5, 0.0)))
    core = nb.node('GeometryNodeTransform', {'Geometry': core, 'Translation': g.socket('LAt'),
                                             'Rotation': (math.pi / 2.0, 0.0, 0.0),
                                             'Scale': nb.xyz(g.socket('CoreSize'), g.socket('CoreSize'), 1.0)}).outputs[0]
    core = nb.store(nb.store(core, 'mx_part', 1.0), 'mx_card', 0.0)
    # the floor: a black mirror
    fl = nb.node('GeometryNodeMeshGrid', {'Size X': 400.0, 'Size Y': 400.0, 'Vertices X': 2,
                                          'Vertices Y': 2}).outputs['Mesh']
    fl = nb.node('GeometryNodeTransform', {'Geometry': fl, 'Translation': nb.xyz(0.0, 150.0, g.socket('FloorZ'))}).outputs[0]
    fl = _keep(nb, fl, _gt(nb, g.socket('Floor'), 0.5))
    fl = nb.store(nb.store(fl, 'mx_part', 2.0), 'mx_card', 0.0)
    # the dust: motes near the camera, flaring a little on the hits
    nd = g.socket('Dust')
    dp = _pts(nb, nd)
    j = nb.index()
    tsec = nb.div(C.frame, g.socket('FPS'))
    ph = _rand(nb, 0.0, TAU, j, nb.add(seed, 8))
    dpos = nb.xyz(nb.add(_rand(nb, -2.6, 2.6, j, nb.add(seed, 9)), nb.mul(nb.math('SINE', nb.madd(tsec, 0.11, ph)), 0.3)),
                  _rand(nb, 2.2, 8.0, j, nb.add(seed, 10)),
                  nb.add(_rand(nb, -0.7, 1.2, j, nb.add(seed, 11)), nb.mul(nb.math('SINE', nb.madd(tsec, 0.07, ph)), 0.2)))
    dp = _setpos(nb, dp, pos=dpos)
    dp = nb.node('GeometryNodeSetPointRadius', {'Points': dp, 'Radius': _rand(nb, 0.008, 0.02, j,
                                                                                  nb.add(seed, 12))}).outputs[0]
    dp = nb.store(nb.store(dp, 'mx_part', 3.0), 'mx_card', 0.0)
    dp = nb.store(dp, 'mx_glow', nb.mul(g.socket('DustGlow'), nb.madd(hit, g.socket('HitGlow'), g.socket('Rest'))))
    geo = _join(nb, smoke, core, fl)
    geo = nb.store(geo, 'mx_glow', burst)
    geo = _join(nb, geo, dp)
    # what the smoke shader reads: the light's place, the roll, the burst, the tear
    geo = _storev(nb, geo, 'mx_core', nb.xyz(roll, burst, nb.mul(snare, g.socket('Tear'))))
    geo = _storev(nb, geo, 'mx_light', g.socket('LAt'))
    geo = _store_all(nb, geo, nb.clamp(nb.mul(burst, 0.5), 0.0, 1.5), 0.0, 0.0, kick)
    geo = nb.store(geo, 'mx_coreglow', nb.mul(g.socket('CoreGlow'), burst))
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _defaults(g, t)
    return t



# ------------------------------------------------------------------------------------ MX LineWorld
def build_line_world():
    t = new_tree('MX LineWorld')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: each rib its band', 'The hits that race down the corridor as light',
                   'The waveform (unused)')
    g.panel('Corridor')
    g.inp('Width', 'FLOAT', 4.0, 0.5, 50.0, subtype='DISTANCE', description='(Cinematic Cookie: 4 m by 3.2 m, a rib '
          'every 1.1 m)')
    g.inp('Height', 'FLOAT', 3.2, 0.5, 50.0, subtype='DISTANCE')
    g.inp('Rib Every', 'FLOAT', 1.1, 0.2, 20.0, subtype='DISTANCE', key='Rib')
    g.inp('Ribs', 'INT', 36, 2, 400, description='Ribs in view down the corridor')
    g.inp('Near End', 'FLOAT', -2.0, -100.0, 100.0, subtype='DISTANCE', key='Near')
    g.inp('Windows', 'FLOAT', 0.6, 0.0, 1.0, subtype='FACTOR', description='The share of bays with a window frame on '
          'a wall')
    g.inp('Crates', 'FLOAT', 0.5, 0.0, 1.0, subtype='FACTOR', description='The share of bays with a crate')
    g.inp('Twist', 'FLOAT', 640.0, -5000.0, 5000.0, description='Degrees the corridor twists over Twist Length (his '
          'Simple Deform: 640 over 64 m)')
    g.inp('Twist Length', 'FLOAT', 64.0, 1.0, 1000.0, subtype='DISTANCE', key='TwistLen')
    g.inp('Bass Twist', 'FLOAT', 0.15, 0.0, 4.0, key='BassTwist', description='How much the bass twists it further '
          '(the bass of the last two seconds: it breathes)')
    g.inp('Roll per Beat', 'FLOAT', 0.0, -180.0, 180.0, key='Roll', description='Degrees the view rolls each beat (a '
          'steady turn)')
    g.inp('Line', 'FLOAT', 0.007, 0.0005, 0.2, subtype='DISTANCE', description='The lines\' thickness')
    g.inp('Solid', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', description='1: the shapes black, hiding the lines '
          'behind them (his Sobel lines); 0: every line shows (his wireframe variant)')
    g.panel('Lens')
    _lens_inputs(g, mode=1, lens=14.0, fov=180.0)
    g.panel('Light')
    _light_inputs(g, 25.0, 2.0, 0.6, 'How fast a hit races down the corridor (metres a second)')
    _band_inputs(g, band=0.8)
    _flight_inputs(g, 1.6, 'metres', 'How fast you fly down the corridor')
    g.inp('Fade (m)', 'FLOAT', 34.0, 1.0, 1000.0, key='Fade')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Line Art: the lines pure light, the shapes black')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    seed = g.socket('Seed')
    W, H, rb = g.socket('Width'), g.socket('Height'), g.socket('Rib')
    hw, hh = nb.mul(W, 0.5), nb.mul(H, 0.5)
    trav = _travel(nb, g, C)
    tr = nb.div(trav, rb)
    fl = nb.math('FLOOR', tr)
    fr = nb.sub(tr, fl)
    NP = 21
    nr = g.socket('Ribs')
    pts = _pts(nb, _imul(nb, nr, NP))
    i = nb.index()
    k = nb.math('FLOOR', nb.div(i, float(NP)))
    pa = nb.float_to_int(nb.math('FLOORED_MODULO', i, float(NP)))
    y = nb.madd(nb.sub(k, fr), rb, g.socket('Near'))                       # (the rib)
    yb = nb.add(y, nb.mul(rb, 0.5))                                       # (the bay after it)
    bid = nb.float_to_int(nb.add(k, fl))

    def rnd(lo, hi, n_):
        return _rand(nb, lo, hi, bid, nb.add(seed, n_))
    rows = []

    def row(pos, size, keep=1.0, turn=0.0):
        rows.append((pos, size, keep, turn))
    # the rib: bars round the corridor, the corners chamfered
    row(nb.xyz(0.0, y, nb.sub(hh, 0.04)), nb.xyz(nb.sub(W, 0.9), 0.18, 0.08))
    row(nb.xyz(0.0, y, nb.sub(0.04, hh)), nb.xyz(nb.sub(W, 0.9), 0.18, 0.08))
    for sg in (-1.0, 1.0):
        row(nb.xyz(nb.mul(nb.sub(hw, 0.04), sg), y, 0.0), nb.xyz(0.08, 0.18, nb.sub(H, 0.9)))
    for sx in (-1.0, 1.0):
        for sz in (-1.0, 1.0):
            row(nb.xyz(nb.mul(nb.sub(hw, 0.225), sx), y, nb.mul(nb.sub(hh, 0.225), sz)), nb.xyz(0.64, 0.18, 0.08),
                1.0, -sx * sz * math.pi / 4.0)
    # the bay: a window frame on each wall (some), floor slats, a light box in the ceiling, a crate (some)
    for n_, sg in ((1, -1.0), (2, 1.0)):
        on = _lt(nb, rnd(0.0, 1.0, n_), g.socket('Windows'))
        xw = nb.mul(nb.sub(hw, 0.05), sg)
        for dz in (-0.67, 0.67):
            row(nb.xyz(xw, yb, dz), nb.xyz(0.06, 0.68, 0.06), on)
        for dy in (-0.34, 0.34):
            row(nb.xyz(xw, nb.add(yb, dy), 0.0), nb.xyz(0.06, 0.06, 1.34), on)
    for dy in (-0.3, 0.0, 0.3):
        row(nb.xyz(0.0, nb.add(yb, dy), nb.add(nb.mul(hh, -1.0), 0.08)), nb.xyz(nb.sub(W, 0.56), 0.06, 0.04))
    row(nb.xyz(0.0, yb, nb.sub(hh, 0.1)), nb.xyz(0.5, 0.6, 0.1))
    cs = rnd(0.35, 0.8, 3)
    csg = nb.math('SIGN', rnd(-1.0, 1.0, 4))
    row(nb.xyz(nb.mul(nb.sub(hw, nb.add(nb.mul(cs, 0.5), 0.12)), csg), yb, nb.add(nb.mul(hh, -1.0), nb.mul(cs, 0.5))),
        nb.xyz(cs, cs, cs), _lt(nb, rnd(0.0, 1.0, 5), g.socket('Crates')), rnd(-0.3, 0.3, 6))
    assert len(rows) == NP, len(rows)
    pos = nb.index_switch(pa, [r[0] for r in rows], data_type='VECTOR')
    size = nb.index_switch(pa, [r[1] for r in rows], data_type='VECTOR')
    keep = nb.index_switch(pa, [r[2] for r in rows])
    turn = nb.index_switch(pa, [r[3] for r in rows])
    pts = _setpos(nb, pts, pos=pos)
    # the light: each rib its band, every hit racing down the corridor, fading into the depth
    _d, tt, ft = _moment(nb, g, C, y)
    hit = _hits(nb, g, C, react, ft)
    band = nb.mul(nb.math('FRACT', nb.mul(nb.add(k, fl), 0.137)), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.6))
    lvl = _lvl(nb, g, _spec_t(nb, C, src, ft, band))
    fade = nb.sub(1.0, nb.map_range(nb.sub(y, g.socket('Near')), nb.mul(g.socket('Fade'), 0.5), g.socket('Fade'),
                                    0.0, 1.0))
    glow = nb.mul(nb.mul(nb.add(nb.madd(lvl, g.socket('BandGlow'), g.socket('Rest')), nb.mul(hit, g.socket('HitGlow'))),
                         _dropg(nb, g, C)), fade)
    pts = nb.store(pts, 'mxl_sz', size, data_type='FLOAT_VECTOR')
    pts = nb.store(nb.store(pts, 'mxl_rt', turn), 'mx_glow', glow)
    pts = _store_all(nb, pts, nb.clamp(nb.madd(lvl, 0.6, nb.mul(hit, 0.6)), 0.0, 1.5), 0.0,
                     nb.clamp(nb.div(nb.sub(y, g.socket('Near')), g.socket('Fade'))), hit)
    pts = _keep(nb, pts, _gt(nb, keep, 0.5))
    cube = nb.node('GeometryNodeMeshCube', {'Size': (1.0, 1.0, 1.0)}).outputs['Mesh']
    boxes = _realize(nb, _inst(nb, pts, cube, rot=_euler_rot(nb, 0.0, nb.named('mxl_rt'), 0.0),
                               scale=nb.named('mxl_sz', 'FLOAT_VECTOR')))
    boxes = _drop_attr(nb, boxes, 'mxl_sz', 'mxl_rt')
    nb.next_col()
    # the lines: every edge of every shape, fine enough to bend through the lens
    cv = nb.node('GeometryNodeMeshToCurve', {'Mesh': boxes}).outputs[0]
    rs = nb.node('GeometryNodeResampleCurve', {'Curve': cv})
    try:
        rs.inputs['Mode'].default_value = 'Length'
    except Exception:
        rs.mode = 'LENGTH'
    nb.set(rs, 'Length', 0.25)
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 3, 'Radius': g.socket('Line')}).outputs['Curve']
    lines = nb.node('GeometryNodeCurveToMesh', {'Curve': rs.outputs[0], 'Profile Curve': prof,
                                                'Fill Caps': False}).outputs[0]
    lines = nb.store(lines, 'mx_part', 0.0)
    solid = nb.node('GeometryNodeSubdivideMesh', {'Mesh': boxes, 'Level': 2}).outputs[0]
    solid = nb.store(nb.store(solid, 'mx_part', 1.0), 'mx_glow', 0.0)
    solid = _keep(nb, solid, _gt(nb, g.socket('Solid'), 0.5))
    geo = _join(nb, lines, solid)
    # the twist round the corridor's axis (fixed to the corridor: you fly through it) and the roll on the beat
    px, py, pz = nb.sep(nb.position())
    # (v37, round 10 on the line worlds: "motion is super jittery" - the twist breathed with the bass of the last
    # half second, and far down the corridor a frame's change in it swung the walls round by degrees: now the bass of
    # the last two seconds, weighted to now; the roll a steady turn instead of a step on each beat)
    bass = _bass_slow(nb, C, 2.0, 16)
    # (v38, round 11: "still some jitter, looks like the spins maybe counteract each other" - the bass scaled the
    # whole twist, travelled distance and all, so after a minute of flight a tiny change in the bass swung the
    # corridor round by degrees against the steady roll: now the corridor's own twist is fixed to it, and the bass
    # only bends it further ahead of you, from nothing at the camera)
    tw = nb.mul(g.socket('Twist'), math.pi / 180.0)
    bend = nb.mul(nb.mul(tw, nb.mul(nb.math('MINIMUM', bass, 1.5), g.socket('BassTwist'))),
                  nb.div(nb.math('MAXIMUM', py, 0.0), g.socket('TwistLen')))
    roll = nb.mul(nb.mul(_smooth(nb, C, 'ch_beat'), g.socket('Roll')), math.pi / 180.0)
    ang = nb.add(nb.add(nb.mul(tw, nb.div(nb.add(py, trav), g.socket('TwistLen'))), bend), roll)
    rx, rz = _rot_xy(nb, px, pz, ang)
    geo = _setpos(nb, geo, pos=nb.xyz(rx, py, rz))
    geo = _lens_warp(nb, g, geo)
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _defaults(g, t)
    return t


# ------------------------------------------------------------------------------------ MX PointScan
def build_point_scan():
    t = new_tree('MX PointScan')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: the dots\' glimmer by height', 'The hits that fling the streaks further',
                   'The waveform (unused)')
    g.panel('Scan')
    g.inp('Points', 'INT', 50000, 100, 1000000, description='Dots on the scan (Cinematic Cookie: density 50 000)')
    g.inp('Dot Size', 'FLOAT', 0.0034, 0.0001, 0.1, subtype='DISTANCE', key='Dot', description='(his: 0.27 .. 0.40 '
          'x 0.01)')
    g.inp('Scale', 'FLOAT', 1.0, 0.05, 20.0, description='The bust\'s size (about 0.6 m tall at 1)')
    g.inp('Your Object', 'OBJECT', key='YourObj', description='v37 (round 10: "is it possible for users to be able '
          'to drag any obj/3d mesh to use this effect on?"): any mesh as the scan instead of the bust - drop a 3D '
          'file on the viewport, load one with the button below, or pick an object. It is fitted into the bust\'s '
          'place, each dot its colour (the file\'s own, from its colours or its picture)')
    g.inp('Object Colour', 'COLOR', (0.72, 0.74, 0.78, 1.0), key='ObjCol', description='The dots\' colour on your '
          'object when it brings none of its own')
    g.panel('Streaks')
    g.inp('Stream Share', 'FLOAT', 0.35, 0.0, 1.0, subtype='FACTOR', key='Share', description='The share of the dots '
          'flung into streaks (his ramp: only what is under its black part moves)')
    g.inp('Bass Share', 'FLOAT', 0.3, 0.0, 2.0, key='BassShare', description='How much more the bass flings')
    g.inp('Strength', 'FLOAT', 1.2, 0.0, 20.0, description='How far they are flung (his: x 2.99)')
    g.inp('Kick Fling', 'FLOAT', 0.8, 0.0, 10.0, key='KickFling', description='How much further on the kick')
    g.inp('Noise Scale', 'FLOAT', 60.0, 0.1, 500.0, key='NScale', description='The fling noise\'s scale: higher, '
          'finer streaks (his: 5, raised \'for the scattered look\')')
    g.inp('Mask Scale', 'FLOAT', 5.0, 0.1, 100.0, key='MScale', description='The mask noise\'s (his: 4D, scale 5, '
          'detail 15)')
    g.inp('Mask Drift', 'FLOAT', 0.05, 0.0, 5.0, key='Drift', description='How fast the mask moves over the bust '
          '(per second)')
    g.inp('Snare Re-roll', 'FLOAT', 0.4, 0.0, 10.0, key='Reroll', description='How far each snare moves the mask on '
          '(a new set of streaks)')
    g.inp('Direction', 'INT', 0, 0, 2, description='The way they are flung: 0 sideways (his), 1 up like embers (his '
          'Combine XYZ on Z), 2 toward you')
    g.panel('Light')
    _glow_inputs(g, hit=0.4, rest=1.0, band=0.3)
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Scan Dots: each dot the scan\'s own colour, shadeless')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    seed = g.socket('Seed')
    N = g.socket('Points')
    pts = _pts(nb, N)
    i = nb.index()
    r0 = _rand(nb, 0.0, 1.0, i, nb.add(seed, 1))
    a_ = _rand(nb, 0.0, TAU, i, nb.add(seed, 2))
    b_ = _rand(nb, 0.0, 1.0, i, nb.add(seed, 3))
    ca, sa = nb.math('COSINE', a_), nb.math('SINE', a_)
    # the bust, a stand-in for his scan: a head (ellipsoid), a neck, shoulders and chest (a tube narrowing to the
    # neck); a share of the dots to each by its size
    head = _lt(nb, r0, 0.3)
    neck = _and(nb, nb.compare('GREATER_EQUAL', r0, 0.3), _lt(nb, r0, 0.37))
    cz = nb.sub(nb.mul(b_, 2.0), 1.0)                                # (uniform on the sphere: z, angle)
    cr = nb.math('SQRT', nb.math('MAXIMUM', nb.sub(1.0, _sq(nb, cz)), 0.0))
    hpos = nb.xyz(nb.mul(nb.mul(cr, ca), 0.085), nb.mul(nb.mul(cr, sa), 0.1), nb.madd(cz, 0.115, 0.30))
    npos = nb.xyz(nb.mul(ca, 0.05), nb.add(nb.mul(sa, 0.05), 0.01), nb.madd(b_, 0.1, 0.13))
    hgt = b_                                                          # (the torso: up its height, round it)
    sh = nb.map_range(hgt, 0.72, 1.0, 1.0, 0.3, interp='SMOOTHSTEP')
    tpos = nb.xyz(nb.mul(nb.mul(ca, 0.2), sh), nb.mul(nb.mul(sa, 0.11), sh), nb.madd(hgt, 0.37, -0.26))
    base = nb.switch('VECTOR', head, nb.switch('VECTOR', neck, tpos, npos), hpos)
    base = nb.vmath('SCALE', base, scale=g.socket('Scale'))
    # its colours: skin, dark hair on the back and top of the head, the eyes and mouth, a striped shirt
    lx, ly, lz = nb.sep(nb.switch('VECTOR', head, nb.switch('VECTOR', neck, tpos, npos), hpos))
    skin = (0.78, 0.6, 0.5)
    hair_m = _and(nb, head, nb.math('MAXIMUM', _gt(nb, lz, 0.37), _gt(nb, ly, 0.02)))
    eye_m = _and(nb, head, nb.math('MAXIMUM', _ell(nb, lx, lz, 0.03, 0.315, 0.014, 0.01),
                                   _ell(nb, lx, lz, -0.03, 0.315, 0.014, 0.01)), _lt(nb, ly, -0.06))
    mouth_m = _and(nb, head, _ell(nb, lx, lz, 0.0, 0.262, 0.022, 0.008), _lt(nb, ly, -0.06))
    stripe = _lt(nb, nb.math('FRACT', nb.div(lz, 0.05)), 0.5)
    shirt = nb.mixv(stripe, (0.82, 0.82, 0.8), (0.03, 0.03, 0.035))
    col = nb.switch('VECTOR', nb.math('MAXIMUM', head, neck), shirt, skin)
    col = _mixc(nb, hair_m, col, (0.1, 0.07, 0.05))
    col = _mixc(nb, eye_m, col, (0.03, 0.03, 0.03))
    col = _mixc(nb, mouth_m, col, (0.6, 0.15, 0.15))
    col = nb.vmath('SCALE', col, scale=_rand(nb, 0.82, 1.1, i, nb.add(seed, 4)))
    pts = _setpos(nb, pts, pos=base)
    pts = _storev(nb, pts, 'mx_col', col)
    pts = nb.store(pts, 'mxs_h', b_)
    nb.next_col()
    # v37: your object instead - its surface sprinkled with as many dots, fitted into the shot (its biggest side
    # 0.42 m, centred where the camera looks: the bust's face), each dot its corner's colour
    oi = nb.node('GeometryNodeObjectInfo', props={'transform_space': 'RELATIVE'},
                 inputs={'Object': g.socket('YourObj'), 'As Instance': False})
    om = _realize(nb, oi.outputs['Geometry'])
    nf = nb.node('GeometryNodeAttributeDomainSize', props={'component': 'MESH'}, inputs={'Geometry': om})
    has = _gt(nb, nf.outputs['Face Count'], 0.5)
    area = nb.node('GeometryNodeAttributeStatistic', props={'data_type': 'FLOAT', 'domain': 'FACE'},
                   inputs={'Geometry': om, 'Attribute': nb.node('GeometryNodeInputMeshFaceArea').outputs[0]})
    dens = nb.div(N, nb.math('MAXIMUM', area.outputs['Sum'], 1e-6))
    op_ = nb.node('GeometryNodeDistributePointsOnFaces', props={'distribute_method': 'RANDOM'},
                  inputs={'Mesh': om, 'Density': dens, 'Seed': seed}).outputs['Points']
    bb = nb.node('GeometryNodeBoundBox', {'Geometry': om})
    bmn, bmx = bb.outputs['Min'], bb.outputs['Max']
    bdx, bdy, bdz = nb.sep(nb.vmath('SUBTRACT', bmx, bmn))
    fit = nb.mul(nb.div(0.42, nb.math('MAXIMUM', nb.math('MAXIMUM', bdx, bdy), nb.math('MAXIMUM', bdz, 1e-6))),
                 g.socket('Scale'))
    octr = nb.vmath('SCALE', nb.vmath('ADD', bmn, bmx), scale=0.5)
    op_ = _setpos(nb, op_, pos=nb.vmath('ADD', nb.vmath('SCALE', nb.vmath('SUBTRACT', nb.position(), octr), scale=fit),
                                        nb.xyz(0.0, 0.0, nb.mul(0.25, g.socket('Scale')))))
    ocol = g.socket('ObjCol')
    for an in ('Col', 'Color', 'mx_model_col'):                     # (the last found wins: Mixxer's bake first)
        na = nb.node('GeometryNodeInputNamedAttribute', props={'data_type': 'FLOAT_COLOR'}, inputs={'Name': an})
        ocol = nb.switch('RGBA', na.outputs['Exists'], ocol, na.outputs['Attribute'])
    op_ = _storev(nb, op_, 'mx_col', nb.vmath('SCALE', ocol, scale=_rand(nb, 0.85, 1.08, i, nb.add(seed, 4))))
    ohz = nb.math('MAXIMUM', nb.mul(bdz, fit), 1e-6)                  # (its height share, as the bust's dots have)
    op_ = nb.store(op_, 'mxs_h', nb.clamp(nb.div(nb.sub(nb.sep(nb.position())[2], nb.sub(
        nb.mul(0.25, g.socket('Scale')), nb.mul(ohz, 0.5))), ohz)))
    pts = nb.switch('GEOMETRY', has, pts, op_)
    nb.next_col()
    # the streaks: a fine noise flings the dots (both ways), only where a slow 4D mask is under its threshold
    bass = _bass_avg(nb, C)
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    tsec = nb.div(C.frame, g.socket('FPS'))
    hit = _hitnow(nb, g, C, react)
    share = nb.clamp(nb.madd(nb.math('MINIMUM', bass, 1.5), g.socket('BassShare'), g.socket('Share')))
    thr = nb.add(0.32, nb.mul(share, 0.36))                          # (the noise's share under thr ~ share)
    beat_n = nb.math('FLOOR', _smooth(nb, C, 'ch_beat'))
    w = nb.add(nb.add(1.18, nb.mul(tsec, g.socket('Drift'))), nb.mul(nb.math('FLOOR', nb.mul(beat_n, 0.5)),
                                                                      g.socket('Reroll')))
    mask = _noise(nb, nb.vmath('SCALE', nb.position(), scale=nb.div(1.0, g.socket('Scale'))), g.socket('MScale'),
                  5.0, 0.7, w=w).outputs['Fac']
    moves = _lt(nb, mask, thr)
    fn = nb.sub(nb.mul(_noise(nb, nb.position(), g.socket('NScale'), 2.0).outputs['Fac'], 2.0), 1.0)
    amt = nb.mul(nb.mul(fn, nb.mul(g.socket('Strength'), nb.madd(kick, g.socket('KickFling'), 1.0))), moves)
    dirn = nb.index_switch(nb.float_to_int(g.socket('Direction')), [nb.xyz(1.0, 0.0, 0.0), nb.xyz(0.0, 0.0, 1.0),
                                                                     nb.xyz(0.0, -1.0, 0.0)], data_type='VECTOR')
    # (sideways both ways, his; up and toward you one way only)
    amt_d = nb.switch('FLOAT', nb.compare('EQUAL', g.socket('Direction'), 0.0), nb.math('ABSOLUTE', amt), amt)
    off = nb.vmath('SCALE', dirn, scale=amt_d)
    pts = nb.store(pts, 'mx_moves', moves)
    pts = _setpos(nb, pts, offset=off)
    pts = nb.node('GeometryNodeSetPointRadius', {'Points': pts, 'Radius': nb.mul(
        _rand(nb, 0.27, 0.4, i, nb.add(seed, 5)), nb.mul(g.socket('Dot'), 2.94))}).outputs[0]
    hsh = nb.named('mxs_h')
    lvl = _lvl(nb, g, C.spec_at(src, C.frame, nb.mul(hsh, nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.6))))
    glow = nb.mul(nb.add(nb.madd(lvl, g.socket('BandGlow'), g.socket('Rest')), nb.mul(hit, g.socket('HitGlow'))),
                  _dropg(nb, g, C))
    pts = nb.store(nb.store(pts, 'mx_glow', glow), 'mx_part', 0.0)
    pts = _store_all(nb, pts, nb.clamp(nb.madd(lvl, 0.6, nb.mul(hit, 0.4))), 0.0, hsh, hit)
    pts = _drop_attr(nb, pts, 'mxs_h')
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': pts, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _defaults(g, t)
    return t


# ------------------------------------------------------------------------------------ MX WireTangle
def build_wire_tangle():
    t = new_tree('MX WireTangle')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: each bundle its band', 'The hits the first light flares on',
                   'The waveform (unused)')
    g.panel('Wires')
    g.inp('Layout', 'INT', 0, 0, 2, description='v37 (round 10): 0 bundles strewn round the camera (his dark sci-fi '
          'abstract); 1 tufts grown up off lumpy mounds below you (his Lens Distortion shot); 2 a tube of wires all '
          'round you, sliding along it (his panorama: the camera inside the tangle)')
    g.inp('Bundles', 'INT', 11, 1, 64, description='Hair bundles round the camera (Cinematic Cookie: 9 to 11 '
          'duplicated, twisted meshes)')
    g.inp('Wires', 'INT', 160, 1, 5000, description='Wires a bundle (his: 250 to 1000 hairs, converted to ribbons)')
    g.inp('Segments', 'INT', 16, 3, 128)     # (v55: to 128 - the panorama presets are built with 70, and the slider
                                             # stopped at 64: touching it dropped them there)
    g.inp('Wire Length', 'FLOAT', 4.0, 0.1, 50.0, subtype='DISTANCE', key='WLen')
    g.inp('Spread', 'FLOAT', 1.1, 0.0, 20.0, subtype='DISTANCE', description='How far round the camera the bundles\' '
          'roots are strewn')
    g.inp('Root Size', 'FLOAT', 0.4, 0.01, 10.0, subtype='DISTANCE', key='RootSize', description='Each bundle\'s '
          'emitter (his plane: 0.4 .. 0.75 m)')
    g.inp('Root Clear', 'FLOAT', 0.6, 0.0, 20.0, subtype='DISTANCE', key='RootClear', description='How far from the '
          'camera every bundle\'s roots are kept')
    g.inp('Turbulence', 'FLOAT', 1.2, 0.0, 20.0, description='How far the turbulence bends them (his Turbulence: '
          'strength 7.67, size 0.525)')
    g.inp('Turbulence Size', 'FLOAT', 0.6, 0.01, 20.0, subtype='DISTANCE', key='TurbSize')
    g.inp('Flow', 'FLOAT', 0.08, 0.0, 5.0, description='How fast they writhe')
    g.inp('Bass Twist', 'FLOAT', 0.8, 0.0, 10.0, key='BassTwist')
    g.inp('Spin', 'FLOAT', 0.02, -2.0, 2.0, description='The tangle\'s slow turn (turns per bar)')
    g.inp('Thickness', 'FLOAT', 0.004, 0.0001, 0.2, subtype='DISTANCE')
    g.inp('Lens Thin', 'FLOAT', 0.8, 0.0, 20.0, subtype='DISTANCE', key='LensThin', description='Within this of the '
          'camera a wire thins with its distance (so one brushing the lens stays a fine line)')
    g.inp('Fray', 'FLOAT', 0.0, 0.0, 4.0, description='How far a bundle\'s wires spread apart toward their tips '
          '(0: a rope narrowing to its tip; his hair-grown tufts fray)')
    g.panel('Mounds & Tube')
    g.inp('Ground', 'FLOAT', -1.1, -50.0, 50.0, subtype='DISTANCE', description='Layout 1: the mounds\' feet, under '
          'the camera')
    g.inp('Mound', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', description='Layout 1: the lumpy mounds the tufts grow '
          'from, shown')
    g.inp('Tube Radius', 'FLOAT', 1.4, 0.1, 50.0, subtype='DISTANCE', key='TubeR', description='Layout 2: the '
          'tube\'s radius round you')
    g.inp('Slide', 'FLOAT', 0.5, -20.0, 20.0, description='Layout 2: how fast the wires\' turns slide along the '
          'tube (metres a second)')
    g.inp('Kick Slide', 'FLOAT', 0.6, -20.0, 20.0, key='KickSlide', description='Layout 2: how far each kick slides '
          'them on (metres; it never runs back)')
    g.panel('Lights')
    g.inp('Light A At', 'VECTOR', (-0.6, 0.9, 0.3), subtype='TRANSLATION', key='LA', description='His red light (or '
          'the lavender one): its place')
    g.inp('Light A', 'FLOAT', 6.0, 0.0, 1000.0, key='LAW', description='Its strength (flaring on the hits)')
    g.inp('Light B At', 'VECTOR', (0.8, -0.7, -0.2), subtype='TRANSLATION', key='LB', description='His blue light: '
          'its place (0 strength: none)')
    g.inp('Light B', 'FLOAT', 6.0, 0.0, 1000.0, key='LBW', description='Its strength (flaring on the snare)')
    g.inp('Light Reach', 'FLOAT', 1.2, 0.01, 50.0, subtype='DISTANCE', key='Reach', description='How far their light '
          'reaches before falling off')
    g.inp('Light Rest', 'FLOAT', 0.45, 0.0, 4.0, key='LRest', description='Their light between the hits')
    g.inp('Wire Glow', 'FLOAT', 0.04, 0.0, 10.0, key='WireGlow', description='A faint white glow of their own')
    g.panel('Lens')
    _lens_inputs(g, mode=2, lens=10.5, fov=360.0)
    _band_inputs(g, band=0.6)
    g.inp('Snare Hits', 'FLOAT', 1.0, 0.0, 4.0, key='Snare')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Wires: white wires lit only by the two coloured lights')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    seed = g.socket('Seed')
    K = g.socket('Segments')
    NW = _imul(nb, g.socket('Bundles'), g.socket('Wires'))
    pts = _pts(nb, _imul(nb, NW, K))
    i = nb.index()
    h = nb.math('FLOOR', nb.div(i, K))
    s = nb.div(nb.math('FLOORED_MODULO', i, K), nb.sub(K, 1.0))
    b = nb.math('FLOOR', nb.div(h, g.socket('Wires')))
    bid, hid = nb.float_to_int(b), nb.float_to_int(h)
    lay = g.socket('Layout')
    Mc, _Mi, _f, _sn = _cam_rel(nb)
    cpos = _xp(nb, (0.0, 0.0, 0.0), Mc)
    cx, cy, cz = nb.sep(cpos)
    # each bundle: an emitter somewhere round the camera, facing a random way
    def rb(lo, hi, n_):
        return _rand(nb, lo, hi, bid, nb.add(seed, n_))
    za = rb(-1.0, 1.0, 1)
    aa = rb(0.0, TAU, 2)
    ra = nb.math('SQRT', nb.math('MAXIMUM', nb.sub(1.0, _sq(nb, za)), 0.0))
    nrm0 = nb.xyz(nb.mul(ra, nb.math('COSINE', aa)), nb.mul(ra, nb.math('SINE', aa)), za)
    em0 = nb.vmath('SCALE', nb.xyz(rb(-1.0, 1.0, 3), rb(-1.0, 1.0, 4), rb(-1.0, 1.0, 5)), scale=g.socket('Spread'))
    # (no bundle rooted on the lens: its wires would burst out of one point across the panorama)
    em0 = nb.vmath('ADD', em0, nb.vmath('SCALE', nb.vmath('NORMALIZE', em0), scale=g.socket('RootClear')))
    # (v37 layout 1: his Lens Distortion shot - tufts grown up off lumpy mounds on the ground below the camera, leaning
    # a little, the wires fraying apart as they rise)
    dist = nb.mul(g.socket('Spread'), rb(0.7, 1.7, 21))
    gz = nb.add(cz, g.socket('Ground'))
    em1 = nb.xyz(nb.madd(dist, nb.math('COSINE', aa), cx), nb.madd(dist, nb.math('SINE', aa), cy), gz)
    nrm1 = nb.vmath('NORMALIZE', nb.xyz(rb(-0.4, 0.4, 22), rb(-0.4, 0.4, 23), 1.0))
    is1 = nb.compare('EQUAL', lay, 1.0)
    is2 = nb.compare('EQUAL', lay, 2.0)
    em = nb.switch('VECTOR', is1, em0, em1)
    nrm = nb.switch('VECTOR', is1, nrm0, nrm1)
    t1 = nb.vmath('NORMALIZE', nb.vmath('CROSS_PRODUCT', nrm, nb.xyz(0.31, 0.53, 0.79)))
    t2 = nb.vmath('CROSS_PRODUCT', nrm, t1)
    rs_ = nb.mul(g.socket('RootSize'), nb.switch('FLOAT', is1, 1.0, 1.7))
    u1, u2 = _rand(nb, -0.5, 0.5, hid, nb.add(seed, 6)), _rand(nb, -0.5, 0.5, hid, nb.add(seed, 7))
    own = nb.vmath('ADD', nb.vmath('SCALE', t1, scale=nb.mul(u1, rs_)), nb.vmath('SCALE', t2, scale=nb.mul(u2, rs_)))
    ln = nb.mul(g.socket('WLen'), nb.switch('FLOAT', is1, _rand(nb, 0.85, 1.0, hid, nb.add(seed, 8)),
                                            _rand(nb, 0.35, 1.0, hid, nb.add(seed, 8))))
    tsec = nb.div(C.frame, g.socket('FPS'))
    bass = _bass_avg(nb, C)
    # (round 10 build: his hair clumps - every wire of a bundle follows the bundle's one curving centreline, the
    # turbulence read there, so the bundle bends as one rope; each wire keeps its place in the root patch, the patch
    # narrowing along the length - or fraying apart (Fray) - and wanders a little of its own)
    arc = nb.mul(s, ln)
    centre = nb.vmath('ADD', em, nb.vmath('SCALE', nrm, scale=arc))
    tsz = nb.div(1.0, nb.math('MAXIMUM', g.socket('TurbSize'), 0.01))
    w_ = nb.mul(tsec, g.socket('Flow'))
    nz = _noise(nb, nb.vmath('SCALE', centre, scale=tsz), 1.0, 1.0, 0.5, w=nb.add(w_, nb.mul(b, 3.7)))
    amp = nb.mul(nb.madd(nb.math('MINIMUM', bass, 1.5), g.socket('BassTwist'), g.socket('Turbulence')),
                 nb.mul(_sq(nb, s), ln))
    bent = nb.vmath('ADD', centre, nb.vmath('SCALE', nb.vmath('SUBTRACT', nz.outputs['Color'], (0.5, 0.5, 0.5)),
                                            scale=nb.mul(amp, 2.0)))
    fray = g.socket('Fray')
    nz2 = _noise(nb, nb.vmath('SCALE', nb.vmath('ADD', centre, nb.vmath('SCALE', own, scale=3.0)),
                              scale=nb.mul(tsz, nb.switch('FLOAT', is1, 4.0, 1.6))), 1.0,
                 nb.switch('FLOAT', is1, 1.0, 0.0), 0.5, w=nb.add(w_, 7.1))       # (layout 1: smoother wisps)
    wob = nb.vmath('SCALE', nb.vmath('SUBTRACT', nz2.outputs['Color'], (0.5, 0.5, 0.5)),
                   scale=nb.mul(nb.mul(nb.mul(rs_, 0.5), s), nb.madd(fray, 3.0, 1.0)))
    # (layout 1: each wire rooted on its mound's hump, so the tuft rises out of a lumpy body)
    rr = nb.math('MINIMUM', nb.mul(nb.add(_sq(nb, u1), _sq(nb, u2)), 4.0), 1.0)
    hump = nb.mul(nb.mul(rs_, 0.38), nb.math('SQRT', nb.sub(1.0, rr)))
    hump = nb.switch('FLOAT', is1, 0.0, hump)
    pos = nb.vmath('ADD', bent, nb.vmath('ADD', nb.vmath('SCALE', own, scale=nb.madd(s, nb.madd(fray, 1.6, -0.55),
                                                                                      1.0)), wob))
    pos = nb.vmath('ADD', pos, nb.vmath('SCALE', nrm, scale=hump))
    # (v37 layout 2: his panorama - the camera inside a tube of wires running past it: each bundle a rope along the
    # tube at its own angle and radius, its turns sliding along it (faster on the bass), the whole tube turning slowly
    # about the vertical, so the picture pans across the panorama)
    th = nb.add(rb(0.0, TAU, 31), nb.mul(u1, nb.div(g.socket('RootSize'), g.socket('TubeR'))))
    rad = nb.mul(g.socket('TubeR'), nb.add(rb(0.8, 1.35, 32), nb.mul(u2, 0.25)))
    yv = nb.mul(nb.sub(s, 0.5), g.socket('WLen'))
    # (its axis the camera's heading, level: the tube's far end is the middle of the panorama)
    fwd = nb.node('FunctionNodeTransformDirection', {'Direction': (0.0, 0.0, -1.0), 'Transform': Mc}).outputs[0]
    fx_, fy_, _fz = nb.sep(fwd)
    yaw = nb.math('ARCTAN2', fx_, fy_)
    slide = nb.madd(tsec, g.socket('Slide'), nb.mul(C.chan_at('ch_kick_acc', C.frame), g.socket('KickSlide')))
    q = nb.xyz(nb.mul(th, 1.7), nb.mul(nb.sub(yv, slide), tsz), nb.mul(b, 0.71))
    nzt = _noise(nb, q, 0.6, 1.0, 0.5, w=nb.add(w_, nb.mul(b, 1.9)))
    tamp = nb.mul(nb.madd(nb.math('MINIMUM', bass, 1.5), g.socket('BassTwist'), g.socket('Turbulence')), 0.55)
    off = nb.vmath('SCALE', nb.vmath('SUBTRACT', nzt.outputs['Color'], (0.5, 0.5, 0.5)), scale=nb.mul(tamp, 2.0))
    ox, _oy, oz = nb.sep(off)
    r2 = nb.add(rad, nb.mul(ox, 0.6))
    th2 = nb.add(th, nb.div(oz, nb.math('MAXIMUM', rad, 0.1)))
    tx_, ty_ = _rot_xy(nb, nb.mul(r2, nb.math('COSINE', th2)), yv, nb.mul(yaw, -1.0))
    pos2 = nb.xyz(nb.add(tx_, cx), nb.add(ty_, cy), nb.madd(r2, nb.math('SINE', th2), cz))
    pos2 = nb.vmath('ADD', pos2, nb.vmath('SCALE', wob, scale=0.5))
    pos = nb.switch('VECTOR', is2, pos, pos2)
    barc = _smooth(nb, C, 'ch_bar')
    px, py, pz = nb.sep(nb.vmath('SUBTRACT', pos, nb.switch('VECTOR', is2, (0.0, 0.0, 0.0), nb.xyz(cx, cy, 0.0))))
    sx, sy = _rot_xy(nb, px, py, nb.mul(nb.mul(barc, g.socket('Spin')), TAU))
    pos = nb.vmath('ADD', nb.xyz(sx, sy, pz), nb.switch('VECTOR', is2, (0.0, 0.0, 0.0), nb.xyz(cx, cy, 0.0)))
    pts = _setpos(nb, pts, pos=pos)
    band = nb.mul(nb.math('FRACT', nb.mul(b, 0.137)), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.7))
    lvl = _lvl(nb, g, C.spec_at(src, C.frame, band))
    pts = nb.store(pts, 'mxw_lvl', lvl)
    # (a wire brushing the lens would fill a panorama: within Lens Thin of the camera it thins with the distance,
    # so every wire stays a fine line on the frame)
    dcam = nb.vmath('DISTANCE', nb.position(), cpos)
    thin = nb.clamp(nb.div(dcam, nb.math('MAXIMUM', g.socket('LensThin'), 0.001)), 0.04, 1.0)
    pts = nb.store(pts, 'mx_th', nb.mul(nb.mul(g.socket('Thickness'), nb.madd(s, -0.6, 1.0)), thin))
    wires = _drop_attr(nb, _tubes(nb, pts, hid, radius_attr='mx_th', res=3), 'mx_th')
    # (layout 1: the mounds themselves - a lumpy squashed ball under each tuft, lit by the same lights)
    mp = _pts(nb, g.socket('Bundles'))
    j = nb.index()
    jid = nb.float_to_int(j)
    ja = _rand(nb, 0.0, TAU, jid, nb.add(seed, 2))
    jd = nb.mul(g.socket('Spread'), _rand(nb, 0.7, 1.7, jid, nb.add(seed, 21)))
    mx_, my_ = _rot_xy(nb, nb.madd(jd, nb.math('COSINE', ja), cx), nb.madd(jd, nb.math('SINE', ja), cy),
                       nb.mul(nb.mul(barc, g.socket('Spin')), TAU))      # (turned with the tufts)
    mp = _setpos(nb, mp, pos=nb.xyz(mx_, my_, gz))
    ball = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': 4}).outputs['Mesh']
    mr = nb.mul(g.socket('RootSize'), 1.8)
    mounds = _realize(nb, _inst(nb, mp, ball, scale=nb.xyz(nb.mul(mr, _rand(nb, 0.8, 1.4, jid, nb.add(seed, 24))),
                                                           nb.mul(mr, _rand(nb, 0.8, 1.4, jid, nb.add(seed, 25))),
                                                           nb.mul(mr, 0.4))))
    mn = _noise(nb, nb.vmath('SCALE', nb.position(), scale=2.2), 1.0, 6.0, 0.62, w=nb.mul(w_, 0.3))
    mounds = _setpos(nb, mounds, offset=nb.vmath('SCALE', nb.node('GeometryNodeInputNormal').outputs[0],
                                                  scale=nb.mul(nb.sub(mn.outputs['Fac'], 0.45), nb.mul(mr, 0.9))))
    # (each mound dimmer than its wires, darkening into the black at its foot: it rises out of the dark)
    _mx, _my, mz = nb.sep(nb.position())
    mounds = nb.store(mounds, 'mxw_dim', nb.sub(1.0, nb.mul(0.22, nb.map_range(mz, gz, nb.madd(mr, 0.32, gz), 0.0, 1.0,
                                                                               interp='SMOOTHSTEP'))))
    mounds = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': mounds}).outputs[0]
    mounds = _keep(nb, mounds, nb.mul(is1, nb.compare('GREATER_THAN', g.socket('Mound'), 0.5)))
    wires = _join(nb, wires, mounds)
    nb.next_col()
    # the light, worked out where the wires really are (before the lens bends them): two points falling off with
    # distance, the wires facing them lit more (his subsurface white glows round them)
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    hit = _hitnow(nb, g, C, react)
    snare = nb.math('MINIMUM', _smooth(nb, C, 'ch_snare'), 1.5)
    nrm_ = nb.node('GeometryNodeInputNormal').outputs[0]

    def lamp(at, Wk, ch):
        d = nb.vmath('SUBTRACT', at, nb.position())
        dd = nb.vmath('DOT_PRODUCT', d, d)
        fall = nb.div(1.0, nb.add(1.0, nb.div(dd, _sq(nb, g.socket('Reach')))))
        face = nb.madd(nb.math('MAXIMUM', nb.vmath('DOT_PRODUCT', nrm_, nb.vmath('NORMALIZE', d)), 0.0), 0.65, 0.35)
        return nb.mul(nb.mul(fall, face), nb.mul(g.socket(Wk), nb.add(g.socket('LRest'), ch)))
    dropg = _dropg(nb, g, C)
    dim = nb.sub(1.0, nb.named('mxw_dim'))                 # (the mounds' bodies a fifth as bright as the wires)
    # (layout 1: the first light glows inside each mound - the one nearest - so every tuft is lit from its roots)
    near = nb.node('GeometryNodeSampleNearest', {'Geometry': mp, 'Sample Position': nb.position()}).outputs[0]
    mc = nb.sample_index(mp, nb.position(), near, data_type='FLOAT_VECTOR')
    la_at = nb.switch('VECTOR', is1, g.socket('LA'), nb.vmath('ADD', mc, nb.xyz(0.0, 0.0, nb.mul(mr, 0.15))))
    la = nb.mul(nb.mul(lamp(la_at, 'LAW', hit), dropg), dim)
    lb = nb.mul(nb.mul(lamp(g.socket('LB'), 'LBW', snare), dropg), dim)
    wires = nb.store(nb.store(wires, 'mx_la', la), 'mx_lb', lb)
    wires = nb.store(wires, 'mx_glow', nb.mul(g.socket('WireGlow'), nb.madd(nb.named('mxw_lvl'), g.socket('BandGlow'),
                                                                              1.0)))
    wires = _store_all(nb, wires, nb.clamp(nb.add(nb.mul(kick, 0.5), nb.mul(nb.named('mxw_lvl'), 0.5))), 0.0, 0.0,
                       kick)
    wires = nb.store(_drop_attr(nb, wires, 'mxw_lvl', 'mxw_dim'), 'mx_part', 0.0)
    wires = _lens_warp(nb, g, wires)
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': wires, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _defaults(g, t)
    return t

BUILDERS = {'MX MemorySmear': build_memory_smear, 'MX MemorySea': build_memory_sea,
            'MX MemoryScatter': build_memory_scatter, 'MX LightBurst': build_light_burst,
            'MX LineWorld': build_line_world, 'MX PointScan': build_point_scan, 'MX WireTangle': build_wire_tangle}
for _n, _b in BUILDERS.items():
    _b.version = V37_CHANGED.get(_n, V36_VERSION)
