"""Layer surfaces: what a visualizer is made of. Dark Metal is the house look (materials.viz_material); the others
come from the artists' techniques (not their scenes):

  HOLOGRAM  Max Hay: emission is never flat - code rows and scan bands inside a see-through glowing skin, its
            edges brightest (Layer Weight Facing), the live frame hot and the history at about a tenth
  RIM       Ducky 3D: a dark tile with a bright rim and a hot core (Facing through a crunched ramp): only the loud
            parts light up, the rest stays a dim edge ("never ship flat emission")
  CHROME    Y2K: liquid chrome with a thin-film sheen, glowing only on the peaks
  EMBER     XVNI: charcoal with glowing cracks that flicker and cool as they age (the bonfire's embers)
  PHOSPHOR  wo1fs: a CRT trace - one dull tint, scan lines fixed to the screen, kept under AgX's white card
  TRITONE   wo1fs: black -> blood red -> white by loudness (the Garrucha tritone), matte, no reflections
  HALFTONE  TheMathewFlames: glowing dots on black in a grid fixed to the screen (turned 30 degrees), each dot as big
            as it is loud - big dots on the peaks, pin-points where it is quiet; or his print: ink dots on the accent

Every surface keeps the knobs the panel, the reactions and My Looks know (MX Accent, MX Hot, MX Glow, MX Base Glow,
MX Gamma, MX Age Fade, MX Roughness) and reads the attributes every visualizer stores (mx_val, mx_age, mx_glow,
mx_kick), so any layer can wear any surface. A surface's own knobs: see EXTRA_VALUES / EXTRA_COLORS.
"""
import math

import bpy

from . import materials
from .materials import PALETTES, lin

KINDS = [
    ('METAL', 'Dark Metal', 'Worn dark metal glowing in the accent where the audio is loud (the house look)'),
    ('HOLOGRAM', 'Hologram', 'Max Hay: a see-through glowing skin with code rows and scan bands, edges brightest'),
    ('RIM', 'Rim Light', 'Ducky 3D: dark tiles with a bright rim and a hot core: only the loud parts light up'),
    ('CHROME', 'Chrome', 'Y2K: liquid chrome with a thin-film sheen, glowing on the peaks'),
    ('EMBER', 'Embers', 'XVNI: charcoal with glowing cracks that flicker and cool as they age'),
    ('PHOSPHOR', 'Phosphor', 'wo1fs: a CRT trace in one dull tint with scan lines fixed to the screen'),
    ('TRITONE', 'Tritone', 'wo1fs: black, blood red and white by loudness: matte, no reflections'),
    ('HALFTONE', 'Halftone', 'TheMathewFlames: glowing dots fixed to the screen, big where it is loud, pin-points '
                             'where it is quiet (or ink dots on the accent)'),
]
LABEL = {k: lab for k, lab, _d in KINDS}
# the knobs some surfaces add (presets save them, the panel draws them)
EXTRA_VALUES = [('MX Pattern', 'Pattern'), ('MX Edge', 'Edge Glow'), ('MX Film', 'Thin Film (nm)'),
                ('MX Flicker', 'Flicker'), ('MX Scanlines', 'Scan Lines'), ('MX Alpha', 'Opacity'),
                ('MX Dots', 'Dot Cells'), ('MX Ink', 'Ink')]
EXTRA_COLORS = [('MX Chrome', 'Chrome'), ('MX Tone Low', 'Shadows'), ('MX Tone Mid', 'Mids'),
                ('MX Tone High', 'Highlights')]


def kind_of(mat):
    return str(mat.get('mx_kind', 'METAL')) if mat is not None else 'METAL'


# ------------------------------------------------------------------------------------ the shared drive
class _T:
    """Node helpers for one material tree."""

    def __init__(self, m):
        self.nt = m.node_tree
        self.N, self.L = self.nt.nodes, self.nt.links

    def node(self, idname, loc=(0, 0), **props):
        n = self.N.new(idname)
        n.location = loc
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def link(self, a, b):
        self.L.new(a, b)

    def math(self, op, a, b=None, loc=(0, 0), clamp=False):
        n = self.node('ShaderNodeMath', loc, operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if isinstance(v, bpy.types.NodeSocket):
                self.link(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n.outputs[0]

    def attr(self, name, loc):
        a = self.node('ShaderNodeAttribute', loc)
        a.attribute_type, a.attribute_name = 'GEOMETRY', name
        return a.outputs['Fac']

    def mix_rgb(self, fac, a, b, loc=(0, 0), blend='MIX'):
        n = self.node('ShaderNodeMix', loc, data_type='RGBA', blend_type=blend, clamp_factor=True)
        for ident, v in (('Factor_Float', fac), ('A_Color', a), ('B_Color', b)):
            s = next(x for x in n.inputs if x.identifier == ident)
            if isinstance(v, bpy.types.NodeSocket):
                self.link(v, s)
            else:
                s.default_value = v
        return next(x for x in n.outputs if x.identifier == 'Result_Color')

    def ramp(self, fac, stops, loc=(0, 0), interp='LINEAR'):
        r = self.node('ShaderNodeValToRGB', loc)
        r.color_ramp.interpolation = interp
        els = r.color_ramp.elements
        while len(els) > 1:
            els.remove(els[-1])
        els[0].position, els[0].color = stops[0][0], tuple(stops[0][1])
        for pos, col in stops[1:]:
            e = els.new(pos)
            e.color = tuple(col)
        self.link(fac, r.inputs['Fac'])
        return r


def _new(name, kind):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m['mixxer'] = 1
    m['mx_kind'] = kind
    m.node_tree.nodes.clear()
    return m


def _core(t, palette, glow, base_glow=0.02, gamma=2.0, fade=0.9, rough=0.34):
    """The visualizer drive every surface shares (as viz_material): the knobs, the colour (accent -> hot at the
    peaks) and the strength glow * (base + value^gamma) * (1 - fade * age) * mx_glow. -> dict of sockets."""
    acc, hot = PALETTES.get(palette, PALETTES['BLOOD'])[:2]
    val = t.attr('mx_val', (-900, 200))
    age = t.attr('mx_age', (-900, -60))
    gl = t.attr('mx_glow', (-100, -420))
    k = {}
    for nm, v, loc in (('MX Glow', glow, (-400, -300)), ('MX Base Glow', base_glow, (-400, -400)),
                       ('MX Gamma', gamma, (-700, 40)), ('MX Age Fade', fade, (-700, -160)),
                       ('MX Roughness', rough, (100, 120))):
        n = t.node('ShaderNodeValue', loc)
        n.name = n.label = nm
        n.outputs[0].default_value = v
        k[nm] = n.outputs[0]
    for nm, col, loc in (('MX Accent', acc, (-700, 420)), ('MX Hot', hot, (-700, 260))):
        n = t.node('ShaderNodeRGB', loc)
        n.name = n.label = nm
        n.outputs[0].default_value = lin(col) + (1.0,)
        k[nm] = n.outputs[0]
    cl = t.node('ShaderNodeClamp', (-700, 160))
    cl.inputs['Max'].default_value = 1.5
    t.link(val, cl.inputs['Value'])
    shaped = t.math('POWER', cl.outputs[0], k['MX Gamma'], (-500, 160))
    color = t.mix_rgb(shaped, k['MX Accent'], k['MX Hot'], (-260, 300))
    keep = t.math('MULTIPLY_ADD', age, t.math('MULTIPLY', k['MX Age Fade'], -1.0, (-500, -200)), (-500, -80))
    keep.node.inputs[2].default_value = 1.0
    s = t.math('ADD', shaped, k['MX Base Glow'], (-260, 80))
    s = t.math('MULTIPLY', s, keep, (-80, 0))
    s = t.math('MULTIPLY', s, k['MX Glow'], (60, -60))
    s = t.math('MULTIPLY', s, gl, (200, -160))
    return dict(val=val, age=age, shaped=shaped, keep=keep, color=color, strength=s, knobs=k)


def _value(t, name, v, loc):
    n = t.node('ShaderNodeValue', loc)
    n.name = n.label = name
    n.outputs[0].default_value = v
    return n.outputs[0]


def _rgb(t, name, col, loc):
    n = t.node('ShaderNodeRGB', loc)
    n.name = n.label = name
    n.outputs[0].default_value = lin(col) + (1.0,)
    return n.outputs[0]


def _facing(t, blend, loc):
    lw = t.node('ShaderNodeLayerWeight', loc)
    lw.inputs['Blend'].default_value = blend
    return lw.outputs['Facing']


def _out(t, shader, loc=(1100, 0)):
    o = t.node('ShaderNodeOutputMaterial', loc)
    t.link(shader, o.inputs['Surface'])
    return o


# ------------------------------------------------------------------------------------ HOLOGRAM (Max Hay)
def hologram(name, palette='BLOOD', glow=3.0):
    """A see-through glowing skin: the drive x (edges brightest: Layer Weight Facing, Blend 0.35) x code rows
    (Wave bands along Z, scale 60, times a white noise of the object position scaled 40, 40, 120, mixed in at
    'MX Pattern') x scan bands; alpha 'MX Alpha' (0.75), a little transmission (0.15), Blended."""
    m = _new(name, 'HOLOGRAM')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.12, gamma=1.6, fade=0.9, rough=0.25)
    pat = _value(t, 'MX Pattern', 0.5, (-400, -560))
    edge_k = _value(t, 'MX Edge', 1.6, (-400, -660))
    alpha = _value(t, 'MX Alpha', 0.75, (600, 380))
    fac = _facing(t, 0.35, (-700, -760))
    edge = t.math('POWER', fac, 2.0, (-500, -760))
    edge = t.math('MULTIPLY_ADD', edge, edge_k, (-300, -760))
    edge.node.inputs[2].default_value = 0.25                         # the faces keep a quarter
    tc = t.node('ShaderNodeTexCoord', (-1300, -900))
    mp = t.node('ShaderNodeMapping', (-1100, -900))
    mp.inputs['Scale'].default_value = (40.0, 40.0, 120.0)
    t.link(tc.outputs['Object'], mp.inputs['Vector'])
    wn = t.node('ShaderNodeTexWhiteNoise', (-900, -900))
    wn.noise_dimensions = '3D'
    t.link(mp.outputs['Vector'], wn.inputs['Vector'])
    wave = t.node('ShaderNodeTexWave', (-900, -1080))
    wave.wave_type, wave.bands_direction = 'BANDS', 'Z'
    wave.inputs['Scale'].default_value = 60.0
    t.link(tc.outputs['Object'], wave.inputs['Vector'])
    rows = t.math('MULTIPLY', wave.outputs['Fac'], wn.outputs['Value'], (-700, -980))
    rows = t.math('MULTIPLY_ADD', rows, 0.8, (-500, -980))
    rows.node.inputs[2].default_value = 0.2
    one_minus = t.math('SUBTRACT', 1.0, pat, (-500, -1100))
    patf = t.math('MULTIPLY_ADD', rows, pat, (-300, -980))           # rows * pat + (1 - pat)
    t.link(one_minus, patf.node.inputs[2])
    s = t.math('MULTIPLY', c['strength'], edge, (400, -300))
    s = t.math('MULTIPLY', s, patf, (560, -300))
    b = t.node('ShaderNodeBsdfPrincipled', (800, 0))
    b.inputs['Base Color'].default_value = (0.0, 0.0, 0.0, 1.0)
    b.inputs['Roughness'].default_value = 0.25
    b.inputs['Transmission Weight'].default_value = 0.15
    t.link(c['color'], b.inputs['Emission Color'])
    t.link(s, b.inputs['Emission Strength'])
    t.link(alpha, b.inputs['Alpha'])
    _out(t, b.outputs[0])
    m.surface_render_method = 'BLENDED'
    m.use_transparency_overlap = True
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ RIM (Ducky 3D)
def rim(name, palette='BLOOD', glow=3.4):
    """Ducky's LED tile / focal core: Layer Weight Facing (Blend 0.35) through a crunched ramp (0.1 grey 0.55,
    0.85 white) times the drive gives grey faces with bright rims; a hot core (Facing, Blend 0.4, ramp 0.55 black ->
    0.97 white) adds the centre for the loud parts only. A dark grunge metal underneath (Metallic 1, base #16171a)."""
    m = _new(name, 'RIM')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=2.2, fade=0.92, rough=0.32)
    edge_k = _value(t, 'MX Edge', 1.0, (-400, -560))
    fac = _facing(t, 0.35, (-900, -700))
    r = t.ramp(fac, [(0.1, (0.55, 0.55, 0.55, 1.0)), (0.85, (1.0, 1.0, 1.0, 1.0))], (-700, -700))
    rim_ = t.math('MULTIPLY', r.outputs['Color'], edge_k, (-450, -700))
    lw2 = t.node('ShaderNodeLayerWeight', (-900, -950))
    lw2.inputs['Blend'].default_value = 0.4
    inv = t.math('SUBTRACT', 1.0, lw2.outputs['Facing'], (-700, -950))
    core = t.ramp(inv, [(0.55, (0.0, 0.0, 0.0, 1.0)), (0.97, (1.0, 1.0, 1.0, 1.0))], (-550, -950), 'B_SPLINE')
    core_s = t.math('MULTIPLY', core.outputs['Color'], c['shaped'], (-300, -950))     # the core: loud parts only
    both = t.math('ADD', rim_, t.math('MULTIPLY', core_s, 2.5, (-150, -950)), (-100, -760))
    s = t.math('MULTIPLY', c['strength'], both, (400, -300))
    b = t.node('ShaderNodeBsdfPrincipled', (800, 0))
    b.inputs['Base Color'].default_value = lin('#16171a') + (1.0,)
    b.inputs['Metallic'].default_value = 1.0
    t.link(c['knobs']['MX Roughness'], b.inputs['Roughness'])
    t.link(c['color'], b.inputs['Emission Color'])
    t.link(s, b.inputs['Emission Strength'])
    _out(t, b.outputs[0])
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ PHOSPHOR (wo1fs)
def phosphor(name, palette='SICK', glow=1.8):
    """A CRT trace: emission only (black base, no reflections), one dull tint (accent -> a paler hot), scan lines
    fixed to the screen (Window coordinates: 'MX Scanlines' deep, about 270 lines a frame), kept dim: wo1fs keeps
    screens at 1.4-2.0 under AgX (above about 2 they clip to a white card) and lets the bloom carry the glow."""
    m = _new(name, 'PHOSPHOR')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.06, gamma=1.4, fade=0.75, rough=1.0)
    scan = _value(t, 'MX Scanlines', 0.55, (-400, -560))
    tc = t.node('ShaderNodeTexCoord', (-1100, -760))
    sep = t.node('ShaderNodeSeparateXYZ', (-900, -760))
    t.link(tc.outputs['Window'], sep.inputs[0])
    y = t.math('MULTIPLY', sep.outputs['Y'], 270.0 * 3.14159265, (-700, -760))
    sn = t.math('SINE', y, None, (-550, -760))
    sn = t.math('MULTIPLY_ADD', sn, 0.5, (-400, -760))              # 0..1
    sn.node.inputs[2].default_value = 0.5
    lines = t.math('MULTIPLY_ADD', sn, scan, (-250, -760))           # 1 - scan + scan * s
    t.link(t.math('SUBTRACT', 1.0, scan, (-400, -880)), lines.node.inputs[2])
    s = t.math('MULTIPLY', c['strength'], lines, (400, -300))
    b = t.node('ShaderNodeBsdfPrincipled', (800, 0))
    b.inputs['Base Color'].default_value = (0.0, 0.0, 0.0, 1.0)
    b.inputs['Roughness'].default_value = 1.0
    b.inputs['Specular IOR Level'].default_value = 0.0
    t.link(c['color'], b.inputs['Emission Color'])
    t.link(s, b.inputs['Emission Strength'])
    _out(t, b.outputs[0])
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ TRITONE (wo1fs)
def tritone(name, palette='BLOOD', glow=1.6):
    """Black -> blood red -> white by loudness (the value, shaped): matte emission, no reflections. The three tones
    are knobs of their own (MX Tone Low / Mid / High), so the tritone stays when the accent changes."""
    m = _new(name, 'TRITONE')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.08, gamma=1.2, fade=0.85, rough=1.0)
    lo = _rgb(t, 'MX Tone Low', '#000000', (-700, 700))
    mid = _rgb(t, 'MX Tone Mid', '#8b0a0a', (-700, 560))
    hi = _rgb(t, 'MX Tone High', '#f2f2f2', (-700, 420 + 600))
    v = t.node('ShaderNodeClamp', (-500, 640))
    t.link(c['shaped'], v.inputs['Value'])
    a = t.math('MULTIPLY', v.outputs[0], 2.0, (-350, 700), clamp=True)          # 0..0.5 -> 0..1: low -> mid
    bfac = t.math('MULTIPLY_ADD', v.outputs[0], 2.0, (-350, 560), clamp=True)   # 0.5..1 -> 0..1: mid -> high
    bfac.node.inputs[2].default_value = -1.0
    lm = t.mix_rgb(a, lo, mid, (-150, 700))
    col = t.mix_rgb(bfac, lm, hi, (50, 640))
    s = t.math('MULTIPLY', c['strength'], 1.0, (400, -300))
    b = t.node('ShaderNodeBsdfPrincipled', (800, 0))
    b.inputs['Base Color'].default_value = (0.0, 0.0, 0.0, 1.0)
    b.inputs['Roughness'].default_value = 1.0
    b.inputs['Specular IOR Level'].default_value = 0.0
    t.link(col, b.inputs['Emission Color'])
    t.link(s, b.inputs['Emission Strength'])
    _out(t, b.outputs[0])
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ CHROME (Y2K)
def chrome(name, palette='STEEL', glow=1.6):
    """Liquid chrome: Metallic 1, a pale cool base ('MX Chrome'), low roughness, an optional thin-film sheen
    ('MX Film', nm: 0 = plain chrome), the accent glowing on the peaks only (no base glow) so the shape reads as
    metal catching the set's light."""
    m = _new(name, 'CHROME')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.0, gamma=2.6, fade=0.9, rough=0.07)
    base = _rgb(t, 'MX Chrome', '#d9dde6', (500, 300))
    film = _value(t, 'MX Film', 260.0, (500, -560))
    b = t.node('ShaderNodeBsdfPrincipled', (800, 0))
    t.link(base, b.inputs['Base Color'])
    b.inputs['Metallic'].default_value = 1.0
    t.link(c['knobs']['MX Roughness'], b.inputs['Roughness'])
    t.link(film, b.inputs['Thin Film Thickness'])
    b.inputs['Thin Film IOR'].default_value = 1.38
    t.link(c['color'], b.inputs['Emission Color'])
    t.link(c['strength'], b.inputs['Emission Strength'])
    _out(t, b.outputs[0])
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ EMBER (XVNI)
def ember(name, palette='EMBER', glow=2.6):
    """Charcoal with glowing cracks: a Voronoi crack pattern (distance to the cell edges) glows ('MX Edge') over a
    dim ember body, flickering ('MX Flicker') with a 4D noise that drifts with the frame, cooling as it ages (the
    trails). The accent should lean gold: under AgX a red-orange emission turns salmon on its way to white."""
    m = _new(name, 'EMBER')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.05, gamma=1.6, fade=0.95, rough=0.85)
    edge_k = _value(t, 'MX Edge', 1.6, (-400, -560))
    flick = _value(t, 'MX Flicker', 0.45, (-400, -660))
    tnode = t.node('ShaderNodeValue', (-1300, -1150))
    tnode.name = tnode.label = 'MX Time'
    tc = t.node('ShaderNodeTexCoord', (-1300, -900))
    vor = t.node('ShaderNodeTexVoronoi', (-1100, -800))
    vor.feature = 'DISTANCE_TO_EDGE'
    vor.inputs['Scale'].default_value = 9.0
    t.link(tc.outputs['Object'], vor.inputs['Vector'])
    crack = t.node('ShaderNodeMapRange', (-900, -800))
    crack.inputs['From Min'].default_value, crack.inputs['From Max'].default_value = 0.0, 0.06
    crack.inputs['To Min'].default_value, crack.inputs['To Max'].default_value = 1.0, 0.0
    t.link(vor.outputs['Distance'], crack.inputs['Value'])
    nz = t.node('ShaderNodeTexNoise', (-1100, -1050))
    nz.noise_dimensions = '4D'
    nz.inputs['Scale'].default_value = 2.5
    nz.inputs['Detail'].default_value = 2.0
    t.link(tc.outputs['Object'], nz.inputs['Vector'])
    t.link(tnode.outputs[0], nz.inputs['W'])
    fl = t.node('ShaderNodeMapRange', (-900, -1050))
    fl.inputs['From Min'].default_value, fl.inputs['From Max'].default_value = 0.3, 0.7
    fl.inputs['To Min'].default_value, fl.inputs['To Max'].default_value = -1.0, 1.0
    t.link(nz.outputs['Fac'], fl.inputs['Value'])
    flk = t.math('MULTIPLY_ADD', fl.outputs['Result'], flick, (-700, -1050))      # 1 + flicker * (-1..1)
    flk.node.inputs[2].default_value = 1.0
    body = t.math('MULTIPLY_ADD', crack.outputs['Result'], edge_k, (-700, -800))    # cracks glow, the body less
    body.node.inputs[2].default_value = 0.35
    s = t.math('MULTIPLY', c['strength'], body, (400, -300))
    s = t.math('MULTIPLY', s, t.math('MAXIMUM', flk, 0.0, (300, -500)), (560, -300))
    b = t.node('ShaderNodeBsdfPrincipled', (800, 0))
    b.inputs['Base Color'].default_value = lin('#141414') + (1.0,)
    t.link(c['knobs']['MX Roughness'], b.inputs['Roughness'])
    t.link(c['color'], b.inputs['Emission Color'])
    t.link(s, b.inputs['Emission Strength'])
    _out(t, b.outputs[0])
    try:                                                    # the flicker drifts with the frame (a simple driver)
        from . import scene as stage
        stage.drive(tnode.outputs[0], 'default_value', 'frame * 0.045', {})
    except Exception as e:
        print('Mixxer ember flicker:', e)
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ HALFTONE (TheMathewFlames)
def _dot(t, d, r, soft, loc):
    """1 inside a dot of radius r (in cells), 0 outside, a soft edge `soft` wide (no stair steps)."""
    lo = t.math('SUBTRACT', r, soft, (loc[0] - 150, loc[1] + 60))
    hi = t.math('ADD', r, soft, (loc[0] - 150, loc[1] - 60))
    mr = t.node('ShaderNodeMapRange', loc, interpolation_type='SMOOTHSTEP', clamp=True)
    t.link(d, mr.inputs['Value'])
    t.link(lo, mr.inputs['From Min'])
    t.link(hi, mr.inputs['From Max'])
    mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = 1.0, 0.0
    return mr.outputs['Result']


def halftone(name, palette='BLOOD', glow=2.6):
    """TheMathewFlames' halftone as an LED screen: glowing dots on black in a grid fixed to the screen (Window
    coordinates, turned 30 degrees, the cells kept square by 'MX Aspect': a simple driver on the render size), 'MX
    Dots' cells down the picture (his 72; 46 on his cards). Each dot's area follows the drive (the shaped value,
    fading with age): loud, big dots that touch; quiet, pin-points (radius 0.07 to 0.5 of a cell). Its light is
    glow x (0.35 + value + base), so a pin-point still shows. 'MX Ink' (0 to 1) turns it into his print: dark ink
    dots on the glowing accent, bigger where it is quiet. Black, matte and without reflections between the dots."""
    m = _new(name, 'HALFTONE')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.08, gamma=1.3, fade=0.85, rough=1.0)
    k = c['knobs']
    cells = _value(t, 'MX Dots', 60.0, (-1900, -700))
    ink = _value(t, 'MX Ink', 0.0, (-400, -560))
    asp = _value(t, 'MX Aspect', 16.0 / 9.0, (-1900, -820))
    tc = t.node('ShaderNodeTexCoord', (-2100, -950))
    sep = t.node('ShaderNodeSeparateXYZ', (-1900, -950))
    t.link(tc.outputs['Window'], sep.inputs[0])
    gx = t.math('MULTIPLY', t.math('MULTIPLY', t.math('SUBTRACT', sep.outputs['X'], 0.5, (-1700, -900)), asp,
                                   (-1550, -900)), cells, (-1400, -900))
    gy = t.math('MULTIPLY', t.math('SUBTRACT', sep.outputs['Y'], 0.5, (-1700, -1040)), cells, (-1400, -1040))
    ca, sa = math.cos(math.radians(30.0)), math.sin(math.radians(30.0))
    xr = t.math('MULTIPLY_ADD', gx, ca, (-1250, -900))
    t.link(t.math('MULTIPLY', gy, -sa, (-1400, -1160)), xr.node.inputs[2])
    yr = t.math('MULTIPLY_ADD', gx, sa, (-1250, -1040))
    t.link(t.math('MULTIPLY', gy, ca, (-1400, -1280)), yr.node.inputs[2])
    fx = t.math('SUBTRACT', t.math('FRACT', xr, None, (-1100, -900)), 0.5, (-950, -900))
    fy = t.math('SUBTRACT', t.math('FRACT', yr, None, (-1100, -1040)), 0.5, (-950, -1040))
    sq = t.math('ADD', t.math('MULTIPLY', fx, fx, (-800, -900)), t.math('MULTIPLY', fy, fy, (-800, -1040)),
                (-650, -960))
    d = t.math('SQRT', sq, None, (-500, -960))                         # how far from the middle of its cell
    # the dot's area follows the drive: radius ~ sqrt(level)
    lv = t.math('MULTIPLY', c['shaped'], c['keep'], (-800, -1200), clamp=True)
    r = t.math('MULTIPLY_ADD', t.math('SQRT', lv, None, (-650, -1200)), 0.43, (-500, -1200))
    r.node.inputs[2].default_value = 0.07
    dots = _dot(t, d, r, 0.035, (-250, -1000))
    r_ink = t.math('MULTIPLY', t.math('SQRT', t.math('SUBTRACT', 1.0, lv, (-650, -1350)), None, (-500, -1350)),
                   0.62, (-350, -1350))
    paper = t.math('SUBTRACT', 1.0, _dot(t, d, r_ink, 0.035, (-200, -1300)), (-50, -1300))
    mask = t.math('MULTIPLY_ADD', ink, t.math('SUBTRACT', paper, dots, (0, -1150)), (150, -1100))
    t.link(dots, mask.node.inputs[2])                                       # dots + ink x (paper - dots)
    # the light: (pin-point floor + value + base) x trail fade x glow x mx_glow, on the dots only
    floor = t.math('MULTIPLY_ADD', ink, 0.25, (-400, -700))
    floor.node.inputs[2].default_value = 0.35
    amt = t.math('ADD', t.math('ADD', floor, c['shaped'], (-250, -700)), k['MX Base Glow'], (-100, -700))
    amt = t.math('MULTIPLY', amt, c['keep'], (50, -700))
    amt = t.math('MULTIPLY', amt, k['MX Glow'], (200, -700))
    amt = t.math('MULTIPLY', amt, t.attr('mx_glow', (50, -850)), (350, -700))
    s = t.math('MULTIPLY', amt, mask, (500, -700))
    b = t.node('ShaderNodeBsdfPrincipled', (800, 0))
    b.inputs['Base Color'].default_value = (0.0, 0.0, 0.0, 1.0)
    t.link(k['MX Roughness'], b.inputs['Roughness'])
    b.inputs['Specular IOR Level'].default_value = 0.0
    t.link(c['color'], b.inputs['Emission Color'])
    t.link(s, b.inputs['Emission Strength'])
    _out(t, b.outputs[0])
    try:                                                    # square cells in any frame (a simple driver)
        from . import scene as stage
        sc = bpy.context.scene
        stage.drive(asp, 'default_value', 'rx / ry', {'rx': (sc, 'render.resolution_x'),
                                                      'ry': (sc, 'render.resolution_y')})
    except Exception as e:
        print('Mixxer halftone aspect:', e)
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ registry
BUILDERS = {'METAL': lambda name, palette='BLOOD', glow=2.2: materials.viz_material(name, palette, glow),
            'HOLOGRAM': hologram, 'RIM': rim, 'CHROME': chrome, 'EMBER': ember, 'PHOSPHOR': phosphor,
            'TRITONE': tritone, 'HALFTONE': halftone}


def make(kind, name, palette='BLOOD', glow=None):
    """A layer material of this kind (unknown kinds: Dark Metal). An existing material of that name is rebuilt in
    place (the layers using it keep it)."""
    old = bpy.data.materials.get(name)
    if old is not None:                      # (only the Hologram is blended: back to the default first)
        try:
            old.surface_render_method = 'DITHERED'
            old.use_transparency_overlap = True
        except Exception:
            pass
    fn = BUILDERS.get(kind) or BUILDERS['METAL']
    m = fn(name, palette) if glow is None else fn(name, palette, glow)
    m['mx_kind'] = kind if kind in BUILDERS else 'METAL'
    _prune_drivers(m)
    return m


def _prune_drivers(m):
    """Drivers on knobs the rebuilt surface no longer has (an Embers flicker, a Halftone's aspect) go: Blender would
    report them broken. The reactions on the shared knobs find their nodes again by name and stay."""
    ad = m.node_tree.animation_data if m.node_tree is not None else None
    if ad is None:
        return
    for fc in list(ad.drivers):
        try:
            m.node_tree.path_resolve(fc.data_path)
        except (ValueError, AttributeError):
            ad.drivers.remove(fc)


SHARED_VALUES = ('MX Glow', 'MX Base Glow', 'MX Gamma', 'MX Age Fade', 'MX Roughness')
SHARED_COLORS = ('MX Accent', 'MX Hot')


FLAT_GLOW = {'TOON'}      # surfaces whose colours are exact at their own glow (v27: Toon Bands): a swap keeps it


def swap(mat, kind, palette='BLOOD'):
    """Rebuild a layer's material as another surface, in place: its glow, peak focus, trail fade, roughness and
    colours carry over (the reactions on them keep working: they find the same knobs by name)."""
    vals = {nm: float(k.default_value) for nm in SHARED_VALUES for k in [materials.knob(mat, nm)] if k is not None}
    cols = {nm: tuple(k.default_value) for nm in SHARED_COLORS for k in [materials.knob(mat, nm)] if k is not None}
    pal = mat.get('mx_palette', palette)
    keep_rough = kind == kind_of(mat)
    m = make(kind, mat.name, pal if pal in PALETTES else palette)
    for nm, v in vals.items():
        if nm == 'MX Roughness' and not keep_rough:      # (each surface has its own roughness)
            continue
        if nm == 'MX Glow' and kind in FLAT_GLOW and not keep_rough:
            continue                                    # (v27: a flat-colour surface keeps its own glow, about 1)
        k = materials.knob(m, nm)
        if k is not None:
            k.default_value = v
    for nm, v in cols.items():
        k = materials.knob(m, nm)
        if k is not None:
            k.default_value = v
    return m
