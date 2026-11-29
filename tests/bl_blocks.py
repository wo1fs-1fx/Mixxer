"""Background test for the cameras on camera lines (the Studio's camera tracks): cameras free of the arrangement, on
the song's bars, each on a line; where they overlap the one that started last is on.

+ (a camera at the playhead on a line of its own, one lap a bar), ×2 / ½, Shift-click's other shot, the program
(latest start wins, the earlier camera comes back where its own move is, ties to the higher line, muted lines and
groups left out), moving along the bars and between lines, a camera dropped over others on its line (trimmed, cut in
two, gone), copies, moving several, split, remove (an emptied line goes), groups (made, contiguous, ungrouped, moved,
muted, deleted), Empty Cameras (no keys, where the picture is, their own camera object, copies, splits, removal),
beat lights and Drum Cam where a camera is on, Auto Shots (a group of lines under the others, replacing its own
group only; only the empty stretches), Drum Cam for every section (a group on top), section edits leaving the cameras
alone, older files (blocks from before lines on one line; section rows read into blocks), the keys and markers (no
Python at render time), Clear.

Blender -b --factory-startup --python bl_blocks.py -- <src> <analysis_dir> <out_dir> [shot cache to copy]
"""
import json
import os
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
CACHE0 = argv[3] if len(argv) > 3 else ''
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', '_camstrip'))
SHOTCACHE = os.path.join(OUT, 'shotcache')
if CACHE0 and os.path.isdir(CACHE0) and not os.path.exists(SHOTCACHE):
    shutil.copytree(CACHE0, SHOTCACHE, ignore=shutil.ignore_patterns('_jobs'))
res = {'errors': [], 'checks': {}}


def log(*a):
    print('MXBLK', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def fcurves(idb):
    from mixxer import bake
    ad = getattr(idb, 'animation_data', None)
    if ad is None or ad.action is None:
        return []
    return list(bake._fcurves(idb))


def runs(sc):
    return [tuple(r) for r in json.loads(sc.get('mx_shot_runs', '[]') or '[]')]


def spans(sc, line=None):
    from mixxer import sectioncams as SCM
    return [(round(it.b0, 4), round(it.b1, 4), it.shot) for it in SCM.blocks(sc) if line is None or it.line == line]


def prog(sc):
    from mixxer import sectioncams as SCM
    return [(round(a, 4), round(e, 4), u) for a, e, u in SCM.resolve(sc)]


def loc_at(cam, frame):
    """The camera's keyed location at a (fractional) frame."""
    fcs = [f for f in fcurves(cam) if f.data_path == 'location']
    fcs.sort(key=lambda f: f.array_index)
    return np.array([f.evaluate(frame) for f in fcs])


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, sectioncams as SCM, transport
    from mixxer.shots import AUTO
    from mixxer.viz import groups, layers, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    sc.mixxer.cache_dir = SHOTCACHE
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    layers.apply_look('RIBBONS')
    secs = SCM.song_sections(sc)
    G = SCM.grid(sc)
    fps, sf = transport.fps(sc), transport.start_frame(sc)
    lo, hi = SCM.song_bars(sc)
    log('song', info.get('beats', {}).get('bpm'), 'bars', round(lo, 3), round(hi, 3), 'sections',
        [(s['label'], round(float(G.bars(s['start'])), 2)) for s in secs])
    st = sc.mixxer_shots
    SCM.sync(sc)
    base, heading, size = SCM.fit_subject(sc)
    unit = max(size)

    def fr(b):
        return transport.frame_at(sc, SCM.bar_time(sc, b))

    # ------------------------------------------------------------------ nothing yet: the orbit camera all through
    n = SCM.apply(sc, wait=True)
    check('a new song: no cameras or lines, Mixxer\'s orbit camera all through', len(st.blocks) == 0 and n == 0 and
          not len(st.lines) and not SCM.used(sc) and sc.camera is not None and sc.camera.name == 'CAM_Mixxer' and
          st.blocks_v == 1 and st.lines_v == 1, len(st.blocks), n, sc.camera and sc.camera.name)
    # ------------------------------------------------------------------ + at the playhead: a line of its own
    sc.frame_set(fr(8.5))
    b_play = transport.bar_position(sc)
    sec8 = SCM.section_at(sc, 8.0)
    uidA = SCM.add_here(sc, b_play)
    t0 = time.time()
    SCM.apply(sc, wait=True)
    itA = SCM.by_uid(sc, uidA)[1]
    pool = SCM.shot_pool(sc, 8.0)
    lineA = itA.line
    check('+ at the playhead: a one-bar camera on a line of its own ("%s"), from the bar line there (bars %g-%g, %s)'
          % (SCM.line_by_uid(sc, lineA)[1].name, itA.b0, itA.b1, sec8['label']),
          len(st.lines) == 1 and SCM.line_by_uid(sc, lineA)[1] is not None and abs(itA.b0 - 8.0) < 1e-6 and
          abs(itA.b1 - 9.0) < 1e-6 and SCM.selection(sc) == [uidA] and SCM.line_selection(sc) == [lineA],
          itA.b0, itA.b1)
    from mixxer import shots as SH
    favs_here = [c for c in SH.favourites() if SH.shot_class(c) == SCM.pace_at(sc, 8.0)]
    check('... the first of the shots for the pace there, your favourites first (%s): a music shot on the beat '
          '(Bars per Lap Auto), another one lap a bar' % itA.shot,
          itA.shot == pool[0] and (not favs_here or itA.shot in favs_here) and
          ((itA.lap_auto and itA.beat_lock) if SCM.is_music(itA.shot) else
           (not itA.lap_auto and itA.lap == 1.0 and SCM.lap_info(sc, uidA)[1] == 1.0)),
          itA.shot, pool[:4], favs_here, round(time.time() - t0, 1))
    # dragged out to the section's end, a shot that isn't cut to a tempo: one lap a bar
    SCM.set_range(sc, uidA, 8.0, min(hi, max(float(G.bars(sec8['end'])), 12.0)))
    SCM.swap(sc, uidA, 'O7' if SCM.shot_info('O7') is not None and not SCM.is_music('O7') else 'O1')
    SCM._GUARD['on'] = True
    itA = SCM.by_uid(sc, uidA)[1]
    itA.lap_auto, itA.lap = False, 1.0
    SCM._GUARD['on'] = False
    SCM.apply(sc, wait=True)
    itA = SCM.by_uid(sc, uidA)[1]
    check('... Shift-drop of a shot that isn\'t cut to a tempo: not on the beat', not itA.beat_lock and
          not SCM.is_music(itA.shot), itA.shot)
    r = runs(sc)
    F0, F1 = fr(8.0), fr(itA.b1) - 1
    check('... keyed on exactly its frames, a marker to it and one back to the orbit camera after it',
          len(r) == 1 and r[0][0] == F0 and r[0][1] == F1 and
          any(m.frame == F0 and m.camera is not None and m.camera.name in (SCM.CAM, SCM.CAM_FLAT)
              for m in sc.timeline_markers) and
          (F1 + 1 > sc.frame_end or any(m.frame == F1 + 1 and m.camera is not None and m.camera.name == 'CAM_Mixxer'
                                        for m in sc.timeline_markers)), r, F0, F1)
    sc.frame_set(F0 + 3)
    cam_in = sc.camera.name
    sc.frame_set(F0 - 3)
    cam_out = sc.camera.name
    check('... the shot camera inside it, the orbit camera before it', cam_in in (SCM.CAM, SCM.CAM_FLAT) and
          cam_out == 'CAM_Mixxer', cam_in, cam_out)
    camA = bpy.data.objects.get(r[0][2])

    def lap_starts_equal(B0, N, k=2):
        """Every lap is the same move on the bars: the camera is at the same place the same way into each lap."""
        ps = [loc_at(camA, sf + SCM.bar_time(sc, B0 + (j + 1.0 / 3.0) * N) * fps) for j in range(k)]
        d = max(float(np.linalg.norm(p - ps[0])) for p in ps)
        return d < 0.03 * unit, round(d, 4)
    ok, d = lap_starts_equal(8.0, 1.0, 3)
    check('... synced to the bars: the camera starts its move again on every bar line', ok, d)
    # ------------------------------------------------------------------ ×2 / ½
    N = SCM.faster(sc, uidA, 2.0)
    SCM.apply(sc, wait=True)
    ok, d = lap_starts_equal(8.0, 0.5, 4)
    check('×2: twice as fast, half a bar a lap (the move starts again on every half bar)', N == 0.5 and
          SCM.lap_info(sc, uidA)[1] == 0.5 and ok, N, d)
    SCM.faster(sc, uidA, 0.5)
    N = SCM.faster(sc, uidA, 0.5)
    SCM.apply(sc, wait=True)
    ok, d = lap_starts_equal(8.0, 2.0, 2)
    check('½ twice: half as fast twice, 2 bars a lap', N == 2.0 and SCM.lap_info(sc, uidA)[1] == 2.0 and ok, N, d)
    itA = SCM.by_uid(sc, uidA)[1]
    SCM._GUARD['on'] = True
    itA.lap_auto = True
    SCM._GUARD['on'] = False
    Na = SCM.lap_now(sc, itA)
    N = SCM.faster(sc, uidA, 2.0)
    check('×2 on Auto: half of what Auto picked (%g -> %g bars a lap)' % (Na, N), N == max(0.5, Na / 2.0) and
          not SCM.by_uid(sc, uidA)[1].lap_auto, Na, N)
    # ------------------------------------------------------------------ Shift-click: another shot
    itA = SCM.by_uid(sc, uidA)[1]
    s0, lap0 = itA.shot, itA.lap
    seen = [s0]
    for k in range(5):
        seen.append(SCM.swap(sc, uidA))
    itA = SCM.by_uid(sc, uidA)[1]
    SCM.apply(sc, wait=True)
    check('Shift-click: another shot each time, in turn through the ones that suit it (%s): a music shot comes in '
          'on the beat (Auto), another keeps the laps' % ' > '.join(seen),
          len(set(seen)) == len(seen) and all(c in SCM.shot_pool(sc, 8.0) for c in seen) and
          ((itA.lap_auto and itA.beat_lock) if SCM.is_music(itA.shot) else (itA.lap == lap0 and not itA.lap_auto))
          and runs(sc) and runs(sc)[0][3] == itA.shot, seen, itA.lap, itA.lap_auto)
    # ------------------------------------------------------------------ the program: the camera that started last
    SCM.set_range(sc, uidA, 8.0, 24.0)
    SCM._GUARD['on'] = True
    itA = SCM.by_uid(sc, uidA)[1]
    itA.shot, itA.lap_auto, itA.lap = 'O1', False, 1.0
    SCM._GUARD['on'] = False
    SCM.apply(sc, wait=True)
    camA = bpy.data.objects.get(SCM.CAM)
    alone = loc_at(camA, sf + SCM.bar_time(sc, 17.4) * fps) if camA is not None else None
    uidB = SCM.add_block(sc, 12.0, 16.0, dict(shot='A36-1', lap_auto=False, lap=1.0))
    lineB = SCM.by_uid(sc, uidB)[1].line
    SCM.apply(sc, wait=True)
    p = prog(sc)
    check('a camera on another line starting inside a longer one: it is on from where it starts, the longer one '
          'comes back when it ends', p == [(8.0, 12.0, uidA), (12.0, 16.0, uidB), (16.0, 24.0, uidA)] and
          lineB != lineA and len(st.lines) == 2, p)
    rr = runs(sc)
    check('... keyed so: three runs, a marker at each change', [x[:2] for x in rr] ==
          [(fr(8.0), fr(12.0) - 1), (fr(12.0), fr(16.0) - 1), (fr(16.0), fr(24.0) - 1)] and
          [x[3] for x in rr] == ['O1', 'A36-1', 'O1'], rr)
    camA = bpy.data.objects.get(SCM.CAM)
    back = loc_at(camA, sf + SCM.bar_time(sc, 17.4) * fps) if camA is not None else None
    check('... the camera that comes back is where its own move is by then (as if it had run all along)',
          alone is not None and back is not None and float(np.linalg.norm(back - alone)) < 0.01 * unit,
          alone, back)
    SCM.set_range(sc, uidB, 12.0, 30.0)
    SCM.apply(sc, wait=True)
    p = prog(sc)
    check('a later camera that runs past the earlier one\'s end: on to its own end', p ==
          [(8.0, 12.0, uidA), (12.0, 30.0, uidB)], p)
    uidC = SCM.add_block(sc, 8.0, 10.0, dict(shot='T1', lap_auto=False, lap=1.0))
    lineC = SCM.by_uid(sc, uidC)[1].line
    SCM.apply(sc, wait=True)
    p = prog(sc)
    check('two starting on the same bar: the higher line (the new one, on top)', p[:2] ==
          [(8.0, 10.0, uidC), (10.0, 12.0, uidA)] and SCM.line_by_uid(sc, lineC)[0] == 0, p)
    SCM.line_by_uid(sc, lineC)[1].mute = True               # (its update keys the cameras again)
    p = prog(sc)
    sc.frame_set(fr(9.0))
    check('a muted line is left out: the camera under it is on there', p[0] == (8.0, 12.0, uidA) and
          sc.camera.name in (SCM.CAM, SCM.CAM_FLAT) and runs(sc)[0][3] == 'O1', p, runs(sc)[:2])
    SCM.line_by_uid(sc, lineC)[1].mute = False
    # ------------------------------------------------------------------ moving between lines, carving on a line
    SCM.set_range(sc, uidC, 26.0, 28.0, line=lineB)
    itB = SCM.by_uid(sc, uidB)[1]
    check('a camera moved onto another line: over what is there on that line (trimmed), its emptied line gone',
          SCM.by_uid(sc, uidC)[1].line == lineB and SCM.line_by_uid(sc, lineC)[1] is None and
          abs(itB.b1 - 26.0) < 1e-6 and len(st.lines) == 2, spans(sc, lineB), len(st.lines))
    check('... dropped inside a longer camera on its line: that one is cut in two around it',
          spans(sc, lineB) == [(12.0, 26.0, 'A36-1'), (26.0, 28.0, 'T1'), (28.0, 30.0, 'A36-1')], spans(sc, lineB))
    SCM.remove_block(sc, SCM.on_line_at(sc, lineB, 29.0).uid)
    SCM.set_range(sc, uidC, 14.0, 16.0)
    sp = spans(sc, lineB)
    check('... and again, further in', len(sp) == 3 and
          sp[0][:2] == (12.0, 14.0) and sp[1][:2] == (14.0, 16.0) and sp[2][:2] == (16.0, 26.0) and
          sp[0][2] == sp[2][2] == 'A36-1', sp)
    SCM.apply(sc, wait=True)
    piece = SCM.on_line_at(sc, lineB, 16.5)
    check('... the second part\'s laps start on its own first bar', piece is not None and
          SCM.lap_info(sc, piece.uid)[0] == 16.0, spans(sc, lineB))
    SCM.set_range(sc, uidB, 10.0, 28.0)
    sp = spans(sc, lineB)
    check('... covering cameras on its line go; the other line is left alone', len(sp) == 1 and
          sp[0][:2] == (10.0, 28.0) and spans(sc, lineA) == [(8.0, 24.0, 'O1')], sp, spans(sc, lineA))
    uidD = SCM.copy_block(sc, uidB, 30.0, 34.0)
    check('Option-drag: a copy on the same line (the same shot and laps)', SCM.by_uid(sc, uidD)[1].line == lineB and
          spans(sc, lineB)[-1] == (30.0, 34.0, 'A36-1') and uidD != uidB, spans(sc, lineB))
    SCM.set_range(sc, uidB, 10.0, 14.0)
    SCM.move_blocks(sc, [uidB, uidD], 2.0)
    check('several cameras moved together keep their places to each other', spans(sc, lineB) ==
          [(12.0, 16.0, 'A36-1'), (32.0, 36.0, 'A36-1')], spans(sc, lineB))
    cps = SCM.copy_blocks(sc, [uidB, uidD], 40.0)
    check('... and copied together (Option-drag)', len(cps) == 2 and (spans(sc, lineB)[-2:] ==
          [(52.0, 56.0, 'A36-1'), (72.0, 76.0, 'A36-1')] if hi >= 76.0 else True), spans(sc, lineB))
    SCM.remove_blocks(sc, cps)
    SCM.set_range(sc, uidD, hi - 1.0, hi + 6.0)
    SCM.set_range(sc, uidB, lo - 3.0, 4.0)
    itD, itB = SCM.by_uid(sc, uidD)[1], SCM.by_uid(sc, uidB)[1]
    check('cameras stay inside the song (its first and last moment)', abs(itD.b1 - hi) < 1e-4 and
          abs(itB.b0 - lo) < 1e-4, round(itB.b0, 3), round(itD.b1, 3), round(lo, 3), round(hi, 3))
    SCM.set_range(sc, uidD, 30.0, 30.1)
    itD = SCM.by_uid(sc, uidD)[1]
    check('never shorter than a beat', abs((itD.b1 - itD.b0) - SCM.MIN_BLOCK) < 1e-6, itD.b0, itD.b1)
    check('a drag snaps to the bar lines (Control: the beats) and the other cameras\' ends',
          SCM.snap(sc, 17.3) == 17.0 and SCM.snap(sc, 17.3, 1.0 / transport.bpb(sc)) == 17.25 and
          abs(SCM.snap(sc, 30.33) - 30.25) < 1e-6 and abs(SCM.snap(sc, 30.33, uid=uidD) - 30.0) < 1e-6,
          SCM.snap(sc, 17.3), SCM.snap(sc, 30.33), SCM.snap(sc, 30.33, uid=uidD))
    # ------------------------------------------------------------------ split, remove
    SCM.set_range(sc, uidB, 4.0, 12.0)
    uidE = SCM.split_block(sc, uidB, 8.0)
    SCM.apply(sc, wait=True)
    check('split at a bar: two cameras on the line with the same shot, the second\'s laps from its own first bar',
          uidE > 0 and SCM.by_uid(sc, uidB)[1].b1 == 8.0 and SCM.by_uid(sc, uidE)[1].b0 == 8.0 and
          SCM.lap_info(sc, uidE)[0] == 8.0 and SCM.by_uid(sc, uidE)[1].line == lineB, spans(sc, lineB))
    SCM.remove_block(sc, uidE)
    SCM.remove_block(sc, uidD)
    SCM.apply(sc, wait=True)
    check('remove: the camera under it (or the orbit camera) there', SCM.block_at(sc, 9.0)[1].uid == uidA and
          SCM.line_by_uid(sc, lineB)[1] is not None, prog(sc))
    SCM.remove_block(sc, uidB)
    check('... the last camera of a line: the line goes too', SCM.line_by_uid(sc, lineB)[1] is None and
          len(st.lines) == 1, len(st.lines))
    # ------------------------------------------------------------------ + on a line: it is cut in two there
    uidF = SCM.add_here(sc, 12.4, line=lineA)
    sp = spans(sc, lineA)
    itF = SCM.by_uid(sc, uidF)[1]
    check('+ inside a camera on its line: a one-bar camera from the bar line there, the camera it lands on cut in '
          'two round it', [x[:2] for x in sp] == [(8.0, 12.0), (12.0, 13.0), (13.0, 24.0)] and
          sp[0][2] == sp[2][2] == 'O1' and abs(itF.b0 - 12.0) < 1e-6 and abs(itF.b1 - 13.0) < 1e-6 and
          itF.shot != 'O1' and itF.line == lineA, sp)
    SCM.remove_block(sc, uidF)
    # ------------------------------------------------------------------ groups
    l2 = SCM.new_line(sc, at=0)
    l3 = SCM.new_line(sc, at=len(st.lines))
    uidG = SCM.add_block(sc, 30.0, 34.0, dict(shot='O1', lap_auto=False, lap=1.0), line=l2)
    uidH = SCM.add_block(sc, 36.0, 40.0, dict(shot='T1', lap_auto=False, lap=1.0), line=l3)
    order0 = [ln.uid for ln in st.lines]
    gid = SCM.group_of_lines(sc, [l2, l3], 'Verse Cams')
    order = [ln.uid for ln in st.lines]
    gi = [i for i, ln in enumerate(st.lines) if ln.group == gid]
    check('group lines: a group with them, its lines together where the first of them was', gid > 0 and
          SCM.group_by_uid(sc, gid)[1].name == 'Verse Cams' and gi == [0, 1] and order[:2] == [l2, l3], order0, order)
    SCM.move_group(sc, gid, len(st.lines))
    order = [ln.uid for ln in st.lines]
    check('... the group moves as one (to the bottom)', order[-2:] == [l2, l3] and order[0] == lineA, order)
    SCM.apply(sc, wait=True)
    have = [u for a, e, u in SCM.resolve(sc)]
    SCM.group_by_uid(sc, gid)[1].mute = True
    gone = [u for a, e, u in SCM.resolve(sc)]
    check('... muting the group leaves its cameras out', uidG in have and uidH in have and uidG not in gone and
          uidH not in gone, have, gone)
    SCM.group_by_uid(sc, gid)[1].mute = False
    SCM.move_line(sc, lineA, 1)                        # (between the group's two lines)
    lnA = SCM.line_by_uid(sc, lineA)[1]
    check('a line moved in among a group\'s lines joins the group', lnA.group == gid and
          [ln.uid for ln in st.lines] == [l2, lineA, l3], [ln.uid for ln in st.lines], lnA.group)
    SCM.set_line_group(sc, lineA, 0)
    lnA = SCM.line_by_uid(sc, lineA)[1]
    check('... and out of it again', lnA.group == 0 and all(ln.group == gid for ln in st.lines if ln.uid in (l2, l3)),
          [(ln.name, ln.group) for ln in st.lines])
    SCM.ungroup(sc, gid)
    check('ungroup: the group goes, its lines stay', SCM.group_by_uid(sc, gid)[1] is None and
          SCM.line_by_uid(sc, l2)[1] is not None and SCM.line_by_uid(sc, l2)[1].group == 0 and not len(st.groups))
    SCM.delete_line(sc, l3)
    check('delete a line: it goes with its cameras', SCM.line_by_uid(sc, l3)[1] is None and
          SCM.by_uid(sc, uidH)[1] is None)
    # ------------------------------------------------------------------ Empty Camera
    SCM.apply(sc, wait=True)
    fb = transport.frame_at(sc, SCM.bar_time(sc, 40.0) + 1e-3)
    sc.frame_set(fb)
    under = sc.camera
    mw0 = under.matrix_world.copy() if under is not None else None
    uidX = SCM.add_empty(sc, 40.0)
    itX = SCM.by_uid(sc, uidX)[1]
    check('an Empty Camera added: one bar from the bar line', abs(itX.b0 - 40.0) < 1e-6 and abs(itX.b1 - 41.0) < 1e-6,
          itX.b0, itX.b1)
    SCM.set_range(sc, uidX, 40.0, 44.0)                    # (its end dragged out over four bars)
    itX = SCM.by_uid(sc, uidX)[1]
    camX = itX.cam
    SCM.apply(sc, wait=True)
    sc.frame_set(fb)
    check('an Empty Camera: a camera object of its own, no keys at all, on its own line', camX is not None and
          camX.get(SCM.EMPTY_TAG) and camX.animation_data is None and
          (camX.data.animation_data is None or camX.data.animation_data.action is None) and itX.empty and
          not itX.shot and SCM.line_by_uid(sc, itX.line)[0] == 0, camX and camX.name)
    check('... showing what the song showed there (where the picture was)', mw0 is not None and
          max(abs(a - b) for ra, rb in zip(camX.matrix_world, mw0) for a, b in zip(ra, rb)) < 1e-3, under.name)
    check('... the song cuts to it where it is on', sc.camera == camX and
          any(r_[2] == camX.name for r_ in runs(sc)), sc.camera.name, runs(sc)[-2:])
    z0 = camX.location.z
    camX.location.z += 1.5
    SCM.apply(sc, wait=True)
    check('... moving it yourself stays (the keys never touch it)', abs(camX.location.z - (z0 + 1.5)) < 1e-4 and
          camX.animation_data is None)
    uidX2 = SCM.split_block(sc, uidX, 42.0)
    check('split: both parts show the same camera', SCM.by_uid(sc, uidX2)[1].cam == camX and
          SCM.by_uid(sc, uidX)[1].cam == camX)
    SCM.remove_block(sc, uidX2)
    check('... removing one part keeps the camera', bpy.data.objects.get(camX.name) is not None)
    cp = SCM.copy_blocks(sc, [uidX], 4.0)
    camX3 = SCM.by_uid(sc, cp[0])[1].cam
    check('Option-drag copy: a camera of its own (a copy of it)', camX3 is not None and camX3 != camX and
          camX3.get(SCM.EMPTY_TAG) and max(abs(a - b) for a, b in zip(camX3.location, camX.location)) < 1e-6,
          camX3 and camX3.name)
    nm3 = camX3.name
    SCM.remove_block(sc, cp[0])
    check('... removing the copy removes its camera', bpy.data.objects.get(nm3) is None)
    nmX = camX.name
    SCM.swap(sc, uidX, 'O1')
    itX = SCM.by_uid(sc, uidX)[1]
    check('a shot dropped on an Empty Camera: it becomes that shot (its camera goes)', not itX.empty and
          itX.shot == 'O1' and itX.cam is None and bpy.data.objects.get(nmX) is None)
    SCM.make_empty(sc, uidX)
    itX = SCM.by_uid(sc, uidX)[1]
    check('... and back: a shot camera made an Empty Camera where its picture is', itX.empty and itX.cam is not None
          and not itX.shot)
    mine = bpy.data.objects.new('My Camera', bpy.data.cameras.new('My Camera'))
    sc.collection.objects.link(mine)
    SCM.remove_block(sc, uidX)
    check('... removed: its camera goes too, a camera you made yourself is never touched',
          not any(o.get(SCM.EMPTY_TAG) for o in bpy.data.objects) and bpy.data.objects.get('My Camera') is not None)
    bpy.data.objects.remove(mine)
    # ------------------------------------------------------------------ beat lights and Drum Cam where a camera is on
    SCM.remove_blocks(sc, [it.uid for it in st.blocks])
    uidL = SCM.add_block(sc, 6.0, 12.0, dict(shot='O1', lap_auto=False, lap=1.0, lights='FLASH', trigger='BEAT'))
    uidM = SCM.add_block(sc, 8.0, 10.0, dict(shot='T1', lap_auto=False, lap=1.0))
    SCM.apply(sc, wait=True)
    ring = [o for o in SCM._light_objects() if o.name.startswith('L_Beat_Ring_')]
    fc = next((f for f in fcurves(ring[0]) if f.data_path == '["mx_lev"]'), None) if ring else None
    if fc is not None:
        ks = np.empty(2 * len(fc.keyframe_points), np.float32)
        fc.keyframe_points.foreach_get('co', ks)
        kt, kv = ks[0::2], ks[1::2]

        def lit(a, e):
            return [(t, v) for t, v in zip(kt, kv) if v > 1e-4 and a <= t <= e]
        out_ = [(t, v) for t, v in zip(kt, kv) if v > 1e-4 and not (fr(6.0) <= t <= fr(12.0) - 1)]
        check('beat lights on a camera: lit where it is on, dark under a camera that started later',
              not out_ and len(lit(fr(6.0), fr(8.0) - 1)) > 2 and len(lit(fr(10.0), fr(12.0) - 1)) > 2 and
              not lit(fr(8.0) + 1, fr(10.0) - 2), len(lit(fr(6.0), fr(8.0) - 1)), lit(fr(8.0) + 1, fr(10.0) - 2)[:3])
    else:
        check('beat lights on a camera: lit where it is on, dark under a camera that started later', False, 'no ring')
    SCM._GUARD['on'] = True
    itL = SCM.by_uid(sc, uidL)[1]
    itL.drum, itL.drum_preset, itL.lights = True, 'KICK', 'OFF'
    SCM._GUARD['on'] = False
    SCM.apply(sc, wait=True)
    clips = SCM.drum_clips(sc)
    t6, t12 = SCM.bar_time(sc, 6.0), SCM.bar_time(sc, 12.0)
    drum_runs = [r_ for r_ in runs(sc) if len(r_) > 4 and r_[4] == 1]
    check('Drum Cam on a camera: its cuts all along it, each pointing at it; keyed only where it is on (%d cuts)' %
          len(clips), len(clips) >= 1 and all(c['index'] == uidL and c['start'] >= t6 - 1e-3 and
                                              c['end'] <= t12 + 1e-3 for c in clips) and
          not any(fr(8.0) <= r_[0] < fr(10.0) for r_ in drum_runs),
          [(round(c['start'], 2), c['code']) for c in clips][:5], drum_runs[:4])
    drum_name = SCM.swap(sc, uidL)
    check('Shift-click a Drum Cam camera: its next Drum Cam', SCM.by_uid(sc, uidL)[1].drum and
          SCM.by_uid(sc, uidL)[1].drum_preset != 'KICK', drum_name)
    SCM.remove_blocks(sc, [it.uid for it in st.blocks])
    # ------------------------------------------------------------------ Auto Shots: a group, a line per section
    from mixxer import songfeel
    by_feel = songfeel.timing_on(sc) and songfeel.measured(sc)
    any_auto = set(c for v in AUTO.values() for c in v)
    uidU = SCM.add_block(sc, 40.5, 44.0, dict(shot='T1', lap_auto=False, lap=1.0))     # your own camera
    # (with your favourites and a camera every 8 bars: bl_favshots.py; here by section, the shots of its label)
    st.auto_prefer_favs, st.auto_only_favs, st.auto_every = False, False, '0'
    SCM.auto_fill(sc, overwrite=True, wait=True)
    ag = [g for g in st.groups if g.kind == 'AUTO']
    al = [ln for ln in st.lines if ag and ln.group == ag[0].uid]
    sp = [it for it in SCM.blocks(sc) if al and it.line in {ln.uid for ln in al}]
    exact = len(sp) == len(secs) and all(abs(it.b0 - float(G.bars(s["start"]))) < 1e-5 and
                                         abs(it.b1 - float(G.bars(s["end"]))) < 1e-5 for it, s in zip(sp, secs))
    labels = [(s['label'], it.shot, it.lights) for it, s in zip(sp, secs)]
    from mixxer import shots as SH0
    check('Auto Shots: a group of lines ("Auto Shots", closed), a camera on every section\'s bars, by its pace and '
          'what it is, each on the beat (v21: music shots only)', len(ag) == 1 and not ag[0].open and
          len(al) == len(secs) and exact and
          all(it.lap_auto and it.beat_lock and it.shot in SH0.sync_pool(s['label'].title(),
                                                                       SCM.pace_at(sc, it.b0 + 1e-3, it.b1))
              for it, s in zip(sp, secs)), labels[:6], 'by feel' if by_feel else '')
    check('... under your own lines; your camera stays and is on where it starts',
          [ln.uid for ln in st.lines][-len(al):] == [ln.uid for ln in al] and SCM.by_uid(sc, uidU)[1] is not None and
          SCM.block_at(sc, 40.6)[1] is not None and SCM.block_at(sc, 40.6)[1].uid == uidU)
    from mixxer import shots as SH_
    check('... beat lights on the drops (Kick & Snare; a hidden-light music shot brings its own, on its own beats)',
          all(it.lights == 'DRUMS' if it.shot not in SH_.SHOT_LIGHTS else
              (it.lights, it.trigger) == (SH_.SHOT_LIGHTS[it.shot], 'SHOT')
              for it, s in zip(sp, secs) if s['label'] == 'Drop'), labels)
    SCM.remove_block(sc, uidU)
    SCM.apply(sc, wait=True)
    rr = runs(sc)
    check('... keyed exactly on the sections\' frames', len(rr) == len(secs) and
          all(r_[0] == transport.frame_at(sc, s['start']) and
              r_[1] == min(transport.frame_at(sc, s['end']) - 1, sc.frame_end) for r_, s in zip(rr, secs)),
          rr[:3])
    n_lines = len(st.lines)
    SCM.auto_fill(sc, overwrite=True, wait=True)
    check('Auto Shots again: it replaces its own group (no second group)', len([g for g in st.groups
                                                                               if g.kind == 'AUTO']) == 1 and
          len(st.lines) == n_lines, len(st.lines), n_lines)
    keep = [(it.uid, it.shot) for it in SCM.blocks(sc)]
    gone = keep[1]
    SCM.remove_block(sc, gone[0])
    SCM.auto_fill(sc, overwrite=False, wait=True)
    now_ = [(it.uid, it.shot) for it in SCM.blocks(sc)]
    ag = [g for g in st.groups if g.kind == 'AUTO']
    check('Auto Shots, not replacing: only the stretch without a camera gets one (in the same group)',
          len(now_) == len(keep) and [x for x in now_ if x[0] != now_[1][0]] == [x for x in keep if x[0] != gone[0]]
          and now_[1][0] != gone[0] and len(ag) == 1 and SCM.by_uid(sc, now_[1][0])[1].line in
          {ln.uid for ln in st.lines if ln.group == ag[0].uid}, now_[:4], keep[:4])
    # ------------------------------------------------------------------ Drum Cam for every section: a group on top
    n_runs = SCM.drum_fill(sc, 'KICK', wait=True)
    dg = [g for g in st.groups if g.kind == 'DRUM']
    dl = [ln for ln in st.lines if dg and ln.group == dg[0].uid]
    check('Drum Cam for every section: a group of lines on top ("Drum Cam"), on everywhere', len(dg) == 1 and
          len(dl) == len(secs) and st.lines[0].group == dg[0].uid and
          all(SCM.by_uid(sc, u)[1].drum for a, e, u in SCM.resolve(sc)) and n_runs > 0, len(dl), n_runs)
    SCM.drum_fill(sc, 'SNARE', wait=True)
    check('... used again: it replaces its own group', len([g for g in st.groups if g.kind == 'DRUM']) == 1 and
          all(SCM.by_uid(sc, u)[1].drum_preset == 'SNARE' for a, e, u in SCM.resolve(sc)))
    SCM.group_by_uid(sc, [g for g in st.groups if g.kind == 'DRUM'][0].uid)[1].mute = True
    check('... muted: the Auto Shots under it are on again', all(not SCM.by_uid(sc, u)[1].drum
                                                                 for a, e, u in SCM.resolve(sc)))
    # ------------------------------------------------------------------ the arrangement changes: cameras stay
    before = spans(sc)
    secs_e = [dict(x) for x in secs]
    if len(secs_e) >= 2:
        mid = SCM.bar_time(sc, round(float(G.bars(0.5 * (secs_e[1]['start'] + secs_e[1]['end'])))))
        secs_e.insert(2, dict(secs_e[1], start=mid))
    bake.set_sections(sc, secs_e)
    check('a section split: the cameras stay where they are (they don\'t follow the arrangement)',
          spans(sc) == before and len(SCM.song_sections(sc)) == len(secs) + 1, spans(sc)[:3], before[:3])
    bake.set_sections(sc, [dict(x) for x in secs])
    # ------------------------------------------------------------------ older files
    SCM.clear(sc)
    SCM._GUARD['on'] = True
    for (a, e, code) in ((8.0, 12.0, 'O1'), (12.0, 16.0, 'T1'), (20.0, 24.0, 'A36-1')):
        it = st.blocks.add()
        it.uid = st.uid_next
        st.uid_next += 1
        it.b0, it.b1, it.shot, it.lap_auto, it.lap = a, e, code, False, 1.0
    st.lines_v = 0
    SCM._GUARD['on'] = False
    SCM.sync(sc)
    check('a file from before camera lines: its cameras on one line, as they were', st.lines_v == 1 and
          len(st.lines) == 1 and all(it.line == st.lines[0].uid for it in st.blocks) and
          [(a, e) for a, e, u in prog(sc)] == [(8.0, 12.0), (12.0, 16.0), (20.0, 24.0)], prog(sc))
    SCM.clear(sc)
    rows_want = {1: ('O1', 'OFF'), 2: ('A16', 'FLASH'), 3: ('', 'CHASE')}
    SCM._GUARD['on'] = True
    st.sections.clear()
    for i, s in enumerate(secs):
        it = st.sections.add()
        it.start, it.label = s['start'], s['label']
        if i in rows_want:
            it.shot, it.lights = rows_want[i]
            it.lap_auto = i != 2
            it.lap = 2.0
    st.blocks_v = 0
    SCM._GUARD['on'] = False
    SCM.sync(sc)
    bl = list(SCM.blocks(sc))
    want_spans = [(float(G.bars(secs[i]['start'])), float(G.bars(secs[i]['end']))) for i in sorted(rows_want)
                  if i < len(secs)]
    check('a file from before camera blocks: each section\'s camera becomes a camera on the section\'s bars, '
          'all on one line', len(bl) == len(want_spans) and all(abs(it.b0 - a) < 1e-5 and abs(it.b1 - e) < 1e-5
                                                               for it, (a, e) in zip(bl, want_spans)) and
          [it.shot for it in bl] == [rows_want[i][0] for i in sorted(rows_want)][:len(bl)] and st.blocks_v == 1 and
          bl[1].lap == 2.0 and not bl[1].lap_auto and len(st.lines) == 1 and
          all(it.line == st.lines[0].uid for it in bl), [(round(it.b0, 3), round(it.b1, 3), it.shot) for it in bl])
    SCM.apply(sc, wait=True)
    rr = runs(sc)
    check('... keyed exactly where the sections were (the same frames as before)',
          [tuple(r_[:2]) for r_ in rr] == [(transport.frame_at(sc, secs[i]['start']),
                                            min(transport.frame_at(sc, secs[i]['end']) - 1, sc.frame_end))
                                           for i in (1, 2) if i < len(secs)], rr)
    SCM.sync(sc)
    check('... read once (a second look changes nothing)', len(SCM.blocks(sc)) == len(bl) and len(st.lines) == 1)
    # ------------------------------------------------------------------ plain keys: no Python at render time
    cam = bpy.data.objects.get(SCM.CAM)
    drv = [d for d in (cam.animation_data.drivers if cam is not None and cam.animation_data else [])]
    check('the cameras are plain keys (no drivers on them: nothing runs at render time)', cam is not None and not drv)
    SCM.add_empty(sc, 30.0)
    SCM.clear(sc)
    check('Clear: no cameras, lines, groups or Empty Cameras, the orbit camera, the old rows not read again',
          len(st.blocks) == 0 and not len(st.lines) and not len(st.groups) and not runs(sc) and
          sc.camera.name == 'CAM_Mixxer' and not SCM.sync(sc) and len(st.blocks) == 0 and
          not any(o.get(SCM.EMPTY_TAG) for o in bpy.data.objects))
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())

n_ok = sum(1 for v in res['checks'].values() if v)
log('RESULT', '%d / %d checks' % (n_ok, len(res['checks'])), 'errors:', len(res['errors']))
with open(os.path.join(OUT, 'result.json'), 'w') as f:
    json.dump(res, f, indent=1)
