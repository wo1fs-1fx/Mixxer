"""Camera previews for the Studio's camera tracks: what the camera sees, bar by bar, in Solid mode.

A background Blender renders the scene's camera with the Workbench engine (Solid shading) in the middle of every bar
of the song, plus a dozen frames of every section for the hover preview, into one image (an atlas) in the song's
folder (_camstrip/). It works on a copy of the scene written with bpy.data.libraries.write: your open file is never
touched, and nothing is saved into it (the atlas is an image with no users, loaded from the song's folder).

The Cameras track draws the bars' frames along the song (like Logic's movie track), the camera lines draw them where
each camera is on, and a camera's frames play while the mouse is over it. The previews are made again a couple of seconds after something that changes the
picture (the section cameras, a lap, Drum Cam, the orbit, a Look, a set, a visualizer slider), while the Studio shows the Camera track and nothing plays; the Camera track's refresh button makes them now.
"""
import atexit
import json
import math
import os
import subprocess
import time

import bpy

from . import bake, transport

JOB_SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'shots', 'strip_job.py')
IMG = '.MX Camera Previews'
THUMB_H = 108
COLS = 16
HOVER_N = 12
DELAY = 2.0                      # seconds of quiet after a change before the previews are made again
JOB = {}                         # the running job: proc, scene, gen, index path, log
STATE = {}                       # scene name -> dict(gen, index (dict), path, loaded mtime)
GEN = {}                         # scene name -> how many changes so far (this session)
DIRTY = {}                       # scene name -> when the picture last changed
SEEN = {'t': 0.0, 'scene': ''}   # the Studio drew the Camera track (its filmstrip) at t
HOVER = {'t': 0.0, 'index': -1, 'area': None}
_T = {'on': False}
IGNORE_PREFIX = ('MX_DATA', 'AUDIO_CTRL', 'L_Beat_', 'MX_BeatLights', '.MX', 'MX_Strip', 'L_Lights_', 'MX_Lights')


# ====================================================================================== what changed
TOUCHES = []                     # the last few reasons the previews were asked for again (tests read them)
QUIET = {'until': 0.0}           # this module's own writes and loads (they tag the scene's collection) don't count


def touch(scene, why='edit'):
    """Something changed the picture: new previews a moment from now."""
    if scene is None:
        return
    GEN[scene.name] = GEN.get(scene.name, 0) + 1
    DIRTY[scene.name] = time.time()
    TOUCHES.append((round(time.time(), 2), why))
    del TOUCHES[:-40]
    _ensure_timer()


@bpy.app.handlers.persistent
def _on_depsgraph(scene, depsgraph=None):
    """Edits that change what the camera sees (objects, materials, node groups, the world, cameras, keys); not the
    song's data objects, the beat lights or this module's own image."""
    if depsgraph is None or not scene.get('mixxer_song') or scene.get('mx_live') or _playing() or \
            time.time() < QUIET['until']:
        return
    try:
        for u in depsgraph.updates:
            idb = u.id
            if isinstance(idb, (bpy.types.Scene, bpy.types.Image, bpy.types.Text, bpy.types.WindowManager,
                                bpy.types.Screen, bpy.types.Sound, bpy.types.Light)):
                continue
            name = getattr(idb, 'name', '')
            if name.startswith(IGNORE_PREFIX):
                continue
            if isinstance(idb, bpy.types.Object):
                if idb.type == 'LIGHT':
                    continue
                if not (u.is_updated_geometry or u.is_updated_transform):
                    continue
            if isinstance(idb, bpy.types.NodeTree) and getattr(idb, 'bl_idname', '') == 'MixxerScopeTree':
                continue
            if isinstance(idb, bpy.types.Collection) and (getattr(idb, 'is_embedded_data', False) or
                                                           name == 'Scene Collection'):
                continue                    # (tagged by writing a copy of the scene; objects say what changed)
            touch(scene, '%s %s%s%s' % (type(idb).__name__, name, ' geometry' if u.is_updated_geometry else '',
                                        ' transform' if u.is_updated_transform else ''))
            return
    except Exception:
        pass


# ====================================================================================== the frames
def thumb_size(scene):
    r = scene.render
    ax = r.resolution_x * r.pixel_aspect_x
    ay = max(1.0, r.resolution_y * r.pixel_aspect_y)
    w = int(round(THUMB_H * ax / ay))
    return max(54, min(240, w)), THUMB_H


def frames_for(scene):
    """[frames], map: the middle of every bar of the song (the filmstrip), then HOVER_N frames of every camera that
    is on somewhere (the hover preview, by the camera's uid: where it first comes on, its first lap of it, the first
    4 bars of a Drum Cam camera, all of it for beat lights on Mixxer's own camera or an Empty Camera)."""
    info = bake.song_cached(scene) or {}
    fs, fe = scene.frame_start, scene.frame_end
    dur = float(info.get('duration') or (fe - transport.start_frame(scene)) / transport.fps(scene))
    b0 = int(math.floor(transport.bar_position(scene, 0.0)))
    b1 = int(math.ceil(transport.bar_position(scene, dur)))
    frames = []
    for k in range(b0, b1):
        f = transport.frame_at(scene, transport.time_at_bar(scene, k + 0.5))
        frames.append(min(max(f, fs), fe))
    hover = {}
    from . import sectioncams as SCM
    prog = SCM.resolve(scene)
    for it in SCM.blocks(scene):
        on = [(a, e) for a, e, u in prog if u == it.uid]
        if not on:
            continue                                  # (never on: another camera covers all of it)
        Ba, Be = on[0]
        span = Be - Ba
        if it.drum or it.bpmcam:
            span = min(span, 4.0)
        elif it.shot:
            li = SCM.lap_info(scene, it.uid)
            if li is not None:
                span = min(span, max(1.0, li[1]))
        hover[str(it.uid)] = [len(frames), HOVER_N]
        for j in range(HOVER_N):
            t = transport.time_at_bar(scene, Ba + span * (j + 0.5) / HOVER_N)
            frames.append(min(max(transport.frame_at(scene, t), fs), fe))
    return frames, dict(bar0=b0, nbars=b1 - b0, hover=hover)


# ====================================================================================== the job
def _dir(scene):
    d = scene.get('mixxer_dir', '')
    if not d:
        return ''
    return os.path.join(bpy.path.abspath(d), '_camstrip')


def running():
    p = JOB.get('proc')
    return p is not None and p.poll() is None


def stop():
    p = JOB.get('proc')
    if p is not None and p.poll() is None:
        try:
            if JOB.get('paused'):
                _pause(False)
            p.kill()
        except Exception:
            pass
    lf = JOB.pop('logf', None)
    if lf is not None:
        try:
            lf.close()
        except Exception:
            pass
    blend = JOB.get('blend')
    if blend and os.path.exists(blend):
        try:
            os.remove(blend)
        except OSError:
            pass
    JOB.clear()


def start(scene, wait=False, timeout=900):
    """Render the previews for the scene as it is now (a copy of it, in a background Blender)."""
    from .shots import sampler
    out = _dir(scene)
    if not out or not scene.get('mixxer_song'):
        return False
    stop()
    os.makedirs(out, exist_ok=True)
    stamp = '%d' % int(time.time() * 1000)
    blend = os.path.join(out, 'scene_%s.blend' % stamp)
    QUIET['until'] = time.time() + 1.0
    try:
        bpy.data.libraries.write(blend, {scene}, path_remap='ABSOLUTE', compress=False)
    except Exception as e:
        print('Mixxer camera previews: could not copy the scene:', e)
        return False
    frames, mp = frames_for(scene)
    w, h = thumb_size(scene)
    spec = dict(scene=scene.name, frames=frames, map=mp, w=w, h=h, cols=COLS, out_dir=out,
                atlas='strip_%s.jpg' % stamp, index='strip_%s.json' % stamp, sig=stamp, delete_blend=True,
                gen=GEN.get(scene.name, 0))
    sp = os.path.join(out, 'job_%s.json' % stamp)
    with open(sp, 'w') as f:
        json.dump(spec, f)
    log_p = os.path.join(out, 'log_%s.txt' % stamp)
    log = open(log_p, 'w')
    cmd = [bpy.app.binary_path, '-b', '--factory-startup', blend, '--python', JOB_SCRIPT, '--', sp]
    p = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, start_new_session=True, env=sampler.bg_env())
    JOB.update(proc=p, scene=scene.name, gen=GEN.get(scene.name, 0), index=os.path.join(out, spec['index']),
               spec=sp, blend=blend, log=log_p, logf=log, t0=time.time(), n=len(frames), sig=stamp)
    if wait:
        try:
            p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            p.kill()
        _poll_job()
        return True
    _ensure_timer()
    return True


def _read(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _load(scene, idx_path, gen):
    """Show an atlas: (re)load its image when it has grown."""
    d = _read(idx_path)
    if not d or not d.get('done'):
        return False
    st = STATE.get(scene.name) or {}
    atlas = os.path.join(os.path.dirname(idx_path), d['atlas'])
    if not os.path.exists(atlas):
        return False
    mt = os.path.getmtime(atlas)
    if st.get('path') == idx_path and st.get('mtime') == mt and st.get('done') == d['done']:
        return True
    img = bpy.data.images.get(IMG)
    QUIET['until'] = time.time() + 1.0
    try:
        if img is not None and bpy.path.abspath(img.filepath) == atlas:
            img.reload()
        else:
            if img is not None:
                bpy.data.images.remove(img)
            img = bpy.data.images.load(atlas, check_existing=False)
            img.name = IMG
            img.colorspace_settings.name = 'Non-Color'
    except Exception as e:
        print('Mixxer camera previews: could not load', atlas, e)
        return False
    STATE[scene.name] = dict(gen=gen, index=d, path=idx_path, mtime=mt, done=d['done'])
    if d.get('finished'):
        scene['mx_strip_index'] = os.path.basename(idx_path)
        _prune(os.path.dirname(idx_path), keep=os.path.basename(idx_path))
    _tag()
    return True


def _prune(out, keep):
    """Older previews of this song go: the one shown and the one being made stay."""
    keep_sig = keep[len('strip_'):].split('.')[0]
    run_sig = JOB.get('sig')
    for fn in os.listdir(out):
        if not fn.startswith(('strip_', 'job_', 'log_', 'scene_', '_tile_')):
            continue
        sig = fn.split('_', 1)[1].split('.')[0].split('_')[0]
        if sig in (keep_sig, run_sig):
            continue
        try:
            os.remove(os.path.join(out, fn))
        except OSError:
            pass


def _poll_job():
    if not JOB:
        return
    sc = bpy.data.scenes.get(JOB.get('scene', ''))
    if sc is not None:
        # the first previews show as they come; new ones replace whole previews only once they are all there
        d = _read(JOB['index'])
        full = bool(((STATE.get(sc.name) or {}).get('index') or {}).get('finished'))
        if d and (d.get('finished') or not full):
            _load(sc, JOB['index'], JOB['gen'])
    if not running():
        try:
            os.remove(JOB.get('spec', ''))
        except OSError:
            pass
        lf = JOB.pop('logf', None)
        if lf is not None:
            try:
                lf.close()
            except Exception:
                pass
        if sc is not None and not ((STATE.get(sc.name) or {}).get('index') or {}).get('finished'):
            print('Mixxer camera previews: the job stopped early (see %s)' % JOB.get('log'))
            st = STATE.setdefault(sc.name, dict(gen=-1, index=None))
            st['gen'] = -1
            st['failed'] = time.time()
            st['fails'] = st.get('fails', 0) + 1
            st['fail_gen'] = JOB.get('gen')
            try:
                with open(JOB.get('log', '')) as f:
                    lines = [x.strip() for x in f.read().splitlines() if x.strip()]
                st['error'] = next((x for x in reversed(lines) if 'Error' in x or 'error' in x), lines[-1])[:120]
            except Exception:
                st['error'] = 'the preview job stopped'
        blend = JOB.get('blend')
        if blend and os.path.exists(blend):
            try:
                os.remove(blend)
            except OSError:
                pass
        JOB.clear()


def error(scene):
    """Why the last previews could not be made ('' when they could)."""
    st = STATE.get(scene.name) or {}
    return st.get('error', '') if st.get('fails') else ''


def progress(scene):
    """(frames done, frames in all, running) of the previews for this scene."""
    if JOB and JOB.get('scene') == scene.name:
        d = _read(JOB['index']) or {}
        return int(d.get('done', 0)), int(JOB.get('n', 0)), running()
    st = STATE.get(scene.name) or {}
    d = st.get('index') or {}
    return int(d.get('done', 0)), int(d.get('n', 0)), False


# ====================================================================================== the timer
def _ensure_timer():
    if not _T['on']:
        _T['on'] = True
        bpy.app.timers.register(_tick, first_interval=0.5, persistent=True)


def _playing():
    try:
        return bool(bpy.context.screen and bpy.context.screen.is_animation_playing)
    except Exception:
        return False


def _pause(on):
    """Playback and renders get the machine: the preview job is paused (SIGSTOP) while they run, then goes on."""
    p = JOB.get('proc')
    if p is None or p.poll() is not None or bool(JOB.get('paused')) == on:
        return
    import signal
    try:
        p.send_signal(signal.SIGSTOP if on else signal.SIGCONT)
        JOB['paused'] = on
    except Exception:
        pass


def _tick():
    try:
        sc = bpy.context.scene
    except Exception:
        sc = None
    if JOB:
        from .output import rendering
        _pause(_playing() or rendering())
        _poll_job()
    hovering = time.time() - HOVER['t'] < 8.0 and HOVER['index'] >= 0
    if hovering:
        _tag()
    if sc is None:
        _T['on'] = bool(JOB) or hovering
        return 0.1 if _T['on'] else None
    shown = time.time() - SEEN['t'] < 3.0 and SEEN['scene'] == sc.name
    from .output import rendering
    busy = rendering() or _playing() or sc.get('mx_live')
    if shown and not busy:
        want = GEN.get(sc.name, 0)
        st = STATE.get(sc.name)
        if st is None:
            # first look this session: the last previews of this file, if they are all there
            STATE[sc.name] = st = dict(gen=-1, index=None)
            out = _dir(sc)
            idx = os.path.join(out, sc.get('mx_strip_index', '')) if out and sc.get('mx_strip_index') else ''
            if idx and os.path.exists(idx) and _load(sc, idx, want):
                st = STATE[sc.name]
                if not (st.get('index') or {}).get('finished'):
                    st['gen'] = -1
        job_gen = JOB['gen'] if (JOB and JOB.get('scene') == sc.name) else None
        have = job_gen if job_gen is not None else st.get('gen', -1)
        if have < want or (have < 0 and job_gen is None):
            quiet = time.time() - DIRTY.get(sc.name, 0.0) > DELAY
            stuck = st.get('fails', 0) >= 3 and st.get('fail_gen') == want      # (until something changes)
            if quiet and not stuck and time.time() - st.get('failed', 0.0) > 15.0:
                if not _wait_for_shots_then(sc):
                    st['failed'] = time.time()
    if JOB or hovering or shown:
        return 0.1 if hovering else 0.5
    _T['on'] = False
    return None


def _wait_for_shots_then(sc):
    """Start the previews, unless shots are still being recorded (their keys come after; the previews then).
    False: they could not start."""
    from .shots import sampler
    if sampler.running() or sampler.WAITING:
        return True
    return start(sc)


def seen(scene):
    """The Studio drew the Camera track's filmstrip."""
    SEEN['t'] = time.time()
    SEEN['scene'] = scene.name
    _ensure_timer()


def refresh(scene):
    touch(scene)
    DIRTY[scene.name] = 0.0
    st = STATE.get(scene.name)
    if st is not None:
        st['fails'] = 0
    return start(scene)


def _tag():
    try:
        from . import audioview
        audioview.tag_scopes()
    except Exception:
        pass


# ====================================================================================== drawing
def texture(scene):
    st = STATE.get(scene.name)
    img = bpy.data.images.get(IMG)
    if st is None or img is None:
        return None
    try:
        import gpu
        return gpu.texture.from_image(img)
    except Exception:
        return None


def index(scene):
    st = STATE.get(scene.name)
    return st.get('index') if st else None


def uv(d, i):
    """(u0, v0, u1, v1) of tile i in the atlas (tile 0 bottom-left, rows upward)."""
    r, c = divmod(int(i), int(d['cols']))
    rows = float(d['rows'])
    cols = float(d['cols'])
    return c / cols, r / rows, (c + 1) / cols, (r + 1) / rows


def bar_tile(d, bar):
    """The atlas tile of a bar of the song (bar 0 = bar 1), or None (not rendered yet)."""
    mp = d.get('map') or {}
    k = int(math.floor(bar)) - int(mp.get('bar0', 0))
    if k < 0 or k >= int(mp.get('nbars', 0)) or k >= int(d.get('done', 0)):
        return None
    return k


def hover_tiles(d, index_):
    mp = (d.get('map') or {}).get('hover') or {}
    a = mp.get(str(index_))
    if not a:
        return []
    return [a[0] + j for j in range(a[1]) if a[0] + j < int(d.get('done', 0))]


def draw_quads(quads, tex):
    """quads: (x0, y0, x1, y1, u0, v0, u1, v1) -> one draw of the atlas."""
    if not quads or tex is None:
        return
    import gpu
    from gpu_extras.batch import batch_for_shader
    pos, uvs, idx = [], [], []
    for n, (x0, y0, x1, y1, u0, v0, u1, v1) in enumerate(quads):
        pos += [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        uvs += [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        b = 4 * n
        idx += [(b, b + 1, b + 2), (b, b + 2, b + 3)]
    sh = gpu.shader.from_builtin('IMAGE')
    bt = batch_for_shader(sh, 'TRIS', {'pos': pos, 'texCoord': uvs}, indices=idx)
    gpu.state.blend_set('ALPHA')
    sh.bind()
    sh.uniform_sampler('image', tex)
    bt.draw(sh)


def hover(area_key, index_):
    """The mouse is over a camera block (index_: its uid; < 0: not over one): its preview plays until the mouse
    leaves it (a watcher sees the mouse anywhere in the window, so the preview stops even when it leaves for another
    editor)."""
    if index_ != HOVER['index'] or area_key != HOVER['area']:
        HOVER['t0'] = time.time()
    HOVER.update(t=time.time(), index=index_, area=area_key)
    if index_ >= 0:
        _ensure_timer()
        if not WATCH['on']:
            try:
                bpy.ops.mixxer.cam_hover_watch('INVOKE_DEFAULT')
            except Exception:
                pass


WATCH = {'on': False}
CAM_KINDS = ('cam_block', 'cam_edge', 'shot_lap', 'cam_speed', 'cam_prog')    # the zones on a camera


class MIXXER_OT_cam_hover_watch(bpy.types.Operator):
    """Plays the Camera track's hover preview while the mouse stays on a block (passes every event on)"""
    bl_idname = 'mixxer.cam_hover_watch'
    bl_label = 'Camera Preview Hover'
    bl_options = {'INTERNAL'}

    def invoke(self, context, event):
        if context.area is None or context.window is None:
            return {'CANCELLED'}
        self.ak = context.area.as_pointer()
        reg = next((r for r in context.area.regions if r.type == 'WINDOW'), None)
        if reg is None:
            return {'CANCELLED'}
        self.rx, self.ry, self.rw, self.rh = reg.x, reg.y, reg.width, reg.height
        wm = context.window_manager
        self._timer = wm.event_timer_add(0.1, window=context.window)
        wm.modal_handler_add(self)
        WATCH['on'] = True
        return {'RUNNING_MODAL'}

    def _end(self, context):
        WATCH['on'] = False
        HOVER['index'] = -1
        try:
            context.window_manager.event_timer_remove(self._timer)
        except Exception:
            pass
        _tag()

    def modal(self, context, event):
        if event.type == 'TIMER':
            if time.time() - HOVER.get('t', 0.0) > 30.0 or HOVER.get('index', -1) < 0:
                self._end(context)
                return {'FINISHED', 'PASS_THROUGH'}
            _tag()
            return {'PASS_THROUGH'}
        if event.type in ('MOUSEMOVE', 'INBETWEEN_MOUSEMOVE', 'WINDOW_DEACTIVATE'):
            x, y = event.mouse_x - self.rx, event.mouse_y - self.ry
            z = None
            if event.type != 'WINDOW_DEACTIVATE' and 0 <= x <= self.rw and 0 <= y <= self.rh:
                from . import logicui
                z = logicui.hit(self.ak, x, y)
            if z is None or z.kind not in CAM_KINDS:
                self._end(context)
                return {'FINISHED', 'PASS_THROUGH'}
            hover(self.ak, z.d.get('uid', -1))
        return {'PASS_THROUGH'}


@bpy.app.handlers.persistent
def _on_undo(*_args):
    """Undo and redo put the previews' image back as it was in that step, and its file may be gone since (only the
    last previews are kept): the previews there are now are shown again (else they would show as missing, magenta,
    until new ones are made)."""
    for name, st in list(STATE.items()):
        sc = bpy.data.scenes.get(name)
        path = (st or {}).get('path')
        if sc is None or not path or not os.path.exists(path):
            continue
        st['mtime'] = None
        try:
            _load(sc, path, st.get('gen', -1))
        except Exception as e:
            print('Mixxer camera previews after undo:', e)


def _on_exit():
    """Mixxer quits: a preview job still running stops with it (one paused for playback was left stopped for good, a
    Blender in the background that never ended), and its copy of the scene goes."""
    try:
        stop()
    except Exception:
        pass


def register():
    atexit.unregister(_on_exit)
    atexit.register(_on_exit)
    bpy.utils.register_class(MIXXER_OT_cam_hover_watch)
    if _on_depsgraph not in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.append(_on_depsgraph)
    for hs in (bpy.app.handlers.undo_post, bpy.app.handlers.redo_post):
        if _on_undo not in hs:
            hs.append(_on_undo)


def unregister():
    atexit.unregister(_on_exit)
    for hs in (bpy.app.handlers.undo_post, bpy.app.handlers.redo_post):
        if _on_undo in hs:
            hs.remove(_on_undo)
    if _on_depsgraph in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_on_depsgraph)
    try:
        bpy.utils.unregister_class(MIXXER_OT_cam_hover_watch)
    except Exception:
        pass
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    _T['on'] = False
    stop()
    img = bpy.data.images.get(IMG)
    if img is not None:
        try:
            bpy.data.images.remove(img)
        except Exception:
            pass
