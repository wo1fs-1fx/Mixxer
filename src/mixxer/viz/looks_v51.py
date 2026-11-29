"""v51 Looks: Modular 2, round 23 ("hey great work can u do another round"; the Modular 1 page kept everything but
Tile Turn). Four more patches of the Cloner, each with one of its v51 options - the Tube, Band By and Delay By, the
Orbit, a frame's Sides - and four more pictures on the Screen (surfaces_v51). Nothing modelled.

  SPECTRUM_TUBE    A tube lined with columns, each ring of them the spectrum round it (the lows at the bottom), the
                   song coming at you down the tube so every beat lands as it reaches you
  SPECTROGRAM      A spectrogram as a field of thin columns: the spectrum across the front row (the lows on the left),
                   each row behind it a sixteenth further back - two bars of the song flowing away from you
  WAVE_DOTS        A field of dots seen from above, each going round its own little circle a beat behind the one inside
                   it, so ripples roll out of the middle; wider and bigger as their band plays, the kick a ring of light
  HEX_TWIST        A tunnel of hexagon frames turning a sixth on the beat as it reaches them - each turn clicking onto
                   itself - the tunnel coiling round as the frames orbit, a beat behind each other
  POLAR_TUNNEL     The demo-scene tunnel: a grid of light flying at you, jumping on the beat, its cells lit like data
  METABALL_LINES   Blobs of light as big as their drums, merging, drawn as the contour lines of their field
  KALEIDO_FRACTAL  A kaleidoscope folded into a Kali-set fractal: a lace of filaments re-forming on every beat
  MATRIX_RAIN      Columns of glyphs raining a cell at a time on the 16ths, each as long as its band
"""
import math

from . import groups_v50, surfaces_v51  # noqa: F401  (the Cloner v2 and the v51 surfaces)
from .layers import CAM_BAND, CAM_FRONT, ICONS, LOOK_GROUPS, _cam, add_layer, look
from .looks_v33 import _colours, _knobs  # noqa: F401
from .looks_v50 import _screen

NEW = []        # the v51 Modular Looks, in panel order (after v50's)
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


def _tunnel_cam(shake=0.02):
    _cam(mode=3, orbit_range=0.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=0.0,
         radius=10.0, height=0.0, target_z=0.0, lens=24.0, drift=0.0, shake=shake, punch=0.0, drop_zoom=0.0)


# ==================================================================================== the Cloner's
@look('SPECTRUM_TUBE', 'Spectrum Tube', 'Inside a tube lined with 1,760 square columns standing in from its wall: '
      'each ring of forty is the spectrum round it - the lows at the bottom, the highs over your head, the same on '
      'both sides - every column as tall as its band, snapping to it on every 16th; the song comes at you down the '
      'tube a beat every five metres, so each sixteenth\'s spectrum is a ring rushing at you and every beat lands as '
      'it reaches you, a ring of light with it; the rings drifting toward you, lit crimson at the bottom to violet '
      'overhead',
      'MESH_CYLINDER')
def _spectrum_tube(stems):
    lay = add_layer('CLONER', 'Spectrum Tube', surface='CLONE', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Arrangement': 'Tube', 'Shape': 'Column', 'Count': 44, 'Count 2': 40, 'Spacing': 0.5,
                            'Inner Radius': 3.0, 'Size': 0.34, 'Height': 0.0, 'Fly': 0.25, 'Band By': 'Around',
                            'Base': 0.06, 'Spectrum': 1.6, 'Delay': -0.2, 'Light': 0.8, 'Rest Light': 0.03,
                            'Kick Light': 0.6, 'Beat Flash': 0.55, 'High Band': 44.0})
    _colours(lay, MX_Clone_A='#ff2050', MX_Clone_B='#6a3dff', MX_Hot='#fff0f6', MX_Clone_Body='#0a0a0e',
             MX_Clone_Face='#0a0a0e')
    _knobs(lay, MX_Clone_Tops=0.55, MX_Clone_Edges=0.45, MX_Roughness=0.6, MX_Clone_Coat=0.0)
    _tunnel_cam()


@look('SPECTROGRAM', 'Spectrogram', 'A spectrogram built of 2,560 thin columns: the front row is the spectrum now - '
      'the lows on the left, the highs on the right - each column as tall as its band, and each row behind it the '
      'same a sixteenth earlier, so two bars of the song lie in the field and flow away from you as it plays: every '
      'kick a ridge travelling back, the hats a fine comb along the right; lit green on the left to blue on the right',
      'GRAPH')
def _spectrogram(stems):
    lay = add_layer('CLONER', 'Spectrogram', surface='CLONE', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Arrangement': 'Grid', 'Shape': 'Column', 'Count': 64, 'Count 2': 40, 'Spacing': 0.2,
                            'Size': 0.17, 'Band By': 'Across', 'Delay By': 'Depth', 'Base': 0.02, 'Spectrum': 1.4,
                            'Delay': 1.0, 'Light': 1.0, 'Rest Light': 0.03, 'Kick Light': 0.3, 'Beat Flash': 0.25,
                            'High Band': 56.0})
    _colours(lay, MX_Clone_A='#2bff88', MX_Clone_B='#2b8bff', MX_Hot='#f0fff6', MX_Clone_Body='#08090c',
             MX_Clone_Face='#08090c')
    _knobs(lay, MX_Clone_Tops=0.9, MX_Clone_Edges=0.35, MX_Roughness=0.6, MX_Clone_Coat=0.1)
    _cam(mode=0, orbit_range=18.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=25.0, orbit_kick=0.0,
         radius=11.0, height=6.2, target_z=0.0, lens=36.0, drift=0.08, shake=0.0, punch=0.01, drop_zoom=0.0)


@look('WAVE_DOTS', 'Wave Dots', 'A field of 1,936 dots of light seen from above, each going round its own little '
      'circle half a turn a beat - and each a little later than the one inside it, so ripples roll out from the '
      'middle across the field as the dots bunch and spread; every dot wider round and bigger as its band plays (the '
      'lows in the middle), every kick swelling a ring of them racing out, amber in the middle to pink at the edges',
      'PARTICLES')
def _wave_dots(stems):
    lay = add_layer('CLONER', 'Wave Dots', surface='CLONE', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Arrangement': 'Grid', 'Shape': 'Dot', 'Count': 44, 'Count 2': 44, 'Spacing': 0.24,
                            'Size': 0.08, 'Base': 0.7, 'Spectrum': 0.6, 'Ripple': 0.5, 'Delay': 1.1, 'Orbit': 0.07,
                            'Orbits a Beat': 0.5, 'Orbit Drive': 0.06, 'Light': 1.0, 'Rest Light': 0.02,
                            'Kick Light': 0.7, 'Beat Flash': 0.6, 'High Band': 44.0})
    _colours(lay, MX_Clone_A='#ffb800', MX_Clone_B='#ff2d95', MX_Hot='#fffaf0', MX_Clone_Body='#08080b')
    _knobs(lay, MX_Clone_Glow=1.1)
    _cam(mode=0, orbit_range=0.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=0.0,
         radius=2.0, height=11.5, target_z=0.0, lens=40.0, drift=0.0, shake=0.0, punch=0.01, drop_zoom=0.0)


@look('HEX_TWIST', 'Hex Twist', 'Looking down a tunnel of 72 thin hexagon frames flown toward you: each turns a sixth '
      'on every beat as the beat reaches it - clicking onto itself - so the turns race away from you down the tunnel; '
      'the frames going round a slow circle two bars a turn, each a little later than the one before, so the tunnel '
      'coils away like a corkscrew, every kick a swell of light going with it, amber near to crimson far', 'MOD_SCREW')
def _hex_twist(stems):
    lay = add_layer('CLONER', 'Hex Twist', surface='CLONE', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Arrangement': 'Tunnel', 'Shape': 'Frame', 'Sides': 6, 'Count': 72, 'Spacing': 0.5,
                            'Size': 3.0, 'Thickness': 0.045, 'Height': 0.0, 'Fly': 0.5, 'Twist': math.radians(2.0),
                            'Base': 1.0, 'Spectrum': 0.05, 'Ripple': 0.14, 'Delay': 0.1, 'Turn': math.radians(60.0),
                            'Turns a Beat': 1.0, 'Turn Ease': 0.35, 'Turn Snap': 1.0, 'Orbit': 0.5,
                            'Orbits a Beat': 0.125, 'Light': 0.9, 'Rest Light': 0.08, 'Kick Light': 1.0,
                            'Beat Flash': 0.5, 'High Band': 40.0})
    _colours(lay, MX_Clone_A='#ffae2b', MX_Clone_B='#ff2a5c', MX_Hot='#fff6e8', MX_Clone_Body='#08080b')
    _knobs(lay, MX_Clone_Glow=1.0)
    _tunnel_cam()


# ==================================================================================== the Screen's
@look('POLAR_TUNNEL', 'Polar Tunnel', 'The demo-scene tunnel: the screen wrapped round a tube, a grid of fine lines '
      'of light flying at you, jumping forward on every beat and turning a step with it, a spiral twist down it; its '
      'cells lit like data blinking on the 8ths - more where the band under them is loud - flashing on the kick, a '
      'ring of light flying at you out of the dark to land on every beat, magenta near to cyan far', 'VIEW_PERSPECTIVE')
def _polar_tunnel(stems):
    _screen('POLAR_TUNNEL', 'Polar Tunnel', 'POLARTUNNEL', dict(MX_Hot='#fff0fa'))


@look('METABALL_LINES', 'Metaball Lines', 'Six blobs of light - the kick\'s, the snare\'s, the hats\', the bass\'s and '
      'two of the energy - each as big as its drum, stepping round on the beat and merging where they meet, drawn '
      'only as the contour lines of their field like a map: the blobs\' outline bright, rings inside, lines spreading '
      'out to the edges, each coloured by the blobs it is nearest, red, amber and cyan', 'META_BALL')
def _metaball_lines(stems):
    _screen('METABALL_LINES', 'Metaball Lines', 'METABALLS', dict(MX_Hot='#ffffff'))


@look('KALEIDO_FRACTAL', 'Kaleido Fractal', 'A six-way kaleidoscope folded seven times into a Kali-set fractal: a '
      'lace of glowing filaments, bold petals over fine filigree, the fold\'s constant stepping on every beat so the '
      'lace re-forms on each, zooming in on the kick, turning a step a bar, pink where it is shallow to blue deep',
      'MOD_ARRAY')
def _kaleido_fractal(stems):
    _screen('KALEIDO_FRACTAL', 'Kaleido Fractal', 'KALIFRACT', dict(MX_Hot='#ffffff'))


@look('MATRIX_RAIN', 'Matrix Rain', 'Seventy-two columns of glyphs - a little font of digits and katakana-like signs - '
      'raining down a cell at a time on the 16ths, each column at its own speed, its trail as long as its band of the '
      'spectrum (the lows on the left), the heads white-hot and flaring on the kick, the glyphs changing as they '
      'fall, dark green behind to bright green', 'CONSOLE')
def _matrix_rain(stems):
    _screen('MATRIX_RAIN', 'Matrix Rain', 'MATRIXRAIN', dict(MX_Hot='#eafff0'))


# (each Look: its icon, its camera band and front)
for _k, _icon, _band, _front in (('SPECTRUM_TUBE', 'MESH_CYLINDER', (-5, 5), None),
                                 ('SPECTROGRAM', 'GRAPH', (15, 45), 70),
                                 ('WAVE_DOTS', 'PARTICLES', (60, 85), None),
                                 ('HEX_TWIST', 'MOD_SCREW', (-5, 5), None),
                                 ('POLAR_TUNNEL', 'VIEW_PERSPECTIVE', (-3, 3), 8),
                                 ('METABALL_LINES', 'META_BALL', (-3, 3), 8),
                                 ('KALEIDO_FRACTAL', 'MOD_ARRAY', (-3, 3), 8),
                                 ('MATRIX_RAIN', 'CONSOLE', (-3, 3), 8)):
    _mark(_k, _icon)
    CAM_BAND[_k] = _band
    if _front is not None:
        CAM_FRONT[_k] = _front
