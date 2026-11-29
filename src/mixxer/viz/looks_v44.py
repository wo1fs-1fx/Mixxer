"""v44 Looks (round 16: "great work, can u work on the edits and do another batch of new unique audio reactive
presets").

Two more Fusion Blends, from the user's notes on two they kept:
  DAMASK_TUNNEL  Damask Corners without its turns ("can we do a version without turns"): the damask tunnel straight
  MAKIE_CORNERS  Maki-e Canyon with Ring Corners' turns ("can we make a version like this that has turns?"): the
                 gold-dust canyon whipping round a 90-degree corner on the beat every two bars

Song Machines: each reads a part of the music no Look drew before (groups_v44, surfaces_v44):
  STEP_CITY      The drum pattern as a city: a building for every sixteenth on either side of the street, a row each
                 for the kick, the snare and the hats, as tall as the hit on that step - flown down at a bar every
                 ten metres, the bars to come standing ahead, each step lighting as it plays under you
  TEMPO_ORRERY   (dropped in round 17, kept for the files that use it) The beat clock as an orrery: planets going
                 round once a beat, a bar, a phrase and sixteen bars, each ring lit behind its planet by what played
                 since it last came round - the pattern standing still where it repeats - on an engine-turned dial
  STEM_RANGES    The stems as mountain ranges: Isoline Canyon split into four ranges side by side, drums, bass,
                 vocals and other, each rising with its own stem - the vocals' range rising when the singer comes in
  SUMINAGASHI    Ink floating on dark water: the kick, the snare, the hats and the vocals (a ring a syllable) each
                 dropping ink at their own point, every hit a ring spreading at the speed of the water, marbled
  STEREO_WINGS   The stereo field as leaded glass wings: spread flat when the sound is wide, folded back when it is
                 mono, beating on the kick, the panes lit by their bands and the light behind them by the brightness
"""

from . import groups_v44, surfaces_v44  # noqa: F401  (the v44 groups and surfaces)
from .layers import CAM_BAND, CAM_FRONT, ICONS, LOOK_GROUPS, STYLES, _cam, add_layer, look
from .looks_v33 import TUNNEL_Z, _colours, _knobs, _rings, _sleeve
from .looks_v43 import CANYON, _canyon_cam

NEW = []        # the v44 Song Machines, in panel order
NEW_BLENDS = []  # the v44 Fusion Blends (in the v43 section)
SECTION = 'Song Machines'


def _mark(key, icon, section=SECTION, new=NEW):
    for title, keys in LOOK_GROUPS:
        if title == section:
            if key not in keys:
                keys.append(key)
            break
    else:
        LOOK_GROUPS.append((section, [key]))
    if key not in new:
        new.append(key)
    ICONS[key] = icon


# ==================================================================================== the two Fusion Blends
@look('DAMASK_TUNNEL', 'Damask Tunnel', 'Damask Corners without its turns (round 16: "can we do a version without '
      'turns"): the solid tunnel straight ahead woven as a damask - each ring a pass of the weft and its spectrum the '
      'punched card, so where a band is loud the warp floats along the tunnel (the figure, in pale gold) and where it '
      'is quiet the weft runs round it (the ground, deep violet): the song woven into the cloth as it recedes, a gold '
      'weft every so many passes, every kick and snare a sheen racing away along the threads', 'MOD_SMOOTH')
def _damask_tunnel(stems):
    lay = _rings('Damask Tunnel', {'Show Rings': 0.0, 'Sleeve Cells': 10, 'Rest': 0.8, 'Band Glow': 1.0,
                                   'Hit Glow': 1.4, 'Fade (m)': 26.0, 'Curve': 1.6, 'Speed (rings per beat)': 24.0,
                                   'Corners': 0.0, 'Corner Every (beats)': 0.0})
    _sleeve(lay, 'DAMASK', 'STEEL', glow=0.9, cols={'MX_Accent': '#f2d9a0', 'MX_Hot': '#fff8ea',
                                                     'MX_Weft': '#4a1a80', 'MX_Gold': '#ffb02e'},
            knobs={'MX_Figure': 0.62, 'MX_Back_Light': 0.35})
    _cam(mode=3, radius=10.0, target_z=TUNNEL_Z, lens=10.0)


# (the canyon as Maki-e Canyon has it; its 28 m half-width inside the corner's radius, so the inner wall never folds)
MAKIE_TURNS = dict(CANYON, **{'Corners': 1.0, 'Corner Every (beats)': 8.0, 'Turn Beats': 2.0, 'Corner Radius': 32.0})


@look('MAKIE_CORNERS', 'Maki-e Corners', 'Maki-e Canyon with Ring Corners\' turns (round 16: "can we make a version '
      'like this that has turns?"): flown fast and low down the deep canyon in black lacquer, its contour lines laid '
      'in gold dust - thick along every line and thinning between them - and every two bars, on the beat, the canyon '
      'whipping round a sharp 90-degree corner, the gold walls swinging across as you take it; flakes flashing on '
      'the hits, red lacquer on the heights, the whole canyon jumping on the kick', 'IPO_EASE_IN_OUT')
def _makie_corners(stems):
    lay = add_layer('HOLO_TERRAIN', 'Maki-e Corners', surface='MAKIE', palette='GOLD', glow=1.4,
                    loc=(0.0, 0.0, -1.8), inputs=MAKIE_TURNS)
    _colours(lay, MX_Accent='#ffc35a', MX_Hot='#fff4d6')     # (all of it Maki-e Canyon's: its colours, its camera)
    _canyon_cam()


# ==================================================================================== Song Machines
STYLES['STEP_CITY'] = ('MX StepCity', 'Step City', 'The drum pattern as a city: a building for every sixteenth on '
                       'either side of the street, a row each for the kick, snare and hats, as tall as its hit')
STYLES['ORRERY'] = ('MX Orrery', 'Orrery', 'The beat clock as an orrery: planets round once a beat, a bar, a phrase '
                    'and sixteen bars, each ring lit behind its planet by what played since it came round')
STYLES['INK_POOL'] = ('MX InkPool', 'Ink Pool', 'Ink floating on water: the kick, snare, hats and vocals each dropping '
                      'ink at their own point, every hit a ring spreading at the speed of the water')
STYLES['WINGS'] = ('MX Wings', 'Wings', 'A pair of glass wings spreading as wide as the stereo field, beating on the '
                   'kick, their panes lit by their bands')


@look('STEP_CITY', 'Step City', 'The drum pattern as a city: down either side of the street a building for every '
      'sixteenth of every bar, in three rows - the hats by the street, the snare behind them, the kick tallest '
      'outside - each as tall as the hit on its step, so the skyline is the beat itself, its fills and drops the '
      'gaps and towers in it. Every building is outlined in neon in its row\'s colour - the kick amber, the snare '
      'magenta, the hats cyan - so the bars still to come stand ahead as a dark skyline drawn in light; you fly down '
      'the street at a bar every ten metres, and as each step plays under you its roof flashes white-hot and its '
      'windows light with its band, the street lines marking the beats and the bars', 'HOME')
def _step_city(stems):
    lay = add_layer('STEP_CITY', 'Step City', surface='STEPS', palette='STEEL', glow=1.6, loc=(0.0, 0.0, -1.6),
                    inputs={'Bars Ahead': 16, 'Bars Behind': 2, 'Bar Length': 10.0, 'Street': 3.2,
                            'Front': 3.0, 'Fade (m)': 90.0})
    _colours(lay, MX_Accent='#5f7cff', MX_Hot='#ffffff')
    _cam(mode=1, radius=3.5, height=2.2, target_z=0.0, lens=18.0, drift=0.15, shake=0.02, punch=0.0, drop_zoom=0.0)


@look('TEMPO_ORRERY', 'Tempo Orrery', 'The beat clock as an orrery: four planets on four rings round a sun, each going '
      'round once a beat, once a bar, once a phrase of four bars and once in sixteen bars, so three line up on every '
      'phrase\'s downbeat and all four every sixteen bars; each ring is lit behind its planet by what played since it '
      'last came round - the hats on the beat ring, the kick and snare on the bar ring, the bass\'s hits on the phrase '
      'ring, the vocals on the last - so '
      'the music stands still on its own clock where it repeats and changes where it does; brass rails and arms over '
      'an engine-turned dial, the sun swelling on the bass and flashing on the kick', 'PHYSICS')
def _tempo_orrery(stems):
    lay = add_layer('ORRERY', 'Tempo Orrery', surface='ORRERY', palette='GOLD', glow=2.0, loc=(0.0, 0.0, 0.4),
                    inputs={'Radius': 2.1, 'Ring Gap': 1.5, 'Tilt': 0.0})
    _colours(lay, MX_Accent='#ffc24a', MX_Hot='#fff6e0')
    dial = add_layer('GUILLOCHE_DIAL', 'Tempo Orrery Dial', surface='GUILLOCHE', palette='GOLD', glow=0.6,
                     loc=(0.0, 0.0, 0.0), inputs={'Inner': 0.9, 'Outer': 7.6, 'Depth': 0.0, 'Travel (beats)': 4.0,
                                                  'Burst': 1.0, 'Fade': 0.7, 'Kick': 0.6, 'Band Glow': 0.3})
    _colours(dial, MX_Accent='#2a1f6b', MX_Hot='#ffd890', MX_Enamel_Out='#101a4a', MX_Metal='#6a5a3c')
    _cam(mode=0, orbit_range=360.0, bars_per_orbit=16.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=0.0,
         radius=12.5, height=8.5, target_z=0.0, lens=32.0, drift=0.2, shake=0.0, punch=0.0, drop_zoom=0.0)


STEMS = dict(CANYON, **{'Width': 64.0, 'Stems': 1.0, 'Valley': 5.0, 'Song Height': 8.0, 'Relief': 5.0,
                        'Speed (m/s)': 9.0})


@look('STEM_RANGES', 'Stem Ranges', 'The stems as mountain ranges: Isoline Canyon split into four ranges side by side '
      '- the drums, the bass, the vocals and the rest - each drawn in contour lines of its own colour and rising with '
      'its own stem\'s spectrum along its ridge (the lows on the crest), flown fast and low down the valley between '
      'the bass and the vocals: the vocals\' range rises when the singer comes in and sinks when they stop, the bass '
      'range swells under the drop, the drums\' range jumps with every hit', 'IPO_EASE_IN_OUT')
def _stem_ranges(stems):
    # (Isoline Canyon's lines and glow: its steep walls stack many lines, and fewer a metre and a lower glow keep them
    # from blooming into a white sheet)
    lay = add_layer('HOLO_TERRAIN', 'Stem Ranges', surface='STEMLINES', palette='STEEL', glow=0.9,
                    loc=(0.0, 0.0, -1.8), inputs=STEMS)
    _colours(lay, MX_Accent='#5f7cff', MX_Hot='#ffffff')
    _knobs(lay, MX_Lines=1.3)
    _canyon_cam()


@look('SUMINAGASHI', 'Suminagashi', 'Floating ink, the music dropping it: the kick, the snare, the hats and the vocals '
      'each touch ink to still dark water at their own point in a round basin seen from above, and every hit leaves a '
      'ring spreading from it at the speed of the water - the ring r out is the hit r / speed ago, so the basin holds '
      'the last seconds of the song as nested rings, the hats\' fine and close as a fingerprint, the kick\'s bold, the '
      'voice a ring at every syllable - marbled by the slow swirl of the water and pulled into lobes where a kick hit '
      'as they were laid, the newest lying over the older where they cross', 'MOD_OCEAN')
def _suminagashi(stems):
    lay = add_layer('INK_POOL', 'Suminagashi', surface='SUMI', palette='STEEL', glow=1.3, loc=(0.0, 0.0, 0.0),
                    inputs={'Size': 15.0, 'Spread': 3.6})
    _colours(lay, MX_Accent='#f3e7d0', MX_Hot='#ffffff')
    # (from almost straight above, the basin turning slowly under you - as suminagashi is watched)
    _cam(mode=0, orbit_range=360.0, bars_per_orbit=32.0, orbit_dir=1.0, orbit_offset=20.0, orbit_kick=0.0,
         radius=2.5, height=15.0, target_z=0.0, lens=32.0, drift=0.1, shake=0.0, punch=0.0, drop_zoom=0.0)


@look('STEREO_WINGS', 'Stereo Wings', 'The stereo field as a pair of wings: leaded glass wings, a fore and a hind on '
      'each side like a moth\'s, spreading flat toward you as wide as the sound is wide and folding back to a sliver '
      'when it goes mono, beating back on every kick; the panes radiating from each wing\'s root as a moth\'s veins '
      'do, each lit by its band (the lows by the body, the highs at the tips), the light behind the glass as bright '
      'as the sound is bright', 'MOD_PHYSICS')
def _stereo_wings(stems):
    lay = add_layer('WINGS', 'Stereo Wings', surface='LEADLIGHT', palette='STEEL', glow=1.8, loc=(0.0, 0.0, 0.3),
                    inputs={'Span': 3.3, 'Height': 2.7})
    _colours(lay, MX_Accent='#2ad1ff', MX_Hot='#fff3d6', MX_Red='#ff7a1a', MX_Pale='#ffe08a', MX_Deep='#1a3fd0')
    _knobs(lay, MX_Back_Light=0.25, MX_Band_Light=1.4, MX_Hit_Light=1.2)
    _cam(mode=1, radius=6.2, height=0.6, target_z=0.3, lens=34.0, drift=0.2, shake=0.0, punch=0.03, drop_zoom=0.0)


# (each Look: its icon, its camera band and front)
for _k, _icon, _band, _front in (('DAMASK_TUNNEL', 'MOD_SMOOTH', (-10, 10), 20),
                                 ('MAKIE_CORNERS', 'IPO_EASE_IN_OUT', (0, 25), 30)):
    _mark(_k, _icon, 'Fusion Blends', NEW_BLENDS)          # (after the v43 ten, in their section)
    CAM_BAND[_k] = _band
    CAM_FRONT[_k] = _front
for _k, _icon, _band, _front in (('STEP_CITY', 'HOME', (0, 20), 30), ('STEM_RANGES', 'IPO_EASE_IN_OUT', (0, 25), 30),
                                 ('SUMINAGASHI', 'MOD_OCEAN', (40, 80), None),
                                 ('STEREO_WINGS', 'MOD_PHYSICS', (-5, 20), None)):
    _mark(_k, _icon)
    CAM_BAND[_k] = _band
    if _front is not None:
        CAM_FRONT[_k] = _front
# (v45, round 17: Tempo Orrery dropped on the Song Machines page - off the Looks panel, still there for the files
# that use it)
ICONS['TEMPO_ORRERY'] = 'PHYSICS'
CAM_BAND['TEMPO_ORRERY'] = (40, 70)
DROPPED = ('TEMPO_ORRERY',)
assert TUNNEL_Z is not None
