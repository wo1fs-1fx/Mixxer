"""Background jobs: stem splitting + analysis, splitter install, video renders. Each runs in its own process so
Blender stays responsive; a timer polls the job's status file and updates scene.mixxer (panel + overlay)."""
import json
import os
import re
import subprocess
import sys
import time

import bpy

from . import paths

JOBS = {}
_POLL_S = 0.25


def _scene(name):
    return bpy.data.scenes.get(name)


def _redraw():
    wm = bpy.context.window_manager
    for w in wm.windows:
        for a in w.screen.areas:
            if a.type in ('VIEW_3D', 'PROPERTIES', 'SEQUENCE_EDITOR', 'DOPESHEET_EDITOR', 'NODE_EDITOR'):
                a.tag_redraw()


def _set(scene, **kw):
    st = getattr(scene, 'mixxer', None) if scene else None
    if st is None:
        return
    for k, v in kw.items():
        try:
            setattr(st, k, v)
        except Exception:
            pass


def busy(scene=None):
    return any(j for j in JOBS.values() if scene is None or j['scene'] == scene.name)


def _launch(kind, scene, cmd, status_path, log_path, on_done=None, meta=None):
    os.makedirs(os.path.dirname(status_path), exist_ok=True)
    try:
        os.remove(status_path)
    except OSError:
        pass
    log = open(log_path, 'w')
    env = dict(os.environ)
    for k in ('PYTHONPATH', 'PYTHONHOME'):
        env.pop(k, None)
    p = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, start_new_session=True, env=env)
    jid = '%s-%d' % (kind, p.pid)
    JOBS[jid] = {'id': jid, 'kind': kind, 'proc': p, 'status': status_path, 'log': log_path, 'scene': scene.name,
                 'on_done': on_done, 'meta': meta or {}, 't0': time.time()}
    _set(scene, busy=True, progress=0.0, status='Starting...', error='', job_kind=kind)
    if not bpy.app.timers.is_registered(_poll):
        bpy.app.timers.register(_poll, first_interval=_POLL_S, persistent=True)
    _redraw()
    return jid


def _read(path):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return None


def _render_progress(j):
    """Background renders print 'Fra:123'; turn the newest into a fraction."""
    try:
        with open(j['log'], 'rb') as f:
            f.seek(0, 2)
            n = f.tell()
            f.seek(max(0, n - 8000))
            tail = f.read().decode('utf-8', 'replace')
    except OSError:
        return None
    fr = re.findall(r'Fra:\s*(\d+)', tail)
    if not fr:
        return None
    m = j['meta']
    cur = int(fr[-1])
    tot = max(1, m['end'] - m['start'] + 1)
    return min(1.0, (cur - m['start']) / tot), cur


# v31: a job that builds into the scene ends in an undo step of its own. The scene is built in a timer, which
# pushes none: without it the first Command-Z after a song came in (a preset clicked, say) went back past the whole
# import, to the empty drop zone.
UNDO_KINDS = {'analysis': 'Mixxer: the song', 'channels': 'Mixxer: the song\'s channels',
              'notes': 'Mixxer: bass notes'}


def _undo_push(msg):
    try:
        wm = bpy.context.window_manager
        win = wm.windows[0] if wm and wm.windows else None
        if win is None:
            return
        with bpy.context.temp_override(window=win, screen=win.screen):
            bpy.ops.ed.undo_push(message=msg)
    except Exception as e:                  # (background Blender has no undo)
        print('Mixxer: no undo step for %s (%s)' % (msg, e))


def _poll():
    if not JOBS:
        return None
    from .output import rendering
    if rendering():                 # Blender is rendering this scene: results land after it
        return _POLL_S
    for jid, j in list(JOBS.items()):
        sc = _scene(j['scene'])
        rc = j['proc'].poll()
        if j['kind'] == 'render':
            pr = _render_progress(j)
            el = time.time() - j['t0']
            if pr:
                f, cur = pr
                eta = el / f * (1 - f) if f > 0.01 else None
                _set(sc, progress=f, status='Rendering frame %d of %d%s' % (
                    cur - j['meta']['start'] + 1, j['meta']['end'] - j['meta']['start'] + 1,
                    '' if eta is None else ' (%d:%02d left)' % (eta // 60, eta % 60)))
            st = {'done': rc is not None, 'error': None if rc in (None, 0) else 'render exited with %s' % rc}
        else:
            st = _read(j['status']) or {}
            if st:
                _set(sc, progress=float(st.get('progress', 0.0)), status=st.get('message', ''))
            if rc is not None and not st.get('done'):
                tail = ''
                try:
                    tail = open(j['log'], errors='replace').read()[-600:]
                except OSError:
                    pass
                st = {'done': True, 'error': 'the %s process stopped (exit %s). %s' % (j['kind'], rc, tail[-300:])}
        if st.get('done'):
            del JOBS[jid]
            err = st.get('error')
            if err:
                msg = err if len(err) < 300 else err.strip().splitlines()[-1]
                _set(sc, busy=busy(sc) if sc else False, error=msg[:500], status='Failed: ' + msg[:160])
            else:
                built = False
                try:
                    if j['on_done'] and sc is not None:
                        j['on_done'](sc, j, st)
                        built = j['kind'] in UNDO_KINDS
                except Exception as e:
                    import traceback
                    traceback.print_exc()
                    _set(sc, error=str(e)[:500], status='Failed: %s' % e)
                _set(sc, busy=busy(sc) if sc else False)
                if sc is not None and not sc.mixxer.error:
                    _set(sc, progress=1.0)
                if built and not busy(sc):          # (after the scene says it's done: an undo comes back to that)
                    _undo_push(UNDO_KINDS[j['kind']])
    _redraw()
    return _POLL_S if JOBS else None


def cancel_all(scene=None):
    for jid, j in list(JOBS.items()):
        if scene is None or j['scene'] == scene.name:
            try:
                j['proc'].terminate()
            except Exception:
                pass
            del JOBS[jid]
    if scene is not None:
        _set(scene, busy=False, status='Cancelled', progress=0.0)


# ------------------------------------------------------------------------------------ analysis
def start_analysis(scene, items, song_dir, cache_key, opts, on_done):
    job = {
        'inputs': items, 'out_dir': song_dir, 'status': os.path.join(song_dir, 'status.json'),
        'fps': int(opts.get('fps', 24)), 'separate': bool(opts.get('separate')), 'model': opts.get('model', 'htdemucs'),
        'device': 'auto', 'sep_site': paths.SITE, 'torch_home': paths.TORCH_HOME, 'hint_bpm': opts.get('hint_bpm'),
        'song_name': opts.get('song_name'), 'force_mode': opts.get('force_mode'),
        'downbeat_time': opts.get('downbeat_time'), 'cache_key': cache_key,
        'channel_overrides': opts.get('channel_overrides') or None,
        'force_bpm': opts.get('force_bpm'), 'beats_per_bar': int(opts.get('beats_per_bar') or 4),
        'beats_site': paths.SITE_BEATS, 'neural': opts.get('neural', True), 'grid': opts.get('grid') or {},
        'runtime': paths.RUNTIME, 'stemset': opts.get('stemset') or {}, 'drums_split': bool(opts.get('drums_split')),
    }
    os.makedirs(song_dir, exist_ok=True)
    try:
        paths.link_bundled()           # the app's packed weights, where Demucs and Beat This! look for them
    except Exception as e:
        print('Mixxer: link_bundled:', e)
    jp = os.path.join(song_dir, 'job.json')
    with open(jp, 'w') as f:
        json.dump(job, f, indent=1)
    cmd = paths.py_cmd(paths.PIPELINE, jp)
    return _launch('analysis', scene, cmd, job['status'], os.path.join(song_dir, 'log.txt'), on_done,
                   meta={'dir': song_dir})


def start_channels(scene, song_dir, specs, on_done, reset=False):
    """Re-detect some channels of the loaded song (Studio > Hit Detection) in a background process.
    reset: these are Mixxer's own specs (forget the song's tuning for them)."""
    job = {'mode': 'channels', 'out_dir': song_dir, 'status': os.path.join(song_dir, 'status_channels.json'),
           'specs': specs, 'reset': bool(reset)}
    jp = os.path.join(song_dir, 'job_channels.json')
    with open(jp, 'w') as f:
        json.dump(job, f, indent=1)
    cmd = paths.py_cmd(paths.PIPELINE, jp)
    return _launch('channels', scene, cmd, job['status'], os.path.join(song_dir, 'log_channels.txt'), on_done,
                   meta={'dir': song_dir})


# ------------------------------------------------------------------------------------ model downloads
def start_download(scene, model_id, on_done=None):
    """A splitting model's weights into Mixxer's runtime (sep/download.py), in the background with progress."""
    os.makedirs(paths.MODELS_DIR, exist_ok=True)
    st = os.path.join(paths.MODELS_DIR, 'download_status.json')
    cmd = paths.py_cmd(paths.DOWNLOADER, '--model', model_id, '--runtime', paths.RUNTIME, '--status', st)
    return _launch('download', scene, cmd, st, os.path.join(paths.MODELS_DIR, 'download.log'), on_done,
                   meta={'model': model_id})


# ------------------------------------------------------------------------------------ splitter install
def start_install(scene, models='htdemucs,htdemucs_6s', on_done=None):
    """The stem splitter into your runtime folder (never into the app: its packed copy stays as it is)."""
    os.makedirs(paths.RUNTIME, exist_ok=True)
    cmd = paths.py_cmd(paths.INSTALLER, '--site', paths.USER_SITE, '--torch-home', paths.USER_TORCH_HOME,
                       '--status', paths.INSTALL_STATUS, '--models', models)
    return _launch('install', scene, cmd, paths.INSTALL_STATUS, os.path.join(paths.RUNTIME, 'install_stdout.log'),
                   on_done)


def start_install_extra(scene, key, on_done=None, runtime=None):
    """An optional analysis model (sep/extras.py: 'basic_pitch' or 'clap') into its own folder of the runtime, in
    the background with progress (Cancel stops it; a stopped weights download resumes next time)."""
    from .sep import extras
    rt = runtime or paths.RUNTIME
    os.makedirs(rt, exist_ok=True)
    stp = extras.status_path(rt, key)
    what = extras.EXTRAS[key]['what']
    cmd = paths.py_cmd(paths.INSTALLER, '--what', what, '--runtime', rt, '--status', stp, '--site', paths.SITE)
    return _launch('install', scene, cmd, stp, os.path.join(rt, 'install_%s_stdout.log' % what), on_done,
                   meta={'extra': key})


def start_extra_job(scene, kind, script, song_dir, job, on_done=None):
    """Run an optional model's job on a song (engine/notesjob.py, engine/clapjob.py) in the background: its job
    file and status go into the song's folder."""
    os.makedirs(song_dir, exist_ok=True)
    jp = os.path.join(song_dir, 'job_%s.json' % kind)
    job = dict(job, status=os.path.join(song_dir, 'status_%s.json' % kind), song_dir=song_dir)
    with open(jp, 'w') as f:
        json.dump(job, f, indent=1)
    cmd = paths.py_cmd(script, jp)
    return _launch(kind, scene, cmd, job['status'], os.path.join(song_dir, 'log_%s.txt' % kind), on_done,
                   meta={'dir': song_dir})


def start_tempo_check(scene, root, out_dir, on_done=None, rerun=True):
    """The Tempo Check (engine/tempocheck.py) over every song in the song folder, in the background. It only reads
    the songs' folders; its job, status, log and report go into out_dir."""
    os.makedirs(out_dir, exist_ok=True)
    jp = os.path.join(out_dir, 'job.json')
    job = {'root': root, 'out': out_dir, 'status': os.path.join(out_dir, 'status.json'), 'rerun': bool(rerun)}
    with open(jp, 'w') as f:
        json.dump(job, f, indent=1)
    cmd = paths.py_cmd(paths.TEMPOCHECK, jp)
    return _launch('tempocheck', scene, cmd, job['status'], os.path.join(out_dir, 'log.txt'), on_done,
                   meta={'dir': out_dir})


def start_install_beats(scene, on_done=None):
    """Beat This! (the neural beat tracker): about 80 MB next to the splitter's PyTorch (see sep/install.py), into
    your runtime folder. It runs on the PyTorch Mixxer uses (the app's packed one when nothing is installed: the
    installer only adds PyTorch to a folder that lacks it, so the app is never written to)."""
    os.makedirs(paths.RUNTIME, exist_ok=True)
    cmd = paths.py_cmd(paths.INSTALLER, '--what', 'beats', '--site', paths.SITE, '--beats-site',
                       paths.USER_SITE_BEATS, '--torch-home', paths.USER_TORCH_HOME, '--status', paths.BEATS_STATUS)
    return _launch('install', scene, cmd, paths.BEATS_STATUS,
                   os.path.join(paths.RUNTIME, 'install_beats_stdout.log'), on_done)
