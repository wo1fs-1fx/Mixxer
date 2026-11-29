"""The Tempo Check (Track > Tempo Check, and the Studio's Tempo & Grid): every song in the song folder with its tempo
as Beat This! (on the mix and on the drums stem), Mixxer's own tracker and its file name hear it, against the tempo
Mixxer uses, so the songs that need a manual fix stand out. The check runs in the background (engine/tempocheck.py)
and only reads the songs' folders; its report is kept in Mixxer's Application Support folder (json and csv)."""
import json
import os

import bpy

from . import jobs, paths

_CACHE = {'path': None, 'mtime': None, 'data': None}
VERDICT = {'check': ('Check by ear', 'ERROR'), 'octave': ('Half / double', 'INFO'), 'agree': ('Agree', 'CHECKMARK'),
           'yours': ('Your tempo', 'LOCKED'), 'n/a': ('No data', 'BLANK1')}
SHOW_MAX = 40


def report_path(ext='json'):
    return os.path.join(paths.tempo_check_dir(), 'tempo_check.' + ext)


def report():
    """The last report ({'root', 'when', 'songs': [rows]}), or None (read again when the file changes)."""
    p = report_path()
    try:
        m = os.path.getmtime(p)
    except OSError:
        return None
    if _CACHE['path'] != p or _CACHE['mtime'] != m:
        try:
            with open(p) as f:
                data = json.load(f)
        except Exception:
            data = None
        _CACHE.update(path=p, mtime=m, data=data)
    return _CACHE['data']


def summary(rep):
    """'14 songs: 3 to check, 2 half / double, 9 agree' for a report."""
    rows = (rep or {}).get('songs') or []
    n = {}
    for r in rows:
        n[r.get('verdict')] = n.get(r.get('verdict'), 0) + 1
    parts = []
    for k, lab in (('check', 'to check'), ('octave', 'half / double'), ('agree', 'agree'), ('yours', 'your tempo'),
                   ('n/a', 'no data')):
        if n.get(k):
            parts.append('%d %s' % (n[k], lab))
    return '%d song%s%s' % (len(rows), '' if len(rows) == 1 else 's', (': ' + ', '.join(parts)) if parts else '')


def running():
    return any(j['kind'] == 'tempocheck' for j in jobs.JOBS.values())


def song_root(scene):
    return bpy.path.abspath(scene.mixxer.cache_dir) or paths.DEFAULT_CACHE


def _bpm(v):
    return ('%g' % v) if v else '-'


def project_text(r):
    p = r.get('project')
    lo, hi = r.get('project_min'), r.get('project_max')
    if not p:
        return '-'
    if r.get('mode') != 'STEADY' and lo and hi and hi - lo >= 1.0:
        return '%g (%g-%g)' % (p, round(lo), round(hi))
    return '%g' % p


def table_rows(rep, limit=SHOW_MAX):
    """[(cells, verdict, why)] for the popup (and the GUI test): cells = song, file name, own, Beat This! mix,
    Beat This! drums, project."""
    out = []
    for r in ((rep or {}).get('songs') or [])[:limit]:
        nm = r.get('song') or '?'
        out.append(([nm if len(nm) <= 34 else nm[:33] + '…', _bpm(r.get('hint')), _bpm(r.get('own')),
                     _bpm(r.get('bt_mix')), _bpm(r.get('bt_drums')), project_text(r)], r.get('verdict') or 'n/a',
                    r.get('why') or ''))
    return out


def wrap(text, width):
    """Text cut into lines of at most `width` characters at the spaces (the reasons are joined by '; ')."""
    out, cur = [], ''
    for w in text.split(' '):
        if cur and len(cur) + 1 + len(w) > width:
            out.append(cur)
            cur = w
        else:
            cur = (cur + ' ' + w) if cur else w
    if cur:
        out.append(cur)
    return out


def draw(layout, context, compact=False):
    """The Tempo Check's controls: run it, the last report's summary, Show (the table) and its CSV."""
    rep = report()
    busy = running()
    col = layout.column(align=True)
    if not compact:
        col.label(text="Every song in your song folder: Beat This! (mix and drums), Mixxer's", icon='INFO')
        col.label(text='own tracker and the tempo in its file name, against the tempo in use', icon='BLANK1')
    row = col.row(align=True)
    row.scale_y = 1.2
    sub = row.row(align=True)
    sub.enabled = not busy and not jobs.busy(context.scene)
    sub.operator('mixxer.tempo_check', text='Checking...' if busy else ('Run Again' if rep else 'Tempo Check'),
                 icon='VIEWZOOM')
    if rep:
        row.operator('mixxer.tempo_check_show', text='Show', icon='PRESET')
        row.operator('mixxer.tempo_check_csv', text='', icon='FILE_TEXT')
        r = col.row()
        r.alert = any(s.get('verdict') == 'check' for s in rep.get('songs') or [])
        r.label(text='%s  ·  %s' % (summary(rep), rep.get('when', '')), icon='ERROR' if r.alert else 'CHECKMARK')
        if not compact:
            for s in [s for s in rep.get('songs') or [] if s.get('verdict') == 'check'][:4]:
                nm = s.get('song') or '?'
                col.label(text=nm if len(nm) <= 48 else nm[:47] + '…', icon='BLANK1')


def _done(scene, job, st):
    _CACHE['mtime'] = None
    res = st.get('result') or {}
    n = int(res.get('n', 0))
    scene.mixxer.status = 'Tempo Check: %d song%s, %d to check (Track > Tempo Check > Show)' % (
        n, '' if n == 1 else 's', int(res.get('check', 0)))


class MIXXER_OT_tempo_check(bpy.types.Operator):
    """Check the tempo of every song in your song folder: Beat This! on the mix and on the drums stem, Mixxer's own
    tracker and the tempo in the file name, against the tempo Mixxer uses. Runs in the background and only reads
    the songs (a report goes into Mixxer's Application Support folder)"""
    bl_idname = 'mixxer.tempo_check'
    bl_label = 'Tempo Check'

    def execute(self, context):
        sc = context.scene
        if jobs.busy(sc) or running():
            self.report({'WARNING'}, 'Mixxer is still working: try again when it is done')
            return {'CANCELLED'}
        root = song_root(sc)
        if not os.path.isdir(root):
            self.report({'WARNING'}, 'No song folder at %s' % root)
            return {'CANCELLED'}
        jobs.start_tempo_check(sc, root, paths.tempo_check_dir(), on_done=_done)
        sc.mixxer.status = 'Tempo Check: reading the songs in %s' % root
        return {'FINISHED'}


class MIXXER_OT_tempo_check_show(bpy.types.Operator):
    """The Tempo Check's last report: every song's tempo as each detector hears it (the ones to check first)"""
    bl_idname = 'mixxer.tempo_check_show'
    bl_label = 'Tempo Check'

    def invoke(self, context, event):
        if report() is None:
            self.report({'INFO'}, 'Run the Tempo Check first')
            return {'CANCELLED'}
        return context.window_manager.invoke_popup(self, width=820)

    def execute(self, context):
        return {'FINISHED'}

    def draw(self, context):
        rep = report() or {}
        L = self.layout
        L.label(text='Tempo Check of %s  ·  %s  ·  %s' % (rep.get('root', '?'), rep.get('when', ''), summary(rep)),
                icon='VIEWZOOM')
        L.label(text="Tempos in BPM. Name: the tempo in the file name. Own: Mixxer's own tracker. Mix, Drums: "
                     "Beat This! on each. Project: the tempo in use", icon='INFO')
        widths = (11.0, 2.6, 2.6, 2.6, 2.6, 4.6, 5.0)
        heads = ('Song', 'Name', 'Own', 'Mix', 'Drums', 'Project', '')
        col = L.column(align=True)
        hr = col.row(align=True)
        for w, h in zip(widths, heads):
            c = hr.row(align=True)
            c.ui_units_x = w
            c.label(text=h)
        rows = table_rows(rep)
        for cells, v, why in rows:
            r = col.row(align=True)
            r.alert = v == 'check'
            for w, txt in zip(widths, cells):
                c = r.row(align=True)
                c.ui_units_x = w
                c.label(text=txt)
            lab, icon = VERDICT.get(v, ('?', 'BLANK1'))
            c = r.row(align=True)
            c.ui_units_x = widths[-1]
            c.label(text=lab, icon=icon)
            if why and v in ('check', 'octave'):
                for part in wrap(why, 120)[:3]:
                    w = col.row()
                    w.alert = v == 'check'
                    w.scale_y = 0.75
                    w.label(text='      ' + part)
        n = len((rep.get('songs') or []))
        if n > len(rows):
            col.label(text='... and %d more (all of them are in the CSV)' % (n - len(rows)), icon='BLANK1')
        row = L.row(align=True)
        row.operator('mixxer.tempo_check_csv', text='Open the CSV', icon='FILE_TEXT')
        row.operator('mixxer.tempo_check', text='Run Again', icon='FILE_REFRESH')


class MIXXER_OT_tempo_check_csv(bpy.types.Operator):
    """Open the Tempo Check's report as a spreadsheet (CSV)"""
    bl_idname = 'mixxer.tempo_check_csv'
    bl_label = 'Open Tempo Check CSV'

    def execute(self, context):
        p = report_path('csv')
        if not os.path.exists(p):
            self.report({'INFO'}, 'Run the Tempo Check first')
            return {'CANCELLED'}
        bpy.ops.wm.path_open(filepath=p)
        return {'FINISHED'}


CLASSES = [MIXXER_OT_tempo_check, MIXXER_OT_tempo_check_show, MIXXER_OT_tempo_check_csv]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
