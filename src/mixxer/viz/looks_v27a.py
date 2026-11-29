"""v27 Looks from the artists' skills, part a (Bad Normals, CGMatter, MTR Animation): registers the kinds of
groups_v27a.py with layers.py (STYLES, ICONS), the one-click Looks, their camera bands and their sections. Their own
materials are the surfaces of surfaces_v27a.py.
"""
from . import layers, materials, surfaces_v27a  # noqa: F401  (surfaces_v27a: the Storm Glow ... surfaces)
from .layers import CAM_BAND, LOOK_GROUPS, STYLES, ICONS, _cam, _mat_of, add_layer, look

STYLES.update({
    'STORM_ORB': ('MX StormOrb', 'Storm Orb', 'A ball of glowing threads growing out of a turbulent flow, caught in a '
                  'sticky skin that draws the spectrum; every hit throws the storm out, on the drop wisps leak through '
                  '(Bad Normals)'),
    'FRACTAL_BLOOM': ('MX FractalBloom', 'Fractal Bloom', 'A ball whose 80 faces sprout extrusions whose tops shrink, '
                      'over and over: each face grows with its band, the kick pushes it out, the drop turns it '
                      'inside out (Bad Normals)'),
    'LANTERN': ('MX Lantern', 'Shell Lantern', 'Nested bowls round a centre for a light, lurching round on the beat '
                'out of phase, slots below their rims for its beams, a thin line of light round each rim glowing with '
                'its band (CGMatter)'),
    'SPECTRUM_BLOOM': ('MX SpectrumBloom', 'Spectrum Bloom', 'A crimson flower of 60 petals: a bud in the quiet parts, '
                       'opening with the song and wide open in the drop, each ring of petals opening with its band, '
                       'the tips flaring on the kick (MTR Animation)'),
})
ICONS.update({'STORM_ORB': 'FORCE_TURBULENCE', 'FRACTAL_BLOOM': 'MESH_ICOSPHERE', 'LANTERN': 'LIGHTPROBE_SPHERE',
              'SPECTRUM_BLOOM': 'SHADERFX'})

NEW = []        # the v27 Looks of this part, in panel order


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


def _colours(mat, accent, hot):
    """The artist's own two colours to start from (the palette menu changes them like any Look's)."""
    for nm, h in (('MX Accent', accent), ('MX Hot', hot)):
        k = materials.knob(mat, nm)
        if k is not None:
            k.default_value = materials.lin(h) + (1.0,)


# ------------------------------------------------------------------------------------ Bad Normals
@look('STORM_ORB', 'Storm Orb', 'A ball of turbulent glowing threads caught in a sticky bright skin that draws the '
      'spectrum: threads keep growing out of the core along the flow, every hit throws the storm out and lights it up, '
      'and on the drop more of them leak through the skin as wisps (Bad Normals)', 'FORCE_TURBULENCE')
def _storm_orb(stems):
    lay = add_layer('STORM_ORB', 'Storm Orb', surface='STORM', palette='BLOOD', glow=0.4, loc=(0, 0, 0.4),
                    inputs={'Radius': 1.1, 'Filaments': 2100, 'Wedges': 3, 'Steps': 11, 'Step Size': 0.175,
                            'Emitter': 0.7, 'Noise Scale': 3.0, 'Strength': 2.5, 'Detail': 0.0, 'Outward': 0.4,
                            'Life (s)': 1.6, 'Grow': 0.45, 'Spectrum': 0.25, 'Permeability': 0.05, 'Drop Leaks': 0.3,
                            'Speed': 0.06, 'Kick Jolt': 0.12, 'Kick Push': 0.22, 'Kick Pulse': 0.1,
                            'Kick Glow': 0.6, 'Bass Swell': 0.12, 'Bass Warp': 0.25, 'Warp Roll (turns per bar)': 0.25,
                            'Thickness': 0.006})
    _colours(_mat_of(lay), '#e0161b', '#ff9a1f')           # his Leaky Storm: red at the skin, orange inside
    _cam(mode=0, radius=13.5, height=3.4, target_z=0.4, lens=50.0, orbit_range=40.0, bars_per_orbit=16.0)


@look('FRACTAL_BLOOM', 'Fractal Bloom', 'A crystal ball whose faces sprout extrusions whose tops shrink, over and '
      'over, slate in the crevices and lilac at the tips: each face grows with its band and its tip glows, the kick '
      'pushes it out, the bass swells the tops, and on the drop it turns inside out (Bad Normals)', 'MESH_ICOSPHERE')
def _fractal_bloom(stems):
    add_layer('FRACTAL_BLOOM', 'Fractal Bloom', surface='AO', palette='TOXIC', glow=1.5, loc=(0, 0, 0.6),
              inputs={'Radius': 1.1, 'Iterations': 4, 'Offset': 0.6, 'Scale': 0.55, 'Offset Falloff': 0.75,
                      'Scale Falloff': 0.95, 'Rest': 0.35, 'Spectrum': 1.0, 'Drop Offset': -0.75, 'Drop Scale': 1.73,
                      'Drop Falloff': 0.5, 'Turn (s)': 1.0, 'Drop Glow': 1.5, 'Kick Push': 0.6, 'Bass Swell': 0.35,
                      'Spin (turns per bar)': 0.03})
    _cam(mode=0, radius=10.0, height=2.9, target_z=0.6, lens=50.0, orbit_range=50.0, bars_per_orbit=16.0)


# ------------------------------------------------------------------------------------ CGMatter
@look('LANTERN', 'Shell Lantern', 'Seven nested dark clay bowls round one centre, leaning and lurching round on every '
      'beat out of phase, with slots below their rims: a light at the centre beams out through them into the haze; '
      'a thin line of light runs round each rim with its shell\'s band, the bass innermost, and they lean further on '
      'the drop (CGMatter)', 'LIGHTPROBE_SPHERE')
def _lantern(stems):
    lay = add_layer('LANTERN', 'Shell Lantern', surface='SHELL', palette='BLOOD', glow=18.0, loc=(0, 0, 0.4),
                    inputs={'Shells': 7, 'Inner Radius': 0.6, 'Spacing': 0.2, 'Thickness': 0.024, 'Coverage': 0.5,
                            'Segments': 64, 'Rim': 0.03, 'Slots': 14, 'Slot Width': 0.45, 'Slot Band': 0.8,
                            'Tilt': 0.3, 'Drop Tilt': 0.45, 'Band Tilt': 0.35, 'Turn (per beat)': 0.43, 'Snap': 3.0,
                            'Phase': 0.5, 'Band Turn': 0.25})
    materials.knob(_mat_of(lay), 'MX Tone Mid').default_value = materials.lin('#6c6a69') + (1.0,)    # a darker clay
    _cam(mode=0, radius=8.6, height=4.0, target_z=0.2, lens=35.0, orbit_range=40.0, bars_per_orbit=16.0)


# ------------------------------------------------------------------------------------ MTR Animation
@look('SPECTRUM_BLOOM', 'Spectrum Bloom', 'A dark crimson flower of 60 petals bent by rotation matrices: a bud in the '
      'quiet parts, opening with the song and wide open in the drop, each ring of petals opening with its band (the '
      'bass outside, the highs in the heart), the tips flaring and glowing on the kick (MTR Animation)', 'SHADERFX')
def _spectrum_bloom(stems):
    add_layer('SPECTRUM_BLOOM', 'Spectrum Bloom', surface='PETAL', palette='BLOOD', glow=2.0, loc=(0, 0, -1.45),
              inputs={'Size': 1.6, 'Petals': 60, 'Leaves': 8, 'Spiral': 59.19, 'Inner Curl': 1.21, 'Cup': -0.23,
                      'Wobble': 0.3, 'Smooth': 1, 'Bud': 2.4, 'Open': 1.12, 'Loudness': 0.7, 'Drop': 0.3,
                      'Band Open': 0.35, 'Ring Size': 8, 'Kick Flare': 0.35, 'Turn (turns per bar)': 0.01,
                      'Breath': 0.12})
    _cam(mode=0, radius=9.0, height=3.4, target_z=-1.1, lens=50.0, orbit_range=40.0, bars_per_orbit=16.0, dof=True,
         fstop=2.8)


_section('Bad Normals', 'STORM_ORB')
_section('Bad Normals', 'FRACTAL_BLOOM')
_section('CGMatter', 'LANTERN')
_section('MTR Animation', 'SPECTRUM_BLOOM')
CAM_BAND.update({'STORM_ORB': (-15, 50), 'FRACTAL_BLOOM': (-10, 60), 'LANTERN': (10, 60), 'SPECTRUM_BLOOM': (20, 70)})
