"""Mixxer job process: split stems (optional) and analyze, reporting progress to a status file.

    <python3.13 with numpy> -s pipeline.py job.json

job.json: {"inputs": [{"path", "role", "use"}], "out_dir", "status", "fps", "separate": bool, "model",
           "device", "sep_site", "torch_home", "hint_bpm", "song_name", "force_mode", "cache_key",
           "beats_site", "neural": bool, "grid": {the user's tempo choices},
           "stemset": {"id": set id, "picks": {stem: model} (a set assembled stem by stem), "compare": [models]},
           "drums_split": bool (DrumSep on the set's drums stem)}

Splits are cached per model in the song's folder (engine/stemsets.py), so a set used before costs nothing; a model's
weights download first when they aren't on this Mac (sep/download.py). A finished analysis is also kept per settings
(analyses/), so switching back to a stem set restores it instead of analysing again.
status.json: {"stage", "progress" (0..1 overall), "message", "done", "error", "result"}

Beat This! (the neural beat tracker, when installed) runs on the mix and on the drums stem; its logits are kept in
arrays.npz (bt_<mix|drums>_<beat|down>) with a fingerprint of the audio in analysis.json, so a re-analysis of the
same audio (a new tempo setting, Bar 1 here, a tempo map edit) reads them back instead of running it again.
"""
import json
import os
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(os.path.dirname(HERE))
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from mixxer.engine import analyze, audio_io, stemsets  # noqa: E402


class Status:
    def __init__(self, path):
        self.path = path
        self.t0 = time.time()

    def set(self, stage, progress, message, done=False, error=None, result=None):
        d = {'stage': stage, 'progress': round(float(progress), 4), 'message': message, 'done': done,
             'error': error, 'result': result, 'elapsed': round(time.time() - self.t0, 1), 'pid': os.getpid()}
        tmp = self.path + '.part'
        with open(tmp, 'w') as f:
            json.dump(d, f)
        os.replace(tmp, self.path)
        print('[%5.1fs] %-8s %3d%%  %s' % (d['elapsed'], stage, int(100 * progress), message), flush=True)


def _previous_neural(out):
    """Beat This! logits of the song's last analysis -> {fingerprint: (beat logits, downbeat logits, meta)}."""
    prev = {}
    try:
        info = json.load(open(os.path.join(out, 'analysis.json')))
        import numpy as np
        z = np.load(os.path.join(out, 'arrays.npz'))
        for k, meta in (info.get('beat_this') or {}).items():
            kb, kd = 'bt_%s_beat' % k, 'bt_%s_down' % k
            if meta.get('fingerprint') and kb in z.files and kd in z.files:
                prev[meta['fingerprint']] = (z[kb].astype(np.float32), z[kd].astype(np.float32), dict(meta))
    except Exception:
        pass
    return prev


def neural_runner(job, st, base_progress):
    """The Beat This! step for analyze.run, or None when it is off or not installed."""
    from mixxer.sep import beatthis
    from mixxer.engine import tempomap
    site, bsite, th = job.get('sep_site'), job.get('beats_site'), job.get('torch_home')
    if not job.get('neural', True) or not beatthis.available(site, bsite, th):
        return None
    prev = _previous_neural(job['out_dir'])

    def fn(srcs):
        res = {}
        stems = [s for r, s in srcs.items() if r != 'MIX']
        for key, role, label in (('drums', 'DRUMS', 'drums stem'), ('mix', 'MIX', 'mix')):
            s = srcs.get(role)
            if s is None:
                continue
            p = getattr(s, 'path', '') or ''
            paths = [p] if p and os.path.exists(p) else [getattr(x, 'path', '') or x.name for x in stems]
            fp = beatthis.fingerprint(paths)
            if fp in prev:
                bl, dl, meta = prev[fp]
                cached = True
            else:
                st.set('analyze', base_progress(), 'Beat This! on the %s' % label)
                bl, dl, dev, secs = beatthis.logits(s.stereo, s.sr, device=job.get('beat_device', 'auto'), site=site,
                                                    beats_site=bsite, torch_home=th)
                meta = {'device': dev, 'seconds': secs}
                cached = False
                print('Beat This! %s: %.1f s on %s' % (label, secs, dev), flush=True)
            nr = tempomap.neural_result(bl, dl)
            res[key] = dict(beats=nr['beats'].tolist(), downbeats=nr['downbeats'].tolist(),
                            raw_beats=nr['raw_beats'].tolist(), raw_downbeats=nr['raw_downbeats'].tolist(),
                            beat_logits=bl, down_logits=dl, fingerprint=fp, cached=cached,
                            device=meta.get('device'), seconds=meta.get('seconds'), model=beatthis.VERSION)
        return res
    return fn


def _runtime(job):
    """Mixxer's runtime folder (the stem splitter's site folder sits in it)."""
    if job.get('runtime'):
        return job['runtime']
    site = job.get('sep_site') or ''
    return os.path.dirname(site.rstrip('/')) if site else ''


def _ensure_weights(job, st, model, lo, hi):
    """Download a model's weights first when they aren't on this Mac (Demucs downloads its own)."""
    from mixxer.sep import download, models
    rt = _runtime(job)
    m = models.info(model)
    if m is None:
        raise ValueError('unknown model %r' % model)
    if m['family'] == 'demucs' or models.weights_present(rt, model):
        return
    download.download_model(rt, model, lambda f, msg: st.set('download', lo + (hi - lo) * f, msg))


def split_model(job, st, out, mix, model, lo, hi):
    """One model's split of the mix, cached in stems/<model>/ -> (stems [(role, path)], info)."""
    from mixxer.sep import models, separate
    m = models.info(model)
    lst = stemsets.read_listing(out, model)
    if lst:
        st.set('split', hi, 'Using the stems split earlier (%s)' % m['label'])
        return lst['stems'], dict(lst['info'], reused=True)
    if not separate.available(job.get('sep_site')):
        raise RuntimeError('The stem splitter is not installed yet (Mixxer > Stems > Install).')
    if m['family'] != 'demucs' and not models.weights_present(_runtime(job), model):
        _ensure_weights(job, st, model, lo, lo + (hi - lo) * 0.3)
        lo = lo + (hi - lo) * 0.3
    song = job.get('song_name') or os.path.splitext(os.path.basename(mix))[0]
    sub = os.path.join(stemsets.stem_dir(out), model)
    kw = dict(device=job.get('device', 'auto'), site=job.get('sep_site'), torch_home=job.get('torch_home'),
              song_name=song, progress=lambda f, msg: st.set('split', lo + (hi - lo) * f, msg),
              read_audio=lambda p: audio_io.load(p, tmpdir=out), write_wav=audio_io.write_wav)
    if m['family'] == 'demucs':
        stems, info = separate.run(mix, sub, model=model, **kw)
        dur = stemsets.wav_seconds(stems[0][1]) if stems else None
        if dur:
            models.record_speed(_runtime(job), model, info['seconds'], dur, info['device'])
    else:
        stems, info = separate.run_net(mix, sub, model, runtime=_runtime(job), **kw)
        separate.release()
    info['set'] = model
    stemsets.write_listing(out, model, stems, info)
    return stems, info


def _mix_audio(out, mix, sr):
    """The mix as (n, 2) float32 at the stems' rate sr (band-limited resampling, like the splitters' own input), so
    the residual level and 'the rest of the mix' are exact."""
    from mixxer.sep import separate
    x = separate._read_stereo(mix, int(sr), lambda p: audio_io.load(p, tmpdir=out))
    return x.T, int(sr)


def split_stems(job, st, out, mix):
    """The stems the job asks for -> (stems [(role, path)], separation info): a model's set, a set assembled stem by
    stem, after splitting with every model a comparison asks for. Every set used gets its residual level."""
    from mixxer.sep import models
    spec = dict(job.get('stemset') or {})
    sid = spec.get('id') or job.get('model', 'htdemucs')
    picks = spec.get('picks') or None
    todo = []
    for m in list(spec.get('compare') or []) + (stemsets.needed_models(picks) if picks else [sid]):
        if m not in todo:
            todo.append(m)
    lo, hi = 0.03, 0.55
    span = (hi - lo) / max(1, len(todo) + (1 if picks else 0))
    got = {}
    for i, m in enumerate(todo):
        got[m] = split_model(job, st, out, mix, m, lo + i * span, lo + (i + 1) * span)
    mixarr = {}
    try:                    # (the resampler is the splitters': their packages on the path even when nothing splits)
        from mixxer.sep import separate
        separate._setup(job.get('sep_site'), job.get('torch_home'))
    except Exception as e:
        print('Splitter packages: %r' % e, flush=True)

    def mix_once(sr=44100):
        if sr not in mixarr:
            mixarr[sr] = _mix_audio(out, mix, sr)
        return mixarr[sr]
    read = lambda p: audio_io.load(p, tmpdir=out)  # noqa: E731
    # each set split now gets its residual level; a set split before that existed gets it in a comparison (a
    # re-analysis of a song leaves its stems' listing alone)
    for m, (stems, info) in got.items():
        if info.get('residual_db') is None and (not info.get('reused') or spec.get('compare')):
            try:
                x, sr = mix_once(int(info.get('samplerate') or 44100))
                info['residual_db'] = stemsets.set_residual(stems, x, sr, read)
                stemsets.write_listing(out, m, stems, {k: v for k, v in info.items() if k != 'reused'})
            except Exception as e:                  # a measurement: the split and the analysis go on without it
                print('Residual level of %s: %r' % (m, e), flush=True)
    if picks:
        cid = stemsets.custom_id(picks)
        lst = stemsets.read_listing(out, cid)
        if lst:
            stems, info = lst['stems'], dict(lst['info'], reused=True)
        else:
            st.set('split', hi - span * 0.5, 'Putting the stems together')
            x, sr = mix_once(int(next(iter(got.values()))[1].get('samplerate') or 44100))
            song = job.get('song_name') or os.path.splitext(os.path.basename(mix))[0]
            cid, stems, info = stemsets.assemble(out, picks, {m: v[0] for m, v in got.items()}, x, sr, song,
                                                 audio_io.write_wav, read)
            info['residual_db'] = stemsets.set_residual(stems, x, sr, read)
            info['set'] = cid
            stemsets.write_listing(out, cid, stems, info)
        info['label'] = 'Per stem: ' + ', '.join('%s %s' % ('keys' if k == 'piano' else k,
                                                            (models.info(v) or {}).get('short', v) if v != 'rest'
                                                            else 'the rest') for k, v in info.get('picks', {}).items())
        return stems, dict(info, set=cid)
    stems, info = got[sid]
    return stems, dict(info, set=sid, label=(models.info(sid) or {}).get('label', sid))


def split_drums(job, st, out, items, base):
    """DrumSep on the drums stem in use (the set's, or the user's own) -> (pieces [(role, path)], info), cached by
    the drums audio itself. No drums stem: ([], None)."""
    from mixxer.sep import models, separate
    drums = next((i['path'] for i in items if i.get('role') == 'DRUMS' and i.get('use', True)), None)
    if not drums or not os.path.exists(drums):
        return [], None
    if any(i.get('role') in stemsets.DRUM_ROLES and i.get('use', True) for i in items):
        return [], None                     # your own drum pieces (Kick, Snare ... stems) stay as they are
    fp = stemsets.audio_fingerprint(drums)
    lst = stemsets.read_drumsep(out, fp)
    if lst:
        st.set('split', base + 0.05, 'Using the drum pieces split earlier')
        return lst['stems'], dict(lst['info'], reused=True)
    if not separate.available(job.get('sep_site')):
        raise RuntimeError('The stem splitter is not installed yet (Mixxer > Stems > Install).')
    lo, hi = base, base + 0.06
    if not models.weights_present(_runtime(job), models.DRUMSEP):
        _ensure_weights(job, st, models.DRUMSEP, lo, lo + 0.02)
        lo += 0.02
    song = job.get('song_name') or os.path.splitext(os.path.basename(drums))[0]
    if song.endswith('_Drums'):
        song = song[:-len('_Drums')]
    pieces, info = separate.run_drumsep(
        drums, stemsets.drumsep_dir(out, fp), device=job.get('device', 'auto'), site=job.get('sep_site'),
        torch_home=job.get('torch_home'), runtime=_runtime(job), song_name=song,
        progress=lambda f, msg: st.set('split', lo + (hi - lo) * f, msg),
        read_audio=lambda p: audio_io.load(p, tmpdir=out), write_wav=audio_io.write_wav)
    separate.release()
    info.update(source=drums, fingerprint=fp)
    stemsets.write_drumsep(out, fp, pieces, info)
    return pieces, info


def _cached(st, out, key):
    """The song's analysis for this key is there already (or kept from an earlier switch): report it -> True."""
    if not key:
        return False
    keyfile = os.path.join(out, 'cache_key.txt')
    res = {'analysis': os.path.join(out, 'analysis.json'), 'arrays': os.path.join(out, 'arrays.npz'), 'cached': True}
    if os.path.exists(keyfile) and open(keyfile).read().strip() == key and \
            os.path.exists(res['analysis']) and os.path.exists(res['arrays']):
        st.set('done', 1.0, 'Using the cached analysis', done=True, result=res)
        return True
    if stemsets.restore_analysis(out, key):
        st.set('done', 1.0, 'Using the analysis made earlier for these stems', done=True, result=res)
        return True
    return False


def run(job):
    st = Status(job['status'])
    if job.get('mode') == 'fx':
        from mixxer.engine import fxjob
        res = fxjob.run(job, lambda stage, f, m: st.set(stage, f, m))
        st.set('done', 1.0, 'Audio FX ready (%.1f s)' % res['elapsed'], done=True, result=res)
        return
    if job.get('mode') == 'channels':
        names = analyze.rechannel(job['out_dir'], job['specs'], cb=lambda f, m: st.set('channels', f, m),
                                  reset=bool(job.get('reset')))
        st.set('done', 1.0, 'Updated %s' % ', '.join(names), done=True, result={'channels': names})
        return
    out = job['out_dir']
    os.makedirs(out, exist_ok=True)
    # a song Mixxer has never analysed: Feel-based timing starts on for it (songs analysed before keep the
    # cameras they had until it is switched on; songfeel.py)
    new_song = not os.path.exists(os.path.join(out, 'analysis.json'))
    key = job.get('cache_key')
    keyfile = os.path.join(out, 'cache_key.txt')
    compare = list((job.get('stemset') or {}).get('compare') or [])
    if compare and job.get('separate'):
        # a comparison splits with every model first (each split is cached); its set's analysis may be cached
        mix_items = [i for i in job['inputs'] if i.get('use', True)]
        if len(mix_items) == 1 and mix_items[0]['role'] == 'MIX':
            split_stems(job, st, out, mix_items[0]['path'])
    if _cached(st, out, key):
        return
    items = [dict(i) for i in job['inputs'] if i.get('use', True)]
    st.set('prepare', 0.01, 'Preparing %d file%s' % (len(items), '' if len(items) == 1 else 's'))
    sep_info = None
    base = 0.03
    drums_info = None
    if job.get('separate') and len(items) == 1 and items[0]['role'] == 'MIX':
        stems, sep_info = split_stems(job, st, out, items[0]['path'])
        items += [{'path': p, 'role': r, 'use': True} for r, p in stems]
        base = 0.56
    if job.get('drums_split'):
        sub, drums_info = split_drums(job, st, out, items, base)
        if sub:
            items += [{'path': p, 'role': r, 'use': True} for r, p in sub]
        base = max(base, 0.62)
    neural = None
    try:
        neural = neural_runner(job, st, lambda: base + (0.99 - base) * 0.25)
    except Exception as e:                  # Beat This! is a cross-check: the analysis goes on without it
        print('Beat This! unavailable: %r' % e, flush=True)
    info = analyze.run(items, out, fps=int(job.get('fps', 24)), hint_bpm=job.get('hint_bpm'),
                       cb=lambda f, m: st.set('analyze', base + (0.99 - base) * f, m),
                       song_name=job.get('song_name'), force_mode=job.get('force_mode'),
                       downbeat_time=job.get('downbeat_time'), channel_overrides=job.get('channel_overrides'),
                       force_bpm=job.get('force_bpm'), beats_per_bar=int(job.get('beats_per_bar') or 4),
                       neural_fn=neural, grid=job.get('grid'), drumsep=bool(drums_info))
    if sep_info or drums_info:
        if sep_info:
            info['separation'] = sep_info
        if drums_info:
            info['drumsep'] = drums_info
        with open(os.path.join(out, 'analysis.json'), 'w') as f:
            json.dump(info, f, indent=1, default=analyze._json_default)
    if new_song and not os.path.exists(os.path.join(out, 'feel.json')):
        try:
            with open(os.path.join(out, 'feel.json'), 'w') as f:
                json.dump({'version': 1, 'timing': True, 'origin': 'new song'}, f)
        except OSError as e:
            print('Could not mark the song as new: %r' % e, flush=True)
    if key:
        with open(keyfile, 'w') as f:
            f.write(key)
        try:
            stemsets.save_analysis(out, key)
        except Exception as e:                          # a cache: the song is analysed either way
            print('Could not keep a copy of the analysis: %r' % e, flush=True)
    st.set('done', 1.0, analyze.summary_text(info), done=True,
           result={'analysis': os.path.join(out, 'analysis.json'), 'arrays': os.path.join(out, 'arrays.npz'),
                   'cached': False, 'separation': sep_info})


def main(argv):
    job = json.load(open(argv[1]))
    try:
        run(job)
    except Exception as e:
        tb = traceback.format_exc()
        print(tb, flush=True)
        Status(job['status']).set('error', 0.0, str(e).splitlines()[0][:200] if str(e) else repr(e), done=True,
                                  error=tb)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
