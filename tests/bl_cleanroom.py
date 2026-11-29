"""A clean Mac, as far as Mixxer can tell: the built app with HOME pointed at an empty folder, so there is no
runtime folder, no settings folder and no song cache - only what is inside Mixxer.app. Run it through the app's own
launcher, which then makes the settings folder under that HOME and copies the app's default preferences:

    env -u BLENDER_USER_RESOURCES HOME=<empty dir> "<Mixxer Test.app>/Contents/MacOS/Mixxer" -b \
        --python tests/bl_cleanroom.py -- <out_dir> <empty dir> <song>

Checks: the default preferences were copied and loaded; Mixxer is the app's own copy; the stem splitter and Beat
This! run from the app's packed runtime (the weights linked into the empty HOME, nothing written into the app);
a full import of the song splits it into stems on the GPU and tracks its beats; every preset and every Look builds
with no file outside the app, the song and the empty HOME; a few frames render; the Cycles GPU list picks up a GPU
that is not in the preferences (another Mac's); and no file of the app changed. Writes <out_dir>/cleanroom.json."""
import importlib.util
import json
import os
import sys
import tempfile
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
OUT, HOME, SONG = argv[0], os.path.realpath(argv[1]), argv[2]
os.makedirs(OUT, exist_ok=True)
import bpy  # noqa: E402

RES = {'checks': [], 'notes': {}}


def log(*a):
    print('MXCLEAN', *a, flush=True)


def check(name, ok, info=''):
    RES['checks'].append([name, bool(ok), str(info)[:400]])
    log('OK  ' if ok else 'FAIL', name, info if not ok or info else '')
    return ok


def snapshot(roots):
    snap = {}
    for r in roots:
        for root, dirs, files in os.walk(r):
            for f in files:
                p = os.path.join(root, f)
                try:
                    st = os.lstat(p)
                    snap[p] = (st.st_size, int(st.st_mtime))
                except OSError:
                    pass
            for d in dirs:
                snap[os.path.join(root, d) + '/'] = (0, 0)
    return snap


t_start = time.time()
try:
    # ---------------------------------------------------------------- the empty HOME and the default preferences
    check('HOME is the empty folder', os.path.realpath(os.path.expanduser('~')) == HOME, os.path.expanduser('~'))
    cfg = bpy.utils.user_resource('CONFIG')
    check('settings folder made under it', os.path.realpath(cfg).startswith(HOME) and 'Mixxer' in cfg, cfg)
    check('default preferences copied', os.path.exists(os.path.join(cfg, 'userpref.blend')))
    p = bpy.context.preferences
    check('no splash (the app\'s preferences were loaded)', p.view.show_splash is False)
    cyc = p.addons['cycles'].preferences
    check('Cycles set to the Metal GPU', cyc.compute_device_type == 'METAL', cyc.compute_device_type)
    check('undo steps 48', p.edit.undo_steps == 48, p.edit.undo_steps)

    # ---------------------------------------------------------------- Mixxer is the app's own copy
    scripts = bpy.utils.system_resource('SCRIPTS')
    tpl = os.path.join(scripts, 'startup', 'bl_app_templates_system', 'Mixxer')
    src = os.path.join(tpl, 'src')
    app = scripts.split('/Contents/')[0]
    RES['notes']['app'] = app
    check('template in the app', os.path.isdir(os.path.join(src, 'mixxer')), src)
    runtime_dir = os.path.join(app, 'Contents', 'Resources', 'mixxer_runtime')
    roots = [runtime_dir, tpl]
    before = snapshot(roots)
    RES['notes']['files_in_app_checked'] = len(before)
    sys.path.insert(0, src)
    import mixxer
    from mixxer import paths
    check('mixxer imported from the app', os.path.realpath(mixxer.__file__).startswith(os.path.realpath(app)),
          mixxer.__file__)
    check('packed runtime found', paths.BUNDLED and os.path.realpath(paths.BUNDLED) == os.path.realpath(runtime_dir),
          paths.BUNDLED)
    check('stem splitter from the app', paths.splitter_installed() and paths.splitter_bundled(), paths.SITE)
    check('Beat This! from the app', paths.beat_this_installed() and paths.beats_bundled(), paths.SITE_BEATS)
    check('torch_home is under the empty HOME', os.path.realpath(paths.TORCH_HOME).startswith(HOME), paths.TORCH_HOME)
    mp = paths.models_present()
    check('Demucs weights packed', all(mp.values()), mp)
    try:
        man = json.load(open(os.path.join(runtime_dir, 'manifest.json')))
        RES['notes']['manifest'] = man
        check('manifest', man.get('torch') and set(man.get('folders', {})) == {'site', 'site_beats', 'torch_home'},
              man.get('torch'))
    except Exception as e:
        check('manifest', False, e)

    # ---------------------------------------------------------------- another Mac's GPU
    try:
        import _cycles
        spec = importlib.util.spec_from_file_location('mx_template', os.path.join(tpl, '__init__.py'))
        tm = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tm)
        real = [d[2] for d in _cycles.available_devices('METAL')]
        for d in cyc.devices:          # the preferences as made on another Mac: its GPU, not this one
            if d.type == 'METAL':
                d.id = 'METAL_Another Mac GPU'
                d.name = 'Another Mac GPU'
        tm._gpu_setup()
        used = [d.id for d in cyc.devices if d.type == 'METAL' and d.use]
        check('a new GPU is picked up and switched on', any(i in real for i in used), (real, used))
    except Exception as e:
        check('a new GPU is picked up and switched on', False, repr(e))

    # ---------------------------------------------------------------- register, then a full import
    mixxer.register()
    sc = bpy.context.scene
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    lk = os.path.join(paths.TORCH_HOME, 'hub', 'checkpoints')
    links = sorted(os.listdir(lk)) if os.path.isdir(lk) else []
    check('weights linked into the empty HOME', len(links) >= 2 and all(
        os.path.islink(os.path.join(lk, f)) and os.path.realpath(os.path.join(lk, f)).startswith(
            os.path.realpath(runtime_dir)) for f in links), links)
    st = sc.mixxer
    from mixxer import jobs, ops

    class Ctx:
        pass
    c = Ctx()
    c.scene = sc
    t0 = time.time()
    r = ops.start_import(c, [SONG], separate=True, report=lambda t, m: log('REPORT', t, m))
    log('import started', r, st.status)
    last = ''
    while jobs.JOBS and time.time() - t0 < 900:
        jobs._poll()
        if st.status != last:
            log('%5.1fs %3d%% %s' % (time.time() - t0, 100 * st.progress, st.status))
            last = st.status
        time.sleep(0.25)
    jobs._poll()
    RES['notes']['import_secs'] = round(time.time() - t0, 1)
    check('import finished without an error', not st.error and not jobs.JOBS, st.error or st.status)
    sd = sc.get('mixxer_song_dir') or ''
    if not sd:
        for k in sc.keys():
            if 'song_dir' in k:
                sd = sc[k]
    info = {}
    try:
        cand = [os.path.join(dp, 'analysis.json') for dp, _, fs in os.walk(os.path.join(HOME, 'Music', 'Mixxer'))
                if 'analysis.json' in fs]
        info = json.load(open(cand[0])) if cand else {}
        RES['notes']['song_dir'] = os.path.dirname(cand[0]) if cand else None
    except Exception as e:
        log('analysis.json', e)
    sep = info.get('separation') or {}
    check('song cache under the empty HOME (~/Music/Mixxer)', bool(info), RES['notes'].get('song_dir'))
    check('split into stems by Demucs', sep.get('model') == 'htdemucs', sep)
    check('Demucs ran on the GPU', sep.get('device') == 'mps', sep.get('device'))
    check('Beat This! tracked the beats', bool(info.get('beat_this')), list((info.get('beat_this') or {}).keys()))
    check('stems loaded', len(info.get('sources') or []) >= 4, [s.get('role') if isinstance(s, dict) else s
                                                              for s in info.get('sources') or []][:8])

    # ---------------------------------------------------------------- every preset and Look: nothing from outside
    from mixxer import defaults
    from mixxer.viz import layers
    allowed = [os.path.realpath(app), HOME, '/System/Library/Fonts', os.path.realpath(SONG)]
    # (v40: Blender's own temp folder - a particle system's point cache in an unsaved file is named there,
    # blendcache_, whether or not it ever writes: Melt's liquid has one. Nothing is read from it.)
    allowed += [os.path.realpath(d) for d in {tempfile.gettempdir(), bpy.app.tempdir} if d]

    def outside():
        bad = []
        for fp in bpy.utils.blend_paths(absolute=True, packed=False, local=False):
            rp = os.path.realpath(bpy.path.abspath(fp)) if fp else ''
            if rp and not any(rp == a or rp.startswith(a.rstrip('/') + '/') for a in allowed):
                bad.append(fp)
        return bad
    f0 = sc.frame_current
    errs, ext = {}, {}
    t1 = time.time()
    for k in list(defaults.PRESETS):
        try:
            defaults.apply(k, sc)
            sc.frame_set(f0 + 3)
        except Exception as e:
            errs['preset ' + k] = repr(e)[:200]
        b = outside()
        if b:
            ext['preset ' + k] = b[:3]
    RES['notes']['presets_secs'] = round(time.time() - t1, 1)
    t1 = time.time()
    for k in [k for _, ks in layers.LOOK_GROUPS for k in ks]:
        try:
            layers.apply_look(k)
            sc.frame_set(f0 + 3)
        except Exception as e:
            errs['look ' + k] = repr(e)[:200]
        b = outside()
        if b:
            ext['look ' + k] = b[:3]
    RES['notes']['looks_secs'] = round(time.time() - t1, 1)
    check('every preset and Look builds (%d + %d)' % (len(defaults.PRESETS),
                                                     sum(len(ks) for _, ks in layers.LOOK_GROUPS)), not errs, errs)
    check('no file from outside the app, the song and HOME', not ext, ext)
    # (v31: the gallery's thumbnails come with the app)
    try:
        from mixxer import gallery
        app_thumbs = os.path.realpath(gallery.THUMBS).startswith(os.path.realpath(app))
        tp = [k for k in defaults.PRESETS if gallery.has_thumb('presets', k)]
        tl = list(dict.fromkeys(k for _t, ks in layers.LOOK_GROUPS for k in ks if gallery.has_thumb('looks', k)))
        check('the gallery\'s thumbnails are in the app (%d presets, %d Looks)' % (len(tp), len(tl)),
              app_thumbs and len(tp) == len(defaults.PRESETS) and len(tl) >= 70, gallery.THUMBS)
    except Exception as e:
        check('the gallery\'s thumbnails are in the app', False, repr(e))

    # ---------------------------------------------------------------- a few frames
    import numpy as np
    sc.render.engine = 'BLENDER_EEVEE'
    try:                               # (Mixxer's output is a movie: stills need an image format)
        sc.render.image_settings.media_type = 'IMAGE'
    except Exception:
        pass
    sc.render.image_settings.file_format = 'PNG'
    sc.render.resolution_percentage = 25
    sc.eevee.taa_render_samples = 8
    means = {}
    for k in ('DK_DATABLOOM', 'DK_HUDTUNNEL', list(defaults.PRESETS)[0]):
        if k not in defaults.PRESETS:
            continue
        try:
            defaults.apply(k, sc)
            sc.frame_set(f0 + 12)
            sc.render.filepath = os.path.join(OUT, 'clean_%s.png' % k)
            bpy.ops.render.render(write_still=True)
            im = bpy.data.images.load(sc.render.filepath)
            px = np.empty(im.size[0] * im.size[1] * 4, np.float32)
            im.pixels.foreach_get(px)
            means[k] = round(float(px.reshape(-1, 4)[:, :3].mean()), 4)
            bpy.data.images.remove(im)
        except Exception as e:
            means[k] = repr(e)[:120]
    check('frames render (not black)', all(isinstance(v, float) and v > 0.005 for v in means.values()), means)

    # ---------------------------------------------------------------- the app is as it was
    after = snapshot(roots)
    added = sorted(set(after) - set(before))
    changed = sorted(p for p in before if p in after and after[p] != before[p])
    gone = sorted(set(before) - set(after))
    check('nothing written into the app', not (added or changed or gone),
          {'added': added[:5], 'changed': changed[:5], 'gone': gone[:5], 'n': (len(added), len(changed), len(gone))})
except Exception:
    traceback.print_exc()
    check('ran to the end', False, traceback.format_exc()[-600:])

RES['secs'] = round(time.time() - t_start, 1)
n_ok = sum(1 for _, ok, _ in RES['checks'] if ok)
RES['summary'] = '%d/%d' % (n_ok, len(RES['checks']))
json.dump(RES, open(os.path.join(OUT, 'cleanroom.json'), 'w'), indent=1)
log('CLEAN_DONE', RES['summary'], 'in %.0f s' % RES['secs'])
