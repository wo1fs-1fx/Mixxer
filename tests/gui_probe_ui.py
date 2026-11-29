"""GUI probe (run inside Mixxer.app): a music-icon tab drawn in the Properties navigation bar, and a custom node
tree type acting as a 2D 'Audio Scope' editor. Logs to MX_TEST_OUT/probe_log.txt, takes screenshots, quits."""
import os, re, time, traceback
import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_probe'))
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'probe_log.txt'), 'w')
S = {'t0': time.time(), 'step': 0, 'nav_err': None, 'tabs': None}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()


def win():
    return bpy.context.window_manager.windows[0]


def shot(name):
    w = win()
    area = next((a for a in w.screen.areas if a.type == 'VIEW_3D'), w.screen.areas[0])
    reg = next(r for r in area.regions if r.type == 'WINDOW')
    try:
        with bpy.context.temp_override(window=w, screen=w.screen, area=area, region=reg):
            bpy.ops.screen.screenshot(filepath=os.path.join(OUT, name + '.png'))
        log('shot', name)
    except Exception as e:
        log('shot failed', e)


def available_tabs(view):
    try:
        view.context = '__mixxer_probe__'
    except TypeError as e:
        m = re.search(r'not found in \(([^)]*)\)', str(e))
        if m:
            return [x.strip().strip("'") for x in m.group(1).split(',') if x.strip()]
    return None


_orig = bpy.types.PROPERTIES_PT_navigation_bar.draw


def nav_draw(self, context):
    layout = self.layout
    view = context.space_data
    try:
        tabs = available_tabs(view)
        S['tabs'] = tabs
        layout.scale_x = 1.4
        layout.scale_y = 1.4
        col = layout.column(align=True)
        if 'SCENE' in (tabs or []):
            col.prop_enum(view, 'context', 'SCENE', text='', icon='SOUND')
        col.separator()
        icons = {i.identifier: i.icon for i in view.bl_rna.properties['context'].enum_items}
        for t in tabs or []:
            if t == 'SCENE':
                continue
            col.prop_enum(view, 'context', t, text='', icon=icons.get(t, 'NONE'))
    except Exception as e:
        S['nav_err'] = repr(e)
        _orig(self, context)


bpy.types.PROPERTIES_PT_navigation_bar.draw = nav_draw


class MXPROBE_PT_test(bpy.types.Panel):
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = 'scene'
    bl_label = 'Mixxer Probe Panel'
    bl_order = 0

    def draw_header(self, context):
        self.layout.label(icon='SOUND')

    def draw(self, context):
        self.layout.label(text='Hello from the Mixxer tab', icon='SOUND')


bpy.utils.register_class(MXPROBE_PT_test)


class MixxerProbeTree(bpy.types.NodeTree):
    bl_idname = 'MixxerProbeTree'
    bl_label = 'Audio Scope'
    bl_icon = 'SOUND'


bpy.utils.register_class(MixxerProbeTree)


def scope_draw():
    sp = bpy.context.space_data
    if getattr(sp, 'tree_type', '') != 'MixxerProbeTree':
        return
    import gpu, blf, math
    from gpu_extras.batch import batch_for_shader
    r = bpy.context.region
    sh = gpu.shader.from_builtin('UNIFORM_COLOR')
    v = [(0, 0), (r.width, 0), (r.width, r.height), (0, r.height)]
    b = batch_for_shader(sh, 'TRIS', {'pos': v}, indices=[(0, 1, 2), (0, 2, 3)])
    sh.bind()
    sh.uniform_float('color', (0.05, 0.05, 0.06, 1.0))
    b.draw(sh)
    f = bpy.context.scene.frame_current
    pts = [(x, r.height / 2 + 0.3 * r.height * math.sin(x / 40.0 + f * 0.2)) for x in range(0, r.width, 3)]
    sh.uniform_float('color', (1.0, 0.2, 0.08, 1.0))
    batch_for_shader(sh, 'LINE_STRIP', {'pos': pts}).draw(sh)
    blf.size(0, 30)
    blf.position(0, 20, r.height - 50, 0)
    blf.color(0, 1, 1, 1, 1)
    blf.draw(0, 'AUDIO SCOPE PROBE  frame %d' % f)
    S['scope_draws'] = S.get('scope_draws', 0) + 1


H = bpy.types.SpaceNodeEditor.draw_handler_add(scope_draw, (), 'WINDOW', 'POST_PIXEL')


def _redraw_scopes(scene, *a):
    for w in bpy.context.window_manager.windows:
        for ar in w.screen.areas:
            if ar.type == 'NODE_EDITOR':
                ar.tag_redraw()


bpy.app.handlers.frame_change_post.append(_redraw_scopes)


def finish(msg):
    log(msg)
    LOG.close()
    with bpy.context.temp_override(window=win()):
        bpy.ops.wm.quit_blender()


def tick():
    t = time.time() - S['t0']
    if t > 40:
        finish('timeout')
        return None
    s = S['step']
    try:
        if s == 0 and t > 3.0:
            w = win()
            log('areas', [(a.type, a.ui_type) for a in w.screen.areas])
            for a in w.screen.areas:
                if a.type == 'PROPERTIES':
                    a.spaces.active.context = 'SCENE'
            ol = next((a for a in w.screen.areas if a.type == 'OUTLINER'), None)
            if ol is not None:
                try:
                    ol.ui_type = 'MixxerProbeTree'
                    log('outliner -> ui_type', ol.type, ol.ui_type, ol.spaces.active.tree_type)
                    sp = ol.spaces.active
                    log('node tree', sp.node_tree, 'show_region_ui', sp.show_region_ui)
                except Exception as e:
                    log('ui_type set failed', repr(e))
            S['step'] = 1
            S['t1'] = time.time()
        elif s == 1 and time.time() - S['t1'] > 2.0:
            log('tabs seen in nav draw', S['tabs'], 'nav error', S['nav_err'])
            for a in win().screen.areas:
                if a.type == 'PROPERTIES':
                    log('props context', a.spaces.active.context)
            shot('probe_1')
            w = win()
            with bpy.context.temp_override(window=w, screen=w.screen):
                bpy.ops.screen.animation_play()
            S['step'] = 2
            S['t2'] = time.time()
            S['d0'] = S.get('scope_draws', 0)
        elif s == 2 and time.time() - S['t2'] > 2.0:
            log('scope draws during 2 s of playback', S.get('scope_draws', 0) - S['d0'])
            shot('probe_2_playing')
            w = win()
            with bpy.context.temp_override(window=w, screen=w.screen):
                bpy.ops.screen.animation_cancel(restore_frame=False)
            S['step'] = 3
        elif s == 3:
            finish('done')
            return None
    except Exception:
        log('ERROR', traceback.format_exc())
        S['step'] = 3
    return 0.3


bpy.app.timers.register(tick, first_interval=1.0)
