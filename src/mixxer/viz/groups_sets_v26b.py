"""v26: geometry-node set pieces for the rooms and rows in envs_v26b.py. They read the song's baked data like the
visualizers (plays, scrubs and renders exactly, nothing running at render time).

  MX Env Glide      the pieces of a set (headstones, LED panels) gliding toward the camera and coming round again:
                    each piece moved by Travel along -Y and wrapped over the row's length (closed form), sunk into the
                    floor where it comes round at the far end and rising out of it; optionally lit by the spectrum where
                    it is (near: the lows .. far: the highs) - XVNI's grave rows, Max Hay's data corridor
  MX Env Monitors   Max Hay's monitor bank: every screen face of the bank gets rows of LED cells, a band a row, lit
                    from the left up to the band's level (a horizontal spectrum meter on each monitor); the hero screen
                    the same, finer
"""
import math

from .groups import SPEC_SOURCES, Ctx, _join, _menu_default, data_inputs
from .nodes import NB, Iface, new_tree

V26B_VERSION = 1


def _band_level(nb, g, C, src, u):
    """The spectrum at u (0 the lowest band .. 1 the highest), between the two nearest bands, shaped: (v - Low) /
    (1 - Low) to the Curve, times the Gain (the baked spectrum rarely falls below 0.4: Low keeps the range)."""
    b = nb.mul(nb.clamp(u, 0.0, 1.0), nb.sub(g.socket('Bands'), 1.0))
    b0 = nb.math('FLOOR', b)
    v = nb.mixf(nb.sub(b, b0), C.spec_at(src, C.frame, b0), C.spec_at(src, C.frame, nb.add(b0, 1.0)))
    lo = g.socket('Low')
    lv = nb.clamp(nb.div(nb.sub(v, lo), nb.math('MAXIMUM', nb.sub(1.0, lo), 0.01)), 0.0, 1.0)
    return nb.mul(nb.math('POWER', lv, g.socket('Curve')), g.socket('Gain'))


def _imul(nb, a, b):
    n = nb.node('FunctionNodeIntegerMath', props={'operation': 'MULTIPLY'})
    nb.set(n, 0, a)
    nb.set(n, 1, b)
    return n.outputs[0]


# ------------------------------------------------------------------------------------ MX Env Glide (XVNI, Max Hay)
def build_env_glide():
    t = new_tree('MX Env Glide')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.inp('Geometry', 'GEOMETRY', description="The pieces: each vertex carries mx_cy, its piece's centre along Y "
          'where the set was built')
    g.panel('Glide')
    g.inp('Travel', 'FLOAT', 0.0, -1.0e7, 1.0e7, subtype='DISTANCE', description='How far the pieces have come '
          "toward the camera (the set drives it from the song's beat)")
    g.inp('Near', 'FLOAT', -16.0, -1000.0, 1000.0, subtype='DISTANCE', description='Where a piece leaves (behind '
          'the camera) to come round again at the far end')
    g.inp('Length', 'FLOAT', 40.0, 0.1, 2000.0, subtype='DISTANCE', description='The length of the row: a piece '
          'comes round at Near + Length')
    g.inp('Sink', 'FLOAT', 0.0, 0.0, 100.0, subtype='DISTANCE', description='How deep a piece is sunk into the '
          'floor where it comes round (it rises as it comes nearer)')
    g.inp('Rise Over', 'FLOAT', 6.0, 0.01, 500.0, subtype='DISTANCE', key='Rise',
          description='How far a piece travels from the far end while it rises (and fades in)')
    g.panel('Spectrum')
    g.inp('Spectrum', 'BOOL', False, description='Light each piece by the band where it is: the lows near the '
          'camera, the highs far down the row (mx_val)')
    g.inp('Source', 'MENU', key='Source')
    g.inp('Low', 'FLOAT', 0.42, 0.0, 0.95, subtype='FACTOR', description='The level that lights nothing')
    g.inp('Curve', 'FLOAT', 1.4, 0.25, 6.0, description='Shapes the levels: higher = only peaks light up')
    g.inp('Gain', 'FLOAT', 1.0, 0.0, 10.0)
    g.inp('Material', 'MATERIAL')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    nb.next_col()
    # where the piece is now: its rest centre moved by Travel, wrapped over [Near, Near + Length)
    cy = nb.named('mx_cy')
    ln = nb.math('MAXIMUM', g.socket('Length'), 0.01)
    s = nb.div(nb.sub(nb.sub(cy, g.socket('Near')), g.socket('Travel')), ln)
    f = nb.math('FRACT', s)                     # 0 at Near .. 1 at the far end
    gen = nb.math('FLOOR', s)                   # one less every time it comes round
    dy = nb.sub(nb.madd(f, ln, g.socket('Near')), cy)
    risen = nb.map_range(nb.mul(nb.sub(1.0, f), ln), 0.0, g.socket('Rise'), 0.0, 1.0, interp='SMOOTHSTEP')
    dz = nb.mul(g.socket('Sink'), nb.sub(risen, 1.0))
    nb.next_col()
    geo = nb.node('GeometryNodeSetPosition', {'Geometry': g.socket('Geometry'),
                                              'Offset': nb.xyz(0.0, dy, dz)}).outputs[0]
    lvl = nb.switch('FLOAT', g.socket('Spectrum'), 0.0, _band_level(nb, g, C, src, f))
    geo = nb.store(geo, 'mx_val', lvl)
    geo = nb.store(geo, 'mx_u', f)
    geo = nb.store(geo, 'mx_fade', risen)
    # a piece that comes round is a new one (its pattern re-rolled)
    geo = nb.store(geo, 'mx_seed', nb.math('FRACT', nb.madd(gen, 0.618034, nb.named('mx_seed'))))
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    t['mx_version'] = V26B_VERSION
    return t


# ------------------------------------------------------------------------------------ MX Env Monitors (Max Hay)
def _cells(nb, g, C, src, bank, hero, rows, cols, mat):
    """LED cells on the bank's screen faces (the hero's or the others'): `rows` bands a screen, each a row of `cols`
    cells lit from the left up to its level."""
    scr = nb.named('mx_scr')
    hz = nb.named('mx_hero')
    pick = nb.mul(scr, hz if hero else nb.sub(1.0, hz))
    sep = nb.node('GeometryNodeSeparateGeometry', props={'domain': 'FACE'},
                  inputs={'Geometry': bank, 'Selection': nb.compare('GREATER_THAN', pick, 0.5)})
    scrs = nb.node('GeometryNodeMeshToPoints', props={'mode': 'FACES'}, inputs={'Mesh': sep.outputs['Selection']})
    scrs = scrs.outputs[0]
    n_scr = nb.out(nb.domain_size(scrs, 'POINTCLOUD'), 'Point Count')
    per = _imul(nb, rows, cols)
    pts = nb.node('GeometryNodePoints', {'Count': _imul(nb, n_scr, per), 'Radius': 0.01}).outputs[0]
    nb.next_col()
    idx = nb.index()
    k = nb.math('FLOOR', nb.div(idx, per))
    rem = nb.sub(idx, nb.mul(k, per))
    r = nb.math('FLOOR', nb.div(rem, cols))
    c = nb.sub(rem, nb.mul(r, cols))
    ki = nb.float_to_int(k)

    def at(name, kind='FLOAT'):
        v = nb.position() if name == 'P' else nb.named(name, kind)
        return nb.sample_index(scrs, v, ki, data_type=kind)
    ps, nrm = at('P', 'FLOAT_VECTOR'), at('mx_n', 'FLOAT_VECTOR')
    sw, sh, b0, b1 = at('mx_sw'), at('mx_sh'), at('mx_b0'), at('mx_b1')
    nb.next_col()
    cw, ch = nb.div(sw, cols), nb.div(sh, rows)
    lx = nb.sub(nb.mul(nb.add(c, 0.5), cw), nb.mul(sw, 0.5))
    lz = nb.sub(nb.mul(nb.add(r, 0.5), ch), nb.mul(sh, 0.5))
    nx, ny, _nz = nb.sep(nrm)
    psi = nb.math('ARCTAN2', nx, nb.mul(ny, -1.0))      # the turn that makes a quad facing -Y face the screen's way
    right = nb.xyz(nb.math('COSINE', psi), nb.math('SINE', psi), 0.0)
    pos = nb.vmath('ADD', ps, nb.vmath('ADD', nb.vmath('SCALE', right, scale=lx),
                                       nb.vmath('ADD', nb.xyz(0.0, 0.0, lz), nb.vmath('SCALE', nrm, scale=0.006))))
    nb.next_col()
    # the row's band (bottom row: the lowest of the screen's share of the spectrum), its level as a bar of cells
    lvl = _band_level(nb, g, C, src, nb.add(b0, nb.mul(nb.sub(b1, b0), nb.div(nb.add(r, 0.5), rows))))
    x = nb.sub(nb.mul(lvl, cols), c)
    lit = nb.clamp(x, 0.0, 1.0)
    head = nb.math('MAXIMUM', nb.sub(1.0, nb.math('ABSOLUTE', nb.sub(x, 1.0))), 0.0)  # the cell at the bar's end
    pts = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Position': pos}).outputs[0]
    pts = nb.store(pts, 'mx_val', lit)
    pts = nb.store(pts, 'mx_head', head)
    pts = nb.store(pts, 'mx_u', nb.div(nb.add(c, 0.5), cols))
    pts = nb.store(pts, 'mx_age', nb.div(r, rows))
    nb.next_col()
    quad = nb.node('GeometryNodeMeshGrid', {'Size X': 1.0, 'Size Y': 1.0, 'Vertices X': 2, 'Vertices Y': 2})
    rot = nb.node('FunctionNodeEulerToRotation', {'Euler': nb.xyz(math.pi / 2, 0.0, psi)}).outputs[0]
    iop = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': quad.outputs['Mesh'], 'Rotation': rot,
                                                   'Scale': nb.xyz(nb.mul(cw, g.socket('FillX')),
                                                                   nb.mul(ch, g.socket('FillY')), 1.0)})
    real = nb.node('GeometryNodeRealizeInstances', {'Geometry': iop.outputs[0]}).outputs[0]
    return nb.node('GeometryNodeSetMaterial', {'Geometry': real, 'Material': mat}).outputs[0]


def build_env_monitors():
    t = new_tree('MX Env Monitors')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.inp('Geometry', 'GEOMETRY', description='The monitor bank: its screen faces carry mx_scr (1 and up), mx_hero, '
          'mx_sw / mx_sh (their size) and mx_b0 / mx_b1 (the share of the spectrum they show)')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source')
    g.panel('Screens')
    g.inp('Rows', 'INT', 7, 1, 32, description='Bands on each monitor: a row each, the lowest at the bottom')
    g.inp('Cells', 'INT', 12, 1, 64, description="Cells in a row, lit from the left up to the band's level")
    g.inp('Hero Rows', 'INT', 16, 1, 64, key='HRows', description='Bands on the hero screen')
    g.inp('Hero Cells', 'INT', 28, 1, 128, key='HCells', description='Cells in a row of the hero screen')
    g.inp('Cell Fill', 'FLOAT', 0.8, 0.05, 1.0, subtype='FACTOR', key='FillX',
          description='How much of its slot a cell fills across (Max Hay: 0.62 to 0.8)')
    g.inp('Row Fill', 'FLOAT', 0.62, 0.05, 1.0, subtype='FACTOR', key='FillY',
          description='How much of its slot a cell fills up and down (the gaps between the rows)')
    g.panel('Levels')
    g.inp('Low', 'FLOAT', 0.42, 0.0, 0.95, subtype='FACTOR', description='The level that lights no cell')
    g.inp('Curve', 'FLOAT', 1.3, 0.25, 6.0, description='Shapes the levels: higher = only peaks reach the right')
    g.inp('Gain', 'FLOAT', 1.0, 0.0, 10.0, description='How far along the rows the music reaches')
    g.inp('Material', 'MATERIAL', description="The monitors' cells")
    g.inp('Hero Material', 'MATERIAL', key='HeroMat', description="The hero screen's cells")
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    bank = g.socket('Geometry')
    nb.next_col()
    # the faces' normals, kept as an attribute (Mesh to Points keeps attributes, not the normal)
    nrm = nb.node('GeometryNodeInputNormal').outputs['Normal']
    banked = nb.store(bank, 'mx_n', nrm, data_type='FLOAT_VECTOR', domain='FACE')
    mon = _cells(nb, g, C, src, banked, False, g.socket('Rows'), g.socket('Cells'), g.socket('Material'))
    nb.next_col()
    hero = _cells(nb, g, C, src, banked, True, g.socket('HRows'), g.socket('HCells'), g.socket('HeroMat'))
    nb.next_col()
    nb.link(_join(nb, bank, mon, hero), g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    t['mx_version'] = V26B_VERSION
    return t


BUILDERS = {'MX Env Glide': build_env_glide, 'MX Env Monitors': build_env_monitors}
for _b in BUILDERS.values():
    _b.version = V26B_VERSION
