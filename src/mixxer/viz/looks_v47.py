"""v47 Looks: Song Machines, round 19 ("can u continue building out new unique audio reactive presets") - four
machines locked to the beat grid (groups_v47, surfaces_v47), and two beat-synced variants each of Laser Knots and Ferro
Sphere (their v47 Beat panels in groups_v46: "can we try to make some more variants that are more synced to the beat").

  PENDULUM_WAVE  A pendulum wave on the phrase: each pendulum a swing a phrase more than the last, drifting into
                 travelling waves and snakes, all lining up again on the phrase's downbeat; bobs lit by their bands
  PIPE_DREAM     A ball machine the song plays: a ball thrown for every hit, landing exactly on it - the kick drum,
                 the snare, the hi-hat, the marimba bar of the bass's note - each flashing as it lands
  BEAT_CUBE      A cube puzzle turning a slice on every beat, scrambling and solving itself every two bars
  SPEAKER_WALL   A wall of speakers: the subs pumping on every kick, the mids with the voice, rings of light on the
                 beat, dust blown off the subs on every kick
  BEAT_LASERS    (Laser Knots' variant) The fans jumping to a new angle on every beat, flashing on it, chasing round
                 the four projectors through the bar
  KNOT_TURNS     (Laser Knots' variant) The four knots turning a quarter on every beat, eased onto it, the second and
                 fourth the other way, flashing on the beat
  PULSE_SPHERE   (Ferro Sphere's variant) Every spike standing up on every beat and melting back before the next,
                 the downbeat tallest, the ball snapping round a sixteenth of a turn each beat
  CLOCK_SPHERE   (Ferro Sphere's variant) A hand of spikes standing up pole to pole and stepping round the ball
                 once a bar, a step every sixteenth, its spikes falling back behind it
"""
from . import groups_v47, surfaces_v47  # noqa: F401  (the v47 groups and surfaces)
from .layers import CAM_BAND, CAM_FRONT, ICONS, LOOK_GROUPS, STYLES, _cam, add_layer, look
from .looks_v33 import _colours, _knobs  # noqa: F401

NEW = []        # the v47 Song Machines and variants, in panel order
SECTION = 'Song Machines'
DROPPED = ('PIPE_DREAM', 'SPEAKER_WALL')    # (v48: dropped on the Song Machines 4 page - off the Looks panel)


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


STYLES['PENDULUM_WAVE'] = ('MX PendulumWave', 'Pendulum Wave', 'A pendulum wave on the phrase: each pendulum a swing '
                           'a phrase more than the last, so they drift into waves and line up again on its downbeat')
STYLES['PIPE_DREAM'] = ('MX PipeDream', 'Pipe Dream', 'A ball machine: a ball thrown for every hit, landing on its '
                        'drum or marimba bar exactly as it sounds')
STYLES['BEAT_CUBE'] = ('MX BeatCube', 'Beat Cube', 'A cube puzzle turning a slice a beat, scrambling and solving '
                       'itself every few bars')
STYLES['SPEAKER_WALL'] = ('MX SpeakerWall', 'Speaker Wall', 'A wall of speakers: the cones pumping with their stems, '
                          'rings of light on the beat, dust blown off the subs on the kick')


# ==================================================================================== the new machines
@look('PENDULUM_WAVE', 'Pendulum Wave', 'A pendulum wave locked to the song\'s phrases, hanging in the dark: sixteen '
      'glowing steel bobs in a level row, each on fine strings running up out of sight, each making one swing more '
      'each eight bars than the one before, so they drift out of step into travelling waves, snakes and braids and '
      'come back into one line on the phrase\'s downbeat - two rows half way, four groups at the quarters. Every beat '
      'a flash through the row, the downbeat brightest, the bobs swinging through the bottom as it lands flaring, '
      'the swing itself pushed on each beat; each bob lit by its band of the spectrum, trailing light along its arc',
      'PHYSICS')
def _pendulum_wave(stems):
    # (v48, round 20: "can we sync a bit more to beat ... is it possible to have the balls hanging from something we
    # cant see on screen? to make it more of a transparent/black background?" - level, hung from out of shot, no
    # frame or floor, in the Void room; flashing and pushed on the beat)
    lay = add_layer('PENDULUM_WAVE', 'Pendulum Wave', surface='PENDULUM', palette='STEEL', glow=1.0,
                    loc=(0.0, 0.0, 0.0),
                    inputs={'Frame': False, 'Floor': False, 'Level': 1.0, 'Bob Height': 1.4, 'Longest': 7.0,
                            'Equal Swing': 1.0, 'Swing': 0.16, 'Pass Glow': 0.2, 'Beat Flash': 0.9,
                            'Flash Decay': 4.5, 'Downbeat': 0.6, 'Pass on Beat': 1.8, 'Beat Push': 0.35,
                            'Trails': 6, 'Trail Glow': 0.4})
    _colours(lay, MX_Accent='#ff8a3c', MX_Hot='#fff4e4')
    _knobs(lay, MX_Trail_Fade=1.0)
    _cam(mode=0, orbit_range=12.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=18.0, orbit_kick=0.0,
         radius=10.0, height=2.6, target_z=1.45, lens=50.0, drift=0.12, shake=0.0, punch=0.01, drop_zoom=0.0)


@look('PIPE_DREAM', 'Pipe Dream', 'A ball machine the song plays, after Animusic\'s: a bank of copper pipes at the '
      'back throws a chrome ball for every hit, each timed back from its hit so it lands exactly as the hit sounds - '
      'the kick\'s on the big drum in the middle, the snare\'s on the right, the hats\' on the hi-hat on the left, '
      'the bass\'s notes each on the marimba bar of its note across the front - the drum head or bar flashing in its '
      'colour as the ball lands, the ball bouncing off and fading, the pipe\'s mouth flashing as it throws, every '
      'ball trailing light in its instrument\'s colour', 'MOD_PHYSICS')
def _pipe_dream(stems):
    lay = add_layer('PIPE_DREAM', 'Pipe Dream', surface='PIPEDREAM', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0))
    _colours(lay, MX_Accent='#ffb45a', MX_Hot='#fff6e8')
    _cam(mode=0, orbit_range=20.0, bars_per_orbit=16.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=0.0,
         radius=7.4, height=3.5, target_z=1.0, lens=30.0, drift=0.12, shake=0.0, punch=0.01, drop_zoom=0.0)


@look('BEAT_CUBE', 'Beat Cube', 'A cube puzzle that plays the beat: on every beat one slice of it snaps round a '
      'quarter, at full speed from the beat and settling - for four beats the moves scramble it, then the same four '
      'undone in reverse solve it again, so it comes back whole every other bar and flashes as it does; its stickers '
      'lit from within by the band of the height they are at (the lows at the bottom), flashing as each turn starts, '
      'the turning slice brighter, the cubelets parting a little on the kick as the whole cube turns slowly, leaning '
      'toward you', 'MESH_CUBE')
def _beat_cube(stems):
    # (v48, round 20: "may already be on beat but looks slightly off beat" - each turn starting at full speed on the
    # beat and settling over its first fifth, the stickers flashing as it starts)
    lay = add_layer('BEAT_CUBE', 'Beat Cube', surface='BEATCUBE', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Snap': 1.0, 'Ease': 0.4, 'Beat Flash': 0.35, 'Flash Decay': 6.0})
    _colours(lay, MX_Accent='#ffffff', MX_Hot='#ffffff')
    _cam(mode=1, radius=6.8, height=2.4, target_z=1.5, lens=40.0, drift=0.15, shake=0.0, punch=0.02, drop_zoom=0.0)


@look('SPEAKER_WALL', 'Speaker Wall', 'A wall of speaker cabinets the music plays: a row of subs at the bottom, '
      'each cone thrown out on every kick and held out with the bass, the mids\' pairs of cones above them, one on '
      'the voice and one on the rest, fluttering as they play, the horns\' domes on top on the hats; a ring of light '
      'round every cone flashing on the beat, brighter on the downbeat, and every kick blowing a puff of dust off '
      'the subs that drifts out into the light and fades', 'SPEAKER')
def _speaker_wall(stems):
    lay = add_layer('SPEAKER_WALL', 'Speaker Wall', surface='SPEAKER', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0))
    _colours(lay, MX_Accent='#ffd2a0', MX_Hot='#ffffff')
    _cam(mode=0, orbit_range=14.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=-44.0, orbit_kick=0.0,
         radius=6.2, height=1.0, target_z=1.15, lens=28.0, drift=0.12, shake=0.0, punch=0.03, drop_zoom=0.0)


# ==================================================================================== the beat variants
_LASERS = {'Throw': -15.0, 'Figure Size': 4.5, 'Figure Height': 3.2, 'Spread': 3.0, 'Projector Spacing': 2.2,
           'Projector Height': 0.6, 'Screen Glow': 0.0, 'Points': 72, 'Trails': 1, 'Beam Fade': 0.7}


@look('BEAT_LASERS', 'Beat Lasers', 'Laser Knots locked to the beat: each projector\'s fan of beams jumps to a new '
      'angle on every beat - its figure thrown to a new place on the room\'s far wall, eased in over the first tenth '
      'of the beat - and flashes on it, fading before the next, the bar\'s downbeat brightest; the four projectors '
      'chasing through the bar, a beat each from left to right, the others dimmed; each figure still its stem\'s '
      'waveform drawn as a knot, strobing on its hits', 'LIGHT_SPOT')
def _beat_lasers(stems):
    lay = add_layer('LASER_KNOTS', 'Beat Lasers', surface='KNOTS', palette='STEEL', glow=1.0, loc=(0.0, 9.0, 0.0),
                    inputs=dict(_LASERS, **{'Sweep': 2.4, 'Beat Flash': 0.8, 'Flash Decay': 3.5, 'Downbeat': 0.6,
                                            'Step Sweep': 1.0, 'Chase': 0.65, 'Step Ease': 0.1}))
    _colours(lay, MX_Accent='#7f9cff', MX_Hot='#ffffff')
    _cam(mode=1, radius=7.5, height=1.4, target_z=2.0, lens=24.0, drift=0.15, shake=0.0, punch=0.03, drop_zoom=0.0)


@look('KNOT_TURNS', 'Knot Turns', 'Laser Knots turning on the beat: the four figures - each stem\'s waveform drawn '
      'as a knot by its fan of beams - turning a quarter on every beat, eased onto it over the first third, the '
      'drums\' and the vocals\' one way and the bass\'s and the rest\'s the other, the fans swinging round with them; '
      'every beat a flash fading before the next, the bar\'s downbeat brightest, the fans still sweeping slowly over '
      'the bars', 'LIGHT_SPOT')
def _knot_turns(stems):
    lay = add_layer('LASER_KNOTS', 'Knot Turns', surface='KNOTS', palette='STEEL', glow=1.0, loc=(0.0, 9.0, 0.0),
                    inputs=dict(_LASERS, **{'Sweep': 1.2, 'Beat Flash': 0.45, 'Flash Decay': 3.0, 'Downbeat': 0.5,
                                            'Spin per Beat': 0.25, 'Step Ease': 0.32}))
    _colours(lay, MX_Accent='#ff7ad1', MX_Hot='#ffffff')
    _cam(mode=1, radius=7.5, height=1.4, target_z=2.0, lens=24.0, drift=0.15, shake=0.0, punch=0.02, drop_zoom=0.0)


_FERRO = {'Spike Height': 0.22, 'Sharpness': 1.6, 'Threshold': 0.35, 'Stand': 0.0}


@look('PULSE_SPHERE', 'Pulse Sphere', 'Ferro Sphere pumping on the beat: on every beat every spike on the ball stands '
      'up at once and melts back before the next, the bar\'s downbeat tallest, as much as the drums are loud - '
      'the bassline\'s belts of spikes still rising and falling over it, every kick\'s ripple running down from the '
      'top - and the ball snapping round a sixteenth of a turn on every beat under the strip lights', 'SHADING_SOLID')
def _pulse_sphere(stems):
    lay = add_layer('FERRO_SPHERE', 'Pulse Sphere', surface='FERRO', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 1.4),
                    inputs=dict(_FERRO, **{'Spin': 0.0, 'Beat Pulse': 0.9, 'Pulse Decay': 5.5, 'Downbeat': 0.7,
                                           'Pulse Follows': 0.45, 'Step Spin': 0.0625, 'Step Ease': 0.2}))
    _colours(lay, MX_Accent='#ff7a2a', MX_Hot='#ffe6cc')
    _cam(mode=1, radius=6.6, height=1.7, target_z=1.3, lens=40.0, drift=0.2, shake=0.0, punch=0.03, drop_zoom=0.0)


@look('CLOCK_SPHERE', 'Clock Sphere', 'Ferro Sphere keeping time: a hand of spikes standing up from pole to pole and '
      'stepping round the ball once a bar, a step every sixteenth note, its spikes falling back behind it as it goes '
      '- the downbeat back at the front - over the bassline\'s belts of spikes, every kick\'s ripple running down '
      'from the top, the ball itself held still so the hand keeps the bar', 'SHADING_SOLID')
def _clock_sphere(stems):
    lay = add_layer('FERRO_SPHERE', 'Clock Sphere', surface='FERRO', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 1.4),
                    inputs=dict(_FERRO, **{'Spin': 0.0, 'Threshold': 0.95, 'Spectrum': 0.7, 'Clock Hand': 2.4,
                                           'Hand Steps': 16,
                                           'Hand Width': 0.3, 'Hand Trail': 0.1, 'Beat Pulse': 0.25,
                                           'Pulse Decay': 7.0}))
    _colours(lay, MX_Accent='#4ad0ff', MX_Hot='#e8f8ff')
    _cam(mode=1, radius=7.4, height=4.0, target_z=1.35, lens=38.0, drift=0.2, shake=0.0, punch=0.02, drop_zoom=0.0)


# (each Look: its icon, its camera band and front)
for _k, _icon, _band, _front in (('PENDULUM_WAVE', 'PHYSICS', (5, 35), None),
                                 ('PIPE_DREAM', 'MOD_PHYSICS', (15, 45), 50),
                                 ('BEAT_CUBE', 'MESH_CUBE', (10, 45), None),
                                 ('SPEAKER_WALL', 'SPEAKER', (-5, 25), 50),
                                 ('BEAT_LASERS', 'LIGHT_SPOT', (0, 25), 40),
                                 ('KNOT_TURNS', 'LIGHT_SPOT', (0, 25), 40),
                                 ('PULSE_SPHERE', 'SHADING_SOLID', (5, 30), None),
                                 ('CLOCK_SPHERE', 'SHADING_SOLID', (5, 35), None)):
    if _k in DROPPED:                       # (v48: off the Looks panel; its icon and camera kept for files)
        ICONS[_k] = _icon
    else:
        _mark(_k, _icon)
    CAM_BAND[_k] = _band
    if _front is not None:
        CAM_FRONT[_k] = _front
