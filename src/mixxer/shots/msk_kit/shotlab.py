"""
shotlab.py - Machine Shot Lab kit (Blender 5.2, EEVEE previews)

Builds a neutral review stage around a LINKED machine (the machine .blend is never modified),
rigs a camera, shapes F-curves exactly, renders 90-frame 24 fps previews and exports the
curves + measured camera motion for the review page.

Rigs
  orbit rig  : RIG_Base (machine frame) > RIG_Orbit (rot Z = azimuth, 0 = machine front, +90 = machine left)
               > CAM (loc x = distance, y = lateral, z = height) + Track To > CTRL_Target (child of RIG_Base)
  tripod rig : RIG_Base > RIG_Tripod (loc = position in machine frame, rot Z = heading)
               > RIG_Head (rot X = tilt, up +; rot Z = pan, left +) > CAM (looks along head +Y)

Machine frame: x forward, y left, z up, origin on the floor under the bounding-box centre.

Curve keys (K): frame, value, optional
  vin / vout / vel : slope at the key in value units per frame (default: 0 at the ends, neighbour average inside)
  inn / out        : handle length as a FRACTION of the previous / next segment (default 1/3)
                     -> peak speed of a flat-to-flat segment = average speed / (1 - handle fraction)
  interp, easing, back : interpolation of the segment that STARTS at this key
  ht               : let Blender place the handles ('AUTO_CLAMPED', 'AUTO', 'VECTOR')
Rotation values are given in DEGREES and converted for rotation channels.
"""
import bpy, math, json, os, time, glob
from mathutils import Vector, Matrix
import bpy_extras.anim_utils as au
from bpy_extras.object_utils import world_to_camera_view

LAB = os.path.expanduser('~/Desktop/Machine Shot Lab')
FPS = 24
F_START, F_END = 1, 90
KIT_VERSION = '2026-10-15.1'

MACHINES = {
    'KX033': dict(label='Kubota KX033-4', blend='~/Desktop/KX033-4/blender_build/KX033-4_Internals.blend',
                  collection='KX033-4', forward=(0, -1, 0),
                  poi={'cab': ('KX_Cab', None), 'bucket': ('KX_FrontAttachment', 'bucket_'),
                       'cabglass': ('KX_Cab', 'glass'),
                       'decal_boom': ('KX_Decals', 'kubota_boom_l'), 'decal_model': ('KX_Covers_Skirts', 'kx033_0'),
                       'blade': ('KX_DozerBlade', None), 'tracks': ('KX_Undercarriage', None),
                       'upper': ('KX_UpperStructure', None), 'front': ('KX_FrontAttachment', None)}),
    'SCL1000': dict(label='Kubota SCL1000', blend='~/Desktop/SCL1000/Kubota_SCL1000.blend',
                    collection='SCL1000', forward=(1, 0, 0),
                    poi={'body': ('SCL1000_Body', None), 'bucket': ('SCL1000_Bucket', None),
                         'arms': ('SCL1000_Arms', None), 'hood': ('SCL1000_Hood', None),
                         'tracks': ('SCL1000_Undercarriage', None), 'decal_side': ('SCL1000_Decals', 'scl1000_l')}),
    'JLG450AJ': dict(label='JLG 450AJ', blend='~/Desktop/JLG 450AJ/JLG_450AJ.blend',
                     collection='JLG450AJ', forward=(1, 0, 0),
                     poi={'platform': ('JLG450AJ_Platform', None), 'turntable': ('JLG450AJ_Turntable', None),
                          'hood': ('JLG450AJ_Hood', None), 'wheels': ('JLG450AJ_Wheels', None),
                          'jib': ('JLG450AJ_Jib', None), 'boom': ('JLG450AJ_MainBoom', None),
                          'riser': ('JLG450AJ_Riser', None), 'chassis': ('JLG450AJ_Chassis', None),
                          'console': ('JLG450AJ_Platform', 'console')}),
    'E400AJPN': dict(label='JLG E400AJPN', blend='~/Desktop/JLG E400AJPN/JLG_E400AJPN.blend',
                     collection='E400', forward=(1, 0, 0),
                     poi={'platform': ('E400_Platform', None), 'turntable': ('E400_Turntable', None),
                          'hood': ('E400_Turntable', None), 'wheels': ('E400_Wheels', None),
                          'jib': ('E400_Jib', None), 'boom': ('E400_MainBoom', None),
                          'riser': ('E400_Tower', None), 'chassis': ('E400_Chassis', None),
                          'console': ('E400_Console', None)}),
}
# the machines each catalog shot was made on, moved to the newest models (round 17: the JLG 450AJ shots go on the E400AJPN)
NEWEST = {'JLG450AJ': 'E400AJPN'}
# what kind of machine each one is: K excavator, S stand-on track loader, J boom lift
KIND = {'KX033': 'K', 'SCL1000': 'S', 'JLG450AJ': 'J', 'E400AJPN': 'J'}
# A shot moved to another kind of machine (the SCL1000 template) asks for points of interest by the old machine's
# names; these are the matching parts on the new kind (the bucket close-up stays a bucket close-up).
POI_ALIAS = {
    'S': dict(platform='bucket', console='body', cab='body', cabglass='body', upper='body', turntable='body',
              front='arms', boom='arms', jib='arms', riser='arms', blade='bucket', wheels='tracks', chassis='tracks',
              decal_boom='decal_side', decal_model='decal_side'),
    'K': dict(platform='bucket', console='cab', body='upper', turntable='upper', hood='upper', arms='front',
              boom='front', jib='front', riser='front', wheels='tracks', chassis='tracks', decal_side='decal_model'),
    'J': dict(bucket='platform', cab='turntable', cabglass='turntable', body='turntable', upper='turntable',
              front='boom', arms='boom', blade='chassis', tracks='wheels', decal_boom='boom',
              decal_model='turntable', decal_side='turntable'),
}
POI_FROM = None   # the machine key a shot was made on, while it is being built on another kind of machine
# Where each machine's points of interest sit in its own box (x -1 back .. 1 front, y -1 right .. 1 left,
# z 0 floor .. 1 top) and how big they are as a share of the box: puts a shot's points on any subject (Box).
POI_NORM = {
    'KX033': dict(cab=((-0.626, 0.102, 0.659), (0.371, 0.898, 0.683)), bucket=((0.716, -0.257, 0.102), (0.207, 0.191, 0.2)),
                  cabglass=((-0.635, 0.102, 0.597), (0.355, 0.874, 0.484)), decal_boom=((0.502, -0.157, 0.74), (0.077, 0.001, 0.03)),
                  decal_model=((-0.587, 0.769, 0.257), (0.069, 0.015, 0.015)), blade=((-0.043, -0.074, 0.062), (0.289, 0.926, 0.123)),
                  tracks=((-0.429, -0.074, 0.099), (0.476, 0.926, 0.195)), upper=((-0.584, -0.074, 0.363), (0.416, 0.872, 0.342)),
                  front=((0.195, -0.38, 0.47), (0.805, 0.314, 0.936))),
    'SCL1000': dict(body=((-0.301, -0.011, 0.566), (0.699, 0.964, 0.868)), bucket=((0.737, -0.011, 0.15), (0.263, 0.989, 0.301)),
                    arms=((-0.128, 0.015, 0.466), (0.657, 0.985, 0.788)), hood=((-0.043, -0.011, 0.669), (0.315, 0.61, 0.399)),
                    tracks=((-0.053, -0.011, 0.228), (0.488, 0.983, 0.456)), decal_side=((-0.519, 0.906, 0.525), (0.218, 0.0, 0.247))),
    'JLG450AJ': dict(platform=((0.805, -0.003, 0.369), (0.195, 0.776, 0.639)), turntable=((-0.518, 0.0, 0.535), (0.323, 0.725, 0.309)),
                     hood=((-0.509, 0.0, 0.659), (0.344, 0.823, 0.532)), wheels=((-0.518, 0.0, 0.181), (0.482, 1.0, 0.364)),
                     jib=((0.532, 0.0, 0.447), (0.159, 0.131, 0.764)), boom=((-0.194, -0.005, 0.796), (0.626, 0.117, 0.388)),
                     riser=((-0.363, 0.164, 0.726), (0.479, 0.277, 0.548)), chassis=((-0.518, 0.0, 0.249), (0.456, 0.74, 0.263)),
                     console=((0.816, 0.0, 0.386), (0.055, 0.378, 0.604))),
}
# the box size of each machine (length, width, height in metres), for a shot put on a subject of another size
BOX = {'KX033': (4.416, 1.674, 2.82), 'SCL1000': (2.756, 0.936, 1.42), 'JLG450AJ': (6.584, 2.358, 2.298), 'E400AJPN': (6.726, 1.5, 1.92)}
POI_NORM['E400AJPN'] = POI_NORM['JLG450AJ']


class POIs(dict):
    """Points of interest by name: {'cab': dict(center=, min=, max=) in the machine frame}. While a shot made on another
    kind of machine is built (POI_FROM), a name this machine lacks finds its matching part through POI_ALIAS."""

    def __init__(self, kind=None):
        super().__init__()
        self.kind = kind

    def alias(self, name):
        if dict.__contains__(self, name):
            return name
        if POI_FROM is None or self.kind is None or KIND.get(POI_FROM) == self.kind:
            return None
        alt = POI_ALIAS.get(self.kind, {}).get(name)
        return alt if alt is not None and dict.__contains__(self, alt) else None

    def __missing__(self, name):
        alt = self.alias(name)
        if alt is None:
            raise KeyError(name)
        return dict.__getitem__(self, alt)

    def __contains__(self, name):
        return self.alias(name) is not None

    def get(self, name, default=None):
        alt = self.alias(name)
        return default if alt is None else dict.__getitem__(self, alt)

ROT_PATHS = ('rotation_euler',)
CHANNEL_NAMES = {
    ('RIG_Orbit', 'rotation_euler', 2): ('Orbit', 'deg'),
    ('CAM', 'location', 0): ('Distance', 'm'),
    ('CAM', 'location', 1): ('Lateral', 'm'),
    ('CAM', 'location', 2): ('Height', 'm'),
    ('CTRL_Target', 'location', 0): ('Target X (fwd)', 'm'),
    ('CTRL_Target', 'location', 1): ('Target Y (left)', 'm'),
    ('CTRL_Target', 'location', 2): ('Target Z', 'm'),
    ('RIG_Tripod', 'location', 0): ('Track X (fwd)', 'm'),
    ('RIG_Tripod', 'location', 1): ('Track Y (left)', 'm'),
    ('RIG_Tripod', 'location', 2): ('Pedestal Z', 'm'),
    ('RIG_Head', 'rotation_euler', 0): ('Tilt', 'deg'),
    ('RIG_Head', 'rotation_euler', 2): ('Pan', 'deg'),
    ('CAM_Data', 'lens', 0): ('Focal length', 'mm'),
    ('CAM_Data', 'dof.focus_distance', 0): ('Focus distance', 'm'),
    ('CTRL_Progress', '["p"]', 0): ('Progress', ''),
    ('RIG_Elev', 'rotation_euler', 1): ('Elevation', 'deg'),
    ('CAM_Aim', 'location', 0): ('Distance', 'm'),
    ('CAM_Aim', 'location', 1): ('Lateral', 'm'),
    ('CAM_Aim', 'location', 2): ('Height', 'm'),
    ('CAM', 'rotation_euler', 0): ('Shake tilt', 'deg'),
    ('CAM', 'rotation_euler', 1): ('Shake pan', 'deg'),
    ('CAM', 'rotation_euler', 2): ('Shake roll', 'deg'),
}
EXTRA_NAMES = {}


# --------------------------------------------------------------------------- scene basics
def reset():
    EXTRA_NAMES.clear()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.name = 'Shot'
    sc.unit_settings.system = 'METRIC'
    return sc


def coll(name, parent=None):
    c = bpy.data.collections.get(name)
    if c is None or c.library is not None:
        c = bpy.data.collections.new(name)
        (parent or bpy.context.scene.collection).children.link(c)
    return c


def empty(name, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), size=0.3, kind='PLAIN_AXES', col='RIG'):
    o = bpy.data.objects.new(name, None)
    o.empty_display_type = kind
    o.empty_display_size = size
    coll(col).objects.link(o)
    if parent is not None:
        o.parent = parent
    o.location = loc
    o.rotation_euler = rot
    return o


def world_bbox(objs):
    mn = Vector((1e9, 1e9, 1e9)); mx = Vector((-1e9, -1e9, -1e9)); n = 0
    for o in objs:
        if o.type not in {'MESH', 'CURVE', 'SURFACE', 'FONT', 'META'}:
            continue
        if o.hide_render or not getattr(o, 'visible_camera', True):
            continue
        if any(c.hide_render for c in o.users_collection):
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            for i in range(3):
                mn[i] = min(mn[i], w[i]); mx[i] = max(mx[i], w[i])
            n += 1
    return (mn, mx) if n else (None, None)


# --------------------------------------------------------------------------- machine
def fix_missing_images(blend_path):
    """Images in a machine's .blend saved with an absolute path from another computer (/Users/<someone>/...) render
    magenta. Point each missing one at the same file under this computer's home folder, or next to the .blend, and
    reload it. Linked images accept a new file path for this session; the .blend itself is not changed."""
    lib_dir = os.path.dirname(blend_path)
    home = os.path.expanduser('~')
    for im in bpy.data.images:
        if im.source != 'FILE' or im.packed_file or tuple(im.size) != (0, 0):
            continue
        p = bpy.path.abspath(im.filepath, library=im.library) if im.library else bpy.path.abspath(im.filepath)
        if os.path.exists(p):
            continue
        cands = []
        parts = p.replace('\\', '/').split('/')
        if len(parts) > 3 and parts[1] in ('Users', 'home'):
            cands.append(os.path.join(home, *parts[3:]))
        base = os.path.basename(p)
        cands += [os.path.join(lib_dir, base), os.path.join(lib_dir, 'assets', base), os.path.join(os.path.dirname(lib_dir), 'decals', base)]
        for c in cands:
            if os.path.exists(c):
                try:
                    im.filepath = c
                    im.reload()
                except Exception as e:
                    print('fix_missing_images:', im.name, e)
                break


class Machine:
    """A machine collection linked from its own .blend, plus its frame and points of interest."""

    def __init__(self, key=None, collection=None, forward=(1, 0, 0), label=None, poi=None):
        """Machine(key) links a machine listed in MACHINES into the current scene.
        Machine(collection='Name', forward=(x, y, z)) uses a machine that is already in the open file (see in_scene)."""
        if key is not None:
            spec = MACHINES[key]
            self.key, self.label, self.spec = key, spec['label'], spec
            sc = bpy.context.scene
            path = os.path.expanduser(spec['blend'])
            with bpy.data.libraries.load(path, link=True) as (src, dst):
                dst.collections = [spec['collection']]
            self.coll = dst.collections[0]
            sc.collection.children.link(self.coll)
            fix_missing_images(path)
        else:
            c = bpy.data.collections[collection] if isinstance(collection, str) else collection
            spec = dict(label=label or c.name, forward=tuple(forward), poi=dict(poi or {}))
            self.key, self.label, self.spec = c.name, spec['label'], spec
            self.coll = c
        bpy.context.view_layer.update()
        F = Vector(spec['forward']).normalized()
        L = Vector((0, 0, 1)).cross(F)
        self.F, self.Lv = F, L
        mn, mx = world_bbox(self.coll.all_objects)
        self.C = Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, 0.0))
        self.heading = math.atan2(F.y, F.x)
        wc = [Vector((x, y, z)) for x in (mn.x, mx.x) for y in (mn.y, mx.y) for z in (mn.z, mx.z)]
        self.world_corners = wc
        lc = [self.to_local(c) for c in wc]
        self.mn = Vector((min(c.x for c in lc), min(c.y for c in lc), min(c.z for c in lc)))
        self.mx = Vector((max(c.x for c in lc), max(c.y for c in lc), max(c.z for c in lc)))
        self.length = self.mx.x - self.mn.x
        self.width = self.mx.y - self.mn.y
        self.height = self.mx.z
        self.radius = (self.mx - self.mn).length / 2
        self.corners = lc
        self.poi = POIs(KIND.get(self.key))
        kids = {c.name: c for c in self.coll.children_recursive}
        for name, (cname, filt) in spec['poi'].items():
            c = kids.get(cname)
            if c is None:
                continue
            objs = [o for o in c.all_objects if (filt is None or filt.lower() in o.name.lower())]
            a, b = world_bbox(objs)
            if a is None:
                a, b = world_bbox(c.all_objects)
            if a is None:
                continue
            la, lb = self.to_local(a), self.to_local(b)
            lo = Vector((min(la.x, lb.x), min(la.y, lb.y), min(la.z, lb.z)))
            hi = Vector((max(la.x, lb.x), max(la.y, lb.y), max(la.z, lb.z)))
            self.poi[name] = dict(center=tuple(round(v, 3) for v in (lo + hi) / 2),
                                  min=tuple(round(v, 3) for v in lo), max=tuple(round(v, 3) for v in hi))

    @classmethod
    def in_scene(cls, collection, forward=(1, 0, 0), label=None, poi=None):
        """A machine already in the open .blend (nothing is linked or moved). forward = the machine's front direction
        in world space; poi = {name: (child collection name, object-name filter or None)} for named points of interest."""
        return cls(collection=collection, forward=forward, label=label, poi=poi)

    def to_local(self, p):
        r = Vector(p) - self.C
        return Vector((r.dot(self.F), r.dot(self.Lv), r.z))

    def to_world(self, q):
        q = Vector(q)
        return self.C + self.F * q.x + self.Lv * q.y + Vector((0, 0, q.z))

    def P(self, name, dz=0.0):
        """Point of interest centre in machine frame (falls back to the bbox centre)."""
        if name in self.poi:
            c = self.poi[name]['center']
            return Vector((c[0], c[1], c[2] + dz))
        return Vector((0, 0, self.height * 0.45 + dz))

    def info(self):
        return dict(key=self.key, label=self.label, length=round(self.length, 3), width=round(self.width, 3),
                    height=round(self.height, 3), radius=round(self.radius, 3),
                    min=tuple(round(v, 3) for v in self.mn), max=tuple(round(v, 3) for v in self.mx),
                    center_world=tuple(round(v, 3) for v in self.C), heading_deg=round(math.degrees(self.heading), 1),
                    poi=self.poi)


class Box(Machine):
    """Any subject as a machine: a box `size` = (length, width, height) in metres whose floor centre is the origin and
    whose front is +X. The Blender add-on builds a shot around a Box and then moves the whole rig onto the subject.
    Points of interest sit where they sit on `poi_from` (the machine the shot was made on), scaled to this box.
    points: optional (N, 3) array of the subject's real outline in this frame (close-ups fit to it); else the box."""

    def __init__(self, size, label='Subject', poi_from='SCL1000', points=None):
        L, W, H = (max(float(v), 0.05) for v in size)
        self.key, self.label = 'BOX', label
        self.spec = dict(label=label, forward=(1, 0, 0), poi={})
        self.coll = None
        self.points = points
        self.F, self.Lv = Vector((1, 0, 0)), Vector((0, 1, 0))
        self.C = Vector((0.0, 0.0, 0.0))
        self.heading = 0.0
        self.mn = Vector((-L / 2, -W / 2, 0.0))
        self.mx = Vector((L / 2, W / 2, H))
        self.corners = [Vector((x, y, z)) for x in (-L / 2, L / 2) for y in (-W / 2, W / 2) for z in (0.0, H)]
        self.world_corners = [c.copy() for c in self.corners]
        self.length, self.width, self.height = L, W, H
        self.radius = (self.mx - self.mn).length / 2
        self.poi = POIs(None)
        for name, (n, s) in POI_NORM.get(poi_from, {}).items():
            c = Vector((n[0] * L / 2, n[1] * W / 2, n[2] * H))
            h = Vector((s[0] * L / 2, s[1] * W / 2, s[2] * H / 2))
            self.poi[name] = dict(center=tuple(round(v, 3) for v in c), min=tuple(round(v, 3) for v in c - h),
                                  max=tuple(round(v, 3) for v in c + h))


# --------------------------------------------------------------------------- stage (floor grid, lights, world)
def _node(nt, kind, loc, **inputs):
    n = nt.nodes.new(kind)
    n.location = loc
    for k, v in inputs.items():
        n.inputs[k].default_value = v
    return n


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
    for nm in ('Specular IOR Level', 'Specular'):
        if nm in bsdf.inputs:
            bsdf.inputs[nm].default_value = 0.35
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
        mr.inputs['To Min'].default_value = 0.0
        mr.inputs['To Max'].default_value = 1.0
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
    # fade grid contrast with view distance (kills moire far away)
    camd = _node(nt, 'ShaderNodeCameraData', (200, -420))
    fade = nt.nodes.new('ShaderNodeMapRange'); fade.location = (380, -420)
    L(camd.outputs['View Distance'], fade.inputs['Value'])
    fade.inputs['From Min'].default_value = 10.0; fade.inputs['From Max'].default_value = 55.0
    fade.inputs['To Min'].default_value = 1.0; fade.inputs['To Max'].default_value = 0.0
    gmul = nt.nodes.new('ShaderNodeMath'); gmul.operation = 'MULTIPLY'; gmul.location = (560, 0)
    L(grid, gmul.inputs[0]); L(fade.outputs['Result'], gmul.inputs[1])
    # concrete-ish value noise
    noise = _node(nt, 'ShaderNodeTexNoise', (200, -650))
    noise.inputs['Scale'].default_value = 0.9
    noise.inputs['Detail'].default_value = 6.0
    L(geo.outputs['Position'], noise.inputs['Vector'])
    nr = nt.nodes.new('ShaderNodeMapRange'); nr.location = (380, -650)
    L(noise.outputs['Fac'], nr.inputs['Value'])
    nr.inputs['To Min'].default_value = 0.78; nr.inputs['To Max'].default_value = 1.22
    # radial falloff so the floor melts into the dark background
    vm = nt.nodes.new('ShaderNodeVectorMath'); vm.operation = 'SUBTRACT'; vm.location = (-800, -800)
    L(geo.outputs['Position'], vm.inputs[0]); vm.inputs[1].default_value = (center_xy[0], center_xy[1], 0)
    vl = nt.nodes.new('ShaderNodeVectorMath'); vl.operation = 'LENGTH'; vl.location = (-620, -800)
    L(vm.outputs[0], vl.inputs[0])
    rad = nt.nodes.new('ShaderNodeMapRange'); rad.interpolation_type = 'SMOOTHSTEP'; rad.location = (-440, -800)
    L(vl.outputs['Value'], rad.inputs['Value'])
    rad.inputs['From Min'].default_value = 10.0; rad.inputs['From Max'].default_value = 75.0
    rad.inputs['To Min'].default_value = 1.0; rad.inputs['To Max'].default_value = 0.2
    # base colour = mix(floor, line, grid) * noise * radial
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.location = (760, 0)
    L(gmul.outputs[0], mix.inputs['Factor'])
    a_in = [s for s in mix.inputs if s.name == 'A' and s.type == 'RGBA'][0]
    b_in = [s for s in mix.inputs if s.name == 'B' and s.type == 'RGBA'][0]
    a_in.default_value = (0.052, 0.054, 0.057, 1)
    b_in.default_value = (0.20, 0.205, 0.21, 1)
    res = [s for s in mix.outputs if s.name == 'Result' and s.type == 'RGBA'][0]
    m1 = nt.nodes.new('ShaderNodeMix'); m1.data_type = 'RGBA'; m1.blend_type = 'MULTIPLY'; m1.location = (950, -150)
    m1.inputs['Factor'].default_value = 1.0
    a1 = [s for s in m1.inputs if s.name == 'A' and s.type == 'RGBA'][0]
    b1 = [s for s in m1.inputs if s.name == 'B' and s.type == 'RGBA'][0]
    L(res, a1)
    comb = nt.nodes.new('ShaderNodeMath'); comb.operation = 'MULTIPLY'; comb.location = (760, -500)
    L(nr.outputs['Result'], comb.inputs[0]); L(rad.outputs['Result'], comb.inputs[1])
    L(comb.outputs[0], b1)
    r1 = [s for s in m1.outputs if s.name == 'Result' and s.type == 'RGBA'][0]
    L(r1, bsdf.inputs['Base Color'])
    return m


def plain_material(name, rgb, rough=0.7, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = (*rgb, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    return m


def world_gradient():
    w = bpy.data.worlds.new('STAGE_World')
    bpy.context.scene.world = w
    if hasattr(w, 'use_nodes'):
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
    a = [s for s in mix.inputs if s.name == 'A' and s.type == 'RGBA'][0]
    b = [s for s in mix.inputs if s.name == 'B' and s.type == 'RGBA'][0]
    a.default_value = (0.009, 0.0095, 0.011, 1)
    b.default_value = (0.034, 0.037, 0.043, 1)
    r = [s for s in mix.outputs if s.name == 'Result' and s.type == 'RGBA'][0]
    nt.links.new(r, bg.inputs['Color'])
    bg.inputs['Strength'].default_value = 1.0
    return w


def area_light(name, pos, at, energy, size, color=(1, 1, 1), shape='DISK', col='STAGE'):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = energy
    ld.shape = shape
    ld.size = size
    ld.color = color
    o = bpy.data.objects.new(name, ld)
    coll(col).objects.link(o)
    o.location = pos
    d = Vector(at) - Vector(pos)
    o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    return o


def build_stage(M, key_scale=1.0, props=()):
    """Dark studio: graded grid floor, gradient world, key / fill / two rims / top."""
    stage = coll('STAGE')
    world_gradient()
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
    for p in props:
        add_prop(M, *p)
    return stage


def add_prop(M, kind, pos, rot_deg=0.0, scale=1.0, dims=None):
    """Simple set pieces for parallax: 'block' (concrete barrier), 'pillar', 'cone'."""
    col = coll('STAGE_Props')
    if kind == 'block':
        bpy.ops.mesh.primitive_cube_add(size=1)
        o = bpy.context.active_object
        o.scale = (1.8 * scale, 0.6 * scale, 0.8 * scale)
        o.location = M.to_world((pos[0], pos[1], 0.4 * scale))
        mat = bpy.data.materials.get('PROP_Concrete') or plain_material('PROP_Concrete', (0.32, 0.31, 0.29), 0.85)
    elif kind == 'pillar':
        bpy.ops.mesh.primitive_cube_add(size=1)
        o = bpy.context.active_object
        o.scale = (0.7 * scale, 0.7 * scale, 7.0 * scale)
        o.location = M.to_world((pos[0], pos[1], 3.5 * scale))
        mat = bpy.data.materials.get('PROP_Pillar') or plain_material('PROP_Pillar', (0.11, 0.115, 0.12), 0.75)
    elif kind == 'wall':
        bpy.ops.mesh.primitive_cube_add(size=1)
        o = bpy.context.active_object
        w, t, h = dims if dims else (3.0 * scale, 0.3 * scale, 4.5 * scale)
        o.scale = (w, t, h)
        o.location = M.to_world((pos[0], pos[1], h / 2))
        mat = bpy.data.materials.get('PROP_Concrete') or plain_material('PROP_Concrete', (0.32, 0.31, 0.29), 0.85)
    else:
        bpy.ops.mesh.primitive_cone_add(radius1=0.2 * scale, radius2=0.025 * scale, depth=0.7 * scale, vertices=24)
        o = bpy.context.active_object
        o.location = M.to_world((pos[0], pos[1], 0.35 * scale))
        mat = bpy.data.materials.get('PROP_Cone') or plain_material('PROP_Cone', (0.8, 0.18, 0.02), 0.5)
    o.rotation_euler = (0, 0, M.heading + math.radians(rot_deg))
    o.data.materials.append(mat)
    for c in list(o.users_collection):
        c.objects.unlink(o)
    col.objects.link(o)
    o.name = f'PROP_{kind}'
    if kind in ('block', 'wall'):
        bev = o.modifiers.new('Bevel', 'BEVEL'); bev.width = 0.04; bev.segments = 2
    return o


# --------------------------------------------------------------------------- camera rigs
class Rig:
    pass


def new_camera(lens=35.0, parent=None):
    cd = bpy.data.cameras.new('CAM_Data')
    cd.lens = lens
    cd.sensor_width = 36.0
    cd.sensor_fit = 'HORIZONTAL'
    cd.clip_start = 0.05
    cd.clip_end = 2000.0
    cam = bpy.data.objects.new('CAM', cd)
    coll('RIG').objects.link(cam)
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


def orbit_rig(M, az=30.0, dist=10.0, height=1.7, lateral=0.0, target=None, lens=35.0, elev=None, pivot=None, shake=False):
    """Orbit rig. elev=deg puts the camera on an arc around a pivot at target height (crane on an arc);
    pivot=(x, y) moves the orbit centre off the machine centre; shake=True adds CAM_Aim (aimed) > CAM (free for noise)."""
    r = Rig()
    r.kind = 'orbit'
    r.M = M
    r.base = empty('RIG_Base', loc=M.C, rot=(0, 0, M.heading), size=0.6, kind='ARROWS')
    t = tuple(target) if target is not None else (0, 0, M.height * 0.45)
    pv = tuple(pivot) if pivot is not None else (0.0, 0.0)
    r.orbit = empty('RIG_Orbit', parent=r.base, loc=(pv[0], pv[1], 0.0), rot=(0, 0, math.radians(az)), size=1.0, kind='CIRCLE')
    holder = r.orbit
    if elev is not None:
        r.elev = empty('RIG_Elev', parent=r.orbit, loc=(0, 0, t[2]), rot=(0, math.radians(elev), math.pi), size=0.5, kind='SINGLE_ARROW')
        holder = r.elev
        loc = (-dist, -lateral, 0.0)
    else:
        loc = (dist, lateral, height)
    if shake:
        r.aim = empty('CAM_Aim', parent=holder, size=0.25, kind='CUBE')
        r.aim.location = loc
        r.cam = new_camera(lens, parent=r.aim)
        r.mover = r.aim
    else:
        r.cam = new_camera(lens, parent=holder)
        r.cam.location = loc
        r.mover = r.cam
    if elev is not None:
        nm = r.mover.name
        EXTRA_NAMES[(nm, 'location', 0)] = ('Distance', 'm', -1.0)
        EXTRA_NAMES[(nm, 'location', 1)] = ('Lateral', 'm', -1.0)
        EXTRA_NAMES[(nm, 'location', 2)] = ('Rise off arc', 'm')
    r.target = empty('CTRL_Target', parent=r.base, loc=t, size=0.25, kind='SPHERE')
    track_to(r.mover, r.target)
    return r


SHAKE_LAYERS = {   # (scale in frames, strength in deg) per axis; Replace noise gives about +/- 0.15-0.3 x strength
    'tilt': [(72, 0.9), (23, 0.32), (6.5, 0.07)],
    'pan': [(95, 1.2), (29, 0.4), (7.5, 0.08)],
    'roll': [(83, 0.55), (31, 0.18)],
}


def add_shake(rig, level=1.0, seed=0.0):
    """Handheld: layered noise on the camera's own rotation, so the clean move underneath stays editable and the
    shake is never cancelled by Track To. Orbit rigs need orbit_rig(..., shake=True) (CAM under the aimed CAM_Aim);
    tripod rigs work as they are (CAM under RIG_Head: rotation X = tilt, Y = roll, Z = pan)."""
    if getattr(rig, 'kind', '') == 'tripod':
        axes = ((0, 'tilt'), (1, 'roll'), (2, 'pan'))
        EXTRA_NAMES[(rig.cam.name, 'rotation_euler', 1)] = ('Shake roll', 'deg')
        EXTRA_NAMES[(rig.cam.name, 'rotation_euler', 2)] = ('Shake pan', 'deg')
    elif getattr(rig, 'aim', None) is None:
        raise ValueError('add_shake needs orbit_rig(..., shake=True) or a tripod rig')
    else:
        axes = ((0, 'tilt'), (1, 'pan'), (2, 'roll'))
    for idx, axis in axes:
        layers = SHAKE_LAYERS[axis]
        base = math.degrees(rig.cam.rotation_euler[idx])
        nz = [dict(scale=sc, strength=st * level, phase=round(1.3 + seed * 7.31 + idx * 3.07 + k * 1.91, 3),
                   offset=round(seed * 11.0 + idx * 5.0 + k * 2.0, 2), depth=2 if k == 0 else 0, roughness=0.55)
              for k, (sc, st) in enumerate(layers)]
        anim(rig.cam, 'rotation_euler', idx, [K(1, base)], deg=True, noise=nz)


def progress(keys, interp='BEZIER', smoothing='NONE'):
    """One 0..1 progress channel (CTRL_Progress["p"]) that drivers read: one curve shapes the whole move."""
    p = empty('CTRL_Progress', size=0.2)
    p['p'] = 0.0
    anim(p, '["p"]', 0, keys, interp=interp, deg=False, smoothing=smoothing)
    return p


def LOG(a, b):
    """Equal ratio per unit of p: perceptually even push / pull / zoom."""
    return f'{a:.5f} * pow({b:.5f} / {a:.5f}, p)'


def LERP(a, b, rad=False):
    e = f'{a:.5f} + ({b - a:.5f}) * p'
    return f'radians({e})' if rad else e


def heading_to(pos, at):
    d = Vector(at) - Vector(pos)
    psi = math.atan2(-d.x, d.y)
    tilt = math.atan2(d.z, math.hypot(d.x, d.y))
    return math.degrees(psi), math.degrees(tilt)


def tripod_rig(M, pos, look_at=None, heading=None, pan=0.0, tilt=None, lens=50.0):
    """Camera on a tripod head. heading/tilt default to looking at look_at (machine frame)."""
    r = Rig()
    r.kind = 'tripod'
    r.M = M
    r.base = empty('RIG_Base', loc=M.C, rot=(0, 0, M.heading), size=0.6, kind='ARROWS')
    h0, t0 = heading_to(pos, look_at) if look_at is not None else (0.0, 0.0)
    if heading is not None:
        h0 = heading
    if tilt is not None:
        t0 = tilt
    r.heading = h0
    r.tilt0 = t0
    r.tripod = empty('RIG_Tripod', parent=r.base, loc=tuple(pos), rot=(0, 0, math.radians(h0)), size=0.4, kind='SINGLE_ARROW')
    r.head = empty('RIG_Head', parent=r.tripod, rot=(math.radians(t0), 0, math.radians(pan)), size=0.3, kind='ARROWS')
    r.cam = new_camera(lens, parent=r.head)
    r.cam.rotation_euler = (math.radians(90), 0, 0)
    return r


def free_camera(M, lens=35.0, target=None):
    """Camera keyed directly in world space (for the 'what not to do' path demo)."""
    r = Rig()
    r.kind = 'free'
    r.M = M
    r.base = empty('RIG_Base', loc=M.C, rot=(0, 0, M.heading), size=0.6, kind='ARROWS')
    r.cam = new_camera(lens)
    t = target if target is not None else (0, 0, M.height * 0.45)
    r.target = empty('CTRL_Target', parent=r.base, loc=tuple(t), size=0.25, kind='SPHERE')
    track_to(r.cam, r.target)
    r.mover = r.cam
    return r


def use_dof(rig, fstop=2.8, focus=None, distance=None):
    d = rig.cam.data.dof
    d.use_dof = True
    d.aperture_fstop = fstop
    if focus is not None:
        d.focus_object = focus
    elif distance is not None:
        d.focus_distance = distance


def fit_distance(M, lens, az, height, target, fill=0.8, aspect=16 / 9, lateral=0.0):
    """Horizontal distance at which the machine bbox fills `fill` of the frame (width or height)."""
    T = Vector(target)
    half_w = 18.0 / lens
    half_h = half_w / aspect
    a = math.radians(az)

    def ok(d):
        P = Vector((d * math.cos(a) - lateral * math.sin(a), d * math.sin(a) + lateral * math.cos(a), height))
        fwd = (T - P).normalized()
        right = fwd.cross(Vector((0, 0, 1))).normalized()
        up = right.cross(fwd)
        for c in M.corners:
            v = c - P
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


def fit_orbit(M, lens, az_list, height, target, fill=0.8):
    return max(fit_distance(M, lens, az, height, target, fill) for az in az_list)


# --------------------------------------------------------------------------- F-curves
class K:
    """A key: K(frame, value, vel=.., vin=.., vout=.., inn=.., out=.., interp=.., easing=.., back=.., ht=..)"""

    def __init__(self, f, v, vel=None, vin=None, vout=None, inn=None, out=None, interp=None,
                 easing=None, back=None, ht=None, amplitude=None, period=None):
        self.f, self.v = float(f), float(v)
        self.vin = vin if vin is not None else vel
        self.vout = vout if vout is not None else vel
        self.inn, self.out = inn, out
        self.interp, self.easing, self.back, self.ht = interp, easing, back, ht
        self.amplitude, self.period = amplitude, period

    def __repr__(self):
        return f'K({self.f:g}, {self.v:g})'


def _id_type(id_data):
    t = getattr(id_data, 'id_type', None)
    if t:
        return t
    return {'Object': 'OBJECT', 'Camera': 'CAMERA'}.get(type(id_data).__name__, 'OBJECT')


def new_fcurve(id_data, path, index=0):
    ad = id_data.animation_data or id_data.animation_data_create()
    if ad.action is None:
        act = bpy.data.actions.new(f'ACT_{id_data.name}')
        ad.action = act
    act = ad.action
    if ad.action_slot is None:
        slot = act.slots.new(id_type=_id_type(id_data), name=id_data.name)
        ad.action_slot = slot
    cb = au.action_ensure_channelbag_for_slot(act, ad.action_slot)
    fc = cb.fcurves.find(path, index=index)
    if fc is not None:
        cb.fcurves.remove(fc)
    fc = cb.fcurves.new(path, index=index)
    return fc


def fcurves_of(id_data):
    ad = id_data.animation_data
    if not ad or not ad.action or ad.action_slot is None:
        return []
    cb = au.action_get_channelbag_for_slot(ad.action, ad.action_slot)
    return list(cb.fcurves) if cb else []


def anim(id_data, path, index, keys, interp='BEZIER', smoothing='NONE', extrap='CONSTANT', deg=None,
         cycles=None, noise=None):
    """Create an F-curve from K keys with exact handles. deg=True converts values/slopes from degrees."""
    if deg is None:
        deg = path in ROT_PATHS
    s = math.radians(1) if deg else 1.0
    ks = [k if (hasattr(k, 'f') and hasattr(k, 'v')) else K(*k) for k in keys]
    ks.sort(key=lambda k: k.f)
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
        if k.back is not None:
            p.back = k.back
        if k.amplitude is not None:
            p.amplitude = k.amplitude
        if k.period is not None:
            p.period = k.period
        if k.ht:
            p.handle_left_type = p.handle_right_type = k.ht
        else:
            p.handle_left_type = p.handle_right_type = 'FREE'
    for i, k in enumerate(ks):
        if k.ht:
            continue
        p = pts[i]
        dtp = ks[i].f - ks[i - 1].f if i > 0 else (ks[1].f - ks[0].f if n > 1 else 10.0)
        dtn = ks[i + 1].f - ks[i].f if i < n - 1 else dtp
        if i == 0 or i == n - 1:
            auto = 0.0
        else:
            auto = (ks[i + 1].v - ks[i - 1].v) / (ks[i + 1].f - ks[i - 1].f)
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
        if 'roughness' in nz and hasattr(m, 'roughness'):
            m.roughness = nz['roughness']
        if 'lacunarity' in nz and hasattr(m, 'lacunarity'):
            m.lacunarity = nz['lacunarity']
        if nz.get('range'):
            m.use_restricted_range = True
            m.frame_start, m.frame_end = nz['range']
            m.blend_in, m.blend_out = nz.get('blend_io', (6, 6))
    return fc


def retime(n_frames, f0=None, f1=None):
    """Stretch the whole shot (every keyed channel in the scene, camera and light data included) from f0..f1
    to n_frames, keeping each curve's shape: handles scale with the keys, Noise scale scales too."""
    sc = bpy.context.scene
    f0 = F_START if f0 is None else f0
    f1 = F_END if f1 is None else f1
    k = (n_frames - 1) / float(f1 - f0)
    ids = [o for o in sc.objects if o.library is None]
    ids += [o.data for o in sc.objects if o.library is None and o.type in ('CAMERA', 'LIGHT') and o.data is not None]
    for o in sc.objects:                      # keyed shader values (glowing floor panels, emission strengths)
        if o.library is None:
            for s in getattr(o, 'material_slots', ()):
                m = s.material
                if m is not None and m.library is None and m.node_tree is not None:
                    ids.append(m.node_tree)
    if sc.world is not None and sc.world.library is None and sc.world.node_tree is not None:
        ids.append(sc.world.node_tree)
    done = set()
    for idd in ids:
        for fc in fcurves_of(idd):
            if fc.as_pointer() in done:
                continue
            done.add(fc.as_pointer())
            for p in fc.keyframe_points:
                p.co = (f0 + (p.co[0] - f0) * k, p.co[1])
                p.handle_left = (f0 + (p.handle_left[0] - f0) * k, p.handle_left[1])
                p.handle_right = (f0 + (p.handle_right[0] - f0) * k, p.handle_right[1])
            for m in fc.modifiers:
                if m.type == 'NOISE':
                    m.scale *= k
                if m.use_restricted_range:
                    fs, fe, bi, bo = m.frame_start, m.frame_end, m.blend_in, m.blend_out
                    m.frame_start = f0 + (fs - f0) * k
                    m.frame_end = f0 + (fe - f0) * k
                    m.blend_in, m.blend_out = bi * k, bo * k
            fc.update()
    sc.frame_start, sc.frame_end = f0, f0 + n_frames - 1
    return k


def blender_default_keys(id_data, path, index, pairs, deg=None, smoothing='CONT_ACCEL'):
    """Keys as the UI inserts them in 5.2 (Bezier, Auto Clamped, Continuous Acceleration smoothing)."""
    return anim(id_data, path, index, [K(f, v, ht='AUTO_CLAMPED') for f, v in pairs], deg=deg, smoothing=smoothing)


def lens_distance_driver(cam, k):
    """Dolly-zoom: CAM local x (distance) = k * focal length (keeps subject size constant)."""
    fc = cam.driver_add('location', 0)
    drv = fc.driver
    drv.type = 'SCRIPTED'
    v = drv.variables.new()
    v.name = 'lens'
    v.type = 'SINGLE_PROP'
    v.targets[0].id_type = 'CAMERA'
    v.targets[0].id = cam.data
    v.targets[0].data_path = 'lens'
    drv.expression = f'lens * {k:.6f}'
    return fc


def progress_driver(obj, path, index, expr, prog_obj):
    """Drive obj.path[index] from a 0..1 'p' custom property (animate p with any curve).
    index=None for single-value properties (lens, dof.focus_distance, energy)."""
    fc = obj.driver_add(path) if index is None else obj.driver_add(path, index)
    drv = fc.driver
    drv.type = 'SCRIPTED'
    v = drv.variables.new()
    v.name = 'p'
    v.type = 'SINGLE_PROP'
    v.targets[0].id_type = 'OBJECT'
    v.targets[0].id = prog_obj
    v.targets[0].data_path = '["p"]'
    drv.expression = expr
    return fc


# --------------------------------------------------------------------------- render
def render_setup(note='', res=(1280, 720), samples=16, motion_blur=True, look='AgX - Medium High Contrast'):
    sc = bpy.context.scene
    r = sc.render
    r.engine = 'BLENDER_EEVEE'
    ee = sc.eevee
    ee.taa_render_samples = samples
    for attr, val in (('use_raytracing', False), ('use_shadows', True), ('shadow_resolution_scale', 0.5),
                      ('use_fast_gi', False), ('motion_blur_steps', 1), ('use_overscan', True), ('overscan_size', 3.0)):
        if hasattr(ee, attr):
            try:
                setattr(ee, attr, val)
            except Exception:
                pass
    r.resolution_x, r.resolution_y = res
    r.resolution_percentage = 100
    r.fps, r.fps_base = FPS, 1.0
    sc.frame_start, sc.frame_end = F_START, F_END
    sc.frame_current = F_START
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
    r.use_stamp = True
    r.use_stamp_frame = True
    r.use_stamp_lens = True
    r.use_stamp_note = bool(note)
    r.stamp_note_text = note
    r.use_stamp_labels = True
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


def apply_look(look):
    """Render-look settings a shot asks for, e.g. dict(bokeh_max_size=160, world_haze=0.015, exposure=0.3).
    The review renders apply them; apply.shot only reports them, so a user's own render settings never change."""
    if not look:
        return
    sc = bpy.context.scene
    ee = sc.eevee
    for k, v in look.items():
        if k == 'exposure':
            sc.view_settings.exposure = v
        elif k == 'world_haze':
            w = bpy.data.worlds.get('STAGE_World')
            if w is None or not w.node_tree:
                continue
            nt = w.node_tree
            out = next(n for n in nt.nodes if n.type == 'OUTPUT_WORLD')
            vs = nt.nodes.new('ShaderNodeVolumeScatter')
            vs.location = (400, -220)
            vs.inputs['Density'].default_value = v
            if 'Anisotropy' in vs.inputs:
                vs.inputs['Anisotropy'].default_value = 0.35
            nt.links.new(vs.outputs[0], out.inputs['Volume'])
            for attr, val in (('volumetric_end', 90.0), ('volumetric_tile_size', '8'), ('volumetric_samples', 64),
                              ('use_volumetric_shadows', True), ('volumetric_shadow_samples', 16), ('volumetric_light_clamp', 0.0)):
                if hasattr(ee, attr):
                    try:
                        setattr(ee, attr, val)
                    except Exception:
                        pass
        elif hasattr(ee, k):
            setattr(ee, k, v)


def render_animation(out_mp4):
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


def save_blend(path, notes=''):
    if notes:
        t = bpy.data.texts.get('SHOT_NOTES') or bpy.data.texts.new('SHOT_NOTES')
        t.clear()
        t.write(notes)
    bpy.context.scene.frame_current = F_START
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=path, relative_remap=True, compress=True)


# --------------------------------------------------------------------------- export for the review page
def _owner_key(id_data):
    if isinstance(id_data, bpy.types.Camera):
        return 'CAM_Data'
    return id_data.name


def channel_dump(id_data, fc, step=0.25, names=None):
    path, idx = fc.data_path, fc.array_index
    owner = _owner_key(id_data)
    table = dict(CHANNEL_NAMES)
    table.update(EXTRA_NAMES)
    table.update(names or {})
    entry = table.get((owner, path, idx), (f'{owner}.{path}[{idx}]', ''))
    name, unit = entry[0], entry[1]
    fac = entry[2] if len(entry) > 2 else 1.0
    base = math.degrees if path in ROT_PATHS else (lambda x: x)
    conv = (lambda x: base(x) * fac)
    keys = []
    for p in fc.keyframe_points:
        keys.append(dict(f=round(p.co[0], 4), v=round(conv(p.co[1]), 6),
                         hl=[round(p.handle_left[0], 4), round(conv(p.handle_left[1]), 6)],
                         hr=[round(p.handle_right[0], 4), round(conv(p.handle_right[1]), 6)],
                         interp=p.interpolation, easing=p.easing, hlt=p.handle_left_type, hrt=p.handle_right_type,
                         back=round(p.back, 4)))
    samples = []
    t = F_START - 0.0
    while t <= F_END + 1e-6:
        samples.append([round(t, 3), round(conv(fc.evaluate(t)), 6)])
        t += step
    mods = []
    for m in fc.modifiers:
        d = dict(type=m.type)
        if m.type == 'CYCLES':
            d.update(before=m.mode_before, after=m.mode_after)
        if m.type == 'NOISE':
            d.update(scale=round(m.scale, 3), strength=round(conv(m.strength), 4), phase=round(m.phase, 3),
                     depth=m.depth, restricted=m.use_restricted_range)
        mods.append(d)
    return dict(owner=owner, path=path, index=idx, name=name, unit=unit, extrapolation=fc.extrapolation,
                smoothing=fc.auto_smoothing, keys=keys, samples=samples, modifiers=mods)


def export_shot(meta, path):
    sc = bpy.context.scene
    cam = sc.camera
    M = meta.pop('_M')
    names = meta.pop('_names', None)
    channels = []
    ids = [o for o in sc.objects if o.library is None] + [cam.data]
    for idd in ids:
        for fc in fcurves_of(idd):
            channels.append(channel_dump(idd, fc, names=names))
    drivers = []
    for idd in ids:
        ad = getattr(idd, 'animation_data', None)
        if ad:
            for d in ad.drivers:
                drivers.append(dict(owner=_owner_key(idd), path=d.data_path, index=d.array_index,
                                    expression=d.driver.expression))
    # measured camera motion, frame by frame (includes constraints, drivers, modifiers)
    corners = M.world_corners
    per = []
    for f in range(F_START - 1, F_END + 2):
        sc.frame_set(f)
        mw = cam.matrix_world
        pos = mw.translation.copy()
        fwd = (mw.to_3x3() @ Vector((0, 0, -1))).normalized()
        up = (mw.to_3x3() @ Vector((0, 1, 0))).normalized()
        xs, ys = [], []
        for c in corners:
            co = world_to_camera_view(sc, cam, c)
            xs.append(co.x); ys.append(co.y)
        tgt = sc.objects.get('CTRL_Target')
        tpos = tgt.matrix_world.translation.copy() if tgt else None
        per.append(dict(f=f, pos=pos, fwd=fwd, up=up, lens=cam.data.lens,
                        focus=cam.data.dof.focus_distance if cam.data.dof.use_dof else None,
                        size_w=max(xs) - min(xs), size_h=max(ys) - min(ys),
                        cx=(max(xs) + min(xs)) / 2, cy=(max(ys) + min(ys)) / 2,
                        tdist=(tpos - pos).length if tpos else None,
                        local=M.to_local(pos)))
    sc.frame_set(F_START)
    frames = []
    for i in range(1, len(per) - 1):
        a, b, c = per[i - 1], per[i], per[i + 1]
        speed = (c['pos'] - a['pos']).length / 2 * FPS
        ang = math.degrees(a['fwd'].angle(c['fwd'], 0.0)) / 2 * FPS
        roll = math.degrees(a['up'].angle(c['up'], 0.0)) / 2 * FPS
        zoom = (math.log(c['lens']) - math.log(a['lens'])) / 2 * FPS
        frames.append(dict(f=b['f'], x=round(b['local'].x, 4), y=round(b['local'].y, 4), z=round(b['local'].z, 4),
                           speed=round(speed, 4), ang=round(ang, 3), roll=round(roll, 3), lens=round(b['lens'], 3),
                           zoom=round(zoom, 4), focus=None if b['focus'] is None else round(b['focus'], 4),
                           size_w=round(b['size_w'], 4), size_h=round(b['size_h'], 4),
                           cx=round(b['cx'], 4), cy=round(b['cy'], 4),
                           tdist=None if b['tdist'] is None else round(b['tdist'], 4),
                           fx=round(M.F.dot(b['fwd']), 4), fy=round(M.Lv.dot(b['fwd']), 4)))
    meta.update(dict(kit=KIT_VERSION, fps=FPS, frame_start=F_START, frame_end=F_END,
                     machine=M.info(), channels=channels, drivers=drivers, frames=frames,
                     res=list((sc.render.resolution_x, sc.render.resolution_y))))
    with open(path, 'w') as f:
        json.dump(meta, f, separators=(',', ':'))
    return meta
