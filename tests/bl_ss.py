"""Background test: a StemSync scene in Mixxer's Studio (ssbridge.py).

Blender -b --factory-startup <SS_Wraith.blend> --python bl_ss.py -- <src> <out_dir>
(the scene from bl_ss_make.py; ss_truth.npz next to it holds its channels). Never saves the file.
"""
import json
import os
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, OUT = argv[0], argv[1]
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

os.makedirs(OUT, exist_ok=True)
CACHE = os.path.join(OUT, 'cache')
TRUTH = dict(np.load(os.path.join(os.path.dirname(bpy.data.filepath), 'ss_truth.npz')))
res = {'errors': [], 'checks': {}}


def log(*a):
    print('MXSS', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def wait_jobs(timeout=900):
    from mixxer import jobs
    t = time.time()
    while jobs.JOBS and time.time() - t < timeout:
        jobs._poll()
        time.sleep(0.25)
    return time.time() - t


def run_fx(sc, timeout=600):
    from mixxer import fx
    dsr = fx.desired(sc)
    sig = fx.signature(dsr)
    if fx.is_original(dsr):
        fx.apply_original(sc, sig)
        return
    assert fx.launch(sc, dsr, sig), 'fx launch failed'
    fx.JOB['proc'].wait(timeout=timeout)
    while fx._poll() is not None:
        time.sleep(0.05)


def curve(name):
    from mixxer import ssbridge
    fc = ssbridge.channel_curves().get(name)
    if fc is None:
        return None
    n = len(TRUTH['kick'])
    return ssbridge._sample(fc, np.arange(n, dtype=np.float64) + 1)


def evaluated(fn):
    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    return fn(dg)


def emission(dg):
    m = bpy.data.materials['SS_Emit'].evaluated_get(dg)
    return float(m.node_tree.nodes['Emission'].inputs[1].default_value)


try:
    import mixxer
    mixxer.register()
    from mixxer import fx, logicui, ssbridge, studio, transport, vfx, vfxpresets
    sc = bpy.context.scene
    ac = bpy.data.objects['AUDIO_CTRL']
    # ------------------------------------------------------------------ before
    check('a StemSync scene: Mixxer sees it', ssbridge.is_stemsync_scene(sc) and not ssbridge.connected(sc))
    files, missing = ssbridge.find_audio(sc)
    check('... and finds its audio (its sound strips)', len(files) == 5 and not missing,
          [os.path.basename(f) for f in files], missing)
    before = {'fps': (sc.render.fps, sc.render.fps_base), 'range': (sc.frame_start, sc.frame_end),
              'camera': sc.camera.name, 'path': sc.render.filepath, 'engine': sc.render.engine,
              'objects': {o.name for o in bpy.data.objects}, 'kick_gain': float(ac['kick_gain'])}
    kick_f = int(np.argmax(TRUTH['kick'][300:]) + 300) + 1                   # a frame on a kick
    sc.frame_set(kick_f)
    em0 = evaluated(emission)
    check('(the link works: emission = 0.5 + 20 x kick x 1.3)', abs(em0 - (0.5 + 20 * TRUTH['kick'][kick_f - 1] * 1.3))
          < 1e-3, round(em0, 3))
    # ------------------------------------------------------------------ connect
    sc.mixxer.cache_dir = CACHE
    r = ssbridge.start(bpy.context)
    secs = wait_jobs()
    log('connect', r, '%.1fs' % secs, '|', sc.mixxer.status, '| error', sc.mixxer.error)
    check('Open in the Studio: analysed and connected', ssbridge.connected(sc) and sc.get('mixxer_song') and
          not sc.mixxer.error, sc.mixxer.status)
    check('its fps, frame range, camera, render settings stay', before['fps'] == (sc.render.fps, sc.render.fps_base)
          and before['range'] == (sc.frame_start, sc.frame_end) and sc.camera.name == before['camera'] and
          sc.render.filepath == before['path'] and sc.render.engine == before['engine'],
          (sc.render.fps, sc.frame_start, sc.frame_end, sc.camera.name, sc.render.filepath))
    new = {o.name for o in bpy.data.objects} - before['objects']
    check('no stage, Look or camera of Mixxer\'s: only its data objects', new <= {'MX_DATA_Chan', 'MX_DATA_Spec',
          'MX_DATA_Wave', 'MX_SS_Orig'}, sorted(new))
    ss_names = sorted(TRUTH)
    err = {nm: float(np.abs(curve(nm) - TRUTH[nm]).max()) for nm in ss_names}
    check('StemSync\'s channels are exactly as they were', max(err.values()) < 1e-5, max(err.values()))
    check('... and its gains (kick 1.3)', abs(float(ac['kick_gain']) - 1.3) < 1e-6)
    check('... they are the Studio\'s originals (MX_DATA_Chan)', sorted(ac.get('mx_ss_channels', [])) == ss_names)
    added = [n for n in ('drop', 'build', 'energy') if n in ssbridge.channel_curves()]
    check('Mixxer adds only what StemSync doesn\'t have (drop, build, energy ...)', len(added) == 3, added)
    seq = sc.sequence_editor
    own = [s for s in seq.strips if s.type == 'SOUND' and not s.get('mixxer')]
    mine = [s for s in seq.strips if s.get('mixxer')]
    check('the scene\'s own strips go quiet, Mixxer\'s play the song', own and all(s.mute for s in own) and mine,
          [(s.name, s.mute) for s in own], [s.name for s in mine])
    drums = logicui.channels_of(sc, 'drums')
    other = logicui.channels_of(sc, 'other')
    check('the Mixer\'s sends: StemSync\'s channels on their tracks', {'kick', 'snare', 'hats'} <= set(drums) and
          {'synth', 'synth_hit'} <= set(other), drums, other)
    lk = ssbridge.links(max_age=0)
    check('the Inspector\'s links: what each channel drives, with Base / Amount', len(lk) == 3 and
          all(x['base'] and x['amount'] for x in lk), [(x['id'].name, x['channel']) for x in lk])
    # ------------------------------------------------------------------ the Mixer adjusts them
    sc.frame_set(kick_f)
    logicui.set_gain('kick', 2.0)
    em = evaluated(emission)
    check('a send (gain) drives the scene: kick 2.0', abs(em - (0.5 + 20 * TRUTH['kick'][kick_f - 1] * 2.0)) < 1e-3,
          round(em, 3))
    logicui.set_gain('kick', 1.3)
    by = {fx.lane_of(s): s for s in mine}
    studio.set_monitor(sc, 'STEMS')
    studio.toggle_mute(sc, by['drums'].name)
    fx.mute_viz_now(sc, fx.desired(sc))
    sc.frame_set(kick_f)
    em_m = evaluated(emission)
    kc = curve('kick')
    check('mute Drums: its channels go quiet in the scene (emission at its base)', abs(em_m - 0.5) < 1e-3 and
          float(np.abs(kc).max()) == 0.0, round(em_m, 3))
    studio.toggle_mute(sc, by['drums'].name)
    fx.mute_viz_now(sc, fx.desired(sc))
    check('... un-mute: StemSync\'s own curve again, exactly', float(np.abs(curve('kick') - TRUTH['kick']).max())
          < 1e-5)
    # ------------------------------------------------------------------ Audio FX
    rng = np.random.default_rng(3)
    x, y = rng.random(500).astype(np.float32), rng.random(500).astype(np.float32)
    check('(follow: unchanged sound gives StemSync\'s curve exactly)', np.array_equal(fx.ss_follow_curve(x, y, y), x))
    hit = np.zeros(60, np.float32)
    hit[20:26] = [1.0, 0.7, 0.5, 0.35, 0.25, 0.15]
    early = np.roll(hit, -1)
    f0 = fx.ss_follow_curve(early * 0.8, np.zeros(60, np.float32), hit)
    f1 = fx.ss_follow_curve(early * 0.8, hit * 0.5, hit)
    f2 = fx.ss_follow_curve(np.zeros(60, np.float32), hit, np.zeros(60, np.float32))
    check('(follow: a hit removed goes, even a frame off; halved halves; a new hit comes in)',
          f0.max() < 0.05 and abs(f1.max() - 0.4) < 0.02 and abs(f2.max() - 1.0) < 1e-6,
          round(float(f0.max()), 3), round(float(f1.max()), 3), round(float(f2.max()), 3))
    RAW = {}
    _follow = fx._ss_follow

    def _cap(scene, arrays):
        RAW.clear()
        RAW.update(arrays)
        return _follow(scene, arrays)
    fx._ss_follow = _cap
    it = fx.add('drums', 'autofilter')
    from mixxer.engine import fxdefs
    fx.set_value(it['id'], 'mod', 4, fxdefs.param('autofilter', 'mod'))                 # Off
    fx.set_value(it['id'], 'cutoff', 250.0, fxdefs.param('autofilter', 'cutoff'))
    run_fx(sc)
    h = curve('hats')
    k = curve('kick')
    mo = fx._mixxer_originals(sc)
    log('mixxer hats: original max %.3f, processed max %.3f; keys %s' % (
        float(mo['ch_hats'].max()), float(np.asarray(RAW.get('ch_hats', [0])).max()), sorted(RAW)[:12]))
    check('Audio FX: a low-pass on the drums takes the hats out of the scene', float(h.max()) <
          0.5 * float(TRUTH['hats'].max()), round(float(h.max()), 3), round(float(TRUTH['hats'].max()), 3))
    cc = float(np.corrcoef(k, TRUTH['kick'])[0, 1])
    check('... the kick keeps StemSync\'s shape (curve + the change Mixxer measured)', cc > 0.8, round(cc, 3))
    fx.remove(it['id'])
    run_fx(sc)
    check('... effect removed: StemSync\'s hats exactly', float(np.abs(curve('hats') - TRUTH['hats']).max()) < 1e-5)
    # ------------------------------------------------------------------ Visual FX
    made = vfxpresets.apply('GLITCH')
    vfx.sync(sc)
    nt = vfx.comp_tree(sc)
    mxv = [n for n in nt.nodes if n.name.startswith('MXV ')] if nt else []
    check('Visual FX: a compositor of its own (pass-through) with the effects', nt is not None and
          nt.name.startswith('COMP_StemSync') and len(mxv) == len(made) and not nt.nodes.get('MX Bloom'),
          nt.name if nt else None, len(mxv))
    sc.render.resolution_percentage = 10
    sc.eevee.taa_render_samples = 2
    sc.render.filepath = os.path.join(OUT, 'vfx_still')
    bpy.ops.render.render(write_still=True)
    check('... and it renders', os.path.exists(os.path.join(OUT, 'vfx_still.png')))
    sc.render.filepath = before['path']
    vfxpresets.clear()
    vfx.sync(sc)
    # ------------------------------------------------------------------ an older file's DreamSequence camera (removed)
    # in a StemSync scene: it had started from the scene's camera and taken its cut marker; both go back
    from mixxer import legacy
    m_user = sc.timeline_markers.new('cut', frame=200)
    m_user.camera = bpy.data.objects['SS_Cam']
    dcam = bpy.data.objects.new('CAM_MX_Dream', bpy.data.cameras.new('CAM_MX_Dream'))
    sc.collection.objects.link(dcam)
    sc['mixxer_dream'] = {'enabled': 1}
    sc['mx_dream_rig'] = 'SS_Cam'
    sc['mx_dream_saved'] = json.dumps({'cut@200': 'SS_Cam'})
    sc['mx_dream_markers'] = []
    m_user.camera = dcam
    sc.camera = dcam
    legacy.clean()
    check('an older file\'s DreamSequence camera in a StemSync scene: removed, the scene\'s camera and its own cut '
          'marker back', sc.camera is not None and sc.camera.name == 'SS_Cam' and m_user.camera is not None and
          m_user.camera.name == 'SS_Cam' and bpy.data.objects.get('CAM_MX_Dream') is None and
          not [k for k in sc.keys() if 'dream' in k], sc.camera and sc.camera.name)
    # ------------------------------------------------------------------ a re-analysis keeps StemSync's curves
    studio.toggle_mute(sc, by['drums'].name)            # muted while the song is analysed again
    fx.mute_viz_now(sc, fx.desired(sc))
    from mixxer import ops
    ops.start_import(bpy.context, json.loads(sc['mixxer_inputs']))
    wait_jobs()
    studio.toggle_mute(sc, sc.sequence_editor.strips[by['drums'].name].name if by['drums'].name in
                       sc.sequence_editor.strips else [s for s in sc.sequence_editor.strips
                                                       if s.get('mixxer') == 'DRUMS'][0].name)
    fx.mute_viz_now(sc, fx.desired(sc))
    err = max(float(np.abs(curve(nm) - TRUTH[nm]).max()) for nm in ss_names)
    check('re-analysed (while Drums was muted), then un-muted: StemSync\'s curves exactly', err < 1e-5, err)
except Exception:
    tb = traceback.format_exc()
    log('ERROR', tb)
    res['errors'].append(('main', tb))
fails = [k for k, v in res['checks'].items() if not v]
json.dump(res, open(os.path.join(OUT, 'result.json'), 'w'), indent=1, default=str)
log('RESULT', 'PASS' if not fails and not res['errors'] else 'FAIL', fails, len(res['errors']))
