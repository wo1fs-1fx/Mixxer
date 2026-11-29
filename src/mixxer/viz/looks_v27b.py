"""v27 Looks from the artists' skills - part b (Ducky 3D, Eduard_ov, Iago Mota): registers the kinds of
groups_v27b.py with layers.py (STYLES, ICONS), the one-click Looks, their camera bands and their sections. Each reads
on its own light under its artist's rig, with the house stage off.
"""
from . import layers, materials, surfaces_v27b  # noqa: F401  (surfaces_v27b: the Filaments and Cratered Orb surfaces)
from .layers import CAM_BAND, CAM_FRONT, ICONS, LOOK_GROUPS, STYLES, _cam, _mat_of, add_layer, look

STYLES.update({
    'CRACKLE_RING': ('MX CrackleRing', 'Crackle Ring', 'A ring of crackling energy: strands braided round a white-hot '
                     'core line, arcs leaping off it, a sector a band; a build charges it, the drop discharges it '
                     '(Ducky 3D)'),
    'PULSE_SPHERE': ('MX PulseSphere', 'Pulse Sphere', 'Dark chrome tiles with neon edges round a white-hot core: on '
                     'the frame of every beat the tiles snap edge-on and shrink, the core flashing through, then they '
                     'close again round the sphere, a ring a band (Eduard_ov)'),
    'VORTEX_RING': ('MX VortexRing', 'Vortex Ring', 'Hair-fine filaments rolling over a smoke ring, up through the '
                    'hole and out over the top: the roll surges on the bass and the hits, a loud band swells its part '
                    '(Iago Mota)'),
    'SPARK_ORB': ('MX SparkOrb', 'Spark Orb', 'Jagged bolts crawling round a dark cratered orb, struck on the snare, '
                  'shedding sparks that carry the band and the hit of their moment (Iago Mota)'),
})
ICONS.update({'CRACKLE_RING': 'FORCE_CHARGE', 'PULSE_SPHERE': 'MESH_UVSPHERE', 'VORTEX_RING': 'MESH_TORUS',
              'SPARK_ORB': 'FORCE_LENNARDJONES'})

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


def _knobs(lay, **values):
    """The layer's material knobs by name ('MX_Base_Glow' -> 'MX Base Glow')."""
    mat = _mat_of(lay)
    for nm, v in values.items():
        k = materials.knob(mat, nm.replace('_', ' '))
        if k is not None:
            k.default_value = v


# ------------------------------------------------------------------------------------ Ducky 3D
@look('CRACKLE_RING', 'Crackle Ring', 'A ring of crackling energy: strands braided round a white-hot core line, arcs '
      'leaping off it and crawling round, a sector a band, a new crackle on every beat; a build charges it and the '
      "drop's downbeat discharges it (Ducky 3D)", 'FORCE_CHARGE')
def _crackle_ring(stems):
    lay = add_layer('CRACKLE_RING', 'Crackle Ring', surface='VEIL', palette='STEEL', glow=6.0, loc=(0, 0, 0.4),
                    inputs={'Radius': 2.2, 'Points': 256, 'Sectors': 24, 'Curve': 2.0, 'Strands': 5, 'Spread': 0.15,
                            'Band Spread': 1.4, 'Crackle': 3.0, 'Charge': 6.0, 'Re-roll': 'Beat', 'Shimmer': 0.6,
                            'Arcs': 40, 'Arc Length': 0.035, 'Reach': 0.25, 'Kick Flare': 1.0,
                            'Crawl (turns per bar)': 0.1, 'Discharge': 1.0, 'Discharge (beats)': 2.0,
                            'Core Thickness': 0.011, 'Thickness': 0.0045, 'Kick Pulse': 0.03})
    _knobs(lay, MX_Gamma=1.2, MX_Age_Fade=0.5)
    _cam(mode=1, radius=14.0, height=0.4, target_z=0.4, lens=30.0)


# ------------------------------------------------------------------------------------ Eduard_ov
@look('PULSE_SPHERE', 'Pulse Sphere', 'Dark chrome tiles with neon edges round a white-hot core: on the frame of every '
      'beat all the tiles snap edge-on, shrink and sink and the core flashes through them - deeper when a kick lands, '
      'on the kick\'s own frame - then they turn the rest of the way over and close again one after another round the '
      "sphere, a ring of tiles a band; the run's start travels on Eduard_ov's clock, crawling before the drop and "
      'leaping on its downbeat', 'MESH_UVSPHERE')
def _pulse_sphere(stems):
    lay = add_layer('PULSE_SPHERE', 'Pulse Sphere', palette='EMBER', glow=3.0, loc=(0, 0, 0.4),
                    inputs={'Radius': 1.8, 'Rings': 14, 'Segments': 28, 'Seam': 0.1, 'Tile Depth': 0.05,
                            'Curve': 2.0, 'Every': 'Beat', 'Sweep': 0.4, 'Turn Time': 0.25, 'Collapse': 0.45,
                            'Band Collapse': 0.45, 'Sink': 0.2, 'Rate': 0.8, 'Drop Leap': 0.37, 'Gap Dim': 0.75,
                            'Spikes': 0.03, 'Bass Spikes': 0.1, 'Core Size': 0.6, 'Core Glow': 1.0,
                            'Edge Glow': 1.0, 'Kick Flare': 0.25, 'Edge Thickness': 0.007, 'Kick Pulse': 0.04,
                            'Spin (turns per bar)': 0.03})
    _knobs(lay, MX_Roughness=0.12, MX_Base_Glow=0.0, MX_Gamma=1.4)
    _cam(mode=1, radius=10.0, height=0.5, target_z=0.4, lens=35.0)


# ------------------------------------------------------------------------------------ Iago Mota
@look('VORTEX_RING', 'Vortex Ring', 'Hair-fine filaments rolling over a smoke ring, up through the hole and out over '
      'the top, each coloured by its age: the roll surges on the bass and the hits and never runs backward, the hits '
      'widen the ring, a loud band swells its part (Iago Mota)', 'MESH_TORUS')
def _vortex_ring(stems):
    add_layer('VORTEX_RING', 'Vortex Ring', surface='FILAMENT', palette='STEEL', glow=0.6, loc=(0, 0, 0.2),
              inputs={'Filaments': 16000, 'Radius': 1.6, 'Tube': 0.6, 'Sectors': 32, 'Band Swell': 0.5,
                      'Curve': 1.3, 'Roll': 0.3, 'Bass Roll': 0.6, 'Kick Roll': 0.06, 'Kick Widen': 0.08,
                      'Noise': 0.3, 'Noise Scale': 2.0, 'Life (s)': 2.5, 'Trail (frames)': 3.0, 'Specks': 0.08,
                      'Hats Glints': 0.6, 'Thickness': 0.002, 'Spin (turns per bar)': 0.02})
    _cam(mode=1, radius=10.5, height=3.4, target_z=0.0, lens=35.0)


@look('SPARK_ORB', 'Spark Orb', 'Jagged bolts crawling round a dark cratered orb, struck on the snare and re-rolled '
      'on 2s, shedding sparks that carry the band and the hit of the moment they left, falling and fading; the drop '
      'thickens the bolts (Iago Mota)', 'FORCE_LENNARDJONES')
def _spark_orb(stems):
    add_layer('SPARK_ORB', 'Spark Orb', surface='CRATER', palette='STEEL', glow=4.0, loc=(0, 0, 0.4),
              inputs={'React To': 'Snare', 'Orb Radius': 0.5, 'Orb Detail': 4, 'Curve': 1.3, 'Bolts': 20,
                      'Bolt Points': 20, 'Length': 1.7, 'Jag': 0.9, 'Hug': 0.55, 'Life (s)': 0.3, 'Crawl': 1.2,
                      'Drop Thickness': 1.2, 'Sparks': 2500, 'Spark Life (s)': 0.6, 'Spark Speed': 1.4,
                      'Gravity': 3.0, 'Drag': 1.5, 'Spark Trail (s)': 0.035, 'Thickness': 0.006,
                      'Spark Thickness': 0.004, 'Kick Pulse': 0.04})
    _cam(mode=1, radius=7.5, height=0.4, target_z=0.4, lens=35.0)


_section('Ducky 3D', 'CRACKLE_RING')
_section('Eduard_ov', 'PULSE_SPHERE')
_section('Iago Mota', 'VORTEX_RING')
_section('Iago Mota', 'SPARK_ORB')
CAM_BAND.update({'CRACKLE_RING': (-15, 30), 'PULSE_SPHERE': (-20, 50), 'VORTEX_RING': (12, 45),
                 'SPARK_ORB': (-15, 45)})
CAM_FRONT.update({'CRACKLE_RING': 55})
