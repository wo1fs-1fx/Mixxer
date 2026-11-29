"""v37 Looks (round 10 on the review page, and "can u do the same thing but with these bad normal presets"):

  CLOUD_LIGHT    MTR's lightning with the bolts left out - only their light, flashing inside the cloud where each
                 would strike (round 10: "can we just have light in the clouds no bolts or particles")
  ... and Bad Normals' shots, one Look each (groups_v37.py).
"""

from . import groups_v37, surfaces_v37  # noqa: F401  (the groups, the surfaces)
from .layers import CAM_BAND, CAM_FRONT, ICONS, LOOK_GROUPS, STYLES, _cam, add_layer, look  # noqa: F401
from .looks_v33 import _colours  # noqa: F401

NEW = []        # the v37 Looks, in panel order

STYLES.update({
    'CLOUD_LIGHT': ('MX LightningTree', 'Cloud Light', 'Light flashing inside the clouds on the hits, where the '
                    'lightning would strike - no bolts'),
    'KALEIDO_CITY': ('MX KaleidoCity', 'Kaleido City', 'A city of stone - or monkeys - copied round the middle into '
                     'a rosette, flowing out through it on the beat, its windows lit by the bands'),
    'JULIA_4D': ('MX Julia4D', '4D Julia', 'A 4D quaternion Julia fractal morphing as the constant drifts with the '
                 'bass and the slice slides through the 4th dimension on the beat'),
    'SDF_MORPH': ('MX SdfMorph', 'SDF Morph', 'One shape melting into another through their distance fields, a '
                  'sweep there and back every few bars, puffed by the kick'),
    'LAYERED_TYPE': ('MX LayeredType', 'Layered Type', 'Text over dozens of bigger coloured copies of itself, the '
                     'stack opening on the bass and the kick'),
    'TEXT_TRAIL': ('MX TextTrail', 'Text Trail', 'Letters flying round on rainbow trails of themselves, stepping on '
                   'with the beat'),
    'GRADIENT_ART': ('MX GradientArt', 'Gradient Art', 'Columns of capsules of gradient light, each seam sliding with '
                     'its band'),
    'GLASS_FLOWER': ('MX GlassFlower', 'Glass Flower', 'A glass flower glowing from its heart, beating with the kick, '
                     'opening with the bass'),
    'HOLO_PROJECTOR': ('MX HoloProjector', 'Projector Hologram', 'A picture thrown through the air as slices of '
                       'light, glitching on the snare, flickering on the kick'),
    'SHOCK_VOLUME': ('MX ShockVolume', 'Shockwave', 'Twisted domes of light swelling out over the ground, one a beat, '
                     'as strong as its kick'),
    'SYMBIOTE': ('MX Symbiote', 'Symbiote', 'Black goo tentacles reaching from one shape to another, thrown out on the '
                 'kick'),
    'PIXEL_HAND': ('MX PixelSort', 'Pixel Sort Hand', 'A white stone hand melting down into sorted streaks of its own '
                   'colour, as long as their bands are loud'),
})


def _mark(artist, key):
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


@look('CLOUD_LIGHT', 'Cloud Light', 'MTR Animation\'s lightning with the bolts left out (round 10: "can we just have '
      'light in the clouds no bolts or particles"): every kick and snare a light flashing inside the cloud where a '
      'bolt would strike - its three return strokes flickering, or one soft swell - somewhere new each time (MTR '
      'Animation; the cloud is the rig\'s)', 'LIGHT_SUN')
def _cloud_light(stems):
    add_layer('CLOUD_LIGHT', 'Cloud Light', surface='VEIL', palette='STEEL', glow=3.5, loc=(0.0, 0.0, -1.6),
              inputs={'Bolts': False, 'Strike On Hits': 1.0, 'Trees': 6, 'Tree Spacing': 3.5, 'Height': 10.5,
                      'Drift': 3.0, 'Flash (s)': 0.25, 'Light At': 0.15, 'Hit Glow': 2.0, 'Snare Hits': 0.8,
                      'Rest': 0.5, 'Return Flash': 3.0})
    _cam(mode=1, radius=13.0, height=0.6, target_z=4.0, lens=24.0)


_mark('MTR Animation', 'CLOUD_LIGHT')
ICONS.update({'CLOUD_LIGHT': 'LIGHT_SUN'})
CAM_BAND.update({'CLOUD_LIGHT': (-10, 30)})


def _set_obj(lay, name, ob):
    from .layers import set_input, viz_mod
    try:
        set_input(viz_mod(lay), name, ob)
    except Exception as e:
        print('Mixxer %s: %s' % (name, e))


# ------------------------------------------------------------------------------------ Bad Normals
@look('KALEIDO_CITY', 'Kaleido City', 'Bad Normals\' 3D kaleidoscope: a city of stone blocks and onion-domed towers - '
      'or a few monkeys - copied round the middle, each copy cut to its own wedge so they join into one rosette, '
      'flowing out through the wedges on the beat so it blooms, turning a step on each beat, folded further by the '
      'bass, pulsing on the kick, every block\'s windows lit by its band (Bad Normals)', 'MOD_MIRROR')
def _kaleido_city(stems):
    from . import bakes_v37
    lay = add_layer('KALEIDO_CITY', 'Kaleido City', surface='KALEIDO', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Copies': 6, 'Pieces': 0, 'Radius': 3.0, 'Blocks': 380, 'Towers': 0.22, 'Height': 0.9,
                            'Flow': 0.12, 'Beat Turn': 0.25, 'Bass Fold': 0.25, 'Kick Pulse': 0.05,
                            'Windows': 0.4})
    _set_obj(lay, 'Piece Object', bakes_v37.suzanne())
    _colours(lay, MX_Accent='#ffd9a0', MX_Hot='#ffffff')
    _cam(mode=0, radius=1.0, height=14.0, target_z=0.0, lens=35.0, orbit_range=0.0, drift=0.0)


@look('JULIA_4D', '4D Julia', 'Bad Normals\' 4D quaternion Julia fractal (his c = 0, 0.73, 0; 9 iterations): the set '
      'sampled into a grid and meshed, his AO into black and white bands - the constant drifting round a slow loop '
      'and pushed by the bass so the set morphs, the slice sliding through the 4th dimension on the beat, the kick '
      'swelling it (Bad Normals)', 'OUTLINER_OB_META')
def _julia_4d(stems):
    lay = add_layer('JULIA_4D', '4D Julia', surface='JULIA', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 1.0),
                    inputs={'Resolution': 128, 'Size': 1.5, 'Iterations': 9, 'C': (0.0, 0.73, 0.0), 'Drift': 0.05,
                            'Bass Morph': 0.06, 'Beat Slice': 0.04, 'Kick Swell': 0.06})
    _colours(lay, MX_Accent='#ffffff', MX_Hot='#ffffff')
    _cam(mode=0, radius=2.7, height=2.0, target_z=1.0, lens=20.0, orbit_range=60.0, bars_per_orbit=16.0)


@look('SDF_MORPH', 'SDF Morph', 'Bad Normals\' "morph anything into anything": a hand melting into Suzanne through '
      'their distance fields - his marble on the hand, his metal on the monkey, mixed where they meet - a sweep there '
      'and back every four bars, the kick puffing it, the bass wobbling its skin; any two objects of yours (Bad '
      'Normals)', 'MOD_REMESH')
def _sdf_morph(stems):
    from . import bakes_v37
    lay = add_layer('SDF_MORPH', 'SDF Morph', surface='MORPH', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 1.0),
                    inputs={'Size A': 1.8, 'Size B': 0.769, 'Voxel Size': 0.045, 'Box': 1.7, 'Morph': 0.05,
                            'Morph Bars': 4.0, 'Sweep': 0.85, 'Kick Puff': 0.03, 'Bass Wobble': 0.03})
    _set_obj(lay, 'Shape A', bakes_v37.hand_up())
    _set_obj(lay, 'Shape B', bakes_v37.suzanne())
    _colours(lay, MX_Accent='#ffd2a0', MX_Hot='#ffffff')
    _cam(mode=0, radius=9.4, height=1.2, target_z=1.0, lens=50.0, orbit_range=40.0, bars_per_orbit=16.0)


for _k in ('KALEIDO_CITY', 'JULIA_4D', 'SDF_MORPH'):
    _mark('Bad Normals', _k)
ICONS.update({'KALEIDO_CITY': 'MOD_MIRROR', 'JULIA_4D': 'OUTLINER_OB_META', 'SDF_MORPH': 'MOD_REMESH'})
CAM_BAND.update({'KALEIDO_CITY': (60, 90), 'JULIA_4D': (10, 50), 'SDF_MORPH': (-5, 25)})


@look('LAYERED_TYPE', 'Layered Type', 'Bad Normals\' layered type: the text over dozens of copies of itself, each a '
      'little bigger and lower and its own colour, so from above it wears rims of colour - the bass and the kick '
      'opening the stack from the top down, the quiet closing it, each layer wiggling, each rim glowing with its band '
      '(type your own text: Text) (Bad Normals)', 'OUTLINER_OB_FONT')
def _layered_type(stems):
    lay = add_layer('LAYERED_TYPE', 'Layered Type', surface='LAYERS', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Text': '52', 'Size': 1.6, 'Layers': 65, 'Step': 0.025, 'Spread': 0.6, 'Open': 0.5,
                            'Bass Open': 0.5, 'Kick Open': 0.35, 'Wiggle': 0.05})
    _colours(lay, MX_Accent='#ffffff', MX_Hot='#ffffff')
    f = _heavy_font()                               # (v38: his heavy display face, when this Mac has one)
    if f is not None:
        _set_obj(lay, 'Font', f)
    _cam(mode=0, radius=0.3, height=7.5, target_z=0.0, lens=85.0, orbit_range=0.0, drift=0.0)


HEAVY_FONTS = ('/System/Library/Fonts/Supplemental/Arial Black.ttf', '/Library/Fonts/Arial Black.ttf',
               '/System/Library/Fonts/Supplemental/Impact.ttf', 'C:/Windows/Fonts/ariblk.ttf')


def _heavy_font():
    """A heavy display face from the system (his layered type's look), read once; None when there is none."""
    import os
    import bpy
    for path in HEAVY_FONTS:
        if os.path.exists(path):
            try:
                return bpy.data.fonts.load(path, check_existing=True)
            except RuntimeError:
                continue
    return None


@look('TEXT_TRAIL', 'Text Trail', 'Bad Normals\' text trails: each letter flying round a figure of eight on a trail of '
      'copies of itself, round his rainbow - blue at the tail, red at the head, the letter itself white - fading out '
      'toward the tail, stepping on with the beat; the bass drawing the trails out, the kick popping the heads (type '
      'your own text: Text) (Bad Normals)', 'OUTLINER_OB_FONT')
def _text_trail(stems):
    lay = add_layer('TEXT_TRAIL', 'Text Trail', surface='TRAIL', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Text': 'COOL', 'Size': 0.8, 'Copies': 160, 'Trail Length': 0.2, 'Gap': 0.085,
                            'Width': 6.0, 'Height': 3.4, 'Laps per Bar': 0.25, 'Kick Pop': 0.35})
    _colours(lay, MX_Accent='#ffffff', MX_Hot='#ffffff')
    _cam(mode=0, radius=0.3, height=14.0, target_z=0.0, lens=55.0, orbit_range=0.0, drift=0.0)


@look('GRADIENT_ART', 'Gradient Art', 'Bad Normals\' 2D-looking gradient art: eight columns of two capsules end to '
      'end, each glowing with a gradient of its two colours bent round its curve, seen from straight above on black - '
      'each column\'s seam sliding with its band, the kick shoving them all (Bad Normals)', 'MESH_CAPSULE')
def _gradient_art(stems):
    lay = add_layer('GRADIENT_ART', 'Gradient Art', surface='GRADIENT', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    rot=(0.0, 0.0, 0.21),
                    inputs={'Columns': 8, 'Radius': 0.36, 'Gap': 0.05, 'Length': 7.0, 'Bend': 0.35,
                            'Band Slide': 0.8, 'Kick Shove': 0.25})
    _colours(lay, MX_Accent='#ffffff', MX_Hot='#ffffff')
    _cam(mode=0, radius=0.2, height=14.0, target_z=0.0, lens=60.0, orbit_range=0.0, drift=0.0)


for _k in ('LAYERED_TYPE', 'TEXT_TRAIL', 'GRADIENT_ART'):
    _mark('Bad Normals', _k)
ICONS.update({'LAYERED_TYPE': 'OUTLINER_OB_FONT', 'TEXT_TRAIL': 'OUTLINER_OB_FONT', 'GRADIENT_ART': 'MESH_CAPSULE'})
CAM_BAND.update({'LAYERED_TYPE': (70, 90), 'TEXT_TRAIL': (70, 90), 'GRADIENT_ART': (70, 90)})


@look('GLASS_FLOWER', 'Glass Flower', 'Bad Normals\' luminous glass flower: a flower of glass - a wavy dish, two crowns of '
      'pointed petals, stamens, a stem - glowing from its heart, salmon to white; the heart beating with the kick and '
      'swelling with the bass, the petals opening with the bass, the rim\'s waves rippling with the spectrum round '
      'it, the stamens swaying (Bad Normals)', 'OUTLINER_OB_LIGHTPROBE')
def _glass_flower(stems):
    lay = add_layer('GLASS_FLOWER', 'Glass Flower', surface='GLASSFLOWER', palette='STEEL', glow=1.0,
                    loc=(0.0, 0.0, 0.0),
                    inputs={'Size': 1.0, 'Rim Waves': 8, 'Wave Depth': 0.08, 'Cup': 0.28, 'Petals': 8, 'Stamens': 9,
                            'Bass Open': 0.25, 'Band Ripple': 0.06})
    _colours(lay, MX_Accent='#ec746c', MX_Hot='#ffffff')
    _cam(mode=0, radius=7.8, height=4.5, target_z=0.0, lens=50.0, orbit_range=50.0, bars_per_orbit=16.0)


@look('HOLO_PROJECTOR', 'Projector Hologram', 'Bad Normals\' projector hologram: a picture thrown from a projector '
      'through the air - slices of light down the beam, the picture growing with the distance, brightest at the lens '
      'and the far screen, scan bands running down it - glitching sideways on the snare, split red and blue, '
      'flickering on the kick, swelling with the bass; any picture of yours (Your Picture), else his synthwave poster '
      '(Bad Normals)', 'IMAGE_DATA')
def _holo_projector(stems):
    from . import bakes_v37
    lay = add_layer('HOLO_PROJECTOR', 'Projector Hologram', surface='HOLOSLICE', palette='STEEL', glow=1.0,
                    loc=(-2.0, 0.0, 0.0),
                    inputs={'Length': 4.0, 'Spread': 0.61, 'Slices': 40, 'Pixels': 72, 'Glitch': 0.06,
                            'Snare Glitch': 0.25, 'Fringe': 0.006, 'Scan Speed': 0.3, 'Bass Swell': 0.15})
    _set_obj(lay, 'Picture', bakes_v37.poster())
    _colours(lay, MX_Accent='#c27bff', MX_Hot='#ffffff')
    _cam(mode=0, radius=8.5, height=1.3, target_z=0.2, lens=50.0, orbit_range=70.0, bars_per_orbit=16.0)


@look('SHOCK_VOLUME', 'Shockwave', 'Bad Normals\' volumetric shockwave: domes of light swelling out over a dark floor, '
      'their surface his noise twisted round the middle, periwinkle to peach, brightest low on the dome - one '
      'launched on every beat, as strong as the kick that came with it, so the hits ripple out over each other; the '
      'bass twisting them further (Bad Normals)', 'MESH_UVSPHERE')
def _shock_volume(stems):
    lay = add_layer('SHOCK_VOLUME', 'Shockwave', surface='SHOCK', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Waves': 4, 'Radius': 1.5, 'Twist': 6.1, 'Warp': 0.18, 'Speed (beats)': 1.0,
                            'Bass Twist': 2.0})
    _colours(lay, MX_Accent='#88aff6', MX_Hot='#eeaa73')
    _cam(mode=0, radius=5.4, height=2.8, target_z=0.25, lens=42.0, orbit_range=60.0, bars_per_orbit=16.0)


@look('SYMBIOTE', 'Symbiote', 'Bad Normals\' symbiote tentacles: black glossy goo reaching from a clay cube to a clay '
      'monkey - roots on the side facing it, each tentacle to the nearest place on it, sagging and writhing, thick '
      'where it holds on - thrown out further on every kick, writhing harder on the bass, twitching on the snare (any '
      'two objects of yours: From, To) (Bad Normals)', 'MOD_CURVE')
def _symbiote(stems):
    from . import bakes_v37
    lay = add_layer('SYMBIOTE', 'Symbiote', surface='GOO', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Apart': 3.2, 'To Size': 0.7, 'Tentacles': 18, 'Thickness': 0.06, 'Writhe': 0.35,
                            'Sag': 0.25, 'Reach': 0.75, 'Kick Reach': 0.5, 'Bass Writhe': 0.8})
    _set_obj(lay, 'To', bakes_v37.suzanne())
    _colours(lay, MX_Accent='#7fa6ff', MX_Hot='#ffffff')
    _cam(mode=0, radius=9.5, height=1.4, target_z=0.6, lens=50.0, orbit_range=50.0, bars_per_orbit=16.0)


for _k in ('GLASS_FLOWER', 'HOLO_PROJECTOR', 'SHOCK_VOLUME', 'SYMBIOTE'):
    _mark('Bad Normals', _k)
ICONS.update({'GLASS_FLOWER': 'OUTLINER_OB_LIGHTPROBE', 'HOLO_PROJECTOR': 'IMAGE_DATA', 'SHOCK_VOLUME': 'MESH_UVSPHERE',
              'SYMBIOTE': 'MOD_CURVE'})
CAM_BAND.update({'GLASS_FLOWER': (20, 50), 'HOLO_PROJECTOR': (-5, 25), 'SHOCK_VOLUME': (15, 35),
                 'SYMBIOTE': (-5, 25)})


@look('PIXEL_HAND', 'Pixel Sort Hand', 'Bad Normals\' 3D pixel sorting on his hand: a pale stone hand reaching out, '
      'streaks of its own colour hanging straight down off its top edges as if its pixels were sorted - each as long '
      'as its band is loud, the tips brighter - every kick a melt down all of them; any mesh of yours (Your Object) '
      '(Bad Normals)', 'VIEW_PAN')
def _pixel_hand(stems):
    # (v38, round 11: "can u use the same hand from the thumbnail and ensure it looks the same in terms of the pixel
    # sorting": the kit thumbnail's arm and hand (bakes_v38), placed so its camera - 50 mm, 3.6 m out, level - frames
    # it as the thumbnail does; his painting: streaks only off the top ridges, short fringes on the fingers growing to
    # curtains on the back of the hand, a few pulled long, 4 mm wide, the stone's own colour, lit like it)
    from . import bakes_v38
    hand = bakes_v38.arm_hand()
    c = list(hand.get('mx_center', (0.79, -0.51, -0.24)))
    size = float(hand.get('mx_size', 2.66)) * 0.5
    lay = add_layer('PIXEL_HAND', 'Pixel Sort Hand', surface='SORT', palette='STEEL', glow=1.0,
                    loc=(c[0], c[1], c[2] + 1.2),
                    inputs={'Size': size, 'Tilt': 0.0, 'Turn (turns per bar)': 0.0, 'Density': 26000.0,
                            'Direction': (0.0, 0.0, -1.0), 'Length': 0.07, 'Length Along': 0.3, 'Random Length': 0.6,
                            'Long Share': 0.06, 'Long Factor': 2.6, 'Band Length': 0.12, 'Kick Melt': 0.06,
                            'Width': 0.004, 'Width Jitter': 0.3, 'Step': 0.0, 'Segments': 4, 'Back Cull': 0.45,
                            'Top Only': 0.22, 'Light Speed': 3.0, 'Hit Glow': 0.5, 'Rest': 0.0, 'Tip Glow': 0.3,
                            'Tip Power': 2.0, 'Band Glow': 0.3})
    _set_obj(lay, 'Your Object', hand)
    _colours(lay, MX_Accent='#cfc9c2', MX_Hot='#f0eeeb', MX_Cool='#8e8983')
    # (v38 build: a little further out and higher, so the hand sits where the thumbnail has it - in from the left,
    # a tenth down - and the forearm's longer curtains reach the foot of the frame as there)
    _cam(mode=0, radius=4.0, height=1.25, target_z=1.25, lens=50.0, orbit_range=8.0, bars_per_orbit=16.0)


_mark('Bad Normals', 'PIXEL_HAND')
ICONS.update({'PIXEL_HAND': 'VIEW_PAN'})
CAM_BAND.update({'PIXEL_HAND': (-5, 20)})
