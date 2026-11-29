"""v37: your own files in a Look - a 3D model (Point Cloud Scan's 'Your Object', and any Look with one) and a
picture (Memory Smear's 'Your Picture').

A model dropped on the viewport (or loaded with the button beside the input) is imported, its meshes merged into one
object with their transforms applied, and the colour of every corner baked into the colour attribute 'mx_model_col':
the mesh's own colour attribute when it has one, else its material's picture sampled at the UVs, else the material's
Base Color. The object is kept out of the scene (only the Look shows it), so nothing of it renders on its own. All of
it happens once, when the file is loaded: nothing runs while the song plays or renders."""
import os

import bpy
import numpy as np
from bpy.props import CollectionProperty, StringProperty
from bpy.types import FileHandler, Operator, OperatorFileListElement

MODEL_EXTS = ('.obj', '.fbx', '.glb', '.gltf', '.stl', '.ply', '.usd', '.usda', '.usdc', '.usdz', '.abc')
PICTURE_EXTS = ('.png', '.jpg', '.jpeg', '.tif', '.tiff', '.exr', '.hdr', '.webp', '.bmp', '.tga')
MODEL_INPUT = 'Your Object'
PICTURE_INPUT = 'Your Picture'
COLOUR_ATTR = 'mx_model_col'
FALLBACK = (0.72, 0.74, 0.78, 1.0)


# ------------------------------------------------------------------------------------ which layers take them
def _inputs_named(prefix, socket_type):
    from .viz import layers
    out = []
    for o in layers.layer_objects():
        m = layers.viz_mod(o)
        if m is None:
            continue
        for it in m.node_group.interface.items_tree:
            if it.item_type == 'SOCKET' and it.in_out == 'INPUT' and it.socket_type == socket_type \
                    and it.name.startswith(prefix):
                out.append((o, m, it))
    return out


def model_targets():
    return _inputs_named(MODEL_INPUT, 'NodeSocketObject')


def picture_targets():
    return _inputs_named(PICTURE_INPUT, 'NodeSocketImage')


def _pick_target(targets, context, layer='', ident=''):
    """The named layer and input, else the active layer's, else the first."""
    if layer:
        for o, m, it in targets:
            if o.name == layer and (not ident or it.identifier == ident):
                return o, m, it
    try:
        from .ui import active_layer
        act = active_layer(context)
    except Exception:
        act = None
    for o, m, it in targets:
        if o == act:
            return o, m, it
    return targets[0] if targets else None


def _set(mod, it, value):
    getattr(mod.properties.inputs, it.identifier).value = value
    mod.id_data.update_tag()


# ------------------------------------------------------------------------------------ colours
def _linear(px, img):
    if not img.is_float and img.colorspace_settings.name in ('sRGB', 'sRGB EOTF'):
        rgb = px[..., :3]
        px[..., :3] = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    return px


def _image_pixels(img, cap=1024):
    """The picture as a (h, w, 4) linear array, at most cap pixels a side (a scaled copy: the original untouched)."""
    try:
        w, h = img.size
    except Exception:
        return None
    if not w or not h:
        return None
    cp = img.copy()
    try:
        if max(w, h) > cap:
            k = cap / float(max(w, h))
            cp.scale(max(1, int(w * k)), max(1, int(h * k)))
        w2, h2 = cp.size
        px = np.empty(w2 * h2 * 4, np.float32)
        cp.pixels.foreach_get(px)
        return _linear(px.reshape(h2, w2, 4), img)
    except Exception:
        return None
    finally:
        bpy.data.images.remove(cp)


def _material_colour(mat):
    """(Base Color, its picture or None)."""
    if mat is None:
        return FALLBACK, None
    col = tuple(mat.diffuse_color)
    nt = mat.node_tree if getattr(mat, 'use_nodes', True) else None
    if nt is None:
        return col, None
    bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None) or \
        next((n for n in nt.nodes if 'Base Color' in n.inputs or 'Color' in n.inputs), None)
    if bsdf is None:
        return col, None
    sock = bsdf.inputs.get('Base Color') or bsdf.inputs.get('Color')
    col = tuple(sock.default_value) if hasattr(sock.default_value, '__len__') else col
    seen, front = set(), [sock]
    for _hop in range(5):                              # (the picture a few nodes back: through a mix, a hue node...)
        nxt = []
        for s in front:
            for lk in s.links:
                n = lk.from_node
                if n.name in seen:
                    continue
                seen.add(n.name)
                if n.type == 'TEX_IMAGE' and n.image is not None:
                    return col, n.image
                nxt.extend(i for i in n.inputs if i.is_linked)
        front = nxt
        if not front:
            break
    return col, None


def corner_colours(me):
    """Every corner's colour, (loops, 4) linear."""
    n = len(me.loops)
    out = np.empty((n, 4), np.float32)
    out[:] = FALLBACK
    if not n:
        return out
    ca = me.color_attributes.active_color if len(me.color_attributes) else None
    if ca is None and len(me.color_attributes):
        ca = me.color_attributes[0]
    if ca is not None and ca.domain in ('CORNER', 'POINT'):
        arr = np.empty(len(ca.data) * 4, np.float32)
        ca.data.foreach_get('color', arr)
        arr = arr.reshape(-1, 4)
        if ca.domain == 'CORNER':
            return arr
        vi = np.empty(n, np.int32)
        me.loops.foreach_get('vertex_index', vi)
        return arr[vi]
    npoly = len(me.polygons)
    tot = np.empty(npoly, np.int32)
    me.polygons.foreach_get('loop_total', tot)
    mi = np.empty(npoly, np.int32)
    me.polygons.foreach_get('material_index', mi)
    mi_l = np.repeat(mi, tot)
    uv = None
    if me.uv_layers.active is not None:
        uv = np.empty(n * 2, np.float32)
        me.uv_layers.active.data.foreach_get('uv', uv)
        uv = uv.reshape(-1, 2)
    mats = list(me.materials) or [None]
    for k, mat in enumerate(mats):
        sel = mi_l == k if len(mats) > 1 else np.ones(n, bool)
        if not sel.any():
            continue
        col, img = _material_colour(mat)
        px = _image_pixels(img) if (img is not None and uv is not None) else None
        if px is None:
            out[sel] = col
            continue
        h, w = px.shape[:2]
        u = np.mod(uv[sel, 0], 1.0)
        v = np.mod(uv[sel, 1], 1.0)
        out[sel] = px[np.clip((v * (h - 1)).astype(np.int64), 0, h - 1),
                      np.clip((u * (w - 1)).astype(np.int64), 0, w - 1)]
    out[:, 3] = 1.0
    return out


# ------------------------------------------------------------------------------------ import
def _import(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == '.obj':
        return bpy.ops.wm.obj_import(filepath=path)
    if ext == '.stl':
        return bpy.ops.wm.stl_import(filepath=path)
    if ext == '.ply':
        return bpy.ops.wm.ply_import(filepath=path)
    if ext in ('.usd', '.usda', '.usdc', '.usdz'):
        return bpy.ops.wm.usd_import(filepath=path)
    if ext == '.abc':
        return bpy.ops.wm.alembic_import(filepath=path, as_background_job=False)
    import addon_utils
    if ext == '.fbx':
        if not hasattr(bpy.ops.import_scene, 'fbx'):
            addon_utils.enable('io_scene_fbx', default_set=False)
        return bpy.ops.import_scene.fbx(filepath=path)
    if ext in ('.glb', '.gltf'):
        if not hasattr(bpy.ops.import_scene, 'gltf'):
            addon_utils.enable('io_scene_gltf2', default_set=False)
        return bpy.ops.import_scene.gltf(filepath=path)
    raise ValueError('Not a 3D file Mixxer reads: %s' % ext)


def load_model(path, context=None):
    """Import the file and return one merged mesh object (kept out of the scene), or raise."""
    import bmesh
    context = context or bpy.context
    vl = context.view_layer
    act, sel = vl.objects.active, [o for o in context.selected_objects]
    objs0, colls0 = set(bpy.data.objects), set(bpy.data.collections)
    try:
        _import(path)
    finally:
        new = [o for o in bpy.data.objects if o not in objs0]
    dg = context.evaluated_depsgraph_get()
    bm = bmesh.new()
    made = []
    try:
        for o in new:
            if o.type not in ('MESH', 'CURVE', 'SURFACE', 'META', 'FONT'):
                continue
            me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
            me.transform(o.matrix_world)
            if len(me.polygons):
                cols = corner_colours(me)
                for a in [a for a in me.color_attributes]:
                    me.color_attributes.remove(a)
                at = me.color_attributes.new(COLOUR_ATTR, 'FLOAT_COLOR', 'CORNER')
                at.data.foreach_set('color', cols.ravel())
                bm.from_mesh(me)
            made.append(me)
        if not len(bm.faces):
            raise ValueError('No surfaces in %s' % os.path.basename(path))
        name = 'MX Model · %s' % os.path.splitext(os.path.basename(path))[0]
        out = bpy.data.meshes.new(name)
        bm.to_mesh(out)
    finally:
        bm.free()
        for me in made:
            bpy.data.meshes.remove(me)
        for o in new:
            data = o.data
            bpy.data.objects.remove(o)
            if data is not None and data.users == 0:
                _remove_data(data)
        for c in [c for c in bpy.data.collections if c not in colls0 and not len(c.all_objects)]:
            bpy.data.collections.remove(c)
        try:
            for o in sel:
                o.select_set(True)
            vl.objects.active = act
        except Exception:
            pass
    ob = bpy.data.objects.new(name, out)
    ob['mx_model'] = path
    return ob


def _remove_data(data):
    """An imported object's own data, once nothing uses it."""
    for coll in (bpy.data.meshes, bpy.data.curves, bpy.data.armatures, bpy.data.cameras, bpy.data.lights,
                 bpy.data.metaballs):
        try:
            if data.name in coll and coll[data.name] == data:
                coll.remove(data)
                return
        except Exception:
            pass


# ------------------------------------------------------------------------------------ operators
class MIXXER_OT_load_model(Operator):
    """Use a 3D model of yours in this Look: an OBJ, FBX, glTF, STL, PLY, USD or Alembic file (you can also drop the
    file on the viewport)"""
    bl_idname = 'mixxer.load_model'
    bl_label = 'Load a 3D Model...'
    bl_options = {'REGISTER', 'UNDO'}
    filepath: StringProperty(subtype='FILE_PATH', options={'SKIP_SAVE'})
    directory: StringProperty(subtype='DIR_PATH', options={'SKIP_SAVE', 'HIDDEN'})
    files: CollectionProperty(type=OperatorFileListElement, options={'SKIP_SAVE', 'HIDDEN'})
    filter_glob: StringProperty(default=';'.join('*' + e for e in MODEL_EXTS), options={'HIDDEN'})
    layer: StringProperty(options={'SKIP_SAVE', 'HIDDEN'})
    ident: StringProperty(options={'SKIP_SAVE', 'HIDDEN'})

    def invoke(self, context, event):
        if self.filepath or (self.directory and len(self.files)):
            return self.execute(context)
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        path = self.filepath
        if self.directory and len(self.files):
            path = os.path.join(self.directory, self.files[0].name)
        if not path or not os.path.isfile(bpy.path.abspath(path)):
            self.report({'WARNING'}, 'No 3D file chosen')
            return {'CANCELLED'}
        path = bpy.path.abspath(path)
        tg = _pick_target(model_targets(), context, self.layer, self.ident)
        if tg is None:
            self.report({'WARNING'}, 'No Look here takes a 3D model: add Point Cloud Scan (or another Look with '
                                     '"Your Object") first')
            return {'CANCELLED'}
        try:
            ob = load_model(path, context)
        except Exception as e:
            self.report({'ERROR'}, 'Could not read %s: %s' % (os.path.basename(path), e))
            return {'CANCELLED'}
        _set(tg[1], tg[2], ob)
        self.report({'INFO'}, '%s is now the %s of %s (%d faces)' % (
            os.path.basename(path), tg[2].name, tg[0].name, len(ob.data.polygons)))
        return {'FINISHED'}


class MIXXER_OT_clear_model(Operator):
    """Back to the Look's own shape"""
    bl_idname = 'mixxer.clear_model'
    bl_label = 'Use the Look\'s Own'
    bl_options = {'REGISTER', 'UNDO'}
    layer: StringProperty(options={'SKIP_SAVE', 'HIDDEN'})
    ident: StringProperty(options={'SKIP_SAVE', 'HIDDEN'})

    def execute(self, context):
        for tg in model_targets() + picture_targets():
            if tg[0].name == self.layer and tg[2].identifier == self.ident:
                _set(tg[1], tg[2], None)
                return {'FINISHED'}
        return {'CANCELLED'}


class MIXXER_OT_load_picture(Operator):
    """Use a picture of yours in this Look (PNG, JPG, TIFF, EXR...)"""
    bl_idname = 'mixxer.load_picture'
    bl_label = 'Load a Picture...'
    bl_options = {'REGISTER', 'UNDO'}
    filepath: StringProperty(subtype='FILE_PATH', options={'SKIP_SAVE'})
    filter_glob: StringProperty(default=';'.join('*' + e for e in PICTURE_EXTS), options={'HIDDEN'})
    filter_image: bpy.props.BoolProperty(default=True, options={'HIDDEN'})
    layer: StringProperty(options={'SKIP_SAVE', 'HIDDEN'})
    ident: StringProperty(options={'SKIP_SAVE', 'HIDDEN'})

    def invoke(self, context, event):
        if self.filepath:
            return self.execute(context)
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        path = bpy.path.abspath(self.filepath)
        if not os.path.isfile(path):
            self.report({'WARNING'}, 'No picture chosen')
            return {'CANCELLED'}
        tg = _pick_target(picture_targets(), context, self.layer, self.ident)
        if tg is None:
            self.report({'WARNING'}, 'No Look here takes a picture')
            return {'CANCELLED'}
        try:
            img = bpy.data.images.load(path, check_existing=True)
        except Exception as e:
            self.report({'ERROR'}, 'Could not read %s: %s' % (os.path.basename(path), e))
            return {'CANCELLED'}
        _set(tg[1], tg[2], img)
        self.report({'INFO'}, '%s is now the picture of %s' % (os.path.basename(path), tg[0].name))
        return {'FINISHED'}


class MIXXER_FH_model(FileHandler):
    bl_idname = 'MIXXER_FH_model'
    bl_label = 'Mixxer: use in the Look'
    bl_import_operator = 'mixxer.load_model'
    bl_file_extensions = ';'.join(MODEL_EXTS)

    @classmethod
    def poll_drop(cls, context):
        a = context.area
        return a is not None and a.type in ('VIEW_3D', 'PROPERTIES') and bool(model_targets())


def draw_extra(layout, mod, it):
    """Beside a 'Your Object' / 'Your Picture' input: the button that loads one from a file."""
    o = mod.id_data
    if it.socket_type == 'NodeSocketObject' and it.name.startswith(MODEL_INPUT):
        row = layout.row(align=True)
        op = row.operator('mixxer.load_model', icon='FILE_3D', text='Load a 3D Model...')
        op.layer, op.ident = o.name, it.identifier
        try:
            cur = getattr(mod.properties.inputs, it.identifier).value
        except Exception:
            cur = None
        if cur is not None:
            op = row.operator('mixxer.clear_model', icon='X', text='')
            op.layer, op.ident = o.name, it.identifier
    elif it.socket_type == 'NodeSocketImage' and it.name.startswith(PICTURE_INPUT):
        row = layout.row(align=True)
        op = row.operator('mixxer.load_picture', icon='FILE_IMAGE', text='Load a Picture...')
        op.layer, op.ident = o.name, it.identifier
        try:
            cur = getattr(mod.properties.inputs, it.identifier).value
        except Exception:
            cur = None
        if cur is not None:
            op = row.operator('mixxer.clear_model', icon='X', text='')
            op.layer, op.ident = o.name, it.identifier


CLASSES = [MIXXER_OT_load_model, MIXXER_OT_clear_model, MIXXER_OT_load_picture, MIXXER_FH_model]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except RuntimeError:
            pass
