"""GUI test for Mixxer v7 inside Mixxer.app (simulated input):

    Mixxer --enable-event-simulate --python gui_v7_test.py
    env: MX_TEST_OUT (folder), MX_TEST_UNISON (the Unison folder: 4 stems + the song), MX_TEST_CACHE (song cache)

The transparent template as the default file, Import Song / Import Stems (the roles dialog, confirmed with Return),
the Logo / Spline visualizer, pyro & smoke, the orbit presets. Never saves anything. PASS / FAIL lines go to
gui_log.txt, screenshots next to it."""
import json
import math
import os
import time
import traceback

import bpy
import numpy as np

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_v7'))
UNISON = os.environ.get('MX_TEST_UNISON', os.path.expanduser('~/Desktop/Mixxer/Unison'))
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'gui_log.txt'), 'w')
S = {'t0': time.time(), 'i': 0, 'ts': time.time(), 'wait': 0.0, 'pass': 0, 'fail': 0, 'data': {}}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXGUI7', *a, flush=True)


def check(name, ok, *info):
    S['pass' if ok else 'fail'] += 1
    log('PASS' if ok else 'FAIL', name, *info)


def win():
    return bpy.context.window_manager.windows[0]


def ctx(area_type='VIEW_3D', w=None):
    w = w or win()
    area = next((a for a in w.screen.areas if a.type == area_type), None) or \
        max(w.screen.areas, key=lambda a: a.width * a.height)
    region = next((r for r in area.regions if r.type == 'WINDOW'), area.regions[0])
    return {'window': w, 'screen': w.screen, 'area': area, 'region': region}


def shot(name, w=None):
    try:
        with bpy.context.temp_override(**({'window': w} if w is not None else ctx())):
            bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=2)     # the shot reads the frame before
            bpy.ops.screen.screenshot(filepath=os.path.join(OUT, name + '.png'))
        log('shot', name)
    except Exception as e:
        log('shot failed', name, repr(e))


def ev(t, v, x, y, **kw):
    win().event_simulate(t, v, x=x, y=y, **kw)


def nudge():
    S['data']['nx'] = S['data'].get('nx', 400) + 3
    ev('MOUSEMOVE', 'NOTHING', S['data']['nx'], 400)


def unison_files():
    fs = sorted(os.path.join(UNISON, f) for f in os.listdir(UNISON) if not f.startswith('.'))
    return [f for f in fs if f.lower().endswith(('.wav', '.mp3'))]


def props_area():
    return next((a for a in win().screen.areas if a.type == 'PROPERTIES'), None)


def kick_frame(after=0):
    from mixxer import bake
    sc = bpy.context.scene
    d = sc.get('mixxer_dir', '')
    z = np.load(os.path.join(d, 'arrays.npz'))
    k = z['ch_kick']
    info = bake.song(sc) or {}
    drop = next((s['start'] for s in info.get('sections', []) if s.get('drop_start')), 60.0)
    f0 = int(drop * info.get('fps', 24)) + after
    hits = [i for i in range(f0, min(len(k), f0 + 600)) if k[i] > 0.7 and k[i - 1] < 0.5]
    return (hits[0] if hits else f0) + 1


# ------------------------------------------------------------------------------------ steps
def s_start():
    sc = bpy.context.scene
    log('window', win().width, win().height, 'file', bpy.data.filepath or '(startup)')
    check('the default file is the transparent template', sc.render.film_transparent and
          sc.get('mx_env') == 'TRANSPARENT' and bpy.data.objects.get('FX_Fog') is not None and
          bpy.data.objects['FX_Fog'].hide_render, sc.render.film_transparent, sc.get('mx_env'))
    nudge()
    shot('v7_01_transparent_startup')
    cache = os.environ.get('MX_TEST_CACHE', '')
    if cache:
        os.makedirs(cache, exist_ok=True)
        sc.mixxer.cache_dir = cache


def s_panel_buttons():
    from mixxer import ui
    import inspect
    src = inspect.getsource(ui.draw_song)
    check('the Mixxer panel has Import Song and Import Stems', "'mixxer.import_song'" in src and
          "'mixxer.import_stems'" in src)


def s_stems_dialog():
    files = unison_files()
    log('unison files', [os.path.basename(f) for f in files])
    S['data']['files'] = files
    a = ctx()['area']
    S['data']['nx'] = a.x + a.width // 2
    ev('MOUSEMOVE', 'NOTHING', a.x + a.width // 2, a.y + a.height // 2)     # the dialog opens under the mouse
    with bpy.context.temp_override(**ctx()):
        r = bpy.ops.mixxer.stem_roles('INVOKE_DEFAULT', paths=json.dumps(files))
    log('stem roles dialog', r)


def s_stems_dialog_shot():
    shot('v7_02_import_stems_dialog')
    a = ctx()['area']
    x, y = a.x + a.width // 2, a.y + a.height // 2
    S['data']['t_import'] = time.time()
    ev('RET', 'PRESS', x, y)            # Import
    ev('RET', 'RELEASE', x, y)


def s_wait_import():
    st = bpy.context.scene.mixxer
    if st.busy or (not bpy.context.scene.get('mixxer_song') and time.time() - S['data']['t_import'] < 20):
        return 1.0 if time.time() - S['ts'] < 600 else None
    log('import finished |', st.status, '| error', st.error, '%.1fs' % (time.time() - S['data']['t_import']))
    return None


def s_import_check():
    from mixxer import bake
    sc = bpy.context.scene
    info = bake.song(sc) or {}
    srcs = sorted(s['role'] for s in info.get('sources', []))
    check('Import Stems: the roles dialog, Return imports the Unison stems as they are (no splitting)',
          srcs == ['BASS', 'DRUMS', 'KEYS', 'MIX', 'SYNTH'] and not sc.mixxer.error, srcs, sc.mixxer.error)
    check('... into the transparent template (it stays transparent)', sc.render.film_transparent and
          sc.get('mx_env') == 'TRANSPARENT')
    r = sc.render
    check('... and Blender\'s output is preset to ProRes 4444 with alpha', r.image_settings.file_format == 'FFMPEG'
          and r.ffmpeg.codec == 'PRORES' and r.image_settings.color_mode == 'RGBA', r.ffmpeg.codec)
    b = info.get('beats', {})
    log('tempo', b.get('bpm'), b.get('mode'), b.get('bpm_min'), b.get('bpm_max'))
    sc.frame_set(kick_frame())
    nudge()


def s_imported_shot():
    shot('v7_03_unison_imported')


def s_logo():
    from mixxer.viz import layers
    sc = bpy.context.scene
    with bpy.context.temp_override(**ctx()):
        r = bpy.ops.mixxer.add_layer(style='SPLINE')
    objs = layers.layer_objects()
    lay = next((o for o in objs if o.get('mx_style') == 'SPLINE'), None)
    S['data']['logo'] = lay.name if lay else None
    sc.mixxer.active_layer = objs.index(lay) if lay else 0
    m = layers.viz_mod(lay)
    layers.set_input(m, 'Text', 'UNISON')
    for o in objs:
        if o != lay:
            o.hide_viewport = True              # the logo alone for the screenshot
    sc.frame_set(kick_frame())
    dg = bpy.context.evaluated_depsgraph_get()
    n = len(lay.evaluated_get(dg).data.vertices) if lay else 0
    check('Logo / Spline from the Add menu: the typed text emits the music', r == {'FINISHED'} and n > 1000, r, n)
    nudge()


def s_logo_shot():
    shot('v7_04_logo_unison')
    from mixxer.viz import layers
    lay = bpy.data.objects.get(S['data'].get('logo') or '')
    if lay is not None:
        layers.set_input(layers.viz_mod(lay), 'Mode', 'Spikes')
    nudge()


def s_logo_spikes_shot():
    shot('v7_05_logo_spikes')
    from mixxer.viz import layers
    lay = bpy.data.objects.get(S['data'].get('logo') or '')
    if lay is not None:
        layers.set_input(layers.viz_mod(lay), 'Mode', 'Waveform')


def s_pyro():
    from mixxer.viz import layers
    sc = bpy.context.scene
    with bpy.context.temp_override(**ctx()):
        r = bpy.ops.mixxer.add_layer(style='PYRO')
    py = next((o for o in layers.layer_objects() if o.get('mx_style') == 'PYRO'), None)
    S['data']['pyro'] = py.name if py else None
    f = kick_frame() + 5
    t = time.time()
    for i in range(12):
        sc.frame_set(f + i)
    per = (time.time() - t) / 12
    check('Pyro & Smoke from the Add menu: flame jets on the kick, quick to play (%.0f ms a frame)' % (per * 1000),
          r == {'FINISHED'} and py is not None and per < 0.2, r)
    sc.frame_set(f + 2)
    nudge()


def s_pyro_shot():
    shot('v7_06_pyro_kick')
    from mixxer.viz import layers
    py = bpy.data.objects.get(S['data'].get('pyro') or '')
    if py is not None:
        m = layers.viz_mod(py)
        layers.set_input(m, 'Style', 'Smoke Jet')
        layers.set_input(m, 'Pattern', 'All')
    nudge()


def s_pyro_smoke_shot():
    shot('v7_07_pyro_co2')
    from mixxer.viz import layers
    py = bpy.data.objects.get(S['data'].get('pyro') or '')
    if py is not None:
        m = layers.viz_mod(py)
        layers.set_input(m, 'Style', 'Flame Jet')
        layers.set_input(m, 'Pattern', 'Chase')


def s_orbit():
    from mixxer import orbits, transport
    sc = bpy.context.scene
    for o in bpy.data.objects:
        if o.get('mx_style') and o.get('mx_style') not in ('SPLINE', 'PYRO'):
            o.hide_viewport = False
    sc.mixxer_orbit.preset = 'AUTO'
    c = orbits.ctrl()
    check('Orbit following the song: on (the rig on mode 4, baked)', int(c['mode']) == 4)
    frames, ph = orbits.phase_curve(sc)
    info = transport.song(sc)
    drops = [s for s in info.get('sections', []) if s.get('drop_start')]
    ok = []
    for s in drops:
        f = transport.frame_at(sc, s['start']) - transport.start_frame(sc)
        v = float(np.interp(f, np.arange(len(ph)), ph))
        ok.append(round(v, 3))
    check('... head-on when each drop hits (a whole number of turns)', all(abs(v - round(v)) < 0.03 for v in ok), ok)
    # show the Camera panel's orbit presets in the music tab
    a = props_area()
    if a is not None:
        try:
            a.spaces.active.context = 'SCENE'
        except Exception:
            pass
    nudge()


def s_orbit_shot():
    shot('v7_08_orbit_auto')
    sc = bpy.context.scene
    sc.mixxer_orbit.preset = 'L8'


def s_orbit_l8():
    from mixxer import orbits
    c = orbits.ctrl()
    check('360° in 8 bars: a full steady turn', int(c['mode']) == 0 and float(c['orbit_range']) == 360.0 and
          float(c['bars_per_orbit']) == 8.0)
    bpy.context.scene.mixxer_orbit.preset = 'LOOK'


SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="200" height="100" viewBox="0 0 200 100">
<path d="M10 90 L50 10 L90 90 Z M35 70 L50 40 L65 70 Z" fill="#000"/>
<circle cx="150" cy="50" r="40" fill="#000"/>
</svg>"""


def s_svg():
    from mixxer.viz import layers
    sc = bpy.context.scene
    lay = bpy.data.objects.get(S['data'].get('logo') or '')
    p = os.path.join(OUT, 'test_logo.svg')
    open(p, 'w').write(SVG)
    if lay is not None:
        sc.mixxer.active_layer = layers.layer_objects().index(lay)
    with bpy.context.temp_override(**ctx()):
        r = bpy.ops.mixxer.logo_svg(filepath=p)
    cu = layers.get_input(layers.viz_mod(lay), 'Curve') if lay is not None else None
    check('Import SVG Logo in the app: the logo layer follows the SVG\'s outlines', r == {'FINISHED'} and
          cu is not None and len(cu.data.splines) >= 3, r, cu.name if cu else None)
    py = bpy.data.objects.get(S['data'].get('pyro') or '')
    if py is not None:              # the panels now draw the pyro's knobs (Glow & Colour: fire, smoke, CO2)
        sc.mixxer.active_layer = layers.layer_objects().index(py)
    nudge()


def s_import_song_browser():
    with bpy.context.temp_override(**ctx()):
        r = bpy.ops.mixxer.import_stems('INVOKE_DEFAULT')
    log('import stems browser', r)
    S['data']['browser'] = r


def s_browser_shot():
    w = bpy.context.window_manager.windows[-1]
    shot('v7_09_import_stems_browser', w=w)
    check('Import Stems opens the file browser (select several files)', 'RUNNING_MODAL' in S['data'].get('browser', ()))
    try:
        w.event_simulate('ESC', 'PRESS', x=60, y=60)
        w.event_simulate('ESC', 'RELEASE', x=60, y=60)
    except Exception as e:
        log('esc', repr(e))


def s_end():
    log('RESULT pass %d fail %d' % (S['pass'], S['fail']))
    json.dump({'pass': S['pass'], 'fail': S['fail']}, open(os.path.join(OUT, 'result.json'), 'w'))
    LOG.close()
    with bpy.context.temp_override(**ctx()):
        bpy.ops.wm.quit_blender()


STEPS = [(s_start, 2.0), (s_panel_buttons, 0.2), (s_stems_dialog, 1.0), (s_stems_dialog_shot, 2.0),
         (s_wait_import, 2.0), (s_import_check, 2.5), (s_imported_shot, 0.5), (s_logo, 2.5), (s_logo_shot, 2.0),
         (s_logo_spikes_shot, 0.5), (s_pyro, 2.5), (s_pyro_shot, 2.0), (s_pyro_smoke_shot, 0.5), (s_orbit, 2.5),
         (s_orbit_shot, 1.0), (s_orbit_l8, 0.5), (s_svg, 1.0), (s_import_song_browser, 2.0), (s_browser_shot, 1.0), (s_end, 1.0)]


def tick():
    if time.time() - S['t0'] > 900:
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
