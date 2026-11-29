"""The BPM Cameras hand-over clip: Car Bomb's Lower the Blade into its drop (the heavy middle), four BPM cameras on
the camera lines, rendered with the song's sound (EEVEE, motion blur as Mixxer sets it), plus a report of every cut
and hit against the song's beats there.

  bars 23-24  MB10 Tick Orbit         (the last two bars before the drop: a tick on every beat)
  bars 25-28  M240-3 Half-Bar Cuts    (the drop: a whip cut on every beat)
  bars 29-32  MB15 Slingshot          (winds back on beat 4, lets go on the downbeat)
  bars 33-36  MB8 Ping-Pong See-Saw   (a cut on every beat, high forward, low back)

Uses the GPU: not while something else renders. Writes only into <out_dir>.

Blender -b --factory-startup --python tool_bpm_handover.py -- <src> <analysis_dir> <out_dir> [pct] [samples]
"""
import json
import os
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
PCT = int(argv[3]) if len(argv) > 3 else 100
SAMPLES = int(argv[4]) if len(argv) > 4 else 16
os.makedirs(OUT, exist_ok=True)
FAV = os.path.join(OUT, 'favourite_shots.json')
os.environ['MX_FAV_FILE'] = FAV                 # (never the user's own favourites)
sys.path.insert(0, SRC)
import bpy  # noqa: E402

AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', '_camstrip'))
PLAN = [(22.0, 24.0, 'MB10'), (24.0, 28.0, 'M240-3'), (28.0, 32.0, 'MB15'), (32.0, 36.0, 'MB8')]
rep = {'cameras': [], 'errors': []}


def log(*a):
    print('MXHAND', *a, flush=True)


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, bpmcams as BC, sectioncams as SCM, transport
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
    secs = SCM.song_sections(sc)
    log('song', info.get('name'), 'fps', fps, 'sections', [(s['label'], round(s['start'], 2)) for s in secs])
    for b0, b1, code in PLAN:
        uid = SCM.add_block(sc, b0, b1, dict(shot='', bpmcam=code, energy=1.0, lap_auto=False, lap=1.0),
                            select_it=False)
        log('camera', code, b0, b1, uid)
    SCM.apply(sc, wait=True)
    for it in sorted(st.blocks, key=lambda x: x.b0):
        p, F0, F1 = SCM.bpm_plan(sc, it)
        times, downs = SCM.block_beats(sc, it.b0, it.b1)
        beats_f = [sf + int(round(t * fps)) for t in times]
        cuts = [c + F0 - 1 for c in p.cuts]
        hits = [(round(h + F0 - 1, 3), k) for h, k in BC.hits(p)]
        off_c = max([min(abs((C - sf) / fps - t) for t in times) * fps for C in cuts] or [0.0])
        off_h = max([min(abs((h - sf) / fps - t) for t in times) * fps for h, _k in hits] or [0.0])
        bpms = [round(60.0 / (times[k + 1] - times[k]), 1) for k in range(len(times) - 1)]
        d = dict(code=it.bpmcam, label=BC.label(it.bpmcam), bars=[it.b0 + 1, it.b1], frames=[F0, F1],
                 seconds=[round((F0 - sf) / fps, 2), round((F1 + 1 - sf) / fps, 2)], beats=len(times) - 1,
                 bar_lines=downs, tempo=[min(bpms), max(bpms)], cuts=cuts, hits=hits,
                 cut_off_frames=round(off_c, 3), hit_off_frames=round(off_h, 3),
                 here=SCM.bpm_describe(sc, it), beat_frames=beats_f)
        rep['cameras'].append(d)
        log(d['label'], 'bars', d['bars'], 'frames', F0, F1, 'tempo', d['tempo'], len(cuts), 'cuts', len(hits),
            'hits', 'worst cut %.2f frames, hit %.2f frames off a beat' % (off_c, off_h), d['here'])
    # ------------------------------------------------------------------ the render
    F_a = transport.frame_at(sc, float(G.time_at_bar(PLAN[0][0])))
    F_b = transport.frame_at(sc, float(G.time_at_bar(PLAN[-1][1]))) - 1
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
    mp4 = os.path.join(OUT, 'BPM Cameras - Car Bomb drop.mp4')
    r.filepath = mp4
    rep.update(clip=dict(frames=[F_a, F_b], seconds=[round((F_a - sf) / fps, 2), round((F_b + 1 - sf) / fps, 2)],
                         motion_blur=[r.use_motion_blur, r.motion_blur_shutter, r.motion_blur_position],
                         size=[r.resolution_x * PCT // 100, r.resolution_y * PCT // 100], samples=SAMPLES))
    log('render', F_a, F_b, rep['clip'])
    t0 = time.time()
    bpy.ops.render.render(animation=True)
    rep['clip']['render_s'] = round(time.time() - t0, 1)
    rep['clip']['file'] = mp4
    rep['clip']['bytes'] = os.path.getsize(mp4) if os.path.exists(mp4) else 0
    log('rendered', rep['clip'])
    # stills at each camera's first frame and a cut, for a contact sheet
    if hasattr(ims, 'media_type'):
        ims.media_type = 'IMAGE'
    ims.file_format = 'PNG'
    r.resolution_percentage = 33
    stills = []
    for d in rep['cameras']:
        for k, f in enumerate([d['frames'][0] + 6] + ([d['cuts'][2]] if len(d['cuts']) > 2 else [])):
            sc.frame_set(int(f))
            r.filepath = os.path.join(OUT, 'still_%s_%d.png' % (d['code'], k))
            bpy.ops.render.render(write_still=True)
            stills.append(r.filepath)
    rep['stills'] = stills
except Exception:
    rep['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
with open(os.path.join(OUT, 'handover.json'), 'w') as f:
    json.dump(rep, f, indent=1)
log('DONE', 'errors', len(rep['errors']))
