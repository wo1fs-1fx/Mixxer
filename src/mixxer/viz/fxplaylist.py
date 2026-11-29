"""FX Playlist (v39): the 85 audio-reactive presets of FX Playlist Presets 1.15, played by Mixxer; v41: and the 30
Fusions (FX Playlist Presets, the Fusions 1.21: a first-list preset's motion in a new look each, wired the same way, in
an all-in-one file and index of their own - PACKAGES; group FX Playlist Fusions).

Another Claude rebuilt 148 YouTube VFX tutorials as Blender 5.2 presets (assets/fxp/: the all-in-one file and its
index). 85 of them are audio-reactive: everything in them moves by the fifteen values of their FX Drive empty (level,
bass, mid, high, beat, phase, count, s1..s8), which Mixxer makes from the song (engine/fxdrive.py). Each one is a
Mixxer preset (group "FX Playlist"): the Void set, no Look, and the 'FXP' rig, which brings the preset in whole:

  build(R, key)  (rigs.apply runs it, the house stage off)
    - its scene is appended from the all-in-one file and taken apart: the preset's collection and its FX Drive go into
      MX_FXP in Mixxer's scene; the appended scene, its demo beat and the demo's sound go
    - the FX Drive is keyed with the song's values, one key a frame (count steps); a new song keys it again (rekey,
      from bake.bake)
    - its camera becomes the scene's camera, its world the scene's world, its EEVEE settings the scene's, and its four
      colours (fxp_base, fxp_main, fxp_hot, fxp_accent) go on Mixxer's scene, where its materials read them
    - its grade (AgX Punchy, exposure 0) goes on through the rig grade, and its glow (the Glare nodes of its
      compositor) is spliced into Mixxer's compositor as a rig step, the house bloom, dispersion, vignette and grain
      at nothing; Visual FX still go on after it
  remove()  (rigs.restore: before every set, and House Stage Back): everything it brought goes (by the mx_fxp tag on
    every datablock it added) and what it changed comes back (camera, world, EEVEE and render settings, colours)

Nothing runs at render time: the FX Drive's keys and the presets' own drivers (plain expressions) are all there is.
"""
import json
import os

import bpy

from . import rigs

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(PKG, 'assets', 'fxp')
LIB = os.path.join(DIR, 'FX Playlist Presets - All.blend')
INDEX = os.path.join(DIR, 'fxp_presets.json')
# v41: the Fusions (FX Playlist Presets, the Fusions 1.21): 30 more, wired exactly as the first list's reactive ones,
# in an all-in-one file of their own; keys fu_*, presets FXP_FU_*, a group of their own after FX Playlist
LIB_FUSIONS = os.path.join(DIR, 'FX Playlist Presets - Fusions.blend')
INDEX_FUSIONS = os.path.join(DIR, 'fxp_fusions.json')
PACKAGES = ((INDEX, LIB), (INDEX_FUSIONS, LIB_FUSIONS))
TAG = 'mx_fxp'
COLL = 'MX_FXP'
DRIVE_TAG = 'fxp_drive'
PALETTE = ('fxp_base', 'fxp_main', 'fxp_hot', 'fxp_accent', 'fxp_palette')
ARTIST = 'FX Playlist'
ARTIST_FUSIONS = 'FX Playlist Fusions'
# v40: the four the user dropped on the review page (round 13)
DROPPED = ('rx_core', 'rx_shoal', 'rx_tape', 'rx_title')
# (every kind of datablock an appended scene can bring; the ones this Blender has)
ID_COLLS = ('actions', 'armatures', 'brushes', 'cache_files', 'cameras', 'collections', 'curves', 'fonts',
            'grease_pencils', 'grease_pencils_v3', 'hair_curves', 'images', 'lattices', 'lightprobes', 'lights',
            'linestyles', 'masks', 'materials', 'meshes', 'metaballs', 'movieclips', 'node_groups', 'objects',
            'paint_curves', 'palettes', 'particles', 'pointclouds', 'scenes', 'shape_keys', 'sounds', 'speakers',
            'texts', 'textures', 'volumes', 'worlds', 'annotations')
# render settings a preset brings besides its EEVEE ones (given back by remove)
RENDER_KEYS = ('use_motion_blur', 'motion_blur_shutter', 'filter_size', 'use_high_quality_normals', 'hair_type',
               'hair_subdiv')
_IDX = {}
_VALS = {}


# ------------------------------------------------------------------------------------ the index
def entries():
    """The reactive presets, in the order the packages list them: [{key, name, scene, collection, desc, ...,
    lib: the all-in-one file it is in}] (v41: the first list's, then the Fusions)."""
    if 'list' not in _IDX:
        out = []
        for idx, lib in PACKAGES:
            if not os.path.exists(idx):
                continue
            try:
                with open(idx) as f:
                    for e in json.load(f)['presets']:
                        e['lib'] = lib
                        out.append(e)
            except Exception as e:
                print('Mixxer FX Playlist index %s: %s' % (os.path.basename(idx), e))
        _IDX['list'] = out
    return _IDX['list']


def lib_of(e):
    """The all-in-one file a preset is in (the first package's for the simulations and anything not told)."""
    return (e or {}).get('lib') or LIB


def entry(key):
    e = next((e for e in entries() if e['key'] == key), None)
    if e is None and key.startswith('sim_'):        # (v40: the six simulations, fxp_sims)
        from . import fxp_sims
        sp = fxp_sims.SIMS.get(key)
        if sp is not None:
            e = {'key': key, 'name': sp['name'], 'scene': sp['scene'], 'desc': sp['desc'], 'palette': ''}
    return e


def preset_key(key):
    """The Mixxer preset key of an FX Playlist preset ('rx_plexus' -> 'FXP_PLEXUS')."""
    k = key[3:] if key.startswith('rx_') else key
    return 'FXP_' + k.upper()


def available(key=None):
    """The package file here (`key`: the one that preset is in)."""
    return os.path.exists(lib_of(entry(key)) if key else LIB)


def current(scene=None):
    sc = scene or bpy.context.scene
    return sc.get(TAG, '')


# ------------------------------------------------------------------------------------ the song's values
def song_values(scene=None):
    """The fifteen values for the song baked into the scene ({name: float32[n]}), made once a song."""
    sc = scene or bpy.context.scene
    ad = sc.get('mixxer_dir', '')
    if not ad or not os.path.exists(os.path.join(ad, 'arrays.npz')):
        return None
    try:
        stamp = os.path.getmtime(os.path.join(ad, 'arrays.npz'))
    except OSError:
        stamp = 0.0
    hit = _VALS.get(ad)
    if hit is not None and hit[0] == stamp:
        return hit[1]
    from ..engine import fxdrive
    vals = fxdrive.for_cache(ad)
    if vals is not None:
        try:
            stamp = os.path.getmtime(os.path.join(ad, 'arrays.npz'))
        except OSError:
            pass
        _VALS.clear()
        _VALS[ad] = (stamp, vals)
    return vals


def _start(sc):
    ctrl = bpy.data.objects.get('AUDIO_CTRL')
    if ctrl is not None and ctrl.get('mx_start') is not None:
        return int(ctrl['mx_start'])
    return int(sc.frame_start)


def key_drive(drive, scene=None, vals=None):
    """The FX Drive keyed with the song: one key a frame on each of the fifteen values (count steps, the rest are
    linear). -> the number of frames keyed (0: no song yet - it holds still on the values it has)."""
    import numpy as np
    from .. import bake
    sc = scene or bpy.context.scene
    vals = vals if vals is not None else song_values(sc)
    ad = drive.animation_data
    if ad is not None and ad.action is not None:
        old = ad.action
        drive.animation_data_clear()
        if old.users == 0:
            bpy.data.actions.remove(old)
    if not vals:
        for k in ('level', 'bass', 'mid', 'high', 's1', 's2', 's3', 's4', 's5', 's6', 's7', 's8'):
            if k in drive.keys():
                drive[k] = 0.25
        drive.update_tag()
        return 0
    n = min(len(v) for v in vals.values())
    try:                                        # (never past the song baked into the scene)
        n = min(n, int(json.loads(sc.get('mixxer_song', '{}')).get('n_frames') or n))
    except Exception:
        pass
    frames = np.arange(n, dtype=np.float32) + _start(sc)
    _extra_props(drive)
    fcs = bake._fcurves(drive)
    act = drive.animation_data.action
    if drive.get('mx_fuse'):                    # (v42: a Fusion Mix's drive: its keys go with the mix, not with a set's
        act['mx_fuse'] = drive['mx_fuse']       # House Stage Back - viz/fxp_fuse.py)
    else:
        act[TAG] = sc.get(TAG, '') or 'drive'
    for k, v in vals.items():
        if k not in drive.keys():
            continue
        drive[k] = float(v[0])
        fc = bake._key_channel(fcs, '["%s"]' % k, frames, np.asarray(v[:n], np.float32))
        if k == 'count':
            fc.keyframe_points.foreach_set('interpolation', np.zeros(n, dtype=np.int32))    # CONSTANT
            fc.update()
    drive.update_tag()
    return n


def _extra_props(drive):
    """v40: the four values the package's drive has not got (kick, kcount, kago, snap: engine/fxdrive.py)."""
    from ..engine import fxdrive
    for k in fxdrive.EXTRA:
        if k not in drive.keys():
            drive[k] = fxdrive.KAGO_MAX if k == 'kago' else 0.0


def drive_object(scene=None):
    """The FX Drive of the preset that is on: an FX Playlist preset's, or (v42) a Fusion Mix's (viz/fxp_fuse.py)."""
    sc = scene or bpy.context.scene
    return next((o for o in sc.objects if DRIVE_TAG in o.keys() and (o.get(TAG) or o.get('mx_fuse'))), None)


def rekey(scene=None):
    """After a song is baked: the FX Drive of the preset that is on follows the new song."""
    sc = scene or bpy.context.scene
    if not sc.get(TAG) and not sc.get('mx_fuse'):     # (v42: a Fusion Mix's drive too)
        return 0
    d = drive_object(sc)
    n = key_drive(d, sc) if d is not None else 0
    try:
        from . import fxp_edits
        fxp_edits.rekey(sc)
        from . import fxp_sims
        fxp_sims.rekey(sc)
    except Exception as e:
        print('Mixxer FX Playlist rekey:', e)
    return n


# ------------------------------------------------------------------------------------ settings, remembered
def _plain(v):
    if isinstance(v, (bool, int, float, str)) or v is None:
        return v
    if isinstance(v, set):
        return sorted(v)
    try:
        return [_plain(x) for x in v]
    except TypeError:
        return None


def _struct_items(st, prefix=''):
    """(path, value) of a settings struct's plain writable values, its nested non-ID structs included."""
    for p in st.bl_rna.properties:
        ident = p.identifier
        if ident == 'rna_type':
            continue
        if p.type == 'POINTER':
            v = getattr(st, ident, None)
            if v is not None and not isinstance(v, bpy.types.ID) and p.is_readonly:
                yield from _struct_items(v, prefix + ident + '.')
            continue
        if p.type == 'COLLECTION' or p.is_readonly:
            continue
        yield prefix + ident, getattr(st, ident)


def _set_path(st, path, v):
    *head, last = path.split('.')
    for h in head:
        st = getattr(st, h)
    cur = getattr(st, last)
    if isinstance(cur, set):
        v = set(v)
    setattr(st, last, v)


def _copy_struct(src, dst):
    """dst takes src's values where they differ -> {path: dst's value before}."""
    before = {}
    want = dict(_struct_items(src))
    for path, cur in list(_struct_items(dst)):
        if path not in want:
            continue
        v = want[path]
        if _plain(v) == _plain(cur):
            continue
        try:
            _set_path(dst, path, v)
            before[path] = _plain(cur)
        except Exception:
            pass
    return before


def _give_back(dst, before):
    for path, v in before.items():
        try:
            _set_path(dst, path, v)
        except Exception as e:
            print('Mixxer FX Playlist: %s back: %s' % (path, e))


# ------------------------------------------------------------------------------------ its compositor look
_NODE_SKIP = {'name', 'label', 'location', 'location_absolute', 'width', 'height', 'parent', 'select', 'hide', 'mute',
              'show_options', 'show_preview', 'show_texture', 'color', 'use_custom_color', 'bl_idname', 'bl_label',
              'bl_description', 'bl_icon', 'bl_static_type', 'bl_width_default', 'bl_width_min', 'bl_width_max',
              'bl_height_default', 'bl_height_min', 'bl_height_max', 'warning_propagation', 'color_tag'}


def _copy_node(n, m):
    for p in n.bl_rna.properties:
        if p.identifier in _NODE_SKIP or p.is_readonly or p.type in ('POINTER', 'COLLECTION'):
            continue
        try:
            setattr(m, p.identifier, getattr(n, p.identifier))
        except Exception:
            pass
    for s in n.inputs:
        t = next((x for x in m.inputs if x.identifier == s.identifier), None)
        if t is not None and hasattr(s, 'default_value') and hasattr(t, 'default_value'):
            try:
                t.default_value = s.default_value
            except Exception:
                pass


def _comp_look(src, key):
    """The preset's compositor (Render Layers' image -> its nodes -> the output) spliced into Mixxer's as a rig
    step -> the number of nodes it took (0: none, or a compositor this cannot follow)."""
    nt = rigs._comp_tree()
    if src is None or nt is None or nt.nodes.get('MX Vignette') is None:
        return 0
    rl = [n for n in src.nodes if n.bl_idname == 'CompositorNodeRLayers']
    outs = [n for n in src.nodes if n.bl_idname in ('NodeGroupOutput', 'CompositorNodeComposite')]
    feed = next((lk for lk in src.links if lk.to_node in outs and lk.to_socket.type == 'RGBA'), None)
    if feed is None or feed.from_node in rl:
        return 0
    if any(lk.from_node in rl and lk.from_socket.name != 'Image' for lk in src.links):
        print('Mixxer FX Playlist %s: its compositor reads a render pass Mixxer does not give it' % key)
    vig = nt.nodes['MX Vignette']
    x0, y0 = vig.location.x - 260.0, vig.location.y - 420.0
    entry_ = nt.nodes.new('NodeReroute')
    entry_.name = 'MX FXP In'
    entry_['mx_rig'] = 'in'
    entry_[TAG] = key
    entry_.location = (x0 - 600.0, y0)
    mp = {}
    skip = {'CompositorNodeRLayers', 'NodeGroupOutput', 'CompositorNodeComposite', 'CompositorNodeViewer',
            'NodeFrame', 'NodeGroupInput'}
    for n in src.nodes:
        if n.bl_idname in skip:
            continue
        m = nt.nodes.new(n.bl_idname)
        _copy_node(n, m)
        m.name = 'MX FXP ' + n.name
        m.label = 'FXP ' + (n.label or n.name)
        m['mx_rig'] = 'step'
        m[TAG] = key
        m.location = (x0 + (n.location.x - src.nodes[0].location.x) * 0.5, y0 + (n.location.y) * 0.5)
        mp[n.name] = m

    def sock(node, s, out):
        if node in rl:
            return entry_.outputs[0] if (out and s.name == 'Image') else None
        m = mp.get(node.name)
        if m is None:
            return None
        return next((x for x in (m.outputs if out else m.inputs) if x.identifier == s.identifier), None)
    for lk in src.links:
        if lk.to_node in outs:
            continue
        a, b = sock(lk.from_node, lk.from_socket, True), sock(lk.to_node, lk.to_socket, False)
        if a is not None and b is not None:
            nt.links.new(a, b)
    last = sock(feed.from_node, feed.from_socket, True)
    if last is None or not rigs._comp_insert((entry_.inputs[0], last)):
        for m in list(mp.values()) + [entry_]:
            nt.nodes.remove(m)
        return 0
    return len(mp)


# ------------------------------------------------------------------------------------ in and out
def _snapshot():
    out = {}
    for nm in ID_COLLS:
        c = getattr(bpy.data, nm, None)
        if c is not None:
            out[nm] = {i.as_pointer() for i in c}
    return out


def _new_ids(before):
    new = []
    for nm, ptrs in before.items():
        c = getattr(bpy.data, nm, None)
        if c is None:
            continue
        new.extend(i for i in c if i.as_pointer() not in ptrs)
    return new


def _drop_library():
    """The all-in-one file's Library entry, once nothing is linked from it (an append makes everything local)."""
    want = {os.path.realpath(f) for _i, f in PACKAGES}
    for lib in list(bpy.data.libraries):
        try:
            same = os.path.realpath(bpy.path.abspath(lib.filepath)) in want
        except Exception:
            same = False
        if not same:
            continue
        if any(getattr(i, 'library', None) == lib for nm in ID_COLLS if nm != 'scenes'
               for i in (getattr(bpy.data, nm, None) or [])):
            continue
        try:
            bpy.data.libraries.remove(lib)
        except Exception as e:
            print('Mixxer FX Playlist: library entry:', e)


def _tagged():
    """Every datablock a preset brought (the scenes aside: the one it came in is gone, and Mixxer's own scene carries
    the tag as the key of the preset that is on)."""
    return [i for nm in ID_COLLS if nm != 'scenes' for i in (getattr(bpy.data, nm, None) or []) if i.get(TAG)]


def hide_unrendered(objs):
    """v56: what the package keeps out of a render is out of the views too - a simulation's source and collider
    meshes (hide_render in the package's file, whose maker looked at them in Solid view; Mixxer's view is Rendered,
    and Blender 5.2 draws even the one shown as Wire: the Cryo Tube's collider and source, the head the Melt starts
    from, the Smoke's source stood in the picture white and still). The simulation does not need them here: its
    shot is baked from the package's own file (engine/simbake.py) and read from the cache, as a render reads it
    with them off. Not an object whose showing is keyed or driven (a combo's cuts). -> how many it switched off."""
    from .. import bake
    n = 0
    for o in objs:
        if o is None or not o.hide_render or o.hide_viewport or o.type in ('EMPTY', 'CAMERA', 'ARMATURE', 'SPEAKER'):
            continue
        ad = o.animation_data
        paths = [fc.data_path for fc in bake._fcurves(o)] if ad is not None and ad.action is not None else []
        paths += [d.data_path for d in ad.drivers] if ad is not None else []
        if any(p in ('hide_render', 'hide_viewport') for p in paths):
            continue
        o.hide_viewport = True
        n += 1
    return n


def tidy(scene=None):
    """v56: hide_unrendered for the preset that is on (a file saved before v56)."""
    sc = scene or bpy.context.scene
    if not sc.get(TAG):
        return 0
    return hide_unrendered([o for o in sc.objects if o.get(TAG)])


def build(R, key, combo=''):
    """The preset `key` (an FX Playlist key, 'rx_plexus') into the scene: see the module's note; with `combo` (v40,
    fxp_edits.COMBOS) the others of that combo come in beside it. -> True if it came in."""
    sc = bpy.context.scene
    e = entry(key)
    lib = lib_of(e)
    if e is None or not os.path.exists(lib):
        print('Mixxer FX Playlist: %s is not in the package here (%s)' % (key, lib))
        return False
    remove()
    before = _snapshot()
    with bpy.data.libraries.load(lib, link=False) as (src, dst):
        if e['scene'] not in src.scenes:
            print('Mixxer FX Playlist: no scene %r in %s' % (e['scene'], lib))
            return False
        dst.scenes = [e['scene']]
    fs = dst.scenes[0]
    _drop_library()
    new = _new_ids(before)
    for idb in new:
        try:
            idb[TAG] = key
        except Exception:
            pass
    st = {'key': key}
    host = bpy.data.collections.new(COLL)
    host[TAG] = key
    sc.collection.children.link(host)
    for c in list(fs.collection.children):
        host.children.link(c)
    for o in list(fs.collection.objects):
        host.objects.link(o)
    hide_unrendered(list(host.all_objects))     # (v56: its sources and colliders are not part of the picture)
    drive = next((o for o in fs.objects if DRIVE_TAG in o.keys()), None)
    if drive is not None:
        _extra_props(drive)
    # its camera, world, EEVEE and render settings, colours (what they replace is given back by remove)
    st['camera'] = sc.camera.name if sc.camera is not None else None
    if fs.camera is not None:
        sc.camera = fs.camera
    st['world'] = sc.world.name if sc.world is not None else None
    if fs.world is not None:
        sc.world = fs.world
    st['eevee'] = _copy_struct(fs.eevee, sc.eevee)
    st['render'] = {}
    for k in RENDER_KEYS:
        if hasattr(fs.render, k) and getattr(fs.render, k) != getattr(sc.render, k):
            st['render'][k] = _plain(getattr(sc.render, k))
            try:
                setattr(sc.render, k, getattr(fs.render, k))
            except Exception:
                del st['render'][k]
    if key.startswith('sim_'):              # (v40: the simulations render with their own engine - Cycles mostly)
        if fs.render.engine != sc.render.engine:
            st['render']['engine'] = sc.render.engine
            sc.render.engine = fs.render.engine
        if fs.render.engine == 'CYCLES':
            st['cycles'] = _copy_struct(fs.cycles, sc.cycles)
    st['palette'] = {k: (_plain(sc[k]) if k in sc.keys() else None) for k in PALETTE}
    for k in PALETTE:
        if k in fs.keys():
            sc[k] = fs[k]
    if has_palette(fs):
        own = {r: [float(x) for x in fs['fxp_' + r]][:3] for r, _l in ROLES}
        own['name'] = str(fs.get('fxp_palette', ''))
        sc['mx_fxp_own'] = json.dumps(own)
        _colour_props(sc)
    # its grade through the rig grade (the house glow, lens, vignette and grain at nothing) and its glow
    vs = fs.view_settings
    R.grade(view=vs.view_transform, look=vs.look, exposure=float(vs.exposure), gamma=float(vs.gamma), curve=None,
            flash=0.0, exp_drop=0.0, exp_build=0.0, bloom=0.0, saturation=1.0, vignette=0.0, grain=0.0,
            dispersion=0.0, distortion=0.0)
    st['comp_nodes'] = _comp_look(getattr(fs, 'compositing_node_group', None), key)
    st['frames'] = [fs.frame_start, fs.frame_end, fs.render.fps]
    # v40: the change the user's notes asked for (fxp_edits), on the copies
    from . import fxp_edits
    st['edit'] = fxp_edits.apply(key, list(host.all_objects), drive)
    # the appended scene goes, with its demo beat and the demo's sound
    if drive is not None:
        drive.animation_data_clear()
    bpy.data.scenes.remove(fs)
    gone = [i for i in _new_ids(before) if isinstance(i, (bpy.types.Sound, bpy.types.Text)) or (
        isinstance(i, (bpy.types.Action, bpy.types.NodeTree)) and i.users == 0)]
    if gone:
        bpy.data.batch_remove(gone)
    sc[TAG] = key
    sc['mx_fxp_before'] = json.dumps(st)
    if combo and fxp_edits.combo_of(combo) and drive is not None:
        sc['mx_fxp_combo_key'] = combo
        try:
            st['combo'] = fxp_edits.combo(combo, sc, R, host, drive, st)
        except Exception as ex:
            import traceback
            traceback.print_exc()
            st['combo'] = ['failed: %r' % ex]
        sc['mx_fxp_before'] = json.dumps(st)
    st['keyed'] = key_drive(drive, sc) if drive is not None else 0
    sc['mx_fxp_before'] = json.dumps(st)
    sc.update_tag()
    return True


def remove():
    """Everything the preset brought goes, and what it changed comes back."""
    sc = bpy.context.scene
    raw = sc.get('mx_fxp_before')
    tagged = _tagged()
    if not raw and not tagged:
        return False
    st = json.loads(raw) if raw else {}
    cam = bpy.data.objects.get(st.get('camera') or '') or bpy.data.objects.get('CAM_Mixxer')
    if cam is not None and (sc.camera is None or sc.camera.get(TAG)):
        sc.camera = cam
    w = bpy.data.worlds.get(st.get('world') or '')
    if sc.world is None or sc.world.get(TAG):
        if w is not None and not w.get(TAG):
            sc.world = w
        else:
            from . import scene as stage
            stage.world(0.25)
    _give_back(sc.eevee, st.get('eevee') or {})
    if st.get('cycles'):
        _give_back(sc.cycles, st['cycles'])
    for k, v in (st.get('render') or {}).items():
        try:
            setattr(sc.render, k, v)
        except Exception:
            pass
    for k, v in (st.get('palette') or {}).items():
        if v is None:
            if k in sc.keys():
                del sc[k]
        else:
            sc[k] = v
    nt = rigs._comp_tree()
    if nt is not None and any(n.get(TAG) for n in nt.nodes):
        rigs._comp_remove()
    tagged = _tagged()
    if sc.world is not None and sc.world in tagged:     # (never the world the scene is showing)
        tagged.remove(sc.world)
    if tagged:
        bpy.data.batch_remove(tagged)
    for k in (TAG, 'mx_fxp_before', 'mx_fxp_own', 'mx_fxp_combo', 'mx_fxp_combo_key', 'mx_fxp_sim'):
        if k in sc.keys():
            del sc[k]
    sc.update_tag()
    return True


@rigs.rig('FXP', 'FX Playlist', ARTIST, 'An FX Playlist preset whole, as it was made: its own camera, world, light, '
          'grade and glow, its FX Drive played by the song')
def _fxp(R):
    key = R.opt('fxp', '')
    if not key and entries():                   # (the rig on its own: the package's first preset)
        key = entries()[0]['key']
    if key.startswith('sim_'):
        from . import fxp_sims
        fxp_sims.build(R, key)
        return
    build(R, key, R.opt('combo', ''))


# ------------------------------------------------------------------------------------ Preset Settings
ROLES = (('base', 'Base'), ('main', 'Main'), ('hot', 'Hot'), ('accent', 'Accent'))
# the package's eleven ready-made sets (its handoff, "Colours"): base, main, hot, accent, scene-linear
PALETTES = {
    'Neon': ((0.3, 0.05, 1.0), (0.0, 0.75, 1.0), (0.85, 0.97, 1.0), (1.0, 0.1, 0.55)),
    'Solar': ((0.45, 0.0, 0.04), (1.0, 0.28, 0.02), (1.0, 0.88, 0.55), (1.0, 0.04, 0.22)),
    'Sunset': ((0.22, 0.0, 0.55), (1.0, 0.08, 0.42), (1.0, 0.82, 0.45), (1.0, 0.42, 0.0)),
    'Acid': ((0.0, 0.22, 0.2), (0.42, 1.0, 0.0), (0.95, 1.0, 0.7), (1.0, 0.85, 0.0)),
    'Ice': ((0.02, 0.07, 0.45), (0.22, 0.55, 1.0), (1.0, 1.0, 1.0), (0.55, 1.0, 0.92)),
    'Gold': ((0.2, 0.07, 0.0), (1.0, 0.58, 0.1), (1.0, 0.95, 0.8), (0.0, 0.78, 0.9)),
    'Signal': ((0.02, 0.2, 0.3), (0.2, 0.8, 1.0), (0.85, 0.97, 1.0), (1.0, 0.5, 0.1)),
    'Toxic': ((0.0, 0.14, 0.03), (0.0, 1.0, 0.3), (0.8, 1.0, 0.85), (0.9, 1.0, 0.15)),
    'Ocean': ((0.0, 0.06, 0.3), (0.0, 0.6, 0.75), (0.8, 1.0, 0.95), (1.0, 0.35, 0.25)),
    'Violet': ((0.12, 0.0, 0.35), (0.55, 0.15, 1.0), (0.95, 0.85, 1.0), (1.0, 0.7, 0.15)),
    'Mono': ((0.1, 0.1, 0.11), (0.75, 0.75, 0.78), (1.0, 1.0, 1.0), (1.0, 0.12, 0.08)),
}


def has_palette(scene=None):
    sc = scene or bpy.context.scene
    return all(('fxp_' + r) in sc.keys() for r, _l in ROLES)


def set_palette(scene, name):
    """Paint the preset that is on with one of the eleven sets, or back with its own colours (name '')."""
    sc = scene or bpy.context.scene
    if not has_palette(sc):
        return False
    if name:
        cols = PALETTES.get(name)
    else:
        try:
            own = json.loads(sc.get('mx_fxp_own', '{}'))
        except Exception:
            own = {}
        cols = tuple(own.get(r) for r, _l in ROLES) if own else None
        name = own.get('name', '')
    if not cols or any(c is None for c in cols):
        return False
    for (r, _l), c in zip(ROLES, cols):
        sc['fxp_' + r] = tuple(float(x) for x in c)[:3]
    sc['fxp_palette'] = name.upper()           # (the package's own spelling: 'GOLD')
    sc.update_tag()
    return True


def _colour_props(sc):
    """The four colours as colour fields (the preset's materials read them with Attribute nodes)."""
    for r, _l in ROLES:
        k = 'fxp_' + r
        if k in sc.keys():
            try:
                sc.id_properties_ui(k).update(subtype='COLOR', min=0.0, max=1.0, soft_min=0.0, soft_max=1.0)
            except Exception:
                pass


def controls(scene=None):
    """The preset's own settings: [(object, modifier, input identifier, name)] of its Geometry Nodes inputs that no
    driver sets (the driven ones are its ears, the FX Drive's)."""
    sc = scene or bpy.context.scene
    coll = bpy.data.collections.get(COLL)
    out = []
    if coll is None:
        return out
    for o in coll.all_objects:
        driven = {fc.data_path for fc in o.animation_data.drivers} if o.animation_data else set()
        for md in o.modifiers:
            if md.type != 'NODES' or md.node_group is None or not hasattr(md, 'properties'):
                continue
            for it in md.node_group.interface.items_tree:
                if it.item_type != 'SOCKET' or it.in_out != 'INPUT' or it.socket_type in (
                        'NodeSocketGeometry', 'NodeSocketObject', 'NodeSocketCollection', 'NodeSocketMaterial',
                        'NodeSocketImage', 'NodeSocketTexture', 'NodeSocketBundle', 'NodeSocketClosure'):
                    continue
                if 'modifiers["%s"].properties.inputs.%s.value' % (md.name, it.identifier) in driven:
                    continue
                if getattr(md.properties.inputs, it.identifier, None) is None:
                    continue
                out.append((o, md, it.identifier, it.name))
    return out


def draw_settings(L, context):
    """Preset Settings for an FX Playlist preset: its four colours and the eleven sets, its own controls."""
    sc = context.scene
    e = entry(sc.get(TAG, ''))
    ck = sc.get('mx_fxp_combo_key', '')
    from . import fxp_edits, fxp_sims
    name = fxp_edits.COMBOS[ck]['name'] if ck in fxp_edits.COMBOS else (e['name'] if e else sc.get(TAG, ''))
    fusion = bool(e) and e['key'].startswith('fu_')
    group = ARTIST_FUSIONS if fusion else ARTIST
    from .. import defaults
    pk = sc.get('mx_preset', '')
    if pk in defaults.PRESETS and defaults.PRESETS[pk][4].get('mix_of'):     # (v42: a Fusion Mix through a Visual FX)
        name, group = defaults.PRESETS[pk][0], defaults.PRESETS[pk][1]
    L.label(text='%s  ·  %s' % (name, group), icon='PRESET')
    if fusion and e.get('based_on'):            # (v41: a Fusion keeps a first-list preset's motion, in a look of its own)
        L.label(text='Moves as %s, in a look of its own' % e['based_on'].get('name', ''), icon='LINKED')
    if fxp_sims.current(sc):
        fxp_sims.draw_settings(L, sc)
    from .. import adjust
    quiet, held = adjust.quiet_ids(sc), []      # (v55: what changed nothing when this preset was tested, folded away)
    adj = getattr(sc, 'mixxer_adj', None)
    pal = has_palette(sc)
    paints = pal and not all('F|pal|%s' % r in quiet for r, _l in ROLES)
    if paints:
        col = L.column(align=True)
        col.label(text='Colours')
        row = col.row(align=True)
        for r, lab in ROLES:
            rid = 'F|pal|%s' % r
            if rid in quiet:                    # (a colour this design does not paint with)
                adjust.emit(None, rid, sc, '["fxp_%s"]' % r, lab, held=held, quiet=quiet)
                continue
            c = row.column(align=True)
            c.label(text=lab)
            if adjust.TRACE is not None:
                adjust.TRACE.append((rid, sc, '["fxp_%s"]' % r, False, False))
            c.prop(sc, '["fxp_%s"]' % r, text='')
        g = L.grid_flow(row_major=True, columns=4, even_columns=True, align=True)
        g.operator('mixxer.fxp_palette', text='Its Own', icon='LOOP_BACK').name = ''
        for nm in PALETTES:
            g.operator('mixxer.fxp_palette', text=nm,
                       depress=(str(sc.get('fxp_palette', '')).lower() == nm.lower())).name = nm
    elif pal:                                   # (it paints with none of the four: they wait in the fold)
        for r, lab in ROLES:
            adjust.emit(None, 'F|pal|%s' % r, sc, '["fxp_%s"]' % r, lab, held=held, quiet=quiet)
    if adj is not None and adj.picture:         # (v55: no palette it paints with - Hue and Saturation turn its
        adjust.draw_masters(L, adj, glow=False)  # whole picture, where it had no colour to change)
    elif not paints:
        L.label(text='Its colours are part of its design', icon='INFO')
    ctl = controls(sc)
    if ctl:
        col = L.column(align=True)
        col.label(text='Its Controls', icon='GEOMETRY_NODES')
        for o, md, ident, name in ctl:
            adjust.emit(col, 'F|in|%s|%s|%s' % (o.name, md.name, ident), getattr(md.properties.inputs, ident), 'value',
                        name, held=held, quiet=quiet)
    adjust.fold(L, 'fxp', held)
    L.label(text='Played by the song: its FX Drive is keyed from it', icon='SOUND')


# ------------------------------------------------------------------------------------ the presets
# (the gallery's kinds - kinds.py - for each, by what it shows; one not named here is a Scene)
KIND = {
    'TUNNELS': ('tunnel', 'room', 'scan', 'highway', 'stair', 'shaft', 'menger', 'pyramid', 'gyroid', 'loom',
                'portal', 'stepwell', 'twist'),
    'HUDS': ('hud', 'globe', 'circuit', 'nixie', 'scope', 'tape', 'speaker', 'neon', 'title', 'flip', 'misprint',
             'burn', 'crush', 'slices'),
    'TERRAIN': ('net', 'field', 'ridges', 'automaton', 'quadtree', 'cymatics', 'volume', 'voxel', 'domino', 'core'),
    'CORES': ('orb', 'blob', 'crystal', 'nebula', 'burst', 'geode', 'glass', 'lattice', 'wrap', 'bloom', 'swarm',
              'hex', 'materials', 'tesseract', 'formation', 'cells', 'seeds', 'shoal'),
    'RINGS': ('ripple', 'sparks', 'spectrum', 'rings', 'horizon', 'kaleido', 'rolls', 'resonance', 'julia',
              'sierpinski', 'gasket', 'hive', 'pentagons', 'hyperbolic', 'whorl', 'newton', 'apollonian',
              'snowflake', 'truchet'),
    'LINES': ('plexus', 'tendrils', 'comets', 'flow', 'silk', 'harmo', 'strings', 'hilbert', 'epicycles', 'hopf',
              'attractor'),
}
KIND_OF = {k: kind for kind, ks in KIND.items() for k in ks}


def register_presets(preset):
    """Every reactive preset of the package as a Mixxer preset (group FX Playlist), with preset() of defaults; v40:
    the four the user dropped left out, the combos of the favourites (fxp_edits.COMBOS) and the six simulations
    (fxp_sims.SIMS) added."""
    for e in entries():
        if e['key'] in DROPPED:
            continue
        fusion = e['key'].startswith('fu_')     # (v41: a group of their own, of the kind of the preset they move as)
        kk = (e.get('based_on') or {}).get('key', '') if fusion else e['key']
        short = kk[3:] if kk.startswith('rx_') else kk
        preset(preset_key(e['key']), e['name'], ARTIST_FUSIONS if fusion else ARTIST, 'SOUND', e.get('desc', ''),
               env='VOID', look=None, rig=('FXP', {'fxp': e['key']}), fxp=e['key'],
               kind=KIND_OF.get(short, 'SCENES'))
    from . import fxp_edits, fxp_sims
    for ck, c in fxp_edits.COMBOS.items():
        if entry(c['main']) is None or any(entry(k) is None for k in c['with']):
            continue
        preset(ck, c['name'], ARTIST, c.get('icon', 'SOUND'), c['desc'], env='VOID', look=None,
               rig=('FXP', {'fxp': c['main'], 'combo': ck}), fxp=c['main'], kind=c.get('gallery', 'SCENES'))
    for sk, sp in (fxp_sims.SIMS.items() if available() else ()):   # (the simulations bake from the package)
        preset(fxp_sims.preset_key(sk), sp['name'], ARTIST, 'MOD_FLUIDSIM', sp['desc'], env='VOID', look=None,
               rig=('FXP', {'fxp': sk}), fxp=sk, kind=sp.get('gallery', 'SCENES'))
