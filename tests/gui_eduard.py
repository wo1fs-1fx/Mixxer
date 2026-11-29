"""Auto Shots with Eduard's timing inside Mixxer (a test build), on a real song:

    Mixxer --enable-event-simulate --python gui_eduard.py
    env: MX_TEST_OUT (folder), MX_TEST_FILES (a song), MX_TEST_CACHE (its song folder for the test),
         MX_FAV_FILE (a test favourites file: never yours)

Auto Shots With: Eduard (the menu's item): his shots back to back on a line per section in the Auto Shots group, his
kinds of section, every cut on a beat and keyed on the frame nearest it, a punch on the first drop, about his cut
rate, how long it took; the Studio drawing them (no missing previews); the group opened, Shift-click on one: another
of his moves; Command-Z: the Auto Shots as they were before; playing; Auto Shots With: Machine Shots again: today's.
Never saves the file. Results in eduard_log.txt (PASS / FAIL), screenshots next to it."""
import json
import os
import time
import traceback

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_eduard'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
CACHE = os.environ.get('MX_TEST_CACHE', '')
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'eduard_log.txt'), 'w')
S = {'pass': 0, 'fail': 0, 't0': time.time()}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXEDGUI', *a, flush=True)


def check(name, ok, *info):
    S['pass' if ok else 'fail'] += 1
    log('PASS' if ok else 'FAIL', name, *info)


def win():
    return bpy.context.window_manager.windows[0]


def ctx(area_type='VIEW_3D'):
    w = win()
    area = next((a for a in w.screen.areas if a.type == area_type), None) or \
        max(w.screen.areas, key=lambda a: a.width * a.height)
    region = next((r for r in area.regions if r.type == 'WINDOW'), area.regions[0])
    return {'window': w, 'screen': w.screen, 'area': area, 'region': region}


def shot(name):
    p = os.path.join(OUT, name + '.png')
    try:
        with bpy.context.temp_override(**ctx()):
            bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=2)
            bpy.ops.screen.screenshot(filepath=p)
    except Exception as e:
        log('shot failed', name, repr(e))
    return p


def nudge():
    S['nx'] = S.get('nx', 300) + 3
    try:
        win().event_simulate('MOUSEMOVE', 'NOTHING', x=S['nx'], y=300)
    except Exception as e:
        log('nudge failed', repr(e))


def scope(mode):
    for a in win().screen.areas:
        t = getattr(a.spaces.active, 'node_tree', None) if a.type == 'NODE_EDITOR' else None
        if t is not None and getattr(t, 'bl_idname', '') == 'MixxerScopeTree' and t.mx_mode == mode:
            return a
    return None


def region_of(a):
    return next(r for r in a.regions if r.type == 'WINDOW')


def zones(kind, mode='TRACKS', **match):
    from mixxer import logicui
    a = scope(mode)
    return [z for z in logicui.ZONES.get(a.as_pointer(), []) if z.kind == kind and
            all(z.d.get(k) == v for k, v in match.items())] if a else []


def ev(t, v, x, y, **kw):
    win().event_simulate(t, v, x=int(x), y=int(y), **kw)


def click_at(x, y, **mods):
    ev('MOUSEMOVE', 'NOTHING', x, y)
    ev('LEFTMOUSE', 'PRESS', x, y, **mods)
    ev('LEFTMOUSE', 'RELEASE', x, y, **mods)


def key(k, x, y, **mods):
    ev('MOUSEMOVE', 'NOTHING', x, y)
    ev(k, 'PRESS', x, y, **mods)
    ev(k, 'RELEASE', x, y, **mods)


def grab(uid, frac=0.4):
    """Window coordinates of a point on a camera that is the camera itself (not its ends or buttons)."""
    from mixxer import logicui
    a = scope('TRACKS')
    r = region_of(a)
    zs = zones('cam_block', uid=uid)
    if not zs:
        return None
    z = max(zs, key=lambda z_: z_.x1 - z_.x0)
    y = (z.y0 + z.y1) / 2 - 0.15 * (z.y1 - z.y0)
    for d in range(0, int(z.x1 - z.x0), 3):
        for x in (z.x0 + frac * (z.x1 - z.x0) + d, z.x0 + frac * (z.x1 - z.x0) - d):
            if z.x0 + 6 < x < z.x1 - 6:
                h = logicui.hit(a.as_pointer(), x, y)
                if h is not None and h.kind == 'cam_block' and h.d.get('uid') == uid:
                    return r.x + x, r.y + y
    return None


def magenta(path):
    """The share of a screenshot's pixels that are Blender's missing-texture magenta."""
    try:
        import numpy as np
        img = bpy.data.images.load(path, check_existing=False)
        try:
            px = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
            img.pixels.foreach_get(px)
        finally:
            bpy.data.images.remove(img)
        px = px.reshape(-1, 4)
        return float(((px[:, 0] > 0.85) & (px[:, 1] < 0.15) & (px[:, 2] > 0.85)).mean())
    except Exception as e:
        log('magenta failed', repr(e))
        return -1.0


def steps():
    yield 4.0
    sc = bpy.context.scene
    if CACHE:
        os.makedirs(CACHE, exist_ok=True)
        sc.mixxer.cache_dir = CACHE
    from mixxer import ui as UI
    log('window', win().width, win().height, UI.build_label())
    with bpy.context.temp_override(**ctx()):
        r = bpy.ops.mixxer.import_audio('EXEC_DEFAULT', filepath=FILES[0])
    log('import', r)
    yield 2.0
    while bpy.context.scene.mixxer.busy and time.time() - S['t0'] < 1700:
        yield 1.0
    sc = bpy.context.scene
    sc.audio_volume = 0.0
    log('imported in %.0f s |' % (time.time() - S['t0']), sc.mixxer.status)
    from mixxer import audioview as av, bake, bpmcams as BC, sectioncams as SCM, transport
    from mixxer.shots import sampler
    st = sc.mixxer_shots
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.open_studio()
    for _k in range(8):
        yield 0.5
        nudge()
    # ------------------------------------------------------------------ Machine Shots first (to undo to)
    def state():
        return sorted((round(x_.b0, 3), x_.shot, x_.bpmcam) for x_ in bpy.context.scene.mixxer_shots.blocks)

    # (as the Auto Shots button runs it: with an undo step. A script's bpy.ops call makes none unless asked to.)
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.shots_auto('INVOKE_DEFAULT', True, kind='MACHINE')
    at_op = state()
    yield 1.0
    t_ = time.time()
    while (sampler.running() or sampler.WAITING) and time.time() - t_ < 600:
        yield 1.0
    st = bpy.context.scene.mixxer_shots
    before = state()
    log('Machine Shots Auto Shots:', len(before), 'cameras; the same when the operator ended:', at_op == before,
        [s_ for s_ in at_op if s_ not in before][:4], [s_ for s_ in before if s_ not in at_op][:4])
    # ------------------------------------------------------------------ Auto Shots With: Eduard
    t1 = time.time()
    with bpy.context.temp_override(**ctx()):
        r = bpy.ops.mixxer.shots_auto('INVOKE_DEFAULT', True, kind='EDUARD')
    took = time.time() - t1
    yield 1.5
    sc = bpy.context.scene
    st = sc.mixxer_shots
    G = SCM.grid(sc)
    blocks = sorted(st.blocks, key=lambda x: x.b0)
    grp = [g for g in st.groups if g.kind == 'AUTO']
    lines = [ln for ln in st.lines if grp and ln.group == grp[0].uid]
    secs = SCM.ed_sections(sc)
    log('Eduard Auto Shots in %.1f s:' % took, len(blocks), 'cameras on', len(lines), 'lines;', 'sections',
        [(round(x[0], 2), x[2], x[3]) for x in secs])
    check('Auto Shots With: Eduard: his cameras on a line per section in the Auto Shots group, the choice kept (%d '
          'cameras, %.1f s)' % (len(blocks), took), r == {'FINISHED'} and blocks and
          all(BC.is_eduard(x.bpmcam) for x in blocks) and len(lines) >= len(secs) and st.auto_kind == 'EDUARD',
          len(lines), len(secs))
    cut_k = [float(G.beats(G.time_at_bar(x.b0))) for x in blocks[1:]]
    check('every cut on a beat (%d)' % len(cut_k), all(abs(k - round(k)) < 2e-3 for k in cut_k),
          [round(k, 3) for k in cut_k if abs(k - round(k)) >= 2e-3][:6])
    gaps = [blocks[j + 1].b0 - blocks[j].b1 for j in range(len(blocks) - 1)]
    check('back to back over the song, never the same move twice in a row, Mirror the other way each shot',
          all(abs(g) < 1e-4 for g in gaps) and all(blocks[j].bpmcam != blocks[j + 1].bpmcam and
                                                    blocks[j].mirror != blocks[j + 1].mirror
                                                    for j in range(len(blocks) - 1)))
    drops = [x for x in secs if x[2] == 'drop' and x[3]]
    punch_ok = all(any(abs(b.b0 - d[0]) < 1e-3 and b.bpmcam == 'ED2' for b in blocks) for d in drops)
    check('a Drop Punch on every drop\'s downbeat (%d drops)' % len(drops), punch_ok and
          sum(1 for b in blocks if b.bpmcam == 'ED2') == len(drops), [round(d[0], 2) for d in drops])
    runs = [tuple(r_) for r_ in json.loads(sc.get('mx_shot_runs', '[]'))]
    sf = transport.start_frame(sc)
    want = sorted(max(sf, transport.frame_at(sc, float(G.time_at_bar(x.b0)))) for x in blocks)
    check('each keyed from the frame nearest its first beat (%d runs)' % len(runs),
          sorted(r_[0] for r_ in runs) == want, sorted(r_[0] for r_ in runs)[:6], want[:6])
    dur = float(G.time_at_bar(blocks[-1].b1)) - max(0.0, float(G.time_at_bar(blocks[0].b0)))
    rate = (len(blocks) - 1) / max(dur, 1e-6)
    b_ = (bake.song_cached(sc) or {}).get('beats') or {}
    check('%.2f cuts a second over the song at %.0f BPM (his 0.28-0.5 at 140; a fast song more)' % (
        rate, float(b_.get('bpm', 0))), 0.2 <= rate <= 0.9, len(blocks), round(dur, 1))
    a = scope('TRACKS')
    if a is not None:
        a.tag_redraw()
    yield 1.0
    t_ = time.time()
    while (sampler.running() or sampler.WAITING) and time.time() - t_ < 600:
        yield 1.0
    yield 2.0
    mg = magenta(shot('e01_eduard_auto'))
    check('the Studio draws them (no missing previews: no magenta)', 0.0 <= mg < 0.002, round(mg, 4))
    # ------------------------------------------------------------------ open the group, Shift-click one
    if grp:
        grp[0].open = True
    av.tag_scopes()
    yield 1.0
    nudge()
    yield 0.5
    target = next((x for x in blocks if x.b1 - x.b0 >= 1.5 and grab(x.uid) is not None), None)
    ok_shift = False
    uid, c0 = (target.uid, target.bpmcam) if target is not None else (None, '')
    ed_state = state()
    if target is not None:
        click_at(*grab(uid), shift=True)
        yield 1.0
        it2 = SCM.by_uid(sc, uid)[1]
        ok_shift = it2 is not None and BC.is_eduard(it2.bpmcam) and it2.bpmcam != c0
        log('shift-click', c0, '->', it2.bpmcam if it2 else None)
    check('the group opened, Shift-click on one of his cameras: another of his moves', ok_shift)
    shot('e02_shift_click')
    # ------------------------------------------------------------------ Command-Z
    x, y = grab(blocks[0].uid) or (400, 400)
    found = []
    for n_undo in (1, 2):
        key('Z', x, y, oskey=True)
        yield 1.5
        now = state()
        it_ = SCM.by_uid(bpy.context.scene, uid)[1] if uid is not None else None
        found.append(now)
        log('after Command-Z %d:' % n_undo, len(now), 'cameras,', sum(1 for s_ in now if BC.is_eduard(s_[2])),
            'of them Eduard; the Shift-clicked one', it_.bpmcam if it_ is not None else None,
            '| not in the state wanted:', [s_ for s_ in now if s_ not in (ed_state if n_undo == 1 else before)][:3])
    sc = bpy.context.scene
    st = sc.mixxer_shots
    check('Command-Z: the Shift-click undone (his move as it was)', found[0] == ed_state, len(found[0]),
          len(ed_state))
    check('Command-Z again: the Machine Shots Auto Shots made before', found[1] == before, len(found[1]),
          len(before))
    # ------------------------------------------------------------------ playing with them
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.shots_auto('INVOKE_DEFAULT', True, kind='EDUARD')
    yield 1.5
    f0 = transport.start_frame(sc) + int(transport.time_at_bar(sc, 16.0) * transport.fps(sc))
    sc.frame_set(f0)
    with bpy.context.temp_override(**ctx()):
        bpy.ops.screen.animation_play()
    t0 = time.time()
    yield 4.0
    dt = time.time() - t0
    fa = sc.frame_current
    with bpy.context.temp_override(**ctx()):
        bpy.ops.screen.animation_cancel(restore_frame=False)
    fps_ = (fa - f0) / dt
    check('playing with his cameras: %.1f frames a second (the song at %g)' % (fps_, transport.fps(sc)),
          fps_ > 0.5 * transport.fps(sc), fa - f0, round(dt, 2), 'from', f0, 'in', sc.frame_start, sc.frame_end)
    shot('e03_playing')
    # ------------------------------------------------------------------ today's Auto Shots again
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.shots_auto('INVOKE_DEFAULT', True, kind='MACHINE')
    yield 1.5
    mach = list(sc.mixxer_shots.blocks)
    check('Auto Shots With: Machine Shots again: today\'s (music shots on the beat, no Eduard camera)',
          mach and all(x_.shot and x_.beat_lock and not x_.bpmcam for x_ in mach) and
          sc.mixxer_shots.auto_kind == 'MACHINE', len(mach))
    log('RESULT pass %d fail %d' % (S['pass'], S['fail']))
    json.dump({'pass': S['pass'], 'fail': S['fail']}, open(os.path.join(OUT, 'result.json'), 'w'))
    LOG.close()
    with bpy.context.temp_override(**ctx()):
        bpy.ops.wm.quit_blender()


GEN = steps()


def tick():
    try:
        return next(GEN)
    except StopIteration:
        return None
    except Exception:
        log('ERROR', traceback.format_exc())
        try:
            log('RESULT pass %d fail %d (stopped)' % (S['pass'], S['fail']))
            LOG.close()
            with bpy.context.temp_override(**ctx()):
                bpy.ops.wm.quit_blender()
        except Exception:
            pass
        return None


bpy.app.timers.register(tick, first_interval=1.0)
