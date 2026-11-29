"""v43 Looks: Fusion Blends (round 15, on the Fusion Mixes: "not my favorite batch as it really is just 2 of the
different ones layered on top of each other. instead can u try to blend the techniques learned from the 2 rather than
just doing the 2 over the top of each other?"). Each is one scene, made the way the Fusions themselves were made - a
favourite's motion with a new look: one of the presets rated highest over the rounds, its structure, flight and
music as they were, drawn the way one of the Fusions draws its world (the surfaces of surfaces_v43.py, and the
geometry options they need). Nothing of the Fusions' file is used: the techniques are Mixxer's own now.

  LEADED_CORNERS  Ring Corners x Leadlight: the solid tunnel round its four corners as a leaded stained-glass window
                  - a rosette in every pane, held in lead - lit from behind by the music racing down it
  DAMASK_CORNERS  Ring Corners x Jacquard: the tunnel woven as damask - each ring a pass of the weft, its spectrum the
                  punched card, the figure where the bands are loud - round its corners
  CLOISONNE_HUD   HUD Tunnel Open x Cloisonne: the HUD walls with their round holes worked in cloisonne - gold wires
                  on the grid lines and finer ones in the cells, enamel between them glowing with the bands
  MAKIE_CANYON    Isoline Canyon x Lacquer: the canyon flown fast and low in black lacquer, its contour lines laid in
                  gold dust (maki-e), thick along each line and thinning between, flakes flashing on the hits
  FILM_WISP       Data Wisp x Membrane: the wisps' hair-fine fibres as soap film, each one's colour the light its
                  film reflects, its film as thick as its band is loud
  PAPER_CANYON    Isoline Canyon x Papercut: the canyon as a stack of coloured paper sheets cut along its contours,
                  each throwing a soft shadow on the next, the cut edges glowing with the music
  HOPF_CORONA     Corona Burst x Halo: the corona's hair-fine wisps thrown along the Hopf fibres - linked circles on
                  nested tori, each torus a band - every kick whirling them round, the fibration slowly turning
  GUILLOCHE_CORE  Core Ring x Guilloche: the CPU mandala laid on an engine-turned enamelled dial, the kick's ripple
                  running out through the wires and the enamel together
  AZULEJO_CORNERS Ring Corners x Azulejo: three walls of pattern tiles, the hits burning the inner tiles away as
                  they race down, the walls behind showing through (Pixel Burn's burn); v44 (round 16): straight, and
                  only the painting left of each wall, so they show through one another (Azulejo Tunnel)
  NAUTILUS_RINGS  Nautilus x Ring Tunnel: the ring tunnel coiled into a logarithmic spiral, every turn half the size,
                  flown down for ever toward a light it never reaches
"""

from . import groups_v43, surfaces_v43  # noqa: F401  (the v43 groups and surfaces)
from .layers import CAM_BAND, CAM_FRONT, ICONS, LOOK_GROUPS, STYLES, _cam, add_layer, look
from .looks_v29c import _pair
from .looks_v33 import TUNNEL_Z, _colours, _knobs, _rings, _sleeve

NEW = []        # the v43 Looks, in panel order
SECTION = 'Fusion Blends'


def _mark(key, icon):
    for title, keys in LOOK_GROUPS:
        if title == SECTION:
            if key not in keys:
                keys.append(key)
            break
    else:
        LOOK_GROUPS.append((SECTION, [key]))
    if key not in NEW:
        NEW.append(key)
    ICONS[key] = icon


# ------------------------------------------------------------------------------------ Ring Corners x Leadlight
@look('LEADED_CORNERS', 'Leaded Corners', 'Ring Corners drawn the way Leadlight draws (round 15: "blend the '
      'techniques"): the solid tunnel whipping round a sharp 90-degree corner on the first beat of every bar, its '
      'wall a leaded stained-glass window - a rosette in every pane, a pale medallion, twelve petals in two glasses '
      'by turns and a border of deep glass, held in round lead cames, the old glass streaked and painted darker by '
      'the leads - lit from behind by the music: each pane the band of its place at the moment its ring shows, every '
      'kick and snare a blaze of light racing away down the glass', 'MOD_LATTICE')
def _leaded_corners(stems):
    lay = _rings('Leaded Corners', {'Show Rings': 0.0, 'Sleeve Cells': 12, 'Rest': 0.7, 'Band Glow': 1.0,
                                    'Hit Glow': 1.6, 'Fade (m)': 26.0, 'Curve': 2.0})
    _sleeve(lay, 'LEADLIGHT', 'STEEL', glow=2.2, cols={'MX_Accent': '#2a7bff', 'MX_Hot': '#fff3d6',
                                                        'MX_Red': '#d0123a', 'MX_Pale': '#ffd98a',
                                                        'MX_Deep': '#123aa8'},
            knobs={'MX_Back_Light': 0.12, 'MX_Band_Light': 1.5, 'MX_Hit_Light': 1.6})
    _cam(mode=3, radius=10.0, target_z=TUNNEL_Z, lens=10.0)


# ------------------------------------------------------------------------------------ Ring Corners x Jacquard
@look('DAMASK_CORNERS', 'Damask Corners', 'Ring Corners drawn the way Jacquard draws: the solid tunnel round its four '
      'corners woven as a damask - each ring a pass of the weft and its spectrum the punched card, so where a band is '
      'loud the warp floats along the tunnel (the figure, in pale gold) and where it is quiet the weft runs round it '
      '(the ground, deep violet): the song woven into the cloth as it recedes, a gold weft every so many passes, '
      'every kick and snare a sheen racing away along the threads', 'MOD_SMOOTH')
def _damask_corners(stems):
    lay = _rings('Damask Corners', {'Show Rings': 0.0, 'Sleeve Cells': 10, 'Rest': 0.8, 'Band Glow': 1.0,
                                    'Hit Glow': 1.4, 'Fade (m)': 26.0, 'Curve': 1.6,
                                    'Speed (rings per beat)': 24.0})
    _sleeve(lay, 'DAMASK', 'STEEL', glow=0.9, cols={'MX_Accent': '#f2d9a0', 'MX_Hot': '#fff8ea',
                                                     'MX_Weft': '#4a1a80', 'MX_Gold': '#ffb02e'},
            knobs={'MX_Figure': 0.62, 'MX_Back_Light': 0.35})
    _cam(mode=3, radius=10.0, target_z=TUNNEL_Z, lens=10.0)


# ------------------------------------------------------------------------------------ Ring Corners x Azulejo
@look('AZULEJO_CORNERS', 'Azulejo Tunnel', 'Ring Corners drawn the way Azulejo draws (v44, round 16: "no turns '
      'make grey texture transparent"): a straight tunnel lined with three walls of tin-glazed pattern tiles one '
      'inside another - flowers and quatrefoils on the inmost, overlapping circles on the next, eight-pointed stars on '
      'the outmost - only the cobalt painting left of each, its white glaze and grout gone clear, so you look through '
      'the patterns of one wall to the next and the next; every kick and snare a burn racing away down the tunnel '
      'that takes the inner tiles away as it goes and heats the tiles it passes white, the tiles growing back after '
      'it, the painting glowing with its band, a few loose ones rattling on the kick', 'MESH_GRID')
def _azulejo_corners(stems):
    lay = _rings('Azulejo Tunnel', {'Show Rings': 0.0, 'Sleeve Layers': 3, 'Layer Gap': 0.3, 'Sleeve Cells': 24,
                                    'Hit Burn': 1.3, 'Burn Layers': 2, 'Loose Tiles': 0.02, 'Kick Rattle': 0.4,
                                    'Rest': 0.6, 'Band Glow': 1.0, 'Hit Glow': 1.6, 'Fade (m)': 26.0, 'Curve': 2.0,
                                    'Speed (rings per beat)': 24.0, 'Corners': 0.0, 'Corner Every (beats)': 0.0})
    _sleeve(lay, 'AZULEJO', 'STEEL', glow=1.5, cols={'MX_Accent': '#4a7dff', 'MX_Hot': '#fff2dc'},
            knobs={'MX_Ground': 0.0})
    _cam(mode=3, radius=10.0, target_z=TUNNEL_Z, lens=10.0)


# ------------------------------------------------------------------------------------ Ring Tunnel x Nautilus
@look('NAUTILUS_RINGS', 'Nautilus Rings', 'Nautilus\'s endless descent drawn the way the Ring Tunnel draws: the tunnel '
      'of hairline rings of light coiled into a logarithmic spiral like a nautilus shell - every turn the same '
      'tunnel at half the size, winding in toward a light it never reaches - flown down for ever, each ring a moment '
      'of the song with its spectrum round it, every kick and snare a bright ring born at the front racing away round '
      'the coil', 'FORCE_VORTEX')
def _nautilus_rings(stems):
    lay = _rings('Nautilus Rings', {'Rings': 720, 'Spacing': 0.18, 'Points': 64, 'Radius': 1.6, 'Corners': 0.0,
                                    'Corner Every (beats)': 0.0, 'Sleeve': 0.0, 'Spiral': 1.0, 'Spiral Turn': 26.0,
                                    'Spiral Shrink': 0.5, 'Speed (rings per beat)': 8.0, 'Fade (m)': 90.0,
                                    'Thickness': 0.01, 'Sparkle': 0.12, 'Near End': -1.0}, above=0.0)
    _colours(lay, MX_Accent='#1d6bff', MX_Hot='#f2f8ff', MX_Red='#ff2a7a', MX_Green='#20ffd0')
    _cam(mode=3, radius=10.0, target_z=TUNNEL_Z, lens=12.0)


# ------------------------------------------------------------------------------------ HUD Tunnel Open x Cloisonne
HUD = {'Walls': 6, 'Spacing': 10.0, 'Width': 96.0, 'Height': 54.0, 'Columns': 64, 'Rows': 36, 'Open Middle': 16.0,
       'Near End': -1.5, 'Near Fade': 2.5, 'Roll (turns per bar)': 0.03125, 'Light Speed': 60.0, 'Light From': 40.0,
       'Hit Glow': 1.6, 'Snare Hits': 0.7, 'Rest': 0.25, 'Band Glow': 1.0, 'Curve': 2.0, 'Drop Glow': 0.8,
       'Rings': 0.05, 'Panels': 0.03, 'Blink (per beat)': 0.25, 'Ring Turn': 0.25, 'Fade (m)': 12.0,
       'Speed (walls per beat)': 0.25, 'Ease': 1.0}


@look('CLOISONNE_HUD', 'Cloisonne HUD', 'HUD Tunnel Open drawn the way Cloisonne draws: flown through wall after wall '
      'with a round hole in the middle of each, every wall worked in cloisonne - gold wires along the grid lines, finer '
      'ones bent into rings, squares and quarters in the cells (the HUD\'s quartered rings among them), enamel in five '
      'colours fired between them and polished flush - each cell glowing with its band (lows in the middle, highs at '
      'the edges), every kick and snare lighting the enamel of the wall at the front and racing away down the walls',
      'MESH_GRID')
def _cloisonne_hud(stems):
    lay = add_layer('HUD_TUNNEL', 'Cloisonne HUD', surface='CLOISONNE', palette='GOLD', glow=2.0,
                    loc=(0.0, 0.0, TUNNEL_Z), inputs=dict(HUD, **{'Columns': 32, 'Rows': 18, 'Rings': 0.14,
                                                                  'Panels': 0.08, 'Rest': 0.3, 'Fade (m)': 16.0}))
    _colours(lay, MX_Accent='#1fa7a0', MX_Hot='#fff2d2', MX_Gold='#ffbf47')
    _cam(mode=3, radius=10.0, target_z=TUNNEL_Z, lens=14.0)


# ------------------------------------------------------------------------------------ Isoline Canyon x Lacquer
CANYON = {'Width': 56.0, 'Length': 130.0, 'Columns': 200, 'Rows': 330, 'Near End': -16.0, 'Relief': 8.0,
          'Hill Scale': 0.05, 'Valley': 4.5, 'Song Height': 7.0, 'Floor': 0.0, 'Speed (m/s)': 11.0, 'Front': -3.0,
          'Hit Glow': 0.9, 'Snare Hits': 0.7, 'Now Glow': 3.0, 'Beat Pulse': 1.0, 'Kick Lift': 0.8, 'Rest': 0.45,
          'Band Glow': 0.8, 'Curve': 1.6, 'Drop Glow': 0.8, 'Fade (m)': 45.0}


def _canyon_cam():
    # (Isoline Canyon's: low in the canyon, looking a little down it)
    _cam(mode=1, radius=10.0, height=2.2, target_z=-0.4, lens=20.0, drift=0.25, shake=0.0, punch=0.0, drop_zoom=0.0)


@look('MAKIE_CANYON', 'Maki-e Canyon', 'Isoline Canyon drawn the way Lacquer draws: flown fast and low down the deep '
      'canyon, its steep walls rising with the lows and the floor rippling with the highs, all of it black lacquer '
      'with its contour lines laid in gold dust - thick along every line and thinning between them as maki-e is - '
      'coarse flakes in the dust flashing each at its own moment and all at once on the hit, red lacquer on the '
      'heights, the gold glowing with the music as the canyon jumps on the kick', 'IPO_EASE_IN_OUT')
def _makie_canyon(stems):
    lay = add_layer('HOLO_TERRAIN', 'Maki-e Canyon', surface='MAKIE', palette='GOLD', glow=1.4, loc=(0.0, 0.0, -1.8),
                    inputs=CANYON)
    _colours(lay, MX_Accent='#ffc35a', MX_Hot='#fff4d6')
    _canyon_cam()


# ------------------------------------------------------------------------------------ Isoline Canyon x Papercut
@look('PAPER_CANYON', 'Paper Canyon', 'Isoline Canyon drawn the way Papercut draws: flown fast and low down the deep '
      'canyon, the land laid out as a stack of sheets of coloured paper - one at every contour, each cut along it, '
      'deep plum at the bottom to apricot at the top - every sheet throwing a soft shadow on the one below, its cut '
      'edge the paper\'s pale core; the walls rising with the lows and the floor rippling with the highs re-cut the '
      'sheets as they come, the cut edges glowing with the music and the whole canyon jumping on the kick',
      'IMAGE_RGB')
def _paper_canyon(stems):
    lay = add_layer('HOLO_TERRAIN', 'Paper Canyon', surface='PAPERCUT', palette='EMBER', glow=1.0,
                    loc=(0.0, 0.0, -1.8), inputs=CANYON)
    _colours(lay, MX_Accent='#f7a25e', MX_Hot='#fff3e4')
    _knobs(lay, MX_Step=1.0, MX_Sheets=8.0, MX_Shadow_Dark=0.62, MX_Ambient=0.3)
    _canyon_cam()


# ------------------------------------------------------------------------------------ Corona Burst x Halo
STYLES['HOPF_CORONA'] = ('MX HopfCorona', 'Hopf Corona', 'Hair-fine wisps thrown along the Hopf fibres - linked '
                         'circles on nested tori - each torus a band, the kick throwing them round')


@look('HOPF_CORONA', 'Hopf Corona', 'Corona Burst drawn on Halo\'s world: its hair-fine wisps, each carrying the band '
      'and the hit of the moment it left, thrown hard on every kick - not out of a ring but round the Hopf fibration, '
      'the circles that fill the 3-sphere, every two linked once: seen in space they lie on nested tori as Halo\'s '
      'shells do, each torus one band (the inmost the lows), so every kick sends shells of wisps whirling round the '
      'tori, the loud bands fastest, the whole fibration turning slowly through the fourth direction', 'LIGHT_SUN')
def _hopf_corona(stems):
    add_layer('HOPF_CORONA', 'Hopf Corona', surface='SHELLS', palette='GOLD', glow=1.6, loc=(0.0, 0.3, 0.4),
              inputs={'Wisps': 16000, 'Life (s)': 0.9, 'Life Random': 0.4, 'Tori': 8, 'Inner': 0.18, 'Outer': 0.95,
                      'Size': 1.25, 'Speed': 0.5, 'Band Speed': 2.5, 'Kick Push': 1.0, 'Drag': 2.2, 'Spawn': 0.2,
                      'Trail (s)': 0.08, 'Turn (turns per bar)': 0.02, 'Thickness': 0.0035})
    _cam(mode=1, radius=10.0, height=2.0, target_z=0.4, lens=30.0)


# ------------------------------------------------------------------------------------ Core Ring x Guilloche
STYLES['GUILLOCHE_DIAL'] = ('MX GuillocheDial', 'Guilloche Dial', 'A disc under a circuit carrying its light: the '
                            'ripple of every hit, each ring its band - for the Guilloche surface')


@look('GUILLOCHE_CORE', 'Guilloche Core', 'Core Ring drawn the way Guilloche draws: his CPU mandala of glass wires '
      'and traces laid on an engine-turned dial - rings cut by a rose engine, each a circle with twelve waves in it, '
      'two passes weaving into a lattice, under translucent enamel deeper in the grooves - the camera orbiting it, a '
      'turn every 8 bars; every kick flashes the core and its ripple runs out through the wires and the enamel '
      'together, each ring glowing with its band (lows inside), bands of shine turning across the dial',
      'PROP_CON')
def _guilloche_core(stems):
    lay = add_layer('CORE_RING', 'Guilloche Core', surface='CIRCUIT', palette='GOLD', glow=3.0, loc=(0.0, 0.0, 0.0),
                    inputs={'Layout': 'Ring', 'Board': False, 'Symmetry': 8, 'Ring Wires': 48, 'Ring Reach': 9.0,
                            'Step': 0.07, 'Jog': 1.1, 'Jog Cells': 0.75, 'Travel (beats)': 1.5, 'Burst': 2.0,
                            'Fade': 0.6, 'Kick': 1.6, 'Band Glow': 0.45, 'Curve': 4.0, 'Traffic': 0.3,
                            'Traffic Speed': 2.0, 'Snare': 0.9, 'Hats': 0.7, 'Flow': 0.12, 'Flow Speed': 0.25,
                            'Drop Glow': 0.8, 'Bass Swell': 0.4, 'Core Flash': 1.0, 'Thickness': 0.026,
                            'Tube Sides': 6})
    _colours(lay, MX_Accent='#ffc24a', MX_Hot='#fff4dc', MX_Board='#0a0b0d', MX_Pads='#3a3326', MX_Glass='#a89a7a')
    _knobs(lay, MX_Base_Glow=0.35, MX_Gamma=1.2, MX_Age_Fade=0.0, MX_Roughness=0.06)
    dial = add_layer('GUILLOCHE_DIAL', 'Guilloche Core Dial', surface='GUILLOCHE', palette='GOLD', glow=1.2,
                     loc=(0.0, 0.0, 0.0), inputs={'Inner': 1.25, 'Outer': 9.8, 'Travel (beats)': 1.5, 'Burst': 2.0,
                                                  'Fade': 0.6, 'Kick': 1.6, 'Band Glow': 0.45, 'Curve': 4.0})
    _colours(dial, MX_Accent='#5b2fd6', MX_Hot='#ffe0a0', MX_Enamel_Out='#1f3fa8', MX_Metal='#8a7c5e')
    _cam(mode=0, orbit_range=360.0, bars_per_orbit=8.0, orbit_dir=1.0, orbit_offset=0.0, orbit_kick=3.0,
         radius=10.0, height=34.0, target_z=0.0, lens=50.0, drift=0.35, shake=0.0, punch=0.0, drop_zoom=0.0)


# ------------------------------------------------------------------------------------ Data Wisp x Membrane
WISP = {'Size': 1.0, 'Tube Radius': 0.017, 'Smooth': 2, 'Root Taper': 1.8, 'Tube Sides': 5,
        'Light Speed': 6.0, 'Pulse Glow': 3.0, 'Snare Pulses': 0.7, 'Traffic': 0.8, 'Packets (per beat)': 4.0,
        'Packet Length': 0.3, 'Calm': 0.15, 'Drop Glow': 0.8, 'Curve': 1.5, 'Turn (turns per bar)': 0.0,
        'Beat Lurch': 0.0, 'Drop Open': 0.1, 'Kick Push': 0.16, 'Core Size': 0.3, 'Kick Swell': 0.3, 'Kick Blaze': 2.5,
        'Core Glow': 6.0, 'Churn': 0.2, 'Bass Churn': 0.8, 'Fibre Width': 0.55, 'Fibres': 0.9, 'Sway': 0.16, 'Sway Speed': 0.18,
        'Smooth Push': 1.0, 'Push Travel': 1.0, 'Wave Speed': 4.0, 'Hit Whip': 0.14, 'Light Motion': 0.0,
        'Dashes': 5.0, 'Drift (turns a minute)': 0.5, 'Tumble': 10.0}


@look('FILM_WISP', 'Film Wisp', 'Data Wisp drawn the way Membrane draws: the bloom of hair-fine fibres drifting in its '
      'current, every fibre a strand of soap film - its colour the light the film reflects by thin-film interference, '
      'the film as thick as its band is loud, so the colours run through their orders with the music, thinning to '
      'the tips and brightest seen edge-on - every hit a wave out along the strands that throws them outward', 'STROKE')
def _film_wisp(stems):
    for o in _pair('DATA_BLOOM', 'Film Wisp', 'SOAPFILM', 'STEEL', (0.0, 0.0, 0.6), WISP, 'Tangle',
                   {'MX_Accent': '#7fd0ff', 'MX_Hot': '#f2fbff'}):
        _knobs(o, MX_Glow=0.7)
    _cam(mode=1, radius=6.5, height=2.6, target_z=0.6, lens=28.0)


# (each Look: its icon, and the camera band and front of the Look it is made from)
PANEL = (('LEADED_CORNERS', 'MOD_LATTICE', (-10, 10), 20), ('DAMASK_CORNERS', 'MOD_SMOOTH', (-10, 10), 20),
         ('CLOISONNE_HUD', 'MESH_GRID', (-10, 10), 20), ('MAKIE_CANYON', 'IPO_EASE_IN_OUT', (0, 25), 30),
         ('FILM_WISP', 'STROKE', (5, 50), None), ('PAPER_CANYON', 'IMAGE_RGB', (0, 25), 30),
         ('HOPF_CORONA', 'LIGHT_SUN', (-10, 40), 60), ('GUILLOCHE_CORE', 'PROP_CON', (70, 90), None),
         ('AZULEJO_CORNERS', 'MESH_GRID', (-10, 10), 20), ('NAUTILUS_RINGS', 'FORCE_VORTEX', (-10, 10), 20))
for _k, _icon, _band, _front in PANEL:
    _mark(_k, _icon)
    CAM_BAND[_k] = _band
    if _front is not None:
        CAM_FRONT[_k] = _front
