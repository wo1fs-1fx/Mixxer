"""Background test for Kinetic in Mixxer and its Sync to the Music: the bundled Kinetic registers (its panel and
operators), never changes a song's frame range, Ball Action on a logo driven by the kicks (no keys, drivers), a
visualizer as live balls, lights / beacons / strobe beacons / glow / Material FX on the music, the timing buttons.
Renders a few stills.

Blender -b --factory-startup --python bl_kinetic.py -- <src> <analysis_dir> <out_dir> [render_pct]
"""
import json
import math
import os
import shutil
import sys
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
PCT = int(argv[3]) if len(argv) > 3 else 20
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files'))
res = {'errors': [], 'checks': {}}


def log(*a):
    print('MXKIN', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def drivers_of(idb):
    ad = getattr(idb, 'animation_data', None)
    return list(ad.drivers) if ad is not None else []


def ev_coords(o):
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg)
    me = ev.to_mesh()
    co = np.empty(3 * len(me.vertices), np.float32)
    me.vertices.foreach_get('co', co)
    n = len(me.vertices)
    ev.to_mesh_clear()
    return co.reshape(-1, 3), n


def select_only(objs):
    vl = bpy.context.view_layer
    vl.update()
    for o in bpy.context.scene.objects:
        try:
            o.select_set(False)
        except Exception:
            pass
    for o in objs:
        o.select_set(True)
    vl.objects.active = objs[0] if objs else None


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, kinsync, transport
    from mixxer.viz import balls, groups, layers, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    layers.apply_look('RIBBONS')
    fr0 = (sc.frame_start, sc.frame_end)
    check('the bundled Kinetic is registered with its panel and the music sync on top',
          hasattr(bpy.types, 'KIN_PT_main') and hasattr(sc, 'kinetic') and hasattr(bpy.types, 'KIN_PT_mx_music') and
          hasattr(sc, 'mixxer_kin'))
    from mixxer.kinetic import ui as KUI
    check('Kinetic\'s Preview (it would replace the song\'s render settings) stays out of a song',
          not KUI.KIN_PT_preview.poll(bpy.context))
    # a logo to play with
    cu = bpy.data.curves.new('MX_TestLogo', 'FONT')
    cu.body = 'MIXXER'
    cu.extrude = 0.08
    cu.size = 1.6
    cu.align_x = 'CENTER'
    logo = bpy.data.objects.new('MX_TestLogo', cu)
    sc.collection.objects.link(logo)
    logo.location = (0.0, -2.0, 0.6)
    logo.rotation_euler = (math.radians(90), 0.0, 0.0)
    m = bpy.data.materials.new('MX_TestLogoMat')
    m.use_nodes = True
    cu.materials.append(m)
    select_only([logo])
    ks = sc.kinetic
    ks.whole_collection = False
    # frame range: Kinetic effects never change the song's
    ks.start, ks.duration = 1, 90
    ks.motion = 'PULSE'
    bpy.ops.kinetic.motion()
    check('a Kinetic motion keeps the song\'s frame range', (sc.frame_start, sc.frame_end) == fr0,
          (sc.frame_start, sc.frame_end), fr0)
    # timing buttons
    secs = bake.song_cached(sc)['sections']
    mid = 0.5 * (secs[2]['start'] + secs[2]['end'])
    sc.frame_set(transport.frame_at(sc, mid))
    bpy.ops.mixxer.kin_timing(which='SECTION')
    f0s = transport.frame_at(sc, secs[2]['start'])
    check('Timing: This Section sets Kinetic\'s Start and Frames from the arrangement', ks.start == f0s and
          ks.duration == transport.frame_at(sc, secs[2]['end']) - f0s, ks.start, ks.duration)
    # ------------------------------------------------------------------ Ball Action on the kicks
    ms = sc.mixxer_kin
    ms.channel, ms.amount, ms.rest, ms.clock = 'kick', 1.0, 0.0, 'BEAT'
    ks.ball_mode, ks.ball_spacing = 'BURST', 0.05
    select_only([logo])
    r = bpy.ops.mixxer.kin_ball()
    proxy = next((o for o in sc.objects if o.get('kin_ball_mode') == 'BURST'), None)
    dv = drivers_of(proxy) if proxy else []
    ad = proxy.animation_data if proxy else None
    keyed = [fc for fc in (bake._fcurves(proxy) if ad and ad.action else [])] if proxy else []
    check('Ball Action on the music: the logo as balls, its motion on drivers (no keys)', proxy is not None and
          len(dv) >= 1 and not [fc for fc in keyed if 'KIN_BallAction' in fc.data_path], len(dv), len(keyed))
    ac = bpy.data.objects['AUDIO_CTRL']
    ch = bpy.data.objects['MX_DATA_Chan'].data.attributes['ch_kick']
    kv = np.empty(len(ch.data), np.float32)
    ch.data.foreach_get('value', kv)
    sf = transport.start_frame(sc)
    kf = sf + int(np.argmax(kv))                      # the strongest kick
    quiet = sf + int(np.flatnonzero(kv < 0.005)[10]) if np.any(kv < 0.005) else sc.frame_start
    log('kick frame', kf, 'value', float(kv.max()), 'quiet frame', quiet)
    sc.frame_set(quiet)
    c_q, n_q = ev_coords(proxy)
    sc.frame_set(kf)
    c_k, n_k = ev_coords(proxy)
    spread_q = float(np.linalg.norm(c_q - c_q.mean(0), axis=1).mean()) if n_q else 0.0
    spread_k = float(np.linalg.norm(c_k - c_k.mean(0), axis=1).mean()) if n_k else 0.0
    check('... the balls burst out on a kick and sit together in a quiet bar (spread %.2f -> %.2f m)' % (spread_q,
                                                                                                        spread_k),
          n_k > 100 and spread_k > spread_q * 1.15, n_q, n_k)
    # ------------------------------------------------------------------ visualizer balls
    lay = layers.layer_objects()[0]
    sc.mixxer.active_layer = 0
    ms.balls_motion, ms.channel = 'SCATTER', 'kick'
    bpy.ops.mixxer.kin_viz_balls(active=True)
    bm = balls.balls_mod(lay)
    sc.frame_set(kf)
    dg = bpy.context.evaluated_depsgraph_get()
    ev = lay.evaluated_get(dg)
    me = ev.to_mesh()
    nv = len(me.vertices)
    has_env = me.attributes.get('mx_ball_env') is not None
    has_val = me.attributes.get('mx_val') is not None
    ev.to_mesh_clear()
    check('a visualizer as live balls: MX Balls after its own modifier, the balls carry its colours', bm is not None
          and lay.modifiers[-1] == bm and nv > 1000 and has_env and has_val, nv, has_env, has_val)
    bpy.ops.mixxer.kin_viz_balls(active=True, off=True)
    check('... and back to the visualizer', balls.balls_mod(lay) is None)
    # ------------------------------------------------------------------ lights
    ld = bpy.data.lights.new('MX_TestPoint', 'POINT')
    ld.energy = 800.0
    L = bpy.data.objects.new('MX_TestPoint', ld)
    sc.collection.objects.link(L)
    L.location = (2.0, -3.0, 3.0)
    select_only([L])
    ms.light_fx, ms.channel, ms.amount, ms.rest = 'PULSE', 'kick', 1.0, 0.15
    bpy.ops.mixxer.kin_lights()
    sc.frame_set(quiet)
    e_q = ld.energy
    sc.frame_set(kf)
    e_k = ld.energy
    check('a light pulsing with the kicks (dim at rest, full on a hit)', e_k > 3.0 * e_q > 0, round(e_q, 1),
          round(e_k, 1))
    # beacon on the beat
    sc.cursor.location = (4.0, 2.0, 0.0)
    ms.beats_per_turn = 4.0
    select_only([])
    bpy.ops.mixxer.kin_beacon()
    holder = next(o for o in sc.objects if o.name.startswith('KIN_Beacon') and o.name.endswith('_Spin'))
    bt, b0 = transport.beat_times(sc)
    fb = [transport.start_frame(sc) + float(t) * transport.fps(sc) for t in bt]
    ia = b0 + 16
    sc.frame_set(int(round(fb[ia])))
    ba = ac['beat']
    za = holder.rotation_euler.z
    sc.frame_set(int(round(fb[ia + 1])))
    bb = ac['beat']
    zb = holder.rotation_euler.z
    turn = math.degrees(zb - za)
    want = 360.0 * (bb - ba) / 4.0
    check('a rotating beacon on the beat: a quarter turn a beat at 4 beats a turn (%.1f deg)' % turn,
          abs(turn - want) < 1.0, round(want, 1))
    bpy.ops.mixxer.kin_beacon(strobe=True)
    sb = next(o for o in sc.objects if o.type == 'LIGHT' and o.get('mx_music_light') == 'STROBE_BEACON')
    sc.frame_set(kf)
    on = sb.data.energy
    sc.frame_set(quiet)
    off = sb.data.energy
    check('a strobe beacon firing on the kicks', on > 100 and off == 0.0, on, off)
    # glow shell
    logo.hide_render = logo.hide_viewport = False
    select_only([logo])
    bpy.ops.mixxer.kin_glow()
    sh = next((o for o in sc.objects if o.name.startswith('KIN_GlowShell')), None)
    check('a glow shell glowing with the channel', sh is not None and sh.get('mx_music') and
          sh.data.materials[0].node_tree.animation_data is not None and
          len(sh.data.materials[0].node_tree.animation_data.drivers) >= 1)
    # material FX on the bars
    ks.effect = 'hologram'
    select_only([logo])
    bpy.ops.kinetic.fx_apply()
    ms.fx_drive = 'BAR'
    bpy.ops.mixxer.kin_fx()
    kc = bpy.data.objects.get('KFX_Control')
    t35 = transport.time_at_bar(sc, 3.5)
    sc.frame_set(transport.frame_at(sc, t35))
    check('Material FX once a bar: halfway through the bar, halfway through the effect',
          kc is not None and abs(kc['progress'] - 0.5) < 0.08, round(kc['progress'], 3) if kc else None)
    check('none of it changed the song\'s frame range', (sc.frame_start, sc.frame_end) == fr0)
    # stills
    sc.render.resolution_percentage = PCT
    sc.render.image_settings.file_format = 'PNG'
    sc.eevee.taa_render_samples = 8
    sc.camera = bpy.data.objects['CAM_Mixxer']
    balls.set_balls(lay, True, motion='Scatter', react='Kick')
    for tag, f in (('quiet', quiet), ('kick', kf)):
        sc.frame_set(f)
        sc.render.filepath = os.path.join(OUT, 'kin_%s.png' % tag)
        bpy.ops.render.render(write_still=True)
    check('stills rendered', all(os.path.exists(os.path.join(OUT, 'kin_%s.png' % t)) for t in ('quiet', 'kick')))
except Exception:
    tb = traceback.format_exc()
    log('ERROR', tb)
    res['errors'].append(tb)
json.dump(res, open(os.path.join(OUT, 'result.json'), 'w'), indent=1)
ok = sum(res['checks'].values())
log('RESULT %d/%d checks, %d errors' % (ok, len(res['checks']), len(res['errors'])))
