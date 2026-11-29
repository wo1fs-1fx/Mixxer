"""The Presets and Looks as a gallery of moving thumbnails (v31): each one's own render on a song's drop - a strip of
16 frames, one every 3 frames of the song (2 s), played at 8 frames a second (the song's own time) - so a style is
picked by what it looks like. The strips are in assets/thumbs/presets/<KEY>.jpg and assets/thumbs/looks/<KEY>.jpg
(build/make_thumbs.py renders them in a background Blender; they go into the app with the rest of the package).

A strip is cut into 16 preview icons (bpy.utils.previews, at half size: 160 x 90) the first time its tile is drawn;
the last CACHE stay loaded. While a gallery is on screen and Play is on, a timer steps the frames; nothing runs when
none is drawn. Filters: the artist (or the Looks' section), a search over the names and descriptions, pages; List
shows the old buttons.
"""
import os
import time

import bpy
import bpy.utils.previews
from bpy.props import BoolProperty, EnumProperty, IntProperty, StringProperty

HERE = os.path.dirname(os.path.abspath(__file__))
THUMBS = os.path.join(HERE, 'assets', 'thumbs')
NF = 16                 # frames a strip
FPS = 8.0               # (a frame every 3 of the song's 24: its own time)
CACHE = 48              # strips kept loaded
_G = dict(coll=None, frames={}, order=[], want=[], tick=0, last_draw=0.0, timer=False, blank=0, t0=0.0)


def strip_path(kind, key):
    return os.path.join(THUMBS, kind, key + '.jpg')


def has_thumb(kind, key):
    return os.path.exists(strip_path(kind, key))


# ====================================================================================== the frames
def _coll():
    if _G['coll'] is None:
        _G['coll'] = bpy.utils.previews.new()
        pv = _G['coll'].new('mx_gallery_blank')
        pv.image_size = (16, 9)
        pv.image_pixels_float.foreach_set([0.04, 0.04, 0.05, 1.0] * (16 * 9))
        _G['blank'] = pv.icon_id
    return _G['coll']


def _load(kind, key):
    """Cut a strip into NF preview icons at half size (once; the last CACHE strips stay)."""
    pc = _coll()
    ck = kind + ':' + key
    if ck in _G['frames']:
        return
    ids = []
    path = strip_path(kind, key)
    img = None
    if os.path.exists(path):
        try:
            import numpy as np
            img = bpy.data.images.load(path, check_existing=False)
            w, h = img.size
            px = np.empty(w * h * 4, dtype=np.float32)
            img.pixels.foreach_get(px)
            px = px.reshape(h, w, 4)
            fw = w // NF
            for i in range(NF):
                fr = px[:, i * fw:(i + 1) * fw, :]
                hh, ww = (fr.shape[0] // 2) * 2, (fr.shape[1] // 2) * 2
                fr = fr[:hh, :ww].reshape(hh // 2, 2, ww // 2, 2, 4).mean(axis=(1, 3))   # (half size: memory)
                fr[..., 3] = 1.0
                pid = '%s#%d' % (ck, i)
                pv = pc.get(pid) or pc.new(pid)
                pv.image_size = (fr.shape[1], fr.shape[0])
                pv.image_pixels_float.foreach_set(np.ascontiguousarray(fr).ravel())
                ids.append(pv.icon_id)
        except Exception as e:
            print('Mixxer gallery: the thumbnail of %s failed: %s' % (ck, e))
            ids = []
        finally:
            if img is not None:
                bpy.data.images.remove(img)
    _G['frames'][ck] = ids
    _G['order'].append(ck)
    while len(_G['order']) > CACHE:
        old = _G['order'].pop(0)
        for i in range(len(_G['frames'].pop(old, []))):
            pid = '%s#%d' % (old, i)
            if pid in pc:
                del pc[pid]


def _redraw():
    wm = bpy.context.window_manager
    for w in (wm.windows if wm else []):
        for a in w.screen.areas:
            if a.type in ('VIEW_3D', 'PROPERTIES'):
                for r in a.regions:
                    if r.type in ('UI', 'WINDOW'):
                        r.tag_redraw()


def _tick():
    try:
        gal = bpy.context.window_manager.mixxer_gallery
    except (AttributeError, ReferenceError):
        _G['timer'] = False
        return None
    t0 = time.time()
    loaded = False
    while _G['want'] and time.time() - t0 < 0.05:
        kind, key = _G['want'].pop(0)
        _load(kind, key)
        loaded = True
    alive = time.time() - _G['last_draw'] < 1.0
    if gal.play and alive:
        _G['tick'] = int((time.time() - _G['t0']) * FPS)
    if loaded or (gal.play and alive):
        _redraw()
    if _G['want']:
        return 0.02
    if gal.play and alive:
        return 1.0 / FPS
    _G['timer'] = False
    return None


def _ensure_timer():
    if not _G['timer']:
        _G['timer'] = True
        if not _G['t0']:
            _G['t0'] = time.time()
        bpy.app.timers.register(_tick, first_interval=0.03)


def tile(layout, kind, key, scale=5.0, k=0, play=True):
    """One thumbnail, moving (a still while it loads; the first frame when Play is off)."""
    _G['last_draw'] = time.time()
    ck = kind + ':' + key
    fr = _G['frames'].get(ck)
    if fr:
        i = (_G['tick'] + 3 * k) % len(fr) if play else 0
        layout.template_icon(icon_value=fr[i], scale=scale)
        if play:
            _ensure_timer()
        return True
    if ck not in _G['frames'] and (kind, key) not in _G['want'] and has_thumb(kind, key):
        _G['want'].append((kind, key))
        _ensure_timer()
    _coll()
    layout.template_icon(icon_value=_G['blank'], scale=scale)
    return False


# ====================================================================================== the gallery
def _artist_items(self, context):
    """v32: the presets' kinds (Tunnels, HUDs, Terrain ...: round 5, "instead of the artist name")."""
    from . import kinds
    items = [('ALL', 'All Kinds', 'Every preset')]
    for lab, keys in kinds.preset_groups():
        items.append((lab, lab, '%d presets' % len(keys)))
    _ITEMS['artists'] = items
    return _ITEMS['artists']


def _section_items(self, context):
    from . import kinds
    items = [('ALL', 'All Kinds', 'Every Look')]
    for lab, keys in kinds.look_groups():
        items.append((lab, lab, '%d Looks' % len(keys)))
    _ITEMS['sections'] = items
    return _ITEMS['sections']


_ITEMS = {'artists': [], 'sections': []}


def _first_page(self, context):
    self.page_presets = 0
    self.page_looks = 0


class MixxerGallery(bpy.types.PropertyGroup):
    view: EnumProperty(name='View', default='THUMBS', items=[
        ('THUMBS', 'Thumbnails', 'Pick by what it looks like: each one\'s own render, moving', 'IMAGE_DATA', 0),
        ('LIST', 'List', 'Buttons by name, as before', 'ALIGN_JUSTIFY', 1)])
    size: EnumProperty(name='Size', default='SMALL', items=[
        ('SMALL', 'Small', 'Two thumbnails a row', 'IMGDISPLAY', 0),
        ('LARGE', 'Large', 'One big thumbnail a row', 'IMAGE_BACKGROUND', 1)])
    play: BoolProperty(name='Play', default=True, description='Moving thumbnails (each one\'s render of the drop)')
    artist: EnumProperty(name='Kind', items=_artist_items, update=_first_page,
                         description='The presets of one kind (Tunnels, HUDs, Terrain ...)')
    section: EnumProperty(name='Kind', items=_section_items, update=_first_page,
                          description='The Looks of one kind (Tunnels, HUDs, Waveforms ...)')
    search: StringProperty(name='Search', default='', options={'TEXTEDIT_UPDATE'}, update=_first_page,
                           description='Names and descriptions with these words')
    page_presets: IntProperty(name='Page', default=0, min=0)
    page_looks: IntProperty(name='Page', default=0, min=0)


class MIXXER_OT_gallery_page(bpy.types.Operator):
    """Turn the gallery's page"""
    bl_idname = 'mixxer.gallery_page'
    bl_label = 'Gallery Page'
    bl_options = {'INTERNAL'}
    kind: StringProperty(default='presets')
    step: IntProperty(default=1)

    def execute(self, context):
        gal = context.window_manager.mixxer_gallery
        attr = 'page_' + self.kind
        setattr(gal, attr, max(0, getattr(gal, attr) + self.step))
        return {'FINISHED'}


def _match(words, *texts):
    t = ' '.join(texts).lower()
    return all(w in t for w in words)


def preset_keys(gal):
    from . import defaults, kinds
    words = gal.search.lower().split()
    out = []
    for lab, keys in kinds.preset_groups():
        if gal.artist not in ('ALL', '', lab):
            continue
        for k in keys:
            label, artist, _i, desc, _s = defaults.PRESETS[k]
            if not words or _match(words, label, artist, desc, k, lab):
                out.append(k)
    return out


def look_keys(gal):
    from . import kinds
    from .viz import layers
    words = gal.search.lower().split()
    out = []
    for lab, keys in kinds.look_groups():
        if gal.section not in ('ALL', '', lab):
            continue
        for k in keys:
            if k not in out:
                label, desc, _i, _f = layers.LOOKS[k]
                if not words or _match(words, label, lab, desc, k):
                    out.append(k)
    return out


def _header(L, gal, kind):
    row = L.row(align=True)
    row.prop(gal, 'view', expand=True, icon_only=True)
    if gal.view == 'THUMBS':
        row.prop(gal, 'size', expand=True, icon_only=True)
        row.prop(gal, 'play', text='', icon='PAUSE' if gal.play else 'PLAY')
    row.separator()
    row.prop(gal, 'artist' if kind == 'presets' else 'section', text='')
    L.prop(gal, 'search', text='', icon='VIEWZOOM')


def _fit_scale(context, cols, most):
    """The thumbnails' size in UI units: as wide as a column of the panel. (A thumbnail is drawn in a square cell
    as tall as its scale and as wide as its column, the picture fitted inside: the scale sets how wide the picture can
    be; as tall as the column is wide, it fills the column.)"""
    try:
        units = context.region.width / (20.0 * context.preferences.system.ui_scale)
    except Exception:
        return 5.0 if cols > 1 else 10.0
    return max(3.0, min(most, (units - 1.6 - 0.5 * (cols - 1)) / cols))


def _grid(L, context, kind, keys, cur, per_page, apply):
    gal = context.window_manager.mixxer_gallery
    cols = 1 if gal.size == 'LARGE' else 2
    scale = _fit_scale(context, cols, 14.0 if cols == 1 else 12.0)
    attr = 'page_' + kind
    pages = max(1, (len(keys) + per_page - 1) // per_page)
    page = min(getattr(gal, attr), pages - 1)
    shown = keys[page * per_page:(page + 1) * per_page]
    if not keys:
        L.label(text='Nothing matches', icon='INFO')
        return
    g = L.grid_flow(row_major=True, columns=cols, even_columns=True, even_rows=False, align=False)
    for n, k in enumerate(shown):
        box = g.column(align=True)
        tile(box, kind, k, scale=scale, k=n, play=gal.play)
        apply(box, k, k == cur)
    if pages > 1:
        row = L.row(align=True)
        b = row.operator('mixxer.gallery_page', text='', icon='TRIA_LEFT')
        b.kind, b.step = kind, -1
        row.label(text='%d / %d  (%d)' % (page + 1, pages, len(keys)))
        b = row.operator('mixxer.gallery_page', text='', icon='TRIA_RIGHT')
        b.kind, b.step = kind, 1


def draw_presets(L, context, list_draw=None):
    """The Presets: a gallery of their own moving renders (or the old buttons in List)."""
    from . import defaults, kinds
    gal = getattr(context.window_manager, 'mixxer_gallery', None)
    if gal is None or gal.view == 'LIST':
        if gal is not None:
            _header(L, gal, 'presets')
        (list_draw or defaults.draw)(L, context)
        return
    _header(L, gal, 'presets')
    cur = context.scene.get('mx_preset', '')

    def apply(col, k, on):
        label, artist, icon, _d, _s = defaults.PRESETS[k]
        col.operator('mixxer.apply_preset', text=label, icon=icon, depress=on).key = k
        r = col.row()                            # (v32: its kind while every kind shows, else whose it is)
        r.alignment = 'CENTER'
        r.label(text=kinds.LABEL.get(kinds.preset_kind(k), '') if gal.artist in ('ALL', '') else artist)
    _grid(L, context, 'presets', preset_keys(gal), cur, 8 if gal.size == 'SMALL' else 3, apply)


def draw_looks(L, context, list_draw=None):
    """The Looks: a gallery of their own moving renders (or the old buttons in List)."""
    from .viz import layers
    gal = getattr(context.window_manager, 'mixxer_gallery', None)
    if gal is None or gal.view == 'LIST':
        if gal is not None:
            _header(L, gal, 'looks')
        if list_draw is not None:
            list_draw(L, context)
        return
    _header(L, gal, 'looks')
    cur = context.scene.get('mx_look', '')

    def apply(col, k, on):
        label, _d, icon, _f = layers.LOOKS[k]
        col.operator('mixxer.apply_look', text=label, icon=icon, depress=on).look = k
    _grid(L, context, 'looks', look_keys(gal), cur, 8 if gal.size == 'SMALL' else 3, apply)


CLASSES = [MixxerGallery, MIXXER_OT_gallery_page]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.WindowManager.mixxer_gallery = bpy.props.PointerProperty(type=MixxerGallery)


def unregister():
    try:
        del bpy.types.WindowManager.mixxer_gallery
    except Exception:
        pass
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
    if _G['coll'] is not None:
        try:
            bpy.utils.previews.remove(_G['coll'])
        except Exception:
            pass
    _G.update(coll=None, frames={}, order=[], want=[], timer=False, blank=0)
