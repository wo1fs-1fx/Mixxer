"""Suggest Look (Phase 2 b): CLAP scores the song and its sections against prompts you can edit, and suggests a Look,
a set and an accent colour. It only ever suggests: nothing changes until you click Apply on a suggestion.

CLAP (LAION larger_clap_general, Apache-2.0) is optional: Install it from the Optional Models panel (about 840 MB:
Hugging Face Transformers into the runtime's site_clap, the weights into runtime/models). The job (engine/clapjob.py)
runs in the background with progress and Cancel; the song's audio embeddings are cached in its folder (clap.npz),
the suggestions in clap_report.json (engine/looksuggest.py). The prompts are in
~/Library/Application Support/Mixxer/look_prompts.json (a copy of the bundled ones the first time): edit them,
then Score Again (only the prompts are embedded again).
"""
import json
import os
import shutil
import time

import bpy
from bpy.props import IntProperty, StringProperty

from . import bake, jobs, paths
from .engine import looksuggest as LS
from .sep import extras

BUNDLED = os.path.join(paths.PKG_DIR, 'assets', 'look_prompts.json')
KEY = 'clap'
_REP = {'path': '', 'mtime': 0.0, 'data': None}


def prompts_path():
    """Your prompts file (made from the bundled one the first time)."""
    p = paths.PROMPTS
    if not os.path.exists(p):
        try:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            shutil.copyfile(BUNDLED, p)
        except OSError:
            return BUNDLED
    return p


def prompts():
    return LS.load_prompts(prompts_path(), BUNDLED)


def installed():
    return extras.installed(paths.RUNTIME, KEY)


def song_dir(scene):
    d = scene.get('mixxer_dir', '')
    return d if d and os.path.isdir(d) else ''


def report(scene):
    """The song's clap_report.json (read again when it changes), or None."""
    d = song_dir(scene)
    if not d:
        return None
    p = os.path.join(d, 'clap_report.json')
    try:
        m = os.path.getmtime(p)
    except OSError:
        return None
    if _REP['path'] != p or _REP['mtime'] != m:
        try:
            with open(p) as fh:
                _REP.update(path=p, mtime=m, data=json.load(fh))
        except (OSError, ValueError):
            return None
    return _REP['data']


def stale(scene, rep=None):
    """The prompts changed since the song was scored."""
    rep = rep if rep is not None else report(scene)
    return bool(rep) and rep.get('prompts') != LS.prompts_hash(prompts())


def section_now(scene, rep):
    """The section under the playhead in the report, or None."""
    from . import transport
    try:
        t = transport.now_seconds(scene)
    except Exception:
        return None
    for s in rep.get('sections') or []:
        if s['start'] <= t < s['end']:
            return s
    return None


def _names(sug):
    from .viz import envs, layers, materials
    look = layers.LOOKS.get(sug.get('look'), (sug.get('look', '?'),))[0]
    ek = envs.current_key(sug.get('env'))
    env = envs.ENVS.get(ek, (sug.get('env', '?'),))[0]
    acc = materials.PALETTES.get(sug.get('accent'), (None,) * 5 + (sug.get('accent', '?'),))[5]
    return look, env, acc


def run(scene, on_done=None):
    d = song_dir(scene)
    secs = [{'start': float(s['start']), 'end': float(s['end']), 'label': s.get('label', '')}
            for s in (bake.song_cached(scene) or {}).get('sections', [])]
    job = {'runtime': paths.RUNTIME, 'site': paths.SITE, 'prompts': prompts_path(), 'fallback': BUNDLED, 'device': 'auto',
           'sections': secs}

    def done(sc, j, st):
        _REP['mtime'] = 0.0
        sc.mixxer.status = st.get('message', 'Suggest Look ready')
        if on_done:
            on_done(sc, j, st)
    return jobs.start_extra_job(scene, 'clap', paths.CLAPJOB, d, job, done)


class MIXXER_OT_suggest_look(bpy.types.Operator):
    """Score this song and its sections against your prompts with CLAP and suggest a Look, a set and an accent
    (nothing changes until you apply one)"""
    bl_idname = 'mixxer.suggest_look'
    bl_label = 'Suggest Look'

    @classmethod
    def poll(cls, context):
        if not song_dir(context.scene):
            cls.poll_message_set('Drop a song first')
            return False
        if not installed():
            cls.poll_message_set('Install CLAP first (Optional Models)')
            return False
        if jobs.busy(context.scene):
            cls.poll_message_set('Mixxer is busy')
            return False
        return True

    def execute(self, context):
        run(context.scene)
        return {'FINISHED'}


class MIXXER_OT_suggest_apply(bpy.types.Operator):
    """Apply this suggestion: its Look, set and accent colour (Undo takes it back)"""
    bl_idname = 'mixxer.suggest_apply'
    bl_label = 'Apply Suggestion'
    bl_options = {'REGISTER', 'UNDO'}
    index: IntProperty(default=0)
    section: IntProperty(default=-1, description='-1: the song\'s suggestions, else this section\'s')

    def execute(self, context):
        rep = report(context.scene) or {}
        secs = rep.get('sections') or []
        if self.section < 0:
            lst = rep.get('song') or []
        elif self.section < len(secs):
            lst = secs[self.section].get('suggest') or []
        else:
            lst = []
        if not 0 <= self.index < len(lst):
            return {'CANCELLED'}
        s = lst[self.index]
        from .viz import envs, layers, materials
        try:
            if s.get('look') in layers.LOOKS:
                bpy.ops.mixxer.apply_look(look=s['look'])
            ek = envs.current_key(s.get('env'))     # (a prompts file from before v23 names the old sets)
            if ek in envs.ENVS:
                bpy.ops.mixxer.apply_env(env=ek)
            if s.get('accent') in materials.PALETTES:
                bpy.ops.mixxer.palette(name=s['accent'])
        except RuntimeError as e:
            self.report({'WARNING'}, str(e))
        look, env, acc = _names(s)
        context.scene.mixxer.status = 'Suggested look applied: %s, %s, %s ("%s")' % (look, env, acc, s['prompt'])
        return {'FINISHED'}


class MIXXER_OT_suggest_prompts(bpy.types.Operator):
    """Open your prompts file (look_prompts.json) to edit them; Score Again afterwards"""
    bl_idname = 'mixxer.suggest_prompts'
    bl_label = 'Edit Prompts'

    def execute(self, context):
        p = prompts_path()
        try:
            bpy.ops.wm.path_open(filepath=p)
        except Exception as e:
            self.report({'WARNING'}, 'Open %s yourself (%s)' % (p, e))
        return {'FINISHED'}


def draw(layout, context, compact=False):
    """Suggest Look: install / run / the suggestions with Apply buttons."""
    _draw(layout, context, compact)
    try:                                # drawn in full (the GUI test reads it)
        from . import logicui
        logicui.SEEN['suggest_look'] = time.time()
    except Exception:
        pass


def _draw(layout, context, compact=False):
    sc = context.scene
    box = layout.box()
    head = box.row(align=True)
    head.label(text='Suggest Look (CLAP)', icon='LIGHT')
    if not installed():
        box.label(text='Scores the song against prompts and suggests a Look, a set and an accent', icon='INFO')
        op = box.operator('mixxer.install_extra', text='Install CLAP (about 840 MB, Apache-2.0)', icon='IMPORT')
        op.key = KEY
        return
    rep = report(sc)
    row = box.row(align=True)
    row.operator('mixxer.suggest_look', text='Score Again' if rep else 'Suggest Look', icon='VIEWZOOM')
    row.operator('mixxer.suggest_prompts', text='', icon='TEXT')
    if not rep:
        box.label(text='Nothing changes until you apply a suggestion', icon='BLANK1')
        return
    if stale(sc, rep):
        box.label(text='Your prompts changed: Score Again', icon='ERROR')
    for i, s in enumerate((rep.get('song') or [])[:LS.TOP]):
        look, env, acc = _names(s)
        r = box.row(align=True)
        r.label(text='%d  %s · %s · %s' % (i + 1, look, env, acc))
        op = r.operator('mixxer.suggest_apply', text='Apply')
        op.index, op.section = i, -1
        if not compact:
            box.label(text='"%s"  %.2f' % (s['prompt'][:60], s['score']), icon='BLANK1')
    cur = section_now(sc, rep)
    if cur is not None and not compact:
        k = (rep.get('sections') or []).index(cur)
        r = box.row(align=True)
        r.label(text='%s here: "%s" %.2f' % (cur.get('label') or 'This section', cur['best'][:44], cur['score']),
                icon='TIME')
        if cur.get('suggest'):
            op = r.operator('mixxer.suggest_apply', text='Apply')
            op.index, op.section = 0, k
    box.label(text='%d prompts, %d stretches of the song  ·  only suggested, never applied by itself' % (
        rep.get('n_prompts', 0), rep.get('windows', 0)), icon='BLANK1')


CLASSES = [MIXXER_OT_suggest_look, MIXXER_OT_suggest_apply, MIXXER_OT_suggest_prompts]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
