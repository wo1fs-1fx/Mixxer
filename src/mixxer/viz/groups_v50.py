"""v50: Modular, round 22 ("the audio reactive presets where not my favorite- lets try to stick with modular
techniques that dont require much model building if any"). Two modules, each worn by several Looks - the presets are
patches of them, not models:

  MX Cloner   simple shapes - columns, tiles, dots, square frames, bars - cloned on a grid, on rings or down a
              tunnel, and moved by the song through stacked effectors: the clone's band of the spectrum (Spectrum), a
              wave (Wave), the kick and the snare (Ripple), a turn stepped on every beat (Turn) and, on rings, each
              ring going round a whole number of times a phrase so they all line up on its downbeat (Phase). Every
              effector reads the song Delay x the clone's distance ago (from the middle, or down the tunnel), so
              everything the song does spreads out across the field; copies of a clone where it was trail behind it
  MX Screen   a flat screen filling the camera's view that carries the song for a shader to draw on (the Screen
              surfaces in surfaces_v50: Plasma Lines, Moire, Video Synth, Raster Bars): the beat, the bar and the
              seconds, the beat stepped, the hits' envelopes, the bass and the energy, and the spectrum across it

Both read the baked audio like groups.py's (MX_DATA_*: plays, scrubs and renders exactly, nothing running at render
time) and store mx_val / mx_age / mx_u / mx_lvl / mx_hit / mx_kick / mx_glow, so they wear any Surface.
"""
import math

from .groups import SPEC_SOURCES, Ctx, _join, _menu_default, data_inputs
from .groups_v29b import _at_t, _smooth
from .groups_v44 import _remove, _set_mat
from .groups_v47 import _parts
from .groups_v48 import _euler, _level, _on, _rate, _sixteenth, _snap, _xform
from .nodes import NB, Iface, new_tree

V50_VERSION = 1
V50_CHANGED = {'MX Cloner': 4, 'MX Screen': 3}
# (the Cloner - v51, round 23: the Tube arrangement, Band By, Delay By, a frame's Sides and the Orbit - at their
# defaults (Band By and Delay By Distance, Sides 4, Orbit and Orbit Drive 0) it is round 22's Cloner exactly; v52,
# round 24: the Line shape, Line Fill, Band By Middle Out and Taper - with another shape and Taper 0 it is round
# 23's exactly; v53, round 25: Line Along (Rows, Columns, Both: a wire mesh), Fly on the grid, Light Fade, Light Now
# and Delay Offset - at Rows, Fly 0 on a grid, Light Fade, Light Now and Delay Offset 0 it is round 24's exactly. The
# Screen - v53: History, each point also reading the song its share of History beats ago (mxs_*h), the v50 values
# left as they were; v54, round 26: History By Radial and Blocks, Slip Steps (the lag in whole steps), and the beats
# stepped and the bars at each point's moment (mxs_tkh, mxs_barh) and its lag (mxs_lag) - at History By Down or
# Across and Slip Steps 0 every value it had is v53's exactly)
TAU = 2.0 * math.pi
HALF_PI = 0.5 * math.pi

# (the menus' items: each Menu input is linked to ONE menu switch giving its index - nodes.menu_switch)
CL_ARRANGE = [('Grid', 0), ('Rings', 1), ('Tunnel', 2), ('Tube', 3)]
CL_SHAPES = [('Column', 0), ('Tile', 1), ('Dot', 2), ('Frame', 3), ('Bar', 4), ('Line', 5)]     # (v52: Line)
CL_BAND_BY = [('Distance', 0), ('Across', 1), ('Around', 2), ('Middle Out', 3)]      # (v51; v52: Middle Out)
CL_DELAY_BY = [('Distance', 0), ('Depth', 1)]                     # (v51)
CL_LINE_ALONG = [('Rows', 0), ('Columns', 1), ('Both', 2)]        # (v53)
SCREEN_HIST_BY = [('Down', 0), ('Across', 1), ('Radial', 2), ('Blocks', 3)]   # (v53: History By; v54: Radial,
#                                                                                  Blocks - the time slip)


def _f(nb, v):
    """An integer socket (a menu's index) as a float."""
    return nb.add(v, 0.0)


def _is(nb, v, i):
    return nb.compare('EQUAL', v, float(i))


def _tick_of(nb, b, ease, snap):
    """A count b stepped: floor(b) + the step eased over the first Ease of each whole (snapped from it with snap 1)."""
    return nb.add(nb.math('FLOOR', b), _snap(nb, nb.div(nb.math('FRACT', b), nb.math('MAXIMUM', ease, 0.01)), snap))


def _shape_box(nb, sx, sy, sz, z0):
    """A box sx x sy x sz whose bottom (z0 0.5) or middle (z0 0) is at the origin, with its place inside itself stored
    as mxc_q (-1 .. 1 on each axis) for the shader's edges and faces."""
    m = nb.node('GeometryNodeMeshCube', {'Size': nb.xyz(1.0, 1.0, 1.0), 'Vertices X': 2, 'Vertices Y': 2,
                                         'Vertices Z': 2}).outputs['Mesh']
    m = nb.store(m, 'mxc_q', nb.vmath('SCALE', nb.position(), scale=2.0), data_type='FLOAT_VECTOR')
    return _xform(nb, m, translate=nb.xyz(0.0, 0.0, z0), scale=nb.xyz(sx, sy, sz))


# ------------------------------------------------------------------------------------ MX Cloner
def build_cloner():
    """v50: simple shapes cloned and moved by the song. Arrangement - Grid: Count x Count 2 on the floor, Spacing
    apart, each standing up; Rings: Count rings round the middle in the x-z plane facing you, Spacing apart from Inner
    Radius out, Count 2 clones on the inmost and Ring Growth more on each ring out; Tunnel: Count frames going away
    from you along +y, Spacing apart (flying at you Fly frames a beat, wrapping round), each Twist further round.
    Every clone has a distance d (from the middle; down the tunnel) and a place u (0 - 1: the middle to the edge, the
    inmost ring to the outmost, near to far), and reads the song at its moment - Delay x d beats ago (and Trail Step
    x its copy further back for a trail copy) - so whatever the song does spreads out across the clones:
      Drive  D = Base + Spectrum x its band's level (band by u from Low Band to High Band, snapped to each 16th with
             Snap) + Wave x cos(2 pi Waves a Beat x beat) (as big as the bass with Wave Bass) + Ripple x the kick's
             envelope + Snare Ripple x the snare's. D is a Column's or Bar's height, a Tile's lift off the floor (Grid;
             its size on rings or in the tunnel), a Dot's or Frame's size; Push moves a clone out by (D - Base) (up on
             the grid, out on the rings).
      Turn   Turn x the beats so far x Turns a Beat, each step eased over Turn Ease from the beat (Turn Snap) - about
             z on the grid, about the tunnel's axis, round the middle on rings; half way through a step a clone shrinks
             by Turn Shrink and rises by Turn Lift (so turning tiles clear each other).
      Phase  Rings: ring k going round (Phase Turns + k Phase Step) times a phrase of Phrase Bars, so they all line
             up on the phrase's downbeat - spirals and petals between - smoothly or stepped on the beats (Beat
             Step).
    The light (mx_lvl): Rest Light + Light x its level + Kick Light x the kick + a Beat Flash decaying from every beat
    (the downbeat 1.8 x), as it reaches the clone; a trail copy fades away behind. Parts: 0 the clones (mxc_q their
    place inside their shape, mxc_s the shape: 0 column, 1 tile, 2 dot, 3 frame, 4 bar), 1 the rings' guide lines.
    v51 (version 2): Tube - Count rings of Count 2 clones lining a tunnel of Inner Radius going away along +y (flying
    at you Fly rings a beat), each standing in from the wall toward the axis; Band By - a clone's band by its Distance
    (as before), Across (the grid's columns left to right; round a ring) or Around (round the middle, mirrored, the
    lows at the bottom of a ring or tube, at the front of the grid); Delay By - the song's delay by Distance (as
    before) or Depth (the grid's rows going away from the front, the rings out from the inmost, the tunnel and tube
    going away); Sides - a frame's sides (4 a square, as before; else a regular polygon whose flats are Size apart);
    Orbit - each clone going round a circle this big where it stands (in the floor on the grid, across the tunnel
    elsewhere) Orbits a Beat times a beat at its moment, so the Delay sends waves through a field of them, Orbit Drive
    wider for each unit of its drive above the rest.
    v53 (version 4): Line Along - the Line along each row (as v52), along each column (the grid's columns going
    away, the rings' spokes out from the middle, the tube's lines down its length) or Both, a wire mesh (Line Fill
    fills under the rows only); Fly on the grid too - its rows coming at you Fly rows a beat, wrapping round to the
    back, faded in at the far end and out at the near one; Light Fade - the light faded toward the far end of the
    Delay By direction (out from the middle, or going away), so the clones that read the song now are the
    brightest; Light Now - the light (the band, the kick, the beat's flash) read the song now for every clone, so
    the field lights together on the beat while its drive still spreads the song across it; Delay Offset - beats
    more ago for every clone, so moments that would fall right on a beat (rows flown at you, each the beat it lands
    on) can sit just after it."""
    t = new_tree('MX Cloner')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Clones')
    g.inp('Arrangement', 'MENU', key='Arr', description='Grid: a field on the floor, each clone standing up; Rings: '
          'rings round the middle facing you; Tunnel: frames going away from you')
    g.inp('Shape', 'MENU', key='Shape', description='What is cloned: a column, a flat tile, a dot, a square frame, a '
          'thin bar; v52: Line - a line of light through where the columns\' tops would be, along each row of the '
          'grid, round each ring (closed), down the tunnel, Thickness thick')
    g.inp('Sides', 'INT', 4, 3, 16, description='v51: a frame\'s sides (4 a square; 6 a hexagon)')
    g.inp('Count', 'INT', 24, 1, 400, description='Grid: across; Rings: how many rings; Tunnel: how many frames')
    g.inp('Count 2', 'INT', 24, 1, 400, key='Count2', description='Grid: deep; Rings: clones on the inmost ring')
    g.inp('Ring Growth', 'INT', 0, 0, 64, key='Grow', description='Rings: clones more on each ring out')
    g.inp('Spacing', 'FLOAT', 0.4, 0.001, 50.0, subtype='DISTANCE', description='Grid: clone to clone; Rings: ring to '
          'ring; Tunnel: frame to frame')
    g.inp('Inner Radius', 'FLOAT', 0.4, 0.0, 50.0, subtype='DISTANCE', key='R0', description='Rings: the inmost '
          'ring\'s radius')
    g.inp('Size', 'FLOAT', 0.34, 0.001, 50.0, subtype='DISTANCE', description='A clone\'s width (a frame\'s side, a '
          'dot\'s diameter)')
    g.inp('Thickness', 'FLOAT', 0.05, 0.001, 10.0, subtype='DISTANCE', key='Thick', description='A tile\'s '
          'thickness; a frame\'s and a bar\'s width')
    g.inp('Height', 'FLOAT', 0.0, -50.0, 50.0, subtype='DISTANCE', key='H0', description='The floor (Grid), the '
          'middle (Rings, Tunnel)')
    g.inp('Twist', 'FLOAT', 0.0, -6.3, 6.3, subtype='ANGLE', description='Tunnel: each frame turned this much more '
          'than the one before it')
    g.inp('Fly', 'FLOAT', 0.0, -16.0, 16.0, description='Tunnel: frames coming at you a beat (Tube: rings); v53, '
          'Grid: rows coming at you a beat, wrapping round to the back')
    g.inp('Guides', 'FLOAT', 0.0, 0.0, 4.0, description='Rings: each ring\'s own line, this bright (0: none)')
    g.inp('Line Fill', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='LineFill', description='v52, Line: above a '
          'half, the dark filled in under each line back to its clones\' places, so the nearer lines hide the '
          'farther (the Unknown Pleasures look)')
    g.inp('Line Along', 'MENU', key='LineAlong', description='v53, Line: Rows - along each row of the grid, round '
          'each ring and each ring of the tube (as v52); Columns - along each column of the grid going away, out '
          'along the rings\' spokes (Ring Growth 0 lines them up), down the tube\'s length; Both - a wire mesh '
          '(Line Fill fills under the rows)')
    g.panel('Spectrum')
    g.inp('Source', 'MENU', key='Source', description='The spectrum whose bands the clones have (the lows in the '
          'middle, on the inmost ring, near)')
    g.inp('Band By', 'MENU', key='BandBy', description='v51: Distance - the lows in the middle (on the inmost ring, '
          'near); Across - the lows on the left; Around - the lows at the front of the grid, at the bottom of a ring '
          'or tube, mirrored; v52: Middle Out - the lows in the middle of each row (of each ring from +x), the highs '
          'at both ends')
    g.inp('Low Band', 'FLOAT', 1.0, 0.0, 511.0, key='BandLo')
    g.inp('High Band', 'FLOAT', 48.0, 0.0, 511.0, key='BandHi')
    g.inp('Curve', 'FLOAT', 1.5, 0.2, 6.0)
    g.inp('Gain', 'FLOAT', 1.0, 0.0, 20.0)
    g.inp('Snap', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', description='1: each clone snapping to its band on '
          'every 16th note; 0: following it')
    g.panel('Drive')
    g.inp('Base', 'FLOAT', 0.3, -50.0, 50.0, description='The drive at rest: a column\'s height, a dot\'s or frame\'s '
          'size (x Size), a tile\'s lift')
    g.inp('Spectrum', 'FLOAT', 1.0, -50.0, 50.0, key='SpecK', description='x the clone\'s band\'s level')
    g.inp('Wave', 'FLOAT', 0.0, -50.0, 50.0, key='WaveK', description='x a wave rolling out on the beat')
    g.inp('Waves a Beat', 'FLOAT', 0.5, -8.0, 8.0, key='WaveF')
    g.inp('Wave Bass', 'FLOAT', 0.5, 0.0, 1.0, subtype='FACTOR', key='WaveB', description='1: the wave as big as the '
          'bass; 0: always full')
    g.inp('Ripple', 'FLOAT', 0.0, -50.0, 50.0, key='RipK', description='x the kick racing out')
    g.inp('Snare Ripple', 'FLOAT', 0.0, -50.0, 50.0, key='SnK', description='x the snare racing out')
    g.inp('Push', 'FLOAT', 0.0, -50.0, 50.0, description='How far a clone moves out (up on the grid, out on the '
          'rings) by its drive')
    g.inp('Taper', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', description='v52: the drive faded toward both ends of '
          'each row of the grid (from +x round a ring) by (1 - 2 x its place across)^2 - 1: nothing at the ends, '
          'like the Unknown Pleasures\' ridges')
    g.inp('Delay', 'FLOAT', 0.25, -8.0, 8.0, description='Beats a metre: each clone reads the song this much later '
          'the further out it is, so the song spreads across them')
    g.inp('Delay By', 'MENU', key='DelayBy', description='v51: Distance - from the middle (down the tunnel); Depth - '
          'from the front row going away (the grid\'s rows flow back like a spectrogram)')
    g.inp('Delay Offset', 'FLOAT', 0.0, -8.0, 8.0, key='DelayOff', description='v53: beats more ago for every clone '
          '(negative: after). Rows or rings flying at you with Delay -1 / (Fly x Spacing) each carry the song at the '
          'beat they reach the front - right on the beat, where its flash and its 16th change over; a small negative '
          'offset (-0.0625) keeps every moment just after it')
    g.panel('Turn')
    g.inp('Turn', 'FLOAT', 0.0, -6.3, 6.3, subtype='ANGLE', description='How far each clone turns on every step')
    g.inp('Turns a Beat', 'FLOAT', 1.0, 0.0, 16.0, key='TurnN', description='Steps a beat')
    g.inp('Turn Ease', 'FLOAT', 0.4, 0.02, 1.0, subtype='FACTOR', key='TurnE', description='The share of a step the '
          'turn takes')
    g.inp('Turn Snap', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', key='TurnS', description='1: at full speed from '
          'the beat, settling; 0: easing in and out')
    g.inp('Turn Shrink', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='Shrink', description='How much a clone '
          'shrinks half way through a turn')
    g.inp('Turn Lift', 'FLOAT', 0.0, -10.0, 10.0, subtype='DISTANCE', key='TLift', description='Grid: how far a '
          'clone rises half way through a turn')
    g.inp('Orbit', 'FLOAT', 0.0, 0.0, 50.0, subtype='DISTANCE', description='v51: each clone going round a circle this '
          'big where it stands (0: still)')
    g.inp('Orbits a Beat', 'FLOAT', 1.0, -16.0, 16.0, key='OrbN', description='v51: times round a beat, at the '
          'clone\'s moment (so the Delay sends waves through them)')
    g.inp('Orbit Drive', 'FLOAT', 0.0, -50.0, 50.0, subtype='DISTANCE', key='OrbD', description='v51: the orbit this '
          'much wider for each unit of drive above the rest (the louder its band, the wider it goes round)')
    g.panel('Phase')
    g.inp('Phase Turns', 'FLOAT', 0.0, -64.0, 64.0, key='PhA', description='Rings: the turns the inmost ring makes '
          'a phrase')
    g.inp('Phase Step', 'FLOAT', 0.0, -16.0, 16.0, key='PhB', description='Rings: the turns more each ring out makes '
          '(whole numbers line them up on the phrase\'s downbeat)')
    g.inp('Phrase Bars', 'FLOAT', 8.0, 1.0, 128.0, key='PhBars')
    g.inp('Beat Step', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='PhStep', description='0: going round '
          'smoothly; 1: stepping on the beats (over Turn Ease)')
    g.inp('Trail', 'INT', 0, 0, 48, description='Rings: copies of each clone where it was, fading behind it')
    g.inp('Trail Step', 'FLOAT', 0.06, 0.002, 2.0, key='TrailS', description='Beats from one trail copy to the next')
    g.panel('Light')
    g.inp('Light', 'FLOAT', 1.0, 0.0, 50.0, description='x the clone\'s band\'s level')
    g.inp('Rest Light', 'FLOAT', 0.05, 0.0, 10.0, key='RestL')
    g.inp('Kick Light', 'FLOAT', 0.8, 0.0, 50.0, key='KickL', description='The kick racing out as light')
    g.inp('Beat Flash', 'FLOAT', 0.5, 0.0, 50.0, key='Flash', description='A flash on every beat as it reaches the '
          'clone (the downbeat 1.8 x)')
    g.inp('Flash Decay', 'FLOAT', 6.0, 0.1, 50.0, key='FlashD')
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.inp('Light Fade', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='LightFade', description='v53: the light '
          'faded toward the far end of the Delay By direction - by Distance out from the middle, by Depth going '
          'away - 1: nothing at the far end, so the clones reading the song now are the brightest')
    g.inp('Light Now', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='LightNow', description='v53: the clones\' '
          'light - their band, the kick, the beat\'s flash - read the song now instead of at each one\'s moment '
          '(1), so the whole field lights together while the drive still spreads the song across it')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='The clones (Clone surface: dark glossy bodies, edges and faces lit in '
          'a gradient from the middle out)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    arr = _f(nb, nb.menu_switch(g.socket('Arr'), CL_ARRANGE, data_type='INT'))
    shp = _f(nb, nb.menu_switch(g.socket('Shape'), CL_SHAPES, data_type='INT'))
    band_by = nb.menu_switch(g.socket('BandBy'), CL_BAND_BY, data_type='INT')
    delay_by = nb.menu_switch(g.socket('DelayBy'), CL_DELAY_BY, data_type='INT')
    line_along = nb.menu_switch(g.socket('LineAlong'), CL_LINE_ALONG, data_type='INT')     # (v53)
    is_g, is_r, is_t = _is(nb, arr, 0), _is(nb, arr, 1), _is(nb, arr, 2)
    is_tb = _is(nb, arr, 3)                                     # (v51: the Tube)
    s_col, s_tile, s_dot, s_frm, s_bar = (_is(nb, shp, i) for i in range(5))
    s_line = _is(nb, shp, 5)                                    # (v52: the Line)
    sp = g.socket('Spacing')
    H0 = g.socket('H0')
    beat_now = _smooth(nb, C, 'ch_beat')
    rate = _rate(nb, C, C.frame)                                 # (beats a frame now)
    kick_now = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    nb.next_col()
    # ---- Grid: Count x Count 2 on the floor (x across, y deep), the middle at the origin
    nx = nb.math('MAXIMUM', nb.math('ROUND', g.socket('Count')), 1.0)
    ny = nb.math('MAXIMUM', nb.math('ROUND', g.socket('Count2')), 1.0)
    gp = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nb.mul(nx, ny), 'ROUND'), 'Radius': 0.01}
                 ).outputs[0]
    gi = nb.index()
    gcol = nb.math('FLOORED_MODULO', gi, nx)
    grow = nb.math('FLOOR', nb.div(gi, nx))
    # (v53: Fly - the row where it is now, coming at you Fly rows a beat and wrapping round; with Fly 0 the row
    # itself, exactly)
    growf = nb.math('FLOORED_MODULO', nb.sub(grow, nb.mul(g.socket('Fly'), beat_now)), ny)
    gx = nb.mul(nb.sub(gcol, nb.mul(nb.sub(nx, 1.0), 0.5)), sp)
    gy = nb.mul(nb.sub(growf, nb.mul(nb.sub(ny, 1.0), 0.5)), sp)
    gd = nb.math('SQRT', nb.add(nb.mul(gx, gx), nb.mul(gy, gy)))
    gdmax = nb.math('MAXIMUM', nb.mul(nb.mul(sp, 0.5), nb.math('SQRT', nb.add(
        nb.mul(nb.sub(nx, 1.0), nb.sub(nx, 1.0)), nb.mul(nb.sub(ny, 1.0), nb.sub(ny, 1.0))))), 0.001)
    gp = nb.node('GeometryNodeSetPosition', {'Geometry': gp, 'Position': nb.xyz(gx, gy, H0)}).outputs[0]
    for nm, v in (('mxc_d', gd), ('mxc_u', nb.div(gd, gdmax)), ('mxc_k', grow), ('mxc_t', 0.0), ('mxc_c', 0.0),
                  ('mxc_a', 0.0), ('mxc_r', 0.0)):
        gp = nb.store(gp, nm, v)
    # (v51: across - the column left to right; around - round the middle from the front (-y), mirrored; depth - the
    # row from the front)
    g_ang = nb.math('FRACT', nb.div(nb.math('ARCTAN2', gx, nb.mul(gy, -1.0)), TAU))
    for nm, v in (('mxc_ux', nb.div(gcol, nb.math('MAXIMUM', nb.sub(nx, 1.0), 1.0))),
                  ('mxc_ua', nb.sub(1.0, nb.math('ABSOLUTE', nb.sub(1.0, nb.mul(g_ang, 2.0))))),
                  ('mxc_z', nb.mul(growf, sp))):
        gp = nb.store(gp, nm, v)
    # (v53: the column for Line Along, the depth's place for Light Fade, the ends faded when the rows fly)
    g_zu = nb.div(growf, nb.math('MAXIMUM', nb.sub(ny, 1.0), 1.0))
    g_end = nb.mul(nb.clamp(nb.div(growf, 2.0), 0.0, 1.0), nb.sub(1.0, nb.map_range(
        nb.div(growf, ny), 0.7, 1.0, 0.0, 1.0)))
    g_end = nb.mixf(nb.compare('NOT_EQUAL', g.socket('Fly'), 0.0), 1.0, g_end)
    for nm, v in (('mxc_j', gcol), ('mxc_zu', g_zu), ('mxc_ge', g_end)):
        gp = nb.store(gp, nm, v)
    nb.next_col()
    # ---- Rings: ring k (Count of them) at Inner Radius + k Spacing, Count 2 + k Ring Growth clones round it, each
    # (Trail + 1) times: copy 0 now, copy c where it was c Trail Steps ago
    nk = nb.math('MAXIMUM', nb.math('ROUND', g.socket('Count')), 1.0)
    n0 = nb.math('MAXIMUM', nb.math('ROUND', g.socket('Count2')), 1.0)
    ngr = nb.math('MAXIMUM', nb.math('ROUND', g.socket('Grow')), 0.0)
    ntr = nb.add(nb.math('MAXIMUM', nb.math('ROUND', g.socket('Trail')), 0.0), 1.0)
    mper = nb.madd(ngr, nb.sub(nk, 1.0), n0)                    # (the most on a ring: the outmost's)
    rp = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nb.mul(nb.mul(nk, mper), ntr), 'ROUND'),
                                        'Radius': 0.01}).outputs[0]
    ri = nb.index()
    rrest = nb.math('FLOOR', nb.div(ri, ntr))
    # (each point's copy, place on its ring and ring, stored before the extra places on the inner rings go)
    rp = nb.store(rp, 'mxc_c', nb.math('FLOORED_MODULO', ri, ntr))
    rp = nb.store(rp, 'mxc_j', nb.math('FLOORED_MODULO', rrest, mper))
    rp = nb.store(rp, 'mxc_k', nb.math('FLOOR', nb.div(rrest, mper)))
    rk = nb.named('mxc_k')
    rn = nb.madd(ngr, rk, n0)
    rp = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT'}, inputs={
        'Geometry': rp, 'Selection': nb.compare('GREATER_THAN', nb.named('mxc_j'), nb.sub(rn, 0.5))}).outputs[0]
    rad = nb.madd(rk, sp, g.socket('R0'))
    for nm, v in (('mxc_d', rad), ('mxc_u', nb.div(rk, nb.math('MAXIMUM', nb.sub(nk, 1.0), 1.0))),
                  ('mxc_t', nb.div(nb.named('mxc_c'), ntr)), ('mxc_a', nb.mul(nb.div(nb.named('mxc_j'), rn), TAU)),
                  ('mxc_r', rad)):
        rp = nb.store(rp, nm, v)
    # (v51: across - the place round the ring; around - the same from the bottom, mirrored; depth - out from the
    # inmost ring)
    r_f = nb.div(nb.named('mxc_j'), rn)
    r_fb = nb.math('FRACT', nb.add(r_f, 0.25))                  # (from the bottom: angle 0 is +x, the bottom -z)
    for nm, v in (('mxc_ux', r_f), ('mxc_ua', nb.sub(1.0, nb.math('ABSOLUTE', nb.sub(1.0, nb.mul(r_fb, 2.0))))),
                  ('mxc_z', nb.mul(rk, sp))):
        rp = nb.store(rp, nm, v)
    for nm, v in (('mxc_zu', nb.div(rk, nb.math('MAXIMUM', nb.sub(nk, 1.0), 1.0))), ('mxc_ge', 1.0)):   # (v53)
        rp = nb.store(rp, nm, v)
    nb.next_col()
    # ---- Tunnel: frame k at depth s (k Spacing, less Fly x the beats x Spacing, wrapped to the tunnel's length)
    nt = nb.math('MAXIMUM', nb.math('ROUND', g.socket('Count')), 1.0)
    tl = nb.mul(nt, sp)
    tp = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nt, 'ROUND'), 'Radius': 0.01}).outputs[0]
    ti = nb.index()
    ts = nb.math('FLOORED_MODULO', nb.sub(nb.mul(ti, sp), nb.mul(nb.mul(g.socket('Fly'), beat_now), sp)), tl)
    tp = nb.node('GeometryNodeSetPosition', {'Geometry': tp, 'Position': nb.xyz(0.0, ts, H0)}).outputs[0]
    for nm, v in (('mxc_d', ts), ('mxc_u', nb.div(ts, tl)), ('mxc_k', ti), ('mxc_t', 0.0), ('mxc_c', 0.0),
                  ('mxc_a', 0.0), ('mxc_r', 0.0)):
        tp = nb.store(tp, nm, v)
    for nm, v in (('mxc_ux', nb.div(ts, tl)), ('mxc_ua', nb.div(ts, tl)), ('mxc_z', ts)):     # (v51)
        tp = nb.store(tp, nm, v)
    for nm, v in (('mxc_j', 0.0), ('mxc_zu', nb.div(ts, tl)), ('mxc_ge', 1.0)):               # (v53)
        tp = nb.store(tp, nm, v)
    nb.next_col()
    # ---- v51, Tube: Count rings along +y (going away, flying at you like the tunnel), Count 2 clones round each at
    # Inner Radius, standing in from the wall
    nb_r = nb.math('MAXIMUM', nb.math('ROUND', g.socket('Count')), 1.0)
    nb_a = nb.math('MAXIMUM', nb.math('ROUND', g.socket('Count2')), 1.0)
    bl = nb.mul(nb_r, sp)
    bp = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nb.mul(nb_r, nb_a), 'ROUND'), 'Radius': 0.01}
                 ).outputs[0]
    bi = nb.index()
    bk = nb.math('FLOOR', nb.div(bi, nb_a))
    bj = nb.math('FLOORED_MODULO', bi, nb_a)
    bs = nb.math('FLOORED_MODULO', nb.sub(nb.mul(bk, sp), nb.mul(nb.mul(g.socket('Fly'), beat_now), sp)), bl)
    b_f = nb.div(bj, nb_a)
    b_fb = nb.math('FRACT', nb.add(b_f, 0.25))
    bp = nb.node('GeometryNodeSetPosition', {'Geometry': bp, 'Position': nb.xyz(0.0, bs, H0)}).outputs[0]
    for nm, v in (('mxc_d', bs), ('mxc_u', nb.div(bs, bl)), ('mxc_k', bk), ('mxc_t', 0.0), ('mxc_c', 0.0),
                  ('mxc_a', nb.mul(b_f, TAU)), ('mxc_r', g.socket('R0')), ('mxc_ux', b_f),
                  ('mxc_ua', nb.sub(1.0, nb.math('ABSOLUTE', nb.sub(1.0, nb.mul(b_fb, 2.0))))), ('mxc_z', bs)):
        bp = nb.store(bp, nm, v)
    for nm, v in (('mxc_j', bj), ('mxc_zu', nb.div(bs, bl)), ('mxc_ge', 1.0)):                 # (v53)
        bp = nb.store(bp, nm, v)
    pts = nb.index_switch(nb.float_to_int(arr, 'ROUND'), [gp, rp, tp, bp], data_type='GEOMETRY')
    nb.next_col()
    # ---- the clone's moment: Delay x d beats ago (and its trail copy's c Trail Steps more)
    d = nb.named('mxc_d')
    u_d = nb.clamp(nb.named('mxc_u'), 0.0, 1.0)                # (the distance's place: the tunnel's ends fade by it)
    u = nb.clamp(nb.index_switch(band_by, [nb.named('mxc_u'), nb.named('mxc_ux'), nb.named('mxc_ua'),
                                           nb.math('ABSOLUTE', nb.sub(1.0, nb.mul(nb.named('mxc_ux'), 2.0)))]), 0.0,
                 1.0)                                           # (v52: Middle Out)
    k = nb.named('mxc_k')
    tfr = nb.named('mxc_t')
    d_del = nb.index_switch(delay_by, [d, nb.named('mxc_z')])  # (v51: Delay By)
    back = nb.add(nb.mul(g.socket('Delay'), d_del), nb.mul(nb.named('mxc_c'), g.socket('TrailS')))
    back = nb.add(back, g.socket('DelayOff'))                    # (v53: Delay Offset - 0 adds nothing)
    bd = nb.sub(beat_now, back)                                 # (the beats so far at the clone's moment)
    fd = nb.sub(C.frame, nb.div(back, rate))                    # (the song frame then)
    band = nb.mixf(u, g.socket('BandLo'), g.socket('BandHi'))
    f16 = _sixteenth(nb, C, fd)
    f16p = _sixteenth(nb, C, fd, back=1.0)
    e16 = _snap(nb, nb.div(nb.math('FRACT', nb.mul(bd, 4.0)), 0.6), 1.0)
    lv16 = nb.mixf(e16, _level(nb, C, src, f16p, band, g), _level(nb, C, src, f16, band, g))
    lv = nb.mixf(g.socket('Snap'), _level(nb, C, src, fd, band, g), lv16)
    bass = nb.clamp(_at_t(nb, C, 'ch_bass', fd), 0.0, 1.5)
    wave = nb.mul(nb.math('COSINE', nb.mul(nb.mul(bd, g.socket('WaveF')), TAU)),
                  nb.mixf(g.socket('WaveB'), 1.0, bass))
    kick = nb.math('MAXIMUM', _at_t(nb, C, 'ch_kick', fd), 0.0)
    snare = nb.math('MAXIMUM', _at_t(nb, C, 'ch_snare', fd), 0.0)
    D = nb.add(nb.add(nb.madd(g.socket('SpecK'), lv, g.socket('Base')), nb.mul(g.socket('WaveK'), wave)),
               nb.add(nb.mul(g.socket('RipK'), kick), nb.mul(g.socket('SnK'), snare)))
    tx_ = nb.sub(1.0, nb.mul(nb.named('mxc_ux'), 2.0))                 # (v52: Taper - 0 leaves D as it was)
    D = nb.mul(D, nb.sub(1.0, nb.mul(g.socket('Taper'), nb.mul(tx_, tx_))))
    Dp = nb.math('MAXIMUM', D, 0.001)
    push = nb.mul(g.socket('Push'), nb.sub(D, g.socket('Base')))
    # (the turn: Turn x the steps so far, the current step eased in; 'mid' 1 half way through a step)
    tb = nb.mul(bd, g.socket('TurnN'))
    tn = nb.math('FLOOR', tb)
    prog = _snap(nb, nb.div(nb.math('FRACT', tb), nb.math('MAXIMUM', g.socket('TurnE'), 0.01)), g.socket('TurnS'))
    theta = nb.add(nb.math('FLOORED_MODULO', nb.mul(g.socket('Turn'), tn), TAU), nb.mul(g.socket('Turn'), prog))
    mid = nb.mul(nb.math('SINE', nb.mul(prog, math.pi)), nb.compare('NOT_EQUAL', g.socket('Turn'), 0.0))
    wf = nb.sub(1.0, nb.mul(g.socket('Shrink'), mid))
    # (the phase: ring k (PhA + k PhB) turns a phrase, by the bars so far - smooth, or stepped on the beats)
    bar_d = _at_t(nb, C, 'ch_bar', fd)
    bar_step = nb.div(_tick_of(nb, nb.mul(bar_d, 4.0), g.socket('TurnE'), g.socket('TurnS')), 4.0)
    bars = nb.mixf(g.socket('PhStep'), bar_d, bar_step)
    turns = nb.div(nb.mul(nb.madd(k, g.socket('PhB'), g.socket('PhA')), bars), nb.math('MAXIMUM', g.socket('PhBars'),
                                                                                         0.01))
    ang = nb.add(nb.add(nb.named('mxc_a'), nb.mul(nb.math('FRACT', turns), TAU)), theta)
    # (the light: rest + band + kick + the beat's flash as it reaches the clone, the downbeat brighter)
    downb = nb.compare('LESS_THAN', nb.math('FRACT', bar_d), 0.25 - 0.001)
    flash = nb.mul(nb.mul(g.socket('Flash'), nb.math('EXPONENT', nb.mul(nb.math('FRACT', bd), nb.mul(
        g.socket('FlashD'), -1.0)))), nb.madd(downb, 0.8, 1.0))
    tfade = nb.sub(1.0, tfr)
    # (v53: Light Now - the light read the song now: the band's level, the kick and the beat's flash, mixed in by
    # it; 0 leaves them at the clone's moment exactly)
    f16n = _sixteenth(nb, C, C.frame)
    f16pn = _sixteenth(nb, C, C.frame, back=1.0)
    e16n = _snap(nb, nb.div(nb.math('FRACT', nb.mul(beat_now, 4.0)), 0.6), 1.0)
    lv_now = nb.mixf(g.socket('Snap'), _level(nb, C, src, C.frame, band, g),
                     nb.mixf(e16n, _level(nb, C, src, f16pn, band, g), _level(nb, C, src, f16n, band, g)))
    downb_n = nb.compare('LESS_THAN', nb.math('FRACT', _smooth(nb, C, 'ch_bar')), 0.25 - 0.001)
    flash_n = nb.mul(nb.mul(g.socket('Flash'), nb.math('EXPONENT', nb.mul(nb.math('FRACT', beat_now), nb.mul(
        g.socket('FlashD'), -1.0)))), nb.madd(downb_n, 0.8, 1.0))
    ln_ = g.socket('LightNow')
    lv_l = nb.mixf(ln_, lv, lv_now)
    kick_l = nb.mixf(ln_, kick, kick_now)
    flash = nb.mixf(ln_, flash, flash_n)
    lvl = nb.add(nb.add(g.socket('RestL'), nb.mul(g.socket('Light'), lv_l)), nb.add(nb.mul(g.socket('KickL'),
                                                                                           kick_l), flash))
    # (v53: Light Fade - toward the far end of the Delay By direction; the grid's ends when its rows fly. 0 and a
    # still grid leave the light exactly as it was: x 1)
    lfade = nb.mul(nb.sub(1.0, nb.mul(g.socket('LightFade'), nb.index_switch(delay_by, [u_d, nb.clamp(
        nb.named('mxc_zu'), 0.0, 1.0)]))), nb.named('mxc_ge'))
    lvl = nb.mul(lvl, lfade)
    nb.next_col()
    # ---- where each clone goes, how it is turned and sized
    # grid: on the floor, a tile lifted by its drive, the others by Push; Turn Lift half way through a turn
    gpos = nb.xyz(nb.sep(nb.position())[0], nb.sep(nb.position())[1], nb.add(nb.add(H0, nb.mul(g.socket('TLift'), mid)),
                                                                             nb.mixf(s_tile, push, Dp)))
    # rings: round the middle at the clone's angle, pushed out
    rr_ = nb.add(nb.named('mxc_r'), push)
    rpos = nb.xyz(nb.mul(rr_, nb.math('COSINE', ang)), 0.0, nb.add(H0, nb.mul(rr_, nb.math('SINE', ang))))
    pos = nb.mixv(is_r, nb.mixv(is_t, gpos, nb.xyz(0.0, nb.named('mxc_d'), H0)), rpos)
    # (v51) the tube: round the axis at its angle (with the turn and the twist), pushed in or out
    tb_ang = nb.add(nb.add(nb.named('mxc_a'), theta), nb.mul(g.socket('Twist'), k))
    tb_r = nb.add(nb.named('mxc_r'), push)
    tb_pos = nb.xyz(nb.mul(tb_r, nb.math('COSINE', tb_ang)), nb.named('mxc_d'),
                    nb.add(H0, nb.mul(tb_r, nb.math('SINE', tb_ang))))
    pos = nb.switch('VECTOR', is_tb, pos, tb_pos)
    # (v51) the orbit: round a circle where it stands - in the floor on the grid, across the tunnel elsewhere
    orb_a = nb.mul(nb.mul(bd, g.socket('OrbN')), TAU)
    orb_c, orb_s = nb.math('COSINE', orb_a), nb.math('SINE', orb_a)
    orb = nb.switch('VECTOR', is_g, nb.xyz(orb_c, 0.0, orb_s), nb.xyz(orb_c, orb_s, 0.0))
    orb_r = nb.madd(g.socket('OrbD'), nb.sub(D, g.socket('Base')), g.socket('Orbit'))     # (wider by the drive)
    pos = nb.vmath('ADD', pos, nb.vmath('SCALE', orb, scale=orb_r))
    # (Euler XYZ: x then y then z) grid: about z; rings: tiles and frames face you, spun round to their angle; columns
    # and bars point out; tunnel: frames face along it, turned about it
    flat = nb.add(nb.add(s_tile, s_frm), s_dot)
    ex = nb.add(nb.mul(is_r, nb.mul(flat, HALF_PI)), nb.mul(is_t, HALF_PI))
    ey_r = nb.add(nb.mul(flat, nb.sub(theta, ang)), nb.mul(nb.sub(1.0, flat), nb.sub(HALF_PI, ang)))
    ey = nb.add(nb.mul(is_r, ey_r), nb.mul(is_t, nb.madd(g.socket('Twist'), k, theta)))
    ez = nb.mul(is_g, theta)
    eul = nb.switch('VECTOR', is_tb, nb.xyz(ex, ey, ez), nb.xyz(0.0, nb.sub(-HALF_PI, tb_ang), 0.0))   # (v51: the
    rot = nb.node('FunctionNodeEulerToRotation', {'Euler': eul}).outputs[0]                  # tube: standing in)
    # sizes: columns and bars as tall as their drive; tiles their width (by the drive off the grid); dots and frames
    # all over; a trail copy smaller behind
    tile_s = nb.mixf(is_g, Dp, 1.0)
    tall = nb.add(s_col, s_bar)
    sc_xy = nb.mul(wf, nb.add(nb.add(tall, nb.mul(s_tile, tile_s)), nb.mul(nb.add(s_dot, s_frm), Dp)))
    sc_z = nb.add(nb.add(nb.mul(tall, Dp), s_tile), nb.mul(nb.add(s_dot, s_frm), nb.mul(wf, Dp)))
    tsz = nb.math('SQRT', nb.math('MAXIMUM', tfade, 0.0))
    scale = nb.vmath('SCALE', nb.xyz(sc_xy, sc_xy, sc_z), scale=nb.mixf(is_r, 1.0, tsz))
    # (the tunnel's ends fading: the near frames and the far ones)
    endf = nb.mixf(nb.add(is_t, is_tb), 1.0, nb.mul(nb.clamp(nb.div(nb.named('mxc_d'), nb.mul(sp, 2.0)), 0.0, 1.0),
                                                  nb.sub(1.0, nb.map_range(u_d, 0.7, 1.0, 0.0, 1.0))))
    pts = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Position': pos}).outputs[0]
    pts = _parts(nb, pts, 0, u=u, val=lv, age=tfr, lvl=nb.mul(nb.mul(lvl, tfade), endf),
                 hit=nb.mul(nb.mul(nb.add(flash, nb.mul(kick_l, g.socket('KickL'))), nb.mul(tfade, endf)), lfade))
    nb.next_col()
    # ---- the shapes (made at Size and Thickness; the drive scales them)
    S_ = g.socket('Size')
    T_ = g.socket('Thick')
    col_m = _shape_box(nb, S_, S_, 1.0, 0.5)
    tile_m = _shape_box(nb, S_, S_, T_, 0.0)
    dot_m = nb.node('GeometryNodeMeshIcoSphere', {'Radius': nb.mul(S_, 0.5), 'Subdivisions': 2}).outputs['Mesh']
    dot_m = nb.store(dot_m, 'mxc_q', nb.vmath('SCALE', nb.position(), scale=nb.div(2.0, S_)), data_type='FLOAT_VECTOR')
    dot_m = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': dot_m, 'Shade Smooth': True}).outputs[0]
    sq = nb.node('GeometryNodeCurvePrimitiveQuadrilateral', props={'mode': 'RECTANGLE'}, inputs={
        'Width': S_, 'Height': S_}).outputs['Curve']
    # (v51: Sides - a regular polygon whose flats are Size apart; 4 the square as before)
    sides = g.socket('Sides')
    poly = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': sides, 'Radius': nb.div(
        nb.mul(S_, 0.5), nb.math('COSINE', nb.div(math.pi, nb.math('MAXIMUM', sides, 3.0))))}).outputs['Curve']
    sq = nb.switch('GEOMETRY', nb.compare('EQUAL', sides, 4.0), poly, sq)
    prof = nb.node('GeometryNodeCurvePrimitiveQuadrilateral', props={'mode': 'RECTANGLE'}, inputs={
        'Width': T_, 'Height': T_}).outputs['Curve']
    frm_m = nb.node('GeometryNodeCurveToMesh', {'Curve': sq, 'Profile Curve': prof, 'Fill Caps': False}).outputs[0]
    frm_m = nb.store(frm_m, 'mxc_q', nb.vmath('SCALE', nb.position(), scale=nb.div(2.0, S_)), data_type='FLOAT_VECTOR')
    bar_m = _shape_box(nb, T_, T_, 1.0, 0.5)
    shapes = []
    for i, m in enumerate((col_m, tile_m, dot_m, frm_m, bar_m)):
        shapes.append(nb.store(m, 'mxc_s', float(i)))
    shape = nb.index_switch(nb.float_to_int(shp, 'ROUND'), shapes, data_type='GEOMETRY')
    clones = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': shape, 'Rotation': rot,
                                                      'Scale': scale}).outputs[0]
    clones = nb.node('GeometryNodeRealizeInstances', {'Geometry': clones}).outputs[0]
    nb.next_col()
    # ---- v52, the Line: a line through where each clone's column would end (its place + its drive along its up),
    # joined row by row on the grid (by the column), round each ring and each ring of the tube (closed, by the
    # angle), down the tunnel (by the depth); Line Fill: the dark under it, the line's own edges drawn back to the
    # clones' places
    up = nb.node('FunctionNodeRotateVector', {'Vector': nb.xyz(0.0, 0.0, Dp), 'Rotation': rot}).outputs[0]
    lpts = nb.store(pts, 'mxc_bp', nb.position(), data_type='FLOAT_VECTOR')
    lpts = nb.node('GeometryNodeSetPosition', {'Geometry': lpts, 'Offset': up}).outputs[0]
    arr_i = nb.float_to_int(arr, 'ROUND')
    gid = nb.index_switch(arr_i, [nb.named('mxc_k'), nb.madd(nb.named('mxc_c'), 1000.0, nb.named('mxc_k')), 0.0,
                                  nb.named('mxc_k')])
    wgt = nb.index_switch(arr_i, [nb.named('mxc_ux'), nb.named('mxc_a'), nb.named('mxc_d'), nb.named('mxc_a')])
    crv = nb.node('GeometryNodePointsToCurves', {'Points': lpts, 'Curve Group ID': nb.float_to_int(gid, 'ROUND'),
                                                 'Weight': wgt}).outputs[0]
    crv = nb.node('GeometryNodeSetSplineCyclic', {'Geometry': crv, 'Cyclic': nb.compare(
        'GREATER_THAN', nb.add(is_r, is_tb), 0.5)}).outputs[0]
    lprof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 6, 'Radius': nb.mul(T_, 0.5)}).outputs['Curve']
    lmesh = nb.node('GeometryNodeCurveToMesh', {'Curve': crv, 'Profile Curve': lprof, 'Fill Caps': False}).outputs[0]
    lmesh = nb.store(nb.store(lmesh, 'mxc_q', nb.xyz(0.0, 0.0, 0.0), data_type='FLOAT_VECTOR'), 'mxc_s', 6.0)
    fedge = nb.node('GeometryNodeCurveToMesh', {'Curve': crv, 'Fill Caps': False}).outputs[0]
    ext = nb.node('GeometryNodeExtrudeMesh', props={'mode': 'EDGES'}, inputs={'Mesh': fedge, 'Offset Scale': 0.0})
    fill = nb.node('GeometryNodeSetPosition', {'Geometry': ext.outputs['Mesh'], 'Selection': ext.outputs['Top'],
                                               'Position': nb.named('mxc_bp', 'FLOAT_VECTOR')}).outputs[0]
    fill = nb.store(nb.store(fill, 'mxc_q', nb.xyz(0.0, 0.0, 0.0), data_type='FLOAT_VECTOR'), 'mxc_s', 7.0)
    # (v53, Line Along: the columns - the grid's going away, the rings' spokes, the tube's lines down it, by the
    # clone's column (mxc_j; a trail copy its own), each from near to far; never closed)
    cgid = nb.index_switch(arr_i, [nb.named('mxc_j'), nb.madd(nb.named('mxc_c'), 1000.0, nb.named('mxc_j')), 0.0,
                                   nb.named('mxc_j')])
    cwgt = nb.index_switch(arr_i, [nb.named('mxc_z'), nb.named('mxc_d'), nb.named('mxc_d'), nb.named('mxc_d')])
    ccrv = nb.node('GeometryNodePointsToCurves', {'Points': lpts, 'Curve Group ID': nb.float_to_int(cgid, 'ROUND'),
                                                  'Weight': cwgt}).outputs[0]
    cmesh = nb.node('GeometryNodeCurveToMesh', {'Curve': ccrv, 'Profile Curve': lprof, 'Fill Caps': False}).outputs[0]
    cmesh = nb.store(nb.store(cmesh, 'mxc_q', nb.xyz(0.0, 0.0, 0.0), data_type='FLOAT_VECTOR'), 'mxc_s', 6.0)
    lines = nb.index_switch(line_along, [lmesh, cmesh, _join(nb, lmesh, cmesh)], data_type='GEOMETRY')
    fill_on = nb.mul(nb.compare('GREATER_THAN', g.socket('LineFill'), 0.5), nb.compare('NOT_EQUAL', _f(nb, line_along),
                                                                                   1.0))
    lgeo = _join(nb, lines, _on(nb, nb.compare('GREATER_THAN', fill_on, 0.5), fill))
    clones = nb.switch('GEOMETRY', nb.compare('GREATER_THAN', s_line, 0.5), clones, lgeo)
    nb.next_col()
    # ---- the rings' guide lines: a thin circle at each ring (rings only, Guides above 0)
    gpts = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(nk, 'ROUND'), 'Radius': 0.01}).outputs[0]
    gk = nb.index()
    gpts = nb.store(gpts, 'mxc_gr', nb.madd(gk, sp, g.socket('R0')))
    gu = nb.div(gk, nb.math('MAXIMUM', nb.sub(nk, 1.0), 1.0))
    gpts = _parts(nb, gpts, 1, u=gu, val=0.0, age=0.0, lvl=g.socket('Guides'), hit=0.0)
    circ = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 160, 'Radius': 1.0}).outputs['Curve']
    gr = nb.named('mxc_gr')
    gcur = nb.node('GeometryNodeRealizeInstances', {'Geometry': nb.node('GeometryNodeInstanceOnPoints', {
        'Points': gpts, 'Instance': circ, 'Scale': nb.xyz(gr, gr, 1.0)}).outputs[0]}).outputs[0]
    gprof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 4, 'Radius': 0.005}).outputs['Curve']
    guides = nb.node('GeometryNodeCurveToMesh', {'Curve': gcur, 'Profile Curve': gprof, 'Fill Caps': False}
                     ).outputs[0]
    guides = nb.store(nb.store(guides, 'mxc_q', nb.xyz(0.0, 0.0, 0.0), data_type='FLOAT_VECTOR'), 'mxc_s', 5.0)
    guides = _xform(nb, guides, translate=nb.xyz(0.0, 0.0, H0), rot=_euler(nb, HALF_PI, 0.0, 0.0))
    show_g = nb.mul(is_r, nb.compare('GREATER_THAN', g.socket('Guides'), 0.0))
    geo = _join(nb, clones, _on(nb, show_g, guides))
    geo = nb.store(nb.store(geo, 'mx_glow', drop), 'mx_kick', kick_now)
    geo = _remove(nb, geo, 'mxc_d', 'mxc_u', 'mxc_k', 'mxc_t', 'mxc_c', 'mxc_j', 'mxc_a', 'mxc_r', 'mxc_gr', 'mxc_ux',
                  'mxc_ua', 'mxc_z', 'mxc_bp', 'mxc_zu', 'mxc_ge')
    nb.link(_set_mat(nb, g, geo), g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'Arr', 'Grid')
    _menu_default(g, 'Shape', 'Column')
    _menu_default(g, 'BandBy', 'Distance')
    _menu_default(g, 'DelayBy', 'Distance')
    _menu_default(g, 'LineAlong', 'Rows')
    t['mx_version'] = V50_CHANGED['MX Cloner']
    return t


# ------------------------------------------------------------------------------------ MX Screen
def build_screen():
    """v50: a flat screen Width x Height standing in the x-z plane at the origin (facing -y, the camera), Columns x
    Rows points, that carries the song for a shader: mxs_xy its place in metres from its middle; mxs_b the beats so
    far, mxs_tk the beats stepped (each step eased over Tick Ease from the beat), mxs_bar the bars so far, mxs_t the
    seconds; mxs_k, mxs_s, mxs_h the kick's, snare's and hats' envelopes; mxs_bass, mxs_e the bass and the energy;
    mx_u its place across (0 - 1), mx_val up; mx_lvl the spectrum across it (the lows on the left), each column
    snapping to its band on every 16th.
    v53 (version 2): History - each point also reads the song at its own moment, its share of History beats ago:
    History By Down - now at Now At up the screen, older going down (a waterfall); Across - now at Now At across,
    older going left (a chart recorder) - over History Span of the screen, the points past it reading the
    oldest. At its moment: mxs_bh the beats so far, mxs_kh / mxs_sh / mxs_hh the kick's, snare's and hats'
    envelopes, mxs_bah the bass, mxs_eh the energy, mxs_vh the vocals, mxs_lh its band of the spectrum (not
    snapped); mxs_v the vocals now. Band From / Band To: where across the screen Low Band and High Band sit, so the
    spectrum can span just what is in view. At their defaults the v50 values are exactly as they were.
    v54 (version 3) - the time slip (CGMatter's time displacement: every point a different moment): History By Radial
    - now in the middle, older going out (its share 1 - its distance from the middle over half the Height, against
    Now At and History Span); Blocks - the screen cut into Blocks across (square, as many down as fit), Slip Share of
    them dealt a lag every Re-roll beats (by Slip Seed): 1 to Slip Steps steps of History / Slip Steps beats, the rest
    now; the grid split along the blocks' edges where its lines meet them, so a block's moment ends sharp at its edge.
    Slip Steps (Down, Across, Radial): each point's lag rounded down to whole steps of History / Slip Steps - rings
    or bands each a whole number of beats late, so the kicks still land together. Stored too: mxs_tkh the beats
    stepped at its moment, mxs_barh the bars then, mxs_lag its lag's share of History (0 - 1)."""
    t = new_tree('MX Screen')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Screen')
    g.inp('Width', 'FLOAT', 16.0, 0.01, 500.0, subtype='DISTANCE')
    g.inp('Height', 'FLOAT', 9.0, 0.01, 500.0, subtype='DISTANCE', key='Ht')
    g.inp('Columns', 'INT', 128, 2, 2048, description='Points across (the spectrum\'s resolution)')
    g.inp('Rows', 'INT', 2, 2, 2048)
    g.inp('Lift', 'FLOAT', 0.0, -100.0, 100.0, subtype='DISTANCE', description='The screen\'s middle above the floor')
    g.inp('Tick Ease', 'FLOAT', 0.3, 0.02, 1.0, subtype='FACTOR', key='TickE', description='The share of a beat a '
          'stepped move takes')
    g.inp('Tick Snap', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', key='TickS')
    g.panel('Spectrum')
    g.inp('Source', 'MENU', key='Source', description='The spectrum across the screen (the lows on the left)')
    g.inp('Low Band', 'FLOAT', 1.0, 0.0, 511.0, key='BandLo')
    g.inp('High Band', 'FLOAT', 56.0, 0.0, 511.0, key='BandHi')
    g.inp('Band From', 'FLOAT', 0.0, 0.0, 1.0, subtype='FACTOR', key='BandFrom', description='v53: where across the '
          'screen Low Band sits (0 - 1), so the spectrum can span just the part of the screen in view')
    g.inp('Band To', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', key='BandTo', description='v53: where across the '
          'screen High Band sits')
    g.inp('Curve', 'FLOAT', 1.5, 0.2, 6.0)
    g.inp('Gain', 'FLOAT', 1.0, 0.0, 20.0)
    g.inp('Drop Glow', 'FLOAT', 0.8, 0.0, 10.0, key='DropGlow')
    g.panel('History')
    g.inp('History', 'FLOAT', 0.0, 0.0, 256.0, description='v53: beats of the song\'s past across the screen - '
          'each point also reads the song its share of them ago (for a waterfall or a chart recorder)')
    g.inp('History By', 'MENU', key='HistBy', description='v53: Down - now at the top, older going down; Across '
          '- now at the right, older going left')
    g.inp('Now At', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', key='NowAt', description='v53: where now is, up or '
          'across the screen (0 - 1)')
    g.inp('History Span', 'FLOAT', 1.0, 0.01, 1.0, subtype='FACTOR', key='HistSpan', description='v53: the '
          'share of the screen the History covers, back from Now At')
    g.inp('Slip Steps', 'INT', 0, 0, 64, key='SlipN', description='v54: each point\'s lag in whole steps of History / '
          'Slip Steps beats (rings or bands a whole beat late keep the kicks together); Blocks: a slipped block 1 to '
          'Slip Steps steps late (0: smooth)')
    g.inp('Blocks', 'INT', 12, 1, 256, key='SlipB', description='v54, History By Blocks: blocks across the screen '
          '(square; the grid\'s Columns - 1 and Rows - 1 a multiple of the blocks across and down cut them sharp)')
    g.inp('Slip Share', 'FLOAT', 0.4, 0.0, 1.0, subtype='FACTOR', key='SlipShare', description='v54, Blocks: the '
          'share of blocks that slip back')
    g.inp('Re-roll', 'FLOAT', 1.0, 0.0625, 64.0, key='SlipRe', description='v54, Blocks: beats between deals of the '
          'slipped blocks')
    g.inp('Slip Seed', 'INT', 0, 0, 10000, key='SlipSeed')
    g.panel('Look')
    g.inp('Material', 'MATERIAL', description='What the screen shows (the Screen surfaces)')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    W, Ht = g.socket('Width'), g.socket('Ht')
    grid = nb.node('GeometryNodeMeshGrid', {'Size X': W, 'Size Y': Ht, 'Vertices X': g.socket('Columns'),
                                            'Vertices Y': g.socket('Rows')}).outputs['Mesh']
    beat = _smooth(nb, C, 'ch_beat')
    bar = _smooth(nb, C, 'ch_bar')
    tick = _tick_of(nb, beat, g.socket('TickE'), g.socket('TickS'))
    fps = nb.math('MAXIMUM', g.socket('FPS'), 1.0)
    kick = nb.math('MAXIMUM', _smooth(nb, C, 'ch_kick'), 0.0)
    drop = nb.madd(C.chan_at('ch_drop', C.frame), g.socket('DropGlow'), 1.0)
    f16 = _sixteenth(nb, C, C.frame)
    f16p = _sixteenth(nb, C, C.frame, back=1.0)
    e16 = _snap(nb, nb.div(nb.math('FRACT', nb.mul(beat, 4.0)), 0.6), 1.0)
    nb.next_col()
    # (v54: History By Blocks - the grid split along the blocks' edges (where its lines meet them), so no face spans
    # two blocks and a block's moment ends sharp; any other History By leaves the grid as it was)
    hist_by = nb.menu_switch(g.socket('HistBy'), SCREEN_HIST_BY, data_type='INT')
    is_blk = nb.compare('EQUAL', nb.add(hist_by, 0.0), 3.0)
    nbx = nb.math('MAXIMUM', nb.math('ROUND', g.socket('SlipB')), 1.0)
    nby = nb.math('MAXIMUM', nb.math('ROUND', nb.div(nb.mul(nbx, Ht), W)), 1.0)
    ex_, ey_, _ez = nb.sep(nb.position())
    fxl = nb.mul(nb.add(nb.div(ex_, W), 0.5), nbx)
    fyl = nb.mul(nb.add(nb.div(ey_, Ht), 0.5), nby)
    on_line = nb.math('MAXIMUM', nb.compare('LESS_THAN', nb.math('ABSOLUTE', nb.sub(fxl, nb.math('ROUND', fxl))),
                                            0.002),
                      nb.compare('LESS_THAN', nb.math('ABSOLUTE', nb.sub(fyl, nb.math('ROUND', fyl))), 0.002))
    split = nb.node('GeometryNodeSplitEdges', {'Mesh': grid, 'Selection': nb.compare('GREATER_THAN', on_line, 0.5)}
                    ).outputs[0]
    grid = nb.switch('GEOMETRY', is_blk, grid, split)
    # (what depends on the place: stored in the grid's own plane, before it is stood up)
    px, py, _pz = nb.sep(nb.position())
    xu = nb.clamp(nb.add(nb.div(px, W), 0.5), 0.0, 1.0)
    yu = nb.clamp(nb.add(nb.div(py, Ht), 0.5), 0.0, 1.0)
    # (v53: Band From / Band To - 0 and 1 leave the place across exactly as it was)
    bu = nb.clamp(nb.div(nb.sub(xu, g.socket('BandFrom')), nb.math('MAXIMUM', nb.sub(g.socket('BandTo'),
                                                                          g.socket('BandFrom')), 0.001)), 0.0, 1.0)
    band = nb.mixf(bu, g.socket('BandLo'), g.socket('BandHi'))
    lv = nb.mixf(e16, _level(nb, C, src, f16p, band, g), _level(nb, C, src, f16, band, g))
    grid = nb.store(grid, 'mxs_xy', nb.xyz(px, py, 0.0), data_type='FLOAT_VECTOR')
    grid = _parts(nb, grid, 0, u=xu, val=yu, age=0.0, lvl=lv, hit=kick, glow=drop, kick=kick)
    # (v53: History - the point's moment, its share of History beats ago, and the song then; v54: Radial - its place
    # 1 - its distance from the middle over half the Height; Blocks - its block's lag (the block found on its faces,
    # so a split edge's two sides keep their own), dealt every Re-roll beats; Slip Steps - the share rounded down to
    # whole steps. Down and Across with Slip Steps 0 go through to v53's share exactly)
    ru = nb.sub(1.0, nb.div(nb.math('SQRT', nb.add(nb.mul(px, px), nb.mul(py, py))), nb.mul(Ht, 0.5)))
    hpl = nb.index_switch(hist_by, [yu, xu, ru, 0.0])
    share = nb.clamp(nb.div(nb.sub(g.socket('NowAt'), hpl), g.socket('HistSpan')), 0.0, 1.0)
    sn_ = nb.math('MAXIMUM', nb.math('ROUND', g.socket('SlipN')), 0.0)
    stepped = nb.div(nb.math('MINIMUM', nb.math('FLOOR', nb.mul(share, nb.add(sn_, 1.0))), sn_),
                     nb.math('MAXIMUM', sn_, 1.0))
    share = nb.switch('FLOAT', nb.compare('GREATER_THAN', sn_, 0.5), share, stepped)
    blk = nb.node('GeometryNodeFieldOnDomain', props={'domain': 'FACE', 'data_type': 'FLOAT_VECTOR'}, inputs={
        'Value': nb.xyz(nb.math('FLOOR', nb.mul(nb.add(nb.div(px, W), 0.5), nbx)),
                        nb.math('FLOOR', nb.mul(nb.add(nb.div(py, Ht), 0.5), nby)), 0.0)}).outputs[0]
    bkx, bky, _bkz = nb.sep(blk)
    bkx, bky = nb.math('ROUND', bkx), nb.math('ROUND', bky)
    deal = nb.math('FLOOR', nb.div(beat, nb.math('MAXIMUM', g.socket('SlipRe'), 0.0625)))
    sseed = nb.add(g.socket('SlipSeed'), 0.0)

    def _wn(a, b_, c_, d_):
        return nb.out(nb.node('ShaderNodeTexWhiteNoise', props={'noise_dimensions': '4D'}, inputs={
            'Vector': nb.xyz(nb.add(a, 0.37), nb.add(b_, 0.61), nb.add(c_, 0.13)), 'W': nb.add(d_, 0.29)}))
    slips = nb.compare('LESS_THAN', _wn(bkx, bky, deal, sseed), g.socket('SlipShare'))
    h2 = _wn(bkx, bky, deal, nb.add(sseed, 1.0))
    bshare = nb.switch('FLOAT', nb.compare('GREATER_THAN', sn_, 0.5), nb.math('MAXIMUM', h2, 0.05),
                       nb.div(nb.add(nb.math('MINIMUM', nb.math('FLOOR', nb.mul(h2, sn_)), nb.sub(sn_, 1.0)), 1.0),
                              nb.math('MAXIMUM', sn_, 1.0)))
    share = nb.switch('FLOAT', is_blk, share, nb.mul(nb.add(slips, 0.0), bshare))
    hback = nb.mul(g.socket('History'), share)
    rate = _rate(nb, C, C.frame)
    fdh = nb.sub(C.frame, nb.div(hback, rate))
    hvals = (('mxs_bh', nb.sub(beat, hback)), ('mxs_kh', nb.math('MAXIMUM', _at_t(nb, C, 'ch_kick', fdh), 0.0)),
             ('mxs_sh', nb.math('MAXIMUM', _at_t(nb, C, 'ch_snare', fdh), 0.0)),
             ('mxs_hh', nb.math('MAXIMUM', _at_t(nb, C, 'ch_hats', fdh), 0.0)),
             ('mxs_bah', nb.clamp(_at_t(nb, C, 'ch_bass', fdh), 0.0, 1.5)),
             ('mxs_eh', nb.clamp(_at_t(nb, C, 'ch_energy', fdh), 0.0, 1.5)),
             ('mxs_vh', nb.clamp(_at_t(nb, C, 'ch_vocals', fdh), 0.0, 1.5)),
             ('mxs_lh', _level(nb, C, src, fdh, band, g)),
             # (v54: the beats stepped and the bars at its moment, its lag's share of History)
             ('mxs_tkh', _tick_of(nb, nb.sub(beat, hback), g.socket('TickE'), g.socket('TickS'))),
             ('mxs_barh', _at_t(nb, C, 'ch_bar', fdh)), ('mxs_lag', share))
    for nm, v in hvals:
        grid = nb.store(grid, nm, v)
    grid = _xform(nb, grid, translate=nb.xyz(0.0, 0.0, g.socket('Lift')), rot=_euler(nb, HALF_PI, 0.0, 0.0))
    nb.next_col()
    vals = (('mxs_b', beat), ('mxs_tk', tick), ('mxs_bar', bar), ('mxs_t', nb.div(C.frame, fps)),
            ('mxs_k', kick), ('mxs_s', nb.math('MAXIMUM', _smooth(nb, C, 'ch_snare'), 0.0)),
            ('mxs_h', nb.math('MAXIMUM', _smooth(nb, C, 'ch_hats'), 0.0)),
            ('mxs_bass', nb.clamp(_smooth(nb, C, 'ch_bass'), 0.0, 1.5)),
            ('mxs_e', nb.clamp(_smooth(nb, C, 'ch_energy'), 0.0, 1.5)),
            ('mxs_v', nb.clamp(_smooth(nb, C, 'ch_vocals'), 0.0, 1.5)))                         # (v53)
    for nm, v in vals:
        grid = nb.store(grid, nm, v)
    nb.link(_set_mat(nb, g, grid), g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'HistBy', 'Down')
    t['mx_version'] = V50_CHANGED['MX Screen']
    return t


BUILDERS = {'MX Cloner': build_cloner, 'MX Screen': build_screen}
for _n, _b in BUILDERS.items():
    _b.version = V50_CHANGED.get(_n, V50_VERSION)
