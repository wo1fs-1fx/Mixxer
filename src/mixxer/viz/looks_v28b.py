"""v28 Looks (Ducky 3D, one technique each) - part b: registers the kinds of groups_v28b.py with layers.py (STYLES,
ICONS), the one-click Looks, their camera bands and their section. Each Look is the whole preset: one technique of
Ducky 3D's alone on black in his light, the music wired into the technique itself. Their own material is the Circuit
Board surface of surfaces_v28b.py (the Glitch Looks wear the house Phosphor, without its scan lines).

v29 (the user's review): the Glitch Panels more detailed and flown at a constant speed from the tempo, and three more
of the same kind - smaller panels (Glitch Grid), panels bigger than the frame (Glitch Wall) and a tunnel of them whose
hits race down its walls (Glitch Tunnel); the Core Ring without the board under it, its camera tilted off the
vertical so the drift and the snare shake no longer roll the mandala.
"""
import math

from . import materials, surfaces_v28b  # noqa: F401  (the Circuit Board surface)
from .layers import CAM_BAND, CAM_FRONT, ICONS, LOOK_GROUPS, STYLE_INPUTS, STYLES, _cam, _mat_of, add_layer, look

STYLES.update({
    'CIRCUIT_BOARD': ('MX Circuit', 'Circuit Board', 'A chip on a dark circuit board, glass data wires stepping out '
                      'from it: every hit bursts out of the chip and races along every wire, each wire carrying its '
                      "band's history (Ducky 3D)"),
    'CORE_RING': ('MX Circuit', 'Core Ring', 'A glowing core ring in the middle of three rings of circuit wires, '
                  'symmetric like a mandala, alone on black seen from above: every hit flashes the core and ripples '
                  'out through all the rings (Ducky 3D; the Circuit Board kind with Layout: Ring, no board)'),
    'GLITCH_PANELS': ('MX GlitchPanels', 'Glitch Panels', 'A row of hologram wire grids dressed like a HUD, flown '
                      'through at a steady speed from the tempo, dots and squares popping on and off in patches: a '
                      'new pattern on every beat, more pops on the hats and the snare (Ducky 3D)'),
    'GLITCH_GRID': ('MX GlitchPanels', 'Glitch Grid', 'Small hologram panels round an open middle, flown through at a '
                    'steady speed from the tempo, each with its own dial and read-out (Ducky 3D; the Glitch Panels '
                    'kind with Size 0.33)'),
    'GLITCH_WALL': ('MX GlitchPanels', 'Glitch Wall', 'Hologram walls bigger than the frame flown through one after '
                    'another, a reticle round the flight line (Ducky 3D; the Glitch Panels kind with Layout: Wall)'),
    'GLITCH_TUNNEL': ('MX GlitchPanels', 'Glitch Tunnel', 'A tunnel lined with hologram panels flown down: every hit '
                      'races away down its walls as light (Ducky 3D; the Glitch Panels kind with Layout: Tunnel)'),
})
ICONS.update({'CIRCUIT_BOARD': 'MEMORY', 'CORE_RING': 'PROP_CON', 'GLITCH_PANELS': 'MOD_LATTICE',
              'GLITCH_GRID': 'MESH_GRID', 'GLITCH_WALL': 'IMAGE_PLANE', 'GLITCH_TUNNEL': 'VIEW_PERSPECTIVE'})

# the Glitch Looks' own inputs: his row (Ducky 3D's values, the music as in v28), and the three new layouts on top
GLITCH_ROW = {'Layout': 'Row', 'Size': 1.0, 'Panels': 8, 'Spacing': 5.0, 'Width': 2.0, 'Height': 3.5, 'Gap': 0.12,
              'Scatter': 0.0, 'Open Middle': False, 'Columns': 28, 'Rows': 46, 'Square Columns': 10,
              'Square Rows': 16, 'Detail': 1.0, 'Back Layer': 1.0, 'Back Offset': 0.35, 'Every': 'Beat',
              'Noise Scale': 1.7, 'Dots': 0.55, 'Squares': 0.62, 'Shimmer': 0.12, 'Hats Pops': 0.04,
              'Snare Pops': 0.08, 'Kick Flash': 0.5, 'Drop Pops': 0.03, 'Drop Glow': 0.6, 'Light Speed': 0.0,
              'Speed': 1.0, 'Ease': 1.0, 'Fade (m)': 12.0, 'Thickness': 0.004, 'Dot Size': 0.015, 'Square Size': 0.1,
              'Forward': 0.16, 'Tube Sides': 4}
GLITCH_GRID = dict(GLITCH_ROW, **{'Size': 0.33, 'Width': 6.6, 'Height': 4.2, 'Scatter': 0.3, 'Open Middle': True,
                                  'Panels': 6, 'Spacing': 4.5, 'Columns': 18, 'Rows': 11, 'Square Columns': 7,
                                  'Square Rows': 4, 'Fade (m)': 9.0})
GLITCH_WALL = dict(GLITCH_ROW, **{'Layout': 'Wall', 'Width': 16.0, 'Height': 9.0, 'Panels': 6, 'Spacing': 6.0,
                                  'Columns': 24, 'Rows': 14, 'Square Columns': 12, 'Square Rows': 7, 'Squares': 0.66,
                                  'Thickness': 0.0022, 'Dot Size': 0.009, 'Square Size': 0.05, 'Fade (m)': 9.0})
GLITCH_TUNNEL = dict(GLITCH_ROW, **{'Layout': 'Tunnel', 'Width': 4.0, 'Walls': 4, 'Panels': 8, 'Spacing': 4.5,
                                    'Columns': 14, 'Rows': 14, 'Square Columns': 7, 'Square Rows': 7,
                                    'Light Speed': 90.0, 'Kick Flash': 2.0, 'Fade (m)': 30.0})
# (the kinds that share a group come from any menu laid out as their Look)
STYLE_INPUTS['CORE_RING'] = {'Layout': 'Ring', 'Board': False}
STYLE_INPUTS.update({'GLITCH_GRID': GLITCH_GRID, 'GLITCH_WALL': GLITCH_WALL, 'GLITCH_TUNNEL': GLITCH_TUNNEL})

NEW = []        # the v28 Looks of this part, in panel order
NEW29 = []      # v29: the Looks this part added (after the Glitch Panels in the panel)


def _section(artist, key, after=None):
    """The Look into its artist's section of the Looks panel: last, or after another of its Looks (and the ones this
    part already put after it)."""
    for title, keys in LOOK_GROUPS:
        if title == artist:
            if key not in keys:
                at = len(keys)
                if after in keys:
                    at = keys.index(after) + 1
                    while at < len(keys) and keys[at] in NEW29:
                        at += 1
                keys.insert(at, key)
            break
    else:
        LOOK_GROUPS.append((artist, [key]))
    lst = NEW29 if after else NEW
    if key not in lst:
        lst.append(key)


def _colours(mat, **cols):
    """The Look's own colours to start from ('MX_Accent' -> 'MX Accent'; the palette menu changes the accent and the
    hot colour like any Look's)."""
    for nm, h in cols.items():
        k = materials.knob(mat, nm.replace('_', ' '))
        if k is not None:
            k.default_value = materials.lin(h) + (1.0,)


def _knobs(lay, **values):
    """The layer's material knobs by name ('MX_Base_Glow' -> 'MX Base Glow')."""
    mat = _mat_of(lay)
    for nm, v in values.items():
        k = materials.knob(mat, nm.replace('_', ' '))
        if k is not None:
            k.default_value = v


# ------------------------------------------------------------------------------------ Ducky 3D
@look('CIRCUIT_BOARD', 'Circuit Board', 'A chip with a brushed lid on a dark board of bevelled cells, smoked-glass '
      'data wires stepping out from it like circuit traces, dark until data passes: every hit bursts out of the chip '
      "and races along every wire, each wire carrying its band's history, the snare and the hats as faster traffic "
      'on some of them, his own slow pulses underneath (Ducky 3D)', 'MEMORY')
def _circuit_board(stems):
    lay = add_layer('CIRCUIT_BOARD', 'Circuit Board', surface='CIRCUIT', palette='STEEL', glow=2.2,
                    loc=(0.0, 0.0, 0.0), rot=(0.0, 0.0, math.radians(-38.0)),
                    inputs={'Layout': 'Board', 'Board': True, 'Wires': 56, 'Points': 72, 'Chip Size': 2.6,
                            'Reach': 6.5, 'Jog': 1.1, 'Jog Cells': 0.85, 'Travel (beats)': 1.0, 'Burst': 2.2,
                            'Fade': 0.7, 'Kick': 0.8, 'Band Glow': 0.4, 'Curve': 5.0, 'Traffic': 0.3,
                            'Traffic Speed': 2.0, 'Snare': 0.9, 'Hats': 0.7, 'Flow': 0.12, 'Flow Speed': 0.2,
                            'Drop Glow': 0.5, 'Bass Swell': 0.3, 'Core Flash': 1.0, 'Thickness': 0.028,
                            'Tube Sides': 8})
    mat = _mat_of(lay)
    _colours(mat, MX_Accent='#3fa6ff', MX_Hot='#8ad0ff', MX_Board='#0a1110', MX_Pads='#2a3a33',
             MX_Glass='#7f8ea0')
    _knobs(lay, MX_Base_Glow=0.35, MX_Gamma=1.2, MX_Age_Fade=0.0, MX_Roughness=0.06)
    # his three-quarter view (the board turned -38), with the house's drift, shake and punch
    _cam(mode=1, radius=9.0, height=4.8, target_z=0.2, lens=45.0, drift=0.35, shake=0.03, punch=0.06,
         drop_zoom=0.12)


@look('CORE_RING', 'Core Ring', 'His CPU board as a mandala alone on black, seen from above: a round chip with a '
      'glowing core ring in three rings of glass wires and concentric traces, gold vias at their ends: every hit '
      'flashes the core and ripples out through all the rings in gold, each wire carrying its band (lows inside, '
      'highs outside), his slow cool pulses underneath (Ducky 3D)', 'PROP_CON')
def _core_ring(stems):
    lay = add_layer('CORE_RING', 'Core Ring', surface='CIRCUIT', palette='STEEL', glow=3.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Layout': 'Ring', 'Board': False, 'Symmetry': 8, 'Ring Wires': 48, 'Ring Reach': 9.0,
                            'Step': 0.07, 'Jog': 1.1, 'Jog Cells': 0.75, 'Travel (beats)': 1.5, 'Burst': 2.0,
                            'Fade': 0.6, 'Kick': 1.6, 'Band Glow': 0.45, 'Curve': 4.0, 'Traffic': 0.3,
                            'Traffic Speed': 2.0, 'Snare': 0.9, 'Hats': 0.7, 'Flow': 0.12, 'Flow Speed': 0.25,
                            'Drop Glow': 0.8, 'Bass Swell': 0.4, 'Core Flash': 1.0, 'Thickness': 0.026,
                            'Tube Sides': 6})
    mat = _mat_of(lay)
    _colours(mat, MX_Accent='#3fa6ff', MX_Hot='#ffab3d', MX_Board='#0a0b0d', MX_Pads='#26292d',
             MX_Glass='#7f8ea0')
    _knobs(lay, MX_Base_Glow=0.35, MX_Gamma=1.2, MX_Age_Fade=0.0, MX_Roughness=0.06)
    # his top view, tilted 16 degrees: looking straight down, the drift and the snare shake rolled the whole mandala
    # (24 degrees, up to 2 a frame); tilted, the drift is a slow sway of 2 degrees. No shake, punch or drop zoom: the
    # kick is the core's flash. v30 (your note): the camera orbits the ring all the time, a turn every 8 bars, and
    # every kick pushes it on round (eased) - the beat drives it
    _cam(mode=0, orbit_range=360.0, bars_per_orbit=8.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=3.0,
         radius=10.0, height=34.0, target_z=0.0, lens=50.0, drift=0.35, shake=0.0, punch=0.0, drop_zoom=0.0)


def _glitch(key, label, inputs, loc, lens, glow=2.6):
    """A Glitch Look: the panels in the house Phosphor (light only, opaque: a crossing of two wires is no brighter
    than a wire; no scan lines - his panels are clean), his cold blue, the camera flying down the row (mode 3, the
    house snare shake)."""
    lay = add_layer(key, label, surface='PHOSPHOR', palette='STEEL', glow=glow, loc=loc, inputs=inputs)
    _colours(_mat_of(lay), MX_Accent='#7cb6ff', MX_Hot='#e2f1ff')
    _knobs(lay, MX_Gamma=1.3, MX_Age_Fade=0.3, MX_Base_Glow=0.0, MX_Scanlines=0.0)
    _cam(mode=3, radius=10.0, target_z=0.3, lens=lens, shake=0.03)


@look('GLITCH_PANELS', 'Glitch Panels', 'Flying down a row of hologram wire grids at a steady speed from the tempo, '
      'each panel dressed like a HUD - frames, corner brackets, sub-panels with a finer grid, tick rows, a turning '
      'dial and a read-out of the spectrum, plus marks set back behind - its dots and squares popping on and off in '
      'patches: the pattern reshuffles on every beat, the hats pop more dots, the snare more squares, the kick '
      'flashes the wires, the drop brightens and thickens the popping (Ducky 3D)', 'MOD_LATTICE')
def _glitch_panels(stems):
    _glitch('GLITCH_PANELS', 'Glitch Panels', GLITCH_ROW, (0.0, 1.75, 0.3), 40.0)   # (3.25 m before the first panel)


@look('GLITCH_GRID', 'Glitch Grid', 'Small hologram panels, three by three round an open middle, flown through at a '
      'steady speed from the tempo, each with its own frames, dial and read-out of the spectrum: the dots pop on the '
      'hats, the squares on the snare, the kick flashes the wires, a new pattern on every beat (Ducky 3D)',
      'MESH_GRID')
def _glitch_grid(stems):
    _glitch('GLITCH_GRID', 'Glitch Grid', GLITCH_GRID, (0.0, 1.5, 0.3), 28.0)


@look('GLITCH_WALL', 'Glitch Wall', 'Hologram walls bigger than the frame flown through one after another at a '
      'steady speed from the tempo, a turning reticle round the flight line, sub-panels, dials and read-outs across '
      'them: the dots pop on the hats, the squares on the snare, the kick flashes the wires, a new pattern on every '
      'beat (Ducky 3D)', 'IMAGE_PLANE')
def _glitch_wall(stems):
    _glitch('GLITCH_WALL', 'Glitch Wall', GLITCH_WALL, (0.0, 2.0, 0.3), 24.0)


@look('GLITCH_TUNNEL', 'Glitch Tunnel', 'A square tunnel lined with hologram panels, flown down at a steady speed '
      'from the tempo: every kick is a ring of light born at the front that races away down the walls, the dots and '
      'squares popping after it on the hats and the snare, the read-outs showing the spectrum (Ducky 3D)',
      'VIEW_PERSPECTIVE')
def _glitch_tunnel(stems):
    # (the light born 2.5 m ahead of the lens; the walls dimmer at rest, so the hits' light racing down them reads)
    _glitch('GLITCH_TUNNEL', 'Glitch Tunnel', GLITCH_TUNNEL, (0.0, 1.0, 0.3), 20.0, glow=2.1)


_section('Ducky 3D', 'CIRCUIT_BOARD')
_section('Ducky 3D', 'CORE_RING')
_section('Ducky 3D', 'GLITCH_PANELS')
for _k in ('GLITCH_GRID', 'GLITCH_WALL', 'GLITCH_TUNNEL'):
    _section('Ducky 3D', _k, after='GLITCH_PANELS')
CAM_BAND.update({'CIRCUIT_BOARD': (15, 60), 'CORE_RING': (70, 90), 'GLITCH_PANELS': (-10, 10),
                 'GLITCH_GRID': (-10, 10), 'GLITCH_WALL': (-10, 10), 'GLITCH_TUNNEL': (-10, 10)})
CAM_FRONT.update({'GLITCH_PANELS': 30, 'GLITCH_GRID': 30, 'GLITCH_WALL': 25, 'GLITCH_TUNNEL': 20})
