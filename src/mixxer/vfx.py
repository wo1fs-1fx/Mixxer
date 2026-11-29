"""Visual FX: screen filters driven by the music, as compositor node groups in Mixxer's grade.

Each Visual FX is a node group (its own copy, 'MXV <id> <name>') wired between two reroutes ('MX VFX In' /
'MX VFX Out') after the grade and before the alpha step, in the order of the mixer's Visual FX slots (stems left
to right, the Stereo Out last). Its Amount input is a driver: base + depth * channel * channel_gain (times the song's
drop envelope for an effect with a 'gate' knob switched on: Drops only), reading AUDIO_CTRL (StemSync channels) and
the MX_FX object (base, depth and the effect's own knobs live there as custom properties, so they can be keyframed).
The viewport compositor shows them live in every Mixxer 3D view, and renders include them.
"""
import math

import bpy

from . import fx
from .engine.fxdefs import B, E, F
from .engine.fxdefs import I as Int
from .viz import scene as stage

CATS = ['Glitch', 'Motion', 'Color', 'Light', 'Lens', 'Retro', 'Comic', 'Mirror']
VFX = {}
# Thresholds and levels of the comic and retro effects are set on the picture as you see it: Mixxer's view (AgX,
# Medium High Contrast, -0.2 EV) shows a linear value v at about v / (v + SEEN) of white (measured: 0.1 -> 0.29,
# 0.2 -> 0.45, 1 -> 0.79, 4 -> 0.95), so a linear 1.0 is a light grey there and paper white needs WHITE.
SEEN = 0.25
WHITE = 6.0
INK = 0.0077                       # #080808 through that view
PAPER = (2.5, 1.9, 1.2, 1.0)       # bone, about #e8e0d0 through that view
LINES = 150                        # Focus Lines: sectors round the frame, each may hold a line


def vfx(key, name, cat, params, desc='', color=None, base=0.0, depth=1.0, ch='hit', presets=None, color_desc=None):
    VFX[key] = {'key': key, 'name': name, 'cat': cat, 'params': params, 'desc': desc, 'color': color,
                'base': base, 'depth': depth, 'ch': ch, 'presets': presets or {},
                'color_desc': color_desc or 'The effect\'s colour'}


def param_specs(vtype):
    v = VFX[vtype]
    out = [{'key': 'ch', 'label': 'Channel', 'kind': 'channel', 'default': '', 'desc':
            'The audio channel that drives it (a stem\'s hits or level, or a song channel like beat or drop)'},
           F('base', 'Base', v['base'], 0.0, 1.0, '%', desc='How much of the effect is always there'),
           F('depth', 'Depth', v['depth'], 0.0, 3.0, 'x', desc='How much the channel adds on each hit')]
    out += v['params']
    if v['color'] is not None:
        out.append({'key': 'color', 'label': 'Color', 'kind': 'color', 'default': list(v['color']),
                    'desc': v['color_desc']})
    return out


vfx('rgb_split', 'RGB Split', 'Glitch', [F('p1', 'Distance', 0.5, 0, 1, '%'), F('p2', 'Angle', 0.0, 0, 1, '%')],
    'Pulls the red and blue apart on every hit (chromatic aberration)')
vfx('glitch', 'Glitch Slices', 'Glitch', [F('p1', 'Slices', 24, 2, 120), F('p2', 'Density', 0.5, 0, 1, '%'),
                                          F('p3', 'Speed', 0.5, 0, 1, '%')],
    'Horizontal bands of the image jump sideways on the hits')
vfx('pixelate', 'Pixelate', 'Glitch', [F('p1', 'Block Size', 24, 2, 160, 'px')],
    'Big pixels on the hits (sizes are for 1080p)')
vfx('zoom_punch', 'Zoom Punch', 'Motion', [F('p1', 'Zoom', 0.12, 0, 0.6, '%')], 'The picture punches in on every hit')
vfx('shake', 'Shake', 'Motion', [F('p1', 'Strength', 0.4, 0, 1, '%'), F('p2', 'Speed', 0.5, 0, 1, '%'),
                                 F('p3', 'Roll', 0.3, 0, 1, '%')], 'Camera shake on the hits')
vfx('spin', 'Spin', 'Motion', [F('p1', 'Angle', 0.3, -1, 1)], 'Twists the frame on the hits')
vfx('wave_warp', 'Wave Warp', 'Motion', [F('p1', 'Strength', 0.4, 0, 1, '%'), F('p2', 'Waves', 0.4, 0, 1, '%'),
                                         F('p3', 'Speed', 0.5, 0, 1, '%')], 'Liquid ripples across the picture')
vfx('hue_shift', 'Hue Shift', 'Color', [F('p1', 'Shift', 0.5, 0, 1, '%')], 'Rotates the colours on the hits')
vfx('invert', 'Invert Flash', 'Color', [F('p1', 'Strength', 1.0, 0, 1, '%')], 'A negative flash on each hit')
vfx('mono', 'Black & White', 'Color', [F('p1', 'Strength', 1.0, 0, 1, '%'),
                                       B('p2', 'Colour on hits', 0, desc='Off: the hits drain the colour. On: '
                                                                         'black and white, colour on the hits')],
    'Drains (or brings back) the colour with the music', base=0.0)
vfx('color_flash', 'Color Flash', 'Color', [F('p1', 'Strength', 0.6, 0, 1, '%')], 'Flashes a colour on the hits',
    color=(1.0, 0.1, 0.05))
vfx('tint', 'Tint', 'Color', [F('p1', 'Strength', 0.8, 0, 1, '%')], 'Colours the picture (duotone) on the hits',
    color=(0.2, 0.6, 1.0))
vfx('posterize', 'Posterize', 'Color', [F('p1', 'Levels', 4, 2, 32)], 'Fewer colour levels on the hits')
vfx('red_key', 'Reds Only', 'Color', [F('p1', 'Red Lead', 0.45, 0, 1, '%', desc='How far red must lead green and '
                                                                                'blue to stay red'),
                                      F('p2', 'Softness', 0.25, 0, 1, '%')],
    'Grey everywhere but the reds (v33: wo1fs\' released Garrucha cut)', base=1.0, depth=0.0)
vfx('strobe', 'Strobe', 'Light', [F('p1', 'Flash (stops)', 2.0, -6, 6)],
    'Exposure flash on the hits (negative: blackout)')
vfx('glow', 'Glow Pump', 'Light', [F('p1', 'Strength', 1.6, 0, 3), F('p2', 'Threshold', 0.2, 0, 2),
                                   F('p3', 'Size', 0.75, 0, 1, '%')], 'More bloom on the hits')
vfx('streaks', 'Light Streaks', 'Light', [F('p1', 'Strength', 1.6, 0, 3), F('p2', 'Streaks', 0.3, 0, 1, '%'),
                                          F('p3', 'Angle', 0.0, 0, 1, '%')], 'Star streaks from the bright parts')
vfx('sunbeams', 'Sun Beams', 'Light', [F('p1', 'Strength', 1.2, 0, 2), F('p2', 'Length', 0.5, 0, 1, '%')],
    'God rays from the middle of the frame')
vfx('rays', 'Light Rays', 'Light', [F('p1', 'Strength', 1.0, 0, 4), F('p2', 'Length', 0.35, 0, 1, '%'),
                                   F('p3', 'Height', 4.9, -5, 5, desc='Where the rays come from, up the frame: 0.5 its '
                                     'middle, 1 its top edge, 4.9 far above it (his Fusion Rays: every shaft falls '
                                     'straight down)')],
    'v36: Cinematic Cookie\'s Fusion Rays: every bright spot sheds a long shaft of light away from a point above the '
    'frame (or in it), only the brights casting them', base=0.6, depth=0.6, ch='kick')
vfx('blur', 'Blur Pump', 'Lens', [F('p1', 'Amount', 0.4, 0, 1, '%')], 'The picture blurs with the music')
vfx('zoom_blur', 'Zoom Blur', 'Lens', [F('p1', 'Zoom', 0.4, 0, 1, '%'), F('p2', 'Twist', 0.0, -1, 1)],
    'Radial speed blur on the hits')
vfx('lens_warp', 'Lens Warp', 'Lens', [F('p1', 'Warp', 0.4, -1, 1), F('p2', 'Dispersion', 0.3, 0, 1, '%')],
    'Fisheye / pinch with colour fringes on the hits')
vfx('vignette', 'Vignette Pulse', 'Lens', [F('p1', 'Size', 0.45, 0, 1, '%'), F('p2', 'Darkness', 0.8, 0, 1, '%')],
    'Darker edges with the music')
vfx('letterbox', 'Letterbox', 'Lens', [F('p1', 'Bars', 0.6, 0, 1, '%'), F('p2', 'Pump', -0.6, -1, 1)],
    'Cinema bars that open (or close) with the music', base=0.0, ch='drop')
vfx('scanlines', 'Scanlines', 'Retro', [F('p1', 'Spacing', 4.0, 1.5, 20, 'px'), F('p2', 'Strength', 0.5, 0, 1, '%')],
    'CRT scanlines', base=0.6, depth=0.4)
vfx('edges', 'Edge Glow', 'Retro', [F('p1', 'Glow', 1.0, 0, 4)], 'Neon outlines on the hits',
    color=(0.2, 1.0, 0.6))
vfx('tube', 'CRT Tube', 'Retro',
    [F('p1', 'Grille', 0.35, 0, 1, '%', desc='How deep the grey vertical aperture grille is (4.8 px a stripe at '
                                              '1080p)'),
     F('p2', 'Grain', 0.35, 0, 1, '%', desc='Round grain, a new pattern every frame'),
     F('p3', 'Breathing', 0.3, 0, 1, '%', desc='The exposure breathing frame to frame, as a camera filming a tube')],
    'A tube filmed by a camera (v33, wo1fs): grille, grain and breathing; with Scanlines for the lines',
    base=0.8, depth=0.2)
vfx('dither', 'Ordered Dither', 'Retro',
    [Int('p1', 'Levels', 4, 2, 16, desc='Levels per colour at full amount (with none, 32: hardly there)'),
     Int('p2', 'Block Size', 2, 1, 8, 'px', desc='Pixels per dither cell (at 1080p)'),
     B('p3', 'Black & white', 0, desc='Dither the brightness only, in black and white')],
    'A Bayer dither with fewer levels on the hits (sizes are for 1080p)', base=0.5, depth=0.5)
vfx('zoom_flow', 'Zoom Flow', 'Motion',
    [F('p1', 'Seconds', 3.4, 0.5, 30.0, 's', desc='How long the picture takes to come twice as close (one turn of the '
                                                  'endless zoom)'),
     F('p2', 'Direction', 1.0, -1.0, 1.0, desc='1: flying in; -1: drawing back; between: slower')],
    'v38: the picture flowing in toward its middle for ever - an endless zoom, two scales of it crossfading so it '
    'never jumps back (mirrored at the edges); a kaleidoscope after it makes it a flight forward through the mirror',
    base=1.0, depth=0.0)
vfx('instant_dither', 'Instant Dither', 'Retro',
    [Int('p1', 'Pixelate', 3, 1, 16, 'px', desc='How big a retro pixel is (at 1080p): each block is one colour and '
                                                'the dither pattern grows with it; the hits make them bigger'),
     Int('p2', 'Color Amount', 4, 2, 32, desc='Levels in each colour channel: 2 gives eight colours in all, 10 a fine '
                                              'grain'),
     E('p3', 'Palette', 'NATURAL', [('NATURAL', 'Its own colours'), ('RLP', 'Red, lime and purple'),
                                    ('TINT', 'One colour'), ('GREENS', 'Four greens'), ('GREY', 'Grey')],
       desc='Its own colours; red, green and blue swapped for orange-red, lime and purple (the original\'s custom '
            'palette); its brightness in the effect\'s colour; in four handheld greens; in grey')],
    'v38: Krysidian\'s Instant Dither (an independent rebuild): the picture sharpened and cut into blocks, every '
    'channel to a few levels with a 4x4 Bayer dither between them - a retro, 8-bit look; the hits make the pixels '
    'bigger (sizes are for 1080p)', color=(0.35, 0.72, 1.0), base=1.0, depth=0.35, ch='kick',
    color_desc='The colour of the One colour palette')
vfx('focus_lines', 'Focus Lines', 'Comic',
    [F('p1', 'Density', 0.6, 0, 1, '%', desc='How many lines (more on bigger hits)'),
     F('p2', 'Inner Radius', 0.28, 0, 0.8, '%', desc='Where the lines stop, from the middle (0) to the corners '
                                                     '(100 %); the hits push them further in'),
     F('p3', 'Line Width', 1.0, 0.2, 3, 'x')],
    'Manga lines rushing in toward the middle on the hits, drawn again every 2 frames', color=(1.0, 1.0, 1.0),
    color_desc='The lines\' colour (white reads as paper white; black for ink lines)')
vfx('halftone', 'Halftone', 'Comic',
    [Int('p1', 'Cell Size', 15, 4, 64, 'px', desc='Distance between the dots (hits past full amount make them '
                                                  'bigger)'),
     E('p2', 'Style', 'GLOW', [('GLOW', 'Glowing dots'), ('INK', 'Ink on paper')],
       desc='Glowing dots: dots of the picture\'s colours on black, bigger where it is bright. Ink on paper: dark '
            'dots on bone paper, bigger where it is dark'),
     F('p3', 'Angle', 30, 0, 90, 'deg', desc='The screen\'s angle (0: rows and columns, like an LED wall)')],
    'The picture as a screen of dots that grow with the light (sizes are for 1080p)')
vfx('impact', 'Impact Frame', 'Comic',
    [F('p1', 'Threshold', 0.42, 0.05, 0.95, '%', desc='Brighter than this turns white, darker turns black'),
     F('p2', 'Burst', 0.6, 0, 1, '%', desc='How far the burst of rays behind reaches (0: none, plain black or '
                                           'white; 100 %: to the edges of the frame)'),
     E('p3', 'Style', 'FLASH', [('FLASH', 'Flash'), ('SILHOUETTE', 'Silhouette'), ('BOTH', 'Flash and silhouette')],
       desc='Flash: white shapes on black. Silhouette: black shapes on white. Flash and silhouette: they swap '
            'every 2 frames'),
     B('gate', 'Drops only', 0, desc='Only in the drops (the song\'s drop channel), nothing between them')],
    'Slams the picture to stark black and white on the hits, a burst of rays behind', color=(0.9, 0.06, 0.03),
    depth=1.5, color_desc='The burst\'s colour: dark at its edge, this in the rays, brighter in the middle '
                          '(white-hot behind silhouettes)')
vfx('paint', 'Paint Smear', 'Retro',
    [F('p1', 'Brush', 25, 2, 60, 'px', desc='How big the strokes get at full amount (at 1080p: 25 is his size at '
                                             '1920 wide)'),
     F('p2', 'Sharpness', 0.6, 0, 1, '%', desc='How hard the strokes\' edges are')],
    'Bad Normals\' painterly smear: the picture as brush strokes that follow its edges (an anisotropic Kuwahara), '
    'the strokes growing with the music (sizes are for 1080p)', base=0.6, depth=0.5, ch='bass')
vfx('mirror', 'Mirror', 'Mirror', [E('p1', 'Mode', 'X', [('X', 'Left | Right'), ('Y', 'Top / Bottom'),
                                                        ('QUAD', 'Four ways')])],
    'Mirrors the picture (Base 1 = always)', base=1.0, depth=0.0)
vfx('kaleido', 'Kaleidoscope', 'Mirror', [F('p1', 'Segments', 6, 2, 16), F('p2', 'Turn', 0.3, -1, 1),
                                          F('p3', 'Mix', 1.0, 0, 1, '%')],
    'Kaleidoscope that turns with the music', base=0.0, depth=1.0)
vfx('tile', 'Tiles', 'Mirror', [F('p1', 'Tiles', 3, 1, 6), F('p2', 'Mirror', 0, 0, 1)],
    'Repeats the picture in a grid on the hits (v35: Mirror 1 mirrors every other tile, so the copies meet face to '
    'face)')
ORDER = ['rgb_split', 'glitch', 'pixelate', 'zoom_punch', 'shake', 'spin', 'wave_warp', 'hue_shift', 'invert',
         'mono', 'color_flash', 'tint', 'posterize', 'red_key', 'strobe', 'glow', 'streaks', 'sunbeams', 'rays', 'blur',
         'zoom_flow', 'zoom_blur', 'lens_warp', 'vignette', 'letterbox', 'scanlines', 'tube', 'edges', 'mirror', 'kaleido', 'tile',
         'dither', 'instant_dither', 'focus_lines', 'halftone', 'impact', 'paint']


def by_category():
    out = {c: [] for c in CATS}
    for k in ORDER:
        out[VFX[k]['cat']].append(k)
    return out


# ====================================================================================== group builder
def _sock(socks, name):
    return next(s for s in socks if s.name == name and s.enabled)


class GB:
    """Tiny helper to write compositor node groups."""

    def __init__(self, nt):
        self.nt, self.N, self.L = nt, nt.nodes, nt.links
        self.gi = self.N.new('NodeGroupInput')
        self.go = self.N.new('NodeGroupOutput')
        self.x = 0

    def _set(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.L.new(v, sock)
        elif v is not None:
            try:
                sock.default_value = v
            except Exception:
                pass

    def node(self, t, **ins):
        n = self.N.new(t)
        self.x += 1
        n.location = (self.x * 170, 0)
        for k, v in ins.items():
            name = k.replace('_', ' ')
            try:
                s = _sock(n.inputs, name)
            except StopIteration:
                s = n.inputs[name]
            self._set(s, v)
        return n

    def inp(self, name):
        return self.gi.outputs[name]

    def math(self, op, a, b=0.0, c=None, clamp=False):
        n = self.N.new('ShaderNodeMath')
        n.operation = op
        n.use_clamp = clamp
        self._set(n.inputs[0], a)
        self._set(n.inputs[1], b)
        if c is not None:
            self._set(n.inputs[2], c)
        return n.outputs[0]

    def add(self, a, b):
        return self.math('ADD', a, b)

    def sub(self, a, b):
        return self.math('SUBTRACT', a, b)

    def mul(self, a, b):
        return self.math('MULTIPLY', a, b)

    def div(self, a, b):
        return self.math('DIVIDE', a, b)

    def clamp01(self, a):
        return self.math('MULTIPLY', a, 1.0, clamp=True)

    def vec(self, x, y, z=0.0):
        n = self.N.new('ShaderNodeCombineXYZ')
        self._set(n.inputs[0], x)
        self._set(n.inputs[1], y)
        self._set(n.inputs[2], z)
        return n.outputs[0]

    def xyz(self, v):
        n = self.N.new('ShaderNodeSeparateXYZ')
        self._set(n.inputs[0], v)
        return n.outputs[0], n.outputs[1], n.outputs[2]

    def mix(self, a, b, fac, blend='MIX'):
        n = self.N.new('ShaderNodeMix')
        n.data_type = 'RGBA'
        n.blend_type = blend
        self._set(_sock(n.inputs, 'Factor'), fac)
        self._set(_sock(n.inputs, 'A'), a)
        self._set(_sock(n.inputs, 'B'), b)
        return _sock(n.outputs, 'Result')

    def uv(self, img):
        n = self.N.new('CompositorNodeImageCoordinates')
        self._set(n.inputs[0], img)
        return self.xyz(n.outputs['Normalized'])[:2]

    def pixel(self, img):
        n = self.N.new('CompositorNodeImageCoordinates')
        self._set(n.inputs[0], img)
        return self.xyz(n.outputs['Pixel'])[:2]

    def res(self, img):
        n = self.N.new('CompositorNodeImageInfo')
        self._set(n.inputs[0], img)
        return self.xyz(n.outputs['Resolution'])[:2]

    def aspect(self, img):
        rx, ry = self.res(img)
        return self.div(rx, ry), rx, ry

    def sample(self, img, u, v):
        n = self.N.new('CompositorNodeMapUV')
        self._set(n.inputs['Image'], img)
        self._set(n.inputs['UV'], self.vec(u, v, 1.0))
        for k in ('Extension X', 'Extension Y'):
            try:
                n.inputs[k].default_value = 'Extend'
            except Exception:
                pass
        return n.outputs['Image']

    def rgba(self, img):
        n = self.N.new('CompositorNodeSeparateColor')
        self._set(n.inputs[0], img)
        return n.outputs['Red'], n.outputs['Green'], n.outputs['Blue'], n.outputs['Alpha']

    def comb(self, r, g, b, a=1.0):
        n = self.N.new('CompositorNodeCombineColor')
        for i, v in enumerate((r, g, b, a)):
            self._set(n.inputs[i], v)
        return n.outputs['Image']

    def gamma(self, img, e):
        """Each colour channel to the power e (the compositor has no Gamma node in 5.x)."""
        r, g_, b, a = self.rgba(img)
        return self.comb(*[self.math('POWER', self.math('MAXIMUM', c, 0.0), e) for c in (r, g_, b)], a)

    def time(self):
        n = self.N.new('CompositorNodeSceneTime')
        return n.outputs['Seconds'], n.outputs['Frame']

    def white_noise(self, vec):
        n = self.N.new('ShaderNodeTexWhiteNoise')
        n.noise_dimensions = '3D'
        self._set(n.inputs['Vector'], vec)
        return n.outputs['Value']

    def noise1d(self, w):
        n = self.N.new('ShaderNodeTexNoise')
        n.noise_dimensions = '1D'
        self._set(n.inputs['W'], w)
        try:
            n.inputs['Scale'].default_value = 1.0
            n.inputs['Detail'].default_value = 1.0
        except Exception:
            pass
        return n.outputs['Fac']

    def rotate_uv(self, u, v, ang, aspect, scale=1.0):
        """Rotate (and zoom out by scale) about the centre, aspect-correct."""
        px = self.mul(self.sub(u, 0.5), aspect)
        py = self.sub(v, 0.5)
        c, s = self.math('COSINE', ang), self.math('SINE', ang)
        rx = self.sub(self.mul(px, c), self.mul(py, s))
        ry = self.add(self.mul(px, s), self.mul(py, c))
        if scale != 1.0:
            rx, ry = self.div(rx, scale), self.div(ry, scale)
        return self.add(self.div(rx, aspect), 0.5), self.add(ry, 0.5)

    def vmath(self, op, a, b=None, c=None, scale=None):
        n = self.N.new('ShaderNodeVectorMath')
        n.operation = op
        for i, x in enumerate((a, b, c)):
            if x is not None:
                self._set(n.inputs[i], x)
        if scale is not None:
            self._set(n.inputs['Scale'], scale)
        return n.outputs['Value'] if op in ('LENGTH', 'DISTANCE', 'DOT_PRODUCT') else n.outputs['Vector']

    def turn(self, vec, ang):
        """A vector turned by ang (radians) in the picture's plane."""
        n = self.N.new('ShaderNodeVectorRotate')
        n.rotation_type = 'Z_AXIS'
        self._set(n.inputs['Vector'], vec)
        self._set(n.inputs['Angle'], ang)
        return n.outputs['Vector']

    def map_range(self, v, a, b, c=0.0, d=1.0):
        """v from a..b to c..d, clamped."""
        n = self.N.new('ShaderNodeMapRange')
        for k, x in (('Value', v), ('From Min', a), ('From Max', b), ('To Min', c), ('To Max', d)):
            self._set(n.inputs[k], x)
        return n.outputs['Result']

    def noise3(self, vec, detail, rough):
        n = self.N.new('ShaderNodeTexNoise')
        n.noise_dimensions = '3D'
        self._set(n.inputs['Vector'], vec)
        for k, x in (('Scale', 1.0), ('Detail', detail), ('Roughness', rough)):
            n.inputs[k].default_value = x
        return n.outputs[0]

    def lum(self, img):
        return self.node('CompositorNodeRGBToBW', Image=img).outputs[0]

    def seen(self, v):
        """0..1: how bright a linear value looks through Mixxer's view (see SEEN). Negative values (an Invert or Edge
        Glow earlier in the chain) count as black."""
        v = self.math('MAXIMUM', v, 0.0)
        return self.div(v, self.add(v, SEEN))

    def paper(self, col):
        """An effect's colour as drawn: white and pale colours raised to paper white, saturated ones kept."""
        lum = self.lum(col)
        return self.vmath('SCALE', col, scale=self.math('MULTIPLY_ADD', self.mul(lum, lum), WHITE - 1.0, 1.0))

    def keep_alpha(self, img, src):
        """img with src's alpha: a transparent film stays transparent (the grade's alpha step adds what glows)."""
        n = self.node('CompositorNodeSetAlpha', Image=img, Alpha=self.rgba(src)[3])
        try:
            n.inputs['Type'].default_value = 'Replace Alpha'
        except Exception:
            pass
        return n.outputs['Image']


# ====================================================================================== the effects
def _rgb_split(g, I, A, p):
    u, v = g.uv(I)
    asp, _, _ = g.aspect(I)
    d = g.mul(g.mul(A, p[0]), 0.02)
    ang = g.mul(p[1], math.pi)
    dx = g.mul(d, g.math('COSINE', ang))
    dy = g.mul(g.mul(d, g.math('SINE', ang)), asp)
    R = g.rgba(g.sample(I, g.add(u, dx), g.add(v, dy)))[0]
    Bc = g.rgba(g.sample(I, g.sub(u, dx), g.sub(v, dy)))[2]
    _, G, _, Al = g.rgba(I)
    return g.comb(R, G, Bc, Al)


def _glitch(g, I, A, p):
    u, v = g.uv(I)
    sec, frame = g.time()
    bands = g.math('MAXIMUM', p[0], 1.0)
    band = g.math('FLOOR', g.mul(v, bands))
    seed = g.math('FLOOR', g.mul(frame, g.add(g.mul(p[2], 0.9), 0.1)))
    rnd = g.white_noise(g.vec(band, seed, 1.0))
    rnd2 = g.white_noise(g.vec(band, seed, 7.0))
    on = g.math('LESS_THAN', rnd2, g.mul(A, p[1]))
    shift = g.mul(g.mul(g.sub(rnd, 0.5), g.mul(A, 0.3)), on)
    out = g.sample(I, g.add(u, shift), v)
    R = g.rgba(g.sample(I, g.add(g.add(u, shift), g.mul(on, 0.006)), v))[0]
    _, G, Bc, Al = g.rgba(out)
    return g.comb(R, G, Bc, Al)


def _pixelate(g, I, A, p):
    rx, _ = g.res(I)
    size = g.add(1.0, g.mul(g.mul(A, p[0]), g.div(rx, 1920.0)))
    # each block takes the average of its area (a box blur first), not one sample: thin bright lines stay visible
    half = g.mul(size, 0.5)
    b = g.node('CompositorNodeBlur', Image=I, Size=g.vec(half, half, 0.0))
    try:
        b.inputs['Type'].default_value = 'Box'
    except Exception:
        try:
            b.filter_type = 'FLAT'
        except Exception:
            pass
    n = g.node('CompositorNodePixelate', Color=g.gamma(b.outputs['Image'], 0.75))
    g._set(n.inputs['Size'], g.math('ROUND', size))
    return g.mix(I, n.outputs['Color'], g.clamp01(g.mul(A, 4.0)))


def _zoom_punch(g, I, A, p):
    u, v = g.uv(I)
    s = g.add(1.0, g.mul(A, p[0]))
    return g.sample(I, g.add(0.5, g.div(g.sub(u, 0.5), s)), g.add(0.5, g.div(g.sub(v, 0.5), s)))


def _shake(g, I, A, p):
    u, v = g.uv(I)
    asp, _, _ = g.aspect(I)
    sec, _ = g.time()
    w = g.mul(sec, g.add(2.0, g.mul(p[1], 30.0)))
    nx = g.sub(g.noise1d(w), 0.5)
    ny = g.sub(g.noise1d(g.add(w, 37.0)), 0.5)
    nr = g.sub(g.noise1d(g.add(w, 71.0)), 0.5)
    amp = g.mul(g.mul(A, p[0]), 0.08)
    s = g.add(1.0, g.mul(amp, 1.5))
    ru, rv = g.rotate_uv(u, v, g.mul(g.mul(nr, g.mul(A, p[2])), 0.35), asp)
    uu = g.add(g.add(0.5, g.div(g.sub(ru, 0.5), s)), g.mul(nx, amp))
    vv = g.add(g.add(0.5, g.div(g.sub(rv, 0.5), s)), g.mul(g.mul(ny, amp), asp))
    return g.sample(I, uu, vv)


def _spin(g, I, A, p):
    u, v = g.uv(I)
    asp, _, _ = g.aspect(I)
    ang = g.mul(g.mul(A, p[0]), 0.6)
    s = g.add(1.0, g.mul(g.math('ABSOLUTE', ang), 0.7))
    ru, rv = g.rotate_uv(u, v, ang, asp)
    return g.sample(I, g.add(0.5, g.div(g.sub(ru, 0.5), s)), g.add(0.5, g.div(g.sub(rv, 0.5), s)))


def _wave_warp(g, I, A, p):
    u, v = g.uv(I)
    sec, _ = g.time()
    ph = g.mul(g.add(g.mul(v, g.add(2.0, g.mul(p[1], 30.0))), g.mul(sec, g.mul(p[2], 4.0))), 2 * math.pi)
    off = g.mul(g.mul(g.mul(A, p[0]), 0.035), g.math('SINE', ph))
    return g.sample(I, g.add(u, off), v)


def _hue_shift(g, I, A, p):
    h = g.math('FRACT', g.add(0.5, g.mul(g.mul(A, p[0]), 0.5)))
    return g.node('CompositorNodeHueSat', Image=I, Hue=h).outputs['Image']


def _invert(g, I, A, p):
    return g.node('CompositorNodeInvert', Color=I, Factor=g.clamp01(g.mul(A, p[0]))).outputs['Color']


def _mono(g, I, A, p):
    x = g.clamp01(g.mul(A, p[0]))
    sat = g.add(g.mul(g.sub(1.0, x), g.sub(1.0, p[1])), g.mul(x, p[1]))
    return g.node('CompositorNodeHueSat', Image=I, Saturation=sat).outputs['Image']


def _color_flash(g, I, A, p, C):
    return g.mix(I, C, g.clamp01(g.mul(A, p[0])), 'SCREEN')


def _tint(g, I, A, p, C):
    lum = g.node('CompositorNodeRGBToBW', Image=I).outputs[0]
    tinted = g.mix(g.comb(lum, lum, lum, 1.0), C, 1.0, 'MULTIPLY')
    return g.mix(I, tinted, g.clamp01(g.mul(A, p[0])))


def _red_key(g, I, A, p):
    """Only the reds left (wo1fs' released Garrucha: grey on an S-curve, the reds kept): grey wherever red does not
    lead green and blue by p1 (softened by p2)."""
    r, gg, b, a = g.rgba(I)
    lead = g.div(g.sub(r, g.math('MAXIMUM', gg, b)), g.math('MAXIMUM', r, 0.001))
    keep = g.map_range(lead, g.sub(p[0], g.mul(p[1], 0.5)), g.add(p[0], g.mul(p[1], 0.5)))
    keep = g.mul(keep, g.math('GREATER_THAN', r, 0.004))
    lum = g.lum(I)
    pic = g.mix(g.comb(lum, lum, lum, a), I, keep)
    return g.mix(I, pic, g.clamp01(A))


def _tube(g, I, A, p):
    """The tube as a camera filmed it (wo1fs, measured at 1:1): a grey vertical grille 4.8 px a stripe at 1080p, p1
    deep (at most 20 %), round grain 2 px a grain with a new pattern every frame (p2), and the exposure breathing up
    to 6 % frame to frame (p3)."""
    px, py = g.pixel(I)
    _rx, ry = g.res(I)
    k = g.div(ry, 1080.0)
    per = g.math('MAXIMUM', g.mul(4.8, k), 1.5)
    stripe = g.add(0.5, g.mul(0.5, g.math('SINE', g.mul(g.div(px, per), 2 * math.pi))))
    grille = g.sub(1.0, g.mul(g.mul(g.clamp01(g.mul(A, p[0])), 0.2), g.sub(1.0, stripe)))
    _sec, fr = g.time()
    cell = g.math('MAXIMUM', g.mul(2.0, k), 1.0)
    n = g.sub(g.white_noise(g.vec(g.math('FLOOR', g.div(px, cell)), g.math('FLOOR', g.div(py, cell)), fr)), 0.5)
    grain = g.add(1.0, g.mul(g.mul(n, g.clamp01(g.mul(A, p[1]))), 0.7))
    br = g.sub(g.white_noise(g.vec(fr, 3.7, 1.3)), 0.5)
    breath = g.add(1.0, g.mul(g.mul(br, g.clamp01(g.mul(A, p[2]))), 0.12))
    f = g.mul(g.mul(grille, grain), breath)
    return g.mix(I, g.comb(f, f, f, 1.0), 1.0, 'MULTIPLY')


def _posterize(g, I, A, p):
    lv = g.math('MAXIMUM', p[0], 2.0)
    steps = g.sub(64.0, g.mul(g.sub(64.0, lv), g.clamp01(A)))
    # steps in display gamma, not linear light: a dark picture keeps its shapes instead of going black
    post = g.node('CompositorNodePosterize', Image=g.gamma(I, 1.0 / 2.2), Steps=steps)
    return g.gamma(post.outputs['Image'], 2.2)


def _strobe(g, I, A, p):
    return g.node('CompositorNodeExposure', Image=I, Exposure=g.mul(A, p[0])).outputs['Image']


def _glare(g, I, kind, strength, **kw):
    n = g.node('CompositorNodeGlare', Image=I)
    n.inputs['Type'].default_value = kind
    try:
        n.inputs['Quality'].default_value = 'Medium'
    except Exception:
        pass
    g._set(n.inputs['Strength'], strength)
    for k, v in kw.items():
        g._set(n.inputs[k.replace('_', ' ')], v)
    return n.outputs['Image']


def _glow(g, I, A, p):
    return _glare(g, I, 'Bloom', g.mul(A, p[0]), Threshold=p[1], Size=p[2])


def _streaks(g, I, A, p):
    return _glare(g, I, 'Streaks', g.mul(A, p[0]), Threshold=0.18,
                  Streaks=g.math('ROUND', g.add(2.0, g.mul(p[1], 6.0))), Streaks_Angle=g.mul(p[2], math.pi),
                  Fade=0.88)


def _sunbeams(g, I, A, p):
    return _glare(g, I, 'Sun Beams', g.mul(A, p[0]), Threshold=0.12, Size=p[1])


def _rays(g, I, A, p):
    """v36: Cinematic Cookie's Fusion Rays as a Sun Beams glare from (0.5, Height) of the frame, only the brights
    casting them (threshold 0.5: his 0.8 left a dimmer picture without any)."""
    n = g.node('CompositorNodeGlare', Image=I)
    n.inputs['Type'].default_value = 'Sun Beams'
    try:
        n.inputs['Quality'].default_value = 'Medium'
    except Exception:
        pass
    g._set(n.inputs['Strength'], g.mul(A, p[0]))
    g._set(n.inputs['Threshold'], 0.5)
    g._set(n.inputs['Size'], p[1])
    g._set(n.inputs['Sun Position'], g.vec(0.5, p[2], 0.0))
    return n.outputs['Image']


def _blur(g, I, A, p):
    rx, _ = g.res(I)
    s = g.mul(g.mul(g.mul(A, p[0]), 0.025), rx)
    return g.node('CompositorNodeBlur', Image=I, Size=g.vec(s, s, 0.0)).outputs['Image']


def _zoom_blur(g, I, A, p):
    n = g.node('CompositorNodeDBlur', Image=I, Samples=12, Scale=g.mul(g.mul(A, p[0]), 0.25),
               Rotation=g.mul(g.mul(A, p[1]), 0.15))
    try:
        n.inputs['Center'].default_value = (0.5, 0.5)
    except Exception:
        pass
    return n.outputs['Image']


def _lens_warp(g, I, A, p):
    n = g.node('CompositorNodeLensdist', Image=I, Distortion=g.mul(g.mul(A, p[0]), 0.4),
               Dispersion=g.mul(g.mul(A, p[1]), 0.06))
    try:
        n.inputs['Type'].default_value = 'Radial'
    except Exception:
        pass
    return n.outputs['Image']


def _vignette(g, I, A, p):
    u, v = g.uv(I)
    asp, _, _ = g.aspect(I)
    dx = g.mul(g.sub(u, 0.5), asp)
    dy = g.sub(v, 0.5)
    d = g.div(g.math('SQRT', g.add(g.mul(dx, dx), g.mul(dy, dy))),
              g.mul(0.5, g.math('SQRT', g.add(g.mul(asp, asp), 1.0))))
    mr = g.N.new('ShaderNodeMapRange')
    mr.interpolation_type = 'SMOOTHSTEP'
    g._set(mr.inputs['Value'], d)
    g._set(mr.inputs['From Min'], g.mul(p[0], 0.9))
    g._set(mr.inputs['From Max'], g.add(g.mul(p[0], 0.9), 0.45))
    fac = g.clamp01(g.mul(g.mul(A, p[1]), mr.outputs['Result']))
    return g.mix(I, (0.0, 0.0, 0.0, 1.0), fac)


def _letterbox(g, I, A, p):
    u, v = g.uv(I)
    h = g.math('MINIMUM', g.math('MAXIMUM', g.add(g.mul(p[0], 0.13), g.mul(g.mul(A, p[1]), 0.13)), 0.0), 0.45)
    m = g.math('MAXIMUM', g.math('LESS_THAN', v, h), g.math('GREATER_THAN', v, g.sub(1.0, h)))
    return g.mix(I, (0.0, 0.0, 0.0, 1.0), m)


def _scanlines(g, I, A, p):
    _, py = g.pixel(I)
    _, ry = g.res(I)
    per = g.math('MAXIMUM', g.mul(p[0], g.div(ry, 1080.0)), 1.5)
    lines = g.add(0.5, g.mul(0.5, g.math('SINE', g.mul(g.div(py, per), 2 * math.pi))))
    dark = g.sub(1.0, g.mul(g.clamp01(g.mul(A, p[1])), g.sub(1.0, lines)))
    return g.mix(I, g.comb(dark, dark, dark, 1.0), 1.0, 'MULTIPLY')


def _edges(g, I, A, p, C):
    e = g.node('CompositorNodeFilter', Image=I)
    try:
        e.inputs['Type'].default_value = 'Sobel'
    except Exception:
        pass
    col = g.mix(e.outputs['Image'], C, 1.0, 'MULTIPLY')
    return g.mix(I, col, g.clamp01(g.mul(A, p[0])), 'ADD')


def _mirror(g, I, A, p):
    u, v = g.uv(I)
    xo = g.sub(1.0, g.math('LESS_THAN', g.math('ABSOLUTE', g.sub(p[0], 1.0)), 0.5))
    yo = g.math('GREATER_THAN', p[0], 0.5)
    mu = g.math('MINIMUM', u, g.sub(1.0, u))
    mv = g.math('MINIMUM', v, g.sub(1.0, v))
    uu = g.add(g.mul(u, g.sub(1.0, xo)), g.mul(mu, xo))
    vv = g.add(g.mul(v, g.sub(1.0, yo)), g.mul(mv, yo))
    return g.mix(I, g.sample(I, uu, vv), g.clamp01(A))


def _kaleido(g, I, A, p):
    u, v = g.uv(I)
    asp, _, _ = g.aspect(I)
    cx = g.mul(g.sub(u, 0.5), asp)
    cy = g.sub(v, 0.5)
    r = g.math('SQRT', g.add(g.mul(cx, cx), g.mul(cy, cy)))
    a = g.add(g.math('ARCTAN2', cy, cx), g.mul(g.mul(A, p[1]), math.pi))
    seg = g.div(2 * math.pi, g.math('MAXIMUM', g.math('ROUND', p[0]), 2.0))
    a2 = g.math('ABSOLUTE', g.sub(g.math('FLOORED_MODULO', a, seg), g.mul(seg, 0.5)))
    uu = g.add(g.div(g.mul(r, g.math('COSINE', a2)), asp), 0.5)
    vv = g.add(g.mul(r, g.math('SINE', a2)), 0.5)
    return g.mix(I, g.sample(I, uu, vv), g.clamp01(p[2]))


def _tile(g, I, A, p):
    u, v = g.uv(I)
    n = g.add(1.0, g.math('ROUND', g.mul(g.clamp01(A), g.sub(g.math('MAXIMUM', p[0], 1.0), 1.0))))
    tu, tv = g.mul(u, n), g.mul(v, n)
    fu, fv = g.math('FRACT', tu), g.math('FRACT', tv)
    # (v35, round 8 on Found Tape: "the same door we are going into on all 4 corners": Mirror flips every other tile)
    mo = g.math('GREATER_THAN', p[1], 0.5)
    ou = g.mul(g.math('FLOORED_MODULO', g.math('FLOOR', tu), 2.0), mo)
    ov = g.mul(g.math('FLOORED_MODULO', g.math('FLOOR', tv), 2.0), mo)
    return g.sample(I, g.add(fu, g.mul(ou, g.sub(1.0, g.mul(fu, 2.0)))), g.add(fv, g.mul(ov, g.sub(1.0, g.mul(fv, 2.0)))))


def _dither(g, I, A, p):
    """XVNI's ordered dither (his 'dither' finish): 4x4 Bayer thresholds on blocks, levels set as you see them."""
    px, py = g.pixel(I)
    _, ry = g.res(I)
    blk = g.math('MAXIMUM', g.math('ROUND', g.mul(p[1], g.div(ry, 1080.0))), 1.0)
    hb = g.mul(blk, 0.5)
    b = g.node('CompositorNodeBlur', Image=I, Size=g.vec(hb, hb, 0.0))      # a block's average, not one sample
    b.inputs['Type'].default_value = 'Flat'
    pix = g.node('CompositorNodePixelate', Color=b.outputs['Image'])
    g._set(pix.inputs['Size'], blk)
    img = pix.outputs['Color']
    lum = g.lum(img)
    img = g.mix(img, g.comb(lum, lum, lum), p[2])
    bx, by = g.math('FLOOR', g.div(px, blk)), g.math('FLOOR', g.div(py, blk))
    x0, y0 = g.math('FLOORED_MODULO', bx, 2.0), g.math('FLOORED_MODULO', by, 2.0)
    x1 = g.math('FLOORED_MODULO', g.math('FLOOR', g.mul(bx, 0.5)), 2.0)
    y1 = g.math('FLOORED_MODULO', g.math('FLOOR', g.mul(by, 0.5)), 2.0)
    b0 = g.math('MULTIPLY_ADD', g.math('FLOORED_MODULO', g.add(x0, y0), 2.0), 2.0, y0)
    b1 = g.math('MULTIPLY_ADD', g.math('FLOORED_MODULO', g.add(x1, y1), 2.0), 2.0, y1)
    th = g.math('MULTIPLY_ADD', g.math('MULTIPLY_ADD', b0, 4.0, b1), 1.0 / 16.0, 1.0 / 32.0)
    # 32 levels with no amount (hardly there) down to the Levels knob at full amount
    n1 = g.math('MAXIMUM', g.sub(g.math('ROUND', g.sub(32.0, g.mul(g.sub(32.0, p[0]), g.clamp01(A)))), 1.0), 1.0)
    nv = g.vec(n1, n1, n1)
    img = g.vmath('MAXIMUM', img, (0.0, 0.0, 0.0))
    d = g.vmath('DIVIDE', img, g.vmath('ADD', img, (SEEN, SEEN, SEEN)))
    q = g.vmath('FLOOR', g.vmath('MULTIPLY_ADD', d, nv, g.vec(th, th, th)))
    q = g.vmath('MINIMUM', g.vmath('DIVIDE', q, nv), (0.985, 0.985, 0.985))
    rest = g.vmath('MULTIPLY_ADD', q, (-1.0, -1.0, -1.0), (1.0, 1.0, 1.0))           # back to linear: SEEN q / (1 - q)
    return g.keep_alpha(g.vmath('DIVIDE', g.vmath('SCALE', q, scale=SEEN), rest), I)


def _zoom_flow(g, I, A, p):
    """v38 (round 11 on Memory Kaleidoscope: "can we be moving forward possibly"): an endless zoom - the picture z
    times nearer, z doubling every Seconds, crossfaded into the same picture at half that (which is where the first one
    started) so the loop never shows; outside the frame the picture mirrored."""
    u, v = g.uv(I)
    sec, _ = g.time()
    f = g.math('FRACT', g.mul(g.div(sec, g.math('MAXIMUM', p[0], 0.1)), p[1]))

    def mirror(x):
        return g.sub(1.0, g.math('ABSOLUTE', g.sub(1.0, g.math('FLOORED_MODULO', x, 2.0))))

    def zoomed(z):
        return g.sample(I, mirror(g.add(g.div(g.sub(u, 0.5), z), 0.5)), mirror(g.add(g.div(g.sub(v, 0.5), z), 0.5)))
    near = zoomed(g.math('POWER', 2.0, f))
    far = zoomed(g.math('POWER', 2.0, g.sub(f, 1.0)))
    out = g.mix(near, far, f)
    return g.keep_alpha(g.mix(I, out, g.clamp01(A)), I)


def _seen_rgb(h):
    """A '#rrggbb' as the 0..1 values the dither's levels work in (how bright it looks through Mixxer's view)."""
    h = h.lstrip('#')
    return tuple(min(int(h[i:i + 2], 16) / 255.0, 0.985) for i in (0, 2, 4))


ID_RLP = ('#ff4a1c', '#a6ff2b', '#7b2dff')                 # the original's custom R, G, B: orange-red, lime, purple
ID_GREENS = ('#081820', '#346856', '#88c070', '#e0f8d0')   # a handheld's four greens, darkest first


def _instant_dither(g, I, A, p, C):
    """v38: Krysidian's Instant Dither, after the instant-dither skill's rebuild (its reference/technique.md, read, not
    run): Box Sharpen 0.2 -> Pixelate (each block the average of its pixels) -> the colour straight (alpha divided
    out) -> its levels spaced as you see them -> a 4x4 Bayer threshold per block (bit-interleaved, from the bottom left)
    -> floor(c (N - 1) + t) / (N - 1) -> back to linear. His rebuild spaces the levels with 1/2.2 for Blender's Standard
    view; Mixxer looks through AgX, so here they are spaced as SEEN says (v / (v + SEEN)), which keeps the highlights
    over 1. The palettes work on those seen values: RLP sums r, g, b times his orange-red, lime and purple; TINT, GREENS
    and GREY quantize the brightness only (GREENS in four levels, whatever Color Amount says). Amount up to 1 fades it
    in; a hit above 1 makes the blocks up to twice as big."""
    _, ry = g.res(I)
    a = g.clamp01(A)
    hit = g.clamp01(g.sub(A, 1.0))
    blk = g.math('MAXIMUM', g.math('ROUND', g.mul(g.mul(p[0], g.add(hit, 1.0)), g.div(ry, 1080.0))), 1.0)
    sh = g.node('CompositorNodeFilter', Image=I, Factor=0.2)
    try:
        sh.inputs['Type'].default_value = 'Box Sharpen'
    except Exception:
        pass
    pix = g.node('CompositorNodePixelate', Color=sh.outputs['Image'])
    g._set(pix.inputs['Size'], blk)
    img = pix.outputs['Color']
    r, gr, b, al = g.rgba(img)
    sa = g.math('MAXIMUM', al, 1e-5)
    col = g.vmath('MAXIMUM', g.vmath('DIVIDE', g.vec(r, gr, b), g.vec(sa, sa, sa)), (0.0, 0.0, 0.0))
    pal = p[2]

    def sel(k):
        return g.math('LESS_THAN', g.math('ABSOLUTE', g.sub(pal, float(k))), 0.5)
    mono = g.math('GREATER_THAN', pal, 1.5)               # TINT, GREENS, GREY: the brightness only
    lum = g.lum(g.comb(*g.xyz(col)))
    src = g.vmath('ADD', g.vmath('SCALE', col, scale=g.sub(1.0, mono)), g.vmath('SCALE', g.vec(lum, lum, lum),
                                                                                scale=mono))
    d = g.vmath('DIVIDE', src, g.vmath('ADD', src, (SEEN, SEEN, SEEN)))
    # the 4x4 Bayer threshold of the block: m(x, y) = 2 |x - y| + y on its bits
    px, py = g.pixel(img)
    bx, by = g.math('FLOOR', g.div(px, blk)), g.math('FLOOR', g.div(py, blk))
    x0, y0 = g.math('FLOORED_MODULO', bx, 2.0), g.math('FLOORED_MODULO', by, 2.0)
    x1 = g.math('FLOORED_MODULO', g.math('FLOOR', g.mul(bx, 0.5)), 2.0)
    y1 = g.math('FLOORED_MODULO', g.math('FLOOR', g.mul(by, 0.5)), 2.0)
    fine = g.math('MULTIPLY_ADD', g.math('ABSOLUTE', g.sub(x0, y0)), 2.0, y0)
    coarse = g.math('MULTIPLY_ADD', g.math('ABSOLUTE', g.sub(x1, y1)), 2.0, y1)
    th = g.math('MULTIPLY_ADD', g.math('MULTIPLY_ADD', fine, 4.0, coarse), 1.0 / 16.0, 1.0 / 32.0)
    steps = g.math('MAXIMUM', g.sub(g.math('ROUND', p[1]), 1.0), 1.0)
    gs = sel(3)
    steps = g.math('MULTIPLY_ADD', g.sub(3.0, steps), gs, steps)       # (the greens: four levels)
    q = g.vmath('FLOOR', g.vmath('MULTIPLY_ADD', d, g.vec(steps, steps, steps), g.vec(th, th, th)))
    q = g.vmath('MINIMUM', g.vmath('DIVIDE', q, g.vec(steps, steps, steps)), (1.0, 1.0, 1.0))
    qx, qy, qz = g.xyz(q)
    # the palettes, on the seen values
    rlp = None
    for comp, h in zip((qx, qy, qz), ID_RLP):
        t = g.vmath('SCALE', _seen_rgb(h), scale=comp)
        rlp = t if rlp is None else g.vmath('ADD', rlp, t)
    tint = g.vmath('SCALE', g.vmath('POWER', g.vmath('MAXIMUM', C, (0.0, 0.0, 0.0)), (1 / 2.2, 1 / 2.2, 1 / 2.2)),
                   scale=qx)
    k = g.math('ROUND', g.mul(qx, 3.0))
    greens = _seen_rgb(ID_GREENS[0])
    for i, h in enumerate(ID_GREENS[1:]):
        greens = g.mix(greens + (1.0,) if isinstance(greens, tuple) else greens, _seen_rgb(h) + (1.0,),
                       g.math('GREATER_THAN', k, i + 0.5))
    out = g.mix(q, rlp, sel(1))
    out = g.mix(out, tint, sel(2))
    out = g.mix(out, greens, gs)
    out = g.mix(out, g.vec(qx, qx, qx), sel(4))
    out = g.vmath('MINIMUM', g.vmath('MAXIMUM', out, (0.0, 0.0, 0.0)), (0.985, 0.985, 0.985))
    lin = g.vmath('DIVIDE', g.vmath('SCALE', out, scale=SEEN), g.vmath('SUBTRACT', (1.0, 1.0, 1.0), out))
    return g.keep_alpha(g.mix(I, lin, a), I)


def _focus_lines(g, I, A, p, C):
    """TheMathewFlames' anime focus lines (fx.py focus_lines), on the screen: every sector round the middle may hold
    a line with its own width, place and start, rolled again every 2 frames. Amount = opacity; the hits also bring
    more lines and push them further in."""
    u, v = g.uv(I)
    asp, _, ry = g.aspect(I)
    x, y = g.mul(g.sub(u, 0.5), asp), g.sub(v, 0.5)
    r = g.vmath('LENGTH', g.vec(x, y))
    rho = g.div(r, g.mul(g.math('SQRT', g.math('MULTIPLY_ADD', asp, asp, 1.0)), 0.5))    # 0 middle .. 1 corner
    sec = g.math('MULTIPLY_ADD', g.math('ARCTAN2', y, x), LINES / (2 * math.pi), LINES)
    _, frame = g.time()
    wn = g.N.new('ShaderNodeTexWhiteNoise')
    wn.noise_dimensions = '2D'
    g._set(wn.inputs['Vector'], g.vec(g.math('FLOOR', sec), g.math('FLOOR', g.mul(frame, 0.5))))
    r1, r2, r3, _ = g.rgba(wn.outputs['Color'])
    a = g.clamp01(A)
    on = g.math('LESS_THAN', r1, g.mul(p[0], g.math('MULTIPLY_ADD', a, 0.5, 0.5)))
    inner = g.math('MAXIMUM', g.math('MULTIPLY_ADD', g.math('MINIMUM', A, 2.0), -0.12, p[1]), 0.0)
    start = g.math('MULTIPLY_ADD', wn.outputs['Value'], 0.35, inner)
    half = g.mul(g.mul(g.math('MULTIPLY_ADD', r2, 0.34, 0.06), g.map_range(rho, start, g.add(start, 0.3))), p[2])
    # anti-aliased in pixels: a sector is 2 pi r / LINES frame heights wide here
    pxs = g.mul(r, g.mul(ry, 2 * math.pi / LINES))
    off = g.math('ABSOLUTE', g.sub(g.math('FRACT', sec), g.math('MULTIPLY_ADD', r3, 0.5, 0.25)))
    hp = g.mul(half, pxs)
    line = g.clamp01(g.math('MINIMUM', g.add(hp, hp), g.math('MULTIPLY_ADD', g.sub(half, off), pxs, 0.5)))
    return g.keep_alpha(g.mix(I, g.paper(C), g.mul(g.mul(line, on), a)), I)


def _halftone(g, I, A, p):
    """TheMathewFlames' halftone (his toon shader's screen dots) on the picture: a screen of cells turned by Angle,
    each a round dot sized by the light of its cell (the picture averaged over about a cell, read at its centre)."""
    ic = g.node('CompositorNodeImageCoordinates', Image=I)
    res = g.node('CompositorNodeImageInfo', Image=I).outputs['Resolution']
    ry = g.xyz(res)[1]
    s = g.mul(g.math('MAXIMUM', g.mul(p[0], g.div(ry, 1080.0)), 2.0),
              g.math('MULTIPLY_ADD', g.clamp01(g.sub(A, 1.0)), 0.5, 1.0))
    mid_px = g.vmath('SCALE', res, scale=0.5)
    q = g.vmath('SUBTRACT', g.vmath('ADD', ic.outputs['Pixel'], (0.5, 0.5, 0.0)), mid_px)
    ang = g.mul(p[2], math.pi / 180.0)
    cell = g.vmath('SCALE', g.turn(q, ang), scale=g.div(1.0, s))
    mid = g.vmath('ADD', g.vmath('FLOOR', cell), (0.5, 0.5, 0.0))
    d = g.vmath('DISTANCE', cell, mid)
    at = g.vmath('ADD', g.turn(g.vmath('SCALE', mid, scale=s), g.mul(ang, -1.0)), mid_px)
    uv = g.vmath('MULTIPLY_ADD', g.vmath('DIVIDE', at, res), (1.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    hs = g.mul(s, 0.5)
    b = g.node('CompositorNodeBlur', Image=I, Size=g.vec(hs, hs, 0.0))
    b.inputs['Type'].default_value = 'Tent'          # looks like a box over the cell here, at half the CPU time
    m = g.node('CompositorNodeMapUV', Image=b.outputs['Image'], UV=uv)
    for k in ('Extension X', 'Extension Y'):
        m.inputs[k].default_value = 'Extend'
    col = m.outputs['Image']
    # glowing dots grow with the light (his 0..0.62 of a cell, lifted: a thin line only lights part of its cell); ink
    # dots grow with the dark, up to solid
    lit = g.math('POWER', g.map_range(g.seen(g.lum(col)), 0.04, 0.75), 0.6)
    r = g.map_range(lit, 0.0, 1.0, g.mul(p[1], 0.75), g.math('MULTIPLY_ADD', p[1], -0.62, 0.62))
    rs = g.mul(r, s)
    dot = g.clamp01(g.math('MINIMUM', g.add(rs, rs), g.math('MULTIPLY_ADD', g.sub(r, d), s, 0.5)))
    hsv = g.node('CompositorNodeSeparateColor', Image=col)
    hsv.mode = 'HSV'
    full = g.node('CompositorNodeCombineColor', Red=hsv.outputs[0], Green=hsv.outputs[1], Blue=1.25)
    full.mode = 'HSV'
    glow = g.mix((0.0, 0.0, 0.0, 1.0), full.outputs['Image'], dot)
    ink = g.mix(g.mix(PAPER, full.outputs['Image'], 0.5, 'MULTIPLY'), (INK * 2.5, INK * 2.3, INK * 2.1, 1.0), dot)
    return g.keep_alpha(g.mix(I, g.mix(glow, ink, p[1]), g.clamp01(A)), I)


def _impact(g, I, A, p, C):
    """TheMathewFlames' impact frames (fx4.py impact_sequence): the picture through a hard threshold (white above,
    #080808 below), the shapes white (flash) or black (silhouette), over his burst of rays (impact_burst) in the
    effect's colour, all drawn again every 2 frames."""
    bit = g.clamp01(g.math('MULTIPLY_ADD', g.sub(g.seen(g.lum(I)), p[0]), 40.0, 0.5))
    _, frame = g.time()
    two = g.math('FLOOR', g.mul(frame, 0.5))
    u, v = g.uv(I)
    asp, _, _ = g.aspect(I)
    x, y = g.mul(g.sub(u, 0.5), asp), g.sub(v, 0.5)
    ang = g.math('ARCTAN2', y, x)
    t = g.mul(two, 0.73)
    spikes = g.noise3(g.vec(g.mul(g.math('COSINE', ang), 9.0), g.mul(g.math('SINE', ang), 9.0), t), 4.0, 0.7)
    grit = g.noise3(g.vec(g.mul(x, 30.0), g.mul(y, 30.0), t), 2.0, 0.5)
    reach = g.math('MAXIMUM', g.mul(p[1], 1.6), 0.001)          # Burst 0.6: his size; 1: rays to the frame's edges
    f = g.math('MULTIPLY_ADD', spikes, 1.1,
               g.math('MULTIPLY_ADD', grit, 0.15, g.mul(g.div(g.vmath('LENGTH', g.vec(x, y)), reach), -1.25)))
    # silhouette: style 1, or style 2 on every other pair of frames
    swap = g.math('FLOORED_MODULO', two, 2.0)
    sil = g.math('MULTIPLY_ADD', g.math('GREATER_THAN', p[2], 1.5), g.sub(swap, 1.0), g.math('GREATER_THAN', p[2], 0.5))
    white, ink = (WHITE, WHITE, WHITE, 1.0), (INK, INK, INK, 1.0)
    hot = g.vmath('MULTIPLY_ADD', C, (1.2, 1.2, 1.2), (0.04, 0.04, 0.04))     # brighter, not paler: AgX bleaches
    # past the rays: black behind white shapes, paper behind black ones; the white-hot core only behind silhouettes
    back = g.mix(ink, white, sil)
    for edge, col in ((0.12, g.vmath('SCALE', C, scale=0.25)), (0.22, C), (0.38, hot),
                      (0.55, g.mix(hot, (WHITE, WHITE * 0.97, WHITE * 0.9, 1.0), sil))):
        back = g.mix(back, col, g.math('GREATER_THAN', f, edge))
    shape = g.mix(white, (INK * 0.66, INK * 0.66, INK * 0.66, 1.0), sil)
    return g.keep_alpha(g.mix(I, g.mix(back, shape, bit), g.clamp01(A)), I)


def _paint(g, I, A, p):
    rx, _ = g.res(I)
    size = g.math('MAXIMUM', g.mul(g.mul(g.clamp01(A), p[0]), g.div(rx, 1920.0)), 1.0)
    n = g.node('CompositorNodeKuwahara', Image=I, Size=size, Sharpness=p[1])
    try:
        n.inputs['Type'].default_value = 'Anisotropic'
    except Exception:
        pass
    return g.keep_alpha(n.outputs['Image'], I)


BUILD = {'rgb_split': _rgb_split, 'glitch': _glitch, 'pixelate': _pixelate, 'zoom_punch': _zoom_punch,
         'shake': _shake, 'spin': _spin, 'wave_warp': _wave_warp, 'hue_shift': _hue_shift, 'invert': _invert,
         'mono': _mono, 'color_flash': _color_flash, 'tint': _tint, 'posterize': _posterize, 'red_key': _red_key,
         'tube': _tube, 'strobe': _strobe,
         'glow': _glow, 'streaks': _streaks, 'sunbeams': _sunbeams, 'rays': _rays, 'blur': _blur, 'zoom_blur': _zoom_blur,
         'lens_warp': _lens_warp, 'vignette': _vignette, 'letterbox': _letterbox, 'scanlines': _scanlines,
         'edges': _edges, 'mirror': _mirror, 'kaleido': _kaleido, 'tile': _tile, 'dither': _dither,
         'instant_dither': _instant_dither, 'zoom_flow': _zoom_flow, 'focus_lines': _focus_lines, 'halftone': _halftone, 'impact': _impact,
         'paint': _paint}


def build_group(fid, vtype):
    v = VFX[vtype]
    nt = bpy.data.node_groups.new('MXV %s %s' % (fid, v['name']), 'CompositorNodeTree')
    it = nt.interface
    it.new_socket(name='Image', in_out='INPUT', socket_type='NodeSocketColor')
    it.new_socket(name='Amount', in_out='INPUT', socket_type='NodeSocketFloat')
    for k in ('P1', 'P2', 'P3'):
        it.new_socket(name=k, in_out='INPUT', socket_type='NodeSocketFloat')
    if v['color'] is not None:
        it.new_socket(name='Color', in_out='INPUT', socket_type='NodeSocketColor')
    it.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    g = GB(nt)
    I = g.inp('Image')
    A = g.inp('Amount')
    p = [g.inp('P1'), g.inp('P2'), g.inp('P3')]
    fn = BUILD[vtype]
    out = fn(g, I, A, p, g.inp('Color')) if v['color'] is not None else fn(g, I, A, p)
    g.L.new(out, g.go.inputs['Image'])
    nt['mx_vfx'] = vtype
    nt['mx_vfx_id'] = fid
    g.go.location = ((g.x + 2) * 170, 0)
    return nt


# ====================================================================================== the compositor chain
def comp_tree(scene=None):
    sc = scene or bpy.context.scene
    return getattr(sc, 'compositing_node_group', None)


def ensure_anchors(nt):
    """'MX VFX In' / 'MX VFX Out' reroutes after the grade, before the alpha step (inserted into older trees)."""
    N, L = nt.nodes, nt.links
    rin, rout = N.get('MX VFX In'), N.get('MX VFX Out')
    if rin is not None and rout is not None:
        return rin, rout
    sa = N.get('MX Alpha')
    out = next((n for n in N if n.bl_idname == 'NodeGroupOutput'), None)
    if sa is not None and sa.inputs['Image'].links:
        src = sa.inputs['Image'].links[0].from_socket
    elif out is not None and out.inputs[0].links:
        src = out.inputs[0].links[0].from_socket
    else:
        return None, None
    targets = [lk.to_socket for lk in list(L) if lk.from_socket == src]
    rin = N.new('NodeReroute')
    rin.name = rin.label = 'MX VFX In'
    rout = N.new('NodeReroute')
    rout.name = rout.label = 'MX VFX Out'
    loc = src.node.location
    rin.location = (loc[0] + 200, loc[1] - 260)
    rout.location = (loc[0] + 420, loc[1] - 260)
    for lk in [lk for lk in list(L) if lk.from_socket == src]:
        L.remove(lk)
    L.new(src, rin.inputs[0])
    L.new(rin.outputs[0], rout.inputs[0])
    for t in targets:
        L.new(rout.outputs[0], t)
    return rin, rout


def ordered_items():
    """[(lane, item)] in mixer order: stems left to right, the song channels, SFX, then the Stereo Out."""
    from . import logicui
    d = fx.view().get('visual', {})
    lanes = [ln for ln in logicui.STEM_ORDER if ln in d] + [ln for ln in d if ln not in logicui.STEM_ORDER and
                                                           ln not in ('song', 'sfx', 'master')]
    lanes += [ln for ln in ('song', 'sfx', 'master') if ln in d]
    out = []
    for ln in lanes:
        for it in d.get(ln, []):
            out.append((ln, it))
    return out


def _default_channel(lane, vtype):
    """A sensible channel for a new Visual FX on this lane."""
    from . import bake, logicui
    sc = bpy.context.scene
    ac = bpy.data.objects.get('AUDIO_CTRL')
    have = set(ac.get('mx_channels', [])) if ac is not None else set()
    pref = VFX[vtype].get('ch')
    if pref and pref not in ('hit', 'level') and pref in have:
        return pref
    if lane == 'song':
        for c in ('beat_pulse', 'bar_pulse', 'drop', 'energy'):
            if c in have:
                return c
    if lane == 'sfx':
        return 'sfx_hit' if 'sfx_hit' in have else 'sfx'
    if lane.startswith('aud'):           # an audio track: its hits (measured by the FX job)
        return lane + '_hit'
    chans = logicui.channels_of(sc, lane) if lane not in ('master',) else []
    if not chans:
        for c in ('kick', 'beat_pulse', 'mix'):
            if c in have:
                return c
        return next(iter(sorted(have)), 'kick')
    meta = (bake.song_cached(sc) or {}).get('channels', {})
    hits = [c for c in chans if meta.get(c, {}).get('kind') == 'HITS']
    gates = [c for c in chans if meta.get(c, {}).get('kind') == 'GATE']
    if pref == 'level':
        lv = [c for c in chans if meta.get(c, {}).get('kind') == 'LEVEL']
        return (lv or hits or chans)[0]
    return (hits or gates or chans)[0]


def add(lane, vtype):
    item = fx.add(lane, vtype, 'visual')
    fid = item['id']
    o = fx.fx_obj(create=True)
    o[fx.pkey(fid, 'ch')] = _default_channel(lane, vtype)
    sync(bpy.context.scene)
    ensure_viewport_compositor()
    return item


def remove_node(fid, scene=None):
    nt = comp_tree(scene)
    if nt is None:
        return
    n = nt.nodes.get('MXV ' + fid)
    if n is not None:
        grp = n.node_tree
        _unlink_rebuild(nt, n)
        if grp is not None and grp.users == 0:
            bpy.data.node_groups.remove(grp)


def _unlink_rebuild(nt, n):
    try:
        nt.nodes.remove(n)
    except Exception:
        pass


def _drive_node(nt, node, fid, vtype):
    o = fx.fx_obj(create=True)
    ac = bpy.data.objects.get('AUDIO_CTRL')
    ch = str(o.get(fx.pkey(fid, 'ch'), '') or '')
    if ac is not None and ch and ch not in ac.keys():
        stage._ensure_channel_props([ch])
    path = node.inputs['Amount'].path_from_id('default_value')
    if ac is not None and ch:
        vars_ = {'b': (o, '["%s"]' % fx.pkey(fid, 'base')), 'd': (o, '["%s"]' % fx.pkey(fid, 'depth')),
                 'c': (ac, '["%s"]' % ch), 'g': (ac, '["%s_gain"]' % ch)}
        expr = 'b + d * clamp(c * g, 0.0, 2.0)'
        if fx.pkey(fid, 'gate') in o.keys():          # 'Drops only': times the song's drop envelope when it's on
            if 'drop' not in ac.keys():
                stage._ensure_channel_props(['drop'])
            vars_.update(w=(o, '["%s"]' % fx.pkey(fid, 'gate')), r=(ac, '["drop"]'))
            expr = '(%s) * (1.0 - w + w * r)' % expr
        stage.drive(nt, path, expr, vars_)
    else:
        stage.drive(nt, path, 'b', {'b': (o, '["%s"]' % fx.pkey(fid, 'base'))})
    for i, k in enumerate(('p1', 'p2', 'p3')):
        if fx.pkey(fid, k) in o.keys():
            stage.drive(nt, node.inputs['P%d' % (i + 1)].path_from_id('default_value'), 'p',
                        {'p': (o, '["%s"]' % fx.pkey(fid, k))})
    if VFX[vtype]['color'] is not None and fx.pkey(fid, 'color') in o.keys() and 'Color' in node.inputs:
        cp = node.inputs['Color'].path_from_id('default_value')
        for i in range(3):
            stage.drive(nt, cp, 'c', {'c': (o, '["%s"][%d]' % (fx.pkey(fid, 'color'), i))}, index=i)
    node['mx_ch'] = ch
    o.update_tag()
    if ac is not None:
        ac.update_tag()
    revalidate(nt)


def revalidate(nt):
    """Drivers Blender gave up on (one failed evaluation, e.g. before a new property reached the evaluated
    copy) are switched back on: they read the music again on the next frame."""
    ad = nt.animation_data if nt is not None else None
    if ad is None:
        return 0
    n = 0
    for fc in ad.drivers:
        if fc.data_path.startswith('nodes["MXV ') and not fc.driver.is_valid:
            try:
                fc.driver.is_valid = True
                n += 1
            except Exception:
                pass
    return n


def sync(scene=None):
    """Make the compositor match the Visual FX slots: a node per item (built once), in order, bypassed items
    muted, removed items gone."""
    sc = scene or bpy.context.scene
    nt = comp_tree(sc)
    if nt is None:
        try:
            from . import ssbridge
            if ssbridge.connected(sc):          # a StemSync scene: a plain pass-through, not Mixxer's grade
                ssbridge.ensure_compositor(sc)
            else:
                stage.compositor()
            nt = comp_tree(sc)
        except Exception as e:
            print('Mixxer VFX: no compositor', e)
            return False
    try:
        stage.fast_vignette(nt)
    except Exception as e:
        print('Mixxer VFX: vignette', e)
    rin, rout = ensure_anchors(nt)
    if rin is None:
        return False
    items = ordered_items()
    want = {'MXV ' + it['id'] for _, it in items}
    for n in [n for n in nt.nodes if n.name.startswith('MXV ') and n.name not in want]:
        grp = n.node_tree if n.bl_idname == 'CompositorNodeGroup' else None
        nt.nodes.remove(n)
        if grp is not None and grp.users == 0:
            bpy.data.node_groups.remove(grp)
    chain = []
    o = fx.fx_obj(create=True)
    for i, (ln, it) in enumerate(items):
        fid, vtype = it['id'], it['type']
        fx.ensure_params(fid, param_specs(vtype))
        n = nt.nodes.get('MXV ' + fid)
        if n is None or n.node_tree is None or n.node_tree.get('mx_vfx') != vtype:
            if n is not None:
                nt.nodes.remove(n)
            n = nt.nodes.new('CompositorNodeGroup')
            n.node_tree = build_group(fid, vtype)
            n.name = 'MXV ' + fid
            n.label = VFX[vtype]['name']
            n['mx_ch'] = None
        n.location = (rin.location[0] + 40 + 220 * i, rin.location[1] - 160)
        if n.get('mx_ch') != str(o.get(fx.pkey(fid, 'ch'), '')) or not _has_driver(nt, n):
            _drive_node(nt, n, fid, vtype)
        n.mute = not it.get('on', True)
        chain.append(n)
    L = nt.links
    for lk in list(rin.outputs[0].links):
        L.remove(lk)
    for lk in list(rout.inputs[0].links):
        L.remove(lk)
    for n in chain:
        for lk in list(n.inputs['Image'].links):
            L.remove(lk)
    prev = rin.outputs[0]
    for n in chain:
        L.new(prev, n.inputs['Image'])
        prev = n.outputs['Image']
    L.new(prev, rout.inputs[0])
    rout.location = (rin.location[0] + 80 + 220 * len(chain), rin.location[1])
    sc.render.use_compositing = True
    revalidate(nt)
    return True


def _has_driver(nt, node):
    ad = nt.animation_data
    if ad is None:
        return False
    path = node.inputs['Amount'].path_from_id('default_value')
    return any(d.data_path == path for d in ad.drivers)


def set_channel(fid, ch):
    o = fx.fx_obj(create=True)
    o[fx.pkey(fid, 'ch')] = ch
    sync(bpy.context.scene)


def ensure_viewport_compositor(screen_only=False):
    """Every 3D view in Mixxer's workspaces shows the compositor (the grade and the Visual FX), like a render."""
    try:
        for w in bpy.context.window_manager.windows:
            for a in w.screen.areas:
                if a.type == 'VIEW_3D':
                    sp = a.spaces.active
                    if getattr(sp.shading, 'use_compositor', 'ALWAYS') != 'ALWAYS':
                        sp.shading.use_compositor = 'ALWAYS'
        if not screen_only:
            for scr in bpy.data.screens:
                for a in scr.areas:
                    if a.type == 'VIEW_3D':
                        sp = a.spaces.active
                        if getattr(sp.shading, 'use_compositor', 'ALWAYS') != 'ALWAYS':
                            sp.shading.use_compositor = 'ALWAYS'
    except Exception as e:
        print('Mixxer VFX: viewport compositor', e)


def _resync_timer():
    """After a file loads (or the grade is rebuilt), make sure the compositor has the Visual FX."""
    from .output import rendering
    if rendering():
        return 2.0
    try:
        sc = bpy.context.scene
        if sc is not None and fx.fx_obj() is not None and fx.view().get('visual'):
            nt = comp_tree(sc)
            want = {'MXV ' + it['id'] for _, it in ordered_items()}
            have = {n.name for n in nt.nodes if n.name.startswith('MXV ')} if nt is not None else set()
            if want != have or (nt is not None and (nt.nodes.get('MX VFX In') is None)):
                sync(sc)
            else:
                revalidate(nt)
    except Exception as e:
        print('Mixxer VFX resync:', e)
    return 1.0


def register():
    if not bpy.app.timers.is_registered(_resync_timer):
        bpy.app.timers.register(_resync_timer, first_interval=2.0, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(_resync_timer):
        bpy.app.timers.unregister(_resync_timer)


from . import vfxgrades  # noqa: E402,F401  (v47: the Color Corrections' grades - Color Grade, VHS, Film, Oil ...)
from . import vfxgrades2  # noqa: E402,F401  (v48: more of them - Color Tones, Stained Glass, Pop Art ...)
from . import vfxcrt  # noqa: E402,F401  (v49: the tube - Phosphor Mask, Scan Beam, Tube Glass ... X-Ray)
from . import vfxscreens  # noqa: E402,F401  (v50: the screens and the glitches - LCD Panel ... Corruption)
from . import vfxcodes  # noqa: E402,F401  (v51: codes and signals - ASCII Art ... Packet Loss)
