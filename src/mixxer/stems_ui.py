"""The stem splitters in Mixxer's panels: the model picker (stems, size, speed on this Mac, downloaded or not, the
license), Advanced (a model per stem, Compare Models), Split Drums, and the song's stem sets (one click switches;
next to each, how closely its stems add back up to the mix)."""
import os
import textwrap

import bpy
from bpy.props import StringProperty

from . import jobs, paths
from .engine import stemsets
from .sep import models

_SETS = {}


def _chars(most=46):
    """About how many characters fit on a line of the panel being drawn (its region's width)."""
    try:
        r = bpy.context.region
        sc = bpy.context.preferences.system.ui_scale
        if r is None or r.width <= 1:
            return most
        return max(22, min(most, int((r.width - 60 * sc) / (6.5 * sc))))
    except Exception:
        return most


def _wrap(layout, text, icon='INFO', width=None, alert=False):
    col = layout.column(align=True)
    col.alert = alert
    for i, line in enumerate(textwrap.wrap(text, width or _chars(), break_on_hyphens=False) or ['']):
        col.label(text=line, icon=icon if i == 0 else 'BLANK1')


def song_sets(song_dir):
    """The song's stem sets (engine/stemsets.sets), cached until its stems folder changes."""
    d = stemsets.stem_dir(song_dir) if song_dir else ''
    try:
        key = (d, os.path.getmtime(d))
    except OSError:
        return []
    if _SETS.get('key') != key:
        _SETS.clear()
        _SETS.update(key=key, sets=stemsets.sets(song_dir))
    return _SETS['sets']


TINY = {'htdemucs': 'Fast', 'htdemucs_6s': '6 stems', 'htdemucs_ft': 'Best', 'bs_roformer_sw': 'SW', 'rest': 'rest'}


def set_label(s, tiny=False):
    """'BS-RoFormer SW (6 stems)', 'Per stem: drums RoFormer SW, vocals Best ...' for a set (a listing from
    song_sets); tiny: 'Per stem: drums SW, bass SW, vocals Best, other rest' (a button)."""
    m = models.info(s['id'])
    if m:
        return m['label']
    picks = (s.get('info') or {}).get('picks') or {}
    if tiny:
        names = {k: TINY.get(v, v) for k, v in picks.items()}
    else:
        names = {k: ('the rest of the mix' if v == 'rest' else (models.info(v) or {}).get('short', v))
                 for k, v in picks.items()}
    return 'Per stem: ' + ', '.join('%s %s' % ('keys' if k == 'piano' else k, v) for k, v in names.items())


def _state_line(model_id):
    m = models.info(model_id)
    if m['family'] == 'demucs':
        here = any(models.weights_present(paths.RUNTIME, model_id, th)
                   for th in (paths.TORCH_HOME, paths.BUNDLED_TORCH_HOME) if th)
        return ('on this Mac' if here else 'downloads %d MB the first time' % m['mb']), here
    here = models.weights_present(paths.RUNTIME, model_id)
    return ('on this Mac (%d MB)' % m['mb'] if here else '%d MB download the first time' % m['mb']), here


def draw_model(layout, model_id, download=True):
    """A model's stems, size / download state, speed on this Mac and license note."""
    m = models.info(model_id)
    if m is None:
        return
    col = layout.column(align=True)
    _wrap(col, models.stems_text(model_id), icon='NLA')
    state, here = _state_line(model_id)
    col.label(text=state, icon='CHECKMARK' if here else 'IMPORT')
    if download and not here and m['family'] != 'demucs':
        op = col.operator('mixxer.download_model', text='Download Now', icon='IMPORT')
        op.model = model_id
    sp = models.speed_text(paths.RUNTIME, model_id, short=True)
    if sp:
        _wrap(col, sp, icon='TIME')
    if m.get('opt_in') or ('license' in m and not m['license'].startswith('MIT')):
        _wrap(col, m['license'], icon='ERROR' if m.get('opt_in') else 'INFO', alert=bool(m.get('opt_in')))


def draw_picker(layout, context, compare=True):
    """Import Options: the stem-quality control with the model's details, Advanced, Split Drums. compare: with
    Compare Models under Advanced (not in the Import Song file browser: there is no song yet)."""
    sc = context.scene
    st = sc.mixxer
    col = layout.column(align=True)
    col.prop(st, 'model', text='Model')
    box = layout.box()
    if st.model == 'CUSTOM':
        from .ops import stemset_spec
        spec = stemset_spec(st)
        need = stemsets.needed_models(spec['picks'])
        _wrap(box, 'Per stem: runs %s' % ', '.join(models.info(n)['short'] for n in need), icon='NLA')
        for n in need:
            state, here = _state_line(n)
            box.label(text='%s: %s' % (models.info(n)['short'], state), icon='CHECKMARK' if here else 'IMPORT')
            if not here and models.info(n)['family'] != 'demucs':
                box.operator('mixxer.download_model', text='Download %s Now' % models.info(n)['short'],
                             icon='IMPORT').model = n
        if 'bs_roformer_sw' in need:
            _wrap(box, models.info('bs_roformer_sw')['license'], icon='ERROR', alert=True)
        if not st.show_advanced:
            box.label(text='Pick the models under Advanced', icon='BLANK1')
    else:
        draw_model(box, st.model)
        if len(models.info(st.model)['stems']) == 4:
            _wrap(box, '4 stems: no Guitar or Keys sources (their sound stays in Other)', icon='BLANK1')
    row = layout.row(align=True)
    row.prop(st, 'split_drums')
    state, here = _state_line(models.DRUMSEP)
    sub = row.row()
    sub.active = st.split_drums
    sub.label(text='DrumSep %s' % ('ready' if here else '%d MB' % models.info(models.DRUMSEP)['mb']),
              icon='CHECKMARK' if here else 'IMPORT')
    if st.split_drums:
        box = layout.box()
        _wrap(box, 'Kick, snare, toms, hi-hat, cymbals (ride + crash) and the rest', icon='NLA')
        sp = models.speed_text(paths.RUNTIME, models.DRUMSEP, short=True)
        if sp:
            _wrap(box, sp, icon='TIME')
        _wrap(box, models.info(models.DRUMSEP)['license'], icon='INFO')
    layout.prop(st, 'show_advanced', icon='TRIA_DOWN' if st.show_advanced else 'TRIA_RIGHT', emboss=False)
    if st.show_advanced:
        draw_advanced(layout, context, compare)


def draw_advanced(layout, context, compare=True):
    st = context.scene.mixxer
    box = layout.box()
    _wrap(box, 'A model per stem (when Model is Per stem)', icon='NLA')
    col = box.column(align=True)
    col.use_property_split = True
    col.use_property_decorate = False
    for p in ('pick_drums', 'pick_bass', 'pick_vocals', 'pick_guitar', 'pick_keys', 'pick_other'):
        col.prop(st, p)
    r = box.row()
    r.enabled = st.model != 'CUSTOM'
    r.operator('mixxer.use_per_stem', text='Use these picks', icon='CHECKMARK')
    if compare:
        draw_compare(layout, context)


def draw_compare(layout, context):
    sc = context.scene
    st = sc.mixxer
    box = layout.box()
    box.label(text='Compare Models', icon='SEQ_SPLITVIEW')
    col = box.column(align=True)
    col.use_property_split = True
    col.use_property_decorate = False
    col.prop(st, 'compare_a')
    col.prop(st, 'compare_b')
    col.prop(st, 'compare_c')
    r = box.row()
    r.scale_y = 1.2
    from .ops import song_is_mix
    mix = song_is_mix(sc)
    r.enabled = mix and not jobs.busy(sc)
    r.operator('mixxer.reanalyze', text='Compare Models', icon='SEQ_SPLITVIEW').action = 'COMPARE'
    if not sc.get('mixxer_inputs'):
        _wrap(box, 'Drop a song first: each model becomes a stem set', icon='BLANK1')
    elif not mix:
        _wrap(box, 'This song came as stems: compare models on a song file', icon='BLANK1')


def draw_sets(layout, context):
    """The song's stem sets (the Studio's Inspector, Track > Stems): the one in use, one click to switch, each
    set's residual level; Split Drums for the song; Compare Models."""
    sc = context.scene
    d = sc.get('mixxer_dir', '')
    cur = sc.get('mixxer_stemset', '')
    sets = song_sets(d)
    busy = jobs.busy(sc)
    if sets:
        col = layout.column(align=True)
        for s in sets:
            row = col.row(align=True)
            row.enabled = not busy
            op = row.operator('mixxer.reanalyze', text=set_label(s, tiny=True), depress=s['id'] == cur,
                              icon='CHECKMARK' if s['id'] == cur else 'BLANK1')
            op.action, op.set_id = 'STEMS', s['id']
            r = (s.get('info') or {}).get('residual_db')
            sub = row.row(align=True)
            sub.scale_x = 0.55
            sub.label(text=('%.0f dB' % r) if r is not None else '-')
        sub = layout.column(align=True)
        sub.scale_y = 0.8
        _wrap(sub, 'dB: how closely the stems add back up to the mix (lower = closer; not a quality score)')
    elif d:
        layout.label(text='No stem sets yet: split the song', icon='INFO')
    row = layout.row(align=True)
    row.enabled = bool(sc.get('mixxer_inputs')) and not busy
    split = bool(sc.get('mixxer_drumsplit'))
    if split:
        row.operator('mixxer.reanalyze', text='Drums in One Stem', icon='MESH_CIRCLE').action = 'DRUMS_OFF'
    else:
        row.operator('mixxer.reanalyze', text='Split Drums', icon='MOD_EXPLODE').action = 'DRUMS_ON'
    state, here = _state_line(models.DRUMSEP)
    row.label(text='DrumSep %s' % ('ready' if here else '%d MB download' % models.info(models.DRUMSEP)['mb']),
              icon='CHECKMARK' if here else 'IMPORT')
    if split:
        info = _song_info(sc)
        dr = info.get('drumsep') or {}
        if dr.get('residual_db') is not None:
            _wrap(layout, 'DrumSep\'s pieces cover the drums within %.0f dB; Drums (rest) holds the rest' %
                  dr['residual_db'], icon='BLANK1')
    draw_compare(layout, context)


def _song_info(sc):
    try:
        from . import bake
        return bake.song_cached(sc) or {}
    except Exception:
        return {}


# ------------------------------------------------------------------------------------ operators
class MIXXER_OT_download_model(bpy.types.Operator):
    """Download this model's weights into Mixxer's runtime now (in the background, with progress)"""
    bl_idname = 'mixxer.download_model'
    bl_label = 'Download Model'
    model: StringProperty()

    def invoke(self, context, event):
        m = models.info(self.model)
        if m is not None and m.get('opt_in'):         # an opt-in download: its license note first
            return context.window_manager.invoke_confirm(
                self, event, title='Download %s (%d MB)?' % (m['label'], m['mb']),
                message='\n'.join(textwrap.wrap(m['license'], 56)), confirm_text='Download', icon='WARNING')
        return self.execute(context)

    def execute(self, context):
        m = models.info(self.model)
        if m is None or m['family'] == 'demucs':
            return {'CANCELLED'}
        if jobs.busy(context.scene):
            self.report({'WARNING'}, 'Mixxer is busy: try again when it is done')
            return {'CANCELLED'}

        def done(scene, job, status):
            scene.mixxer.status = ('%s downloaded' % m['label']) if not status.get('error') else \
                (status.get('message') or 'Download failed')
        jobs.start_download(context.scene, self.model, done)
        context.scene.mixxer.status = 'Downloading %s...' % m['label']
        return {'FINISHED'}


class MIXXER_OT_use_per_stem(bpy.types.Operator):
    """Split with a model per stem (the picks above): the Model becomes Per stem"""
    bl_idname = 'mixxer.use_per_stem'
    bl_label = 'Use Per-Stem Picks'

    def execute(self, context):
        context.scene.mixxer.model = 'CUSTOM'
        return {'FINISHED'}


CLASSES = (MIXXER_OT_download_model, MIXXER_OT_use_per_stem)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except RuntimeError:
            pass
