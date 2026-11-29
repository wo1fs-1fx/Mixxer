"""
kinetic.surface - surface looks layered over a machine's own materials (Sanctus Lab round 4): sun-faded paint and
settled dust, oil and grease, snow (a cover, frost, 3D snow lying on the tops, icicles), fire damage, cement splatter.

Non-destructive: the first look on an object swaps its materials for copies ('<name>.kin'; the originals stay in the
file, untouched) and every look layers onto those copies. clear() puts the originals back and removes the 3D snow,
icicles and splats a look added.

  apply(objs, look, amount=1.0)  look in LOOKS: sun_faded, dusty, oily, snowy, frosted, scorched, cement
  clear(objs)                    the original materials back
  layers on one material:        fade_paint(mat), dust_film(mat, space), oil_layer(mat, space),
                                 snow_layer(mat, space), scorch_layer(mat, space)
  geometry:                      snow_caps(objs), icicles(objs)
  floors:                        snow_floor(), oil_floor(mat)
The layers read world height (z = 0 is the ground) and a metre-scale space empty at the machine (space_m). Cycles
shows the full look (crevice terms use AO); EEVEE shows it without the crevice terms.
"""
import math

import bpy
from mathutils import Vector

from . import core
from .nodes import NB
from .materials import _fresh
from .sanctus import output_node, upstream_principled
from .preview import world_bbox

SKIP = ('glass', 'lens', 'mirror')
UNPAINTED = ('rubber', 'tire', 'tyre', 'track', 'black', 'chrome', 'steel', 'decal', 'label')  # not faded by sun_faded
LOOKS = {
    'sun_faded': ('Sun-faded and dusty', 'Faded, chalky paint and an even film of fine dust on the tops and in the corners'),
    'dusty': ('Dusty', 'An even film of fine settled dust: more on flat tops and in crevices'),
    'oily': ('Oil and grease', 'Dark glossy oil in joints, crevices and low down, drips, a rainbow film at the edges'),
    'snowy': ('Snow and frost', 'Snow on the tops, frost on the sides, 3D snow lying on the up-facing surfaces, icicles'),
    'frosted': ('Frosted', 'Frost crystals everywhere and a light dusting of 3D snow'),
    'scorched': ('Fire damage', 'Burnt from below: scorched, blistered paint, then char with crazing and ash; soot streaks'),
    'cement': ('Cement splatter', 'Grey cement splashes and drips up the lower half, 3D splats, grit, fine cement dust'),
}
CEMENT_MUD = {'Mud Wet': (0.25, 0.25, 0.24), 'Mud Dry': (0.58, 0.57, 0.53), 'Gloss': 0.15, 'Dry Crust': 0.15,
              'Crack Detail': 0.0, 'Splash Shape': 1.0, 'Splatter': 1.3, 'Height': 0.32, 'Grit': 1.4, 'Drips': 1.0,
              'Scale': 5.0, 'Bump': 0.8}


# ---------------------------------------------------------------------------- materials and space
def _is_lamp(mat):
    out = output_node(mat.node_tree)
    if out is None or not out.inputs['Surface'].is_linked:
        return True
    return out.inputs['Surface'].links[0].from_node.bl_idname == 'ShaderNodeEmission'


def materials(objs):
    """Copies of the objects' materials to layer on, swapped into their slots (once per material; glass, lenses,
    mirrors and lamps are left alone). Returns the copies."""
    copies, out = {}, []
    for o in objs:
        for s in getattr(o, 'material_slots', []):
            m = s.material
            if m is None or not m.use_nodes or m.library is not None:
                continue
            if m.get('kin_orig'):
                if m not in out:
                    out.append(m)
                continue
            if any(k in m.name.lower() for k in SKIP) or _is_lamp(m):
                continue
            cp = copies.get(m.name)
            if cp is None:
                cp = m.copy()
                cp.name = m.name + '.kin'
                cp['kin_orig'] = m.name
                copies[m.name] = cp
                out.append(cp)
            s.material = cp
    return out


def clear(objs):
    """Put the original materials back and remove the geometry the looks added. Returns how many slots changed."""
    n = 0
    for o in objs:
        for s in getattr(o, 'material_slots', []):
            m = s.material
            if m is not None and m.get('kin_orig') and m['kin_orig'] in bpy.data.materials:
                s.material = bpy.data.materials[m['kin_orig']]
                n += 1
    for o in [x for x in bpy.data.objects if x.get('kin_surface')]:
        bpy.data.objects.remove(o, do_unlink=True)
    # the copies nothing uses any more go, so the next look starts from the original materials
    for m in [x for x in bpy.data.materials if x.get('kin_orig') and x.users == 0]:
        bpy.data.materials.remove(m)
    return n


def space_m(objs, name='KFX_SpaceM'):
    """A unit-scale empty at the objects' centre, half way up: Object coordinates in metres for the layers' noise."""
    sp = bpy.data.objects.get(name)
    if sp is None:
        mn, mx = world_bbox(objs)
        sp = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(sp)
        sp.location = (mn + mx) / 2
        sp.hide_render = True
        sp.hide_viewport = True
    return sp


def layer(mat, space, build, label='KIN_Layer'):
    """Mix a layer over a material's own surface. build(nb, P, N, wz) -> (shader, factor); P = position in metres
    round the space empty, N = world normal, wz = world height."""
    nt = mat.node_tree
    out = output_node(nt)
    if out is None or not out.inputs['Surface'].is_linked:
        return None
    src = out.inputs['Surface'].links[0].from_socket
    nb = NB(nt)
    tc = nb.node('ShaderNodeTexCoord')
    tc.object = space
    geo = nb.geometry()
    _, _, wz = nb.sep(geo.outputs['Position'])
    sh, fac = build(nb, tc.outputs['Object'], geo.outputs['Normal'], wz)
    mix = nb.mixs(src, sh, nb.clamp01(fac))
    mix.node.label = label
    nt.links.new(mix, out.inputs['Surface'])
    return mix


# ---------------------------------------------------------------------------- layers
def fade_paint(mat, sat=0.94, val=0.9, chalk=0.2, chalk_color=(0.6, 0.52, 0.3), rough_add=0.25, hue=0.52):
    """Sun-faded paint whatever feeds the Base Color (a Mix node, a texture or a plain colour): a little
    desaturated and darker, the hue nudged toward yellow (red pigment fades first), a pale tan chalky film, rougher,
    the clear coat mostly gone. (Lightening orange in linear colour turns it salmon pink, so the chalk is yellow-tan
    and light.)"""
    nt = mat.node_tree
    for p in upstream_principled(nt):
        nb = NB(nt)
        bc = p.inputs['Base Color']
        src = bc.links[0].from_socket if bc.is_linked else nb.rgb(tuple(bc.default_value[:3]))
        nt.links.new(nb.mixc(nb.hsv(src, h=hue, s=sat, v=val), chalk_color, chalk), bc)
        r = p.inputs['Roughness']
        if r.is_linked:
            nt.links.new(nb.math('ADD', r.links[0].from_socket, rough_add, clamp=True), r)
        else:
            r.default_value = min(1.0, r.default_value + rough_add)
        cw = p.inputs.get('Coat Weight')
        if cw is not None and not cw.is_linked:
            cw.default_value *= 0.2


def dust_film(mat, space, amount=0.55, color=(0.5, 0.45, 0.38), crevice=0.35, grain_scale=160.0):
    """Fine settled dust, even and soft: on up-facing surfaces (more the flatter they are), in crevices, with fine
    grain and broad variation."""
    def build(nb, P, N, wz):
        _, _, nz = nb.sep(N)
        up = nb.smooth(0.2, 0.9, nz)
        grain = nb.noise(P, scale=grain_scale, detail=3.0, rough=0.6).outputs['Fac']
        broad = nb.noise(P, scale=1.6, detail=3.0).outputs['Fac']
        ao = nb.one_minus(nb.ao(0.1))
        fac = nb.add(nb.mul(nb.mul(up, amount), nb.add(0.5, nb.mul(broad, 0.9))), nb.mul(ao, crevice))
        fac = nb.mul(fac, nb.add(0.72, nb.mul(grain, 0.56)))
        return nb.principled(base=color, rough=0.95, spec=0.2), fac
    return layer(mat, space, build, 'KIN_Dust')


def oil_layer(mat, space, amount=1.0, scale=3.0):
    """Oil and grease: dark glossy stains gathered in crevices and joints and low down, drips running down from
    them, a rainbow thin-film sheen where the oil thins out at the edges."""
    def build(nb, P, N, wz):
        x, y, z = nb.sep(P)
        n1 = nb.noise(P, scale=scale, detail=5.0, rough=0.6).outputs['Fac']
        n2 = nb.noise(P, scale=scale * 6.0, detail=3.0).outputs['Fac']
        ao = nb.one_minus(nb.ao(0.18))
        low = nb.smooth(1.4, 0.0, wz)
        field = nb.add(nb.add(nb.mul(ao, 1.6), nb.mul(n1, 0.7)), nb.mul(low, 0.45))
        stain = nb.smooth(0.64, 0.78, nb.add(field, nb.mul(nb.sub(n2, 0.5), 0.2)))
        st = nb.smooth(0.5, 0.64, nb.noise(nb.comb(nb.mul(x, 30.0), nb.mul(y, 30.0), nb.mul(z, 1.2)), scale=1.0,
                                           detail=2.0).outputs['Fac'])
        up = nb.vmath('ADD', P, (0.0, 0.0, 0.1))
        n1u = nb.noise(up, scale=scale, detail=5.0, rough=0.6).outputs['Fac']
        src = nb.smooth(0.64, 0.78, nb.add(nb.add(nb.mul(ao, 1.4), nb.mul(n1u, 0.7)), nb.mul(low, 0.45)))
        drip = nb.mul(src, st)
        oil = nb.mx(stain, drip)
        edge = nb.mul(nb.smooth(0.58, 0.7, field), nb.one_minus(stain))
        film = nb.add(250.0, nb.mul(n2, 600.0))
        oil_sh = nb.principled(base=(0.012, 0.009, 0.006), rough=nb.lerp(0.35, 0.08, oil), spec=0.7, coat=0.6,
                               coat_rough=0.05, film=film)
        sheen_sh = nb.principled(base=(0.05, 0.045, 0.04), rough=0.1, spec=0.6, film=film, metal=0.0)
        sh = nb.mixs(sheen_sh, oil_sh, oil)
        return sh, nb.mul(nb.mx(oil, nb.mul(edge, 0.55)), amount)
    return layer(mat, space, build, 'KIN_Oil')


def snow_layer(mat, space, cover=0.6, frost=0.45, sparkle=1.0):
    """Snow on the up-facing surfaces (soft-edged, patchy where it thins out) and frost crystals on the rest."""
    def build(nb, P, N, wz):
        _, _, nz = nb.sep(N)
        n1 = nb.noise(P, scale=3.0, detail=5.0, rough=0.6).outputs['Fac']
        up = nb.smooth(0.35 + 0.3 * (1 - cover), 0.8, nb.add(nz, nb.mul(nb.sub(n1, 0.5), 0.35)))
        fv = nb.voronoi(P, scale=420.0, feature='F1')
        fr_cells = nb.maprange(fv.outputs['Distance'], 0.0, 0.3, 1.0, 0.0)
        feather = nb.noise(P, scale=260.0, detail=6.0, rough=0.7).outputs['Fac']
        broad = nb.noise(P, scale=2.5, detail=3.0).outputs['Fac']
        ao = nb.one_minus(nb.ao(0.12))
        fr = nb.mul(nb.clamp01(nb.add(nb.mul(nb.smooth(0.5, 0.7, feather), 0.6), nb.mul(fr_cells, 0.3))),
                    nb.mul(nb.add(frost, nb.mul(ao, 0.5)), nb.smooth(0.35, 0.65, broad)))
        glint = nb.mul(nb.math('GREATER_THAN', nb.sep(nb.voronoi(P, scale=260.0, feature='F1').outputs['Color'])[0],
                               0.985), sparkle)
        bump_h = nb.add(nb.mul(n1, 0.6), nb.mul(nb.noise(P, scale=25.0, detail=4.0).outputs['Fac'], 0.4))
        snow = nb.principled(base=(0.86, 0.89, 0.93), rough=nb.lerp(0.6, 0.15, glint), spec=nb.add(0.4, nb.mul(glint, 2.0)),
                             normal=nb.bump(bump_h, strength=0.25, distance=0.02),
                             **{'Subsurface Weight': 0.35, 'Subsurface Radius': (0.6, 0.8, 1.0), 'Subsurface Scale': 0.02})
        frost_sh = nb.principled(base=(0.78, 0.84, 0.9), rough=0.5, spec=0.6,
                                 normal=nb.bump(feather, strength=0.2, distance=0.003))
        sh = nb.mixs(frost_sh, snow, up)
        return sh, nb.mx(up, nb.mul(fr, 0.55))
    return layer(mat, space, build, 'KIN_Snow')


def scorch_layer(mat, space, level=0.42, height=2.0, soot=1.0, blisters=1.0):
    """Fire damage from below, as one burn gradient over `height` metres from the ground: sound paint -> scorched
    (darkened, browned, blistered) -> charred (matt black, fine crazing, grey ash in the cracks); soot streaks
    rising above the burn; a faint bronze heat tint at the burn's edge. level = burn line, 0..1 of height."""
    def build(nb, P, N, wz):
        x, y, z = nb.sep(P)
        zn = nb.div(wz, height)
        n1 = nb.noise(P, scale=2.2, detail=6.0, rough=0.62).outputs['Fac']
        n2 = nb.noise(P, scale=11.0, detail=4.0).outputs['Fac']
        n3 = nb.noise(P, scale=45.0, detail=3.0).outputs['Fac']
        line = nb.add(level, nb.mul(nb.sub(n1, 0.5), 0.55))
        burn = nb.maprange(zn, nb.add(line, 0.22), nb.sub(line, 0.12), 0.0, 1.0, 'SMOOTHSTEP')
        scorch = nb.smooth(0.05, 0.4, burn)
        char = nb.smooth(0.5, 0.85, nb.add(burn, nb.mul(nb.sub(n2, 0.5), 0.2)))
        warp = nb.vmath('SCALE', nb.vmath('SUBTRACT', nb.noise(P, scale=6.0, detail=2.0).outputs['Color'], (0.5, 0.5, 0.5)),
                        scale=0.05)
        craze = nb.voronoi(nb.vmath('ADD', P, warp), scale=55.0, feature='DISTANCE_TO_EDGE').outputs['Distance']
        crk = nb.mul(nb.maprange(craze, 0.0, nb.add(0.02, nb.mul(n3, 0.04)), 1.0, 0.0, 'SMOOTHSTEP'), char)
        ash = nb.mul(nb.smooth(0.55, 0.8, n3), char)
        char_col = nb.mixc((0.012, 0.011, 0.01), (0.045, 0.042, 0.04), nb.smooth(0.3, 0.7, n2))
        char_col = nb.mixc(char_col, (0.16, 0.155, 0.15), nb.mul(ash, 0.6))
        char_col = nb.mixc(char_col, (0.25, 0.24, 0.22), nb.mul(crk, 0.5))
        char_sh = nb.principled(base=char_col, rough=0.95,
                                normal=nb.bump(nb.add(nb.mul(n3, 0.4), nb.mul(crk, -0.7)), strength=0.5, distance=0.006))
        bv = nb.voronoi(P, scale=70.0, feature='F1')
        br, bg, _ = nb.sep(bv.outputs['Color'])
        bub = nb.mul(nb.maprange(bv.outputs['Distance'], 0.0, nb.add(0.15, nb.mul(br, 0.25)), 1.0, 0.0, 'SMOOTHSTEP'),
                     nb.math('GREATER_THAN', bg, 0.4))
        band = nb.mul(scorch, nb.one_minus(char))
        bub = nb.mul(nb.mul(bub, band), blisters)
        brown = nb.mixc((0.12, 0.05, 0.02), (0.035, 0.018, 0.01), nb.add(nb.mul(burn, 0.9), nb.mul(n2, 0.3)))
        brown_sh = nb.principled(base=brown, rough=nb.lerp(0.55, 0.85, burn), normal=nb.bump(bub, strength=0.8, distance=0.005))
        tint = nb.mul(nb.mul(nb.smooth(0.0, 0.08, burn), nb.smooth(0.25, 0.1, burn)), 0.35)
        tint_sh = nb.principled(base=nb.mixc((0.42, 0.3, 0.12), (0.28, 0.14, 0.06), n2), rough=0.4, metal=0.5)
        sst = nb.smooth(0.48, 0.7, nb.noise(nb.comb(nb.mul(x, 16.0), nb.mul(y, 16.0), nb.mul(z, 0.8)), scale=1.0,
                                            detail=3.0).outputs['Fac'])
        soot_k = nb.mul(nb.mul(nb.maprange(zn, nb.add(line, 0.6), nb.add(line, 0.05), 0.0, 1.0, 'SMOOTHSTEP'), sst),
                        nb.mul(soot, nb.one_minus(scorch)))
        soot_sh = nb.principled(base=(0.012, 0.011, 0.01), rough=0.95)
        sh = nb.mixs(nb.mixs(nb.mixs(soot_sh, tint_sh, nb.clamp01(nb.div(tint, nb.mx(nb.add(tint, soot_k), 0.001)))),
                             brown_sh, scorch), char_sh, char)
        return sh, nb.mx(nb.mx(scorch, tint), nb.mul(soot_k, 0.8))
    return layer(mat, space, build, 'KIN_Scorch')


# ---------------------------------------------------------------------------- 3D snow, icicles, splats
def snow_material(name='KIN_Snow'):
    m, nb, out = _fresh(name)
    geo = nb.geometry()
    P = geo.outputs['Position']
    n = nb.noise(P, scale=25.0, detail=5.0).outputs['Fac']
    glint = nb.math('GREATER_THAN', nb.sep(nb.voronoi(P, scale=300.0, feature='F1').outputs['Color'])[0], 0.985)
    nb.links.new(nb.principled(base=(0.88, 0.9, 0.94), rough=nb.lerp(0.55, 0.12, glint), spec=nb.add(0.4, nb.mul(glint, 2.0)),
                               normal=nb.bump(n, strength=0.2, distance=0.01),
                               **{'Subsurface Weight': 0.5, 'Subsurface Radius': (0.6, 0.8, 1.0), 'Subsurface Scale': 0.03}),
                 out.inputs['Surface'])
    return m


def ice_material(name='KIN_Ice'):
    m, nb, out = _fresh(name)
    nb.links.new(nb.principled(base=(0.86, 0.94, 1.0), rough=0.1, transmission=0.92, ior=1.31, spec=0.6), out.inputs['Surface'])
    return m


def snow_caps(objs, thickness=0.05, min_up=0.6, material=None, name='KIN_SnowCaps', max_faces=200000):
    """3D snow lying on the up-facing surfaces: those faces copied, subdivided and pushed up by a lumpy thickness that
    tapers to nothing at the edges of each snowy area (it drapes over an edge instead of sitting there as a slab),
    with bare patches where it thins out. Returns the object."""
    from .geofx import gn_tree, set_input
    from .scatter import surface_proxy
    falloff = max(0.04, thickness * 1.6)
    g, gb, gi, go = gn_tree(name, [('Thickness', 'NodeSocketFloat', thickness, 0.0, 10.0),
                                   ('Min Up', 'NodeSocketFloat', min_up, -1.0, 1.0),
                                   ('Falloff', 'NodeSocketFloat', falloff, 0.0, 10.0),
                                   ('Material', 'NodeSocketMaterial', None)])
    I = lambda k: gb.o(gi, k)  # noqa: E731
    nrm = gb.o(gb.node('GeometryNodeInputNormal'))
    _, _, nz = gb.sep(nrm)
    sep = gb.n('GeometryNodeSeparateGeometry', {'Geometry': I('Geometry'), 'Selection': gb.math('GREATER_THAN', nz, I('Min Up'))},
               domain='FACE')
    sepg = gb.o(sep, 'Selection')
    sub = gb.n('GeometryNodeSubdivideMesh', {'Mesh': sepg, 'Level': 3})
    # taper to nothing near the edges of each snowy area, measured in metres (distance to the boundary edges), so it
    # works the same on coarse and dense meshes (a topological blur only reached a few mm on dense ones: slab edges)
    fc = gb.o(gb.node('GeometryNodeInputMeshEdgeNeighbors'), 'Face Count')
    bedge = gb.n('GeometryNodeSeparateGeometry', {'Geometry': sepg, 'Selection': gb.math('LESS_THAN', fc, 1.5)},
                 domain='EDGE')
    pos0 = gb.o(gb.node('GeometryNodeInputPosition'))
    prox = gb.n('GeometryNodeProximity', {'Geometry': gb.o(bedge, 'Selection'), 'Sample Position': pos0},
                target_element='EDGES')
    fall = gb.mapr(gb.o(prox, 'Distance'), 0.0, I('Falloff'), 0.0, 1.0, 'SMOOTHSTEP')
    pos = gb.o(gb.node('GeometryNodeInputPosition'))
    lump = gb.o(gb.n('ShaderNodeTexNoise', {'Vector': pos, 'Scale': 3.0, 'Detail': 4.0, 'Roughness': 0.6}, noise_dimensions='3D'), 'Fac')
    fine = gb.o(gb.n('ShaderNodeTexNoise', {'Vector': pos, 'Scale': 22.0, 'Detail': 2.0}, noise_dimensions='3D'), 'Fac')
    patch = gb.mapr(lump, 0.36, 0.5, 0.0, 1.0, 'SMOOTHSTEP')
    h = gb.math('MULTIPLY', gb.math('MULTIPLY', I('Thickness'), fall),
                gb.math('MULTIPLY', patch, gb.math('ADD', gb.mapr(lump, 0.3, 0.75, 0.55, 1.35), gb.math('MULTIPLY', fine, 0.15))))
    h = gb.math('ADD', h, gb.math('MULTIPLY', I('Thickness'), 0.02))
    setp = gb.n('GeometryNodeSetPosition', {'Geometry': gb.o(sub), 'Offset': gb.comb(0.0, 0.0, h)})
    keep = gb.n('GeometryNodeDeleteGeometry', {'Geometry': gb.o(setp), 'Selection': gb.math('LESS_THAN', patch, 0.02)},
                domain='POINT')
    sm = gb.n('GeometryNodeSetMaterial', {'Geometry': gb.o(keep), 'Material': I('Material')})
    gb.set(gb.s(go, 'Geometry'), gb.o(gb.n('GeometryNodeSetShadeSmooth', {'Mesh': gb.o(sm), 'Shade Smooth': True})))
    surf = surface_proxy(objs, name, max_faces=max_faces)
    mod = surf.modifiers.new(name, 'NODES')
    mod.node_group = g
    set_input(mod, 'Thickness', thickness)
    set_input(mod, 'Min Up', min_up)
    set_input(mod, 'Falloff', falloff)
    set_input(mod, 'Material', material or snow_material())
    surf['kin_surface'] = True
    return surf


def icicles(objs, density=30.0, min_height=0.35, length=(0.03, 0.16), radius=0.008, name='KIN_Icicles', seed=5,
            min_down=0.85, clearance=0.04, max_faces=8000000):
    """Icicles hanging from the machine's downward-facing surfaces (above min_height metres, not the underside near
    the ground). Round 6: only faces that face down within ~30 deg (normal z below -min_down), on the machine's full
    mesh (round 5 used a decimated copy of the E400, so some icicles hung off faces that are not there), and none
    where something below would cut through it (a ray down the icicle's length + clearance hits nothing).
    Returns the object."""
    from .geofx import gn_tree, set_input
    from .scatter import surface_proxy
    g, gb, gi, go = gn_tree(name, [('Density', 'NodeSocketFloat', density, 0.0, 10000.0),
                                   ('Min Height', 'NodeSocketFloat', min_height, -100.0, 100.0),
                                   ('Length Min', 'NodeSocketFloat', length[0], 0.0, 5.0),
                                   ('Length Max', 'NodeSocketFloat', length[1], 0.0, 5.0),
                                   ('Radius', 'NodeSocketFloat', radius, 0.0, 1.0), ('Seed', 'NodeSocketInt', seed, 0, 1000),
                                   ('Min Down', 'NodeSocketFloat', min_down, 0.0, 1.0),
                                   ('Clearance', 'NodeSocketFloat', clearance, 0.0, 10.0),
                                   ('Material', 'NodeSocketMaterial', None)])
    I = lambda k: gb.o(gi, k)  # noqa: E731
    mesh = I('Geometry')
    nrm = gb.o(gb.node('GeometryNodeInputNormal'))
    _, _, nz = gb.sep(nrm)
    pos = gb.o(gb.node('GeometryNodeInputPosition'))
    _, _, pz = gb.sep(pos)
    sel = gb.math('MULTIPLY', gb.math('LESS_THAN', nz, gb.math('MULTIPLY', I('Min Down'), -1.0)),
                  gb.math('GREATER_THAN', pz, I('Min Height')))
    dist = gb.n('GeometryNodeDistributePointsOnFaces', {'Mesh': mesh, 'Selection': sel, 'Density': I('Density'),
                                                        'Seed': I('Seed')}, distribute_method='RANDOM')
    idx = gb.o(gb.node('GeometryNodeInputIndex'))
    r = gb.rnd('FLOAT', 0.0, 1.0, I('Seed'), idx)
    ln = gb.math('ADD', I('Length Min'), gb.math('MULTIPLY', gb.math('MULTIPLY', r, r), gb.math('SUBTRACT', I('Length Max'), I('Length Min'))))
    st = gb.node('GeometryNodeStoreNamedAttribute', data_type='FLOAT', domain='POINT')
    gb.set(gb.s(st, 'Geometry'), gb.o(dist, 'Points'))
    gb.set(gb.s(st, 'Name'), 'kin_len')
    gb.set(gb.s(st, 'Value', typ='VALUE'), ln)
    na = gb.node('GeometryNodeInputNamedAttribute', data_type='FLOAT')
    gb.set(gb.s(na, 'Name'), 'kin_len')
    L = gb.o(na, 'Attribute', 'VALUE')
    # nothing below the icicle within its length + clearance
    rc = gb.n('GeometryNodeRaycast', {'Target Geometry': mesh, 'Source Position': gb.vm('ADD', pos, (0.0, 0.0, -0.003)),
                                      'Ray Direction': (0.0, 0.0, -1.0), 'Ray Length': gb.math('ADD', L, I('Clearance'))})
    pts = gb.o(gb.n('GeometryNodeDeleteGeometry', {'Geometry': gb.o(st), 'Selection': gb.o(rc, 'Is Hit')}, domain='POINT'))
    cone = gb.n('GeometryNodeMeshCone', {'Vertices': 8, 'Radius Top': 0.0, 'Radius Bottom': 1.0, 'Depth': 1.0})
    tr = gb.n('GeometryNodeTransform', {'Geometry': gb.o(cone, 'Mesh'), 'Rotation': (math.pi, 0.0, 0.0),
                                        'Translation': (0.0, 0.0, -0.5)})
    rad = gb.math('MULTIPLY', I('Radius'), gb.math('ADD', 0.5, gb.math('MULTIPLY', L, 6.0)))
    # the base sits 2 mm up inside the surface, so the icicle grows out of it rather than touching it
    up = gb.o(gb.n('GeometryNodeSetPosition', {'Geometry': pts, 'Offset': (0.0, 0.0, 0.002)}))
    iop = gb.n('GeometryNodeInstanceOnPoints', {'Points': up, 'Instance': gb.o(tr),
                                                'Scale': gb.comb(rad, rad, gb.math('ADD', L, 0.002))})
    sm = gb.n('GeometryNodeSetMaterial', {'Geometry': gb.o(iop), 'Material': I('Material')})
    gb.set(gb.s(go, 'Geometry'), gb.o(sm))
    surf = surface_proxy(objs, name, max_faces=max_faces)
    mod = surf.modifiers.new(name, 'NODES')
    mod.node_group = g
    set_input(mod, 'Material', ice_material())
    surf['kin_surface'] = True
    return surf


def cement_material(name='KIN_CementSplat'):
    m, nb, out = _fresh(name)
    attr = nb.node('ShaderNodeAttribute', attribute_type='INSTANCER', attribute_name='kin_rand')
    r = attr.outputs['Fac']
    tc = nb.node('ShaderNodeTexCoord')
    n = nb.noise(tc.outputs['Object'], scale=120.0, detail=5.0).outputs['Fac']
    col = nb.mixc((0.32, 0.31, 0.29), (0.6, 0.59, 0.55), nb.smooth(0.2, 0.9, r))
    col = nb.mixc(col, (0.2, 0.19, 0.18), nb.mul(nb.smooth(0.6, 0.68, n), 0.6))
    nb.links.new(nb.principled(base=col, rough=0.92, normal=nb.bump(n, strength=0.5, distance=0.002), spec=0.3),
                 out.inputs['Surface'])
    return m


def recolor_shapes(kind, material, name):
    """Copies of kinetic.scatter's built-in shapes for `kind` with another material (e.g. grey cement splats)."""
    from .scatter import shapes
    src = shapes(kind)
    c = bpy.data.collections.get(name)
    if c is None:
        c = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(c)
    c.hide_render = True
    c.hide_viewport = True
    for o in src.objects:
        cp = o.copy()
        cp.data = o.data.copy()
        cp.data.materials.clear()
        cp.data.materials.append(material)
        c.objects.link(cp)
    return c


# ---------------------------------------------------------------------------- floors
def snow_floor(name='KIN_SnowFloor'):
    """Snow-covered ground: soft drifts (bump at two scales), cold blue in the hollows, sparkling crystals."""
    m, nb, out = _fresh(name)
    geo = nb.geometry()
    P = geo.outputs['Position']
    n1 = nb.noise(P, scale=0.7, detail=6.0, rough=0.6).outputs['Fac']
    n2 = nb.noise(P, scale=11.0, detail=4.0).outputs['Fac']
    glint = nb.math('GREATER_THAN', nb.sep(nb.voronoi(P, scale=240.0, feature='F1').outputs['Color'])[0], 0.99)
    col = nb.mixc((0.62, 0.68, 0.78), (0.9, 0.92, 0.95), nb.smooth(0.3, 0.7, n1))
    sh = nb.principled(base=col, rough=nb.lerp(0.65, 0.12, glint), spec=nb.add(0.35, nb.mul(glint, 2.5)),
                       normal=nb.bump(nb.add(nb.mul(n1, 0.7), nb.mul(n2, 0.3)), strength=0.45, distance=0.06),
                       **{'Subsurface Weight': 0.3, 'Subsurface Radius': (0.6, 0.8, 1.0), 'Subsurface Scale': 0.05})
    nb.links.new(sh, out.inputs['Surface'])
    return m


def oil_floor(mat, puddles=0.5, scale=0.6):
    """Oil puddles and stains on a floor material: iridescent thin film on black puddles, dark stains."""
    nt = mat.node_tree
    out = output_node(nt)
    if out is None or not out.inputs['Surface'].is_linked:
        return mat
    src = out.inputs['Surface'].links[0].from_socket
    nb = NB(nt)
    geo = nb.geometry()
    P = geo.outputs['Position']
    n = nb.noise(P, scale=scale, detail=4.0, rough=0.55).outputs['Fac']
    n2 = nb.noise(P, scale=scale * 9.0, detail=2.0).outputs['Fac']
    pud = nb.smooth(1.0 - 0.45 * puddles - 0.02, 1.0 - 0.45 * puddles + 0.02, nb.add(n, 0.2))
    stain = nb.mul(nb.smooth(0.5, 0.7, nb.add(n, nb.mul(n2, 0.25))), 0.75)
    film = nb.add(280.0, nb.mul(nb.noise(P, scale=scale * 4.0, detail=3.0).outputs['Fac'], 700.0))
    pud_sh = nb.principled(base=(0.008, 0.007, 0.006), rough=0.03, spec=0.8, film=film)
    stain_sh = nb.principled(base=(0.02, 0.017, 0.014), rough=0.45, spec=0.5)
    sh = nb.mixs(nb.mixs(src, stain_sh, stain), pud_sh, pud)
    nt.links.new(sh, out.inputs['Surface'])
    return mat


# ---------------------------------------------------------------------------- one call per look
def apply(objs, look, amount=1.0, snow_3d=True, with_icicles=True):
    """Layer one of LOOKS over objs (on material copies). amount scales it (1 = as reviewed). Returns the list of
    objects it added (3D snow, icicles, splats)."""
    if look not in LOOKS:
        raise ValueError(f'unknown look {look!r}: {", ".join(LOOKS)}')
    objs = [o for o in objs if o.type in {'MESH', 'CURVE', 'SURFACE', 'FONT'}]
    if not objs:
        raise ValueError('no mesh objects')
    mats = materials(objs)
    sp = space_m(objs)
    mn, mx = world_bbox(objs)
    h = max(mx.z - mn.z, 0.1)
    added = []
    if look == 'sun_faded':
        for m in mats:
            if not any(k in m.name.lower() for k in UNPAINTED):
                fade_paint(m)
            dust_film(m, sp, amount=0.5 * amount, color=(0.5, 0.44, 0.36))
    elif look == 'dusty':
        for m in mats:
            dust_film(m, sp, amount=0.6 * amount)
    elif look == 'oily':
        for m in mats:
            oil_layer(m, sp, amount=amount)
    elif look == 'snowy':
        for m in mats:
            snow_layer(m, sp, cover=min(1.0, 0.6 * amount), frost=0.45)
        if snow_3d:
            added.append(snow_caps(objs, thickness=0.05 * amount))
        if with_icicles:
            # round 6: more of them, only under faces that really face down, never through a part below
            added.append(icicles(objs, density=70.0, min_height=mn.z + h * 0.18, min_down=0.8, clearance=0.04))
    elif look == 'frosted':
        for m in mats:
            snow_layer(m, sp, cover=min(1.0, 0.25 * amount), frost=0.9)
        if snow_3d:
            added.append(snow_caps(objs, thickness=0.02 * amount))
    elif look == 'scorched':
        for m in mats:
            scorch_layer(m, sp, level=0.42 * amount, height=h)
    elif look == 'cement':
        from . import fx as FX
        from .scatter import scatter_grow
        for m in mats:
            dust_film(m, sp, amount=0.32 * amount, color=(0.55, 0.54, 0.51), crevice=0.25)
        space = bpy.data.objects.get('KFX_Space') or FX.ensure_space(objs)
        ctrl = core.ensure_control('KFX_CementControl', {'progress': 1.0})
        ctrl['progress'] = 1.0
        FX.wrap(objs, 'mud_rise', space=space, control=ctrl, params=CEMENT_MUD, materials=mats)
        inst = recolor_shapes('splash', cement_material(), 'KIN_CementSplats')
        o = scatter_grow(objs, 'splash', space=space, control=ctrl, density=60.0 * amount, size=1.0, instances=inst,
                         params={'Height': 0.32, 'Lag': 0.0, 'Scale': 5.0})
        o['kin_surface'] = True
        added.append(o)
    return added
