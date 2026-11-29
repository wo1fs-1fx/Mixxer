"""v32: the presets and Looks by kind (round 5, on the Studio's library: "instead of the artist name can we kind of
call them "HUDs" "Waveform" etc. just so its easier to find what im looking for"). The gallery's filter and the
library's chips show these; the artist stays in each one's name line and in the search.

A preset's kind is in PRESET_KIND, else its Look's; a Look's in LOOK_KIND, else WAVEFORMS (Mixxer's own) or the
first word that fits its name.
"""

KINDS = [
    ('TUNNELS', 'Tunnels', 'Flying through: rings, lattices, streaks, greebles, warp and razor tunnels'),
    ('HUDS', 'HUDs', 'HUD walls, glitch panels, holograms, screens and circuitry'),
    ('TERRAIN', 'Terrain', 'Lands, canyons, floors and tiles flown over'),
    ('CORES', 'Orbs & Cores', 'Spheres and pieces lit from within: blooms, lanterns, plasma, storms in a ball'),
    ('RINGS', 'Rings', 'Rings, halos, coronas and mandalas'),
    ('LINES', 'Cables & Lines', 'Cables, strands, streaks and lines of light'),
    ('WAVEFORMS', 'Waveforms', 'The song drawn as waves, spectrums, scopes and bars'),
    ('SCENES', 'Scenes', 'Whole sets: graves, skylines, temples, rooms'),
]
LABEL = {k: lab for k, lab, _d in KINDS}

LOOK_KIND = {
    # Mixxer's own: the waveforms and spectrums (WAVEFORMS by default), but these
    'TUNNEL': 'TUNNELS', 'SPEC_TUNNEL': 'TUNNELS', 'ORB': 'CORES', 'HALO': 'RINGS', 'PULSE': 'RINGS',
    'PLANET': 'RINGS', 'STEM_RINGS': 'RINGS', 'TOWER': 'RINGS', 'TERRAIN': 'TERRAIN',
    # the artists'
    'HOLO_STACK': 'HUDS', 'COMETS': 'RINGS', 'RIPPLES': 'HUDS', 'OPART': 'RINGS', 'CRACKLE_RING': 'RINGS',
    'SPIKY_BALL': 'CORES', 'RING_CASCADE': 'RINGS', 'NETWORK_SPHERE': 'CORES', 'CIRCUIT_BOARD': 'HUDS',
    'CORE_RING': 'RINGS', 'GLITCH_PANELS': 'HUDS', 'GLITCH_GRID': 'HUDS', 'GLITCH_WALL': 'HUDS',
    'GLITCH_TUNNEL': 'TUNNELS', 'VORTEX_STRANDS': 'LINES', 'PLASMA_ORB': 'CORES', 'CORE_BLOOM': 'CORES',
    'LATTICE_TUNNEL': 'TUNNELS', 'STREAK_TUNNEL': 'TUNNELS', 'HYPERSPACE': 'TUNNELS', 'GREEBLE_TUBE': 'TUNNELS',
    'RING_TUNNEL': 'TUNNELS', 'HEX_TUNNEL': 'TUNNELS', 'DATA_BLOOM': 'CORES', 'HUD_TUNNEL': 'HUDS',
    'CABLE_BUNDLE': 'LINES', 'HOLO_TERRAIN': 'TERRAIN', 'WAVY_TILES': 'TERRAIN', 'ISO_TUNNEL': 'TUNNELS',
    'ASCII': 'HUDS', 'NUMBERS': 'HUDS', 'ASCII_TUNNEL': 'TUNNELS', 'MANDALA': 'RINGS', 'LANTERN': 'CORES',
    'MENGER_LANTERN': 'CORES', 'GYROID_CORE': 'CORES', 'SIGIL': 'RINGS', 'THORN_HALO': 'RINGS',
    'CANDLES': 'SCENES', 'AURORA': 'SCENES', 'BLOOD_MOON': 'SCENES', 'STIPPLE': 'WAVEFORMS',
    'PHOSPHOR': 'WAVEFORMS', 'BEAD_RINGS': 'RINGS', 'SPECTRUM_BLOOM': 'CORES', 'RAZOR': 'TUNNELS',
    'PULSE_SPHERE': 'CORES', 'CORONA': 'RINGS', 'VORTEX_RING': 'RINGS', 'STORM_ORB': 'CORES',
    'FRACTAL_BLOOM': 'CORES', 'WARP_TUNNEL': 'TUNNELS', 'SPEED_LINES': 'LINES',
    # v32's fusions and tutorials
    'FIBER_HUD': 'HUDS', 'ISO_HUD': 'TUNNELS', 'LATTICE_ISO': 'TUNNELS', 'CRACKLE_PLAIN': 'TERRAIN',
    'SHARD_RINGS': 'RINGS',
    # v33's
    'BONE_TUNNEL': 'TUNNELS', 'CLOUD_TUNNEL': 'TUNNELS', 'HUD_CYLINDER': 'HUDS', 'SHARD_FIELD': 'TUNNELS',
    'STORM_HUD': 'TUNNELS', 'FIELD_CAGE': 'LINES', 'SHOCK_DOMES': 'CORES', 'PLASMA_BRIDGE': 'LINES',
    'LIGHTNING_TREE': 'LINES', 'IMPACT_BURST': 'RINGS', 'DOOR_HALL': 'TUNNELS',
    'ENERGY_BLASTER': 'LINES', 'GLYPH_STREET': 'TUNNELS', 'TV_WALL': 'HUDS', 'PIXEL_SORT': 'LINES',
    'FIBRE_EYE': 'CORES',
    'CORONA_TUNNEL': 'TUNNELS', 'RADAR_SCOPE': 'HUDS',
    # v35's
    'TESSERACT': 'CORES', 'FUSION_CORE': 'CORES', 'HAIR_TUNNEL': 'TUNNELS', 'LED_CATHEDRAL': 'SCENES',
    'SHAFT': 'TUNNELS', 'DUNGEON': 'SCENES', 'HOLO_GLOBE': 'HUDS',
    # v36's (Cinematic Cookie's shots)
    'MEMORY_SMEAR': 'SCENES', 'MEMORY_SEA': 'TERRAIN', 'MEMORY_SCATTER': 'TUNNELS', 'LIGHT_BURST': 'CORES',
    'LINE_WORLD': 'TUNNELS', 'POINT_SCAN': 'SCENES', 'WIRE_TANGLE': 'LINES', 'MOON_SURFACE': 'TERRAIN',
    'CLOUD_SKY': 'SCENES', 'PAINT_TOWN': 'SCENES', 'VORTEX': 'CORES',
    # v37's
    'CLOUD_LIGHT': 'SCENES', 'KALEIDO_CITY': 'RINGS', 'JULIA_4D': 'CORES', 'SDF_MORPH': 'CORES',
    'LAYERED_TYPE': 'RINGS', 'TEXT_TRAIL': 'LINES', 'GRADIENT_ART': 'LINES', 'GLASS_FLOWER': 'CORES',
    'HOLO_PROJECTOR': 'HUDS', 'SHOCK_VOLUME': 'CORES', 'SYMBIOTE': 'LINES', 'PIXEL_HAND': 'LINES',
    # v38's
    'FRACTAL_TILES': 'TUNNELS', 'HOLO_CORNERS': 'TUNNELS',
    # v43's: the Fusion Blends, each with the kind of the preset it is drawn from
    'LEADED_CORNERS': 'TUNNELS', 'DAMASK_CORNERS': 'TUNNELS', 'AZULEJO_CORNERS': 'TUNNELS', 'NAUTILUS_RINGS': 'TUNNELS',
    'PAPER_CANYON': 'TERRAIN', 'MAKIE_CANYON': 'TERRAIN', 'CLOISONNE_HUD': 'HUDS', 'FILM_WISP': 'CORES',
    'HOPF_CORONA': 'RINGS', 'GUILLOCHE_CORE': 'RINGS',
    # v44's: two more Fusion Blends, and the Song Machines
    'DAMASK_TUNNEL': 'TUNNELS', 'MAKIE_CORNERS': 'TERRAIN',
    'STEP_CITY': 'TERRAIN', 'STEM_RANGES': 'TERRAIN', 'TEMPO_ORRERY': 'RINGS', 'SUMINAGASHI': 'RINGS',
    'STEREO_WINGS': 'CORES',
    # v45's: five more Song Machines, and a variant of each of the four kept
    'FERRO_BASS': 'SCENES', 'STEM_RIVER': 'TERRAIN', 'VOICE_BRUSH': 'SCENES', 'SOUND_KNOTS': 'WAVEFORMS',
    'KICK_SUNFLOWER': 'RINGS', 'STEP_CITY_CORNERS': 'TERRAIN', 'SUMI_PAPER': 'RINGS', 'MORPHO_WINGS': 'CORES',
    'STEM_TUNNEL': 'TUNNELS',
    # v46's: four more Song Machines, and a variant of each of the six kept
    'CHLADNI_PLATE': 'SCENES', 'TESLA_COIL': 'LINES', 'EVENT_HORIZON': 'RINGS',
    'KINETIC_RAIN': 'SCENES', 'WAVE_TUNNEL': 'TUNNELS', 'LASER_KNOTS': 'WAVEFORMS',
    'FERRO_SPHERE': 'CORES', 'HIT_GALAXY': 'RINGS', 'GLASSWING': 'CORES', 'GOLD_INK': 'RINGS',
    # v47's: four beat-locked Song Machines, and two beat variants each of Laser Knots and Ferro Sphere
    'PENDULUM_WAVE': 'SCENES', 'PIPE_DREAM': 'SCENES', 'BEAT_CUBE': 'CORES', 'SPEAKER_WALL': 'SCENES',
    'BEAT_LASERS': 'WAVEFORMS', 'KNOT_TURNS': 'WAVEFORMS', 'PULSE_SPHERE': 'CORES', 'CLOCK_SPHERE': 'CORES',
    # v48's: five more Song Machines
    'FLIP_WALL': 'HUDS', 'RIPPLE_TANK': 'RINGS', 'HARMONOGRAPH': 'LINES', 'IRIS_WALL': 'SCENES', 'GIMBAL': 'RINGS',
    # v49's: five more Song Machines, and two beat-locked Harmonographs
    'CLOCKWORK': 'RINGS', 'PRESS_LINE': 'SCENES', 'STRANDBEEST': 'SCENES', 'MUSIC_BOX': 'SCENES',
    'WAVE_MACHINE': 'WAVEFORMS', 'HARMONO_BAR': 'LINES', 'HARMONO_2BAR': 'LINES',
    # v50's: Modular - the Cloner's patches and the Screen's
    'CUBE_WAVE': 'TERRAIN', 'TWIST_TUNNEL': 'TUNNELS', 'PHASE_RINGS': 'RINGS', 'TILE_TURN': 'TERRAIN',
    'PLASMA_LINES': 'LINES', 'MOIRE': 'RINGS', 'VIDEO_SYNTH': 'HUDS', 'RASTER_BARS': 'LINES',
    # v51's: Modular 2 - four more of each
    'SPECTRUM_TUBE': 'TUNNELS', 'SPECTROGRAM': 'WAVEFORMS', 'WAVE_DOTS': 'TERRAIN', 'HEX_TWIST': 'TUNNELS',
    'POLAR_TUNNEL': 'TUNNELS', 'METABALL_LINES': 'LINES', 'KALEIDO_FRACTAL': 'RINGS', 'MATRIX_RAIN': 'HUDS',
    # v52's: Modular 3 - six Screen pictures and the Cloner's Line patches
    'RADAR_SWEEP': 'HUDS', 'LISSAJOUS_SCOPE': 'WAVEFORMS', 'CIRCUIT_TRACES': 'HUDS', 'HEX_HUD': 'HUDS',
    'DATA_WALL': 'HUDS', 'WARP_GRID': 'LINES', 'PULSAR_RIDGES': 'WAVEFORMS', 'LINE_TUNNEL': 'TUNNELS',
    'SONAR_RINGS': 'RINGS',
    # v53's: Modular 4 - six Screen pictures and the Cloner's wire mesh patches
    'SIGNAL_WATERFALL': 'HUDS', 'STRIP_CHART': 'HUDS', 'COLLIDER': 'HUDS', 'CONSTELLATION': 'HUDS',
    'TERMINAL': 'HUDS', 'EYE_DIAGRAM': 'WAVEFORMS', 'WIRE_TERRAIN': 'WAVEFORMS', 'WIRE_TUNNEL': 'TUNNELS',
    'POLAR_WEB': 'RINGS',
    # v54's: Modular 5 - techniques: Chaos's and Automaton's patches, three Screen pictures, the time-slipped three
    'FRACTAL_FLAME': 'CORES', 'CLIFFORD_DUST': 'LINES', 'JULIA_DUST': 'RINGS', 'LIFE_BAR': 'HUDS',
    'BRAIN_STORM': 'HUDS', 'RULE_30': 'HUDS', 'SLIPPED_TRACES': 'HUDS', 'ECHO_HEX': 'HUDS', 'SPIRAL_RADAR': 'HUDS',
    'TWISTER': 'LINES', 'VECTOR_MONITOR': 'HUDS', 'ARROW_FIELD': 'WAVEFORMS',
}

PRESET_KIND = {
    'DK_THROAT': 'TUNNELS', 'DK_RIPPLE': 'HUDS', 'DK_CIRCUIT': 'HUDS', 'DK_CASCADE': 'RINGS',
    'MH_MONITORS': 'SCENES', 'MH_TEMPLE': 'SCENES', 'MH_DATA': 'SCENES', 'XV_GRAVES': 'SCENES',
    'XV_BLOODMOON': 'SCENES', 'XV_SKYLINE': 'SCENES', 'ED_LASER': 'TUNNELS', 'MTR_RINGS': 'RINGS',
    'MTR_BLOOM': 'CORES', 'IM_CORONA': 'RINGS', 'MF_MANGA': 'TUNNELS', 'MF_PRINT': 'LINES',
    # v34: the old HUD displays (round 7: "a green crt look as if its an old HUD display") with the HUDs
    'BN_MELTHUD': 'HUDS', 'BN_MELTSCOPE': 'HUDS', 'BN_DOMESRADAR': 'HUDS', 'BN_SPHEREHUD': 'HUDS',
    'IM_BLASTERHUD': 'HUDS',
    # v35: the storm flown through with the scenes; the clash with the lattice a tunnel (its Look's)
    'MTR_STORMCLOUDS': 'SCENES',
    'CC_WIRES': 'LINES',
    # v36: the tesseracts flown through a tunnel; the bolts out of the storm cloud with the scenes
    'MTR_LIGHTNING': 'SCENES',
}

_WORDS = (('tunnel', 'TUNNELS'), ('hud', 'HUDS'), ('glitch', 'HUDS'), ('terrain', 'TERRAIN'), ('tile', 'TERRAIN'),
          ('ring', 'RINGS'), ('halo', 'RINGS'), ('orb', 'CORES'), ('core', 'CORES'), ('bloom', 'CORES'),
          ('cable', 'LINES'), ('line', 'LINES'), ('strand', 'LINES'))


def look_kind(key):
    from .viz import layers
    if key in LOOK_KIND:
        return LOOK_KIND[key]
    name = (layers.LOOKS.get(key, (key,))[0] or key).lower()
    for w, k in _WORDS:
        if w in name:
            return k
    return 'WAVEFORMS'


def preset_kind(key):
    from . import defaults
    if key in PRESET_KIND:
        return PRESET_KIND[key]
    spec = defaults.PRESETS[key][4] if key in defaults.PRESETS else {}
    look = spec.get('kind_look') or spec.get('look')
    if spec.get('kind'):
        return spec['kind']
    return look_kind(look) if look else 'SCENES'


def preset_groups():
    """[(kind label, [preset keys])] in the presets' own order, kinds with none left out."""
    from . import defaults
    out = []
    for k, lab, _d in KINDS:
        keys = [p for p in defaults.ORDER if p in defaults.PRESETS and preset_kind(p) == k]
        if keys:
            out.append((lab, keys))
    return out


def look_groups():
    """[(kind label, [Look keys])] in the panel's order (the Looks the panel lists), kinds with none left out."""
    from .viz import layers
    listed = list(dict.fromkeys(k for _t, ks in getattr(layers, 'LOOK_GROUPS', []) for k in ks if k in layers.LOOKS))
    out = []
    for k, lab, _d in KINDS:
        keys = [x for x in listed if look_kind(x) == k]
        if keys:
            out.append((lab, keys))
    return out
