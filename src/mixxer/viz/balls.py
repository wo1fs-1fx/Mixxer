"""MX Balls: any visualizer as balls - CC Ball Action, live, on the music.

A geometry-nodes modifier added after a visualizer's own (MX Scope, MX Spectrum, MX Orb, MX Spline ...): every frame
it takes what the visualizer made and turns it into balls on a grid (Grid: the CC Ball Action look, balls snapped to
a lattice) or scattered over its surface (Surface), each ball wearing the visualizer's own colour and glow (its
mx_val / mx_age / mx_u / mx_kick / mx_glow attributes carry over). The balls then move with a channel of the song:

  Scatter   each ball jumps off in its own direction on a hit and falls back in
  Burst     the balls burst out from the middle
  Twist     the shape twists round its vertical axis, more at the top
  Pulse     the balls swell on a hit
  Wave      a wave runs through them, travelling on the beat
  Jitter    the balls hop to random spots in steps
  Drop      the balls jump up on a hit and drop back

Amount is how far, Rest how much stays moved between hits. The baked channel data is read like every visualizer
does (MX_DATA_Chan), so it plays, scrubs and renders exactly, nothing running at render time.
"""
import math

from .nodes import NB, Iface, new_tree

BALLS_VERSION = 4        # 3: Intensity and Feel in React To; 4: Bass Note and Bass Pitch
MOTIONS = ['Scatter', 'Burst', 'Twist', 'Pulse', 'Wave', 'Jitter', 'Drop']
MOD = 'MX Balls'


def build_balls():
    from .groups import REACT_CHANNELS, Ctx, data_inputs
    t = new_tree('MX Balls')
    nb, g = NB(t), Iface(t)
    g.inp('Geometry', 'GEOMETRY')
    g.outp('Geometry', 'GEOMETRY')
    g.panel('Balls')
    g.inp('Look', 'MENU', description='Grid: balls snapped to a lattice (the CC Ball Action look). Surface: balls '
                                      'scattered evenly over the visualizer', key='Look')
    g.inp('Spacing', 'FLOAT', 0.14, 0.01, 5.0, subtype='DISTANCE', description='Grid size: one ball every this far')
    g.inp('Ball Size', 'FLOAT', 0.9, 0.05, 3.0, description='Ball diameter as a share of the spacing')
    g.inp('Detail', 'INT', 1, 0, 3, description='Ball roundness (icosphere subdivisions)')
    g.inp('Keep Shape', 'BOOL', False, description='Keep the visualizer itself too, the balls on top')
    g.panel('Motion')
    g.inp('Motion', 'MENU', description='How the balls move with the music', key='Motion')
    g.inp('React To', 'MENU', description='The channel that moves them', key='React')
    g.inp('Amount', 'FLOAT', 1.0, 0.0, 10.0, description='How far they move on a hit')
    g.inp('Rest', 'FLOAT', 0.0, 0.0, 1.0, description='How much stays moved between hits')
    g.inp('Seed', 'INT', 3, 0, 100000, description='Another random take')
    g.inp('Material', 'MATERIAL')
    data_inputs(g)
    gi, go = g.nodes(nb)
    C = Ctx(nb, g)
    look = nb.menu_switch(g.socket('Look'), [('Grid', 0), ('Surface', 1)], data_type='INT')
    motion = nb.menu_switch(g.socket('Motion'), [(m, i) for i, m in enumerate(MOTIONS)], data_type='INT')
    react = nb.menu_switch(g.socket('React'), REACT_CHANNELS)
    s = g.socket('Spacing')
    nb.next_col()
    # ------------------------------------------------------------------ points on the visualizer
    src = nb.node('GeometryNodeRealizeInstances', {'Geometry': g.socket('Geometry')})
    parts = nb.node('GeometryNodeSeparateComponents', {'Geometry': src.outputs[0]})
    mesh = nb.out(parts, 'Mesh')
    curves = nb.out(parts, 'Curve')
    inv_s2 = nb.div(1.0, nb.math('MAXIMUM', nb.mul(s, s), 1e-6))
    dr = nb.node('GeometryNodeDistributePointsOnFaces', props={'distribute_method': 'RANDOM'},
                 inputs={'Mesh': mesh, 'Density': nb.mul(inv_s2, 2.5), 'Seed': g.socket('Seed')})
    dp = nb.node('GeometryNodeDistributePointsOnFaces', props={'distribute_method': 'POISSON'},
                 inputs={'Mesh': mesh, 'Distance Min': s, 'Density Max': nb.mul(inv_s2, 4.0),
                         'Seed': g.socket('Seed')})
    cp = nb.node('GeometryNodeCurveToPoints', props={'mode': 'LENGTH'}, inputs={'Curve': curves, 'Length': s})
    j_grid = nb.node('GeometryNodeJoinGeometry')
    nb.link(nb.out(dr, 'Points'), j_grid.inputs[0])
    nb.link(nb.out(cp, 'Points'), j_grid.inputs[0])
    j_surf = nb.node('GeometryNodeJoinGeometry')
    nb.link(nb.out(dp, 'Points'), j_surf.inputs[0])
    nb.link(nb.out(cp, 'Points'), j_surf.inputs[0])
    # Grid: snap to the lattice and keep one ball per cell
    snapped = nb.vmath('SNAP', nb.position(), nb.xyz(s, s, s))
    sp_grid = nb.node('GeometryNodeSetPosition', {'Geometry': j_grid.outputs[0], 'Position': snapped})
    merged = nb.node('GeometryNodeMergeByDistance', {'Geometry': sp_grid.outputs[0], 'Distance': nb.mul(s, 0.45)})
    pts = nb.switch('GEOMETRY', nb.compare('EQUAL', look, 1, data_type='INT'), merged.outputs[0], j_surf.outputs[0])
    nb.next_col()
    # ------------------------------------------------------------------ the music
    ch = C.chan_at_s(react, C.frame)
    env = nb.clamp(nb.madd(ch, g.socket('Amount'), g.socket('Rest')), 0.0, 4.0)
    beat = C.chan_at('ch_beat', C.frame)
    bb = nb.node('GeometryNodeBoundBox', {'Geometry': pts})
    bmin, bmax = nb.out(bb, 'Min'), nb.out(bb, 'Max')
    ctr = nb.vmath('SCALE', nb.vmath('ADD', bmin, bmax), scale=0.5)
    ext = nb.vmath('SUBTRACT', bmax, bmin)
    ex, ey, ez = nb.sep(ext)
    R = nb.math('MAXIMUM', nb.mul(nb.vmath('LENGTH', ext), 0.5), 0.01)
    H = nb.math('MAXIMUM', ez, 0.01)
    p = nb.position()
    px, py, pz = nb.sep(p)
    # a random value per lattice cell (white noise of the position): stable from frame to frame
    wn = nb.node('ShaderNodeTexWhiteNoise', props={'noise_dimensions': '4D'},
                 inputs={'Vector': nb.vmath('SCALE', p, scale=nb.div(1.0, s)), 'W': g.socket('Seed')})
    rnd = nb.vmath('SUBTRACT', nb.vmath('SCALE', nb.out(wn, 'Color'), scale=2.0), nb.xyz(1, 1, 1))
    rdir = nb.vmath('NORMALIZE', rnd)
    rz = nb.out(wn, 'Value')
    nb.next_col()
    # Scatter
    off_scatter = nb.vmath('SCALE', rdir, scale=nb.mul(nb.mul(env, s), 7.0))
    # Burst
    out_dir = nb.vmath('NORMALIZE', nb.vmath('SUBTRACT', p, ctr))
    off_burst = nb.vmath('SCALE', out_dir, scale=nb.mul(nb.mul(env, R), 0.45))
    # Twist (round the vertical axis through the middle, more at the top)
    _cx, _cy, _cz = nb.sep(ctr)
    _mx, _my, _mz = nb.sep(bmin)
    hrel = nb.clamp(nb.div(nb.sub(pz, _mz), H), 0.0, 1.0)
    ang = nb.mul(nb.mul(env, hrel), 1.4)
    rot = nb.node('ShaderNodeVectorRotate', props={'rotation_type': 'Z_AXIS'},
                  inputs={'Vector': p, 'Center': ctr, 'Angle': ang})
    off_twist = nb.vmath('SUBTRACT', nb.out(rot, 'Vector'), p)
    # Wave: travels one wavelength every two beats
    lam = nb.math('MAXIMUM', nb.mul(nb.math('MAXIMUM', ex, ey), 0.35), nb.mul(s, 4.0))
    ph = nb.sub(nb.mul(nb.div(nb.add(px, py), lam), 2 * math.pi), nb.mul(beat, math.pi))
    off_wave = nb.xyz(0.0, 0.0, nb.mul(nb.mul(nb.math('SINE', ph), env), nb.mul(s, 4.0)))
    # Jitter: a new random spot every two frames
    step = nb.math('FLOOR', nb.mul(C.frame, 0.5))
    wj = nb.node('ShaderNodeTexWhiteNoise', props={'noise_dimensions': '4D'},
                 inputs={'Vector': nb.vmath('SCALE', p, scale=nb.div(1.0, s)), 'W': nb.add(step, g.socket('Seed'))})
    jr = nb.vmath('SUBTRACT', nb.vmath('SCALE', nb.out(wj, 'Color'), scale=2.0), nb.xyz(1, 1, 1))
    off_jitter = nb.vmath('SCALE', jr, scale=nb.mul(nb.mul(env, s), 2.5))
    # Drop: up on a hit, back down
    off_drop = nb.xyz(0.0, 0.0, nb.mul(nb.mul(env, H), nb.madd(rz, 0.8, 0.2)))
    zero = nb.xyz(0.0, 0.0, 0.0)
    off = nb.index_switch(motion, [off_scatter, off_burst, off_twist, zero, off_wave, off_jitter, off_drop],
                          data_type='VECTOR')
    moved = nb.node('GeometryNodeSetPosition', {'Geometry': pts, 'Offset': off})
    nb.next_col()
    # ------------------------------------------------------------------ balls
    pulse = nb.switch('FLOAT', nb.compare('EQUAL', motion, 3, data_type='INT'), 1.0, nb.add(1.0, nb.mul(env, 0.9)))
    size = nb.mul(nb.mul(s, g.socket('Ball Size')), pulse)
    ico = nb.node('GeometryNodeMeshIcoSphere', {'Radius': 0.5, 'Subdivisions': g.socket('Detail')})
    inst = nb.node('GeometryNodeInstanceOnPoints', {'Points': moved.outputs[0], 'Instance': nb.out(ico, 'Mesh'),
                                                     'Scale': nb.xyz(size, size, size)})
    real = nb.node('GeometryNodeRealizeInstances', {'Geometry': nb.out(inst, 'Instances')})
    geo = nb.store(real.outputs[0], 'mx_ball_env', env)
    sm = nb.node('GeometryNodeSetShadeSmooth', {'Geometry': geo, 'Shade Smooth': True})
    mat = nb.node('GeometryNodeSetMaterial', {'Geometry': sm.outputs[0], 'Material': g.socket('Material')})
    keep = nb.node('GeometryNodeJoinGeometry')
    nb.link(mat.outputs[0], keep.inputs[0])
    nb.link(g.socket('Geometry'), keep.inputs[0])
    final = nb.switch('GEOMETRY', g.socket('Keep Shape'), mat.outputs[0], keep.outputs[0])
    nb.link(final, g.out_socket('Geometry'))
    from .groups import _menu_default
    _menu_default(g, 'Look', 'Grid')
    _menu_default(g, 'Motion', 'Scatter')
    _menu_default(g, 'React', 'Kick')
    t['mx_version'] = BALLS_VERSION
    return t


build_balls.version = BALLS_VERSION
BUILDERS = {'MX Balls': build_balls}


# ====================================================================================== on a visualizer
def balls_mod(obj):
    for m in obj.modifiers:
        if m.type == 'NODES' and m.node_group is not None and m.node_group.name == MOD:
            return m
    return None


def has_balls(obj):
    return obj is not None and balls_mod(obj) is not None


def set_balls(obj, on=True, motion=None, react=None, spacing=None, amount=None, rest=None, look=None):
    """Turn a visualizer into balls (a modifier after its own), or back."""
    from . import groups, layers
    m = balls_mod(obj)
    if not on:
        if m is not None:
            obj.modifiers.remove(m)
            obj.update_tag()
        return None
    if m is None:
        tree = groups.ensure(MOD)
        m = obj.modifiers.new(MOD, 'NODES')
        m.node_group = tree
        vm = layers.viz_mod(obj)
        if vm is not None:
            try:
                layers.set_input(m, 'Material', layers.get_input(vm, 'Material'))
            except Exception as e:
                print('Mixxer balls material:', e)
            if spacing is None:
                # about 70 balls across the visualizer's widest side
                dims = obj.dimensions
                spacing = max(0.02, min(0.6, max(dims.x, dims.y, dims.z) / 70.0)) if max(dims) > 0 else 0.14
        layers.wire_data(m)
    for k, v in (('Motion', motion), ('React To', react), ('Spacing', spacing), ('Amount', amount), ('Rest', rest),
                 ('Look', look)):
        if v is not None:
            try:
                layers.set_input(m, k, v)
            except Exception as e:
                print('Mixxer balls %s: %s' % (k, e))
    obj.update_tag()
    return m
