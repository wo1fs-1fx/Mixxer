"""v30 Looks: more of Ducky 3D's tutorials, each the whole preset on its own - registers the kinds of groups_v30.py
with layers.py (STYLES, ICONS), the one-click Looks, their camera bands and their place under Ducky 3D. Their own
materials are the surfaces of surfaces_v30.py.
"""
from . import groups_v30, materials, surfaces_v30  # noqa: F401  (surfaces_v30: the HUD, Isolines, Cable surfaces)
from .layers import CAM_BAND, CAM_FRONT, ICONS, LOOK_GROUPS, STYLES, _cam, _mat_of, add_layer, look

STYLES.update({
    'HUD_TUNNEL': ('MX HudTunnel', 'HUD Tunnel', 'Flying through see-through HUD walls of fine glowing grid lines, '
                   'plus icons and quartered rings, each wall a moment of the song: every hit lights the wall at the '
                   'front and races away down the walls (Ducky 3D)'),
    'CABLE_BUNDLE': ('MX CableBundle', 'Cable Bundle', 'A bundle of cables undulating like cloth, the music running '
                     'down the glass ones as light: every hit a dash racing down them, every kick a bulge (Ducky 3D)'),
    'HOLO_TERRAIN': ('MX HoloTerrain', 'Isoline Terrain', 'Flying low over a hologram land drawn only by contour '
                     'lines: the song still to come rises ahead as ridges that arrive under you as they play '
                     '(Ducky 3D)'),
})
ICONS.update({'HUD_TUNNEL': 'MESH_GRID', 'CABLE_BUNDLE': 'OUTLINER_DATA_CURVES', 'HOLO_TERRAIN': 'RNDCURVE'})

NEW = []        # the v30 Looks, in panel order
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
@look('HUD_TUNNEL', 'HUD Tunnel', "Ducky 3D's HUD fly-through: see-through walls of fine blue grid lines with bold "
      'plus icons on the crossings and quartered rings in a few cells, flying toward you at a steady pace on the '
      'tempo while the tunnel rolls slowly - each wall a moment of the song: its cells lit by their band (lows in '
      'the middle, highs at the edges), every kick and snare lighting the grid of the wall at the front and racing '
      'away down the walls, the rings clicking round a quarter turn on the beat, a few cells fading in and out '
      '(Ducky 3D)', 'MESH_GRID')
def _hud_tunnel(stems):
    lay = add_layer('HUD_TUNNEL', 'HUD Tunnel', surface='HUD', palette='STEEL', glow=2.0, loc=(0.0, 0.0, TUNNEL_Z),
                    inputs={'Walls': 6, 'Spacing': 10.0, 'Width': 96.0, 'Height': 54.0, 'Columns': 64, 'Rows': 36,
                            'Open Middle': 0.0, 'Near End': -1.5, 'Near Fade': 2.5, 'Roll (turns per bar)': 0.03125,
                            'Light Speed': 60.0, 'Light From': 24.0, 'Hit Glow': 1.6, 'Snare Hits': 0.7, 'Rest': 0.25,
                            'Band Glow': 1.0, 'Curve': 2.0, 'Drop Glow': 0.8, 'Rings': 0.05, 'Panels': 0.03,
                            'Blink (per beat)': 0.25, 'Ring Turn': 0.25, 'Fade (m)': 12.0,
                            'Speed (walls per beat)': 0.25, 'Ease': 1.0})
    _colours(lay, MX_Accent='#2f8bff', MX_Hot='#e0f2ff')
    # (v31: Light From 24 m - every wall in sight flashes on the hit itself, only the far ones in the haze trail it)
    # (his 11 mm, a little longer: the walls - huge, as he scales them - fill the frame to the haze)
    _cam(mode=3, radius=10.0, target_z=TUNNEL_Z, lens=14.0)


@look('CABLE_BUNDLE', 'Cable Bundle', "Ducky 3D's fake-simulation cable bundle: shiny ribbed black cables and glass "
      'ones lying side by side, undulating like cloth all the time - the music running down the glass cables as '
      'light, each its band (lows in the middle of the bundle), every kick and snare a golden dash racing down them '
      'and fanning out, every kick a bulge travelling down the bundle with its light, the bass swelling the waves '
      '(Ducky 3D)', 'OUTLINER_DATA_CURVES')
def _cable_bundle(stems):
    # (his side view: the bundle across the frame, turned a little so it runs away to one side)
    lay = add_layer('CABLE_BUNDLE', 'Cable Bundle', surface='CABLE', palette='GOLD', glow=3.0, loc=(0.0, 0.0, 0.3),
                    rot=(0.0, 0.0, 0.35),
                    inputs={'Cables': 64, 'Length': 20.0, 'Points': 400, 'Spread': 2.6, 'Scatter': 0.3,
                            'Thickness': 0.03, 'Thin': 0.3, 'Glass': 0.45, 'Sway': 0.7, 'Sway Scale': 0.2,
                            'Sway Speed': 0.12, 'Bass Swell': 0.6, 'Kick Wave': 0.2, 'Bulge Soft': 3.0,
                            'Light Speed': 14.0, 'Light From': 7.0, 'Speed Spread': 0.3, 'Hit Glow': 2.5,
                            'Snare Hits': 1.0, 'Rest': 0.02, 'Band Glow': 0.1, 'Curve': 3.0, 'Drop Glow': 0.8,
                            'Tube Sides': 10})
    # (v31, round 4 "a bit sharp ... off from the beat": smoother - 400 points a cable, ten sides, the kick's bulge
    # eased over three frames - and the light born 7 m along, at the edge of the frame, so the dashes and the bulge
    # appear on the hit)
    _colours(lay, MX_Accent='#ffb41f', MX_Hot='#fff2c8')
    # (looking down on the sheet of cables at an angle, so it reads as cloth waving)
    _cam(mode=0, orbit_range=24.0, bars_per_orbit=16.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=0.0,
         radius=5.0, height=3.0, target_z=0.0, lens=35.0, drift=0.15, shake=0.0, punch=0.02, drop_zoom=0.05)


@look('HOLO_TERRAIN', 'Isoline Terrain', "Ducky 3D's hologram landscape: flying low over a land drawn only by thin "
      'contour lines in two flickering blues over a dotted grid floor, its hilltops glowing soft orange - and the '
      'land is the song: each stretch of it a moment, so the music still to come rises ahead of you as ridges (the '
      'lows in the mountains at the sides, the highs on the valley floor) that arrive under you as they play, every '
      'kick and snare lighting the lines as it comes and flashing at the front as it lands (Ducky 3D)', 'RNDCURVE')
def _holo_terrain(stems):
    lay = add_layer('HOLO_TERRAIN', 'Isoline Terrain', surface='ISOLINE', palette='STEEL', glow=1.6,
                    loc=(0.0, 0.0, -1.8),
                    inputs={'Width': 64.0, 'Length': 130.0, 'Columns': 200, 'Rows': 330, 'Near End': -16.0,
                            'Relief': 5.0, 'Hill Scale': 0.06, 'Valley': 8.0, 'Song Height': 5.0, 'Floor': -3.0,
                            'Speed (m/s)': 6.0, 'Front': -3.0, 'Hit Glow': 1.2, 'Snare Hits': 0.7, 'Now Glow': 3.0,
                            'Beat Pulse': 1.0, 'Kick Lift': 0.5, 'Rest': 0.45, 'Band Glow': 0.8, 'Curve': 1.6,
                            'Drop Glow': 0.8, 'Fade (m)': 45.0})
    # (v31, round 4 "doesn't seem synced": every line in sight brightens and the land jumps on the hit as it plays)
    _colours(lay, MX_Accent='#2a6bff', MX_Hot='#e8f4ff', MX_Cool='#58c8ff', MX_Fire='#ff8a3a')
    # (flying over it, looking down a little: the now line in the lower third, the ridges still to come above it)
    _knobs(lay, MX_Lines=2.5, MX_Hill=0.6)
    _cam(mode=1, radius=10.0, height=3.5, target_z=-0.8, lens=24.0, drift=0.25, shake=0.0, punch=0.0,
         drop_zoom=0.0)


for _k in ('HUD_TUNNEL', 'CABLE_BUNDLE', 'HOLO_TERRAIN'):
    _section('Ducky 3D', _k)
CAM_BAND.update({'HUD_TUNNEL': (-10, 10), 'CABLE_BUNDLE': (0, 40), 'HOLO_TERRAIN': (0, 25)})
CAM_FRONT.update({'HUD_TUNNEL': 20, 'CABLE_BUNDLE': 70, 'HOLO_TERRAIN': 30})
