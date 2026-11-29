"""v26: the artists' tunnels - sets the camera looks down with the visualizer standing inside them: Ducky 3D's twist
frames and cable throat, and the two Neb Motion VJ tunnels Eduard_ov borrows (the hex sun and the tri beam).

Each runs along Y through the stage, from behind the camera far into its own haze, with room round the axis for a Look
3 to 8 m wide. Its pieces fly toward the camera on the song's beat clock (an eased step a beat: a surge, then a hold)
and wrap, so the camera never moves for the flight. Built like every Mixxer set (envs.py: knobs on MX_EnvCtrl,
simple-expression drivers on the baked channels, the geometry-node pieces of groups_sets_v26a.py reading the song,
nothing running at render time).
"""
import math
import random

import bmesh
import bpy
from mathutils import Vector

from . import envs as E
from . import scene as stage
from . import surfaces
from .envs_art import _bsdf, _house, _kd, _madd, _mr, _point, _rgb, _shader, _tint_world, _val
from .materials import lin, to_hex

env = E.env

ORDER = ['TWIST', 'THROAT', 'HEXSUN', 'LASER']
GROUPS = [('Ducky 3D', ['TWIST', 'THROAT']), ('Eduard_ov', ['HEXSUN', 'LASER'])]
# inside the tunnel, looking down it past the visualizer (static front; the tunnel camera, mode 3, works too)
CAM = {'TWIST': {'mode': 1, 'radius': 11.0, 'height': 0.6, 'target_z': 0.6, 'lens': 24.0},
       'THROAT': {'mode': 1, 'radius': 11.0, 'height': 0.3, 'target_z': 0.3, 'lens': 20.0},
       'HEXSUN': {'mode': 1, 'radius': 11.0, 'height': 0.3, 'target_z': 0.3, 'lens': 24.0},
       'LASER': {'mode': 1, 'radius': 11.0, 'height': 0.6, 'target_z': 0.6, 'lens': 24.0}}
POST = {
    'TWIST': {'look': 'AgX - High Contrast', 'bloom': 0.35, 'threshold': 0.8, 'saturation': 1.0, 'vignette': 0.5,
              'grain': 0.3, 'dispersion': 0.01},
    'THROAT': {'look': 'AgX - High Contrast', 'bloom': 0.45, 'threshold': 0.75, 'saturation': 1.0, 'vignette': 0.5,
               'grain': 0.3, 'dispersion': 0.012},
    'HEXSUN': {'look': 'AgX - Punchy', 'bloom': 0.6, 'threshold': 1.0, 'saturation': 1.1, 'vignette': 0.35,
               'grain': 0.2, 'dispersion': 0.06},
    'LASER': {'look': 'AgX - High Contrast', 'bloom': 0.5, 'threshold': 1.0, 'saturation': 0.85, 'vignette': 0.45,
              'grain': 0.25, 'dispersion': 0.025},
}
PALETTE = {'TWIST': 'BLOOD', 'THROAT': 'BLOOD', 'HEXSUN': 'EMBER', 'LASER': 'BLOOD'}

# the eased beat step as a driver expression (the pieces' own travel, for what must fly with them: the tile lights)
_STEP = '(floor(beat) + 1 - pow(1 - beat + floor(beat), ease))'


# ------------------------------------------------------------------------------------ shared pieces
def _piece(group, name, style, me=None, mats=(), inputs=None):
    """A set piece: one of groups_sets_v26a's geometry-node groups on an object carrying `me` (the frame, the cable
    paths) or nothing. It reads the song like the visualizers (layers.rewire_all points it at the song). Its
    materials are on its mesh too, so envs.recolor() re-tints their accent."""
    from . import groups, layers
    tree = groups.ensure(group)
    me = me or bpy.data.meshes.new('MX_Env_' + name)
    for m in mats:
        me.materials.append(m)
    o = bpy.data.objects.new('MX_Env_' + name, me)
    E._link(o)
    o['mx_style'] = style
    o.hide_select = True
    mod = o.modifiers.new('Mixxer', 'NODES')
    mod.node_group = tree
    layers.wire_data(mod)
    for k, v in (inputs or {}).items():
        try:
            layers.set_input(mod, k, v)
        except Exception as e:
            print('Mixxer set piece %s: %s=%r: %s' % (name, k, v, e))
    return o, mod


def _drive(o, mod, name, expr, knobs=(), chans=()):
    from . import layers
    _kd(o, layers.input_slot(mod, name).path_from_id('value'), expr, knobs, chans)


def _haze_box(size, center, color='#d9dde6', aniso=0.55, swell=0.6):
    """The set's own haze down the tunnel (the house fog block ends 36 m past the stage, short of the far end): a box
    of even scattering, its density the 'haze' knob, swelling with the bass like the house fog. The house block is
    hidden while the set is on (envs._reset_base shows it again)."""
    fog = bpy.data.objects.get('FX_Fog')
    if fog is not None:
        fog.hide_render = fog.hide_viewport = True
    m, t = _shader('MX_Env_Haze')
    vs = t.node('ShaderNodeVolumeScatter', (0, 0))
    vs.name = vs.label = 'MX Haze'
    vs.inputs['Color'].default_value = lin(color) + (1.0,)
    vs.inputs['Anisotropy'].default_value = aniso
    out = t.node('ShaderNodeOutputMaterial', (300, 0))
    t.link(vs.outputs[0], out.inputs['Volume'])
    _kd(vs.inputs['Density'], 'default_value', 'haze * (1 + %.2f * clamp(bass * bassg, 0, 1.5))' % swell, ['haze'],
        ['bass'])
    bm = bmesh.new()
    E._box(bm, center, size)
    o = E._mesh_obj('MX_Env_Haze', bm, m)
    o.display_type = 'BOUNDS'
    o.hide_select = True
    return o


def _neon(name, color, strength, node='MX Accent'):
    """Plain emission (Ducky's light panels, Neb's neon): the colour (a named RGB node: 'MX Accent' and 'MX Hot'
    follow the accent) times 'MX Glow'."""
    m, t = _shader(name)
    col = _rgb(t, node, color, (-400, 100))
    gl = _val(t, 'MX Glow', strength, (-400, -100))
    em = t.node('ShaderNodeEmission', (-100, 0))
    t.link(col.outputs[0], em.inputs['Color'])
    t.link(gl.outputs[0], em.inputs['Strength'])
    surfaces._out(t, em.outputs[0], (200, 0))
    return m


def _noisy_metal(name, base, rough, scale, metal=1.0):
    """Ducky's tube metal: Metallic 1, its roughness a noise (Object coordinates, detail 10) crunched 0.35..0.7 into
    rough[0]..rough[1]."""
    m, t = _shader(name)
    tc = t.node('ShaderNodeTexCoord', (-800, 0))
    nz = t.node('ShaderNodeTexNoise', (-600, 0))
    nz.inputs['Scale'].default_value = scale
    nz.inputs['Detail'].default_value = 10.0
    nz.inputs['Roughness'].default_value = 0.6
    t.link(tc.outputs['Object'], nz.inputs['Vector'])
    b = _bsdf(t, base, metal, rough[0], (0, 0))
    t.link(_mr(t, nz.outputs['Fac'], 0.35, 0.7, rough[0], rough[1], (-400, 0)), b.inputs['Roughness'])
    surfaces._out(t, b.outputs[0], (300, 0))
    return m


def _ball(name, center, radius, mat, subdiv=3):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=radius)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    E._link(o)
    o.location = center
    o.hide_select = True
    o.visible_shadow = False
    return o


# ==================================================================================== DUCKY 3D: Twist Frames
def _tri_frame(r, wall, depth):
    """Ducky 3D's triangle frame (his _t8f_tri_frame, scaled by the inradius r): a 3-vertex ring, apex up, flat floor
    (the floor at z = -r, the apex at 2r), walls `wall` thick and `depth` deep along Y. Its inner surface is cut into
    faces: the floor 8 x 6 tiles (inset, pushed in), on each slanted wall a long light panel low down (material 1)
    and a window row higher up (material 2), each inset twice with the inner face pushed in; the front and back rims
    inset and recessed (material 2). Normals out of the solid."""
    s = r
    bm = bmesh.new()
    ang = (210.0, 330.0, 90.0)                                       # base-left, base-right, apex (x, z)
    ci = [Vector((2 * r * math.cos(math.radians(a)), 2 * r * math.sin(math.radians(a)))) for a in ang]
    ro = r + wall
    co = [Vector((2 * ro * math.cos(math.radians(a)), 2 * ro * math.sin(math.radians(a)))) for a in ang]
    fr = {0: [k / 8.0 for k in range(9)],                            # floor (base-left > base-right)
          1: [0.0, 0.12, 0.5, 0.57, 0.8, 1.0],                       # right wall, floor > apex
          2: [0.0, 0.2, 0.43, 0.5, 0.88, 1.0]}                       # left wall, apex > floor (mirrored)
    ys = [(u - 0.5) * depth for u in (0.0, 0.1, 0.3, 0.5, 0.7, 0.9, 1.0)]
    per, tag, starts = [], [], []
    for k in range(3):
        starts.append(len(per))
        a, b = ci[k], ci[(k + 1) % 3]
        for i in range(len(fr[k]) - 1):
            per.append(a.lerp(b, fr[k][i]))
            tag.append((k, i))
    P = len(per)
    V = [[bm.verts.new((p.x, y, p.y)) for y in ys] for p in per]
    role = {}
    for p in range(P):
        q = (p + 1) % P
        for j in range(len(ys) - 1):
            f = bm.faces.new((V[p][j], V[q][j], V[q][j + 1], V[p][j + 1]))
            role[f] = (tag[p][0], tag[p][1], j)
    Vo = [[bm.verts.new((c.x, y, c.y)) for y in (ys[0], ys[-1])] for c in co]
    rims = []
    for k in range(3):
        k2 = (k + 1) % 3
        bm.faces.new((Vo[k][0], Vo[k2][0], Vo[k2][1], Vo[k][1]))
        idx = [(starts[k] + i) % P for i in range(len(fr[k]))]
        rims.append(bm.faces.new([V[i][0] for i in idx] + [Vo[k2][0], Vo[k][0]]))
        rims.append(bm.faces.new(([V[i][-1] for i in idx] + [Vo[k2][1], Vo[k][1]])[::-1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.normal_update()

    def inset(faces, thick, dep):
        faces = [f for f in faces if f.is_valid]
        if faces:
            bmesh.ops.inset_individual(bm, faces=faces, thickness=thick, depth=dep, use_even_offset=True)
        return faces
    floor = [f for f, (k, i, j) in role.items() if k == 0]
    red = [f for f, (k, i, j) in role.items() if 1 <= j <= 4 and ((k == 1 and i == 1) or (k == 2 and i == 3))]
    win = [f for f, (k, i, j) in role.items() if 1 <= j <= 4 and ((k == 1 and i == 3) or (k == 2 and i == 1))]
    inset(floor, 0.022 * s, -0.025 * s)
    for f in inset(inset(red, 0.03 * s, -0.012 * s), 0.022 * s, 0.006 * s):
        f.material_index = 1
    for f in inset(inset(win, 0.03 * s, -0.012 * s), 0.026 * s, 0.004 * s):
        f.material_index = 2
    for f in inset(inset(rims, wall * 0.16, -0.03 * s), wall * 0.12, 0.012 * s):     # his front / back windows
        f.material_index = 2
    # his Bevel (0.012, 2 segments, edges sharper than 30 deg), made once here: a modifier would run every frame
    sharp = [e for e in bm.edges if e.is_manifold and e.calc_face_angle(0.0) > math.radians(30.0)]
    try:
        bmesh.ops.bevel(bm, geom=sharp, offset=0.012 * s, offset_type='OFFSET', segments=2, profile=0.5,
                        affect='EDGES', clamp_overlap=True)
    except Exception as e:
        print('Mixxer twist frame bevel:', e)
    me = bpy.data.meshes.new('MX_Env_TwistFrame')
    bm.to_mesh(me)
    bm.free()
    return me


@env('TWIST', 'Twist Frames', 'Ducky 3D: a corridor of gunmetal triangle frames with red light panels and blue '
     'window rows flying past a frame a beat, winding like a spine that flips every two bars and writhes on the '
     'bass; the panels flare on the snare, the windows on the hats, a red beacon far down the haze on the kick',
     'MOD_SCREW')
def _twist():
    pal = E._pal()
    E._ctrl([('speed', 1.0, -4.0, 4.0, 'Frames the corridor flies past each beat'),
             ('ease', 3.0, 1.0, 8.0, "How hard each beat's surge is (1: an even glide)"),
             ('twist', 2.5, -30.0, 30.0, 'Degrees each frame is turned more than the one before it (the winding)'),
             ('twist_bass', 5.0, -30.0, 30.0, 'Degrees more on the bass: the wobble makes the corridor writhe'),
             ('flip_bars', 2.0, 0.0, 16.0, 'The winding turns the other way every so many bars (0: never)'),
             ('panels', 2.0, 0.0, 20.0, 'The red light panels (four times as bright on a full snare)'),
             ('windows', 1.0, 0.0, 20.0, 'The blue window rows and rims (four times as bright on full hats)'),
             ('beacon', 6000.0, 0.0, 100000.0, 'The red beacon far down the corridor, in the haze (the kick, W)'),
             ('lens_light', 300.0, 0.0, 10000.0, 'A cool light at the camera on the nearest frames (W)'),
             ('haze', 0.012, 0.0, 0.2, 'Haze density')])
    E._floor(False)
    E._reflect(0.05)
    _house(key=150.0, rims=0.0)
    r, axis = 3.0, 1.4                          # his inradius 1 scaled: the floor at -1.6, the apex at 7.4
    metal = _noisy_metal('MX_Env_Gunmetal', '#3a3c42', (0.14, 0.42), 4.0 / r)
    red = _neon('MX_Env_Panels', pal[0], 2.0)
    blue = _neon('MX_Env_Windows', '#1f5cff', 1.0, node='MX Window')
    me = _tri_frame(r, 0.4 * r, 1.2 * r)
    o, mod = _piece('MX Env Twist Frames', 'TwistFrames', 'ENV_TWIST', me, (metal, red, blue),
                    {'Frames': 21, 'Spacing': 2.0 * r, 'Near End': -24.0, 'Axis Height': axis, 'Material': metal,
                     'Panel Material': red, 'Window Material': blue})
    for name, knob in (('Speed (tiles per beat)', 'speed'), ('Ease', 'ease'), ('Twist', 'twist'),
                       ('Twist by Bass', 'twist_bass'), ('Flip Every (bars)', 'flip_bars')):
        _drive(o, mod, name, knob, [knob])
    _kd(red.node_tree.nodes['MX Glow'].outputs[0], 'default_value',
        'panels * (1 + 3 * clamp(snare * snareg, 0, 1))', ['panels'], ['snare'])
    _kd(blue.node_tree.nodes['MX Glow'].outputs[0], 'default_value',
        'windows * (1 + 3 * clamp(hats * hatsg, 0, 1))', ['windows'], ['hats'])
    # his lamps: blue at the lens, red far ahead - a beacon in the haze, the focal point down the winding corridor
    lens = _point('L_Env_Lens', '#6f8dff', 300.0, (0.0, -6.0, axis + 0.8), radius=0.6, fog=0.2)
    _kd(lens.data, 'energy', 'lens_light', ['lens_light'])
    by = 52.0
    bmat = _neon('MX_Env_Beacon', pal[0], 8.0)
    _ball('MX_Env_Beacon', (0.0, by, axis), 0.35, bmat)
    _kd(bmat.node_tree.nodes['MX Glow'].outputs[0], 'default_value', '6 + 14 * clamp(kick * kickg, 0, 1.5)', (),
        ['kick'])
    bc = _point('L_Env_Beacon', 'accent', 6000.0, (0.0, by - 1.0, axis), radius=0.8, fog=1.0)
    _kd(bc.data, 'energy', 'beacon * (0.15 + 1.2 * clamp(kick * kickg, 0, 1.5))', ['beacon'], ['kick'])
    _haze_box((13.0, 110.0, 12.0), (0.0, 33.0, 2.6))


# ==================================================================================== DUCKY 3D: Cable Throat
_TURB_OFS = (Vector((0.0, 0.0, 0.0)), Vector((-23.17, 41.93, -13.37)))   # his turbulence offsets (x and z)


def _throat_paths(count=110, tiles=4, seed=11, s=3.4):
    """Ducky 3D's cable throat (his _t9u_tunnel_paths), traced in his units and scaled by s: each cable starts at a
    random angle and radius (1.15..2.7) and is traced with y as the clock (0.2 m steps, so it never turns back)
    through a vortex about Y (0.32 rad/m, relaxing toward the rigid swirl), a turbulence (three octaves of Perlin,
    size 2.4, strength 0.9) and a soft spring (x8) that keeps it in the shell; it runs 4 tiles of 16 m and 8 m more,
    then its first 8 m are crossfaded into its own continuation (smoothstep, in polar coordinates) so it closes on
    itself; cut into tile-long segments folded into one tile (a tile's last point is the next tile's first). All
    cables at once (numpy): about 0.1 s. Every second traced point is kept (the sweep's Catmull-Rom passes through
    them). -> verts, edges, S (0..1 along the tile), R (random a cable), G (gauge a cable), the tile's length."""
    import numpy as np
    from mathutils import noise
    L, step, rmin, rmax, swirl, turb, size, blend, push = 16.0, 0.2, 1.15, 2.7, 0.32, 0.9, 2.4, 8.0, 8.0
    rnd = random.Random(seed)
    n = int(round(L / step))
    N, nb = n * tiles, int(round(blend / step))
    a0 = np.array([rnd.uniform(0.0, 2 * math.pi) for _ in range(count)])
    r0 = np.array([rnd.uniform(rmin, rmax) for _ in range(count)])
    rv = [rnd.random() for _ in range(count)]
    gv = [rnd.uniform(0.55, 1.6) for _ in range(count)]
    x, z = r0 * np.cos(a0), r0 * np.sin(a0)
    ux, uz = swirl * z, -swirl * x
    X, Z = np.empty((N + nb + 1, count)), np.empty((N + nb + 1, count))
    X[0], Z[0] = x, z
    tn = noise.turbulence
    for j in range(1, N + nb + 1):
        y = j * step
        ax = -swirl * swirl * x + (swirl * z - ux)                  # Blender's vortex: -s^2 r + (s (Y x p) - v)
        az = -swirl * swirl * z + (-swirl * x - uz)
        for i in range(count):
            q = Vector((x[i], y, z[i])) / size
            ax[i] += tn(q + _TURB_OFS[0], 3, False, noise_basis='PERLIN_NEW') * turb
            az[i] += tn(q + _TURB_OFS[1], 3, False, noise_basis='PERLIN_NEW') * turb
        rr = np.maximum(np.hypot(x, z), 1e-6)
        k = np.where(rr < rmin, (rmin - rr) * push, np.where(rr > rmax, (rmax - rr) * push, 0.0))
        ax += x / rr * k
        az += z / rr * k
        ux, uz = ux + ax * step, uz + az * step
        x, z = x + ux * step, z + uz * step
        X[j], Z[j] = x, z
    # close each cable on itself: its first `blend` metres crossfaded from its continuation past the end
    w = np.arange(nb) / nb
    w = (w * w * (3.0 - 2.0 * w))[:, None]
    ra, rb = np.hypot(X[N:N + nb], Z[N:N + nb]), np.hypot(X[:nb], Z[:nb])
    ta, tb = np.arctan2(Z[N:N + nb], X[N:N + nb]), np.arctan2(Z[:nb], X[:nb])
    th = ta + w * (np.mod(tb - ta + math.pi, 2 * math.pi) - math.pi)
    rq = ra + w * (rb - ra)
    X, Z = X[:N + 1].copy(), Z[:N + 1].copy()
    X[:nb], Z[:nb] = rq * np.cos(th), rq * np.sin(th)
    verts, edges, S, R, G = [], [], [], [], []
    keep = list(range(0, n + 1, 2))
    for i in range(count):
        for kk in range(tiles):
            b0 = len(verts)
            for jj in keep:
                j = kk * n + jj
                verts.append((X[j, i] * s, jj * step * s, Z[j, i] * s))
                S.append(jj / n)
            edges += [(b0 + e, b0 + e + 1) for e in range(len(keep) - 1)]
            R += [rv[i]] * len(keep)
            G += [gv[i]] * len(keep)
    return verts, edges, S, R, G, L * s


def _cable_material(pal, s):
    """His cable shader: dark gunmetal (#3f4247, Metallic 1, roughness a noise 0.22..0.42); the glowing cables
    ('mx_lit' = 1, laid in place by the set piece) dark red metal (base #2a0a0c, Metallic 0.4, Roughness 0.3) lit by
    the waveform running down them (v28: 'mx_jolt', the set piece's): a dim rest glow in the accent, the peaks of
    the waveform brighter and white-hot (#ffd0c8) where they are loudest ('MX Glow' scales it all)."""
    m, t = _shader('MX_Env_Cables')
    jolt = t.attr('mx_jolt', (-1100, 300))
    on = t.attr('mx_lit', (-1100, 0))
    tc = t.node('ShaderNodeTexCoord', (-1100, -400))
    nz = t.node('ShaderNodeTexNoise', (-900, -400))
    nz.inputs['Scale'].default_value = 6.0 / s
    nz.inputs['Detail'].default_value = 6.0
    nz.inputs['Roughness'].default_value = 0.6
    t.link(tc.outputs['Object'], nz.inputs['Vector'])
    metal = _bsdf(t, '#3f4247', 1.0, 0.3, (100, -300))
    t.link(_mr(t, nz.outputs['Fac'], 0.35, 0.7, 0.22, 0.42, (-600, -400)), metal.inputs['Roughness'])
    acc = _rgb(t, 'MX Accent', pal[0], (-300, 700))
    hot_k = _mr(t, jolt, 0.8, 2.0, 0.0, 1.0, (-600, 600), interp='SMOOTHSTEP')
    ec = t.mix_rgb(hot_k, acc.outputs[0], lin('#ffd0c8') + (1.0,), (-50, 600))
    gl = _val(t, 'MX Glow', 1.0, (-300, 200))
    rest = _val(t, 'MX Rest', 0.18, (-600, 150))
    hot = _bsdf(t, '#2a0a0c', 0.4, 0.3, (100, 300))
    t.link(ec, hot.inputs['Emission Color'])
    lift = t.math('POWER', jolt, 1.4, (-600, 400))
    t.link(t.math('MULTIPLY', _madd(t, lift, 6.5, rest.outputs[0], (-300, 400)), gl.outputs[0], (-50, 150)),
           hot.inputs['Emission Strength'])
    mix = t.node('ShaderNodeMixShader', (400, 0))
    t.link(on, mix.inputs['Fac'])
    t.link(metal.outputs[0], mix.inputs[1])
    t.link(hot.outputs[0], mix.inputs[2])
    surfaces._out(t, mix.outputs[0], (600, 0))
    return m


@env('THROAT', 'Cable Throat', 'Ducky 3D: an endless throat of gunmetal cables spiralling into a red-hot vanishing '
     'point, flying a tile every two bars; a share of them glow red and carry the waveform as light, every hit a '
     'jolt racing down them into the depth, more of them as the song gets intense; the cables swell on the bass and '
     'the deep light beats with the kick',
     'FORCE_VORTEX')
def _throat():
    pal = E._pal()
    E._ctrl([('speed', 0.125, -2.0, 2.0, 'Tiles the throat flies each beat (a tile is 54 m: 0.125 = one every '
                                         'two bars of 4)'),
             ('ease', 3.0, 1.0, 8.0, "How hard each beat's surge is (1: an even glide)"),
             ('jolt_speed', 140.0, 5.0, 2000.0, 'How fast the waveform runs down the glowing cables into the depth '
                                                  '(m/s: the throat shows the last depth / speed seconds of it)'),
             ('jolt', 3.0, 0.0, 20.0, "How bright the waveform's peaks light the glowing cables"),
             ('lit', 0.06, 0.0, 1.0, 'Share of the cables that glow red and carry the waveform'),
             ('lit_intensity', 0.14, 0.0, 1.0, 'More glowing cables as the song gets intense (the throat ignites on '
                                              'the drop)'),
             ('glow', 0.8, 0.0, 10.0, 'The glowing cables and their white-hot heads'),
             ('swell', 0.4, 0.0, 4.0, 'How much fatter the cables get on the bass'),
             ('deep_power', 20000.0, 0.0, 400000.0, 'The red light deep in the throat (beats with the kick, W)'),
             ('front_power', 2500.0, 0.0, 40000.0, 'A cool light just ahead of the camera (W)'),
             ('haze', 0.006, 0.0, 0.2, 'Haze density')])
    E._floor(False)
    E._reflect(0.05)
    _house(key=200.0, rims=0.0)
    s, axis = 3.4, 0.3                              # his throat x 3.4: the cables run 3.9 to 9.2 m from the axis
    verts, edges, S, R, G, L = _throat_paths(s=s)
    me = bpy.data.meshes.new('MX_Env_ThroatPaths')
    me.from_pydata(verts, edges, [])
    for nm, vals in (('S', S), ('R', R), ('G', G)):
        a = me.attributes.new(nm, 'FLOAT', 'POINT')
        a.data.foreach_set('value', vals)
    mat = _cable_material(pal, s)
    o, mod = _piece('MX Env Throat', 'Throat', 'ENV_THROAT', me, (mat,),
                    {'Thickness': 0.034 * s, 'Tile Length': L, 'Tiles Behind': 1, 'Tiles Ahead': 2,
                     'Axis Height': axis, 'Sides': 6, 'Smoothness': 1, 'Material': mat, 'Jolts From': 0.0})
    for name, knob in (('Speed (tiles per beat)', 'speed'), ('Ease', 'ease'), ('Bass Swell', 'swell'),
                       ('Jolt Speed', 'jolt_speed'), ('Jolt Gain', 'jolt')):
        _drive(o, mod, name, knob, [knob])
    # v28: the glowing cables carry the waveform (the set piece lays them in place); more of them as it gets intense
    _drive(o, mod, 'Lit', 'lit + lit_intensity * pow(clamp(intensity * intensityg, 0, 1), 3)',
           ['lit', 'lit_intensity'], ['intensity'])
    nt = mat.node_tree
    _kd(nt.nodes['MX Glow'].outputs[0], 'default_value', 'glow', ['glow'])
    # his two lights: a cool one just ahead of the lens, a red one deep in the fog (a heartbeat at the vanishing point)
    fr = _point('L_Env_Front', '#cfe0ff', 2500.0, (0.0, -11.0 + 2.4 * s, axis + 0.35 * s), radius=0.4 * s, fog=0.0)
    _kd(fr.data, 'energy', 'front_power', ['front_power'])
    dp = _point('L_Env_Deep', 'accent', 20000.0, (0.0, -11.0 + 18.0 * s, axis), radius=1.2 * s, fog=1.0)
    _kd(dp.data, 'energy', 'deep_power * (0.25 + 1.0 * clamp(kick * kickg, 0, 1.5))', ['deep_power'], ['kick'])
    _haze_box((22.0, 150.0, 22.0), (0.0, 50.0, axis))


# ==================================================================================== EDUARD_OV (NEB): Hex Sun Tunnel
@env('HEXSUN', 'Hex Sun Tunnel', "Eduard_ov's borrowed Neb Motion loop: a twisted dark-chrome hexagon tube and a cage "
     'of laser struts spiralling round a white-hot sun far ahead that never gets closer; the rings fly at you a ring '
     'a beat and leap ahead on the drop, the struts wind with the bass and flare on the kick, a warm haze',
     'LIGHT_SUN')
def _hexsun():
    pal = E._pal()
    E._ctrl([('speed', 1.0, -4.0, 4.0, 'Rings the tunnel flies past each beat'),
             ('ease', 3.0, 1.0, 8.0, "How hard each beat's surge is (1: an even glide)"),
             ('surge', 0.37, -4.0, 4.0, "Rings it leaps ahead on the drop's downbeat"),
             ('twist', 180.0, -1440.0, 1440.0, "The laser cage's twist at rest (degrees, over a turn of the tube)"),
             ('twist_bass', 360.0, -1440.0, 1440.0, 'More twist on the bass: the struts wind with the wobble'),
             ('lasers', 2.0, 0.0, 60.0, 'The laser struts (the kick, the drop and the bass lift them)'),
             ('sun', 40.0, 0.0, 400.0, 'The white-hot sun far ahead (the kick and the drop lift it)'),
             ('sun_light', 4000.0, 0.0, 200000.0, 'Its light in the haze (W)'),
             ('haze', 0.008, 0.0, 0.2, 'Haze density')])
    E._floor(False)
    E._reflect(0.0)
    _house(key=0.0, rims=0.0)
    _tint_world(to_hex((0.012, 0.002, 0.001)), 1.0)            # his warm near-black
    R, axis, sun_y = 5.5, 0.3, 58.0                # his radius 4 x 1.375: the flat walls 4.8 m from the axis
    chrome, t = _shader('MX_Env_HexChrome')
    cb = _bsdf(t, '#161616', 1.0, 0.0, (0, 0))      # (0.008 linear, his)
    # a metal mirrors white at a grazing angle (all of the tunnel seen from inside): tinted amber there instead, so
    # the sun comes back as his amber star of facets
    cb.inputs['Specular Tint'].default_value = lin('#d8a070') + (1.0,)
    surfaces._out(t, cb.outputs[0], (300, 0))
    laser = _neon('MX_Env_HexLaser', pal[0], 5.0)
    o, mod = _piece('MX Env Hex Sun', 'HexSun', 'ENV_HEXSUN', None, (chrome, laser),
                    {'Radius': R, 'Rings': 9, 'Ring Spacing': 128.0 / 7.0 * R / 4.0, 'Near End': -36.0,
                     'Axis Height': axis, 'Twist Length': 128.0 * R / 4.0, 'Strut Width': 0.03 * R / 4.0,
                     'Material': chrome, 'Laser Material': laser})
    for name, knob in (('Speed (tiles per beat)', 'speed'), ('Ease', 'ease'), ('Drop Surge', 'surge'),
                       ('Laser Twist', 'twist'), ('Twist by Bass', 'twist_bass')):
        _drive(o, mod, name, knob, [knob])
    # his emission on the music: x (0.5 + 0.9 kick + 0.6 drop + 0.3 bass)
    glow = '(0.5 + 0.9 * clamp(kick * kickg, 0, 1.5) + 0.6 * drop * dropg + 0.3 * clamp(bass * bassg, 0, 1.5))'
    _kd(laser.node_tree.nodes['MX Glow'].outputs[0], 'default_value', 'lasers * ' + glow, ['lasers'],
        ['kick', 'drop', 'bass'])
    sm = _neon('MX_Env_Sun', pal[1], 40.0, node='MX Hot')
    _ball('MX_Env_Sun', (0.0, sun_y, axis), 2.0 * R / 4.0, sm, subdiv=4)
    _kd(sm.node_tree.nodes['MX Glow'].outputs[0], 'default_value', 'sun * ' + glow, ['sun'], ['kick', 'drop', 'bass'])
    lt = _point('L_Env_Sun', 'hot', 4000.0, (0.0, sun_y - 3.0, axis), radius=2.0, fog=1.0, spec=0.0, diff=0.0)
    _kd(lt.data, 'energy', 'sun_light * (0.55 + 0.8 * clamp(kick * kickg, 0, 1.5) + 0.6 * drop * dropg)',
        ['sun_light'], ['kick', 'drop'])
    _haze_box((2.2 * R, 200.0, 2.2 * R), (0.0, 64.0, axis), color='#ffe2c8')


# ==================================================================================== EDUARD_OV (NEB): Laser Corridor
def _bump_wall():
    """Neb's tri beam wall: dark glossy metal (base 0.08, Metallic 1) bumped by a Manhattan Voronoi (randomness 0.5)
    of the tile's own coordinates (mx_uvw: the bumps fly with the tiles), stretched along the corridor like his;
    glossier than his 0.5 (this corridor is wider: each light comes back as its own broken highlight instead of a
    glow along the walls)."""
    m, t = _shader('MX_Env_TriWall')
    uvw = t.node('ShaderNodeAttribute', (-900, 0))
    uvw.attribute_type, uvw.attribute_name = 'GEOMETRY', 'mx_uvw'
    mp = t.node('ShaderNodeMapping', (-700, 0))
    mp.inputs['Scale'].default_value = (4.0, 0.6, 4.0)
    t.link(uvw.outputs['Vector'], mp.inputs['Vector'])
    vo = t.node('ShaderNodeTexVoronoi', (-500, 0), distance='MANHATTAN')
    vo.inputs['Scale'].default_value = 1.0
    vo.inputs['Randomness'].default_value = 0.5
    t.link(mp.outputs['Vector'], vo.inputs['Vector'])
    bump = t.node('ShaderNodeBump', (-250, -100))
    bump.inputs['Strength'].default_value = 0.5
    t.link(vo.outputs['Color'], bump.inputs['Height'])
    b = _bsdf(t, '#505050', 1.0, 0.3, (0, 0))
    t.link(bump.outputs['Normal'], b.inputs['Normal'])
    surfaces._out(t, b.outputs[0], (300, 0))
    return m


@env('LASER', 'Laser Corridor', "Eduard_ov's borrowed Neb Motion tri beam: a dark glossy triangular corridor flying "
     'at you, each tile with its own light that fires on the kick (near-black between hits), and a thin red laser '
     'zig-zagging wall to wall just ahead of the camera that lunges down the corridor on every kick', 'LIGHT_SPOT')
def _laser():
    pal = E._pal()
    E._ctrl([('speed', 0.25, -4.0, 4.0, 'Tiles the corridor flies past each beat (a tile is 48 m: four bounces)'),
             ('ease', 3.0, 1.0, 8.0, "How hard each beat's surge is (1: an even glide)"),
             ('reveal', 9.0, -20.0, 200.0, 'How far ahead of the camera the laser reaches between hits (m)'),
             ('lunge', 40.0, 0.0, 300.0, 'How much further it lunges on a kick (m)'),
             ('laser', 20.0, 0.0, 200.0, "The laser's glow"),
             ('tile_power', 2500.0, 0.0, 200000.0, "Each tile's light (on the kick, W)"),
             ('tile_rest', 0.04, 0.0, 1.0, 'How much of the tile lights stays between hits'),
             ('haze', 0.003, 0.0, 0.2, 'Haze density')])
    E._floor(False)
    E._reflect(0.0)
    _house(key=0.0, rims=0.0)
    _tint_world(to_hex((0.003, 0.004, 0.006)), 1.0)            # his blue-black
    R, axis, L, tiles, start = 6.0, 1.4, 48.0, 5, -60.0          # his radius 1.6 x 3.75: the floor at -1.6
    wall = _bump_wall()
    beam = _neon('MX_Env_Laser', pal[0], 20.0)
    o, mod = _piece('MX Env Tri Beam', 'TriBeam', 'ENV_LASER', None, (wall, beam),
                    {'Radius': R, 'Tile Length': L, 'Tiles': tiles, 'Near End': start, 'Axis Height': axis,
                     'Beam Radius': 0.045, 'Material': wall, 'Laser Material': beam})
    for name, knob in (('Speed (tiles per beat)', 'speed'), ('Ease', 'ease'), ('Reveal', 'reveal'),
                       ('Lunge', 'lunge')):
        _drive(o, mod, name, knob, [knob])
    _kd(beam.node_tree.nodes['MX Glow'].outputs[0], 'default_value', 'laser', ['laser'])
    # his light in every tile, flying with it (the same eased beat step as the piece), on the kick: it fades in far
    # away and out as it passes the stage (a light flying past the still camera would flood it)
    c = E.ctrl()
    ac = stage._ensure_channel_props(['beat', 'kick'])
    trav = '(speed * %s - floor(speed * %s))' % (_STEP, _STEP)
    y_lo, y_hi = -4.0, start + (tiles - 0.5) * L
    for k in range(tiles):
        lt = _point('L_Env_Tile_%d' % k, 'accent', 2500.0, (0.0, 0.0, axis), radius=0.3, fog=0.06)
        v = {'speed': (c, '["speed"]'), 'ease': (c, '["ease"]'), 'beat': (ac, '["beat"]')}
        stage.drive(lt, 'location', '%.3f + (%.3f - %s) * %.3f' % (start, k + 0.5, trav, L), v, 1)
        v = {'W': (c, '["tile_power"]'), 'rs': (c, '["tile_rest"]'), 'kick': (ac, '["kick"]'),
             'kickg': (ac, '["kick_gain"]'), 'y': (lt, 'location[1]')}
        stage.drive(lt.data, 'energy', 'W * (rs + clamp(kick * kickg, 0, 1.5)) * clamp((y - %.2f) / %.2f, 0, 1) * '
                    'clamp((%.2f - y) / %.2f, 0, 1)' % (y_lo, 12.0, y_hi, 0.5 * L), v)
    _haze_box((2.0 * R, 220.0, 1.6 * R), (0.0, 40.0, axis + 0.2 * R), color='#d6dbe6')
