"""Mixxer's panels and the drop-zone overlay.

The same panels appear in two places: the Properties editor's Mixxer tab (the music icon at the top of its tab
column, see props_tab.py) and the 3D Viewport sidebar (Sidebar > Mixxer), where an icon strip picks a section
like the Properties editor's tabs do. In the Studio workspace the Properties tab shows the Studio panels."""
import os

import bpy

from . import (bake, extras_ui, gallery, jobs, logicui, paths, presets, shots_ui, songfeel, songnotes, stems_ui,
               studio, tempo_ui, transport)
from .viz import envs, layers, materials, modulate, scene as stage

CAT = 'Mixxer'


def _song(scene):
    return bake.song_cached(scene)


def _wrap(layout, text, width=44, icon='NONE'):
    words, line, first = text.split(), '', True
    col = layout.column(align=True)
    for w in words:
        if len(line) + len(w) + 1 > width:
            col.label(text=line, icon=icon if first else 'BLANK1')
            first, line = False, w
        else:
            line = (line + ' ' + w).strip()
    if line:
        col.label(text=line, icon=icon if first else 'BLANK1')


def _fmt_t(s):
    return '%d:%04.1f' % (int(s // 60), s % 60)


_BUILD = {}


def _newest_source():
    """When the newest of Mixxer's source files on disk was written (seconds; 0: none found)."""
    t = 0.0
    for root, dirs, files in os.walk(os.path.dirname(os.path.abspath(__file__))):
        dirs[:] = [d for d in dirs if d != '__pycache__']
        for f in files:
            if f.endswith('.py'):
                try:
                    t = max(t, os.path.getmtime(os.path.join(root, f)))
                except OSError:
                    pass
    return t


_RUNNING = _newest_source()      # the build this Mixxer started with (its files as they were when it loaded them)


def _fmt_build(t):
    import time
    return time.strftime('%b %d %H:%M', time.localtime(t)) if t else '?'


def build_label():
    """'Mixxer build Oct 13 05:40': when the newest source file of the running Mixxer was written (the app copies
    them as they are), so it is easy to tell which build is running."""
    return 'Mixxer build ' + _fmt_build(_RUNNING)


def newer_build():
    """'Oct 18 19:05' when the Mixxer on disk is newer than the one running (it was updated while it was open: quit
    and reopen it to use the new one), else None. Looks at the files at most every 15 seconds."""
    import time
    now = time.time()
    if now - _BUILD.get('at', 0.0) > 15.0:
        _BUILD['at'] = now
        _BUILD['disk'] = _newest_source()
    d = _BUILD.get('disk', 0.0)
    return _fmt_build(d) if _RUNNING and d > _RUNNING + 2.0 else None


UPDATE_TEXT = 'Mixxer was updated: quit Mixxer and open it again to use the new version'


def draw_update_note(layout):
    """A red note while a newer Mixxer waits on disk (the app was rebuilt while open)."""
    nb = newer_build()
    if not nb:
        return
    box = layout.box()
    box.alert = True
    box.label(text='Mixxer was updated (build %s)' % nb, icon='ERROR')
    box.label(text='Quit Mixxer and open it again to use it', icon='BLANK1')


SECTIONS = [('SONG', 'Song', 'Import, play and what Mixxer found in the song', 'SOUND'),
            ('LOOK', 'Look', 'Looks, accent colour and environment', 'SHADING_RENDERED'),
            ('LAYERS', 'Visualizers', 'The visualizer layers, their sliders and what drives them', 'GEOMETRY_NODES'),
            ('LIGHT', 'Light & Post', 'Fog, floor, lights and the post grade', 'LIGHT'),
            ('CAMERA', 'Camera', 'The beat camera', 'CAMERA_DATA'),
            ('STUDIO', 'Studio', 'Stems, hit detection, tempo and sections', 'NLA'),
            ('ALL', 'All', 'Every Mixxer panel', 'COLLAPSEMENU')]


def _redraw_sidebars(self, context):
    wm = context.window_manager
    for w in (wm.windows if wm else []):
        for a in w.screen.areas:
            if a.type == 'VIEW_3D':
                a.tag_redraw()


class MixxerUI(bpy.types.PropertyGroup):
    section: bpy.props.EnumProperty(name='Section', items=[(k, l, d, i, n) for n, (k, l, d, i) in enumerate(SECTIONS)],
                                    default='SONG', update=_redraw_sidebars)
    lib_tab: bpy.props.EnumProperty(name='Library', default='LOOKS', items=[
        ('PRESETS', 'Presets', 'Ready-made scenes by artist: a visualizer, a set, effects, camera and grade in one '
         'click', 'PRESET', 5),
        ('LOOKS', 'Looks', 'Ready-made visualizer looks', 'SHADING_RENDERED', 0),
        ('SETS', 'Sets', 'Environments around the visualizers: dark sets and bright ones', 'WORLD', 1),
        ('COLOR', 'Colour', 'The accent colour', 'COLOR', 2),
        ('VFX', 'Visual FX', 'Ready-made chains of screen effects on the Stereo Out', 'NODE_COMPOSITING', 3),
        ('SCENES', 'Scenes', 'Song Scenes: the arrangement and chord tracks drive the camera and the colours',
         'SEQ_STRIP_META', 4)])


def _in_studio(context):
    ws = context.workspace
    return ws is not None and ws.name.startswith('Studio')


# ------------------------------------------------------------------------------------ panel bodies
def draw_song(self, context):
    sc = context.scene
    st = sc.mixxer
    L = self.layout
    if _in_studio(context):
        # the Studio: the control bar shows the song; here only progress, problems and the last message
        if st.busy:
            col = L.column(align=True)
            col.progress(factor=st.progress, type='BAR', text=(st.status or 'Working...')[:64])
            col.operator('mixxer.cancel', icon='CANCEL')
        elif st.status:
            row = L.row()
            row.alert = bool(st.error)
            row.label(text=st.status if len(st.status) < 90 else st.status[:88] + '…',
                      icon='ERROR' if st.error else 'INFO')
        row = L.row(align=True)
        row.operator('mixxer.import_song', text='Song', icon='FILE_SOUND')
        row.operator('mixxer.import_stems', text='Stems', icon='NLA')
        row.operator('mixxer.open_studio', text='3D View', icon='LOOP_BACK').back = True
        L.label(text=build_label(), icon='BLANK1')
        draw_update_note(L)
        return
    if st.busy:
        col = L.column(align=True)
        col.progress(factor=st.progress, type='BAR', text=(st.status or 'Working...')[:64])
        col.operator('mixxer.cancel', icon='CANCEL')
    elif st.status:
        box = L.box()
        _wrap(box, st.status, icon='ERROR' if st.error else 'INFO')
    row = L.row(align=True)
    row.scale_y = 1.5
    row.operator('mixxer.import_song', text='Import Song', icon='FILE_SOUND')
    row.operator('mixxer.import_stems', text='Import Stems', icon='NLA')
    playing = context.screen.is_animation_playing if context.screen else False
    row.operator('mixxer.play', text='', icon='PAUSE' if playing else 'PLAY')
    row.operator('mixxer.play', text='', icon='REW').from_start = True
    from . import live, output, ssbridge
    if live.active(sc) or (live.L.error and not live.L.running):
        live.draw(L, context)       # (live mode on, or it has something to say: in full)
    if live.active(sc):
        pass                        # live mode: no song to render or plan camera moves over
    elif _song(sc):
        output.draw(L, context)
    elif not st.busy:
        if ssbridge.is_stemsync_scene(sc):
            ssbridge.draw_box(L, context)
        else:
            box = L.box()
            box.label(text='Drop a song or its stems on the viewport', icon='IMPORT')
            box.label(text='Stems from Logic are recognised by name', icon='BLANK1')
    if st.busy:
        pass                        # an install or another job is running: no button that could start a second one
    elif not paths.splitter_installed():
        b = L.box()
        both = not paths.beat_this_installed()      # the button gets Beat This! too, when it is missing
        b.label(text='Splitter and beat tracker not installed' if both else 'Stem splitter not installed', icon='ERROR')
        b.operator('mixxer.install_splitter', icon='IMPORT', text='Install (about %d MB)' % (430 if both else 350))
    elif not paths.beat_this_installed():
        b = L.box()
        b.label(text='Beat This! (neural beats) not installed', icon='INFO')
        b.operator('mixxer.install_beats', icon='IMPORT', text='Install (about 80 MB)')
    if not live.active(sc) and not (live.L.error and not live.L.running):
        # (v55: streaming this Mac's audio is a mode of its own - folded away until it is wanted)
        hdr, body = L.panel('MIXXER_song_live', default_closed=True)
        hdr.label(text='Live Audio from This Mac', icon='PLAY_SOUND')
        if body:
            live.draw(body, context)
    L.label(text=build_label(), icon='BLANK1')
    draw_update_note(L)


def draw_song_options(self, context):
    st = context.scene.mixxer
    col = self.layout.column(align=True)
    col.use_property_split = True
    col.use_property_decorate = False
    col.prop(st, 'auto_split')
    sub = self.layout.column()
    sub.active = st.auto_split
    stems_ui.draw_picker(sub, context)
    col = self.layout.column(align=True)
    col.use_property_split = True
    col.use_property_decorate = False
    col.prop(st, 'auto_look', text='Look')
    col.prop(st, 'fps')
    col.prop(st, 'bpm_hint')
    col.prop(st, 'cache_dir', text='Songs')


def draw_views(self, context):
    from . import audioview
    L = self.layout
    row = L.row(align=True)
    row.scale_y = 1.3
    if _in_studio(context):
        row.operator('mixxer.open_studio', text='Back to Mixxer', icon='LOOP_BACK').back = True
    else:
        row.operator('mixxer.open_studio', text='Open Studio', icon='NLA')
    col = L.column(align=True)
    col.label(text='Open a 2D view in its own window:')
    g = col.grid_flow(columns=2, even_columns=True, align=True)
    for key, label, desc, icon, _ in audioview.MODES:
        g.operator('mixxer.scope_window', text=label, icon=icon).mode = key
    sub = L.column()
    sub.scale_y = 0.8
    sub.label(text='Any area can show one: Editor Type > Audio Scope', icon='INFO')


def draw_track(self, context):
    sc = context.scene
    info = _song(sc)
    L = self.layout
    ld = info.get('loudness', {})
    row = L.row()
    row.label(text=info.get('name', '?'), icon='SOUND')
    row.label(text=_fmt_t(info.get('duration', 0)), icon='PREVIEW_RANGE')
    box = L.box()
    col = box.column(align=True)
    lines = tempo_ui.readout(sc)
    for i, (txt, icon) in enumerate(lines):
        r = col.row()
        r.scale_y = 1.35 if i == 0 else 1.0
        r.label(text=txt, icon=icon)
    if sc.mixxer_tx.lcd_mode != 'CUSTOM':
        col.label(text='%.1f LUFS  ·  LRA %.1f  ·  TP %.1f' % (ld.get('integrated', 0), ld.get('lra', 0),
                                                              ld.get('true_peak_db', 0)), icon='SPEAKER')
    tempo_ui.draw_transport(L, context)


def draw_track_tempo(self, context):
    tempo_ui.draw_tempo(self.layout, context)


def draw_track_meter(self, context):
    tempo_ui.draw_meter(self.layout, context)


def draw_track_tempocheck(self, context):
    from . import tempocheck_ui
    tempocheck_ui.draw(self.layout, context)


def draw_track_feel(self, context):
    songfeel.draw_panel(self.layout, context)


def draw_track_notes(self, context):
    songnotes.draw_panel(self.layout, context)


def draw_track_click(self, context):
    tempo_ui.draw_click_cycle(self.layout, context)


def draw_track_display(self, context):
    transport.draw_display(self.layout, context)


def draw_track_sections(self, context):
    info = _song(context.scene)
    col = self.layout.column(align=True)
    for s in info.get('sections', []):
        lab = s['label'].upper() if s['label'] == 'Drop' else s['label']
        op = col.operator('mixxer.jump', text='%s  %s' % (_fmt_t(s['start']), lab),
                          icon='KEYTYPE_EXTREME_VEC' if s['label'] == 'Drop' else 'DOT', emboss=False)
        op.seconds = s['start']


def draw_track_stems(self, context):
    sc = context.scene
    info = _song(sc)
    L = self.layout
    row = L.row()
    row.label(text='%d source%s' % (len(info.get('sources', [])), '' if len(info.get('sources', [])) == 1 else 's'),
              icon='NLA')
    row.operator('mixxer.reveal', text='', icon='FILE_FOLDER').path = sc.get('mixxer_dir', '')
    col = L.column(align=True)
    for s in info.get('sources', []):
        col.label(text='%s: %s' % (s['label'], s['name'][-34:]), icon='SOUND' if s['role'] == 'MIX' else 'DOT')
    if info.get('mix_is_stem_sum'):
        col.label(text='(mix = sum of the stems)', icon='BLANK1')
    row = L.row(align=True)
    if len(info.get('sources', [])) <= 1:
        row.operator('mixxer.reanalyze', text='Split into stems', icon='MOD_EXPLODE').action = 'SPLIT'
    else:
        row.operator('mixxer.reanalyze', text='Split with the panel\'s model', icon='MOD_EXPLODE').action = 'SPLIT'
        row.operator('mixxer.reanalyze', text='Mix only', icon='SOUND').action = 'NOSPLIT'
    L.separator()
    L.label(text='Stem sets', icon='NLA')
    stems_ui.draw_sets(L, context)


def draw_track_chords(self, context):
    seq = []
    for c in (_song(context.scene).get('chords') or [])[:24]:
        if c['chord'] != 'N' and (not seq or seq[-1] != c['chord']):
            seq.append(c['chord'])
    _wrap(self.layout, '  '.join(seq) or '-')


PAL_ICONS = {'BLOOD': 'COLORSET_01_VEC', 'EMBER': 'COLORSET_02_VEC', 'SICK': 'COLORSET_03_VEC',
             'STEEL': 'COLORSET_04_VEC', 'MOON': 'COLORSET_13_VEC', 'TOXIC': 'COLORSET_06_VEC'}
_PREVIEWS = {'coll': None}


def palette_icon(key):
    """An icon in the accent's own colours (accent, its hot tint in the corner): icon_value for a button."""
    pal = materials.PALETTES.get(key)
    if pal is None:
        return 0
    try:
        import bpy.utils.previews
        if _PREVIEWS['coll'] is None:
            _PREVIEWS['coll'] = bpy.utils.previews.new()
        pc = _PREVIEWS['coll']
        name = 'pal_%s_%s_%s' % (key, pal[0], pal[1])
        if name not in pc:
            p = pc.new(name)
            n = 32
            a, h = materials.lin(pal[0]), materials.lin(pal[1])
            px = []
            for y in range(n):
                for x in range(n):
                    inside = 3 <= x < n - 3 and 3 <= y < n - 3
                    c = (h if x + y > 1.35 * n else a) if inside else (0.0, 0.0, 0.0)
                    px += [c[0], c[1], c[2], 1.0 if inside else 0.0]
            p.icon_size = (n, n)
            p.icon_pixels_float = px
        return pc[name].icon_id
    except Exception as e:
        print('Mixxer: palette icon', e)
        return 0


def free_previews():
    if _PREVIEWS['coll'] is not None:
        try:
            import bpy.utils.previews
            bpy.utils.previews.remove(_PREVIEWS['coll'])
        except Exception:
            pass
        _PREVIEWS['coll'] = None


def draw_presets_panel(self, context):
    """The default presets: ready-made scenes by artist (defaults.py)."""
    # (v55: the paragraph that stood over the gallery is in the README; the pictures say what a preset is)
    gallery.draw_presets(self.layout, context)


def draw_preset_adjust(self, context):
    """v32: the window under the Presets - every colour of the scene as a colour wheel, Hue / Saturation / Glow over
    all of them, the effects and the shape (adjust.py)."""
    from . import adjust
    adjust.draw(self.layout, context)


def draw_look(self, context):
    L = self.layout
    if _song(context.scene):
        from . import suggest
        suggest.draw(L, context)
    gallery.draw_looks(L, context, list_draw=_look_grid)
    presets.draw_presets(L, context)        # (v32: the accent swatches gone - Preset Settings has every colour)


def _look_grid(L, context, columns=2):
    """The Looks by section: Mixxer's own, then the artists' (their techniques, not their scenes)."""
    cur = context.scene.get('mx_look', '')
    groups_ = getattr(layers, 'LOOK_GROUPS', None) or [('', list(layers.LOOKS))]
    for title, keys in groups_:
        keys = [k for k in keys if k in layers.LOOKS]
        if not keys:
            continue
        if title:
            L.label(text=title)
        g = L.grid_flow(row_major=True, columns=columns, even_columns=True, align=True)
        for k in keys:
            label, desc, icon, _ = layers.LOOKS[k]
            g.operator('mixxer.apply_look', text=label, icon=icon, depress=(k == cur)).look = k


def draw_library(self, context):
    """Logic's Library, for the picture: Looks, sets, accent colours, Visual FX presets and Song Scenes, one click
    each."""
    from . import scenes, vfxpresets
    L = self.layout
    wm = context.window_manager
    ui_ = getattr(wm, 'mixxer_ui', None)
    if ui_ is None:
        return
    row = L.row(align=True)
    row.prop(ui_, 'lib_tab', expand=True, icon_only=context.region.width < 330 * context.preferences.system.ui_scale)
    tab = ui_.lib_tab
    sc = context.scene
    if tab == 'PRESETS':
        _wrap(L, 'A whole scene in one click, made from the artists\' own techniques: the visualizer, its set, its '
                 'effects, the accent, the camera, and the artist\'s own light and grade (the house stage goes off '
                 'until you pick another set). Change anything, then save it under My Looks.', icon='INFO')
        gallery.draw_presets(L, context)
        if layers.layer_objects() or sc.get('mx_fxp'):     # (v40: an FX Playlist preset has no Mixxer layers)
            from . import adjust
            L.separator()
            L.label(text='Preset Settings', icon='MODIFIER')
            adjust.draw(L, context)
    elif tab == 'LOOKS':
        from . import suggest
        suggest.draw(L, context, compact=True)
        gallery.draw_looks(L, context, list_draw=_look_grid)
        presets.draw_presets(L, context)
    elif tab == 'SETS':
        from . import ssbridge
        if ssbridge.connected(sc):
            _wrap(L, 'A StemSync scene keeps its own set, lights and camera: the sets are for Mixxer\'s own stage.',
                  icon='INFO')
        _env_grid(L, context)
        c = envs.ctrl()
        if c is not None and c.get('mx_knobs'):
            col = L.column(align=True)
            for k in c['mx_knobs']:
                if k in c.keys():
                    col.prop(c, '["%s"]' % k, text=k.replace('_', ' ').capitalize(), slider=True)
    elif tab == 'COLOR':
        _palette_row(L, context, per_row=5)
        L.operator('mixxer.song_scenes', text='Chord Colours (follow the chord track)', icon='COLOR',
                   depress=scenes.chords_on(sc)).what = 'CHORDS'
    elif tab == 'VFX':
        _wrap(L, 'Screen effects on the Stereo Out, driven by the music (open the Studio mixer to tweak them)',
              icon='INFO')
        vfxpresets.draw_grid(L, context)
    else:
        from . import orbits
        if hasattr(sc, 'mixxer_orbit'):
            orbits.draw(L, context)
        col = L.column(align=True)
        col.operator('mixxer.song_scenes', text='Camera Follows the Arrangement', icon='CAMERA_DATA',
                     depress=scenes.cams_on(sc)).what = 'CAMERA'
        col.operator('mixxer.song_scenes', text='Chord Colours', icon='COLOR',
                     depress=scenes.chords_on(sc)).what = 'CHORDS'
        _wrap(L, 'Camera: a new shot for each section (intro wide, builds push in, the drop orbits close and fast, '
                 'breaks hold still). Chord Colours: the accent follows the chord track. Both are keyframes, so they '
                 'play live, scrub and render.', icon='INFO')


def _env_grid(L, context, columns=2):
    cur = context.scene.get('mx_env', 'VOID')
    for title, keys in envs.GROUPS:
        keys = [k for k in keys if k in envs.ENVS]
        if not keys:
            continue
        L.label(text=title)
        g = L.grid_flow(row_major=True, columns=columns, even_columns=True, align=True)
        for k in keys:
            label, desc, icon, _ = envs.ENVS[k]
            g.operator('mixxer.apply_env', text=label, icon=icon, depress=(k == cur)).env = k


def _palette_row(L, context, per_row=10):
    st = context.scene.mixxer
    row = L.row(align=True)
    row.label(text='Accent')
    for i, k in enumerate(materials.ORDER):
        if i and i % per_row == 0:
            row = L.row(align=True)
            row.label(text='')
        row.operator('mixxer.palette', text='', icon_value=palette_icon(k), depress=st.palette == k).name = k
    sub = row.row(align=True)
    sub.scale_x = 0.7
    sub.prop(st, 'accent_custom', text='')


def draw_env(self, context):
    L = self.layout
    _env_grid(L, context)
    c = envs.ctrl()
    if c is not None and c.get('mx_knobs'):
        col = L.column(align=True)
        col.use_property_split = True
        col.use_property_decorate = False
        for k in c['mx_knobs']:
            if k in c.keys():
                col.prop(c, '["%s"]' % k, text=k.replace('_', ' ').capitalize())
    L.operator('mixxer.frame_env', icon='VIEW_CAMERA')


def draw_layers(self, context):
    sc = context.scene
    st = sc.mixxer
    L = self.layout
    objs = layers.layer_objects()
    box = L.box()
    col = box.column(align=True)
    if not objs:
        col.label(text='No visualizers yet: pick a Look or add one', icon='INFO')
    for i, o in enumerate(objs):
        row = col.row(align=True)
        sel = i == min(st.active_layer, len(objs) - 1)
        op = row.operator('mixxer.select_layer', text=o.name[3:], depress=sel,
                          icon=layers.ICONS.get(o.get('mx_style'), 'DOT'))
        op.index = i
        if modulate.mods(o):
            row.label(text='', icon='SOUND')
        row.prop(o, 'hide_viewport', text='', emboss=False)
        row.prop(o, 'hide_render', text='', emboss=False)
    row = L.row(align=True)
    row.operator_menu_enum('mixxer.add_layer', 'style', text='Add', icon='ADD')
    row.operator('mixxer.duplicate_layer', text='', icon='DUPLICATE')
    row.operator('mixxer.remove_layer', text='', icon='TRASH')
    o = active_layer(context)
    if o is None:
        return
    L.label(text=o.name[3:], icon='MODIFIER')
    wv = bpy.data.objects.get('MX_DATA_Wave')
    if wv is not None and wv.data is not None:
        have = sorted({a.name.split('_')[1] for a in wv.data.attributes if a.name.startswith('wave_')})
        L.label(text='This song has: ' + ', '.join(h.title() for h in have), icon='INFO')


def active_layer(context):
    objs = layers.layer_objects()
    if not objs:
        return None
    return objs[min(context.scene.mixxer.active_layer, len(objs) - 1)]


def _has_layer(context):
    o = active_layer(context)
    return o is not None and layers.viz_mod(o) is not None


def draw_layer_shape(self, context):
    o = active_layer(context)
    m = layers.viz_mod(o)
    if o.get('mx_style') == 'SPLINE':
        from . import logos
        logos.draw(self.layout, context, o)
    elif o.get('mx_style') == 'PYRO':
        _wrap(self.layout, 'Fired by the Trigger\'s hits. Emitters: Object uses the points of any object you pick '
                           '(a logo curve too).', icon='INFO')
    # (v55: 'Show data inputs' is off the panel - a debugging aid; scene.mixxer.show_data still shows them)
    draw_modifier_inputs(self.layout, m, show_data=context.scene.mixxer.show_data)


def draw_layer_balls(self, context):
    """The visualizer as balls (CC Ball Action, live): on / off and its settings."""
    from .viz import balls
    L = self.layout
    o = active_layer(context)
    m = balls.balls_mod(o)
    row = L.row(align=True)
    if m is None:
        op = row.operator('mixxer.kin_viz_balls', text='Turn into Balls', icon='MESH_UVSPHERE')
        op.active = True
        if hasattr(context.scene, 'mixxer_kin'):
            ms = context.scene.mixxer_kin
            r = L.row(align=True)
            r.prop(ms, 'balls_motion', text='')
            r.prop(ms, 'channel', text='')
            r.prop(ms, 'balls_look', expand=True)
        _wrap(L, 'The visualizer as balls on a grid, each in its own colour, bursting, twisting or dropping with '
                 'the music (Kinetic\'s Ball Action, live).', icon='INFO')
        return
    op = row.operator('mixxer.kin_viz_balls', text='Back to the Visualizer', icon='X')
    op.off, op.active = True, True
    draw_modifier_inputs(L, m, show_data=False)


def draw_layer_fx(self, context):
    """Visualizer Effects: Ducky 3D's and CGMatter's audio-reactive techniques stacked on the active visualizer."""
    from .viz import effects
    L = self.layout
    o = active_layer(context)
    if o.get('mx_style') == 'PYRO':
        _wrap(L, 'Pyro & Smoke fires its own effects: the Visualizer Effects are for the other visualizers.',
              icon='INFO')
        return
    mods = effects.fx_mods(o)
    if not mods:
        _wrap(L, 'Stack the artists\' audio-reactive tricks on this visualizer: each moves, lights or copies what it '
                 'makes with the music. They run top to bottom.', icon='INFO')
    for m in mods:
        k = effects.kind_of(m)
        lab, artist, icon, _desc = effects.EFFECTS.get(k, (m.name, '', 'MODIFIER', ''))
        box = L.box()
        row = box.row(align=True)
        row.prop(m, 'show_expanded', text='', emboss=False)      # (its own disclosure triangle, open or shut)
        row.label(text=m.name, icon=icon)
        row.prop(m, 'show_viewport', text='', emboss=False)
        row.prop(m, 'show_render', text='', emboss=False)
        sub = row.row(align=True)
        op = sub.operator('mixxer.layer_fx_move', text='', icon='TRIA_UP')
        op.mod, op.step = m.name, -1
        op = sub.operator('mixxer.layer_fx_move', text='', icon='TRIA_DOWN')
        op.mod, op.step = m.name, 1
        row.operator('mixxer.layer_fx_remove', text='', icon='X').mod = m.name
        if m.show_expanded:
            draw_modifier_inputs(box, m, show_data=False)
    merged = {}
    for artist, keys in effects.GROUPS:                  # (v26's Depth Echoes joins Ducky 3D's five)
        merged.setdefault(artist, []).extend(keys)
    for artist, keys in merged.items():
        L.label(text='Add: ' + artist)
        g = L.grid_flow(row_major=True, columns=2, even_columns=True, align=True)
        for k in keys:
            lab, _a, icon, _d = effects.EFFECTS[k]
            g.operator('mixxer.layer_fx_add', text=lab, icon=icon).kind = k


def draw_layer_mod(self, context):
    L = self.layout
    o = active_layer(context)
    recs = modulate.mods(o)
    if not recs:
        _wrap(L, 'Make any slider follow the music: pick a slider and the channel that drives it.', icon='INFO')
    for r in recs:
        box = L.box()
        row = box.row(align=True)
        row.label(text=modulate.label(r['target']), icon='DRIVER')
        row.operator('mixxer.mod_channel', text=r['ch'], icon='SOUND').id = r['id']
        row.operator('mixxer.mod_remove', text='', icon='X').id = r['id']
        row = box.row(align=True)
        ka, kb = '["mxm_%s_a"]' % r['id'], '["mxm_%s_b"]' % r['id']
        if ka[2:-2] in o.keys():
            row.prop(o, ka, text='Amount')
        if kb[2:-2] in o.keys():
            row.prop(o, kb, text='Base')
    row = L.row(align=True)
    row.operator('mixxer.mod_add', text='Add Reaction', icon='ADD')
    # one-click starters (only with the channels this song has)
    have = set(modulate.channel_items())
    row = L.row(align=True)
    for tgt, ch, lab in (('mat:MX Glow', 'kick', 'Glow ← kick'), ('obj:scale', 'bass', 'Size ← bass'),
                         ('obj:rot_z', 'kick_acc', 'Turn ← kicks')):
        if ch not in have:
            continue
        op = row.operator('mixxer.mod_add', text=lab)
        op.target, op.channel = tgt, ch


def draw_layer_color(self, context):
    L = self.layout
    o = active_layer(context)
    m = layers.viz_mod(o)
    mat = None
    try:
        mat = layers.get_input(m, 'Material')
    except Exception:
        pass
    if mat is None or not mat.node_tree:
        L.label(text='No material')
        return
    from .viz import surfaces
    if o.get('mx_style') != 'PYRO':          # what it is made of: the house metal or an artist's surface
        row = L.row(align=True)
        row.label(text='Surface')
        row.operator_menu_enum('mixxer.layer_surface', 'kind',
                               text=surfaces.LABEL.get(surfaces.kind_of(mat), 'Dark Metal'))
    col = L.column(align=True)
    for nm, lab in (('MX Glow', 'Glow'), ('MX Base Glow', 'Base Glow'), ('MX Gamma', 'Peak Focus'),
                    ('MX Age Fade', 'Trail Fade'), ('MX Roughness', 'Roughness'),
                    ('MX Smoke Density', 'Smoke Density'), ('MX CO2 Glow', 'CO2 Glow'),     # Pyro & Smoke
                    ('MX Accent Tint', 'Fire in the Accent')) + tuple(surfaces.EXTRA_VALUES):
        s = materials.knob(mat, nm)
        if s and materials.knob_live(mat, nm):      # (v55: only the knobs this surface draws with, as Preset Settings)
            col.prop(s, 'default_value', text=lab)
    _colour_rows(L, mat, (('MX Accent', 'Accent'), ('MX Hot', 'Peaks'), ('MX Metal', 'Metal'),
                          ('MX Fire', 'Fire'), ('MX Fire Core', 'Fire Core'), ('MX Smoke', 'Smoke'),
                          ('MX CO2', 'CO2')) + tuple(surfaces.EXTRA_COLORS))
    try:
        lm = layers.get_input(m, 'Logo Material')       # Logo / Spline: the solid logo inside the outline
    except Exception:
        lm = None
    if lm is not None and lm.node_tree:
        L.label(text='Solid Logo', icon='OUTLINER_OB_FONT')
        col = L.column(align=True)
        for nm, lab in (('MX Glow', 'Glow on the Kick'), ('MX Roughness', 'Roughness')):
            s = materials.knob(lm, nm)
            if s and materials.knob_live(lm, nm):
                col.prop(s, 'default_value', text=lab)
        _colour_rows(L, lm, (('MX Metal', 'Metal'), ('MX Accent', 'Glow Colour')))


def _colour_rows(L, mat, items, per_row=3):
    # (v55: a colour is listed when the surface draws with it - materials.knob_live - as in Preset Settings)
    have = [(materials.knob(mat, nm), lab) for nm, lab in items if materials.knob_live(mat, nm)]
    have = [(k, lab) for k, lab in have if k is not None]
    for i in range(0, len(have), per_row):
        row = L.row(align=True)
        for k, lab in have[i:i + per_row]:
            c = row.column(align=True)
            c.label(text=lab)
            c.prop(k, 'default_value', text='')


def draw_layer_place(self, context):
    o = active_layer(context)
    col = self.layout.column(align=True)
    col.prop(o, 'location')
    col.prop(o, 'rotation_euler', text='Rotation')
    col.prop(o, 'scale')


def draw_modifier_inputs(layout, mod, show_data=False):
    """The layer's geometry-node inputs as sliders, grouped by the group's own panels."""
    tree = mod.node_group
    items = list(tree.interface.items_tree)
    panels = [i for i in items if i.item_type == 'PANEL']
    loose = [i for i in items if i.item_type == 'SOCKET' and i.in_out == 'INPUT'
             and not any(i.parent == p for p in panels) and i.socket_type != 'NodeSocketGeometry']
    col = layout.column(align=True)
    for it in loose:
        _draw_input(col, mod, it)
    for p in panels:
        if p.name.startswith('Data') and not show_data:
            continue
        # (v55: a panel holding only a material - a group's Look - drew an empty heading: left out)
        socks = [i for i in items if i.item_type == 'SOCKET' and i.in_out == 'INPUT' and i.parent == p and
                 i.socket_type != 'NodeSocketMaterial' and getattr(mod.properties.inputs, i.identifier, None)
                 is not None]
        if not socks:
            continue
        hdr, body = layout.panel('MIXXER_%s_%s' % (tree.name.replace(' ', '_'), p.name.split(' ')[0]),
                                 default_closed=p.default_closed or p.name in ('Motion',))
        hdr.label(text=p.name)
        if body:
            c = body.column(align=True)
            for it in socks:
                _draw_input(c, mod, it)


def _draw_input(layout, mod, it):
    try:
        slot = getattr(mod.properties.inputs, it.identifier)
    except AttributeError:
        return
    # (v55: an input that counts for nothing as the others are set - a corner's radius while Corners is 0, another
    # mode's settings - is greyed out, as Blender's own modifier panel shows it; it can still be set)
    row = layout.row(align=True)
    try:
        from . import adjust
        row.active = adjust._used(mod, it)
    except Exception:
        pass
    try:
        row.prop(slot, 'value', text=it.name)
    except Exception:
        row.label(text=it.name)
    if it.socket_type in ('NodeSocketObject', 'NodeSocketImage'):      # v37: your own model / picture, from a file
        from . import yours
        yours.draw_extra(layout, mod, it)


def draw_light(self, context):
    sc = context.scene
    L = self.layout
    if bpy.data.objects.get('FX_Fog') is None:
        L.operator('mixxer.build_stage', icon='WORLD')
        return
    fog = bpy.data.objects['FX_Fog']
    if sc.get('mx_rig'):                        # v27: a preset's own light (its artist's rig): the house stage is off
        from .viz import rigs
        box = L.box()
        _wrap(box, "Lit by the preset's own light: %s. The house lights, floor and fog below are off while it is on."
              % rigs.label(), icon='LIGHT')
        col = box.column(align=True)
        for o in [o for o in envs.env_objects() if o.get('mx_rig') and o.type == 'LIGHT']:
            row = col.row(align=True)
            row.prop(o, '["base_W"]', text=o.name[len(rigs.PREFIX):].replace('_', ' '))
            if o.get('channel'):
                row.prop(o, '["react"]', text='React')
        box.operator('mixxer.house_stage', icon='LOOP_BACK')
    col = L.column(align=True)
    col.label(text='Fog', icon='OUTLINER_DATA_VOLUME')
    col.prop(fog, '["base_density"]', text='Density')
    col.prop(fog, '["react"]', text='Bass swell')
    col.prop(fog, 'hide_render', text='Off', toggle=True)
    floor = bpy.data.objects.get('MX_Floor')
    if floor:
        col = L.column(align=True)
        col.label(text='Floor', icon='MESH_PLANE')
        row = col.row(align=True)
        row.prop(floor, 'hide_viewport', text='', toggle=True)
        row.prop(floor, 'hide_render', text='Hidden', toggle=True)
        col.prop(floor, 'location', index=2, text='Height')
        fm = bpy.data.materials.get('MX_Floor_Wet')
        if fm and fm.node_tree.nodes.get('MX Wetness'):
            col.prop(fm.node_tree.nodes['MX Wetness'].outputs[0], 'default_value', text='Mirror (lower = wetter)')
    col = L.column(align=True)
    col.label(text='Lights (dim at rest, full on the hit)', icon='LIGHT_SPOT')
    for n, lab in (('L_Key_Top', 'Key (kick)'), ('L_Rim_Accent_L', 'Rim L (bass)'),
                   ('L_Rim_Accent_R', 'Rim R (bass)'), ('L_Strobe', 'Strobe (snare)'),
                   ('L_Kicker_Cool', 'Kicker')):
        o = bpy.data.objects.get(n)
        if o is None:
            continue
        row = col.row(align=True)
        row.prop(o, '["base_W"]', text=lab)
        if o.get('channel'):
            row.prop(o, '["react"]', text='React')
    w = sc.world
    if w and w.node_tree and w.node_tree.nodes.get('MX Reflections'):
        col.prop(w.node_tree.nodes['MX Reflections'].inputs['Strength'], 'default_value', text='Reflections')
    L.operator('mixxer.build_stage', text='Rebuild stage', icon='FILE_REFRESH')


def draw_post(self, context):
    sc = context.scene
    col = self.layout.column(align=True)
    for nm, lab in (('MX Bloom', 'Bloom'), ('MX Dispersion', 'Lens fringe'), ('MX Vignette', 'Vignette'),
                    ('MX Grain', 'Grain'), ('MX Saturation', 'Saturation')):
        s = stage.post_knob(nm)
        if s is not None:
            col.prop(s, 'default_value', text=lab)
    col = self.layout.column(align=True)
    if 'mx_exposure' in sc.keys():
        col.prop(sc, '["mx_exposure"]', text='Exposure')
        col.prop(sc, '["mx_flash"]', text='Kick flash')
    else:
        col.prop(sc.view_settings, 'exposure')
    col.prop(sc.view_settings, 'look', text='')


def draw_camera(self, context):
    L = self.layout
    ctrl = bpy.data.objects.get('MX_CamCtrl')
    if ctrl is None:
        L.operator('mixxer.build_stage', icon='CAMERA_DATA')
        return
    st = context.scene.mixxer
    L.prop(st, 'cam_mode', expand=True)
    from . import orbits
    if hasattr(context.scene, 'mixxer_orbit'):
        orbits.draw(L, context)
    col = L.column(align=True)
    ob = getattr(context.scene, 'mixxer_orbit', None)
    by_preset = ob is not None and ob.preset != 'LOOK'      # the orbit preset sets these two (greyed, still editable)
    for k, lab in (('radius', 'Distance'), ('height', 'Height'), ('target_z', 'Look at height'),
                   ('lens', 'Lens (mm)'), ('bars_per_orbit', 'Bars per orbit'), ('orbit_range', 'Orbit swing'),
                   ('orbit_offset', 'Angle'), ('orbit_dir', 'Direction'), ('orbit_kick', 'Kick turn'),
                   ('punch', 'Kick punch'), ('drop_zoom', 'Drop zoom'), ('shake', 'Snare shake'), ('drift', 'Drift')):
        if k in ctrl.keys():
            row = col.row(align=True)
            row.active = not (by_preset and k in ('bars_per_orbit', 'orbit_range'))
            if k == 'orbit_kick':                       # (v30: only a full-circle orbit takes the kicks' turn)
                row.active = float(ctrl.get('orbit_range', 0.0)) >= 359.0
            row.prop(ctrl, '["%s"]' % k, text=lab)
    cam = bpy.data.objects.get('CAM_Mixxer')
    if cam:
        row = L.row(align=True)
        row.prop(cam.data.dof, 'use_dof', text='Depth of field', toggle=True)
        sub = row.row(align=True)
        sub.active = cam.data.dof.use_dof
        sub.prop(cam.data.dof, 'aperture_fstop', text='f')


def draw_react(self, context):
    L = self.layout
    ctrl = bpy.data.objects['AUDIO_CTRL']
    info = _song(context.scene) or {}
    meta = info.get('channels', {})
    _wrap(L, 'AUDIO_CTRL holds one keyed property per channel (StemSync format). Gains scale every driver '
             'without re-baking.', icon='INFO')
    col = L.column(align=True)
    for nm in ctrl.get('mx_channels', []):
        g = nm + '_gain'
        if g not in ctrl.keys() or nm in ('beat', 'section'):
            continue
        hits = meta.get(nm, {}).get('hits')
        col.prop(ctrl, '["%s"]' % g, text='%s%s' % (nm, ' (%d hits)' % hits if hits else ''))
    try:
        import stemsync_api  # noqa: F401
        L.label(text='StemSync add-on detected: its tools work here', icon='CHECKMARK')
    except Exception:
        pass


def _wrap_draw(fn):
    def draw(self, context):
        fn(self.layout, context)
    return draw


def _draw_effects(layout, context):
    from . import logicfx
    logicfx.draw_effects_panel(layout, context)


# ------------------------------------------------------------------------------------ panel factory
class Spec:
    """sidebar_all: shown in every sidebar section; props_all: shown in the Properties tab in every workspace."""
    def __init__(self, key, label, section, draw, poll=None, parent=None, closed=False, icon=None, sidebar_all=False,
                 props_all=False):
        self.key, self.label, self.section, self.draw, self.poll = key, label, section, draw, poll
        self.parent, self.closed, self.icon = parent, closed, icon
        self.sidebar_all, self.props_all = sidebar_all, props_all


def _has_song(context):
    """A song is loaded (live mode has none: the panels about a song's file, tempo map and stems stay hidden)."""
    return _song(context.scene) is not None and not context.scene.get('mx_live')


def _has_settings(context):
    """Preset Settings shows while there is something to set: a visualizer, an FX Playlist design (v40), or - v55 - a
    preset that is all set and no visualizer (Cable Throat: adjust.draw gave it its settings, and this still kept
    the panel away; the tour of the window in pictures found it)."""
    sc = context.scene
    if layers.layer_objects() or sc.get('mx_fxp'):
        return True
    from . import defaults
    return sc.get('mx_preset', '') in defaults.PRESETS


SPECS = [
    Spec('song', 'Mixxer', 'SONG', draw_song, icon='SOUND', sidebar_all=True, props_all=True),
    Spec('song_options', 'Import Options', 'SONG', draw_song_options, parent='song', closed=True),
    Spec('song_models', 'Optional Models', 'SONG', _wrap_draw(lambda L, c: extras_ui.draw(L, c)), parent='song',
         closed=True),
    Spec('views', 'Studio & 2D Views', 'SONG', draw_views, icon='IPO_SINE', props_all=True, closed=True),
    Spec('track', 'Track', 'SONG', draw_track, poll=_has_song, icon='TIME', closed=True),
    Spec('track_tempo', 'Tempo', 'SONG', draw_track_tempo, parent='track', closed=True),
    Spec('track_meter', 'Time Signature & Bar 1', 'SONG', draw_track_meter, parent='track', closed=True),
    Spec('track_tempocheck', 'Tempo Check (all songs)', 'SONG', draw_track_tempocheck, parent='track', closed=True),
    Spec('track_feel', 'Feel & Intensity', 'SONG', draw_track_feel, parent='track', closed=True),
    Spec('track_notes', 'Bass Notes', 'SONG', draw_track_notes, parent='track', closed=True),
    Spec('track_click', 'Click', 'SONG', draw_track_click, parent='track', closed=True),
    Spec('track_display', 'Display', 'SONG', draw_track_display, parent='track', closed=True),
    Spec('track_sections', 'Sections', 'SONG', draw_track_sections, parent='track', closed=True),
    Spec('track_stems', 'Stems', 'SONG', draw_track_stems, parent='track', closed=True),
    Spec('track_chords', 'Chords', 'SONG', draw_track_chords, parent='track', closed=True,
         poll=lambda c: bool((_song(c.scene) or {}).get('chords'))),
    Spec('library', 'Library', 'STUDIO', draw_library, icon='ASSET_MANAGER', poll=_has_song, closed=True),
    Spec('presets', 'Presets', 'LOOK', draw_presets_panel, icon='PRESET'),
    Spec('preset_adjust', 'Preset Settings', 'LOOK', draw_preset_adjust, icon='MODIFIER', poll=_has_settings),
    Spec('look', 'Looks', 'LOOK', draw_look, icon='SHADING_RENDERED', closed=True),
    Spec('env', 'Environment', 'LOOK', draw_env, icon='WORLD', closed=True),
    Spec('layers', 'Visualizers', 'LAYERS', draw_layers, icon='GEOMETRY_NODES', closed=True),
    Spec('layer_shape', 'Shape & Motion', 'LAYERS', draw_layer_shape, parent='layers', poll=_has_layer),
    Spec('layer_mod', 'Audio Reactions', 'LAYERS', draw_layer_mod, parent='layers', poll=_has_layer, closed=True),
    Spec('layer_balls', 'Balls (CC Ball Action)', 'LAYERS', draw_layer_balls, parent='layers', poll=_has_layer,
         closed=True),
    Spec('layer_fx', 'Visualizer Effects', 'LAYERS', draw_layer_fx, parent='layers',
         poll=_has_layer, closed=True),
    Spec('layer_color', 'Glow & Colour', 'LAYERS', draw_layer_color, parent='layers', poll=_has_layer),
    Spec('layer_place', 'Placement', 'LAYERS', draw_layer_place, parent='layers', poll=_has_layer, closed=True),
    Spec('light', 'Atmosphere & Light', 'LIGHT', draw_light, icon='LIGHT', closed=True),
    Spec('post', 'Post', 'LIGHT', draw_post, icon='NODE_COMPOSITING', closed=True),
    Spec('camera', 'Camera', 'CAMERA', draw_camera, icon='CAMERA_DATA', closed=True),
    Spec('shots', 'Section Cameras & Beat Lights', 'CAMERA', _wrap_draw(shots_ui.draw_panel), icon='VIEW_CAMERA',
         poll=_has_song, closed=True),          # (v55: closed in the Mixxer tab; the Studio has its own, open)
    Spec('shots_lib', 'Shot Library', 'CAMERA', _wrap_draw(lambda L, c: shots_ui.draw_library(L, c)), parent='shots',
         poll=_has_song, closed=True),
    Spec('effects', 'Effects: Audio FX, Visual FX, SFX', 'FX', _wrap_draw(_draw_effects), poll=_has_song,
         icon='SOUND', closed=True),
    Spec('st_shots', 'Section Cameras & Beat Lights', 'STUDIO', _wrap_draw(shots_ui.draw_panel), icon='VIEW_CAMERA',
         poll=_has_song),
    Spec('st_shots_lib', 'Shot Library', 'STUDIO', _wrap_draw(lambda L, c: shots_ui.draw_library(L, c)),
         parent='st_shots', poll=_has_song, closed=True),
    Spec('st_inspector', 'Inspector', 'STUDIO', _wrap_draw(logicui.draw_inspector), icon='PROPERTIES'),
    Spec('st_sets', 'Stem Sets', 'STUDIO', _wrap_draw(stems_ui.draw_sets), icon='NLA', poll=_has_song),
    Spec('st_stems', 'Stems', 'STUDIO', _wrap_draw(studio.draw_stems), icon='NLA', closed=True),
    Spec('st_detect', 'Hit Detection', 'STUDIO', _wrap_draw(studio.draw_detect), icon='KEYTYPE_KEYFRAME_VEC'),
    Spec('st_grid', 'Tempo & Grid', 'STUDIO', _wrap_draw(studio.draw_grid), icon='TIME'),
    Spec('st_click', 'Click', 'STUDIO', _wrap_draw(tempo_ui.draw_click_cycle), icon='SOUND'),
    Spec('st_sections', 'Sections', 'STUDIO', _wrap_draw(studio.draw_sections), icon='SEQ_STRIP_META'),
    Spec('st_feel', 'Feel & Intensity', 'STUDIO', _wrap_draw(songfeel.draw_panel), icon='SORTTIME', poll=_has_song),
    Spec('react', 'Reactivity (StemSync gains)', 'STUDIO', draw_react, icon='DRIVER', closed=True,
         poll=lambda c: bpy.data.objects.get('AUDIO_CTRL') is not None, props_all=True),
]


class _Base:
    mx_spec = None
    mx_space = 'PROPS'

    @classmethod
    def poll(cls, context):
        sp = cls.mx_spec
        if sp.parent is None:
            if cls.mx_space == 'V3D':
                wm = context.window_manager
                sec = wm.mixxer_ui.section if getattr(wm, 'mixxer_ui', None) else 'ALL'
                if sec != 'ALL' and sec != sp.section and not sp.sidebar_all:
                    return False
            else:
                stud = _in_studio(context)
                if sp.section == 'STUDIO' and not stud and not sp.props_all:
                    return False
                if stud and sp.section not in ('SONG', 'STUDIO') and not sp.props_all:
                    return False
                if stud and sp.key in ('track', 'views'):
                    return False  # the control bar shows / does these; the Studio's own panels edit the rest
        try:
            return sp.poll(context) if sp.poll else True
        except Exception:
            return False

    def draw_header(self, context):
        if self.mx_spec.icon:
            self.layout.label(icon=self.mx_spec.icon)

    def draw(self, context):
        self.mx_spec.draw(self, context)


# v55: the tab opens on the song, the Presets and Preset Settings; the rest start closed, a click away. A panel keeps
# the state a file (and the template's startup file) last saw it in, so the ones whose start changed are registered
# under a new name: every file meets them closed once, and remembers what is done with them after.
RESTATED = {'views': 'v55', 'track': 'v55', 'track_tempo': 'v55', 'track_feel': 'v55', 'track_click': 'v55',
            'look': 'v55', 'env': 'v55', 'layers': 'v55', 'layer_mod': 'v55', 'layer_fx': 'v55', 'camera': 'v55',
            'shots': 'v55', 'effects': 'v55'}


def _pid(space, key):
    return 'MIXXER_PT_%s%s%s' % ('v3d_' if space == 'V3D' else '', key,
                                 '_' + RESTATED[key] if key in RESTATED else '')


def make_panels():
    """Mixxer's panels in the Properties editor's music-note tab (the 3D view's sidebar stays Blender's own)."""
    out = []
    for space in ('PROPS',):
        for i, sp in enumerate(SPECS):
            attrs = {'bl_idname': _pid(space, sp.key), 'bl_label': sp.label, 'bl_order': i + 1, 'mx_spec': sp,
                     'mx_space': space, 'bl_options': {'DEFAULT_CLOSED'} if sp.closed else set(),
                     'bl_ui_units_x': 18}           # (its width when shown as a popover)
            if space == 'V3D':
                attrs.update(bl_space_type='VIEW_3D', bl_region_type='UI', bl_category=CAT)
            else:
                attrs.update(bl_space_type='PROPERTIES', bl_region_type='WINDOW', bl_context='scene')
            if sp.parent:
                attrs['bl_parent_id'] = _pid(space, sp.parent)
            out.append(type(attrs['bl_idname'], (_Base, bpy.types.Panel), attrs))
    return out


PANELS = make_panels()


# ------------------------------------------------------------------------------------ viewport overlay
_HANDLE = None
_WORDMARK = {'levels': None, 'tried': False}


def _wordmark_levels():
    """The Mixxer logo (assets/wordmark.npz: v26's chrome logo from branding/Mixxer_logo.png, premultiplied RGBA rows
    bottom-up; build/make_logo_npz.py) as GPU textures: full size plus halved copies, so a small viewport draws a small
    texture instead of aliasing a big one. Loaded once."""
    if not _WORDMARK['tried']:
        _WORDMARK['tried'] = True
        try:
            import gpu
            import numpy as np
            a = np.load(os.path.join(os.path.dirname(__file__), 'assets', 'wordmark.npz'))['rgba']
            a = a.astype(np.float32) / 255.0
            levels = []
            while True:
                h, w = a.shape[:2]
                buf = gpu.types.Buffer('FLOAT', w * h * 4, a.ravel().tolist())
                tex = gpu.types.GPUTexture((w, h), format='RGBA8', data=buf)
                try:
                    tex.filter_mode(True)
                except Exception:
                    pass
                levels.append((w, h, tex))
                if w < 500:
                    break
                h2, w2 = h // 2, w // 2
                a = 0.25 * (a[0:2 * h2:2, 0:2 * w2:2] + a[1:2 * h2:2, 0:2 * w2:2] +
                            a[0:2 * h2:2, 1:2 * w2:2] + a[1:2 * h2:2, 1:2 * w2:2])
            _WORDMARK['levels'] = levels
        except Exception as e:
            print('Mixxer: no wordmark (%s)' % e)
    return _WORDMARK['levels']


def _quad(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _draw_wordmark(cx, y_bottom, width):
    """Draws the wordmark centred on cx with its bottom at y_bottom. -> drawn height (0 if unavailable)."""
    import gpu
    from gpu_extras.batch import batch_for_shader
    levels = _wordmark_levels()
    if not levels:
        return 0.0
    w, h, tex = levels[0]
    for lw, lh, lt in levels:  # smallest texture that is still at least as wide as the drawing
        if lw >= width * 0.9:
            w, h, tex = lw, lh, lt
    dh = width * h / float(w)
    sh = gpu.shader.from_builtin('IMAGE_COLOR')
    b = batch_for_shader(sh, 'TRIS', {'pos': _quad(cx - width / 2, y_bottom, cx + width / 2, y_bottom + dh),
                                      'texCoord': _quad(0, 0, 1, 1)}, indices=[(0, 1, 2), (0, 2, 3)])
    gpu.state.blend_set('ALPHA_PREMULT')
    sh.bind()
    sh.uniform_sampler('image', tex)
    sh.uniform_float('color', (1.0, 1.0, 1.0, 1.0))
    b.draw(sh)
    gpu.state.blend_set('NONE')
    return dh


def _draw_overlay():
    """The welcome / drop zone while no song is loaded (wordmark + 'DROP AUDIO HERE'), and progress while working."""
    import blf
    import gpu
    from gpu_extras.batch import batch_for_shader
    ctx = bpy.context
    sc = ctx.scene
    st = getattr(sc, 'mixxer', None)
    reg = ctx.region
    if st is None or reg is None:
        return
    busy = st.busy
    has_song = bool(sc.get('mixxer_song'))
    if not busy and has_song:
        return
    from . import ssbridge
    ss = not busy and not has_song and ssbridge.is_stemsync_scene(sc)
    w, h = reg.width, reg.height
    # system.ui_scale = display scale x the screen's pixel density (Retina: 2), i.e. pixels per UI unit
    ui = getattr(ctx.preferences.system, 'ui_scale', 0.0) or ctx.preferences.view.ui_scale
    cx = w / 2
    cy = h / 2 - (0.07 * h if not has_song else 0.0)
    font = 0
    if busy:
        title = (st.status or 'Working...')[:80]
        sub = '%d%%' % int(100 * st.progress)
    elif ss:                     # a StemSync scene: a small note at the bottom, the scene stays in view
        title = 'STEMSYNC SCENE'
        sub = 'Mixxer menu > Open StemSync Scene in the Studio (or drop its song / stems here)'
        cy = 90 * ui
    else:
        title = 'DROP AUDIO HERE'
        sub = 'a song, or its stems (Logic exports work)'
    bw, bh = min(w - 40, (640 if ss else 560) * ui), (90 if ss else 120) * ui
    x0, y0 = cx - bw / 2, cy - bh / 2
    if not has_song and not ss and h > 360 * ui:
        # the Mixxer logo above the box (v26: the chrome logo, about as tall as wide): as big as the space above the
        # box allows, at most 300 points tall
        lv = _wordmark_levels()
        if lv:
            aspect = lv[0][0] / float(lv[0][1])
            room = h - (y0 + bh + 14 * ui) - 24 * ui
            lh = max(0.0, min(room, 300 * ui, 0.5 * w / aspect))
            if lh > 40 * ui:
                _draw_wordmark(cx, y0 + bh + 14 * ui, lh * aspect)
    sh = gpu.shader.from_builtin('UNIFORM_COLOR')
    gpu.state.blend_set('ALPHA')
    verts = _quad(x0, y0, x0 + bw, y0 + bh)
    b = batch_for_shader(sh, 'TRIS', {'pos': verts}, indices=[(0, 1, 2), (0, 2, 3)])
    sh.bind()
    sh.uniform_float('color', (0.02, 0.02, 0.025, 0.72))
    b.draw(sh)
    line = batch_for_shader(sh, 'LINE_STRIP', {'pos': verts + [verts[0]]})
    sh.uniform_float('color', (0.78, 0.8, 0.84, 0.85))          # silver, like the chrome logo
    line.draw(sh)
    if busy:
        pw = (bw - 40 * ui) * max(0.0, min(1.0, st.progress))
        py = y0 + 22 * ui
        pb = batch_for_shader(sh, 'TRIS', {'pos': _quad(x0 + 20 * ui, py, x0 + 20 * ui + pw, py + 6 * ui)},
                              indices=[(0, 1, 2), (0, 2, 3)])
        sh.uniform_float('color', (1.0, 0.16, 0.04, 0.95))
        pb.draw(sh)
    gpu.state.blend_set('NONE')
    blf.size(font, 22 * ui if not busy else 15 * ui)
    tw, th = blf.dimensions(font, title)
    blf.position(font, cx - tw / 2, cy + 8 * ui, 0)
    blf.color(font, 0.95, 0.93, 0.9, 1.0)
    blf.draw(font, title)
    blf.size(font, 12 * ui)
    tw, th = blf.dimensions(font, sub)
    blf.position(font, cx - tw / 2, cy - 22 * ui, 0)
    blf.color(font, 0.75, 0.72, 0.7, 1.0)
    blf.draw(font, sub)


def register_overlay():
    global _HANDLE
    if _HANDLE is None:
        _HANDLE = bpy.types.SpaceView3D.draw_handler_add(_draw_overlay, (), 'WINDOW', 'POST_PIXEL')


def unregister_overlay():
    global _HANDLE
    if _HANDLE is not None:
        bpy.types.SpaceView3D.draw_handler_remove(_HANDLE, 'WINDOW')
        _HANDLE = None
    free_previews()


# ------------------------------------------------------------------------------------ view setup
def view_setup(rendered=True, frame_all=True):
    """Every 3D view looks through the Mixxer camera with the rendered look; the timeline shows the whole song."""
    wm = bpy.context.window_manager
    for w in wm.windows:
        for a in w.screen.areas:
            if a.type == 'VIEW_3D':
                sp = a.spaces.active
                if rendered:
                    sp.shading.type = 'RENDERED'
                sp.region_3d.view_perspective = 'CAMERA'
                sp.show_region_ui = False      # every Mixxer setting is in the Properties editor's music tab
                sp.show_region_toolbar = False
                ov = sp.overlay
                for k in ('show_floor', 'show_axis_x', 'show_axis_y', 'show_axis_z', 'show_extras',
                          'show_relationship_lines', 'show_cursor'):
                    if hasattr(ov, k):
                        setattr(ov, k, False)
                for r in a.regions:
                    if r.type == 'UI':
                        try:
                            r.active_panel_category = CAT
                        except Exception:
                            pass
                reg = next((r for r in a.regions if r.type == 'WINDOW'), None)
                if reg is not None:
                    try:
                        with bpy.context.temp_override(window=w, area=a, region=reg):
                            bpy.ops.view3d.view_center_camera()
                    except Exception:
                        pass
            elif a.type == 'DOPESHEET_EDITOR' and frame_all:
                reg = next((r for r in a.regions if r.type == 'WINDOW'), None)
                if reg is None:
                    continue
                try:
                    with bpy.context.temp_override(window=w, area=a, region=reg):
                        bpy.ops.action.view_all()
                except Exception:
                    pass
