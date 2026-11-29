"""GUI test: the stem-model picker, Compare Models, stem sets and Split Drums inside Mixxer.app (simulated input):

    Mixxer --enable-event-simulate --python gui_models.py
    env: MX_TEST_OUT (folder), MX_TEST_CACHE (song cache, emptied first), MX_TEST_FILES (a song excerpt, one file)

The Import Options panel with each model picked (what it shows: stems, size, download state, speed on this Mac, the
license note; a 4-stem model's note), Advanced (a model per stem); a drop with Fast; Compare Models (Fast + BS-RoFormer
SW): both sets in the Stem Sets panel with their residual level, the song keeps Fast; one click to SW (six stems,
re-baked visualizers) and back (instant); Split Drums: the drum pieces as sub-tracks in the Studio; a split cancelled
half way (nothing of it kept, the song as it was); the interface keeps drawing while the jobs run. Never saves
anything."""
import json
import os
import shutil
import time
import traceback

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_models'))
CACHE = os.environ.get('MX_TEST_CACHE', os.path.join(OUT, 'cache'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'gui_log.txt'), 'w')
S = {'t0': time.time(), 'i': 0, 'ts': time.time(), 'wait': 0.0, 'pass': 0, 'fail': 0, 'data': {}, 'last_tick': None,
     'gaps': []}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXGUIM', *a, flush=True)


def check(name, ok, *info):
    S['pass' if ok else 'fail'] += 1
    log('PASS' if ok else 'FAIL', name, *info)


def win():
    return bpy.context.window_manager.windows[0]


def area(t):
    return next((a for a in win().screen.areas if a.type == t), None)


def region(a):
    return next((r for r in a.regions if r.type == 'WINDOW'), a.regions[0])


def v3d():
    a = area('VIEW_3D') or max(win().screen.areas, key=lambda x: x.width * x.height)
    return {'window': win(), 'screen': win().screen, 'area': a, 'region': region(a)}


def shot(name, swaps=2):
    try:
        with bpy.context.temp_override(window=win()):
            bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=swaps)
            bpy.ops.screen.screenshot(filepath=os.path.join(OUT, name + '.png'))
        log('shot', name)
    except Exception as e:
        log('shot failed', name, repr(e))


def nudge():
    a = v3d()['area']
    S['data']['nx'] = S['data'].get('nx', a.x + a.width // 2) + 3
    win().event_simulate('MOUSEMOVE', 'NOTHING', x=S['data']['nx'], y=a.y + a.height // 2)


def esc():
    a = v3d()['area']
    x, y = a.x + a.width // 2, a.y + a.height // 2
    win().event_simulate('ESC', 'PRESS', x=x, y=y)
    win().event_simulate('ESC', 'RELEASE', x=x, y=y)


# ------------------------------------------------------------------------------------ a strict layout stand-in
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
    """A UILayout stand-in that records labels, properties and operator buttons."""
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

    def text(self):
        return ' | '.join(x[1] for x in self.items if x[0] == 'label')

    def ops(self, idname=None):
        return [x for x in self.items if x[0] == 'op' and (idname is None or x[1] == idname)]


def drawn(fn):
    L = _L()
    fn(L, bpy.context)
    return L


def busy():
    from mixxer import jobs
    return jobs.busy(bpy.context.scene) or bpy.context.scene.mixxer.busy


def wait_job(tag, limit=900):
    """A step that waits for the running job: 1 s at a time, then reports how long it took."""
    if 't_' + tag not in S['data']:
        S['data']['t_' + tag] = time.time()
    if busy() and time.time() - S['data']['t_' + tag] < limit:
        nudge()
        return 1.0
    S['data']['dt_' + tag] = time.time() - S['data']['t_' + tag]
    st = bpy.context.scene.mixxer
    log('%s finished in %.1f s | %s | error %r' % (tag, S['data']['dt_' + tag], st.status, st.error))
    return None


def reanalyze(**kw):
    with bpy.context.temp_override(**v3d()):
        r = bpy.ops.mixxer.reanalyze(**kw)
    log('reanalyze', kw, r)
    return r


# ------------------------------------------------------------------------------------ steps
def s_start():
    sc = bpy.context.scene
    st = sc.mixxer
    if os.path.isdir(CACHE):
        shutil.rmtree(CACHE)
    os.makedirs(CACHE, exist_ok=True)
    st.cache_dir = CACHE
    st.model = 'htdemucs'
    st.split_drums = False
    st.show_advanced = False
    log('files', FILES, 'cache', CACHE)
    nudge()


def s_picker():
    from mixxer import stems_ui
    from mixxer.sep import models
    st = bpy.context.scene.mixxer
    out = {}
    for mid in ('htdemucs', 'htdemucs_6s', 'htdemucs_ft', 'bs_roformer_sw'):
        st.model = mid
        out[mid] = drawn(stems_ui.draw_picker)
    t = {k: v.text().replace(' | ', ' ') for k, v in out.items()}
    log('picker', json.dumps(t, indent=1))
    check('the picker keeps Fast, 6 stems (like Logic) and Best, and adds BS-RoFormer SW',
          [i.identifier for i in st.bl_rna.properties['model'].enum_items][:4] ==
          ['htdemucs', 'htdemucs_6s', 'htdemucs_ft', 'bs_roformer_sw'])
    check('each model shows its stems, its size or download state and a speed for a 4-minute song',
          all(models.stems_text(k) in t[k] and '4-min song: about' in t[k] and ('MB' in t[k] or 'on this Mac' in t[k])
              for k in t))
    check('a 4-stem model says Guitar and Keys stay in Other', 'no Guitar or Keys' in t['htdemucs'] and
          'no Guitar or Keys' not in t['htdemucs_6s'] and 'no Guitar or Keys' not in t['bs_roformer_sw'])
    check('SW shows its license note (no license: personal use, at your own risk)',
          'license' in t['bs_roformer_sw'].lower() and 'personal' in t['bs_roformer_sw'].lower(), t['bs_roformer_sw'])
    sw = out['bs_roformer_sw']
    dl = sw.ops('mixxer.download_model')
    from mixxer import paths
    here = models.weights_present(paths.RUNTIME, 'bs_roformer_sw')
    check('... with a Download button until its weights are on this Mac (here: %s)' % ('downloaded' if here
                                                                                        else 'not yet'),
          (not dl) if here else (len(dl) == 1 and dl[0][3].vals.get('model') == 'bs_roformer_sw'))
    check('Split Drums sits under the picker with DrumSep\'s state', 'DrumSep' in t['htdemucs'] and
          any(x == ('prop', 'split_drums') for x in out['htdemucs'].items))
    st.model = 'CUSTOM'
    st.show_advanced = True
    adv = drawn(stems_ui.draw_picker)
    props = [x[1] for x in adv.items if x[0] == 'prop']
    check('Advanced: a model per stem and Compare Models (2 or 3 models)',
          all(p in props for p in ('pick_drums', 'pick_bass', 'pick_vocals', 'pick_guitar', 'pick_keys',
                                   'pick_other', 'compare_a', 'compare_b', 'compare_c')) and
          adv.ops('mixxer.reanalyze') and adv.ops('mixxer.reanalyze')[0][3].vals.get('action') == 'COMPARE',
          props)
    check('... Per stem lists the models it runs (%s)' % adv.text()[:120], 'Per stem: runs' in adv.text())
    # the real panel, as a popup, for each pick
    S['data']['pick'] = ['htdemucs', 'bs_roformer_sw', 'CUSTOM']
    st.model = 'htdemucs'
    st.show_advanced = False


def s_picker_shots():
    st = bpy.context.scene.mixxer
    picks = S['data']['pick']
    if not picks:
        return None
    m = picks.pop(0)
    st.model = m
    st.show_advanced = m == 'CUSTOM'
    try:
        with bpy.context.temp_override(**v3d()):
            bpy.ops.wm.call_panel(name='MIXXER_PT_song_options', keep_open=True)
    except Exception as e:
        log('call_panel failed', repr(e))
    S['data']['shot_next'] = 'mod_01_picker_%s' % m.lower()
    return None


def s_picker_shot_take():
    shot(S['data'].pop('shot_next', 'mod_01_picker'))
    esc()
    if S['data']['pick']:
        S['i'] -= 2                                    # the next model's popup
    return None


def browser():
    for w in bpy.context.window_manager.windows:
        for a in w.screen.areas:
            if a.type == 'FILE_BROWSER':
                return w, a
    return None, None


def s_browser_open():
    st = bpy.context.scene.mixxer
    st.model = 'bs_roformer_sw'
    st.show_advanced = False
    with bpy.context.temp_override(**v3d()):
        r = bpy.ops.mixxer.import_song('INVOKE_DEFAULT')
    log('import song browser', r)
    S['data']['browser'] = r


def s_browser_shot():
    w, a = browser()
    check('Import Song opens the file browser', a is not None and 'RUNNING_MODAL' in S['data'].get('browser', ()))
    if a is None:
        return
    sp = a.spaces.active
    try:
        sp.show_region_tool_props = True
    except Exception as e:
        log('tool props', repr(e))
    rg = [r for r in a.regions if r.type == 'TOOL_PROPS']
    check('... with the stem model in its side panel (the same picker)', bool(rg) and rg[0].width > 1,
          [(r.type, r.width) for r in a.regions])
    for r in a.regions:
        r.tag_redraw()
    S['data']['bw'] = w


def s_browser_take():
    w = S['data'].get('bw')
    if w is not None:
        shot('mod_00_import_song_browser') if w == win() else _shot_window(w, 'mod_00_import_song_browser')
        a = next((x for x in w.screen.areas if x.type == 'FILE_BROWSER'), None)
        if a is not None:
            x, y = a.x + a.width // 2, a.y + a.height // 2
            w.event_simulate('ESC', 'PRESS', x=x, y=y)
            w.event_simulate('ESC', 'RELEASE', x=x, y=y)
    bpy.context.scene.mixxer.model = 'htdemucs'


def _shot_window(w, name):
    try:
        with bpy.context.temp_override(window=w):
            bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=2)
            bpy.ops.screen.screenshot(filepath=os.path.join(OUT, name + '.png'))
        log('shot', name)
    except Exception as e:
        log('shot failed', name, repr(e))


def s_browser_gone():
    w, a = browser()
    check('... Escape closes it without importing', a is None and not busy())


def s_drop():
    from mixxer import ops
    st = bpy.context.scene.mixxer
    st.model = 'htdemucs'
    st.show_advanced = False
    st.split_drums = False
    with bpy.context.temp_override(**v3d()):
        r = ops.start_import(bpy.context, FILES, separate=True)
    log('drop', r)
    S['gaps'] = []
    check('a drop starts a background job (the interface keeps drawing)', r == {'FINISHED'} and busy())


def s_wait_drop():
    return wait_job('drop')


def s_after_drop():
    sc = bpy.context.scene
    from mixxer import studio
    roles = sorted(s['mixxer'] for s in studio.strips(sc))
    check('the song is split with Fast (4 stems, the set in use)', sc.get('mixxer_stemset') == 'htdemucs' and
          roles == ['BASS', 'DRUMS', 'MIX', 'OTHER', 'VOCALS'], sc.get('mixxer_stemset'), roles)
    st = sc.mixxer
    st.compare_a, st.compare_b, st.compare_c = 'htdemucs', 'bs_roformer_sw', 'NONE'
    S['data']['gaps_drop'] = max(S['gaps'] or [0])
    S['gaps'] = []
    reanalyze(action='COMPARE')


def s_wait_compare():
    return wait_job('compare')


def s_after_compare():
    from mixxer import stems_ui
    sc = bpy.context.scene
    sets = stems_ui.song_sets(sc.get('mixxer_dir', ''))
    ids = [s['id'] for s in sets]
    res = {s['id']: (s.get('info') or {}).get('residual_db') for s in sets}
    check('Compare Models: Fast and SW are two named sets of the song, each with its residual level %s' % res,
          ids == ['htdemucs', 'bs_roformer_sw'] and all(v is not None for v in res.values()))
    check('... the song keeps the set it had (Fast)', sc.get('mixxer_stemset') == 'htdemucs')
    L = drawn(stems_ui.draw_sets)
    btn = [(x[2], x[3].vals) for x in L.ops('mixxer.reanalyze') if x[3].vals.get('action') == 'STEMS']
    check('the Stem Sets panel: one button per set (a click switches), the residual next to each, and what it means',
          [v['set_id'] for _, v in btn] == ['htdemucs', 'bs_roformer_sw'] and 'not a quality score' in L.text() and
          any(t.endswith(' dB') for t in L.text().split(' | ')), btn, L.text()[:200])
    S['data']['gaps_compare'] = max(S['gaps'] or [0])
    with bpy.context.temp_override(**v3d()):
        bpy.ops.mixxer.open_studio()             # (the Stem Sets panel is the Studio's)
    nudge()


def s_sets_popup():
    try:
        with bpy.context.temp_override(**v3d()):
            bpy.ops.wm.call_panel(name='MIXXER_PT_st_sets', keep_open=True)
    except Exception as e:
        log('call_panel failed', repr(e))


def s_sets_shot():
    shot('mod_02_stem_sets')
    esc()


def s_switch_sw():
    S['gaps'] = []
    reanalyze(action='STEMS', set_id='bs_roformer_sw')


def s_wait_sw():
    return wait_job('sw')


def s_after_sw():
    sc = bpy.context.scene
    from mixxer import studio
    roles = sorted(s['mixxer'] for s in studio.strips(sc))
    ac = bpy.data.objects.get('AUDIO_CTRL')
    check('one click to SW: its six stems are the song\'s (%.1f s, no new split)' % S['data']['dt_sw'],
          sc.get('mixxer_stemset') == 'bs_roformer_sw' and roles == ['BASS', 'DRUMS', 'GUITAR', 'KEYS', 'MIX', 'OTHER',
                                                                      'VOCALS'], roles)
    check('... the visualizers are re-baked from them (guitar and keys channels)', ac is not None and
          'guitar' in ac.get('mx_channels', []) and 'keys_hit' in ac.get('mx_channels', []))
    reanalyze(action='STEMS', set_id='htdemucs')


def s_wait_back():
    return wait_job('back')


def s_after_back():
    sc = bpy.context.scene
    from mixxer import studio
    roles = sorted(s['mixxer'] for s in studio.strips(sc))
    ac = bpy.data.objects.get('AUDIO_CTRL')
    check('... and back to Fast in %.1f s (its analysis was kept)' % S['data']['dt_back'],
          sc.get('mixxer_stemset') == 'htdemucs' and roles == ['BASS', 'DRUMS', 'MIX', 'OTHER', 'VOCALS'] and
          S['data']['dt_back'] < 15)
    check('... the guitar channel goes silent with Fast (no curve left over)', 'guitar' not in
          ac.get('mx_channels', []) and float(ac.get('guitar', 0.0)) == 0.0)
    S['gaps'] = []
    reanalyze(action='DRUMS_ON')


def s_wait_drums():
    return wait_job('drums')


def s_after_drums():
    sc = bpy.context.scene
    from mixxer import audioview as av, logicui, studio
    sts = studio.strips(sc)
    drums, pieces = studio.drum_group(sts)
    check('Split Drums: DrumSep\'s pieces join the song (%.0f s)' % S['data']['dt_drums'],
          bool(sc.get('mixxer_drumsplit')) and drums is not None and
          sorted(p['mixxer'] for p in pieces) == ['CYMBALS', 'DRUMREST', 'HIHAT', 'KICK', 'SNARE', 'TOMS'])
    D = av.song_data(sc)
    rows = [k for kind, k, _ in logicui.track_rows(sc, D) if kind == 'lane']
    check('... sub-tracks inside the Drums track in the Studio', rows[rows.index('drums') + 1:rows.index('drums') + 7]
          == ['kick', 'snare', 'toms', 'hats', 'cymbals', 'drumrest'], rows)
    S['data']['gaps_drums'] = max(S['gaps'] or [0])
    for a in win().screen.areas:
        a.tag_redraw()
    nudge()


def s_studio_shot():
    shot('mod_03_studio_drum_pieces', swaps=3)
    nudge()


def s_studio_closed():
    from mixxer import tracks
    tracks.set_drums_open(bpy.context.scene, False)
    for a in win().screen.areas:
        a.tag_redraw()
    nudge()


def s_studio_closed_shot():
    from mixxer import tracks
    shot('mod_04_studio_drums_closed', swaps=3)
    tracks.set_drums_open(bpy.context.scene, True)


def s_cancel_start():
    sc = bpy.context.scene
    st = sc.mixxer
    S['data']['before'] = (sc.get('mixxer_stemset'), bool(sc.get('mixxer_drumsplit')))
    st.compare_a, st.compare_b, st.compare_c = 'htdemucs', 'bs_roformer_sw', 'htdemucs_ft'
    S['gaps'] = []
    reanalyze(action='COMPARE')
    S['data']['t_cancel'] = time.time()


def s_cancel_mid():
    from mixxer import jobs
    sc = bpy.context.scene
    msg = sc.mixxer.status
    # Fast and SW are reused: the first 'Loading' or 'Splitting' is Best (htdemucs_ft) at work
    if busy() and not any(w in msg for w in ('htdemucs_ft', 'Splitting', 'Loading')) and \
            time.time() - S['data']['t_cancel'] < 120:
        nudge()
        return 0.25
    log('cancelling at', repr(msg))
    with bpy.context.temp_override(**v3d()):
        r = bpy.ops.mixxer.cancel()
    log('cancel', r)
    check('Cancel stops the split', r == {'FINISHED'} and not jobs.busy(sc), sc.mixxer.status)
    return None


def s_after_cancel():
    from mixxer.engine import stemsets
    sc = bpy.context.scene
    d = sc.get('mixxer_dir', '')
    check('... nothing of the cancelled split is kept, the song is as it was',
          stemsets.read_listing(d, 'htdemucs_ft') is None and
          (sc.get('mixxer_stemset'), bool(sc.get('mixxer_drumsplit'))) == S['data']['before'] and
          not sc.mixxer.busy, S['data']['before'])
    gaps = {k: round(S['data'].get(k, 0.0), 2) for k in ('gaps_drop', 'gaps_compare', 'gaps_drums')}
    gaps['cancel'] = round(max(S['gaps'] or [0]), 2)
    check('the interface kept drawing while the jobs ran (longest pause between UI timer ticks %s s)' % gaps,
          max(gaps.values()) < 1.5)


def s_end():
    log('RESULT pass %d fail %d' % (S['pass'], S['fail']))
    json.dump({'pass': S['pass'], 'fail': S['fail']}, open(os.path.join(OUT, 'result.json'), 'w'))
    LOG.close()
    with bpy.context.temp_override(**v3d()):
        bpy.ops.wm.quit_blender()


STEPS = [(s_start, 1.0), (s_picker, 0.5), (s_picker_shots, 0.8), (s_picker_shot_take, 0.6),
         (s_browser_open, 1.5), (s_browser_shot, 1.0), (s_browser_take, 1.0), (s_browser_gone, 0.5),
         (s_drop, 1.0), (s_wait_drop, 1.0), (s_after_drop, 1.0), (s_wait_compare, 1.0), (s_after_compare, 2.0),
         (s_sets_popup, 0.8), (s_sets_shot, 0.6), (s_switch_sw, 1.0), (s_wait_sw, 1.0), (s_after_sw, 1.0), (s_wait_back, 1.0),
         (s_after_back, 1.0), (s_wait_drums, 1.0), (s_after_drums, 2.5), (s_studio_shot, 1.0),
         (s_studio_closed, 1.0), (s_studio_closed_shot, 1.0), (s_cancel_start, 1.0), (s_cancel_mid, 1.0),
         (s_after_cancel, 1.0), (s_end, 1.0)]


def tick():
    from mixxer import jobs
    now = time.time()
    running = bool(jobs.JOBS)               # (a pause that began and ended while a job ran: not the bake after it)
    if S['last_tick'] is not None and running and S.get('was_running'):
        S['gaps'].append(now - S['last_tick'])
    S['last_tick'] = now
    S['was_running'] = running
    if now - S['t0'] > 1500:
        log('TIMEOUT')
        s_end()
        return None
    if now < S['ts'] + S['wait']:
        return 0.1
    if S['i'] >= len(STEPS):
        return None
    fn, wait = STEPS[S['i']]
    try:
        r = fn()
    except Exception:
        S['fail'] += 1
        log('ERROR in', fn.__name__, traceback.format_exc())
        r = None
    if isinstance(r, (int, float)) and r is not None:
        S['ts'], S['wait'] = time.time(), float(r)
        S['last_tick'] = time.time()
        return 0.1
    S['i'] += 1
    S['ts'], S['wait'] = time.time(), wait
    S['last_tick'] = time.time()
    return 0.1


bpy.app.timers.register(tick, first_interval=1.5, persistent=True)
