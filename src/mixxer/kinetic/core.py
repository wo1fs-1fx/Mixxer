"""
kinetic.core - keys with exact handles, named timing presets, drivers and control empties (Blender 5.2).

Timing presets are the ones agreed in Machine Shot Lab (presets.py, round 3), so curves made here
match the approved camera shots:

  linear        constant speed (loops, turntables)
  hard_s 1-3    long slow ends, fast middle
  expo_s        Blender Expo In-Out
  inverse_s 1-3 fast ends, slow middle (lingers on the middle value)
  landing 1-3   fast start, long settle (ends at 20 / 8 / 3 % speed)
  glide 1-3     already moving on frame 1, slows all the way
  launch 1-3    slow start, leaves at speed
  overshoot 1-3 runs 4 / 10 / 15 % past the end value, eases back
  bounce 1-3    spring settle with 1 / 2 / 3 rebounds
  hold          stops on the middle beat, then carries on
  step          constant jumps (stop-motion)
"""
import bpy
import math
import bpy_extras.anim_utils as au

ROT_PATHS = ('rotation_euler',)


class K:
    """K(frame, value, vel/vin/vout = slope in value units per frame, inn/out = handle length as a fraction of the
    neighbouring segment, interp/easing/ht = Blender interpolation, easing and handle type)."""

    def __init__(self, f, v, vel=None, vin=None, vout=None, inn=None, out=None, interp=None, easing=None, ht=None):
        self.f, self.v = float(f), float(v)
        self.vin = vin if vin is not None else vel
        self.vout = vout if vout is not None else vel
        self.inn, self.out = inn, out
        self.interp, self.easing, self.ht = interp, easing, ht

    def __repr__(self):
        return f'K({self.f:g}, {self.v:g})'


# --------------------------------------------------------------------------- presets
LANDING = {1: (0.15, 0.60, 0.20), 2: (0.15, 0.85, 0.08), 3: (0.15, 0.95, 0.03)}
GLIDE = {1: (1.3, 0.30, 0.45, 0.35), 2: (1.6, 0.30, 0.55, 0.18), 3: (1.9, 0.30, 0.65, 0.08)}
LAUNCH = {1: (0.50, 0.30, 1.4), 2: (0.65, 0.30, 1.8), 3: (0.75, 0.25, 2.4)}
HARD_S = {1: 0.70, 2: 0.85, 3: 0.90}
INVERSE_S = {1: (2.0, 0.22, 0.22, 0.46), 2: (2.6, 0.15, 0.34, 0.34), 3: (4.4, 0.08, 0.19, 0.61)}
OVERSHOOT = {1: 0.04, 2: 0.10, 3: 0.15}
BOUNCE = {1: (0.11, [-0.045]), 2: (0.12, [-0.05, 0.021]), 3: (0.13, [-0.055, 0.023, -0.01])}

PRESETS = [
    # key, label, has strength, description
    ('linear', 'Linear', False, 'Constant speed. Loops, turntables, anything cut mid-move.'),
    ('hard_s', 'Hard S', True, 'Long slow ends, fast middle.'),
    ('expo_s', 'Expo S', False, "Blender's Expo In-Out: ends almost still, then a whip."),
    ('inverse_s', 'Inverse S', True, 'Fast at both ends, slow through the middle.'),
    ('landing', 'Landing', True, 'Gets going fast, then a long soft settle.'),
    ('glide', 'Glide', True, 'Already moving on frame 1, slows all the way.'),
    ('launch', 'Launch', True, 'Slow start that builds and leaves at speed.'),
    ('overshoot', 'Overshoot', True, 'Runs past the end value, then eases back onto it.'),
    ('bounce', 'Bounce', True, 'Overshoots and springs back and forth before it settles.'),
    ('hold', 'Hold', False, 'Stops on the middle beat, then carries on.'),
    ('step', 'Step', False, 'Jumps between four values (stop-motion).'),
]
PRESET_ITEMS = [(k, n, d) for k, n, _, d in PRESETS]


def _two(f0, f1, v0, v1, out, inn, s0=0.0, s1=0.0):
    avg = (v1 - v0) / float(f1 - f0)
    return [K(f0, v0, vout=s0 * avg, out=out), K(f1, v1, vin=s1 * avg, inn=inn)]


def spec(name, v0, v1, f0=1, f1=90, strength=2):
    """Keys for timing preset `name` moving v0 -> v1 over frames f0..f1."""
    s = max(1, min(3, int(strength or 2)))
    span, d = v1 - v0, float(f1 - f0)
    if d <= 0:
        return [K(f0, v1)]
    if name == 'linear':
        return [K(f0, v0, interp='LINEAR'), K(f1, v1, interp='LINEAR')]
    if name == 'hard_s':
        a = HARD_S[s]
        return _two(f0, f1, v0, v1, a, a)
    if name == 'expo_s':
        return [K(f0, v0, interp='EXPO', easing='EASE_IN_OUT'), K(f1, v1)]
    if name == 'inverse_s':
        avg = span / d
        e, m, ho, hm = INVERSE_S[s]
        return [K(f0, v0, vout=e * avg, out=ho), K(f0 + d / 2, v0 + span / 2, vel=m * avg, inn=hm, out=hm),
                K(f1, v1, vin=e * avg, inn=ho)]
    if name == 'landing':
        o, i, e = LANDING[s]
        return _two(f0, f1, v0, v1, o, i, 0.0, e)
    if name == 'glide':
        g, o, i, e = GLIDE[s]
        return _two(f0, f1, v0, v1, o, i, g, e)
    if name == 'launch':
        o, i, e = LAUNCH[s]
        return _two(f0, f1, v0, v1, o, i, 0.0, e)
    if name == 'overshoot':
        a = OVERSHOOT[s]
        return [K(f0, v0, out=0.3), K(f0 + 0.6 * d, v1 + a * span, vel=0, inn=0.4, out=0.45), K(f1, v1, inn=0.6)]
    if name == 'bounce':
        a0, reb = BOUNCE[s]
        fp = f0 + 0.42 * d
        h = 0.115 * d
        ks = [K(f0, v0, out=0.3), K(fp, v1 + a0 * span, vel=0, inn=0.38, out=0.5)]
        f = fp
        for r in reb:
            f += h
            ks.append(K(f, v1 + r * span, vel=0, inn=0.5, out=0.5))
        ks.append(K(min(f + h, f1), v1, vel=0, inn=0.55))
        if ks[-1].f < f1:
            ks.append(K(f1, v1))
        return ks
    if name == 'hold':
        fm = (f0 + f1) / 2.0
        return [K(f0, v0, out=0.5), K(fm, (v0 + v1) / 2.0, vel=0, inn=0.5, out=0.5), K(f1, v1, inn=0.5)]
    if name == 'step':
        n = 4
        return [K(f0 + d * k / (n - 1), v0 + span * k / (n - 1), interp='CONSTANT') for k in range(n)]
    raise KeyError(f'unknown timing preset {name!r}')


# --------------------------------------------------------------------------- F-curves (layered actions)
def _id_type(id_data):
    t = getattr(id_data, 'id_type', None)
    if t:
        return t
    return 'OBJECT'


def new_fcurve(id_data, path, index=0, replace=True):
    ad = id_data.animation_data or id_data.animation_data_create()
    if ad.action is None:
        ad.action = bpy.data.actions.new(f'KIN_{id_data.name}')
    act = ad.action
    if ad.action_slot is None:
        slots = [s for s in act.slots if s.target_id_type == _id_type(id_data)]
        ad.action_slot = slots[0] if slots else act.slots.new(id_type=_id_type(id_data), name=id_data.name)
    cb = au.action_ensure_channelbag_for_slot(act, ad.action_slot)
    fc = cb.fcurves.find(path, index=index)
    if fc is not None:
        if not replace:
            return fc
        cb.fcurves.remove(fc)
    return cb.fcurves.new(path, index=index)


def fcurves_of(id_data):
    ad = getattr(id_data, 'animation_data', None)
    if not ad or not ad.action or ad.action_slot is None:
        return []
    cb = au.action_get_channelbag_for_slot(ad.action, ad.action_slot)
    return list(cb.fcurves) if cb else []


def remove_fcurve(id_data, path, index=0):
    ad = getattr(id_data, 'animation_data', None)
    if not ad or not ad.action or ad.action_slot is None:
        return False
    cb = au.action_get_channelbag_for_slot(ad.action, ad.action_slot)
    fc = cb.fcurves.find(path, index=index) if cb else None
    if fc is not None:
        cb.fcurves.remove(fc)
        return True
    return False


def anim(id_data, path, index, keys, interp='BEZIER', smoothing='NONE', extrap='CONSTANT', deg=None,
         cycles=None, noise=None):
    """F-curve from K keys with exact handles. deg=True converts values from degrees (default for rotation_euler).
    cycles='REPEAT' / 'REPEAT_OFFSET' adds a Cycles modifier; noise=dict(scale, strength, phase, offset, depth)."""
    if deg is None:
        deg = path in ROT_PATHS
    s = math.radians(1) if deg else 1.0
    ks = sorted([k if isinstance(k, K) else K(*k) for k in keys], key=lambda k: k.f)
    fc = new_fcurve(id_data, path, index)
    fc.auto_smoothing = smoothing
    pts = fc.keyframe_points
    pts.add(len(ks))
    n = len(ks)
    for i, k in enumerate(ks):
        p = pts[i]
        p.co = (k.f, k.v * s)
        p.interpolation = k.interp or interp
        if k.easing:
            p.easing = k.easing
        p.handle_left_type = p.handle_right_type = (k.ht or 'FREE')
    for i, k in enumerate(ks):
        if k.ht:
            continue
        p = pts[i]
        dtp = ks[i].f - ks[i - 1].f if i > 0 else (ks[1].f - ks[0].f if n > 1 else 10.0)
        dtn = ks[i + 1].f - ks[i].f if i < n - 1 else dtp
        auto = 0.0 if i in (0, n - 1) else (ks[i + 1].v - ks[i - 1].v) / (ks[i + 1].f - ks[i - 1].f)
        vin = k.vin if k.vin is not None else auto
        vout = k.vout if k.vout is not None else auto
        a_in = k.inn if k.inn is not None else 1 / 3
        a_out = k.out if k.out is not None else 1 / 3
        p.handle_left = (k.f - a_in * dtp, (k.v - vin * a_in * dtp) * s)
        p.handle_right = (k.f + a_out * dtn, (k.v + vout * a_out * dtn) * s)
        if abs(vin - vout) < 1e-9:
            p.handle_left_type = p.handle_right_type = 'ALIGNED'
    fc.extrapolation = extrap
    fc.update()
    if cycles:
        m = fc.modifiers.new('CYCLES')
        m.mode_before = cycles
        m.mode_after = cycles
    for nz in ([noise] if isinstance(noise, dict) else (noise or [])):
        m = fc.modifiers.new('NOISE')
        m.blend_type = nz.get('blend', 'REPLACE')
        m.scale = nz.get('scale', 20.0)
        m.strength = nz.get('strength', 0.1) * s
        m.phase = nz.get('phase', 1.0)
        m.offset = nz.get('offset', 0.0)
        m.depth = nz.get('depth', 0)
    return fc


def key_preset(id_data, path, index, preset, v0, v1, f0=1, f1=90, strength=2, deg=None, cycles=None):
    """One call: keys for `preset` from v0 to v1 over f0..f1 on id_data.path[index]."""
    return anim(id_data, path, index, spec(preset, v0, v1, f0, f1, strength), deg=deg, cycles=cycles)


# --------------------------------------------------------------------------- drivers
def driver(id_data, path, index, expr, variables=()):
    """Scripted driver. variables: iterable of (name, target_id, data_path) single-property variables.
    Keep expressions simple (frame, + - * /, sin, cos, min, max ...) so they run without Python auto-run."""
    fc = id_data.driver_add(path) if index is None or index < 0 else id_data.driver_add(path, index)
    d = fc.driver
    d.type = 'SCRIPTED'
    for v in list(d.variables):
        d.variables.remove(v)
    for name, tid, dpath in variables:
        v = d.variables.new()
        v.name = name
        v.type = 'SINGLE_PROP'
        v.targets[0].id_type = _id_type(tid)
        v.targets[0].id = tid
        v.targets[0].data_path = dpath
    d.expression = expr
    for m in list(fc.modifiers):
        fc.modifiers.remove(m)
    return fc


def socket_path(node, socket, out=False):
    """Data path of a node socket value inside its tree, e.g. nodes["Group"].inputs[3].default_value."""
    coll = node.outputs if out else node.inputs
    idx = list(coll).index(socket)
    return f'nodes["{node.name}"].{"outputs" if out else "inputs"}[{idx}].default_value'


def ensure_control(name='KIN_Control', props=None, collection=None, size=0.35):
    """Control empty holding animatable custom properties (one curve drives many channels)."""
    o = bpy.data.objects.get(name)
    if o is None:
        o = bpy.data.objects.new(name, None)
        o.empty_display_type = 'SPHERE'
        o.empty_display_size = size
        (collection or bpy.context.scene.collection).objects.link(o)
        o.hide_render = True
    for k, v in (props or {}).items():
        if k not in o.keys():
            o[k] = v
            try:
                ui = o.id_properties_ui(k)
                if isinstance(v, float):
                    ui.update(min=-1e6, max=1e6, soft_min=0.0, soft_max=1.0)
            except Exception:
                pass
    return o


def coll(name, parent=None):
    c = bpy.data.collections.get(name)
    if c is None or c.library is not None:
        c = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(c)
    return c


def in_song(sc=None):
    """Mixxer: the scene holds a song (its frame range, fps and render settings are the song's own)."""
    sc = sc or bpy.context.scene
    return bool(sc is not None and sc.get('mixxer_song'))


def set_frames(sc, f0=None, f1=None):
    """The scene's frame range for an effect - except in a Mixxer song, whose range is the song's."""
    if in_song(sc):
        return sc.frame_start, sc.frame_end
    if f0 is not None:
        sc.frame_start = int(f0)
    if f1 is not None:
        sc.frame_end = int(f1)
    return sc.frame_start, sc.frame_end


def frame_range(f0=None, f1=None, fps=None):
    sc = bpy.context.scene
    if in_song(sc):
        return sc.frame_start, sc.frame_end
    if f0 is not None:
        sc.frame_start = int(f0)
    if f1 is not None:
        sc.frame_end = int(f1)
    if fps is not None:
        sc.render.fps, sc.render.fps_base = int(fps), 1.0
    return sc.frame_start, sc.frame_end
