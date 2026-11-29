"""GUI smoke test, run inside Mixxer.app:  open -n Mixxer.app --args --python gui_drop_test.py
(env MX_TEST_OUT, MX_TEST_FILES (os.pathsep-separated)). Simulates a drop through the real operator, waits for the
job, takes window screenshots and quits."""
import os, time, json
import bpy
OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_test'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'gui_log.txt'), 'w')
state = {'t0': time.time(), 'step': 0, 'shots': 0}
def layer_zmax():
    import numpy as np
    from mixxer.viz import layers
    objs = layers.layer_objects()
    if not objs:
        return None
    dg = bpy.context.evaluated_depsgraph_get()
    eo = objs[0].evaluated_get(dg)
    me = eo.to_mesh()
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', co)
    eo.to_mesh_clear()
    return round(float(co.reshape(-1, 3)[:, 2].max()), 3) if len(co) else None
def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n'); LOG.flush()
def win_ctx():
    w = bpy.context.window_manager.windows[0]
    area = next((a for a in w.screen.areas if a.type == 'VIEW_3D'), w.screen.areas[0])
    region = next((r for r in area.regions if r.type == 'WINDOW'), area.regions[0])
    return {'window': w, 'screen': w.screen, 'area': area, 'region': region}
def shot(name):
    try:
        with bpy.context.temp_override(**win_ctx()):
            bpy.ops.screen.screenshot(filepath=os.path.join(OUT, name + '.png'))
        log('shot', name)
    except Exception as e:
        log('shot failed', name, repr(e))
def tick():
    st = bpy.context.scene.mixxer
    t = time.time() - state['t0']
    s = state['step']
    try:
        if s == 0 and t > 4.0:
            log('ui ready', t, 'template', bpy.context.preferences.app_template, 'scene', bpy.context.scene.name,
                'workspace', bpy.context.window.workspace.name if bpy.context.window else None)
            for a in bpy.context.window_manager.windows[0].screen.areas:
                if a.type == 'VIEW_3D':
                    for r in a.regions:
                        if r.type == 'UI':
                            log('sidebar category', r.active_panel_category)
            shot('01_startup')
            state['step'] = 1
        elif s == 1:
            if FILES:
                with bpy.context.temp_override(**win_ctx()):
                    if len(FILES) == 1:
                        r = bpy.ops.mixxer.import_audio('EXEC_DEFAULT', filepath=FILES[0])
                    else:
                        d = os.path.dirname(FILES[0])
                        r = bpy.ops.mixxer.import_audio('EXEC_DEFAULT', directory=d,
                                                        files=[{'name': os.path.basename(f)} for f in FILES])
                log('import', r, st.status)
            state['step'] = 2
            state['t_drop'] = time.time()
        elif s == 2:
            if st.busy and state['shots'] == 0 and st.progress > 0.2:
                shot('02_progress')
                state['shots'] = 1
            if not st.busy:
                log('job finished', round(time.time() - state['t_drop'], 1), 's | status:', st.status, '| error:', st.error)
                state['step'] = 3
                state['t3'] = time.time()
        elif s == 3 and time.time() - state['t3'] > 3.0:
            shot('03_loaded')
            log('layer z max after load', layer_zmax())
            with bpy.context.temp_override(**win_ctx()):
                bpy.ops.screen.animation_play()
            state['step'] = 4
            state['t4'] = time.time()
        elif s == 4 and time.time() - state['t4'] > 4.0:
            shot('04_playing')
            log('frame after 4 s of play', bpy.context.scene.frame_current)
            with bpy.context.temp_override(**win_ctx()):
                bpy.ops.screen.animation_cancel(restore_frame=False)
            state['step'] = 5
        elif s == 5:
            # a slider edit that bypasses Mixxer's own setters (like a drag in the sidebar): the watcher must
            # notice it and re-evaluate the layer
            from mixxer.viz import layers
            o = layers.layer_objects()[0]
            m = layers.viz_mod(o)
            state['z_before'] = layer_zmax()
            layers.input_slot(m, 'Amplitude').value = layers.get_input(m, 'Amplitude') * 2.5
            state['t6'] = time.time()
            state['step'] = 6
        elif s == 6 and time.time() - state['t6'] > 1.0:
            z = layer_zmax()
            log('slider test: z max before', state['z_before'], 'after raw edit + 1 s', z,
                'WATCHER_OK' if (z or 0) > 1.5 * (state['z_before'] or 1e9) else 'WATCHER_FAILED')
            shot('05_after_slider')
            state['step'] = 7
        elif s == 7:
            log('done', round(t, 1))
            LOG.close()
            with bpy.context.temp_override(**win_ctx()):
                bpy.ops.wm.quit_blender()
            return None
        if t > 240:
            log('timeout'); LOG.close()
            with bpy.context.temp_override(**win_ctx()):
                bpy.ops.wm.quit_blender()
            return None
    except Exception as e:
        import traceback
        log('ERROR', traceback.format_exc())
    return 0.5
bpy.app.timers.register(tick, first_interval=1.0)
