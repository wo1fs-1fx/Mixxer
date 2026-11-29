"""v54 Looks: Modular 5, round 26 ("hey could u do another round of new audio reactive technique presets?"). One
technique each, the song wired into the technique itself, nothing modelled: the patches of the two new modules
(groups_v54) - Chaos's iterated maps and Automaton's cellular automata.

  FRACTAL_FLAME  Neb Motion's JWildfire fractal flame: a shell of glowing points thrown through three swirling maps,
                 the flame stepping to a new shape on every beat, bent by the bass, thrown out by the kick
  CLIFFORD_DUST  Clifford Pickover's attractor: loops of light dust settling where the map keeps sending them, its
                 a and b going round a step every beat so the loops re-form, flashing on the kick
  JULIA_DUST     A Julia set's edge drawn in dust by inverse iteration, its c walking round the Mandelbrot set's
                 cardioid a step every beat - lace, rabbits, dendrites - lit by the band of its place along the edge
  LIFE_BAR       CGMatter's Game of Life on a phosphor grid: Conway's rules run a generation every 16th from a soup
                 the song seeds every four bars (each column its band), the kick dropping gliders in, the dead
                 leaving an afterglow
  BRAIN_STORM    Brian's Brain: cells fire, die and rest - waves and gliders storming across the grid from the song's
                 seed every two bars, the kick sparking new fires, the dying trailing blue
  RULE_30        Wolfram's Rule 30 printed a row every 16th like a strip printer, the rows moving up, seeded from the
                 song every eight bars, the kick flipping cells of the new row
  SLIPPED_TRACES Circuit Traces in time slip (the Screen's v54 History By Blocks): blocks of the board dealt a beat or
                 two late on every beat, their pulses out of step with the rest, cut sharp at the blocks' edges
  ECHO_HEX       Hex HUD in time slip by rings (History By Radial, Slip Steps): each ring of the screen a whole beat
                 further back going out, so every beat's light echoes outward in steps
  SPIRAL_RADAR   Radar Sweep in time slip, smoothly by the distance: further out, further back, so the sweep curls into
                 a spiral arm and the pings bend
  TWISTER        The demo scene's twister: five square bars twisting as a wave climbs them, a quarter turn on every
                 beat, data scrolling up their faces
  VECTOR_MONITOR A vector display: a beam drawing a wireframe cube round a counter-turning octahedron over a ground
                 grid flowing toward you, a quarter turn on every beat
  ARROW_FIELD    CGMatter's arrows aiming at wandering dots: a field of needles pointing where the four drums, wandering
                 the screen as charges, pull them
"""
from . import groups_v54, surfaces_v54  # noqa: F401  (the v54 modules and surfaces)
from .layers import CAM_BAND, CAM_FRONT, ICONS, LOOK_GROUPS, STYLES, _cam, add_layer, look
from .looks_v33 import _colours, _knobs  # noqa: F401
from .looks_v50 import _screen

NEW = []        # the v54 Modular Looks, in panel order (after v53's)
SECTION = 'Modular'

STYLES['CHAOS'] = ('MX Chaos', 'Chaos', 'Iterated maps: a cloud of points thrown through a few maps again and again '
                   'until it lies on their fractal (a flame, an attractor, a Julia set)')
STYLES['AUTOMATON'] = ('MX Automaton', 'Automaton', 'Cellular automata on a grid of cells: Life, Brian\'s Brain, a '
                       'one-line Wolfram rule - seeded from the song, a generation every 16th')


def _mark(key, icon):
    for title, keys in LOOK_GROUPS:
        if title == SECTION:
            if key not in keys:
                keys.append(key)
            break
    else:
        LOOK_GROUPS.append((SECTION, [key]))
    if key not in NEW:
        NEW.append(key)
    ICONS[key] = icon


def _front_cam(lens=35.0, radius=10.0):
    """Straight on, still (as the Screen's): the cloud's flat face toward you."""
    _cam(mode=1, orbit_range=0.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=0.0,
         radius=radius, height=0.0, target_z=0.0, lens=lens, drift=0.0, shake=0.0, punch=0.0, drop_zoom=0.0)


# ==================================================================================== Chaos's
@look('FRACTAL_FLAME', 'Fractal Flame', 'Neb Motion\'s JWildfire fractal flame: 80,000 glowing points thrown 14 times '
      'through three swirling maps settle into its shells of light, amber where they crowd to crimson; every beat '
      'the flame steps to a new shape, the bass bending it further, the kick throwing it out and flashing it, each '
      'point lit by the band of its colour; the camera drifting round it', 'MOD_PARTICLES')
def _fractal_flame(stems):
    lay = add_layer('CHAOS', 'Fractal Flame', surface='DUST', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Mode': 'Flame', 'Points': 80000, 'Iterations': 14, 'Size': 1.8, 'Point Size': 0.0042,
                            'Height': 0.25, 'Depth': 1.0, 'Swing': 1.2, 'Step': 0.0625, 'Steps a Beat': 1.0,
                            'Step Ease': 0.35, 'Bass Bend': 0.04, 'Kick Throw': 0.08, 'Spin': 0.125, 'Light': 0.9,
                            'Rest Light': 0.3, 'Kick Light': 0.9, 'Beat Flash': 0.6, 'Flash Decay': 7.0,
                            'High Band': 40.0})
    _colours(lay, MX_Dust_A='#ffa000', MX_Dust_B='#e0003c', MX_Hot='#ffe7c2')
    _knobs(lay, MX_Dust_Gain=0.3)
    _cam(mode=0, orbit_range=50.0, bars_per_orbit=16.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=0.0,
         radius=9.0, height=0.0, target_z=0.0, lens=40.0, drift=0.05, shake=0.0, punch=0.01, drop_zoom=0.0)


@look('CLIFFORD_DUST', 'Clifford Dust', 'Clifford Pickover\'s strange attractor: 90,000 points thrown 14 times through '
      'x\' = sin(a y) + c cos(a x), y\' = sin(b x) + d cos(b y) settle into loops of light dust; every beat a and b '
      'step round so the loops re-form, the bass bending them, the kick throwing the dust out and flashing it; teal '
      'to blue by the way each point last moved', 'FORCE_HARMONIC')
def _clifford_dust(stems):
    lay = add_layer('CHAOS', 'Clifford Dust', surface='DUST', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Mode': 'Clifford', 'Points': 90000, 'Iterations': 14, 'Size': 2.3, 'Point Size': 0.006,
                            'A': -1.7, 'B': 1.8, 'C': -1.9, 'D': -0.4, 'Morph': 0.3, 'Step': 0.03125,
                            'Steps a Beat': 1.0, 'Step Ease': 0.35, 'Bass Bend': 0.02, 'Kick Throw': 0.08,
                            'Light': 0.9, 'Rest Light': 0.3, 'Kick Light': 0.9, 'Beat Flash': 0.6,
                            'Flash Decay': 7.0, 'High Band': 40.0})
    _colours(lay, MX_Dust_A='#19f0c8', MX_Dust_B='#2f6bff', MX_Hot='#eafffb')
    _knobs(lay, MX_Dust_Gain=1.0)
    _front_cam()


@look('JULIA_DUST', 'Julia Dust', 'A Julia set\'s edge drawn in 90,000 points of dust by inverse iteration (each point '
      'sent back through z = +/- sqrt(z - c) 24 times), its c walking round the edge of the Mandelbrot set\'s heart a '
      'step every beat - lace, rabbits, dendrites, the San Marco basilica - each stretch of the edge lit by its band, '
      'the kick throwing it out; violet to pink', 'OUTLINER_OB_POINTCLOUD')
def _julia_dust(stems):
    lay = add_layer('CHAOS', 'Julia Dust', surface='DUST', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Mode': 'Julia', 'Points': 90000, 'Iterations': 24, 'Size': 3.0, 'Point Size': 0.0065,
                            'Julia Scale': 1.02, 'Julia Angle': 0.25, 'Step': 0.015625, 'Steps a Beat': 1.0,
                            'Step Ease': 0.35, 'Bass Bend': 0.01, 'Kick Throw': 0.08, 'Light': 1.0,
                            'Rest Light': 0.35, 'Kick Light': 0.9, 'Beat Flash': 0.6, 'Flash Decay': 7.0,
                            'High Band': 40.0})
    _colours(lay, MX_Dust_A='#8a5cff', MX_Dust_B='#ff3d9a', MX_Hot='#fff0fb')
    _knobs(lay, MX_Dust_Gain=1.0)
    _front_cam()


# ==================================================================================== Automaton's
@look('LIFE_BAR', 'Life Bar', 'CGMatter\'s Game of Life on a green phosphor grid of 96 x 54 cells: Conway\'s rules run '
      'a generation every 16th from a soup the song seeds every four bars - each column as full as its band of the '
      'spectrum, the lows on the left - so the grid boils with blinkers, blocks and gliders; every kick drops a new '
      'glider in, heading a new way, and flashes the live cells; the dead leave an afterglow that fades over six '
      'generations', 'LIGHTPROBE_VOLUME')
def _life_bar(stems):
    lay = add_layer('AUTOMATON', 'Life Bar', surface='CELLS', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Rule': 'Life', 'Columns': 96, 'Rows': 54, 'Cell': 0.1, 'Gap': 0.16, 'Epoch Bars': 4,
                            'Steps a Beat': 4.0, 'Seed Density': 0.55, 'Seed Floor': 0.12, 'Kick Drops': 1.0,
                            'Light': 0.8, 'Rest Light': 0.45, 'Kick Light': 0.9, 'Beat Flash': 0.5,
                            'Flash Decay': 7.0, 'Afterglow': 6.0, 'Afterglow Light': 0.3, 'Grid Light': 0.035,
                            'High Band': 44.0})
    _colours(lay, MX_Cell_A='#5cff9d', MX_Cell_B='#137a4c', MX_Hot='#effff4')
    _front_cam()


@look('BRAIN_STORM', 'Brain Storm', 'Brian\'s Brain on a grid of 96 x 54 cells: a cell fires when exactly two of its '
      'neighbours fire, dies over the next step and rests - so storms of waves and gliders tear across the grid from '
      'the seed the song plants every two bars (each column as full as its band); every kick sparks new fires; '
      'firing cells cyan, the dying trailing blue behind them', 'FORCE_TURBULENCE')
def _brain_storm(stems):
    lay = add_layer('AUTOMATON', 'Brain Storm', surface='CELLS', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Rule': 'Brain', 'Columns': 96, 'Rows': 54, 'Cell': 0.1, 'Gap': 0.16, 'Epoch Bars': 2,
                            'Steps a Beat': 4.0, 'Seed Density': 0.22, 'Seed Floor': 0.04, 'Kick Drops': 1.0,
                            'Light': 0.8, 'Rest Light': 0.45, 'Kick Light': 1.2, 'Beat Flash': 0.8,
                            'Flash Decay': 7.0, 'Dying': 0.3, 'Afterglow': 2.0, 'Afterglow Light': 0.12,
                            'Grid Light': 0.045, 'High Band': 44.0})
    _colours(lay, MX_Cell_A='#7ffcff', MX_Cell_B='#1f3cff', MX_Hot='#ffffff')
    _front_cam()


@look('RULE_30', 'Rule 30', 'Wolfram\'s Rule 30 printed like a strip printer on 128 x 72 cells: every 16th a new row '
      'at the bottom - each cell from the three above it - and the rows moving up, so its triangles and chaos scroll '
      'up the screen; seeded from the song every eight bars (each column by its band), every kick flipping three '
      'cells of the new row so the pattern forks; amber', 'TEXTURE')
def _rule_30(stems):
    lay = add_layer('AUTOMATON', 'Rule 30', surface='CELLS', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Rule': 'Rule', 'Rule Number': 30, 'Columns': 128, 'Rows': 72, 'Cell': 0.075, 'Gap': 0.14,
                            'Epoch Bars': 8, 'Steps a Beat': 4.0, 'Seed Density': 0.5, 'Seed Floor': 0.08,
                            'Kick Drops': 1.0, 'Light': 0.8, 'Rest Light': 0.45, 'Kick Light': 0.9,
                            'Beat Flash': 0.5, 'Flash Decay': 7.0, 'Afterglow': 1.0, 'Afterglow Light': 0.0,
                            'Grid Light': 0.03, 'High Band': 44.0})
    _colours(lay, MX_Cell_A='#ffb347', MX_Cell_B='#7a3a10', MX_Hot='#fff4e2')
    _front_cam()


# ==================================================================================== the Screen's time slip
@look('SLIPPED_TRACES', 'Slipped Traces', 'Circuit Traces in time slip: the board cut into blocks and on every beat a '
      'few dealt a beat or two late - their pulses of light a cell or two behind the rest, their kicks\' flashes and '
      'their chips\' lights out of step - cut sharp at the blocks\' edges and tinted pink, the whole board still '
      'flashing on the kick as it lands', 'NODE_COMPOSITING')
def _slipped_traces(stems):
    lay = _screen('SLIPPED_TRACES', 'Slipped Traces', 'TRACESLIP', dict(MX_Hot='#f2ffff', MX_Slip='#ff3d8b'),
                  inputs={'Columns': 97, 'Rows': 57, 'History': 2.0, 'History By': 'Blocks', 'Slip Steps': 2,
                          'Blocks': 12, 'Slip Share': 0.4, 'Re-roll': 1.0})
    _knobs(lay, MX_Slip_Tint=0.35, MX_Slip_Flash=0.5)


@look('ECHO_HEX', 'Echo Hex', 'Hex HUD in time slip by rings: the middle of the honeycomb now and each ring of it '
      'going out a whole beat further back, so every beat\'s ring of light, its scan line and its readouts echo '
      'outward a step at a time, the outer rings tinted violet; the whole screen still flashing on the kick',
      'SEQ_CHROMA_SCOPE')
def _echo_hex(stems):
    lay = _screen('ECHO_HEX', 'Echo Hex', 'HEXSLIP', dict(MX_Hot='#f0fcff', MX_Slip='#7a5cff'),
                  inputs={'Columns': 129, 'Rows': 73, 'History': 3.0, 'History By': 'Radial', 'Slip Steps': 3,
                          'Now At': 1.0, 'History Span': 0.8})
    _knobs(lay, MX_Slip_Tint=0.3, MX_Slip_Flash=0.5)


@look('SPIRAL_RADAR', 'Spiral Radar', 'Radar Sweep in time slip: each point of the scope reading the song further back '
      'the further out it is - two beats at the rim - so the sweep curls into a spiral arm behind its centre, the '
      'pings bend into it and the targets light along it; the scope still flashing on the kick', 'LIGHT_AREA')
def _spiral_radar(stems):
    lay = _screen('SPIRAL_RADAR', 'Spiral Radar', 'RADARSLIP', dict(MX_Hot='#f4ffe8', MX_Slip='#c8ff3a'),
                  inputs={'Columns': 129, 'Rows': 73, 'History': 2.0, 'History By': 'Radial', 'Slip Steps': 0,
                          'Now At': 1.0, 'History Span': 0.64})
    _knobs(lay, MX_Slip_Tint=0.0, MX_Slip_Flash=0.5)


# ==================================================================================== the Screen's new pictures
@look('TWISTER', 'Twister', 'The demo scene\'s twister: five square bars standing across the screen, each turning a '
      'quarter on every beat while a wave of twist - as big as the bass - climbs it, only the faces toward you drawn '
      'and lit by how square they face you, their edges bright lines; rows of data scrolling up the faces, as many lit '
      'as each bar\'s band is loud (the lows on the left); the kick swells the bars and flashes their edges; cyan and '
      'blue', 'MOD_SCREW')
def _twister(stems):
    _screen('TWISTER', 'Twister', 'TWISTER', dict(MX_Hot='#f2feff'))


@look('VECTOR_MONITOR', 'Vector Monitor', 'A vector display\'s beam drawing a wireframe cube round an octahedron '
      'turning the other way, a quarter turn on every beat and rocking with the bars, the near edges brighter and the '
      'corners where the beam dwells brightest; below it a ground grid in perspective flowing toward you a line every '
      'beat, as bright as the bass; the kick punches the solids out, the hats jitter the beam, the snare jumps the '
      'picture sideways', 'MESH_CUBE')
def _vector_monitor(stems):
    _screen('VECTOR_MONITOR', 'Vector Monitor', 'VECTORMON', dict(MX_Hot='#ffffff'))


@look('ARROW_FIELD', 'Arrow Field', 'CGMatter\'s arrows aiming at wandering dots: a field of needles, one in every '
      'cell, each pointing where the drums pull it - the kick, the snare, the hats and the bass wander the screen as '
      'four charges, each ringed and pulling as hard as its drum is loud - a needle longer and brighter the harder it '
      'is pulled and in the colour of the drum pulling it hardest; the whole field flashing on the kick',
      'ORIENTATION_CURSOR')
def _arrow_field(stems):
    _screen('ARROW_FIELD', 'Arrow Field', 'ARROWS', dict(MX_Hot='#ffffff'))


# (each Look: its icon, its camera band and front - in the panel the patches first, then the time-slipped three)
for _k, _icon, _band, _front in (('FRACTAL_FLAME', 'MOD_PARTICLES', (-25, 25), None),
                                 ('CLIFFORD_DUST', 'FORCE_HARMONIC', (-3, 3), 8),
                                 ('JULIA_DUST', 'OUTLINER_OB_POINTCLOUD', (-3, 3), 8),
                                 ('LIFE_BAR', 'LIGHTPROBE_VOLUME', (-3, 3), 8),
                                 ('BRAIN_STORM', 'FORCE_TURBULENCE', (-3, 3), 8),
                                 ('RULE_30', 'TEXTURE', (-3, 3), 8),
                                 ('TWISTER', 'MOD_SCREW', (-3, 3), 8),
                                 ('VECTOR_MONITOR', 'MESH_CUBE', (-3, 3), 8),
                                 ('ARROW_FIELD', 'ORIENTATION_CURSOR', (-3, 3), 8),
                                 ('SLIPPED_TRACES', 'NODE_COMPOSITING', (-3, 3), 8),
                                 ('ECHO_HEX', 'SEQ_CHROMA_SCOPE', (-3, 3), 8),
                                 ('SPIRAL_RADAR', 'LIGHT_AREA', (-3, 3), 8)):
    _mark(_k, _icon)
    CAM_BAND[_k] = _band
    if _front is not None:
        CAM_FRONT[_k] = _front
