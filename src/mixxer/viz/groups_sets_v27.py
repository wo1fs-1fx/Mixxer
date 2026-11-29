"""v27: geometry-node set pieces for the sets in envs_v27.py. Nothing runs at render time: each frame stands on its own
(the rain on the scene's clock, the bolts on inputs the set drives from the song's channels).

  MX Env Rain   MTR Animation's rain: streaks in a box falling at a steady speed, each wrapping round the box's
                height (closed form: z = fmod(z0 - speed t, h)), slanted by the wind; a share of them falls
  MX Env Bolt   MTR Animation's lightning: a bolt from Top to Bottom bent by fractal 4D noise (each octave twice as
                fine and half as wide, pinned at the top) with branches; drawn while its Strike is on, a new shape
                whenever its Shape changes
"""
from .groups_art import _rand
from .nodes import NB, Iface, new_tree

V27S_VERSION = 1


def _rain_mesh(nb, g):
    """One streak: a three-sided tube from the drop up its trail (along the slant), its radius the Thickness."""
    s = g.socket('Streak')
    line = nb.node('GeometryNodeCurvePrimitiveLine', props={'mode': 'POINTS'},
                   inputs={'Start': (0.0, 0.0, 0.0), 'End': nb.xyz(nb.mul(nb.mul(g.socket('Wind'), s), -1.0), 0.0, s)})
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 3, 'Radius': g.socket('Thickness')})
    return nb.node('GeometryNodeCurveToMesh', {'Curve': line.outputs[0], 'Profile Curve': prof.outputs['Curve'],
                                               'Fill Caps': False}).outputs[0]


# ------------------------------------------------------------------------------------ MX Env Rain (MTR Animation)
def build_env_rain():
    t = new_tree('MX Env Rain')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Rain')
    g.inp('Count', 'INT', 6000, 0, 200000, description='Streaks in the box (MTR: 6000)')
    g.inp('Share', 'FLOAT', 1.0, 0.0, 1.0, subtype='FACTOR', description='The share of them falling (the set drives '
          'it: heavier in the drop)')
    g.inp('Width', 'FLOAT', 26.0, 0.0, 500.0, subtype='DISTANCE')
    g.inp('Depth', 'FLOAT', 30.0, 0.0, 500.0, subtype='DISTANCE')
    g.inp('Height', 'FLOAT', 14.0, 0.1, 200.0, subtype='DISTANCE', description='From the floor up: a streak that '
          'reaches the floor starts again at the top')
    g.inp('Floor Height', 'FLOAT', -1.6, -100.0, 100.0, subtype='DISTANCE', key='Floor')
    g.inp('Speed', 'FLOAT', 9.0, 0.0, 100.0, description='How fast it falls (m/s; MTR: 9): a steady speed, never the '
          "music's")
    g.inp('Streak', 'FLOAT', 0.32, 0.0, 5.0, subtype='DISTANCE', description='Length of a streak (MTR: 0.32)')
    g.inp('Thickness', 'FLOAT', 0.0035, 0.0, 0.2, subtype='DISTANCE')
    g.inp('Wind', 'FLOAT', 0.12, -3.0, 3.0, description='The slant: sideways metres per metre of fall (MTR: 0.12)')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.inp('Material', 'MATERIAL')
    g.nodes(nb)
    idx = nb.index()
    seed = g.socket('Seed')
    rx = _rand(nb, -0.5, 0.5, idx, nb.add(seed, 1.0))
    ry = _rand(nb, -0.5, 0.5, idx, nb.add(seed, 2.0))
    rz = _rand(nb, 0.0, 1.0, idx, nb.add(seed, 3.0))
    nb.next_col()
    h = nb.math('MAXIMUM', g.socket('Height'), 0.01)
    sec = nb.node('GeometryNodeInputSceneTime').outputs['Seconds']
    z = nb.math('FLOORED_MODULO', nb.sub(nb.mul(rz, h), nb.mul(g.socket('Speed'), sec)), h)   # 0 .. h, wrapping
    x = nb.add(nb.mul(rx, g.socket('Width')), nb.mul(g.socket('Wind'), nb.sub(h, z)))
    pos = nb.xyz(x, nb.mul(ry, g.socket('Depth')), nb.add(z, g.socket('Floor')))
    pts = nb.node('GeometryNodePoints', {'Count': g.socket('Count'), 'Position': pos, 'Radius': 0.01}).outputs[0]
    falling = nb.compare('LESS_THAN', nb.div(idx, nb.math('MAXIMUM', g.socket('Count'), 1.0)), g.socket('Share'))
    nb.next_col()
    iop = nb.node('GeometryNodeInstanceOnPoints', {'Points': pts, 'Selection': falling,
                                                   'Instance': _rain_mesh(nb, g)})
    real = nb.node('GeometryNodeRealizeInstances', {'Geometry': iop.outputs[0]}).outputs[0]
    geo = nb.store(real, 'mx_glow', 1.0)
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': geo, 'Material': g.socket('Material')})
    nb.link(mat.outputs[0], g.out_socket('Geometry'))
    t['mx_version'] = V27S_VERSION
    return t


# ------------------------------------------------------------------------------------ MX Env Bolt (MTR Animation)
def _fractal(nb, t, freq, seed, w, octaves=4):
    """MTR's bolt detail passes as one closed form: octaves of 4D noise along t, each twice as fine and half as strong
    (his resample-and-displace repeat zone), centred on 0. Returns a vector (its X and Y bend the bolt sideways)."""
    acc = None
    for k in range(octaves):
        n = nb.node('ShaderNodeTexNoise', props={'noise_dimensions': '4D'},
                    inputs={'Vector': nb.xyz(nb.mul(t, nb.mul(freq, float(2 ** k))), nb.add(seed, 3.7 * k), 0.0),
                            'W': nb.add(w, 1.31 * k), 'Scale': 1.0, 'Detail': 1.0, 'Roughness': 0.5})
        c = nb.vmath('SCALE', nb.vmath('SUBTRACT', nb.out(n, 'Color'), (0.5, 0.5, 0.5)), scale=0.5 ** k)
        acc = c if acc is None else nb.vmath('ADD', acc, c)
    return acc


def build_env_bolt():
    t = new_tree('MX Env Bolt')
    nb, g = NB(t), Iface(t)
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Bolt')
    g.inp('Top', 'VECTOR', (0.0, 0.0, 12.0), subtype='TRANSLATION', description='Where the strike starts')
    g.inp('Bottom', 'VECTOR', (0.0, 0.0, 0.0), subtype='TRANSLATION', description='Where it ends')
    g.inp('Points', 'INT', 72, 4, 1000, description='Points along the main channel')
    g.inp('Branches', 'INT', 4, 0, 32)
    g.inp('Branch Points', 'INT', 24, 2, 500, key='BPoints')
    g.inp('Wander', 'FLOAT', 0.28, 0.0, 3.0, description='How far the noise bends it, as a share of its length')
    g.inp('Kinks', 'FLOAT', 2.2, 0.0, 50.0, description='Bends of the first (coarsest) octave along the bolt')
    g.inp('Radius', 'FLOAT', 0.05, 0.0, 2.0, subtype='DISTANCE', description='At the top (it tapers to the end)')
    g.panel('Strike')
    g.inp('Strike', 'FLOAT', 0.0, 0.0, 10.0, description='The bolt is drawn while this is on (the set drives it '
          'with the flash) and glows with it')
    g.inp('Shape', 'FLOAT', 0.0, -1.0e6, 1.0e6, description='A new bolt for every new value (the set steps it on '
          'the beat)')
    g.inp('Seed', 'INT', 0, 0, 100000)
    g.inp('Material', 'MATERIAL')
    g.nodes(nb)
    top, bot = g.socket('Top'), g.socket('Bottom')
    P, B, Pb = g.socket('Points'), g.socket('Branches'), g.socket('BPoints')
    seed = g.socket('Seed')
    w = g.socket('Shape')
    span = nb.vmath('SUBTRACT', bot, top)
    L = nb.math('MAXIMUM', nb.vmath('LENGTH', span), 0.01)
    ax = nb.vmath('NORMALIZE', span)
    side = nb.vmath('NORMALIZE', nb.vmath('CROSS_PRODUCT', ax, (0.0, 0.0, 1.0)))
    side = nb.vmath('NORMALIZE', nb.vmath('ADD', side, (0.0001, 0.0002, 0.0)))     # (a vertical bolt: still a side)
    s2 = nb.vmath('CROSS_PRODUCT', ax, side)
    nb.next_col()
    # which curve each point is on: the main channel (0) or a branch (1 ..), and where along it (s 0 .. 1)
    count = nb.add(P, nb.mul(B, Pb))
    idx = nb.index()
    is_br = nb.compare('GREATER_EQUAL', idx, P)
    j = nb.math('MAXIMUM', nb.sub(idx, P), 0.0)
    b = nb.math('FLOOR', nb.div(j, nb.math('MAXIMUM', Pb, 1.0)))
    s_main = nb.div(idx, nb.math('MAXIMUM', nb.sub(P, 1.0), 1.0))
    s_br = nb.div(nb.sub(j, nb.mul(b, Pb)), nb.math('MAXIMUM', nb.sub(Pb, 1.0), 1.0))
    s = nb.switch('FLOAT', is_br, s_main, s_br)
    cid = nb.switch('FLOAT', is_br, 0.0, nb.add(b, 1.0))
    bi = nb.float_to_int(b)
    t_root = _rand(nb, 0.12, 0.7, bi, nb.add(seed, 11.0))
    nb.next_col()
    # the main channel at t (a branch's points: at its root), bent by the fractal, pinned at the top
    t_main = nb.switch('FLOAT', is_br, s, t_root)
    bend = _fractal(nb, t_main, g.socket('Kinks'), nb.mul(seed, 0.731), w)
    bx, by, _bz = nb.sep(bend)
    pin = nb.map_range(t_main, 0.0, 0.055, 0.0, 1.0, interp='SMOOTHSTEP')
    amp = nb.mul(nb.mul(L, g.socket('Wander')), pin)
    off = nb.vmath('ADD', nb.vmath('SCALE', side, scale=nb.mul(bx, amp)), nb.vmath('SCALE', s2, scale=nb.mul(by, amp)))
    main = nb.vmath('ADD', nb.vmath('ADD', top, nb.vmath('SCALE', ax, scale=nb.mul(t_main, L))), off)
    nb.next_col()
    # a branch: off the main channel at its root, down and to one side, with its own (finer) bend
    r1 = _rand(nb, -1.0, 1.0, bi, nb.add(seed, 12.0))
    r2 = _rand(nb, -0.5, 0.5, bi, nb.add(seed, 13.0))
    lb = nb.mul(L, _rand(nb, 0.18, 0.42, bi, nb.add(seed, 14.0)))
    bdir = nb.vmath('NORMALIZE', nb.vmath('ADD', ax, nb.vmath('ADD', nb.vmath('SCALE', side, scale=nb.mul(r1, 0.9)),
                                                               nb.vmath('SCALE', s2, scale=r2))))
    bb = _fractal(nb, s, nb.mul(g.socket('Kinks'), 1.6), nb.add(nb.mul(seed, 0.37), nb.mul(b, 5.3)), w, 3)
    cx, cy, _cz = nb.sep(bb)
    bamp = nb.mul(nb.mul(lb, g.socket('Wander')), nb.map_range(s, 0.0, 0.1, 0.0, 1.0, interp='SMOOTHSTEP'))
    boff = nb.vmath('ADD', nb.vmath('SCALE', side, scale=nb.mul(cx, bamp)),
                    nb.vmath('SCALE', s2, scale=nb.mul(cy, bamp)))
    branch = nb.vmath('ADD', nb.vmath('ADD', main, nb.vmath('SCALE', bdir, scale=nb.mul(s, lb))), boff)
    pos = nb.switch('VECTOR', is_br, main, branch)
    nb.next_col()
    # the strike: drawn while Strike is on (his Threshold on the spline factor, all at once at our frame rate)
    strike = g.socket('Strike')
    trim = nb.switch('FLOAT', is_br, s, nb.madd(s, nb.mul(nb.sub(1.0, t_root), 0.5), t_root))
    thr = nb.math('MINIMUM', nb.mul(nb.sub(strike, 0.03), 40.0), 1.02)
    gone = nb.compare('GREATER_THAN', trim, thr)
    br_r = nb.mul(nb.mul(nb.madd(t_root, -0.8, 1.0), 0.45), nb.madd(s, -0.7, 1.0))
    rad = nb.mul(g.socket('Radius'), nb.switch('FLOAT', is_br, nb.madd(s, -0.8, 1.0), br_r))
    glow = nb.mul(nb.math('MINIMUM', strike, 4.0), nb.switch('FLOAT', is_br, nb.madd(s, -0.35, 1.0), 0.6))
    pts = nb.node('GeometryNodePoints', {'Count': nb.float_to_int(count), 'Position': pos, 'Radius': 0.01}).outputs[0]
    pts = nb.store(pts, 'mx_r', rad)
    pts = nb.store(pts, 'mx_glow', glow)
    pts = nb.store(pts, 'mx_val', strike)
    pts = nb.store(pts, 'mx_w', s)
    pts = nb.store(pts, 'mx_gid', nb.float_to_int(cid), data_type='INT')
    pts = nb.node('GeometryNodeDeleteGeometry', props={'domain': 'POINT', 'mode': 'ALL'},
                  inputs={'Geometry': pts, 'Selection': gone}).outputs[0]
    nb.next_col()
    crv = nb.node('GeometryNodePointsToCurves', {'Points': pts, 'Curve Group ID': nb.named('mx_gid', 'INT'),
                                                 'Weight': nb.named('mx_w')}).outputs[0]
    for a in ('mx_gid', 'mx_w'):
        crv = nb.node('GeometryNodeRemoveAttribute', {'Geometry': crv, 'Name': a}).outputs[0]
    prof = nb.node('GeometryNodeCurvePrimitiveCircle', {'Resolution': 5, 'Radius': 1.0})
    c2m = nb.node('GeometryNodeCurveToMesh', {'Curve': crv, 'Profile Curve': prof.outputs['Curve'],
                                               'Scale': nb.named('mx_r'), 'Fill Caps': False}).outputs[0]
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': c2m, 'Material': g.socket('Material')})
    # between strikes nothing is built (the Switch only evaluates the branch it passes)
    on = nb.switch('GEOMETRY', nb.compare('GREATER_THAN', strike, 0.03), None, mat.outputs[0])
    nb.link(on, g.out_socket('Geometry'))
    t['mx_version'] = V27S_VERSION
    return t


BUILDERS = {'MX Env Rain': build_env_rain, 'MX Env Bolt': build_env_bolt}
for _b in BUILDERS.values():
    _b.version = V27S_VERSION
