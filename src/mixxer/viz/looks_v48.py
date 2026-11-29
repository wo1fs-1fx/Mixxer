"""v48 Looks: Song Machines, round 20 ("can u continue building out new color correction type presets and make changes
to new audio reactive presets + a batch of new unique ones") - five more machines (groups_v48, surfaces_v48), every move
starting on the beat, on dark grounds.

  FLIP_WALL     Flip Dots (named so because the FX Playlist has a Flip Wall): a flip-disc board clattering between
                patterns of the song - an EQ stepping on the 16ths, kick rings, the beat counted in big digits, wipes,
                a rippling checker, a stepping pinwheel
  RIPPLE_TANK   Dark water and the song's drops: kicks in the middle, snares left and right, hats scattered, each
                falling to land on its hit, the rings crossing the bass's waves from two dippers
  HARMONOGRAPH  A harmonograph drawing decaying figures in light, its loops locked to the beat, the beats marked along
                the line with beads, a new figure every few bars
  IRIS_WALL     A wall of camera irises opening with their bands, snapping on every 16th, stepping round on the beat,
                blinking shut on the downbeat, light pouring through
  GIMBAL        Rings inside rings counting the beats in binary: the innermost turning a quarter every beat, each
                ring out half as often, their LEDs filling with their bands
"""
from . import groups_v48, surfaces_v48  # noqa: F401  (the v48 groups and surfaces)
from .layers import CAM_BAND, CAM_FRONT, ICONS, LOOK_GROUPS, STYLES, _cam, add_layer, look
from .looks_v33 import _colours, _knobs  # noqa: F401

NEW = []        # the v48 Song Machines, in panel order
SECTION = 'Song Machines'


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


STYLES['FLIP_WALL'] = ('MX FlipWall', 'Flip Dots', 'A flip-disc board flipping between patterns of the song: an EQ, '
                       'kick rings, the beat counted, wipes, a checker, a pinwheel')
STYLES['RIPPLE_TANK'] = ('MX RippleTank', 'Ripple Tank', 'Dark water and the song\'s drops: each hit a drop landing on '
                         'it, the rings crossing the bass\'s waves')
STYLES['HARMONOGRAPH'] = ('MX Harmonograph', 'Harmonograph', 'A harmonograph drawing decaying figures in light, its '
                          'loops on the beat')
STYLES['IRIS_WALL'] = ('MX IrisWall', 'Iris Wall', 'A wall of camera irises opening with their bands, snapping on the '
                       '16ths, blinking on the downbeat')
STYLES['GIMBAL'] = ('MX Gimbal', 'Gimbal', 'Rings inside rings counting the beats in binary, a quarter turn from the '
                    'beat')


# ==================================================================================== the new machines
@look('FLIP_WALL', 'Flip Dots', 'A flip-disc board - the old bus-stop sign, 880 discs black on one side and amber on '
      'the other - flipping over between patterns of the song, a new one every four bars on the downbeat: an EQ of '
      'the spectrum stepping on every 16th, a ring spreading from the middle on every kick, the beat of the bar '
      'counted in big digits (the board inverting on the one), stripes inverted by a wipe across the board on every '
      'beat, a checker inverting in a ripple, a pinwheel stepping round. Each change clatters across the board in a '
      'sweep, the discs overshooting and settling, glinting as they turn edge-on, under a raking light', 'MESH_GRID')
def _flip_wall(stems):
    lay = add_layer('FLIP_WALL', 'Flip Dots', surface='FLIPDISC', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0))
    _colours(lay, MX_Accent='#ffb21f', MX_Hot='#fff6e6')
    _cam(mode=0, orbit_range=14.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=-12.0, orbit_kick=0.0,
         radius=8.6, height=2.2, target_z=1.9, lens=40.0, drift=0.1, shake=0.0, punch=0.01, drop_zoom=0.0)


@look('RIPPLE_TANK', 'Ripple Tank', 'A ripple tank in the dark: black water and the song\'s drops on it - every kick a '
      'drop falling into the middle to land exactly on the beat, every snare one to the left or right, the hats a '
      'scatter of small ones - each drop\'s rings spreading out, crossing the others and the waves two dippers at the '
      'back make with the bass, a crest on every half beat, so the rings run through their interference; the crests '
      'lit in their drum\'s colour, the splashes white, three strip lights mirrored in the water broken up by it all',
      'MOD_WAVE')
def _ripple_tank(stems):
    lay = add_layer('RIPPLE_TANK', 'Ripple Tank', surface='RIPPLE', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0))
    _colours(lay, MX_Accent='#33d1ff', MX_Hot='#f4f8ff')
    _cam(mode=0, orbit_range=18.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=0.0,
         radius=9.6, height=5.2, target_z=-0.6, lens=35.0, drift=0.1, shake=0.0, punch=0.01, drop_zoom=0.0)


@look('HARMONOGRAPH', 'Harmonograph', 'A harmonograph drawing in light: two pendulums\' swings, their ratio new every '
      'figure, drawn by a pen as a decaying figure over four bars - its loops locked to the beat, each beat\'s stretch '
      'of line brighter and a bead on it, the line as bright as the song was loud when it was drawn, the newest '
      'line brightest - then the next figure starts on the downbeat as the last fades behind it', 'CURVE_NCURVE')
def _harmonograph(stems):
    lay = add_layer('HARMONOGRAPH', 'Harmonograph', surface='PENLIGHT', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0))
    _colours(lay, MX_Accent='#ff7a2e', MX_Hot='#fff4e8')
    _cam(mode=0, orbit_range=24.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=0.0,
         radius=6.3, height=1.9, target_z=1.7, lens=38.0, drift=0.12, shake=0.0, punch=0.01, drop_zoom=0.0)


@look('IRIS_WALL', 'Iris Wall', 'A wall of twelve camera lenses floating in the dark, nothing behind them and '
      'nothing glowing - only the metal catching the light: every iris as open as its band of the spectrum (the lows '
      'at the bottom left), snapping to it on every 16th note, its twelve curved blades stepping round on every beat '
      'and all of them blinking shut on the bar\'s downbeat; each lens with its bore, an aperture ring whose f-stop '
      'marks turn past an index dot as it opens, a knurled grip ring and glass in front (v49: one colour, each iris '
      'a detailed lens; v50: just the lenses - no faceplate behind them, no light, no glow)', 'CAMERA_DATA')
def _iris_wall(stems):
    lay = add_layer('IRIS_WALL', 'Iris Wall', surface='IRIS', palette='STEEL', glow=0.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Lens Detail': True, 'Columns': 4, 'Rows': 3, 'Iris Size': 0.56, 'Spacing': 1.75,
                            'Blades': 12, 'Blade Curve': 0.3, 'Blade Sweep': 0.35, 'Knurls': 72,
                            'Faceplate': False, 'Back Light': False, 'Light Glow': 0.0, 'Ring Flash': 0.0,
                            'Open': 0.74})
    _colours(lay, MX_Accent='#ffb547', MX_Hot='#fff3dc', MX_Iris_Low='#ffb547', MX_Iris_Mid='#ffb547',
             MX_Iris_High='#ffb547', MX_Blade='#33353d')
    _cam(mode=0, orbit_range=16.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=10.0, orbit_kick=0.0,
         radius=11.0, height=2.0, target_z=1.9, lens=40.0, drift=0.1, shake=0.0, punch=0.01, drop_zoom=0.0)


@look('GIMBAL', 'Gimbal', 'A gimbal counting the beats: five rings inside each other on pins, each turning a quarter '
      'about its pin and landing on the beat - the innermost every beat, the next every two, every four, every '
      'eight, the outermost every sixteen, so the rings count the beats in binary, the big rings swinging in longer '
      'and rocking as they land - their LEDs filling round with their bands, each ring flashing as it lands, a core in '
      'the middle pulsing on the kick (v49: every step lands on its beat)', 'ORIENTATION_GIMBAL')
def _gimbal(stems):
    lay = add_layer('GIMBAL', 'Gimbal', surface='GIMBAL', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Land': 1.0, 'Weight': 0.5, 'Bounce': 0.35})
    _colours(lay, MX_Accent='#ff6a2a', MX_Hot='#fff2e0')
    _cam(mode=0, orbit_range=40.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=20.0, orbit_kick=0.0,
         radius=6.4, height=2.4, target_z=1.7, lens=40.0, drift=0.12, shake=0.0, punch=0.01, drop_zoom=0.0)


# (each Look: its icon, its camera band and front)
for _k, _icon, _band, _front in (('FLIP_WALL', 'MESH_GRID', (-5, 30), 45),
                                 ('RIPPLE_TANK', 'MOD_WAVE', (20, 60), None),
                                 ('HARMONOGRAPH', 'CURVE_NCURVE', (-5, 30), 60),
                                 ('IRIS_WALL', 'CAMERA_DATA', (-5, 30), 45),
                                 ('GIMBAL', 'ORIENTATION_GIMBAL', (0, 40), None)):
    _mark(_k, _icon)
    CAM_BAND[_k] = _band
    if _front is not None:
        CAM_FRONT[_k] = _front
