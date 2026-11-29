"""Background test for v39 ("just had another agent create another large batch of presets ... can u add all these
new presets into mixxer and render them out using this diluted 2 song"): the 85 audio-reactive presets of FX
Playlist Presets 1.15 as Mixxer presets (viz/fxplaylist.py), played by the fifteen FX Drive values Mixxer makes from
the song (engine/fxdrive.py).

Blender -b --factory-startup --python bl_v39.py -- <src> <analysis_dir> <out_dir> [render_pct] [what]
what: all (default) | build | presets | renders. The analysis folder is copied (its arrays.npz loses any FX Drive
values first, so the test makes them as a song analysed before v39 gets them).
Writes result.json (and v39_<KEY>.png with renders).
"""
import json
import os
import shutil
import sys
import tempfile
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
PCT = int(argv[3]) if len(argv) > 3 else 25
WHAT = argv[4] if len(argv) > 4 else 'all'
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', '_camstrip', 'stems', 'analyses'))
res = {'errors': [], 'checks': {}, 'timing': {}, 'values': {}}
N_FXP = 85                      # (the package's index; v40: 4 of them dropped)
N_PRESETS = 498                 # (v51: Tile Turn dropped, 8 more Modular patches and 4 remixes; v50: Clockwork and Strandbeest dropped, the 11 Modular presets; v49: five more Song Machines and two beat Harmonographs; v48: Pipe Dream and Speaker Wall dropped, 5 more Song Machines; v47: Chladni Plate, Tesla Coil and Hit Galaxy dropped, 4 more Song Machines and 4 variants; v46: Voice Brush and Step City Corners dropped, 4 more Song Machines and 6 variants; v45: Tempo Orrery dropped, 5 more Song Machines and 4 variants; v44: the 2 Fusion Blends, the 5 Song Machines; v43: 3 Fusion Mixes dropped, the 10 Fusion Blends; v42: the 13 Fusion Mixes; v41: the 30 Fusions; v40: 347 - 4 dropped + 5 combos + 6 simulations; v39: 262 + the 85 FX Playlist presets; v52: twelve more; v53: twelve more; v54: twelve more)
DROPPED = ('rx_core', 'rx_shoal', 'rx_tape', 'rx_title')
N_ON = N_FXP - len(DROPPED)
VALUES = ('level', 'bass', 'mid', 'high', 'beat', 'phase', 'count', 's1', 's2', 's3', 's4', 's5', 's6', 's7', 's8')


def FIRST():
    """The first package's presets (v41: F.entries() has the Fusions after them: bl_v41)."""
    from mixxer.viz import fxplaylist as F
    return [e for e in F.entries() if e['key'].startswith('rx_')]
RENDER = ('FXP_PLEXUS', 'FXP_TUNNEL', 'FXP_HUD', 'FXP_MENGER', 'FXP_KALEIDO', 'FXP_TRUCHET')


def log(*a):
    print('MXV39', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def save():
    with open(os.path.join(OUT, 'result.json'), 'w') as fh:
        json.dump(res, fh, indent=1, default=str)


def strip_fxp(ad):
    """The cache as a song analysed before v39 has it: no fxp_ arrays."""
    p = os.path.join(ad, 'arrays.npz')
    z = np.load(p)
    arr = {k: z[k] for k in z.files if not k.startswith('fxp_')}
    had = len(z.files) - len(arr)
    z.close()
    np.savez(p, **arr)
    return had


def synth(sr=44100, secs=12.0, bpm=120.0):
    """A test signal: a kick (a falling 60 Hz thump) on every beat, hats between, a quiet pad; the second half
    louder."""
    t = np.arange(int(sr * secs)) / sr
    x = 0.05 * np.sin(2 * np.pi * 220 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.25 * t))
    period = 60.0 / bpm
    rng = np.random.default_rng(3)
    for b in np.arange(0.25, secs, period):
        i = int(b * sr)
        n = int(0.25 * sr)
        tt = np.arange(min(n, len(x) - i)) / sr
        x[i:i + len(tt)] += 0.8 * np.sin(2 * np.pi * (60 + 90 * np.exp(-tt / 0.03)) * tt) * np.exp(-tt / 0.12)
        j = int((b + period / 2) * sr)
        m = int(0.04 * sr)
        if j + m < len(x):
            x[j:j + m] += 0.15 * rng.standard_normal(m) * np.exp(-np.arange(m) / (0.01 * sr))
    x[len(x) // 2:] *= 1.8
    x *= 0.9 / float(np.abs(x).max())       # (it goes through a 16-bit file: no clipping)
    return x.astype(np.float32), sr


def ev_input(o, name):
    """The value a driver gave a Geometry Nodes modifier input of o (by the input's name), at the current frame."""
    for md in o.modifiers:
        if md.type != 'NODES' or md.node_group is None:
            continue
        for it in md.node_group.interface.items_tree:
            if it.item_type == 'SOCKET' and it.in_out == 'INPUT' and it.name == name:
                return float(getattr(md.properties.inputs, it.identifier).value)
    return None


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, defaults, kinds
    from mixxer.engine import fxdrive
    from mixxer.viz import groups, rigs, fxplaylist as F, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene

    # ================================================================== the values (pure numpy)
    if WHAT in ('all', 'build'):
        x, sr = synth()
        fps = 24
        n = int(len(x) / sr * fps)
        v = fxdrive.compute(x, sr, fps, n)
        beats = np.nonzero(np.diff(v['count'], prepend=0.0) > 0)[0]
        gaps = np.diff(beats) / fps
        res['values']['synth'] = {'beats': len(beats), 'gap_median': round(float(np.median(gaps)), 3) if len(gaps)
                                  else None, 'phase_end': round(float(v['phase'][-1]), 3),
                                  'level_q': [round(float(np.mean(v['level'][:n // 2])), 3),
                                              round(float(np.mean(v['level'][n // 2:])), 3)]}
        check('FX Drive: the fifteen values, one a frame, the bands 0 - ~1 (1 = loud for this song)',
              sorted(v) == sorted(VALUES) and all(len(v[k]) == n for k in VALUES) and
              all(0.9 <= float(np.percentile(v[k], 99)) <= 1.4 for k in ('level', 'bass', 's1', 's2')),
              {k: round(float(np.percentile(v[k], 99)), 2) for k in ('level', 'bass', 'high', 's1', 's8')})
        check('FX Drive: a beat on every kick at 120 BPM (%d beats in 12 s, %.2f s apart)' % (
            len(beats), float(np.median(gaps)) if len(gaps) else 0), 22 <= len(beats) <= 25 and len(gaps) and
            abs(float(np.median(gaps)) - 0.5) < 0.05, beats[:8].tolist())
        bf = beats[3]
        decay = v['beat'][bf:bf + 8]
        exp = np.exp(-np.arange(8) / (fps * 0.14))
        check('FX Drive: beat is 1 on the beat and falls as e^(-t/0.14 s); count steps by one a beat',
              abs(float(decay[0]) - 1.0) < 1e-6 and float(np.abs(decay - exp).max()) < 1e-4 and
              set(np.unique(np.diff(v['count']))) <= {0.0, 1.0}, decay[:4].round(3).tolist())
        rate = float(v['phase'][-1]) / (n / fps)
        lq = res['values']['synth']['level_q']
        dq = np.diff(v['phase'])
        check('FX Drive: phase never goes back and gains half a unit a second on average (%.3f), faster while it is '
              'loud' % rate, (dq >= 0).all() and abs(rate - 0.5) < 0.02 and
              float(dq[n // 2:].mean()) > float(dq[:n // 2].mean()) and lq[1] > lq[0], lq)
        rel = v['high'][beats[5] + 1:beats[5] + 4]
        check('FX Drive: the values rise at once and fall away (a release, then the 0.85 curve)',
              all(rel[i + 1] <= rel[i] + 1e-6 for i in range(len(rel) - 1)))
        long_ = fxdrive.compute(np.tile(x, 70), sr, fps, n * 70)
        check('FX Drive: on a long song phase takes 192 off whenever it reaches 384 (max %.1f)' % float(
            long_['phase'].max()), float(long_['phase'].max()) < 384.0 and float(long_['phase'][-1]) > 192.0)
        # the analysis job keeps them with every new song
        tmp = tempfile.mkdtemp(prefix='mx_v39_')
        try:
            from mixxer.engine import analyze, audio_io
            wav = os.path.join(tmp, 'beat.wav')
            audio_io.write_wav(wav, np.stack([x, x], axis=1), sr)
            od = os.path.join(tmp, 'song')
            t0 = time.time()
            info_ = analyze.run([{'path': wav, 'role': 'MIX'}], od, fps=24)
            z = np.load(os.path.join(od, 'arrays.npz'))
            have = sorted(k[4:] for k in z.files if k.startswith('fxp_'))
            same = (have == sorted(VALUES) and len(z['fxp_phase']) == n and   # (the song went through 16 bits)
                    np.allclose(z['fxp_phase'], v['phase'], rtol=2e-3, atol=2e-3) and
                    float(np.abs(z['fxp_count'] - v['count']).max()) <= 1.0)
            z.close()
            res['timing']['analysis'] = round(time.time() - t0, 2)
            check('a new analysis keeps the fifteen values with the song (arrays.npz fxp_*), the same as compute()',
                  same, have)
        finally:
            shutil.rmtree(tmp, True)

        # ============================================================== the package and the presets
        check('the package is in Mixxer: the all-in-one file and its index of %d reactive presets' % N_FXP,
              F.available() and len(FIRST()) == N_FXP, F.LIB, len(FIRST()))
        with bpy.data.libraries.load(F.LIB, link=False) as (src_, dst_):
            scenes = set(src_.scenes)
        miss = [e['key'] for e in FIRST() if e['scene'] not in scenes]
        check('every preset of the index has its scene in the all-in-one file', not miss, miss[:5])
        P = defaults.PRESETS
        fk_all = [k for k in defaults.ORDER if k.startswith('FXP_') and not k.startswith('FXP_FU_')]   # (v41: not the Fusions)
        fk = [k for k in fk_all if not k.startswith(('FXP_X_', 'FXP_SIM_'))]
        grp = dict(defaults.GROUPS).get('FX Playlist', [])
        bad = [k for k in fk if not (P[k][1] == 'FX Playlist' and P[k][4].get('env') == 'VOID' and
                                     P[k][4].get('look', 'X') is None and P[k][4].get('rig', [None])[0] == 'FXP' and
                                     P[k][4]['rig'][1].get('fxp') == P[k][4].get('fxp') and F.entry(P[k][4]['fxp']))]
        check('%d FX Playlist presets (and v40\'s %d combos and simulations), group FX Playlist last in the panel '
              '(v41: but for the Fusions after it; v42: and the Fusion Mixes; v43: the Fusion Blends), '
              'each the Void set, no Look and its own rig' % (len(fk), len(fk_all) - len(fk)),
              len(fk) == N_ON and grp == fk_all and [g_ for g_, _k in defaults.GROUPS][-6:] == ['FX Playlist', 'FX Playlist Fusions', 'Fusion Mixes', 'Fusion Blends', 'Song Machines', 'Modular'] and
              defaults.ARTISTS[-6:] == ['FX Playlist', 'FX Playlist Fusions', 'Fusion Mixes', 'Fusion Blends', 'Song Machines', 'Modular'] and not bad, bad[:4])
        check('%d presets in all' % len(P), len(P) == N_PRESETS, len(P))
        pk = {k: kinds.preset_kind(k) for k in fk_all}
        ks = {k for k, _l, _d in kinds.KINDS}
        check('every FX Playlist preset is of a kind in the gallery (%s)' % ', '.join(
            '%s %d' % (k, list(pk.values()).count(k)) for k in sorted(set(pk.values()))),
            all(v_ in ks for v_ in pk.values()) and len(set(pk.values())) >= 5)
        save()

    # ================================================================== on a song
    if WHAT in ('all', 'presets', 'renders'):
        had = strip_fxp(AD)
        info, ctrl, data = bake.bake(sc, AD)
        groups.ensure_all(force=True)
        stage.build_stage('BLOOD', info['fps'])
        fps = info['fps']
        start = F._start(sc)
        t0 = time.time()
        vals = F.song_values(sc)
        dt = time.time() - t0
        z = np.load(os.path.join(AD, 'arrays.npz'))
        kept = sorted(k[4:] for k in z.files if k.startswith('fxp_'))
        z.close()
        res['values']['song'] = fxdrive.summary(vals, fps) if vals else None
        mix = next((s_.get('path') for s_ in info.get('sources', []) if s_.get('role') == 'MIX'), None)
        heard = bool(mix and os.path.exists(mix))
        check('a song analysed before v39: its values are made (%.2f s) %s' % (
            dt, 'from its sound and kept with it' if heard else 'from the cache (its sound is not on this computer)'),
            vals is not None and all(len(vals[k]) == int(info['n_frames']) for k in VALUES) and
            (kept == sorted(VALUES)) == heard, res['values']['song'], had, mix)
        house0 = {n: not bpy.data.objects[n].hide_render for n in rigs.HOUSE if bpy.data.objects.get(n)}
        ev0 = {k: F._plain(v_) for k, v_ in F._struct_items(sc.eevee)}
        cam0, world0 = sc.camera.name, sc.world.name if sc.world else None
        ids0 = {nm: len(getattr(bpy.data, nm)) for nm in F.ID_COLLS if getattr(bpy.data, nm, None) is not None}
        fails = []
        for e in FIRST():
            if e['key'] in DROPPED:
                continue
            k = F.preset_key(e['key'])
            try:
                t0 = time.time()
                defaults.apply(k, sc)
                dt = time.time() - t0
                res['timing']['preset ' + k] = round(dt, 2)
                st = json.loads(sc.get('mx_fxp_before', '{}'))
                d = F.drive_object(sc)
                fcs = d.animation_data.action.layers[0].strips[0].channelbags[0].fcurves if (
                    d is not None and d.animation_data and d.animation_data.action) else []
                cnt = next((fc for fc in fcs if fc.data_path == '["count"]'), None)
                nt = sc.compositing_node_group
                vig = nt.nodes['MX Vignette'].inputs['A']
                tags = {i.get(F.TAG) for i in F._tagged()}
                ok = (sc.get('mx_fxp') == e['key'] and sc.get('mx_preset') == k and sc.get('mx_rig') == 'FXP' and
                      d is not None and len(fcs) == 20 and len(fcs[0].keyframe_points) == int(info['n_frames']) and
                      cnt is not None and cnt.keyframe_points[1].interpolation == 'CONSTANT' and
                      sc.camera is not None and sc.camera.get(F.TAG) == e['key'] and
                      sc.world is not None and sc.world.get(F.TAG) == e['key'] and
                      vig.links and vig.links[0].from_node.get(F.TAG) == e['key'] and
                      sc.view_settings.view_transform == 'AgX' and sc.view_settings.look == 'AgX - Punchy' and
                      abs(float(sc.get('mx_exposure', 1.0))) < 1e-6 and
                      nt.nodes['MX Bloom'].inputs['Strength'].default_value == 0.0 and
                      not any(house0.get(n_) and not bpy.data.objects[n_].hide_render for n_ in house0) and
                      tags == {e['key']} and
                      (not e.get('palette') or all(r in sc.keys() for r in ('fxp_base', 'fxp_main', 'fxp_hot',
                                                                             'fxp_accent'))))
                if not ok:
                    fails.append((k, dt, sc.get('mx_fxp'), len(fcs), sc.camera.name if sc.camera else None,
                                  sorted(str(t) for t in tags)[:3]))
            except Exception:
                res['errors'].append((k, traceback.format_exc()))
                fails.append((k, traceback.format_exc()[-300:]))
        tt = [v_ for k_, v_ in res['timing'].items() if k_.startswith('preset FXP_')]
        check('each of the %d in turn: the preset whole (its camera, world, grade and glow, the house stage off), its '
              'FX Drive keyed a frame each from the song (count steps), nothing left of the one before (%.2f s '
              'each, %.2f at most)' % (N_ON, float(np.mean(tt)) if tt else 0, max(tt) if tt else 0),
              not fails and len(tt) == N_ON, fails[:4])
        save()
        # the drive follows the song, and the preset follows the drive
        defaults.apply('FXP_PLEXUS', sc)
        d = F.drive_object(sc)
        po = next(o for o in bpy.data.collections[F.COLL].all_objects if o.type == 'MESH' and o.modifiers)
        rows = []
        for i in (40, int(info['n_frames']) // 2, int(info['n_frames']) - 30):
            sc.frame_set(start + i)
            dg = bpy.context.evaluated_depsgraph_get()
            de = d.evaluated_get(dg)
            got = [round(float(de[k]), 4) for k in ('level', 'bass', 'beat', 'phase', 'count')]
            want = [round(float(vals[k][i]), 4) for k in ('level', 'bass', 'beat', 'phase', 'count')]
            ld = ev_input(po, 'Link Distance')
            rows.append((i, got, want, round(ld, 4), round(0.60 + 0.55 * want[1], 4)))
        check('the FX Drive follows the song frame by frame, and Plexus Pulse follows the drive (Link Distance = '
              '0.60 + 0.55 x bass)', all(r[1] == r[2] and abs(r[3] - r[4]) < 1e-3 for r in rows), rows)
        # a new song: the preset that is on plays it
        n0 = len(d.animation_data.action.layers[0].strips[0].channelbags[0].fcurves[0].keyframe_points)
        short = os.path.join(OUT, 'short')
        if os.path.exists(short):
            shutil.rmtree(short)
        shutil.copytree(AD, short)
        p = os.path.join(short, 'analysis.json')
        inf = json.load(open(p))
        cut = int(inf['n_frames']) // 3
        inf['n_frames'] = cut
        inf['duration'] = cut / float(inf['fps'])
        json.dump(inf, open(p, 'w'))
        bake.bake(sc, short)
        d2 = F.drive_object(sc)
        n1 = len(d2.animation_data.action.layers[0].strips[0].channelbags[0].fcurves[0].keyframe_points)
        check('a song baked while it is on: the FX Drive plays the new song (%d keys, then %d)' % (n0, n1),
              d2 is d and n1 == cut and sc.get('mx_fxp') == 'rx_plexus', n0, n1)
        bake.bake(sc, AD)
        # saved and opened again
        fp = os.path.join(OUT, 'v39_saved.blend')
        defaults.apply('FXP_KALEIDO', sc)
        bpy.ops.wm.save_as_mainfile(filepath=fp, copy=True)
        cam_name = sc.camera.name
        bpy.ops.wm.open_mainfile(filepath=fp, load_ui=False)
        sc = bpy.context.scene
        d = F.drive_object(sc)
        ok = (sc.get('mx_fxp') == 'rx_kaleido' and d is not None and d.animation_data and d.animation_data.action and
              sc.camera is not None and sc.camera.name == cam_name and
              any(n_.get(F.TAG) for n_ in sc.compositing_node_group.nodes))
        check('saved with an FX Playlist preset on and opened again: all of it is there (drive keys, camera, glow)', ok)
        # Preset Settings: the four colours and the eleven sets, its own controls (not the driven inputs)
        from mixxer import adjust

        class _M:
            def __init__(self, log):
                self.log = log

            def label(self, text='', **k):
                self.log.append(('label', text))

            def column(self, **k):
                return self

            def row(self, **k):
                return self

            def grid_flow(self, **k):
                return self

            def panel(self, *a, **k):           # (v55: a colour the design does not paint with waits in a fold)
                return self, self

            def operator(self, idname, text='', **k):
                self.log.append(('op', idname, text))
                return type('Op', (), {})()

            def prop(self, data, path, text='', **k):
                self.log.append(('prop', path, text))
        pk_ = next(F.preset_key(e['key']) for e in FIRST() if e.get('palette'))
        defaults.apply(pk_, sc)
        log_ = []
        adjust.draw(_M(log_), bpy.context)
        cols_ = [x for x in log_ if x[0] == 'prop' and x[1].startswith('["fxp_')]
        ops_ = [x for x in log_ if x[0] == 'op' and x[1] == 'mixxer.fxp_palette']
        own_ = list(sc['fxp_main'])
        r1 = bpy.ops.mixxer.fxp_palette(name='Solar')
        solar = [round(x, 3) for x in sc['fxp_main']]
        r2 = bpy.ops.mixxer.fxp_palette(name='')
        back_ = list(sc['fxp_main'])
        defaults.apply('FXP_PLEXUS', sc)
        ctl_ = [n_ for _o, _m, _i, n_ in F.controls(sc)]
        r3 = bpy.ops.mixxer.fxp_palette(name='Ice')
        check('Preset Settings: the four colours as colour fields and the eleven sets (Solar, then its own back); '
              'its own controls without the inputs the FX Drive drives (Plexus: %s)' % ', '.join(ctl_),
              len(cols_) == 4 and len(ops_) == 12 and r1 == {'FINISHED'} and solar == [1.0, 0.28, 0.02] and
              r2 == {'FINISHED'} and back_ == own_ and 'Points' in ctl_ and 'Link Distance' not in ctl_ and
              r3 == {'CANCELLED'} and 'fxp_main' not in sc.keys(), pk_, solar, ctl_)
        # out again: what it changed comes back
        defaults.apply('DK_RINGCORNERS', sc)
        ev1 = {k: F._plain(v_) for k, v_ in F._struct_items(sc.eevee)}
        diff = {k: (ev0.get(k), ev1.get(k)) for k in ev0 if ev0.get(k) != ev1.get(k)}
        left = [i.name for i in F._tagged()]
        ids1 = {nm: len(getattr(bpy.data, nm)) for nm in F.ID_COLLS if getattr(bpy.data, nm, None) is not None}
        grew = {nm: (ids0.get(nm), ids1[nm]) for nm in ids1 if ids1[nm] > ids0.get(nm, 0) + 3 and nm not in (
            'actions', 'node_groups', 'materials', 'objects', 'meshes', 'lights', 'collections', 'worlds')}
        check('another preset after it: nothing of it left (%d datablocks tagged), the camera, world, EEVEE settings '
              'and colours back' % len(left), not left and sc.camera.name == cam0 and not sc.get('mx_fxp') and
              not any(k in sc.keys() for k in F.PALETTE) and not diff and
              not any(n_.get(F.TAG) for n_ in sc.compositing_node_group.nodes) and not grew,
              left[:4], diff, grew, sc.camera.name)
        envs_world = sc.world.name if sc.world else None
        res['values']['world_after'] = [world0, envs_world]
        save()

    # ================================================================== renders
    if WHAT in ('all', 'renders'):
        sc = bpy.context.scene
        r = sc.render
        r.resolution_percentage = PCT
        r.image_settings.file_format = 'PNG'
        start = F._start(sc)
        got = {}
        for k in RENDER:
            try:
                defaults.apply(k, sc)
                sc.eevee.taa_render_samples = 16
                sc.frame_set(start + 480)
                p = os.path.join(OUT, 'v39_%s.png' % k)
                r.filepath = p
                t0 = time.time()
                bpy.ops.render.render(write_still=True)
                im = bpy.data.images.load(p, check_existing=False)
                px = np.empty(im.size[0] * im.size[1] * 4, np.float32)
                im.pixels.foreach_get(px)
                bpy.data.images.remove(im)
                lum = px.reshape(-1, 4)[:, :3] @ np.array([0.2126, 0.7152, 0.0722], np.float32)
                got[k] = (round(float(lum.mean()), 3), round(float((lum > 0.05).mean()), 3),
                          round(time.time() - t0, 2))
            except Exception:
                res['errors'].append((k, traceback.format_exc()))
                got[k] = None
        res['values']['renders'] = got
        check('six render lit, in their own colours (mean, share lit, s): %s' % got,
              all(g is not None and g[0] > 0.02 and g[1] > 0.05 for g in got.values()))
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
save()
n_ok = sum(1 for v in res['checks'].values() if v)
log('DONE %d/%d errors %d' % (n_ok, len(res['checks']), len(res['errors'])))
