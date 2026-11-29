"""Mixxer analysis: audio files (a full mix and/or stems) -> analysis.json + arrays.npz.

    from mixxer.engine import analyze
    summary = analyze.run([{'path': ..., 'role': 'MIX'}, {'path': ..., 'role': 'DRUMS'}], out_dir, fps=24)

What it finds (the jobs Logic Pro does for audio, done with Mixxer's own code): tempo and beat grid (steady or
tracked, bar 1), key (+ Camelot code), chords per beat, loudness (integrated LUFS, LRA, true peak), sections with
drops and builds, StemSync-compatible channels, spectra and waveforms for the visualizers.
"""
import json
import os
import time

import numpy as np

from . import audio_io, beats, channels, dsp, loudness, structure, tempomap, tonal, vizdata
from .roles import ROLE_LABEL, channel_base

VERSION = 2          # 2: bar lines (downbeats), the tempo map, Beat This!'s cross-check


def _progress(cb, frac, msg):
    if cb:
        cb(float(frac), msg)


def load_sources(items, tmpdir=None, cb=None):
    """items: [{'path', 'role'}] -> dict role -> channels.Source (first file per role wins)."""
    srcs = {}
    for i, it in enumerate(items):
        role = it['role']
        if role in srcs or it.get('use') is False:
            continue
        _progress(cb, 0.02 + 0.08 * i / max(1, len(items)), 'Reading %s' % os.path.basename(it['path']))
        x, sr = audio_io.load(it['path'], tmpdir=tmpdir)
        srcs[role] = channels.Source(role, x, sr, name=os.path.splitext(os.path.basename(it['path']))[0])
        srcs[role].path = it['path']
    return srcs


def _align(srcs):
    """Pad all sources to the longest length at a common rate (stems from one export share it)."""
    n = max(len(s.mono) / s.sr for s in srcs.values())
    for s in srcs.values():
        want = int(round(n * s.sr))
        if len(s.stereo) < want:
            s.stereo = np.vstack([s.stereo, np.zeros((want - len(s.stereo), s.stereo.shape[1]), np.float32)])
            s.mono = s.stereo.mean(axis=1)
            s.free()
    return n


def _make_mix(srcs):
    """Sum of stems as the mix (resampled to the first stem's rate when rates differ). With a drums stem, drum
    pieces split from it (DrumSep) are not added again."""
    from .roles import DRUM_PIECES
    use = {r: s for r, s in srcs.items() if not ('DRUMS' in srcs and r in DRUM_PIECES) and r != 'DRUMREST'}
    first = next(iter(use.values()))
    sr = first.sr
    n = max(int(round(len(s.mono) * sr / s.sr)) for s in use.values())
    acc = np.zeros((n, 2), np.float64)
    for s in use.values():
        st = s.stereo if s.stereo.shape[1] == 2 else np.repeat(s.stereo[:, :1], 2, axis=1)
        if s.sr != sr:
            st = np.stack([dsp.resample(st[:, c], s.sr, sr) for c in range(2)], 1)
        acc[:len(st)] += st
    pk = np.abs(acc).max()
    if pk > 1.0:
        acc /= pk
    return channels.Source('MIX', acc.astype(np.float32), sr, name='stem sum')


def apply_overrides(specs, overrides, roles=None):
    """Replace default channel specs by the user's tuned ones (Studio > Hit Detection), keyed by channel name. With
    roles (the song's sources now): a tuning made on a source the song doesn't have now (Split Drums switched off
    after tuning the kick piece) is left out, and so is one made on the drums stem's band (or the mix's) for a channel
    that now comes from its own DrumSep piece: Mixxer's own detection of that channel is used instead."""
    if not overrides:
        return specs
    from .roles import DRUM_PIECES
    have = set(roles) if roles is not None else None
    out = []
    for sp in specs:
        ov = overrides.get(sp['name'])
        if ov and have is not None and sp.get('kind') in ('HITS', 'LEVEL', 'GATE'):
            src = ov.get('source', sp['source'])
            if src not in have or (sp['source'] in DRUM_PIECES and src in ('DRUMS', 'MIX')):
                ov = None
        out.append(dict(sp, **{k: v for k, v in ov.items() if k not in ('name', 'kind')}) if ov else sp)
    return out


def neural_cross_check(bi, results):
    """Beat This!'s results ({'mix': {...}, 'drums': {...}} with beats and downbeats) -> the neural result to use
    (dict with source, scores and the vote) or None. The run for the song: the one that agrees best with Mixxer's own
    grid (tempomap.choose_neural); where the two runs hear different tempos, the one Mixxer's own tracker agrees with
    takes that stretch (tempomap.neural_vote, splice)."""
    cands = {k: v for k, v in (results or {}).items() if isinstance(v, dict) and v.get('beats') is not None}
    if not cands:
        return None
    g_bt = np.asarray(bi.get('beat_times') or [], dtype=np.float64)
    g_d = tempomap.regular_downbeats(len(g_bt), bi.get('beat0_index', 0), bi.get('beats_per_bar', 4))
    pick, scores = tempomap.choose_neural(g_bt, g_bt[g_d] if len(g_d) else np.zeros(0), cands)
    if not pick:
        return None
    vote = tempomap.neural_vote(g_bt, cands, default=pick)
    res = tempomap.splice(cands, vote) if vote else dict(cands[pick])
    return dict(res, source=pick, scores=scores, vote=vote)


def run(items, out_dir, fps=24, hint_bpm=None, cb=None, keep_wave_sr=vizdata.WAVE_SR, song_name=None,
        force_mode=None, downbeat_time=None, channel_overrides=None, force_bpm=None, beats_per_bar=4,
        neural_fn=None, grid=None, drumsep=False):
    """grid: the user's tempo choices for the song (ops.grid_state): beats_per_bar when the user chose one,
    map_edits (tempo map edits), midi (an imported MIDI tempo map + its offset). neural_fn(sources) -> Beat This!'s
    results per source ('mix', 'drums'), run (or read from the cache) by the job."""
    t0 = time.time()
    grid = dict(grid or {})
    os.makedirs(out_dir, exist_ok=True)
    tmp = os.path.join(out_dir, '_tmp')
    os.makedirs(tmp, exist_ok=True)
    srcs = load_sources(items, tmpdir=tmp, cb=cb)
    if not srcs:
        raise ValueError('no audio to analyze')
    duration = _align(srcs)
    mix_given = 'MIX' in srcs
    if not mix_given:
        srcs['MIX'] = _make_mix(srcs)
    mix = srcs['MIX']
    stems = {r: s for r, s in srcs.items() if r != 'MIX'}
    n_frames = int(np.ceil(duration * fps))
    roles = list(srcs.keys())
    name = song_name or (mix.name if mix_given else os.path.commonprefix([s.name for s in stems.values()]).strip(' _-')
                         or next(iter(stems.values())).name)

    # ---------------------------------------------------------------- beats
    _progress(cb, 0.12, 'Finding the beat')
    drum_src = srcs.get('DRUMS') or srcs.get('KICK') or mix
    o = beats.onset_envelope(drum_src.mag, drum_src.sr, drum_src.n_fft)
    if drum_src is not mix and len(stems) > 1:
        # bass onsets help when the drums are sparse (half-time sections)
        bsrc = srcs.get('BASS')
        if bsrc is not None and bsrc.mag.shape[1] == drum_src.mag.shape[1] and bsrc.sr == drum_src.sr:
            ob = beats.onset_envelope(bsrc.mag, bsrc.sr, bsrc.n_fft)
            o = o / (o.std() + 1e-9) + 0.35 * ob / (ob.std() + 1e-9)
    hint = hint_bpm
    hint_src = 'user' if hint_bpm else None
    if not hint:
        for nm in [name] + [s.name for s in srcs.values()]:
            hint = beats.bpm_hint_from_name(nm or '')
            if hint:
                hint_src = 'file name'
                break
    rate = drum_src.rate
    kick_on = beats.band_onset(drum_src.mag, drum_src.sr, drum_src.n_fft, 30, 150)
    bass_src = srcs.get('BASS') or mix
    bass_on = beats.band_onset(bass_src.mag, bass_src.sr, bass_src.n_fft, 30, 120)
    if len(bass_on) != len(kick_on):
        bass_on = np.interp(np.arange(len(kick_on)) / rate, np.arange(len(bass_on)) / bass_src.rate, bass_on)

    # ---------------------------------------------------------------- tonal (chroma before the downbeat pick)
    _progress(cb, 0.2, 'Key and chords')
    harm = [s for r, s in stems.items() if r not in ('DRUMS', 'KICK', 'SNARE', 'HIHAT', 'CYMBALS', 'TOMS',
                                                     'DRUMREST')]
    if harm:
        sr_h = harm[0].sr
        hm = np.zeros(max(int(round(len(s.mono) * sr_h / s.sr)) for s in harm))
        for s in harm:
            v = s.mono if s.sr == sr_h else dsp.resample(s.mono, s.sr, sr_h)
            hm[:len(v)] += v
    else:
        sr_h, hm = mix.sr, mix.mono
    n_fft_c = 8192 if sr_h > 30000 else 4096
    hop_c = n_fft_c // 4
    Pc = dsp.stft_mag(hm, n_fft_c, hop_c, power=True)
    tuning = tonal.estimate_tuning(Pc, sr_h, n_fft_c)
    C, Ce = tonal.chroma(Pc, sr_h, n_fft_c, tuning)
    rate_c = sr_h / float(hop_c)
    loud = Ce > np.percentile(Ce, 30)
    # the low end votes for the tonic (bass stem when there is one)
    bsrc_k = srcs.get('BASS') or mix
    bn = 8192 if bsrc_k.sr > 30000 else 4096
    Pb = dsp.stft_mag(bsrc_k.mono, bn, bn // 2, power=True)
    Wb = tonal.chroma_matrix(bsrc_k.sr, bn, fmin=38.0, fmax=260.0, tuning=tuning)
    bass_chroma = (Wb @ Pb).sum(axis=1)
    del Pb
    cm = (C[:, loud] * Ce[loud]).sum(axis=1) if loud.any() else C.mean(axis=1)
    if harm:
        # stems can miss harmony (no guitar stem, say): blend in the full mix's chroma
        Pm = dsp.stft_mag(mix.mono, n_fft_c if mix.sr == sr_h else (8192 if mix.sr > 30000 else 4096),
                          hop_c, power=True)
        Cm, Cme = tonal.chroma(Pm, mix.sr, Pm.shape[0] * 2 - 2, tuning)
        del Pm
        lm = Cme > np.percentile(Cme, 30)
        cmm = (Cm[:, lm] * Cme[lm]).sum(axis=1) if lm.any() else Cm.mean(axis=1)
        cm = cm / (np.linalg.norm(cm) + 1e-9) + cmm / (np.linalg.norm(cmm) + 1e-9)
    key = tonal.estimate_key(cm, bass_chroma)
    key['tuning_cents'] = round(100 * tuning, 1)
    del Pc
    # harmonic change per analysis frame (for downbeats)
    cdiff = np.concatenate([[0.0], np.sqrt(((C[:, 1:] - C[:, :-1]) ** 2).sum(axis=0))])
    harm_change = np.interp(np.arange(len(kick_on)) / rate, np.arange(len(cdiff)) / rate_c, cdiff)

    _progress(cb, 0.26, 'Beat grid')
    snare_on = beats.band_onset(drum_src.mag, drum_src.sr, drum_src.n_fft, 180, 2500)
    # energy jump: louder in the beat after than in the beat before (sections start on downbeats)
    e_db = dsp.db(drum_src.band_power(30, 4000) if hasattr(drum_src, 'band_power') else kick_on)
    if bass_src is not drum_src:
        eb = dsp.db(bass_src.band_power(30, 400))
        e_db = np.maximum(e_db, np.interp(np.arange(len(e_db)) / rate, np.arange(len(eb)) / bass_src.rate, eb))
    wb = int(rate * 0.4)
    m_e = dsp.moving_average(e_db, wb)
    jump = np.maximum(0.0, np.concatenate([m_e[wb:], np.full(wb, m_e[-1])]) - np.concatenate([np.full(wb, m_e[0]), m_e[:-wb]]))
    ev = [(kick_on / (kick_on.std() + 1e-9), 1.0), (bass_on / (bass_on.std() + 1e-9), 0.8),
          (harm_change / (harm_change.std() + 1e-9), 0.7), (snare_on / (snare_on.std() + 1e-9), -0.6),
          (jump / (jump.std() + 1e-9), 0.8)]
    bpb = int(beats_per_bar or 4)
    dsp_mode = force_mode if force_mode in ('STEADY', 'TRACKED') else None
    bi = beats.track(o, rate, hint=hint, evidence=ev, force_mode=dsp_mode, beats_per_bar=bpb,
                     force_bpm=float(force_bpm) if force_bpm else None)
    bi['hint'] = hint
    bi['hint_source'] = hint_src
    # Mixxer's own tracker as it heard the song (the Tempo Check compares it with Beat This!)
    own_tracker = {'bpm': round(float(bi.get('bpm') or 0.0), 3), 'mode': bi.get('mode'),
                   'beats': [round(float(x), 4) for x in (bi.get('beat_times') or [])]}
    # Beat This! (the neural tracker) on the mix and the drums stem: a cross-check of bar 1 and the grid
    neural, bt_results, neural_error = None, None, None
    if neural_fn is not None:
        _progress(cb, 0.24, 'Beat This!: neural beats and downbeats')
        try:
            bt_results = neural_fn(srcs) or None
        except Exception as e:              # a cross-check: the analysis goes on with Mixxer's own grid
            neural_error = (str(e).strip().splitlines() or [repr(e)])[-1][:200]
            print('Beat This! failed: %r' % e, flush=True)
        neural = neural_cross_check(bi, bt_results)
    midi = grid.get('midi')
    bi = tempomap.resolve(bi, neural, {
        'force_mode': force_mode, 'user_tempo': bool(force_bpm) or hint_src == 'user',
        'user_phase': downbeat_time, 'user_meter': grid.get('beats_per_bar'), 'edits': grid.get('map_edits'),
        'midi': {'map': midi['map'], 'offset': midi.get('offset', 0.0), 'name': midi.get('name', '')}
        if midi and midi.get('map') else None, 'duration': duration})
    if downbeat_time is not None:
        bi['downbeat_source'] = 'user'
    if neural_error:
        bi['neural'] = {'error': neural_error}
    bt = np.asarray(bi['beat_times'])

    # chords per beat
    chords = []
    if len(bt) > 2:
        seg_t = np.concatenate([bt, [duration]])
        segc = np.zeros((len(bt), 12))
        sege = np.zeros(len(bt))
        for i in range(len(bt)):
            a, b = int(seg_t[i] * rate_c), max(int(seg_t[i] * rate_c) + 1, int(seg_t[i + 1] * rate_c))
            if a < C.shape[1]:
                segc[i] = C[:, a:b].mean(axis=1)
                sege[i] = Ce[a:b].mean()
        labs = tonal.estimate_chords(segc, sege)
        chords = [{'start': round(float(a), 3), 'end': round(float(b), 3), 'chord': c}
                  for a, b, c in tonal.segments(labs, seg_t)]

    # ---------------------------------------------------------------- channels
    _progress(cb, 0.32, 'Channels')
    specs = apply_overrides(channels.default_specs(roles, drumsep=drumsep), channel_overrides, roles)
    vals, meta = channels.compute(specs, srcs, fps, n_frames, bi)

    # ---------------------------------------------------------------- structure
    _progress(cb, 0.5, 'Sections and drops')
    edges = structure.bars_from_beats(bt, bi['beat0_index'], duration, bi['beats_per_bar'], bi.get('downbeats'))
    e_src = [s for r, s in srcs.items() if r in ('DRUMS', 'BASS') or (r == 'KICK' and 'DRUMS' not in srcs)] or [mix]
    eng = None
    for s in e_src:
        p = (s.mag.astype(np.float64) ** 2).sum(axis=0)
        p = np.interp(np.arange(len(kick_on)) / rate, np.arange(len(p)) / s.rate, p)
        eng = p if eng is None else eng + p
    if 'DRUMS' not in srcs and 'BASS' not in srcs:
        eng = eng + 3.0 * np.interp(np.arange(len(kick_on)) / rate, np.arange(mix.n) / mix.rate,
                                    mix.band_power(30, 200))
    bar_e = dsp.db(structure._seg_mean(eng, rate, edges))
    feats = [structure._seg_mean(C[k], rate_c, edges) for k in range(12)]
    for r, s in srcs.items():
        lv = (s.mag.astype(np.float64) ** 2).sum(axis=0)
        feats.append(dsp.db(structure._seg_mean(lv, s.rate, edges)) / 10.0)
    feats = np.column_stack(feats)
    voc = None
    if 'vocals_gate' in vals:
        voc = structure._seg_mean(vals['vocals_gate'], fps, edges)
    secs = structure.analyze(edges, bar_e, feats, voc)
    bar_len = float(np.median(np.diff(edges))) if len(edges) > 2 else 2.0
    vals.update(structure.section_channels(secs, fps, n_frames, bar_len))
    for k in ('drop', 'build', 'section', 'energy'):
        meta[k] = {'name': k, 'kind': 'SECTION', 'source': 'structure'}

    # ---------------------------------------------------------------- extras
    _progress(cb, 0.58, 'Brightness, width, vocal pitch')
    vals['bright'] = vizdata.brightness(mix, fps, n_frames)
    meta['bright'] = {'name': 'bright', 'kind': 'LEVEL', 'source': 'MIX'}
    vals['width'] = vizdata.stereo_width(mix.stereo, mix.sr, fps, n_frames)
    meta['width'] = {'name': 'width', 'kind': 'LEVEL', 'source': 'MIX'}
    if 'VOCALS' in srcs:
        vals['vocals_pitch'] = vizdata.pitch_track(srcs['VOCALS'].mono, srcs['VOCALS'].sr, fps, n_frames,
                                                   active=vals.get('vocals_gate'))
        meta['vocals_pitch'] = {'name': 'vocals_pitch', 'kind': 'PITCH', 'source': 'VOCALS'}

    # ---------------------------------------------------------------- visualizer arrays
    arrays = {}
    wave_peaks = {}
    spec_refs = {}
    for i, (r, s) in enumerate(srcs.items()):
        _progress(cb, 0.62 + 0.25 * i / len(srcs), 'Spectrum and waveform: %s' % ROLE_LABEL.get(r, r))
        key_r = channel_base(r)
        o = {}
        sp, centers = vizdata.spectrum(s, fps, n_frames, out=o)
        spec_refs[key_r] = round(float(o['ref']), 4)
        arrays['spec_' + key_r] = sp.astype(np.float16)
        if r == 'MIX':
            L, R, pk = vizdata.stereo_waveform(s.stereo, s.sr, keep_wave_sr, with_peak=True)
            arrays['wave_mix_l'], arrays['wave_mix_r'] = L.astype(np.float16), R.astype(np.float16)
            arrays['wave_mix'] = ((L + R) * 0.5).astype(np.float16)
            wave_peaks['mix'] = wave_peaks['mix_l'] = wave_peaks['mix_r'] = round(float(pk), 6)
        else:
            w, pk = vizdata.waveform(s.mono, s.sr, keep_wave_sr, with_peak=True)
            arrays['wave_' + key_r] = w.astype(np.float16)
            wave_peaks[key_r] = round(float(pk), 6)
        if r != 'MIX':
            s.free()

    _progress(cb, 0.89, 'FX Drive values')
    try:                        # (v39: what the FX Playlist presets listen to - engine/fxdrive.py)
        from . import fxdrive
        arrays.update({'fxp_' + k: v for k, v in fxdrive.compute(mix.mono, mix.sr, fps, n_frames).items()})
    except Exception as e:      # (they can be made later, from the song, when one of those presets goes on)
        print('FX Drive values: %r' % e, flush=True)

    _progress(cb, 0.9, 'Loudness')
    ld = loudness.measure(mix.stereo, mix.sr)
    mom = ld.pop('momentary')

    _progress(cb, 0.95, 'Saving')
    for k, v in vals.items():
        arrays['ch_' + k] = np.asarray(v, dtype=np.float32)
    arrays['loud_momentary'] = mom
    beat_this = {}
    for k, r in (bt_results or {}).items():
        if not isinstance(r, dict) or r.get('beat_logits') is None:
            continue
        arrays['bt_%s_beat' % k] = np.asarray(r['beat_logits'], dtype=np.float16)
        arrays['bt_%s_down' % k] = np.asarray(r['down_logits'], dtype=np.float16)
        beat_this[k] = {'beats': [round(float(x), 4) for x in r['beats']],
                        'downbeats': [round(float(x), 4) for x in r['downbeats']],
                        'fingerprint': r.get('fingerprint'), 'device': r.get('device'),
                        'seconds': r.get('seconds'), 'cached': bool(r.get('cached')), 'model': r.get('model')}
    np.savez(os.path.join(out_dir, 'arrays.npz'), **arrays)
    info = {
        'version': VERSION, 'name': name, 'duration': duration, 'fps': fps, 'n_frames': n_frames,
        'sources': [{'role': r, 'label': ROLE_LABEL.get(r, r), 'key': channel_base(r), 'name': s.name,
                     'path': getattr(s, 'path', ''), 'sr': s.sr, 'channels': int(s.stereo.shape[1])}
                    for r, s in srcs.items()],
        'mix_is_stem_sum': not mix_given,
        'beats': bi, 'beat_this': beat_this, 'own_tracker': own_tracker, 'key': key, 'chords': chords,
        'loudness': ld, 'sections': secs,
        'bars': [round(float(e), 4) for e in edges],
        'channels': {k: {kk: vv for kk, vv in m.items()} for k, m in meta.items()},
        'channel_overrides': channel_overrides or {},
        'channel_order': list(vals.keys()),
        'spectrum': {'bands': vizdata.N_BANDS, 'centers_hz': [round(float(c), 1) for c in centers],
                     'refs': spec_refs},   # each lane's 0 dB point (to add stems' spectra: mute / solo)
        'wave_sr': keep_wave_sr,
        'wave_peaks': wave_peaks,   # each waveform was divided by this (its robust peak): real size = wave * peak
        'elapsed': round(time.time() - t0, 2),
    }
    with open(os.path.join(out_dir, 'analysis.json'), 'w') as f:
        json.dump(info, f, indent=1, default=_json_default)
    for fn in os.listdir(tmp):
        try:
            os.remove(os.path.join(tmp, fn))
        except OSError:
            pass
    try:
        os.rmdir(tmp)
    except OSError:
        pass
    _progress(cb, 1.0, 'Done')
    return info


def _json_default(o):
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.bool_,)):
        return bool(o)
    raise TypeError(repr(type(o)))


def summary_text(info):
    b, k, l = info['beats'], info['key'], info['loudness']
    if b['mode'] == 'STEADY':
        tempo = ('%.2f BPM' % b['bpm']).replace('.00 BPM', ' BPM')
    elif b['mode'] == 'MAP':
        n = len(b.get('tempo_map') or [])
        tempo = 'tempo map: %d part%s, %.0f-%.0f BPM' % (n, '' if n == 1 else 's', b['bpm_min'], b['bpm_max'])
    else:
        tempo = '%.0f BPM (%.0f-%.0f, tracked)' % (b['bpm'], b['bpm_min'], b['bpm_max'])
    secs = ', '.join('%s %d:%04.1f' % (s['label'], int(s['start'] // 60), s['start'] % 60) for s in info['sections'])
    return ('%s | %s | %s (%s) | %.1f LUFS, LRA %.1f LU, peak %.1f dBTP | %s'
            % (info['name'], tempo, k['name'], k['camelot'], l['integrated'], l['lra'], l['true_peak_db'], secs))


def rechannel(out_dir, specs, cb=None, reset=False):
    """Recompute only some channels of an existing analysis (Studio > Hit Detection) and save them back.
    specs: full channel specs (name, kind, source, low, high, ...). A tuned hit channel also refreshes its
    running total (kick -> kick_acc). The specs are remembered as the song's overrides, or forgotten with
    reset=True (back to Mixxer's own detection). -> list of updated channel names."""
    info = json.load(open(os.path.join(out_dir, 'analysis.json')))
    z = np.load(os.path.join(out_dir, 'arrays.npz'))
    arrays = {k: z[k] for k in z.files}
    fps, n_frames = int(info['fps']), int(info['n_frames'])
    need = {sp['source'] for sp in specs if sp['kind'] in ('HITS', 'LEVEL', 'GATE')} | channels.floor_sources(specs)
    paths = {s['role']: s.get('path') for s in info['sources']}
    items = []
    if 'MIX' in need and info.get('mix_is_stem_sum'):
        items = [{'path': p, 'role': r} for r, p in paths.items() if r != 'MIX' and p]
    else:
        items = [{'path': paths[r], 'role': r} for r in need if paths.get(r)]
    _progress(cb, 0.1, 'Reading audio')
    tmp = os.path.join(out_dir, '_tmp')
    os.makedirs(tmp, exist_ok=True)
    srcs = load_sources(items, tmpdir=tmp)
    if 'MIX' in need and 'MIX' not in srcs and srcs:
        srcs['MIX'] = _make_mix(srcs)
    specs = list(specs)
    names = {sp['name'] for sp in specs}
    for sp in channels.default_specs(list(paths.keys())):
        if sp['kind'] == 'ACC' and sp['source'] in names and sp['name'] not in names:
            specs.append(sp)
    _progress(cb, 0.4, 'Detecting')
    vals, meta = channels.compute(specs, srcs, fps, n_frames, info['beats'])
    _progress(cb, 0.85, 'Saving')
    ov = info.get('channel_overrides') or {}
    for sp in specs:
        if sp['kind'] in ('HITS', 'LEVEL', 'GATE'):
            if reset:
                ov.pop(sp['name'], None)
            else:
                ov[sp['name']] = {k: v for k, v in sp.items() if k not in ('hits', 'hit_times', 'hit_strengths')}
    info['channel_overrides'] = ov
    done = []
    for k, v in vals.items():
        if k in names or k in {s['name'] for s in specs if s['kind'] == 'ACC'}:
            arrays['ch_' + k] = np.asarray(v, dtype=np.float32)
            info['channels'][k] = meta[k]
            done.append(k)
    np.savez(os.path.join(out_dir, 'arrays.npz'), **arrays)
    with open(os.path.join(out_dir, 'analysis.json'), 'w') as f:
        json.dump(info, f, indent=1, default=_json_default)
    for fn in os.listdir(tmp):
        try:
            os.remove(os.path.join(tmp, fn))
        except OSError:
            pass
    _progress(cb, 1.0, 'Done')
    return done
