"""Background test for the Visualizer Effects (viz/effects.py): Ducky 3D's and CGMatter's audio-reactive techniques
stacked on any visualizer. Each effect's group builds clean; each does what it says on a real song's channels
(measured on the evaluated geometry with the effect on and off at the same frame); the stack is wired, kept by
My Looks, rebuilt with its knobs, watched for slider edits and drawn in its panel. Renders each effect on the Look
it suits, with and without it.

Blender -b --factory-startup --python bl_vizfx.py -- <src> <analysis_dir> <out_dir> [render_pct] [what]
what: all (default) | build | checks | renders. The analysis folder is copied into out_dir first.
Writes fx_<KEY>_off.png / fx_<KEY>_on.png, result.json.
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
    print('MXFX', *a, flush=True)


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
    return {'lum': round(float(lum.mean()), 4), 'p995': round(float(np.percentile(lum, 99.5)), 3),
            'clip': round(float((lum > 0.98).mean()), 4)}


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


def ev(o):
    """The evaluated mesh: positions and the light attributes."""
    dg = bpy.context.evaluated_depsgraph_get()
    e = o.evaluated_get(dg)
    me = e.to_mesh()
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get('co', co)
    at = {}
    for nm in ('mx_glow', 'mx_val'):
        a = me.attributes.get(nm)
        if a is not None and a.domain == 'POINT':
            v = np.empty(n, np.float32)
            a.data.foreach_get('value', v)
            at[nm] = v
    names = sorted(a.name for a in me.attributes)
    e.to_mesh_clear()
    return co.reshape(-1, 3), at, names


def pair(o, m, f):
    """(off, on): the visualizer at frame f without the effect and with it."""
    sc = bpy.context.scene
    sc.frame_set(f)
    m.show_viewport = False
    o.update_tag()
    off = ev(o)
    m.show_viewport = True
    o.update_tag()
    on = ev(o)
    return off, on


def glow_ratio(off, on):
    """Glow with the effect over glow without, where the visualizer glows at all (its dark parts, a curtain or a
    bar's foot, stay dark whatever an effect does)."""
    g0 = off[1].get('mx_glow')
    g1 = on[1].get('mx_glow')
    if g0 is None or g1 is None or len(g0) != len(g1):
        return None
    r = g1 / np.maximum(g0, 1e-6)
    r[g0 < 0.02] = np.nan
    return r


def only(o, keep=()):
    """Turn every effect on o off but `keep`."""
    from mixxer.viz import effects
    for m in effects.fx_mods(o):
        m.show_viewport = m in keep


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, presets, watch
    from mixxer.viz import balls, effects, groups, layers, scene as stage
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

    def arr(name):
        a = chan.data.attributes.get(name)
        if a is None:
            return None
        v = np.empty(len(a.data), np.float32)
        a.data.foreach_get('value', v)
        return v
    CH = {k: arr('ch_' + k) for k in ('kick', 'hats', 'bass', 'energy', 'beat', 'bar', 'kick_acc', 'mix')}
    log('channels', {k: (None if v is None else (len(v), round(float(v.min()), 3), round(float(v.max()), 3)))
                     for k, v in CH.items()})
    secs = info.get('sections', [])
    drop = next((s for s in secs if s.get('drop_start') or s.get('label') == 'Drop'),
                secs[len(secs) // 2] if secs else None)
    i0 = int(((drop['start'] + 2.0) if drop else 40.0) * fps)        # song frames from here on
    N = len(CH['kick'])

    def find(cond, lo=None, hi=None):
        lo = i0 if lo is None else lo
        hi = N - 2 if hi is None else hi
        for i in range(max(lo, 30), hi):
            if cond(i):
                return i
        for i in range(30, N - 2):
            if cond(i):
                return i
        return None
    F = start + i0
    V24 = [k for _, ks in effects.GROUPS[:2] for k in ks]      # Ducky 3D's and CGMatter's (bl_simfx: the Sim Lab's)
    log('song', info.get('bpm'), 'fps', fps, 'start', start, 'frames', N, 'drop song frame', i0)
    # ================================================================== the groups build clean
    for k in V24:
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
        check('%s: its group builds, every link valid' % k, not bad and t.get('mx_version') == effects.FX_VERSION,
              bad[:4])
        check('%s: every menu has its choices' % k, not nomenu, nomenu)
    ic = bpy.types.UILayout.bl_rna.functions['label'].parameters['icon'].enum_items.keys()
    badi = [(k, e[2]) for k, e in effects.EFFECTS.items() if e[2] not in ic]
    check('every effect\'s icon exists', not badi, badi)
    check('Ducky 3D and CGMatter, five and seven effects (then the Sim Lab\'s)',
          [a for a, _ in effects.GROUPS][:2] == ['Ducky 3D', 'CGMatter'] and
          [len(x) for _, x in effects.GROUPS][:2] == [5, 7] and set(effects.ORDER) == set(effects.EFFECTS) and
          effects.ORDER[:12] == V24)
    check('the groups are registered with the visualizers\' (rebuilt on a new version)',
          all(effects.group_of(k) in groups.BUILDERS for k in effects.ORDER))
    if WHAT == 'build':
        raise SystemExit
    # ================================================================== on a visualizer: every effect runs
    layers.clear_layers()
    scope = layers.add_layer('SCOPE', 'FxScope')
    for k in V24:
        m = effects.add(scope, k)
        only(scope, (m,))
        out = []
        t = time.time()
        for f in (F, F + 7, F + 13):
            sc.frame_set(f)
            co, at, names = ev(scope)
            out.append((len(co), bool(np.isfinite(co).all()) if len(co) else False, 'mx_glow' in at))
        dt = (time.time() - t) / 3.0
        res['timing']['scope_' + k] = round(dt * 1000.0, 1)
        check('%s on a waveform: geometry every frame, no NaN, the glow kept' % k,
              all(n > 0 and ok and g for n, ok, g in out), out, '%.0f ms a frame' % (dt * 1000.0))
        check('%s: wired to the song (Chan Data, Start Frame)' % k, layers.get_input(m, 'Chan Data') == chan and
              layers.get_input(m, 'Start Frame') == start)
        effects.remove(scope, m)
    check('no drivers on the visualizer (nothing runs at render time)',
          scope.animation_data is None or not scope.animation_data.drivers)
    # ------------------------------------------------------------------ the hidden-line curtains are not the shape
    rib = layers.add_layer('SCOPE', 'FxRibbons', inputs={'Shape': 'Line', 'Trails': 12, 'Hidden Lines': True})

    def curtain_faces(o):
        dg = bpy.context.evaluated_depsgraph_get()
        e = o.evaluated_get(dg)
        me = e.to_mesh()
        idx = [i for i, mt in enumerate(me.materials) if mt is not None and mt.name == 'MX_Black']
        n = sum(1 for p in me.polygons if p.material_index in idx) if idx else 0
        e.to_mesh_clear()
        return n
    m = effects.add(rib, 'ZOOM')
    check('an effect gets the curtains\' material (set by Mixxer)', layers.get_input(m, 'Curtain Material') ==
          bpy.data.materials.get('MX_Black'))
    a, b = pair(rib, m, F)
    lit = a[1]['mx_glow'] > 0.5
    n0 = len(a[0])
    ok = len(b[0]) == 4 * n0 and lit.any() and not lit.all()
    dev = 1.0
    if ok:
        c0 = a[0][lit].mean(axis=0)
        R = 0.5 * float(np.linalg.norm(a[0][lit].max(axis=0) - a[0][lit].min(axis=0)))
        dev = max(float(np.linalg.norm(b[0][j * n0:(j + 1) * n0][lit].mean(axis=0) - c0)) for j in range(4)) / R
    check('the hidden-line curtains are not the shape: Zoom Echoes scale round the lines', ok and dev < 0.02,
          round(dev, 4), int((~lit).sum()), 'curtain points')
    effects.remove(rib, m)
    m = effects.add(rib, 'SPHERE', {'Rest': 1.0, 'Amount': 1.0})
    sc.frame_set(F)
    m.show_viewport = False
    rib.update_tag()
    c_off = curtain_faces(rib)
    m.show_viewport = True
    rib.update_tag()
    c_on = curtain_faces(rib)
    check('Sphere Morph: the curtains go while it pulls in (they would tear across the ball)', c_off > 0 and c_on == 0,
          c_off, c_on)
    effects.remove(rib, m)
    m = effects.add(rib, 'DRAW', {'Along': 'Width'})
    cc = []
    for i in (find(lambda i: 0.08 < (CH['bar'][i] - math.floor(CH['bar'][i])) < 0.12),
              find(lambda i: 0.55 < (CH['bar'][i] - math.floor(CH['bar'][i])) < 0.7)):
        sc.frame_set(start + i)
        rib.update_tag()
        cc.append(curtain_faces(rib))
    check('Draw On: the curtains wait for the whole drawing', cc[0] == 0 and cc[1] == c_off, cc, c_off)
    effects.remove(rib, m)
    layers.remove_layer(rib)
    # ------------------------------------------------------------------ the subjects: bars (pieces), an orb, a terrain
    layers.clear_layers()
    lay = layers.add_layer('SPECTRUM', 'FxBars', inputs={'Mode': 'Bars'})
    orb = layers.add_layer('ORB', 'FxOrb', loc=(0.0, 0.0, 2.0))
    terr = layers.add_layer('SPECTRUM', 'FxTerrain', loc=(0.0, 0.0, -4.0), inputs={'Mode': 'Terrain'})
    sc.frame_set(F)
    log('subjects', 'bars verts', len(ev(lay)[0]), 'orb verts', len(ev(orb)[0]), 'terrain verts', len(ev(terr)[0]))
    kick, hats, bass, energy, beat, bar, kacc = (CH[k] for k in ('kick', 'hats', 'bass', 'energy', 'beat', 'bar',
                                                                 'kick_acc'))

    def frac(x):
        return x - math.floor(x)
    # ------------------------------------------------------------------ Pump a Few
    m = effects.add(lay, 'PUMP')
    ihi = find(lambda i: kick[i] >= 0.9)
    ilo = find(lambda i: kick[i] < 0.015 and kick[i - 1] < 0.015)
    (o0, o1) = pair(lay, m, start + ihi)
    mv = np.linalg.norm(o1[0] - o0[0], axis=1) > 1e-4
    gl = glow_ratio(o0, o1)
    fr = float(mv.mean())
    check('Pump a Few: on a kick a few pieces jump (about 12 % of them)', 0.04 < fr < 0.25, round(fr, 3),
          'kick', round(float(kick[ihi]), 2))
    check('... and flare (the jumping ones brighter)', gl is not None and float(np.nanmean(gl[mv])) > 2.0 and
          float(np.nanmax(np.abs(gl[~mv] - 1.0))) < 1e-3, round(float(np.nanmean(gl[mv])), 2) if gl is not None
          else None)
    p1, p2 = pair(lay, m, start + ilo)
    check('... and nothing moves between hits', float(np.abs(p2[0] - p1[0]).max()) < 1e-5,
          float(np.abs(p2[0] - p1[0]).max()), 'kick', round(float(kick[ilo]), 3))
    ihi2 = find(lambda i: kick[i] >= 0.9 and math.floor(beat[i]) > math.floor(beat[ihi]) + 1, lo=ihi + 1)
    q0, q1 = pair(lay, m, start + ihi2)
    mv2 = np.linalg.norm(q1[0] - q0[0], axis=1) > 1e-4
    same = len(q0[0]) == len(o0[0])
    jac = float((mv & mv2).sum()) / max(float((mv | mv2).sum()), 1.0) if same else 0.0
    check('... a new few on another beat', same and jac < 0.5, round(jac, 3))
    effects.remove(lay, m)
    m = effects.add(orb, 'PUMP')
    (o0, o1) = pair(orb, m, start + ihi)
    mvo = float((np.linalg.norm(o1[0] - o0[0], axis=1) > 1e-4).mean())
    check('Pump a Few on an orb (one piece): patches bulge out', 0.01 < mvo < 0.6, round(mvo, 3))
    effects.remove(orb, m)
    # ------------------------------------------------------------------ Only a Few Lit
    m = effects.add(lay, 'FEWLIT')
    ehi = find(lambda i: energy[i] >= float(np.percentile(energy, 97)))
    elo = find(lambda i: energy[i] <= float(np.percentile(energy, 5)), lo=30)
    shares = []
    for i in (elo, ehi):
        a, b = pair(lay, m, start + i)
        r = glow_ratio(a, b)
        r = r[np.isfinite(r)]
        shares.append((round(float((r > 0.5).mean()), 3), round(float(energy[i]), 2)))
    lo_, hi_ = layers.get_input(m, 'Least'), layers.get_input(m, 'Most')
    exp_hi = lo_ + (hi_ - lo_) * float(energy[ehi])
    check('Only a Few Lit: more pieces lit the louder it is', shares[1][0] > shares[0][0] + 0.08 and
          abs(shares[1][0] - exp_hi) < 0.15, shares, 'expected at the loud one', round(exp_hi, 2))
    effects.remove(lay, m)
    # ------------------------------------------------------------------ Twinkle
    m = effects.add(orb, 'TWINKLE')
    hhi = find(lambda i: hats[i] >= 0.8)
    hlo = find(lambda i: hats[i] < 0.01)
    tw = []
    for i in (hlo, hhi):
        a, b = pair(orb, m, start + i)
        r = glow_ratio(a, b)
        tw.append(round(float((r[np.isfinite(r)] > 2.0).mean()), 3))
    check('Twinkle: the hats make more of them', tw[1] > tw[0] * 1.5 and tw[1] > 0.05, tw)
    effects.remove(orb, m)
    # ------------------------------------------------------------------ Bass Warp
    m = effects.add(orb, 'BASSWARP')
    bhi = find(lambda i: bass[i] >= float(np.percentile(bass, 95)))
    blo = find(lambda i: bass[i] <= float(np.percentile(bass, 10)), lo=30)
    dd = []
    for i in (blo, bhi):
        a, b = pair(orb, m, start + i)
        dd.append(round(float(np.linalg.norm(b[0] - a[0], axis=1).mean()), 4))
    check('Bass Warp: the bass warps it more', dd[1] > dd[0] * 1.3 and dd[0] > 0.0, dd,
          [round(float(bass[blo]), 2), round(float(bass[bhi]), 2)])
    effects.remove(orb, m)
    # ------------------------------------------------------------------ Beat Spin: a turn per bar, eased
    m = effects.add(orb, 'SPIN', {'Nudge': 0.0, 'Drift': 0.0})
    angs = []
    for i in (find(lambda i: 0.15 < frac(bar[i]) < 0.3), find(lambda i: 0.55 < frac(bar[i]) < 0.7)):
        a, b = pair(orb, m, start + i)
        c = a[0].mean(axis=0)
        u, v = a[0][:, :2] - c[:2], b[0][:, :2] - c[:2]
        far = np.linalg.norm(u, axis=1) > 0.5 * np.linalg.norm(u, axis=1).max()
        got = np.degrees(np.arctan2(u[far, 0] * v[far, 1] - u[far, 1] * v[far, 0], (u[far] * v[far]).sum(axis=1)))
        bb = float(bar[i])
        want = 90.0 * (math.floor(bb) + 1.0 - (1.0 - frac(bb)) ** 4)
        d = (float(np.median(got)) - want + 180.0) % 360.0 - 180.0
        angs.append((round(float(np.median(got)), 2), round(want % 360.0, 2), round(d, 3)))
    check('Beat Spin: turned 90 degrees a bar, landing early in the bar', all(abs(x[2]) < 0.5 for x in angs), angs)
    effects.remove(orb, m)
    # ------------------------------------------------------------------ Pulse Travel: the swell runs along it
    m = effects.add(terr, 'PULSE', {'Along': 'Width', 'Rest': 1.0})
    pp = []
    for i in (find(lambda i: 0.3 < frac(beat[i]) < 0.4), find(lambda i: 0.6 < frac(beat[i]) < 0.7)):
        a, b = pair(terr, m, start + i)
        r = glow_ratio(a, b)
        x = a[0][:, 0]
        cx = (x - x.min()) / max(float(x.max() - x.min()), 1e-6)
        top = np.nan_to_num(r, nan=1.0) > 1.0 + 0.8 * (float(np.nanmax(r)) - 1.0)
        want = frac(float(beat[i])) * 1.3 - 0.15
        pp.append((round(float(cx[top].mean()), 3), round(want, 3)))
    check('Pulse Travel: the pulse is where the beat says, and moves on', all(abs(g - w) < 0.06 for g, w in pp) and
          pp[1][0] > pp[0][0], pp)
    effects.remove(terr, m)
    # ------------------------------------------------------------------ Sphere Morph
    m = effects.add(terr, 'SPHERE', {'Rest': 1.0, 'Amount': 1.0, 'Into': 'Ball'})
    a, b = pair(terr, m, F)
    c0 = a[0].mean(axis=0)
    R0 = 0.5 * float(np.linalg.norm(a[0].max(axis=0) - a[0].min(axis=0)))
    out = np.linalg.norm(a[0] - c0, axis=1) > 0.3 * R0             # (the middle stays put)
    dist = np.linalg.norm(b[0][out] - c0, axis=1)
    check('Sphere Morph: all the way, every point outside the middle on one ball', float(dist.std() / dist.mean())
          < 0.01, round(float(dist.std() / dist.mean()), 5), round(float(out.mean()), 3))
    line = layers.add_layer('SCOPE', 'FxLine', inputs={'Shape': 'Line', 'Trails': 1})
    ml = effects.add(line, 'SPHERE', {'Rest': 1.0, 'Amount': 1.0})
    a2, b2 = pair(line, ml, F)
    L0 = float(a2[0][:, 0].max() - a2[0][:, 0].min())
    i_l, i_r = int(np.argmin(a2[0][:, 0])), int(np.argmax(a2[0][:, 0]))
    gap = float(np.linalg.norm(b2[0][i_l] - b2[0][i_r])) / L0
    rad = np.linalg.norm((b2[0] - a2[0].mean(axis=0))[:, [0, 2]], axis=1)
    check('... Auto bends a waveform line round into a ring facing you: its ends meet, round the middle',
          gap < 0.03 and abs(float(np.median(rad)) - L0 / (2 * math.pi)) < 0.08 * L0, round(gap, 4),
          round(float(np.median(rad)), 3), round(L0 / (2 * math.pi), 3))
    layers.remove_layer(line)
    layers.set_input(m, 'Rest', 0.0)
    a, b = pair(terr, m, start + bhi)
    a2, b2 = pair(terr, m, start + blo)
    mh = float(np.linalg.norm(b[0] - a[0], axis=1).mean())
    ml = float(np.linalg.norm(b2[0] - a2[0], axis=1).mean())
    check('... and the bass pulls it in', mh > ml * 1.3, round(mh, 3), round(ml, 3))
    effects.remove(terr, m)
    # ------------------------------------------------------------------ Zoom Echoes: levels a ratio apart
    m = effects.add(orb, 'ZOOM')
    i = find(lambda i: 0.4 < frac(beat[i]) < 0.6)
    a, b = pair(orb, m, start + i)
    n0 = len(a[0])
    ok = len(b[0]) == 4 * n0
    sizes, glows = [], []
    if ok:
        c = a[0].mean(axis=0)
        for j in range(4):
            blk = b[0][j * n0:(j + 1) * n0]
            sizes.append(float(np.linalg.norm(blk - c, axis=1).mean()))
            g0 = a[1]['mx_glow']
            ok0 = g0 > 0.02
            glows.append(float((b[1]['mx_glow'][j * n0:(j + 1) * n0][ok0] / g0[ok0]).mean()))
    check('Zoom Echoes: four levels, each half the size of the one before', ok and
          all(abs(sizes[j] / sizes[j + 1] - 2.0) < 0.03 for j in range(3)), len(b[0]), n0,
          [round(s, 3) for s in sizes])
    check('... each dimmer than the one before', ok and glows[1] > glows[2] > glows[3] * 0.999,
          [round(g, 3) for g in glows])
    effects.remove(orb, m)
    # ------------------------------------------------------------------ Echo Twist: echoes swing after a kick
    m = effects.add(orb, 'ECHO')
    calm = find(lambda i: kacc[i] - kacc[i - 14] < 1e-4)
    hit = find(lambda i: kacc[i] - kacc[i - 3] > 0.3)
    out = []
    for i in (calm, hit):
        a, b = pair(orb, m, start + i)
        n0 = len(a[0])
        c = a[0].mean(axis=0)
        blk0 = b[0][:n0]
        blk1 = b[0][n0:2 * n0]
        same = float(np.abs(blk0 - a[0]).max())
        u = (a[0] - c) * 1.12
        v = blk1 - c
        off = float(np.linalg.norm(v - u, axis=1).mean() / np.linalg.norm(u, axis=1).mean())
        out.append((len(b[0]) == 4 * n0, round(same, 6), round(off, 4)))
    check('Echo Twist: three echoes, the visualizer itself still', all(x[0] and x[1] < 1e-4 for x in out), out)
    check('... after a kick the echoes swing; calm, they line up', out[0][2] < 0.01 < out[1][2], out,
          'calm', calm, 'hit', hit)
    effects.remove(orb, m)
    # ------------------------------------------------------------------ Beat Rings: a ring where the beat says
    m = effects.add(terr, 'RINGS', {'Fatten': 0.0})
    rr = []
    for i in (find(lambda i: 0.45 < frac(beat[i]) < 0.55), find(lambda i: 0.85 < frac(beat[i]) < 0.95)):
        a, b = pair(terr, m, start + i)
        r = glow_ratio(a, b)
        c = a[0].mean(axis=0)
        R = 0.5 * float(np.linalg.norm(a[0].max(axis=0) - a[0].min(axis=0)))
        d = np.linalg.norm(a[0] - c, axis=1) / R
        want = frac(float(beat[i])) / 3.0 * 1.05
        near = (np.abs(d - want) < 0.01) & np.isfinite(r)
        inside = (d < want - 0.12) & np.isfinite(r)
        rr.append((round(want, 3), int(near.sum()), round(float(r[near].mean()) if near.any() else 0.0, 2),
                   round(float(r[inside].mean()) if inside.any() else 1.0, 2)))
    check('Beat Rings: the newest ring lights where the beat puts it, not inside it',
          all(x[1] > 0 and x[2] > 3.0 and x[3] < 1.5 for x in rr), rr)
    effects.remove(terr, m)
    # ------------------------------------------------------------------ Draw On: drawn along it over each bar
    m = effects.add(terr, 'DRAW', {'Along': 'Width'})
    cnt = []
    for i in (find(lambda i: 0.08 < frac(bar[i]) < 0.12), find(lambda i: 0.55 < frac(bar[i]) < 0.7)):
        a, b = pair(terr, m, start + i)
        cnt.append((len(b[0]), len(a[0]), round(frac(float(bar[i])), 3)))
    check('Draw On: early in the bar part of it, mid bar all of it', cnt[0][0] < 0.6 * cnt[0][1] and
          cnt[1][0] == cnt[1][1], cnt)
    layers.set_input(m, 'Drawn By', 'The Channel')
    mix = CH['mix']
    a, b = pair(terr, m, start + find(lambda i: mix[i] >= float(np.percentile(mix, 95))))
    a2, b2 = pair(terr, m, start + find(lambda i: mix[i] <= float(np.percentile(mix, 15)), lo=30))
    check('... drawn by the channel: more of it when it is loud', len(b[0]) > len(b2[0]), len(b[0]), len(b2[0]))
    effects.remove(terr, m)
    # ------------------------------------------------------------------ Hum: the hats shake it
    m = effects.add(lay, 'HUM')
    a, b = pair(lay, m, start + hlo)
    a2, b2 = pair(lay, m, start + hhi)
    d0 = float(np.abs(b[0] - a[0]).max())
    d1 = float(np.linalg.norm(b2[0] - a2[0], axis=1).mean())
    check('Hum: still without hats, shaking on them', d0 < 1e-5 and d1 > 1e-3, d0, round(d1, 4))
    effects.remove(lay, m)
    # ================================================================== the stack
    balls.set_balls(lay, True, motion='Pulse', amount=0.0)
    m1 = effects.add(lay, 'PUMP')
    m2 = effects.add(lay, 'RINGS')
    dm = layers.data_mods(lay)
    check('the stack: the visualizer, Balls, then the effects in order', [x.node_group.name for x in dm] ==
          [layers.viz_mod(lay).node_group.name, balls.MOD, effects.group_of('PUMP'), effects.group_of('RINGS')],
          [x.node_group.name for x in dm])
    effects.move(lay, m2, -1)
    check('move up: Beat Rings before Pump a Few', [x.name for x in effects.fx_mods(lay)] == [m2.name, m1.name])
    check('... never above the visualizer itself', effects.move(lay, m2, -1) and not effects.move(lay, m2, -1) and
          lay.modifiers[0] == layers.viz_mod(lay), [x.name for x in lay.modifiers])
    effects.move(lay, m2, 2)
    layers.set_input(m1, 'Chan Data', None)
    layers.rewire_all()
    check('rewiring (a new song, live mode) wires the effects too', layers.get_input(m1, 'Chan Data') == chan)
    s0 = watch.snapshot(lay)
    layers.input_slot(m1, 'Share').value = 0.33
    check('the slider watcher sees an effect\'s knob move (the viewport updates)', watch.snapshot(lay) != s0)
    import inspect
    from mixxer import live
    check('live mode moves every effect\'s Start Frame with the playhead', 'data_mods' in inspect.getsource(live._scan))
    # rebuilt on a newer version: the knobs and menus stay
    layers.set_input(m1, 'Parts', 'Patches')
    bpy.data.node_groups[effects.group_of('PUMP')]['mx_version'] = 0
    groups.ensure_all()
    m1 = lay.modifiers.get(m1.name)
    check('a newer version rebuilds the group and keeps the knobs', abs(layers.get_input(m1, 'Share') - 0.33) < 1e-6
          and layers.get_input(m1, 'Parts') == 'Patches' and
          bpy.data.node_groups[effects.group_of('PUMP')].get('mx_version') == effects.FX_VERSION,
          layers.get_input(m1, 'Share'), layers.get_input(m1, 'Parts'))
    # My Looks: saved and put back with the stack in order
    lay.modifiers[balls.MOD].show_viewport = True
    d = presets.capture(sc)
    L0 = next(x for x in d['layers'] if x['name'] == 'FxBars')
    check('My Looks saves Balls and the effects in order', [s['group'] for s in L0.get('stack', [])] ==
          [balls.MOD, effects.group_of('PUMP'), effects.group_of('RINGS')], [s['group'] for s in L0.get('stack', [])])
    presets.apply(sc, d)
    lay2 = next(o for o in layers.layer_objects() if o.name.startswith('MX_FxBars'))
    st2 = [m.node_group.name for m in lay2.modifiers][1:]
    pm = next((m for m in effects.fx_mods(lay2) if effects.kind_of(m) == 'PUMP'), None)
    check('... and puts them back, knobs and all', st2 == [balls.MOD, effects.group_of('PUMP'),
                                                           effects.group_of('RINGS')] and pm is not None and
          abs(layers.get_input(pm, 'Share') - 0.33) < 1e-6 and layers.get_input(pm, 'Parts') == 'Patches' and
          layers.get_input(pm, 'Chan Data') == chan, st2)
    old = dict(L0)
    old.pop('stack')
    check('a My Look saved before effects still applies (no stack)', presets._apply_layer(old, set()) is not None)
    # operators and the panel
    layers.clear_layers()
    lay = layers.add_layer('SCOPE', 'FxOps')
    sc.mixxer.active_layer = 0
    r1 = bpy.ops.mixxer.layer_fx_add(kind='TWINKLE')
    r2 = bpy.ops.mixxer.layer_fx_add(kind='ZOOM')
    names = [m.name for m in effects.fx_mods(lay)]
    r3 = bpy.ops.mixxer.layer_fx_move(mod=names[1], step=-1)
    r4 = bpy.ops.mixxer.layer_fx_remove(mod=names[0])
    check('the buttons: add, move, remove', r1 == r2 == r3 == r4 == {'FINISHED'} and
          [effects.kind_of(m) for m in effects.fx_mods(lay)] == ['ZOOM'], r1, r2, r3, r4,
          [m.name for m in effects.fx_mods(lay)])
    import glob
    import re
    ids = []
    for fn in glob.glob(os.path.join(SRC, 'mixxer', '**', '*.py'), recursive=True):
        ids += re.findall(r"bl_idname = '([^']+)'", open(fn, encoding='utf-8').read())
    dup = sorted({i for i in ids if ids.count(i) > 1})
    fxp = {p.identifier for p in bpy.ops.mixxer.fx_move.get_rna_type().properties}
    check('no operator id used twice (the Audio FX keep their own Move and Remove)', not dup and 'fid' in fxp,
          dup, sorted(fxp))
    bpy.ops.mixxer.duplicate_layer()
    dup = layers.layer_objects()[-1]
    check('a duplicated visualizer keeps its effects', [effects.kind_of(m) for m in effects.fx_mods(dup)] == ['ZOOM'])
    from mixxer import ui
    P = type('P', (), {})()
    P.layout = _L()
    ui.draw_layer_fx(P, bpy.context)
    tx = P.layout.texts()
    want = ['Add: Ducky 3D', 'Add: CGMatter', 'Add: Sim Lab'] + [effects.EFFECTS[k][0] for k in effects.ORDER]
    check('the panel: the stack and an Add button per effect, by artist', all(w in tx for w in want) and
          'Zoom Echoes' in tx, [w for w in want if w not in tx])
    # ================================================================== timing on a Look
    layers.apply_look('RIBBONS')
    objs = layers.layer_objects()
    sc.frame_set(F)
    t = time.time()
    for f in range(F, F + 12):
        sc.frame_set(f)
    base_ms = (time.time() - t) / 12.0 * 1000.0
    for k in V24:
        ms = [effects.add(o, k) for o in objs]
        t = time.time()
        for f in range(F, F + 12):
            sc.frame_set(f)
        res['timing']['ribbons_' + k] = round((time.time() - t) / 12.0 * 1000.0 - base_ms, 1)
        for o, m in zip(objs, ms):
            effects.remove(o, m)
    log('timing: Waveform Ribbons alone %.0f ms a frame; each effect adds (ms)' % base_ms,
        {k: res['timing']['ribbons_' + k] for k in V24})
    worst = max(res['timing']['ribbons_' + k] for k in V24)
    check('every effect plays live on Waveform Ribbons (adds under 40 ms a frame here)', worst < 40.0,
          round(worst, 1))
    if WHAT == 'checks':
        raise SystemExit
    # ================================================================== renders: each effect on the Look it suits
    SHOW = {'PUMP': ('THORN_HALO', {}), 'FEWLIT': ('CITY', {}), 'TWINKLE': ('PLANET', {}), 'BASSWARP': ('ORB', {}),
            'SPIN': ('COMETS', {}), 'PULSE': ('RIBBONS', {}), 'SPHERE': ('EKG', {}), 'ZOOM': ('SIGIL', {}),
            'ECHO': ('LISSAJOUS', {}), 'RINGS': ('TERRAIN', {}), 'DRAW': ('DUO', {}), 'HUM': ('LINES', {})}
    fk = start + find(lambda i: kick[i] >= 0.9 and hats[i] > 0.2) + 1
    for k in V24:
        look, ins = SHOW[k]
        try:
            layers.apply_look(look)
            sc.frame_set(fk)
            p = os.path.join(OUT, 'fx_%s_off.png' % k)
            sc.render.filepath = p
            bpy.ops.render.render(write_still=True)
            res['renders'][k + '_off'] = img_stats(p)
            for o in layers.layer_objects():
                if o.get('mx_style') != 'PYRO':
                    effects.add(o, k, ins)
            sc.frame_set(fk)
            p = os.path.join(OUT, 'fx_%s_on.png' % k)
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
