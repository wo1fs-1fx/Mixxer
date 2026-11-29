"""Logos for the Logo / Spline visualizer (viz/groups_extra.py MX Spline).

  Import SVG Logo     an .svg file's outlines (Blender's SVG importer), merged into one curve in the hidden MX_Logos
                      collection, fitted to the stage and stood up facing the camera
  Use Selected        any curve, text or mesh in the scene, where it is: the visualizer follows it exactly (a curve
                      stays live: edit it and the visualizer follows; a text is turned into a curve copy)
  Text                typed into the layer's Text input (no object needed)
"""
import os
import re

import bpy
from bpy.props import StringProperty
from bpy.types import Operator

from .viz import layers

COLL = 'MX_Logos'


def _coll():
    sc = bpy.context.scene
    c = bpy.data.collections.get(COLL) or bpy.data.collections.new(COLL)
    if c.name not in {x.name for x in sc.collection.children_recursive}:
        sc.collection.children.link(c)
    c.hide_render = True
    return c


def merge_curves(objs, name):
    """One curve datablock with every spline of objs, in world space."""
    cu = bpy.data.curves.new(name, 'CURVE')
    cu.dimensions = '3D'
    for o in objs:
        if o.type != 'CURVE' or o.data is None:
            continue
        mw = o.matrix_world
        for sp in o.data.splines:
            ns = cu.splines.new(sp.type)
            if sp.type == 'BEZIER':
                ns.bezier_points.add(len(sp.bezier_points) - 1)
                for a, b in zip(sp.bezier_points, ns.bezier_points):
                    b.handle_left_type, b.handle_right_type = 'FREE', 'FREE'
                    b.co = mw @ a.co
                    b.handle_left = mw @ a.handle_left
                    b.handle_right = mw @ a.handle_right
            else:
                ns.points.add(len(sp.points) - 1)
                for a, b in zip(sp.points, ns.points):
                    v = mw @ a.co.to_3d()
                    b.co = (v.x, v.y, v.z, a.co[3])
            ns.use_cyclic_u = sp.use_cyclic_u
            ns.resolution_u = max(int(sp.resolution_u), 12)
    return cu


def logo_object(cu, name):
    o = bpy.data.objects.get(name)
    if o is None or o.type != 'CURVE':
        o = bpy.data.objects.new(name, cu)
        _coll().objects.link(o)
    else:
        old = o.data
        o.data = cu
        if old is not None and old.users == 0:
            bpy.data.curves.remove(old)
    cu.name = name
    o.hide_render = True
    o['mixxer'] = 1
    return o


def _slug(s):
    return re.sub(r'[^A-Za-z0-9]+', '_', s).strip('_')[:40] or 'Logo'


def target_layer(context):
    """The selected Visualizers layer if it is a Logo layer, else a new Logo layer (selected)."""
    sc = context.scene
    objs = layers.layer_objects()
    if objs:
        o = objs[min(sc.mixxer.active_layer, len(objs) - 1)]
        if o.get('mx_style') == 'SPLINE':
            return o
    o = layers.add_layer('SPLINE', 'Logo', palette=sc.mixxer.palette)
    sc.mixxer.active_layer = len(layers.layer_objects()) - 1
    return o


def use_object(context, src, in_place):
    lay = target_layer(context)
    m = layers.viz_mod(lay)
    layers.set_input(m, 'Curve', src)
    layers.set_input(m, 'In Place', bool(in_place))
    if in_place:              # exactly where the object is (the layer's own placement still moves it)
        lay.location, lay.rotation_euler, lay.scale = (0, 0, 0), (0, 0, 0), (1, 1, 1)
    else:
        if float(layers.get_input(m, 'Fit Width')) <= 0.0:
            layers.set_input(m, 'Fit Width', 7.0)
        layers.set_input(m, 'Upright', True)
    lay.update_tag()
    return lay


def import_svg(context, path):
    """-> (layer, logo object) or raises."""
    before = set(bpy.data.objects)
    colls = set(bpy.data.collections)
    mats = set(bpy.data.materials)
    if not hasattr(bpy.types, 'IMPORT_CURVE_OT_svg'):     # Blender's SVG importer (a bundled add-on) switched off
        import addon_utils
        addon_utils.enable('io_curve_svg', default_set=False)    # for this session only: preferences untouched
    bpy.ops.import_curve.svg(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    curves = [o for o in new if o.type == 'CURVE']
    name = 'MX_LogoCurve_' + _slug(os.path.splitext(os.path.basename(path))[0])
    try:
        if not curves:
            raise RuntimeError('no outlines in %s' % os.path.basename(path))
        bpy.context.view_layer.update()
        cu = merge_curves(curves, name + '_tmp')
    finally:                                  # the importer's own objects, collections and materials go
        for o in new:
            d = o.data
            bpy.data.objects.remove(o)
            if d is not None and getattr(d, 'users', 1) == 0 and isinstance(d, bpy.types.Curve):
                bpy.data.curves.remove(d)
        for c in set(bpy.data.collections) - colls:
            bpy.data.collections.remove(c)
        for mt in set(bpy.data.materials) - mats:
            if mt.users == 0:
                bpy.data.materials.remove(mt)
    lo = logo_object(cu, name)
    return use_object(context, lo, in_place=False), lo


class MIXXER_OT_logo_svg(Operator):
    """Import an SVG logo: its outline becomes the Logo visualizer (fitted to the stage, standing up)"""
    bl_idname = 'mixxer.logo_svg'
    bl_label = 'Import SVG Logo'
    bl_options = {'REGISTER', 'UNDO'}

    filepath: StringProperty(subtype='FILE_PATH', options={'SKIP_SAVE', 'HIDDEN'})
    filter_glob: StringProperty(default='*.svg', options={'HIDDEN'})

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        if not self.filepath.lower().endswith('.svg') or not os.path.isfile(self.filepath):
            self.report({'WARNING'}, 'Pick an .svg file')
            return {'CANCELLED'}
        try:
            lay, lo = import_svg(context, self.filepath)
        except Exception as e:
            self.report({'WARNING'}, 'Could not import the SVG: %s' % e)
            return {'CANCELLED'}
        self.report({'INFO'}, '%s: %d outlines' % (os.path.basename(self.filepath), len(lo.data.splines)))
        return {'FINISHED'}


class MIXXER_OT_logo_selected(Operator):
    """Use the selected curve, text or mesh as the Logo visualizer's outline, where it is in the scene (a curve stays
    live: edit it and the visualizer follows)"""
    bl_idname = 'mixxer.logo_selected'
    bl_label = 'Use Selected Object'
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        o = context.active_object
        return o is not None and o.type in ('CURVE', 'FONT', 'MESH') and not o.get('mx_style') and \
            not o.name.startswith(('MX_DATA', 'MX_Floor', 'FX_'))

    def execute(self, context):
        o = context.active_object
        src = o
        if o.type == 'FONT':                  # a text: its outline as a curve (in place)
            dg = context.evaluated_depsgraph_get()
            tmp = o.to_curve(dg)
            try:
                cu = tmp.copy()
            finally:
                o.to_curve_clear()
            cu.dimensions = '3D'
            for sp in cu.splines:            # into world space (the logo object sits at the origin)
                mw = o.matrix_world
                for b in sp.bezier_points:
                    b.handle_left_type, b.handle_right_type = 'FREE', 'FREE'
                    b.co, b.handle_left, b.handle_right = mw @ b.co, mw @ b.handle_left, mw @ b.handle_right
                for p in sp.points:
                    v = mw @ p.co.to_3d()
                    p.co = (v.x, v.y, v.z, p.co[3])
            src = logo_object(cu, 'MX_LogoCurve_' + _slug(o.name))
        use_object(context, src, in_place=True)
        self.report({'INFO'}, 'The Logo visualizer follows %s' % o.name)
        return {'FINISHED'}


CLASSES = [MIXXER_OT_logo_svg, MIXXER_OT_logo_selected]


def draw(layout, context, o):
    row = layout.row(align=True)
    row.operator('mixxer.logo_svg', icon='FILE_IMAGE')
    row.operator('mixxer.logo_selected', icon='RESTRICT_SELECT_OFF')


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
