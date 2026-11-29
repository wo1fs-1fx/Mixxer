"""Bring an analysis into the scene.

StemSync contract (unchanged, so the StemSync add-on and its drivers work on Mixxer scenes):
  AUDIO_CTRL   empty with one custom property per channel keyed on every frame, plus <name>_gain (0-4).
Mixxer additions:
  MX_DATA_Chan   mesh, one vertex per frame, float attributes ch_<channel>   (geometry nodes read these)
  MX_DATA_Spec   mesh, frames x 64 vertices, attributes spec_<source>       (log-frequency spectrum, 0..1)
  MX_DATA_Wave   mesh, one vertex per waveform sample, attributes wave_<source> (decimated audio, about -1..1)
  sound strips   the mix (and the stems, muted) in the sequencer, so playback and video export have audio
  markers        sections (Intro / Build / DROP / Break ...) on the timeline
"""
import json
import time
import os

import bpy
import numpy as np

CTRL = 'AUDIO_CTRL'
DATA_COLL = 'MX_Data'
CTRL_COLL = 'MX_Control'
SOURCES = ['mix', 'drums', 'bass', 'vocals', 'other', 'guitar', 'keys', 'synth', 'fx', 'kick', 'snare', 'hats']


def _coll(name, parent=None, hide=False):
    sc = bpy.context.scene
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in {x.name for x in sc.collection.children_recursive}:
        (parent or sc.collection).children.link(c)
    if hide:
        c.hide_render = True
        c.hide_viewport = False
        c.hide_select = True
    return c


# (what of an object a renderer draws: a mesh without faces - the song's data meshes are points - draws nothing)
_DRAWN = ('CURVE', 'FONT', 'SURFACE', 'META', 'VOLUME', 'CURVES', 'POINTCLOUD', 'GREASEPENCIL')


def hide_data(o):
    """v56: a data object with something to draw - a source mesh with faces: the lattice's tile, the sponge, the
    gyroid - is off in the views, as it is in a render. Shown as Bounds kept it out of a Rendered view up to Blender
    4.1; since 4.2 EEVEE draws an object shown as Bounds or Wire like any other (as Cycles does), and Mixxer's view
    is Rendered: it stood there white and still, under the preset that reads it and under every preset put on after
    it (a render never had it: hide_render). The nodes that read it get it all the same - an Object Info node reads
    an object that is off in the views. The song's own data meshes are points, draw nothing and stay as they were.
    -> True if it was switched off now."""
    if o is None:
        return False
    drawn = o.type in _DRAWN or (o.type == 'MESH' and o.data is not None and len(o.data.polygons) > 0)
    if drawn and not o.hide_viewport:
        o.hide_viewport = True
        return True
    return False


def tidy_data():
    """v56: every object of the data collection through hide_data - a file from before v56 has its source meshes
    standing in the view, and so would a data mesh made by code that does not call it. -> how many it switched off."""
    c = bpy.data.collections.get(DATA_COLL)
    return sum(1 for o in (c.objects if c is not None else ()) if hide_data(o))


def load(analysis_dir):
    info = json.load(open(os.path.join(analysis_dir, 'analysis.json')))
    z = np.load(os.path.join(analysis_dir, 'arrays.npz'))
    arrays = {k: z[k] for k in z.files if not k.startswith('bt_')}     # (Beat This!'s logits stay in the cache)
    _ensure_bar(info, arrays)
    return info, arrays


def _ensure_bar(info, arrays):
    """Songs analysed before tempo maps have no 'bar' channel: one bar every beats-per-bar beats (what their bars
    were), so the orbit and laser drivers that count bars work on them too."""
    if 'ch_bar' in arrays or 'ch_beat' not in arrays:
        return
    q = max(1, int((info.get('beats') or {}).get('beats_per_bar', 4) or 4))
    arrays['ch_bar'] = np.asarray(arrays['ch_beat'], dtype=np.float32) / float(q)
    info.setdefault('channels', {})['bar'] = {'name': 'bar', 'kind': 'BEAT', 'source': 'beat'}
    order = info.get('channel_order')
    if isinstance(order, list) and 'bar' not in order:
        order.append('bar')


# ------------------------------------------------------------------------------------ AUDIO_CTRL (StemSync)
def _fcurves(idb):
    """Channel bag F-curves of idb's action (Blender 5 layered actions)."""
    from bpy_extras.anim_utils import action_ensure_channelbag_for_slot
    ad = idb.animation_data or idb.animation_data_create()
    act = ad.action
    if act is None:
        act = bpy.data.actions.new(idb.name + '_Audio')
        ad.action = act
    if ad.action_slot is None:
        slot = act.slots.new(id_type=idb.id_type, name=idb.name)
        ad.action_slot = slot
    return action_ensure_channelbag_for_slot(act, ad.action_slot).fcurves


def _key_channel(fcs, path, frames, values):
    fc = fcs.find(path)
    if fc is not None:
        fcs.remove(fc)
    fc = fcs.new(path)
    n = len(frames)
    fc.keyframe_points.add(n)
    co = np.empty(2 * n, dtype=np.float32)
    co[0::2] = frames
    co[1::2] = values
    fc.keyframe_points.foreach_set('co', co)
    fc.keyframe_points.foreach_set('interpolation', np.ones(n, dtype=np.int32))  # LINEAR
    fc.update()
    return fc


def bake_ctrl(scene, info, arrays, start, keep=()):
    """keep: channels whose F-curves stay as they are (a StemSync scene's own, the first time it connects)."""
    ctrl = bpy.data.objects.get(CTRL)
    if ctrl is None:
        ctrl = bpy.data.objects.new(CTRL, None)
        ctrl.empty_display_type = 'SPHERE'
        ctrl.empty_display_size = 0.2
        _coll(CTRL_COLL).objects.link(ctrl)
        ctrl.hide_render = True
    ctrl.hide_viewport = True
    names = [k[3:] for k in arrays if k.startswith('ch_')]
    n = int(info['n_frames'])
    frames = np.arange(n, dtype=np.float32) + start
    fcs = _fcurves(ctrl)
    for nm in names:
        v = np.asarray(arrays['ch_' + nm], dtype=np.float32)[:n]
        if nm in keep:
            if nm + '_gain' not in ctrl.keys():
                ctrl[nm + '_gain'] = 1.0
            continue
        ctrl[nm] = float(v[0]) if len(v) else 0.0
        lim = max(1.0, float(v.max()) if len(v) else 1.0)
        try:
            ctrl.id_properties_ui(nm).update(min=0.0 if v.min() >= 0 else float(v.min()), soft_min=0.0, max=lim,
                                             soft_max=lim, description='Mixxer / StemSync audio channel (baked)')
        except Exception:
            pass
        _key_channel(fcs, '["%s"]' % nm, frames, v)
        g = nm + '_gain'
        if g not in ctrl.keys():
            ctrl[g] = 1.0
            ctrl.id_properties_ui(g).update(min=0.0, max=4.0, soft_min=0.0, soft_max=4.0,
                                            description='Intensity of %s without re-baking' % nm)
    # a channel the last song (or stem set) had and this one hasn't (Guitar after a 4-stem split, the drum pieces
    # after Drums in One Stem) goes silent instead of keeping the old curve
    for nm in list(ctrl.get('mx_song_channels', []) or []):
        if nm in names or nm in keep:
            continue
        fc = fcs.find('["%s"]' % nm)
        if fc is not None:
            fcs.remove(fc)
        if nm in ctrl.keys():
            ctrl[nm] = 0.0
    ctrl['mx_song_channels'] = names
    ctrl['mx_channels'] = names
    ctrl['mx_start'] = start
    ctrl['mx_fps'] = info['fps']
    ctrl['mx_bpb'] = int((info.get('beats') or {}).get('beats_per_bar', 4) or 4)
    return ctrl


# ------------------------------------------------------------------------------------ data meshes
def _data_mesh(name, count, attrs, props=None):
    obj = bpy.data.objects.get(name)
    me = bpy.data.meshes.new(name)
    me.vertices.add(int(count))
    for an, arr in attrs.items():
        a = me.attributes.new(an, 'FLOAT', 'POINT')
        a.data.foreach_set('value', np.ascontiguousarray(arr, dtype=np.float32).ravel()[:count])
    if obj is None:
        obj = bpy.data.objects.new(name, me)
        _coll(DATA_COLL, hide=True).objects.link(obj)
    else:
        old = obj.data
        obj.data = me
        if old is not None and old.users == 0:
            bpy.data.meshes.remove(old)
    me.name = name
    obj.hide_render = True
    obj.display_type = 'BOUNDS'
    obj.hide_select = True
    for k, v in (props or {}).items():
        obj[k] = v
    return obj


def bake_data(info, arrays, start):
    n = int(info['n_frames'])
    B = int(info['spectrum']['bands'])
    chans = {('ch_' + k[3:]): np.asarray(v, np.float32)[:n] for k, v in arrays.items() if k.startswith('ch_')}
    common = {'mx_frames': n, 'mx_start': start, 'mx_fps': float(info['fps']), 'mx_bands': B,
              'mx_wave_sr': float(info['wave_sr'])}
    o_ch = _data_mesh('MX_DATA_Chan', n, chans, common)
    spec = {k: np.asarray(v, np.float32)[:n].reshape(-1) for k, v in arrays.items() if k.startswith('spec_')}
    o_sp = _data_mesh('MX_DATA_Spec', n * B, spec, common)
    waves = {k: np.asarray(v, np.float32) for k, v in arrays.items() if k.startswith('wave_')}
    nw = max(len(v) for v in waves.values())
    waves = {k: np.pad(v, (0, nw - len(v))) for k, v in waves.items()}
    o_wv = _data_mesh('MX_DATA_Wave', nw, waves, dict(common, mx_wave_count=nw))
    return o_ch, o_sp, o_wv


# ------------------------------------------------------------------------------------ sound + markers
def bake_sound(scene, info, start, stems_audible=False, analysis_dir=None):
    seq = scene.sequence_editor or scene.sequence_editor_create()
    same = analysis_dir is not None and scene.get('mixxer_dir') == analysis_dir
    from . import tracks
    if not same:
        tracks.reset_song(scene)        # a new song: its folder starts open, with no audio tracks of the last one
    keep = {}   # the mixer's volume / mute / solo per stem survive a re-analysis of the same song
    for s in list(seq.strips):
        if s.get('mx_track'):           # your audio tracks stay with their song
            continue
        if s.get('mixxer'):
            keep[s['mixxer']] = (float(s.volume), bool(s.get('mx_umute', False)), bool(s.get('mx_solo', False)))
            seq.strips.remove(s)
    ch = 1
    made = []
    from .engine.roles import DRUM_PIECES

    def order(s):          # the drum pieces (Split Drums) right after Drums; everything else as before
        r = s['role']
        if r in DRUM_PIECES:
            return (True, 'DRUMS', 1 + DRUM_PIECES.index(r))
        return (r != 'MIX', r, 0)
    srcs = sorted(info['sources'], key=order)
    mix_real = not info.get('mix_is_stem_sum')
    for s in srcs:
        p = s.get('path')
        if not p or not os.path.exists(p):
            continue
        st = seq.strips.new_sound(('MX ' + s['label'])[:60], p, ch, start)
        st['mixxer'] = s['role']
        st['mx_umute'] = False
        st['mx_solo'] = False
        if s['role'] == 'MIX':
            st.mute = False
        else:
            st.mute = mix_real and not stems_audible
        if same and s['role'] in keep:
            vol, um, solo = keep[s['role']]
            st.volume = vol
            st['mx_umute'] = um
            st['mx_solo'] = solo
        made.append(st.name)
        ch += 1
    # drum pieces (Split Drums) start at the Drums track's level: its fader is their group's
    drums = next((x for x in seq.strips if x.get('mixxer') == 'DRUMS'), None)
    if drums is not None:
        for x in seq.strips:
            if x.get('mixxer') in DRUM_PIECES and not (same and x['mixxer'] in keep):
                x.volume = float(drums.volume)
        drums['mx_gvol'] = float(drums.volume)
    if not mix_real:
        try:
            scene.mixxer.stems_audible = True
        except Exception:
            pass
    try:
        from . import studio
        studio.apply_audibility(scene)
    except Exception as e:
        print('Mixxer: audibility', e)
    scene.sync_mode = 'AUDIO_SYNC'
    try:
        scene.use_audio_scrub = True
    except Exception:
        pass
    return made


def bake_markers(scene, info, start):
    fps = info['fps']
    old = set(scene.get('mx_markers', []))
    for m in list(scene.timeline_markers):
        if m.name in old or m.name.startswith('▸'):
            scene.timeline_markers.remove(m)
    names = []
    for s in info['sections']:
        lab = s['label'].upper() if s['label'] == 'Drop' else s['label']
        f = start + int(round(s['start'] * fps))
        m = scene.timeline_markers.new('▸ ' + lab, frame=f)
        names.append(m.name)
    scene['mx_markers'] = names
    return names


# ------------------------------------------------------------------------------------ all
def bake(scene, analysis_dir, start=1, stems_audible=False, adopt=False):
    """adopt: a StemSync scene (ssbridge.py): its keyed channels stay as they are (they become the originals the
    data meshes hold), its fps, frame range and own strips' timing too; Mixxer adds the rest."""
    info, arrays = load(analysis_dir)
    fps = int(info['fps'])
    keep_curves = ()
    feel_state = None
    try:                    # how fast the song feels: intensity, feel and feel_bar (songfeel.py), baked with the rest
        from . import songfeel
        feel_state = songfeel.prepare(info, arrays, analysis_dir, scene)
    except Exception as e:
        print('Mixxer feel:', e)
    notes_state = None
    try:                    # bass notes (songnotes.py): bass_note and bass_pitch, when the song has them and they're on
        from . import songnotes
        notes_state = songnotes.prepare(info, arrays, analysis_dir, scene)
    except Exception as e:
        print('Mixxer bass notes:', e)
    if adopt:
        from . import ssbridge
        c0 = bpy.data.objects.get(CTRL)
        again = ssbridge.connected(scene) and c0 is not None and c0.get('mx_start') is not None
        start = int(c0['mx_start']) if again else ssbridge.first_frame()
        n = int(info['n_frames'])
        ss = ssbridge.originals(n, start)            # StemSync's curves: kept in the file, sampled the first time
        ssbridge.store_originals(ss, start)
        lanes = [str(s.get('role', '')).lower() for s in info.get('sources', [])]
        chm = info.setdefault('channels', {})
        for nm, v in ss.items():
            arrays['ch_' + nm] = v
            m = chm.get(nm) or ssbridge.guess_meta(nm, lanes)
            m = dict(m, ss=True)
            if m.get('kind') == 'HITS':
                m['hits'] = ssbridge.hits_of(v)
            chm[nm] = m
        # the first time their F-curves stay exactly as StemSync made them; later bakes (a re-analysis) re-key them
        # from the kept originals, so a mute or an effect active at that moment never sticks
        keep_curves = set() if again else set(ss)
    else:
        scene.render.fps = fps
        scene.render.fps_base = 1.0
        scene.frame_start = start
        scene.frame_end = start + int(info['n_frames']) - 1
    ctrl = bake_ctrl(scene, info, arrays, start, keep=keep_curves)
    if adopt:
        ctrl['mx_ss_channels'] = sorted(ss)
    data = bake_data(info, arrays, start)
    bake_sound(scene, info, start, stems_audible, analysis_dir)
    if adopt:
        ssbridge.mute_own_strips(scene, True)
        scene[ssbridge.FLAG] = 1
        if ssbridge.PENDING in scene.keys():
            del scene[ssbridge.PENDING]
    bake_markers(scene, info, start)
    keep = {k: info[k] for k in ('name', 'duration', 'fps', 'n_frames', 'key', 'loudness', 'sections', 'sources',
                                 'mix_is_stem_sum', 'wave_sr', 'wave_peaks', 'chords', 'channel_overrides',
                                 'separation', 'drumsep')
            if k in info}
    b = dict(info['beats'])
    b.pop('beat_times', None)
    b.pop('downbeats', None)            # (long lists: transport reads them from analysis.json)
    keep['beats'] = b
    keep['analysis_dir'] = analysis_dir
    # the project tempo with the file: the beat grid itself (every beat, the bar lines), so the bars, the click and
    # everything keyed on them stay right on a Mac without this song's cache folder (transport.grid_cache)
    bb = info.get('beats') or {}
    if bb.get('beat_times'):
        scene['mixxer_beats'] = {'t': [float(x) for x in bb['beat_times']],
                                 'd': [int(x) for x in (bb.get('downbeats') or [])],
                                 'b0': int(bb.get('beat0_index', 0)), 'q': int(bb.get('beats_per_bar', 4) or 4),
                                 'stamp': time.time()}
    elif 'mixxer_beats' in scene.keys():
        del scene['mixxer_beats']
    keep['channels'] = {k: {kk: vv for kk, vv in m.items() if kk not in ('hit_times', 'hit_strengths')}
                        for k, m in info['channels'].items()}
    scene['mixxer_song'] = json.dumps(keep, default=float)
    scene['mixxer_dir'] = analysis_dir
    try:
        from . import songfeel
        songfeel.after_bake(scene, feel_state)
    except Exception as e:
        print('Mixxer feel:', e)
    try:
        from . import songnotes
        songnotes.after_bake(scene, notes_state)
    except Exception as e:
        print('Mixxer bass notes:', e)
    try:                    # (v39: an FX Playlist preset that is on plays the new song - viz/fxplaylist.py)
        from .viz import fxplaylist
        fxplaylist.rekey(scene)
    except Exception as e:
        print('Mixxer FX Playlist drive:', e)
    return info, ctrl, data


# ------------------------------------------------------------------------------------ partial updates (Studio)
def write_channels(scene, values, meta=None):
    """Re-key some AUDIO_CTRL channels and refresh MX_DATA_Chan after a re-detect or a section edit.
    values: {name: float array per frame}; meta: {name: channel info} for the song summary."""
    ctrl = bpy.data.objects.get(CTRL)
    data = bpy.data.objects.get('MX_DATA_Chan')
    if ctrl is None or data is None:
        return []
    start = int(ctrl.get('mx_start', scene.frame_start))
    n = len(data.data.vertices)
    frames = np.arange(n, dtype=np.float32) + start
    fcs = _fcurves(ctrl)
    me = data.data
    done = []
    for nm, v in values.items():
        v = np.asarray(v, dtype=np.float32)[:n]
        if len(v) < n:
            v = np.pad(v, (0, n - len(v)))
        ctrl[nm] = float(v[0]) if n else 0.0
        _key_channel(fcs, '["%s"]' % nm, frames, v)
        g = nm + '_gain'
        if g not in ctrl.keys():
            ctrl[g] = 1.0
        a = me.attributes.get('ch_' + nm) or me.attributes.new('ch_' + nm, 'FLOAT', 'POINT')
        a.data.foreach_set('value', np.ascontiguousarray(v))
        o = me.attributes.get('o_ch_' + nm)       # Audio FX visuals hold this channel: the original changed
        if o is not None:
            o.data.foreach_set('value', np.ascontiguousarray(v))
        done.append(nm)
    names = list(ctrl.get('mx_channels', []))
    for nm in done:
        if nm not in names:
            names.append(nm)
    ctrl['mx_channels'] = names
    me.update()
    data.update_tag()
    ctrl.update_tag()
    try:                # a StemSync channel Mixxer re-detected is Mixxer's from now on
        from . import ssbridge
        for nm in done:
            ssbridge.forget(nm)
    except Exception:
        pass
    if meta:
        info = song(scene) or {}
        ch = info.setdefault('channels', {})
        for nm, m in meta.items():
            ch[nm] = {k: v for k, v in m.items() if k not in ('hit_times', 'hit_strengths')}
        scene['mixxer_song'] = json.dumps(info, default=float)
    return done


def rebake_channels(scene, analysis_dir, names):
    info, arrays = load(analysis_dir)
    vals = {nm: arrays['ch_' + nm] for nm in names if 'ch_' + nm in arrays}
    done = write_channels(scene, vals, {nm: info['channels'][nm] for nm in vals if nm in info.get('channels', {})})
    if any(nm in ('kick', 'snare', 'hats', 'toms', 'cymbals') for nm in done):
        try:                                # new drum hits: the intensity and the feel follow
            from . import songfeel
            songfeel.refresh(scene)
        except Exception as e:
            print('Mixxer feel after re-detecting:', e)
    return done


def persist(analysis_dir, values=None, info_updates=None):
    """Write edited channels / analysis keys back to the song's cache folder (so a re-drop keeps them)."""
    if not analysis_dir or not os.path.exists(os.path.join(analysis_dir, 'analysis.json')):
        return False
    if values:
        z = np.load(os.path.join(analysis_dir, 'arrays.npz'))
        arrays = {k: z[k] for k in z.files}
        z.close()
        for k, v in values.items():
            arrays['ch_' + k] = np.asarray(v, dtype=np.float32)
        np.savez(os.path.join(analysis_dir, 'arrays.npz'), **arrays)
    if info_updates:
        p = os.path.join(analysis_dir, 'analysis.json')
        info = json.load(open(p))
        info.update(info_updates)
        with open(p, 'w') as f:
            json.dump(info, f, indent=1, default=float)
    return True


def set_sections(scene, secs):
    """Replace the song's sections (Studio > Sections): new drop / build / section / energy channels, markers."""
    from .engine import structure
    info = song(scene) or {}
    fps = int(info.get('fps', scene.render.fps))
    data = bpy.data.objects.get('MX_DATA_Chan')
    n = len(data.data.vertices) if data else int(info.get('n_frames', 0))
    bpm = float((info.get('beats') or {}).get('bpm', 120.0)) or 120.0
    bar_len = int((info.get('beats') or {}).get('beats_per_bar', 4) or 4) * 60.0 / bpm
    secs = sorted(secs, key=lambda x: x['start'])
    dur = float(info.get('duration', n / float(fps)))
    for i, x in enumerate(secs):
        x['end'] = secs[i + 1]['start'] if i + 1 < len(secs) else dur
        x['drop_start'] = x['label'] == 'Drop'
        x.setdefault('energy', 0.5)
    vals = structure.section_channels(secs, fps, n, bar_len)
    write_channels(scene, vals)
    info['sections'] = secs
    scene['mixxer_song'] = json.dumps(info, default=float)
    ctrl = bpy.data.objects.get(CTRL)
    start = int(ctrl.get('mx_start', scene.frame_start)) if ctrl else scene.frame_start
    bake_markers(scene, {'fps': fps, 'sections': secs}, start)
    persist(scene.get('mixxer_dir'), vals, {'sections': secs})
    try:                                   # the feel per section follows the new sections (before the cameras)
        from . import songfeel
        songfeel.refresh(scene, cameras=False)
    except Exception as e:
        print('Mixxer feel after the sections changed:', e)
    try:                                   # the cameras that follow the arrangement follow the new one
        from . import scenes, orbits
        orbits.refresh(scene)
        if scenes.cams_on(scene):
            scenes.section_cameras(scene, True)
        from . import sectioncams
        sectioncams.sync(scene)
        sectioncams.after_song(scene)
    except Exception as e:
        print('Mixxer: cameras after the sections changed:', e)
    return secs


def song(scene):
    s = scene.get('mixxer_song')
    try:
        return json.loads(s) if s else None
    except Exception:
        return None


_SONG = {'s': None, 'v': None}
_HITS = {}


def channel_hits(scene, name):
    """A channel's detected hits [(time s, strength)], from the song's analysis.json (the scene's copy of the song
    leaves them out to stay small); read once per change of that file."""
    d = scene.get('mixxer_dir', '')
    p = os.path.join(bpy.path.abspath(d), 'analysis.json') if d else ''
    try:
        mt = os.path.getmtime(p) if p else 0.0
    except OSError:
        mt = 0.0
    key = (p, mt)
    if _HITS.get('key') != key:
        chans = {}
        try:
            with open(p) as f:
                info = json.load(f)
            for nm, m in (info.get('channels') or {}).items():
                t = m.get('hit_times') if isinstance(m, dict) else None
                if t:
                    w = m.get('hit_strengths') or []
                    chans[nm] = (list(t), list(w) if len(w) == len(t) else [1.0] * len(t))
        except Exception:
            chans = {}
        _HITS.clear()
        _HITS.update(key=key, chans=chans)
    t, w = _HITS['chans'].get(name, ([], []))
    return list(zip(t, w))


def song_cached(scene):
    """song() for readers that don't change the result (drawing, panels): parsed once per change of the song.
    Callers must not modify what it returns."""
    s = scene.get('mixxer_song')
    if not s:
        return None
    if _SONG['s'] == s:
        return _SONG['v']
    try:
        v = json.loads(s)
    except Exception:
        return None
    _SONG['s'], _SONG['v'] = s, v
    return v
