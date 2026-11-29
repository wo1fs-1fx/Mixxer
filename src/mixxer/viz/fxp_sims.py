"""v40: six of FX Playlist's simulation presets (smoke, steam, liquid) as Mixxer presets.

Of the twelve the package keeps that need a baked simulation, the user kept six on the review page (13 November):
Cryo Tube, Dry Ice / Mist, Melt, Fill a Shape with Smoke, Spooky Smoke and Coffee Steam. They come in like the
other FX Playlist presets (fxplaylist.build: the scene whole, its camera, world, light, grade and glow, and its
engine - Cycles on the GPU for five, EEVEE for Dry Ice), and two things are their own:

  The cache ("lets just have it load blank and users have to generate it the first time ... u make the call"): none
    ships. The first time one is put on, Mixxer bakes its shot in a Blender of its own (engine/simbake.py: the scene
    from the package's file as it was made, at its own resolution - 10 to 40 s on an M4 Pro), into Mixxer's folder:
        ~/Library/Application Support/Mixxer/sim_cache/<key>/shot/   (stamp.json last: a stopped bake has none)
    and every song uses that one bake. Until it is done the scene shows without its smoke, the status bar says it is
    baking; in a background Blender (renders, tests) the bake is waited for. MX_SIM_CACHE moves the folder.
  On the music: a shot plays once (4 to 12 s), so it starts again on the bar lines - every 2, 4, 8 or 16 bars, the
    fewest that fit the shot (or the part of it worth seeing: Dry Ice's first 140 frames) - and holds its last frame
    until then. A fluid's cache offset cannot be keyed
    (cache_frame_offset is not animatable), so the song gets a cache of its own made of links: frame F of the song's
    folder (sim_cache/<key>/songs/<id>/) is a link to the shot's frame for F. What else moves in the shot (the Cryo
    Tube's glass lifting) is keyed for the song from its own animation at the same shot frames. Nothing runs at
    render time: links and keys.
"""
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import time

import bpy

TAG = 'mx_fxp'
SIMS = {
    'sim_cryo_tube': {
        'name': 'Cryo Tube', 'scene': 'Cryo Tube', 'shot': (50, 200), 'gallery': 'SCENES',
        'desc': 'A tube full of cold smoke on a lit plinth: the glass lifts, the smoke rolls out over the floor and '
                'uncovers the figure inside (Cycles; baked the first time it is used). It starts again on the bar '
                'line.'},
    'sim_dry_ice': {
        'name': 'Dry Ice / Mist', 'scene': 'Dry Ice / Mist', 'shot': (1, 200), 'play': 140, 'gallery': 'SCENES',
        'desc': 'Heavy dry-ice mist pours out of a bowl, over the table\'s edge and along the floor, then thins away '
                '(EEVEE; baked the first time it is used). It starts again on the bar line.'},
    'sim_melt': {
        'name': 'Melt', 'scene': 'Melt', 'shot': (1, 108), 'gallery': 'SCENES',
        'desc': 'A chrome head that holds, then melts into a liquid puddle (a FLIP liquid, Cycles; baked the first '
                'time it is used). It stands up again on the bar line.'},
    'sim_smoke_fill': {
        'name': 'Fill a Shape with Smoke', 'scene': 'Fill a Shape with Smoke', 'shot': (1, 110),
        'gallery': 'SCENES',
        'desc': 'Smoke pours into a glass head and fills it (Cycles; baked the first time it is used). It empties and '
                'fills again on the bar line.'},
    'sim_spooky_smoke': {
        'name': 'Spooky Smoke', 'scene': 'Spooky Smoke', 'shot': (1, 160), 'gallery': 'SCENES',
        'desc': 'Green smoke curling up from a dark head\'s eyes and crown, stirred by turbulence (Cycles; baked the '
                'first time it is used). It starts again on the bar line.'},
    'sim_steam': {
        'name': 'Coffee Steam', 'scene': 'Coffee Steam', 'shot': (1, 300), 'gallery': 'SCENES',
        'desc': 'Steam rising off a cup of coffee and bending in a draught (Cycles; baked the first time it is used). '
                'It starts again on the bar line.'},
}
BAR_CHOICES = (2, 4, 8, 16)
KEEP_SONGS = 4                  # song folders kept for each preset (the newest)
_JOBS = {}


def preset_key(key):
    return 'FXP_SIM_' + key[4:].upper()


def is_sim(key):
    return key in SIMS


def current(scene=None):
    sc = scene or bpy.context.scene
    k = sc.get(TAG, '')
    return k if k in SIMS else ''


# ------------------------------------------------------------------------------------ where the bake lives
def cache_root():
    env = os.environ.get('MX_SIM_CACHE')
    if env:
        return env
    from .. import paths
    return os.path.join(paths.APP_SUPPORT, 'sim_cache')


def shot_dir(key):
    return os.path.join(cache_root(), key, 'shot')


def stamp_path(key):
    return os.path.join(shot_dir(key), 'stamp.json')


def stamp(key):
    try:
        with open(stamp_path(key)) as f:
            return json.load(f)
    except Exception:
        return None


def baked(key):
    """The shot is baked, by this Blender from this package file, and its files are there."""
    from . import fxplaylist as F
    st = stamp(key)
    if not st:
        return False
    try:
        if st.get('lib_size') != os.path.getsize(F.LIB) or st.get('blender') != bpy.app.version_string:
            return False
    except OSError:
        return False
    for d in (st.get('domains') or {}).values():
        p = os.path.join(shot_dir(key), d['dir'], 'data')
        if not os.path.isdir(p) or len([f for f in os.listdir(p) if not f.startswith('.')]) < d['files'].get(
                'data', 1):
            return False
    return bool(st.get('domains'))


def baking(key=None):
    return any(k == key or key is None for k in _JOBS)


# ------------------------------------------------------------------------------------ the bake
def _cmd(key):
    from . import fxplaylist as F
    script = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'engine', 'simbake.py')
    return [bpy.app.binary_path, '-b', '--factory-startup', '--disable-autoexec', '--python', script, '--', F.LIB,
            SIMS[key]['scene'], shot_dir(key), stamp_path(key)]


def _env():
    env = dict(os.environ)
    for k in ('PYTHONPATH', 'PYTHONHOME'):
        env.pop(k, None)
    return env


def bake(key, scene=None, wait=None):
    """Bake the shot (once for every song): in the background while Blender is open (the status bar follows it),
    waited for in a background Blender. -> True if it is baked now or started."""
    if key in _JOBS:
        return True
    d = shot_dir(key)
    if os.path.isdir(d):
        shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d, exist_ok=True)
    wait = bpy.app.background if wait is None else wait
    log_p = os.path.join(d, 'bake_log.txt')
    sc = scene or bpy.context.scene
    if wait:
        with open(log_p, 'w') as log:
            subprocess.run(_cmd(key), stdout=log, stderr=subprocess.STDOUT, cwd=d, env=_env(), timeout=3600)
        ok = baked(key)
        if ok and sc is not None and current(sc) == key:
            link(sc, key)
        return ok
    log = open(log_p, 'w')
    p = subprocess.Popen(_cmd(key), stdout=log, stderr=subprocess.STDOUT, cwd=d, env=_env(), start_new_session=True)
    _JOBS[key] = {'proc': p, 'log': log, 't0': time.time(), 'scene': sc.name if sc else '',
                  'frames': SIMS[key]['shot'][1]}
    _status(sc, 'Baking %s (first time only)' % SIMS[key]['name'], 0.0, True)
    if not bpy.app.timers.is_registered(_poll):
        bpy.app.timers.register(_poll, first_interval=0.5, persistent=True)
    return True


def cancel(scene=None):
    """Stop the bakes running (Cancel, under the progress bar): the shot is left unbaked, its part-files gone, and it
    bakes the next time the preset is put on. -> how many were stopped"""
    n = 0
    for key, j in list(_JOBS.items()):
        if scene is not None and j['scene'] != scene.name:
            continue
        p = j['proc']
        try:
            p.terminate()
            p.wait(timeout=5)
        except Exception:
            try:
                p.kill()
            except Exception:
                pass
        try:
            j['log'].close()
        except Exception:
            pass
        del _JOBS[key]
        shutil.rmtree(shot_dir(key), ignore_errors=True)
        _status(bpy.data.scenes.get(j['scene']), 'Baking %s stopped: it bakes the next time it is put on' %
                SIMS[key]['name'], 0.0, False)
        n += 1
    return n


def on_load(sc):
    """A file opened with a simulation preset on: the song's links again if they are gone (pruned for other songs,
    or another Mac), or the bake if this Mac has none (waited for in a background Blender, so a render from the
    command line has its smoke). -> frames linked"""
    key = current(sc)
    if not key or not _domains(sc):
        return 0
    if not baked(key):
        if not baking(key):
            bake(key, sc)
        return 0
    try:
        info = json.loads(sc.get('mx_fxp_sim', '{}') or '{}')
    except Exception:
        info = {}
    d = info.get('song_dir', '')
    if d and os.path.exists(os.path.join(d, '.ready')) and all(
            bpy.path.abspath(md.domain_settings.cache_directory).startswith(d) for _o, md in _domains(sc)):
        return 0
    return link(sc, key)


def _status(sc, msg, progress=None, busy=None):
    st = getattr(sc, 'mixxer', None) if sc is not None else None
    if st is None:
        return
    for k, v in (('status', msg), ('progress', progress), ('busy', busy)):
        if v is None:
            continue
        try:
            setattr(st, k, v)
        except Exception:
            pass


def _baked_frames(key):
    n = 0
    root = shot_dir(key)
    try:
        for dn in os.listdir(root):
            p = os.path.join(root, dn, 'data')
            if os.path.isdir(p):
                n = max(n, len([f for f in os.listdir(p) if not f.startswith('.')]))
    except OSError:
        pass
    return n


def _poll():
    for key, j in list(_JOBS.items()):
        sc = bpy.data.scenes.get(j['scene'])
        rc = j['proc'].poll()
        if rc is None:
            f = _baked_frames(key) / float(max(1, j['frames']))
            _status(sc, 'Baking %s (first time only)' % SIMS[key]['name'], min(0.99, f))   # (the bar shows how far)
            continue
        del _JOBS[key]
        try:
            j['log'].close()
        except Exception:
            pass
        if baked(key):
            if sc is not None and current(sc) == key:
                link(sc, key)
            _status(sc, '%s baked in %.0f s, kept for every song' % (SIMS[key]['name'], time.time() - j['t0']),
                    1.0, False)
        else:
            _status(sc, 'Baking %s failed (see %s)' % (SIMS[key]['name'], os.path.join(shot_dir(key),
                                                                                     'bake_log.txt')), 0.0, False)
    try:
        for w in bpy.context.window_manager.windows:
            for a in w.screen.areas:
                a.tag_redraw()
    except Exception:
        pass
    return 0.5 if _JOBS else None


# ------------------------------------------------------------------------------------ the shot on the music
def _domains(sc):
    from . import fxplaylist as F
    coll = bpy.data.collections.get(F.COLL)
    if coll is None:
        return []
    return [(o, m) for o in coll.all_objects for m in o.modifiers if m.type == 'FLUID' and m.fluid_type == 'DOMAIN']


def _song(sc):
    """(first frame, phase per frame) of the song baked into the scene, or None."""
    import numpy as np
    from . import fxplaylist as F
    from . import fxp_edits
    vals = F.song_values(sc)
    if not vals:
        return None
    ph = np.asarray(vals['phase'], np.float64)
    n = len(ph)
    try:
        n = min(n, int(json.loads(sc.get('mixxer_song', '{}')).get('n_frames') or n))
    except Exception:
        pass
    if n < 2:
        return None
    return F._start(sc), fxp_edits._unwrap(ph[:n])


def mapping(sc, key):
    """[(scene frame, shot frame)] for the song: the shot from its start on every N bars' line (the fewest of 2, 4,
    8, 16 bars that are as long as the shot), holding its last frame between; no song: the shot once, then held.
    -> (pairs, bars)"""
    import numpy as np
    s0, s1 = SIMS[key]['shot']
    L = s1 - s0 + 1
    play = int(SIMS[key].get('play', L))     # (the part worth seeing: Dry Ice's mist has thinned away after 140)
    song = _song(sc)
    if song is None:
        f0 = sc.frame_start
        n = max(L, sc.frame_end - sc.frame_start + 1)
        return [(f0 + i, s0 + min(i, L - 1)) for i in range(n)], 0
    start, ph = song
    n = len(ph)
    span = ph[-1] - ph[0]
    per_bar = (n - 1) / span if span > 1e-6 else float(sc.render.fps) * 2.0
    bars = next((b for b in BAR_CHOICES if b * per_bar >= 0.95 * play), BAR_CHOICES[-1])
    first = math.ceil(ph[0] - 1e-6)
    sec = np.maximum(0, np.floor((ph - first) / bars + 1e-9)).astype(np.int64)
    begin = np.zeros(n, np.int64)
    cut = np.flatnonzero(np.diff(sec) != 0) + 1
    marks = np.concatenate([[0], cut])
    begin[marks] = marks
    begin = np.maximum.accumulate(begin)
    el = np.arange(n) - begin
    shot = s0 + np.minimum(el, L - 1)
    return [(int(start + i), int(shot[i])) for i in range(n)], bars


_FRAME = re.compile(r'^(.*_)(\d+)(\.[A-Za-z0-9.]+)$')


def _song_dir(sc, key, pairs):
    sig = hashlib.md5(json.dumps([sc.get('mixxer_dir', ''), pairs[0], pairs[-1], len(pairs),
                                  [p[1] for p in pairs[::7]]]).encode()).hexdigest()[:12]
    return os.path.join(cache_root(), key, 'songs', sig)


def _prune(key, keep_dir):
    root = os.path.join(cache_root(), key, 'songs')
    try:
        ds = sorted((os.path.join(root, d) for d in os.listdir(root)), key=os.path.getmtime, reverse=True)
    except OSError:
        return
    for d in ds[KEEP_SONGS:]:
        if os.path.realpath(d) != os.path.realpath(keep_dir):
            shutil.rmtree(d, ignore_errors=True)


def link(sc, key):
    """The song's cache: a folder of links, frame F of the song to the shot's frame for it (mapping); every domain
    of the preset reads it; what else moves in the shot keyed the same way. -> frames linked (0: not baked yet)."""
    st = stamp(key)
    doms = _domains(sc)
    if not st or not doms:
        return 0
    pairs, bars = mapping(sc, key)
    out = _song_dir(sc, key, pairs)
    ready = os.path.join(out, '.ready')
    stamp_dirs = [d['dir'] for d in st['domains'].values()]
    if not os.path.exists(ready):
        if os.path.isdir(out):
            shutil.rmtree(out, ignore_errors=True)
        for dn in stamp_dirs:
            src_root = os.path.join(shot_dir(key), dn)
            for sub in sorted(os.listdir(src_root)):
                sp = os.path.join(src_root, sub)
                if not os.path.isdir(sp):
                    continue
                by_frame = {}
                for f in os.listdir(sp):
                    m = _FRAME.match(f)
                    if m and not f.startswith('.'):
                        by_frame[int(m.group(2))] = (m.group(1), m.group(3), f)
                dp = os.path.join(out, dn, sub)
                os.makedirs(dp, exist_ok=True)
                for fr, sf in pairs:
                    hit = by_frame.get(sf)
                    if hit is None:
                        continue
                    pre, ext, name = hit
                    os.symlink(os.path.join(sp, name), os.path.join(dp, '%s%04d%s' % (pre, fr, ext)))
        with open(ready, 'w') as f:
            json.dump({'key': key, 'frames': [pairs[0][0], pairs[-1][0]], 'bars': bars}, f)
    os.utime(out)
    _prune(key, out)
    for i, (o, md) in enumerate(doms):
        dn = stamp_dirs[min(i, len(stamp_dirs) - 1)]
        d = md.domain_settings
        if d.cache_type != 'ALL':           # (its update frees the cache folder's files: only before the folder
            d.cache_type = 'ALL'            # is set, and only if it must change)
        d.cache_directory = os.path.join(out, dn)
        d.cache_frame_start = pairs[0][0]
        d.cache_frame_end = pairs[-1][0]
        o.update_tag(refresh={'DATA'})
    _key_motion(sc, key, pairs)
    sc['mx_fxp_sim'] = json.dumps({'key': key, 'bars': bars, 'song_dir': out, 'frames': [pairs[0][0], pairs[-1][0]]})
    return len(pairs)


def _key_motion(sc, key, pairs):
    """What moves in the shot besides the smoke (its own keys, not those that only steer the bake) keyed for the
    song at the same shot frames as the cache (the shot's keys kept in mx_sim_keys, to key the next song from)."""
    import numpy as np
    from .. import bake
    from . import fxplaylist as F
    coll = bpy.data.collections.get(F.COLL)
    if coll is None:
        return 0
    frames = np.asarray([p[0] for p in pairs], np.float32)
    shot = np.asarray([p[1] for p in pairs], np.float64)
    n = 0
    for o in list(coll.all_objects):
        ad = o.animation_data
        if ad is None or ad.action is None:
            continue
        act = ad.action
        src = act.get('mx_sim_src')
        if src is None:
            # (the first time: the shot's own curves, kept as plain lists, to key every song from)
            keep = {}
            s0_, s1_ = SIMS[key]['shot']
            for fc in bake._fcurves(o):
                if fc.data_path.startswith(('modifiers[', 'field.')):
                    continue            # (flows going on and off, forces: only the bake reads them)
                keep['%s|%d' % (fc.data_path, fc.array_index)] = [round(float(fc.evaluate(float(f))), 5)
                                                                    for f in range(s0_, s1_ + 1)]
            if not keep:                # (nothing that shows: its keys only steered the bake - they go)
                o.animation_data_clear()
                if act.users == 0:
                    bpy.data.actions.remove(act)
                continue
            act['mx_sim_src'] = json.dumps(keep)
            src = act['mx_sim_src']
        keep = json.loads(src)
        if not keep:
            continue
        for fc in list(bake._fcurves(o)):       # (the bake's own curves are no use in the song)
            if fc.data_path.startswith(('modifiers[', 'field.')):
                bake._fcurves(o).remove(fc)
        s0 = SIMS[key]['shot'][0]
        fcs = bake._fcurves(o)
        for k, vals in keep.items():
            path, idx = k.rsplit('|', 1)
            v = np.asarray(vals, np.float64)
            y = v[np.clip(shot.astype(np.int64) - s0, 0, len(v) - 1)].astype(np.float32)
            old = fcs.find(path, index=int(idx))
            if old is not None:
                fcs.remove(old)
            fc = fcs.new(path, index=int(idx))
            m = len(frames)
            fc.keyframe_points.add(m)
            co = np.empty(2 * m, np.float32)
            co[0::2] = frames
            co[1::2] = y
            fc.keyframe_points.foreach_set('co', co)
            fc.keyframe_points.foreach_set('interpolation', np.ones(m, dtype=np.int32))
            fc.update()
            n += 1
    return n


def setup(sc, key, wait=None):
    """After fxplaylist.build brought the scene: Cycles on the GPU when it renders with Cycles, and the cache - the
    song's links if the shot is baked, else the bake (then the links)."""
    if sc.render.engine == 'CYCLES':
        _gpu(sc)
    if baked(key):
        return link(sc, key)
    bake(key, sc, wait=wait)
    return 0


def _gpu(sc):
    try:
        pr = bpy.context.preferences.addons['cycles'].preferences
        if pr.compute_device_type == 'NONE':
            for kind in ('METAL', 'OPTIX', 'CUDA', 'HIP', 'ONEAPI'):
                try:
                    pr.compute_device_type = kind
                except Exception:
                    continue
                pr.get_devices()
                if any(d.type != 'CPU' for d in pr.devices):
                    for d in pr.devices:
                        d.use = d.type != 'CPU'
                    break
                pr.compute_device_type = 'NONE'
        if pr.compute_device_type != 'NONE':
            sc.cycles.device = 'GPU'
    except Exception as e:
        print('Mixxer FX Playlist sims: GPU:', e)


def build(R, key):
    from . import fxplaylist as F
    if not F.build(R, key):
        return False
    sc = bpy.context.scene
    try:
        setup(sc, key)
    except Exception as e:
        import traceback
        traceback.print_exc()
        print('Mixxer FX Playlist %s: its cache: %r' % (key, e))
    return True


def rekey(sc):
    """A new song: the shot's links and keys for it."""
    key = current(sc)
    if not key or not baked(key):
        return 0
    return link(sc, key)


def draw_settings(L, sc):
    key = current(sc)
    if not key:
        return
    st = stamp(key)
    box = L.box()
    col = box.column(align=True)
    if key in _JOBS:
        col.label(text='Baking its simulation (first time only)...', icon='TIME')
    elif st and baked(key):
        mb = sum(d.get('mb', 0.0) for d in st['domains'].values())
        col.label(text='Simulation baked (%.0f s, %.0f MB), kept for every song' % (st.get('secs', 0.0), mb),
                  icon='CHECKMARK')
        info = {}
        try:
            info = json.loads(sc.get('mx_fxp_sim', '{}'))
        except Exception:
            pass
        if info.get('bars'):
            col.label(text='The shot starts again every %d bars' % info['bars'], icon='FILE_REFRESH')
    else:
        col.label(text='Not baked yet', icon='ERROR')
    col.operator('mixxer.fxp_sim_bake', text='Bake Again', icon='FILE_REFRESH')
