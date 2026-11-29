"""
kinetic.fxlib - building blocks shared by the Kinetic effect groups (kinetic.fx_*).

Every effect group has the same front end (BASE_IN): Shader (the material's own surface), Vector (machine space,
0..1 across the bounding box), Size (box size in metres) and Progress (0..1). The helpers here turn those into
fields: where a front is, which side of it a point is on, grid / wire lines, and the arrival PATTERNS that decide
the order in which the surface is reached (sweep, radial, cells, blocks ...).
"""
import math

from .nodes import new_group, time_value  # noqa: F401  (re-exported for the effect modules)

BASE_IN = [
    ('Shader', 'shader'),
    ('Vector', 'vector', (0.5, 0.5, 0.5), None, None, 'Machine-space coordinates (0..1 across the bounding box)'),
    ('Size', 'vector', (4.0, 2.0, 2.0), None, None, 'Machine bounding-box size in metres'),
    ('Progress', 'factor', 0.5, 0.0, 1.0, 'Effect progress 0..1 (driven by KFX_Control["progress"])'),
]
BASE_NAMES = ('Shader', 'Vector', 'Size', 'Progress')

# ---------------------------------------------------------------------------- arrival patterns
PATTERNS = [
    ('sweep', 'Sweep', 'A straight front along Direction'),
    ('radial', 'Radial', 'A sphere growing out of Center'),
    ('ring', 'Ring', 'A ring growing out from the vertical axis through Center'),
    ('cells', 'Cells', 'Voronoi chunks pop in one at a time along Direction'),
    ('blocks', 'Blocks', 'Cubic pixels pop in along Direction'),
    ('noise', 'Noise', 'Organic blotches'),
    ('slices', 'Slices', 'Thin slabs across Direction pop in in random order'),
    ('spiral', 'Spiral', 'Winds round the vertical axis through Center while it climbs'),
]
PATTERN_KEYS = [p[0] for p in PATTERNS]
# how much edge noise each pattern takes (chunk patterns keep whole cells together)
JIT = {'sweep': 1.0, 'radial': 1.0, 'ring': 1.0, 'cells': 0.0, 'blocks': 0.0, 'noise': 0.6, 'slices': 0.0, 'spiral': 0.7}

PATTERN_IN = [
    ('Center', 'vector', (0.5, 0.5, 0.0), None, None, 'Radial / Ring / Spiral centre (machine space 0..1, z 0 = ground)'),
    ('Cell Scale', 'float', 3.0, 0.0, 1000.0, 'Cells / Blocks / Slices per metre; Noise scale; Spiral turns x 0.5'),
    ('Randomness', 'float', 0.35, 0.0, 1.0, 'How far the pop-in order strays from Direction (Cells / Blocks / Slices / Noise)'),
]


def _io(gin):
    o = gin.outputs
    return o['Shader'], o['Vector'], o['Size'], o['Progress']


def _sweep(nb, vec, direction):
    """Position 0..1 along `direction` in machine space (negative components count from the far side)."""
    dot = nb.vmath('DOT_PRODUCT', vec, direction)
    neg = nb.vmath('MAXIMUM', nb.vmath('SCALE', direction, scale=-1.0), (0.0, 0.0, 0.0))
    off = nb.vmath('DOT_PRODUCT', neg, (1.0, 1.0, 1.0))
    tot = nb.vmath('DOT_PRODUCT', nb.vmath('ABSOLUTE', direction), (1.0, 1.0, 1.0))
    return nb.div(nb.add(dot, off), nb.mx(tot, 1e-4))


def _world(nb, vec, size):
    return nb.vmath('MULTIPLY', vec, size)


def _front(nb, progress, width, amp):
    """Front position running from below 0 to above 1 so both ends are completely clear of the effect."""
    margin = nb.add(amp, nb.mul(width, 2.0))
    lo = nb.mul(margin, -1.0)
    hi = nb.add(margin, 1.0)
    return nb.lerp(lo, hi, progress)


def _jitter(nb, s, wv, scale, amount, detail=3.0):
    n = nb.noise(wv, scale=scale, detail=detail, rough=0.55)
    return nb.add(s, nb.mul(nb.sub(n.outputs['Fac'], 0.5), nb.mul(amount, 2.0)))


def _behind(nb, s2, f, w):
    """1 behind the front (s2 < f), 0 ahead, smooth over +-w."""
    return nb.maprange(s2, nb.sub(f, w), nb.add(f, w), 1.0, 0.0, 'SMOOTHSTEP')


def _band(nb, s2, f, w):
    return nb.maprange(nb.absf(nb.sub(s2, f)), 0.0, nb.mul(w, 2.0), 1.0, 0.0, 'SMOOTHSTEP')


def _crevice(nb, distance=0.2):
    return nb.one_minus(nb.ao(distance))


def _out(nb, gout, shader):
    nb.links.new(shader, gout.inputs['Shader'])


def _grid_lines(nb, wv, scale, width=0.035):
    """World-space grid lines that skip the axis a face is perpendicular to."""
    geo = nb.geometry()
    nx, ny, nz = nb.sep(nb.vmath('ABSOLUTE', geo.outputs['Normal']))
    lines = []
    for comp, nrm in zip(nb.sep(wv), (nx, ny, nz)):
        c = nb.mul(comp, scale)
        d = nb.sub(0.5, nb.absf(nb.sub(nb.fract(c), 0.5)))
        ln = nb.maprange(d, 0.0, width, 1.0, 0.0, 'SMOOTHSTEP')
        lines.append(nb.mul(ln, nb.one_minus(nb.smooth(0.6, 0.9, nrm))))
    return nb.mx(nb.mx(lines[0], lines[1]), lines[2])


def _wire(nb, size=0.9):
    """Mesh-edge lines, `size` in pixels (screen-constant, so dense meshes do not flood white)."""
    n = nb.node('ShaderNodeWireframe', use_pixel_size=True)
    nb.inp(n, 'Size', size)
    return n.outputs['Fac']


def _rand1(nb, vec):
    """0..1 random value per (integer) vector."""
    return nb.white(vec).outputs['Value']


def _arrival(nb, o, vec, wv, size, pattern='sweep'):
    """When each point is reached, 0..1, for one of PATTERNS. Needs Direction and the PATTERN_IN inputs."""
    d = o['Direction']
    if pattern == 'sweep':
        return _sweep(nb, vec, d)
    if pattern in ('radial', 'ring'):
        mask = (1.0, 1.0, 0.0) if pattern == 'ring' else (1.0, 1.0, 1.0)
        c = o['Center']
        dv = nb.vmath('MULTIPLY', nb.vmath('MULTIPLY', nb.vmath('SUBTRACT', vec, c), size), mask)
        far = nb.vmath('LENGTH', nb.vmath('MULTIPLY', nb.vmath('MULTIPLY', nb.vmath(
            'MAXIMUM', c, nb.vmath('SUBTRACT', (1.0, 1.0, 1.0), c)), size), mask))
        return nb.div(nb.vmath('LENGTH', dv), nb.mx(far, 1e-3))
    if pattern == 'cells':
        v = nb.voronoi(wv, scale=o['Cell Scale'], feature='F1')
        pc = nb.vmath('DIVIDE', v.outputs['Position'], size)
        sc = _sweep(nb, pc, d)
        r, _, _ = nb.sep(v.outputs['Color'])
        return nb.div(nb.add(sc, nb.mul(r, o['Randomness'])), nb.add(1.0, o['Randomness']))
    if pattern == 'blocks':
        cs = o['Cell Scale']
        cell = nb.vmath('FLOOR', nb.vmath('SCALE', wv, scale=cs))
        ctr = nb.vmath('SCALE', nb.vmath('ADD', cell, (0.5, 0.5, 0.5)), scale=nb.div(1.0, nb.mx(cs, 1e-3)))
        sc = _sweep(nb, nb.vmath('DIVIDE', ctr, size), d)
        r = _rand1(nb, cell)
        return nb.div(nb.add(sc, nb.mul(r, o['Randomness'])), nb.add(1.0, o['Randomness']))
    if pattern == 'noise':
        n = nb.noise(wv, scale=nb.mul(o['Cell Scale'], 0.35), detail=3.0, rough=0.55).outputs['Fac']
        return nb.lerp(_sweep(nb, vec, d), nb.maprange(n, 0.3, 0.7, 0.0, 1.0), o['Randomness'])
    if pattern == 'slices':
        sw = _sweep(nb, vec, d)
        length = nb.vmath('LENGTH', nb.vmath('MULTIPLY', size, nb.vmath('NORMALIZE', nb.vmath('ABSOLUTE', d))))
        n = nb.mx(nb.mul(length, o['Cell Scale']), 1.0)
        k = nb.floor(nb.mul(sw, n))
        r = _rand1(nb, nb.comb(k, 7.31, 1.13))
        return nb.lerp(nb.div(nb.add(k, 0.5), n), r, o['Randomness'])
    if pattern == 'spiral':
        dx, dy, _ = nb.sep(nb.vmath('MULTIPLY', nb.vmath('SUBTRACT', vec, o['Center']), size))
        a = nb.add(nb.div(nb.math('ARCTAN2', dy, dx), 2 * math.pi), 0.5)
        _, _, zn = nb.sep(vec)
        turns = nb.mul(o['Cell Scale'], 0.5)
        return nb.div(nb.add(a, nb.mul(zn, turns)), nb.add(1.0, turns))
    raise ValueError(f'unknown pattern {pattern!r}')


def _dominant_uv(nb, wv):
    """2D face coordinates for patterns printed on any face: (u, v) on the plane the face mostly lies in, w along
    its normal, plus the three axis selectors (isx, isy, isz). World normal, so it works on every part."""
    n = nb.geometry().outputs['Normal']
    ax, ay, az = nb.sep(nb.vmath('ABSOLUTE', n))
    isx = nb.mul(nb.math('GREATER_THAN', ax, ay), nb.math('GREATER_THAN', ax, az))
    isy = nb.mul(nb.one_minus(nb.math('GREATER_THAN', ax, ay)), nb.math('GREATER_THAN', ay, az))
    isz = nb.math('MAXIMUM', nb.sub(nb.sub(1.0, isx), isy), 0.0)
    x, y, z = nb.sep(wv)
    u = nb.add(nb.mul(isx, y), nb.mul(nb.add(isy, isz), x))
    v = nb.add(nb.mul(nb.add(isx, isy), z), nb.mul(isz, y))
    w = nb.add(nb.add(nb.mul(isx, x), nb.mul(isy, y)), nb.mul(isz, z))
    return u, v, w, (isx, isy, isz)


def _from_uv(nb, uc, vc, w, sel):
    """Inverse of _dominant_uv: the 3D point of face coordinates (uc, vc) at depth w."""
    isx, isy, isz = sel
    x = nb.add(nb.mul(isx, w), nb.mul(nb.add(isy, isz), uc))
    y = nb.add(nb.add(nb.mul(isx, uc), nb.mul(isy, w)), nb.mul(isz, vc))
    z = nb.add(nb.mul(nb.add(isx, isy), vc), nb.mul(isz, w))
    return nb.comb(x, y, z)


def _gauss(nb, x, mu, w):
    """exp(-((x - mu) / w)^2)"""
    q = nb.div(nb.sub(x, mu), w)
    return nb.math('EXPONENT', nb.mul(nb.mul(q, q), -1.0))
