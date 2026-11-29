"""
kinetic.motion - simple object, rig, camera and light animations with the named timing presets.

Objects that belong together (a machine) move through one KIN_Pivot empty at the bottom centre of their bounding box,
so a 300-part model spins, drops or floats as one piece. Everything is keyframed (editable in the Graph Editor);
loops use a Cycles modifier.
"""
import math

import bpy
from mathutils import Vector, Matrix

from . import core

RENDERABLE = {'MESH', 'CURVE', 'SURFACE', 'FONT', 'META', 'EMPTY', 'ARMATURE', 'LIGHT'}


# ---------------------------------------------------------------------------- pivot
def _bbox(objs):
    from .preview import world_bbox
    return world_bbox(objs)


def pivot_for(objs, name='KIN_Pivot', at='bottom'):
    """Empty at the bottom centre (or 'center') of objs; their top-level objects are parented to it (transform kept)."""
    objs = [o for o in objs if o.type in RENDERABLE]
    mn, mx = _bbox(objs)
    if mn is None:
        raise ValueError('nothing to pivot')
    c = (mn + mx) / 2
    loc = Vector((c.x, c.y, mn.z if at == 'bottom' else c.z))
    piv = bpy.data.objects.get(name)
    if piv is None:
        piv = bpy.data.objects.new(name, None)
        piv.empty_display_type = 'ARROWS'
        piv.empty_display_size = max((mx - mn).length * 0.15, 0.3)
        bpy.context.scene.collection.objects.link(piv)
    piv.location = loc
    bpy.context.view_layer.update()
    sel = set(objs)
    for o in objs:
        if o.parent is None or o.parent not in sel:
            if o.parent is piv:
                continue
            mw = o.matrix_world.copy()
            o.parent = piv
            o.matrix_parent_inverse = piv.matrix_world.inverted()
            o.matrix_world = mw
    return piv


def _axis_index(axis):
    return {'X': 0, 'Y': 1, 'Z': 2}[axis.upper()]


# ---------------------------------------------------------------------------- object motion
def turntable(obj, f0=1, f1=90, turns=1.0, axis='Z', preset='linear', loop=True, start_deg=None):
    """Full turns. With preset 'linear' and loop=True the turn repeats seamlessly (last frame = first frame + 360)."""
    i = _axis_index(axis)
    a0 = math.degrees(obj.rotation_euler[i]) if start_deg is None else start_deg
    end = f1 + 1 if loop else f1          # frame f1+1 == f0 of the next cycle
    return core.key_preset(obj, 'rotation_euler', i, preset, a0, a0 + 360.0 * turns, f0, end,
                           cycles='REPEAT_OFFSET' if loop else None)


def spin(obj, degrees=90.0, f0=1, f1=90, axis='Z', preset='hard_s', strength=2):
    i = _axis_index(axis)
    a0 = math.degrees(obj.rotation_euler[i])
    return core.key_preset(obj, 'rotation_euler', i, preset, a0, a0 + degrees, f0, f1, strength)


def bob(obj, height=0.15, period=48, f0=1, axis='Z'):
    """Seamless up / down float (sine-like keys + Cycles)."""
    i = _axis_index(axis)
    z0 = obj.location[i]
    keys = [core.K(f0, z0, vel=0, inn=0.5, out=0.5), core.K(f0 + period / 2, z0 + height, vel=0, inn=0.5, out=0.5),
            core.K(f0 + period, z0, vel=0, inn=0.5, out=0.5)]
    return core.anim(obj, 'location', i, keys, cycles='REPEAT')


def swing(obj, degrees=8.0, period=60, f0=1, axis='Y'):
    """Pendulum: rocks +-degrees around axis, seamless."""
    i = _axis_index(axis)
    a0 = math.degrees(obj.rotation_euler[i])
    keys = [core.K(f0, a0 - degrees, vel=0, inn=0.45, out=0.45), core.K(f0 + period / 2, a0 + degrees, vel=0, inn=0.45, out=0.45),
            core.K(f0 + period, a0 - degrees, vel=0, inn=0.45, out=0.45)]
    return core.anim(obj, 'rotation_euler', i, keys, cycles='REPEAT')


def pop_in(obj, f0=1, dur=20, preset='overshoot', strength=2):
    s = tuple(obj.scale)
    for i in range(3):
        core.key_preset(obj, 'scale', i, preset, 0.0, s[i], f0, f0 + dur, strength, deg=False)


def pop_out(obj, f0=70, dur=20, preset='launch', strength=1):
    s = tuple(obj.scale)
    for i in range(3):
        core.key_preset(obj, 'scale', i, preset, s[i], 0.0, f0, f0 + dur, strength, deg=False)


def drop_in(obj, height=3.0, f0=1, dur=30, preset='bounce', strength=2):
    z = obj.location.z
    return core.key_preset(obj, 'location', 2, preset, z + height, z, f0, f0 + dur, strength, deg=False)


def slide_in(obj, distance=4.0, f0=1, dur=40, direction=(1, 0, 0), preset='landing', strength=2):
    d = Vector(direction).normalized()
    for i in range(3):
        if abs(d[i]) > 1e-6:
            v1 = obj.location[i]
            core.key_preset(obj, 'location', i, preset, v1 - d[i] * distance, v1, f0, f0 + dur, strength, deg=False)


def pulse(obj, amount=0.05, period=24, f0=1):
    for i in range(3):
        s0 = obj.scale[i]
        keys = [core.K(f0, s0, vel=0), core.K(f0 + period * 0.25, s0 * (1 + amount), vel=0),
                core.K(f0 + period, s0, vel=0)]
        core.anim(obj, 'scale', i, keys, deg=False, cycles='REPEAT')


def shake(obj, strength=0.02, rot_deg=0.6, scale_frames=6.0, f0=None, f1=None):
    """Engine / impact rumble: noise on location and rotation (layered on any existing keys)."""
    out = []
    for i in range(3):
        fc = core.new_fcurve(obj, 'location', i, replace=False)
        if not fc.keyframe_points:
            fc.keyframe_points.insert(1, obj.location[i])
        m = fc.modifiers.new('NOISE')
        m.blend_type = 'ADD'
        m.scale, m.strength, m.phase = scale_frames, strength * 2, 1.7 + i * 3.1
        if f0 is not None and f1 is not None:
            m.use_restricted_range = True
            m.frame_start, m.frame_end = f0, f1
            m.blend_in = m.blend_out = 4
        out.append(fc)
    for i in range(3):
        fc = core.new_fcurve(obj, 'rotation_euler', i, replace=False)
        if not fc.keyframe_points:
            fc.keyframe_points.insert(1, obj.rotation_euler[i])
        m = fc.modifiers.new('NOISE')
        m.blend_type = 'ADD'
        m.scale, m.strength, m.phase = scale_frames * 1.3, math.radians(rot_deg) * 2, 5.3 + i * 2.2
        if f0 is not None and f1 is not None:
            m.use_restricted_range = True
            m.frame_start, m.frame_end = f0, f1
            m.blend_in = m.blend_out = 4
        out.append(fc)
    return out


def showcase_float(obj, f0=1, f1=90, height=0.12, turns=0.25):
    """Slow quarter turn while floating up and down - a product-shot hover."""
    spin(obj, 360 * turns, f0, f1, preset='hard_s', strength=1)
    return bob(obj, height=height, period=(f1 - f0 + 1), f0=f0)


def key_prop(obj, prop, v0, v1, f0=1, f1=90, preset='hard_s', strength=2):
    """Animate a custom property (rig controls such as E400_Root["main"])."""
    if prop not in obj.keys():
        raise KeyError(f'{obj.name} has no custom property {prop!r}')
    return core.key_preset(obj, f'["{prop}"]', 0, preset, v0, v1, f0, f1, strength, deg=False)


def key_rotation(obj, axis, d0, d1, f0=1, f1=90, preset='hard_s', strength=2):
    return core.key_preset(obj, 'rotation_euler', _axis_index(axis), preset, d0, d1, f0, f1, strength)


# ---------------------------------------------------------------------------- camera moves
def _machine_like(objs, forward=(1, 0, 0)):
    from .preview import Machine
    return Machine.from_objects(objs, forward=forward)


def camera_move(M, kind='orbit', f0=1, f1=90, lens=35.0, preset=None, strength=2, fill=0.78, az=35.0, span=None,
                height=None, shake=0.0, prefix='', col='RIG'):
    """Simple camera moves around machine M (preview.Machine or a list of objects):
      orbit       az -> az + span (default 60 deg), Linear
      turntable   full 360 loop, Linear
      push_in     distance x0.62 on Ratio timing (size grows evenly), Landing
      pull_out    from close (x0.68) to x1.1, Landing
      crane_up    rises from 0.4 m to 2.4 x height, Hard S
      crane_down  the reverse, Glide
      truck       slides sideways along the machine, Hard S
      fly_by      passes down the side, Linear, camera locked on the machine
      dolly_zoom  machine holds size while the lens goes 24 -> 70 mm
      reveal_low  rises from ground level to a hero 3/4, Landing
    shake > 0 adds handheld noise (degrees)."""
    from . import preview as PV
    if isinstance(M, (list, tuple)):
        M = _machine_like(M)
    span = 60.0 if span is None else span
    t = (0, 0, M.height * 0.45)
    h = height if height is not None else max(M.height * 0.62, 1.1)
    if kind == 'turntable':
        r = PV.orbit_rig(M, prefix=prefix, col=col, az=az, lens=lens, fill=fill, az_span=(0, 90), height=h)
        turntable(r.orbit, f0, f1, 1.0, 'Z', 'linear', True, start_deg=az)
    elif kind == 'orbit':
        r = PV.orbit_rig(M, prefix=prefix, col=col, az=az, lens=lens, fill=fill, az_span=(az, az + span), height=h)
        core.key_preset(r.orbit, 'rotation_euler', 2, preset or 'linear', az, az + span, f0, f1, strength)
    elif kind in ('push_in', 'pull_out'):
        r = PV.orbit_rig(M, prefix=prefix, col=col, az=az, lens=lens, fill=fill * (0.75 if kind == 'push_in' else 1.0), az_span=(az, az + 8), height=h)
        d0 = r.dist
        d1 = d0 * 0.62                      # ends about 0.95 of the frame: tight, nothing cut off
        if kind == 'pull_out':
            d0, d1 = d0 * 0.68, d0 * 1.1
        prog = core.ensure_control(prefix + 'CTRL_Progress', {'p': 0.0}, collection=core.coll(col))
        core.key_preset(prog, '["p"]', 0, preset or 'landing', 0.0, 1.0, f0, f1, strength, deg=False)
        core.driver(r.cam, 'location', 0, f'{d0:.5f} * pow({d1:.5f} / {d0:.5f}, p)', [('p', prog, '["p"]')])
        core.key_preset(r.orbit, 'rotation_euler', 2, 'linear', az, az + 8, f0, f1)
    elif kind in ('crane_up', 'crane_down'):
        r = PV.orbit_rig(M, prefix=prefix, col=col, az=az, lens=lens, fill=fill * 0.9, az_span=(az, az + 15), height=h)
        lo, hi = 0.4, max(M.height * 2.4, 3.0)
        a, b = (lo, hi) if kind == 'crane_up' else (hi, lo)
        core.key_preset(r.cam, 'location', 2, preset or ('hard_s' if kind == 'crane_up' else 'glide'), a, b, f0, f1, strength, deg=False)
        core.key_preset(r.orbit, 'rotation_euler', 2, 'linear', az, az + 15, f0, f1)
    elif kind == 'truck':
        r = PV.orbit_rig(M, prefix=prefix, col=col, az=90.0, lens=lens, fill=fill * 0.85, az_span=(80, 100), height=h)
        core.key_preset(r.cam, 'location', 1, preset or 'hard_s', -M.length * 0.45, M.length * 0.45, f0, f1, strength, deg=False)
        core.key_preset(r.target, 'location', 0, preset or 'hard_s', -M.length * 0.3, M.length * 0.3, f0, f1, strength, deg=False)
    elif kind == 'fly_by':
        r = PV.orbit_rig(M, prefix=prefix, col=col, az=90.0, lens=24.0, fill=fill, az_span=(60, 120), height=h * 0.9)
        d = max(M.width * 1.6 + 1.0, r.dist * 0.6)
        r.cam.location = (d, 0, h * 0.9)
        core.key_preset(r.cam, 'location', 1, preset or 'linear', M.length * 1.2, -M.length * 1.2, f0, f1, strength, deg=False)
    elif kind == 'dolly_zoom':
        r = PV.orbit_rig(M, prefix=prefix, col=col, az=az, lens=24.0, fill=fill, az_span=(az, az), height=h)
        k = r.dist / 24.0
        core.anim(r.cam.data, 'lens', 0, core.spec(preset or 'hard_s', 24.0, 70.0, f0, f1, strength), deg=False)
        core.driver(r.cam, 'location', 0, f'lens * {k:.6f}', [('lens', r.cam.data, 'lens')])
    elif kind == 'reveal_low':
        r = PV.orbit_rig(M, prefix=prefix, col=col, az=az, lens=lens, fill=fill, az_span=(az, az + 25), height=h)
        core.key_preset(r.cam, 'location', 2, preset or 'landing', 0.15, h, f0, f1, strength, deg=False)
        core.key_preset(r.orbit, 'rotation_euler', 2, preset or 'landing', az - 25, az, f0, f1, strength)
    else:
        raise KeyError(kind)
    if shake:
        _handheld(r.cam, shake)
    return r


def _handheld(cam, level=1.0):
    """Layered noise on the camera's own rotation (the Track To constraint still aims it)."""
    layers = {0: [(72, 0.9), (23, 0.32)], 1: [(95, 1.2), (29, 0.4)], 2: [(83, 0.5), (31, 0.16)]}
    for idx, ls in layers.items():
        nz = [dict(scale=sc, strength=st * level, phase=1.3 + idx * 3.07 + k * 1.91, offset=idx * 5.0 + k * 2.0, blend='ADD',
                   depth=1) for k, (sc, st) in enumerate(ls)]
        core.anim(cam, 'rotation_euler', idx, [core.K(1, math.degrees(cam.rotation_euler[idx]))], deg=True, noise=nz)


def rig_from_camera(cam, M):
    """Rebuild the rig handle (cam / orbit / base / target) of a camera made by camera_move or preview_orbit."""
    from .preview import Rig
    r = Rig()
    r.M, r.cam = M, cam
    r.orbit = cam.parent
    r.base = r.orbit.parent if r.orbit is not None else None
    tt = next((c for c in cam.constraints if c.type == 'TRACK_TO'), None)
    r.target = tt.target if tt else None
    if r.orbit is None or r.base is None or r.target is None:
        raise ValueError('not a Kinetic camera rig (CAM > RIG_Orbit > RIG_Base, Track To a target)')
    r.dist, r.height = cam.location.x, cam.location.z
    return r


def auto_frame(rig, objs=None, f0=1, f1=90, step=5, fill=0.8, follow_height=True):
    """Keep a machine framed while it moves (a boom going up, a lift arm, a swing): samples the machine's world box
    every `step` frames and keys the rig's target (box centre) and the camera distance and height, so the camera eases
    back and up exactly as much as the motion needs - and comes back in when the machine folds up again.
    For orbit / preview / crane / reveal rigs (a push-in, pull-out or dolly zoom already drives the distance)."""
    from . import preview as PV
    sc = bpy.context.scene
    M = rig.M
    objs = [o for o in (objs or M.objects)]
    fc = rig.cam.animation_data.drivers.find('location', index=0) if rig.cam.animation_data else None
    if fc is not None:
        raise ValueError('the camera distance is driven by the move (push in / pull out / dolly zoom)')
    z_keyed = any(c.data_path == 'location' and c.array_index == 2 for c in core.fcurves_of(rig.cam))
    lift = follow_height and not z_keyed       # a crane / reveal keeps its own height curve
    keep = sc.frame_current
    frames = list(range(int(f0), int(f1) + 1, max(1, int(step))))
    if frames[-1] != int(f1):
        frames.append(int(f1))
    lens = rig.cam.data.lens
    sc.frame_set(int(f0))
    t0 = Vector(rig.target.location)
    h0 = rig.cam.location.z
    rows = []
    for f in frames:
        sc.frame_set(f)
        mn, mx = PV.world_bbox(objs)
        if mn is None:
            continue
        inv = rig.base.matrix_world.inverted()          # the rig's own frame (machine frame when it was built)
        lc = [inv @ Vector((x, y, z)) for x in (mn.x, mx.x) for y in (mn.y, mx.y) for z in (mn.z, mx.z)]
        lo = Vector((min(c.x for c in lc), min(c.y for c in lc), min(c.z for c in lc)))
        hi = Vector((max(c.x for c in lc), max(c.y for c in lc), max(c.z for c in lc)))
        tgt = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z + (hi.z - lo.z) * 0.45))
        h = h0 + (tgt.z - t0.z) if lift else rig.cam.location.z
        az = math.degrees(rig.orbit.rotation_euler.z)
        d = PV.fit_corners(lc, lens, az, h, tgt, fill)
        rows.append([f, tgt, h, d])
    sc.frame_set(keep)
    if not rows:
        return None
    # light smoothing; the distance never drops below what the frame needs
    sm = []
    for i, (f, t, h, d) in enumerate(rows):
        a, b = rows[max(i - 1, 0)], rows[min(i + 1, len(rows) - 1)]
        t2 = (a[1] + t * 2 + b[1]) / 4
        sm.append((f, t2, h + (t2.z - t.z) if lift else h, max(d, (a[3] + d * 2 + b[3]) / 4)))
    for i in range(3):
        core.anim(rig.target, 'location', i, [core.K(f, t[i]) for f, t, h, d in sm], deg=False)
    core.anim(rig.cam, 'location', 0, [core.K(f, d) for f, t, h, d in sm], deg=False)
    if lift:
        core.anim(rig.cam, 'location', 2, [core.K(f, h) for f, t, h, d in sm], deg=False)
    return dict(frames=[r[0] for r in sm], dist=[round(r[3], 3) for r in sm])


# ---------------------------------------------------------------------------- lights
def new_light(name, kind='POINT', loc=(0, 0, 2), energy=100.0, color=(1, 1, 1), size=0.1, collection=None):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy
    ld.color = color
    if hasattr(ld, 'shadow_soft_size'):
        ld.shadow_soft_size = size
    o = bpy.data.objects.new(name, ld)
    (collection or bpy.context.scene.collection).objects.link(o)
    o.location = loc
    o['base_W'] = energy
    return o


def light_flicker(light, amount=0.6, speed=3.0, f0=None, f1=None):
    """Random flicker on the light's energy (noise modifier, multiplies around the current value)."""
    ld = light.data
    e = ld.energy
    fc = core.anim(ld, 'energy', 0, [core.K(1, e)], deg=False)
    m = fc.modifiers.new('NOISE')
    m.blend_type = 'ADD'
    m.scale, m.strength, m.depth = speed, e * amount * 2, 2
    if f0 is not None and f1 is not None:
        m.use_restricted_range = True
        m.frame_start, m.frame_end = f0, f1
    return fc


def light_pulse(light, period=24, low=0.15, f0=1):
    ld = light.data
    e = ld.energy
    keys = [core.K(f0, e * low, vel=0), core.K(f0 + period / 2, e, vel=0), core.K(f0 + period, e * low, vel=0)]
    return core.anim(ld, 'energy', 0, keys, deg=False, cycles='REPEAT')


def light_strobe(light, pattern='double', rate=1.2, f0=1, fps=24):
    """Constant-interpolated energy keys: 'double' (two flashes per cycle), 'single', 'rotating' (use beacon_rotate)."""
    ld = light.data
    e = ld.energy
    per = fps / rate
    # same timing as the fx 'strobe' lens pattern (flash at phase 0-0.07, second flash 0.15-0.22), so a lens
    # wrapped with kinetic.fx strobe (Phase = -Rate / fps) and this light flash on the same frames
    if pattern == 'single':
        keys = [core.K(f0, e, interp='CONSTANT'), core.K(f0 + 0.07 * per, 0, interp='CONSTANT'),
                core.K(f0 + per, e, interp='CONSTANT')]
    else:
        keys = [core.K(f0, e, interp='CONSTANT'), core.K(f0 + 0.07 * per, 0, interp='CONSTANT'),
                core.K(f0 + 0.15 * per, e, interp='CONSTANT'), core.K(f0 + 0.22 * per, 0, interp='CONSTANT'),
                core.K(f0 + per, e, interp='CONSTANT')]
    return core.anim(ld, 'energy', 0, keys, deg=False, cycles='REPEAT')


def beacon_rotate(light, rpm=90.0, f0=1, f1=90, fps=24):
    """Rotating beacon: spin a spot light around Z at rpm (linear, seamless)."""
    turns = rpm / 60.0 * (f1 - f0 + 1) / fps
    return turntable(light, f0, f1, turns=turns, axis='Z', preset='linear', loop=True)


def _beacon_material(name, color, glow, strength, beams, rpm, f0, fps, angle0=0.0, colors=None):
    """Lens material whose emission sweeps round in step with the spinning spots (Generated coordinates, so it
    works on any lens mesh centred on its own bounding box). colors = one colour per beam (police / two-tone)."""
    from .nodes import NB, time_value
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    nb = NB(nt)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    out.location = (800, 0)
    t = time_value(nb)
    tc = nb.node('ShaderNodeTexCoord')
    gx, gy, _ = nb.sep(tc.outputs['Generated'])
    ang = nb.add(nb.div(nb.math('ARCTAN2', nb.sub(gy, 0.5), nb.sub(gx, 0.5)), 2 * math.pi), angle0 / (2 * math.pi))
    turns = nb.mul(nb.sub(t, f0 / float(fps)), rpm / 60.0)
    rel = nb.sub(ang, turns)
    c = nb.math('COSINE', nb.mul(rel, 2 * math.pi * beams))
    beam = nb.pw(nb.mx(c, 0.0), 6.0)
    col = color
    if colors and len(colors) > 1:
        # which beam's sector this point of the lens is in: beam k sits at rel = k / beams
        sector = nb.floor(nb.mul(nb.fract(nb.add(rel, 0.5 / beams)), float(beams)))
        col = colors[0]
        for k in range(1, int(beams)):
            col = nb.mixc(col, colors[k % len(colors)], nb.math('COMPARE', sector, float(k), 0.1))
    em = nb.emission(col, nb.add(glow, nb.mul(beam, strength)))
    base_c = colors[0] if colors else color
    base = nb.principled(base=tuple(v * 0.5 for v in base_c), rough=0.12, spec=0.6)
    nt.links.new(nb.adds(base, em), out.inputs['Surface'])
    m['kin_beacon'] = True
    return m


def _flat_material(name, color, rough=0.5, metal=0.0):
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    p = nt.nodes.new('ShaderNodeBsdfPrincipled')
    p.inputs['Base Color'].default_value = (*color, 1.0)
    p.inputs['Roughness'].default_value = rough
    p.inputs['Metallic'].default_value = metal
    nt.links.new(p.outputs[0], out.inputs['Surface'])
    m.diffuse_color = (*color, 1.0)
    return m


def _beacon_dome(loc, size, mast=0.0, collection=None):
    """A simple beacon: mast (optional), black base and an amber lens; returns (lens, parts)."""
    import bmesh
    col = collection or bpy.context.scene.collection
    r, h = size / 2.0, size * 0.95
    parts = []

    def cyl(name, r1, r2, depth, z, mat):
        me = bpy.data.meshes.new(name)
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=r1, radius2=r2, depth=depth)
        bmesh.ops.translate(bm, vec=(0, 0, z + depth / 2), verts=bm.verts)
        bm.to_mesh(me)
        bm.free()
        for p in me.polygons:
            p.use_smooth = True
        o = bpy.data.objects.new(name, me)
        col.objects.link(o)
        o.location = loc
        o.data.materials.append(mat)
        o.visible_shadow = False          # the spots sit inside: the beacon must not shadow its own beams
        parts.append(o)
        return o

    dark = _flat_material('KIN_BeaconBlack', (0.02, 0.02, 0.02), rough=0.4)
    z = 0.0
    if mast > 0:
        cyl('KIN_BeaconMast', r * 0.18, r * 0.18, mast, z, dark)
        z += mast
    cyl('KIN_BeaconBase', r * 1.12, r * 1.05, h * 0.3, z, dark)
    z += h * 0.3
    lens = cyl('KIN_BeaconLens', r, r * 0.82, h, z, dark)
    return lens, parts, Vector(loc) + Vector((0, 0, z + h * 0.5))


def beacon_rig(loc, lens_obj=None, size=0.12, mast=0.0, color=(1.0, 0.33, 0.02), energy=500.0, beams=2, rpm=60.0,
               cone=30.0, tilt=32.0, glow=3.0, lens_strength=60.0, f0=1, f1=90, fps=24, name='KIN_Beacon', colors=None,
               blend=0.3, spill=1.0):
    """A complete rotating warning beacon. `beams` spot lights back to back on a spinning holder (seamless loop over
    f0..f1), aimed `tilt` degrees below the horizon so they sweep the ground round the machine, plus a lens whose
    glow sweeps round in step. lens_obj = the machine's own beacon lens (its material is swapped for the beacon lens);
    otherwise a beacon (base + amber lens, optional mast) is built standing on `loc`. spill < 1 cuts the light the beams
    throw on surfaces (diffuse / specular factors) while they keep full strength in haze: a bright beam that doesn't
    blow out the machine (0.2-0.3 reads well). Returns dict(holder, spots, lens)."""
    col = bpy.context.scene.collection
    parts = []
    if lens_obj is not None:
        from .preview import world_bbox
        mn, mx = world_bbox([lens_obj])
        centre = (mn + mx) / 2
        lens = lens_obj
        # nothing of the lamp assembly (lens, core, base) may shadow its own beams
        for o in bpy.data.objects:
            if o.type != 'MESH':
                continue
            a, b = world_bbox([o])
            if a is not None and ((a + b) / 2 - centre).length < 0.15 and (b - a).length < 0.5:
                o.visible_shadow = False
    else:
        lens, parts, centre = _beacon_dome(Vector(loc), size, mast, col)
    ang0 = lens.matrix_world.to_euler().z
    mat = _beacon_material(name + '_Lens', color, glow, lens_strength, beams, rpm, f0, fps, ang0, colors)
    if lens.data.materials:
        for i in range(len(lens.data.materials)):
            lens.material_slots[i].link = 'OBJECT'
            lens.material_slots[i].material = mat
    else:
        lens.data.materials.append(mat)
    holder = bpy.data.objects.new(name + '_Spin', None)
    holder.empty_display_type = 'ARROWS'
    holder.empty_display_size = 0.2
    col.objects.link(holder)
    holder.location = centre
    spots = []
    for k in range(max(1, int(beams))):
        ld = bpy.data.lights.new(f'{name}_Spot{k}', 'SPOT')
        ld.energy = energy
        ld.color = colors[k % len(colors)] if colors else color
        ld.spot_size = math.radians(cone)
        ld.spot_blend = blend
        ld.shadow_soft_size = 0.01
        ld.diffuse_factor = spill
        ld.specular_factor = min(1.0, spill * 1.3)
        ld.volume_factor = 1.0
        L = bpy.data.objects.new(f'{name}_Spot{k}', ld)
        col.objects.link(L)
        L.parent = holder
        L.rotation_euler = (0.0, -math.radians(90.0 - tilt), 2 * math.pi * k / max(1, int(beams)))
        L['base_W'] = energy
        spots.append(L)
    beacon_rotate(holder, rpm=rpm, f0=f0, f1=f1, fps=fps)
    return dict(holder=holder, spots=spots, lens=lens, parts=parts)


def haze(objs, density=0.02, anisotropy=0.4, margin=2.0, only=None, name='KIN_Haze'):
    """Thin haze in a box round `objs` so light beams show (EEVEE volumetrics). only = the lights that scatter in it
    (every other light gets volume_factor 0, so the stage lighting does not fog the shot)."""
    import bmesh
    mn, mx = _bbox(objs)
    c = (mn + mx) / 2
    half = (mx - mn) / 2 + Vector((margin, margin, margin * 0.5))
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.location = c
    o.scale = half
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    vol = nt.nodes.new('ShaderNodeVolumePrincipled')
    vol.inputs['Density'].default_value = density
    vol.inputs['Anisotropy'].default_value = anisotropy
    nt.links.new(vol.outputs[0], out.inputs['Volume'])
    o.data.materials.append(m)
    o.visible_shadow = False
    ee = bpy.context.scene.eevee
    for k, v in (('use_volumetric_shadows', True), ('volumetric_tile_size', '4'), ('volumetric_samples', 64)):
        if hasattr(ee, k):
            setattr(ee, k, v)
    if only is not None:
        keep = set(only)
        for L in bpy.data.objects:
            if L.type == 'LIGHT' and hasattr(L.data, 'volume_factor'):
                L.data.volume_factor = 1.0 if L in keep else 0.0
    return o


def light_fade(light, v0=0.0, v1=None, f0=1, f1=30, preset='landing'):
    ld = light.data
    v1 = ld.energy if v1 is None else v1
    return core.key_preset(ld, 'energy', 0, preset, v0, v1, f0, f1, deg=False)


def light_color_cycle(light, period=96, f0=1, sat=1.0):
    """Hue cycle through red -> yellow -> green -> cyan -> blue -> magenta, seamless."""
    import colorsys
    ld = light.data
    n = 6
    for ch in range(3):
        keys = []
        for k in range(n + 1):
            r, g, b = colorsys.hsv_to_rgb((k % n) / n, sat, 1.0)
            keys.append(core.K(f0 + period * k / n, (r, g, b)[ch]))
        core.anim(ld, 'color', ch, keys, deg=False, cycles='REPEAT')


PALETTES = {
    'sunset': [(1.0, 0.32, 0.04), (1.0, 0.1, 0.3), (0.42, 0.08, 0.9)],
    'ocean': [(0.0, 0.8, 0.85), (0.04, 0.3, 1.0), (0.38, 0.12, 1.0)],
    'machine': [(1.0, 0.42, 0.04), (1.0, 0.82, 0.55)],
    'cyber': [(1.0, 0.04, 0.6), (0.0, 0.85, 1.0)],
    'fire': [(1.0, 0.12, 0.02), (1.0, 0.45, 0.04), (1.0, 0.78, 0.25)],
    'police': [(1.0, 0.02, 0.02), (0.05, 0.15, 1.0)],
    'aurora': [(0.08, 1.0, 0.45), (0.0, 0.55, 1.0), (0.55, 0.15, 1.0)],
    'ice': [(0.6, 0.85, 1.0), (0.15, 0.4, 1.0), (0.9, 0.95, 1.0)],
}


def light_palette_cycle(light, colors, period=90, f0=1, phase=0.0, hold=0.0):
    """Seamless loop through a list of colours (or a PALETTES name) every `period` frames. hold = fraction of each
    step spent holding a colour before blending to the next; phase = 0..1 offset (e.g. 0.5 on the second rim light
    gives two-tone looks)."""
    if isinstance(colors, str):
        colors = PALETTES[colors]
    ld = light.data
    n = len(colors)
    step = period / n
    for ch in range(3):
        keys = []
        for k in range(n + 1):
            f = f0 + k * step - phase * period
            keys.append(core.K(f, colors[k % n][ch], vel=0))
            if hold > 0 and k < n:
                keys.append(core.K(f + step * hold, colors[k % n][ch], vel=0))
        core.anim(ld, 'color', ch, keys, deg=False, cycles='REPEAT')
    return light


# ---------------------------------------------------------------------------- strobe beacon, work light
def _constant_keys(id_data, path, pairs):
    core.anim(id_data, path, 0, [core.K(f, v, interp='CONSTANT') for f, v in pairs], deg=False)


def _emissive(name, color, base=None, transmission=0.4):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    p = nt.nodes.new('ShaderNodeBsdfPrincipled')
    p.inputs['Base Color'].default_value = (*(base or color), 1.0)
    p.inputs['Roughness'].default_value = 0.2
    p.inputs['Transmission Weight'].default_value = transmission
    e = nt.nodes.new('ShaderNodeEmission')
    e.inputs['Color'].default_value = (*color, 1.0)
    v = nt.nodes.new('ShaderNodeValue')
    v.name = 'KIN_Strength'
    nt.links.new(v.outputs[0], e.inputs['Strength'])
    add = nt.nodes.new('ShaderNodeAddShader')
    nt.links.new(p.outputs[0], add.inputs[0])
    nt.links.new(e.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out.inputs['Surface'])
    return m


STROBE_PATTERNS = {'quad': [0, 3, 6, 9], 'triple': [0, 3, 6], 'double': [0, 4], 'single': [0]}


def strobe_beacon(loc, color=(1.0, 0.42, 0.04), size=0.085, mast=0.0, energy=260.0, pattern='quad', period=24,
                  lens_strength=45.0, f0=1, f1=120, name='KIN_Strobe'):
    """A compact LED strobe beacon (no spinning beam): a small dome standing on `loc` that fires bursts of flashes -
    'quad' = 4 quick flashes then a pause every `period` frames ('triple', 'double', 'single') - with a point light
    that lights the surroundings in step. Returns dict(light, lens, parts)."""
    lens, parts, centre = _beacon_dome(Vector(loc), size, mast, bpy.context.scene.collection)
    seq = [(f0, 0.0)]
    f = f0
    while f <= f1:
        for k in STROBE_PATTERNS[pattern]:
            seq += [(f + k, 1.0), (f + k + 1, 0.0)]
        f += period
    ld = bpy.data.lights.new(name, 'POINT')
    ld.color = color
    ld.shadow_soft_size = 0.03
    L = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(L)
    L.location = centre + Vector((0, 0, size * 0.4))
    _constant_keys(ld, 'energy', [(fr, energy * v) for fr, v in seq])
    m = _emissive(name + '_Lens', color)
    _constant_keys(m.node_tree, 'nodes["KIN_Strength"].outputs[0].default_value', [(fr, 0.4 + lens_strength * v) for fr, v in seq])
    lens.data.materials.clear()
    lens.data.materials.append(m)
    lens.visible_shadow = False
    return dict(light=L, lens=lens, parts=parts)


def work_light(lens_objs, direction=(1.0, 0.0, 0.0), energy=520.0, cone=75.0, tilt=22.0, color=(0.93, 0.96, 1.0),
               on=14, flicker=True, lens_strength=40.0, name='KIN_WorkLight'):
    """Turn lamp objects (an LED work light's LEDs and lens) into a working light that switches on at frame `on` (an
    LED double-start when flicker): their material becomes an emissive lens keyed in step, and a spot light floods
    along `direction` (made horizontal), tilted `tilt` degrees down. Returns the spot light."""
    from .preview import world_bbox
    mn, mx = world_bbox(lens_objs)
    ctr = (mn + mx) / 2
    d = Vector((direction[0], direction[1], 0.0)).normalized()
    t = math.radians(tilt)
    aim = Vector((d.x * math.cos(t), d.y * math.cos(t), -math.sin(t)))
    ld = bpy.data.lights.new(name, 'SPOT')
    ld.color = color
    ld.spot_size = math.radians(cone)
    ld.spot_blend = 0.65
    ld.shadow_soft_size = 0.04
    L = bpy.data.objects.new(name, ld)
    bpy.context.scene.collection.objects.link(L)
    L.location = ctr + d * 0.04
    L.rotation_euler = aim.to_track_quat('-Z', 'Y').to_euler()
    seq = [(1, 0.0), (on, 1.0), (on + 2, 0.0), (on + 3, 1.0)] if flicker else [(1, 0.0), (on, 1.0)]
    _constant_keys(ld, 'energy', [(f, energy * v) for f, v in seq])
    m = _emissive(name + '_LED', color, base=(0.9, 0.92, 0.95), transmission=0.6)
    _constant_keys(m.node_tree, 'nodes["KIN_Strength"].outputs[0].default_value', [(f, lens_strength * v) for f, v in seq])
    for o in lens_objs:
        if not getattr(o, 'material_slots', None):
            if o.type == 'MESH':
                o.data.materials.append(m)
            continue
        for sl in o.material_slots:
            sl.link = 'OBJECT'
            sl.material = m
        o.visible_shadow = False
    return L
