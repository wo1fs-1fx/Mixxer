"""v28 surfaces (part b), registered with surfaces.py (its KINDS, LABEL and BUILDERS: the Surface menu, make() and
swap() find them like the others):

  CIRCUIT  Ducky 3D's CPU board in one material, each part by mx_part: the data wires smoked glass lit by the shared
           drive (dark until data passes), the board his cells bevelled in the shader and a grid of pads, the chip a
           dark body under a brushed lid (spun in circles on a round chip), gold vias and a core ring of light
"""
from . import surfaces
from .materials import lin
from .surfaces import _T, _core, _new, _out, _rgb, _value


def _mask(t, part, k, loc):
    """1 where mx_part is k."""
    n = t.node('ShaderNodeMath', loc, operation='COMPARE')
    t.link(part, n.inputs[0])
    n.inputs[1].default_value = k
    n.inputs[2].default_value = 0.5
    return n.outputs[0]


def _pick(t, mask, a, b, loc, color=True):
    """b where mask is 1, else a (colours or values; either may be a socket)."""
    n = t.node('ShaderNodeMix', loc, data_type='RGBA' if color else 'FLOAT', clamp_factor=True)
    sfx = 'Color' if color else 'Float'
    for ident, v in (('Factor_Float', mask), ('A_' + sfx, a), ('B_' + sfx, b)):
        s = next(x for x in n.inputs if x.identifier == ident)
        if hasattr(v, 'is_linked'):
            t.link(v, s)
        else:
            s.default_value = v
    return next(x for x in n.outputs if x.identifier == 'Result_' + sfx)


def _grey(v):
    return (v, v, v, 1.0)


def circuit(name, palette='STEEL', glow=3.0):
    """His DK_PCB board (Voronoi Distance to Edge on Object coordinates, scale 'MX Pattern' 1.6 > ramp 0 -> 0.06 >
    Bump 0.35 / 0.05: the cells' bevels; a Chebychev Voronoi 14, Randomness 0 > Constant ramp 0 white, 0.12 black >
    Bump 0.15 and the colour 'MX Board' -> 'MX Pads': the pads; roughness 0.42), his chip body (#141519, 0.38), his
    brushed lid (Metallic 1, #b9bdc4, Roughness from a Noise 6 / detail 8 on Object coordinates stretched 60x across
    the brushing > ramp 0.18..0.32; mx_alt 1 brushes in circles), his vias (#d4b06a, Metallic 1, 0.25), and his data
    wires: Transmission 1, IOR 1.45, 'MX Glass' tint, 'MX Roughness' - glass, dark until the drive lights it. The
    drive's light goes everywhere it is stored (the wires, the vias, the core); the rest store none."""
    m = _new(name, 'CIRCUIT')
    t = _T(m)
    c = _core(t, palette, glow, base_glow=0.35, gamma=1.2, fade=0.0, rough=0.06)
    k = c['knobs']
    board_c = _rgb(t, 'MX Board', '#0a1110', (-1300, 900))
    dots_c = _rgb(t, 'MX Pads', '#2a3a33', (-1300, 760))
    glass_c = _rgb(t, 'MX Glass', '#7f8ea0', (-1300, 1040))
    cells = _value(t, 'MX Pattern', 1.6, (-1900, -1300))
    part = t.attr('mx_part', (-1300, 400))
    alt = t.attr('mx_alt', (-1900, -1700))
    m1, m2, m3, m4, m5 = (_mask(t, part, float(i), (-1100, 500 - 90 * i)) for i in range(1, 6))
    m0 = _mask(t, part, 0.0, (-1100, 590))
    tc = t.node('ShaderNodeTexCoord', (-2300, -1100))
    # the board: his bevelled cells and pads
    cell = t.node('ShaderNodeTexVoronoi', (-1700, -1100), feature='DISTANCE_TO_EDGE')
    t.link(tc.outputs['Object'], cell.inputs['Vector'])
    t.link(cells, cell.inputs['Scale'])
    bev = t.ramp(cell.outputs['Distance'], [(0.0, _grey(0.0)), (0.06, _grey(1.0))], (-1500, -1100))
    fine = t.node('ShaderNodeTexVoronoi', (-1700, -1400), distance='CHEBYCHEV')
    fine.inputs['Scale'].default_value = 14.0
    fine.inputs['Randomness'].default_value = 0.0
    t.link(tc.outputs['Object'], fine.inputs['Vector'])
    pads = t.ramp(fine.outputs['Distance'], [(0.0, _grey(1.0)), (0.12, _grey(0.0))], (-1500, -1400), 'CONSTANT')
    b1 = t.node('ShaderNodeBump', (-1200, -1100))
    t.link(t.math('MULTIPLY', m1, 0.35, (-1300, -1000)), b1.inputs['Strength'])
    b1.inputs['Distance'].default_value = 0.05
    t.link(bev.outputs['Color'], b1.inputs['Height'])
    b2 = t.node('ShaderNodeBump', (-1000, -1300))
    t.link(t.math('MULTIPLY', m1, 0.15, (-1100, -1450)), b2.inputs['Strength'])
    b2.inputs['Distance'].default_value = 0.01
    t.link(pads.outputs['Color'], b2.inputs['Height'])
    t.link(b1.outputs['Normal'], b2.inputs['Normal'])
    board = t.mix_rgb(pads.outputs['Color'], board_c, dots_c, (-1000, 900))
    # the lid: his brushed metal - straight across a square lid, in circles round a round one
    sx = t.node('ShaderNodeSeparateXYZ', (-2100, -1700))
    t.link(tc.outputs['Object'], sx.inputs[0])
    straight = t.node('ShaderNodeCombineXYZ', (-1700, -1650))
    t.link(t.math('MULTIPLY', sx.outputs['X'], 60.0, (-1900, -1600)), straight.inputs['X'])
    t.link(sx.outputs['Y'], straight.inputs['Y'])
    t.link(sx.outputs['Z'], straight.inputs['Z'])
    rad = t.math('SQRT', t.math('ADD', t.math('MULTIPLY', sx.outputs['X'], sx.outputs['X'], (-1900, -1800)),
                                t.math('MULTIPLY', sx.outputs['Y'], sx.outputs['Y'], (-1900, -1900)), (-1750, -1850)),
                 None, (-1600, -1850))
    ang = t.node('ShaderNodeMath', (-1750, -2000), operation='ARCTAN2')
    t.link(sx.outputs['Y'], ang.inputs[0])
    t.link(sx.outputs['X'], ang.inputs[1])
    spun = t.node('ShaderNodeCombineXYZ', (-1450, -1900))
    t.link(t.math('MULTIPLY', rad, 60.0, (-1500, -1800)), spun.inputs['X'])
    t.link(t.math('MULTIPLY', t.math('COSINE', ang.outputs[0], None, (-1600, -2000)), 0.3, (-1500, -2000)),
           spun.inputs['Y'])
    t.link(t.math('MULTIPLY', t.math('SINE', ang.outputs[0], None, (-1600, -2100)), 0.3, (-1500, -2100)),
           spun.inputs['Z'])
    vmix = t.node('ShaderNodeMix', (-1250, -1750), data_type='VECTOR', clamp_factor=True)
    t.link(alt, next(x for x in vmix.inputs if x.identifier == 'Factor_Float'))
    t.link(straight.outputs[0], next(x for x in vmix.inputs if x.identifier == 'A_Vector'))
    t.link(spun.outputs[0], next(x for x in vmix.inputs if x.identifier == 'B_Vector'))
    nz = t.node('ShaderNodeTexNoise', (-1050, -1750))
    nz.inputs['Scale'].default_value = 6.0
    nz.inputs['Detail'].default_value = 8.0
    t.link(next(x for x in vmix.outputs if x.identifier == 'Result_Vector'), nz.inputs['Vector'])
    brushed = t.ramp(nz.outputs['Fac'], [(0.3, _grey(0.18)), (0.7, _grey(0.32))], (-850, -1750))
    # every part's colour, metal, roughness and glass
    col = _pick(t, m1, glass_c, board, (-700, 900))
    col = _pick(t, m2, col, lin('#141519') + (1.0,), (-550, 900))
    col = _pick(t, m3, col, lin('#b9bdc4') + (1.0,), (-400, 900))
    col = _pick(t, m4, col, lin('#d4b06a') + (1.0,), (-250, 900))
    col = _pick(t, m5, col, (0.0, 0.0, 0.0, 1.0), (-100, 900))
    metal = t.math('ADD', m3, m4, (-100, 700))
    rough = _pick(t, m1, k['MX Roughness'], 0.42, (-700, 500), color=False)
    rough = _pick(t, m2, rough, 0.38, (-550, 500), color=False)
    rough = _pick(t, m3, rough, brushed.outputs['Color'], (-400, 500), color=False)
    rough = _pick(t, m4, rough, 0.25, (-250, 500), color=False)
    rough = _pick(t, m5, rough, 0.6, (-100, 500), color=False)
    b = t.node('ShaderNodeBsdfPrincipled', (800, 0))
    t.link(col, b.inputs['Base Color'])
    t.link(metal, b.inputs['Metallic'])
    t.link(rough, b.inputs['Roughness'])
    b.inputs['IOR'].default_value = 1.45
    t.link(m0, b.inputs['Transmission Weight'])
    t.link(b2.outputs['Normal'], b.inputs['Normal'])
    t.link(c['color'], b.inputs['Emission Color'])
    t.link(c['strength'], b.inputs['Emission Strength'])
    _out(t, b.outputs[0])
    m['mx_palette'] = palette
    return m


# ------------------------------------------------------------------------------------ registry
for _k, _fn, _lab, _desc in (
        ('CIRCUIT', circuit, 'Circuit Board', "Ducky 3D: his CPU board - smoked-glass wires dark until the light runs "
                                              "through them, a dark board with bevelled cells and pads, a brushed "
                                              "lid, gold vias and a core of light (each part as the visualizer marks "
                                              "it)"),):
    surfaces.BUILDERS[_k] = _fn
    if not any(k == _k for k, _l, _d in surfaces.KINDS):
        surfaces.KINDS.append((_k, _lab, _desc))
    surfaces.LABEL[_k] = _lab
for _nm, _lab in (('MX Board', 'Board'), ('MX Pads', 'Board Pads'), ('MX Glass', 'Glass')):
    if not any(n == _nm for n, _l in surfaces.EXTRA_COLORS):
        surfaces.EXTRA_COLORS.append((_nm, _lab))
