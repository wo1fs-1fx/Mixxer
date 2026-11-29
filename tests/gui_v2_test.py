"""GUI test for Mixxer v2, run inside Mixxer.app:  Mixxer --python gui_v2_test.py
env: MX_TEST_OUT (folder), MX_TEST_FILES (os.pathsep-separated audio files).

Startup (sidebar icon strip, Properties music tab, tab order) -> import a song -> sidebar sections and an audio
reaction -> Studio while playing in the drop -> every Audio Scope mode in the Tracks area -> zoom -> re-detect the
kick from the Studio -> a 2D view in its own window -> back to Mixxer. Window screenshots + gui_log.txt."""
import os
import time

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_v2'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'gui_log.txt'), 'w')
S = {'t0': time.time(), 'step': 'start', 'ts': time.time()}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXGUI', *a, flush=True)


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
        with bpy.context.temp_override(**ctx(w=w)):
            bpy.ops.screen.screenshot(filepath=os.path.join(OUT, name + '.png'))
        log('shot', name)
    except Exception as e:
        log('shot failed', name, repr(e))


def scope_areas(w=None):
    w = w or win()
    return [a for a in w.screen.areas if a.type == 'NODE_EDITOR' and
            getattr(a.spaces.active, 'tree_type', '') == 'MixxerScopeTree']


def go(step):
    S['step'] = step
    S['ts'] = time.time()


def since():
    return time.time() - S['ts']


def drop_frame():
    from mixxer import bake
    info = bake.song(bpy.context.scene) or {}
    fps = info.get('fps', 24)
    for s in info.get('sections', []):
        if s.get('label') == 'Drop':
            return bpy.context.scene.frame_start + int((s['start'] + 4.0) * fps)
    return bpy.context.scene.frame_start + int(60 * fps)


_TEST_PANELS = []


def add_test_panels():
    """The panels that start closed (their draw code never runs in a screenshot): register open copies at the top
    of the Properties editor's Mixxer tab, so their contents get drawn and any error shows in the log."""
    from mixxer import ui
    for i, key in enumerate(('song_options', 'light', 'post', 'camera', 'react', 'render')):
        spec = next(sp for sp in ui.SPECS if sp.key == key)
        cls = type('MXTEST_PT_%s' % key, (bpy.types.Panel,), {
            'bl_idname': 'MXTEST_PT_%s' % key, 'bl_label': 'TEST ' + spec.label, 'bl_space_type': 'PROPERTIES',
            'bl_region_type': 'WINDOW', 'bl_context': 'scene', 'bl_order': -20 + i,
            'draw': (lambda sp: (lambda self, context: sp.draw(self, context)))(spec)})
        bpy.utils.register_class(cls)
        _TEST_PANELS.append(cls)


def remove_test_panels():
    for c in _TEST_PANELS:
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
    _TEST_PANELS.clear()


def scroll(area_type, region_type, pages):
    w = win()
    a = next((x for x in w.screen.areas if x.type == area_type), None)
    if a is None:
        return
    r = next((x for x in a.regions if x.type == region_type), None)
    op = bpy.ops.view2d.scroll_down if pages > 0 else bpy.ops.view2d.scroll_up
    with bpy.context.temp_override(window=w, area=a, region=r):
        for _ in range(abs(pages)):
            op(deltax=0, deltay=0, page=True)


def quit_app():
    LOG.close()
    with bpy.context.temp_override(**ctx()):
        bpy.ops.wm.quit_blender()


def tick():
    sc = bpy.context.scene
    st = sc.mixxer
    step = S['step']
    try:
        if step == 'start' and since() > 4.0:
            w = win()
            log('workspace', w.workspace.name, 'workspaces', [x.name for x in bpy.data.workspaces])
            log('areas', [(a.type, a.ui_type, a.width, a.height) for a in w.screen.areas])
            for a in w.screen.areas:
                if a.type == 'PROPERTIES':
                    log('properties context', a.spaces.active.context)
            shot('01_startup')
            go('import')
        elif step == 'import':
            if FILES:
                with bpy.context.temp_override(**ctx()):
                    r = bpy.ops.mixxer.import_audio('EXEC_DEFAULT', filepath=FILES[0])
                log('import', r, st.status)
            go('wait_import')
        elif step == 'wait_import':
            if not st.busy and since() > 1.0:
                log('import finished', round(since(), 1), 's |', st.status, '| error', st.error)
                go('loaded')
        elif step == 'loaded' and since() > 3.0:
            sc.frame_set(drop_frame())
            shot('02_loaded_song')
            add_test_panels()
            go('panels')
        elif step == 'panels' and since() > 1.5:
            shot('02b_closed_panels_1')
            scroll('PROPERTIES', 'WINDOW', 1)
            go('panels2')
        elif step == 'panels2' and since() > 1.0:
            shot('02c_closed_panels_2')
            scroll('PROPERTIES', 'WINDOW', 1)
            go('panels3')
        elif step == 'panels3' and since() > 1.0:
            shot('02d_closed_panels_3')
            scroll('PROPERTIES', 'WINDOW', -3)
            remove_test_panels()
            bpy.context.window_manager.mixxer_ui.section = 'LAYERS'
            from mixxer.viz import layers
            o = layers.layer_objects()[0] if layers.layer_objects() else None
            if o is not None:
                with bpy.context.temp_override(**ctx()):
                    r = bpy.ops.mixxer.mod_add('EXEC_DEFAULT', target='mat:MX Glow', channel='kick')
                log('mod_add', r)
            go('layers')
        elif step == 'layers' and since() > 1.5:
            shot('03_sidebar_layers')
            scroll('VIEW_3D', 'UI', 1)
            go('layers2')
        elif step == 'layers2' and since() > 1.0:
            shot('03b_sidebar_layers_2')
            scroll('VIEW_3D', 'UI', 1)
            go('layers3')
        elif step == 'layers3' and since() > 1.0:
            shot('03c_sidebar_layers_3')
            scroll('VIEW_3D', 'UI', -3)
            bpy.context.window_manager.mixxer_ui.section = 'LOOK'
            go('look')
        elif step == 'look' and since() > 1.0:
            shot('04_sidebar_look')
            bpy.context.window_manager.mixxer_ui.section = 'SONG'
            with bpy.context.temp_override(**ctx()):
                r = bpy.ops.mixxer.open_studio()
            log('open_studio', r)
            go('studio')
        elif step == 'studio' and since() > 1.5:
            w = win()
            log('studio workspace', w.workspace.name, [(a.type, a.ui_type, a.width, a.height) for a in w.screen.areas])
            log('scope trees', [(a.spaces.active.node_tree.name if a.spaces.active.node_tree else None,
                                 a.spaces.active.node_tree.mx_mode if a.spaces.active.node_tree else None)
                                for a in scope_areas()])
            sc.frame_set(drop_frame())
            with bpy.context.temp_override(**ctx('NODE_EDITOR')):
                bpy.ops.screen.animation_play()
            go('studio_play')
        elif step == 'studio_play' and since() > 3.0:
            shot('05_studio_playing')
            log('frame while playing', sc.frame_current)
            scroll('PROPERTIES', 'WINDOW', 1)
            go('studio_props')
        elif step == 'studio_props' and since() > 1.0:
            shot('05b_studio_properties')
            scroll('PROPERTIES', 'WINDOW', 1)
            go('studio_props2')
        elif step == 'studio_props2' and since() > 1.0:
            shot('05c_studio_properties')
            scroll('PROPERTIES', 'WINDOW', -3)
            with bpy.context.temp_override(**ctx('NODE_EDITOR')):
                bpy.ops.screen.animation_cancel(restore_frame=False)
            S['modes'] = ['MIXER', 'SPECTRUM', 'SPECTROGRAM', 'SCOPE', 'LCD', 'OVERVIEW', 'TRACKS']
            go('modes')
        elif step == 'modes' and since() > 0.8:
            tracks = max(scope_areas(), key=lambda a: a.width * a.height)
            t = tracks.spaces.active.node_tree
            if S.get('mode_shot'):
                shot('06_mode_%s' % S['mode_shot'])
            if S['modes']:
                m = S['modes'].pop(0)
                t.mx_mode = m
                S['mode_shot'] = m
                sc.frame_set(sc.frame_current + 3)
                go('modes')
            else:
                S['mode_shot'] = None
                for d in (-1, -1, 1):
                    with bpy.context.temp_override(window=win(), area=tracks,
                                                   region=next(r for r in tracks.regions if r.type == 'WINDOW')):
                        r = bpy.ops.mixxer.scope_zoom(delta=d)
                    log('zoom', d, r, t.mx_zoom)
                ss = sc.mixxer_studio
                ss.channel = 'kick'
                log('detect spec', ss.channel, ss.source, ss.low, ss.high, ss.sensitivity, ss.method)
                ss.sensitivity = min(1.0, ss.sensitivity + 0.25)
                with bpy.context.temp_override(**ctx('PROPERTIES')):
                    r = bpy.ops.mixxer.redetect()
                log('redetect', r, st.status)
                go('redetect')
        elif step == 'redetect':
            if not st.busy and since() > 0.5:
                log('redetect done', round(since(), 1), 's |', st.status)
                shot('07_after_redetect')
                from mixxer import studio
                log('tuned after redetect', 'kick' in studio.overrides(sc))
                with bpy.context.temp_override(**ctx('PROPERTIES')):
                    r = bpy.ops.mixxer.detect_reset()
                log('detect_reset', r)
                go('reset')
        elif step == 'reset':
            if not st.busy and since() > 0.5:
                from mixxer import studio
                log('reset done |', st.status, '| tuned', 'kick' in studio.overrides(sc), '| hits',
                    studio.song(sc).get('channels', {}).get('kick', {}).get('hits'))
                before = {x.as_pointer() for x in bpy.context.window_manager.windows}
                with bpy.context.temp_override(**ctx('NODE_EDITOR')):
                    r = bpy.ops.mixxer.scope_window(mode='SPECTROGRAM')
                new = [x for x in bpy.context.window_manager.windows if x.as_pointer() not in before]
                log('scope_window', r, 'new windows', len(new),
                    [(a.type, a.ui_type) for a in new[0].screen.areas] if new else None)
                S['new_win'] = new[0].as_pointer() if new else None
                go('window')
        elif step == 'window' and since() > 1.5:
            nw = next((x for x in bpy.context.window_manager.windows if x.as_pointer() == S.get('new_win')), None)
            if nw is not None:
                shot('08_scope_window', w=nw)
                try:
                    with bpy.context.temp_override(window=nw):
                        bpy.ops.wm.window_close()
                    log('closed scope window')
                except Exception as e:
                    log('window close failed', repr(e))
            with bpy.context.temp_override(**ctx('NODE_EDITOR')):
                r = bpy.ops.mixxer.open_studio(back=True)
            log('back', r)
            go('back')
        elif step == 'back' and since() > 1.5:
            log('workspace now', win().workspace.name)
            shot('09_back_to_mixxer')
            log('done', round(time.time() - S['t0'], 1))
            quit_app()
            return None
        if time.time() - S['t0'] > 420:
            log('TIMEOUT at', step)
            quit_app()
            return None
    except Exception:
        import traceback
        log('ERROR at', step, traceback.format_exc())
        go('back')
    return 0.25


bpy.app.timers.register(tick, first_interval=1.0)
