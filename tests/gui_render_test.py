"""GUI test 2 inside Mixxer.app: drop audio (one song or several stems), switch look, measure rendered-viewport
playback, render an 8-bar MP4 with audio through the Render panel's operator, then quit.
Env: MX_TEST_OUT, MX_TEST_FILES, MX_TEST_LOOK (default LINES; KEEP = the startup look), MX_TEST_RES (default 720p),
MX_TEST_QUALITY (default DRAFT)."""
import os, time
import bpy
OUT = os.environ.get('MX_TEST_OUT')
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'gui_log.txt'), 'w')
S = {'t0': time.time(), 'step': 0}
def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n'); LOG.flush()
def ctx():
    w = bpy.context.window_manager.windows[0]
    area = next((a for a in w.screen.areas if a.type == 'VIEW_3D'), w.screen.areas[0])
    region = next((r for r in area.regions if r.type == 'WINDOW'), area.regions[0])
    return {'window': w, 'screen': w.screen, 'area': area, 'region': region}
def shot(name):
    try:
        with bpy.context.temp_override(**ctx()):
            bpy.ops.screen.screenshot(filepath=os.path.join(OUT, name + '.png'))
    except Exception as e:
        log('shot failed', e)
def tick():
    sc = bpy.context.scene
    st = sc.mixxer
    t = time.time() - S['t0']
    s = S['step']
    try:
        if s == 0 and t > 4:
            d = os.path.dirname(FILES[0])
            with bpy.context.temp_override(**ctx()):
                r = bpy.ops.mixxer.import_audio('EXEC_DEFAULT', directory=d, files=[{'name': os.path.basename(f)} for f in FILES])
            log('import', r, st.status)
            S['step'] = 1
        elif s == 1 and not st.busy:
            log('loaded:', st.status, '| error:', st.error)
            log('roles:', sc.get('mixxer_roles'))
            look = os.environ.get('MX_TEST_LOOK', 'LINES')
            if look != 'KEEP':
                with bpy.context.temp_override(**ctx()):
                    bpy.ops.mixxer.apply_look(look=look)
            sp = ctx()['area'].spaces.active
            log('viewport shading', sp.shading.type, 'persp', sp.region_3d.view_perspective)
            S['step'] = 2; S['t2'] = time.time()
        elif s == 2 and time.time() - S['t2'] > 3:
            S['f0'] = sc.frame_current
            with bpy.context.temp_override(**ctx()):
                bpy.ops.screen.animation_play()
            S['step'] = 3; S['t3'] = time.time()
        elif s == 3 and time.time() - S['t3'] > 6:
            n = sc.frame_current - S['f0']
            log('rendered-viewport playback: %d frames in %.1f s (scene %d fps, sync %s)' % (
                n, time.time() - S['t3'], sc.render.fps, sc.sync_mode))
            shot('10_playing')
            with bpy.context.temp_override(**ctx()):
                bpy.ops.screen.animation_cancel(restore_frame=False)
            st.out_res = os.environ.get('MX_TEST_RES', '720p')
            st.out_quality = os.environ.get('MX_TEST_QUALITY', 'DRAFT')
            st.out_range = 'LOOP'
            st.out_dir = OUT
            with bpy.context.temp_override(**ctx()):
                r = bpy.ops.mixxer.render(mode='VIDEO')
            log('render started', r, st.status)
            S['step'] = 4; S['t4'] = time.time()
        elif s == 4:
            if not st.busy:
                log('render finished in %.1f s:' % (time.time() - S['t4']), st.status, '| error:', st.error,
                    '| file:', sc.get('mixxer_last_render'))
                shot('11_after_render')
                S['step'] = 5
        elif s == 5:
            LOG.close()
            with bpy.context.temp_override(**ctx()):
                bpy.ops.wm.quit_blender()
            return None
        if t > 400:
            log('timeout'); LOG.close()
            with bpy.context.temp_override(**ctx()):
                bpy.ops.wm.quit_blender()
            return None
    except Exception:
        import traceback
        log('ERROR', traceback.format_exc())
    return 0.5
bpy.app.timers.register(tick, first_interval=1.0)
