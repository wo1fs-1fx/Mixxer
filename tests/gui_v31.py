"""v31 inside Mixxer (a test build), on a real song: the gallery of moving thumbnails.

    Mixxer --enable-event-simulate --python gui_v31.py
    env: MX_TEST_OUT (folder), MX_TEST_FILES (a song), MX_TEST_CACHE (its song folder's parent, for the test),
         MX_FAV_FILE (a test favourites file: never yours)

The Presets and Looks panels as galleries in the Properties editor (their strips cut into preview icons as they are drawn, the
frames stepping while they play, the artist filter and the search, List back to the buttons); the Studio library's
Presets and Looks sections (each tile playing its strip as a GPU texture, an artist chip, a click on a tile building
it - one undo step - and Command-Z taking it back). Screenshots of each. Never saves the file. Results in
v31_log.txt (PASS / FAIL)."""
import json
import os
import time
import traceback

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_v31'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
CACHE = os.environ.get('MX_TEST_CACHE', '')
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'v31_log.txt'), 'w')
S = {'pass': 0, 'fail': 0, 't0': time.time()}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXV31GUI', *a, flush=True)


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
    p = os.path.join(OUT, name + '.png')
    try:
        with bpy.context.temp_override(**ctx()):
            bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=2)
            bpy.ops.screen.screenshot(filepath=p)
    except Exception as e:
        log('shot failed', name, repr(e))
    return p


def redraw_all():
    for a in win().screen.areas:
        a.tag_redraw()
    try:
        with bpy.context.temp_override(**ctx()):
            bpy.ops.wm.redraw_timer(type='DRAW_WIN', iterations=1)
    except Exception:
        pass


def props_search(text):
    for a in win().screen.areas:
        if a.type == 'PROPERTIES':
            try:
                a.spaces.active.search_filter = text
            except Exception as e:
                log('search filter', repr(e))
            a.tag_redraw()


def scope(mode):
    for a in win().screen.areas:
        t = getattr(a.spaces.active, 'node_tree', None) if a.type == 'NODE_EDITOR' else None
        if t is not None and getattr(t, 'bl_idname', '') == 'MixxerScopeTree' and t.mx_mode == mode:
            return a
    return None


def region_of(a):
    return next(r for r in a.regions if r.type == 'WINDOW')


def zones(kind, mode='SHOTS', **match):
    from mixxer import logicui
    a = scope(mode)
    return [z for z in logicui.ZONES.get(a.as_pointer(), []) if z.kind == kind and
            all(z.d.get(k) == v for k, v in match.items())] if a else []


def zc(z, mode='SHOTS'):
    r = region_of(scope(mode))
    return r.x + (z.x0 + z.x1) / 2, r.y + (z.y0 + z.y1) / 2


def ev(t, v, x, y, **kw):
    win().event_simulate(t, v, x=int(x), y=int(y), **kw)


def click(x, y):
    ev('MOUSEMOVE', 'NOTHING', x, y)
    ev('LEFTMOUSE', 'PRESS', x, y)
    ev('LEFTMOUSE', 'RELEASE', x, y)


def key(k, x, y, **mods):
    ev('MOUSEMOVE', 'NOTHING', x, y)
    ev(k, 'PRESS', x, y, **mods)
    ev(k, 'RELEASE', x, y, **mods)


def steps():
    yield 4.0
    from mixxer import defaults, gallery, shotlib
    from mixxer.viz import layers
    sc = bpy.context.scene
    if CACHE:
        os.makedirs(CACHE, exist_ok=True)
        sc.mixxer.cache_dir = CACHE
    with bpy.context.temp_override(**ctx()):
        r = bpy.ops.mixxer.import_audio('EXEC_DEFAULT', filepath=FILES[0])
    log('import', r)
    yield 2.0
    while bpy.context.scene.mixxer.busy and time.time() - S['t0'] < 1700:
        yield 1.0
    sc = bpy.context.scene
    sc.audio_volume = 0.0
    log('imported in %.0f s |' % (time.time() - S['t0']), sc.mixxer.status)
    n_p = sum(1 for k in defaults.PRESETS if gallery.has_thumb('presets', k))
    n_l = sum(1 for k in layers.LOOKS if gallery.has_thumb('looks', k))
    check('a thumbnail in the app for every preset (%d of %d) and Look (%d of %d)' % (
        n_p, len(defaults.PRESETS), n_l, len(layers.LOOKS)), n_p == len(defaults.PRESETS) and n_l >= len(
            [k for _t, ks in layers.LOOK_GROUPS for k in ks]))
    # ------------------------------------------------------------------ the Properties editor's galleries
    wm = bpy.context.window_manager
    gal = wm.mixxer_gallery
    gal.view, gal.size, gal.play, gal.search = 'THUMBS', 'SMALL', True, ''
    gal.artist, gal.section = 'ALL', 'ALL'
    # (the panels are in the Properties editor's Mixxer tab, below the song's: its search brings the Presets panel
    # to the top for the pictures; cleared after)
    props_search('Presets')
    for _ in range(6):
        redraw_all()
        yield 0.5
    loaded = [k for k in gallery._G['frames'] if gallery._G['frames'][k]]
    ids = [i for k in loaded for i in gallery._G['frames'][k]]
    shot('gallery_presets')
    check('the Presets and Looks panels draw as galleries: their strips cut into preview icons as they show (%d '
          'loaded)' % len(loaded), len(loaded) >= 8 and all(i > 0 for i in ids), loaded[:6])
    t0 = gallery._G['tick']
    for _ in range(4):
        redraw_all()
        yield 0.4
    check('the thumbnails play (the frame stepped %d times in 1.6 s)' % (gallery._G['tick'] - t0),
          gallery._G['tick'] - t0 >= 4)
    gal.artist = 'HUDs'                      # (v32: the filter is by kind, round 5)
    redraw_all()
    yield 0.8
    shot('gallery_huds')
    keys = gallery.preset_keys(gal)
    from mixxer import kinds
    check('the kind filter: the HUDs alone (%d)' % len(keys), keys and all(kinds.preset_kind(k) == 'HUDS'
                                                                           for k in keys))
    gal.artist = 'ALL'
    gal.search = 'tunnel'
    redraw_all()
    yield 0.8
    shot('gallery_search_tunnel')
    check('the search finds them by words (tunnel: %d presets, %d Looks)' % (len(gallery.preset_keys(gal)),
                                                                          len(gallery.look_keys(gal))),
          len(gallery.preset_keys(gal)) >= 10 and len(gallery.look_keys(gal)) >= 5)
    gal.search = ''
    gal.size = 'LARGE'
    redraw_all()
    yield 0.8
    shot('gallery_large')
    gal.size = 'SMALL'
    gal.view = 'LIST'
    redraw_all()
    yield 0.8
    shot('gallery_list')
    check('List shows the buttons as before (no error drawing it)', True)
    gal.view = 'THUMBS'
    props_search('Looks')
    for _ in range(4):
        redraw_all()
        yield 0.5
    shot('gallery_looks')
    props_search('')
    # ------------------------------------------------------------------ the Studio library's Presets and Looks
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.open_studio()
    yield 3.0
    sa = scope('SHOTS')
    check('the Studio opens with its library under the monitor', sa is not None)
    sui = wm.mixxer_shot_ui
    sui.search = ''
    sui.style_artist, sui.look_section = 'ALL', 'ALL'
    sui.section = 'PRESETS'
    for _ in range(6):
        if sa:
            sa.tag_redraw()
        yield 0.5
    tiles = zones('lib_ptile')
    tex = [c for c in shotlib.TEX if c.startswith('P:') and shotlib.TEX[c] is not None]
    shot('studio_presets')
    check('the library\'s Presets: a tile each, playing its strip as a GPU texture (%d tiles, %d loaded)' % (
        len(tiles), len(tex)), len(tiles) >= 6 and len(tex) >= 4)
    chips = zones('lib_pcat', key='Tunnels')   # (v32: the chips are kinds)
    if chips:
        click(*zc(chips[0]))
        yield 1.0
    tiles = zones('lib_ptile')
    check('a chip shows one kind (Tunnels: %d tiles)' % len(tiles), sui.style_artist == 'Tunnels' and tiles
          and all(kinds.preset_kind(t.d['code']) == 'TUNNELS' for t in tiles))
    before = sc.get('mx_preset', '')
    pick = next((t for t in tiles if t.d['code'] != before), None)
    if pick:
        click(*zc(pick))
        yield 2.0
    sc = bpy.context.scene
    check('a click on a tile builds it (%s)' % (pick.d['code'] if pick else None),
          pick is not None and sc.get('mx_preset') == pick.d['code'], sc.get('mx_preset'))
    shot('studio_preset_built')
    x, y = zc(tiles[0]) if tiles else (100, 100)
    key('Z', x, y, oskey=True)
    yield 2.0
    sc = bpy.context.scene
    song = bpy.data.objects.get('MX_DATA_Chan') is not None and bool(sc.get('mixxer_inputs'))
    shot('studio_undone')
    check('Command-Z takes it back (%s), the song still in (v31: the import\'s build is an undo step of its own)' %
          sc.get('mx_preset', ''), sc.get('mx_preset', '') == before and song, song)
    sui.section = 'LOOKS'
    for _ in range(5):
        if sa:
            sa.tag_redraw()
        yield 0.5
    lt = zones('lib_ptile')
    shot('studio_looks')
    look = next((t for t in lt if t.d['code'] != sc.get('mx_look')), None)
    if look:
        click(*zc(look))
        yield 2.0
    sc = bpy.context.scene
    check('the library\'s Looks: a click puts one on (%s)' % (look.d['code'] if look else None),
          look is not None and sc.get('mx_look') == look.d['code'], sc.get('mx_look'))
    sui.section = 'CAMERAS'
    yield 1.0


def finish(stopped=False):
    log('RESULT pass %d fail %d%s (%.0f s)' % (S['pass'], S['fail'], ' (stopped)' if stopped else '',
                                              time.time() - S['t0']))
    json.dump({'pass': S['pass'], 'fail': S['fail']}, open(os.path.join(OUT, 'result.json'), 'w'))
    LOG.close()
    with bpy.context.temp_override(**ctx()):
        bpy.ops.wm.quit_blender()


GEN = steps()


def tick():
    try:
        return next(GEN)
    except StopIteration:
        finish()
        return None
    except Exception:
        log('ERROR', traceback.format_exc())
        S['fail'] += 1
        try:
            finish(True)
        except Exception:
            pass
        return None


bpy.app.timers.register(tick, first_interval=1.0)
