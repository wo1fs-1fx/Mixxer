"""v40: the FX Playlist presets as the user's notes on the review page asked (round 13), and the combos.

fxplaylist.build brings a preset in from the package's file; then apply(key, ...) changes the copies it brought (never
the package's file):

  Circuit Pulse  "the circular emitting light isnt my favorite can u sync it up with the different path ways": the
                 ring from the middle goes; on every beat half of the traces (in turn) light up, a pulse running
                 the whole trace from its pad within the beat (fast, then slowing)
  Flip Wall      "instead of the white light emitting on beat, can the cubes change colors on beat": every beat each
                 tile takes the next of the preset's colours (the pattern moves round the palette); the beat's white
                 ring and the sparks' white mostly gone
  Speaker Build  "can u have it explode on drum kicks": a strong kick blows it apart (its own explode, its parts in
                 turn) and it is back together a sixth of a second later; the camera stands back enough for it
  Truchet        "the beats seem a bit off when the pattern twists": the turns start on the beats now (the FX Drive is
                 on the song's beat grid, engine/fxdrive.py) and take a third of a beat (45 % before)
  Net Wave       "can the pulses be on beat or on drum kicks": its ripples go out on the kicks
  Formation      "can we have it move with beat": the knot and the patch going round it step on the beats (snap)
The other notes ("seems off beat": Automaton, Beat Burst, Cymatics, Scan Hall, Glitch Slices) are the beat grid.
v42, two of the Fusions (round 14, the Fusions page):
  Quasi          "can we time the shifts with the drum": the waves move on half a wavelength a kick (kstep, the
                 kicks counted with each step eased: engine/fxdrive.py), not a beat, the move taking the whole step
  Rhombs         "the flythrough looks weird, can we have a smoother transition": the finer tiling took over in an
                 eighth of a bar after the bar line (a flicker); it fades in over half a bar centred on the line

Combos (COMBOS; combo() after the main preset is in): two or three of the favourites in one preset. Another preset's
scene comes in beside the main one (bring()): its camera, drive and aim go, its drivers listen to the main FX Drive,
and its objects are moved so that the main camera sees them as their own camera did (the fractal screens are windows
on worlds of their own, raymarched in object space from the camera, so they stay true wherever they are put):
  medley   rooms that share a camera, cut on the bar lines, every `bars` bars the next (each keeps its own colours)
  portal   the main screen, and the other through a round window in the middle that opens on the kicks, its rim lit
  object   one preset's object in front of the main screen (the object's world and render settings)
"""
import json
import math

import bpy
from mathutils import Matrix, Vector

TAG = 'mx_fxp'


# ------------------------------------------------------------------------------------ small helpers
def _mods(objs, prefix):
    """(object, modifier) of the Geometry Nodes modifiers whose name starts with prefix."""
    return [(o, m) for o in objs for m in getattr(o, 'modifiers', []) if m.type == 'NODES' and m.name.startswith(prefix)]


def _ident(md, name):
    if md.node_group is None:
        return None
    return next((it.identifier for it in md.node_group.interface.items_tree
                 if it.item_type == 'SOCKET' and it.in_out == 'INPUT' and it.name == name), None)


def _set_input(md, name, value):
    ident = _ident(md, name)
    slot = getattr(md.properties.inputs, ident, None) if ident else None
    if slot is None:
        return False
    slot.value = value
    return True


def _ids_of(objs):
    """The objects, their data, materials, node trees and node groups (where drivers can live)."""
    seen, out = set(), []

    def add(i):
        if i is not None and i.as_pointer() not in seen:
            seen.add(i.as_pointer())
            out.append(i)
            nt = getattr(i, 'node_tree', None)
            if nt is not None:
                add(nt)
    for o in objs:
        add(o)
        add(getattr(o, 'data', None))
        for s in getattr(o, 'material_slots', []):
            add(s.material)
        for m in getattr(o, 'modifiers', []):
            if m.type == 'NODES':
                add(m.node_group)
    return out


def _driver_fcs(idb):
    ad = getattr(idb, 'animation_data', None)
    return list(ad.drivers) if ad is not None else []


def retarget(objs, drive, old, new, keep_paths=None):
    """Drivers that read drive[old] read drive[new] instead (their variables keep their names) -> how many."""
    n = 0
    for idb in _ids_of(objs):
        for fc in _driver_fcs(idb):
            if keep_paths and any(p in fc.data_path for p in keep_paths):
                continue
            for v in fc.driver.variables:
                for t in v.targets:
                    if t.id == drive and t.data_path == '["%s"]' % old:
                        t.data_path = '["%s"]' % new
                        n += 1
    return n


def _point(drivers_of, drive):
    """Drivers on these ids that read any FX Drive object other than `drive` read `drive` -> how many."""
    n = 0
    for idb in drivers_of:
        for fc in _driver_fcs(idb):
            for v in fc.driver.variables:
                for t in v.targets:
                    if t.id is not None and t.id != drive and isinstance(t.id, bpy.types.Object) and \
                            'fxp_drive' in t.id.keys():
                        t.id = drive
                        n += 1
    return n


def drive_var(fc, name, drive, prop):
    v = fc.driver.variables.new()
    v.name = name
    v.type = 'SINGLE_PROP'
    v.targets[0].id_type = 'OBJECT'
    v.targets[0].id = drive
    v.targets[0].data_path = '["%s"]' % prop
    return v


def value_node(t, label, drive, expr, props, x=0.0, y=0.0):
    """A Value node of tree t driven by the FX Drive: expr over the drive's props -> its output socket."""
    n = t.nodes.new('ShaderNodeValue')
    n.label = label
    n.name = 'MX ' + label
    n.location = (x, y)
    fc = n.outputs[0].driver_add('default_value')
    fc.driver.type = 'SCRIPTED'
    for p in props:
        drive_var(fc, p, drive, p)
    fc.driver.expression = expr
    for m in list(fc.modifiers):
        fc.modifiers.remove(m)
    return n.outputs[0]


def _math(t, op, a=None, b=None, c=None, loc=(0.0, 0.0)):
    n = t.nodes.new('ShaderNodeMath')
    n.operation = op
    n.location = loc
    ins = [s for s in n.inputs if s.enabled]
    for s, v in zip(ins, (a, b, c)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            s.default_value = float(v)
        else:
            t.links.new(v, s)
    return n.outputs[0]


def _relink(t, to_socket, from_socket):
    for lk in list(t.links):
        if lk.to_socket == to_socket:
            t.links.remove(lk)
    if from_socket is not None:
        t.links.new(from_socket, to_socket)


def _out_float(n):
    """The float output of a node with several typed outputs (Random Value)."""
    return next(s for s in n.outputs if s.enabled and s.type == 'VALUE')


# ------------------------------------------------------------------------------------ the notes
EDITS = {}


def edit(key):
    def deco(fn):
        EDITS[key] = fn
        return fn
    return deco


def apply(key, objs, drive):
    """The v40 change for this preset, if it has one -> a line saying what changed ('' if none)."""
    fn = EDITS.get(key)
    if fn is None or drive is None:
        return ''
    try:
        return fn([o for o in objs if o is not None], drive) or ''
    except Exception as e:
        print('Mixxer FX Playlist %s: its v40 change did not go on: %r' % (key, e))
        return 'failed: %r' % e


@edit('rx_net')
def _net(objs, drive):
    n = retarget(objs, drive, 'beat', 'kick')
    return 'ripples on the kicks (%d)' % n


@edit('rx_formation')
def _formation(objs, drive):
    n = retarget([o for o in objs if o.type != 'CAMERA'], drive, 'phase', 'snap')
    return 'the knot and its patch step on the beats (%d)' % n


@edit('rx_truchet')
def _truchet(objs, drive):
    ok = [_set_input(md, 'Snap', 0.33) for _o, md in _mods(objs, 'FX Truchet')]
    return 'turns take a third of a beat' if any(ok) else ''


@edit('rx_speaker')
def _speaker(objs, drive):
    done = 0
    for o, md in _mods(objs, 'FX Speaker'):
        ident = _ident(md, 'Phase')
        path = 'modifiers["%s"].properties.inputs.%s.value' % (md.name, ident)
        fc = next((f for f in _driver_fcs(o) if f.data_path == path), None)
        if fc is None:
            fc = o.driver_add(path)
        for v in list(fc.driver.variables):
            fc.driver.variables.remove(v)
        drive_var(fc, 'kick', drive, 'kick')
        # its explode runs from 1.0 (together) to 1.15 (apart, past and back): a strong kick blows it fully apart
        # and it is back together a sixth of a second later (the kick's pulse under 0.3), ready for the next one
        fc.driver.expression = '1.0 + 0.15*min(max(kick - 0.3, 0.0)*2.0, 1.0)'
        done += 1
    for o in objs:                                  # (the camera stood back for the explode at bar 2 of 4: now it
        if o.type != 'CAMERA':                      # stands where the parts fit, all the time)
            continue
        for fc in _driver_fcs(o):
            if fc.data_path == 'location' and fc.array_index == 1:
                o.driver_remove('location', 1)
                o.location[1] = -6.35
                break
    return 'explodes on the kicks' if done else ''


@edit('rx_flip')
def _flip(objs, drive):
    mats = {s.material for o in objs for s in getattr(o, 'material_slots', []) if s.material is not None}
    mats |= {m for m in bpy.data.materials if m.name.startswith('FX Flip Wall') and m.get(TAG)}
    done = 0
    for mat in mats:
        t = mat.node_tree
        if t is None:
            continue
        tone = next((n for n in t.nodes if n.bl_idname == 'ShaderNodeAttribute' and n.attribute_name == 'tone'), None)
        if tone is None:
            continue
        cmps = [n for n in t.nodes if n.bl_idname == 'ShaderNodeMath' and n.operation == 'COMPARE' and
                any(lk.from_node == tone for lk in t.links if lk.to_node == n)]
        if not cmps:
            continue
        x, y = tone.location.x, tone.location.y - 220.0
        cnt = value_node(t, 'Beats', drive, 'count', ('count',), x, y)
        rot = _math(t, 'FLOORED_MODULO', _math(t, 'ADD', tone.outputs['Fac'], cnt, loc=(x + 180, y)), 4.0,
                    loc=(x + 360, y))
        for n in cmps:
            _relink(t, n.inputs[0], rot)
        # the white: the beat's ring and the sparks no longer turn the tiles to the hot colour (or much brighter)
        ring = next((n for n in t.nodes if n.bl_idname == 'ShaderNodeAttribute' and n.attribute_name == 'ring'), None)
        spark = next((n for n in t.nodes if n.bl_idname == 'ShaderNodeAttribute' and n.attribute_name == 'spark'),
                     None)
        for lk in list(t.links):
            if lk.from_node in (ring, spark) and lk.to_node.bl_idname == 'ShaderNodeMath':
                n = lk.to_node
                if n.operation == 'MULTIPLY':
                    other = next(s for s in n.inputs if s.enabled and s != lk.to_socket)
                    if not other.is_linked:
                        v = float(other.default_value)
                        other.default_value = 0.0 if v < 1.0 else (0.6 if lk.from_node == ring else 1.5)
                elif n.operation == 'ADD' and lk.from_node == spark:
                    # (spark into the hot-colour mix: out)
                    sock = lk.to_socket
                    _relink(t, sock, None)          # (lk is gone after this)
                    sock.default_value = 0.0
        done += 1
    if done:
        # its own colours were black, grey and white (Mono): a set whose colours tell apart - dark teal tiles,
        # cyan and orange ones - and those are its own now (Preset Settings' Its Own)
        from . import fxplaylist as F
        sc = bpy.context.scene
        if F.set_palette(sc, 'Signal'):
            own = {r: list(c) for (r, _l), c in zip(F.ROLES, F.PALETTES['Signal'])}
            own['name'] = 'SIGNAL'
            sc['mx_fxp_own'] = json.dumps(own)
    return 'tiles change colour on the beat' if done else ''


@edit('rx_circuit')
def _circuit(objs, drive):
    done = 0
    for _o, md in _mods(objs, 'FX Circuit Pulse'):
        t = md.node_group
        gi = next((n for n in t.nodes if n.bl_idname == 'NodeGroupInput'), None)
        head = t.nodes.get('Math.030')          # FRACT: where along its trace (and tail) each pulse is
        rnd = t.nodes.get('Random Value.002')   # each trace's own number
        store = next((n for n in t.nodes if n.bl_idname == 'GeometryNodeStoreNamedAttribute' and
                      n.inputs['Name'].default_value == 'pulse'), None)
        if gi is None or head is None or rnd is None or store is None or head.operation != 'FRACT':
            continue
        x, y = head.location.x - 420.0, head.location.y - 260.0
        beats = _math(t, 'MULTIPLY', gi.outputs['Phase'], 4.0, loc=(x, y))
        p = _math(t, 'FRACT', beats, loc=(x + 160, y))
        ease = _math(t, 'SUBTRACT', 1.0, _math(t, 'POWER', _math(t, 'SUBTRACT', 1.0, p, loc=(x + 320, y)), 2.0,
                                               loc=(x + 480, y)), loc=(x + 640, y))
        _relink(t, head.inputs[0], ease)
        grp = _math(t, 'FLOOR', _math(t, 'MULTIPLY', _out_float(rnd), 2.0, loc=(x, y - 160)), loc=(x + 160, y - 160))
        turn = _math(t, 'FLOORED_MODULO', _math(t, 'ADD', _math(t, 'FLOOR', beats, loc=(x + 320, y - 160)), grp,
                                                loc=(x + 480, y - 160)), 2.0, loc=(x + 640, y - 160))
        gate = _math(t, 'LESS_THAN', turn, 0.5, loc=(x + 800, y - 160))
        src = next((lk.from_socket for lk in t.links if lk.to_socket == store.inputs['Value']), None)
        if src is not None:
            _relink(t, store.inputs['Value'], _math(t, 'MULTIPLY', src, gate, loc=(store.location.x - 180,
                                                                                    store.location.y - 120)))
        for st in t.nodes:                      # the ring from the middle: gone
            if st.bl_idname == 'GeometryNodeStoreNamedAttribute' and st.inputs['Name'].default_value == 'crest':
                _relink(t, st.inputs['Value'], None)
                st.inputs['Value'].default_value = 0.0
        done += 1
    # the pulses brighter, and white-hot along more of their length (the ring was the light; now they are)
    for mat in bpy.data.materials:
        if not mat.name.startswith('FX Circuit Pulse') or not mat.get(TAG) or mat.node_tree is None:
            continue
        mt = mat.node_tree
        att = next((n for n in mt.nodes if n.bl_idname == 'ShaderNodeAttribute' and n.attribute_name == 'pulse'),
                   None)
        for lk in list(mt.links):
            if att is None or lk.from_node != att:
                continue
            n = lk.to_node
            if n.bl_idname != 'ShaderNodeMath':
                continue
            if n.operation == 'POWER' and not n.inputs[1].is_linked:
                n.inputs[1].default_value = 1.6           # (pulse^3 into the hot colour: ^1.6)
            elif n.operation == 'MULTIPLY':
                for lk2 in mt.links:                       # (pulse x ... then x3 + 0.05: x8)
                    if lk2.from_node == n and lk2.to_node.bl_idname == 'ShaderNodeMath' and \
                            lk2.to_node.operation == 'MULTIPLY_ADD' and not lk2.to_node.inputs[1].is_linked:
                        lk2.to_node.inputs[1].default_value = 8.0
    return 'pulses run the traces on the beat' if done else ''


# ------------------------------------------------------------------------------------ combos
# ------------------------------------------------------------------------------------ v42: two Fusions (round 14)
def _fu_mats(objs, name):
    return {s.material for o in objs for s in getattr(o, 'material_slots', [])
            if s.material is not None and s.material.name.startswith(name)}


def _value_driver(nt, label):
    """The driver on the Value node of tree nt labelled `label` (or so named)."""
    ad = nt.animation_data
    for fc in (ad.drivers if ad is not None else []):
        if not fc.data_path.startswith('nodes["'):
            continue
        n = nt.nodes.get(fc.data_path.split('"')[1])
        if n is not None and (n.label or n.name) == label:
            return fc
    return None


@edit('fu_quasi')
def _quasi(objs, drive):
    """v42, round 14 on Quasi: "can we time the shifts with the drum" - the waves move on half a wavelength a kick
    (kstep: the kicks counted, each step eased over 0.15 s), not a beat; the move takes the whole step."""
    n = 0
    for m in _fu_mats(objs, 'FX Quasi'):
        fc = _value_driver(m.node_tree, 'Beats')
        if fc is None:
            continue
        for v in list(fc.driver.variables):
            fc.driver.variables.remove(v)
        drive_var(fc, 'kstep', drive, 'kstep')
        fc.driver.expression = 'kstep'
        for nd in m.node_tree.nodes:            # (its snap: the move in the first 80 % of a step - now all of it)
            if nd.type == 'MATH' and nd.operation == 'DIVIDE' and abs(nd.inputs[1].default_value - 0.8) < 1e-6 and \
                    nd.inputs[0].is_linked and nd.inputs[0].links[0].from_node.type == 'MATH' and \
                    nd.inputs[0].links[0].from_node.operation == 'FRACT':
                nd.inputs[1].default_value = 1.0
        n += 1
    return 'its shifts on the kicks' if n else ''


@edit('fu_rhombs')
def _rhombs(objs, drive):
    """v42, round 14 on Rhombs: "the flythrough looks weird, can we have a smoother transition" - the finer tiling
    took over from the coarser in an eighth of a bar just after the bar line, a flicker; now it fades in over half a
    bar centred on the bar line (smootherstep)."""
    n = 0
    for m in _fu_mats(objs, 'FX Rhombs'):
        for nd in m.node_tree.nodes:
            if nd.type != 'MATH':
                continue
            if nd.operation in ('ADD', 'SUBTRACT') and abs(nd.inputs[1].default_value - 4.88) < 1e-6:
                nd.inputs[1].default_value = 4.75     # (the takeover a quarter bar on, so the fade straddles the line)
                n += 1
            elif nd.operation == 'DIVIDE' and abs(nd.inputs[1].default_value - 0.12) < 1e-6:
                nd.inputs[1].default_value = 0.5      # (the fade: half a bar)
                n += 1
                for l in nd.outputs[0].links:
                    if l.to_node.type == 'MAP_RANGE':
                        l.to_node.interpolation_type = 'SMOOTHERSTEP'
    return 'the finer tiles fade in over half a bar (%d)' % n if n else ''


COMBOS = {
    'FXP_X_ROOMS': {
        'name': 'Fractal Rooms', 'main': 'rx_sierpinski', 'kind': 'medley', 'with': ('rx_gasket', 'rx_hive'),
        'bars': 4, 'icon': 'SOUND', 'gallery': 'TUNNELS',
        'desc': 'Three of your favourite rooms in one: Sierpinski, Gasket and Hive share a camera, so the hall cuts '
                'from one to the next on the bar line, every four bars, each in its own colours.'},
    'FXP_X_PORTAL': {
        'name': 'Gyroid Portal', 'main': 'rx_gyroid', 'kind': 'portal', 'with': ('rx_pyramid',),
        'r': (0.10, 0.05), 'icon': 'SOUND', 'gallery': 'TUNNELS',
        'desc': 'The two seamless loops together: the Gyroid swirl, with a round window in the middle into the '
                'Pyramid hall (in its own ice colours) that opens wider on every kick, its rim lit.'},
    'FXP_X_WINDOW': {
        'name': 'Julia Window', 'main': 'rx_newton', 'kind': 'portal', 'with': ('rx_julia',),
        'r': (0.16, 0.05), 'icon': 'SOUND', 'gallery': 'RINGS',
        'desc': 'Newton\'s basins, with Julia\'s field through a round window in the middle that breathes on the '
                'kicks.'},
    'FXP_X_CRYSTAL': {
        'name': 'Crystal Whorl', 'main': 'rx_whorl', 'kind': 'object', 'with': ('rx_glass',), 'push': 1.7,
        'icon': 'SOUND', 'gallery': 'CORES',
        'desc': 'The Crystal Glass star in front of the Whorl, lit the way it was, the field showing through the '
                'glass.'},
    'FXP_X_HOLE': {
        'name': 'Black Hole Hall', 'main': 'rx_apollonian', 'kind': 'portal', 'with': ('rx_horizon',),
        'r': (0.105, 0.0), 'grow': 2.6, 'near': 0.75, 'rim': False, 'palette': 'Ice', 'icon': 'SOUND',
        'gallery': 'TUNNELS',
        'desc': 'The Event Horizon\'s black hole hanging in the Apollonian\'s endless hall (in Ice, the hall\'s colours '
                'were not your favourite).'},
}


def combo_of(key):
    return COMBOS.get(key)


def world(o):
    """o's world matrix from its own transform, parent and Track To (an object just appended has not been through
    the depsgraph: its matrix_world is not there yet)."""
    M = o.matrix_basis.copy()
    tt = next((c for c in getattr(o, 'constraints', []) if c.type == 'TRACK_TO' and c.target is not None and
               not c.mute and c.track_axis == 'TRACK_NEGATIVE_Z' and c.up_axis == 'UP_Y'), None)
    if tt is not None:
        loc, _rot, sca = M.decompose()
        tgt = world(tt.target).translation
        z = loc - tgt
        if z.length > 1e-9:
            z.normalize()
            x = Vector((0.0, 0.0, 1.0)).cross(z)
            if x.length < 1e-6:
                x = Vector((1.0, 0.0, 0.0))
            x.normalize()
            y = z.cross(x)
            R = Matrix((x, y, z)).transposed().to_4x4()
            M = Matrix.Translation(loc) @ R @ Matrix.Diagonal(sca).to_4x4()
    if o.parent is not None:
        M = world(o.parent) @ o.matrix_parent_inverse @ M
    return M


def _new_ids(before):
    from . import fxplaylist as F
    return F._new_ids(before)


def bring(key, sc, host, main_cam, drive):
    """Another preset's scene beside the one that is on: its objects into `host`, seen from main_cam as from its own
    camera, its drivers on `drive`. -> {'objs', 'scene', 'cam', 'own_palette', ...} or None."""
    from . import fxplaylist as F
    e = F.entry(key)
    if e is None:
        return None
    before = F._snapshot()
    with bpy.data.libraries.load(F.LIB, link=False) as (src, dst):
        if e['scene'] not in src.scenes:
            return None
        dst.scenes = [e['scene']]
    fs = dst.scenes[0]
    F._drop_library()
    new = _new_ids(before)
    for idb in new:
        try:
            idb[TAG] = sc.get(TAG, key) or key
        except Exception:
            pass
    own_drive = next((o for o in fs.objects if F.DRIVE_TAG in o.keys()), None)
    cam = fs.camera
    aims = {c.target for c in (cam.constraints if cam is not None else []) if getattr(c, 'target', None)}
    objs = [o for o in fs.objects if o not in (own_drive, cam) and o not in aims]
    # seen from the main camera as from its own: T = main camera's world from its camera's
    T = (world(main_cam) @ world(cam).inverted()) if (cam is not None and main_cam is not None) \
        else Matrix.Identity(4)
    roots = [o for o in objs if o.parent is None or o.parent not in objs]
    for o in roots:
        o.matrix_world = T @ world(o)
    _point(_ids_of(objs), drive)
    sub = bpy.data.collections.new('MX_FXP ' + e['name'])
    sub[TAG] = sc.get(TAG, key) or key
    host.children.link(sub)
    for o in objs:
        sub.objects.link(o)
    info = {'key': key, 'objs': objs, 'scene': fs, 'cam': cam, 'entry': e, 'world': fs.world,
            'palette': str(fs.get('fxp_palette', '') or e.get('palette') or '')}
    return info


def finish(info):
    """The other preset's appended scene, its camera, aim and drive go (what is left of it was moved over)."""
    fs = info['scene']
    gone = [o for o in fs.objects if o not in info['objs']]
    for o in gone:
        o.animation_data_clear()
    bpy.data.scenes.remove(fs)
    rm = [o for o in gone if o.users == 0 or not o.users_collection]
    if rm:
        bpy.data.batch_remove(rm)


def _scale_about(objs, c, s):
    """Scale these objects (their roots) by s about the point c: the camera at c sees them the same."""
    M = Matrix.Translation(c) @ Matrix.Scale(s, 4) @ Matrix.Translation(-c)
    for o in objs:
        if o.parent is None or o.parent not in objs:
            o.matrix_world = M @ world(o)


def _scale_in_place(objs, s):
    for o in objs:
        if o.parent is None or o.parent not in objs:
            W = world(o)
            c = W.translation.copy()
            M = Matrix.Translation(c) @ Matrix.Scale(s, 4) @ Matrix.Translation(-c)
            o.matrix_world = M @ W


def _screen(objs):
    """The flat screen of a fractal preset: its mesh object with a material and no modifiers."""
    return next((o for o in objs if o.type == 'MESH' and not o.modifiers and o.material_slots and
                 o.material_slots[0].material is not None), None)


def _cam_dist(cam, o):
    return (world(cam).inverted() @ world(o).translation).length


def _palette_cols(name):
    from . import fxplaylist as F
    for k, v in F.PALETTES.items():
        if k.lower() == (name or '').lower():
            return v
    return None


def freeze_palette(objs, name):
    """This preset's materials keep its own colours (`name`, one of the eleven sets) instead of reading the
    scene's four (which the main preset's materials go on reading) -> how many colours were frozen."""
    cols = _palette_cols(name)
    if not cols:
        return 0
    by_role = dict(zip(('fxp_base', 'fxp_main', 'fxp_hot', 'fxp_accent'), cols))
    trees, seen = [], set()

    def walk(t):
        if t is None or t.as_pointer() in seen:
            return
        seen.add(t.as_pointer())
        trees.append(t)
        for n in t.nodes:
            if n.bl_idname == 'ShaderNodeGroup':
                walk(n.node_tree)
    for o in objs:
        for s in getattr(o, 'material_slots', []):
            if s.material is not None:
                walk(s.material.node_tree)
        if o.type == 'MESH':
            for m in o.modifiers:
                if m.type == 'NODES' and m.node_group is not None:
                    for n in m.node_group.nodes:
                        if n.bl_idname == 'GeometryNodeSetMaterial':
                            mat = n.inputs['Material'].default_value
                            if mat is not None:
                                walk(mat.node_tree)
    n_done = 0
    for t in trees:
        for n in list(t.nodes):
            if n.bl_idname != 'ShaderNodeAttribute' or n.attribute_type != 'VIEW_LAYER' or \
                    n.attribute_name not in by_role:
                continue
            c = by_role[n.attribute_name]
            rgb = t.nodes.new('ShaderNodeRGB')
            rgb.location = n.location
            rgb.outputs[0].default_value = (c[0], c[1], c[2], 1.0)
            fac = None
            for lk in list(t.links):
                if lk.from_node != n:
                    continue
                if lk.from_socket.name in ('Color', 'Vector'):
                    t.links.new(rgb.outputs[0], lk.to_socket)
                elif lk.from_socket.name == 'Fac':
                    if fac is None:
                        fac = t.nodes.new('ShaderNodeValue')
                        fac.location = (n.location.x, n.location.y - 120)
                        fac.outputs[0].default_value = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
                    t.links.new(fac.outputs[0], lk.to_socket)
            t.nodes.remove(n)
            n_done += 1
    return n_done


def portal(mat, drive, r0, r1, rim=True, feather=0.012):
    """mat shows only inside a round window in the middle (r0 + r1 x kick, in the plane's own 0..1 units), its rim
    lit in the hot colour on the kicks; the rest is see-through."""
    t = mat.node_tree
    out = next((n for n in t.nodes if n.bl_idname == 'ShaderNodeOutputMaterial' and n.is_active_output), None)
    if out is None or not out.inputs['Surface'].is_linked:
        return False
    surf = out.inputs['Surface'].links[0].from_socket
    x, y = out.location.x - 200.0, out.location.y - 400.0
    tc = t.nodes.new('ShaderNodeTexCoord')
    tc.location = (x - 900, y)
    off = t.nodes.new('ShaderNodeVectorMath')
    off.operation = 'SUBTRACT'
    off.location = (x - 720, y)
    t.links.new(tc.outputs['Generated'], off.inputs[0])
    off.inputs[1].default_value = (0.5, 0.5, 0.0)
    flat = t.nodes.new('ShaderNodeVectorMath')
    flat.operation = 'MULTIPLY'
    flat.location = (x - 560, y)
    t.links.new(off.outputs[0], flat.inputs[0])
    flat.inputs[1].default_value = (1.0, 1.0, 0.0)
    ln = t.nodes.new('ShaderNodeVectorMath')
    ln.operation = 'LENGTH'
    ln.location = (x - 400, y)
    t.links.new(flat.outputs[0], ln.inputs[0])
    d = ln.outputs['Value']
    r = value_node(t, 'Window', drive, '%.4f + %.4f*kick' % (r0, r1), ('kick',), x - 560, y - 200)
    inner = _math(t, 'SUBTRACT', r, feather, loc=(x - 400, y - 200))
    mr = t.nodes.new('ShaderNodeMapRange')
    mr.interpolation_type = 'SMOOTHSTEP'
    mr.location = (x - 220, y - 100)
    t.links.new(d, mr.inputs['Value'])
    t.links.new(inner, mr.inputs['From Min'])
    t.links.new(r, mr.inputs['From Max'])
    mr.inputs['To Min'].default_value = 1.0
    mr.inputs['To Max'].default_value = 0.0
    tr = t.nodes.new('ShaderNodeBsdfTransparent')
    tr.location = (x - 220, y + 120)
    mix = t.nodes.new('ShaderNodeMixShader')
    mix.location = (x, y)
    t.links.new(mr.outputs['Result'], mix.inputs['Fac'])
    t.links.new(tr.outputs[0], mix.inputs[1])
    t.links.new(surf, mix.inputs[2])
    last = mix.outputs[0]
    if rim:
        # the rim: a thin bright ring at the window's edge, brighter on the kick
        w = 0.0035
        dd = _math(t, 'DIVIDE', _math(t, 'SUBTRACT', d, r, loc=(x - 220, y - 300)), w, loc=(x - 60, y - 300))
        g = _math(t, 'EXPONENT', _math(t, 'MULTIPLY', _math(t, 'MULTIPLY', dd, dd, loc=(x + 100, y - 300)), -1.0,
                                       loc=(x + 260, y - 300)), loc=(x + 420, y - 300))
        k = value_node(t, 'Rim', drive, '3.0 + 14.0*kick', ('kick',), x + 260, y - 460)
        em = t.nodes.new('ShaderNodeEmission')
        em.location = (x + 600, y - 300)
        hot = t.nodes.new('ShaderNodeAttribute')
        hot.attribute_type = 'VIEW_LAYER'
        hot.attribute_name = 'fxp_hot'
        hot.location = (x + 420, y - 160)
        t.links.new(hot.outputs['Color'], em.inputs['Color'])
        t.links.new(_math(t, 'MULTIPLY', g, k, loc=(x + 600, y - 460)), em.inputs['Strength'])
        add = t.nodes.new('ShaderNodeAddShader')
        add.location = (x + 800, y)
        t.links.new(mix.outputs[0], add.inputs[0])
        t.links.new(em.outputs[0], add.inputs[1])
        last = add.outputs[0]
    _relink(t, out.inputs['Surface'], last)
    try:
        mat.surface_render_method = 'BLENDED'
    except Exception:
        pass
    return True


def combo(ckey, sc, R, host, drive, st):
    """The combo `ckey` on top of its main preset (already in): the others brought in and put together. -> notes."""
    from . import fxplaylist as F
    spec = COMBOS[ckey]
    cam = sc.camera
    main_objs = [o for o in host.all_objects]
    main_scr = _screen(main_objs)
    notes = []
    layers = []
    for key in spec['with']:
        info = bring(key, sc, host, cam, drive)
        if info is None:
            notes.append('%s not in the package' % key)
            continue
        layers.append(info)
    kind = spec['kind']
    if kind == 'medley':
        for info in layers:
            freeze_palette(info['objs'], info['palette'])
        groups = [[o for o in main_objs if o.type not in ('CAMERA', 'EMPTY')]] + [
            [o for o in info['objs'] if o.type not in ('CAMERA', 'EMPTY')] for info in layers]
        sc['mx_fxp_combo'] = json.dumps({'key': ckey, 'kind': 'medley', 'bars': int(spec.get('bars', 4)),
                                         'groups': [[o.name for o in g] for g in groups]})
        notes.append('%d rooms, cut every %d bars' % (len(groups), spec.get('bars', 4)))
    elif kind == 'portal':
        for info in layers:
            scr = _screen(info['objs'])
            if scr is None or main_scr is None:
                notes.append('no screen in %s' % info['key'])
                continue
            freeze_palette(info['objs'], info['palette'])
            # in front of the main screen: nearer the camera (a camera sees things scaled about it the same)
            c = world(cam).translation.copy()
            dm, dl = _cam_dist(cam, main_scr), _cam_dist(cam, scr)
            near = float(spec.get('near', 0.9))
            s = near * dm / dl if dl > 1e-6 else 1.0
            _scale_about(info['objs'], c, s)
            if spec.get('grow'):
                _scale_in_place([scr], float(spec['grow']))
            r0, r1 = spec.get('r', (0.15, 0.07))
            portal(scr.material_slots[0].material, drive, r0, r1, rim=spec.get('rim', True))
        notes.append('portal')
    elif kind == 'object':
        for info in layers:
            # the main screen pushed back, so the object stands in front of it
            if main_scr is not None:
                _scale_about([main_scr], world(cam).translation.copy(), float(spec.get('push', 1.6)))
            if info['world'] is not None:
                sc.world = info['world']
            F._copy_struct(info['scene'].eevee, sc.eevee)
            freeze_palette(info['objs'], info['palette'])
        notes.append('object')
    if spec.get('palette') and F.set_palette(sc, spec['palette']):
        # (v55: and those are its own now - Preset Settings' Its Own brings the combo back as it came. The audit: Its
        # Own put Black Hole Hall in the hall's first colours, the ones the combo was made to leave)
        own = {r: list(c) for (r, _l), c in zip(F.ROLES, F.PALETTES[spec['palette']])}
        own['name'] = spec['palette'].upper()
        sc['mx_fxp_own'] = json.dumps(own)
    for info in layers:
        finish(info)
    rekey(sc)
    return notes


def _unwrap(ph):
    """The phase without its wraps (192 off at 384): steady from the start of the song."""
    import numpy as np
    from ..engine import fxdrive
    ph = np.asarray(ph, np.float64)
    drops = np.concatenate([[0.0], (np.diff(ph) < -fxdrive.PHASE_WRAP * 0.5).astype(np.float64)])
    return ph + fxdrive.PHASE_WRAP * np.cumsum(drops)


def rekey(sc):
    """A medley's cuts on the song's bar lines (from the FX Drive's phase: whole units are the bar lines)."""
    import numpy as np
    from .. import bake
    from . import fxplaylist as F
    raw = sc.get('mx_fxp_combo')
    if not raw:
        return 0
    spec = json.loads(raw)
    if spec.get('kind') != 'medley':
        return 0
    groups = [[bpy.data.objects.get(n) for n in g] for g in spec['groups']]
    vals = F.song_values(sc)
    if not vals:
        return 0
    ph = np.asarray(vals['phase'], np.float64)
    n = len(ph)
    try:
        n = min(n, int(json.loads(sc.get('mixxer_song', '{}')).get('n_frames') or n))
    except Exception:
        pass
    ph = ph[:n]
    if n == 0:
        return 0
    ph = _unwrap(ph)
    bars = max(1, int(spec.get('bars', 4)))
    first = math.ceil(ph[0] - 1e-6)
    sec = np.maximum(0, np.floor((ph - first) / bars + 1e-9)).astype(np.int64)
    which = sec % len(groups)
    cut = np.flatnonzero(np.diff(which) != 0) + 1
    keys = np.concatenate([[0], cut])
    frames = (keys + F._start(sc)).astype(np.float32)
    for gi, g in enumerate(groups):
        hide = (which[keys] != gi).astype(np.float32)
        for o in g:
            if o is None:
                continue
            fcs = bake._fcurves(o)
            for path in ('hide_render', 'hide_viewport'):
                fc = bake._key_channel(fcs, path, frames, hide)
                fc.keyframe_points.foreach_set('interpolation', np.zeros(len(frames), dtype=np.int32))
                fc.update()
            o.animation_data.action[TAG] = sc.get(TAG, '') or 'combo'
    return int(len(keys))
