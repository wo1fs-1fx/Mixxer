"""Background test for Mixxer's Audio FX, SFX, Visual FX and the new mute / solo rules.

Blender -b --factory-startup --python bl_fx.py -- <src> <analysis_dir> <out_dir> [what]
what: comma list of mute,fx,follow,sfx,vfx,render (default all). The analysis folder is copied into out_dir first
(the FX job writes its renders next to the analysis).
"""
import json
import os
import shutil
import sys
import time
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
WHAT = set((argv[3] if len(argv) > 3 else 'mute,fx,follow,instant,sfx,vfx,render').split(','))
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp'))
res = {'errors': [], 'checks': {}}


def log(*a):
    print('MXFX', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def step(name, fn):
    if name not in WHAT:
        return
    try:
        fn()
    except Exception:
        tb = traceback.format_exc()
        log('FAILED', name, tb)
        res['errors'].append((name, tb))


def run_fx(sc, timeout=600):
    """What the watcher does, synchronously: desired -> job -> apply."""
    from mixxer import fx
    dsr = fx.desired(sc)
    sig = fx.signature(dsr)
    if fx.is_original(dsr):
        fx.apply_original(sc, sig)
        return dsr, 0.0
    t = time.time()
    ok = fx.launch(sc, dsr, sig)
    assert ok, 'launch failed'
    fx.JOB['proc'].wait(timeout=timeout)
    while fx._poll() is not None:
        time.sleep(0.05)
    log('job', '%.2fs' % (time.time() - t), fx.STATUS)
    return dsr, time.time() - t


def attr(name):
    for nm in ('MX_DATA_Spec', 'MX_DATA_Wave', 'MX_DATA_Chan'):
        o = bpy.data.objects.get(nm)
        if o is not None and o.data.attributes.get(name) is not None:
            a = o.data.attributes[name]
            v = np.empty(len(o.data.vertices), np.float32)
            a.data.foreach_get('value', v)
            return v
    return None


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, fx, studio, vfx
    from mixxer.engine import fxdefs
    from mixxer.viz import groups, layers, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    layers.apply_look('RIBBONS')
    sc.render.resolution_percentage = 25
    sc.eevee.taa_render_samples = 8
    F = sc.frame_start + int(min(4.0, info['duration'] * 0.5) * info['fps'])
    sc.frame_set(F)
    sts = studio.strips(sc)
    lanes = [fx.lane_of(s) for s in sts]
    log('song', info['name'], 'lanes', lanes, 'dur', info['duration'])
    by = {fx.lane_of(s): s for s in sts}

    def mute():
        heard0 = studio.heard_map(sc)
        check('starts on the mix', heard0.get('mix') and not any(v for k, v in heard0.items() if k != 'mix'), heard0)
        check('M not lit by default', not any(studio.user_mute(s) for s in sts))
        r = studio.toggle_mute(sc, by['drums'].name)
        h = studio.heard_map(sc)
        check('muting a stem in Mix switches to Stems', r == 'switched' and studio.monitor(sc) == 'STEMS', r, h)
        check('the muted stem is silent, the others play', not h['drums'] and all(h[k] for k in h if k not in
                                                                                  ('drums', 'mix')), h)
        check('M lit only on the muted stem', [k for k in by if studio.user_mute(by[k])] == ['drums'])
        studio.toggle_mute(sc, by['drums'].name)
        r = studio.toggle_solo(sc, by['drums'].name)
        h = studio.heard_map(sc)
        check('solo drums: only drums', h['drums'] and not any(h[k] for k in h if k != 'drums'), h)
        other = next(k for k in by if k not in ('mix', 'drums'))
        studio.toggle_solo(sc, by[other].name)
        h = studio.heard_map(sc)
        check('solo adds', h['drums'] and h[other], h)
        studio.toggle_solo(sc, by[other].name, exclusive=True)
        h = studio.heard_map(sc)
        check('exclusive solo', h[other] and not h['drums'], h)
        studio.clear_solo(sc)
        r = studio.toggle_solo(sc, by['mix'].name)
        check('solo the mix switches back to Mix', r == 'switched' and studio.monitor(sc) == 'MIX' and
              studio.heard_map(sc)['mix'])
        studio.clear_solo(sc)
        check('strip.mute follows', all(s.mute == (not studio.heard_map(sc)[fx.lane_of(s)]) for s in sts))
    step('mute', mute)

    def fx_():
        studio.set_monitor(sc, 'STEMS')
        it = fx.add('drums', 'autofilter')
        fid = it['id']
        p = fxdefs.param('autofilter', 'mod')
        fx.set_value(fid, 'mod', 4, p)                       # Off
        fx.set_value(fid, 'cutoff', 250.0, fxdefs.param('autofilter', 'cutoff'))
        it2 = fx.add('master', 'limiter')
        dsr, dt = run_fx(sc)
        f = fx.last(sc).get('files', {})
        check('drums processed', 'drums' in f and os.path.exists(f['drums']), f)
        snd = bpy.path.abspath(by['drums'].sound.filepath)
        check('drum strip plays the processed file', os.path.normpath(snd) == os.path.normpath(f.get('drums', '')),
              snd)
        check('master limiter on every stem', all(ln in f for ln in lanes if ln not in ('mix',)), sorted(f))
        h = attr('ch_hats')
        h0 = attr('o_ch_hats')
        check('visuals: low-passed drums lose their hats', h is not None and h0 is not None and
              float(h.max()) < 0.5 * max(float(h0.max()), 1e-6), float(h.max()) if h is not None else None,
              float(h0.max()) if h0 is not None else None)
        # bypass -> drums back to their original sound (limiter still on)
        fx.set_on(fid, False)
        run_fx(sc)
        f2 = fx.last(sc).get('files', {})
        check('bypass re-renders without the filter', f2.get('drums') and f2['drums'] != f.get('drums'), f2)
        fx.remove(fid)
        fx.remove(it2['id'])
        run_fx(sc)
        snd = bpy.path.abspath(by['drums'].sound.filepath)
        check('no plug-ins: original sound back', os.path.normpath(snd) == os.path.normpath(by['drums'].get(
            'mx_src_path', '')), snd)
        check('no plug-ins: visuals restored', attr('o_ch_hats') is None and not fx.overridden(sc), fx.overridden(sc))
        res['fx_job_s'] = dt
    step('fx', fx_)

    def follow():
        studio.set_monitor(sc, 'STEMS')
        studio.toggle_mute(sc, by['drums'].name)
        dsr = fx.desired(sc)
        fx.mute_viz_now(sc, dsr)
        k = attr('ch_kick')
        check('mute drums: kick visuals go quiet at once', k is not None and float(np.abs(k).max()) == 0.0)
        run_fx(sc)
        sm = attr('spec_mix')
        so = attr('o_spec_mix')
        check('the mix spectrum is the stems you hear', sm is not None and so is not None and
              float(np.abs(sm - so).max()) > 0.01)
        studio.toggle_mute(sc, by['drums'].name)
        run_fx(sc)
        check('unmute: all back', not fx.overridden(sc), fx.overridden(sc))
        sc.mixxer_studio.vis_follow = False
        studio.toggle_mute(sc, by['drums'].name)
        run_fx(sc)
        check('follow off: muting changes no visuals', not fx.overridden(sc))
        studio.toggle_mute(sc, by['drums'].name)
        sc.mixxer_studio.vis_follow = True
        run_fx(sc)
    step('follow', follow)

    def instant():
        """Mute / solo reach the 3D waveform on the click itself, before any job runs."""
        studio.clear_solo(sc)
        for s_ in sts:
            if studio.user_mute(s_):
                studio.toggle_mute(sc, s_.name)
        studio.set_monitor(sc, 'MIX')
        fx.kick()
        run_fx(sc)
        pk = fx.wave_peaks(sc)
        check('the stems\' sizes are known (analysis or the job\'s cache)', all(k in pk for k in by), sorted(pk))
        w0 = attr('wave_mix').copy()
        wd = attr('wave_drums').copy()
        r = studio.toggle_solo(sc, by['drums'].name)
        fx.kick()
        wm = attr('wave_mix')
        want = np.clip(wd * (pk['drums'] / pk['mix']), -1.5, 1.5)
        check('solo drums: the 3D waveform is the drums on the click', r == 'switched' and wm is not None and
              float(np.abs(wm - want).max()) < 1e-3, float(np.abs(wm - want).max()) if wm is not None else None)
        check('... the mix left / right too', float(np.abs(attr('wave_mix_l') - want).max()) < 1e-3)
        studio.toggle_solo(sc, by['drums'].name)
        studio.toggle_mute(sc, by['drums'].name)
        fx.kick()
        others = [k for k in by if k not in ('mix', 'drums') and k in pk]
        want = np.clip(sum(attr('wave_' + k) * (pk[k] / pk['mix']) for k in others), -1.5, 1.5)
        wm = attr('wave_mix')
        check('mute drums: the waveform loses the drums on the click', float(np.abs(wm - want).max()) < 1e-3,
              float(np.abs(wm - want).max()))
        studio.toggle_mute(sc, by['drums'].name)
        fx.kick()
        check('unmute: the original mix waveform is back on the click', float(np.abs(attr('wave_mix') - w0).max())
              < 1e-6)
        # the spectrum: once the references are known (newer analyses store them; else the first job caches them)
        studio.toggle_solo(sc, by['bass'].name)
        fx.kick()
        run_fx(sc)
        exact = attr('spec_mix').copy()
        studio.clear_solo(sc)
        fx.kick()
        run_fx(sc)
        studio.toggle_solo(sc, by['bass'].name)
        fx.kick()
        approx = attr('spec_mix')
        refs = fx.spec_refs(sc)
        d = float(np.abs(approx - exact).mean())
        check('solo bass: the mix spectrum follows on the click, close to the measured one',
              'mix' in refs and 'bass' in refs and d < 0.06, round(d, 4), sorted(refs))
        # solo off and on again before the job: the last result shows again at once
        studio.clear_solo(sc)
        fx.kick()
        studio.toggle_solo(sc, by['bass'].name)
        fx.kick()
        run_fx(sc)
        studio.clear_solo(sc)
        fx.kick()
        studio.toggle_solo(sc, by['bass'].name)
        fx.kick()
        check('back to the last result: its arrays at once', float(np.abs(attr('spec_mix') - exact).max()) < 1e-3)
        studio.clear_solo(sc)
        studio.set_monitor(sc, 'MIX')
        fx.kick()
        run_fx(sc)
        check('all back to the originals', not fx.overridden(sc), sorted(fx.overridden(sc))[:6])
    step('instant', instant)

    def sfx():
        it = fx.add('sfx', 'impact', 'sfx')
        it2 = fx.add('sfx', 'riser', 'sfx')
        wh = [a[0] for a in fxdefs.SFX_ANCHORS].index('BAR')
        for i in (it, it2):
            fx.set_value(i['id'], 'where', wh, fxdefs.sfx_param(i['type'], 'where'))
        run_fx(sc)
        ls = fx.last(sc)
        sfx_st = next((s for s in studio.strips(sc) if s.get('mixxer') == 'SFX'), None)
        check('SFX strip made', sfx_st is not None and ls.get('sfx') and os.path.exists(ls['sfx']['file']),
              ls.get('sfx'))
        check('SFX placed', bool((ls.get('sfx') or {}).get('places', {}).get(it['id'])),
              (ls.get('sfx') or {}).get('places'))
        sh = attr('ch_sfx_hit')
        check('sfx_hit channel for the visuals', sh is not None and float(sh.max()) > 0.5)
        ac = bpy.data.objects['AUDIO_CTRL']
        check('sfx channels on AUDIO_CTRL', 'sfx_hit' in ac.keys() and 'sfx_hit' in ac.get('mx_channels', []))
        r = studio.toggle_mute(sc, sfx_st.name)
        check('SFX mutes without switching the monitor', r is True, r)
        studio.toggle_mute(sc, sfx_st.name)
        fx.remove(it['id'])
        fx.remove(it2['id'])
        run_fx(sc)
        check('SFX removed', not any(s.get('mixxer') == 'SFX' for s in studio.strips(sc)) and attr('ch_sfx_hit')
              is None)
    step('sfx', sfx)

    def vfx_():
        nt = sc.compositing_node_group
        added = []
        for lane, vt in (('drums', 'rgb_split'), ('drums', 'zoom_punch'), ('song', 'strobe'), ('master', 'glitch'),
                         ('bass', 'kaleido'), ('master', 'scanlines'), ('vocals', 'tint'), ('other', 'letterbox'),
                         ('master', 'edges'), ('master', 'mirror'), ('master', 'pixelate'), ('master', 'shake')):
            if lane not in ('song', 'master') and lane not in by:
                continue
            added.append(vfx.add(lane, vt))
        ok = vfx.sync(sc)
        names = [n.name for n in nt.nodes if n.name.startswith('MXV ')]
        check('every Visual FX is a node', ok and len(names) == len(added), names)
        rin, rout = nt.nodes.get('MX VFX In'), nt.nodes.get('MX VFX Out')
        # walk the chain
        chain = []
        s = rin.outputs[0]
        for _ in range(64):
            if not s.links:
                break
            n = s.links[0].to_node
            if n == rout:
                break
            chain.append(n.name)
            s = n.outputs['Image']
        check('chain in mixer order', chain == ['MXV ' + it['id'] for _, it in vfx.ordered_items()], chain)
        drv = [d.data_path for d in nt.animation_data.drivers] if nt.animation_data else []
        check('Amount drivers', all(any(('nodes["MXV %s"]' % it['id']) in p for p in drv) for it in added))
        # the driver reads the channel: amount follows kick
        ac = bpy.data.objects['AUDIO_CTRL']
        n0 = nt.nodes['MXV ' + added[0]['id']]
        fx.set_value(added[0]['id'], 'base', 0.0, None)
        vals = []
        for f in range(sc.frame_start, min(sc.frame_end, sc.frame_start + 96)):
            sc.frame_set(f)
            vals.append(float(n0.inputs['Amount'].default_value))
        check('Amount moves with the channel', max(vals) - min(vals) > 0.2, round(min(vals), 3), round(max(vals), 3))
        bad = [d.data_path for d in nt.animation_data.drivers if d.data_path.startswith('nodes["MXV ') and
               not d.driver.is_valid]
        check('every Visual FX driver is valid (not only the first)', not bad, bad[:4])
        moving = {}
        for it in added[1:]:
            if vfx.VFX[it['type']]['depth'] <= 0.0:
                continue
            nn = nt.nodes['MXV ' + it['id']]
            chn = str(fx.fx_obj().get(fx.pkey(it['id'], 'ch'), ''))
            vv, cv = [], []
            for f in range(sc.frame_start, sc.frame_end, max(1, (sc.frame_end - sc.frame_start) // 120)):
                sc.frame_set(f)
                vv.append(float(nn.inputs['Amount'].default_value))
                cv.append(float(ac.get(chn, 0.0)))
            if max(cv) - min(cv) > 0.05:          # (a channel that never moves in this song can't move it)
                moving[it['type'] + ':' + chn] = round(max(vv) - min(vv), 3)
        check('... and each one moves with its channel', moving and all(v > 0.05 for v in moving.values()), moving)
        fx.set_on(added[1]['id'], False)
        vfx.sync(sc)
        check('bypass mutes the node', nt.nodes['MXV ' + added[1]['id']].mute)
        fx.remove(added[1]['id'])
        vfx.sync(sc)
        check('remove deletes node and group', nt.nodes.get('MXV ' + added[1]['id']) is None and
              not any(g.name.startswith('MXV %s ' % added[1]['id']) for g in bpy.data.node_groups))
        late = vfx.add('drums' if 'drums' in by else 'master', 'hue_shift')
        nl = nt.nodes['MXV ' + late['id']]
        vv = []
        for f in range(sc.frame_start, min(sc.frame_end, sc.frame_start + 96), 2):
            sc.frame_set(f)
            vv.append(float(nl.inputs['Amount'].default_value))
        check('a Visual FX added after a removal still follows the music', max(vv) - min(vv) > 0.05,
              round(min(vv), 3), round(max(vv), 3))
        fx.remove(late['id'])
        vfx.sync(sc)
        res['vfx_ids'] = [a['id'] for a in added if a['id'] != added[1]['id']]
    step('vfx', vfx_)

    def render_():
        from mixxer import vfx as V
        sc.frame_set(F)
        sc.render.filepath = os.path.join(OUT, 'vfx_on.png')
        t = time.time()
        bpy.ops.render.render(write_still=True)
        t_on = time.time() - t
        nt = sc.compositing_node_group
        for n in nt.nodes:
            if n.name.startswith('MXV '):
                n.mute = True
        sc.render.filepath = os.path.join(OUT, 'vfx_off.png')
        t = time.time()
        bpy.ops.render.render(write_still=True)
        t_off = time.time() - t

        def load(p):
            im = bpy.data.images.load(p, check_existing=False)
            a = np.empty(im.size[0] * im.size[1] * im.channels, np.float32)
            im.pixels.foreach_get(a)
            bpy.data.images.remove(im)
            return a
        a, b = load(os.path.join(OUT, 'vfx_on.png')), load(os.path.join(OUT, 'vfx_off.png'))
        d = float(np.abs(a - b).mean())
        check('Visual FX change the render', d > 0.002, round(d, 4), 'times %.2f / %.2f s' % (t_on, t_off))
        V.sync(sc)
    step('render', render_)
except Exception:
    tb = traceback.format_exc()
    log('FAILED', tb)
    res['errors'].append(('main', tb))
fails = [k for k, v in res['checks'].items() if not v]
res['fails'] = fails
json.dump(res, open(os.path.join(OUT, 'result.json'), 'w'), indent=1, default=str)
log('DONE', 'checks', len(res['checks']), 'fails', fails, 'errors', len(res['errors']))
