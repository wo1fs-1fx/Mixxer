"""Registration for the Mixxer add-on (also used by the Mixxer app template)."""
import bpy
from bpy.app.handlers import persistent

from . import (adjust, audioview, defaults, extras_ui, fx, gallery, jobs, kinsync, legacy, lightlines_ui, live, logos,
               ops, orbits, paths, presets, props, props_tab, scenes, shots_ui, songfeel, songnotes, ssbridge,
               stems_ui, studio, suggest, tempo_ui, tempocheck_ui, tracks, transport, ui, vfx, vfxpresets, watch,
               workspace, yours)
from .viz import envs, groups, layers, materials

_MENU_ADDED = False


class MIXXER_MT_menu(bpy.types.Menu):
    bl_label = 'Mixxer'
    bl_idname = 'MIXXER_MT_menu'

    def draw(self, context):
        L = self.layout
        L.operator('mixxer.import_song', icon='FILE_SOUND')
        L.operator('mixxer.import_stems', icon='NLA')
        if ssbridge.is_stemsync_scene(context.scene):
            L.operator('mixxer.ss_connect', text='Open StemSync Scene in the Studio', icon='DRIVER')
        L.separator()
        if live.active(context.scene):
            L.operator('mixxer.live_stop', text='Stop Streaming', icon='CANCEL')
        else:
            L.operator('mixxer.live_start', text='Stream Audio from This Mac', icon='PLAY_SOUND')
        L.menu('MIXXER_MT_live_sources', text='Stream Audio From', icon='SPEAKER')
        L.separator()
        L.menu('MIXXER_MT_presets', icon='PRESET')
        L.menu('MIXXER_MT_looks', icon='SHADING_RENDERED')
        L.menu('MIXXER_MT_envs', icon='WORLD')
        L.separator()
        L.operator('mixxer.import_tempo_map', text='Import Tempo Map (MIDI)...', icon='SORTTIME')
        L.separator()
        L.operator('mixxer.open_studio', text='Studio (tracks, mixer, LCD)', icon='NLA')
        L.menu('MIXXER_MT_views', icon='IPO_SINE')
        L.separator()
        if paths.splitter_bundled():
            L.label(text='Stem splitter: packed into Mixxer', icon='CHECKMARK')
        else:
            L.operator('mixxer.install_splitter', icon='IMPORT')
        if context.scene.get('mixxer_inputs'):
            L.operator('mixxer.reanalyze', text='Compare Models (the Advanced picks)',
                       icon='SEQ_SPLITVIEW').action = 'COMPARE'
            split = bool(context.scene.get('mixxer_drumsplit'))
            L.operator('mixxer.reanalyze', text='Drums in One Stem' if split else 'Split Drums (DrumSep)',
                       icon='MOD_EXPLODE').action = 'DRUMS_OFF' if split else 'DRUMS_ON'
        if paths.beats_bundled() and paths.beat_this_installed():
            L.label(text='Beat This! (neural beats): packed into Mixxer', icon='CHECKMARK')
        else:
            L.operator('mixxer.install_beats', text='Install Beat This! (neural beats)' if not
                       paths.beat_this_installed() else 'Reinstall Beat This!', icon='IMPORT')


class MIXXER_MT_presets(bpy.types.Menu):
    bl_label = 'Presets'
    bl_idname = 'MIXXER_MT_presets'

    def draw(self, context):
        L = self.layout
        for i, (artist, keys) in enumerate(defaults.GROUPS):
            if i:
                L.separator()
            L.label(text=artist)
            for k in keys:
                label, _a, icon, _d, _s = defaults.PRESETS[k]
                L.operator('mixxer.apply_preset', text=label, icon=icon).key = k


class MIXXER_MT_looks(bpy.types.Menu):
    bl_label = 'Looks'
    bl_idname = 'MIXXER_MT_looks'

    def draw(self, context):
        for k, (label, desc, icon, _) in layers.LOOKS.items():
            if k not in getattr(layers, 'DROPPED', ()):     # (v28: the Looks dropped from the panel)
                self.layout.operator('mixxer.apply_look', text=label, icon=icon).look = k


class MIXXER_MT_envs(bpy.types.Menu):
    bl_label = 'Environments'
    bl_idname = 'MIXXER_MT_envs'

    def draw(self, context):
        for k in envs.ORDER:
            label, desc, icon, _ = envs.ENVS[k]
            self.layout.operator('mixxer.apply_env', text=label, icon=icon).env = k


class MIXXER_MT_views(bpy.types.Menu):
    bl_label = '2D Audio Views'
    bl_idname = 'MIXXER_MT_views'

    def draw(self, context):
        for m in audioview.MODES:
            self.layout.operator('mixxer.scope_window', text=m[1], icon=m[3]).mode = m[0]


def _topbar(self, context):
    self.layout.menu('MIXXER_MT_menu')


@persistent
def _on_load(_dummy):
    """Opening a file: refresh Mixxer's node groups if this version builds them differently, re-point layers."""
    try:                                   # what's left of features Mixxer no longer has (an older file)
        legacy.clean()
    except Exception as e:
        print('Mixxer legacy clean-up:', e)
    try:
        if layers.layer_objects():
            groups.ensure_all()
            layers.repair_broken()
            layers.rewire_all()
        for sc in bpy.data.scenes:
            st = getattr(sc, 'mixxer', None)
            if st is not None and st.busy and not jobs.busy(sc):
                st.busy = False
            if sc.get('mx_palette') == 'CUSTOM' and st is not None:
                materials.custom_palette(tuple(st.accent_custom))
            if sc.get('mixxer_song'):
                studio.sync_spec(sc)
    except Exception as e:
        print('Mixxer load_post:', e)
    try:                                   # (v40: a simulation preset's song links, or its bake on this Mac)
        from .viz import fxp_sims
        for sc in bpy.data.scenes:
            fxp_sims.on_load(sc)
    except Exception as e:
        print('Mixxer load_post: the simulation:', e)
    try:                                   # (v56: a file from before - what a render leaves out, out of the views)
        from . import bake
        from .viz import fxplaylist
        bake.tidy_data()
        for sc in bpy.data.scenes:
            fxplaylist.tidy(sc)
    except Exception as e:
        print('Mixxer load_post: the views:', e)


@persistent
def _on_undo(_dummy=None):
    """Command-Z / Shift-Command-Z: a scene brought back from while a job ran says it's busy with no job: it isn't."""
    try:
        for sc in bpy.data.scenes:
            st = getattr(sc, 'mixxer', None)
            if st is not None and st.busy and not jobs.busy(sc):
                st.busy = False
    except Exception as e:
        print('Mixxer undo_post:', e)


CLASSES = ops.CLASSES + ui.PANELS + [MIXXER_MT_menu, MIXXER_MT_presets, MIXXER_MT_looks, MIXXER_MT_envs,
                                     MIXXER_MT_views]


def register():
    global _MENU_ADDED
    props.register()
    songfeel.register()
    extras_ui.register()
    suggest.register()
    songnotes.register()
    studio.register()
    transport.register()
    tempo_ui.register()
    tempocheck_ui.register()
    stems_ui.register()
    presets.register()
    defaults.register()
    gallery.register()
    adjust.register()
    workspace.register()
    for c in CLASSES:
        bpy.utils.register_class(c)
    ui.register_overlay()
    audioview.register()
    props_tab.register()
    watch.register()
    fx.register()
    vfx.register()
    tracks.register()
    scenes.register()
    vfxpresets.register()
    shots_ui.register()
    lightlines_ui.register()
    kinsync.register()
    orbits.register()
    logos.register()
    ssbridge.register()
    live.register()
    yours.register()
    if not _MENU_ADDED:
        bpy.types.TOPBAR_MT_editor_menus.append(_topbar)
        _MENU_ADDED = True
    if _on_load not in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.append(_on_load)
    for hs in (bpy.app.handlers.undo_post, bpy.app.handlers.redo_post):
        if _on_undo not in hs:
            hs.append(_on_undo)
    legacy.clean_later()                   # the file open when Mixxer starts
    try:
        paths.link_bundled()               # the app's packed model weights, linked into your runtime folder
    except Exception as e:
        print('Mixxer: link_bundled:', e)


def unregister():
    global _MENU_ADDED
    if _on_load in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_on_load)
    for hs in (bpy.app.handlers.undo_post, bpy.app.handlers.redo_post):
        if _on_undo in hs:
            hs.remove(_on_undo)
    if _MENU_ADDED:
        bpy.types.TOPBAR_MT_editor_menus.remove(_topbar)
        _MENU_ADDED = False
    yours.unregister()
    live.unregister()
    ssbridge.unregister()
    logos.unregister()
    orbits.unregister()
    kinsync.unregister()
    lightlines_ui.unregister()
    shots_ui.unregister()
    vfxpresets.unregister()
    scenes.unregister()
    tracks.unregister()
    vfx.unregister()
    fx.unregister()
    watch.unregister()
    props_tab.unregister()
    audioview.unregister()
    ui.unregister_overlay()
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
    workspace.unregister()
    adjust.unregister()
    gallery.unregister()
    defaults.unregister()
    presets.unregister()
    stems_ui.unregister()
    tempocheck_ui.unregister()
    tempo_ui.unregister()
    transport.unregister()
    studio.unregister()
    songnotes.unregister()
    suggest.unregister()
    extras_ui.unregister()
    songfeel.unregister()
    props.unregister()
