"""The Audio FX job (pipeline mode 'fx'): render each track through its plug-ins, render the SFX track, and (when
the visuals follow what you hear) re-analyze what changed so the visualizers react to the processed sound.

job.json (written by mixxer.fx):
  analysis_dir, fx_dir, status
  renders: [{lane, role, src, chain, out, key}]          tracks to process (chain = its plug-ins + the Stereo Out's)
  sfx: {events, chain, out, key} | None                    the SFX track
  viz: {out, monitor, heard: {lane: bool}, chains: {lane: chain}, mixchain} | None
  chans: {name: per-frame values} (build, kick: modulation sources), kick_times, sections, fps, n_frames
Everything the analysis measured is measured again on the processed sound against the ORIGINAL's references
(spectrum 0 dB point, waveform peak, each channel's normalization), so filtering the hats out really empties
the hats channel instead of re-normalizing it back to full size.
"""
import hashlib
import json
import os
import time

import numpy as np

from . import analyze, audio_io, channels, dsp, fxdefs, fxdsp, fxsynth, vizdata
from .roles import channel_base

DRUM_LANES = ('kick', 'snare', 'toms', 'hats', 'cymbals', 'drumrest')     # Split Drums' pieces (their lanes)

STAGE_KEEP = 16


def _h(*parts):
    h = hashlib.sha1()
    for p in parts:
        h.update(json.dumps(p, sort_keys=True, default=float).encode())
    return h.hexdigest()[:16]


def _src_sig(path):
    try:
        st = os.stat(path)
        return '%s|%d|%d' % (path, st.st_size, int(st.st_mtime))
    except OSError:
        return path


class Job:
    def __init__(self, job, status):
        self.job = job
        self.st = status
        self.info = json.load(open(os.path.join(job['analysis_dir'], 'analysis.json')))
        self.fx_dir = job['fx_dir']
        os.makedirs(self.fx_dir, exist_ok=True)
        self.stage_dir = os.path.join(self.fx_dir, 'stages')
        os.makedirs(self.stage_dir, exist_ok=True)
        self.fps = float(job.get('fps') or self.info['fps'])
        self.n_frames = int(job.get('n_frames') or self.info['n_frames'])
        self.duration = float(self.info.get('duration', self.n_frames / self.fps))
        self.paths = {s['role']: s.get('path') for s in self.info['sources']}
        self.audio = {}        # role -> (x [n, 2] float32, sr) originals
        self.ctxs = {}
        self.tmp = os.path.join(self.fx_dir, '_tmp')     # decoded copies of compressed sources (an MP3 mix)
        os.makedirs(self.tmp, exist_ok=True)

    # ------------------------------------------------------------------------------ helpers
    def ctx(self, sr, n):
        k = (sr, n)
        if k not in self.ctxs:
            b = self.info.get('beats', {})
            self.ctxs[k] = fxdsp.Ctx(sr, n, fps=self.fps, beat_times=b.get('beat_times'),
                                     beat0=b.get('beat0_index', 0), bpb=b.get('beats_per_bar', 4),
                                     bpm=b.get('bpm', 120.0), sections=self.job.get('sections') or
                                     self.info.get('sections', []), chans=self.job.get('chans') or {},
                                     kick_times=self.job.get('kick_times'), duration=self.duration)
        return self.ctxs[k]

    def load(self, role):
        if role not in self.audio:
            p = self.paths.get(role)
            x, sr = audio_io.load(p, tmpdir=self.tmp)
            self.audio[role] = (fxdsp.stereo(x), int(sr))
        return self.audio[role]

    def process(self, x, sr, chain, sig, progress=None):
        """Run a chain with a disk cache of the intermediate stages (tweaking the last plug-in of a long chain
        doesn't re-run the ones before it)."""
        ctx = self.ctx(sr, len(x))
        y = x
        start = 0
        keys = [_h(sig, chain[:i + 1]) for i in range(len(chain))]
        for i in range(len(chain) - 1, 0, -1):
            p = os.path.join(self.stage_dir, keys[i - 1] + '.npy')
            if os.path.exists(p):
                try:
                    y = np.load(p)
                    if y.shape == x.shape:
                        start = i
                        os.utime(p, None)
                        break
                    y = x
                except Exception:
                    y = x
        for i in range(start, len(chain)):
            if progress:
                t = chain[i].get('type', '')
                progress(i / max(len(chain), 1), fxdefs.PLUGINS.get(t, {}).get('name', t))
            y = fxdsp.process(y, sr, chain[i], ctx)
            if len(chain) > 1 and i < len(chain) - 1 and chain[i].get('on', True):
                try:
                    np.save(os.path.join(self.stage_dir, keys[i] + '.npy'), y)
                except OSError:
                    pass
        return y

    def prune_stages(self):
        try:
            fs = sorted((os.path.join(self.stage_dir, f) for f in os.listdir(self.stage_dir) if f.endswith('.npy')),
                        key=os.path.getmtime, reverse=True)
            for f in fs[STAGE_KEEP:]:
                os.remove(f)
        except OSError:
            pass

    # ------------------------------------------------------------------------------ renders
    def run(self):
        t0 = time.time()
        job = self.job
        renders = job.get('renders') or []
        total = len(renders) + (1 if job.get('sfx') else 0) + (2 if job.get('viz') else 0)
        done = 0
        files = {}
        processed = {}
        for r in renders:
            self.st('fx', done / max(total, 1), 'Audio FX: %s' % r['lane'].title())
            out = r['out']
            if os.path.exists(out):
                files[r['lane']] = out
                done += 1
                if not job.get('viz'):
                    continue
                y, sr = audio_io.load(out, tmpdir=self.tmp)
                y = fxdsp.stereo(y)
                processed[r['lane']] = (y, sr)
                continue
            else:
                x, sr = self.load(r['role'])
                y = self.process(x, sr, r['chain'], _src_sig(r['src']),
                                 lambda f, nm, d=done: self.st('fx', (d + f) / max(total, 1),
                                                                'Audio FX: %s · %s' % (r['lane'].title(), nm)))
                audio_io.write_wav(out, y, sr, bits=32)
            files[r['lane']] = out
            processed[r['lane']] = (y, sr)
            done += 1
        sfx_res = None
        sfx_audio = None
        if job.get('sfx'):
            self.st('fx', done / max(total, 1), 'SFX track')
            sfx_audio, sfx_res = self.render_sfx(job['sfx'])
            done += 1
        viz_res = None
        if job.get('viz'):
            self.st('fx', done / max(total, 1), 'Visuals: listening to the processed sound')
            viz_res = self.visuals(job['viz'], processed, sfx_audio)
        self.prune_stages()
        return {'files': files, 'sfx': sfx_res, 'viz': viz_res, 'elapsed': round(time.time() - t0, 2)}

    def render_sfx(self, spec):
        mix, sr = self.load('MIX') if 'MIX' in self.paths and self.paths['MIX'] else \
            self.load(next(r for r, p in self.paths.items() if p))
        n = len(mix)
        ctx = self.ctx(sr, n)
        y, hits = fxsynth.render_track(spec.get('events') or [], ctx)
        places = {ev['id']: fxsynth.placements(ev, ctx) for ev in spec.get('events') or [] if ev.get('id')}
        if spec.get('chain'):
            y = self.process(y, sr, spec['chain'], _h('sfx', spec.get('events')))
        out = spec.get('out')
        if out:
            audio_io.write_wav(out, y, sr, bits=32)
        return (y, sr, hits), {'file': out, 'places': places, 'hits': hits}

    # ------------------------------------------------------------------------------ visuals
    def originals_refs(self, roles):
        """Normalization of the original analysis per source (cached in fx_dir/refs.json)."""
        specs = self.specs()
        key = _h([_src_sig(self.paths.get(r) or '') for r in sorted(self.paths)], specs)
        path = os.path.join(self.fx_dir, 'refs.json')
        cache = {}
        try:
            cache = json.load(open(path))
        except Exception:
            cache = {}
        if cache.get('key') != key:
            cache = {'key': key, 'roles': {}}
        out = cache['roles']
        need = [r for r in roles if r not in out]
        for r in need:
            x, sr = self.load(r)
            src = channels.Source(r, x, sr)
            o = {}
            vizdata.spectrum(src, self.fps, self.n_frames, out=o)
            ch_refs = {}
            mine = [s for s in specs if s.get('source') == r and s['kind'] in ('HITS', 'LEVEL', 'GATE')]
            have = {r: src}
            for fs in channels.floor_sources(mine):        # a drum piece's hit floor: the whole drums stem
                if fs != r and self.paths.get(fs):
                    have[fs] = channels.Source(fs, *self.load(fs))
            channels.compute(mine, have, self.fps, self.n_frames, self.beats(), out_refs=ch_refs)
            br = {}
            wsr = float(self.info.get('wave_sr', vizdata.WAVE_SR))
            if r == 'MIX':
                vizdata.brightness(src, self.fps, self.n_frames, out=br)
                pk = vizdata.stereo_waveform(x, sr, wsr, with_peak=True)[2]
            else:
                pk = vizdata.waveform(src.mono, sr, wsr, with_peak=True)[1]
            out[r] = {'spec': o['ref'], 'chan': ch_refs, 'bright': br, 'peak': float(pk)}
            src.free()
        try:
            with open(path, 'w') as f:
                json.dump(cache, f)
        except OSError:
            pass
        return out

    def specs(self):
        out = []
        for nm, m in (self.info.get('channels') or {}).items():
            if (m.get('kind') in ('HITS', 'LEVEL', 'GATE') and 'low' in m and 'high' in m) or m.get('kind') == 'ACC':
                out.append({k: v for k, v in m.items() if k not in ('hits', 'hit_times', 'hit_strengths')})
        return out

    def beats(self):
        b = dict(self.info.get('beats', {}))
        b.setdefault('beat_times', [])
        b.setdefault('beat0_index', 0)
        return b

    def render_tracks(self, tracks):
        """The audio tracks you dropped in, each placed into a song-length buffer -> {key: (y [n, 2], sr)}."""
        out = {}
        if not tracks:
            return out
        ref, sr = self.load('MIX') if self.paths.get('MIX') else self.load(next(r for r, p in self.paths.items() if p))
        n = len(ref)
        cache = {}
        for t in tracks:
            y = np.zeros((n, 2), np.float32)
            for path, start, off, dur in t.get('regions') or []:
                if path not in cache:
                    try:
                        x, xsr = audio_io.load(path, tmpdir=self.tmp)
                        x = fxdsp.stereo(x)
                        if int(xsr) != int(sr):
                            x = np.stack([dsp.resample(x[:, c], xsr, sr) for c in range(2)], axis=1)
                        cache[path] = x.astype(np.float32)
                    except Exception as e:
                        print('Mixxer: audio track file', path, e)
                        cache[path] = None
                x = cache[path]
                if x is None:
                    continue
                a = int(round(off * sr))
                b = min(len(x), a + int(round(dur * sr)))
                s0 = int(round(start * sr))
                if b <= a or s0 >= n:
                    continue
                seg = x[a:b]
                if s0 < 0:
                    seg, s0 = seg[-s0:], 0
                m = min(len(seg), n - s0)
                y[s0:s0 + m] += seg[:m]
            out[t['key']] = (y, sr)
        return out

    def visuals(self, V, processed, sfx_audio):
        monitor = V.get('monitor', 'MIX')
        heard = V.get('heard') or {}
        follow = V.get('follow', True)
        track_audio = self.render_tracks(V.get('tracks'))
        roles = {channel_base(r): r for r in self.paths if self.paths.get(r)}
        lanes = list(roles.keys())
        stems = [ln for ln in lanes if ln != 'mix']
        eff = {}        # lane -> ('orig' | 'zero' | (audio, sr))
        if monitor == 'STEMS':
            for ln in stems:
                if not heard.get(ln, True):
                    eff[ln] = 'zero'
                elif ln in processed:
                    eff[ln] = processed[ln]
                else:
                    eff[ln] = 'orig'
        else:
            mix_on = heard.get('mix', True)
            if 'mix' in roles:
                eff['mix'] = 'zero' if not mix_on else processed.get('mix', 'orig')
            mixchain = V.get('mixchain') or []
            for ln in stems:
                if not mix_on:
                    eff[ln] = 'zero'
                elif mixchain:
                    x, sr = self.load(roles[ln])
                    eff[ln] = (self.process(x, sr, mixchain, _src_sig(self.paths[roles[ln]])), sr)
                else:
                    eff[ln] = 'orig'
        pl = [ln for ln in stems if ln in DRUM_LANES]
        if monitor == 'STEMS' and pl and 'drums' in eff and any(eff[ln] != 'orig' for ln in pl):
            # drum pieces (Split Drums): the Drums track is their folder, its visuals are the pieces you hear
            acc, sr0 = None, None
            for ln in pl:
                e = eff[ln]
                if e == 'zero':
                    continue
                a, sr = self.load(roles[ln]) if e == 'orig' else e
                if acc is None:
                    acc, sr0 = a.astype(np.float32).copy(), sr
                else:
                    m = min(len(acc), len(a))
                    acc[:m] += a[:m]
            eff['drums'] = (acc, sr0) if acc is not None else 'zero'
        if not follow:
            eff = {}              # Visuals Follow off: the song's lanes keep the originals
        sfx_eff = None
        if sfx_audio is not None and follow:
            if heard.get('sfx', True):
                sfx_eff = (sfx_audio[0], sfx_audio[1])
        if follow:                # the audio tracks you hear join the mix the visualizers read, like the SFX
            for k, (y, sr) in track_audio.items():
                if heard.get(k, True):
                    if sfx_eff is None:
                        sfx_eff = (y.copy(), sr)
                    else:
                        m = min(len(sfx_eff[0]), len(y))
                        a0 = sfx_eff[0].copy()
                        a0[:m] += y[:m]
                        sfx_eff = (a0, sfx_eff[1])
        if not follow:
            pass
        elif monitor == 'STEMS' and 'mix' in roles:
            changed = any(e != 'orig' for e in eff.values()) or sfx_eff is not None
            if changed:
                acc, sr0 = None, None
                # with drum pieces (Split Drums) the pieces are what plays: the drums stem isn't added again
                pieces = any(ln in DRUM_LANES for ln in stems)
                for ln in stems:
                    if pieces and ln == 'drums':
                        continue
                    e = eff[ln]
                    if e == 'zero':
                        continue
                    a, sr = self.load(roles[ln]) if e == 'orig' else e
                    if acc is None:
                        acc, sr0 = a.astype(np.float32).copy(), sr
                    else:
                        m = min(len(acc), len(a))
                        acc[:m] += a[:m]
                if sfx_eff is not None:
                    a, sr = sfx_eff
                    if acc is None:
                        acc, sr0 = a.copy(), sr
                    else:
                        m = min(len(acc), len(a))
                        acc[:m] += a[:m]
                eff['mix'] = (acc, sr0) if acc is not None else 'zero'
            else:
                eff['mix'] = 'orig'
        elif monitor != 'STEMS' and sfx_eff is not None and eff.get('mix') != 'zero' and 'mix' in roles:
            a0, sr = self.load('MIX') if eff.get('mix') == 'orig' else eff['mix']
            a = a0.copy()
            m = min(len(a), len(sfx_eff[0]))
            a[:m] += sfx_eff[0][:m]
            eff['mix'] = (a, sr)
        todo = [ln for ln, e in eff.items() if e != 'orig']
        need = [roles[ln] for ln in todo if ln in roles and eff[ln] != 'zero']
        if not (self.info.get('spectrum') or {}).get('refs'):
            need = list(roles.values())       # cached for Blender: instant mute / solo spectra (fx.instant_mix)
        refs = self.originals_refs(need)
        arrays = {}
        specs = self.specs()
        peaks = self.info.get('wave_peaks') or {}
        nf = self.n_frames
        B = int((self.info.get('spectrum') or {}).get('bands', vizdata.N_BANDS))
        wave_sr = float(self.info.get('wave_sr', vizdata.WAVE_SR))
        nw = int(np.ceil(self.duration * wave_sr))
        changed_ch = []
        hit_meta = {}
        for i, ln in enumerate(todo):
            self.st('fx', 0.75 + 0.2 * i / max(len(todo), 1), 'Visuals: %s' % ln.title())
            role = roles.get(ln)
            mine = [s for s in specs if s.get('source') == role and s['kind'] in ('HITS', 'LEVEL', 'GATE')]
            if eff[ln] == 'zero':
                arrays['spec_' + ln] = np.zeros((nf, B), np.float16)
                if ln == 'mix':
                    for k in ('wave_mix', 'wave_mix_l', 'wave_mix_r'):
                        arrays[k] = np.zeros(nw, np.float16)
                    for k in ('bright', 'width'):
                        arrays['ch_' + k] = np.zeros(nf, np.float32)
                else:
                    arrays['wave_' + ln] = np.zeros(nw, np.float16)
                for s in mine:
                    arrays['ch_' + s['name']] = np.zeros(nf, np.float32)
                    changed_ch.append(s['name'])
                continue
            a, sr = eff[ln]
            src = channels.Source(role, a, sr)
            rf = refs.get(role, {})
            sp, _ = vizdata.spectrum(src, self.fps, nf, ref=rf.get('spec'))
            arrays['spec_' + ln] = sp.astype(np.float16)
            if ln == 'mix':
                pk = peaks.get('mix')
                L, R = vizdata.stereo_waveform(a, sr, wave_sr, peak=pk)
                arrays['wave_mix_l'], arrays['wave_mix_r'] = L.astype(np.float16), R.astype(np.float16)
                arrays['wave_mix'] = ((L + R) * 0.5).astype(np.float16)
                arrays['ch_bright'] = vizdata.brightness(src, self.fps, nf, refs=rf.get('bright') or None)
                arrays['ch_width'] = vizdata.stereo_width(a, sr, self.fps, nf)
            else:
                w = vizdata.waveform(src.mono, sr, wave_sr, peak=peaks.get(ln))
                arrays['wave_' + ln] = w.astype(np.float16)
            if mine:
                vals, meta = channels.compute(mine, {role: src}, self.fps, nf, self.beats(), refs=rf.get('chan'))
                for k, v in vals.items():
                    arrays['ch_' + k] = np.asarray(v, np.float32)
                    changed_ch.append(k)
                hit_meta.update({k: m for k, m in meta.items() if m.get('kind') == 'HITS'})
            src.free()
        # running totals of hit channels that changed (kick -> kick_acc), exactly like the analysis
        for s in specs:
            if s['kind'] == 'ACC' and s.get('source') in changed_ch:
                m = hit_meta.get(s['source'])
                if m is not None:
                    arrays['ch_' + s['name']] = channels.accumulate(
                        np.asarray(m.get('hit_times', []), np.float64), np.asarray(m.get('hit_strengths', []),
                                                                                   np.float64), self.fps,
                        nf).astype(np.float32)
                else:
                    arrays['ch_' + s['name']] = np.zeros(nf, np.float32)
        # the SFX track's own channels
        if sfx_audio is not None:
            y, sr, hits = sfx_audio
            heard_sfx = heard.get('sfx', True)
            src = channels.Source('SFX', y, sr)
            lv, _, _ = channels.level_curve(src, 20.0, 20000.0, self.fps, nf, 0.01, 0.25, 1.2, 36.0, ref=-6.0)
            hs = channels.hit_envelope(np.array([h[0] for h in hits]), np.array([h[1] for h in hits]), self.fps,
                                       nf, 0.0, 0.3)
            sp, _ = vizdata.spectrum(src, self.fps, nf)
            w = vizdata.waveform(src.mono, sr, wave_sr, peak=0.5)
            z = 0.0 if not heard_sfx else 1.0
            arrays['ch_sfx'] = (lv * z).astype(np.float32)
            arrays['ch_sfx_hit'] = (hs * z).astype(np.float32)
            arrays['spec_sfx'] = (sp * z).astype(np.float16)
            arrays['wave_sfx'] = (w * z).astype(np.float16)
        # the audio tracks' own channels: a level and the hits (detected like a stem's), waveform, spectrum
        for k, (y, sr) in track_audio.items():
            on = 0.0 if (follow and not heard.get(k, True)) else 1.0
            role = 'AUD_' + k
            src = channels.Source(role, y, sr)
            tspecs = [channels._spec(k, 'LEVEL', role), channels._spec(k + '_hit', 'HITS', role, 40, 16000,
                                                                       release=0.2, min_rise=3.0, min_gap=0.08)]
            vals, _ = channels.compute(tspecs, {role: src}, self.fps, nf, self.beats())
            for nm in (k, k + '_hit'):
                if nm in vals:
                    arrays['ch_' + nm] = (np.asarray(vals[nm], np.float32) * on).astype(np.float32)
            sp, _ = vizdata.spectrum(src, self.fps, nf)
            arrays['spec_' + k] = (sp * on).astype(np.float16)
            arrays['wave_' + k] = (vizdata.waveform(src.mono, sr, wave_sr, peak=0.5) * on).astype(np.float16)
            src.free()
        np.savez(V['out'], **arrays)
        return {'file': V['out'], 'keys': sorted(arrays.keys()), 'lanes': todo}


def run(job, st):
    """pipeline entry: st(stage, progress, message, done=False, error=None, result=None)."""
    J = Job(job, lambda stage, f, msg: st(stage, f, msg))
    res = J.run()
    return res


def is_analysis_compatible():
    return analyze.VERSION >= 1
