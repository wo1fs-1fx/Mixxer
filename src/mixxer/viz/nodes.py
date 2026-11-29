"""Small node-tree builder used to write Mixxer's geometry-node and shader graphs in Python (Blender 5.2).

    nb = NB(tree)
    a = nb.math('MULTIPLY', x, 2.0)               # returns an output socket
    n = nb.node('GeometryNodeSetPosition', {'Geometry': g, 'Offset': off})
    nb.out(n)                                      # first output socket

Socket keys may be a name (first enabled match), an identifier ('A_Float') or an index. Values may be sockets,
nodes (their first output) or plain values (set as default_value).
"""
import bpy


class NB:
    def __init__(self, tree, col_w=220, row_h=170):
        self.t = tree
        self.N = tree.nodes
        self.L = tree.links
        self.col = 0
        self.row = 0
        self.col_w, self.row_h = col_w, row_h

    # ------------------------------------------------------------------ sockets
    @staticmethod
    def _find(socks, key):
        if isinstance(key, int):
            return socks[key]
        for s in socks:
            if s.identifier == key:
                return s
        for s in socks:
            if s.name == key and s.enabled and not getattr(s, 'hide', False):
                return s
        for s in socks:
            if s.name == key:
                return s
        raise KeyError('no socket %r in %s' % (key, [(s.name, s.identifier) for s in socks]))

    def inp(self, node, key):
        return self._find(node.inputs, key)

    def out(self, node, key=0):
        if isinstance(key, int) and key == 0:
            for s in node.outputs:
                if s.enabled:
                    return s
        return self._find(node.outputs, key)

    def link(self, src, dst):
        if isinstance(src, bpy.types.Node):
            src = self.out(src)
        self.L.new(src, dst)

    def set(self, node, key, v):
        s = self.inp(node, key)
        if isinstance(v, (bpy.types.NodeSocket, bpy.types.Node)):
            self.link(v, s)
        elif v is not None:
            try:
                s.default_value = v
            except (TypeError, ValueError, AttributeError):
                if hasattr(s, 'default_value') and hasattr(v, '__len__') and not isinstance(v, str):
                    s.default_value = tuple(v)
                else:
                    raise
        return s

    # ------------------------------------------------------------------ nodes
    def node(self, idname, inputs=None, props=None, name=None, label=None, col=None):
        n = self.N.new(idname)
        for k, v in (props or {}).items():
            setattr(n, k, v)
        if name:
            n.name = name
        if label:
            n.label = label
        c = self.col if col is None else col
        n.location = (c * self.col_w, -self.row * self.row_h)
        self.row += 1
        if self.row > 9:
            self.row = 0
            self.col += 1
        for k, v in (inputs or {}).items():
            self.set(n, k, v)
        return n

    def next_col(self):
        self.col += 1
        self.row = 0

    # ------------------------------------------------------------------ helpers returning sockets
    def math(self, op, a, b=None, c=None, clamp=False):
        n = self.node('ShaderNodeMath', props={'operation': op, 'use_clamp': clamp})
        for i, v in enumerate((a, b, c)):
            if v is not None:
                self.set(n, i, v)
        return n.outputs[0]

    def add(self, a, b):
        return self.math('ADD', a, b)

    def sub(self, a, b):
        return self.math('SUBTRACT', a, b)

    def mul(self, a, b):
        return self.math('MULTIPLY', a, b)

    def div(self, a, b):
        return self.math('DIVIDE', a, b)

    def madd(self, a, b, c):
        return self.math('MULTIPLY_ADD', a, b, c)

    def vmath(self, op, a, b=None, scale=None):
        n = self.node('ShaderNodeVectorMath', props={'operation': op})
        if a is not None:
            self.set(n, 0, a)
        if b is not None:
            self.set(n, 1, b)
        if scale is not None:
            self.set(n, 'Scale', scale)
        if op in ('LENGTH', 'DISTANCE', 'DOT_PRODUCT'):
            return self.out(n, 'Value')
        return self.out(n, 'Vector')

    def xyz(self, x=0.0, y=0.0, z=0.0):
        return self.out(self.node('ShaderNodeCombineXYZ', {'X': x, 'Y': y, 'Z': z}))

    def sep(self, v):
        n = self.node('ShaderNodeSeparateXYZ', {'Vector': v})
        return n.outputs['X'], n.outputs['Y'], n.outputs['Z']

    def compare(self, op, a, b, data_type='FLOAT'):
        n = self.node('FunctionNodeCompare', props={'data_type': data_type, 'operation': op})
        ins = [s for s in n.inputs if s.enabled]
        for s, v in zip(ins[:2], (a, b)):
            if isinstance(v, (bpy.types.NodeSocket, bpy.types.Node)):
                self.link(v, s)
            else:
                s.default_value = v
        return n.outputs[0]

    def switch(self, input_type, cond, false, true):
        n = self.node('GeometryNodeSwitch', props={'input_type': input_type})
        self.set(n, 'Switch', cond)
        self.set(n, 'False', false)
        self.set(n, 'True', true)
        return n.outputs[0]

    def mixf(self, fac, a, b):
        n = self.node('ShaderNodeMix', props={'data_type': 'FLOAT'})
        self.set(n, 'Factor_Float', fac)
        self.set(n, 'A_Float', a)
        self.set(n, 'B_Float', b)
        return self.out(n, 'Result')

    def mixv(self, fac, a, b):
        n = self.node('ShaderNodeMix', props={'data_type': 'VECTOR'})
        self.set(n, 'Factor_Float', fac)
        self.set(n, 'A_Vector', a)
        self.set(n, 'B_Vector', b)
        return self._find(n.outputs, 'Result_Vector') if any(s.identifier == 'Result_Vector' for s in n.outputs) \
            else [s for s in n.outputs if s.type == 'VECTOR'][0]

    def map_range(self, v, fmin, fmax, tmin, tmax, clamp=True, interp='LINEAR'):
        n = self.node('ShaderNodeMapRange', props={'clamp': clamp, 'interpolation_type': interp})
        self.set(n, 'Value', v)
        self.set(n, 'From Min', fmin)
        self.set(n, 'From Max', fmax)
        self.set(n, 'To Min', tmin)
        self.set(n, 'To Max', tmax)
        return self.out(n, 'Result')

    def clamp(self, v, lo=0.0, hi=1.0):
        return self.out(self.node('ShaderNodeClamp', {'Value': v, 'Min': lo, 'Max': hi}))

    def named(self, name, data_type='FLOAT'):
        n = self.node('GeometryNodeInputNamedAttribute', props={'data_type': data_type}, inputs={'Name': name})
        return n.outputs[0]

    def sample_index(self, geo, value, index, data_type='FLOAT', domain='POINT', clamp=True):
        n = self.node('GeometryNodeSampleIndex', props={'data_type': data_type, 'domain': domain, 'clamp': clamp})
        self.set(n, 'Geometry', geo)
        self.set(n, 'Value', value)
        self.set(n, 'Index', index)
        return n.outputs[0]

    def index(self):
        return self.node('GeometryNodeInputIndex').outputs[0]

    def position(self):
        return self.node('GeometryNodeInputPosition').outputs[0]

    def scene_frame(self):
        return self.node('GeometryNodeInputSceneTime').outputs['Frame']

    def obj_geo(self, obj_socket, as_instance=False):
        n = self.node('GeometryNodeObjectInfo', props={'transform_space': 'ORIGINAL'})
        self.set(n, 'Object', obj_socket)
        self.set(n, 'As Instance', as_instance)
        return n.outputs['Geometry']

    def domain_size(self, geo, component='MESH'):
        n = self.node('GeometryNodeAttributeDomainSize', props={'component': component})
        self.set(n, 'Geometry', geo)
        return n

    def float_to_int(self, v, mode='FLOOR'):
        n = self.node('FunctionNodeFloatToInt', props={'rounding_mode': mode}, inputs={'Float': v})
        return n.outputs[0]

    def store(self, geo, name, value, data_type='FLOAT', domain='POINT'):
        n = self.node('GeometryNodeStoreNamedAttribute', props={'data_type': data_type, 'domain': domain})
        self.set(n, 'Geometry', geo)
        self.set(n, 'Name', name)
        self.set(n, 'Value', value)
        return n.outputs[0]

    def index_switch(self, idx, values, data_type='FLOAT'):
        n = self.node('GeometryNodeIndexSwitch', props={'data_type': data_type})
        while len(n.index_switch_items) < len(values):
            n.index_switch_items.new()
        self.set(n, 'Index', idx)
        ins = [s for s in n.inputs if s.identifier.startswith('Item_')]
        for s, v in zip(ins, values):
            if isinstance(v, (bpy.types.NodeSocket, bpy.types.Node)):
                self.link(v, s)
            else:
                s.default_value = v
        return n.outputs[0]

    def menu_switch(self, menu_socket, items, data_type='STRING'):
        """items: list of (label, value). Returns the output socket; the group's Menu input lists the labels.
        Link each Menu group input to ONE menu switch only: two switches give the input two enum definitions,
        Blender flags them as conflicting and the menu stops working (use an INT switch + index_switch)."""
        n = self.node('GeometryNodeMenuSwitch', props={'data_type': data_type})
        n.enum_items.clear()
        for lab, _ in items:
            n.enum_items.new(lab)
        ins = [s for s in n.inputs if s.identifier.startswith('Item_')]
        for s, (_, v) in zip(ins, items):
            if isinstance(v, (bpy.types.NodeSocket, bpy.types.Node)):
                self.link(v, s)
            else:
                s.default_value = v
        self.set(n, 'Menu', menu_socket)
        return n.outputs[0]


# ---------------------------------------------------------------------- group interface
class Iface:
    """Declare group sockets in order, with panels.  g = Iface(tree); g.panel('Shape'); g.inp('Height', 'FLOAT', 1.0,
    0, 10); ... g.socket('Height') -> group input socket (after g.build_input_node())."""
    TYPES = {'FLOAT': 'NodeSocketFloat', 'INT': 'NodeSocketInt', 'BOOL': 'NodeSocketBool',
             'VECTOR': 'NodeSocketVector', 'COLOR': 'NodeSocketColor', 'OBJECT': 'NodeSocketObject',
             'MATERIAL': 'NodeSocketMaterial', 'GEOMETRY': 'NodeSocketGeometry', 'MENU': 'NodeSocketMenu',
             'STRING': 'NodeSocketString', 'IMAGE': 'NodeSocketImage', 'FONT': 'NodeSocketFont'}

    def __init__(self, tree):
        self.t = tree
        self.cur_panel = None
        self.items = {}
        self.node_in = None
        self.node_out = None

    def panel(self, name, closed=False, description=''):
        self.cur_panel = self.t.interface.new_panel(name, description=description, default_closed=closed)
        return self.cur_panel

    def end_panel(self):
        self.cur_panel = None

    def inp(self, name, kind, default=None, lo=None, hi=None, description='', subtype=None, hide=False,
            key=None):
        if (key or name) in self.items:     # (v29: a key used twice wired one input to the other's nodes)
            raise ValueError('%s: the input key %r is used twice' % (self.t.name, key or name))
        s = self.t.interface.new_socket(name, description=description, in_out='INPUT', socket_type=self.TYPES[kind],
                                        parent=self.cur_panel)
        if subtype and hasattr(s, 'subtype'):
            try:
                s.subtype = subtype
            except Exception:
                pass
        if default is not None and hasattr(s, 'default_value') and kind != 'MENU':
            s.default_value = default
        if lo is not None and hasattr(s, 'min_value'):
            s.min_value = lo
        if hi is not None and hasattr(s, 'max_value'):
            s.max_value = hi
        if hide:
            s.hide_in_modifier = True
        self.items[key or name] = s
        return s

    def outp(self, name, kind):
        s = self.t.interface.new_socket(name, in_out='OUTPUT', socket_type=self.TYPES[kind])
        self.items['out:' + name] = s
        return s

    def nodes(self, nb):
        self.node_in = nb.node('NodeGroupInput', col=-2)
        self.node_out = nb.node('NodeGroupOutput', col=30)
        return self.node_in, self.node_out

    def socket(self, key):
        s = self.items[key]
        return next(o for o in self.node_in.outputs if o.identifier == s.identifier)

    def out_socket(self, name):
        s = self.items['out:' + name]
        return next(o for o in self.node_out.inputs if o.identifier == s.identifier)


def new_tree(name, kind='GeometryNodeTree', replace=True):
    old = bpy.data.node_groups.get(name)
    if old is not None and replace:
        old.name = name + '_old'
    t = bpy.data.node_groups.new(name, kind)
    if old is not None and replace:
        old.user_remap(t)
        bpy.data.node_groups.remove(old)
    return t
