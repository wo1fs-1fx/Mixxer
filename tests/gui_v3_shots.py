"""Screenshots of Mixxer v3 for the README and the user: run inside Mixxer.app (Mixxer --python gui_v3_shots.py).
env: MX_TEST_OUT (folder), MX_TEST_FILES (audio file). The Properties music tab (Track: tempo, meter, click, display;
Looks with My Looks; environments), a few looks in new environments, the Studio while playing."""
import os
import time
import traceback

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_v3_shots'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'shots_log.txt'), 'w')
S = {'t0': time.time(), 'i': 0, 'ts': time.time(), 'wait': 0.0}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXSHOT', *a, flush=True)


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
            bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=1)     # draw the window now
            bpy.ops.screen.screenshot(filepath=os.path.join(OUT, name + '.png'))
        log('shot', name)
    except Exception as e:
        log('shot failed', name, repr(e))


def scroll(pages):
    c = ctx('PROPERTIES')
    op = bpy.ops.view2d.scroll_down if pages > 0 else bpy.ops.view2d.scroll_up
    with bpy.context.temp_override(**c):
        for _ in range(abs(pages)):
            op(deltax=0, deltay=0, page=True)


def drop_frame(extra=4.0):
    from mixxer import bake
    info = bake.song(bpy.context.scene) or {}
    fps = info.get('fps', 24)
    for s in info.get('sections', []):
        if s.get('label') == 'Drop':
            return bpy.context.scene.frame_start + int((s['start'] + extra) * fps)
    return bpy.context.scene.frame_start + int(60 * fps)


def s_start():
    log('workspace', win().workspace.name, [(a.type, a.width) for a in win().screen.areas])


def s_import():
    with bpy.context.temp_override(**ctx()):
        log('import', bpy.ops.mixxer.import_audio('EXEC_DEFAULT', filepath=FILES[0]))


def s_wait():
    st = bpy.context.scene.mixxer
    if st.busy and time.time() - S['ts'] < 600:
        return 1.0
    log('loaded', st.status[:120])
    from mixxer import presets
    presets.PRESET_DIR = os.path.join(OUT, 'presets')       # keep the user's own My Looks folder untouched
    sc = bpy.context.scene
    sc.frame_set(drop_frame())
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.apply_look(look='RIBBONS')
    presets.save(sc, 'Red Ribbons Drop')
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.apply_look(look='PLANET')
        bpy.ops.mixxer.apply_env(env='MONOLITH')
    presets.save(sc, 'Planet Monoliths')
    sc.frame_set(drop_frame())
    return None


_TOP = []


def top_panels(keys):
    """Copies of some Mixxer panels at the top of the Properties music tab, so one screenshot shows them."""
    from mixxer import ui
    for c in _TOP:
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
    _TOP.clear()
    for i, key in enumerate(keys):
        spec = next(sp for sp in ui.SPECS if sp.key == key)
        cls = type('MXSHOT_PT_%s' % key, (bpy.types.Panel,), {
            'bl_idname': 'MXSHOT_PT_%s' % key, 'bl_label': spec.label, 'bl_space_type': 'PROPERTIES',
            'bl_region_type': 'WINDOW', 'bl_context': 'scene', 'bl_order': -40 + i,
            'draw': (lambda sp: (lambda self, context: sp.draw(self, context)))(spec)})
        bpy.utils.register_class(cls)
        _TOP.append(cls)
    for a in win().screen.areas:
        a.tag_redraw()


def s_props_top():
    shot('A1_properties_track')
    top_panels(['track_tempo', 'track_meter', 'track_click', 'track_display'])


def s_props_2():
    shot('A2_properties_tempo_meter_click_display')
    top_panels(['look', 'env'])


def s_props_3():
    shot('A3_properties_looks_envs')
    top_panels([])


def s_props_4():
    pass


def _look_env(look, env):
    with bpy.context.temp_override(**ctx()):
        if look:
            bpy.ops.mixxer.apply_look(look=look)
        if env:
            bpy.ops.mixxer.apply_env(env=env)
    bpy.context.scene.frame_set(drop_frame())


def s_v1():
    _look_env('SPEC_TUNNEL', 'VOID')


def s_v1s():
    shot('B1_spectrum_tunnel')
    _look_env('PLANET', 'CRYPT')


def s_v2s():
    shot('B2_planet_crypt')
    _look_env('RIBBONS', 'FRACTAL')


def s_v3s():
    shot('B3_ribbons_fractal')
    _look_env('CROSS', 'TRANSPARENT')


def s_v4s():
    shot('B4_crossfire_transparent')
    _look_env('RIBBONS', 'BLOCKS')


def s_v5s():
    shot('B5_ribbons_blocks')
    _look_env('RIBBONS', 'VOID')
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.open_studio()


def s_studio():
    sc = bpy.context.scene
    sc.frame_set(drop_frame(2.0))
    with bpy.context.temp_override(**ctx('NODE_EDITOR')):
        bpy.ops.screen.animation_play()


def s_studio_shot():
    shot('C1_studio_playing')
    with bpy.context.temp_override(**ctx('NODE_EDITOR')):
        bpy.ops.screen.animation_cancel(restore_frame=False)


def s_end():
    LOG.close()
    with bpy.context.temp_override(**ctx()):
        bpy.ops.wm.quit_blender()


STEPS = [(s_start, 3.0), (s_import, 1.0), (s_wait, 3.0), (s_props_top, 1.0), (s_props_2, 1.0), (s_props_3, 1.0),
         (s_props_4, 1.0), (s_v1, 3.0), (s_v1s, 4.0), (s_v2s, 4.0), (s_v3s, 4.0), (s_v4s, 4.0), (s_v5s, 3.0),
         (s_studio, 3.5), (s_studio_shot, 1.0), (s_end, 1.0)]


def tick():
    if time.time() - S['t0'] > 600:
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
        log('ERROR in', fn.__name__, traceback.format_exc())
        r = None
    if isinstance(r, (int, float)):
        S['ts'], S['wait'] = time.time(), float(r)
        return 0.1
    S['i'] += 1
    S['ts'], S['wait'] = time.time(), wait
    return 0.1


bpy.app.timers.register(tick, first_interval=1.0, persistent=True)
