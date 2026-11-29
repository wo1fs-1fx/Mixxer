"""StemSync scenes in Mixxer's Studio.

A .blend made with the StemSync add-on (or the StemSync skill) drives its scene from AUDIO_CTRL: one custom
property per channel keyed on every frame, plus <name>_gain (0-4); its links are drivers (b + a*ch*g ...) whose
Base and Amount live on the driven data-block as ss_<key>_b / ss_<key>_a.

Mixxer opens such a scene without rebuilding it ("Connect to the Studio"): it analyses the scene's audio for the
Studio (tracks, beat grid, sections, waveforms; a lone mix is split into stems) and then
  - keeps StemSync's channels exactly as they are: their curves become the originals that mute / solo, Visuals Follow
    and Audio FX work from (and come back to when those are off), and their gains are the Mixer's sends;
  - adds only the channels StemSync doesn't have (drop, build, energy, ...);
  - plays the audio through Mixxer's strips (the scene's own sound strips are muted while it is connected);
  - adds no stage, Look, camera or render settings and leaves the fps, the frame range and the timeline alone.
Visual FX go into the scene's own compositor just before its output (a plain pass-through tree when it has none).
The links (every driver reading a channel, with its Base / Amount) are listed in the Studio's Inspector.

StemSync's originals are kept in the .blend (hidden mesh MX_SS_Orig, one vertex per frame), so re-analysing the
song, un-muting or bypassing an effect always brings back StemSync's own curves.
"""
import json
import os
import time

import bpy
import numpy as np

CTRL = 'AUDIO_CTRL'
ORIG = 'MX_SS_Orig'
FLAG = 'mx_ss_connected'
PENDING = 'mx_ss_pending'


def ctrl():
    return bpy.data.objects.get(CTRL)


def _fcurves_ro(idb):
    ad = getattr(idb, 'animation_data', None)
    if ad is None or ad.action is None:
        return []
    try:
        from bpy_extras.anim_utils import action_get_channelbag_for_slot
        cb = action_get_channelbag_for_slot(ad.action, ad.action_slot)
        return list(cb.fcurves) if cb is not None else []
    except Exception:
        return list(getattr(ad.action, 'fcurves', None) or [])


def channel_curves(c=None):
    """{name: F-curve} of AUDIO_CTRL's channels (its keyed custom properties, not the gains or bookkeeping)."""
    c = c or ctrl()
    out = {}
    if c is None:
        return out
    for fc in _fcurves_ro(c):
        dp = fc.data_path
        if fc.array_index or not (dp.startswith('["') and dp.endswith('"]')):
            continue
        nm = dp[2:-2]
        if nm.endswith('_gain') or nm.startswith(('mx_', 'ss_')) or len(fc.keyframe_points) < 2:
            continue
        out[nm] = fc
    return out


# ====================================================================================== what kind of scene
def is_stemsync_scene(scene):
    """A scene driven by AUDIO_CTRL's keyed channels that isn't a Mixxer song (yet)."""
    if scene is None or scene.get('mixxer_song'):
        return False
    return bool(channel_curves())


def connected(scene):
    return bool(scene is not None and scene.get(FLAG))


def adopting(scene):
    """The next bake keeps StemSync's channels: a StemSync scene being connected, or one already connected."""
    return bool(scene is not None and (scene.get(PENDING) or scene.get(FLAG)))


def adopted_names(scene=None):
    c = ctrl()
    return list(c.get('mx_ss_channels', [])) if c is not None else []


# ====================================================================================== the scene's audio
def _audio_exts():
    from .engine.audio_io import AUDIO_EXTS
    return AUDIO_EXTS


def _abs(path, lib=None):
    try:
        p = bpy.path.abspath(path, library=lib)
    except Exception:
        p = path
    return os.path.normpath(p) if p else ''


def find_audio(scene):
    """(existing, missing) audio files of a StemSync scene: what its own sound strips play, else the paths the
    StemSync add-on stored, else the sounds in the file."""
    exts = _audio_exts()
    groups = [[], [], []]
    seq = scene.sequence_editor
    if seq is not None:
        for s in getattr(seq, 'strips_all', seq.strips):
            if s.type == 'SOUND' and s.sound is not None and not s.get('mixxer') and not s.get('mx_track'):
                groups[0].append(_abs(s.sound.filepath, s.sound.library))

    def walk(v, depth=0):
        if depth > 8:
            return
        if isinstance(v, str):
            if v.lower().endswith(exts):
                groups[1].append(_abs(v))
            return
        try:
            keys = v.keys()
        except Exception:
            keys = None
        if keys is not None:
            for k in keys:
                walk(v[k], depth + 1)
            return
        if isinstance(v, (list, tuple)) or type(v).__name__ in ('IDPropertyArray', 'IDPropertyGroupViewItems'):
            for x in v:
                walk(x, depth + 1)
    for holder in (scene, ctrl()):
        if holder is None:
            continue
        for k in holder.keys():
            if 'stemsync' in k.lower() or k.lower().startswith(('ss_', 'stemsync')):
                walk(holder[k])
    mine = set()
    if seq is not None:
        for s in getattr(seq, 'strips_all', seq.strips):
            if s.type == 'SOUND' and s.sound is not None and (s.get('mixxer') or s.get('mx_track')):
                mine.add(s.sound.name)
    for snd in bpy.data.sounds:
        if snd.filepath and snd.name not in mine:
            groups[2].append(_abs(snd.filepath, snd.library))
    for g in groups:
        seen, ex, miss = set(), [], []
        for p in g:
            if not p or p in seen or not p.lower().endswith(exts):
                continue
            seen.add(p)
            (ex if os.path.isfile(p) else miss).append(p)
        if ex or miss:
            return ex, miss
    return [], []


# ====================================================================================== channel originals
def _sample(fc, frames):
    n = len(fc.keyframe_points)
    co = np.empty(2 * n, np.float32)
    fc.keyframe_points.foreach_get('co', co)
    xs, ys = co[0::2].astype(np.float64), co[1::2]
    if n >= 2 and np.all(np.diff(xs) > 0):
        return np.interp(frames, xs, ys).astype(np.float32)
    return np.array([fc.evaluate(float(f)) for f in frames], np.float32)


def first_frame():
    fcs = channel_curves()
    starts = []
    for fc in fcs.values():
        if len(fc.keyframe_points):
            starts.append(fc.keyframe_points[0].co[0])
    return int(round(min(starts))) if starts else 1


def originals(n, start):
    """{name: per-frame values} of StemSync's channels over [start, start + n): from MX_SS_Orig when it holds them
    (a connected scene: AUDIO_CTRL may be muted or processed right now), else sampled from AUDIO_CTRL."""
    o = bpy.data.objects.get(ORIG)
    out = {}
    if o is not None and o.data is not None and o.get('mx_start') is not None:
        me = o.data
        s0 = int(o['mx_start'])
        m = len(me.vertices)
        for a in me.attributes:
            if not a.name.startswith('ss_'):
                continue
            v = np.empty(m, np.float32)
            a.data.foreach_get('value', v)
            x = np.zeros(n, np.float32)
            src0 = start - s0
            for i in range(n):
                j = src0 + i
                if 0 <= j < m:
                    x[i] = v[j]
            out[a.name[3:]] = x
        if out:
            return out
    frames = np.arange(n, dtype=np.float64) + start
    for nm, fc in channel_curves().items():
        out[nm] = _sample(fc, frames)
    return out


def store_originals(vals, start):
    """Keep StemSync's curves in the file (a hidden mesh, one vertex per frame)."""
    n = max((len(v) for v in vals.values()), default=0)
    o = bpy.data.objects.get(ORIG)
    me = bpy.data.meshes.new(ORIG)
    me.vertices.add(n)
    for nm, v in vals.items():
        a = me.attributes.new('ss_' + nm, 'FLOAT', 'POINT')
        x = np.zeros(n, np.float32)
        x[:len(v)] = v
        a.data.foreach_set('value', x)
    if o is None:
        o = bpy.data.objects.new(ORIG, me)
        from .bake import _coll, DATA_COLL
        _coll(DATA_COLL, hide=True).objects.link(o)
    else:
        old = o.data
        o.data = me
        if old is not None and old.users == 0:
            bpy.data.meshes.remove(old)
    me.name = ORIG
    o['mx_start'] = int(start)
    o.hide_render = True
    o.hide_select = True
    o.display_type = 'BOUNDS'
    return o


def forget(name):
    """A channel Mixxer re-detected (Hit Detection) is Mixxer's from now on."""
    c = ctrl()
    if c is not None and name in c.get('mx_ss_channels', []):
        c['mx_ss_channels'] = [x for x in c['mx_ss_channels'] if x != name]
    o = bpy.data.objects.get(ORIG)
    if o is not None and o.data is not None:
        a = o.data.attributes.get('ss_' + name)
        if a is not None:
            o.data.attributes.remove(a)


# ====================================================================================== channel meta
DRUMS = ('kick', 'snare', 'hats', 'hat', 'hihat', 'drums', 'drum', 'toms', 'cymbals', 'perc', 'clap')
SONG = ('beat', 'beat_pulse', 'bar_pulse', 'bar', 'section', 'drop', 'build', 'energy')


def guess_meta(name, lanes):
    """kind / source of a StemSync channel Mixxer didn't measure itself (by its name, StemSync's own naming)."""
    n = name.lower()
    base = n[:-4] if n.endswith('_hit') else n[:-5] if n.endswith('_gate') else n[:-4] if n.endswith('_acc') else n
    if n.endswith('_acc') or n == 'beat':
        kind = 'ACC'
    elif n.endswith('_hit') or n in ('kick', 'snare', 'hats', 'hat', 'clap', 'toms', 'cymbals'):
        kind = 'HITS'
    elif n.endswith('_gate'):
        kind = 'GATE'
    elif n in SONG:
        kind = 'SONG'
    else:
        kind = 'LEVEL'
    if base in DRUMS or any(base.startswith(d) for d in ('kick', 'snare', 'hat')):
        src = 'drums'
    elif base.startswith('bass') or base == 'sub':
        src = 'bass'
    elif base.startswith(('vocal', 'vox')):
        src = 'vocals'
    elif base in lanes:
        src = base
    elif base in ('mix', 'level', 'mids', 'highs', 'lows', 'bright', 'width'):
        src = 'mix'
    else:
        src = 'other' if 'other' in lanes else 'mix'
    return {'kind': kind, 'source': src.title() if src != 'mix' else 'Mix', 'ss': True}


def hits_of(v):
    v = np.asarray(v, np.float32)
    if not len(v):
        return 0
    hi = 0.55 * max(float(v.max()), 1e-6)
    up = (v[1:] > hi) & (v[:-1] <= hi)
    return int(up.sum()) + (1 if v[0] > hi else 0)


# ====================================================================================== connecting
def mute_own_strips(scene, mute=True):
    """While connected, Mixxer's strips play the song: the scene's own sound strips go quiet (and come back)."""
    seq = scene.sequence_editor
    if seq is None:
        return 0
    n = 0
    for s in getattr(seq, 'strips_all', seq.strips):
        if s.type != 'SOUND' or s.get('mixxer') or s.get('mx_track'):
            continue
        if mute:
            if 'mx_ss_was_muted' not in s.keys():
                s['mx_ss_was_muted'] = bool(s.mute)
            s.mute = True
        elif 'mx_ss_was_muted' in s.keys():
            s.mute = bool(s['mx_ss_was_muted'])
            del s['mx_ss_was_muted']
        n += 1
    return n


def start(context, files=None, report=None):
    """Analyse the scene's audio and connect: what 'Connect to the Studio' and a drop on a StemSync scene do."""
    sc = context.scene
    if files is None:
        files, missing = find_audio(sc)
        if not files:
            if report:
                report({'WARNING'}, 'Its audio isn\'t on this Mac (%s): drop the song or its stems here instead' %
                       (', '.join(os.path.basename(m) for m in missing[:3]) or 'no sound in the file'))
            return {'CANCELLED'}
    sc[PENDING] = 1
    from . import ops
    r = ops.start_import(context, files, report=report)
    if 'FINISHED' not in r and PENDING in sc.keys():
        del sc[PENDING]
    return r


def ensure_compositor(scene):
    """A pass-through compositor (render -> output) for Visual FX in a scene that has none."""
    nt = getattr(scene, 'compositing_node_group', None)
    if nt is not None:
        return nt
    nt = bpy.data.node_groups.new('COMP_StemSync', 'CompositorNodeTree')
    nt.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    rl, out = nt.nodes.new('CompositorNodeRLayers'), nt.nodes.new('NodeGroupOutput')
    rl.location, out.location = (0, 0), (600, 0)
    nt.links.new(rl.outputs['Image'], out.inputs[0])
    scene.compositing_node_group = nt
    scene.render.use_compositing = True
    return nt


# ====================================================================================== links (Inspector)
_LINKS = {'t': 0.0, 'v': []}


def _id_collections():
    d = bpy.data
    return (d.objects, d.materials, d.lights, d.worlds, d.cameras, d.meshes, d.curves, d.node_groups, d.scenes,
            d.shape_keys, d.textures, d.particles, d.grease_pencils if hasattr(d, 'grease_pencils') else [])


def _driven_ids():
    """(data-block, the name to show): an embedded node tree shows as its material's / light's / world's."""
    for coll in _id_collections():
        for idb in coll:
            yield idb, idb.name
            nt = getattr(idb, 'node_tree', None)          # materials', lights' and worlds' embedded node trees
            if nt is not None:
                yield nt, idb.name


def links(max_age=3.0):
    """Every driver that reads an AUDIO_CTRL channel: [{id, path, index, channel, base, amount}], base / amount
    = (data-block, property) of StemSync's ss_..._b / ss_..._a when the link has them. Cached for a few seconds."""
    if time.time() - _LINKS['t'] < max_age:
        return _LINKS['v']
    c = ctrl()
    out = []
    if c is not None:
        for idb, label in _driven_ids():
            ad = getattr(idb, 'animation_data', None)
            if ad is None:
                continue
            try:
                drivers = list(ad.drivers)
            except Exception:
                continue
            for fc in drivers:
                ch = base = amount = None
                for v in fc.driver.variables:
                    for t in v.targets:
                        if t.id is None:
                            continue
                        dp = t.data_path or ''
                        if t.id == c and dp.startswith('["') and dp.endswith('"]'):
                            nm = dp[2:-2]
                            if not nm.endswith('_gain'):
                                ch = nm
                        elif dp.startswith('["ss_') and dp.endswith('_b"]'):
                            base = (t.id, dp[2:-2])
                        elif dp.startswith('["ss_') and dp.endswith('_a"]'):
                            amount = (t.id, dp[2:-2])
                if ch:
                    out.append({'id': idb, 'label': label, 'path': fc.data_path, 'index': fc.array_index,
                                'channel': ch, 'base': base, 'amount': amount, 'expr': fc.driver.expression})
    _LINKS.update(t=time.time(), v=out)
    return out


def _short(path):
    p = path.replace('properties.inputs.', '').replace('.default_value', '').replace('nodes["', '').replace(
        '"].inputs[', ' · ').replace('"]', '').replace('["', '').replace(']', '')
    return p if len(p) < 34 else '…' + p[-33:]


def draw_links(layout, channels):
    """The Inspector's 'Links' for a track: what its channels drive, with Base / Amount where StemSync stored them."""
    ls = [lk for lk in links() if lk['channel'] in channels]
    if not ls:
        return
    box = layout.box()
    box.label(text='Links: what these channels drive (%d)' % len(ls), icon='LINKED')
    col = box.column(align=True)
    for lk in ls[:24]:
        idb = lk['id']
        try:
            idb.name
        except ReferenceError:
            continue
        name = lk.get('label') or idb.name
        r = col.row(align=True)
        idx = '[%d]' % lk['index'] if lk['index'] else ''
        r.label(text='%s › %s%s  ←  %s' % (name, _short(lk['path']), idx, lk['channel']))
        if lk['base'] or lk['amount']:
            r = col.row(align=True)
            for key, lab in (('base', 'Base'), ('amount', 'Amount')):
                ref = lk[key]
                if ref is not None:
                    try:
                        r.prop(ref[0], '["%s"]' % ref[1], text=lab)
                    except Exception:
                        pass
    if len(ls) > 24:
        col.label(text='… and %d more' % (len(ls) - 24), icon='BLANK1')


# ====================================================================================== the Mixxer panel
def draw_box(layout, context):
    sc = context.scene
    box = layout.box()
    box.label(text='StemSync scene: %d channels on AUDIO_CTRL' % len(channel_curves()), icon='DRIVER')
    files, missing = find_audio(sc)
    col = box.column(align=True)
    if files:
        for p in files[:6]:
            col.label(text=os.path.basename(p), icon='FILE_SOUND')
        if len(files) > 6:
            col.label(text='… and %d more' % (len(files) - 6), icon='BLANK1')
        row = box.row(align=True)
        row.scale_y = 1.4
        row.operator('mixxer.ss_connect', text='Open in the Studio', icon='NLA')
        col = box.column(align=True)
        col.label(text='Its channels stay as they are: the Mixer adjusts', icon='INFO')
        col.label(text='their gains, mute / solo and FX act on them.', icon='BLANK1')
    else:
        for p in missing[:4]:
            col.label(text=os.path.basename(p) + ' (not on this Mac)', icon='ERROR')
        col.label(text='Drop the song or its stems on the viewport', icon='IMPORT')
        col.label(text='to open this scene in the Studio.', icon='BLANK1')


class MIXXER_OT_ss_connect(bpy.types.Operator):
    """Open this StemSync scene in the Studio: Mixxer analyses its audio and its AUDIO_CTRL channels become the
    Mixer's sends (gains), with mute / solo, Audio FX and Visual FX acting on them. Its channels, objects, camera,
    frame range and render settings stay as they are"""
    bl_idname = 'mixxer.ss_connect'
    bl_label = 'Open StemSync Scene in the Studio'

    def execute(self, context):
        return start(context, report=self.report)


CLASSES = [MIXXER_OT_ss_connect]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
