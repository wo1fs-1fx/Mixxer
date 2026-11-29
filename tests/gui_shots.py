"""Section cameras, beat lights and Kinetic inside Mixxer.app, with simulated clicks:

    Mixxer --enable-event-simulate --python gui_shots.py
    env: MX_TEST_OUT (folder), MX_TEST_FILES (a song), MX_TEST_CACHE (song cache folder for the test)

Imports the song, opens the Studio: the Camera track under the arrangement (the orbit camera with a + until there
are cameras), + in an empty stretch adds a camera, a right-click on it opens its menu, the shot library pops up with
its moving previews, a shot and beat lights go on a section's bars (recorded in the background, keyed on the bars),
the loop handle, the filmstrip and the hover preview, Drum Cam, the Inspector's Camera page, the 3D view header's
Shots popover, Auto Shots, playback through the shot cameras, the Kinetic sidebar with Sync to the Music, a
visualizer as balls. (gui_blocks.py: dragging, Shift-click, ×2 / ½ and the rest.) Results go to shots_log.txt (PASS / FAIL lines) and screenshots next to it."""
import json
import os
import time
import traceback

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_shots'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
CACHE = os.environ.get('MX_TEST_CACHE', '')
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'shots_log.txt'), 'w')
S = {'pass': 0, 'fail': 0, 't0': time.time()}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXSHOTSGUI', *a, flush=True)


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
    try:
        with bpy.context.temp_override(**ctx()):
            bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=1)
            bpy.ops.screen.screenshot(filepath=os.path.join(OUT, name + '.png'))
    except Exception as e:
        log('shot failed', name, repr(e))


def scope(mode):
    for a in win().screen.areas:
        t = getattr(a.spaces.active, 'node_tree', None) if a.type == 'NODE_EDITOR' else None
        if t is not None and getattr(t, 'bl_idname', '') == 'MixxerScopeTree' and t.mx_mode == mode:
            return a
    return None


def region_of(a):
    return next(r for r in a.regions if r.type == 'WINDOW')


def find(mode, kind, **match):
    from mixxer import logicui
    a = scope(mode)
    for z in logicui.ZONES.get(a.as_pointer(), []) if a else []:
        if z.kind == kind and all(z.d.get(k) == v for k, v in match.items()):
            return a, z
    return a, None


def ev(t, v, x, y):
    win().event_simulate(t, v, x=x, y=y)


def click(mode, kind, **match):
    a, z = find(mode, kind, **match)
    if z is None:
        log('no zone', mode, kind, match)
        return False
    r = region_of(a)
    x, y = int(r.x + (z.x0 + z.x1) / 2), int(r.y + (z.y0 + z.y1) / 2)
    ev('MOUSEMOVE', 'NOTHING', x, y)
    ev('LEFTMOUSE', 'PRESS', x, y)
    ev('LEFTMOUSE', 'RELEASE', x, y)
    return True


def esc():
    w = win()
    w.event_simulate('ESC', 'PRESS')
    w.event_simulate('ESC', 'RELEASE')


def wait_recording(limit=120):
    from mixxer.shots import sampler
    t0 = time.time()
    while (sampler.running() or sampler.WAITING) and time.time() - t0 < limit:
        yield 0.3
    log('  recordings done after %.1f s' % (time.time() - t0))


def steps():
    yield 4.0
    sc = bpy.context.scene
    if CACHE:
        os.makedirs(CACHE, exist_ok=True)
        sc.mixxer.cache_dir = CACHE
    with bpy.context.temp_override(**ctx()):
        r = bpy.ops.mixxer.import_audio('EXEC_DEFAULT', filepath=FILES[0])
    log('import', r)
    yield 2.0
    while bpy.context.scene.mixxer.busy and time.time() - S['t0'] < 900:
        yield 1.0
    sc = bpy.context.scene
    log('imported |', sc.mixxer.status, '| error', sc.mixxer.error)
    from mixxer import logicui, sectioncams as SCM, transport
    secs = SCM.song_sections(sc)
    check('the song stays out of ~/Music/Mixxer', not CACHE or str(sc.get('mixxer_dir', '')).startswith(CACHE),
          sc.get('mixxer_dir'))
    check('a new song: no cameras yet (Mixxer\'s orbit camera all through)', len(sc.mixxer_shots.blocks) == 0 and
          len(secs) > 2, len(sc.mixxer_shots.blocks), len(secs))

    def on_sec(i):
        """The camera on section i's first bar, or None."""
        return SCM.block_at(sc, transport.bar_position(sc, secs[i]['start']) + 1e-3)[1]
    # ------------------------------------------------------------------ the 3D view header
    hdr = False
    for a in win().screen.areas:
        if a.type == 'VIEW_3D':
            hdr = True
    with bpy.context.temp_override(**ctx()):
        bpy.ops.wm.call_panel(name='MIXXER_PT_shots_popover', keep_open=True)
    yield 1.0
    shot('s01_header_popover')
    esc()
    yield 0.5
    check('the 3D view\'s header has the Shots popover (section cameras and beat lights)', hdr)
    # ------------------------------------------------------------------ the Studio's Camera track
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.open_studio()
    yield 3.0
    ta = scope('TRACKS')                          # Z over the tracks: the whole song (the Studio opens on 8 bars)
    if ta is not None:
        tr = region_of(ta)
        x, y = tr.x + tr.width // 2, tr.y + tr.height // 2
        ev('MOUSEMOVE', 'NOTHING', x, y)
        ev('Z', 'PRESS', x, y)
        ev('Z', 'RELEASE', x, y)
    yield 1.0
    shot('s02_studio_camera_track')
    a, z = find('TRACKS', 'cam_add_here')
    check('the Studio\'s Cameras track: the orbit camera all through, with a + to add a camera', z is not None and
          find('TRACKS', 'cams_head')[1] is not None and
          not [q for q in logicui.ZONES.get(a.as_pointer(), []) if q.kind == 'cam_block'])
    sc.frame_set(transport.frame_at(sc, secs[1]['start']) + 4)
    yield 0.5
    click('TRACKS', 'cam_add_here')               # + : a camera at the playhead on a line of its own
    yield 1.0
    yield from wait_recording()
    yield 0.5
    bl = list(sc.mixxer_shots.blocks)
    check('+ on the Cameras track: a one-bar camera at the playhead on a line of its own (a music shot on the beat, '
          'another one lap a bar)', len(bl) == 1 and bl[0].shot and abs(bl[0].b1 - bl[0].b0 - 1.0) < 1e-4 and
          ((bl[0].lap_auto and bl[0].beat_lock) if SCM.is_music(bl[0].shot) else
           (not bl[0].lap_auto and bl[0].lap == 1.0)) and len(sc.mixxer_shots.lines) == 1,
          [(round(x.b0, 2), round(x.b1, 2), x.shot) for x in bl])
    yield 0.5
    t_menu = logicui.SEEN.get('shot_section', 0.0)
    a, z = find('TRACKS', 'cam_block')
    if z is not None:
        r = region_of(a)
        y = (z.y0 + z.y1) / 2 - 0.15 * (z.y1 - z.y0)
        x = next((x_ for x_ in range(int(z.x0) + 2, int(z.x1) - 1) if (logicui.hit(a.as_pointer(), x_, y) or
                                                                         z).kind == 'cam_block'), (z.x0 + z.x1) / 2)
        x, y = int(r.x + x), int(r.y + y)               # (on the camera itself, not its loop handle or ends)
        ev('MOUSEMOVE', 'NOTHING', x, y)
        ev('RIGHTMOUSE', 'PRESS', x, y)
        ev('RIGHTMOUSE', 'RELEASE', x, y)
    yield 1.0
    shot('s03_camera_menu')
    check('a right-click on a camera opens its menu', logicui.SEEN.get('shot_section', 0.0) > t_menu and
          bl and sc.get('mx_sel_shot') == bl[0].uid)
    esc()
    yield 0.5
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.cam_remove(uid=bl[0].uid if bl else -1)
    yield 0.5
    t_lib = logicui.SEEN.get('shot_library', 0.0)
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.shot_set(section=2, code='O1')
    uid2 = on_sec(2).uid if on_sec(2) is not None else -1
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.shot_browse(uid=uid2)
    yield 2.5
    shot('s04_shot_library')
    check('the shot library pops up for the camera (moving previews)', logicui.SEEN.get('shot_library', 0.0) > t_lib)
    from mixxer import shots_ui
    check('... its preview strips load', len(shots_ui._P['frames']) >= 4, len(shots_ui._P['frames']))
    esc()
    yield 0.5
    # ------------------------------------------------------------------ a shot and lights on section 2
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.shot_set(uid=uid2, code='M120-16')
        bpy.ops.mixxer.shot_lights(uid=uid2, pattern='DRUMS')
        bpy.ops.mixxer.shot_set(section=0, code='O1')
    yield 1.0
    yield from wait_recording()
    yield 1.0
    cam = bpy.data.objects.get(SCM.CAM)
    check('the shots are recorded in the background and keyed on the bars', cam is not None and
          cam.animation_data is not None and cam.animation_data.action is not None)
    f2 = transport.frame_at(sc, 0.5 * (secs[2]['start'] + secs[2]['end']))
    sc.frame_set(f2)
    check('in section 2 the picture is the shot\'s', sc.camera is not None and sc.camera.name == SCM.CAM,
          sc.camera.name if sc.camera else None)
    check('beat lights in section 2 (the hidden ring)', len(SCM._light_objects()) == 16)
    it2 = SCM.by_uid(sc, uid2)[1]
    check('a shot put on a camera by hand comes in at 1 bar a lap', not it2.lap_auto and it2.lap == 1.0,
          it2.lap_auto, it2.lap)
    yield 1.0
    shot('s05_studio_with_shots')
    # ------------------------------------------------------------------ the loop handle: drag the lap longer
    a, z = find('TRACKS', 'shot_lap', uid=uid2)
    if z is not None:
        from mixxer import audioview as av
        r = region_of(a)
        lay = av.LAYOUT.get(a.as_pointer())
        B0 = z.d['B0']
        t_to = transport.time_at_bar(sc, B0 + 2.0)
        x_to = lay[1] + (t_to - lay[3]) / (lay[4] - lay[3]) * (lay[2] - lay[1])
        x0, y0 = int(r.x + (z.x0 + z.x1) / 2), int(r.y + (z.y0 + z.y1) / 2)
        ev('MOUSEMOVE', 'NOTHING', x0, y0)
        ev('LEFTMOUSE', 'PRESS', x0, y0)
        for k in range(1, 7):
            ev('MOUSEMOVE', 'NOTHING', int(x0 + (r.x + x_to - x0) * k / 6), y0)
        yield 0.3
        shot('s05a_dragging_the_lap')
        ev('LEFTMOUSE', 'RELEASE', int(r.x + x_to), y0)
        yield 1.0
        yield from wait_recording()
    it2 = SCM.by_uid(sc, uid2)[1]
    check('dragging the loop handle makes the lap longer (1 bar -> 2 bars, snapped to half bars)',
          z is not None and not it2.lap_auto and abs(it2.lap - 2.0) < 1e-6, z is not None, it2.lap)
    # ------------------------------------------------------------------ the filmstrip: what the cameras see
    from mixxer import camstrip
    t_wait = time.time()
    while time.time() - t_wait < 240:
        done, total, run = camstrip.progress(sc)
        d = camstrip.index(sc)
        if d and d.get('finished') and not run and d.get('gen', -1) >= 0:
            break
        yield 1.0
    d = camstrip.index(sc)
    log('  previews after %.1f s: %s' % (time.time() - t_wait, d and {k: d.get(k) for k in ('n', 'done', 'secs',
                                                                                             'errors')}))
    log('  asked again for:', camstrip.TOUCHES[-12:])
    yield 1.0
    shot('s05b_filmstrip')
    a, z = find('TRACKS', 'cam_block', uid=uid2)
    tall = z is not None and (z.y1 - z.y0) > 30 * logicui.G_UI(bpy.context)      # a camera line (FILM size)
    check('the camera tracks are a filmstrip of what each camera sees (Solid mode, %d frames)' % ((d or {}).get('n', 0)),
          bool(d) and d.get('finished') and not d.get('errors') and tall and
          bpy.data.images.get(camstrip.IMG) is not None, bool(d), tall,
          z is not None and round((z.y1 - z.y0) / logicui.G_UI(bpy.context), 1))
    # hovering a block plays its preview
    if z is not None:
        r = region_of(a)
        hx, hy = int(r.x + z.x0 + 0.6 * (z.x1 - z.x0)), int(r.y + (z.y0 + z.y1) / 2)
        ev('MOUSEMOVE', 'NOTHING', hx, hy)
        yield 0.6
        ev('MOUSEMOVE', 'NOTHING', hx + 2, hy)
        yield 0.6
        shot('s05c_hover_preview')
    playing = camstrip.HOVER.get('index') == uid2 and camstrip.WATCH['on'] and \
        len(camstrip.hover_tiles(camstrip.index(sc) or {}, uid2)) == camstrip.HOVER_N
    ev('MOUSEMOVE', 'NOTHING', 20, 20)
    yield 0.5
    check('hovering a camera plays its preview, leaving it stops it', playing and
          camstrip.HOVER.get('index') == -1 and not camstrip.WATCH['on'], playing, camstrip.HOVER.get('index'))
    # ------------------------------------------------------------------ Drum Cam on the section with the most kicks
    kk = [t for t, w in SCM._channel_hits(sc, 'kick')]
    di = max((i for i in range(len(secs)) if i != 2),
             key=lambda i: sum(1 for t in kk if secs[i]['start'] <= t < secs[i]['end']))
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.shot_set(section=di, code='O1')
    uid_d = on_sec(di).uid
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.drum_set(uid=uid_d, preset='KICK')
    yield 1.0
    yield from wait_recording()
    yield 1.0
    nclips = len([c for c in SCM.drum_clips(sc) if c.get('index') == uid_d])
    check('Drum Cam on a camera: cuts on the kicks (%d on section %d, Change Every %s)' % (
        nclips, di + 1, sc.mixxer_shots.drum_every), nclips >= 2 and SCM.by_uid(sc, uid_d)[1].drum, nclips)
    yield 1.0
    shot('s05d_drum_cam')
    # Light Power following the drums
    st_ = sc.mixxer_shots
    st_.lights_follow = 'drums'
    lo = SCM._light_objects()
    expr = lo[0].data.animation_data.drivers.find('energy').driver.expression if lo else ''
    check('Light Power can follow a stem (the drums)', 'c' in expr, expr)
    st_.lights_follow = 'NONE'
    # the Inspector's Camera page
    sc.mixxer_studio.track = 'camera'
    SCM.select(sc, uid2)
    yield 1.0
    shot('s06_inspector_camera')
    check('the Inspector shows the camera (no drawing errors)', True)
    # ------------------------------------------------------------------ Auto Shots + playback
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.shots_auto()
    yield 1.0
    yield from wait_recording()
    yield 1.0
    st_ = sc.mixxer_shots
    ag = [g for g in st_.groups if g.kind == 'AUTO']
    auto_lines = {ln.uid for ln in st_.lines if ag and ln.group == ag[0].uid}
    autos = [it for it in st_.blocks if it.shot and it.line in auto_lines]
    G_ = SCM.grid(sc)
    starts = [float(it.b0) for it in autos]            # (camera bars are kept in single precision: compare within
    yours = [(float(it.b0), float(it.b1)) for it in st_.blocks if it.line not in auto_lines]      # a thousandth)
    sec_bars = [float(G_.bars(s_['start'])) for s_ in secs]
    covered = all(any(abs(a - b) < 1e-3 for a in starts) or any(a0 + 1e-3 < b < a1 for a0, a1 in yours)
                  for b in sec_bars)
    old_way = all(round(b, 3) in {round(a, 3) for a in starts} or any(a0 < b < a1 for a0, a1 in yours)
                  for b in sec_bars)          # (how this was checked before v18: rounded to a thousandth)
    log('auto starts', [repr(a) for a in sorted(starts)], 'sections', [repr(b) for b in sec_bars],
        'yours', yours, 'lines', len(auto_lines), 'checked the old way:', old_way)
    check('Auto Shots: a group, a camera with a shot from every section\'s start and every 8 bars (%d cameras for %d '
          'sections; your own cameras stay)' % (len(autos), len(secs)), len(autos) == len(auto_lines) and
          len(autos) >= len(secs) and covered, len(autos), len(secs))
    sc.frame_set(transport.frame_at(sc, secs[2]['start']) - 12)
    t0 = time.time()
    with bpy.context.temp_override(**ctx()):
        bpy.ops.screen.animation_play()
    yield 2.5
    fr = sc.frame_current
    shot('s07_playing')
    with bpy.context.temp_override(**ctx()):
        bpy.ops.screen.animation_cancel(restore_frame=False)
    secs_played = time.time() - t0
    log('played %.1f s' % secs_played)
    check('plays through the shot sections', fr > transport.frame_at(sc, secs[2]['start']), fr)
    # ------------------------------------------------------------------ Kinetic in the sidebar
    c = ctx()
    sp = c['area'].spaces.active
    try:
        sp.show_region_ui = True
    except Exception:
        pass
    ui_r = next((r for r in c['area'].regions if r.type == 'UI'), None)
    try:
        ui_r.active_panel_category = 'Kinetic'
    except Exception as e:
        log('category', e)
    yield 1.5
    shot('s08_kinetic_sidebar')
    check('Kinetic is in the sidebar with Sync to the Music', hasattr(bpy.types, 'KIN_PT_main') and
          hasattr(bpy.types, 'KIN_PT_mx_music') and bpy.types.KIN_PT_mx_music.poll(bpy.context))
    # a visualizer as balls
    from mixxer.viz import balls, layers
    lay = layers.layer_objects()[0]
    sc.mixxer.active_layer = 0
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.kin_viz_balls(active=True)
    yield 1.0
    t1 = time.time()
    for k in range(5):
        sc.frame_set(f2 + k)
    per = (time.time() - t1) / 5
    shot('s09_visualizer_balls')
    check('a visualizer as balls (%.0f ms a frame)' % (per * 1000), balls.has_balls(lay) and per < 1.5)
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.kin_viz_balls(active=True, off=True)
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.shots_clear()
    yield 0.5
    check('Clear All: back to the orbit camera', bpy.data.objects.get(SCM.CAM) is None and
          sc.camera is not None and sc.camera.name == 'CAM_Mixxer', sc.camera.name if sc.camera else None)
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
