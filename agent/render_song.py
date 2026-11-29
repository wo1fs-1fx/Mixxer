#!/usr/bin/env python3
"""Render a saved Mixxer project to a video the safe way for a long one: in chunks, each in a fresh process, and
picked up where it stopped.

    python3 agent/render_song.py "/path/to/project.blend" [options]

(any Python 3; a Mac without one has Mixxer's own: "Mixxer.app/Contents/Resources/5.2/python/bin/python3.13 -B",
with -B so that Python writes nothing into the app)

Mixxer's own button (Render MP4 with the song) renders the whole song in one go inside the app, the window locked
until it is done: fine for a song. For an hour of frames this is the safer road:

  1. the frames are rendered as PNGs, `--chunk` frames at a time (240 = ten seconds), every chunk by a new
     background Mixxer, so memory starts fresh each time and a crash costs one chunk (it is tried again once);
  2. a frame that is already there is not rendered again: run the same command again and it carries on;
  3. before every chunk the free space is checked (`--min-free-gb`): it stops rather than fill the disk;
  4. the frames and the song are then put together as one video inside the project itself: its own sound strips
     (faders and mutes as they are) on its own timeline, its own output settings (MP4 / H.264 / AAC as Mixxer
     presets them; ProRes 4444 with alpha when the project is Transparent);
  5. the video is checked: it has its picture, its sound, and the length the frames add up to.

The project is opened the way the app opens it (Mixxer's add-on loaded, so a simulation preset finds or bakes its
smoke on this Mac) and is never saved: every setting below is applied in memory only.

    --out DIR          where everything goes (default: the project's own output folder, ~/Movies/Mixxer/<song>/;
                       when that cannot be made on this Mac, ~/Movies/Mixxer/<name>/)
    --name NAME        the video's name without its extension (default: the project file's name)
    --start N --end M  frames to render (default: the project's whole range)
    --chunk 240        frames per process
    --percent P        the size as a percentage of the project's (50 = half each way: a quick proof)
    --size WxH         another size altogether (1920x1080, 3840x2160 ...)
    --samples S        render samples (default: the project's)
    --app PATH         Mixxer.app (default: the one beside this folder, then /Applications/Mixxer.app)
    --min-free-gb 10   stop when the disk of --out has less than this free
    --retries 1        times a chunk that failed is tried again before giving up
    --stall-minutes 60 stop a chunk that has written no frame for this long (0: wait for ever)
    --frames-only      stop after the frames        --encode-only   only put together what is there
    --delete-frames    remove the PNGs once the video is written and checked (they are kept otherwise: a 4-minute
                       song at 1080p is 10 to 20 GB of them)
    --dry-run          say what would be done, render nothing

It prints RENDER lines as it goes and keeps `<out>/<name>_render.json` (what was asked, every chunk and its time)
and `<out>/<name>_render.log` (what the background Mixxers said). Exit 0 when the video is there (or the frames,
with --frames-only); 1 otherwise: run it again to carry on. Ctrl-C stops it cleanly (exit 130)."""
import json
import os
import shutil
import struct
import subprocess
import sys
import time

INNER = '--mx-inner' in sys.argv
PNG_END = b'\x00\x00\x00\x00IEND\xaeB`\x82'
PRESET = {False: {'format': 'MPEG4', 'codec': 'H264', 'constant_rate_factor': 'HIGH', 'ffmpeg_preset': 'GOOD',
                  'audio_codec': 'AAC', 'audio_bitrate': 320, 'audio_mixrate': 48000, 'audio_channels': 'STEREO'},
          True: {'format': 'QUICKTIME', 'codec': 'PRORES', 'ffmpeg_prores_profile': '4444', 'audio_codec': 'PCM',
                 'audio_mixrate': 48000, 'audio_channels': 'STEREO'}}      # (what Mixxer's output.py presets)
EXTS = {'MPEG4': '.mp4', 'QUICKTIME': '.mov', 'MKV': '.mkv', 'WEBM': '.webm', 'AVI': '.avi', 'OGG': '.ogv',
        'MPEG1': '.mpg', 'MPEG2': '.mpg', 'DV': '.dv', 'FLASH': '.flv'}


def say(*a):
    print('RENDER', *a, flush=True)


# ================================================================================================ inside Mixxer
def _strips(sc):
    se = sc.sequence_editor
    if se is None:
        return []
    return list(getattr(se, 'strips_all', None) or getattr(se, 'sequences_all', None) or [])


def _cycles_gpu():
    """Cycles on this Mac's GPU, as the app does when it opens (app_template/Mixxer/__init__.py): the preferences
    list GPUs by name, so a copied app has the other Mac's and would quietly render on the CPU."""
    import bpy
    try:
        if 'Mixxer' not in bpy.utils.user_resource('CONFIG'):
            return
        c = bpy.context.preferences.addons['cycles'].preferences
        if c.compute_device_type == 'NONE' and sys.platform == 'darwin':
            c.compute_device_type = 'METAL'
        if c.compute_device_type != 'NONE':
            c.get_devices_for_type(c.compute_device_type)
        print('RENDER_INNER cycles', c.compute_device_type, [(d.name, d.type, bool(d.use)) for d in c.devices],
              flush=True)
    except Exception as e:
        print('RENDER_INNER cycles gpu setup:', e, flush=True)


def _inner():
    import bpy
    a = sys.argv[sys.argv.index('--mx-inner') + 1:]
    mode = a[0]
    with open(a[1], encoding='utf-8') as fh:
        job = json.load(fh)
    sc = bpy.context.scene
    r = sc.render
    print('RENDER_INNER', mode, bpy.data.filepath, 'mixxer add-on:', 'mixxer' in sys.modules, flush=True)
    if mode == 'probe':
        im = r.image_settings
        snd = []
        for s in _strips(sc):
            if s.type == 'SOUND' and s.sound is not None:
                p = bpy.path.abspath(s.sound.filepath)
                snd.append({'name': s.name, 'path': p, 'there': os.path.exists(p), 'mute': bool(s.mute)})
        out = {'file': bpy.data.filepath, 'start': sc.frame_start, 'end': sc.frame_end, 'fps': r.fps,
               'fps_base': r.fps_base, 'size': [r.resolution_x, r.resolution_y], 'percent': r.resolution_percentage,
               'engine': r.engine, 'transparent': bool(r.film_transparent), 'file_format': im.file_format,
               'output': bpy.path.abspath(r.filepath), 'sound': snd, 'camera': sc.camera.name if sc.camera else None,
               'song': None, 'blender': bpy.app.version_string, 'scene': sc.name, 'preset': sc.get('mx_preset', ''),
               'simulation': ''}
        try:
            out['simulation'] = json.loads(sc.get('mx_fxp_sim', '') or '{}').get('key', '')
        except Exception:
            pass
        if im.file_format == 'FFMPEG':
            f = r.ffmpeg
            ff = {}
            for pr in f.bl_rna.properties:
                if pr.identifier == 'rna_type' or pr.is_readonly or pr.type not in ('ENUM', 'INT', 'FLOAT', 'BOOLEAN'):
                    continue
                try:
                    v = getattr(f, pr.identifier)
                    if isinstance(v, (str, int, float, bool)):
                        ff[pr.identifier] = v
                except Exception:
                    pass
            out['ffmpeg'] = ff
            out['color_mode'] = im.color_mode
            out['color_depth'] = getattr(im, 'color_depth', '8')
        try:
            out['song'] = json.loads(sc.get('mixxer_song', '{}')).get('name')
        except Exception:
            pass
        try:
            out['samples'] = sc.cycles.samples if r.engine == 'CYCLES' else sc.eevee.taa_render_samples
        except Exception:
            pass
        with open(job['answer'], 'w', encoding='utf-8') as fh:
            json.dump(out, fh)
        return
    if mode == 'frames':
        if job.get('size'):
            r.resolution_x, r.resolution_y = int(job['size'][0]), int(job['size'][1])
            r.resolution_percentage = 100
        if job.get('samples'):
            if r.engine == 'CYCLES':
                sc.cycles.samples = int(job['samples'])
            else:
                sc.eevee.taa_render_samples = int(job['samples'])
        if r.engine == 'CYCLES':
            _cycles_gpu()
        im = r.image_settings
        if hasattr(im, 'media_type'):
            im.media_type = 'IMAGE'
        im.file_format = 'PNG'
        alpha = bool(r.film_transparent)
        im.color_mode = 'RGBA' if alpha else 'RGB'
        im.color_depth = '16' if alpha else '8'      # (ProRes 4444 is more than 8 bits: keep them on the way)
        im.compression = 15
        r.filepath = os.path.join(job['frames'], 'f_')
        r.use_file_extension = True
        r.use_overwrite = False                     # (a frame that is there stays: this is what makes it resumable)
        r.use_placeholder = False
        sc.frame_start, sc.frame_end = int(job['a']), int(job['b'])
        bpy.ops.render.render(animation=True)
        return
    if mode == 'encode':
        # In the project's own scene: the finished frames as one image strip above everything in its sequencer,
        # only the sequencer rendered (no 3D, no compositor). The song then comes from the project's own sound
        # strips, on the project's own timeline, exactly as it does when the app renders: nothing to line up.
        start, end = int(job['start']), int(job['end'])
        se = sc.sequence_editor or sc.sequence_editor_create()
        strips = se.strips if hasattr(se, 'strips') else se.sequences
        top = max([s.channel for s in _strips(sc)] or [0]) + 1
        st = strips.new_image('MX finished frames', os.path.join(job['frames'], job['names'][0]), top, start)
        for nm in job['names'][1:]:
            st.elements.append(nm)
        sc.frame_start, sc.frame_end = start, end
        r.resolution_x, r.resolution_y, r.resolution_percentage = int(job['width']), int(job['height']), 100
        vs = sc.view_settings                               # (the frames are finished pictures: nothing on top)
        vs.view_transform = 'Standard'
        vs.look = 'None'
        vs.exposure, vs.gamma = 0.0, 1.0
        vs.use_curve_mapping = False
        r.dither_intensity = 0.0
        r.use_sequencer, r.use_compositing = True, False
        for k, v in (('use_stamp', False), ('use_border', False), ('use_multiview', False)):
            try:
                setattr(r, k, v)
            except Exception:
                pass
        im = r.image_settings
        f = r.ffmpeg
        if im.file_format != 'FFMPEG':                      # the project is set to write pictures: Mixxer's preset
            alpha = bool(r.film_transparent)
            if hasattr(im, 'media_type'):
                im.media_type = 'VIDEO'
            im.file_format = 'FFMPEG'
            want = dict(PRESET[alpha])
            for k in ('format', 'codec'):
                setattr(f, k, want.pop(k))
            for k, v in want.items():
                try:
                    setattr(f, k, v)
                except Exception:
                    pass
            im.color_mode = 'RGBA' if alpha else 'RGB'
        try:
            im.color_management = 'FOLLOW_SCENE'
        except Exception:
            pass
        r.use_file_extension = False
        r.filepath = job['video']
        print('RENDER_INNER encode', f.format, f.codec, f.audio_codec, im.color_mode, r.resolution_x,
              r.resolution_y, start, end, 'strip on channel', top, flush=True)
        bpy.ops.render.render(animation=True)
        return
    raise SystemExit('unknown inner mode %r' % mode)


# ================================================================================================ the driver
def find_app(given=None):
    here = os.path.dirname(os.path.abspath(__file__))
    for c in (given, os.path.join(os.path.dirname(here), 'Mixxer.app'), '/Applications/Mixxer.app',
              os.path.expanduser('~/Applications/Mixxer.app'), os.path.expanduser('~/Desktop/Mixxer/Mixxer.app')):
        if c and os.path.isfile(os.path.join(c, 'Contents', 'MacOS', 'Mixxer')):
            return c
    return None


def good_png(p):
    """The file is a whole PNG (a render that was stopped can leave half of one)."""
    try:
        if os.path.getsize(p) < 67:
            return False
        with open(p, 'rb') as f:
            f.seek(-12, 2)
            return f.read(12) == PNG_END
    except OSError:
        return False


def png_size(p):
    with open(p, 'rb') as f:
        head = f.read(24)
    return struct.unpack('>II', head[16:24])


def frame_path(frames, f):
    return os.path.join(frames, 'f_%04d.png' % f)


def have(frames, a, b):
    return [f for f in range(a, b + 1) if good_png(frame_path(frames, f))]


def movie_info(path):
    """What an MP4 / MOV says about itself, read from its index (the 'moov' box): -> {picture, sound, seconds}."""
    out = {'picture': False, 'sound': False, 'seconds': None}
    try:
        size = os.path.getsize(path)
        with open(path, 'rb') as f:
            pos = 0
            while pos + 8 <= size:
                f.seek(pos)
                n, kind = struct.unpack('>I4s', f.read(8))
                head = 8
                if n == 1:
                    n = struct.unpack('>Q', f.read(8))[0]
                    head = 16
                elif n == 0:
                    n = size - pos
                if n < head:
                    break
                if kind == b'moov':
                    data = f.read(min(n - head, 256 * 1024 * 1024))
                    out['picture'] = b'vide' in data
                    out['sound'] = b'soun' in data
                    i = data.find(b'mvhd')
                    if i >= 0:
                        ver = data[i + 4]
                        if ver == 1:
                            scale, dur = struct.unpack('>IQ', data[i + 24:i + 36])
                        else:
                            scale, dur = struct.unpack('>II', data[i + 16:i + 24])
                        out['seconds'] = dur / float(scale) if scale else None
                    break
                pos += n
    except (OSError, struct.error):
        pass
    return out


def run_mixxer(app, blend, mode, job, work, log, template=False, watch=None, stall=0.0):
    """One background Mixxer on the project (or on nothing), doing one inner step. -> its exit code (-9: stopped
    here because it wrote nothing for `stall` seconds). watch(): called every few seconds, returns how far it is."""
    jp = os.path.join(work, 'job_%s.json' % mode)
    with open(jp, 'w', encoding='utf-8') as fh:
        json.dump(job, fh)
    env = {k: v for k, v in os.environ.items() if k != 'OCIO' and not k.startswith('BLENDER_USER_')}
    cmd = [os.path.join(app, 'Contents', 'MacOS', 'Mixxer')]
    if template:
        cmd += ['--app-template', 'Mixxer']         # (Mixxer's add-on as in the app: the launcher skips it with -b)
    cmd.append('-b')
    if blend:
        cmd.append(blend)
    cmd += ['--python', os.path.abspath(__file__), '--', '--mx-inner', mode, jp]
    with open(log, 'a', encoding='utf-8') as lf:
        lf.write('\n$ %s\n' % ' '.join(cmd))
        lf.flush()
        p = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, env=env)
        last, t_last = None, time.time()
        try:
            while True:
                try:
                    return p.wait(timeout=3.0)
                except subprocess.TimeoutExpired:
                    pass
                if watch is not None:
                    now = watch()
                    if now != last:
                        last, t_last = now, time.time()
                    elif stall and time.time() - t_last > stall:
                        p.kill()
                        p.wait()
                        return -9
        except KeyboardInterrupt:
            p.terminate()
            try:
                p.wait(timeout=20)
            except subprocess.TimeoutExpired:
                p.kill()
            raise


def main():
    import argparse
    ap = argparse.ArgumentParser(description='Render a saved Mixxer project in chunks, resumably.')
    ap.add_argument('blend')
    ap.add_argument('--out')
    ap.add_argument('--name')
    ap.add_argument('--start', type=int)
    ap.add_argument('--end', type=int)
    ap.add_argument('--chunk', type=int, default=240)
    ap.add_argument('--percent', type=int)
    ap.add_argument('--size')
    ap.add_argument('--samples', type=int)
    ap.add_argument('--app')
    ap.add_argument('--min-free-gb', type=float, default=10.0)
    ap.add_argument('--retries', type=int, default=1)
    ap.add_argument('--stall-minutes', type=float, default=60.0)
    ap.add_argument('--frames-only', action='store_true')
    ap.add_argument('--encode-only', action='store_true')
    ap.add_argument('--delete-frames', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    blend = os.path.abspath(os.path.expanduser(a.blend))
    if not os.path.isfile(blend):
        say('FAILED: no such project:', blend)
        return 1
    app = find_app(a.app)
    if app is None:
        say('FAILED: Mixxer.app not found (give --app /path/to/Mixxer.app)')
        return 1
    if a.chunk < 1:
        say('FAILED: --chunk is 1 or more')
        return 1
    import tempfile
    tmp = tempfile.mkdtemp(prefix='mixxer_render_')
    ans = os.path.join(tmp, 'probe.json')
    rc = run_mixxer(app, blend, 'probe', {'answer': ans}, tmp, os.path.join(tmp, 'probe.log'))
    if rc != 0 or not os.path.isfile(ans):
        say('FAILED: the project would not open (exit %s): see %s' % (rc, os.path.join(tmp, 'probe.log')))
        return 1
    with open(ans, encoding='utf-8') as fh:
        p = json.load(fh)
    name = a.name or os.path.splitext(os.path.basename(blend))[0]
    out = os.path.abspath(os.path.expanduser(a.out)) if a.out else (os.path.dirname(p['output']) or
                                                                 os.path.dirname(blend))
    try:
        os.makedirs(out, exist_ok=True)
    except OSError as e:
        if a.out:
            say('FAILED: cannot make %s (%s)' % (out, e))
            return 1
        alt = os.path.join(os.path.expanduser('~/Movies/Mixxer'), name)
        say('the project\'s output folder cannot be made on this Mac (%s): using %s' % (out, alt))
        out = alt
        os.makedirs(out, exist_ok=True)
    frames = os.path.join(out, name + '_frames')
    start = a.start if a.start is not None else p['start']
    end = a.end if a.end is not None else p['end']
    if end < start:
        say('FAILED: --end is before --start')
        return 1
    size = None
    if a.size:
        try:
            size = [int(x) for x in a.size.lower().split('x')]
            assert len(size) == 2 and min(size) > 0
        except (ValueError, AssertionError):
            say('FAILED: --size is WIDTHxHEIGHT, like 1920x1080')
            return 1
    pct = a.percent if a.percent is not None else (100 if size else p['percent'])
    w0, h0 = size or p['size']
    width, height = (w0 * pct) // 100, (h0 * pct) // 100
    explicit = bool(size) or pct != p['percent']        # (else the project's own size, exactly as it has it)
    if explicit:
        width, height = width - width % 2, height - height % 2       # (video wants even sizes)
    alpha = bool(p['transparent'])
    ext = EXTS.get((p.get('ffmpeg') or PRESET[alpha]).get('format'), '.mp4')
    video = os.path.join(out, name + ext)
    chunks = [(s, min(s + a.chunk - 1, end)) for s in range(start, end + 1, a.chunk)]
    total = end - start + 1
    rate = p['fps'] / p['fps_base']
    missing_audio = [s['path'] for s in p['sound'] if not s['there'] and not s['mute']]
    say('project %s | song %s | preset %s | frames %d to %d (%d, %.1f s) | %d x %d | %s | %d chunk%s of %d'
        % (os.path.basename(blend), p.get('song'), p.get('preset') or '-', start, end, total, total / rate, width,
           height, p['engine'], len(chunks), '' if len(chunks) == 1 else 's', a.chunk))
    say('into', out, '| video', os.path.basename(video), '| app', app)
    if not p.get('camera'):
        say('FAILED: the project has no camera')
        return 1
    if missing_audio:
        say('WARNING: audio the project plays is not where it says (the video will lack it):', missing_audio)
    if p.get('simulation'):
        say('this project has a simulation preset on (%s): if its smoke is not baked on this Mac yet, the first '
            'chunk bakes it first (minutes)' % p['simulation'])
    there = have(frames, start, end) if os.path.isdir(frames) else []
    if there:
        got = tuple(png_size(frame_path(frames, there[0])))
        if got != (width, height):
            say('FAILED: the frames in %s are %d x %d and this run asks for %d x %d: give another --name or --out '
                'for this size' % (frames, got[0], got[1], width, height))
            return 1
        if os.path.getmtime(blend) > os.path.getmtime(frame_path(frames, there[0])):
            say('NOTE: the project was saved after frames in %s were rendered: they are kept as they are (for a '
                'render of the project as it is now, give another --name or --out)' % frames)
    if a.dry_run:
        say('dry run: %d of %d frames are there already' % (len(there), total))
        return 0
    os.makedirs(frames, exist_ok=True)
    lock = os.path.join(out, name + '_render.lock')
    try:
        with open(lock, encoding='utf-8') as fh:
            other = int(fh.read().strip() or 0)
        os.kill(other, 0)
        say('FAILED: another render_song.py (process %d) is working on %s' % (other, video))
        return 1
    except (OSError, ValueError):
        pass
    with open(lock, 'w', encoding='utf-8') as fh:
        fh.write(str(os.getpid()))
    log = os.path.join(out, name + '_render.log')
    state_p = os.path.join(out, name + '_render.json')
    try:
        with open(state_p, encoding='utf-8') as fh:
            state = json.load(fh)
        assert isinstance(state.get('runs'), list)
    except (OSError, ValueError, AssertionError):
        state = {'runs': []}
    run = {'began': time.strftime('%Y-%m-%d %H:%M:%S'), 'asked': sys.argv[1:], 'chunks': []}
    state['runs'].append(run)
    state.update(project=blend, video=video, frames=frames, start=start, end=end, size=[width, height], probe=p)

    def save():
        with open(state_p + '.tmp', 'w', encoding='utf-8') as fh:
            json.dump(state, fh, indent=1)
        os.replace(state_p + '.tmp', state_p)

    try:
        return work(a, app, blend, p, out, name, frames, start, end, width, height, explicit, chunks, video, log,
                    tmp, run, save, rate)
    except KeyboardInterrupt:
        say('STOPPED by you. Run the same command again to carry on.')
        run['stopped'] = True
        return 130
    finally:
        run['ended'] = time.strftime('%Y-%m-%d %H:%M:%S')
        save()
        try:
            os.remove(lock)
        except OSError:
            pass
        shutil.rmtree(tmp, ignore_errors=True)


def work(a, app, blend, p, out, name, frames, start, end, width, height, explicit, chunks, video, log, tmp, run,
         save, rate):
    total = end - start + 1
    # ---- the frames
    if not a.encode_only:
        per = []
        for i, (ca, cb) in enumerate(chunks):
            n = cb - ca + 1
            got = len(have(frames, ca, cb))
            if got == n:
                run['chunks'].append({'frames': [ca, cb], 'already': True})
                continue
            ok = False
            for attempt in range(1 + max(0, a.retries)):
                for f in range(ca, cb + 1):             # half a file from a render that was stopped: again
                    fp = frame_path(frames, f)
                    if os.path.exists(fp) and not good_png(fp):
                        os.remove(fp)
                free = shutil.disk_usage(out).free / 1e9
                if free < a.min_free_gb:
                    say('STOPPED: %.1f GB free on the disk of %s (under --min-free-gb %.0f). Make room and run it '
                        'again.' % (free, out, a.min_free_gb))
                    return 1
                t = time.time()
                before = len(have(frames, ca, cb))
                rc = run_mixxer(app, blend, 'frames',
                                {'frames': frames, 'a': ca, 'b': cb, 'samples': a.samples,
                                 'size': [width, height] if explicit else None},
                                tmp, log, template=True, stall=a.stall_minutes * 60.0,
                                watch=lambda: len([f for f in range(ca, cb + 1)
                                                   if os.path.exists(frame_path(frames, f))]))
                secs = time.time() - t
                got2 = len(have(frames, ca, cb))
                run['chunks'].append({'frames': [ca, cb], 'seconds': round(secs, 1), 'exit': rc,
                                      'rendered': got2 - before, 'attempt': attempt + 1})
                save()
                if got2 == n:
                    ok = True
                    per.append(secs / max(1, got2 - before))
                    break
                why = 'wrote nothing for %.0f minutes and was stopped' % a.stall_minutes if rc == -9 else \
                    'exit %s' % rc
                say('chunk %d (frames %d to %d) gave %d of %d frames (%s)%s' % (
                    i + 1, ca, cb, got2, n, why, ': trying it again' if attempt < a.retries else ''))
            if not ok:
                say('FAILED at chunk %d. What Mixxer said is at the end of %s. Run the same command again to carry '
                    'on from there.' % (i + 1, log))
                return 1
            left = sum(c[1] - c[0] + 1 for c in chunks[i + 1:])
            mb = sum(os.path.getsize(frame_path(frames, f)) for f in range(ca, cb + 1)) / n / 1e6
            say('chunk %d/%d: frames %d to %d in %.0f s (%.2f s a frame, %.1f MB a frame) | about %.0f min and '
                '%.1f GB to go' % (i + 1, len(chunks), ca, cb, secs, per[-1], mb,
                                   left * (sum(per) / len(per)) / 60.0, left * mb / 1e3))
        say('frames: all %d are there' % total)
    if a.frames_only:
        return 0
    names = ['f_%04d.png' % f for f in range(start, end + 1)]
    lack = [n for n in names if not good_png(os.path.join(frames, n))]
    if lack:
        say('FAILED: %d frames are missing (the first: %s): render them first' % (len(lack), lack[0]))
        return 1
    width, height = png_size(os.path.join(frames, names[0]))
    # ---- frames and the song together, in the project itself
    plays = [x for x in p['sound'] if not x['mute']]
    codec = (p.get('ffmpeg') or PRESET[bool(p['transparent'])]).get('audio_codec')
    sound = bool(plays) and codec != 'NONE' and any(x['there'] for x in plays)
    if codec == 'NONE':
        say('the project\'s output has no audio codec: a silent video, as the project says')
    elif not plays:
        say('the project plays no sound: a silent video')
    elif not sound:
        say('WARNING: none of the audio the project plays is on this Mac: a silent video')
    part = os.path.join(out, name + '.part' + os.path.splitext(video)[1])
    if os.path.exists(part):
        os.remove(part)
    t = time.time()
    rc = run_mixxer(app, blend, 'encode', {'frames': frames, 'names': names, 'start': start, 'end': end,
                                           'width': width, 'height': height, 'video': part}, tmp, log)
    info = movie_info(part) if os.path.isfile(part) else {'picture': False, 'sound': False, 'seconds': None}
    want = len(names) / rate
    if os.path.splitext(video)[1] in ('.mp4', '.mov'):
        ok = rc == 0 and info['picture'] and (info['sound'] or not sound) and info['seconds'] is not None and \
            abs(info['seconds'] - want) < max(0.5, 2.0 / rate)
    else:                                           # (another container: only that it was written)
        ok = rc == 0 and os.path.isfile(part) and os.path.getsize(part) > 10000
        info = {'picture': ok, 'sound': sound, 'seconds': want}
    run.update(encoded=bool(ok), encode_seconds=round(time.time() - t, 1), sound=sound, video_says=info,
               video_bytes=os.path.getsize(part) if os.path.isfile(part) else 0)
    if not ok:
        say('FAILED: the video was not written properly (exit %s; it says: picture %s, sound %s, %s s where %.2f s '
            'were wanted). The log: %s' % (rc, info['picture'], info['sound'], info['seconds'], want, log))
        return 1
    if os.path.exists(video):                       # (the video from the run before: kept under another name)
        os.replace(video, os.path.splitext(video)[0] + '.before' + os.path.splitext(video)[1])
    os.replace(part, video)
    say('DONE %s (%.1f MB, %d frames, %.2f s, %d x %d, %s) put together in %.0f s'
        % (video, os.path.getsize(video) / 1e6, len(names), info['seconds'], width, height,
           'with the song' if sound else 'silent', time.time() - t))
    if a.delete_frames:
        shutil.rmtree(frames, ignore_errors=True)
        say('the frames are removed')
    return 0


if INNER:
    try:
        _inner()
    except Exception:
        import traceback
        traceback.print_exc()
        sys.stdout.flush()
        os._exit(1)             # (sys.exit from --python does not always set Blender's exit code)
elif __name__ == '__main__':
    sys.exit(main())
