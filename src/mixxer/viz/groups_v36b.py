"""v36 visualizers, part b (groups_v36.py has the rest): Cinematic Cookie's landscapes, sky and painting, and his
vortex, the music read like groups.py's (nothing running at render time):

  MX MoonSurface  his procedural moon (his tutorial, 1:1 at a tenth of his size): a plain cratered by three Voronoi
                  layers with his rim profile and a Hetero Terrain noise; every kick a meteor - a fresh crater blooming
                  where it lands, a flash, its dust thrown up in slow arcs under the moon's gravity
  MX CloudSky     his procedural sky: sheets of cloud cut from a 4D noise by a hard threshold, lit from behind by a low
                  sun (their edges burning, their bodies dark), streaming overhead faster with the bass, the edges
                  flaring on the kick
  MX PaintTown    his projection-painted town: a hillside of naive-art houses - arched windows, domes - painted, a blue
                  banner hung across them; each house's windows glowing with its band, every hit a wave of window light
                  running out across the town, the banner rippling with the bass
  MX Vortex       his THOUGHT EXPERIENCE pinwheel (0:52): hooked ribbon blades glowing white, pink and violet spinning
                  inside a ball of hollow blue and pink triangles, a purple halo; each blade as long as its band, the
                  spin stepping on the beat, the confetti thrown out on the kick
"""
import math

from .groups import Ctx, _join, data_inputs
from .groups_art import _rand, _store_all
from .groups_v26 import _fpb, _stepped
from .groups_v29b import _at_t, _bass_avg, _euler_rot, _flight_inputs, _hits, _imul, _keep, _light_inputs, \
    _moment, _smooth, _spec_t, _travel  # noqa: F401
from .groups_v35 import _band_inputs, _drop_attr, _glow_inputs, _hitnow, _lvl, _menus, _rot_xy, _source_inputs
from .groups_v36 import V36_VERSION, _and, _defaults, _dropg, _gt, _inst, _lt, _noise, _pts, _realize, _setpos, \
    _sq, _storev, _white  # noqa: F401
from .nodes import NB, Iface, new_tree

TAU = 2 * math.pi


def _fcurve(nb, v, pts):
    """A Float Curve in the tree: pts [(x, y, handle), ...] (handle 'AUTO' or 'VECTOR')."""
    n = nb.node('ShaderNodeFloatCurve', {'Value': v})
    cv = n.mapping.curves[0]
    while len(cv.points) > 2:
        cv.points.remove(cv.points[1])
    cv.points[0].location = pts[0][:2]
    cv.points[1].location = pts[-1][:2]
    for x, y, _h in pts[1:-1]:
        cv.points.new(x, y)
    for p, (_x, _y, hnd) in zip(sorted(cv.points, key=lambda p_: p_.location[0]), pts):
        p.handle_type = hnd
    n.mapping.update()
    return n.outputs[0]


# ------------------------------------------------------------------------------------ MX MoonSurface
RIM = [(0.0, 0.0, 'AUTO'), (0.397, 0.27, 'AUTO'), (0.72, 1.0, 'VECTOR'), (0.8187, 0.6336, 'AUTO'),
       (1.0, 0.5, 'AUTO')]                     # (his crater profile: floor 0, the sharp rim 1, the plain 0.5)


def _moon_at(nb, g, img, x, y):
    """His crater field at a place (metres), sampled from the baked image (bakes_v36.moon) -> (height, big crater
    curve, small craters' curves, noise)."""
    S = g.socket('Size')
    col, nz = nb.node('GeometryNodeImageTexture', props={'interpolation': 'Linear', 'extension': 'EXTEND'},
                      inputs={'Image': img, 'Vector': nb.xyz(nb.add(nb.div(x, S), 0.5), nb.add(nb.div(y, S), 0.5),
                                                             0.0)}).outputs
    h, c1, cs = nb.sep(col)
    return nb.mul(h, g.socket('Depth')), c1, cs, nz


def build_moon_surface():
    t = new_tree('MX MoonSurface')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: the craters\' glint', 'The hits that throw the meteors', 'The waveform (unused)')
    g.panel('Moon')
    g.inp('Size', 'FLOAT', 150.0, 1.0, 5000.0, subtype='DISTANCE', description='The plain\'s width (Cinematic Cookie: '
          '1500 m; here a tenth)')
    g.inp('Resolution', 'INT', 300, 8, 2000, description='Vertices across')
    g.inp('Depth', 'FLOAT', 12.88, 0.0, 1000.0, subtype='DISTANCE', description='How deep the craters (his Z: 128.8; '
          'his crater field itself is baked once into an image, bakes_v36)')
    g.panel('Meteors')
    g.inp('Meteors', 'INT', 8, 0, 12, description='The last beats\' impacts kept in view (one a beat whose kick passes '
          'Threshold)')
    g.inp('Threshold', 'FLOAT', 0.35, -1.0, 2.0, description='How hard a kick must be to throw a meteor (below 0: '
          'one on every beat)')
    g.inp('Min Strength', 'FLOAT', 0.0, 0.0, 1.5, key='MinS', description='v38 (round 11: "can u have the meteor '
          'hits be on beat"): every meteor at least this strong - with Threshold below 0, one lands on every beat, '
          'the kick near it making it bigger')
    g.inp('Spread', 'FLOAT', 45.0, 0.0, 1000.0, subtype='DISTANCE', description='How far from the middle they land')
    g.inp('Crater Size', 'FLOAT', 3.5, 0.0, 100.0, subtype='DISTANCE', key='CSize')
    g.inp('Dust', 'INT', 90, 0, 2000, description='Dust thrown up by each')
    g.inp('Dust Speed', 'FLOAT', 4.0, 0.0, 100.0, key='DSpeed', description='How hard it is thrown (m/s)')
    g.inp('Gravity', 'FLOAT', 1.62, 0.0, 20.0, description='The moon\'s: the dust falls back slowly')
    g.inp('Flash', 'FLOAT', 30.0, 0.0, 1000.0, description='The impact\'s flash')
    g.inp('Meteor Size', 'FLOAT', 0.6, 0.0, 20.0, subtype='DISTANCE', key='MSize', description='v37 (round 10: "the '
          'things hitting the moon more sphere like"): the rock seen falling in on the beat before it lands')
    g.inp('Fall Time', 'FLOAT', 0.5, 0.05, 4.0, key='FallT', description='How long before the impact it is seen (s)')
    g.inp('Fall Speed', 'FLOAT', 45.0, 1.0, 1000.0, key='FallV', description='How fast it comes in (m/s)')
    g.inp('Fine Detail', 'FLOAT', 0.35, 0.0, 10.0, subtype='DISTANCE', key='Fine', description='v37: a fine lumpy '
          'noise over the plain (his Hetero Terrain at a closer look)')
    _glow_inputs(g, hit=1.0, rest=0.0, band=0.3)
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Regolith: grey dust on his crater curves, lit by the low sun')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    seed = g.socket('Seed')
    Sz, Rs = g.socket('Size'), g.socket('Resolution')
    grid = nb.node('GeometryNodeMeshGrid', {'Size X': Sz, 'Size Y': Sz, 'Vertices X': Rs,
                                            'Vertices Y': Rs}).outputs['Mesh']
    from . import bakes_v36
    mimg = bakes_v36.moon_image()
    gx0, gy0, _gz0 = nb.sep(nb.position())
    h, c1, cs, nz = _moon_at(nb, g, mimg, gx0, gy0)
    # the meteors: one a beat (if its kick was strong), each a crater blooming where it lands
    bclk = _smooth(nb, C, 'ch_beat')
    fpb = _fpb(nb, C)
    ph = nb.math('FRACT', bclk)
    b0 = nb.math('FLOOR', bclk)
    NM = g.socket('Meteors')
    sp = g.socket('Spread')

    def kick_near(fb_):
        """(v38) the hits round a beat - a frame before it to three after - so a kick a little off the grid counts"""
        v = None
        for d_ in (-1.0, 0.0, 1.0, 2.0, 3.0):
            x_ = _at_t(nb, C, react, nb.add(fb_, d_), sock=True)
            v = x_ if v is None else nb.math('MAXIMUM', v, x_)
        return v

    def meteor(j):
        """the j-th last beat: (place x, y, its age in beats, strength)"""
        kb = nb.sub(b0, float(j))
        fb = nb.sub(C.frame, nb.mul(nb.add(ph, float(j)), fpb))
        kk = kick_near(fb)
        on = nb.mul(_gt(nb, kk, g.socket('Threshold')), _lt(nb, float(j), NM))
        idk = nb.float_to_int(kb)
        mx_ = _rand(nb, -1.0, 1.0, idk, nb.add(seed, 11))
        my_ = _rand(nb, -1.0, 1.0, idk, nb.add(seed, 12))
        st_ = nb.mul(on, nb.math('MAXIMUM', nb.math('MINIMUM', kk, 1.5), g.socket('MinS')))
        return nb.mul(mx_, sp), nb.mul(my_, sp), nb.add(ph, float(j)), st_, idk
    met = [meteor(j) for j in range(12)]
    px, py, _pz = nb.sep(nb.position())
    dent = None
    for (mx_, my_, age, st, idk) in met:
        r = nb.mul(g.socket('CSize'), _rand(nb, 0.6, 1.4, idk, nb.add(seed, 13)))
        d = nb.div(nb.math('SQRT', nb.add(_sq(nb, nb.sub(px, mx_)), _sq(nb, nb.sub(py, my_)))), nb.math('MAXIMUM', r,
                                                                                                         0.01))
        grow = nb.map_range(age, 0.0, 0.12, 0.0, 1.0, interp='SMOOTHSTEP')
        fade = nb.map_range(nb.div(age, nb.math('MAXIMUM', NM, 1.0)), 0.75, 1.0, 1.0, 0.0)
        bowl = nb.mul(nb.sub(_fcurve(nb, nb.clamp(d, 0.0, 1.0), [(0.0, 0.0, 'AUTO'), (0.55, 0.35, 'AUTO'),
                                                                 (0.82, 1.0, 'VECTOR'), (0.9, 0.62, 'AUTO'),
                                                                 (1.0, 0.5, 'AUTO')]), 0.5),
                      nb.mul(nb.mul(r, 0.6), nb.mul(nb.mul(grow, fade), _gt(nb, st, 0.0))))
        bowl = nb.mul(bowl, _lt(nb, d, 1.0))
        dent = bowl if dent is None else nb.add(dent, bowl)
    grid = nb.store(nb.store(grid, 'mx_c1', c1), 'mx_cs', cs)
    grid = nb.store(grid, 'mx_nz', nz)
    hit = _hitnow(nb, g, C, react)
    lvl = _lvl(nb, g, C.spec_at(src, C.frame, nb.mul(nb.clamp(c1), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.5))))
    grid = _store_all(nb, grid, nb.clamp(nb.madd(lvl, 0.5, nb.mul(hit, 0.4))), 0.0, nb.clamp(c1), hit)
    grid = nb.store(nb.store(grid, 'mx_glow', nb.mul(lvl, g.socket('BandGlow'))), 'mx_part', 0.0)
    fine = _noise(nb, nb.vmath('SCALE', nb.position(), scale=0.32), 1.0, 8.0, 0.62)
    fine = nb.mul(nb.sub(fine.outputs['Fac'], 0.5), nb.mul(g.socket('Fine'), 2.0))
    grid = _setpos(nb, grid, offset=nb.xyz(0.0, 0.0, nb.add(nb.add(h, dent), fine)))
    smooth = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': grid, 'Shade Smooth': True}).outputs[0]
    nb.next_col()
    # the dust thrown up by each, in slow arcs, and the flash where it lands
    ND = g.socket('Dust')
    dp = _pts(nb, _imul(nb, ND, 12))
    i = nb.index()
    mj = nb.float_to_int(nb.math('FLOOR', nb.div(i, ND)))
    pick = [nb.index_switch(mj, [m_[q] for m_ in met]) for q in range(4)]
    mx_, my_, age, st = pick
    idk = nb.index_switch(mj, [nb.float_to_int(m_[4]) for m_ in met], data_type='INT')
    did = nb.add(nb.mul(nb.math('FLOORED_MODULO', i, ND), 1.0), nb.mul(idk, 7919.0))
    did = nb.float_to_int(did)
    az = _rand(nb, 0.0, TAU, did, nb.add(seed, 21))
    el = _rand(nb, 0.5, 1.25, did, nb.add(seed, 22))
    v0 = nb.mul(g.socket('DSpeed'), _rand(nb, 0.3, 1.0, did, nb.add(seed, 23)))
    ts = nb.div(nb.mul(age, fpb), g.socket('FPS'))
    vh = nb.mul(v0, nb.math('COSINE', el))
    vz = nb.mul(v0, nb.math('SINE', el))
    zz = nb.sub(nb.mul(vz, ts), nb.mul(nb.mul(g.socket('Gravity'), 0.5), _sq(nb, ts)))
    gx = nb.add(mx_, nb.mul(nb.mul(vh, ts), nb.math('COSINE', az)))
    gy = nb.add(my_, nb.mul(nb.mul(vh, ts), nb.math('SINE', az)))
    hz, _a, _b, _c = _moon_at(nb, g, mimg, mx_, my_)
    dp = _setpos(nb, dp, pos=nb.xyz(gx, gy, nb.add(hz, zz)))
    alive = _and(nb, _gt(nb, st, 0.0), _gt(nb, zz, -0.05), _lt(nb, mj, NM))
    dp = _keep(nb, dp, alive)
    dp = nb.node('GeometryNodeSetPointRadius', {'Points': dp, 'Radius': _rand(nb, 0.03, 0.09, did,
                                                                                  nb.add(seed, 24))}).outputs[0]
    dp = _store_all(nb, dp, 0.0, 0.0, 0.0, 0.0)
    dp = nb.store(nb.store(dp, 'mx_glow', 0.0), 'mx_part', 1.0)
    fl = _pts(nb, 12)
    k = nb.index()
    fpick = [nb.index_switch(nb.float_to_int(k), [m_[q] for m_ in met]) for q in range(4)]
    fx, fy, fage, fst = fpick
    fhz, _a, _b, _c = _moon_at(nb, g, mimg, fx, fy)
    fsec = nb.div(nb.mul(fage, fpb), g.socket('FPS'))
    fl = _setpos(nb, fl, pos=nb.xyz(fx, fy, nb.add(fhz, 0.3)))
    fglow = nb.mul(nb.mul(g.socket('Flash'), fst), nb.math('EXPONENT', nb.mul(fsec, -9.0)))
    fl = _keep(nb, fl, _and(nb, _gt(nb, fst, 0.0), _lt(nb, fsec, 0.6), _lt(nb, k, NM)))
    # (v37: the flash a ball of light swelling out of the impact and fading, not a sprite)
    fl = nb.store(nb.store(fl, 'mx_glow', fglow), 'mxm_fr', nb.mul(nb.mul(g.socket('CSize'), 0.3),
                                                                     nb.madd(nb.math('MINIMUM', fsec, 0.6), 2.5, 0.4)))
    ball = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': 3}).outputs['Mesh']
    ball = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': ball}).outputs[0]
    fl = _realize(nb, _inst(nb, fl, ball, scale=nb.named('mxm_fr')))
    fl = _store_all(nb, fl, 1.0, 0.0, 0.0, 1.0)
    fl = nb.store(fl, 'mx_part', 2.0)
    # (v37: the meteor - a rock seen falling in for the last Fall Time before the beat it lands on: the coming beat's
    # kick read ahead, so it strikes on the beat; hot at its front, a short glowing trail)
    kb1 = nb.add(b0, 1.0)
    fb1 = nb.add(C.frame, nb.mul(nb.sub(1.0, ph), fpb))
    kk1 = kick_near(fb1)
    on1 = _gt(nb, kk1, g.socket('Threshold'))
    id1 = nb.float_to_int(kb1)
    m1x = nb.mul(_rand(nb, -1.0, 1.0, id1, nb.add(seed, 11)), sp)
    m1y = nb.mul(_rand(nb, -1.0, 1.0, id1, nb.add(seed, 12)), sp)
    m1z, _a, _b, _c = _moon_at(nb, g, mimg, m1x, m1y)
    tau = nb.div(nb.mul(nb.sub(1.0, ph), fpb), g.socket('FPS'))           # (seconds to impact)
    maz = _rand(nb, 0.0, TAU, id1, nb.add(seed, 31))
    mdir = nb.vmath('NORMALIZE', nb.xyz(nb.mul(nb.math('COSINE', maz), 0.9), nb.mul(nb.math('SINE', maz), 0.9), 1.0))
    mt = _pts(nb, 2)                                                       # (the rock, its streak)
    q_ = nb.index()
    hp = nb.vmath('ADD', nb.xyz(m1x, m1y, m1z), nb.vmath('SCALE', mdir, scale=nb.mul(tau, g.socket('FallV'))))
    msz = nb.mul(g.socket('MSize'), nb.math('MINIMUM', nb.madd(nb.math('MAXIMUM', kk1, g.socket('MinS')), 0.5, 0.5),
                                            1.4))
    tl = nb.mul(msz, 9.0)                                                  # (the streak's length behind it)
    mt = _setpos(nb, mt, pos=hp)                                           # (the cone's base sits at the rock)
    mt = nb.store(mt, 'mxm_trail', _gt(nb, q_, 0.5))
    heat = nb.map_range(tau, g.socket('FallT'), 0.0, 0.3, 1.0)
    mt = nb.store(mt, 'mx_glow', nb.mul(nb.mul(g.socket('Flash'), 0.04), nb.mul(heat, nb.switch(
        'FLOAT', _gt(nb, q_, 0.5), 0.5, 0.45))))
    mt = _keep(nb, mt, _and(nb, on1, _lt(nb, tau, g.socket('FallT')), _gt(nb, NM, 0.5)))
    align = nb.node('FunctionNodeAlignRotationToVector', props={'axis': 'Z'},
                    inputs={'Vector': mdir}).outputs[0]
    # (the trail a cone from the rock back up its path: as wide as the rock where it leaves it, glowing hottest there
    # and fading to nothing at its tip - a comet's tail, not a rod)
    cone = nb.node('GeometryNodeMeshCone', {'Vertices': 16, 'Radius Top': 0.0, 'Radius Bottom': 1.0,
                                            'Depth': 1.0}).outputs['Mesh']
    cone = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': cone}).outputs[0]
    cone = nb.store(cone, 'mxm_fade', nb.math('POWER', nb.map_range(nb.sep(nb.position())[2], 0.0, 1.0, 1.0, 0.0),
                                              1.8))                       # (Mesh Cone: base at z 0, tip at z 1)
    msc = nb.switch('VECTOR', _gt(nb, nb.named('mxm_trail'), 0.5), nb.xyz(msz, msz, msz),
                    nb.xyz(nb.mul(msz, 0.65), nb.mul(msz, 0.65), tl))
    # (two instancers, not Pick Instance: a multi-input socket's order isn't the order its links were made in)
    rock = _join(nb, _realize(nb, _inst(nb, _keep(nb, mt, _lt(nb, q_, 0.5)), ball, rot=align, scale=msc)),
                 _realize(nb, _inst(nb, _keep(nb, mt, _gt(nb, q_, 0.5)), cone, rot=align, scale=msc)))
    trl = _gt(nb, nb.named('mxm_trail'), 0.5)
    rn = _noise(nb, nb.vmath('SCALE', nb.position(), scale=3.0), 1.0, 3.0, 0.6)
    rock = _setpos(nb, rock, offset=nb.vmath('SCALE', nb.node('GeometryNodeInputNormal').outputs[0],
                                             scale=nb.mul(nb.mul(nb.sub(rn.outputs['Fac'], 0.5), nb.mul(
                                                 g.socket('MSize'), 0.5)), nb.sub(1.0, nb.named('mxm_trail')))))
    rock = nb.store(rock, 'mx_glow', nb.mul(nb.named('mx_glow'), nb.switch('FLOAT', trl, 1.0, nb.named('mxm_fade'))))
    rock = _store_all(nb, rock, 0.6, 0.0, 0.0, 0.0)
    rock = nb.store(rock, 'mx_part', nb.switch('FLOAT', trl, 3.0, 4.0))
    geo = _join(nb, smooth, dp, fl, rock)
    geo = _drop_attr(nb, geo, 'mxm_fr', 'mxm_trail', 'mxm_fade')
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _defaults(g, t)
    return t


# ------------------------------------------------------------------------------------ MX CloudSky
def build_cloud_sky():
    t = new_tree('MX CloudSky')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum (unused)', 'The hits that flare the clouds\' edges', 'The waveform (unused)')
    g.panel('Sky')
    g.inp('Altitude', 'FLOAT', 14.0, 0.5, 10000.0, subtype='DISTANCE', description='The cloud deck\'s height (his '
          '700 m box, here a fiftieth: the sky is the same at any scale)')
    g.inp('Extent', 'FLOAT', 520.0, 10.0, 100000.0, subtype='DISTANCE', description='How far the deck reaches either '
          'way (his: 25 km)')
    g.inp('Layers', 'INT', 3, 1, 6, description='Sheets of cloud stacked a little apart (the deck\'s depth)')
    g.inp('Layer Gap', 'FLOAT', 0.9, 0.0, 100.0, subtype='DISTANCE', key='Gap')
    g.inp('Cloud Scale', 'FLOAT', 0.005, 0.00001, 10.0, key='CScale', description='The noise\'s scale (his: 5 on a '
          '50 km box)')
    g.inp('Cover', 'FLOAT', 0.586, 0.0, 1.0, subtype='FACTOR', description='Where his Constant ramp turns white: '
          'higher, fewer clouds')
    g.inp('Drop Cover', 'FLOAT', -0.03, -1.0, 1.0, key='DropCover', description='How the cover changes in the drop')
    g.inp('Sun', 'VECTOR', (0.0, 1.0, 0.02), description='Toward the sun (the clouds are lit from there)')
    g.inp('Flow', 'FLOAT', 0.6, 0.0, 1000.0, description='How fast the clouds stream overhead (m/s)')
    g.inp('Bass Flow', 'FLOAT', 1.5, 0.0, 20.0, key='BassFlow', description='How much faster on the bass')
    g.inp('Boil', 'FLOAT', 0.02, 0.0, 10.0, description='How fast they change shape (his W)')
    g.inp('Edge Glow', 'FLOAT', 1.0, 0.0, 20.0, key='EdgeGlow', description='The sun burning through their edges')
    g.inp('Kick Flare', 'FLOAT', 0.6, 0.0, 10.0, key='KickFlare', description='How much the edges flare on the kick')
    g.inp('Snare Hits', 'FLOAT', 0.5, 0.0, 4.0, key='Snare', description='How much the snare flares them too')
    g.inp('Stretch', 'FLOAT', 1.0, 1.0, 200.0, description='v37 (round 10: "can u do the other sky types as well?"): '
          'the noise drawn out across the sky this many times - long thin streaks, his contrails')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Clouds: sheets cut from his noise, lit from behind by the sun')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    seed = g.socket('Seed')
    E = g.socket('Extent')
    NL = g.socket('Layers')
    sheet = nb.node('GeometryNodeMeshGrid', {'Size X': nb.mul(E, 2.0), 'Size Y': nb.mul(E, 2.0), 'Vertices X': 2,
                                             'Vertices Y': 2}).outputs['Mesh']
    lp = _pts(nb, NL)
    i = nb.index()
    # (the top sheet drawn first: seen from below, the nearer covers the farther)
    lp = _setpos(nb, lp, pos=nb.xyz(0.0, 0.0, nb.add(g.socket('Altitude'), nb.mul(nb.sub(nb.sub(NL, 1.0), i),
                                                                                    g.socket('Gap')))))
    lp = nb.store(lp, 'mx_layer', nb.sub(nb.sub(NL, 1.0), i))
    sheets = _realize(nb, _inst(nb, lp, sheet))
    tsec = nb.div(C.frame, g.socket('FPS'))
    bass = _bass_avg(nb, C)
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    hit = _hitnow(nb, g, C, react)
    drop = _smooth(nb, C, 'ch_drop')
    # the flow: metres streamed so far (faster on the bass: the integral read from the beat clock as a steady clock
    # plus the bass's share now - smooth enough for a sky), the boil (his W), the cover
    flow = nb.mul(tsec, nb.mul(g.socket('Flow'), nb.madd(nb.math('MINIMUM', bass, 1.5), nb.mul(g.socket('BassFlow'),
                                                                                                0.4), 1.0)))
    cover = nb.madd(drop, g.socket('DropCover'), g.socket('Cover'))
    sheets = _storev(nb, sheets, 'mx_core', nb.xyz(flow, nb.add(nb.mul(tsec, g.socket('Boil')), nb.mul(seed, 1.7)),
                                                   cover))
    sheets = _storev(nb, sheets, 'mx_sun', nb.vmath('NORMALIZE', g.socket('Sun')))
    sheets = nb.store(sheets, 'mx_cscale', g.socket('CScale'))
    sheets = nb.store(sheets, 'mx_cstretch', g.socket('Stretch'))
    glow = nb.mul(g.socket('EdgeGlow'), nb.madd(nb.math('MAXIMUM', kick, hit), g.socket('KickFlare'), 1.0))
    sheets = nb.store(nb.store(sheets, 'mx_glow', glow), 'mx_part', 0.0)
    sheets = _store_all(nb, sheets, nb.clamp(nb.mul(kick, 0.6)), 0.0, 0.0, kick)
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': sheets, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _defaults(g, t)
    return t


# ------------------------------------------------------------------------------------ MX PaintTown
def build_paint_town():
    t = new_tree('MX PaintTown')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: each house\'s windows their band', 'The hits that run out across the town as '
                   'window light', 'The waveform (unused)')
    g.panel('Town')
    g.inp('Rows', 'INT', 7, 1, 40, description='Rows of houses up the hill')
    g.inp('Houses', 'INT', 12, 1, 100, description='Houses a row')
    g.inp('Width', 'FLOAT', 28.0, 1.0, 500.0, subtype='DISTANCE', description='How wide the town spreads')
    g.inp('Row Depth', 'FLOAT', 3.0, 0.5, 50.0, subtype='DISTANCE', key='RowD')
    g.inp('Hill', 'FLOAT', 1.7, 0.0, 50.0, subtype='DISTANCE', description='How much higher each row stands')
    g.inp('Domes', 'FLOAT', 0.22, 0.0, 1.0, subtype='FACTOR', description='The share of houses with a dome')
    g.panel('Banner')
    g.inp('Banner', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', description='His blue banner hung across the town')
    g.inp('Banner Height', 'FLOAT', 7.5, -100.0, 100.0, subtype='DISTANCE', key='BanZ')
    g.inp('Sag', 'FLOAT', 3.0, 0.0, 50.0, subtype='DISTANCE')
    g.inp('Ripple', 'FLOAT', 0.35, 0.0, 10.0, subtype='DISTANCE', description='How much it ripples with the bass')
    g.panel('Light')
    _light_inputs(g, 14.0, 1.6, 0.35, 'How fast a hit runs out across the town as window light (m/s)')
    _band_inputs(g, band=1.2)
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Painted: his painting projected on the houses - naive colours, brush '
          'strokes in relief, arched windows lit by the music')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    seed = g.socket('Seed')
    NR, NH = g.socket('Rows'), g.socket('Houses')
    W = g.socket('Width')
    hp = _pts(nb, _imul(nb, NR, NH))
    i = nb.index()
    r = nb.math('FLOOR', nb.div(i, NH))
    c = nb.math('FLOORED_MODULO', i, NH)
    hid = nb.float_to_int(i)

    def rnd(lo, hi, n_):
        return _rand(nb, lo, hi, hid, nb.add(seed, n_))
    cw = nb.div(W, NH)
    hw = nb.mul(cw, rnd(0.62, 1.0, 1))
    hh = rnd(1.8, 3.9, 2)
    hd = rnd(2.2, 3.0, 3)
    x = nb.add(nb.mul(nb.sub(nb.add(c, 0.5), nb.mul(NH, 0.5)), cw), nb.mul(rnd(-0.2, 0.2, 4), cw))
    x = nb.add(x, nb.mul(nb.math('FLOORED_MODULO', r, 2.0), nb.mul(cw, 0.5)))
    y = nb.mul(r, g.socket('RowD'))
    z0 = nb.mul(r, g.socket('Hill'))
    hp = _setpos(nb, hp, pos=nb.xyz(x, y, nb.add(z0, nb.mul(hh, 0.5))))
    # each house: its band, its colour, how many windows; every hit a wave of window light running out from the
    # middle of the town
    dmid = nb.math('SQRT', nb.add(_sq(nb, x), _sq(nb, nb.mul(y, 1.5))))
    _d, tt, ft = _moment(nb, g, C, dmid)
    hit = _hits(nb, g, C, react, ft)
    band = nb.mul(rnd(0.0, 1.0, 5), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.8))
    lvl = _lvl(nb, g, _spec_t(nb, C, src, ft, band))
    glow = nb.mul(nb.add(nb.madd(lvl, g.socket('BandGlow'), g.socket('Rest')), nb.mul(hit, g.socket('HitGlow'))),
                  _dropg(nb, g, C))
    hp = nb.store(nb.store(hp, 'mx_glow', glow), 'mx_hue', rnd(0.0, 1.0, 6))
    hp = nb.store(nb.store(hp, 'mx_wins', nb.math('FLOOR', rnd(1.0, 3.99, 7))), 'mx_wrows',
                  nb.math('FLOOR', rnd(1.0, 2.99, 8)))
    hp = _storev(nb, hp, 'mxt_sz', nb.xyz(hw, hd, hh))
    hp = _store_all(nb, hp, nb.clamp(nb.madd(lvl, 0.6, nb.mul(hit, 0.6)), 0.0, 1.5), 0.0, rnd(0.0, 1.0, 9), hit)
    # the box, its facade coordinates (0..1 across and up) stored before it is placed
    cube = nb.node('GeometryNodeMeshCube', {'Size': (1.0, 1.0, 1.0), 'Vertices X': 2, 'Vertices Y': 2,
                                            'Vertices Z': 2}).outputs['Mesh']
    cube = nb.node('GeometryNodeSplitEdges', {'Mesh': cube}).outputs[0]
    bx, by, bz = nb.sep(nb.position())
    cube = _storev(nb, cube, 'mx_fac', nb.xyz(nb.add(bx, 0.5), nb.add(by, 0.5), nb.add(bz, 0.5)))
    cube = nb.store(cube, 'mx_part', 0.0)
    houses = _realize(nb, _inst(nb, hp, cube, scale=nb.named('mxt_sz', 'FLOAT_VECTOR')))
    # domes on some
    dome = nb.node('GeometryNodeMeshUVSphere', {'Segments': 16, 'Rings': 8, 'Radius': 0.5}).outputs['Mesh']
    dome = _keep(nb, dome, nb.compare('GREATER_EQUAL', nb.sep(nb.position())[2], -0.001))
    dome = nb.store(_storev(nb, dome, 'mx_fac', (0.5, 0.5, 2.0)), 'mx_part', 1.0)
    dp = _keep(nb, hp, _lt(nb, rnd(0.0, 1.0, 10), g.socket('Domes')))
    szx, szy, szz = nb.sep(nb.named('mxt_sz', 'FLOAT_VECTOR'))         # (stored: the index changed with the keep)
    dp = _setpos(nb, dp, pos=nb.vmath('ADD', nb.position(), nb.xyz(0.0, 0.0, nb.mul(szz, 0.5))))
    domes = _realize(nb, _inst(nb, dp, dome, scale=nb.xyz(nb.mul(szx, 0.8), nb.mul(szy, 0.8), nb.mul(szx, 0.7))))
    town = _join(nb, houses, domes)
    town = _drop_attr(nb, town, 'mxt_sz')
    nb.next_col()
    # the banner: a band of cloth hung across, sagging, rippling with the bass, fluttering on the kick
    bn = nb.node('GeometryNodeMeshGrid', {'Size X': 1.0, 'Size Y': 1.0, 'Vertices X': 96,
                                          'Vertices Y': 4}).outputs['Mesh']
    ux, uy, _uz = nb.sep(nb.position())
    u = nb.add(ux, 0.5)
    v = nb.add(uy, 0.5)
    bw = nb.mul(W, 0.9)
    xx = nb.mul(nb.sub(u, 0.5), bw)
    tsec = nb.div(C.frame, g.socket('FPS'))
    bass = _bass_avg(nb, C)
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    rip = nb.mul(nb.mul(nb.math('SINE', nb.sub(nb.mul(u, 9.0), nb.mul(tsec, 2.2))), g.socket('Ripple')),
                 nb.madd(nb.math('MINIMUM', bass, 1.5), 1.6, 0.4))
    flut = nb.mul(nb.math('SINE', nb.sub(nb.mul(u, 23.0), nb.mul(tsec, 9.0))), nb.mul(kick, 0.18))
    sag = nb.mul(g.socket('Sag'), nb.sub(1.0, _sq(nb, nb.sub(nb.mul(u, 2.0), 1.0))))
    bz_ = nb.sub(nb.add(nb.add(g.socket('BanZ'), nb.mul(v, 1.6)), nb.add(rip, flut)), sag)
    by_ = nb.add(nb.mul(nb.math('SINE', nb.mul(u, 3.1)), 1.2), nb.mul(v, 0.25))
    bn = _storev(nb, bn, 'mx_fac', nb.xyz(u, v, 3.0))
    bn = nb.store(bn, 'mx_part', 2.0)
    bn = _setpos(nb, bn, pos=nb.xyz(xx, nb.add(by_, 1.0), bz_))
    bn = _store_all(nb, bn, 0.0, 0.0, u, kick)
    bn = nb.store(nb.store(bn, 'mx_glow', 0.0), 'mx_hue', 0.0)
    bn = _keep(nb, bn, _gt(nb, g.socket('Banner'), 0.5))
    geo = _join(nb, town, bn)
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _defaults(g, t)
    return t


# ------------------------------------------------------------------------------------ MX Vortex
def build_vortex():
    t = new_tree('MX Vortex')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: each blade as long as its band', 'The hits that throw the confetti out',
                   'The waveform (unused)')
    g.panel('Pinwheel')
    g.inp('Blades', 'INT', 7, 1, 32, description='Hooked blades (his: 7)')
    g.inp('Ribbons', 'INT', 3, 1, 8, description='Ribbons a blade')
    g.inp('Radius', 'FLOAT', 1.2, 0.05, 50.0, subtype='DISTANCE')
    g.inp('Curl', 'FLOAT', 0.2, -3.0, 3.0, description='Turns each blade curls (his: 0.2)')
    g.inp('Hook', 'FLOAT', 2.4, 0.2, 8.0, description='How the curl tightens into a hook at the tip')
    g.inp('Ribbon Width', 'FLOAT', 0.04, 0.0005, 2.0, subtype='DISTANCE', key='RW')
    g.inp('Twist', 'FLOAT', 2.5, -20.0, 20.0, description='The ribbons\' twist along them (their sheen)')
    g.inp('Band Reach', 'FLOAT', 0.45, 0.0, 2.0, key='BandReach', description='How much longer a blade grows with '
          'its band')
    g.inp('Grow', 'FLOAT', 0.85, 0.0, 4.0, description='Its size at rest')
    g.inp('Bass Grow', 'FLOAT', 0.25, 0.0, 4.0, key='BassGrow', description='How much the bass swells it')
    g.inp('Spin per Beat', 'FLOAT', -0.05, -2.0, 2.0, key='SpinBeat', description='Turns it steps on every beat '
          '(eased)')
    g.inp('Spin', 'FLOAT', -0.04, -4.0, 4.0, description='Its steady turn (turns per bar)')
    g.panel('Confetti')
    g.inp('Confetti', 'INT', 320, 0, 20000, description='Hollow triangles round it (his: about 180 in view)')
    g.inp('Spread', 'FLOAT', 2.1, 0.05, 50.0, subtype='DISTANCE')
    g.inp('Bias', 'FLOAT', 0.85, 0.1, 4.0, description='Denser toward the middle (his: 0.85)')
    g.inp('Size', 'FLOAT', 0.06, 0.001, 2.0, subtype='DISTANCE')
    g.inp('Outline', 'FLOAT', 0.24, 0.02, 0.9, subtype='FACTOR', description='How much of each triangle is its frame')
    g.inp('Kick Throw', 'FLOAT', 0.45, 0.0, 5.0, key='Throw', description='How far the kick throws them out')
    g.inp('Cloud Spin', 'FLOAT', 0.06, -4.0, 4.0, key='CSpin', description='The cloud\'s turn (turns per bar)')
    g.inp('Near Shards', 'INT', 3, 0, 50, key='NearN', description='Shards drifting close to the camera (bokeh)')
    g.inp('Halo', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', description='The faint purple halo behind')
    g.inp('Halo Size', 'FLOAT', 4.5, 0.1, 100.0, subtype='DISTANCE', key='HaloSize')
    g.panel('Light')
    _glow_inputs(g, hit=1.0, rest=1.0, band=0.6)
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Vortex: the ribbons glowing white -> hot pink -> magenta -> violet, the '
          'confetti blue and pink, the halo purple')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    seed = g.socket('Seed')
    bclk = _smooth(nb, C, 'ch_beat')
    barc = _smooth(nb, C, 'ch_bar')
    bass = _bass_avg(nb, C)
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    hit = _hitnow(nb, g, C, react)
    dropg = _dropg(nb, g, C)
    STEPS = 48
    NA, NS = g.socket('Blades'), g.socket('Ribbons')
    nrib = _imul(nb, NA, NS)
    pts = _pts(nb, _imul(nb, nrib, STEPS))
    i = nb.index()
    rib = nb.math('FLOOR', nb.div(i, float(STEPS)))
    s = nb.div(nb.math('FLOORED_MODULO', i, float(STEPS)), float(STEPS - 1))
    a = nb.math('FLOOR', nb.div(rib, NS))
    kk = nb.math('FLOORED_MODULO', rib, NS)
    aid, rid = nb.float_to_int(a), nb.float_to_int(rib)
    # (his blade: r(s) = inner + (radius - inner) s^0.85, theta(s) = theta0 - 2 pi curl s^hook)
    th0 = nb.add(nb.mul(nb.div(a, NA), TAU), _rand(nb, -0.15, 0.15, aid, nb.add(seed, 1)))
    alen = _rand(nb, 0.75, 1.15, aid, nb.add(seed, 2))
    band = nb.mul(nb.math('FRACT', nb.mul(a, 0.618)), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.7))
    lvl = _lvl(nb, g, C.spec_at(src, C.frame, band))
    ln = nb.mul(nb.mul(alen, nb.switch('FLOAT', _gt(nb, kk, 0.5), 1.0, _rand(nb, 0.72, 1.0, rid, nb.add(seed, 3)))),
                nb.madd(lvl, g.socket('BandReach'), 1.0))
    dth = nb.mul(nb.sub(kk, nb.mul(nb.sub(NS, 1.0), 0.5)), _rand(nb, 0.05, 0.11, rid, nb.add(seed, 4)))
    cu = nb.mul(g.socket('Curl'), _rand(nb, 0.85, 1.15, rid, nb.add(seed, 5)))
    rr = nb.mul(nb.madd(nb.math('POWER', s, 0.85), nb.sub(g.socket('Radius'), 0.06), 0.06), ln)
    th = nb.sub(nb.madd(dth, nb.add(1.0, s), th0), nb.mul(nb.mul(cu, TAU), nb.math('POWER', s, g.socket('Hook'))))
    ph = _rand(nb, 0.0, TAU, rid, nb.add(seed, 6))
    depth = nb.mul(nb.mul(nb.math('SINE', nb.madd(s, 3.0, ph)), s), 0.18)
    pts = _setpos(nb, pts, pos=nb.xyz(nb.mul(rr, nb.math('COSINE', th)), depth, nb.mul(rr, nb.math('SINE', th))))
    wk = nb.mul(g.socket('RW'), _rand(nb, 0.55, 1.1, rid, nb.add(seed, 7)))
    pts = nb.store(pts, 'mx_s', s)
    pts = nb.store(pts, 'mxv_w', nb.mul(wk, nb.math('POWER', nb.math('MAXIMUM', nb.math('SINE', nb.mul(s, math.pi)),
                                                                          0.0), 0.7)))
    pts = nb.store(pts, 'mxv_tilt', nb.madd(s, g.socket('Twist'), ph))
    glow = nb.mul(nb.add(nb.madd(lvl, g.socket('BandGlow'), g.socket('Rest')), nb.mul(hit, g.socket('HitGlow'))),
                  dropg)
    pts = nb.store(nb.store(pts, 'mx_glow', glow), 'mx_part', 0.0)
    pts = _store_all(nb, pts, nb.clamp(nb.madd(lvl, 0.6, nb.mul(hit, 0.5)), 0.0, 1.5), 0.0, s, hit)
    cv = nb.node('GeometryNodePointsToCurves', {'Points': pts, 'Curve Group ID': rid}).outputs[0]
    cv = nb.node('GeometryNodeSetCurveTilt', {'Curve': cv, 'Tilt': nb.named('mxv_tilt')}).outputs[0]
    prof = nb.node('GeometryNodeCurvePrimitiveLine', {'Start': (-0.5, 0.0, 0.0), 'End': (0.5, 0.0, 0.0)}).outputs[0]
    prof = nb.node('GeometryNodeResampleCurve', {'Curve': prof, 'Count': 3}).outputs[0]
    pfx = nb.sep(nb.position())[0]
    prof = nb.store(prof, 'mx_v', nb.add(pfx, 0.5))
    # (the ribbon's width: Curve to Mesh's Scale - Blender 5 no longer reads the curve's radius)
    ribbons = nb.node('GeometryNodeCurveToMesh', {'Curve': cv, 'Profile Curve': prof, 'Scale': nb.named('mxv_w'),
                                                  'Fill Caps': False}).outputs[0]
    ribbons = _drop_attr(nb, ribbons, 'mxv_w', 'mxv_tilt')
    # the spin (stepped on the beat) and the growth (the bass), about the view axis (y)
    spin = nb.mul(nb.add(nb.mul(_stepped(nb, bclk, 3.0), g.socket('SpinBeat')), nb.mul(barc, g.socket('Spin'))), TAU)
    grow = nb.madd(nb.math('MINIMUM', bass, 1.5), g.socket('BassGrow'), g.socket('Grow'))
    rx, ry, rz = nb.sep(nb.position())
    sx, sz = _rot_xy(nb, rx, rz, spin)
    ribbons = _setpos(nb, ribbons, pos=nb.vmath('SCALE', nb.xyz(sx, ry, sz), scale=grow))
    nb.next_col()
    # the confetti: hollow triangles in a ball, denser toward the middle, thrown out on the kick, turning
    tri = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 3, 'Radius': 1.0}).outputs['Curve']
    olp = nb.node('GeometryNodeCurvePrimitiveLine', {'Start': nb.xyz(nb.mul(g.socket('Outline'), -1.0), 0.0, 0.0),
                                                     'End': (0.0, 0.0, 0.0)}).outputs[0]
    tri_m = nb.node('GeometryNodeCurveToMesh', {'Curve': tri, 'Profile Curve': olp, 'Fill Caps': False}).outputs[0]
    NC = g.socket('Confetti')
    cp = _pts(nb, NC)
    j = nb.index()
    zz = _rand(nb, -1.0, 1.0, j, nb.add(seed, 11))
    aa = _rand(nb, 0.0, TAU, j, nb.add(seed, 12))
    rq = nb.math('SQRT', nb.math('MAXIMUM', nb.sub(1.0, _sq(nb, zz)), 0.0))
    rad = nb.mul(nb.mul(g.socket('Spread'), nb.math('POWER', _rand(nb, 0.0, 1.0, j, nb.add(seed, 13)), g.socket('Bias'))),
                 nb.madd(kick, g.socket('Throw'), grow))
    cs_ = nb.mul(nb.add(nb.mul(barc, g.socket('CSpin')), nb.mul(_stepped(nb, bclk, 3.0), 0.02)), TAU)
    cx_, cy_ = nb.mul(nb.mul(rq, nb.math('COSINE', aa)), rad), nb.mul(nb.mul(rq, nb.math('SINE', aa)), rad)
    cx2, cz2 = _rot_xy(nb, cx_, nb.mul(zz, rad), cs_)
    cp = _setpos(nb, cp, pos=nb.xyz(cx2, cy_, cz2))
    crot = _euler_rot(nb, _rand(nb, 0.0, TAU, j, nb.add(seed, 14)), _rand(nb, 0.0, TAU, j, nb.add(seed, 15)),
                      nb.add(_rand(nb, 0.0, TAU, j, nb.add(seed, 16)), nb.mul(barc, 2.0)))
    csz = nb.mul(g.socket('Size'), _rand(nb, 0.6, 1.25, j, nb.add(seed, 17)))
    cp = nb.store(cp, 'mx_pick', nb.math('FLOOR', _rand(nb, 0.0, 1.999, j, nb.add(seed, 18))))
    cp = nb.store(cp, 'mx_glow', nb.mul(nb.mul(_rand(nb, 0.6, 1.4, j, nb.add(seed, 19)), nb.madd(hit, 0.6, 1.0)),
                                       dropg))
    cp = nb.store(cp, 'mx_part', 1.0)
    cp = _store_all(nb, cp, nb.clamp(nb.mul(hit, 0.5)), 0.0, 0.0, kick)
    conf = _realize(nb, _inst(nb, cp, tri_m, rot=crot, scale=csz))
    # near shards: a few big triangles drifting close to the camera (the DOF blurs them to bokeh)
    npts = _pts(nb, g.socket('NearN'))
    q = nb.index()
    tsec = nb.div(C.frame, g.socket('FPS'))
    npos = nb.xyz(nb.add(_rand(nb, -1.2, 1.2, q, nb.add(seed, 21)), nb.mul(nb.math('SINE', nb.madd(tsec, 0.1, q)), 0.2)),
                  _rand(nb, -14.0, -10.0, q, nb.add(seed, 22)),
                  nb.add(_rand(nb, -0.7, 0.7, q, nb.add(seed, 23)), nb.mul(nb.math('COSINE', nb.madd(tsec, 0.08, q)),
                                                                           0.15)))
    npts = _setpos(nb, npts, pos=npos)
    npts = nb.store(nb.store(npts, 'mx_pick', nb.math('FLOOR', _rand(nb, 0.0, 1.999, q, nb.add(seed, 24)))),
                    'mx_glow', 0.15)
    npts = nb.store(npts, 'mx_part', 1.0)
    npts = _store_all(nb, npts, 0.0, 0.0, 0.0, 0.0)
    near = _realize(nb, _inst(nb, npts, tri_m, rot=_euler_rot(nb, 1.4, _rand(nb, 0.0, TAU, q, nb.add(seed, 25)), 0.3),
                              scale=nb.mul(g.socket('Size'), 0.6)))
    # the halo: a card behind, its glow falling off from the middle
    halo = nb.node('GeometryNodeMeshGrid', {'Size X': 2.0, 'Size Y': 2.0, 'Vertices X': 2,
                                            'Vertices Y': 2}).outputs['Mesh']
    halo = _storev(nb, halo, 'mx_cuv', nb.vmath('ADD', nb.vmath('SCALE', nb.position(), scale=0.5), (0.5, 0.5, 0.0)))
    hs = nb.mul(g.socket('HaloSize'), grow)
    halo = nb.node('GeometryNodeTransform', {'Geometry': halo, 'Translation': (0.0, 2.5, 0.0),
                                             'Rotation': (math.pi / 2.0, 0.0, 0.0),
                                             'Scale': nb.xyz(hs, hs, 1.0)}).outputs[0]
    halo = nb.store(nb.store(halo, 'mx_part', 2.0), 'mx_glow', nb.mul(nb.madd(nb.math('MINIMUM', bass, 1.5), 0.8, 0.6),
                                                                      dropg))
    halo = _store_all(nb, halo, 0.0, 0.0, 0.0, 0.0)
    halo = _keep(nb, halo, _gt(nb, g.socket('Halo'), 0.5))
    geo = _join(nb, ribbons, conf, near, halo)
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _defaults(g, t)
    return t


BUILDERS = {'MX MoonSurface': build_moon_surface, 'MX CloudSky': build_cloud_sky, 'MX PaintTown': build_paint_town,
            'MX Vortex': build_vortex}
from .groups_v36 import V37_CHANGED  # noqa: E402
for _n, _b in BUILDERS.items():
    _b.version = V37_CHANGED.get(_n, V36_VERSION)
