"""Background test of live mode (live.py): the helper streams a file in real time (--file: no permission prompt,
no sound) and the scene plays in real time like Blender's frame-dropping playback.

Blender -b --factory-startup --python bl_live.py -- <src> <analysis_dir> <out_dir> <helper> <excerpt.wav> [mode]
  mode  song   (default) a song loaded with a Look, Song Scenes cameras and the auto orbit; live mode sets it
               aside and Stop must put every bit of it back
        empty  a file with nothing in it: live mode builds the stage, a Look and its data; Stop leaves the stage
"""
import json
import math
import os
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT, HELPER, WAV = argv[:5]
MODE = argv[5] if len(argv) > 5 else 'song'
sys.path.insert(0, SRC)
os.environ['MX_AUDIOTAP'] = HELPER
WAV2 = argv[6] if len(argv) > 6 else ''
os.environ['MX_LIVE_TEST_FILE'] = WAV + ('|' + WAV2 if WAV2 else '')
import bpy  # noqa: E402
import numpy as np  # noqa: E402

os.makedirs(OUT, exist_ok=True)
res = {'errors': [], 'checks': {}, 'info': {}}


def log(*a):
    print('MXLIVE', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def ev_co(o):
    dg = bpy.context.evaluated_depsgraph_get()
    me = o.evaluated_get(dg).data
    n = len(me.vertices)
    co = np.empty(3 * n, np.float32)
    me.vertices.foreach_get('co', co)
    return co


def driver_values():
    """Every driver using the frame (or the live clock): {(id, path, index): (expression, value)}."""
    out = {}
    for idb in list(bpy.data.materials) + list(bpy.data.worlds) + list(bpy.data.node_groups) + \
            list(bpy.data.objects):
        for x in (idb, getattr(idb, 'node_tree', None)):
            ad = getattr(x, 'animation_data', None) if x is not None else None
            if ad is None:
                continue
            for fc in ad.drivers:
                e = fc.driver.expression
                if 'frame' in e or 'mx_clk' in e:
                    try:
                        v = x.path_resolve(fc.data_path)
                        v = float(v[fc.array_index]) if hasattr(v, '__len__') else float(v)
                    except Exception:
                        v = None
                    out[(x.name, fc.data_path, fc.array_index)] = (e, v)
    return out


def play(sc, seconds, fps=24.0, every=None):
    """Real-time playback with dropped frames (Blender's 'Frame Dropping' sync), looping the frame range."""
    from mixxer import live, orbits
    f0 = sc.frame_current
    loop = sc.frame_end - sc.frame_start + 1
    t0 = time.perf_counter()
    rec = []
    last_abs = 0
    while True:
        el = time.perf_counter() - t0
        if el >= seconds:
            break
        n_abs = max(last_abs + 1, int(el * fps))
        f = sc.frame_start + (f0 - sc.frame_start + n_abs) % loop
        c0 = time.perf_counter()
        sc.frame_set(f)
        dt = time.perf_counter() - c0
        last_abs = n_abs
        if n_abs % 5 == 0:
            live._watch()
        ctrl = bpy.data.objects.get('AUDIO_CTRL')
        c = orbits.ctrl()
        r = {'abs': n_abs, 'f': f, 't': el, 'ms': dt * 1000.0, 'kick': float(ctrl.get('kick', 0.0)),
             'beat': float(ctrl.get('beat', 0.0)), 'clock': float(ctrl.get('mx_clock', 0.0)),
             'phase': float(c.get('orbit_phase', 0.0)) if c else 0.0, 'bpm': live.L.bpm, 'level': live.L.level}
        if every:
            r.update(every(sc))
        rec.append(r)
        nxt = t0 + (n_abs + 1) / fps
        w = nxt - time.perf_counter()
        if w > 0:
            time.sleep(w)
    return rec


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, live, orbits, scenes, transport
    from mixxer.viz import envs, groups, layers, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    sc.render.fps = 24
    ctx = bpy.context
    song_bpm = 0.0
    if MODE == 'song':
        AD = os.path.join(OUT, 'cache')
        if os.path.exists(AD):
            shutil.rmtree(AD)
        shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files'))
        info, ctrl, data = bake.bake(sc, AD)
        song_bpm = float(info['beats']['bpm'])
        groups.ensure_all(force=True)
        stage.build_stage('BLOOD', info['fps'])
        layers.apply_look('STEMS')
        envs.apply_env('FRACTAL')
        sc.mixxer_orbit.preset = 'AUTO'
        n_sc = scenes.section_cameras(sc, True)
        sc.frame_set(500)
        before = {
            'meshes': {n: (bpy.data.objects[n].data.name, len(bpy.data.objects[n].data.vertices))
                       for n in live.DATA_OBJS},
            'objprops': {n: {k: (bpy.data.objects[n][k] if not hasattr(bpy.data.objects[n][k], 'to_list')
                                 else bpy.data.objects[n][k].to_list())
                             for k in bpy.data.objects[n].keys() if k.startswith('mx_')} for n in live.DATA_OBJS},
            'action': ctrl.animation_data.action.name, 'range': (sc.frame_start, sc.frame_end),
            'markers': sorted((m.name, m.frame) for m in sc.timeline_markers), 'song': sc['mixxer_song'],
            'dir': sc['mixxer_dir'], 'sync': sc.sync_mode, 'volume': sc.audio_volume,
            'starts': {o.name: layers.get_input(layers.viz_mod(o), 'Start Frame') for o in layers.layer_objects()},
            'drivers': {k: v[0] for k, v in driver_values().items()}, 'camera': sc.camera.name,
            'n_meshes': len(bpy.data.meshes), 'n_objects': len(bpy.data.objects)}
        fc_ph = bake._fcurves(orbits.ctrl()).find('["orbit_phase"]')
        before['phase_fc'] = fc_ph is not None
        log('before', json.dumps({k: v for k, v in before.items() if k not in ('song', 'objprops', 'drivers')},
                                 default=str)[:900], len(before['drivers']), 'frame drivers')
        check('the song scene: a Look of stems, Fractal Cathedral (a frame driver), Song Scenes cameras '
              '(%d sections), the auto orbit baked' % n_sc,
              sc.camera is not None and n_sc > 0 and before['phase_fc'] and
              any('frame' in e for e in before['drivers'].values()), sc.camera.name, len(before['drivers']))
    else:
        sc.frame_set(1)
        before = {'n_meshes': len(bpy.data.meshes), 'n_objects': len(bpy.data.objects)}

    # ------------------------------------------------------------------ start
    sc.mixxer_live.loop_frames = 240                  # a short loop: it wraps every 10 s
    ok, msg = live.start(ctx, 'FILE:' + WAV)
    log('start', ok, msg)
    o_ch = bpy.data.objects.get('MX_DATA_Chan')
    B = live.L.B
    check('Stream starts: the helper runs, the scene loops frames 1-240 with frame dropping, Blender\'s own audio '
          'muted', ok and live.L.proc is not None and live.L.proc.poll() is None and (sc.frame_start, sc.frame_end) ==
          (1, 240) and sc.sync_mode == 'FRAME_DROP' and sc.audio_volume == 0.0, msg)
    check('... live data meshes: %d frames (16 s of history + now + 6) and %d waveform samples' % (B.nF, B.nW),
          o_ch is not None and o_ch.data.get('mx_live') and len(o_ch.data.vertices) == B.nF and
          len(bpy.data.objects['MX_DATA_Wave'].data.vertices) == B.nW)
    if MODE == 'song':
        ctrl = bpy.data.objects['AUDIO_CTRL']
        check('... the song set aside: its meshes kept (fake user), AUDIO_CTRL\'s keys off, markers off, '
              'Song Scenes cameras off, the orbit\'s baked turn off',
              all(bpy.data.meshes.get(n + '.song') is not None and bpy.data.meshes[n + '.song'].use_fake_user
                  for n in live.DATA_OBJS) and ctrl.animation_data.action is None and
              not [m for m in sc.timeline_markers if m.name.startswith('▸')]
              and not scenes.cams_on(sc) and bake._fcurves(orbits.ctrl()).find('["orbit_phase"]') is None,
              sc.camera.name, [m.name for m in sc.timeline_markers][:4])
        dv = driver_values()
        check('... drivers that used the frame now read the live clock (it runs on across the loop)',
              dv and all('mx_clk' in e and 'frame' not in e for e, _ in dv.values()), list(dv.values())[:2])
    else:
        check('... an empty file gets the stage, a Look, AUDIO_CTRL and the camera following its beat',
              bpy.data.objects.get('CAM_Mixxer') is not None and layers.layer_objects() and
              bpy.data.objects.get('AUDIO_CTRL') is not None and
              bpy.data.objects['MX_CamPivot'].animation_data is not None,
              [o.name for o in layers.layer_objects()])
    # wait for the stream's format line
    t = time.time()
    while live.L.an is None and time.time() - t < 5:
        live._events()
        time.sleep(0.05)
    check('... the helper reports the format: %.0f Hz' % live.L.rate, live.L.an is not None and live.L.rate > 8000)

    # ------------------------------------------------------------------ play 34 s in real time
    lays = layers.layer_objects()
    probe = lays[0]
    stem_keys = set()

    def every(sc_):
        m = layers.viz_mod(probe)
        return {'start': layers.get_input(m, 'Start Frame'),
                'drv': [v for _k, (e, v) in sorted(driver_values().items(), key=lambda kv: str(kv[0]))
                        if 'floor' not in e and 'fmod' not in e][:1]}       # a drift (no steps)
    rec = play(sc, 34.0, every=every)
    L = live.L
    res['info']['frames'] = len(rec)
    ms = np.array([r['ms'] for r in rec])
    cpu = np.array(L.cpu[-200:]) if L.cpu else np.zeros(1)
    late = [r for r in rec if r['t'] > 22.0]
    bpm = float(np.median([r['bpm'] for r in late]))
    res['info'].update(bpm=bpm, song_bpm=song_bpm, frame_ms=float(ms.mean()), live_ms=float(cpu.mean()),
                       dropped=int(sum(1 for a, b in zip(rec, rec[1:]) if b['abs'] - a['abs'] > 1)))
    log('played', len(rec), 'frames; frame_set %.1f ms mean (max %.0f), live %.2f ms mean; bpm %.2f (song %.2f)' %
        (ms.mean(), ms.max(), cpu.mean(), bpm, song_bpm))
    exp = song_bpm or 0.0
    if exp:
        ok_bpm = min(abs(bpm - exp), abs(bpm * 2 - exp), abs(bpm / 2 - exp)) / exp < 0.02
    else:
        ok_bpm = 60.0 < bpm < 200.0
    check('Live tempo %.2f BPM (the song\'s analysis: %.2f)' % (bpm, exp), ok_bpm,
          [round(r['bpm'], 1) for r in rec[::96]])
    kicks = [r for a, r in zip(rec, rec[1:]) if r['kick'] > 0.5 and r['kick'] > a['kick'] + 0.2]
    kps = len(kicks) / max(rec[-1]['t'] - rec[0]['t'], 1.0)
    check('... kick hits: %.2f a second' % kps, 0.8 < kps < 4.5)
    beats = np.array([r['beat'] for r in rec])
    wraps = sum(1 for a, b in zip(rec, rec[1:]) if b['f'] < a['f'])
    dc = np.diff([r['clock'] for r in rec])
    dab = np.diff([r['abs'] for r in rec])
    check('... the loop wrapped %d times, and the beat count and the clock ran on through it (never back, the '
          'clock +1 a frame, +2 on a dropped one)' % wraps,
          wraps >= 2 and float(np.diff(beats).min()) >= 0.0 and np.array_equal(dc, dab),
          round(float(beats[-1]), 1), sorted(set(dc.tolist()))[:4])
    gaps = [b['beat'] - a['beat'] for a, b in zip(rec, rec[1:]) if b['f'] < a['f']]
    check('... no jump at the loop point (beats advanced %s)' % [round(g, 3) for g in gaps],
          all(0.0 <= g < 0.4 for g in gaps))
    starts_ok = all(r['start'] == r['f'] - B.M for r in rec[-50:])
    check('... every layer reads "now" at the playhead: Start Frame = frame - %d' % B.M, starts_ok,
          [(r['f'], r['start']) for r in rec[-3:]])
    # the depsgraph sees the new data: the layer's geometry moves frame to frame
    co1 = ev_co(probe)
    f = sc.frame_current
    sc.frame_set(sc.frame_start + (f - sc.frame_start + 1) % (sc.frame_end - sc.frame_start + 1))
    co2 = ev_co(probe)
    check('... the visualizer moves with the stream (evaluated geometry changes frame to frame)',
          len(co1) == len(co2) and len(co1) > 0 and float(np.abs(co1 - co2).max()) > 1e-3,
          len(co1), round(float(np.abs(co1 - co2).max()) if len(co1) == len(co2) and len(co1) else -1, 3))
    wme = bpy.data.objects['MX_DATA_Wave'].data

    def attr(me, n):
        a = me.attributes.get(n)
        if a is None:
            return None
        v = np.empty(len(me.vertices), np.float32)
        a.data.foreach_get('value', v)
        return v
    wm = attr(wme, 'wave_mix')
    now_seg = wm[B.ns - 8000:B.ns + 1]
    check('... the waveform up to now is the stream, normalized (peak %.2f)' % float(np.abs(now_seg).max()),
          0.3 < float(np.abs(now_seg).max()) <= 1.5)
    if MODE == 'song':
        used = sorted({'wave_' + str(layers.get_input(layers.viz_mod(o), 'Source')).lower() for o in lays} -
                      {'wave_mix'})
        stems = {k: attr(wme, k) for k in used}
        res['info']['stems'] = used
        have = {k: v is not None and float(np.abs(v[B.ns - 8000:B.ns]).max()) > 0.05 for k, v in stems.items()}
        cb = float(np.corrcoef(stems['wave_bass'][B.ns - 8000:B.ns], now_seg[:-1])[0, 1]) \
            if stems.get('wave_bass') is not None else 1.0
        check('... the Stem Stack\'s stems (%s) each get a band of the mix (bass vs mix correlation %.2f)' %
              (', '.join(k[5:] for k in used), cb), len(used) >= 2 and all(have.values()) and cb < 0.97, have)
    ph = np.array([r['phase'] for r in rec])
    if MODE == 'song':
        dph = np.diff(ph) / np.maximum(np.diff([r['abs'] for r in rec]), 1)     # turn per frame (dropped ones too)
        med = float(np.median(dph[dph > 0])) if np.any(dph > 0) else 0.0
        check('360° following the song, live: the orbit turns on, smoothly (%.3f turns; per frame %.4f typical, '
              '%.4f at most)' % (ph[-1] - ph[0], med, dph.max()),
              dph.min() >= 0.0 and dph.max() < 2.5 * med and ph[-1] > ph[0])
        dvv = [r['drv'][0] for r in rec if r['drv'] and r['drv'][0] is not None]
        jumps = np.abs(np.diff(dvv)) if len(dvv) > 2 else np.array([0.0])
        check('... the set\'s frame driver runs on across the loop point (largest step %.4f)' %
              float(jumps.max()), len(dvv) > 100 and float(jumps.max()) < 10 * float(np.median(jumps) + 1e-6),
              dvv[:3])
    bar, beat_, _, _ = transport.position(sc)
    check('LCD: bar %d beat %d from the live beat count %.2f' % (bar, beat_, L.beat),
          bar == int(math.floor(L.beat / 4)) + 1 and beat_ == int(math.floor(L.beat)) % 4 + 1)
    check('Speed: %.2f ms a frame for the live part (analysis + data), %.1f ms per frame in all' %
          (cpu.mean(), ms.mean()), cpu.mean() < 12.0)
    sj = json.loads(sc['mixxer_song'])
    check('The song summary follows the live tempo (%.2f BPM, "%s")' % (sj['beats']['bpm'], sj['name']),
          sj.get('live') and abs(sj['beats']['bpm'] - L.bpm) < 3.0)
    # x2 / /2
    b0 = L.an.tempo()
    act, fac = ('HALF', 0.5) if b0 > 150 else ('DOUBLE', 2.0)
    bpy.ops.mixxer.live_tempo(action=act)
    b1 = L.an.tempo()
    bpy.ops.mixxer.live_tempo(action='RESET')
    check('%s counts the live tempo %s, Reset takes it back (%.1f -> %.1f -> %.1f)' %
          ('/2' if fac < 1 else 'x2', 'half as fast' if fac < 1 else 'twice as fast', b0, b1, L.an.tempo()),
          abs(b1 - fac * b0) < 1e-6 and abs(L.an.tempo() - b0) < 1e-6)
    pid = L.proc.pid
    if WAV2:                                   # another source picked in the menu while streaming
        sc.mixxer_live.source_menu = 'FILE:' + WAV2
        live.switch_source()
        t = time.time()
        while live.L.an is None and time.time() - t < 5:
            live._events()
            time.sleep(0.05)
        rec2 = play(sc, 3.0)
        check('Picking another source while live switches the stream at once (the scene stays live: %s)' %
              live.L.label, live.L.source == 'FILE:' + WAV2 and live.L.proc is not None and live.L.proc.pid != pid and
              live.active(sc) and live.L.frames > 20 and bpy.data.objects['MX_DATA_Chan'].data.get('mx_live'),
              live.L.frames)
        pid = L.proc.pid

    # ------------------------------------------------------------------ stop: everything back
    live.stop(sc, restore=True)
    time.sleep(0.3)
    alive = True
    try:
        os.kill(pid, 0)
    except OSError:
        alive = False
    check('Stop: the helper has quit', L.proc is None and not alive, pid)
    if MODE == 'song':
        after_meshes = {n: (bpy.data.objects[n].data.name, len(bpy.data.objects[n].data.vertices))
                        for n in live.DATA_OBJS}
        check('... the song\'s data meshes are back (names and sizes), no live meshes left over',
              after_meshes == before['meshes'] and not [m for m in bpy.data.meshes if m.name.endswith('.song')] and
              len(bpy.data.meshes) == before['n_meshes'], after_meshes, before['meshes'])
        op = {n: {k: (bpy.data.objects[n][k] if not hasattr(bpy.data.objects[n][k], 'to_list')
                      else bpy.data.objects[n][k].to_list())
                  for k in bpy.data.objects[n].keys() if k.startswith('mx_')} for n in live.DATA_OBJS}
        check('... and their settings (start frame, frames, rates)', op == before['objprops'],
              {n: op[n].get('mx_start') for n in op})
        ctrl = bpy.data.objects['AUDIO_CTRL']
        z = np.load(os.path.join(AD, 'arrays.npz'))
        kick = z['ch_kick']
        fk = int(np.argmax(kick[600:1600])) + 600 + 1
        sc.frame_set(fk)
        check('... AUDIO_CTRL plays the song\'s keys again (kick at frame %d: %.3f, baked %.3f)' %
              (fk, ctrl['kick'], kick[fk - 1]), ctrl.animation_data.action is not None and
              ctrl.animation_data.action.name == before['action'] and abs(ctrl['kick'] - kick[fk - 1]) < 1e-3)
        check('... frame range, sync, audio volume, the song summary and folder back',
              (sc.frame_start, sc.frame_end) == before['range'] and sc.sync_mode == before['sync'] and
              sc.audio_volume == before['volume'] and sc['mixxer_song'] == before['song'] and
              sc['mixxer_dir'] == before['dir'], (sc.frame_start, sc.frame_end), sc.sync_mode)
        check('... the section markers back', sorted((m.name, m.frame) for m in sc.timeline_markers) ==
              before['markers'], len(sc.timeline_markers))
        starts = {o.name: layers.get_input(layers.viz_mod(o), 'Start Frame') for o in layers.layer_objects()}
        check('... every layer reads the song again (Start Frame %s)' % sorted(set(starts.values())),
              starts == before['starts'])
        dv = driver_values()
        check('... the frame drivers use the frame again', {k: v[0] for k, v in dv.items()} == before['drivers'])
        check('... Song Scenes cameras and the auto orbit\'s baked turn back',
              sc.camera.name == before['camera'] and scenes.cams_on(sc) and
              bake._fcurves(orbits.ctrl()).find('["orbit_phase"]') is not None, sc.camera.name)
        check('... no object left behind or lost', len(bpy.data.objects) == before['n_objects'],
              len(bpy.data.objects), before['n_objects'])
    else:
        check('... an empty file: the live data gone, no song, the stage and Look stay, AUDIO_CTRL silent',
              all(bpy.data.objects.get(n) is None for n in live.DATA_OBJS) and not sc.get('mixxer_song') and
              bpy.data.objects.get('CAM_Mixxer') is not None and layers.layer_objects() and
              bpy.data.objects['AUDIO_CTRL'].get('kick') == 0.0 and not live.active(sc))
    check('... live mode is off', not live.active(sc) and not live.running())

    # ------------------------------------------------------------------ a source that fails
    ok2, msg2 = live.start(ctx, 'FILE:' + os.path.join(OUT, 'no_such_file.wav'))
    t = time.time()
    while live.L.running and time.time() - t < 6:
        live._watch()
        time.sleep(0.1)
    check('A source that fails: the stream stops with a message ("%s"), the scene stays in live mode' %
          live.L.error, not live.L.running and live.L.error and live.active(sc), ok2, msg2)
    live.stop(sc, restore=True)
    check('... and Stop still puts the scene back', not live.active(sc) and
          (MODE != 'song' or sc['mixxer_song'] == before['song']))
    # ------------------------------------------------------------------ an import ends live mode
    live.start(ctx, 'FILE:' + WAV)
    play(sc, 2.0)
    live.before_import(sc)
    check('Importing a song ends live mode first (the scene back as it was)',
          not live.active(sc) and live.L.proc is None and (MODE != 'song' or sc['mixxer_song'] == before['song']))
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
finally:
    try:
        from mixxer import live as _lv
        _lv._kill()
    except Exception:
        pass

n_ok = sum(1 for v in res['checks'].values() if v)
res['summary'] = '%d/%d checks passed, %d errors' % (n_ok, len(res['checks']), len(res['errors']))
log('RESULT', res['summary'])
json.dump(res, open(os.path.join(OUT, 'bl_live_%s.json' % MODE), 'w'), indent=1, default=str)
