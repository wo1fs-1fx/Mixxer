"""Visual FX presets: ready-made chains of screen effects for the Stereo Out (like Logic's channel strip settings,
for the picture). Each effect names the kind of channel it should follow; the song's own channels are found at apply
time (a song without stems still has kick / snare / hats from the mix, and every song has the beat, bar and drop)."""
import bpy
from bpy.props import StringProperty

from . import fx, vfx

# key: (name, description, [(effect, {param: value}), ...]); 'ch' names a channel kind, see _channel()
PRESETS = {
    'CLUB': ('Club Strobe', 'Strobe and a zoom punch on the kick, more glow on the snare',
             [('strobe', {'ch': 'kick', 'p1': 1.2, 'depth': 0.9}), ('zoom_punch', {'ch': 'kick', 'p1': 0.07}),
              ('glow', {'ch': 'snare', 'p1': 1.3})]),
    'VHS': ('VHS Tape', 'Scanlines, a soft wobble, colour bleed on the snare and a warm tint',
            [('scanlines', {'ch': 'bass', 'base': 0.7, 'depth': 0.2, 'p2': 0.45}),
             ('wave_warp', {'ch': 'bass', 'base': 0.08, 'depth': 0.3, 'p1': 0.12, 'p2': 0.2, 'p3': 0.2}),
             ('rgb_split', {'ch': 'snare', 'p1': 0.25}),
             ('tint', {'ch': 'drop', 'base': 0.3, 'depth': 0.2, 'p1': 0.45, 'color': [1.0, 0.55, 0.3]})]),
    'GLITCH': ('Glitch Storm', 'Slices on the kick, RGB split on the snare, big pixels on the hats, shake in the '
               'drop', [('glitch', {'ch': 'kick'}), ('rgb_split', {'ch': 'snare', 'p1': 0.6}),
                        ('pixelate', {'ch': 'hats', 'depth': 0.6, 'p1': 18}),
                        ('shake', {'ch': 'drop', 'base': 0.0, 'depth': 0.45})]),
    'KALEIDO': ('Kaleido Trip', 'A kaleidoscope that turns with the beat, the colours shifting on every bar',
                [('kaleido', {'ch': 'beat_pulse', 'base': 1.0, 'depth': 0.0, 'p1': 6, 'p2': 0.25}),
                 ('hue_shift', {'ch': 'bar_pulse', 'p1': 0.25}), ('glow', {'ch': 'kick', 'p1': 1.0})]),
    'DREAM': ('Dream Haze', 'Soft blur and bloom that breathe with the bass, sun beams on the kick',
              [('blur', {'ch': 'bass', 'base': 0.1, 'depth': 0.4, 'p1': 0.3}),
               ('glow', {'ch': 'bass', 'base': 0.3, 'p1': 1.2}), ('sunbeams', {'ch': 'kick', 'p1': 0.9})]),
    'CINEMA': ('Cinema', 'Letterbox bars that open in the drop, a vignette that pulses with the bass, light streaks',
               [('letterbox', {'ch': 'drop', 'base': 1.0, 'p1': 0.6, 'p2': -0.6}),
                ('vignette', {'ch': 'bass', 'base': 0.3, 'depth': 0.5}), ('streaks', {'ch': 'snare', 'p1': 1.0})]),
    'NEON': ('Neon Edges', 'Neon outlines on the snare, posterized colour on the kick, hue turning on the bars',
             [('edges', {'ch': 'snare', 'p1': 1.2}), ('posterize', {'ch': 'kick', 'p1': 5}),
              ('hue_shift', {'ch': 'bar_pulse', 'p1': 0.15})]),
    'MIRROR': ('Mirror World', 'A four-way mirror with a zoom blur on every kick',
               [('mirror', {'p1': 2, 'base': 1.0}), ('zoom_blur', {'ch': 'kick', 'p1': 0.3})]),
    'ARCADE': ('Retro Arcade', 'Big pixels and few colours on the hits, CRT lines',
               [('pixelate', {'ch': 'kick', 'base': 0.3, 'depth': 0.7, 'p1': 12}),
                ('posterize', {'ch': 'snare', 'base': 0.6, 'p1': 6}), ('scanlines', {'base': 0.6, 'depth': 0.3})]),
    'NOIR': ('Noir', 'Black and white, the colour coming back on the hits, a heavy vignette',
             [('mono', {'ch': 'kick', 'base': 1.0, 'depth': 1.0, 'p2': 1}),
              ('vignette', {'ch': 'bass', 'base': 0.5, 'depth': 0.3})]),
    'IMPACT': ('Drop Impact', 'Hits harder in the drop: zoom blur and an exposure flash on the kick, shake on the '
               'snare', [('zoom_blur', {'ch': 'kick', 'p1': 0.35}), ('strobe', {'ch': 'kick', 'p1': 0.8}),
                         ('shake', {'ch': 'snare', 'depth': 0.6}), ('lens_warp', {'ch': 'drop', 'p1': 0.3})]),
    # TheMathewFlames' manga look: screen tone, impact frames on the drop's downbeats, focus lines and a shake
    'MANGA': ('Manga Impact', 'A light halftone that gets stronger in the drop, a black-and-white impact frame on '
              'every downbeat of the drop, focus lines and a little shake on the kick',
              [('halftone', {'ch': 'drop', 'base': 0.2, 'depth': 0.4}),
               ('impact', {'ch': 'bar_pulse', 'base': 0.0, 'depth': 1.5, 'gate': 1, 'p1': 0.32}),
               ('focus_lines', {'ch': 'kick', 'base': 0.0, 'depth': 1.0}),
               ('shake', {'ch': 'kick', 'base': 0.0, 'depth': 0.35, 'p1': 0.3})]),
    'PRINT': ('Halftone Print', 'Ink-on-paper halftone over the whole picture, an ordered dither that gets coarser '
              'in the drop and a vignette that breathes with the bass',
              [('halftone', {'ch': 'kick', 'base': 0.8, 'depth': 0.4, 'p2': 1}),
               ('dither', {'ch': 'drop', 'base': 0.35, 'depth': 0.65, 'p1': 4}),
               ('vignette', {'ch': 'bass', 'base': 0.4, 'depth': 0.3})]),
    'PAINT': ('Painterly', 'Bad Normals\' brush-stroke smear over the whole picture, its strokes growing with the '
              'bass',
              [('paint', {'ch': 'bass', 'base': 0.6, 'depth': 0.5, 'p1': 25})]),
    # v33: wo1fs (the user's own channel, @wo1fs_FX): dark, dull, dead - a picture on a tube filmed by a camera
    # (190 lines, a 4.8 px grey grille, round grain, the exposure breathing), one cold tint or only the reds, the
    # glitches punctuation on the hits (measured in their hand-off: ~/Desktop/wo1fs/skill/SKILL.md)
    'CRT_GRIT': ('Gritty CRT', 'The picture on a tube filmed by a camera, its colours kept: scan lines, a grey '
                 'grille, round grain, the exposure breathing, a fringe that splits on the snare, soft focus',
                 [('scanlines', {'ch': 'bass', 'base': 0.8, 'depth': 0.2, 'p1': 5.0, 'p2': 0.55}),
                  ('tube', {'ch': 'kick', 'base': 0.85, 'depth': 0.15, 'p1': 0.5, 'p2': 0.5, 'p3': 0.35}),
                  ('rgb_split', {'ch': 'snare', 'base': 0.12, 'depth': 0.5, 'p1': 0.18}),
                  ('blur', {'base': 1.0, 'depth': 0.0, 'p1': 0.04}),
                  ('glow', {'ch': 'kick', 'base': 0.2, 'depth': 0.5, 'p1': 0.9}),
                  ('vignette', {'base': 1.0, 'depth': 0.0, 'p1': 0.5, 'p2': 0.6})]),
    'WOLFS': ('wo1fs Steel Tube', 'wo1fs\' 2026 visualizers: near mono under a cold teal-grey, on a tube filmed by a '
              'camera (190 lines, a grey grille, round grain, breathing), a fringe on the snare, a flash on the '
              'kick, a heavy vignette',
              [('mono', {'base': 0.85, 'depth': 0.0, 'p1': 1.0}),
               ('tint', {'base': 0.5, 'depth': 0.0, 'p1': 1.0, 'color': [0.66, 0.9, 0.88]}),
               ('blur', {'base': 1.0, 'depth': 0.0, 'p1': 0.04}),
               ('scanlines', {'ch': 'bass', 'base': 0.85, 'depth': 0.15, 'p1': 5.7, 'p2': 0.5}),
               ('tube', {'ch': 'kick', 'base': 0.8, 'depth': 0.2, 'p1': 0.45, 'p2': 0.45, 'p3': 0.4}),
               ('rgb_split', {'ch': 'snare', 'base': 0.1, 'depth': 0.5, 'p1': 0.18}),
               ('strobe', {'ch': 'kick', 'base': 0.0, 'depth': 0.7, 'p1': 1.0}),
               ('vignette', {'base': 1.0, 'depth': 0.0, 'p1': 0.45, 'p2': 0.7})]),
    'WOLFS_CUT': ('wo1fs Red Cut', 'Their released Garrucha cut: grey but for the reds, soft and grainy, the brights '
                  'glowing, the picture strobing down to a third on the hits, a heavy vignette',
                  [('red_key', {'base': 1.0, 'depth': 0.0, 'p1': 0.45, 'p2': 0.3}),
                   ('blur', {'base': 1.0, 'depth': 0.0, 'p1': 0.04}),
                   ('glow', {'ch': 'bass', 'base': 0.4, 'depth': 0.3, 'p1': 0.8}),
                   ('tube', {'base': 0.9, 'depth': 0.1, 'p1': 0.15, 'p2': 0.6, 'p3': 0.3}),
                   ('strobe', {'ch': 'kick', 'base': 0.0, 'depth': 1.0, 'p1': -1.6}),
                   ('vignette', {'base': 1.0, 'depth': 0.0, 'p1': 0.35, 'p2': 0.85})]),
    'WOLFS_CYANIDE': ('wo1fs Cyanide', 'Toxic green over a navy black, on a tube filmed by a camera: scan lines, '
                      'grille and grain, a soft glow, a flash on the kick',
                      [('mono', {'base': 0.85, 'depth': 0.0, 'p1': 1.0}),
                       ('tint', {'base': 0.6, 'depth': 0.0, 'p1': 1.0, 'color': [0.5, 1.0, 0.62]}),
                       ('glow', {'ch': 'bass', 'base': 0.35, 'depth': 0.3, 'p1': 0.9}),
                       ('scanlines', {'ch': 'bass', 'base': 0.85, 'depth': 0.15, 'p1': 5.7, 'p2': 0.5}),
                       ('tube', {'ch': 'kick', 'base': 0.8, 'depth': 0.2, 'p1': 0.4, 'p2': 0.45, 'p3': 0.35}),
                       ('strobe', {'ch': 'kick', 'base': 0.0, 'depth': 0.6, 'p1': 0.9}),
                       ('vignette', {'base': 1.0, 'depth': 0.0, 'p1': 0.45, 'p2': 0.7})]),
    'WOLFS_DEAD': ('wo1fs Dead Channel', 'A dying tube filmed: a third of the colour, sickly green-grey shadows and '
                   'bone highlights, heavy grain, static slices bursting on the kick, the picture tearing on the '
                   'snare, rolling in the drop',
                   [('mono', {'base': 0.64, 'depth': 0.0, 'p1': 1.0}),
                    ('tint', {'base': 0.4, 'depth': 0.0, 'p1': 1.0, 'color': [0.82, 0.86, 0.72]}),
                    ('scanlines', {'base': 0.9, 'depth': 0.1, 'p1': 5.7, 'p2': 0.6}),
                    ('tube', {'ch': 'kick', 'base': 0.9, 'depth': 0.1, 'p1': 0.55, 'p2': 0.8, 'p3': 0.5}),
                    ('glitch', {'ch': 'kick', 'base': 0.0, 'depth': 0.8, 'p1': 40, 'p2': 0.35}),
                    ('rgb_split', {'ch': 'snare', 'base': 0.05, 'depth': 0.6, 'p1': 0.25}),
                    ('wave_warp', {'ch': 'drop', 'base': 0.0, 'depth': 0.25, 'p1': 0.1, 'p2': 0.15, 'p3': 0.3}),
                    ('vignette', {'base': 1.0, 'depth': 0.0, 'p1': 0.4, 'p2': 0.8})]),
    'WOLFS_KALEIDO': ('wo1fs Kaleido', 'Their Meshuggah mirror sections: the frame folded into eight wedges about '
                      'its centre, snapping round on the snare, under the steel tint on a tube filmed by a camera',
                      [('kaleido', {'ch': 'snare', 'base': 1.0, 'depth': 0.0, 'p1': 8, 'p2': 0.25}),
                       ('mono', {'base': 0.85, 'depth': 0.0, 'p1': 1.0}),
                       ('tint', {'base': 0.5, 'depth': 0.0, 'p1': 1.0, 'color': [0.66, 0.9, 0.88]}),
                       ('glow', {'ch': 'kick', 'base': 0.25, 'depth': 0.45, 'p1': 0.9}),
                       ('scanlines', {'ch': 'bass', 'base': 0.85, 'depth': 0.15, 'p1': 5.7, 'p2': 0.5}),
                       ('tube', {'ch': 'kick', 'base': 0.8, 'depth': 0.2, 'p1': 0.45, 'p2': 0.45, 'p3': 0.4}),
                       ('vignette', {'base': 1.0, 'depth': 0.0, 'p1': 0.45, 'p2': 0.7})]),
    # v33, wave 2: more of wo1fs' themes (their hand-off's docs/themes.md: the tape, the security camera, the dead
    # terminal, the decayed print, Garrucha's blood signal, the 2022-23 visual mixes) and TheMathewFlames' grades
    'WOLFS_TAPE': ('wo1fs Found Tape', 'Their Found Tape: a camcorder tape played back - soft, the colour bleeding '
                   'late, noise in the greys, the tape wobbling with the bass, the tracking tearing through on the '
                   'snare, warm and grainy',
                   [('blur', {'base': 1.0, 'depth': 0.0, 'p1': 0.08}),
                    ('rgb_split', {'ch': 'snare', 'base': 0.25, 'depth': 0.3, 'p1': 0.22, 'p2': 0.0}),
                    ('glitch', {'ch': 'snare', 'base': 0.0, 'depth': 0.6, 'p1': 12, 'p2': 0.25, 'p3': 0.3}),
                    ('wave_warp', {'ch': 'bass', 'base': 0.06, 'depth': 0.2, 'p1': 0.06, 'p2': 0.1, 'p3': 0.2}),
                    ('tube', {'ch': 'kick', 'base': 0.7, 'depth': 0.2, 'p1': 0.0, 'p2': 0.6, 'p3': 0.25}),
                    ('tint', {'base': 0.25, 'depth': 0.0, 'p1': 1.0, 'color': [1.0, 0.86, 0.7]}),
                    ('vignette', {'base': 1.0, 'depth': 0.0, 'p1': 0.4, 'p2': 0.6})]),
    'WOLFS_QUAD': ('wo1fs Four Doors', 'Their Found Tape mirrored into the four corners of the frame (v35, round 8: '
                   '"the same door we are going into on all 4 corners"): the picture in four, every other copy '
                   'flipped so they meet face to face, then the tape - soft, the colour bleeding late, the tracking '
                   'tearing through on the snare',
                   [('tile', {'base': 1.0, 'depth': 0.0, 'p1': 2, 'p2': 1}),
                    ('blur', {'base': 1.0, 'depth': 0.0, 'p1': 0.08}),
                    ('rgb_split', {'ch': 'snare', 'base': 0.25, 'depth': 0.3, 'p1': 0.22, 'p2': 0.0}),
                    ('glitch', {'ch': 'snare', 'base': 0.0, 'depth': 0.6, 'p1': 12, 'p2': 0.25, 'p3': 0.3}),
                    ('wave_warp', {'ch': 'bass', 'base': 0.06, 'depth': 0.2, 'p1': 0.06, 'p2': 0.1, 'p3': 0.2}),
                    ('tube', {'ch': 'kick', 'base': 0.7, 'depth': 0.2, 'p1': 0.0, 'p2': 0.6, 'p3': 0.25}),
                    ('tint', {'base': 0.25, 'depth': 0.0, 'p1': 1.0, 'color': [1.0, 0.86, 0.7]}),
                    ('vignette', {'base': 1.0, 'depth': 0.0, 'p1': 0.4, 'p2': 0.6})]),
    # v35: XVNI's DUNGEON finish (his skill: 'dither' - 2 px, 12 levels, Bayer) for the Dungeon Look
    'XVNI_DUNGEON': ('XVNI Dither', 'XVNI\'s DUNGEON finish: an ordered Bayer dither in 2 px cells over the whole '
                     'picture, a dozen levels a colour, coarser on the kick, and a heavy vignette',
                     [('dither', {'ch': 'kick', 'base': 0.85, 'depth': 0.15, 'p1': 12, 'p2': 2}),
                      ('vignette', {'ch': 'bass', 'base': 1.0, 'depth': 0.2, 'p1': 0.5, 'p2': 0.7})]),
    # v36: Cinematic Cookie's Fusion Rays (his values: centre far above the frame, threshold 0.8; on the burst, from
    # the light itself)
    'CC_RAYS': ('Fusion Rays', 'Cinematic Cookie\'s Fusion Rays: every bright spot sheds a long shaft of light '
                'straight down from far above the frame, longer and brighter on the kick',
                [('rays', {'ch': 'kick', 'base': 0.7, 'depth': 0.5, 'p1': 1.0, 'p2': 0.35, 'p3': 4.86}),
                 ('vignette', {'base': 1.0, 'depth': 0.0, 'p1': 0.5, 'p2': 0.5})]),
    'CC_BURSTRAYS': ('Burst Rays', 'Cinematic Cookie\'s rays from the light burst: streaming out of the light just '
                     'above the horizon, stronger on the kick, and a soft window round the frame',
                     [('rays', {'ch': 'kick', 'base': 0.6, 'depth': 0.6, 'p1': 0.6, 'p2': 0.3, 'p3': 0.56}),
                      ('vignette', {'base': 1.0, 'depth': 0.0, 'p1': 0.55, 'p2': 0.35})]),
    'CC_SUNRAYS': ('Sunset Rays', 'Cinematic Cookie\'s sun rays from the low sun on the horizon, stronger on the kick',
                   [('rays', {'ch': 'kick', 'base': 0.5, 'depth': 0.6, 'p1': 0.5, 'p2': 0.4, 'p3': 0.62}),
                    ('vignette', {'base': 1.0, 'depth': 0.0, 'p1': 0.6, 'p2': 0.3})]),
    'WOLFS_CCTV': ('wo1fs Surveillance', 'Their Surveillance: a mono security camera on a time-lapse tape, on a mono '
                   'monitor - soft, grey, heavy lines and grain, dropping out on the hits, the picture flickering '
                   'down on the snare',
                   [('mono', {'base': 1.0, 'depth': 0.0, 'p1': 1.0}),
                    ('blur', {'base': 1.0, 'depth': 0.0, 'p1': 0.1}),
                    ('scanlines', {'base': 0.9, 'depth': 0.1, 'p1': 6.0, 'p2': 0.55}),
                    ('tube', {'ch': 'kick', 'base': 0.85, 'depth': 0.15, 'p1': 0.2, 'p2': 0.7, 'p3': 0.35}),
                    ('glitch', {'ch': 'kick', 'base': 0.0, 'depth': 0.35, 'p1': 8, 'p2': 0.2, 'p3': 0.2}),
                    ('strobe', {'ch': 'snare', 'base': 0.0, 'depth': 0.5, 'p1': -0.8}),
                    ('vignette', {'base': 1.0, 'depth': 0.0, 'p1': 0.4, 'p2': 0.8})]),
    'WOLFS_TERMINAL': ('wo1fs Dead Terminal', 'Their Dead Terminal: mono green phosphor on a curved tube with no mask, '
                       'every line showing, glowing with the bass, the picture splitting on the snare',
                       [('mono', {'base': 1.0, 'depth': 0.0, 'p1': 1.0}),
                        ('tint', {'base': 0.85, 'depth': 0.0, 'p1': 1.0, 'color': [0.3, 1.0, 0.45]}),
                        ('scanlines', {'base': 0.95, 'depth': 0.05, 'p1': 4.0, 'p2': 0.75}),
                        ('glow', {'ch': 'bass', 'base': 0.4, 'depth': 0.3, 'p1': 1.0, 'p2': 0.15}),
                        ('lens_warp', {'base': 1.0, 'depth': 0.0, 'p1': 0.12, 'p2': 0.05}),
                        ('tube', {'ch': 'kick', 'base': 0.8, 'depth': 0.2, 'p1': 0.0, 'p2': 0.35, 'p3': 0.3}),
                        ('rgb_split', {'ch': 'snare', 'base': 0.0, 'depth': 0.4, 'p1': 0.15}),
                        ('vignette', {'base': 1.0, 'depth': 0.0, 'p1': 0.5, 'p2': 0.75})]),
    'WOLFS_RUST': ('wo1fs Rust Film', 'Their Rust Film: a decayed film print - near mono in rust, the gate weaving, '
                   'the light flickering on the hats, heavy grain, a deep vignette',
                   [('mono', {'base': 0.8, 'depth': 0.0, 'p1': 1.0}),
                    ('tint', {'base': 0.55, 'depth': 0.0, 'p1': 1.0, 'color': [1.0, 0.72, 0.48]}),
                    ('shake', {'ch': 'snare', 'base': 0.08, 'depth': 0.15, 'p1': 0.08, 'p2': 0.8, 'p3': 0.0}),
                    ('strobe', {'ch': 'hats', 'base': 0.0, 'depth': 0.6, 'p1': -0.5}),
                    ('tube', {'base': 0.9, 'depth': 0.1, 'p1': 0.0, 'p2': 0.85, 'p3': 0.6}),
                    ('blur', {'base': 1.0, 'depth': 0.0, 'p1': 0.05}),
                    ('vignette', {'base': 1.0, 'depth': 0.0, 'p1': 0.35, 'p2': 0.9})]),
    'WOLFS_BLOOD': ('wo1fs Blood Signal', 'Their Blood Signal (Garrucha): black, blood red and white, a stipple of '
                    'grain in the reds, the brights blooming white on the kick, the frame strobing down on the hits',
                    [('mono', {'base': 1.0, 'depth': 0.0, 'p1': 1.0}),
                     ('tint', {'base': 0.9, 'depth': 0.0, 'p1': 1.0, 'color': [1.0, 0.1, 0.07]}),
                     ('glow', {'ch': 'kick', 'base': 0.45, 'depth': 0.4, 'p1': 1.1, 'p2': 0.5}),
                     ('tube', {'base': 0.8, 'depth': 0.0, 'p1': 0.1, 'p2': 0.65, 'p3': 0.2}),
                     ('strobe', {'ch': 'kick', 'base': 0.0, 'depth': 0.7, 'p1': -1.2}),
                     ('vignette', {'base': 1.0, 'depth': 0.0, 'p1': 0.4, 'p2': 0.85})]),
    'WOLFS_MIX': ('wo1fs Visual Mix', 'Their 2022-23 visual mixes (Iowa, NAILS): grey to the last pixel, a small RGB '
                  'split, torn and moshed on the drums, a negative flash on the downbeats, on a tube filmed by a '
                  'camera',
                  [('mono', {'base': 1.0, 'depth': 0.0, 'p1': 1.0}),
                   ('rgb_split', {'ch': 'snare', 'base': 0.1, 'depth': 0.4, 'p1': 0.12}),
                   ('glitch', {'ch': 'kick', 'base': 0.0, 'depth': 0.7, 'p1': 30, 'p2': 0.4, 'p3': 0.6}),
                   ('pixelate', {'ch': 'snare', 'base': 0.0, 'depth': 0.45, 'p1': 14}),
                   ('invert', {'ch': 'bar_pulse', 'base': 0.0, 'depth': 0.5, 'p1': 1.0}),
                   ('scanlines', {'ch': 'bass', 'base': 0.85, 'depth': 0.15, 'p1': 5.7, 'p2': 0.5}),
                   ('tube', {'ch': 'kick', 'base': 0.85, 'depth': 0.15, 'p1': 0.6, 'p2': 0.45, 'p3': 0.4}),
                   ('vignette', {'base': 1.0, 'depth': 0.0, 'p1': 0.4, 'p2': 0.7})]),
    'MF_REDROOM': ('Red Room', 'TheMathewFlames\' red room grade: a duotone of near black and blood red with grain, the '
                   'brights glowing on the kick, an impact frame on the downbeats of the drop',
                   [('mono', {'base': 1.0, 'depth': 0.0, 'p1': 1.0}),
                    ('tint', {'base': 0.85, 'depth': 0.0, 'p1': 1.0, 'color': [0.63, 0.1, 0.16]}),
                    ('glow', {'ch': 'kick', 'base': 0.3, 'depth': 0.5, 'p1': 1.0, 'p2': 0.4}),
                    ('impact', {'ch': 'bar_pulse', 'base': 0.0, 'depth': 1.0, 'gate': 1, 'p1': 0.32}),
                    ('tube', {'base': 0.7, 'depth': 0.0, 'p1': 0.0, 'p2': 0.4, 'p3': 0.15}),
                    ('vignette', {'base': 1.0, 'depth': 0.0, 'p1': 0.4, 'p2': 0.8})]),
    'MF_BROADCAST': ('CRT Broadcast', 'TheMathewFlames\' broadcast grade: colour bleeding, an RGB split on the snare, '
                     'an aperture grille and scan lines, the bloom pumping with the bass, a barrel bulge, a flicker on '
                     'the hats',
                     [('rgb_split', {'ch': 'snare', 'base': 0.3, 'depth': 0.4, 'p1': 0.2}),
                      ('blur', {'base': 1.0, 'depth': 0.0, 'p1': 0.05}),
                      ('scanlines', {'base': 0.9, 'depth': 0.1, 'p1': 4.0, 'p2': 0.55}),
                      ('tube', {'ch': 'kick', 'base': 0.85, 'depth': 0.15, 'p1': 0.55, 'p2': 0.25, 'p3': 0.3}),
                      ('glow', {'ch': 'bass', 'base': 0.4, 'depth': 0.3, 'p1': 1.0}),
                      ('lens_warp', {'base': 1.0, 'depth': 0.0, 'p1': 0.18, 'p2': 0.08}),
                      ('strobe', {'ch': 'hats', 'base': 0.0, 'depth': 0.3, 'p1': 0.4}),
                      ('vignette', {'base': 1.0, 'depth': 0.0, 'p1': 0.42, 'p2': 0.85})]),
    # v34 (round 7): "a more crt look ... the dull muted blue color tones"; "a green crt look as if its an old HUD
    # display"; "Kaleido effects with other artists presets"
    'CRT_BLUE': ('Muted Blue CRT', 'A dull, muted blue picture on a curved tube: most of the colour drained to a slate '
                 'blue, heavy scan lines and a grille, soft focus, a fringe on the snare, the brights glowing on the '
                 'kick, a deep vignette',
                 [('mono', {'base': 0.5, 'depth': 0.0, 'p1': 1.0}),
                  ('tint', {'base': 0.9, 'depth': 0.0, 'p1': 1.0, 'color': [0.4, 0.56, 0.86]}),
                  ('blur', {'base': 1.0, 'depth': 0.0, 'p1': 0.05}),
                  ('glow', {'ch': 'kick', 'base': 0.25, 'depth': 0.4, 'p1': 0.9}),
                  ('scanlines', {'ch': 'bass', 'base': 0.9, 'depth': 0.1, 'p1': 5.0, 'p2': 0.6}),
                  ('tube', {'ch': 'kick', 'base': 0.85, 'depth': 0.15, 'p1': 0.5, 'p2': 0.55, 'p3': 0.4}),
                  ('lens_warp', {'base': 1.0, 'depth': 0.0, 'p1': 0.1, 'p2': 0.04}),
                  ('rgb_split', {'ch': 'snare', 'base': 0.08, 'depth': 0.4, 'p1': 0.15}),
                  ('vignette', {'base': 1.0, 'depth': 0.0, 'p1': 0.42, 'p2': 0.8})]),
    'HUD_GREEN': ('Green HUD CRT', 'An old green HUD display: mono green phosphor in a few levels on a curved tube, '
                  'the outlines glowing, every line showing, the picture pumping with the bass and splitting on the '
                  'snare',
                  [('mono', {'base': 1.0, 'depth': 0.0, 'p1': 1.0}),
                   ('posterize', {'base': 1.0, 'depth': 0.0, 'p1': 6}),
                   ('edges', {'ch': 'kick', 'base': 0.35, 'depth': 0.4, 'p1': 1.0}),
                   ('tint', {'base': 0.9, 'depth': 0.0, 'p1': 1.0, 'color': [0.32, 1.0, 0.42]}),
                   ('glow', {'ch': 'bass', 'base': 0.45, 'depth': 0.35, 'p1': 1.1, 'p2': 0.15}),
                   ('scanlines', {'base': 0.95, 'depth': 0.05, 'p1': 4.0, 'p2': 0.7}),
                   ('lens_warp', {'base': 1.0, 'depth': 0.0, 'p1': 0.14, 'p2': 0.03}),
                   ('tube', {'ch': 'kick', 'base': 0.8, 'depth': 0.2, 'p1': 0.0, 'p2': 0.4, 'p3': 0.3}),
                   ('rgb_split', {'ch': 'snare', 'base': 0.0, 'depth': 0.35, 'p1': 0.12}),
                   ('vignette', {'base': 1.0, 'depth': 0.0, 'p1': 0.5, 'p2': 0.8})]),
    'HUD_AMBER': ('Amber HUD CRT', 'The old HUD in amber phosphor: mono amber in a few levels on a curved tube, the '
                  'outlines glowing, the picture pumping with the bass, a flicker on the hats',
                  [('mono', {'base': 1.0, 'depth': 0.0, 'p1': 1.0}),
                   ('posterize', {'base': 1.0, 'depth': 0.0, 'p1': 5}),
                   ('edges', {'ch': 'kick', 'base': 0.3, 'depth': 0.4, 'p1': 1.0, 'color': [1.0, 0.62, 0.16]}),
                   ('tint', {'base': 0.9, 'depth': 0.0, 'p1': 1.0, 'color': [1.0, 0.62, 0.16]}),
                   ('glow', {'ch': 'bass', 'base': 0.45, 'depth': 0.35, 'p1': 1.1, 'p2': 0.15}),
                   ('scanlines', {'base': 0.95, 'depth': 0.05, 'p1': 4.0, 'p2': 0.7}),
                   ('lens_warp', {'base': 1.0, 'depth': 0.0, 'p1': 0.14, 'p2': 0.03}),
                   ('strobe', {'ch': 'hats', 'base': 0.0, 'depth': 0.25, 'p1': -0.4}),
                   ('vignette', {'base': 1.0, 'depth': 0.0, 'p1': 0.5, 'p2': 0.8})]),
    'KALEIDO_TUBE': ('Kaleido Tube', 'wo1fs\' mirror sections on anyone\'s colours: the frame folded into eight '
                     'wedges about its centre, snapping round on the snare, glowing on the kick, on a tube filmed by '
                     'a camera',
                     [('kaleido', {'ch': 'snare', 'base': 1.0, 'depth': 0.0, 'p1': 8, 'p2': 0.25}),
                      ('glow', {'ch': 'kick', 'base': 0.25, 'depth': 0.45, 'p1': 0.9}),
                      ('scanlines', {'ch': 'bass', 'base': 0.85, 'depth': 0.15, 'p1': 5.7, 'p2': 0.45}),
                      ('tube', {'ch': 'kick', 'base': 0.8, 'depth': 0.2, 'p1': 0.45, 'p2': 0.4, 'p3': 0.35}),
                      ('vignette', {'base': 1.0, 'depth': 0.0, 'p1': 0.45, 'p2': 0.7})]),
    'KALEIDO_SIX': ('Kaleido Six', 'The mirror sections in six wedges turning slowly, the picture split into its '
                    'colours on the snare, glowing on the kick, no tube',
                    [('kaleido', {'ch': 'snare', 'base': 1.0, 'depth': 0.0, 'p1': 6, 'p2': 0.12}),
                     ('rgb_split', {'ch': 'snare', 'base': 0.05, 'depth': 0.4, 'p1': 0.15}),
                     ('glow', {'ch': 'kick', 'base': 0.3, 'depth': 0.5, 'p1': 1.0}),
                     ('vignette', {'base': 1.0, 'depth': 0.0, 'p1': 0.45, 'p2': 0.6})]),
}
# v38: Krysidian's Instant Dither (the user's instant-dither skill) as chains: the trailer's look and the retro
# variations of it, alone or after another chain's grade
ID = 'instant_dither'
PRESETS.update({
    'IDITHER': ('Instant Dither', 'Krysidian\'s Instant Dither: the picture in 3-pixel blocks, every channel cut to four '
                'levels with a 4x4 Bayer dither between them, the pixels doubling on the kick',
                [(ID, {'ch': 'kick', 'base': 1.0, 'depth': 0.35, 'p1': 3, 'p2': 4, 'p3': 0})]),
    'IDITHER_FINE': ('Fine Dither', 'The Instant Dither as his trailer has it: 3-pixel blocks and ten levels a '
                     'channel, a fine retro grain over its own colours',
                     [(ID, {'ch': 'kick', 'base': 1.0, 'depth': 0.25, 'p1': 3, 'p2': 10, 'p3': 0})]),
    'IDITHER_8': ('8-Colour Dither', 'The hard eight-colour dither: two levels a channel, so every pixel is black, '
                  'white, red, green, blue, cyan, magenta or yellow and the tones between are all dither',
                  [(ID, {'ch': 'kick', 'base': 1.0, 'depth': 0.3, 'p1': 3, 'p2': 2, 'p3': 0})]),
    'IDITHER_CHUNKY': ('Chunky Dither', 'Chunky retro: 7-pixel blocks, three levels a channel, the blocks swelling '
                       'on the kick',
                       [(ID, {'ch': 'kick', 'base': 1.0, 'depth': 0.45, 'p1': 7, 'p2': 3, 'p3': 0})]),
    'IDITHER_PALETTE': ('Dither Palette', 'The Instant Dither\'s custom palette: red, green and blue swapped for '
                        'orange-red, lime and purple, four levels a channel',
                        [(ID, {'ch': 'kick', 'base': 1.0, 'depth': 0.35, 'p1': 3, 'p2': 4, 'p3': 1})]),
    'IDITHER_GREENS': ('Handheld Dither', 'The brightness in a handheld\'s four greens, dithered between them in '
                       '4-pixel blocks',
                       [(ID, {'ch': 'kick', 'base': 1.0, 'depth': 0.3, 'p1': 4, 'p2': 4, 'p3': 3})]),
    'IDITHER_ICE': ('Ice Dither', 'The brightness in one icy blue, dithered between five levels in 3-pixel blocks',
                    [(ID, {'ch': 'kick', 'base': 1.0, 'depth': 0.3, 'p1': 3, 'p2': 5, 'p3': 2,
                           'color': [0.35, 0.72, 1.0]})]),
    'IDITHER_AMBER': ('Amber Dither', 'The brightness in one warm amber, dithered between five levels in 3-pixel '
                      'blocks',
                      [(ID, {'ch': 'kick', 'base': 1.0, 'depth': 0.3, 'p1': 3, 'p2': 5, 'p3': 2,
                             'color': [1.0, 0.5, 0.12]})]),
    'IDITHER_TAPE': ('Dithered Tape', 'wo1fs\' Found Tape, then the Instant Dither: the camcorder tape\'s soft wobble '
                     'and tearing cut into 3-pixel blocks of four levels',
                     PRESETS['WOLFS_TAPE'][2] + [(ID, {'ch': 'kick', 'base': 1.0, 'depth': 0.3, 'p1': 3, 'p2': 4,
                                                        'p3': 0})]),
    'IDITHER_CUT': ('Dithered Red Cut', 'wo1fs\' red cut - grey but for the reds - then the hard eight-colour '
                    'dither',
                    PRESETS['WOLFS_CUT'][2] + [(ID, {'ch': 'kick', 'base': 1.0, 'depth': 0.3, 'p1': 3, 'p2': 2,
                                                      'p3': 0})]),
    'KALEIDO_FLOW': ('Kaleido Flight', 'v38: the picture flowing in toward its middle for ever, then folded into six '
                     'wedges turning slowly: a flight forward down a kaleidoscope, split into its colours on the '
                     'snare, glowing on the kick',
                     [('zoom_flow', {'base': 1.0, 'depth': 0.0, 'p1': 3.4, 'p2': 1.0})] + PRESETS['KALEIDO_SIX'][2]),
    'IDITHER_BLOOD': ('Blood Dither', 'The brightness in one blood red, dithered between four levels in 4-pixel '
                      'blocks: a red one-colour screen',
                      [(ID, {'ch': 'kick', 'base': 1.0, 'depth': 0.3, 'p1': 4, 'p2': 4, 'p3': 2,
                             'color': [1.0, 0.08, 0.06]})]),
    'IDITHER_MONO': ('Mono Dither', 'The brightness alone, dithered between three greys in 3-pixel blocks: an old '
                     'one-bit screen with a grey between',
                     [(ID, {'ch': 'kick', 'base': 1.0, 'depth': 0.3, 'p1': 3, 'p2': 3, 'p3': 4})]),
    'IDITHER_CRT': ('Dithered Blue CRT', 'The muted blue CRT, then the Instant Dither in 3-pixel blocks of four '
                    'levels: a dithered old tube',
                    PRESETS['CRT_BLUE'][2] + [(ID, {'ch': 'kick', 'base': 1.0, 'depth': 0.25, 'p1': 3, 'p2': 4,
                                                     'p3': 0})]),
})
ORDER = ['CLUB', 'VHS', 'GLITCH', 'KALEIDO', 'DREAM', 'CINEMA', 'NEON', 'MIRROR', 'ARCADE', 'NOIR', 'IMPACT', 'MANGA',
         'PRINT', 'PAINT', 'CRT_GRIT', 'WOLFS', 'WOLFS_CUT', 'WOLFS_CYANIDE', 'WOLFS_DEAD', 'WOLFS_KALEIDO',
         'WOLFS_TAPE', 'WOLFS_CCTV', 'WOLFS_TERMINAL', 'WOLFS_RUST', 'WOLFS_BLOOD', 'WOLFS_MIX', 'MF_REDROOM',
         'MF_BROADCAST',
         'CRT_BLUE', 'HUD_GREEN', 'HUD_AMBER', 'KALEIDO_TUBE', 'KALEIDO_SIX', 'WOLFS_QUAD', 'XVNI_DUNGEON', 'CC_RAYS', 'CC_BURSTRAYS', 'CC_SUNRAYS',
         'IDITHER', 'IDITHER_FINE', 'IDITHER_8', 'IDITHER_CHUNKY', 'IDITHER_PALETTE', 'IDITHER_GREENS', 'IDITHER_ICE',
         'IDITHER_AMBER', 'IDITHER_BLOOD', 'IDITHER_MONO', 'IDITHER_TAPE', 'IDITHER_CUT', 'IDITHER_CRT',
         'KALEIDO_FLOW']
# ==================================================================================================== v47
# Round 19 ("can u also create a new series of 'color corrections' that range from vhs filters to oil paint to basic
# color corrections dither etc"): Color Corrections - chains that grade the whole picture (vfxgrades.py's effects and
# the older ones), in a section of their own. One at a time sits last on the Stereo Out, after its screen effects, and
# stays when you pick a screen-effects chain (or a preset brings one); each breathes a little with the music.
TEAL = [0.0, 0.5, 0.58]
CC = {
    # -- basic grades
    'CC_WARM': ('Warm Grade', 'Warmer, a little harder and richer, swelling with the bass',
                [('grade', {'ch': 'bass', 'base': 0.85, 'depth': 0.3, 'p1': 1.12, 'p2': 1.12, 'p3': 0.55,
                            'color': [1.0, 0.95, 0.88]})]),
    'CC_COOL': ('Cool Grade', 'Cooler and a little paler, harder on the bass',
                [('grade', {'ch': 'bass', 'base': 0.85, 'depth': 0.3, 'p1': 1.1, 'p2': 0.92, 'p3': -0.55,
                            'color': [0.9, 0.96, 1.0]})]),
    'CC_TEALORANGE': ('Teal & Orange', 'The blockbuster grade: teal shadows, warm highlights and skin, richer and '
                      'harder, pushed on the kick',
                      [('split_tone', {'ch': 'kick', 'base': 0.85, 'depth': 0.3, 'p1': 0.45, 'p2': 0.75, 'p3': 0.0,
                                       'color': TEAL}),
                       ('grade', {'base': 1.0, 'depth': 0.0, 'p1': 1.15, 'p2': 1.2, 'p3': 0.1})]),
    'CC_BLEACH': ('Bleach Bypass', 'Silver left in the print: hard contrast, most of the colour gone, a cold sheen - '
                  'harder still on the snare',
                  [('grade', {'ch': 'snare', 'base': 0.9, 'depth': 0.25, 'p1': 1.45, 'p2': 0.4, 'p3': -0.05}),
                   ('split_tone', {'base': 1.0, 'depth': 0.0, 'p1': 0.5, 'p2': 0.25, 'p3': 0.05,
                                   'color': [0.45, 0.55, 0.62]})]),
    'CC_FADED': ('Faded Film', 'An old print: lifted blacks, softer contrast, faded colour, teal in the shadows, '
                 'warm in the lights',
                 [('split_tone', {'ch': 'bass', 'base': 1.0, 'depth': 0.2, 'p1': 0.5, 'p2': 0.3, 'p3': 0.45,
                                  'color': [0.2, 0.45, 0.5]}),
                  ('grade', {'base': 1.0, 'depth': 0.0, 'p1': 0.85, 'p2': 0.8, 'p3': 0.2})]),
    'CC_MATTE': ('Matte Black', 'A matte finish: the blacks lifted to a soft slate, the colour a touch quieter',
                 [('split_tone', {'base': 1.0, 'depth': 0.0, 'p1': 0.5, 'p2': 0.2, 'p3': 0.65,
                                  'color': [0.3, 0.32, 0.42]}),
                  ('grade', {'ch': 'kick', 'base': 1.0, 'depth': 0.2, 'p1': 1.05, 'p2': 0.9, 'p3': 0.0})]),
    'CC_PUNCHY': ('Punchy', 'Harder and much richer colour, punching harder still on the kick',
                  [('grade', {'ch': 'kick', 'base': 0.85, 'depth': 0.4, 'p1': 1.3, 'p2': 1.45, 'p3': 0.0})]),
    'CC_GOLDEN': ('Golden Hour', 'Late sun: amber highlights over violet shadows, warm and rich',
                  [('split_tone', {'ch': 'bass', 'base': 0.9, 'depth': 0.25, 'p1': 0.5, 'p2': 0.45, 'p3': 0.05,
                                   'color': [0.42, 0.32, 0.62]}),
                   ('grade', {'base': 1.0, 'depth': 0.0, 'p1': 1.05, 'p2': 1.1, 'p3': 0.6})]),
    'CC_CODE': ('Green Code', 'A sickly green cast, the colour drained toward it, harder',
                [('split_tone', {'ch': 'snare', 'base': 0.9, 'depth': 0.25, 'p1': 0.55, 'p2': 0.6, 'p3': 0.0,
                                 'color': [0.1, 0.65, 0.3]}),
                 ('grade', {'base': 1.0, 'depth': 0.0, 'p1': 1.15, 'p2': 0.75, 'p3': -0.1,
                            'color': [0.86, 1.0, 0.86]})]),
    'CC_ICE': ('Ice', 'Cold, pale and blue, the blacks a little lifted',
               [('grade', {'ch': 'bass', 'base': 0.9, 'depth': 0.25, 'p1': 1.05, 'p2': 0.7, 'p3': -0.85}),
                ('split_tone', {'base': 1.0, 'depth': 0.0, 'p1': 0.5, 'p2': 0.3, 'p3': 0.2,
                                'color': [0.2, 0.5, 0.9]})]),
    # -- film and tape
    'CC_VHS': ('VHS', 'A VHS tape: the colour smeared and slipping right of the picture, soft, the lines jittering '
               'and a tear rolling up the frame - jumping on the snare - head-switching noise along the bottom',
               [('vhs', {'ch': 'snare', 'base': 0.4, 'depth': 0.6, 'p1': 0.6, 'p2': 0.45, 'p3': 0.35}),
                ('grade', {'base': 1.0, 'depth': 0.0, 'p1': 0.95, 'p2': 0.9, 'p3': 0.15}),
                ('vignette', {'base': 0.25, 'depth': 0.0, 'p1': 0.5, 'p2': 0.5})]),
    'CC_VHS_WORN': ('Worn Tape', 'A tape played to death: the colour bleeding wide, faded, noisy, the tracking '
                    'tearing on every kick',
                    [('vhs', {'ch': 'kick', 'base': 0.6, 'depth': 0.8, 'p1': 0.95, 'p2': 0.9, 'p3': 0.8}),
                     ('split_tone', {'base': 1.0, 'depth': 0.0, 'p1': 0.5, 'p2': 0.3, 'p3': 0.35,
                                     'color': [0.2, 0.5, 0.45]}),
                     ('grade', {'base': 1.0, 'depth': 0.0, 'p1': 0.9, 'p2': 0.7, 'p3': 0.25})]),
    'CC_SUPER8': ('Super 8', 'Home movie film: heavy grain, dust and scratches, the frame weaving and flickering on '
                  'the kick, red halation round the lights, warm faded colour',
                  [('film', {'ch': 'kick', 'base': 0.6, 'depth': 0.5, 'p1': 0.7, 'p2': 0.45, 'p3': 0.45}),
                   ('grade', {'base': 1.0, 'depth': 0.0, 'p1': 1.08, 'p2': 0.85, 'p3': 0.45}),
                   ('split_tone', {'base': 1.0, 'depth': 0.0, 'p1': 0.5, 'p2': 0.25, 'p3': 0.25, 'color': TEAL}),
                   ('vignette', {'base': 0.5, 'depth': 0.0, 'p1': 0.45, 'p2': 0.7})]),
    'CC_16MM': ('16 mm', 'Clean 16 mm film: fine grain, a little halation, a touch of weave on the kick, warm',
                [('film', {'ch': 'kick', 'base': 0.5, 'depth': 0.4, 'p1': 0.5, 'p2': 0.15, 'p3': 0.35}),
                 ('grade', {'base': 1.0, 'depth': 0.0, 'p1': 1.05, 'p2': 0.95, 'p3': 0.2})]),
    'CC_SILENT': ('Silent Film', 'A silent picture: silver black and white, heavy grain, dust and scratches, the '
                  'exposure flickering and the frame jumping on the kick, a dark vignette',
                  [('gradient_map', {'base': 1.0, 'depth': 0.0, 'p1': 4, 'p2': 1.3, 'p3': 0.0}),
                   ('film', {'ch': 'kick', 'base': 0.7, 'depth': 0.6, 'p1': 0.8, 'p2': 0.9, 'p3': 0.1}),
                   ('vignette', {'base': 0.7, 'depth': 0.0, 'p1': 0.4, 'p2': 0.85})]),
    'CC_POLAROID': ('Polaroid', 'An instant print: soft contrast, lifted cyan shadows, creamy warm lights, a little '
                    'grain and bloom, the corners darker',
                    [('split_tone', {'ch': 'bass', 'base': 1.0, 'depth': 0.2, 'p1': 0.5, 'p2': 0.32, 'p3': 0.4,
                                     'color': [0.25, 0.55, 0.55]}),
                     ('grade', {'base': 1.0, 'depth': 0.0, 'p1': 0.88, 'p2': 0.85, 'p3': 0.25,
                                'color': [1.0, 0.97, 0.9]}),
                     ('film', {'base': 1.0, 'depth': 0.0, 'p1': 0.3, 'p2': 0.0, 'p3': 0.35}),
                     ('vignette', {'base': 0.35, 'depth': 0.0, 'p1': 0.5, 'p2': 0.6})]),
    # -- mono and false colour
    'CC_SEPIA': ('Sepia', 'An old photograph: brown-black to cream, a little grain',
                 [('gradient_map', {'ch': 'bass', 'base': 1.0, 'depth': 0.0, 'p1': 0, 'p2': 1.1, 'p3': 0.0}),
                  ('film', {'ch': 'kick', 'base': 0.4, 'depth': 0.3, 'p1': 0.35, 'p2': 0.15, 'p3': 0.0})]),
    'CC_CYANOTYPE': ('Cyanotype', 'A sun print: Prussian blue to paper white',
                     [('gradient_map', {'base': 1.0, 'depth': 0.0, 'p1': 1, 'p2': 1.15, 'p3': 0.05}),
                      ('film', {'base': 0.5, 'depth': 0.0, 'p1': 0.25, 'p2': 0.0, 'p3': 0.0})]),
    'CC_SILVER': ('Silver Gelatin', 'A rich black-and-white print: deep blacks, cool silver greys, grain and a '
                  'vignette, harder on the snare',
                  [('gradient_map', {'base': 1.0, 'depth': 0.0, 'p1': 4, 'p2': 1.25, 'p3': 0.0}),
                   ('grade', {'ch': 'snare', 'base': 0.0, 'depth': 0.6, 'p1': 1.3, 'p2': 1.0, 'p3': 0.0}),
                   ('film', {'base': 0.6, 'depth': 0.0, 'p1': 0.4, 'p2': 0.0, 'p3': 0.0}),
                   ('vignette', {'base': 0.45, 'depth': 0.0, 'p1': 0.45, 'p2': 0.7})]),
    'CC_INFRARED': ('Infrared', 'Infrared film: what was green turns red, the sky a deep blue, the colour strong',
                    [('channel_mix', {'base': 1.0, 'depth': 0.0, 'p1': 0}),
                     ('grade', {'ch': 'bass', 'base': 0.9, 'depth': 0.3, 'p1': 1.1, 'p2': 1.25, 'p3': 0.0})]),
    'CC_THERMAL': ('Thermal', 'A thermal camera: the brightness as heat, black through violet, red and orange to '
                   'white-hot, the sensor\'s noise',
                   [('gradient_map', {'ch': 'kick', 'base': 1.0, 'depth': 0.0, 'p1': 2, 'p2': 1.1, 'p3': 0.0}),
                    ('film', {'base': 0.5, 'depth': 0.0, 'p1': 0.3, 'p2': 0.0, 'p3': 0.0})]),
    'CC_NIGHTVISION': ('Night Vision', 'Night-vision goggles: green phosphor, noisy, the lights blooming, the view '
                       'round in the dark',
                       [('gradient_map', {'base': 1.0, 'depth': 0.0, 'p1': 3, 'p2': 1.2, 'p3': 0.15}),
                        ('film', {'ch': 'kick', 'base': 0.6, 'depth': 0.2, 'p1': 0.6, 'p2': 0.0, 'p3': 0.6}),
                        ('vignette', {'base': 0.75, 'depth': 0.0, 'p1': 0.35, 'p2': 0.95})]),
    'CC_DUOTONE': ('Duotone', 'Two inks: dark navy through magenta to a pale highlight',
                   [('gradient_map', {'ch': 'bass', 'base': 1.0, 'depth': 0.0, 'p1': 5, 'p2': 1.1, 'p3': 0.0,
                                      'color': [0.95, 0.2, 0.55]})]),
    'CC_GOLD': ('Gold', 'The brightness in gold: black through burnished gold to cream',
                [('gradient_map', {'base': 1.0, 'depth': 0.0, 'p1': 6, 'p2': 1.15, 'p3': 0.0})]),
    # -- painterly
    'CC_OIL': ('Oil Paint', 'Oil on canvas: the picture in brush strokes along its edges, lit as thick paint, the '
               'strokes growing with the bass',
               [('oil', {'ch': 'bass', 'base': 0.85, 'depth': 0.3, 'p1': 12, 'p2': 0.6, 'p3': 0.35}),
                ('grade', {'base': 1.0, 'depth': 0.0, 'p1': 1.0, 'p2': 1.1, 'p3': 0.1})]),
    'CC_IMPASTO': ('Impasto', 'Paint laid on thick with a knife: big strokes standing up off the canvas, rich colour',
                   [('oil', {'ch': 'bass', 'base': 0.85, 'depth': 0.3, 'p1': 22, 'p2': 1.0, 'p3': 0.2}),
                    ('grade', {'base': 1.0, 'depth': 0.0, 'p1': 1.1, 'p2': 1.25, 'p3': 0.05})]),
    'CC_WATERCOLOR': ('Watercolor', 'Watercolour on paper: pale washes, darker where the pigment pools at their '
                      'edges, granulating in the paper',
                      [('watercolor', {'base': 1.0, 'depth': 0.0, 'p1': 0.6, 'p2': 0.6, 'p3': 0.5})]),
    'CC_INKWASH': ('Ink Wash', 'Sumi ink washes: the picture in greys of ink on warm paper, darker at the edges',
                   [('watercolor', {'base': 1.0, 'depth': 0.0, 'p1': 0.75, 'p2': 0.85, 'p3': 0.6}),
                    ('grade', {'base': 1.0, 'depth': 0.0, 'p1': 1.1, 'p2': 0.0, 'p3': 0.15})]),
    'CC_PENCIL': ('Pencil Sketch', 'Graphite on paper: lines where the picture changes, hatching in the darks, '
                  'crossed in the darkest',
                  [('pencil', {'base': 1.0, 'depth': 0.0, 'p1': 0.7, 'p2': 0.6, 'p3': 0.6})]),
    # -- dithers and palettes
    'CC_1BIT': ('1-Bit', 'Black and white only, a Bayer dither in 2-pixel blocks for the greys, the pixels growing '
                'on the kick',
                [('palette', {'ch': 'kick', 'base': 1.0, 'depth': 0.3, 'p1': 0, 'p2': 2, 'p3': 1.0})]),
    'CC_INKPAPER': ('Ink & Paper', 'Dark ink on cream paper, dithered in 2-pixel blocks',
                    [('palette', {'ch': 'kick', 'base': 1.0, 'depth': 0.3, 'p1': 1, 'p2': 2, 'p3': 1.0})]),
    'CC_HANDHELD': ('Handheld', 'A handheld\'s four greens, dithered in 4-pixel blocks',
                    [('palette', {'ch': 'kick', 'base': 1.0, 'depth': 0.3, 'p1': 2, 'p2': 4, 'p3': 1.0})]),
    'CC_AMBER': ('Amber Terminal', 'An amber monitor\'s four levels, dithered, with its scan lines',
                 [('palette', {'ch': 'kick', 'base': 1.0, 'depth': 0.25, 'p1': 3, 'p2': 3, 'p3': 1.0}),
                  ('scanlines', {'base': 0.6, 'depth': 0.0, 'p1': 4.0, 'p2': 0.4})]),
    'CC_CGA': ('CGA', 'The PC\'s CGA palette: black, cyan, magenta and white, the nearest of them with a dither '
               'between, in 3-pixel blocks',
               [('palette', {'ch': 'kick', 'base': 1.0, 'depth': 0.3, 'p1': 4, 'p2': 3, 'p3': 1.0})]),
    'CC_CGA_WARM': ('CGA Warm', 'CGA\'s other palette: black, green, red and yellow, dithered in 3-pixel blocks',
                    [('palette', {'ch': 'kick', 'base': 1.0, 'depth': 0.3, 'p1': 5, 'p2': 3, 'p3': 1.0})]),
}
PRESETS.update(CC)
CC_GROUPS = [('Basic Grades', ['CC_WARM', 'CC_COOL', 'CC_TEALORANGE', 'CC_BLEACH', 'CC_FADED', 'CC_MATTE',
                               'CC_PUNCHY', 'CC_GOLDEN', 'CC_CODE', 'CC_ICE']),
             ('Film & Tape', ['CC_VHS', 'CC_VHS_WORN', 'CC_SUPER8', 'CC_16MM', 'CC_SILENT', 'CC_POLAROID']),
             ('Mono & False Colour', ['CC_SEPIA', 'CC_CYANOTYPE', 'CC_SILVER', 'CC_INFRARED', 'CC_THERMAL',
                                      'CC_NIGHTVISION', 'CC_DUOTONE', 'CC_GOLD']),
             ('Painterly', ['CC_OIL', 'CC_IMPASTO', 'CC_WATERCOLOR', 'CC_INKWASH', 'CC_PENCIL']),
             ('Dithers & Palettes', ['CC_1BIT', 'CC_INKPAPER', 'CC_HANDHELD', 'CC_AMBER', 'CC_CGA', 'CC_CGA_WARM'])]
# ==================================================================================================== v48
# Round 20 ("can u continue building out new color correction type presets"): 26 more, mostly in the kinds the Song
# Machines 4 page kept - the strong grades, false colour, paint, palettes - and a new Graphic kind (vfxgrades2.py's
# effects with the older ones).
CC2 = {
    # -- basic grades
    'CC_CROSSPROCESS': ('Cross Process', 'Slide film in the wrong chemicals: blue-black shadows, lime mids, pale '
                        'yellow lights, hard and saturated, harder on the kick',
                        [('tones', {'ch': 'kick', 'base': 0.75, 'depth': 0.3, 'p1': 2, 'p2': 0.45, 'p3': 1.25}),
                         ('grade', {'base': 1.0, 'depth': 0.0, 'p1': 1.12, 'p2': 1.25, 'p3': 0.0})]),
    'CC_DAYFORNIGHT': ('Day for Night', 'The old film trick, day graded to night: darker, deep blue, the colour '
                       'drained, the lights silver',
                       [('levels', {'base': 1.0, 'depth': 0.0, 'p1': -0.6, 'p2': 0.95, 'p3': 0.0,
                                    'color': [0.62, 0.78, 1.0]}),
                        ('tones', {'ch': 'bass', 'base': 0.6, 'depth': 0.25, 'p1': 3, 'p2': 0.45, 'p3': 1.1}),
                        ('grade', {'base': 1.0, 'depth': 0.0, 'p1': 1.1, 'p2': 0.65, 'p3': -0.4})]),
    'CC_NEONNOIR': ('Neon Noir', 'Night in a neon city: crushed violet blacks, magenta mids, cyan lights, harder on '
                    'the snare',
                    [('tones', {'ch': 'snare', 'base': 0.8, 'depth': 0.3, 'p1': 0, 'p2': 0.3, 'p3': 1.3}),
                     ('grade', {'base': 1.0, 'depth': 0.0, 'p1': 1.12, 'p2': 1.2, 'p3': 0.0}),
                     ('vignette', {'base': 0.35, 'depth': 0.0, 'p1': 0.5, 'p2': 0.6})]),
    'CC_VAPORWAVE': ('Vaporwave', 'A faded pastel dream: indigo shadows lifted to a haze, purple and pink mids, aqua '
                     'lights, swelling with the bass',
                     [('tones', {'ch': 'bass', 'base': 0.85, 'depth': 0.2, 'p1': 1, 'p2': 0.3, 'p3': 0.9}),
                      ('split_tone', {'base': 1.0, 'depth': 0.0, 'p1': 0.5, 'p2': 0.2, 'p3': 0.1,
                                      'color': [0.45, 0.25, 0.7]})]),
    'CC_REDACCENT': ('Red Accent', 'Black and white with only the reds left in, hard, harder on the kick',
                     [('selective', {'base': 1.0, 'depth': 0.0, 'p1': 0.03, 'p2': 0.04, 'p3': 0.0,
                                     'color': [1.0, 0.04, 0.04]}),
                      ('grade', {'ch': 'kick', 'base': 0.9, 'depth': 0.3, 'p1': 1.3, 'p2': 1.3, 'p3': 0.0})]),
    # -- film and tape
    'CC_TWOSTRIP': ('Two-Strip', 'Early colour film\'s two dyes: everything red-orange or blue-green, warm and '
                    'grainy, the frame weaving on the kick',
                    [('channel_mix', {'base': 1.0, 'depth': 0.0, 'p1': 4}),
                     ('grade', {'ch': 'bass', 'base': 0.9, 'depth': 0.2, 'p1': 1.1, 'p2': 1.15, 'p3': 0.25}),
                     ('film', {'ch': 'kick', 'base': 0.5, 'depth': 0.3, 'p1': 0.45, 'p2': 0.2, 'p3': 0.25}),
                     ('vignette', {'base': 0.4, 'depth': 0.0, 'p1': 0.5, 'p2': 0.6})]),
    'CC_EXPIRED': ('Expired Film', 'Film long past its date: faded, green in the shadows, heavy grain, warm light '
                   'leaking in from the edges and flaring on the kick',
                   [('split_tone', {'base': 1.0, 'depth': 0.0, 'p1': 0.5, 'p2': 0.4, 'p3': 0.4,
                                    'color': [0.2, 0.6, 0.35]}),
                    ('grade', {'base': 1.0, 'depth': 0.0, 'p1': 0.92, 'p2': 0.8, 'p3': 0.15,
                               'color': [1.0, 0.9, 0.95]}),
                    ('light_leak', {'ch': 'kick', 'base': 0.5, 'depth': 0.8, 'p1': 0.55, 'p2': 0.35, 'p3': 0.4,
                                    'color': [1.0, 0.45, 0.12]}),
                    ('film', {'ch': 'kick', 'base': 0.6, 'depth': 0.3, 'p1': 0.6, 'p2': 0.3, 'p3': 0.3})]),
    'CC_ANAMORPHIC': ('Anamorphic', 'The wide cinema look: bars top and bottom, long blue streaks off the lights on '
                      'the snare, teal shadows and warm lights, a soft halation',
                      [('letterbox', {'base': 1.0, 'depth': 0.0, 'p1': 1.0, 'p2': 0.0}),
                       ('streaks', {'ch': 'snare', 'base': 0.4, 'depth': 0.6, 'p1': 1.2, 'p2': 0.0, 'p3': 0.0}),
                       ('split_tone', {'base': 1.0, 'depth': 0.0, 'p1': 0.45, 'p2': 0.5, 'p3': 0.05,
                                       'color': TEAL}),
                       ('grade', {'base': 1.0, 'depth': 0.0, 'p1': 1.1, 'p2': 1.05, 'p3': 0.15})]),
    # -- mono and false colour
    'CC_XRAY': ('X-Ray', 'A radiograph: cold blue-greys to bone white, every edge glowing a little, a little grain',
                [('tones', {'ch': 'kick', 'base': 1.0, 'depth': 0.0, 'p1': 4, 'p2': 0.0, 'p3': 1.2}),
                 ('edges', {'base': 0.3, 'depth': 0.0, 'p1': 0.6, 'color': [0.45, 0.75, 1.0]}),
                 ('film', {'base': 0.5, 'depth': 0.0, 'p1': 0.35, 'p2': 0.0, 'p3': 0.0}),
                 ('vignette', {'base': 0.45, 'depth': 0.0, 'p1': 0.45, 'p2': 0.75})]),
    'CC_BLACKLIGHT': ('Blacklight', 'Under a blacklight: ultraviolet darks, violet mids, the lights fluorescent '
                      'green, pumping on the kick',
                      [('tones', {'ch': 'kick', 'base': 0.85, 'depth': 0.3, 'p1': 5, 'p2': 0.2, 'p3': 1.2})]),
    'CC_HEATMAP': ('Heatmap', 'A scientific heatmap: the brightness from cold blue through cyan, green and yellow to '
                   'hot red',
                   [('tones', {'ch': 'bass', 'base': 1.0, 'depth': 0.0, 'p1': 6, 'p2': 0.0, 'p3': 1.0})]),
    'CC_HOLOFOIL': ('Holo Foil', 'A holographic foil: the colour running through the rainbow with the light and '
                    'across the frame, a sheen sweeping over it, brighter on the snare',
                    [('iridescent', {'ch': 'snare', 'base': 0.8, 'depth': 0.3, 'p1': 0.6, 'p2': 0.6, 'p3': 0.5})]),
    # -- painterly
    'CC_CHALK': ('Chalk on Black', 'Chalk on a blackboard: the picture\'s edges in broken chalk lines, its light '
                 'smudged in, the board\'s dust',
                 [('lines', {'base': 1.0, 'depth': 0.0, 'p1': 1, 'p2': 0.6, 'p3': 0.2})]),
    'CC_POINTILLISM': ('Pointillism', 'Dabs of rich colour on paper, two layers of them, each the picture\'s colour '
                       'where it sits',
                       [('dots', {'base': 1.0, 'depth': 0.0, 'p1': 11, 'p2': 0.4, 'p3': 0.15})]),
    # -- dithers and palettes
    'CC_FANTASY': ('Fantasy Console', 'A fantasy console\'s sixteen colours, the nearest of them with a dither, '
                   'in 4-pixel blocks growing on the kick',
                   [('palette16', {'ch': 'kick', 'base': 1.0, 'depth': 0.3, 'p1': 0, 'p2': 4, 'p3': 0.8})]),
    'CC_HOMECOMPUTER': ('Home Computer', 'An 8-bit home computer\'s sixteen colours in its wide pixels, dithered, '
                        'with scan lines',
                        [('palette16', {'ch': 'kick', 'base': 1.0, 'depth': 0.3, 'p1': 1, 'p2': 3, 'p3': 0.8}),
                         ('scanlines', {'base': 0.4, 'depth': 0.0, 'p1': 3.0, 'p2': 0.3})]),
    'CC_EGA': ('EGA', 'The PC\'s EGA sixteen, the nearest of them with a dither, in 3-pixel blocks',
               [('palette16', {'ch': 'kick', 'base': 1.0, 'depth': 0.3, 'p1': 2, 'p2': 3, 'p3': 0.9})]),
    'CC_TELETEXT': ('Teletext', 'Teletext\'s eight colours in big blocks, no dither, as a page on an old TV',
                    [('palette16', {'ch': 'kick', 'base': 1.0, 'depth': 0.2, 'p1': 3, 'p2': 9, 'p3': 0.0}),
                     ('scanlines', {'base': 0.35, 'depth': 0.0, 'p1': 3.0, 'p2': 0.25})]),
    # -- graphic
    'CC_STAINEDGLASS': ('Stained Glass', 'The picture as a stained-glass window: cells of rich glass lit from '
                        'behind, rippled, in dark lead',
                        [('stained_glass', {'base': 1.0, 'depth': 0.0, 'p1': 30, 'p2': 0.5, 'p3': 0.6})]),
    'CC_MOSAIC': ('Mosaic', 'Square tiles in grout, each a flat colour with a bevel catching the light, growing on '
                  'the kick',
                  [('tiles', {'ch': 'kick', 'base': 1.0, 'depth': 0.25, 'p1': 0, 'p2': 16, 'p3': 0.4})]),
    'CC_LEDWALL': ('LED Wall', 'The picture on a wall of round LEDs, rich and glowing on black, growing on the kick',
                   [('tiles', {'ch': 'kick', 'base': 1.0, 'depth': 0.25, 'p1': 1, 'p2': 10, 'p3': 0.4})]),
    'CC_ENGRAVING': ('Engraving', 'A banknote\'s engraving: lines thickening in the dark and bending with the '
                     'shapes, crossed in the darkest, in dark green ink on paper',
                     [('engrave', {'base': 1.0, 'depth': 0.0, 'p1': 9, 'p2': 1.2, 'p3': 0.6,
                                   'color': [0.05, 0.13, 0.08]})]),
    'CC_CELSHADE': ('Cel Shade', 'A cartoon\'s cels: three flat bands of tone, bold outlines, richer colour',
                    [('cel', {'base': 1.0, 'depth': 0.0, 'p1': 3, 'p2': 0.7, 'p3': 1.5})]),
    'CC_POPART': ('Pop Art', 'A comic printed in dots: cyan, magenta, yellow and black screens on white, black '
                  'outlines',
                  [('popart', {'base': 1.0, 'depth': 0.0, 'p1': 9, 'p2': 0.6, 'p3': 1.6})]),
    'CC_BLUEPRINT': ('Blueprint', 'The picture\'s edges in white on blueprint blue, on its grid',
                     [('lines', {'base': 1.0, 'depth': 0.0, 'p1': 0, 'p2': 0.6, 'p3': 0.3})]),
    'CC_NEONLINES': ('Neon Lines', 'Only the picture\'s edges, as cyan neon on black, glowing harder on the kick',
                     [('lines', {'base': 1.0, 'depth': 0.0, 'p1': 2, 'p2': 0.65, 'p3': 0.15,
                                 'color': [0.2, 0.9, 1.0]}),
                      ('glow', {'ch': 'kick', 'base': 0.1, 'depth': 0.4, 'p1': 0.6})]),
}
CC.update(CC2)
PRESETS.update(CC2)
for _t, _ks in CC_GROUPS:
    _ks += {'Basic Grades': ['CC_CROSSPROCESS', 'CC_DAYFORNIGHT', 'CC_NEONNOIR', 'CC_VAPORWAVE', 'CC_REDACCENT'],
            'Film & Tape': ['CC_TWOSTRIP', 'CC_EXPIRED', 'CC_ANAMORPHIC'],
            'Mono & False Colour': ['CC_XRAY', 'CC_BLACKLIGHT', 'CC_HEATMAP', 'CC_HOLOFOIL'],
            'Painterly': ['CC_CHALK', 'CC_POINTILLISM'],
            'Dithers & Palettes': ['CC_FANTASY', 'CC_HOMECOMPUTER', 'CC_EGA', 'CC_TELETEXT']}.get(_t, [])
CC_GROUPS.append(('Graphic', ['CC_STAINEDGLASS', 'CC_MOSAIC', 'CC_LEDWALL', 'CC_ENGRAVING', 'CC_CELSHADE',
                              'CC_POPART', 'CC_BLUEPRINT', 'CC_NEONLINES']))
# ==================================================================================================== v49
# Round 21 ("for the CCs this time can u try to do some CRT stuff"): 17 Color Corrections of the cathode-ray tube - the
# tubes, the signals and the one-colour screens (vfxcrt.py's effects with the older ones) - and X-Ray rebuilt as a
# radiograph ("could we make this look more like an xray?").
CC3 = {
    'CC_TRINITRON': ('Trinitron', 'A Trinitron\'s aperture grille: fine unbroken red, green and blue stripes, the '
                     'beam\'s lines blooming where it is bright, a soft glow in the glass on the kick, the glass '
                     'nearly flat',
                     [('grade', {'base': 1.0, 'depth': 0.0, 'p1': 1.08, 'p2': 1.15, 'p3': 0.0}),
                      ('crt_beam', {'base': 1.0, 'depth': 0.0, 'p1': 3.0, 'p2': 0.6, 'p3': 0.0}),
                      ('crt_mask', {'base': 1.0, 'depth': 0.0, 'p1': 0, 'p2': 3.0, 'p3': 0.65}),
                      ('crt_glow', {'ch': 'kick', 'base': 0.6, 'depth': 0.4, 'p1': 0.5, 'p2': 0.3, 'p3': 0.1}),
                      ('crt_screen', {'base': 1.0, 'depth': 0.0, 'p1': 0.12, 'p2': 0.25, 'p3': 0.3})]),
    'CC_ARCADE': ('Arcade Cabinet', 'An arcade monitor: big slots of phosphor, fat scan lines, rich colour glowing in '
                  'the glass and flaring on the kick, a bulging tube in its bezel with a light reflected on it',
                  [('grade', {'base': 1.0, 'depth': 0.0, 'p1': 1.15, 'p2': 1.35, 'p3': 0.05}),
                   ('crt_beam', {'base': 1.0, 'depth': 0.0, 'p1': 4.5, 'p2': 0.8, 'p3': 0.0}),
                   ('crt_mask', {'base': 1.0, 'depth': 0.0, 'p1': 1, 'p2': 5.0, 'p3': 0.7}),
                   ('crt_glow', {'ch': 'kick', 'base': 0.7, 'depth': 0.5, 'p1': 0.8, 'p2': 0.4, 'p3': 0.25}),
                   ('crt_screen', {'base': 1.0, 'depth': 0.0, 'p1': 0.55, 'p2': 0.5, 'p3': 0.45})]),
    'CC_LIVINGROOM': ('Living Room TV', 'The family TV: a shadow mask\'s dots, the colour soft and bleeding from the '
                      'aerial lead, warm, a band rolling up the screen, a rounded tube with the lamp reflected in it',
                      [('grade', {'base': 1.0, 'depth': 0.0, 'p1': 1.0, 'p2': 1.1, 'p3': 0.2}),
                       ('crt_signal', {'base': 1.0, 'depth': 0.0, 'p1': 0.45, 'p2': 0.35, 'p3': 0.2}),
                       ('crt_beam', {'base': 1.0, 'depth': 0.0, 'p1': 3.5, 'p2': 0.5, 'p3': 0.15}),
                       ('crt_mask', {'base': 1.0, 'depth': 0.0, 'p1': 2, 'p2': 3.5, 'p3': 0.55}),
                       ('crt_glow', {'ch': 'kick', 'base': 0.5, 'depth': 0.3, 'p1': 0.5, 'p2': 0.5, 'p3': 0.2}),
                       ('crt_screen', {'base': 1.0, 'depth': 0.0, 'p1': 0.45, 'p2': 0.6, 'p3': 0.7}),
                       ('vignette', {'base': 0.35, 'depth': 0.0, 'p1': 0.5, 'p2': 0.6})]),
    'CC_COMPOSITE': ('Composite Video', 'A composite signal on a tube: the colour smeared and lagging right, every '
                     'edge ringing, a rainbow of dot crawl along them, more on the snare',
                     [('crt_signal', {'ch': 'snare', 'base': 0.8, 'depth': 0.3, 'p1': 0.8, 'p2': 0.6, 'p3': 0.6}),
                      ('crt_beam', {'base': 1.0, 'depth': 0.0, 'p1': 3.0, 'p2': 0.4, 'p3': 0.0}),
                      ('crt_mask', {'base': 1.0, 'depth': 0.0, 'p1': 2, 'p2': 3.0, 'p3': 0.4}),
                      ('crt_screen', {'base': 1.0, 'depth': 0.0, 'p1': 0.2, 'p2': 0.3, 'p3': 0.2})]),
    'CC_BADRECEPTION': ('Bad Reception', 'A picture off a bent aerial: snow, a ghost to the right, the vertical hold '
                        'slipping and the lines wavering on the kick, the colour bleeding',
                        [('crt_rf', {'ch': 'kick', 'base': 0.6, 'depth': 0.6, 'p1': 0.6, 'p2': 0.5, 'p3': 0.25}),
                         ('crt_signal', {'base': 1.0, 'depth': 0.0, 'p1': 0.6, 'p2': 0.4, 'p3': 0.3}),
                         ('crt_beam', {'base': 1.0, 'depth': 0.0, 'p1': 3.5, 'p2': 0.4, 'p3': 0.1}),
                         ('crt_screen', {'base': 1.0, 'depth': 0.0, 'p1': 0.35, 'p2': 0.5, 'p3': 0.3})]),
    'CC_DEGAUSS': ('Degauss', 'A tube being degaussed on every bar\'s downbeat: the colour swirling in rainbows, the '
                   'picture wobbling and humming, then settling, under a slot mask and scan lines',
                   [('crt_degauss', {'ch': 'bar_pulse', 'base': 0.0, 'depth': 1.0, 'p1': 0.6, 'p2': 0.8, 'p3': 0.5}),
                    ('crt_beam', {'base': 1.0, 'depth': 0.0, 'p1': 3.5, 'p2': 0.6, 'p3': 0.0}),
                    ('crt_mask', {'base': 1.0, 'depth': 0.0, 'p1': 1, 'p2': 4.0, 'p3': 0.55}),
                    ('crt_glow', {'ch': 'kick', 'base': 0.5, 'depth': 0.3, 'p1': 0.5, 'p2': 0.4, 'p3': 0.15}),
                    ('crt_screen', {'base': 1.0, 'depth': 0.0, 'p1': 0.4, 'p2': 0.45, 'p3': 0.35})]),
    'CC_50STV': ('50s Television', 'A black and white set from the fifties: blue-white phosphor, a round-cornered '
                 'bulging tube, a little snow and the hold slipping on the kick, a band rolling up, dark edges',
                 [('crt_mono', {'base': 1.0, 'depth': 0.0, 'p1': 2, 'p2': 1.15, 'p3': 0.35}),
                  ('crt_rf', {'ch': 'kick', 'base': 0.35, 'depth': 0.3, 'p1': 0.35, 'p2': 0.25, 'p3': 0.1}),
                  ('crt_beam', {'base': 1.0, 'depth': 0.0, 'p1': 4.0, 'p2': 0.5, 'p3': 0.4}),
                  ('crt_glow', {'base': 0.6, 'depth': 0.0, 'p1': 0.6, 'p2': 0.5, 'p3': 0.0}),
                  ('crt_screen', {'base': 1.0, 'depth': 0.0, 'p1': 0.7, 'p2': 1.0, 'p3': 0.5}),
                  ('vignette', {'base': 0.5, 'depth': 0.0, 'p1': 0.5, 'p2': 0.7})]),
    'CC_GREENTERMINAL': ('Green Terminal', 'A green-screen terminal: P1 green phosphor glowing round the bright parts, '
                         'its scan lines, a curved tube, the glow swelling on the kick',
                         [('crt_mono', {'base': 1.0, 'depth': 0.0, 'p1': 0, 'p2': 1.3, 'p3': 0.5}),
                          ('crt_beam', {'base': 1.0, 'depth': 0.0, 'p1': 3.5, 'p2': 0.6, 'p3': 0.1}),
                          ('crt_glow', {'ch': 'kick', 'base': 0.6, 'depth': 0.4, 'p1': 0.9, 'p2': 0.4, 'p3': 0.0}),
                          ('crt_screen', {'base': 1.0, 'depth': 0.0, 'p1': 0.35, 'p2': 0.4, 'p3': 0.25})]),
    'CC_MACCLASSIC': ('Mac Classic', 'A little black and white Mac: one bit, dithered in 2-pixel blocks, paper white '
                      'with a soft glow, on a small curved screen',
                      [('palette', {'ch': 'kick', 'base': 1.0, 'depth': 0.2, 'p1': 0, 'p2': 2, 'p3': 1.0}),
                       ('crt_mono', {'base': 1.0, 'depth': 0.0, 'p1': 4, 'p2': 1.0, 'p3': 0.15}),
                       ('crt_glow', {'base': 0.5, 'depth': 0.0, 'p1': 0.3, 'p2': 0.2, 'p3': 0.0}),
                       ('crt_screen', {'base': 1.0, 'depth': 0.0, 'p1': 0.2, 'p2': 0.35, 'p3': 0.35})]),
    'CC_VECTOR': ('Vector Monitor', 'An arcade vector screen: only the picture\'s edges, drawn by the beam in bright '
                  'pale-green lines on black, glowing harder on the kick, on curved glass',
                  [('lines', {'base': 1.0, 'depth': 0.0, 'p1': 2, 'p2': 0.55, 'p3': 0.0, 'color': [0.45, 1.0, 0.6]}),
                   ('crt_glow', {'ch': 'kick', 'base': 0.6, 'depth': 0.4, 'p1': 0.6, 'p2': 0.3, 'p3': 0.0}),
                   ('crt_screen', {'base': 1.0, 'depth': 0.0, 'p1': 0.25, 'p2': 0.4, 'p3': 0.3})]),
    'CC_PROJECTIONTV': ('Projection TV', 'A big-screen rear projection TV: three tubes out of convergence, a soft '
                        'glowing picture with lifted blacks, fat lines, a hot spot in the middle',
                        [('levels', {'base': 1.0, 'depth': 0.0, 'p1': -0.2, 'p2': 1.1, 'p3': 0.035}),
                         ('crt_beam', {'base': 1.0, 'depth': 0.0, 'p1': 6.0, 'p2': 0.6, 'p3': 0.2}),
                         ('crt_glow', {'ch': 'kick', 'base': 0.8, 'depth': 0.3, 'p1': 0.8, 'p2': 0.8, 'p3': 0.9}),
                         ('vignette', {'base': 0.6, 'depth': 0.0, 'p1': 0.6, 'p2': 0.6}),
                         ('crt_screen', {'base': 1.0, 'depth': 0.0, 'p1': 0.05, 'p2': 0.15, 'p3': 0.2})]),
    'CC_CCTV': ('CCTV', 'A security monitor: grey-white phosphor, interlaced lines with a band rolling through, snow '
                'and the hold jumping on the kick, a small curved tube',
                [('crt_mono', {'base': 1.0, 'depth': 0.0, 'p1': 2, 'p2': 1.2, 'p3': 0.2}),
                 ('crt_rf', {'ch': 'kick', 'base': 0.3, 'depth': 0.5, 'p1': 0.35, 'p2': 0.1, 'p3': 0.15}),
                 ('crt_beam', {'base': 1.0, 'depth': 0.0, 'p1': 3.0, 'p2': 0.3, 'p3': 0.35}),
                 ('crt_screen', {'base': 1.0, 'depth': 0.0, 'p1': 0.3, 'p2': 0.35, 'p3': 0.15}),
                 ('vignette', {'base': 0.4, 'depth': 0.0, 'p1': 0.5, 'p2': 0.6})]),
    'CC_16BIT': ('16-Bit Console', 'A 16-bit console on a TV: fewer colour levels, the composite signal blending them, '
                 'fat scan lines and a slot mask, a rounded tube',
                 [('posterize', {'base': 1.0, 'depth': 0.0, 'p1': 8}),
                  ('crt_signal', {'base': 1.0, 'depth': 0.0, 'p1': 0.5, 'p2': 0.3, 'p3': 0.25}),
                  ('crt_beam', {'base': 1.0, 'depth': 0.0, 'p1': 4.0, 'p2': 0.7, 'p3': 0.0}),
                  ('crt_mask', {'base': 1.0, 'depth': 0.0, 'p1': 1, 'p2': 4.0, 'p3': 0.5}),
                  ('crt_screen', {'base': 1.0, 'depth': 0.0, 'p1': 0.3, 'p2': 0.4, 'p3': 0.3})]),
    'CC_BROADCAST': ('Broadcast Monitor', 'A studio\'s broadcast monitor: a fine grille, fine faint lines, true colour '
                     'and a little glow - the clean tube',
                     [('crt_beam', {'base': 1.0, 'depth': 0.0, 'p1': 2.5, 'p2': 0.4, 'p3': 0.0}),
                      ('crt_mask', {'base': 1.0, 'depth': 0.0, 'p1': 0, 'p2': 2.2, 'p3': 0.35}),
                      ('crt_glow', {'base': 0.6, 'depth': 0.0, 'p1': 0.25, 'p2': 0.2, 'p3': 0.05}),
                      ('crt_screen', {'base': 1.0, 'depth': 0.0, 'p1': 0.1, 'p2': 0.2, 'p3': 0.15})]),
    'CC_NEONCRT': ('Neon CRT', 'Synthwave on a tube: violet, magenta and cyan tones, big slots of phosphor, fat lines '
                   'glowing hard on the kick, a bulging screen',
                   [('tones', {'base': 0.85, 'depth': 0.0, 'p1': 0, 'p2': 0.35, 'p3': 1.2}),
                    ('crt_beam', {'base': 1.0, 'depth': 0.0, 'p1': 4.0, 'p2': 0.8, 'p3': 0.0}),
                    ('crt_mask', {'base': 1.0, 'depth': 0.0, 'p1': 1, 'p2': 4.5, 'p3': 0.6}),
                    ('crt_glow', {'ch': 'kick', 'base': 0.8, 'depth': 0.5, 'p1': 1.0, 'p2': 0.5, 'p3': 0.2}),
                    ('crt_screen', {'base': 1.0, 'depth': 0.0, 'p1': 0.4, 'p2': 0.45, 'p3': 0.35})]),
    'CC_VERTHOLD': ('Vertical Hold', 'A set whose vertical hold has gone: the picture jumping up a third of the screen '
                    'on every kick with the black bar between frames showing, the lines wavering, under dots and lines',
                    [('crt_rf', {'ch': 'kick', 'base': 0.0, 'depth': 1.0, 'p1': 0.2, 'p2': 0.15, 'p3': 1.0}),
                     ('crt_beam', {'base': 1.0, 'depth': 0.0, 'p1': 3.5, 'p2': 0.5, 'p3': 0.1}),
                     ('crt_mask', {'base': 1.0, 'depth': 0.0, 'p1': 2, 'p2': 3.5, 'p3': 0.45}),
                     ('crt_screen', {'base': 1.0, 'depth': 0.0, 'p1': 0.35, 'p2': 0.45, 'p3': 0.3})]),
    'CC_OFFICEVGA': ('Office Monitor', 'A beige office monitor: cool blue-white, a fine shadow mask, no scan lines to '
                     'speak of, the office lights reflected on its glass',
                     [('grade', {'base': 1.0, 'depth': 0.0, 'p1': 1.05, 'p2': 0.9, 'p3': -0.45}),
                      ('crt_mask', {'base': 1.0, 'depth': 0.0, 'p1': 2, 'p2': 2.0, 'p3': 0.3}),
                      ('crt_glow', {'base': 0.5, 'depth': 0.0, 'p1': 0.2, 'p2': 0.2, 'p3': 0.1}),
                      ('crt_screen', {'base': 1.0, 'depth': 0.0, 'p1': 0.08, 'p2': 0.15, 'p3': 0.5})]),
    # (X-Ray rebuilt: a radiograph, not a tint)
    'CC_XRAY': ('X-Ray', 'A radiograph on a lightbox: everything see-through, its edges and fine detail bright as '
                'bone, its mass a soft grey haze, the background black, grain, the lightbox brighter in the middle',
                [('xray', {'base': 1.0, 'depth': 0.0, 'p1': 0.9, 'p2': 0.5, 'p3': 0.4, 'color': [0.86, 0.95, 1.0]}),
                 ('glow', {'ch': 'kick', 'base': 0.1, 'depth': 0.25, 'p1': 0.4})]),
}
CC.update(CC3)
PRESETS.update(CC3)
CC_GROUPS.append(('CRT', ['CC_TRINITRON', 'CC_ARCADE', 'CC_LIVINGROOM', 'CC_COMPOSITE', 'CC_BADRECEPTION', 'CC_DEGAUSS',
                          'CC_50STV', 'CC_GREENTERMINAL', 'CC_MACCLASSIC', 'CC_VECTOR', 'CC_PROJECTIONTV', 'CC_CCTV',
                          'CC_16BIT', 'CC_BROADCAST', 'CC_NEONCRT', 'CC_VERTHOLD', 'CC_OFFICEVGA']))
# ==================================================================================================== v50
# Round 22 (all 17 CRT corrections kept; asked what next, the user picked "screens and glitches"): 15 Color Corrections
# of the screens after the tube - LCD, e-paper, plasma, LED boards, a cracked panel - and of digital glitches - JPEG,
# datamosh, bit crush, pixel sort, a corrupt file (vfxscreens.py's effects with the older ones), in two new kinds.
EINK_PAPER = [0.86, 0.85, 0.80]
CC4 = {
    # -- screens
    'CC_LAPTOP': ('Laptop LCD', 'A cheap laptop panel seen from a little low: each pixel three stripes of red, green '
                  'and blue in a black matrix, washed out toward the bottom and dark toward the top, the backlight '
                  'bleeding in at the edges, a cool cast, washing further on the kick',
                  [('grade', {'base': 1.0, 'depth': 0.0, 'p1': 0.94, 'p2': 0.9, 'p3': -0.3}),
                   ('lcd', {'ch': 'kick', 'base': 1.0, 'depth': 0.35, 'p1': 4.0, 'p2': 0.6, 'p3': 0.5})]),
    'CC_EINK': ('E-Ink', 'An e-reader\'s paper: four greys of ink on a grey-white page, dithered, the screen '
                'refreshing on every bar\'s downbeat - a flash of black and its negative before the new picture '
                'settles',
                [('eink', {'ch': 'bar_pulse', 'base': 1.0, 'depth': 1.0, 'p1': 4, 'p2': 0, 'p3': 0.0,
                           'color': EINK_PAPER})]),
    'CC_EINKSKETCH': ('E-Ink Sketch', 'The bright parts drawn as ink on an e-reader\'s page - lines of light as pencil '
                      'on paper - four greys, dithered, refreshing on every bar\'s downbeat',
                      [('eink', {'ch': 'bar_pulse', 'base': 1.0, 'depth': 1.0, 'p1': 4, 'p2': 1, 'p3': 0.0,
                                 'color': [0.9, 0.89, 0.85]})]),
    'CC_EPAPERCOLOUR': ('Colour E-Paper', 'A colour e-paper panel: eight greys of ink under muted colour on a warm '
                        'page, dithered, refreshing on every bar\'s downbeat',
                        [('eink', {'ch': 'bar_pulse', 'base': 1.0, 'depth': 1.0, 'p1': 8, 'p2': 0, 'p3': 0.75,
                                   'color': [0.88, 0.85, 0.77]})]),
    'CC_PLASMATV': ('Plasma TV', 'A big plasma set: rich, saturated colour in cells between black ribs, the dither '
                    'crawling in the dark greys, the cells glowing, flaring on the kick',
                    [('grade', {'base': 1.0, 'depth': 0.0, 'p1': 1.1, 'p2': 1.2, 'p3': 0.08}),
                     ('plasma_panel', {'base': 1.0, 'depth': 0.0, 'p1': 5.0, 'p2': 0.5, 'p3': 0.45}),
                     ('glow', {'ch': 'kick', 'base': 0.1, 'depth': 0.35, 'p1': 0.5})]),
    'CC_STADIUM': ('Stadium Screen', 'A stadium\'s LED board: every pixel a cluster of little red, green and blue '
                   'lights on black, the refresh rolling through as a camera sees it, blooming on the kick',
                   [('led_board', {'base': 1.0, 'depth': 0.0, 'p1': 9.0, 'p2': 0, 'p3': 0.45}),
                    ('glow', {'ch': 'kick', 'base': 0.15, 'depth': 0.45, 'p1': 0.6})]),
    'CC_LEDSIGN': ('LED Sign', 'A one-colour dot-matrix sign: the picture in big amber dots on black, glowing, the '
                   'refresh flickering through, brighter on the kick',
                   [('led_board', {'ch': 'kick', 'base': 1.0, 'depth': 0.2, 'p1': 12.0, 'p2': 1, 'p3': 0.2,
                                   'color': [1.0, 0.5, 0.08]}),
                    ('glow', {'ch': 'kick', 'base': 0.2, 'depth': 0.35, 'p1': 0.6})]),
    'CC_CRACKED': ('Cracked Screen', 'A dropped phone: a web of cracks round the impact, the shards each a little '
                   'out of line, the liquid crystal bleeding black with a rainbow at its edge - spreading on the '
                   'kick - and a few columns of pixels stuck on',
                   [('cracked', {'ch': 'kick', 'base': 1.0, 'depth': 0.6, 'p1': 0.65, 'p2': 0.5, 'p3': 0.5}),
                    ('lcd', {'base': 1.0, 'depth': 0.0, 'p1': 3.0, 'p2': 0.35, 'p3': 0.15})]),
    # -- glitches
    'CC_JPEG': ('Overcompressed', 'A picture saved far too small: smooth blocks, the colour in bigger blocks, the '
                'greys in steps, mosquito noise round the edges - worse on the kick',
                [('jpeg', {'ch': 'kick', 'base': 1.0, 'depth': 0.6, 'p1': 0.4, 'p2': 12.0, 'p3': 0.6})]),
    'CC_DEEPFRIED': ('Deep Fried', 'A meme saved a hundred times: the saturation and contrast blown, crushed to blocks '
                     'and mosquito noise, glowing harder in the drop',
                     [('grade', {'base': 1.0, 'depth': 0.0, 'p1': 1.45, 'p2': 2.1, 'p3': 0.35}),
                      ('jpeg', {'ch': 'kick', 'base': 1.0, 'depth': 0.8, 'p1': 0.15, 'p2': 10.0, 'p3': 1.0}),
                      ('glow', {'ch': 'drop', 'base': 0.3, 'depth': 0.5, 'p1': 0.7})]),
    'CC_DATAMOSH': ('Datamosh', 'The keyframe lost on every kick: blocks of the picture dragged along a motion field '
                    'and smeared, the colours slipping apart, settling between the hits, a little compressed',
                    [('datamosh', {'ch': 'kick', 'base': 0.0, 'depth': 1.0, 'p1': 0.5, 'p2': 32.0, 'p3': 0.5}),
                     ('jpeg', {'base': 0.6, 'depth': 0.0, 'p1': 0.55, 'p2': 16.0, 'p3': 0.3})]),
    'CC_BITCRUSH': ('Bit Crush', 'The colour crushed to two bits a channel and dithered, each row\'s samples held - '
                    'longer on the kick',
                    [('bitcrush', {'ch': 'kick', 'base': 1.0, 'depth': 0.6, 'p1': 2.0, 'p2': 6.0, 'p3': 0.8})]),
    'CC_PIXELSORT': ('Pixel Sort', 'The bright runs of the picture sorted out into streaks hanging off them, longer '
                     'on the kick',
                     [('pixel_sort', {'ch': 'kick', 'base': 1.0, 'depth': 0.6, 'p1': 0.6, 'p2': 0.16, 'p3': 0})]),
    'CC_CORRUPT': ('Corrupt File', 'A damaged video file: blocks breaking on the snare - stuck, copied from elsewhere, '
                   'their channels swapped - rows smearing out, slices jumping on the kick',
                   [('corrupt', {'ch': 'snare', 'base': 0.0, 'depth': 1.0, 'p1': 24.0, 'p2': 0.35, 'p3': 0.3}),
                    ('glitch', {'ch': 'kick', 'base': 0.0, 'depth': 0.6, 'p1': 24, 'p2': 0.4, 'p3': 0.5})]),
    'CC_GLITCHPOP': ('Glitch Pop', 'Clean glitch: the colours split on the kick, slices jumping on the snare, the '
                     'colour punchy and posterized',
                     [('grade', {'base': 1.0, 'depth': 0.0, 'p1': 1.12, 'p2': 1.3, 'p3': 0.0}),
                      ('posterize', {'base': 1.0, 'depth': 0.0, 'p1': 10}),
                      ('rgb_split', {'ch': 'kick', 'base': 0.1, 'depth': 0.6, 'p1': 0.5, 'p2': 0.0}),
                      ('glitch', {'ch': 'snare', 'base': 0.0, 'depth': 0.8, 'p1': 30, 'p2': 0.5, 'p3': 0.6})]),
}
CC.update(CC4)
PRESETS.update(CC4)
CC_GROUPS.append(('Screens', ['CC_LAPTOP', 'CC_EINK', 'CC_EINKSKETCH', 'CC_EPAPERCOLOUR', 'CC_PLASMATV', 'CC_STADIUM',
                              'CC_LEDSIGN', 'CC_CRACKED']))
CC_GROUPS.append(('Glitches', ['CC_JPEG', 'CC_DEEPFRIED', 'CC_DATAMOSH', 'CC_BITCRUSH', 'CC_PIXELSORT', 'CC_CORRUPT',
                               'CC_GLITCHPOP']))
# (v50: three screen-effect chains for the Modular remixes - the favourites through the new screens and glitches)
PRESETS.update({
    'MOSH_BAR': ('Mosh the Bar', 'v50: a big datamosh on every bar\'s downbeat - the picture dragged and smeared into '
                 'the next bar - and a small one on every kick',
                 [('datamosh', {'ch': 'bar_pulse', 'base': 0.0, 'depth': 1.6, 'p1': 0.6, 'p2': 40.0, 'p3': 0.6}),
                  ('datamosh', {'ch': 'kick', 'base': 0.0, 'depth': 0.45, 'p1': 0.35, 'p2': 24.0, 'p3': 0.3})]),
    'SORT_HITS': ('Sorted Hits', 'v50: the bright runs sorted into long streaks hanging off them, longer on every '
                  'kick',
                  [('pixel_sort', {'ch': 'kick', 'base': 1.0, 'depth': 0.8, 'p1': 0.66, 'p2': 0.16, 'p3': 0})]),
    'EINK_DRAW': ('E-Ink Drawing', 'v50: the bright parts drawn as ink on an e-reader\'s page, four greys, the page '
                  'refreshing on every bar\'s downbeat',
                  [('eink', {'ch': 'bar_pulse', 'base': 1.0, 'depth': 1.0, 'p1': 4, 'p2': 1, 'p3': 0.0,
                             'color': [0.9, 0.89, 0.85]})]),
})
ORDER += ['MOSH_BAR', 'SORT_HITS', 'EINK_DRAW']
# ==================================================================================================== v51
# Round 23 (the Modular 1 page kept the screens and glitches but Colour E-Paper and Cracked Screen; Pixel Sort: "sick"):
# 15 Color Corrections of the picture as codes and signals - text, stereo, video fields, a camera's sensor and shutter,
# a scanner, a LiDAR, a hologram, a lost packet (vfxcodes.py's effects) - and four more Pixel Sorts, in a new kind.
CC5 = {
    'CC_ASCII': ('ASCII', 'The picture redrawn in text: each cell a character as dense as it is bright - a space, '
                 'dots, dashes, stars, hashes, blocks - in pale green on black, the characters bolder on the kick',
                 [('ascii', {'ch': 'kick', 'base': 1.0, 'depth': 0.5, 'p1': 8.0, 'p2': 0, 'p3': 0.4,
                             'color': [0.78, 1.0, 0.84]})]),
    'CC_ASCIICOLOUR': ('ASCII Colour', 'The picture as text in its own colours, each cell a character as dense as it '
                       'is bright, bolder and glowing on the kick',
                       [('ascii', {'ch': 'kick', 'base': 1.0, 'depth': 0.5, 'p1': 7.0, 'p2': 1, 'p3': 0.35}),
                        ('glow', {'ch': 'kick', 'base': 0.15, 'depth': 0.3, 'p1': 0.5})]),
    'CC_MATRIXCODE': ('Matrix Code', 'The picture as falling code: green signs flickering in every cell, as bright '
                      'as the picture there, glowing, bolder on the kick',
                      [('ascii', {'ch': 'kick', 'base': 1.0, 'depth': 0.5, 'p1': 9.0, 'p2': 2, 'p3': 0.5}),
                       ('glow', {'ch': 'kick', 'base': 0.2, 'depth': 0.35, 'p1': 0.6})]),
    'CC_ANAGLYPH': ('Anaglyph 3D', 'Red-cyan stereo for the glasses: the two eyes\' pictures pushed apart, the bright '
                    'parts nearer, jumping wider on the kick',
                    [('anaglyph', {'ch': 'kick', 'base': 1.0, 'depth': 0.8, 'p1': 9.0, 'p2': 0.6, 'p3': 0.6})]),
    'CC_INTERLACED': ('Interlaced', 'A video field\'s lines: every other line combed sideways in ragged runs on the '
                      'kick, the fields bobbing, the lines between darker',
                      [('interlace', {'ch': 'kick', 'base': 0.25, 'depth': 1.2, 'p1': 16.0, 'p2': 0.35, 'p3': 0.5})]),
    'CC_ROLLING': ('Rolling Shutter', 'A phone filming the screen: the picture leaning and wobbling like jelly on '
                   'every kick, the bass swaying it',
                   [('rolling_shutter', {'ch': 'kick', 'base': 0.0, 'depth': 1.0, 'p1': 0.45, 'p2': 0.45,
                                         'p3': 3.0}),
                    ('rolling_shutter', {'ch': 'bass', 'base': 0.0, 'depth': 0.4, 'p1': 0.0, 'p2': 0.5,
                                         'p3': 1.2})]),
    'CC_BAYER': ('Camera Sensor', 'The raw sensor: every pixel only one of red, green or blue in the Bayer pattern, '
                 'half demosaiced, the noise crawling in the darks',
                 [('bayer', {'base': 1.0, 'depth': 0.0, 'p1': 3.0, 'p2': 0.6, 'p3': 0.5})]),
    'CC_LIDAR': ('LiDAR', 'A laser scanner\'s point cloud: dots along scan lines coloured by depth - far blue to near '
                 'red - a sweep running down the frame on every bar\'s downbeat',
                 [('lidar', {'ch': 'bar_pulse', 'base': 1.0, 'depth': 1.0, 'p1': 9.0, 'p2': 0.55, 'p3': 0.7})]),
    'CC_SCANNER': ('Scanner Drag', 'A flatbed scan with the page moving: the scan bar running down on every bar, the '
                   'rows under it dragged into streaks, the colours out of register',
                   [('scanner', {'ch': 'bar_pulse', 'base': 1.0, 'depth': 1.0, 'p1': 0.5, 'p2': 0.5, 'p3': 6.0})]),
    'CC_HOLOGRAM': ('Hologram', 'A projected hologram: the picture in cyan light, scan lines rolling up, flickering, '
                    'its colours split, bands torn sideways on the snare',
                    [('hologram', {'ch': 'snare', 'base': 1.0, 'depth': 1.0, 'p1': 5.0, 'p2': 0.4, 'p3': 0.6,
                                   'color': [0.35, 0.85, 1.0]})]),
    'CC_PACKETLOSS': ('Packet Loss', 'A video stream breaking up: on every kick, rows of blocks lost from a point on '
                      '- smeared down from the row above, some grey-green - a little compressed between',
                      [('packet_loss', {'ch': 'kick', 'base': 0.0, 'depth': 1.0, 'p1': 16.0, 'p2': 0.4, 'p3': 0.3}),
                       ('jpeg', {'base': 0.5, 'depth': 0.0, 'p1': 0.6, 'p2': 16.0, 'p3': 0.3})]),
    # -- four more pixel sorts
    'CC_SORTRISE': ('Rising Sort', 'The bright runs sorted upward into streaks rising off them like heat, longer on '
                    'the kick',
                    [('pixel_sort', {'ch': 'kick', 'base': 1.0, 'depth': 0.6, 'p1': 0.6, 'p2': 0.18, 'p3': 1})]),
    'CC_SORTSIDE': ('Sideways Sort', 'The bright runs sorted sideways into streaks running to the right, longer on '
                    'the snare',
                    [('pixel_sort', {'ch': 'snare', 'base': 1.0, 'depth': 0.8, 'p1': 0.6, 'p2': 0.2, 'p3': 2})]),
    'CC_SORTMELT': ('Melt', 'The picture melting in the drop: the bright runs sorted into streaks hanging off them, '
                    'faint outside the drop and running long down the frame in it',
                    [('pixel_sort', {'ch': 'drop', 'base': 0.3, 'depth': 1.4, 'p1': 0.5, 'p2': 0.35, 'p3': 0})]),
    'CC_SORTGLITCH': ('Sort Glitch', 'Pixel Sort broken up: the streaks hanging off the bright runs, blocks of the '
                      'picture breaking on the snare, the colours splitting on the kick',
                      [('pixel_sort', {'ch': 'kick', 'base': 1.0, 'depth': 0.6, 'p1': 0.6, 'p2': 0.16, 'p3': 0}),
                       ('corrupt', {'ch': 'snare', 'base': 0.0, 'depth': 0.8, 'p1': 24.0, 'p2': 0.3, 'p3': 0.2}),
                       ('rgb_split', {'ch': 'kick', 'base': 0.0, 'depth': 0.5, 'p1': 0.5, 'p2': 0.0})]),
}
CC.update(CC5)
PRESETS.update(CC5)
CC_GROUPS.append(('Codes & Signals', ['CC_ASCII', 'CC_ASCIICOLOUR', 'CC_MATRIXCODE', 'CC_ANAGLYPH', 'CC_INTERLACED',
                                      'CC_ROLLING', 'CC_BAYER', 'CC_LIDAR', 'CC_SCANNER', 'CC_HOLOGRAM',
                                      'CC_PACKETLOSS', 'CC_SORTRISE', 'CC_SORTSIDE', 'CC_SORTMELT', 'CC_SORTGLITCH']))
# (v51: three screen-effect chains for the Modular 2 remixes)
PRESETS.update({
    'SORT_STORM': ('Sorted Storm', 'v51: the bright runs sorted into long streaks hanging off them, longer on every '
                   'snare',
                   [('pixel_sort', {'ch': 'snare', 'base': 1.0, 'depth': 0.8, 'p1': 0.62, 'p2': 0.2, 'p3': 0})]),
    'SORT_SIDE': ('Sorted Sideways', 'v51: the bright runs sorted into streaks running to the right, longer on every '
                  'kick',
                  [('pixel_sort', {'ch': 'kick', 'base': 1.0, 'depth': 0.6, 'p1': 0.8, 'p2': 0.14, 'p3': 2})]),
    'CRUSH_KICK': ('Crushed Kicks', 'v51: the picture crushed to a few bits a channel and held along its rows on every '
                   'kick, clean between',
                   [('bitcrush', {'ch': 'kick', 'base': 0.0, 'depth': 1.6, 'p1': 2.0, 'p2': 8.0, 'p3': 0.8})]),
})
ORDER += ['SORT_STORM', 'SORT_SIDE', 'CRUSH_KICK']
# ==================================================================================================== v52
# Round 24 (Modular 3: "can u do another batch of new audio reactive presets"): three chains for the Modular 3 remixes -
# favourites not remixed yet through the screens and glitches they kept (a tube rolling, a rising sort, a mosh)
PRESETS.update({
    'TUBE_ROLL': ('Tube Roll', 'v52: a tube whose vertical hold slips on every bar\'s downbeat - the picture jumping '
                  'up with the black bar between frames showing - under its dots and scan lines, glowing on the kick',
                  [('crt_rf', {'ch': 'bar_pulse', 'base': 0.0, 'depth': 1.0, 'p1': 0.25, 'p2': 0.2, 'p3': 1.0}),
                   ('crt_beam', {'base': 1.0, 'depth': 0.0, 'p1': 3.5, 'p2': 0.55, 'p3': 0.1}),
                   ('crt_mask', {'base': 1.0, 'depth': 0.0, 'p1': 0, 'p2': 3.0, 'p3': 0.35}),
                   ('crt_glow', {'ch': 'kick', 'base': 0.6, 'depth': 0.4, 'p1': 0.6, 'p2': 0.4, 'p3': 0.15}),
                   ('crt_screen', {'base': 1.0, 'depth': 0.0, 'p1': 0.35, 'p2': 0.45, 'p3': 0.3})]),
    'SORT_RISE': ('Sorted Rising', 'v52: the bright runs sorted upward into streaks rising off them like heat, longer '
                  'on every kick',
                  [('pixel_sort', {'ch': 'kick', 'base': 1.0, 'depth': 0.8, 'p1': 0.3, 'p2': 0.26, 'p3': 1})]),
    'MOSH_SNARE': ('Mosh the Snare', 'v52: a datamosh on every snare - the picture dragged and smeared in blocks into '
                   'the next beat, the colours slipping - and a small one on the kick',
                   [('datamosh', {'ch': 'snare', 'base': 0.0, 'depth': 1.2, 'p1': 0.5, 'p2': 32.0, 'p3': 0.5}),
                    ('datamosh', {'ch': 'kick', 'base': 0.0, 'depth': 0.3, 'p1': 0.3, 'p2': 24.0, 'p3': 0.25})]),
})
ORDER += ['TUBE_ROLL', 'SORT_RISE', 'MOSH_SNARE']
# (v53, round 25 - Modular 4: three more remixes' chains - a hologram, a sort hanging down, an old tube's reception)
PRESETS.update({
    'HOLO_SNARE': ('Holo Snare', 'v53: the picture projected as a hologram - one colour of light, scan lines rolling '
                   'up, a flicker - with bands torn sideways on every snare, glowing on the kick',
                   [('hologram', {'ch': 'snare', 'base': 1.0, 'depth': 1.0, 'p1': 4.0, 'p2': 0.25, 'p3': 0.7}),
                    ('crt_glow', {'ch': 'kick', 'base': 0.5, 'depth': 0.5, 'p1': 0.7, 'p2': 0.45, 'p3': 0.1})]),
    'SORT_DRIP': ('Sorted Drip', 'v53: the bright runs sorted downward into streaks dripping off them, the dark '
                  'picture\'s dimmer runs too, longer on every kick',
                  [('pixel_sort', {'ch': 'kick', 'base': 1.0, 'depth': 0.9, 'p1': 0.25, 'p2': 0.22, 'p3': 0})]),
    'RF_SNARE': ('Reception', 'v53: an old tube losing its signal on every snare - snow and a ghost to the right - '
                 'under its composite bleed, scan lines and dots, glowing on the kick',
                 [('crt_rf', {'ch': 'snare', 'base': 0.15, 'depth': 0.85, 'p1': 0.55, 'p2': 0.45, 'p3': 0.0}),
                  ('crt_signal', {'base': 1.0, 'depth': 0.0, 'p1': 0.45, 'p2': 0.35, 'p3': 0.25}),
                  ('crt_beam', {'base': 1.0, 'depth': 0.0, 'p1': 3.0, 'p2': 0.5, 'p3': 0.15}),
                  ('crt_mask', {'base': 1.0, 'depth': 0.0, 'p1': 0, 'p2': 3.0, 'p3': 0.35}),
                  ('crt_glow', {'ch': 'kick', 'base': 0.6, 'depth': 0.4, 'p1': 0.6, 'p2': 0.4, 'p3': 0.15}),
                  ('crt_screen', {'base': 1.0, 'depth': 0.0, 'p1': 0.35, 'p2': 0.45, 'p3': 0.3})]),
})
ORDER += ['HOLO_SNARE', 'SORT_DRIP', 'RF_SNARE']
# (v48, round 20: eight dropped on the Song Machines 4 page - off the lists, their chains kept so files and scripts
# that name them still work; v49, round 21: five more on the Song Machines 5 page)
CC_DROPPED = ('CC_WARM', 'CC_VHS', 'CC_VHS_WORN', 'CC_16MM', 'CC_SEPIA', 'CC_GOLD', 'CC_PENCIL', 'CC_INKPAPER',
              'CC_CELSHADE', 'CC_CHALK', 'CC_ENGRAVING', 'CC_HOLOFOIL', 'CC_POINTILLISM',
              'CC_EPAPERCOLOUR', 'CC_CRACKED')       # (v51, round 23: two more on the Modular 1 page)
CC_GROUPS = [(t, [k for k in ks if k not in CC_DROPPED]) for t, ks in CC_GROUPS]
CC_ORDER = [k for _t, ks in CC_GROUPS for k in ks]
SECTIONS = [('Screen Effects', ORDER), ('Color Corrections', CC_ORDER)]
FALLBACK = {'kick': ('kick', 'drums', 'beat_pulse'), 'snare': ('snare', 'kick', 'beat_pulse'),
            'hats': ('hats', 'snare', 'beat_pulse'), 'bass': ('bass', 'bass_hit', 'mix', 'beat_pulse'),
            'drop': ('drop', 'energy', 'bar_pulse'), 'beat_pulse': ('beat_pulse',), 'bar_pulse': ('bar_pulse',
                                                                                                  'beat_pulse')}


def _channel(kind):
    ac = bpy.data.objects.get('AUDIO_CTRL')
    have = set(ac.get('mx_channels', [])) if ac is not None else set()
    for c in FALLBACK.get(kind, (kind,)):
        if c in have:
            return c
    return kind


def cc_items(lane='master'):
    """v47: the Visual FX a Color Correction put on the lane (marked with its key)."""
    return [it for it in fx.chain(lane, 'visual') if it.get('cc')]


def current_cc(lane='master'):
    its = cc_items(lane)
    return its[0].get('cc') if its else ''


def clear(lane='master', cc=False):
    """The lane's screen effects taken off (v47: a Color Correction stays); cc=True: its Color Correction only."""
    for it in list(fx.chain(lane, 'visual')):
        if bool(it.get('cc')) == bool(cc):
            vfx.remove_node(it['id'])
            fx.remove(it['id'])


def _add(items, lane):
    made = []
    for vt, vals in items:
        if vt not in vfx.VFX:
            continue
        it = vfx.add(lane, vt)
        specs = {p['key']: p for p in vfx.param_specs(vt)}
        for k, v in vals.items():
            fx.set_value(it['id'], k, _channel(v) if k == 'ch' else v, specs.get(k))
        made.append(it)
    return made


def apply(key, lane='master', replace=True):
    """A chain on the lane. A screen-effects chain replaces its screen effects; a Color Correction (v47) replaces its
    Color Correction - which always sits last, after the screen effects, and stays when screen effects change."""
    name, desc, items = PRESETS[key]
    if key in CC:
        clear(lane, cc=True)
        made = _add(items, lane)
        d = fx.load()
        ids = set(it['id'] for it in made)
        for it in d.get('visual', {}).get(lane, []):
            if it['id'] in ids:
                it['cc'] = key
        fx.save(d)
        vfx.sync(bpy.context.scene)
        return made
    keep = current_cc(lane)
    if replace:
        clear(lane)
    made = _add(items, lane)
    if keep:
        apply(keep, lane)                       # (moved back to the end, after the new effects)
    vfx.sync(bpy.context.scene)
    return made


class MIXXER_OT_vfx_preset(bpy.types.Operator):
    """Put a ready-made chain of screen effects on the Stereo Out (replacing its Visual FX)"""
    bl_idname = 'mixxer.vfx_preset'
    bl_label = 'Visual FX Preset'
    bl_options = {'REGISTER', 'UNDO'}
    key: StringProperty()
    lane: StringProperty(default='master')

    @classmethod
    def description(cls, context, props):
        p = PRESETS.get(props.key)
        if props.key == 'CC_CLEAR':
            return 'Remove the Stereo Out\'s Color Correction (its screen effects stay)'
        if p and props.key in CC:
            return p[1] + '. A Color Correction: replaces the last one, after the Stereo Out\'s screen effects'
        return (p[1] + '. Replaces the Stereo Out\'s screen effects (a Color Correction stays)') if p else \
            'Remove the Stereo Out\'s screen effects (a Color Correction stays)'

    def execute(self, context):
        if self.key == 'CLEAR':
            clear(self.lane)
            vfx.sync(context.scene)
            context.scene['mx_vfx_preset'] = ''
        elif self.key == 'CC_CLEAR':
            clear(self.lane, cc=True)
            vfx.sync(context.scene)
            context.scene['mx_cc_preset'] = ''
        elif self.key in PRESETS:
            apply(self.key, self.lane)
            context.scene['mx_cc_preset' if self.key in CC else 'mx_vfx_preset'] = self.key
            context.scene.mixxer.status = '%s: %s' % ('Color Correction' if self.key in CC else 'Visual FX',
                                                      PRESETS[self.key][0])
        else:
            return {'CANCELLED'}
        try:
            from . import logicui
            logicui._redraw(context)
        except Exception:
            pass
        return {'FINISHED'}


class MIXXER_MT_vfx_presets(bpy.types.Menu):
    bl_label = 'Visual FX Presets'
    bl_idname = 'MIXXER_MT_vfx_presets'

    def draw(self, context):
        import time
        from . import logicui
        logicui.SEEN[self.bl_idname] = time.time()
        L = self.layout
        cur = context.scene.get('mx_vfx_preset', '')
        L.label(text='Screen Effects')
        for k in ORDER:
            op = L.operator('mixxer.vfx_preset', text=PRESETS[k][0], icon='CHECKMARK' if k == cur else 'BLANK1')
            op.key, op.lane = k, 'master'
        op = L.operator('mixxer.vfx_preset', text='No Screen Effects', icon='X')
        op.key, op.lane = 'CLEAR', 'master'
        L.separator()
        L.menu('MIXXER_MT_cc_presets', icon='COLOR')


class MIXXER_MT_cc_presets(bpy.types.Menu):
    """v47: the Color Corrections, by kind"""
    bl_label = 'Color Corrections'
    bl_idname = 'MIXXER_MT_cc_presets'

    def draw(self, context):
        L = self.layout
        cur = context.scene.get('mx_cc_preset', '')
        for i, (title, keys) in enumerate(CC_GROUPS):
            if i:
                L.separator()
            L.label(text=title)
            for k in keys:
                op = L.operator('mixxer.vfx_preset', text=PRESETS[k][0], icon='CHECKMARK' if k == cur else 'BLANK1')
                op.key, op.lane = k, 'master'
        L.separator()
        op = L.operator('mixxer.vfx_preset', text='No Color Correction', icon='X')
        op.key, op.lane = 'CC_CLEAR', 'master'


def draw_grid(layout, context, columns=2):
    """The presets as buttons: the screen effects, then the Color Corrections (v47) by kind."""
    cur = context.scene.get('mx_vfx_preset', '')
    g = layout.grid_flow(row_major=True, columns=columns, even_columns=True, align=True)
    for k in ORDER:
        op = g.operator('mixxer.vfx_preset', text=PRESETS[k][0], depress=(k == cur))
        op.key, op.lane = k, 'master'
    op = layout.operator('mixxer.vfx_preset', text='No Screen Effects', icon='X')
    op.key, op.lane = 'CLEAR', 'master'
    cur_cc = context.scene.get('mx_cc_preset', '')
    layout.separator()
    layout.label(text='Color Corrections (one at a time, after the screen effects)', icon='COLOR')
    for title, keys in CC_GROUPS:
        layout.label(text=title)
        g = layout.grid_flow(row_major=True, columns=columns, even_columns=True, align=True)
        for k in keys:
            op = g.operator('mixxer.vfx_preset', text=PRESETS[k][0], depress=(k == cur_cc))
            op.key, op.lane = k, 'master'
    op = layout.operator('mixxer.vfx_preset', text='No Color Correction', icon='X')
    op.key, op.lane = 'CC_CLEAR', 'master'


CLASSES = [MIXXER_OT_vfx_preset, MIXXER_MT_vfx_presets, MIXXER_MT_cc_presets]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
