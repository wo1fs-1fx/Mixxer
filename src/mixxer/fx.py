"""Audio FX (Logic-style plug-in inserts), the SFX track and 'visuals follow what you hear', on the Blender side.

Where things live
  MX_FX object      an empty (in MX_Control) holding the chains as JSON ('mx_fx') and every plug-in parameter as a
                    custom property '<id>_<param>' (so a parameter can be keyframed: Logic's plug-in automation)
  chains            {'audio': {lane: [{'id', 'type', 'on'}]}, 'visual': {lane: [...]}, 'sfx': [events]}
                    lanes: the stems ('mix', 'drums', ...), 'sfx', and 'master' (the Stereo Out)
  processed audio   <song cache>/fx/<lane>_<hash>.wav, played by swapping the strip's sound (the original stays
                    on disk; removing the plug-ins swaps it back)
  visuals           with Studio > Visuals Follow on, a background job re-measures what changed (against the
                    original's references) and the MX_DATA meshes / AUDIO_CTRL channels get the new values; the
                    originals wait in 'o_<name>' attributes and come back when nothing is processed or muted

A light timer compares a signature of everything that changes the sound (chains, parameter values and their
automation, monitor mode, mute / solo, the SFX, the song's grid) with the last one rendered, waits until it holds
still for a moment (a knob being dragged), then runs one background job; the result is applied when it lands.
"""
import hashlib
import json
import os
import subprocess
import time

import bpy
import numpy as np

from . import bake, paths
from .engine import fxdefs

FXOBJ = 'MX_FX'
EXTRA_LANES = ('sfx', 'master', 'song')
WATCH_S = 0.25
SETTLE_S = 0.35
_CACHE = {'s': None, 'v': None}
JOB = {'proc': None}
WATCH = {'sig': None, 't': 0.0}
PENDING = {'lane': 'mix', 'index': -1, 'replace': '', 'kind': 'audio'}
RECENT = []
STATUS = {'text': '', 'progress': 0.0, 'busy': False, 'error': ''}


# ====================================================================================== storage
def fx_obj(create=False):
    o = bpy.data.objects.get(FXOBJ)
    if o is None and create:
        o = bpy.data.objects.new(FXOBJ, None)
        o.empty_display_size = 0.05
        bake._coll(bake.CTRL_COLL).objects.link(o)
        o.hide_viewport = True
        o.hide_render = True
        o.hide_select = True
    return o


def _empty():
    return {'v': 1, 'next': 1, 'audio': {}, 'visual': {}, 'sfx': []}


def view():
    """The chains (cached parse; callers must not change it)."""
    o = fx_obj()
    s = o.get('mx_fx') if o is not None else None
    if not s:
        return _empty()
    if _CACHE['s'] != s:
        try:
            _CACHE['v'] = json.loads(s)
        except Exception:
            _CACHE['v'] = _empty()
        _CACHE['s'] = s
    return _CACHE['v']


def load():
    """A copy of the chains to change and save()."""
    return json.loads(json.dumps(view()))


def save(d):
    o = fx_obj(create=True)
    o['mx_fx'] = json.dumps(d)


def _new_id(d, prefix):
    i = int(d.get('next', 1))
    d['next'] = i + 1
    return '%s%d' % (prefix, i)


def find(fid, d=None):
    """-> (kind, lane, index, item) for a plug-in / visual FX / SFX id."""
    d = d or view()
    for kind in ('audio', 'visual'):
        for lane, ch in d.get(kind, {}).items():
            for i, it in enumerate(ch):
                if it['id'] == fid:
                    return kind, lane, i, it
    for i, it in enumerate(d.get('sfx', [])):
        if it['id'] == fid:
            return 'sfx', 'sfx', i, it
    return None, None, -1, None


def chain(lane, kind='audio'):
    return list(view().get(kind, {}).get(lane, []))


def plist(item, kind='audio'):
    """The parameter specs of an item."""
    if kind == 'audio':
        return fxdefs.PLUGINS[item['type']]['params']
    if kind == 'sfx':
        return fxdefs.SFX[item['type']]['params']
    from . import vfx
    return vfx.param_specs(item['type'])


def pkey(fid, key):
    return '%s_%s' % (fid, key)


def ensure_params(fid, params, values=None):
    o = fx_obj(create=True)
    if any(pkey(fid, p['key']) not in o.keys() for p in params):
        # new custom properties reach the evaluated copy only when the object is tagged: drivers that read them
        # (the Visual FX) would otherwise fail once and stay switched off
        o.update_tag()
    for p in params:
        k = pkey(fid, p['key'])
        if p['kind'] == 'channel':
            if k not in o.keys():
                o[k] = str((values or {}).get(p['key'], p['default']) or '')
            continue
        if p['kind'] == 'color':
            if k not in o.keys():
                o[k] = list((values or {}).get(p['key'], p['default']))
            try:
                o.id_properties_ui(k).update(min=0.0, max=1.0, subtype='COLOR', description=p.get('desc', ''))
            except Exception:
                pass
            continue
        if k not in o.keys():
            v = (values or {}).get(p['key'], p['default'])
            o[k] = float(v) if p['kind'] == 'float' else int(v)
        try:
            ui = o.id_properties_ui(k)
            if p['kind'] == 'float':
                ui.update(min=p['lo'], max=p['hi'], soft_min=p['lo'], soft_max=p['hi'], description=p.get('desc', ''),
                          precision=0 if p['unit'] in ('Hz',) and p['hi'] > 100 else 2)
            else:
                ui.update(min=p['lo'], max=p['hi'], soft_min=p['lo'], soft_max=p['hi'], description=p.get('desc', ''))
        except Exception:
            pass


def remove_params(fid):
    o = fx_obj()
    if o is None:
        return
    pre = fid + '_'
    ad = o.animation_data
    for k in [k for k in o.keys() if k.startswith(pre)]:
        if ad is not None and ad.action is not None:
            try:
                o.keyframe_delete('["%s"]' % k)
            except Exception:
                pass
        del o[k]
    _drop_fcurves(o, pre)


def _drop_fcurves(o, pre):
    try:
        from bpy_extras.anim_utils import action_get_channelbag_for_slot
        ad = o.animation_data
        if ad is None or ad.action is None:
            return
        cb = action_get_channelbag_for_slot(ad.action, ad.action_slot)
        if cb is None:
            return
        for fc in [f for f in cb.fcurves if f.data_path.startswith('["' + pre)]:
            cb.fcurves.remove(fc)
    except Exception:
        pass


def get(fid, key, p=None):
    o = fx_obj()
    k = pkey(fid, key)
    if o is None or k not in o.keys():
        return p['default'] if p else 0.0
    v = o[k]
    if p is not None and p['kind'] == 'channel':
        return str(v)
    try:
        return list(v) if p is not None and p['kind'] == 'color' else float(v)
    except (TypeError, ValueError):
        return v


def set_value(fid, key, value, p=None, context=None):
    o = fx_obj(create=True)
    k = pkey(fid, key)
    if p is not None and p['kind'] == 'channel':
        o[k] = str(value)
    elif p is not None and p['kind'] != 'color':
        value = min(max(float(value), p['lo']), p['hi'])
        o[k] = float(value) if p['kind'] == 'float' else int(round(value))
    else:
        o[k] = value
    o.update_tag()
    if context is not None:
        try:
            from . import logicui
            logicui.auto_write(context, o, '["%s"]' % k)
        except Exception:
            pass


def values(fid, params):
    return {p['key']: get(fid, p['key'], p) for p in params}


# ====================================================================================== editing
def add(lane, ptype, kind='audio', index=-1, values_=None):
    d = load()
    item = {'id': _new_id(d, {'audio': 'a', 'visual': 'v', 'sfx': 's'}[kind]), 'type': ptype, 'on': True}
    if kind == 'sfx':
        d['sfx'].append(item)
    else:
        ch = d.setdefault(kind, {}).setdefault(lane, [])
        if 0 <= index < len(ch):
            ch.insert(index, item)
        else:
            ch.append(item)
    ensure_params(item['id'], plist(item, kind), values_)
    save(d)
    if kind == 'audio':
        if ptype in RECENT:
            RECENT.remove(ptype)
        RECENT.insert(0, ptype)
        del RECENT[6:]
    return item


def replace(fid, ptype):
    d = load()
    kind, lane, i, it = find(fid, d)
    if it is None:
        return None
    remove_params(fid)
    new = {'id': _new_id(d, {'audio': 'a', 'visual': 'v', 'sfx': 's'}[kind]), 'type': ptype, 'on': True}
    if kind == 'sfx':
        d['sfx'][i] = new
    else:
        d[kind][lane][i] = new
    ensure_params(new['id'], plist(new, kind))
    save(d)
    return new


def remove(fid):
    d = load()
    kind, lane, i, it = find(fid, d)
    if it is None:
        return False
    if kind == 'sfx':
        d['sfx'].pop(i)
    else:
        d[kind][lane].pop(i)
        if not d[kind][lane]:
            del d[kind][lane]
    save(d)
    remove_params(fid)
    if kind == 'visual':
        from . import vfx
        vfx.remove_node(fid)
    return True


def set_on(fid, on=None):
    d = load()
    kind, lane, i, it = find(fid, d)
    if it is None:
        return None
    it['on'] = (not it.get('on', True)) if on is None else bool(on)
    save(d)
    return it['on']


def move(fid, delta):
    d = load()
    kind, lane, i, it = find(fid, d)
    if it is None or kind == 'sfx':
        return False
    ch = d[kind][lane]
    j = max(0, min(len(ch) - 1, i + delta))
    if j == i:
        return False
    ch.insert(j, ch.pop(i))
    save(d)
    return True


def apply_preset(fid, name):
    kind, lane, i, it = find(fid)
    if it is None:
        return False
    if kind == 'audio':
        spec = fxdefs.PLUGINS[it['type']]
    elif kind == 'sfx':
        spec = fxdefs.SFX[it['type']]
    else:
        from . import vfx
        spec = vfx.VFX[it['type']]
    pv = spec.get('presets', {}).get(name)
    if pv is None:
        return False
    for p in plist(it, kind):
        if p['kind'] in ('channel', 'color') and p['key'] not in pv:
            continue
        v = pv.get(p['key'], p['default'])
        set_value(fid, p['key'], v, p)
    o = fx_obj()
    if o is not None:
        o[fid + '_preset'] = name
    return True


def preset_name(fid):
    o = fx_obj()
    return str(o.get(fid + '_preset', 'Default')) if o is not None else 'Default'


def title(item, kind='audio'):
    if kind == 'audio':
        return fxdefs.PLUGINS.get(item['type'], {}).get('name', item['type'])
    if kind == 'sfx':
        return fxdefs.SFX.get(item['type'], {}).get('name', item['type'])
    from . import vfx
    return vfx.VFX.get(item['type'], {}).get('name', item['type'])


# ====================================================================================== what you hear
def lane_of(st):
    from .engine.roles import lane_of_role
    return lane_of_role(st.get('mixxer'))


def song_dir(scene):
    return scene.get('mixxer_dir') or ''


def fx_dir(scene):
    d = song_dir(scene)
    return os.path.join(d, 'fx') if d else ''


def follow(scene):
    try:
        return bool(scene.mixxer_studio.vis_follow)
    except Exception:
        return True


def _fc_fingerprint(o, fid):
    """Automation of a plug-in: a cheap fingerprint of its keyframes."""
    out = []
    try:
        from .logicui import _fcurves_ro
        for fc in _fcurves_ro(o):
            if fc.data_path.startswith('["%s_' % fid):
                kp = fc.keyframe_points
                co = np.empty(2 * len(kp), np.float32)
                if len(kp):
                    kp.foreach_get('co', co)
                out.append((fc.data_path, len(kp), round(float(co.sum()), 4), fc.mute))
    except Exception:
        pass
    return out


def _item_sig(it, kind='audio'):
    o = fx_obj()
    ps = plist(it, kind)
    vals = values(it['id'], ps)
    return {'type': it['type'], 'on': bool(it.get('on', True)), 'v': vals,
            'auto': _fc_fingerprint(o, it['id']) if o is not None else [],
            'at': it.get('at')}


def _automated(o, fid):
    out = {}
    try:
        from .logicui import _fcurves_ro
        for fc in _fcurves_ro(o):
            if fc.data_path.startswith('["%s_' % fid) and not fc.mute and len(fc.keyframe_points):
                out[fc.data_path[2:-2][len(fid) + 1:]] = fc
    except Exception:
        pass
    return out


def job_item(it, kind, scene, n_frames, start):
    """An item for the job: stored values, automated ones as per-frame lists."""
    ps = plist(it, kind)
    vals = values(it['id'], ps)
    o = fx_obj()
    if o is not None:
        for k, fc in _automated(o, it['id']).items():
            if k in vals:
                vals[k] = [round(float(fc.evaluate(start + f)), 5) for f in range(n_frames)]
    out = {'type': it['type'], 'on': bool(it.get('on', True)), 'params': vals, 'id': it['id']}
    if 'at' in it:
        out['at'] = it['at']
    return out


DRUM_PIECE_LANES = ('kick', 'snare', 'toms', 'hats', 'cymbals', 'drumrest')


def lane_chain(d, ln, pieces=False):
    """The plug-ins (switched on) a lane's audio goes through, before Stereo Out's. With drum pieces (Split Drums)
    the Drums track is their folder: its plug-ins work on each piece after the piece's own, like the same plug-in
    on every sub-track (the same as on their sum for EQ, filters, delays and reverbs)."""
    a = d.get('audio', {})
    ch = [it for it in a.get(ln, []) if it.get('on', True)]
    if pieces and ln in DRUM_PIECE_LANES:
        ch += [it for it in a.get('drums', []) if it.get('on', True)]
    return ch


def has_pieces(sts):
    from .engine.roles import DRUM_PIECES
    return any(s.get('mixxer') == 'DRUMS' for s in sts) and any(s.get('mixxer') in DRUM_PIECES for s in sts)


def desired(scene):
    """Everything that decides what you hear and what the visuals get (JSON-able, for the signature)."""
    from . import studio
    sts = studio.strips(scene)
    info = bake.song_cached(scene) or {}
    heard_all = studio.heard_map(scene)
    mon = studio.monitor(scene)
    # the SFX track counts only while it has sound effects: creating / removing its strip doesn't change the
    # signature (a new strip plays unless a solo is on)
    heard = {k: v for k, v in heard_all.items() if k != 'sfx'}
    lanes = [lane_of(s) for s in sts if lane_of(s) != 'sfx']
    d = view()
    master = [it for it in d.get('audio', {}).get('master', []) if it.get('on', True)]
    renders = {}
    pieces = has_pieces(sts)
    for st in sts:
        ln = lane_of(st)
        if ln == 'sfx' or ln.startswith('aud'):       # (the SFX track renders below; audio tracks play as they are)
            continue
        ch = lane_chain(d, ln, pieces)
        in_group = studio.in_monitor(st, mon)
        eff = ch + (master if in_group else [])
        if eff and in_group:
            renders[ln] = [_item_sig(it) for it in eff]
    sfx = [it for it in d.get('sfx', []) if it.get('on', True)]
    sfx_sig = None
    if sfx:
        sch = [it for it in d.get('audio', {}).get('sfx', []) if it.get('on', True)] + master
        sfx_sig = {'events': [_item_sig(it, 'sfx') for it in sfx], 'chain': [_item_sig(it) for it in sch]}
        heard['sfx'] = heard_all.get('sfx', not studio.solo_active(sts, mon))
        lanes.append('sfx')
    from . import tracks
    trk = tracks.job_tracks(scene)
    fol = follow(scene)
    muted_any = bool(viz_muted(mon, heard, lanes))
    # the SFX and audio tracks are new sources for the visuals: measured even with Visuals Follow off
    need_viz = (fol and (bool(renders) or muted_any)) or bool(sfx_sig) or bool(trk)
    b = info.get('beats', {})
    grid = {'bpm': b.get('bpm'), 'b0': b.get('beat0_time'), 'bpb': b.get('beats_per_bar'),
            'sections': [(round(s.get('start', 0), 3), s.get('label')) for s in info.get('sections', [])]}
    ana = os.path.join(song_dir(scene), 'analysis.json')
    try:
        mt = int(os.path.getmtime(ana))
    except OSError:
        mt = 0
    return {'song': song_dir(scene), 'ana': mt, 'grid': grid, 'mon': mon, 'heard': heard if fol else {},
            'follow': fol, 'renders': renders, 'sfx': sfx_sig, 'viz': need_viz, 'tracks': trk,
            'mixchain': [_item_sig(it) for it in (([it for it in d.get('audio', {}).get('mix', [])
                                                     if it.get('on', True)] + master) if mon == 'MIX' else [])]}


def is_extra(lane):
    """The SFX track and the audio tracks: they play in both monitor modes."""
    return lane == 'sfx' or str(lane).startswith('aud')


def viz_muted(mon, heard, lanes):
    """Lanes whose visuals go quiet (Visuals Follow): in Stems the stems you don't hear; in Mix the song's tracks
    when the mix is muted (the stems are inside it); the SFX and audio tracks when they are muted."""
    out = set()
    if mon == 'STEMS':
        out = {ln for ln in lanes if ln not in ('mix',) and not is_extra(ln) and not heard.get(ln, True)}
    elif not heard.get('mix', True):
        out = {ln for ln in lanes if not is_extra(ln)}
    out |= {ln for ln in lanes if is_extra(ln) and not heard.get(ln, True)}
    return out


def signature(dsr):
    return hashlib.sha1(json.dumps(dsr, sort_keys=True, default=str).encode()).hexdigest()


def last(scene):
    try:
        return json.loads(scene.get('mx_fx_last', '{}')) or {}
    except Exception:
        return {}


def _set_last(scene, d):
    scene['mx_fx_last'] = json.dumps(d)


def is_original(dsr):
    return not dsr['renders'] and not dsr['sfx'] and not dsr['viz']


# ====================================================================================== the job
def _status(text, progress=None, busy=None, error=None):
    STATUS['text'] = text
    if progress is not None:
        STATUS['progress'] = progress
    if busy is not None:
        STATUS['busy'] = busy
    if error is not None:
        STATUS['error'] = error
    try:
        from . import audioview
        audioview.tag_scopes()
    except Exception:
        pass


def _strip_by_lane(scene):
    from . import studio
    return {lane_of(s): s for s in studio.strips(scene)}


def _orig_path(st):
    p = st.get('mx_src_path')
    if p:
        return p
    try:
        return bpy.path.abspath(st.sound.filepath)
    except Exception:
        return ''


def launch(scene, dsr, sig):
    sd = song_dir(scene)
    fxd = fx_dir(scene)
    if not sd or not os.path.exists(os.path.join(sd, 'analysis.json')):
        return False
    os.makedirs(fxd, exist_ok=True)
    info = bake.song_cached(scene) or {}
    ctrl = bake_ctrl()
    start = int(ctrl.get('mx_start', scene.frame_start)) if ctrl else scene.frame_start
    nf = int(info.get('n_frames') or (scene.frame_end - scene.frame_start + 1))
    d = view()
    master = [it for it in d.get('audio', {}).get('master', []) if it.get('on', True)]
    srcs = {s['role']: s.get('path') for s in info.get('sources', [])}
    sbl = _strip_by_lane(scene)
    pieces = has_pieces(list(sbl.values()))
    renders = []
    for ln, sigs in dsr['renders'].items():
        st = sbl.get(ln)
        if st is None:
            continue
        role = st['mixxer']
        src = srcs.get(role) or _orig_path(st)
        ch = lane_chain(d, ln, pieces) + master
        items = [job_item(it, 'audio', scene, nf, start) for it in ch]
        key = hashlib.sha1(json.dumps([src, sigs, dsr['grid']], sort_keys=True, default=str).encode()).hexdigest()[:14]
        renders.append({'lane': ln, 'role': role, 'src': src, 'chain': items,
                        'out': os.path.join(fxd, '%s_%s.wav' % (ln, key)), 'key': key})
    sfx = None
    if dsr['sfx']:
        evs = [job_item(it, 'sfx', scene, nf, start) for it in d.get('sfx', []) if it.get('on', True)]
        sch = [it for it in d.get('audio', {}).get('sfx', []) if it.get('on', True)] + master
        key = hashlib.sha1(json.dumps([dsr['sfx'], dsr['grid']], sort_keys=True, default=str).encode()).hexdigest()[:14]
        sfx = {'events': evs, 'chain': [job_item(it, 'audio', scene, nf, start) for it in sch],
               'out': os.path.join(fxd, 'sfx_%s.wav' % key), 'key': key}
    viz = None
    if dsr['viz']:
        mixchain = []
        if dsr['mon'] == 'MIX':
            mixchain = [job_item(it, 'audio', scene, nf, start) for it in
                        [it for it in d.get('audio', {}).get('mix', []) if it.get('on', True)] + master]
        viz = {'out': os.path.join(fxd, 'viz_%s.npz' % sig[:14]), 'monitor': dsr['mon'], 'heard': dsr['heard'],
               'mixchain': mixchain, 'follow': dsr['follow'], 'tracks': dsr.get('tracks') or []}
    chans = {}
    for nm in ('build', 'kick'):
        v = original_channel(nm)
        if v is not None:
            chans[nm] = [round(float(x), 4) for x in v]
    meta = (bake.song_cached(scene) or {}).get('channels', {})
    job = {'mode': 'fx', 'status': os.path.join(fxd, 'status.json'), 'analysis_dir': sd, 'fx_dir': fxd,
           'renders': renders, 'sfx': sfx, 'viz': viz, 'chans': chans,
           'kick_times': _kick_times(sd) if 'kick' in meta else [], 'fps': float(info.get('fps', 24)),
           'n_frames': nf, 'sections': info.get('sections', [])}
    jp = os.path.join(fxd, 'job.json')
    with open(jp, 'w') as f:
        json.dump(job, f)
    try:
        os.remove(job['status'])
    except OSError:
        pass
    env = dict(os.environ)
    for k in ('PYTHONPATH', 'PYTHONHOME'):
        env.pop(k, None)
    log = open(os.path.join(fxd, 'log.txt'), 'w')
    p = subprocess.Popen(paths.py_cmd(paths.PIPELINE, jp), stdout=log, stderr=subprocess.STDOUT,
                         start_new_session=True, env=env)
    JOB.update(proc=p, sig=sig, dsr=dsr, status=job['status'], scene=scene.name, t0=time.time(), job=job, log=log)
    _status('Rendering Audio FX...', 0.0, True, '')
    return True


def _kick_times(sd):
    try:
        info = json.load(open(os.path.join(sd, 'analysis.json')))
        return [float(t) for t in info['channels']['kick'].get('hit_times', [])]
    except Exception:
        return []


def bake_ctrl():
    return bpy.data.objects.get(bake.CTRL)


def _poll():
    p = JOB.get('proc')
    if p is None:
        return None
    from .output import rendering
    if rendering():                 # the processed sounds swap in after Blender's render
        return 0.5
    rc = p.poll()
    st = None
    try:
        with open(JOB['status']) as f:
            st = json.load(f)
    except Exception:
        st = None
    if st and not st.get('done'):
        _status(st.get('message', 'Rendering Audio FX...'), float(st.get('progress', 0.0)), True)
    if rc is None and not (st and st.get('done')):
        return 0.2
    try:
        JOB['log'].close()
    except Exception:
        pass
    JOB['proc'] = None
    sc = bpy.data.scenes.get(JOB.get('scene', ''))
    if st and st.get('done') and not st.get('error'):
        try:
            if sc is not None:
                apply_result(sc, st.get('result') or {}, JOB['sig'], JOB['dsr'])
                try:          # the settings moved on while it ran: show the current state again at once
                    cur = desired(sc)
                    if signature(cur) != JOB['sig']:
                        mute_viz_now(sc, cur)
                except Exception as e:
                    print('Mixxer FX: after job', e)
            _status('Audio FX ready  ·  %.1f s' % float((st.get('result') or {}).get('elapsed', 0.0)), 1.0, False, '')
        except Exception as e:
            import traceback
            traceback.print_exc()
            _status('Audio FX: could not apply (%s)' % e, 0.0, False, str(e))
    else:
        err = (st or {}).get('error') or 'the FX process stopped (exit %s)' % rc
        msg = (st or {}).get('message') or err.strip().splitlines()[-1][:160]
        print('Mixxer FX job failed:', err)
        _status('Audio FX failed: %s' % msg, 0.0, False, err)
        if sc is not None:
            ls = last(sc)
            ls['failed'] = JOB['sig']
            _set_last(sc, ls)
    return None


def busy():
    return JOB.get('proc') is not None


# ====================================================================================== applying
def _swap_sound(st, path):
    """Play `path` on strip st (the original is remembered in mx_src_path)."""
    if 'mx_src_path' not in st.keys():
        try:
            st['mx_src_path'] = bpy.path.abspath(st.sound.filepath)
        except Exception:
            return False
    cur = ''
    try:
        cur = bpy.path.abspath(st.sound.filepath)
    except Exception:
        pass
    if os.path.normpath(cur) == os.path.normpath(path):
        return False
    try:
        snd = bpy.data.sounds.load(path, check_existing=True)
        st.sound = snd
        return True
    except Exception as e:
        print('Mixxer FX: cannot play %s: %s' % (path, e))
        return False


def _restore_sound(st):
    p = st.get('mx_src_path')
    if not p:
        return False
    return _swap_sound(st, p)


def _clean_sounds():
    for s in list(bpy.data.sounds):
        try:
            if s.users == 0 and os.sep + 'fx' + os.sep in bpy.path.abspath(s.filepath):
                bpy.data.sounds.remove(s)
        except Exception:
            pass


def _sfx_strip(scene, path):
    """Create / update / remove the SFX track's strip."""
    seq = scene.sequence_editor or scene.sequence_editor_create()
    st = next((s for s in seq.strips if s.get('mixxer') == 'SFX'), None)
    if not path:
        if st is not None:
            seq.strips.remove(st)
        return None
    if st is None:
        ctrl = bake_ctrl()
        start = int(ctrl.get('mx_start', scene.frame_start)) if ctrl else scene.frame_start
        chn = max([s.channel for s in seq.strips] + [0]) + 1
        st = seq.strips.new_sound('MX SFX', path, chn, start)
        st['mixxer'] = 'SFX'
        st['mx_src_path'] = path
        st['mx_umute'] = False
        st['mx_solo'] = False
        return st
    cur = bpy.path.abspath(st.sound.filepath) if st.sound else ''
    if os.path.normpath(cur) != os.path.normpath(path):
        st.sound = bpy.data.sounds.load(path, check_existing=True)
        st['mx_src_path'] = path
    return st


def apply_result(scene, res, sig, dsr):
    from . import studio
    sbl = _strip_by_lane(scene)
    files = res.get('files') or {}
    for ln, st in sbl.items():
        if is_extra(ln):
            continue
        if ln in files and ln in dsr['renders']:
            _swap_sound(st, files[ln])
        else:
            _restore_sound(st)
    sfx = res.get('sfx') or None
    _sfx_strip(scene, (sfx or {}).get('file') if dsr['sfx'] else None)
    studio.apply_audibility(scene)
    viz = res.get('viz') or None
    if viz and viz.get('file') and os.path.exists(viz['file']):
        z = np.load(viz['file'])
        arrays = {k: z[k] for k in z.files}
        viz_apply_set(scene, arrays)
    else:
        viz_restore_all(scene)
    try:                     # screen effects reading a channel that only now exists (a new audio track) wake up
        from . import vfx
        vfx.revalidate(vfx.comp_tree(scene))
    except Exception:
        pass
    _set_last(scene, {'sig': sig, 'files': {k: v for k, v in files.items() if k in dsr['renders']},
                      'sfx': {'file': (sfx or {}).get('file'), 'places': (sfx or {}).get('places', {})}
                      if dsr['sfx'] else None,
                      'viz': viz.get('file') if viz else None})
    _clean_sounds()
    _prune_files(scene)
    _redraw_all()


def apply_original(scene, sig):
    from . import studio
    for ln, st in _strip_by_lane(scene).items():
        if not is_extra(ln):
            _restore_sound(st)
    _sfx_strip(scene, None)
    studio.apply_audibility(scene)
    viz_restore_all(scene)
    _set_last(scene, {'sig': sig, 'files': {}, 'sfx': None, 'viz': None})
    _clean_sounds()
    _status('', 0.0, False, '')
    _redraw_all()


def _prune_files(scene, keep=24):
    """Old renders in the song's fx folder (the newest stay, and anything a strip plays)."""
    fxd = fx_dir(scene)
    if not fxd or not os.path.isdir(fxd):
        return
    used = set()
    for s in bpy.data.sounds:
        try:
            used.add(os.path.normpath(bpy.path.abspath(s.filepath)))
        except Exception:
            pass
    ls = last(scene)
    for v in list((ls.get('files') or {}).values()) + [(ls.get('sfx') or {}).get('file'), ls.get('viz')]:
        if v:
            used.add(os.path.normpath(v))
    try:
        fs = [os.path.join(fxd, f) for f in os.listdir(fxd) if f.endswith(('.wav', '.npz'))]
        fs.sort(key=os.path.getmtime, reverse=True)
        now = time.time()
        for f in fs[keep:]:
            if os.path.normpath(f) not in used and now - os.path.getmtime(f) > 120:
                os.remove(f)
    except OSError:
        pass


def _redraw_all():
    try:
        from . import audioview
        audioview.invalidate()
        audioview.tag_scopes()
        for w in bpy.context.window_manager.windows:
            for a in w.screen.areas:
                if a.type in ('VIEW_3D', 'PROPERTIES', 'SEQUENCE_EDITOR'):
                    a.tag_redraw()
    except Exception:
        pass


# ====================================================================================== visual overrides
def _mesh(key):
    name = 'MX_DATA_Spec' if key.startswith('spec_') else 'MX_DATA_Wave' if key.startswith('wave_') else \
        'MX_DATA_Chan' if key.startswith('ch_') else None
    o = bpy.data.objects.get(name) if name else None
    return o.data if o is not None and o.data is not None else None


def _read(me, name):
    a = me.attributes.get(name)
    if a is None:
        return None
    v = np.empty(len(me.vertices), np.float32)
    a.data.foreach_get('value', v)
    return v


def _write(me, name, values):
    a = me.attributes.get(name) or me.attributes.new(name, 'FLOAT', 'POINT')
    n = len(me.vertices)
    v = np.zeros(n, np.float32)
    src = np.asarray(values, np.float32).ravel()
    v[:min(n, len(src))] = src[:n]
    a.data.foreach_set('value', v)


def _created(me):
    try:
        return list(me.get('mx_fx_created', []))
    except Exception:
        return []


def viz_write(scene, key, values, backup=False):
    """Override a data attribute (its original is kept in o_<key>). Attributes the FX job created (the SFX and
    audio tracks') have no original: muting them keeps the measured data in o_<key> (backup=True) so un-muting
    is instant; fresh job data drops that backup."""
    me = _mesh(key)
    if me is None:
        return
    created = key in _created(me)
    if me.attributes.get(key) is None:
        if not created:
            me['mx_fx_created'] = _created(me) + [key]
    elif not created:
        if me.attributes.get('o_' + key) is None:
            _write(me, 'o_' + key, _read(me, key))
    elif backup:
        if me.attributes.get('o_' + key) is None:
            _write(me, 'o_' + key, _read(me, key))
    elif me.attributes.get('o_' + key) is not None:
        me.attributes.remove(me.attributes['o_' + key])
    _write(me, key, values)
    if key.startswith('ch_'):
        _rekey(scene, key[3:], _read(me, key))


def viz_unmute(scene, key):
    """An SFX / audio track heard again: back to what the FX job measured (kept while it was muted)."""
    me = _mesh(key)
    if me is None or key not in _created(me) or me.attributes.get('o_' + key) is None:
        return False
    v = _read(me, 'o_' + key)
    _write(me, key, v)
    me.attributes.remove(me.attributes['o_' + key])
    if key.startswith('ch_'):
        _rekey(scene, key[3:], v)
    return True


def viz_restore(scene, key):
    me = _mesh(key)
    if me is None:
        return
    cr = _created(me)
    o = me.attributes.get('o_' + key)
    if key in cr:                   # made by the FX job: restoring means removing it (and any backup)
        if o is not None:
            me.attributes.remove(o)
        a = me.attributes.get(key)
        if a is not None:
            me.attributes.remove(a)
        cr.remove(key)
        me['mx_fx_created'] = cr
        if key.startswith('ch_'):
            _drop_channel(key[3:])
        return
    if o is not None:
        v = _read(me, 'o_' + key)
        _write(me, key, v)
        me.attributes.remove(me.attributes['o_' + key])
        if key.startswith('ch_'):
            _rekey(scene, key[3:], v)


def overridden(scene):
    out = set()
    for nm in ('MX_DATA_Spec', 'MX_DATA_Wave', 'MX_DATA_Chan'):
        o = bpy.data.objects.get(nm)
        if o is None or o.data is None:
            continue
        me = o.data
        out |= {a.name[2:] for a in me.attributes if a.name.startswith('o_')}
        out |= set(_created(me))
    return out


_MXO = {}


def _mixxer_originals(scene):
    """Mixxer's own measurement of every channel (the analysis' arrays), cached per file version."""
    d = scene.get('mixxer_dir', '')
    p = os.path.join(d, 'arrays.npz') if d else ''
    try:
        key = (p, os.path.getmtime(p))
    except OSError:
        return {}
    if _MXO.get('key') != key:
        z = np.load(p)
        _MXO.update(key=key, v={k: np.asarray(z[k], np.float32) for k in z.files if k.startswith('ch_')})
        z.close()
    return _MXO['v']


def _dilate(v, w):
    """Moving maximum over +-w frames."""
    out = v.copy()
    for s in range(1, min(w, len(v) - 1) + 1):
        out[s:] = np.maximum(out[s:], v[:-s])
        out[:-s] = np.maximum(out[:-s], v[s:])
    return out


def ss_follow_curve(ss, proc, orig, counter=False):
    """One StemSync channel under an effect, from Mixxer's measurement of the sound before (orig) and after (proc):
    StemSync's own curve, scaled down where the effect took sound away and plus what it added (new hits, echoes,
    tails, a boost). Unchanged sound gives StemSync's curve exactly. Both measurements are compared over +-2 frames,
    so a hit StemSync puts a frame earlier or later than Mixxer still follows. A counter (*_acc) follows the
    change in count and never runs backwards."""
    ss = np.asarray(ss, np.float32)
    n = min(len(ss), len(proc), len(orig))
    v = ss.copy()
    p = np.asarray(proc, np.float32)[:n]
    o = np.asarray(orig, np.float32)[:n]
    if counter:
        v[:n] = np.maximum.accumulate(np.maximum(ss[:n] + (p - o), 0.0))
        return v
    a = _dilate(o, 2)
    e = np.float32(0.02 * max(float(o.max()) if n else 0.0, 1e-3))
    r = np.minimum((_dilate(p, 2) + e) / (a + e), 1.0)
    top = max(1.0, float(ss.max()) * 1.5) if len(ss) else 1.0
    v[:n] = np.clip(ss[:n] * r + np.maximum(p - a, 0.0), 0.0, top)
    return v


def _ss_follow(scene, arrays):
    """A StemSync scene's own channels follow the processed sound by the change Mixxer measured, not by Mixxer's
    measurement itself (ss_follow_curve), so their shape stays StemSync's."""
    try:
        from . import ssbridge
        names = set(ssbridge.adopted_names(scene))
    except Exception:
        names = set()
    if not names:
        return arrays
    me = _mesh('ch_mix')
    mo = _mixxer_originals(scene)
    if me is None or not mo:
        return arrays
    out = dict(arrays)
    for k, proc in arrays.items():
        if not k.startswith('ch_') or k[3:] not in names or k not in mo:
            continue
        ss = _read(me, 'o_' + k) if me.attributes.get('o_' + k) is not None else _read(me, k)
        if ss is None:
            continue
        out[k] = ss_follow_curve(ss, proc, mo[k], counter=k.endswith('_acc'))
    return out


def viz_apply_set(scene, arrays):
    arrays = _ss_follow(scene, arrays)
    keep = set(arrays.keys())
    for k in overridden(scene) - keep:
        viz_restore(scene, k)
    for k, v in arrays.items():
        viz_write(scene, k, v)
    _touch_data()


def viz_restore_all(scene):
    ks = overridden(scene)
    for k in ks:
        viz_restore(scene, k)
    if ks:
        _touch_data()


def _touch_data():
    for nm in ('MX_DATA_Spec', 'MX_DATA_Wave', 'MX_DATA_Chan'):
        o = bpy.data.objects.get(nm)
        if o is not None and o.data is not None:
            o.data.update()
            o.update_tag()
    try:
        from . import audioview
        audioview.invalidate()
    except Exception:
        pass


def _rekey(scene, name, v):
    ctrl = bake_ctrl()
    if ctrl is None or v is None:
        return
    start = int(ctrl.get('mx_start', scene.frame_start))
    fcs = bake._fcurves(ctrl)
    frames = np.arange(len(v), dtype=np.float32) + start
    ctrl[name] = float(v[0]) if len(v) else 0.0
    if name + '_gain' not in ctrl.keys():
        ctrl[name + '_gain'] = 1.0
        try:
            ctrl.id_properties_ui(name + '_gain').update(min=0.0, max=4.0, soft_min=0.0, soft_max=4.0)
        except Exception:
            pass
    bake._key_channel(fcs, '["%s"]' % name, frames, v)
    names = list(ctrl.get('mx_channels', []))
    if name not in names:
        names.append(name)
        ctrl['mx_channels'] = names
    ctrl.update_tag()


def _drop_channel(name):
    ctrl = bake_ctrl()
    if ctrl is None:
        return
    try:
        fcs = bake._fcurves(ctrl)
        fc = fcs.find('["%s"]' % name)
        if fc is not None:
            fcs.remove(fc)
    except Exception:
        pass
    for k in (name,):
        if k in ctrl.keys():
            del ctrl[k]
    names = [n for n in ctrl.get('mx_channels', []) if n != name]
    ctrl['mx_channels'] = names


def original_channel(name):
    o = bpy.data.objects.get('MX_DATA_Chan')
    if o is None or o.data is None:
        return None
    me = o.data
    for k in ('o_ch_' + name, 'ch_' + name):
        if me.attributes.get(k) is not None:
            return _read(me, k)
    return None


def lane_keys(scene, lane):
    """The visual data of a lane: its spectrum, waveform(s) and the channels it is the source of."""
    from . import logicui
    ks = ['spec_' + lane]
    ks += ['wave_mix', 'wave_mix_l', 'wave_mix_r'] if lane == 'mix' else ['wave_' + lane]
    meta = (bake.song_cached(scene) or {}).get('channels', {})
    chans = [n for n, m in meta.items() if m.get('kind') in ('HITS', 'LEVEL', 'GATE')
             and logicui.lane_of_source(m.get('source', '')) == lane]
    if lane == 'mix':
        chans += [c for c in ('bright', 'width') if c in meta]
    accs = [n for n, m in meta.items() if m.get('kind') == 'ACC' and m.get('source') in chans]
    if is_extra(lane):
        chans, accs = [lane, lane + '_hit'], []
    return ks + ['ch_' + c for c in chans + accs]


def mute_viz_now(scene, dsr):
    """Visuals follow mute / solo at once: muted stems go quiet, and in Stems the mix the visualizers read becomes
    the stems you hear (exact waveform, approximate spectrum). The FX job then measures everything properly."""
    if not dsr['follow']:
        return
    heard = dsr['heard']
    me_keys = overridden(scene)
    quiet = viz_muted(dsr['mon'], heard, list(heard.keys()))
    for ln in heard:
        if ln == 'mix' and dsr['mon'] == 'STEMS':
            continue
        ks = lane_keys(scene, ln)
        if ln in quiet:
            for k in ks:
                me = _mesh(k)
                if me is None or me.attributes.get(k) is None:
                    continue
                v = _read(me, k)
                if v is not None and float(np.abs(v).max()) > 0.0:
                    viz_write(scene, k, np.zeros_like(v), backup=is_extra(ln))
        elif is_extra(ln):
            for k in ks:
                viz_unmute(scene, k)
        else:
            for k in ks:
                if k in me_keys and ln not in dsr['renders'] and not dsr['sfx']:
                    viz_restore(scene, k)
    if dsr['mon'] == 'STEMS' and 'mix' in heard:
        stems_quiet = [ln for ln in heard if ln not in ('mix', 'sfx') and ln in quiet]
        extras = [ln for ln in heard if is_extra(ln)]
        if stems_quiet or dsr['renders'] or dsr['sfx'] or extras:
            try:
                instant_mix(scene, heard)
            except Exception as e:
                print('Mixxer: instant mix', e)
        else:
            for k in ('wave_mix', 'wave_mix_l', 'wave_mix_r', 'spec_mix'):
                if k in me_keys:
                    viz_restore(scene, k)
    elif dsr['mon'] == 'MIX' and heard.get('mix', True) and 'mix' not in dsr['renders'] and \
            not dsr.get('mixchain') and any(is_extra(ln) for ln in heard):
        try:                     # the song file plus the SFX / audio tracks you hear
            instant_mix_extras(scene, heard)
        except Exception as e:
            print('Mixxer: instant mix (extras)', e)
    _touch_data()


def _job_refs(scene, what):
    """{lane: value} from the FX job's cache of the originals' references (refs.json)."""
    try:
        from .engine.roles import channel_base
        with open(os.path.join(fx_dir(scene), 'refs.json')) as f:
            roles = (json.load(f) or {}).get('roles') or {}
        return {channel_base(r): float(v[what]) for r, v in roles.items() if v.get(what) is not None}
    except Exception:
        return {}


def spec_refs(scene):
    """{lane: the spectrum's 0 dB point} of the original analysis: stored by newer analyses, else the FX job's
    cache of them."""
    info = bake.song_cached(scene) or {}
    refs = {k: float(v) for k, v in ((info.get('spectrum') or {}).get('refs') or {}).items()}
    return refs or _job_refs(scene, 'spec')


def wave_peaks(scene):
    """{lane: what its stored waveform was divided by} (older analyses: the FX job's cache)."""
    info = bake.song_cached(scene) or {}
    pk = {k: float(v) for k, v in (info.get('wave_peaks') or {}).items() if v}
    return pk or _job_refs(scene, 'peak')


def instant_mix(scene, heard):
    """What the visualizers' Mix reads while you listen to the stems: the stems you hear, summed. The waveform is
    exact (each stem back at its real size); the spectrum adds the stems' band powers (when their references are
    known). Mixxer does this on the click, so the 3D view follows mute and solo at once."""
    me = _mesh('wave_mix')
    if me is None or me.attributes.get('wave_mix') is None:
        return False
    peaks = wave_peaks(scene)
    stems = [ln for ln in heard if ln != 'mix' and not is_extra(ln) and heard.get(ln, True)]
    if any(ln in ('kick', 'snare', 'toms', 'hats', 'cymbals', 'drumrest') for ln in heard):
        stems = [ln for ln in stems if ln != 'drums']     # the drum pieces play instead of the drums stem
    extras = [ln for ln in heard if is_extra(ln) and heard.get(ln, True)]
    pm = float(peaks.get('mix') or 0.0)
    if pm > 0.0 and all(peaks.get(ln) for ln in stems):
        gains = {ln: float(peaks[ln]) / pm for ln in stems}
    else:            # an old analysis without the stems' sizes, before the first FX job: an even blend
        gains = {ln: (1.0 if len(stems) == 1 else 0.6) for ln in stems}
        pm = 0.0
    acc = None
    for ln in stems:
        w = _read(me, 'wave_' + ln)       # what you hear: the original, or processed by Audio FX
        if w is None:
            continue
        acc = w * gains[ln] if acc is None else acc + w * gains[ln]
    for ln in extras:                     # the SFX / audio tracks' waveforms are stored at 0.5 = full scale
        if me.attributes.get('wave_' + ln) is None:
            continue
        g = 0.5 / pm if pm > 0.0 else 0.6
        w = _read(me, 'wave_' + ln)
        acc = w * g if acc is None else acc + w * g
    if acc is None:
        acc = np.zeros(len(me.vertices), np.float32)
    acc = np.clip(acc, -1.5, 1.5)
    for k in ('wave_mix', 'wave_mix_l', 'wave_mix_r'):
        if me.attributes.get(k) is not None:
            viz_write(scene, k, acc)
    sme = _mesh('spec_mix')
    refs = spec_refs(scene)
    if sme is not None and sme.attributes.get('spec_mix') is not None and 'mix' in refs and \
            all(ln in refs for ln in stems):
        P = None
        for ln in stems:
            v = _read(sme, 'spec_' + ln)
            if v is None:
                continue
            p = np.where(v > 0.0, np.power(10.0, (v * 60.0 + refs[ln] - 60.0) / 10.0), 0.0)
            P = p if P is None else P + p
        if P is None:
            P = np.zeros(len(sme.vertices))
        L = 10.0 * np.log10(np.maximum(P, 1e-30))
        viz_write(scene, 'spec_mix', np.clip((L - (refs['mix'] - 60.0)) / 60.0, 0.0, 1.0).astype(np.float32))
    return True


def instant_mix_extras(scene, heard):
    """While you hear the song file: the Mix the visualizers read is the song plus the SFX / audio tracks you hear
    (their waveforms are in the data once the FX job has measured them)."""
    me = _mesh('wave_mix')
    if me is None or me.attributes.get('wave_mix') is None:
        return False
    peaks = wave_peaks(scene)
    pm = float(peaks.get('mix') or 0.0)
    g = 0.5 / pm if pm > 0.0 else 0.6
    extra = None
    for ln in heard:
        if is_extra(ln) and heard.get(ln, True) and me.attributes.get('wave_' + ln) is not None:
            w = _read(me, 'wave_' + ln) * g
            extra = w if extra is None else extra + w
    for k in ('wave_mix', 'wave_mix_l', 'wave_mix_r'):
        if me.attributes.get(k) is None:
            continue
        base = _read(me, 'o_' + k) if me.attributes.get('o_' + k) is not None else _read(me, k)
        viz_write(scene, k, base if extra is None else np.clip(base + extra, -1.5, 1.5))
    return True


# ====================================================================================== the watcher
def ensure_applied(scene):
    """The scene shows what the last result says (after a re-analysis rebuilt the strips or meshes)."""
    ls = last(scene)
    files = ls.get('files') or {}
    sbl = _strip_by_lane(scene)
    for ln, st in sbl.items():
        if is_extra(ln):
            continue
        path = files.get(ln) if ln in files and os.path.exists(files.get(ln, '')) else st.get('mx_src_path')
        if not path:
            continue
        cur = ''
        try:
            cur = bpy.path.abspath(st.sound.filepath) if st.sound else ''
        except Exception:
            pass
        if os.path.normpath(cur) != os.path.normpath(path):
            _swap_sound(st, path)
    sfx = ls.get('sfx') or {}
    if sfx.get('file') and os.path.exists(sfx['file']) and 'sfx' not in sbl:
        _sfx_strip(scene, sfx['file'])


def _tick():
    try:
        sc = bpy.context.scene
    except Exception:
        return 0.5
    from .output import rendering
    if sc is None or not sc.get('mixxer_song') or rendering() or sc.get('mx_live'):
        return 0.5                  # (live mode: no song files to process; its stems are set aside)
    try:
        from . import studio
        studio.apply_audibility(sc)
        dsr = desired(sc)
        sig = signature(dsr)
        now = time.time()
        ls = last(sc)
        if sig != WATCH['sig']:
            WATCH['sig'], WATCH['t'] = sig, now
            _on_sig_change(sc, dsr, sig)
        elif sig != ls.get('sig') and sig != ls.get('failed') and not busy() and now - WATCH['t'] >= SETTLE_S:
            if is_original(dsr):
                apply_original(sc, sig)
            elif launch(sc, dsr, sig):
                if not bpy.app.timers.is_registered(_poll):
                    bpy.app.timers.register(_poll, first_interval=0.15, persistent=True)
        if not busy():
            ensure_applied(sc)
    except Exception as e:
        import traceback
        traceback.print_exc()
        print('Mixxer FX watcher:', e)
    return WATCH_S


def kick(now=True):
    """Something changed (mute, solo, monitor, a plug-in ...): the visuals follow at once, the job starts after
    the settle time."""
    WATCH['t'] = 0.0
    if not now:
        return
    try:
        sc = bpy.context.scene
        if sc is None or not sc.get('mixxer_song') or sc.get('mx_live'):
            return
        from . import studio
        studio.apply_audibility(sc)
        dsr = desired(sc)
        sig = signature(dsr)
        if sig != WATCH['sig']:
            WATCH['sig'], WATCH['t'] = sig, time.time()
            _on_sig_change(sc, dsr, sig)
    except Exception as e:
        import traceback
        traceback.print_exc()
        print('Mixxer FX kick:', e)


def _on_sig_change(sc, dsr, sig):
    """The settings changed: show it at once. Back to what the last job result was made for (solo on, off, on
    again): its arrays again; otherwise the instant version until the job measures the new state."""
    ls = last(sc)
    if sig != ls.get('sig'):
        mute_viz_now(sc, dsr)
        return
    if not dsr['follow']:
        return
    f = ls.get('viz')
    if f and os.path.exists(f):
        try:
            z = np.load(f)
            viz_apply_set(sc, {k: z[k] for k in z.files})
            return
        except Exception as e:
            print('Mixxer FX: re-apply', e)
    viz_restore_all(sc)


def render_now(scene):
    """Re-render even if the signature says it is up to date."""
    ls = last(scene)
    ls['sig'] = None
    ls.pop('failed', None)
    _set_last(scene, ls)
    WATCH['sig'] = None


# ====================================================================================== registration
def register():
    if not bpy.app.timers.is_registered(_tick):
        bpy.app.timers.register(_tick, first_interval=1.0, persistent=True)


def unregister():
    for fn in (_tick, _poll):
        if bpy.app.timers.is_registered(fn):
            bpy.app.timers.unregister(fn)
    p = JOB.get('proc')
    if p is not None:
        try:
            p.terminate()
        except Exception:
            pass
