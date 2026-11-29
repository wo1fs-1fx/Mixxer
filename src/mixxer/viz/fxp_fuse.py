"""v42: Fusion Mixes - the user's favourite Mixxer presets with a Fusion's look inside them (the user, after the
Fusions page: "hey these look great- can u make a new batch of presets that mixes some of the new techniques with our
old presets?").

A mix is an old preset as it is (its Look, set, rig, layers ...: defaults.apply builds it) with one Fusion's own
material, from the Fusions' all-in-one file (never changed there), put on surfaces of that scene as windows on the
Fusion's world (apply(spec), the last step of defaults.apply):

  sleeve      the Ring Tunnel's sleeve (its Sleeve Material): the tunnel's wall a window
  layer:NAME  a visualizer's own material (the Core Bloom's core: the Halo inside the plasma)
  sky         a sphere round the camera, behind everything (the deep behind a tunnel)
  disc        a flat disc at a place, facing the camera (the Corona's dark sun)

A Fusion's material works its picture out from the camera: it reads the point it draws (Texture Coordinate Object),
the way to the camera (Geometry Incoming, turned into the object's space) and the camera's distance, so any surface
can carry it and shows the same world from wherever the camera is. A window says where that world is:

  anchor 'camera'  the world goes with Mixxer's camera, the camera standing in it where the Fusion's own camera stood
                   (fxp_fusion_views.json, by tests/tool_v42_fusion_views.py): the material reads the camera's space
                   (Texture Coordinate Camera, Incoming into camera space) through a Mapping from that camera to the
                   Fusion's card; push and shift move the camera in it (planar looks: nearer is bigger)
  anchor 'object'  the world is in the window object's own space, `scale` Fusion units to a metre, turned by `rot`,
                   moved by `offset`; the march starts at most `cap` Fusion units before the surface (as in its own
                   file: its light fades with the distance marched)

Its FX Drive comes with the material (its drivers' target), keyed from the song like an FX Playlist preset's
(fxplaylist.key_drive; rekeyed after a new song, played in live mode); `fall` speeds its flight (whole loops, so it
still loops); `gain` sets its light. Its four colours go on the scene (fxp_base ... fxp_accent: the material reads
them), a set of the eleven or the Fusion's own, and Preset Settings can change them. Everything a mix brings is tagged
mx_fuse and goes before the next set (clear(), from envs._reset_base); what it changed (the colours, the sleeve or a
layer's material, hidden layers) comes back. Nothing runs at render time: keys and plain drivers.
"""
import copy
import json
import math
import os

import bpy
from mathutils import Matrix, Vector

from . import fxplaylist as F

TAG = 'mx_fuse'
COLL = 'MX_FUSE'
VIEWS = os.path.join(F.DIR, 'fxp_fusion_views.json')
ARTIST = 'Fusion Mixes'
LIGHT = 'mx_fuse_gain'            # (the scene: Preset Settings' Fusion Light, x every window's own)
_VIEWS = {}


def views():
    if 'v' not in _VIEWS:
        try:
            with open(VIEWS) as f:
                _VIEWS['v'] = json.load(f)['views']
        except Exception as e:
            print('Mixxer Fusion Mixes: no views (%s)' % e)
            _VIEWS['v'] = {}
    return _VIEWS['v']


def current(scene=None):
    sc = scene or bpy.context.scene
    return sc.get(TAG, '')


def available(spec):
    fu = (spec or {}).get('fu', '')
    return bool(fu) and F.available(fu) and fu in views()


# ------------------------------------------------------------------------------------ bringing the material
def _tag(ids, key):
    for idb in ids:
        try:
            idb[TAG] = key
        except Exception:
            pass


def _host(sc):
    c = bpy.data.collections.get(COLL)
    if c is None:
        c = bpy.data.collections.new(COLL)
        c[TAG] = 'host'
    if c.name not in sc.collection.children:
        sc.collection.children.link(c)
    return c


def bring(fu, key):
    """The Fusion `fu`'s material, appended (with its node groups and its FX Drive), everything new tagged with the
    mix's key; the drive in MX_FUSE, its demo beat gone. -> (material, drive) or (None, None)."""
    e = F.entry(fu)
    v = views().get(fu)
    lib = F.lib_of(e)
    if e is None or v is None or not v.get('material') or not os.path.exists(lib):
        print('Mixxer Fusion Mixes: %s is not here (%s)' % (fu, lib))
        return None, None
    before = F._snapshot()
    with bpy.data.libraries.load(lib, link=False) as (src, dst):
        if v['material'] not in src.materials:
            print('Mixxer Fusion Mixes: no material %r in %s' % (v['material'], lib))
            return None, None
        dst.materials = [v['material']]
    mat = dst.materials[0]
    F._drop_library()
    new = F._new_ids(before)
    _tag(new, key)
    drive = next((i for i in new if isinstance(i, bpy.types.Object) and F.DRIVE_TAG in i.keys()), None)
    sc = bpy.context.scene
    host = _host(sc)
    if drive is not None:
        drive.animation_data_clear()
        if drive.name not in host.objects:
            host.objects.link(drive)
        F._extra_props(drive)
    gone = [i for i in F._new_ids(before) if isinstance(i, (bpy.types.Sound, bpy.types.Text)) or (
        isinstance(i, bpy.types.Action) and i.users == 0)]
    if gone:
        bpy.data.batch_remove(gone)
    mat.name = 'MX_Fuse_' + v['material'][3:]
    return mat, drive


# ------------------------------------------------------------------------------------ where its world is
def _links_from(t, sock):
    return [(l.to_node, l.to_socket) for l in list(sock.links)]


def _relink(t, old_sock, new_sock):
    for to_node, to_sock in _links_from(t, old_sock):
        t.links.new(new_sock, to_sock)


def _mapping(t, kind, loc, rot, scale, at):
    m = t.nodes.new('ShaderNodeMapping')
    m.vector_type = kind
    m.location = at
    m.label = 'MX Fuse ' + kind.title()
    m.name = 'MX Fuse ' + kind.title()
    if kind == 'POINT':
        m.inputs['Location'].default_value = loc
    m.inputs['Rotation'].default_value = rot
    m.inputs['Scale'].default_value = scale
    return m


def _decompose(M):
    loc, q, sca = M.decompose()
    return tuple(loc), tuple(q.to_euler('XYZ')), tuple(sca)


def camera_to_card(fu, push=0.0, shift=(0.0, 0.0), roll=0.0):
    """The matrix from the camera's own space to the Fusion card's space, its camera standing where the Fusion's did
    (moved `push` metres on toward what it looks at, `shift` across, turned `roll` degrees about its view)."""
    v = views()[fu]
    card = Matrix(v['card'])
    cam = Matrix(v['camera'])
    move = Matrix.Translation(Vector((shift[0], shift[1], -push))) @ Matrix.Rotation(math.radians(roll), 4, 'Z')
    return card.inverted() @ cam @ move


def aim(mat, fu, w):
    """Where the Fusion's world is for this window (the module's note): Mappings put in front of the material's
    own reading of the camera. -> what was done (a short line)."""
    t = mat.node_tree
    tcs = [n for n in t.nodes if n.type == 'TEX_COORD' and n.outputs['Object'].is_linked]
    vts = [n for n in t.nodes if n.type == 'VECT_TRANSFORM' and n.convert_from == 'WORLD' and n.convert_to == 'OBJECT']
    cds = [n for n in t.nodes if n.type == 'CAMERA' and n.outputs['View Distance'].is_linked]
    anchor = w.get('anchor', 'camera')
    if anchor == 'camera':
        M = camera_to_card(fu, w.get('push', 0.0), w.get('shift', (0.0, 0.0)), w.get('roll', 0.0))
        loc, rot, sca = _decompose(M)
        # (a shader's camera space looks down +Z - the camera object looks down -Z: its z turned round first)
        sca = (sca[0], sca[1], -sca[2])
        mv = None
        for vt in vts:
            vt.convert_to = 'CAMERA'
            mv = _mapping(t, 'VECTOR', (0, 0, 0), rot, sca, (vt.location.x + 160, vt.location.y))
            _relink(t, vt.outputs['Vector'], mv.outputs['Vector'])
            t.links.new(vt.outputs['Vector'], mv.inputs['Vector'])
        if w.get('plane') and mv is not None:
            # (a flat Fusion - Papercut, Cloisonne, Lacquer - draws its sheets behind the point it is given, on its
            # card: the point where the camera's line meets the card, and the camera's distance to it)
            x0, y0 = tcs[0].location if tcs else (0.0, 0.0)
            cz = M.translation.z
            sep = t.nodes.new('ShaderNodeSeparateXYZ')
            sep.location = (x0 + 160, y0 - 200)
            t.links.new(mv.outputs['Vector'], sep.inputs['Vector'])
            tt = t.nodes.new('ShaderNodeMath')
            tt.operation = 'DIVIDE'
            tt.name = tt.label = 'MX Fuse Reach'
            tt.location = (x0 + 320, y0 - 200)
            tt.inputs[0].default_value = cz
            t.links.new(sep.outputs['Z'], tt.inputs[1])
            sc_ = t.nodes.new('ShaderNodeVectorMath')
            sc_.operation = 'SCALE'
            sc_.location = (x0 + 480, y0 - 200)
            t.links.new(mv.outputs['Vector'], sc_.inputs[0])
            t.links.new(tt.outputs['Value'], sc_.inputs['Scale'])
            hit = t.nodes.new('ShaderNodeVectorMath')
            hit.operation = 'SUBTRACT'
            hit.name = hit.label = 'MX Fuse Hit'
            hit.location = (x0 + 640, y0 - 200)
            hit.inputs[0].default_value = tuple(M.translation)
            t.links.new(sc_.outputs['Vector'], hit.inputs[1])
            for tc in tcs:
                _relink(t, tc.outputs['Object'], hit.outputs['Vector'])
            for cd in cds:
                _relink(t, cd.outputs['View Distance'], tt.outputs['Value'])
            gt = t.nodes.new('ShaderNodeMath')     # (only where the line meets the card in front of the camera)
            gt.operation = 'GREATER_THAN'
            gt.name = gt.label = 'MX Fuse Front'
            gt.location = (x0 + 480, y0 - 360)
            t.links.new(tt.outputs['Value'], gt.inputs[0])
            gt.inputs[1].default_value = 0.0
            _times(mat, gt.outputs['Value'], 'Front Mask')
            return 'camera, on its card (%d, %d)' % (len(tcs), len(vts))
        for tc in tcs:
            mp = _mapping(t, 'POINT', loc, rot, sca, (tc.location.x + 160, tc.location.y))
            _relink(t, tc.outputs['Object'], mp.outputs['Vector'])
            t.links.new(tc.outputs['Camera'], mp.inputs['Vector'])
        return 'camera (%d, %d)' % (len(tcs), len(vts))
    s = float(w.get('scale', 1.0))
    rot = tuple(math.radians(a) for a in w.get('rot', (0.0, 0.0, 0.0)))
    off = tuple(w.get('offset', (0.0, 0.0, 0.0)))
    for tc in tcs:
        mp = _mapping(t, 'POINT', off, rot, (s, s, s), (tc.location.x + 160, tc.location.y))
        _relink(t, tc.outputs['Object'], mp.outputs['Vector'])
        t.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    for vt in vts:
        mv = _mapping(t, 'VECTOR', (0, 0, 0), rot, (s, s, s), (vt.location.x + 160, vt.location.y))
        _relink(t, vt.outputs['Vector'], mv.outputs['Vector'])
        t.links.new(vt.outputs['Vector'], mv.inputs['Vector'])
    cap = w.get('cap')
    if cap:
        for cd in cds:
            mn = t.nodes.new('ShaderNodeMath')
            mn.operation = 'MINIMUM'
            mn.name = mn.label = 'MX Fuse Cap'
            mn.location = (cd.location.x + 160, cd.location.y - 120)
            mn.inputs[1].default_value = float(cap) / max(s, 1e-6)
            _relink(t, cd.outputs['View Distance'], mn.outputs['Value'])
            t.links.new(cd.outputs['View Distance'], mn.inputs[0])
    return 'object x%.3g (%d, %d, cap %s)' % (s, len(tcs), len(vts), cap)


def gain_socket(mat):
    """The Strength of the Emission the material ends in (None if it ends otherwise)."""
    out = next((n for n in mat.node_tree.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None)
    src = out.inputs['Surface'].links[0].from_node if out is not None and out.inputs['Surface'].is_linked else None
    return src.inputs['Strength'] if src is not None and src.type == 'EMISSION' else None


def _gain_node(mat):
    """The window's light: a Value node (MX Fuse Gain) at the head of what the Emission's strength is made of."""
    t = mat.node_tree
    g = t.nodes.get('MX Fuse Gain')
    if g is not None:
        return g
    s = gain_socket(mat)
    if s is None:
        return None
    g = t.nodes.new('ShaderNodeValue')
    g.name = g.label = 'MX Fuse Gain'
    g.outputs[0].default_value = float(s.default_value)
    g.location = (s.node.location.x - 220, s.node.location.y - 160)
    t.links.new(g.outputs[0], s)
    return g


def _times(mat, sock, name):
    """The window's light times `sock` (a mask: the card in front, the sky above the horizon)."""
    s = gain_socket(mat)
    if s is None:
        return False
    _gain_node(mat)
    t = mat.node_tree
    prev = s.links[0].from_socket
    m = t.nodes.new('ShaderNodeMath')
    m.operation = 'MULTIPLY'
    m.name = m.label = 'MX Fuse ' + name
    m.location = (s.node.location.x - 200, s.node.location.y - 260)
    t.links.new(prev, m.inputs[0])
    t.links.new(sock, m.inputs[1])
    t.links.new(m.outputs[0], s)
    return True


def gain(mat, g, sc=None):
    """The window's light times g (and times the scene's mx_fuse_gain, Preset Settings' Fusion Light: a plain
    driver)."""
    n = _gain_node(mat)
    if n is None:
        return False
    n.outputs[0].default_value = float(g)
    if sc is not None:
        fc = n.outputs[0].driver_add('default_value')
        fc.driver.type = 'SCRIPTED'
        v = fc.driver.variables.new()
        v.name = 'k'
        v.type = 'SINGLE_PROP'
        v.targets[0].id_type = 'SCENE'
        v.targets[0].id = sc
        v.targets[0].data_path = '["%s"]' % LIGHT
        fc.driver.expression = '%.4g*k' % float(g)
        for m in list(fc.modifiers):
            fc.modifiers.remove(m)
    return True


def horizon(mat, soft=0.08, lift=0.0):
    """Only the sky above the horizon (the world's up, wherever the camera looks): faded over `soft`."""
    t = mat.node_tree
    geo = t.nodes.new('ShaderNodeNewGeometry')
    geo.location = (-900, -900)
    sep = t.nodes.new('ShaderNodeSeparateXYZ')
    sep.location = (-720, -900)
    t.links.new(geo.outputs['Incoming'], sep.inputs['Vector'])
    mr = t.nodes.new('ShaderNodeMapRange')
    mr.interpolation_type = 'SMOOTHSTEP'
    mr.name = mr.label = 'MX Fuse Horizon'
    mr.location = (-540, -900)
    t.links.new(sep.outputs['Z'], mr.inputs['Value'])
    mr.inputs['From Min'].default_value = -lift + soft      # (the view ray is minus Incoming: up when Incoming.z < 0)
    mr.inputs['From Max'].default_value = -lift - soft
    return _times(mat, mr.outputs['Result'], 'Above')


def fall(mat, k):
    """Its flight k times as fast: the driven Fall (phase/4, wrapped) goes round k times a loop."""
    ad = mat.node_tree.animation_data
    n = 0
    for fc in (ad.drivers if ad is not None else []):
        ex = fc.driver.expression.replace(' ', '')
        if ex == 'phase/4-floor(phase/4)':
            fc.driver.expression = '%d*phase/4 - floor(%d*phase/4)' % (k, k)
            n += 1
    return n


# ------------------------------------------------------------------------------------ the windows
def _sphere(name, radius, center, key, segs=48, rings=24, inward=True):
    import bmesh
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=radius)
    if inward:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bmesh.ops.translate(bm, verts=bm.verts, vec=Vector(center))
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me[TAG] = key
    return me


def _disc(name, radius, key, segs=96):
    import bmesh
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_circle(bm, cap_ends=True, segments=segs, radius=radius)
    bm.to_mesh(me)
    bm.free()
    me[TAG] = key
    return me


def _obj(name, me, key, host):
    o = bpy.data.objects.new(name, me)
    o[TAG] = key
    host.objects.link(o)
    o.visible_shadow = False
    for a in ('visible_diffuse', 'visible_glossy', 'visible_transmission', 'visible_volume_scatter'):
        if hasattr(o, a):
            setattr(o, a, False)
    for a in ('hide_probe_volume', 'hide_probe_sphere', 'hide_probe_plane'):
        if hasattr(o, a):
            setattr(o, a, True)
    return o


def _layers_named(name):
    from . import layers
    return [o for o in layers.layer_objects() if o.name[3:].split('.')[0] == name or o.name == name]


def _put(sc, key, w, mat, st):
    """The window `w` with the material on: -> a line saying where."""
    from . import layers
    on = w.get('on', 'sky')
    host = _host(sc)
    cam = bpy.data.objects.get('CAM_Mixxer') or sc.camera
    if on == 'sleeve':
        n = 0
        for o in layers.layer_objects():
            m = layers.viz_mod(o)
            try:
                old = layers.get_input(m, 'Sleeve Material') if m else None
                own = layers.get_input(m, 'Sleeve Surface') if m else None
            except Exception:
                continue
            st.setdefault('sleeve', []).append([o.name, old.name if old is not None else None, float(own)])
            layers.set_input(m, 'Sleeve Material', mat)
            layers.set_input(m, 'Sleeve Surface', 1.0)
            n += 1
        return 'the sleeve of %d' % n
    if on.startswith('layer:'):
        n = 0
        for o in _layers_named(on[6:]):
            m = layers.viz_mod(o)
            old = layers.get_input(m, 'Material') if m else None
            if m is None:
                continue
            st.setdefault('material', []).append([o.name, old.name if old is not None else None])
            layers.set_input(m, 'Material', mat)
            n += 1
        return '%s (%d)' % (on, n)
    if on == 'sky':
        r = float(w.get('radius', 400.0))
        me = _sphere('MX_Fuse_Sky', r, (0.0, 0.0, 0.0), key)
        o = _obj('MX_Fuse_Sky', me, key, host)
        if cam is not None:
            o.parent = cam
            o.matrix_parent_inverse = Matrix.Identity(4)
        o.data.materials.append(mat)
        return 'a sky round the camera (%g m)' % r
    if on in ('disc', 'ball'):
        r = float(w.get('radius', 1.0))
        me = _disc('MX_Fuse_Disc', r, key) if on == 'disc' else _sphere('MX_Fuse_Ball', r, (0.0, 0.0, 0.0), key,
                                                                           inward=False)
        o = _obj('MX_Fuse_' + on.title(), me, key, host)
        o.location = w.get('loc', (0.0, 0.0, 0.0))
        if on == 'disc' and cam is not None:
            c = o.constraints.new('TRACK_TO')
            c.target = cam
            c.track_axis = 'TRACK_Z'
            c.up_axis = 'UP_Y'
        o.data.materials.append(mat)
        return 'a %s at %s (%g m)' % (on, tuple(round(x, 2) for x in o.location), r)
    return 'nothing (%s)' % on


def _palette(sc, fu, pal, st):
    """The Fusion's four colours on the scene: a set of the eleven (fxplaylist.PALETTES), (base, main, hot, accent),
    or None for the Fusion's own."""
    st['palette'] = {k: (F._plain(sc[k]) if k in sc.keys() else None) for k in F.PALETTE}
    e = F.entry(fu) or {}
    own_name = str(e.get('palette') or '').title()
    own = F.PALETTES.get(own_name)
    if isinstance(pal, str):
        cols, name = F.PALETTES.get(pal.title(), own), pal.title()
    elif pal:
        cols, name = tuple(tuple(c) for c in pal), ''
    else:
        cols, name = own, own_name
    if cols is None:
        return
    for (r, _l), c in zip(F.ROLES, cols):
        sc['fxp_' + r] = list(c)
    sc['fxp_palette'] = name.upper()
    sc['mx_fxp_own'] = json.dumps(dict({r: list(c) for (r, _l), c in zip(F.ROLES, cols)}, name=name))
    F._colour_props(sc)


def apply(spec, key, scene=None):
    """The mix `key`'s Fusion part (spec: {'fu', 'palette', 'fall', 'gain', 'windows': [...], 'hide': [...]}) on the
    old preset defaults.apply has just built. -> notes, or None if the Fusion is not here."""
    sc = scene or bpy.context.scene
    fu = spec.get('fu', '')
    if not available(spec):
        print('Mixxer Fusion Mixes: %s needs %s, which is not here' % (key, fu))
        return None
    st = {'key': key, 'fu': fu}
    notes = []
    wins = spec.get('windows') or [{'on': 'sky'}]
    drive = None
    for w in wins:
        mat, d = bring(fu, key)
        if mat is None:
            continue
        if drive is None:
            drive = d
        elif d is not None:                     # (one FX Drive for the mix: the others' drivers read the first)
            from . import fxp_edits
            fxp_edits._point([mat.node_tree], drive)
            bpy.data.objects.remove(d)
        notes.append(aim(mat, fu, w))
        gain(mat, w.get('gain', spec.get('gain', 1.0)), sc)
        if spec.get('fall', 1) != 1:
            fall(mat, int(spec['fall']))
        if w.get('horizon') is not None:
            horizon(mat, *w['horizon'])
        mat.surface_render_method = w.get('method', mat.surface_render_method)
        notes.append(_put(sc, key, w, mat, st))
    for name in spec.get('hide') or []:         # (an old piece the window takes the place of)
        for o in _layers_named(name):
            st.setdefault('hidden', []).append(o.name)
            o.hide_render = o.hide_viewport = True
    _palette(sc, fu, spec.get('palette'), st)
    sc[LIGHT] = 1.0
    try:
        sc.id_properties_ui(LIGHT).update(min=0.0, max=4.0, soft_min=0.0, soft_max=3.0,
                                          description='The Fusion\'s light in this mix (1: as made)')
    except Exception:
        pass
    sc[TAG] = key
    st['keyed'] = F.key_drive(drive, sc) if drive is not None else 0
    st['notes'] = notes
    sc['mx_fuse_before'] = json.dumps(st)
    sc.update_tag()
    return notes


def clear(scene=None):
    """Before every set (envs._reset_base): everything a mix brought goes, and what it changed comes back."""
    from . import layers
    sc = scene or bpy.context.scene
    raw = sc.get('mx_fuse_before')
    tagged = [i for nm in F.ID_COLLS if nm != 'scenes' for i in (getattr(bpy.data, nm, None) or []) if i.get(TAG)]
    if not raw and not tagged:
        return False
    st = json.loads(raw) if raw else {}
    for oname, old, own in st.get('sleeve') or []:
        o = bpy.data.objects.get(oname)
        m = layers.viz_mod(o) if o is not None else None
        if m is not None:
            try:
                layers.set_input(m, 'Sleeve Material', bpy.data.materials.get(old) if old else None)
                layers.set_input(m, 'Sleeve Surface', float(own))
            except Exception:
                pass
    for oname, old in st.get('material') or []:
        o = bpy.data.objects.get(oname)
        m = layers.viz_mod(o) if o is not None else None
        if m is not None and old:
            try:
                layers.set_input(m, 'Material', bpy.data.materials.get(old))
            except Exception:
                pass
    for oname in st.get('hidden') or []:
        o = bpy.data.objects.get(oname)
        if o is not None:
            o.hide_render = o.hide_viewport = False
    for k, v in (st.get('palette') or {}).items():
        if v is None:
            if k in sc.keys():
                del sc[k]
        else:
            sc[k] = v
    if tagged:
        bpy.data.batch_remove(tagged)
    for k in (TAG, 'mx_fuse_before', LIGHT):
        if k in sc.keys():
            del sc[k]
    if not sc.get(F.TAG) and 'mx_fxp_own' in sc.keys():
        del sc['mx_fxp_own']
    return True


def drive_object(scene=None):
    sc = scene or bpy.context.scene
    return next((o for o in sc.objects if F.DRIVE_TAG in o.keys() and o.get(TAG)), None)


WHERE = {'sleeve': 'on the tunnel\'s wall', 'sky': 'all round, behind it', 'disc': 'in its middle', 'ball': 'in its middle'}


def draw_settings(L, context):
    """Preset Settings for a Fusion Mix (adjust.draw, above the old preset's own): which Fusion is in it and where,
    its four colours and the eleven sets, its light."""
    sc = context.scene
    raw = sc.get('mx_fuse_before')
    st = json.loads(raw) if raw else {}
    e = F.entry(st.get('fu', '')) or {}
    from .. import defaults
    spec = (defaults.PRESETS.get(sc.get(TAG, '')) or (None,) * 5)[4] or {}
    base = (spec.get('fuse') or {}).get('base', '')
    bl = defaults.PRESETS[base][0] if base in defaults.PRESETS else ''
    on = ((spec.get('fuse') or {}).get('windows') or [{}])[0].get('on', 'sky')
    where = WHERE.get(on, 'in its core' if on.startswith('layer:') else '')
    L.label(text='%s\'s world %s%s' % (e.get('name', '?'), where, (', in %s' % bl) if bl else ''), icon='LINKED')
    if F.has_palette(sc):
        col = L.column(align=True)
        row = col.row(align=True)
        for r, lab in F.ROLES:
            c = row.column(align=True)
            c.label(text=lab)
            c.prop(sc, '["fxp_%s"]' % r, text='')
        g = L.grid_flow(row_major=True, columns=4, even_columns=True, align=True)
        g.operator('mixxer.fxp_palette', text='Its Own', icon='LOOP_BACK').name = ''
        for nm in F.PALETTES:
            g.operator('mixxer.fxp_palette', text=nm,
                       depress=(str(sc.get('fxp_palette', '')).lower() == nm.lower())).name = nm
    if LIGHT in sc.keys():
        L.prop(sc, '["%s"]' % LIGHT, text='Fusion Light', slider=True)


# ------------------------------------------------------------------------------------ the batch (round 14)
# The favourites (the user's marks over the rounds: Ring Corners "the gold standard", Hyperspace Storm "11/10",
# Isoline Canyon "another gold standard", Data Wisp "amazing work", Corona Burst "sick", HUD Tunnel Open "i love it",
# Core Ring) with the Fusions marked "looks awesome" (Veil, Nautilus, Halo, Lacquer, Membrane, Papercut, Cloisonne)
# and three others that fit (Blocks, Leadlight, Sierra); and three Fusions made of geometry (Jacquard, Azulejo,
# Rosette, "looks awesome" all three) through the old presets' Visual FX the user asked for again and again: the blue
# CRT, the Instant Dither, wo1fs' kaleidoscope.
#   (key, name, icon, the preset it is made from, its Fusion part or None, what it changes of that preset, desc)
_GOLD = {'*': {'MX Accent': '#ffae3d', 'MX Hot': '#fff1cf'}}
MIXES = [
    ('MIX_VEILCORNERS', 'Veil Corners', 'MESH_PLANE', 'DK_RINGCORNERS',
     {'fu': 'fu_veil', 'gain': 1.4, 'fall': 3, 'windows': [{'on': 'sleeve', 'anchor': 'camera'}]}, {},
     'Ring Corners with Veil in its walls: the tunnel of rings whipping round its 90-degree corner on the first beat '
     'of every bar, and through the black sleeve behind the rings Veil\'s veils of light flowing at you three times '
     'as fast as in Veil, its spectrum bands crossing them, every beat a flash running on ahead'),
    # (v43, round 15 on Blocks Corners: "could we not have the tunnel take the turns and have the tunnel walls be a
    # lot larger so we can see the rest of the blocks": straight, three times as wide, the rings three times as far
    # apart so as many of them stand between you and the halls)
    ('MIX_BLOCKSCORNERS', 'Blocks Corners', 'MESH_CUBE', 'DK_RINGCORNERS',
     {'fu': 'fu_blocks', 'palette': 'Ice', 'gain': 0.8, 'fall': 2, 'windows': [{'on': 'sleeve', 'anchor': 'camera'}]},
     {'layers': {'Speed (rings per beat)': 12.0, 'Corners': 0.0, 'Corner Every (beats)': 0.0, 'Sleeve': 1.0,
                 'Bass Sway': 0.0, 'Fade (m)': 60.0, 'Ease': 1.0, 'Radius': 9.0, 'Spacing': 0.45, 'Points': 192,
                 'Thickness': 0.024}},
     'Ring Corners\' tunnel straight and three times as wide, opening onto Blocks\' halls: behind the rings the wall '
     'opens onto halls built of little cubes, one in seven a lamp lit by its band of the spectrum, flown through '
     'twice as fast as in Blocks, in ice blue, every kick and snare a bright ring born at the front'),
    ('MIX_NAUTILUSSTORM', 'Nautilus Storm', 'LIGHT', 'DK_HYPERSTORM',
     {'fu': 'fu_nautilus', 'gain': 1.0, 'windows': [{'on': 'sky', 'anchor': 'camera'}]}, {},
     'Hyperspace Storm falling down Nautilus\' well: the storm\'s light-speed streaks and its bolts on the kick over '
     'a spiral stair of coloured glass winding down for ever, each turn the same stair at half the size, every pane '
     'lit by its band, every beat a flash sent away down the well'),
    ('MIX_HALOSTORM', 'Halo Storm', 'LIGHT_SUN', 'DK_HYPERSTORM',
     {'fu': 'fu_halo', 'gain': 2.0, 'windows': [{'on': 'sky', 'anchor': 'camera', 'push': 6.0}]}, {},
     'Hyperspace Storm inside Halo: the storm\'s streaks rushing through shells of gold and teal threads - Hopf\'s '
     'eight tori turning through the fourth dimension round you, each shell a band of the spectrum, every beat running '
     'out through them'),
    ('MIX_LEADCORONA', 'Leadlight Corona', 'SEQ_CHROMA_SCOPE', 'IM_CORONABURST',
     {'fu': 'fu_leadlight', 'gain': 1.0,
      'windows': [{'on': 'disc', 'anchor': 'object', 'loc': (0.0, 0.35, 0.4), 'radius': 2.0, 'scale': 3.0,
                   'cap': 8.0}]},
     {'mat': {'*': {'MX Accent': '#ffc56b', 'MX Hot': '#fff6e3'}}},
     'Corona Burst round a rose window: the wisps in pale gold thrown off a round window of leaded glass - Leadlight\'s '
     'floor and ceiling of glass rosettes flown over toward the line of light where they meet, lit from behind, '
     'brightening on the beat'),
    ('MIX_MEMBRANEWISP', 'Membrane Wisp', 'STROKE', 'DK_DATAWISP',
     {'fu': 'fu_membrane', 'gain': 1.0, 'windows': [{'on': 'sky', 'anchor': 'camera'}]}, {},
     'Data Wisp in Membrane\'s rooms: the hair-thin fibres of light swaying round their core, thrown out on every hit, '
     'in a chamber of soap film - its walls in bands of thin-film colour, the lows opening the necks ahead, every '
     'beat a flash sent away down it'),
    ('MIX_PAPERCUTHUD', 'Papercut HUD', 'MESH_CIRCLE', 'DK_HUDOPEN',
     {'fu': 'fu_papercut', 'palette': 'Ice', 'gain': 1.0,
      'windows': [{'on': 'disc', 'anchor': 'object', 'loc': (0.0, 45.0, 0.4), 'radius': 12.0, 'scale': 1.0,
                   'cap': 6.0}]},
     {},
     'HUD Tunnel Open flying at Papercut: the walls of HUD light with a round hole in each coming at you, and at the '
     'end of the tunnel a round window onto Papercut\'s sheets of paper, holes in holes, falling away in ice blue'),
    ('MIX_JACQUARDCRT', 'Jacquard CRT', 'MESH_CYLINDER', 'FXP_FU_JACQUARD', None, {'vfx': 'CRT_BLUE'},
     'Jacquard on the blue CRT: the woven tunnel flown down for ever, its damask figures lifting ring by ring, on a '
     'curved blue tube with its scan lines and glow'),
    ('MIX_AZULEJODITHER', 'Azulejo Dither', 'MESH_GRID', 'FXP_FU_AZULEJO', None, {'vfx': 'IDITHER_ICE'},
     'Azulejo through the Instant Dither: the slab of painted tiles burning away layer by layer, dithered in one icy '
     'blue in 3-pixel blocks'),
    ('MIX_ROSETTEKALEIDO', 'Rosette Kaleido', 'MOD_MIRROR', 'FXP_FU_ROSETTE', None, {'vfx': 'WOLFS_KALEIDO'},
     'Rosette folded by wo1fs\' kaleidoscope: the star tiles tumbling between their mirrors, cut into eight wedges '
     'round the centre that snap round on the snare, in their cold near-mono teal-grey'),
]


def register_presets(preset):
    """The batch as Mixxer presets (group Fusion Mixes, last): each one the preset it is made from, copied, with its
    changes and its Fusion part (spec['fuse']), of that preset's gallery kind."""
    from .. import defaults, kinds
    for key, name, icon, base, fuse, over, desc in MIXES:
        if base not in defaults.PRESETS:
            continue
        if fuse and not (F.entry(fuse['fu']) and F.available(fuse['fu'])):
            continue                        # (the FX Playlist package is not here, as in a public copy)
        spec = copy.deepcopy(defaults.PRESETS[base][4])
        spec.update(copy.deepcopy(over))
        if fuse:
            spec['fuse'] = dict(copy.deepcopy(fuse), base=base)
        spec['mix_of'] = base
        spec['kind'] = kinds.preset_kind(base)
        preset(key, name, ARTIST, icon, desc, **spec)
