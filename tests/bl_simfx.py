"""Background test for the Sim Lab's line effects (viz/effects_sim.py): Curl Flow, Flow Trails, Attractor, Chaos
Pendulums, Pendulum Wave, Cable Whip, Kelp Sway, Chladni, Wind Gusts and Tesla Arcs, stacked on a waveform.

Each group builds clean; the precomputed paths load once; each effect is checked against the same sum done in numpy
from the song's channels (where it is closed form: the attractor and pendulum paths, the pendulum wave, the whip's
damped ring, the kelp's lag, the Chladni modes and sand, the gusts) or by what it must do (the flow: never further
than it should go; the trails: as long as the music says, rooted on the lines; the arcs: only on the hits, re-striking
every couple of frames); wired, rewired, kept by My Looks; and each adds little to a frame on Waveform Ribbons.

Blender -b --factory-startup --python bl_simfx.py -- <src> <analysis_dir> <out_dir> [render_pct] [what]
what: all (default) | build | checks | renders. Writes sim_<KEY>_off.png / sim_<KEY>_on.png, result.json.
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
PCT = int(argv[3]) if len(argv) > 3 else 35
WHAT = argv[4] if len(argv) > 4 else 'all'
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

os.makedirs(OUT, exist_ok=True)
AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', 'stems', 'analyses'))
res = {'errors': [], 'checks': {}, 'renders': {}, 'timing': {}, 'values': {}}


def log(*a):
    print('MXSIM', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


def img_stats(path):
    im = bpy.data.images.load(path, check_existing=False)
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(a)
    bpy.data.images.remove(im)
    a = a.reshape(-1, 4)[:, :3]
    lum = 0.2126 * a[:, 0] + 0.7152 * a[:, 1] + 0.0722 * a[:, 2]
    return {'lum': round(float(lum.mean()), 4), 'p995': round(float(np.percentile(lum, 99.5)), 3)}


def evx(o):
    """The evaluated mesh: positions and its float point attributes (light, place along, age)."""
    dg = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(dg)
    me = e.to_mesh()
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get('co', co)
    at = {}
    for nm in ('mx_glow', 'mx_val', 'mx_u', 'mx_age'):
        a = me.attributes.get(nm)
        if a is not None and a.domain == 'POINT' and a.data_type == 'FLOAT':
            v = np.empty(n, np.float32)
            a.data.foreach_get('value', v)
            at[nm] = v.astype(np.float64)
    e.to_mesh_clear()
    return co.reshape(-1, 3).astype(np.float64), at


def pair(o, m, f):
    sc = bpy.context.scene
    sc.frame_set(f)
    m.show_viewport = False
    o.update_tag()
    off = evx(o)
    m.show_viewport = True
    o.update_tag()
    on = evx(o)
    return off, on


def only(o, keep=()):
    from mixxer.viz import effects
    for m in effects.fx_mods(o):
        m.show_viewport = m in keep


def smoothstep(x, e0, e1):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def pingpong(a, b=1.0):
    q = (a - b) / (b * 2.0)
    return np.abs((q - np.floor(q)) * b * 2.0 - b)


def shape_of(P):
    """The effect's centre and size (the visualizer here has no curtains): the mean point, half the box's diagonal."""
    lo, hi = P.min(0), P.max(0)
    return P.mean(0), lo, hi, max(0.5 * float(np.linalg.norm(hi - lo)), 0.01)


def seen(lo, hi):
    """A Sim Lab effect's size: the visualizer's as the camera sees it, half the larger of its width and height."""
    ex = hi - lo
    return max(0.5 * float(max(ex[0], ex[2])), 0.01)


def rings(P, u, a):
    """Each tube ring (the points sharing a line point's place along and age): its centre, u, age, which ring."""
    key = np.floor(a * 1000.0 + 0.5).astype(np.int64) * 100001 + np.floor(u * 100000.0 + 0.5).astype(np.int64)
    _, first, inv = np.unique(key, return_index=True, return_inverse=True)
    cnt = np.bincount(inv).astype(np.float64)
    C = np.stack([np.bincount(inv, P[:, k]) for k in range(3)], 1) / cnt[:, None]
    return C, u[first], a[first], inv


def row_wave(P, a, C, ag):
    """How far each ring's centre rises off its line's rest height (the waveform)."""
    ai = np.floor(a * 1000.0 + 0.5).astype(np.int64)
    uq, inv = np.unique(ai, return_inverse=True)
    rz = np.bincount(inv, P[:, 2]) / np.bincount(inv)
    gi = np.searchsorted(uq, np.floor(ag * 1000.0 + 0.5).astype(np.int64))
    return C[:, 2] - rz[gi]


def interp(arr, x, count):
    x = np.clip(x, 0.0, count - 1.001)
    i0 = np.floor(x).astype(np.int64)
    fr = (x - i0)[:, None]
    return arr[i0] * (1.0 - fr) + arr[i0 + 1] * fr, arr[i0], arr[i0 + 1], fr


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


class _L:
    """A layout that records what a panel draws (labels, operators, properties)."""

    def __init__(self):
        self.items = []

    def _sub(self, *a, **k):
        return self
    row = column = box = split = grid_flow = column_flow = _sub

    def label(self, text='', **k):
        self.items.append(('label', text))

    def operator(self, idname, text='', **k):
        self.items.append(('op', idname, text))
        return type('Op', (), {})()

    def operator_menu_enum(self, idname, prop, text='', **k):
        self.items.append(('menu_enum', idname, text))

    def prop(self, data, name, text='', **k):
        self.items.append(('prop', name, text))

    def panel(self, *a, **k):
        return self, self

    def __getattr__(self, name):
        if name.startswith('_'):
            raise AttributeError(name)
        return lambda *a, **k: self

    def texts(self):
        return [x[-1] for x in self.items if x[0] in ('label', 'op', 'menu_enum', 'prop')]


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, presets
    from mixxer.viz import effects, effects_sim, groups, layers, simpaths, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    fps = info['fps']
    sc.render.resolution_percentage = PCT
    sc.eevee.taa_render_samples = 16
    chan = bpy.data.objects['MX_DATA_Chan']
    start = int(chan.get('mx_start', sc.frame_start))
    FPS = float(chan.get('mx_fps', fps))

    def arr(name):
        a = chan.data.attributes.get(name)
        if a is None:
            return None
        v = np.empty(len(a.data), np.float32)
        a.data.foreach_get('value', v)
        return v.astype(np.float64)
    CH = {k: arr('ch_' + k) for k in ('kick', 'hats', 'bass', 'energy', 'beat', 'bar', 'kick_acc', 'mix')}
    log('channels', {k: (None if v is None else (len(v), round(float(v.min()), 3), round(float(v.max()), 3)))
                     for k, v in CH.items()})

    def chv(name, x):
        a = CH[name]
        return a[np.floor(np.clip(x, 0.0, len(a) - 1.0)).astype(np.int64)]
    secs = info.get('sections', [])
    drop = next((s for s in secs if s.get('drop_start') or s.get('label') == 'Drop'),
                secs[len(secs) // 2] if secs else None)
    i0 = int(((drop['start'] + 2.0) if drop else 40.0) * fps)
    N = len(CH['kick'])

    def find(cond, lo=None, hi=None):
        lo = i0 if lo is None else lo
        hi = N - 70 if hi is None else hi
        for i in range(max(lo, 70), hi):
            if cond(i):
                return i
        for i in range(70, N - 70):
            if cond(i):
                return i
        return None
    F = start + i0
    SIM = effects_sim.ORDER
    log('song', info.get('bpm'), 'fps', fps, 'start', start, 'frames', N, 'drop song frame', i0)
    # ================================================================== the groups build clean
    for k in SIM:
        name = effects.group_of(k)
        try:
            t = groups.ensure(name, force=True)
        except Exception:
            tb = traceback.format_exc()
            log('ERROR build', k, tb)
            res['errors'].append((k, tb))
            continue
        bad = [(l.from_node.name, l.from_socket.name, l.to_node.name, l.to_socket.name) for l in t.links
               if not l.is_valid]
        menus = groups._menus(t)
        nomenu = [it.name for it in menus if not groups._first_item(t, it.identifier)]
        check('%s: its group builds, every link valid' % k, not bad and
              t.get('mx_version') == effects_sim.SIM_VERSION == groups._version(name), bad[:4])
        check('%s: every menu has its choices' % k, not nomenu, nomenu)
    ic = bpy.types.UILayout.bl_rna.functions['label'].parameters['icon'].enum_items.keys()
    badi = [(k, effects.EFFECTS[k][2]) for k in SIM if effects.EFFECTS[k][2] not in ic]
    check('every Sim Lab effect\'s icon exists', not badi, badi)
    check('a third group, Sim Lab, after Ducky 3D and CGMatter: ten effects (v26\'s come after them)',
          [a for a, _ in effects.GROUPS][:3] == ['Ducky 3D', 'CGMatter', 'Sim Lab'] and
          [len(x) for _, x in effects.GROUPS][:3] == [5, 7, 10] and effects.ORDER[12:22] == SIM and
          set(effects.ORDER) == set(effects.EFFECTS) and all(effects.EFFECTS[k][1] == 'Sim Lab' for k in SIM))
    check('the Sim Lab groups are registered with the visualizers\'',
          all(effects.group_of(k) in groups.BUILDERS for k in SIM) and
          all(effects.kind_of(type('M', (), {'type': 'NODES', 'node_group': bpy.data.node_groups[
              effects.group_of(k)]})()) == k for k in SIM))
    # ------------------------------------------------------------------ the precomputed paths
    Z = np.load(os.path.join(SRC, 'mixxer', 'assets', 'sim_paths.npz'))
    ao = simpaths.attractors()
    po = simpaths.pendulums()
    ok = ao.name == simpaths.ATT_OBJ and len(ao.data.vertices) == simpaths.ATT_N and \
        all(('p_' + k) in ao.data.attributes and ('n_' + k) in ao.data.attributes for k in simpaths.ATTRACTORS)
    rad = {}
    for k in simpaths.ATTRACTORS:
        p = Z['p_' + k].astype(np.float64)
        n = Z['n_' + k].astype(np.float64)
        tg = unit(np.gradient(p, axis=0))
        turn_n = np.degrees(np.arccos(np.clip((n[1:] * n[:-1]).sum(1), -1.0, 1.0))).max()
        turn_t = np.degrees(np.arccos(np.clip((tg[1:] * tg[:-1]).sum(1), -1.0, 1.0))).max()
        rad[k] = (round(float(np.percentile(np.linalg.norm(p, axis=1), 99.5)), 3),
                  round(float(np.abs(np.linalg.norm(n, axis=1) - 1.0).max()), 4),
                  round(float(np.abs((n * tg).sum(1)).max()), 3),
                  round(float(np.linalg.norm(np.diff(p, axis=0), axis=1).std() /
                              np.linalg.norm(np.diff(p, axis=0), axis=1).mean()), 3),
                  round(float(turn_n - turn_t), 2))
    check('the attractor paths: seven, 16384 points each, centred in a unit sphere, even steps, unit normals across '
          'the path that never turn more than the path does (no flips)',
          ok and all(abs(r[0] - 1.0) < 0.01 and r[1] < 1e-3 and r[2] < 0.02 and r[3] < 0.05 and r[4] <= 0.5
                     for r in rad.values()), rad)
    pe = Z['pend'].reshape(simpaths.PEND, -1, 3).astype(np.float64)
    spread = np.linalg.norm(pe - pe[:1], axis=2).max(axis=0)
    sp = [round(float(spread[int(t * simpaths.PEND_HZ)]), 4) for t in (1, 3, 8)]
    arm = np.linalg.norm(pe[:, :, [0, 2]], axis=2)
    check('the double pendulums: 24 let go a hair apart swing as one, then fan out (the butterfly effect)',
          len(po.data.vertices) == simpaths.PEND * simpaths.PEND_HZ * simpaths.PEND_SECS and sp[0] < 0.01 and
          sp[2] > 0.3 and float(arm.max()) <= 1.0001 and float(np.abs(pe[:, :, 1]).max()) == 0.0, sp,
          round(float(arm.max()), 4))
    n_me = len(bpy.data.meshes)
    again = (simpaths.attractors(), simpaths.pendulums())
    dc = bpy.data.collections.get(bake.DATA_COLL)
    check('... made once (asked again: the same objects), with the song\'s data, never rendered',
          again == (ao, po) and len(bpy.data.meshes) == n_me and dc is not None and ao.name in dc.objects and
          po.name in dc.objects and ao.hide_render and po.hide_render and
          ao.get('mx_paths_version') == simpaths.VERSION)
    if WHAT == 'build':
        raise SystemExit
    # ================================================================== on a waveform: every effect runs
    layers.clear_layers()
    scope = layers.add_layer('SCOPE', 'SimScope', inputs={'Shape': 'Line', 'Trails': 12, 'Hidden Lines': False})
    vm = layers.viz_mod(scope)
    for k in SIM:
        m = effects.add(scope, k)
        only(scope, (m,))
        out = []
        t = time.time()
        for f in (F, F + 7, F + 13):
            sc.frame_set(f)
            co, at = evx(scope)
            out.append((len(co), bool(np.isfinite(co).all()) if len(co) else False, 'mx_glow' in at))
        dt = (time.time() - t) / 3.0
        res['timing']['scope_' + k] = round(dt * 1000.0, 1)
        check('%s on a waveform: geometry every frame, no NaN, the glow kept' % k,
              all(n > 0 and ok and g for n, ok, g in out), out, '%.0f ms a frame' % (dt * 1000.0))
        wired = layers.get_input(m, 'Chan Data') == chan and layers.get_input(m, 'Start Frame') == start
        names = {i.name for i in layers._iface_inputs(m.node_group)}
        if 'Paths' in names:
            wired = wired and layers.get_input(m, 'Paths') == (ao if k == 'ATTRACTOR' else po)
        if 'FX Material' in names:
            wired = wired and layers.get_input(m, 'FX Material') == layers.get_input(vm, 'Material') and \
                layers.get_input(m, 'FX Material') is not None
        check('%s: wired to the song (Chan Data, Start Frame%s)' % (
            k, ', its paths' if 'Paths' in names else ', the visualizer\'s material' if 'FX Material' in names
            else ''), wired)
        effects.remove(scope, m)
    check('no drivers on the visualizer (nothing runs at render time)',
          scope.animation_data is None or not scope.animation_data.drivers)
    # ================================================================== each against the sum in numpy
    beat_f = find(lambda i: CH['kick'][i] >= 0.9)
    frames = [start + beat_f + 1, start + beat_f + 9, F + 31]

    def against(k, settings, ref, label, frames=frames, tol=2e-4):
        """Set the knobs, then at each frame compare the evaluated points with ref(P0, attrs, song frame, size ...)
        (the error as a share of the effect's size)."""
        m = effects.add(scope, k)
        for nm, v in settings.items():
            layers.set_input(m, nm, v)
        only(scope, (m,))
        worst, info_ = 0.0, []
        try:
            for f in frames:
                (P0, a0), (P1, a1) = pair(scope, m, f)
                ctr, lo, hi, _R = shape_of(P0)
                S = seen(lo, hi)
                got, want, extra = ref(P0, a0, P1, a1, float(f - start), ctr, lo, hi, S)
                err = float(np.abs(got - want).max()) / S
                worst = max(worst, err)
                info_.append((f, round(err, 6)) + tuple(extra))
        except Exception:
            log('ERROR', k, traceback.format_exc())
            worst = 1.0
        check(label, worst < tol, info_)
        effects.remove(scope, m)
        return worst

    # ------------------------------------------------------------------ Attractor
    def ref_att(path, Speed=0.15, Push=0.5, Span=0.05, Lag=0.8, Size=0.5, Wave=0.6, Turn=math.radians(1.5),
                push='kick_acc'):
        def ref(P0, a0, P1, a1, sf, ctr, lo, hi, R):
            u, a = a0['mx_u'], a0['mx_age']
            C0, ug, ag, inv = rings(P0, u, a)
            wave = row_wave(P0, a, C0, ag)
            C1 = np.stack([np.bincount(inv, P1[:, j]) for j in range(3)], 1) / np.bincount(inv)[:, None]
            beat = float(chv('beat', sf))
            pv = float(chv(push, sf)) if push == 'kick_acc' else 0.0
            s = pingpong((beat * Speed + pv * Push + ug - ag * Lag) * Span)
            n_ = simpaths.ATT_N
            pos, _, _, fr = interp(Z['p_' + path].astype(np.float64), s * (n_ - 1), n_)
            _, n0, n1, _ = interp(Z['n_' + path].astype(np.float64), s * (n_ - 1), n_)
            nrm = unit(n0 * (1.0 - fr) + n1 * fr)
            ang = beat * Turn
            c, s_ = math.cos(ang), math.sin(ang)
            rot = np.array([[c, -s_, 0.0], [s_, c, 0.0], [0.0, 0.0, 1.0]])
            want = ctr + (pos @ rot.T) * R * Size + (nrm @ rot.T) * (wave * Wave)[:, None]
            # diagnostics: the size and centre that fit best, and how far along the path the worst ring sits
            e = np.linalg.norm(C1 - want, axis=1) / R
            w = int(np.argmax(e))
            pr = pos @ rot.T
            kf = float(((C1 - ctr - (nrm @ rot.T) * (wave * Wave)[:, None]) * pr).sum() / (pr * pr).sum())
            P = Z['p_' + path].astype(np.float64)
            x = float(np.clip(s[w] * (n_ - 1), 0, n_ - 1.001))
            lo_, hi_ = max(int(x) - 40, 0), min(int(x) + 40, n_ - 2)
            fine = np.linspace(lo_, hi_, 8001)
            cand = interp(P, fine, n_)[0] @ rot.T * R * Size + ctr + (nrm[w] @ rot.T) * wave[w] * Wave
            best = fine[int(np.argmin(np.linalg.norm(cand - C1[w], axis=1)))]
            return C1, want, (len(C1), round(float(pv), 2), 'fit size %.2g' % (kf / (R * Size) - 1.0),
                              'worst u %.3f a %.3f idx %.2f best idx %.2f err %.4f' % (ug[w], ag[w], x, best, e[w]))
        return ref
    # (the beat count and kick total are 32-bit numbers in the hundreds: where along the path they put a line is
    # known to a few hundredths of a step, a few thousandths of its size)
    against('ATTRACTOR', {}, ref_att('lorenz'), 'Attractor: every line point on the Lorenz attractor where the beats '
                                                 'and kicks put it, the waveform riding its normal (to 0.3 %)',
            tol=3e-3)
    against('ATTRACTOR', {'Path': 'Thomas', 'Wave': 0.0, 'Turn': 0.0, 'Span': 0.2, 'Speed': 0.4},
            ref_att('thomas', Speed=0.4, Span=0.2, Wave=0.0, Turn=0.0),
            '... and on Thomas, a line covering a fifth of it (to 0.3 %)', tol=3e-3)
    # a kick pushes it on: the same line point a frame before a big kick and three after
    m = effects.add(scope, 'ATTRACTOR')
    for nm, v in (('Speed', 0.0), ('Wave', 0.0), ('Turn', 0.0)):
        layers.set_input(m, nm, v)
    only(scope, (m,))
    ka = CH['kick_acc']
    kf = find(lambda i: ka[i - 1] - ka[i - 6] < 1e-4 and ka[i + 5] - ka[i - 1] > 0.3)

    def centres(f):
        """Where on the attractor each line point is: its ring's centre against the visualizer's own centre and
        size that frame (they breathe a little with the waveform)."""
        (P0, _), (P1, a1) = pair(scope, m, f)
        ctr, lo, hi, R = shape_of(P0)
        return (rings(P1, a1['mx_u'], a1['mx_age'])[0] - ctr) / R
    Ca, Cb, Cc = centres(start + kf - 1), centres(start + kf + 5), centres(start + kf - 5)
    jump, calm = float(np.linalg.norm(Cb - Ca, axis=1).mean()), float(np.linalg.norm(Ca - Cc, axis=1).mean())
    check('... with Speed 0 only the kicks move it: one kick throws it along, between kicks it holds',
          kf is not None and jump > 0.05 and calm < 0.01 * jump, kf, round(jump, 4), round(calm, 6))
    effects.remove(scope, m)
    # ------------------------------------------------------------------ Chaos Pendulums
    T = simpaths.PEND_HZ * simpaths.PEND_SECS
    PE = Z['pend'].astype(np.float64)

    def ref_chaos(Speed=1.5, Trail=1.2, Pend=24, Size=0.6, Wave=0.6, RB=8.0):
        def ref(P0, a0, P1, a1, sf, ctr, lo, hi, R):
            u, a = a0['mx_u'], a0['mx_age']
            C0, ug, ag, inv = rings(P0, u, a)
            wave = row_wave(P0, a, C0, ag)
            C1 = np.stack([np.bincount(inv, P1[:, j]) for j in range(3)], 1) / np.bincount(inv)[:, None]
            bar = float(chv('bar', sf))
            bars_in = bar - math.floor(bar / RB) * RB
            tau = bars_in * Speed - (1.0 - ug) * Trail
            p = np.clip(np.floor(ag * (Pend - 1) + 0.5), 0, simpaths.PEND - 1)
            idx = p * T + np.clip(tau * simpaths.PEND_HZ, 0.0, T - 1.001)
            pos, p0, p1, fr = interp(PE, idx, simpaths.PEND * T)
            tn = unit(p1 - p0)
            nrm = unit(np.stack([tn[:, 2], np.zeros(len(tn)), -tn[:, 0]], 1))
            depth = np.stack([np.zeros(len(p)), (p - (simpaths.PEND - 1) / 2.0) * R * 0.004, np.zeros(len(p))], 1)
            pivot = ctr + np.array([0.0, 0.0, R * Size * effects_sim.PIVOT])
            want = pivot + pos * R * Size + depth + nrm * (wave * Wave)[:, None]
            heads = C1[ug > 0.999]
            return C1, want, (round(bars_in, 2), round(float(heads.std(0).sum() / R), 4))
        return ref
    early = find(lambda i: 0.3 < CH['bar'][i] % 8.0 < 0.4)
    late = find(lambda i: 4.6 < CH['bar'][i] % 8.0 < 4.8)
    w1 = against('CHAOS', {}, ref_chaos(), 'Chaos Pendulums: every line on its pendulum\'s path, its head where the '
                                           'swing has got to since the bar it was let go (exact)',
                 frames=[start + early, start + late, frames[2]])
    m = effects.add(scope, 'CHAOS')
    only(scope, (m,))
    hs = []
    for i in (early, late):
        (P0, _), (P1, a1) = pair(scope, m, start + i)
        C1, ug, ag, _ = rings(P1, a1['mx_u'], a1['mx_age'])
        heads = C1[ug > 0.999]
        S = seen(*shape_of(P0)[1:3])
        hx = heads[:, [0, 2]]                               # (in the swing's plane: they sit a hair apart in depth)
        hs.append(float(np.linalg.norm(hx - hx.mean(0), axis=1).max()) / S)
    check('... let go together they swing as one, then fan out', hs[0] < 0.05 * hs[1] and hs[1] > 0.2,
          [round(x, 4) for x in hs])
    effects.remove(scope, m)
    # ------------------------------------------------------------------ Pendulum Wave
    def ref_penwave(Amount=0.1, Rest=0.6, Cycle=4.0, Swings=10, Pend=15):
        def ref(P0, a0, P1, a1, sf, ctr, lo, hi, R):
            u = a0['mx_u']
            bar, mix = float(chv('bar', sf)), float(chv('mix', sf))
            tau = bar / Cycle - math.floor(bar / Cycle)
            bob = lambda i: np.cos((Swings + i) * tau * 2.0 * math.pi)
            if Pend > 0:                                # the line through the bobs, level at each
                xi = u * (Pend - 1)
                i0 = np.floor(np.minimum(xi, max(Pend - 1.0001, 0.0)))
                t = np.clip(xi - i0, 0.0, 1.0)
                w = t * t * (3.0 - 2.0 * t)
                th = bob(i0) * (1.0 - w) + bob(i0 + 1.0) * w
            else:
                th = bob(u * 15.0)
            k = th * Amount * R * (Rest + (1.0 - Rest) * mix)
            want = P0.copy()
            want[:, 2] += k
            return P1, want, (round(tau, 3), round(float(np.abs(k).max() / R), 4))
        return ref
    cyc0 = find(lambda i: CH['bar'][i] % 4.0 < 0.03)
    cyc5 = find(lambda i: 0.49 < (CH['bar'][i] % 4.0) / 4.0 < 0.51)
    against('PENWAVE', {}, ref_penwave(), 'Pendulum Wave: fifteen pendulums, each a swing a cycle faster than the '
                                          'last, the line through their bobs, lined up on the cycle\'s downbeat '
                                          '(exact)',
            frames=[start + cyc0, start + cyc5, frames[0]])
    against('PENWAVE', {'Pendulums': 0, 'Cycle': '8 Bars', 'Swings': 6}, ref_penwave(Cycle=8.0, Swings=6, Pend=0),
            '... and with every point its own, a smooth travelling wave (exact)')
    # ------------------------------------------------------------------ Cable Whip
    def ref_whip(Amount=0.15, Travel=10.0, Ring=3.0, Damp=0.25, Glow=1.5, held='Middle', H=64, K=36):
        def ref(P0, a0, P1, a1, sf, ctr, lo, hi, R):
            u = a0['mx_u']
            w = Ring * 2.0 * math.pi / FPS
            kk = np.arange(K, dtype=np.float64)
            wt = np.exp(-w * kk * Damp) * np.sin(w * kk)
            hist = np.array([float((wt * chv('kick', sf - d - kk)).sum()) for d in range(H)])
            dist = {'Middle': np.abs(u - 0.5) * 2.0, 'Start': u, 'End': 1.0 - u}[held]
            D = dist * Travel
            d0 = np.floor(D).astype(np.int64)
            fr = D - d0
            r = (hist[np.clip(d0, 0, H - 1)] * (1.0 - fr) + hist[np.clip(d0 + 1, 0, H - 1)] * fr) * 0.45
            want = P0.copy()
            want[:, 2] += r * Amount * R
            g0, g1 = a0.get('mx_glow'), a1.get('mx_glow')
            ok_g = g0 is not None and g1 is not None and \
                float(np.abs(g1[g0 > 0.02] / g0[g0 > 0.02] - (1.0 + np.abs(r) * Glow)[g0 > 0.02]).max()) < 1e-3
            return P1, want, (round(float(np.abs(r).max()), 3), 'glow ok' if ok_g else 'GLOW WRONG')
        return ref
    wk = find(lambda i: CH['kick'][i] >= 0.9 and CH['kick'][i - 1] < 0.5)
    against('WHIP', {}, ref_whip(), 'Cable Whip: the kick rings it like a cable held in the middle, the ring running '
                                    'out to the ends, lit where it moves (exact)',
            frames=[start + wk + 1, start + wk + 6, start + wk + 14])
    against('WHIP', {'Held At': 'Start', 'Travel': 24.0, 'Ring': 1.5}, ref_whip(Travel=24.0, Ring=1.5, held='Start'),
            '... held at its start, slower and further (exact)', frames=[start + wk + 4, start + wk + 20])
    m = effects.add(scope, 'WHIP')
    layers.set_input(m, 'React To', 'None')
    only(scope, (m,))
    (P0, _), (P1, _) = pair(scope, m, start + wk + 3)
    check('... with nothing plucking it, it hangs still', float(np.abs(P1 - P0).max()) < 1e-6)
    effects.remove(scope, m)
    # ------------------------------------------------------------------ Kelp Sway
    def ref_kelp(Amount=0.25, Rest=0.35, Lag=10.0, Swell=4.0, Bend=1.6, axis=2):
        def ref(P0, a0, P1, a1, sf, ctr, lo, hi, R):
            u = a0['mx_u']
            fd = sf - u * Lag
            sway = np.sin(2.0 * math.pi * chv('beat', fd) / Swell) * (Rest + (1.0 - Rest) * chv('bass', fd))
            k = sway * Amount * R * u ** Bend
            want = P0.copy()
            want[:, axis] += k
            held = float(np.abs(P1 - P0)[u < 1e-6].max()) if (u < 1e-6).any() else -1.0
            return P1, want, ('held end moves %.2g' % held,)
        return ref
    against('KELP', {}, ref_kelp(), 'Kelp Sway: held at its start, swaying with the swell and the bass, its far end '
                                    'lagging and swinging wider (exact; the held end still)')
    # ------------------------------------------------------------------ Chladni
    def ref_chladni(Amount=0.08, Rest=0.3, Speed=2.0, Sand=6.0, Width=0.08, plate='Auto', every='Bar'):
        def ref(P0, a0, P1, a1, sf, ctr, lo, hi, R):
            u = a0['mx_u']
            bar, beat, bass = float(chv('bar', sf)), float(chv('beat', sf)), float(chv('bass', sf))
            amp = Rest + (1.0 - Rest) * bass
            clock = {'Bar': bar, 'Beat': beat}[every]
            n, m_ = effects_sim.MODES[int(math.floor(clock)) % len(effects_sim.MODES)]
            ex = np.maximum(hi - lo, 1e-4)
            x, y = (P0[:, 0] - lo[0]) / ex[0], (P0[:, 1] - lo[1]) / ex[1]
            a2 = (np.cos(n * math.pi * x) * np.cos(m_ * math.pi * y) -
                  np.cos(m_ * math.pi * x) * np.cos(n * math.pi * y)) * 0.5
            a1_ = np.sin(n * math.pi * u)
            deep = (hi - lo)[1] > 0.25 * (hi - lo)[0]
            use_plate = deep if plate == 'Auto' else plate == 'Plate'
            A = a2 if use_plate else a1_
            vib = math.cos(2.0 * math.pi * beat * Speed)
            want = P0.copy()
            want[:, 2] += A * vib * Amount * R * amp
            sand = 1.0 - smoothstep(np.abs(A), 0.0, Width)
            g0, g1 = a0.get('mx_glow'), a1.get('mx_glow')
            sel = g0 > 0.02
            ge = float(np.abs(g1[sel] / g0[sel] - (1.0 + sand * Sand * (0.3 + 0.7 * amp))[sel]).max())
            return P1, want, ((n, m_), 'plate' if use_plate else 'string', 'glow err %.1g' % ge,
                              'still where it glows' if ge < 1e-3 else 'GLOW WRONG')
        return ref
    against('CHLADNI', {}, ref_chladni(), 'Chladni: a new resonance every bar, standing waves over the plate, the '
                                          'still nodal lines glowing like sand (exact)')
    against('CHLADNI', {'Plate': 'String', 'Next Mode': 'Beat'}, ref_chladni(plate='String', every='Beat'),
            '... as a string: its modes along each line (exact)', frames=frames[:2])
    # ------------------------------------------------------------------ Wind Gusts
    def ref_gusts(Amount=0.1, Rest=0.3, Every=2.0, Cross=2.0, Width=0.15, Ring=1.0, Damp=0.1, Glow=1.5):
        def ref(P0, a0, P1, a1, sf, ctr, lo, hi, R):
            beat, energy = float(chv('beat', sf)), float(chv('energy', sf))
            c = (P0[:, 0] - lo[0]) / max(hi[0] - lo[0], 1e-4)
            uu = beat / Every - math.floor(beat / Every)
            tot = np.zeros(len(c))
            for gi in range(4):
                front = (uu + gi) * Every / Cross
                ahead = 1.0 - smoothstep(c - front, 0.0, Width)
                wt = np.maximum(front - c, 0.0) * Cross * Ring * 2.0 * math.pi
                ring = np.exp(-wt * Damp) * np.cos(wt)
                tot += np.where(c > front, ahead, ring)
            tot = np.clip(tot, -1.5, 1.5)
            amp = Rest + (1.0 - Rest) * energy
            want = P0.copy()
            want[:, 2] += tot * Amount * R * amp
            g0, g1 = a0.get('mx_glow'), a1.get('mx_glow')
            sel = g0 > 0.02
            ge = float(np.abs(g1[sel] / g0[sel] - (1.0 + np.maximum(tot, 0.0) * Glow * amp)[sel]).max())
            return P1, want, (round(uu, 2), 'glow ok' if ge < 1e-3 else 'GLOW WRONG %.2g' % ge)
        return ref
    against('GUSTS', {}, ref_gusts(), 'Wind Gusts: gust patches race across, lifting and lighting the lines; behind '
                                      'each they ring and settle (exact)')
    # ------------------------------------------------------------------ Curl Flow
    m = effects.add(scope, 'CURL')
    only(scope, (m,))
    cm = []
    for i in (find(lambda i: CH['mix'][i] < 0.25), find(lambda i: CH['mix'][i] > 0.8)):
        (P0, _), (P1, _) = pair(scope, m, start + i)
        R = seen(*shape_of(P0)[1:3])
        L = 0.15 * R * (0.25 + 0.75 * float(CH['mix'][i]))
        d = np.linalg.norm(P1 - P0, axis=1)
        cm.append((round(float(CH['mix'][i]), 2), round(float(d.max() / L), 4), round(float(d.mean() / L), 3),
                   round(float(d.mean()), 4)))
    check('Curl Flow: carried along the flow, never further than the music says, mostly all the way',
          all(x[1] <= 1.001 and x[2] > 0.8 for x in cm), cm)
    check('... further when it is loud', cm[1][3] > 1.5 * cm[0][3], cm)
    layers.set_input(m, 'Amount', 0.0)
    (P0, _), (P1, _) = pair(scope, m, F)
    check('... Amount 0: the waveform as it was', float(np.abs(P1 - P0).max()) < 1e-6)
    effects.remove(scope, m)
    # ------------------------------------------------------------------ Flow Trails
    m = effects.add(scope, 'TRAILS')
    only(scope, (m,))
    tl = []
    for i in (find(lambda i: CH['mix'][i] < 0.25), find(lambda i: CH['mix'][i] > 0.8)):
        (P0, a0), (P1, a1) = pair(scope, m, start + i)
        n0 = len(P0)
        R = seen(*shape_of(P0)[1:3])
        add = len(P1) - n0
        first = float(np.abs(P1[:n0] - P0).max()) < 1e-6
        Q = (P1[n0:] if first else P1[:add]).reshape(160, 24, 5, 3).mean(axis=2)
        lens = np.linalg.norm(np.diff(Q, axis=1), axis=2).sum(1)
        want = 0.4 * R * (0.25 + 0.75 * float(CH['mix'][i]))
        root = max(float(np.linalg.norm(P0 - q, axis=1).min()) for q in Q[:, 0])
        tl.append((add, round(float(lens.max() / want), 4), round(float(np.median(lens) / want), 4),
                   round(root / R, 6), round(float(lens.mean()), 4)))
    check('Flow Trails: 160 trails of 24 points, as long as the music says (shorter only where the flow fades), '
          'rooted on the lines', all(x[0] == 160 * 24 * 5 and x[1] <= 1.001 and x[2] > 0.9 and x[3] < 1e-5
                                      for x in tl), tl)
    check('... longer when it is loud', tl[1][4] > 1.5 * tl[0][4], [x[4] for x in tl])
    effects.remove(scope, m)
    # ------------------------------------------------------------------ Tesla Arcs
    m = effects.add(scope, 'TESLA')
    only(scope, (m,))
    hit = find(lambda i: CH['kick'][i] >= 0.9)
    calm = find(lambda i: CH['kick'][i] < 0.05 and CH['kick'][i - 1] < 0.05)
    (P0, _), (P1, a1) = pair(scope, m, start + hit)
    n0 = len(P0)
    R = seen(*shape_of(P0)[1:3])
    add = len(P1) - n0
    first = add > 0 and float(np.abs(P1[:n0] - P0).max()) < 1e-6
    arcs = (P1[n0:] if first else P1[:max(add, 0)]).reshape(-1, 16, 4, 3).mean(axis=2) if add > 0 else None
    roots = ends = None
    if arcs is not None and len(arcs) == 18:
        main = arcs[0::3]
        roots = max(float(np.linalg.norm(P0 - q, axis=1).min()) for q in main[:, 0]) / R
        ends = np.linalg.norm(main[:, -1] - main[:, 0], axis=1) / R
    check('Tesla Arcs: on a kick six arcs and their forks, struck from the lines, no further than they reach',
          add == 6 * 3 * 16 * 4 and roots is not None and roots < 1e-5 and
          float(ends.max()) <= 0.5 * 1.001 and float(ends.min()) >= 0.5 * 0.3 * 0.999, add, roots,
          None if ends is None else np.round(ends, 3).tolist())
    (P0, _), (P1, _) = pair(scope, m, start + calm)
    check('... none between hits', len(P1) == len(P0), len(P1) - len(P0))
    layers.set_input(m, 'React To', 'Mix')
    fl = find(lambda i: (i % 2 == 0) and CH['mix'][i] > 0.4 and CH['mix'][i + 1] > 0.4 and CH['mix'][i + 2] > 0.4)
    picks = []
    for d in (0, 1, 2):
        (P0, _), (P1, _) = pair(scope, m, start + fl + d)
        n0 = len(P0)
        first = float(np.abs(P1[:n0] - P0).max()) < 1e-6
        A = (P1[n0:] if first else P1[:len(P1) - n0]).reshape(-1, 16, 4, 3).mean(axis=2)[0::3, 0]
        picks.append([int(np.argmin(np.linalg.norm(P0 - q, axis=1))) for q in A])
    check('... a strike holds two frames on the same points of the lines, then strikes somewhere else',
          picks[0] == picks[1] and picks[2] != picks[0], picks)
    effects.remove(scope, m)
    # ================================================================== kept: rewired, My Looks
    m = effects.add(scope, 'ATTRACTOR')
    layers.set_input(m, 'Paths', None)
    layers.rewire_all()
    ok1 = layers.get_input(m, 'Paths') == ao
    bpy.data.objects.remove(ao)
    layers.set_input(m, 'Paths', None)
    layers.rewire_all()
    ao = bpy.data.objects.get(simpaths.ATT_OBJ)
    check('rewiring gives a Sim Lab effect its paths back (made again if they went missing)',
          ok1 and ao is not None and layers.get_input(m, 'Paths') == ao and len(ao.data.vertices) == simpaths.ATT_N)
    layers.set_input(m, 'Path', 'Halvorsen')
    layers.set_input(m, 'Span', 0.11)
    m2 = effects.add(scope, 'TRAILS')
    layers.set_input(m2, 'Trails', 77)
    d = presets.capture(sc)
    L0 = next(x for x in d['layers'] if x['name'] == 'SimScope')
    check('My Looks saves the Sim Lab effects in order', [s['group'] for s in L0.get('stack', [])] ==
          [effects.group_of('ATTRACTOR'), effects.group_of('TRAILS')], [s['group'] for s in L0.get('stack', [])])
    presets.apply(sc, d)
    lay2 = next(o for o in layers.layer_objects() if o.name.startswith('MX_SimScope'))
    am = next((x for x in effects.fx_mods(lay2) if effects.kind_of(x) == 'ATTRACTOR'), None)
    tm = next((x for x in effects.fx_mods(lay2) if effects.kind_of(x) == 'TRAILS'), None)
    check('... and puts them back, knobs, paths and material and all',
          am is not None and tm is not None and layers.get_input(am, 'Path') == 'Halvorsen' and
          abs(layers.get_input(am, 'Span') - 0.11) < 1e-6 and layers.get_input(am, 'Paths') == ao and
          layers.get_input(tm, 'Trails') == 77 and
          layers.get_input(tm, 'FX Material') == layers.get_input(layers.viz_mod(lay2), 'Material'))
    # ================================================================== the panel
    from mixxer import ui
    layers.clear_layers()
    layers.add_layer('SCOPE', 'SimPanel')
    sc.mixxer.active_layer = 0
    P = type('P', (), {})()
    P.layout = _L()
    ui.draw_layer_fx(P, bpy.context)
    tx = P.layout.texts()
    want = ['Add: Sim Lab'] + [effects.EFFECTS[k][0] for k in SIM]
    check('the panel: an Add button for each Sim Lab effect, under Sim Lab', all(w in tx for w in want),
          [w for w in want if w not in tx])
    r1 = bpy.ops.mixxer.layer_fx_add(kind='KELP')
    check('... and its button adds it', r1 == {'FINISHED'} and
          [effects.kind_of(x) for x in effects.fx_mods(layers.layer_objects()[0])] == ['KELP'])
    # ================================================================== timing on a Look
    layers.apply_look('RIBBONS')
    objs = layers.layer_objects()
    sc.frame_set(F)
    t = time.time()
    for f in range(F, F + 12):
        sc.frame_set(f)
    base_ms = (time.time() - t) / 12.0 * 1000.0
    for k in SIM:
        ms = [effects.add(o, k) for o in objs]
        sc.frame_set(F - 1)
        t = time.time()
        for f in range(F, F + 12):
            sc.frame_set(f)
        res['timing']['ribbons_' + k] = round((time.time() - t) / 12.0 * 1000.0 - base_ms, 1)
        for o, m in zip(objs, ms):
            effects.remove(o, m)
    log('timing: Waveform Ribbons alone %.0f ms a frame; each effect adds (ms)' % base_ms,
        {k: res['timing']['ribbons_' + k] for k in SIM})
    worst = max(res['timing']['ribbons_' + k] for k in SIM)
    check('every Sim Lab effect plays live on Waveform Ribbons (adds under 40 ms a frame here)', worst < 40.0,
          round(worst, 1))
    if WHAT == 'checks':
        raise SystemExit
    # ================================================================== renders: each on a line Look
    SHOW = {'CURL': 'SPIRAL', 'TRAILS': 'SCOPE', 'ATTRACTOR': 'RIBBONS', 'CHAOS': 'WALL', 'PENWAVE': 'DUO',
            'WHIP': 'CROSS', 'KELP': 'STEMS', 'CHLADNI': 'LINES', 'GUSTS': 'RIBBONS', 'TESLA': 'EKG'}
    fk = start + find(lambda i: CH['kick'][i] >= 0.9 and CH['hats'][i] > 0.2) + 1
    for k in SIM:
        look = SHOW[k]
        try:
            layers.apply_look(look)
            sc.frame_set(fk)
            p = os.path.join(OUT, 'sim_%s_off.png' % k)
            sc.render.filepath = p
            bpy.ops.render.render(write_still=True)
            res['renders'][k + '_off'] = img_stats(p)
            for o in layers.layer_objects():
                if o.get('mx_style') != 'PYRO':
                    effects.add(o, k)
            sc.frame_set(fk)
            p = os.path.join(OUT, 'sim_%s_on.png' % k)
            sc.render.filepath = p
            bpy.ops.render.render(write_still=True)
            res['renders'][k + '_on'] = img_stats(p)
            log('render', k, look, res['renders'][k + '_off'], res['renders'][k + '_on'])
        except Exception:
            tb = traceback.format_exc()
            log('ERROR render', k, tb)
            res['errors'].append(('render ' + k, tb))
    res['values']['render_frame'] = fk
except SystemExit:
    pass
except Exception:
    tb = traceback.format_exc()
    log('ERROR', tb)
    res['errors'].append(('main', tb))
fails = [k for k, v in res['checks'].items() if not v]
json.dump(res, open(os.path.join(OUT, 'result.json'), 'w'), indent=1, default=str)
log('RESULT', 'PASS' if not fails and not res['errors'] else 'FAIL', '%d checks, %d failed' % (len(res['checks']),
                                                                                              len(fails)),
    fails, len(res['errors']))
