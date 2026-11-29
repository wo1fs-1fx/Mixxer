"""v45 Looks: Song Machines, round 17 ("can u continue building out new presets") - five more machines, each reading a
part of the music no visualizer drew before (groups_v45, surfaces_v45), and a variant of each of the four kept.

  FERRO_BASS         Ferrofluid over a magnet: spikes standing up in a hexagonal lattice with the bass, each ring on
                     its own band of the bass's spectrum (the low notes in the middle), the pool mounding under the
                     field, every kick a ripple running out; black liquid under coloured strip lights
  STEM_RIVER         The stems' share of the mix as a river flown over: a 3D streamgraph, each stem's band as wide as
                     its share of the sound and as high as it is loud, its spectrum running along it in ridges
  VOICE_BRUSH        (dropped in round 18, kept for the files that use it) The voice as a sumi-e stroke on a handscroll:
                     climbing with its brightness, as wide as it is loud, lifting between phrases, running dry in long
                     ones, every syllable flicking ink, a seal at each section
  SOUND_KNOTS        Each stem's waveform drawn as its phase portrait - (w(t), w(t - d), w(t - 2d)) - four knots of
                     light: a held note a loop, a chord a knot, noise a ball of yarn
  KICK_SUNFLOWER     Every kick so far a floret on a golden-angle spiral, the head growing to full size by the song's
                     end, coloured by section - the song's form in rings
  STEP_CITY_CORNERS  (dropped in round 18, kept for the files that use it) Step City with Ring Corners' turns: the
                     street turning a corner every phrase, on the beat
  SUMI_PAPER         Suminagashi the classic way: black ink on pale water, matt as the paper it is printed on
  MORPHO_WINGS       Stereo Wings in a morpho butterfly's blue: colour made of light, shifting with the band
  STEM_TUNNEL        Stem Ranges curled into a tunnel: the four ranges a quarter of the round each
"""
from . import groups_v45, surfaces_v45  # noqa: F401  (the v45 groups and surfaces)
from .layers import CAM_BAND, CAM_FRONT, ICONS, LOOK_GROUPS, STYLES, _cam, add_layer, look
from .looks_v33 import TUNNEL_Z, _colours, _knobs
from .looks_v44 import STEMS as STEM_RANGES_INPUTS

NEW = []        # the v45 Song Machines and variants, in panel order
SECTION = 'Song Machines'
# (v46, round 18: dropped on the Song Machines 2 page - off the Looks panel, still there for the files that use them)
DROPPED = ('VOICE_BRUSH', 'STEP_CITY_CORNERS')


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


STYLES['FERRO'] = ('MX Ferro', 'Ferrofluid', 'Ferrofluid over a magnet: spikes standing up in a hexagonal lattice with '
                   'the bass, each ring on its own band, every kick a ripple')
STYLES['STEM_RIVER'] = ('MX StemRiver', 'Stem River', 'The stems\' share of the mix as a river: a 3D streamgraph, each '
                        'stem\'s band as wide as its share and as high as it is loud')
STYLES['VOICE_BRUSH'] = ('MX VoiceBrush', 'Voice Brush', 'The voice as a sumi-e brush stroke along a scroll: climbing '
                         'with its brightness, as wide as it is loud, splattering on its syllables')
STYLES['SOUND_KNOTS'] = ('MX SoundKnots', 'Sound Knots', 'Each stem\'s waveform as its phase portrait: (w(t), '
                         'w(t - d), w(t - 2d)), a knot of light each')
STYLES['PHYLLO'] = ('MX Phyllo', 'Phyllotaxis', 'Every kick so far a floret of a sunflower on the golden angle, '
                    'coloured by its section')


# ==================================================================================== the five new machines
@look('FERRO_BASS', 'Ferro Bass', 'Ferrofluid over a magnet, the bass the magnet: a black pool on a black plate whose '
      'spikes stand up in a hexagonal lattice when the bass plays and sink back into the fluid when it stops - each '
      'ring of spikes out from the middle on its own band of the bass\'s spectrum, the low notes raising the middle '
      'and the higher ones the rings toward the rim, so the bassline moves the spikes in and out as it walks - the '
      'fluid mounding up under the field, every kick a ripple running out across the pool and the spikes jumping as '
      'it passes; all of it black liquid glass, the coloured strip lights round it running down every spike',
      'FORCE_MAGNETIC')
def _ferro_bass(stems):
    lay = add_layer('FERRO', 'Ferro Bass', surface='FERRO', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0))
    _colours(lay, MX_Accent='#ff7a2a', MX_Hot='#ffe6cc')
    # (low over the pool from the front, the strip lights behind it: the spikes edged in their colours, the pool
    # before you reflecting only the dark)
    _cam(mode=1, radius=3.9, height=1.3, target_z=0.35, lens=45.0, drift=0.2, shake=0.0, punch=0.02, drop_zoom=0.0)


STEM_RIVER_INPUTS = {'Speed (m/s)': 9.0, 'Rows a Second': 24, 'Smooth': 3.0, 'Relief': 0.6, 'Kick': 1.2,
                     'Crest': 0.45, 'Crest Speed (m/s)': 16.0, 'Crest Reach (m)': 14.0, 'Jump': 0.5,
                     'Jump Reach (m)': 3.0, 'Flash': 2.0, 'Rush (m/s)': 10.0}


@look('STEM_RIVER', 'Stem River', 'The stems\' share of the mix as a river flown over - a 3D streamgraph: the vocals, '
      'the drums, the bass and the rest as bands side by side down the river, each as wide as its share of the sound '
      'and as high as it is loud, its own spectrum running along it in ridges (the lows on its crest), each in its '
      'stem\'s colour; the river as wide as the song is loud, a stem\'s band narrowing away to nothing when it stops '
      'and opening out again when it comes back in - and every hit of a stem sending a crest of light racing away '
      'down its band, the band jumping where it is now, its light rushing down it toward you as fast as its stem is '
      'loud; the song to come lying ahead of you, every kick a bar of light across the river coming at you', 'MOD_WAVE')
def _stem_river(stems):
    # (v46, round 18: "can this be more audio reactive" - each stem's hits send crests racing down its band and light
    # it, the bands jump where they are now, the light rushes down each band as fast as its stem is loud, the levels
    # less smoothed and the ridges higher; flown lower and closer)
    lay = add_layer('STEM_RIVER', 'Stem River', surface='RIVER', palette='STEEL', glow=1.2, loc=(0.0, 0.0, -1.5),
                    inputs=STEM_RIVER_INPUTS)
    _colours(lay, MX_Accent='#5f7cff', MX_Hot='#ffffff')
    _knobs(lay, MX_Dashes=1.0, MX_Dash_Length=1.6)
    _cam(mode=1, radius=10.0, height=7.0, target_z=0.0, lens=23.0, drift=0.15, shake=0.01, punch=0.03, drop_zoom=0.0)


@look('VOICE_BRUSH', 'Voice Brush', 'The voice painted as a sumi-e stroke along a handscroll unrolling under the '
      'brush: the brush climbing the paper as the voice brightens and falling as it darkens (its spectral centroid), '
      'pressing as wide as the voice is loud and lifting off the paper between phrases, so every phrase is a stroke '
      'of its own; running dry in a long phrase until the stroke breaks into bristle streaks (it is dipped again in '
      'every breath), every syllable flicking a spray of ink ahead of it; black ink drying from wet to matt on washi '
      'between brocade borders, and a red seal stamped where each section of the song starts', 'BRUSH_DATA')
def _voice_brush(stems):
    lay = add_layer('VOICE_BRUSH', 'Voice Brush', surface='SUMIE', palette='STEEL', glow=1.0, loc=(-1.0, 0.0, 0.0))
    _colours(lay, MX_Accent='#b8301c', MX_Hot='#ffffff')
    _cam(mode=1, radius=6.5, height=6.2, target_z=0.0, lens=30.0, drift=0.08, shake=0.0, punch=0.0, drop_zoom=0.0)


@look('SOUND_KNOTS', 'Sound Knots', 'Each stem\'s waveform drawn as its phase portrait: the curve through (w(t), w(t - '
      'd), w(t - 2d)) over its last few milliseconds, d its own delay - so a held note draws a closed loop, a chord a '
      'knot, a breathy voice a tangle and the hats a ball of yarn, the kick a burst - four knots of light in a row, '
      'the drums, the bass, the vocals and the rest each in its own colour, turning slowly, the beam brightest where '
      'it moves slowest as an oscilloscope\'s is, its last few frames trailing behind it, flashing on the stem\'s hits',
      'FORCE_HARMONIC')
def _sound_knots(stems):
    lay = add_layer('SOUND_KNOTS', 'Sound Knots', surface='KNOTS', palette='STEEL', glow=1.5, loc=(0.0, 0.0, 0.3))
    _colours(lay, MX_Accent='#7f9cff', MX_Hot='#ffffff')
    _cam(mode=0, orbit_range=40.0, bars_per_orbit=16.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=0.0,
         radius=9.0, height=1.0, target_z=0.3, lens=35.0, drift=0.15, shake=0.0, punch=0.02, drop_zoom=0.0)


@look('KICK_SUNFLOWER', 'Kick Sunflower', 'Every kick of the song so far as a floret of a sunflower: kick n set at the '
      'golden angle (n x 137.5 degrees) round and sqrt(n / all the song\'s kicks) of the way out, so the florets pack '
      'into the sunflower\'s spirals and the head grows to its full size just as the song ends; each floret as big as '
      'its kick was hard and coloured by the section it fell in, so the song\'s form lies in the head as rings - the '
      'newest floret flashing as its kick lands, the latest few still glowing, the section playing now breathing '
      'with the bass - the golden petals round the rim growing with the head and beating up on every kick', 'LIGHT_SUN')
def _kick_sunflower(stems):
    lay = add_layer('PHYLLO', 'Kick Sunflower', surface='FLORETS', palette='GOLD', glow=1.3, loc=(0.0, 0.0, 0.0))
    _colours(lay, MX_Accent='#ffb81f', MX_Hot='#fff6e0')
    _cam(mode=0, orbit_range=360.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=0.0,
         radius=5.0, height=12.0, target_z=0.0, lens=35.0, drift=0.1, shake=0.0, punch=0.02, drop_zoom=0.0)


# ==================================================================================== the four kept, varied
@look('STEP_CITY_CORNERS', 'Step City Corners', 'Step City with Ring Corners\' turns: the drum pattern as a city, a '
      'building for every sixteenth on either side of the street in three rows (the hats by the street, the snare, '
      'the kick tallest outside), each as tall as its hit and outlined in its row\'s neon - and every phrase of four '
      'bars, on the beat, the street turning a corner, the buildings on the turn bending round it with the street so '
      'the beat still stands on its steps; you fly down it at a bar every ten metres and take the corner on the '
      'downbeat, the skyline of the phrase to come swinging across ahead of you', 'HOME')
def _step_city_corners(stems):
    lay = add_layer('STEP_CITY', 'Step City Corners', surface='STEPS', palette='STEEL', glow=1.6, loc=(0.0, 0.0, -1.6),
                    inputs={'Bars Ahead': 12, 'Bars Behind': 2, 'Bar Length': 10.0, 'Street': 3.2, 'Front': 3.0,
                            'Fade (m)': 70.0, 'Corners': 1.0, 'Corner Every (beats)': 16.0, 'Turn Beats': 2.0,
                            'Corner Radius': 12.0})
    _colours(lay, MX_Accent='#5f7cff', MX_Hot='#ffffff')
    _cam(mode=1, radius=3.5, height=2.2, target_z=0.0, lens=18.0, drift=0.15, shake=0.02, punch=0.0, drop_zoom=0.0)


@look('SUMI_PAPER', 'Suminagashi Paper', 'Suminagashi the classic way: black sumi ink floating on pale water, matt as '
      'the paper it is printed on - the kick, the snare, the hats and the vocals each touching ink to the water at '
      'their own point, every hit a ring spreading at the speed of the water, so the basin holds the last seconds of '
      'the song as nested black rings, the hats\' fine as a fingerprint, the kick\'s bold, an indigo one for the snare '
      '- marbled by the slow swirl and pulled into lobes by the kick', 'MOD_OCEAN')
def _sumi_paper(stems):
    lay = add_layer('INK_POOL', 'Suminagashi Paper', surface='SUMI', palette='STEEL', glow=0.12, loc=(0.0, 0.0, 0.0),
                    inputs={'Size': 15.0, 'Spread': 3.6, 'Ring Width': 0.12, 'Reach': 30.0})
    _colours(lay, MX_Accent='#e9e3d6', MX_Hot='#ffffff', MX_Water='#e4ddcd', MX_Ink_1='#0a0a0c',
             MX_Ink_2='#1b2948', MX_Ink_3='#2c2f36', MX_Ink_4='#121216')
    _knobs(lay, MX_Ink_Body=1.0, MX_Gloss=0.15)
    _cam(mode=0, orbit_range=360.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=20.0, orbit_kick=0.0,
         radius=2.5, height=15.0, target_z=0.0, lens=32.0, drift=0.1, shake=0.0, punch=0.0, drop_zoom=0.0)


@look('MORPHO_WINGS', 'Morpho Wings', 'Stereo Wings in a morpho butterfly\'s blue: wings spreading flat toward you as '
      'wide as the sound is and folding back to a sliver when it goes mono, beating back on every kick - their colour '
      'not pigment but light, thin-film interference: a deep electric blue face-on turning violet as they fold away '
      'and toward cyan and green where their band plays loud (the lows by the body, the highs at the tips), fine dark '
      'veins radiating from each wing\'s root, the black margins at the tips with a row of white spots', 'MOD_PHYSICS')
def _morpho_wings(stems):
    lay = add_layer('WINGS', 'Morpho Wings', surface='MORPHO', palette='STEEL', glow=0.9, loc=(0.0, 0.0, 0.3),
                    inputs={'Span': 3.3, 'Height': 2.7, 'Panes Round': 7.0, 'Panes Out': 2.5})
    _colours(lay, MX_Accent='#1f6bff', MX_Hot='#d8f4ff')
    _cam(mode=1, radius=6.2, height=0.6, target_z=0.3, lens=34.0, drift=0.2, shake=0.0, punch=0.03, drop_zoom=0.0)


STEM_TUNNEL_INPUTS = dict(STEM_RANGES_INPUTS, **{'Wrap': 1.0, 'Width': 56.0, 'Song Height': 3.2, 'Relief': 2.4,
                                                 'Valley': 2.0, 'Floor': -1.2, 'Twist (turns per 100 m)': 0.4,
                                                 'Roll (turns per bar)': 0.0, 'Front': 2.0})


@look('STEM_TUNNEL', 'Stem Tunnel', 'Stem Ranges curled into a tunnel round you: the four ranges - the drums, the '
      'bass, the vocals and the rest - each a quarter of the round, drawn in contour lines of its own colour and '
      'reaching in toward you as its stem plays (its spectrum along the ridge, the lows on the crest), spiralling past '
      'as the tunnel twists: the vocals\' quarter closing in when the singer comes in and falling away when they stop, '
      'the drums\' jumping with every hit', 'MOD_CURVE')
def _stem_tunnel(stems):
    lay = add_layer('HOLO_TERRAIN', 'Stem Tunnel', surface='STEMLINES', palette='STEEL', glow=0.9,
                    loc=(0.0, 0.0, TUNNEL_Z), inputs=STEM_TUNNEL_INPUTS)
    _colours(lay, MX_Accent='#5f7cff', MX_Hot='#ffffff')
    _knobs(lay, MX_Lines=1.6, MX_Hill=0.2)
    _cam(mode=3, radius=10.0, target_z=TUNNEL_Z, lens=16.0)


# (each Look: its icon, its camera band and front)
for _k, _icon, _band, _front in (('FERRO_BASS', 'FORCE_MAGNETIC', (10, 35), None),
                                 ('STEM_RIVER', 'MOD_WAVE', (10, 40), 30),
                                 ('VOICE_BRUSH', 'BRUSH_DATA', (35, 70), 30),
                                 ('SOUND_KNOTS', 'FORCE_HARMONIC', (-10, 25), 40),
                                 ('KICK_SUNFLOWER', 'LIGHT_SUN', (40, 80), None),
                                 ('STEP_CITY_CORNERS', 'HOME', (0, 20), 30),
                                 ('SUMI_PAPER', 'MOD_OCEAN', (40, 80), None),
                                 ('MORPHO_WINGS', 'MOD_PHYSICS', (-5, 20), None),
                                 ('STEM_TUNNEL', 'MOD_CURVE', (-10, 10), 20)):
    if _k in DROPPED:                       # (v46: off the Looks panel; its icon and camera kept for files)
        ICONS[_k] = _icon
    else:
        _mark(_k, _icon)
    CAM_BAND[_k] = _band
    if _front is not None:
        CAM_FRONT[_k] = _front
