"""The Lights track's lights in Blender: the Beat Lights rigs fitted round the subject (layout.py), in a collection
MX_Lights under MX_Stage, lights named L_Lights_<Rig>_<nn>. Only the rigs some block uses exist; a rig nobody uses
goes, with its light data and actions.

  fixed rigs     RING, RING_HAZE, TUBES, BULBS at base + Rz(heading) @ fit(p)
  turning rigs   WASH, KEY, ROW, SIDES, STROBE, BLINDER, LIGHTNING, SPECIAL: children of the empty MX_Lights_Pivot
                 at the subject's floor centre, built at cam_az = 0; the pivot turns to heading + the camera's angle
                 on big hits and beats (build.py keys it), so screen left stays screen left on a moving camera
  bars (L21)     eight visible emissive bars, each with a thin area light facing the subject, children of the empty
                 MX_Lights_Bars, turned once per block to stand behind the subject from the camera

Every light: soft falloff, volume_factor 0.12 and specular_factor 0.5 like Mixxer's ring (out of the fog in front of
the lens, mostly out of a wet floor), except the hazy ring (L23 lights the fog on purpose: volume_factor 1.0); a
custom distance (layout.cutoff), so a dim level never shrinks a light's reach (build.py keys it to 0 while the light is
off: EEVEE skips it then); shadow pixels no smaller than 10 cm (layout.shadow_limit: EEVEE's shadow pool holds a
stretch with many lights lit, which at Blender's 1 mm it can't); o['mx_E'] its full power, read by its driver. SPECIAL
lights the subject only (light linking).
"""
import bpy
from mathutils import Matrix, Vector

from . import layout as LY

COLL = 'MX_Lights'
PIVOT = 'MX_Lights_Pivot'
BARS = 'MX_Lights_Bars'
LINK = 'MX_Lights_Link'
PREFIX = 'L_Lights_'


# ====================================================================================== the collection
def collection():
    return bpy.data.collections.get(COLL)


def _coll(scene):
    c = bpy.data.collections.get(COLL)
    if c is None:
        c = bpy.data.collections.new(COLL)
        c['mixxer'] = 1
    if c.name not in {x.name for x in scene.collection.children_recursive}:
        stage = bpy.data.collections.get('MX_Stage')
        (stage.children if stage is not None and stage.name in {x.name for x in scene.collection.children_recursive}
         else scene.collection.children).link(c)
    return c


def objects():
    """The lights' objects (lights, the pivots, L21's bars)."""
    c = collection()
    return list(c.all_objects) if c is not None else []


def lights_of(rig):
    """The light objects of a rig, in order."""
    pre = PREFIX + LY.NAMES[rig] + '_'
    return sorted((o for o in objects() if o.type == 'LIGHT' and o.name.startswith(pre) and
                   o.name[len(pre):].isdigit()), key=lambda o: o.name)


# ====================================================================================== removing
def _drop(o):
    data = o.data
    acts = [o.animation_data.action if o.animation_data else None,
            data.animation_data.action if data is not None and getattr(data, 'animation_data', None) else None]
    mats = list(getattr(data, 'materials', [])) if isinstance(data, bpy.types.Mesh) else []
    bpy.data.objects.remove(o)
    if data is not None and data.users == 0:
        if isinstance(data, bpy.types.Light):
            bpy.data.lights.remove(data)
        elif isinstance(data, bpy.types.Mesh):
            bpy.data.meshes.remove(data)
    for m in mats:
        if m is not None and m.users == 0:
            a = m.node_tree.animation_data.action if m.node_tree and m.node_tree.animation_data else None
            bpy.data.materials.remove(m)
            acts.append(a)
    for a in acts:
        if a is not None and a.users == 0:
            bpy.data.actions.remove(a)


def drop_rig(rig):
    pre = PREFIX + LY.NAMES[rig] + '_'
    for o in [o for o in objects() if o.name.startswith(pre)]:
        _drop(o)


def remove_all(scene=None):
    """Every light of the Lights track goes: the lights, the pivots, the bars, their data, keys and drivers."""
    c = collection()
    n = 0
    if c is not None:
        for o in sorted(c.all_objects, key=lambda o: -len(o.children)):
            if o.name in bpy.data.objects:
                _drop(o)
                n += 1
        bpy.data.collections.remove(c)
    lk = bpy.data.collections.get(LINK)
    if lk is not None and lk.users <= 1:
        bpy.data.collections.remove(lk)
    return n


# ====================================================================================== making the rigs
def _aim(o, pos, aim, along=None):
    """Lights shine down their local -Z: point o (at pos) at aim; along: the long side (local X) along it."""
    z = (pos - aim)
    z = z.normalized() if z.length > 1e-6 else Vector((0.0, 0.0, 1.0))
    if along is None:
        o.rotation_euler = (-z).to_track_quat('-Z', 'Y').to_euler()
        return
    x = along - z * along.dot(z)
    if x.length < 1e-4:
        x = Vector((0.0, 1.0, 0.0)) - z * z.y
    x.normalize()
    y = z.cross(x)
    o.rotation_euler = Matrix((x, y, z)).transposed().to_euler()


def _empty(scene, name, base, heading):
    o = bpy.data.objects.get(name)
    if o is None or o.type != 'EMPTY':
        o = bpy.data.objects.new(name, None)
        o.empty_display_type = 'PLAIN_AXES'
        o.empty_display_size = 0.05
        _coll(scene).objects.link(o)
        o['mixxer'] = 1
    o.hide_select = True
    o.hide_viewport = False
    o.location = Vector(base)
    if not (o.animation_data and o.animation_data.action):
        o.rotation_euler = (0.0, 0.0, heading)
    return o


def pivot(scene, base, heading):
    return _empty(scene, PIVOT, base, heading)


def bars_pivot(scene, base, heading):
    return _empty(scene, BARS, base, heading)


def _light(scene, d):
    name = d['name']
    kind = 'AREA' if d['type'] in ('AREA', 'BAR') else d['type']
    o = bpy.data.objects.get(name)
    if o is not None and (o.type != 'LIGHT' or o.data.type != kind):
        _drop(o)
        o = None
    if o is None:
        ld = bpy.data.lights.new(name, kind)
        o = bpy.data.objects.new(name, ld)
        _coll(scene).objects.link(o)
        o['mixxer'] = 1
    o.hide_select = True
    return o


def _settings(ld, d, size):
    rig = d['rig']
    ld.color = d.get('color', (1.0, 0.98, 0.95))
    if ld.type == 'AREA':
        if d['type'] == 'BAR':
            ld.shape = 'RECTANGLE'
            ld.size, ld.size_y = 0.12 * LY.k_of(size), 0.92 * d['height']
        else:
            ld.shape = d['shape']
            ld.size = d['size'][0]
            if d['shape'] in ('RECTANGLE', 'ELLIPSE'):
                ld.size_y = d['size'][1]
    elif ld.type == 'POINT':
        ld.shadow_soft_size = d.get('radius', 0.04)
    elif ld.type == 'SPOT':
        import math
        ld.spot_size = math.radians(d.get('spot', 35.0))
        ld.spot_blend = d.get('blend', 1.0)
        ld.shadow_soft_size = d.get('radius', 0.15)
        ld.show_cone = False
    ld.volume_factor = 1.0 if rig == 'RING_HAZE' else 0.12
    ld.specular_factor = 0.5
    for attr, val in (('use_soft_falloff', True), ('use_custom_distance', True), ('cutoff_distance', LY.cutoff(size)),
                      ('shadow_maximum_resolution', LY.shadow_limit(size))):
        try:
            setattr(ld, attr, val)
        except Exception:
            pass


def _bar_mesh(scene, d, parent):
    """L21's visible bar: an emissive box (its glow driven like the lights), behind its thin light."""
    name = d['name'] + '_Mesh'
    o = bpy.data.objects.get(name)
    if o is None or o.type != 'MESH':
        if o is not None:
            _drop(o)
        me = bpy.data.meshes.new(name)
        o = bpy.data.objects.new(name, me)
        _coll(scene).objects.link(o)
        o['mixxer'] = 1
        mat = bpy.data.materials.new(d['name'] + '_Glow')
        mat.use_nodes = True
        nt = mat.node_tree
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        out = nt.nodes.new('ShaderNodeOutputMaterial')
        em = nt.nodes.new('ShaderNodeEmission')
        em.name = 'Emission'
        em.inputs['Color'].default_value = (1.0, 0.98, 0.95, 1.0)
        em.inputs['Strength'].default_value = 0.0
        nt.links.new(em.outputs[0], out.inputs['Surface'])
        me.materials.append(mat)
    me = o.data
    t, h = d['thick'] / 2.0, d['height'] / 2.0
    vs = [(x, y, z) for x in (-t, t) for y in (-t, t) for z in (-h, h)]
    fs = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me.clear_geometry()
    me.from_pydata(vs, [], fs)
    me.update()
    o.parent = parent
    o.matrix_parent_inverse = Matrix.Identity(4)
    o.location = Vector(d['pos'])
    o.rotation_euler = (0.0, 0.0, 0.0)
    o.hide_select = True
    o['mx_Em'] = LY.bar_emission(None)
    return o


def _link_collection(scene):
    """The subject only, for SPECIAL (light linking): the collections its objects sit in."""
    try:
        from .. import sectioncams as SCM
        objs, _ob = SCM._subject_objects(scene)
    except Exception:
        return None
    rc = bpy.data.collections.get(LINK) or bpy.data.collections.new(LINK)
    want = []
    for o in objs:
        for c in o.users_collection:
            if c.name not in want and c != scene.collection and c.name not in (COLL, LINK):
                want.append(c.name)
    for c in list(rc.children):
        if c.name not in want:
            rc.children.unlink(c)
    for nm in want:
        c = bpy.data.collections.get(nm)
        if c is not None and c.name not in rc.children:
            try:
                rc.children.link(c)
            except Exception:
                pass
    return rc if len(rc.children) else None


def ensure(scene, used, base, heading, size):
    """The rigs some block uses (made, moved or scaled to the subject), the others gone.
    -> {rig: [light object]} (BARS: their lights; their meshes hang under MX_Lights_Bars beside them)."""
    lay = LY.rigs(size)
    R = Matrix.Rotation(heading, 3, 'Z')
    F = R @ Vector((1.0, 0.0, 0.0))
    base = Vector(base)
    out = {}
    for rig in LY.NAMES:
        if rig not in used:
            drop_rig(rig)
    piv = pivot(scene, base, heading) if any(r in used for r in LY.TURNING) else None
    if piv is None and bpy.data.objects.get(PIVOT) is not None:
        _drop(bpy.data.objects[PIVOT])
    bp = bars_pivot(scene, base, heading) if 'BARS' in used else None
    if bp is None and bpy.data.objects.get(BARS) is not None:
        _drop(bpy.data.objects[BARS])
    link = None
    for rig in LY.NAMES:
        if rig not in used:
            continue
        objs = []
        for d in lay[rig]:
            o = _light(scene, d)
            _settings(o.data, d, size)
            p, q = Vector(d['pos']), Vector(d.get('aim', d['pos']))
            if rig in LY.FIXED:
                o.parent = None
                pos, aim = base + R @ p, base + R @ q
                o.location = pos
                _aim(o, pos, aim, along=F if d.get('along') else None)
            elif rig in LY.TURNING:
                o.parent = piv
                o.matrix_parent_inverse = Matrix.Identity(4)
                o.location = p
                _aim(o, p, q)
            else:                                            # BARS: a thin light in front of its glowing bar
                mesh = _bar_mesh(scene, d, bp)
                to_m = Vector((q.x - p.x, q.y - p.y, 0.0))
                lp = p + 0.15 * LY.k_of(size) * (to_m.normalized() if to_m.length > 1e-6 else Vector((1, 0, 0)))
                o.parent = bp
                o.matrix_parent_inverse = Matrix.Identity(4)
                o.location = lp
                _aim(o, lp, Vector((q.x, q.y, lp.z)))
                o['mx_bar_mesh'] = mesh.name
            if rig == 'SPECIAL':
                if link is None:
                    link = _link_collection(scene)
                try:
                    o.light_linking.receiver_collection = link
                except Exception:
                    pass
            o['mx_E'] = float(d['E'])
            o['mx_rig'] = rig
            o['mx_i'] = int(d['i'])
            if 'mx_lev' not in o.keys():
                o['mx_lev'] = 0.0
            objs.append(o)
        # a rig that had more lights before (a newer review) loses the extra ones
        pre = PREFIX + LY.NAMES[rig] + '_'
        keep = {o.name for o in objs} | {o.name + '_Mesh' for o in objs}
        for o in [o for o in objects() if o.name.startswith(pre) and o.name not in keep]:
            _drop(o)
        out[rig] = objs
    return out
