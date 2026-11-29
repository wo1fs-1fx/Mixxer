"""v27 Looks from the artists' skills - part c: TheMathewFlames' warp tunnel and speed lines, Max Hay's kaleidoscope
cube and ring wells, listed under each artist in the Looks panel. The node groups are in groups_v27c.py and their
surfaces (Toon Bands, Kaleidoscope, Stone Wells) in surfaces_v27c.py; this module registers their kinds with layers.py
(STYLES, ICONS), the one-click Looks, their camera bands and their sections.
"""
from . import layers, materials, surfaces_v27c  # noqa: F401  (surfaces_v27c: the Toon Bands, Kaleidoscope, Wells)
from .layers import CAM_BAND, CAM_FRONT, ICONS, LOOK_GROUPS, STYLES, _cam, add_layer, look

STYLES.update({
    'WARP_TUNNEL': ('MX WarpTunnel', 'Warp Tunnel', 'Dashes rushing at you down a tube toward a banded glow, a line a '
                    'band, surging on every beat, drawn in flat bands with ink on 2s (TheMathewFlames)'),
    'SPEED_LINES': ('MX SpeedLines', 'Speed Lines', 'Rows of tapered streaks sweeping across in three layers on 2s, a '
                    'row a band: as long and as many as it is loud, lurching on every kick and rushing in the drop '
                    '(TheMathewFlames)'),
    'KALEIDO_CUBE': ('MX KaleidoCube', 'Kaleidoscope Cube', 'A cube turned corner-on, its faces a mandala folded eight '
                     'ways with the waveform drawn round them, a metallic core in a glass shell (Max Hay)'),
    'RING_WELLS': ('MX RingWells', 'Ring Wells', 'A floor of stepped stone wells lit from below by their band, the '
                   'spectrum spreading out from an amber ring (Max Hay)'),
})
ICONS.update({'WARP_TUNNEL': 'VIEW_PERSPECTIVE', 'SPEED_LINES': 'TRACKING_FORWARDS', 'KALEIDO_CUBE': 'MESH_CUBE',
              'RING_WELLS': 'SNAP_FACE'})

NEW = []        # the v27 Looks of this part, in panel order


def _section(artist, key):
    for title, keys in LOOK_GROUPS:
        if title == artist:
            if key not in keys:
                keys.append(key)
            break
    else:
        LOOK_GROUPS.append((artist, [key]))
    if key not in NEW:
        NEW.append(key)


# ------------------------------------------------------------------------------------ TheMathewFlames
@look('WARP_TUNNEL', 'Warp Tunnel', 'A flat anime warp tunnel: dashes rushing at you toward a banded glow at the far '
      'end, a line of them a band (lows at the bottom), surging on every beat, drawn in flat bands of one colour with '
      'ink, every pose held for two frames (TheMathewFlames)', 'VIEW_PERSPECTIVE')
def _warp_tunnel(stems):
    add_layer('WARP_TUNNEL', 'Warp Tunnel', surface='TOON', palette='STEEL', glow=1.0, loc=(0, 0, 0.4),
              inputs={'Lines': 96, 'Dashes': 3, 'Radius': 3.0, 'Length': 40.0, 'Start': -1.5, 'Density': 0.62,
                      'Quiet Share': 0.2, 'Drop Fill': 0.4, 'Dash Length': 0.7, 'Width': 0.6, 'Curve': 1.3,
                      'Speed (dashes per beat)': 1.0, 'Drift': 0.5, 'Kick Pulse': 0.08, 'Spin (turns per bar)': 0.0,
                      'Hold (frames)': 2, 'Ink': 0.35, 'Wall': 0.85, 'Far Glow': 1.0})
    _cam(mode=3, radius=6.0, height=0.4, target_z=0.4, lens=24.0)


@look('SPEED_LINES', 'Speed Lines', 'Rows of tapered streaks sweeping across the frame on 2s in three layers - dense '
      'and dark at the back, coloured in the middle, sparse and bright in front - a row a band: its streaks as long '
      'and as many as it is loud; they drift slowly in the quiet parts, lurch forward on every kick, surge on every '
      'beat and rush in the drop, a burst of them on every hit, all of them in the drop (TheMathewFlames)',
      'TRACKING_FORWARDS')
def _speed_lines(stems):
    add_layer('SPEED_LINES', 'Speed Lines', surface='TOON', palette='TOXIC', glow=1.0, loc=(0, 0, 0.4),
              inputs={'Rows': 16, 'Mirror': True, 'Streaks': 4, 'Width': 16.0, 'Height': 7.0, 'Density': 0.6,
                      'Quiet Share': 0.15, 'Kick Burst': 0.35, 'Drop Fill': 0.25, 'Length': 0.3, 'Thickness': 0.32,
                      'Curve': 1.3, 'Layers': 3, 'Layer Gap': 1.2, 'Backdrop': 0.3, 'Speed': 0.2, 'Drop Rush': 0.35,
                      'Beat Surge': 0.2, 'Kick Throw': 0.09, 'Leftward': False, 'Hold (frames)': 2, 'Ink': 0.0})
    _cam(mode=1, radius=11.0, height=0.4, target_z=0.4, lens=35.0)


# ------------------------------------------------------------------------------------ Max Hay
@look('KALEIDO_CUBE', 'Kaleidoscope Cube', 'A cube turned corner-on so its outline is a hexagon, its faces a mandala '
      'folded eight ways in icy tones that opens up on the kick and twists with the bass, the waveform drawn round '
      'every face, smaller layers turning against it, a metallic core in a glass shell (Max Hay)', 'MESH_CUBE')
def _kaleido_cube(stems):
    add_layer('KALEIDO_CUBE', 'Kaleidoscope Cube', surface='KALEIDO', palette='STEEL', glow=1.3, loc=(0, 0, 1.0),
              inputs={'Size': 2.3, 'Layers': 2, 'Core': 0.38, 'Glass Shell': True, 'Shell Size': 1.07,
                      'Corner On': True, 'Edges': 0.25, 'Cutoff': 0.6, 'Kick Cutoff': 0.15, 'Distortion': 1.6,
                      'Bass Distortion': 1.0, 'Flow': 0.04, 'Kick Flow': 0.06, 'Rings': 1, 'Ring Size': 0.36,
                      'Amplitude': 0.14, 'Window (ms)': 16.0, 'Points': 192, 'Thickness': 0.016,
                      'Spin (turns per bar)': 0.0625, 'Counter Spin': True, 'Kick Pulse': 0.03})
    _cam(mode=1, radius=10.0, height=1.0, target_z=1.0, lens=35.0)


@look('RING_WELLS', 'Ring Wells', 'A floor of stepped stone wells seen from low down, each well lit from its bottom by '
      'the band of its distance from the centre and sinking deeper with it, so the spectrum spreads outward and '
      'every hit sends a ripple of light across the floor, an amber ring standing at the centre (Max Hay)',
      'SNAP_FACE')
def _ring_wells(stems):
    add_layer('RING_WELLS', 'Ring Wells', surface='WELLS', palette='EMBER', glow=1.6, loc=(0, 0, 0),
              inputs={'Size X': 18.0, 'Size Y': 26.0, 'Tiles X': 21, 'Tiles Y': 30, 'Gap': 0.92, 'Slab': 0.25,
                      'Height Random': 0.04, 'Steps': 3, 'Step Inset': 0.8, 'Step Depth': 0.06, 'Band Depth': 0.1,
                      'Reach': 11.0, 'Ripple (frames per m)': 0.8, 'Kick Wave': 0.6, 'Walls': 0.6, 'Curve': 2.0,
                      'Ring Radius': 0.95, 'Ring Height': 1.7, 'Standing': True, 'Ring Pulse': 0.6,
                      'Kick Pulse': 0.03})
    _cam(mode=1, radius=11.0, height=1.1, target_z=-0.1, lens=24.0)


_section('TheMathewFlames', 'WARP_TUNNEL')
_section('TheMathewFlames', 'SPEED_LINES')
_section('Max Hay', 'KALEIDO_CUBE')
_section('Max Hay', 'RING_WELLS')
CAM_BAND.update({'WARP_TUNNEL': (-10, 15), 'SPEED_LINES': (-10, 20), 'KALEIDO_CUBE': (-15, 40),
                 'RING_WELLS': (2, 30)})
CAM_FRONT.update({'WARP_TUNNEL': 25, 'SPEED_LINES': 35, 'KALEIDO_CUBE': 60, 'RING_WELLS': 70})
