"""v52 Looks: Modular 3, round 24 ("can u do another batch of new audio reactive presets?"; the Modular 2 page not
marked yet, so nothing here builds on its patches). Six more pictures on the Screen (surfaces_v52) - screens of
instruments and data - and three patches of the Cloner's v52 shape, the Line (groups_v50). Nothing modelled.

  RADAR_SWEEP     A radar's round screen: the sweep going round once a bar with its afterglow, targets drawn again as
                  it passes them, swelling on the kick, a ping going out on every beat
  LISSAJOUS_SCOPE A vector scope's green trace: a Lissajous figure changing shape on every bar, its phase drifting with
                  the beats and the bass, as big as the song is loud
  CIRCUIT_TRACES  A dark board of traces in one maze, pulses of light running along them a cell on every beat, as many
                  as the band under them is loud; chips, vias, copper pours
  HEX_HUD         A honeycomb of data cells: a ring going out on every beat, a scan line up the screen once a bar,
                  flickers on the hats, readouts changing on the beat, alerts on the snare
  DATA_WALL       A control room's wall of panels - bars, gauges, numbers, scopes, dots - all reading the song
  WARP_GRID       A grid of light like spacetime fabric pulled into a well by every kick, pushed out by the snare
  PULSAR_RIDGES   The Unknown Pleasures cover, live: rows of white ridge lines, the front one the spectrum now (the lows
                  in the middle), each one behind it a sixteenth later, so the song comes at you through them and
                  lands on the front line on the beat, the whole field lit by the song now (v53), each hiding the
                  ones behind it
  LINE_TUNNEL     Flying through a tunnel of rings of light, each ring the spectrum round it pulled in from the wall,
                  the song coming at you down the tunnel, the dark behind each ring hiding the ones beyond
  SONAR_RINGS     Concentric rings of light, each the spectrum round it pushed out, a ping racing out from the middle
                  to the edge on every beat (v53: the rings 0.024 beats apart in time, not a sixteenth)
"""
from . import groups_v50, surfaces_v52  # noqa: F401  (the Cloner v3 and the v52 surfaces)
from .looks_v51 import _tunnel_cam
from .layers import CAM_BAND, CAM_FRONT, ICONS, LOOK_GROUPS, _cam, add_layer, look
from .looks_v33 import _colours, _knobs  # noqa: F401
from .looks_v50 import _screen

NEW = []        # the v52 Modular Looks, in panel order (after v51's)
SECTION = 'Modular'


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


# ==================================================================================== the Screen's
@look('RADAR_SWEEP', 'Radar Sweep', 'A radar\'s round screen in green phosphor: range rings, bearing lines, ticks and '
      'the bearings round the rim; the sweep going round once a bar with its afterglow fading behind it, the targets '
      'drawn again each time it passes them - as many as the song is loud - drawn out along the arc like radar '
      'returns and swelling on the kick, clutter speckling where the band under it is loud, a ping going out from '
      'the middle on every beat', 'LIGHT_AREA')
def _radar_sweep(stems):
    _screen('RADAR_SWEEP', 'Radar Sweep', 'RADARSWEEP', dict(MX_Hot='#f4ffe8'))


@look('LISSAJOUS_SCOPE', 'Lissajous Scope', 'A vector scope\'s green trace on its graticule: a Lissajous figure - '
      '1:2, 2:3, 3:4, 3:5 ... - changing shape on every bar, the last one fading behind it, its phase drifting with '
      'the beats and swung by the bass so the figure turns and folds, as big as the song is loud and punched out by '
      'every kick, the line as fine all along and bright where it crosses itself', 'IPO_SINE')
def _lissajous_scope(stems):
    _screen('LISSAJOUS_SCOPE', 'Lissajous Scope', 'LISSAJOUS', dict(MX_Hot='#eafff4'))


@look('CIRCUIT_TRACES', 'Circuit Traces', 'A dark circuit board seen straight on: traces in one maze - straight runs '
      'with their corners cut at 45 degrees - vias where they end, copper pours, chips with their pins; pulses of '
      'light running along every trace from cell to cell, a cell on every beat, as many as the band under them is '
      'loud, the traces flashing on the kick and the chips\' lights on the snare, teal to cyan', 'NODE_COMPOSITING')
def _circuit_traces(stems):
    _screen('CIRCUIT_TRACES', 'Circuit Traces', 'TRACES', dict(MX_Hot='#f2ffff'))


@look('HEX_HUD', 'Hex HUD', 'A honeycomb of data cells: whole cells lit by a ring going out from the middle on every '
      'beat (brighter on the kick), by the scan line climbing the screen once a bar with a fading trail, flickering on '
      'the hats; some reading two digits that change on every beat; a few flashing orange on the snare; the edges '
      'lifted by the band under them, blue to cyan', 'SEQ_CHROMA_SCOPE')
def _hex_hud(stems):
    _screen('HEX_HUD', 'Hex HUD', 'HEXHUD', dict(MX_Hot='#f0fcff'))


@look('DATA_WALL', 'Data Wall', 'A control room\'s wall of 24 panels, each with its frame, corner brackets and a '
      'label, dealt one of five readouts every eight bars: the spectrum under it in segmented bars, a round gauge of '
      'the energy, the bass or the kick with its needle and its number, rows of numbers changing on every half beat, '
      'a scope trace swung by the bass and the hats, a field of dots blinking with the hats; the frames brighter on '
      'the kick, a panel or two flashing red on the snare', 'MOD_MULTIRES')
def _data_wall(stems):
    _screen('DATA_WALL', 'Data Wall', 'DATAWALL', dict(MX_Hot='#ffffff'))


@look('WARP_GRID', 'Warp Grid', 'A fine grid of light like spacetime fabric: every kick pulls it into a well - the '
      'well jumping to a new place each bar - with a ring rippling out of it; each snare pushes it out where it '
      'lands, the bass\'s well circling slowly; the lines as fine everywhere on screen, brightest and turning from '
      'blue to magenta where they are warped, lifted by the band under them', 'MOD_LATTICE')
def _warp_grid(stems):
    _screen('WARP_GRID', 'Warp Grid', 'WARPGRID', dict(MX_Hot='#fff0fc'))


# ==================================================================================== the Cloner's Line (v52)
@look('PULSAR_RIDGES', 'Pulsar Ridges', 'The Unknown Pleasures cover, live: 44 white ridge lines one behind the '
      'other on black, the front one the spectrum now - the lows in the middle of the line, the highs flat at its ends '
      '- and each one behind it the same a sixteenth later, so nearly three bars of the song to come lie in the '
      'ridges and come at you, every kick\'s peak landing on the front line on the beat; the whole field lit by the '
      'song now - '
      'flashing on every beat and kick, the front lines the brightest - each line filled black beneath so it hides the '
      'ones behind', 'IPO_ELASTIC')
def _pulsar_ridges(stems):
    lay = add_layer('CLONER', 'Pulsar Ridges', surface='CLONE', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Arrangement': 'Grid', 'Shape': 'Line', 'Count': 120, 'Count 2': 44, 'Spacing': 0.09,
                            'Thickness': 0.011, 'Line Fill': 1.0, 'Band By': 'Middle Out', 'Delay By': 'Depth',
                            'Base': 0.015, 'Spectrum': 1.0, 'Curve': 2.4, 'Taper': 1.0, 'High Band': 40.0,
                            # (v53, round 25 - "this one doesnt seem to be synced to anything": the ridges come at
                            # you (Delay -2.78, a sixteenth a row later), lit by the song now, brighter in front)
                            'Delay': -2.78, 'Light Now': 1.0, 'Light Fade': 0.4, 'Light': 0.6, 'Rest Light': 0.22,
                            'Kick Light': 1.6, 'Beat Flash': 0.8, 'Flash Decay': 9.0})
    _colours(lay, MX_Clone_A='#f4f6ff', MX_Clone_B='#dfe6ff', MX_Hot='#ffffff', MX_Clone_Body='#000000',
             MX_Clone_Face='#000000')
    _knobs(lay, MX_Clone_Glow=1.1)
    _cam(mode=0, orbit_range=0.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=0.0,
         radius=5.8, height=5.2, target_z=0.0, lens=50.0, drift=0.0, shake=0.0, punch=0.0, drop_zoom=0.0)


@look('LINE_TUNNEL', 'Line Tunnel', 'Flying down a tunnel of 48 rings of light, each ring the spectrum round it - the '
      'lows at the bottom, the highs overhead, the same on both sides - pulled in from the wall by its band, snapping '
      'to it on every 16th; the song comes at you down the tunnel, so every sixteenth is a ring rushing at you and '
      'every beat lands as it reaches you; each ring filled black behind so the nearer hide the farther, cyan at the '
      'bottom to violet overhead', 'MESH_TORUS')
def _line_tunnel(stems):
    lay = add_layer('CLONER', 'Line Tunnel', surface='CLONE', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Arrangement': 'Tube', 'Shape': 'Line', 'Count': 48, 'Count 2': 96, 'Spacing': 0.45,
                            'Inner Radius': 3.0, 'Thickness': 0.035, 'Line Fill': 1.0, 'Height': 0.0, 'Fly': 0.25,
                            'Band By': 'Around', 'Base': 0.05, 'Spectrum': 1.3, 'Delay': -0.2, 'Light': 0.8,
                            'Rest Light': 0.18, 'Kick Light': 0.6, 'Beat Flash': 0.55, 'High Band': 44.0})
    _colours(lay, MX_Clone_A='#00e5ff', MX_Clone_B='#7a5cff', MX_Hot='#f2fbff', MX_Clone_Body='#000000')
    _knobs(lay, MX_Clone_Glow=1.3)
    _tunnel_cam()


@look('SONAR_RINGS', 'Sonar Rings', 'Sixteen concentric rings of light facing you, each the spectrum round it - '
      'the lows at the bottom, mirrored - pushed out from its circle by its band; on every beat a ping races out '
      'from the middle to the edge in a third of a beat, fading as it goes, and every kick throws the rings out '
      'with it, the hats a fine ripple; amber in the middle to pink at the edge', 'PROP_CON')
def _sonar_rings(stems):
    lay = add_layer('CLONER', 'Sonar Rings', surface='CLONE', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Arrangement': 'Rings', 'Shape': 'Line', 'Count': 16, 'Count 2': 160, 'Ring Growth': 0,
                            'Spacing': 0.3, 'Inner Radius': 0.8, 'Thickness': 0.026, 'Height': 0.0,
                            'Band By': 'Around', 'Delay By': 'Distance', 'Base': 0.0, 'Spectrum': 0.62,
                            'High Band': 44.0,
                            # (v53, round 25 - "this one doesnt seem to be synced to anything": the rings 0.024 beats
                            # apart - a ping crosses them in a third of a beat - fading out, and the kick racing out)
                            'Delay': 0.08, 'Light Fade': 0.5, 'Light': 0.7, 'Rest Light': 0.1, 'Kick Light': 1.2,
                            'Beat Flash': 1.6, 'Flash Decay': 9.0, 'Ripple': 0.2})
    _colours(lay, MX_Clone_A='#ffb000', MX_Clone_B='#ff2d6f', MX_Hot='#fff6ea', MX_Clone_Body='#000000')
    _knobs(lay, MX_Clone_Glow=1.4)
    _cam(mode=0, orbit_range=16.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=0.0,
         radius=11.0, height=0.8, target_z=0.0, lens=40.0, drift=0.06, shake=0.0, punch=0.01, drop_zoom=0.0)


# (each Look: its icon, its camera band and front)
for _k, _icon, _band, _front in (('RADAR_SWEEP', 'LIGHT_AREA', (-3, 3), 8),
                                 ('LISSAJOUS_SCOPE', 'IPO_SINE', (-3, 3), 8),
                                 ('CIRCUIT_TRACES', 'NODE_COMPOSITING', (-3, 3), 8),
                                 ('HEX_HUD', 'SEQ_CHROMA_SCOPE', (-3, 3), 8),
                                 ('DATA_WALL', 'MOD_MULTIRES', (-3, 3), 8),
                                 ('WARP_GRID', 'MOD_LATTICE', (-3, 3), 8),
                                 ('PULSAR_RIDGES', 'IPO_ELASTIC', (-3, 3), 6),
                                 ('LINE_TUNNEL', 'MESH_TORUS', (-5, 5), None),
                                 ('SONAR_RINGS', 'PROP_CON', (-20, 20), None)):
    _mark(_k, _icon)
    CAM_BAND[_k] = _band
    if _front is not None:
        CAM_FRONT[_k] = _front
