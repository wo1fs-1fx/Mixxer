"""v28 Looks (Ducky 3D, one technique each) - part a: registers the kinds of groups_v28a.py with layers.py (STYLES,
ICONS), the one-click Looks, their camera bands and their section. Each is the whole preset on its own: one technique
on black with the music wired into its own motion, lit by Ducky's light (the rig its preset names: Black Void for the
Spiky Ball, Sun Key for the Ring Cascade, Concert Key for the Network Sphere) with the house stage off.
"""
from . import layers, materials, surfaces_v28a  # noqa: F401  (surfaces_v28a: the Gold and Network surfaces)
from .layers import CAM_BAND, ICONS, LOOK_GROUPS, STYLES, _cam, _mat_of, add_layer, look
from .materials import lin

STYLES.update({
    'SPIKY_BALL': ('MX SpikyBall', 'Spiky Ball', 'Hair-thin glowing spikes from one centre, a dot on every tip: each '
                   'kick shoots a new random few out, the rest ripple with their band (Ducky 3D)'),
    'RING_CASCADE': ('MX RingCascade', 'Ring Cascade', 'Nested gold rings, each turned once more than the one inside '
                     'it: the turn steps on every beat, the outer rings swinging furthest, a line inside each ring '
                     'glowing with its band (Ducky 3D)'),
    'NETWORK_SPHERE': ('MX NetworkSphere', 'Network Sphere', 'A web of thin wires and node spheres round a core rimmed '
                       'with a ring of light: the ring flares on the kick, the nodes twinkle on the hats, the web '
                       'breathes with the bass (Ducky 3D)'),
})
ICONS.update({'SPIKY_BALL': 'PARTICLES', 'RING_CASCADE': 'ORIENTATION_GIMBAL', 'NETWORK_SPHERE': 'MESH_ICOSPHERE'})

NEW = []        # the v28 Looks of this part, in panel order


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


def _knobs(lay, **values):
    """The layer's material knobs by name ('MX_Base_Glow' -> 'MX Base Glow'): numbers, or '#rrggbb' colours."""
    mat = _mat_of(lay)
    for nm, v in values.items():
        k = materials.knob(mat, nm.replace('_', ' '))
        if k is not None:
            k.default_value = lin(v) + (1.0,) if isinstance(v, str) else v


# ------------------------------------------------------------------------------------ Ducky 3D
@look('SPIKY_BALL', 'Spiky Ball', 'An urchin of hair-thin glowing spikes, dark toward the centre, a dot of light on '
      'every tip: each kick shoots a new random few out and they fall back, their tips flaring, the snare a smaller '
      'few; the rest ripple with their band (lows round the middle, highs at the poles) and the drop shoots more of '
      'them further (Ducky 3D)', 'PARTICLES')
def _spiky_ball(stems):
    lay = add_layer('SPIKY_BALL', 'Spiky Ball', surface='VEIL', palette='STEEL', glow=6.5, loc=(0, 0, 0.4),
                    inputs={'Detail': 3, 'Length': 1.5, 'Thickness': 0.003, 'Dot Size': 0.022, 'Dark Core': 0.35,
                            'Curve': 2.0, 'Share': 0.12, 'Reach': 2.6, 'Drop Share': 0.2, 'Drop Reach': 3.2,
                            'Answer Share': 0.05, 'Answer Reach': 1.8, 'Tip Flare': 5.0, 'Tip Glow': 0.15,
                            'Band Ripple': 0.15, 'Bass Swell': 0.25, 'Spin (turns per bar)': 0.03, 'Bar Turn': 0.03,
                            'Tilt': 0.35})
    _knobs(lay, MX_Accent='#9fd8ff', MX_Hot='#eef8ff', MX_Base_Glow=0.6, MX_Gamma=2.0, MX_Age_Fade=0.0)
    _cam(mode=1, radius=11.0, height=0.4, target_z=0.4, lens=50.0)


@look('RING_CASCADE', 'Ring Cascade', 'Fifteen nested gold rings, each turned once more than the one inside it, so '
      'they wind into spirals and fans under one wide sun: the turn steps on every beat - the outer rings swinging '
      'furthest - and each kick nudges it on; a fine line inside each ring glows with its band (lows inside, highs '
      'outside) and the drop takes bigger steps (Ducky 3D)', 'ORIENTATION_GIMBAL')
def _ring_cascade(stems):
    lay = add_layer('RING_CASCADE', 'Ring Cascade', surface='GOLD', palette='GOLD', glow=2.5, loc=(0, 0, 0.4),
                    inputs={'Source': 'Drums', 'Rings': 15, 'Radius': 0.45, 'Spacing': 1.12, 'Band Height': 0.2,
                            'Band Thickness': 0.05, 'Resolution': 96, 'Curve': 2.5, 'Band Light': 1.0,
                            'Hit Light': 1.0, 'Edge Width': 0.003, 'Even Swing': 1.0})
    _knobs(lay, MX_Roughness=0.3, MX_Gamma=2.2)
    _cam(mode=1, radius=10.0, height=5.2, target_z=0.4, lens=50.0)


@look('NETWORK_SPHERE', 'Network Sphere', 'An irregular web of thin dark wires and small node spheres round a big '
      'core whose rim is a ring of light: the ring flares and swells on every kick, the nodes twinkle on the hats (a '
      'lit node glows with its band), the web breathes with the bass and re-forms on every bar (Ducky 3D)',
      'MESH_ICOSPHERE')
def _network_sphere(stems):
    lay = add_layer('NETWORK_SPHERE', 'Network Sphere', surface='NETWORK', palette='SICK', glow=10.0, loc=(0, 0, 0.4),
                    inputs={'Nodes': 220, 'Radius': 2.0, 'Bumps': 0.2, 'Bump Size': 1.5, 'Wire Thickness': 0.0055,
                            'Node Size': 0.05, 'Node Glow': 1.0, 'Band Light': 0.65, 'Curve': 1.6, 'Core Size': 0.4,
                            'Core Glow': 1.0, 'Kick Flare': 1.5, 'Kick Swell': 0.08, 'Twinkle': 0.12,
                            'Hit Twinkle': 0.3, 'Breath': 1.0, 'Re-form': 0.35, 'Spin (turns per bar)': 0.02})
    _knobs(lay, MX_Accent='#2ee6a6', MX_Hot='#d6ffe4')
    _cam(mode=1, radius=12.0, height=1.0, target_z=0.4, lens=50.0)


_section('Ducky 3D', 'SPIKY_BALL')
_section('Ducky 3D', 'RING_CASCADE')
_section('Ducky 3D', 'NETWORK_SPHERE')
CAM_BAND.update({'SPIKY_BALL': (-30, 60), 'RING_CASCADE': (10, 60), 'NETWORK_SPHERE': (-20, 50)})
