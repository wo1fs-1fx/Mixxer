"""v53 Looks: Modular 4, round 25 ("hey great work can u do another batch like the last"; the Modular 3 page marked:
ten Keep, Pulsar Ridges and Sonar Rings Change - "this one doesnt seem to be synced to anything", both re-timed in
looks_v52). Six more pictures on the Screen (surfaces_v53) - signals and data, two of them reading the song's recent
past through the Screen's v53 History - and three patches of the Cloner's v53 wire mesh (Line Along, the grid's Fly,
Light Fade, Light Now: groups_v50). Nothing modelled.

  SIGNAL_WATERFALL  A radio's waterfall display: the spectrum scrolling down the screen as it plays, each kick a line
                    across it, the spectrum now traced on top, the beats ruled across, pumping with the kick
  STRIP_CHART       A chart recorder: five pens - the kick, the snare, the hats, the bass, the vocals - drawing on
                    grid paper scrolling to the left, the beats ruled down it, the print head flaring on the kick
  COLLIDER          A particle detector's event display: on every beat a collision in the middle throwing out curling
                    tracks (as many as the song is loud, a burst on the kick), hits lighting the detector's layers
  CONSTELLATION     A digital radio's constellation diagram: a symbol on every 16th landing on its point of the grid,
                    the cloud breathing with the kick, turning a step each bar
  TERMINAL          A console typing out a line every half beat, scrolling up as each starts, the phosphor flaring on
                    the beat, the typing line in reverse video on the kick, a progress bar filling once a bar
  EYE_DIAGRAM       An oscilloscope's eye pattern: a four-level signal's traces laid over each other, a new one every
                    16th, the eyes opening and flaring on the kick
  WIRE_TERRAIN      A wireframe landscape of the spectrum flying at you, a row a beat - each row the song's moment it
                    lands on the front - the lows a ridge down the middle, lit by the song now, fading into the dark
  WIRE_TUNNEL       Flying down a wireframe tunnel - rings and the lines along it - a ring a beat, each ring the
                    spectrum round it pulled in, landing on the beat as it reaches you
  POLAR_WEB         A web of rings and spokes facing you, the spectrum round it pushing it out, a ping out on every
                    beat; the web clicking round a notch on every beat, the turn rippling out so the spokes bend
"""
from . import groups_v50, surfaces_v53  # noqa: F401  (the Cloner v4, the Screen v2; the v53 surfaces)
from .layers import CAM_BAND, CAM_FRONT, ICONS, LOOK_GROUPS, _cam, add_layer, look
from .looks_v33 import _colours, _knobs  # noqa: F401
from .looks_v50 import _screen

NEW = []        # the v53 Modular Looks, in panel order (after v52's)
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
# (the Looks' camera sees the screen's middle 10.29 x 5.79 m - 64 % each way, its places 0.179 to 0.821 - so the two
# history pictures put now and their span of the past where their boxes are, in the layout surfaces_v53 draws them in)
WF_NOW, WF_SPAN, WF_FROM, WF_TO = 0.6571, 0.45, 0.2067, 0.7933
SC_NOW, SC_SPAN = 0.713, 0.5184


@look('SIGNAL_WATERFALL', 'Signal Waterfall', 'A radio\'s waterfall display: the spectrum - the lows on the left - '
      'scrolling down the screen as it plays, twelve beats of it, each moment a row in a cold ramp from black '
      'through blue and cyan to white where its band is loud; above it the spectrum now as a filled trace; the beats '
      'ruled across the waterfall, the bars numbered beside it; each kick leaves a line right across it, and the whole '
      'display pumps with the kick, the newest rows flashing', 'SEQ_HISTOGRAM')
def _signal_waterfall(stems):
    _screen('SIGNAL_WATERFALL', 'Signal Waterfall', 'WATERFALL', dict(MX_Hot='#f2fcff'),
            inputs={'Columns': 160, 'Rows': 128, 'History': 12.0, 'History By': 'Down', 'Now At': WF_NOW,
                    'History Span': WF_SPAN, 'Band From': WF_FROM, 'Band To': WF_TO, 'Low Band': 1.0,
                    'High Band': 60.0, 'Curve': 3.0})


@look('STRIP_CHART', 'Strip Chart', 'A chart recorder: five pens - the kick, the snare, the hats, the bass and the '
      'vocals, each in its lane with its name - drawing on green grid paper that scrolls away to the left, four bars '
      'of the song on it, the beats ruled down it and the bars numbered along the top; each pen\'s dot at its level '
      'now and the level in two digits beside it; on every kick the print head flares, the ink brightens and the '
      'kick\'s lane flashes', 'GRAPH')
def _strip_chart(stems):
    _screen('STRIP_CHART', 'Strip Chart', 'STRIPCHART', dict(MX_Hot='#f4fff9'),
            inputs={'Columns': 256, 'Rows': 2, 'History': 16.0, 'History By': 'Across', 'Now At': SC_NOW,
                    'History Span': SC_SPAN})


@look('COLLIDER', 'Collider', 'A particle detector\'s event display: the beam pipe, the tracker\'s six layers, the '
      'calorimeter\'s ring of cells and the muon chambers; on every beat a collision in the middle throws out two jets '
      'of tracks back to back, each curling in the field as it grows out, a burst of them on the kick, hits where they '
      'cross the layers, the calorimeter\'s towers rising where the jets land and the middle flashing', 'FORCE_CHARGE')
def _collider(stems):
    _screen('COLLIDER', 'Collider', 'COLLIDER', dict(MX_Hot='#f6ffff'))


@look('CONSTELLATION', 'Constellation', 'A digital radio\'s constellation diagram: sixteen points on a grid with their '
      'decision lines; a symbol on every 16th slides to its point trailing a line from the last, the last ten '
      'fading behind it and the clusters speckled with the symbols round each point, scattered wider by the hats and '
      'breathing out with the kick; the whole grid turns a step each bar; the error and the signal to noise read out '
      'beside it', 'STICKY_UVS_DISABLE')
def _constellation(stems):
    _screen('CONSTELLATION', 'Constellation', 'CONSTELL', dict(MX_Hot='#f2ffff'))


@look('TERMINAL', 'Terminal', 'A console in amber: lines typed out two a beat - words, hex dumps, settings and '
      'headers in a 3 x 5 font - the screen scrolling up as each starts, a block cursor blinking on the beat; along '
      'the top the bar\'s number and a progress bar filling once a bar with its percentage; the phosphor flaring on '
      'every beat, the typing line in reverse video on the kick and red on the snare', 'CONSOLE')
def _terminal(stems):
    _screen('TERMINAL', 'Terminal', 'TERMINAL', dict(MX_Hot='#fff4de'))


@look('EYE_DIAGRAM', 'Eye Diagram', 'An oscilloscope\'s eye pattern: a four-level signal\'s last ten symbols laid '
      'over each other on the graticule, a new trace every 16th, so the three eyes between the levels open on every '
      'kick and blur with the hats; the crowded rails glowing brightest, blue to cyan to white, every trace flaring on '
      'the beat and the kick; the eye\'s height and width read out', 'IPO_BOUNCE')
def _eye_diagram(stems):
    _screen('EYE_DIAGRAM', 'Eye Diagram', 'EYEDIAGRAM', dict(MX_Hot='#f4fbff'))


# ==================================================================================== the Cloner's wire mesh (v53)
@look('WIRE_TERRAIN', 'Wire Terrain', 'A wireframe landscape of the spectrum flying at you: 64 lines across and 40 '
      'deep, a row coming at you every beat, each row the song at the moment it reaches the front - so the music to '
      'come lies ahead of you as hills and every kick\'s ridge lands on the front row on the beat - the lows a ridge '
      'down the middle, the highs out to the sides; lit by the song now, flashing on the beat, the far rows lost in '
      'the dark, the lines behind each hill hidden by it, cyan to blue', 'MOD_WIREFRAME')
def _wire_terrain(stems):
    lay = add_layer('CLONER', 'Wire Terrain', surface='CLONE', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Arrangement': 'Grid', 'Shape': 'Line', 'Line Along': 'Both', 'Count': 64, 'Count 2': 40,
                            'Spacing': 0.25, 'Thickness': 0.016, 'Line Fill': 1.0, 'Fly': 1.0,
                            'Band By': 'Middle Out', 'Delay By': 'Depth', 'Delay': -4.0, 'Base': 0.02,
                            # (each row the beat it lands on - a sixteenth of a beat (0.0625) after it, clear of the
                            # beat's edge, where its flash and its 16th note would flicker from side to side)
                            'Delay Offset': -0.0625, 'Spectrum': 1.8, 'Curve': 3.0, 'High Band': 44.0, 'Snap': 0.0,
                            'Light Now': 0.8, 'Light Fade': 0.55, 'Light': 0.7, 'Rest Light': 0.2,
                            'Kick Light': 1.2, 'Beat Flash': 0.7, 'Flash Decay': 8.0})
    _colours(lay, MX_Clone_A='#28e4ff', MX_Clone_B='#3a5bff', MX_Hot='#eefcff', MX_Clone_Body='#000000',
             MX_Clone_Face='#000000')
    _knobs(lay, MX_Clone_Glow=1.2)
    _cam(mode=0, orbit_range=0.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=0.0,
         radius=7.5, height=2.2, target_z=0.0, lens=32.0, drift=0.0, shake=0.0, punch=0.012, drop_zoom=0.0)


@look('WIRE_TUNNEL', 'Wire Tunnel', 'Flying down a wireframe tunnel of 40 rings and the 24 lines along it, a ring '
      'coming at you every beat, each ring the spectrum round it - the lows at the bottom, the highs overhead - pulled '
      'in from the wall and the lines along it bending with them; each ring the song at the moment it reaches you, so '
      'every kick lands as a ring passes you; lit by the song now, each ring a little further round than the last so '
      'the lines wind down the tunnel, green to blue', 'MOD_SCREW')
def _wire_tunnel(stems):
    lay = add_layer('CLONER', 'Wire Tunnel', surface='CLONE', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Arrangement': 'Tube', 'Shape': 'Line', 'Line Along': 'Both', 'Count': 40, 'Count 2': 24,
                            'Spacing': 0.6, 'Inner Radius': 3.0, 'Thickness': 0.03, 'Height': 0.0, 'Fly': 1.0,
                            'Twist': 0.06, 'Band By': 'Around', 'Delay': -1.6667, 'Delay Offset': -0.0625,
                            'Base': 0.05, 'Spectrum': 1.4,
                            'High Band': 44.0, 'Light Now': 0.6, 'Light Fade': 0.3, 'Light': 0.8, 'Rest Light': 0.18,
                            'Kick Light': 1.0, 'Beat Flash': 0.8, 'Flash Decay': 8.0})
    _colours(lay, MX_Clone_A='#3dffb4', MX_Clone_B='#2a8dff', MX_Hot='#f0fff8', MX_Clone_Body='#000000')
    _knobs(lay, MX_Clone_Glow=1.3)
    _cam(mode=3, orbit_range=0.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=0.0,
         radius=10.0, height=0.0, target_z=0.0, lens=24.0, drift=0.0, shake=0.02, punch=0.0, drop_zoom=0.0)


@look('POLAR_WEB', 'Polar Web', 'A web of 12 rings and 36 spokes of light facing you, the spectrum round it - the '
      'lows at the bottom, mirrored - pushing it out; a ping racing out from the middle on every beat, the kick '
      'throwing the web out with it; on every beat the web clicks round a notch, the turn rippling out from the '
      'middle so the spokes bend and straighten again; teal to white', 'PROP_PROJECTED')
def _polar_web(stems):
    lay = add_layer('CLONER', 'Polar Web', surface='CLONE', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Arrangement': 'Rings', 'Shape': 'Line', 'Line Along': 'Both', 'Count': 12,
                            'Count 2': 36, 'Ring Growth': 0, 'Spacing': 0.3, 'Inner Radius': 0.6,
                            'Thickness': 0.022, 'Height': 0.0, 'Band By': 'Around', 'Delay By': 'Distance',
                            'Delay': 0.07, 'Base': 0.0, 'Spectrum': 0.5, 'High Band': 44.0, 'Ripple': 0.18,
                            'Turn': 0.0873, 'Turns a Beat': 1.0, 'Turn Ease': 0.3, 'Turn Snap': 1.0,
                            'Light Fade': 0.45, 'Light': 0.7, 'Rest Light': 0.12, 'Kick Light': 1.1,
                            'Beat Flash': 1.4, 'Flash Decay': 9.0})
    _colours(lay, MX_Clone_A='#14e0c4', MX_Clone_B='#e9fffb', MX_Hot='#ffffff', MX_Clone_Body='#000000')
    _knobs(lay, MX_Clone_Glow=1.3)
    _cam(mode=0, orbit_range=14.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=0.0,
         radius=12.0, height=0.6, target_z=0.0, lens=40.0, drift=0.05, shake=0.0, punch=0.01, drop_zoom=0.0)


# (each Look: its icon, its camera band and front)
for _k, _icon, _band, _front in (('SIGNAL_WATERFALL', 'SEQ_HISTOGRAM', (-3, 3), 8),
                                 ('STRIP_CHART', 'GRAPH', (-3, 3), 8),
                                 ('COLLIDER', 'FORCE_CHARGE', (-3, 3), 8),
                                 ('CONSTELLATION', 'STICKY_UVS_DISABLE', (-3, 3), 8),
                                 ('TERMINAL', 'CONSOLE', (-3, 3), 8),
                                 ('EYE_DIAGRAM', 'IPO_BOUNCE', (-3, 3), 8),
                                 ('WIRE_TERRAIN', 'MOD_WIREFRAME', (-3, 3), 6),
                                 ('WIRE_TUNNEL', 'MOD_SCREW', (-5, 5), None),
                                 ('POLAR_WEB', 'PROP_PROJECTED', (-20, 20), None)):
    _mark(_k, _icon)
    CAM_BAND[_k] = _band
    if _front is not None:
        CAM_FRONT[_k] = _front
