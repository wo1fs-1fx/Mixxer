"""
kinetic.nodes - a small node-building helper for shader node groups (Blender 5.2).

Every helper takes either sockets or plain values: a socket is linked, a value is written into the input.
"""
import bpy


def _set_input(sock, val, links):
    if val is None:
        return
    if isinstance(val, bpy.types.NodeSocket):
        links.new(val, sock)
    else:
        try:
            if hasattr(sock, 'default_value'):
                dv = sock.default_value
                if hasattr(dv, '__len__') and not isinstance(val, (list, tuple)):
                    val = [val] * len(dv)
                    if len(dv) == 4:
                        val[3] = 1.0
                elif hasattr(dv, '__len__') and len(val) == 3 and len(dv) == 4:
                    val = (*val, 1.0)
                sock.default_value = val
        except Exception as e:
            raise RuntimeError(f'cannot set {sock.node.name}.{sock.name} = {val!r}: {e}')


class NB:
    """Node builder bound to one node tree. Nodes are laid out left to right in creation order."""

    def __init__(self, tree):
        self.t = tree
        self.nodes = tree.nodes
        self.links = tree.links
        self._x = -1600
        self._y = 0
        self._i = 0

    # ------------------------------------------------------------------ basics
    def node(self, kind, label=None, **props):
        n = self.nodes.new(kind)
        self._i += 1
        n.location = (self._x + (self._i % 12) * 150, self._y - (self._i // 12) * 220)
        if label:
            n.label = label
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def link(self, a, b):
        _set_input(b, a, self.links)

    def inp(self, node, key, val):
        _set_input(node.inputs[key], val, self.links)

    def sock(self, node, name, out=True, kind=None):
        coll = node.outputs if out else node.inputs
        for s in coll:
            if s.name == name and (kind is None or s.type == kind) and getattr(s, 'enabled', True):
                return s
        for s in coll:
            if s.name == name and (kind is None or s.type == kind):
                return s
        raise KeyError(f'{node.bl_idname} has no {"output" if out else "input"} {name} ({kind})')

    # ------------------------------------------------------------------ math
    def math(self, op, a, b=None, c=None, clamp=False):
        n = self.node('ShaderNodeMath', operation=op, use_clamp=clamp)
        for i, v in enumerate((a, b, c)):
            if v is not None:
                self.inp(n, i, v)
        return n.outputs[0]

    def add(self, a, b): return self.math('ADD', a, b)
    def sub(self, a, b): return self.math('SUBTRACT', a, b)
    def mul(self, a, b): return self.math('MULTIPLY', a, b)
    def div(self, a, b): return self.math('DIVIDE', a, b)
    def mx(self, a, b): return self.math('MAXIMUM', a, b)
    def mn(self, a, b): return self.math('MINIMUM', a, b)
    def pw(self, a, b): return self.math('POWER', a, b)
    def absf(self, a): return self.math('ABSOLUTE', a)
    def fract(self, a): return self.math('FRACT', a)
    def floor(self, a): return self.math('FLOOR', a)
    def sin(self, a): return self.math('SINE', a)
    def clamp01(self, a): return self.math('MULTIPLY', a, 1.0, clamp=True)
    def one_minus(self, a): return self.math('SUBTRACT', 1.0, a)

    def lerp(self, a, b, t):
        """a + (b - a) * t (floats)."""
        return self.add(a, self.mul(self.sub(b, a), t))

    def vmath(self, op, a, b=None, c=None, scale=None):
        n = self.node('ShaderNodeVectorMath', operation=op)
        for i, v in enumerate((a, b, c)):
            if v is not None:
                self.inp(n, i, v)
        if scale is not None:
            self.inp(n, 'Scale', scale)
        if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE'):
            return n.outputs['Value']
        return n.outputs['Vector']

    def maprange(self, v, fmin=0.0, fmax=1.0, tmin=0.0, tmax=1.0, interp='LINEAR', clamp=True):
        n = self.node('ShaderNodeMapRange', interpolation_type=interp, clamp=clamp)
        self.inp(n, 'Value', v)
        self.inp(n, 'From Min', fmin)
        self.inp(n, 'From Max', fmax)
        self.inp(n, 'To Min', tmin)
        self.inp(n, 'To Max', tmax)
        return n.outputs['Result']

    def smooth(self, e0, e1, v):
        """0 below e0, 1 above e1, smoothstep between (e0 / e1 may be sockets)."""
        return self.maprange(v, e0, e1, 0.0, 1.0, 'SMOOTHSTEP')

    def sep(self, v):
        n = self.node('ShaderNodeSeparateXYZ')
        self.inp(n, 0, v)
        return n.outputs['X'], n.outputs['Y'], n.outputs['Z']

    def comb(self, x, y, z):
        n = self.node('ShaderNodeCombineXYZ')
        for i, v in enumerate((x, y, z)):
            self.inp(n, i, v)
        return n.outputs[0]

    def val(self, v, label=None):
        n = self.node('ShaderNodeValue', label=label)
        n.outputs[0].default_value = v
        return n.outputs[0]

    def rgb(self, col, label=None):
        n = self.node('ShaderNodeRGB', label=label)
        n.outputs[0].default_value = (*col[:3], 1.0)
        return n.outputs[0]

    # ------------------------------------------------------------------ colour
    def mixc(self, a, b, fac, blend='MIX', clamp=False):
        n = self.node('ShaderNodeMix', data_type='RGBA', blend_type=blend, clamp_result=clamp)
        _set_input(self.sock(n, 'Factor', False, 'VALUE'), fac, self.links)
        _set_input(self.sock(n, 'A', False, 'RGBA'), a, self.links)
        _set_input(self.sock(n, 'B', False, 'RGBA'), b, self.links)
        return self.sock(n, 'Result', True, 'RGBA')

    def mixf(self, a, b, fac):
        n = self.node('ShaderNodeMix', data_type='FLOAT')
        _set_input(self.sock(n, 'Factor', False, 'VALUE'), fac, self.links)
        _set_input(self.sock(n, 'A', False, 'VALUE'), a, self.links)
        _set_input(self.sock(n, 'B', False, 'VALUE'), b, self.links)
        return self.sock(n, 'Result', True, 'VALUE')

    def hsv(self, col, h=0.5, s=1.0, v=1.0, fac=1.0):
        n = self.node('ShaderNodeHueSaturation')
        self.inp(n, 'Hue', h)
        self.inp(n, 'Saturation', s)
        self.inp(n, 'Value', v)
        self.inp(n, 'Fac', fac)
        self.inp(n, 'Color', col)
        return n.outputs[0]

    def ramp(self, fac, stops, interp='LINEAR'):
        """stops: [(pos, (r, g, b)), ...]"""
        n = self.node('ShaderNodeValToRGB')
        cr = n.color_ramp
        cr.interpolation = interp
        while len(cr.elements) > len(stops):
            cr.elements.remove(cr.elements[-1])
        while len(cr.elements) < len(stops):
            cr.elements.new(0.5)
        for el, (pos, col) in zip(cr.elements, stops):
            el.position = pos
            el.color = (*col[:3], 1.0)
        self.inp(n, 'Fac', fac)
        return n.outputs['Color']

    def blackbody(self, temp):
        n = self.node('ShaderNodeBlackbody')
        self.inp(n, 'Temperature', temp)
        return n.outputs['Color']

    # ------------------------------------------------------------------ textures
    def noise(self, vec, scale=5.0, detail=2.0, rough=0.5, distortion=0.0, w=None, lac=2.0):
        n = self.node('ShaderNodeTexNoise', noise_dimensions='4D' if w is not None else '3D')
        self.inp(n, 'Vector', vec)
        if w is not None:
            self.inp(n, 'W', w)
        self.inp(n, 'Scale', scale)
        self.inp(n, 'Detail', detail)
        self.inp(n, 'Roughness', rough)
        if 'Lacunarity' in n.inputs:
            self.inp(n, 'Lacunarity', lac)
        self.inp(n, 'Distortion', distortion)
        return n

    def voronoi(self, vec, scale=5.0, feature='F1', w=None, rand=1.0, detail=0.0):
        n = self.node('ShaderNodeTexVoronoi', voronoi_dimensions='4D' if w is not None else '3D', feature=feature)
        self.inp(n, 'Vector', vec)
        if w is not None:
            self.inp(n, 'W', w)
        self.inp(n, 'Scale', scale)
        if 'Randomness' in n.inputs:
            self.inp(n, 'Randomness', rand)
        if 'Detail' in n.inputs and detail:
            self.inp(n, 'Detail', detail)
        return n

    def white(self, vec, dim='3D'):
        n = self.node('ShaderNodeTexWhiteNoise', noise_dimensions=dim)
        self.inp(n, 'Vector', vec)
        return n

    # ------------------------------------------------------------------ geometry
    def geometry(self):
        return self.node('ShaderNodeNewGeometry')

    def layer_weight(self, blend=0.5):
        n = self.node('ShaderNodeLayerWeight')
        self.inp(n, 'Blend', blend)
        return n

    def ao(self, distance=0.2, samples=8, only_local=False):
        n = self.node('ShaderNodeAmbientOcclusion', samples=samples, only_local=only_local)
        self.inp(n, 'Distance', distance)
        return n.outputs['AO']

    def bump(self, height, strength=0.3, distance=0.02, normal=None):
        n = self.node('ShaderNodeBump')
        self.inp(n, 'Height', height)
        self.inp(n, 'Strength', strength)
        self.inp(n, 'Distance', distance)
        if normal is not None:
            self.inp(n, 'Normal', normal)
        return n.outputs['Normal']

    # ------------------------------------------------------------------ shaders
    def principled(self, **inputs):
        n = self.node('ShaderNodeBsdfPrincipled')
        names = {'base': 'Base Color', 'metal': 'Metallic', 'rough': 'Roughness', 'normal': 'Normal',
                 'coat': 'Coat Weight', 'coat_rough': 'Coat Roughness', 'alpha': 'Alpha',
                 'emit_color': 'Emission Color', 'emit': 'Emission Strength', 'spec': 'Specular IOR Level',
                 'sheen': 'Sheen Weight', 'sheen_tint': 'Sheen Tint', 'film': 'Thin Film Thickness',
                 'transmission': 'Transmission Weight', 'ior': 'IOR'}
        for k, v in inputs.items():
            key = names.get(k, k)
            if key in n.inputs:
                self.inp(n, key, v)
        return n.outputs[0]

    def emission(self, color, strength=1.0):
        n = self.node('ShaderNodeEmission')
        self.inp(n, 'Color', color)
        self.inp(n, 'Strength', strength)
        return n.outputs[0]

    def transparent(self, color=(1, 1, 1)):
        n = self.node('ShaderNodeBsdfTransparent')
        self.inp(n, 'Color', color)
        return n.outputs[0]

    def diffuse(self, color, rough=0.5):
        n = self.node('ShaderNodeBsdfDiffuse')
        self.inp(n, 'Color', color)
        self.inp(n, 'Roughness', rough)
        return n.outputs[0]

    def mixs(self, a, b, fac):
        n = self.node('ShaderNodeMixShader')
        self.inp(n, 0, fac)
        self.links.new(a, n.inputs[1])
        self.links.new(b, n.inputs[2])
        return n.outputs[0]

    def adds(self, a, b):
        n = self.node('ShaderNodeAddShader')
        self.links.new(a, n.inputs[0])
        self.links.new(b, n.inputs[1])
        return n.outputs[0]


# ---------------------------------------------------------------------- groups
SOCKET = {'shader': 'NodeSocketShader', 'vector': 'NodeSocketVector', 'float': 'NodeSocketFloat',
          'factor': 'NodeSocketFloat', 'color': 'NodeSocketColor', 'int': 'NodeSocketInt', 'bool': 'NodeSocketBool'}


def new_group(name, inputs, outputs=(('Shader', 'shader'),), desc=''):
    """inputs: [(name, kind, default, min, max, description), ...]; kind in SOCKET. Returns (group, NB, gin, gout)."""
    g = bpy.data.node_groups.get(name)
    if g is not None:
        bpy.data.node_groups.remove(g)
    g = bpy.data.node_groups.new(name, 'ShaderNodeTree')
    if desc:
        g.description = desc
    for spec in inputs:
        nm, kind = spec[0], spec[1]
        it = g.interface.new_socket(nm, in_out='INPUT', socket_type=SOCKET[kind])
        if kind == 'factor':
            try:
                it.subtype = 'FACTOR'
            except Exception:
                pass
        if len(spec) > 2 and spec[2] is not None and hasattr(it, 'default_value'):
            dv = spec[2]
            if kind == 'color' and len(dv) == 3:
                dv = (*dv, 1.0)
            it.default_value = dv
        if len(spec) > 4 and spec[3] is not None and hasattr(it, 'min_value'):
            it.min_value, it.max_value = spec[3], spec[4]
        if len(spec) > 5 and spec[5]:
            it.description = spec[5]
        if kind == 'vector' and nm in ('Vector', 'Size'):
            it.hide_value = (nm == 'Vector')
    for nm, kind in outputs:
        g.interface.new_socket(nm, in_out='OUTPUT', socket_type=SOCKET[kind])
    nb = NB(g)
    gin = g.nodes.new('NodeGroupInput')
    gin.location = (-2000, 0)
    gout = g.nodes.new('NodeGroupOutput')
    gout.location = (600, 0)
    return g, nb, gin, gout


def time_value(nb, label='Time (s)'):
    """A Value node driven by the frame (seconds at 24 fps), like the Sanctus animated groups."""
    n = nb.node('ShaderNodeValue', label=label)
    n.name = 'KFX_Time'
    fc = nb.t.driver_add(f'nodes["{n.name}"].outputs[0].default_value')
    fc.driver.type = 'SCRIPTED'
    fc.driver.expression = 'frame / 24'
    for m in list(fc.modifiers):
        fc.modifiers.remove(m)
    return n.outputs[0]
