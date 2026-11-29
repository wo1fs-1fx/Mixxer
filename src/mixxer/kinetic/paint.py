"""
kinetic.paint - machine paint jobs (Sanctus Lab round 5): the Sanctus Library car paint, refurbished for construction
and access machines, with brand colour presets and finishes.

The refurbished group (KIN_MachinePaint) is a copy of the Sanctus 'car_paint' group - its paint colour with the
facing-angle shade (Color1 / Color2 / Blend), its pigment grain, its clear coat - with what a machine's paint has and a
car's hasn't: a satin-to-gloss single-stage enamel (Paint Roughness), orange peel in the coat, sun fade and chalking,
grime in the crevices, and chips along the edges down to red-oxide primer and bare, rusting steel (the edge and grime
terms use Bevel / AO: Cycles; EEVEE shows the paint without them).

  BRANDS                      colour presets (primary / secondary / dark): kubota, cat, jlg, deere_ce, deere, komatsu,
                              hitachi, jcb, volvo, genie
  FINISHES                    factory, fleet, worn
  paint_material(name, color, finish)   one paint (any colour)
  apply(objs, brand, finish)  repaint a machine: its main paint, its second colour and its painted black parts get the
                              brand's colours (on copies; surface.clear / paint.clear put the originals back)
  clear(objs)                 the original materials back, hidden logos shown again
Brand colours are close matches for previews (Cat yellow, John Deere green / yellow and the Kubota orange come from
published brand / paint-match values; the others are approximate) - set Color1 on the paint for an exact match.
"""
import colorsys

import bpy

from . import sanctus as S
from .nodes import NB
from .surface import space_m, dust_film, output_node

# ---------------------------------------------------------------------------- presets
BRANDS = {
    'kubota': dict(label='Kubota orange', primary='#DE5A1C', dark='#1D1E21',
                   note='Kubota orange (between the Matthews Paint MP01049 match #DA5A34 and the SCL1000 model)'),
    'cat': dict(label='Cat yellow', primary='#FFC300', dark='#2E2725', note='Cat yellow (PMS 1235 C, #FFC300), Cat black'),
    'jlg': dict(label='JLG orange + cream', primary='#E2500F', secondary='#DCCA99', dark='#141516',
                note='JLG orange and JLG cream (the AWP colours, matched to the E400 model)'),
    'deere_ce': dict(label='Deere construction yellow', primary='#FFDE00', dark='#27251F',
                     note='John Deere yellow (#FFDE00) with black'),
    'deere': dict(label='Deere green + yellow', primary='#367C2B', secondary='#FFDE00', dark='#27251F',
                  note='John Deere green (#367C2B) and yellow (#FFDE00)'),
    'komatsu': dict(label='Komatsu yellow', primary='#F4B400', dark='#2A2B2D', note='Komatsu yellow (approximate)'),
    'hitachi': dict(label='Hitachi orange', primary='#F0701E', dark='#1E1F21', note='Hitachi orange (approximate)'),
    'jcb': dict(label='JCB yellow', primary='#FBB800', dark='#151515', note='JCB yellow (approximate)'),
    'volvo': dict(label='Volvo CE yellow', primary='#F7B10F', dark='#2B2D30', note='Volvo CE yellow (approximate)'),
    'genie': dict(label='Genie blue + grey', primary='#1D5BA6', secondary='#8E9599', dark='#1B1C1E',
                  note='Genie blue and grey (approximate)'),
}
FINISHES = {
    'factory': dict(label='Factory fresh', paint_rough=0.3, coat=0.7, coat_rough=0.06, peel=0.35, fade=0.0, chips=0.0,
                    rust=0.0, grime=0.0, dust=0.0),
    'fleet': dict(label='Fleet (a few seasons)', paint_rough=0.42, coat=0.42, coat_rough=0.2, peel=0.3, fade=0.1,
                  chips=0.14, rust=0.25, grime=0.45, dust=0.14),
    'worn': dict(label='Hard worn', paint_rough=0.56, coat=0.12, coat_rough=0.45, peel=0.2, fade=0.24, chips=0.6,
                 rust=0.7, grime=0.8, dust=0.28),
}
# materials and objects a paint job leaves alone (glass, lamps, rubber, metal, decals, safety colours ...)
SKIP_MAT = ('glass', 'lens', 'mirror', 'led', 'light', 'lamp', 'rubber', 'tire', 'tyre', 'track', 'tread', 'hose',
            'chrome', 'zinc', 'steel', 'iron', 'alu', 'screen', 'decal', 'label', 'stk', 'sticker', 'hazard', 'knob',
            'latch', 'reflector', 'vinyl', 'pad', 'plastic', 'skyguard', 'safety', 'warn', 'badge', 'red', 'white',
            'grille', 'satin')
DARK_PARTS = ('paint', 'boom', 'chassis', 'frame', 'body', 'bucket', 'arm', 'counterweight', 'hood', 'cover')
LOGO_KEYS = ('logo', 'badge', 'kubota', 'jlg', 'scl1000', 'brand', 'cat_', 'deere')


def hex_lin(h):
    """'#RRGGBB' -> linear RGB."""
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def lin_srgb(c):
    return tuple(x * 12.92 if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055 for x in c[:3])


# ---------------------------------------------------------------------------- the refurbished group
def _sock(nt, node, name, out=False, typ=None):
    for s in (node.outputs if out else node.inputs):
        if s.name == name and (typ is None or s.type == typ) and getattr(s, 'enabled', True):
            return s
    raise KeyError(f'{node.name}: {name}')


def machine_paint_group(name='KIN_MachinePaint'):
    """The Sanctus 'car_paint' group, copied and refurbished for machine paint (see the module notes)."""
    g = bpy.data.node_groups.get(name)
    if g is not None and g.get('kin_v', 0) >= 2:
        return g
    if g is not None:                       # an older build in this file: rename it out of the way
        g.name = name + '_v1'
    src = S.main_node(S.load('car_paint', 1)).node_tree
    g = src.copy()
    g.name = name
    g['kin_v'] = 2
    g['kin_source'] = 'Sanctus Library car_paint, refurbished by Kinetic for machine paint'
    I = g.interface
    for nm, st, dv, lo, hi in (
            ('Paint Roughness', 'NodeSocketFloat', 0.35, 0.0, 1.0), ('Orange Peel', 'NodeSocketFloat', 0.3, 0.0, 5.0),
            ('Peel Scale', 'NodeSocketFloat', 1.0, 0.0, 100.0), ('Fade', 'NodeSocketFloat', 0.0, 0.0, 1.0),
            ('Chalk Color', 'NodeSocketColor', (0.6, 0.52, 0.3, 1.0), None, None),
            ('Grime', 'NodeSocketFloat', 0.0, 0.0, 1.0), ('Grime Color', 'NodeSocketColor', (0.035, 0.028, 0.02, 1.0), None, None),
            ('Chips', 'NodeSocketFloat', 0.0, 0.0, 1.0), ('Chip Scale', 'NodeSocketFloat', 1.0, 0.0, 100.0),
            ('Primer Color', 'NodeSocketColor', (0.16, 0.05, 0.032, 1.0), None, None),
            ('Rust', 'NodeSocketFloat', 0.0, 0.0, 1.0)):
        it = I.new_socket(nm, in_out='INPUT', socket_type=st)
        it.default_value = dv
        if lo is not None:
            it.min_value, it.max_value = lo, hi
    nt = g
    N = nt.nodes
    gi = next(n for n in N if n.bl_idname == 'NodeGroupInput')
    go = next(n for n in N if n.bl_idname == 'NodeGroupOutput')
    p = next(n for n in N if n.bl_idname == 'ShaderNodeBsdfPrincipled')
    coord = next(n for n in N if n.bl_idname == 'ShaderNodeGroup')          # the COORD DETECT group
    base = p.inputs['Base Color'].links[0].from_socket                      # paint + facing shade + grain
    flake_r = p.inputs['Roughness'].links[0].from_socket                    # per-flake roughness
    metal_in = p.inputs['Metallic'].links[0].from_socket
    coat_w = p.inputs['Coat Weight'].links[0].from_socket
    coat_r = p.inputs['Coat Roughness'].links[0].from_socket
    V = _sock(nt, coord, 'Vector', out=True)
    nb = NB(nt)
    nb._x, nb._y = 400, -900
    o = gi.outputs
    # fade: bleached, chalky, unevenly
    fvar = nb.add(0.7, nb.mul(nb.noise(V, scale=0.8, detail=3.0).outputs['Fac'], 0.6))
    # (lightening a saturated orange in linear colour turns it pink: fade toward a yellow-tan chalk, hue nudged yellow)
    faded = nb.mixc(nb.hsv(base, h=0.52, s=0.86, v=0.9), o['Chalk Color'], 0.22)
    col = nb.mixc(base, faded, nb.clamp01(nb.mul(o['Fade'], fvar)))
    # grime in the crevices (AO), blotchy
    ao = nb.node('ShaderNodeAmbientOcclusion')
    ao.inputs['Distance'].default_value = 0.08
    crev = nb.one_minus(ao.outputs['AO'])
    gmask = nb.clamp01(nb.mul(nb.mul(nb.mul(crev, 1.6), nb.add(0.5, nb.noise(V, scale=3.0, detail=4.0).outputs['Fac'])),
                              o['Grime']))
    col = nb.mixc(col, o['Grime Color'], gmask)
    # chips along the edges (Bevel normal against the true normal), stone chips scattered over the faces.
    # Round 6 (your P notes, "edges seem a bit rough"): at Chips 0 there are none at all (round 5 still chipped every
    # edge down to primer: the edge term alone crossed the threshold), the edge band is narrower and the chip outlines
    # are smooth (a low-detail noise) instead of ragged
    bev = nb.node('ShaderNodeBevel')
    bev.inputs['Radius'].default_value = 0.012
    geo = nb.geometry()
    edot = nb.vmath('DOT_PRODUCT', bev.outputs['Normal'], geo.outputs['Normal'])
    edge = nb.maprange(edot, 0.9997, 0.992, 0.0, 1.0, 'SMOOTHSTEP')
    cn = nb.noise(nb.vmath('SCALE', V, scale=nb.mul(o['Chip Scale'], 16.0)), scale=1.0, detail=2.5, rough=0.45).outputs['Fac']
    sv = nb.voronoi(nb.vmath('SCALE', V, scale=nb.mul(o['Chip Scale'], 70.0)), scale=1.0, feature='F1')
    spots = nb.mul(nb.maprange(sv.outputs['Distance'], 0.08, 0.3, 1.0, 0.0),
                   nb.math('GREATER_THAN', nb.sep(sv.outputs['Color'])[0], 0.8))
    field = nb.add(nb.add(nb.mul(cn, 0.6), nb.mul(edge, 0.55)), nb.add(nb.mul(crev, 0.1), nb.mul(spots, 0.45)))
    thr = nb.sub(1.0, nb.mul(o['Chips'], 0.55))
    on = nb.smooth(0.0, 0.04, o['Chips'])
    chip = nb.mul(nb.maprange(field, thr, nb.add(thr, 0.02), 0.0, 1.0, 'SMOOTHSTEP'), on)
    steel = nb.mul(nb.maprange(field, nb.add(thr, 0.07), nb.add(thr, 0.09), 0.0, 1.0, 'SMOOTHSTEP'), on)
    rn = nb.noise(nb.vmath('SCALE', V, scale=60.0), scale=1.0, detail=4.0).outputs['Fac']
    rust = nb.mul(steel, nb.maprange(rn, nb.sub(1.0, o['Rust']), nb.add(nb.sub(1.0, o['Rust']), 0.12), 0.0, 1.0))
    chip_col = nb.mixc(o['Primer Color'], nb.mixc((0.16, 0.16, 0.17), (0.11, 0.045, 0.018), rust), steel)
    col = nb.mixc(col, chip_col, chip)
    nt.links.new(col, p.inputs['Base Color'])
    nt.links.new(col, _sock(nt, go, 'Color Bake'))
    # roughness: satin enamel, a little flake variation, rougher where faded / grimy, primer and rust matte
    rough = nb.add(o['Paint Roughness'], nb.mul(nb.sub(flake_r, 0.5), nb.mul(o['Grain'], 0.2)))
    rough = nb.add(rough, nb.add(nb.mul(o['Fade'], 0.3), nb.mul(gmask, 0.25)))
    rough = nb.mixf(rough, nb.mixf(0.62, nb.mixf(0.42, 0.85, rust), steel), chip)
    rough = nb.clamp01(rough)
    nt.links.new(rough, p.inputs['Roughness'])
    nt.links.new(rough, _sock(nt, go, 'Roughness Bake'))
    met = nb.mixf(metal_in, 1.0, nb.mul(steel, nb.one_minus(rust)))
    nt.links.new(met, p.inputs['Metallic'])
    nt.links.new(met, _sock(nt, go, 'Metallic Bake'))
    # the coat goes where the paint is fresh
    cw = nb.mul(nb.mul(coat_w, nb.sub(1.0, nb.mul(o['Fade'], 0.75))),
                nb.mul(nb.one_minus(chip), nb.sub(1.0, nb.mul(gmask, 0.5))))
    nt.links.new(cw, p.inputs['Coat Weight'])
    nt.links.new(nb.clamp01(nb.add(coat_r, nb.mul(o['Fade'], 0.3))), p.inputs['Coat Roughness'])
    # orange peel in the coat; chip edges stepped into the paint
    peel = nb.noise(nb.vmath('SCALE', V, scale=nb.mul(o['Peel Scale'], 300.0)), scale=1.0, detail=3.0, rough=0.5).outputs['Fac']
    pb = nb.node('ShaderNodeBump')
    nt.links.new(nb.mul(o['Orange Peel'], 0.08), pb.inputs['Strength'])
    pb.inputs['Distance'].default_value = 0.001
    nt.links.new(peel, pb.inputs['Height'])
    nt.links.new(pb.outputs['Normal'], p.inputs['Coat Normal'])
    cb = nb.node('ShaderNodeBump')
    cb.inputs['Strength'].default_value = 0.45
    cb.inputs['Distance'].default_value = 0.0006
    nt.links.new(nb.sub(1.0, nb.add(nb.mul(chip, 0.6), nb.mul(steel, 0.4))), cb.inputs['Height'])
    nt.links.new(cb.outputs['Normal'], p.inputs['Normal'])
    return g


# ---------------------------------------------------------------------------- materials
def _shade(c, v=0.55, s=1.08):
    h, s0, v0 = colorsys.rgb_to_hsv(*lin_srgb(c))
    r, g_, b = colorsys.hsv_to_rgb(h, min(1.0, s0 * s), v0 * v)
    return hex_lin('#%02X%02X%02X' % tuple(int(round(max(0.0, min(1.0, x)) * 255)) for x in (r, g_, b)))


def paint_material(name, color, finish='factory', space=None, edge=None, metallic=0.0, grain=0.035, blend=0.32):
    """A machine paint: color (linear RGB or '#hex'), finish in FINISHES. space = an empty whose Object coordinates
    the peel / chips / grime use (machine-wide metres: see surface.space_m)."""
    if isinstance(color, str):
        color = hex_lin(color)
    F = FINISHES[finish]
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    out.location = (400, 0)
    grp = nt.nodes.new('ShaderNodeGroup')
    grp.node_tree = machine_paint_group()
    grp.location = (0, 0)
    vals = {'Color1': (*color, 1.0), 'Color2': (*(edge or _shade(color)), 1.0), 'Blend': blend, 'Metallic': metallic,
            'Grain': grain, 'Grain Scale': 1.0, 'Clearcoat': F['coat'], 'Clearcoat Roughness': F['coat_rough'],
            'Paint Roughness': F['paint_rough'], 'Orange Peel': F['peel'], 'Fade': F['fade'], 'Chips': F['chips'],
            'Rust': F['rust'], 'Grime': F['grime']}
    for k, v in vals.items():
        s = grp.inputs.get(k)
        if s is not None:
            s.default_value = v
    if space is not None:
        tc = nt.nodes.new('ShaderNodeTexCoord')
        tc.object = space
        tc.location = (-300, 0)
        nt.links.new(tc.outputs['Object'], grp.inputs['Vector'])
    nt.links.new(grp.outputs['BSDF'], out.inputs['Surface'])
    m['kin_paint'] = finish
    return m


def _base_color(mat):
    """The material's own base colour (follows a Mix node to its A colour), or None."""
    if not mat.node_tree:
        return None
    for p in [n for n in mat.node_tree.nodes if n.bl_idname == 'ShaderNodeBsdfPrincipled']:
        s = p.inputs['Base Color']
        if not s.is_linked:
            return tuple(s.default_value[:3])
        n = s.links[0].from_node
        if n.bl_idname == 'ShaderNodeRGB':
            return tuple(n.outputs[0].default_value[:3])
        if n.bl_idname in ('ShaderNodeMix', 'ShaderNodeMixRGB'):
            for inp in n.inputs:
                if inp.name in ('A', 'Color1') and inp.type == 'RGBA' and not inp.is_linked:
                    return tuple(inp.default_value[:3])
    return None


def classify(objs):
    """{material name: 'primary' | 'secondary' | 'dark'} for the painted materials of objs: saturated colours are the
    main paint (only the dominant hue: red reflectors and accents stay), light low-saturation colours (cream, beige,
    light grey) the second colour, near-black materials named like painted parts the dark paint."""
    cand = {}
    for o in objs:
        if 'decal' in o.name.lower():
            continue
        for s in getattr(o, 'material_slots', []):
            m = s.material
            if m is None or m.library is not None:
                continue
            orig = bpy.data.materials.get(m.get('kin_orig', '')) or m
            nm = orig.name.lower()
            if any(k in nm for k in SKIP_MAT) and not any(k in nm for k in ('paint', 'boom', 'chassis')):
                continue
            if 'paint' in nm and any(k in nm for k in ('red', 'white')):
                continue
            c = _base_color(orig)
            if c is None:
                continue
            h, sat, v = colorsys.rgb_to_hsv(*lin_srgb(c))
            role = None
            if sat >= 0.5 and v >= 0.35:
                role = 'primary'
            elif sat < 0.5 and v >= 0.55:
                role = 'secondary'
            elif v < 0.35 and any(k in nm for k in DARK_PARTS):
                role = 'dark'
            if role:
                cand[orig.name] = (role, h, orig.users)
    prim = [(u, h) for r, h, u in cand.values() if r == 'primary']
    if prim:
        h0 = max(prim)[1]
        for k, (r, h, u) in list(cand.items()):
            if r == 'primary' and min(abs(h - h0), 1.0 - abs(h - h0)) > 0.035:
                del cand[k]
    return {k: v[0] for k, v in cand.items()}


def apply(objs, brand, finish='factory', roles=None, hide_logos=False, dust=True):
    """Repaint objs (a machine) in a brand's colours (BRANDS key, or a dict with primary / secondary / dark hex
    colours) with a finish (FINISHES key). roles {material name: role} overrides the automatic classify(). Works on
    copies ('<material>.paint'; clear() puts the originals back). hide_logos hides decal objects that carry a brand
    logo or name. Returns {material name: paint material}."""
    B = BRANDS[brand] if isinstance(brand, str) else brand
    objs = [o for o in objs if o.type in {'MESH', 'CURVE', 'SURFACE', 'FONT'}]
    sp = space_m(objs)
    mapping = classify(objs)
    mapping.update(roles or {})
    cols = {'primary': B['primary'], 'secondary': B.get('secondary') or B['primary'], 'dark': B.get('dark', '#1A1B1D')}
    tag = brand if isinstance(brand, str) else 'custom'
    made = {}
    for o in objs:
        for s in getattr(o, 'material_slots', []):
            m = s.material
            if m is None:
                continue
            orig = bpy.data.materials.get(m.get('kin_orig', '')) or m
            role = mapping.get(orig.name)
            if role is None:
                continue
            pm = made.get(orig.name)
            if pm is None:
                pm = paint_material(f'{orig.name}.paint', cols[role], finish, space=sp,
                                    blend=0.32 if role != 'dark' else 0.2)
                if role == 'dark':
                    g = next(n for n in pm.node_tree.nodes if n.bl_idname == 'ShaderNodeGroup')
                    g.inputs['Chalk Color'].default_value = (0.2, 0.2, 0.2, 1.0)
                    g.inputs['Fade'].default_value *= 0.5
                pm['kin_orig'] = orig.name
                pm['kin_paint_brand'] = tag
                pm['kin_paint_role'] = role
                made[orig.name] = pm
                if dust and FINISHES[finish]['dust'] > 0:
                    dust_film(pm, sp, amount=FINISHES[finish]['dust'], color=(0.48, 0.43, 0.36), crevice=0.3)
            s.material = pm
    if hide_logos:
        for o in objs:
            nm = o.name.lower()
            if 'decal' in nm and any(k in nm for k in LOGO_KEYS) and not o.hide_render:
                o.hide_render = True
                o.hide_viewport = True
                o['kin_paint_hid'] = True
    return made


def clear(objs):
    """The original materials back (the paint copies and any surface looks on them) and hidden logos shown again."""
    from .surface import clear as surface_clear
    for o in objs:
        if o.get('kin_paint_hid'):
            o.hide_render = False
            o.hide_viewport = False
            del o['kin_paint_hid']
    return surface_clear(objs)
