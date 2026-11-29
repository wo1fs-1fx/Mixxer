"""v49 Looks: Song Machines, round 21 ("can u do another batch just like last round") - five more machines
(groups_v49, surfaces_v49) moving on the song's grid, on dark grounds, and two beat-locked Harmonographs (the user on
the Song Machines 5 page: "this looks sick, could u try some where the timing is more on beat for the reset").

  CLOCKWORK       An exposed watch movement counting the song: the escape wheel ticking a tooth on every beat and
                  the train stepping with it, the balance swinging through its middle on the beat, a beat hand round
                  once a bar and a phrase hand once every sixteen
  PRESS_LINE      A stamping line: the conveyor stepping the blanks on every beat, three presses slamming down to strike
                  exactly on the kick, the snare and the hats, sparks off every strike
  STRANDBEEST     A strandbeest walking on the spot: a foot landing on every beat and half beat, kicking up sand, its
                  prints carried away by the sand scrolling under it
  MUSIC_BOX       A music box playing the song: its hits as pins on a turning drum, each plucking its tooth exactly as
                  the hit sounds
  WAVE_MACHINE    A wave machine: every kick twisting a pulse in from the left and every snare from the right, the
                  pulses crossing in a bar and coming back off the far end, the bass a standing wave on the beat
  HARMONO_BAR     Harmonograph One Bar: a new figure on every downbeat, drawn a beat at a time, the reset hard on the
                  one
  HARMONO_2BAR    Harmonograph Two Bars: a new figure every other downbeat, the same way
"""
from . import groups_v49, surfaces_v49  # noqa: F401  (the v49 groups and surfaces)
from .layers import CAM_BAND, CAM_FRONT, ICONS, LOOK_GROUPS, STYLES, _cam, add_layer, look
from .looks_v33 import _colours, _knobs  # noqa: F401

NEW = []        # the v49 Song Machines, in panel order
SECTION = 'Song Machines'
DROPPED = ('CLOCKWORK', 'STRANDBEEST')    # (v50: dropped on the Song Machines 6 page - off the Looks panel)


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


STYLES['CLOCKWORK'] = ('MX Clockwork', 'Clockwork', 'An exposed watch movement ticking a tooth on every beat, its '
                       'hands counting the bars')
STYLES['PRESS_LINE'] = ('MX PressLine', 'Press Line', 'A stamping line: presses striking exactly on the drums, the '
                        'conveyor stepping on the beat')
STYLES['STRANDBEEST'] = ('MX Strandbeest', 'Strandbeest', 'Jansen\'s walking linkage on the spot, a foot landing on '
                         'every beat and half beat')
STYLES['MUSIC_BOX'] = ('MX MusicBox', 'Music Box', 'A music box: the song\'s hits as pins on a drum, each plucking its '
                       'tooth as the hit sounds')
STYLES['WAVE_MACHINE'] = ('MX WaveMachine', 'Wave Machine', 'Rods on a wire: pulses in from either end on the kick '
                          'and the snare, the bass a standing wave')


# ==================================================================================== the new machines
@look('CLOCKWORK', 'Clockwork', 'An exposed watch movement counting the song under a raking light: the escape wheel '
      'turning a tooth on every beat - snapping round from the beat and settling - and the whole train with it, the '
      'lever flicking over, the balance wheel swinging through its middle on every beat with its blued hairspring '
      'coiling and uncoiling; a beat hand going round once a bar over four marks and a phrase hand once every sixteen '
      'bars; ruby jewels pulsing on the kick, each wheel\'s engraved ring lit by its band of the spectrum, the plate '
      'behind banded with Geneva stripes', 'TIME')
def _clockwork(stems):
    lay = add_layer('CLOCKWORK', 'Clockwork', surface='CLOCKWORK', palette='STEEL', glow=1.0, loc=(0.35, 0.0, 0.0))
    _colours(lay, MX_Accent='#ffb36b', MX_Hot='#fff2dc')
    _cam(mode=0, orbit_range=24.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=0.0,
         radius=6.9, height=2.5, target_z=2.15, lens=40.0, drift=0.1, shake=0.0, punch=0.01, drop_zoom=0.0)


@look('PRESS_LINE', 'Press Line', 'A stamping line on a factory floor: a conveyor carrying steel blanks through three '
      'presses, stepping them a station on every beat; each press\'s ram hanging over its die and coming down faster '
      'and faster to strike exactly on its drum - the kick\'s big press in the middle, the snare\'s on the right, the '
      'hats\' small fast one on the left - lifting off again, the die glowing hot and a spray of sparks flying off '
      'every strike, a beacon flashing on top; the blanks punched by the hats, embossed by the kick and folded by the '
      'snare as they pass (v50: built heavy and industrial - I-beam columns on bolted foot plates, ribbed and bolted '
      'crowns, hydraulic cylinders with flanges, tie rods and hoses to a manifold and gauge, the slides on guide rails, '
      'light curtains glowing red, stack lights flashing amber on each strike, control boxes, the conveyor\'s rollers '
      'and cable tray, a tread-plate floor - in worn, grimy machine-green paint, chrome, bare steel and rubber)',
      'MOD_BUILD')
def _press_line(stems):
    lay = add_layer('PRESS_LINE', 'Press Line', surface='PRESSLINE', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Industrial Detail': True})
    _colours(lay, MX_Accent='#ff7a2a', MX_Hot='#fff1dc')
    _cam(mode=0, orbit_range=20.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=24.0, orbit_kick=0.0,
         radius=7.4, height=2.8, target_z=1.4, lens=32.0, drift=0.1, shake=0.0, punch=0.015, drop_zoom=0.0)


@look('STRANDBEEST', 'Strandbeest', 'A strandbeest walking on the spot on a night beach: six pairs of Theo Jansen\'s '
      'legs on one crankshaft, worked out joint by joint, the crank turning once every two beats so a foot comes down '
      'on every beat and half beat - the pairs landing in turn down the beast - each foot flashing as it lands, '
      'kicking up a spray of sand and sending a ring out across it; the sand scrolling back under the feet at their '
      'pace, carrying their prints away; the joints lit by their bands, the crankshaft glowing on the kick, a low moon '
      'behind', 'MOD_ARMATURE')
def _strandbeest(stems):
    lay = add_layer('STRANDBEEST', 'Strandbeest', surface='STRANDBEEST', palette='STEEL', glow=1.0,
                    loc=(0.0, 0.0, 0.0))
    _colours(lay, MX_Accent='#ff8a3d', MX_Hot='#fff0dc')
    _cam(mode=0, orbit_range=30.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=52.0, orbit_kick=0.0,
         radius=7.4, height=2.0, target_z=1.4, lens=32.0, drift=0.1, shake=0.0, punch=0.01, drop_zoom=0.0)


@look('MUSIC_BOX', 'Music Box', 'A music box playing the song under a warm lamp: the song\'s hits as steel pins on a '
      'brass drum turning once every two bars - the kicks on the three low teeth, the bass on the next five, the '
      'snares in the middle and the hats on the high teeth, each on its tooth by where in the bar it falls - every '
      'pin lifting its tooth and letting it go exactly as the hit sounds, the tooth ringing and glowing, a ring of '
      'light going out from its tip; the pins lit as they play, a governor fan spinning at the end', 'SOUND')
def _music_box(stems):
    lay = add_layer('MUSIC_BOX', 'Music Box', surface='MUSICBOX', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0))
    _colours(lay, MX_Accent='#ffcf7a', MX_Hot='#fff6e4')
    _cam(mode=0, orbit_range=22.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=16.0, orbit_kick=0.0,
         radius=4.8, height=3.0, target_z=1.0, lens=40.0, drift=0.1, shake=0.0, punch=0.01, drop_zoom=0.0)


@look('WAVE_MACHINE', 'Wave Machine', 'A wave machine under strip lights: seventy-two rods across a torsion wire, '
      'every kick twisting a pulse in from the left end and every snare from the right, each crossing the machine in '
      'a bar and coming back off the far end upside down, crossing and passing through each other; the hats setting '
      'off little ripples, the bass swinging the whole machine in a standing wave through its middle on every beat; the '
      'rods\' tips glowing by how far they are thrown, pink at the kick\'s end to blue at the snare\'s', 'MOD_WAVE')
def _wave_machine(stems):
    lay = add_layer('WAVE_MACHINE', 'Wave Machine', surface='WAVEMACHINE', palette='STEEL', glow=1.0,
                    loc=(0.0, 0.0, 0.0))
    _colours(lay, MX_Accent='#ff4f8b', MX_Hot='#f4f8ff')
    _cam(mode=0, orbit_range=20.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=8.0, orbit_kick=0.0,
         radius=7.6, height=3.0, target_z=1.25, lens=35.0, drift=0.1, shake=0.0, punch=0.01, drop_zoom=0.0)


# ==================================================================================== Harmonograph, on the beat
def _harmono(label, bars, ghost_bars):
    lay = add_layer('HARMONOGRAPH', label, surface='PENLIGHT', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Bars per Figure': bars, 'Beat Draw': 1.0, 'Draw Ease': 0.35, 'Reset Flash': 3.0,
                            'Ghost Grow': 0.4, 'Ghost Bars': ghost_bars})
    _colours(lay, MX_Accent='#ff7a2e', MX_Hot='#fff4e8')
    _cam(mode=0, orbit_range=24.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=0.0,
         radius=6.3, height=1.9, target_z=1.7, lens=38.0, drift=0.12, shake=0.0, punch=0.01, drop_zoom=0.0)


@look('HARMONO_BAR', 'Harmonograph One Bar', 'Harmonograph locked to the bar: a new figure on every downbeat - the '
      'last one flashing and swelling out as it fades - drawn a beat at a time, each beat\'s stretch of line snapping '
      'out over the first third of the beat with a bead at its end, the line as bright as the song was loud when it '
      'was drawn', 'CURVE_NCURVE')
def _harmono_bar(stems):
    _harmono('Harmonograph One Bar', 1.0, 0.25)


@look('HARMONO_2BAR', 'Harmonograph Two Bars', 'Harmonograph locked to two bars: a new figure on every other '
      'downbeat - the last one flashing and swelling out as it fades - drawn a beat at a time, each beat\'s stretch '
      'snapping out over the first third of the beat with a bead at its end', 'CURVE_NCURVE')
def _harmono_2bar(stems):
    _harmono('Harmonograph Two Bars', 2.0, 0.5)


# (each Look: its icon, its camera band and front)
for _k, _icon, _band, _front in (('CLOCKWORK', 'TIME', (-5, 30), 45),
                                 ('PRESS_LINE', 'MOD_BUILD', (0, 40), None),
                                 ('STRANDBEEST', 'MOD_ARMATURE', (0, 40), None),
                                 ('MUSIC_BOX', 'SOUND', (10, 50), None),
                                 ('WAVE_MACHINE', 'MOD_WAVE', (10, 50), None),
                                 ('HARMONO_BAR', 'CURVE_NCURVE', (-5, 30), 60),
                                 ('HARMONO_2BAR', 'CURVE_NCURVE', (-5, 30), 60)):
    if _k in DROPPED:                       # (v50: off the Looks panel; its icon and camera kept for files)
        ICONS[_k] = _icon
    else:
        _mark(_k, _icon)
    CAM_BAND[_k] = _band
    if _front is not None:
        CAM_FRONT[_k] = _front
