"""
kinetic.world - the Sanctus procedural sky as an animated world, with a sun lamp that follows the sky's sun.

The sky group turns its Time input (hours) into a sun angle A = 15 * Time + 12 degrees, rotating the sun round the
world X axis: it rises on the -Y horizon at Time ~5.2, passes the zenith at ~11.2 and sets on +Y at ~17.2
(measured with a panoramic render of the sky, _jobs/test_r2a.py). sky_with_sun() keys Time and keys a sun lamp
to match - direction, warmth and strength - so the machine is lit by the sun you see.
"""
import math

import bpy

from . import core, sanctus as S

SUN_A, SUN_B = 15.0, 12.0          # sun angle (deg) = SUN_A * Time + SUN_B


def sun_angle(time_h):
    return SUN_A * time_h + SUN_B


def sun_elevation(time_h):
    phi = sun_angle(time_h) - 90.0           # 0 at the -Y horizon, 180 at the +Y horizon
    return 90.0 - abs(phi - 90.0) if 0.0 <= phi <= 180.0 else -min(abs(phi), abs(phi - 180.0))


def _sun_color(e):
    pts = [(-2.0, (1.0, 0.32, 0.08)), (2.0, (1.0, 0.42, 0.12)), (8.0, (1.0, 0.6, 0.3)), (16.0, (1.0, 0.78, 0.55)),
           (35.0, (1.0, 0.92, 0.82)), (60.0, (1.0, 0.97, 0.94))]
    if e <= pts[0][0]:
        return pts[0][1]
    for (e0, c0), (e1, c1) in zip(pts, pts[1:]):
        if e <= e1:
            k = (e - e0) / (e1 - e0)
            return tuple(a + (b - a) * k for a, b in zip(c0, c1))
    return pts[-1][1]


def _sun_strength(e, peak):
    if e <= -1.5:
        return 0.0
    k = min(1.0, (e + 1.5) / 15.0)          # full strength from ~13 deg up: a low sun is warm, not weak
    return peak * (k * k * (3 - 2 * k))


def sky_world(params=None, name='KIN_Sky'):
    """World made of the Sanctus sky group. Returns (world, group node)."""
    g = S.load('sky')
    w = bpy.data.worlds.new(name)
    bpy.context.scene.world = w
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputWorld')
    gn = nt.nodes.new('ShaderNodeGroup')
    gn.node_tree = g
    gn.name = 'Sky'
    nt.links.new(gn.outputs[0], out.inputs['Surface'])
    for k, v in (params or {}).items():
        _, s = S.socket(gn, k)
        s.default_value = v
    return w, gn


LIGHT_DEFAULTS = {'BG Intensity': 0.6, 'Light Intensity': 0.07}


def sky_with_sun(t0, t1, f0=1, f1=90, preset='linear', strength=2, sun_peak=7.0, sun_size_deg=1.5, params=None,
                 rotate_z=0.0, step=2):
    """Animate the sky's Time from t0 to t1 hours over f0..f1 and key a sun lamp to the sky's sun on every
    `step` frames (direction, colour, strength). rotate_z turns the sun's path round the machine (degrees; the sky
    group's own Rotation input is turned to match). Returns (world, sun object).

    Lighting balance: the sky group lights the scene with its 'Light Intensity' and shows itself to the camera with
    'BG Intensity'. The sky colour is very bright, so by default the sky only fills (Light Intensity 0.07) and the sun
    lamp leads; BG Intensity 0.6 keeps the visible sky from burning out. params override these."""
    p = dict(LIGHT_DEFAULTS)
    p.update(params or {})
    w, gn = sky_world(p)
    nt = w.node_tree
    _, tin = S.socket(gn, 'Time')
    fc = core.key_preset(nt, core.socket_path(gn, tin), 0, preset, t0, t1, f0, f1, strength, deg=False)
    if rotate_z:
        try:
            _, rot = S.socket(gn, 'Rotation')
            rot.default_value = (0.0, 0.0, math.radians(rotate_z))
        except KeyError:
            pass
    ld = bpy.data.lights.new('KIN_Sun', 'SUN')
    ld.angle = math.radians(sun_size_deg)
    sun = bpy.data.objects.new('KIN_Sun', ld)
    bpy.context.scene.collection.objects.link(sun)
    rx, en, cr, cg, cb = [], [], [], [], []
    for f in list(range(f0, f1 + 1, step)) + ([f1] if (f1 - f0) % step else []):
        T = fc.evaluate(f)
        A = sun_angle(T)
        e = sun_elevation(T)
        rx.append(core.K(f, math.radians(180.0 - A)))
        en.append(core.K(f, _sun_strength(e, sun_peak)))
        c = _sun_color(e)
        cr.append(core.K(f, c[0]))
        cg.append(core.K(f, c[1]))
        cb.append(core.K(f, c[2]))
    core.anim(sun, 'rotation_euler', 0, rx, deg=False, smoothing='CONT_ACCEL')
    sun.rotation_euler.z = math.radians(rotate_z)
    core.anim(ld, 'energy', 0, en, deg=False)
    for i, ks in enumerate((cr, cg, cb)):
        core.anim(ld, 'color', i, ks, deg=False)
    return w, sun


def sky_day_loop(f0=1, frames=120, k=0.6, sun_peak=7.0, moon=0.6, params=None, step=2):
    """The Sanctus sky through a whole day that loops: Time runs 0 -> 24 over `frames` (frame f0 + frames = f0), the
    night passing (1 + k) / (1 - k) times faster than noon (Time = 24u + 24k/2pi sin 2pi u), with a sun lamp keyed to
    the sky's sun and a faint cool moon lamp at night so the machine never goes fully black."""
    p = dict(LIGHT_DEFAULTS)
    p.update(params or {})
    w, gn = sky_world(p)
    nt = w.node_tree
    _, tin = S.socket(gn, 'Time')

    def T(f):
        u = (f - f0) / float(frames)
        return 24.0 * u + 24.0 * k / (2.0 * math.pi) * math.sin(2.0 * math.pi * u)
    core.anim(nt, core.socket_path(gn, tin), 0, [core.K(f, T(f), interp='LINEAR') for f in range(f0, f0 + frames + 1)],
              deg=False)
    ld = bpy.data.lights.new('KIN_Sun', 'SUN')
    ld.angle = math.radians(1.5)
    sun = bpy.data.objects.new('KIN_Sun', ld)
    bpy.context.scene.collection.objects.link(sun)
    md = bpy.data.lights.new('KIN_Moon', 'SUN')
    md.angle = math.radians(3.0)
    md.color = (0.62, 0.72, 1.0)
    mo = bpy.data.objects.new('KIN_Moon', md)
    bpy.context.scene.collection.objects.link(mo)
    mo.rotation_euler = (math.radians(48.0), 0.0, math.radians(-35.0))
    rx, en, cr, cg, cb, me = [], [], [], [], [], []
    for f in range(f0, f0 + frames + 1, step):
        t = T(f)
        A = sun_angle(t)
        e = sun_elevation(t)
        rx.append(core.K(f, math.radians(180.0 - A)))
        s_ = _sun_strength(e, sun_peak)
        en.append(core.K(f, s_))
        col = _sun_color(e)
        cr.append(core.K(f, col[0]))
        cg.append(core.K(f, col[1]))
        cb.append(core.K(f, col[2]))
        me.append(core.K(f, moon * max(0.0, 1.0 - s_ / (0.25 * sun_peak))))
    core.anim(sun, 'rotation_euler', 0, rx, deg=False, smoothing='CONT_ACCEL')
    core.anim(ld, 'energy', 0, en, deg=False)
    for i, ks in enumerate((cr, cg, cb)):
        core.anim(ld, 'color', i, ks, deg=False)
    core.anim(md, 'energy', 0, me, deg=False)
    return w, sun


def detailed_clouds(world=None, detail=12.0, rough=0.64, lac=2.3, distortion=0.12, drift=0.0, f0=1, f1=90):
    """Copy the Sanctus sky group in the scene world and give its cloud noise more octaves (finer, wispier detail).
    drift > 0 keys the cloud seed (4D W) so the clouds slowly change over the shot."""
    w = world or bpy.context.scene.world
    gn = next(n for n in w.node_tree.nodes if n.bl_idname == 'ShaderNodeGroup')
    g = gn.node_tree.copy()
    g.name = gn.node_tree.name + '.KIN_Clouds'
    gn.node_tree = g
    n = g.nodes.get('Noise Texture.002')
    if n is None:
        cands = [x for x in g.nodes if x.bl_idname == 'ShaderNodeTexNoise' and x.noise_dimensions == '4D']
        n = cands[0]
    n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = rough
    if 'Lacunarity' in n.inputs:
        n.inputs['Lacunarity'].default_value = lac
    n.inputs['Distortion'].default_value = distortion
    if drift:
        _, s = S.socket(gn, 'Clouds Seed')
        s0 = s.default_value
        core.anim(w.node_tree, core.socket_path(gn, s), 0, [core.K(f0, s0), core.K(f1, s0 + drift)], interp='LINEAR', deg=False)
    return g
