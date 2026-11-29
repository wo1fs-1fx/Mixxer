"""v29: Ducky 3D's tunnels as geometry-node visualizers whose light the music drives down them - part a. The camera
sits inside each one; its structure flies past at a constant speed locked to the tempo (so many tiles a beat; Ease 1
is an even glide, higher a surge on each beat) and wraps, the far end fading into the dark. Each is a delay line, the
Cable Throat's way: the light d metres past where it is born (Light From, just ahead of the lens) shows the music of
d / Light Speed seconds ago, so every hit is born as light at the front on the frame of the hit and races away into
the depth, several pulses in flight at once in a busy part. The line is worked out once a frame on a row of slots (one
every half metre, the channels read between their baked frames) and every part of the tunnel reads its depth off it.
Each reads the baked song like groups.py's (plays, scrubs and renders exactly, nothing running at render time) and
stores mx_val / mx_age (how deep its light is) / mx_u / mx_kick / mx_glow, so it wears any Surface.

  MX LatticeTunnel  Ducky 3D's organic lattice tunnel (8onoVpDKfDY): his modifier stack run once in Python when the
                    group is built - an open tube displaced by a cloud noise, Decimate Planar into big cells, Wireframe,
                    Smooth, cut to half a tile and mirrored so it repeats - two dark bony tubes, and between them his
                    super-thin displaced wire grid that carries the light: every hit is a jolt of the waveform's peak
                    racing along its struts into the depth, a share of the struts carrying it (more in the drop), a
                    dim glow on every strut between hits; the bass swells the webs
  MX StreakTunnel   Ducky 3D's streak tunnel (-Eli_Au3ao8): a dark metal tube whose walls carry hard-edged streaks (his
                    stretched Chebychev Voronoi, in the Streak Tunnel surface) flowing slowly toward the camera, each
                    streak's light the music of the moment its depth stands for - blue the bass, white the hits (each
                    lays more of them), orange the snare, the hats widening the white, the drop filling the walls -
                    inside it a decayed wire lattice and ring ribs of dark metal that catch their reflections, a blue
                    disc far down that flares as the light lands
  MX Hyperspace     Ducky 3D's light-speed jump (7SryYK0fYv8): thin streaks on the inside of a tube (his 2000 a tile,
                    thinned on this wider one), all parallel to the flight so they converge on the vanishing point; each
                    glows with the peaks of its band at the moment its depth stands for (lows at the bottom), every hit
                    adds a ring of light flying away down them, the hats turn more of them white, the intensity
                    stretches them into the jump and the drop brightens them and speeds the flight; a soft glow at the
                    vanishing point
"""
import math

import bpy
import numpy as np

from .groups import REACT_CHANNELS, SPEC_SOURCES, WAVE_SOURCES, Ctx, _join, _menu_default, data_inputs
from .groups_art import _rand
from .groups_v26 import _mirror_band, _stepped
from .groups_v28c import _acc, _wn
from .nodes import NB, Iface, new_tree

V29A_VERSION = 3          # v31: the Lattice Tunnel's Beat Twist and Kick Twist (the whole lattice wrung on the
                          # beat); Hyperspace's Bolts (lightning: jagged, re-struck and flashing on the hit); v32: its
                          # streaks keep mx_q (the surface's dashes)
TAU = 2 * math.pi
SLOTS, SLOT = 256, 0.5            # the delay line: a slot every half metre (x Size), 128 m deep


# ------------------------------------------------------------------------------------ shared: clocks, the delay line
def _smooth(nb, C, name):
    """A channel between frames (the frames either side mixed by the fraction, as AUDIO_CTRL's linear keys)."""
    return _at_ft(nb, C, name, C.frame)


def _at_ft(nb, C, name, ft, sock=False):
    """A channel at a fractional song frame: the baked frames on either side mixed (build_throat's chan_t)."""
    f0 = nb.math('FLOOR', ft)
    at = C.chan_at_s if sock else C.chan_at
    return nb.mixf(nb.sub(ft, f0), at(name, f0), at(name, nb.add(f0, 1.0)))


def _field_ft(nb, C, field, ft):
    """A field of the channels' mesh (a running sum) at a fractional song frame."""
    f0 = nb.math('FLOOR', ft)

    def at(f):
        return nb.sample_index(C.chan, field, nb.float_to_int(C.clamp_frame(f)))
    return nb.mixf(nb.sub(ft, f0), at(f0), at(nb.add(f0, 1.0)))


def _peak(nb, C, wsrc, tt):
    """The waveform's peak (|w| over 16 ms) at song time tt (s): its envelope."""
    peak = None
    for dt in (-0.008, -0.004, 0.0, 0.004, 0.008):
        w = nb.math('ABSOLUTE', C.wave_at(wsrc, nb.add(tt, dt)))
        peak = w if peak is None else nb.math('MAXIMUM', peak, w)
    return peak


def _flight(g, speed, desc):
    g.panel('Flight')
    g.inp('Speed (tiles per beat)', 'FLOAT', speed, -8.0, 8.0, key='Speed', description=desc)
    g.inp('Ease', 'FLOAT', 1.0, 1.0, 8.0, description='1: an even glide at the speed of the beat (the default); '
          'higher: a surge on each beat, then a hold (the Cable Throat\'s)')


def _light_inputs(g, speed, fade):
    g.inp('Light Speed', 'FLOAT', speed, 1.0, 5000.0, key='LSpeed', description='How fast the light races into the '
          'depth (m/s): what is d metres past where it is born shows the music of d / speed seconds ago')
    g.inp('Light From', 'FLOAT', 5.0, -1000.0, 1000.0, subtype='DISTANCE', key='From', description='Where the light is '
          'born, along the tunnel (just ahead of the lens): everything nearer shows the moment itself')
    g.inp('Fade (m)', 'FLOAT', fade, 1.0, 2000.0, subtype='DISTANCE', key='Fade', description='How deep the light '
          'reaches before it has faded into the dark (the far end, where the tunnel wraps)')


def _travel(nb, g, C):
    """Tiles flown: Speed x the beat clock (eased: floor(b) + 1 - (1 - fract(b))^Ease; Ease 1 is the beat itself)."""
    return nb.mul(_stepped(nb, _smooth(nb, C, 'ch_beat'), g.socket('Ease')), g.socket('Speed'))


def _slots(nb, count, start, length, travel):
    """count points down the axis, k at y = start + (k - fract(travel)) x length, each storing the number of the
    tile it carries (mx_tile = floor(travel) + k: a tile keeps it while it flies, so what is random on it stays)."""
    fl = nb.math('FLOOR', travel)
    k = nb.index()
    y = nb.madd(nb.sub(k, nb.sub(travel, fl)), length, start)
    pts = nb.node('GeometryNodePoints', {'Count': count, 'Position': nb.xyz(0.0, y, 0.0), 'Radius': 0.01})
    return nb.store(pts.outputs[0], 'mx_tile', nb.add(k, fl))


def _tiles(nb, g, length, lo, behind=4.0):
    """How many tiles, and where the first one sits, so that what flies past always reaches from `behind` metres
    behind where the light is born to past Fade (a tile's content runs from lo x length to (lo + 1) x length about
    its slot): the near end stays behind the lens and the far end is dark when a tile wraps. -> (count, start)"""
    start = nb.sub(nb.sub(g.socket('From'), behind), nb.mul(length, lo))
    n = nb.add(nb.math('CEIL', nb.div(nb.add(g.socket('Fade'), behind), length)), 1.0)
    return nb.float_to_int(n), start


def _line(nb, g, C, step, fields):
    """The delay line: SLOTS points, slot k standing for the depth k x step past where the light is born and holding
    the music of k x step / Light Speed seconds ago. fields(ft) -> {attribute: its value at song frame ft}."""
    pts = nb.node('GeometryNodePoints', {'Count': SLOTS, 'Radius': 0.01}).outputs[0]
    d = nb.mul(nb.index(), step)
    ft = nb.sub(C.frame, nb.div(nb.mul(d, g.socket('FPS')), g.socket('LSpeed')))
    for name, val in fields(ft).items():
        pts = nb.store(pts, name, val)
    return pts


def _read(nb, line, name, d, step):
    """What the line holds at depth d (m): the slots on either side mixed."""
    f = nb.clamp(nb.div(d, step), 0.0, SLOTS - 1.001)
    f0 = nb.math('FLOOR', f)
    a = nb.sample_index(line, nb.named(name), nb.float_to_int(f0))
    b = nb.sample_index(line, nb.named(name), nb.float_to_int(nb.add(f0, 1.0)))
    return nb.mixf(nb.sub(f, f0), a, b)


def _depth(nb, g):
    """How far past where the light is born a point is (0 nearer)."""
    _x, y, _z = nb.sep(nb.position())
    return nb.math('MAXIMUM', nb.sub(y, g.socket('From')), 0.0)


def _fade(nb, g, d, start=0.55):
    """1 near, smoothly 0 by Fade: the far end is dark before the tunnel wraps."""
    return nb.sub(1.0, nb.map_range(d, nb.mul(g.socket('Fade'), start), g.socket('Fade'), 0.0, 1.0,
                                    interp='SMOOTHSTEP'))


def _angle01(nb):
    """0..1 round the axis (from +X toward +Z)."""
    x, _y, z = nb.sep(nb.position())
    return nb.madd(nb.math('ARCTAN2', z, x), 1.0 / TAU, 0.5)


def _drop(nb, geo, *names):
    for a in names:
        geo = nb.node('GeometryNodeRemoveAttribute', {'Geometry': geo, 'Name': a}).outputs[0]
    return geo


def _dark(nb, geo, part):
    """The shared attributes on a part that carries no light (dark metal)."""
    for name, v in (('mx_val', 0.0), ('mx_age', 0.0), ('mx_kick', 0.0), ('mx_glow', 0.0), ('mx_part', part)):
        geo = nb.store(geo, name, v)
    return nb.store(geo, 'mx_u', _angle01(nb))


def _circle_y(nb, res, radius):
    """A curve circle round the Y axis (the tunnel's)."""
    c = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': res, 'Radius': radius}).outputs['Curve']
    return nb.node('GeometryNodeTransform', {'Geometry': c, 'Rotation': (math.pi / 2, 0.0, 0.0)}).outputs[0]


def _ring_grid(nb, sides, rows):
    """A grid to bend round the axis (groups_sets_v26a's): sides + 1 columns, `rows` rows. -> (mesh, i, j)"""
    span = rows - 1 if isinstance(rows, (int, float)) else nb.sub(rows, 1.0)
    grid = nb.node('GeometryNodeMeshGrid', {'Size X': float(sides), 'Size Y': span, 'Vertices X': sides + 1,
                                            'Vertices Y': rows})
    px, py, _ = nb.sep(nb.position())
    i = nb.math('ROUND', nb.add(px, sides * 0.5))
    j = nb.math('ROUND', nb.madd(span, 0.5, py) if not isinstance(span, (int, float)) else nb.add(py, span * 0.5))
    return grid.outputs['Mesh'], i, j


def _weld(nb, geo):
    return nb.node('GeometryNodeMergeByDistance', {'Geometry': geo, 'Distance': 0.0005}).outputs[0]


def _sweep(nb, curves, sides, scale, caps=False):
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': sides, 'Radius': 1.0})
    return nb.node('GeometryNodeCurveToMesh', {'Curve': curves, 'Profile Curve': prof.outputs['Curve'],
                                                'Scale': scale, 'Fill Caps': caps}).outputs[0]


# ------------------------------------------------------------------------------------ data objects (built once)
def _mesh_object(name, version, make):
    """A hidden data mesh in Mixxer's data collection (like the song's MX_DATA_* meshes and groups_v28c's traced
    paths), made by make() -> (verts, edges, faces, {attribute: per-vertex values}) the first time and again after a
    newer version. Saved with the file, so playing and rendering run no Python."""
    from .. import bake
    o = bpy.data.objects.get(name)
    if o is not None and o.get('mx_paths_version') == version and o.type == 'MESH' and o.data is not None and \
            len(o.data.vertices):
        bake.hide_data(o)                       # (v56: a file from before has it standing in the view)
        return o
    verts, edges, faces, attrs = make()
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, edges, faces)
    for an, arr in attrs.items():
        a = me.attributes.new(an, 'FLOAT', 'POINT')
        a.data.foreach_set('value', np.ascontiguousarray(arr, dtype=np.float32).ravel())
    me.update()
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


def _data_node(nb, obj):
    n = nb.node('GeometryNodeObjectInfo', props={'transform_space': 'ORIGINAL'}, name='MX Paths')
    nb.set(n, 'Object', obj)
    return n.outputs['Geometry']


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


# ------------------------------------------------------------------------------------ MX LatticeTunnel (Ducky 3D)
# his three tubes x 2 (the inner one round the camera): radius, sides, loop-cut step, displacement, cloud size, the
# planar angle (bigger cells as it grows), wire, smoothing passes; the glowing wire grid has no decimate or smoothing
LATTICE = {'scale': 2.0, 'half': 16.0, 'seed': 7,
           'tubes': ((1.0, 32, 0.2, 0.4, 0.6, 14.0, 0.05, 5), (3.0, 40, 0.45, 0.8, 1.2, 12.0, 0.14, 6)),
           'web': (2.0, 24, 0.5, 0.5, 1.2)}
LATTICE_OBJ = 'MX_DATA_LatticeTunnel'
LATTICE_VERSION = 1
LATTICE_TILE = 2 * LATTICE['half'] * LATTICE['scale']        # 64 m: half a tile and its mirror image


def _lattice_mesh():
    """Ducky 3D's lattice tunnel (his lattice_tunnel, 8onoVpDKfDY), x 2. Each bony tube: an open tube along Y of
    `sides` round and loop cuts every `step` (over the half tile and 1 m either side), its points pushed along the
    normal by his Clouds (one octave of Blender's noise, the cloud size, x the displacement, mid 0.5), Decimate
    Planar (bmesh's dissolve_limit: faces within the angle merge into big cells), Wireframe (even, boundary), his
    Smooth (factor 0.5) the given passes - each junction pulled along its long struts, the bony webs; cut to the
    half tile [0, H] and mirrored about y = 0, so the 2H tile repeats with clean joints (his bisecting Mirror
    modifiers). The glowing wire: his tube of `sides` round and a ring every `step`, displaced the same way, its
    edges (rings and long struts) kept as loose edges - the mirror is in the noise (read at |y|), and its last ring
    is left to the next tile. -> verts, edges, faces, {mx_r0: the tube's own radius, mx_part: 0 inner, 1 outer,
    2 the wire}"""
    import bmesh
    from mathutils import Matrix, Vector, noise
    L = LATTICE
    s, H = L['scale'], L['half'] * L['scale']
    verts, edges, faces, r0s, parts = [], [], [], [], []

    def bump(p, n, size, disp, part):
        o = Vector((L['seed'] * 3.1 + part * 17.3, part * -9.7, L['seed'] * 1.3 + part * 5.9))
        return p + n * (noise.noise(p / size + o, noise_basis='BLENDER') * 0.5 * disp)

    for part, (r, sides, step, disp, size, angle, wire, smooth) in enumerate(L['tubes']):
        r, step, disp, size, wire = r * s, step * s, disp * s, size * s, wire * s
        bm = bmesh.new()
        y0, y1 = -1.0 * s, H + 1.0 * s
        rings = int(round((y1 - y0) / step)) + 1
        rows = []
        for j in range(rings):
            y = y0 + (y1 - y0) * j / (rings - 1)
            row = []
            for i in range(sides):
                a = TAU * i / sides
                n = Vector((math.cos(a), 0.0, math.sin(a)))
                row.append(bm.verts.new(bump(n * r + Vector((0.0, y, 0.0)), n, size, disp, part)))
            rows.append(row)
        for j in range(rings - 1):
            for i in range(sides):
                k = (i + 1) % sides
                bm.faces.new((rows[j][i], rows[j + 1][i], rows[j + 1][k], rows[j][k]))
        bm.normal_update()
        bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(angle), use_dissolve_boundaries=False,
                                 verts=list(bm.verts), edges=list(bm.edges), delimit=set())
        bm.normal_update()
        bmesh.ops.wireframe(bm, faces=list(bm.faces), thickness=wire, offset=0.0, use_replace=True,
                            use_boundary=True, use_even_offset=True, use_relative_offset=False, use_crease=False)
        for _ in range(smooth):
            bmesh.ops.smooth_vert(bm, verts=list(bm.verts), factor=0.5, use_axis_x=True, use_axis_y=True,
                                  use_axis_z=True)
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-5, plane_co=(0.0, 0.0, 0.0), plane_no=(0.0, 1.0, 0.0),
                               clear_inner=True)
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-5, plane_co=(0.0, H, 0.0), plane_no=(0.0, 1.0, 0.0),
                               clear_outer=True)
        geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
        bmesh.ops.mirror(bm, geom=geom, matrix=Matrix.Identity(4), merge_dist=1e-4, axis='Y')
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.verts.index_update()
        b0 = len(verts)
        verts += [tuple(v.co) for v in bm.verts]
        faces += [tuple(b0 + v.index for v in f.verts) for f in bm.faces]
        r0s += [r] * len(bm.verts)
        parts += [float(part)] * len(bm.verts)
        bm.free()
    # the glowing wire grid
    r, sides, step, disp, size = L['web']
    r, step, disp, size = r * s, step * s, disp * s, size * s
    nr = int(round(2 * H / step))
    b0 = len(verts)
    for j in range(nr + 1):
        y = -H + j * step
        for i in range(sides):
            a = TAU * i / sides
            n = Vector((math.cos(a), 0.0, math.sin(a)))
            p = bump(n * r + Vector((0.0, abs(y), 0.0)), n, size, disp, 2)
            verts.append((p.x, y, p.z))
    for j in range(nr + 1):
        for i in range(sides):
            v = b0 + j * sides + i
            if j < nr:
                edges.append((v, b0 + j * sides + (i + 1) % sides))       # the ring (the last one is the next tile's)
                edges.append((v, v + sides))                                # the long strut to the next ring
    r0s += [r] * (len(verts) - b0)
    parts += [2.0] * (len(verts) - b0)
    return verts, edges, faces, {'mx_r0': r0s, 'mx_part': parts}


def lattice_object():
    return _mesh_object(LATTICE_OBJ, LATTICE_VERSION, _lattice_mesh)


def build_lattice_tunnel():
    t = new_tree('MX LatticeTunnel')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Waveform', 'MENU', key='WSource', description="The waveform whose peaks are the light racing down the wire")
    g.inp('React To', 'MENU', key='React', description='The hits that launch the light (the snare launches its own)')
    g.panel('Tunnel')
    g.inp('Size', 'FLOAT', 1.0, 0.1, 10.0, description="How big the tunnel is (1: Ducky 3D's x 2 - the bony tubes 2 "
          'and 6 m from the axis, the glowing wire between them at 4 m; it repeats every 64 m)')
    g.inp('Bass Swell', 'FLOAT', 0.7, 0.0, 4.0, key='Swell', description='How much the bass swells the webs (their '
          'bumps grow with it)')
    g.inp('Wire', 'FLOAT', 0.009, 0.0, 0.5, subtype='DISTANCE', description="The glowing wire's radius (Ducky 3D: "
          'super-thin)')
    g.inp('Wire Sides', 'INT', 4, 3, 12, key='Sides')
    g.inp('Beat Twist', 'FLOAT', 0.0, -180.0, 180.0, key='BTwist', description='v31: the whole lattice wrung round '
          'its axis on the beat, swinging back the other way on the next (degrees for every 10 m of depth: the far '
          'end turns the most)')
    g.inp('Kick Twist', 'FLOAT', 0.0, -180.0, 180.0, key='KTwist', description='v31: how much further every kick '
          'wrings it (degrees for every 10 m)')
    g.inp('Twist Ease', 'FLOAT', 3.0, 1.0, 8.0, key='TwistEase', description='v31: 1: an even swing; higher: a snap '
          'on the beat, then a hold')
    g.panel('Light')
    _light_inputs(g, 180.0, 88.0)
    g.inp('Jolt Gain', 'FLOAT', 1.6, 0.0, 50.0, key='Gain', description="The light of the waveform's peaks on a hit")
    g.inp('Sharpness', 'FLOAT', 2.0, 0.5, 8.0, key='Sharp', description='How short each jolt is: higher, a thinner '
          'ring of light racing away (the hit to this power)')
    g.inp('Snare', 'FLOAT', 0.7, 0.0, 4.0, description='How much the snare launches jolts too (the hits at 1)')
    g.inp('Lit', 'FLOAT', 0.35, 0.0, 1.0, subtype='FACTOR', description="Share of the wire's lines (its long struts "
          'all the way down, and its rings) that carry the jolts')
    g.inp('Drop Lit', 'FLOAT', 0.4, 0.0, 1.0, subtype='FACTOR', key='DropLit', description='How many more of them '
          'carry the jolts in the drop (the drop lights the web as it races down)')
    g.inp('Rest Glow', 'FLOAT', 0.14, 0.0, 2.0, key='Rest', description='The dim glow of the whole wire between the '
          'hits')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow', description='How much brighter the wire is in the drop '
          '(it ignites from the front as the drop starts)')
    _flight(g, 0.0625, 'Tiles the tunnel flies each beat (a tile is 64 m: 0.0625 = 4 m a beat, a tile every four '
            'bars of 4)')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The bony tubes (dark metal) and the glowing wire (mx_part 2): the '
          'Lattice Tunnel surface')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    wsrc = nb.menu_switch(g.socket('WSource'), WAVE_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    fps, S = g.socket('FPS'), g.socket('Size')
    travel = _travel(nb, g, C)
    bass = _smooth(nb, C, 'ch_bass')
    step = nb.mul(S, SLOT)
    nb.next_col()

    def fields(ft):
        hit = nb.clamp(nb.add(_at_ft(nb, C, react, ft, sock=True), nb.mul(_at_ft(nb, C, 'ch_snare', ft),
                                                                       g.socket('Snare'))), 0.0, 1.5)
        peak = _peak(nb, C, wsrc, nb.div(ft, fps))
        jolt = nb.mul(nb.mul(peak, nb.math('POWER', hit, g.socket('Sharp'))), g.socket('Gain'))
        return {'mx_j': jolt, 'mx_h': hit, 'mx_dr': _at_ft(nb, C, 'ch_drop', ft)}
    line = _line(nb, g, C, step, fields)
    nb.next_col()
    # ---- the tile (built once): the bass swells every point's bump off its own tube, scaled by Size
    dat = _data_node(nb, lattice_object())
    px, py, pz = nb.sep(nb.position())
    rr = nb.math('MAXIMUM', nb.math('SQRT', nb.madd(px, px, nb.mul(pz, pz))), 1e-4)
    r0 = nb.named('mx_r0')
    k = nb.div(nb.madd(nb.sub(rr, r0), nb.madd(g.socket('Swell'), bass, 1.0), r0), rr)
    dat = nb.node('GeometryNodeSetPosition', {'Geometry': dat, 'Position': nb.xyz(nb.mul(nb.mul(px, k), S),
                                                                                   nb.mul(py, S),
                                                                                   nb.mul(nb.mul(pz, k), S))})
    web_sel = nb.compare('GREATER_THAN', nb.named('mx_part'), 1.5)
    sep = nb.node('GeometryNodeSeparateGeometry', {'Geometry': dat.outputs[0], 'Selection': web_sel},
                  props={'domain': 'POINT'})
    bony = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': nb.out(sep, 'Inverted'), 'Shade Smooth': True})
    bony = _dark(nb, _drop(nb, bony.outputs[0], 'mx_r0'), nb.named('mx_part'))
    bony = nb.node('GeometryNodeSetMaterial', {'Geometry': bony, 'Material': g.socket('Material')}).outputs[0]
    # the wire: every edge a curve of its own (no point of the grid has two edges); a long strut belongs to its line
    # down the tunnel (by its angle: the same line in every tile), a ring strut to its ring
    web = nb.node('GeometryNodeMeshToCurve', {'Mesh': nb.out(sep, 'Selection')}).outputs[0]
    _tx, ty, _tz = nb.sep(nb.node('GeometryNodeInputTangent').outputs[0])
    lng = nb.compare('GREATER_THAN', nb.math('ABSOLUTE', ty), 0.3)
    wx, wy, wz = nb.sep(nb.position())
    sides, ring = LATTICE['web'][1], LATTICE['web'][2] * LATTICE['scale']
    ia = nb.math('FLOORED_MODULO', nb.math('ROUND', nb.mul(nb.math('ARCTAN2', wz, wx), sides / TAU)), float(sides))
    jr = nb.math('ROUND', nb.div(wy, nb.mul(S, ring)))
    web = nb.store(nb.store(web, 'mx_line', nb.switch('FLOAT', lng, nb.add(jr, 1000.0), ia)), 'mx_long', lng)
    nb.next_col()
    tile = nb.mul(S, LATTICE_TILE)
    n_tiles, start = _tiles(nb, g, tile, -0.5)
    pts = _slots(nb, n_tiles, start, tile, travel)
    bony = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': bony}).outputs[0]
    web = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': web}).outputs[0]
    web = nb.node('GeometryNodeRealizeInstances', {'Geometry': web}).outputs[0]
    _x, cy, _z = nb.sep(nb.position())          # (on the curve domain: its middle) - past the fade it is dark
    far = nb.compare('GREATER_THAN', cy, nb.add(g.socket('From'), nb.add(g.socket('Fade'), 2.0)))
    web = nb.node('GeometryNodeDeleteGeometry', {'Geometry': web, 'Selection': far},
                  props={'domain': 'CURVE'}).outputs[0]
    nb.next_col()
    # ---- the light on the wire: every point reads its depth off the line (stored in stages: a field is worked out
    # again for every node that reads it)
    d = _depth(nb, g)
    web = nb.store(web, 'mx_d', d)
    dd = nb.named('mx_d')
    for nm in ('mx_j', 'mx_h', 'mx_dr'):
        web = nb.store(web, nm, _read(nb, line, nm, dd, step))
    # a line's randoms: which lines carry the jolts and how brightly (a ring is new in every tile)
    r1, r2, r3 = _wn(nb, nb.named('mx_line'), nb.mul(nb.named('mx_tile'), nb.sub(1.0, nb.named('mx_long'))), 0.37,
                     0.5)
    dr = nb.named('mx_dr')
    carry = nb.clamp(nb.madd(nb.sub(nb.madd(dr, g.socket('DropLit'), g.socket('Lit')), r2), 12.0, 0.5))
    jolt = nb.mul(nb.mul(nb.named('mx_j'), carry), nb.madd(r1, 0.6, 0.6))         # each line a little its own
    rest = nb.mul(g.socket('Rest'), nb.madd(r3, 0.3, 0.85))
    web = nb.store(web, 'mx_val', nb.mul(nb.add(rest, jolt), nb.madd(dr, g.socket('DropGlow'), 1.0)))
    web = nb.store(web, 'mx_kick', nb.mul(nb.named('mx_h'), carry))
    web = nb.store(web, 'mx_glow', _fade(nb, g, dd))
    web = nb.store(web, 'mx_age', nb.clamp(nb.div(dd, g.socket('Fade'))))
    web = nb.store(nb.store(web, 'mx_u', _angle01(nb)), 'mx_part', 2.0)
    web = _drop(nb, web, 'mx_d', 'mx_j', 'mx_h', 'mx_dr', 'mx_line', 'mx_long', 'mx_tile', 'mx_r0')
    web = _sweep(nb, web, g.socket('Sides'), nb.mul(g.socket('Wire'), S))
    web = nb.node('GeometryNodeSetMaterial', {'Geometry': web, 'Material': g.socket('Material')}).outputs[0]
    whole = _join(nb, bony, web)
    # (v31: the twist - every point turned round the axis by its depth x the beat's swing (+1 on one beat, -1 on the
    # next, eased) and the kick; the bony tubes realized for it only when it twists)
    swing = nb.math('COSINE', nb.mul(_stepped(nb, _smooth(nb, C, 'ch_beat'), g.socket('TwistEase')), math.pi))
    kick = _smooth(nb, C, 'ch_kick')
    deg = nb.madd(swing, g.socket('BTwist'), nb.mul(kick, g.socket('KTwist')))
    tx, ty, tz = nb.sep(nb.position())
    ang = nb.mul(nb.mul(deg, math.pi / 180.0), nb.div(nb.sub(ty, g.socket('From')), 10.0))
    ca, sa = nb.math('COSINE', ang), nb.math('SINE', ang)
    twisted = nb.node('GeometryNodeSetPosition', {
        'Geometry': nb.node('GeometryNodeRealizeInstances', {'Geometry': whole}).outputs[0],
        'Position': nb.xyz(nb.sub(nb.mul(tx, ca), nb.mul(tz, sa)), ty, nb.madd(tx, sa, nb.mul(tz, ca)))}).outputs[0]
    on = nb.compare('GREATER_THAN', nb.add(nb.math('ABSOLUTE', g.socket('BTwist')),
                                           nb.math('ABSOLUTE', g.socket('KTwist'))), 0.0)
    nb.link(nb.switch('GEOMETRY', on, whole, twisted), g.out_socket('Geometry'))
    _menu_default(g, 'WSource', 'Mix')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = V29A_VERSION
    return t


# ------------------------------------------------------------------------------------ MX StreakTunnel (Ducky 3D)
def build_streak_tunnel():
    t = new_tree('MX StreakTunnel')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('React To', 'MENU', key='React', description='The hits that light the white streaks')
    g.panel('Tunnel')
    g.inp('Radius', 'FLOAT', 2.5, 0.1, 100.0, subtype='DISTANCE', description="The wall (Ducky 3D's tube x 2.5; the "
          'lattice and the ribs inside it in proportion)')
    g.inp('Tile Length', 'FLOAT', 40.0, 1.0, 1000.0, subtype='DISTANCE', key='Tile', description='The ribs, the '
          'lattice and the wall\'s streaks repeat every tile (Ducky 3D: 16 m x 2.5)')
    g.inp('Ribs', 'INT', 8, 0, 64, description='Ring ribs a tile')
    g.inp('Rib Thickness', 'FLOAT', 0.08, 0.0, 1.0, subtype='DISTANCE', key='RibT', description='Their radius')
    g.inp('Decay', 'FLOAT', 0.5, 0.0, 1.0, subtype='FACTOR', description='How much of the wire lattice is eaten away '
          '(Ducky 3D: 0.5)')
    g.inp('Wire', 'FLOAT', 0.028, 0.0, 0.5, subtype='DISTANCE', description="The lattice's wire (its radius)")
    g.panel('Streaks')
    g.inp('Blue', 'FLOAT', 0.04, 0.0, 1.0, subtype='FACTOR', description='Share of the streaks that are blue and '
          'carry the bass')
    g.inp('White', 'FLOAT', 0.008, 0.0, 1.0, subtype='FACTOR', description='Share that are white-hot and carry the '
          'hits')
    g.inp('Orange', 'FLOAT', 0.01, 0.0, 1.0, subtype='FACTOR', description='Share that are orange and carry the snare')
    g.inp('Hit Streaks', 'FLOAT', 0.035, 0.0, 1.0, subtype='FACTOR', key='HitS', description='How many more white '
          'streaks a hit lays (they race away with its light)')
    g.inp('Snare Streaks', 'FLOAT', 0.04, 0.0, 1.0, subtype='FACTOR', key='SnareS', description='How many more '
          'orange streaks a snare lays')
    g.inp('Hats White', 'FLOAT', 0.02, 0.0, 1.0, subtype='FACTOR', key='HatsW', description='How many more white '
          'streaks a hat lights (a flicker racing away)')
    g.inp('Drop Fill', 'FLOAT', 0.06, 0.0, 1.0, subtype='FACTOR', key='DropFill', description='How many more blue '
          'streaks the drop lights (racing down the walls as it starts)')
    g.panel('Light')
    _light_inputs(g, 160.0, 95.0)
    g.inp('Blue Gain', 'FLOAT', 0.6, 0.0, 20.0, key='GainB', description='How bright the bass makes the blue streaks')
    g.inp('White Gain', 'FLOAT', 0.4, 0.0, 20.0, key='GainW', description='How bright a hit makes the white streaks')
    g.inp('Orange Gain', 'FLOAT', 1.5, 0.0, 20.0, key='GainO', description='How bright the snare makes the orange ones')
    g.inp('Rest Glow', 'FLOAT', 0.1, 0.0, 2.0, key='Rest', description='The dim light of every streak between the '
          'hits')
    g.panel('Beacon')
    g.inp('Beacon At', 'FLOAT', 85.0, 0.0, 2000.0, subtype='DISTANCE', key='BeaconAt', description='How far down '
          'the tunnel the blue disc is (past where the light is born)')
    g.inp('Beacon Size', 'FLOAT', 1.75, 0.0, 100.0, subtype='DISTANCE', key='BeaconR')
    g.inp('Beacon Glow', 'FLOAT', 0.5, 0.0, 50.0, key='BeaconGlow', description='Its light: it flares as each hit\'s '
          'light lands there')
    _flight(g, 0.125, 'Tiles the tunnel flies each beat (a tile is 40 m: 0.125 = 5 m a beat, a tile every two '
            'bars of 4)')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The wall (its streaks), the ribs and lattice (mx_part 1) and the disc '
          '(2): the Streak Tunnel surface')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    R, L = g.socket('Radius'), g.socket('Tile')
    travel = _travel(nb, g, C)
    fr = nb.math('FRACT', travel)
    step = SLOT
    nb.next_col()

    def fields(ft):
        return {'mx_b': _at_ft(nb, C, 'ch_bass', ft), 'mx_h': _at_ft(nb, C, react, ft, sock=True),
                'mx_s': _at_ft(nb, C, 'ch_snare', ft), 'mx_t': _at_ft(nb, C, 'ch_hats', ft),
                'mx_dr': _at_ft(nb, C, 'ch_drop', ft)}
    line = _line(nb, g, C, step, fields)
    nb.next_col()
    # ---- the wall: a tube standing still from just behind the lens to past the fade, a row a metre; its streaks
    # flow toward the camera in the shader (mx_uvw: the tile's own coordinates, scrolled with the flight)
    rows = nb.float_to_int(nb.add(g.socket('Fade'), 16.0))
    mesh, i, j = _ring_grid(nb, 64, rows)
    a = nb.mul(i, TAU / 64.0)
    y = nb.add(nb.sub(g.socket('From'), 6.0), j)
    wall = nb.node('GeometryNodeSetPosition', {'Geometry': mesh, 'Position': nb.xyz(
        nb.mul(R, nb.math('COSINE', a)), y, nb.mul(R, nb.math('SINE', a)))}).outputs[0]
    wall = _weld(nb, wall)
    wall = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': wall, 'Shade Smooth': True}).outputs[0]
    d = _depth(nb, g)
    wall = nb.store(wall, 'mx_d', d)
    dd = nb.named('mx_d')
    for nm in ('mx_b', 'mx_h', 'mx_s', 'mx_t', 'mx_dr'):
        wall = nb.store(wall, nm, _read(nb, line, nm, dd, step))
    wall = nb.store(wall, 'mx_f', _fade(nb, g, dd))
    nb.next_col()
    dr, f_ = nb.named('mx_dr'), nb.named('mx_f')
    rest = g.socket('Rest')
    # each colour's share of the streaks (a hit lays more white ones, the snare orange, the hats flicker the
    # white, the drop fills the walls with blue) and its light
    wall = nb.store(wall, 'mx_sb', nb.madd(dr, g.socket('DropFill'), g.socket('Blue')))
    wall = nb.store(wall, 'mx_sw', nb.add(nb.madd(nb.named('mx_t'), g.socket('HatsW'), g.socket('White')),
                                          nb.mul(nb.named('mx_h'), g.socket('HitS'))))
    wall = nb.store(wall, 'mx_so', nb.add(nb.madd(dr, nb.mul(g.socket('DropFill'), 0.3), g.socket('Orange')),
                                          nb.mul(nb.named('mx_s'), g.socket('SnareS'))))
    wall = nb.store(wall, 'mx_lb', nb.mul(nb.madd(nb.named('mx_b'), g.socket('GainB'), rest), f_))
    wall = nb.store(wall, 'mx_lw', nb.mul(nb.madd(nb.named('mx_h'), g.socket('GainW'), rest), f_))
    wall = nb.store(wall, 'mx_lo', nb.mul(nb.madd(nb.named('mx_s'), g.socket('GainO'), rest), f_))
    px, py, pz = nb.sep(nb.position())          # (round the tube in radii, along it in tiles: his 1 m, 16 m tube)
    wall = nb.store(wall, 'mx_uvw', nb.xyz(nb.div(px, R), nb.add(nb.div(py, L), fr), nb.div(pz, R)),
                    data_type='FLOAT_VECTOR')
    hit = nb.named('mx_h')
    wall = nb.store(wall, 'mx_val', nb.madd(hit, 0.8, nb.mul(nb.named('mx_b'), 0.3)))
    wall = nb.store(wall, 'mx_kick', hit)
    wall = nb.store(wall, 'mx_glow', f_)
    wall = nb.store(wall, 'mx_age', nb.clamp(nb.div(dd, g.socket('Fade'))))
    wall = nb.store(nb.store(wall, 'mx_u', _angle01(nb)), 'mx_part', 0.0)
    wall = _drop(nb, wall, 'mx_d', 'mx_b', 'mx_h', 'mx_s', 'mx_t', 'mx_dr', 'mx_f')
    nb.next_col()
    # ---- a tile of ribs and decayed lattice (dark metal), flying past
    rib_y = nb.mul(nb.sub(nb.div(nb.add(nb.index(), 0.5), nb.math('MAXIMUM', g.socket('Ribs'), 1.0)), 0.5), L)
    ribs = nb.node('GeometryNodePoints', {'Count': g.socket('Ribs'), 'Radius': 0.01,
                                          'Position': nb.xyz(0.0, rib_y, 0.0)}).outputs[0]
    ring = _circle_y(nb, 64, nb.mul(R, 0.76))
    ribs = nb.node('GeometryNodeInstanceOnPoints', {'Points': ribs, 'Instance': ring}).outputs[0]
    ribs = nb.node('GeometryNodeRealizeInstances', {'Geometry': ribs}).outputs[0]
    ribs = _sweep(nb, ribs, 12, g.socket('RibT'))
    ribs = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': ribs, 'Shade Smooth': True}).outputs[0]
    lm, li, lj = _ring_grid(nb, 32, 81)
    la = nb.mul(li, TAU / 32.0)
    ly = nb.mul(nb.sub(nb.div(lj, 80.0), 0.5), L)
    lr = nb.mul(R, 0.84)
    lat = nb.node('GeometryNodeSetPosition', {'Geometry': lm, 'Position': nb.xyz(
        nb.mul(lr, nb.math('COSINE', la)), ly, nb.mul(lr, nb.math('SINE', la)))}).outputs[0]
    lat = _weld(nb, lat)
    # his decay: faces eaten where a noise (scale 1.1 on his 1 m tube, read at |y| so the tile repeats) is low
    qx, qy, qz = nb.sep(nb.position())
    nz = nb.node('ShaderNodeTexNoise', {'Vector': nb.vmath('SCALE', nb.xyz(qx, nb.math('ABSOLUTE', qy), qz),
                                                           scale=nb.div(1.1, R)), 'Scale': 1.0, 'Detail': 2.0})
    lat = nb.node('GeometryNodeDeleteGeometry', {'Geometry': lat, 'Selection': nb.compare(
        'LESS_THAN', nb.out(nz, 'Fac'), g.socket('Decay'))}, props={'domain': 'FACE'}).outputs[0]
    lat = nb.node('GeometryNodeMeshToCurve', {'Mesh': lat}).outputs[0]
    lat = _sweep(nb, lat, 4, g.socket('Wire'))
    metal = _dark(nb, _join(nb, ribs, lat), 1.0)
    metal = nb.node('GeometryNodeSetMaterial', {'Geometry': metal, 'Material': g.socket('Material')}).outputs[0]
    n_tiles, start = _tiles(nb, g, L, -0.5)
    pts = _slots(nb, n_tiles, start, L, travel)
    metal = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': metal}).outputs[0]
    nb.next_col()
    # ---- the beacon: a blue disc far down, flaring as each hit's light lands there
    bd = g.socket('BeaconAt')
    disc = nb.node('GeometryNodeMeshCircle', {'Vertices': 48, 'Radius': g.socket('BeaconR')},
                   props={'fill_type': 'TRIANGLE_FAN'}).outputs[0]
    disc = nb.node('GeometryNodeTransform', {'Geometry': disc, 'Rotation': (math.pi / 2, 0.0, 0.0),
                                             'Translation': nb.xyz(0.0, nb.add(g.socket('From'), bd), 0.0)}).outputs[0]
    bh = _read(nb, line, 'mx_h', bd, step)
    disc = nb.store(disc, 'mx_val', nb.clamp(nb.madd(bh, 0.7, 0.3)))
    disc = nb.store(disc, 'mx_kick', bh)
    disc = nb.store(disc, 'mx_glow', nb.mul(g.socket('BeaconGlow'), nb.madd(bh, 1.2, 0.4)))
    disc = nb.store(nb.store(nb.store(disc, 'mx_age', 1.0), 'mx_u', 0.5), 'mx_part', 2.0)
    disc = nb.node('GeometryNodeSetMaterial', {'Geometry': disc, 'Material': g.socket('Material')}).outputs[0]
    wall = nb.node('GeometryNodeSetMaterial', {'Geometry': wall, 'Material': g.socket('Material')}).outputs[0]
    nb.link(_join(nb, wall, metal, disc), g.out_socket('Geometry'))
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = V29A_VERSION
    return t


# ------------------------------------------------------------------------------------ MX Hyperspace (Ducky 3D)
def build_hyperspace():
    t = new_tree('MX Hyperspace')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum: each streak glows with its band (lows at the '
          'bottom, highs at the top, mirrored left and right)')
    g.inp('React To', 'MENU', key='React', description='The hits that send a ring of light down the streaks')
    g.panel('Streaks')
    g.inp('Streaks', 'INT', 700, 1, 50000, description='Streaks a tile (Ducky 3D: about 2000 on his smaller tube)')
    g.inp('Radius', 'FLOAT', 3.0, 0.1, 100.0, subtype='DISTANCE', description="The tube they line (Ducky 3D's x 3)")
    g.inp('Spread', 'FLOAT', 0.35, 0.0, 1.0, subtype='FACTOR', description='How far in from the tube they may sit '
          '(a share of the radius: Ducky 3D 0.35)')
    g.inp('Tile Length', 'FLOAT', 48.0, 1.0, 1000.0, subtype='DISTANCE', key='Tile', description='The streaks are '
          'laid a tile at a time (Ducky 3D: 16 m x 3)')
    g.inp('Length', 'FLOAT', 7.2, 0.0, 100.0, subtype='DISTANCE', description='A streak at rest (x 0.5 to 1.5 each)')
    g.inp('Stretch', 'FLOAT', 1.6, 0.0, 20.0, description="How much longer the song's intensity makes them (Ducky 3D: "
          'x (0.5 + 2.5 intensity): the jump)')
    g.inp('Thickness', 'FLOAT', 0.007, 0.0, 1.0, subtype='DISTANCE')
    g.inp('Points', 'INT', 4, 2, 64, description='Points along each streak (the light runs along it; a bolt zig-zags '
          'between them)')
    g.inp('Bolts', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='v31: the share of the streaks that are '
          'lightning: jagged, struck anew on every kick and flashing as it plays')
    g.inp('Jag', 'FLOAT', 0.3, 0.0, 10.0, subtype='DISTANCE', description='v31: how far a bolt zig-zags (more on the '
          'kick)')
    g.inp('Bolt Flash', 'FLOAT', 4.0, 0.0, 50.0, key='BoltFlash', description='v31: how bright a bolt flashes on the '
          'kick and the snare, as they play')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.panel('Light')
    _light_inputs(g, 240.0, 140.0)
    g.inp('Threshold', 'FLOAT', 0.65, 0.0, 0.95, subtype='FACTOR', key='Thresh', description='A streak lights with '
          'the part of its band above this (the spectrum is loud almost everywhere in a drop: this keeps its peaks)')
    g.inp('Curve', 'FLOAT', 2.0, 0.25, 6.0, description='Shapes the levels: higher = only peaks glow')
    g.inp('Floor', 'FLOAT', 0.04, 0.0, 1.0, subtype='FACTOR', description='The dim light of a streak whose band is '
          'quiet')
    g.inp('Kick Flash', 'FLOAT', 1.2, 0.0, 20.0, key='Flash', description='The light a hit adds to every streak (a '
          'ring of light flying away)')
    g.inp('Snare', 'FLOAT', 0.6, 0.0, 4.0, description='How much the snare sends rings too (the hits at 1)')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow', description='How much brighter the streaks are in the '
          'drop (the jump lights up from the front as it starts)')
    g.inp('White', 'FLOAT', 0.15, 0.0, 1.0, subtype='FACTOR', description='Share of the streaks that are white (Ducky '
          '3D: 0.15)')
    g.inp('Hats White', 'FLOAT', 0.35, 0.0, 1.0, subtype='FACTOR', key='HatsW', description='How many more turn white '
          'on a hat')
    g.panel('Vanishing Point')
    g.inp('Far Glow', 'FLOAT', 2.5, 0.0, 50.0, key='FarGlow', description='The soft glow at the vanishing point')
    g.inp('Glow Size', 'FLOAT', 1.6, 0.0, 5.0, subtype='FACTOR', key='FarR', description='Its size (a share of the '
          'radius)')
    _flight(g, 0.25, 'Tiles the tunnel flies each beat (a tile is 48 m: 0.25 = 12 m a beat)')
    g.inp('Drop Rush', 'FLOAT', 0.4, 0.0, 10.0, key='Rush', description='Tiles a second it flies faster while the drop '
          'plays (the jump)')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The streaks (mx_alt 1 the white ones) and the glow (mx_part 1): the '
          'Hyperspace surface')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    fps, L, R, seed = g.socket('FPS'), g.socket('Tile'), g.socket('Radius'), g.socket('Seed')
    # the flight: the beat clock, and the drop's own clock (its seconds so far) for the jump
    drops = _acc(nb, nb.div(nb.named('ch_drop'), fps))
    travel = nb.madd(_field_ft(nb, C, drops, C.frame), g.socket('Rush'), _travel(nb, g, C))
    fl = nb.math('FLOOR', travel)
    fr = nb.sub(travel, fl)
    step = 0.6                                  # (a slot every 0.6 m: the line reaches 154 m, past the fade)
    nb.next_col()

    def fields(ft):
        return {'mx_h': nb.clamp(nb.add(_at_ft(nb, C, react, ft, sock=True), nb.mul(_at_ft(nb, C, 'ch_snare', ft),
                                                                                  g.socket('Snare'))), 0.0, 1.5)}
    line = _line(nb, g, C, step, fields)
    nb.next_col()
    # ---- one point a streak: tile k of n, streak q of N in it, keyed by (q, the tile's own number) so a streak keeps
    # its place, band and colour while it flies; everything about it is the music of the moment its depth stands for
    N = g.socket('Streaks')
    n_tiles, start = _tiles(nb, g, L, 0.0)
    idx = nb.index()
    k = nb.math('FLOOR', nb.div(idx, N))
    q = nb.sub(idx, nb.mul(k, N))
    key = nb.float_to_int(nb.madd(nb.add(k, fl), N, q))
    th = _rand(nb, 0.0, TAU, key, nb.add(seed, 1.0))
    yl = _rand(nb, 0.0, 1.0, key, nb.add(seed, 2.0))
    rin = nb.mul(R, nb.sub(1.0, nb.mul(_rand(nb, 0.0, 1.0, key, nb.add(seed, 3.0)), g.socket('Spread'))))
    yc = nb.madd(nb.add(nb.sub(k, fr), yl), L, start)
    cen = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nb.mul(N, n_tiles)), 'Radius': 0.01,
                                         'Position': nb.xyz(nb.mul(rin, nb.math('COSINE', th)), yc,
                                                            nb.mul(rin, nb.math('SINE', th)))}).outputs[0]
    cen = nb.store(cen, 'mx_th', th)
    cen = nb.store(cen, 'mx_bolt', nb.compare('LESS_THAN', _rand(nb, 0.0, 1.0, key, nb.add(seed, 9.0)),
                                              g.socket('Bolts')))           # (v31)
    cen = nb.store(cen, 'mx_key', key, data_type='INT')
    cen = nb.store(cen, 'mx_ls', _rand(nb, 0.5, 1.5, key, nb.add(seed, 4.0)))
    cen = nb.store(cen, 'mx_wr', _rand(nb, 0.0, 1.0, key, nb.add(seed, 5.0)))
    cen = nb.store(cen, 'mx_ea', _rand(nb, 0.6, 1.4, key, nb.add(seed, 6.0)))
    d = _depth(nb, g)
    cen = nb.store(cen, 'mx_d', d)
    nb.next_col()
    dd = nb.named('mx_d')
    ft = nb.sub(C.frame, nb.div(nb.mul(dd, fps), g.socket('LSpeed')))
    band = _mirror_band(nb, g, nb.madd(nb.named('mx_th'), 1.0 / TAU, 0.25))
    f0 = nb.math('FLOOR', ft)
    lv = nb.mixf(nb.sub(ft, f0), C.spec_at(src, f0, band), C.spec_at(src, nb.add(f0, 1.0), band))
    th_ = g.socket('Thresh')
    lv = nb.clamp(nb.div(nb.sub(lv, th_), nb.math('MAXIMUM', nb.sub(1.0, th_), 0.05)), 0.0, 1.3)
    cen = nb.store(cen, 'mx_lv', nb.math('POWER', lv, g.socket('Curve')))
    cen = nb.store(cen, 'mx_ht', _at_ft(nb, C, 'ch_hats', ft))
    cen = nb.store(cen, 'mx_in', _at_ft(nb, C, 'ch_intensity', ft))
    cen = nb.store(cen, 'mx_dr', _at_ft(nb, C, 'ch_drop', ft))
    white = nb.compare('LESS_THAN', nb.named('mx_wr'), nb.madd(nb.named('mx_ht'), g.socket('HatsW'),
                                                               g.socket('White')))
    cen = nb.store(cen, 'mx_alt', white)
    cen = nb.store(cen, 'mx_len', nb.mul(nb.mul(g.socket('Length'), nb.named('mx_ls')),
                                         nb.madd(nb.named('mx_in'), g.socket('Stretch'), 0.5)))
    gone = nb.compare('GREATER_THAN', nb.sub(dd, nb.mul(nb.named('mx_len'), 0.5)), g.socket('Fade'))
    cen = nb.node('GeometryNodeDeleteGeometry', {'Geometry': cen, 'Selection': gone},
                  props={'domain': 'POINT'}).outputs[0]
    lng = nb.named('mx_len')
    nb.next_col()
    # ---- the streaks: a line of Points points from -0.5 to 0.5 along Y, stretched to each one's length
    K = g.socket('Points')
    seg = nb.node('GeometryNodePoints', {'Count': K, 'Radius': 0.01, 'Position': nb.xyz(
        0.0, nb.sub(nb.div(nb.index(), nb.math('MAXIMUM', nb.sub(K, 1.0), 1.0)), 0.5), 0.0)}).outputs[0]
    seg = nb.store(seg, 'mx_q', nb.div(nb.index(), nb.math('MAXIMUM', nb.sub(K, 1.0), 1.0)))
    seg = nb.node('GeometryNodePointsToCurves', {'Points': seg}).outputs[0]
    st = nb.node('GeometryNodeInstanceOnPoints', {'Points': cen, 'Instance': seg,
                                                  'Scale': nb.xyz(1.0, lng, 1.0)}).outputs[0]
    st = nb.node('GeometryNodeRealizeInstances', {'Geometry': st}).outputs[0]
    # every point its own depth: the light of a hit runs along the streak
    st = nb.store(st, 'mx_d', _depth(nb, g))
    st = nb.store(st, 'mx_h', _read(nb, line, 'mx_h', nb.named('mx_d'), step))
    h = nb.named('mx_h')
    lvl = nb.madd(nb.named('mx_lv'), nb.sub(1.0, g.socket('Floor')), g.socket('Floor'))
    lift = nb.madd(nb.named('mx_dr'), g.socket('DropGlow'), 1.0)
    # (v31: the bolts - zig-zagging off their line between the points, a new shape on every kick, more jagged and
    # flashing as the kick and the snare play)
    hnow = nb.clamp(nb.add(_smooth(nb, C, 'ch_kick'), nb.mul(_smooth(nb, C, 'ch_snare'), g.socket('Snare'))), 0.0,
                    1.5)
    bolt = nb.named('mx_bolt')
    strike = nb.float_to_int(nb.math('FLOOR', _smooth(nb, C, 'ch_kick_acc')))
    pid = nb.float_to_int(nb.madd(nb.named('mx_key', 'INT'), 61.0, nb.math('ROUND', nb.mul(
        nb.named('mx_q'), nb.sub(g.socket('Points'), 1.0)))))
    env = nb.math('POWER', nb.math('SINE', nb.mul(nb.named('mx_q'), math.pi)), 0.5)
    amp = nb.mul(nb.mul(nb.mul(g.socket('Jag'), env), nb.madd(hnow, 0.8, 0.6)), bolt)
    st = nb.node('GeometryNodeSetPosition', {'Geometry': st, 'Offset': nb.xyz(
        nb.mul(_rand(nb, -1.0, 1.0, pid, strike), amp), 0.0,
        nb.mul(_rand(nb, -1.0, 1.0, pid, nb.float_to_int(nb.add(strike, 7919))), amp))}).outputs[0]
    st = nb.store(st, 'mx_val', nb.madd(nb.mul(bolt, hnow), g.socket('BoltFlash'), nb.mul(nb.mul(
        nb.named('mx_ea'), nb.madd(h, g.socket('Flash'), lvl)), lift)))
    st = nb.store(st, 'mx_kick', h)
    st = nb.store(st, 'mx_glow', _fade(nb, g, nb.named('mx_d'), start=0.45))
    st = nb.store(st, 'mx_age', nb.clamp(nb.div(nb.named('mx_d'), g.socket('Fade'))))
    st = nb.store(nb.store(st, 'mx_u', nb.madd(nb.named('mx_th'), 1.0 / TAU, 0.0)), 'mx_part', 0.0)
    taper = nb.math('POWER', nb.math('SINE', nb.mul(nb.named('mx_q'), math.pi)), 0.6)
    st = nb.store(st, 'mx_r', nb.mul(nb.mul(g.socket('Thickness'), taper), nb.madd(h, 0.4, 1.0)))
    # (v32: mx_q kept - where along its streak a point is, for the surface's dashes)
    st = _drop(nb, st, 'mx_d', 'mx_h', 'mx_th', 'mx_ls', 'mx_wr', 'mx_ea', 'mx_lv', 'mx_ht', 'mx_in', 'mx_dr',
               'mx_len', 'mx_bolt', 'mx_key')
    st = _sweep(nb, st, 3, nb.named('mx_r'))
    st = _drop(nb, st, 'mx_r')
    nb.next_col()
    # ---- the vanishing point: a soft disc of light where the streaks converge, hottest in its middle
    gy = nb.add(g.socket('From'), nb.mul(g.socket('Fade'), 0.92))
    gr = nb.mul(R, g.socket('FarR'))
    disc = nb.node('GeometryNodeMeshCircle', {'Vertices': 48, 'Radius': 1.0},
                   props={'fill_type': 'TRIANGLE_FAN'}).outputs[0]
    gx, gyy, _gz = nb.sep(nb.position())
    fall = nb.sub(1.0, nb.math('MINIMUM', nb.math('SQRT', nb.madd(gx, gx, nb.mul(gyy, gyy))), 1.0))
    disc = nb.store(disc, 'mx_val', nb.madd(fall, 0.8, 0.2))
    disc = nb.store(disc, 'mx_glow', nb.mul(nb.mul(fall, fall), g.socket('FarGlow')))
    disc = nb.node('GeometryNodeTransform', {'Geometry': disc, 'Rotation': (math.pi / 2, 0.0, 0.0),
                                             'Scale': nb.xyz(gr, gr, gr),
                                             'Translation': nb.xyz(0.0, gy, 0.0)}).outputs[0]
    for nm, v in (('mx_age', 1.0), ('mx_u', 0.5), ('mx_kick', 0.0), ('mx_alt', 0.0), ('mx_part', 1.0)):
        disc = nb.store(disc, nm, v)
    out = nb.node('GeometryNodeSetMaterial', {'Geometry': _join(nb, st, disc), 'Material': g.socket('Material')})
    nb.link(out.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = V29A_VERSION
    return t


PATHS = {'MX LatticeTunnel': lattice_object}
BUILDERS = {'MX LatticeTunnel': build_lattice_tunnel, 'MX StreakTunnel': build_streak_tunnel,
            'MX Hyperspace': build_hyperspace}
for _b in BUILDERS.values():
    _b.version = V29A_VERSION
