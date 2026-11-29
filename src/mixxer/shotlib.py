"""The Studio's library (the Shots view): Lights, BPM Cameras and Cameras, as moving previews to drag onto the tracks;
and (v31) every Preset and Look as its own moving render, to click.

  Lights        Beat Lights for the Lights track (lightlines_ui): Mixxer's drum presets first, then the templates by
                group (panels, tubes, washes, bulbs, accents, the build, extras) and the kits; New Lights' length
  BPM Cameras   the Music Catalogue's 35 cameras built from the song's own beats (bpmcams/): by group (All,
                Favourites, Best, Beat, Calm, Crazy, Fisheye), each playing its preview; the fisheye ones only while
                the song renders in Cycles; New Camera's length as for the Cameras
  Cameras       the Machine Shots: every shot plays its 16-frame preview (previews/<code>.jpg, at 6 frames a second),
                by category (plus Suggested: the shots that suit the section under the playhead, and Loops); the first
                tile is the Empty Camera (a plain camera with no keys or moves); New Camera's length: 1, 2, 4 or 8
                bars (the scene's mixxer_shots.new_bars; the Inspector has it too)

  drag a tile    into the Tracks view: a shot (or a BPM Camera) becomes a camera that long on a new camera line (in a
                 colour of its own), inserted where it is dropped (Shift-drop onto a camera: it gets that shot, onto
                 empty space on a line: a camera there on that line); lights become a light block on a new light line
                 (Shift: onto a light line or the lights under the mouse)
  double-click   at the playhead on a line of its own
  right-click    the same, or give it to the selected camera / lights
  wheel / swipe  scroll
  Presets, Looks (v31) the gallery's strips (assets/thumbs/, gallery.py: 16 frames of each one's render of a drop,
                 played at 8 frames a second), by artist / section; a click builds it (one undo step)

The search in the view's header looks in the section showing. The previews load as they come into view (a few a
moment, on a timer) as GPU textures; at most MAX_TEX stay loaded. Nothing is added to the file: each preview's image
is read and removed at once.
"""
import os
import time

import bpy

from . import audioview as av
from . import bpmcams as BC
from . import sectioncams as SCM
from . import transport
from .shots import PREVIEWS, library
from .shots import label as shot_label
from .shots import shot as shot_info

EMPTY = '__empty__'
MAX_TEX = 48
FPS = 6.0
TEX = {}             # code -> (GPUTexture, frames) or None (no preview)
ORDER = []           # loaded codes, oldest first
WANT = []            # codes to load, in the order they were asked for
T = {'timer': False, 'drawn': 0.0}
VIEWS = {}           # area -> dict(vy: scroll, content: px, avail: px)
INFO = {}            # area -> the tile under the mouse (its code)
ZONE_KINDS = ('lib_tile', 'lib_cat', 'lib_lane', 'lib_star', 'lib_len', 'lib_sec', 'lib_lcat', 'lib_llen', 'lib_ltile',
              'lib_btile', 'lib_bcat', 'lib_bstar', 'lib_ptile', 'lib_pcat')
HINTS = {
    'lib_tile': lambda sc: 'Drag the shot onto the camera lines: %s on a new line where you drop it (Shift: onto '
                           'the camera under the mouse)  ·  double-click: at the playhead  ·  right-click: '
                           'more' % SCM.a_new_camera(sc),
    'lib_cat': 'Show the shots of this kind (Favourites: your starred shots)',
    'lib_star': 'Star: one of your favourites (Auto Shots and Suggested use them first, by pace: calm 60, medium '
                '120, fast 240 BPM)  ·  click: star or unstar',
    'lib_len': 'How long a new camera is: a shot you drop in, + or a double-click (drag a camera\'s end for more or '
               'less afterwards; right-click a camera: Length)',
    'lib_lane': 'The library: lights and camera shots to drag onto the tracks  ·  wheel or swipe: scroll',
    'lib_sec': 'Lights: Beat Lights for the Lights track  ·  BPM Cameras: cameras built from the song\'s beats  ·  '
               'Cameras: the Machine Shots',
    'lib_lcat': 'Show these lights (Drums: simple lights for the kick, the snare, the hats ...)',
    'lib_llen': 'How long new lights are: a preset you drop in, + or a double-click (drag an end for more or less '
                'afterwards)',
    'lib_ltile': lambda sc: 'Drag the lights onto the Lights track: %s long on a new light line where you drop them '
                            '(Shift: onto the lights under the mouse)  ·  double-click: at the playhead  ·  '
                            'right-click: more' % SCM.fmt_bars(_new_light_bars(sc)),
    'lib_btile': lambda sc: 'Drag the BPM Camera onto the camera lines: %s on a new line where you drop it, built '
                            'from the song\'s beats there (Shift: onto the camera under the mouse)  ·  double-click: '
                            'at the playhead  ·  right-click: more' % SCM.a_new_camera(sc),
    'lib_bcat': 'Show these BPM Cameras (Favourites: your starred ones; Fisheye: renders in Cycles only)',
    'lib_bstar': 'Star: one of your favourite BPM Cameras (Auto Shots uses them first, by pace)  ·  click: star or '
                 'unstar',
    'lib_ptile': 'Click: build it on the song (Command-Z takes it back)  ·  each tile is its own render of a drop',
    'lib_pcat': 'Show the Presets (or the Looks) of this kind',
}


def _new_light_bars(sc):
    from .lights import blocks as LB
    return LB.new_bars(sc)


LEN_ON = (0.30, 0.52, 0.70, 1.0)


# ====================================================================================== the previews
LIGHT_PREVIEWS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lights', 'previews')


def _path(key):
    """A preview strip's file: a shot's ('M240-37'), a light template's ('L:L10'), a BPM Camera's ('B:MB15'), a
    Preset's ('P:DK_CABLES') or a Look's ('K:HUD_TUNNEL')."""
    if key.startswith('P:') or key.startswith('K:'):
        from . import gallery
        return gallery.strip_path('presets' if key[0] == 'P' else 'looks', key[2:])
    if key.startswith('L:'):
        return os.path.join(LIGHT_PREVIEWS, key[2:] + '.jpg')
    if key.startswith('B:'):
        return os.path.join(BC.PREVIEWS, key[2:] + '.jpg')
    return os.path.join(PREVIEWS, key + '.jpg')


def _load(code):
    import gpu
    import numpy as np
    path = _path(code)
    if not os.path.exists(path):
        TEX[code] = None
        return
    img = None
    try:
        img = bpy.data.images.load(path, check_existing=False)
        w, h = img.size
        px = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        buf = gpu.types.Buffer('FLOAT', len(px), px)
        tex = gpu.types.GPUTexture((w, h), format='RGBA8', data=buf)
        if code.startswith('L:'):                  # a light's strip: 24 frames of 224 x 126 (4 s of its clip)
            nf = max(1, int(round(w / (h * 224.0 / 126.0))))
        elif code[:2] in ('P:', 'K:'):             # (v31: a Preset's or a Look's: 16 frames at 16:9)
            nf = max(1, int(round(w / (h * 16.0 / 9.0))))
        else:
            nf = int(library().get('preview', {}).get('frames', 16))
        TEX[code] = (tex, nf)
    except Exception as e:
        print('Mixxer Shots view: preview for', code, 'failed:', e)
        TEX[code] = None
    finally:
        if img is not None:
            try:
                bpy.data.images.remove(img)
            except Exception:
                pass
    ORDER.append(code)
    while len(ORDER) > MAX_TEX:
        old = ORDER.pop(0)
        TEX.pop(old, None)


def texture(code):
    """(texture, frames) of a shot's preview, or None (asked for: it loads in a moment)."""
    if code in TEX:
        t = TEX[code]
        if t is not None and code in ORDER and ORDER[-1] != code:
            ORDER.remove(code)
            ORDER.append(code)
        return t
    if code not in WANT:
        WANT.append(code)
    _ensure_timer()
    return None


def bpm_texture(code):
    """(texture, frames) of a BPM Camera's preview strip (16 frames of its approved clip), or None (loading)."""
    return texture('B:' + BC.strip(code))


def light_texture(code):
    """(texture, frames) of a light template's approved clip (4 s of it at 120, each frame the brightest of 4, played
    at 6 frames a second: its own time), or None (none, or loading)."""
    return texture('L:' + code)


def _ensure_timer():
    if not T['timer']:
        T['timer'] = True
        bpy.app.timers.register(_tick, first_interval=0.02)


def _playing_ui():
    try:
        return bpy.context.window_manager.mixxer_shot_ui.play
    except Exception:
        return True


def _tick():
    t0 = time.time()
    loaded = False
    while WANT and time.time() - t0 < 0.03:
        code = WANT.pop(0)
        if code not in TEX:
            _load(code)
            loaded = True
    alive = time.time() - T['drawn'] < 1.0
    if loaded or (alive and _playing_ui()):
        _tag()
    if WANT:
        return 0.02
    if alive and _playing_ui():
        return 1.0 / FPS
    T['timer'] = False
    return None


def _tag():
    try:
        wm = bpy.context.window_manager
        for w in wm.windows:
            for a in w.screen.areas:
                t = getattr(a.spaces.active, 'node_tree', None) if a.type == 'NODE_EDITOR' else None
                if t is not None and getattr(t, 'bl_idname', '') == av.TREE and t.mx_mode == 'SHOTS':
                    a.tag_redraw()
    except Exception:
        pass


def clear():
    TEX.clear()
    del ORDER[:]
    del WANT[:]


# ====================================================================================== what shows
def section_label(scene):
    sec = SCM.section_at(scene, transport.bar_position(scene)) if scene.get('mixxer_song') else {}
    return (sec.get('label') or 'Main') if sec else 'Main'


def shots_shown(context):
    from . import shots_ui
    ui = context.window_manager.mixxer_shot_ui
    sc = context.scene
    pace = None
    if ui.category == 'SUGGESTED' and sc.get('mixxer_song'):
        try:
            pace = SCM.pace_at(sc, transport.bar_position(sc))
        except Exception:
            pace = None
    return shots_ui.visible_shots(ui, section_label(sc), pace=pace)


def _star(G, cx, cy, r, col, filled=True, width=1.2):
    """A five-pointed star."""
    import math
    pts = [(cx + (r if k % 2 == 0 else 0.42 * r) * math.cos(math.pi / 2 + k * math.pi / 5),
            cy + (r if k % 2 == 0 else 0.42 * r) * math.sin(math.pi / 2 + k * math.pi / 5)) for k in range(10)]
    if filled:
        G.poly(pts, col)
    else:
        seg = []
        for k in range(10):
            seg += [pts[k], pts[(k + 1) % 10]]
        G.segs(seg, col, width)


STAR_ON = (1.0, 0.80, 0.25, 1.0)


def categories_shown():
    from . import shots_ui
    return [(k, lab) for k, lab, _d in shots_ui._CAT_CACHE]


# ====================================================================================== drawing
DIM = (0.58, 0.58, 0.60, 1.0)
TEXT = (0.88, 0.88, 0.89, 1.0)
HI = (0.62, 0.86, 1.0, 1.0)
SEC_ITEMS = (('LIGHTS', 'Lights'), ('BPMCAMS', 'BPM Cameras'), ('CAMERAS', 'Cameras'), ('PRESETS', 'Presets'),
             ('LOOKS', 'Looks'))
SEC_ON = {'LIGHTS': (0.78, 0.60, 0.26, 1.0), 'BPMCAMS': (0.50, 0.38, 0.72, 1.0), 'CAMERAS': (0.30, 0.52, 0.70, 1.0),
          'PRESETS': (0.72, 0.36, 0.42, 1.0), 'LOOKS': (0.30, 0.58, 0.46, 1.0)}
SEC_H = 28.0          # the sections' bar (times the UI scale)
LEN_H = 26.0          # the New Camera / New Lights row's height (times the UI scale)
LIGHT_ON = (0.78, 0.60, 0.26, 1.0)


def _sections(G, area_key, sui, pad, y, register=True):
    """The library's three sections as one bar across the view: Lights, BPM Cameras, Cameras (row from y up)."""
    from . import logicui as LU
    ui = G.ui
    W = G.w - 2 * pad
    w = W / float(len(SEC_ITEMS))
    h = (SEC_H - 6.0) * ui
    G.rrect(pad, y, pad + W, y + h, 5 * ui, (0.17, 0.17, 0.18, 1.0))
    for k, (key, lab) in enumerate(SEC_ITEMS):
        x0 = pad + k * w
        on = sui.section == key
        hv = LU.HOVER.get(area_key) == ('lib_sec', int(x0), int(y))
        if on or hv:
            G.rrect(x0 + 1.5 * ui, y + 1.5 * ui, x0 + w - 1.5 * ui, y + h - 1.5 * ui, 4 * ui,
                    SEC_ON[key] if on else (0.27, 0.27, 0.29, 1.0))
        G.text_fit(x0 + 6 * ui, y + h / 2 - 4 * ui, lab, 9.5, (1, 1, 1, 1) if on else TEXT, w - 12 * ui)
        if register:
            LU.add(area_key, x0, y, x0 + w, y + h, 'lib_sec', key=key)


def _chip_row(G, area_key, items, current, kind, pad, y, register=True, on_col=(0.30, 0.52, 0.70, 1.0)):
    """Chips that wrap, the first row from y up (items: [(key, label)]). -> the y of the last row."""
    from . import logicui as LU
    ui = G.ui
    x = pad
    for key, lab in items:
        w = G.width(lab, 8.5) + 14 * ui
        if x + w > G.w - pad and x > pad:
            x = pad
            y -= 22 * ui
        on = current == key
        hv = LU.HOVER.get(area_key) == (kind, int(x), int(y))
        G.rrect(x, y, x + w, y + 18 * ui, 9 * ui, on_col if on else
                (0.30, 0.30, 0.32, 1.0) if hv else (0.21, 0.21, 0.225, 1.0))
        G.text(x + w / 2, y + 9 * ui, lab, 8.5, (1, 1, 1, 1) if on else TEXT, align='CENTER', vcenter=True)
        if register:
            LU.add(area_key, x, y, x + w, y + 18 * ui, kind, key=key)
        x += w + 5 * ui
    return y


def _rows_height(G, pad, items):
    """How tall a wrapping chip row of these items is (with the gap above it)."""
    ui = G.ui
    x, rows_ = pad, 1
    for key, lab in items:
        w = G.width(lab, 8.5) + 14 * ui
        if x + w > G.w - pad and x > pad:
            x = pad
            rows_ += 1
        x += w + 5 * ui
    return pad + rows_ * 22 * ui


def _chips(G, area_key, sui, pad, register, y=None):
    """The camera categories as chips. -> the y under them."""
    y = G.h - pad - 18 * G.ui if y is None else y
    cur = sui.category if not sui.search.strip() else ''
    return _chip_row(G, area_key, categories_shown(), cur, 'lib_cat', pad, y, register)


def _chips_height(G, pad):
    return _rows_height(G, pad, categories_shown())


def _light_cats():
    from .lights import catalog
    return [(k, lab) for k, lab, _d in catalog.GROUPS]


def _len_row(G, area_key, scene, pad, y, register=True, lights=False):
    """How long a new camera (or new lights) is, as chips (the one in use lit), on the row from y up."""
    from . import logicui as LU
    ui = G.ui
    if lights:
        from .lights import blocks as LB
        cur, choices, head, kind, on_col = int(LB.new_bars(scene)), LB.NEW_BAR_CHOICES, 'New lights', 'lib_llen', \
            LIGHT_ON
    else:
        cur, choices, head, kind, on_col = int(SCM.new_bars(scene)), SCM.NEW_BAR_CHOICES, 'New camera', 'lib_len', \
            LEN_ON
    full = [SCM.fmt_bars(n) for n in choices]
    hw = G.width(head, 8.5) + 8 * ui
    short = hw + sum(G.width(s, 8.5) + 19 * ui for s in full) > G.w - 2 * pad
    labs = [str(n) for n in choices] if short else full
    G.text(pad, y + 5 * ui, head, 8.5, TEXT)
    x = pad + hw
    for n, lab in zip(choices, labs):
        w = G.width(lab, 8.5) + (12 if short else 14) * ui
        on = n == cur
        hv = LU.HOVER.get(area_key) == (kind, int(x), int(y))
        G.rrect(x, y, x + w, y + 18 * ui, 9 * ui, on_col if on else (0.30, 0.30, 0.32, 1.0) if hv else
                (0.21, 0.21, 0.225, 1.0))
        G.text(x + w / 2, y + 9 * ui, lab, 8.5, (1, 1, 1, 1) if on else TEXT, align='CENTER', vcenter=True)
        if register:
            LU.add(area_key, x, y, x + w, y + 18 * ui, kind, n=n)
        x += w + 5 * ui
    if short and x + G.width('bars', 8.5) < G.w - pad:
        G.text(x + 1 * ui, y + 5 * ui, 'bars', 8.5, DIM)


def light_items(sui):
    """The light tiles the library shows: the search's, else the group's (presets first)."""
    from .lights import catalog
    q = sui.search.strip()
    if q:
        return catalog.search(q)
    return catalog.entries(sui.light_cat or 'DRUMS')


def draw(G, D, tree, scene, area_key):
    """The library (the Shots view): its sections (Lights, BPM Cameras, Cameras), their categories, the tiles
    playing, the tile under the mouse described at the foot."""
    from . import logicui as LU
    ui = G.ui
    LU.begin(area_key)
    T['drawn'] = time.time()
    ctx = bpy.context
    sui = ctx.window_manager.mixxer_shot_ui
    BG = (0.125, 0.128, 0.138, 1.0)
    G.rect(0, 0, G.w, G.h, BG)
    LU.add(area_key, 0, 0, G.w, G.h, 'lib_lane')
    pad = 8 * ui
    sec = sui.section
    sec_h = SEC_H * ui
    info_h = 34 * ui
    bottom = info_h
    if sec == 'BPMCAMS':
        top = _draw_bpm(G, D, scene, area_key, sui, pad, sec_h, bottom)
    elif sec in ('PRESETS', 'LOOKS'):
        top = _draw_styles(G, D, scene, area_key, sui, pad, sec_h, bottom, sec)
    elif sec == 'LIGHTS':
        top = _draw_lights(G, D, scene, area_key, sui, pad, sec_h, bottom)
    else:
        top = _draw_cameras(G, D, scene, area_key, sui, pad, sec_h, bottom)
    G.rect(0, G.h - sec_h - pad + 2 * ui, G.w, G.h, BG)
    _sections(G, area_key, sui, pad, G.h - sec_h - pad + 6 * ui)
    G.rect(0, 0, G.w, info_h, (0.10, 0.10, 0.108, 1.0))
    _info(G, area_key, scene, pad, info_h, sec)
    dg = LU.DRAG.get(area_key) or {}
    if dg.get('kind') == 'lib_drag' and dg.get('moved') and dg.get('rx') is not None:
        _float_tile(G, dg)
    return top


def _tile_grid(G, pad, n, top, bottom, area_key):
    """The tiles' layout: (cols, tile width, tile height, label height, cell height, scroll) for n tiles."""
    ui = G.ui
    tw_min = 132 * ui
    cols = max(1, int((G.w - pad) / (tw_min + pad)))
    tw = (G.w - pad * (cols + 1)) / cols
    th = tw * 126.0 / 224.0
    lab_h = 15 * ui
    cell = th + lab_h + pad
    v = VIEWS.setdefault(area_key, {'vy': 0.0})
    content = ((n + cols - 1) // cols) * cell
    avail = max(top - bottom, 1.0)
    v['content'], v['avail'] = content, avail
    v['vy'] = max(0.0, min(v.get('vy', 0.0), max(0.0, content - avail)))
    return cols, tw, th, lab_h, cell, v['vy'], content, avail


def _scrollbar(G, top, bottom, vy, content, avail):
    ui = G.ui
    if content > avail:                                       # a thin scroll bar
        a = top - (vy / content) * avail
        b = a - avail * avail / content
        G.rrect(G.w - 5 * ui, max(b, bottom), G.w - 2 * ui, a, 1.5 * ui, (1, 1, 1, 0.25))


def _draw_cameras(G, D, scene, area_key, sui, pad, sec_h, bottom):
    """The Cameras section: the camera categories, New Camera's length, the Empty Camera and the shots."""
    from . import camstrip
    from . import logicui as LU
    ui = G.ui
    BG = (0.125, 0.128, 0.138, 1.0)
    ctx = bpy.context
    shots = shots_shown(ctx)
    q = sui.search.strip()
    lab_sec = section_label(scene)
    head = ('%d shots for "%s"' % (len(shots), q)) if q else '%d shots%s' % (
        len(shots), ('  ·  for the %s under the playhead' % (lab_sec.upper() if lab_sec == 'Drop' else lab_sec))
        if sui.category == 'SUGGESTED' else '')
    chips_h = _chips_height(G, pad)
    y_chips = G.h - sec_h - pad - 18 * ui
    top = G.h - sec_h - chips_h - LEN_H * ui - 20 * ui
    items = [EMPTY] + [s['code'] for s in shots]
    cols, tw, th, lab_h, cell, vy, content, avail = _tile_grid(G, pad, len(items), top, bottom, area_key)
    sel_code = sui.get('pick', '')
    cur = SCM.selected(scene)[1] if scene.get('mixxer_song') else None
    from .shots import favourites
    favs = set(favourites())
    hz = LU.HOVER_Z.get(area_key)
    k_t = int(time.time() * FPS)
    for n, code in enumerate(items):
        r, cidx = divmod(n, cols)
        x0 = pad + cidx * (tw + pad)
        y1 = top - r * cell + vy
        y0 = y1 - th
        if y0 - lab_h > top or y1 < bottom:
            continue
        hov = hz is not None and hz.kind == 'lib_tile' and hz.d.get('code') == code
        if code == EMPTY:
            _empty_tile(G, x0, y0, x0 + tw, y1, hov)
            name = 'Empty Camera'
        else:
            t = texture(code)
            if t is None:
                G.rect(x0, y0, x0 + tw, y1, (0.07, 0.07, 0.075, 1.0))
                G.text(x0 + tw / 2, (y0 + y1) / 2, code, 9, DIM, align='CENTER', vcenter=True)
            else:
                tex, nf = t
                i = (k_t + 5 * n) % nf if sui.play or hov else nf // 3
                camstrip.draw_quads([(x0, y0, x0 + tw, y1, i / float(nf), 0.0, (i + 1) / float(nf), 1.0)], tex)
            s = shot_info(code) or {}
            name = '%s  %s' % (code, s.get('title', ''))
        on = cur is not None and ((code == EMPTY and cur.empty) or (code == cur.shot and not cur.empty and
                                                                    not cur.drum))
        if hov or code == sel_code or on:
            G.rrect_line(x0 - 1, y0 - 1, x0 + tw + 1, y1 + 1, 2 * ui, HI if hov else
                         (1.0, 0.86, 0.4, 0.95) if on else (1, 1, 1, 0.7), 1.6 if hov else 1.2)
        G.text_fit(x0 + 2 * ui, y0 - 11 * ui, name, 8, TEXT if code != EMPTY else (0.55, 0.95, 0.85, 1.0), tw - 4 * ui)
        za, zb = max(y0 - lab_h, bottom), min(y1, top)
        if zb > za:
            LU.add(area_key, x0, za, x0 + tw, zb, 'lib_tile', code=code)
        if code != EMPTY:                                   # the star: one of your favourites
            fav = code in favs
            sx, sy, sr = x0 + tw - 11 * ui, y1 - 11 * ui, 7.5 * ui
            if bottom < sy < top:
                hs = hz is not None and hz.kind == 'lib_star' and hz.d.get('code') == code
                if fav or hov or hs:
                    G.circle(sx, sy, sr + 3 * ui, (0.0, 0.0, 0.0, 0.55))
                    _star(G, sx, sy, sr, STAR_ON if fav else ((1, 1, 1, 0.95) if hs else (1, 1, 1, 0.6)),
                          filled=fav or hs)
                LU.add(area_key, sx - sr - 3 * ui, sy - sr - 3 * ui, sx + sr + 3 * ui, sy + sr + 3 * ui, 'lib_star',
                       code=code)
    # the categories, New Camera's length and the info line over the tiles scrolled under them
    G.rect(0, top, G.w, G.h, BG)
    _chips(G, area_key, sui, pad, True, y=y_chips)
    _len_row(G, area_key, scene, pad, G.h - sec_h - chips_h - LEN_H * ui + 4 * ui)
    G.text_fit(pad, top + 5 * ui, head, 8, DIM, G.w - 2 * pad)
    _scrollbar(G, top, bottom, vy, content, avail)
    return top


def _draw_lights(G, D, scene, area_key, sui, pad, sec_h, bottom):
    """The Lights section: the light groups (Drums first), New Lights' length, the presets, templates and kits."""
    from . import logicui as LU
    from .lights import blocks as LB
    ui = G.ui
    BG = (0.125, 0.128, 0.138, 1.0)
    items = light_items(sui)
    q = sui.search.strip()
    cats = _light_cats()
    chips_h = _rows_height(G, pad, cats)
    y_chips = G.h - sec_h - pad - 18 * ui
    top = G.h - sec_h - chips_h - LEN_H * ui - 20 * ui
    from .lights import catalog
    if q:
        head = '%d lights for "%s"' % (len(items), q)
    else:
        head = '%d lights  ·  %s' % (len(items), dict((k, d) for k, _l, d in catalog.GROUPS).get(sui.light_cat, ''))
    if catalog.engine() is None and sui.light_cat not in ('DRUMS',):
        head = 'The Beat Lights engine is not in this build yet'
    cols, tw, th, lab_h, cell, vy, content, avail = _tile_grid(G, pad, len(items), top, bottom, area_key)
    hz = LU.HOVER_Z.get(area_key)
    k_t = int(time.time() * FPS)
    sel = LB.selected(scene)[1] if hasattr(scene, 'mixxer_lights') else None
    pick = sui.get('lpick', '')
    for n, e in enumerate(items):
        r, cidx = divmod(n, cols)
        x0 = pad + cidx * (tw + pad)
        y1 = top - r * cell + vy
        y0 = y1 - th
        if y0 - lab_h > top or y1 < bottom:
            continue
        hov = hz is not None and hz.kind == 'lib_ltile' and hz.d.get('id') == e['id']
        _light_tile(G, e, x0, y0, x0 + tw, y1, hov, k_t, sui.play or hov)      # (all in step: the same beat)
        off = _light_off(scene, e['code'])
        if off:
            G.rect(x0, y0, x0 + tw, y1, (0.0, 0.0, 0.0, 0.6))
            G.text(x0 + tw / 2, (y0 + y1) / 2, off, 8, (1.0, 0.8, 0.6, 1.0), align='CENTER', vcenter=True)
        on = sel is not None and ((e['preset'] and sel.preset == e['preset']) or
                                  (not e['preset'] and not sel.preset and sel.code == e['code']))
        if hov or e['id'] == pick or on:
            G.rrect_line(x0 - 1, y0 - 1, x0 + tw + 1, y1 + 1, 2 * ui, HI if hov else
                         (1.0, 0.86, 0.4, 0.95) if on else (1, 1, 1, 0.7), 1.6 if hov else 1.2)
        G.text_fit(x0 + 2 * ui, y0 - 11 * ui, '%s  %s' % (e['id'], e['name']), 8,
                   (1.0, 0.86, 0.6, 1.0) if e['preset'] else TEXT, tw - 4 * ui)
        za, zb = max(y0 - lab_h, bottom), min(y1, top)
        if zb > za:
            LU.add(area_key, x0, za, x0 + tw, zb, 'lib_ltile', id=e['id'])
    G.rect(0, top, G.w, G.h, BG)
    _chip_row(G, area_key, cats, sui.light_cat if not q else '', 'lib_lcat', pad, y_chips, True, LIGHT_ON)
    _len_row(G, area_key, scene, pad, G.h - sec_h - chips_h - LEN_H * ui + 4 * ui, lights=True)
    G.text_fit(pad, top + 5 * ui, head, 8, DIM, G.w - 2 * pad)
    _scrollbar(G, top, bottom, vy, content, avail)
    return top


def _light_off(scene, code):
    """'No vocals' when the song lacks what a template can't do without (L12's vocals, L22's guitar), else ''."""
    from .lights import song as SG
    if code not in SG.NO_FALLBACK or not scene.get('mixxer_song'):
        return ''
    try:
        miss = SG.missing(scene, code)
    except Exception:
        return ''
    return ('No %s in this song' % ' or '.join(miss)) if miss else ''


def _bulb(G, cx, cy, r, col):
    """A small light bulb."""
    G.circle(cx, cy + 0.15 * r, r, col)
    G.rect(cx - 0.45 * r, cy - 1.05 * r, cx + 0.45 * r, cy - 0.55 * r, col)
    G.rect(cx - 0.35 * r, cy - 1.3 * r, cx + 0.35 * r, cy - 1.1 * r, col[:3] + (col[3] * 0.7,))


def _light_tile(G, e, x0, y0, x1, y1, hov, k, play):
    """A light's tile: its approved clip playing (lights/previews), else a ring of panels flashing on the beat."""
    from . import camstrip
    import math
    ui = G.ui
    t = light_texture(e['code'])
    if t is not None:
        tex, nf = t
        i = (k % nf) if play else nf // 3
        camstrip.draw_quads([(x0, y0, x1, y1, i / float(nf), 0.0, (i + 1) / float(nf), 1.0)], tex)
        return
    G.rect(x0, y0, x1, y1, (0.075, 0.072, 0.07, 1.0) if not hov else (0.10, 0.095, 0.09, 1.0))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2 + 2 * ui
    rx, ry = (x1 - x0) * 0.32, (y1 - y0) * 0.30
    beat = int(time.time() * 2.0) if play else 0                 # (a beat at 120 BPM)
    n = 8
    for j in range(n):
        a = 2 * math.pi * j / n
        lit = (j + beat) % 4 == 0 if e['group'] != 'K' else (j + beat) % 2 == 0
        G.circle(cx + rx * math.cos(a), cy + ry * math.sin(a), 3.2 * ui,
                 (1.0, 0.97, 0.9, 0.95) if lit else (0.32, 0.30, 0.28, 1.0))
    _bulb(G, cx, cy - 2 * ui, 6.5 * ui, (1.0, 0.86, 0.6, 0.95) if beat % 2 == 0 or not play else
          (0.55, 0.47, 0.33, 1.0))
    G.text(x0 + 5 * ui, y0 + 5 * ui, e['code'], 7.5, DIM)


def bpm_items(sui):
    """The BPM Cameras the library shows: the search's, else the group's (Favourites: your starred ones)."""
    q = sui.search.strip()
    if q:
        return BC.search(q)
    return BC.entries(sui.bpm_cat or 'ALL', bpm_favourites())


def bpm_favourites():
    """Your starred BPM Cameras (kept in the favourites file as 'BPM:<code>'), in the order they were starred."""
    from .shots import favourites
    return [BC.strip(c) for c in favourites() if BC.is_bpm(c)]


def _tempo_here(scene):
    """The song's tempo under the playhead (bpm), or None."""
    if not scene.get('mixxer_song'):
        return None
    try:
        G = SCM.grid(scene)
        return float(G.bpm_at(float(int(transport.bar_position(scene))), 4))
    except Exception:
        return None


def _draw_bpm(G, D, scene, area_key, sui, pad, sec_h, bottom):
    """The BPM Cameras section: the groups, New Camera's length, a tile per camera playing its preview (a fisheye one
    greyed unless the song renders in Cycles; one turned down in review at the tempo under the playhead says so)."""
    from . import camstrip
    from . import logicui as LU
    ui = G.ui
    BG = (0.125, 0.128, 0.138, 1.0)
    items = bpm_items(sui)
    q = sui.search.strip()
    cats = [(k, lab) for k, lab, _d in BC.GROUPS]
    chips_h = _rows_height(G, pad, cats)
    y_chips = G.h - sec_h - pad - 18 * ui
    top = G.h - sec_h - chips_h - LEN_H * ui - 20 * ui
    bpm = _tempo_here(scene)
    cyc = SCM.cycles(scene)
    if q:
        head = '%d BPM Cameras for "%s"' % (len(items), q)
    else:
        head = '%d BPM Cameras  ·  %s' % (len(items), dict((k, d) for k, _l, d in BC.GROUPS).get(sui.bpm_cat, ''))
    if bpm:
        head += '  ·  %d bpm under the playhead' % round(bpm)
    cols, tw, th, lab_h, cell, vy, content, avail = _tile_grid(G, pad, len(items), top, bottom, area_key)
    sel_code = sui.get('bpick', '')
    cur = SCM.selected(scene)[1] if scene.get('mixxer_song') else None
    favs = set(bpm_favourites())
    hz = LU.HOVER_Z.get(area_key)
    k_t = int(time.time() * FPS)
    for n, s in enumerate(items):
        code = s['code']
        r, cidx = divmod(n, cols)
        x0 = pad + cidx * (tw + pad)
        y1 = top - r * cell + vy
        y0 = y1 - th
        if y0 - lab_h > top or y1 < bottom:
            continue
        hov = hz is not None and hz.kind == 'lib_btile' and hz.d.get('code') == code
        t = bpm_texture(code)
        if t is None:
            G.rect(x0, y0, x0 + tw, y1, (0.07, 0.07, 0.075, 1.0))
            G.text(x0 + tw / 2, (y0 + y1) / 2, code, 9, DIM, align='CENTER', vcenter=True)
        else:
            tex, nf = t
            i = (k_t + 5 * n) % nf if sui.play or hov else nf // 3
            camstrip.draw_quads([(x0, y0, x0 + tw, y1, i / float(nf), 0.0, (i + 1) / float(nf), 1.0)], tex)
        fe = BC.is_fisheye(code)
        if fe and not cyc:                             # the fisheye ones: Cycles only
            G.rect(x0, y0, x0 + tw, y1, (0.0, 0.0, 0.0, 0.62))
            G.text(x0 + tw / 2, (y0 + y1) / 2, 'Fisheye: Cycles', 8, (0.85, 0.78, 1.0, 1.0), align='CENTER',
                   vcenter=True)
        elif bpm and BC.dropped(code, bpm):            # turned down in review at this tempo (by hand it still works)
            G.rrect(x0 + 3 * ui, y0 + 3 * ui, x0 + 3 * ui + G.width('not at %d bpm' % round(bpm), 7) + 8 * ui,
                    y0 + 15 * ui, 3 * ui, (0.0, 0.0, 0.0, 0.6))
            G.text(x0 + 7 * ui, y0 + 6 * ui, 'not at %d bpm' % round(bpm), 7, (1.0, 0.82, 0.6, 0.95))
        on = cur is not None and SCM.is_bpm(cur) and cur.bpmcam == code
        if hov or code == sel_code or on:
            G.rrect_line(x0 - 1, y0 - 1, x0 + tw + 1, y1 + 1, 2 * ui, HI if hov else
                         (1.0, 0.86, 0.4, 0.95) if on else (1, 1, 1, 0.7), 1.6 if hov else 1.2)
        G.text_fit(x0 + 2 * ui, y0 - 11 * ui, BC.label(code), 8, BPM_TEXT if not (fe and not cyc) else DIM,
                   tw - 4 * ui)
        za, zb = max(y0 - lab_h, bottom), min(y1, top)
        if zb > za:
            LU.add(area_key, x0, za, x0 + tw, zb, 'lib_btile', code=code)
        fav = code in favs                              # the star: one of your favourite BPM Cameras
        sx, sy, sr = x0 + tw - 11 * ui, y1 - 11 * ui, 7.5 * ui
        if bottom < sy < top:
            hs = hz is not None and hz.kind == 'lib_bstar' and hz.d.get('code') == code
            if fav or hov or hs:
                G.circle(sx, sy, sr + 3 * ui, (0.0, 0.0, 0.0, 0.55))
                _star(G, sx, sy, sr, STAR_ON if fav else ((1, 1, 1, 0.95) if hs else (1, 1, 1, 0.6)),
                      filled=fav or hs)
            LU.add(area_key, sx - sr - 3 * ui, sy - sr - 3 * ui, sx + sr + 3 * ui, sy + sr + 3 * ui, 'lib_bstar',
                   code=code)
    G.rect(0, top, G.w, G.h, BG)
    _chip_row(G, area_key, cats, sui.bpm_cat if not q else '', 'lib_bcat', pad, y_chips, True, SEC_ON['BPMCAMS'])
    _len_row(G, area_key, scene, pad, G.h - sec_h - chips_h - LEN_H * ui + 4 * ui)
    G.text_fit(pad, top + 5 * ui, head, 8, DIM, G.w - 2 * pad)
    _scrollbar(G, top, bottom, vy, content, avail)
    return top


BPM_TEXT = (0.86, 0.82, 1.0, 1.0)


# ====================================================================================== v31: Presets and Looks
STYLE_TEXT = (0.96, 0.86, 0.88, 1.0)


def style_items(sui, sec):
    """[(key, label, its kind (and artist), description)] the section shows: the search's, else the chip's (v32: the
    chips are kinds)."""
    from . import defaults, kinds
    from .viz import layers
    words = sui.search.strip().lower().split()
    out = []
    if sec == 'PRESETS':
        for lab, keys in kinds.preset_groups():
            if not words and sui.style_artist not in ('ALL', '', lab):
                continue
            for k in keys:
                label, artist, _i, desc, _s = defaults.PRESETS[k]
                out.append((k, label, '%s  ·  %s' % (lab, artist), desc))
    else:
        seen = set()
        for lab, keys in kinds.look_groups():
            if not words and sui.look_section not in ('ALL', '', lab):
                continue
            for k in keys:
                if k not in seen:
                    seen.add(k)
                    out.append((k, layers.LOOKS[k][0], lab, layers.LOOKS[k][1]))
    if words:
        out = [it for it in out if all(w in ' '.join(it).lower() for w in words)]
    return out


def _style_chips(sec):
    """v32: the chips are kinds (Tunnels, HUDs, Terrain ...), not artists (round 5)."""
    from . import kinds
    groups = kinds.preset_groups() if sec == 'PRESETS' else kinds.look_groups()
    return [('ALL', 'All')] + [(lab, lab) for lab, keys in groups]


def _draw_styles(G, D, scene, area_key, sui, pad, sec_h, bottom, sec):
    """The Presets (or Looks) section: chips by kind (v32), a tile per one playing its own render of a drop,
    the one built last outlined; a click builds it."""
    from . import camstrip
    from . import logicui as LU
    ui = G.ui
    BG = (0.125, 0.128, 0.138, 1.0)
    items = style_items(sui, sec)
    q = sui.search.strip()
    chips = _style_chips(sec)
    chips_h = _rows_height(G, pad, chips)
    y_chips = G.h - sec_h - pad - 18 * ui
    top = G.h - sec_h - chips_h - 20 * ui
    what = 'Presets' if sec == 'PRESETS' else 'Looks'
    head = ('%d %s for "%s"' % (len(items), what, q)) if q else '%d %s  ·  click one to build it on the song' % (
        len(items), what)
    cols, tw, th, lab_h, cell, vy, content, avail = _tile_grid(G, pad, len(items), top, bottom, area_key)
    cur = scene.get('mx_preset' if sec == 'PRESETS' else 'mx_look', '')
    pre = 'P:' if sec == 'PRESETS' else 'K:'
    hz = LU.HOVER_Z.get(area_key)
    k_t = int(time.time() * 8.0)
    for n, (key, label, group, _desc) in enumerate(items):
        r, cidx = divmod(n, cols)
        x0 = pad + cidx * (tw + pad)
        y1 = top - r * cell + vy
        y0 = y1 - th
        if y0 - lab_h > top or y1 < bottom:
            continue
        hov = hz is not None and hz.kind == 'lib_ptile' and hz.d.get('code') == key and hz.d.get('sec') == sec
        t = texture(pre + key)
        if t is None:
            G.rect(x0, y0, x0 + tw, y1, (0.07, 0.07, 0.075, 1.0))
            G.text_fit(x0 + 6 * ui, (y0 + y1) / 2, label, 9, DIM, tw - 12 * ui)
        else:
            tex, nf = t
            i = (k_t + 3 * n) % nf if sui.play or hov else 0
            camstrip.draw_quads([(x0, y0, x0 + tw, y1, i / float(nf), 0.0, (i + 1) / float(nf), 1.0)], tex)
        if hov or key == cur:
            G.rrect_line(x0 - 1, y0 - 1, x0 + tw + 1, y1 + 1, 2 * ui, HI if hov else (1.0, 0.86, 0.4, 0.95),
                         1.6 if hov else 1.2)
        G.text_fit(x0 + 2 * ui, y0 - 11 * ui, label, 8, STYLE_TEXT, tw - 4 * ui)
        za, zb = max(y0 - lab_h, bottom), min(y1, top)
        if zb > za:
            LU.add(area_key, x0, za, x0 + tw, zb, 'lib_ptile', code=key, sec=sec)
    G.rect(0, top, G.w, G.h, BG)
    cur_chip = '' if q else (sui.style_artist if sec == 'PRESETS' else sui.look_section) or 'ALL'
    _chip_row(G, area_key, chips, cur_chip, 'lib_pcat', pad, y_chips, True, SEC_ON[sec])
    G.text_fit(pad, top + 5 * ui, head, 8, DIM, G.w - 2 * pad)
    _scrollbar(G, top, bottom, vy, content, avail)
    return top


def apply_style(context, sec, key):
    """Build a Preset (or put on a Look) from its tile: the panels' own operator, then one undo step."""
    from . import logicui as LU
    try:
        if sec == 'PRESETS':
            bpy.ops.mixxer.apply_preset('EXEC_DEFAULT', key=key)
        else:
            bpy.ops.mixxer.apply_look('EXEC_DEFAULT', look=key)
    except Exception as e:
        context.scene.mixxer.status = 'Could not build %s: %s' % (key, e)
        return
    LU._undo(('Preset ' if sec == 'PRESETS' else 'Look ') + key)


def _empty_tile(G, x0, y0, x1, y1, hov):
    ui = G.ui
    G.rect(x0, y0, x1, y1, (0.10, 0.20, 0.19, 1.0) if not hov else (0.13, 0.26, 0.25, 1.0))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2 + 4 * ui
    s = min(x1 - x0, y1 - y0) * 0.16
    col = (0.55, 0.95, 0.85, 1.0)
    G.rrect(cx - 1.2 * s, cy - 0.7 * s, cx + 0.5 * s, cy + 0.7 * s, 0.25 * s, col)
    G.tri((cx + 0.5 * s, cy), (cx + 1.2 * s, cy + 0.6 * s), (cx + 1.2 * s, cy - 0.6 * s), col)
    G.text(cx, y0 + 8 * ui, 'no keys  ·  you place it', 7.5, (0.75, 0.95, 0.9, 0.9), align='CENTER')


def _info(G, area_key, scene, pad, h, sec='CAMERAS'):
    """The tile under the mouse: its name and what it does; else how to use the view."""
    from . import logicui as LU
    ui = G.ui
    hz = LU.HOVER_Z.get(area_key)
    code = hz.d.get('code') if hz is not None and hz.kind == 'lib_tile' else None
    lid = hz.d.get('id') if hz is not None and hz.kind == 'lib_ltile' else None
    bcode = hz.d.get('code') if hz is not None and hz.kind in ('lib_btile', 'lib_bstar') else None
    pkey = hz.d.get('code') if hz is not None and hz.kind == 'lib_ptile' and hz.d.get('sec') == sec else None
    from . import ui as UI
    nb = UI.newer_build()
    if nb:                                  # (the app was rebuilt while it was open: this first)
        G.text_fit(pad, h - 14 * ui, 'Mixxer was updated (build %s)' % nb, 8.5, (1.0, 0.62, 0.35, 1.0),
                   G.w - 2 * pad)
        G.text_fit(pad, h - 27 * ui, 'Quit Mixxer and open it again to use the new version', 7.5,
                   (1.0, 0.75, 0.55, 1.0), G.w - 2 * pad)
        return
    if pkey:                                # (v31: a Preset or a Look)
        it = next((x for x in style_items(bpy.context.window_manager.mixxer_shot_ui, sec) if x[0] == pkey), None)
        a = ('%s  ·  %s' % (it[1], it[2])) if it else pkey
        b = it[3] if it else ''
    elif bcode:
        bs = BC.shot(bcode) or {}
        bpm = _tempo_here(scene)
        a = '%s  ·  %s' % (BC.label(bcode), dict((k, lab) for k, lab, _d in BC.GROUPS).get(BC.group_of(bcode), ''))
        if BC.is_fisheye(bcode):
            a += '  ·  fisheye: renders in Cycles only' + ('' if SCM.cycles(scene) else ' (this song: EEVEE)')
        b = bs.get('what', '')
        if bpm:
            b = 'Here (%d bpm): %s  ·  %s' % (round(bpm), BC.tempo_text(bcode, bpm, transport.bpb(scene)), b)
            if BC.dropped(bcode, bpm):
                b = 'Turned down at this tempo in review  ·  ' + b
    elif lid:
        from .lights import catalog, presets
        p = presets.preset(lid)
        t = catalog.template(p[2] if p else lid)
        if p is not None:
            a = '%s  %s  ·  %s' % (p[0], p[1], ('%s %s' % (t['code'], t['name'])) if t else p[2])
            b = p[4]
        else:
            a = '%s  %s' % (lid, t['name'] if t else '')
            b = (t or {}).get('what', '')
    elif code == EMPTY:
        a = 'Empty Camera'
        b = 'A plain camera of its own with no keys or moves, showing what the song shows where you drop it: move it ' \
            'yourself (Inspector: Select It, Fly It)'
    elif code:
        s = shot_info(code) or {}
        a = shot_label(code) + ('  ·  %d frames' % s['frames'] if s.get('frames') else '')
        b = s.get('desc', '')
    elif sec == 'LIGHTS':
        from .lights import blocks as LB
        a = 'Drag lights onto the Lights track in the Tracks view'
        b = 'They come in %s long on a new light line where you drop them, synced to the song\'s beats  ·  ' \
            'double-click: at the playhead' % SCM.fmt_bars(LB.new_bars(scene))
    elif sec in ('PRESETS', 'LOOKS'):
        a = 'Click a %s to build it on the song' % ('Preset' if sec == 'PRESETS' else 'Look')
        b = 'Each tile is its own render of a drop  ·  Command-Z takes it back  ·  the search in the header finds ' \
            'them by name, artist or what they do'
    elif sec == 'BPMCAMS':
        a = 'Drag a BPM Camera onto the camera lines in the Tracks view'
        b = 'Built from the song\'s beats where you drop it (any tempo, tempo changes too), %s  ·  every change in ' \
            'motion on a beat  ·  double-click: at the playhead' % SCM.new_bars_text(scene, adj=False)
    else:
        a = 'Drag a shot onto the camera lines in the Tracks view'
        b = 'It comes in %s long on a new line, in a colour of its own, where you drop it  ·  Shift-drop onto a ' \
            'camera: it gets the shot  ·  double-click: at the playhead' % SCM.new_bars_text(scene, adj=False)
    G.text_fit(pad, h - 14 * ui, a, 8.5, TEXT, G.w - 2 * pad)
    G.text_fit(pad, h - 27 * ui, b, 7.5, DIM, G.w - 2 * pad)


def _float_tile(G, dg):
    """The shot (or the lights) being dragged, under the mouse while it is still over this view."""
    ui = G.ui
    from . import camstrip
    x, y = dg['rx'], dg['ry']
    if not (0 <= x <= G.w and 0 <= y <= G.h):
        return
    w = 112 * ui
    h = w * 126.0 / 224.0
    x0, y0 = x - w / 2, y - h - 6 * ui
    code = dg['code']
    if dg.get('lights'):
        from .lights import catalog
        e = next((e_ for e_ in catalog.entries('ALL') if e_['id'] == code), None)
        if e is not None:
            _light_tile(G, e, x0, y0, x0 + w, y0 + h, True, int(time.time() * FPS), True)
    elif code == EMPTY:
        _empty_tile(G, x0, y0, x0 + w, y0 + h, True)
    else:
        t = TEX.get('B:' + BC.strip(code)) if BC.is_bpm(code) else TEX.get(code)
        if t is not None:
            tex, nf = t
            i = int(time.time() * FPS) % nf
            camstrip.draw_quads([(x0, y0, x0 + w, y0 + h, i / float(nf), 0.0, (i + 1) / float(nf), 1.0)], tex)
    G.rrect_line(x0, y0, x0 + w, y0 + h, 2 * ui, LIGHT_ON if dg.get('lights') else HI, 1.5)


# ====================================================================================== the mouse
def _tracks_area(context, wx, wy):
    """The Tracks view under window point (wx, wy): (area, region x, region y), or (None, 0, 0)."""
    win = context.window
    if win is None:
        return None, 0, 0
    for a in win.screen.areas:
        if a.type != 'NODE_EDITOR' or not (a.x <= wx < a.x + a.width and a.y <= wy < a.y + a.height):
            continue
        t = getattr(a.spaces.active, 'node_tree', None)
        if t is None or getattr(t, 'bl_idname', '') != av.TREE or t.mx_mode != 'TRACKS':
            return None, 0, 0
        reg = next((r for r in a.regions if r.type == 'WINDOW'), None)
        if reg is None:
            return None, 0, 0
        return a, wx - reg.x, wy - reg.y
    return None, 0, 0


def press(context, event, ak, z):
    from . import logicui as LU
    sui = context.window_manager.mixxer_shot_ui
    k = z.kind
    if k == 'lib_star':
        from .shots import is_favourite, set_favourite
        code = z.d['code']
        on = not is_favourite(code)
        set_favourite(code, on)
        context.scene.mixxer.status = '%s %s' % (shot_label(code), 'is one of your favourites' if on else
                                                 'is no longer a favourite')
        LU._redraw(context)
        _tag()
        return None
    if k == 'lib_cat':
        sui.search = ''
        sui.category = z.d['key']
        VIEWS.setdefault(ak, {})['vy'] = 0.0
        LU._redraw(context)
        return None
    if k == 'lib_len':
        sc = context.scene
        n = int(z.d['n'])
        sc.mixxer_shots.new_bars = str(n)
        sc.mixxer.status = 'New cameras: %s long (a shot dropped in, + or a double-click); drag a camera\'s end for ' \
                           'more or less' % SCM.fmt_bars(n)
        LU._undo('new camera length')
        LU._redraw(context)
        av.tag_scopes()
        return None
    if k == 'lib_tile':
        sui['pick'] = z.d['code']
        _tag()
        return {'kind': 'lib_drag', 'code': z.d['code'], 'wx': event.mouse_x, 'wy': event.mouse_y, 'moved': False,
                'rx': None, 'ry': None, 'over': None, 'info': None}
    if k == 'lib_sec':
        sui.search = ''
        sui.section = z.d['key']
        VIEWS.setdefault(ak, {})['vy'] = 0.0
        LU._redraw(context)
        _tag()
        return None
    if k == 'lib_lcat':
        sui.search = ''
        sui.light_cat = z.d['key']
        VIEWS.setdefault(ak, {})['vy'] = 0.0
        LU._redraw(context)
        return None
    if k == 'lib_llen':
        sc = context.scene
        n = int(z.d['n'])
        sc.mixxer_lights.new_bars = str(n)
        sc.mixxer.status = 'New lights: %s long (a preset dropped in, + or a double-click); drag an end for more or ' \
                           'less' % SCM.fmt_bars(n)
        LU._undo('new lights length')
        LU._redraw(context)
        av.tag_scopes()
        return None
    if k == 'lib_ltile':
        sui['lpick'] = z.d['id']
        _tag()
        return {'kind': 'lib_drag', 'code': z.d['id'], 'lights': True, 'wx': event.mouse_x, 'wy': event.mouse_y,
                'moved': False, 'rx': None, 'ry': None, 'over': None, 'info': None}
    if k == 'lib_bcat':
        sui.search = ''
        sui.bpm_cat = z.d['key']
        VIEWS.setdefault(ak, {})['vy'] = 0.0
        LU._redraw(context)
        return None
    if k == 'lib_bstar':
        from .shots import is_favourite, set_favourite
        key = BC.PREFIX + z.d['code']
        on = not is_favourite(key)
        set_favourite(key, on)
        context.scene.mixxer.status = '%s %s' % (BC.label(z.d['code']), 'is one of your favourite BPM Cameras' if
                                                 on else 'is no longer a favourite')
        LU._redraw(context)
        _tag()
        return None
    if k == 'lib_pcat':                    # (v31: the Presets' artists, the Looks' sections)
        sui.search = ''
        if sui.section == 'PRESETS':
            sui.style_artist = z.d['key']
        else:
            sui.look_section = z.d['key']
        VIEWS.setdefault(ak, {})['vy'] = 0.0
        LU._redraw(context)
        return None
    if k == 'lib_ptile':                   # (v31: a click builds it)
        apply_style(context, z.d.get('sec', sui.section), z.d['code'])
        LU._redraw(context)
        _tag()
        return None
    if k == 'lib_btile':
        code = z.d['code']
        sui['bpick'] = code
        _tag()
        if not SCM.bpm_usable(context.scene, code):
            context.scene.mixxer.status = '%s is a fisheye: it renders in Cycles only (Render Properties › Render ' \
                                          'Engine: Cycles to use it)' % BC.label(code)
            return None
        return {'kind': 'lib_drag', 'code': BC.PREFIX + code, 'wx': event.mouse_x, 'wy': event.mouse_y,
                'moved': False, 'rx': None, 'ry': None, 'over': None, 'info': None}
    return None


def drag(context, event, ak, st):
    from . import camlines_ui
    from . import logicui as LU
    ui = av._ui_scale(context)
    wx, wy = event.mouse_x, event.mouse_y
    st['moved'] = st['moved'] or abs(wx - st['wx']) > 6 * ui or abs(wy - st['wy']) > 6 * ui
    st['rx'], st['ry'] = event.mouse_region_x, event.mouse_region_y
    if not st['moved']:
        return
    a, rx, ry = _tracks_area(context, wx, wy)
    old = st.get('over')
    info = None
    mod = _drop_module(st)
    if a is not None and context.scene.get('mixxer_song'):
        info = mod.drop_target(context, a.as_pointer(), rx, ry, shift=event.shift)
    camlines_ui.LIB.clear()
    _lights_ui().LIB.clear()
    if a is not None and info is not None:
        mod.LIB[a.as_pointer()] = {'code': st['code'], 'target': info, 't': time.time()}
        a.tag_redraw()
    st['over'] = a.as_pointer() if a is not None else None
    st['info'] = info
    if old is not None and old != st['over']:
        av.tag_scopes()
    try:
        context.window.cursor_modal_set('HAND' if info is not None else 'DEFAULT')
    except Exception:
        pass
    LU.DRAG[ak] = st
    context.area.tag_redraw()


def _lights_ui():
    from . import lightlines_ui
    return lightlines_ui


def _drop_module(st):
    """Where a tile dragged out of the library lands: the light lines (Lights) or the camera lines (a shot)."""
    if st.get('lights'):
        return _lights_ui()
    from . import camlines_ui
    return camlines_ui


def release(context, event, ak, st, cancel=False):
    from . import camlines_ui
    from . import logicui as LU
    LU.DRAG.pop(ak, None)
    camlines_ui.LIB.clear()
    _lights_ui().LIB.clear()
    try:
        context.window.cursor_modal_restore()
    except Exception:
        pass
    if cancel or not st.get('moved'):
        av.tag_scopes()
        return
    mod = _drop_module(st)
    a, rx, ry = _tracks_area(context, event.mouse_x, event.mouse_y)
    info = mod.drop_target(context, a.as_pointer(), rx, ry, shift=event.shift) if a is not None else None
    if info is None:
        context.scene.mixxer.status = ('Drop the lights on the Lights track' if st.get('lights') else
                                       'Drop the shot on the camera tracks') + ' in the Tracks view'
        av.tag_scopes()
        return
    mod.drop(context, info, st['code'])
    av.tag_scopes()


def double(context, event, ak, z):
    if z.kind == 'lib_ltile':
        _lights_ui().add_at_playhead(context, z.d['id'])
        return True
    if z.kind == 'lib_btile':
        if SCM.bpm_usable(context.scene, z.d['code']):
            add_at_playhead(context, BC.PREFIX + z.d['code'])
        return True
    if z.kind != 'lib_tile':
        return z.kind in ('lib_cat', 'lib_lane', 'lib_star', 'lib_len', 'lib_sec', 'lib_lcat', 'lib_llen', 'lib_bcat',
                          'lib_bstar', 'lib_ptile', 'lib_pcat')
    add_at_playhead(context, z.d['code'])
    return True


def add_at_playhead(context, code, line=None):
    from . import camlines_ui
    sc = context.scene
    if not sc.get('mixxer_song'):
        return -1
    return camlines_ui.cam_add(context, transport.bar_position(sc), line=line, code=None if code == EMPTY else code,
                               empty=code == EMPTY)


def give_selected(context, code):
    """The selected camera gets this shot (or becomes an Empty Camera)."""
    from . import camlines_ui
    sc = context.scene
    it = SCM.selected(sc)[1]
    if it is None:
        sc.mixxer.status = 'Select a camera first'
        return -1
    return camlines_ui.drop(context, dict(kind='clip', uid=it.uid, bar=it.b0), code)


def context_menu(context, event, ak, z):
    from . import logicui as LU
    if z.kind == 'lib_ltile':
        LU.MENU['lib_light'] = z.d['id']
        context.window_manager.mixxer_shot_ui['lpick'] = z.d['id']
        bpy.ops.wm.call_menu(name='MIXXER_MT_light_tile')
        return True
    if z.kind == 'lib_btile':
        LU.MENU['lib_code'] = BC.PREFIX + z.d['code']
        context.window_manager.mixxer_shot_ui['bpick'] = z.d['code']
        bpy.ops.wm.call_menu(name='MIXXER_MT_shot_tile')
        return True
    if z.kind != 'lib_tile':
        return False
    LU.MENU['lib_code'] = z.d['code']
    context.window_manager.mixxer_shot_ui['pick'] = z.d['code']
    bpy.ops.wm.call_menu(name='MIXXER_MT_shot_tile')
    return True


def wheel(context, ak, steps):
    ui = av._ui_scale(context)
    v = VIEWS.setdefault(ak, {'vy': 0.0})
    v['vy'] = max(0.0, min(v.get('vy', 0.0) + steps * 40 * ui, max(0.0, v.get('content', 0.0) - v.get('avail', 0.0))))
    context.area.tag_redraw()
    return True


def pan(context, ak, dy):
    v = VIEWS.setdefault(ak, {'vy': 0.0})
    v['vy'] = max(0.0, min(v.get('vy', 0.0) + dy, max(0.0, v.get('content', 0.0) - v.get('avail', 0.0))))
    context.area.tag_redraw()


# ====================================================================================== the tile's menu
class MIXXER_OT_shot_tile(bpy.types.Operator):
    """A shot from the Shots view: a camera at the playhead (on a line of its own, or on the selected line), or the
    selected camera gets it"""
    bl_idname = 'mixxer.shot_tile'
    bl_label = 'Use Shot'
    bl_options = {'REGISTER', 'UNDO'}
    code: bpy.props.StringProperty(default='', options={'SKIP_SAVE'})
    where: bpy.props.EnumProperty(items=[('NEW', 'At the Playhead', 'A new camera at the playhead on a line of its own'),
                                         ('LINE', 'On the Selected Line', 'A new camera at the playhead on the selected '
                                                                         'camera line'),
                                         ('SELECTED', 'The Selected Camera', 'The selected camera gets this shot')],
                                  default='NEW', options={'SKIP_SAVE'})

    def execute(self, context):
        from . import logicui as LU
        code = self.code or LU.MENU.get('lib_code', '')
        if not code:
            return {'CANCELLED'}
        sc = context.scene
        if self.where == 'SELECTED':
            ok = give_selected(context, code) >= 0
        elif self.where == 'LINE':
            ls = SCM.line_selection(sc)
            ok = add_at_playhead(context, code, line=ls[-1] if ls else None) >= 0
        else:
            ok = add_at_playhead(context, code) >= 0
        return {'FINISHED'} if ok else {'CANCELLED'}


class MIXXER_MT_shot_tile(bpy.types.Menu):
    bl_label = 'Shot'
    bl_idname = 'MIXXER_MT_shot_tile'

    def draw(self, context):
        from . import logicui as LU
        LU.SEEN['shot_tile'] = time.time()
        L = self.layout
        sc = context.scene
        code = LU.MENU.get('lib_code', '')
        bpm = BC.is_bpm(code)
        L.label(text='Empty Camera' if code == EMPTY else BC.label(code) if bpm else shot_label(code),
                icon='VIEW_CAMERA')
        ok = not bpm or SCM.bpm_usable(sc, code)
        if not ok:
            L.label(text='A fisheye: renders in Cycles only', icon='INFO')
        for where, lab, ic in (('NEW', 'New Camera at the Playhead (a line of its own)', 'ADD'),
                               ('LINE', 'New Camera at the Playhead on the Selected Line', 'SEQUENCE'),
                               ('SELECTED', 'Give It to the Selected Camera', 'FILE_REFRESH')):
            row = L.row()
            row.enabled = ok
            if where == 'LINE':
                row.enabled = ok and bool(SCM.line_selection(sc))
            if where == 'SELECTED':
                row.enabled = ok and SCM.selected(sc)[1] is not None
            op = row.operator('mixxer.shot_tile', text=lab, icon=ic)
            op.code, op.where = code, where
        if bpm:
            from .shots import is_favourite
            L.separator()
            fav = is_favourite(code)
            op = L.operator('mixxer.bpm_fav', text='Unstar (No Longer a Favourite)' if fav else
                            'Star: One of My Favourites', icon='SOLO_ON' if fav else 'SOLO_OFF')
            op.code = code
        elif code != EMPTY:
            from .shots import is_favourite
            L.separator()
            fav = is_favourite(code)
            L.operator('mixxer.shot_fav', text='Unstar (No Longer a Favourite)' if fav else 'Star: One of My Favourites',
                       icon='SOLO_ON' if fav else 'SOLO_OFF').code = code


CLASSES = [MIXXER_OT_shot_tile, MIXXER_MT_shot_tile]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    T['timer'] = False
    clear()
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
