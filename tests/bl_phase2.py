"""Background test for tonight's camera and Phase 2 work in Blender (no models run here; their jobs are tested on
the Mac with tool_phase2_eval.py):

  Fit Shots to the Look   the band clamp itself (synthetic camera keys: up, down, a camera right above, distance,
                          aim), the reach cap for a camera turned down from far above, the headroom under the set,
                          then real shots on a song: a top-down push and a ground skim on a flat Look kept inside
                          its band (and as reviewed with the switch off), a scene that had section cameras before
                          keeping its framing (the switch off), a new set measured again
  Optional Models         the registry (nothing installed in an empty runtime, where things go)
  Suggest Look            a song's report read from its folder, prompts changed -> Score Again, a suggestion
                          applied (Look, set, accent) and only then, the panels drawn into a strict mock layout
  Bass Notes              the job on the song's real bass stem through the job runner (Mixxer's own tracker, and
                          Basic Pitch when the runtime has it), bass_note / bass_pitch on AUDIO_CTRL and MX_DATA_Chan
                          matching the notes, the switch (Basic Pitch / own), Remove (exactly as before) and on
                          again, a re-bake keeping them, the menus (React To, Kinetic, the Bass strip), the panel

Blender -b --factory-startup --python bl_phase2.py -- <src> <analysis_dir> <out_dir>
"""
import json
import math
import os
import shutil
import sys
import tempfile
import traceback
import types

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Quaternion, Vector  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', '_shots', '_camstrip',
                                                        'clap*', 'feel.json', 'feel.npz', 'notes.json', 'job_*',
                                                        'status_*', 'log_*'))
res = {'errors': [], 'checks': {}}


def log(*a):
    print('MXP2', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def look_at(eye, target):
    d = (Vector(target) - Vector(eye)).normalized()
    return d.to_track_quat('-Z', 'Y')


def elev(p, c):
    v = np.asarray(p) - np.asarray(c)
    return math.degrees(math.atan2(v[2], math.hypot(v[0], v[1])))


class _Op:
    def __init__(self, idname):
        mod, name = idname.split('.')
        rna = getattr(getattr(bpy.ops, mod), name).get_rna_type()
        object.__setattr__(self, 'idname', idname)
        object.__setattr__(self, 'rna', rna)
        object.__setattr__(self, 'vals', {})

    def __setattr__(self, k, v):
        if k not in self.rna.properties:
            raise AttributeError('%s has no property %r' % (self.idname, k))
        self.vals[k] = v


class _L:
    def __init__(self):
        self.items = []

    def _sub(self, *a, **k):
        return self
    row = column = box = split = grid_flow = column_flow = _sub

    def label(self, text='', **k):
        self.items.append(('label', text))

    def operator(self, idname, text='', **k):
        op = _Op(idname)
        self.items.append(('op', idname, text, op))
        return op

    def prop(self, data, name, **k):
        if not (hasattr(data, name) or (hasattr(data, 'bl_rna') and name in data.bl_rna.properties)):
            raise AttributeError('no property %s' % name)
        self.items.append(('prop', name))

    def separator(self, **k):
        pass

    def menu(self, *a, **k):
        pass

    def popover(self, *a, **k):
        pass

    def __getattr__(self, name):                 # any other layout call: accepted, returns the layout
        if name.startswith('_'):
            raise AttributeError(name)
        return lambda *a, **k: self

    def texts(self):
        return [x[1] for x in self.items if x[0] == 'label'] + [x[2] for x in self.items if x[0] == 'op']

    def ops(self, idname=None):
        return [x for x in self.items if x[0] == 'op' and (idname is None or x[1] == idname)]


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, paths, sectioncams as SCM, suggest, transport
    from mixxer.sep import extras
    from mixxer.viz import envs, groups, layers, scene as stage
    # ================================================================== the band clamp on synthetic keys
    base, size = Vector((0.0, 0.0, -1.6)), (10.0, 10.0, 2.0)
    c = np.array([0.0, 0.0, -1.6 + 0.45 * 2.0])
    rows = []
    for el in (-5.0, 2.0, 12.0, 30.0, 44.0, 60.0, 80.0):
        d = 18.0
        p = c + d * np.array([0.0, -math.cos(math.radians(el)), math.sin(math.radians(el))])
        q = look_at(p, c)
        rows.append(list(p) + [q.w, q.x, q.y, q.z, 35.0, 10.0, 0.0, 0.0, d, 2.8])
    rows.append(list(c + np.array([0.0, 0.0, 30.0])) + list(look_at(c + np.array([0, 0, 30.0]) + 1e-9, c)) +
                [35.0, 10.0, 0.0, 0.0, 30.0, 2.8])
    out = SCM._fit_rows(rows, base, size, (12.0, 45.0), 0.0, heading=math.radians(-90.0), reach=18.0)
    els = [elev(r[0:3], c) for r in out]
    check('Fit: every camera ends up in the Look\'s band (12-45 degrees), softly', all(11.0 <= e <= 46.0 for e in els),
          [round(e, 1) for e in els])
    inside = [i for i, el in enumerate((-5.0, 2.0, 12.0, 30.0, 44.0, 60.0, 80.0)) if el == 30.0]
    check('... a camera well inside the band is left as it was (within 0.05 degrees, 1 cm)',
          abs(els[inside[0]] - 30.0) < 0.05 and np.allclose(out[inside[0]][:3], rows[inside[0]][:3], atol=0.01),
          round(els[inside[0]], 3))
    dists = [float(np.linalg.norm(np.asarray(r[0:3]) - c)) for r in out[:5]]
    check('... turned round the subject: the distance stays', all(abs(d - 18.0) < 1e-3 for d in dists),
          [round(d, 5) for d in dists])
    aims = []
    for r in out:
        q = Quaternion(r[3:7])
        f = np.array(q @ Vector((0.0, 0.0, -1.0)))
        to_c = (c - np.asarray(r[0:3])) / np.linalg.norm(c - np.asarray(r[0:3]))
        aims.append(math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(f, to_c)))))))
    check('... and still looking at the subject', max(aims) < 0.5, [round(a, 2) for a in aims])
    top = out[-1]
    check('... a camera right above tips toward the front (-Y here) and comes in to the Look\'s own reach, its '
          'lens wider to keep the framing', top[1] < -1.0 and abs(float(np.linalg.norm(np.asarray(top[0:3]) - c)) -
                                                                  1.15 * 18.0) < 1e-6 and top[7] < 35.0 and
          abs(top[7] - 35.0 * 1.15 * 18.0 / 30.0) < 1e-6, [round(v, 2) for v in top[0:3]], round(top[7], 2))
    hr = SCM._fit_rows([rows[6]], base, size, (-90.0, 90.0), 2.0)[0]
    check('Headroom: a camera above the set\'s lowest thing comes down along its view (lens wider, focus closer)',
          hr[2] <= 2.0 - SCM.HEAD_GAP + 1e-6 and hr[7] < 35.0 and hr[11] < rows[6][11], round(hr[2], 2),
          round(hr[7], 2))
    same = SCM._fit_rows(rows, base, size, (-90.0, 90.0), 0.0)
    check('... and with no band and nothing overhead, nothing changes', np.allclose(same, np.asarray(rows)))
    check('The bands: every Look has one, inside -90..90', set(layers.CAM_BAND) == set(layers.LOOKS) and
          all(-90 <= a < b <= 90 for a, b in layers.CAM_BAND.values()), sorted(set(layers.LOOKS) ^ set(layers.CAM_BAND)))
    # ================================================================== real shots on a song
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    sc.mixxer.cache_dir = os.path.join(OUT, 'shotcache')
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    envs.apply_env('MONOLITH')
    layers.apply_look('RIBBONS')
    secs = SCM.song_sections(sc)
    st = sc.mixxer_shots
    SCM.sync(sc)
    check('a new scene: Fit Shots to the Look is on (nothing stored yet, no section cameras before)',
          'fit_look' not in st.keys())
    i_top = max(range(len(secs)), key=lambda i: secs[i]['end'] - secs[i]['start'])
    i_low = next(i for i in range(len(secs)) if i != i_top)
    spans_ = SCM._section_spans(sc)
    SCM._GUARD['on'] = True
    st.blocks.clear()
    SCM._GUARD['on'] = False
    for i in (i_top, i_low):                      # a camera on each of two sections' bars
        SCM.add_block(sc, spans_[i][1], spans_[i][2], dict(shot='O5' if i == i_top else 'A6', lap_auto=True),
                      select_it=False)
    n = SCM.apply(sc, wait=True)
    check('... after keying it is stored on', 'fit_look' in st.keys() and st.fit_look and n == 2, n)
    base, heading, size = SCM.subject(sc)
    cc = (base.x, base.y, base.z + 0.45 * size[2])
    lo, hi = SCM.look_band(sc, size)

    def sample(i):
        f0, f1 = transport.frame_at(sc, secs[i]['start']) + 2, transport.frame_at(sc, secs[i]['end']) - 2
        out = []
        for f in np.linspace(f0, f1, 24).astype(int):
            sc.frame_set(int(f))
            cam = sc.camera
            out.append(elev(cam.matrix_world.translation, cc) if cam is not None and cam.name == SCM.CAM else None)
        return [e for e in out if e is not None]
    e_top, e_low = sample(i_top), sample(i_low)
    check('RIBBONS (band %d-%d): the top-down push stays at or under the band\'s top' % (lo, hi),
          e_top and max(e_top) <= hi + 1.0, [round(e, 1) for e in e_top[:8]])
    check('... the ground skim stays at or over the band\'s bottom', e_low and min(e_low) >= lo - 1.0,
          [round(e, 1) for e in e_low[:8]])
    st.fit_look = False                                   # (its update keys the shots again, as reviewed)
    e_top0, e_low0 = sample(i_top), sample(i_low)
    check('Fit off: the shots exactly as reviewed (the top-down push from above, the skim at the floor)',
          max(e_top0) > hi + 10.0 and min(e_low0) < lo - 3.0, round(max(e_top0), 1), round(min(e_low0), 1))
    # a scene that had section cameras before this build: the switch reads off, its framing stays
    st.property_unset('fit_look')
    check('... (the switch unset, as in a file from before)', 'fit_look' not in st.keys())
    SCM.apply(sc, wait=True)
    check('a scene that had section cameras before keeps its framing: the switch comes up off',
          'fit_look' in st.keys() and not st.fit_look)
    st.fit_look = True
    # a set with lamp heads over the stage: measured again
    head0 = st.box_head
    bpy.ops.mixxer.apply_env(env='TUBES')
    check('a new set is measured again (Tube Graveyard: nothing over the stage, an open sky)', st.box_head == 0.0,
          round(head0, 2), round(st.box_head, 2))
    import bmesh
    me = bpy.data.meshes.new('MX_Env_TestBeam')
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bm.to_mesh(me)
    bm.free()
    beam = bpy.data.objects.new('MX_Env_TestBeam', me)
    envs._link(beam)
    beam.location, beam.scale = (0.0, 0.0, 6.5), (9.0, 9.0, 0.3)
    SCM.after_env(sc)
    check('... and a set piece hanging over the stage lowers their ceiling', st.box_head > 0.0, round(st.box_head, 2))
    bpy.ops.mixxer.apply_env(env='TUBES')
    d = _L()
    from mixxer import shots_ui
    shots_ui.draw_settings(d, types.SimpleNamespace(scene=sc))
    check('the Section Cameras settings show the switch and what it does', ('prop', 'fit_look') in d.items and
          any('seen from' in t.lower() for t in d.texts()), [t for t in d.texts() if 'seen' in t.lower()])
    # ================================================================== Looks that face one way
    S = 50.0
    fa = [math.degrees(SCM._fold_azimuth(math.radians(a), S)) for a in range(-180, 181, 5)]
    check('Facing Looks: the angle round the front unchanged up to half the sector, eased beyond, never past it',
          all(abs(SCM._fold_azimuth(math.radians(a), S) - math.radians(a)) < 1e-12 for a in range(-25, 26)) and
          max(abs(x) for x in fa) < S and all(fa[i] <= fa[i + 1] + 1e-9 for i in range(18, 36)),
          [round(x, 1) for x in fa[36:55:3]])
    check('... a camera behind comes back round the front, mirrored (150 -> as 30), continuous at the side',
          abs(SCM._fold_azimuth(math.radians(150.0), S) - SCM._fold_azimuth(math.radians(30.0), S)) < 1e-12 and
          abs(SCM._fold_azimuth(math.radians(90.001), S) - SCM._fold_azimuth(math.radians(89.999), S)) < 1e-4)
    base0, size0 = Vector((0.0, 0.0, -1.6)), (10.0, 10.0, 2.0)
    c0 = np.array([0.0, 0.0, -1.6 + 0.45 * 2.0])
    hd0 = math.radians(-90.0)                                # the front: toward -Y
    ring = []
    for az in range(0, 360, 15):
        p = c0 + 15.0 * np.array([math.cos(hd0 + math.radians(az)) * math.cos(math.radians(20.0)),
                                  math.sin(hd0 + math.radians(az)) * math.cos(math.radians(20.0)),
                                  math.sin(math.radians(20.0))])
        q = look_at(p, c0)
        ring.append(list(p) + [q.w, q.x, q.y, q.z, 35.0, 10.0, 0.0, 0.0, 15.0, 2.8])
    out2 = SCM._fit_rows(ring, base0, size0, (-90.0, 90.0), 0.0, heading=hd0, sector=S)
    azs = []
    for r_ in out2:
        v_ = np.asarray(r_[0:3]) - c0
        azs.append(math.degrees(math.atan2(-math.sin(hd0) * v_[0] + math.cos(hd0) * v_[1],
                                           math.cos(hd0) * v_[0] + math.sin(hd0) * v_[1])))
    aims2 = []
    for r_ in out2:
        f_ = np.array(Quaternion(r_[3:7]) @ Vector((0.0, 0.0, -1.0)))
        t_ = (c0 - np.asarray(r_[0:3])) / np.linalg.norm(c0 - np.asarray(r_[0:3]))
        aims2.append(math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(f_, t_)))))))
    check('... a ring of cameras all round a facing Look: every one within 50 degrees of its front, the same height, '
          'distance and aim', max(abs(a) for a in azs) < S and
          all(abs(elev(r_[0:3], c0) - 20.0) < 1e-3 for r_ in out2) and
          all(abs(float(np.linalg.norm(np.asarray(r_[0:3]) - c0)) - 15.0) < 1e-3 for r_ in out2) and max(aims2) < 0.5,
          [round(a) for a in azs[:13]])
    i_orb = i_top
    layers.apply_look('WALL')
    SCM._GUARD['on'] = True
    st.blocks.clear()
    SCM._GUARD['on'] = False
    SCM.add_block(sc, spans_[i_orb][1], spans_[i_orb][2], dict(shot='O1', lap_auto=True), select_it=False)
    SCM.apply(sc, wait=True)
    base, heading, size = SCM.subject(sc)
    cc = np.array((base.x, base.y, base.z + 0.45 * size[2]))

    def azimuths(i):
        f0, f1 = transport.frame_at(sc, secs[i]['start']) + 2, transport.frame_at(sc, secs[i]['end']) - 2
        out = []
        for f in np.linspace(f0, f1, 48).astype(int):
            sc.frame_set(int(f))
            cam = sc.camera
            if cam is None or cam.name != SCM.CAM:
                continue
            v_ = np.array(cam.matrix_world.translation) - cc
            out.append(math.degrees(math.atan2(-math.sin(heading) * v_[0] + math.cos(heading) * v_[1],
                                               math.cos(heading) * v_[0] + math.sin(heading) * v_[1])))
        return out
    a_on = azimuths(i_orb)
    sec_w = SCM.look_sector(sc)
    check('Waveform Wall (within %d degrees): the turntable sways in front of it instead of going round behind' %
          sec_w, a_on and sec_w == 50.0 and max(abs(a) for a in a_on) < sec_w + 0.5 and max(a_on) - min(a_on) > 40.0,
          round(min(a_on or [0]), 1), round(max(a_on or [0]), 1))
    st.fit_look = False
    a_off = azimuths(i_orb)
    check('... Fit off: the turntable goes all the way round, as reviewed', max(abs(a) for a in a_off) > 150.0,
          round(min(a_off), 1), round(max(a_off), 1))
    st.fit_look = True
    d = _L()
    shots_ui.draw_settings(d, types.SimpleNamespace(scene=sc))
    check('... and the settings line says so', any('within 50° of its front' in t for t in d.texts()),
          [t for t in d.texts() if 'front' in t])
    layers.apply_look('RIBBONS')
    # ================================================================== the optional models
    rt = tempfile.mkdtemp()
    check('Optional Models: nothing installed in an empty runtime; each in its own folder',
          not extras.installed(rt, 'basic_pitch') and not extras.installed(rt, 'clap') and
          extras.site_dir(rt, 'basic_pitch').endswith('site_pitch') and extras.site_dir(rt, 'clap').endswith('site_clap')
          and extras.model_path(rt, 'clap').endswith(os.path.join('models', 'clap_larger_general')))
    check('... CLAP\'s weights pinned to a revision, checked by size and SHA-256',
          all('/resolve/ada0c23' in f['url'] for f in extras.CLAP_FILES) and
          extras.CLAP_FILES[0]['size'] == 776444665 and len(extras.CLAP_FILES[0]['sha256']) == 64)
    check('... every package pinned (==), never compiled (the installer passes --only-binary)',
          all('==' in p for p in extras.PITCH_PACKAGES + extras.CLAP_PACKAGES) and
          "--only-binary', ':all:'" in open(os.path.join(SRC, 'mixxer', 'sep', 'install.py')).read())
    from mixxer import extras_ui
    d = _L()
    extras_ui.draw(d, types.SimpleNamespace(scene=sc))
    # (v55: the note on the two models never installed - 'waiting for your answer' - is off the panel)
    check('the Optional Models panel lists both, with Install buttons when missing (the note on what waits is gone)',
          any('Basic Pitch' in t for t in d.texts()) and any('CLAP' in t for t in d.texts()) and
          not any('waiting for your answer' in t for t in d.texts()), len(d.items))
    # ================================================================== Suggest Look on a report
    sd = sc['mixxer_dir']
    pr = os.path.join(OUT, 'look_prompts.json')
    paths.PROMPTS = pr                                     # (yours: a copy of the bundled ones the first time)
    P = suggest.prompts()
    check('your prompts file is made from the bundled one the first time', os.path.exists(pr) and len(P) >= 20)
    from mixxer.engine import looksuggest as LS
    rep = {'version': 1, 'prompts': LS.prompts_hash(P), 'n_prompts': len(P), 'windows': 30,
           'song': [{'look': 'SPEC_TUNNEL', 'env': 'GRID', 'accent': 'TOXIC', 'prompt': P[6]['text'], 'score': 0.41,
                     'rank': 1, 'also': ''},
                    {'look': 'HALO', 'env': 'LASERS', 'accent': 'SICK', 'prompt': P[7]['text'], 'score': 0.37,
                     'rank': 2, 'also': ''}],
           'scores': [0.1] * len(P), 'sections': [{'start': s['start'], 'end': s['end'], 'label': s['label'],
                                                   'best': P[0]['text'], 'score': 0.3,
                                                   'suggest': [{'look': 'CITY', 'env': 'INDUSTRIAL', 'accent': 'BLOOD',
                                                                'prompt': P[0]['text'], 'score': 0.3, 'rank': 1,
                                                                'also': ''}]} for s in secs]}
    LS.save(os.path.join(sd, 'clap_report.json'), rep)
    look0, env0, pal0 = sc.get('mx_look'), sc.get('mx_env'), sc.mixxer.palette
    r = suggest.report(sc)
    check('a song\'s suggestions are read from its folder, and nothing is applied by itself',
          r and r['song'][0]['look'] == 'SPEC_TUNNEL' and not suggest.stale(sc) and
          (sc.get('mx_look'), sc.get('mx_env'), sc.mixxer.palette) == (look0, env0, pal0))
    d = _L()
    suggest.installed = lambda: True                       # (draw as if CLAP were installed)
    suggest.draw(d, types.SimpleNamespace(scene=sc))
    apply_ops = d.ops('mixxer.suggest_apply')
    check('the panel: the suggestions with Apply buttons, Score Again, Edit Prompts',
          len(apply_ops) >= 2 and d.ops('mixxer.suggest_look') and d.ops('mixxer.suggest_prompts') and
          any('Spectrum Tunnel' in t for t in d.texts()), [t for t in d.texts()][:6])
    bpy.ops.mixxer.suggest_apply(index=0, section=-1)
    check('Apply: the suggestion\'s Look, set (a set from before v23: the nearest one now) and accent (only now)',
          sc.get('mx_look') == 'SPEC_TUNNEL' and sc.get('mx_env') == 'BLOCKS' and sc.mixxer.palette == 'TOXIC',
          sc.get('mx_look'), sc.get('mx_env'), sc.mixxer.palette)
    d2 = json.load(open(pr))
    d2['prompts'][0]['text'] = 'something else entirely'
    json.dump(d2, open(pr, 'w'))
    check('editing the prompts asks to Score Again', suggest.stale(sc))
    # ================================================================== Bass Notes
    import time
    from mixxer import jobs, kinsync, logicui, songnotes
    from mixxer.engine import bassnotes as BN
    check('Bass Notes: nothing until you ask (no notes, no channels, no state)', songnotes.load(sd) is None and
          'bass_note' not in bpy.data.objects['AUDIO_CTRL'].keys() and not songnotes.state(sc))
    def chan_attr(k):
        me_ = bpy.data.objects['MX_DATA_Chan'].data
        a_ = me_.attributes.get('ch_' + k)
        if a_ is None:
            return None
        v_ = np.empty(len(me_.vertices), np.float32)
        a_.data.foreach_get('value', v_)
        return v_
    before = {k: chan_attr(k) for k in ('kick', 'bass', 'bass_hit', 'intensity')}
    have_bp = songnotes.installed()
    t0 = time.time()
    songnotes.run(sc)
    while jobs.JOBS and time.time() - t0 < 600:
        time.sleep(0.3)
        jobs._poll()
    rn = songnotes.load(sd) or {}
    srcs = rn.get('sources') or {}
    log('bass notes', round(time.time() - t0, 1), 's', {k: (v['summary'], v['seconds']) for k, v in srcs.items()},
        rn.get('basic_pitch_skipped'), sc.mixxer.status, sc.mixxer.error)
    check('the job: Mixxer\'s own notes always%s, kept with the song (notes.json)' % (
          ' and Basic Pitch\'s (installed here)' if have_bp else ' (Basic Pitch not installed here: skipped, why '
          'said)'), 'own' in srcs and srcs['own']['summary']['count'] > 20 and
          (('basic_pitch' in srcs and srcs['basic_pitch']['summary']['count'] > 20) if have_bp else
           ('basic_pitch' not in srcs and rn.get('basic_pitch_skipped'))) and not jobs.JOBS,
          {k: v['summary']['count'] for k, v in srcs.items()}, rn.get('basic_pitch_skipped'))
    use = songnotes.pick(rn)
    check('... the channels from Mixxer\'s own notes until you pick Basic Pitch (%s)' % use, use == 'own' and
          rn.get('use') == 'own' and songnotes.on(sc))
    ctrl = bpy.data.objects['AUDIO_CTRL']
    me = bpy.data.objects['MX_DATA_Chan'].data
    n = len(me.vertices)
    start = int(ctrl['mx_start'])
    attr = {}
    for k in songnotes.CHANNELS:
        a = me.attributes.get('ch_' + k)
        v = np.empty(n, np.float32)
        if a is not None:
            a.data.foreach_get('value', v)
        attr[k] = v if a is not None else None
    want, rng = songnotes.values(rn, use, n, int(sc.render.fps))
    check('bass_note and bass_pitch on MX_DATA_Chan, exactly the channels of the notes', all(
        attr[k] is not None and np.allclose(attr[k], want[k], atol=1e-6) for k in songnotes.CHANNELS))
    notes = [tuple(q) for q in srcs[use]['notes']]
    fps = int(sc.render.fps)
    mid = notes[len(notes) // 2]
    f_on = start + int(math.floor(mid[0] * fps + 1e-6))
    sc.frame_set(f_on)
    lo, hi = rng
    exp_pitch = min(1.0, max(0.0, (mid[2] - lo) / (hi - lo)))
    top = max(q[3] for q in notes)
    check('... and keyed on AUDIO_CTRL: on a note\'s first frame bass_note is its loudness, bass_pitch its place in '
          'the range', abs(float(ctrl['bass_note']) - max((mid[3] / top) ** 0.5, float(want['bass_note'][f_on - start])))
          < 1e-3 and abs(float(ctrl['bass_pitch']) - exp_pitch) < 1e-3,
          round(float(ctrl['bass_note']), 3), round(float(ctrl['bass_pitch']), 3), round(exp_pitch, 3),
          BN.note_name(mid[2]))
    check('... the other channels untouched', all((v is None and chan_attr(k) is None) or
                                                   (v is not None and np.array_equal(chan_attr(k), v))
                                                   for k, v in before.items()), [k for k, v in before.items()
                                                                                if v is not None])
    rc = [c for _, c in groups.REACT_CHANNELS]
    check('the menus: React To (visualizers), Kinetic, the Mixer\'s Bass strip', 'ch_bass_note' in rc and
          'ch_bass_pitch' in rc and {'bass_note', 'bass_pitch'} <= {c[0] for c in kinsync.CHANNELS} and
          {'bass_note', 'bass_pitch'} <= set(logicui.channels_of(sc, 'bass')), logicui.channels_of(sc, 'bass'))
    if 'own' in srcs and 'basic_pitch' in srcs:
        r = bpy.ops.mixxer.bass_notes_use(use='basic_pitch')
        v = np.empty(n, np.float32)
        me = bpy.data.objects['MX_DATA_Chan'].data
        me.attributes['ch_bass_note'].data.foreach_get('value', v)
        w2, _r2 = songnotes.values(songnotes.load(sd), 'basic_pitch', n, fps)
        check('the switch: Basic Pitch\'s notes make the channels instead (and the song keeps the choice)',
              r == {'FINISHED'} and np.allclose(v, w2['bass_note'], atol=1e-6) and
              songnotes.load(sd)['use'] == 'basic_pitch' and songnotes.state(sc)['use'] == 'basic_pitch' and
              not np.allclose(v, want['bass_note'], atol=1e-3))
        bpy.ops.mixxer.bass_notes_use(use='own')
    else:
        check('the switch: only Mixxer\'s own notes here, the other way says it has none',
              bpy.ops.mixxer.bass_notes_use(use='basic_pitch') == {'CANCELLED'})
    d = _L()
    songnotes.draw_panel(d, types.SimpleNamespace(scene=sc))
    check('the panel: Find Again, a line per way found, the switch, Remove',
          d.ops('mixxer.bass_notes_find') and len(d.ops('mixxer.bass_notes_use')) == len(srcs) and
          d.ops('mixxer.bass_notes_remove') and any('notes,' in t for t in d.texts()), d.texts()[:8])
    bpy.ops.mixxer.bass_notes_remove()
    ctrl = bpy.data.objects['AUDIO_CTRL']
    me = bpy.data.objects['MX_DATA_Chan'].data
    fcs = bake._fcurves(ctrl)
    check('Remove: no keys, no attributes, not in the menus or the song (exactly as before), kept off in the file',
          fcs.find('["bass_note"]') is None and fcs.find('["bass_pitch"]') is None and
          me.attributes.get('ch_bass_note') is None and 'bass_note' not in list(ctrl.get('mx_channels', [])) and
          'bass_note' not in (bake.song(sc) or {}).get('channels', {}) and songnotes.load(sd)['on'] is False and
          not songnotes.on(sc) and 'bass_note' not in logicui.channels_of(sc, 'bass'))
    d = _L()
    songnotes.draw_panel(d, types.SimpleNamespace(scene=sc))
    check('... the panel offers them again', d.ops('mixxer.bass_notes_on'))
    info2, _c, _d = bake.bake(sc, sd)
    check('a re-bake with them off: still off', 'bass_note' not in info2['channels'] and
          bpy.data.objects['MX_DATA_Chan'].data.attributes.get('ch_bass_note') is None)
    bpy.ops.mixxer.bass_notes_on()
    von = chan_attr('bass_note')
    won, _r = songnotes.values(songnotes.load(sd), songnotes.pick(songnotes.load(sd)), len(von), fps) \
        if von is not None else ({}, None)
    check('on again: back exactly', von is not None and np.allclose(von, won['bass_note'], atol=1e-6) and
          songnotes.on(sc) and 'bass_note' in logicui.channels_of(sc, 'bass'))
    info3, _c, _d = bake.bake(sc, sd)
    me = bpy.data.objects['MX_DATA_Chan'].data
    v = np.empty(len(me.vertices), np.float32)
    me.attributes['ch_bass_note'].data.foreach_get('value', v)
    w3, _r3 = songnotes.values(songnotes.load(sd), songnotes.pick(songnotes.load(sd)), len(v), fps)
    check('a re-bake (a re-analysis of the same stems) keeps them, from the song\'s notes',
          info3['channels'].get('bass_note', {}).get('kind') == 'NOTES' and np.allclose(v, w3['bass_note'], atol=1e-6)
          and 'bass_note' in list(bpy.data.objects['AUDIO_CTRL'].get('mx_song_channels', [])))
    np_ = os.path.join(sd, 'notes.json')
    keep = json.load(open(np_))
    json.dump(dict(keep, stem='htdemucs_6s/other_Bass.wav:1:2'), open(np_, 'w'))      # another split's bass stem
    info4, _c, _d = bake.bake(sc, sd)
    d = _L()
    songnotes.draw_panel(d, types.SimpleNamespace(scene=sc))
    check('notes of another bass stem (a new split, another stem set) are not used: no channels, "find again"',
          'bass_note' not in info4['channels'] and chan_attr('bass_note') is None and songnotes.state(sc).get('stale')
          and any('changed' in t for t in d.texts()) and d.ops('mixxer.bass_notes_find'))
    json.dump(keep, open(np_, 'w'))
    bake.bake(sc, sd)
    check('... and with its own stem back, the notes are back', chan_attr('bass_note') is not None)
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())
with open(os.path.join(OUT, 'result.json'), 'w') as fh:
    json.dump(res, fh, indent=1)
ok = sum(res['checks'].values())
log('RESULT %d/%d checks, %d errors' % (ok, len(res['checks']), len(res['errors'])))
