"""Background test of Auto Shots with your favourites (v17) on a real song (Wraith, 174 BPM): a camera on every stretch
(the sections, a new one every 8 bars from bar 1), each stretch's pace (its intensity, else its label) picking from
your favourites (calm the 60 BPM shots, medium the 120, fast the 240), taking turns so neighbours differ, music shots
on the song's beats (Bars per Lap Auto, beat_lock) with every cut on a beat (the 240 shots on the half bars at 174),
the Halo / Tubes shots bringing their own beat lights on their own beats (trigger 'The Shot's Beats', Light Power
still the master), your own camera staying on all through (none of the Auto Shots starts inside it) when Auto Shots
runs again, Only Use Favourites, New Camera Every, the star (mixxer.shot_fav) and the Favourites tab. The
favourites file is a test one (MX_FAV_FILE), never yours.

Blender -b --factory-startup --python bl_favshots.py -- <src> <analysis_dir> <out_dir> [shot cache to copy]
"""
import json
import os
import shutil
import sys
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
CACHE0 = argv[3] if len(argv) > 3 else ''
os.makedirs(OUT, exist_ok=True)
FAV = os.path.join(OUT, 'favourite_shots.json')
if os.path.exists(FAV):
    os.remove(FAV)
os.environ['MX_FAV_FILE'] = FAV                 # (never the user's own favourites)
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', '_camstrip'))
SHOTCACHE = os.path.join(OUT, 'shotcache')
if CACHE0 and os.path.isdir(CACHE0) and not os.path.exists(SHOTCACHE):
    shutil.copytree(CACHE0, SHOTCACHE, ignore=shutil.ignore_patterns('_jobs'))
res = {'errors': [], 'checks': {}}


def log(*a):
    print('MXFAV', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, sectioncams as SCM, shots as SH, transport
    from mixxer.viz import groups, layers, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    sc.mixxer.cache_dir = SHOTCACHE
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    layers.apply_look('RIBBONS')
    st = sc.mixxer_shots
    SCM.sync(sc)
    SCM.fit_subject(sc)
    G = SCM.grid(sc)
    secs = SCM.song_sections(sc)
    log('song', info['beats'].get('bpm'), [(s['label'], round(float(G.bars(s['start'])), 2)) for s in secs])
    favs = SH.favourites()
    check('a new Mac: the seven favourites to start with (Auto Shots\' default: Prefer My Favourites, a new camera '
          'every 8 bars)', favs == list(SH.FAV_DEFAULT) and st.auto_prefer_favs and not st.auto_only_favs and
          st.auto_every == '8', favs)

    def runs():
        return [tuple(r) for r in json.loads(sc.get('mx_shot_runs', '[]') or '[]')]

    def auto_blocks():
        gids = {g.uid for g in st.groups if g.kind == 'AUTO'}
        lines = {ln.uid for ln in st.lines if ln.group in gids}
        return sorted((it for it in st.blocks if it.line in lines), key=lambda it: it.b0)

    def cut_frames(F0, F1):
        cam = bpy.data.objects.get(SCM.CAM)
        ad = cam.animation_data if cam is not None else None
        fc = next((f for f in bake._fcurves(cam) if f.data_path == 'location' and f.array_index == 0),
                  None) if ad is not None and ad.action is not None else None
        if fc is None:
            return []
        n = len(fc.keyframe_points)
        co = np.empty(2 * n, np.float32)
        fc.keyframe_points.foreach_get('co', co)
        ip = np.empty(n, np.int32)
        fc.keyframe_points.foreach_get('interpolation', ip)
        t = co[0::2]
        return [int(round(float(t[i]) + 0.5)) for i in range(n - 1) if ip[i] == 0 and F0 <= t[i] < F1 - 0.6 and
                abs(float(t[i + 1]) - float(t[i]) - 0.25) < 1e-3]

    # ------------------------------------------------------------------ Auto Shots with your favourites
    uidU = SCM.add_block(sc, 41.0, 46.0, dict(shot='T1', lap_auto=False, lap=1.0))      # your own camera
    n = SCM.auto_fill(sc, overwrite=True, wait=True)
    au = auto_blocks()
    ag = [g for g in st.groups if g.kind == 'AUTO']
    log('auto', [(round(it.b0, 2), round(it.b1, 2), it.shot, it.lights, it.trigger) for it in au])
    check('Auto Shots: a closed group under your lines, a camera on every stretch (%d)' % len(au),
          len(ag) == 1 and not ag[0].open and len(au) >= len(secs) and n > 0 and
          [ln.uid for ln in st.lines][-1] in {it.line for it in au}, len(au), len(secs))
    exp = SH.split_parts([(float(G.bars(s['start'])), float(G.bars(s['end'])), i) for i, s in enumerate(secs)],
                         every=8.0)
    exp = SH.around_yours(exp, [(41.0, 46.0)])
    got = [(round(it.b0, 3), round(it.b1, 3)) for it in au]
    check('...a new camera at every section and every 8 bars from bar 1 (none starting inside your camera)',
          got == [(round(a, 3), round(e, 3)) for a, e, _ in exp], got[:8], [(round(a, 2), round(e, 2))
                                                                           for a, e, _ in exp][:8])
    check('...your camera is on all through its bars (41-46)', all(SCM.block_at(sc, b)[1] is not None and
                                                                  SCM.block_at(sc, b)[1].uid == uidU
                                                                  for b in (41.01, 43.0, 44.5, 45.99)))
    paces = [SCM.pace_at(sc, it.b0 + 1e-3, it.b1) for it in au]
    bad = [(it.shot, SH.shot_class(it.shot), p) for it, p in zip(au, paces) if SH.shot_class(it.shot) != p or
           it.shot not in favs]
    check('...every camera one of your favourites of the stretch\'s pace (calm 60, medium 120, fast 240 BPM)',
          not bad, bad[:5], paces[:10])
    check('...neighbours never the same shot, each pace\'s favourites taking turns',
          all(a.shot != b.shot for a, b in zip(au[:-1], au[1:])) and
          len({it.shot for it, p in zip(au, paces) if p == 2}) == min(3, sum(1 for p in paces if p == 2)),
          [it.shot for it in au])
    check('...the music shots on the beat: Bars per Lap Auto, counted in the song\'s beats',
          all(it.lap_auto and it.beat_lock for it in au if SCM.is_music(it.shot)))
    # every cut on a beat; the 240 shots at 174: every half bar (2 beats), the 60 ones every bar
    rr = runs()
    bad, steps = [], {}
    for it in au:
        segs = [r for r in rr if r[3] == it.shot and transport.frame_at(sc, SCM.bar_time(sc, it.b0)) <= r[0] <
                transport.frame_at(sc, SCM.bar_time(sc, it.b1))]
        for r in segs:
            for c in cut_frames(r[0], r[1]):
                # (v21: a cut on the frame nearest its beat: the beat within half a frame of it)
                kb = int(round(float(G.beats(G.time(c)))))
                k0, k1 = float(G.beats(G.time(c - 0.5))), float(G.beats(G.time(c + 0.5)))
                if not (k0 - 1e-6 <= kb <= k1 + 1e-6):
                    bad.append((it.shot, c, round(k0, 3), round(k1, 3)))
                steps.setdefault(it.shot, []).append(kb)
    gaps = {c: sorted(set(np.diff(v).tolist())) for c, v in steps.items() if len(v) > 2}
    check('...every cut of every Auto Shot lands on a beat of the song (%d cuts)' % sum(len(v) for v in
                                                                                       steps.values()),
          not bad and steps, bad[:4])
    ok240 = all(min(v) == 2 for c, v in gaps.items() if c in ('M240-3', 'M240-37'))
    ok60 = all(min(v) >= 4 for c, v in gaps.items() if c in ('M60-3', 'M60-2'))
    check('...at 174 the 240 BPM shots cut every half bar (2 beats), the 60 ones every bar or two', ok240 and ok60 and
          any(c in gaps for c in ('M240-3', 'M240-37')), gaps)
    # the hidden-light shots bring their lights, on their own beats
    lit = [(it.shot, it.lights, it.trigger) for it in au if it.shot in SH.SHOT_LIGHTS]
    check('...a Halo / Tubes shot brings its own beat lights on its own beats (The Shot\'s Beats)', lit and
          all(lg == SH.SHOT_LIGHTS[c] and tr == 'SHOT' for c, lg, tr in lit), lit)
    rings = [o for o in SCM._light_objects() if o.name.startswith(('L_Beat_Ring_', 'L_Beat_Tube_'))]
    hb = next((it for it in au if it.lights in ('HALO', 'TUBES') and it.trigger == 'SHOT'), None)
    ev = SCM.shot_beat_events(sc, hb) if hb is not None else []
    fb = [f for f, w in ev]
    onb = all(abs(float(G.beats(G.time(f))) - round(float(G.beats(G.time(f))))) < 1e-3 for f in fb)
    check('...its lights flash where the shot\'s own beats fall in the song (%d, on the song\'s beats)' % len(fb),
          rings and fb and onb, len(rings), fb[:4])
    o = rings[0] if rings else None
    drv = o.data.animation_data.drivers.find('energy') if o is not None and o.data.animation_data else None
    e0 = e1 = None
    if drv is not None and fb:
        for f in range(int(fb[0]) - 1, int(fb[-1]) + 2):        # a frame where that light is lit
            sc.frame_set(f)
            if max(x.data.energy for x in rings) > 1e-6:
                o = max(rings, key=lambda x: x.data.energy)
                drv = o.data.animation_data.drivers.find('energy')
                break
        e0 = o.data.energy
        st.lights_power = 2.0
        sc.frame_set(sc.frame_current)
        e1 = o.data.energy
        st.lights_power = 1.0
        sc.frame_set(sc.frame_current)
    check('...Light Power is still the master of those lights (a plain driver, no Python)', drv is not None and
          e0 is not None and e0 > 1e-6 and abs(e1 - 2.0 * e0) < 1e-3 * max(1.0, abs(e1)) and
          'mx_beat_lights_power' in drv.driver.expression + ''.join(v.targets[0].data_path for v in drv.driver.variables),
          e0, drv and drv.driver.expression)
    # ------------------------------------------------------------------ again: your camera stays
    shots0 = [it.shot for it in auto_blocks()]
    SCM.auto_fill(sc, overwrite=True, wait=True)
    check('Auto Shots again: it replaces its own group, your camera stays and is still on all through',
          len([g for g in st.groups if g.kind == 'AUTO']) == 1 and SCM.by_uid(sc, uidU)[1] is not None and
          all(SCM.block_at(sc, b)[1].uid == uidU for b in (41.01, 43.0, 45.99)) and
          [it.shot for it in auto_blocks()] == shots0)
    # ------------------------------------------------------------------ the star, Only Use Favourites, Every
    bpy.ops.mixxer.shot_fav(code='M60-2', on='TOGGLE')
    bpy.ops.mixxer.shot_fav(code='M120-19', on='OFF')
    bpy.ops.mixxer.shot_fav(code='M120-18', on='OFF')
    now = SH.favourites()
    check('the star: unstarring writes your favourites (here the test file)', 'M60-2' not in now and
          'M120-19' not in now and json.load(open(FAV)).get('codes') == now, now)
    from mixxer import shots_ui
    ui = bpy.context.window_manager.mixxer_shot_ui
    ui.search, ui.category = '', 'FAV'
    tab = [s['code'] for s in shots_ui.visible_shots(ui)]
    check('the Favourites tab shows them (and only them)', tab == now, tab)
    st.auto_only_favs = True
    SCM.auto_fill(sc, overwrite=True, wait=True)
    au = auto_blocks()
    check('Only Use Favourites: nothing but yours, the nearest pace where none fits (no 120 ones left: the 60 or '
          '240 ones there), never the same twice in a row (one calm favourite left: the nearest pace\'s in between)',
          au and all(it.shot in now for it in au) and all(a.shot != b_.shot for a, b_ in zip(au[:-1], au[1:])),
          [it.shot for it in au])
    st.auto_only_favs = False
    SCM.auto_fill(sc, overwrite=True, wait=True)
    au = auto_blocks()
    med = [it for it in au if SCM.pace_at(sc, it.b0 + 1e-3, it.b1) == 1]
    calm1 = [it for it in au if SCM.pace_at(sc, it.b0 + 1e-3, it.b1) == 0]
    def lab_of(it):
        return (SCM.section_at(sc, it.b0 + 1e-3).get('label') or 'Main').title()
    check('Prefer My Favourites without a medium favourite: the music shots of that pace there (on the beat, v21: '
          'no free moves); one calm favourite left: it, and a calm music shot next to it (never the same twice in a '
          'row)', all(it.shot not in now and it.shot in SH.sync_pool(lab_of(it), 1) for it in med) and
          any(it.shot == 'M60-3' for it in calm1) and all(a.shot != b_.shot for a, b_ in zip(au[:-1], au[1:])) and
          all(it.beat_lock and SCM.is_music(it.shot) for it in au),
          [(it.shot, SCM.pace_at(sc, it.b0 + 1e-3, it.b1)) for it in au][:10])
    st.auto_every = '0'
    SCM.auto_fill(sc, overwrite=True, wait=True)
    au = auto_blocks()
    check('New Camera Every: Section, one camera a section (a section that holds your camera: around it)',
          len(au) in (len(secs), len(secs) + 1), len(au), len(secs))
    st.auto_every = '8'
    st.auto_prefer_favs = False
    SCM.auto_fill(sc, overwrite=True, wait=True)
    au = auto_blocks()
    check('Prefer My Favourites off: the music shots of each stretch\'s pace and label, every one on the beat '
          '(v21: they were the label\'s free moves, which only started on a bar line)',
          all(it.shot in SH.sync_pool(lab_of(it), SCM.pace_at(sc, it.b0 + 1e-3, it.b1)) and it.beat_lock and
              it.lap_auto for it in au), [it.shot for it in au][:8])
    rr = runs()
    bad, n_c = [], 0
    for it in au:
        for r in [r for r in rr if r[3] == it.shot and transport.frame_at(sc, SCM.bar_time(sc, it.b0)) <= r[0] <
                  transport.frame_at(sc, SCM.bar_time(sc, it.b1))]:
            for c in cut_frames(r[0], r[1]):
                n_c += 1
                kb = int(round(float(G.beats(G.time(c)))))
                if not (float(G.beats(G.time(c - 0.5))) - 1e-6 <= kb <= float(G.beats(G.time(c + 0.5))) + 1e-6):
                    bad.append((it.shot, c))
    check('...and every cut of theirs (%d) on the frame nearest a beat' % n_c, n_c > 20 and not bad, bad[:5])
    st.auto_prefer_favs = True
    SH.set_favourite('O1', True)                        # a starred free move: yours to put in by hand
    SCM.auto_fill(sc, overwrite=True, wait=True)
    au = auto_blocks()
    check('a starred free move (O1, Turntable): Auto Shots leaves it to you, every camera it places is on the beat',
          au and all(it.shot != 'O1' and it.beat_lock for it in au), [it.shot for it in au][:8])
    SH.set_favourite('O1', False)
    for c in SH.FAV_DEFAULT:
        SH.set_favourite(c, True)
    # ------------------------------------------------------------------ a dropped camera: one bar on a line of its own
    n_lines = len(st.lines)
    u = SCM.add_here(sc, 20.3, code='M240-37')
    it = SCM.by_uid(sc, u)[1]
    check('a shot dropped in (or +): one bar from the bar line, a line of its own, a music shot on the beat',
          it is not None and (it.b0, it.b1) == (20.0, 21.0) and len(st.lines) == n_lines + 1 and it.lap_auto and
          it.beat_lock, it and (it.b0, it.b1))
    SCM.apply(sc, wait=True)
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())

n_ok = sum(1 for v in res['checks'].values() if v)
log('RESULT pass %d fail %d errors %d' % (n_ok, len(res['checks']) - n_ok, len(res['errors'])))
with open(os.path.join(OUT, 'results.json'), 'w') as f:
    json.dump(res, f, indent=1)
