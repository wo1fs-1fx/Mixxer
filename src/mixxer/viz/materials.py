"""Visualizer materials: worn dark metal that glows in one accent colour where the audio is loud.

Each visualizer layer gets its own copy (MX_Viz_<layer>) so layers can differ. The knobs are named nodes the
Mixxer panel draws as sliders: MX Accent, MX Hot, MX Glow, MX Base Glow, MX Gamma, MX Age Fade, MX Metal,
MX Roughness. The geometry-node groups store mx_val / mx_age / mx_u / mx_kick on every point.
"""
import bpy

PALETTES = {
    # name: (accent, hot, metal base, fog tint, key light, label)
    'BLOOD': ('#ff1a00', '#ff7a3c', '#15171a', '#e7e7e7', '#aed1ff', 'Blood red'),
    'EMBER': ('#ff5914', '#ffb36c', '#17140f', '#e9e2da', '#c3ceff', 'Ember'),
    'SICK': ('#7dff5c', '#e7ffe6', '#101410', '#95ad93', '#d5ffd3', 'Sick green'),
    'STEEL': ('#2f7dff', '#92e9ff', '#121519', '#dfe6ee', '#c3ceff', 'Cold steel'),
    'MOON': ('#c3ceff', '#ffffff', '#14161a', '#e7e7e7', '#aed1ff', 'Moonlight'),
    'TOXIC': ('#d000ff', '#ff6bd5', '#141016', '#e2dae8', '#aed1ff', 'Violet'),
    # bright accents for the bright sets (not the house look)
    # (their metal is light: polished chrome, pearl and gold that mirror a bright set instead of dark steel)
    'CANDY': ('#ff3d9a', '#ffd166', '#e6cfdc', '#ffe3ef', '#fff1f6', 'Candy pink'),
    'AQUA': ('#00a2ff', '#9ff6ff', '#cfdbe4', '#e2f4ff', '#d8f0ff', 'Aqua'),
    'GOLD': ('#ffa200', '#fff0b3', '#e0c88f', '#fff2d9', '#fff4e0', 'Gold'),
    'HOLO': ('#8f4dff', '#7ff7ff', '#d6cdee', '#efe6ff', '#e8f6ff', 'Holo violet'),
}
ORDER = ['BLOOD', 'EMBER', 'SICK', 'STEEL', 'MOON', 'TOXIC', 'CANDY', 'AQUA', 'GOLD', 'HOLO']


def _srgb(v):
    v = max(0.0, min(1.0, v))
    return v * 12.92 if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055


def to_hex(rgb_linear):
    return '#%02x%02x%02x' % tuple(int(round(255 * _srgb(c))) for c in rgb_linear[:3])


def custom_palette(rgb_linear):
    """PALETTES['CUSTOM'] from a colour picked in the panel (scene-linear RGB): the accent, a lighter 'hot' tint
    toward white for the peaks, the usual dark metal, fog and key light."""
    acc = to_hex(rgb_linear)
    hot = to_hex(tuple(c + (1.0 - c) * 0.45 for c in rgb_linear[:3]))
    PALETTES['CUSTOM'] = (acc, hot, '#15171a', '#e7e7e7', '#aed1ff', 'Custom')
    return 'CUSTOM'


def lin(h):
    """'#rrggbb' -> linear RGB tuple."""
    h = h.lstrip('#')
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
                 for v in (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)))


def _rgb(nt, name, color, loc):
    n = nt.nodes.new('ShaderNodeRGB')
    n.name = n.label = name
    n.outputs[0].default_value = lin(color) + (1.0,)
    n.location = loc
    return n


def _val(nt, name, v, loc):
    n = nt.nodes.new('ShaderNodeValue')
    n.name = n.label = name
    n.outputs[0].default_value = v
    n.location = loc
    return n


def viz_material(name, palette='BLOOD', glow=2.2):
    acc, hot, base = PALETTES[palette][:3]
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m['mixxer'] = 1
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    N.clear()
    out = N.new('ShaderNodeOutputMaterial')
    out.location = (900, 0)
    bsdf = N.new('ShaderNodeBsdfPrincipled')
    bsdf.location = (560, 0)
    a_val = N.new('ShaderNodeAttribute')
    a_val.attribute_type, a_val.attribute_name = 'GEOMETRY', 'mx_val'
    a_val.location = (-700, 200)
    a_age = N.new('ShaderNodeAttribute')
    a_age.attribute_type, a_age.attribute_name = 'GEOMETRY', 'mx_age'
    a_age.location = (-700, -60)
    acc_n = _rgb(nt, 'MX Accent', acc, (-460, 420))
    hot_n = _rgb(nt, 'MX Hot', hot, (-460, 260))
    base_n = _rgb(nt, 'MX Metal', base, (100, 300))
    glow_n = _val(nt, 'MX Glow', glow, (-200, -300))
    bglow_n = _val(nt, 'MX Base Glow', 0.02, (-200, -400))
    gam_n = _val(nt, 'MX Gamma', 2.0, (-460, 40))
    fade_n = _val(nt, 'MX Age Fade', 0.9, (-460, -160))
    rough_n = _val(nt, 'MX Roughness', 0.34, (100, 120))
    # value -> 0..1 shaped
    clamp = N.new('ShaderNodeClamp')
    clamp.location = (-460, 160)
    clamp.inputs['Max'].default_value = 1.5
    L.new(a_val.outputs['Fac'], clamp.inputs['Value'])
    powr = N.new('ShaderNodeMath')
    powr.operation = 'POWER'
    powr.location = (-260, 160)
    L.new(clamp.outputs[0], powr.inputs[0])
    L.new(gam_n.outputs[0], powr.inputs[1])
    # colour: accent -> hot at peaks
    mixc = N.new('ShaderNodeMix')
    mixc.data_type = 'RGBA'
    mixc.location = (-40, 300)
    mixc.clamp_factor = True
    L.new(powr.outputs[0], next(s for s in mixc.inputs if s.identifier == 'Factor_Float'))
    sock_a = next(s for s in mixc.inputs if s.identifier == 'A_Color')
    sock_b = next(s for s in mixc.inputs if s.identifier == 'B_Color')
    L.new(acc_n.outputs[0], sock_a)
    L.new(hot_n.outputs[0], sock_b)
    res_c = next(s for s in mixc.outputs if s.identifier == 'Result_Color')
    # strength: glow * (base + value^gamma) * (1 - fade * age)
    addb = N.new('ShaderNodeMath')
    addb.operation = 'ADD'
    addb.location = (-40, 80)
    L.new(powr.outputs[0], addb.inputs[0])
    L.new(bglow_n.outputs[0], addb.inputs[1])
    agef = N.new('ShaderNodeMath')
    agef.operation = 'MULTIPLY_ADD'
    agef.location = (-260, -80)
    L.new(a_age.outputs['Fac'], agef.inputs[0])
    neg = N.new('ShaderNodeMath')
    neg.operation = 'MULTIPLY'
    neg.location = (-260, -200)
    neg.inputs[1].default_value = -1.0
    L.new(fade_n.outputs[0], neg.inputs[0])
    L.new(neg.outputs[0], agef.inputs[1])
    agef.inputs[2].default_value = 1.0
    m1 = N.new('ShaderNodeMath')
    m1.operation = 'MULTIPLY'
    m1.location = (140, 0)
    L.new(addb.outputs[0], m1.inputs[0])
    L.new(agef.outputs[0], m1.inputs[1])
    m2 = N.new('ShaderNodeMath')
    m2.operation = 'MULTIPLY'
    m2.location = (300, -60)
    L.new(m1.outputs[0], m2.inputs[0])
    L.new(glow_n.outputs[0], m2.inputs[1])
    a_gl = N.new('ShaderNodeAttribute')
    a_gl.attribute_type, a_gl.attribute_name = 'GEOMETRY', 'mx_glow'
    a_gl.location = (140, -260)
    m3 = N.new('ShaderNodeMath')
    m3.operation = 'MULTIPLY'
    m3.location = (420, -160)
    L.new(m2.outputs[0], m3.inputs[0])
    L.new(a_gl.outputs['Fac'], m3.inputs[1])
    L.new(res_c, bsdf.inputs['Emission Color'])
    L.new(m3.outputs[0], bsdf.inputs['Emission Strength'])
    L.new(base_n.outputs[0], bsdf.inputs['Base Color'])
    bsdf.inputs['Metallic'].default_value = 0.85
    L.new(rough_n.outputs[0], bsdf.inputs['Roughness'])
    L.new(bsdf.outputs[0], out.inputs['Surface'])
    m['mx_palette'] = palette
    return m


def set_palette(mat, palette):
    acc, hot, base = PALETTES[palette][:3]
    nt = mat.node_tree
    lab = bpy.data.materials.get('MX_Label_Mat')
    if lab is not None and lab.node_tree.nodes.get('MX Accent'):
        lab.node_tree.nodes['MX Accent'].outputs[0].default_value = lin(acc) + (1.0,)
    for nm, c in (('MX Accent', acc), ('MX Hot', hot), ('MX Metal', base)):
        n = nt.nodes.get(nm)
        if n:
            n.outputs[0].default_value = lin(c) + (1.0,)
    mat['mx_palette'] = palette


def knob(mat, name):
    n = mat.node_tree.nodes.get(name) if mat and mat.node_tree else None
    return n.outputs[0] if n else None


# ------------------------------------------------------------------------------------ v55: what a surface shows
# Preset Settings lists a colour or a knob only when it can change the picture. A surface carries the knobs every
# surface is given (the accent, the peaks' colour, the roughness ...) whether or not it draws with them, and some
# only count while another knob is up (the dashes' length while there are dashes). So: the nodes that lead to the
# material's output, with the constants folded on the way - behind a mix whose factor is 0 or 1 only the side it
# takes, behind a product with 0 only the 0, behind an emission of strength 0 only the strength. A value a driver
# or a keyframe sets is not a constant (the song moves it).
_REACH = {}
_FOLD = {'ADD': lambda a, b: a + b, 'SUBTRACT': lambda a, b: a - b, 'MULTIPLY': lambda a, b: a * b,
         'DIVIDE': lambda a, b: a / b if abs(b) > 1e-12 else 0.0, 'MAXIMUM': max, 'MINIMUM': min,
         'GREATER_THAN': lambda a, b: 1.0 if a > b else 0.0, 'LESS_THAN': lambda a, b: 1.0 if a < b else 0.0}
# a Principled BSDF's inputs that only count while their weight is not 0
_GATED = {'Emission Color': 'Emission Strength', 'Coat Roughness': 'Coat Weight', 'Coat IOR': 'Coat Weight',
          'Coat Tint': 'Coat Weight', 'Coat Normal': 'Coat Weight', 'Sheen Roughness': 'Sheen Weight',
          'Sheen Tint': 'Sheen Weight', 'Subsurface Radius': 'Subsurface Weight',
          'Subsurface Scale': 'Subsurface Weight', 'Subsurface IOR': 'Subsurface Weight',
          'Subsurface Anisotropy': 'Subsurface Weight', 'Thin Film IOR': 'Thin Film Thickness'}
# the shaders that take light (a light's colour, a roughness show only on these)
_LIT = ('ShaderNodeBsdf', 'ShaderNodeSubsurfaceScattering', 'ShaderNodeVolumePrincipled', 'ShaderNodeVolumeScatter',
        'ShaderNodeEeveeSpecular', 'ShaderNodeShaderToRGB', 'ShaderNodeAmbientOcclusion', 'ShaderNodeGroup')
_UNLIT = ('ShaderNodeBsdfTransparent',)


class _Fold:
    def __init__(self, nt):
        self.nt = nt
        self.drv = set()
        ad = nt.animation_data
        if ad is not None:
            for fc in ad.drivers:
                self.drv.add(fc.data_path)
            if ad.action is not None:
                self.drv.add('*')               # (keyframes somewhere in it: no value is taken as constant)
        self.into = {}
        for lk in nt.links:
            if lk.is_muted or not lk.is_valid:
                continue
            self.into.setdefault(lk.to_socket.as_pointer(), []).append(lk)
        self.memo = {}

    def _driven(self, node, kind, idx):
        return '*' in self.drv or 'nodes["%s"].%s[%d].default_value' % (node.name, kind, idx) in self.drv

    def value_in(self, node, idx):
        """The constant an input holds (a number), or None when it is not one."""
        sock = node.inputs[idx]
        lks = self.into.get(sock.as_pointer())
        if lks:
            return self.value_out(lks[0].from_node, lks[0].from_socket) if len(lks) == 1 else None
        if self._driven(node, 'inputs', idx):
            return None
        try:
            return float(sock.default_value)
        except (TypeError, ValueError, AttributeError):
            return None

    def value_out(self, node, sock):
        key = sock.as_pointer()
        if key not in self.memo:
            self.memo[key] = None               # (a loop reads as not constant)
            self.memo[key] = self._value_out(node)
        return self.memo[key]

    def _value_out(self, node):
        t = node.bl_idname
        if node.mute:
            return None
        if t == 'ShaderNodeValue':
            return None if self._driven(node, 'outputs', 0) else float(node.outputs[0].default_value)
        if t == 'NodeReroute':
            return self.value_in(node, 0)
        if t == 'ShaderNodeMath':
            a, b = self.value_in(node, 0), self.value_in(node, 1)
            if node.operation == 'MULTIPLY' and (a == 0.0 or b == 0.0):
                return 0.0
            f = _FOLD.get(node.operation)
            if f is None or a is None or b is None:
                return None
            r = float(f(a, b))
            return min(1.0, max(0.0, r)) if node.use_clamp else r
        return None

    def _is(self, node, idx, want):
        v = self.value_in(node, idx)
        return v is not None and abs(v - want) < 1e-9

    def live_inputs(self, node):
        """The indices of a node's inputs that can change what it gives."""
        t = node.bl_idname
        ins = [i for i, s_ in enumerate(node.inputs) if s_.enabled]
        if node.mute:
            return ins
        if t == 'ShaderNodeMix':
            pair = {'FLOAT': (2, 3), 'VECTOR': (4, 5), 'RGBA': (6, 7), 'ROTATION': (8, 9)}.get(node.data_type)
            if pair is not None and (node.data_type != 'VECTOR' or node.factor_mode == 'UNIFORM'):
                if self._is(node, 0, 0.0):
                    return [0, pair[0]]
                if self._is(node, 0, 1.0) and (node.data_type != 'RGBA' or node.blend_type == 'MIX'):
                    return [0, pair[1]]
            return ins
        if t == 'ShaderNodeMixShader' or t == 'ShaderNodeMixRGB':
            if self._is(node, 0, 0.0):
                return [0, 1]
            if self._is(node, 0, 1.0) and (t == 'ShaderNodeMixShader' or node.blend_type == 'MIX'):
                return [0, 2]
            return ins
        if t == 'ShaderNodeMath' and node.operation == 'MULTIPLY':
            zero = [i for i in (0, 1) if self._is(node, i, 0.0)]
            return zero or ins
        if t == 'ShaderNodeVectorMath' and node.operation == 'SCALE':
            i = node.inputs.find('Scale')
            return [i] if i >= 0 and self._is(node, i, 0.0) else ins
        if t == 'ShaderNodeEmission':
            i = node.inputs.find('Strength')
            return [i] if i >= 0 and self._is(node, i, 0.0) else ins
        if t == 'ShaderNodeBsdfPrincipled':
            out = []
            mirror = any(not self._zero(node, nm) for nm in ('Specular IOR Level', 'Metallic', 'Transmission Weight'))
            for i in ins:
                nm = node.inputs[i].name
                gate = _GATED.get(nm)
                g = node.inputs.find(gate) if gate else -1
                if g >= 0 and self._is(node, g, 0.0):
                    continue
                if nm == 'Roughness' and not mirror:        # (nothing glossy to be rough: a matt base, an emission)
                    continue
                out.append(i)
            return out
        return ins

    def _zero(self, node, name):
        i = node.inputs.find(name)
        return i < 0 or self._is(node, i, 0.0)

    def emitter(self, node):
        """A Principled BSDF no light shows on: a black base, nothing glossy, no glass, coat, sheen or subsurface -
        it only emits (the screens, the phosphor)."""
        i = node.inputs.find('Base Color')
        if i < 0 or self.into.get(node.inputs[i].as_pointer()) or self._driven(node, 'inputs', i):
            return False
        if max(node.inputs[i].default_value[:3]) > 1e-4:
            return False
        return all(self._zero(node, nm) for nm in ('Specular IOR Level', 'Metallic', 'Transmission Weight',
                                                   'Coat Weight', 'Sheen Weight', 'Subsurface Weight'))

    def lit(self, seen):
        """Does a shader that takes light lead to the output?"""
        for n in self.nt.nodes:
            if n.name not in seen or not n.bl_idname.startswith(_LIT) or n.bl_idname.startswith(_UNLIT):
                continue
            if n.bl_idname == 'ShaderNodeBsdfPrincipled' and self.emitter(n):
                continue
            return True
        return False

    def live(self):
        nt = self.nt
        todo = [n for n in nt.nodes if n.bl_idname == 'ShaderNodeOutputMaterial' and n.is_active_output] or \
            [n for n in nt.nodes if n.bl_idname == 'ShaderNodeOutputMaterial']
        seen = set(n.name for n in todo)
        socks = [s_ for n in todo for s_ in n.inputs]
        while socks:
            for lk in self.into.get(socks.pop().as_pointer(), ()):
                src = lk.from_node
                if src.name in seen:
                    continue
                seen.add(src.name)
                socks.extend(src.inputs[i] for i in self.live_inputs(src))
        return seen


def _reach(mat):
    """The names of the material's nodes that can change what it shows (v55; see above). Kept for a moment: a
    redraw asks for every knob of the surface, and a knob that was turned may have opened another's branch."""
    import time
    nt = mat.node_tree
    sig = (len(nt.nodes), len(nt.links))
    now = time.monotonic()
    hit = _REACH.get(mat.name)
    if hit is not None and hit[0] == sig and now - hit[1] < 0.12:
        return hit[2]
    fold = _Fold(nt)
    seen = fold.live()
    if len(_REACH) > 64:
        _REACH.clear()
    _REACH[mat.name] = (sig, now, seen, fold.lit(seen))
    return seen


def forget_reach():
    """Nothing kept: the next question is answered from the surfaces as they are now (a preset just set its knobs)."""
    _REACH.clear()


def knob_live(mat, name):
    """v55: can this knob change what the surface shows now - is its node on a path to the material's output, the
    constants folded? Preset Settings lists only the ones that can."""
    n = mat.node_tree.nodes.get(name) if mat and mat.node_tree else None
    if n is None or not n.outputs:
        return False
    try:
        return n.name in _reach(mat)
    except Exception:
        return True


def takes_light(mat):
    """v55: does the surface answer to a light - a shader that is lit among the nodes that make its picture? (An
    emission and a transparency alone do not, nor a Principled BSDF that only emits: a light's colour changes
    nothing on them.)"""
    if mat is None or not mat.node_tree:
        return False
    try:
        _reach(mat)
        return bool(_REACH[mat.name][3])
    except Exception:
        return True


def floor_material():
    m = bpy.data.materials.get('MX_Floor_Wet') or bpy.data.materials.new('MX_Floor_Wet')
    m['mixxer'] = 1
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    N.clear()
    out = N.new('ShaderNodeOutputMaterial')
    out.location = (700, 0)
    b = N.new('ShaderNodeBsdfPrincipled')
    b.location = (400, 0)
    b.inputs['Base Color'].default_value = lin('#0b0c0d') + (1.0,)
    b.inputs['Metallic'].default_value = 0.0
    tc = N.new('ShaderNodeTexCoord')
    tc.location = (-700, 0)
    nz = N.new('ShaderNodeTexNoise')
    nz.location = (-480, 60)
    nz.inputs['Scale'].default_value = 0.35
    nz.inputs['Detail'].default_value = 6.0
    nz.inputs['Roughness'].default_value = 0.6
    L.new(tc.outputs['Object'], nz.inputs['Vector'])
    ramp = N.new('ShaderNodeMapRange')
    ramp.location = (-240, 60)
    ramp.inputs['From Min'].default_value = 0.42
    ramp.inputs['From Max'].default_value = 0.62
    ramp.inputs['To Min'].default_value = 0.06   # wet patches mirror the glow
    ramp.inputs['To Max'].default_value = 0.55
    L.new(nz.outputs['Factor'], ramp.inputs['Value'])
    L.new(ramp.outputs[0], b.inputs['Roughness'])
    rv = N.new('ShaderNodeValue')
    rv.name = rv.label = 'MX Wetness'
    rv.outputs[0].default_value = 0.06
    rv.location = (-480, -160)
    L.new(rv.outputs[0], ramp.inputs['To Min'])
    bump = N.new('ShaderNodeBump')
    bump.location = (100, -200)
    bump.inputs['Strength'].default_value = 0.08
    nz2 = N.new('ShaderNodeTexNoise')
    nz2.location = (-240, -260)
    nz2.inputs['Scale'].default_value = 6.0
    nz2.inputs['Detail'].default_value = 8.0
    L.new(tc.outputs['Object'], nz2.inputs['Vector'])
    L.new(nz2.outputs['Factor'], bump.inputs['Height'])
    L.new(bump.outputs['Normal'], b.inputs['Normal'])
    L.new(b.outputs[0], out.inputs['Surface'])
    return m


def fog_material(density=0.02, anisotropy=0.6, color='#e7e7e7'):
    m = bpy.data.materials.get('MX_VOL_Fog') or bpy.data.materials.new('MX_VOL_Fog')
    m['mixxer'] = 1
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    N.clear()
    out = N.new('ShaderNodeOutputMaterial')
    vs = N.new('ShaderNodeVolumeScatter')
    vs.name = 'MX Fog'
    vs.inputs['Color'].default_value = lin(color) + (1.0,)
    vs.inputs['Density'].default_value = density
    vs.inputs['Anisotropy'].default_value = anisotropy
    L.new(vs.outputs[0], out.inputs['Volume'])
    return m


def black_material():
    """Matte black used by the hidden-line curtains: no glow, no reflections, hides what is behind it. On a
    transparent film it becomes a holdout ('MX Holdout' = 1): it still hides the lines behind it but leaves alpha
    0, so the curtains never show as black shapes over footage."""
    m = bpy.data.materials.get('MX_Black')
    if m is not None and m.node_tree and m.node_tree.nodes.get('MX Holdout') is not None:
        return m
    m = m or bpy.data.materials.new('MX_Black')
    m['mixxer'] = 1
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    b = nt.nodes.new('ShaderNodeBsdfDiffuse')
    b.inputs['Color'].default_value = (0.0, 0.0, 0.0, 1.0)
    ho = nt.nodes.new('ShaderNodeHoldout')
    mx = nt.nodes.new('ShaderNodeMixShader')
    v = nt.nodes.new('ShaderNodeValue')
    v.name = v.label = 'MX Holdout'
    v.outputs[0].default_value = 1.0 if bpy.context.scene.render.film_transparent else 0.0
    nt.links.new(v.outputs[0], mx.inputs[0])
    nt.links.new(b.outputs[0], mx.inputs[1])
    nt.links.new(ho.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs['Surface'])
    return m


def set_holdout(on):
    m = black_material()
    m.node_tree.nodes['MX Holdout'].outputs[0].default_value = 1.0 if on else 0.0


def edge_glow_material(name='MX_Label_Mat', palette='BLOOD', faces='#16181b', strength=7.0):
    """Dark metal faces, glowing bevels/sides (for text: the wordmark and the stem labels)."""
    acc = PALETTES[palette][0]
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m['mixxer'] = 1
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    N.clear()
    out = N.new('ShaderNodeOutputMaterial')
    bs = N.new('ShaderNodeBsdfPrincipled')
    bs.inputs['Base Color'].default_value = lin(faces) + (1.0,)
    bs.inputs['Metallic'].default_value = 0.9
    bs.inputs['Roughness'].default_value = 0.28
    geo = N.new('ShaderNodeNewGeometry')
    tr = N.new('ShaderNodeVectorTransform')
    tr.vector_type, tr.convert_from, tr.convert_to = 'NORMAL', 'WORLD', 'OBJECT'
    L.new(geo.outputs['Normal'], tr.inputs['Vector'])
    sep = N.new('ShaderNodeSeparateXYZ')
    L.new(tr.outputs['Vector'], sep.inputs[0])
    ab = N.new('ShaderNodeMath')
    ab.operation = 'ABSOLUTE'
    L.new(sep.outputs['Z'], ab.inputs[0])  # text front faces point along the curve's local Z
    mr = N.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = 0.55, 0.98
    mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = strength, 0.1
    L.new(ab.outputs[0], mr.inputs['Value'])
    rgb = N.new('ShaderNodeRGB')
    rgb.name = rgb.label = 'MX Accent'
    rgb.outputs[0].default_value = lin(acc) + (1.0,)
    L.new(rgb.outputs[0], bs.inputs['Emission Color'])
    L.new(mr.outputs[0], bs.inputs['Emission Strength'])
    L.new(bs.outputs[0], out.inputs['Surface'])
    return m


def pyro_material(name, palette='BLOOD'):
    """Fire and smoke for MX Pyro's volume: its 'density' grid is the smoke (and the fire's body), its 'flame' grid
    glows from deep orange to a yellow-white core, its 'co2' grid turns the smoke white (Smoke Jet). Knobs: MX Glow
    (fire brightness), MX Smoke Density, MX Fire, MX Fire Core, MX Smoke, MX CO2, MX Accent (+ MX Accent Tint: 0 =
    natural fire, 1 = fire in the accent colour)."""
    acc = PALETTES.get(palette, PALETTES['BLOOD'])[0]
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m['mixxer'] = 1
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    N.clear()
    out = N.new('ShaderNodeOutputMaterial')
    out.location = (1100, 0)
    pv = N.new('ShaderNodeVolumePrincipled')
    pv.location = (800, 0)
    for nm_ in ('Density Attribute', 'Temperature Attribute', 'Color Attribute'):
        s = pv.inputs.get(nm_)
        if s is not None:
            try:
                s.default_value = ''
            except Exception:
                pass
    pv.inputs['Anisotropy'].default_value = 0.3

    def attr(nm_, loc):
        a = N.new('ShaderNodeAttribute')
        a.attribute_type, a.attribute_name = 'GEOMETRY', nm_
        a.location = loc
        return a.outputs['Fac']
    dens, flame, co2 = attr('density', (-900, 200)), attr('flame', (-900, -100)), attr('co2', (-900, -350))
    glow = _val(nt, 'MX Glow', 3.5, (-300, -260))
    sdens = _val(nt, 'MX Smoke Density', 1.5, (-300, 360))
    cglow = _val(nt, 'MX CO2 Glow', 0.5, (-300, -680))
    tint = _val(nt, 'MX Accent Tint', 0.0, (-300, -520))
    fire = _rgb(nt, 'MX Fire', '#ff3300', (-300, -380))
    core = _rgb(nt, 'MX Fire Core', '#ffb347', (-520, -380))
    smoke = _rgb(nt, 'MX Smoke', '#262628', (100, 420))
    white = _rgb(nt, 'MX CO2', '#e9ecef', (100, 300))
    accn = _rgb(nt, 'MX Accent', acc, (-520, -560))
    # break the smoke up: a noise in object space
    tc = N.new('ShaderNodeTexCoord')
    tc.location = (-1100, 500)
    nz = N.new('ShaderNodeTexNoise')
    nz.location = (-900, 500)
    nz.inputs['Scale'].default_value = 2.2
    nz.inputs['Detail'].default_value = 4.0
    nz.inputs['Roughness'].default_value = 0.6
    L.new(tc.outputs['Object'], nz.inputs['Vector'])
    mr = N.new('ShaderNodeMapRange')
    mr.location = (-700, 500)
    mr.inputs['From Min'].default_value, mr.inputs['From Max'].default_value = 0.3, 0.72
    mr.inputs['To Min'].default_value, mr.inputs['To Max'].default_value = 0.15, 1.3
    L.new(nz.outputs['Fac'], mr.inputs['Value'])

    def math(op, a, b, loc):
        n = N.new('ShaderNodeMath')
        n.operation = op
        n.location = loc
        for i, v in enumerate((a, b)):
            if isinstance(v, bpy.types.NodeSocket):
                L.new(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n.outputs[0]
    d = math('MULTIPLY', dens, mr.outputs['Result'], (-500, 300))
    d = math('MULTIPLY', d, sdens.outputs[0], (-300, 250))
    d = math('ADD', d, math('MULTIPLY', flame, 1.2, (-500, 50)), (-100, 200))
    L.new(d, pv.inputs['Density'])
    # smoke colour: dark, or white where the CO2 grid is
    wf = math('DIVIDE', co2, math('MAXIMUM', dens, 1e-4, (-500, -250)), (-300, -150))
    mxs = N.new('ShaderNodeMix')
    mxs.data_type = 'RGBA'
    mxs.clamp_factor = True
    mxs.location = (400, 380)
    L.new(wf, next(s for s in mxs.inputs if s.identifier == 'Factor_Float'))
    L.new(smoke.outputs[0], next(s for s in mxs.inputs if s.identifier == 'A_Color'))
    L.new(white.outputs[0], next(s for s in mxs.inputs if s.identifier == 'B_Color'))
    L.new(next(s for s in mxs.outputs if s.identifier == 'Result_Color'), pv.inputs['Color'])
    # fire: hotter = brighter and whiter
    hot = math('MINIMUM', math('MULTIPLY', flame, 1.6, (-500, -150)), 1.0, (-300, -50))
    mxf = N.new('ShaderNodeMix')
    mxf.data_type = 'RGBA'
    mxf.clamp_factor = True
    mxf.location = (0, -380)
    L.new(math('POWER', hot, 1.6, (-100, -150)), next(s for s in mxf.inputs if s.identifier == 'Factor_Float'))
    L.new(fire.outputs[0], next(s for s in mxf.inputs if s.identifier == 'A_Color'))
    L.new(core.outputs[0], next(s for s in mxf.inputs if s.identifier == 'B_Color'))
    mxa = N.new('ShaderNodeMix')
    mxa.data_type = 'RGBA'
    mxa.clamp_factor = True
    mxa.location = (250, -420)
    L.new(tint.outputs[0], next(s for s in mxa.inputs if s.identifier == 'Factor_Float'))
    L.new(next(s for s in mxf.outputs if s.identifier == 'Result_Color'),
          next(s for s in mxa.inputs if s.identifier == 'A_Color'))
    L.new(accn.outputs[0], next(s for s in mxa.inputs if s.identifier == 'B_Color'))
    L.new(next(s for s in mxa.outputs if s.identifier == 'Result_Color'), pv.inputs['Emission Color'])
    L.new(math('MULTIPLY', math('POWER', flame, 1.15, (100, -200)), glow.outputs[0], (400, -200)),
          pv.inputs['Emission Strength'])
    # CO2 smoke catches the stage light: a little white glow of its own so it shows on a black stage
    em = N.new('ShaderNodeEmission')
    em.location = (800, -300)
    L.new(white.outputs[0], em.inputs['Color'])
    L.new(math('MULTIPLY', co2, cglow.outputs[0], (600, -350)), em.inputs['Strength'])
    add = N.new('ShaderNodeAddShader')
    add.location = (950, -100)
    L.new(pv.outputs[0], add.inputs[0])
    L.new(em.outputs[0], add.inputs[1])
    L.new(add.outputs[0], out.inputs['Volume'])
    m['mx_palette'] = palette
    return m


def wax_material(name='MX_Wax'):
    """Candle wax (Candles): warm ivory, a little light through it, soft; shared by every candle layer."""
    m = bpy.data.materials.get(name)
    if m is not None and m.node_tree and m.node_tree.nodes.get('Principled BSDF'):
        return m
    m = m or bpy.data.materials.new(name)
    m['mixxer'] = 1
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    b = nt.nodes.new('ShaderNodeBsdfPrincipled')
    b.inputs['Base Color'].default_value = lin('#d9c9a8') + (1.0,)
    b.inputs['Roughness'].default_value = 0.45
    b.inputs['Subsurface Weight'].default_value = 0.35
    b.inputs['Subsurface Radius'].default_value = (0.6, 0.35, 0.2)
    b.inputs['Subsurface Scale'].default_value = 0.02
    nt.links.new(b.outputs[0], out.inputs['Surface'])
    return m
