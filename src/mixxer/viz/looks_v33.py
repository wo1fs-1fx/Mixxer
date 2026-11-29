"""v33 Looks: the round-6 variants that need a Look of their own (the rest are presets of the Looks there are), the
wo1fs places and more of the artists' tutorials.

  BONE_TUNNEL    Ring Corners as a dirt tunnel (round 6, on its gold standard: "a dirt tunnel with random bone
                 piles"); v34 (round 7: "more like a dirt hole under the earth"): a narrow lumpy burrow wandering at
                 random, roots hanging from its roof, bone piles on its floor, the cracks glowing as the hits race
                 down them, no rings of light, shaken on the kick, a torch riding with you
  CLOUD_TUNNEL   ... as a tunnel of cloud ("a cloud tunnel like things"): three walls of billowing cloud one outside
                 the other, lit from within by the light the music sends down them
  HUD_CYLINDER   ... as a hologram CRT cylinder ("a hologram crt cylinder tunnel like this"): the sleeve drawn as the
                 HUD - fine grid lines, plus icons, quartered rings and panels - lit by the hits racing down it
"""

from . import groups_v29b, materials, surfaces  # noqa: F401
from . import surfaces_v33  # noqa: F401  (the v33 surfaces)
from .layers import CAM_BAND, CAM_FRONT, ICONS, LOOK_GROUPS, STYLES, _cam, _mat_of, add_layer, look, set_input, \
    viz_mod

NEW = []        # the v33 Looks, in panel order
TUNNEL_Z = 0.4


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


def _set_cols(mat, **cols):
    for nm, hx in cols.items():
        k = materials.knob(mat, nm.replace('_', ' '))
        if k is not None:
            k.default_value = materials.lin(hx) + (1.0,)


def _set_knobs(mat, **values):
    for nm, v in values.items():
        k = materials.knob(mat, nm.replace('_', ' '))
        if k is not None:
            k.default_value = v


def _colours(lay, **cols):
    _set_cols(_mat_of(lay), **cols)


def _knobs(lay, **values):
    _set_knobs(_mat_of(lay), **values)


def _sleeve(lay, kind, palette, glow=1.0, cols=None, knobs=None):
    """The ring tunnel's sleeve in a surface of its own (v33: Sleeve Material, Sleeve Surface 1)."""
    m = surfaces.make(kind, 'MX_Sleeve_' + lay.name[3:], palette)
    materials.knob(m, 'MX Glow').default_value = glow
    _set_cols(m, **(cols or {}))
    _set_knobs(m, **(knobs or {}))
    mod = viz_mod(lay)
    set_input(mod, 'Sleeve Material', m)
    set_input(mod, 'Sleeve Surface', 1.0)
    return m


# the ring tunnel as Ring Corners flies it (looks_v29b + the preset's RING_CORNERS)
RINGS = {'Rings': 240, 'Spacing': 0.15, 'Radius': 3.0, 'Points': 96, 'Near End': -2.0, 'Bass Sway': 0.0,
         'Light Speed': 70.0, 'Light From': 0.0, 'Hit Glow': 1.6, 'Snare Hits': 0.7, 'Rest': 0.7, 'Band Glow': 1.0,
         'Curve': 2.5, 'Drop Glow': 0.9, 'Sparkle': 0.1, 'Fade (m)': 24.0, 'Speed (rings per beat)': 36.0,
         'Ease': 1.0, 'Thickness': 0.012, 'Tube Sides': 3, 'Corners': 1.0, 'Corner Radius': 6.5,
         'Corner Every (beats)': 4.0, 'Turn Beats': 0.5, 'Sleeve': 1.0}


def _rings(name, inputs, glow=2.4, above=1.65):
    lay = add_layer('RING_TUNNEL', name, surface='RINGTUNNEL', palette='AQUA', glow=glow,
                    loc=(0.0, 0.0, TUNNEL_Z + above), inputs=dict(RINGS, **inputs))
    return lay


# ------------------------------------------------------------------------------------ Ducky 3D: Ring Corners' kin
@look('BONE_TUNNEL', 'Bone Tunnel', 'A burrow under the earth (round 6: "a dirt tunnel with random bone piles"; '
      'round 7: "more like a dirt hole under the earth rather than an edm tunnel ... the movements/turns a bit more '
      'randomized"): crawled down a narrow hole dug through damp earth and stones, its lumpy walls wandering at '
      'random - left, right, up, down, never the same bend twice - roots hanging from the roof and swaying on the '
      'bass, piles of bones with a skull on top on its floor, the cracks in the earth glowing ember as the hits race '
      'down them, the whole hole shaken on the kick, a torch riding with you flickering on it, each beat a lurch '
      'forward (Ducky 3D)', 'MOD_BUILD')
def _bone_tunnel(stems):
    lay = _rings('Bone Tunnel', {'Rings': 150, 'Spacing': 0.25, 'Radius': 2.0, 'Points': 32,
                                 'Speed (rings per beat)': 9.0, 'Ease': 1.8, 'Corners': 0.0,
                                 'Corner Every (beats)': 0.0, 'Wander': 1.5, 'Wander Length': 10.0, 'Wander Up': 0.55,
                                 'Quake': 0.06, 'Lumps': 0.22, 'Lump Size': 1.4, 'Roots': 0.14, 'Root Length': 0.85,
                                 'Show Rings': 0.0, 'Thickness': 0.014, 'Sparkle': 0.04, 'Rest': 0.25,
                                 'Band Glow': 0.45, 'Fade (m)': 16.0, 'Bone Piles': 0.05, 'Bones': 16,
                                 'Bone Size': 0.6, 'Sleeve Cells': 16, 'Light Speed': 45.0}, above=0.6)
    _colours(lay, MX_Accent='#ff5a12', MX_Hot='#fff0d8', MX_Red='#ff2a0a', MX_Green='#ffb347')
    _sleeve(lay, 'DIRT', 'EMBER', glow=1.0, cols={'MX_Fire': '#ff4a12'}, knobs={'MX_Vein': 0.8, 'MX_Veins': 0.45})
    _cam(mode=3, radius=10.0, target_z=TUNNEL_Z, lens=14.0)


@look('CLOUD_TUNNEL', 'Cloud Tunnel', 'Ring Corners through cloud (round 6: "a cloud tunnel like things"): flown fast '
      'round a sharp corner on the first beat of every bar down a tunnel of billowing cloud - three walls of it one '
      'outside the other, deep violet to pale blue - lit from within by the light the music sends down it, every '
      'hit a flare racing away through the billows, the hairline rings of light still marking the way (Ducky 3D)',
      'OUTLINER_OB_VOLUME')
def _cloud_tunnel(stems):
    lay = _rings('Cloud Tunnel', {'Sleeve Layers': 3, 'Layer Gap': 0.3, 'Rest': 0.3, 'Band Glow': 0.35,
                                  'Sleeve Cells': 24, 'Thickness': 0.007})
    _colours(lay, MX_Accent='#4a5dff', MX_Hot='#eef0ff', MX_Red='#b04aff', MX_Green='#4ad8ff')
    _sleeve(lay, 'CLOUDWALL', 'STEEL', glow=1.6, cols={'MX_Accent': '#2a2466', 'MX_Cool': '#7a9cff',
                                                         'MX_Hot': '#f4f0ff'},
            knobs={'MX_Cover': 0.8, 'MX_Alpha': 0.5, 'MX_Cloud_Scale': 0.12, 'MX_Stretch': 0.25, 'MX_Glow': 2.6})
    _cam(mode=3, radius=10.0, target_z=TUNNEL_Z, lens=12.0)


@look('HUD_CYLINDER', 'HUD Cylinder', 'Ring Corners as a hologram (round 6: "a hologram crt cylinder tunnel like '
      'this"): flown fast round a sharp corner on the first beat of every bar down a see-through cylinder drawn as '
      'his HUD - fine grid lines, plus icons on the crossings, quartered rings and lit panels in a few cells - the '
      'hits racing down it as light, the spectrum round it lighting the rings and panels (Ducky 3D)', 'MESH_CYLINDER')
def _hud_cylinder(stems):
    lay = _rings('HUD Cylinder', {'Sleeve Cells': 28, 'Cell Rings': 0.07, 'Cell Panels': 0.05, 'Rest': 0.45,
                                  'Band Glow': 0.5, 'Thickness': 0.008})
    _colours(lay, MX_Accent='#2f8bff', MX_Hot='#e0f2ff', MX_Red='#2ff0ff', MX_Green='#5ad8ff')
    _sleeve(lay, 'HUD', 'STEEL', glow=2.2, cols={'MX_Accent': '#2f8bff', 'MX_Hot': '#e0f2ff'})
    _cam(mode=3, radius=10.0, target_z=TUNNEL_Z, lens=12.0)


for _k in ('BONE_TUNNEL', 'CLOUD_TUNNEL', 'HUD_CYLINDER'):
    _section('Ducky 3D', _k)
ICONS.update({'BONE_TUNNEL': 'MOD_BUILD', 'CLOUD_TUNNEL': 'OUTLINER_OB_VOLUME', 'HUD_CYLINDER': 'MESH_CYLINDER'})
CAM_BAND.update({'BONE_TUNNEL': (-10, 10), 'CLOUD_TUNNEL': (-10, 10), 'HUD_CYLINDER': (-10, 10)})
CAM_FRONT.update({'BONE_TUNNEL': 20, 'CLOUD_TUNNEL': 20, 'HUD_CYLINDER': 20})


# ------------------------------------------------------------------------------------ the CRT outline batch
# (round 6 on Isoline Canyon, "another gold standard ... other variations of objects or things like lightning or
# broken shards flying or just objects outlined that react like this in the crt outline? try to do a batch")
from . import groups_v33  # noqa: E402,F401  (MX ShardField)

STYLES.update({
    'SHARD_FIELD': ('MX ShardField', 'Shard Field', 'Broken shards (or flat HUD tiles) flying at you out of the dark, '
                    'tumbling on the beat and pushed out on the kick, each lit by its band, every hit born at the '
                    'front and racing away into the field'),
})
ICONS.update({'SHARD_FIELD': 'MOD_EXPLODE'})
SHARD_FIELD = {'Shape': 0, 'Shards': 520, 'Length': 80.0, 'Spread': 10.0, 'Hole': 1.4, 'Near End': -3.0,
               'Size': 0.65, 'Size Jitter': 0.7, 'Thinness': 0.16, 'Jag': 0.45, 'Tumble (turns per beat)': 0.12,
               'Tumble Ease': 3.0, 'Face You': 0.0, 'Kick Push': 0.7, 'Kick Spin': 0.25, 'Light Speed': 60.0,
               'Light From': 2.0, 'Hit Glow': 1.6, 'Snare Hits': 0.7, 'Rest': 0.45, 'Band Glow': 1.0, 'Curve': 2.0,
               'Lit': 0.15, 'Drop Glow': 0.8, 'Fade (m)': 45.0, 'Speed (m per beat)': 6.0, 'Ease': 1.0,
               'Drop Rush': 0.5}
CANYON = dict(MX_Accent='#ff2fd0', MX_Hot='#fff0fb', MX_Cool='#2ff0ff', MX_Fire='#ffb02e')


@look('SHARD_FIELD', 'Contour Shards', 'Broken shards flying at you drawn in the Isoline Canyon\'s CRT outline '
      '(round 6: "broken shards flying ... in the crt outline"): hundreds of jagged flat shards rushing out of the '
      'dark, tumbling on the beat and pushed out on the kick, each drawn only by its contour lines in magenta and '
      'cyan and its outline, white-hot where its band is loud, its top glowing orange, every hit flashing them as it '
      'races away into the field (Ducky 3D)', 'MOD_EXPLODE')
def _shard_field(stems):
    lay = add_layer('SHARD_FIELD', 'Shard Field', surface='CONTOUR', palette='STEEL', glow=1.6,
                    loc=(0.0, 0.0, TUNNEL_Z), inputs=SHARD_FIELD)
    _colours(lay, **CANYON)
    _knobs(lay, MX_Lines=3.5, MX_Line=0.016, MX_Outline=1.1)
    _cam(mode=3, radius=10.0, target_z=TUNNEL_Z, lens=16.0)


@look('STORM_HUD', 'Storm HUD', 'Hyperspace Storm with the hologram flying at you (round 6: "variations with the '
      'hologram effects flying at the screen and more fog+clouds"): the streaks and bolts of the storm converging '
      'on the glow ahead, and flat HUD tiles - frames, plus icons, quartered rings, lit panels - rushing at you out '
      'of the clouds, tumbling on the beat, lit by their band and flashing on every hit (Ducky 3D)',
      'MOD_PARTICLES')
def _storm_hud(stems):
    hy = add_layer('HYPERSPACE', 'Hyperspace', surface='HYPERSPACE', palette='STEEL', glow=2.0, loc=(0.0, 0.0, 0.4),
                   inputs={'Streaks': 420, 'Radius': 3.0, 'Spread': 0.35, 'Tile Length': 48.0, 'Length': 7.2,
                           'Stretch': 1.6, 'Thickness': 0.007, 'Points': 14, 'Light Speed': 240.0,
                           'Light From': 5.0, 'Fade (m)': 140.0, 'Threshold': 0.72, 'Curve': 2.0, 'Floor': 0.04,
                           'Kick Flash': 0.6, 'Snare': 0.6, 'Drop Glow': 0.8, 'White': 0.06, 'Hats White': 0.35,
                           'Far Glow': 0.8, 'Glow Size': 1.6, 'Speed (tiles per beat)': 0.25, 'Ease': 1.0,
                           'Drop Rush': 0.4, 'Bolts': 0.12, 'Jag': 0.35, 'Bolt Flash': 6.0})
    _colours(hy, MX_Accent='#5f77c8', MX_Hot='#f2f5ff')
    _knobs(hy, MX_Gamma=1.0, MX_Base_Glow=0.0, MX_Age_Fade=0.0, MX_CRT=0.85)
    hud = add_layer('SHARD_FIELD', 'HUD Tiles', surface='HUD', palette='STEEL', glow=2.2, loc=(0.0, 0.0, 0.4),
                    inputs=dict(SHARD_FIELD, **{'Shape': 1, 'Shards': 140, 'Size': 0.9, 'Size Jitter': 0.5,
                                                'Hole': 1.6, 'Spread': 7.0, 'Face You': 0.85,
                                                'Tumble (turns per beat)': 0.06, 'Kick Spin': 0.1, 'Cells': 1,
                                                'Rings': 0.35, 'Panels': 0.25, 'Speed (m per beat)': 8.0,
                                                'Rest': 0.35, 'Lit': 0.2}))
    _colours(hud, MX_Accent='#5fd0ff', MX_Hot='#f0fbff')
    _cam(mode=3, radius=6.0, target_z=0.4, lens=18.0)


for _k in ('SHARD_FIELD', 'STORM_HUD'):
    _section('Ducky 3D', _k)
ICONS.update({'STORM_HUD': 'MOD_PARTICLES'})
CAM_BAND.update({'SHARD_FIELD': (-10, 10), 'STORM_HUD': (-8, 8)})
CAM_FRONT.update({'SHARD_FIELD': 20, 'STORM_HUD': 20})


# ------------------------------------------------------------------------------------ wo1fs: their places
# (from their hand-off on the Mac, ~/Desktop/wo1fs: the themes, the style bible and the scene plates - read, never
# run; no band artwork: their "mark" is a plain chrome core here)
STYLES.update({
    'FIELD_CAGE': ('MX FieldCage', 'Field Cage', "wo1fs' cage of field lines round a chrome core: each shell its "
                   'band, every hit light running out along the lines, ropes waving with the bass across the frame'),
})


@look('FIELD_CAGE', 'Field Cage', 'wo1fs\' cage of field lines (their place S11, Break Those Bones): the lines of a '
      'magnet\'s field bowing round a chrome core in five shells, turning slowly - each shell its band (lows inside), '
      'swelling and glowing with it; every hit light leaving the core and running out along every line to its far '
      'bow, the cage swelling on the kick, a few lines flashing on the snare; five glowing ropes waving across the '
      'whole frame as the bass runs out along them from the middle, faint rays behind pulsing on the kick (wo1fs)',
      'FORCE_MAGNETIC')
def _field_cage(stems):
    lay = add_layer('FIELD_CAGE', 'Field Cage', surface='PHOSPHOR', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.4),
                    inputs={'Shells': 5, 'Lines': 14, 'Points': 65, 'Size': 1.3, 'Growth': 1.31, 'Stretch': 1.6,
                            'Turn (turns per bar)': 0.05, 'Kick Swell': 0.25, 'Band Swell': 0.3, 'Breath': 0.08,
                            'Run (s)': 0.4, 'Hit Glow': 2.0, 'Rest': 0.5, 'Band Glow': 1.0, 'Curve': 2.0,
                            'Snare Lines': 0.12, 'Ropes': 5, 'Rope Length': 26.0, 'Rope Wave': 0.9,
                            'Rope Glow': 0.3, 'Core': 0.7, 'Rays': 8, 'Ray Glow': 0.25, 'Thickness': 0.004,
                            'Rope Width': 0.03})
    _colours(lay, MX_Accent='#cfe8ec', MX_Hot='#ffffff')
    _knobs(lay, MX_Scanlines=0.35)
    core = surfaces.make('CHROME', 'MX_Core_' + lay.name[3:], 'STEEL')
    _set_cols(core, MX_Accent='#9fd8e6', MX_Hot='#ffffff')
    set_input(viz_mod(lay), 'Core Material', core)
    _cam(mode=0, radius=7.5, height=0.4, target_z=0.4, lens=30.0, orbit_range=36.0, bars_per_orbit=16.0)


for _k in ('FIELD_CAGE',):
    _section('wo1fs', _k)
ICONS.update({'FIELD_CAGE': 'FORCE_MAGNETIC'})
CAM_BAND.update({'FIELD_CAGE': (2, 12)})


# ------------------------------------------------------------------------------------ the artists' tutorials
STYLES.update({
    'SHOCK_DOMES': ('MX ShockDomes', 'Shock Domes', 'Nested see-through shells round a bright core: every kick born '
                    'as a dome at the core swelling out through the others, each rippled by the spectrum'),
    'PLASMA_BRIDGE': ('MX PlasmaBridge', 'Plasma Bridge', 'Hair-fine filaments arcing between two glowing poles, '
                      'each its band, writhing; every hit a bolt running in along them from the poles'),
})


@look('SHOCK_DOMES', 'Shock Domes', 'Bad Normals\' shockwaves as domes on a dark floor: nested see-through shells '
      'round a bright core drawn as hologram lines and outlines - every kick born as a bright dome at the core '
      'that swells out through the others and fades, each shell rippled by the spectrum round it (lows at the '
      'front), the whole nest turning slowly (Bad Normals)', 'MESH_UVSPHERE')
def _shock_domes(stems):
    lay = add_layer('SHOCK_DOMES', 'Shock Domes', surface='CONTOUR', palette='STEEL', glow=3.0, loc=(0.0, 0.0, -1.0),
                    inputs={'Shells': 12, 'Spacing': 0.34, 'Start': 0.45, 'Speed': 4.5, 'Dome': 1.0, 'Ripple': 0.18,
                            'Segments': 48, 'Rings': 20, 'Spin (turns per bar)': 0.02, 'Core': 0.35,
                            'Hit Glow': 2.5, 'Snare Hits': 0.6, 'Rest': 0.06, 'Band Glow': 0.6, 'Curve': 2.0,
                            'Fade (m)': 3.0, 'Drop Glow': 0.8})
    _colours(lay, MX_Accent='#2fd8ff', MX_Hot='#f0fdff', MX_Cool='#2f8bff', MX_Fire='#ffb02e')
    _knobs(lay, MX_Lines=7.0, MX_Line=0.012, MX_Outline=0.9)
    _cam(mode=0, radius=15.0, height=4.0, target_z=0.6, lens=35.0, orbit_range=60.0, bars_per_orbit=16.0)


@look('PLASMA_BRIDGE', 'Plasma Bridge', 'Iago Mota\'s plasma: hair-fine filaments arcing between two glowing poles '
      'over his dark violet glow, each its band (the lows in the middle of the bundle), writhing on a noise that '
      'flows with time and wilder on the kick; every hit a bolt of light running in along every filament from the '
      'poles to the middle, the bass bowing the arc higher, the filaments coloured by how far they are from a pole - '
      'hot near the poles, cooling violet in the middle (Iago Mota)', 'FORCE_CHARGE')
def _plasma_bridge(stems):
    lay = add_layer('PLASMA_BRIDGE', 'Plasma Bridge', surface='FILAMENT', palette='STEEL', glow=1.6,
                    loc=(0.0, 0.0, 0.0),
                    inputs={'Filaments': 180, 'Points': 96, 'Span': 6.0, 'Arc': 1.1, 'Bass Arc': 0.8, 'Spread': 0.5,
                            'Writhe': 0.35, 'Writhe Scale': 1.2, 'Writhe Speed': 0.6, 'Kick Writhe': 0.6, 'Pole': 0.2,
                            'Run (s)': 0.25, 'Hit Glow': 3.0, 'Snare Hits': 0.6, 'Rest': 0.25, 'Band Glow': 1.0,
                            'Curve': 2.0, 'Drop Glow': 0.8, 'Thickness': 0.004})
    _colours(lay, MX_Accent='#5a7bff', MX_Hot='#eef2ff', MX_Fade='#2c1d78')
    _knobs(lay, MX_Glow=1.6)
    _cam(mode=1, radius=9.0, height=0.6, target_z=0.4, lens=35.0)


_section('Bad Normals', 'SHOCK_DOMES')
_section('Iago Mota', 'PLASMA_BRIDGE')
ICONS.update({'SHOCK_DOMES': 'MESH_UVSPHERE', 'PLASMA_BRIDGE': 'FORCE_CHARGE'})
CAM_BAND.update({'SHOCK_DOMES': (5, 45), 'PLASMA_BRIDGE': (-15, 35)})


STYLES.update({
    'LIGHTNING_TREE': ('MX LightningTree', 'Lightning Tree', 'Bolts forking as they fall, struck anew on the beat, '
                       'growing down from the sky and flashing on the hits, each level its band'),
    'IMPACT_BURST': ('MX ImpactBurst', 'Impact Burst', 'An anime impact star in flat toon bands and ink, punched out on '
                     'every kick, toon shockwave rings racing out from it, held on 2s'),
})


@look('LIGHTNING_TREE', 'Lightning Tree', 'MTR Animation\'s lightning (v34: his Lightning Generator\'s way - one '
      'main channel and branches off it, not a tree forking in two): three bolts from the sky to a dark glossy floor, '
      'each one main channel wandering at every scale and kinked at every point, branches leaving it at random places '
      'and leaning out and down, twigs off the branches, each thinner and dimmer - struck anew on the beat, each on '
      'its own part of it, the leader stepping down from the sky and the channel flashing as it touches the ground, '
      'the kick and the snare re-flashing it as it fades; the channel lit by the lows, the twigs by the highs (MTR '
      'Animation)', 'LIGHT_SUN')
def _lightning_tree(stems):
    lay = add_layer('LIGHTNING_TREE', 'Lightning Tree', surface='VEIL', palette='STEEL', glow=3.5,
                    loc=(0.0, 0.0, -1.6),
                    inputs={'Trees': 3, 'Tree Spacing': 4.2, 'Height': 7.5, 'Drift': 1.6, 'Points': 48, 'Jag': 0.3,
                            'Jag Scale': 1.4, 'Kinks': 0.6, 'Branches': 7, 'Branch Length': 0.36, 'Twigs': 12,
                            'Twig Length': 0.13, 'Spread': 1.0, 'Strikes per Beat': 1.0, 'Grow': 0.16,
                            'Hit Glow': 3.0, 'Snare Hits': 0.8, 'Rest': 0.35, 'Band Glow': 1.0, 'Curve': 2.0,
                            'Fade': 2.5, 'Return Flash': 2.5, 'Side Glow': 0.5, 'Drop Glow': 0.8, 'Thickness': 0.03})
    _colours(lay, MX_Accent='#7fa6ff', MX_Hot='#f4f8ff')
    _cam(mode=1, radius=13.0, height=1.2, target_z=1.6, lens=30.0)


@look('IMPACT_BURST', 'Impact Burst', 'TheMathewFlames\' impact frame as a visualizer: a jagged anime star of light '
      'in flat toon bands with an ink outline and a white-hot core, punched out on every kick and snapping round on '
      'the beat, its spikes re-drawn every beat; toon shockwave rings in ink and colour racing out from it on every '
      'hit; all of it held on 2s like his animation (TheMathewFlames)', 'LIGHT_SUN')
def _impact_burst(stems):
    lay = add_layer('IMPACT_BURST', 'Impact Burst', surface='TOON', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.4),
                    inputs={'Spikes': 14, 'Size': 1.6, 'Inner': 0.45, 'Spike Jitter': 0.45, 'Punch': 0.8,
                            'Beat Turn': 0.08, 'Ink': 0.12, 'Core': 0.45, 'Rings': 10, 'Ring Spacing': 0.7,
                            'Ring Delay': 0.05, 'Ring Width': 0.2, 'Threshold': 0.25, 'Hold (frames)': 2})
    _colours(lay, MX_Accent='#ff3d8a', MX_Hot='#fff6d8')
    _cam(mode=1, radius=10.0, height=0.4, target_z=0.4, lens=35.0)


_section('MTR Animation', 'LIGHTNING_TREE')
_section('TheMathewFlames', 'IMPACT_BURST')
ICONS.update({'LIGHTNING_TREE': 'LIGHT_SUN', 'IMPACT_BURST': 'LIGHT_SUN'})
CAM_BAND.update({'LIGHTNING_TREE': (-10, 30), 'IMPACT_BURST': (-15, 25)})
CAM_FRONT.update({'IMPACT_BURST': 40})


STYLES.update({
    'DOOR_HALL': ('MX DoorHall', 'Door Hall', "wo1fs' grey hall of doorways in partitions, flown down on the beat - "
                  'moulded architraves, wainscot, side doors ajar onto the dark, a bulb in every bay carrying the '
                  'music down the hall to a doorway at the end'),
})


@look('DOOR_HALL', 'Door Hall', 'wo1fs\' hall of doorways (their place S12, from the Iowa visual, to their detail '
      'pass - v34, round 7: "make the doorways more detailed and remove the glow from the edges of the doors"): a grey '
      'plaster corridor cut by a partition every 3.2 m, each with a moulded doorway - an architrave stepped three '
      'deep, plinth blocks, a frieze and a cornice over it, lined jambs - raised-panel wainscot with a dado rail and '
      'skirting, a ceiling cornice, side doors some ajar onto the dark, papers and fallen plaster on a checker tile '
      'floor; flown down on the beat toward a doorway at the end with a figure standing in it, a bulb on a cord in '
      'every bay carrying the music down the hall - every hit a wave of light racing away down the bulbs (wo1fs)',
      'MESH_PLANE')
def _door_hall(stems):
    lay = add_layer('DOOR_HALL', 'Door Hall', surface='HALL', palette='STEEL', glow=2.0, loc=(0.0, 0.0, 0.4 - 1.7),
                    inputs={'Frames': 12, 'Spacing': 3.2, 'Width': 3.2, 'Height': 3.8, 'Door Width': 1.5,
                            'Door Height': 2.6, 'Wall Depth': 0.22, 'Steps': 3, 'Side Doors': 0.6, 'Bulbs': 1.0,
                            'Debris': 0.6, 'Tile': 0.4, 'Near End': -1.0, 'Figure': 1.0, 'Light Speed': 40.0,
                            'Light From': 1.0, 'Hit Glow': 2.0, 'Snare Hits': 0.7, 'Rest': 0.15, 'Band Glow': 0.8,
                            'Curve': 2.0, 'Drop Glow': 0.8, 'Fade (m)': 30.0, 'Bulb Glow': 1.2, 'Door Glow': 1.5,
                            'Speed (frames per beat)': 0.25, 'Ease': 1.0})
    _colours(lay, MX_Accent='#cfe8ec', MX_Hot='#ffffff')
    _cam(mode=3, radius=10.0, target_z=0.4, lens=16.0)


_section('wo1fs', 'DOOR_HALL')
ICONS.update({'DOOR_HALL': 'MESH_PLANE'})
CAM_BAND.update({'DOOR_HALL': (-8, 8)})
CAM_FRONT.update({'DOOR_HALL': 20})
