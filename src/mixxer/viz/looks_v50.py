"""v50 Looks: Modular, round 22 ("lets try to stick with modular techniques that dont require much model building if
any"). Patches of two modules (groups_v50), nothing modelled: four of the Cloner - simple shapes cloned and moved by
the song - and four of the Screen - pictures drawn in a shader over the song it carries (surfaces_v50).

  CUBE_WAVE     A field of square columns, each as tall as its band (the lows in the middle), a wave rolling out on the
                beat and every kick a ring racing out across them, their tops and edges lit
  TWIST_TUNNEL  A tunnel of square frames, each turning a quarter on the beat as it reaches it - the turns racing away
                down the tunnel as twists - the kick swelling and lighting them as it goes
  PHASE_RINGS   Twenty-four rings, a light going round each - the inmost once a phrase, each ring out once more - so
                they line up in a spoke on the phrase's downbeat and wind into spirals and petals between, trailing
  TILE_TURN     A floor of pale tiles turning a quarter on every beat, the turn spreading out from the middle in a ring
                - the tiles shrinking and rising as they turn - their edges glowing with their band
  PLASMA_LINES  A demo-scene plasma drawn as its contour lines, stepping on the beat, lit by the spectrum across it
  MOIRE         Two families of fine rings stepping round on the beat and the bar, their interference blooming
  VIDEO_SYNTH   An analogue video synth patch: oscillators up an octave each beat, keyed by a shape as big as the kick
  RASTER_BARS   The Amiga's copper bars weaving on the beat, as thick as their drums
"""
import math

from . import groups_v50, surfaces_v50  # noqa: F401  (the v50 modules and surfaces)
from .layers import CAM_BAND, CAM_FRONT, ICONS, LOOK_GROUPS, STYLES, _cam, add_layer, look
from .looks_v33 import _colours, _knobs  # noqa: F401

NEW = []        # the v50 Modular Looks, in panel order
SECTION = 'Modular'
DROPPED = ('TILE_TURN',)    # (v51: dropped on the Modular 1 page - off the Looks panel, kept for the files that use it)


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


STYLES['CLONER'] = ('MX Cloner', 'Cloner', 'Simple shapes cloned on a grid, on rings or down a tunnel, moved by the '
                    'song through stacked effectors')
STYLES['SCREEN'] = ('MX Screen', 'Screen', 'A flat screen filling the view, carrying the song for a shader to draw on')


def _screen_cam():
    """Straight on, still: the screen fills the view (16 x 9 m at 10 m, a 35 mm lens sees 10.3 m across)."""
    _cam(mode=1, orbit_range=0.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=0.0,
         radius=10.0, height=0.0, target_z=0.0, lens=35.0, drift=0.0, shake=0.0, punch=0.0, drop_zoom=0.0)


def _screen(key, label, surface, colours, inputs=None):
    lay = add_layer('SCREEN', label, surface=surface, palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs=dict({'Width': 16.0, 'Height': 9.0, 'Columns': 128, 'Rows': 2}, **(inputs or {})))
    _colours(lay, **colours)
    _screen_cam()
    return lay


# ==================================================================================== the Cloner's
@look('CUBE_WAVE', 'Cube Wave', 'A field of 784 square columns seen from high up, each as tall as its band of the '
      'spectrum - the lows in the middle, the highs at the edges - snapping to it on every 16th; the song spreading '
      'out across them a third of a beat a metre, so a wave rolls out from the middle on the beat and every kick is a '
      'ring racing out over the field; their tops and edges lit in their band\'s colour, orange in the middle to cyan '
      'at the edges, flashing as each beat reaches them', 'MESH_GRID')
def _cube_wave(stems):
    lay = add_layer('CLONER', 'Cube Wave', surface='CLONE', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Arrangement': 'Grid', 'Shape': 'Column', 'Count': 28, 'Count 2': 28, 'Spacing': 0.32,
                            'Size': 0.285, 'Base': 0.22, 'Spectrum': 1.1, 'Wave': 0.28, 'Waves a Beat': 0.5,
                            'Wave Bass': 0.6, 'Ripple': 0.6, 'Delay': 0.32, 'Light': 0.9, 'Rest Light': 0.04,
                            'Kick Light': 0.7, 'Beat Flash': 0.35, 'High Band': 44.0})
    _colours(lay, MX_Clone_A='#ff5a1f', MX_Clone_B='#2fd0ff', MX_Hot='#fff2e0', MX_Clone_Body='#0b0c10',
             MX_Clone_Face='#0b0c10')
    _knobs(lay, MX_Clone_Tops=0.55, MX_Clone_Edges=0.7)
    _cam(mode=0, orbit_range=34.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=-8.0, orbit_kick=0.0,
         radius=12.0, height=8.4, target_z=0.2, lens=46.0, drift=0.1, shake=0.0, punch=0.01, drop_zoom=0.0)


@look('TWIST_TUNNEL', 'Twist Tunnel', 'Looking down a tunnel of 64 thin square frames, flown slowly toward you: each '
      'frame turns a quarter on every beat as the beat reaches it, the song travelling away down the tunnel an eighth '
      'of a beat a metre, so each beat\'s turn races away from you as a twist through the frames; every kick swells '
      'them and lights them as it goes, each frame lit by its band (the lows near), magenta near to cyan far, flashing '
      'as each beat passes', 'FORCE_VORTEX')
def _twist_tunnel(stems):
    lay = add_layer('CLONER', 'Twist Tunnel', surface='CLONE', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Arrangement': 'Tunnel', 'Shape': 'Frame', 'Count': 64, 'Spacing': 0.55, 'Size': 3.2,
                            'Thickness': 0.05, 'Height': 0.0, 'Fly': 0.5, 'Twist': math.radians(1.5),
                            'Base': 1.0, 'Spectrum': 0.06, 'Ripple': 0.16, 'Delay': 0.12, 'Turn': math.radians(90.0),
                            'Turns a Beat': 1.0, 'Turn Ease': 0.4, 'Turn Snap': 1.0, 'Light': 1.2, 'Rest Light': 0.1,
                            'Kick Light': 1.6, 'Beat Flash': 0.7, 'High Band': 40.0})
    _colours(lay, MX_Clone_A='#ff2bd6', MX_Clone_B='#2be0ff', MX_Hot='#fff0fb', MX_Clone_Body='#08080b')
    _knobs(lay, MX_Clone_Glow=1.6)
    _cam(mode=3, orbit_range=0.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=0.0,
         radius=10.0, height=0.0, target_z=0.0, lens=24.0, drift=0.0, shake=0.02, punch=0.0, drop_zoom=0.0)


@look('PHASE_RINGS', 'Phase Rings', 'A pendulum wave in the round: twenty-four rings of light, a bright bead going '
      'round each - the inmost once a phrase of eight bars, each ring out once more - so all twenty-four line up in '
      'a spoke on the phrase\'s downbeat and wind away from it into spirals, then two arms, three, petals, coming '
      'back into line at the next; each bead as big and bright as its band (the lows inside), trailing where it was, '
      'flashing on the beat, gold inside to violet out', 'PHYSICS')
def _phase_rings(stems):
    lay = add_layer('CLONER', 'Phase Rings', surface='CLONE', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Arrangement': 'Rings', 'Shape': 'Dot', 'Count': 24, 'Count 2': 1, 'Ring Growth': 0,
                            'Spacing': 0.15, 'Inner Radius': 0.4, 'Size': 0.12, 'Height': 0.0, 'Guides': 0.22,
                            'Base': 0.55, 'Spectrum': 0.9, 'Delay': 0.0, 'Phase Turns': 1.0, 'Phase Step': 1.0,
                            'Phrase Bars': 8.0, 'Beat Step': 0.0, 'Trail': 16, 'Trail Step': 0.05, 'Light': 1.5,
                            'Rest Light': 0.15, 'Kick Light': 0.4, 'Beat Flash': 0.45, 'High Band': 40.0})
    _colours(lay, MX_Clone_A='#ffb03a', MX_Clone_B='#7a5cff', MX_Hot='#fff6e6', MX_Clone_Body='#08080b')
    _knobs(lay, MX_Clone_Glow=2.2)
    _cam(mode=0, orbit_range=22.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=0.0,
         radius=11.5, height=1.2, target_z=0.0, lens=40.0, drift=0.1, shake=0.0, punch=0.01, drop_zoom=0.0)


@look('TILE_TURN', 'Tile Turn', 'A floor of 960 pale tiles under a raking light, every one turning a quarter on '
      'every beat - the turn spreading out from the middle in a ring across the floor, each tile shrinking and '
      'rising as it turns so they clear each other, the floor a field of diamonds where the ring passes; each tile '
      'lifted a little by its band, its edges glowing amber in the middle to blue at the edges as the band plays, '
      'flashing as the beat reaches it', 'MESH_GRID')
def _tile_turn(stems):
    lay = add_layer('CLONER', 'Tile Turn', surface='CLONE', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Arrangement': 'Grid', 'Shape': 'Tile', 'Count': 40, 'Count 2': 24, 'Spacing': 0.3,
                            'Size': 0.285, 'Thickness': 0.05, 'Base': 0.0, 'Spectrum': 0.06, 'Ripple': 0.05,
                            'Delay': 0.16, 'Turn': math.radians(90.0), 'Turns a Beat': 1.0, 'Turn Ease': 0.5,
                            'Turn Snap': 1.0, 'Turn Shrink': 0.3, 'Turn Lift': 0.06, 'Light': 1.2,
                            'Rest Light': 0.02, 'Kick Light': 0.5, 'Beat Flash': 0.5, 'High Band': 44.0})
    _colours(lay, MX_Clone_A='#ffae3a', MX_Clone_B='#3aa8ff', MX_Hot='#fff4e2', MX_Clone_Body='#121216',
             MX_Clone_Face='#d9d5cb')
    _knobs(lay, MX_Clone_Tops=0.0, MX_Clone_Edges=0.8, MX_Roughness=0.42)
    _cam(mode=0, orbit_range=16.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=0.0,
         radius=7.5, height=9.5, target_z=0.0, lens=32.0, drift=0.08, shake=0.0, punch=0.01, drop_zoom=0.0)


# ==================================================================================== the Screen's
@look('PLASMA_LINES', 'Plasma Lines', 'A demo-scene plasma - four sine waves, one round a centre wandering with the '
      'bass - drawn only as its contour lines, fine lines of light the same width all over the screen with a bolder '
      'one every fourth: the waves stepping on every beat so the lines snap into a new pattern and flow, every kick '
      'thickening them, the spectrum across the screen lighting the lines over its bands, a ring of light out from '
      'the middle on each beat', 'MOD_WAVE')
def _plasma_lines(stems):
    _screen('PLASMA_LINES', 'Plasma Lines', 'PLASMALINES',
            dict(MX_Line_A='#ff3d7f', MX_Line_B='#38d9ff', MX_Hot='#fff4fa'))


@look('MOIRE', 'Moire', 'Two families of fine rings of light, magenta and cyan, round centres that step round an '
      'eighth of a turn on every beat and a quarter a bar the other way, as far apart as the bass is loud: where the '
      'rings cross they bloom into big moving moire shapes, white-hot where they meet; a gold grating turning on the '
      'beat over them, the lines thickening on the kick, the spectrum across the screen lifting them', 'FORCE_HARMONIC')
def _moire(stems):
    _screen('MOIRE', 'Moire', 'MOIRE', dict(MX_Ring_A='#ff4f9a', MX_Ring_B='#42e0ff', MX_Line_C='#ffd36b',
                                            MX_Hot='#ffffff'))


@look('VIDEO_SYNTH', 'Video Synth', 'An analogue video synthesizer\'s patch: a horizontal oscillator\'s bars jumping '
      'up an octave on every beat, a vertical one bent by the bass, a circle (a diamond every other bar) as big as the '
      'kick keying one inside the other, the signal folded harder as the song gets louder and colourised round a hue '
      'wheel in a few flat steps that turn on each bar', 'SEQ_HISTOGRAM')
def _video_synth(stems):
    _screen('VIDEO_SYNTH', 'Video Synth', 'VIDSYNTH', dict(MX_Hot='#ffffff'))


@look('RASTER_BARS', 'Raster Bars', 'The Amiga\'s copper bars: eight bars of light weaving up and down through each '
      'other on the beat - the kick\'s, the snare\'s, the hats\' and the bass\'s pairs, each as thick as its drum - '
      'shaded round like neon tubes, white-hot down their middles, over a slow copper sky', 'ALIGN_JUSTIFY')
def _raster_bars(stems):
    _screen('RASTER_BARS', 'Raster Bars', 'RASTERBARS', dict(MX_Hot='#fffaf0'))


# (each Look: its icon, its camera band and front)
for _k, _icon, _band, _front in (('CUBE_WAVE', 'MESH_GRID', (20, 60), None),
                                 ('TWIST_TUNNEL', 'FORCE_VORTEX', (-5, 5), None),
                                 ('PHASE_RINGS', 'PHYSICS', (-10, 30), 60),
                                 ('TILE_TURN', 'MESH_GRID', (40, 80), None),
                                 ('PLASMA_LINES', 'MOD_WAVE', (-3, 3), 8),
                                 ('MOIRE', 'FORCE_HARMONIC', (-3, 3), 8),
                                 ('VIDEO_SYNTH', 'SEQ_HISTOGRAM', (-3, 3), 8),
                                 ('RASTER_BARS', 'ALIGN_JUSTIFY', (-3, 3), 8)):
    if _k in DROPPED:
        ICONS[_k] = _icon
    else:
        _mark(_k, _icon)
    CAM_BAND[_k] = _band
    if _front is not None:
        CAM_FRONT[_k] = _front
