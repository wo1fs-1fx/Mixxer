"""v55: the controls that changed nothing in each preset's picture when it was tested as it is built - Preset
Settings draws them folded away ('No effect in this preset'), see adjust.quiet_ids. Written by
tests/tool_v55_quiet.py from the audit's renders (tests/tool_v55_audit.py); not by hand.

From 492 presets audited on after2: 565 of 7650 controls in view quiet, in 232 presets; the Glow over all quiet in 27,
the whole picture turned in 8.

QUIET = {preset key: ((its visualizers' names), frozenset(control ids))}"""
QUIET = {
    'BL_AZULEJOCORNERS': (('MX_Azulejo Tunnel',), frozenset((
        'C|Azulejo Tunnel Sleeve|Peaks', 'C|Azulejo Tunnel|Accent', 'C|Azulejo Tunnel|Green',
        'C|Azulejo Tunnel|Peaks', 'C|Azulejo Tunnel|Red',
    ))),
    'BL_DAMASKCORNERS': (('MX_Damask Corners',), frozenset((
        'C|Damask Corners|Accent', 'C|Damask Corners|Green', 'C|Damask Corners|Peaks', 'C|Damask Corners|Red',
    ))),
    'BL_DAMASKTUNNEL': (('MX_Damask Tunnel',), frozenset((
        'C|Damask Tunnel|Accent', 'C|Damask Tunnel|Green', 'C|Damask Tunnel|Peaks', 'C|Damask Tunnel|Red',
    ))),
    'BL_FILMWISP': (('MX_Film Wisp', 'MX_Film Wisp Core'), frozenset((
        'C|Film Wisp Core|Accent', 'C|Film Wisp Core|Metal', 'E|Film Wisp|in:Light Speed', 'T|Film Wisp Core|MX Film',
        'T|Film Wisp Core|MX Film Glow', 'T|Film Wisp Core|MX Film Span', 'T|Film Wisp Core|MX Tint',
        'T|Film Wisp|MX Film Span',
    ))),
    'BL_GUILLOCHECORE': (('MX_Guilloche Core', 'MX_Guilloche Core Dial'), frozenset((
        'C|Guilloche Core Dial|Peaks', 'C|Guilloche Core|Board', 'C|Guilloche Core|Board Pads',
    ))),
    'BL_LEADEDCORNERS': (('MX_Leaded Corners',), frozenset((
        'C|Leaded Corners|Accent', 'C|Leaded Corners|Green', 'C|Leaded Corners|Peaks', 'C|Leaded Corners|Red',
    ))),
    'BL_MAKIECANYON': (('MX_Maki-e Canyon',), frozenset((
        'H|Maki-e Canyon|Floor',
    ))),
    'BL_MAKIECORNERS': (('MX_Maki-e Corners',), frozenset((
        'H|Maki-e Corners|Floor',
    ))),
    'BL_PAPERCANYON': (('MX_Paper Canyon',), frozenset((
        'H|Paper Canyon|Floor',
    ))),
    'BN_DOMESRADAR': (('MX_Shock Domes',), frozenset((
        'C|Lights|Key',
    ))),
    'BN_FLATMANDALA': (('MX_Kaleido City',), frozenset((
        'C|Kaleido City|Accent', 'C|Kaleido City|Monkeys',
    ))),
    'BN_FOLDCROWN': (('MX_Kaleido City',), frozenset((
        'C|Kaleido City|Accent', 'C|Kaleido City|Monkeys',
    ))),
    'BN_FRACTALCORNERS': (('MX_Fractal Tiles',), frozenset((
        'C|Lights|Far',
    ))),
    'BN_FRACTALNEON': (('MX_Fractal Tiles',), frozenset((
        'C|Lights|Far',
    ))),
    'BN_HEXCITY': (('MX_Kaleido City',), frozenset((
        'C|Kaleido City|Accent', 'C|Kaleido City|Monkeys',
    ))),
    'BN_LAYERS': (('MX_Layered Type',), frozenset((
        'C|Lights|Fill',
    ))),
    'BN_MELTHUD': (('MX_Pixel Sort',), frozenset((
        'C|Lights|Key',
    ))),
    'BN_MELTSCOPE': (('MX_Pixel Sort',), frozenset((
        'C|Lights|Key', 'E|Pixel Sort|k:Roughness', 'S|key_light',
    ))),
    'BN_OCTAGON': (('MX_Kaleido City',), frozenset((
        'C|Kaleido City|Domes', 'C|Kaleido City|Stone', 'C|Kaleido City|Stone Dark', 'C|Kaleido City|Stone Light',
        'C|Kaleido City|Windows',
    ))),
    'BN_ONIONLOOP': (('MX_Fractal Tiles',), frozenset((
        'C|Lights|Far',
    ))),
    'BN_PENTAGON': (('MX_Kaleido City',), frozenset((
        'C|Kaleido City|Domes', 'C|Kaleido City|Stone', 'C|Kaleido City|Stone Dark', 'C|Kaleido City|Stone Light',
        'C|Kaleido City|Windows',
    ))),
    'BN_PIXELHAND': (('MX_Pixel Sort Hand',), frozenset((
        'C|Pixel Sort Hand|Cool',
    ))),
    'BN_SHOCKDOMES': (('MX_Shock Domes',), frozenset((
        'C|Lights|Key',
    ))),
    'BN_STONEHEX': (('MX_Kaleido City',), frozenset((
        'C|Kaleido City|Accent', 'C|Kaleido City|Monkeys',
    ))),
    'CC_AMBERTUNNEL': (('MX_Hair Tunnel',), frozenset((
        'C|Hair Tunnel|Disc',
    ))),
    'CC_FISHWIRES': (('MX_Wire Tangle',), frozenset((
        'C|Wire Tangle|Peaks', 'S|lens',
    ))),
    'CC_GOLDENBURST': (('MX_Light Burst',), frozenset((
        'E|Light Burst|in:Snare Hits',
    ))),
    'CC_HYPERTUNNEL': (('MX_Hair Tunnel',), frozenset((
        'C|Hair Tunnel|Disc',
    ))),
    'CC_LENSWIRES': (('MX_Wire Tangle',), frozenset((
        'C|Wire Tangle|Peaks', 'S|lens',
    ))),
    'CC_LIGHTBURST': (('MX_Light Burst',), frozenset((
        'E|Light Burst|in:Snare Hits',
    ))),
    'CC_LIGHTTUNNEL': (('MX_Hair Tunnel',), frozenset((
        'C|Hair Tunnel|Disc',
    ))),
    'CC_LINENEON': (('MX_Line World',), frozenset((
        'S|lens',
    ))),
    'CC_LINEROOM': (('MX_Line World',), frozenset((
        'S|lens',
    ))),
    'CC_MEMORYCRUMBLE': (('MX_Memory Smear',), frozenset((
        'M|hue',
    ))),
    'CC_MEMORYSCAN': (('MX_Point Scan', 'MX_Memory Smear'), frozenset((
        'C|Memory Smear|Specks',
    ))),
    'CC_MEMORYSEALOW': (('MX_Memory Sea',), frozenset((
        'C|Lights|Sun', 'E|Memory Sea|k:Roughness', 'S|sun',
    ))),
    'CC_MEMORYSMEAR': (('MX_Memory Smear',), frozenset((
        'C|Memory Smear|Specks', 'E|Memory Smear|in:Rest', 'M|hue',
    ))),
    'CC_MOONEARTH': (('MX_Moon Surface',), frozenset((
        'E|Moon Surface|in:Band Glow', 'E|Moon Surface|in:Snare Hits',
    ))),
    'CC_MOONSURFACE': (('MX_Moon Surface',), frozenset((
        'E|Moon Surface|in:Band Glow', 'E|Moon Surface|in:Snare Hits',
    ))),
    'CC_SMEARCRT': (('MX_Memory Smear',), frozenset((
        'C|Memory Smear|Specks', 'M|hue',
    ))),
    'CC_SMEARDITHER': (('MX_Memory Smear',), frozenset((
        'M|hue',
    ))),
    'CC_SMEARKALEIDO': (('MX_Memory Smear',), frozenset((
        'C|Memory Smear|Specks', 'E|Memory Smear|in:Hit Glow', 'E|Memory Smear|in:Rest', 'M|hue',
    ))),
    'CC_SMEARRAYS': (('MX_Memory Smear',), frozenset((
        'M|hue',
    ))),
    'CC_SMEARTAPE': (('MX_Memory Smear',), frozenset((
        'C|Memory Smear|Specks', 'M|hue',
    ))),
    'CC_STREAKWIRES': (('MX_Wire Tangle',), frozenset((
        'C|Wire Tangle|Peaks',
    ))),
    'CC_WIREPANO': (('MX_Wire Tangle',), frozenset((
        'S|lens',
    ))),
    'CC_WIREPANOCRT': (('MX_Wire Tangle',), frozenset((
        'S|lens',
    ))),
    'CC_WIREPANODITHER': (('MX_Wire Tangle',), frozenset((
        'S|lens',
    ))),
    'CC_WIRES': (('MX_Hair Tunnel',), frozenset((
        'C|Hair Tunnel|Accent', 'C|Hair Tunnel|Disc', 'C|Hair Tunnel|Peaks', 'E|Hair Tunnel|in:Band Glow',
        'E|Hair Tunnel|in:Drop Glow', 'E|Hair Tunnel|in:Hit Glow', 'E|Hair Tunnel|in:Light Speed',
        'E|Hair Tunnel|in:Rest', 'E|Hair Tunnel|in:Snare Hits',
    ))),
    'CGM_GYROID': (('MX_Gyroid Core', 'MX_Gyroid Core Core'), frozenset((
        'C|Gyroid Core Core|Stone', 'E|Gyroid Core Core|k:Roughness',
    ))),
    'CGM_GYROIDDRIFT': (('MX_Gyroid Core', 'MX_Gyroid Core Core'), frozenset((
        'C|Gyroid Core Core|Stone', 'E|Gyroid Core Core|k:Roughness',
    ))),
    'CGM_MENGER': (('MX_Menger Lantern', 'MX_Menger Lantern Core'), frozenset((
        'C|Menger Lantern Core|Stone', 'C|Menger Lantern|Peaks', 'E|Menger Lantern Core|k:Roughness',
    ))),
    'CGM_MENGERDRIFT': (('MX_Menger Lantern', 'MX_Menger Lantern Core'), frozenset((
        'C|Menger Lantern Core|Stone', 'C|Menger Lantern|Peaks', 'E|Menger Lantern Core|k:Roughness',
    ))),
    'DK_BLOOM': (('MX_Core Bloom', 'MX_Core Bloom Core'), frozenset((
        'C|Core Bloom|Peaks',
    ))),
    'DK_BLOOMDITHER': (('MX_Core Bloom', 'MX_Core Bloom Core'), frozenset((
        'C|Core Bloom|Peaks',
    ))),
    'DK_BONETUNNEL': (('MX_Bone Tunnel',), frozenset((
        'C|Bone Tunnel|Accent', 'C|Bone Tunnel|Green', 'C|Bone Tunnel|Peaks', 'C|Bone Tunnel|Red',
    ))),
    'DK_CLOUDTUNNEL': (('MX_Cloud Tunnel',), frozenset((
        'C|Cloud Tunnel|Red', 'S|cam_lights',
    ))),
    'DK_CORERING': (('MX_Core Ring',), frozenset((
        'C|Core Ring|Board', 'C|Core Ring|Board Pads',
    ))),
    'DK_DATABLOOM': (('MX_Data Bloom', 'MX_Data Bloom Core'), frozenset((
        'C|Data Bloom Core|Glass', 'C|Data Bloom Core|Metal', 'E|Data Bloom Core|k:Roughness',
        'E|Data Bloom|in:Dashes',
    ))),
    'DK_DATADRIFT': (('MX_Data Bloom', 'MX_Data Bloom Core'), frozenset((
        'C|Data Bloom Core|Glass', 'C|Data Bloom Core|Metal', 'E|Data Bloom Core|k:Roughness',
        'E|Data Bloom|in:Dashes',
    ))),
    'DK_DATAWISP': (('MX_Data Bloom', 'MX_Data Bloom Core'), frozenset((
        'C|Data Bloom Core|Glass', 'C|Data Bloom Core|Metal', 'E|Data Bloom Core|k:Roughness',
        'E|Data Bloom|in:Light Speed',
    ))),
    'DK_FIBERHUD': (('MX_HUD Tunnel', 'MX_Fibres Floor', 'MX_Fibres Ceiling'), frozenset((
        'C|Fibres Ceiling|Glass', 'C|Fibres Ceiling|Metal', 'C|Fibres Floor|Glass', 'C|Fibres Floor|Metal',
        'E|Fibres Ceiling|k:Roughness', 'E|Fibres Floor|k:Roughness',
    ))),
    'DK_GREEBLEPULSE': (('MX_Greeble Tube',), frozenset((
        'C|Greeble Tube|Accent', 'C|Greeble Tube|Peaks', 'E|Greeble Tube|in:Drop Glow', 'E|Greeble Tube|in:Hit Glow',
        'E|Greeble Tube|in:Rest', 'M|glow',
    ))),
    'DK_HUDCYL': (('MX_HUD Cylinder',), frozenset((
        'C|HUD Cylinder|Red',
    ))),
    'DK_HYPERCLOUD': (('MX_Hyperspace',), frozenset((
        'C|Air|Haze', 'C|Lights|Lens',
    ))),
    'DK_HYPERSTORM': (('MX_Hyperspace',), frozenset((
        'C|Lights|Far',
    ))),
    'DK_HYPERSTORMDITHER': (('MX_Hyperspace',), frozenset((
        'C|Lights|Far',
    ))),
    'DK_ISOCANYON': (('MX_Isoline Terrain',), frozenset((
        'H|Isoline Terrain|Floor',
    ))),
    'DK_ISOCANYONDITHER': (('MX_Isoline Terrain',), frozenset((
        'H|Isoline Terrain|Floor',
    ))),
    'DK_ISOEMBER': (('MX_Isoline Terrain',), frozenset((
        'C|Isoline Terrain|Fire', 'E|Isoline Terrain|k:Hilltops',
    ))),
    'DK_ISOGATES': (('MX_Isoline Tunnel', 'MX_HUD Gates'), frozenset((
        'E|HUD Gates|in:Ease', 'E|HUD Gates|in:Fade (m)', 'E|HUD Gates|in:Light Speed',
    ))),
    'DK_ISOLINES': (('MX_Isoline Terrain',), frozenset((
        'C|Isoline Terrain|Fire', 'E|Isoline Terrain|k:Hilltops',
    ))),
    'DK_ISOPEAKS': (('MX_Isoline Terrain',), frozenset((
        'C|Isoline Terrain|Fire', 'E|Isoline Terrain|k:Hilltops',
    ))),
    'DK_ISORINGS': (('MX_Shard Rings',), frozenset((
        'H|Shard Rings|Warm',
    ))),
    'DK_LATTICEGUT': (('MX_Lattice Tunnel', 'MX_Isoline Land'), frozenset((
        'H|Isoline Land|Floor',
    ))),
    'DK_OPART': (('MX_Op-Art Ring',), frozenset((
        'E|Op-Art Ring|k:Roughness',
    ))),
    'DK_PLASMA': (('MX_Plasma Orb', 'MX_Plasma Orb Glass'), frozenset((
        'C|Lights|Spill', 'C|Plasma Orb Glass|Rim', 'S|core_light',
    ))),
    'DK_RINGFOG': (('MX_Ring Tunnel',), frozenset((
        'S|cam_lights',
    ))),
    'DK_RINGRUSH': (('MX_Ring Tunnel',), frozenset((
        'H|Ring Tunnel|Sleeve',
    ))),
    'DK_RINGSURGE': (('MX_Ring Tunnel',), frozenset((
        'H|Ring Tunnel|Sleeve',
    ))),
    'DK_RINGTUNNEL': (('MX_Ring Tunnel',), frozenset((
        'H|Ring Tunnel|Sleeve',
    ))),
    'DK_RIPPLE': (('MX_Ripple Cells',), frozenset((
        'C|Lights|Strip', 'C|Lights|Top',
    ))),
    'DK_SHARDCLOUD': (('MX_Shard Rings',), frozenset((
        'C|Lights|Red',
    ))),
    'DK_STORMBOLTS': (('MX_Hyperspace',), frozenset((
        'C|Lights|Far',
    ))),
    'DK_STORMDATA': (('MX_Hyperspace',), frozenset((
        'C|Lights|Far',
    ))),
    'DK_STORMGLITCH': (('MX_Hyperspace',), frozenset((
        'C|Lights|Far',
    ))),
    'DK_STORMHUD': (('MX_Hyperspace', 'MX_HUD Tiles'), frozenset((
        'C|Lights|Far',
    ))),
    'DK_STORMIMPACT': (('MX_Hyperspace',), frozenset((
        'C|Lights|Far',
    ))),
    'DK_STORMKALEIDO': (('MX_Hyperspace',), frozenset((
        'C|Lights|Far',
    ))),
    'DK_TILEHAZE': (('MX_Wavy Tiles',), frozenset((
        'C|Wavy Tiles|Peaks',
    ))),
    'DK_WAVYTILES': (('MX_Wavy Tiles',), frozenset((
        'C|Wavy Tiles|Peaks',
    ))),
    'DK_WISPCLOUD': (('MX_Data Bloom', 'MX_Data Bloom Core'), frozenset((
        'C|Data Bloom Core|Glass', 'C|Data Bloom Core|Metal', 'E|Data Bloom Core|k:Roughness',
        'E|Data Bloom|in:Light Speed',
    ))),
    'DK_WISPVIOLET': (('MX_Data Bloom', 'MX_Data Bloom Core'), frozenset((
        'C|Data Bloom Core|Glass', 'C|Data Bloom Core|Metal', 'E|Data Bloom Core|k:Roughness',
        'E|Data Bloom|in:Light Speed',
    ))),
    'ED_RAZOR': (('MX_Razor Tunnel',), frozenset((
        'C|Razor Tunnel|Metal', 'E|Razor Tunnel|k:Roughness',
    ))),
    'FXP_ATTRACTOR': ((), frozenset((
        'F|pal|base',
    ))),
    'FXP_AUTOMATON': ((), frozenset((
        'F|in|Automaton|FX Automaton|Socket_10', 'F|in|Automaton|FX Automaton|Socket_16',
    ))),
    'FXP_BLOOM': ((), frozenset((
        'F|pal|base',
    ))),
    'FXP_BURN': ((), frozenset((
        'F|pal|base',
    ))),
    'FXP_CIRCUIT': ((), frozenset((
        'F|in|Circuit Pulse|FX Circuit Pulse|Socket_6',
    ))),
    'FXP_CRUSH': ((), frozenset((
        'F|pal|base',
    ))),
    'FXP_DOMINO': ((), frozenset((
        'F|pal|base',
    ))),
    'FXP_FORMATION': ((), frozenset((
        'F|pal|base',
    ))),
    'FXP_FU_AZULEJO': ((), frozenset((
        'F|in|Azulejo Core|FX Pixel Burn|Socket_10', 'F|in|Azulejo Core|FX Pixel Burn|Socket_7',
    ))),
    'FXP_FU_HALFTONE': ((), frozenset((
        'F|pal|hot',
    ))),
    'FXP_FU_KNOT': ((), frozenset((
        'F|in|Knot|FX Knot|Socket_10', 'F|in|Knot|FX Knot|Socket_16',
    ))),
    'FXP_FU_KOLAM': ((), frozenset((
        'F|pal|accent',
    ))),
    'FXP_GEODE': ((), frozenset((
        'F|pal|base',
    ))),
    'FXP_GLASS': ((), frozenset((
        'F|pal|base',
    ))),
    'FXP_HARMO': ((), frozenset((
        'F|pal|base',
    ))),
    'FXP_HILBERT': ((), frozenset((
        'F|pal|base',
    ))),
    'FXP_LATTICE': ((), frozenset((
        'F|pal|base',
    ))),
    'FXP_MISPRINT': ((), frozenset((
        'F|in|Impact Star|FX Misprint|Socket_1', 'F|in|Impact Star|FX Misprint|Socket_4',
        'F|in|Speed Lines.001|FX Speed Lines|Socket_0', 'F|in|Speed Lines.001|FX Speed Lines|Socket_1',
        'F|in|Speed Lines.001|FX Speed Lines|Socket_2', 'F|in|Speed Lines.001|FX Speed Lines|Socket_3',
        'F|in|Speed Lines.001|FX Speed Lines|Socket_6',
    ))),
    'FXP_NEON': ((), frozenset((
        'F|in|Neon Sign.003|FX Neon Sign|Socket_1', 'F|pal|base',
    ))),
    'FXP_NIXIE': ((), frozenset((
        'F|pal|base',
    ))),
    'FXP_RIDGES': ((), frozenset((
        'F|pal|accent', 'F|pal|base',
    ))),
    'FXP_RINGS': ((), frozenset((
        'F|pal|base',
    ))),
    'FXP_ROOM': ((), frozenset((
        'F|pal|base',
    ))),
    'FXP_SCAN': ((), frozenset((
        'F|pal|base',
    ))),
    'FXP_SCOPE': ((), frozenset((
        'F|pal|base',
    ))),
    'FXP_SEEDS': ((), frozenset((
        'F|pal|base',
    ))),
    'FXP_SPEAKER': ((), frozenset((
        'F|in|Speaker|FX Speaker|Socket_4', 'F|pal|base',
    ))),
    'FXP_SPECTRUM': ((), frozenset((
        'F|pal|base',
    ))),
    'FXP_STAIR': ((), frozenset((
        'F|pal|base',
    ))),
    'FXP_STRINGS': ((), frozenset((
        'F|pal|accent',
    ))),
    'FXP_SWARM': ((), frozenset((
        'F|pal|base',
    ))),
    'FXP_TESSERACT': ((), frozenset((
        'F|pal|base',
    ))),
    'FXP_TUNNEL': ((), frozenset((
        'F|pal|base',
    ))),
    'FXP_WRAP': ((), frozenset((
        'F|in|Shrink Wrap|FX Shrink Wrap|Socket_8',
    ))),
    'IM_BLASTERBLUE': (('MX_Energy Blaster',), frozenset((
        'C|Energy Blaster|Fade', 'C|Energy Blaster|Specks',
    ))),
    'IM_BLASTERGOLD': (('MX_Energy Blaster',), frozenset((
        'C|Energy Blaster|Fade', 'C|Energy Blaster|Specks',
    ))),
    'IM_BLASTERHUD': (('MX_Energy Blaster',), frozenset((
        'C|Energy Blaster|Fade', 'C|Energy Blaster|Specks',
    ))),
    'IM_PLASMA': (('MX_Plasma Bridge',), frozenset((
        'C|Plasma Bridge|Specks',
    ))),
    'MD_CRUSHEDWISP': (('MX_Data Bloom', 'MX_Data Bloom Core'), frozenset((
        'C|Data Bloom Core|Glass', 'C|Data Bloom Core|Metal', 'E|Data Bloom Core|k:Roughness',
        'E|Data Bloom|in:Light Speed',
    ))),
    'MD_CUBEWAVE': (('MX_Cube Wave',), frozenset((
        'T|Cube Wave|MX Clone Glow',
    ))),
    'MD_EINKHARMONO': (('MX_Harmonograph One Bar',), frozenset((
        'C|Harmonograph One Bar|Last Figure',
    ))),
    'MD_HEXTWIST': (('MX_Hex Twist',), frozenset((
        'C|Hex Twist|Tops', 'T|Hex Twist|MX Clone Edges', 'T|Hex Twist|MX Clone Tops',
    ))),
    'MD_HOLOTUNNEL': (('MX_Line Tunnel',), frozenset((
        'C|Line Tunnel|Tops', 'T|Line Tunnel|MX Clone Edges', 'T|Line Tunnel|MX Clone Tops',
    ))),
    'MD_LINETUNNEL': (('MX_Line Tunnel',), frozenset((
        'C|Line Tunnel|Tops', 'T|Line Tunnel|MX Clone Edges', 'T|Line Tunnel|MX Clone Tops',
    ))),
    'MD_MOSHCANYON': (('MX_Isoline Terrain',), frozenset((
        'H|Isoline Terrain|Floor',
    ))),
    'MD_MOSHEDWAVE': (('MX_Cube Wave',), frozenset((
        'T|Cube Wave|MX Clone Glow',
    ))),
    'MD_PHASERINGS': (('MX_Phase Rings',), frozenset((
        'C|Phase Rings|Bodies', 'C|Phase Rings|Tops', 'T|Phase Rings|MX Clone Edges', 'T|Phase Rings|MX Clone Tops',
    ))),
    'MD_POLARWEB': (('MX_Polar Web',), frozenset((
        'C|Polar Web|Bodies', 'C|Polar Web|Tops', 'E|Polar Web|k:Roughness', 'T|Polar Web|MX Clone Edges',
        'T|Polar Web|MX Clone Tops',
    ))),
    'MD_PULSARRIDGES': (('MX_Pulsar Ridges',), frozenset((
        'C|Pulsar Ridges|Tops', 'T|Pulsar Ridges|MX Clone Edges', 'T|Pulsar Ridges|MX Clone Tops',
    ))),
    'MD_RISINGCORE': (('MX_Core Ring',), frozenset((
        'C|Core Ring|Board', 'C|Core Ring|Board Pads',
    ))),
    'MD_SONARRINGS': (('MX_Sonar Rings',), frozenset((
        'C|Sonar Rings|Bodies', 'C|Sonar Rings|Tops', 'E|Sonar Rings|k:Roughness', 'T|Sonar Rings|MX Clone Edges',
        'T|Sonar Rings|MX Clone Tops',
    ))),
    'MD_SORTEDSTORM': (('MX_Hyperspace',), frozenset((
        'C|Lights|Far',
    ))),
    'MD_SORTEDTWIST': (('MX_Twist Tunnel',), frozenset((
        'C|Twist Tunnel|Tops', 'T|Twist Tunnel|MX Clone Edges', 'T|Twist Tunnel|MX Clone Tops',
    ))),
    'MD_SPECTROGRAM': (('MX_Spectrogram',), frozenset((
        'T|Spectrogram|MX Clone Glow',
    ))),
    'MD_SPECTRUMTUBE': (('MX_Spectrum Tube',), frozenset((
        'T|Spectrum Tube|MX Clone Glow',
    ))),
    'MD_SPIRALRADAR': (('MX_Spiral Radar',), frozenset((
        'C|Spiral Radar|Peaks',
    ))),
    'MD_TWISTTUNNEL': (('MX_Twist Tunnel',), frozenset((
        'C|Twist Tunnel|Tops', 'T|Twist Tunnel|MX Clone Edges', 'T|Twist Tunnel|MX Clone Tops',
    ))),
    'MD_VIDEOSYNTH': (('MX_Video Synth',), frozenset((
        'M|hue',
    ))),
    'MD_WAVEDOTS': (('MX_Wave Dots',), frozenset((
        'C|Wave Dots|Bodies', 'C|Wave Dots|Tops', 'T|Wave Dots|MX Clone Edges', 'T|Wave Dots|MX Clone Tops',
    ))),
    'MD_WIRETERRAIN': (('MX_Wire Terrain',), frozenset((
        'C|Wire Terrain|Tops', 'T|Wire Terrain|MX Clone Edges', 'T|Wire Terrain|MX Clone Tops',
    ))),
    'MD_WIRETUNNEL': (('MX_Wire Tunnel',), frozenset((
        'C|Wire Tunnel|Tops', 'T|Wire Tunnel|MX Clone Edges', 'T|Wire Tunnel|MX Clone Tops',
    ))),
    'MF_CLASHHUD': (('MX_HUD Cylinder', 'MX_Impact Burst'), frozenset((
        'C|HUD Cylinder|Red',
    ))),
    'MH_DATA': (('MX_Kaleidoscope Cube',), frozenset((
        'C|Kaleidoscope Cube|Accent', 'C|Kaleidoscope Cube|Domes', 'C|Kaleidoscope Cube|Monkeys',
        'C|Kaleidoscope Cube|Stone', 'C|Kaleidoscope Cube|Stone Light', 'C|Kaleidoscope Cube|Windows',
        'C|Set: Panels|Accent', 'M|glow', 'S|ring',
    ))),
    'MH_MONITORS': (('MX_Kaleidoscope Cube',), frozenset((
        'C|Kaleidoscope Cube|Accent', 'C|Kaleidoscope Cube|Domes', 'C|Kaleidoscope Cube|Monkeys',
        'C|Kaleidoscope Cube|Stone', 'C|Kaleidoscope Cube|Stone Light', 'C|Kaleidoscope Cube|Windows', 'M|glow',
    ))),
    'MH_SHAFT': (('MX_Industrial Shaft',), frozenset((
        'C|Lights|Fill',
    ))),
    'MH_SHAFTRED': (('MX_Industrial Shaft',), frozenset((
        'C|Lights|Fill',
    ))),
    'MH_TEMPLE': (('MX_Ring Wells',), frozenset((
        'C|Ring Wells|Ring',
    ))),
    'MIX_BLOCKSCORNERS': (('MX_Ring Tunnel',), frozenset((
        'S|cam_lights',
    ))),
    'MIX_HALOSTORM': (('MX_Hyperspace',), frozenset((
        'C|Lights|Far',
    ))),
    'MIX_MEMBRANEWISP': (('MX_Data Bloom', 'MX_Data Bloom Core'), frozenset((
        'C|Data Bloom Core|Glass', 'C|Data Bloom Core|Metal', 'E|Data Bloom Core|k:Roughness',
        'E|Data Bloom|in:Light Speed',
    ))),
    'MIX_NAUTILUSSTORM': (('MX_Hyperspace',), frozenset((
        'C|Lights|Far',
    ))),
    'MIX_VEILCORNERS': (('MX_Ring Tunnel',), frozenset((
        'S|cam_lights',
    ))),
    'MTR_CLOUDDAWN': (('MX_Cloud Light',), frozenset((
        'C|Cloud Light|Accent', 'C|Cloud Light|Peaks', 'C|Lights|Rim', 'M|glow', 'S|rim_light',
    ))),
    'MTR_CLOUDDAY': (('MX_Cloud Light',), frozenset((
        'C|Cloud Light|Accent', 'C|Cloud Light|Peaks', 'C|Lights|Rim', 'M|glow', 'S|rim_light',
    ))),
    'MTR_CLOUDGOLD': (('MX_Cloud Light',), frozenset((
        'C|Cloud Light|Accent', 'C|Cloud Light|Peaks', 'C|Lights|Rim', 'M|glow', 'S|rim_light',
    ))),
    'MTR_CLOUDGREY': (('MX_Cloud Light',), frozenset((
        'C|Cloud Light|Accent', 'C|Cloud Light|Peaks', 'C|Lights|Rim', 'M|glow', 'S|rim_light',
    ))),
    'MTR_CLOUDMOON': (('MX_Cloud Light',), frozenset((
        'C|Cloud Light|Accent', 'C|Cloud Light|Peaks', 'C|Lights|Rim', 'M|glow', 'S|rim_light',
    ))),
    'MTR_CLOUDMOONCRT': (('MX_Cloud Light',), frozenset((
        'C|Cloud Light|Accent', 'C|Cloud Light|Peaks', 'C|Lights|Rim', 'M|glow', 'S|rim_light',
    ))),
    'MTR_CLOUDMOONDITHER': (('MX_Cloud Light',), frozenset((
        'C|Cloud Light|Accent', 'C|Cloud Light|Peaks', 'C|Lights|Rim', 'M|glow', 'S|rim_light',
    ))),
    'MTR_CLOUDSEA': (('MX_Cloud Light',), frozenset((
        'C|Cloud Light|Accent', 'C|Cloud Light|Peaks', 'C|Lights|Rim', 'M|glow', 'S|rim_light',
    ))),
    'MTR_EMBEREYE': (('MX_Fibre Eye',), frozenset((
        'C|Lights|Rim', 'S|rim_light',
    ))),
    'MTR_FIBREEYE': (('MX_Fibre Eye',), frozenset((
        'C|Lights|Rim', 'S|rim_light',
    ))),
    'MTR_KALEIDO': (('MX_Lightning Tree',), frozenset((
        'C|Air|Haze', 'C|Lights|Rim', 'S|rim_light',
    ))),
    'MTR_LIGHTNING': (('MX_Cloud Light',), frozenset((
        'C|Cloud Light|Accent', 'C|Cloud Light|Peaks', 'C|Lights|Rim', 'M|glow', 'S|rim_light',
    ))),
    'MTR_STORMCLOUDS': (('MX_Lightning Tree',), frozenset((
        'C|Lightning Tree|Accent', 'C|Lights|Rim', 'S|rim_light',
    ))),
    'MTR_STORMCRT': (('MX_Cloud Light',), frozenset((
        'C|Cloud Light|Accent', 'C|Cloud Light|Peaks', 'C|Lights|Rim', 'M|glow', 'S|rim_light',
    ))),
    'MTR_STORMDITHER': (('MX_Cloud Light',), frozenset((
        'C|Cloud Light|Accent', 'C|Cloud Light|Peaks', 'C|Lights|Rim', 'M|glow', 'S|rim_light',
    ))),
    'MTR_STORMEYE': (('MX_Cloud Light',), frozenset((
        'C|Cloud Light|Accent', 'C|Cloud Light|Peaks', 'C|Lights|Rim', 'E|Cloud Light|in:Bolts', 'M|glow',
        'S|rim_light',
    ))),
    'MTR_STORMFLASH': (('MX_Cloud Light',), frozenset((
        'C|Cloud Light|Accent', 'C|Cloud Light|Peaks', 'C|Lights|Rim', 'M|glow', 'S|rim_light',
    ))),
    'MTR_STORMTUNNEL': (('MX_Cloud Light',), frozenset((
        'C|Cloud Light|Accent', 'C|Cloud Light|Peaks', 'C|Lights|Rim', 'M|glow', 'S|rim_light',
    ))),
    'MTR_TORNADO': (('MX_Cloud Light',), frozenset((
        'C|Cloud Light|Accent', 'C|Cloud Light|Peaks', 'C|Lights|Moon', 'C|Lights|Rim', 'M|glow', 'S|moon',
        'S|rim_light',
    ))),
    'SM_BEATCUBE': (('MX_Beat Cube',), frozenset((
        'C|Beat Cube|Peaks',
    ))),
    'SM_BEATLASERS': (('MX_Beat Lasers',), frozenset((
        'C|Beat Lasers|Axes',
    ))),
    'SM_CLOCKSPHERE': (('MX_Clock Sphere',), frozenset((
        'C|Clock Sphere|Plate',
    ))),
    'SM_EVENTHORIZON': (('MX_Accretion Disc',), frozenset((
        'C|Accretion Disc|Jets',
    ))),
    'SM_FERROSPHERE': (('MX_Ferro Sphere',), frozenset((
        'C|Ferro Sphere|Plate',
    ))),
    'SM_GLASSWING': (('MX_Glasswing',), frozenset((
        'E|Glasswing|in:Rest',
    ))),
    'SM_IRISWALL': (('MX_Iris Wall',), frozenset((
        'C|Iris Wall|Highs', 'C|Iris Wall|Lows', 'C|Iris Wall|Mids', 'C|Iris Wall|Plate', 'E|Iris Wall|in:Drop Glow',
        'M|glow',
    ))),
    'SM_KICKSUNFLOWER': (('MX_Kick Sunflower',), frozenset((
        'C|Kick Sunflower|Section 3', 'C|Kick Sunflower|Section 4', 'C|Kick Sunflower|Section 5',
        'C|Kick Sunflower|Section 6',
    ))),
    'SM_KINETICRAIN': (('MX_Kinetic Rain',), frozenset((
        'C|Air|Haze', 'C|Kinetic Rain|Ceiling',
    ))),
    'SM_KNOTTURNS': (('MX_Knot Turns',), frozenset((
        'C|Knot Turns|Axes',
    ))),
    'SM_LASERKNOTS': (('MX_Laser Knots',), frozenset((
        'C|Laser Knots|Axes',
    ))),
    'SM_MORPHOWINGS': (('MX_Morpho Wings',), frozenset((
        'C|Morpho Wings|Spots',
    ))),
    'SM_PENDULUMWAVE': (('MX_Pendulum Wave',), frozenset((
        'C|Pendulum Wave|Floor', 'C|Pendulum Wave|Frame',
    ))),
    'SM_PRESSLINE': (('MX_Press Line',), frozenset((
        'C|Press Line|Beacons', 'C|Press Line|Frame', 'C|Press Line|Steel', 'T|Press Line|MX Belt Stripes',
    ))),
    'SM_PULSESPHERE': (('MX_Pulse Sphere',), frozenset((
        'C|Pulse Sphere|Plate',
    ))),
    'SM_RIPPLETANK': (('MX_Ripple Tank',), frozenset((
        'C|Ripple Tank|Bass', 'C|Ripple Tank|Peaks',
    ))),
    'SM_STEMRANGES': (('MX_Stem Ranges',), frozenset((
        'C|Stem Ranges|Accent', 'C|Stem Ranges|Drums', 'H|Stem Ranges|Floor',
    ))),
    'SM_STEMTUNNEL': (('MX_Stem Tunnel',), frozenset((
        'C|Stem Tunnel|Accent', 'H|Stem Tunnel|Floor',
    ))),
    'SM_STEPCITY': (('MX_Step City',), frozenset((
        'C|Lights|Lamp', 'S|cam_lights',
    ))),
    'SM_STEREOWINGS': (('MX_Stereo Wings',), frozenset((
        'C|Lights|Key', 'S|rim_light',
    ))),
    'SM_WAVETUNNEL': (('MX_Wave Tunnel',), frozenset((
        'C|Wave Tunnel|Axes',
    ))),
    'WF_BLOODSORT': (('MX_Pixel Sort',), frozenset((
        'C|Air|Haze',
    ))),
    'WF_CCTV': (('MX_Door Hall',), frozenset((
        'C|Door Hall|Doorway', 'E|Door Hall|in:Light Speed', 'E|Door Hall|in:Snare Hits', 'S|key_light',
        'S|rim_light',
    ))),
    'WF_CYANIDE': (('MX_Lattice Tunnel',), frozenset((
        'S|key_light', 'S|rim_light',
    ))),
    'WF_DEADCHANNEL': (('MX_Glitch Wall',), frozenset((
        'S|key_light', 'S|rim_light',
    ))),
    'WF_DOORHALL': (('MX_Door Hall',), frozenset((
        'C|Door Hall|Doorway', 'E|Door Hall|in:Light Speed', 'E|Door Hall|in:Snare Hits', 'S|key_light',
        'S|rim_light',
    ))),
    'WF_EYEBLOOD': (('MX_Fibre Eye',), frozenset((
        'E|Fibre Eye|in:Band Glow', 'E|Fibre Eye|in:Drop Glow', 'E|Fibre Eye|in:Hit Glow',
        'E|Fibre Eye|in:Light Speed', 'E|Fibre Eye|in:Rest', 'E|Fibre Eye|in:Snare Hits', 'E|Fibre Eye|k:Roughness',
        'M|glow',
    ))),
    'WF_EYEBLOODRAW': (('MX_Fibre Eye',), frozenset((
        'E|Fibre Eye|in:Band Glow', 'E|Fibre Eye|in:Drop Glow', 'E|Fibre Eye|in:Hit Glow',
        'E|Fibre Eye|in:Light Speed', 'E|Fibre Eye|in:Rest', 'E|Fibre Eye|in:Snare Hits', 'E|Fibre Eye|k:Roughness',
        'M|glow',
    ))),
    'WF_EYEBLUE': (('MX_Fibre Eye',), frozenset((
        'C|Air|Haze', 'C|Fibre Eye|Eye White Edge', 'C|Lights|Rim', 'E|Fibre Eye|in:Band Glow',
        'E|Fibre Eye|in:Drop Glow', 'E|Fibre Eye|in:Hit Glow', 'E|Fibre Eye|in:Light Speed', 'E|Fibre Eye|in:Rest',
        'E|Fibre Eye|in:Snare Hits', 'E|Fibre Eye|k:Roughness', 'M|glow', 'S|rim_light',
    ))),
    'WF_EYEDITHER': (('MX_Fibre Eye',), frozenset((
        'E|Fibre Eye|in:Band Glow', 'E|Fibre Eye|in:Drop Glow', 'E|Fibre Eye|in:Hit Glow',
        'E|Fibre Eye|in:Light Speed', 'E|Fibre Eye|in:Rest', 'E|Fibre Eye|in:Snare Hits', 'E|Fibre Eye|k:Roughness',
        'M|glow',
    ))),
    'WF_EYEPAIR': (('MX_Fibre Eye',), frozenset((
        'E|Fibre Eye|in:Band Glow', 'E|Fibre Eye|in:Drop Glow', 'E|Fibre Eye|in:Hit Glow',
        'E|Fibre Eye|in:Light Speed', 'E|Fibre Eye|in:Rest', 'E|Fibre Eye|in:Snare Hits', 'E|Fibre Eye|k:Roughness',
        'M|glow',
    ))),
    'WF_EYEREAL': (('MX_Fibre Eye',), frozenset((
        'C|Fibre Eye|Eye White Edge', 'C|Lights|Rim', 'E|Fibre Eye|in:Band Glow', 'E|Fibre Eye|in:Drop Glow',
        'E|Fibre Eye|in:Hit Glow', 'E|Fibre Eye|in:Light Speed', 'E|Fibre Eye|in:Rest', 'E|Fibre Eye|in:Snare Hits',
        'E|Fibre Eye|k:Roughness', 'M|glow',
    ))),
    'WF_FOUNDTAPE': (('MX_Door Hall',), frozenset((
        'C|Door Hall|Doorway', 'C|Door Hall|Paper', 'E|Door Hall|in:Drop Glow', 'E|Door Hall|in:Fade (m)',
        'E|Door Hall|in:Light Speed', 'E|Door Hall|in:Snare Hits', 'M|glow', 'S|key_light', 'S|rim_light',
    ))),
    'WF_FOURDOORS': (('MX_Door Hall',), frozenset((
        'C|Door Hall|Doorway', 'E|Door Hall|in:Light Speed', 'E|Door Hall|in:Snare Hits', 'S|key_light',
        'S|rim_light',
    ))),
    'WF_GLYPHCANYON': (('MX_Glyph Street',), frozenset((
        'E|Glyph Street|k:Roughness', 'S|rim_light',
    ))),
    'WF_GLYPHSTREET': (('MX_Glyph Street',), frozenset((
        'E|Glyph Street|k:Roughness', 'S|key_light', 'S|rim_light',
    ))),
    'WF_KALEIDO': (('MX_Isoline Tunnel',), frozenset((
        'S|key_light', 'S|rim_light',
    ))),
    'WF_MIXHEX': (('MX_Hex Tunnel',), frozenset((
        'S|key_light', 'S|rim_light',
    ))),
    'WF_MIXLATTICE': (('MX_Lattice Tunnel',), frozenset((
        'S|key_light', 'S|rim_light',
    ))),
    'WF_MIXRINGS': (('MX_Ring Tunnel',), frozenset((
        'C|Lights|Far', 'C|Ring Tunnel|Red', 'S|key_light', 'S|rim_light',
    ))),
    'WF_REDCUT': (('MX_Bone Tunnel',), frozenset((
        'C|Bone Tunnel Sleeve|Bone', 'C|Bone Tunnel|Accent', 'C|Bone Tunnel|Green', 'C|Bone Tunnel|Peaks',
        'C|Bone Tunnel|Red', 'S|key_light', 'S|rim_light',
    ))),
    'WF_SCOPEWALL': (('MX_TV Wall',), frozenset((
        'C|Lights|Rim', 'C|TV Wall|No Signal', 'S|rim_light',
    ))),
    'WF_STEELSTORM': (('MX_Hyperspace',), frozenset((
        'S|key_light', 'S|rim_light',
    ))),
    'WF_TAPECORNERS': (('MX_Door Hall',), frozenset((
        'C|Door Hall|Doorway', 'E|Door Hall|in:Light Speed', 'E|Door Hall|in:Snare Hits', 'S|key_light',
        'S|rim_light',
    ))),
    'WF_TVWALL': (('MX_TV Wall',), frozenset((
        'C|Lights|Rim', 'C|TV Wall|Meter Peaks', 'C|TV Wall|No Signal', 'S|rim_light',
    ))),
    'WF_VISUALMIX': (('MX_Greeble Tube',), frozenset((
        'C|Greeble Tube|Accent', 'C|Greeble Tube|Peaks', 'E|Greeble Tube|in:Drop Glow', 'E|Greeble Tube|in:Hit Glow',
        'E|Greeble Tube|in:Rest', 'M|glow', 'S|key_light', 'S|rim_light',
    ))),
    'XV_BLOODMOON': (('MX_Blood Moon',), frozenset((
        'C|Lights|Fill', 'S|fill_light',
    ))),
    'XV_DUNGEON': (('MX_Dungeon',), frozenset((
        'C|Lights|Fill', 'S|fill_light',
    ))),
    'XV_DUNGEONTEAL': (('MX_Dungeon',), frozenset((
        'C|Lights|Fill', 'S|fill_light',
    ))),
    'XV_GRAVES': (('MX_Aurora',), frozenset((
        'S|fill',
    ))),
    'XV_SKYLINE': (('MX_Blood Moon',), frozenset((
        'C|Lights|Fill', 'C|Lights|Moon', 'S|fill_light',
    ))),
}
