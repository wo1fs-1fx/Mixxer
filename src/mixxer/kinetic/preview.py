"""
kinetic.preview - preview stage, machine loading, preview cameras and render helpers.

The stage copies the Machine Shot Lab review look (dark gradient world, graded grid floor, key / fill / two rims /
top softboxes), so Sanctus Lab previews sit next to the shot-lab clips. Machines are APPENDED from their own .blend
(the source file is never written), so their materials can be wrapped with effects.
"""
import bpy
import os
import glob
import math
import time
from mathutils import Vector

from . import core

MACHINES = {
    'E400AJPN': dict(label='JLG E400AJPN', blend='~/Desktop/JLG E400AJPN/JLG_E400AJPN.blend', collection='E400',
                     forward=(1, 0, 0), paint=('E400_Paint', 'E400_Beige', 'E400_BlackPaint', 'E400_BlackBoom', 'E400_BlackChassis'),
                     hero=('E400_Paint', 'E400_Beige'), lights=('E400_BeaconLens', 'E400_AmberLens'),
                     beacon='Beacon_Lens', lamp_view=dict(az=-120.0, el=16.0, width=1.3)),
    'SCL1000': dict(label='Kubota SCL1000', blend='~/Desktop/SCL1000/Kubota_SCL1000.blend', collection='SCL1000',
                    forward=(1, 0, 0), paint=('SCL_Paint', 'SCL_FramePaint', 'SCL_BlackPaint', 'SCL_BucketBlack', 'SCL_FrameDark', 'SCL_RedPaint'),
                    hero=('SCL_Paint', 'SCL_FramePaint'), lights=('SCL_LED', 'SCL_LEDLens'),
                    beacon_mount=(-0.94, 0.0, 0.14), lamp_view=dict(az=28.0, el=20.0, width=1.0)),
    'KX033': dict(label='Kubota KX033-4', blend='~/Desktop/KX033-4/blender_build/KX033-4.blend', collection='KX033-4',
                  forward=(0, -1, 0), paint=(), hero=(), lights=()),
    'JLG450AJ': dict(label='JLG 450AJ', blend='~/Desktop/JLG 450AJ/JLG_450AJ.blend', collection='JLG450AJ',
                     forward=(1, 0, 0), paint=(), hero=(), lights=()),
}

RENDERABLE = {'MESH', 'CURVE', 'SURFACE', 'FONT', 'META'}


# --------------------------------------------------------------------------- scene
def reset(name='Preview'):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.name = name
    sc.unit_settings.system = 'METRIC'
    return sc


def world_bbox(objs):
    mn = Vector((1e9, 1e9, 1e9)); mx = Vector((-1e9, -1e9, -1e9)); n = 0
    for o in objs:
        if o.type not in RENDERABLE or o.hide_render or not getattr(o, 'visible_camera', True):
            continue
        if any(c.hide_render for c in o.users_collection):
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            for i in range(3):
                mn[i] = min(mn[i], w[i]); mx[i] = max(mx[i], w[i])
            n += 1
    return (mn, mx) if n else (None, None)


class Machine:
    """A machine collection in the scene with its frame: x forward, y left, z up, origin on the floor under the
    bounding-box centre (the Machine Shot Lab convention)."""

    def __init__(self, collection=None, forward=(1, 0, 0), label=None, key=None, spec=None, objects=None):
        self.coll = bpy.data.collections[collection] if isinstance(collection, str) else collection
        self._objs = list(objects) if objects is not None else None
        name = self.coll.name if self.coll is not None else (self._objs[0].name if self._objs else 'Selection')
        self.key = key or name
        self.label = label or name
        self.spec = spec or {}
        bpy.context.view_layer.update()
        F = Vector(forward).normalized()
        self.F, self.Lv = F, Vector((0, 0, 1)).cross(F)
        self.heading = math.atan2(F.y, F.x)
        self.mn_w, self.mx_w = world_bbox(self._objs if self._objs is not None else self.coll.all_objects)
        if self.mn_w is None:
            raise ValueError('no renderable objects to frame')
        mn, mx = self.mn_w, self.mx_w
        self.C = Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, 0.0))
        lc = [self.to_local(Vector((x, y, z))) for x in (mn.x, mx.x) for y in (mn.y, mx.y) for z in (mn.z, mx.z)]
        self.mn = Vector((min(c.x for c in lc), min(c.y for c in lc), min(c.z for c in lc)))
        self.mx = Vector((max(c.x for c in lc), max(c.y for c in lc), max(c.z for c in lc)))
        self.corners = lc
        self.length, self.width, self.height = self.mx.x - self.mn.x, self.mx.y - self.mn.y, self.mx.z
        self.radius = (self.mx - self.mn).length / 2

    def to_local(self, p):
        r = Vector(p) - self.C
        return Vector((r.dot(self.F), r.dot(self.Lv), r.z))

    def to_world(self, q):
        q = Vector(q)
        return self.C + self.F * q.x + self.Lv * q.y + Vector((0, 0, q.z))

    @property
    def objects(self):
        src = self._objs if self._objs is not None else self.coll.all_objects
        return [o for o in src if o.type in RENDERABLE]

    @classmethod
    def from_objects(cls, objs, forward=(1, 0, 0), label=None):
        return cls(None, forward=forward, label=label, objects=objs)

    def materials(self, names=None):
        out = []
        for o in self.objects:
            for s in getattr(o, 'material_slots', []):
                m = s.material
                if m is not None and m not in out and (names is None or m.name in names):
                    out.append(m)
        return out

    def info(self):
        return dict(key=self.key, label=self.label, length=round(self.length, 3), width=round(self.width, 3),
                    height=round(self.height, 3), n_objects=len(self.objects), n_materials=len(self.materials()))


def fix_images(src_dir):
    """Re-point appended images whose relative paths broke (they were relative to the machine's own .blend)."""
    fixed = []
    for img in bpy.data.images:
        if img.packed_file or img.source not in {'FILE', 'SEQUENCE', 'TILED'}:
            continue
        p = bpy.path.abspath(img.filepath)
        if os.path.exists(p):
            continue
        rel = img.filepath[2:] if img.filepath.startswith('//') else img.filepath
        for base in (src_dir, os.path.dirname(src_dir)):
            cand = os.path.normpath(os.path.join(base, rel))
            if os.path.exists(cand):
                img.filepath = cand
                img.reload()
                fixed.append(img.name)
                break
    return fixed


def load_machine(key, link=False):
    """Append (default) or link a machine collection from its own .blend into the open scene."""
    spec = dict(MACHINES[key])
    path = os.path.expanduser(spec['blend'])
    with bpy.data.libraries.load(path, link=link) as (src, dst):
        dst.collections = [spec['collection']]
    c = dst.collections[0]
    bpy.context.scene.collection.children.link(c)
    if not link:
        fix_images(os.path.dirname(path))
    return Machine(c, forward=spec['forward'], label=spec['label'], key=key, spec=spec)


# --------------------------------------------------------------------------- stage
def _node(nt, kind, loc, **inputs):
    n = nt.nodes.new(kind)
    n.location = loc
    for k, v in inputs.items():
        n.inputs[k].default_value = v
    return n


def _mix_sockets(mix):
    a = [s for s in mix.inputs if s.name == 'A' and s.type == 'RGBA'][0]
    b = [s for s in mix.inputs if s.name == 'B' and s.type == 'RGBA'][0]
    r = [s for s in mix.outputs if s.name == 'Result' and s.type == 'RGBA'][0]
    return a, b, r


def floor_material(center_xy=(0, 0)):
    m = bpy.data.materials.new('STAGE_FloorGrid')
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    L = nt.links.new
    out = _node(nt, 'ShaderNodeOutputMaterial', (1400, 0))
    bsdf = _node(nt, 'ShaderNodeBsdfPrincipled', (1150, 0))
    bsdf.inputs['Roughness'].default_value = 0.62
    if 'Specular IOR Level' in bsdf.inputs:
        bsdf.inputs['Specular IOR Level'].default_value = 0.35
    L(bsdf.outputs[0], out.inputs['Surface'])
    geo = _node(nt, 'ShaderNodeNewGeometry', (-1200, 0))
    sep = _node(nt, 'ShaderNodeSeparateXYZ', (-1000, 0))
    L(geo.outputs['Position'], sep.inputs[0])

    def grid_axis(sock, period, width, y):
        div = nt.nodes.new('ShaderNodeMath'); div.operation = 'DIVIDE'; div.location = (-800, y)
        L(sock, div.inputs[0]); div.inputs[1].default_value = period
        fr = nt.nodes.new('ShaderNodeMath'); fr.operation = 'FRACT'; fr.location = (-640, y)
        L(div.outputs[0], fr.inputs[0])
        sub = nt.nodes.new('ShaderNodeMath'); sub.operation = 'SUBTRACT'; sub.location = (-480, y)
        L(fr.outputs[0], sub.inputs[0]); sub.inputs[1].default_value = 0.5
        ab = nt.nodes.new('ShaderNodeMath'); ab.operation = 'ABSOLUTE'; ab.location = (-320, y)
        L(sub.outputs[0], ab.inputs[0])
        mr = nt.nodes.new('ShaderNodeMapRange'); mr.interpolation_type = 'SMOOTHSTEP'; mr.location = (-160, y)
        L(ab.outputs[0], mr.inputs['Value'])
        w = width / period
        mr.inputs['From Min'].default_value = 0.5 - w
        mr.inputs['From Max'].default_value = 0.5
        return mr.outputs['Result']

    def mx(a, b, loc):
        n = nt.nodes.new('ShaderNodeMath'); n.operation = 'MAXIMUM'; n.location = loc
        L(a, n.inputs[0]); L(b, n.inputs[1])
        return n.outputs[0]

    minor = mx(grid_axis(sep.outputs['X'], 1.0, 0.014, 300), grid_axis(sep.outputs['Y'], 1.0, 0.014, 150), (40, 220))
    major = mx(grid_axis(sep.outputs['X'], 5.0, 0.03, -150), grid_axis(sep.outputs['Y'], 5.0, 0.03, -300), (40, -220))
    mm = nt.nodes.new('ShaderNodeMath'); mm.operation = 'MULTIPLY'; mm.location = (200, 220)
    L(minor, mm.inputs[0]); mm.inputs[1].default_value = 0.45
    grid = mx(mm.outputs[0], major, (360, 0))
    camd = _node(nt, 'ShaderNodeCameraData', (200, -420))
    fade = nt.nodes.new('ShaderNodeMapRange'); fade.location = (380, -420)
    L(camd.outputs['View Distance'], fade.inputs['Value'])
    fade.inputs['From Min'].default_value = 10.0; fade.inputs['From Max'].default_value = 55.0
    fade.inputs['To Min'].default_value = 1.0; fade.inputs['To Max'].default_value = 0.0
    gmul = nt.nodes.new('ShaderNodeMath'); gmul.operation = 'MULTIPLY'; gmul.location = (560, 0)
    L(grid, gmul.inputs[0]); L(fade.outputs['Result'], gmul.inputs[1])
    noise = _node(nt, 'ShaderNodeTexNoise', (200, -650))
    noise.inputs['Scale'].default_value = 0.9
    noise.inputs['Detail'].default_value = 6.0
    L(geo.outputs['Position'], noise.inputs['Vector'])
    nr = nt.nodes.new('ShaderNodeMapRange'); nr.location = (380, -650)
    L(noise.outputs['Fac'], nr.inputs['Value'])
    nr.inputs['To Min'].default_value = 0.78; nr.inputs['To Max'].default_value = 1.22
    vm = nt.nodes.new('ShaderNodeVectorMath'); vm.operation = 'SUBTRACT'; vm.location = (-800, -800)
    L(geo.outputs['Position'], vm.inputs[0]); vm.inputs[1].default_value = (center_xy[0], center_xy[1], 0)
    vl = nt.nodes.new('ShaderNodeVectorMath'); vl.operation = 'LENGTH'; vl.location = (-620, -800)
    L(vm.outputs[0], vl.inputs[0])
    rad = nt.nodes.new('ShaderNodeMapRange'); rad.interpolation_type = 'SMOOTHSTEP'; rad.location = (-440, -800)
    L(vl.outputs['Value'], rad.inputs['Value'])
    rad.inputs['From Min'].default_value = 10.0; rad.inputs['From Max'].default_value = 75.0
    rad.inputs['To Min'].default_value = 1.0; rad.inputs['To Max'].default_value = 0.2
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.location = (760, 0)
    L(gmul.outputs[0], mix.inputs['Factor'])
    a_in, b_in, res = _mix_sockets(mix)
    a_in.default_value = (0.052, 0.054, 0.057, 1)
    b_in.default_value = (0.20, 0.205, 0.21, 1)
    m1 = nt.nodes.new('ShaderNodeMix'); m1.data_type = 'RGBA'; m1.blend_type = 'MULTIPLY'; m1.location = (950, -150)
    m1.inputs['Factor'].default_value = 1.0
    a1, b1, r1 = _mix_sockets(m1)
    L(res, a1)
    comb = nt.nodes.new('ShaderNodeMath'); comb.operation = 'MULTIPLY'; comb.location = (760, -500)
    L(nr.outputs['Result'], comb.inputs[0]); L(rad.outputs['Result'], comb.inputs[1])
    L(comb.outputs[0], b1)
    L(r1, bsdf.inputs['Base Color'])
    return m


def world_gradient(lo=(0.009, 0.0095, 0.011), hi=(0.034, 0.037, 0.043), strength=1.0):
    w = bpy.data.worlds.new('STAGE_World')
    bpy.context.scene.world = w
    try:
        w.use_nodes = True
    except Exception:
        pass
    nt = w.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = _node(nt, 'ShaderNodeOutputWorld', (600, 0))
    bg = _node(nt, 'ShaderNodeBackground', (400, 0))
    nt.links.new(bg.outputs[0], out.inputs['Surface'])
    tc = _node(nt, 'ShaderNodeTexCoord', (-400, 0))
    sep = _node(nt, 'ShaderNodeSeparateXYZ', (-200, 0))
    nt.links.new(tc.outputs['Generated'], sep.inputs[0])
    mr = nt.nodes.new('ShaderNodeMapRange'); mr.location = (0, 0)
    nt.links.new(sep.outputs['Z'], mr.inputs['Value'])
    mr.inputs['From Min'].default_value = 0.02; mr.inputs['From Max'].default_value = 1.0
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.location = (200, 0)
    nt.links.new(mr.outputs['Result'], mix.inputs['Factor'])
    a, b, r = _mix_sockets(mix)
    a.default_value = (*lo, 1)
    b.default_value = (*hi, 1)
    nt.links.new(r, bg.inputs['Color'])
    bg.inputs['Strength'].default_value = strength
    return w


def stage_reflections(factor=6.0):
    """Brighter world for reflections and bounce only (the camera still sees the dark backdrop): metallic and
    glossy materials stop rendering black on the dark stage. Light Path 'Is Camera Ray' in the world."""
    w = bpy.context.scene.world
    nt = w.node_tree if w else None
    bg = next((n for n in nt.nodes if n.bl_idname == 'ShaderNodeBackground'), None) if nt else None
    if bg is None:
        return None
    s0 = bg.inputs['Strength'].default_value
    lp = _node(nt, 'ShaderNodeLightPath', (0, -300))
    m = nt.nodes.new('ShaderNodeMath')
    m.operation = 'MULTIPLY_ADD'               # is_camera * (s0 - s0 * factor) + s0 * factor
    m.location = (200, -300)
    nt.links.new(lp.outputs['Is Camera Ray'], m.inputs[0])
    m.inputs[1].default_value = s0 - s0 * factor
    m.inputs[2].default_value = s0 * factor
    nt.links.new(m.outputs[0], bg.inputs['Strength'])
    return w


def area_light(name, pos, at, energy, size, color=(1, 1, 1), shape='DISK', col='STAGE'):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = energy
    ld.shape = shape
    ld.size = size
    ld.color = color
    o = bpy.data.objects.new(name, ld)
    core.coll(col).objects.link(o)
    o.location = pos
    o.rotation_euler = (Vector(at) - Vector(pos)).to_track_quat('-Z', 'Y').to_euler()
    return o


def build_stage(M, key_scale=1.0, floor=True):
    """Dark review stage around machine M (graded grid floor, gradient world, key / fill / rims / top)."""
    stage = core.coll('STAGE')
    world_gradient()
    if floor:
        me = bpy.data.meshes.new('STAGE_Floor')
        s = 400.0
        me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
        fl = bpy.data.objects.new('STAGE_Floor', me)
        stage.objects.link(fl)
        fl.data.materials.append(floor_material((M.C.x, M.C.y)))
    S = max(M.length, M.height * 1.6, 3.5)
    tgt = M.to_world((0, 0, M.height * 0.45))

    def place(az, el, dist):
        a, e = math.radians(az), math.radians(el)
        q = Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e))) * dist
        return M.to_world((q.x, q.y, q.z + M.height * 0.45))

    d_key = 2.0 * S
    k = key_scale * 520.0 * (d_key / 9.0) ** 2
    area_light('L_Key', place(42, 48, d_key), tgt, k, 0.85 * S)
    area_light('L_Fill', place(-55, 22, 2.3 * S), tgt, 0.22 * k * (2.3 / 2.0) ** 2, 1.4 * S, color=(0.92, 0.96, 1.0))
    area_light('L_Rim_L', place(150, 32, 1.9 * S), tgt, 0.75 * k * (1.9 / 2.0) ** 2, 0.6 * S, color=(0.9, 0.95, 1.0))
    area_light('L_Rim_R', place(-150, 32, 1.9 * S), tgt, 0.65 * k * (1.9 / 2.0) ** 2, 0.6 * S, color=(0.9, 0.95, 1.0))
    area_light('L_Top', M.to_world((0, 0, M.height + 1.6 * S)), M.to_world((0, 0, 0)), 0.30 * k, 1.6 * S, shape='RECTANGLE')
    return stage


def dim_stage(factor=0.25):
    """Darken the stage lights (for emissive / glow previews)."""
    for o in bpy.data.objects:
        if o.type == 'LIGHT' and o.name.startswith('L_'):
            o.data.energy *= factor


# --------------------------------------------------------------------------- cameras
def new_camera(lens=35.0, parent=None, name='CAM', col='RIG'):
    cd = bpy.data.cameras.new(name + '_Data')
    cd.lens = lens
    cd.sensor_width = 36.0
    cd.sensor_fit = 'HORIZONTAL'
    cd.clip_start = 0.05
    cd.clip_end = 2000.0
    cam = bpy.data.objects.new(name, cd)
    core.coll(col).objects.link(cam)
    if parent is not None:
        cam.parent = parent
    bpy.context.scene.camera = cam
    return cam


def track_to(obj, target):
    c = obj.constraints.new('TRACK_TO')
    c.target = target
    c.track_axis = 'TRACK_NEGATIVE_Z'
    c.up_axis = 'UP_Y'
    return c


def empty(name, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), size=0.3, kind='PLAIN_AXES', col='RIG'):
    o = bpy.data.objects.new(name, None)
    o.empty_display_type = kind
    o.empty_display_size = size
    core.coll(col).objects.link(o)
    if parent is not None:
        o.parent = parent
    o.location = loc
    o.rotation_euler = rot
    return o


def fit_distance(M, lens, az, height, target, fill=0.8, aspect=16 / 9):
    """Horizontal distance at which the machine box fills `fill` of the frame from azimuth az (deg)."""
    return fit_corners(M.corners, lens, az, height, target, fill, aspect)


def fit_corners(corners, lens, az, height, target, fill=0.8, aspect=16 / 9):
    """fit_distance for any set of points in the machine frame (e.g. the box of a raised boom)."""
    T = Vector(target)
    half_w = 18.0 / lens
    half_h = half_w / aspect
    a = math.radians(az)

    def ok(d):
        P = Vector((d * math.cos(a), d * math.sin(a), height))
        fwd = (T - P).normalized()
        right = fwd.cross(Vector((0, 0, 1))).normalized()
        up = right.cross(fwd)
        for c in corners:
            v = Vector(c) - P
            z = v.dot(fwd)
            if z <= 0.05:
                return False
            if abs(v.dot(right) / z) > fill * half_w or abs(v.dot(up) / z) > fill * half_h:
                return False
        return True

    lo, hi = 0.3, 400.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if ok(mid):
            hi = mid
        else:
            lo = mid
    return hi


class Rig:
    pass


def orbit_rig(M, az=35.0, dist=None, height=None, lens=35.0, target=None, fill=0.78, az_span=(35.0, 65.0),
              prefix='', col='RIG'):
    """RIG_Base (machine frame) > RIG_Orbit (rot Z = azimuth, 0 = front, +90 = machine left) > CAM + Track To.
    prefix / col rename the rig (the Kinetic add-on uses KIN_ in a KIN_Camera collection)."""
    r = Rig()
    r.M = M
    r.prefix, r.col = prefix, col
    t = tuple(target) if target is not None else (0, 0, M.height * 0.45)
    h = height if height is not None else max(M.height * 0.62, 1.1)
    if dist is None:
        dist = max(fit_distance(M, lens, a, h, t, fill) for a in (az_span[0], (az_span[0] + az_span[1]) / 2, az_span[1]))
    r.base = empty(prefix + 'RIG_Base', loc=M.C, rot=(0, 0, M.heading), size=0.6, kind='ARROWS', col=col)
    r.orbit = empty(prefix + 'RIG_Orbit', parent=r.base, rot=(0, 0, math.radians(az)), size=1.0, kind='CIRCLE', col=col)
    r.cam = new_camera(lens, parent=r.orbit, name=prefix + 'CAM', col=col)
    r.cam.location = (dist, 0.0, h)
    r.target = empty(prefix + 'CTRL_Target', parent=r.base, loc=t, size=0.25, kind='SPHERE', col=col)
    track_to(r.cam, r.target)
    r.dist, r.height = dist, h
    return r


def preview_orbit(M, az0=32.0, az1=58.0, f0=1, f1=90, preset='linear', lens=35.0, fill=0.78, height=None, prefix='', col='RIG'):
    """The standard material-preview camera: a slow 3/4 front-left drift (26 deg over the shot)."""
    r = orbit_rig(M, az=az0, lens=lens, fill=fill, az_span=(az0, az1), height=height, prefix=prefix, col=col)
    core.key_preset(r.orbit, 'rotation_euler', 2, preset, az0, az1, f0, f1)
    return r


# --------------------------------------------------------------------------- render
def render_setup(note='', res=(1280, 720), samples=12, fps=24, frames=(1, 90), motion_blur=False,
                 look='AgX - Medium High Contrast', engine='BLENDER_EEVEE', cycles_samples=24, stamp=True):
    sc = bpy.context.scene
    r = sc.render
    r.engine = engine
    if engine == 'BLENDER_EEVEE':
        ee = sc.eevee
        ee.taa_render_samples = samples
        for attr, val in (('use_raytracing', False), ('use_shadows', True), ('shadow_resolution_scale', 0.5),
                          ('use_fast_gi', False), ('motion_blur_steps', 1)):
            if hasattr(ee, attr):
                try:
                    setattr(ee, attr, val)
                except Exception:
                    pass
    else:
        cy = sc.cycles
        cy.samples = cycles_samples
        cy.use_adaptive_sampling = True
        cy.adaptive_threshold = 0.05
        cy.use_denoising = True
        try:
            cy.device = 'GPU'
            prefs = bpy.context.preferences.addons['cycles'].preferences
            prefs.compute_device_type = 'METAL'
            prefs.get_devices()
            for d in prefs.devices:
                d.use = d.type != 'CPU'      # GPU only: CPU + GPU hybrid hogs the machine and starves parallel EEVEE jobs
        except Exception:
            pass
        cy.max_bounces = 4
        cy.caustics_reflective = False
        cy.caustics_refractive = False
        cy.adaptive_threshold = 0.08
        r.use_persistent_data = True
    r.resolution_x, r.resolution_y = res
    r.resolution_percentage = 100
    r.fps, r.fps_base = fps, 1.0
    sc.frame_start, sc.frame_end = frames
    sc.frame_current = frames[0]
    r.use_motion_blur = motion_blur
    r.motion_blur_shutter = 0.5
    r.film_transparent = False
    im = r.image_settings
    if hasattr(im, 'media_type'):
        im.media_type = 'VIDEO'
    im.file_format = 'FFMPEG'
    ff = r.ffmpeg
    ff.format = 'MPEG4'
    ff.codec = 'H264'
    ff.constant_rate_factor = 'HIGH'
    ff.ffmpeg_preset = 'GOOD'
    ff.gopsize = 6
    ff.use_max_b_frames = False
    ff.audio_codec = 'NONE'
    for a in ('use_stamp_date', 'use_stamp_time', 'use_stamp_render_time', 'use_stamp_frame_range', 'use_stamp_memory',
              'use_stamp_hostname', 'use_stamp_camera', 'use_stamp_scene', 'use_stamp_filename', 'use_stamp_marker',
              'use_stamp_sequencer_strip', 'use_stamp_lens', 'use_stamp_frame'):
        setattr(r, a, False)
    r.use_stamp = bool(stamp)
    r.use_stamp_frame = True
    r.use_stamp_note = bool(note)
    r.stamp_note_text = note
    r.use_stamp_labels = False
    r.stamp_font_size = max(11, int(res[1] * 0.022))
    r.stamp_foreground = (1, 1, 1, 0.92)
    r.stamp_background = (0, 0, 0, 0.55)
    vs = sc.view_settings
    vs.view_transform = 'AgX'
    try:
        vs.look = look
    except Exception:
        pass
    vs.exposure = 0.0
    vs.gamma = 1.0
    return sc


def render_mp4(out_mp4):
    """Render the frame range to one H.264 MP4 (renders to a temp name first, then renames)."""
    sc = bpy.context.scene
    d = os.path.dirname(out_mp4)
    os.makedirs(d, exist_ok=True)
    stem = os.path.splitext(os.path.basename(out_mp4))[0]
    tmp = os.path.join(d, '_tmp_' + stem + '_')
    for f in glob.glob(tmp + '*'):
        os.remove(f)
    sc.render.filepath = tmp
    t0 = time.time()
    bpy.ops.render.render(animation=True, scene=sc.name)
    made = sorted(glob.glob(tmp + '*'))
    if not made:
        raise RuntimeError('render produced no file')
    if os.path.exists(out_mp4):
        os.remove(out_mp4)
    os.rename(made[-1], out_mp4)
    return round(time.time() - t0, 1)


def render_still(path, frame=None, res=None):
    sc = bpy.context.scene
    im = sc.render.image_settings
    old = (im.media_type if hasattr(im, 'media_type') else None, im.file_format)
    if hasattr(im, 'media_type'):
        im.media_type = 'IMAGE'
    im.file_format = 'PNG'
    if frame is not None:
        sc.frame_set(int(frame))
    if res:
        sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = path
    t0 = time.time()
    bpy.ops.render.render(write_still=True, scene=sc.name)
    if old[0] is not None:
        im.media_type = old[0]
    im.file_format = old[1]
    return round(time.time() - t0, 1)


# --------------------------------------------------------------------------- post
def bloom(strength=0.6, threshold=1.0, size=0.55, smoothness=0.3, kind='Bloom'):
    """Compositor glow (Blender 5.x compositing node group): emissive parts and hot highlights bloom.
    threshold is in scene-referred light, so only real glows (emission, lamps, hot specular) spread."""
    sc = bpy.context.scene
    tree = bpy.data.node_groups.get('KIN_Compositor')
    if tree is not None:
        bpy.data.node_groups.remove(tree)
    tree = bpy.data.node_groups.new('KIN_Compositor', 'CompositorNodeTree')
    tree.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    sc.compositing_node_group = tree
    rl = tree.nodes.new('CompositorNodeRLayers')
    gl = tree.nodes.new('CompositorNodeGlare')
    go = tree.nodes.new('NodeGroupOutput')
    rl.location, gl.location, go.location = (-300, 0), (0, 0), (300, 0)
    try:
        gl.inputs['Type'].default_value = kind
    except Exception:
        pass
    for k, v in (('Threshold', threshold), ('Strength', strength), ('Size', size), ('Smoothness', smoothness)):
        if k in gl.inputs:
            gl.inputs[k].default_value = v
    tree.links.new(rl.outputs['Image'], gl.inputs['Image'])
    tree.links.new(gl.outputs['Image'], go.inputs[0])
    sc.render.use_compositing = True
    return tree


def props_machine(objs, label='Props', key='PROPS'):
    """A Machine frame round a set of prop objects (for the stage, the preview camera and kinetic.fx space)."""
    bpy.context.view_layer.update()
    M = Machine.from_objects(objs, label=label)
    M.key = key
    M.spec = dict(hero=(), lights=(), paint=())
    return M
