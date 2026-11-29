"""Background test for section cameras: Machine Shots as camera blocks on a song's sections, laid on its bars, with
beat lights.

Records shots in a background Blender (shots/sampler.py) into the test's own folder, keys CAM_MX_Shot, checks the
laps against the bars, the cuts, the markers switching cameras, an older file's DreamSequence camera removed around
them, the beat lights
(levels, the camera-following patterns, the brightness knob), motion blur on and back, the cameras staying put
through section edits, and renders a strip of stills. (bl_blocks.py: moving, resizing, + and the rest.)

Blender -b --factory-startup --python bl_shots.py -- <src> <analysis_dir> <out_dir> [render_pct]
"""
import json
import math
import os
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
PCT = int(argv[3]) if len(argv) > 3 else 20
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files'))
SHOTCACHE = os.path.join(OUT, 'shotcache')
res = {'errors': [], 'checks': {}}


def log(*a):
    print('MXSHOTS', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def fcurves(idb):
    from mixxer import bake
    ad = getattr(idb, 'animation_data', None)
    if ad is None or ad.action is None:
        return []
    return list(bake._fcurves(idb))


def az_of(cam, base):
    p = cam.matrix_world.translation
    return math.degrees(math.atan2(p.y - base[1], p.x - base[0]))


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, sectioncams as SCM, transport
    from mixxer.shots import retime as RT, sampler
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
    log('song', info.get('beats', {}).get('bpm'), 'sections', [(s['label'], round(s['start'], 2)) for s in secs])
    st = sc.mixxer_shots
    SCM.sync(sc)
    check('no cameras until you put one (camera blocks of their own, not a row per section)',
          len(st.blocks) == 0 and st.blocks_v == 1, len(st.blocks))

    def put(i, code, lights='OFF', trig='BEAT', **kw):
        """A camera on section i's bars (what a row per section used to be)."""
        _s, b0, b1 = SCM._section_spans(sc)[i]
        d = dict(shot=code, lights=lights, trigger=trig)
        d.update(kw)
        return SCM.add_block(sc, b0, b1, d, select_it=False)

    def blk(i, sections=None):
        """The camera on section i's first bar."""
        s_ = (sections or SCM.song_sections(sc))[i]
        return SCM.block_at(sc, transport.bar_position(sc, s_['start']) + 1e-3)[1]
    dg = bpy.context.evaluated_depsgraph_get()
    for o in layers.layer_objects():
        ev = o.evaluated_get(dg)
        cs = [ev.matrix_world @ Vector(c) for c in ev.bound_box]
        lo = [min(c[k] for c in cs) for k in range(3)]
        hi = [max(c[k] for c in cs) for k in range(3)]
        log('layer', o.name, o.get('mx_style'), 'hidden' if o.hide_render else '', [round(v, 1) for v in lo],
            [round(v, 1) for v in hi])
    base, heading, size = SCM.fit_subject(sc)
    check('the subject: the visualizers\' box, its front facing the orbit camera (-Y)',
          all(v > 0.5 for v in size) and abs(math.degrees(heading) + 90.0) < 1e-6, [round(v, 2) for v in size],
          round(math.degrees(heading), 1))
    mb0 = (sc.render.use_motion_blur, sc.render.motion_blur_shutter)
    # ------------------------------------------------------------------ shots on sections
    picks = {0: ('O1', 'FLASH', 'BEAT'), 1: ('A16', 'OFF', 'BEAT'), 2: ('M120-16', 'DRUMS', 'KICK'),
             3: ('X1', 'CHASE', 'SNARE')}
    picks = {i: v for i, v in picks.items() if i < len(secs)}
    for i, (code, lights, trig) in picks.items():
        put(i, code, lights, trig)
    t0 = time.time()
    n = SCM.apply(sc, wait=True)
    rec_s = time.time() - t0
    errs = sampler.last_errors()
    check('the shots are recorded in a background Blender and keyed (%.1f s)' % rec_s, n == len(picks) and not errs,
          n, errs)
    files = sorted(os.listdir(os.path.join(SHOTCACHE, '_shots', sampler.KIT_VERSION)))
    check('recordings kept in the song folder\'s _shots (not in your file)', sum(f.endswith('.json') for f in files)
          == len(picks), files[:6])
    cam = bpy.data.objects.get(SCM.CAM)
    flat = bpy.data.objects.get(SCM.CAM_FLAT)
    fcs = fcurves(cam)
    check('CAM_MX_Shot keyed (location, rotation, lens) and an orthographic CAM_MX_ShotFlat for X1',
          cam is not None and len([f for f in fcs if f.data_path in ('location', 'rotation_quaternion')]) == 7 and
          any(f.data_path == 'lens' for f in fcurves(cam.data)) and flat is not None and
          flat.data.type == 'ORTHO' and any(f.data_path == 'ortho_scale' for f in fcurves(flat.data)))
    loc = next(f for f in fcs if f.data_path == 'location' and f.array_index == 0)
    ts = np.empty(2 * len(loc.keyframe_points), np.float32)
    loc.keyframe_points.foreach_get('co', ts)
    ts = ts[0::2]
    F0 = transport.frame_at(sc, secs[0]['start'])
    F1 = transport.frame_at(sc, secs[0]['end']) - 1
    in0 = ts[(ts >= F0) & (ts <= F1)]
    check('keys on every half frame through the section', np.allclose(np.diff(in0), 0.5), len(in0))
    # markers
    mk = [(m.name, m.frame, m.camera.name if m.camera else '') for m in sc.timeline_markers if m.camera]
    log('markers', mk[:12])
    check('a marker switches to the shot camera where each shot section starts',
          all(any(f == transport.frame_at(sc, secs[i]['start']) and c in (SCM.CAM, SCM.CAM_FLAT) for _, f, c in mk)
              for i in picks))
    G = SCM.grid(sc)
    # the turntable on section 0 goes round once per lap
    it0 = blk(0, secs)
    data0, back0 = sampler.recorded(sc, 'O1', size)
    shot0 = RT.Shot(data0)
    _, _, B0, N0, bar_s = SCM.plan(sc, it0, G, shot0)
    fa = int(round(float(G.frame(G.time_at_bar(B0 + 0.5)))))
    fb = int(round(float(G.frame(G.time_at_bar(B0 + 0.5 + N0 / 4.0)))))
    sc.frame_set(fa)
    a0 = az_of(sc.camera, base)
    cam_a = sc.camera.name
    sc.frame_set(fb)
    a1 = az_of(sc.camera, base)
    turn = ((a1 - a0) + 180.0) % 360.0 - 180.0
    want = 360.0 * float(G.bars(G.time(fb)) - G.bars(G.time(fa))) / N0
    check('O1 (Turntable 360) on its section: the shot camera, turning with the bars (%g bars a lap, %.2fx its '
          'speed)' % (N0, RT.speed_of(shot0, N0, bar_s)), cam_a == SCM.CAM and abs(abs(turn) - want) < 0.5,
          round(turn, 2), round(want, 2))
    # cuts inside A16 stay cuts: Constant keys inside section 1
    if 1 in picks:
        F0b = transport.frame_at(sc, secs[1]['start'])
        F1b = transport.frame_at(sc, secs[1]['end']) - 1
        ip = np.empty(len(loc.keyframe_points), np.int32)
        loc.keyframe_points.foreach_get('interpolation', ip)
        const_t = ts[(ip == 0) & (ts > F0b) & (ts < F1b)]
        frac = sorted(set(round(float(x) % 1.0, 2) for x in const_t))
        check('A16\'s cuts stay cuts: Constant keys half a frame before each new set-up', len(const_t) >= 4 and
              frac == [0.5], len(const_t), frac)
    # back to the orbit camera after the shot sections
    last = max(picks)
    if last + 1 < len(secs):
        fx = transport.frame_at(sc, secs[last + 1]['start']) + 2
        sc.frame_set(fx)
        check('after the shot sections, Mixxer\'s orbit camera again', sc.camera.name == 'CAM_Mixxer',
              sc.camera.name)
    check('motion blur on for the shots\' whips', sc.render.use_motion_blur and sc.render.motion_blur_shutter == 0.5)
    # ------------------------------------------------------------------ beat lights
    ring = [o for o in SCM._light_objects() if o.name.startswith('L_Beat_Ring_')]
    check('the hidden ring: 16 soft area panels above the subject', len(ring) == 16 and
          all(o.data.type == 'AREA' for o in ring) and all(o.location.z > base.z + size[2] for o in ring))
    beats, bars = SCM._beat_frames(sc)
    F0 = transport.frame_at(sc, secs[0]['start'])
    F1 = transport.frame_at(sc, secs[0]['end']) - 1
    down = [int(round(f)) for f in bars if F0 + 4 <= f <= F1 - 4]
    if down:
        f = down[0]
        sc.frame_set(f)
        e_hit = [o.data.energy for o in ring]
        sc.frame_set(f + 6)
        e_after = [o.data.energy for o in ring]
        E = ring[0]['mx_E']
        check('Ring Flash on the beat: every panel at full on the downbeat (%.0f W), most of them dark after' % E,
              min(e_hit) > 0.95 * E and max(e_hit) < 1.05 * E * 1.0001 and float(np.median(e_after)) < 0.2 * E,
              round(min(e_hit), 1), round(float(np.median(e_after)), 1))
        sc.mixxer_shots.lights_power = 0.5
        sc.frame_set(f)
        check('one knob for all the beat lights (live, no re-keying)', abs(ring[0].data.energy - 0.5 * E) < 1e-3 * E,
              round(ring[0].data.energy, 2))
        sc.mixxer_shots.lights_power = 1.0
    # Kick & Snare in section 2 on the kicks
    if 2 in picks:
        kicks = SCM._channel_hits(sc, 'kick')
        F0c = transport.frame_at(sc, secs[2]['start'])
        F1c = transport.frame_at(sc, secs[2]['end']) - 1
        fsn = np.asarray([transport.start_frame(sc) + t * transport.fps(sc) for t, w in SCM._channel_hits(sc, 'snare')])
        fk = [transport.start_frame(sc) + int(round(t * transport.fps(sc))) for t, w in kicks]
        fk = [f for f in fk if F0c + 2 <= f <= F1c - 2 and (not len(fsn) or np.min(np.abs(fsn - f)) >= 4)]
        check('the song\'s kicks are there for the stem triggers (from its analysis)', len(kicks) > 50, len(kicks))
        if fk:
            sc.frame_set(fk[0])
            cama = az_of(SCM.camera_at(sc, fk[0]), base)
            lit = [o for o in ring if o.data.energy > 0.5 * o['mx_E']]
            angs = [math.degrees(math.atan2(o.location.y - base.y, o.location.x - base.x)) for o in lit]
            near = sum(1 for a in angs if abs(((a - cama) + 180.0) % 360.0 - 180.0) < 75.0) >= 0.8 * len(angs)
            check('Kick & Snare: a kick lights the panels on the camera\'s side', bool(lit) and near, len(lit),
                  round(cama, 1), [round(a) for a in angs][:4])
    # ------------------------------------------------------------------ an older file's DreamSequence camera
    # (removed in v14): it was the song's camera around the shot sections; opening such a file puts the orbit
    # camera back there and leaves the shots alone
    from mixxer import legacy
    dcam = bpy.data.objects.new('CAM_MX_Dream', bpy.data.cameras.new('CAM_MX_Dream'))
    sc.collection.objects.link(dcam)
    dcam.location = (3.0, -9.0, 2.0)
    dcam.keyframe_insert('location', frame=1)
    sc['mixxer_dream'] = {'enabled': 1}
    sc['mx_dream_markers'] = []
    back = [m for m in sc.timeline_markers if m.name.startswith('◁') and m.camera is not None]
    ours = json.loads(sc.get(SCM.MARK, '[]') or '[]')
    ren = set((m.name, m.frame) for m in back)
    sc[SCM.MARK] = json.dumps([['◁ Dream' if (n, f) in ren else n, f] for n, f in ours])
    for m in back:                       # (the shot sections handed back to it: '◁ Dream')
        m.name, m.camera = '◁ Dream', dcam
    mid0 = transport.frame_at(sc, 0.5 * (secs[0]['start'] + secs[0]['end']))
    f_out = transport.frame_at(sc, secs[last + 1]['start']) + 3 if last + 1 < len(secs) else None
    n_clean = legacy.clean()
    sc.frame_set(mid0)
    c_in = sc.camera.name
    c_out = None
    if f_out is not None:
        sc.frame_set(f_out)
        c_out = sc.camera.name
    check('an older file\'s DreamSequence camera is removed: the shot sections keep their shots, the orbit camera is '
          'back after them', n_clean and bpy.data.objects.get('CAM_MX_Dream') is None and 'mixxer_dream' not in
          sc.keys() and c_in == SCM.CAM and (c_out is None or c_out == 'CAM_Mixxer') and bool(back) and
          not [m for m in sc.timeline_markers if 'Dream' in m.name], c_in, c_out, len(back))
    sc.frame_set(mid0)
    # ------------------------------------------------------------------ section edits
    secs_e = [dict(s) for s in secs]
    mid = secs_e[0]['start'] + 0.5 * (secs_e[0]['end'] - secs_e[0]['start'])
    t_split = transport.time_at_bar(sc, round(transport.bar_position(sc, mid)))
    secs_e.insert(1, dict(secs_e[0], start=t_split))
    spans0 = [(round(x.b0, 4), round(x.b1, 4), x.shot) for x in st.blocks]
    bake.set_sections(sc, secs_e)
    b_first = blk(0)
    check('split a section: the cameras stay as they are (one camera across both pieces)',
          [(round(x.b0, 4), round(x.b1, 4), x.shot) for x in st.blocks] == spans0 and b_first.shot == 'O1' and
          blk(1) is not None and blk(1).uid == b_first.uid and blk(2).shot == 'A16',
          [(round(x.b0, 2), x.shot) for x in st.blocks][:5])
    mk2 = [m for m in sc.timeline_markers if m.camera is not None and m.name.startswith('▶')]
    check('... no new marker where the arrangement was split (the camera runs on)',
          not any(m.frame == transport.frame_at(sc, t_split) for m in mk2))
    d = SCM.describe(sc, b_first.uid)
    check('the camera says how the shot runs', 'bar' in d and 'x its own speed' in d, d)
    # where the subject sits in the orthographic shot's picture
    if 3 in picks:
        from bpy_extras.object_utils import world_to_camera_view
        f3 = transport.frame_at(sc, 0.5 * (secs[3]['start'] + secs[3]['end']))
        sc.frame_set(f3)
        c3 = base + Vector((0.0, 0.0, 0.45 * size[2]))
        v = world_to_camera_view(sc, sc.camera, c3)
        log('X1 at frame', f3, 'camera', sc.camera.name, sc.camera.data.type, round(sc.camera.data.ortho_scale, 2),
            'cam at', [round(x, 1) for x in sc.camera.matrix_world.translation], 'subject in view', [round(x, 3) for x in v])
        check('the orthographic shot keeps the subject in the picture', 0.0 < v.x < 1.0 and 0.0 < v.y < 1.0 and
              v.z > 0, [round(x, 3) for x in v])
    # ------------------------------------------------------------------ stills
    stills = []
    sc.render.resolution_percentage = PCT
    sc.render.image_settings.file_format = 'PNG'
    sc.eevee.taa_render_samples = 8
    secs = SCM.song_sections(sc)
    for i in range(min(5, len(secs))):
        for frac in (0.25, 0.6):
            f = transport.frame_at(sc, secs[i]['start'] + frac * (secs[i]['end'] - secs[i]['start']))
            sc.frame_set(f)
            p = os.path.join(OUT, 'still_s%d_%02d.png' % (i, int(frac * 100)))
            sc.render.filepath = p
            bpy.ops.render.render(write_still=True)
            b_ = SCM.block_at(sc, transport.bar_position(sc, (f - transport.start_frame(sc)) /
                                                         transport.fps(sc)))[1]
            stills.append((p, sc.camera.name, b_.shot if b_ is not None else ''))
    res['stills'] = stills
    check('stills rendered', all(os.path.exists(p) for p, _, _ in stills), len(stills))
    # ------------------------------------------------------------------ clear
    SCM.clear(sc)
    check('Clear All: the shot cameras, their markers and the beat lights go, motion blur as it was',
          bpy.data.objects.get(SCM.CAM) is None and bpy.data.objects.get(SCM.CAM_FLAT) is None and
          not [m for m in sc.timeline_markers if m.camera is not None and m.camera.name.startswith('CAM_MX_Shot')]
          and not SCM._light_objects() and (sc.render.use_motion_blur, sc.render.motion_blur_shutter) == mb0 and
          sc.camera.name == 'CAM_Mixxer', sc.camera.name)
    # auto shots
    n_auto = SCM.auto_fill(sc, wait=True, prefer=False, only=False, every=0)    # (by section: favourites in bl_favshots)
    labs = [(SCM.section_at(sc, x.b0)['label'], x.shot, x.lights) for x in st.blocks]
    check('Auto Shots: a camera for every section by what it is, lights on the drops',
          n_auto == len(st.blocks) == len(SCM.song_sections(sc)) and all(x.shot for x in st.blocks), labs[:6])
    check('... each at the speed it was made at (Auto bars per lap)', all(x.lap_auto for x in st.blocks))
    SCM.clear(sc)
    # ================================================================== v12: laps you drag, Drum Cam, previews
    secs = SCM.song_sections(sc)
    SCM._GUARD['on'] = True
    st.sections.clear()                             # rows saved before draggable laps (and before camera blocks)
    for s_ in secs:
        r_ = st.sections.add()
        r_.start, r_.label = s_['start'], s_['label']
    st.sections[0].bars = '4'
    st.sections[1].bars = 'AUTO'
    SCM._GUARD['on'] = False
    SCM._migrate(st)
    check('an older file\'s Bars per Lap reads into the lap: 4 bars stays 4 bars, Auto stays Auto',
          not st.sections[0].lap_auto and st.sections[0].lap == 4.0 and st.sections[1].lap_auto and
          'bars' not in st.sections[0].keys(), st.sections[0].lap_auto, st.sections[0].lap)
    SCM._GUARD['on'] = True
    st.sections[0].lap_auto, st.sections[0].lap = True, 1.0
    SCM._GUARD['on'] = False
    bpy.ops.mixxer.shot_set(section=0, code='O1')
    it0 = blk(0)
    check('a shot put on a section by hand comes in at 1 bar a lap', not it0.lap_auto and it0.lap == 1.0 and
          '1 bar a lap' in SCM.describe(sc, it0.uid), SCM.describe(sc, it0.uid))
    it0.lap = 1.3
    check('laps snap to half bars (1.3 -> 1½)', it0.lap == 1.5 and '1½ bars a lap' in SCM.describe(sc, it0.uid),
          it0.lap, SCM.describe(sc, it0.uid))
    li = SCM.lap_info(sc, it0.uid)
    G = SCM.grid(sc)
    Bk = max(li[0], float(G.bars(G.time(transport.frame_at(sc, secs[0]['start']) + 2))))   # inside the keys
    fa = int(round(float(G.frame(G.time_at_bar(Bk + 0.25)))))
    fb = int(round(float(G.frame(G.time_at_bar(Bk + 0.25 + 1.5 / 4.0)))))
    shot_cam = bpy.data.objects[SCM.CAM]
    sc.frame_set(fa)
    a0 = az_of(shot_cam, base)
    sc.frame_set(fb)
    a1 = az_of(shot_cam, base)
    turn = abs(((a1 - a0) + 180.0) % 360.0 - 180.0)
    want = 360.0 * float(G.bars(G.time(fb)) - G.bars(G.time(fa))) / 1.5
    check('the turntable on 1½ bars a lap: a quarter turn every 3/8 bar (%.1f deg)' % turn, abs(turn - want) < 1.0,
          round(want, 1))
    SCM.clear(sc)
    # ------------------------------------------------------------------ Drum Cam
    st.drum_every = '1'
    t0 = time.time()
    n_runs = SCM.drum_fill(sc, 'KICK', wait=True)
    clips = SCM.drum_clips(sc)
    log('drum cam', len(clips), 'cuts in %.1f s' % (time.time() - t0), [(round(c['start'], 2), c['kind'], c['code'])
                                                                          for c in clips[:10]])
    check('Drum Cam (Kick Cuts, every bar) all through: a cut on the kicks, every cut keyed',
          len(clips) > 2 * len(secs) and n_runs == len(clips) and not sampler.last_errors(), len(clips), n_runs)
    kick_t = np.asarray([t for t, w in SCM._channel_hits(sc, 'kick')])
    on_kick = [c for c in clips if c['kind'] == 'kick']
    near = [float(np.min(np.abs(kick_t - c['start']))) for c in on_kick]
    check('... the cuts land on kicks on the 1 (within 50 ms: a kick that close to the bar line cuts on it)',
          bool(on_kick) and max(near) < 0.05, round(max(near), 4) if near else None)
    mk = [m.name for m in sc.timeline_markers if m.camera is not None and m.name.startswith('▶')]
    check('... one marker for the run (the cuts are keys, not markers)', mk == ['▶ Drum Cam'], mk)
    cam = bpy.data.objects.get(SCM.CAM)
    loc = next(f for f in fcurves(cam) if f.data_path == 'location' and f.array_index == 0)
    mid_cut = next(c for c in clips[2:] if c['kind'] == 'kick')
    Fc = transport.frame_at(sc, mid_cut['start'])
    k_before = [k for k in loc.keyframe_points if abs(k.co[0] - (Fc - 0.5)) < 1e-3]
    check('... a cut is a cut: the key half a frame before it is Constant (no blur across it)',
          bool(k_before) and k_before[0].interpolation == 'CONSTANT', Fc)
    sec_lv = {}
    for c in clips:
        sec_lv.setdefault(c['index'], set()).add(c['tier'])
    log('drum tiers per section', {k: sorted(v) for k, v in sec_lv.items()})
    st.drum_every = '8'
    n8 = len(SCM.drum_clips(sc))
    mid_b = int(round(transport.bar_position(sc, 0.5 * (secs[0]['start'] + secs[-1]['end']))))
    fk = transport.frame_at(sc, transport.time_at_bar(sc, mid_b))
    SCM.key_every(sc, '1', fk)
    clips_k = SCM.drum_clips(sc)
    t_mid = transport.time_at_bar(sc, mid_b)
    before = [c for c in clips_k if c['start'] < t_mid - 1e-3 and c['kind'] != 'section']
    after = [c for c in clips_k if c['start'] >= t_mid - 1e-3 and c['kind'] != 'section']
    kb = SCM.every_keys(sc)
    check('Change Every keyed from bar %d: every 8 bars before, up to every bar after' % (mid_b + 1),
          len(kb) == 2 and len(after) > 2 * len(before) and len(clips_k) > n8, len(before), len(after), kb)
    SCM.unkey_every(sc)
    check('... its keys removed: every 8 bars again', len(SCM.drum_clips(sc)) == n8 and not SCM.every_keys(sc) and
          st.drum_every == '8', len(SCM.drum_clips(sc)), n8)
    # ------------------------------------------------------------------ Light Power follows a stem
    SCM._GUARD['on'] = True
    for x in st.blocks:
        x.lights, x.trigger = 'FLASH', 'BEAT'
    SCM._GUARD['on'] = False
    SCM.apply(sc)
    ring = [o for o in SCM._light_objects() if o.name.startswith('L_Beat_Ring_')]
    st.lights_follow_amount = 1.0
    st.lights_follow = 'drums'
    expr = ring[0].data.animation_data.drivers.find('energy').driver.expression
    ac = bpy.data.objects['AUDIO_CTRL']
    beats, bars = SCM._beat_frames(sc)
    dvals = []
    for f in [int(round(b)) for b in bars][4:40]:
        sc.frame_set(f)
        dvals.append((float(ac['drums']) * float(ac.get('drums_gain', 1.0)), f))
    lo_f = min(dvals)[1]
    hi_f = max(dvals)[1]
    sc.frame_set(hi_f)
    e_hi = ring[0].data.energy
    c_hi = min(1.5, float(ac['drums']) * float(ac.get('drums_gain', 1.0)))
    lev_hi = ring[0]['mx_lev']
    E = ring[0]['mx_E']
    sc.frame_set(lo_f)
    e_lo = ring[0].data.energy
    check('Light Power follows the drums: energy = level x power x the drums (%s)' % expr,
          'c' in expr and abs(e_hi - lev_hi * E * c_hi) < 1e-3 * E + 1e-3 and e_lo <= e_hi + 1e-6,
          round(e_lo, 1), round(e_hi, 1))
    st.lights_follow = 'NONE'
    sc.frame_set(hi_f)
    check('... and back to Light Power alone', ring[0].data.animation_data.drivers.find('energy').driver.expression ==
          'lev*E*g' and abs(ring[0].data.energy - lev_hi * E) < 1e-3 * E + 1e-3)
    # ------------------------------------------------------------------ the Studio's camera previews
    from mixxer import camstrip
    gen0 = camstrip.GEN.get(sc.name, 0)
    lay0 = layers.layer_objects()[0]
    lay0.location.x += 0.01
    bpy.context.view_layer.update()
    check('an edit that changes the picture asks for new previews', camstrip.GEN.get(sc.name, 0) > gen0,
          gen0, camstrip.GEN.get(sc.name, 0))
    lay0.location.x -= 0.01
    fp0, dirty0 = bpy.data.filepath, bpy.data.is_dirty
    try:                                            # a song's output preset is a video (MP4 / ProRes)
        sc.render.image_settings.media_type = 'VIDEO'
        sc.render.image_settings.file_format = 'FFMPEG'
    except Exception as e:
        log('video output', e)
    t0 = time.time()
    started = camstrip.start(sc, wait=True)
    took = time.time() - t0
    d = camstrip.index(sc)
    out_dir = camstrip._dir(sc)
    log('previews', took, d and {k: d[k] for k in ('n', 'done', 'w', 'h', 'secs', 'errors', 'finished')})
    nb = (d or {}).get('map', {}).get('nbars', 0)
    check('camera previews: every bar and 12 frames a camera, rendered in Solid mode in a background Blender '
          '(%d frames, %.1f s)' % ((d or {}).get('n', 0), took),
          started and d is not None and d['finished'] and d['done'] == d['n'] == nb + 12 * len(st.blocks) and
          not d['errors'] and os.path.exists(os.path.join(out_dir, d['atlas'])), d and d.get('errors'))
    check('... from a copy of the scene, which is gone again; your file untouched',
          not [f for f in os.listdir(out_dir) if f.endswith('.blend')] and bpy.data.filepath == fp0,
          os.listdir(out_dir))
    img = bpy.data.images.get(camstrip.IMG)
    px = np.empty(img.size[0] * img.size[1] * 4, np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(img.size[1], img.size[0], 4)
    means, lit = [], []
    for i in range(min(d['n'], 64)):
        r, c = divmod(i, d['cols'])
        tile = px[r * d['h']:(r + 1) * d['h'], c * d['w']:(c + 1) * d['w'], :3]
        means.append(float(tile.mean()))
        lit.append(float(np.mean(tile.max(axis=2) > 0.32)))
    check('... the frames show the scene (something lit on a dark grey ground, not all the same)',
          max(lit) > 0.01 and 0.1 < float(np.median(means)) < 0.6 and float(np.std(means)) > 0.001,
          round(max(lit), 3), round(float(np.median(means)), 3), round(float(np.std(means)), 4))
    import shutil as _sh
    _sh.copy(os.path.join(out_dir, d['atlas']), os.path.join(OUT, 'camera_previews.jpg'))
    SCM.clear(sc)
except Exception:
    tb = traceback.format_exc()
    log('ERROR', tb)
    res['errors'].append(tb)
json.dump(res, open(os.path.join(OUT, 'result.json'), 'w'), indent=1)
ok = sum(res['checks'].values())
log('RESULT %d/%d checks, %d errors' % (ok, len(res['checks']), len(res['errors'])))
