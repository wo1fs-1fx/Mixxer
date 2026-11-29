"""v35 Looks (round 8: "continue studying new presets we havent adding yet from the artists not fully studied"),
from the artists studied least - Neb Motion and Cinematic Cookie (none of theirs yet), Eduard_ov, Max Hay, XVNI and
CGMatter:

  TESSERACT      Neb Motion's wire tesseract: a glowing hypercube turning through the fourth dimension on the beat
  FUSION_CORE    Neb Motion's sci-fi fusion core: a cage of crackled plates opening like an iris round a plasma core
  HAIR_TUNNEL    Cinematic Cookie's abstract light tunnel: inward hairs twisted by turbulence, a few with glowing tips,
                 raced down toward a white disc
  LED_CATHEDRAL  Eduard_ov's G6: a gothic hall of glowing arches flown toward a giant LED wall, spark fountains
  SHAFT          Max Hay's industrial shaft: flown up past walkways, girders and pipes toward the bright opening
  DUNGEON        XVNI's dungeon walk: a torch-lit vaulted corridor walked on the beat
  HOLO_GLOBE     CGMatter's hologram network globe: a boiling sphere of nodes, edges re-rolled on the beat, HUD rings
"""

from . import groups_v35, surfaces_v26, surfaces_v35  # noqa: F401  (the groups and surfaces)
from .layers import CAM_BAND, CAM_FRONT, ICONS, LOOK_GROUPS, STYLES, _cam, add_layer, look
from .looks_v33 import _colours

NEW = []        # the v35 Looks, in panel order

STYLES.update({
    'TESSERACT': ('MX Tesseract', 'Tesseract', 'A glowing wire hypercube turning through the fourth dimension on the '
                  'beat, each edge its band, the orbs flashing on the hits'),
    'FUSION_CORE': ('MX FusionCore', 'Fusion Core', 'A cage of crackled metal plates opening like an iris on the kick '
                    'round a core of boiling plasma'),
    'HAIR_TUNNEL': ('MX HairTunnel', 'Hair Tunnel', 'A tunnel lined with hairs twisted by turbulence, a few with '
                    'glowing tips, every hit racing down it toward a white disc'),
    'LED_CATHEDRAL': ('MX LEDCathedral', 'LED Cathedral', 'A gothic hall of glowing arches flown toward a giant LED '
                      'wall changing its graphic every bar, sparks on the kick'),
    'SHAFT': ('MX Shaft', 'Industrial Shaft', 'Flown up an endless rusty shaft of walkways and girders, the cage lamps '
              'carrying the music up toward the bright opening'),
    'DUNGEON': ('MX Dungeon', 'Dungeon', 'A torch-lit vaulted stone corridor walked on the beat, the torches flaring '
                'as a hit runs down it'),
    'HOLO_GLOBE': ('MX HoloGlobe', 'Hologram Globe', 'A boiling globe of nodes, its edges re-rolled on the beat, HUD '
                   'rings turning round it, a scan sweeping up it'),
})


def _new(artist, key):
    """The Look in its artist's section of the panel, and in NEW."""
    for title, keys in LOOK_GROUPS:
        if title == artist:
            if key not in keys:
                keys.append(key)
            break
    else:
        LOOK_GROUPS.append((artist, [key]))
    if key not in NEW:
        NEW.append(key)


@look('TESSERACT', 'Tesseract', 'Neb Motion\'s wire tesseract: a glowing hypercube - sixteen orbs and thirty-two '
      'edges - turning through the fourth dimension, its 4D turn stepping on every beat and wrenched further by the '
      'kick, its inner cube swelling out through the outer as it turns; each edge its band, the orbs flashing on the '
      'hits; a second one nested inside turning the other way (Neb Motion)', 'MESH_CUBE')
def _tesseract(stems):
    lay = add_layer('TESSERACT', 'Tesseract', surface='VEIL', palette='STEEL', glow=1.8, loc=(0.0, 0.0, 0.6),
                    inputs={'Size': 0.9, 'Depth (4D)': 4.0, 'Nested': 2, 'Nest Scale': 0.5, 'Turns per Bar': 0.125,
                            'Beat Turn': 0.0625, 'Ease': 4.0, 'Kick Wrench': 0.08, 'Spin': 0.03, 'Hit Glow': 2.0,
                            'Snare Hits': 0.7, 'Rest': 0.5, 'Band Glow': 1.4, 'Curve': 1.8, 'Drop Glow': 0.8,
                            'Orb Size': 0.05, 'Orb Punch': 0.6, 'Thickness': 0.008})
    _colours(lay, MX_Accent='#2fd8ff', MX_Hot='#ffffff')
    _cam(mode=0, radius=9.0, height=1.4, target_z=0.6, lens=40.0, orbit_range=60.0)


@look('FUSION_CORE', 'Fusion Core', 'Neb Motion\'s sci-fi fusion core: a geodesic cage of separate crackled-metal '
      'plates round a glowing core, opening like an iris on the kick and the bass - each plate as far as its band is '
      'loud - turning on the beat, the plates\' rims lit by their bands, the core\'s plasma boiling and breaking into '
      'holes on the snare (Neb Motion)', 'SHADING_WIRE')
def _fusion_core(stems):
    lay = add_layer('FUSION_CORE', 'Fusion Core', surface='FUSION', palette='EMBER', glow=2.5, loc=(0.0, 0.0, 0.6),
                    inputs={'Radius': 1.4, 'Subdivisions': 2, 'Closed': 0.95, 'Open': 0.5, 'Kick Open': 0.7,
                            'Bass Open': 0.5, 'Band Open': 0.6, 'Thickness': 0.05, 'Rim': 0.009, 'Beat Turn': 0.125,
                            'Ease': 3.0, 'Tumble': 0.04, 'Core Radius': 0.6, 'Core Glow': 6.0, 'Core Pulse': 0.12,
                            'Dissolve': 0.35, 'Snare Break': 0.4, 'Hit Glow': 2.4, 'Rest': 0.25, 'Band Glow': 1.6})
    _colours(lay, MX_Accent='#ff7a1a', MX_Hot='#fff1d6')
    _cam(mode=0, radius=8.0, height=1.0, target_z=0.6, lens=45.0, orbit_range=50.0)


@look('HAIR_TUNNEL', 'Hair Tunnel', 'Cinematic Cookie\'s abstract light tunnel: a tube lined with tens of thousands '
      'of inward hairs twisted by turbulence (the bass twisting them more), a random few with glowing tips, raced down '
      'toward the white disc at its end; every hit races down it as a band of lit tips (the tip d metres in shows the '
      'music of d / 45 seconds ago), each tip its band (Cinematic Cookie)', 'STRANDS')
def _hair_tunnel(stems):
    lay = add_layer('HAIR_TUNNEL', 'Hair Tunnel', surface='HAIRLIGHT', palette='STEEL', glow=3.0, loc=(0.0, 0.0, 0.4),
                    inputs={'Hairs': 24000, 'Radius': 2.4, 'Length': 60.0, 'Near End': -2.0, 'Hair Length': 1.0,
                            'Lean': 0.4, 'Turbulence': 0.7, 'Turbulence Size': 1.2, 'Flow': 0.1, 'Bass Twist': 0.6,
                            'Thickness': 0.005, 'Tip Share': 0.08, 'Tip Length': 0.35, 'Hair Glow': 0.6,
                            'Light Speed': 45.0,
                            'Hit Glow': 2.4, 'Rest': 0.5, 'Band Glow': 1.2, 'Disc Glow': 12.0, 'Disc Kick': 0.6,
                            'Speed (metres per beat)': 3.0, 'Ease': 1.0, 'Fade (m)': 45.0})
    _colours(lay, MX_Accent='#3f8cff', MX_Hot='#e8f4ff')
    _cam(mode=3, radius=10.0, target_z=0.4, lens=14.0)


@look('LED_CATHEDRAL', 'LED Cathedral', 'Eduard_ov\'s G6: a gothic hall of pointed arches, their inner outlines '
      'glowing - every hit running down the arches one after another, each outline its bands (lows at the feet, '
      'highs at the apex) - flown slowly toward a giant LED wall of flat graphics (target rings, nested diamonds, '
      'twin rings on the kick and snare, the spectrum as bars, a sun, the waveform) changing every bar, every two '
      'beats in a drop; spark fountains along the stage spraying on the kick, a black mirror floor (Eduard_ov)',
      'SCENE')
def _led_cathedral(stems):
    lay = add_layer('LED_CATHEDRAL', 'LED Cathedral', surface='CATHEDRAL', palette='BLOOD', glow=2.0,
                    loc=(0.0, 0.0, 0.0),
                    inputs={'Span': 8.0, 'Springing': 3.6, 'Pointed': 0.85, 'Arches': 10, 'Spacing': 3.5,
                            'Near End': -2.0, 'Frame': 0.42, 'Inset': 0.32, 'Outline': 0.028, 'Rise In (m)': 4.0,
                            'Screen Width': 9.0, 'Pixels Across': 64, 'Pixels Down': 36, 'Screen Glow': 3.0,
                            'Change Every (beats)': 4.0, 'In the Drop': 2.0, 'Fountains': 4, 'Sparks': 260,
                            'Light Speed': 25.0, 'Hit Glow': 2.2, 'Rest': 0.3, 'Band Glow': 1.2,
                            'Speed (arches per beat)': 0.25, 'Ease': 2.0})
    _colours(lay, MX_Accent='#ff2a1a', MX_Hot='#fff2ea')
    _cam(mode=3, radius=10.0, target_z=1.8, lens=22.0)


@look('SHAFT', 'Industrial Shaft', 'Max Hay\'s industrial shaft: flown up an endless rusty shaft - a walkway round '
      'its walls every level, girders across, pipes up the walls - toward the bright opening at the top, through his '
      'fog; a cage lamp on each wall of every walkway carrying the music up the shaft (the lamps d metres up show the '
      'music of d / 30 seconds ago), each level its band, lighting the rusty panels round them (Max Hay)', 'MOD_ARRAY')
def _shaft(stems):
    lay = add_layer('SHAFT', 'Industrial Shaft', surface='SHAFT', palette='EMBER', glow=2.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Half Width': 3.0, 'Level Height': 4.0, 'Levels': 18, 'Near End': -3.0, 'Walkway': 0.9,
                            'Girder Every': 2, 'Lamp Height': 1.9, 'Lamp Reach': 2.0, 'Lamp Light': 0.6,
                            'Light Speed': 30.0, 'Hit Glow': 2.0, 'Rest': 0.35, 'Band Glow': 1.2,
                            'Opening Glow': 25.0, 'Speed (levels per beat)': 0.5, 'Ease': 1.0})
    _colours(lay, MX_Accent='#ff9a3c', MX_Hot='#fff0d8')
    _cam(mode=3, radius=10.0, target_z=0.0, lens=15.0)


@look('DUNGEON', 'Dungeon', 'XVNI\'s dungeon walk: a torch-lit corridor of stone blocks under a barrel vault, arch '
      'ribs across it, a wet flagstone floor mirroring the flames, walked down a step a beat with the head bobbing; '
      'the torches either side flickering with their bands and flaring one after another as a hit runs down the '
      'corridor, lighting the stone round them (XVNI)', 'LIGHT_POINT')
def _dungeon(stems):
    lay = add_layer('DUNGEON', 'Dungeon', surface='DUNGEON', palette='EMBER', glow=2.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Width': 3.0, 'Wall Height': 2.3, 'Length': 36.0, 'Near End': -2.0, 'Eye Height': 1.6,
                            'Rib Every': 3.0, 'Torch Height': 1.75, 'Bob': 0.035, 'Sway': 0.015, 'Torch Glow': 2.5,
                            'Flicker': 0.35, 'Torch Reach': 2.4, 'Torch Light': 0.8, 'Light Speed': 18.0,
                            'Hit Glow': 1.2, 'Rest': 0.6, 'Band Glow': 0.8, 'Speed (metres per beat)': 1.0,
                            'Ease': 2.5, 'Fade (m)': 30.0})
    _colours(lay, MX_Accent='#ff7a22', MX_Hot='#ffe2a8')
    _cam(mode=3, radius=10.0, target_z=0.0, lens=24.0)


@look('HOLO_GLOBE', 'Hologram Globe', 'CGMatter\'s hologram network globe: a boiling sphere of glowing nodes - each '
      'its band, pushed out as it gets loud - a share of its edges drawn and re-rolled on every beat, dashed HUD rings '
      'turning round it and a faint shell of latitude and longitude, every beat a scan sweeping up the globe as '
      'bright as the kick (CGMatter)', 'WORLD')
def _holo_globe(stems):
    lay = add_layer('HOLO_GLOBE', 'Hologram Globe', surface='VEIL', palette='STEEL', glow=2.5, loc=(0.0, 0.0, 0.6),
                    inputs={'Radius': 1.3, 'Subdivisions': 3, 'Boil': 0.07, 'Boil Speed': 0.4, 'Band Push': 0.12,
                            'Kick Pulse': 0.05, 'Spin': 0.06, 'Edge Share': 0.4, 'Re-roll Every (beats)': 1.0,
                            'Node Size': 0.016, 'Node Punch': 1.5, 'Line': 0.0035, 'Rings': 3, 'Ring Radius': 1.3,
                            'Dashes': 40, 'Ring Spin': 0.25, 'Shell': 1.0, 'Scan Time': 0.45, 'Scan Glow': 3.0,
                            'Hit Glow': 1.4, 'Rest': 0.35, 'Band Glow': 1.4})
    _colours(lay, MX_Accent='#22d3ff', MX_Hot='#e6fdff')
    _cam(mode=0, radius=8.5, height=1.2, target_z=0.6, lens=40.0, orbit_range=70.0)


_new('Neb Motion', 'TESSERACT')
_new('Neb Motion', 'FUSION_CORE')
_new('Cinematic Cookie', 'HAIR_TUNNEL')
_new('Eduard_ov', 'LED_CATHEDRAL')
_new('Max Hay', 'SHAFT')
_new('XVNI', 'DUNGEON')
_new('CGMatter', 'HOLO_GLOBE')
ICONS.update({'TESSERACT': 'MESH_CUBE', 'FUSION_CORE': 'SHADING_WIRE', 'HAIR_TUNNEL': 'STRANDS',
              'LED_CATHEDRAL': 'SCENE', 'SHAFT': 'MOD_ARRAY', 'DUNGEON': 'LIGHT_POINT', 'HOLO_GLOBE': 'WORLD'})
CAM_BAND.update({'TESSERACT': (-10, 40), 'FUSION_CORE': (-10, 40), 'HAIR_TUNNEL': (-10, 10),
                 'LED_CATHEDRAL': (-10, 10), 'SHAFT': (-10, 10), 'DUNGEON': (-10, 10), 'HOLO_GLOBE': (-10, 40)})
CAM_FRONT.update({'HAIR_TUNNEL': 20, 'LED_CATHEDRAL': 20, 'SHAFT': 20, 'DUNGEON': 20})
