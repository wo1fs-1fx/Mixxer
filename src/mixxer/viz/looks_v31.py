"""v31 Looks: more of Ducky 3D's tutorials and the round-4 variants that are a Look of their own (the rest are presets
on the v29 / v30 Looks) - his wavy tile flight (groups_v31.py, surfaces_v31.py) and the Isoline Terrain curled into a
tunnel (groups_v30.py's HoloTerrain). Registers the new kind with layers.py (STYLES, ICONS), the Looks, their camera
bands and their place under Ducky 3D.
"""
from . import groups_v30, groups_v31, materials, surfaces_v30, surfaces_v31  # noqa: F401  (kinds and surfaces)
from .layers import CAM_BAND, CAM_FRONT, ICONS, LOOK_GROUPS, STYLES, _cam, _mat_of, add_layer, look

STYLES.update({
    'WAVY_TILES': ('MX WavyTiles', 'Wavy Tiles', 'Flying between a floor and a ceiling of dark metal tiles swelling '
                   'in soft waves, lit only by a few glowing ones: each shines with its band, every kick flashes a '
                   'new few and sends a ripple out from under you (Ducky 3D)'),
})
ICONS.update({'WAVY_TILES': 'MOD_OCEAN'})

NEW = []        # the v31 Looks, in panel order
TUNNEL_Z = 0.4  # the tunnels' axis: the tunnel camera (mode 3) looks down it at this height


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
@look('WAVY_TILES', 'Wavy Tiles', "Ducky 3D's infinite tile flight (W9eAVW4G8ws): skimming low between a floor and a "
      'ceiling of dark glossy metal tiles that swell in soft waves - each tile leaning with the swell - lit only by '
      'a sparse sprinkle of glowing ones in blue and orange, mirrored in the metal: each glowing tile shines with its '
      'band as it plays (lows down the middle), every kick flashes a new random few and sends a ripple out across '
      'the tiles from right under you, the bass swells the waves, the drop lights more of them (Ducky 3D)',
      'MOD_OCEAN')
def _wavy_tiles(stems):
    lay = add_layer('WAVY_TILES', 'Wavy Tiles', surface='WAVYTILES', palette='STEEL', glow=2.5,
                    loc=(0.0, 0.0, TUNNEL_Z),
                    inputs={'Tile': 1.0, 'Gap': 0.1, 'Thickness': 0.14, 'Columns': 16, 'Rows': 48, 'Height': 3.4,
                            'Eye Height': 1.2, 'Ceiling': 1.0, 'Near End': -6.0, 'Swell': 0.4, 'Swell Scale': 0.16,
                            'Swell Speed': 0.12, 'Bass Swell': 0.8, 'Kick Ripple': 0.5, 'Ripple Speed': 12.0,
                            'Glowing': 0.05, 'Orange': 0.35, 'Rest': 0.3, 'Band Glow': 1.2, 'Curve': 2.0,
                            'Kick Tiles': 0.05, 'Kick Glow': 2.0, 'Drop Glow': 0.6, 'Fade (m)': 30.0,
                            'Speed (tiles per beat)': 0.5, 'Ease': 1.0, 'Tilt': 8.0, 'Roll (turns per bar)': 0.0})
    _colours(lay, MX_Accent='#2f7bff', MX_Hot='#f2f6ff', MX_Fire='#ff6a1c')
    # (his 24 mm skimming low down the corridor: the tunnel camera on its axis)
    _cam(mode=3, radius=10.0, target_z=TUNNEL_Z, lens=24.0)


@look('ISO_TUNNEL', 'Isoline Tunnel', "Ducky 3D's hologram landscape curled into a tunnel round you (round 4: "
      '"something trippy with a tunnel terrain"): mountains of thin contour lines on every side, closing over the '
      'top and spiralling past as the tunnel twists, in magenta and cyan with glowing orange hilltops - the land is '
      'the song, the ridges still to come reaching in toward you as they arrive, every line flashing and the whole '
      'tunnel closing in on the hit (Ducky 3D)', 'MOD_CURVE')
def _iso_tunnel(stems):
    lay = add_layer('HOLO_TERRAIN', 'Isoline Tunnel', surface='ISOLINE', palette='STEEL', glow=1.8,
                    loc=(0.0, 0.0, TUNNEL_Z),
                    inputs={'Width': 44.0, 'Length': 130.0, 'Columns': 240, 'Rows': 330, 'Near End': -16.0,
                            'Relief': 2.6, 'Hill Scale': 0.09, 'Valley': 3.0, 'Song Height': 2.6, 'Floor': -1.6,
                            'Wrap': 1.0, 'Twist (turns per 100 m)': 0.6, 'Roll (turns per bar)': 0.015625,
                            'Speed (m/s)': 9.0, 'Front': 2.0, 'Hit Glow': 1.4, 'Snare Hits': 0.7, 'Now Glow': 2.0,
                            'Beat Pulse': 0.8, 'Kick Lift': 0.3, 'Rest': 0.45, 'Band Glow': 0.9, 'Curve': 1.6,
                            'Drop Glow': 0.8, 'Fade (m)': 40.0})
    _colours(lay, MX_Accent='#ff2fd0', MX_Hot='#fff0fb', MX_Cool='#2ff0ff', MX_Fire='#ffb02e')
    _knobs(lay, MX_Lines=2.5, MX_Hill=0.25)
    # (the tunnel camera down its axis, a wide lens: the walls fill the frame round the far end)
    _cam(mode=3, radius=10.0, target_z=TUNNEL_Z, lens=16.0)


for _k in ('WAVY_TILES', 'ISO_TUNNEL'):
    _section('Ducky 3D', _k)
CAM_BAND.update({'WAVY_TILES': (-10, 10), 'ISO_TUNNEL': (-10, 10)})
CAM_FRONT.update({'WAVY_TILES': 20, 'ISO_TUNNEL': 20})
