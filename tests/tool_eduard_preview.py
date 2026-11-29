"""A preview of Auto Shots with Eduard's timing (Use: Eduard) on a real song: the end of the build, the drop and the
bars after it, every camera as Auto Shots (Eduard) places it on the whole song, rendered with the song's sound (EEVEE,
at the song's 24 fps, motion blur as Mixxer sets it), plus a report: the shots there (move, beats, frames), every cut
against the frame nearest its beat, and his numbers read from the keyed camera (push, roll, drift, the drop's lunge).

Uses the GPU: not while something else renders. Reads the song's analysis from <cache_root> (copied first: the copy
is the one used) and writes only into <out_dir>.

Blender -b --factory-startup --python tool_eduard_preview.py -- <src> <cache_root> <song name> <out_dir>
        [pct=50] [samples=16] [bars before the drop=8] [bars after=8]
"""
import json
import math
import os
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, ROOT, SONG, OUT = argv[0], argv[1], argv[2], argv[3]
PCT = int(argv[4]) if len(argv) > 4 else 50
SAMPLES = int(argv[5]) if len(argv) > 5 else 16
BEFORE = float(argv[6]) if len(argv) > 6 else 8.0
AFTER = float(argv[7]) if len(argv) > 7 else 8.0
os.makedirs(OUT, exist_ok=True)
FAV = os.path.join(OUT, 'favourite_shots.json')
os.environ['MX_FAV_FILE'] = FAV                 # (never the user's own favourites)
sys.path.insert(0, SRC)
import bpy  # noqa: E402

rep = {'song': SONG, 'shots': [], 'errors': []}


def log(*a):
    print('MXEDPREV', *a, flush=True)


def find_analysis(root, name):
    """The song's current analysis under root: its song folder's own (the one Mixxer loads: analysis.json beside the
    folder's analyses/, which keeps the other analyses, e.g. after x2 or a typed tempo), else the newest of it."""
    cur, other = None, None
    for d, sub, files in os.walk(root):
        if 'analysis.json' not in files or 'arrays.npz' not in files:
            continue
        try:
            nm = str(json.load(open(os.path.join(d, 'analysis.json'))).get('name', ''))
        except Exception:
            continue
        if name.lower() not in nm.lower():
            continue
        t = (os.path.getmtime(os.path.join(d, 'analysis.json')), d)
        if 'analyses' in sub:
            cur = max(cur, t) if cur else t
        else:
            other = max(other, t) if other else t
    return (cur or other or (0, None))[1]


try:
    AD0 = find_analysis(ROOT, SONG)
    if AD0 is None:
        raise RuntimeError('no analysis of %r under %s' % (SONG, ROOT))
    AD = os.path.join(OUT, 'cache')
    if os.path.exists(AD):
        shutil.rmtree(AD)
    shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', '_camstrip', 'analyses',
                                                           'stems'))       # (the sound: the paths it names)
    log('analysis', AD0)
    import mixxer
    mixxer.register()
    from mixxer import bake, sectioncams as SCM, transport
    from mixxer.bpmcams import eduard as ED
    from mixxer.viz import groups, layers, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    sc.mixxer.cache_dir = os.path.join(OUT, 'shotcache')
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    layers.apply_look('RIBBONS')
    SCM.sync(sc)
    SCM.fit_subject(sc)
    st = sc.mixxer_shots
    sf, fps = transport.start_frame(sc), transport.fps(sc)
    G = SCM.grid(sc)
    b_ = (bake.song_cached(sc) or {}).get('beats') or {}
    rep.update(fps=fps, bpm=round(float(b_.get('bpm', 0)), 2), name=info.get('name'))
    secs = SCM.ed_sections(sc, G)
    rep['sections'] = [(round(x[0], 2), round(x[1], 2), x[2], bool(x[3]), (x[4].get('label') or '')) for x in secs]
    log('song', info.get('name'), 'fps', fps, 'bpm', rep['bpm'], 'sections', rep['sections'])
    # ------------------------------------------------------------------ Auto Shots (Eduard) on the whole song
    st.auto_kind = 'EDUARD'
    t0 = time.time()
    n = SCM.auto_fill(sc, overwrite=True, wait=True)
    rep['auto'] = dict(cameras=len(st.blocks), keyed=n, seconds=round(time.time() - t0, 2))
    blocks = sorted(st.blocks, key=lambda x: x.b0)
    drop = next((x for x in secs if x[2] == 'drop' and x[3]), None) or next((x for x in secs if x[2] == 'drop'),
                                                                             None)
    b_d = drop[0] if drop else 0.5 * (blocks[0].b0 + blocks[-1].b1)
    b_a, b_b = max(blocks[0].b0, b_d - BEFORE), min(blocks[-1].b1, b_d + AFTER)
    F_a = max(sf, transport.frame_at(sc, float(G.time_at_bar(b_a))))
    F_b = transport.frame_at(sc, float(G.time_at_bar(b_b))) - 1
    runs = sorted(tuple(r) for r in json.loads(sc.get('mx_shot_runs', '[]')))

    def beat_of(b):
        return float(G.beats(G.time_at_bar(b)))
    worst = 0.0
    for it in blocks:
        if it.b1 <= b_a or it.b0 >= b_b:
            continue
        t_ = float(G.time_at_bar(it.b0))
        F = transport.frame_at(sc, t_)
        r = next((r_ for r_ in runs if r_[0] == max(sf, F)), None)
        off = abs((max(sf, F) - sf) - t_ * fps) if it.b0 > blocks[0].b0 else 0.0     # frames from its beat
        worst = max(worst, off)
        d = dict(code=it.bpmcam, move=ED.shot(it.bpmcam).get('name'), bars=[round(it.b0 + 1, 3), round(it.b1 + 1, 3)],
                 beats=round(beat_of(it.b1) - beat_of(max(it.b0, 0.0)), 2), frame=max(sf, F),
                 run=list(r[:2]) if r else None, mirror=bool(it.mirror), cut_off_beat_frames=round(off, 3),
                 here=SCM.bpm_describe(sc, it))
        rep['shots'].append(d)
        log('shot', d['move'], 'bars', d['bars'], '%.0f beats' % d['beats'], 'frame', d['frame'],
            'off its beat %.2f frames' % off, '|', d['here'])
    rep['window'] = dict(bars=[round(b_a + 1, 2), round(b_b + 1, 2)], frames=[F_a, F_b],
                         seconds=[round((F_a - sf) / fps, 2), round((F_b + 1 - sf) / fps, 2)], drop_bar=round(b_d + 1, 2),
                         worst_cut_off_beat_frames=round(worst, 3))
    # ------------------------------------------------------------------ his numbers from the keyed camera
    cam = bpy.data.objects.get(SCM.CAM)
    fcs = {(f.data_path, f.array_index): f for f in bake._fcurves(cam)} if cam and cam.animation_data else {}
    base, heading, size = SCM.subject(sc)
    R, H = ED.subject_of(size)
    rep['subject'] = dict(size=[round(float(v), 3) for v in size], R=round(R, 3), H=round(H, 3))
    rot ='rotation_quaternion' if ('rotation_quaternion', 0) in fcs else None
    lens_fc = None
    if cam.data.animation_data and cam.data.animation_data.action:
        lens_fc = next((f for f in bake._fcurves(cam.data) if f.data_path == 'lens'), None)

    def ev(path, i, f):
        fc = fcs.get((path, i))
        return float(fc.evaluate(f)) if fc is not None else 0.0
    ch, shh = math.cos(-heading), math.sin(-heading)
    L_, W_, H_ = size
    samples = []
    for r in runs:
        for f in range(max(int(r[0]), F_a), min(int(r[1]), F_b) + 1):
            p = [ev('location', i, f) for i in range(3)]
            q = [ev(rot, i, f) for i in range(4)] if rot else [1, 0, 0, 0]
            nq = math.sqrt(sum(v * v for v in q)) or 1.0
            q = tuple(v / nq for v in q)
            x0, y0 = p[0] - base[0], p[1] - base[1]
            o = (ch * x0 - shh * y0, shh * x0 + ch * y0, p[2] - base[2])
            ql = ED.qmul((math.cos(-heading / 2), 0.0, 0.0, math.sin(-heading / 2)), q)
            vz = ED.qmul(ED.qmul(ql, (0.0, 0.0, 0.0, -1.0)), (ql[0], -ql[1], -ql[2], -ql[3]))[1:]
            lo_, hi_ = (-L_ / 2, -W_ / 2, 0.0), (L_ / 2, W_ / 2, H_)
            ta, tb_ = -1e9, 1e9
            for a in range(3):
                if abs(vz[a]) < 1e-12:
                    if o[a] < lo_[a] or o[a] > hi_[a]:
                        ta, tb_ = 1, 0
                    continue
                u0, u1 = (lo_[a] - o[a]) / vz[a], (hi_[a] - o[a]) / vz[a]
                ta, tb_ = max(ta, min(u0, u1)), min(tb_, max(u0, u1))
            dist = max(ta, 1e-3) if tb_ >= max(ta, 0) and tb_ > 0 else (
                -o[2] / vz[2] if vz[2] < -1e-6 else math.sqrt(o[0] ** 2 + o[1] ** 2 + (o[2] - H_ / 2) ** 2))
            lensv = float(lens_fc.evaluate(f)) if lens_fc is not None else cam.data.lens
            samples.append((r[0], o, ql, lensv, dist, (0.0, 0.0, H_ / 2)))
    tel = ED.telemetry(samples, fps, aspect=sc.render.resolution_x / float(sc.render.resolution_y))
    pr = next((r for r in runs if r[3] == 'ED2' and F_a <= r[0] <= F_b), None)
    if pr is not None:                       # the drop lunge on the distance to the subject's axis, his 0.5 s bins
        ax = {f: math.hypot(ev('location', 0, f) - base[0], ev('location', 1, f) - base[1])
              for f in range(int(pr[0]), int(pr[1]) + 1)}
        fpb = int(round(0.5 * fps))
        reads = []
        for ph in range(0, fpb, 2):
            best = None
            for k in range(3):
                a0 = pr[0] - ph + k * fpb
                v = sorted((math.log(ax[f]) - math.log(ax[f + 1])) * fps for f in range(a0, a0 + fpb)
                           if f in ax and f + 1 in ax)
                if len(v) >= fpb // 2:
                    best = max(best if best is not None else -9.0, v[len(v) // 2])
            if best is not None:
                reads.append(best)
        tel['lunge'] = round(sum(reads) / len(reads), 2) if reads else None
    tel['cuts_per_s'] = round(max(0, len(rep['shots']) - 1) / max(1e-6, (F_b + 1 - F_a) / fps), 2)
    rep['telemetry'] = tel
    log('telemetry', json.dumps(tel))
    # ------------------------------------------------------------------ the render
    r = sc.render
    r.engine = 'BLENDER_EEVEE'
    sc.eevee.taa_render_samples = SAMPLES
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1920, 1080, PCT
    sc.frame_start, sc.frame_end = F_a, F_b
    ims = r.image_settings
    if hasattr(ims, 'media_type'):
        ims.media_type = 'VIDEO'
    ims.file_format = 'FFMPEG'
    r.ffmpeg.format = 'MPEG4'
    r.ffmpeg.codec = 'H264'
    r.ffmpeg.constant_rate_factor = 'HIGH'
    r.ffmpeg.audio_codec = 'AAC'
    r.ffmpeg.audio_bitrate = 256
    r.use_file_extension = False
    mp4 = os.path.join(OUT, 'Eduard Auto Shots - %s.mp4' % (info.get('name') or SONG))
    r.filepath = mp4
    rep['clip'] = dict(file=mp4, frames=[F_a, F_b], fps=fps, size=[1920 * PCT // 100, 1080 * PCT // 100],
                       samples=SAMPLES, motion_blur=[r.use_motion_blur, r.motion_blur_shutter, r.motion_blur_position])
    log('render', F_a, F_b, rep['clip'])
    t0 = time.time()
    bpy.ops.render.render(animation=True)
    rep['clip']['render_s'] = round(time.time() - t0, 1)
    rep['clip']['bytes'] = os.path.getsize(mp4) if os.path.exists(mp4) else 0
    log('rendered', rep['clip'])
    # a still a few frames into each shot, for a contact sheet
    if hasattr(ims, 'media_type'):
        ims.media_type = 'IMAGE'
    ims.file_format = 'PNG'
    r.resolution_percentage = 25
    stills = []
    for k, d in enumerate(rep['shots']):
        f = max(F_a, min(F_b, int(d['frame']) + 3))
        sc.frame_set(f)
        r.filepath = os.path.join(OUT, 'still_%02d_%s.png' % (k, d['code']))
        bpy.ops.render.render(write_still=True)
        stills.append([r.filepath, f])
    rep['stills'] = stills
except Exception:
    rep['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
with open(os.path.join(OUT, 'preview.json'), 'w') as f:
    json.dump(rep, f, indent=1)
log('DONE', 'errors', len(rep['errors']))
