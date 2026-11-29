"""v29 Looks (part c), lit from within: registers the kinds of groups_v29c.py with layers.py (STYLES, ICONS), the
one-click Looks, their camera bands and their sections. Each Look is the whole preset on its own: a dark structure
round a light, the music wired into the structure and its light, lit only by the light inside it (Ducky 3D's rig
DK_CORE, CGMatter's CGM_LANTERN with the presets' INSIDE options: its near-point light sits at the Look's origin, in
the core). Two layers each, like Core Bloom: the structure, and
the core on a layer of its own that casts no shadow, so the light gets out while the structure cuts its rays.
"""
from . import groups_v29c, layers, materials, surfaces_v29c  # noqa: F401  (surfaces_v29c: their surfaces)
from .layers import CAM_BAND, ICONS, LOOK_GROUPS, STYLES, _cam, _mat_of, add_layer, look
from .materials import lin

STYLES.update({
    'DATA_BLOOM': ('MX DataBloom', 'Data Bloom', 'A bloom of dark metal tubes and smoked-glass fibres opening toward '
                   'you out of a core of light: every hit is a pulse born at the core racing out along every fibre, '
                   'each fibre its band, the beat\'s data packets between (Ducky 3D)'),
    'MENGER_LANTERN': ('MX MengerLantern', 'Menger Lantern', 'A Menger sponge of dark stone round a light that throws '
                       'a lattice of beams out through its tunnels: a quarter turn every bar sweeps them through the '
                       'haze, the bass breathes its blocks apart (CGMatter)'),
    'GYROID_CORE': ('MX GyroidCore', 'Gyroid Core', 'A dark ceramic gyroid lattice clipped to a sphere round a hot '
                    'core: its tunnels throw the light out, the inner walls glow hotter on every hit, the walls swell '
                    'with the bass (CGMatter)'),
})
ICONS.update({'DATA_BLOOM': 'OUTLINER_DATA_CURVES', 'MENGER_LANTERN': 'MOD_REMESH', 'GYROID_CORE': 'MESH_UVSPHERE'})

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
            k.default_value = lin(hx) + (1.0,)


def _pair(key, label, surface, palette, loc, ins, show, colours):
    """The structure and its core, two layers of one kind: the core casts no shadow (the rig's light inside it gets
    out; a see-through core in the shadows would cost seconds a frame)."""
    lay = add_layer(key, label, surface=surface, palette=palette, glow=1.0, loc=loc, inputs=dict(ins, Show=show))
    core = add_layer(key, label + ' Core', surface=surface, palette=palette, glow=1.0, loc=loc,
                     inputs=dict(ins, Show='Core'))
    core.visible_shadow = False
    groups_v29c.repair()                            # (the traced paths and meshes: made again if a file lost them)
    for o in (lay, core):
        _colours(o, **colours)
    return lay, core


# ------------------------------------------------------------------------------------ Ducky 3D
@look('DATA_BLOOM', 'Data Bloom', 'A bloom of 420 dark metal tubes and smoked-glass fibres opening toward you out of '
      'a core of light that cuts rays through the haze between them: every hit is a pulse born at the core that races '
      'out along every fibre, each fibre as bright as its band, the beat\'s packets of data streaming out between the '
      'hits and thicker in the drop; the core swells and blazes on the hit, the bloom turns slowly about its axis with '
      'a lurch on the beat and opens wider in the drop (Ducky 3D)', 'OUTLINER_DATA_CURVES')
def _data_bloom(stems):
    ins = {'Size': 1.0, 'Tube Radius': 0.017, 'Fibres': 0.34, 'Smooth': 2, 'Root Taper': 1.8, 'Tube Sides': 5,
           'Light Speed': 6.0, 'Pulse Glow': 2.5, 'Snare Pulses': 0.7, 'Traffic': 0.4, 'Packets (per beat)': 4.0,
           'Packet Length': 0.3, 'Calm': 0.15, 'Drop Glow': 0.8, 'Curve': 1.5, 'Turn (turns per bar)': 0.02,
           'Beat Lurch': 0.015, 'Drop Open': 0.1, 'Kick Push': 0.025, 'Core Size': 0.3, 'Kick Swell': 0.3,
           'Kick Blaze': 2.5, 'Core Glow': 6.0, 'Churn': 0.2, 'Bass Churn': 0.8}
    _pair('DATA_BLOOM', 'Data Bloom', 'DATABLOOM', 'STEEL', (0, 0, 0.6), ins, 'Tangle',
          {'MX_Accent': '#3fa6ff', 'MX_Hot': '#d6f3ff'})
    _cam(mode=1, radius=6.5, height=2.6, target_z=0.6, lens=28.0)


# ------------------------------------------------------------------------------------ CGMatter
@look('MENGER_LANTERN', 'Menger Lantern', 'A level-3 Menger sponge of dark weathered stone round a light trapped in '
      'its hollow centre, throwing a lattice of beams out through every tunnel into the haze: the light blazes on '
      'the kick, the sponge turns a quarter turn on an eased step every bar so its beams sweep the haze and settle, '
      'the bass breathes its blocks apart so light pours out of the cracks (more in the drop), a few cells glow with '
      'their bands (CGMatter)', 'MOD_REMESH')
def _menger_lantern(stems):
    ins = {'Size': 2.4, 'Quarter Turns (per bar)': 1.0, 'Snap': 3.0, 'Spin (turns per bar)': 0.01,
           'Bass Breath': 0.03, 'Fine Breath': 0.4, 'Drop Open': 0.02, 'Kick Push': 0.006, 'Glowing Cells': 0.006,
           'Cell Glow': 2.5, 'Drop Cells': 1.0, 'Curve': 1.6, 'Core Size': 0.14, 'Kick Swell': 0.35,
           'Kick Blaze': 2.5, 'Core Glow': 8.0, 'Churn': 0.3, 'Bass Churn': 0.8}
    _pair('MENGER_LANTERN', 'Menger Lantern', 'MENGER', 'EMBER', (0, 0, 0.8), ins, 'Sponge',
          {'MX_Accent': '#ffb066', 'MX_Hot': '#ffe6c4'})
    _cam(mode=1, radius=8.0, height=2.4, target_z=0.8, lens=35.0)


@look('GYROID_CORE', 'Gyroid Core', 'A dark ceramic gyroid lattice clipped to a sphere round a white-hot core, its '
      'tunnels throwing the light out into the haze: the core and its light blaze on the kick and a wave of heat '
      'rises out through the inner walls, banked low when it is calm and hot in the drop, the walls swell with the '
      'bass and thin in the drop to let more light out, it turns slowly with a lurch on the beat (CGMatter)',
      'MESH_UVSPHERE')
def _gyroid_core(stems):
    ins = {'Size': 1.2, 'Turn (turns per bar)': 0.03, 'Beat Lurch': 0.02, 'Bass Swell': 0.035, 'Drop Open': 0.035,
           'Heat': 4.0, 'Heat Inner': 0.25, 'Heat Outer': 0.85, 'Kick Heat': 1.5, 'Heat Speed': 4.0,
           'Core Size': 0.09, 'Kick Swell': 0.35, 'Kick Blaze': 2.5, 'Core Glow': 8.0, 'Churn': 0.3,
           'Bass Churn': 0.8}
    _pair('GYROID_CORE', 'Gyroid Core', 'GYROID', 'EMBER', (0, 0, 0.6), ins, 'Lattice',
          {'MX_Accent': '#ffad59', 'MX_Hot': '#fff0d6'})
    _cam(mode=1, radius=7.6, height=1.6, target_z=0.6, lens=50.0)


_section('Ducky 3D', 'DATA_BLOOM')
_section('CGMatter', 'MENGER_LANTERN')
_section('CGMatter', 'GYROID_CORE')
CAM_BAND.update({'DATA_BLOOM': (5, 50), 'MENGER_LANTERN': (0, 45), 'GYROID_CORE': (-10, 45)})
