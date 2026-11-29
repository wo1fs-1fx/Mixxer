"""Background test for v6: Blender's own rendering with Mixxer's output preset, and cycle ranges on the bar grid.

Blender -b --factory-startup --python bl_v6.py -- <src> <analysis_dir> <out_dir>
"""
import json
import math
import os
import shutil
import sys
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
sys.path.insert(0, SRC)
import bpy  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files'))
res = {'errors': [], 'checks': {}}


def log(*a):
    print('MXV6', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, output, transport
    from mixxer.viz import envs, groups, layers, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    layers.apply_look('RIBBONS')
    # ------------------------------------------------------------------ rendering is Blender's own
    try:
        bpy.ops.mixxer.render.get_rna_type()
        gone = False
    except Exception:
        gone = True
    check('Mixxer\'s own render operator is gone (nothing starts rendering by itself)', gone)
    from mixxer import ui
    check('... and its Render panel', not [p for p in ui.PANELS if p.mx_spec.key == 'render'])
    set_ = output.preset(sc, info)
    r = sc.render
    d, name = output.folder(sc, info)
    check('a new song presets Blender\'s output: MP4 (H.264 + AAC) into ~/Movies/Mixxer/<song>/', set_ and
          r.image_settings.file_format == 'FFMPEG' and r.ffmpeg.format == 'MPEG4' and r.ffmpeg.codec == 'H264' and
          r.ffmpeg.audio_codec == 'AAC' and r.filepath.startswith(d) and
          d.startswith(os.path.expanduser('~/Movies/Mixxer')), r.filepath, r.ffmpeg.format, r.ffmpeg.codec,
          r.ffmpeg.audio_codec)
    check('... 1080p, the song\'s frames, compositing and the song\'s strips on, interface locked while rendering',
          (r.resolution_x, r.resolution_y, r.resolution_percentage) == (1920, 1080, 100) and
          sc.frame_start == 1 and sc.frame_end == int(info['n_frames']) and r.use_compositing and r.use_sequencer
          and r.use_lock_interface)
    r.resolution_x = 1080
    r.resolution_y = 1920
    check('... once: a second song keeps your choices', not output.preset(sc, info) and r.resolution_x == 1080)
    r.resolution_x, r.resolution_y = 1920, 1080
    envs.apply_env('TRANSPARENT')
    check('Transparent set: the preset turns to ProRes 4444 with alpha', r.ffmpeg.codec == 'PRORES' and
          r.image_settings.color_mode == 'RGBA' and sc.get(output.KEY) == 'ALPHA', r.ffmpeg.codec)
    envs.apply_env('VOID')
    check('... and back to MP4 after it', r.ffmpeg.codec == 'H264' and sc.get(output.KEY) == 'MP4', r.ffmpeg.codec)
    r.ffmpeg.codec = 'MPEG4'
    envs.apply_env('TRANSPARENT')
    check('a format you chose stays (no swap)', r.ffmpeg.codec == 'MPEG4', r.ffmpeg.codec)
    envs.apply_env('VOID')
    r.ffmpeg.codec = 'H264'
    # Blender's own animation render: a few frames, with the song's audio
    r.filepath = os.path.join(OUT, 'native_')
    r.resolution_percentage = 10
    sc.eevee.taa_render_samples = 2
    f0 = sc.frame_start + int((info['sections'][1]['start'] if len(info.get('sections', [])) > 1 else 30.0) *
                              info['fps'])
    keep = (sc.frame_start, sc.frame_end)
    sc.frame_start, sc.frame_end = f0, f0 + 11
    bpy.ops.render.render(animation=True)
    sc.frame_start, sc.frame_end = keep
    vids = [f for f in os.listdir(OUT) if f.startswith('native_') and f.endswith('.mp4')]
    alen = 0.0
    if vids:
        import aud
        try:
            snd = aud.Sound(os.path.join(OUT, vids[0]))
            alen = snd.length / float(snd.specs[0] or 48000)
        except Exception as e:
            log('aud', e)
    check('Ctrl F12 (Render Animation) writes the MP4 with the song\'s audio', vids and alen > 0.2, vids,
          round(alen, 2))
    # ------------------------------------------------------------------ cycle on the bar grid
    q = transport.bpb(sc)
    fps = transport.fps(sc)

    def bar_frame(bar):          # bar 1 = beat 0
        return transport.frame_at(sc, transport.time_at_beat(sc, (bar - 1) * q))
    t_a = transport.time_at_beat(sc, 7 * q - 1.0)       # bar 7, beat 4 (a beat before bar 8)
    t_b = transport.time_at_beat(sc, 11 * q - 0.7)
    transport.set_cycle(sc, t_a, t_b)
    a, b, n, on = transport.cycle_bars(sc)
    check('a cycle set off the grid snaps to bar lines (bar 7.4 -> 8)', on and a == 8 and b == 12 and n == 4 and
          sc.frame_preview_start == bar_frame(8) and sc.frame_preview_end == bar_frame(12) - 1,
          (a, b, n, on), sc.frame_preview_start, sc.frame_preview_end, bar_frame(8), bar_frame(12))
    sc.frame_set(transport.frame_at(sc, transport.time_at_beat(sc, 20 * q + 2.5)))   # bar 21, beat 3.5
    bpy.ops.mixxer.cycle(what='BARS', bars=4)
    a, b, n, on = transport.cycle_bars(sc)
    check('"4 bars" from the middle of bar 21: bars 21 to 25 on the grid', (a, b, n, on) == (21, 25, 4, True),
          (a, b, n, on))
    # Blender's own preview-range tools (Ctrl P, the timeline): Mixxer snaps them after the change
    sc.frame_preview_start = bar_frame(30) + 5
    sc.frame_preview_end = bar_frame(34) - 9
    changed = transport.snap_cycle_now(sc)
    a, b, n, on = transport.cycle_bars(sc)
    check('a preview range set with Blender\'s tools snaps too', changed and on and (a, b) == (30, 34),
          (a, b, n, on))
    sc.mixxer_tx.cycle_snap = False
    sc.frame_preview_start = bar_frame(40) + 5
    check('... unless Snap to bars is off', not transport.snap_cycle_now(sc) and
          sc.frame_preview_start == bar_frame(40) + 5)
    sc.mixxer_tx.cycle_snap = True
    bpy.ops.mixxer.cycle(what='SONG')
    check('"Song" cycles the whole song (no snapping off its ends)', sc.frame_preview_start == sc.frame_start and
          sc.frame_preview_end == sc.frame_end and not transport.snap_cycle_now(sc))
    loop_s = (bar_frame(12) - bar_frame(8)) / fps
    check('the loop lasts its bars (within a frame)', abs(loop_s - 4 * q * 60.0 / info['beats']['bpm']) < 1.0 / fps,
          round(loop_s, 3))
except Exception:
    tb = traceback.format_exc()
    log('ERROR', tb)
    res['errors'].append(('main', tb))
fails = [k for k, v in res['checks'].items() if not v]
json.dump(res, open(os.path.join(OUT, 'result.json'), 'w'), indent=1, default=str)
log('RESULT', 'PASS' if not fails and not res['errors'] else 'FAIL', fails, len(res['errors']))
