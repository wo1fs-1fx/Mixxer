"""v32 Looks: the round-5 fusions that need two kinds of visualizer in one Look (the variants of one kind are presets):

  FIBER_HUD   "fuse this cable style with the hud style to create a unique optic fiber hud feel" (Cable Bundle) and
              "can we fuse this one with the cables" (HUD Tunnel Open): the HUD tunnel with the hole down its middle,
              and two sheets of optic fibres - glass cables - running down it under the floor and over the ceiling,
              every hit a dash of light racing away down them into the depth with the HUD's own light
  ISO_HUD     "can u fuse more presets like this" (Isoline Tunnel): HUD gates - walls the size of the tunnel with a
              hole in the middle - flown through inside the twisting isoline tunnel
  LATTICE_ISO "intertwine this with the crt terrain" (Lattice Twist): the isoline land wound round between the
              lattice's two bony tubes, where its glowing wire runs, the lattice wringing on the beat through it

And two more of his tutorials (groups_v32.py, surfaces_v32.py):

  CRACKLE_PLAIN  his crackle plates (NOsImPUo1Vk): a plain of dark metal plates with glowing seams, flown round low
  SHARD_RINGS    his shattered ring orbit (KyTXFZGgtDM): flying round between broken concentric rings

Registered under Ducky 3D after his v31 ones, with their camera bands.
"""
import math

from . import groups_v29a, groups_v30, groups_v32, materials  # noqa: F401  (kinds)
from . import surfaces_v29a, surfaces_v30, surfaces_v31, surfaces_v32  # noqa: F401  (surfaces)
from .layers import CAM_BAND, CAM_FRONT, ICONS, LOOK_GROUPS, STYLES, _cam, _mat_of, add_layer, look

STYLES.update({
    'CRACKLE_PLAIN': ('MX CracklePlain', 'Crackle Plain', 'A plain of dark metal plates with bevelled seams glowing '
                      'orange round the middle: the glow breathes with the bass, every hit sends a ring of light out '
                      'through the seams and flashes a few plates (Ducky 3D)'),
    'SHARD_RINGS': ('MX ShardRings', 'Shard Rings', 'Flying round between broken concentric rings of dark metal, each '
                    'clicking round on the beat its own way: every hit pushes the shards out and flashes a new few '
                    '(Ducky 3D)'),
})
ICONS.update({'CRACKLE_PLAIN': 'TEXTURE', 'SHARD_RINGS': 'MOD_EXPLODE'})

NEW = []        # the v32 Looks, in panel order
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


# the HUD tunnel as HUD Tunnel Open has it (looks_v30 + the preset), and the fibres
HUD_OPEN = {'Walls': 6, 'Spacing': 10.0, 'Width': 96.0, 'Height': 54.0, 'Columns': 64, 'Rows': 36,
            'Open Middle': 16.0, 'Near End': -1.5, 'Near Fade': 2.5, 'Roll (turns per bar)': 0.03125,
            'Light Speed': 60.0, 'Light From': 40.0, 'Hit Glow': 1.6, 'Snare Hits': 0.7, 'Rest': 0.25,
            'Band Glow': 1.0, 'Curve': 2.0, 'Drop Glow': 0.8, 'Rings': 0.05, 'Panels': 0.03, 'Blink (per beat)': 0.25,
            'Ring Turn': 0.25, 'Fade (m)': 12.0, 'Speed (walls per beat)': 0.25, 'Ease': 1.0}
FIBRES = {'Cables': 44, 'Length': 48.0, 'Points': 200, 'Spread': 9.0, 'Scatter': 0.25, 'Thickness': 0.018,
          'Thin': 0.5, 'Glass': 0.85, 'Sway': 0.22, 'Sway Scale': 0.12, 'Sway Speed': 0.1, 'Bass Swell': 0.4,
          'Kick Wave': 0.08, 'Bulge Soft': 3.0, 'Light Speed': 24.0, 'Light From': 3.0, 'Speed Spread': 0.3,
          'Hit Glow': 3.0, 'Snare Hits': 1.0, 'Rest': 0.04, 'Band Glow': 0.25, 'Curve': 2.5, 'Drop Glow': 0.8,
          'Tube Sides': 6}
ISO_TUBE = {'Width': 44.0, 'Length': 130.0, 'Columns': 240, 'Rows': 330, 'Near End': -16.0, 'Relief': 2.6,
            'Hill Scale': 0.09, 'Valley': 3.0, 'Song Height': 2.6, 'Floor': -1.6, 'Wrap': 1.0,
            'Twist (turns per 100 m)': 0.6, 'Roll (turns per bar)': 0.015625, 'Speed (m/s)': 9.0, 'Front': 2.0,
            'Hit Glow': 1.4, 'Snare Hits': 0.7, 'Now Glow': 2.0, 'Beat Pulse': 0.8, 'Kick Lift': 0.3, 'Rest': 0.45,
            'Band Glow': 0.9, 'Curve': 1.6, 'Drop Glow': 0.8, 'Fade (m)': 40.0}
HUD_GATES = {'Walls': 9, 'Spacing': 8.0, 'Width': 12.0, 'Height': 6.75, 'Columns': 24, 'Rows': 14,
             'Open Middle': 3.2, 'Near End': -1.0, 'Near Fade': 0.6, 'Roll (turns per bar)': -0.03125,
             'Light Speed': 60.0, 'Light From': 60.0, 'Hit Glow': 1.8, 'Snare Hits': 0.7, 'Rest': 0.3,
             'Band Glow': 1.0, 'Curve': 2.0, 'Drop Glow': 0.8, 'Rings': 0.08, 'Panels': 0.05,
             'Blink (per beat)': 0.25, 'Ring Turn': 0.25, 'Fade (m)': 60.0, 'Speed (walls per beat)': 0.5,
             'Ease': 1.0}


def _fibres(name, z, flip, inputs=None):
    """A sheet of glass fibres running away from the camera down the tunnel (the Cable Bundle turned to the depth:
    its cables start just behind the lens, so a hit's dash is born in view and races away)."""
    lay = add_layer('CABLE_BUNDLE', name, surface='CABLE', palette='STEEL', glow=3.5,
                    loc=(0.0, 21.0, z), rot=(math.pi if flip else 0.0, 0.0, math.pi / 2.0),
                    inputs=dict(FIBRES, **(inputs or {})))
    _colours(lay, MX_Accent='#5ad8ff', MX_Hot='#f2fdff')
    return lay


# ------------------------------------------------------------------------------------ Ducky 3D
@look('FIBER_HUD', 'Fibre HUD', 'The HUD tunnel threaded with optic fibres (round 5: his cable bundle fused with '
      'his HUD): see-through HUD walls with a round hole down the middle flying toward you, and under the floor and '
      'over the ceiling sheets of glass fibres running away down the tunnel, waving gently - every kick and snare a '
      'dash of cyan light born at your feet racing away down them into the depth, the HUD walls in sight glowing on '
      'the hit (Ducky 3D)', 'LIGHTPROBE_PLANE')
def _fiber_hud(stems):
    hud = add_layer('HUD_TUNNEL', 'HUD Tunnel', surface='HUD', palette='STEEL', glow=2.0, loc=(0.0, 0.0, TUNNEL_Z),
                    inputs=HUD_OPEN)
    _colours(hud, MX_Accent='#2f8bff', MX_Hot='#e0f2ff')
    _fibres('Fibres Floor', -2.4, False)
    _fibres('Fibres Ceiling', 3.2, True)
    _cam(mode=3, radius=10.0, target_z=TUNNEL_Z, lens=14.0)


@look('ISO_HUD', 'Isoline Gates', 'HUD gates in the isoline tunnel (round 5: "fuse more presets like this"): the '
      'contour-line land curled into a twisting tunnel round you in magenta and cyan, and inside it HUD walls the '
      'size of the tunnel, each with a hole in its middle, coming at you every two beats - you fly straight through '
      'them - lit on the hit, the land closing in on the kick (Ducky 3D)', 'SELECT_SUBTRACT')
def _iso_hud(stems):
    iso = add_layer('HOLO_TERRAIN', 'Isoline Tunnel', surface='ISOLINE', palette='STEEL', glow=1.6,
                    loc=(0.0, 0.0, TUNNEL_Z), inputs=ISO_TUBE)
    _colours(iso, MX_Accent='#ff2fd0', MX_Hot='#fff0fb', MX_Cool='#2ff0ff', MX_Fire='#ffb02e')
    _knobs(iso, MX_Lines=2.5, MX_Hill=0.25)
    hud = add_layer('HUD_TUNNEL', 'HUD Gates', surface='HUD', palette='STEEL', glow=1.8, loc=(0.0, 0.0, TUNNEL_Z),
                    inputs=HUD_GATES)
    _colours(hud, MX_Accent='#2ff0ff', MX_Hot='#f0feff')
    _cam(mode=3, radius=10.0, target_z=TUNNEL_Z, lens=16.0)


@look('LATTICE_ISO', 'Lattice Isolines', 'The lattice tunnel and the isoline land intertwined (round 5: "intertwine '
      'this with the crt terrain"): the contour-line land wound round you between the lattice\'s two dark bony '
      'tubes, where its wire runs - glowing magenta and cyan lines weaving through the webs - the whole lattice '
      'wringing round you one way on a beat and back on the next while the land twists the other way, every kick a '
      'jolt racing into the depth (Ducky 3D)', 'MOD_SCREW')
def _lattice_iso(stems):
    lat = add_layer('LATTICE_TUNNEL', 'Lattice Tunnel', surface='LATTICE', palette='STEEL', glow=8.0,
                    loc=(0.0, 0.0, TUNNEL_Z),
                    inputs={'Size': 1.0, 'Bass Swell': 0.7, 'Wire': 0.009, 'Wire Sides': 4, 'Light Speed': 180.0,
                            'Light From': 5.0, 'Fade (m)': 88.0, 'Jolt Gain': 1.6, 'Sharpness': 2.0, 'Snare': 0.7,
                            'Lit': 0.35, 'Drop Lit': 0.4, 'Rest Glow': 0.03, 'Drop Glow': 0.8,
                            'Speed (tiles per beat)': 0.0625, 'Ease': 1.0, 'Beat Twist': 9.0, 'Kick Twist': 5.0,
                            'Twist Ease': 3.0})
    groups_v29a.repair()
    _colours(lat, MX_Accent='#2f6bff', MX_Hot='#e2eeff', MX_Metal='#4a4f57')
    _knobs(lat, MX_Gamma=1.2, MX_Base_Glow=0.0, MX_Age_Fade=0.0, MX_Roughness=0.3)
    # (the land round between the bony tubes, 2 and 6 m out: its round 4.2 m, its relief a metre inward)
    iso = add_layer('HOLO_TERRAIN', 'Isoline Land', surface='ISOLINE', palette='STEEL', glow=1.5,
                    loc=(0.0, 0.0, TUNNEL_Z),
                    inputs=dict(ISO_TUBE, **{'Width': 26.4, 'Columns': 160, 'Relief': 1.0, 'Hill Scale': 0.12,
                                             'Valley': 0.5, 'Song Height': 0.9, 'Floor': 0.0,
                                             'Twist (turns per 100 m)': -0.8, 'Roll (turns per bar)': -0.015625,
                                             'Kick Lift': 0.2, 'Fade (m)': 60.0}))
    _colours(iso, MX_Accent='#ff2fd0', MX_Hot='#fff0fb', MX_Cool='#2ff0ff', MX_Fire='#ffb02e')
    _knobs(iso, MX_Lines=3.0, MX_Hill=0.2)
    _cam(mode=3, radius=6.0, target_z=TUNNEL_Z, lens=20.0)


# (his crackle plates and his ring orbit: the tutorials of round 6)
CRACKLE = {'Size': 90.0, 'Resolution': 220, 'Turn (turns per 16 bars)': 0.0, 'Glow Radius': 6.0, 'Bass Breath': 0.6,
           'Rest': 0.5, 'Band Glow': 1.2, 'Curve': 2.0, 'Ring': 2.5, 'Ring Speed': 14.0, 'Ring Reach': 28.0,
           'Kick Plates': 0.05, 'Drop Glow': 0.8, 'Fade (m)': 30.0}
SHARDS = {'Rings': 3, 'Ring Spacing': 3.0, 'Tube': 0.85, 'Ring Segments': 45, 'Tube Segments': 32, 'Keep': 0.6,
          'Thickness': 0.12, 'Layers': 3, 'Layer Gap': 2.4, 'Orbit Radius': 4.5, 'Bars per Lap': 16.0,
          'Ring Step': 6.0, 'Step Ease': 3.0, 'Kick Push': 0.3, 'Lit Shards': 0.06, 'Warm': 0.35, 'Rest': 0.2,
          'Band Glow': 2.0, 'Curve': 2.0, 'Kick Shards': 0.06, 'Kick Glow': 3.0, 'Drop Glow': 0.8, 'Fade (m)': 40.0}
PLAIN_Z = -0.6    # the plain under the orbit camera


@look('CRACKLE_PLAIN', 'Crackle Plain', "Ducky 3D's crackle plates (NOsImPUo1Vk), made by the shader alone: a plain "
      'of dark metal plates with bevelled seams, some filled with brick, flown round low - the seams glowing orange '
      'round the middle and fading into the dark, the glow breathing with the bass and each seam shining with its '
      'band (lows round the middle), every hit a ring of light running out through the seams from the middle and a '
      'new few plates flashing (Ducky 3D)', 'TEXTURE')
def _crackle_plain(stems):
    lay = add_layer('CRACKLE_PLAIN', 'Crackle Plain', surface='CRACKLE', palette='EMBER', glow=2.2,
                    loc=(0.0, 0.0, PLAIN_Z), inputs=CRACKLE)
    _colours(lay, MX_Fire='#ff5a14', MX_Hot='#ffe0b0', MX_Accent='#a8c8ff', MX_Metal='#2b2d31')
    # (his low camera: a slow full orbit, 1.4 m over the plates, looking at the middle)
    _cam(mode=0, radius=8.0, height=0.8, target_z=PLAIN_Z, lens=24.0, orbit_range=360.0, bars_per_orbit=32.0)


@look('SHARD_RINGS', 'Shard Rings', "Ducky 3D's shattered ring orbit (KyTXFZGgtDM): three concentric rings of dark "
      'metal tube, stacked three high, broken away at random, flown round between the inner and the middle ring on '
      'a 14 mm lens - each ring clicking round on the beat its own way, every hit pushing the shards out from their '
      'tubes and flashing a new few, a sparse few glowing blue or red with their band (lows on the inner ring), the '
      'lights riding with you (Ducky 3D)', 'MOD_EXPLODE')
def _shard_rings(stems):
    lay = add_layer('SHARD_RINGS', 'Shard Rings', surface='WAVYTILES', palette='STEEL', glow=2.5,
                    loc=(0.0, -1.5, TUNNEL_Z), inputs=SHARDS)
    _colours(lay, MX_Accent='#2f6bff', MX_Hot='#eef3ff', MX_Fire='#ff2a1a', MX_Metal='#101216')
    _knobs(lay, MX_Roughness=0.28)
    # (the tunnel camera, looking along the orbit: the rings turn round you)
    _cam(mode=3, radius=10.0, target_z=TUNNEL_Z, lens=14.0)


for _k in ('FIBER_HUD', 'ISO_HUD', 'LATTICE_ISO', 'CRACKLE_PLAIN', 'SHARD_RINGS'):
    _section('Ducky 3D', _k)
CAM_BAND.update({'FIBER_HUD': (-10, 10), 'ISO_HUD': (-10, 10), 'LATTICE_ISO': (-10, 10), 'CRACKLE_PLAIN': (4, 35),
                 'SHARD_RINGS': (-10, 10)})
CAM_FRONT.update({'FIBER_HUD': 20, 'ISO_HUD': 20, 'LATTICE_ISO': 20, 'SHARD_RINGS': 20})
