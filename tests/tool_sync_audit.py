"""Sync audit on a real song: what Auto Shots puts on it and where every camera's moves land against the song's
beats, with the grid the analysis found (steady, tempo map, live drift). Nothing is changed: a report.

For each camera Auto Shots places:
  Machine Shot  its stretch's bar lines; Bars per Lap; On the Beat or not; the shot's own designed beats (a music
                shot: every beat it was cut to) and cuts, mapped through the keys' clock (shots/retime.py) to song
                time, each against the nearest beat of the song: on the beat (within half a frame), on an eighth,
                or off; the cut frames the camera's keys really have.
  BPM Camera    its plan's cuts and hits against the beats (they are built from them).
Also: the cameras' own beat lights on the camera's beats (The Shot's Beats), Drum Cam's cuts against the bar lines
and the kicks, and the grid itself (tempo range, how much the beats wander).

Blender -b --factory-startup --python tool_sync_audit.py -- <src> <analysis_dir> <out_dir> [shot caches to copy,
                                                                                            joined by '|']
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
CACHES = [c for c in (argv[3].split('|') if len(argv) > 3 else []) if c]
os.makedirs(OUT, exist_ok=True)
FAV = os.path.join(OUT, 'favourite_shots.json')
if os.path.exists(FAV):
    os.remove(FAV)
os.environ['MX_FAV_FILE'] = FAV                 # (never the user's own favourites: Mixxer's seven to start with)
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', '_camstrip'))
SHOTCACHE = os.path.join(OUT, 'shotcache')
rep = {'errors': [], 'runs': {}}


def log(*a):
    print('MXSYNC', *a, flush=True)


def _js(o):
    return o.item() if hasattr(o, 'item') else str(o)


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, bpmcams as BC, sectioncams as SCM, shots as SH, songfeel, transport
    from mixxer.shots import retime as RT, sampler
    from mixxer.viz import groups, layers, scene as stage
    for c in CACHES:                                # recorded shots from earlier tests: no need to record them again
        if os.path.isdir(c):
            for root, _d, files in os.walk(c):
                for fn in files:
                    if fn.endswith('.json') and '__' in fn:
                        rel = os.path.relpath(os.path.join(root, fn), c)
                        dst = os.path.join(SHOTCACHE, rel)
                        if not os.path.exists(dst):
                            os.makedirs(os.path.dirname(dst), exist_ok=True)
                            shutil.copy2(os.path.join(root, fn), dst)
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    sc.mixxer.cache_dir = SHOTCACHE
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    layers.apply_look('RIBBONS')
    SCM.sync(sc)
    SCM.fit_subject(sc)
    st = sc.mixxer_shots
    sf, fps = transport.start_frame(sc), transport.fps(sc)
    G = SCM.grid(sc)
    bt, b1i = transport.beat_times(sc)
    bt = np.asarray(bt, dtype=np.float64)
    downs = [int(x) for x in transport.downbeats(sc)]
    bF_detected = sf + bt * fps                       # every detected beat's song frame (fractional)
    # the grid the cameras follow: the detected beats, and before and after them the grid carried on at its tempo
    k_lo = -int(np.ceil(max(0.0, float(bt[0]) if len(bt) else 0.0) * 4)) - 64
    k_hi = len(bt) + 256
    bF = np.asarray([sf + float(G.time_at_beat(k - b1i)) * fps for k in range(k_lo, k_hi)])
    bF = np.unique(np.concatenate([bF_detected, bF[(bF < bF_detected[0] - 0.5) | (bF > bF_detected[-1] + 0.5)]]))
    beats_info = (info.get('beats') or {})

    # ------------------------------------------------------------------ the grid
    ibi = np.diff(bt) if len(bt) > 2 else np.array([60.0 / max(G.bpm, 1.0)])
    loc = 60.0 / ibi
    wobble = np.abs(np.diff(ibi)) / ibi[1:] if len(ibi) > 2 else np.array([0.0])
    secs = SCM.song_sections(sc)
    spans = SCM._section_spans(sc)
    rep['grid'] = dict(song=info.get('name'), mode=beats_info.get('mode'), bpm=round(float(beats_info.get('bpm') or 0), 2),
                       beats=len(bt), bars=len(downs), bpb=transport.bpb(sc),
                       tempo_map=[(e.get('bar'), round(float(e.get('bpm', 0)), 1)) for e in
                                  (beats_info.get('tempo_map') or [])][:40],
                       local_bpm=[round(float(np.percentile(loc, p)), 1) for p in (1, 10, 50, 90, 99)],
                       beat_wobble_pct=[round(100 * float(np.percentile(wobble, p)), 1) for p in (50, 90, 99)],
                       sections=[(s.get('label'), round(float(s['start']), 2), round(b0, 3), round(b1, 3))
                                 for s, b0, b1 in spans],
                       off_bar_sections=sum(1 for _s, b0, _b1 in spans if abs(b0 - round(b0)) > 1e-3),
                       feel_timing=songfeel.timing_on(sc), feel_measured=songfeel.measured(sc),
                       downbeat_source=beats_info.get('downbeat_source'), neural=bool(beats_info.get('neural')))
    # how well the detected beats sit on the drums, section by section (a beat with a kick or snare within 35 ms)
    try:
        drums = sorted(float(t) for nm in ('kick', 'snare') for t, _w in SCM._channel_hits(sc, nm))
        dr = np.asarray(drums)
        al = []
        for s_, b0, b1 in spans:
            t0, t1 = float(s_['start']), float(s_.get('end', s_['start']))
            bb = bt[(bt >= t0) & (bt < t1)]
            if len(bb) < 4 or not len(dr):
                al.append((s_.get('label'), round(t0, 1), len(bb), None))
                continue
            near = np.min(np.abs(bb[:, None] - dr[None, :]), axis=1)
            al.append((s_.get('label'), round(t0, 1), len(bb), round(100.0 * float(np.mean(near <= 0.035)), 1)))
        rep['grid']['beats_on_drums_pct'] = al
    except Exception as e:
        rep['grid']['beats_on_drums_pct'] = str(e)
    log('GRID', json.dumps(rep['grid'], default=lambda o: o.item() if hasattr(o, 'item') else str(o)))

    def near_beat(F):
        """(signed distance in frames to the nearest beat, to the nearest eighth, to the nearest sixteenth)."""
        F = float(F)
        i = int(np.searchsorted(bF, F))
        best = (1e9, 1e9, 1e9)
        for j in (i - 1, i):
            if 0 <= j < len(bF):
                d1 = F - bF[j]
                if abs(d1) < abs(best[0]):
                    best = (d1, best[1], best[2])
            if 0 <= j < len(bF) - 1:
                for frac, slot in ((0.5, 1), (0.25, 2), (0.75, 2), (0.0, 1), (0.0, 2), (0.5, 2)):
                    g = bF[j] + frac * (bF[j + 1] - bF[j])
                    d = F - g
                    b = list(best)
                    if abs(d) < abs(b[slot]):
                        b[slot] = d
                    best = tuple(b)
        return best

    def keyed_cuts():
        """Song frames where CAM_MX_Shot cuts (its Constant keys with the next key a quarter frame later)."""
        out = set()
        for name in (SCM.CAM, SCM.CAM_FISH):
            cam = bpy.data.objects.get(name)
            if cam is None or cam.animation_data is None or cam.animation_data.action is None:
                continue
            fc = next((f for f in bake._fcurves(cam) if f.data_path == 'location' and f.array_index == 0), None)
            if fc is None:
                continue
            n = len(fc.keyframe_points)
            co = np.empty(2 * n, np.float32)
            fc.keyframe_points.foreach_get('co', co)
            ip = np.empty(n, np.int32)
            fc.keyframe_points.foreach_get('interpolation', ip)
            t = co[0::2]
            for i in range(n - 1):
                if ip[i] == 0 and abs(float(t[i + 1]) - float(t[i]) - 0.25) < 1e-3:
                    out.add(int(round(float(t[i]) + 0.5)))
        return out

    def machine_events(it, shot, F0, F1, B0, N):
        """The shot's designed beats and cuts as song frames (through the keys' clock), inside F0..F1+1."""
        n = float(shot.n)
        bpm = (SH.shot(it.shot) or {}).get('bpm')
        ev = []
        if bpm:
            fpb = 24.0 * 60.0 / float(bpm)
            j = 0
            while 1.0 + j * fpb < n + 1.0 - 1e-6:
                ev.append((1.0 + j * fpb, 'beat'))
                j += 1
        ev += [(float(c), 'cut') for c in shot.cuts]
        off = float(it.offset)
        k0 = float(G.beats(G.time_at_bar(B0 + off)))
        sec = RT.Section(shot, F0, F1, B0, N, offset=off, beats=it.beat_lock)
        u0, u1 = float(sec.u(G, F0)), float(sec.u(G, F1 + 1))
        out = []
        for lap in range(int(math.floor(u0)) - 1, int(math.floor(u1)) + 2):
            for s, kind in ev:
                u = lap + (s - 1.0) / n
                if it.beat_lock:
                    t = float(G.time_at_beat(k0 + u * 4.0 * N))
                else:
                    t = float(G.time_at_bar(B0 + off + u * N))
                F = sf + t * fps
                if F0 - 1e-6 <= F < F1 + 1 - 1e-6:
                    out.append((F, kind, lap, s))
        return sorted(out)

    def audit(tag):
        """Every camera Auto Shots placed, against the beats."""
        cut_frames = keyed_cuts()
        rows = []
        for it in sorted(st.blocks, key=lambda x: x.b0):
            r = dict(bars=[round(it.b0, 3), round(it.b1, 3)], on_bar_lines=abs(it.b0 - round(it.b0)) < 1e-3 and
                     abs(it.b1 - round(it.b1)) < 1e-3, lights=it.lights, trigger=it.trigger)
            if SCM.is_bpm(it):
                p, F0, F1 = SCM.bpm_plan(sc, it, G)
                r.update(kind='BPM', code=it.bpmcam, energy=round(it.energy, 2), frames=[F0, F1])
                if p is None:
                    r['error'] = 'no plan'
                    rows.append(r)
                    continue
                cuts = [c + F0 - 1 for c in p.cuts]
                hits = [(h + F0 - 1, k) for h, k in BC.hits(p)]
                r['cuts'] = len(cuts)
                r['hits'] = len(hits)
                r['worst_cut_vs_beat'] = round(max([abs(near_beat(c)[0]) for c in cuts] or [0.0]), 3)
                r['worst_hit_vs_beat'] = round(max([abs(near_beat(h)[0]) for h, _k in hits] or [0.0]), 3)
                kc = sorted(c for c in cut_frames if F0 < c <= F1)
                r['keyed_cuts_match_plan'] = kc == sorted(int(c) for c in cuts if F0 < c <= F1)
                r['synced'] = r['worst_cut_vs_beat'] <= 0.5 + 1e-6 and r['worst_hit_vs_beat'] <= 0.5 + 1e-6
                rows.append(r)
                continue
            if it.drum or it.empty or not it.shot:
                r.update(kind='drum' if it.drum else 'empty' if it.empty else 'lights')
                rows.append(r)
                continue
            data, _back = sampler.recorded(sc, it.shot, SCM.subject(sc)[2])
            s_info = SH.shot(it.shot) or {}
            r.update(kind='MACHINE', code=it.shot, title=s_info.get('title', '')[:40], cat=s_info.get('cat'),
                     tempo=s_info.get('bpm'), beat_lock=bool(it.beat_lock), lap_auto=bool(it.lap_auto))
            if data is None:
                r['error'] = 'not recorded'
                rows.append(r)
                continue
            shot = RT.Shot(data, bpm=s_info.get('bpm'))
            F0, F1, B0, N, bar_s = SCM.plan(sc, it, G, shot)
            r.update(frames=[F0, F1], bars_per_lap=N, speed=round(RT.speed_of(shot, N, bar_s), 2),
                     shot_beats=round(shot.n / 24.0 * float(s_info['bpm']) / 60.0, 2) if s_info.get('bpm') else None,
                     loop=shot.loop, shot_cuts=len(shot.cuts))
            ev = machine_events(it, shot, F0, F1, B0, N)
            dist = [(F, kind, near_beat(F)) for F, kind, _lap, _s in ev]
            bts = [d for d in dist if d[1] == 'beat']
            cts = [d for d in dist if d[1] == 'cut']
            r['designed_beats'] = len(bts)
            r['designed_beats_on_beats'] = sum(1 for d in bts if abs(d[2][0]) <= 0.5 + 1e-6)
            r['designed_beats_on_eighths'] = sum(1 for d in bts if abs(d[2][1]) <= 0.5 + 1e-6)
            r['worst_designed_beat_vs_beat'] = round(max([abs(d[2][0]) for d in bts] or [0.0]), 3)
            r['cuts'] = len(cts)
            r['cuts_on_beats'] = sum(1 for d in cts if abs(d[2][0]) <= 0.5 + 1e-6)
            r['cuts_on_eighths'] = sum(1 for d in cts if abs(d[2][1]) <= 0.5 + 1e-6)
            r['worst_cut_vs_beat'] = round(max([abs(d[2][0]) for d in cts] or [0.0]), 3)
            # the frames the camera really cuts on (the first frame of each new set-up) inside this stretch
            kc = sorted(c for c in cut_frames if F0 < c <= F1)
            want = sorted(set(int(math.ceil(F - 1e-6)) for F, kind, _l, _s in ev if kind == 'cut' and F > F0 + 1e-6))
            r['keyed_cuts'] = len(kc)
            r['keyed_cuts_match'] = all(c in kc for c in want)
            dk = [float(near_beat(c)[0]) for c in kc]
            r['keyed_cut_frames_vs_beat'] = [round(min(dk), 2), round(max(dk), 2)] if dk else None
            if it.beat_lock and r.get('shot_beats'):
                r['song_beats_per_shot_beat'] = round(4.0 * N / float(r['shot_beats']), 3)
            # lap starts against bar lines (a shot that isn't on the beat is laid on the bars)
            sec = RT.Section(shot, F0, F1, B0, N, offset=float(it.offset), beats=it.beat_lock)
            laps = []
            for lap in range(int(math.floor(float(sec.u(G, F0)))), int(math.floor(float(sec.u(G, F1 + 1)))) + 1):
                if it.beat_lock:
                    k0 = float(G.beats(G.time_at_bar(B0 + float(it.offset))))
                    t = float(G.time_at_beat(k0 + lap * 4.0 * N))
                else:
                    t = float(G.time_at_bar(B0 + float(it.offset) + lap * N))
                F = sf + t * fps
                if F0 - 1e-6 <= F <= F1 + 1:
                    laps.append(F)
            r['lap_starts'] = len(laps)
            r['lap_starts_on_beats'] = sum(1 for F in laps if abs(near_beat(F)[0]) <= 0.5 + 1e-6)
            if bts:
                r['synced'] = r['designed_beats_on_beats'] == len(bts) or r['designed_beats_on_eighths'] == len(bts)
            elif cts:
                r['synced'] = r['cuts_on_beats'] == len(cts)
            else:
                r['synced'] = False                   # (a free move: only its laps start on bar lines)
            # its own beat lights on its beats
            if it.lights != 'OFF' and it.trigger == 'SHOT':
                evl = SCM.shot_beat_events(sc, it, G)
                r['light_hits'] = len(evl)
                r['worst_light_vs_beat'] = round(max([abs(near_beat(f)[0]) for f, _w in evl] or [0.0]), 3)
            rows.append(r)
        n = len(rows)
        ok = sum(1 for r in rows if r.get('synced'))
        summ = dict(cameras=n, synced=ok, free=[(r.get('code'), r['bars']) for r in rows if not r.get('synced')],
                    off_bar_lines=sum(1 for r in rows if not r['on_bar_lines']))
        rep['runs'][tag] = dict(summary=summ, cameras=rows)
        log('RUN', tag, json.dumps(summ, default=_js))
        for r in rows:
            log('  CAM', tag, json.dumps(r, default=_js))

    t0 = time.time()
    SCM.auto_fill(sc, overwrite=True, kind='MACHINE', wait=True)
    log('machine (favourites first) in %.1f s' % (time.time() - t0))
    audit('machine_favourites')
    t0 = time.time()
    SCM.auto_fill(sc, overwrite=True, kind='MACHINE', prefer=False, only=False, wait=True)
    log('machine (no favourites) in %.1f s' % (time.time() - t0))
    audit('machine_no_favourites')
    t0 = time.time()
    SCM.auto_fill(sc, overwrite=True, kind='BPM', wait=True)
    log('bpm in %.1f s' % (time.time() - t0))
    audit('bpm')
    SCM.auto_fill(sc, overwrite=True, kind='BOTH', wait=True)
    audit('both')

    # ------------------------------------------------------------------ Drum Cam on the whole song
    SCM.remove_blocks(sc, [it.uid for it in st.blocks])
    lo, hi = SCM.song_bars(sc)
    rep['drumcam'] = {}
    for preset in ('KICK', 'SNARE', 'FILLS'):
        SCM.remove_blocks(sc, [it.uid for it in st.blocks])
        uid = SCM.add_block(sc, float(math.ceil(lo)), float(math.floor(hi)), dict(drum=True, drum_preset=preset,
                                                                                  shot=''), select_it=False)
        SCM.apply(sc, wait=True)
        clips = [c for c in SCM.drum_clips(sc) if c.get('index') == uid]
        kick = [float(t) for t, _w in SCM._channel_hits(sc, 'kick')]
        snare = [float(t) for t, _w in SCM._channel_hits(sc, 'snare')]
        starts = [float(c['start']) for c in clips[1:]]
        d_beat = [near_beat(sf + t * fps)[0] for t in starts]
        d_bar = []
        for t in starts:
            Bx = float(G.bars(t))
            d_bar.append((Bx - round(Bx)) * float(G.bar_seconds(round(Bx), 1)) * fps)
        cf = keyed_cuts()
        F_cuts = sorted(transport.frame_at(sc, t) for t in starts)
        rep['drumcam'][preset] = dict(cuts=len(starts), worst_vs_beat=round(max([abs(x) for x in d_beat] or [0]), 3),
                                      on_bar_lines=sum(1 for x in d_bar if abs(x) <= 0.5 + 1e-6),
                                      keyed=sum(1 for f in F_cuts if f in cf),
                                      kicks=len(kick), snares=len(snare))
        log('DRUMCAM', preset, json.dumps(rep['drumcam'][preset], default=_js))
except Exception:
    rep['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
with open(os.path.join(OUT, 'sync_audit.json'), 'w') as f:
    json.dump(rep, f, indent=1, default=_js)
log('DONE', 'errors', len(rep['errors']))
