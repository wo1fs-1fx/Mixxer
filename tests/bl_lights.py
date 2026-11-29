"""Background test of the Lights track's lights on a real song (Wraith, 174 BPM: kick, snare, hats, bass, other, vocals;
no Split Drums): the Beat Lights engine bundled (v0.3), a block keying only its own frames with Constant keys a
quarter frame early, energy = level x full power x Light Power (simple drivers only), every big hit at full on its
sound's own frame (start_frame + floor(t x fps)), the house base, two lines sharing the flash cap, a moving camera
(L3's lit panel opposite the camera on each hit, the pivot on the camera's angle), The Camera's Hits on the cuts,
a new bar 1 (the blocks stay on their bars, the hits follow the new grid), a bigger subject (the rigs move and
scale), the cameras' own beat lights untouched, and nothing left behind once every block goes.

Blender -b --factory-startup --python bl_lights.py -- <src> <analysis_dir> <out_dir>
"""
import json
import math
import os
import shutil
import sys
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
os.makedirs(OUT, exist_ok=True)
FAV = os.path.join(OUT, 'favourite_shots.json')
if os.path.exists(FAV):
    os.remove(FAV)
os.environ['MX_FAV_FILE'] = FAV                 # (never the user's own favourites)
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', '_camstrip'))
SHOTCACHE = os.path.join(OUT, 'shotcache')
res = {'errors': [], 'checks': {}}


def log(*a):
    print('MXLIGHTS', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, sectioncams as SCM, transport
    from mixxer.lights import blocks as LB, build, catalog, layout as LY, presets, rigs as RG, song as SG
    from mixxer.viz import groups, layers, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    sc.mixxer.cache_dir = SHOTCACHE
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    layers.apply_look('RIBBONS')
    SCM.sync(sc)
    SCM.fit_subject(sc)
    lt = sc.mixxer_lights
    st = sc.mixxer_shots
    BL = catalog.engine()
    sf, fps = transport.start_frame(sc), transport.fps(sc)
    log('engine', getattr(BL, 'VERSION', None), 'start frame', sf, 'fps', fps, 'subject', SCM.subject(sc))
    check('the Beat Lights engine is bundled (v0.3, the lab\'s copy)', BL is not None and BL.VERSION == '0.3' and
          catalog.template('L10')['name'] == 'Wash Pump')

    def fc(idb, path, index=0):
        return bake._fcurves(idb).find(path, index=index)

    def lev_at(o, f):
        c = fc(o, '["mx_lev"]')
        return float(c.evaluate(float(f))) if c is not None else 0.0

    def frame_of(t):
        return sf + SG.frame_index(t, fps)

    def big(uid):
        return sorted({f for f, k in build.hits_by_block(sc).get(uid, []) if str(k).startswith('big')})

    def L(rig, i=0):
        return bpy.data.objects.get('L_Lights_%s_%02d' % (LY.NAMES[rig], i))

    def add(pid_or_code, b0, b1, line=None, **kw):
        d = presets.fields_for(pid_or_code) or {'code': pid_or_code, 'preset': '', 'trigger': 'OWN'}
        d.update(kw)
        u = LB.add_block(sc, b0, b1, d, line=line)
        build.apply(sc)
        return u

    # ------------------------------------------------------------------ one block: Kick Pump (L10 on the wash)
    u1 = add('D1', 80.0, 88.0)                          # (the second drop: kicks all through)
    it1 = LB.by_uid(sc, u1)[1]
    F0, F1 = SG.block_span(sc, 80.0, 88.0)
    F0, F1 = sf + F0, sf + F1
    wash = L('WASH')
    check('Kick Pump: the wash under the pivot, the ring for the house base, in MX_Lights', wash is not None and
          wash.parent is not None and wash.parent.name == RG.PIVOT and L('RING') is not None and
          RG.collection() is not None and all(o.users_collection[0].name == RG.COLL for o in RG.objects()),
          sorted(o.name for o in RG.objects())[:6])
    c = fc(wash, '["mx_lev"]')
    kp = c.keyframe_points if c is not None else []
    ts = [k.co[0] for k in kp]
    check('the wash keyed with Constant keys, each a quarter frame early', len(kp) > 20 and
          all(k.interpolation == 'CONSTANT' for k in kp) and all(abs((t + 0.25) - round(t + 0.25)) < 1e-4
                                                                for t in ts), len(kp), ts[:4])
    check('...only on the block\'s own frames (dark before and after it)', lev_at(wash, F0 - 1) == 0.0 and
          lev_at(wash, F1) == 0.0 and lev_at(wash, F0) > 0.0 and lev_at(wash, F1 - 1) > 0.0,
          lev_at(wash, F0 - 1), lev_at(wash, F0), lev_at(wash, F1 - 1), lev_at(wash, F1))
    kicks = [frame_of(t) for t, w in bake.channel_hits(sc, 'kick') if F0 <= frame_of(t) < F1]
    hb = big(u1)
    kept = []
    for f in sorted(set(kicks)):                     # the cap, kick by kick: 9 frames after the last one lit
        if not kept or f - kept[-1] >= 9:
            kept.append(f)
    check('every big hit is a kick on its own frame (floor, never late): each kick the cap allows', hb and
          hb == kept, len(hb), len(set(kicks)), hb[:6], kept[:6])
    late = [f for f in hb if not (lev_at(wash, f) >= max(lev_at(wash, g) for g in range(f - 1, f + 4)) - 1e-9 and
                                  lev_at(wash, f) > lev_at(wash, f - 1))]
    check('...each at its brightest on the hit\'s own frame, nothing rising in front of it', not late, late[:5])
    gaps = np.diff(hb)
    check('the flash cap: big hits 9 frames apart or more', len(gaps) and gaps.min() >= 9, gaps.min() if len(
        gaps) else None)
    ring0 = L('RING', 0)
    hb_lev = [lev_at(ring0, f) for f in (F0, (F0 + F1) // 2, F1 - 1)]
    check('the house base: the ring\'s carriers at 24 % through the block (no ring in Wash Pump), dark after it',
          all(abs(v - 0.24) < 1e-4 for v in hb_lev) and lev_at(ring0, F1) == 0.0 and lev_at(L('RING', 1), F0) == 0.0,
          hb_lev)
    # energy = level x full power x Light Power, a simple driver
    f_hit = hb[len(hb) // 2]
    sc.frame_set(f_hit)
    want = float(wash['mx_lev']) * float(wash['mx_E']) * float(sc['mx_lights_power'])
    check('energy = level x full power x Light Power on a hit frame', abs(wash.data.energy - want) < 1e-3 and
          wash.data.energy > 0.0, round(wash.data.energy, 3), round(want, 3))
    lt.power = 2.0
    sc.frame_set(f_hit)
    check('Light Power 2: twice as bright, no re-keying', abs(wash.data.energy - 2.0 * want) < 1e-3,
          round(wash.data.energy, 3))
    lt.power = 1.0
    drv = [d for o in RG.objects() if o.type == 'LIGHT' for d in (o.data.animation_data.drivers
                                                                    if o.data.animation_data else [])]
    check('one simple driver per light (nothing runs at render time)', drv and all(
        d.driver.is_simple_expression for d in drv) and len(drv) == len([o for o in RG.objects() if o.type == 'LIGHT']),
          len(drv))
    E_ring = float(ring0['mx_E'])
    scale = __import__('mixxer.shots.beatlights', fromlist=['x']).scale_of(SCM.subject(sc)[2])
    check('a ring panel at Mixxer\'s own ring power (40 W x scale^2), the wash at its review ratio (1600 / 225 x 1.2)',
          abs(E_ring - 40.0 * scale ** 2) < 1e-6 and abs(float(wash['mx_E']) / E_ring - 1600.0 / 225.0 * 1.2) < 1e-6,
          round(E_ring, 2), round(float(wash['mx_E']), 2))
    check('the ring lights stay out of the fog in front of the lens (volume 0.12, specular 0.5, custom distance)',
          abs(ring0.data.volume_factor - 0.12) < 1e-6 and abs(ring0.data.specular_factor - 0.5) < 1e-6 and
          ring0.data.use_custom_distance, ring0.data.volume_factor)
    # the reach: a lit light's whole reach, 0 while it's off, so EEVEE skips the lights that are off
    reach = LY.cutoff(SCM.subject(sc)[2])

    def reach_at(o, f):
        c = fc(o.data, 'cutoff_distance')
        return float(c.evaluate(float(f))) if c is not None else None
    rk = fc(ring0.data, 'cutoff_distance')
    rk = list(rk.keyframe_points) if rk is not None else []
    odd = [f for o in (wash, ring0, L('RING', 1)) for f in range(F0 - 3, F1 + 3)
           if reach_at(o, f) is None or abs(reach_at(o, f) - (reach if lev_at(o, f) > 0.0 else 0.0)) > 1e-3]
    check('the reach: a light\'s whole reach on every frame it\'s lit, 0 on every frame it\'s off (EEVEE skips it)',
          not odd and reach_at(ring0, F0) > 50.0 and reach_at(L('RING', 1), F0) == 0.0, odd[:6], reach)
    check('...Constant keys a quarter frame early, like the levels', rk and all(
        k.interpolation == 'CONSTANT' and abs((k.co[0] + 0.25) - round(k.co[0] + 0.25)) < 1e-4 for k in rk), len(rk))
    lim = LY.shadow_limit(SCM.subject(sc)[2])
    check('every light casts shadows, with shadow pixels no smaller than %.1f cm (EEVEE\'s pool holds them)' % (
        100 * lim), all(o.data.use_shadow and abs(o.data.shadow_maximum_resolution - lim) < 1e-6
                        for o in RG.objects() if o.type == 'LIGHT'), lim)
    # follow a channel: the driver reads it, still simple
    lt.follow = 'drums' if 'drums' in bpy.data.objects['AUDIO_CTRL'].keys() else lt.follow
    build.apply(sc)
    d0 = wash.data.animation_data.drivers.find('energy')
    check('Light Power follows the drums: the driver reads them, still a simple expression', d0 is not None and
          'min(' in d0.driver.expression and d0.driver.is_simple_expression, d0 and d0.driver.expression)
    lt.follow = 'NONE'
    build.apply(sc)

    # ------------------------------------------------------------------ two lines at once share the flash cap
    u2 = add('D2', 82.0, 86.0)                          # Kick Flash: L1 on the kicks, on a line of its own
    it2 = LB.by_uid(sc, u2)[1]
    both = sorted(set(big(u1)) | set(big(u2)))
    check('Kick Flash on a second line over Kick Pump: both light, the cap counted over both',
          big(u2) and it2.line != it1.line and min(np.diff(both)) >= 9, len(big(u2)), min(np.diff(both)))
    check('...Kick Flash\'s hits on kicks too (its trigger), the ring flashing on them',
          set(big(u2)) <= set(kicks) and lev_at(L('RING', 1), big(u2)[0]) > 0.5, big(u2)[:4])
    LB.remove_blocks(sc, [u2])
    build.apply(sc)

    # ------------------------------------------------------------------ a moving camera: L3 and the pivot follow it
    cu = SCM.add_here(sc, 90.0, b1=98.0, code='O1')       # Turntable 360: the camera goes round
    SCM.apply(sc, wait=True)
    u3 = add('L3', 90.0, 98.0)
    hb3 = big(u3)
    az = SCM.camera_azimuths(sc, np.array(hb3))
    angs = [d['ang'] for d in BL.review_rigs()['RING']]
    lit = []
    for f in hb3:
        levs = [lev_at(L('RING', i), f) for i in range(16)]
        lit.append(int(np.argmax(levs)))
    want_i = [([i for i in range(16) if BL.angdist(angs[i], a + 180.0) <= 12.0] or
               [min(range(16), key=lambda i: BL.angdist(angs[i], a + 180.0))])[0] for a in az]   # (the engine's near())
    check('Halo under a moving camera: on each hit the panel behind the subject from the camera lights',
          len(hb3) > 4 and lit == want_i and len(set(lit)) > 2, lit[:8], want_i[:8])
    piv = bpy.data.objects.get(RG.PIVOT)
    heading = SCM.subject(sc)[1]
    u4 = add('L17', 90.0, 98.0)                           # Blinder: a turning rig
    hb4 = big(u4)
    az4 = SCM.camera_azimuths(sc, np.array(hb4))
    pz = [fc(piv, 'rotation_euler', 2).evaluate(float(f)) for f in hb4]
    err = [abs(((p - heading - math.radians(a)) + math.pi) % (2 * math.pi) - math.pi) for p, a in zip(pz, az4)]
    check('the pivot turns to the camera\'s angle on the hits (the blinders stay on the camera\'s side)',
          hb4 and max(err) < 1e-3, round(max(err), 5) if err else None)
    # The Camera's Hits: Ring Flash on the cameras' cuts
    cu2 = SCM.add_here(sc, 94.0, b1=96.0, code='A16')
    SCM.apply(sc, wait=True)
    LB.remove_blocks(sc, [u3, u4])
    u5 = add('L1', 90.0, 98.0, trigger='CAMERA')
    runs = json.loads(sc.get('mx_shot_runs', '[]'))
    cuts = sorted({int(r[0]) for r in runs})
    a5, e5 = SG.block_span(sc, 90.0, 98.0)
    in5 = [f for f in cuts if sf + a5 <= f < sf + e5]
    hb5 = big(u5)
    check('The Camera\'s Hits: Ring Flash on the cuts in its bars', in5 and all(f in hb5 for f in in5) and
          len(hb5) >= len(in5), in5, hb5[:6])
    LB.remove_blocks(sc, [u5])
    SCM.remove_blocks(sc, [cu, cu2])
    SCM.apply(sc, wait=True)

    # ------------------------------------------------------------------ a new bar 1: the blocks stay on their bars
    u6 = add('L1', 100.0, 104.0)
    b_before = (LB.by_uid(sc, u6)[1].b0, LB.by_uid(sc, u6)[1].b1)
    first0 = big(u6)[0]
    mb = sc.get('mixxer_beats')
    moved = False
    if mb is not None:
        d = mb.get('d')
        dl = list(d.to_list() if hasattr(d, 'to_list') else d or [])
        mb['b0'] = int(mb.get('b0', 0)) + 1
        if dl:
            mb['d'] = [int(x) + 1 for x in dl]
        mb['stamp'] = float(mb.get('stamp', 0.0)) + 1.0
        moved = True
        SCM.after_song(sc)
    it6 = LB.by_uid(sc, u6)[1]
    bt, _b = transport.beat_times(sc)
    t_bar = transport.time_at_bar(sc, 100.0)
    check('Bar 1 a beat later: the lights stay on bars 101-104, their first flash on the new bar line',
          moved and (it6.b0, it6.b1) == b_before and big(u6)[0] == frame_of(t_bar) and big(u6)[0] != first0,
          first0, big(u6)[:2], frame_of(t_bar))

    # ------------------------------------------------------------------ a bigger subject: the rigs move and scale
    p0 = (L('RING', 4).location - SCM.subject(sc)[0]).length
    e0 = float(L('RING', 4)['mx_E'])
    st.box_size = tuple(1.5 * v for v in st.box_size)
    build.apply(sc)
    p1 = (L('RING', 4).location - SCM.subject(sc)[0]).length
    e1 = float(L('RING', 4)['mx_E'])
    check('a subject half as big again: the ring further out and brighter', p1 > 1.3 * p0 and e1 > 1.9 * e0,
          round(p0, 2), round(p1, 2), round(e0, 1), round(e1, 1))
    SCM.fit_subject(sc)

    # ------------------------------------------------------------------ every template and kit keys on this song
    LB.clear(sc)
    bad = []
    build.HOLD['on'] = True
    for k, code in enumerate(list(BL.CATALOG) + list(BL.KITS)):
        try:
            LB.add_block(sc, 50.0 + 2 * k, 52.0 + 2 * k, {'code': code, 'preset': '', 'trigger': 'OWN'})
        except Exception as e:
            bad.append((code, str(e)))
    build.HOLD['on'] = False
    import time as _t
    t_ = _t.time()
    n = build.apply(sc)
    log('26 blocks keyed in %.2f s' % (_t.time() - t_))
    hb_all = sorted({f for hs in build.hits_by_block(sc).values() for f, k in hs if str(k).startswith('big')})
    gaps = np.diff(hb_all)
    check('all 23 templates and 3 kits side by side: each keyed, the cap over the lot', not bad and n >= 24 and
          len(gaps) and gaps.min() >= 9, n, bad[:3], gaps.min() if len(gaps) else None)
    used = sorted({o.get('mx_rig') for o in RG.objects() if o.type == 'LIGHT'})
    check('...every rig made (the bars with their glow)', set(used) >= {'RING', 'TUBES', 'BULBS', 'WASH', 'KEY', 'ROW',
                                                                      'SIDES', 'STROBE', 'BLINDER', 'LIGHTNING',
                                                                      'BARS', 'RING_HAZE'}, used)
    # ------------------------------------------------------------------ the cameras' own beat lights: untouched
    cb = SCM.add_here(sc, 60.0, b1=64.0, code='O1')
    x = SCM.by_uid(sc, cb)[1]
    x.lights, x.trigger = 'FLASH', 'BEAT'
    SCM.apply(sc, wait=True)
    old = [o for o in bpy.data.objects if o.name.startswith('L_Beat_')]
    check('the cameras\' own beat lights still work beside the Lights track (their own lights, their own collection)',
          old and all(o.users_collection[0].name == SCM.LIGHTS for o in old), len(old))
    lim_c = LY.shadow_limit(SCM.subject(sc)[2])
    for o in old:
        o.data.shadow_maximum_resolution = 0.001          # (as a file from before has them)
    SCM._on_load()
    check('...their shadow pixels %.0f cm too (made so, and a file from before gets them when it opens)' % (
        100 * lim_c), old and all(abs(o.data.shadow_maximum_resolution - lim_c) < 1e-6 and o.data.use_shadow
                                  for o in old), lim_c)

    # ------------------------------------------------------------------ shadows while playing, the shadow pool
    hs = bpy.app.handlers
    check('shadows off while the song plays, on when it stops, on in a saved file (the handlers in place)',
          build._on_play in hs.animation_playback_pre and build._on_stop in hs.animation_playback_post and
          build._on_stop in hs.save_pre and build._on_save_post in hs.save_post and build._on_stop in hs.load_post)
    build._on_play(sc, None)
    off = [o.data.use_shadow for o in RG.objects() if o.type == 'LIGHT']
    build._on_stop(sc, None)
    on = [o.data.use_shadow for o in RG.objects() if o.type == 'LIGHT']
    check('...playing: every light without its shadow; stopped: every one with it (the cameras\' lights untouched)',
          off and not any(off) and all(on) and all(o.data.use_shadow for o in old), sum(off), sum(on))
    check('EEVEE\'s shadow pool at 2 GB with light blocks (the scene\'s 512 MB kept to give back)',
          sc.eevee.shadow_pool_size == '2048' and sc.get(build.POOL) == '512', sc.eevee.shadow_pool_size,
          sc.get(build.POOL))
    sc.eevee.shadow_pool_size = '1024'
    build.apply(sc)
    check('...a pool you set yourself stays as you set it', sc.eevee.shadow_pool_size == '1024')

    # ------------------------------------------------------------------ nothing left behind
    LB.clear(sc)
    build.apply(sc)
    left = [o.name for o in bpy.data.objects if o.name.startswith(('L_Lights_', 'MX_Lights'))] + \
        [a.name for a in bpy.data.actions if a.name.startswith(('L_Lights_', 'MX_Lights'))] + \
        [x.name for x in bpy.data.lights if x.name.startswith('L_Lights_')] + \
        [c.name for c in bpy.data.collections if c.name.startswith('MX_Lights')]
    check('every block gone: no lights, pivots, actions or collection left', not left, left[:6])
    check('...and the cameras\' beat lights still there', any(o.name.startswith('L_Beat_') for o in bpy.data.objects))
    p1 = (sc.eevee.shadow_pool_size, build.POOL in sc.keys())
    sc.eevee.shadow_pool_size = '512'
    add('D2', 80.0, 82.0)
    p2 = sc.eevee.shadow_pool_size
    LB.clear(sc)
    build.apply(sc)
    check('...the shadow pool: yours left as you set it; raised again with new lights, back to 512 MB when they go',
          p1 == ('1024', False) and p2 == '2048' and sc.eevee.shadow_pool_size == '512' and build.POOL not in sc.keys(),
          p1, p2, sc.eevee.shadow_pool_size)
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())

n_ok = sum(1 for v in res['checks'].values() if v)
log('RESULT pass %d fail %d errors %d' % (n_ok, len(res['checks']) - n_ok, len(res['errors'])))
with open(os.path.join(OUT, 'results.json'), 'w') as f:
    json.dump(res, f, indent=1)
