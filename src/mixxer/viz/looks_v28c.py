"""v28 Looks (Ducky 3D, one technique each) - part c: registers the kinds of groups_v28c.py with layers.py (STYLES,
ICONS), the one-click Looks, their camera bands and their section. Each Look is the whole preset on its own: one
technique on black, the music wired into the technique itself, lit by Ducky 3D's own light (the rig).
"""
from . import groups_v28c, layers, materials, surfaces_v28c  # noqa: F401  (surfaces_v28c: the Plasma Orb surface)
from .layers import CAM_BAND, CAM_FRONT, ICONS, LOOK_GROUPS, STYLES, _cam, _mat_of, add_layer, look  # noqa: F401
from .materials import lin

STYLES.update({
    'VORTEX_STRANDS': ('MX VortexStrands', 'Vortex Strands', 'A galaxy of hair-thin glowing strands, the frozen flight '
                       'paths of particles in a vortex: each hit launches a bright wave of long strands and throws '
                       'every head forward, an arm a band (Ducky 3D)'),
    'PLASMA_ORB': ('MX PlasmaOrb', 'Plasma Orb', 'A glass orb of plasma in a machined collar: tendrils from a '
                   'white-hot electrode to the glass, struck anew on every hit, a band each, drifting along the glass '
                   'between the hits (Ducky 3D)'),
    'CORE_BLOOM': ('MX CoreBloom', 'Core Bloom', 'A cage of dark metal tubes wound round a churning plasma core, its '
                   'light cutting rays through the haze: the core blazes on every hit, the roots glow with their '
                   'bands, the cage lurches on the beat and opens in the drop (Ducky 3D)'),
})
ICONS.update({'VORTEX_STRANDS': 'FORCE_VORTEX', 'PLASMA_ORB': 'MATSPHERE', 'CORE_BLOOM': 'LIGHT_POINT'})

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


def _colours(lay, **cols):
    """The layer material's colour knobs by name ('MX_Accent' -> 'MX Accent') from hex."""
    mat = _mat_of(lay)
    for nm, hx in cols.items():
        k = materials.knob(mat, nm.replace('_', ' '))
        if k is not None:
            k.default_value = lin(hx) + (1.0,)


def _knobs(lay, **values):
    mat = _mat_of(lay)
    for nm, v in values.items():
        k = materials.knob(mat, nm.replace('_', ' '))
        if k is not None:
            k.default_value = v


# ------------------------------------------------------------------------------------ Ducky 3D
@look('VORTEX_STRANDS', 'Vortex Strands', 'A galaxy of thousands of hair-thin glowing strands - the frozen flight '
      'paths of particles shot through a vortex - each launched along its path and carrying the band and the hit of '
      'the moment it left: a hit launches a bright wave of long strands and throws every head forward, the quiet '
      'leaves short dim ones, the spin surges on the beat and the bass warps the disc (Ducky 3D)', 'FORCE_VORTEX')
def _vortex_strands(stems):
    lay = add_layer('VORTEX_STRANDS', 'Vortex Strands', surface='VEIL', palette='STEEL', glow=1.6, loc=(0, 0, 0.4),
                    inputs={'Size': 1.0, 'Flatten': 0.3, 'Bass Warp': 0.25, 'Curve': 1.4, 'Strands': 2400,
                            'Points': 14, 'Life (s)': 1.6, 'Spawn': 0.3, 'Draw': 0.3, 'Kick Rush': 0.18,
                            'Beat Rush': 0.08, 'Drop Rush': 0.35, 'Launch': 0.45, 'Reach': 0.3, 'Band Reach': 0.35,
                            'Kick Reach': 0.45, 'Drop Reach': 0.3, 'Kick Flash': 3.0, 'Settle (s)': 0.3,
                            'Head Flash': 1.2, 'Drop Glow': 0.5, 'Spin (turns per bar)': 0.015, 'Beat Turn': 0.012,
                            'Thickness': 0.0016})
    groups_v28c.repair()                            # (the traced paths: made again if a file lost them)
    _colours(lay, MX_Accent='#3ad7ff', MX_Hot='#8eeaff')
    _knobs(lay, MX_Gamma=1.3, MX_Age_Fade=0.3)
    _cam(mode=1, radius=7.6, height=4.4, target_z=0.4, lens=50.0)


ORB_Z = -1.6 + groups_v28c.COLLAR_Z            # the orb's centre, its collar standing on the floor (-1.6)


@look('PLASMA_ORB', 'Plasma Orb', 'A clear glass orb full of plasma resting in a machined collar: tendrils from a '
      'white-hot electrode to the glass, hot pink at the core, violet, cyan where they touch the glass - each hit '
      'strikes them anew, bright then settling, each tendril a band, the hats flicker them, the bass swells them '
      'sideways and between the hits they drift along the glass (Ducky 3D)', 'MATSPHERE')
def _plasma_orb(stems):
    lay = add_layer('PLASMA_ORB', 'Plasma Orb', surface='PLASMA', palette='TOXIC', glow=2.0, loc=(0, 0, ORB_Z),
                    inputs={'Radius': 1.0, 'Collar': True, 'Curve': 1.5, 'Tendrils': 12, 'Points': 36, 'Wisps': 2,
                            'Forks': 2, 'Spread': 0.9, 'Curl': 0.28, 'Drift': 0.03, 'Bass Wobble': 0.1,
                            'Calm': 0.45, 'Threshold': 0.3, 'Strike Glow': 2.5, 'Settle (s)': 0.3,
                            'Hats Flicker': 0.6, 'Drop Glow': 0.8, 'Electrode': 0.075, 'Kick Flare': 0.6,
                            'Core Glow': 4.0, 'Thickness': 0.006, 'Wisp Thickness': 0.0022, 'Show': 'Plasma'})
    _colours(lay, MX_Accent='#7a2cff', MX_Hot='#ffd2f2', MX_Rim='#2aa8ff')
    # the glass as a layer of its own, blended: smooth and see-through (a dithered thin glass is grainy in EEVEE)
    glass = add_layer('PLASMA_ORB', 'Plasma Orb Glass', surface='ORBGLASS', palette='TOXIC', glow=2.0,
                      loc=(0, 0, ORB_Z), inputs={'Show': 'Glass', 'Radius': 1.0, 'Collar': False})
    _colours(glass, MX_Accent='#7a2cff', MX_Hot='#ffd2f2', MX_Rim='#2aa8ff')
    _cam(mode=1, radius=13.2, height=ORB_Z + 0.55, target_z=ORB_Z - 0.12, lens=85.0)


@look('CORE_BLOOM', 'Core Bloom', 'A cage of dark metal tubes wound round a churning plasma core, violet to '
      'white-hot, the light inside it cutting rays through the haze: the core swells and blazes on every hit, the '
      'plasma churns with the bass, each tube\'s root glows with its band, the cage turns slowly with a lurch on the '
      'beat and opens in the drop (Ducky 3D)', 'LIGHT_POINT')
def _core_bloom(stems):
    # (v28: two layers of the kind - the cage, and the core on its own casting no shadow, so the rig's light inside
    # it gets out while every tube still casts its ray; a see-through core in the shadows cost ~10 s a frame)
    ins = {'Size': 1.0, 'Tube Radius': 0.022, 'Smooth': 3, 'Tube Sides': 6, 'Turn (turns per bar)': 0.0625,
           'Beat Lurch': 0.03, 'Drop Open': 0.12, 'Kick Push': 0.03, 'Core Size': 0.32, 'Kick Swell': 0.3,
           'Kick Blaze': 2.5, 'Core Glow': 6.0, 'Churn': 0.15, 'Bass Churn': 0.9, 'Root Glow': 3.0,
           'Root Length': 0.12, 'Curve': 1.6}
    lay = add_layer('CORE_BLOOM', 'Core Bloom', surface='COREBLOOM', palette='TOXIC', glow=1.0, loc=(0, 0, 0.4),
                    inputs=dict(ins, Show='Cage'))
    core = add_layer('CORE_BLOOM', 'Core Bloom Core', surface='COREBLOOM', palette='TOXIC', glow=1.0,
                     loc=(0, 0, 0.4), inputs=dict(ins, Show='Core'))
    core.visible_shadow = False
    groups_v28c.repair()
    for o in (lay, core):
        _colours(o, MX_Accent='#a64dff', MX_Hot='#ffe9ff')
    _cam(mode=1, radius=8.3, height=5.2, target_z=0.5, lens=40.0)


_section('Ducky 3D', 'VORTEX_STRANDS')
_section('Ducky 3D', 'PLASMA_ORB')
_section('Ducky 3D', 'CORE_BLOOM')
CAM_BAND.update({'VORTEX_STRANDS': (15, 60), 'PLASMA_ORB': (-5, 25), 'CORE_BLOOM': (15, 60)})
