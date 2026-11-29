"""
kinetic.materials - stand-alone materials (not wrappers): simple prop paints, glass, rain streaks, mud ground
(flat, and v2: displaced, with wandering tyre / crawler ruts, tread, berms, pebbles, crust and flat puddles).
"""
import math

import bpy

from .nodes import NB, time_value


def _fresh(name):
    m = bpy.data.materials.get(name)
    if m is not None:
        bpy.data.materials.remove(m)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    out.location = (900, 0)
    return m, NB(nt), out


def simple(name, color, rough=0.5, metal=0.0, coat=0.0, emission=None, strength=0.0, spec=0.5):
    """Principled material (prop paint, plastic, metal)."""
    m, nb, out = _fresh(name)
    kw = dict(base=color, rough=rough, metal=metal, coat=coat, spec=spec)
    if emission is not None:
        kw.update(emit_color=emission, emit=strength)
    nb.links.new(nb.principled(**kw), out.inputs['Surface'])
    m.diffuse_color = (*color[:3], 1.0)
    return m


def banded(name, color_a, color_b, z0, z1, rough=0.45):
    """Two-colour material split by object height (traffic-cone stripe): color_b between z0 and z1 (object space)."""
    m, nb, out = _fresh(name)
    tc = nb.node('ShaderNodeTexCoord')
    _, _, z = nb.sep(tc.outputs['Object'])
    band = nb.mul(nb.math('GREATER_THAN', z, z0), nb.math('LESS_THAN', z, z1))
    col = nb.mixc(color_a, color_b, band)
    nb.links.new(nb.principled(base=col, rough=rough, spec=0.5), out.inputs['Surface'])
    m.diffuse_color = (*color_a[:3], 1.0)
    return m


def wood(name='KIN_Wood', color=(0.33, 0.2, 0.1), scale=6.0):
    m, nb, out = _fresh(name)
    tc = nb.node('ShaderNodeTexCoord')
    x, y, z = nb.sep(tc.outputs['Object'])
    grain = nb.noise(nb.comb(nb.mul(x, 1.0), nb.mul(y, 30.0), nb.mul(z, 1.0)), scale=scale, detail=6.0, rough=0.6, distortion=1.5).outputs['Fac']
    col = nb.mixc(color, tuple(c * 0.55 for c in color), nb.smooth(0.4, 0.7, grain))
    bmp = nb.bump(grain, strength=0.15, distance=0.01)
    nb.links.new(nb.principled(base=col, rough=0.7, normal=bmp, spec=0.3), out.inputs['Surface'])
    return m


def concrete(name='KIN_Concrete', color=(0.42, 0.41, 0.39)):
    m, nb, out = _fresh(name)
    tc = nb.node('ShaderNodeTexCoord')
    n = nb.noise(tc.outputs['Object'], scale=9.0, detail=8.0, rough=0.65).outputs['Fac']
    col = nb.mixc(color, tuple(c * 0.7 for c in color), nb.smooth(0.35, 0.75, n))
    nb.links.new(nb.principled(base=col, rough=0.85, normal=nb.bump(n, strength=0.2, distance=0.02), spec=0.3), out.inputs['Surface'])
    return m


def glass(name='KIN_Glass', tint=(0.92, 0.96, 1.0), rough=0.03, ior=1.45, alpha=1.0):
    m, nb, out = _fresh(name)
    nb.links.new(nb.principled(base=tint, rough=rough, transmission=1.0, ior=ior, alpha=alpha, spec=0.6), out.inputs['Surface'])
    for attr, v in (('use_raytrace_refraction', True), ('use_transparent_shadow', True), ('surface_render_method', 'DITHERED')):
        if hasattr(m, attr):
            try:
                setattr(m, attr, v)
            except Exception:
                pass
    return m


def rain_streak(name='KIN_Rain', color=(0.75, 0.85, 1.0), glow=0.35, opacity=0.35):
    """Rain-drop streak: mostly transparent, a little glossy and a faint glow so drops read on a dark stage.
    The instancer attribute kin_fade (0..1) fades individual drops (splashes use it for their age)."""
    m, nb, out = _fresh(name)
    attr = nb.node('ShaderNodeAttribute', attribute_type='INSTANCER', attribute_name='kin_fade')
    fade = nb.one_minus(attr.outputs['Fac'])
    lw = nb.layer_weight(0.25).outputs['Facing']
    em = nb.emission(color, nb.mul(glow, nb.add(0.4, lw)))
    gl = nb.node('ShaderNodeBsdfGlossy')
    nb.inp(gl, 'Roughness', 0.05)
    body = nb.adds(gl.outputs[0], em)
    nb.links.new(nb.mixs(nb.transparent(), body, nb.mul(nb.mul(opacity, nb.add(0.5, lw)), fade)), out.inputs['Surface'])
    if hasattr(m, 'use_transparent_shadow'):
        m.use_transparent_shadow = True
    m['kin_rain'] = True
    return m


def mud_ground(name='KIN_MudGround', center=(0.0, 0.0), heading=0.0, wet=0.6, puddles=0.5, ruts=1.0, gauge=1.25,
               rut_width=0.42, tread=7.0, rain=0.0, mud=(0.15, 0.1, 0.062), mud_dark=(0.035, 0.022, 0.013),
               scale=1.0):
    """Muddy ground for the stage floor: two rutted tyre / track lanes through the machine's spot (along its heading),
    puddles in the low areas (puddles 0..1, the node 'KIN_Puddles' can be keyed), pebbles, a wet sheen and (rain > 0)
    ripples in the puddles. World coordinates, EEVEE."""
    m, nb, out = _fresh(name)
    t = time_value(nb)
    geo = nb.geometry()
    pos = nb.vmath('SUBTRACT', geo.outputs['Position'], (center[0], center[1], 0.0))
    ch, sh_ = math.cos(-heading), math.sin(-heading)
    px, py, _ = nb.sep(pos)
    lx = nb.sub(nb.mul(px, ch), nb.mul(py, sh_))
    ly = nb.add(nb.mul(px, sh_), nb.mul(py, ch))
    p2 = nb.comb(lx, ly, 0.0)
    ps = nb.vmath('SCALE', p2, scale=scale)
    n1 = nb.noise(ps, scale=0.35, detail=6.0, rough=0.6).outputs['Fac']
    n2 = nb.noise(ps, scale=3.0, detail=8.0, rough=0.62).outputs['Fac']
    # ruts: two lanes at +-gauge/2, depressed, with chevron tread marks
    lanes = None
    tr = None
    for side in (-1.0, 1.0):
        dy = nb.absf(nb.sub(ly, side * gauge * 0.5))
        lane = nb.maprange(dy, rut_width * 0.35, rut_width * 0.6, 1.0, 0.0, 'SMOOTHSTEP')
        chev = nb.fract(nb.add(nb.mul(lx, tread), nb.mul(dy, tread * 1.6)))
        bars = nb.mul(nb.maprange(nb.absf(nb.sub(chev, 0.5)), 0.12, 0.22, 1.0, 0.0, 'SMOOTHSTEP'), lane)
        lanes = lane if lanes is None else nb.mx(lanes, lane)
        tr = bars if tr is None else nb.mx(tr, bars)
    lanes = nb.mul(lanes, ruts)
    tr = nb.mul(tr, ruts)
    natural = nb.add(nb.mul(n1, 0.6), nb.mul(n2, 0.12))
    height = nb.sub(natural, nb.add(nb.mul(lanes, 0.3), nb.mul(tr, 0.06)))
    # pebbles
    pv = nb.voronoi(ps, scale=14.0, feature='F1')
    peb = nb.mul(nb.maprange(pv.outputs['Distance'], 0.08, 0.25, 1.0, 0.0, 'SMOOTHSTEP'), nb.math('GREATER_THAN', nb.sep(pv.outputs['Color'])[0], 0.7))
    height = nb.add(height, nb.mul(peb, 0.04))
    pv = nb.val(puddles, 'Puddles')
    pv.node.name = 'KIN_Puddles'
    level = nb.add(0.06, nb.mul(pv, 0.32))
    # puddles follow the natural lumps of the ground (the ruts only lower it a little), so water collects in
    # patches along the ruts instead of filling them end to end
    wet_h = nb.add(nb.sub(natural, nb.mul(lanes, 0.07)), nb.mul(peb, 0.04))
    puddle = nb.maprange(wet_h, nb.sub(level, 0.012), level, 1.0, 0.0, 'SMOOTHSTEP')
    col = nb.mixc(mud, mud_dark, nb.clamp01(nb.add(nb.mul(nb.smooth(0.25, 0.75, n2), 0.8), nb.mul(lanes, 0.6))))
    col = nb.mixc(col, nb.mixc(mud, (1.0, 0.9, 0.75), 0.25), nb.mul(nb.smooth(0.55, 0.8, n1), 0.5))
    col = nb.mixc(col, (0.22, 0.2, 0.18), nb.mul(peb, 0.6))
    wetf = nb.clamp01(nb.add(wet, nb.mul(lanes, 0.3)))
    col = nb.mixc(col, nb.mixc(mud_dark, (0.0, 0.0, 0.0), 0.3), nb.mul(wetf, 0.25))
    bmp = nb.bump(nb.mul(height, nb.one_minus(puddle)), strength=0.9, distance=0.04)
    ground = nb.principled(base=col, rough=nb.lerp(0.92, 0.38, wetf), normal=bmp, spec=0.45)
    # puddle water: dark mirror with optional rain ripples (expanding rings, one per cell, seamless over 3.75 s)
    rv = nb.voronoi(nb.vmath('SCALE', p2, scale=3.5), scale=1.0, feature='F1')
    rr, _, _ = nb.sep(rv.outputs['Color'])
    age = nb.fract(nb.add(nb.mul(t, 0.8), rr))
    ring = nb.mul(nb.maprange(nb.absf(nb.sub(rv.outputs['Distance'], nb.mul(age, 0.45))), 0.0, 0.035, 1.0, 0.0, 'SMOOTHSTEP'),
                  nb.mul(nb.one_minus(age), rain))
    water = nb.principled(base=tuple(c * 0.3 for c in mud), rough=0.03, spec=0.6,
                          normal=nb.bump(ring, strength=0.35, distance=0.01))
    nb.links.new(nb.mixs(ground, water, puddle), out.inputs['Surface'])
    m['kin_mud_ground'] = True
    return m


# ---------------------------------------------------------------------------- mud ground v2 (displaced)
TRACKS_TYRE = [
    dict(kind='line', origin=(-0.6, 0.0), angle=180.0, start=0.0, gauge=1.22, width=0.30, depth=0.06, tread='tyre'),
    dict(kind='arc', center=(1.5, 7.5), radius=6.8, gauge=1.22, width=0.30, depth=0.045, tread='tyre', wander=1.1),
    dict(kind='line', origin=(4.5, -2.0), angle=118.0, gauge=1.22, width=0.30, depth=0.03, tread='tyre', smear=0.6,
         wander=1.5),
]
TRACKS_CRAWLER = [
    dict(kind='line', origin=(-0.2, 0.0), angle=180.0, start=0.0, gauge=0.75, width=0.19, depth=0.05, tread='track'),
    dict(kind='arc', center=(2.4, 3.6), radius=3.1, gauge=0.75, width=0.19, depth=0.04, tread='track'),
    dict(kind='arc', center=(3.0, -4.6), radius=4.2, gauge=0.75, width=0.19, depth=0.03, tread='track', smear=0.5),
    dict(kind='line', origin=(3.4, 1.2), angle=28.0, gauge=0.75, width=0.19, depth=0.035, tread='track'),
]


def ground_mesh(center=(0.0, 0.0), size=30.0, segments=1000, name='KIN_Ground', hide=('STAGE_Floor',)):
    """A dense square ground (size m, segments per side) for displaced floors (EEVEE and Cycles displace real
    vertices). It casts no shadows: a displaced million-vertex ground casting shadows costs about 10x per frame in
    EEVEE, and the machine still shadows it. Objects named in `hide` (a stage floor) are hidden."""
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=segments, y_segments=segments, size=size / 2)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.location = (center[0], center[1], 0.0)
    o.visible_shadow = False
    for n in hide or ():
        fl = bpy.data.objects.get(n)
        if fl is not None:
            fl.hide_render = True
            fl.hide_viewport = True
    return o


def mud_ground_v2(name='KIN_MudGround2', center=(0.0, 0.0), heading=0.0, footprint=None, tracks=None, wet=0.5,
                  puddles=0.35, rain=0.0, crust=0.5, pebbles=1.0, palette=None, disp=1.0, fade=(9.0, 15.0),
                  footprint_margin=0.25, ground=None):
    """Displaced mud ground (needs a dense mesh: ground_mesh). Machine frame (x forward), metres.
    - no visible repeat: every noise is domain-warped by a slow 3D noise
    - tracks: [dict(kind 'line' (origin, angle deg, start = only u > start) | 'arc' (center, radius), gauge, width,
      depth, tread 'tyre' (chevron lugs) | 'track' (crawler bars), smear 0..1 (older, softer), wander (m, default
      0.4: how far the path sways))] - each pair of lanes
      is a rut with sloped walls, pushed-up berms and tread prints whose depth and sharpness vary along the track
    - pebbles (two sizes), clay and dry patches, cracked crust on the dry parts, darker wet ruts
    - puddles: water fills the low parts FLAT at a level (node 'KIN_Puddles' 0..1 can be keyed); rain > 0 adds rings
    - the ground is flat under the machine (footprint) so wheels and tracks sit on it, and flattens / darkens into
      the dark stage beyond fade[0]..fade[1] m. footprint = (x centre, half length, half width) of a parked
      machine in its own frame (x forward), or None for no flat patch."""
    pal = dict(wet=(0.032, 0.022, 0.015), mid=(0.095, 0.065, 0.042), dry=(0.23, 0.185, 0.14), clay=(0.24, 0.11, 0.045),
               stone=(0.17, 0.16, 0.15), dark=(0.016, 0.012, 0.009))
    pal.update(palette or {})
    tracks = TRACKS_TYRE if tracks is None else tracks
    m, nb, out = _fresh(name)
    t = time_value(nb)
    geo = nb.geometry()
    pos = nb.vmath('SUBTRACT', geo.outputs['Position'], (center[0], center[1], 0.0))
    ch, sh_ = math.cos(-heading), math.sin(-heading)
    px, py, _ = nb.sep(pos)
    lx = nb.sub(nb.mul(px, ch), nb.mul(py, sh_))
    ly = nb.add(nb.mul(px, sh_), nb.mul(py, ch))
    P = nb.comb(lx, ly, 0.0)
    warp = nb.vmath('SUBTRACT', nb.noise(P, scale=0.11, detail=2.0, rough=0.5).outputs['Color'], (0.5, 0.5, 0.5))
    Pw = nb.vmath('MULTIPLY_ADD', warp, (2.6, 2.6, 0.0), P)
    macro = nb.noise(Pw, scale=0.16, detail=3.0, rough=0.5).outputs[0]
    mid = nb.noise(Pw, scale=0.85, detail=6.0, rough=0.58).outputs[0]
    fine = nb.noise(Pw, scale=4.2, detail=8.0, rough=0.62).outputs[0]
    grit = nb.noise(P, scale=36.0, detail=4.0, rough=0.6).outputs[0]
    h = nb.add(nb.add(nb.mul(nb.sub(macro, 0.5), 0.11), nb.mul(nb.sub(mid, 0.5), 0.04)), nb.mul(nb.sub(fine, 0.5), 0.014))
    # clods: lumpy chunks of mud (smooth voronoi cells), more of them away from the ruts
    cv = nb.voronoi(Pw, scale=2.6, feature='SMOOTH_F1')
    clod = nb.mul(nb.smooth(0.55, 0.9, nb.noise(Pw, scale=1.1, detail=3.0).outputs[0]),
                  nb.maprange(cv.outputs['Distance'], 0.0, 0.45, 1.0, 0.0, 'SMOOTHSTEP'))
    h = nb.add(h, nb.mul(clod, 0.022))
    in_rut = None
    berm_m = None
    for k, T in enumerate(tracks):
        gauge, width, depth = T.get('gauge', 1.2), T.get('width', 0.3), T.get('depth', 0.05)
        smear = T.get('smear', 0.0)
        if T['kind'] == 'line':
            a = math.radians(T.get('angle', 0.0))
            ox, oy = T.get('origin', (0.0, 0.0))
            dx, dy = nb.sub(lx, ox), nb.sub(ly, oy)
            u = nb.add(nb.mul(dx, math.cos(a)), nb.mul(dy, math.sin(a)))
            v = nb.sub(nb.mul(dy, math.cos(a)), nb.mul(dx, math.sin(a)))
            along = nb.smooth(T['start'], T['start'] + 0.35, u) if T.get('start') is not None else None
        else:
            cx, cy = T['center']
            dx, dy = nb.sub(lx, cx), nb.sub(ly, cy)
            r = nb.vmath('LENGTH', nb.comb(dx, dy, 0.0))
            v = nb.sub(r, T['radius'])
            u = nb.mul(nb.math('ARCTAN2', dy, dx), T['radius'])
            along = None
        depth_u = nb.mul(depth, nb.add(0.3, nb.mul(nb.noise(nb.comb(u, k * 7.3, 0.0), scale=0.45, detail=2.0).outputs[0], 1.4)))
        # the path wanders a little and the lanes change width along it
        v = nb.add(v, nb.mul(nb.sub(nb.noise(nb.comb(u, k * 2.3 + 60.0, 0.0), scale=0.12, detail=2.0).outputs[0], 0.5),
                             T.get('wander', 0.4)))
        width_u = nb.mul(width, nb.add(0.8, nb.mul(nb.noise(nb.comb(u, k * 4.1 + 80.0, 0.0), scale=0.35, detail=2.0).outputs[0], 0.45)))
        crisp = nb.mul(nb.smooth(0.35, 0.65, nb.noise(nb.comb(u, k * 3.1 + 40.0, 0.0), scale=0.6, detail=2.0).outputs[0]),
                       1.0 - smear)
        wob = nb.mul(nb.sub(nb.noise(nb.comb(u, k * 5.7 + 9.0, 0.0), scale=1.8, detail=3.0).outputs[0], 0.5), 0.05)
        for side in (-1.0, 1.0):
            dv = nb.sub(v, side * gauge * 0.5)
            adv = nb.add(nb.absf(dv), wob)
            x = nb.div(adv, nb.mul(width_u, 0.5))
            rut = nb.mul(depth_u, nb.maprange(x, 0.55, 1.05, 1.0, 0.0, 'SMOOTHSTEP'))
            lump = nb.add(0.35, nb.mul(nb.noise(nb.vmath('ADD', Pw, (side * 3.0 + k, 0.0, 0.0)), scale=3.5, detail=3.0).outputs[0], 1.3))
            berm = nb.mul(nb.mul(nb.mul(depth_u, 0.45 * (1.0 - 0.5 * smear)), lump),
                          nb.maprange(nb.absf(nb.sub(x, 1.32)), 0.0, 0.42, 1.0, 0.0, 'SMOOTHSTEP'))
            if T.get('tread', 'tyre') == 'tyre':
                ph = nb.fract(nb.add(nb.mul(u, 1.0 / 0.085), nb.mul(nb.absf(dv), 1.0 / 0.085 * 0.7)))
                bars = nb.maprange(nb.absf(nb.sub(ph, 0.5)), 0.16, 0.26, 1.0, 0.0, 'SMOOTHSTEP')
            else:
                ph = nb.fract(nb.mul(u, 1.0 / 0.092))
                bars = nb.mul(nb.maprange(nb.absf(nb.sub(ph, 0.5)), 0.17, 0.25, 1.0, 0.0, 'SMOOTHSTEP'),
                              nb.maprange(x, 0.78, 0.95, 1.0, 0.0, 'SMOOTHSTEP'))
            lane_in = nb.maprange(x, 0.75, 1.0, 1.0, 0.0, 'SMOOTHSTEP')
            tread = nb.mul(nb.mul(nb.mul(bars, lane_in), crisp), 0.012)
            hk = nb.sub(nb.sub(berm, rut), tread)
            if along is not None:
                hk = nb.mul(hk, along)
                lane_in = nb.mul(lane_in, along)
                berm_k = nb.mul(nb.maprange(nb.absf(nb.sub(x, 1.32)), 0.0, 0.42, 1.0, 0.0, 'SMOOTHSTEP'), along)
            else:
                berm_k = nb.maprange(nb.absf(nb.sub(x, 1.32)), 0.0, 0.42, 1.0, 0.0, 'SMOOTHSTEP')
            h = nb.add(h, hk)
            in_rut = lane_in if in_rut is None else nb.mx(in_rut, lane_in)
            berm_m = berm_k if berm_m is None else nb.mx(berm_m, berm_k)
    # pebbles: two sizes, random cells
    pv1 = nb.voronoi(Pw, scale=6.5, feature='F1')
    sel1 = nb.math('GREATER_THAN', nb.sep(pv1.outputs['Color'])[0], 0.86)
    peb1 = nb.mul(nb.maprange(pv1.outputs['Distance'], 0.05, 0.2, 1.0, 0.0, 'SMOOTHSTEP'), sel1)
    pv2 = nb.voronoi(Pw, scale=21.0, feature='F1')
    sel2 = nb.math('GREATER_THAN', nb.sep(pv2.outputs['Color'])[1], 0.86)
    peb2 = nb.mul(nb.maprange(pv2.outputs['Distance'], 0.05, 0.28, 1.0, 0.0, 'SMOOTHSTEP'), sel2)
    peb = nb.mul(nb.mx(peb1, nb.mul(peb2, 0.7)), pebbles)
    h = nb.add(h, nb.add(nb.mul(peb1, 0.022 * pebbles), nb.mul(peb2, 0.008 * pebbles)))
    # flat under the machine, flat beyond the fade
    if footprint is not None:
        cxm, hx, hy = footprint[0], footprint[1] + footprint_margin, footprint[2] + footprint_margin
        fx_ = nb.maprange(nb.absf(nb.sub(lx, cxm)), hx - 0.35, hx, 1.0, 0.0, 'SMOOTHSTEP')
        fy_ = nb.maprange(nb.absf(ly), hy - 0.3, hy, 1.0, 0.0, 'SMOOTHSTEP')
        foot = nb.mul(fx_, fy_)
    else:
        foot = 0.0
    rad = nb.vmath('LENGTH', P)
    far = nb.smooth(fade[0], fade[1], rad)
    keep = nb.mul(nb.one_minus(foot), nb.one_minus(nb.mul(far, 0.85)))
    h = nb.mul(h, keep)
    # puddles: water level, flat surface
    pv = nb.val(puddles, 'Puddles')
    pv.node.name = 'KIN_Puddles'
    level = nb.add(-0.06, nb.mul(pv, 0.05))
    pud = nb.mul(nb.maprange(h, nb.sub(level, 0.004), level, 1.0, 0.0, 'SMOOTHSTEP'), nb.one_minus(foot))
    h_out = nb.mixf(h, level, pud)
    # colour
    dryf = nb.mul(nb.mul(nb.smooth(0.42, 0.72, nb.noise(Pw, scale=0.33, detail=3.0).outputs[0]), nb.one_minus(in_rut or 0.0)),
                  1.0 - wet)
    col = nb.mixc(pal['wet'], pal['mid'], nb.add(0.35, nb.mul(fine, 0.5)))
    col = nb.mixc(col, pal['dry'], dryf)
    clayf = nb.mul(nb.smooth(0.6, 0.72, nb.noise(nb.vmath('ADD', Pw, (17.0, 3.0, 0.0)), scale=0.22, detail=3.0).outputs[0]), 0.55)
    col = nb.mixc(col, pal['clay'], clayf)
    col = nb.mixc(col, pal['wet'], nb.mul(in_rut, 0.55))
    col = nb.mixc(col, nb.mixc(pal['mid'], pal['dry'], 0.5), nb.mul(berm_m, 0.35))
    # crust cracks on the dry parts
    cr = nb.voronoi(nb.vmath('SCALE', Pw, scale=1.0), scale=5.5, feature='DISTANCE_TO_EDGE')
    crack = nb.mul(nb.mul(nb.maprange(cr.outputs['Distance'], 0.0, 0.035, 1.0, 0.0, 'SMOOTHSTEP'), dryf), crust)
    col = nb.mixc(col, pal['dark'], nb.mul(crack, 0.8))
    col = nb.mixc(col, nb.mixc(pal['stone'], pal['dry'], nb.sep(pv1.outputs['Color'])[2]), nb.mul(nb.mul(peb, 0.8), keep))
    col = nb.mixc(col, pal['dark'], nb.mul(nb.smooth(0.62, 0.8, grit), 0.35))
    col = nb.mixc(col, (0.012, 0.012, 0.014), nb.mul(far, 0.8))
    wetness = nb.clamp01(nb.add(nb.sub(wet, nb.mul(dryf, 0.6)), nb.mul(in_rut, 0.45)))
    col = nb.mixc(col, pal['wet'], nb.mul(wetness, 0.35))
    rough = nb.lerp(0.92, 0.22, wetness)
    bmp_h = nb.add(nb.sub(h_out, nb.mul(crack, 0.004)), nb.mul(grit, 0.0025))
    nrm = nb.bump(bmp_h, strength=1.0, distance=1.0)
    ground_sh = nb.principled(base=col, rough=rough, normal=nrm, spec=0.5)
    water_n = None
    if rain > 0:
        rv = nb.voronoi(nb.vmath('SCALE', P, scale=3.2), scale=1.0, feature='F1')
        rr, _, _ = nb.sep(rv.outputs['Color'])
        age = nb.fract(nb.add(nb.mul(t, 0.8), rr))
        ring = nb.mul(nb.maprange(nb.absf(nb.sub(rv.outputs['Distance'], nb.mul(age, 0.45))), 0.0, 0.035, 1.0, 0.0,
                                  'SMOOTHSTEP'), nb.mul(nb.one_minus(age), rain))
        water_n = nb.bump(ring, strength=0.35, distance=0.01)
    water = nb.principled(base=tuple(x * 0.35 for x in pal['wet']), rough=0.03, spec=0.6, normal=water_n)
    nb.links.new(nb.mixs(ground_sh, water, pud), out.inputs['Surface'])
    dn = nb.node('ShaderNodeDisplacement')
    nb.inp(dn, 'Height', nb.mul(h_out, disp))
    nb.inp(dn, 'Midlevel', 0.0)
    nb.inp(dn, 'Scale', 1.0)
    nb.links.new(dn.outputs[0], out.inputs['Displacement'])
    m.displacement_method = 'BOTH'
    m['kin_mud_ground'] = 2
    if ground is not None:
        ground.data.materials.clear()
        ground.data.materials.append(m)
    return m
