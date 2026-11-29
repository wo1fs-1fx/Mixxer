"""Record Machine Shots for a subject: the sampler job in a background Blender, its results cached on disk.

A shot is recorded once per subject shape: it is built round a box with the subject's proportions at the size of the
machine it was made on (so its distances, heights and lenses are the ones that were reviewed), and Mixxer scales the
recording to the subject. Recordings are kept in <Mixxer's cache folder>/_shots/<kit version>/ (a few hundred kB each), so the
second time a shot is used on a stage of the same shape it is there at once.

The job is a separate Blender process (bpy.app.binary_path, -b --factory-startup): your open file is never touched,
and Blender keeps its own settings (the BLENDER_USER_* folders are Mixxer's own: Mixxer.app sets them; anywhere else
they are pointed at Mixxer's folder before the job starts).
"""
import json
import math
import os
import subprocess
import time

import bpy

from . import HERE, KIT_VERSION, shot as shot_info
from .. import paths

JOB_SCRIPT = os.path.join(HERE, 'sample_job.py')
# the box of each machine the shots were made on (length along its front, width, height; shotlab.BOX)
MACHINE_BOX = {'KX033': (4.416, 1.674, 2.82), 'SCL1000': (2.756, 0.936, 1.42), 'JLG450AJ': (6.584, 2.358, 2.298),
               'E400AJPN': (6.726, 1.5, 1.92)}
STEPS = 8
JOB = {}
WAITING = {}         # scene name -> callback(scene) once the job is done
FAILED = {}          # recording key -> why it failed (not asked for again this session)
_DATA = {}           # path -> (mtime, data)


def cache_dir(scene):
    try:
        root = bpy.path.abspath(scene.mixxer.cache_dir) or paths.DEFAULT_CACHE
    except Exception:
        root = paths.DEFAULT_CACHE
    return os.path.join(root, '_shots', KIT_VERSION)


def norm(code, size):
    """(box size the shot is recorded on, scale back to the subject): the subject's proportions at the size of the
    machine the shot was made on (by the diagonal)."""
    s = shot_info(code) or {}
    mb = MACHINE_BOX.get(s.get('machine', 'SCL1000'), MACHINE_BOX['SCL1000'])
    L, W, H = (max(float(v), 0.02) for v in size)
    k = math.sqrt(sum(v * v for v in mb)) / math.sqrt(L * L + W * W + H * H)
    nb = tuple(round(v * k, 2) for v in (L, W, H))
    # the rounded box is what is recorded: scale back by its own diagonal
    back = math.sqrt(L * L + W * W + H * H) / math.sqrt(sum(v * v for v in nb))
    return nb, back


def key_of(code, nb):
    return '%s__%.2fx%.2fx%.2f' % (code.replace('/', '_'), nb[0], nb[1], nb[2])


def path_of(scene, code, nb):
    return os.path.join(cache_dir(scene), key_of(code, nb) + '.json')


def load(path):
    try:
        mt = os.path.getmtime(path)
    except OSError:
        return None
    hit = _DATA.get(path)
    if hit and hit[0] == mt:
        return hit[1]
    try:
        with open(path) as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None
    _DATA[path] = (mt, d)
    return d


def recorded(scene, code, size):
    """The recording of `code` for a subject of `size` (and the scale back to it), or (None, scale)."""
    nb, back = norm(code, size)
    return load(path_of(scene, code, nb)), back


def bg_env():
    """The environment for a background Blender that can never touch your own Blender's settings."""
    env = dict(os.environ)
    for k in ('PYTHONPATH', 'PYTHONHOME'):
        env.pop(k, None)
    if not env.get('BLENDER_USER_RESOURCES'):
        res = os.path.join(paths.APP_SUPPORT, 'blender')
        for var, sub in (('BLENDER_USER_CONFIG', 'config'), ('BLENDER_USER_SCRIPTS', 'scripts'),
                         ('BLENDER_USER_DATAFILES', 'datafiles'), ('BLENDER_USER_EXTENSIONS', 'extensions')):
            d = os.path.join(res, sub)
            os.makedirs(d, exist_ok=True)
            env[var] = d
        env['BLENDER_USER_RESOURCES'] = res
    return env


def running():
    p = JOB.get('proc')
    return p is not None and p.poll() is None


def progress():
    """(done, total, current code, errors) of the running or last job."""
    try:
        st = json.load(open(JOB['status']))
    except Exception:
        return 0, len(JOB.get('codes', [])), '', {}
    return st.get('done', 0), st.get('total', 0), st.get('current', ''), st.get('errors', {})


def _job_files(scene):
    d = os.path.join(cache_dir(scene), '_jobs')
    os.makedirs(d, exist_ok=True)
    stamp = '%d_%d' % (int(time.time() * 1000), os.getpid())
    return d, os.path.join(d, 'job_%s.json' % stamp), os.path.join(d, 'status_%s.json' % stamp), \
        os.path.join(d, 'log_%s.txt' % stamp)


def request(scene, codes, size, on_done=None, wait=False, timeout=600):
    """Record the shots in `codes` that are not recorded yet for `size`. Returns the codes still missing (being
    recorded now). wait: block until done (tests, background renders); else a timer calls on_done(scene)."""
    todo = []
    for c in dict.fromkeys(codes):
        if not c or shot_info(c) is None:
            continue
        nb, _ = norm(c, size)
        if load(path_of(scene, c, nb)) is None and key_of(c, nb) not in FAILED:
            todo.append((c, nb))
    if not todo:
        return []
    if running():
        if on_done is not None:
            WAITING[scene.name] = on_done
        # a job is recording other shots: once it is done the scene asks again
        return [c for c, _ in todo]
    d, jp, sp, lp = _job_files(scene)
    job = dict(steps=STEPS, status=sp, shots=[dict(code=c, size=list(nb), key=key_of(c, nb),
                                                   out=path_of(scene, c, nb)) for c, nb in todo])
    with open(jp, 'w') as f:
        json.dump(job, f)
    cmd = [bpy.app.binary_path, '-b', '--factory-startup', '--enable-autoexec', '--python', JOB_SCRIPT, '--', jp]
    log = open(lp, 'w')
    p = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, start_new_session=True, env=bg_env())
    JOB.clear()
    JOB.update(proc=p, status=sp, log=lp, job=jp, codes=[c for c, _ in todo], t0=time.time(), logf=log)
    if on_done is not None:
        WAITING[scene.name] = on_done
    if wait:
        try:
            p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            p.kill()
        _finish()
        return [c for c, nb in todo if load(path_of(scene, c, nb)) is None]
    if not bpy.app.timers.is_registered(_poll):
        bpy.app.timers.register(_poll, first_interval=0.2, persistent=True)
    return [c for c, _ in todo]


def _finish():
    """The job is over: its log closed, its job file gone, the shots it could not record remembered (so a shot
    that fails is not asked for again and again)."""
    try:
        st = json.load(open(JOB['status']))
        for c, why in (st.get('errors') or {}).items():
            for sh in json.load(open(JOB['job'])).get('shots', []):
                if sh['code'] == c:
                    FAILED[sh['key']] = why
    except Exception:
        pass
    if JOB.get('proc') is not None and JOB['proc'].poll() is not None and not os.path.exists(JOB.get('status', '')):
        try:                                            # the process died before it wrote anything
            for sh in json.load(open(JOB['job'])).get('shots', []):
                FAILED.setdefault(sh['key'], 'the recording job stopped (see %s)' % JOB.get('log', ''))
        except Exception:
            pass
    lf = JOB.pop('logf', None)
    if lf is not None:
        try:
            lf.close()
        except Exception:
            pass
    for k in ('job',):
        try:
            os.remove(JOB[k])
        except Exception:
            pass


def last_errors():
    out = dict(FAILED)
    out.update(progress()[3])
    return out


def _poll():
    if running():
        _tag()
        return 0.25
    _finish()
    calls = dict(WAITING)
    WAITING.clear()
    for name, fn in calls.items():
        sc = bpy.data.scenes.get(name)
        if sc is not None and fn is not None:
            try:
                fn(sc)             # (may start the next job: shots asked for while this one ran)
            except Exception as e:
                import traceback
                traceback.print_exc()
                print('Mixxer shots: after recording:', e)
    _tag()
    return 0.25 if (running() or WAITING) else None


def _tag():
    try:
        for w in bpy.context.window_manager.windows:
            for a in w.screen.areas:
                if a.type in ('VIEW_3D', 'PROPERTIES', 'SEQUENCE_EDITOR', 'DOPESHEET_EDITOR', 'NODE_EDITOR'):
                    a.tag_redraw()
    except Exception:
        pass
