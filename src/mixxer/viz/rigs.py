"""Rigs (v27): each artist's own light, world, haze, ground and grade for the presets, with Mixxer's house stage off.

A preset built from the skills is lit the way its artist lights: XVNI's moon rim from behind and night-blue fill,
Max Hay's one narrow side key through fog, Ducky 3D's coloured lights riding with the camera down a tunnel, Iago
Mota's pure emission over a dark radial glow, MTR Animation's one shaft from above onto a glossy floor ... and it is
graded the way the artist grades (view transform, look, exposure, display curve, bloom, split tone, duotone). While a
rig is on, the house stage (its five lights, the wet floor and the rolling fog) is hidden; a set that dresses the
house fog as its own haze (the v26 rooms and rows: their density knob drives it) keeps that fog.

The rig's lights, ground, haze and dust live in the set's collection (MX_Env) and its knobs on the set's control
(MX_EnvCtrl, shown with the set's knobs): the next set takes them away, and envs._reset_base calls restore(), which
brings the house stage, its world and its grade back.

    RIGS[key] = (label, artist, description, build)     build(R): R is a _Rig (the helpers below)
    apply(key, opts)   the house stage off, the rig on (the Presets do this after the set and the Look)
    restore()          the house stage, world and grade back (the rig's objects go with the set)
    current()          the rig on now ('' for the house stage)

Everything a rig moves is a light's power, a fog density or a grade value on a driver with a simple expression
reading the song's channels: it plays, scrubs and renders with nothing running at render time.
"""
import json
import math

import bpy
from mathutils import Vector

from . import envs as E
from . import scene as stage
from .materials import lin

HOUSE_LIGHTS = ('L_Key_Top', 'L_Rim_Accent_L', 'L_Rim_Accent_R', 'L_Strobe', 'L_Kicker_Cool')
HOUSE = HOUSE_LIGHTS + ('MX_Floor', 'FX_Fog')
WORLD = 'MX_RigWorld'
PREFIX = 'MX_Rig_'

RIGS = {}
ORDER = []


def rig(key, label, artist, desc):
    def deco(fn):
        RIGS[key] = (label, artist, desc, fn)
        ORDER.append(key)
        return fn
    return deco


def current():
    return bpy.context.scene.get('mx_rig', '')


# ------------------------------------------------------------------------------------ the house stage off / back
def _set_owns_fog():
    """True when the set dresses the house fog as its own haze (its knob drives the density, or it changed how the
    fog scatters): the rig keeps that fog."""
    sc = bpy.context.scene
    fog = bpy.data.objects.get('FX_Fog')
    if fog is None:
        return False
    ad = fog.animation_data
    if ad is not None and any(d.data_path == '["base_density"]' for d in ad.drivers):
        return True
    return 'mx_fog_before' in sc.keys()


def _set_has_haze():
    """The set brought its own air: the house fog it dressed, or a fog box of its own."""
    if _set_owns_fog():
        return True
    for o in E.env_objects():
        if o.get('mx_rig') or o.type != 'MESH' or o.data is None:
            continue
        for m in o.data.materials:
            if m is not None and m.node_tree is not None and any(
                    n.type == 'OUTPUT_MATERIAL' and n.inputs['Volume'].links for n in m.node_tree.nodes):
                return True
    return False


def house_off(keep_fog=None):
    """Hide the house stage: its five lights, the wet floor and the rolling fog (unless the set made that fog its
    own haze). restore() shows what this hid."""
    sc = bpy.context.scene
    keep = _set_owns_fog() if keep_fog is None else keep_fog
    hid = list(json.loads(sc.get('mx_house_hid', '[]')))
    for n in HOUSE:
        if n == 'FX_Fog' and keep:
            continue
        o = bpy.data.objects.get(n)
        if o is not None and not o.hide_render:
            o.hide_render = o.hide_viewport = True
            if n not in hid:
                hid.append(n)
    sc['mx_house_hid'] = json.dumps(hid)
    sc['mx_house_off'] = 1


def restore():
    """The house stage back: what house_off hid, the world the rig replaced, the grade it changed, its compositor
    steps and its knobs. (envs._reset_base calls this before every set; the rig's objects go with the set.)"""
    sc = bpy.context.scene
    try:                                            # (v39: an FX Playlist preset takes away all it brought)
        from . import fxplaylist
        fxplaylist.remove()
    except Exception as e:
        print('Mixxer FX Playlist out:', e)
    for n in json.loads(sc.get('mx_house_hid', '[]')):
        o = bpy.data.objects.get(n)
        if o is not None:
            o.hide_render = o.hide_viewport = False
    for n in HOUSE_LIGHTS:                          # (files saved before mx_house_hid: the lights at least)
        o = bpy.data.objects.get(n)
        if o is not None and sc.get('mx_house_off'):
            o.hide_render = o.hide_viewport = False
    _grade_restore()
    _comp_remove()
    was = sc.get('mx_rig_world_before')
    if sc.world is not None and sc.world.name == WORLD:
        w = bpy.data.worlds.get(was) if was else None
        if w is not None:
            sc.world = w
        else:
            stage.world(0.25)
    c = E.ctrl()
    if c is not None and c.get('mx_rig_knobs'):
        ks = list(c.get('mx_rig_knobs'))
        c['mx_knobs'] = [k for k in c.get('mx_knobs', []) if k not in ks]
        for k in ks:
            if k in c.keys():
                del c[k]
        del c['mx_rig_knobs']
    for k in ('mx_rig', 'mx_rig_opts', 'mx_house_off', 'mx_house_hid', 'mx_rig_world_before'):
        if k in sc.keys():
            del sc[k]


def remove():
    """Take the rig away and leave the set as it is (the Atmosphere & Light panel's House Stage button)."""
    for o in [o for o in E.env_objects() if o.get('mx_rig')]:
        data = o.data
        bpy.data.objects.remove(o)
        if data is not None and data.users == 0:
            for coll in (bpy.data.lights, bpy.data.meshes):
                if data.name in coll and coll[data.name] == data:
                    coll.remove(data)
                    break
    for m in [m for m in bpy.data.materials if m.name.startswith(PREFIX) and m.users == 0]:
        bpy.data.materials.remove(m)
    _drop_links()
    restore()


def _drop_links():
    """The light-linking collections of a rig whose lights are gone (v28)."""
    for c in [c for c in bpy.data.collections if c.name.startswith(PREFIX + 'Link_')]:
        if not any(getattr(getattr(o, 'light_linking', None), 'receiver_collection', None) == c
                   for o in bpy.data.objects if o.type == 'LIGHT'):
            bpy.data.collections.remove(c)


# ------------------------------------------------------------------------------------ the grade
# (order matters: the view transform before its look)
GRADE_KEYS = ('view', 'look', 'exposure', 'gamma', 'curve', 'flash', 'exp_drop', 'exp_build', 'glare', 'bloom',
              'threshold', 'size', 'saturation', 'vignette', 'grain', 'dispersion', 'distortion', 'fit', 'jitter',
              'volshadows', 'vol_tile', 'vol_samples', 'vol_end', 'vol_dist')
# (v36: EEVEE's volume quality for a rig whose air is the point - Neb Motion's storm cloud: finer froxels, more
# samples, further)
_VOL = {'vol_tile': 'volumetric_tile_size', 'vol_samples': 'volumetric_samples', 'vol_end': 'volumetric_end',
        'vol_dist': 'volumetric_sample_distribution'}
_COMP = {'glare': ('MX Bloom', 'Type'), 'bloom': ('MX Bloom', 'Strength'), 'threshold': ('MX Bloom', 'Threshold'),
         'size': ('MX Bloom', 'Size'), 'saturation': ('MX Saturation', 'Saturation'),
         'vignette': ('MX Vignette', 'Factor'), 'grain': ('MX Grain', 'Factor'),
         'dispersion': ('MX Dispersion', 'Dispersion'), 'distortion': ('MX Dispersion', 'Distortion'),
         'fit': ('MX Dispersion', 'Fit'), 'jitter': ('MX Dispersion', 'Jitter')}    # (v30: the lens's hard edge)
_BOOL = ('fit', 'jitter')


def _comp_sock(key):
    nt = getattr(bpy.context.scene, 'compositing_node_group', None)
    n = nt.nodes.get(_COMP[key][0]) if nt is not None else None
    if n is None:
        return None
    try:
        return stage._sock(n.inputs, _COMP[key][1])
    except StopIteration:
        return None


def _curve_get():
    vs = bpy.context.scene.view_settings
    if not vs.use_curve_mapping:
        return None
    return [[float(p.location[0]), float(p.location[1])] for p in vs.curve_mapping.curves[3].points]


def _curve_set(points):
    vs = bpy.context.scene.view_settings
    cm = vs.curve_mapping
    cv = cm.curves[3]                               # (C: all three channels)
    while len(cv.points) > 2:
        cv.points.remove(cv.points[1])
    cv.points[0].location = (0.0, 0.0)
    cv.points[1].location = (1.0, 1.0)
    if points:
        for x, y in points:
            if 0.0 < x < 1.0:
                cv.points.new(x, y)
    for p in cv.points:
        p.handle_type = 'AUTO'
    cm.update()
    vs.use_curve_mapping = bool(points)


def _grade_get(keys):
    sc = bpy.context.scene
    vs = sc.view_settings
    out = {}
    for k in keys:
        if k == 'view':
            out[k] = vs.view_transform
        elif k == 'look':
            out[k] = vs.look
        elif k == 'exposure':
            out[k] = float(sc.get('mx_exposure', -0.2))
        elif k == 'gamma':
            out[k] = float(vs.gamma)
        elif k == 'curve':
            out[k] = _curve_get()
        elif k == 'flash':
            out[k] = float(sc.get('mx_flash', 0.0))
        elif k == 'exp_drop':
            out[k] = float(sc.get('mx_exp_drop', 0.0))
        elif k == 'exp_build':
            out[k] = float(sc.get('mx_exp_build', 0.0))
        elif k == 'volshadows':
            out[k] = bool(getattr(sc.eevee, 'use_volumetric_shadows', False))
        elif k in _VOL:
            v_ = getattr(sc.eevee, _VOL[k], None)
            if v_ is not None:
                out[k] = v_ if k == 'vol_tile' else int(v_) if k == 'vol_samples' else float(v_)
        elif k in _COMP:
            s = _comp_sock(k)
            if s is not None:
                out[k] = s.default_value if k == 'glare' else bool(s.default_value) if k in _BOOL else \
                    float(s.default_value)
    return out


def _grade_set(d):
    sc = bpy.context.scene
    vs = sc.view_settings
    for k in GRADE_KEYS:
        if k not in d:
            continue
        v = d[k]
        try:
            if k == 'view':
                vs.view_transform = v
            elif k == 'look':
                vs.look = v
            elif k == 'exposure':
                sc['mx_exposure'] = float(v)
            elif k == 'gamma':
                vs.gamma = float(v)
            elif k == 'curve':
                _curve_set(v)
            elif k == 'flash':
                sc['mx_flash'] = float(v)
            elif k in ('exp_drop', 'exp_build'):
                if 'mx_exp_drop' not in sc.keys():  # (a file from before v27: its exposure driver learns the terms)
                    stage.exposure_rig()
                sc['mx_' + k] = float(v)
            elif k == 'volshadows':
                sc.eevee.use_volumetric_shadows = bool(v)
                if v:
                    sc.eevee.volumetric_shadow_samples = max(int(sc.eevee.volumetric_shadow_samples), 16)
            elif k in _VOL:
                setattr(sc.eevee, _VOL[k], str(v) if k == 'vol_tile' else int(v) if k == 'vol_samples' else float(v))
            elif k in _COMP:
                s = _comp_sock(k)
                if s is not None:
                    s.default_value = bool(v) if k in _BOOL else v
        except Exception as e:
            print('Mixxer rig grade %s = %r: %s' % (k, v, e))
    sc.update_tag()


def grade(**d):
    """Set the rig's grade, remembering what it replaces (restore() puts it back)."""
    sc = bpy.context.scene
    before = json.loads(sc.get('mx_rig_before', '{}'))
    for k, v in _grade_get([k for k in d if k not in before]).items():
        before[k] = v
    sc['mx_rig_before'] = json.dumps(before)
    _grade_set(d)


def _grade_restore():
    sc = bpy.context.scene
    raw = sc.get('mx_rig_before')
    if 'mx_rig_before' in sc.keys():
        del sc['mx_rig_before']
    if raw:
        try:
            _grade_set(json.loads(raw))
        except Exception as e:
            print('Mixxer rig grade back:', e)


# ------------------------------------------------------------------------------------ compositor steps of a rig
def _comp_tree():
    return getattr(bpy.context.scene, 'compositing_node_group', None)


def _comp_insert(nodes_in_out):
    """Splice a rig's step (first node's Image in .. last node's Image out) in front of the house vignette."""
    nt = _comp_tree()
    vig = nt.nodes.get('MX Vignette') if nt is not None else None
    if vig is None:
        return False
    a = stage._sock(vig.inputs, 'A')
    if not a.links:
        return False
    src = a.links[0].from_socket
    first, last = nodes_in_out
    nt.links.new(src, first)
    nt.links.new(last, a)
    return True


def _comp_remove():
    nt = _comp_tree()
    if nt is None:
        return
    rig_nodes = [n for n in nt.nodes if n.get('mx_rig')]
    if not rig_nodes:
        return
    vig = nt.nodes.get('MX Vignette')
    src = None                                      # what fed the first rig step (a house node, not a rig one)
    for n in rig_nodes:
        if n.get('mx_rig') != 'in':
            continue
        for s in n.inputs:
            if s.links and not s.links[0].from_node.get('mx_rig'):
                src = s.links[0].from_socket
                break
        if src is not None:
            break
    for n in rig_nodes:
        nt.nodes.remove(n)
    if vig is not None and src is not None:
        nt.links.new(src, stage._sock(vig.inputs, 'A'))


def _tag(n, role='mid'):
    n['mx_rig'] = role
    return n


def balance(lift=(1.0, 1.0, 1.0), gamma=(1.0, 1.0, 1.0), gain=(1.0, 1.0, 1.0)):
    """A split tone / tint: Lift (the shadows), Gamma (the mids) and Gain (the highlights) as colours, white = none
    (Max Hay's teal shadows and warm highlights, MTR's cold blue)."""
    nt = _comp_tree()
    if nt is None:
        return None
    cb = nt.nodes.new('CompositorNodeColorBalance')
    cb.name = cb.label = 'MX Rig Balance'
    cb.inputs['Type'].default_value = 'Lift/Gamma/Gain'
    for ident, c in (('Color Lift', lift), ('Color Gamma', gamma), ('Color Gain', gain)):
        s = next(s for s in cb.inputs if s.identifier == ident)
        s.default_value = tuple(c[:3]) + (1.0,)
    _tag(cb, 'in')
    vig = nt.nodes.get('MX Vignette')
    if vig is not None:
        cb.location = (vig.location[0] - 220, vig.location[1] + 260)
    if not _comp_insert((cb.inputs['Image'], cb.outputs['Image'])):
        nt.nodes.remove(cb)
        return None
    return cb


def duotone(dark, mid, light, mix=1.0, mid_at=0.5):
    """A gradient map (TheMathewFlames' red_room: #100205 / #a01a2a / #ff917f): the picture's brightness through
    three colours, mixed over the picture by `mix`."""
    nt = _comp_tree()
    if nt is None:
        return None
    N = nt.nodes
    try:
        bw = N.new('CompositorNodeRGBToBW')
    except RuntimeError:
        bw = N.new('ShaderNodeRGBToBW')
    ramp = N.new('ShaderNodeValToRGB')
    mx = N.new('ShaderNodeMix')
    mx.data_type, mx.blend_type = 'RGBA', 'MIX'
    mx.name = mx.label = 'MX Rig Duotone'
    stage._sock(mx.inputs, 'Factor').default_value = mix
    el = ramp.color_ramp.elements
    el[0].position, el[0].color = 0.0, lin(dark) + (1.0,)
    el[1].position, el[1].color = 1.0, lin(light) + (1.0,)
    e = el.new(mid_at)
    e.color = lin(mid) + (1.0,)
    # the brightness as the eye sees it through the view (a linear 0.18 grey near the middle of the map)
    pw = N.new('ShaderNodeMath')
    pw.operation = 'POWER'
    pw.inputs[1].default_value = 0.4545
    for n in (bw, ramp, mx, pw):
        _tag(n)
    _tag(bw, 'in')
    nt.links.new(bw.outputs[0], pw.inputs[0])
    nt.links.new(pw.outputs[0], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs['Color'], stage._sock(mx.inputs, 'B'))
    vig = N.get('MX Vignette')
    if vig is None or not stage._sock(vig.inputs, 'A').links:
        for n in (bw, ramp, mx, pw):
            N.remove(n)
        return None
    src = stage._sock(vig.inputs, 'A').links[0].from_socket
    nt.links.new(src, bw.inputs[0])
    nt.links.new(src, stage._sock(mx.inputs, 'A'))
    nt.links.new(stage._sock(mx.outputs, 'Result'), stage._sock(vig.inputs, 'A'))
    x, y = vig.location
    for i, n in enumerate((bw, pw, ramp, mx)):
        n.location = (x - 900 + 220 * i, y + 480)
    return mx


# ------------------------------------------------------------------------------------ the rig's helpers
class _Rig:
    """What a rig's build function gets: lights, world, haze, ground, dust and grade, all placed in the set's
    collection and driven by the song (a knob on the set's control for each light)."""

    def __init__(self, opts):
        self.opts = dict(opts or {})
        self.sc = bpy.context.scene
        self.c = E.ctrl() or E._ctrl([])
        from . import layers
        objs = layers.layer_objects()
        self.center = Vector(objs[0].location) if objs else Vector((0.0, 0.0, 0.0))
        if self.opts.get('center') is not None:     # (a visualizer far off - a moon in the sky - lights the stage)
            self.center = Vector(self.opts['center'])
        self.cam = bpy.data.objects.get('CAM_Mixxer')

    def opt(self, key, default=None):
        return self.opts.get(key, default)

    # ---- knobs
    def knob(self, key, default, lo, hi, desc):
        c = self.c
        if key not in c.keys():
            c[key] = default
            c.id_properties_ui(key).update(min=lo, max=hi, soft_min=lo, soft_max=hi, description=desc)
        ks = list(c.get('mx_knobs', []))
        if key not in ks:
            ks.append(key)
        c['mx_knobs'] = ks
        rk = list(c.get('mx_rig_knobs', []))
        if key not in rk:
            rk.append(key)
        c['mx_rig_knobs'] = rk
        return key

    # ---- lights
    def light(self, kind, name, color, W, loc, aim=None, cone=30.0, blend=0.5, radius=0.1, size=1.0, size_y=None,
              angle=None, fog=1.0, spec=1.0, diff=1.0, shadow=True, knob='key_light', ch=None, rest=1.0,
              react=0.0, extra=''):
        """A light of the rig. Its power is W x the knob (a slider with the set's knobs) x (rest + react x the
        channel's hit) — dim at rest, full on the hit, like the house lights."""
        W = float(W)                                # (v29: a whole number of watts from a preset's options)
        o = E._light(PREFIX + name, kind, color, W, tuple(loc), aim=tuple(aim) if aim is not None else None,
                     cone=cone, blend=blend, size=size, fog=fog)
        d = o.data
        if kind in ('SPOT', 'POINT'):
            d.shadow_soft_size = radius
        if kind == 'AREA' and size_y is not None:
            d.shape = 'RECTANGLE'
            d.size_y = size_y
        if kind == 'SUN':
            d.angle = math.radians(angle if angle is not None else 2.0)
        d.specular_factor, d.diffuse_factor = spec, diff
        try:
            d.use_shadow = shadow
        except Exception:
            pass
        o['mx_rig'] = 1
        o['rest'], o['react'], o['channel'] = float(rest), float(react), ch or ''
        o.id_properties_ui('base_W').update(min=0.0, max=1.0e6, soft_min=0.0, soft_max=max(10.0, W * 4.0))
        self._drive(o, knob, ch, extra)
        return o

    def _drive(self, o, knob, ch, extra=''):
        v = {'W': (o, '["base_W"]'), 'rs': (o, '["rest"]'), 're': (o, '["react"]')}
        expr = 'W'
        if knob:
            if knob not in self.c.keys():
                self.knob(knob, 1.0, 0.0, 4.0, 'This light of the rig (x its power)')
            v['k'] = (self.c, '["%s"]' % knob)
            expr += ' * k'
        if ch:
            stage._ensure_channel_props([ch])
            v.update(stage.audio_vars([ch]))
            expr += ' * (rs + re * clamp(%s * %sg, 0, 1.5))' % (ch, ch)
        if extra:
            for nm in ('drop', 'build', 'bass', 'kick', 'snare', 'hats', 'mix', 'beat', 'bar'):
                if nm in extra and nm not in v:
                    stage._ensure_channel_props([nm])
                    v.update(stage.audio_vars([nm]))
            expr += extra
        stage.drive(o.data, 'energy', expr, v)

    def link(self, light_obj, objs):
        """v28: the light lights only these objects (light linking: Ducky's rim strips draw the glass's rims and
        never streak across the floor). The receivers' collection goes with the rig."""
        coll = bpy.data.collections.new(PREFIX + 'Link_' + light_obj.name[len(PREFIX):])
        for o in objs:
            coll.objects.link(o)
        try:
            light_obj.light_linking.receiver_collection = coll
        except Exception as e:
            print('Mixxer rig light linking:', e)
        return coll

    def point(self, name, color, W, loc, **kw):
        return self.light('POINT', name, color, W, loc, **kw)

    def spot(self, name, color, W, loc, aim, **kw):
        return self.light('SPOT', name, color, W, loc, aim=aim, **kw)

    def area(self, name, color, W, loc, aim, **kw):
        return self.light('AREA', name, color, W, loc, aim=aim, **kw)

    def sun(self, name, color, strength, direction, **kw):
        """A sun shining along `direction` (toward where the light goes)."""
        o = self.light('SUN', name, color, strength, (0.0, 0.0, 12.0), **kw)
        o.rotation_euler = Vector(direction).to_track_quat('-Z', 'Y').to_euler()
        return o

    def cam_point(self, name, color, W, local, **kw):
        """A point light riding with the camera: `local` in the camera's own axes (-Z is ahead)."""
        o = self.point(name, color, W, local, **kw)
        if self.cam is not None:
            o.parent = self.cam
            o.matrix_parent_inverse.identity()
            o.location = local
        return o

    def from_camera(self, azimuth, elevation, distance, target=None):
        """A point `distance` from the target: azimuth 0 = where the camera is (in front), 180 = behind the
        subject, positive = to the camera's right; elevation above the horizon (degrees)."""
        t = Vector(target) if target is not None else self.center
        a, e = math.radians(azimuth), math.radians(elevation)
        # the camera looks down +Y from -Y: in front = -Y, right = +X
        return t + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * distance

    # ---- world
    def world(self, color='#000000', strength=1.0, reflect=None, radial=None, side=None, ambient=None):
        """The rig's world: what the camera sees (a colour, or Iago Mota's radial glow: radial = (centre colour, end
        0..1)), plus an optional dim reflection colour for glossy surfaces (reflect = (colour, strength)) and (v37) an
        optional light it gives everything else (ambient = (colour, strength): Cycles' grey world lighting his 2022
        pieces from all round). A set that brought its own sky keeps it."""
        sc = self.sc
        if sc.get('mx_sky') and (sc.world is None or sc.world.name != WORLD) and not self.opt('world_over_set'):
            return None
        if sc.world is not None and sc.world.name != WORLD and 'mx_rig_world_before' not in sc.keys():
            sc['mx_rig_world_before'] = sc.world.name
        w = bpy.data.worlds.get(WORLD) or bpy.data.worlds.new(WORLD)
        w['mixxer'] = 1
        nt = w.node_tree
        N, L = nt.nodes, nt.links
        N.clear()
        out = N.new('ShaderNodeOutputWorld')
        bg = N.new('ShaderNodeBackground')
        bg.name = 'MX Rig Sky'
        bg.inputs['Color'].default_value = lin(color) + (1.0,)
        bg.inputs['Strength'].default_value = strength
        cam_bg = bg.outputs[0]
        if radial is not None:
            cam_bg = self._radial(nt, radial, side)
        lp = N.new('ShaderNodeLightPath')
        black = N.new('ShaderNodeBackground')
        black.inputs['Color'].default_value = (0.0, 0.0, 0.0, 1.0)
        light_bg = black.outputs[0]
        if ambient is not None:
            am = N.new('ShaderNodeBackground')
            am.name = 'MX Ambient'
            am.inputs['Color'].default_value = lin(ambient[0]) + (1.0,)
            am.inputs['Strength'].default_value = ambient[1]
            light_bg = am.outputs[0]
        if reflect is not None:
            rf = N.new('ShaderNodeBackground')
            rf.name = 'MX Reflections'
            rf.inputs['Color'].default_value = lin(reflect[0]) + (1.0,)
            rf.inputs['Strength'].default_value = reflect[1]
            mg = N.new('ShaderNodeMixShader')
            L.new(lp.outputs['Is Glossy Ray'], mg.inputs['Fac'])
            L.new(light_bg, mg.inputs[1])
            L.new(rf.outputs[0], mg.inputs[2])
            light_bg = mg.outputs[0]
        mx = N.new('ShaderNodeMixShader')
        L.new(lp.outputs['Is Camera Ray'], mx.inputs['Fac'])
        L.new(light_bg, mx.inputs[1])
        L.new(cam_bg, mx.inputs[2])
        L.new(mx.outputs[0], out.inputs['Surface'])
        sc.world = w
        sc['mx_sky'] = 1                            # (envs._reset_base builds the house world again)
        return w

    def sky(self, stops, sun_dir=None, sun_color='#ffd9a8', sun_size=1.6, sun_strength=40.0, halo=0.6,
            ambient=0.25, strength=1.0, planet=None):
        """v36: a sky of the artist's (Cinematic Cookie's sunset, the night over the moon): a gradient up the view
        (stops [(height -1..1, '#rrggbb'), ...]), a sun's disc toward sun_dir with a halo round it; the scene lit by the
        same sky x ambient. A set that brought its own sky keeps it. planet = {'light': world direction toward the
        sun, 'ocean', 'land', 'cloud', 'strength'}: the disc is a planet instead (the Earth over the moon) - a sphere
        lit from `light` with a soft terminator, oceans, land and swirled cloud from two noises on the sphere, a thin
        atmosphere at its limb; the halo stays in sun_color."""
        sc = self.sc
        if sc.get('mx_sky') and (sc.world is None or sc.world.name != WORLD) and not self.opt('world_over_set'):
            return None
        if sc.world is not None and sc.world.name != WORLD and 'mx_rig_world_before' not in sc.keys():
            sc['mx_rig_world_before'] = sc.world.name
        w = bpy.data.worlds.get(WORLD) or bpy.data.worlds.new(WORLD)
        w['mixxer'] = 1
        nt = w.node_tree
        N, L = nt.nodes, nt.links
        N.clear()
        out = N.new('ShaderNodeOutputWorld')
        tc = N.new('ShaderNodeTexCoord')
        sep = N.new('ShaderNodeSeparateXYZ')
        nrm = N.new('ShaderNodeVectorMath')
        nrm.operation = 'NORMALIZE'
        L.new(tc.outputs['Generated'], nrm.inputs[0])
        L.new(nrm.outputs['Vector'], sep.inputs[0])
        mr = N.new('ShaderNodeMapRange')
        L.new(sep.outputs['Z'], mr.inputs['Value'])
        mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = -1.0, 1.0
        ramp = N.new('ShaderNodeValToRGB')
        L.new(mr.outputs['Result'], ramp.inputs['Fac'])
        els = ramp.color_ramp.elements
        st = sorted(stops)
        els[0].position, els[1].position = (st[0][0] + 1.0) / 2.0, (st[-1][0] + 1.0) / 2.0
        for z, _c in st[1:-1]:
            els.new((z + 1.0) / 2.0)
        for e, (_z, col) in zip(sorted(els, key=lambda e_: e_.position), st):
            e.color = lin(col) + (1.0,)
        col_out = ramp.outputs['Color']
        if sun_dir is not None:
            dv = Vector(sun_dir).normalized()
            dot = N.new('ShaderNodeVectorMath')
            dot.operation = 'DOT_PRODUCT'
            L.new(nrm.outputs['Vector'], dot.inputs[0])
            dot.inputs[1].default_value = tuple(dv)
            disc = N.new('ShaderNodeMapRange')
            disc.interpolation_type = 'SMOOTHSTEP'
            L.new(dot.outputs['Value'], disc.inputs['Value'])
            disc.inputs['From Min'].default_value = math.cos(math.radians(sun_size * 1.25))
            disc.inputs['From Max'].default_value = math.cos(math.radians(sun_size))
            disc.inputs['To Max'].default_value = 0.0 if planet else sun_strength
            mx0 = N.new('ShaderNodeMath')
            mx0.operation = 'MAXIMUM'
            L.new(dot.outputs['Value'], mx0.inputs[0])
            mx0.inputs[1].default_value = 0.0
            hl = N.new('ShaderNodeMath')
            hl.operation = 'POWER'
            L.new(mx0.outputs[0], hl.inputs[0])
            hl.inputs[1].default_value = 8.0
            hl2 = N.new('ShaderNodeMath')
            hl2.operation = 'POWER'
            L.new(mx0.outputs[0], hl2.inputs[0])
            hl2.inputs[1].default_value = 90.0
            a1 = N.new('ShaderNodeMath')
            a1.operation = 'MULTIPLY_ADD'
            L.new(hl.outputs[0], a1.inputs[0])
            a1.inputs[1].default_value = halo * 0.6
            L.new(disc.outputs['Result'], a1.inputs[2])
            a2 = N.new('ShaderNodeMath')
            a2.operation = 'MULTIPLY_ADD'
            L.new(hl2.outputs[0], a2.inputs[0])
            a2.inputs[1].default_value = halo * sun_strength * 0.05
            L.new(a1.outputs[0], a2.inputs[2])
            sc_ = N.new('ShaderNodeVectorMath')
            sc_.operation = 'SCALE'
            sc_.inputs[0].default_value = lin(sun_color)
            L.new(a2.outputs[0], sc_.inputs['Scale'])
            add = N.new('ShaderNodeMix')
            add.data_type, add.blend_type = 'RGBA', 'ADD'
            add.inputs['Factor'].default_value = 1.0
            L.new(col_out, add.inputs['A'])
            L.new(sc_.outputs['Vector'], add.inputs['B'])
            col_out = add.outputs['Result']
            if planet:
                col_out = self._planet(N, L, nrm.outputs['Vector'], dot.outputs['Value'], dv, sun_size, sun_color,
                                       dict(planet), col_out)
        bg = N.new('ShaderNodeBackground')
        bg.name = 'MX Rig Sky'
        bg.inputs['Strength'].default_value = strength
        L.new(col_out, bg.inputs['Color'])
        amb = N.new('ShaderNodeBackground')
        amb.inputs['Strength'].default_value = strength * ambient
        L.new(ramp.outputs['Color'], amb.inputs['Color'])
        lp = N.new('ShaderNodeLightPath')
        mx = N.new('ShaderNodeMixShader')
        L.new(lp.outputs['Is Camera Ray'], mx.inputs['Fac'])
        L.new(amb.outputs[0], mx.inputs[1])
        L.new(bg.outputs[0], mx.inputs[2])
        L.new(mx.outputs[0], out.inputs['Surface'])
        sc.world = w
        sc['mx_sky'] = 1
        return w

    @staticmethod
    def _planet(N, L, view, dot, dv, size, atmos, pl, col_in):
        """The sky's disc as a planet (sky(planet=...)): the view's offset from its centre in the disc's own axes
        (t across, b up, both at right angles to dv) over the disc's radius gives x, y and the sphere's z toward the
        viewer; lit by the sun's direction in those axes (a constant), its terminator softened; two 3D noises on the
        sphere's point give land and swirled cloud over the ocean; a thin atmosphere at the limb; added to col_in."""
        def m(op, a, b=None, c=None):
            n = N.new('ShaderNodeMath')
            n.operation = op
            for i, v in enumerate((a, b, c)):
                if v is None:
                    continue
                if isinstance(v, (int, float)):
                    n.inputs[i].default_value = float(v)
                else:
                    L.new(v, n.inputs[i])
            return n.outputs[0]

        def vm(op, a, b=None):
            n = N.new('ShaderNodeVectorMath')
            n.operation = op
            for i, v in enumerate((a, b)):
                if v is None:
                    continue
                if isinstance(v, (tuple, list, Vector)):
                    n.inputs[i].default_value = tuple(v)
                else:
                    L.new(v, n.inputs[i])
            return n.outputs['Value' if op == 'DOT_PRODUCT' else 'Vector']

        def mr(v, a, b, smooth=True):
            n = N.new('ShaderNodeMapRange')
            if smooth:
                n.interpolation_type = 'SMOOTHSTEP'
            L.new(v, n.inputs['Value'])
            n.inputs['From Min'].default_value, n.inputs['From Max'].default_value = a, b
            return n.outputs['Result']

        def mix(a, b, f):
            n = N.new('ShaderNodeMix')
            n.data_type = 'RGBA'
            for k, v in (('A', a), ('B', b)):
                if isinstance(v, str):
                    n.inputs[k].default_value = lin(v) + (1.0,)
                else:
                    L.new(v, n.inputs[k])
            L.new(f, n.inputs['Factor'])
            return n.outputs['Result']

        up = Vector((0.0, 0.0, 1.0)) if abs(dv.z) < 0.95 else Vector((0.0, 1.0, 0.0))
        t = dv.cross(up).normalized()                    # across the disc (to the right as seen)
        b = t.cross(dv).normalized()                     # up the disc
        r = math.sin(math.radians(size))
        o = vm('SUBTRACT', view, tuple(dv))
        x = m('MULTIPLY', vm('DOT_PRODUCT', o, tuple(t)), 1.0 / r)
        y = m('MULTIPLY', vm('DOT_PRODUCT', o, tuple(b)), 1.0 / r)
        z = m('SQRT', m('MAXIMUM', m('SUBTRACT', 1.0, m('ADD', m('MULTIPLY', x, x), m('MULTIPLY', y, y))), 0.0))
        cmb = N.new('ShaderNodeCombineXYZ')
        L.new(x, cmb.inputs['X'])
        L.new(y, cmb.inputs['Y'])
        L.new(z, cmb.inputs['Z'])
        p = cmb.outputs['Vector']
        s = Vector(pl.get('light', (-1.0, 0.0, 0.2))).normalized()
        lit = (s.dot(t), s.dot(b), -s.dot(dv))           # the sun in the sphere's axes (z toward the viewer)
        shade = mr(vm('DOT_PRODUCT', p, lit), -0.06, 0.32)
        land_n = N.new('ShaderNodeTexNoise')
        land_n.noise_dimensions = '3D'
        land_n.inputs['Scale'].default_value = pl.get('land_scale', 1.4)
        land_n.inputs['Detail'].default_value = 6.0
        land_n.inputs['Roughness'].default_value = 0.55
        L.new(p, land_n.inputs['Vector'])
        cloud_n = N.new('ShaderNodeTexNoise')
        cloud_n.noise_dimensions = '4D'
        cloud_n.inputs['W'].default_value = 7.3
        cloud_n.inputs['Scale'].default_value = pl.get('cloud_scale', 2.6)
        cloud_n.inputs['Detail'].default_value = 8.0
        cloud_n.inputs['Roughness'].default_value = 0.6
        cloud_n.inputs['Distortion'].default_value = 0.8
        L.new(p, cloud_n.inputs['Vector'])
        land = mr(land_n.outputs['Fac'], 0.55, 0.59)
        cloud = mr(cloud_n.outputs['Fac'], pl.get('cloud_from', 0.5), pl.get('cloud_to', 0.68))
        rim = m('POWER', m('SUBTRACT', 1.0, z), 3.0)
        surf = mix(pl.get('ocean', '#0d2c66'), pl.get('land', '#4f5d38'), land)
        surf = mix(surf, pl.get('cloud', '#f4f7ff'), cloud)
        surf = mix(surf, atmos, m('MULTIPLY', rim, 0.7))
        mask = mr(dot, math.cos(math.radians(size * 1.03)), math.cos(math.radians(size)))
        k = m('MULTIPLY', m('MULTIPLY', shade, mask), pl.get('strength', 1.6))
        sc_ = N.new('ShaderNodeVectorMath')
        sc_.operation = 'SCALE'
        L.new(surf, sc_.inputs[0])
        L.new(k, sc_.inputs['Scale'])
        add = N.new('ShaderNodeMix')
        add.data_type, add.blend_type = 'RGBA', 'ADD'
        add.inputs['Factor'].default_value = 1.0
        L.new(col_in, add.inputs['A'])
        L.new(sc_.outputs['Vector'], add.inputs['B'])
        return add.outputs['Result']

    def _radial(self, nt, radial, side):
        """Iago Mota's world: an ease from the centre colour to black at `end` of the half-diagonal, on the frame's
        own (aspect-corrected) coordinates, plus a side accent fading to black at 0.7 of the width."""
        N, L = nt.nodes, nt.links
        col, end = radial[0], radial[1]
        cx, cy = (tuple(radial[2]) if len(radial) > 2 else (0.5, 0.5))   # (v38: its centre on the frame, 0..1)
        r = self.sc.render
        aspect = (r.resolution_x * r.pixel_aspect_x) / max(1.0, r.resolution_y * r.pixel_aspect_y)
        tc = N.new('ShaderNodeTexCoord')
        sub = N.new('ShaderNodeVectorMath')
        sub.operation = 'SUBTRACT'
        L.new(tc.outputs['Window'], sub.inputs[0])
        sub.inputs[1].default_value = (cx, cy, 0.0)
        mul = N.new('ShaderNodeVectorMath')
        mul.operation = 'MULTIPLY'
        L.new(sub.outputs[0], mul.inputs[0])
        mul.inputs[1].default_value = (aspect, 1.0, 0.0)
        ln = N.new('ShaderNodeVectorMath')
        ln.operation = 'LENGTH'
        L.new(mul.outputs[0], ln.inputs[0])
        mr = N.new('ShaderNodeMapRange')
        mr.interpolation_type = 'SMOOTHERSTEP'
        L.new(ln.outputs['Value'], mr.inputs['Value'])
        half = 0.5 * math.sqrt(aspect * aspect + 1.0)
        mr.inputs['From Min'].default_value = 0.0
        mr.inputs['From Max'].default_value = end * half
        mr.inputs['To Min'].default_value = 1.0
        mr.inputs['To Max'].default_value = 0.0
        cc = N.new('ShaderNodeMix')
        cc.data_type = 'RGBA'
        L.new(mr.outputs['Result'], stage._sock(cc.inputs, 'Factor'))
        stage._sock(cc.inputs, 'A').default_value = (0.0, 0.0, 0.0, 1.0)
        stage._sock(cc.inputs, 'B').default_value = tuple(col) + (1.0,)
        res = stage._sock(cc.outputs, 'Result')
        if side is not None:
            scol, sx = side                         # (colour, which edge: +1 the right, -1 the left)
            sep = N.new('ShaderNodeSeparateXYZ')
            L.new(tc.outputs['Window'], sep.inputs[0])
            sm = N.new('ShaderNodeMapRange')
            sm.interpolation_type = 'SMOOTHERSTEP'
            L.new(sep.outputs['X'], sm.inputs['Value'])
            sm.inputs['From Min'].default_value = 1.0 if sx > 0 else 0.0
            sm.inputs['From Max'].default_value = 0.3 if sx > 0 else 0.7
            sm.inputs['To Min'].default_value = 1.0
            sm.inputs['To Max'].default_value = 0.0
            ad = N.new('ShaderNodeMix')
            ad.data_type, ad.blend_type = 'RGBA', 'ADD'
            L.new(sm.outputs['Result'], stage._sock(ad.inputs, 'Factor'))
            L.new(res, stage._sock(ad.inputs, 'A'))
            stage._sock(ad.inputs, 'B').default_value = tuple(scol) + (1.0,)
            res = stage._sock(ad.outputs, 'Result')
        bg = N.new('ShaderNodeBackground')
        bg.name = 'MX Rig Sky'
        L.new(res, bg.inputs['Color'])
        return bg.outputs[0]

    # ---- haze, ground, dust
    def haze(self, density, color='#ffffff', anisotropy=0.5, react=0.4, ch='bass', center=None, size=(44.0, 60.0, 16.0),
             emission=None, radial=False, cloud=0.0, cloud_scale=0.08, cloud_cover=0.5, cloud_glow=0.0,
             cloud_color=None, cloud_flow=0.0):
        """The rig's own air: a fog box (Principled Volume) whose density = the 'Haze' knob x density x (1 + react x
        the channel). Skipped when the set brought its haze (the house fog it dressed) unless opts force it.
        radial (v28): thickest at the box's centre and falling to nothing at its sides ((1 - d)^2), so the haze
        hangs round a light inside a piece (Ducky's core) and the frame's edges stay black.
        cloud (v30): a share of the density made of clouds - a noise in the world (cloud_scale a metre, cloud_cover
        how much of the air is cloud), flying toward the camera cloud_flow metres a beat (a fly-through), glowing
        cloud_glow in cloud_color (the clouds are lit from within: EEVEE's emitters don't light a volume), brighter on
        the kick."""
        if _set_has_haze() and not self.opt('haze_over_set'):
            return None
        import bmesh
        cen = Vector(center) if center is not None else Vector((0.0, size[1] * 0.3, size[2] * 0.5 - 1.6))
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        me = bpy.data.meshes.new(PREFIX + 'Haze')
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new(PREFIX + 'Haze', me)
        E._link(o)
        o['mx_rig'] = 1
        o.location, o.scale = cen, size
        o.display_type = 'BOUNDS'
        o.hide_select = True
        m = bpy.data.materials.new(PREFIX + 'Haze')
        m['mx_env'] = 1
        nt = m.node_tree
        nt.nodes.clear()
        out = nt.nodes.new('ShaderNodeOutputMaterial')
        pv = nt.nodes.new('ShaderNodeVolumePrincipled')
        pv.name = 'MX Rig Haze'
        pv.inputs['Color'].default_value = lin(color) + (1.0,)
        pv.inputs['Anisotropy'].default_value = anisotropy
        if emission is not None:
            pv.inputs['Emission Color'].default_value = lin(emission[0]) + (1.0,)
            pv.inputs['Emission Strength'].default_value = emission[1]
        nt.links.new(pv.outputs[0], out.inputs['Volume'])
        target = pv.inputs['Density']
        if radial:                                  # density x (1 - 2 |p|)^2 in the box's own coordinates
            N, L = nt.nodes, nt.links
            tc = N.new('ShaderNodeTexCoord')
            ln = N.new('ShaderNodeVectorMath')
            ln.operation = 'LENGTH'
            L.new(tc.outputs['Object'], ln.inputs[0])
            fo = N.new('ShaderNodeMapRange')
            L.new(ln.outputs['Value'], fo.inputs['Value'])
            fo.inputs['From Min'].default_value, fo.inputs['From Max'].default_value = 0.0, 0.5
            fo.inputs['To Min'].default_value, fo.inputs['To Max'].default_value = 1.0, 0.0
            sq = N.new('ShaderNodeMath')
            sq.operation = 'POWER'
            L.new(fo.outputs['Result'], sq.inputs[0])
            sq.inputs[1].default_value = 2.0
            dv = N.new('ShaderNodeValue')
            dv.name = dv.label = 'MX Rig Haze Density'
            mu = N.new('ShaderNodeMath')
            mu.operation = 'MULTIPLY'
            L.new(sq.outputs[0], mu.inputs[0])
            L.new(dv.outputs[0], mu.inputs[1])
            L.new(mu.outputs[0], pv.inputs['Density'])
            target = dv.outputs[0]
        if cloud > 0.0:                             # (v30: clouds flown through)
            N, L = nt.nodes, nt.links
            if radial:                              # (the driven value fed the falloff's multiply: clouds between)
                src, feed = dv.outputs[0], mu.inputs[1]
                for lk in [lk for lk in nt.links if lk.to_socket == feed]:
                    nt.links.remove(lk)
            else:                                   # (the driven value moves onto a node of its own)
                dv = N.new('ShaderNodeValue')
                dv.name = dv.label = 'MX Rig Haze Density'
                src, feed = dv.outputs[0], pv.inputs['Density']
                target = src
            geo = N.new('ShaderNodeNewGeometry')
            flight = N.new('ShaderNodeValue')
            flight.name = flight.label = 'MX Rig Cloud Flight'      # (metres flown: a driver, the beat x the flow)
            off = N.new('ShaderNodeCombineXYZ')
            L.new(flight.outputs[0], off.inputs['Y'])
            pos = N.new('ShaderNodeVectorMath')
            pos.operation = 'ADD'
            L.new(geo.outputs['Position'], pos.inputs[0])
            L.new(off.outputs[0], pos.inputs[1])
            nz = N.new('ShaderNodeTexNoise')
            nz.inputs['Scale'].default_value = cloud_scale
            nz.inputs['Detail'].default_value = 4.0
            nz.inputs['Roughness'].default_value = 0.55
            L.new(pos.outputs[0], nz.inputs['Vector'])
            mr = N.new('ShaderNodeMapRange')                        # (the noise's top share is cloud, soft-edged)
            mr.inputs['From Min'].default_value = 0.62 - 0.24 * cloud_cover
            mr.inputs['From Max'].default_value = 0.62 - 0.24 * cloud_cover + 0.16
            L.new(nz.outputs['Fac'], mr.inputs['Value'])
            mix = N.new('ShaderNodeMath')                           # 1 - cloud + cloud x the field
            mix.operation = 'MULTIPLY_ADD'
            L.new(mr.outputs['Result'], mix.inputs[0])
            mix.inputs[1].default_value = cloud
            mix.inputs[2].default_value = 1.0 - cloud
            dens = N.new('ShaderNodeMath')
            dens.operation = 'MULTIPLY'
            L.new(mix.outputs[0], dens.inputs[0])
            L.new(src, dens.inputs[1])
            L.new(dens.outputs[0], feed)
            glow = N.new('ShaderNodeValue')
            glow.name = glow.label = 'MX Rig Cloud Glow'
            gm = N.new('ShaderNodeMath')
            gm.operation = 'MULTIPLY'
            L.new(mr.outputs['Result'], gm.inputs[0])
            L.new(glow.outputs[0], gm.inputs[1])
            pv.inputs['Emission Color'].default_value = lin(cloud_color or color) + (1.0,)
            L.new(gm.outputs[0], pv.inputs['Emission Strength'])
            o['cloud_flow'], o['cloud_glow'] = float(cloud_flow), float(cloud_glow)
            stage._ensure_channel_props(['beat', 'kick'])
            vf = {'f': (o, '["cloud_flow"]'), 'b': (bpy.data.objects['AUDIO_CTRL'], '["beat"]')}
            stage.drive(flight.outputs[0], 'default_value', 'b * f', vf)
            vg = {'gl': (o, '["cloud_glow"]')}
            vg.update(stage.audio_vars(['kick']))
            stage.drive(glow.outputs[0], 'default_value', 'gl * (1 + 0.6 * clamp(kick * kickg, 0, 1.5))', vg)
        me.materials.append(m)
        k = self.knob('haze_density', 1.0, 0.0, 6.0, 'How thick the air is (x the artist\'s fog density)')
        o['base_density'], o['react'] = float(density), float(react)
        v = {'d': (o, '["base_density"]'), 'r': (o, '["react"]'), 'h': (self.c, '["%s"]' % k)}
        expr = 'h * d'
        if ch:
            stage._ensure_channel_props([ch])
            v.update(stage.audio_vars([ch]))
            expr = 'h * d * (1 + r * clamp(%s * %sg, 0, 1.5))' % (ch, ch)
        stage.drive(target, 'default_value', expr, v)
        return o

    def cloud_bank(self, density=1.6, color='#80899f', anisotropy=0.4, center=(0.0, 100.0, 0.0),
                   size=(60.0, 240.0, 40.0), scale=0.9, coverage=0.44, bands=((-16.0, -7.0, 7.0, 16.0, 1.0),),
                   warp=4.0, warp_scale=0.035, detail=6.0, flow=1.6, boil=0.05, far_fade=0.0, react=0.15, ch='bass',
                   clear=None, clear_out=None, swirl=0.0, vortex=None):
        """v36 (round 9, "a realistic thick storm cloud"): Neb Motion's storm cloud bank (his cloud_storm and
        cloud_lightning_flight) as the rig's air - one volume box of 4D noise thresholded into separate masses
        (coverage: how much of it is cloud), stacked in height bands (z0, z1, z2, z3, weight: metres from the box's
        middle), their tops heaved up and down by a broad second noise (warp); flown through toward the camera flow
        metres a beat, boiling slowly (boil: the noise's W a second); thick (density) and lit only by the lights - the
        lightning inside it lights it from within. Its look wants EEVEE's finer volumes (the grade's vol_* keys).
        clear = (r0, r1, x, z): a channel kept clear along the flight (no cloud within r0 metres of the line at x, z -
        metres from the box's middle - thickening out to r1), so the camera flies between the masses.
        v38 (round 11 on Flash Flight: "can we do some more cloud versions that sort of take this level of cloud
        thickness and do cool stuff with it like tunnels and tornados"): clear_out = (r2, r3) thins the cloud away
        again past r2, gone by r3 - with clear, a tube of storm cloud round the channel (a tunnel); swirl turns the
        cloud about the channel so many radians a beat (the tunnel's walls rolling round you as you fly). vortex = a
        funnel standing up at 'at' (x, y metres from the box's middle): its wall 'wall' metres thick, 'r_bot' across
        at 'z_bot' widening to 'r_top' at 'z_top' (by the power 'power'), the cloud spinning round it 'spin' radians a
        beat, faster low down ('twist' radians a metre); the bands stay as the deck it hangs from."""
        if _set_has_haze() and not self.opt('haze_over_set'):
            return None
        import bmesh
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        me = bpy.data.meshes.new(PREFIX + 'Clouds')
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new(PREFIX + 'Clouds', me)
        E._link(o)
        o['mx_rig'] = 1
        o.location, o.scale = Vector(center), size
        o.display_type = 'BOUNDS'
        o.hide_select = True
        m = bpy.data.materials.new(PREFIX + 'Clouds')
        m['mx_env'] = 1
        nt = m.node_tree
        N, L = nt.nodes, nt.links
        N.clear()

        def mth(op, a, b=None, c=None):
            n = N.new('ShaderNodeMath')
            n.operation = op
            for k_, v_ in enumerate((a, b, c)):
                if v_ is None:
                    continue
                if isinstance(v_, (int, float)):
                    n.inputs[k_].default_value = float(v_)
                else:
                    L.new(v_, n.inputs[k_])
            return n.outputs[0]

        def sstep(x, lo, hi):
            n = N.new('ShaderNodeMapRange')
            n.interpolation_type = 'SMOOTHSTEP'
            L.new(x, n.inputs['Value'])
            for nm, v_ in (('From Min', lo), ('From Max', hi)):     # (v38: a socket too)
                if isinstance(v_, (int, float)):
                    n.inputs[nm].default_value = float(v_)
                else:
                    L.new(v_, n.inputs[nm])
            return n.outputs['Result']

        def value(name):
            n = N.new('ShaderNodeValue')
            n.name = n.label = name
            return n.outputs[0]

        def noise4(vec, w, sc, det, rough):
            n = N.new('ShaderNodeTexNoise')
            n.noise_dimensions = '4D'
            n.inputs['Scale'].default_value = sc
            n.inputs['Detail'].default_value = det
            n.inputs['Roughness'].default_value = rough
            L.new(vec, n.inputs['Vector'])
            L.new(w, n.inputs['W'])
            return n.outputs['Fac']

        def comb(x, y, z):
            n = N.new('ShaderNodeCombineXYZ')
            for k_, v_ in enumerate((x, y, z)):
                if isinstance(v_, (int, float)):
                    n.inputs[k_].default_value = float(v_)
                else:
                    L.new(v_, n.inputs[k_])
            return n.outputs[0]
        out = N.new('ShaderNodeOutputMaterial')
        tc = N.new('ShaderNodeTexCoord')
        sep = N.new('ShaderNodeSeparateXYZ')
        L.new(tc.outputs['Object'], sep.inputs[0])
        flight = value('MX Rig Cloud Flight')                      # (metres flown: the beat x the flow)
        boil_w = value('MX Rig Cloud Boil')                        # (the noise's W: seconds x the boil)
        wx = mth('MULTIPLY', sep.outputs[0], float(size[0]))
        wy = mth('ADD', mth('MULTIPLY', sep.outputs[1], float(size[1])), flight)
        wz = mth('MULTIPLY', sep.outputs[2], float(size[2]))
        spin_b = None
        if swirl or vortex:                         # (v38: the beat clock for the turning cloud)
            spin_b = value('MX Rig Cloud Spin')

        def turned(a, b, ang):
            ca, sa = mth('COSINE', ang), mth('SINE', ang)
            return mth('SUBTRACT', mth('MULTIPLY', a, ca), mth('MULTIPLY', b, sa)), \
                mth('ADD', mth('MULTIPLY', a, sa), mth('MULTIPLY', b, ca))
        if swirl and clear:                         # (the tunnel's walls rolling round its axis)
            cx0, cz0 = (list(clear) + [0.0, 0.0])[2:4]
            ax_, az_ = turned(mth('SUBTRACT', wx, float(cx0)), mth('SUBTRACT', wz, float(cz0)),
                              mth('MULTIPLY', spin_b, float(swirl)))
            nz = noise4(comb(mth('ADD', ax_, float(cx0)), mth('ADD', az_, float(cz0)), wy), boil_w, scale * 0.12,
                        detail, 0.6)
        elif vortex:                                # (the funnel's cloud spinning round it, faster low down)
            vx0, vy0 = vortex.get('at', (0.0, 0.0))
            ry_ = mth('MULTIPLY', sep.outputs[1], float(size[1]))
            px_, py_ = mth('SUBTRACT', wx, float(vx0)), mth('SUBTRACT', ry_, float(vy0))
            ang = mth('ADD', mth('MULTIPLY', spin_b, float(vortex.get('spin', 1.0))),
                      mth('MULTIPLY', mth('SUBTRACT', float(vortex.get('z_top', 10.0)), wz),
                          float(vortex.get('twist', 0.05))))
            qx_, qy_ = turned(px_, py_, ang)
            nz = noise4(comb(qx_, wz, qy_), boil_w, scale * 0.12, detail, 0.6)
        else:
            nz = noise4(comb(wx, wz, wy), boil_w, scale * 0.12, detail, 0.6)
        if warp:                                    # (his heave: rolling tops, towering masses)
            n2 = noise4(comb(wx, 0.0, mth('ADD', wy, 31.0)), boil_w, scale * warp_scale, 2.0, 0.5)
            wz = mth('SUBTRACT', wz, mth('MULTIPLY', mth('SUBTRACT', n2, 0.5), 2.0 * float(warp)))
        prof = None
        for z0, z1, z2, z3, wgt in bands:
            up = sstep(wz, float(z0), float(z1))
            dn = mth('SUBTRACT', 1.0, sstep(wz, float(z2), float(z3)))
            b_ = mth('MULTIPLY', mth('MULTIPLY', up, dn), float(wgt))
            prof = b_ if prof is None else mth('ADD', prof, b_)
        if far_fade:                                # (thinning toward the far end so its edge never shows)
            ry = mth('MULTIPLY', sep.outputs[1], float(size[1]))
            prof = mth('MULTIPLY', prof, mth('SUBTRACT', 1.0, sstep(ry, float(far_fade), float(far_fade) + 60.0)))
        if clear:                                   # (the channel the camera flies down, between the masses)
            r0, r1, cx_, cz_ = (list(clear) + [0.0, 0.0])[:4]
            # (the channel wanders a little as it goes - never a perfect tube - and flows with the cloud)
            # (straight round the camera, wandering further off ahead)
            ahead = sstep(mth('ADD', mth('MULTIPLY', sep.outputs[1], float(size[1])), float(center[1]) + 1.5), 5.0,
                          40.0)
            wob_x = mth('MULTIPLY', mth('MULTIPLY', mth('SINE', mth('MULTIPLY', wy, 1.0 / 23.0)), 0.35 * float(r1)),
                        ahead)
            wob_z = mth('MULTIPLY', mth('MULTIPLY', mth('SINE', mth('ADD', mth('MULTIPLY', wy, 1.0 / 31.0), 1.0)),
                                        0.2 * float(r1)), ahead)
            dx = mth('SUBTRACT', mth('SUBTRACT', wx, float(cx_)), wob_x)
            dz = mth('SUBTRACT', mth('SUBTRACT', mth('MULTIPLY', sep.outputs[2], float(size[2])), float(cz_)), wob_z)
            rr = mth('SQRT', mth('ADD', mth('MULTIPLY', dx, dx), mth('MULTIPLY', dz, dz)))
            prof = mth('MULTIPLY', prof, sstep(rr, float(r0), float(r1)))
            if clear_out:                           # (v38: and thinning away again outside - a tube of cloud)
                prof = mth('MULTIPLY', prof, mth('SUBTRACT', 1.0, sstep(rr, float(clear_out[0]), float(clear_out[1]))))
        if vortex:                                  # (v38: the funnel - its wall round a radius widening upward)
            vx0, vy0 = vortex.get('at', (0.0, 0.0))
            ry_ = mth('MULTIPLY', sep.outputs[1], float(size[1]))
            px_, py_ = mth('SUBTRACT', wx, float(vx0)), mth('SUBTRACT', ry_, float(vy0))
            rr = mth('SQRT', mth('ADD', mth('MULTIPLY', px_, px_), mth('MULTIPLY', py_, py_)))
            zb, ztop = float(vortex.get('z_bot', -12.0)), float(vortex.get('z_top', 10.0))
            tt = mth('MINIMUM', mth('MAXIMUM', mth('DIVIDE', mth('SUBTRACT', wz, zb), ztop - zb), 0.0), 1.0)
            rb, rt = float(vortex.get('r_bot', 1.5)), float(vortex.get('r_top', 14.0))
            rf = mth('ADD', rb, mth('MULTIPLY', mth('POWER', tt, float(vortex.get('power', 2.2))), rt - rb))
            wall = float(vortex.get('wall', 3.0))
            off = mth('ABSOLUTE', mth('SUBTRACT', rr, rf))
            shell = mth('SUBTRACT', 1.0, sstep(off, wall * 0.35, wall))
            shell = mth('MULTIPLY', shell, mth('MULTIPLY', sstep(wz, zb - 1.0, zb + 1.5),
                                               mth('SUBTRACT', 1.0, sstep(wz, ztop + 2.0, ztop + 6.0))))
            if vortex.get('eye'):                   # (the deck opened over the funnel: the sky in the eye)
                prof = mth('MULTIPLY', prof, sstep(rr, mth('MULTIPLY', rf, 0.85), mth('MULTIPLY', rf, 1.05)))
            prof = mth('MAXIMUM', prof, mth('MULTIPLY', shell, float(vortex.get('weight', 1.6))))
        th = 0.62 - 0.24 * max(0.0, min(1.0, coverage))
        dv = value('MX Rig Cloud Density')
        d = mth('MULTIPLY', mth('MULTIPLY', sstep(nz, th, th + 0.08), prof), dv)
        pv = N.new('ShaderNodeVolumePrincipled')
        pv.name = 'MX Rig Clouds'
        pv.inputs['Color'].default_value = lin(color) + (1.0,)
        pv.inputs['Anisotropy'].default_value = anisotropy
        L.new(d, pv.inputs['Density'])
        L.new(pv.outputs[0], out.inputs['Volume'])
        me.materials.append(m)
        o['cloud_flow'], o['cloud_boil'] = float(flow), float(boil) / max(1.0, float(self.sc.render.fps))
        stage._ensure_channel_props(['beat'])
        stage.drive(flight, 'default_value', 'b * f', {'f': (o, '["cloud_flow"]'),
                                                       'b': (bpy.data.objects['AUDIO_CTRL'], '["beat"]')})
        stage.drive(boil_w, 'default_value', 'frame * bo', {'bo': (o, '["cloud_boil"]')})
        if spin_b is not None:                      # (v38: the beat clock, for the swirl and the funnel's spin)
            stage.drive(spin_b, 'default_value', 'b', {'b': (bpy.data.objects['AUDIO_CTRL'], '["beat"]')})
        k = self.knob('cloud_density', 1.0, 0.0, 4.0, 'How thick the storm cloud is (x its density)')
        o['base_density'], o['react'] = float(density) * 2.0, float(react)
        v = {'d': (o, '["base_density"]'), 'r': (o, '["react"]'), 'h': (self.c, '["%s"]' % k)}
        expr = 'h * d'
        if ch:
            stage._ensure_channel_props([ch])
            v.update(stage.audio_vars([ch]))
            expr = 'h * d * (1 + r * clamp(%s * %sg, 0, 1.5))' % (ch, ch)
        stage.drive(dv, 'default_value', expr, v)
        return o

    def ground(self, base='#0b0c0e', rough=0.2, z=-1.6, size=90.0, center=(0.0, 18.0), metal=0.0, puddles=0.0):
        """A ground of the artist's: dark, glossy (wet) or rough (stone, concrete), lit only by the rig."""
        import bmesh
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=size / 2.0)
        me = bpy.data.meshes.new(PREFIX + 'Ground')
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new(PREFIX + 'Ground', me)
        E._link(o)
        o['mx_rig'] = 1
        o.location = (center[0], center[1], z)
        o.hide_select = True
        m = bpy.data.materials.new(PREFIX + 'Ground')
        m['mx_env'] = 1
        nt = m.node_tree
        N, L = nt.nodes, nt.links
        b = N.get('Principled BSDF') or N.new('ShaderNodeBsdfPrincipled')
        b.inputs['Base Color'].default_value = lin(base) + (1.0,)
        b.inputs['Metallic'].default_value = metal
        b.inputs['Roughness'].default_value = rough
        if puddles > 0.0:                           # rough stone with glossy puddles (a noise mask)
            nz = N.new('ShaderNodeTexNoise')
            nz.inputs['Scale'].default_value = 0.35
            nz.inputs['Detail'].default_value = 3.0
            mr = N.new('ShaderNodeMapRange')
            L.new(nz.outputs['Fac'], mr.inputs['Value'])
            mr.inputs['From Min'].default_value = 0.5 - 0.1 * puddles
            mr.inputs['From Max'].default_value = 0.56 - 0.1 * puddles
            mr.inputs['To Min'].default_value = 0.04
            mr.inputs['To Max'].default_value = rough
            L.new(mr.outputs['Result'], b.inputs['Roughness'])
        me.materials.append(m)
        return o

    def dust(self, count=1200, width=14.0, depth=14.0, height=6.0, floor=-1.6, center=None, color='#cfd6e0',
             size=0.006):
        """Motes in the air of the key beam (Max Hay, MTR): tiny, only bright where the light catches them."""
        from .envs_art import _gn_piece
        m = bpy.data.materials.new(PREFIX + 'Dust')
        m['mx_env'] = 1
        b = m.node_tree.nodes.get('Principled BSDF')
        b.inputs['Base Color'].default_value = lin(color) + (1.0,)
        b.inputs['Roughness'].default_value = 0.6
        cen = Vector(center) if center is not None else self.center
        o, mod = _gn_piece('MX Rig Dust', 'Rig_Dust', m, {'Count': count, 'Width': width, 'Depth': depth,
                                                          'Height': height, 'Floor Height': floor, 'Size': size},
                           loc=(cen.x, cen.y, 0.0), style='RIG_DUST')
        o['mx_rig'] = 1
        o.name = PREFIX + 'Dust'
        return o

    def halo(self, loc, radius, color='#dfe8ff', strength=1.5, inner=1.0, outer=2.2, ch='mix', react=0.4):
        """v28: a cold glow behind a disc (XVNI's moon): a card facing the camera whose light peaks just outside the
        disc's rim (inner x radius) and fades to nothing at outer x radius, so the light sits round the circle the
        way a halo does, breathing a little with the channel. It lights nothing (emission only, no shadow)."""
        import bmesh
        bm = bmesh.new()
        bmesh.ops.create_circle(bm, cap_ends=True, radius=radius * outer, segments=96)
        me = bpy.data.meshes.new(PREFIX + 'Halo')
        bm.to_mesh(me)
        bm.free()
        o = bpy.data.objects.new(PREFIX + 'Halo', me)
        E._link(o)
        o['mx_rig'] = 1
        o.location = Vector(loc) + Vector((0.0, radius * 0.25, 0.0))
        o.rotation_euler = (math.pi / 2, 0.0, 0.0)
        o.visible_shadow = False
        o.hide_select = True
        m = bpy.data.materials.new(PREFIX + 'Halo')
        m['mx_env'] = 1
        try:
            m.surface_render_method = 'BLENDED'
        except Exception:
            pass
        nt = m.node_tree
        N, L = nt.nodes, nt.links
        N.clear()
        out = N.new('ShaderNodeOutputMaterial')
        tc = N.new('ShaderNodeTexCoord')
        ln = N.new('ShaderNodeVectorMath')
        ln.operation = 'LENGTH'
        L.new(tc.outputs['Object'], ln.inputs[0])
        up = N.new('ShaderNodeMapRange')              # rises just at the rim (nothing over the disc)
        up.interpolation_type = 'SMOOTHSTEP'
        L.new(ln.outputs['Value'], up.inputs['Value'])
        up.inputs['From Min'].default_value = radius * inner * 0.98
        up.inputs['From Max'].default_value = radius * inner * 1.04
        down = N.new('ShaderNodeMapRange')            # and fades out toward the card's edge
        L.new(ln.outputs['Value'], down.inputs['Value'])
        down.inputs['From Min'].default_value = radius * inner * 1.04
        down.inputs['From Max'].default_value = radius * outer
        down.inputs['To Min'].default_value = 1.0
        down.inputs['To Max'].default_value = 0.0
        sq = N.new('ShaderNodeMath')
        sq.operation = 'POWER'
        L.new(down.outputs['Result'], sq.inputs[0])
        sq.inputs[1].default_value = 2.2
        f = N.new('ShaderNodeMath')
        f.operation = 'MULTIPLY'
        L.new(up.outputs['Result'], f.inputs[0])
        L.new(sq.outputs[0], f.inputs[1])
        em = N.new('ShaderNodeEmission')
        em.inputs['Color'].default_value = lin(color) + (1.0,)
        st = N.new('ShaderNodeValue')
        st.name = st.label = 'MX Halo'
        st.outputs[0].default_value = strength
        k = N.new('ShaderNodeMath')
        k.operation = 'MULTIPLY'
        L.new(f.outputs[0], k.inputs[0])
        L.new(st.outputs[0], k.inputs[1])
        L.new(k.outputs[0], em.inputs['Strength'])
        tr = N.new('ShaderNodeBsdfTransparent')
        add = N.new('ShaderNodeAddShader')
        L.new(em.outputs[0], add.inputs[0])
        L.new(tr.outputs[0], add.inputs[1])
        L.new(add.outputs[0], out.inputs['Surface'])
        me.materials.append(m)
        kn = self.knob('halo', 1.0, 0.0, 4.0, 'The cold halo round the moon (x its strength)')
        o['base_strength'], o['react'] = float(strength), float(react)
        v = {'s': (o, '["base_strength"]'), 'r': (o, '["react"]'), 'h': (self.c, '["%s"]' % kn)}
        expr = 'h * s'
        if ch:
            stage._ensure_channel_props([ch])
            v.update(stage.audio_vars([ch]))
            expr = 'h * s * (0.75 + r * clamp(%s * %sg, 0, 1.2))' % (ch, ch)
        stage.drive(st.outputs[0], 'default_value', expr, v)
        return o

    def grade(self, **d):
        grade(**d)


# ------------------------------------------------------------------------------------ apply
def apply(key, opts=None):
    """The house stage off and rig `key` on, over the set and the Look already built (the Presets call this after
    them). -> the key, or None for an unknown rig."""
    if key not in RIGS:
        return None
    sc = bpy.context.scene
    if bpy.data.objects.get('CAM_Mixxer') is None:
        stage.build_stage(sc.get('mx_palette', 'BLOOD'), sc.render.fps)
    if sc.get('mx_rig') or any(o.get('mx_rig') for o in E.env_objects()):
        remove()                                    # (v28: a rig over a rig replaces it - no lights doubled up)
    house_off(keep_fog=(opts or {}).get('keep_fog'))
    _drop_links()
    R = _Rig(opts)
    RIGS[key][3](R)
    sc['mx_rig'] = key
    sc['mx_rig_opts'] = json.dumps(opts or {})
    from . import layers
    layers.rewire_all()                             # (the rig's dust reads the song like the set's pieces)
    return key


def label(key=None):
    key = key if key is not None else current()
    r = RIGS.get(key)
    return '%s (%s)' % (r[0], r[1]) if r else ''


from . import rigs_list  # noqa: E402,F401  (the artists' rigs themselves: rigs_list.py registers them here)
from . import fxplaylist  # noqa: E402,F401  (v39: the FX Playlist presets' own rig, 'FXP')
