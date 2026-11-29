"""Background test for v41 (the user: "hey could u add all these new presets in;
FX_Playlist_Presets_Fusions_1.21_for_Mixxer.zip"): the 30 FX Playlist Fusions, from their own all-in-one file
(assets/fxp/FX Playlist Presets - Fusions.blend, index fxp_fusions.json), played by Mixxer like the first list's.

  the index and the presets: 384 in all (v42: 397), the 30 in a group of their own (FX Playlist Fusions), each the
    Void set, no Look, the FXP rig, of the gallery kind of the first-list preset it moves as
  on a song, each in turn: the preset whole, its FX Drive keyed from the song on the beat grid, its colours, grade and
    glow, nothing left of the one before; its driven values follow the drive; a frame of each renders (EEVEE)
  their controls in Preset Settings; between the two packages and the combos; House Stage Back; a missing file; saved
    and opened again

Blender -b --factory-startup --python bl_v41.py -- <src> <analysis_dir> <out_dir> [what]
what: all (default) | norender
"""
import json
import os
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
WHAT = argv[3] if len(argv) > 3 else 'all'
sys.path.insert(0, SRC)
os.makedirs(OUT, exist_ok=True)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', '_camstrip', 'stems', 'analyses'))
res = {'errors': [], 'checks': {}, 'timing': {}, 'info': {}}
N_PRESETS = 498                 # (v51: Tile Turn dropped, 8 more Modular patches and 4 remixes; v50: Clockwork and Strandbeest dropped, the 11 Modular presets; v49: five more Song Machines and two beat Harmonographs; v48: Pipe Dream and Speaker Wall dropped, 5 more Song Machines; v47: Chladni Plate, Tesla Coil and Hit Galaxy dropped, 4 more Song Machines and 4 variants; v46: Voice Brush and Step City Corners dropped, 4 more Song Machines and 6 variants; v45: Tempo Orrery dropped, 5 more Song Machines and 4 variants; v44: the 2 Fusion Blends, the 5 Song Machines; v43: 3 Fusion Mixes dropped, the 10 Fusion Blends; v42: the 13 Fusion Mixes; v40's 354 + the 30 Fusions; v52: twelve more; v53: twelve more; v54: twelve more)
N_FU = 30
GROUP = 'FX Playlist Fusions'
GEOMETRY = ('fu_knot', 'fu_rosette', 'fu_cushion', 'fu_marbled', 'fu_azulejo', 'fu_jacquard', 'fu_kolam')


def log(*a):
    print('MXV41', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def save():
    with open(os.path.join(OUT, 'result.json'), 'w') as fh:
        json.dump(res, fh, indent=1, default=str)


class _M:
    """A stand-in layout: what a panel would draw."""
    def __init__(self, out):
        self.out = out

    def label(self, text='', **k):
        self.out.append(('label', text))

    def column(self, **k):
        return self

    def row(self, **k):
        return self

    def box(self, **k):
        return self

    def grid_flow(self, **k):
        return self

    def panel(self, *a, **k):                   # (v55: a colour the design does not paint with waits in a fold)
        return self, self

    def separator(self, **k):
        pass

    def operator(self, idname, text='', **k):
        self.out.append(('op', idname, text))
        return type('Op', (), {})()

    def prop(self, data, path, text='', **k):
        self.out.append(('prop', path, text))

    def __getattr__(self, n):
        return lambda *a, **k: self


def mean_lum(path):
    img = bpy.data.images.load(path, check_existing=False)
    px = np.asarray(img.pixels[:], np.float32).reshape(-1, 4)
    bpy.data.images.remove(img)
    return float((0.2126 * px[:, 0] + 0.7152 * px[:, 1] + 0.0722 * px[:, 2]).mean())


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, defaults, kinds, output
    from mixxer.viz import groups, rigs, scene as stage, fxplaylist as F
    P = defaults.PRESETS
    # ------------------------------------------------------------------------------------ the index, the presets
    fus = [e for e in F.entries() if e['key'].startswith('fu_')]
    idx = json.load(open(F.INDEX_FUSIONS))
    check('the Fusions\' file and index are in Mixxer (%d presets, the file %d bytes as the package says)' % (
        len(fus), os.path.getsize(F.LIB_FUSIONS) if os.path.exists(F.LIB_FUSIONS) else -1),
        len(fus) == N_FU and os.path.exists(F.LIB_FUSIONS) and
        os.path.getsize(F.LIB_FUSIONS) == idx['package']['library_bytes'] and all(
            F.lib_of(e) == F.LIB_FUSIONS for e in fus) and all(e.get('review') == 'passed' for e in fus))
    with bpy.data.libraries.load(F.LIB_FUSIONS, link=False) as (src_, dst_):
        scenes = set(src_.scenes)
    miss = [e['key'] for e in fus if e['scene'] not in scenes]
    check('every Fusion of the index has its scene in the Fusions\' file (%d scenes there)' % len(scenes),
          not miss and len(scenes) == N_FU, miss)
    first = {e['key'] for e in F.entries() if e['key'].startswith('rx_')}
    bases = [(e['key'], (e.get('based_on') or {}).get('key')) for e in fus]
    nob = [b for b in bases if b[1] not in first or b[1] in F.DROPPED or F.preset_key(b[1]) not in P]
    check('each moves as a first-list preset Mixxer has (%d of them)' % len({b for _k, b in bases}), not nob, nob)
    check('%d presets in all (v40\'s 354 and the 30 Fusions)' % len(P), len(P) == N_PRESETS, len(P))
    fk = [k for k in defaults.ORDER if k.startswith('FXP_FU_')]
    grp = dict(defaults.GROUPS).get(GROUP, [])
    bad = [k for k in fk if not (P[k][1] == GROUP and P[k][4].get('env') == 'VOID' and
                                 P[k][4].get('look', 'X') is None and P[k][4].get('rig', [None])[0] == 'FXP' and
                                 P[k][4]['rig'][1].get('fxp') == P[k][4].get('fxp') and F.entry(P[k][4]['fxp']))]
    check('the 30 are presets of their own group, FX Playlist Fusions, after FX Playlist (v42: the Fusion Mixes after '
          'them); each the Void set, no Look and its own rig', len(fk) == N_FU and grp == fk and
          [g for g, _k in defaults.GROUPS][-6:] == ['FX Playlist', GROUP, 'Fusion Mixes', 'Fusion Blends', 'Song Machines', 'Modular'] and not bad, bad[:4])
    pk = {k: kinds.preset_kind(k) for k in fk}
    same = [k for k in fk if pk[k] != kinds.preset_kind(F.preset_key(F.entry(P[k][4]['fxp'])['based_on']['key']))]
    ks = {k for k, _l, _d in kinds.KINDS}
    check('each is of a kind in the gallery, the kind of the preset it moves as (%s)' % ', '.join(
        '%s %d' % (k, list(pk.values()).count(k)) for k in sorted(set(pk.values()))),
        all(v in ks for v in pk.values()) and not same, same[:4])
    save()
    # ------------------------------------------------------------------------------------ on a song
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    fps = int(info['fps'])
    nf = int(info['n_frames'])
    start = F._start(sc)
    vals = F.song_values(sc)
    house0 = {n: not bpy.data.objects[n].hide_render for n in rigs.HOUSE if bpy.data.objects.get(n)}
    cam0, world0 = sc.camera.name, sc.world.name if sc.world else None
    fails, ctl = [], {}
    for e in fus:
        k = F.preset_key(e['key'])
        try:
            t0 = time.time()
            defaults.apply(k, sc)
            dt = time.time() - t0
            res['timing']['preset ' + k] = round(dt, 2)
            d = F.drive_object(sc)
            fcs = d.animation_data.action.layers[0].strips[0].channelbags[0].fcurves if (
                d is not None and d.animation_data and d.animation_data.action) else []
            cnt = next((fc for fc in fcs if fc.data_path == '["count"]'), None)
            nt = sc.compositing_node_group
            vig = nt.nodes['MX Vignette'].inputs['A']
            tags = {i.get(F.TAG) for i in F._tagged()}
            own = json.loads(sc.get('mx_fxp_own', '{}') or '{}')
            ok = (sc.get('mx_fxp') == e['key'] and sc.get('mx_preset') == k and sc.get('mx_rig') == 'FXP' and
                  d is not None and len(fcs) == 20 and len(fcs[0].keyframe_points) == nf and
                  cnt is not None and cnt.keyframe_points[1].interpolation == 'CONSTANT' and
                  sc.camera is not None and sc.camera.get(F.TAG) == e['key'] and
                  sc.world is not None and sc.world.get(F.TAG) == e['key'] and
                  vig.links and vig.links[0].from_node.get(F.TAG) == e['key'] and
                  sc.view_settings.view_transform == 'AgX' and
                  not any(house0.get(n_) and not bpy.data.objects[n_].hide_render for n_ in house0) and
                  tags == {e['key']} and all(r in sc.keys() for r in ('fxp_base', 'fxp_main', 'fxp_hot', 'fxp_accent'))
                  and own.get('name', '').upper() == str(e.get('palette') or '').upper() and
                  not bpy.data.libraries)
            if not ok:
                fails.append((k, dt, sc.get('mx_fxp'), len(fcs), sc.camera.name if sc.camera else None,
                              sorted(str(t) for t in tags)[:3], own.get('name'), len(bpy.data.libraries)))
            # its controls in Preset Settings (the geometry ones: the inputs no driver sets)
            out = []
            F.draw_settings(_M(out), bpy.context)
            ctl[e['key']] = [t for t in out if t[0] == 'prop' and t[1] == 'value']
        except Exception:
            res['errors'].append((k, traceback.format_exc()))
            fails.append((k, traceback.format_exc()[-300:]))
    tt = [v for k_, v in res['timing'].items() if k_.startswith('preset FXP_FU_')]
    check('each of the 30 in turn: the preset whole (its camera, world, grade and glow, its colours, the house stage '
          'off), its FX Drive keyed a frame each from the song (count steps), nothing left of the one before, no '
          'link to the file left (%.2f s each, %.2f at most)' % (float(np.mean(tt)) if tt else 0, max(tt) if tt else 0),
          not fails and len(tt) == N_FU, fails[:3])
    geo = {k: len(v) for k, v in ctl.items() if k in GEOMETRY}
    check('Preset Settings: the seven drawn as geometry show their own controls (%s), the 23 drawn in a material '
          'none' % ', '.join('%s %d' % (k[3:], n) for k, n in sorted(geo.items())),
          len(geo) == 7 and all(n > 0 for n in geo.values()) and
          all(not v for k, v in ctl.items() if k not in GEOMETRY))
    save()
    # the drive is on the song's beat grid, and a Fusion's driven values follow it (Veil's Fall = phase/4 - floor)
    defaults.apply('FXP_FU_VEIL', sc)
    d = F.drive_object(sc)
    mat = bpy.data.materials.get('FX Veil')
    fall = next((n for n in mat.node_tree.nodes if n.label == 'Fall' or n.name == 'Value'), None) if mat else None
    a = json.load(open(os.path.join(AD, 'analysis.json')))
    bt = np.asarray(a['beats']['beat_times'])
    bf = np.floor(bt * fps + 1e-6).astype(int)
    downs = bf[np.asarray(a['beats']['downbeats'], int)] if a['beats'].get('downbeats') else bf[::4]
    rows = []
    for i in (int(downs[3]), int(downs[4]) + 5, nf // 2):
        sc.frame_set(start + i)
        dg = bpy.context.evaluated_depsgraph_get()
        ph = float(d.evaluated_get(dg)['phase'])
        fv = float(mat.evaluated_get(dg).node_tree.nodes[fall.name].outputs[0].default_value) if fall else -1
        rows.append((i, round(ph, 4), round(float(vals['phase'][i]), 4), round(fv, 4),
                     round(ph / 4 - np.floor(ph / 4), 4)))
    i0 = rows[0][0]                         # (the phase at a frame's end: a bar line's frame crosses a whole unit)
    crossed = int(np.floor(vals['phase'][i0] + 1e-6) - np.floor(vals['phase'][i0 - 1] + 1e-6))
    check('a Fusion plays the song on its beat grid: the drive\'s phase is the song\'s, a whole unit crossed on a bar '
          'line\'s frame, and Veil\'s Fall follows it (phase/4 - floor(phase/4))', fall is not None and all(
              abs(r[1] - r[2]) < 1e-3 and abs(r[3] - r[4]) < 1e-3 for r in rows) and crossed == 1, rows, crossed)
    save()
    # a frame of each renders (EEVEE, 20 %, a beat in)
    if WHAT == 'all':
        lum, slow = {}, {}
        f_r = start + int(downs[8]) + 2 if len(downs) > 8 else start + nf // 2
        for e in fus:
            k = F.preset_key(e['key'])
            try:
                defaults.apply(k, sc)
                r = sc.render
                output._set(r.image_settings, 'media_type', 'IMAGE')
                r.image_settings.file_format = 'PNG'
                r.image_settings.color_mode = 'RGB'
                r.resolution_percentage = 20
                sc.eevee.taa_render_samples = 16
                sc.frame_set(f_r)
                p = os.path.join(OUT, 'frame_%s.png' % k)
                r.filepath = p
                t0 = time.time()
                bpy.ops.render.render(write_still=True)
                slow[k] = round(time.time() - t0, 2)
                lum[k] = round(mean_lum(p), 4)
            except Exception:
                res['errors'].append((k, traceback.format_exc()))
                lum[k] = -1.0
        res['info']['render'] = {'lum': lum, 'secs': slow}
        dark = {k: v for k, v in lum.items() if v < 0.015}
        check('a frame of each of the 30 renders, none black (mean %.3f to %.3f; %.1f to %.1f s at 20 %%, the first '
              'with its shaders compiled)' % (min(lum.values()), max(lum.values()), min(slow.values() or [0]),
                                             max(slow.values() or [0])), len(lum) == N_FU and not dark, dark)
        save()
    # between the two packages and the combos: each comes in whole, nothing left of the one before
    seq = ('FXP_PLEXUS', 'FXP_FU_JACQUARD', 'FXP_X_PORTAL', 'FXP_FU_KOLAM', 'FXP_GYROID', 'FXP_FU_HALFTONE')
    got = []
    for k in seq:
        defaults.apply(k, sc)
        tags = {str(i.get(F.TAG)) for i in F._tagged()}
        got.append((k, sc.get('mx_fxp'), sorted(tags), len(bpy.data.libraries)))
    check('from one package to the other and to a combo and back: each whole, nothing left of the one before',
          all(g[1] == P[g[0]][4]['fxp'] and g[2] == [g[1]] and g[3] == 0 for g in got), got)
    # a file that is not there: the preset says so, nothing breaks
    e0 = F.entry('fu_kolam')
    keep = e0['lib']
    e0['lib'] = os.path.join(OUT, 'not here.blend')
    try:
        okb = F.build(rigs, 'fu_kolam')
    except Exception as ex:
        okb = 'raised %r' % ex
    e0['lib'] = keep
    check('a Fusion whose file is not there: not built, no error (%r), the one on stays' % okb,
          okb is False and sc.get('mx_fxp') == 'fu_halftone' and not F.available('fu_nope') is None)
    # House Stage Back: everything a Fusion brought goes, what it changed comes back
    rigs.restore()
    left = F._tagged()
    check('House Stage Back after a Fusion: nothing of it stays (%d tagged), the camera and world back (%s, %s), no '
          'link to its file' % (len(left), sc.camera.name if sc.camera else None, sc.world.name if sc.world else None),
          not left and sc.camera is not None and sc.camera.name == cam0 and
          (sc.world.name if sc.world else None) == world0 and not bpy.data.libraries and not sc.get('mx_fxp'))
    save()
    # saved with a Fusion on and opened again
    defaults.apply('FXP_FU_CUSHION', sc)
    fp = os.path.join(OUT, 'v41_saved.blend')
    bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True)
    cam_name = sc.camera.name
    bpy.ops.wm.open_mainfile(filepath=fp, load_ui=False)
    sc = bpy.context.scene
    d = F.drive_object(sc)
    ok = (sc.get('mx_fxp') == 'fu_cushion' and d is not None and d.animation_data and d.animation_data.action and
          sc.camera is not None and sc.camera.name == cam_name and 'fxp_main' in sc.keys() and
          any(n_.get(F.TAG) for n_ in sc.compositing_node_group.nodes))
    check('saved with a Fusion on and opened again: all of it is there (drive keys, camera, colours, glow)', ok)
    pt = getattr(bpy.types, 'MIXXER_PT_preset_adjust', None)
    check('Preset Settings shows for a Fusion', pt is not None and bool(pt.poll(bpy.context)))
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
save()
n_ok = sum(1 for v in res['checks'].values() if v)
log('DONE %d/%d errors %d' % (n_ok, len(res['checks']), len(res['errors'])))
