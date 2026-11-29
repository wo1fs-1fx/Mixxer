"""Background test for v7: the Logo / Spline visualizer, pyro & smoke, orbit presets, the stem roles.

Blender -b --factory-startup --python bl_v7.py -- <src> <analysis_dir> <out_dir>
"""
import json
import math
import os
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Vector  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files'))
res = {'errors': [], 'checks': {}}


def log(*a):
    print('MXV7', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def ev_mesh(o):
    dg = bpy.context.evaluated_depsgraph_get()
    return o.evaluated_get(dg).data


def bbox(o):
    me = ev_mesh(o)
    n = len(me.vertices)
    if not n:
        return None
    co = np.empty(3 * n, np.float32)
    me.vertices.foreach_get('co', co)
    co = co.reshape(-1, 3)
    mw = np.array(o.matrix_world)
    w = co @ mw[:3, :3].T + mw[:3, 3]
    return w.min(0), w.max(0), n


def volumes(o):
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for inst in dg.object_instances:
        if inst.is_instance and inst.parent is not None and inst.parent.original == o and inst.object.type == 'VOLUME':
            v = inst.object.data
            try:
                v.grids.load()
            except Exception:
                pass
            bb = [inst.matrix_world @ Vector(c) for c in inst.object.bound_box]
            out.append({'grids': sorted(g.name for g in v.grids), 'lo': [min(p[i] for p in bb) for i in range(3)],
                        'hi': [max(p[i] for p in bb) for i in range(3)]})
    return out


SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="200" height="100" viewBox="0 0 200 100">
<path d="M10 90 L50 10 L90 90 Z M35 70 L50 40 L65 70 Z" fill="#000"/>
<circle cx="150" cy="50" r="40" fill="#000"/>
</svg>"""

try:
    import mixxer
    mixxer.register()
    from mixxer import bake, logos, orbits, transport
    from mixxer.engine import roles
    from mixxer.viz import envs, groups, layers, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    layers.apply_look('RIBBONS')
    envs.apply_env('VOID')
    sc.eevee.taa_render_samples = 4
    sc.render.resolution_percentage = 25
    z = np.load(os.path.join(AD, 'arrays.npz'))
    kick = z['ch_kick']
    fps = info['fps']
    drop = next((s['start'] for s in info['sections'] if s.get('drop_start')), 40.0)
    f0 = int(drop * fps) + 30
    hits = [i for i in range(f0, f0 + 400) if kick[i] > 0.7 and kick[i - 1] < 0.5]
    fk = hits[0] + 1

    def render(name):
        sc.render.filepath = os.path.join(OUT, name)
        t = time.time()
        bpy.ops.render.render(write_still=True)
        return time.time() - t

    # ------------------------------------------------------------------ Logo / Spline
    check('the new visualizers are in the Add menu', {'SPLINE', 'PYRO'} <= set(layers.STYLES))
    lay = layers.add_layer('SPLINE', 'Logo')
    m = layers.viz_mod(lay)
    sc.frame_set(fk)
    sizes = {}
    for mode in ('Waveform', 'Spectrum', 'Spikes', 'Glow'):
        layers.set_input(m, 'Mode', mode)
        sc.frame_set(fk)
        b = bbox(lay)
        sizes[mode] = (b[2], [round(float(x), 2) for x in b[1] - b[0]]) if b else None
    check('Logo / Spline: typed text works in every mode (Waveform, Spectrum, Spikes, Glow)',
          all(v and v[0] > 500 for v in sizes.values()), sizes)
    w = sizes['Glow'][1]
    check('... fitted to its width and standing up facing the camera', 6.5 < w[0] < 9.0 and w[1] < 1.0 and w[2] > 0.6,
          w)
    layers.set_input(m, 'Mode', 'Waveform')
    sc.frame_set(fk)
    a = np.array([v.co[2] for v in ev_mesh(lay).vertices[:4000]])
    sc.frame_set(fk + 7)
    b_ = np.array([v.co[2] for v in ev_mesh(lay).vertices[:4000]])
    check('... and it moves with the music', float(np.abs(a - b_).max()) > 0.01, round(float(np.abs(a - b_).max()), 3))
    log('render logo text', '%.2fs' % render('v7_logo_text'))
    # an SVG logo
    svg = os.path.join(OUT, 'logo.svg')
    open(svg, 'w').write(SVG)
    n_obj = len(bpy.data.objects)
    sc.mixxer.active_layer = layers.layer_objects().index(lay)
    lay2, lo = logos.import_svg(bpy.context, svg)
    check('Import SVG Logo: one curve of the outlines in the hidden logos collection, on the selected Logo layer',
          lo is not None and len(lo.data.splines) >= 3 and lo.users_collection[0].name == logos.COLL and
          lay2 == lay and layers.get_input(m, 'Curve') == lo and len(bpy.data.objects) == n_obj + 1,
          len(lo.data.splines) if lo else None, [o.name for o in bpy.data.objects if 'Logo' in o.name])
    sc.frame_set(fk)
    b = bbox(lay)
    check('... the visualizer follows the SVG (fitted to 7 m)', b is not None and 6.0 < float(b[1][0] - b[0][0]) < 9.5,
          b and [round(float(x), 2) for x in b[1] - b[0]])
    log('render logo svg', '%.2fs' % render('v7_logo_svg'))
    # a path drawn in the scene, used in place
    bpy.ops.curve.primitive_bezier_circle_add(radius=2.0, location=(3.0, 4.0, 2.0))
    circ = bpy.context.active_object
    bpy.context.view_layer.objects.active = circ
    sc.mixxer.active_layer = layers.layer_objects().index(lay)
    with bpy.context.temp_override(active_object=circ, object=circ):
        r = bpy.ops.mixxer.logo_selected()
    sc.frame_set(fk)
    layers.set_input(m, 'Mode', 'Glow')
    layers.set_input(m, 'Trails', 1)
    sc.frame_set(fk)
    b = bbox(lay)
    ctr = [float(x) for x in (b[0] + b[1]) / 2] if b else [0.0, 0.0, 0.0]
    check('Use Selected: a curve in the scene, followed where it is (in place)', r == {'FINISHED'} and b is not None
          and abs(ctr[0] - 3.0) < 0.3 and abs(ctr[1] - 4.0) < 0.3 and abs(ctr[2] - 2.0) < 0.3,
          r, [round(x, 2) for x in ctr])
    circ.location.x = 5.0
    sc.frame_set(fk)
    b2 = bbox(lay)
    check('... and stays live: move the curve, the visualizer follows', b2 is not None and
          abs(float((b2[0][0] + b2[1][0]) / 2) - 5.0) < 0.3)
    layers.set_input(m, 'Trails', 10)
    lay.hide_render = lay.hide_viewport = True
    # ------------------------------------------------------------------ Pyro & smoke
    py = layers.add_layer('PYRO', 'Pyro')
    pm = layers.viz_mod(py)
    check('Pyro & Smoke: a volume layer with its fire material, at the floor', abs(py.location.z + 1.6) < 1e-4 and
          layers.get_input(pm, 'Material').node_tree.nodes.get('MX Glow') is not None)
    quiet = next((i for i in range(121, len(kick) - 200) if kick[i - 120:i + 1].max() < 0.3), None)
    times = []
    for dt in (1, 3, 8, 16):
        t = time.time()
        sc.frame_set(hits[0] + dt)
        vs = volumes(py)
        times.append(time.time() - t)
        log('pyro +%d' % dt, vs)
    vs = volumes(py)
    check('... a kick fires it: a volume with flame, smoke (density) and CO2 grids', vs and
          vs[0]['grids'] == ['co2', 'density', 'flame'], vs)
    check('... evaluated fast enough to play (a frame in under 0.25 s)', max(times) < 0.25,
          [round(x, 3) for x in times])
    if quiet is not None:
        sc.frame_set(quiet)
        vq = volumes(py)
        check('... nothing where there are no hits for a while', not vq or (vq[0]['hi'][2] - vq[0]['lo'][2]) < 0.01,
              quiet, vq)
    layers.set_input(pm, 'Smoke Time (s)', 0.0)      # the flames alone: where the jets fired just now
    layers.set_input(pm, 'Pattern', 'All')
    sc.frame_set(hits[0] + 3)
    v_all = volumes(py)
    layers.set_input(pm, 'Pattern', 'Chase')
    sc.frame_set(hits[0] + 3)
    v_ch = volumes(py)
    layers.set_input(pm, 'Smoke Time (s)', 2.2)
    wa = v_all[0]['hi'][0] - v_all[0]['lo'][0] if v_all else 0
    wc = v_ch[0]['hi'][0] - v_ch[0]['lo'][0] if v_ch else 0
    check('... Pattern: All fires the whole row, Chase one jet per beat', wa > wc + 2.0, round(wa, 2), round(wc, 2))
    for style in ('Flame Jet', 'Fireball', 'Smoke Jet'):
        layers.set_input(pm, 'Style', style)
        sc.frame_set(hits[0] + 6)
        log('render', style, '%.2fs' % render('v7_pyro_%s' % style.split()[0].lower()))
    layers.set_input(pm, 'Style', 'Flame Jet')
    layers.set_input(pm, 'Trigger', 'Drop')
    layers.set_input(pm, 'Pattern', 'All')
    df = int(drop * fps) + 1 + 6
    sc.frame_set(df)
    vd = volumes(py)
    check('... Trigger Drop: all the jets fire when the drop hits', vd and (vd[0]['hi'][0] - vd[0]['lo'][0]) > 8.0, vd)
    log('render drop', '%.2fs' % render('v7_pyro_drop'))
    layers.set_input(pm, 'Trigger', 'Kick')
    # ------------------------------------------------------------------ orbit presets
    c = orbits.ctrl()
    look = {k: float(c[k]) for k in ('mode', 'orbit_range', 'bars_per_orbit')}
    piv = bpy.data.objects['MX_CamPivot']
    q = transport.bpb(sc)

    def angle_at_beat(beat):
        sc.frame_set(transport.frame_at(sc, transport.time_at_beat(sc, beat)))
        return math.degrees(piv.matrix_world.to_euler().z) % 360.0
    sc.mixxer_orbit.preset = 'L8'
    check('Orbit 360° in 8 bars: a full, steady turn', c['orbit_range'] == 360.0 and c['bars_per_orbit'] == 8.0 and
          int(c['mode']) == 0)
    angs = [angle_at_beat(bar * q) for bar in (16, 18, 20, 22)]
    steps = [((angs[i + 1] - angs[i]) % 360.0) for i in range(3)]
    check('... a quarter turn every 2 bars, on the downbeats', all(abs(s_ - 90.0) < 3.5 for s_ in steps),
          [round(a_, 1) for a_ in angs])
    sc.mixxer_orbit.preset = 'AUTO'
    fc = next((f for f in __import__('mixxer.bake', fromlist=['x'])._fcurves(c) if f.data_path == '["orbit_phase"]'),
              None)
    check('Orbit following the song: the rig on mode 4 with the turn baked per frame', int(c['mode']) == 4 and
          fc is not None and len(fc.keyframe_points) >= int(info['n_frames']) - 1)
    frames, ph = orbits.phase_curve(sc)
    d = np.diff(ph)
    check('... it never stops or turns back, and changes speed smoothly', d.min() > 0 and
          float(np.abs(np.diff(d)).max()) < 0.25 * float(d.max()), round(float(d.min()), 5), round(float(d.max()), 5))
    st0 = transport.start_frame(sc)
    secs = [s for s in info['sections'] if s['end'] > s['start']]
    on_q, on_front = [], []
    for s in secs[1:]:
        f = transport.frame_at(sc, s['start']) - st0
        L = (s['end'] - s['start'])
        # the orbit is planned in bars (the tempo map's): section starts in bars, speeds in turns per bar
        v = float(np.interp(transport.bar_position(sc, s['start']), *orbits.speed_plan(
            orbits._sections(sc), 1, sc.mixxer_orbit.calm_bars, sc.mixxer_orbit.main_bars,
            sc.mixxer_orbit.drop_bars, sc.mixxer_orbit.ramp_beats / float(q), True, x_end=1e4,
            dx=1.0 / (32.0 * q))))
        on_q.append(abs(v * 4 - round(v * 4)) < 0.02)
        if s.get('drop_start'):
            on_front.append(abs(v - round(v)) < 0.02)
    check('... every section starts on a quarter turn, every drop head-on', all(on_q) and all(on_front),
          on_q, on_front)
    beats = np.array([transport.beat_position(sc, (f - st0 + 0.999) / fps) for f in frames])
    sp = np.gradient(ph, beats)

    def bars_per_turn(t):
        i = int(t * fps)
        return 1.0 / (sp[i] * q)
    dmid = [s for s in secs if s.get('drop_start')]
    intro = secs[0]
    bp_drop = bars_per_turn(dmid[0]['start'] + 0.5 * (dmid[0]['end'] - dmid[0]['start'])) if dmid else None
    bp_intro = bars_per_turn(intro['start'] + 0.5 * (intro['end'] - intro['start']))
    check('... fast in the drop (about 4 bars a turn), calm in the intro (about 16)',
          bp_drop and 3.0 < bp_drop < 5.5 and 10.0 < bp_intro < 24.0, round(bp_drop or 0, 2), round(bp_intro, 2))
    sc.frame_set(transport.frame_at(sc, dmid[0]['start']) if dmid else fk)
    want = (math.degrees(2 * math.pi * float(c['orbit_phase'])) + float(c['orbit_offset'])) % 360.0
    got = math.degrees(piv.matrix_world.to_euler().z) % 360.0
    check('... the camera pivot turns by the baked phase', abs(((got - want) + 180.0) % 360.0 - 180.0) < 1.0,
          round(got, 2), round(want, 2))
    sc.mixxer.cam_mode = '1'
    check('... Static still works', int(c['mode']) == 1)
    sc.mixxer.cam_mode = '0'
    check('... and back to Orbit keeps following the song', int(c['mode']) == 4)
    sc.mixxer_orbit.preset = 'LOOK'
    back = {k: float(c[k]) for k in ('mode', 'orbit_range', 'bars_per_orbit')}
    check("The Look's own: back to the Look's swing", back == look, back, look)
    # ------------------------------------------------------------------ stem roles (the Unison files)
    names = ['Porter_Robinson_Unison_Knife_Party.mp3', 'Unison Bass.wav', 'Unison Drums.wav', 'Unison Piano.wav',
             'Unison Synth.wav']
    got = {os.path.basename(i['path']): i['role'] for i in roles.assign_roles(['/x/' + n for n in names])}
    check('Import Stems: the Unison files get their roles from their names', got == {
        names[0]: 'MIX', names[1]: 'BASS', names[2]: 'DRUMS', names[3]: 'KEYS', names[4]: 'SYNTH'}, got)
    check('... Import Song / Import Stems / the roles dialog are registered',
          all(hasattr(bpy.ops.mixxer, n) for n in ('import_song', 'import_stems', 'stem_roles')))
    # ------------------------------------------------------------------ My Looks keep the logo and the pyro
    from mixxer import presets

    def kept():
        lo_ = next((o for o in layers.layer_objects() if o.get('mx_style') == 'SPLINE'), None)
        py_ = next((o for o in layers.layer_objects() if o.get('mx_style') == 'PYRO'), None)
        if lo_ is None or py_ is None:
            return None
        a_, b_ = layers.viz_mod(lo_), layers.viz_mod(py_)
        cu = layers.get_input(a_, 'Curve')
        pm_ = layers.get_input(b_, 'Material')
        return {'curve': cu.name if cu else None, 'in_place': bool(layers.get_input(a_, 'In Place')),
                'mode': layers.get_input(a_, 'Mode'), 'trails': layers.get_input(a_, 'Trails'),
                'trigger': layers.get_input(b_, 'Trigger'), 'style': layers.get_input(b_, 'Style'),
                'fire': [round(float(x), 3) for x in materials.knob(pm_, 'MX Fire').default_value],
                'smoke': round(float(materials.knob(pm_, 'MX Smoke Density').default_value), 3)}

    from mixxer.viz import materials
    pmat = layers.get_input(pm, 'Material')
    materials.knob(pmat, 'MX Fire').default_value = (0.1, 0.4, 1.0, 1.0)       # blue fire
    materials.knob(pmat, 'MX Smoke Density').default_value = 0.8
    want = kept()
    d = presets.capture(sc)
    presets.apply(sc, d)
    got = kept()
    check('My Looks: a saved look brings back the logo (the same curve, in place) and the pyro settings',
          want is not None and got == want and want['curve'] == circ.name, got, want)
    # a new accent colour re-tints the outline, the solid logo and the pyro
    from mixxer import props
    props.apply_palette(bpy.context, 'STEEL')
    lo_ = next((o for o in layers.layer_objects() if o.get('mx_style') == 'SPLINE'), None)
    py_ = next((o for o in layers.layer_objects() if o.get('mx_style') == 'PYRO'), None)
    accs = [tuple(round(float(x), 3) for x in materials.knob(layers.get_input(layers.viz_mod(o_), k), 'MX Accent')
                  .default_value) for o_, k in ((lo_, 'Material'), (lo_, 'Logo Material'), (py_, 'Material'))]
    check('A new accent colour re-tints the logo\'s outline, its solid logo and the pyro', len(set(accs)) == 1, accs)
except Exception:
    tb = traceback.format_exc()
    log('ERROR', tb)
    res['errors'].append(('main', tb))
fails = [k for k, v in res['checks'].items() if not v]
json.dump(res, open(os.path.join(OUT, 'result.json'), 'w'), indent=1, default=str)
log('RESULT', 'PASS' if not fails and not res['errors'] else 'FAIL', fails, len(res['errors']))
