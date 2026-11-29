"""The song for the Beat Lights engine: each block's beat grid on the song's own clock, the stems' hits, notes and
levels, and the clock rule.

The clock: times are seconds from the song's start (as transport.beat_times, bake.channel_hits and the analysis give
them); frame index 0 is transport.start_frame(scene). A hit at t lands on frame index floor(t * fps + 1e-6): 0-42 ms
early at 24 fps, never late (transport.frame_at rounds: never used for hits). A block runs from the frame at or
before its first bar line to the frame before its end. Songs at 30 fps (StemSync scenes) work the same: the engine
works in seconds.

A stem the song lacks falls back to the grid (kick on beats 1 and 3, snare on 2 and 4, hats on the 8ths, bass and
guitar on the beats), and the Inspector says so.
"""
import math
import time

import numpy as np

STEM_NEEDS = {          # what a template listens to (its own trigger), for the Inspector's note and the fallbacks
    'L2': ('kick', 'snare'), 'L9': ('bass',), 'L10': ('kick',), 'L11': ('bass',), 'L12': ('vocals',),
    'L13': ('hats',), 'L14': ('toms', 'kick'), 'L16': ('snare',), 'L17': ('cymbals',), 'L18': ('snare',),
    'L22': ('guitar',), 'K1': ('kick', 'snare', 'hats'), 'K2': ('kick', 'snare', 'hats', 'bass', 'vocals'),
    'K3': ('kick', 'snare', 'vocals')}
NO_FALLBACK = ('L12', 'L22')     # nothing to fall back on: greyed out where the song lacks their stem
TRIGGER_CHANNEL = {'KICK': 'kick', 'SNARE': 'snare', 'HATS': 'hats', 'TOMS': 'toms', 'CYMBALS': 'cymbals',
                   'BASS': 'bass_hit', 'GUITAR': 'guitar_hit', 'KEYS': 'keys_hit', 'OTHER': 'other_hit'}
LEVELS = ('bass', 'vocals', 'guitar', 'keys', 'drums')


def _mx():
    """Mixxer's bake and transport (imported when used, so the pure parts here run without Blender)."""
    from .. import bake, transport
    return bake, transport


def fps(scene):
    return float(_mx()[1].fps(scene))


def frame_index(t, fps_):
    """The frame index (from the song's start) a hit at t seconds lands on: floor, never late."""
    return int(math.floor(float(t) * float(fps_) + 1e-6))


def block_span(scene, b0, b1):
    """(first frame index, frame index after the last) of a block on bars b0..b1."""
    from .. import sectioncams as SCM
    f = fps(scene)
    t0, t1 = SCM.bar_time(scene, b0), SCM.bar_time(scene, b1)
    return max(0, frame_index(t0, f)), max(0, frame_index(t1, f))


# ------------------------------------------------------------------------------------ the grid
def song_beats(scene):
    """The song's beats (seconds) and the indices of its bar lines into them (a tempo map's too)."""
    bake, transport = _mx()
    bt, _b0 = transport.beat_times(scene)
    bt = [float(x) for x in bt]
    downs = sorted(int(x) for x in transport.downbeats(scene))
    if len(bt) < 2:                                   # (no beats: a steady grid from the song's tempo)
        info = (bake.song_cached(scene) or {}).get('beats') or {}
        bpm = float(info.get('bpm', 120.0) or 120.0)
        t0 = float(info.get('beat0_time', 0.0) or 0.0)
        dur = float((bake.song_cached(scene) or {}).get('duration', 240.0) or 240.0)
        q = transport.bpb(scene)
        k0 = -int(t0 * bpm / 60.0) - 1
        bt = [t0 + k * 60.0 / bpm for k in range(k0, int(dur * bpm / 60.0) + 4)]
        downs = [i for i in range(len(bt)) if (i + k0) % q == 0]
    return bt, downs


def block_beats(scene, b0, b1):
    """(beat times, bar line indices into them) for a block: the song's beats from its first bar line to the beat that
    closes it (at or past its end), on the song's own clock (never shifted), so no step starts after the block. A
    block that starts mid-bar starts on a short bar of its own."""
    from .. import sectioncams as SCM
    bt, downs = song_beats(scene)
    t0, t1 = SCM.bar_time(scene, b0), SCM.bar_time(scene, b1)
    i0 = max(0, int(np.searchsorted(bt, t0 - 1e-4, side='left')))
    i1 = min(len(bt) - 1, int(np.searchsorted(bt, t1 - 1e-4, side='left')))
    if i1 <= i0:
        i1 = min(len(bt) - 1, i0 + 1)
    times = bt[i0:i1 + 1]
    dn = [d - i0 for d in downs if i0 <= d <= i1]
    if not dn or dn[0] != 0:
        dn = [0] + dn
    return times, dn


# ------------------------------------------------------------------------------------ the stems
def _hits(scene, name):
    try:
        return [(float(t), float(w)) for t, w in _mx()[0].channel_hits(scene, name)]
    except Exception:
        return []


def _strength(w):
    return min(1.0, 0.45 + 0.55 * float(w))


def drum_hits(scene, name):
    """A drum's hits [(t, strength 0.45..1)] (as the cameras' lights map them), or [] when the song has none."""
    return [(t, _strength(w)) for t, w in _hits(scene, name)]


def crashes(scene, beat_s=0.5):
    """The cymbals' hits strong enough to be crashes (0.6 or more), at least a beat apart (Split Drums)."""
    out = []
    for t, w in _hits(scene, 'cymbals'):
        s = _strength(w)
        if s >= 0.6 and (not out or t - out[-1][0] >= beat_s):
            out.append((t, s))
    return out


def tom_hits(scene):
    """The toms' hits [(t, strength, 0 high .. 2 floor)] (toms_in_fills)."""
    return toms_in_fills(_hits(scene, 'toms'))


def toms_in_fills(hs):
    """[(t, w)] tom hits -> [(t, strength, 0 high .. 2 floor)]: a fill (hits under 0.3 s apart) runs high to low, so a
    hit's place in its fill (in thirds) says which tom; a lone hit is the middle tom."""
    out, run = [], []

    def flush():
        n = len(run)
        for k, (t, w) in enumerate(run):
            out.append((t, _strength(w), min(2, int(3 * k / max(n, 1))) if n > 1 else 1))
        del run[:]
    for t, w in hs:
        if run and t - run[-1][0] >= 0.3:
            flush()
        run.append((t, w))
    flush()
    return out


def bass_notes(scene):
    """[(t, strength 0.6..1, MIDI)]: Bass Notes' notes when the song has them, else the bass hits with the
    bass_pitch channel as the pitch (only the order matters)."""
    try:
        from .. import songnotes
        res = songnotes.load(songnotes.song_dir(scene))
        notes = (res or {}).get('sources', {}).get((res or {}).get('use', ''), {}).get('notes') or []
        if notes:
            amps = [float(n[3]) for n in notes]
            lo, hi = min(amps), max(amps)
            return [(float(n[0]), 0.6 + 0.4 * ((float(n[3]) - lo) / (hi - lo) if hi > lo else 1.0), int(n[2]))
                    for n in notes]
    except Exception:
        pass
    hs = _hits(scene, 'bass_hit')
    if not hs:
        return []
    pitch = channel_at(scene, 'bass_pitch', [t for t, _w in hs])
    return [(t, 0.6 + 0.4 * min(1.0, float(w)), int(round(36 + 24 * p)) if p is not None else 40)
            for (t, w), p in zip(hs, pitch)]


def channel_at(scene, name, times):
    """A channel's per-frame value at these times (seconds), or Nones when the song has no such channel."""
    v = _channel(scene, name)
    if v is None:
        return [None] * len(times)
    f = fps(scene)
    return [float(v[min(max(frame_index(t, f), 0), len(v) - 1)]) for t in times]


def _channel(scene, name):
    import bpy
    ob = bpy.data.objects.get('MX_DATA_Chan')
    a = ob.data.attributes.get('ch_' + name) if ob is not None and ob.type == 'MESH' else None
    if a is None:
        return None
    v = np.empty(len(a.data), dtype=np.float32)
    a.data.foreach_get('value', v)
    return v


def level(scene, name, n):
    """A channel's level 0..1 on frame indices 0..n-1 (its value over its 99th percentile), or None."""
    v = _channel(scene, name)
    if v is None or not len(v):
        return None
    top = float(np.percentile(v, 99)) or 1.0
    idx = np.clip(np.arange(n), 0, len(v) - 1)
    return np.clip(v[idx] / max(top, 1e-6), 0.0, 1.0)


def vocal_phrases(scene, beat_s=0.5):
    """[(t0, t1)] while the vocals sing (vocals_gate over 0.5): gaps under half a beat joined, spans under a beat
    dropped."""
    v = _channel(scene, 'vocals_gate')
    if v is None or not len(v):
        return []
    return phrases_from_gate(v, fps(scene), beat_s)


def phrases_from_gate(v, f, beat_s=0.5):
    """[(t0, t1)] from a gate per frame (over 0.5: singing) at f frames a second: gaps under half a beat joined, spans
    under a beat dropped."""
    on = np.asarray(v) > 0.5
    spans, start = [], None
    for i, x in enumerate(on):
        if x and start is None:
            start = i
        elif not x and start is not None:
            spans.append([start / f, i / f])
            start = None
    if start is not None:
        spans.append([start / f, len(on) / f])
    joined = []
    for a, e in spans:
        if joined and a - joined[-1][1] < 0.5 * beat_s:
            joined[-1][1] = e
        else:
            joined.append([a, e])
    return [(a, e) for a, e in joined if e - a >= beat_s]


def vocal_notes(scene, phrases):
    """[(t, strength, MIDI)]: rises in the vocals level inside the phrases (0.15 s apart at least), 1.0 the phrase's
    first, 0.8 the rest (the pitch isn't known: 60)."""
    v = _channel(scene, 'vocals')
    if v is None or not len(v) or not phrases:
        return []
    f = fps(scene)
    out = []
    for a, e in phrases:
        i0, i1 = max(1, frame_index(a, f)), min(len(v) - 1, frame_index(e, f))
        last = -1e9
        first = True
        for i in range(i0, i1):
            if v[i] - v[i - 1] > 0.06 * max(float(np.max(v[i0:i1 + 1])), 1e-6) and i / f - last >= 0.15:
                out.append((i / f, 1.0 if first else 0.8, 60))
                last = i / f
                first = False
    return out


def guitar_hits(scene):
    for name in ('guitar_hit', 'synth_hit', 'keys_hit', 'other_hit'):
        hs = _hits(scene, name)
        if hs:
            return [(t, _strength(w)) for t, w in hs], name
    return [], ''


_HAS = {}


def has(scene, stem):
    """Whether the song has a stem's hits ('kick', 'snare', 'hats', 'toms', 'cymbals', 'bass', 'vocals', 'guitar')
    (looked up again after two seconds: the Inspector asks on every redraw)."""
    key = (scene.name, str(scene.get('mixxer_dir', '')), stem)
    now = time.time()
    c = _HAS.get(key)
    if c is not None and now - c[0] < 2.0:
        return c[1]
    v = _has(scene, stem)
    _HAS[key] = (now, v)
    return v


def _has(scene, stem):
    if stem == 'bass':
        return bool(bass_notes(scene))
    if stem == 'vocals':
        return _channel(scene, 'vocals_gate') is not None
    if stem == 'guitar':
        return bool(guitar_hits(scene)[0])
    if stem == 'cymbals':
        return bool(_hits(scene, 'cymbals'))
    return bool(_hits(scene, stem))


def missing(scene, code):
    """The stems a template (or kit) listens to that the song lacks."""
    return [s for s in STEM_NEEDS.get(code, ()) if not has(scene, s)]


def grid_fallback(times, downs, kind):
    """Hits on the grid for a stem the song lacks: kick on beats 1 and 3, snare on 2 and 4, hats on the 8ths, bass
    and guitar on the beats ([(t, strength)])."""
    out = []
    bar_start = {d for d in downs}
    k = 0
    for i, t in enumerate(times):
        if i in bar_start:
            k = 0
        if kind == 'kick' and k % 2 == 0:
            out.append((t, 1.0 if k == 0 else 0.8))
        elif kind == 'snare' and k % 2 == 1:
            out.append((t, 0.85))
        elif kind == 'hats':
            out.append((t, 0.55))
            if i + 1 < len(times):
                out.append((0.5 * (t + times[i + 1]), 0.45))
        elif kind in ('bass', 'guitar'):
            out.append((t, 0.8))
        k += 1
    return out


def clip(hits, t0, t1):
    """The hits (tuples starting with t) from t0 up to, not including, t1."""
    return [h for h in hits if t0 - 1e-6 <= h[0] < t1 - 1e-6]


def stems_for(scene, code, b0, b1, times, downs, n):
    """The engine's `stems` for a block (times in seconds on the song's clock, only the block's own; levels per frame
    index 0..n-1), with the grid standing in for any stem the song lacks. -> (stems, the stems that fell back to the
    grid)."""
    from .. import sectioncams as SCM
    t0, t1 = SCM.bar_time(scene, b0), SCM.bar_time(scene, b1)
    st, fell = _stems(scene, code, b0, b1, times, downs, n)
    for k in ('kick', 'snare', 'hats', 'crash', 'toms', 'bass_notes', 'vocal_notes', 'guitar_hits'):
        st[k] = clip(st.get(k) or [], t0, t1)
    st['vocal_phrases'] = [(max(a, t0), min(e, t1)) for a, e in st.get('vocal_phrases') or [] if e > t0 and a < t1]
    return st, fell


def _stems(scene, code, b0, b1, times, downs, n):
    from .. import sectioncams as SCM
    fell = []
    st = {}
    for name in ('kick', 'snare', 'hats'):
        hs = drum_hits(scene, name)
        if not hs:
            hs = grid_fallback(times, downs, name)
            fell.append(name)
        st[name] = hs
    beat_s = 60.0 / max(1.0, float(((_mx()[0].song_cached(scene) or {}).get('beats') or {}).get('bpm', 120.0) or 120.0))
    st['crash'] = crashes(scene, beat_s)
    st['toms'] = tom_hits(scene)
    bn = bass_notes(scene)
    if not bn:
        bn = [(t, s, 40) for t, s in grid_fallback(times, downs, 'bass')]
        fell.append('bass')
    st['bass_notes'] = bn
    ph = vocal_phrases(scene, beat_s)
    st['vocal_phrases'] = ph
    st['vocal_notes'] = vocal_notes(scene, ph)
    gh, _src = guitar_hits(scene)
    if not gh:
        gh = grid_fallback(times, downs, 'guitar')
        fell.append('guitar')
    st['guitar_hits'] = gh
    st['drop'] = SCM.bar_time(scene, b1)
    lv = {}
    for name in LEVELS:
        a = level(scene, name, n)
        lv[name] = a if a is not None else np.zeros(n, dtype=np.float32)
    st['levels'] = lv
    return st, fell


def trigger_events(scene, trigger):
    """[(t, strength)] for a block's trigger (a stem's hits), or None for its own (the template's)."""
    ch = TRIGGER_CHANNEL.get(trigger)
    if ch is None:
        return None
    if trigger == 'BASS':
        return [(t, s) for t, s, _m in bass_notes(scene)]
    return [(t, _strength(w)) for t, w in _hits(scene, ch)]
