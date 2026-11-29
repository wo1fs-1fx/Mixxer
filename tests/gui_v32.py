"""v32 inside Mixxer (a test build), on a real song: Preset Settings and the fly-through cameras' switch.

    Mixxer --enable-event-simulate --python gui_v32.py
    env: MX_TEST_OUT (folder), MX_TEST_FILES (a song), MX_TEST_CACHE (its song folder's parent, for the test),
         MX_FAV_FILE (a test favourites file: never yours)

Preset Settings under the Presets in the Properties editor (drawn with no error for a preset of two visualizers,
its colours gathered, Hue turning every one of them as the panel shows them, Reset), under the Studio library's
Presets tab too; the Looks panel without the accent swatches; the section cameras' settings with the Fly-Through
Inside switch for a tunnel and without it for a Look that is looked at. Screenshots of each. Never saves the file.
Results in v32_log.txt (PASS / FAIL)."""
import json
import os
import time
import traceback

import bpy

OUT = os.environ.get('MX_TEST_OUT', os.path.expanduser('~/Desktop/Mixxer/_work/gui_v32'))
FILES = [f for f in os.environ.get('MX_TEST_FILES', '').split(os.pathsep) if f]
CACHE = os.environ.get('MX_TEST_CACHE', '')
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'v32_log.txt'), 'w')
S = {'pass': 0, 'fail': 0, 't0': time.time()}
DRAWN = {'adjust': 0, 'adjust_err': [], 'palette': 0, 'shots': 0, 'shots_err': [], 'fly_prop': 0}


def log(*a):
    LOG.write(' '.join(str(x) for x in a) + '\n')
    LOG.flush()
    print('MXV32GUI', *a, flush=True)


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


def _watch():
    """Count the new drawers' calls and keep their errors (a panel's error only reaches the console)."""
    from mixxer import adjust, shots_ui, ui
    orig_adj, orig_pal, orig_set = adjust.draw, ui._palette_row, shots_ui.draw_settings

    def adj(L, context):
        DRAWN['adjust'] += 1
        try:
            return orig_adj(L, context)
        except Exception:
            DRAWN['adjust_err'].append(traceback.format_exc()[-400:])
            raise

    def pal(*a, **k):
        DRAWN['palette'] += 1
        return orig_pal(*a, **k)

    def sett(layout, context):
        DRAWN['shots'] += 1
        try:
            return orig_set(_Spy(layout), context)
        except Exception:
            DRAWN['shots_err'].append(traceback.format_exc()[-400:])
            raise
    adjust.draw, ui._palette_row, shots_ui.draw_settings = adj, pal, sett


class _Spy:
    """A layout that notes when the Fly-Through Inside switch is drawn (and passes everything on)."""
    def __init__(self, L):
        object.__setattr__(self, '_L', L)

    def __setattr__(self, name, value):
        setattr(self._L, name, value)

    def __getattr__(self, name):
        a = getattr(self._L, name)
        if name in ('row', 'column', 'box', 'split', 'grid_flow'):
            return lambda *x, **k: _Spy(a(*x, **k))
        if name == 'prop':
            def p(data, prop, *x, **k):
                if prop == 'fly_inside':
                    DRAWN['fly_prop'] += 1
                return a(data, prop, *x, **k)
            return p
        return a


def steps():
    yield 4.0
    from mixxer import adjust, sectioncams as SCM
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
    _watch()
    # ------------------------------------------------------------------ Preset Settings under the Presets
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.apply_preset(key='DK_LATTICEISO')
    yield 2.0
    sc = bpy.context.scene
    adj = sc.mixxer_adj
    props_search('Preset Settings')
    for _ in range(6):
        redraw_all()
        yield 0.5
    shot('preset_settings')
    check('Preset Settings draws under the Presets for Lattice Isolines (%d times, no error), its %d colours '
          'gathered: both visualizers\', the lights, the haze' % (DRAWN['adjust'], len(adj.items)),
          DRAWN['adjust'] > 0 and not DRAWN['adjust_err'] and len(adj.items) >= 6 and
          {'MAT', 'LIGHT', 'VOL'} <= {i.kind for i in adj.items}, DRAWN['adjust_err'][:1])
    acc = next(i for i in adj.items if i.kind == 'MAT' and i.knob == 'MX Accent')
    c0 = adjust._get(acc)
    adj.hue = 150.0
    for _ in range(4):
        redraw_all()
        yield 0.4
    shot('preset_settings_hue')
    c1 = adjust._get(acc)
    moved = sum(1 for i in adj.items if adjust._get(i) is not None and
                max(abs(a - b) for a, b in zip(adjust._get(i), adjust.shift(i.base, 150.0, 1.0))) < 2e-3)
    check('Hue turns every colour of the scene (%d of %d as the turn says; the accent %s -> %s)' % (
        moved, len(adj.items), tuple(round(v, 2) for v in c0), tuple(round(v, 2) for v in c1)),
        moved == len(adj.items) and max(abs(a - b) for a, b in zip(c0, c1)) > 0.02)
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.adjust_reset()
    yield 0.8
    c2 = adjust._get(acc)
    check('Reset Colours puts them back', max(abs(a - b) for a, b in zip(c0, c2)) < 2e-3 and adj.hue == 0.0)
    # the Looks panel: no accent swatches any more
    DRAWN['palette'] = 0
    props_search('Looks')
    for _ in range(4):
        redraw_all()
        yield 0.5
    shot('looks_panel')
    check('the Looks panel without the accent swatches (drawn %d times)' % DRAWN['palette'], DRAWN['palette'] == 0)
    # the Studio library's Presets tab: the settings under its gallery
    wm = bpy.context.window_manager
    n0 = DRAWN['adjust']
    try:
        wm.mixxer_ui.lib_tab = 'PRESETS'
    except Exception as e:
        log('lib tab', repr(e))
    props_search('Library')
    for _ in range(4):
        redraw_all()
        yield 0.5
    shot('library_presets')
    log('library drawn', DRAWN['adjust'] - n0)
    props_search('')
    # ------------------------------------------------------------------ the section cameras' switch
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.apply_preset(key='DK_ISOTUNNEL')
    yield 2.0
    DRAWN['fly_prop'] = 0
    props_search('Section Cameras')
    for _ in range(6):
        redraw_all()
        yield 0.5
    shot('shots_tunnel')
    sc = bpy.context.scene
    check('the section cameras\' settings show Fly-Through Inside for a tunnel (drawn %d times, the switch %d, no '
          'error)' % (DRAWN['shots'], DRAWN['fly_prop']), DRAWN['shots'] > 0 and DRAWN['fly_prop'] > 0 and
          not DRAWN['shots_err'] and SCM.fly_axis(sc) is not None, DRAWN['shots_err'][:1])
    with bpy.context.temp_override(**ctx()):
        bpy.ops.mixxer.apply_preset(key='DK_DATAWISP')
    yield 2.0
    DRAWN['fly_prop'] = 0
    for _ in range(4):
        redraw_all()
        yield 0.5
    shot('shots_orb')
    check('and not for a Look that is looked at (Data Wisp: the switch drawn %d times)' % DRAWN['fly_prop'],
          DRAWN['fly_prop'] == 0 and SCM.fly_axis(bpy.context.scene) is None)
    props_search('')
    yield 0.5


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
