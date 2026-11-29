"""Background test for the song folder (Track Stack) and the audio tracks you drop into the Studio.

Blender -b --factory-startup --python bl_tracks.py -- <src> <analysis_dir> <out_dir>
The analysis folder is copied into out_dir first (dropped files are copied into its 'Audio Files').
"""
import json
import os
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files'))
res = {'errors': [], 'checks': {}}


def log(*a):
    print('MXTRK', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def run_fx(sc, timeout=600):
    from mixxer import fx
    dsr = fx.desired(sc)
    sig = fx.signature(dsr)
    if fx.is_original(dsr):
        fx.apply_original(sc, sig)
        return dsr
    t = time.time()
    assert fx.launch(sc, dsr, sig), 'launch failed'
    fx.JOB['proc'].wait(timeout=timeout)
    while fx._poll() is not None:
        time.sleep(0.05)
    log('job', '%.2fs' % (time.time() - t), fx.STATUS)
    return dsr


def attr(name):
    for nm in ('MX_DATA_Spec', 'MX_DATA_Wave', 'MX_DATA_Chan'):
        o = bpy.data.objects.get(nm)
        if o is not None and o.data.attributes.get(name) is not None:
            a = o.data.attributes[name]
            v = np.empty(len(o.data.vertices), np.float32)
            a.data.foreach_get('value', v)
            return v
    return None


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, fx, logicui, studio, tracks, transport
    from mixxer.engine import audio_io
    from mixxer.viz import groups, layers, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    layers.apply_look('RIBBONS')
    fps = info['fps']
    from mixxer import audioview as av
    D = av.song_data(sc)
    log('song', info['name'], 'lanes', D.lanes, 'dur', round(info['duration'], 2))
    # ---------------------------------------------------------------- the folder
    CAMS = ('cams', 'camgroup', 'camline', 'lights', 'lightline')   # v16: the Cameras track (and its lines) on top;
    rows_all = logicui.track_rows(sc, D)                             # v19: the Lights track under them
    check('the Cameras track is the first row, the Lights track under it (a new song: no lines yet)',
          [r[0] for r in rows_all if r[0] in CAMS] == ['cams', 'lights'] and rows_all[0][0] == 'cams' and
          rows_all[1][0] == 'lights', [r[:2] for r in rows_all])
    rows = [r for r in rows_all if r[0] not in CAMS]
    check('rows: folder first, the song inside, then SFX', rows[0][0] == 'folder' and
          [r[1] for r in rows[1:1 + len(D.lanes)]] == list(D.lanes) and rows[1 + len(D.lanes)][0] == 'sfx',
          [r[:2] for r in rows])
    tracks.set_folder_open(sc, False)
    rows2 = [r for r in logicui.track_rows(sc, D) if r[0] not in CAMS]
    check('closed folder hides its tracks (numbers keep counting)', [r[0] for r in rows2] == ['folder', 'sfx'] and
          rows2[1][2] == len(D.lanes) + 2, rows2)
    tracks.set_folder_open(sc, True)
    # ---------------------------------------------------------------- a dropped sound
    sr = 22050
    L = int(0.3 * sr)
    rng = np.random.default_rng(1)
    clap = 0.9 * rng.standard_normal(L) * np.exp(-np.arange(L) / (0.04 * sr))
    src_dir = os.path.join(OUT, 'drops')
    os.makedirs(src_dir, exist_ok=True)
    clap_p = os.path.join(src_dir, 'Clap One.wav')
    audio_io.write_wav(clap_p, np.stack([clap, clap], 1).astype(np.float32), sr)
    tone_p = os.path.join(src_dir, 'Tone.wav')
    tt = np.arange(int(1.5 * 44100)) / 44100
    audio_io.write_wav(tone_p, np.stack([0.4 * np.sin(2 * np.pi * 660 * tt)] * 2, 1).astype(np.float32), 44100)
    t_drop = 10.13
    r = bpy.ops.mixxer.drop_sounds('EXEC_DEFAULT', filepath=clap_p, time=t_drop)
    ut = tracks.user_tracks(sc)
    check('drop -> a new audio track', r == {'FINISHED'} and len(ut) == 1 and ut[0]['name'] == 'Clap One', r, ut)
    key = ut[0]['key'] if ut else 'aud1'
    regs = tracks.regions(sc, key)
    a, b = tracks.region_time(sc, regs[0]) if regs else (None, None)
    snapped = tracks.snap_beat(sc, t_drop)
    check('region on the beat where it was dropped', regs and abs(a - snapped) < 1.01 / fps, a, snapped)
    dst = tracks.strip_path(regs[0]) if regs else ''
    check('file copied into the song folder', dst.startswith(os.path.join(AD, tracks.AUDIO_DIR)) and
          os.path.exists(dst), dst)
    prim = tracks.primary(sc, key)
    check('the track is a strip Mixxer knows (M / S / fader)', prim is not None and av._strips(sc).get(key) == prim)
    rows = logicui.track_rows(sc, D)
    check('the audio track is a row under the SFX track', rows[-1][:2] == ('aud', key), rows[-1])
    # a second region on the same track, then the tone on a new track
    bpy.ops.mixxer.drop_sounds('EXEC_DEFAULT', filepath=clap_p, time=20.0, track=key)
    bpy.ops.mixxer.drop_sounds('EXEC_DEFAULT', filepath=tone_p, time=30.0)
    regs = tracks.regions(sc, key)
    ut = tracks.user_tracks(sc)
    check('second region on the same track, a new track for the tone', len(regs) == 2 and len(ut) == 2,
          [s.name for s in regs], ut)
    check('same file dropped twice: copied once', len(os.listdir(os.path.join(AD, tracks.AUDIO_DIR))) == 2,
          os.listdir(os.path.join(AD, tracks.AUDIO_DIR)))
    sec = [s for s in regs if not s.get('mixxer')][0]
    prim.volume = 0.5
    sc.frame_set(sc.frame_current)
    bpy.context.view_layer.update()
    check('the other regions follow the fader', abs(sec.volume - 0.5) < 1e-4, sec.volume)
    prim.volume = 1.0
    studio.toggle_mute(sc, prim.name)
    check('mute the track: every region is silent', prim.mute and sec.mute)
    studio.toggle_mute(sc, prim.name)
    check('unmute: they play', not prim.mute and not sec.mute)
    # edits
    tracks.move_region(sc, sec, 24.0)
    check('move a region', abs(tracks.region_time(sc, sec)[0] - 24.0) < 1.01 / fps, tracks.region_time(sc, sec))
    cp = tracks.copy_region(sc, sec, 26.0)
    check('copy a region', cp is not None and len(tracks.regions(sc, key)) == 3)
    right = tracks.split_region(sc, cp, tracks.region_time(sc, cp)[0] + 0.1)
    la, lb = tracks.region_time(sc, cp)
    ra, rb = tracks.region_time(sc, right) if right else (0, 0)
    check('split a region', right is not None and abs(lb - ra) < 1.01 / fps and
          abs(tracks.region_offset(sc, right) - 0.1) < 1.01 / fps, (la, lb), (ra, rb))
    moved = tracks.move_region_to(sc, right, tracks.NEW, 40.0)
    check('drag a region below the tracks -> its own track', moved is not None and len(tracks.user_tracks(sc)) == 3
          and moved.get('mx_track') not in (key,), moved and moved.get('mx_track'))
    bpy.ops.mixxer.track_region(action='DELETE', name=moved.name)
    check('delete its only region -> the track goes', len(tracks.user_tracks(sc)) == 2, tracks.user_tracks(sc))
    jt = tracks.job_tracks(sc)
    check('the FX job gets every region', len(jt) == 2 and len(jt[0]['regions']) == 3, json.dumps(jt)[:300])
    # ---------------------------------------------------------------- the visuals measure the tracks
    dsr = fx.desired(sc)
    check('tracks in what the job does', dsr['tracks'] and dsr['viz'], bool(dsr['tracks']))
    run_fx(sc)
    ac = bpy.data.objects['AUDIO_CTRL']
    hit = attr('ch_%s_hit' % key)
    f_hit = int(round(snapped * fps))
    check('channels for the track on AUDIO_CTRL', key in ac.keys() and key + '_hit' in ac.keys() and
          (key + '_gain') in ac.keys(), [k for k in ac.keys() if k.startswith('aud')])
    check('its hits land on the region', hit is not None and hit[max(0, f_hit - 1):f_hit + 3].max() > 0.5,
          None if hit is None else round(float(hit[max(0, f_hit - 1):f_hit + 3].max()), 3))
    check('track waveform in the data', attr('wave_' + key) is not None and float(np.abs(attr('wave_' + key)).max())
          > 0.2)
    D = av.song_data(sc)
    w0 = attr('wave_mix')
    i0 = int(snapped * D.wave_sr)
    seg = slice(i0, i0 + int(0.1 * D.wave_sr))
    o_mix = attr('o_wave_mix')
    check('the Mix the visualizers read includes the track', o_mix is not None and
          float(np.abs(w0[seg] - o_mix[seg]).max()) > 0.05)
    # mute -> instantly quiet (and back)
    studio.toggle_mute(sc, prim.name)
    fx.kick()
    h1 = attr('ch_%s_hit' % key)
    w1 = attr('wave_mix')
    check('mute the track -> its channels go quiet at once', float(np.abs(h1).max()) == 0.0)
    check('... and it leaves the Mix at once', float(np.abs(w1[seg] - o_mix[seg]).max()) < 1e-3,
          float(np.abs(w1[seg] - o_mix[seg]).max()))
    studio.toggle_mute(sc, prim.name)
    fx.kick()
    h2 = attr('ch_%s_hit' % key)
    check('unmute -> back at once', h2 is not None and float(np.abs(h2 - hit).max()) < 1e-6)
    check('... and back in the Mix', float(np.abs(attr('wave_mix')[seg] - w0[seg]).max()) < 1e-3)
    # ---------------------------------------------------------------- the folder's M / S / fader
    studio.toggle_song_mute(sc)
    h = studio.heard_map(sc)
    check('folder M: the song is silent, the audio tracks play', not any(h[ln] for ln in h if ln in D.lanes) and
          h[key], h)
    studio.toggle_song_mute(sc)
    studio.toggle_song_solo(sc)
    h = studio.heard_map(sc)
    check('folder S: only the song', any(h[ln] for ln in D.lanes if ln in h) and not h[key], h)
    check('the S lamp in the control bar knows', logicui.solo_on(av._strips(sc), sc))
    studio.clear_solo(sc)
    check('clear solo clears the folder', not studio.song_flags(sc)[1])
    songs = [s for s in studio.strips(sc) if studio.is_song(s)]
    before = [float(s.volume) for s in songs]
    tracks.set_folder_volume(sc, 0.5)
    after = [float(s.volume) for s in songs]
    check('folder fader moves all of its tracks together', all(abs(a2 - 0.5 * b2) < 1e-4 for a2, b2 in
                                                               zip(after, before)), before, after)
    tracks.set_folder_volume(sc, 1.0)
    check('... and back', all(abs(float(s.volume) - b2) < 1e-4 for s, b2 in zip(songs, before)))
    # ---------------------------------------------------------------- re-analysis keeps them, a new song resets
    n_before = len(tracks.user_tracks(sc))
    bake.bake_sound(sc, info, transport.start_frame(sc), analysis_dir=AD)
    check('re-analysing the same song keeps the audio tracks', len(tracks.user_tracks(sc)) == n_before and
          tracks.primary(sc, key) is not None, len(tracks.user_tracks(sc)))
    other = os.path.join(OUT, 'other_song')
    bake.bake_sound(sc, info, transport.start_frame(sc), analysis_dir=other)
    check('a new song starts with an empty folder', not tracks.user_tracks(sc) and
          not any(s.get('mx_track') for s in sc.sequence_editor.strips), tracks.registry(sc))
    sc['mixxer_dir'] = AD
except Exception:
    tb = traceback.format_exc()
    log('ERROR', tb)
    res['errors'].append(('main', tb))
fails = [k for k, v in res['checks'].items() if not v]
json.dump(res, open(os.path.join(OUT, 'result.json'), 'w'), indent=1)
log('RESULT', 'PASS' if not fails and not res['errors'] else 'FAIL', fails, len(res['errors']))
