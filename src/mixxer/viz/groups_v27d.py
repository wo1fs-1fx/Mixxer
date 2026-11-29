"""v27: geometry-node visualizers from the artists' skills (their techniques, not their scenes) - part d. Each reads the
baked audio like groups.py's (MX_DATA_*: plays, scrubs and renders exactly, nothing running at render time) and stores
mx_val / mx_age / mx_u / mx_kick / mx_glow, so it wears any Surface and takes any Visualizer Effect.

  MX BloodMoon  XVNI's moon (an emissive disc low in the sky behind the stage) breathing with the bass, ringed by a
                corona of his fire cards: a flame tongue a band round the rim (mirrored: the lows at the top), as long
                as its band is loud, flaring on the kick, its tip licking to a new sway every second frame (on 2s).
                The face stores its unit-disc coordinates in mx_uv (mx_flame 0); a tongue its card coordinates and
                seed (mx_flame 1), for the Fire Card surface (looks_v27d.py)
"""
import math

from .groups import REACT_CHANNELS, SPEC_SOURCES, Ctx, _join, _menu_default, data_inputs
from .groups_art import _rand, _store_all
from .groups_v26 import _mirror_band
from .nodes import NB, Iface, new_tree

V27D_VERSION = 1


# ------------------------------------------------------------------------------------ MX BloodMoon (XVNI)
def build_blood_moon():
    t = new_tree('MX BloodMoon')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Source')
    g.inp('Source', 'MENU', key='Source', description='The spectrum the flame tongues follow')
    g.inp('React To', 'MENU', key='React', description='The hits that flare the tongues')
    g.panel('Moon')
    g.inp('Radius', 'FLOAT', 11.0, 0.0, 500.0, subtype='DISTANCE', description="The moon's radius (XVNI's blood moon: "
          '16 m across, 60 m off)')
    g.inp('Segments', 'INT', 96, 8, 512, description='Round its edge')
    g.inp('Breath', 'FLOAT', 0.04, 0.0, 1.0, subtype='FACTOR', description='How much the bass swells it (a share of '
          'its radius)')
    g.panel('Corona')
    g.inp('Tongues', 'INT', 56, 0, 1024, description='Flame tongues round the rim, a band each, mirrored: the lows '
          'at the top, the highs at the bottom')
    g.inp('Length', 'FLOAT', 0.12, 0.0, 4.0, description="A quiet tongue's length (a share of the radius)")
    g.inp('Band Length', 'FLOAT', 0.5, 0.0, 4.0, description='How much its band lengthens a tongue (a share of the '
          'radius)')
    g.inp('Width', 'FLOAT', 0.5, 0.0, 3.0, description="A tongue's width as a share of its length (his fire card: "
          '0.62): neighbours overlap into one fire')
    g.inp('Curve', 'FLOAT', 1.5, 0.25, 6.0, description='Shapes the levels: higher = only the loudest bands reach out')
    g.inp('Kick Flare', 'FLOAT', 0.35, 0.0, 4.0, description='How much longer a hit makes every tongue')
    g.inp('Lick', 'FLOAT', 0.6, 0.0, 4.0, description='How far the tips sway (a share of their width), to a new sway '
          'every second frame (on 2s)')
    g.inp('Turn (turns per bar)', 'FLOAT', 0.01, -2.0, 2.0, key='Turn', description='The corona creeping round the '
          'moon (the motion that is not the music)')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.panel('Look')
    g.inp('Material', 'MATERIAL')
    data_inputs(g)
    g.nodes(nb)
    C = Ctx(nb, g)
    src = nb.menu_switch(g.socket('Source'), SPEC_SOURCES)
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    kick = C.chan_at_s(react, C.frame)
    bass = C.chan_at('ch_bass', C.frame)
    bar = C.chan_at('ch_bar', C.frame)
    seed = g.socket('Seed')
    R = nb.mul(g.socket('Radius'), nb.madd(g.socket('Breath'), bass, 1.0))
    nb.next_col()
    # the face: a disc facing the camera (-Y); its unit coordinates kept for the surface (mx_uv)
    disc = nb.node('GeometryNodeMeshCircle', {'Vertices': g.socket('Segments'), 'Radius': 1.0},
                   props={'fill_type': 'TRIANGLE_FAN'}).outputs[0]
    px, py, _pz = nb.sep(nb.position())
    face = nb.store(disc, 'mx_uv', nb.position(), data_type='FLOAT_VECTOR')
    face = _store_all(nb, face, bass, 0.0, nb.madd(nb.math('ARCTAN2', py, px), 0.5 / math.pi, 0.5), kick)
    face = nb.store(nb.store(face, 'mx_glow', 1.0), 'mx_flame', 0.0)
    face = nb.node('GeometryNodeSetPosition', {'Geometry': face,
                                               'Position': nb.xyz(nb.mul(px, R), 0.0, nb.mul(py, R))}).outputs[0]
    nb.next_col()
    # the corona: a tongue per point round the rim, its band, length, width and sway (the sway on 2s)
    K = g.socket('Tongues')
    idx = nb.index()
    # each tongue its own size and a little off its slot, so the corona is one fire, not a comb
    r_len = _rand(nb, 0.55, 1.35, idx, nb.add(seed, 3.0))
    r_wid = _rand(nb, 0.75, 1.5, idx, nb.add(seed, 4.0))
    r_jit = _rand(nb, -0.45, 0.45, idx, nb.add(seed, 5.0))
    u = nb.div(nb.add(nb.add(idx, 0.5), r_jit), nb.math('MAXIMUM', K, 1.0))
    th = nb.add(nb.mul(u, 2 * math.pi), nb.mul(nb.mul(g.socket('Turn'), bar), 2 * math.pi))
    band = _mirror_band(nb, g, nb.add(nb.div(th, 2 * math.pi), 0.75))          # lows at the top
    lvl = nb.math('POWER', nb.math('MAXIMUM', C.spec_at(src, C.frame, band), 0.0), g.socket('Curve'))
    lvl = nb.math('MINIMUM', lvl, 1.3)
    L = nb.mul(nb.mul(nb.mul(R, nb.madd(g.socket('Band Length'), lvl, g.socket('Length'))), r_len),
               nb.madd(g.socket('Kick Flare'), kick, 1.0))
    W = nb.math('MAXIMUM', nb.mul(nb.mul(L, g.socket('Width')), r_wid), nb.mul(R, 0.06))     # (his card: 0.62 : 1)
    two = nb.math('FLOOR', nb.div(nb.scene_frame(), 2.0))
    sway = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '4D'},
                   inputs={'Vector': nb.xyz(nb.mul(idx, 0.37), nb.mul(seed, 0.53), 0.0), 'W': nb.mul(two, 0.23),
                           'Scale': 1.0, 'Detail': 1.0})
    lick = nb.mul(nb.mul(nb.sub(nb.out(sway, 'Factor'), 0.5), 2.0), nb.mul(g.socket('Lick'), W))
    sd = _rand(nb, 0.0, 1.0, idx, nb.add(seed, 9.0))
    pts = nb.node('GeometryNodePoints', {'Count': K, 'Radius': 0.01}).outputs[0]
    pts = _store_all(nb, pts, nb.madd(kick, 0.3, lvl), 0.0, u, kick)
    pts = nb.store(nb.store(pts, 'mx_glow', nb.madd(kick, 0.4, 1.0)), 'mx_flame', 1.0)
    for name, v in (('mx_th', th), ('mx_len', L), ('mx_wid', W), ('mx_lick', lick), ('mx_seed', sd)):
        pts = nb.store(pts, name, v)
    nb.next_col()
    # each tongue a card (2 x 8 vertices) along the radius, rooted inside the rim, a hair in front of the face
    card = nb.node('GeometryNodeMeshGrid', {'Size X': 1.0, 'Size Y': 1.0, 'Vertices X': 2, 'Vertices Y': 8}).outputs[0]
    gx, gy, _gz = nb.sep(nb.position())
    card = nb.store(nb.store(card, 'mx_cu', nb.add(gx, 0.5)), 'mx_cv', nb.add(gy, 0.5))
    iop = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts, 'Instance': card})
    tongues = nb.node('GeometryNodeRealizeInstances', {'Geometry': iop.outputs[0]}).outputs[0]
    nb.next_col()
    cu, cv = nb.named('mx_cu'), nb.named('mx_cv')
    tht = nb.named('mx_th')
    rad = nb.madd(cv, nb.named('mx_len'), nb.mul(R, 0.88))
    side = nb.add(nb.mul(nb.sub(cu, 0.5), nb.named('mx_wid')), nb.mul(nb.named('mx_lick'), nb.mul(cv, cv)))
    c, s = nb.math('COSINE', tht), nb.math('SINE', tht)
    pos = nb.xyz(nb.sub(nb.mul(c, rad), nb.mul(s, side)), nb.mul(R, -0.02), nb.add(nb.mul(s, rad), nb.mul(c, side)))
    tongues = nb.node('GeometryNodeSetPosition', {'Geometry': tongues, 'Position': pos}).outputs[0]
    tongues = nb.store(tongues, 'mx_uv', nb.xyz(cu, cv, nb.named('mx_seed')), data_type='FLOAT_VECTOR')
    for a in ('mx_cu', 'mx_cv', 'mx_th', 'mx_len', 'mx_wid', 'mx_lick', 'mx_seed'):
        tongues = nb.node('GeometryNodeRemoveAttribute', {'Geometry': tongues, 'Name': a}).outputs[0]
    nb.next_col()
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': _join(nb, face, tongues), 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    _menu_default(g, 'Source', 'Mix')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = V27D_VERSION
    return t


BUILDERS = {'MX BloodMoon': build_blood_moon}
for _b in BUILDERS.values():
    _b.version = V27D_VERSION
