"""v33 wave 2 Looks (the night's second batch): more of wo1fs' places, and more of Iago Mota, Bad Normals and MTR
Animation, each with the music bound to the effect itself.

  ENERGY_BLASTER  Iago Mota's energy blaster: every kick fires a white-hot bolt down a beam that cools as it flies,
                  wisps tearing off it into curls, shockwaves ringing out round the muzzle
  GLYPH_STREET    wo1fs' glyph street: flown down between two walls of crawling glyph columns, each column a band lit
                  from the street up as high as it is loud, every hit a wave racing away down the walls
  TV_WALL         wo1fs' wall of sets: tube TVs on shelves, each its band - a set's picture collapsing to a line and
                  a dot as its band dies - static bursting on the kick, scopes tracing the waveform
  PIXEL_SORT      Bad Normals' pixel sort: streaks melting off a dark stone as long as their bands are loud, the hits
                  dripping down them
  FIBRE_EYE       MTR Animation's fibre eye: an iris of glowing fibres, each its band, the pupil opening on the kick,
                  rings of light running out through it, the eye looking round on the beat
"""

from . import groups_v33b, surfaces_v33b  # noqa: F401  (the groups and surfaces)
from .layers import CAM_BAND, CAM_FRONT, ICONS, STYLES, _cam, add_layer, look
from .looks_v33 import NEW, _colours, _knobs, _section  # noqa: F401

STYLES.update({
    'ENERGY_BLASTER': ('MX Blaster', 'Energy Blaster', 'A beam from a glowing muzzle: every kick fires a white-hot '
                       'bolt down it that cools as it flies, wisps tearing off it, shockwaves round the muzzle'),
    'GLYPH_STREET': ('MX GlyphStreet', 'Glyph Street', "wo1fs' street between two walls of crawling glyph columns, "
                     'each a band lit from the street up as high as it is loud'),
    'TV_WALL': ('MX TVWall', 'TV Wall', "wo1fs' wall of tube sets, each its band: its picture collapsing to a line "
                'and a dot as the band dies, static on the kick, scopes tracing the waveform'),
    'PIXEL_SORT': ('MX PixelSort', 'Pixel Sort', 'Streaks melting off a dark stone as if its pixels were sorted, each '
                   'as long as its band is loud, the hits dripping down them'),
    'FIBRE_EYE': ('MX FibreEye', 'Fibre Eye', 'An iris of glowing fibres, each its band, the pupil opening on the '
                  'kick, rings of light running out through it'),
})


# ------------------------------------------------------------------------------------ Iago Mota
@look('ENERGY_BLASTER', 'Energy Blaster', 'Iago Mota\'s energy blaster ("Some More Simulations"): a beam from a '
      'glowing muzzle, its light a delay line - every kick fires a white-hot bolt down it that cools to the accent '
      'and burns out as it flies (the point d metres out shows the song of d / 22 seconds ago); wisps tearing off the '
      'bolts into curls the further they fly, each its band; shockwave rings racing out round the muzzle on every '
      'hit; the muzzle swelling on the kick (Iago Mota)', 'LIGHT_SPOT')
def _energy_blaster(stems):
    lay = add_layer('ENERGY_BLASTER', 'Energy Blaster', surface='FILAMENT', palette='EMBER', glow=1.8,
                    loc=(2.2, 0.0, 0.4), rot=(0.0, 0.0, 0.72),
                    inputs={'Length': 11.0, 'Points': 260, 'Bolt Width': 0.07, 'Core': 0.006, 'Muzzle': 0.16,
                            'Wisps': 48, 'Tear': 1.2, 'Tear Time (s)': 0.35, 'Curl Scale': 1.7, 'Curl Speed': 0.5,
                            'Wisp Glow': 0.7, 'Wisp Width': 0.004, 'Rings': 7, 'Ring Size': 1.3, 'Ring Speed': 5.0,
                            'Ring Push': 0.5, 'Ring Width': 0.012, 'Light Speed': 22.0, 'Hit Glow': 4.0,
                            'Snare Hits': 0.6, 'Rest': 0.15, 'Cooling (s)': 0.5, 'Band Glow': 0.6, 'Curve': 2.0,
                            'Drop Glow': 0.8})
    _colours(lay, MX_Accent='#ff8a1a', MX_Hot='#fff2c8', MX_Fade='#5a0c06', MX_Speck='#ffd23a')
    _cam(mode=1, radius=9.0, height=1.1, target_z=0.4, lens=30.0)


_section('Iago Mota', 'ENERGY_BLASTER')
ICONS.update({'ENERGY_BLASTER': 'LIGHT_SPOT'})
CAM_BAND.update({'ENERGY_BLASTER': (-15, 35)})


# ------------------------------------------------------------------------------------ wo1fs
@look('GLYPH_STREET', 'Glyph Street', 'wo1fs\' glyph street (their places S8 and S16): flown down a street between '
      'two walls of glyph columns crawling down, a share of the glyphs changing on every beat - each column a band '
      '(the bands sweeping up and down along the walls), its glyphs lit from the street up as high as its band is '
      'loud, the top one white-hot; a delay line down the street, so every hit is a wave of light racing away down '
      'both walls; columns standing out of the walls their own way, fins jutting out, dark wet pavers (wo1fs)',
      'OUTLINER_OB_FONT')
def _glyph_street(stems):
    lay = add_layer('GLYPH_STREET', 'Glyph Street', surface='GLYPHS', palette='STEEL', glow=1.0,
                    loc=(0.0, 0.0, 0.4 - 2.4),
                    inputs={'Width': 9.0, 'Height': 16.0, 'Length': 96.0, 'Near End': -4.0, 'Column Width': 1.1,
                            'Height Jitter': 0.45, 'Depth Jitter': 0.7, 'Fins': 0.05, 'Fin Depth': 2.4, 'Bridges': 0,
                            'Glyph Size': 0.55, 'Size Jitter': 0.5, 'Crawl': 1.2, 'Beat Shuffle': 0.12,
                            'Light Speed': 45.0, 'Light From': 2.0, 'Hit Glow': 2.0, 'Snare Hits': 0.6, 'Rest': 0.06,
                            'Band Glow': 1.4, 'Curve': 2.2, 'Floor Lit': 0.08, 'Drop Glow': 0.8, 'Fade (m)': 70.0,
                            'Speed (m per beat)': 2.5, 'Ease': 1.0})
    _colours(lay, MX_Accent='#7fd0dc', MX_Hot='#ffffff')
    _cam(mode=3, radius=10.0, target_z=0.4, lens=18.0)


@look('TV_WALL', 'TV Wall', 'wo1fs\' wall of sets (their place S2): tube TVs stacked on metal shelves against '
      'concrete, each glowing its own way - static, colour bars, no-signal blue, green phosphor, a scope tracing the '
      'waveform - and each its band (lows at the bottom left): a set\'s power is its band\'s level, so as the band '
      'dies its picture collapses to a line, then a dot, and opens again as it comes back; a new few sets bursting '
      'into static on every kick, some rolling on the snare, the drop lighting them all (wo1fs)', 'WINDOW')
def _tv_wall(stems):
    lay = add_layer('TV_WALL', 'TV Wall', surface='TVSET', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.4),
                    inputs={'Columns': 5, 'Rows': 4, 'Set Width': 1.15, 'Set Height': 0.9, 'Set Depth': 0.85,
                            'Gap': 0.22, 'Size Jitter': 0.18, 'Turn Jitter': 7.0, 'Push Jitter': 0.12, 'Static': 0.3,
                            'Bars': 0.12, 'Blue': 0.12, 'Scope': 0.25, 'Dead': 0.06, 'Lines': 64.0, 'Bulge': 0.04,
                            'Collapse': 0.32, 'Off': 0.07, 'Kick Power': 0.25, 'Hit Glow': 1.4, 'Burst': 0.3,
                            'Roll': 0.6, 'Rest': 0.25, 'Band Glow': 1.8, 'Curve': 1.4, 'Drop Glow': 0.8})
    _colours(lay, MX_Accent='#cfe8ec', MX_Hot='#ffffff')
    _cam(mode=1, radius=8.5, height=0.7, target_z=0.4, lens=30.0)


for _k in ('GLYPH_STREET', 'TV_WALL'):
    _section('wo1fs', _k)
ICONS.update({'GLYPH_STREET': 'OUTLINER_OB_FONT', 'TV_WALL': 'WINDOW'})
CAM_BAND.update({'GLYPH_STREET': (-8, 12), 'TV_WALL': (-10, 25)})
CAM_FRONT.update({'GLYPH_STREET': 20, 'TV_WALL': 50})


# ------------------------------------------------------------------------------------ Bad Normals, MTR Animation
@look('PIXEL_SORT', 'Pixel Sort', 'Bad Normals\' pixel sort (Feb 2026): streaks of colour hanging off a dark turning '
      'stone as if its pixels were sorted down the frame - each the colour of the height it hangs from, in bands '
      'like sorted pixels, as long as its band is loud (lows on the left), the lengths in pixel steps; every kick a '
      'melt down all of them, the light of the hits dripping down the streaks, their tips glowing (Bad Normals)',
      'SORTALPHA')
def _pixel_sort(stems):
    lay = add_layer('PIXEL_SORT', 'Pixel Sort', surface='SORT', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 1.5),
                    inputs={'Size': 1.3, 'Craggy': 0.32, 'Detail': 4, 'Turn (turns per bar)': 0.015,
                            'Density': 24.0, 'Direction': (0.0, 0.0, -1.0), 'Length': 0.15, 'Random Length': 0.9,
                            'Band Length': 1.3, 'Kick Melt': 0.45, 'Width': 0.014, 'Width Jitter': 0.6, 'Step': 0.035,
                            'Segments': 8, 'Back Cull': 0.25, 'Light Speed': 3.0, 'Hit Glow': 2.0, 'Snare Hits': 0.6, 'Rest': 0.25,
                            'Tip Glow': 0.6, 'Tip Power': 2.0, 'Band Glow': 1.0, 'Curve': 1.6, 'Drop Glow': 0.8})
    _colours(lay, MX_Accent='#ff3d6e', MX_Hot='#ffe2a8', MX_Cool='#2a3bff')
    _cam(mode=1, radius=8.5, height=0.5, target_z=0.3, lens=35.0)


@look('FIBRE_EYE', 'Fibre Eye', 'MTR Animation\'s fibre eye (the opening of "Geometry Nodes Are Getting INSANE"): an '
      'eyeball whose iris is hundreds of glowing fibres from the pupil out to the rim, wandering and spiralling, each '
      'its band round the iris (mirrored, lows at the bottom); the pupil opening on every kick and with the bass; '
      'every hit a ring of light running out through the fibres from the pupil; the eye looking round in jumps on '
      'the beat; its wet white veined (MTR Animation)', 'HIDE_OFF')
def _fibre_eye(stems):
    lay = add_layer('FIBRE_EYE', 'Fibre Eye', surface='EYE', palette='STEEL', glow=1.0, loc=(0.0, 0.0, 0.4),
                    inputs={'Size': 1.0, 'Iris': 0.52, 'Pupil': 0.32, 'Kick Open': 0.22, 'Bass Open': 0.1,
                            'Look Around': 14.0, 'Jump Every (beats)': 2.0, 'Fibres': 420, 'Fibre Points': 22,
                            'Wander': 0.06, 'Twist': 0.35, 'Fibre Width': 0.0045, 'Lift': 0.012, 'Light Speed': 1.1,
                            'Hit Glow': 2.0, 'Snare Hits': 0.6, 'Rest': 0.12, 'Band Glow': 0.9, 'Curve': 1.8,
                            'Drop Glow': 0.8})
    _colours(lay, MX_Accent='#2f9bff', MX_Hot='#e8f6ff')
    _cam(mode=1, radius=5.6, height=0.45, target_z=0.4, lens=50.0)


_section('Bad Normals', 'PIXEL_SORT')
_section('MTR Animation', 'FIBRE_EYE')
ICONS.update({'PIXEL_SORT': 'SORTALPHA', 'FIBRE_EYE': 'HIDE_OFF'})
CAM_BAND.update({'PIXEL_SORT': (-12, 30), 'FIBRE_EYE': (-15, 20)})
CAM_FRONT.update({'PIXEL_SORT': 70, 'FIBRE_EYE': 45})
