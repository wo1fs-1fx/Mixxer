"""How fast the song feels, in Blender: the per-song feel settings, the intensity / feel / feel_bar channels on
AUDIO_CTRL and MX_DATA_Chan, Feel-based timing for the cameras, and the panels, menus and operators for it.
The measuring itself is engine/feel.py (numpy).

Per song, in its cache folder next to analysis.json (analysis.json and arrays.npz are never written here):
  feel.json  the song's switch and choices: timing (Feel-based timing), norm (Song / Absolute), weights, overrides
             {section start: 0.5 / 1 / 2}, marks {section start: SLOW / MEDIUM / FAST}, plus what was measured
             (sig: what it was measured from; result: the parts, the sections, the comparison)
  feel.npz   the three channels and the mix's onsets (so a new override or weight is instant)
The scene keeps a copy of both in scene['mixxer_feel'] (the panels and the cameras read it; it is also there when
the cache folder isn't).

Songs analysed before this version have no feel.json: the first time their feel is measured, timing is off, so
they behave exactly as before until Feel-based timing is switched on. A song analysed from now on has timing on
(the analysis job leaves a feel.json with timing on in a new song's folder).
"""
import hashlib
import json
import os
import time

import bpy
import numpy as np
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, StringProperty

from . import bake
from .engine import feel as FE

FEEL_JSON, FEEL_NPZ = 'feel.json', 'feel.npz'
DEFAULTS = 'feel_defaults.json'         # in the cache folder: Make Default for New Songs
CHANNELS = ('intensity', 'feel', 'feel_bar')
STATE = 'mixxer_feel'
META = {'intensity': {'name': 'intensity', 'kind': 'FEEL', 'source': 'feel'},
        'feel': {'name': 'feel', 'kind': 'FEEL', 'source': 'feel'},
        'feel_bar': {'name': 'feel_bar', 'kind': 'FEEL', 'source': 'feel'}}
FACTOR_ITEMS = [('0', 'Auto', 'Mixxer decides from the drums and the tempo'),
                ('1', 'As tracked', 'Feels like the tracked tempo'),
                ('0.5', 'Half time', 'Feels half as fast as the tracked tempo'),
                ('2', 'Double time', 'Feels twice as fast as the tracked tempo')]
MARK_ITEMS = [('NONE', 'Not marked', 'No mark for this section'), ('SLOW', 'Slow', 'This section feels slow'),
              ('MEDIUM', 'Medium', 'This section feels medium'), ('FAST', 'Fast', 'This section feels fast')]
TIER_TEXT = {'low': 'calm', 'mid': 'medium', 'high': 'frantic'}
_GUARD = {'on': False}
_CACHE = {'s': None, 'v': None}
PENDING = {'t': 0.0, 'cameras': False}
STATUS = {'text': '', 't': 0.0}


# ====================================================================================== where things are
def song_dir(scene):
    d = scene.get('mixxer_dir', '') if scene is not None else ''
    return bpy.path.abspath(d) if d else ''


def _jload(p):
    try:
        with open(p) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _jsave(p, d):
    tmp = p + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(d, f, indent=1, default=float)
    os.replace(tmp, p)


def load_settings(d):
    """A song's feel.json, or None (a song analysed before Mixxer measured feel)."""
    return _jload(os.path.join(d, FEEL_JSON)) if d else None


def defaults_path(scene):
    from . import paths
    try:
        root = bpy.path.abspath(scene.mixxer.cache_dir) or paths.DEFAULT_CACHE
    except Exception:
        root = paths.DEFAULT_CACHE
    return os.path.join(root, DEFAULTS)


def defaults(scene):
    """The weights and scale you made the default for new songs (Make Default), or Mixxer's own."""
    d = _jload(defaults_path(scene)) or {}
    return {'weights': FE.weights_of(d.get('weights')), 'norm': d.get('norm') if d.get('norm') in FE.NORMS
            else 'SONG'}


def _settings_for(scene, d, info=None, prefer_scene=False):
    """The song's settings: its feel.json, or (a song analysed before) new ones with Feel-based timing off.
    prefer_scene: the scene's copy when it is this song's (an undo in the scene wins over the file; a new drop or
    analysis reads the file)."""
    st = None
    if prefer_scene and scene is not None:
        ss = state(scene)
        if ss.get('settings') and ss.get('dir') == d:
            st = dict(ss['settings'])
    if st is None:
        st = load_settings(d)
    if st is None:
        st = {'version': FE.VERSION, 'timing': False, 'origin': 'analysed before'}
    st.setdefault('timing', False)
    if not st.get('weights') or st.get('norm') not in FE.NORMS:
        df = defaults(scene) if scene is not None else {'weights': dict(FE.WEIGHTS), 'norm': 'SONG'}
        if not st.get('weights'):
            st['weights'] = df['weights']
        if st.get('norm') not in FE.NORMS:
            st['norm'] = df['norm']
    st.setdefault('overrides', {})
    st.setdefault('marks', {})
    return st


def _file_sig(p):
    try:
        s = os.stat(p)
        return [int(s.st_mtime_ns), int(s.st_size)]
    except OSError:
        return [0, 0]


def signature(d, st):
    """What the channels are made from: the analysis files, the scale, the weights, the overrides."""
    key = [FE.VERSION, _file_sig(os.path.join(d, 'analysis.json')), _file_sig(os.path.join(d, 'arrays.npz')),
           st.get('norm'), FE.weights_of(st.get('weights')), sorted((st.get('overrides') or {}).items())]
    return hashlib.md5(json.dumps(key, sort_keys=True, default=float).encode()).hexdigest()[:16]


def _load_npz(d):
    p = os.path.join(d, FEEL_NPZ)
    try:
        z = np.load(p)
        out = {k: z['ch_' + k] for k in CHANNELS if 'ch_' + k in z.files}
        on = z['onsets'] if 'onsets' in z.files else None
        z.close()
        return (out if len(out) == len(CHANNELS) else None), on
    except Exception:
        return None, None


def _save_npz(d, channels, onsets):
    tmp = os.path.join(d, 'feel.tmp.npz')
    np.savez(tmp, onsets=np.asarray(onsets, dtype=np.float64),
             **{'ch_' + k: np.asarray(v, dtype=np.float32) for k, v in channels.items()})
    os.replace(tmp, os.path.join(d, FEEL_NPZ))


# ====================================================================================== the scene's copy
def state(scene):
    """{'settings', 'result', 'sig', 'dir'} kept in the scene (parsed once per change), or {}."""
    s = scene.get(STATE) if scene is not None else None
    if not s:
        return {}
    if _CACHE['s'] == s:
        return _CACHE['v']
    try:
        v = json.loads(s)
    except Exception:
        v = {}
    _CACHE['s'], _CACHE['v'] = s, v
    return v


def _set_state(scene, st):
    scene[STATE] = json.dumps(st, default=float)


def measured(scene):
    return bool(state(scene).get('result'))


def timing_on(scene):
    """Feel-based timing for this song (off for songs analysed before, until you switch it on)."""
    return bool((state(scene).get('settings') or {}).get('timing'))


def sections(scene):
    return (state(scene).get('result') or {}).get('sections') or []


def units(scene):
    return (state(scene).get('result') or {}).get('units') or []


def section_row(scene, sec):
    """The measured row of a section (by its start), or None."""
    t = float(sec['start']) if isinstance(sec, dict) else float(sec)
    best = None
    for r in sections(scene):
        if abs(float(r['start']) - t) < 0.25:
            best = r
            break
    return best


def feel_at(scene, t, t1=None):
    """The feel (0.5 half time, 1, 2 double time) of the part of the song at time t (s); with t1, the part covering
    most of t..t1. 1 when it isn't measured."""
    us = units(scene)
    if not us:
        return 1.0
    if t1 is None:
        for u in us:
            if float(u['start']) - 1e-3 <= t < float(u['end']):
                return float(u.get('factor', 1.0))
        return 1.0
    best, cov = 1.0, 0.0
    for u in us:
        c = min(float(u['end']), t1) - max(float(u['start']), t)
        if c > cov:
            best, cov = float(u.get('factor', 1.0)), c
    return best


def section_feel(scene, sec):
    """(feel factor, intensity) of a section for the cameras: (1, 0.5) when it isn't measured."""
    r = section_row(scene, sec)
    if r is None:
        return 1.0, 0.5
    return float(r.get('factor', 1.0)), float(r.get('intensity', 0.5))


def report(scene):
    return (state(scene).get('result') or {}).get('report') or {}


# ====================================================================================== measuring and baking
def _channel_meta():
    return {k: dict(v) for k, v in META.items()}


def prepare(info, arrays, d, scene=None):
    """Before a song is baked (bake.bake): its intensity, feel and feel_bar into arrays and their meta into
    info['channels'], measured when they are missing or out of date. Returns the state to keep in the scene, or
    None (live mode, no folder, a failure: the song bakes as before)."""
    if not d or not os.path.isdir(d):
        return None
    try:
        st = _settings_for(scene, d, info)
        sig = signature(d, st)
        chans, onsets = _load_npz(d)
        res_sum = st.get('result') if st.get('sig') == sig else None
        if chans is None or res_sum is None or len(next(iter(chans.values()))) != int(info.get('n_frames', 0)):
            res = FE.compute(info, arrays, st, onsets=onsets)
            chans = res['channels']
            res_sum = FE.summary(res)
            st['sig'], st['result'], st['measured'] = sig, res_sum, time.strftime('%Y-%m-%d %H:%M')
            _save_npz(d, chans, res['raw'].get('onset_times', np.zeros(0)))
            _jsave(os.path.join(d, FEEL_JSON), st)
        for k, v in chans.items():
            arrays['ch_' + k] = np.asarray(v, dtype=np.float32)
        info.setdefault('channels', {}).update(_channel_meta())
        order = info.get('channel_order')
        if isinstance(order, list):
            for k in CHANNELS:
                if k not in order:
                    order.append(k)
        return {'settings': {k: v for k, v in st.items() if k not in ('result',)}, 'result': res_sum, 'sig': sig,
                'dir': d}
    except Exception as e:
        import traceback
        traceback.print_exc()
        print('Mixxer feel: not measured (%s)' % e)
        return None


def after_bake(scene, st):
    """bake.bake kept the song: the scene's copy of its feel, and the panel's settings."""
    if st is None:
        if STATE in scene.keys():
            del scene[STATE]
        return
    _set_state(scene, st)
    _ranges()
    load_props(scene)


def _ranges():
    ctrl = bpy.data.objects.get(bake.CTRL)
    if ctrl is None:
        return
    for k, lo, hi, desc in (('intensity', 0.0, 1.0, 'How intense the song is here (0 calm .. 1 most intense)'),
                            ('feel', 0.0, 2.0, 'How fast it feels against the tracked tempo: 0.5 half time, 1, '
                                               '2 double time'),
                            ('feel_bar', -1e6, 1e6, 'Bars counted at the felt speed (0 at bar 1)')):
        if k in ctrl.keys():
            try:
                ctrl.id_properties_ui(k).update(min=lo, max=hi, soft_min=max(lo, 0.0) if k != 'feel_bar' else -10.0,
                                                soft_max=hi if k != 'feel_bar' else 1000.0, description=desc)
            except Exception:
                pass


def _arrays_for(d, names):
    """The analysis arrays measuring needs (only those are read from arrays.npz)."""
    out = {}
    p = os.path.join(d, 'arrays.npz')
    if not os.path.exists(p):
        return out
    z = np.load(p)
    try:
        for k in z.files:
            if k in names or (k.startswith('ch_') and k[3:] in names):
                out[k] = z[k]
    finally:
        z.close()
    return out


NEED = ('loud_momentary', 'wave_mix', 'spec_mix', 'spec_bass', 'bar', 'beat', 'bright', 'bass', 'energy', 'drop',
        'build', 'mix', 'kick', 'snare', 'hats', 'toms', 'cymbals')


def _scene_arrays(scene):
    """Without a cache folder: the channels the scene holds (MX_DATA_Chan) and the mix waveform."""
    out = {}
    o = bpy.data.objects.get('MX_DATA_Chan')
    if o is not None and o.data is not None:
        n = len(o.data.vertices)
        for a in o.data.attributes:
            if a.name.startswith('ch_') and a.name[3:] in NEED:
                v = np.empty(n, np.float32)
                src = o.data.attributes.get('o_' + a.name) or a
                src.data.foreach_get('value', v)
                out[a.name] = v
    w = bpy.data.objects.get('MX_DATA_Wave')
    if w is not None and w.data is not None and w.data.attributes.get('wave_mix') is not None:
        a = w.data.attributes.get('o_wave_mix') or w.data.attributes['wave_mix']
        v = np.empty(len(w.data.vertices), np.float32)
        a.data.foreach_get('value', v)
        out['wave_mix'] = v
    return out


def measure(scene, cameras=None, quiet=False):
    """Measure the song's feel again now (new settings, sections or hits) and bake the channels: AUDIO_CTRL,
    MX_DATA_Chan, feel.npz / feel.json, the scene's copy. cameras: re-key the section cameras and the song orbit
    after (None: when Feel-based timing is on). -> the result summary, or None."""
    if scene is None or scene.get('mx_live') or not bake.song(scene):
        return None
    d = song_dir(scene)
    info = _jload(os.path.join(d, 'analysis.json')) if d else None
    have_dir = info is not None
    if info is None:
        info = dict(bake.song(scene) or {})
        info.setdefault('beats', {})
        from . import transport
        g = transport.grid_cache(scene)
        if len(g['bt']):
            info['beats'] = dict(info['beats'], beat_times=[float(x) for x in g['bt']],
                                 downbeats=[int(x) for x in g['downs']])
    secs = (bake.song(scene) or {}).get('sections') or info.get('sections') or []
    st_prev = state(scene).get('settings') or {}
    st = _settings_for(scene, d, info, prefer_scene=True) if have_dir else dict(st_prev)
    if not have_dir:
        st.setdefault('weights', dict(FE.WEIGHTS))
        st.setdefault('norm', 'SONG')
        st.setdefault('overrides', {})
        st.setdefault('marks', {})
        st.setdefault('timing', False)
    arrays = _arrays_for(d, NEED) if have_dir else _scene_arrays(scene)
    if have_dir and 'ch_bar' not in arrays and 'ch_beat' in arrays:
        bake._ensure_bar(info, arrays)
    _cached, onsets = _load_npz(d) if have_dir else (None, None)
    t0 = time.time()
    res = FE.compute(info, arrays, st, sections=secs, onsets=onsets)
    summ = FE.summary(res)
    meta = _channel_meta()
    bake.write_channels(scene, {k: res['channels'][k] for k in CHANNELS}, meta)
    _ranges()
    if have_dir:
        st['sig'] = signature(d, st)
        st['result'] = summ
        st['measured'] = time.strftime('%Y-%m-%d %H:%M')
        try:
            _save_npz(d, res['channels'], res['raw'].get('onset_times', np.zeros(0)))
            _jsave(os.path.join(d, FEEL_JSON), st)
        except OSError as e:
            print('Mixxer feel: could not keep it with the song (%s)' % e)
    _set_state(scene, {'settings': {k: v for k, v in st.items() if k != 'result'}, 'result': summ,
                       'sig': st.get('sig', ''), 'dir': d})
    load_props(scene)
    try:
        from . import audioview
        audioview.invalidate()
        audioview.tag_scopes()
    except Exception:
        pass
    if cameras is None:
        cameras = timing_on(scene)
    if cameras:
        apply_cameras(scene)
    if not quiet:
        STATUS.update(text='Feel measured in %.2f s' % (time.time() - t0), t=time.time())
    return summ


def refresh(scene, quiet=True, cameras=None):
    """After the sections, the hits or the grid changed: measure again if this scene has the feel channels.
    cameras: re-key the cameras after (None: when Feel-based timing is on; set_sections keys them itself)."""
    if scene is None or not measured(scene):
        return None
    try:
        return measure(scene, cameras=cameras, quiet=quiet)
    except Exception as e:
        print('Mixxer feel: refresh', e)
        return None


def apply_cameras(scene):
    """The cameras that use the feel: section cameras with Auto laps, the song-following orbit."""
    try:
        from . import sectioncams
        if hasattr(scene, 'mixxer_shots') and sectioncams.used(scene):
            sectioncams.apply(scene)
    except Exception as e:
        print('Mixxer feel -> section cameras:', e)
    try:
        from . import orbits
        orbits.refresh(scene)
    except Exception as e:
        print('Mixxer feel -> orbit:', e)


def _change(scene, cameras=None, **kw):
    """Change the song's feel settings (overrides, marks, weights, scale, timing) and measure again."""
    stt = state(scene)
    if not stt:
        measure(scene, cameras=False)
        stt = state(scene)
    st = dict(stt.get('settings') or {})
    for k, v in kw.items():
        st[k] = v
    d = song_dir(scene)
    if d and os.path.exists(os.path.join(d, 'analysis.json')):
        cur = load_settings(d) or {}
        cur.update(st)
        try:
            _jsave(os.path.join(d, FEEL_JSON), cur)
        except OSError as e:
            print('Mixxer feel: settings not kept with the song (%s)' % e)
    _set_state(scene, dict(stt, settings=st))
    return measure(scene, cameras=cameras)


def set_override(scene, index, factor):
    secs = (bake.song(scene) or {}).get('sections') or []
    if not 0 <= index < len(secs):
        return None
    ov = dict((state(scene).get('settings') or {}).get('overrides') or {})
    k = FE._key(secs[index]['start'])
    for kk in [x for x in ov if abs(float(x) - float(secs[index]['start'])) < 0.25]:
        del ov[kk]
    if factor:
        ov[k] = float(factor)
    return _change(scene, overrides=ov)


def set_mark(scene, index, mark):
    secs = (bake.song(scene) or {}).get('sections') or []
    if not 0 <= index < len(secs):
        return None
    mk = dict((state(scene).get('settings') or {}).get('marks') or {})
    for kk in [x for x in mk if abs(float(x) - float(secs[index]['start'])) < 0.25]:
        del mk[kk]
    if mark in FE.MARKS:
        mk[FE._key(secs[index]['start'])] = mark
    out = _change(scene, cameras=False, marks=mk)
    _ALL['t'] = 0.0                     # the panel counts the marked songs again
    return out


def set_timing(scene, on):
    """Feel-based timing on or off for this song: the section cameras and the song orbit are keyed again."""
    if not measured(scene):
        measure(scene, cameras=False)
    _change(scene, cameras=False, timing=bool(on))
    apply_cameras(scene)


def set_weights(scene, weights):
    return _change(scene, weights=FE.weights_of(weights))


_ALL = {'t': 0.0, 'root': None, 'v': ([], 0)}


def all_marked_rows(scene, fresh=False):
    """The marked sections of every song in the cache folder (their feel.json): for a fit across songs. The panel
    asks on every redraw: read again at most every 5 s (fresh: now)."""
    root = os.path.dirname(defaults_path(scene))
    if not fresh and _ALL['root'] == root and time.time() - _ALL['t'] < 5.0:
        return _ALL['v']
    v = _all_marked_rows(root)
    _ALL.update(t=time.time(), root=root, v=v)
    return v


def _all_marked_rows(root):
    rows, songs = [], 0
    try:
        names = sorted(os.listdir(root))
    except OSError:
        return rows, songs
    for nm in names:
        st = _jload(os.path.join(root, nm, FEEL_JSON))
        if not st or not st.get('result'):
            continue
        rs = [r for r in st['result'].get('sections', []) if r.get('mark') in FE.MARKS]
        if rs:
            songs += 1
            rows += rs
    return rows, songs


# ====================================================================================== the panel's settings
def _load_weights(p, w):
    for k in FE.KEYS:
        setattr(p, 'w_' + k, float(w.get(k, 0.0)))


def load_props(scene):
    """The panel's sliders show this song's settings."""
    p = getattr(scene, 'mixxer_feel', None)
    if p is None:
        return
    st = state(scene).get('settings') or {}
    _GUARD['on'] = True
    try:
        if p.timing != bool(st.get('timing')):
            p.timing = bool(st.get('timing'))
        if st.get('norm') in FE.NORMS and p.norm != st['norm']:
            p.norm = st['norm']
        _load_weights(p, FE.weights_of(st.get('weights')))
    finally:
        _GUARD['on'] = False


def _upd_timing(self, context):
    if _GUARD['on']:
        return
    set_timing(context.scene, self.timing)


def _later():
    if time.time() - PENDING['t'] < 0.35:
        return 0.15
    sc = bpy.context.scene
    try:
        p = sc.mixxer_feel
        w = {k: float(getattr(p, 'w_' + k)) for k in FE.KEYS}
        _change(sc, weights=w, norm=p.norm)
    except Exception as e:
        print('Mixxer feel: weights', e)
    return None


def _upd_settings(self, context):
    if _GUARD['on']:
        return
    PENDING['t'] = time.time()
    if not bpy.app.timers.is_registered(_later):
        bpy.app.timers.register(_later, first_interval=0.2)


def _wprop(k):
    return FloatProperty(name=FE.LABELS[k], min=0.0, max=1.0, soft_max=1.0, default=FE.WEIGHTS[k],
                         update=_upd_settings, description='How much %s counts in the intensity' %
                         FE.LABELS[k].lower())


class MixxerFeel(bpy.types.PropertyGroup):
    timing: BoolProperty(name='Feel-based timing', default=False, update=_upd_timing,
                         description='The cameras follow how fast the song feels: Bars per Lap Auto, Auto Shots '
                                     'and the song-following orbit use each section\'s feel and intensity '
                                     '(off: as before). Per song')
    norm: EnumProperty(name='Scale', default='SONG', update=_upd_settings,
                       items=[('SONG', 'Song', 'Every song runs from 0 (its calmest moments) to 1 (its most '
                                           'intense): its own 5th to 95th percentile'),
                              ('ABSOLUTE', 'Absolute', 'Fixed scales (hits a second, LUFS): a quiet song stays '
                                                       'low')])
    w_drums: _wprop('drums')
    w_onsets: _wprop('onsets')
    w_loud: _wprop('loud')
    w_bright: _wprop('bright')
    w_bass: _wprop('bass')
    w_energy: _wprop('energy')
    w_drop: _wprop('drop')
    w_build: _wprop('build')
    show_weights: BoolProperty(name='Weights', default=False)
    show_sections: BoolProperty(name='Sections', default=True)


# ====================================================================================== operators
class MIXXER_OT_feel_measure(bpy.types.Operator):
    """Measure how fast the song feels (intensity and perceived tempo) and add the intensity, feel and feel_bar
    channels"""
    bl_idname = 'mixxer.feel_measure'
    bl_label = 'Measure Feel'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        r = measure(context.scene)
        if r is None:
            self.report({'WARNING'}, 'Drop a song first')
            return {'CANCELLED'}
        return {'FINISHED'}


def _sel_index(context, index):
    if index >= 0:
        return index
    return int(context.scene.get('mx_sel_section', -1))


class MIXXER_OT_feel_set(bpy.types.Operator):
    """How fast this section feels: Mixxer's choice (Auto), as tracked, half time or double time"""
    bl_idname = 'mixxer.feel_set'
    bl_label = 'Section Feel'
    bl_options = {'REGISTER', 'UNDO'}
    index: IntProperty(default=-1)
    factor: EnumProperty(items=FACTOR_ITEMS, default='0')

    def execute(self, context):
        i = _sel_index(context, self.index)
        f = float(self.factor)
        if set_override(context.scene, i, f if f > 0 else None) is None:
            return {'CANCELLED'}
        return {'FINISHED'}


class MIXXER_OT_feel_mark(bpy.types.Operator):
    """Mark how fast this section feels to you (for comparing with the intensity)"""
    bl_idname = 'mixxer.feel_mark'
    bl_label = 'Mark by Ear'
    bl_options = {'REGISTER', 'UNDO'}
    index: IntProperty(default=-1)
    mark: EnumProperty(items=MARK_ITEMS, default='NONE')

    def execute(self, context):
        if set_mark(context.scene, _sel_index(context, self.index), self.mark) is None:
            return {'CANCELLED'}
        return {'FINISHED'}


class MIXXER_OT_feel_weights(bpy.types.Operator):
    """The intensity's weights: use the ones the comparison suggests, go back to Mixxer's own, or make this song's
    the default for new songs"""
    bl_idname = 'mixxer.feel_weights'
    bl_label = 'Intensity Weights'
    bl_options = {'REGISTER', 'UNDO'}
    action: EnumProperty(items=[('USE_FIT', 'Use the Suggested Weights', ''),
                                ('USE_FIT_ALL', 'Use the Weights Fitted on All Marked Songs', ''),
                                ('RESET', 'Mixxer\'s Own Weights', ''),
                                ('DEFAULT', 'Make Default for New Songs', '')])

    def execute(self, context):
        sc = context.scene
        if self.action == 'USE_FIT':
            w = ((report(sc).get('fit') or {}).get('weights'))
            if not w:
                self.report({'WARNING'}, 'Mark at least 3 sections (slow and fast) first')
                return {'CANCELLED'}
            set_weights(sc, w)
        elif self.action == 'USE_FIT_ALL':
            rows, n = all_marked_rows(sc, fresh=True)
            w, _ = FE.fit_weights(rows, (state(sc).get('settings') or {}).get('weights'))
            if not w:
                self.report({'WARNING'}, 'Not enough marked sections in your songs yet')
                return {'CANCELLED'}
            set_weights(sc, w)
            self.report({'INFO'}, 'Fitted on %d marked sections in %d songs' % (len(rows), n))
        elif self.action == 'RESET':
            set_weights(sc, dict(FE.WEIGHTS))
        else:
            st = state(sc).get('settings') or {}
            p = defaults_path(sc)
            try:
                os.makedirs(os.path.dirname(p), exist_ok=True)
                _jsave(p, {'weights': FE.weights_of(st.get('weights')), 'norm': st.get('norm', 'SONG'),
                           'saved': time.strftime('%Y-%m-%d %H:%M')})
            except OSError as e:
                self.report({'ERROR'}, 'Could not save the defaults: %s' % e)
                return {'CANCELLED'}
            self.report({'INFO'}, 'New songs start with these weights')
        return {'FINISHED'}


class MIXXER_MT_feel_section(bpy.types.Menu):
    """A section's feel and your mark for it (the Studio's Feel track)"""
    bl_label = 'Feel'
    bl_idname = 'MIXXER_MT_feel_section'

    def draw(self, context):
        from . import logicui
        logicui.SEEN[self.bl_idname] = time.time()
        sc = context.scene
        L = self.layout
        i = int(sc.get('mx_sel_section', -1))
        secs = (bake.song_cached(sc) or {}).get('sections') or []
        if not measured(sc):
            L.operator('mixxer.feel_measure', text='Measure Feel (intensity and perceived tempo)', icon='SORTTIME')
            return
        if not 0 <= i < len(secs):
            L.label(text='Click a section first')
            return
        r = section_row(sc, secs[i]) or {}
        L.label(text='%d %s  ·  %s' % (i + 1, secs[i].get('label', ''), r.get('text', '')), icon='SORTTIME')
        L.label(text='Intensity %.2f (%s)%s' % (r.get('intensity', 0.0), TIER_TEXT.get(r.get('tier'), ''),
                                                 ('  ·  ' + r['why']) if r.get('why') else ''), icon='BLANK1')
        if r.get('bpm_range') or r.get('varies'):
            bits = []
            if r.get('bpm_range'):
                bits.append('its tempo parts run %s to %s BPM' % tuple(FE.fmt_bpm(x) for x in r['bpm_range']))
            if r.get('varies'):
                bits.append('some parts feel different (the Feel track shows them)')
            L.label(text='; '.join(bits), icon='BLANK1')
        ov = r.get('override')
        L.separator()
        auto = 'Auto'
        if ov is None:
            auto += ' (%s)' % FE.FEEL_LABEL.get(r.get('factor', 1.0), '')
        for k, lab, _d in FACTOR_ITEMS:
            on = (ov is None and k == '0') or (ov is not None and k != '0' and abs(float(k) - ov) < 1e-6)
            op = L.operator('mixxer.feel_set', text=auto if k == '0' else lab, icon='CHECKMARK' if on else 'BLANK1')
            op.index, op.factor = i, k
        L.separator()
        L.label(text='By ear')
        mk = r.get('mark') or 'NONE'
        for k, lab, _d in MARK_ITEMS:
            op = L.operator('mixxer.feel_mark', text=lab, icon='CHECKMARK' if mk == k else 'BLANK1')
            op.index, op.mark = i, k
        L.separator()
        L.prop(sc.mixxer_feel, 'timing', text='Feel-based timing (this song)')
        L.operator('wm.call_panel', text='Feel & Intensity Panel...', icon='PREFERENCES').name = 'MIXXER_PT_feel_pop'
        logicui.SEEN[self.bl_idname + '_full'] = time.time()


# ====================================================================================== drawing
def feel_line(scene, t=None):
    """'Verse · tracked 220 BPM, feels like 110, half time' for the section at time t (the playhead)."""
    from . import transport
    if not measured(scene):
        return ''
    t = transport.now_seconds(scene) if t is None else t
    sec = transport.section_at(scene, t)
    if sec is None:
        return ''
    r = section_row(scene, sec)
    if r is None:
        return ''
    # a section with tempo-map parts: the part under the playhead
    u = next((u for u in units(scene) if u['start'] <= t < u['end']), None)
    txt = FE.feel_text(u['bpm'], u['factor']) if u is not None else r.get('text', '')
    return '%s  ·  %s' % (sec.get('label', ''), txt)


def _mark_row(layout, i, r):
    row = layout.row(align=True)
    mk = r.get('mark') or 'NONE'
    for k, lab in (('SLOW', 'S'), ('MEDIUM', 'M'), ('FAST', 'F')):
        op = row.operator('mixxer.feel_mark', text=lab, depress=mk == k)
        op.index, op.mark = i, ('NONE' if mk == k else k)     # (pressed again: unmarked)
    return row


def draw_panel(layout, context):
    _draw_panel(layout, context)
    try:                                # drawn in full (the GUI test reads it)
        from . import logicui
        logicui.SEEN['feel_panel'] = time.time()
    except Exception:
        pass


def _draw_panel(layout, context):
    sc = context.scene
    if not bake.song_cached(sc):
        layout.label(text='Drop a song first', icon='INFO')
        return
    if sc.get('mx_live'):
        layout.label(text='Live: no song to measure', icon='INFO')
        return
    p = sc.mixxer_feel
    if not measured(sc):
        col = layout.column(align=True)
        col.label(text='How fast this song feels: not measured yet', icon='SORTTIME')
        col.operator('mixxer.feel_measure', text='Measure Feel', icon='PLAY')
        col.label(text='Adds the intensity, feel and feel_bar channels; the cameras stay as they are',
                  icon='BLANK1')
        return
    box = layout.box()
    row = box.row(align=True)
    row.scale_y = 1.2
    row.prop(p, 'timing', text='Feel-based timing', toggle=True, icon='SORTTIME')
    box.label(text=('Bars per Lap Auto, Auto Shots and the song orbit use feel and intensity' if p.timing else
                    'Off: the cameras work as before'), icon='INFO')
    line = feel_line(sc)
    col = layout.column(align=True)
    if line:
        col.label(text=line, icon='PLAY')
    try:
        ctrl = bpy.data.objects.get(bake.CTRL)
        if ctrl is not None and 'intensity' in ctrl.keys():
            r = col.row(align=True)
            r.label(text='Intensity now %.2f' % float(ctrl['intensity']))
            r.prop(p, 'norm', expand=True)
    except Exception:
        pass
    secs = (bake.song_cached(sc) or {}).get('sections') or []
    head = layout.row(align=True)
    head.prop(p, 'show_sections', text='Sections', icon='DISCLOSURE_TRI_DOWN' if p.show_sections else
              'DISCLOSURE_TRI_RIGHT', emboss=False)
    if p.show_sections:
        col = layout.column(align=True)
        for i, s in enumerate(secs[:40]):
            r = section_row(sc, s) or {}
            # fixed columns: section | intensity | feel | S M F (narrow, so the words fit)
            split = col.split(factor=0.72, align=True)
            left = split.split(factor=0.33, align=True)
            left.operator('mixxer.jump', text='%d %s' % (i + 1, s.get('label', '')), emboss=True).seconds = \
                float(s['start'])
            mid = left.split(factor=0.45, align=True)
            mid.label(text='%.2f %s' % (r.get('intensity', 0.0), TIER_TEXT.get(r.get('tier'), '')))
            ftxt = FE.feel_text(r.get('bpm', 0.0), r.get('factor', 1.0), short=True) if r.get('bpm') else '-'
            if r.get('varies') or r.get('bpm_range'):
                ftxt += ' …'
            op = mid.operator('mixxer.feel_menu', text=ftxt + (' •' if r.get('override') is not None else ''))
            op.index = i
            _mark_row(split, i, r)
    rep = report(sc)
    box = layout.box()
    box.label(text='Compare with your ears', icon='OUTLINER_OB_SPEAKER')
    if not rep.get('marked'):
        box.label(text='Mark sections S / M / F (Slow, Medium, Fast) here or in the Studio\'s', icon='BLANK1')
        box.label(text='Feel track: Mixxer tells you how well the intensity matches', icon='BLANK1')
    else:
        rho = rep.get('rho')
        box.label(text='%d marked: %d agree, %d within one step%s' % (
            rep['marked'], rep.get('agree', 0), rep.get('near', 0),
            ('  ·  order matches %.2f' % rho) if rho is not None else ''), icon='CHECKMARK' if
            rep.get('agree', 0) == rep['marked'] else 'INFO')
        fit = rep.get('fit') or {}
        if fit.get('weights'):
            after = fit.get('after') or {}
            box.label(text='Suggested: %s' % FE.suggestion_text(fit.get('changes'))[:90], icon='LIGHT')
            box.label(text='With them: %d of %d agree%s' % (after.get('agree', 0), after.get('marked', 0),
                      ('  ·  order %.2f' % after['rho']) if after.get('rho') is not None else ''), icon='BLANK1')
            r = box.row(align=True)
            r.operator('mixxer.feel_weights', text='Use Suggested Weights', icon='CHECKMARK').action = 'USE_FIT'
        elif fit:
            box.label(text='No weights fit your marks better than these (a mark the other inputs', icon='BLANK1')
            box.label(text='can\'t explain: try that section\'s feel, or mark more sections)', icon='BLANK1')
        elif rep['marked'] < 3:
            box.label(text='Mark at least 3 sections (slow and fast) for a fit', icon='BLANK1')
    rows, n = all_marked_rows(sc)
    r = box.row(align=True)
    if n > 1:
        r.operator('mixxer.feel_weights', text='Fit on All %d Marked Songs' % n).action = 'USE_FIT_ALL'
    r.operator('mixxer.feel_weights', text='Reset Weights', icon='LOOP_BACK').action = 'RESET'
    r.operator('mixxer.feel_weights', text='Make Default', icon='FILE_TICK').action = 'DEFAULT'
    head = layout.row(align=True)
    head.prop(p, 'show_weights', text='Intensity Weights', icon='DISCLOSURE_TRI_DOWN' if p.show_weights else
              'DISCLOSURE_TRI_RIGHT', emboss=False)
    if p.show_weights:
        col = layout.column(align=True)
        have = (state(sc).get('result') or {}).get('have') or {}
        for k in FE.KEYS:
            r = col.row(align=True)
            r.active = k in have
            r.prop(p, 'w_' + k, slider=True)
    if STATUS['text'] and time.time() - STATUS['t'] < 6.0:
        layout.label(text=STATUS['text'], icon='INFO')


class MIXXER_OT_feel_menu(bpy.types.Operator):
    """This section's feel: Auto, as tracked, half time or double time, and your mark"""
    bl_idname = 'mixxer.feel_menu'
    bl_label = 'Section Feel'
    index: IntProperty(default=-1)

    def execute(self, context):
        if self.index >= 0:
            context.scene['mx_sel_section'] = self.index
        bpy.ops.wm.call_menu(name='MIXXER_MT_feel_section')
        return {'FINISHED'}


class MIXXER_PT_feel_pop(bpy.types.Panel):
    """The Feel & Intensity panel as a popover (the Studio's Feel track)"""
    bl_idname = 'MIXXER_PT_feel_pop'
    bl_label = 'Feel & Intensity'
    bl_space_type = 'TOPBAR'
    bl_region_type = 'HEADER'
    bl_ui_units_x = 22

    def draw(self, context):
        draw_panel(self.layout, context)


CLASSES = [MixxerFeel, MIXXER_OT_feel_measure, MIXXER_OT_feel_set, MIXXER_OT_feel_mark, MIXXER_OT_feel_weights,
           MIXXER_OT_feel_menu, MIXXER_MT_feel_section, MIXXER_PT_feel_pop]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.Scene.mixxer_feel = bpy.props.PointerProperty(type=MixxerFeel)


def unregister():
    try:
        del bpy.types.Scene.mixxer_feel
    except Exception:
        pass
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
