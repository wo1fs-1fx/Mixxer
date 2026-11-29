"""The Optional Models panel (Phase 2): Basic Pitch (bass notes) and CLAP (Suggest Look), each opt-in.

Install asks first (what it is, its license and size), then runs in the background with progress and Cancel
(jobs.start_install_extra; sep/install.py --what pitch|clap). Each model lives in its own folder of the runtime;
removing it is deleting that folder (and CLAP's weights in runtime/models/clap_larger_general). If an install fails,
nothing else changes: Mixxer works on with its own results.
"""
import os
import time

import bpy
from bpy.props import StringProperty

from . import jobs, paths
from .sep import extras


class MIXXER_OT_install_extra(bpy.types.Operator):
    """Install an optional analysis model into Mixxer's own runtime folder (asks first: its license and size)"""
    bl_idname = 'mixxer.install_extra'
    bl_label = 'Install Optional Model'
    key: StringProperty(default='basic_pitch')

    @classmethod
    def description(cls, context, props):
        m = extras.info(props.key)
        return ('Install %s: %s. %s, about %d MB, into its own folder' % (m['label'], m['about'], m['license'],
                                                                          m['mb'])) if m else cls.__doc__

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self, width=460, title='Install %s?' % (
            extras.info(self.key) or {}).get('short', self.key), confirm_text='Install')

    def draw(self, context):
        m = extras.info(self.key) or {}
        col = self.layout.column(align=True)
        col.label(text=m.get('about', ''), icon='INFO')
        col.label(text='License: %s' % m.get('license', '?'), icon='COPY_ID')
        col.label(text='About %d MB into %s' % (m.get('mb', 0), os.path.join('runtime', m.get('site', ''))),
                  icon='FILE_FOLDER')
        col.label(text='Runs in the background (Cancel stops it); Mixxer works on without it', icon='BLANK1')

    def execute(self, context):
        m = extras.info(self.key)
        if m is None:
            return {'CANCELLED'}
        if jobs.busy(context.scene):
            self.report({'WARNING'}, 'Mixxer is busy: try again when it is done')
            return {'CANCELLED'}
        if self.key == 'clap' and not paths.splitter_installed():
            self.report({'WARNING'}, 'CLAP runs on the stem splitter\'s PyTorch: install the stem splitter first')
            return {'CANCELLED'}

        def done(sc, job, st):
            sc.mixxer.status = st.get('message', '%s ready' % m['short'])
        jobs.start_install_extra(context.scene, self.key, done)
        return {'FINISHED'}


def draw(layout, context):
    _draw(layout, context)
    try:                                # drawn in full (the GUI test reads it)
        from . import logicui
        logicui.SEEN['optional_models'] = time.time()
    except Exception:
        pass


def _draw(layout, context):
    col = layout.column(align=True)
    for key in ('basic_pitch', 'clap'):
        m = extras.info(key)
        box = col.box()
        row = box.row(align=True)
        ok = extras.installed(paths.RUNTIME, key)
        row.label(text=m['label'], icon='CHECKMARK' if ok else 'IMPORT')
        if ok:
            row.label(text='installed')
        else:
            row.operator('mixxer.install_extra', text='Install (%d MB)' % m['mb']).key = key
        box.label(text=m['about'], icon='BLANK1')
        box.label(text=m['license'], icon='BLANK1')
    # (v55: the note on the two models that were checked and never installed - All-In-One, Essentia: 'waiting for
    # your answer' since October - is off the panel; extras.NOT_OFFERED and the README keep what was found)


CLASSES = [MIXXER_OT_install_extra]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
