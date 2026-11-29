"""Section cameras in the interface: the shot library with moving previews, a row per camera (its bars, line, shot,
bars per lap, ×2 / ½, mirror, beat lights, trigger, colour), + a camera at the playhead, Empty Cameras, camera lines
and groups (their menus and operators), Auto Shots, and the same in the 3D view's header, the Properties editor and
the Studio (its camera tracks, Shots view and Inspector).
"""
import time

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, StringProperty

from . import bpmcams as BC
from . import sectioncams as SCM
from .shots import AUTO, PREVIEWS, categories, library, label as shot_label, shot as shot_info
from .shots import beatlights as BL
from .shots import drumcam as DC

LAP_CHOICES = ('AUTO', '0.5', '1', '1.5', '2', '3', '4', '6', '8', '12', '16', '32')

PAGE = 12
CACHE = 64
_P = dict(coll=None, frames={}, order=[], want=set(), tick=0, last_draw=0.0, timer=False, blank=0)


# ====================================================================================== moving previews
def _load_frames(code):
    """Cut a shot's 16-frame preview strip into 16 preview images (once; the last CACHE shots stay loaded)."""
    import os
    pc = _P['coll']
    if pc is None or code in _P['frames']:
        return
    nf = int(library().get('preview', {}).get('frames', 16))
    ids = []
    path = os.path.join(BC.PREVIEWS, BC.strip(code) + '.jpg') if code.startswith(BC.PREFIX) else \
        os.path.join(PREVIEWS, code + '.jpg')
    if os.path.exists(path):
        img = None
        try:
            import numpy as np
            img = bpy.data.images.load(path, check_existing=False)
            w, h = img.size
            px = np.empty(w * h * 4, dtype=np.float32)
            img.pixels.foreach_get(px)
            px = px.reshape(h, w, 4)
            fw = w // nf
            for i in range(nf):
                key = '%s#%d' % (code, i)
                pv = pc.get(key) or pc.new(key)
                pv.image_size = (fw, h)
                pv.image_pixels_float.foreach_set(np.ascontiguousarray(px[:, i * fw:(i + 1) * fw, :]).ravel())
                ids.append(pv.icon_id)
        except Exception as e:
            print('Mixxer shots: preview for', code, 'failed:', e)
        finally:
            if img is not None:
                bpy.data.images.remove(img)
    _P['frames'][code] = ids
    _P['order'].append(code)
    while len(_P['order']) > CACHE:
        old = _P['order'].pop(0)
        for i in range(len(_P['frames'].pop(old, []))):
            key = '%s#%d' % (old, i)
            if key in pc:
                del pc[key]


def _tick():
    try:
        ui = bpy.context.window_manager.mixxer_shot_ui
    except (AttributeError, ReferenceError):
        _P['timer'] = False
        return None
    t0 = time.time()
    loaded = False
    for code in list(_P['want']):
        _P['want'].discard(code)
        _load_frames(code)
        loaded = True
        if time.time() - t0 > 0.05:
            break
    alive = time.time() - _P['last_draw'] < 1.0
    if ui.play and alive:
        _P['tick'] += 1
    if loaded or (ui.play and alive):
        SCM._redraw()
    if _P['want']:
        return 0.02
    if ui.play and alive:
        return 1.0 / 6.0
    _P['timer'] = False
    return None


def _ensure_timer():
    if not _P['timer']:
        _P['timer'] = True
        bpy.app.timers.register(_tick, first_interval=0.03)


def tile(layout, code, k=0, scale=4.0, play=True):
    """A shot's moving preview (a still while it loads)."""
    fr = _P['frames'].get(code)
    if fr:
        i = (_P['tick'] + 5 * k) % len(fr) if play else len(fr) // 3
        layout.template_icon(icon_value=fr[i], scale=scale)
    else:
        if code not in _P['frames']:
            _P['want'].add(code)
            _ensure_timer()
        layout.template_icon(icon_value=_P['blank'], scale=scale)


# ====================================================================================== the library
def _reset_page(self, context):
    self.page = 0
    try:
        from . import shotlib
        shotlib.VIEWS.clear()                  # (the Shots view back to its top)
        from . import audioview
        audioview.tag_scopes()
    except Exception:
        pass


CAT_ITEMS = [('SUGGESTED', 'Suggested', 'Shots that suit this kind of section (your favourites of its pace first)'),
             ('FAV', 'Favourites', 'Your starred shots (Auto Shots uses them by pace: calm 60, medium 120, fast 240 '
                                   'BPM)'),
             ('LOOPS', 'Loops', 'Shots that loop seamlessly: they go round and round on the bars'),
             ('ALL', 'All', 'Every shot')]


def _cat_items(self, context):
    return _CAT_CACHE


_CAT_CACHE = list(CAT_ITEMS) + [(c[0], c[1], c[2]) for c in categories()]


SECTION_ITEMS = [('LIGHTS', 'Lights', 'Beat Lights: presets and templates to drag onto the Lights track'),
                 ('BPMCAMS', 'BPM Cameras', 'Cameras built from the song\'s beats: every change in motion on a '
                                            'beat, at any tempo'),
                 ('CAMERAS', 'Cameras', 'The Machine Shots: drag one onto the camera lines'),
                 ('PRESETS', 'Presets', 'v31: every Preset as its own moving render: click one to build it'),
                 ('LOOKS', 'Looks', 'v31: every Look as its own moving render: click one to put it on')]


def _light_cat_items(self, context):
    return _LCAT_CACHE


def _lcat():
    from .lights import catalog
    return [(k, lab, d) for k, lab, d in catalog.GROUPS]


_LCAT_CACHE = _lcat()


def _bpm_cat_items(self, context):
    return _BCAT_CACHE


_BCAT_CACHE = [(k, lab, d) for k, lab, d in BC.GROUPS]


class MixxerShotUI(bpy.types.PropertyGroup):
    section: EnumProperty(name='Library', items=SECTION_ITEMS, default='CAMERAS', update=_reset_page,
                          description='What the library shows: Lights, BPM Cameras or Cameras')
    bpm_cat: EnumProperty(name='BPM Cameras', items=_bpm_cat_items, update=_reset_page,
                          description='Which BPM Cameras the library shows')
    lib_kind: EnumProperty(name='Shots', default='SHOTS', update=_reset_page, items=[
        ('SHOTS', 'Machine Shots', 'The Machine Shots: a move laid on the song\'s bars'),
        ('BPM', 'BPM Cameras', 'Cameras built from the song\'s beats: every change in motion on a beat')],
        description='Machine Shots or BPM Cameras')
    light_cat: EnumProperty(name='Lights', items=_light_cat_items, update=_reset_page,
                            description='Which lights the library shows')
    category: EnumProperty(name='Category', items=_cat_items, update=_reset_page)
    search: StringProperty(name='Search', description='Find a shot by its code, name or what it does',
                           options={'TEXTEDIT_UPDATE'}, update=_reset_page)
    page: IntProperty(default=0, min=0)
    play: BoolProperty(name='Play', default=True, description='Play the previews')
    target: IntProperty(default=-1, description='The camera (its uid) the library puts its shots on')
    style_artist: StringProperty(default='ALL', description='v31: the Presets of one kind (v32: Tunnels, HUDs ...; '
                                 'ALL: every one)')
    look_section: StringProperty(default='ALL', description='v31: the Looks of one kind (v32; ALL: every one)')


def _is_loop(s):
    d = s.get('desc', '').lower()
    return 'loop' in d or 'seamless' in d


def visible_shots(ui, label='', pace=None):
    """The shots the library shows: the search's, else the category's (Suggested: your favourites of the pace
    there first (pace: 0 calm, 1 medium, 2 fast), then the section's shots, then some music shots)."""
    from .shots import favourites, shot_class
    lib = library()['shots']
    q = ui.search.strip().lower()
    if q:
        words = q.split()
        return [s for s in lib if all(w in (s['code'] + ' ' + s['title'] + ' ' + s.get('desc', '')).lower()
                                      for w in words)]
    if ui.category == 'FAV':
        return [shot_info(c) for c in favourites() if shot_info(c)]
    if ui.category == 'SUGGESTED':
        favs = [c for c in favourites() if shot_info(c)]
        if pace is not None:
            favs = [c for c in favs if shot_class(c) == pace] + [c for c in favs if shot_class(c) != pace]
        pool = AUTO.get((label or 'Main').title(), AUTO['Main'])
        codes = list(dict.fromkeys(favs + [c for c in pool if shot_info(c)] +
                                   [s['code'] for s in lib if s['cat'] == 'MUSIC'][:6]))
        return [shot_info(c) for c in codes]
    if ui.category == 'LOOPS':
        return [s for s in lib if _is_loop(s)]
    if ui.category == 'ALL':
        return lib
    return [s for s in lib if s['cat'] == ui.category]


def draw_library(layout, context, uid=None, columns=None, play=True):
    """Categories, search and tiles; clicking a shot's name puts it on the target camera."""
    _P['last_draw'] = time.time()
    ui = context.window_manager.mixxer_shot_ui
    sc = context.scene
    if uid is None:
        uid = ui.target if SCM.by_uid(sc, ui.target)[1] is not None else int(sc.get('mx_sel_shot', -1))
    i, it = SCM.by_uid(sc, uid)
    lab = SCM.section_at(sc, it.b0).get('label', 'Main') if it is not None else 'Main'
    head = layout.row(align=True)
    if it is not None:
        head.label(text='For the camera on %s  ·  %s' % (SCM.block_label(sc, it), lab.upper() if lab == 'Drop'
                                                         else lab), icon='SEQ_STRIP_META')
        if it.shot:
            head.label(text=shot_label(it.shot), icon='VIEW_CAMERA')
    else:
        head.label(text='A new camera at the playhead', icon='SEQ_STRIP_META')
    layout.row(align=True).prop(ui, 'lib_kind', expand=True)
    if ui.lib_kind == 'BPM':
        _draw_bpm_library(layout, context, it, uid, columns=columns, play=play)
        return
    g = layout.grid_flow(row_major=True, columns=4, even_columns=True, even_rows=True, align=True)
    for ident, _lab, _tip in _CAT_CACHE:
        g.prop_enum(ui, 'category', ident)
    row = layout.row(align=True)
    row.prop(ui, 'search', text='', icon='VIEWZOOM')
    row.prop(ui, 'play', text='', icon='PAUSE' if ui.play else 'PLAY')
    shots = visible_shots(ui, lab)
    if not shots:
        layout.label(text='No shots found')
        return
    pages = max(1, (len(shots) + PAGE - 1) // PAGE)
    page = min(ui.page, pages - 1)
    row = layout.row(align=True)
    row.operator('mixxer.shot_page', text='', icon='TRIA_LEFT').step = -1
    row.label(text='%d shots   page %d / %d' % (len(shots), page + 1, pages))
    row.operator('mixxer.shot_page', text='', icon='TRIA_RIGHT').step = 1
    try:
        prefs = context.preferences
        unit = 20.0 * prefs.view.ui_scale * prefs.system.pixel_size
        width = max(context.region.width, unit * 6)
    except Exception:
        unit, width = 20.0, 400.0
    cols = columns or max(1, min(4, int(width / (unit * 7.0))))
    scale = max(3.0, (width / cols - unit * 0.8) / unit)
    grid = layout.grid_flow(row_major=True, columns=cols, even_columns=True, even_rows=False, align=False)
    from .shots import favourites
    favs = set(favourites())
    for k, s in enumerate(shots[page * PAGE:(page + 1) * PAGE]):
        col = grid.column(align=True)
        tile(col, s['code'], k, scale, play and ui.play)
        r = col.row(align=True)
        op = r.operator('mixxer.shot_set', text='%s  %s' % (s['code'], s['title']),
                        depress=bool(it is not None and it.shot == s['code']))
        op.uid, op.code = uid, s['code']
        r.operator('mixxer.shot_fav', text='', icon='SOLO_ON' if s['code'] in favs else 'SOLO_OFF',
                   depress=s['code'] in favs).code = s['code']
    if it is not None:
        row = layout.row(align=True)
        op = row.operator('mixxer.cam_empty', text='Empty Camera (no keys)', icon='OUTLINER_OB_CAMERA',
                          depress=it.empty)
        op.action, op.uid = 'MAKE', uid
        row.operator('mixxer.shot_set', text='No Shot: Mixxer\'s Own Camera', icon='X').uid = uid


def _grid_cols(context, columns=None):
    try:
        prefs = context.preferences
        unit = 20.0 * prefs.view.ui_scale * prefs.system.pixel_size
        width = max(context.region.width, unit * 6)
    except Exception:
        unit, width = 20.0, 400.0
    cols = columns or max(1, min(4, int(width / (unit * 7.0))))
    return cols, max(3.0, (width / cols - unit * 0.8) / unit)


BPM_ICON = 'SOUND'          # (a BPM Camera wherever cameras are listed)


def _draw_bpm_library(layout, context, it, uid, columns=None, play=True):
    """The BPM Cameras for one camera (the Shot Library window): groups, search, tiles; clicking a name makes the
    camera that BPM Camera (or a new one at the playhead)."""
    from . import shotlib
    ui = context.window_manager.mixxer_shot_ui
    sc = context.scene
    g = layout.grid_flow(row_major=True, columns=4, even_columns=True, even_rows=True, align=True)
    for ident, _lab, _tip in BC.GROUPS:
        g.prop_enum(ui, 'bpm_cat', ident)
    row = layout.row(align=True)
    row.prop(ui, 'search', text='', icon='VIEWZOOM')
    row.prop(ui, 'play', text='', icon='PAUSE' if ui.play else 'PLAY')
    items = shotlib.bpm_items(ui)
    if not items:
        layout.label(text='No BPM Cameras found')
        return
    pages = max(1, (len(items) + PAGE - 1) // PAGE)
    page = min(ui.page, pages - 1)
    row = layout.row(align=True)
    row.operator('mixxer.shot_page', text='', icon='TRIA_LEFT').step = -1
    row.label(text='%d BPM Cameras   page %d / %d' % (len(items), page + 1, pages))
    row.operator('mixxer.shot_page', text='', icon='TRIA_RIGHT').step = 1
    cols, scale = _grid_cols(context, columns)
    grid = layout.grid_flow(row_major=True, columns=cols, even_columns=True, even_rows=False, align=False)
    favs = set(shotlib.bpm_favourites())
    for k, s in enumerate(items[page * PAGE:(page + 1) * PAGE]):
        code = s['code']
        col = grid.column(align=True)
        tile(col, BC.PREFIX + code, k, scale, play and ui.play)
        r = col.row(align=True)
        sub = r.row(align=True)
        sub.enabled = SCM.bpm_usable(sc, code)
        op = sub.operator('mixxer.bpm_set', text=BC.label(code),
                          depress=bool(it is not None and SCM.is_bpm(it) and it.bpmcam == code))
        op.uid, op.code = uid, code
        r.operator('mixxer.bpm_fav', text='', icon='SOLO_ON' if code in favs else 'SOLO_OFF',
                   depress=code in favs).code = code
    if not SCM.cycles(sc) and any(BC.is_fisheye(s['code']) for s in items):
        layout.label(text='Fisheye: renders in Cycles only (this song renders in %s)' % sc.render.engine.title()
                     .replace('Blender_', '').replace('_', ' '), icon='INFO')


def bpm_box(col, context, it):
    """A BPM Camera in the Inspector: what it does, Energy, Mirror, what it does here, one loop's length."""
    sc = context.scene
    code = it.bpmcam
    r = col.row(align=True)
    r.operator('mixxer.shot_browse', text=BC.label(code), icon=BPM_ICON).uid = it.uid
    r.operator('mixxer.cam_swap', text='', icon='FILE_REFRESH').uid = it.uid
    for ln in _wrap_text(BC.what(code), 52)[:3]:
        col.label(text=ln)
    col.prop(it, 'energy', slider=True)
    col.prop(it, 'mirror', toggle=True, icon='MOD_MIRROR')
    col.label(text=SCM.describe(sc, it.uid), icon='TIME')
    bpm = SCM.bpm_tempo(sc, it)
    if BC.is_eduard(code):
        col.label(text='Eduard_ov\'s move (the /eduard skill): his energy for this section x Energy', icon='INFO')
    else:
        col.label(text='One loop: %s here (whole loops play round seamlessly)' % SCM.fmt_bars(
            BC.natural_loop(code, bpm)), icon='FILE_REFRESH')
    if BC.is_fisheye(code):
        col.label(text='Fisheye: renders in Cycles only' + ('' if SCM.cycles(sc) else ' (this song: a plain wide '
                                                                                         'lens in EEVEE)'),
                  icon='INFO' if SCM.cycles(sc) else 'ERROR')
    if BC.dropped(code, bpm):
        col.label(text='Turned down at %d bpm in review (it still works)' % round(bpm), icon='INFO')
    col.operator('mixxer.bpm_shot', text='Make It a Machine Shot', icon='CAMERA_DATA').uid = it.uid
    op = col.operator('mixxer.cam_empty', text='Make It an Empty Camera (no keys)', icon='OUTLINER_OB_CAMERA')
    op.action, op.uid = 'MAKE', it.uid


def _wrap_text(text, width=52):
    words, out, cur = str(text or '').split(), [], ''
    for w in words:
        if cur and len(cur) + 1 + len(w) > width:
            out.append(cur)
            cur = w
        else:
            cur = (cur + ' ' + w).strip()
    if cur:
        out.append(cur)
    return out


# ====================================================================================== camera rows
def _sec_title(s, i):
    lab = s['label'].upper() if s['label'] == 'Drop' else s['label']
    return '%d %s' % (i + 1, lab)


def cam_title(sc, it, line=False):
    """'Bars 17-24 · DROP' for a camera (line: '... · Camera 3', its line's name too)."""
    lab = SCM.section_at(sc, it.b0).get('label', '')
    t = '%s  ·  %s' % (SCM.block_label(sc, it), lab.upper() if lab == 'Drop' else lab)
    if line:
        ln = SCM.line_by_uid(sc, it.line)[1]
        if ln is not None:
            t += '  ·  %s' % ln.name
    return t


def draw_settings(layout, context):
    sc = context.scene
    st = sc.mixxer_shots
    col = layout.column(align=True)
    row = col.row(align=True)
    row.prop(st, 'subject', expand=True)
    if st.subject == 'OBJECT':
        col.prop(st, 'subject_obj', text='')
    row = col.row(align=True)
    row.prop(st, 'front', text='Front')
    row.operator('mixxer.shots_fit', text='', icon='SHADING_BBOX')
    if min(st.box_size) > 0:
        col.label(text='Box %.1f x %.1f x %.1f m' % tuple(st.box_size), icon='MESH_CUBE')
    row = layout.row(align=True)
    row.prop(st, 'fit_look', toggle=True, icon='VIEW_PERSPECTIVE')
    tunnel = st.subject == 'VIZ' and SCM.fly_home(sc) is not None
    inside = st.fit_look and tunnel and st.fly_inside
    if st.fit_look and tunnel:                      # (v32: a fly-through Look - the cameras stay inside)
        row.prop(st, 'fly_inside', toggle=True, icon='FORWARD')
        if inside:
            layout.label(text='Inside the tunnel: orbits roll, heights look down, cuts change the lens', icon='INFO')
    if st.fit_look and min(st.box_size) > 0 and not inside:
        lo, hi = SCM.look_band(sc, st.box_size) if st.subject == 'VIZ' else (-90.0, 90.0)
        bits = []
        if lo > -89.0 or hi < 89.9:
            bits.append('seen from %d° to %d° up' % (round(max(lo, -90.0)), round(min(hi, 90.0))))
        sector = SCM.look_sector(sc) if st.subject == 'VIZ' else 0.0
        if sector > 0.0:
            bits.append('within %d° of its front' % round(sector))
        if st.box_head > 0.0:
            bits.append('under the set at %.1f m' % (st.box_head - SCM.FLOOR_Z))
        if bits:
            layout.label(text=', '.join(bits).capitalize(), icon='INFO')
    row = layout.row(align=True)
    row.prop(st, 'distance', slider=True)
    row.prop(st, 'motion_blur', toggle=True, icon='ONIONSKIN_ON')
    row = layout.row(align=True)
    row.prop(st, 'lights_power', text='Light Power', slider=True)
    sub = row.row(align=True)
    sub.scale_x = 0.9
    sub.prop(st, 'lights_follow', text='', icon='LINKED' if st.lights_follow != 'NONE' else 'UNLINKED')
    if st.lights_follow != 'NONE':
        r = layout.row(align=True)
        r.prop(st, 'lights_follow_amount', slider=True,
               text='Follows %s' % dict((k, v) for k, v, _d in SCM.FOLLOW_ITEMS).get(st.lights_follow, ''))
        if SCM._follow_channel(sc) == 'NONE':
            layout.label(text='This song has no %s channel' % st.lights_follow, icon='INFO')
    if any(it.lights == 'DRUMS' for it in st.blocks):
        layout.prop(st, 'hats', toggle=True, text='Kick & Snare: Hi-hat Ticks', icon='KEYTYPE_JITTER_VEC')
    draw_drum_settings(layout, context)
    msg = SCM.STATUS.get('text')
    from .shots import sampler
    if sampler.running():
        d, n, cur, err = sampler.progress()
        layout.label(text='Recording shots for this subject: %d of %d %s' % (d, n, cur), icon='TIME')
    elif msg:
        layout.label(text=msg, icon='TIME')
    errs = sampler.last_errors() if sampler.JOB else {}
    for code, e in list(errs.items())[:3]:
        layout.label(text='%s could not be recorded: %s' % (code, e[:60]), icon='ERROR')


def draw_drum_settings(layout, context, force=False):
    """Drum Cam's song-wide settings: Change Every (keyframable: the dot keys it at the playhead) and Whole Move."""
    sc = context.scene
    st = sc.mixxer_shots
    if not force and not any(it.drum for it in st.blocks):
        return
    col = layout.column(align=True)
    col.use_property_split = True
    col.use_property_decorate = True
    col.prop(st, 'drum_every')
    keys = SCM.every_keys(sc)
    if keys:
        col.label(text='Keyed %d time%s: changes along the song' % (len(keys), '' if len(keys) == 1 else 's'),
                  icon='KEYINGSET')
    col.prop(st, 'drum_fit')


def lap_text(sc, it):
    N = SCM.lap_now(sc, it)
    n = SCM.fmt_bars(N) if N is not None else SCM.fmt_bars(it.lap)
    return 'Auto · %s' % n if it.lap_auto else n


def draw_rows(layout, context, compact=False):
    sc = context.scene
    st = sc.mixxer_shots
    if not sc.get('mixxer_song'):
        return
    if not SCM.in_sync(sc):
        _sync_later()
    row = layout.row(align=True)
    row.operator('mixxer.cam_add', text='Camera at the Playhead', icon='ADD')
    row.operator('mixxer.cam_add', text='Empty Camera', icon='OUTLINER_OB_CAMERA').empty = True
    draw_new_bars(layout, st)
    if not len(st.blocks):
        layout.label(text='No cameras yet: Mixxer\'s orbit camera all through (Auto Shots: your favourites by pace)',
                     icon='INFO')
        return
    for i, it in enumerate(st.blocks):
        box = layout.box() if not compact else layout
        row = box.row(align=True)
        lab = SCM.section_at(sc, it.b0).get('label', '')
        row.label(text=cam_title(sc, it, line=True), icon='KEYTYPE_EXTREME_VEC' if lab == 'Drop' else 'DOT')
        op = row.operator('mixxer.cam_remove', text='', icon='X', emboss=False)
        op.uid = it.uid
        row = box.row(align=True)
        if it.empty:
            op = row.operator('mixxer.cam_empty', text=it.cam.name if it.cam is not None else 'Empty Camera',
                              icon='OUTLINER_OB_CAMERA')
            op.action, op.uid = 'SELECT', it.uid
            op = row.operator('mixxer.shot_browse', text='', icon='VIEW_CAMERA')
            op.uid = it.uid
        elif it.drum:
            op = row.operator('mixxer.shot_browse', text='Drum Cam', icon='SEQ_HISTOGRAM', depress=True)
            op.uid = it.uid
            row.prop(it, 'drum_preset', text='')
            op = row.operator('mixxer.drum_set', text='', icon='LOOP_BACK')
            op.uid, op.preset = it.uid, ''
        elif SCM.is_bpm(it):
            op = row.operator('mixxer.shot_browse', text=BC.label(it.bpmcam), icon=BPM_ICON, depress=True)
            op.uid = it.uid
            op = row.operator('mixxer.cam_swap', text='', icon='FILE_REFRESH')
            op.uid = it.uid
            sub = row.row(align=True)
            sub.scale_x = 1.3
            sub.prop(it, 'energy', text='Energy', slider=True)
            row.prop(it, 'mirror', text='', icon='MOD_MIRROR', toggle=True)
        else:
            op = row.operator('mixxer.shot_browse', text=shot_label(it.shot) if it.shot else 'Orbit camera',
                              icon='VIEW_CAMERA' if it.shot else 'CAMERA_DATA', depress=bool(it.shot))
            op.uid = it.uid
            op = row.operator('mixxer.cam_swap', text='', icon='FILE_REFRESH')
            op.uid = it.uid
            if it.shot:
                sub = row.row(align=True)
                sub.context_pointer_set('mx_shot_row', it)
                sub.menu('MIXXER_MT_shot_bars', text=lap_text(sc, it))
                for lab2, f in (('½', 0.5), ('×2', 2.0)):
                    op = row.operator('mixxer.cam_speed', text=lab2)
                    op.uid, op.f = it.uid, f
                row.prop(it, 'mirror', text='', icon='MOD_MIRROR', toggle=True)
        row = box.row(align=True)
        row.prop(it, 'lights', text='')
        sub = row.row(align=True)
        sub.active = it.lights != 'OFF'
        sub.prop(it, 'trigger', text='')
        c = sub.row(align=True)
        c.scale_x = 0.35
        c.prop(it, 'color', text='')
        if not compact and (it.shot or it.drum or SCM.is_bpm(it)):
            d = SCM.describe(sc, it.uid)
            if d:
                box.label(text=d, icon='TIME')


def draw_new_bars(layout, st):
    """New Cameras: how long a new camera is (a shot dragged in, +, a double-click)."""
    split = layout.split(factor=0.3, align=True)
    split.label(text='New Camera')
    split.row(align=True).prop(st, 'new_bars', expand=True)


def draw_auto_options(layout, context):
    """Auto Shots' options: Machine Shots, BPM Cameras or both; your favourites first (or only them), and how often a
    new camera comes."""
    st = context.scene.mixxer_shots
    row = layout.row(align=True)
    row.prop(st, 'auto_kind', expand=True)
    row = layout.row(align=True)
    row.enabled = st.auto_kind != 'EDUARD'          # (his timing sets the shots: no favourites, no every N bars)
    row.prop(st, 'auto_prefer_favs', text='Favourites', icon='SOLO_ON' if st.auto_prefer_favs else 'SOLO_OFF',
             toggle=True)
    row.prop(st, 'auto_only_favs', text='Only', toggle=True)
    sub = row.row(align=True)
    sub.scale_x = 0.9
    sub.prop(st, 'auto_every', text='')
    if st.auto_kind == 'EDUARD':
        layout.label(text='Eduard: a shot every 6-8 beats, 4-2-1-1 into drops, a punch on the drop', icon='INFO')


def draw_panel(layout, context):
    """The whole thing (Properties editor; the 3D view header's popover)."""
    sc = context.scene
    if not sc.get('mixxer_song'):
        layout.label(text='Import a song first', icon='INFO')
        return
    row = layout.row(align=True)
    row.scale_y = 1.3
    row.operator('mixxer.shots_auto', text='Auto Shots', icon='SHADERFX')
    row.menu('MIXXER_MT_drum_all', text='Drum Cam', icon='SEQ_HISTOGRAM')
    sub = row.row(align=True)
    sub.scale_x = 1.1
    sub.operator('mixxer.shots_clear', text='', icon='X')
    draw_auto_options(layout, context)
    draw_settings(layout, context)
    draw_rows(layout, context)


_SYNC = {'pending': False}


def _sync_later():
    if _SYNC['pending']:
        return
    _SYNC['pending'] = True

    def go():
        _SYNC['pending'] = False
        for sc in bpy.data.scenes:
            if hasattr(sc, 'mixxer_shots') and sc.get('mixxer_song'):
                try:
                    if SCM.sync(sc):
                        if SCM.used(sc):
                            SCM.apply(sc)
                except Exception as e:
                    print('Mixxer section cameras sync:', e)
        SCM._redraw()
        return None
    bpy.app.timers.register(go, first_interval=0.05)


def draw_inspector(layout, context, uid=None):
    """The Studio's Inspector for a camera (the Camera track's selected block)."""
    sc = context.scene
    if not sc.get('mixxer_song'):
        layout.label(text='Import a song first', icon='INFO')
        return
    i, it = SCM.by_uid(sc, uid) if uid is not None else SCM.selected(sc)
    if it is None:
        box = layout.box()
        lsel = SCM.line_selection(sc)
        ln = SCM.line_by_uid(sc, lsel[-1])[1] if lsel else None
        if ln is not None:
            draw_line_box(box, context, ln)
        else:
            box.label(text='Click a camera on a camera line', icon='SEQ_STRIP_META')
            box.label(text='or drag a shot in from the Shots view', icon='ADD')
        row = box.row(align=True)
        row.operator('mixxer.cam_add', text='Camera at the Playhead', icon='ADD')
        row.operator('mixxer.cam_add', text='Empty Camera', icon='OUTLINER_OB_CAMERA').empty = True
        draw_new_bars(box, sc.mixxer_shots)
        layout.separator()
        draw_settings(layout, context)
        return
    sel = SCM.selection(sc)
    if len(sel) > 1:
        row = layout.row(align=True)
        row.label(text='%d cameras selected (this one shown)' % len(sel), icon='RESTRICT_SELECT_OFF')
        row.operator('mixxer.cam_remove', text='Remove All', icon='X').selected = True
    box = layout.box()
    t0, t1 = SCM.bar_time(sc, it.b0), SCM.bar_time(sc, it.b1)
    row = box.row(align=True)
    row.label(text='%s  ·  %s - %s' % (cam_title(sc, it), _fmt(t0), _fmt(t1)), icon='SEQ_STRIP_META')
    op = row.operator('mixxer.cam_remove', text='', icon='X')
    op.uid = it.uid
    ln = SCM.line_by_uid(sc, it.line)[1]
    if ln is not None:
        row = box.row(align=True)
        row.prop(ln, 'name', text='Line', icon='SEQUENCE')
        row.prop(ln, 'mute', text='', icon='HIDE_ON' if ln.mute else 'HIDE_OFF', toggle=True)
        on = SCM.visible(sc, it.uid)
        if not on:
            box.label(text='Not on anywhere: cameras that start later cover it' if not SCM.line_muted(sc, ln) else
                      'Its line is muted', icon='INFO')
        elif abs(sum(e - a for a, e in on) - (it.b1 - it.b0)) > 1e-3:
            box.label(text='On for %s of its %s (a camera that started later covers the rest)' % (
                SCM.fmt_bars(sum(e - a for a, e in on)), SCM.fmt_bars(it.b1 - it.b0)), icon='INFO')
    row = box.row(align=True)
    for lab, move, n in (('', -1.0, 0.0), ('', 1.0, 0.0)):
        op = row.operator('mixxer.cam_nudge', text='Earlier' if move < 0 else 'Later',
                          icon='TRIA_LEFT' if move < 0 else 'TRIA_RIGHT')
        op.uid, op.move, op.length = it.uid, move, n
    for lab, n in (('Shorter', -1.0), ('Longer', 1.0)):
        op = row.operator('mixxer.cam_nudge', text=lab, icon='REMOVE' if n < 0 else 'ADD')
        op.uid, op.move, op.length = it.uid, 0.0, n
    row.menu('MIXXER_MT_cam_length', text=_len_text(it.b1 - it.b0))
    row = box.row()
    bpm = SCM.is_bpm(it)
    if bpm:
        tile(row, BC.PREFIX + it.bpmcam, 0, 6.0, True)
        _P['last_draw'] = time.time()
    elif it.shot and not it.drum and not it.empty:
        tile(row, it.shot, 0, 6.0, True)
        _P['last_draw'] = time.time()
    col = row.column(align=True)
    if it.empty:
        draw_empty_box(col, context, it)
    elif bpm:
        bpm_box(col, context, it)
    elif it.drum:
        col.label(text='Drum Cam: a new shot on the drums\' strong moments', icon='SEQ_HISTOGRAM')
        col.prop(it, 'drum_preset', text='')
        d = SCM.describe(sc, it.uid)
        if d:
            col.label(text=d, icon='TIME')
        draw_drum_settings(col, context, force=True)
        op = col.operator('mixxer.drum_set', text='Drum Cam Off (back to the BPM Camera)' if it.bpmcam else
                          'Drum Cam Off (back to the shot)', icon='X')
        op.uid, op.preset = it.uid, ''
    else:
        r = col.row(align=True)
        r.operator('mixxer.shot_browse', text=shot_label(it.shot) if it.shot else 'Pick a Shot...',
                   icon='VIEW_CAMERA').uid = it.uid
        r.operator('mixxer.cam_swap', text='', icon='FILE_REFRESH').uid = it.uid
        op = col.operator('mixxer.drum_set', text='Drum Cam Here', icon='SEQ_HISTOGRAM')
        op.uid, op.preset = it.uid, 'KICK'
        op = col.operator('mixxer.cam_empty', text='Make It an Empty Camera (no keys)', icon='OUTLINER_OB_CAMERA')
        op.action, op.uid = 'MAKE', it.uid
    if it.shot and not it.drum and not it.empty and not bpm:
        s = shot_info(it.shot) or {}
        col.label(text=s.get('desc', '')[:70])
        r = col.row(align=True)
        r.prop(it, 'lap_auto', toggle=True)
        sub = r.row(align=True)
        sub.active = not it.lap_auto
        sub.prop(it, 'lap')
        for lab, f in (('½', 0.5), ('×2', 2.0)):
            op = r.operator('mixxer.cam_speed', text=lab)
            op.uid, op.f = it.uid, f
        r = col.row(align=True)
        r.prop(it, 'offset')
        r.prop(it, 'mirror', toggle=True, icon='MOD_MIRROR')
        d = SCM.describe(sc, it.uid)
        if d:
            col.label(text=d, icon='TIME')
        col.operator('mixxer.shot_set', text='No Shot (orbit camera)', icon='X').uid = it.uid
    box = layout.box()
    box.prop(it, 'lights')
    c = box.column(align=True)
    c.active = it.lights != 'OFF'
    c.prop(it, 'trigger')
    r = c.row(align=True)
    r.prop(it, 'color', text='')
    r.prop(it, 'power', slider=True)
    layout.separator()
    draw_settings(layout, context)


def draw_empty_box(col, context, it):
    """An Empty Camera in the Inspector: its camera (select it, lock the monitor to it), its lens."""
    sc = context.scene
    col.label(text='Empty Camera: no keys, it stays where you put it', icon='OUTLINER_OB_CAMERA')
    col.prop(it, 'cam', text='')
    cam = it.cam
    r = col.row(align=True)
    op = r.operator('mixxer.cam_empty', text='Select It', icon='RESTRICT_SELECT_OFF')
    op.action, op.uid = 'SELECT', it.uid
    op = r.operator('mixxer.cam_empty', text='Fly It (Monitor)', icon='VIEW_CAMERA', depress=monitor_locked(context))
    op.action, op.uid = 'LOCK', it.uid
    if cam is not None and cam.data is not None:
        cd = cam.data
        r = col.row(align=True)
        if cd.type == 'ORTHO':
            r.prop(cd, 'ortho_scale')
        else:
            r.prop(cd, 'lens')
        r.prop(cd.dof, 'use_dof', text='Depth of Field', toggle=True)
    op = col.operator('mixxer.cam_empty', text='Where the Picture Is Now', icon='CON_CAMERASOLVER')
    op.action, op.uid = 'SNAP', it.uid
    col.operator('mixxer.shot_browse', text='Give It a Shot Instead...', icon='VIEW_CAMERA').uid = it.uid
    if not SCM.visible(sc, it.uid):
        col.label(text='(not on: another camera covers it)', icon='INFO')


def draw_line_box(box, context, ln):
    """A camera line in the Inspector (its header clicked)."""
    sc = context.scene
    row = box.row(align=True)
    row.prop(ln, 'name', text='', icon='SEQUENCE')
    row.prop(ln, 'mute', text='', icon='HIDE_ON' if ln.mute else 'HIDE_OFF', toggle=True)
    n = len(SCM.line_blocks(sc, ln.uid))
    g = SCM.group_by_uid(sc, ln.group)[1]
    box.label(text='%d camera%s%s' % (n, '' if n == 1 else 's', '  ·  in %s' % g.name if g is not None else ''),
              icon='SEQ_STRIP_META')
    row = box.row(align=True)
    op = row.operator('mixxer.cam_line_edit', text='Camera Here', icon='ADD')
    op.action, op.line = 'ADD', ln.uid
    op = row.operator('mixxer.cam_line_edit', text='Empty Camera', icon='OUTLINER_OB_CAMERA')
    op.action, op.line = 'EMPTY', ln.uid
    row = box.row(align=True)
    row.operator('mixxer.cam_group_lines', text='Group Selected Lines', icon='NEWFOLDER')
    op = row.operator('mixxer.cam_line_edit', text='', icon='TRASH')
    op.action, op.line = 'DELETE', ln.uid


def monitor_locked(context):
    """The Studio's monitor moves the camera when you look round in it (Lock Camera to View)."""
    try:
        for w in context.window_manager.windows:
            for a in w.screen.areas:
                if a.type == 'VIEW_3D' and w.workspace is not None and w.workspace.name.startswith('Studio'):
                    return bool(a.spaces.active.lock_camera)
    except Exception:
        pass
    return False


def _fmt(t):
    m, s = divmod(max(0.0, float(t)), 60.0)
    return '%d:%04.1f' % (int(m), s)


# ====================================================================================== operators
def _uid(context, props):
    """The camera an operator acts on: its uid, else the selected one."""
    u = int(getattr(props, 'uid', -1))
    return u if u >= 0 else int(context.scene.get('mx_sel_shot', -1))


def _done(context, what):
    try:
        from . import logicui
        logicui._redraw(context)
    except Exception:
        pass
    SCM._redraw()


class MIXXER_OT_shot_fav(bpy.types.Operator):
    """Star or unstar this shot: your favourites come first in Auto Shots (by pace: calm 60, medium 120, fast 240
    BPM), Suggested and Shift-click, and have a tab of their own"""
    bl_idname = 'mixxer.shot_fav'
    bl_label = 'Favourite Shot'
    code: StringProperty(options={'SKIP_SAVE'})
    on: EnumProperty(items=[('TOGGLE', 'Toggle', ''), ('ON', 'Star', ''), ('OFF', 'Unstar', '')], default='TOGGLE',
                     options={'SKIP_SAVE'})

    def execute(self, context):
        from .shots import is_favourite, set_favourite
        if shot_info(self.code) is None:
            return {'CANCELLED'}
        want = (not is_favourite(self.code)) if self.on == 'TOGGLE' else self.on == 'ON'
        set_favourite(self.code, want)
        self.report({'INFO'}, '%s %s' % (shot_label(self.code), 'is one of your favourites' if want else
                                         'is no longer a favourite'))
        try:
            from . import audioview
            audioview.tag_scopes()
            for a in context.screen.areas:
                a.tag_redraw()
        except Exception:
            pass
        return {'FINISHED'}


class MIXXER_OT_bpm_fav(bpy.types.Operator):
    """Star or unstar this BPM Camera: your starred ones have a tab of their own (Favourites) and come first in Auto
    Shots when it uses BPM Cameras"""
    bl_idname = 'mixxer.bpm_fav'
    bl_label = 'Favourite BPM Camera'
    code: StringProperty(options={'SKIP_SAVE'})
    on: EnumProperty(items=[('TOGGLE', 'Toggle', ''), ('ON', 'Star', ''), ('OFF', 'Unstar', '')], default='TOGGLE',
                     options={'SKIP_SAVE'})

    def execute(self, context):
        from .shots import is_favourite, set_favourite
        code = BC.strip(self.code)
        if BC.shot(code) is None:
            return {'CANCELLED'}
        key = BC.PREFIX + code                      # (kept with the Machine Shots' stars, as 'BPM:<code>')
        want = (not is_favourite(key)) if self.on == 'TOGGLE' else self.on == 'ON'
        set_favourite(key, want)
        self.report({'INFO'}, '%s %s' % (BC.label(code), 'is one of your favourites' if want else
                                         'is no longer a favourite'))
        try:
            from . import audioview
            audioview.tag_scopes()
            for a in context.screen.areas:
                a.tag_redraw()
        except Exception:
            pass
        return {'FINISHED'}


class MIXXER_OT_bpm_set(bpy.types.Operator):
    """Make the camera this BPM Camera: built from the song's beats where it is, every change in motion on a beat
    (no camera picked: a new one at the playhead)"""
    bl_idname = 'mixxer.bpm_set'
    bl_label = 'BPM Camera'
    bl_options = {'REGISTER', 'UNDO'}
    uid: IntProperty(default=-1, options={'SKIP_SAVE'})
    code: StringProperty(default='', options={'SKIP_SAVE'})

    @classmethod
    def description(cls, context, props):
        code = BC.strip(props.code)
        if BC.shot(code) is None:
            return cls.__doc__
        t = '%s\n%s\nBuilt from the song\'s beats where the camera is: every change in motion on a beat' % (
            BC.label(code), BC.what(code))
        if BC.is_fisheye(code) and not SCM.cycles(context.scene):
            t += '\nFisheye: renders in Cycles only (this song renders in EEVEE)'
        return t

    def execute(self, context):
        sc = context.scene
        code = BC.strip(self.code)
        if BC.shot(code) is None:
            return {'CANCELLED'}
        if not SCM.bpm_usable(sc, code):
            self.report({'WARNING'}, '%s is a fisheye: it renders in Cycles only' % BC.label(code))
            return {'CANCELLED'}
        SCM.sync(sc)
        uid = _uid(context, self)
        if SCM.by_uid(sc, uid)[1] is None:          # no camera picked: a new one at the playhead
            uid = SCM.add_here(sc, SCM.transport.bar_position(sc), code=BC.PREFIX + code)
        elif not SCM.make_bpm(sc, uid, code):
            return {'CANCELLED'}
        it = SCM.by_uid(sc, uid)[1]
        if it is None:
            self.report({'WARNING'}, 'No room for a camera there')
            return {'CANCELLED'}
        SCM.select(sc, uid)
        SCM.apply(sc)
        sc['mx_sel_focus'] = 'camera'
        self.report({'INFO'}, '%s on %s' % (BC.label(code), SCM.block_label(sc, it)))
        _done(context, 'bpm')
        return {'FINISHED'}


class MIXXER_OT_bpm_shot(bpy.types.Operator):
    """This BPM Camera becomes a Machine Shot (the first that suits it there): its bars, mirror and lights stay"""
    bl_idname = 'mixxer.bpm_shot'
    bl_label = 'Make It a Machine Shot'
    bl_options = {'REGISTER', 'UNDO'}
    uid: IntProperty(default=-1, options={'SKIP_SAVE'})
    code: StringProperty(default='', options={'SKIP_SAVE'})

    def execute(self, context):
        sc = context.scene
        uid = _uid(context, self)
        if SCM.by_uid(sc, uid)[1] is None:
            return {'CANCELLED'}
        new = SCM.make_shot(sc, uid, self.code or None)
        SCM.select(sc, uid)
        SCM.apply(sc)
        self.report({'INFO'}, shot_label(new) if shot_info(new) else 'Mixxer\'s own camera there')
        _done(context, 'shot')
        return {'FINISHED'}


class MIXXER_OT_shot_set(bpy.types.Operator):
    """Put this shot on the camera (it runs on the song's bars)"""
    bl_idname = 'mixxer.shot_set'
    bl_label = 'Camera Shot'
    bl_options = {'REGISTER', 'UNDO'}
    uid: IntProperty(default=-1, options={'SKIP_SAVE'})
    code: StringProperty(default='', options={'SKIP_SAVE'})
    section: IntProperty(default=-1, options={'SKIP_SAVE'},
                         description='A camera on this section of the arrangement (its bars) instead')

    @classmethod
    def description(cls, context, props):
        if not props.code:
            return 'No shot: Mixxer\'s own camera (the orbit) here'
        s = shot_info(props.code)
        if not s:
            return 'Put this shot on the camera'
        return '%s  %s\n%s\n%d frames, laid on the song\'s bars. Click to use it on this camera' % (
            s['code'], s['title'], s.get('desc', ''), s['frames'])

    def execute(self, context):
        sc = context.scene
        SCM.sync(sc)
        if self.section >= 0:          # the camera on just that section gets it, else a new one on its own line
            spans = SCM._section_spans(sc)
            if not 0 <= self.section < len(spans):
                return {'CANCELLED'}
            _s, b0, b1 = spans[self.section]
            old = SCM.block_at(sc, b0 + SCM.EPS)[1]
            if old is not None and abs(old.b0 - b0) < 1e-3 and abs(old.b1 - b1) < 1e-3 and not old.empty:
                uid = old.uid
            else:
                uid = SCM.add_block(sc, b0, b1, {})
        else:
            uid = _uid(context, self)
            if SCM.by_uid(sc, uid)[1] is None and self.code:     # no camera picked: a new one at the playhead
                uid = SCM.add_here(sc, SCM.transport.bar_position(sc))
        it = SCM.by_uid(sc, uid)[1]
        if it is None:
            return {'CANCELLED'}
        g0 = SCM._GUARD['on']
        SCM._GUARD['on'] = True
        try:
            if self.code and (not it.shot or it.drum or it.empty or it.bpmcam):
                it.lap_auto, it.lap = False, 1.0     # a new shot comes in at 1 bar a lap (×2 / ½, or drag it)
            it.drum = False
            if it.empty:
                SCM.swap(sc, uid, self.code)
                it = SCM.by_uid(sc, uid)[1]
            it.bpmcam = ''                    # (a BPM Camera given a Machine Shot, or none: a shot again)
            it.shot = self.code
        finally:
            SCM._GUARD['on'] = g0
        if not self.code and it.lights == 'OFF':
            SCM.remove_block(sc, uid)              # nothing left on it: the orbit camera there
        else:
            SCM.select(sc, uid)
        SCM.apply(sc)                     # keys the camera (records the shot first if it is new for this subject)
        sc['mx_sel_focus'] = 'camera'
        self.report({'INFO'}, ('%s on %s' % (shot_label(self.code), SCM.block_label(sc, it))) if self.code else
                    'Mixxer\'s own camera there')
        _done(context, 'shot')
        return {'FINISHED'}


class MIXXER_OT_shot_browse(bpy.types.Operator):
    """Pick a Machine Shot or a BPM Camera for this camera from the library (moving previews)"""
    bl_idname = 'mixxer.shot_browse'
    bl_label = 'Shot Library'
    uid: IntProperty(default=-1, options={'SKIP_SAVE'})

    def execute(self, context):
        sc = context.scene
        ui = context.window_manager.mixxer_shot_ui
        uid = _uid(context, self)
        i, it = SCM.by_uid(sc, uid)
        ui.target = uid
        if it is not None:
            SCM.select(sc, uid)
        if SCM.is_bpm(it):                         # a BPM Camera: the BPM Cameras, on a page with it
            from . import shotlib
            ui.lib_kind = 'BPM'
            if it.bpmcam not in [s['code'] for s in shotlib.bpm_items(ui)]:
                ui.search = ''
                ui.bpm_cat = 'ALL'
            codes = [s['code'] for s in shotlib.bpm_items(ui)]
            if it.bpmcam in codes:
                ui.page = codes.index(it.bpmcam) // PAGE
            page = min(ui.page, max(0, (len(codes) - 1) // PAGE))
            for c in codes[page * PAGE:(page + 1) * PAGE]:
                _load_frames(BC.PREFIX + c)
            bpy.ops.wm.call_panel(name='MIXXER_PT_shot_library', keep_open=True)
            return {'FINISHED'}
        if it is not None and (it.shot or it.drum):
            ui.lib_kind = 'SHOTS'
        if it is not None and not it.shot and ui.category not in ('SUGGESTED',):
            ui.category = 'SUGGESTED'
        # the first page's previews ready before the popup opens (a popup does not redraw on its own)
        lab = SCM.section_at(sc, it.b0).get('label', 'Main') if it is not None else 'Main'
        if ui.lib_kind == 'BPM':
            from . import shotlib
            codes = [BC.PREFIX + s['code'] for s in shotlib.bpm_items(ui)]
        else:
            codes = [s['code'] for s in visible_shots(ui, lab)]
        page = min(ui.page, max(0, (len(codes) - 1) // PAGE))
        for c in codes[page * PAGE:(page + 1) * PAGE]:
            _load_frames(c)
        bpy.ops.wm.call_panel(name='MIXXER_PT_shot_library', keep_open=True)
        return {'FINISHED'}


class MIXXER_OT_shot_page(bpy.types.Operator):
    """More shots"""
    bl_idname = 'mixxer.shot_page'
    bl_label = 'Page'
    bl_options = {'INTERNAL'}
    step: IntProperty(options={'SKIP_SAVE'})

    def execute(self, context):
        ui = context.window_manager.mixxer_shot_ui
        it = SCM.by_uid(context.scene, ui.target)[1]
        lab = SCM.section_at(context.scene, it.b0).get('label', 'Main') if it is not None else 'Main'
        if ui.lib_kind == 'BPM':
            from . import shotlib
            n_items = len(shotlib.bpm_items(ui))
        else:
            n_items = len(visible_shots(ui, lab))
        n = max(1, (n_items + PAGE - 1) // PAGE)
        ui.page = (ui.page + self.step) % n
        return {'FINISHED'}


class MIXXER_OT_shots_auto(bpy.types.Operator):
    """A camera for every stretch of the song by its pace: the sections, cut where the tempo changes and every few
    bars, calm stretches with your 60 BPM favourites, medium with the 120, fast with the 240, every one on the song's
    beats (other music shots of that pace where none of yours fits); hidden-light shots bring their own lights.
    Machine Shots, BPM Cameras or both in turn (Use); or Eduard: his cut timing and camera moves. Your own cameras
    stay"""
    bl_idname = 'mixxer.shots_auto'
    bl_label = 'Auto Shots'
    bl_options = {'REGISTER', 'UNDO'}
    overwrite: BoolProperty(name='Replace the Auto Shots made before', default=True,
                            description='On: these replace the Auto Shots made before (your own cameras stay). Off: '
                                        'only the stretches with no camera on get one')
    prefer: BoolProperty(name='Prefer My Favourites', default=True, options={'SKIP_SAVE'},
                         description='Your starred shots first, by pace (calm 60, medium 120, fast 240 BPM)')
    only: BoolProperty(name='Only Use Favourites', default=False, options={'SKIP_SAVE'},
                       description='Nothing but your starred shots')
    every: EnumProperty(name='New Camera Every', default='8', options={'SKIP_SAVE'}, items=[
        ('4', 'Every 4 Bars', ''), ('8', 'Every 8 Bars', ''), ('16', 'Every 16 Bars', ''), ('0', 'Every Section', '')])
    kind: EnumProperty(name='Use', default='MACHINE', options={'SKIP_SAVE'}, items=[
        ('MACHINE', 'Machine Shots', 'The Machine Shots (as before)'),
        ('BPM', 'BPM Cameras', 'BPM Cameras, built from the song\'s beats, by pace'),
        ('BOTH', 'Both', 'Machine Shots and BPM Cameras in turn'),
        ('EDUARD', 'Eduard', 'Eduard_ov\'s cut timing and camera moves: a shot every 6 to 8 beats, builds cutting '
                             '4-2-1-1 into the drop, a punch on the drop')])

    def invoke(self, context, event):
        st = context.scene.mixxer_shots
        self.prefer, self.only, self.every = st.auto_prefer_favs, st.auto_only_favs, st.auto_every
        if not self.properties.is_property_set('kind'):
            self.kind = st.auto_kind
        return self.execute(context)

    def execute(self, context):
        st = context.scene.mixxer_shots
        if not self.properties.is_property_set('prefer'):
            self.prefer, self.only, self.every = st.auto_prefer_favs, st.auto_only_favs, st.auto_every
        if not self.properties.is_property_set('kind'):
            self.kind = st.auto_kind
        st.auto_prefer_favs, st.auto_only_favs, st.auto_every = self.prefer, self.only, self.every
        st.auto_kind = self.kind
        n = SCM.auto_fill(context.scene, overwrite=self.overwrite, prefer=self.prefer, only=self.only,
                          every=float(self.every), kind=self.kind)
        self.report({'INFO'}, 'Auto Shots: %d cameras' % n if n else 'Recording the shots...')
        _done(context, 'auto')
        return {'FINISHED'}


class MIXXER_OT_shots_clear(bpy.types.Operator):
    """Take every camera and its beat lights away: Mixxer's own camera again, motion blur as it was"""
    bl_idname = 'mixxer.shots_clear'
    bl_label = 'Clear the Cameras'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        SCM.clear(context.scene)
        _done(context, 'clear')
        return {'FINISHED'}


class MIXXER_OT_shots_fit(bpy.types.Operator):
    """Measure the subject again (after moving or scaling it) and frame the shots and lights on it"""
    bl_idname = 'mixxer.shots_fit'
    bl_label = 'Fit to Subject'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        sc = context.scene
        SCM.fit_subject(sc)
        SCM.apply(sc)
        return {'FINISHED'}


class MIXXER_OT_shot_lights(bpy.types.Operator):
    """Beat lights under this camera"""
    bl_idname = 'mixxer.shot_lights'
    bl_label = 'Beat Lights'
    bl_options = {'REGISTER', 'UNDO'}
    uid: IntProperty(default=-1, options={'SKIP_SAVE'})
    pattern: StringProperty(default='', options={'SKIP_SAVE'})
    trigger: StringProperty(default='', options={'SKIP_SAVE'})

    def execute(self, context):
        it = SCM.by_uid(context.scene, _uid(context, self))[1]
        if it is None:
            return {'CANCELLED'}
        g0 = SCM._GUARD['on']
        SCM._GUARD['on'] = True
        try:
            if self.pattern:
                it.lights = self.pattern
            if self.trigger:
                it.trigger = self.trigger
        finally:
            SCM._GUARD['on'] = g0
        SCM.apply(context.scene)
        _done(context, 'lights')
        return {'FINISHED'}


class MIXXER_OT_shot_bars(bpy.types.Operator):
    """Bars per lap of this camera's shot"""
    bl_idname = 'mixxer.shot_bars'
    bl_label = 'Bars per Lap'
    bl_options = {'REGISTER', 'UNDO'}
    uid: IntProperty(default=-1, options={'SKIP_SAVE'})
    bars: StringProperty(default='AUTO', options={'SKIP_SAVE'})
    mirror: BoolProperty(default=False, options={'SKIP_SAVE'})

    def execute(self, context):
        it = SCM.by_uid(context.scene, _uid(context, self))[1]
        if it is None:
            return {'CANCELLED'}
        if self.mirror:
            it.mirror = not it.mirror
            return {'FINISHED'}
        g0 = SCM._GUARD['on']
        SCM._GUARD['on'] = True
        try:
            if self.bars == 'AUTO':
                it.lap_auto = True
            else:
                it.lap_auto = False
                it.lap = max(0.5, round(float(self.bars) * 2.0) / 2.0)
        finally:
            SCM._GUARD['on'] = g0
        SCM.apply(context.scene)
        _done(context, 'bars')
        return {'FINISHED'}


class MIXXER_OT_drum_set(bpy.types.Operator):
    """Drum Cam: cut to a new shot on the drums' strong moments under this camera (or every camera)"""
    bl_idname = 'mixxer.drum_set'
    bl_label = 'Drum Cam'
    bl_options = {'REGISTER', 'UNDO'}
    uid: IntProperty(default=-1, options={'SKIP_SAVE'})
    preset: StringProperty(default='KICK', options={'SKIP_SAVE'})
    every: BoolProperty(default=False, options={'SKIP_SAVE'}, description='Every section')

    @classmethod
    def description(cls, context, props):
        if not props.preset:
            return 'Drum Cam off: the camera\'s own shot (or Mixxer\'s camera) again'
        d = dict((k, v) for k, _l, v in DC.PRESETS).get(props.preset, '')
        return 'Drum Cam%s: %s. At most one cut every Change Every (1 bar ... the whole song; keyframe it to change ' \
               'it along the song)' % (' on every camera' if props.every else '', d)

    def execute(self, context):
        sc = context.scene
        if self.every:
            SCM.drum_fill(sc, preset=self.preset or 'KICK')
            n = len(SCM.drum_clips(sc))
            self.report({'INFO'}, 'Drum Cam all through: %d cuts' % n)
            _done(context, 'drum')
            return {'FINISHED'}
        uid = _uid(context, self)
        it = SCM.by_uid(sc, uid)[1]
        if it is None:
            return {'CANCELLED'}
        g0 = SCM._GUARD['on']
        SCM._GUARD['on'] = True
        try:
            it.drum = bool(self.preset)
            if self.preset:
                it.drum_preset = self.preset
        finally:
            SCM._GUARD['on'] = g0
        SCM.select(sc, uid)
        SCM.apply(sc)
        _done(context, 'drum')
        return {'FINISHED'}


class MIXXER_OT_drum_every(bpy.types.Operator):
    """Drum Cam's Change Every from the bar under the playhead on (a keyframe), or remove the key there"""
    bl_idname = 'mixxer.drum_every'
    bl_label = 'Change Every From Here'
    bl_options = {'REGISTER', 'UNDO'}
    value: StringProperty(default='4', options={'SKIP_SAVE'})
    remove: BoolProperty(default=False, options={'SKIP_SAVE'})
    clear: BoolProperty(default=False, options={'SKIP_SAVE'})

    @classmethod
    def description(cls, context, props):
        if props.clear:
            return 'Remove every Change Every keyframe: the value it shows now goes for the whole song'
        if props.remove:
            return 'Remove the Change Every keyframe on the bar under the playhead'
        return 'Drum Cam cuts at most every %s from the bar under the playhead on (a keyframe on Change Every; ' \
               'it holds until the next one)' % dict((k, v) for k, v, _d, _n in DC.EVERY).get(props.value,
                                                                                          props.value).lower()

    def execute(self, context):
        sc = context.scene
        if self.clear:
            SCM.unkey_every(sc)
        elif self.remove:
            if not SCM.unkey_every(sc, SCM.bar_frame(sc)):
                self.report({'INFO'}, 'No Change Every key on this bar')
                return {'CANCELLED'}
        else:
            SCM.key_every(sc, self.value, SCM.bar_frame(sc))
        return {'FINISHED'}


class MIXXER_OT_cam_add(bpy.types.Operator):
    """A new camera from the bar line at the playhead (or `bar`), one lap a bar, on a camera line of its own (it is
    on from there: the camera that started last is on), New Camera long (1 bar unless you picked 2, 4 or 8 above the
    shots)"""
    bl_idname = 'mixxer.cam_add'
    bl_label = 'New Camera'
    bl_options = {'REGISTER', 'UNDO'}
    bar: FloatProperty(default=-1e9, options={'SKIP_SAVE'},
                       description='Where (bar position: 0 = bar 1); unset: the playhead')
    length: FloatProperty(default=0.0, min=0.0, options={'SKIP_SAVE'},
                          description='Bars (0: New Camera\'s length, 1 bar unless you picked more)')
    code: StringProperty(default='', options={'SKIP_SAVE'},
                         description='The shot (empty: the first that suits; \'BPM:<code>\': a BPM Camera)')
    line: IntProperty(default=-1, options={'SKIP_SAVE'}, description='On this camera line (unset: a line of its own)')
    empty: BoolProperty(default=False, options={'SKIP_SAVE'},
                        description='An Empty Camera: a plain camera with no keys or moves, where the picture is')

    @classmethod
    def description(cls, context, props):
        if props.empty:
            return 'An Empty Camera: a plain camera of its own with no keys or moves, showing what the song shows ' \
                   'there now; move it yourself (on a line of its own, on from its first bar)'
        return cls.__doc__

    def execute(self, context):
        sc = context.scene
        if not sc.get('mixxer_song'):
            return {'CANCELLED'}
        SCM.sync(sc)
        b = SCM.transport.bar_position(sc) if self.bar < -1e8 else self.bar
        line = self.line if self.line > 0 and SCM.line_by_uid(sc, self.line)[1] is not None else None
        bpm = bool(self.code) and BC.is_bpm(self.code)
        if self.empty:
            uid = SCM.add_empty(sc, b, length=self.length or None, line=line)
        else:
            uid = SCM.add_here(sc, b, length=self.length or None, line=line,
                               code=self.code if self.code and (bpm or shot_info(self.code) is not None) else None)
        if uid < 0:
            self.report({'WARNING'}, 'Fisheye BPM Cameras render in Cycles only' if bpm and
                        not SCM.bpm_usable(sc, self.code) else 'No room for a camera there')
            return {'CANCELLED'}
        SCM.apply(sc)
        sc['mx_sel_focus'] = 'camera'
        it = SCM.by_uid(sc, uid)[1]
        self.report({'INFO'}, 'New camera %s: %s' % (SCM.block_label(sc, it), SCM.clip_name(it)))
        _done(context, 'add')
        return {'FINISHED'}


class MIXXER_OT_cam_remove(bpy.types.Operator):
    """Remove this camera (the camera under it, or Mixxer's orbit camera, there); its line goes when that leaves it
    empty"""
    bl_idname = 'mixxer.cam_remove'
    bl_label = 'Remove Camera'
    bl_options = {'REGISTER', 'UNDO'}
    uid: IntProperty(default=-1, options={'SKIP_SAVE'})
    selected: BoolProperty(default=False, options={'SKIP_SAVE'}, description='Every selected camera')

    def execute(self, context):
        sc = context.scene
        uids = SCM.selection(sc) if self.selected else [_uid(context, self)]
        if not SCM.remove_blocks(sc, uids):
            return {'CANCELLED'}
        SCM.set_selection(sc, [], -1, lines=False)
        SCM.apply(sc)
        _done(context, 'remove')
        return {'FINISHED'}


class MIXXER_OT_cam_swap(bpy.types.Operator):
    """Another shot for this camera: the next of the shots that suit its section (a BPM Camera: the next of its
    group). Shift-click the camera in the Studio's Camera track"""
    bl_idname = 'mixxer.cam_swap'
    bl_label = 'Another Shot'
    bl_options = {'REGISTER', 'UNDO'}
    uid: IntProperty(default=-1, options={'SKIP_SAVE'})

    def execute(self, context):
        sc = context.scene
        uid = _uid(context, self)
        if SCM.by_uid(sc, uid)[1] is None:
            return {'CANCELLED'}
        new = SCM.swap(sc, uid)
        SCM.apply(sc)
        it = SCM.by_uid(sc, uid)[1]
        self.report({'INFO'}, BC.label(new) if SCM.is_bpm(it) else shot_label(new) if shot_info(new) else new)
        _done(context, 'swap')
        return {'FINISHED'}


class MIXXER_OT_cam_speed(bpy.types.Operator):
    """×2: the camera's shot twice as fast (half the bars a lap)  ·  ½: half as fast (twice the bars a lap)"""
    bl_idname = 'mixxer.cam_speed'
    bl_label = 'Camera Speed'
    bl_options = {'REGISTER', 'UNDO'}
    uid: IntProperty(default=-1, options={'SKIP_SAVE'})
    f: FloatProperty(default=2.0, options={'SKIP_SAVE'})

    @classmethod
    def description(cls, context, props):
        return 'Twice as fast: half the bars a lap' if props.f > 1.0 else 'Half as fast: twice the bars a lap'

    def execute(self, context):
        sc = context.scene
        N = SCM.faster(sc, _uid(context, self), self.f)
        if N is None:
            return {'CANCELLED'}
        SCM.apply(sc)
        self.report({'INFO'}, '%s a lap' % SCM.fmt_bars(N))
        _done(context, 'speed')
        return {'FINISHED'}


class MIXXER_OT_cam_nudge(bpy.types.Operator):
    """Move the camera a bar earlier or later, or make it a bar shorter or longer (over the cameras next to it)"""
    bl_idname = 'mixxer.cam_nudge'
    bl_label = 'Move Camera'
    bl_options = {'REGISTER', 'UNDO'}
    uid: IntProperty(default=-1, options={'SKIP_SAVE'})
    move: FloatProperty(default=0.0, options={'SKIP_SAVE'})
    length: FloatProperty(default=0.0, options={'SKIP_SAVE'})

    def execute(self, context):
        sc = context.scene
        uid = _uid(context, self)
        it = SCM.by_uid(sc, uid)[1]
        if it is None:
            return {'CANCELLED'}
        b0 = it.b0 + self.move
        b1 = max(b0 + 1.0, it.b1 + self.move + self.length) if self.length else it.b1 + self.move
        if self.move:                              # moves land on bar lines
            b0 = float(round(b0))
            b1 = b0 + (it.b1 - it.b0)
        SCM.set_range(sc, uid, b0, b1)
        SCM.apply(sc)
        _done(context, 'nudge')
        return {'FINISHED'}


class MIXXER_OT_cam_split(bpy.types.Operator):
    """Cut the camera in two at the bar line at the playhead (the second part a camera of its own)"""
    bl_idname = 'mixxer.cam_split'
    bl_label = 'Split Camera at Playhead'
    bl_options = {'REGISTER', 'UNDO'}
    uid: IntProperty(default=-1, options={'SKIP_SAVE'})

    def execute(self, context):
        sc = context.scene
        B = float(round(SCM.transport.bar_position(sc)))
        uid2 = SCM.split_block(sc, _uid(context, self), B)
        if uid2 < 0:
            self.report({'WARNING'}, 'Put the playhead inside the camera first')
            return {'CANCELLED'}
        SCM.select(sc, uid2)
        SCM.apply(sc)
        _done(context, 'split')
        return {'FINISHED'}


def _len_text(n):
    """A camera's length: '1 bar', '8 bars', '2½ bars', '96 bars'."""
    n = float(n)
    if abs(n - round(n)) < 1e-4 or abs(n * 2 - round(n * 2)) < 1e-4:
        return SCM.fmt_bars(round(n * 2) / 2.0)
    return '%.2g bars' % n


class MIXXER_OT_cam_length(bpy.types.Operator):
    """Make the camera this many bars long from where it starts (the selected cameras too, when it is one of them)"""
    bl_idname = 'mixxer.cam_length'
    bl_label = 'Camera Length'
    bl_options = {'REGISTER', 'UNDO'}
    uid: IntProperty(default=-1, options={'SKIP_SAVE'})
    bars: FloatProperty(default=1.0, min=0.25, max=256.0, options={'SKIP_SAVE'})

    @classmethod
    def description(cls, context, props):
        return 'Make the camera %s long from where it starts (the selected cameras too, when it is one of them)' % \
            SCM.fmt_bars(props.bars)

    def execute(self, context):
        sc = context.scene
        u = _uid(context, self)
        if SCM.by_uid(sc, u)[1] is None:
            return {'CANCELLED'}
        sel = SCM.selection(sc)
        uids = sel if u in sel else [u]
        n = SCM.set_length(sc, uids, self.bars)
        SCM.set_selection(sc, [x for x in uids if SCM.by_uid(sc, x)[1] is not None], u)
        SCM.apply(sc)
        it = SCM.by_uid(sc, u)[1]
        msg = ('Camera %s: %s long' % (SCM.block_label(sc, it), SCM.fmt_bars(self.bars))) if len(uids) == 1 and \
            it is not None else '%d camera%s made %s long' % (n, '' if n == 1 else 's', SCM.fmt_bars(self.bars))
        sc.mixxer.status = msg
        self.report({'INFO'}, msg)
        _done(context, 'length')
        return {'FINISHED'}


class MIXXER_MT_cam_length(bpy.types.Menu):
    """A camera's length, from where it starts"""
    bl_label = 'Length'
    bl_idname = 'MIXXER_MT_cam_length'

    def draw(self, context):
        L = self.layout
        sc = context.scene
        uid = _target(context)
        it = SCM.by_uid(sc, uid)[1]
        n = (it.b1 - it.b0) if it is not None else 0.0
        sel = SCM.selection(sc)
        if len(sel) > 1 and uid in sel:
            L.label(text='The %d selected cameras' % len(sel), icon='RESTRICT_SELECT_OFF')
        for b in (1, 2, 4, 8, 16):
            op = L.operator('mixxer.cam_length', text=SCM.fmt_bars(b),
                            icon='CHECKMARK' if abs(n - b) < 1e-4 else 'BLANK1')
            op.uid, op.bars = uid, float(b)
        L.separator()
        L.label(text='Or drag its end on the camera line', icon='INFO')


def _line_arg(context, props):
    """The line an operator acts on: its `line`, else the line selected last (or the menu's)."""
    from . import logicui
    u = int(getattr(props, 'line', -1))
    if u > 0:
        return u
    m = logicui.MENU.get('cam_line')
    if m:
        return int(m)
    ls = SCM.line_selection(context.scene)
    return ls[-1] if ls else -1


def _keyed(context, what):
    SCM.apply(context.scene)
    _done(context, what)


class MIXXER_OT_cam_line_edit(bpy.types.Operator):
    """A camera line: rename it, mute it, a camera on it, move it, take it out of its group, delete it"""
    bl_idname = 'mixxer.cam_line_edit'
    bl_label = 'Camera Line'
    bl_options = {'REGISTER', 'UNDO'}
    action: EnumProperty(items=[('RENAME', 'Rename', ''), ('MUTE', 'Mute', ''), ('ADD', 'Camera at the Playhead', ''),
                                ('EMPTY', 'Empty Camera at the Playhead', ''), ('UP', 'Move Up', ''),
                                ('DOWN', 'Move Down', ''), ('UNGROUP', 'Out of Its Group', ''),
                                ('SELECT', 'Select Its Cameras', ''), ('DELETE', 'Delete', ''),
                                ('NEW', 'New Line', '')], options={'SKIP_SAVE'})
    line: IntProperty(default=-1, options={'SKIP_SAVE'})
    name: StringProperty(name='Name', default='', options={'SKIP_SAVE'})

    @classmethod
    def description(cls, context, props):
        return {'RENAME': 'Rename the camera line', 'MUTE': 'Mute the line: its cameras are left out',
                'ADD': 'A new camera at the playhead on this line (one lap a bar)',
                'EMPTY': 'An Empty Camera at the playhead on this line (no keys: you place it)',
                'UP': 'Move the line up', 'DOWN': 'Move the line down', 'UNGROUP': 'Take the line out of its group',
                'SELECT': 'Select every camera on the line', 'DELETE': 'Delete the line and its cameras',
                'NEW': 'A new empty camera line on top'}.get(props.action, '')

    def invoke(self, context, event):
        if self.action == 'RENAME':
            ln = SCM.line_by_uid(context.scene, _line_arg(context, self))[1]
            if ln is None:
                return {'CANCELLED'}
            self.line = ln.uid
            self.name = ln.name
            return context.window_manager.invoke_props_dialog(self, width=260)
        return self.execute(context)

    def draw(self, context):
        self.layout.prop(self, 'name')

    def execute(self, context):
        sc = context.scene
        a = self.action
        if a == 'NEW':
            u = SCM.new_line(sc, at=0)
            SCM.set_line_selection(sc, [u])
            _done(context, 'line')
            return {'FINISHED'}
        i, ln = SCM.line_by_uid(sc, _line_arg(context, self))
        if ln is None:
            return {'CANCELLED'}
        u = ln.uid
        if a == 'RENAME':
            if self.name.strip():
                ln.name = self.name.strip()
        elif a == 'MUTE':
            ln.mute = not ln.mute
        elif a in ('ADD', 'EMPTY'):
            from . import camlines_ui
            camlines_ui.cam_add(context, SCM.transport.bar_position(sc), line=u, empty=a == 'EMPTY')
            return {'FINISHED'}
        elif a in ('UP', 'DOWN'):
            n = len(sc.mixxer_shots.lines)
            SCM.move_line(sc, u, max(0, min(n - 1, i + (-1 if a == 'UP' else 1))))
            _keyed(context, 'move line')
            return {'FINISHED'}
        elif a == 'UNGROUP':
            SCM.set_line_group(sc, u, 0)
        elif a == 'SELECT':
            us = [it.uid for it in SCM.line_blocks(sc, u)]
            SCM.set_selection(sc, us, us[-1] if us else -1)
            sc['mx_sel_focus'] = 'camera'
        elif a == 'DELETE':
            SCM.delete_line(sc, u)
            SCM.set_line_selection(sc, [])
            _keyed(context, 'delete line')
            return {'FINISHED'}
        _done(context, 'line')
        return {'FINISHED'}


def _group_arg(context, props):
    from . import logicui
    u = int(getattr(props, 'group', -1))
    if u > 0:
        return u
    m = logicui.MENU.get('cam_group')
    return int(m) if m else -1


class MIXXER_OT_cam_group_edit(bpy.types.Operator):
    """A group of camera lines: rename, open or close, mute, a new line in it, ungroup, delete it with its
    cameras"""
    bl_idname = 'mixxer.cam_group_edit'
    bl_label = 'Camera Group'
    bl_options = {'REGISTER', 'UNDO'}
    action: EnumProperty(items=[('RENAME', 'Rename', ''), ('TOGGLE', 'Open / Close', ''), ('MUTE', 'Mute', ''),
                                ('NEW_LINE', 'New Line in It', ''), ('UNGROUP', 'Ungroup', ''),
                                ('DELETE', 'Delete With Its Cameras', ''), ('SELECT', 'Select Its Cameras', '')],
                         options={'SKIP_SAVE'})
    group: IntProperty(default=-1, options={'SKIP_SAVE'})
    name: StringProperty(name='Name', default='', options={'SKIP_SAVE'})

    @classmethod
    def description(cls, context, props):
        return {'RENAME': 'Rename the group', 'TOGGLE': 'Open or close the group (closed: one row)',
                'MUTE': 'Mute the group: its cameras are left out', 'NEW_LINE': 'A new camera line in the group',
                'UNGROUP': 'Ungroup: the lines stay where they are', 'DELETE': 'Delete the group, its lines and '
                'their cameras', 'SELECT': 'Select every camera in the group'}.get(props.action, '')

    def invoke(self, context, event):
        if self.action == 'RENAME':
            g = SCM.group_by_uid(context.scene, _group_arg(context, self))[1]
            if g is None:
                return {'CANCELLED'}
            self.group = g.uid
            self.name = g.name
            return context.window_manager.invoke_props_dialog(self, width=260)
        return self.execute(context)

    def draw(self, context):
        self.layout.prop(self, 'name')

    def execute(self, context):
        sc = context.scene
        i, g = SCM.group_by_uid(sc, _group_arg(context, self))
        if g is None:
            return {'CANCELLED'}
        gid = g.uid
        a = self.action
        if a == 'RENAME':
            if self.name.strip():
                g.name = self.name.strip()
        elif a == 'TOGGLE':
            g.open = not g.open
        elif a == 'MUTE':
            g.mute = not g.mute
        elif a == 'NEW_LINE':
            gl = [k for k, ln in enumerate(sc.mixxer_shots.lines) if ln.group == gid]
            u = SCM.new_line(sc, group=gid, at=gl[0] if gl else 0)
            g.open = True
            SCM.set_line_selection(sc, [u])
        elif a == 'UNGROUP':
            SCM.ungroup(sc, gid)
        elif a == 'SELECT':
            mine = {ln.uid for ln in SCM.group_lines(sc, gid)}
            us = [it.uid for it in SCM.blocks(sc) if it.line in mine]
            SCM.set_selection(sc, us, us[-1] if us else -1)
            sc['mx_sel_focus'] = 'camera'
        elif a == 'DELETE':
            SCM.delete_group(sc, gid)
            SCM.set_selection(sc, [], -1, lines=False)
            _keyed(context, 'delete group')
            return {'FINISHED'}
        _done(context, 'group')
        return {'FINISHED'}


class MIXXER_OT_cam_group_lines(bpy.types.Operator):
    """Group the selected camera lines (or the lines of the selected cameras) into a folder you can open, close and
    mute  ·  Command-G in the Studio"""
    bl_idname = 'mixxer.cam_group_lines'
    bl_label = 'Group Camera Lines'
    bl_options = {'REGISTER', 'UNDO'}
    name: StringProperty(name='Name', default='', options={'SKIP_SAVE'})

    def execute(self, context):
        sc = context.scene
        ls = SCM.line_selection(sc)
        for u in SCM.selection(sc):
            it = SCM.by_uid(sc, u)[1]
            if it is not None and it.line not in ls:
                ls.append(it.line)
        if not ls:
            self.report({'WARNING'}, 'Select camera lines first (click their headers, Command-click for more)')
            return {'CANCELLED'}
        gid = SCM.group_of_lines(sc, ls, self.name or None)
        g = SCM.group_by_uid(sc, gid)[1]
        self.report({'INFO'}, '%s: %d line%s' % (g.name if g else 'Group', len(ls), '' if len(ls) == 1 else 's'))
        _done(context, 'group')
        return {'FINISHED'}


class MIXXER_OT_cam_line_to_group(bpy.types.Operator):
    """Move the camera line into this group (or out of its group)"""
    bl_idname = 'mixxer.cam_line_to_group'
    bl_label = 'Move Line to Group'
    bl_options = {'REGISTER', 'UNDO'}
    line: IntProperty(default=-1, options={'SKIP_SAVE'})
    group: IntProperty(default=0, options={'SKIP_SAVE'})

    def execute(self, context):
        sc = context.scene
        lines_ = SCM.line_selection(sc) or [_line_arg(context, self)]
        if self.line > 0:
            lines_ = [self.line]
        ok = False
        for u in lines_:
            ok = SCM.set_line_group(sc, u, self.group) or ok
        if not ok:
            return {'CANCELLED'}
        _done(context, 'group')
        return {'FINISHED'}


class MIXXER_OT_cam_empty(bpy.types.Operator):
    """An Empty Camera: select it, fly it from the Studio's monitor, put it where the picture is now, or make a
    camera one"""
    bl_idname = 'mixxer.cam_empty'
    bl_label = 'Empty Camera'
    bl_options = {'REGISTER', 'UNDO'}
    action: EnumProperty(items=[('SELECT', 'Select It', ''), ('LOCK', 'Fly It From the Monitor', ''),
                                ('SNAP', 'Where the Picture Is Now', ''), ('MAKE', 'Make It an Empty Camera', ''),
                                ('ADD', 'Empty Camera at the Playhead', '')], options={'SKIP_SAVE'})
    uid: IntProperty(default=-1, options={'SKIP_SAVE'})

    @classmethod
    def description(cls, context, props):
        return {'SELECT': 'Select the Empty Camera (and make it the active object) to move it in the 3D view',
                'LOCK': 'The Studio\'s monitor moves the camera it shows when you look round in it (Lock Camera to '
                        'View): play to a bar where the Empty Camera is on, then fly it',
                'SNAP': 'Put the Empty Camera where the picture is at the playhead now (what the song shows here '
                        'without it)',
                'MAKE': 'This camera becomes an Empty Camera: a plain camera with no keys, starting where its '
                        'picture is on its first bar',
                'ADD': 'An Empty Camera at the playhead on a line of its own (no keys: you place it)'}.get(
            props.action, '')

    def execute(self, context):
        sc = context.scene
        a = self.action
        if a == 'ADD':
            from . import camlines_ui
            camlines_ui.cam_add(context, SCM.transport.bar_position(sc), empty=True)
            return {'FINISHED'}
        if a == 'LOCK':
            on = not monitor_locked(context)
            for w in context.window_manager.windows:
                if w.workspace is None or not w.workspace.name.startswith('Studio'):
                    continue
                for ar in w.screen.areas:
                    if ar.type == 'VIEW_3D':
                        sp = ar.spaces.active
                        sp.lock_camera = on
                        if on:
                            try:
                                sp.region_3d.view_perspective = 'CAMERA'
                            except Exception:
                                pass
                        ar.tag_redraw()
            self.report({'INFO'}, 'Monitor: looking round in it moves the camera' if on else 'Monitor unlocked')
            return {'FINISHED'}
        uid = _uid(context, self)
        it = SCM.by_uid(sc, uid)[1]
        if it is None:
            return {'CANCELLED'}
        if a == 'MAKE':
            SCM.make_empty(sc, uid)
            SCM.select(sc, uid)
            _keyed(context, 'empty camera')
            return {'FINISHED'}
        cam = SCM.empty_cam(sc, it) if it.empty else None
        if cam is None:
            return {'CANCELLED'}
        if a == 'SELECT':
            try:
                for o in context.view_layer.objects.selected:
                    o.select_set(False)
                cam.hide_select = False
                cam.select_set(True)
                context.view_layer.objects.active = cam
            except Exception as e:
                self.report({'WARNING'}, 'Could not select it: %s' % e)
            self.report({'INFO'}, '%s selected: move it in the 3D view (G / R), or fly it from the monitor' % cam.name)
            _done(context, 'select')
            return {'FINISHED'}
        if a == 'SNAP':
            f = sc.frame_current
            g0 = SCM._GUARD['on']
            SCM._GUARD['on'] = True
            mw = sd = None
            try:
                ln = SCM.line_by_uid(sc, it.line)[1]
                was = ln.mute if ln is not None else False
                if ln is not None:
                    ln.mute = True                       # what the song shows here without its line
                SCM.apply(sc)
                sc.frame_set(f)
                mw, sd = SCM._picture_now(sc.camera)
                if ln is not None:
                    ln.mute = was
            finally:
                SCM._GUARD['on'] = g0
            if mw is not None:
                cam.matrix_world = mw
                for at in SCM.CAM_ATTRS:
                    try:
                        setattr(cam.data, at, getattr(sd, at))
                    except Exception:
                        pass
            _keyed(context, 'empty camera')
            return {'FINISHED'}
        return {'CANCELLED'}


class MIXXER_OT_strip_refresh(bpy.types.Operator):
    """Make the Camera track's previews again now (what each camera sees, in Solid mode)"""
    bl_idname = 'mixxer.strip_refresh'
    bl_label = 'Refresh Camera Previews'

    def execute(self, context):
        from . import camstrip
        if not camstrip.refresh(context.scene):
            self.report({'WARNING'}, 'Import a song first')
            return {'CANCELLED'}
        return {'FINISHED'}


class MIXXER_OT_cam_lane(bpy.types.Operator):
    """How tall the Studio's camera tracks are"""
    bl_idname = 'mixxer.cam_lane'
    bl_label = 'Camera Track Size'
    size: StringProperty(default='', options={'SKIP_SAVE'})

    def execute(self, context):
        st = context.scene.mixxer_shots
        keys = [k for k in SCM.LANE_H]
        st.lane_size = self.size if self.size in SCM.LANE_H else keys[(keys.index(st.lane_size) + 1) % len(keys)]
        from . import audioview
        audioview.tag_scopes()
        return {'FINISHED'}


# ====================================================================================== menus
def _target(context):
    """The selected camera's uid."""
    return int(context.scene.get('mx_sel_shot', -1))


class MIXXER_MT_shot_section(bpy.types.Menu):
    """A camera (the Studio's Camera track)"""
    bl_label = 'Camera'
    bl_idname = 'MIXXER_MT_shot_section'

    def draw(self, context):
        from . import logicui
        logicui.SEEN['shot_section'] = time.time()
        L = self.layout
        sc = context.scene
        uid = _target(context)
        i, it = SCM.by_uid(sc, uid)
        if it is None:
            L.label(text='No camera')
            return
        sel = SCM.selection(sc)
        L.label(text='%s: %s' % (cam_title(sc, it, line=True), SCM.clip_name(it)), icon='VIEW_CAMERA')
        if len(sel) > 1:
            L.operator('mixxer.cam_remove', text='Remove the %d Selected Cameras' % len(sel), icon='X').selected = True
            L.operator('mixxer.cam_group_lines', text='Group Their Lines', icon='NEWFOLDER')
            L.separator()
        L.operator('mixxer.shot_browse', text='Shot Library (moving previews)...', icon='RENDER_ANIMATION').uid = uid
        if it.empty:
            op = L.operator('mixxer.cam_empty', text='Select the Empty Camera (move it in the 3D view)',
                            icon='RESTRICT_SELECT_OFF')
            op.action, op.uid = 'SELECT', uid
            op = L.operator('mixxer.cam_empty', text='Fly It From the Monitor', icon='VIEW_CAMERA')
            op.action, op.uid = 'LOCK', uid
            L.separator()
            L.menu('MIXXER_MT_cam_length', text='Length: %s' % _len_text(it.b1 - it.b0), icon='ARROW_LEFTRIGHT')
            L.operator('mixxer.cam_split', text='Split at the Playhead', icon='SNAP_MIDPOINT').uid = uid
            L.operator('mixxer.cam_remove', text='Remove', icon='X').uid = uid
            return
        bpm = SCM.is_bpm(it)
        if bpm:
            L.operator('mixxer.cam_swap', text='Another BPM Camera (Shift-click)', icon='FILE_REFRESH').uid = uid
            L.operator('mixxer.bpm_shot', text='Make It a Machine Shot', icon='CAMERA_DATA').uid = uid
        else:
            L.operator('mixxer.cam_swap', text='Another Shot (Shift-click)', icon='FILE_REFRESH').uid = uid
        op = L.operator('mixxer.cam_empty', text='Make It an Empty Camera (no keys)', icon='OUTLINER_OB_CAMERA')
        op.action, op.uid = 'MAKE', uid
        L.separator()
        if bpm:
            for c in SCM.bpm_pool(sc, it.bpmcam)[:6]:
                op = L.operator('mixxer.bpm_set', text=BC.label(c), icon='CHECKMARK' if it.bpmcam == c else 'DOT')
                op.uid, op.code = uid, c
            L.menu('MIXXER_MT_bpm_cams', text='All BPM Cameras', icon=BPM_ICON)
            L.menu('MIXXER_MT_shot_categories', text='Machine Shots', icon='ASSET_MANAGER')
        else:
            for c in SCM.shot_pool(sc, it.b0)[:6]:
                op = L.operator('mixxer.shot_set', text=shot_label(c),
                                icon='CHECKMARK' if it.shot == c and not it.drum else 'DOT')
                op.uid, op.code = uid, c
            L.menu('MIXXER_MT_shot_categories', text='All Shots', icon='ASSET_MANAGER')
            L.menu('MIXXER_MT_bpm_cams', text='BPM Cameras', icon=BPM_ICON)
            L.menu('MIXXER_MT_shot_drum', text='Drum Cam: %s' % (DC.PRESET_NAMES.get(it.drum_preset, '') if it.drum
                                                                 else 'Off'), icon='SEQ_HISTOGRAM')
        L.separator()
        if it.drum:
            L.menu('MIXXER_MT_drum_every', text='Change Every From Here', icon='KEYFRAME_HLT')
            back = BC.label(it.bpmcam) if BC.shot(it.bpmcam) is not None else shot_label(it.shot) if it.shot else \
                'Mixxer\'s Camera'
            op = L.operator('mixxer.drum_set', text='Back to a Shot: %s' % back, icon='LOOP_BACK')
            op.uid, op.preset = uid, ''
        elif bpm:
            L.prop(it, 'energy', slider=True)
            op = L.operator('mixxer.shot_bars', text='Mirror (the other way round)',
                            icon='CHECKBOX_HLT' if it.mirror else 'CHECKBOX_DEHLT')
            op.uid, op.mirror = uid, True
        elif it.shot:
            for lab, f in (('×2  Twice as Fast', 2.0), ('½  Half as Fast', 0.5)):
                op = L.operator('mixxer.cam_speed', text=lab, icon='TIME')
                op.uid, op.f = uid, f
            L.menu('MIXXER_MT_shot_bars', text='Bars per Lap: %s' % lap_text(sc, it), icon='TIME')
            op = L.operator('mixxer.shot_bars', text='Mirror (the other way round)',
                            icon='CHECKBOX_HLT' if it.mirror else 'CHECKBOX_DEHLT')
            op.uid, op.mirror = uid, True
        L.menu('MIXXER_MT_shot_lights', text='Beat Lights: %s' % dict((k, v) for k, v, _ in BL.PATTERNS)
               .get(it.lights, it.lights), icon='LIGHT_AREA')
        if it.lights != 'OFF':
            L.menu('MIXXER_MT_shot_trigger', text='Trigger: %s' % BL.TRIG.get(it.trigger, ('', '?'))[1],
                   icon='KEYTYPE_KEYFRAME_VEC')
        L.separator()
        L.menu('MIXXER_MT_cam_length', text='Length: %s' % _len_text(it.b1 - it.b0), icon='ARROW_LEFTRIGHT')
        L.operator('mixxer.cam_split', text='Split at the Playhead', icon='SNAP_MIDPOINT').uid = uid
        L.operator('mixxer.cam_remove', text='Remove', icon='X').uid = uid
        L.separator()
        L.operator('mixxer.shots_auto', text='Auto Shots', icon='SHADERFX')
        _auto_kind_item(L, sc)
        L.menu('MIXXER_MT_drum_all', text='Drum Cam for Every Section', icon='SEQ_HISTOGRAM')
        L.separator()
        L.menu('MIXXER_MT_cam_track', text='Cameras', icon='SEQUENCE')


AUTO_KINDS = (('MACHINE', 'Machine Shots'), ('BPM', 'BPM Cameras'), ('BOTH', 'Both in Turn'),
              ('EDUARD', 'Eduard Timing'))


def _auto_kind_item(L, sc):
    """'Auto Shots With: Machine Shots' (a menu: Auto Shots with Machine Shots, BPM Cameras or both)."""
    st = getattr(sc, 'mixxer_shots', None)
    if st is not None:
        L.menu('MIXXER_MT_auto_kind', text='Auto Shots With: %s' % dict(AUTO_KINDS).get(st.auto_kind, ''),
               icon='SHADERFX')


class MIXXER_MT_auto_kind(bpy.types.Menu):
    """Auto Shots with Machine Shots, BPM Cameras or both in turn (it remembers the choice)"""
    bl_label = 'Auto Shots With'
    bl_idname = 'MIXXER_MT_auto_kind'

    def draw(self, context):
        st = context.scene.mixxer_shots
        for k, lab in AUTO_KINDS:
            op = self.layout.operator('mixxer.shots_auto', text='Auto Shots: %s' % lab,
                                      icon='CHECKMARK' if st.auto_kind == k else 'NONE')
            op.kind = k


class MIXXER_MT_cam_gap(bpy.types.Menu):
    """Empty space on a camera line"""
    bl_label = 'Camera Line'
    bl_idname = 'MIXXER_MT_cam_gap'

    def draw(self, context):
        from . import logicui
        logicui.SEEN['cam_gap'] = time.time()
        L = self.layout
        sc = context.scene
        b = logicui.MENU.get('cam_bar')
        line = logicui.MENU.get('cam_line') or -1
        if b is not None:
            B, e, _c = SCM.add_range(sc, b, line=line if line > 0 else None)
            op = L.operator('mixxer.cam_add', text='New Camera Here (%s)' % SCM.block_label_bars(B, e), icon='ADD')
            op.bar, op.line = b, line
            op = L.operator('mixxer.cam_add', text='Empty Camera Here (no keys)', icon='OUTLINER_OB_CAMERA')
            op.bar, op.line, op.empty = b, line, True
        op = L.operator('mixxer.cam_add', text='New Camera at the Playhead', icon='ADD')
        op.line = line
        if line > 0:
            L.separator()
            op = L.operator('mixxer.cam_line_edit', text='Select the Line\'s Cameras', icon='RESTRICT_SELECT_OFF')
            op.action, op.line = 'SELECT', line
            L.menu('MIXXER_MT_cam_line', text='Line', icon='SEQUENCE')
        L.separator()
        L.operator('mixxer.shots_auto', text='Auto Shots', icon='SHADERFX')
        _auto_kind_item(L, sc)
        L.menu('MIXXER_MT_drum_all', text='Drum Cam for Every Section', icon='SEQ_HISTOGRAM')
        L.separator()
        L.menu('MIXXER_MT_cam_track', text='Cameras', icon='SEQUENCE')


class MIXXER_MT_shot_categories(bpy.types.Menu):
    bl_label = 'All Shots'
    bl_idname = 'MIXXER_MT_shot_categories'

    def draw(self, context):
        for key, lab, _d in categories():
            self.layout.menu('MIXXER_MT_shot_cat_%s' % key, text=lab)


def _cat_menu(key, title):
    def draw(self, context):
        uid = _target(context)
        it = SCM.by_uid(context.scene, uid)[1]
        L = self.layout
        L.column_flow(columns=1)
        for s in library()['shots']:
            if s['cat'] != key:
                continue
            op = L.operator('mixxer.shot_set', text='%s  %s' % (s['code'], s['title']),
                            icon='CHECKMARK' if it is not None and it.shot == s['code'] else 'NONE')
            op.uid, op.code = uid, s['code']
    return type('MIXXER_MT_shot_cat_%s' % key, (bpy.types.Menu,),
                {'bl_label': title, 'bl_idname': 'MIXXER_MT_shot_cat_%s' % key, 'draw': draw})


class MIXXER_MT_bpm_cams(bpy.types.Menu):
    """The BPM Cameras by group"""
    bl_label = 'BPM Cameras'
    bl_idname = 'MIXXER_MT_bpm_cams'

    def draw(self, context):
        from . import shotlib
        L = self.layout
        for key, lab, _d in BC.GROUPS:
            if key == 'ALL':
                continue
            if key == 'FAV' and not shotlib.bpm_favourites():
                continue
            L.menu('MIXXER_MT_bpm_group_%s' % key, text=lab, icon='SOLO_ON' if key == 'FAV' else 'NONE')
        if not SCM.cycles(context.scene):
            L.separator()
            L.label(text='Fisheye: renders in Cycles only', icon='INFO')


def _bpm_menu(key, title):
    def draw(self, context):
        from . import shotlib
        sc = context.scene
        uid = _target(context)
        it = SCM.by_uid(sc, uid)[1]
        L = self.layout
        for e in BC.entries(key, shotlib.bpm_favourites()):
            c = e['code']
            row = L.row()
            row.enabled = SCM.bpm_usable(sc, c)
            op = row.operator('mixxer.bpm_set', text=BC.label(c) + ('' if row.enabled else '  (Cycles only)'),
                              icon='CHECKMARK' if SCM.is_bpm(it) and it.bpmcam == c else 'NONE')
            op.uid, op.code = uid, c
    return type('MIXXER_MT_bpm_group_%s' % key, (bpy.types.Menu,),
                {'bl_label': title, 'bl_idname': 'MIXXER_MT_bpm_group_%s' % key, 'draw': draw})


class MIXXER_MT_shot_bars(bpy.types.Menu):
    """Bars per lap: Auto, or a length in half bars (×2 / ½ on the camera, or drag its loop handle in the Studio's
    Camera track)"""
    bl_label = 'Bars per Lap'
    bl_idname = 'MIXXER_MT_shot_bars'

    def draw(self, context):
        row = getattr(context, 'mx_shot_row', None)
        uid = row.uid if row is not None else _target(context)
        it = SCM.by_uid(context.scene, uid)[1]
        for k in LAP_CHOICES:
            on = it is not None and ((k == 'AUTO' and it.lap_auto) or
                                     (k != 'AUTO' and not it.lap_auto and abs(it.lap - float(k)) < 1e-6))
            op = self.layout.operator('mixxer.shot_bars', text='Auto (its own speed)' if k == 'AUTO' else
                                      SCM.fmt_bars(float(k)), icon='CHECKMARK' if on else 'NONE')
            op.uid, op.bars = uid, k
        self.layout.separator()
        self.layout.label(text='Studio: ×2 / ½ on the camera, or drag its loop handle', icon='INFO')


class MIXXER_MT_shot_drum(bpy.types.Menu):
    """Drum Cam on this camera"""
    bl_label = 'Drum Cam'
    bl_idname = 'MIXXER_MT_shot_drum'

    def draw(self, context):
        uid = _target(context)
        it = SCM.by_uid(context.scene, uid)[1]
        L = self.layout
        for k, lab, desc in DC.PRESETS:
            op = L.operator('mixxer.drum_set', text=lab,
                            icon='CHECKMARK' if it is not None and it.drum and it.drum_preset == k else 'NONE')
            op.uid, op.preset = uid, k
        L.separator()
        op = L.operator('mixxer.drum_set', text='Off', icon='CHECKMARK' if it is not None and not it.drum else 'NONE')
        op.uid, op.preset = uid, ''


class MIXXER_MT_drum_all(bpy.types.Menu):
    """Drum Cam on every section"""
    bl_label = 'Drum Cam for Every Section'
    bl_idname = 'MIXXER_MT_drum_all'

    def draw(self, context):
        L = self.layout
        for k, lab, desc in DC.PRESETS:
            op = L.operator('mixxer.drum_set', text=lab)
            op.preset, op.every = k, True
        st = getattr(context.scene, 'mixxer_shots', None)
        if st is not None:
            L.separator()
            L.prop(st, 'drum_every')
            L.prop(st, 'drum_fit')


class MIXXER_MT_drum_every(bpy.types.Menu):
    """Drum Cam's Change Every from the bar under the playhead on"""
    bl_label = 'Change Every From Here'
    bl_idname = 'MIXXER_MT_drum_every'

    def draw(self, context):
        L = self.layout
        sc = context.scene
        f = SCM.bar_frame(sc)
        now = SCM.every_fn(sc)(max(0.0, (f - SCM.transport.start_frame(sc)) / SCM.transport.fps(sc)))
        for k, lab, desc, n in DC.EVERY:
            op = L.operator('mixxer.drum_every', text=lab, icon='CHECKMARK' if n == now else 'NONE')
            op.value = k
        L.separator()
        keyed = any(abs(fr - f) < 0.5 for fr, _v in SCM.every_keys(sc))
        if keyed:
            L.operator('mixxer.drum_every', text='Remove the Key on This Bar', icon='KEY_DEHLT').remove = True
        if SCM.every_keys(sc):
            L.operator('mixxer.drum_every', text='Remove Every Key', icon='X').clear = True


class MIXXER_MT_cam_track(bpy.types.Menu):
    """The Studio's Cameras track"""
    bl_label = 'Cameras'
    bl_idname = 'MIXXER_MT_cam_track'

    def draw(self, context):
        from . import logicui
        logicui.SEEN['cam_track'] = time.time()
        L = self.layout
        sc = context.scene
        st = sc.mixxer_shots
        b = logicui.MENU.get('cam_bar')
        if b is not None:
            op = L.operator('mixxer.cam_add', text='New Camera Here (a line of its own)', icon='ADD')
            op.bar = b
        L.operator('mixxer.cam_add', text='New Camera at the Playhead', icon='ADD')
        L.operator('mixxer.cam_add', text='Empty Camera at the Playhead (no keys)',
                   icon='OUTLINER_OB_CAMERA').empty = True
        op = L.operator('mixxer.cam_line_edit', text='New Camera Line', icon='SEQUENCE')
        op.action = 'NEW'
        L.operator('mixxer.cam_group_lines', text='Group Selected Lines (Command-G)', icon='NEWFOLDER')
        L.prop(st, 'cams_open', text='Show the Camera Lines')
        L.separator()
        L.operator('mixxer.shots_auto', text='Auto Shots', icon='SHADERFX')
        _auto_kind_item(L, sc)
        L.menu('MIXXER_MT_drum_all', text='Drum Cam for Every Section', icon='SEQ_HISTOGRAM')
        L.separator()
        for k, lab in (('COMPACT', 'Compact'), ('FILM', 'Filmstrip'), ('LARGE', 'Large Filmstrip')):
            L.operator('mixxer.cam_lane', text=lab, icon='CHECKMARK' if st.lane_size == k else 'NONE').size = k
        L.operator('mixxer.strip_refresh', text='Refresh Camera Previews', icon='FILE_REFRESH')
        L.separator()
        L.operator('mixxer.shots_clear', text='Remove Every Camera', icon='X')


class MIXXER_MT_cam_line(bpy.types.Menu):
    """A camera line (its header)"""
    bl_label = 'Camera Line'
    bl_idname = 'MIXXER_MT_cam_line'

    def draw(self, context):
        from . import logicui
        logicui.SEEN['cam_line'] = time.time()
        L = self.layout
        sc = context.scene
        u = int(logicui.MENU.get('cam_line') or -1)
        i, ln = SCM.line_by_uid(sc, u)
        if ln is None:
            L.label(text='No line')
            return
        L.label(text=ln.name, icon='SEQUENCE')
        for act, lab, ic in (('ADD', 'New Camera at the Playhead', 'ADD'),
                             ('EMPTY', 'Empty Camera at the Playhead', 'OUTLINER_OB_CAMERA'),
                             ('SELECT', 'Select Its Cameras', 'RESTRICT_SELECT_OFF'),
                             ('RENAME', 'Rename...', 'GREASEPENCIL'),
                             ('MUTE', 'Unmute' if ln.mute else 'Mute', 'HIDE_ON' if ln.mute else 'HIDE_OFF')):
            op = L.operator('mixxer.cam_line_edit', text=lab, icon=ic)
            op.action, op.line = act, u
        L.separator()
        n = len(SCM.line_selection(sc))
        L.operator('mixxer.cam_group_lines', text='Group the %d Selected Lines' % n if n > 1 else
                   'Group This Line', icon='NEWFOLDER')
        L.menu('MIXXER_MT_cam_to_group', text='Move to Group', icon='FILE_FOLDER')
        if ln.group:
            op = L.operator('mixxer.cam_line_edit', text='Out of Its Group', icon='X')
            op.action, op.line = 'UNGROUP', u
        for act, lab, ic in (('UP', 'Move Up', 'TRIA_UP'), ('DOWN', 'Move Down', 'TRIA_DOWN')):
            op = L.operator('mixxer.cam_line_edit', text=lab, icon=ic)
            op.action, op.line = act, u
        L.separator()
        op = L.operator('mixxer.cam_line_edit', text='Delete the Line and Its Cameras', icon='TRASH')
        op.action, op.line = 'DELETE', u


class MIXXER_MT_cam_to_group(bpy.types.Menu):
    bl_label = 'Move to Group'
    bl_idname = 'MIXXER_MT_cam_to_group'

    def draw(self, context):
        from . import logicui
        L = self.layout
        sc = context.scene
        u = int(logicui.MENU.get('cam_line') or -1)
        ln = SCM.line_by_uid(sc, u)[1]
        for g in sc.mixxer_shots.groups:
            op = L.operator('mixxer.cam_line_to_group', text=g.name,
                            icon='CHECKMARK' if ln is not None and ln.group == g.uid else 'FILE_FOLDER')
            op.line, op.group = u, g.uid
        if not len(sc.mixxer_shots.groups):
            L.label(text='No groups yet: Group This Line makes one')
        L.separator()
        op = L.operator('mixxer.cam_line_to_group', text='No Group', icon='X')
        op.line, op.group = u, 0


class MIXXER_MT_cam_group(bpy.types.Menu):
    """A group of camera lines (its header)"""
    bl_label = 'Camera Group'
    bl_idname = 'MIXXER_MT_cam_group'

    def draw(self, context):
        from . import logicui
        logicui.SEEN['cam_group'] = time.time()
        L = self.layout
        sc = context.scene
        u = int(logicui.MENU.get('cam_group') or -1)
        g = SCM.group_by_uid(sc, u)[1]
        if g is None:
            L.label(text='No group')
            return
        L.label(text='%s  ·  %d lines' % (g.name, len(SCM.group_lines(sc, u))), icon='FILE_FOLDER')
        for act, lab, ic in (('TOGGLE', 'Close' if g.open else 'Open', 'DISCLOSURE_TRI_DOWN' if g.open else
                              'DISCLOSURE_TRI_RIGHT'),
                             ('MUTE', 'Unmute' if g.mute else 'Mute', 'HIDE_ON' if g.mute else 'HIDE_OFF'),
                             ('RENAME', 'Rename...', 'GREASEPENCIL'),
                             ('SELECT', 'Select Its Cameras', 'RESTRICT_SELECT_OFF'),
                             ('NEW_LINE', 'New Line in It', 'SEQUENCE'),
                             ('UNGROUP', 'Ungroup (the lines stay)', 'X'),
                             ('DELETE', 'Delete With Its Cameras', 'TRASH')):
            op = L.operator('mixxer.cam_group_edit', text=lab, icon=ic)
            op.action, op.group = act, u


class MIXXER_MT_shot_lights(bpy.types.Menu):
    bl_label = 'Beat Lights'
    bl_idname = 'MIXXER_MT_shot_lights'

    def draw(self, context):
        uid = _target(context)
        it = SCM.by_uid(context.scene, uid)[1]
        for k, lab, desc in BL.PATTERNS:
            op = self.layout.operator('mixxer.shot_lights', text=lab,
                                      icon='CHECKMARK' if it is not None and it.lights == k else 'NONE')
            op.uid, op.pattern = uid, k


class MIXXER_MT_shot_trigger(bpy.types.Menu):
    bl_label = 'Trigger'
    bl_idname = 'MIXXER_MT_shot_trigger'

    def draw(self, context):
        uid = _target(context)
        it = SCM.by_uid(context.scene, uid)[1]
        L = self.layout
        for k, lab, desc, kind, ch in BL.TRIGGERS:
            if kind == 'HITS' and ch and not _has_channel(context.scene, ch):
                continue
            op = L.operator('mixxer.shot_lights', text=lab,
                            icon='CHECKMARK' if it is not None and it.trigger == k else 'NONE')
            op.uid, op.trigger = uid, k


def _has_channel(sc, ch):
    from . import bake
    return ch in ((bake.song_cached(sc) or {}).get('channels') or {})


# ====================================================================================== panels
class MIXXER_PT_shot_library(bpy.types.Panel):
    """The Machine Shots library for one camera (a popup)"""
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'HEADER'
    bl_label = 'Machine Shots'
    bl_ui_units_x = 30

    def draw(self, context):
        from . import logicui
        logicui.SEEN['shot_library'] = time.time()
        draw_library(self.layout, context, columns=4)


class MIXXER_PT_shots_popover(bpy.types.Panel):
    """Section cameras and beat lights (the 3D view header's popover)"""
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'HEADER'
    bl_label = 'Section Cameras'
    bl_ui_units_x = 22

    def draw(self, context):
        if hasattr(context.scene, 'mixxer_shots'):
            draw_panel(self.layout, context)


def header(self, context):
    """In the 3D view's header: the section cameras' popover."""
    sc = context.scene
    if not sc.get('mixxer_song') or not hasattr(sc, 'mixxer_shots'):
        return
    on = any(it.shot or it.drum or it.empty or it.bpmcam for it in sc.mixxer_shots.blocks)
    self.layout.popover('MIXXER_PT_shots_popover', text='Shots', icon='VIEW_CAMERA' if on else 'CAMERA_DATA')


CAT_MENUS = [_cat_menu(k, lab) for k, lab, _d in categories()]
BPM_MENUS = [_bpm_menu(k, lab) for k, lab, _d in BC.GROUPS if k != 'ALL']
CLASSES = [MixxerShotUI, MIXXER_OT_shot_fav, MIXXER_OT_bpm_fav, MIXXER_OT_bpm_set, MIXXER_OT_bpm_shot,
           MIXXER_MT_bpm_cams, MIXXER_MT_auto_kind, MIXXER_OT_shot_set, MIXXER_OT_shot_browse, MIXXER_OT_shot_page, MIXXER_OT_shots_auto,
           MIXXER_OT_shots_clear, MIXXER_OT_shots_fit, MIXXER_OT_shot_lights, MIXXER_OT_shot_bars,
           MIXXER_OT_drum_set, MIXXER_OT_drum_every, MIXXER_OT_cam_add, MIXXER_OT_cam_remove, MIXXER_OT_cam_swap,
           MIXXER_OT_cam_speed, MIXXER_OT_cam_nudge, MIXXER_OT_cam_split, MIXXER_OT_cam_length, MIXXER_MT_cam_length,
           MIXXER_OT_cam_line_edit,
           MIXXER_OT_cam_group_edit, MIXXER_OT_cam_group_lines, MIXXER_OT_cam_line_to_group, MIXXER_OT_cam_empty,
           MIXXER_OT_strip_refresh,
           MIXXER_OT_cam_lane, MIXXER_MT_shot_section, MIXXER_MT_cam_gap, MIXXER_MT_cam_line, MIXXER_MT_cam_to_group,
           MIXXER_MT_cam_group, MIXXER_MT_shot_categories,
           MIXXER_MT_shot_bars, MIXXER_MT_shot_drum, MIXXER_MT_drum_all, MIXXER_MT_drum_every, MIXXER_MT_cam_track,
           MIXXER_MT_shot_lights, MIXXER_MT_shot_trigger, MIXXER_PT_shot_library, MIXXER_PT_shots_popover] + \
    CAT_MENUS + BPM_MENUS


def register():
    import bpy.utils.previews
    SCM.register()
    from . import camstrip, shotlib
    camstrip.register()
    shotlib.register()
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.WindowManager.mixxer_shot_ui = bpy.props.PointerProperty(type=MixxerShotUI)
    pc = bpy.utils.previews.new()
    _P.update(coll=pc, frames={}, order=[], want=set(), tick=0, timer=False)
    blank = pc.new('_blank')
    blank.image_size = (16, 9)
    blank.image_pixels_float.foreach_set([0.06, 0.06, 0.065, 1.0] * (16 * 9))
    _P['blank'] = blank.icon_id
    try:
        bpy.types.VIEW3D_HT_header.append(header)
    except Exception as e:
        print('Mixxer shots header:', e)


def unregister():
    import bpy.utils.previews
    try:
        bpy.types.VIEW3D_HT_header.remove(header)
    except Exception:
        pass
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    _P['timer'] = False
    if _P['coll'] is not None:
        bpy.utils.previews.remove(_P['coll'])
        _P['coll'] = None
    _P['frames'].clear()
    _P['order'].clear()
    _P['want'].clear()
    try:
        del bpy.types.WindowManager.mixxer_shot_ui
    except Exception:
        pass
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
    from . import camstrip, shotlib
    shotlib.unregister()
    camstrip.unregister()
    SCM.unregister()
