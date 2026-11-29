"""v29 Looks (Ducky 3D's tunnels whose light the music drives down them) - part a: registers the kinds of
groups_v29a.py with layers.py (STYLES, ICONS), the one-click Looks, their camera bands and their section. Each Look is
the whole preset on its own: one of his tunnels with the camera inside it, the music born as light at the front and
racing away into the depth, lit by his tunnel lights (the rig, DK_TUNNEL with the options in each preset).
"""
from . import groups_v29a, materials, surfaces_v29a  # noqa: F401  (surfaces_v29a: the Lattice, Streak, Hyperspace)
from .layers import CAM_BAND, CAM_FRONT, ICONS, LOOK_GROUPS, STYLES, _cam, _mat_of, add_layer, look

STYLES.update({
    'LATTICE_TUNNEL': ('MX LatticeTunnel', 'Lattice Tunnel', 'Inside a tunnel of dark bony lattices round a '
                       'super-thin glowing wire grid: every hit is a jolt of light racing along the wire into the '
                       'depth, more of the web carrying it in the drop, the bass swelling the webs (Ducky 3D)'),
    'STREAK_TUNNEL': ('MX StreakTunnel', 'Streak Tunnel', 'Inside a dark metal tube whose walls carry hard-edged '
                      'streaks: every hit lays streaks at the front that rush away into the depth - blue the bass, '
                      'white the hits, orange the snare - the drop filling the walls (Ducky 3D)'),
    'HYPERSPACE': ('MX Hyperspace', 'Hyperspace', 'The light-speed jump: thousands of thin streaks converging on the '
                   'vanishing point, each glowing with its band as it races away, every hit a ring of light flying '
                   'down them, the drop stretching them into the jump (Ducky 3D)'),
})
ICONS.update({'LATTICE_TUNNEL': 'MOD_WIREFRAME', 'STREAK_TUNNEL': 'MESH_CYLINDER', 'HYPERSPACE': 'FORCE_WIND'})

NEW = []        # the v29 Looks of this part, in panel order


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


def _colours(lay, **cols):
    """The layer material's colour knobs by name ('MX_Accent' -> 'MX Accent') from hex."""
    mat = _mat_of(lay)
    for nm, hx in cols.items():
        k = materials.knob(mat, nm.replace('_', ' '))
        if k is not None:
            k.default_value = materials.lin(hx) + (1.0,)


def _knobs(lay, **values):
    mat = _mat_of(lay)
    for nm, v in values.items():
        k = materials.knob(mat, nm.replace('_', ' '))
        if k is not None:
            k.default_value = v


# ------------------------------------------------------------------------------------ Ducky 3D
@look('LATTICE_TUNNEL', 'Lattice Tunnel', 'Inside his organic lattice tunnel: two dark bony lattices round the '
      'camera and between them a super-thin wire grid glowing orange - every kick (the snare a little less) is a jolt '
      "of the waveform's peak born at the front and racing along the wire's struts into the depth, a share of them "
      'carrying it and more of the web in the drop, a dim glow on every strut between hits, the bass swelling the '
      'webs, the tunnel gliding past at a steady speed with the beat (Ducky 3D)', 'MOD_WIREFRAME')
def _lattice_tunnel(stems):
    lay = add_layer('LATTICE_TUNNEL', 'Lattice Tunnel', surface='LATTICE', palette='EMBER', glow=8.0,
                    loc=(0.0, 0.0, 0.4),
                    inputs={'Size': 1.0, 'Bass Swell': 0.7, 'Wire': 0.009, 'Wire Sides': 4, 'Light Speed': 180.0,
                            'Light From': 5.0, 'Fade (m)': 88.0, 'Jolt Gain': 1.6, 'Sharpness': 2.0, 'Snare': 0.7,
                            'Lit': 0.35, 'Drop Lit': 0.4, 'Rest Glow': 0.14, 'Drop Glow': 0.8,
                            'Speed (tiles per beat)': 0.0625, 'Ease': 1.0})
    groups_v29a.repair()                            # (the lattice: made again if a file lost it)
    _colours(lay, MX_Accent='#ff5a14', MX_Hot='#ffd9c4', MX_Metal='#4a4f57')
    _knobs(lay, MX_Gamma=1.2, MX_Base_Glow=0.0, MX_Age_Fade=0.0, MX_Roughness=0.3)
    _cam(mode=3, radius=6.0, target_z=0.4, lens=24.0)       # (on the axis, 0.9 m before where the light is born)


@look('STREAK_TUNNEL', 'Streak Tunnel', 'Inside his dark metal streak tube: long hard-edged streaks on the walls '
      'flowing slowly toward you, and every hit lays streaks at the front that rush away into the depth - blue with '
      'the bass, white-hot on the kick, orange on the snare - the hats widening the white, the drop filling the '
      'walls; a decayed wire lattice and ring ribs of dark metal mirror them, and a blue disc far down flares as the '
      'light lands (Ducky 3D)', 'MESH_CYLINDER')
def _streak_tunnel(stems):
    lay = add_layer('STREAK_TUNNEL', 'Streak Tunnel', surface='STREAKS', palette='STEEL', glow=6.0,
                    loc=(0.0, 0.0, 0.4),            # (v30, your note: on the camera's axis - it sat 10 cm off)
                    inputs={'Radius': 2.5, 'Tile Length': 40.0, 'Ribs': 8, 'Rib Thickness': 0.08, 'Decay': 0.5,
                            'Wire': 0.028, 'Blue': 0.04, 'White': 0.008, 'Orange': 0.01, 'Hit Streaks': 0.035,
                            'Snare Streaks': 0.04, 'Hats White': 0.02, 'Drop Fill': 0.06, 'Light Speed': 160.0,
                            'Light From': 5.0, 'Fade (m)': 95.0, 'Blue Gain': 0.6, 'White Gain': 0.4,
                            'Orange Gain': 1.5, 'Rest Glow': 0.1,
                            'Beacon At': 85.0, 'Beacon Size': 1.75, 'Beacon Glow': 0.5,
                            'Speed (tiles per beat)': 0.125, 'Ease': 1.0})
    _colours(lay, MX_Accent='#1f5fff', MX_Hot='#fff3dc', MX_Fire='#ff6414', MX_Metal='#3a3c41')
    _knobs(lay, MX_Pattern=32.0, MX_Roughness=0.38, MX_Gamma=1.0, MX_Base_Glow=0.0, MX_Age_Fade=0.0)
    _cam(mode=3, radius=6.0, target_z=0.4, lens=18.0)       # (centred: the rings round the vanishing point)


@look('HYPERSPACE', 'Hyperspace', 'His light-speed jump: thousands of thin blue and white streaks on the inside of a '
      'tube converging on a soft glow at the vanishing point; each glows with the peaks of its band at the moment its '
      'depth stands for (lows at the bottom), every hit is a ring of light flying away down them, the hats turn more '
      'of them white, the drop stretches them into the jump and speeds the flight; the flight itself steady with the '
      'beat (Ducky 3D)', 'FORCE_WIND')
def _hyperspace(stems):
    lay = add_layer('HYPERSPACE', 'Hyperspace', surface='HYPERSPACE', palette='STEEL', glow=2.0,
                    loc=(0.0, 0.0, 0.4),
                    inputs={'Streaks': 700, 'Radius': 3.0, 'Spread': 0.35, 'Tile Length': 48.0, 'Length': 7.2,
                            'Stretch': 1.6, 'Thickness': 0.007, 'Points': 4, 'Light Speed': 240.0,
                            'Light From': 5.0, 'Fade (m)': 140.0, 'Threshold': 0.65, 'Curve': 2.0, 'Floor': 0.04,
                            'Kick Flash': 1.2, 'Snare': 0.6, 'Drop Glow': 0.8, 'White': 0.15, 'Hats White': 0.35,
                            'Far Glow': 2.5, 'Glow Size': 1.6, 'Speed (tiles per beat)': 0.25, 'Ease': 1.0,
                            'Drop Rush': 0.4})
    _colours(lay, MX_Accent='#3a7bff', MX_Hot='#e6efff')
    _knobs(lay, MX_Gamma=1.0, MX_Base_Glow=0.0, MX_Age_Fade=0.0)
    _cam(mode=3, radius=6.0, target_z=0.4, lens=18.0)


_section('Ducky 3D', 'LATTICE_TUNNEL')
_section('Ducky 3D', 'STREAK_TUNNEL')
_section('Ducky 3D', 'HYPERSPACE')
CAM_BAND.update({'LATTICE_TUNNEL': (-8, 8), 'STREAK_TUNNEL': (-8, 8), 'HYPERSPACE': (-8, 8)})
CAM_FRONT.update({'LATTICE_TUNNEL': 20, 'STREAK_TUNNEL': 20, 'HYPERSPACE': 20})
