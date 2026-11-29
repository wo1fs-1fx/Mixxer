"""Environments: the set around the visualizers. Each one is built procedurally into the MX_Env collection (no
asset files) and reacts to the audio through simple-expression drivers. The base stage (fog block, wet floor, key and
rim lights, camera rig, post grade) stays; an environment dresses it and retunes fog, floor and reflections.

Here: Void (the house look) and Transparent. The artists' sets (Max Hay, Ducky 3D, CGMatter, Y2K, XVNI, wo1fs: their
techniques, not their scenes) are in envs_art.py and register themselves with the same decorator.

    ENVS[key] = (label, description, icon, builder)
    apply_env(key)           clears the previous environment and builds this one
    recolor(palette)         re-tints environment lights and emissive materials

Knobs live as custom properties on the MX_EnvCtrl empty (the Environment panel draws all of them), so every
environment exposes its own sliders and drivers read them live.
"""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import materials, scene as stage
from .materials import PALETTES, lin

ENV_COLL = 'MX_Env'
CTRL = 'MX_EnvCtrl'
ENVS = {}


def env(key, label, desc, icon='NONE'):
    def deco(fn):
        ENVS[key] = (label, desc, icon, fn)
        return fn
    return deco


# ------------------------------------------------------------------------------------ helpers
def _coll():
    return stage.coll(ENV_COLL)


def _pal():
    return PALETTES.get(bpy.context.scene.get('mx_palette', 'BLOOD'), PALETTES['BLOOD'])


def clear_env():
    fog = bpy.data.objects.get('FX_Fog')
    if fog is not None and fog.animation_data:
        try:
            fog.driver_remove('["base_density"]')  # environments with a 'haze' knob drive the fog density
        except Exception:
            pass
    c = bpy.data.collections.get(ENV_COLL)
    if c is None:
        return
    for o in list(c.objects):
        data = o.data
        if o.animation_data:
            o.animation_data_clear()
        if data is not None and getattr(data, 'animation_data', None):
            data.animation_data_clear()
        bpy.data.objects.remove(o)
        if data is not None and data.users == 0:
            if isinstance(data, bpy.types.Mesh):
                bpy.data.meshes.remove(data)
            elif isinstance(data, bpy.types.Light):
                bpy.data.lights.remove(data)
            elif isinstance(data, bpy.types.Curve):
                bpy.data.curves.remove(data)
    for m in list(bpy.data.materials):
        if m.get('mx_env') and m.users == 0:
            bpy.data.materials.remove(m)
    for g in list(bpy.data.node_groups):
        if g.get('mx_env') and g.users == 0:
            bpy.data.node_groups.remove(g)


def _ctrl(knobs):
    """knobs: [(key, default, min, max, description)] -> the MX_EnvCtrl empty holding them."""
    c = _coll()
    o = bpy.data.objects.new(CTRL, None)
    c.objects.link(o)
    o.empty_display_size = 0.2
    o.hide_viewport = o.hide_render = True
    o['mixxer'] = 1
    o['mx_knobs'] = [k[0] for k in knobs]
    for k, d, lo, hi, desc in knobs:
        o[k] = d
        o.id_properties_ui(k).update(min=lo, max=hi, soft_min=lo, soft_max=hi, description=desc)
    return o


def ctrl():
    return bpy.data.objects.get(CTRL)


def _link(o):
    _coll().objects.link(o)
    o['mixxer'] = 1
    o['mx_env'] = 1
    return o


def _mesh_obj(name, bm, mat=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    if mat is not None:
        me.materials.append(mat)
    o = bpy.data.objects.new(name, me)
    return _link(o)


def _box(bm, center, size, rot_z=0.0):
    m = Matrix.Translation(Vector(center)) @ Matrix.Rotation(rot_z, 4, 'Z') @ Matrix.Diagonal(Vector(size) .to_4d())
    bmesh.ops.create_cube(bm, size=1.0, matrix=m)


def _cyl(bm, p0, p1, r, segs=8, cap=True):
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    ln = d.length
    if ln < 1e-6:
        return
    rot = d.normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4()
    m = Matrix.Translation((p0 + p1) / 2) @ rot
    bmesh.ops.create_cone(bm, cap_ends=cap, segments=segs, radius1=r, radius2=r, depth=ln, matrix=m)


def _mat(name, base='#121315', metal=0.0, rough=0.6, emit=None, strength=0.0):
    m = bpy.data.materials.new(name)
    m['mx_env'] = 1
    m['mixxer'] = 1
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = lin(base) + (1.0,)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    if emit:
        b.inputs['Emission Color'].default_value = lin(emit) + (1.0,)
        b.inputs['Emission Strength'].default_value = strength
    return m


def _grime(m, scale=0.6, dark=0.45):
    """Darken the base colour in noisy patches (worn, dirty metal / stone)."""
    nt = m.node_tree
    b = nt.nodes.get('Principled BSDF')
    tc = nt.nodes.new('ShaderNodeTexCoord')
    nz = nt.nodes.new('ShaderNodeTexNoise')
    nz.inputs['Scale'].default_value = scale
    nz.inputs['Detail'].default_value = 8.0
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    mr = nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = 0.35, 0.7
    mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = dark, 1.0
    nt.links.new(nz.outputs[0], mr.inputs['Value'])
    mul = nt.nodes.new('ShaderNodeMix')
    mul.data_type, mul.blend_type = 'RGBA', 'MULTIPLY'
    fac = next(s for s in mul.inputs if s.identifier == 'Factor_Float')
    fac.default_value = 1.0
    a = next(s for s in mul.inputs if s.identifier == 'A_Color')
    bb = next(s for s in mul.inputs if s.identifier == 'B_Color')
    a.default_value = tuple(b.inputs['Base Color'].default_value)
    cc = nt.nodes.new('ShaderNodeCombineColor')
    for ch in ('Red', 'Green', 'Blue'):
        nt.links.new(mr.outputs[0], cc.inputs[ch])
    nt.links.new(cc.outputs[0], bb)
    nt.links.new(next(s for s in mul.outputs if s.identifier == 'Result_Color'), b.inputs['Base Color'])
    rr = nt.nodes.new('ShaderNodeMapRange')
    rr.inputs['From Min'].default_value, rr.inputs['From Max'].default_value = 0.3, 0.75
    rr.inputs['To Min'].default_value = b.inputs['Roughness'].default_value * 0.7
    rr.inputs['To Max'].default_value = min(1.0, b.inputs['Roughness'].default_value * 1.25)
    nt.links.new(nz.outputs[0], rr.inputs['Value'])
    nt.links.new(rr.outputs[0], b.inputs['Roughness'])
    return m


def _accent_node(m, color, name='MX Accent'):
    """A named RGB node feeding the emission colour, so recolor() can re-tint it."""
    nt = m.node_tree
    n = nt.nodes.new('ShaderNodeRGB')
    n.name = n.label = name
    n.outputs[0].default_value = lin(color) + (1.0,)
    return n


def _light(name, kind, color_role, power, loc, aim=None, cone=20.0, blend=0.3, size=1.0, fog=1.0, rot=None):
    pal = _pal()
    col = {'accent': pal[0], 'hot': pal[1], 'key': pal[4], 'white': '#ffffff', 'warm': '#ffb36c'}.get(color_role,
                                                                                                      color_role)
    d = bpy.data.lights.new(name, kind)
    d.color = lin(col)
    d.energy = power
    if kind == 'SPOT':
        d.spot_size, d.spot_blend, d.shadow_soft_size = math.radians(cone), blend, 0.08
    elif kind == 'AREA':
        d.size = size
    else:
        d.shadow_soft_size = 0.2
    d.volume_factor = fog
    o = bpy.data.objects.new(name, d)
    _link(o)
    o.location = loc
    if aim is not None:
        t = Vector(aim) - Vector(loc)
        o.rotation_euler = t.to_track_quat('-Z', 'Y').to_euler()
    elif rot is not None:
        o.rotation_euler = rot
    o['mx_color_role'] = color_role
    o['base_W'] = power
    return o


def _sunlight(name, color_role, strength, aim_dir, fog=0.4):
    """Directional light shining along aim_dir (e.g. moonlight from behind, toward the camera). fog: how much it
    lights the haze (a sun straight ahead lights all of it at once)."""
    o = _light(name, 'SUN', color_role, strength, (0.0, 0.0, 20.0), fog=fog)
    o.rotation_euler = Vector(aim_dir).to_track_quat('-Z', 'Y').to_euler()
    o.data.angle = math.radians(1.5)
    return o


def _fixtures(points, color, name='MX_Env_Fixtures', r=0.16):
    """Small glowing lenses where the beam lights hang, so the rig reads even between hits."""
    bm = bmesh.new()
    for p in points:
        _cyl(bm, (p[0], p[1], p[2] + 0.12), (p[0], p[1], p[2] - 0.05), r, segs=12)
    m = _mat(name, '#000000')
    b = m.node_tree.nodes['Principled BSDF']
    m.node_tree.links.new(_accent_node(m, color).outputs[0], b.inputs['Emission Color'])
    b.inputs['Emission Strength'].default_value = 6.0
    return _mesh_obj(name, bm, m)


def _drive_light(o, ch, rest=0.2, react=1.0, extra=''):
    """W * (rest + react * channel): dim at rest, full on the hit. W / rest / react are live custom props."""
    o['rest'] = rest
    o['react'] = react
    for k, lo, hi in (('rest', 0.0, 1.0), ('react', 0.0, 4.0), ('base_W', 0.0, 100000.0)):
        o.id_properties_ui(k).update(min=lo, max=hi, soft_min=lo, soft_max=hi)
    stage._ensure_channel_props([ch, 'drop'])
    v = stage.audio_vars([ch])
    v.update({'W': (o, '["base_W"]'), 'rs': (o, '["rest"]'), 're': (o, '["react"]')})
    stage.drive(o.data, 'energy', 'W * (rs + re * clamp(%s * %sg, 0, 1.5))%s' % (ch, ch, extra), v)


def _value_node(m, name, value):
    n = m.node_tree.nodes.new('ShaderNodeValue')
    n.name = n.label = name
    n.outputs[0].default_value = value
    return n


# ------------------------------------------------------------------------------------ base reset
def _reset_base():
    sc = bpy.context.scene
    from . import rigs
    rigs.restore()                      # (v27: a preset's own light, world and grade go; the house stage comes back)
    try:                                # (v42: a Fusion Mix's windows, its FX Drive and colours go - viz/fxp_fuse.py)
        from . import fxp_fuse
        fxp_fuse.clear()
    except Exception as e:
        print('Mixxer Fusion Mixes out:', e)
    if sc.get('mx_sky'):                # a set replaced or tinted the house world: back to black
        stage.world(0.25)
        del sc['mx_sky']
    if 'mx_volsh_before' in sc.keys():  # a set with shafts shadowed the fog (god rays)
        try:
            sc.eevee.use_volumetric_shadows = bool(sc['mx_volsh_before'])
        except Exception:
            pass
        del sc['mx_volsh_before']
    if 'mx_fog_before' in sc.keys():    # a set changed how the fog scatters: its anisotropy back, the accent's tint
        import json
        fm = bpy.data.materials.get('MX_VOL_Fog')
        n = fm.node_tree.nodes.get('MX Fog') if fm is not None and fm.node_tree else None
        if n is not None:
            try:
                was = json.loads(sc['mx_fog_before'])
                n.inputs['Anisotropy'].default_value = float(was['a'])
                pal = PALETTES.get(sc.get('mx_palette', ''))
                n.inputs['Color'].default_value = (lin(pal[3]) + (1.0,)) if pal else tuple(was['c'])
            except Exception as e:
                print('Mixxer fog:', e)
        del sc['mx_fog_before']
    bpy.context.scene.render.film_transparent = False
    materials.set_holdout(False)
    floor = bpy.data.objects.get('MX_Floor')
    if floor is not None:
        floor.hide_render = floor.hide_viewport = False
        floor.location.z = -1.6
    fm = bpy.data.materials.get('MX_Floor_Wet')
    if fm and fm.node_tree.nodes.get('MX Wetness'):
        fm.node_tree.nodes['MX Wetness'].outputs[0].default_value = 0.06
    fog = bpy.data.objects.get('FX_Fog')
    if fog is not None:
        fog.hide_render = fog.hide_viewport = False
        fog['base_density'] = 0.018
        fog.update_tag()
    w = bpy.context.scene.world
    if w and w.node_tree and w.node_tree.nodes.get('MX Reflections'):
        w.node_tree.nodes['MX Reflections'].inputs['Strength'].default_value = 0.25
    for n, W in (('L_Key_Top', 1800.0), ('L_Rim_Accent_L', 700.0), ('L_Rim_Accent_R', 700.0)):
        o = bpy.data.objects.get(n)
        if o is not None:
            o['base_W'] = W
            o.update_tag()


def _fog(density):
    fog = bpy.data.objects.get('FX_Fog')
    if fog is not None:
        fog['base_density'] = density
        fog.update_tag()


def _wetness(v):
    fm = bpy.data.materials.get('MX_Floor_Wet')
    if fm and fm.node_tree.nodes.get('MX Wetness'):
        fm.node_tree.nodes['MX Wetness'].outputs[0].default_value = v


def _floor(show):
    floor = bpy.data.objects.get('MX_Floor')
    if floor is not None:
        floor.hide_render = floor.hide_viewport = not show


def _reflect(v):
    w = bpy.context.scene.world
    if w and w.node_tree and w.node_tree.nodes.get('MX Reflections'):
        w.node_tree.nodes['MX Reflections'].inputs['Strength'].default_value = v


def _ctrl_driver(idb, path, expr, knobs, chans=(), index=-1):
    c = ctrl()
    v = {k: (c, '["%s"]' % k) for k in knobs}
    if chans:
        stage._ensure_channel_props(list(chans))
        v.update(stage.audio_vars(list(chans)))
    stage.drive(idb, path, expr, v, index)


# ------------------------------------------------------------------------------------ 1. void
@env('VOID', 'Void', 'Black void, rolling fog and a wet floor that mirrors the glow (the default)', 'WORLD')
def _void():
    _ctrl([])


# ------------------------------------------------------------------------------------ 2. transparent
@env('TRANSPARENT', 'Transparent', 'No background, floor or fog: only the visualizers, on alpha. Render PNG '
     'frames or a ProRes 4444 video and lay it over your own footage', 'IMAGE_ALPHA')
def _transparent():
    _ctrl([('glow_alpha', 1.0, 0.0, 3.0, 'How solid glow and bloom stay where nothing is behind them')])
    _floor(False)
    _reflect(0.0)
    fog = bpy.data.objects.get('FX_Fog')
    if fog is not None:
        fog.hide_render = fog.hide_viewport = True
    bpy.context.scene.render.film_transparent = True
    materials.set_holdout(True)
    sock = stage.ensure_alpha_step()
    if sock is not None:
        _ctrl_driver(sock, 'default_value', 'glow_alpha', ['glow_alpha'])


# ------------------------------------------------------------------------------------ apply / recolor
# environments that need another camera than most Looks use: (height, look-at height ...), set by envs_art
CAM_HINTS = {}


def _cam_restore():
    import json
    sc = bpy.context.scene
    cam = bpy.data.objects.get('MX_CamCtrl')
    raw = sc.get('mx_cam_before')
    if raw and cam is not None:
        try:
            for k, v in json.loads(raw).items():
                if k in cam.keys():
                    cam[k] = v
            cam.update_tag()
        except Exception:
            pass
    if 'mx_cam_before' in sc.keys():
        del sc['mx_cam_before']


def apply_camera_hint(key=None):
    """Lower the camera for an environment that needs it (remembering the Look's framing to put back later)."""
    import json
    sc = bpy.context.scene
    key = key or sc.get('mx_env', 'VOID')
    hint = CAM_HINTS.get(key)
    cam = bpy.data.objects.get('MX_CamCtrl')
    if not hint or cam is None:
        return
    if not sc.get('mx_cam_before'):
        sc['mx_cam_before'] = json.dumps({k: float(cam[k]) for k in hint if k in cam.keys()})
    for k, v in hint.items():
        if k in cam.keys():
            cam[k] = v
    cam.update_tag()


ORDER = ['VOID', 'TRANSPARENT']
HOUSE = list(ORDER)                     # (older code: the house sets)
# the sets before v23 (removed): the nearest set now, for what still names them (Suggest Look's prompts file you
# may have edited). A file or My Look that used one gets Void when its set is built again.
LEGACY = {'INDUSTRIAL': 'MONOLITH', 'LASERS': 'MONOLITH', 'TUNNEL': 'MONOLITH', 'RUINS': 'CRYPT',
          'STAGE': 'BLOCKS', 'GRID': 'BLOCKS', 'CROWD': 'BLOCKS', 'CANDY': 'BLOCKS', 'DISCO': 'BLOCKS',
          'CITY': 'TUBES', 'SPACE': 'BLACKSUN', 'DESERT': 'BLACKSUN', 'CHROME': 'BLACKSUN', 'AURORA': 'FRACTAL',
          'OCEAN': 'VOID', 'MEADOW': 'VOID', 'WHITE': 'VOID', 'SKY': 'VOID'}


def current_key(key):
    """A set's key as it is now (an old set's: the nearest new one)."""
    return LEGACY.get(key, key)
GROUPS = [('Basics', ['VOID', 'TRANSPARENT'])]          # the Environment panel's sections, envs_art adds its own

# ------------------------------------------------------------------------------------ grade + accent per set
POST_HINTS = {}       # environment -> the grade it wants: exposure, vignette, grain, bloom, threshold, saturation, look
PAL_HINTS = {}        # environment -> an accent that suits it (used while the song has one of the house accents)
HOUSE_PALETTES = ('BLOOD', 'EMBER', 'SICK', 'STEEL', 'MOON', 'TOXIC')
_POST_SOCK = {'vignette': ('MX Vignette', 'Factor'), 'grain': ('MX Grain', 'Factor'),
              'bloom': ('MX Bloom', 'Strength'), 'threshold': ('MX Bloom', 'Threshold'),
              'saturation': ('MX Saturation', 'Saturation'), 'dispersion': ('MX Dispersion', 'Dispersion')}


def _post_sock(key):
    nt = getattr(bpy.context.scene, 'compositing_node_group', None)
    n = nt.nodes.get(_POST_SOCK[key][0]) if nt is not None else None
    if n is None:
        return None
    try:
        return stage._sock(n.inputs, _POST_SOCK[key][1])
    except StopIteration:
        return None


def _post_get(keys):
    sc = bpy.context.scene
    out = {}
    for k in keys:
        if k == 'exposure':
            out[k] = float(sc.get('mx_exposure', -0.2))
        elif k == 'look':
            out[k] = sc.view_settings.look
        elif k in _POST_SOCK:
            s = _post_sock(k)
            if s is not None:
                out[k] = float(s.default_value)
    return out


def _post_set(d):
    sc = bpy.context.scene
    for k, v in d.items():
        if k == 'exposure':
            sc['mx_exposure'] = float(v)
            sc.update_tag()
        elif k == 'look':
            try:
                sc.view_settings.look = v
            except Exception:
                pass
        elif k in _POST_SOCK:
            s = _post_sock(k)
            if s is not None:
                s.default_value = v


def _post_restore():
    import json
    sc = bpy.context.scene
    raw = sc.get('mx_post_before')
    if raw:
        try:
            _post_set(json.loads(raw))
        except Exception:
            pass
    if 'mx_post_before' in sc.keys():
        del sc['mx_post_before']


def apply_post_hint(key):
    """A set's own grade (the grade before it is remembered and comes back with the next set)."""
    import json
    hint = POST_HINTS.get(key)
    if not hint:
        return
    sc = bpy.context.scene
    sc['mx_post_before'] = json.dumps(_post_get(list(hint)))
    _post_set(hint)


def apply_palette_hint(key):
    """A set brings an accent that suits it while the song wears one of the house accents; going back to a set
    without one puts that accent back. An accent you pick yourself while in a set is yours: it is what comes back
    (and a set never replaces a custom accent)."""
    sc = bpy.context.scene
    st = getattr(sc, 'mixxer', None)
    if st is None:
        return
    cur = sc.get('mx_palette', 'BLOOD')
    want = PAL_HINTS.get(key)
    hinted = sc.get('mx_pal_hinted')
    if hinted is None and sc.get('mx_pal_before') and cur in ('CANDY', 'AQUA', 'GOLD', 'HOLO'):
        hinted = cur                    # (a file from before v23: one of the bright sets brought this accent)
    by_hint = hinted is not None and cur == hinted          # still the accent the last set brought
    if not by_hint:
        for k in ('mx_pal_before', 'mx_pal_hinted'):
            if k in sc.keys():
                del sc[k]
    try:
        if want and (by_hint or cur in HOUSE_PALETTES):
            if not by_hint:
                sc['mx_pal_before'] = cur
            if want != cur:
                st.palette = want
            sc['mx_pal_hinted'] = want
        elif not want and by_hint:
            before = sc.get('mx_pal_before')
            if before and before != cur:
                st.palette = before
            for k in ('mx_pal_before', 'mx_pal_hinted'):
                if k in sc.keys():
                    del sc[k]
    except Exception as e:
        print('Mixxer: accent for %s: %s' % (key, e))


def apply_env(key):
    if key not in ENVS:
        key = 'VOID'
    if bpy.data.objects.get('CAM_Mixxer') is None:
        stage.build_stage(bpy.context.scene.get('mx_palette', 'BLOOD'), bpy.context.scene.render.fps)
    clear_env()
    _reset_base()
    _cam_restore()
    _post_restore()
    apply_palette_hint(key)
    ENVS[key][3]()
    bpy.context.scene['mx_env'] = key
    apply_camera_hint(key)
    apply_post_hint(key)
    from . import layers
    layers.rewire_all()
    try:                            # Blender's output: ProRes 4444 with alpha for the Transparent set, MP4 after it
        from .. import output
        output.match_alpha(bpy.context.scene)
    except Exception as e:
        print('Mixxer output preset:', e)
    return key


def relink():
    """After a song is baked: the set's drivers that count the song's bars (its tempo map) count them again."""
    try:
        envs_art.relink()
    except Exception as e:
        print('Mixxer set drivers:', e)
    for m in (envs_v26a, envs_v26b, envs_v27):      # (v26's and v27's sets: their own after-bake work, if any)
        try:
            fn = getattr(m, 'relink', None)
            if fn is not None:
                fn()
        except Exception as e:
            print('Mixxer set drivers (v26):', e)


def env_objects():
    c = bpy.data.collections.get(ENV_COLL)
    return list(c.objects) if c else []


def recolor(palette):
    pal = PALETTES.get(palette, PALETTES['BLOOD'])
    roles = {'accent': pal[0], 'hot': pal[1], 'key': pal[4]}
    for o in env_objects():
        r = o.get('mx_color_role')
        if o.type == 'LIGHT' and r in roles:
            o.data.color = lin(roles[r])
        if o.type == 'MESH':
            for m in o.data.materials:
                if m is None or not m.node_tree:
                    continue
                n = m.node_tree.nodes.get('MX Accent')
                if n is not None and n.type == 'RGB':
                    n.outputs[0].default_value = lin(pal[0]) + (1.0,)
                n = m.node_tree.nodes.get('MX Hot')
                if n is not None and n.type == 'RGB':
                    n.outputs[0].default_value = lin(pal[1]) + (1.0,)
        if o.get('mx_style'):
            from . import layers
            mo = layers.viz_mod(o)
            mat = layers.get_input(mo, 'Material') if mo else None
            if mat is not None:
                materials.set_palette(mat, palette)


# the artists' sets: their techniques as the driving force (envs_art.py)
from . import envs_art  # noqa: E402
ORDER += envs_art.ORDER
GROUPS += envs_art.GROUPS
CAM_HINTS.update(envs_art.CAM)
POST_HINTS.update(envs_art.POST)
PAL_HINTS.update(envs_art.PALETTE)


# v26: the artists' tunnels, corridors and rows (envs_v26a.py: the tunnels; envs_v26b.py: the rooms and rows)
from . import envs_v26a, envs_v26b, envs_v27  # noqa: E402  (v27: the sets from the artists' skills)
for _m in (envs_v26a, envs_v26b, envs_v27):
    ORDER += _m.ORDER
    for _a, _ks in _m.GROUPS:            # an artist already listed gets the new sets in its own section
        _g = next((g for g in GROUPS if g[0] == _a), None)
        if _g is None:
            GROUPS.append((_a, list(_ks)))
        else:
            _g[1].extend(_ks)
    CAM_HINTS.update(_m.CAM)
    POST_HINTS.update(_m.POST)
    PAL_HINTS.update(_m.PALETTE)
