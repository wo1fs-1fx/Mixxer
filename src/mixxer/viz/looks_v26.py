"""v26 Looks: the artists' patterns, tunnels and repeats as visualizers (their techniques, not their scenes), listed
under each artist in the Looks panel. The node groups are in groups_v26.py; this module registers their kinds with
layers.py (STYLES, ICONS), the one-click Looks, their camera bands and their sections.
"""
from . import layers, materials, surfaces_v26  # noqa: F401  (surfaces_v26: the Veil surface)
from .layers import CAM_BAND, CAM_FRONT, LOOK_GROUPS, STYLES, ICONS, _cam, _mat_of, add_layer, look

STYLES.update({
    'RIPPLES': ('MX Ripples', 'Ripple Cells', 'A grid of cells lit like an LED meter, a band a column; on every beat '
                'the lit cells drop ripples (Ducky 3D)'),
    'OPART': ('MX OpArt', 'Op-Art Ring', 'Slabs round a ring, each turned a whole multiple further: a moire of '
              'glowing edges over black, each slab growing with its band (Ducky 3D)'),
    'ASCII_TUNNEL': ('MX AsciiTunnel', 'ASCII Tunnel', 'A polar tunnel drawn in ASCII rushing out of a dark throat: a '
                     'wedge per band, the outer rings the music a few beats ago (CGMatter)'),
    'BEAD_RINGS': ('MX BeadRings', 'Music Rings', 'Rings of beads on the floor, a band a bead: the middle ring is now, '
                   'each ring out a moment older, so the song spreads outward (MTR Animation)'),
    'RAZOR': ('MX Razor', 'Razor Tunnel', 'Nested outlines - hexagons, diamonds, triangles - zooming endlessly on the '
              'beat and rolling, each band pushing its part out (Eduard_ov)'),
    'MANDALA': ('MX Mandala', 'Spiral Mandala', 'Rings of neon spirals turning against each other, each spiral drawn '
                'out as far as its band is loud: highs outside, the sub in the middle (CGMatter)'),
    'CORONA': ('MX Corona', 'Shock Corona', 'Hair-fine wisps thrown off a ring, each carrying the band and the hit of '
               'the moment it left: every kick fires a shell (Iago Mota)'),
    'AURORA': ('MX Aurora', 'Aurora', 'Curtains of light in the sky behind the stage: each band lifts and lights its '
               'part, the hem traces the waveform (XVNI)'),
})
ICONS.update({'RIPPLES': 'MESH_GRID', 'OPART': 'MOD_SCREW', 'ASCII_TUNNEL': 'FONT_DATA', 'BEAD_RINGS': 'PROP_CON',
              'RAZOR': 'MESH_CIRCLE', 'MANDALA': 'FORCE_VORTEX', 'CORONA': 'LIGHT_SUN', 'AURORA': 'MOD_WAVE'})
layers.CURTAIN_STYLES.update({'OPART'})

NEW = []        # the v26 Looks, in panel order (bl_v26.py checks them)


def _section(artist, key):
    for title, keys in LOOK_GROUPS:
        if title == artist:
            keys.append(key)
            break
    else:
        LOOK_GROUPS.append((artist, [key]))
    NEW.append(key)


# ------------------------------------------------------------------------------------ Ducky 3D
@look('RIPPLES', 'Ripple Cells', 'A black grid of cells lit like an LED meter, a band a column; on every beat the lit '
      'cells drop ripples - two rings running out, an impact dot, the outline flashing (Ducky 3D)', 'MESH_GRID')
def _ripples(stems):
    lay = add_layer('RIPPLES', 'Ripple Cells', surface='PHOSPHOR', palette='SICK', glow=2.4, loc=(0, 1.0, 0.35),
                    inputs={'Columns': 8, 'Mirror': True, 'Rows': 9, 'Cell Size': 0.42, 'Curve': 1.3, 'Gain': 1.2,
                            'Share': 0.7, 'Spread': 0.12, 'Reach': 1.3, 'Kick Reach': 0.6, 'Outline': 0.35,
                            'Thickness': 0.0065, 'Kick Pulse': 0.03})
    mat = _mat_of(lay)
    materials.knob(mat, 'MX Base Glow').default_value = 0.25
    _cam(mode=1, radius=10.5, height=0.35, target_z=0.35, lens=40.0)


@look('OPART', 'Op-Art Ring', 'Slabs round a ring, each turned a whole multiple further than the last: a moire of '
      'glowing edges over black that re-patterns on the drop, each slab growing with its band (Ducky 3D)', 'MOD_SCREW')
def _opart(stems):
    lay = add_layer('OPART', 'Op-Art Ring', palette='MOON', glow=3.2, loc=(0, 0, 0.2),
                    inputs={'Slabs': 40, 'Mirror': True, 'Radius': 2.6, 'Slab Size': 1.25, 'Slab Width': 0.1,
                            'Rest Size': 0.3, 'Curve': 1.2, 'Multiple': 3, 'Drop Multiple': 5,
                            'Turn (turns per bar)': 0.25, 'Kick Turn': 0.4, 'Thickness': 0.006})
    mat = _mat_of(lay)
    materials.knob(mat, 'MX Base Glow').default_value = 0.35
    materials.knob(mat, 'MX Gamma').default_value = 1.4
    _cam(mode=0, radius=11.5, height=4.6, target_z=0.0, lens=40.0, orbit_range=50.0, bars_per_orbit=16.0)


# ------------------------------------------------------------------------------------ CGMatter
@look('ASCII_TUNNEL', 'ASCII Tunnel', 'A demoscene polar tunnel drawn in ASCII on a CRT, rings rushing out of a dark '
      'throat on every beat: a wedge per band, the outer rings the music a few beats ago (CGMatter)', 'FONT_DATA')
def _ascii_tunnel(stems):
    add_layer('ASCII_TUNNEL', 'ASCII Tunnel', surface='PHOSPHOR', palette='SICK', glow=3.0, loc=(0, 1.0, 0.3),
              inputs={'Columns': 64, 'Rows': 23, 'Cell Size': 0.135, 'Sectors': 16, 'Speed (rings per beat)': 1.0,
                      'Depth': 1.4, 'Spokes': 6, 'Twist': 0.2, 'Spin (turns per bar)': 0.03, 'History (beats)': 4.0,
                      'Hole': 0.02, 'Kick Hole': 0.12, 'Contrast': 0.9, 'Drop Contrast': 0.6, 'Curve': 1.3,
                      'Glyph Scale': 0.95})
    _cam(mode=1, radius=10.5, height=0.3, target_z=0.3, lens=35.0)


# ------------------------------------------------------------------------------------ MTR Animation
@look('BEAD_RINGS', 'Music Rings', 'Rings of glowing beads on the floor, a band a bead: the middle ring is now and '
      'each ring out carries the music a moment older, so every hit spreads outward (MTR Animation)', 'PROP_CON')
def _bead_rings(stems):
    add_layer('BEAD_RINGS', 'Music Rings', palette='STEEL', glow=3.0, loc=(0, 0, -1.45),
              inputs={'Rings': 22, 'Beads': 96, 'Inner Radius': 0.35, 'Spacing': 0.21, 'Ring Step (frames)': 1.0,
                      'Curve': 1.4, 'Bead Size': 0.085, 'Rest Size': 0.15, 'Lift': 0.6, 'Detail': 1,
                      'Kick Pulse': 0.04, 'Spin (turns per bar)': 0.0})
    _cam(mode=0, radius=9.5, height=3.6, target_z=-1.0, lens=32.0, orbit_range=60.0, bars_per_orbit=16.0)


# ------------------------------------------------------------------------------------ Eduard_ov
@look('RAZOR', 'Razor Tunnel', 'Nested outlines zooming endlessly on the beat and rolling - hexagons, diamonds and '
      'triangles in turn - each band pushing its part of them out (Eduard_ov)', 'MESH_CIRCLE')
def _razor(stems):
    add_layer('RAZOR', 'Razor Tunnel', palette='STEEL', glow=3.6, loc=(0, 0.5, 0.35),
              inputs={'Shape': 'Cycle', 'Change Every (bars)': 4, 'Outlines': 16, 'Points': 240, 'Size': 14.0,
                      'Zoom': 250.0, 'Spectrum': 0.18, 'Curve': 1.4, 'Speed (outlines per beat)': 1.0,
                      'Roll (turns per bar)': 0.04, 'Kick Roll': 0.05, 'Kick Pulse': 0.03, 'Thickness': 0.014})
    _cam(mode=1, radius=10.0, height=0.35, target_z=0.35, lens=30.0)


@look('MANDALA', 'Spiral Mandala', 'Rings of neon spirals turning against each other, each spiral drawn out as far '
      'as its band is loud - highs round the outside, the sub in the middle - a wave of growth running round '
      '(CGMatter)', 'FORCE_VORTEX')
def _mandala(stems):
    add_layer('MANDALA', 'Spiral Mandala', palette='HOLO', glow=3.4, loc=(0, 0.3, 0.4),
              inputs={'Spirals': 16, 'Radius': 2.2, 'Turns': 3.0, 'Points': 120, 'Min Length': 0.22, 'Wave': 0.35,
                      'Curve': 1.3, 'Spin (turns per bar)': 0.25, 'Ring Turn (turns per bar)': 0.02, 'Breath': 0.08,
                      'Thickness': 0.009})
    _cam(mode=1, radius=10.0, height=0.4, target_z=0.4, lens=35.0)


# ------------------------------------------------------------------------------------ Iago Mota
@look('CORONA', 'Shock Corona', 'Hair-fine wisps thrown off a ring of light, each one carrying the band and the hit of '
      'the moment it left - every kick fires a shell outward, the loud bands fly furthest (Iago Mota)', 'LIGHT_SUN')
def _corona(stems):
    add_layer('CORONA', 'Shock Corona', surface='VEIL', palette='STEEL', glow=4.0, loc=(0, 0.3, 0.4),
              inputs={'Wisps': 18000, 'Life (s)': 0.8, 'Life Random': 0.4, 'Radius': 1.5, 'Speed': 0.7,
                      'Band Speed': 2.6, 'Kick Push': 0.3, 'Drag': 2.8, 'Swirl': 0.15, 'Spread': 0.12, 'Spawn': 0.3,
                      'Trail (s)': 0.06, 'Thickness': 0.0035})
    _cam(mode=1, radius=10.0, height=0.4, target_z=0.4, lens=35.0)


# ------------------------------------------------------------------------------------ XVNI
@look('AURORA', 'Aurora', 'Curtains of light in the sky behind the stage, folding in depth: each band lifts and '
      'lights its part (lows in the middle), the rays drift on the beat and the hem traces the waveform (XVNI)',
      'MOD_WAVE')
def _aurora(stems):
    add_layer('AURORA', 'Aurora', surface='VEIL', palette='SICK', glow=3.0, loc=(0, 0, 0),
              inputs={'Ribbons': 2, 'Columns': 180, 'Rows': 16, 'Width': 30.0, 'Distance': 10.0, 'Wobble': 1.8,
                      'Base': 1.5, 'Height': 9.0, 'Band Height': 0.7, 'Hem Wave': 0.6, 'Window (ms)': 220.0,
                      'Rays': 0.85, 'Drift': 0.08, 'Curve': 1.2})
    _cam(mode=1, radius=9.0, height=1.0, target_z=3.0, lens=22.0)


_section('Ducky 3D', 'RIPPLES')
_section('Ducky 3D', 'OPART')
_section('CGMatter', 'ASCII_TUNNEL')
_section('MTR Animation', 'BEAD_RINGS')
_section('Eduard_ov', 'RAZOR')
_section('CGMatter', 'MANDALA')
_section('Iago Mota', 'CORONA')
_section('XVNI', 'AURORA')
CAM_BAND.update({'RIPPLES': (-10, 35), 'OPART': (10, 70), 'ASCII_TUNNEL': (-10, 30), 'BEAD_RINGS': (15, 75),
                 'RAZOR': (-15, 25), 'MANDALA': (-10, 35), 'CORONA': (-10, 40), 'AURORA': (-5, 45)})
CAM_FRONT.update({'RIPPLES': 50, 'ASCII_TUNNEL': 45, 'RAZOR': 40, 'MANDALA': 45, 'CORONA': 60, 'AURORA': 50})
