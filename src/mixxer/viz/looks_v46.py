"""v46 Looks: Song Machines, round 18 ("can u continue making new presets") - four more machines, each a thing the
music plays (groups_v46, surfaces_v46), and a variant of each of the six kept.

  CHLADNI_PLATE Sand on a vibrating plate: every bar the note playing picks the plate's figure and the sand runs into
                its nodal lines; the kick throws it up, the snare jolts it, the hats make it shiver
  TESLA_COIL    A Tesla coil the music plays: arcs struck afresh every frame, a burst on every kick as long as the
                bass is loud, striking the cage on the snare, the hats a fizz of sparks, the voice a corona
  FERRO_SPHERE  (Ferro Bass's variant) Ferrofluid on a ball over its magnet: spikes all over it with the bass, each
                belt on its own band (the lows at the top), every kick a ripple running down from the top
  HIT_GALAXY    (Kick Sunflower's variant) Every hit so far a star of a spiral galaxy: the kicks in the core on the
                golden angle, the snare, the hats, the bass and the voice each an arm, full grown as the song ends
  EVENT_HORIZON A black hole whose accretion disc is the spectrum: each band a ring of gas orbiting at its own speed,
                its lensed halo round the shadow, every kick a flare running out (v47: no jets)
  KINETIC_RAIN  A kinetic sculpture: copper drops hung on wires, raised and lowered into one moving surface - each
                ring on its band of the spectrum, every kick a wave running out, the snare a swirl, the voice a swell
  GLASSWING     (Morpho Wings' variant) Stereo Wings as a glasswing butterfly's: clear glass panes, dark veins
                glowing amber with their band, dark margins with an orange band
  GOLD_INK      (Suminagashi Paper's variant) Suminagashi in gold: gold, silver and copper leaf on black lacquer water
  WAVE_TUNNEL   (Stem Tunnel's variant) Flown through rings drawn by the stems' sound waves: each ring a moment of the
                song, each quarter of it one stem's waveform wrapped round the tunnel
  LASER_KNOTS   (Sound Knots' variant) The stems' knots as a laser show: each figure drawn by a fan of beams across a
                dark hazy room onto a screen, sweeping on the bars, strobing on the hits
"""
from . import groups_v46, surfaces_v46  # noqa: F401  (the v46 groups and surfaces)
from .layers import CAM_BAND, CAM_FRONT, ICONS, LOOK_GROUPS, STYLES, _cam, add_layer, look
from .looks_v33 import TUNNEL_Z, _colours, _knobs  # noqa: F401

NEW = []        # the v46 Song Machines and variants, in panel order
SECTION = 'Song Machines'
# (v47, round 19: dropped on the Song Machines 3 page - off the Looks panel, still there for the files that use them)
DROPPED = ('CHLADNI_PLATE', 'TESLA_COIL', 'HIT_GALAXY')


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


STYLES['WAVE_TUNNEL'] = ('MX WaveTunnel', 'Wave Tunnel', 'A tunnel of rings drawn by the stems\' sound waves: each '
                         'ring a moment of the song, each quarter one stem\'s waveform wrapped round it')
STYLES['LASER_KNOTS'] = ('MX LaserKnots', 'Laser Knots', 'Each stem\'s knot thrown by a laser across a hazy room: its '
                         'phase portrait drawn by a fan of beams onto a screen')
STYLES['FERRO_SPHERE'] = ('MX FerroSphere', 'Ferro Sphere', 'Ferrofluid on a ball: spikes standing up all over it '
                          'with the bass, each belt on its own band, every kick a ripple down from the top')
STYLES['GALAXY'] = ('MX Galaxy', 'Hit Galaxy', 'Every hit so far a star of a spiral galaxy: the kicks in the core, '
                    'the snare, the hats, the bass and the voice each an arm')
STYLES['HORIZON'] = ('MX Horizon', 'Accretion Disc', 'A black hole whose accretion disc is the spectrum: each band a ring '
                     'of gas orbiting at its own speed, its lensed image round the shadow, every kick a flare')
STYLES['KINETIC_RAIN'] = ('MX KineticRain', 'Kinetic Rain', 'A kinetic sculpture: metal drops hung on wires, '
                          'raised and lowered into one moving surface the spectrum draws, every kick a wave')
STYLES['TESLA'] = ('MX Tesla', 'Tesla Coil', 'A Tesla coil the music plays: arcs struck afresh every frame, as many '
                   'as the hits, as long as the bass is loud, striking the cage on the snare')
STYLES['CHLADNI'] = ('MX Chladni', 'Chladni Plate', 'Sand on a vibrating plate: the note playing picks the plate\'s '
                     'figure, the sand runs into its nodal lines, the kick throws it up')


# ==================================================================================== the new machines
@look('CHLADNI_PLATE', 'Chladni Plate', 'Sand on a vibrating plate, as Chladni drew it: a black metal plate driven by '
      'the music, its sand running into the lines where the plate stands still - every bar the note playing (the '
      'synths\' loudest band) picks the plate\'s figure and the sand dances across it into the new one, stars, '
      'diamonds and rings in sand; the kick throws the grains up off the plate, the snare jolts them, the hats make '
      'them shiver, and the plate glows faintly where it shakes hardest as the bass plays', 'MOD_PARTICLES')
def _chladni_plate(stems):
    lay = add_layer('CHLADNI', 'Chladni Plate', surface='CHLADNI', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Grains': 40000, 'Grain Size': 0.006, 'Spread': 0.005, 'Scatter': 0.025,
                            'Form Beats': 1.0})
    _colours(lay, MX_Accent='#ff9a3c', MX_Hot='#ffe2b8')
    _knobs(lay, MX_Plate_Light=0.08)
    _cam(mode=0, orbit_range=360.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=0.0,
         radius=5.6, height=5.4, target_z=-0.2, lens=35.0, drift=0.1, shake=0.0, punch=0.02, drop_zoom=0.0)


@look('TESLA_COIL', 'Tesla Coil', 'A Tesla coil the music plays, as musical coils do: lightning leaping from its toroid '
      'struck afresh every frame - a few arcs crawling out while the bass hums, a burst of them on every kick reaching '
      'as far as the bass is loud, forking as they go, and on the snare most of them striking the ring of posts round '
      'it; the hats a fizz of short sparks, the voice a violet corona round the toroid; the coil wound in copper, a '
      'flash in the toroid lighting the hall on the kick', 'LIGHT_POINT')
def _tesla_coil(stems):
    lay = add_layer('TESLA', 'Tesla Coil', surface='TESLA', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0))
    _colours(lay, MX_Accent='#8f6bff', MX_Hot='#ffffff')
    _cam(mode=0, orbit_range=60.0, bars_per_orbit=16.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=0.0,
         radius=6.2, height=1.9, target_z=1.9, lens=30.0, drift=0.15, shake=0.01, punch=0.03, drop_zoom=0.0)


@look('EVENT_HORIZON', 'Accretion Disc', 'A black hole whose accretion disc is the song\'s spectrum: each band a ring '
      'of hot gas, the lows close in and the highs far out, as bright as its band and orbiting at its own speed as '
      'Kepler has it, the inner rings fastest, streaked along their orbits, the side coming toward you brighter and '
      'bluer; the disc\'s far side bent up over the shadow and under it into a halo facing you, a thin photon ring '
      'round the black; every kick a flare running out through the disc, the stars twinkling with the hats',
      'SHADING_RENDERED')
def _event_horizon(stems):
    # (v47, round 19: "can u remove the blue thing going in center top bottom" - no jets)
    lay = add_layer('HORIZON', 'Accretion Disc', surface='HORIZON', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 1.0),
                    inputs={'Jets': 0.0})
    _colours(lay, MX_Accent='#ff9a3a', MX_Hot='#fff1cf')
    _cam(mode=1, radius=11.0, height=2.5, target_z=1.0, lens=40.0, drift=0.15, shake=0.0, punch=0.02, drop_zoom=0.0)


@look('KINETIC_RAIN', 'Kinetic Rain', 'A kinetic sculpture the music moves, as in the great airport halls: hundreds of '
      'polished copper drops hung from the ceiling on fine wires, each raised and lowered by its winch so together '
      'they make one flowing surface - each ring of drops out from the middle on its own band of the spectrum, the '
      'lows in the middle - every kick a wave running out across them, the snare a turning swirl, the voice lifting '
      'the middle; the drops shining in the gallery\'s light, glinting magenta and cyan on the kick and snare',
      'MOD_INSTANCE')
def _kinetic_rain(stems):
    lay = add_layer('KINETIC_RAIN', 'Kinetic Rain', surface='KINETIC', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0))
    _colours(lay, MX_Accent='#ffb46a', MX_Hot='#fff2dc')
    _cam(mode=0, orbit_range=50.0, bars_per_orbit=16.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=0.0,
         radius=7.0, height=0.9, target_z=2.7, lens=26.0, drift=0.15, shake=0.0, punch=0.02, drop_zoom=0.0)


# ==================================================================================== the six kept, varied
@look('WAVE_TUNNEL', 'Wave Tunnel', 'Stem Tunnel\'s flight through the stems\' sound waves themselves: a tunnel of '
      'rings, each ring a moment of the song and each quarter of it one stem\'s waveform round that moment wrapped '
      'round the tunnel - the drums upper left, the bass lower left, the vocals lower right, the rest upper right - so '
      'a kick is a swell reaching in at you, a held note a regular ripple, a hat a fuzz; the song to come ahead, each '
      'ring flaring as it passes now, the rings on the beat brighter, spiralling past as the tunnel twists',
      'MOD_WAVE')
def _wave_tunnel(stems):
    lay = add_layer('WAVE_TUNNEL', 'Wave Tunnel', surface='KNOTS', palette='STEEL', glow=1.0, loc=(0.0, 0.0, TUNNEL_Z),
                    inputs={'Amplitude': 0.7, 'Gain': 1.6, 'Rings a Second': 16, 'Speed (m/s)': 14.0, 'Front': 5.0,
                            'Seconds Ahead': 3.5, 'Now Glow': 2.0, 'Rest': 0.25, 'Played': 0.15, 'Thickness': 0.016,
                            'Smooth (ms)': 0.5})
    _colours(lay, MX_Accent='#7f9cff', MX_Hot='#ffffff')
    _cam(mode=3, radius=10.0, target_z=TUNNEL_Z, lens=20.0)


@look('LASER_KNOTS', 'Laser Knots', 'Sound Knots as a laser show: each stem\'s waveform drawn as its phase portrait - '
      '(w(t), w(t - d)) over its last few milliseconds - by a fan of beams from its own projector across a dark, hazy '
      'room onto a screen, the four figures side by side in the stems\' colours: a held note a loop, a chord a knot, '
      'the hats a scribble; the fans sweeping across the screen on the bars, each strobing on its stem\'s hits, the '
      'figures fading in light where the beams strike', 'LIGHT_SPOT')
def _laser_knots(stems):
    lay = add_layer('LASER_KNOTS', 'Laser Knots', surface='KNOTS', palette='STEEL', glow=1.0, loc=(0.0, 9.0, 0.0),
                    inputs={'Throw': -15.0, 'Figure Size': 4.5, 'Figure Height': 3.2, 'Spread': 3.0,
                            'Projector Spacing': 2.2, 'Projector Height': 0.6, 'Screen Glow': 0.0, 'Points': 72,
                            'Trails': 1, 'Beam Fade': 0.7, 'Sweep': 1.5})
    _colours(lay, MX_Accent='#7f9cff', MX_Hot='#ffffff')
    _cam(mode=1, radius=7.5, height=1.4, target_z=2.0, lens=24.0, drift=0.15, shake=0.0, punch=0.02, drop_zoom=0.0)


@look('FERRO_SPHERE', 'Ferro Sphere', 'Ferro Bass on a ball, as ferrofluid sculptures are: a black liquid sphere '
      'floating over its magnet, spikes standing up all over it when the bass plays and melting back when it stops - '
      'each belt of spikes round the ball on its own band of the bass\'s spectrum, the low notes at the top and the '
      'higher ones toward the bottom, so the bassline runs up and down it - the ball swelling with the bass, every '
      'kick a ripple running down from the top and the spikes jumping as it passes, turning slowly under the coloured '
      'strip lights that run down every spike', 'SHADING_SOLID')
def _ferro_sphere(stems):
    lay = add_layer('FERRO_SPHERE', 'Ferro Sphere', surface='FERRO', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 1.4),
                    inputs={'Spike Height': 0.22, 'Sharpness': 1.6, 'Threshold': 0.35, 'Stand': 0.0})
    _colours(lay, MX_Accent='#ff7a2a', MX_Hot='#ffe6cc')
    _cam(mode=1, radius=6.6, height=1.7, target_z=1.3, lens=40.0, drift=0.2, shake=0.0, punch=0.02, drop_zoom=0.0)


@look('HIT_GALAXY', 'Hit Galaxy', 'Kick Sunflower grown into a spiral galaxy: every hit of the song so far a star - the '
      'kicks packed into the core on the golden angle as the sunflower\'s florets, and the snare\'s, the hats\', the '
      'bass\'s notes and the voice\'s syllables each along a spiral arm of their own, star n of an arm sqrt(n / all '
      'of its hits) of the way out, so the galaxy is full grown as the song ends; each star flashing white as its hit '
      'lands, the latest still glowing in their arm\'s colour, faint dust strewn along the arms, the core breathing '
      'with the bass as the whole galaxy turns', 'WORLD')
def _hit_galaxy(stems):
    lay = add_layer('GALAXY', 'Hit Galaxy', surface='GALAXY', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0))
    _colours(lay, MX_Accent='#ffd9a0', MX_Hot='#ffffff')
    _cam(mode=0, orbit_range=360.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=0.0,
         radius=6.5, height=6.0, target_z=0.0, lens=32.0, drift=0.1, shake=0.0, punch=0.02, drop_zoom=0.0)


@look('GLASSWING', 'Glasswing', 'Stereo Wings as a glasswing butterfly\'s: wings of clear glass spreading as wide as '
      'the sound is and folding back to a sliver when it goes mono, beating on every kick - the light box shining '
      'through the panes, more reflection than glass where they turn edge-on, a faint violet film on them; the dark '
      'brown veins between the panes glowing amber as their band plays (the lows by the body, the highs at the tips), '
      'the margins at the tips dark, an orange band just inside them, a white mark across', 'MOD_PHYSICS')
def _glasswing(stems):
    lay = add_layer('WINGS', 'Glasswing', surface='GLASSWING', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.3),
                    inputs={'Span': 3.3, 'Height': 2.7, 'Panes Round': 7.0, 'Panes Out': 2.5})
    _colours(lay, MX_Accent='#ffae4a', MX_Hot='#fff1d8')
    _cam(mode=1, radius=6.2, height=0.6, target_z=0.3, lens=34.0, drift=0.2, shake=0.0, punch=0.03, drop_zoom=0.0)


@look('GOLD_INK', 'Gold Ink', 'Suminagashi in gold: gold, silver and copper leaf floating on black lacquer water - the '
      'kick, the snare, the hats and the vocals each touching metal to the water at their own point, every hit a '
      'ring spreading at the speed of the water, so the basin holds the last seconds of the song as nested rings of '
      'gold and silver catching the lamp, marbled by the slow swirl and pulled into lobes by the kick', 'MOD_OCEAN')
def _gold_ink(stems):
    lay = add_layer('INK_POOL', 'Gold Ink', surface='SUMI', palette='GOLD', glow=0.25, loc=(0.0, 0.0, 0.0),
                    inputs={'Size': 15.0, 'Spread': 3.6, 'Ring Width': 0.12, 'Reach': 30.0})
    _colours(lay, MX_Accent='#d9a84a', MX_Hot='#fff0c8', MX_Water='#030304', MX_Ink_1='#d6a645',
             MX_Ink_2='#c8ccd4', MX_Ink_3='#efd9a0', MX_Ink_4='#c0703c')
    _knobs(lay, MX_Ink_Body=1.0, MX_Gloss=1.0, MX_Gilding=1.0)
    _cam(mode=0, orbit_range=360.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=20.0, orbit_kick=0.0,
         radius=2.5, height=15.0, target_z=0.0, lens=32.0, drift=0.1, shake=0.0, punch=0.0, drop_zoom=0.0)


# (each Look: its icon, its camera band and front)
for _k, _icon, _band, _front in (('CHLADNI_PLATE', 'MOD_PARTICLES', (40, 75), None),
                                 ('TESLA_COIL', 'LIGHT_POINT', (0, 25), None),
                                 ('EVENT_HORIZON', 'SHADING_RENDERED', (5, 20), None),
                                 ('KINETIC_RAIN', 'MOD_INSTANCE', (-15, 15), None),
                                 ('WAVE_TUNNEL', 'MOD_WAVE', (-10, 10), 20),
                                 ('LASER_KNOTS', 'LIGHT_SPOT', (0, 25), 40),
                                 ('FERRO_SPHERE', 'SHADING_SOLID', (5, 30), None),
                                 ('HIT_GALAXY', 'WORLD', (35, 70), None),
                                 ('GLASSWING', 'MOD_PHYSICS', (-5, 20), None),
                                 ('GOLD_INK', 'MOD_OCEAN', (40, 80), None)):
    if _k in DROPPED:                       # (v47: off the Looks panel; its icon and camera kept for files)
        ICONS[_k] = _icon
    else:
        _mark(_k, _icon)
    CAM_BAND[_k] = _band
    if _front is not None:
        CAM_FRONT[_k] = _front
