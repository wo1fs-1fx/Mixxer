"""v45: Song Machines, round 17 ("can u continue building out new presets") - five more machines, each reading a part
of the music no visualizer drew before, as geometry-node visualizers. Each reads the baked audio like groups.py's
(MX_DATA_*: plays, scrubs and renders exactly, nothing running at render time) and stores mx_val / mx_age / mx_u /
mx_kick / mx_glow, so it wears any Surface.

  MX Ferro       Ferrofluid over a magnet: a black pool on a plate whose spikes stand up in a hexagonal lattice when
                 the bass plays - each ring of spikes out from the middle on its own band of the bass's spectrum (the
                 low notes in the middle, the higher ones toward the rim), so the bassline moves the spikes in and out,
                 the fluid mounding up under the field and every kick a ripple running out across the pool
  MX StemRiver   The stems' share of the mix as a river flown over: a 3D streamgraph - the vocals, the drums, the bass
                 and the rest as bands side by side, each as wide as its share of the sound and as high as it is loud,
                 its own spectrum running along it in ridges; the river as wide as the song is loud, a stem's band
                 narrowing away when it stops and opening again when it comes back, the kicks to come lying across it
  MX VoiceBrush  The voice painted as a sumi-e stroke along a handscroll: the brush climbing with the voice's brightness
                 (its spectral centroid), pressing as wide as the voice is loud and lifting off between phrases,
                 running dry in long phrases (the stroke breaking into bristle streaks), every syllable flicking ink;
                 a red seal at every section
  MX SoundKnots  Each stem's waveform drawn as its phase portrait: the curve (w(t), w(t - d), w(t - 2d)) over its last
                 few milliseconds, d its own delay - a held note a closed loop, a chord a knot, noise a ball of yarn -
                 four knots of light turning slowly, the beam bright where it moves slowly as a scope's is, their last
                 frames trailing behind
  MX Phyllo      Every kick of the song so far as a floret of a sunflower: kick n at the golden angle n x 137.5 degrees
                 round and sqrt(n / the song's kicks) of the way out, so the head grows to its full size by the song's
                 end, each floret as big as its kick was hard and coloured by its section (the song's form in rings),
                 the newest flashing as it lands, the petals round the rim beating on the kick
"""
import math

from .groups import REACT_CHANNELS, SPEC_SOURCES, Ctx, _join, _menu_default, data_inputs
from .groups_art import _rand, _rot_z, _store_all
from .groups_v29b import _at_t, _smooth
from .groups_v44 import VOICE_BANDS, _remove, _set_mat
from .nodes import NB, Iface, new_tree

V45_VERSION = 1
V45_CHANGED = {'MX StemRiver': 2}     # v46: Stem River's Reaction (round 18: "can this be more audio reactive")
TAU = 2.0 * math.pi
SQ3 = math.sqrt(3.0)
GOLDEN = math.pi * (3.0 - math.sqrt(5.0))      # (the golden angle, 137.5 degrees)
# (each stem: its level, its spectrum, its waveform - in the order the surfaces colour them: drums, bass, vocals, other)
STEMS = (('ch_drums', 'spec_drums', 'wave_drums'), ('ch_bass', 'spec_bass', 'wave_bass'),
         ('ch_vocals', 'spec_vocals', 'wave_vocals'), ('ch_other', 'spec_other', 'wave_other'))


def _string(nb, text):
    return nb.out(nb.node('FunctionNodeInputString', props={'string': text}))


def _len2(nb, x, y):
    return nb.math('SQRT', nb.add(nb.mul(x, x), nb.mul(y, y)))


def _smoothstep(nb, x, e0, e1):
    u = nb.clamp(nb.div(nb.sub(x, e0), nb.sub(e1, e0)), 0.0, 1.0)
    return nb.mul(nb.mul(u, u), nb.sub(3.0, nb.mul(u, 2.0)))


def _accumulate(nb, value, group=None, out='Leading'):
    n = nb.node('GeometryNodeAccumulateField', props={'data_type': 'FLOAT', 'domain': 'POINT'})
    nb.set(n, 'Value', value)
    if group is not None:
        nb.set(n, 'Group ID', group)
    return n.outputs[out]


def _flux(nb, C, src, f, gain):
    """The voice's syllables: its spectrum rising (InkPool's flux), over the bands of VOICE_BANDS."""
    tot = None
    for b in VOICE_BANDS:
        d = nb.math('MAXIMUM', nb.sub(C.spec_at(src, f, float(b)), C.spec_at(src, nb.sub(f, 2.0), float(b))), 0.0)
        tot = d if tot is None else nb.add(tot, d)
    return nb.mul(tot, gain)


# ------------------------------------------------------------------------------------ MX Ferro
def build_ferro():
    """v45: a triangular grid whose every n-th point each way is a spike's tip (so every tip is sharp), lifted by the
    spikes of the four lattice places round each point - their heights worked out once, on the lattice itself."""
    t = new_tree('MX Ferro')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum whose bands raise the rings of spikes (the lows in '
          'the middle, the higher notes out toward the rim)')
    g.panel('Pool')
    g.inp('Radius', 'FLOAT', 3.0, 0.2, 50.0, subtype='DISTANCE', description='The pool of fluid on the plate')
    g.inp('Spacing', 'FLOAT', 0.42, 0.02, 10.0, subtype='DISTANCE', description='From spike to spike (they stand in a '
          'hexagonal lattice, as ferrofluid does over a magnet)')
    g.inp('Resolution', 'INT', 10, 2, 40, description='Grid points from one spike to the next (more = smoother spikes)')
    g.inp('Depth', 'FLOAT', 0.16, 0.0, 10.0, subtype='DISTANCE', description='The pool\'s depth in its middle')
    g.inp('Mound', 'FLOAT', 0.45, 0.0, 10.0, subtype='DISTANCE', description='How high the field draws the fluid up '
          'into a mound in the middle')
    g.panel('Spikes')
    g.inp('Spike Height', 'FLOAT', 0.6, 0.0, 20.0, subtype='DISTANCE', key='SpikeH')
    g.inp('Sharpness', 'FLOAT', 2.2, 0.5, 8.0, description='Higher = needles, lower = soft cones')
    g.inp('Spike Width', 'FLOAT', 0.62, 0.1, 0.86, subtype='FACTOR', key='SpikeW', description='A spike\'s foot, as a '
          'share of the spacing (narrower as the field grows)')
    g.inp('Field', 'FLOAT', 0.36, 0.05, 4.0, description='How far out the magnet reaches, as a share of the radius '
          '(its bands spread over the spikes it raises)')
    g.inp('Bass', 'FLOAT', 0.55, 0.0, 4.0, description='How much the bass (its level) raises every spike')
    g.inp('Spectrum', 'FLOAT', 0.9, 0.0, 4.0, description='How much each ring\'s own band raises its spikes')
    g.inp('Low Band', 'FLOAT', 0.0, 0.0, 511.0, key='BandLo', description='The band of the spikes in the middle')
    g.inp('High Band', 'FLOAT', 16.0, 0.0, 511.0, key='BandHi', description='The band of the spikes at the rim')
    g.inp('Threshold', 'FLOAT', 0.16, 0.0, 4.0, description='The least field that raises a spike')
    g.inp('Curve', 'FLOAT', 1.3, 0.2, 6.0, description='Shapes the bands: higher = only the loud notes raise spikes')
    g.panel('Ripple')
    g.inp('Ripple', 'FLOAT', 0.05, 0.0, 5.0, subtype='DISTANCE', description='How high each kick\'s ripple runs')
    g.inp('Ripple Speed', 'FLOAT', 3.2, 0.1, 100.0, key='RSpeed', description='How fast it runs out (metres a second)')
    g.inp('Ripple Spikes', 'FLOAT', 0.8, 0.0, 10.0, key='RSpikes', description='How much the spikes jump as the ripple '
          'passes under them')
    g.panel('Light')
    g.inp('Tip Glow', 'FLOAT', 1.0, 0.0, 20.0, key='TipGlow', description='How much its band lights a spike\'s tip')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The fluid (Ferrofluid surface: black liquid catching the strip lights)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    fps = nb.math('MAXIMUM', g.socket('FPS'), 1.0)
    R = nb.math('MAXIMUM', g.socket('Radius'), 0.01)
    a = nb.math('MAXIMUM', g.socket('Spacing'), 0.005)
    nres = nb.math('MAXIMUM', g.socket('Resolution'), 1.0)
    s = nb.div(a, nres)
    bass = nb.math('MAXIMUM', _smooth(nb, C, 'ch_bass'), 0.0)
    kick_now = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    sigma = nb.math('MAXIMUM', nb.mul(g.socket('Field'), R), 0.01)

    def field(rad):
        """The field at rad out: the magnet's fall-off x (the bass + that ring's band), and the band's level."""
        q = nb.div(rad, sigma)
        fall = nb.math('EXPONENT', nb.mul(nb.mul(q, q), -1.0))
        band = nb.mixf(nb.clamp(nb.div(rad, nb.mul(sigma, 2.2)), 0.0, 1.0), g.socket('BandLo'), g.socket('BandHi'))
        lvl = nb.math('POWER', nb.math('MAXIMUM', C.spec_at(src, C.frame, band), 0.0), g.socket('Curve'))
        return nb.mul(fall, nb.madd(g.socket('Bass'), bass, nb.mul(g.socket('Spectrum'), lvl))), lvl

    def ripple(rad):
        """The kick's ripple rad out: the kick as it was rad / speed ago less a moment before - a crest where it
        struck, a trough as it decays - fading as it spreads."""
        te = nb.sub(C.frame, nb.mul(nb.div(rad, nb.math('MAXIMUM', g.socket('RSpeed'), 0.01)), fps))
        d = nb.sub(_at_t(nb, C, 'ch_kick', te), _at_t(nb, C, 'ch_kick', nb.sub(te, 2.0)))
        return nb.mul(d, nb.math('EXPONENT', nb.div(nb.mul(rad, -1.0), nb.mul(R, 0.9))))

    def inside(rad):
        return nb.clamp(nb.div(nb.sub(nb.mul(R, 0.92), rad), nb.mul(R, 0.14)), 0.0, 1.0)
    nb.next_col()
    # ---- the lattice: one point a place (iu, iv) - at (iu + iv / 2, iv sqrt3 / 2) x the spacing - its spike's height
    Rg = nb.add(R, nb.mul(s, 2.0))
    mv = nb.math('CEIL', nb.div(Rg, nb.mul(a, SQ3 / 2.0)))
    mu = nb.math('CEIL', nb.div(nb.mul(Rg, 1.0 + 1.0 / SQ3), a))
    nv = nb.madd(mv, 2.0, 1.0)
    lat = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nb.mul(nb.madd(mu, 2.0, 1.0), nv), 'ROUND'),
                                         'Radius': 0.01}).outputs[0]
    li = nb.index()
    iu = nb.sub(nb.math('FLOOR', nb.div(li, nv)), mu)
    iv = nb.sub(nb.math('FLOORED_MODULO', li, nv), mv)
    cx = nb.mul(nb.madd(iv, 0.5, iu), a)
    cy = nb.mul(nb.mul(iv, SQ3 / 2.0), a)
    lat = nb.node('GeometryNodeSetPosition', {'Geometry': lat, 'Position': nb.xyz(cx, cy, 0.0)}).outputs[0]
    lx, ly, _lz = nb.sep(nb.position())
    lr = _len2(nb, lx, ly)
    F, _lv = field(lr)
    lrip = ripple(lr)
    fs = nb.mul(nb.math('MAXIMUM', nb.sub(F, g.socket('Threshold')), 0.0),
                nb.madd(nb.math('MAXIMUM', lrip, 0.0), g.socket('RSpikes'), 1.0))
    lat = nb.store(lat, 'mxf_h', nb.mul(nb.mul(fs, g.socket('SpikeH')), inside(lr)))
    lat = nb.store(lat, 'mxf_w', nb.mul(nb.mul(g.socket('SpikeW'), a), nb.sub(1.0, nb.mul(nb.clamp(fs, 0.0, 1.0),
                                                                                         0.25))))
    nb.next_col()
    # ---- the fluid: a grid sheared to triangles, every n-th point a lattice place, cut round to the pool
    ny = nb.madd(nb.math('CEIL', nb.div(Rg, nb.mul(s, SQ3 / 2.0))), 2.0, 1.0)
    nx = nb.madd(nb.math('CEIL', nb.div(nb.mul(Rg, 1.0 + 1.0 / SQ3), s)), 2.0, 1.0)
    grid = nb.node('GeometryNodeMeshGrid', {'Size X': nb.mul(nb.sub(nx, 1.0), s),
                                            'Size Y': nb.mul(nb.mul(nb.sub(ny, 1.0), s), SQ3 / 2.0),
                                            'Vertices X': nb.float_to_int(nx, 'ROUND'),
                                            'Vertices Y': nb.float_to_int(ny, 'ROUND')}).outputs[0]
    gx, gy, _gz = nb.sep(nb.position())
    grid = nb.node('GeometryNodeSetPosition', {'Geometry': grid, 'Position': nb.xyz(nb.madd(gy, 1.0 / SQ3, gx), gy,
                                                                                    0.0)}).outputs[0]
    grid = nb.node('GeometryNodeTriangulate', {'Mesh': grid, 'Quad Method': 'Shortest Diagonal'}).outputs[0]
    px, py, _pz = nb.sep(nb.position())
    grid = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'FACE'}, inputs={
        'Geometry': grid, 'Selection': nb.compare('GREATER_THAN', _len2(nb, px, py), Rg)}).outputs[0]
    x, y, _z = nb.sep(nb.position())
    r = _len2(nb, x, y)
    nb.next_col()
    # (the spikes of the four lattice places round the point: the corners of its lattice cell)
    U = nb.div(nb.sub(x, nb.mul(y, 1.0 / SQ3)), a)
    V = nb.div(nb.mul(y, 2.0 / SQ3), a)
    u0, v0 = nb.math('FLOOR', U), nb.math('FLOOR', V)
    spikes = None
    for du, dv in ((0.0, 0.0), (1.0, 0.0), (0.0, 1.0), (1.0, 1.0)):
        cu, cv = nb.add(u0, du), nb.add(v0, dv)
        k = nb.float_to_int(nb.madd(nb.add(cu, mu), nv, nb.add(cv, mv)), 'ROUND')
        h = nb.sample_index(lat, nb.named('mxf_h'), k)
        w = nb.math('MAXIMUM', nb.sample_index(lat, nb.named('mxf_w'), k), 0.001)
        ccx = nb.mul(nb.madd(cv, 0.5, cu), a)
        ccy = nb.mul(nb.mul(cv, SQ3 / 2.0), a)
        d = _len2(nb, nb.sub(x, ccx), nb.sub(y, ccy))
        prof = nb.math('POWER', nb.math('MAXIMUM', nb.sub(1.0, nb.div(d, w)), 0.0), g.socket('Sharpness'))
        sp = nb.mul(h, prof)
        spikes = sp if spikes is None else nb.add(spikes, sp)
    nb.next_col()
    # (the pool: a shallow dome, mounded by the field, the kick's ripple running out over it)
    rn = nb.div(r, R)
    dome = nb.math('POWER', nb.math('MAXIMUM', nb.sub(1.0, nb.mul(rn, rn)), 0.0), 2.0)
    Fv, lvl = field(r)
    rip = ripple(r)
    lift = nb.add(nb.mul(dome, g.socket('Depth')), nb.mul(nb.mul(Fv, g.socket('Mound')), inside(r)))
    lift = nb.add(lift, nb.mul(nb.mul(rip, g.socket('Ripple')), nb.clamp(nb.div(nb.sub(R, r), nb.mul(R, 0.2)), 0.0,
                                                                         1.0)))
    grid = nb.store(grid, 'mxf_s', spikes)
    grid = nb.store(grid, 'mxf_l', lvl)
    grid = nb.store(grid, 'mxf_r', rip)
    grid = nb.node('GeometryNodeSetPosition', {'Geometry': grid, 'Position': nb.xyz(x, y, nb.add(lift, nb.named(
        'mxf_s')))}).outputs[0]
    sh = nb.div(nb.named('mxf_s'), nb.math('MAXIMUM', g.socket('SpikeH'), 0.001))
    grid = nb.store(grid, 'mx_part', 0.0)
    grid = nb.store(grid, 'mx_lvl', nb.mul(nb.named('mxf_l'), g.socket('TipGlow')))
    grid = nb.store(grid, 'mx_hit', nb.math('MAXIMUM', nb.named('mxf_r'), 0.0))
    grid = nb.store(grid, 'mx_glow', drop)
    grid = _store_all(nb, grid, nb.clamp(sh, 0.0, 2.0), 0.0, nb.clamp(rn, 0.0, 1.0), kick_now)
    grid = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': grid, 'Shade Smooth': True}).outputs[0]
    # ---- the plate under it: as black and glossy, a hair below, so the pool's cut edge lies on it unseen
    plate = nb.node('GeometryNodeMeshCircle', props={'fill_type': 'TRIANGLE_FAN'},
                    inputs={'Vertices': 128, 'Radius': nb.mul(R, 2.6)}).outputs[0]
    plate = nb.node('GeometryNodeTransform', {'Geometry': plate, 'Translation': (0.0, 0.0, -0.004)}).outputs[0]
    plate = nb.store(nb.store(nb.store(plate, 'mx_part', 1.0), 'mx_lvl', 0.0), 'mx_hit', 0.0)
    plate = nb.store(plate, 'mx_glow', drop)
    plate = _store_all(nb, plate, 0.0, 0.0, 1.0, kick_now)
    geo = _remove(nb, _join(nb, grid, plate), 'mxf_s', 'mxf_l', 'mxf_r')
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Bass')
    t['mx_version'] = V45_VERSION
    return t


# ------------------------------------------------------------------------------------ MX StemRiver
# (left to right across the river: the vocals, the drums, the bass, the rest - the rhythm section down the middle)
RIVER_ORDER = (2, 0, 1, 3)


def build_stem_river():
    t = new_tree('MX StemRiver')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('River')
    g.inp('Seconds Ahead', 'FLOAT', 14.0, 0.5, 120.0, key='Ahead', description='How much of the song to come the river '
          'shows ahead of you')
    g.inp('Seconds Behind', 'FLOAT', 3.0, 0.0, 60.0, key='Behind')
    g.inp('Speed (m/s)', 'FLOAT', 7.0, 0.1, 200.0, key='LSpeed', description='How fast you fly over it')
    g.inp('Rows a Second', 'INT', 16, 1, 60, key='RowsPS', description='Rows of the river a second of the song')
    g.inp('Columns', 'INT', 22, 3, 400, description='Points across each stem\'s band')
    g.inp('Width', 'FLOAT', 16.0, 0.1, 500.0, subtype='DISTANCE', description='The river when the song is loud')
    g.inp('Least Width', 'FLOAT', 0.3, 0.0, 1.0, subtype='FACTOR', key='LeastW', description='The share of its width '
          'the river keeps when the song is quiet')
    g.inp('Loud At', 'FLOAT', 2.6, 0.1, 4.0, key='LoudAt', description='The stems\' summed level at which the river is '
          'at its full width')
    g.inp('Gap', 'FLOAT', 0.25, 0.0, 10.0, subtype='DISTANCE', description='The dark seam between two bands')
    g.inp('Height', 'FLOAT', 1.5, 0.0, 50.0, subtype='DISTANCE', description='A band as loud as it gets')
    g.inp('Relief', 'FLOAT', 0.5, 0.0, 50.0, subtype='DISTANCE', description='How high its spectrum ridges it (the '
          'lows along the crest, the highs toward the banks)')
    g.inp('Round', 'FLOAT', 0.6, 0.05, 8.0, description='The bands\' cross-section: lower = flat-topped, higher = '
          'peaked')
    g.inp('Smooth', 'FLOAT', 2.0, 0.0, 24.0, description='Frames either side the stems\' levels are averaged over')
    g.inp('Front', 'FLOAT', 0.0, -100.0, 100.0, subtype='DISTANCE', description='Where now lies, ahead of you')
    g.panel('Light')
    g.inp('Now Glow', 'FLOAT', 2.2, 0.0, 50.0, key='NowGlow', description='How bright the river is where it is now')
    g.inp('Rest', 'FLOAT', 0.2, 0.0, 10.0, description='The glow of the river still to come')
    g.inp('Played', 'FLOAT', 0.5, 0.0, 10.0, description='The glow of the river played')
    g.inp('Band Glow', 'FLOAT', 1.3, 0.0, 20.0, key='BandGlow', description='How much its spectrum lights a band')
    g.inp('Kick', 'FLOAT', 0.8, 0.0, 20.0, description='How bright each kick lies across the river')
    g.inp('Curve', 'FLOAT', 1.4, 0.2, 6.0, description='Shapes the spectrum: higher = only the loud bands ridge it')
    g.inp('Fade (m)', 'FLOAT', 70.0, 0.5, 2000.0, subtype='DISTANCE', key='Fade')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    # (v46, round 18 on Stem River: "can this be more audio reactive" - all 0 by default: the v45 river to the bit)
    g.panel('Reaction')
    g.inp('Crest', 'FLOAT', 0.0, 0.0, 20.0, subtype='DISTANCE', description='v46: how high each stem\'s hits send a '
          'crest racing away down its band from where it is now, both ways (its hits: the drums the kick and snare, '
          'the bass its notes, the vocals and the rest their spectrum rising)')
    g.inp('Crest Speed (m/s)', 'FLOAT', 14.0, 0.5, 500.0, key='CSpeed', description='v46: how fast a crest runs')
    g.inp('Crest Reach (m)', 'FLOAT', 16.0, 0.5, 1000.0, subtype='DISTANCE', key='CReach', description='v46: how '
          'far a crest runs before it dies away')
    g.inp('Jump', 'FLOAT', 0.0, 0.0, 20.0, subtype='DISTANCE', description='v46: how far each band jumps up where it '
          'is now on its stem\'s hits')
    g.inp('Jump Reach (m)', 'FLOAT', 4.0, 0.1, 500.0, subtype='DISTANCE', key='JReach', description='v46: how much of '
          'the band round now jumps')
    g.inp('Flash', 'FLOAT', 0.0, 0.0, 50.0, description='v46: how bright a band lights on its stem\'s hits, round now '
          'and along its crests')
    g.inp('Rush (m/s)', 'FLOAT', 0.0, 0.0, 500.0, key='Rush', description='v46: how much faster the light flows down '
          'a band than the river (the surface\'s Dashes) when its stem is at full level: each band\'s current as fast '
          'as its stem is loud')
    g.inp('Vocal Gain', 'FLOAT', 2.0, 0.0, 50.0, key='VGain', description='v46: how hard the vocals\' and the rest\'s '
          'spectrum rising hits (their crests and flashes)')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The river (Stem River surface: each stem\'s band in its own colour)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    fps = nb.math('MAXIMUM', g.socket('FPS'), 1.0)
    now = nb.div(C.frame, fps)
    rps = nb.math('MAXIMUM', g.socket('RowsPS'), 1.0)
    speed = g.socket('LSpeed')
    kick_now = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)

    def hits(k, ft, onset=False):
        """v46: stem k's hits at song frame ft: the drums the kick and the snare, the bass its notes (ch_bass_hit),
        the vocals and the rest their spectrum rising (their syllables and stabs, InkPool's flux). onset: only the
        hit's rise (a frame's worth: a thin crest), not its fall."""
        def env(ch, f_):
            if not onset:
                return _at_t(nb, C, ch, f_)
            return nb.math('MAXIMUM', nb.sub(_at_t(nb, C, ch, f_), _at_t(nb, C, ch, nb.sub(f_, 1.0))), 0.0)
        if k == 0:
            return nb.math('MAXIMUM', env('ch_kick', ft), nb.mul(env('ch_snare', ft), 0.8))
        if k == 1:
            return env('ch_bass_hit', ft)
        fl = _flux(nb, C, _string(nb, STEMS[k][1]), ft, 1.0)
        h = nb.clamp(nb.mul(nb.sub(fl, 0.4), g.socket('VGain')), 0.0, 1.0)
        if k == 3:
            h = nb.math('MAXIMUM', h, env('ch_other_hit', ft))
        return h
    hit_now = [hits(k, C.frame) for k in range(4)]
    nb.next_col()
    # ---- one point a row, at a fixed moment of the song (so the river never shimmers as it slides past)
    nrow = nb.math('CEIL', nb.mul(nb.add(g.socket('Ahead'), g.socket('Behind')), rps))
    nrows = nb.add(nrow, 2.0)
    k0 = nb.sub(nb.math('FLOOR', nb.mul(now, rps)), nb.math('CEIL', nb.mul(g.socket('Behind'), rps)))
    rows = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nrows, 'ROUND'), 'Radius': 0.01}).outputs[0]
    tr = nb.div(nb.add(k0, nb.index()), rps)                           # (the row's moment, seconds)
    rows = nb.store(rows, 'mxr_t', tr)
    trn = nb.named('mxr_t')
    fr = nb.mul(trn, fps)
    sm = nb.math('MAXIMUM', g.socket('Smooth'), 0.0)
    lv = []
    for ch, _sp, _wv in STEMS:
        acc = None
        for o in (-1.0, -0.5, 0.0, 0.5, 1.0):
            v = _at_t(nb, C, ch, nb.madd(sm, o, fr))
            acc = v if acc is None else nb.add(acc, v)
        lv.append(nb.clamp(nb.mul(acc, 0.2), 0.0, 1.0))
    for i in range(4):
        rows = nb.store(rows, 'mxr_l%d' % i, lv[i])
    ln = [nb.named('mxr_l%d' % i) for i in range(4)]
    tot = nb.add(nb.add(ln[0], ln[1]), nb.add(ln[2], ln[3]))
    loud = nb.clamp(nb.div(tot, g.socket('LoudAt')), 0.0, 1.0)
    wt = nb.mul(g.socket('Width'), nb.mixf(loud, g.socket('LeastW'), 1.0))
    totp = nb.math('MAXIMUM', tot, 0.0001)
    edge = nb.mul(wt, -0.5)
    rows = nb.store(rows, 'mxr_e0', edge)
    for j, k in enumerate(RIVER_ORDER):
        edge = nb.add(edge, nb.mul(wt, nb.div(ln[k], totp)))
        rows = nb.store(rows, 'mxr_e%d' % (j + 1), edge)
    rows = nb.store(rows, 'mxr_hit', _at_t(nb, C, 'ch_kick', fr))
    rows = nb.store(rows, 'mxr_drop', _at_t(nb, C, 'ch_drop', fr))
    # (v46: each stem's crest at the row - its hits as they were when a crest leaving now, at Crest Speed, set off to
    # be here by now: a crest every hit running away from now both ways, dying away over Crest Reach)
    dist = nb.mul(nb.math('ABSOLUTE', nb.sub(trn, now)), speed)
    f_l = nb.mul(nb.sub(now, nb.div(dist, nb.math('MAXIMUM', g.socket('CSpeed'), 0.01))), fps)
    att = nb.math('EXPONENT', nb.div(nb.mul(dist, -1.0), nb.math('MAXIMUM', g.socket('CReach'), 0.01)))
    for k in range(4):
        rows = nb.store(rows, 'mxr_c%d' % k, nb.mul(hits(k, f_l, onset=True), att))
    # (v46: each stem's level summed up to now, its seconds at full level: the light flowing down its band)
    fi_now = nb.float_to_int(C.clamp_frame(C.frame), 'FLOOR')
    played_s = [nb.div(nb.sample_index(C.chan, _accumulate(nb, nb.named(ch)), fi_now), fps) for ch, _sp, _wv in STEMS]
    nb.next_col()
    # ---- each stem's band: a grid across (s 0..1, bank to bank) and along (a row a line), its edges its row's
    bands = []
    cols = nb.math('MAXIMUM', g.socket('Columns'), 3.0)
    gap = nb.mul(g.socket('Gap'), 0.5)
    for j, k in enumerate(RIVER_ORDER):
        ch, sp, _wv = STEMS[k]
        grid = nb.node('GeometryNodeMeshGrid', {'Size X': 1.0, 'Size Y': 1.0, 'Vertices X': nb.float_to_int(cols,
                                                                                                          'ROUND'),
                                                'Vertices Y': nb.float_to_int(nrows, 'ROUND')}).outputs[0]
        gx, gy, _gz = nb.sep(nb.position())
        sx = nb.add(gx, 0.5)
        ri = nb.float_to_int(nb.mul(nb.add(gy, 0.5), nb.sub(nrows, 1.0)), 'ROUND')
        e_l = nb.add(nb.sample_index(rows, nb.named('mxr_e%d' % j), ri), gap)
        e_r = nb.sub(nb.sample_index(rows, nb.named('mxr_e%d' % (j + 1)), ri), gap)
        mid = nb.mul(nb.add(e_l, e_r), 0.5)
        e_l2 = nb.math('MINIMUM', e_l, mid)
        e_r2 = nb.math('MAXIMUM', e_r, mid)
        grid = nb.store(grid, 'mxs_s', sx)
        grid = nb.store(grid, 'mxs_x', nb.mixf(sx, e_l2, e_r2))
        grid = nb.store(grid, 'mxs_t', nb.sample_index(rows, trn, ri))
        grid = nb.store(grid, 'mxs_lv', nb.sample_index(rows, ln[k], ri))
        grid = nb.store(grid, 'mxs_hit', nb.sample_index(rows, nb.named('mxr_hit'), ri))
        grid = nb.store(grid, 'mxs_drop', nb.sample_index(rows, nb.named('mxr_drop'), ri))
        grid = nb.store(grid, 'mxs_c', nb.sample_index(rows, nb.named('mxr_c%d' % k), ri))
        sn, tn, lvn = nb.named('mxs_s'), nb.named('mxs_t'), nb.named('mxs_lv')
        c2 = nb.sub(nb.mul(sn, 2.0), 1.0)
        bump = nb.math('POWER', nb.math('MAXIMUM', nb.sub(1.0, nb.mul(c2, c2)), 0.0), g.socket('Round'))
        band = nb.madd(nb.math('ABSOLUTE', c2), 44.0, 1.0)          # (the lows on the crest, the highs by the banks)
        spec = nb.math('POWER', nb.math('MAXIMUM', C.spec_at(_string(nb, sp), nb.mul(tn, fps), band), 0.0),
                       g.socket('Curve'))
        grid = nb.store(grid, 'mx_lvl', spec)
        # (v46: the crests running through it, and the band jumping round now on its stem's hits)
        dnow = nb.mul(nb.math('ABSOLUTE', nb.sub(tn, now)), speed)
        jq = nb.div(dnow, nb.math('MAXIMUM', g.socket('JReach'), 0.01))
        jfall = nb.math('EXPONENT', nb.mul(nb.mul(jq, jq), -1.0))
        react = nb.add(nb.mul(g.socket('Crest'), nb.named('mxs_c')),
                       nb.mul(nb.mul(g.socket('Jump'), hit_now[k]), jfall))
        z = nb.mul(bump, nb.add(nb.madd(g.socket('Height'), lvn, nb.mul(nb.named('mx_lvl'), g.socket('Relief'))),
                                react))
        # (the whole band flashing on its stem's hits, most where it is now, and its crests lit as they run)
        near_f = nb.madd(nb.math('EXPONENT', nb.div(nb.mul(dnow, -0.5), nb.math('MAXIMUM', g.socket('JReach'), 0.01))),
                         0.65, 0.35)
        grid = nb.store(grid, 'mx_flash', nb.mul(g.socket('Flash'), nb.madd(hit_now[k], near_f, nb.named('mxs_c'))))
        grid = nb.store(grid, 'mx_flow', nb.madd(tn, speed, nb.mul(g.socket('Rush'), played_s[k])))
        y = nb.madd(nb.sub(tn, now), speed, g.socket('Front'))
        grid = nb.node('GeometryNodeSetPosition', {'Geometry': grid, 'Position': nb.xyz(nb.named('mxs_x'), y, z)}
                       ).outputs[0]
        grid = nb.store(grid, 'mx_stem', float(k))
        grid = nb.store(grid, 'mx_u', sn)
        bands.append(grid)
        nb.next_col()
    river = _join(nb, *bands)
    # ---- its light: dim ahead, bright where now is, lit behind; the kicks lying across it; faded far off
    tn = nb.named('mxs_t')
    ago = nb.sub(now, tn)
    near = nb.math('EXPONENT', nb.mul(nb.math('ABSOLUTE', nb.mul(ago, speed)), -0.35))
    played = nb.compare('GREATER_THAN', ago, 0.0)
    fade = nb.math('EXPONENT', nb.div(nb.mul(nb.math('ABSOLUTE', nb.mul(ago, speed)), -1.0), g.socket('Fade')))
    behind = nb.clamp(nb.add(1.0, nb.div(nb.sub(tn, now), nb.math('MAXIMUM', g.socket('Behind'), 0.05))), 0.0, 1.0)
    drop_r = nb.madd(nb.named('mxs_drop'), g.socket('DropGlow'), 1.0)
    river = nb.store(river, 'mx_rest', nb.add(nb.mixf(played, g.socket('Rest'), g.socket('Played')),
                                              nb.mul(near, g.socket('NowGlow'))))
    river = nb.store(river, 'mx_hit', nb.mul(nb.named('mxs_hit'), g.socket('Kick')))
    river = nb.store(river, 'mx_band', g.socket('BandGlow'))
    river = nb.store(river, 'mx_glow', nb.mul(nb.mul(nb.mul(fade, behind), drop_r), 1.0))
    river = nb.store(river, 'mx_part', 0.0)
    river = _store_all(nb, river, nb.named('mxs_lv'), nb.clamp(nb.div(ago, nb.math('MAXIMUM', g.socket('Behind'),
                                                                                    0.05)), 0.0, 1.0),
                       nb.named('mxs_s'), kick_now)
    river = nb.store(river, 'mx_uv', nb.xyz(nb.named('mxs_x'), nb.mul(tn, speed), 0.0), data_type='FLOAT_VECTOR')
    river = _remove(nb, river, 'mxs_s', 'mxs_x', 'mxs_t', 'mxs_lv', 'mxs_hit', 'mxs_drop', 'mxs_c')
    river = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': river, 'Shade Smooth': True}).outputs[0]
    # ---- the dark plain it runs over: a dot every few metres, sliding with it
    length = nb.mul(nb.add(g.socket('Ahead'), g.socket('Behind')), speed)
    plain = nb.node('GeometryNodeMeshGrid', {'Size X': nb.mul(g.socket('Width'), 4.0), 'Size Y': length,
                                             'Vertices X': 2, 'Vertices Y': 2}).outputs[0]
    plain = nb.node('GeometryNodeTransform', {'Geometry': plain, 'Translation': nb.xyz(
        0.0, nb.add(nb.sub(nb.mul(length, 0.5), nb.mul(g.socket('Behind'), speed)), g.socket('Front')), -0.02)}
        ).outputs[0]
    fx, fy, _fz = nb.sep(nb.position())
    plain = nb.store(plain, 'mx_uv', nb.xyz(fx, nb.madd(now, speed, nb.sub(fy, g.socket('Front'))), 0.0),
                     data_type='FLOAT_VECTOR')
    plain = nb.store(nb.store(nb.store(plain, 'mx_part', 1.0), 'mx_stem', 0.0), 'mx_lvl', 0.0)
    plain = nb.store(nb.store(nb.store(plain, 'mx_rest', 0.0), 'mx_hit', 0.0), 'mx_band', 0.0)
    pfade = nb.math('EXPONENT', nb.div(nb.mul(nb.math('ABSOLUTE', nb.sub(fy, g.socket('Front'))), -1.0),
                                       g.socket('Fade')))
    plain = nb.store(plain, 'mx_glow', nb.mul(pfade, nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'),
                                                             1.0)))
    plain = _store_all(nb, plain, 0.0, 0.0, 0.0, kick_now)
    geo = _set_mat(nb, g, _join(nb, river, plain))
    nb.link(geo, g.out_socket('Geometry'))
    t['mx_version'] = V45_CHANGED['MX StemRiver']
    return t


# ------------------------------------------------------------------------------------ MX VoiceBrush
CENTROID_BANDS = tuple(range(2, 42, 2))   # (the bands whose balance is the voice's brightness: 20 of the 64)


def build_voice_brush():
    t = new_tree('MX VoiceBrush')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum the brush climbs with (its brightness) and whose '
          'syllables flick ink')
    g.inp('Level', 'MENU', key='Level', description='How loud the voice is: the brush\'s pressure')
    g.panel('Scroll')
    g.inp('Seconds', 'FLOAT', 14.0, 1.0, 120.0, description='How much of the song the scroll shows')
    g.inp('Speed', 'FLOAT', 0.75, 0.01, 50.0, description='How fast the scroll moves under the brush (metres a second)')
    g.inp('Brush At', 'FLOAT', 4.0, -100.0, 100.0, subtype='DISTANCE', key='BrushX', description='Where the brush '
          'paints, across the scroll')
    g.inp('Paper Height', 'FLOAT', 4.4, 0.1, 100.0, subtype='DISTANCE', key='PaperH')
    g.inp('Points a Second', 'INT', 24, 2, 120, key='PPS', description='Points along the stroke a second of the song')
    g.panel('Stroke')
    g.inp('Height', 'FLOAT', 1.2, 0.0, 50.0, subtype='DISTANCE', description='How far the stroke climbs from the '
          'middle when the voice is at its brightest')
    g.inp('Centre', 'FLOAT', 31.0, 0.0, 511.0, description='The band (of the voice\'s balance) the stroke\'s middle '
          'line stands for')
    g.inp('Range', 'FLOAT', 3.5, 0.05, 100.0, description='Bands from the middle to near the top')
    g.inp('Width', 'FLOAT', 0.32, 0.0, 20.0, subtype='DISTANCE', description='The stroke when the voice is loudest')
    g.inp('Lift', 'FLOAT', 0.18, 0.0, 1.0, subtype='FACTOR', description='The level under which the brush lifts off '
          '(each breath ends a stroke)')
    g.inp('Curve', 'FLOAT', 0.8, 0.1, 6.0, description='Shapes the level: lower = the soft passages wider')
    g.inp('Run Out', 'FLOAT', 6.0, 0.05, 60.0, key='RunOut', description='Seconds of singing until the brush runs dry '
          '(it is dipped again in every breath)')
    g.inp('Smooth', 'FLOAT', 6.0, 0.0, 96.0, description='How smoothly the stroke climbs (points either side, '
          'smoothed twice)')
    g.panel('Splatter')
    g.inp('Threshold', 'FLOAT', 0.5, 0.0, 10.0, description='The least syllable (how fast the voice\'s sound changes) '
          'that flicks ink')
    g.inp('Splatter', 'FLOAT', 0.55, 0.0, 20.0, subtype='DISTANCE', description='How far the ink flies')
    g.inp('Drops', 'INT', 9, 1, 64, description='Drops a flick')
    g.inp('Drop Size', 'FLOAT', 0.07, 0.001, 2.0, subtype='DISTANCE', key='DropSize')
    g.inp('Vocal Gain', 'FLOAT', 1.0, 0.0, 8.0, key='VGain', description='Scales the syllables (from the spectrum\'s '
          'rise)')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The scroll (Sumi-e surface: ink on washi, a red seal, the brush)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('Level'), REACT_CHANNELS)
    fps = nb.math('MAXIMUM', g.socket('FPS'), 1.0)
    now = nb.div(C.frame, fps)
    pps = nb.math('MAXIMUM', g.socket('PPS'), 1.0)
    speed = g.socket('Speed')
    bx = g.socket('BrushX')
    lift_t = g.socket('Lift')
    kick_now = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)

    def level(ft):
        v = nb.mul(nb.add(_at_t(nb, C, react, ft, sock=True), _at_t(nb, C, react, nb.sub(ft, 1.0), sock=True)), 0.5)
        return nb.math('POWER', nb.clamp(v, 0.0, 1.0), g.socket('Curve'))
    nb.next_col()
    # ---- one point a moment, oldest first (4 s more than shows, so a phrase's start is known), the last one now
    npts = nb.add(nb.math('CEIL', nb.mul(nb.add(g.socket('Seconds'), 4.0), pps)), 1.0)
    k0 = nb.math('FLOOR', nb.mul(now, pps))
    line = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(npts, 'ROUND'), 'Radius': 0.01}).outputs[0]
    i = nb.index()
    last = nb.compare('GREATER_THAN', nb.add(i, 1.0), nb.sub(npts, 0.5))
    tk = nb.switch('FLOAT', last, nb.div(nb.sub(k0, nb.sub(nb.sub(npts, 1.0), i)), pps), now)
    line = nb.store(line, 'mxv_t', tk)
    tn = nb.named('mxv_t')
    fk = nb.mul(tn, fps)
    line = nb.store(line, 'mxv_l', level(fk))
    num, den = None, None
    for b in CENTROID_BANDS:
        sv = nb.math('MAXIMUM', C.spec_at(src, fk, float(b)), 0.0)
        num = nb.mul(sv, float(b)) if num is None else nb.madd(sv, float(b), num)
        den = sv if den is None else nb.add(den, sv)
    line = nb.store(line, 'mxv_c', nb.div(num, nb.math('MAXIMUM', den, 0.0001)))
    line = nb.store(line, 'mxv_fl', _flux(nb, C, src, fk, g.socket('VGain')))
    ln_, cn = nb.named('mxv_l'), nb.named('mxv_c')
    voiced = nb.compare('GREATER_THAN', ln_, lift_t)
    line = nb.store(line, 'mxv_v', voiced)
    nb.next_col()
    # (its height: the voice's brightness smoothed along the stroke - every point within Smooth either side, each
    # weighted by how loud it was, twice over (a running sum's window, so any width costs the same))
    sm_n = nb.math('MAXIMUM', nb.math('ROUND', g.socket('Smooth')), 0.0)
    line = nb.store(line, 'mxv_w', nb.add(ln_, 0.002))
    wn = nb.named('mxv_w')
    line = nb.store(line, 'mxv_A', _accumulate(nb, nb.mul(wn, cn)))
    line = nb.store(line, 'mxv_B', _accumulate(nb, wn))

    def window(geo, a_name):
        hi = nb.float_to_int(nb.math('MINIMUM', nb.add(i, sm_n), nb.sub(npts, 1.0)), 'ROUND')
        lo_f = nb.sub(nb.sub(i, sm_n), 1.0)
        lo = nb.float_to_int(nb.math('MAXIMUM', lo_f, 0.0), 'ROUND')
        has = nb.compare('GREATER_EQUAL', lo_f, 0.0)
        sa = nb.sub(nb.sample_index(geo, nb.named(a_name), hi), nb.mul(nb.sample_index(geo, nb.named(a_name), lo), has))
        sb = nb.sub(nb.sample_index(geo, nb.named('mxv_B'), hi), nb.mul(nb.sample_index(geo, nb.named('mxv_B'), lo),
                                                                          has))
        return nb.div(sa, nb.math('MAXIMUM', sb, 0.000001))
    line = nb.store(line, 'mxv_c1', window(line, 'mxv_A'))
    line = nb.store(line, 'mxv_A2', _accumulate(nb, nb.mul(wn, nb.named('mxv_c1'))))
    cen = window(line, 'mxv_A2')
    yv = nb.mul(g.socket('Height'), nb.math('TANH', nb.div(nb.sub(cen, g.socket('Centre')),
                                                            nb.math('MAXIMUM', g.socket('Range'), 0.01))))
    line = nb.store(line, 'mxv_y', yv)
    # (its width: the level a little smoothed, so the stroke swells and thins instead of shivering frame to frame)
    lsum = None
    for o, kw in ((-2, 1.0), (-1, 2.0), (0, 3.0), (1, 2.0), (2, 1.0)):
        v = nb.mul(nb.sample_index(line, ln_, nb.float_to_int(nb.add(i, float(o)), 'ROUND')), kw / 9.0)
        lsum = v if lsum is None else nb.add(lsum, v)
    line = nb.store(line, 'mxv_ls', lsum)
    line = nb.node('GeometryNodeSetPosition', {'Geometry': line, 'Position': nb.xyz(
        nb.sub(bx, nb.mul(nb.sub(now, tn), speed)), nb.named('mxv_y'), 0.0)}).outputs[0]
    # (the phrases: each run of sung points its own stroke - how far into it a point is, so the ink runs out)
    vn = nb.named('mxv_v')
    grp = _accumulate(nb, nb.sub(1.0, vn))
    line = nb.store(line, 'mxv_g', grp)
    gi = nb.float_to_int(nb.named('mxv_g'), 'ROUND')
    run = _accumulate(nb, vn, gi)
    line = nb.store(line, 'mxv_dry', nb.math('POWER', nb.clamp(nb.div(nb.div(run, pps), nb.math(
        'MAXIMUM', g.socket('RunOut'), 0.01)), 0.0, 1.0), 1.5))
    # (the syllables: the voice's flux at its peaks, over the threshold, while it sings)
    fl = nb.named('mxv_fl')
    flp = nb.sample_index(line, fl, nb.float_to_int(nb.sub(i, 1.0), 'ROUND'))
    fln = nb.sample_index(line, fl, nb.float_to_int(nb.add(i, 1.0), 'ROUND'))
    peak = nb.mul(nb.mul(nb.compare('GREATER_THAN', fl, g.socket('Threshold')), nb.compare('GREATER_EQUAL', fl, flp)),
                  nb.mul(nb.compare('GREATER_THAN', fl, fln), vn))
    line = nb.store(line, 'mxv_pk', peak)
    # (the sections: where the song's section changes, and where the song starts)
    sec = C.chan_at('ch_section', fk)
    sec0 = C.chan_at('ch_section', nb.sub(fk, nb.div(fps, pps)))
    start = nb.mul(nb.compare('GREATER_EQUAL', fk, 0.0), nb.compare('LESS_THAN', fk, nb.div(fps, pps)))
    line = nb.store(line, 'mxv_sec', nb.math('MAXIMUM', nb.compare('NOT_EQUAL', sec, sec0), start))
    line = nb.store(line, 'mxv_si', sec)
    nb.next_col()
    # ---- the stroke: the sung points, each phrase a curve, a ribbon as wide as the voice is loud, lying on the paper
    sung = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT'}, inputs={
        'Geometry': line, 'Selection': nb.compare('LESS_THAN', vn, 0.5)}).outputs[0]
    cur = nb.node('GeometryNodePointsToCurves', {'Points': sung, 'Curve Group ID': gi, 'Weight': nb.index()}
                  ).outputs[0]
    cur = nb.node('GeometryNodeSetCurveNormal', {'Curve': cur, 'Mode': 'Z Up'}).outputs[0]
    lsn = nb.named('mxv_ls')
    wid = nb.mul(nb.mul(g.socket('Width'), 0.5), nb.mul(_smoothstep(nb, lsn, lift_t, nb.add(lift_t, 0.18)),
                                                        nb.madd(lsn, 0.75, 0.25)))
    prof = nb.node('GeometryNodeCurvePrimitiveLine', {'Start': (-1.0, 0.0, 0.0), 'End': (1.0, 0.0, 0.0)}).outputs[0]
    prof = nb.node('GeometryNodeResampleCurve', {'Curve': prof, 'Mode': 'Count', 'Count': 9}).outputs[0]
    ppx, _ppy, _ppz = nb.sep(nb.position())
    prof = nb.store(prof, 'mxv_x', ppx)
    stroke = nb.node('GeometryNodeCurveToMesh', {'Curve': cur, 'Profile Curve': prof, 'Scale': wid}).outputs[0]
    stroke = nb.node('GeometryNodeSetPosition', {'Geometry': stroke, 'Offset': (0.0, 0.0, 0.004)}).outputs[0]
    stroke = nb.store(stroke, 'mx_part', 0.0)
    stroke = nb.store(stroke, 'mx_uv', nb.xyz(nb.mul(tn, speed), nb.named('mxv_x'), 0.0), data_type='FLOAT_VECTOR')
    stroke = nb.store(stroke, 'mx_dry', nb.named('mxv_dry'))
    nb.next_col()
    # ---- the splatter: a flick of drops at each syllable, flying on along the stroke, turned its own way
    nd = nb.math('MAXIMUM', g.socket('Drops'), 1.0)
    dots = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nd, 'ROUND'), 'Radius': 0.01}).outputs[0]
    did = nb.index()
    ang = nb.mul(_rand(nb, -0.9, 0.9, did, 11), 1.0)
    dist = nb.math('POWER', _rand(nb, 0.15, 1.0, did, 12), 1.6)
    dots = nb.node('GeometryNodeSetPosition', {'Geometry': dots, 'Position': nb.xyz(
        nb.mul(nb.math('COSINE', ang), dist), nb.mul(nb.math('SINE', ang), dist), 0.0)}).outputs[0]
    dsz = nb.mul(_rand(nb, 0.25, 1.0, did, 13), g.socket('DropSize'))
    drop_m = nb.node('GeometryNodeMeshCircle', props={'fill_type': 'TRIANGLE_FAN'},
                     inputs={'Vertices': 12, 'Radius': 1.0}).outputs[0]
    splat = nb.node('GeometryNodeInstanceOnPoints', {'Points': dots, 'Instance': drop_m, 'Scale': dsz}).outputs[0]
    splat = nb.node('GeometryNodeRealizeInstances', {'Geometry': splat}).outputs[0]
    peaks = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT'}, inputs={
        'Geometry': line, 'Selection': nb.compare('LESS_THAN', nb.named('mxv_pk'), 0.5)}).outputs[0]
    pid = nb.float_to_int(nb.mul(tn, 97.0), 'ROUND')
    rot = nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(0.0, 0.0, _rand(nb, -0.6, 0.6, pid, 14))}
                  ).outputs[0]
    psc = nb.mul(g.socket('Splatter'), nb.clamp(nb.div(fl, nb.math('MAXIMUM', nb.mul(g.socket('Threshold'), 2.5),
                                                                        0.01)), 0.45, 1.3))
    peaks = nb.node('GeometryNodeSetPosition', {'Geometry': peaks, 'Offset': nb.xyz(nb.mul(g.socket('Width'), 0.3),
                                                                                    0.0, 0.006)}).outputs[0]
    spl = nb.node('GeometryNodeInstanceOnPoints', {'Points': peaks, 'Instance': splat, 'Rotation': rot,
                                                    'Scale': psc}).outputs[0]
    spl = nb.node('GeometryNodeRealizeInstances', {'Geometry': spl}).outputs[0]
    spl = nb.store(spl, 'mx_part', 1.0)
    spx, spy, _spz = nb.sep(nb.position())
    spl = nb.store(spl, 'mx_uv', nb.xyz(nb.mul(tn, speed), 0.0, 0.0), data_type='FLOAT_VECTOR')
    spl = nb.store(spl, 'mx_dry', 0.0)
    ink = _join(nb, stroke, spl)
    ink = nb.store(ink, 'mx_age', nb.clamp(nb.div(nb.sub(now, tn), 8.0), 0.0, 1.0))      # (wet, drying as it goes)
    ink = nb.store(ink, 'mx_val', ln_)
    ink = nb.store(ink, 'mx_hit', nb.math('EXPONENT', nb.mul(nb.math('MAXIMUM', nb.sub(now, tn), 0.0), -3.0)))
    nb.next_col()
    # ---- the seals: a red seal stamped below the stroke where each section starts
    seals = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT'}, inputs={
        'Geometry': line, 'Selection': nb.compare('LESS_THAN', nb.named('mxv_sec'), 0.5)}).outputs[0]
    seals = nb.node('GeometryNodeSetPosition', {'Geometry': seals, 'Position': nb.xyz(
        nb.add(nb.sub(bx, nb.mul(nb.sub(now, tn), speed)), 0.45), nb.madd(g.socket('PaperH'), -0.5, 0.62), 0.003)}
        ).outputs[0]
    sq = nb.node('GeometryNodeMeshGrid', {'Size X': 0.46, 'Size Y': 0.46, 'Vertices X': 2, 'Vertices Y': 2}).outputs[0]
    qx, qy, _qz = nb.sep(nb.position())
    sq = nb.store(sq, 'mxq_uv', nb.xyz(nb.div(qx, 0.23), nb.div(qy, 0.23), 0.0), data_type='FLOAT_VECTOR')
    seal = nb.node('GeometryNodeInstanceOnPoints', {'Points': seals, 'Instance': sq}).outputs[0]
    seal = nb.node('GeometryNodeRealizeInstances', {'Geometry': seal}).outputs[0]
    seal = nb.store(seal, 'mx_part', 4.0)
    seal = nb.store(seal, 'mx_uv', nb.named('mxq_uv', 'FLOAT_VECTOR'), data_type='FLOAT_VECTOR')
    seal = nb.store(seal, 'mx_u', nb.named('mxv_si'))
    # ---- the paper (sliding with the song), the roll it comes off, the brush
    half_h = nb.mul(g.socket('PaperH'), 0.5)
    x_l = nb.sub(bx, nb.madd(g.socket('Seconds'), speed, 0.6))
    x_r = nb.add(bx, 1.6)
    paper = nb.node('GeometryNodeMeshGrid', {'Size X': nb.sub(x_r, x_l), 'Size Y': g.socket('PaperH'),
                                             'Vertices X': 2, 'Vertices Y': 2}).outputs[0]
    paper = nb.node('GeometryNodeTransform', {'Geometry': paper, 'Translation': nb.xyz(
        nb.mul(nb.add(x_l, x_r), 0.5), 0.0, 0.0)}).outputs[0]
    ox, oy, _oz = nb.sep(nb.position())
    paper = nb.store(paper, 'mx_uv', nb.xyz(nb.madd(now, speed, nb.sub(ox, bx)), nb.div(oy, nb.math(
        'MAXIMUM', half_h, 0.01)), 0.0), data_type='FLOAT_VECTOR')
    paper = nb.store(paper, 'mx_part', 2.0)
    rr = 0.22
    roll = nb.node('GeometryNodeMeshCylinder', {'Vertices': 40, 'Radius': rr, 'Depth': nb.add(g.socket('PaperH'),
                                                                                               0.5)}).outputs['Mesh']
    roll = nb.node('GeometryNodeTransform', {'Geometry': roll, 'Translation': nb.xyz(nb.add(x_r, rr), 0.0, rr),
                                             'Rotation': nb.node('FunctionNodeEulerToRotation', {
                                                 'Euler': (math.pi / 2.0, 0.0, 0.0)}).outputs[0]}).outputs[0]
    rx, ry, rz = nb.sep(nb.position())
    roll = nb.store(roll, 'mx_uv', nb.xyz(nb.math('ARCTAN2', nb.sub(rz, rr), nb.sub(rx, nb.add(x_r, rr))),
                                          nb.div(ry, nb.math('MAXIMUM', half_h, 0.01)), 0.0), data_type='FLOAT_VECTOR')
    roll = nb.store(roll, 'mx_part', 3.0)
    # (the brush: its tip on the stroke now, lifted off when the voice stops, leaning on along the stroke)
    lnow = level(C.frame)
    ynow = nb.sample_index(line, nb.named('mxv_y'), nb.float_to_int(nb.sub(npts, 1.0), 'ROUND'))
    up = nb.mul(nb.sub(1.0, _smoothstep(nb, lnow, lift_t, nb.add(lift_t, 0.15))), 0.45)
    tip = nb.node('GeometryNodeMeshCone', {'Vertices': 20, 'Side Segments': 4, 'Radius Top': 0.13,
                                           'Radius Bottom': 0.0, 'Depth': 0.55}).outputs['Mesh']
    tip = nb.node('GeometryNodeTransform', {'Geometry': tip, 'Translation': (0.0, 0.0, 0.275)}).outputs[0]
    tip = nb.store(tip, 'mx_u', 0.0)
    handle = nb.node('GeometryNodeMeshCylinder', {'Vertices': 20, 'Radius': 0.055, 'Depth': 2.2}).outputs['Mesh']
    handle = nb.node('GeometryNodeTransform', {'Geometry': handle, 'Translation': (0.0, 0.0, 1.62)}).outputs[0]
    handle = nb.store(handle, 'mx_u', 1.0)
    brush = _join(nb, tip, handle)
    bz = nb.sep(nb.position())[2]
    brush = nb.store(brush, 'mx_uv', nb.xyz(bz, 0.0, 0.0), data_type='FLOAT_VECTOR')
    brush = nb.node('GeometryNodeTransform', {'Geometry': brush, 'Translation': nb.xyz(bx, ynow, nb.add(up, 0.004)),
                                              'Rotation': nb.node('FunctionNodeEulerToRotation', {
                                                  'Euler': (0.18, 0.22, 0.0)}).outputs[0]}).outputs[0]
    brush = nb.store(brush, 'mx_part', 5.0)
    rest = _join(nb, paper, roll, brush)
    rest = nb.store(nb.store(nb.store(rest, 'mx_age', 1.0), 'mx_val', 0.0), 'mx_hit', 0.0)
    rest = nb.store(rest, 'mx_dry', 0.0)
    geo = _join(nb, ink, seal, rest)
    geo = nb.store(geo, 'mx_glow', nb.madd(C.chan_at('ch_drop', C.frame), 0.3, 1.0))
    geo = nb.store(geo, 'mx_lvl', lnow)
    geo = nb.store(geo, 'mx_kick', kick_now)
    geo = _remove(nb, geo, 'mxv_t', 'mxv_l', 'mxv_c', 'mxv_fl', 'mxv_v', 'mxv_y', 'mxv_ls', 'mxv_g', 'mxv_dry',
                  'mxv_pk', 'mxv_sec', 'mxv_si', 'mxv_x', 'mxq_uv', 'mxv_w', 'mxv_A', 'mxv_B', 'mxv_c1', 'mxv_A2')
    geo = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': geo, 'Shade Smooth': True}).outputs[0]
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Vocals')
    _menu_default(g, 'Level', 'Vocals')
    t['mx_version'] = V45_VERSION
    return t


# ------------------------------------------------------------------------------------ MX SoundKnots
# (each stem's delay d and window: about a third of a period of its notes, a few of its periods long)
KNOT_DELAY = (0.5, 2.6, 1.0, 0.9)      # ms (drums, bass, vocals, other)
KNOT_WINDOW = (8.0, 30.0, 12.0, 12.0)   # ms


def build_sound_knots():
    t = new_tree('MX SoundKnots')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Knots')
    g.inp('Points', 'INT', 320, 16, 4000, description='Points along each knot')
    g.inp('Size', 'FLOAT', 1.05, 0.01, 50.0, subtype='DISTANCE', description='A knot when its stem is loud')
    g.inp('Spread', 'FLOAT', 2.1, 0.0, 100.0, subtype='DISTANCE', description='From knot to knot')
    g.inp('Thickness', 'FLOAT', 0.012, 0.0005, 1.0, subtype='DISTANCE', description='The beam')
    g.inp('Trails', 'INT', 3, 1, 32, description='The knot as it was in the last few frames, trailing')
    g.inp('Trail Step', 'FLOAT', 1.0, 0.05, 24.0, key='TrailStep', description='Frames from one trail to the next')
    g.inp('Spin', 'FLOAT', 0.125, -8.0, 8.0, description='How fast the knots turn (turns a bar)')
    g.inp('Least Size', 'FLOAT', 0.35, 0.0, 1.0, subtype='FACTOR', key='LeastSize', description='How big a knot stays '
          'when its stem is quiet (a share of its size)')
    g.inp('Smooth (ms)', 'FLOAT', 0.25, 0.0, 10.0, key='Smooth', description='Each waveform averaged over this much '
          'either side (the hiss smoothed out of the curve)')
    g.panel('Stems')
    for k, (nm, _c) in enumerate((('Drums', 0), ('Bass', 1), ('Vocals', 2), ('Other', 3))):
        g.inp('%s Delay (ms)' % nm, 'FLOAT', KNOT_DELAY[k], 0.01, 100.0, key='D%d' % k, description='The delay d: '
              'about a third of a period of its notes (a closed loop then)')
        g.inp('%s Window (ms)' % nm, 'FLOAT', KNOT_WINDOW[k], 0.5, 1000.0, key='W%d' % k, description='How much of its '
              'waveform each knot draws (a few of its periods)')
    g.panel('Light')
    g.inp('Glow', 'FLOAT', 1.6, 0.0, 50.0, description='How bright the beam is (brightest where it moves slowest, as '
          'a scope\'s)')
    g.inp('Kick', 'FLOAT', 1.0, 0.0, 20.0, description='How bright each stem\'s hits flash its knot')
    g.inp('Trail Fade', 'FLOAT', 0.7, 0.0, 1.0, subtype='FACTOR', key='TrailFade')
    g.inp('Axes', 'FLOAT', 0.12, 0.0, 10.0, description='The faint axes through each knot')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The knots (Knots surface: each stem\'s beam in its own colour)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    fps = nb.math('MAXIMUM', g.socket('FPS'), 1.0)
    now = nb.div(C.frame, fps)
    P = nb.math('MAXIMUM', g.socket('Points'), 2.0)
    T = nb.math('MAXIMUM', g.socket('Trails'), 1.0)
    bar = _smooth(nb, C, 'ch_bar')
    kick_now = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 6, 'Radius': 1.0}).outputs['Curve']
    knots = []
    for k, (ch, _sp, wv) in enumerate(STEMS):
        wname = _string(nb, wv)
        pts = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nb.mul(P, T), 'ROUND'), 'Radius': 0.01}
                      ).outputs[0]
        idx = nb.index()
        j = nb.math('FLOOR', nb.div(idx, P))
        u = nb.div(nb.sub(idx, nb.mul(j, P)), nb.sub(P, 1.0))
        tau = nb.div(g.socket('D%d' % k), 1000.0)
        tt = nb.sub(nb.sub(now, nb.div(nb.mul(j, g.socket('TrailStep')), fps)),
                    nb.mul(nb.sub(1.0, u), nb.div(g.socket('W%d' % k), 1000.0)))
        pts = nb.store(pts, 'mxk_j', j)
        pts = nb.store(pts, 'mxk_u', u)
        hs = nb.div(g.socket('Smooth'), 1000.0)

        def wv(tq):
            return nb.mul(nb.add(nb.add(C.wave_at(wname, nb.sub(tq, hs)), C.wave_at(wname, nb.add(tq, hs))),
                                 nb.mul(C.wave_at(wname, tq), 2.0)), 0.25)
        pts = nb.store(pts, 'mxk_a', wv(tt))
        pts = nb.store(pts, 'mxk_b', wv(nb.sub(tt, tau)))
        pts = nb.store(pts, 'mxk_c', wv(nb.sub(tt, nb.mul(tau, 2.0))))
        # (its loudness over this window: each knot drawn to its own size, smaller as its stem goes quiet)
        st = nb.node('GeometryNodeAttributeStatistic', props={'data_type': 'FLOAT', 'domain': 'POINT'},
                     inputs={'Geometry': pts, 'Selection': nb.compare('LESS_THAN', nb.named('mxk_j'), 0.5),
                             'Attribute': nb.named('mxk_a')})
        rms = nb.math('MAXIMUM', nb.mul(st.outputs['Standard Deviation'], 2.2), 0.03)
        lvl = nb.clamp(_smooth(nb, C, ch), 0.0, 1.0)
        size = nb.mul(g.socket('Size'), nb.mixf(lvl, g.socket('LeastSize'), 1.0))

        # (the point over the knot's loudness, its reach soft-limited round the middle: a burst stays in frame, round)
        q = nb.vmath('SCALE', nb.xyz(nb.named('mxk_a'), nb.named('mxk_b'), nb.named('mxk_c')), scale=nb.div(1.0, rms))
        ql = nb.math('MAXIMUM', nb.vmath('LENGTH', q), 0.000001)
        p = nb.vmath('SCALE', q, scale=nb.mul(nb.div(nb.math('TANH', ql), ql), size))
        p = _rot_z(nb, p, nb.madd(nb.mul(bar, g.socket('Spin')), TAU, k * 1.3))
        pts = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Position': p}).outputs[0]
        # (the beam's speed: bright where it lingers, as a scope's trace is)
        nxt = nb.sample_index(pts, nb.position(), nb.float_to_int(nb.add(idx, 1.0), 'ROUND'), data_type='FLOAT_VECTOR')
        step = nb.vmath('DISTANCE', nb.position(), nxt)
        pts = nb.store(pts, 'mxk_sp', step)
        st2 = nb.node('GeometryNodeAttributeStatistic', props={'data_type': 'FLOAT', 'domain': 'POINT'},
                      inputs={'Geometry': pts, 'Attribute': nb.named('mxk_sp')})
        slow = nb.clamp(nb.div(st2.outputs['Median'], nb.math('MAXIMUM', nb.named('mxk_sp'), 0.00001)), 0.15, 2.5)
        pts = nb.store(pts, 'mxk_slow', slow)
        cur = nb.node('GeometryNodePointsToCurves', {'Points': pts, 'Curve Group ID': nb.float_to_int(
            nb.named('mxk_j'), 'ROUND'), 'Weight': nb.named('mxk_u')}).outputs[0]
        thick = nb.mul(g.socket('Thickness'), nb.sub(1.0, nb.mul(nb.div(nb.named('mxk_j'), nb.math('MAXIMUM', T, 1.0)),
                                                                 0.5)))
        tube = nb.node('GeometryNodeCurveToMesh', {'Curve': cur, 'Profile Curve': prof, 'Scale': thick}).outputs[0]
        age = nb.div(nb.named('mxk_j'), nb.math('MAXIMUM', nb.sub(T, 1.0), 1.0))
        tube = nb.store(tube, 'mx_age', age)
        hit = nb.math('MAXIMUM', nb.sub(_smooth(nb, C, ch), C.chan_at(ch, nb.sub(C.frame, 2.0))), 0.0)
        bright = nb.mul(nb.mul(nb.named('mxk_slow'), nb.sub(1.0, nb.mul(age, g.socket('TrailFade')))),
                        nb.madd(lvl, 0.7, 0.3))
        tube = nb.store(tube, 'mx_lvl', nb.mul(bright, g.socket('Glow')))
        tube = nb.store(tube, 'mx_hit', nb.mul(nb.clamp(nb.mul(hit, 3.0), 0.0, 1.0), g.socket('Kick')))
        tube = nb.store(tube, 'mx_part', 0.0)
        tube = nb.store(tube, 'mx_val', lvl)
        # (its axes: three faint lines through it, turning with it)
        ax = []
        for e in ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)):
            ln = nb.node('GeometryNodeCurvePrimitiveLine', {
                'Start': nb.vmath('SCALE', e, scale=nb.mul(g.socket('Size'), -0.75)),
                'End': nb.vmath('SCALE', e, scale=nb.mul(g.socket('Size'), 0.75))}).outputs[0]
            ax.append(ln)
        axes = nb.node('GeometryNodeCurveToMesh', {'Curve': _join(nb, *ax), 'Profile Curve': prof,
                                                    'Scale': nb.mul(g.socket('Thickness'), 0.35)}).outputs[0]
        ax_r = nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(0.0, 0.0, nb.madd(nb.mul(
            bar, g.socket('Spin')), TAU, k * 1.3))}).outputs[0]
        axes = nb.node('GeometryNodeTransform', {'Geometry': axes, 'Rotation': ax_r}).outputs[0]
        axes = nb.store(nb.store(nb.store(axes, 'mx_part', 1.0), 'mx_age', 0.0), 'mx_val', lvl)
        axes = nb.store(nb.store(axes, 'mx_lvl', g.socket('Axes')), 'mx_hit', 0.0)
        piece = _join(nb, tube, axes)
        piece = nb.store(piece, 'mx_u', k / 3.0)
        piece = nb.store(piece, 'mx_stem', float(k))
        piece = nb.node('GeometryNodeTransform', {'Geometry': piece, 'Translation': nb.xyz(
            nb.mul(g.socket('Spread'), k - 1.5), 0.0, 0.0)}).outputs[0]
        knots.append(piece)
        nb.next_col()
    geo = _join(nb, *knots)
    geo = nb.store(nb.store(geo, 'mx_glow', drop), 'mx_kick', kick_now)
    geo = _remove(nb, geo, 'mxk_j', 'mxk_u', 'mxk_a', 'mxk_b', 'mxk_c', 'mxk_sp', 'mxk_slow')
    geo = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': geo, 'Shade Smooth': True}).outputs[0]
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    t['mx_version'] = V45_VERSION
    return t


# ------------------------------------------------------------------------------------ MX Phyllo
def build_phyllo():
    t = new_tree('MX Phyllo')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Head')
    g.inp('Radius', 'FLOAT', 3.0, 0.05, 100.0, subtype='DISTANCE', description='The head when the song ends (its every '
          'kick a floret)')
    g.inp('Fill', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='0: the head grows to its full size by the end '
          'of the song; 1: always full, the florets packing closer as the kicks come')
    g.inp('Floret Size', 'FLOAT', 1.0, 0.05, 4.0, key='FSize', description='The florets, x their spacing')
    g.inp('Dome', 'FLOAT', 0.35, -10.0, 10.0, subtype='DISTANCE', description='How much the head rises in its middle')
    g.inp('Kick Height', 'FLOAT', 0.7, 0.0, 10.0, key='KickH', description='How much taller a hard kick\'s floret is')
    g.panel('Petals')
    g.inp('Petals', 'INT', 34, 0, 400, description='Petals round the rim (a ring of them, and one more between)')
    g.inp('Petal Length', 'FLOAT', 1.15, 0.0, 50.0, subtype='DISTANCE', key='PLen', description='When the head is full '
          'grown')
    g.inp('Petal Width', 'FLOAT', 0.21, 0.0, 20.0, subtype='DISTANCE', key='PWid')
    g.inp('Open', 'FLOAT', 0.32, -1.6, 1.6, subtype='ANGLE', description='How far the petals rise from flat')
    g.inp('Flap', 'FLOAT', 0.3, -1.6, 1.6, subtype='ANGLE', description='How far they beat up on the kick')
    g.panel('Light')
    g.inp('Flash', 'FLOAT', 3.0, 0.0, 50.0, description='How bright a floret flashes as its kick lands')
    g.inp('Glow Kicks', 'FLOAT', 6.0, 0.1, 200.0, key='GlowKicks', description='How many of the latest florets still '
          'glow')
    g.inp('Section Glow', 'FLOAT', 0.25, 0.0, 10.0, key='SecGlow', description='How much the florets of the section '
          'playing now breathe with the bass')
    g.inp('Rest', 'FLOAT', 0.06, 0.0, 10.0, description='The florets\' glow at rest')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The flower (Florets surface: each section\'s florets in its own colour, '
          'golden petals)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    fps = nb.math('MAXIMUM', g.socket('FPS'), 1.0)
    R = nb.math('MAXIMUM', g.socket('Radius'), 0.01)
    kick_now = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    bass = nb.math('MAXIMUM', _smooth(nb, C, 'ch_bass'), 0.0)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    n_all = nb.math('MAXIMUM', nb.math('ROUND', C.chan_at('ch_kick_acc', C.last)), 1.0)
    n_now = nb.math('ROUND', C.chan_at('ch_kick_acc', C.frame))
    n_eff = nb.math('MAXIMUM', nb.mixf(g.socket('Fill'), n_all, n_now), 1.0)
    sec_now = C.chan_at('ch_section', C.frame)
    nb.next_col()
    # ---- one point a frame of the song; kept where a kick lands (the kick count steps), up to now
    pts = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(C.n_frames, 'ROUND'), 'Radius': 0.01}).outputs[0]
    f = nb.index()
    ncount = nb.math('ROUND', C.chan_at('ch_kick_acc', f))
    nprev = nb.math('ROUND', C.chan_at('ch_kick_acc', nb.sub(f, 1.0)))
    first = nb.mul(nb.compare('LESS_THAN', f, 0.5), nb.compare('GREATER_THAN', ncount, 0.5))
    is_kick = nb.math('MAXIMUM', nb.compare('GREATER_THAN', ncount, nprev), first)
    keep = nb.mul(is_kick, nb.compare('LESS_EQUAL', f, nb.math('FLOOR', C.frame)))
    pts = nb.store(pts, 'mxp_n', ncount)
    pts = nb.store(pts, 'mxp_f', f)
    pts = nb.store(pts, 'mxp_k', nb.math('MAXIMUM', C.chan_at('ch_kick', f), C.chan_at('ch_kick', nb.add(f, 1.0))))
    pts = nb.store(pts, 'mxp_sec', C.chan_at('ch_section', f))
    pts = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT'}, inputs={
        'Geometry': pts, 'Selection': nb.compare('LESS_THAN', keep, 0.5)}).outputs[0]
    nn = nb.named('mxp_n')
    rr = nb.mul(R, nb.math('SQRT', nb.div(nb.math('MAXIMUM', nb.sub(nn, 0.5), 0.0), n_eff)))
    th = nb.mul(nn, GOLDEN)
    rq = nb.div(rr, R)
    zz = nb.mul(g.socket('Dome'), nb.sub(1.0, nb.mul(rq, rq)))
    pts = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Position': nb.xyz(
        nb.mul(rr, nb.math('COSINE', th)), nb.mul(rr, nb.math('SINE', th)), zz)}).outputs[0]
    # (its size: the spacing of the spiral, x how hard its kick was; the newest popping in)
    rho = nb.mul(nb.mul(g.socket('FSize'), 0.48 * math.sqrt(math.pi)), nb.div(R, nb.math('SQRT', n_eff)))
    age = nb.div(nb.sub(C.frame, nb.named('mxp_f')), fps)                  # (seconds since it landed)
    pop = nb.mul(nb.clamp(nb.mul(age, 12.0), 0.0, 1.0), nb.madd(nb.math('EXPONENT', nb.mul(age, -10.0)), 0.6, 1.0))
    kh = nb.named('mxp_k')
    sc = nb.xyz(nb.mul(rho, pop), nb.mul(rho, pop), nb.mul(nb.mul(rho, pop), nb.madd(kh, g.socket('KickH'), 0.45)))
    ago_n = nb.sub(n_now, nn)
    flash = nb.add(nb.mul(nb.math('EXPONENT', nb.mul(age, -3.0)), g.socket('Flash')),
                   nb.mul(nb.math('EXPONENT', nb.div(nb.mul(ago_n, -1.0), g.socket('GlowKicks'))), 0.8))
    cur_sec = nb.compare('EQUAL', nb.named('mxp_sec'), sec_now)
    glow = nb.add(nb.add(g.socket('Rest'), flash), nb.mul(nb.mul(cur_sec, bass), g.socket('SecGlow')))
    pts = nb.store(pts, 'mxp_g', glow)
    pts = nb.store(pts, 'mxp_h', nb.clamp(nb.mul(nb.math('EXPONENT', nb.mul(age, -3.0)), 1.0), 0.0, 1.0))
    seed = nb.node('GeometryNodeMeshUVSphere', {'Segments': 12, 'Rings': 6, 'Radius': 1.0}).outputs['Mesh']
    heads = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': seed, 'Scale': sc}).outputs[0]
    heads = nb.node('GeometryNodeRealizeInstances', {'Geometry': heads}).outputs[0]
    heads = nb.store(heads, 'mx_part', 0.0)
    heads = nb.store(heads, 'mx_sec', nb.named('mxp_sec'))
    heads = nb.store(heads, 'mx_rest', nb.named('mxp_g'))
    heads = nb.store(heads, 'mx_hit', nb.named('mxp_h'))
    heads = nb.store(heads, 'mx_val', kh)
    heads = nb.store(heads, 'mx_age', nb.clamp(nb.div(ago_n, nb.math('MAXIMUM', n_eff, 1.0)), 0.0, 1.0))
    heads = nb.store(heads, 'mx_u', rq)
    nb.next_col()
    # ---- the petals: two rings round the rim, as long as the head is grown, beating up on the kick
    grown = nb.math('SQRT', nb.clamp(nb.div(n_now, n_eff), 0.0, 1.0))
    r_rim = nb.add(nb.mul(R, grown), rho)
    plen = nb.mul(g.socket('PLen'), nb.madd(grown, 0.7, 0.3))
    npet = nb.math('MAXIMUM', g.socket('Petals'), 0.0)
    pet_pts = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nb.mul(npet, 2.0), 'ROUND'), 'Radius': 0.01}
                      ).outputs[0]
    pi_ = nb.index()
    ring = nb.math('FLOOR', nb.div(pi_, nb.math('MAXIMUM', npet, 1.0)))       # 0 the front ring, 1 behind it
    pang = nb.mul(nb.div(nb.add(pi_, nb.mul(ring, 0.5)), nb.math('MAXIMUM', npet, 1.0)), TAU)
    tilt = nb.add(nb.add(g.socket('Open'), nb.mul(kick_now, g.socket('Flap'))), nb.mul(ring, 0.18))
    plr = nb.mul(plen, nb.madd(ring, -0.12, 1.0))
    reach = nb.add(r_rim, nb.mul(nb.mul(plr, 0.5), nb.math('COSINE', tilt)))
    pz = nb.add(nb.mul(nb.mul(plr, 0.5), nb.math('SINE', tilt)), nb.mul(ring, -0.02))
    pet_pts = nb.node('GeometryNodeSetPosition', {'Geometry': pet_pts, 'Position': nb.xyz(
        nb.mul(reach, nb.math('COSINE', pang)), nb.mul(reach, nb.math('SINE', pang)), pz)}).outputs[0]
    prot = nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(0.0, nb.mul(tilt, -1.0), pang)}).outputs[0]
    psc = nb.xyz(nb.mul(plr, 0.5), nb.mul(g.socket('PWid'), nb.madd(grown, 0.5, 0.5)), 0.035)
    pet_pts = nb.store(pet_pts, 'mxp_ring', ring)
    petal = nb.node('GeometryNodeMeshUVSphere', {'Segments': 16, 'Rings': 8, 'Radius': 1.0}).outputs['Mesh']
    ppx, ppy, ppz = nb.sep(nb.position())
    petal = nb.store(petal, 'mxp_uv', nb.xyz(ppx, ppy, 0.0), data_type='FLOAT_VECTOR')
    # (slender: narrowing to a point at its tip (x 1) and a little at its base, cupped up along its length)
    taper = nb.mul(nb.sub(1.0, nb.mul(_smoothstep(nb, ppx, 0.0, 1.0), 0.75)),
                   nb.sub(1.0, nb.mul(_smoothstep(nb, nb.mul(ppx, -1.0), 0.2, 1.0), 0.35)))
    petal = nb.node('GeometryNodeSetPosition', {'Geometry': petal, 'Position': nb.xyz(
        ppx, nb.mul(ppy, taper), nb.add(ppz, nb.mul(nb.mul(ppy, ppy), 3.0)))}).outputs[0]
    pets = nb.node('GeometryNodeInstanceOnPoints', {'Points': pet_pts, 'Instance': petal, 'Rotation': prot,
                                                     'Scale': psc}).outputs[0]
    pets = nb.node('GeometryNodeRealizeInstances', {'Geometry': pets}).outputs[0]
    pets = nb.store(pets, 'mx_part', 1.0)
    pets = nb.store(pets, 'mx_uv', nb.named('mxp_uv', 'FLOAT_VECTOR'), data_type='FLOAT_VECTOR')
    pets = nb.store(pets, 'mx_rest', nb.madd(kick_now, 0.6, 0.4))
    pets = nb.store(pets, 'mx_hit', kick_now)
    pets = nb.store(nb.store(pets, 'mx_val', nb.named('mxp_ring')), 'mx_age', 0.0)
    pets = nb.store(nb.store(pets, 'mx_sec', 0.0), 'mx_u', 1.0)
    # ---- the head's dark bed under the florets
    bed = nb.node('GeometryNodeMeshCircle', props={'fill_type': 'TRIANGLE_FAN'},
                  inputs={'Vertices': 96, 'Radius': nb.add(r_rim, 0.02)}).outputs[0]
    bed = nb.node('GeometryNodeTransform', {'Geometry': bed, 'Translation': nb.xyz(0.0, 0.0, nb.mul(
        g.socket('Dome'), 0.0))}).outputs[0]
    bx_, by_, _bz = nb.sep(nb.position())
    bq = nb.div(_len2(nb, bx_, by_), R)
    bed = nb.node('GeometryNodeSetPosition', {'Geometry': bed, 'Offset': nb.xyz(0.0, 0.0, nb.sub(nb.mul(
        g.socket('Dome'), nb.sub(1.0, nb.mul(bq, bq))), 0.03))}).outputs[0]
    bed = nb.store(nb.store(nb.store(bed, 'mx_part', 2.0), 'mx_rest', 0.0), 'mx_hit', 0.0)
    bed = nb.store(nb.store(nb.store(bed, 'mx_val', 0.0), 'mx_age', 1.0), 'mx_sec', 0.0)
    bed = nb.store(bed, 'mx_u', bq)
    geo = _join(nb, heads, pets, bed)
    geo = nb.store(nb.store(geo, 'mx_glow', drop), 'mx_kick', kick_now)
    geo = nb.store(geo, 'mx_lvl', nb.compare('EQUAL', nb.named('mx_sec'), sec_now))
    geo = _remove(nb, geo, 'mxp_n', 'mxp_f', 'mxp_k', 'mxp_sec', 'mxp_g', 'mxp_h', 'mxp_ring', 'mxp_uv')
    geo = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': geo, 'Shade Smooth': True}).outputs[0]
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    t['mx_version'] = V45_VERSION
    return t


BUILDERS = {'MX Ferro': build_ferro, 'MX StemRiver': build_stem_river, 'MX VoiceBrush': build_voice_brush,
            'MX SoundKnots': build_sound_knots, 'MX Phyllo': build_phyllo}
for _n, _b in BUILDERS.items():
    _b.version = V45_CHANGED.get(_n, V45_VERSION)
