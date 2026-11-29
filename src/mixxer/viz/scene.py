"""The Mixxer stage, in the house look: black world (dim reflections only), fog block, wet dark floor, few
coloured lights from above and behind (driven by the audio), a beat-synced camera rig and a gritty post grade.

Everything is named MX_* / L_* / CAM_* / FX_* and carries obj['mixxer'] so re-running never duplicates. Live knobs:
  MX_CamCtrl custom props  mode, bars_per_orbit, orbit_dir, orbit_offset, radius, height, target_z, lens,
                           punch, shake, drift
  lights                   base_W (designed power) and react (how much the channel drives it)
  FX_Fog                   base_density, react (bass swell)
  COMP_Mixxer nodes        MX Bloom, MX Dispersion, MX Vignette, MX Grain
"""
import math

import bpy
from mathutils import Vector

from .materials import PALETTES, fog_material, floor_material, lin

STAGE = 'MX_Stage'
CAMS = 'MX_Camera'


def coll(name, parent=None):
    sc = bpy.context.scene
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in {x.name for x in sc.collection.children_recursive}:
        (parent or sc.collection).children.link(c)
    return c


def _obj(name, data, to):
    o = bpy.data.objects.get(name)
    if o is None:
        o = bpy.data.objects.new(name, data)
        to.objects.link(o)
    o['mixxer'] = 1
    return o


# ------------------------------------------------------------------------------------ drivers (simple expressions)
def drive(idb, path, expr, vars_, index=-1):
    """vars_: {name: (id, data_path)}. Simple expression only (no Auto Run needed)."""
    if index >= 0:
        try:
            idb.driver_remove(path, index)
        except Exception:
            pass
        fc = idb.driver_add(path, index)
    else:
        try:
            idb.driver_remove(path)
        except Exception:
            pass
        fc = idb.driver_add(path)
    d = fc.driver
    d.type = 'SCRIPTED'
    for v in list(d.variables):
        d.variables.remove(v)
    for nm, (ident, dp) in vars_.items():
        var = d.variables.new()
        var.name = nm
        var.type = 'SINGLE_PROP'
        var.targets[0].id_type = 'OBJECT' if isinstance(ident, bpy.types.Object) else 'SCENE' \
            if isinstance(ident, bpy.types.Scene) else var.targets[0].id_type
        var.targets[0].id = ident
        var.targets[0].data_path = dp
    d.expression = expr
    # the targets' evaluated copies must have the (maybe just created) properties before the driver first runs:
    # a driver that fails once is switched off for good
    for ident, dp in vars_.values():
        try:
            ident.update_tag()
        except Exception:
            pass
    try:
        d.is_valid = True
    except Exception:
        pass
    return fc


def audio_vars(ch_names):
    ctrl = bpy.data.objects.get('AUDIO_CTRL')
    out = {}
    for n in ch_names:
        out[n] = (ctrl, '["%s"]' % n)
        out[n + 'g'] = (ctrl, '["%s_gain"]' % n)
    return out


def _ensure_channel_props(names):
    ctrl = bpy.data.objects.get('AUDIO_CTRL')
    if ctrl is None:
        ctrl = bpy.data.objects.new('AUDIO_CTRL', None)
        coll('MX_Control').objects.link(ctrl)
        ctrl.hide_viewport = ctrl.hide_render = True
    for n in names:
        if n not in ctrl.keys():
            ctrl[n] = 0.0
        if n + '_gain' not in ctrl.keys():
            ctrl[n + '_gain'] = 1.0
    return ctrl


# ------------------------------------------------------------------------------------ world, fog, floor
def world(reflect=0.25):
    sc = bpy.context.scene
    w = bpy.data.worlds.get('MX_World') or bpy.data.worlds.new('MX_World')
    w['mixxer'] = 1
    sc.world = w
    nt = w.node_tree
    N, L = nt.nodes, nt.links
    N.clear()
    out = N.new('ShaderNodeOutputWorld')
    bg = N.new('ShaderNodeBackground')
    bg.inputs['Color'].default_value = (0.0, 0.0, 0.0, 1.0)
    # reflections only: a soft overhead gradient that metal and the wet floor can pick up
    tc = N.new('ShaderNodeTexCoord')
    sep = N.new('ShaderNodeSeparateXYZ')
    L.new(tc.outputs['Generated'], sep.inputs[0])
    mr = N.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = 0.45, 1.0
    L.new(sep.outputs['Z'], mr.inputs['Value'])
    ref = N.new('ShaderNodeBackground')
    ref.name = 'MX Reflections'
    ref.inputs['Color'].default_value = lin('#b9c4d6') + (1.0,)
    ref.inputs['Strength'].default_value = reflect
    mul = N.new('ShaderNodeMath')
    mul.operation = 'MULTIPLY'
    L.new(mr.outputs[0], mul.inputs[0])
    mul.inputs[1].default_value = 1.0
    lp = N.new('ShaderNodeLightPath')
    mx = N.new('ShaderNodeMixShader')
    mfac = N.new('ShaderNodeMath')
    mfac.operation = 'MULTIPLY'
    L.new(lp.outputs['Is Glossy Ray'], mfac.inputs[0])
    L.new(mul.outputs[0], mfac.inputs[1])
    L.new(mfac.outputs[0], mx.inputs['Fac'])
    L.new(bg.outputs[0], mx.inputs[1])
    L.new(ref.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], out.inputs['Surface'])
    return w


def fog(density=0.018, anisotropy=0.62, color='#e7e7e7', react=0.6):
    c = coll(STAGE)
    me = bpy.data.meshes.get('FX_Fog') or _cube_mesh('FX_Fog')
    o = _obj('FX_Fog', me, c)
    o.scale = (60.0, 60.0, 24.0)
    o.location = (0.0, 6.0, 9.0)
    o.display_type = 'BOUNDS'
    o.hide_select = True
    mat = fog_material(density, anisotropy, color)
    if not o.data.materials:
        o.data.materials.append(mat)
    else:
        o.data.materials[0] = mat
    o['base_density'] = density
    o['react'] = react
    for k, lo, hi in (('base_density', 0.0, 0.3), ('react', 0.0, 4.0)):
        o.id_properties_ui(k).update(min=lo, max=hi, soft_min=lo, soft_max=hi)
    _ensure_channel_props(['bass', 'kick'])
    v = audio_vars(['bass'])
    v['b'] = (o, '["base_density"]')
    v['r'] = (o, '["react"]')
    vs = mat.node_tree.nodes['MX Fog']
    drive(vs.inputs['Density'], 'default_value', 'b * (1 + r * bass * bassg)', v)
    return o


def _cube_mesh(name):
    import bmesh
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bm.to_mesh(me)
    bm.free()
    return me


def floor(size=120.0, z=-1.6):
    c = coll(STAGE)
    me = bpy.data.meshes.get('MX_Floor')
    if me is None:
        import bmesh
        me = bpy.data.meshes.new('MX_Floor')
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=size / 2)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(floor_material())
    o = _obj('MX_Floor', me, c)
    o.location = (0.0, 10.0, z)
    o.hide_select = True
    return o


# ------------------------------------------------------------------------------------ lights
def _light(name, kind, color, power, loc, aim=(0, 0, 0), cone=45.0, blend=0.5, size=1.0, radius=0.15, fog=True):
    c = coll(STAGE)
    d = bpy.data.lights.get(name)
    if d is None or d.type != kind:
        d = bpy.data.lights.new(name, kind)
    d.color = lin(color)
    d.energy = power
    if kind == 'SPOT':
        d.spot_size, d.spot_blend, d.shadow_soft_size = math.radians(cone), blend, radius
    elif kind == 'AREA':
        d.size = size
        d.shape = 'RECTANGLE'
        d.size_y = size * 0.15
    else:
        d.shadow_soft_size = radius
    d.volume_factor = 1.0 if fog else 0.0
    o = _obj(name, d, c)
    o.location = loc
    t = Vector(aim) - Vector(loc)
    o.rotation_euler = t.to_track_quat('-Z', 'Y').to_euler()
    o.visible_volume_scatter = fog
    o['base_W'] = power
    return o


def lights(palette='BLOOD'):
    acc, hot, base, fogc, key = PALETTES[palette][:5]
    _ensure_channel_props(['kick', 'bass', 'snare', 'drop'])
    out = []
    k = _light('L_Key_Top', 'SPOT', key, 1800.0, (0.0, 1.0, 9.0), (0, 0, 0), cone=42, blend=0.7, radius=0.6)
    out.append((k, 'kick', 0.35, 1.0))
    r1 = _light('L_Rim_Accent_L', 'SPOT', acc, 700.0, (-7.0, 9.0, 6.5), (0, 0, 0), cone=30, blend=0.8, radius=0.3)
    r2 = _light('L_Rim_Accent_R', 'SPOT', acc, 700.0, (7.0, 9.0, 6.5), (0, 0, 0), cone=30, blend=0.8, radius=0.3)
    for r in (r1, r2):
        r.data.volume_factor = 0.45
    out += [(r1, 'bass', 0.25, 1.0), (r2, 'bass', 0.25, 1.0)]
    s = _light('L_Strobe', 'AREA', hot, 500.0, (0.0, 3.0, 6.5), (0, 3, 0), size=10.0, fog=False)
    s.data.specular_factor = 0.0  # a flash fill: its rectangle must not show up mirrored in the wet floor
    out.append((s, 'snare', 0.0, 1.0))
    kk = _light('L_Kicker_Cool', 'AREA', '#76adff', 120.0, (-5.0, -4.0, 1.5), (0, 0, 0.5), size=2.0, fog=False)
    kk.data.specular_factor = 0.25
    out.append((kk, None, 1.0, 0.0))
    for o, ch, rest, react in out:
        o['rest'] = rest
        o['react'] = react
        o['channel'] = ch or ''
        o.id_properties_ui('rest').update(min=0.0, max=1.0, soft_min=0.0, soft_max=1.0)
        o.id_properties_ui('react').update(min=0.0, max=4.0, soft_min=0.0, soft_max=4.0)
        o.id_properties_ui('base_W').update(min=0.0, max=20000.0, soft_min=0.0, soft_max=8000.0)
        if ch:
            v = audio_vars([ch, 'drop'])
            v['W'] = (o, '["base_W"]')
            v['rest'] = (o, '["rest"]')
            v['re'] = (o, '["react"]')
            # dim at rest, full on a hit; a little hotter in the drop
            drive(o.data, 'energy', 'W * (rest + re * clamp(%s * %sg, 0, 1.5)) * (1 + 0.25 * drop)' % (ch, ch), v)
        else:
            drive(o.data, 'energy', 'W', {'W': (o, '["base_W"]')})
    return [o for o, *_ in out]


def set_light_colors(palette):
    acc, hot, base, fogc, key = PALETTES.get(palette, PALETTES['BLOOD'])[:5]
    for n, c in (('L_Key_Top', key), ('L_Rim_Accent_L', acc), ('L_Rim_Accent_R', acc), ('L_Strobe', hot)):
        o = bpy.data.objects.get(n)
        if o and o.type == 'LIGHT':
            o.data.color = lin(c)
    m = bpy.data.materials.get('MX_VOL_Fog')
    if m and m.node_tree.nodes.get('MX Fog'):
        m.node_tree.nodes['MX Fog'].inputs['Color'].default_value = lin(fogc) + (1.0,)


# ------------------------------------------------------------------------------------ camera rig
CAM_KNOBS = [
    # key, default, min, max, description
    ('mode', 0, 0, 4, '0 orbit (beat-synced), 1 static front, 2 slow drift, 3 tunnel (inside, looking down +Y), '
                      '4 orbit following the song (orbit_phase, baked by orbits.py)'),
    ('bars_per_orbit', 16.0, 1.0, 128.0, 'Bars for one full turn around the stage'),
    ('orbit_dir', 1.0, -1.0, 1.0, '1 counter-clockwise, -1 clockwise'),
    ('orbit_offset', 0.0, -180.0, 180.0, 'Start angle of the orbit (degrees)'),
    ('orbit_range', 40.0, 0.0, 360.0, 'Orbit swing in degrees (360 = full circle)'),
    ('orbit_kick', 0.0, 0.0, 45.0, 'Full-circle orbit: degrees every kick pushes the camera on round, eased (v30: '
                                   'the steady turn keeps going, the kicks drive it on)'),
    ('radius', 11.0, 1.0, 80.0, 'Distance from the centre'),
    ('height', 1.2, -10.0, 30.0, 'Camera height'),
    ('target_z', 0.4, -10.0, 20.0, 'Height the camera looks at'),
    ('lens', 32.0, 8.0, 200.0, 'Focal length (mm)'),      # (v55: 8 to 200, what the presets use; typed: 1 to 1000)
    ('punch', 0.06, 0.0, 0.6, 'Dolly-in on the kick (share of the radius)'),
    ('shake', 0.03, 0.0, 0.5, 'Camera shake on the snare (metres)'),
    ('drift', 0.35, 0.0, 3.0, 'Slow sway in metres (drift mode and orbit)'),
    ('drop_zoom', 0.12, -0.5, 0.5, 'Extra dolly-in while the drop plays'),
]

CAM_HARD = {'lens': (1.0, 1000.0)}       # (the limits of what can be typed, where wider than the slider)


def camera_rig():
    c = coll(CAMS)
    ctrl = _obj('MX_CamCtrl', None, c)
    ctrl.empty_display_type = 'CUBE'
    ctrl.empty_display_size = 0.15
    ctrl.hide_viewport = True
    for k, d, lo, hi, desc in CAM_KNOBS:
        if k not in ctrl.keys():
            ctrl[k] = d
        # (v55: the lens may be typed past its slider - a preset's 200 mm no longer snaps to the slider's end the
        # first time the slider is touched)
        hlo, hhi = CAM_HARD.get(k, (lo, hi))
        ctrl.id_properties_ui(k).update(min=hlo, max=hhi, soft_min=lo, soft_max=hi, description=desc)
    tgt = _obj('MX_CamTarget', None, c)
    tgt.empty_display_size = 0.2
    piv = _obj('MX_CamPivot', None, c)
    piv.empty_display_size = 0.3
    cd = bpy.data.cameras.get('CAM_Mixxer') or bpy.data.cameras.new('CAM_Mixxer')
    cd.clip_start, cd.clip_end, cd.sensor_width = 0.05, 600.0, 36.0
    cam = _obj('CAM_Mixxer', cd, c)
    cam.parent = piv
    for con in list(cam.constraints):
        cam.constraints.remove(con)
    tr = cam.constraints.new('TRACK_TO')
    tr.target, tr.track_axis, tr.up_axis = tgt, 'TRACK_NEGATIVE_Z', 'UP_Y'
    bpy.context.scene.camera = cam
    _ensure_channel_props(['beat', 'kick', 'snare', 'drop'])
    ac = bpy.data.objects.get('AUDIO_CTRL')
    if 'mx_bpb' not in ac.keys():
        ac['mx_bpb'] = 4   # beats per bar (the song's time signature), so 'bars per orbit' counts real bars
    # short variable names: driver expressions are limited to 256 characters and must stay 'simple expressions'
    short = {'m': 'mode', 'n': 'bars_per_orbit', 'd': 'orbit_dir', 'o': 'orbit_offset', 'r': 'orbit_range',
             'R': 'radius', 'h': 'height', 't': 'target_z', 'p': 'punch', 's': 'shake', 'dr': 'drift',
             'z': 'drop_zoom'}
    V = {k: (ctrl, '["%s"]' % v) for k, v in short.items()}
    V.update({'b': (ac, '["beat"]'), 'k': (ac, '["kick"]'), 'kg': (ac, '["kick_gain"]'), 'sn': (ac, '["snare"]'),
              'dp': (ac, '["drop"]'), 'q': (ac, '["mx_bpb"]')})
    pivot_driver(ctrl)
    drive(cam, 'location', '(m==3)*(s*sn*sin(b*17))+(m!=3)*(dr*sin(b/16*6.283185)+s*sn*sin(b*23))', V, 0)
    drive(cam, 'location', '(m==3)*(-R*0.15)+(m!=3)*(-R*(1-p*clamp(k*kg,0,1.2)-z*dp))', V, 1)
    drive(cam, 'location', '(m==3)*(t+s*sn*sin(b*13))+(m!=3)*(h+0.25*dr*sin(b/24*6.283185)+s*sn*sin(b*19))', V, 2)
    drive(tgt, 'location', '(m==3)*R*2', V, 1)
    drive(tgt, 'location', 't', V, 2)
    V['lens'] = (ctrl, '["lens"]')
    drive(cd, 'lens', 'lens', V)
    return cam, ctrl


def has_bars(ac):
    """AUDIO_CTRL carries the baked 'bar' channel (the tempo map's bar count): bar-based drivers can use it."""
    try:
        return ac is not None and 'bar' in list(ac.get('mx_channels') or []) and 'bar' in ac.keys()
    except Exception:
        return False


def pivot_driver(ctrl):
    """The pivot's spin: orbit swings over r degrees (r >= 359: full turns, B / n of a turn with B the song's bar
    count, so every turn starts on a downbeat through tempo changes and 7/8 bars; songs baked before tempo maps:
    b / (q n) with q beats per bar), drift sways, static and tunnel hold still, mode 4 turns by the baked
    orbit_phase (revolutions: the orbit that follows the song, orbits.py). Rewritten whenever a preset is applied
    or a song is baked, so files made before mode 4 get it too."""
    piv = bpy.data.objects.get('MX_CamPivot')
    ac = bpy.data.objects.get('AUDIO_CTRL')
    if piv is None or ac is None or ctrl is None:
        return None
    if 'orbit_phase' not in ctrl.keys():
        ctrl['orbit_phase'] = 0.0
    try:
        ctrl.id_properties_ui('mode').update(min=0, max=4, soft_min=0, soft_max=4)
    except Exception:
        pass
    if 'orbit_kick' not in ctrl.keys():             # (v30: a file made before it)
        ctrl['orbit_kick'] = 0.0
    if 'kick_acc' not in ac.keys():                 # (the kicks added up: a song baked without hits)
        ac['kick_acc'] = 0.0
    short = {'m': 'mode', 'n': 'bars_per_orbit', 'd': 'orbit_dir', 'o': 'orbit_offset', 'r': 'orbit_range',
             'ph': 'orbit_phase', 'kk': 'orbit_kick'}
    V = {k: (ctrl, '["%s"]' % v) for k, v in short.items()}
    V.update({'b': (ac, '["beat"]'), 'q': (ac, '["mx_bpb"]'), 'ka': (ac, '["kick_acc"]')})
    if has_bars(ac):
        V['B'] = (ac, '["bar"]')
        turn = 'B/n'
    else:
        turn = 'b/(q*n)'
    return drive(piv, 'rotation_euler', '(m==0)*(o*0.017453+d*(r*0.017453*sin(%s*6.283185)*(r<359)+'
                 '(%s*6.283185+ka*kk*0.017453)*(r>=359)))+(m==2)*(o*0.017453+0.12*sin(b/32*3.141593))+'
                 '(m==4)*(o*0.017453+d*ph*6.283185)' % (turn, turn), V, 2)


# ------------------------------------------------------------------------------------ render + post
def render_settings(fps=24, res=(1920, 1080)):
    sc = bpy.context.scene
    r = sc.render
    r.engine = 'BLENDER_EEVEE'
    r.resolution_x, r.resolution_y, r.resolution_percentage = res[0], res[1], 100
    r.fps, r.fps_base = int(fps), 1.0
    ee = sc.eevee
    ee.taa_render_samples = 48
    ee.taa_samples = 16
    try:
        ee.volumetric_tile_size = '8'
        ee.volumetric_samples = 64
        ee.volumetric_end = 120.0
        ee.volumetric_sample_distribution = 0.8
        ee.use_volumetric_shadows = False
    except Exception:
        pass
    try:
        ee.use_raytracing = True
        ee.ray_tracing_method = 'SCREEN'
    except Exception:
        pass
    vs = sc.view_settings
    vs.view_transform = 'AgX'
    try:
        vs.look = 'AgX - Medium High Contrast'
    except Exception:
        pass
    vs.exposure = -0.2
    r.use_compositing = True


def _sock(socks, name):
    return next(s for s in socks if s.name == name and s.enabled)


def compositor(bloom=0.45, threshold=0.85, dispersion=0.014, vignette=0.5, grain=0.5):
    """House 'grit' grade with named knobs. Blender 5.2 compositor: a node group with an Image output."""
    sc = bpy.context.scene
    old = getattr(sc, 'compositing_node_group', None)
    if old is not None and old.name.startswith('COMP_Mixxer'):
        nt = old
        nt.nodes.clear()
    else:
        if old is not None:
            old.use_fake_user = True
        nt = bpy.data.node_groups.new('COMP_Mixxer', 'CompositorNodeTree')
        nt.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        sc.compositing_node_group = nt
    nt['mixxer'] = 1
    sc.render.use_compositing = True
    N, L = nt.nodes, nt.links
    rl, out, view = N.new('CompositorNodeRLayers'), N.new('NodeGroupOutput'), N.new('CompositorNodeViewer')
    gl = N.new('CompositorNodeGlare')
    gl.name = 'MX Bloom'
    gl.inputs['Type'].default_value, gl.inputs['Quality'].default_value = 'Bloom', 'High'
    gl.inputs['Threshold'].default_value = threshold
    gl.inputs['Strength'].default_value = bloom
    gl.inputs['Size'].default_value = 0.6
    ld = N.new('CompositorNodeLensdist')
    ld.name = 'MX Dispersion'
    ld.inputs['Type'].default_value = 'Radial'
    ld.inputs['Dispersion'].default_value = dispersion
    L.new(rl.outputs['Image'], gl.inputs['Image'])
    L.new(gl.outputs['Image'], ld.inputs['Image'])
    cur = ld.outputs['Image']
    hs = N.new('CompositorNodeHueSat')
    hs.name = 'MX Saturation'
    hs.inputs['Saturation'].default_value = 0.9
    L.new(cur, hs.inputs['Image'])
    cur = hs.outputs['Image']
    mx = N.new('ShaderNodeMix')
    mx.name = 'MX Vignette'
    mx.data_type, mx.blend_type = 'RGBA', 'MULTIPLY'
    _sock(mx.inputs, 'Factor').default_value = vignette
    L.new(cur, _sock(mx.inputs, 'A'))
    L.new(vignette_mask(nt, rl.outputs['Image']), _sock(mx.inputs, 'B'))
    cur = _sock(mx.outputs, 'Result')
    try:
        ic, wn, mr, mg = (N.new('CompositorNodeImageCoordinates'), N.new('ShaderNodeTexWhiteNoise'),
                          N.new('ShaderNodeMapRange'), N.new('ShaderNodeMix'))
        mg.name = 'MX Grain'
        wn.noise_dimensions = '4D'
        wn.inputs['W'].driver_add('default_value').driver.expression = 'frame'
        mr.inputs['To Min'].default_value = 0.82
        mg.data_type, mg.blend_type = 'RGBA', 'MULTIPLY'
        _sock(mg.inputs, 'Factor').default_value = grain
        L.new(ic.outputs[0], wn.inputs['Vector'])
        L.new(wn.outputs['Value'], mr.inputs['Value'])
        L.new(cur, _sock(mg.inputs, 'A'))
        L.new(mr.outputs['Result'], _sock(mg.inputs, 'B'))
        cur = _sock(mg.outputs, 'Result')
    except Exception as e:
        print('Mixxer: grain skipped:', e)
    L.new(cur, out.inputs['Image'])
    L.new(cur, view.inputs['Image'])
    ensure_alpha_step(nt)
    return nt


def vignette_mask(nt, img):
    """A soft elliptical vignette computed from the pixel position (no blur: cheap enough for the live viewport
    compositor). Same shape as the old blurred ellipse: 95 % x 86 % of the frame, soft over about a fifth."""
    N, L = nt.nodes, nt.links
    ic = N.new('CompositorNodeImageCoordinates')
    ic.name = 'MX Vignette Coords'
    L.new(img, ic.inputs[0])
    sep = N.new('ShaderNodeSeparateXYZ')
    L.new(ic.outputs['Normalized'], sep.inputs[0])
    parts = []
    for out, half in ((sep.outputs['X'], 0.475), (sep.outputs['Y'], 0.43)):
        a = N.new('ShaderNodeMath')
        a.operation = 'SUBTRACT'
        L.new(out, a.inputs[0])
        a.inputs[1].default_value = 0.5
        b = N.new('ShaderNodeMath')
        b.operation = 'DIVIDE'
        L.new(a.outputs[0], b.inputs[0])
        b.inputs[1].default_value = half
        parts.append(b.outputs[0])
    cx = N.new('ShaderNodeCombineXYZ')
    L.new(parts[0], cx.inputs[0])
    L.new(parts[1], cx.inputs[1])
    ln = N.new('ShaderNodeVectorMath')
    ln.operation = 'LENGTH'
    L.new(cx.outputs[0], ln.inputs[0])
    mr = N.new('ShaderNodeMapRange')
    mr.interpolation_type = 'SMOOTHSTEP'
    L.new(ln.outputs['Value'], mr.inputs['Value'])
    mr.inputs['From Min'].default_value = 0.78
    mr.inputs['From Max'].default_value = 1.26
    mr.inputs['To Min'].default_value = 1.0
    mr.inputs['To Max'].default_value = 0.0
    cc = N.new('CompositorNodeCombineColor')
    for ch in ('Red', 'Green', 'Blue'):
        L.new(mr.outputs['Result'], cc.inputs[ch])
    return cc.outputs['Image']


def fast_vignette(nt=None):
    """Older grades blurred an ellipse mask by 400 px for the vignette: swap in the computed one (the viewport
    compositor runs it on every redraw). -> True when it changed something."""
    nt = nt or getattr(bpy.context.scene, 'compositing_node_group', None)
    if nt is None:
        return False
    mx = nt.nodes.get('MX Vignette')
    if mx is None:
        return False
    try:
        b = _sock(mx.inputs, 'B')
    except StopIteration:
        return False
    if not b.links:
        return False
    src = b.links[0].from_node
    if src.bl_idname != 'CompositorNodeCombineColor' or not src.inputs['Red'].links:
        return False
    blur = src.inputs['Red'].links[0].from_node
    if blur.bl_idname != 'CompositorNodeBlur':
        return False
    em = blur.inputs['Image'].links[0].from_node if blur.inputs['Image'].links else None
    rl = next((n for n in nt.nodes if n.bl_idname == 'CompositorNodeRLayers'), None)
    if rl is None:
        return False
    nt.links.new(vignette_mask(nt, rl.outputs['Image']), b)
    for n in (src, blur, em):
        if n is not None:
            nt.nodes.remove(n)
    return True


def ensure_alpha_step(nt=None):
    """Alpha from brightness at the end of the grade: where the film is transparent, glow and bloom keep an alpha
    as strong as they are bright (otherwise they vanish in a straight-alpha PNG / ProRes 4444). With an opaque film
    the alpha is 1 everywhere and nothing changes. -> the 'MX Alpha Gain' value socket (or None)."""
    nt = nt or getattr(bpy.context.scene, 'compositing_node_group', None)
    if nt is None:
        return None
    N, L = nt.nodes, nt.links
    if N.get('MX Alpha') is not None and N.get('MX Alpha Gain') is not None:
        return N['MX Alpha Gain'].outputs[0]
    out = next((n for n in N if n.bl_idname == 'NodeGroupOutput'), None)
    if out is None or not out.inputs[0].links:
        return None
    src = out.inputs[0].links[0].from_socket
    views = [n for n in N if n.bl_idname == 'CompositorNodeViewer']
    try:
        sep = N.new('CompositorNodeSeparateColor')
    except RuntimeError:
        sep = N.new('ShaderNodeSeparateColor')
    L.new(src, sep.inputs[0])
    m1, m2, m3, m4 = (N.new('ShaderNodeMath') for _ in range(4))
    m1.operation = m2.operation = m4.operation = 'MAXIMUM'
    m3.operation = 'MULTIPLY'
    m3.use_clamp = True
    L.new(sep.outputs['Red'], m1.inputs[0])
    L.new(sep.outputs['Green'], m1.inputs[1])
    L.new(m1.outputs[0], m2.inputs[0])
    L.new(sep.outputs['Blue'], m2.inputs[1])
    try:
        gain = N.new('ShaderNodeValue')
    except RuntimeError:
        gain = N.new('CompositorNodeValue')
    gain.name = gain.label = 'MX Alpha Gain'
    gain.outputs[0].default_value = 1.0
    L.new(m2.outputs[0], m3.inputs[0])
    L.new(gain.outputs[0], m3.inputs[1])
    L.new(m3.outputs[0], m4.inputs[0])
    L.new(sep.outputs['Alpha'], m4.inputs[1])
    sa = N.new('CompositorNodeSetAlpha')
    sa.name = 'MX Alpha'
    try:
        sa.mode = 'REPLACE_ALPHA'
    except Exception:
        try:
            sa.inputs['Type'].default_value = 'Replace Alpha'
        except Exception as e:
            print('Mixxer: set alpha mode:', e)
    L.new(src, sa.inputs['Image'])
    L.new(m4.outputs[0], sa.inputs['Alpha'])
    L.new(sa.outputs['Image'], out.inputs[0])
    for v in views:
        L.new(sa.outputs['Image'], v.inputs['Image'])
    return gain.outputs[0]


def post_knob(name):
    """(socket, label) for the compositor sliders the panel shows."""
    sc = bpy.context.scene
    nt = getattr(sc, 'compositing_node_group', None)
    if nt is None:
        return None
    n = nt.nodes.get(name)
    if n is None:
        return None
    key = {'MX Bloom': 'Strength', 'MX Dispersion': 'Dispersion', 'MX Saturation': 'Saturation'}.get(name, 'Factor')
    try:
        return _sock(n.inputs, key)
    except StopIteration:
        return None


def exposure_rig(exposure=-0.2, flash=0.0):
    """Exposure as a live knob plus an optional kick flash: exposure = mx_exposure + mx_flash * kick."""
    sc = bpy.context.scene
    if 'mx_exposure' not in sc.keys():
        sc['mx_exposure'] = exposure
    if 'mx_flash' not in sc.keys():
        sc['mx_flash'] = flash
    sc.id_properties_ui('mx_exposure').update(min=-6.0, max=6.0, soft_min=-3.0, soft_max=3.0,
                                              description='Exposure of the image (stops)')
    sc.id_properties_ui('mx_flash').update(min=0.0, max=4.0, soft_min=0.0, soft_max=2.0,
                                           description='Exposure jump on every kick (stops): 0 = off')
    for k in ('mx_exp_drop', 'mx_exp_build'):       # (v27: an artist's grade lifts the drops, dips the builds)
        if k not in sc.keys():
            sc[k] = 0.0
    sc.id_properties_ui('mx_exp_drop').update(min=-3.0, max=3.0, description='Exposure change in the drops (stops)')
    sc.id_properties_ui('mx_exp_build').update(min=-3.0, max=3.0, description='Exposure change through the builds '
                                                                               '(stops)')
    _ensure_channel_props(['kick', 'drop', 'build'])
    v = audio_vars(['kick'])
    v.update({'ex': (sc, '["mx_exposure"]'), 'fl': (sc, '["mx_flash"]'), 'xd': (sc, '["mx_exp_drop"]'),
              'xb': (sc, '["mx_exp_build"]')})
    v.update({k: audio_vars([k])[k] for k in ('drop', 'build')})
    drive(sc, 'view_settings.exposure', 'ex + fl * clamp(kick * kickg, 0, 1.5) + xd * clamp(drop, 0, 1) + '
                                        'xb * clamp(build, 0, 1)', v)


def build_stage(palette='BLOOD', fps=24):
    world()
    fog()
    floor()
    lights(palette)
    set_light_colors(palette)
    cam, ctrl = camera_rig()
    render_settings(fps)
    compositor()
    exposure_rig()
    return cam
