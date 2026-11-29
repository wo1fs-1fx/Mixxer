"""Background test for v42 (the user, round 14: "hey these look great- can u make a new batch of presets that mixes
some of the new techniques with our old presets?"; and on the Fusions page: Quasi "can we time the shifts with the
drum", Rhombs "the flythrough looks weird, can we have a smoother transition"): the Fusion Mixes (viz/fxp_fuse.py).

  the batch: 13 presets in a group of their own (Fusion Mixes, last), 397 in all; each the preset it is made from with
    its changes, of that preset's kind; ten with a Fusion's world in them, three Fusions through an old Visual FX
  the views: every Fusion's camera and card (fxp_fusion_views.json); a window's Mapping puts Mixxer's camera where the
    Fusion's stood (the camera's own space turned round: a shader's camera space looks down +Z)
  on Diluted 2, each mix in turn: the old preset as it was, the Fusion's material on its window (sleeve, a visualizer's
    material, a sky round the camera, a disc), its FX Drive keyed from the song (20 values: v42's kstep too), its
    colours and Fusion Light on the scene, nothing of the one before; a frame of each renders lit, and the ten windows
    show (the frame differs from the old preset's)
  the Fusion Light drives the windows; the next set takes everything back (the sleeve, the core's material, the
    colours); House Stage Back keeps the window; a new song keys the mix's drive again; saved and opened again
  kstep (the kicks counted, each step eased) and the two Fusions changed: Quasi's shifts on the kicks, Rhombs' finer
    tiles fading in over half a bar; Preset Settings for a mix

Blender -b --factory-startup --python bl_v42.py -- <src> <analysis_dir> <out_dir> [all|norender]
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
N_PRESETS = 498                 # (v51: Tile Turn dropped, 8 more Modular patches and 4 remixes; v50: Clockwork and Strandbeest dropped, the 11 Modular presets; v49: five more Song Machines and two beat Harmonographs; v48: Pipe Dream and Speaker Wall dropped, 5 more Song Machines; v47: Chladni Plate, Tesla Coil and Hit Galaxy dropped, 4 more Song Machines and 4 variants; v46: Voice Brush and Step City Corners dropped, 4 more Song Machines and 6 variants; v45: Tempo Orrery dropped, 5 more Song Machines and 4 variants; v44: the 2 Fusion Blends, the 5 Song Machines; v43: 3 Fusion Mixes dropped, the 10 Fusion Blends; v41's 384 + the 13 Fusion Mixes; v52: twelve more; v53: twelve more; v54: twelve more)
N_MIX = 10                      # (v43: Cloisonne Ring, Lacquer Corona and Sierra Canyon dropped)
N_WIN = 7                       # (v43: the 7 mixes left with a Fusion in them; 3 through a Visual FX)
GROUP = 'Fusion Mixes'


def log(*a):
    print('MXV42', *a, flush=True)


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

    def panel(self, *a, **k):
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


def frame_png(sc, path, f, pct=20):
    from mixxer import output
    r = sc.render
    output._set(r.image_settings, 'media_type', 'IMAGE')
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGB'
    r.resolution_percentage = pct
    sc.eevee.taa_render_samples = 16
    sc.frame_set(f)
    r.filepath = path
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    return time.time() - t0


def pixels(path):
    img = bpy.data.images.load(path, check_existing=False)
    px = np.asarray(img.pixels[:], np.float32).reshape(img.size[1], img.size[0], 4)[..., :3]
    bpy.data.images.remove(img)
    return px


def lum(px):
    return float((0.2126 * px[..., 0] + 0.7152 * px[..., 1] + 0.0722 * px[..., 2]).mean())


def fuse_tagged():
    from mixxer.viz import fxp_fuse as X, fxplaylist as F
    return [i for nm in F.ID_COLLS if nm != 'scenes' for i in (getattr(bpy.data, nm, None) or []) if i.get(X.TAG)]


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, defaults, kinds
    from mixxer.engine import fxdrive
    from mixxer.viz import groups, layers, rigs, scene as stage, fxplaylist as F, fxp_fuse as X
    P = defaults.PRESETS
    # ------------------------------------------------------------------------------------ the batch
    mk = [k for k in defaults.ORDER if P[k][1] == GROUP]
    table = {m[0]: m for m in X.MIXES}
    bad = []
    for k in mk:
        key, name, icon, base, fuse, over, desc = table.get(k, (None,) * 7)
        sp = P[k][4]
        want = dict(P[base][4]) if base in P else {}
        want.update(over or {})
        diff = [x for x in set(want) | set(sp) if x not in ('fuse', 'mix_of', 'kind') and want.get(x) != sp.get(x)]
        if key is None or diff or sp.get('mix_of') != base or kinds.preset_kind(k) != kinds.preset_kind(base) or \
                (fuse and sp.get('fuse', {}).get('fu') != fuse['fu']) or P[k][0] != name:
            bad.append((k, diff[:3]))
    deep = [k for k in mk if P[k][4].get('fuse')]
    fx_ = [k for k in mk if not P[k][4].get('fuse')]
    check('%d Fusion Mixes in a group of their own, after FX Playlist Fusions (v43: the Fusion Blends after them), %d '
          'presets in all; each the '
          'preset it is made from with its changes, of its kind (%d with a Fusion in them, %d through a Visual FX)' % (
              len(mk), len(P), len(deep), len(fx_)),
          len(mk) == N_MIX and len(P) == N_PRESETS and defaults.ARTISTS[-4:] == [GROUP, 'Fusion Blends', 'Song Machines', 'Modular'] and
          [g for g, _k in defaults.GROUPS][-5:] == ['FX Playlist Fusions', GROUP, 'Fusion Blends', 'Song Machines', 'Modular'] and
          dict(defaults.GROUPS)[GROUP] == mk
          and len(deep) == N_WIN and not bad and all(P[k][4].get('vfx') and P[k][4].get('fxp') for k in fx_), bad[:3])
    V = X.views()
    fus = [e for e in F.entries() if e['key'].startswith('fu_')]
    noview = [e['key'] for e in fus if e['key'] not in V or V[e['key']]['camera'] is None]
    nomat = [k for k in deep if not V.get(P[k][4]['fuse']['fu'], {}).get('material')]
    check('every Fusion\'s camera and card at rest in fxp_fusion_views.json (%d, %d with a card), every mix\'s Fusion '
          'with its material' % (len(V), sum(1 for v in V.values() if v.get('card'))),
          len(V) == 30 and not noview and not nomat, noview[:3], nomat)
    # the camera's own space: Mixxer's camera put where the Fusion's stood
    from mathutils import Matrix, Vector
    errs = []
    for fu in ('fu_veil', 'fu_halo', 'fu_lacquer'):
        M = X.camera_to_card(fu)
        cam_card = Matrix(V[fu]['card']).inverted() @ Matrix(V[fu]['camera'])
        ahead = Matrix(V[fu]['card']).inverted() @ (Matrix(V[fu]['camera']) @ Vector((0.0, 0.0, -1.0)))
        p0 = M @ Vector((0.0, 0.0, 0.0))
        p1 = M @ Vector((0.0, 0.0, -1.0))             # (the camera object's ahead; a shader's camera space: +Z)
        errs.append(max((p0 - cam_card.translation).length, (p1 - ahead).length))
    check('a window puts Mixxer\'s camera where the Fusion\'s stood, looking the same way (error %.2g)' % max(errs),
          max(errs) < 1e-5)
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
    fails, notes = [], {}
    for k in mk:
        try:
            t0 = time.time()
            defaults.apply(k, sc)
            dt = time.time() - t0
            res['timing']['mix ' + k] = round(dt, 2)
            sp = P[k][4]
            if sp.get('fuse'):
                st = json.loads(sc.get('mx_fuse_before', '{}'))
                d = X.drive_object(sc)
                fcs = d.animation_data.action.layers[0].strips[0].channelbags[0].fcurves if (
                    d is not None and d.animation_data and d.animation_data.action) else []
                mats = [m for m in bpy.data.materials if m.get(X.TAG) == k and m.name.startswith('MX_Fuse_')]
                mapped = all(m.node_tree.nodes.get('MX Fuse Vector') is not None or
                             m.node_tree.nodes.get('MX Fuse Point') is not None for m in mats)
                reads = all(any(v.targets[0].id == d for fc in m.node_tree.animation_data.drivers
                                for v in fc.driver.variables) for m in mats) if mats and d is not None else False
                lit = all(m.node_tree.nodes.get('MX Fuse Gain') is not None for m in mats)
                tags = {str(i.get(X.TAG)) for i in fuse_tagged()} - {'host'}
                win = sp['fuse']['windows'][0]['on']
                placed = True
                if win == 'sleeve':
                    placed = all(layers.get_input(layers.viz_mod(o), 'Sleeve Material') in mats
                                 for o in layers.layer_objects())
                elif win.startswith('layer:'):
                    placed = any(layers.get_input(layers.viz_mod(o), 'Material') in mats
                                 for o in layers.layer_objects())
                elif win == 'sky':
                    o = bpy.data.objects.get('MX_Fuse_Sky')
                    placed = o is not None and o.parent is not None and o.parent.name == 'CAM_Mixxer'
                elif win == 'disc':
                    o = bpy.data.objects.get('MX_Fuse_Disc')
                    placed = o is not None and o.constraints and o.constraints[0].target is not None
                ok = (sc.get(X.TAG) == k and sc.get('mx_preset') == k and d is not None and len(fcs) == 20 and
                      len(fcs[0].keyframe_points) == nf and len(mats) >= 1 and mapped and reads and lit and placed and
                      tags == {k} and F.has_palette(sc) and X.LIGHT in sc.keys() and not bpy.data.libraries and
                      not sc.get(F.TAG) and st.get('keyed') == nf)
                notes[k] = st.get('notes')
                if not ok:
                    fails.append((k, sc.get(X.TAG), d is not None, len(fcs), len(mats), mapped, reads, lit, placed,
                                  sorted(tags)[:3], len(bpy.data.libraries), st.get('keyed')))
            else:
                ok = (sc.get(F.TAG) == sp['fxp'] and sc.get('mx_vfx_preset') == sp['vfx'] and not sc.get(X.TAG) and
                      not fuse_tagged())
                if not ok:
                    fails.append((k, sc.get(F.TAG), sc.get('mx_vfx_preset'), len(fuse_tagged())))
        except Exception:
            res['errors'].append((k, traceback.format_exc()))
            fails.append((k, traceback.format_exc()[-300:]))
    res['info']['notes'] = notes
    tt = [v for k_, v in res['timing'].items() if k_.startswith('mix ')]
    check('each of the mixes in turn: the old preset with the Fusion\'s material on its window, turned and moved to '
          'Mixxer\'s camera, its FX Drive keyed a frame each (20 values), its colours and Fusion Light on the scene, '
          'nothing of the one before; the three through their Visual FX (%.2f s each, %.2f at most)' % (
              float(np.mean(tt)) if tt else 0, max(tt) if tt else 0), not fails and len(tt) == N_MIX, fails[:3])
    save()
    # a frame of each renders lit; the ten windows show (the frame is not the old preset's)
    if WHAT == 'all':
        f_r = start + int(12.0 * fps)
        lums, diffs, secs = {}, {}, {}
        for k in mk:
            try:
                defaults.apply(k, sc)
                p = os.path.join(OUT, 'frame_%s.png' % k)
                secs[k] = round(frame_png(sc, p, f_r), 2)
                a = pixels(p)
                lums[k] = round(lum(a), 4)
                if P[k][4].get('fuse'):
                    base = P[k][4]['mix_of']
                    defaults.apply(base, sc)
                    pb = os.path.join(OUT, 'base_%s.png' % k)
                    frame_png(sc, pb, f_r)
                    diffs[k] = round(float(np.abs(a - pixels(pb)).mean()), 4)
            except Exception:
                res['errors'].append((k, traceback.format_exc()))
                lums[k] = -1.0
        res['info']['render'] = {'lum': lums, 'diff': diffs, 'secs': secs}
        dark = {k: v for k, v in lums.items() if v < 0.015}
        same = {k: v for k, v in diffs.items() if v < 0.01}
        check('a frame of each renders lit (mean %.3f to %.3f; %.1f to %.1f s at 20 %%), and each window shows - its '
              'frame against the old preset\'s differs by %.3f to %.3f' % (
                  min(lums.values()), max(lums.values()), min(secs.values() or [0]), max(secs.values() or [0]),
                  min(diffs.values() or [0]), max(diffs.values() or [0])),
              len(lums) == N_MIX and len(diffs) == N_WIN and not dark and not same, dark, same)
        save()
    # the Fusion Light drives the windows
    defaults.apply('MIX_VEILCORNERS', sc)
    m = next(m for m in bpy.data.materials if m.get(X.TAG) == 'MIX_VEILCORNERS' and m.name.startswith('MX_Fuse_'))
    g = m.node_tree.nodes['MX Fuse Gain']
    sc.frame_set(start + 100)
    v1 = float(m.evaluated_get(bpy.context.evaluated_depsgraph_get()).node_tree.nodes[g.name].outputs[0].default_value)
    sc[X.LIGHT] = 0.5
    sc.update_tag()
    sc.frame_set(start + 101)
    v2 = float(m.evaluated_get(bpy.context.evaluated_depsgraph_get()).node_tree.nodes[g.name].outputs[0].default_value)
    check('Preset Settings\' Fusion Light drives the window\'s light (%.3f, then %.3f at a half)' % (v1, v2),
          v1 > 0 and abs(v2 - v1 * 0.5) < 1e-4)
    # House Stage Back keeps the Fusion; the next set takes it all back
    rigs.remove()
    kept = len(fuse_tagged())
    rt = layers.layer_objects()[0].name
    defaults.apply('DK_RINGCORNERS', sc)
    mod = layers.viz_mod(layers.layer_objects()[0])
    check('House Stage Back keeps the Fusion (%d of its datablocks); the next preset takes all of it back: nothing '
          'tagged, the sleeve black again, its colours and light off the scene' % kept,
          kept > 0 and not fuse_tagged() and not sc.get(X.TAG) and X.LIGHT not in sc.keys() and
          'fxp_main' not in sc.keys() and layers.get_input(mod, 'Sleeve Material') is None and
          abs(layers.get_input(mod, 'Sleeve Surface')) < 1e-6 and not bpy.data.objects.get('MX_Fuse_Sky'), rt)
    defaults.apply('MIX_HALOSTORM', sc)
    sky = bpy.data.objects.get('MX_Fuse_Sky') is not None
    defaults.apply('MIX_LEADCORONA', sc)
    check('from a sky to a disc: the sky goes with its mix, the disc comes with the next, one FX Drive',
          sky and not bpy.data.objects.get('MX_Fuse_Sky') and bpy.data.objects.get('MX_Fuse_Disc') is not None and
          len([o for o in sc.objects if F.DRIVE_TAG in o.keys()]) == 1)
    # a new song keys the mix's drive again
    defaults.apply('MIX_NAUTILUSSTORM', sc)
    d = X.drive_object(sc)
    if d.animation_data:
        d.animation_data_clear()
    n = F.rekey(sc)
    check('a new song keys the mix\'s FX Drive again (%d frames)' % n, n == nf and d.animation_data is not None)
    # kstep, and the two Fusions the user marked Change
    vals = F.song_values(sc)
    ks, kc = np.asarray(vals['kstep'], np.float64), np.asarray(vals['kcount'], np.float64)
    w = int(np.ceil(fxdrive.KSTEP_IN * fps)) + 1
    settled = [i for i in range(w, len(kc)) if kc[i] == kc[i - w]]
    L = fxdrive.Live(float(fps))
    lv = L.step(np.ones(64), np.linspace(0, 22050, 64), 0.2, 1.0 / fps)
    check('kstep: the kicks counted (%d), each step eased over %.2f s - never back, never a jump of more than one, '
          'the count itself once the step is done; live too' % (int(kc[-1]), fxdrive.KSTEP_IN),
          np.diff(ks).min() >= -1e-6 and np.diff(ks).max() <= 1.0 + 1e-6 and
          all(abs(ks[i] - kc[i]) < 1e-6 for i in settled) and abs(ks[-1] - kc[-1]) < 1e-6 and 'kstep' in lv and
          'kstep' in fxdrive.EXTRA)
    defaults.apply('FXP_FU_QUASI', sc)
    qm = next((m for m in bpy.data.materials if m.name.startswith('FX Quasi') and m.get(F.TAG)), None)
    qd = [fc for fc in (qm.node_tree.animation_data.drivers if qm else [])
          if fc.driver.expression == 'kstep' and fc.driver.variables[0].targets[0].data_path == '["kstep"]']
    sc.frame_set(start + 300)
    dg = bpy.context.evaluated_depsgraph_get()
    beats = next((n_ for n_ in qm.node_tree.nodes if n_.label == 'Beats'), None) if qm else None
    bv = float(qm.evaluated_get(dg).node_tree.nodes[beats.name].outputs[0].default_value) if beats else -1
    check('Quasi\'s shifts on the kicks: its Beats read kstep (%.3f on frame 300, the song\'s %.3f)' % (
        bv, float(vals['kstep'][300])), len(qd) == 1 and abs(bv - float(vals['kstep'][300])) < 1e-3)
    defaults.apply('FXP_FU_RHOMBS', sc)
    rm = next((m for m in bpy.data.materials if m.name.startswith('FX Rhombs') and m.get(F.TAG)), None)
    rn = rm.node_tree.nodes if rm else []
    fade = [n_ for n_ in rn if n_.type == 'MATH' and n_.operation == 'DIVIDE' and
            abs(n_.inputs[1].default_value - 0.5) < 1e-6 and any(l_.to_node.type == 'MAP_RANGE'
                                                                for l_ in n_.outputs[0].links)]
    offs = [n_ for n_ in rn if n_.type == 'MATH' and abs(n_.inputs[1].default_value - 4.75) < 1e-6]
    smooth = [n_ for n_ in rn if n_.type == 'MAP_RANGE' and n_.interpolation_type == 'SMOOTHERSTEP']
    check('Rhombs\' finer tiles fade in over half a bar centred on the bar line, smootherstep',
          len(fade) == 1 and len(offs) == 2 and len(smooth) == 1)
    save()
    # Preset Settings for a mix: the old preset's own, and its Fusion (colours, the eleven sets, Fusion Light)
    defaults.apply('MIX_LEADCORONA', sc)
    out = []
    X.draw_settings(_M(out), bpy.context)
    check('Preset Settings for a mix: which Fusion and where, its four colours, the eleven sets, its light',
          any(t[0] == 'label' and 'Leadlight' in t[1] for t in out) and
          sum(1 for t in out if t[0] == 'prop' and t[1].startswith('["fxp_')) == 4 and
          sum(1 for t in out if t[0] == 'op' and t[1] == 'mixxer.fxp_palette') == 12 and
          any(t[0] == 'prop' and X.LIGHT in t[1] for t in out), out[:3])
    pt = getattr(bpy.types, 'MIXXER_PT_preset_adjust', None)
    check('Preset Settings shows for a mix', pt is not None and bool(pt.poll(bpy.context)))
    # saved with a mix on and opened again
    defaults.apply('MIX_VEILCORNERS', sc)
    fp = os.path.join(OUT, 'v42_saved.blend')
    bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True)
    bpy.ops.wm.open_mainfile(filepath=fp, load_ui=False)
    sc = bpy.context.scene
    d = X.drive_object(sc)
    mats = [m for m in bpy.data.materials if m.get(X.TAG) == 'MIX_VEILCORNERS' and m.name.startswith('MX_Fuse_')]
    sleeve = [layers.get_input(layers.viz_mod(o), 'Sleeve Material') for o in layers.layer_objects()]
    check('saved with a mix on and opened again: its window, drive keys, colours and light are there',
          sc.get(X.TAG) == 'MIX_VEILCORNERS' and d is not None and d.animation_data and d.animation_data.action and
          mats and all(s_ in mats for s_ in sleeve) and 'fxp_main' in sc.keys() and X.LIGHT in sc.keys())
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
save()
n_ok = sum(1 for v in res['checks'].values() if v)
log('DONE %d/%d errors %d' % (n_ok, len(res['checks']), len(res['errors'])))
