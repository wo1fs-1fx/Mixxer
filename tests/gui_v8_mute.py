"""GUI test: mute / solo of the stems reach the 3D waveform in the viewport (the evaluated visualizers, not only
the data), inside Mixxer.app (simulated input).

    Mixxer --enable-event-simulate --python gui_v8_mute.py
    env: MX_TEST_OUT (folder), MX_TEST_UNISON (the Unison folder: 4 stems + the song), MX_TEST_CACHE (song cache),
         MX_TEST_LOOK (optional: a Look key to test with, default the import's own)

Never saves anything. PASS / FAIL lines go to gui_log.txt, screenshots next to it."""
import json
import os
import time
import traceback

import bpy
import numpy as np

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_v8_mute'))
UNISON = os.environ.get('MX_TEST_UNISON', os.path.expanduser('~/Desktop/Mixxer/Unison'))
LOOK = os.environ.get('MX_TEST_LOOK', '')
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'gui_log.txt'), 'w')
S = {'t0': time.time(), 'i': 0, 'ts': time.time(), 'wait': 0.0, 'pass': 0, 'fail': 0, 'data': {}}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXMUTE', *a, flush=True)


def check(name, ok, *info):
    S['pass' if ok else 'fail'] += 1
    log('PASS' if ok else 'FAIL', name, *info)


def win():
    return bpy.context.window_manager.windows[0]


def area(t, w=None):
    w = w or win()
    return next((a for a in w.screen.areas if a.type == t), None)


def region(a):
    return next((r for r in a.regions if r.type == 'WINDOW'), a.regions[0])


def ctx3d():
    a = area('VIEW_3D')
    return {'window': win(), 'area': a, 'region': region(a)}


def shot(name):
    try:
        with bpy.context.temp_override(window=win()):
            bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=2)
            bpy.ops.screen.screenshot(filepath=os.path.join(OUT, name + '.png'))
        log('shot', name)
    except Exception as e:
        log('shot failed', name, repr(e))


def nudge():
    a = area('VIEW_3D')
    S['data']['nx'] = S['data'].get('nx', a.x + 300) + 3
    win().event_simulate('MOUSEMOVE', 'NOTHING', x=S['data']['nx'], y=a.y + 300)


def evaluated():
    """{layer: vertex positions} of the visualizers as the viewport shows them."""
    from mixxer.viz import layers
    dg = bpy.context.evaluated_depsgraph_get()
    out = {}
    for o in layers.layer_objects():
        if o.hide_viewport:
            continue
        me = o.evaluated_get(dg).data
        v = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get('co', v)
        out[o.name] = v
    return out


def diff(a, b):
    out = {}
    for k in a:
        if k in b and len(a[k]) == len(b[k]) and len(a[k]):
            out[k] = round(float(np.abs(a[k] - b[k]).mean()), 5)
        elif k in b:
            out[k] = 'topology %d -> %d' % (len(a[k]), len(b[k]))
    return out


def strip_of(lane):
    from mixxer import studio
    for s in studio.strips(bpy.context.scene):
        if studio._lane(s) == lane:
            return s.name
    return None


# ------------------------------------------------------------------------------------ steps
def s_import():
    from mixxer import ops
    from mixxer.engine import roles
    sc = bpy.context.scene
    cache = os.environ.get('MX_TEST_CACHE', '')
    if cache:
        os.makedirs(cache, exist_ok=True)
        sc.mixxer.cache_dir = cache
    files = sorted(os.path.join(UNISON, f) for f in os.listdir(UNISON) if f.lower().endswith(('.wav', '.mp3')))
    rm = {i['path']: i['role'] for i in roles.assign_roles(files)}
    with bpy.context.temp_override(**ctx3d()):
        r = ops.start_import(bpy.context, files, separate=False, role_map=rm)
    log('import', r)
    S['data']['t'] = time.time()


def s_wait():
    sc = bpy.context.scene
    if sc.mixxer.busy or (not sc.get('mixxer_song') and time.time() - S['data']['t'] < 60):
        return 1.0
    log('imported', sc.mixxer.status, '| look', sc.get('mx_look'))


def s_setup():
    from mixxer import bake
    from mixxer.viz import layers
    sc = bpy.context.scene
    if LOOK:
        layers.apply_look(LOOK)
    info = bake.song(sc) or {}
    drop = next((s['start'] for s in info.get('sections', []) if s.get('drop_start')), 60.0)
    sc.frame_set(int(sc.frame_start + (drop + 6.0) * info.get('fps', 24)))
    log('frame', sc.frame_current, 'layers', [(o.name, o.get('mx_style'),
                                               layers.get_input(layers.viz_mod(o), 'Source'))
                                              for o in layers.layer_objects()])
    from mixxer import studio
    log('vis_follow', sc.mixxer_studio.vis_follow, 'monitor', studio.monitor(sc), 'heard', studio.heard_map(sc))
    S['data']['ev0'] = evaluated()
    nudge()


def s_shot0():
    shot('m01_all_playing')


def s_solo_drums():
    S['data']['solo_t'] = time.time()
    with bpy.context.temp_override(**ctx3d()):
        r = bpy.ops.mixxer.stem_solo(name=strip_of('drums'))
    log('solo drums', r)
    nudge()


def s_solo_check():
    from mixxer import studio
    sc = bpy.context.scene
    ev = evaluated()
    d = diff(S['data']['ev0'], ev)
    log('heard', studio.heard_map(sc), 'monitor', studio.monitor(sc))
    check('S on Drums: the 3D waveform in the viewport changes at once (the drums alone)',
          d and all(v != 0.0 for v in d.values()), d, '%.2fs' % (time.time() - S['data']['solo_t']))
    S['data']['ev_solo'] = ev
    nudge()


def s_shot_solo():
    shot('m02_solo_drums')


def s_solo_off():
    with bpy.context.temp_override(**ctx3d()):
        bpy.ops.mixxer.stem_solo(name=strip_of('drums'))
    nudge()


def s_solo_off_check():
    ev = evaluated()
    d = diff(S['data']['ev0'], ev)
    check('S again: the waveform is back as it was', d and all(isinstance(v, float) and v < 1e-3
                                                              for v in d.values()), d)
    nudge()


def s_mute_drums():
    S['data']['mute_t'] = time.time()
    with bpy.context.temp_override(**ctx3d()):
        r = bpy.ops.mixxer.stem_mute(name=strip_of('drums'))
    log('mute drums', r)
    nudge()


def s_mute_check():
    from mixxer import studio
    sc = bpy.context.scene
    ev = evaluated()
    d = diff(S['data']['ev0'], ev)
    log('heard', studio.heard_map(sc), 'monitor', studio.monitor(sc))
    check('M on Drums: the 3D waveform changes at once (the song without its drums)',
          d and all(v != 0.0 for v in d.values()), d, '%.2fs' % (time.time() - S['data']['mute_t']))
    S['data']['ev_mute'] = ev
    nudge()


def s_job_wait():
    from mixxer import fx
    sc = bpy.context.scene
    sig = fx.signature(fx.desired(sc))
    ls = fx.last(sc)
    if (fx.busy() or ls.get('sig') != sig) and time.time() - S['data']['mute_t'] < 120:
        return 1.0
    log('fx job', 'measured' if ls.get('sig') == sig else 'not run', '%.1fs' % (time.time() - S['data']['mute_t']),
        'failed' if ls.get('failed') == sig else '')
    check('The FX job measures what you hear now (an MP3 song: it used to fail decoding it)',
          ls.get('sig') == sig and ls.get('failed') != sig, sc.mixxer.status)
    nudge()


def s_after_job_check():
    ev = evaluated()
    d0 = diff(S['data']['ev0'], ev)
    dm = diff(S['data']['ev_mute'], ev)
    check('... and still without the drums once the FX job has measured it (not back to the full song)',
          d0 and all(isinstance(v, float) and v > 0.25 * S['data'].get('mute_d', 0.0) and v != 0.0
                     for v in d0.values()), 'vs all playing', d0, 'vs instant', dm)
    nudge()


def s_shot_after_job():
    shot('m04_mute_drums_after_job')


def s_shot_mute():
    shot('m03_mute_drums')


def s_vse_mute():
    """Blender's own sequencer: muting a strip there is a mute too."""
    sc = bpy.context.scene
    with bpy.context.temp_override(**ctx3d()):
        bpy.ops.mixxer.stem_mute(name=strip_of('drums'))         # (un-mute the drums first)
    st = sc.sequence_editor.strips.get(strip_of('bass'))
    st.mute = True
    S['data']['vse_t'] = time.time()
    nudge()


def s_vse_check():
    from mixxer import studio
    sc = bpy.context.scene
    st = sc.sequence_editor.strips.get(strip_of('bass'))
    h = studio.heard_map(sc)
    ev = evaluated()
    d = diff(S['data']['ev0'], ev)
    check('Muting the bass strip in Blender\'s sequencer: it stays muted and counts as M',
          st.mute and not h.get('bass', True), st.mute, h)
    check('... and the 3D waveform follows', d and all(v != 0.0 for v in d.values()), d)
    st.mute = False                                            # un-mute it there again
    S['data']['vse_t'] = time.time()
    nudge()


def s_vse_unmute_check():
    from mixxer import studio
    sc = bpy.context.scene
    st = sc.sequence_editor.strips.get(strip_of('bass'))
    h = studio.heard_map(sc)
    ev = evaluated()
    d = diff(S['data']['ev0'], ev)
    check('Un-muting it in the sequencer: heard again, M off', not st.mute and h.get('bass') and
          not studio.user_mute(st), st.mute, h)
    S['data']['ev_stems'] = ev
    log('vs all playing (mix file vs stems summed)', d)
    nudge()


def s_channel_mute():
    """A muted channel in Blender's sequencer (the speaker in its header) silences what is on it."""
    sc = bpy.context.scene
    st = sc.sequence_editor.strips.get(strip_of('drums'))
    S['data']['drum_channel'] = st.channel
    sc.sequence_editor.channels[st.channel].mute = True
    nudge()


def s_channel_mute_check():
    from mixxer import studio
    sc = bpy.context.scene
    h = studio.heard_map(sc)
    ev = evaluated()
    d = diff(S['data']['ev_stems'], ev)
    check('Muting the drums\' channel in the sequencer: the drums go quiet in the visuals too',
          not h.get('drums', True) and d and all(v != 0.0 for v in d.values()), h, d)
    sc.sequence_editor.channels[S['data']['drum_channel']].mute = False
    nudge()


def s_channel_unmute_check():
    from mixxer import studio
    sc = bpy.context.scene
    h = studio.heard_map(sc)
    ev = evaluated()
    d = diff(S['data']['ev_stems'], ev)
    check('... and back when the channel is un-muted', h.get('drums') and
          all(isinstance(v, float) and v < 1e-3 for v in d.values()), h, d)


def s_end():
    log('RESULT pass %d fail %d' % (S['pass'], S['fail']))
    json.dump({'pass': S['pass'], 'fail': S['fail']}, open(os.path.join(OUT, 'result.json'), 'w'))
    LOG.close()
    with bpy.context.temp_override(window=win()):
        bpy.ops.wm.quit_blender()


STEPS = [(s_import, 1.0), (s_wait, 1.0), (s_setup, 1.5), (s_shot0, 0.3), (s_solo_drums, 0.6), (s_solo_check, 0.6),
         (s_shot_solo, 0.3), (s_solo_off, 0.8), (s_solo_off_check, 0.5), (s_mute_drums, 0.6), (s_mute_check, 0.6),
         (s_shot_mute, 0.3), (s_job_wait, 1.0), (s_after_job_check, 0.5), (s_shot_after_job, 0.3), (s_vse_mute, 1.6), (s_vse_check, 1.6),
         (s_vse_unmute_check, 0.5), (s_channel_mute, 1.6), (s_channel_mute_check, 1.6), (s_channel_unmute_check, 0.5),
         (s_end, 1.0)]


def tick():
    if time.time() - S['t0'] > 400:
        log('TIMEOUT')
        s_end()
        return None
    if time.time() < S['ts'] + S['wait']:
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
        return 0.1
    S['i'] += 1
    S['ts'], S['wait'] = time.time(), wait
    return 0.1


bpy.app.timers.register(tick, first_interval=1.5, persistent=True)
