"""v29 Looks: tunnels whose light the music drives down them (Ducky 3D) - part b - registers the kinds of
groups_v29b.py with layers.py (STYLES, ICONS), the one-click Looks, their camera bands and their section. Each Look is
the whole preset: one of his tunnels alone round the camera in his light (the rig: Tunnel Lights), every hit born as
light at the front and racing away down it, the Cable Throat's way. Their own materials are the surfaces of
surfaces_v29b.py.
"""
from . import groups_v29b, materials, surfaces_v29b  # noqa: F401  (surfaces_v29b: the Ring Tunnel ... surfaces)
from .layers import CAM_BAND, CAM_FRONT, ICONS, LOOK_GROUPS, STYLES, _cam, _mat_of, add_layer, look

STYLES.update({
    'GREEBLE_TUBE': ('MX GreebleTube', 'Greeble Tube', 'A square tube lined with greebled blocks of brick-panelled '
                     'metal and lit windows, turning in place: every hit lights the windows at the front and the wave '
                     'races away down all four walls (Ducky 3D)'),
    'HEX_TUNNEL': ('MX HexTunnel', 'Hex Tunnel', 'Three tubes of dark honeycomb panels round you, framed by golden '
                   'rims that carry the music: every hit a ring of lit rims racing down the tubes (Ducky 3D)'),
    'RING_TUNNEL': ('MX RingTunnel', 'Ring Tunnel', 'A tunnel of hairline rings of pure light, each ring a moment of '
                    'the song: its spectrum round it, every hit a bright ring flying away from the front (Ducky 3D)'),
})
ICONS.update({'GREEBLE_TUBE': 'MESH_CUBE', 'RING_TUNNEL': 'MESH_TORUS', 'HEX_TUNNEL': 'MESH_CYLINDER'})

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


TUNNEL_Z = 0.4          # the tunnels' axis: the tunnel camera (mode 3) looks down it at this height


# ------------------------------------------------------------------------------------ Ducky 3D
@look('GREEBLE_TUBE', 'Greeble Tube', 'Inside a square tube of dark sci-fi city: greebled blocks of brick-panelled '
      'metal lining all four walls, leaning and turning slowly in place, a few blue windows lit - every kick and '
      'snare lights the windows at the front and the wave of window light races away down all four walls, each '
      'block lit by its band (lows on the floor, highs on the ceiling), the drop lighting more of them; the tube '
      'flies by at a steady pace on the tempo and the blocks are nudged on every kick (Ducky 3D)', 'MESH_CUBE')
def _greeble_tube(stems):
    lay = add_layer('GREEBLE_TUBE', 'Greeble Tube', surface='GREEBLE', palette='AQUA', glow=1.0,
                    loc=(0.0, 0.0, TUNNEL_Z),
                    inputs={'Width': 4.0, 'Tile Length': 32.0, 'Tiles Behind': 1, 'Tiles Ahead': 2, 'Wall Rows': 1.0,
                            'Blocks': 160, 'Block Size': 0.9, 'Size Jitter': 0.35, 'Tilt': 24.0,
                            'Spin (turns per bar)': 0.0625, 'Kick Nudge': 0.012, 'Seed': 4, 'Light Speed': 85.0,
                            'Light From': -0.5, 'Hit Glow': 1.6, 'Snare Hits': 0.7, 'Rest': 0.5, 'Windows': 0.03,
                            'Hit Windows': 0.12, 'Drop Windows': 0.07, 'Curve': 2.0, 'Drop Glow': 0.9,
                            'Fade (m)': 50.0, 'Speed (tiles per beat)': 0.125, 'Ease': 1.0})
    _colours(lay, MX_Accent='#2f74ff', MX_Hot='#cfe0ff', MX_Metal='#2a2b2f')
    _knobs(lay, MX_Pattern=5.5, MX_Roughness=0.48)
    _cam(mode=3, radius=10.0, target_z=TUNNEL_Z, lens=14.0)


@look('RING_TUNNEL', 'Ring Tunnel', 'A hyper-wide view down a tunnel of hairline rings of pure red, green and blue '
      'light, mostly blue, each ring a moment of the song: the spectrum round it (lows at the bottom, mirrored), so '
      'the tunnel is the song receding into the distance - every kick and snare a bright ring born at the front '
      'that flies away down it, the drop brightening it all, a few rings brighter on their own drifting toward you, '
      'the bass bending its far end side to side (Ducky 3D)', 'MESH_TORUS')
def _ring_tunnel(stems):
    # (the camera low in the tunnel, near its floor: the floor's rings stream past like his near lines)
    lay = add_layer('RING_TUNNEL', 'Ring Tunnel', surface='RINGTUNNEL', palette='AQUA', glow=2.4,
                    loc=(0.0, 0.0, TUNNEL_Z + 1.65),
                    inputs={'Rings': 240, 'Spacing': 0.15, 'Radius': 3.0, 'Points': 96, 'Near End': -2.0,
                            'Bass Sway': 1.5, 'Light Speed': 70.0, 'Light From': 0.0, 'Hit Glow': 1.6,
                            'Snare Hits': 0.7, 'Rest': 0.7, 'Band Glow': 1.0, 'Curve': 2.5, 'Drop Glow': 0.9,
                            'Sparkle': 0.1, 'Fade (m)': 16.0, 'Speed (rings per beat)': 4.0, 'Ease': 1.0,
                            'Thickness': 0.012, 'Tube Sides': 3})
    _colours(lay, MX_Accent='#1d4dff', MX_Hot='#dfe9ff', MX_Red='#ff1414', MX_Green='#12ff2a')
    _cam(mode=3, radius=10.0, target_z=TUNNEL_Z, lens=8.0)


@look('HEX_TUNNEL', 'Hex Tunnel', 'Flying between three tubes of dark honeycomb panels, framed by golden rims, blue '
      'light in the haze between them - every kick and snare is a ring of lit rims born at the front that races '
      "down the tubes into the depth, each panel's rim glowing with its band (a few between the hits, the whole "
      'honeycomb in the drop), the snare lighting a random few panels; the tubes turn slowly against each other '
      '(Ducky 3D)', 'MESH_CYLINDER')
def _hex_tunnel(stems):
    lay = add_layer('HEX_TUNNEL', 'Hex Tunnel', surface='HEXTUNNEL', palette='GOLD', glow=1.0,
                    loc=(0.0, 0.0, TUNNEL_Z),
                    inputs={'Size': 2.0, 'Tile Length': 20.0, 'Tiles Ahead': 4, 'Fine': 0.35, 'Gap': 0.82,
                            'Thickness': 0.14, 'Rim Width': 0.05, 'Turn (turns per bar)': 0.03, 'Seed': 3,
                            'Light Speed': 120.0, 'Light From': 0.0, 'Hit Glow': 3.0, 'Snare Hits': 0.7, 'Rest': 0.35,
                            'Lit': 0.12, 'Drop Lit': 0.6, 'Snare Panels': 0.08, 'Curve': 2.5, 'Drop Glow': 0.8,
                            'Fade (m)': 45.0, 'Speed (tiles per beat)': 0.25, 'Ease': 1.0})
    _colours(lay, MX_Accent='#ffad33', MX_Hot='#fff0d0', MX_Metal='#44474d', MX_Gold='#3a2a12')
    _knobs(lay, MX_Roughness=0.3)
    _cam(mode=3, radius=10.0, target_z=TUNNEL_Z, lens=16.0)


_section('Ducky 3D', 'GREEBLE_TUBE')
_section('Ducky 3D', 'RING_TUNNEL')
_section('Ducky 3D', 'HEX_TUNNEL')
CAM_BAND.update({'GREEBLE_TUBE': (-10, 10), 'RING_TUNNEL': (-10, 10), 'HEX_TUNNEL': (-10, 10)})
CAM_FRONT.update({'GREEBLE_TUBE': 20, 'RING_TUNNEL': 20, 'HEX_TUNNEL': 20})     # (seen from inside: down the tube)
