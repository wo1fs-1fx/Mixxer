"""Preset Settings in pictures, one preset after another (a probe, not a test; v55's report).

    Mixxer --enable-event-simulate --python gui_tour_presets.py
    env: MX_TEST_OUT (folder), MX_TEST_FILES (a song), MX_TEST_CACHE (its song folder's parent),
         MX_TOUR_TAG (a prefix for the pictures' names), MX_TOUR_PRESETS (keys, comma separated),
         MX_FAV_FILE, MX_TEMPOCHECK_DIR (test copies: never the user's)

The song comes in (from its cache); the Mixxer tab is left with Preset Settings alone (the other panels unregistered
for the tour), so its pages start at its top. For each preset: put on, the Properties editor photographed a page at a
time as it opens (<TAG>_<KEY>_NN.png: Colour and Effects open, Shape & Motion and the folds closed), then again with
every section open (<TAG>_<KEY>_open_NN.png: the sections drawn under other names, none closed). presets.json lists
the pictures. Never saves the file."""
import json
import os
import time
import traceback

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_tour_presets'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
CACHE = os.environ.get('MX_TEST_CACHE', '')
TAG = os.environ.get('MX_TOUR_TAG', 'ps')
KEYS = [k for k in os.environ.get('MX_TOUR_PRESETS', 'MD_ROLLINGHUD,DK_THROAT,BN_LAYERS,DK_RINGRUSH').split(',') if k]
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'tour_presets_log.txt'), 'w')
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


def shot(name, t='PROPERTIES'):
    p = os.path.join(OUT, '%s_%s.png' % (TAG, name))
    try:
        redraw()
        with bpy.context.temp_override(**over(t)):
            bpy.ops.screen.screenshot_area(filepath=p)
        S['shots'].append(os.path.basename(p))
        log('shot', os.path.basename(p))
    except Exception as e:
        log('shot failed', name, repr(e))


def view_y(t='PROPERTIES'):
    try:
        return round(region(area(t)).view2d.region_to_view(0, 0)[1], 1)
    except Exception:
        return None


def scroll(up=False, pages=1):
    a = area('PROPERTIES')
    with bpy.context.temp_override(window=win(), screen=win().screen, area=a, region=region(a)):
        for _ in range(pages):
            try:
                (bpy.ops.view2d.scroll_up if up else bpy.ops.view2d.scroll_down)(page=True)
            except Exception as e:
                log('scroll', repr(e))
                return


def pages(prefix, most=6):
    scroll(up=True, pages=40)
    yield 0.4
    n = 0
    while n < most:
        shot('%s_%02d' % (prefix, n))
        n += 1
        y0 = view_y()
        scroll()
        yield 0.35
        if y0 is not None and view_y() == y0:
            break
    S['info'][prefix + '_pages'] = n
    scroll(up=True, pages=40)


def only_settings():
    """The Mixxer tab with Preset Settings alone, open."""
    from mixxer import ui
    for cls in ui.PANELS:
        try:
            bpy.utils.unregister_class(cls)
        except Exception as e:
            log('unregister', cls.__name__, repr(e))
    sp = next(s for s in ui.SPECS if s.key == 'preset_adjust')
    attrs = {'bl_idname': 'MIXXER_PT_tour_settings', 'bl_label': sp.label, 'mx_spec': sp, 'mx_space': 'PROPS',
             'bl_options': set(), 'bl_space_type': 'PROPERTIES', 'bl_region_type': 'WINDOW', 'bl_context': 'scene'}
    bpy.utils.register_class(type(attrs['bl_idname'], (ui._Base, bpy.types.Panel), attrs))


def all_open(on):
    """Every section of Preset Settings open: drawn under names no file has seen, none closed (on); back (off)."""
    from mixxer import adjust
    if on:
        S['orig'] = (adjust._section, adjust.fold)

        def section(L, key, title, closed=False):
            hdr, body = L.panel('MIXXER_tour_' + ''.join(ch if ch.isalnum() else '_' for ch in key),
                                default_closed=False)
            hdr.label(text=title)
            return body

        def fold(body, key, held):
            if not held:
                return
            hdr, sub = body.panel('MIXXER_tour_quiet_' + key, default_closed=False)
            hdr.label(text='No effect in this preset (%d)' % len(held))
            if sub:
                col = sub.column(align=True)
                col.label(text='Changed nothing when it was tested as built', icon='INFO')
                for data, prop, text, grey, slider in held:
                    adjust._put(col, data, prop, text, grey, slider)
        adjust._section, adjust.fold = section, fold
    elif S.get('orig'):
        adjust._section, adjust.fold = S['orig']


def steps():
    yield 4.0
    sc = bpy.context.scene
    if CACHE:
        os.makedirs(CACHE, exist_ok=True)
        sc.mixxer.cache_dir = CACHE
    with bpy.context.temp_override(**over()):
        r = bpy.ops.mixxer.import_audio('EXEC_DEFAULT', filepath=FILES[0])
    log('import', r)
    yield 2.0
    while bpy.context.scene.mixxer.busy and time.time() - S['t0'] < 900:
        yield 1.0
    sc = bpy.context.scene
    sc.audio_volume = 0.0
    log('imported in %.0f s |' % (time.time() - S['t0']), sc.mixxer.status)
    only_settings()
    yield 1.5
    from mixxer import defaults
    for key in KEYS:
        if key not in defaults.PRESETS:
            log('no preset', key)
            continue
        with bpy.context.temp_override(**over()):
            r = bpy.ops.mixxer.apply_preset('INVOKE_DEFAULT', True, key=key)
        log('preset', key, r)
        yield 3.0
        sc = bpy.context.scene
        sc.frame_set(sc.frame_start + 24 * 20)
        yield 1.2
        yield from pages(key, most=3)
        all_open(True)
        yield 0.8
        yield from pages(key + '_open', most=7)
        all_open(False)
        yield 0.5
    yield 0.5


def finish():
    S['info']['shots'] = S['shots']
    S['info']['presets'] = KEYS
    S['info']['secs'] = round(time.time() - S['t0'], 1)
    json.dump(S['info'], open(os.path.join(OUT, '%s_presets.json' % TAG), 'w'), indent=1)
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
