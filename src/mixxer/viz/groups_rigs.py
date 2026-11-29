"""v27: the geometry-node pieces the artists' rigs (rigs.py) put in a scene.

  MX Rig Dust   Max Hay's and MTR Animation's dust: motes hanging in the air of the key beam, drifting on a slow
                4D noise and sinking a few centimetres a second (wrapping round the box), each a tiny sphere that only
                shows where the light catches it. Closed form: every frame on its own (seconds from the song frame).
"""
from .groups import Ctx, data_inputs
from .groups_art import _fract, _rand, _store_all
from .nodes import NB, Iface, new_tree

RIGS_VERSION = 1


def build_dust():
    t = new_tree('MX Rig Dust')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Dust')
    g.inp('Count', 'INT', 1200, 1, 20000)
    g.inp('Width', 'FLOAT', 14.0, 0.0, 200.0, subtype='DISTANCE')
    g.inp('Depth', 'FLOAT', 14.0, 0.0, 200.0, subtype='DISTANCE')
    g.inp('Height', 'FLOAT', 6.0, 0.0, 200.0, subtype='DISTANCE')
    g.inp('Floor Height', 'FLOAT', -1.6, -100.0, 100.0, subtype='DISTANCE', key='Floor')
    g.inp('Sink (m/s)', 'FLOAT', 0.03, -2.0, 2.0, key='Sink')
    g.inp('Drift', 'FLOAT', 0.35, 0.0, 10.0, subtype='DISTANCE')
    g.inp('Size', 'FLOAT', 0.006, 0.0, 0.2, subtype='DISTANCE')
    g.inp('Material', 'MATERIAL')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    pts = nb.node('GeometryNodePoints', {'Count': g.socket('Count'), 'Radius': 0.01})
    idx = nb.index()
    r0 = _rand(nb, 0.0, 1.0, idx, 11)
    rx = _rand(nb, -0.5, 0.5, idx, 13)
    ry = _rand(nb, -0.5, 0.5, idx, 17)
    rs = _rand(nb, 0.5, 1.6, idx, 19)
    sec = nb.div(nb.math('MAXIMUM', C.frame, 0.0), g.socket('FPS'))
    h = nb.math('MAXIMUM', g.socket('Height'), 0.01)
    life = _fract(nb, nb.sub(r0, nb.div(nb.mul(nb.mul(sec, g.socket('Sink')), rs), h)))
    nz = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '4D'},
                 inputs={'Vector': nb.xyz(nb.mul(rx, 7.0), nb.mul(ry, 7.0), nb.mul(r0, 5.0)),
                         'W': nb.div(sec, 9.0), 'Scale': 0.7, 'Detail': 1.0})
    off = nb.vmath('SCALE', nb.vmath('SUBTRACT', nb.out(nz, 'Color'), (0.5, 0.5, 0.5)),
                   scale=nb.mul(g.socket('Drift'), 2.0))
    ox, oy, oz = nb.sep(off)
    p = nb.xyz(nb.add(nb.mul(rx, g.socket('Width')), ox), nb.add(nb.mul(ry, g.socket('Depth')), oy),
               nb.add(nb.madd(life, g.socket('Height'), g.socket('Floor')), nb.mul(oz, 0.3)))
    pts2 = nb.node('GeometryNodeSetPosition', {'Geometry': pts.outputs[0], 'Position': p})
    fade = nb.mul(nb.map_range(life, 0.0, 0.06, 0.0, 1.0), nb.map_range(life, 0.94, 1.0, 1.0, 0.0))
    geo = _store_all(nb, pts2.outputs[0], fade, life, r0, 0.0)
    geo = nb.store(geo, 'mx_glow', fade)
    ico = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': 1})
    sz = nb.mul(nb.mul(g.socket('Size'), rs), fade)
    iop = nb.node('GeometryNodeInstanceOnPoints', {'Points': geo, 'Instance': ico.outputs['Mesh'],
                                                   'Scale': nb.xyz(sz, sz, sz)})
    real = nb.node('GeometryNodeRealizeInstances', {'Geometry': iop.outputs[0]})
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': real.outputs[0], 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    t['mx_version'] = RIGS_VERSION
    return t


BUILDERS = {'MX Rig Dust': build_dust}
for _b in BUILDERS.values():
    _b.version = RIGS_VERSION
