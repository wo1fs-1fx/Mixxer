"""A tour of Mixxer's interface in pictures (a probe, not a test), for looking at what is on screen: v55's clean-up.

    Mixxer --enable-event-simulate --python gui_tour.py
    env: MX_TEST_OUT (folder), MX_TEST_FILES (a song), MX_TEST_CACHE (its song folder's parent),
         MX_TOUR_TAG (a prefix for the pictures' names: 'before', 'after'), MX_TOUR_PRESET (the preset put on),
         MX_FAV_FILE, MX_TEMPOCHECK_DIR (test copies: never the user's)

The song comes in (from its cache), a preset goes on, and then the window is photographed: the whole window; the
Properties editor's Mixxer tab as it opens, a page at a time to its end; the same with every panel opened (the panels
registered again under other names with nothing closed, so their saved states don't hide them); the Studio workspace
the same way; and the Mixxer menu. tour.json lists the pictures and, for each panel, whether it showed. Never saves the
file."""
import json
import os
import time
import traceback

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_tour'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
CACHE = os.environ.get('MX_TEST_CACHE', '')
TAG = os.environ.get('MX_TOUR_TAG', 'tour')
PRESET = os.environ.get('MX_TOUR_PRESET', 'MD_ROLLINGHUD')
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'tour_log.txt'), 'w')
S = {'t0': time.time(), 'shots': [], 'info': {}}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXTOUR', *a, flush=True)


def win():
    return bpy.context.window_manager.windows[0]


def area(t):
    return next((a for a in win().screen.areas if a.type == t), None)


def region(a):
    return next((r for r in a.regions if r.type == 'WINDOW'), a.regions[0])


def over(t='VIEW_3D'):
    a = area(t) or max(win().screen.areas, key=lambda x: x.width * x.height)
    return {'window': win(), 'screen': win().screen, 'area': a, 'region': region(a)}


def redraw():
    for a in win().screen.areas:
        a.tag_redraw()
    try:
        with bpy.context.temp_override(**over()):
            bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=2)
    except Exception as e:
        log('redraw', repr(e))


def shot(name, t=None):
    """The whole window, or (t) one area of it."""
    p = os.path.join(OUT, '%s_%s.png' % (TAG, name))
    try:
        redraw()
        if t and area(t) is not None:
            with bpy.context.temp_override(**over(t)):
                bpy.ops.screen.screenshot_area(filepath=p)
        else:
            with bpy.context.temp_override(**over()):
                bpy.ops.screen.screenshot(filepath=p)
        S['shots'].append(os.path.basename(p))
        log('shot', os.path.basename(p))
    except Exception as e:
        log('shot failed', name, repr(e))


def view_y(t='PROPERTIES'):
    a = area(t)
    try:
        return round(region(a).view2d.region_to_view(0, 0)[1], 1)
    except Exception:
        return None


def scroll(t='PROPERTIES', up=False, pages=1):
    a = area(t)
    with bpy.context.temp_override(window=win(), screen=win().screen, area=a, region=region(a)):
        for _ in range(pages):
            try:
                (bpy.ops.view2d.scroll_up if up else bpy.ops.view2d.scroll_down)(page=True)
            except Exception as e:
                log('scroll', repr(e))
                return


def pages(prefix, most=40):
    """Photograph the Properties editor from its top a page at a time, to its end."""
    scroll(up=True, pages=60)
    yield 0.4
    n = 0
    while n < most:
        shot('%s_%02d' % (prefix, n), 'PROPERTIES')
        n += 1
        y0 = view_y()
        scroll()
        yield 0.35
        if y0 is not None and view_y() == y0:
            break
    S['info'][prefix + '_pages'] = n
    scroll(up=True, pages=60)


def shown():
    """Which of Mixxer's panels the Properties editor shows now (their poll)."""
    from mixxer import ui
    out = {}
    with bpy.context.temp_override(**over('PROPERTIES')):
        for sp in ui.SPECS:
            cls = getattr(bpy.types, ui._pid('PROPS', sp.key), None)
            try:
                out[sp.key] = bool(cls is not None and cls.poll(bpy.context))
            except Exception as e:
                out[sp.key] = repr(e)
    return out


def open_all(on=True):
    """Every panel open: Mixxer's panels registered again under other names, none closed (on); back again (off)."""
    from mixxer import ui
    if on:
        S['clones'] = []
        for cls in ui.PANELS:
            try:
                bpy.utils.unregister_class(cls)
            except Exception as e:
                log('unregister', cls.__name__, repr(e))
        for i, sp in enumerate(ui.SPECS):
            attrs = {'bl_idname': 'MIXXER_PT_tour_%s' % sp.key, 'bl_label': sp.label, 'bl_order': i + 1,
                     'mx_spec': sp, 'mx_space': 'PROPS', 'bl_options': set(), 'bl_space_type': 'PROPERTIES',
                     'bl_region_type': 'WINDOW', 'bl_context': 'scene'}
            if sp.parent:
                attrs['bl_parent_id'] = 'MIXXER_PT_tour_%s' % sp.parent
            c = type(attrs['bl_idname'], (ui._Base, bpy.types.Panel), attrs)
            bpy.utils.register_class(c)
            S['clones'].append(c)
    else:
        for c in reversed(S.get('clones', [])):
            try:
                bpy.utils.unregister_class(c)
            except Exception:
                pass
        for cls in ui.PANELS:
            try:
                bpy.utils.register_class(cls)
            except Exception as e:
                log('register', cls.__name__, repr(e))


def steps():
    yield 4.0
    sc = bpy.context.scene
    log('window', win().width, win().height, [(a.type, a.width, a.height) for a in win().screen.areas])
    if CACHE:
        os.makedirs(CACHE, exist_ok=True)
        sc.mixxer.cache_dir = CACHE
    shot('empty_win')
    with bpy.context.temp_override(**over()):
        r = bpy.ops.mixxer.import_audio('EXEC_DEFAULT', filepath=FILES[0])
    log('import', r)
    yield 2.0
    while bpy.context.scene.mixxer.busy and time.time() - S['t0'] < 900:
        yield 1.0
    sc = bpy.context.scene
    sc.audio_volume = 0.0
    log('imported in %.0f s |' % (time.time() - S['t0']), sc.mixxer.status)
    yield 1.0
    shot('song_win')
    with bpy.context.temp_override(**over()):
        r = bpy.ops.mixxer.apply_preset('INVOKE_DEFAULT', True, key=PRESET)
    log('preset', PRESET, r)
    yield 3.0
    sc = bpy.context.scene
    sc.frame_set(sc.frame_start + 24 * 20)
    yield 1.0
    shot('main_win')
    S['info']['main_shown'] = shown()
    S['info']['workspace'] = win().workspace.name
    yield from pages('main_default')
    open_all(True)
    yield 1.5
    yield from pages('main_open', most=80)
    open_all(False)
    yield 1.0
    # ---- the Mixxer menu
    try:
        with bpy.context.temp_override(**over()):
            bpy.ops.wm.call_menu(name='MIXXER_MT_menu')
        yield 0.8
        shot('menu_win')
        a = area('VIEW_3D')
        x, y = a.x + a.width // 2, a.y + a.height // 2
        for v in ('PRESS', 'RELEASE'):
            win().event_simulate('ESC', v, x=x, y=y)
        yield 0.5
    except Exception as e:
        log('menu', repr(e))
    # ---- the Studio
    try:
        with bpy.context.temp_override(**over()):
            r = bpy.ops.mixxer.open_studio()
        log('studio', r)
        yield 3.0
        S['info']['studio_workspace'] = win().workspace.name
        shot('studio_win')
        if area('PROPERTIES') is not None:
            S['info']['studio_shown'] = shown()
            yield from pages('studio_default')
            open_all(True)
            yield 1.5
            yield from pages('studio_open', most=40)
            open_all(False)
            yield 1.0
        with bpy.context.temp_override(**over()):
            bpy.ops.mixxer.open_studio(back=True)
        yield 2.0
    except Exception:
        log('studio', traceback.format_exc())
    yield 0.5


def finish():
    S['info']['shots'] = S['shots']
    S['info']['secs'] = round(time.time() - S['t0'], 1)
    json.dump(S['info'], open(os.path.join(OUT, '%s_tour.json' % TAG), 'w'), indent=1)
    log('DONE', len(S['shots']), 'pictures in %.0f s' % (time.time() - S['t0']))
    LOG.close()
    with bpy.context.temp_override(**over()):
        bpy.ops.wm.quit_blender()


GEN = steps()


def tick():
    if time.time() - S['t0'] > 1500:
        log('TIMEOUT')
        finish()
        return None
    try:
        return next(GEN)
    except StopIteration:
        finish()
        return None
    except Exception:
        log('ERROR', traceback.format_exc())
        try:
            finish()
        except Exception:
            pass
        return None


bpy.app.timers.register(tick, first_interval=1.0)
