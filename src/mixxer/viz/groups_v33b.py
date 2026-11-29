"""v33 wave 2 visualizers (geometry nodes), the music read like groups.py's (MX_DATA_*: plays, scrubs and renders
exactly, nothing running at render time):

  MX Blaster     Iago Mota's energy blaster ("Some More Simulations"): a beam from a glowing muzzle, a delay line along
                 it (the point d metres out shows the song of d / Light Speed ago), so every kick fires a white-hot
                 bolt down the beam that cools to the accent and burns out; wisps tearing off the bolts into curls the
                 further they fly; shockwave rings at the muzzle (each ring a moment: the kick sends one out through
                 them); each wisp its band
  MX GlyphStreet wo1fs' glyph street (their places S8 and S16): flown down a street between two walls of glyph
                 columns crawling down - each column a band, its glyphs lit from the street up as high as its band is
                 loud; a delay line down the street (every hit a wave of light racing away down both walls); fins
                 jutting out, slabs bridging the canyon, dark wet pavers
  MX TVWall      wo1fs' wall of sets (their place S2): tube TVs on metal shelves, each glowing its own way (static,
                 colour bars, no-signal blue, green phosphor, a scope tracing the waveform) and each its band: a set's
                 power is its band's level, so as the band dies its picture collapses to a line, then a dot; a few sets
                 burst into static on every kick, some roll on the snare
  MX PixelSort   Bad Normals' pixel sort (Feb 2026): streaks hanging off a dark turning stone as if its pixels were
                 sorted down the frame - each the colour of where it hangs from, as long as its band is loud (lows on
                 the left), in pixel steps; every kick a melt down all of them, the hits' light dripping down them
  MX FibreEye    MTR Animation's fibre eye (his "Geometry Nodes Are Getting INSANE" opening; wo1fs' eye in its
                 socket): an eyeball whose iris is hundreds of fibres from the pupil to the rim, each its band round
                 the iris; the pupil opening on the kick; every hit a ring of light running out through the fibres;
                 the eye looking round in jumps on the beat; the white veined, the veins flaring on the kick
"""
import math

from .groups import REACT_CHANNELS, SPEC_SOURCES, WAVE_SOURCES, Ctx, _join, _menu_default, data_inputs
from .groups_art import _rand, _store_all
from .groups_v26 import _mirror_band, _stepped
from .groups_v29b import _at_t, _beat_corners, _corner_bend, _euler_rot, _hits, _imul, _keep, _light_inputs, \
    _moment, _peak, _smooth, _spec_t
from .nodes import NB, Iface, new_tree

V33B_VERSION = 1
# v34 (round 7): groups changed since, at their own versions (the rest stay at V33B_VERSION)
V34B_VERSIONS = {'MX GlyphStreet': 3, 'MX TVWall': 2,      # (v35: the TV Wall's audio inspectors)
                 'MX PixelSort': 3,                        # (v37: Your Object; v38: his painting)
                 'MX FibreEye': 2}                         # (v38: a pair of eyes)
TAU = 2 * math.pi


def _menus(nb, g):
    return (nb.menu_switch(g.socket('Source'), SPEC_SOURCES), nb.menu_switch(g.socket('React'), REACT_CHANNELS),
            nb.menu_switch(g.socket('WSource'), WAVE_SOURCES))


def _source_inputs(g, spec, react, wave):
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description=spec)
    g.inp('React To', 'MENU', key='React', description=react)
    g.inp('Waveform', 'MENU', key='WSource', description=wave)


def _defaults(g, t):
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    _menu_default(g, 'WSource', 'Mix')
    t['mx_version'] = V34B_VERSIONS.get(t.name, V33B_VERSION)


def _grid_pts(nb, count, per):
    """count x per points: (geometry, item index (float), item id (int), place along it 0..1)."""
    pts = nb.node('GeometryNodePoints', {'Count': _imul(nb, count, per), 'Radius': 0.01}).outputs[0]
    i = nb.index()
    fi = nb.math('FLOOR', nb.div(i, per))
    u = nb.div(nb.math('FLOORED_MODULO', i, per), nb.math('MAXIMUM', nb.sub(per, 1.0), 1.0))
    return pts, fi, nb.float_to_int(fi), u


def _tubes(nb, pts, gid, radius, res=3, scale=None, cyclic=False):
    cv = nb.node('GeometryNodePointsToCurves', {'Points': pts, 'Curve Group ID': gid}).outputs[0]
    if cyclic:
        cv = nb.node('GeometryNodeSetSplineCyclic', {'Geometry': cv, 'Cyclic': True}).outputs[0]
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': res, 'Radius': radius}).outputs['Curve']
    ins = {'Curve': cv, 'Profile Curve': prof, 'Fill Caps': False}
    if scale is not None:
        ins['Scale'] = scale
    return nb.node('GeometryNodeCurveToMesh', ins).outputs[0]


def _noise4(nb, vec, w, scale=1.0, detail=2.0):
    nz = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '4D'},
                 inputs={'Vector': vec, 'W': w, 'Scale': scale, 'Detail': detail})
    return nb.vmath('SCALE', nb.vmath('SUBTRACT', nb.out(nz, 'Color'), (0.5, 0.5, 0.5)), scale=2.0)


def _lvl(nb, g, v):
    return nb.math('MINIMUM', nb.math('POWER', nb.math('MAXIMUM', v, 0.0), g.socket('Curve')), 1.3)


def _instanced(nb, pts, inst):
    """inst on every point, realized (the points' attributes on every vertex of their copy)."""
    iop = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': inst}).outputs[0]
    return nb.node('GeometryNodeRealizeInstances', {'Geometry': iop}).outputs[0]


def _unit(nb, kind='CUBE', vx=2, vy=2):
    """A unit cube (corners 0..1 stored as mx_q) or a unit grid (-0.5..0.5 in x, y, stored as mx_q)."""
    if kind == 'CUBE':
        m = nb.node('GeometryNodeMeshCube', {'Size': (1.0, 1.0, 1.0), 'Vertices X': 2, 'Vertices Y': 2,
                                             'Vertices Z': 2}).outputs['Mesh']
        return nb.store(m, 'mx_q', nb.vmath('ADD', nb.position(), (0.5, 0.5, 0.5)), 'FLOAT_VECTOR')
    m = nb.node('GeometryNodeMeshGrid', {'Size X': 1.0, 'Size Y': 1.0, 'Vertices X': vx,
                                         'Vertices Y': vy}).outputs['Mesh']
    return nb.store(m, 'mx_q', nb.position(), 'FLOAT_VECTOR')


def _turned(nb, lx, ly, ang):
    c, s = nb.math('COSINE', ang), nb.math('SINE', ang)
    return nb.sub(nb.mul(lx, c), nb.mul(ly, s)), nb.add(nb.mul(lx, s), nb.mul(ly, c))


# ------------------------------------------------------------------------------------ MX Blaster (Iago Mota)
def build_blaster():
    t = new_tree('MX Blaster')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: each wisp its band (the beam itself glows with the lows)',
                   'The hits that fire a bolt down the beam', "The waveform whose peaks are the bolts' light")
    g.panel('Beam')
    g.inp('Length', 'FLOAT', 14.0, 0.5, 500.0, subtype='DISTANCE', description='From the muzzle to where the bolts '
          'burn out')
    g.inp('Points', 'INT', 260, 8, 4000, description='Points along the beam and along each wisp')
    g.inp('Bolt Width', 'FLOAT', 0.07, 0.0, 5.0, subtype='DISTANCE', key='BoltW', description="A bolt's radius")
    g.inp('Core', 'FLOAT', 0.006, 0.0, 1.0, subtype='DISTANCE', description="The beam's radius between the bolts")
    g.inp('Muzzle', 'FLOAT', 0.16, 0.0, 5.0, subtype='DISTANCE', description="The glowing muzzle's radius")
    g.panel('Wisps')
    g.inp('Wisps', 'INT', 40, 0, 2000, description='Filaments tearing off the bolts')
    g.inp('Tear', 'FLOAT', 0.9, 0.0, 20.0, subtype='DISTANCE', description='How far the wisps have torn off the beam '
          'by the time a bolt burns out')
    g.inp('Tear Time (s)', 'FLOAT', 0.35, 0.01, 10.0, key='TearT', description='How quickly they tear off: half the '
          'way in this long')
    g.inp('Curl Scale', 'FLOAT', 0.9, 0.01, 20.0, key='CScale')
    g.inp('Curl Speed', 'FLOAT', 0.5, 0.0, 20.0, key='CSpeed', description='How fast the curls flow')
    g.inp('Wisp Glow', 'FLOAT', 0.7, 0.0, 20.0, key='WispGlow')
    g.inp('Wisp Width', 'FLOAT', 0.004, 0.0002, 0.5, subtype='DISTANCE', key='WispW')
    g.panel('Rings')
    g.inp('Rings', 'INT', 7, 0, 64, description='Shockwave rings round the muzzle, each a moment: a kick sends a '
          'wave out through them')
    g.inp('Ring Size', 'FLOAT', 1.3, 0.01, 50.0, subtype='DISTANCE', key='RSize', description="The outermost ring's "
          'radius')
    g.inp('Ring Speed', 'FLOAT', 5.0, 0.1, 500.0, key='RSpeed', description='How fast a shockwave grows (m/s)')
    g.inp('Ring Push', 'FLOAT', 0.5, 0.0, 10.0, key='RPush', description='How far forward the rings are pushed as '
          'they grow (a cone)')
    g.inp('Ring Width', 'FLOAT', 0.012, 0.0005, 1.0, subtype='DISTANCE', key='RW')
    g.panel('Light')
    _light_inputs(g, 22.0, 4.0, 0.15, 'How fast a bolt flies down the beam (m/s): the point d metres from the muzzle '
                  'shows the song of d / speed seconds ago')
    g.inp('Cooling (s)', 'FLOAT', 0.5, 0.01, 20.0, key='Cool', description='How long a bolt takes to cool from '
          'white-hot to the accent')
    g.inp('Band Glow', 'FLOAT', 0.6, 0.0, 20.0, key='BandGlow')
    g.inp('Curve', 'FLOAT', 2.0, 0.25, 8.0)
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Filament: white-hot when fresh, the accent as it cools, faded when old')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    seed, fps = g.socket('Seed'), g.socket('FPS')
    tsec = nb.div(C.frame, fps)
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    bass = _smooth(nb, C, 'ch_bass')
    dropg = nb.madd(_smooth(nb, C, 'ch_drop'), g.socket('DropGlow'), 1.0)
    L, P = g.socket('Length'), g.socket('Points')
    half = nb.mul(L, 0.5)
    Lm = nb.math('MAXIMUM', L, 0.01)
    cool_s = nb.math('MAXIMUM', g.socket('Cool'), 0.01)

    def light(x):
        """x metres from the muzzle -> (the hit there, how fresh it still is 1..0, its age in s, its song frame)."""
        d, tt, ft = _moment(nb, g, C, x)
        hit = nb.mul(_hits(nb, g, C, react, ft),
                     nb.math('MINIMUM', nb.mul(_peak(nb, C, wsrc, nb.div(ft, fps)), 2.0), 1.0))
        age = nb.div(d, nb.math('MAXIMUM', g.socket('LSpeed'), 0.01))
        fresh = nb.math('EXPONENT', nb.div(nb.mul(age, -1.0), cool_s))
        fresh = nb.mul(fresh, nb.map_range(nb.div(x, Lm), 0.8, 1.0, 1.0, 0.0, interp='SMOOTHSTEP'))
        return hit, fresh, age, ft

    def agef(age, extra=0.0):
        """The Filament's age ramp: white-hot at 0.1, the accent by 0.4, faded from 0.55 on."""
        return nb.clamp(nb.madd(nb.div(age, cool_s), 0.3, 0.1 + extra), 0.0, 1.0)
    nb.next_col()
    # ---- the beam: one curve from the muzzle, thick and white-hot where a bolt is
    pts = nb.node('GeometryNodePoints', {'Count': P, 'Radius': 0.01}).outputs[0]
    u = nb.div(nb.index(), nb.math('MAXIMUM', nb.sub(P, 1.0), 1.0))
    x = nb.mul(u, L)
    hit, fresh, age, _f = light(x)
    hc = nb.mul(hit, fresh)
    pts = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Position': nb.xyz(nb.sub(x, half), 0.0, 0.0)}).outputs[0]
    glow = nb.mul(nb.add(nb.madd(bass, nb.mul(g.socket('BandGlow'), 0.5), g.socket('Rest')),
                         nb.mul(hc, g.socket('HitGlow'))), dropg)
    pts = _store_all(nb, pts, nb.clamp(nb.mul(hc, 1.2), 0.0, 1.5), agef(age), u, hit)
    pts = nb.store(nb.store(pts, 'mx_glow', glow), 'mx_part', 0.0)
    pts = nb.store(pts, 'mx_rad', nb.madd(nb.math('SQRT', nb.math('MAXIMUM', hc, 0.0)), g.socket('BoltW'),
                                          g.socket('Core')))
    beam = _tubes(nb, pts, 0, 1.0, res=6, scale=nb.named('mx_rad'))
    nb.next_col()
    # ---- the wisps: along the beam, torn off it the older the bolt, curling on a flowing noise
    wp, wi, wid, wu = _grid_pts(nb, g.socket('Wisps'), P)
    wx = nb.mul(wu, L)
    whit, wfresh, wage, wft = light(wx)
    tear = nb.mul(g.socket('Tear'), nb.sub(1.0, nb.math('EXPONENT', nb.div(nb.mul(wage, -0.693),
                                                                          g.socket('TearT')))))
    curl = _noise4(nb, nb.xyz(nb.mul(wx, g.socket('CScale')), nb.mul(wi, 0.37), 0.0),
                   nb.madd(tsec, g.socket('CSpeed'), nb.mul(wi, 0.11)))
    cx, cy, cz = nb.sep(curl)
    wa = _rand(nb, 0.0, TAU, wid, nb.math('ADD', seed, 11.0))
    wpos = nb.xyz(nb.madd(nb.mul(cx, 0.3), tear, nb.sub(wx, half)),
                  nb.mul(nb.madd(nb.math('COSINE', wa), 0.6, cy), tear),
                  nb.mul(nb.madd(nb.math('SINE', wa), 0.6, cz), tear))
    wp = nb.node('GeometryNodeSetPosition', {'Geometry': wp, 'Position': wpos}).outputs[0]
    band = nb.mul(_rand(nb, 0.0, 1.0, wid, nb.math('ADD', seed, 12.0)), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.8))
    wl = _lvl(nb, g, _spec_t(nb, C, src, wft, band))
    wglow = nb.mul(nb.mul(nb.add(nb.madd(wl, nb.mul(g.socket('BandGlow'), 0.4), nb.mul(g.socket('Rest'), 0.4)),
                                 nb.mul(whit, g.socket('WispGlow'))), wfresh), dropg)
    wp = _store_all(nb, wp, nb.clamp(nb.mul(nb.mul(whit, wfresh), 0.8), 0.0, 1.5), agef(wage, 0.08), wu, whit)
    wp = nb.store(nb.store(wp, 'mx_glow', wglow), 'mx_part', 1.0)
    wisps = _tubes(nb, wp, wid, g.socket('WispW'))
    nb.next_col()
    # ---- the muzzle's shockwave rings: ring j at radius r shows the hit of r / Ring Speed ago
    RP = 56
    rp, ri, rid, ru = _grid_pts(nb, g.socket('Rings'), RP)
    ru = nb.mul(ru, (RP - 1.0) / RP)
    R = nb.math('MAXIMUM', g.socket('Rings'), 1.0)
    rho = nb.mul(nb.div(nb.add(ri, 0.5), R), g.socket('RSize'))
    rage = nb.div(rho, g.socket('RSpeed'))
    rft = nb.sub(C.frame, nb.mul(rage, fps))
    rhit = nb.mul(_hits(nb, g, C, react, rft), nb.math('MINIMUM', nb.mul(_peak(nb, C, wsrc, nb.div(rft, fps)), 2.0),
                                                       1.0))
    ang = nb.mul(ru, TAU)
    rp = nb.node('GeometryNodeSetPosition', {'Geometry': rp, 'Position': nb.xyz(
        nb.madd(rho, g.socket('RPush'), nb.mul(half, -1.0)), nb.mul(rho, nb.math('COSINE', ang)),
        nb.mul(rho, nb.math('SINE', ang)))}).outputs[0]
    rfade = nb.sub(1.0, nb.mul(nb.div(ri, R), 0.7))
    rp = _store_all(nb, rp, nb.clamp(nb.mul(rhit, 0.9), 0.0, 1.5), agef(rage), ru, rhit)
    rp = nb.store(nb.store(rp, 'mx_glow', nb.mul(nb.mul(nb.mul(rhit, g.socket('HitGlow')), rfade), dropg)),
                  'mx_part', 2.0)
    rp = nb.store(rp, 'mx_rad', nb.mul(g.socket('RW'), nb.madd(rhit, 1.0, 0.4)))
    rings = _tubes(nb, rp, rid, 1.0, scale=nb.named('mx_rad'), cyclic=True)
    rings = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'},
                    inputs={'Switch': nb.compare('GREATER_THAN', g.socket('Rings'), 0), 'True': rings}).outputs[0]
    # ---- the muzzle: a ball swelling and flaring on the kick
    mz = nb.node('GeometryNodeMeshIcoSphere', {'Radius': nb.mul(g.socket('Muzzle'), nb.madd(kick, 0.7, 1.0)),
                                               'Subdivisions': 3}).outputs['Mesh']
    mz = nb.node('GeometryNodeTransform', {'Geometry': mz, 'Translation': nb.xyz(nb.mul(half, -1.0), 0.0, 0.0)}).outputs[0]
    mz = _store_all(nb, mz, nb.madd(kick, 0.6, 0.6), 0.1, 0.0, kick)
    mz = nb.store(nb.store(mz, 'mx_glow', nb.mul(nb.madd(kick, 3.0, 0.6), dropg)), 'mx_part', 3.0)
    mz = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'},
                 inputs={'Switch': nb.compare('GREATER_THAN', g.socket('Muzzle'), 0.0), 'True': mz}).outputs[0]
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': _join(nb, beam, wisps, rings, mz),
                                              'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _defaults(g, t)
    return t


# ------------------------------------------------------------------------------------ MX GlyphStreet (wo1fs)
def build_glyph_street():
    t = new_tree('MX GlyphStreet')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: each glyph column its band, lit from the street up as high as its band is loud',
                   'The hits that flash the columns (born at the front, racing away down the street)',
                   "The waveform whose peaks are the hits' light")
    g.panel('Street')
    g.inp('Width', 'FLOAT', 9.0, 0.5, 200.0, subtype='DISTANCE', description='The clear street between the columns')
    g.inp('Height', 'FLOAT', 16.0, 0.5, 500.0, subtype='DISTANCE', description='How tall the walls are')
    g.inp('Length', 'FLOAT', 96.0, 4.0, 2000.0, subtype='DISTANCE', description='How far down the street the walls '
          'run (they wrap)')
    g.inp('Near End', 'FLOAT', -4.0, -1000.0, 1000.0, subtype='DISTANCE', key='Near', description='Where they pass '
          'behind the camera')
    g.inp('Column Width', 'FLOAT', 1.1, 0.05, 50.0, subtype='DISTANCE', key='ColW')
    g.inp('Height Jitter', 'FLOAT', 0.45, 0.0, 1.0, subtype='FACTOR', key='HJit', description='Columns of different '
          'heights (0: one straight top)')
    g.inp('Depth Jitter', 'FLOAT', 0.7, 0.0, 50.0, subtype='DISTANCE', key='DJit', description='How far the columns '
          'stand out of the walls, each its own')
    g.inp('Fins', 'FLOAT', 0.05, 0.0, 1.0, subtype='FACTOR', description='The share of columns jutting out into the '
          'street as fins')
    g.inp('Fin Depth', 'FLOAT', 2.4, 0.05, 100.0, subtype='DISTANCE', key='FinD')
    g.inp('Bridges', 'INT', 0, 0, 64, description='Slabs bridging the street high up (the canyon)')
    g.panel('Glyphs')
    g.inp('Glyph Size', 'FLOAT', 0.42, 0.01, 10.0, subtype='DISTANCE', key='GSize', description='How tall a glyph is '
          '(each column its own size round it)')
    g.inp('Size Jitter', 'FLOAT', 0.5, 0.0, 1.0, subtype='FACTOR', key='SJit')
    g.inp('Crawl', 'FLOAT', 1.2, -50.0, 50.0, description='How fast the glyphs crawl down the columns (glyphs a '
          'second, each column its own speed round it)')
    g.inp('Beat Shuffle', 'FLOAT', 0.12, 0.0, 1.0, subtype='FACTOR', key='Shuffle', description='The share of glyphs '
          'changing on every beat')
    g.panel('Light')
    _light_inputs(g, 45.0, 2.0, 0.12, 'How fast the light runs down the street (m/s): the column d metres ahead shows '
                  'the song of d / speed seconds ago')
    g.inp('Band Glow', 'FLOAT', 1.4, 0.0, 20.0, key='BandGlow', description='How bright the lit glyphs are')
    g.inp('Curve', 'FLOAT', 1.5, 0.25, 8.0)
    g.inp('Floor Lit', 'FLOAT', 0.08, 0.0, 1.0, subtype='FACTOR', key='FloorLit', description='How high a column is '
          'always lit, however quiet its band')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.inp('Fade (m)', 'FLOAT', 70.0, 0.5, 1000.0, subtype='DISTANCE', key='Fade')
    g.panel('Flight')
    g.inp('Speed (m per beat)', 'FLOAT', 2.5, -100.0, 100.0, key='Speed')
    g.inp('Ease', 'FLOAT', 1.0, 1.0, 8.0, description='1: an even glide at the tempo; higher: a surge on each beat')
    g.inp('Corners', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='v34: 1: the street turns a sharp 90 '
          'degrees round a corner on the beat (round a square of blocks: keep the street shorter than the loop)')
    g.inp('Corner Every (beats)', 'FLOAT', 4.0, 0.25, 64.0, key='CornerBeats', description='v34: a straight and its '
          'corner take this many beats, every turn starting on the beat')
    g.inp('Turn Beats', 'FLOAT', 0.5, 0.05, 16.0, key='TurnBeats', description='v34: the beats a turn takes')
    g.inp('Corner Radius', 'FLOAT', 6.0, 0.5, 100.0, subtype='DISTANCE', key='CornerR', description='v34: how tight '
          'the corners are (wider than half the street, or the inner wall folds)')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Glyph Walls: the glyphs on the columns, dark concrete, wet pavers (or a '
          'hologram floor: MX Holo)')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    seed, fps = g.socket('Seed'), g.socket('FPS')
    tsec = nb.div(C.frame, fps)
    bclk = _smooth(nb, C, 'ch_beat')
    dropg = nb.madd(_smooth(nb, C, 'ch_drop'), g.socket('DropGlow'), 1.0)
    flown = nb.mul(_stepped(nb, bclk, g.socket('Ease')), g.socket('Speed'))
    # (v34: Corners - flown round a square loop instead, every turn on the beat: the street laid out along the loop)
    corners = nb.compare('GREATER_THAN', g.socket('Corners'), 0.5)
    cam_m, stl = _beat_corners(nb, bclk, g.socket('Speed'), g.socket('CornerBeats'), g.socket('TurnBeats'),
                               g.socket('CornerR'))
    flown = nb.switch('FLOAT', corners, flown, cam_m)
    L, colw = g.socket('Length'), g.socket('ColW')
    Lm = nb.math('MAXIMUM', L, 0.01)
    w2 = nb.mul(g.socket('Width'), 0.5)
    wallx = nb.add(nb.add(w2, g.socket('DJit')), 0.05)          # where the walls stand (the columns stand out)
    near = g.socket('Near')
    per = nb.math('CEIL', nb.div(L, nb.math('MAXIMUM', colw, 0.01)))
    nb.next_col()
    # ---- one point a column: which wall, where along it (flown toward you and wrapped), its size, its music
    pts = nb.node('GeometryNodePoints', {'Count': nb.mul(per, 2.0), 'Radius': 0.01}).outputs[0]
    i = nb.index()
    s = nb.sub(nb.mul(nb.compare('GREATER_EQUAL', i, per), 2.0), 1.0)
    k = nb.math('FLOORED_MODULO', i, per)

    def rnd(salt, lo=0.0, hi=1.0):
        return _rand(nb, lo, hi, i, nb.math('ADD', seed, float(salt)))
    y = nb.madd(nb.math('FRACT', nb.div(nb.sub(nb.mul(k, colw), flown), Lm)), L, near)
    h = nb.mul(g.socket('Height'), nb.sub(1.0, nb.mul(g.socket('HJit'), nb.math('POWER', rnd(1), 2.0))))
    dj = nb.mul(g.socket('DJit'), rnd(2))
    fin = nb.compare('LESS_THAN', rnd(3), g.socket('Fins'))
    d, tt, ft = _moment(nb, g, C, nb.madd(colw, 0.5, y))
    hit = nb.mul(_hits(nb, g, C, react, ft), nb.math('MINIMUM', nb.mul(_peak(nb, C, wsrc, nb.div(ft, fps)), 2.0), 1.0))
    tri = nb.math('ABSOLUTE', nb.sub(nb.mul(nb.math('FRACT', nb.div(nb.madd(nb.compare('GREATER_THAN', s, 0.0), 7.0, k),
                                                                     24.0)), 2.0), 1.0))
    band = nb.mul(nb.sub(1.0, tri), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.85))   # bands sweeping up and down
    lvl = _lvl(nb, g, _spec_t(nb, C, src, ft, band))
    lit = nb.clamp(nb.madd(lvl, nb.sub(1.0, g.socket('FloorLit')), g.socket('FloorLit')), 0.0, 1.0)
    ahead = nb.math('MAXIMUM', nb.sub(y, near), 0.0)
    yn = nb.div(ahead, Lm)
    fade = nb.mul(nb.math('EXPONENT', nb.div(nb.mul(ahead, -1.0), g.socket('Fade'))),
                  nb.mul(nb.map_range(yn, 0.86, 1.0, 1.0, 0.0, interp='SMOOTHSTEP'),
                         nb.map_range(yn, 0.0, 0.03, 0.0, 1.0, interp='SMOOTHSTEP')))
    gsz = nb.mul(g.socket('GSize'), nb.madd(nb.sub(rnd(4), 0.5), g.socket('SJit'), 1.0))
    crawl = nb.mul(nb.mul(tsec, g.socket('Crawl')), rnd(5, 0.5, 1.5))
    for nm, v in (('mx_y', y), ('mx_h', h), ('mx_dj', dj), ('mx_fin', fin), ('mx_s', s), ('mx_gsz', gsz)):
        pts = nb.store(pts, nm, v)
    # (what the glyphs' surface reads, packed in vectors: EEVEE takes only so many attributes a material)
    for nm, v in (('mx_gla', nb.xyz(lit, nb.mul(hit, g.socket('HitGlow')), nb.mul(fade, dropg))),
                  ('mx_glb', nb.xyz(g.socket('BandGlow'), g.socket('Rest'), rnd(6, 0.5, 1.0))),
                  ('mx_glc', nb.xyz(crawl, i, nb.math('FLOOR', bclk)))):
        pts = nb.store(pts, nm, v, 'FLOAT_VECTOR')
    pts = _store_all(nb, pts, nb.clamp(nb.madd(lvl, 0.6, nb.mul(hit, 0.6)), 0.0, 1.5), 0.0, yn, hit)
    nb.next_col()
    # ---- the columns: a box each, its face to the street carrying the glyphs (fins: a thin slab across)
    cols = _instanced(nb, pts, _unit(nb, 'CUBE'))
    qx, qy, qz = nb.sep(nb.named('mx_q', 'FLOAT_VECTOR'))
    cs, cfin = nb.named('mx_s'), nb.named('mx_fin')
    cdepth = nb.switch('FLOAT', nb.compare('GREATER_THAN', cfin, 0.5), nb.add(nb.named('mx_dj'), 0.05),
                       g.socket('FinD'))
    cx = nb.mul(cs, nb.sub(wallx, nb.mul(qx, cdepth)))
    cy = nb.madd(qy, nb.mixf(cfin, nb.mul(colw, 0.97), 0.25), nb.named('mx_y'))
    cz = nb.mul(qz, nb.named('mx_h'))
    cols = nb.node('GeometryNodeSetPosition', {'Geometry': cols, 'Position': nb.xyz(cx, cy, cz)}).outputs[0]
    gw = nb.mul(nb.named('mx_gsz'), 0.72)
    ga = nb.mixf(cfin, nb.mul(nb.mul(qy, colw), 0.97), nb.mul(qx, g.socket('FinD')))
    cols = nb.store(cols, 'mx_uv', nb.xyz(nb.div(ga, gw), nb.div(cz, nb.named('mx_gsz')), qz), 'FLOAT_VECTOR')
    nrm = nb.node('GeometryNodeInputNormal').outputs[0]
    nx, ny, _nz = nb.sep(nrm)
    face = nb.switch('FLOAT', nb.compare('GREATER_THAN', cfin, 0.5), nb.compare('GREATER_THAN', nb.math('ABSOLUTE', nx),
                                                                                 0.5),
                     nb.compare('GREATER_THAN', nb.math('ABSOLUTE', ny), 0.5))
    cols = nb.store(cols, 'mx_gld', nb.xyz(0.0, face, g.socket('Shuffle')), 'FLOAT_VECTOR', domain='FACE')
    nb.next_col()
    # ---- the walls behind, the pavers, the bridges
    wall = _unit(nb, 'GRID', 2, 160)            # (v34: rows down the street, so the walls bend round the corners)
    wq = nb.named('mx_q', 'FLOAT_VECTOR')
    wqx, wqy, _wqz = nb.sep(wq)
    sides = nb.node('GeometryNodePoints', {'Count': 2, 'Radius': 0.01}).outputs[0]
    sides = nb.store(sides, 'mx_s', nb.sub(nb.mul(nb.index(), 2.0), 1.0))
    walls = _instanced(nb, sides, wall)
    walls = nb.node('GeometryNodeSetPosition', {'Geometry': walls, 'Position': nb.xyz(
        nb.mul(nb.named('mx_s'), nb.add(wallx, 0.02)), nb.madd(nb.add(wqy, 0.5), L, near),
        nb.mul(nb.add(wqx, 0.5), g.socket('Height')))}).outputs[0]
    # (v34 v3: the grid's 160 rows (its y) down the street and its 2 (x) up the wall - with them the other way round
    # each wall was one flat sheet from end to end, cut straight across the corner in front of the camera)
    walls = nb.store(walls, 'mx_gld', (1.0, 0.0, 0.0), 'FLOAT_VECTOR', domain='FACE')   # (all on faces: a join
    # of one name on two domains would take the points', averaging the columns' faces into their corners)
    floor = nb.node('GeometryNodeSetPosition', {'Geometry': wall, 'Position': nb.xyz(
        nb.mul(nb.mul(wqx, 2.0), nb.add(wallx, 0.02)), nb.madd(nb.add(wqy, 0.5), L, near), 0.0)}).outputs[0]
    fx_, fy_, _fz = nb.sep(nb.position())
    floor = nb.store(nb.store(floor, 'mx_gld', (2.0, 0.0, 0.0), 'FLOAT_VECTOR', domain='FACE'), 'mx_uv',
                     nb.xyz(fx_, nb.add(fy_, flown), 0.0), 'FLOAT_VECTOR')
    # (v34: the floor carries the hits' wave too - its light for a hologram floor, MX Holo)
    _fd, _ftt, fft = _moment(nb, g, C, fy_)
    fhit = nb.mul(_hits(nb, g, C, react, fft), nb.math('MINIMUM', nb.mul(_peak(nb, C, wsrc, nb.div(fft, fps)), 2.0),
                                                        1.0))
    fahead = nb.math('MAXIMUM', nb.sub(fy_, near), 0.0)
    ffade = nb.mul(nb.math('EXPONENT', nb.div(nb.mul(fahead, -1.0), g.socket('Fade'))),
                   nb.map_range(nb.div(fahead, Lm), 0.86, 1.0, 1.0, 0.0, interp='SMOOTHSTEP'))
    floor = nb.store(floor, 'mx_gla', nb.xyz(_lvl(nb, g, _spec_t(nb, C, src, fft, nb.mul(nb.math('FRACT', nb.div(
        nb.add(fy_, flown), 9.0)), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.6)))), nb.mul(fhit, g.socket('HitGlow')),
        nb.mul(ffade, dropg)), 'FLOAT_VECTOR')
    bp = nb.node('GeometryNodePoints', {'Count': g.socket('Bridges'), 'Radius': 0.01}).outputs[0]
    bi = nb.index()
    B = nb.math('MAXIMUM', g.socket('Bridges'), 1.0)
    by = nb.madd(nb.math('FRACT', nb.div(nb.sub(nb.mul(nb.div(nb.add(bi, _rand(nb, 0.0, 0.6, bi, nb.math(
        'ADD', seed, 21.0))), B), L), flown), Lm)), L, near)
    bz = nb.mul(g.socket('Height'), _rand(nb, 0.35, 0.9, bi, nb.math('ADD', seed, 22.0)))
    bp = nb.store(nb.store(bp, 'mx_y', by), 'mx_z', bz)
    bridges = _instanced(nb, bp, _unit(nb, 'CUBE'))
    bq = nb.named('mx_q', 'FLOAT_VECTOR')
    bqx, bqy, bqz = nb.sep(bq)
    bridges = nb.node('GeometryNodeSetPosition', {'Geometry': bridges, 'Position': nb.xyz(
        nb.mul(nb.sub(bqx, 0.5), nb.mul(wallx, 2.0)), nb.madd(bqy, 2.6, nb.named('mx_y')),
        nb.madd(bqz, 1.1, nb.named('mx_z')))}).outputs[0]
    bridges = nb.store(bridges, 'mx_gld', (1.0, 0.0, 0.0), 'FLOAT_VECTOR', domain='FACE')
    bridges = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'},
                      inputs={'Switch': nb.compare('GREATER_THAN', g.socket('Bridges'), 0), 'True': bridges}).outputs[0]
    street = _join(nb, cols, walls, floor, bridges)
    street = _corner_bend(nb, street, cam_m, stl, g.socket('CornerR'), corners)
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': street, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _defaults(g, t)
    t['mx_version'] = V34B_VERSIONS['MX GlyphStreet']
    return t


# ------------------------------------------------------------------------------------ MX TVWall (wo1fs)
def build_tv_wall():
    t = new_tree('MX TVWall')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, "The spectrum: each set its band (lows at the bottom left); a set's power is its band's level",
                   'The hits that burst a few sets into static (a new few every beat)',
                   'The waveform the scopes trace')
    g.panel('Wall')
    g.inp('Columns', 'INT', 5, 1, 64)
    g.inp('Rows', 'INT', 4, 1, 32)
    g.inp('Set Width', 'FLOAT', 1.15, 0.05, 20.0, subtype='DISTANCE', key='SetW')
    g.inp('Set Height', 'FLOAT', 0.9, 0.05, 20.0, subtype='DISTANCE', key='SetH')
    g.inp('Set Depth', 'FLOAT', 0.85, 0.05, 20.0, subtype='DISTANCE', key='SetD')
    g.inp('Gap', 'FLOAT', 0.22, 0.0, 10.0, subtype='DISTANCE')
    g.inp('Size Jitter', 'FLOAT', 0.18, 0.0, 1.0, subtype='FACTOR', key='SJit')
    g.inp('Turn Jitter', 'FLOAT', 7.0, 0.0, 90.0, key='TJit', description='How far each set is turned (degrees)')
    g.inp('Push Jitter', 'FLOAT', 0.12, 0.0, 5.0, subtype='DISTANCE', key='PJit')
    g.panel('Screens')
    g.inp('Static', 'FLOAT', 0.3, 0.0, 1.0, subtype='FACTOR', description='The share of sets showing static')
    g.inp('Bars', 'FLOAT', 0.12, 0.0, 1.0, subtype='FACTOR', description='... colour bars')
    g.inp('Blue', 'FLOAT', 0.12, 0.0, 1.0, subtype='FACTOR', description='... no-signal blue')
    g.inp('Scope', 'FLOAT', 0.25, 0.0, 1.0, subtype='FACTOR', description='... a scope tracing the waveform (the rest '
          'glow green phosphor)')
    # (v35, round 8 on Scope Wall: "can we have all the TVs playing some sort of audio inspector instead of the noise?")
    g.inp('Spectrum', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='v35: ... a spectrum analyser: bars across '
          'the screen as loud as their band, each peak held above its bar')
    g.inp('Meters', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='v35: ... LED meters: the kick, the snare, '
          'the bass and the whole mix in segments')
    g.inp('Waterfall', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='v35: ... a spectrogram: the last two '
          'seconds of the spectrum scrolling across (lows at the bottom)')
    g.inp('Phase', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='v35: ... a goniometer: the stereo mix traced '
          'as its mid (up) against its side (across)')
    g.inp('Dead', 'FLOAT', 0.06, 0.0, 1.0, subtype='FACTOR', description='... nothing at all')
    g.inp('Lines', 'FLOAT', 64.0, 4.0, 1000.0, description='Scan lines a screen')
    g.inp('Bulge', 'FLOAT', 0.04, 0.0, 1.0, subtype='DISTANCE', description='How far the glass bulges')
    g.panel('Power')
    g.inp('Collapse', 'FLOAT', 0.32, 0.0, 1.0, subtype='FACTOR', description='Below this level the picture collapses '
          'to a line')
    g.inp('Off', 'FLOAT', 0.07, 0.0, 1.0, subtype='FACTOR', description='Below this, the line shrinks to a dot')
    g.inp('Kick Power', 'FLOAT', 0.25, 0.0, 2.0, key='KPower', description='Power every kick gives all the sets')
    g.panel('Light')
    g.inp('Hit Glow', 'FLOAT', 1.4, 0.0, 50.0, key='HitGlow', description='How bright a burst of static is')
    g.inp('Burst', 'FLOAT', 0.3, 0.0, 1.0, subtype='FACTOR', description='The share of sets bursting on a hit')
    g.inp('Roll', 'FLOAT', 0.6, 0.0, 4.0, description='How far a snare rolls a set\'s picture (in screens)')
    g.inp('Rest', 'FLOAT', 0.25, 0.0, 10.0)
    g.inp('Band Glow', 'FLOAT', 1.8, 0.0, 20.0, key='BandGlow')
    g.inp('Curve', 'FLOAT', 1.4, 0.25, 8.0)
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='TV Sets: the screens, the cabinets, the shelves, the concrete')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    seed, fps = g.socket('Seed'), g.socket('FPS')
    tsec = nb.div(C.frame, fps)
    bclk = _smooth(nb, C, 'ch_beat')
    beat = nb.math('FLOOR', bclk)
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    hitc = nb.math('MINIMUM', _at_t(nb, C, react, C.frame, sock=True), 1.5)
    snare = nb.math('MINIMUM', _smooth(nb, C, 'ch_snare'), 1.5)
    dropg = nb.madd(_smooth(nb, C, 'ch_drop'), g.socket('DropGlow'), 1.0)
    NC, NR = g.socket('Columns'), g.socket('Rows')
    N = _imul(nb, NC, NR)
    sw, sh, sd, gap = g.socket('SetW'), g.socket('SetH'), g.socket('SetD'), g.socket('Gap')
    pitch_x, pitch_z = nb.add(sw, gap), nb.add(nb.add(sh, gap), 0.05)
    total_h = nb.mul(NR, pitch_z)
    nb.next_col()
    # ---- one point a set: its place on the shelves, size, turn, what it shows, its band and power
    pts = nb.node('GeometryNodePoints', {'Count': N, 'Radius': 0.01}).outputs[0]
    j = nb.index()
    col = nb.math('FLOORED_MODULO', j, NC)
    row = nb.math('FLOOR', nb.div(j, NC))

    def rnd(salt, lo=0.0, hi=1.0, ident=None):
        return _rand(nb, lo, hi, j if ident is None else ident, nb.math('ADD', seed, float(salt)))
    w = nb.mul(sw, nb.madd(nb.sub(rnd(1), 0.5), g.socket('SJit'), 1.0))
    h = nb.mul(sh, nb.madd(nb.sub(rnd(2), 0.5), g.socket('SJit'), 1.0))
    dd = nb.mul(sd, nb.madd(nb.sub(rnd(3), 0.5), g.socket('SJit'), 1.0))
    x = nb.madd(nb.sub(rnd(4), 0.5), nb.mul(gap, 0.6), nb.mul(nb.sub(col, nb.mul(nb.sub(NC, 1.0), 0.5)), pitch_x))
    zbase = nb.sub(nb.mul(row, pitch_z), nb.mul(total_h, 0.5))
    z = nb.add(nb.add(zbase, 0.05), nb.mul(h, 0.5))
    y = nb.mul(nb.sub(rnd(5), 0.5), g.socket('PJit'))
    turn = nb.mul(nb.mul(nb.sub(rnd(6), 0.5), 2.0), nb.mul(g.socket('TJit'), math.pi / 180.0))
    kr = rnd(7)
    c1 = g.socket('Dead')
    c2 = nb.add(c1, g.socket('Static'))
    c3 = nb.add(c2, g.socket('Bars'))
    c4 = nb.add(c3, g.socket('Blue'))
    c5 = nb.add(c4, g.socket('Scope'))
    cuts = [c1, c2, c3, c4, c5]
    for nm_ in ('Spectrum', 'Meters', 'Waterfall', 'Phase'):
        cuts.append(nb.add(cuts[-1], g.socket(nm_)))
    idx = None
    for c_ in cuts:
        v_ = nb.compare('GREATER_EQUAL', kr, c_)
        idx = v_ if idx is None else nb.add(idx, v_)
    # kind: 0 dead, 1 static, 2 bars, 3 blue, 4 scope, v35: 6 spectrum, 7 meters, 8 waterfall, 9 phase; the rest 5,
    # green phosphor
    kind = nb.switch('FLOAT', nb.compare('GREATER_THAN', idx, 8.5),
                     nb.add(idx, nb.compare('GREATER_THAN', idx, 4.5)), 5.0)
    snake = nb.switch('FLOAT', nb.compare('GREATER_THAN', nb.math('FLOORED_MODULO', row, 2.0), 0.5), col,
                      nb.sub(nb.sub(NC, 1.0), col))
    b01 = nb.div(nb.madd(row, NC, snake), nb.math('MAXIMUM', nb.sub(N, 1.0), 1.0))
    band = nb.mul(b01, nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.8))
    lvl = _lvl(nb, g, C.spec_at(src, C.frame, band))
    power = nb.clamp(nb.madd(kick, g.socket('KPower'), lvl), 0.0, 1.2)
    burst = nb.mul(hitc, nb.compare('LESS_THAN', rnd(8, ident=nb.float_to_int(nb.madd(beat, 7.0, j))),
                                    g.socket('Burst')))
    roll = nb.mul(nb.mul(snare, g.socket('Roll')), nb.compare('LESS_THAN', rnd(9, ident=nb.float_to_int(
        nb.madd(beat, 5.0, j))), 0.35))
    for nm, v in (('mx_x', x), ('mx_y', y), ('mx_z', z), ('mx_w', w), ('mx_h', h), ('mx_d', dd), ('mx_turn', turn),
                  ('mx_kind', kind), ('mx_lvl', power)):
        pts = nb.store(pts, nm, v)
    # (what the screens' surface reads, packed in five vectors: EEVEE takes only so many attributes a material)
    for nm, v in (('mx_tva', nb.xyz(power, nb.mul(burst, g.socket('HitGlow')), roll)),
                  ('mx_tvb', nb.xyz(nb.math('FLOOR', C.frame), j, 0.0)),
                  ('mx_tvc', nb.xyz(g.socket('BandGlow'), g.socket('Rest'), dropg)),
                  ('mx_tvd', nb.xyz(g.socket('Lines'), g.socket('Collapse'), g.socket('Off')))):
        pts = nb.store(pts, nm, v, 'FLOAT_VECTOR')
    pts = _store_all(nb, pts, nb.clamp(nb.madd(lvl, 0.6, nb.mul(burst, 0.6)), 0.0, 1.5), 0.0, b01, kick)

    def placed(geo, lx, ly, lz):
        tx, ty = _turned(nb, lx, ly, nb.named('mx_turn'))
        return nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Position': nb.xyz(
            nb.add(tx, nb.named('mx_x')), nb.add(ty, nb.named('mx_y')), nb.add(lz, nb.named('mx_z')))}).outputs[0]
    nb.next_col()
    # ---- the cabinets
    bodies = _instanced(nb, pts, _unit(nb, 'CUBE'))
    qx, qy, qz = nb.sep(nb.named('mx_q', 'FLOAT_VECTOR'))
    bodies = placed(bodies, nb.mul(nb.sub(qx, 0.5), nb.named('mx_w')), nb.mul(nb.sub(qy, 0.5), nb.named('mx_d')),
                    nb.mul(nb.sub(qz, 0.5), nb.named('mx_h')))
    bodies = nb.store(bodies, 'mx_tvb', (0.0, 0.0, 1.0), 'FLOAT_VECTOR')
    # ---- the screens: a bulging grid on each cabinet's face
    scr = _instanced(nb, pts, _unit(nb, 'GRID', 9, 9))
    sx, sz, _s0 = nb.sep(nb.named('mx_q', 'FLOAT_VECTOR'))
    bul = nb.mul(nb.mul(g.socket('Bulge'), nb.sub(1.0, nb.mul(nb.mul(sx, sx), 4.0))),
                 nb.sub(1.0, nb.mul(nb.mul(sz, sz), 4.0)))
    scr = placed(scr, nb.mul(sx, nb.mul(nb.named('mx_w'), 0.8)),
                 nb.sub(nb.mul(nb.named('mx_d'), -0.5), nb.add(bul, 0.004)),
                 nb.mul(sz, nb.mul(nb.named('mx_h'), 0.76)))
    scr = nb.store(scr, 'mx_uv', nb.xyz(sx, sz, nb.named('mx_kind')), 'FLOAT_VECTOR')
    nb.next_col()
    # ---- the scopes' traces: the last 40 ms of the waveform across the glass, squashed with the picture
    TP = 72
    tp, ti, tid, tu = _grid_pts(nb, N, TP)

    def at(name):
        return nb.sample_index(pts, nb.named(name), tid)
    tw, th, td = at('mx_w'), at('mx_h'), at('mx_d')
    tpow = at('mx_lvl')
    vert = nb.map_range(tpow, g.socket('Off'), nb.math('MAXIMUM', g.socket('Collapse'), 0.001), 0.0, 1.0,
                        interp='SMOOTHSTEP')
    wv = C.wave_at(wsrc, nb.sub(tsec, nb.mul(nb.sub(1.0, tu), 0.04)))
    lx = nb.mul(nb.mul(nb.sub(tu, 0.5), tw), nb.mul(0.78, nb.map_range(tpow, 0.0, nb.math(
        'MAXIMUM', g.socket('Off'), 0.001), 0.0, 1.0, interp='SMOOTHSTEP')))
    lz = nb.clamp(nb.mul(nb.mul(wv, nb.mul(th, 0.9)), vert), nb.mul(th, -0.34), nb.mul(th, 0.34))
    ly = nb.sub(nb.mul(td, -0.5), nb.add(nb.mul(g.socket('Bulge'), 0.9), 0.012))
    ttx, tty = _turned(nb, lx, ly, at('mx_turn'))
    tp = nb.node('GeometryNodeSetPosition', {'Geometry': tp, 'Position': nb.xyz(
        nb.add(ttx, at('mx_x')), nb.add(tty, at('mx_y')), nb.add(lz, at('mx_z')))}).outputs[0]
    tp = _keep(nb, tp, nb.compare('EQUAL', at('mx_kind'), 4.0))
    tp = _store_all(nb, tp, nb.clamp(tpow, 0.0, 1.5), 0.0, tu, 0.0)
    tp = nb.store(tp, 'mx_tvb', (0.0, 0.0, 4.0), 'FLOAT_VECTOR')
    tp = nb.store(tp, 'mx_tvc', nb.xyz(0.0, 0.0, nb.mul(nb.madd(tpow, g.socket('BandGlow'), g.socket('Rest')), dropg)),
                  'FLOAT_VECTOR')
    traces = _tubes(nb, tp, tid, 0.005)
    nb.next_col()
    # ---- v35: the audio inspectors, drawn on the glass like the scopes' traces and squashed with the picture
    def on_glass(geo, tid_, lx, lz, lift=0.012):
        """screen-local places (lx across, lz up: -0.5..0.5 of the picture) onto set tid_'s glass"""
        def at_(name):
            return nb.sample_index(pts, nb.named(name), tid_)
        tpow_ = at_('mx_lvl')
        vert_ = nb.map_range(tpow_, g.socket('Off'), nb.math('MAXIMUM', g.socket('Collapse'), 0.001), 0.0, 1.0,
                             interp='SMOOTHSTEP')
        hor_ = nb.map_range(tpow_, 0.0, nb.math('MAXIMUM', g.socket('Off'), 0.001), 0.0, 1.0, interp='SMOOTHSTEP')
        x_ = nb.mul(nb.mul(lx, nb.mul(at_('mx_w'), 0.8)), hor_)
        z_ = nb.mul(nb.mul(nb.clamp(lz, -0.5, 0.5), nb.mul(at_('mx_h'), 0.76)), vert_)
        y_ = nb.sub(nb.mul(at_('mx_d'), -0.5), nb.add(g.socket('Bulge'), lift))
        tx_, ty_ = _turned(nb, x_, y_, at_('mx_turn'))
        return nb.node('GeometryNodeSetPosition', {'Geometry': geo, 'Position': nb.xyz(
            nb.add(tx_, at_('mx_x')), nb.add(ty_, at_('mx_y')), nb.add(z_, at_('mx_z')))}).outputs[0]

    def finish(geo, glow, hot):
        geo = _store_all(nb, geo, nb.clamp(glow, 0.0, 1.5), 0.0, 0.0, 0.0)
        geo = nb.store(geo, 'mx_tva', nb.xyz(0.0, hot, 0.0), 'FLOAT_VECTOR')
        geo = nb.store(geo, 'mx_tvb', (0.0, 0.0, 4.0), 'FLOAT_VECTOR')
        return nb.store(geo, 'mx_tvc', nb.xyz(0.0, 0.0, nb.mul(glow, dropg)), 'FLOAT_VECTOR')

    def quads(M, kind_v, cell):
        """M quads a set on the sets showing kind_v; cell(m, set) -> (cx, cz, hx, hz, glow, hot), screen-local"""
        qp, qf, qid, _qu = _grid_pts(nb, N, M)
        qp = nb.store(nb.store(qp, 'mxi_m', nb.math('FLOORED_MODULO', nb.index(), float(M))), 'mxi_t', qf)
        qp = _keep(nb, qp, nb.compare('EQUAL', nb.sample_index(pts, nb.named('mx_kind'), qid), kind_v))
        cx, cz, hx, hz, glow, hot = cell(nb.named('mxi_m'), nb.named('mxi_t'))
        qp = nb.store(qp, 'mxi_c', nb.xyz(cx, cz, glow), 'FLOAT_VECTOR')
        qp = nb.store(qp, 'mxi_h', nb.xyz(hx, hz, hot), 'FLOAT_VECTOR')
        qd = _instanced(nb, qp, _unit(nb, 'GRID'))
        qx_, qy_, _q0 = nb.sep(nb.named('mx_q', 'FLOAT_VECTOR'))
        ccx, ccz, cgl = nb.sep(nb.named('mxi_c', 'FLOAT_VECTOR'))
        chx, chz, cht = nb.sep(nb.named('mxi_h', 'FLOAT_VECTOR'))
        qd = on_glass(qd, nb.float_to_int(nb.named('mxi_t')), nb.madd(qx_, nb.mul(chx, 2.0), ccx),
                      nb.madd(qy_, nb.mul(chz, 2.0), ccz))
        qd = finish(qd, cgl, cht)
        for a_ in ('mxi_m', 'mxi_t', 'mxi_c', 'mxi_h'):
            qd = nb.node('GeometryNodeRemoveAttribute', {'Geometry': qd, 'Name': a_}).outputs[0]
        return qd
    NBAR = 24

    def spec_cell(m, _t):
        """the spectrum analyser: a bar a band (m < NBAR), its held peak above it (m >= NBAR)"""
        cap = nb.compare('GREATER_EQUAL', m, float(NBAR))
        b = nb.sub(m, nb.mul(cap, float(NBAR)))
        band = nb.mul(nb.div(b, float(NBAR - 1)), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.85))
        lv = nb.clamp(nb.mul(_lvl(nb, g, C.spec_at(src, C.frame, band)), 1.1), 0.0, 1.0)
        pk = lv
        for q in range(1, 6):
            v_ = nb.clamp(nb.mul(_lvl(nb, g, C.spec_at(src, nb.sub(C.frame, nb.mul(fps, 0.07 * q)), band)), 1.1),
                          0.0, 1.0)
            pk = nb.math('MAXIMUM', pk, nb.mul(v_, 1.0 - 0.07 * q))
        cx = nb.sub(nb.div(nb.add(b, 0.5), float(NBAR)), 0.5)
        cz = nb.switch('FLOAT', cap, nb.madd(lv, 0.42, -0.42), nb.madd(pk, 0.84, -0.405))
        hz = nb.switch('FLOAT', cap, nb.math('MAXIMUM', nb.mul(lv, 0.42), 0.004), 0.008)
        glow = nb.switch('FLOAT', cap, nb.madd(lv, 0.9, 0.9), 1.6)
        return cx, cz, 0.36 / NBAR, hz, glow, nb.mul(cap, nb.compare('GREATER_THAN', pk, 0.8))
    NSEG = 16

    def meter_cell(m, _t):
        """LED meters: four columns (the kick, the snare, the bass, the mix), NSEG segments each"""
        col = nb.math('FLOOR', nb.div(m, float(NSEG)))
        sg = nb.math('FLOORED_MODULO', m, float(NSEG))
        v_ = nb.index_switch(nb.float_to_int(col), [kick, snare, nb.math('MINIMUM', _smooth(nb, C, 'ch_bass'), 1.2),
                                                    nb.math('MINIMUM', _smooth(nb, C, 'ch_mix'), 1.2)])
        fr_ = nb.div(nb.add(sg, 0.5), float(NSEG))
        lit = nb.compare('LESS_THAN', fr_, nb.mul(v_, 0.95))
        hot = nb.compare('GREATER_THAN', fr_, 0.78)
        glow = nb.mul(nb.madd(lit, 1.5, 0.06), nb.madd(nb.mul(hot, lit), 0.6, 1.0))
        return (nb.madd(col, 0.22, -0.33), nb.sub(nb.mul(fr_, 0.84), 0.42), 0.08, 0.84 / NSEG * 0.36, glow,
                nb.mul(hot, lit))
    WT, WR = 48, 24                     # (two seconds of history, a column every 42 ms: fine, never blocky)

    def fall_cell(m, _t):
        """the spectrogram: WT columns of time (the newest on the right) x WR rows of bands"""
        c_ = nb.math('FLOOR', nb.div(m, float(WR)))
        r_ = nb.math('FLOORED_MODULO', m, float(WR))
        ft_ = nb.sub(nb.math('FLOOR', C.frame), nb.mul(nb.sub(float(WT - 1), c_), nb.mul(fps, 2.04 / WT)))
        band = nb.mul(nb.div(r_, float(WR - 1)), nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.85))
        lv = nb.clamp(_lvl(nb, g, C.spec_at(src, ft_, band)), 0.0, 1.0)
        return (nb.sub(nb.div(nb.add(c_, 0.5), float(WT)), 0.5), nb.sub(nb.mul(nb.div(nb.add(r_, 0.5), float(WR)),
                                                                            0.84), 0.42),
                0.47 / WT, 0.84 / WR * 0.47, nb.mul(nb.math('POWER', lv, 1.3), 2.4), nb.compare('GREATER_THAN', lv, 0.85))
    spec_q = quads(2 * NBAR, 6.0, spec_cell)
    meter_q = quads(4 * NSEG, 7.0, meter_cell)
    fall_q = quads(WT * WR, 8.0, fall_cell)
    # the goniometer: the last 30 ms of the stereo mix as its mid (up) against its side (across)
    GP = 96
    gp, gfi, gid, gu = _grid_pts(nb, N, GP)
    gp = nb.store(nb.store(gp, 'mxi_t', gfi), 'mxi_u', gu)
    gp = _keep(nb, gp, nb.compare('EQUAL', nb.sample_index(pts, nb.named('mx_kind'), gid), 9.0))
    gt_ = nb.sub(tsec, nb.mul(nb.sub(1.0, nb.named('mxi_u')), 0.03))
    wl = C.wave_at(nb.out(nb.node('FunctionNodeInputString', props={'string': 'wave_mix_l'})), gt_)
    wr = C.wave_at(nb.out(nb.node('FunctionNodeInputString', props={'string': 'wave_mix_r'})), gt_)
    gp = on_glass(gp, nb.float_to_int(nb.named('mxi_t')), nb.clamp(nb.mul(nb.sub(wl, wr), 0.6), -0.45, 0.45),
                  nb.clamp(nb.mul(nb.add(wl, wr), 0.45), -0.45, 0.45))
    gp = finish(gp, 1.6, 0.0)
    gonio = _tubes(nb, gp, nb.float_to_int(nb.named('mxi_t')), 0.0035)
    nb.next_col()
    # ---- the shelves under every row and on top, two uprights, the concrete behind
    wide = nb.add(nb.mul(NC, pitch_x), 0.3)
    deep = nb.add(sd, 0.25)
    sp = nb.node('GeometryNodePoints', {'Count': nb.add(NR, 1.0), 'Radius': 0.01}).outputs[0]
    sp = nb.store(sp, 'mx_z', nb.sub(nb.mul(nb.index(), pitch_z), nb.mul(total_h, 0.5)))
    shelves = _instanced(nb, sp, _unit(nb, 'CUBE'))
    hx, hy, hz = nb.sep(nb.named('mx_q', 'FLOAT_VECTOR'))
    shelves = nb.node('GeometryNodeSetPosition', {'Geometry': shelves, 'Position': nb.xyz(
        nb.mul(nb.sub(hx, 0.5), wide), nb.mul(nb.sub(hy, 0.5), deep), nb.madd(hz, 0.05, nb.named('mx_z')))}).outputs[0]
    up = nb.node('GeometryNodePoints', {'Count': 2, 'Radius': 0.01}).outputs[0]
    up = nb.store(up, 'mx_s', nb.sub(nb.mul(nb.index(), 2.0), 1.0))
    ups = _instanced(nb, up, _unit(nb, 'CUBE'))
    ux, uy, uz = nb.sep(nb.named('mx_q', 'FLOAT_VECTOR'))
    ups = nb.node('GeometryNodeSetPosition', {'Geometry': ups, 'Position': nb.xyz(
        nb.madd(nb.sub(ux, 0.5), 0.06, nb.mul(nb.named('mx_s'), nb.mul(wide, 0.5))), nb.mul(nb.sub(uy, 0.5), deep),
        nb.madd(uz, nb.add(total_h, 0.05), nb.mul(total_h, -0.5)))}).outputs[0]
    metal = nb.store(_join(nb, shelves, ups), 'mx_tvb', (0.0, 0.0, 2.0), 'FLOAT_VECTOR')
    back = _unit(nb, 'GRID')
    bx, bz, _b0 = nb.sep(nb.named('mx_q', 'FLOAT_VECTOR'))
    back = nb.node('GeometryNodeSetPosition', {'Geometry': back, 'Position': nb.xyz(
        nb.mul(bx, nb.mul(wide, 3.0)), nb.add(nb.mul(deep, 0.5), 0.15),
        nb.madd(nb.add(bz, 0.5), nb.mul(total_h, 2.5), nb.mul(total_h, -0.5)))}).outputs[0]
    ground = _unit(nb, 'GRID')
    gx, gy, _g0 = nb.sep(nb.named('mx_q', 'FLOAT_VECTOR'))
    ground = nb.node('GeometryNodeSetPosition', {'Geometry': ground, 'Position': nb.xyz(
        nb.mul(gx, nb.mul(wide, 3.0)), nb.madd(nb.add(gy, -0.5), nb.mul(deep, 12.0), nb.add(nb.mul(deep, 0.5), 0.15)),
        nb.mul(total_h, -0.5))}).outputs[0]
    concrete = nb.store(_join(nb, back, ground), 'mx_tvb', (0.0, 0.0, 3.0), 'FLOAT_VECTOR')
    rest = _join(nb, bodies, metal, concrete)
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': _join(nb, scr, traces, spec_q, meter_q, fall_q, gonio,
                                                                rest), 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _defaults(g, t)
    t['mx_version'] = V34B_VERSIONS['MX TVWall']
    return t


# ------------------------------------------------------------------------------------ MX PixelSort (Bad Normals)
def build_pixel_sort():
    t = new_tree('MX PixelSort')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: each streak its band, by where it hangs across the stone (lows on the left)',
                   'The hits whose light drips down the streaks', "The waveform whose peaks are the drips' light")
    g.panel('Stone')
    g.inp('Size', 'FLOAT', 1.3, 0.05, 50.0, subtype='DISTANCE')
    g.inp('Craggy', 'FLOAT', 0.32, 0.0, 2.0, description='How broken the stone is')
    g.inp('Detail', 'INT', 4, 1, 6, description='Subdivisions of the stone')
    g.inp('Your Object', 'OBJECT', key='YourObj', description='v37 ("the same thing but with these bad normal '
          'presets": his pixel-sorted hand): any mesh instead of the stone - his hand, or drop a 3D file of yours on '
          'the viewport - fitted to Size, the streaks hanging off it')
    g.inp('Turn (turns per bar)', 'FLOAT', 0.015, -2.0, 2.0, key='Turn')
    g.inp('Tilt', 'FLOAT', 0.3, -3.2, 3.2, subtype='ANGLE', description='v38: how far it leans toward you (0: as it '
          'is - his hand, posed for his frame)')
    g.panel('Streaks')
    # (v55: to 50,000 - the Pixel Sort Hand's 26,000 was off the slider's end)
    g.inp('Density', 'FLOAT', 110.0, 0.0, 50000.0, description='Streaks per square metre of the stone')
    g.inp('Direction', 'VECTOR', (0.0, 0.0, -1.0), description='Which way they fall: down (melt down), up (rising '
          'heat), sideways (glitch)')
    g.inp('Length', 'FLOAT', 0.35, 0.0, 50.0, subtype='DISTANCE', description='How long a streak is at rest')
    g.inp('Random Length', 'FLOAT', 0.8, 0.0, 4.0, key='RandL')
    g.inp('Band Length', 'FLOAT', 2.6, 0.0, 50.0, subtype='DISTANCE', key='BandL', description='How much longer a '
          'streak falls when its band is loud')
    g.inp('Kick Melt', 'FLOAT', 0.7, 0.0, 50.0, subtype='DISTANCE', key='KMelt', description='How much longer every '
          'kick makes them all')
    g.inp('Width', 'FLOAT', 0.012, 0.0005, 2.0, subtype='DISTANCE')
    g.inp('Width Jitter', 'FLOAT', 0.6, 0.0, 1.0, subtype='FACTOR', key='WJit')
    g.inp('Step', 'FLOAT', 0.035, 0.0, 5.0, subtype='DISTANCE', description='Lengths in steps like pixels (0: smooth)')
    g.inp('Segments', 'INT', 8, 1, 64, description='Points down a streak (for the drips)')
    g.inp('Back Cull', 'FLOAT', 0.25, -1.0, 1.0, key='Cull', description='No streaks where the stone faces further '
          'away from the camera than this (1: streaks all round)')
    g.inp('Top Only', 'FLOAT', -1.0, -1.0, 1.0, key='TopOnly', description='v38 (round 11: "ensure it looks the same '
          'in terms of the pixel sorting"): streaks only where the surface faces up more than this - his hang from '
          'the top ridges (his: 0.22; -1 everywhere)')
    g.inp('Length Along', 'FLOAT', 0.0, 0.0, 10.0, subtype='DISTANCE', key='LenAlong', description='v38: how much '
          'longer they grow up the object\'s mx_along (his hand: short fringes on the fingers, curtains on the back of '
          'the hand)')
    g.inp('Long Share', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='LongShare', description='v38: the share pulled '
          'long, as his grow brush does (his: 0.06)')
    g.inp('Long Factor', 'FLOAT', 2.6, 1.0, 10.0, key='LongF', description='v38: how much longer those are')
    g.panel('Light')
    _light_inputs(g, 3.0, 2.0, 0.25, 'How fast the light of a hit drips down the streaks (m/s)')
    g.inp('Tip Glow', 'FLOAT', 0.6, 0.0, 20.0, key='TipGlow', description='How bright the streaks are toward their tips')
    g.inp('Tip Power', 'FLOAT', 2.0, 0.1, 10.0, key='TipPow')
    g.inp('Band Glow', 'FLOAT', 1.0, 0.0, 20.0, key='BandGlow')
    g.inp('Curve', 'FLOAT', 1.6, 0.25, 8.0)
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Pixel Sort: the streaks in the colours of where they hang from, the '
          'stone dark')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    seed, fps = g.socket('Seed'), g.socket('FPS')
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    dropg = nb.madd(_smooth(nb, C, 'ch_drop'), g.socket('DropGlow'), 1.0)
    bar = _smooth(nb, C, 'ch_bar')
    R = g.socket('Size')
    nb.next_col()
    # ---- the stone: an icosphere broken by noise, turning
    st = nb.node('GeometryNodeMeshIcoSphere', {'Radius': R, 'Subdivisions': g.socket('Detail')}).outputs['Mesh']
    pos = nb.position()
    nzs = nb.node('ShaderNodeTexNoise', inputs={'Vector': pos, 'Scale': nb.div(1.6, nb.math('MAXIMUM', R, 0.01)),
                                                'Detail': 4.0, 'Roughness': 0.6})
    crag = nb.mul(nb.sub(nb.out(nzs, 'Fac'), 0.5), nb.mul(g.socket('Craggy'), R))
    st = nb.node('GeometryNodeSetPosition', {'Geometry': st, 'Offset': nb.vmath(
        'SCALE', nb.vmath('NORMALIZE', pos), scale=nb.mul(crag, 2.0))}).outputs[0]
    # (v37: your object instead: fitted so its biggest side is twice Size, centred)
    yo = nb.node('GeometryNodeRealizeInstances', {'Geometry': nb.node(
        'GeometryNodeObjectInfo', props={'transform_space': 'ORIGINAL'},
        inputs={'Object': g.socket('YourObj'), 'As Instance': False}).outputs['Geometry']}).outputs[0]
    yfaces = nb.node('GeometryNodeAttributeDomainSize', props={'component': 'MESH'},
                     inputs={'Geometry': yo}).outputs['Face Count']
    ybb = nb.node('GeometryNodeBoundBox', {'Geometry': yo})
    ydx, ydy, ydz = nb.sep(nb.vmath('SUBTRACT', ybb.outputs['Max'], ybb.outputs['Min']))
    yfit = nb.div(nb.mul(R, 2.0), nb.math('MAXIMUM', nb.math('MAXIMUM', ydx, ydy), nb.math('MAXIMUM', ydz, 1e-6)))
    yc = nb.vmath('SCALE', nb.vmath('ADD', ybb.outputs['Min'], ybb.outputs['Max']), scale=-0.5)
    yo = nb.node('GeometryNodeTransform', {'Geometry': nb.node('GeometryNodeTransform', {
        'Geometry': yo, 'Translation': yc}).outputs[0], 'Scale': nb.xyz(yfit, yfit, yfit)}).outputs[0]
    st = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'},
                 inputs={'Switch': nb.compare('GREATER_THAN', yfaces, 0.5), 'False': st, 'True': yo}).outputs[0]
    st = nb.node('GeometryNodeTransform', {'Geometry': st, 'Rotation': _euler_rot(
        nb, g.socket('Tilt'), 0.0, nb.mul(nb.mul(bar, g.socket('Turn')), TAU))}).outputs[0]
    stone = nb.store(nb.store(_store_all(nb, st, 0.0, 0.0, 0.0, kick), 'mx_part', 1.0), 'mx_glow', 0.0)
    nb.next_col()
    # ---- the roots: points on the stone, each a streak; its band by where it is across, its colour by its height
    dist = nb.node('GeometryNodeDistributePointsOnFaces', props={'distribute_method': 'RANDOM'},
                   inputs={'Mesh': st, 'Density': g.socket('Density'), 'Seed': seed})
    _nx, ny_, nz_ = nb.sep(nb.out(dist, 'Normal'))
    # (v38: his painting - the top ridges only (Top Only), never where the object's mx_bare says he left it bare)
    roots = _keep(nb, dist.outputs['Points'], nb.mul(nb.mul(nb.compare('LESS_THAN', ny_, g.socket('Cull')),
                                                            nb.compare('GREATER_THAN', nz_, g.socket('TopOnly'))),
                                                     nb.compare('LESS_THAN', nb.named('mx_bare'), 0.5)))
    rid = nb.node('GeometryNodeInputID').outputs[0]
    rx, _ry, rz = nb.sep(nb.position())
    b01 = nb.clamp(nb.madd(nb.div(rx, nb.mul(R, 2.6)), 1.0, 0.5), 0.0, 1.0)
    band = nb.mul(b01, nb.mul(nb.sub(g.socket('Bands'), 1.0), 0.85))
    lvl = _lvl(nb, g, C.spec_at(src, C.frame, band))
    rl = _rand(nb, 0.0, 1.0, rid, nb.math('ADD', seed, 31.0))
    base_l = nb.madd(nb.named('mx_along'), g.socket('LenAlong'), g.socket('Length'))
    base_l = nb.mul(base_l, nb.madd(nb.compare('LESS_THAN', _rand(nb, 0.0, 1.0, rid, nb.math('ADD', seed, 33.0)),
                                               g.socket('LongShare')), nb.sub(g.socket('LongF'), 1.0), 1.0))
    ln = nb.add(nb.add(nb.mul(base_l, nb.madd(rl, g.socket('RandL'), 1.0)),
                       nb.mul(lvl, g.socket('BandL'))), nb.mul(kick, g.socket('KMelt')))
    stp = nb.math('MAXIMUM', g.socket('Step'), 0.0001)
    ln = nb.switch('FLOAT', nb.compare('GREATER_THAN', g.socket('Step'), 0.0), ln,
                   nb.mul(nb.math('CEIL', nb.div(ln, stp)), stp))
    wd = nb.mul(g.socket('Width'), nb.madd(_rand(nb, -0.5, 0.5, rid, nb.math('ADD', seed, 32.0)), g.socket('WJit'), 1.0))
    hc = nb.clamp(nb.madd(nb.div(rz, nb.mul(R, 2.4)), 1.0, 0.5), 0.0, 1.0)
    for nm, v in (('mx_root', nb.position()), ('mx_len', ln), ('mx_wd', wd), ('mx_lvl', lvl), ('mx_c', hc),
                  ('mx_b01', b01), ('mx_rnd', rl)):
        roots = nb.store(roots, nm, v, 'FLOAT_VECTOR' if nm == 'mx_root' else 'FLOAT')
    # ---- the streaks: a strip each, falling from its root; the drip of the hits down it
    strip = _unit(nb, 'GRID', 2, nb.add(g.socket('Segments'), 1))
    sk = _instanced(nb, roots, strip)
    qx, qy, _q0 = nb.sep(nb.named('mx_q', 'FLOAT_VECTOR'))
    along = nb.sub(0.5, qy)                                      # 0 at the root .. 1 at the tip
    dirn = nb.vmath('NORMALIZE', g.socket('Direction'))
    side = nb.vmath('NORMALIZE', nb.vmath('CROSS_PRODUCT', dirn, (0.0, 1.0, 0.0)))
    side = nb.mixv(nb.compare('LESS_THAN', nb.vmath('LENGTH', nb.vmath('CROSS_PRODUCT', dirn, (0.0, 1.0, 0.0))), 0.01),
                   side, (1.0, 0.0, 0.0))
    slen = nb.mul(along, nb.named('mx_len'))
    p = nb.vmath('ADD', nb.vmath('ADD', nb.named('mx_root', 'FLOAT_VECTOR'), nb.vmath('SCALE', dirn, scale=slen)),
                 nb.vmath('SCALE', side, scale=nb.mul(qx, nb.named('mx_wd'))))
    p = nb.vmath('ADD', p, (0.0, -0.002, 0.0))
    sk = nb.node('GeometryNodeSetPosition', {'Geometry': sk, 'Position': p}).outputs[0]
    ft = nb.sub(C.frame, nb.mul(nb.div(slen, nb.math('MAXIMUM', g.socket('LSpeed'), 0.01)), fps))
    drip = nb.mul(_hits(nb, g, C, react, ft), nb.math('MINIMUM', nb.mul(_peak(nb, C, wsrc, nb.div(ft, fps)), 2.0), 1.0))
    tip = nb.math('POWER', along, g.socket('TipPow'))
    slvl = nb.named('mx_lvl')
    glow = nb.mul(nb.add(nb.add(nb.madd(slvl, g.socket('BandGlow'), g.socket('Rest')),
                                nb.mul(tip, g.socket('TipGlow'))), nb.mul(drip, g.socket('HitGlow'))), dropg)
    sk = _store_all(nb, sk, nb.clamp(nb.madd(slvl, 0.5, nb.mul(drip, 0.7)), 0.0, 1.5), along, nb.named('mx_c'), drip)
    sk = nb.store(nb.store(sk, 'mx_glow', glow), 'mx_part', 0.0)
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': _join(nb, sk, stone), 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _defaults(g, t)
    return t


# ------------------------------------------------------------------------------------ MX FibreEye (MTR)
def build_fibre_eye():
    t = new_tree('MX FibreEye')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    _source_inputs(g, 'The spectrum: each fibre its band round the iris (mirrored, lows at the bottom)',
                   'The hits that send a ring of light out through the iris', "The waveform whose peaks are the "
                   "rings' light")
    g.panel('Eye')
    g.inp('Size', 'FLOAT', 1.0, 0.05, 50.0, subtype='DISTANCE', description="The eyeball's radius")
    g.inp('Iris', 'FLOAT', 0.52, 0.05, 0.95, subtype='FACTOR', description="The iris' radius (of the eyeball's)")
    g.inp('Pupil', 'FLOAT', 0.32, 0.02, 0.95, subtype='FACTOR', description="The pupil's radius (of the iris')")
    g.inp('Kick Open', 'FLOAT', 0.22, 0.0, 1.0, subtype='FACTOR', key='KOpen', description='How much wider every '
          'kick opens the pupil')
    g.inp('Bass Open', 'FLOAT', 0.1, 0.0, 1.0, subtype='FACTOR', key='BOpen')
    g.inp('Look Around', 'FLOAT', 14.0, 0.0, 60.0, key='Look', description='How far it looks round on each jump '
          '(degrees)')
    g.inp('Jump Every (beats)', 'FLOAT', 2.0, 0.25, 64.0, key='Jump')
    g.inp('Eyes', 'INT', 1, 1, 2, description='v38 (round 11 on Bloodshot Raw: "can u do something with 2 eyes for a '
          'version"): 2 a pair, side by side, looking round together')
    g.inp('Eye Gap', 'FLOAT', 2.7, 0.0, 100.0, subtype='DISTANCE', key='EyeGap', description='From one eye\'s middle '
          'to the other\'s (x Size)')
    g.inp('Cross', 'FLOAT', 0.06, -1.0, 1.0, subtype='ANGLE', description='How far each eye turns in toward the other')
    g.panel('Fibres')
    g.inp('Fibres', 'INT', 420, 1, 20000)
    g.inp('Fibre Points', 'INT', 22, 3, 400, key='FP')
    g.inp('Wander', 'FLOAT', 0.06, 0.0, 2.0, description='How far a fibre wanders round the iris')
    g.inp('Twist', 'FLOAT', 0.35, -6.0, 6.0, description='How far the fibres spiral (radians from pupil to rim)')
    g.inp('Fibre Width', 'FLOAT', 0.0045, 0.0002, 0.2, subtype='DISTANCE', key='FW')
    g.inp('Lift', 'FLOAT', 0.012, 0.0, 1.0, subtype='DISTANCE', description='How far the fibres stand off the eye')
    g.panel('Light')
    _light_inputs(g, 1.1, 2.4, 0.2, 'How fast the light of a hit runs out through the iris (m/s)')
    g.inp('Band Glow', 'FLOAT', 1.4, 0.0, 20.0, key='BandGlow')
    g.inp('Curve', 'FLOAT', 1.8, 0.25, 8.0)
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='Fibre Eye: the fibres, the veined white, the black pupil')
    g.inp('Seed', 'INT', 0, 0, 100000)
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src, react, wsrc = _menus(nb, g)
    seed, fps = g.socket('Seed'), g.socket('FPS')
    kick = nb.math('MINIMUM', _smooth(nb, C, 'ch_kick'), 1.5)
    bass = _smooth(nb, C, 'ch_bass')
    bclk = _smooth(nb, C, 'ch_beat')
    dropg = nb.madd(_smooth(nb, C, 'ch_drop'), g.socket('DropGlow'), 1.0)
    R = g.socket('Size')
    ri = nb.mul(R, g.socket('Iris'))
    rp0 = nb.mul(ri, g.socket('Pupil'))
    open_ = nb.clamp(nb.add(nb.mul(kick, g.socket('KOpen')), nb.mul(bass, g.socket('BOpen'))), 0.0, 0.9)
    rp = nb.mixf(open_, rp0, nb.mul(ri, 0.9))
    nb.next_col()
    # ---- the fibres: pupil edge to rim, wandering, spiralling, on the eyeball's front (facing -y)
    pts, fi, fid, u = _grid_pts(nb, g.socket('Fibres'), g.socket('FP'))
    th0 = _rand(nb, 0.0, TAU, fid, nb.math('ADD', seed, 41.0))
    wnz = _noise4(nb, nb.xyz(nb.mul(u, 2.2), nb.mul(fi, 0.173), 0.0), nb.mul(fi, 0.031), 1.0, 1.0)
    wx, wy, _wz = nb.sep(wnz)
    th = nb.add(nb.add(th0, nb.mul(u, g.socket('Twist'))), nb.mul(nb.mul(wx, g.socket('Wander')), 2.0))
    rr = nb.mixf(u, rp, nb.mul(ri, nb.madd(wy, 0.03, 1.0)))
    zf = nb.math('SQRT', nb.math('MAXIMUM', nb.sub(nb.mul(R, R), nb.mul(rr, rr)), 0.0))
    lift = nb.mul(g.socket('Lift'), _rand(nb, 0.4, 1.6, fid, nb.math('ADD', seed, 42.0)))
    fpos = nb.xyz(nb.mul(rr, nb.math('COSINE', th)), nb.mul(nb.add(zf, lift), -1.0), nb.mul(rr, nb.math('SINE', th)))
    pts = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Position': fpos}).outputs[0]
    sdist = nb.mul(u, nb.sub(ri, rp))
    ft = nb.sub(C.frame, nb.mul(nb.div(sdist, nb.math('MAXIMUM', g.socket('LSpeed'), 0.01)), fps))
    hit = nb.mul(_hits(nb, g, C, react, ft), nb.math('MINIMUM', nb.mul(_peak(nb, C, wsrc, nb.div(ft, fps)), 2.0), 1.0))
    band = _mirror_band(nb, g, nb.add(nb.div(th0, TAU), 0.25))
    lvl = _lvl(nb, g, C.spec_at(src, C.frame, band))
    collar = nb.map_range(u, 0.0, 0.3, 1.0, 0.0, interp='SMOOTHSTEP')          # the ring round the pupil
    glow = nb.mul(nb.add(nb.add(nb.madd(lvl, g.socket('BandGlow'), g.socket('Rest')), nb.mul(hit, g.socket('HitGlow'))),
                         nb.mul(collar, nb.mul(lvl, 0.6))), dropg)
    pts = _store_all(nb, pts, nb.clamp(nb.add(nb.madd(lvl, 0.55, nb.mul(hit, 0.7)), nb.mul(collar, 0.2)), 0.0, 1.5),
                     u, nb.div(th0, TAU), hit)
    pts = nb.store(nb.store(pts, 'mx_glow', glow), 'mx_part', 0.0)
    fibres = _tubes(nb, pts, fid, g.socket('FW'))
    nb.next_col()
    # ---- the eyeball (its own place stored for the veins and the iris' dark), the pupil
    ball = nb.node('GeometryNodeMeshUVSphere', {'Segments': 96, 'Rings': 48, 'Radius': R}).outputs['Mesh']
    ball = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': ball}).outputs[0]
    ball = nb.store(ball, 'mx_q', nb.vmath('SCALE', nb.position(), scale=nb.div(1.0, nb.math('MAXIMUM', R, 0.001))),
                    'FLOAT_VECTOR')
    ball = nb.store(nb.store(_store_all(nb, ball, 0.0, 0.0, 0.0, kick), 'mx_part', 1.0), 'mx_glow', dropg)
    ball = nb.store(nb.store(ball, 'mx_iris', nb.div(ri, R)), 'mx_pupil', nb.div(rp, R))
    pup = nb.node('GeometryNodeMeshCircle', props={'fill_type': 'TRIANGLE_FAN'},
                  inputs={'Vertices': 64, 'Radius': nb.mul(rp, 1.02)}).outputs['Mesh']
    zp = nb.math('SQRT', nb.math('MAXIMUM', nb.sub(nb.mul(R, R), nb.mul(rp, rp)), 0.0))
    pup = nb.node('GeometryNodeTransform', {'Geometry': pup, 'Translation': nb.xyz(0.0, nb.sub(nb.mul(zp, -1.0), 0.004),
                                                                                    0.0),
                                            'Rotation': (math.pi / 2.0, 0.0, 0.0)}).outputs[0]
    pup = nb.store(nb.store(_store_all(nb, pup, 0.0, 0.0, 0.0, kick), 'mx_part', 3.0), 'mx_glow', 0.0)
    eye = _join(nb, fibres, ball, pup)
    # ---- looking round in jumps: a new direction every few beats, snapped to quickly (a saccade)
    jc = nb.div(bclk, nb.math('MAXIMUM', g.socket('Jump'), 0.01))
    jn = nb.float_to_int(nb.math('FLOOR', jc))
    jf = nb.math('POWER', nb.math('MAXIMUM', nb.sub(1.0, nb.math('FRACT', jc)), 0.0), 8.0)   # 1 at the jump .. 0
    amp = nb.mul(g.socket('Look'), math.pi / 180.0)

    def look(salt, n):
        return nb.mul(_rand(nb, -1.0, 1.0, n, nb.math('ADD', seed, float(salt))), amp)
    jprev = nb.node('FunctionNodeIntegerMath', props={'operation': 'SUBTRACT'}, inputs={0: jn, 1: 1}).outputs[0]
    rx = nb.mixf(jf, look(51, jn), look(51, jprev))
    rz = nb.mixf(jf, look(52, jn), look(52, jprev))
    one = nb.node('GeometryNodeTransform', {'Geometry': eye, 'Rotation': _euler_rot(nb, nb.mul(rx, 0.6), 0.0, rz)}).outputs[0]
    # (v38: a pair - the same eye twice, side by side, each turned in a little, looking round together)
    hg = nb.mul(nb.mul(g.socket('EyeGap'), R), 0.5)
    cr = g.socket('Cross')
    lft = nb.node('GeometryNodeTransform', {'Geometry': eye, 'Rotation': _euler_rot(nb, nb.mul(rx, 0.6), 0.0,
                                                                                         nb.sub(rz, cr)),
                                            'Translation': nb.xyz(nb.mul(hg, -1.0), 0.0, 0.0)}).outputs[0]
    rgt = nb.node('GeometryNodeTransform', {'Geometry': eye, 'Rotation': _euler_rot(nb, nb.mul(rx, 0.6), 0.0,
                                                                                         nb.add(rz, cr)),
                                            'Translation': nb.xyz(hg, 0.0, 0.0)}).outputs[0]
    eye = nb.node('GeometryNodeSwitch', props={'input_type': 'GEOMETRY'},
                  inputs={'Switch': nb.compare('GREATER_THAN', g.socket('Eyes'), 1.5), 'False': one,
                          'True': _join(nb, lft, rgt)}).outputs[0]
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': eye, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _defaults(g, t)
    return t


BUILDERS = {'MX Blaster': build_blaster, 'MX GlyphStreet': build_glyph_street, 'MX TVWall': build_tv_wall,
            'MX PixelSort': build_pixel_sort, 'MX FibreEye': build_fibre_eye}
for _n, _b in BUILDERS.items():
    _b.version = V34B_VERSIONS.get(_n, V33B_VERSION)
