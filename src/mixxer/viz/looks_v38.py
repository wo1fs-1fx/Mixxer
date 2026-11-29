"""v38 Looks (round 11 on the review page: "can u continue to create variations"):

  FRACTAL_TILES  Bad Normals' extrude fractal as tiles lining a structure that fills the screen - a tunnel flown down
                 for ever, a sphere round you, a square corridor turning on the beat, a field (round 11 on Fractal
                 Ball: "build an infinite repeating tunnel/sphere with this pattern. make a bunch of variations")
  HOLO_CORNERS   his projector hologram's slices of picture light as a corridor of frames flown through, turning 90
                 degrees on the beat (round 11 on Projector Hologram: "variations that utilize this effect with 90
                 degree turns we take in tunnels")
"""

from . import groups_v38  # noqa: F401  (the groups)
from .layers import CAM_BAND, ICONS, LOOK_GROUPS, STYLES, _cam, add_layer, look
from .looks_v33 import _colours
from .looks_v37 import _set_obj

NEW = []        # the v38 Looks, in panel order
TUNNEL_Z = 0.4  # the tunnels' axis: the tunnel camera (mode 3) looks down it at this height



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


STYLES.update({
    'FRACTAL_TILES': ('MX FractalTiles', 'Fractal Tiles', 'His extrude fractal as tiles lining a tunnel, a sphere, '
                      'a corridor or a field round you, each growing with its band'),
    'HOLO_CORNERS': ('MX HoloCorners', 'Hologram Corners', 'A corridor of picture frames of hologram light flown '
                     'through, turning 90 degrees on the beat'),
})


@look('FRACTAL_TILES', 'Fractal Tiles', 'Bad Normals\' extrude fractal - his Fractal Ball\'s square face grown out and '
      'its top shrunk over and over - as tiles lining a tunnel flown down for ever (or a sphere round you, a square '
      'corridor, a field: Shape), slate in the crevices and lilac at the tips, each tile growing and glowing with its '
      'band, the kick pushing them out in a ripple that runs away from you (Bad Normals)', 'MESH_ICOSPHERE')
def _fractal_tiles(stems):
    lay = add_layer('FRACTAL_TILES', 'Fractal Tiles', surface='AO', palette='TOXIC', glow=2.0,
                    loc=(0.0, 0.0, TUNNEL_Z),
                    inputs={'Shape': 0, 'Radius': 3.0, 'Around': 12, 'Rows': 30, 'Gap': 0.04, 'Near End': -3.0,
                            'Iterations': 4, 'Offset': 0.87, 'Scale': 0.57, 'Offset Falloff': 0.5,
                            'Scale Falloff': 0.5, 'Depth': 1.0, 'Speed (tiles per beat)': 0.5, 'Ease': 1.0,
                            'Spectrum': 0.6, 'Kick Push': 0.5, 'Ripple Speed': 30.0, 'Bass Swell': 0.25,
                            'Fade (m)': 30.0})
    _colours(lay, MX_Accent='#eac6fa', MX_Hot='#ffffff')
    _cam(mode=3, radius=10.0, target_z=TUNNEL_Z, lens=18.0)


@look('HOLO_CORNERS', 'Hologram Corners', 'Bad Normals\' projector hologram as a corridor you fly down: his synthwave '
      'poster\'s slices of purple and pink light stood across the way as square frames, its middle cut out, scan '
      'bands running down them, glitching sideways and splitting red and blue on the snare, flickering on the kick - '
      'the corridor turning a sharp 90 degrees on the beat (any picture of yours: Your Picture) (Bad Normals)',
      'IMAGE_DATA')
def _holo_corners(stems):
    from . import bakes_v37
    lay = add_layer('HOLO_CORNERS', 'Hologram Corners', surface='HOLOSLICE', palette='STEEL', glow=1.0,
                    loc=(0.0, 0.0, TUNNEL_Z),
                    inputs={'Size': 2.4, 'Border': 0.3, 'Frames': 48, 'Spacing': 0.7, 'Pixels': 64, 'Near End': -1.0,
                            'Speed (frames per beat)': 2.0, 'Glitch': 0.04, 'Snare Glitch': 0.25, 'Fringe': 0.006,
                            'Scan Speed': 0.6, 'Bass Swell': 0.08, 'Corners': 1.0, 'Corner Every (beats)': 4.0,
                            'Turn Beats': 0.5, 'Corner Radius': 7.0, 'Fade (m)': 22.0})
    _set_obj(lay, 'Picture', bakes_v37.poster())
    _colours(lay, MX_Accent='#c27bff', MX_Hot='#ffffff')
    _cam(mode=3, radius=10.0, target_z=TUNNEL_Z, lens=16.0)


for _k in ('FRACTAL_TILES', 'HOLO_CORNERS'):
    _mark('Bad Normals', _k)
ICONS.update({'FRACTAL_TILES': 'MESH_ICOSPHERE', 'HOLO_CORNERS': 'IMAGE_DATA'})
CAM_BAND.update({'FRACTAL_TILES': (-5, 25), 'HOLO_CORNERS': (-5, 25)})
