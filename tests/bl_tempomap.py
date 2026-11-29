"""Background test for tempo maps in Blender: a synthetic song with a tempo change and a 7/8 part (analysed here with
a Beat This!-style cross-check built from the song's own beats), baked into a scene. Checks the beat grid, the bar
channel, the tempo map, the Logic-style position, click accents, cycle and section snapping, the orbit landing on
downbeats after the tempo change and through the 7/8 bars (360 in 4 bars and the auto orbit), the segment edit and
MIDI import operators, drivers that need no Python, and a song analysed before tempo maps (unchanged bars).

Blender -b --factory-startup --python bl_tempomap.py -- <src> <out_dir> [<old analysis dir>]
"""
import json
import math
import os
import shutil
import struct
import sys
import traceback
import wave

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, OUT = argv[0], argv[1]
OLD = argv[2] if len(argv) > 2 else ''
sys.path.insert(0, SRC)
import bpy  # noqa: E402
import numpy as np  # noqa: E402

os.makedirs(OUT, exist_ok=True)
res = {'errors': [], 'checks': {}}


def log(*a):
    print('MXTEMPO', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


FPS_N = 50.0
PARTS = [(8, 128, 4, 4), (6, 160, 4, 4), (4, 160, 7, 8), (8, 160, 4, 4)]   # bars, quarter BPM, num, den


def truth(t0=0.6):
    beats, downs = [], []
    t = t0
    for bars, q, num, den in PARTS:
        pulse = 60.0 / q * 4.0 / den
        for _ in range(bars):
            downs.append(len(beats))
            for _k in range(num):
                beats.append(t)
                t += pulse
    beats.append(t)
    downs.append(len(beats) - 1)
    return np.array(beats), np.array(downs)


def bumps(times, n, peak=6.0, width=1.2, base=-8.0):
    t = np.arange(n) / FPS_N
    x = np.full(n, base)
    for c in times:
        x = np.maximum(x, base + (peak - base) * np.exp(-0.5 * ((t - c) * FPS_N / width) ** 2))
    return x


def render_song(path, bt, dn, seconds, sr=44100):
    rng = np.random.default_rng(11)
    n = int(seconds * sr)
    x = np.zeros(n)
    tt = np.arange(int(0.25 * sr)) / sr
    kick = np.sin(2 * np.pi * np.cumsum(45 + 90 * np.exp(-tt * 35)) / sr) * np.exp(-tt * 12)
    snare = np.convolve(rng.standard_normal(len(tt)), np.ones(3) / 3, 'same') * np.exp(-tt * 22) * 0.5
    bass = np.sin(2 * np.pi * 55 * tt) * np.exp(-tt * 3) * 0.5
    dset = set(int(i) for i in dn)
    for k, t in enumerate(bt[:-1]):
        i = int(t * sr)
        s = kick if (k in dset or k % 2 == 0) else snare
        e = min(n, i + len(s))
        x[i:e] += s[:e - i]
        if k in dset:
            x[i:e] += bass[:e - i]
    x = x / max(1e-9, np.abs(x).max()) * 0.8
    pcm = (np.clip(x, -1, 1) * 32767).astype('<i2')
    with wave.open(path, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(np.repeat(pcm[:, None], 2, axis=1).tobytes())


def write_midi(path, ppq=480):
    """The same tempo map as a MIDI file: 128 BPM, 160 from bar 9, 7/8 from bar 15, 4/4 from bar 19."""
    def vlq(v):
        out = [v & 0x7F]
        v >>= 7
        while v:
            out.append((v & 0x7F) | 0x80)
            v >>= 7
        return bytes(out[::-1])
    q4 = 4 * ppq
    ev = [(0, b'\xff\x51\x03' + int(round(60e6 / 128)).to_bytes(3, 'big')), (0, b'\xff\x58\x04\x04\x02\x18\x08'),
          (8 * q4, b'\xff\x51\x03' + int(round(60e6 / 160)).to_bytes(3, 'big')),
          (14 * q4, b'\xff\x58\x04\x07\x03\x18\x08'), (14 * q4 + 4 * 7 * ppq // 2, b'\xff\x58\x04\x04\x02\x18\x08')]
    trk, last = b'', 0
    for tk, data in ev:
        trk += vlq(tk - last) + data
        last = tk
    trk += vlq(0) + b'\xff\x2f\x00'
    with open(path, 'wb') as f:
        f.write(b'MThd' + struct.pack('>IHHH', 6, 0, 1, ppq) + b'MTrk' + struct.pack('>I', len(trk)) + trk)


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, ops, orbits, studio, transport
    from mixxer.engine import analyze, tempomap
    from mixxer.viz import groups, layers, scene as stage

    bt, dn = truth()
    dur = float(bt[-1]) + 1.5
    wav = os.path.join(OUT, 'tempo_song.wav')
    render_song(wav, bt, dn, dur)
    nfr = int(dur * FPS_N)

    def neural(srcs):
        bl, dl = bumps(bt, nfr), bumps(bt[dn], nfr, peak=5.0)
        r = tempomap.neural_result(bl, dl)
        return {'mix': dict(beats=r['beats'].tolist(), downbeats=r['downbeats'].tolist(), beat_logits=bl,
                            down_logits=dl, fingerprint='test', device='cpu', seconds=0.0, cached=False)}
    AD = os.path.join(OUT, 'analysis')
    if os.path.exists(AD):
        shutil.rmtree(AD)
    info = analyze.run([{'path': wav, 'role': 'MIX'}], AD, fps=24, neural_fn=neural)
    B = info['beats']
    tmap = [(e['bar'], e['bpm'], e['num'], e['den']) for e in B['tempo_map']]
    check('analysis: Tempo Map mode, 128 -> 160 -> 7/8 -> 4/4', B['mode'] == 'MAP' and tmap ==
          [(1, 128.0, 4, 4), (9, 160.0, 4, 4), (15, 160.0, 7, 8), (19, 160.0, 4, 4)], B['mode'], tmap)

    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    sc['mixxer_inputs'] = json.dumps([wav])
    info, ctrl, data = bake.bake(sc, AD)
    sc['mixxer_dir'] = AD
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    layers.apply_look('RIBBONS')
    fps = transport.fps(sc)
    start = transport.start_frame(sc)
    fcs = bake._fcurves(ctrl)

    def chan(name, frame):
        fc = fcs.find('["%s"]' % name)
        return fc.evaluate(frame) if fc is not None else None

    check('the bar channel is baked on every frame', 'bar' in list(ctrl.get('mx_channels') or []) and
          len(fcs.find('["bar"]').keyframe_points) == int(info['n_frames']))
    gbt, gb0 = transport.beat_times(sc)
    gd = transport.downbeats(sc)
    check('the beat grid in the scene is the analysis\' (%d beats, %d bar lines)' % (len(gbt), len(gd)),
          np.allclose(gbt, B['beat_times']) and list(gd) == list(B['downbeats']))
    # positions on every bar line: bar n, beat 1; the 7th beat of a 7/8 bar is beat 7
    bad = []
    for n_, i in enumerate(gd):
        p = transport.position(sc, float(gbt[i]) + 0.002)
        if p[0] != n_ + 1 or p[1] != 1:
            bad.append((n_ + 1, p))
    check('Logic position: every bar line reads bar n, beat 1 (%d bars, 7/8 bars included)' % len(gd), not bad,
          bad[:4])
    i78 = int(gd[14])                     # bar 15: the first 7/8 bar
    p7 = transport.position(sc, float(gbt[i78 + 6]) + 0.002)
    check('... the 7th eighth of a 7/8 bar is bar 15, beat 7', p7[:2] == (15, 7), p7)
    t_b16 = float(gbt[gd[15]])
    check('the tempo map at the playhead: 160 BPM 7/8 in bar 16, 128 4/4 in bar 2',
          transport.signature(sc, t_b16 + 0.1) == '7/8' and transport.fmt_bpm(sc, None, t_b16 + 0.1) == '160.00' and
          transport.signature(sc, float(gbt[gd[1]]) + 0.1) == '4/4' and
          transport.fmt_bpm(sc, None, float(gbt[gd[1]]) + 0.1) == '128.00')
    # bar_pulse and bar on the bar lines
    misses = []
    for n_, i in enumerate(gd[:-1]):
        f = start + int(math.floor(float(gbt[i]) * fps + 1e-6))
        if abs(chan('bar_pulse', f) - 1.0) > 1e-4 or abs(chan('bar', f) - n_) > 0.25:
            misses.append((n_ + 1, round(chan('bar_pulse', f), 3), round(chan('bar', f), 3)))
    check('bar_pulse is 1 and bar counts n on every bar line frame', not misses, misses[:4])
    # click: accents on the bar lines (7/8 bars too)
    cp = os.path.join(OUT, 'click_test.wav')
    transport.write_click(cp, gbt, gb0, transport.bpb(sc), dur, accent=True, sr=48000, downs=gd)
    with wave.open(cp) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), '<i2').reshape(-1, 2)[:, 0] / 32767.0
    peaks = [float(np.abs(a[int(t * 48000):int(t * 48000) + 400]).max()) for t in gbt[:-1]]
    acc = [k for k, p in enumerate(peaks) if p > 0.55]
    check('click: the accent falls on every bar line, nowhere else (%d accents)' % len(acc),
          acc == [int(i) for i in gd[:-1]], acc[:10])
    # cycle: snaps to bar lines inside the 7/8 part, the bar count follows the 7/8 bars
    transport.set_cycle(sc, t_b16 + 0.37, float(gbt[gd[17]]) + 0.21, snap=True)
    a_, b_, n_b, on = transport.cycle_bars(sc)
    f0 = transport.frame_at(sc, float(gbt[gd[15]]))
    f1 = transport.frame_at(sc, float(gbt[gd[17]])) - 1
    check('cycle in the 7/8 part snaps to its bar lines (bars %d-%d, %d bars, on the grid)' % (a_, b_, n_b),
          (sc.frame_preview_start, sc.frame_preview_end) == (f0, f1) and on and (a_, b_) == (16, 18),
          (sc.frame_preview_start, sc.frame_preview_end), (f0, f1))
    sc.frame_set(transport.frame_at(sc, float(gbt[gd[9]]) + 0.3))
    bpy.ops.mixxer.cycle(what='BARS', bars=4)
    check('Cycle 4 bars from bar 10 ends on bar 14\'s line', sc.frame_preview_start == transport.frame_at(
        sc, float(gbt[gd[9]])) and sc.frame_preview_end == transport.frame_at(sc, float(gbt[gd[13]])) - 1)
    sc.use_preview_range = False
    check('section snapping goes to the nearest bar line (a 7/8 one)',
          abs(studio._snap_bar(sc, float(gbt[gd[16]]) + 0.2) - float(gbt[gd[16]])) < 1e-6)
    # go to bar 17 / next bar from inside bar 15
    sc.frame_set(start)
    bpy.ops.mixxer.goto(where='BAR', bar=17)
    check('Go to bar 17 lands on its downbeat', sc.frame_current == transport.frame_at(sc, float(gbt[gd[16]])))
    bpy.ops.mixxer.goto(where='NEXT_BAR')
    check('... Next bar: bar 18', sc.frame_current == transport.frame_at(sc, float(gbt[gd[17]])))

    # ---------------------------------------------------------------- the orbit on downbeats
    cc = bpy.data.objects['MX_CamCtrl']
    piv = bpy.data.objects['MX_CamPivot']
    cc['mode'] = 0                        # the orbit (a Look may start in another camera mode)
    sc.mixxer_orbit.preset = 'L4'
    cc['mode'] = 0
    drv = piv.animation_data.drivers.find('rotation_euler', index=2)
    check('the orbit driver counts bars (B / n) and is a simple expression (no Python at render time)',
          'B/n' in drv.driver.expression and drv.driver.is_simple_expression, drv.driver.expression[:80])
    o_deg = float(cc.get('orbit_offset', 0.0))
    d_ = float(cc.get('orbit_dir', 1.0))
    off = []
    for bar0 in range(0, len(gd) - 1, 4):     # bars 1, 5, 9 (after the tempo change), 13, 17 (in the 7/8 part) ...
        t = float(gbt[gd[bar0]])
        f = start + int(math.floor(t * fps + 1e-6))
        sc.frame_set(f)
        z = piv.evaluated_get(bpy.context.evaluated_depsgraph_get()).rotation_euler.z
        turns = (z - math.radians(o_deg)) / (2 * math.pi) / (d_ or 1.0)
        bar_len = (float(gbt[gd[bar0 + 1]]) - t)
        tol = 1.5 / fps / bar_len / 4.0      # a frame and a half of turn
        err = abs(turns - round(turns))
        off.append((bar0 + 1, round(turns, 4), round(err, 4), round(tol, 4)))
    check('360 in 4 bars: a whole turn on every 4th downbeat, through the tempo change and the 7/8 bars',
          all(e <= t for _, _, e, t in off) and len(off) >= 6, off)
    sc.mixxer_orbit.preset = 'AUTO'
    frames, ph = orbits.phase_curve(sc)
    secs = [s for s in transport.song(sc).get('sections', []) if s['start'] > 0.1]
    qturn = []
    for s in secs:
        f = transport.frame_at(sc, s['start'])
        k = int(np.searchsorted(frames, f))
        qturn.append(round(float(ph[min(k, len(ph) - 1)]) * 4, 3))
    check('auto orbit: each section starts on a quarter turn (%d sections)' % len(secs),
          all(abs(q - round(q)) < 0.06 for q in qturn), qturn)
    sc.mixxer_orbit.preset = 'LOOK'

    # ---------------------------------------------------------------- the panels and menus (drawn into a strict mock)
    import types
    from mixxer import logicui, tempo_ui

    class _Op:
        """An operator button: only properties the operator has, enum values it knows."""
        def __init__(self, idname):
            mod, name = idname.split('.')
            rna = getattr(getattr(bpy.ops, mod), name).get_rna_type()
            object.__setattr__(self, 'idname', idname)
            object.__setattr__(self, 'rna', rna)
            object.__setattr__(self, 'vals', {})

        def __setattr__(self, k, v):
            if k not in self.rna.properties:
                raise AttributeError('%s has no property %r' % (self.idname, k))
            p = self.rna.properties[k]
            if p.type == 'ENUM' and not p.is_enum_flag and v not in [i.identifier for i in p.enum_items]:
                raise ValueError('%s.%s has no item %r' % (self.idname, k, v))
            self.vals[k] = v

    class _L:
        """A UILayout stand-in that records labels and operator buttons."""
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

        def ops(self, idname=None):
            return [x for x in self.items if x[0] == 'op' and (idname is None or x[1] == idname)]
    ctx = types.SimpleNamespace(scene=sc)
    sc.frame_set(transport.frame_at(sc, t_b16 + 0.1))         # the playhead in bar 16 (the 7/8 part, part 3)
    L_ = _L()
    tempo_ui.draw_tempo(L_, ctx)
    segops = [o for _, _, _, o in L_.ops('mixxer.reanalyze') if o.vals.get('action') == 'SEG_BPM']
    top = segops[:6]
    check('Track panel in Tempo Map mode: the tempo buttons change the part under the playhead (bar 15, 160 BPM)',
          len(top) == 6 and all(o.vals.get('seg') == 2 for o in top) and
          sorted(o.vals['bpm'] for o in top if 'bpm' in o.vals) == [159.0, 159.9, 160.0, 160.1, 161.0],
          [(o.vals.get('seg'), o.vals.get('bpm')) for o in top])
    jumps = [txt for _, _, txt, _ in L_.ops('mixxer.jump')]
    check('... and lists the parts (Bar 1, 9, 15, 19) with their signature, x2, /2 and delete',
          jumps[:4] == ['Bar 1', 'Bar 9', 'Bar 15', 'Bar 19'] and len(L_.ops('mixxer.seg_signature')) >= 4 and
          {o.vals.get('action') for _, _, _, o in L_.ops('mixxer.reanalyze')} >=
          {'SEG_X2', 'SEG_HALF', 'SEG_DELETE', 'SEG_SPLIT', 'MAP', 'STEADY', 'TRACKED'} and
          L_.ops('mixxer.import_tempo_map'), jumps)
    L_ = _L()
    tempo_ui.draw_meter(L_, ctx)
    check('... its time signature row sets the part under the playhead',
          any(o.vals.get('action') == 'SEG_SIG' and o.vals.get('seg') == 2 for _, _, _, o in L_.ops()) or
          any(o.idname == 'mixxer.seg_signature' and o.vals.get('seg') == 2 for _, _, _, o in L_.ops()))
    L_ = _L()
    logicui.MIXXER_MT_scope_meter.draw(types.SimpleNamespace(layout=L_), ctx)
    sig_ops = [o for _, _, _, o in L_.ops('mixxer.reanalyze') if o.vals.get('action') == 'SEG_SIG']
    met_ops = [o for _, _, _, o in L_.ops('mixxer.reanalyze') if o.vals.get('action') == 'METER']
    check('the LCD\'s signature menu: this part (bar 15) or the whole song',
          sig_ops and all(o.vals.get('seg') == 2 for o in sig_ops) and ('label', 'This part (bar 15)') in L_.items
          and len(met_ops) == len(tempo_ui.METERS), len(sig_ops), len(met_ops))
    logicui.MENU['last'] = (0, types.SimpleNamespace(d={'index': 1}))
    try:
        L_ = _L()
        logicui.MIXXER_MT_tempo_seg.draw(types.SimpleNamespace(layout=L_), ctx)
    finally:
        logicui.MENU.pop('last', None)
    acts = [(o.vals.get('action'), o.vals.get('seg')) for _, _, _, o in L_.ops('mixxer.reanalyze')]
    check('the Tempo lane\'s menu for bar 9\'s part: tempo, x2, /2, delete, signature, go to',
          acts == [('SEG_BPM', 1), ('SEG_X2', 1), ('SEG_HALF', 1), ('SEG_DELETE', 1)] and
          L_.ops('mixxer.seg_signature') and L_.ops('mixxer.jump'), acts)
    L_ = _L()
    logicui.MIXXER_MT_scope_tempo.draw(types.SimpleNamespace(layout=L_), ctx)
    check('... and the lane\'s own menu: Tempo Map, a new part at the playhead, Import Tempo Map (MIDI)',
          {'MAP', 'SEG_SPLIT', 'STEADY', 'TRACKED'} <= {o.vals.get('action') for _, _, _, o in L_.ops()
                                                         if o.idname == 'mixxer.reanalyze'} and
          L_.ops('mixxer.import_tempo_map'))

    # ---------------------------------------------------------------- operators: segment edits, MIDI import
    got = {}

    def fake_start(context, files, report=None, grid=None, **kw):
        got['files'], got['grid'], got['kw'] = files, grid, kw
        return {'FINISHED'}
    real_start = ops.start_import
    ops.start_import = fake_start
    try:
        bpy.ops.mixxer.reanalyze('EXEC_DEFAULT', action='SEG_BPM', seg=1, bpm=162.0)
        e = (got.get('grid') or {}).get('map_edits', [{}])[-1]
        check('Tempo map edit: bar 9 at 162 BPM goes to the analysis as an edit at its start',
              e.get('op') == 'bpm' and e.get('bpm') == 162.0 and abs(e.get('at', 0) - B['tempo_map'][1]['start'])
              < 1e-6 and got['grid'].get('force_mode') == 'MAP', got.get('grid'))
        bpy.ops.mixxer.reanalyze('EXEC_DEFAULT', action='SEG_SIG', seg=2, num=7, den=4)
        e = got['grid']['map_edits'][-1]
        check('... a signature edit', (e.get('op'), e.get('num'), e.get('den')) == ('sig', 7, 4))
        bpy.ops.mixxer.reanalyze('EXEC_DEFAULT', action='SEG_DELETE', seg=3)
        check('... delete', got['grid']['map_edits'][-1].get('op') == 'delete')
        mid = os.path.join(OUT, 'map.mid')
        write_midi(mid)
        bpy.ops.mixxer.import_tempo_map('EXEC_DEFAULT', filepath=mid)
        g = got.get('grid') or {}
        mm = (g.get('midi') or {}).get('map') or {}
        check('Import Tempo Map (MIDI): the file\'s tempo and time-signature events go to the analysis',
              [round(60e6 / u, 2) for _, u in mm.get('tempos', [])] == [128.0, 160.0] and
              [(n, d) for _, n, d in mm.get('sigs', [])] == [(4, 4), (7, 8), (4, 4)] and g.get('force_mode') == 'MAP',
              mm)
    finally:
        ops.start_import = real_start
    # the MIDI map through the analysis, baked
    AD2 = os.path.join(OUT, 'analysis_midi')
    if os.path.exists(AD2):
        shutil.rmtree(AD2)
    mm = tempomap.read_midi(os.path.join(OUT, 'map.mid'))
    info2 = analyze.run([{'path': wav, 'role': 'MIX'}], AD2, fps=24, neural_fn=neural,
                        grid={'midi': {'map': mm, 'offset': 0.0, 'name': 'map.mid'}}, force_mode='MAP')
    B2 = info2['beats']
    check('the MIDI tempo map is the grid: bar 1 on the song\'s first downbeat, %d %% of beats match' % round(
        100 * B2['midi']['match']), B2['map_source'] == 'midi' and B2['midi']['match'] > 0.97 and
        abs(B2['beat_times'][B2['beat0_index']] - float(bt[0])) < 0.02, B2.get('midi'))
    bake.bake(sc, AD2)
    sc['mixxer_dir'] = AD2
    check('... baked: the 7/8 bar reads 7/8 at the playhead', transport.signature(sc, t_b16 + 0.1) == '7/8')

    # ---------------------------------------------------------------- a song analysed before tempo maps
    if OLD and os.path.exists(os.path.join(OLD, 'analysis.json')):
        AD3 = os.path.join(OUT, 'old_cache')
        if os.path.exists(AD3):
            shutil.rmtree(AD3)
        shutil.copytree(OLD, AD3, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', 'stems'))
        ob = json.load(open(os.path.join(AD3, 'analysis.json')))['beats']
        info3, ctrl3, _ = bake.bake(sc, AD3)
        sc['mixxer_dir'] = AD3
        q = int(ob.get('beats_per_bar', 4))
        fcs3 = bake._fcurves(ctrl3)
        fb, fr_ = fcs3.find('["beat"]'), fcs3.find('["bar"]')
        same = all(abs(fr_.evaluate(f) - fb.evaluate(f) / q) < 1e-4 for f in range(1, int(info3['n_frames']), 97))
        check('an older analysis: its bar channel is beat / %d (its bars as they were)' % q, same)
        obt = np.asarray(ob['beat_times'])
        b0o = int(ob['beat0_index'])
        okp = True
        for k in range(b0o, min(len(obt), b0o + 64)):
            p = transport.position(sc, float(obt[k]) + 0.002)
            want = ((k - b0o) // q + 1, (k - b0o) % q + 1)
            okp = okp and p[:2] == want
        check('... its Logic positions are unchanged', okp)
        cc = bpy.data.objects.get('MX_CamCtrl')
        stage.pivot_driver(cc)
        drv = bpy.data.objects['MX_CamPivot'].animation_data.drivers.find('rotation_euler', index=2)
        check('... its orbit driver counts bars too', 'B/n' in drv.driver.expression)
except Exception:
    tb = traceback.format_exc()
    log('ERROR', tb)
    res['errors'].append(('main', tb))
fails = [k for k, v in res['checks'].items() if not v]
json.dump(res, open(os.path.join(OUT, 'result.json'), 'w'), indent=1, default=str)
log('RESULT', 'PASS' if not fails and not res['errors'] else 'FAIL', fails, len(res['errors']))
