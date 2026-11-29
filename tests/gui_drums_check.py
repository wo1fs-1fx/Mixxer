"""The drum-loop case from the user's report, run inside Mixxer.app with simulated clicks:

    Mixxer --enable-event-simulate --python gui_drums_check.py
    env: MX_TEST_OUT (folder), MX_TEST_FILES (the drum loop), MX_TEST_CACHE (song cache folder for the test)

Solo / mute on the Drums strip and the Mix track with a one-bar drum loop: what you hear (strip mutes, the monitor)
and what the visuals get (Visuals Follow) after each click, plus an Audio FX plug-in on the drums. Results go to
drums_log.txt (PASS / FAIL lines) and screenshots next to it."""
import json
import os
import time
import traceback

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_drums'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
CACHE = os.environ.get('MX_TEST_CACHE', '')
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'drums_log.txt'), 'w')
S = {'pass': 0, 'fail': 0, 't0': time.time()}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXDRUMS', *a, flush=True)


def check(name, ok, *info):
    S['pass' if ok else 'fail'] += 1
    log('PASS' if ok else 'FAIL', name, *info)


def win():
    return bpy.context.window_manager.windows[0]


def ctx(area_type='VIEW_3D'):
    w = win()
    area = next((a for a in w.screen.areas if a.type == area_type), None) or \
        max(w.screen.areas, key=lambda a: a.width * a.height)
    region = next((r for r in area.regions if r.type == 'WINDOW'), area.regions[0])
    return {'window': w, 'screen': w.screen, 'area': area, 'region': region}


def shot(name):
    try:
        with bpy.context.temp_override(**ctx()):
            bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=1)     # draw now: the shot shows this state
            bpy.ops.screen.screenshot(filepath=os.path.join(OUT, name + '.png'))
    except Exception as e:
        log('shot failed', name, repr(e))


def scope(mode):
    for a in win().screen.areas:
        t = getattr(a.spaces.active, 'node_tree', None) if a.type == 'NODE_EDITOR' else None
        if t is not None and getattr(t, 'bl_idname', '') == 'MixxerScopeTree' and t.mx_mode == mode:
            return a
    return None


def region_of(a):
    return next(r for r in a.regions if r.type == 'WINDOW')


def find(mode, kind, **match):
    from mixxer import logicui
    a = scope(mode)
    for z in logicui.ZONES.get(a.as_pointer(), []) if a else []:
        if z.kind == kind and all(z.d.get(k) == v for k, v in match.items()):
            return a, z
    return a, None


def ev(t, v, x, y):
    win().event_simulate(t, v, x=x, y=y)


def click(mode, kind, **match):
    a, z = find(mode, kind, **match)
    if z is None:
        log('no zone', mode, kind, match)
        return False
    r = region_of(a)
    x, y = int(r.x + (z.x0 + z.x1) / 2), int(r.y + (z.y0 + z.y1) / 2)
    ev('MOUSEMOVE', 'NOTHING', x, y)
    ev('LEFTMOUSE', 'PRESS', x, y)
    ev('LEFTMOUSE', 'RELEASE', x, y)
    return True


def state():
    from mixxer import studio
    sc = bpy.context.scene
    return {'monitor': studio.monitor(sc), 'heard': studio.heard_map(sc),
            'muted': {k: s.mute for k, s in strips().items()}}


def strips():
    from mixxer import audioview
    return audioview._strips(bpy.context.scene)


def chan_peak(name):
    """The visuals' view of a channel: its peak over the song (AUDIO_CTRL keys)."""
    from mixxer import bake
    ac = bpy.data.objects.get('AUDIO_CTRL')
    if ac is None:
        return None
    for fc in bake._fcurves(ac):
        if fc.data_path == '["%s"]' % name:
            n = len(fc.keyframe_points)
            if not n:
                return 0.0
            import numpy as np
            co = np.empty(2 * n, np.float32)
            fc.keyframe_points.foreach_get('co', co)
            return round(float(np.abs(co[1::2]).max()), 4)
    return None


def fx_idle():
    from mixxer import fx
    sc = bpy.context.scene
    return not fx.busy() and fx.last(sc).get('sig') == fx.signature(fx.desired(sc))


def wait_fx(limit=60):
    t0 = time.time()
    while not fx_idle() and time.time() - t0 < limit:
        yield 0.3
    log('  fx idle after %.1f s' % (time.time() - t0))


def steps():
    yield 4.0
    sc = bpy.context.scene
    if CACHE:
        os.makedirs(CACHE, exist_ok=True)
        sc.mixxer.cache_dir = CACHE
    with bpy.context.temp_override(**ctx()):
        r = bpy.ops.mixxer.import_audio('EXEC_DEFAULT', filepath=FILES[0])
    log('import', r)
    yield 2.0
    while bpy.context.scene.mixxer.busy and time.time() - S['t0'] < 900:
        yield 1.0
    sc = bpy.context.scene
    log('imported |', sc.mixxer.status, '| error', sc.mixxer.error)
    log('song dir', sc.get('mixxer_dir'))
    check('the song stays out of ~/Music/Mixxer', not CACHE or str(sc.get('mixxer_dir', '')).startswith(CACHE),
          sc.get('mixxer_dir'))
    log('strips', sorted(strips()), 'state', state())
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.open_studio()
    yield 3.0
    shot('d01_studio')
    st0 = state()
    check('a new song plays the mix (stems silent)', st0['monitor'] == 'MIX' and st0['heard'].get('mix') and
          not any(v for k, v in st0['heard'].items() if k != 'mix'), st0)
    base = {c: chan_peak(c) for c in ('kick', 'snare', 'hats', 'bass', 'other', 'vocals', 'mix')}
    log('channel peaks (originals)', base)

    # --- solo the drums in the mixer
    click('MIXER', 'solo', lane='drums')
    yield 0.6
    yield from wait_fx()
    st = state()
    check('S on Drums: you hear only the drums', st['monitor'] == 'STEMS' and st['heard'].get('drums') and
          not any(v for k, v in st['heard'].items() if k != 'drums'), st)
    pk = {c: chan_peak(c) for c in ('kick', 'bass', 'other', 'vocals', 'mix')}
    check('... and the visuals follow: other stems go quiet, the kick stays', (pk['kick'] or 0) > 0 and
          (pk['bass'] or 0) == 0 and (pk['other'] or 0) == 0, pk)
    yield 0.5
    shot('d02_drums_solo')

    # --- unsolo, mute the drums
    click('MIXER', 'solo', lane='drums')
    yield 0.6
    click('MIXER', 'mute', lane='drums')
    yield 0.6
    yield from wait_fx()
    st = state()
    check('M on Drums: the drums go silent, the other stems play', st['monitor'] == 'STEMS' and
          not st['heard'].get('drums') and st['heard'].get('bass') and st['muted'].get('drums'), st)
    pk = {c: chan_peak(c) for c in ('kick', 'snare', 'hats', 'bass')}
    check('... and the drum channels go quiet in the visuals', (pk['kick'] or 0) == 0 and (pk['snare'] or 0) == 0,
          pk)
    yield 0.5
    shot('d03_drums_mute')
    click('MIXER', 'mute', lane='drums')
    yield 0.6
    yield from wait_fx()
    st = state()
    check('M again: the drums play again', st['heard'].get('drums') and not st['muted'].get('drums'), st)
    pk = {c: chan_peak(c) for c in ('kick', 'snare')}
    check('... and the visuals get them back', abs((pk['kick'] or 0) - (base['kick'] or 0)) < 1e-3, pk, base)

    # --- the Mix track in the Tracks view
    click('TRACKS', 'mute', lane='mix')
    yield 0.6
    yield from wait_fx()
    st = state()
    check('M on the Mix track: back to the mix, muted: silence', st['monitor'] == 'MIX' and
          not any(st['heard'].values()), st)
    yield 0.5
    shot('d04_mix_muted')
    click('TRACKS', 'mute', lane='mix')
    yield 0.6
    yield from wait_fx()
    st = state()
    check('M again: the mix plays', st['monitor'] == 'MIX' and st['heard'].get('mix'), st)
    pk = {c: chan_peak(c) for c in ('kick', 'mix')}
    check('... visuals back to the originals', abs((pk['kick'] or 0) - (base['kick'] or 0)) < 1e-3 and
          abs((pk['mix'] or 0) - (base['mix'] or 0)) < 1e-3, pk)

    # --- solo in the Tracks view, then the control bar's Solo button clears it
    click('TRACKS', 'solo', lane='drums')
    yield 0.6
    st = state()
    check('S in the drums track header: drums only', st['heard'].get('drums') and
          not st['heard'].get('mix'), st)
    click('CONTROL', 'tx_solo')
    yield 0.6
    st = state()
    check('control bar Solo clears it (the stems all play)', all(st['heard'].get(k) for k in st['heard']
                                                                if k not in ('mix', 'sfx')), st)

    # --- an Audio FX plug-in on the drums, then play
    a = scope('MIXER')
    with bpy.context.temp_override(window=win(), screen=win().screen, area=a, region=region_of(a)):
        r = bpy.ops.mixxer.afx_add(ptype='bitcrusher', lane='drums', index=0)
    log('afx_add', r)
    yield 1.0
    yield from wait_fx(90)
    s = strips().get('drums')
    p = bpy.path.abspath(s.sound.filepath) if s is not None and s.sound else ''
    check('Bitcrusher on the drums: the drums play the processed file', (os.sep + 'fx' + os.sep) in p, p)
    sc.frame_set(sc.frame_start + 10)
    with bpy.context.temp_override(**ctx('NODE_EDITOR')):
        bpy.ops.screen.animation_play()
    yield 1.6
    shot('d05_playing_bitcrusher')
    with bpy.context.temp_override(**ctx('NODE_EDITOR')):
        bpy.ops.screen.animation_cancel(restore_frame=False)
    log('RESULT pass %d fail %d' % (S['pass'], S['fail']))
    json.dump({'pass': S['pass'], 'fail': S['fail']}, open(os.path.join(OUT, 'result.json'), 'w'))
    LOG.close()
    with bpy.context.temp_override(**ctx()):
        bpy.ops.wm.quit_blender()


GEN = steps()


def tick():
    try:
        return next(GEN)
    except StopIteration:
        return None
    except Exception:
        log('ERROR', traceback.format_exc())
        return None


bpy.app.timers.register(tick, first_interval=1.0)
