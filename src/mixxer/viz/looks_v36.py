"""v36 Looks (round 9: "make each of these screenshots into its own audio reactive preset from cinematic cookie"),
Cinematic Cookie's shots and films, one Look each (groups_v36.py, groups_v36b.py):

  MEMORY_SMEAR   his FRAGMENTS memory: a photo pushed out along its depth, filmed from above its projector, streaked
  MEMORY_SEA     his FRAGMENTS aerial: a sea of open-top rooms, each lit from inside, round dark holes
  MEMORY_SCATTER his abstraction of memories: low-poly furniture floating on the walls of a corridor flown down
  LIGHT_BURST    his THOUGHT EXPERIENCE burst: a blinding light inside rolling smoke over a black mirror floor
"""

from . import groups_v36, groups_v36b, surfaces_v36  # noqa: F401  (the groups and surfaces)
from .layers import CAM_BAND, CAM_FRONT, ICONS, LOOK_GROUPS, STYLES, _cam, add_layer, look
from .looks_v33 import _colours

NEW = []        # the v36 Looks, in panel order

STYLES.update({
    'MEMORY_SMEAR': ('MX MemorySmear', 'Memory Smear', 'A memory photo pulled apart into hanging streaks by the bass, '
                     'crumbling into points on the snare'),
    'MEMORY_SEA': ('MX MemorySea', 'Memory Sea', 'A sea of open-top rooms seen from the air, each lit by its own lamp, '
                   'every hit a ring of light spreading out'),
    'MEMORY_SCATTER': ('MX MemoryScatter', 'Memory Scatter', 'Low-poly furniture floating on the walls of a corridor '
                       'flown down, pushed out on the beat'),
    'LIGHT_BURST': ('MX LightBurst', 'Light Burst', 'A blinding light bursting inside rolling smoke on the kick, over '
                    'a black mirror floor'),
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


@look('MEMORY_SMEAR', 'Memory Smear', 'Cinematic Cookie\'s FRAGMENTS memory (3:49): a family photo - a figure in a '
      'garden, a grey roof, an orange post - pushed out along its depth and filmed from just above the point it is '
      'projected from, so every pulled pixel hangs down as a streak; the bass lifts the camera (the streaks grow, '
      'the memory pulls apart, coming back together in the quiet), the kick pulls the curtains further, the curtains '
      'slide on the beat, the snare crumbles a share into drifting points, dark motes and warm specks hanging in '
      'front (Cinematic Cookie)', 'IMAGE_DATA')
def _memory_smear(stems):
    lay = add_layer('MEMORY_SMEAR', 'Memory Smear', surface='MEMORY', palette='EMBER', glow=1.0,
                    loc=(0.0, -1.5, 1.6),
                    inputs={'Columns': 480, 'Rows': 202, 'Field of View': 58.4, 'Aspect': 2.37, 'Near': 4.0,
                            'Far': 6.5, 'Pull': 2.5, 'Kick Pull': 0.8, 'Curtains': 1.4, 'Streak Width': 2.5,
                            'Curtain Slide': 0.25, 'Lift': 0.35, 'Bass Lift': 0.6, 'Dissolve': 0.0,
                            'Snare Dissolve': 0.35, 'Photo Flash': 0.35, 'Motes': 14, 'Specks': 50, 'Speck Glow': 6.0})
    _colours(lay, MX_Accent='#ffcf7a', MX_Hot='#fff1d6')
    _cam(mode=3, radius=10.0, target_z=1.6, lens=38.6, shake=0.0, punch=0.0)


@look('MEMORY_SEA', 'Memory Sea', 'Cinematic Cookie\'s FRAGMENTS aerial (6:31): a vast sea of tiny open-top rooms '
      'seen from high above, each lit from inside by a warm or white lamp, props inside, clustered round round dark '
      'holes that open with the bass; each room its band, every hit a ring of lamps spreading out across the sea from '
      'the middle (the room d metres out shows the music of d / 160 seconds ago), slid slowly under you (Cinematic '
      'Cookie)', 'LIGHT_AREA')
def _memory_sea(stems):
    lay = add_layer('MEMORY_SEA', 'Memory Sea', surface='SEA', palette='EMBER', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Field': 230.0, 'Spacing': 4.6, 'Hole Scale': 0.008, 'Hole Size': 0.45,
                            'Hole Breath': 0.15, 'Lit Share': 0.85, 'Warm Share': 0.7, 'Light Speed': 160.0,
                            'Hit Glow': 1.6, 'Rest': 0.6, 'Band Glow': 1.2, 'Speed (metres per beat)': 2.0})
    _colours(lay, MX_Accent='#ffb36b', MX_Hot='#fff0d8')
    _cam(mode=2, radius=172.0, height=220.0, target_z=0.0, lens=50.0, drift=3.0, shake=0.0, punch=0.0)


@look('MEMORY_SCATTER', 'Memory Scatter', 'Cinematic Cookie\'s abstraction of memories: low-poly furniture - '
      'chairs, tables, lamps, doors, shelves - floating on the walls of a long corridor of three nested boxes, flown '
      'down, a checker of them pushed out from the walls that moves on every beat (further on the kick), a share of '
      'them glowing faintly with their bands as every hit runs down the corridor (Cinematic Cookie)', 'OUTLINER_OB_GROUP_INSTANCE')
def _memory_scatter(stems):
    lay = add_layer('MEMORY_SCATTER', 'Memory Scatter', surface='COLLAGE', palette='STEEL', glow=1.0,
                    loc=(0.0, 0.0, 0.0),
                    inputs={'Width': 6.0, 'Layers': 3, 'Length': 40.0, 'Near End': -3.0, 'Spacing': 1.05,
                            'Keep': 0.85, 'Prop Scale': 0.5, 'Tumble': 1.0, 'Checker': 1.6, 'Push': 0.5,
                            'Kick Push': 0.35, 'Glow Share': 0.15, 'Light Speed': 30.0, 'Hit Glow': 1.6,
                            'Rest': 0.25, 'Band Glow': 1.0, 'Speed (metres per beat)': 1.5})
    _colours(lay, MX_Accent='#ffb36b', MX_Hot='#fff0d8')
    _cam(mode=3, radius=10.0, target_z=0.0, lens=24.0)


@look('LIGHT_BURST', 'Light Burst', 'Cinematic Cookie\'s THOUGHT EXPERIENCE burst (0:22): a blinding white light '
      'bursting inside rolling grey-blue smoke over a black mirror floor, the thin smoke near it glowing, dust drifting '
      'as bokeh; the burst swelling on the kick and the bass and in the drop, the smoke rolling faster with the bass '
      'and tearing open on the snare (Cinematic Cookie)', 'LIGHT_SUN')
def _light_burst(stems):
    lay = add_layer('LIGHT_BURST', 'Light Burst', surface='BURST', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Light At': (0.0, 30.0, 0.9), 'Burst': 0.3, 'Kick Burst': 0.7, 'Bass Burst': 0.4,
                            'Drop Burst': 0.6, 'Core Size': 6.0, 'Core Glow': 42.0, 'Cards': 11, 'Card Size': 31.0,
                            'Roll': 0.006, 'Bass Roll': 1.0, 'Snare Tear': 0.12, 'Breathe': 0.12, 'Floor': 1.0,
                            'Floor Height': -1.2, 'Dust': 30, 'Dust Glow': 0.7})
    _colours(lay, MX_Accent='#cfe0ff', MX_Hot='#ffffff')
    _cam(mode=3, radius=10.0, target_z=0.0, lens=35.0, shake=0.01)


STYLES.update({
    'LINE_WORLD': ('MX LineWorld', 'Line World', 'A corridor reduced to white lines, twisted round its axis and seen '
                   'through a fisheye, every hit racing down it'),
    'POINT_SCAN': ('MX PointScan', 'Point Scan', 'A bust as fifty thousand dots, the bass flinging a share of them '
                   'into drifting streaks'),
    'WIRE_TANGLE': ('MX WireTangle', 'Wire Tangle', 'Turbulent wires all round the camera seen through a panoramic '
                    'lens, lit by two lights flaring on the hits'),
})


@look('LINE_WORLD', 'Line World', 'Cinematic Cookie\'s DISCONNECTED HEAD line world (5:41): the world reduced to thin '
      'white lines on black - a sci-fi corridor of ribs, window frames, slats and crates, twisted round its axis and '
      'seen through a fisheye (a panoramic lens done in the geometry); every hit a ring of lines racing away down it '
      '(each rib its band), the twist breathing with the bass (Cinematic Cookie)', 'MOD_SIMPLEDEFORM')
def _line_world(stems):
    lay = add_layer('LINE_WORLD', 'Line World', surface='LINEART', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Width': 4.0, 'Height': 3.2, 'Rib Every': 1.1, 'Ribs': 36, 'Near End': -2.0,
                            'Windows': 0.6, 'Crates': 0.5, 'Twist': 640.0, 'Twist Length': 64.0, 'Bass Twist': 0.15,
                            'Roll per Beat': 0.0, 'Line': 0.0045, 'Solid': 1.0, 'Lens': 1, 'Fisheye Lens': 14.0,
                            'Fisheye FOV': 180.0, 'Light Speed': 25.0, 'Hit Glow': 2.0, 'Rest': 0.6,
                            'Band Glow': 0.8, 'Speed (metres per beat)': 1.6})
    _colours(lay, MX_Accent='#e9edf0', MX_Hot='#ffffff')
    _cam(mode=3, radius=10.0, target_z=-0.45, lens=14.0, shake=0.0)


@look('POINT_SCAN', 'Point Scan', 'Cinematic Cookie\'s point cloud: a bust as fifty thousand dots of its own colour '
      '(skin, dark hair, a striped shirt), a share of them flung sideways by a fine noise into drifting streaks where '
      'a slow mask lets them - the bass flinging more of it, the kick further, each snare re-rolling the mask - in '
      'blue fog (Cinematic Cookie)', 'OUTLINER_OB_POINTCLOUD')
def _point_scan(stems):
    lay = add_layer('POINT_SCAN', 'Point Scan', surface='SCANDOTS', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Points': 50000, 'Dot Size': 0.0034, 'Scale': 1.0, 'Stream Share': 0.22,
                            'Bass Share': 0.25, 'Strength': 0.35, 'Kick Fling': 0.6, 'Noise Scale': 60.0,
                            'Mask Scale': 5.0, 'Mask Drift': 0.05, 'Snare Re-roll': 0.4, 'Direction': 0,
                            'Hit Glow': 0.4, 'Rest': 1.0, 'Band Glow': 0.3})
    _colours(lay, MX_Accent='#9fc2ff', MX_Hot='#ffffff')
    _cam(mode=2, radius=1.5, height=0.42, target_z=0.24, lens=50.0, drift=0.08, shake=0.0, punch=0.02)


@look('WIRE_TANGLE', 'Wire Tangle', 'Cinematic Cookie\'s lens-distortion wires and dark sci-fi abstract: bundles of '
      'turbulent wires all round the camera, seen through a panoramic lens (equirectangular: the whole sphere across '
      'the frame), lit only by two coloured lights - one flaring on the kick, one on the snare - the bass twisting '
      'the wires (Cinematic Cookie)', 'STRANDS')
def _wire_tangle(stems):
    lay = add_layer('WIRE_TANGLE', 'Wire Tangle', surface='WIRES', palette='BLOOD', glow=1.0, loc=(0.0, -1.5, 0.0),
                    inputs={'Bundles': 11, 'Wires': 110, 'Segments': 40, 'Wire Length': 4.5, 'Spread': 1.3,
                            'Root Size': 0.3, 'Turbulence': 1.3, 'Turbulence Size': 1.5, 'Flow': 0.08,
                            'Bass Twist': 0.6, 'Spin': 0.02, 'Thickness': 0.003, 'Lens Thin': 0.9, 'Light A': 1.2,
                            'Light B': 1.2, 'Light Reach': 0.9, 'Light Rest': 0.45, 'Wire Glow': 0.02, 'Lens': 2,
                            'Near Clip': 0.2, 'Edge Max': 0.5})
    _colours(lay, MX_Accent='#ff2a1a', MX_Hot='#2f5bff')
    _cam(mode=3, radius=10.0, target_z=0.0, lens=24.0, shake=0.0)


STYLES.update({
    'MOON_SURFACE': ('MX MoonSurface', 'Moon Surface', 'A cratered moon under a low sun, every kick a meteor blooming '
                     'a crater and throwing up dust in slow arcs'),
    'CLOUD_SKY': ('MX CloudSky', 'Volumetric Sky', 'A sunset sky of cloud streaming overhead with the bass, the edges '
                  'burning on the kick'),
    'PAINT_TOWN': ('MX PaintTown', 'Painted Town', 'A painted hillside town, each house\'s arched windows glowing '
                   'with its band, a blue banner rippling with the bass'),
    'VORTEX': ('MX Vortex', 'Particle Vortex', 'A glowing ribbon pinwheel spinning on the beat inside a ball of '
               'triangle confetti thrown out on the kick'),
})


@look('MOON_SURFACE', 'Moon Surface', 'Cinematic Cookie\'s procedural moon (his tutorial, at a tenth of his size): a '
      'plain cratered by three Voronoi layers with his sharp rim profile and a Hetero Terrain noise, black sky, one '
      'low sun; every kick a meteor - a fresh crater blooming where it lands, a flash, its dust thrown up in slow arcs '
      'under the moon\'s gravity (Cinematic Cookie)', 'WORLD_DATA')
def _moon_surface(stems):
    lay = add_layer('MOON_SURFACE', 'Moon Surface', surface='REGOLITH', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Size': 150.0, 'Resolution': 420, 'Depth': 12.88, 'Meteors': 8, 'Threshold': 0.35, 'Spread': 45.0,
                            'Crater Size': 3.5, 'Dust': 90, 'Dust Speed': 4.0, 'Gravity': 1.62, 'Flash': 30.0,
                            'Meteor Size': 0.6, 'Fall Time': 0.5, 'Fall Speed': 45.0, 'Fine Detail': 0.35})
    _colours(lay, MX_Accent='#ffd2a0', MX_Hot='#ffffff')
    _cam(mode=0, radius=118.0, height=128.0, target_z=0.0, lens=50.0, orbit_range=50.0, bars_per_orbit=32.0,
         punch=0.02, shake=0.0)          # (his view from 1.7 km at 50 mm, at a tenth: the crater two thirds of the frame)


@look('CLOUD_SKY', 'Volumetric Sky', 'Cinematic Cookie\'s procedural sky: sheets of cloud cut from his 4D noise by a '
      'hard threshold (his Constant ramp), lit from behind by a low sun - their edges burning, their bodies dark - '
      'streaming overhead faster with the bass, the edges flaring on the kick, more cloud in the drop (Cinematic '
      'Cookie)', 'OUTLINER_DATA_VOLUME')
def _cloud_sky(stems):
    lay = add_layer('CLOUD_SKY', 'Volumetric Sky', surface='CLOUDS', palette='EMBER', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Altitude': 14.0, 'Extent': 520.0, 'Layers': 3, 'Layer Gap': 0.9, 'Cloud Scale': 0.005,
                            'Cover': 0.555, 'Drop Cover': -0.03, 'Sun': (0.0, 1.0, 0.02), 'Flow': 0.6,
                            'Bass Flow': 1.5, 'Boil': 0.02, 'Edge Glow': 1.0, 'Kick Flare': 0.6})
    _colours(lay, MX_Accent='#ffb070', MX_Hot='#fff2d8')
    _cam(mode=1, radius=10.0, height=0.0, target_z=3.6, lens=22.0, drift=0.0, punch=0.0, shake=0.0)   # (his: tilted up, the sun on the frame's foot)


@look('PAINT_TOWN', 'Painted Town', 'Cinematic Cookie\'s 2D art made 3D: a naive-art hillside town of boxy houses '
      'with arched windows and domes, his painting on them with its brush strokes in relief, a blue banner hung '
      'across; each house\'s windows glowing with its band, every hit a wave of window light running out across the '
      'town, the banner rippling with the bass and fluttering on the kick (Cinematic Cookie)', 'BRUSH_DATA')
def _paint_town(stems):
    lay = add_layer('PAINT_TOWN', 'Painted Town', surface='PAINTED', palette='EMBER', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Rows': 7, 'Houses': 12, 'Width': 28.0, 'Row Depth': 3.0, 'Hill': 1.7, 'Domes': 0.22,
                            'Banner': 1.0, 'Banner Height': 7.5, 'Sag': 3.0, 'Ripple': 0.35, 'Light Speed': 14.0,
                            'Hit Glow': 1.6, 'Rest': 0.35, 'Band Glow': 1.2})
    _colours(lay, MX_Accent='#ffb35c', MX_Hot='#fff0cc')
    _cam(mode=1, radius=27.0, height=6.0, target_z=6.2, lens=50.0, drift=0.4, punch=0.02)   # (his frame: all houses)


@look('VORTEX', 'Particle Vortex', 'Cinematic Cookie\'s THOUGHT EXPERIENCE pinwheel (0:52): hooked ribbon blades '
      'glowing white, hot pink, magenta and violet, spinning inside a ball of hollow blue and pink triangles, a '
      'faint purple halo behind; each blade as long as its band, the spin stepping on every beat, the pinwheel '
      'swelling with the bass, the confetti thrown out on the kick (Cinematic Cookie)', 'FORCE_VORTEX')
def _vortex(stems):
    lay = add_layer('VORTEX', 'Particle Vortex', surface='VORTEX', palette='TOXIC', glow=8.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Blades': 7, 'Ribbons': 3, 'Radius': 1.2, 'Curl': 0.2, 'Hook': 2.4, 'Ribbon Width': 0.03,
                            'Twist': 2.5, 'Band Reach': 0.45, 'Grow': 0.85, 'Bass Grow': 0.25, 'Spin per Beat': -0.05,
                            'Spin': -0.04, 'Confetti': 320, 'Spread': 2.1, 'Bias': 0.85, 'Size': 0.06,
                            'Outline': 0.24, 'Kick Throw': 0.45, 'Cloud Spin': 0.06, 'Near Shards': 3, 'Halo': 1.0,
                            'Halo Size': 3.2})
    _colours(lay, MX_Accent='#ff4dc7', MX_Hot='#ffdbf5')
    _cam(mode=1, radius=17.8, height=0.0, target_z=0.0, lens=50.0, drift=0.0, punch=0.03, dof=True, fstop=1.4)


for _a, _k in (('Cinematic Cookie', 'MEMORY_SMEAR'), ('Cinematic Cookie', 'MEMORY_SEA'),
               ('Cinematic Cookie', 'MEMORY_SCATTER'), ('Cinematic Cookie', 'LIGHT_BURST'),
               ('Cinematic Cookie', 'LINE_WORLD'), ('Cinematic Cookie', 'POINT_SCAN'),
               ('Cinematic Cookie', 'WIRE_TANGLE'), ('Cinematic Cookie', 'MOON_SURFACE'),
               ('Cinematic Cookie', 'CLOUD_SKY'), ('Cinematic Cookie', 'PAINT_TOWN'), ('Cinematic Cookie', 'VORTEX')):
    _new(_a, _k)
ICONS.update({'MOON_SURFACE': 'WORLD_DATA', 'CLOUD_SKY': 'OUTLINER_DATA_VOLUME', 'PAINT_TOWN': 'BRUSH_DATA',
              'VORTEX': 'FORCE_VORTEX'})
CAM_BAND.update({'MOON_SURFACE': (-10, 50), 'CLOUD_SKY': (-10, 10), 'PAINT_TOWN': (-10, 30), 'VORTEX': (-10, 30)})
ICONS.update({'LINE_WORLD': 'MOD_SIMPLEDEFORM', 'POINT_SCAN': 'OUTLINER_OB_POINTCLOUD', 'WIRE_TANGLE': 'STRANDS',
              'MEMORY_SMEAR': 'IMAGE_DATA', 'MEMORY_SEA': 'LIGHT_AREA', 'MEMORY_SCATTER': 'OUTLINER_OB_GROUP_INSTANCE',
              'LIGHT_BURST': 'LIGHT_SUN'})
CAM_BAND.update({'MEMORY_SMEAR': (-10, 10), 'MEMORY_SEA': (-10, 40), 'MEMORY_SCATTER': (-10, 10),
                 'LIGHT_BURST': (-10, 10)})
CAM_BAND.update({'LINE_WORLD': (-10, 10), 'POINT_SCAN': (-10, 30), 'WIRE_TANGLE': (-10, 10)})
CAM_FRONT.update({'LINE_WORLD': 20, 'WIRE_TANGLE': 20})
CAM_FRONT.update({'MEMORY_SMEAR': 20, 'MEMORY_SCATTER': 20, 'LIGHT_BURST': 20})
