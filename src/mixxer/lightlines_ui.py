"""The Lights track in the Studio's Tracks view, under the camera tracks (the data: lights/blocks.py). It works like
the camera tracks, a layers panel, except that the layers add up: where lights on different lines overlap, all of
them play (on one flash cap), where with cameras the one that started last is on.

  Lights    the top row: every line's lights as a thin layer of its own (what plays together, stacked) and where
            they hit along the song (tall ticks: big hits, short: small ones). + adds lights at the playhead on a
            line of their own, the triangle shows or hides the lines, S / M / L sizes the light tracks. A preset
            dragged from the library (Lights) onto it starts a new line on top.
  groups    a folder of light lines: the triangle opens it (closed: one row with all of its lights, a thin row per
            line), M mutes it; drag its header to move it, double-click to rename it.
  lines     the light blocks on bars, in their line's colour, each named by its preset or template and pace, its hits
            as ticks. Drag a block along the bars or onto another line (Option: a copy, Control: by beats), its ends
            for longer or shorter; click to select (Command: more); drag over empty space: select the lights in the
            box (Shift / Command: add them); double-click: the Inspector; Delete: remove; right-click: presets,
            template, pace, trigger, length, split, remove. On empty space: + (or double-click) for lights there. A
            line's header: click to select it (Command: more), drag it up or down (into or out of a group), M mutes
            it, + adds lights at the playhead on it; Command-G groups the selected lines.
"""
import time

import bpy

from . import audioview as av
from . import camlines_ui as CL
from . import sectioncams as SCM
from . import transport
from .lights import blocks as LB

AMBER = (1.0, 0.80, 0.42, 1.0)
GROUP_COLOR = (0.78, 0.66, 0.46)
ROW_KINDS = ('lights', 'lightgroup', 'lightline')
ZONES = ('lt_block', 'lt_edge', 'lt_gap', 'lt_gap_add', 'lt_add_here', 'lt_toggle', 'lt_head', 'lt_lane', 'lt_size',
         'lt_group_head', 'lt_group_toggle', 'lt_group_mute', 'lt_group_lane', 'lt_line_head', 'lt_line_mute',
         'lt_line_add')
DRAGS = ('lt_move', 'lt_edge')
DRAG_KINDS = DRAGS + ('lt_marquee', 'lt_line_move', 'lt_group_move')
LIB = {}                          # Tracks area -> lights being dragged in from the library (drawn as a ghost)
DEFAULT_PRESET = 'D4'             # + without a preset picked: Kick & Snare


def _nl(sc):
    return SCM.fmt_bars(LB.new_bars(sc))


HINTS = {
    'lt_block': 'Lights: drag along the bars or onto another line (Option: a copy, Control: by beats)  ·  '
                'Command-click: select more  ·  double-click: the Inspector  ·  right-click: presets, pace, length  ·  '
                'Delete: remove',
    'lt_edge': 'Drag the end: longer or shorter, on the bars (Control: by beats)',
    'lt_gap': lambda sc: 'Drag: select the lights in the box (Shift: add to them)  ·  click: select the line  ·  '
                         'double-click or +: %s of lights here  ·  right-click: more' % _nl(sc),
    'lt_gap_add': lambda sc: '%s of lights here on this line (drag an end for more or less)' % _nl(sc),
    'lt_add_here': lambda sc: '%s of lights at the playhead on a line of their own' % _nl(sc),
    'lt_toggle': 'Show / hide the light lines',
    'lt_size': 'Light tracks\' size: small, medium, large',
    'lt_head': 'Lights: Beat Lights on the song\'s beats and stems  ·  every line is a layer: where they overlap, all '
               'of them play  ·  drag a preset from the library\'s Lights  ·  right-click: more',
    'lt_lane': 'Every line\'s lights, stacked (they play together), and where they hit (tall: big hits, short: small)  '
               '·  drop a preset here: a new line on top  ·  double-click: lights here',
    'lt_group_head': 'Light group: click to select its lines  ·  drag to move it  ·  double-click: rename  ·  '
                     'right-click: more',
    'lt_group_toggle': 'Open / close the group (closed: one row with all of its lights)',
    'lt_group_mute': 'Mute the group: its lights are left out',
    'lt_group_lane': 'Light group  ·  double-click: open / close',
    'lt_line_head': 'Light line: click to select it (Command: more)  ·  drag up / down, into or out of a group  ·  '
                    'double-click: rename  ·  right-click: group, move, delete  ·  Command-G: group the selected lines',
    'lt_line_mute': 'Mute this line: its lights are left out',
    'lt_line_add': lambda sc: '%s of lights at the playhead on this line' % _nl(sc),
}


# ====================================================================================== rows
def rows(scene):
    """The Lights rows of the track list, top to bottom: [(kind, key)]: the Lights track, then (while it is open)
    each group's header and each line (a closed group: its header only)."""
    lt = getattr(scene, 'mixxer_lights', None)
    if lt is None or not scene.get('mixxer_song') or scene.get('mx_live'):
        return []
    out = [('lights', 'lights')]
    if not lt.open:
        return out
    groups = {g.uid: g for g in lt.groups}
    seen = set()
    for ln in lt.lines:
        g = groups.get(ln.group)
        if g is not None:
            if g.uid not in seen:
                seen.add(g.uid)
                out.append(('lightgroup', g.uid))
            if not g.open:
                continue
        out.append(('lightline', ln.uid))
    return out


def row_height(scene, kind, key, lh, ui):
    """A light row's height: the tracks' height times the light tracks' size (S / M / L), the Lights track a little
    taller, an open group's header thin, a closed group's row a thin row per line."""
    lt = scene.mixxer_lights
    size = lt.lane_size if lt.lane_size in LB.LANE_H else 'M'
    k = LB.LANE_H[size]
    lo_m, lo_l = LB.LANE_MIN[size]
    line_h = max(lo_l * ui, lh * k)
    if kind == 'lights':
        return max(lo_m * ui, lh * k * 1.1)
    if kind == 'lightgroup':
        g = LB.group_by_uid(scene, key)[1]
        if g is not None and g.open:
            return 24 * ui
        n = sum(1 for ln in lt.lines if ln.group == key)
        return min(3.0 * line_h, max(line_h, n * 12.0 * ui + 8 * ui))
    return line_h


# ====================================================================================== drawing
class _Ctx:
    """What the painters share in one redraw."""


def ctx(c):
    lc = getattr(c, 'lights', None)
    if lc is not None:
        return lc
    from . import logicui as LU
    sc = c.scene
    lc = _Ctx()
    lc.lt = sc.mixxer_lights
    lc.items = {it.uid: it for it in lc.lt.blocks}
    lc.sel = set(LB.selection(sc))
    lc.active = int(sc.get(LB.SEL, -1))
    lc.lcol = {ln.uid: SCM.LINE_COLORS[SCM.color_id(ln, i)] for i, ln in enumerate(lc.lt.lines)}
    gm = {g.uid for g in lc.lt.groups if g.mute}
    lc.muted = {ln.uid: bool(ln.mute or ln.group in gm) for ln in lc.lt.lines}
    lc.drag = LU.DRAG.get(c.ak) or {}
    lc.hz = LU.HOVER_Z.get(c.ak)
    lc.mxy = LU.HOVER_XY.get(c.ak)
    lc.lsel = set(LB.line_selection(sc))
    try:
        from .lights import build
        lc.hits = build.hits_by_block(sc)
    except Exception:
        lc.hits = {}
    c.lights = lc
    return lc


def line_color(lc, luid):
    return lc.lcol.get(luid, SCM.LINE_COLORS[0])


def block_label(sc, it):
    """'D1 Kick Pump · 120' (Auto: the pace it runs at there)."""
    from .lights import catalog
    name = catalog.name_of(it.code, it.preset)
    tag = it.preset or it.code
    pace = it.pace
    from .lights import build
    if pace == 'AUTO':
        try:
            pace = 'Auto %d' % build.pace_of(sc, it)
        except Exception:
            pace = 'Auto'
    trig = ''
    if it.trigger != 'OWN' and build.takes_trigger(it.code):
        trig = '  ·  on %s' % dict((k, v) for k, v, _d in LB.TRIGGER_ITEMS).get(it.trigger, it.trigger)
    return '%s  %s  ·  %s%s' % (tag, name, pace, trig)


def draw_lane(c, kind, key, y0, y1):
    if kind == 'lights':
        _master_lane(c, y0, y1)
    elif kind == 'lightgroup':
        _group_lane(c, key, y0, y1)
    else:
        _line_lane(c, key, y0, y1)


def _master_lane(c, y0, y1):
    """What plays: every line's lights as a thin layer of its own, stacked top to bottom like the lines (where they
    overlap, they all play), then where the lights hit along the song (tall ticks: big hits, short: small)."""
    from . import logicui as LU
    G, ui, sc = c.G, c.G.ui, c.scene
    lc = ctx(c)
    G.rect(c.X0, y0, c.X1, y1, (0.128, 0.124, 0.118, 1.0))
    LU.add(c.ak, c.X0, y0, c.X1, y1, 'lt_lane')
    if not len(lc.lt.blocks):
        G.text_fit(c.X0 + 8 * ui, (y0 + y1) / 2 - 4 * ui, 'No lights yet: drag a preset from the library\'s '
                   'Lights (Drums: the kick, the snare, the hats ...)', 8, CL.TH_DIM, c.X1 - c.X0 - 16 * ui)
        return
    order = {ln.uid: i for i, ln in enumerate(lc.lt.lines)}
    n = max(1, len(order))
    lay_h = min(0.45 * (y1 - y0), n * 4.0 * ui)
    sh = lay_h / n
    top = y1 - 3 * ui
    for it in lc.lt.blocks:
        x = CL._xs(c, it.b0, it.b1)
        k = order.get(it.line)
        if x is None or k is None:
            continue
        rgb = line_color(lc, it.line)
        a = 0.30 if lc.muted.get(it.line) else 0.9
        ya = top - (k + 1) * sh
        G.rect(x[0] + 1, ya + (0.5 if sh > 2.5 else 0.0), x[1] - 1, ya + sh, rgb + (a,))
    tick_top = top - lay_h - 2 * ui
    sf, fps = transport.start_frame(sc), transport.fps(sc)
    big, small = [], []
    seen = set()
    for uid, hits in lc.hits.items():
        it = lc.items.get(uid)
        if it is None or lc.muted.get(it.line):
            continue
        for f, kind in hits:
            if f in seen:
                continue
            t = (f - sf) / fps
            if not (c.t0 <= t <= c.t1):
                continue
            x = c.xt(t)
            if str(kind).startswith('big'):
                seen.add(f)
                big += [(x, y0 + 3 * ui), (x, tick_top)]
            else:
                small += [(x, y0 + 3 * ui), (x, y0 + 3 * ui + 0.4 * (tick_top - y0 - 3 * ui))]
    if small and (c.t1 - c.t0) < 90.0:
        G.segs(small, (1.0, 0.93, 0.80, 0.30))
    G.segs(big, (1.0, 0.95, 0.85, 0.85))


def _group_lane(c, gid, y0, y1):
    """An open group: where its lights are (thin bars in their lines' colours); closed: all of its lights, a thin
    row per line (they play together), each one you can click, drag and resize (it stays on its own line)."""
    from . import logicui as LU
    G, ui, sc = c.G, c.G.ui, c.scene
    lc = ctx(c)
    g = LB.group_by_uid(sc, gid)[1]
    if g is None:
        return
    mine = [ln.uid for ln in lc.lt.lines if ln.group == gid]
    G.rect(c.X0, y0, c.X1, y1, (0.170, 0.164, 0.154, 1.0))
    LU.add(c.ak, c.X0, y0, c.X1, y1, 'lt_group_lane', group=gid)
    if g.open:
        for it in lc.lt.blocks:
            if it.line not in mine:
                continue
            x = CL._xs(c, it.b0, it.b1)
            if x is not None:
                rgb = line_color(lc, it.line)
                G.rect(x[0] + 1, y0 + 9 * ui, x[1] - 1, y0 + 14 * ui, rgb + (0.35 if g.mute else 0.8,))
        return
    n = max(1, len(mine))
    sh = (y1 - y0 - 4 * ui) / n
    for k, luid in enumerate(mine):
        ra = y1 - 2 * ui - (k + 1) * sh
        for it in lc.lt.blocks:
            if it.line != luid:
                continue
            x = CL._xs(c, it.b0, it.b1)
            if x is not None:
                _mini_block(c, lc, it, x[0], x[1], ra, ra + sh)


def _mini_block(c, lc, it, xa, xe, y0, y1):
    """A light block in a closed group's thin row: its line's colour, its name if it fits, its big hits."""
    from . import logicui as LU
    G, ui, sc = c.G, c.G.ui, c.scene
    rgb = line_color(lc, it.line)
    muted = lc.muted.get(it.line, False)
    k = CL.BAR_K
    col = (rgb[0] * k, rgb[1] * k, rgb[2] * k, 0.95)
    if muted:
        col = CL._muted_col(col)
    G.rect(xa + 1, y0 + 0.5, xe - 1, y1 - 0.5, col)
    sf, fps = transport.start_frame(sc), transport.fps(sc)
    hb = []
    for f, kind in lc.hits.get(it.uid, ()):
        if not str(kind).startswith('big'):
            continue
        t = (f - sf) / fps
        if c.t0 <= t <= c.t1:
            x = c.xt(t)
            if xa + 1 < x < xe - 1:
                hb += [(x, y0 + 1), (x, y1 - 1)]
    G.segs(hb, (1.0, 0.96, 0.88, 0.5 if not muted else 0.25))
    if it.uid in lc.sel:
        G.rrect_line(xa + 1, y0, xe - 1, y1, 1.5 * ui, (1, 1, 1, 0.9 if it.uid == lc.active else 0.6), 1.2)
    if y1 - y0 >= 11 * ui and xe - xa > 40 * ui:
        G.text_fit(xa + 4 * ui, (y0 + y1) / 2 - 3.5 * ui, block_label(sc, it), 7, (1, 1, 1, 0.9),
                   xe - xa - 8 * ui)
    LU.add(c.ak, xa, y0, xe, y1, 'lt_block', uid=it.uid, line=it.line)


def _line_lane(c, luid, y0, y1):
    from . import logicui as LU
    G, sc = c.G, c.scene
    lc = ctx(c)
    i, ln = LB.line_by_uid(sc, luid)
    if ln is None:
        return
    G.rect(c.X0, y0, c.X1, y1, (0.162, 0.158, 0.152, 1.0) if luid not in lc.lsel else (0.19, 0.185, 0.175, 1.0))
    LU.add(c.ak, c.X0, y0, c.X1, y1, 'lt_gap', line=luid)
    for it in lc.lt.blocks:
        if it.line != luid:
            continue
        x = CL._xs(c, it.b0, it.b1)
        if x is None:
            continue
        _block_box(c, lc, it, x[0], x[1], y0, y1)
    _gap_plus(c, lc, luid, y0, y1)


def _block_box(c, lc, it, xa, xe, y0, y1):
    """A light block: its line's colour, its name and pace, its hits as ticks, its ends."""
    from . import logicui as LU
    G, ui, sc = c.G, c.G.ui, c.scene
    uid = it.uid
    dg = lc.drag
    moving = dg.get('kind') in DRAGS and uid in (dg.get('uids') or [dg.get('uid')]) and dg.get('moved') and \
        not dg.get('copy')
    rgb = line_color(lc, it.line)
    muted = lc.muted.get(it.line, False)
    k = CL.FILL_K
    col = (rgb[0] * k, rgb[1] * k, rgb[2] * k, 0.95)
    bar = (rgb[0] * CL.BAR_K, rgb[1] * CL.BAR_K, rgb[2] * CL.BAR_K, 1.0)
    edge = rgb + (0.9,)
    if muted:
        col, bar, edge = CL._muted_col(col), CL._muted_col(bar), CL._muted_col(edge)
    G.rrect(xa + 1, y0 + 2 * ui, xe - 1, y1 - 2 * ui, 3 * ui, col)
    lab_h = 13 * ui
    G.rect(xa + 2, y1 - lab_h - 1 * ui, xe - 2, y1 - 3 * ui, bar)
    # its hits: big ones tall, small ones short (from the plan built for it)
    sf, fps = transport.start_frame(sc), transport.fps(sc)
    hb, hs = [], []
    for f, kind in lc.hits.get(uid, ()):
        t = (f - sf) / fps
        if not (c.t0 <= t <= c.t1):
            continue
        x = c.xt(t)
        if not (xa + 1 < x < xe - 1):
            continue
        if str(kind).startswith('big'):
            hb += [(x, y0 + 4 * ui), (x, y1 - lab_h - 3 * ui)]
        else:
            hs += [(x, y0 + 4 * ui), (x, y0 + 4 * ui + 0.4 * (y1 - y0 - lab_h - 7 * ui))]
    if hs and xe - xa > 2 * len(hs) / 2:
        G.segs(hs, (1.0, 0.95, 0.85, 0.35))
    G.segs(hb, (1.0, 0.96, 0.88, 0.85 if not muted else 0.4))
    c3 = tuple(it.color)
    if any(abs(a - b) > 0.02 for a, b in zip(c3, LB.WHITE)):
        G.rect(xa + 2, y0 + 2 * ui, xe - 2, y0 + 4 * ui, c3 + (0.95,))
    sel = uid in lc.sel
    if sel:
        G.rrect_line(xa + 1, y0 + 2 * ui, xe - 1, y1 - 2 * ui, 3 * ui, (1, 1, 1, 0.9 if uid == lc.active else 0.6),
                     1.6 if uid == lc.active else 1.2)
    elif xe - xa > 6 * ui:
        G.rrect_line(xa + 1, y0 + 2 * ui, xe - 1, y1 - 2 * ui, 3 * ui, edge, 1.0)
    G.text_fit(xa + 5 * ui, y1 - lab_h + 1.5 * ui, block_label(sc, it), 7.5,
               (1, 1, 1, 0.95) if not muted else (1, 1, 1, 0.55), xe - xa - 10 * ui)
    LU.add(c.ak, xa, y0, xe, y1, 'lt_block', uid=uid, line=it.line)
    if moving:
        G.rrect(xa + 1, y0 + 2 * ui, xe - 1, y1 - 2 * ui, 3 * ui, (0.0, 0.0, 0.0, 0.55))
    hz = lc.hz
    hov = hz is not None and hz.kind in ('lt_block', 'lt_edge') and hz.d.get('uid') == uid
    real_l, real_r = CL._tb(c, it.b0) >= c.t0 - 1e-6, CL._tb(c, it.b1) <= c.t1 + 1e-6
    for side, x_e, real in (('L', xa, real_l), ('R', xe, real_r)):
        if not real or xe - xa < 14 * ui:
            continue
        ex0, ex1 = (x_e, x_e + 5 * ui) if side == 'L' else (x_e - 5 * ui, x_e)
        if hov or sel:
            hot_e = hz is not None and hz.kind == 'lt_edge' and hz.d.get('uid') == uid and hz.d.get('side') == side
            G.rect(ex0 + (1 * ui if side == 'L' else 2 * ui), y0 + 5 * ui,
                   ex1 - (2 * ui if side == 'L' else 1 * ui), y1 - 5 * ui, (1.0, 1.0, 1.0, 0.95 if hot_e else 0.45))
        LU.add(c.ak, ex0, y0, ex1, y1, 'lt_edge', uid=uid, side=side, line=it.line)


def _gap_plus(c, lc, luid, y0, y1):
    """The mouse over empty space on a line: + there (lights from that bar)."""
    from . import logicui as LU
    G, ui, sc = c.G, c.G.ui, c.scene
    hz, mxy = lc.hz, lc.mxy
    if hz is None or mxy is None or hz.kind not in ('lt_gap', 'lt_gap_add') or hz.d.get('line') != luid or \
            lc.drag.get('kind') or not (y0 <= mxy[1] <= y1) or mxy[0] < c.X0:
        return
    bm = hz.d.get('bar') if hz.kind == 'lt_gap_add' else CL._bar_x(c.ak, sc, mxy[0])
    if bm is None or LB.on_line_at(sc, luid, bm) is not None:
        return
    B, e = LB.add_range(sc, bm, line=luid)
    x = CL._xs(c, B, e)
    if x is None or e - B < LB.MIN_BLOCK:
        return
    gx0, gx1 = x
    rgb = line_color(lc, luid)
    G.rrect(gx0 + 1, y0 + 2 * ui, gx1 - 1, y1 - 2 * ui, 3 * ui, rgb + (0.16,))
    G.rrect_line(gx0 + 1, y0 + 2 * ui, gx1 - 1, y1 - 2 * ui, 3 * ui, rgb + (0.75,), 1.0)
    cx, cy = gx0 + 11 * ui, (y0 + y1) / 2
    on = hz.kind == 'lt_gap_add'
    G.circle(cx, cy, 7.5 * ui, AMBER if on else (0.62, 0.52, 0.36, 1.0))
    G.text(cx, cy, '+', 10, (0.08, 0.06, 0.03, 1.0), align='CENTER', vcenter=True)
    if gx1 - cx > 60 * ui:
        G.text_fit(cx + 11 * ui, cy - 4 * ui, 'New lights  ·  %s' % LB.block_label_bars(B, e), 8, (1, 1, 1, 0.9),
                   gx1 - cx - 16 * ui)
    LU.add(c.ak, cx - 10 * ui, cy - 10 * ui, cx + 10 * ui, cy + 10 * ui, 'lt_gap_add', line=luid, bar=B)


# ------------------------------------------------------------------------------------ headers
def draw_header(c, kind, key, y0, y1):
    if kind == 'lights':
        _master_header(c, y0, y1)
    elif kind == 'lightgroup':
        _group_header(c, key, y0, y1)
    else:
        _line_header(c, key, y0, y1)


def _bulb(G, x, y, s, col):
    G.circle(x, y + 0.15 * s, s, col)
    G.rect(x - 0.45 * s, y - 1.0 * s, x + 0.45 * s, y - 0.55 * s, col)


def _master_header(c, y0, y1):
    from . import logicui as LU
    G, ui, ak, X0 = c.G, c.G.ui, c.ak, c.X0
    lc = ctx(c)
    lt = lc.lt
    G.rect(0, y0 + 1, X0 - 1, y1 - 1, (0.232, 0.222, 0.205, 1.0))
    G.rect(0, y0 + 1, 4 * ui, y1 - 1, AMBER)
    LU.add(ak, 0, y0, X0, y1, 'lt_head')
    ty = (y0 + y1) / 2 if y1 - y0 < 38 * ui else y1 - 13 * ui
    tx = 13 * ui
    CL._tri(G, tx, ty, 4.2 * ui, lt.open, LU.TH['text'])
    LU.add(ak, tx - 9 * ui, ty - 9 * ui, tx + 9 * ui, ty + 9 * ui, 'lt_toggle')
    _bulb(G, 30 * ui, ty, 4.5 * ui, AMBER if len(lt.blocks) else LU.TH['dim'])
    G.text_fit(42 * ui, ty - 4.5 * ui, 'Lights', 11, LU.TH['text'], X0 - 42 * ui - 74 * ui)
    if y1 - y0 > 36 * ui and len(lt.lines):
        n = len(lt.lines)
        G.text_fit(42 * ui, ty - 16 * ui, '%d line%s' % (n, '' if n == 1 else 's'), 7.5, LU.TH['dim'], 70 * ui)
    bx = X0 - 26 * ui
    CL._small_button(G, ak, bx, ty - 7 * ui, bx + 19 * ui, ty + 7 * ui, '+', 'lt_add_here')
    CL._small_button(G, ak, bx - 23 * ui, ty - 7 * ui, bx - 4 * ui, ty + 7 * ui, lt.lane_size, 'lt_size')


def _group_header(c, gid, y0, y1):
    from . import logicui as LU
    G, ui, ak, X0, sc = c.G, c.G.ui, c.ak, c.X0, c.scene
    lc = ctx(c)
    g = LB.group_by_uid(sc, gid)[1]
    if g is None:
        return
    mine = [ln.uid for ln in lc.lt.lines if ln.group == gid]
    sel = bool(mine) and all(u in lc.lsel for u in mine)
    G.rect(0, y0 + 1, X0 - 1, y1 - 1, LU.TH['head_sel'] if sel else (0.236, 0.226, 0.212, 1.0))
    G.rect(0, y0 + 1, 3 * ui, y1 - 1, AMBER[:3] + (0.6,))
    G.rect(7 * ui, y0 + 1, 10 * ui, y1 - 1, GROUP_COLOR + (1.0,))
    LU.add(ak, 0, y0, X0, y1, 'lt_group_head', group=gid)
    ty = y1 - 12 * ui
    tx = 20 * ui
    CL._tri(G, tx, ty, 3.8 * ui, g.open, LU.TH['text'])
    LU.add(ak, tx - 8 * ui, ty - 8 * ui, tx + 8 * ui, ty + 8 * ui, 'lt_group_toggle', group=gid)
    fx0 = 30 * ui
    fc = GROUP_COLOR + (0.95,)
    G.rrect(fx0, ty - 4.5 * ui, fx0 + 12 * ui, ty + 3.5 * ui, 1.5 * ui, fc)
    G.rrect(fx0, ty + 1.5 * ui, fx0 + 5 * ui, ty + 5 * ui, 1.0 * ui, fc)
    G.text_fit(fx0 + 17 * ui, ty - 4 * ui, g.name, 10, LU.TH['text'] if not g.mute else LU.TH['dim'],
               X0 - fx0 - 17 * ui - 72 * ui)
    G.text(X0 - 50 * ui, ty - 3.5 * ui, '%d' % len(mine), 7.5, LU.TH['dim'], align='RIGHT')
    bx = X0 - 46 * ui
    CL._small_button(G, ak, bx, ty - 7 * ui, bx + 19 * ui, ty + 7 * ui, 'M', 'lt_group_mute', on=g.mute,
                     on_color=LU.TH['mute'], group=gid)


def _line_header(c, luid, y0, y1):
    from . import logicui as LU
    G, ui, ak, X0, sc = c.G, c.G.ui, c.ak, c.X0, c.scene
    lc = ctx(c)
    i, ln = LB.line_by_uid(sc, luid)
    if ln is None:
        return
    sel = luid in lc.lsel
    G.rect(0, y0 + 1, X0 - 1, y1 - 1, LU.TH['head_sel'] if sel else LU.TH['head'])
    G.rect(0, y0 + 1, 3 * ui, y1 - 1, AMBER[:3] + (0.6,))
    ind = 0.0
    if ln.group:
        G.rect(7 * ui, y0 + 1, 9 * ui, y1 - 1, GROUP_COLOR + (0.75,))
        ind = 7 * ui
    rgb = line_color(lc, luid)
    G.rect(7 * ui + ind, y0 + 1, 10 * ui + ind, y1 - 1, rgb + (1.0,))
    LU.add(ak, 0, y0, X0, y1, 'lt_line_head', line=luid)
    ty = y1 - 13 * ui if y1 - y0 > 34 * ui else (y0 + y1) / 2
    _bulb(G, 21 * ui + ind, ty, 3.6 * ui, CL.shade3(rgb, 1.1))
    n = sum(1 for it in lc.lt.blocks if it.line == luid)
    muted = lc.muted.get(luid, False)
    if y1 - y0 > 34 * ui:
        G.text_fit(31 * ui + ind, ty - 4.5 * ui, ln.name, 10, LU.TH['text'] if not muted else LU.TH['dim'],
                   X0 - 31 * ui - ind - 74 * ui)
        G.text_fit(31 * ui + ind, ty - 16 * ui, '%d light block%s' % (n, '' if n == 1 else 's'), 7, LU.TH['dim'],
                   80 * ui)
    else:
        G.text_fit(31 * ui + ind, ty - 4.5 * ui, '%s  ·  %d' % (ln.name, n), 9.5,
                   LU.TH['text'] if not muted else LU.TH['dim'], X0 - 31 * ui - ind - 74 * ui)
    bx = X0 - 46 * ui
    CL._small_button(G, ak, bx, ty - 7 * ui, bx + 19 * ui, ty + 7 * ui, 'M', 'lt_line_mute', on=ln.mute,
                     on_color=LU.TH['mute'], line=luid)
    CL._small_button(G, ak, bx + 22 * ui, ty - 7 * ui, bx + 41 * ui, ty + 7 * ui, '+', 'lt_line_add', line=luid)


# ------------------------------------------------------------------------------------ overlays
def draw_overlay(c, geo):
    """Over the Lights rows: the box being dragged to select, where a dragged block or line lands, lights dragged in
    from the library."""
    G, ui, ak, sc = c.G, c.G.ui, c.ak, c.scene
    if not hasattr(sc, 'mixxer_lights'):
        return
    lc = ctx(c)
    dg = lc.drag
    k = dg.get('kind')
    if k == 'lt_marquee' and dg.get('moved'):
        x0, x1 = sorted((dg['x0'], dg['x1']))
        y0, y1 = sorted((dg['y0'], dg['y1']))
        x0 = max(x0, c.X0)
        G.rect(x0, y0, x1, y1, AMBER[:3] + (0.10,))
        G.rrect_line(x0, y0, x1, y1, 1.0, AMBER[:3] + (0.85,), 1.0)
    elif k in DRAGS and dg.get('moved') and 'nb0' in dg:
        _move_ghost(c, lc, dg, geo)
    elif k in ('lt_line_move', 'lt_group_move') and dg.get('moved') and dg.get('ins_y') is not None:
        y = dg['ins_y']
        G.rect(0, y - 1.5 * ui, c.X1, y + 1.5 * ui, AMBER)
        G.circle(6 * ui, y, 4 * ui, AMBER)
        if dg.get('guid'):
            g = LB.group_by_uid(sc, dg['guid'])[1]
            if g is not None:
                G.text(14 * ui, y + 4 * ui, 'into %s' % g.name, 8, AMBER)
    lib = LIB.get(ak)
    if lib and time.time() - lib.get('t', 0.0) < 2.0:
        _lib_ghost(c, lc, lib, geo)


def _row(geo, kind, key):
    return CL._row_y(geo, kind, key)


def _target_row(geo, tline, lc=None):
    """The row a dragged block lands on: its line's, the Lights track (a new line) or a group's (a new line in it,
    or its line inside a closed group)."""
    if tline == 'NEW':
        return _row(geo, 'lights', 'lights')
    if isinstance(tline, tuple):
        return _row(geo, 'lightgroup', tline[1])
    r = _row(geo, 'lightline', tline)
    if r is None and lc is not None:
        ln = next((x for x in lc.lt.lines if x.uid == tline), None)
        if ln is not None and ln.group:
            r = _row(geo, 'lightgroup', ln.group)
    return r


def _new_rgb(lc, at):
    return SCM.LINE_COLORS[SCM.pick_color(lc.lt, at)]


def _move_ghost(c, lc, dg, geo):
    if dg['kind'] == 'lt_edge':
        it = lc.items.get(dg['uid'])
        r = _target_row(geo, it.line, lc) if it is not None else None
        x = CL._xs(c, dg['nb0'], dg['nb1'])
        if r is not None and x is not None:
            CL._ghost_box(c, x[0], x[1], r[0], r[1], LB.block_label_bars(dg['nb0'], dg['nb1']),
                          rgb=line_color(lc, it.line))
        return
    db = dg['nb0'] - dg['b0']
    for u in dg.get('uids') or [dg['uid']]:
        it = lc.items.get(u)
        if it is None:
            continue
        tl = dg.get('tline', it.line) if len(dg.get('uids') or [u]) == 1 or dg.get('one_line') else it.line
        r = _target_row(geo, tl, lc)
        x = CL._xs(c, it.b0 + db, it.b1 + db)
        if r is None or x is None:
            continue
        lab = ''
        if u == dg['uid']:
            g = LB.group_by_uid(c.scene, tl[1])[1] if isinstance(tl, tuple) else None
            lab = LB.block_label_bars(it.b0 + db, it.b1 + db) + ('  ·  copy' if dg.get('copy') else '') + \
                ('  ·  new line' if tl == 'NEW' else '  ·  new line in %s' % g.name if g is not None else '')
        if tl == 'NEW':
            rgb = _new_rgb(lc, 0)
        elif isinstance(tl, tuple):
            gl = [i for i, ln in enumerate(lc.lt.lines) if ln.group == tl[1]]
            rgb = _new_rgb(lc, gl[0] if gl else 0)
        else:
            rgb = line_color(lc, tl)
        CL._ghost_box(c, x[0], x[1], r[0], r[1], lab, rgb=rgb)


def _lib_ghost(c, lc, lib, geo):
    """Lights from the library over the Tracks: what dropping them does."""
    from .lights import catalog, presets
    G, ui, sc = c.G, c.G.ui, c.scene
    tgt = lib.get('target') or {}
    lid = lib.get('code', '')
    p = presets.preset(lid)
    name = p[1] if p else catalog.name_of(lid)
    k = tgt.get('kind')
    if k == 'block':
        it = lc.items.get(tgt.get('uid'))
        r = _target_row(geo, it.line, lc) if it is not None else None
        x = CL._xs(c, it.b0, it.b1) if it is not None else None
        if r is not None and x is not None:
            G.rrect_line(x[0] + 1, r[0] + 2 * ui, x[1] - 1, r[1] - 2 * ui, 3 * ui, (1.0, 0.86, 0.4, 1.0), 2.2)
            lab = 'Swap to %s' % name
            w = G.width(lab, 8)
            G.rrect(x[0] + 4 * ui, r[0] + 4 * ui, x[0] + 12 * ui + w, r[0] + 18 * ui, 3 * ui, (0.05, 0.05, 0.06, 0.92))
            G.text(x[0] + 8 * ui, r[0] + 8 * ui, lab, 8, (1.0, 0.92, 0.6, 1.0))
        return
    bar = tgt.get('bar')
    if bar is None:
        return
    line = tgt.get('line') if k == 'line' else None
    B, e = LB.add_range(sc, bar, line=line)
    x = CL._xs(c, B, e)
    if k == 'line':
        r = _row(geo, 'lightline', line)
        if r is not None and x is not None:
            CL._ghost_box(c, x[0], x[1], r[0], r[1], '%s  ·  %s  ·  on this line' % (name, LB.block_label_bars(B, e)),
                          rgb=line_color(lc, line))
        return
    y = tgt.get('ins_y')
    if y is None or x is None:
        return
    rgb = _new_rgb(lc, tgt.get('at', 0))
    G.rect(c.X0, y - 1.5 * ui, c.X1, y + 1.5 * ui, rgb + (1.0,))
    G.circle(c.X0 + 4 * ui, y, 4 * ui, rgb + (1.0,))
    g = LB.group_by_uid(sc, tgt.get('group') or 0)[1] if tgt.get('group') else None
    CL._ghost_box(c, x[0], x[1], y - 30 * ui, y - 2 * ui, '%s  ·  %s  ·  new light line%s  ·  Shift: onto lights' % (
        name, LB.block_label_bars(B, e), ' in %s' % g.name if g is not None else ''), rgb=rgb)


# ====================================================================================== editing
def _redraw(context):
    from . import logicui as LU
    LU._redraw(context)


def _undo(msg):
    from . import logicui as LU
    LU._undo(msg)


def _status(sc, msg):
    try:
        sc.mixxer.status = msg
    except Exception:
        pass


def _fields_for(lid):
    """A block's fields for a library tile: a preset's, or a template's / kit's (its own trigger)."""
    from .lights import presets
    d = presets.fields_for(lid)
    if d is None:
        d = {'code': lid, 'preset': '', 'trigger': 'OWN'}
    return d


def _picked(context):
    """The lights picked last (a library tile clicked, or the lights added last), else Kick & Snare."""
    try:
        return context.window_manager.mixxer_shot_ui.get('lpick', '') or DEFAULT_PRESET
    except Exception:
        return DEFAULT_PRESET


def light_add(context, b, lid=None, line=None, at=0, group=0):
    """New lights (a preset, template or kit) from the bar line at bar position b on a line of their own (at index
    `at`, in `group`) or on `line`. -> the block's uid or -1."""
    sc = context.scene
    lid = lid or _picked(context)
    uid = LB.add_here(sc, b, _fields_for(lid), line=line, at=at, group=group)
    if uid < 0:
        _status(sc, 'No room for lights there')
        return -1
    lt = sc.mixxer_lights
    if not lt.open:
        lt.open = True
    if group:
        g = LB.group_by_uid(sc, group)[1]
        if g is not None and not g.open:
            g.open = True
    sc['mx_last_light'] = lid
    try:                                    # (+ adds these next; the library shows them picked)
        context.window_manager.mixxer_shot_ui['lpick'] = lid
    except Exception:
        pass
    it = LB.by_uid(sc, uid)[1]
    ln = LB.line_by_uid(sc, it.line)[1] if it is not None else None
    _status(sc, 'New lights %s on %s: %s  ·  drag an end for more or less, right-click for the pace and more' % (
        LB.block_label_bars(it.b0, it.b1), ln.name if ln is not None else 'a new line', block_label(sc, it)))
    _undo('new lights')
    _redraw(context)
    return uid


def add_at_playhead(context, lid, line=None):
    sc = context.scene
    if not sc.get('mixxer_song'):
        return -1
    return light_add(context, transport.bar_position(sc), lid, line=line)


def light_remove(context, uids):
    sc = context.scene
    n = LB.remove_blocks(sc, uids)
    if n:
        _status(sc, '%d light block%s removed' % (n, '' if n == 1 else 's'))
        _undo('remove lights')
        _redraw(context)
    return n


def give(context, uid, lid):
    """A block (and the other selected ones when it is one of them) gets a preset, template or kit."""
    sc = context.scene
    sel = LB.selection(sc)
    uids = sel if uid in sel else [uid]
    n = LB.set_fields(sc, uids, _fields_for(lid))
    if n:
        it = LB.by_uid(sc, uid)[1]
        _status(sc, 'Lights %s: %s' % (LB.block_label_bars(it.b0, it.b1), block_label(sc, it)))
        _undo('lights preset')
        _redraw(context)
    return n


def _select_line(sc, luid, add=False):
    """A line's header clicked: it alone is selected (add: in or out of the selection)."""
    cur = LB.line_selection(sc)
    if add:
        LB.set_line_selection(sc, [u for u in cur if u != luid] if luid in cur else cur + [luid])
    else:
        LB.set_line_selection(sc, [luid])


def press(context, event, ak, z):
    """A press on a Lights zone. -> a drag state or None."""
    sc = context.scene
    k = z.kind
    mx, my = event.mouse_region_x, event.mouse_region_y
    lt = sc.mixxer_lights
    if k in ('lt_block', 'lt_edge'):
        uid = z.d['uid']
        it = LB.by_uid(sc, uid)[1]
        if it is None:
            return None
        LB.focus(sc)
        before = LB.selection(sc)
        if k == 'lt_block' and event.oskey:                       # Command-click: in or out of the selection
            if uid in before:
                rest = [u for u in before if u != uid]
                LB.set_selection(sc, rest, rest[-1] if rest else -1)
            else:
                LB.set_selection(sc, before + [uid], uid)
            _redraw(context)
            return None
        if uid not in before or k != 'lt_block':
            LB.select(sc, uid)
            sel = [uid]
        else:
            LB.set_selection(sc, before, uid)
            sel = before
        LB.set_line_selection(sc, [it.line])
        bm = CL._bar_x(ak, sc, mx)
        if bm is None:
            return None
        st = {'uid': uid, 'b0': it.b0, 'b1': it.b1, 'nb0': it.b0, 'nb1': it.b1, 'bar': bm, 'x': mx, 'y': my,
              'moved': False, 'line': it.line, 'tline': it.line, 'was_sel': uid in before and len(before) > 1}
        _redraw(context)
        if k == 'lt_edge':
            return dict(st, kind='lt_edge', side=z.d['side'], uids=[uid])
        lines_ = {LB.by_uid(sc, u)[1].line for u in sel if LB.by_uid(sc, u)[1] is not None}
        return dict(st, kind='lt_move', copy=bool(event.alt), uids=list(sel), one_line=len(lines_) == 1)
    if k == 'lt_gap':                                             # a box to select lights (a click: the line)
        LB.focus(sc)
        add_ = event.shift or event.oskey
        return {'kind': 'lt_marquee', 'x0': mx, 'y0': my, 'x1': mx, 'y1': my, 'add': add_,
                'line': z.d.get('line'), 'base': LB.selection(sc) if add_ else [], 'moved': False}
    if k == 'lt_gap_add':
        light_add(context, z.d['bar'], line=z.d['line'])
        return None
    if k == 'lt_add_here':
        light_add(context, transport.bar_position(sc))
        return None
    if k == 'lt_size':
        bpy.ops.mixxer.light_lane()
        _redraw(context)
        return None
    if k == 'lt_toggle':
        lt.open = not lt.open
        _undo('light lines')
        _redraw(context)
        return None
    if k in ('lt_head', 'lt_lane'):
        LB.focus(sc)
        LB.set_selection(sc, [], -1)
        LB.set_line_selection(sc, [])
        _redraw(context)
        return None
    if k == 'lt_group_toggle':
        g = LB.group_by_uid(sc, z.d['group'])[1]
        if g is not None:
            g.open = not g.open
            _undo('open light group' if g.open else 'close light group')
        _redraw(context)
        return None
    if k == 'lt_group_mute':
        g = LB.group_by_uid(sc, z.d['group'])[1]
        if g is not None:
            g.mute = not g.mute                                   # (its update keys the lights again)
            _status(sc, '%s %s' % (g.name, 'muted: its lights are left out' if g.mute else 'on again'))
            _undo('mute light group')
        _redraw(context)
        return None
    if k == 'lt_line_mute':
        ln = LB.line_by_uid(sc, z.d['line'])[1]
        if ln is not None:
            ln.mute = not ln.mute
            _status(sc, '%s %s' % (ln.name, 'muted: its lights are left out' if ln.mute else 'on again'))
            _undo('mute light line')
        _redraw(context)
        return None
    if k == 'lt_line_add':
        light_add(context, transport.bar_position(sc), line=z.d['line'])
        return None
    if k in ('lt_group_head', 'lt_group_lane'):
        gid = z.d['group']
        mine = [ln.uid for ln in lt.lines if ln.group == gid]
        LB.focus(sc)
        cur = LB.line_selection(sc) if event.oskey or event.shift else []
        LB.set_line_selection(sc, cur + mine)
        if not (event.oskey or event.shift):
            LB.set_selection(sc, [], -1)
        _redraw(context)
        if k == 'lt_group_head':
            return {'kind': 'lt_group_move', 'group': gid, 'y': my, 'moved': False}
        return None
    if k == 'lt_line_head':
        luid = z.d['line']
        LB.focus(sc)
        _select_line(sc, luid, add=event.oskey or event.shift)
        if not (event.oskey or event.shift):
            LB.set_selection(sc, [], -1)
        _redraw(context)
        return {'kind': 'lt_line_move', 'line': luid, 'y': my, 'moved': False}
    return None


def drag(context, event, ak, st):
    from . import logicui as LU
    sc = context.scene
    mx, my = event.mouse_region_x, event.mouse_region_y
    ui = av._ui_scale(context)
    geo = LU.ROWS.get(ak, [])
    k = st['kind']
    if k == 'lt_marquee':
        st['x1'], st['y1'] = mx, my
        st['moved'] = st['moved'] or abs(mx - st['x0']) > 4 * ui or abs(my - st['y0']) > 4 * ui
        if st['moved']:
            hits = marquee_hits(sc, ak, geo, st['x0'], st['y0'], mx, my)
            sel = st['base'] + [u for u in hits if u not in st['base']]
            LB.set_selection(sc, sel, sel[-1] if sel else -1)
        LU.DRAG[ak] = st
        return
    if k in ('lt_line_move', 'lt_group_move'):
        st['moved'] = st['moved'] or abs(my - st['y']) > 5 * ui
        if st['moved']:
            r = _insert_at(geo, my, sc, moving=st.get('line'), group=st.get('group'))
            if r is None:
                st['to'] = st['ins_y'] = None
            else:
                st['to'], st['guid'], st['ins_y'] = r
                if k == 'lt_group_move':
                    st['guid'] = 0
        LU.DRAG[ak] = st
        return
    bm = CL._bar_x(ak, sc, mx)
    if bm is None:
        return
    st['moved'] = st['moved'] or abs(mx - st['x']) > 3 * ui or abs(my - st['y']) > 6 * ui
    if not st['moved']:
        LU.DRAG[ak] = st
        return
    step = 1.0 / max(1, transport.bpb(sc)) if event.ctrl else 1.0
    lo, hi = SCM.song_bars(sc)
    if k == 'lt_move':
        n = st['b1'] - st['b0']
        raw = st['b0'] + (bm - st['bar'])
        a = _snap(sc, raw, step, st['uid'] if not st.get('copy') else None)
        e = _snap(sc, raw + n, step, st['uid'] if not st.get('copy') else None)
        nb0 = a if abs(a - raw) <= abs(e - (raw + n)) else e - n
        its = [LB.by_uid(sc, u)[1] for u in st.get('uids') or [st['uid']]]
        its = [it for it in its if it is not None]
        a_all = min(it.b0 for it in its) if its else st['b0']
        e_all = max(it.b1 for it in its) if its else st['b1']
        db = max(lo - a_all, min(nb0 - st['b0'], hi - e_all))
        st['nb0'], st['nb1'] = st['b0'] + db, st['b1'] + db
        st['tline'] = _drop_line(geo, my, st['line'], sc) if st.get('one_line', True) else st['line']
    else:
        v = _snap(sc, bm, step, st['uid'])
        if st['side'] == 'L':
            st['nb0'], st['nb1'] = max(lo, min(v, st['b1'] - step)), st['b1']
        else:
            st['nb0'], st['nb1'] = st['b0'], min(hi, max(v, st['b0'] + step))
    LU.DRAG[ak] = st


def _snap(sc, b, step, uid=None):
    """Bar position b snapped to the nearest bar line (or beat), the song's ends and the other blocks' ends."""
    lo, hi = SCM.song_bars(sc)
    cand = [round(float(b) / step) * step, lo, hi]
    for it in LB.blocks(sc):
        if uid is None or it.uid != uid:
            cand += [it.b0, it.b1]
    return min(cand, key=lambda x: abs(x - b))


def _drop_line(geo, my, src_line, sc=None):
    """The line a block dragged to height my lands on: a light line's uid, 'NEW' (the Lights track: a new line on
    top), ('G', gid) (a group's header: a new line in it; its own closed group's row: its own line), or its own
    line (anywhere else)."""
    for y0, y1, kind, key in geo:
        if not (y0 <= my <= y1):
            continue
        if kind == 'lightline':
            return key
        if kind == 'lights':
            return 'NEW'
        if kind == 'lightgroup' and sc is not None:
            g = LB.group_by_uid(sc, key)[1]
            if g is not None and not g.open:
                ln = LB.line_by_uid(sc, src_line)[1]
                if ln is not None and ln.group == key:
                    return src_line
            return ('G', key)
        return src_line
    return src_line


def _insert_at(geo, my, sc, moving=None, group=None):
    """Where a line (or a whole group) dragged to height my goes: (index among the other lines, group uid or 0, y of
    the insertion line), or None."""
    lt = sc.mixxer_lights
    skip = {moving} if moving else set()
    if group:
        skip |= {ln.uid for ln in lt.lines if ln.group == group}
    others = [ln for ln in lt.lines if ln.uid not in skip]
    idx = {ln.uid: i for i, ln in enumerate(others)}
    lt_rows = [r for r in geo if r[2] in ROW_KINDS]
    if not lt_rows:
        return None
    for y0, y1, kind, key in lt_rows:
        if not (y0 <= my <= y1):
            continue
        upper = my > 0.5 * (y0 + y1)
        if kind == 'lights':
            return 0, 0, y0
        if kind == 'lightline':
            if key in skip:
                return None
            i = idx.get(key, 0)
            ln = others[i] if i < len(others) else None
            g = ln.group if ln is not None and not group else 0
            return (i, g, y1) if upper else (i + 1, g, y0)
        if kind == 'lightgroup':
            mine = [i for i, ln in enumerate(others) if ln.group == key]
            g = LB.group_by_uid(sc, key)[1]
            if not mine or g is None:
                return None
            if upper:
                return mine[0], 0, y1
            if g.open and not group:
                return mine[0], key, y0
            return mine[-1] + 1, 0, y0
    if my < min(r[0] for r in lt_rows):                 # under the light rows: the bottom
        return len(others), 0, min(r[0] for r in lt_rows)
    return None


def marquee_hits(sc, ak, geo, x0, y0, x1, y1):
    """The light blocks a box (region pixels) touches: on the lines (and closed groups) it spans, over the bars it
    spans."""
    ya, yb = sorted((y0, y1))
    ba, bb = sorted((CL._bar_x(ak, sc, x0) or 0.0, CL._bar_x(ak, sc, x1) or 0.0))
    lt = sc.mixxer_lights
    lns = set()
    for r0, r1, kind, key in geo:
        if r1 < ya or r0 > yb:
            continue
        if kind == 'lightline':
            lns.add(key)
        elif kind == 'lightgroup':
            g = LB.group_by_uid(sc, key)[1]
            if g is not None and not g.open:
                lns |= {ln.uid for ln in lt.lines if ln.group == key}
    return [it.uid for it in lt.blocks if it.line in lns and it.b0 < bb - LB.EPS and it.b1 > ba + LB.EPS]


def _target_line(sc, tline):
    """A drag's target as a line uid: a new line on top ('NEW'), a new line at the top of a group (('G', gid))."""
    if tline == 'NEW':
        return LB.new_line(sc, at=0)
    if isinstance(tline, tuple):
        gl = [i for i, ln in enumerate(sc.mixxer_lights.lines) if ln.group == tline[1]]
        return LB.new_line(sc, at=gl[0] if gl else 0, group=tline[1])
    return tline


def release(context, event, ak, st, cancel=False):
    from . import logicui as LU
    sc = context.scene
    LU.DRAG.pop(ak, None)
    k = st['kind']
    if k == 'lt_marquee':
        if cancel:
            LB.set_selection(sc, st['base'])
        elif not st['moved']:                         # a click on empty space: nothing selected but the line
            if not st['add']:
                LB.set_selection(sc, [], -1)
                if st.get('line'):
                    LB.set_line_selection(sc, [st['line']])
        else:
            n = len(LB.selection(sc))
            _status(sc, '%d light block%s selected' % (n, '' if n == 1 else 's'))
        _redraw(context)
        return
    if k in ('lt_line_move', 'lt_group_move'):
        if not cancel and st['moved'] and st.get('to') is not None:
            if k == 'lt_line_move':
                LB.move_line(sc, st['line'], st['to'], st.get('guid', 0))
                _undo('move light line')
            else:
                LB.move_group(sc, st['group'], st['to'])
                _undo('move light group')
        _redraw(context)
        return
    if cancel or not st.get('moved'):
        if not cancel and st.get('was_sel'):
            LB.select(sc, st['uid'])
        _redraw(context)
        return
    if k == 'lt_edge':
        LB.set_range(sc, st['uid'], st['nb0'], st['nb1'])
        what, new = 'lights length', [st['uid']]
    else:
        db = st['nb0'] - st['b0']
        uids = st.get('uids') or [st['uid']]
        same = st.get('tline', st['line']) == st['line']
        if abs(db) < 1e-6 and same and not st.get('copy'):
            _redraw(context)
            return
        tl = None if same or not st.get('one_line', True) else _target_line(sc, st['tline'])
        if st.get('copy'):
            new = LB.copy_blocks(sc, uids, db, line=tl)
            what = 'copy lights'
        else:
            LB.move_blocks(sc, uids, db, line=tl)
            new, what = uids, 'move lights'
    LB.set_selection(sc, new, new[-1] if new else -1)
    it = LB.by_uid(sc, new[-1])[1] if new else None
    if it is not None:
        ln = LB.line_by_uid(sc, it.line)[1]
        _status(sc, 'Lights %s on %s: %s' % (LB.block_label_bars(it.b0, it.b1), ln.name if ln is not None else '?',
                                            block_label(sc, it)))
    _undo(what)
    _redraw(context)


def double(context, event, ak, z):
    sc = context.scene
    k = z.kind
    if k in ('lt_block', 'lt_edge'):
        LB.select(sc, z.d['uid'])
        _redraw(context)
        return True
    if k == 'lt_gap':
        bm = CL._bar_x(ak, sc, event.mouse_region_x)
        if bm is not None and LB.on_line_at(sc, z.d['line'], bm) is None:
            light_add(context, bm, line=z.d['line'])
        return True
    if k == 'lt_lane':
        bm = CL._bar_x(ak, sc, event.mouse_region_x)
        if bm is not None:
            light_add(context, bm)
        return True
    if k == 'lt_head':
        sc.mixxer_lights.open = not sc.mixxer_lights.open
        _redraw(context)
        return True
    if k == 'lt_group_lane':
        g = LB.group_by_uid(sc, z.d['group'])[1]
        if g is not None:
            g.open = not g.open
        _redraw(context)
        return True
    if k == 'lt_group_head':
        bpy.ops.mixxer.light_group('INVOKE_DEFAULT', action='RENAME', group=z.d['group'])
        return True
    if k == 'lt_line_head':
        bpy.ops.mixxer.light_line('INVOKE_DEFAULT', action='RENAME', line=z.d['line'])
        return True
    return k in ZONES


def context_menu(context, event, ak, z):
    from . import logicui as LU
    sc = context.scene
    k = z.kind
    if k in ('lt_block', 'lt_edge'):
        uid = z.d['uid']
        if uid not in LB.selection(sc):
            LB.select(sc, uid)
        else:
            LB.set_selection(sc, LB.selection(sc), uid)
        LB.focus(sc)
        name = 'MIXXER_MT_light_block'
    elif k in ('lt_gap', 'lt_gap_add', 'lt_line_head', 'lt_line_mute', 'lt_line_add'):
        luid = z.d.get('line')
        if luid not in LB.line_selection(sc):
            LB.set_line_selection(sc, [luid])
        LU.MENU['light_bar'] = CL._bar_x(ak, sc, event.mouse_region_x) if k in ('lt_gap', 'lt_gap_add') else None
        LU.MENU['light_line'] = luid
        LB.focus(sc)
        name = 'MIXXER_MT_light_line'
    elif k in ('lt_group_head', 'lt_group_toggle', 'lt_group_mute', 'lt_group_lane'):
        LU.MENU['light_group'] = z.d['group']
        LB.focus(sc)
        name = 'MIXXER_MT_light_group'
    else:
        LU.MENU['light_bar'] = CL._bar_x(ak, sc, event.mouse_region_x) if k == 'lt_lane' else None
        LU.MENU['light_line'] = None
        name = 'MIXXER_MT_lights_track'
    bpy.ops.wm.call_menu(name=name)
    return True


# ====================================================================================== drops from the library
def drop_target(context, ak, rx, ry, shift=False):
    """What dropping lights at region (rx, ry) of a Tracks view does: dict(kind = 'new' (a new light line inserted
    there: at, group, ins_y) | 'line' (Shift over empty space on a line: lights there on that line) | 'block' (Shift
    over a block: it gets them), uid, line, bar), or None (not over the time area)."""
    from . import logicui as LU
    sc = context.scene
    if not hasattr(sc, 'mixxer_lights'):
        return None
    lay = av.LAYOUT.get(ak)
    if not lay or lay[0] != 'TIME':
        return None
    bm = LU._bar_x(ak, sc, max(rx, lay[1] + 1)) if rx >= lay[1] else transport.bar_position(sc)
    if bm is None:
        return None
    row = LU.row_at(ak, ry)
    if shift:
        z = LU.hit(ak, rx, ry)
        if z is not None and z.kind in ('lt_block', 'lt_edge') and rx >= lay[1]:
            return dict(kind='block', uid=z.d['uid'], bar=bm)
        if row is not None and row[2] == 'lightline':
            cur = LB.on_line_at(sc, row[3], bm)
            if cur is not None:
                return dict(kind='block', uid=cur.uid, bar=bm)
            return dict(kind='line', line=row[3], bar=bm)
    geo = [r for r in LU.ROWS.get(ak, []) if r[2] in ROW_KINDS]
    if not geo:
        return dict(kind='new', bar=bm, at=0, group=0, ins_y=None)
    r = _insert_at(geo, ry, sc)
    if r is None:                                       # above the light rows: a new line on top
        top = _row(geo, 'lights', 'lights')
        return dict(kind='new', bar=bm, at=0, group=0, ins_y=top[0] if top else None)
    at, gid, y = r
    return dict(kind='new', bar=bm, at=int(at), group=int(gid or 0), ins_y=y)


def drop(context, info, lid):
    """Lights from the library dropped where drop_target says. -> the block's uid or -1."""
    sc = context.scene
    if not sc.get('mixxer_song') or not info:
        return -1
    k = info.get('kind')
    if k == 'block':
        uid = info['uid']
        if give(context, uid, lid):
            LB.select(sc, uid)
            return uid
        return -1
    if k == 'line':
        return light_add(context, info['bar'], lid, line=info['line'])
    return light_add(context, info['bar'], lid, at=info.get('at', 0), group=info.get('group', 0))


# ====================================================================================== the Inspector
def draw_inspector(layout, context):
    """The Studio's Inspector for the Lights track: the selected lights (preset or template, pace, trigger, energy,
    colour, power), else the track's settings (Light Power, follow, New Lights)."""
    from .lights import catalog
    sc = context.scene
    if not sc.get('mixxer_song'):
        layout.label(text='Import a song first', icon='INFO')
        return
    lt = sc.mixxer_lights
    i, it = LB.selected(sc)
    if it is None:
        box = layout.box()
        lsel = LB.line_selection(sc)
        ln = LB.line_by_uid(sc, lsel[-1])[1] if lsel else None
        if ln is not None:
            draw_line_box(box, context, ln)
        else:
            box.label(text='Click lights on a light line', icon='LIGHT')
            box.label(text='or drag a preset from the library\'s Lights', icon='BLANK1')
        row = box.row(align=True)
        row.operator('mixxer.light_add', text='Lights at the Playhead', icon='ADD')
        split = box.split(factor=0.3, align=True)
        split.label(text='New Lights')
        split.row(align=True).prop(lt, 'new_bars', expand=True)
        draw_track_settings(layout, context)
        return
    sel = LB.selection(sc)
    if len(sel) > 1:
        row = layout.row(align=True)
        row.label(text='%d light blocks selected (this one shown)' % len(sel), icon='RESTRICT_SELECT_OFF')
    box = layout.box()
    t0, t1 = SCM.bar_time(sc, it.b0), SCM.bar_time(sc, it.b1)
    row = box.row(align=True)
    row.label(text='%s  ·  %d:%04.1f - %d:%04.1f' % (LB.block_label_bars(it.b0, it.b1), int(t0 // 60), t0 % 60,
                                                    int(t1 // 60), t1 % 60), icon='LIGHT')
    row.operator('mixxer.light_remove', text='', icon='X').uid = it.uid
    t = catalog.template(it.code)
    row = box.row(align=True)
    row.menu('MIXXER_MT_light_presets', text=block_label(sc, it).split('  ·  ')[0], icon='PRESET')
    if t is not None:
        _wrap(box, '%s %s: %s' % (t['code'], t['name'], t['what']), icon='INFO')
    col = box.column(align=True)
    col.row(align=True).prop(it, 'pace', expand=True)
    from .lights import build
    if build.takes_trigger(it.code):
        col.prop(it, 'trigger', text='Trigger')
    else:
        col.label(text='Trigger: %s (its own)' % (t['trigger'] if t is not None else 'its stems'), icon='SOUND')
    try:
        note = build.missing_note(sc, it)
    except Exception:
        note = ''
    if note:
        box.label(text=note, icon='ERROR')
    col = box.column(align=True)
    col.prop(it, 'energy', slider=True)
    col.prop(it, 'power', slider=True)
    row = box.row(align=True)
    row.prop(it, 'color', text='')
    op = row.operator('mixxer.light_set', text='White')
    op.uid, op.white = it.uid, True
    row = box.row(align=True)
    row.menu('MIXXER_MT_light_length', text='Length: %s' % SCM.fmt_bars(round((it.b1 - it.b0) * 2) / 2.0),
             icon='ARROW_LEFTRIGHT')
    row.operator('mixxer.light_split', text='Split', icon='SNAP_MIDPOINT').uid = it.uid
    draw_track_settings(layout, context)


def draw_line_box(box, context, ln):
    """A light line in the Inspector (its header clicked): its name, mute, group, lights on it, group, delete."""
    sc = context.scene
    row = box.row(align=True)
    row.prop(ln, 'name', text='', icon='LIGHT')
    row.prop(ln, 'mute', text='', icon='HIDE_ON' if ln.mute else 'HIDE_OFF', toggle=True)
    n = len(LB.line_blocks(sc, ln.uid))
    g = LB.group_by_uid(sc, ln.group)[1]
    box.label(text='%d light block%s%s' % (n, '' if n == 1 else 's', '  ·  in %s' % g.name if g is not None else ''),
              icon='SEQ_STRIP_META')
    box.label(text='Overlapping lines all play', icon='INFO')
    row = box.row(align=True)
    op = row.operator('mixxer.light_line', text='Lights on It', icon='ADD')
    op.action, op.line = 'ADD', ln.uid
    op = row.operator('mixxer.light_line', text='Select Its Lights', icon='RESTRICT_SELECT_OFF')
    op.action, op.line = 'SELECT', ln.uid
    row = box.row(align=True)
    row.operator('mixxer.light_group_lines', text='Group Selected Lines', icon='NEWFOLDER')
    op = row.operator('mixxer.light_line', text='', icon='TRASH')
    op.action, op.line = 'DELETE', ln.uid


def _wrap(layout, text, width=42, icon='NONE', lines=4):
    """A long line as a few labels (the Inspector is narrow)."""
    words, rows, cur = text.split(), [], ''
    for w in words:
        if cur and len(cur) + 1 + len(w) > width:
            rows.append(cur)
            cur = w
        else:
            cur = (cur + ' ' + w).strip()
    if cur:
        rows.append(cur)
    if len(rows) > lines:
        rows = rows[:lines]
        rows[-1] = rows[-1].rstrip('.,;:') + ' ...'
    col = layout.column(align=True)
    for k, r in enumerate(rows):
        col.label(text=r, icon=icon if k == 0 else 'BLANK1')


def draw_track_settings(layout, context):
    sc = context.scene
    lt = sc.mixxer_lights
    box = layout.box()
    row = box.row(align=True)
    row.prop(lt, 'power', slider=True)
    sub = row.row(align=True)
    sub.scale_x = 0.9
    sub.prop(lt, 'follow', text='', icon='LINKED' if lt.follow != 'NONE' else 'UNLINKED')
    if lt.follow != 'NONE':
        box.prop(lt, 'follow_amount', slider=True)
    try:
        from .lights import build
        msg = build.STATUS.get('text', '')
    except Exception:
        msg = ''
    if msg:
        box.label(text=msg, icon='INFO')


# ====================================================================================== operators and menus
def _uid(context, op):
    u = int(getattr(op, 'uid', -1))
    return u if u >= 0 else int(context.scene.get(LB.SEL, -1))


class MIXXER_OT_light_add(bpy.types.Operator):
    """New lights at the playhead (or `bar`) on a light line of their own (or on `line`), New Lights long: the
    library's picked preset (else Kick & Snare)"""
    bl_idname = 'mixxer.light_add'
    bl_label = 'New Lights'
    bl_options = {'REGISTER', 'UNDO'}
    bar: bpy.props.FloatProperty(default=-1e9, options={'SKIP_SAVE'})
    line: bpy.props.IntProperty(default=-1, options={'SKIP_SAVE'})
    lid: bpy.props.StringProperty(default='', options={'SKIP_SAVE'}, description='A preset, template or kit')

    def execute(self, context):
        sc = context.scene
        if not sc.get('mixxer_song'):
            return {'CANCELLED'}
        b = transport.bar_position(sc) if self.bar < -1e8 else self.bar
        line = self.line if self.line > 0 and LB.line_by_uid(sc, self.line)[1] is not None else None
        return {'FINISHED'} if light_add(context, b, self.lid or None, line=line) >= 0 else {'CANCELLED'}


class MIXXER_OT_light_remove(bpy.types.Operator):
    """Remove these lights (the selected ones too, when it is one of them)"""
    bl_idname = 'mixxer.light_remove'
    bl_label = 'Remove Lights'
    bl_options = {'REGISTER', 'UNDO'}
    uid: bpy.props.IntProperty(default=-1, options={'SKIP_SAVE'})

    def execute(self, context):
        sc = context.scene
        u = _uid(context, self)
        sel = LB.selection(sc)
        uids = sel if u in sel else [u]
        return {'FINISHED'} if light_remove(context, uids) else {'CANCELLED'}


class MIXXER_OT_light_set(bpy.types.Operator):
    """Give these lights a preset, template or kit, a pace or a trigger (the selected ones too, when it is one of
    them)"""
    bl_idname = 'mixxer.light_set'
    bl_label = 'Set Lights'
    bl_options = {'REGISTER', 'UNDO'}
    uid: bpy.props.IntProperty(default=-1, options={'SKIP_SAVE'})
    lid: bpy.props.StringProperty(default='', options={'SKIP_SAVE'})
    pace: bpy.props.StringProperty(default='', options={'SKIP_SAVE'})
    trigger: bpy.props.StringProperty(default='', options={'SKIP_SAVE'})
    white: bpy.props.BoolProperty(default=False, options={'SKIP_SAVE'})

    @classmethod
    def description(cls, context, props):
        if props.lid:
            from .lights import catalog, presets
            p = presets.preset(props.lid)
            if p is not None:
                return '%s: %s' % (p[1], p[4])
            t = catalog.template(props.lid)
            if t is not None:
                return '%s %s: %s' % (t['code'], t['name'], t['what'])
        if props.pace:
            return dict((k, d) for k, _l, d in LB.PACE_ITEMS).get(props.pace, '')
        if props.trigger:
            return dict((k, d) for k, _l, d in LB.TRIGGER_ITEMS).get(props.trigger, '')
        return 'White lights (the reviewed look)'

    def execute(self, context):
        sc = context.scene
        u = _uid(context, self)
        if LB.by_uid(sc, u)[1] is None:
            return {'CANCELLED'}
        if self.lid:
            give(context, u, self.lid)
            return {'FINISHED'}
        sel = LB.selection(sc)
        uids = sel if u in sel else [u]
        d = {}
        if self.pace:
            d['pace'] = self.pace
        if self.trigger:
            d['trigger'] = self.trigger
        if self.white:
            d['color'] = LB.WHITE
        LB.set_fields(sc, uids, d)
        _redraw(context)
        return {'FINISHED'}


class MIXXER_OT_light_split(bpy.types.Operator):
    """Cut the lights in two at the bar line at the playhead"""
    bl_idname = 'mixxer.light_split'
    bl_label = 'Split Lights at Playhead'
    bl_options = {'REGISTER', 'UNDO'}
    uid: bpy.props.IntProperty(default=-1, options={'SKIP_SAVE'})

    def execute(self, context):
        sc = context.scene
        B = float(round(transport.bar_position(sc)))
        u2 = LB.split_block(sc, _uid(context, self), B)
        if u2 < 0:
            self.report({'WARNING'}, 'Put the playhead inside the lights first')
            return {'CANCELLED'}
        LB.select(sc, u2)
        _redraw(context)
        return {'FINISHED'}


class MIXXER_OT_light_length(bpy.types.Operator):
    """Make the lights this many bars long from where they start (the selected ones too, when it is one of them)"""
    bl_idname = 'mixxer.light_length'
    bl_label = 'Lights Length'
    bl_options = {'REGISTER', 'UNDO'}
    uid: bpy.props.IntProperty(default=-1, options={'SKIP_SAVE'})
    bars: bpy.props.FloatProperty(default=8.0, min=0.25, max=256.0, options={'SKIP_SAVE'})

    def execute(self, context):
        sc = context.scene
        u = _uid(context, self)
        sel = LB.selection(sc)
        uids = sel if u in sel else [u]
        n = LB.set_length(sc, uids, self.bars)
        _status(sc, '%d light block%s made %s long' % (n, '' if n == 1 else 's', SCM.fmt_bars(self.bars)))
        _redraw(context)
        return {'FINISHED'}


def _line_arg(context, op):
    """A line's uid: the operator's, the menu's, else the first selected line."""
    from . import logicui as LU
    u = int(getattr(op, 'line', -1))
    if u > 0:
        return u
    m = LU.MENU.get('light_line')
    if m:
        return int(m)
    ls = LB.line_selection(context.scene)
    return ls[0] if ls else -1


def _group_arg(context, op):
    from . import logicui as LU
    u = int(getattr(op, 'group', -1))
    if u > 0:
        return u
    m = LU.MENU.get('light_group')
    return int(m) if m else -1


class MIXXER_OT_light_line(bpy.types.Operator):
    """A light line: rename it, mute it, lights on it, select its lights, move it, take it out of its group, delete
    it with its lights, or a new line"""
    bl_idname = 'mixxer.light_line'
    bl_label = 'Light Line'
    bl_options = {'REGISTER', 'UNDO'}
    action: bpy.props.EnumProperty(items=[('RENAME', 'Rename', ''), ('MUTE', 'Mute', ''), ('DELETE', 'Delete', ''),
                                          ('ADD', 'Lights at the Playhead', ''), ('SELECT', 'Select Its Lights', ''),
                                          ('UP', 'Move Up', ''), ('DOWN', 'Move Down', ''),
                                          ('UNGROUP', 'Out of Its Group', ''), ('NEW', 'New Line', '')],
                                   options={'SKIP_SAVE'})
    line: bpy.props.IntProperty(default=-1, options={'SKIP_SAVE'})
    name: bpy.props.StringProperty(name='Name', default='', options={'SKIP_SAVE'})

    @classmethod
    def description(cls, context, props):
        return {'RENAME': 'Rename the light line', 'MUTE': 'Mute the line: its lights are left out',
                'DELETE': 'Delete the line and its lights', 'ADD': 'New lights at the playhead on this line',
                'SELECT': 'Select every light block on the line', 'UP': 'Move the line up',
                'DOWN': 'Move the line down', 'UNGROUP': 'Take the line out of its group',
                'NEW': 'A new empty light line on top'}.get(props.action, '')

    def invoke(self, context, event):
        if self.action == 'RENAME':
            ln = LB.line_by_uid(context.scene, _line_arg(context, self))[1]
            if ln is None:
                return {'CANCELLED'}
            self.line = ln.uid
            self.name = ln.name
            return context.window_manager.invoke_props_dialog(self, width=260)
        return self.execute(context)

    def draw(self, context):
        self.layout.prop(self, 'name')

    def execute(self, context):
        sc = context.scene
        a = self.action
        if a == 'NEW':
            u = LB.new_line(sc, at=0)
            LB.set_line_selection(sc, [u])
            sc.mixxer_lights.open = True
            _undo('new light line')
            _redraw(context)
            return {'FINISHED'}
        i, ln = LB.line_by_uid(sc, _line_arg(context, self))
        if ln is None:
            return {'CANCELLED'}
        u = ln.uid
        if a == 'RENAME':
            if self.name.strip():
                ln.name = self.name.strip()
        elif a == 'MUTE':
            ln.mute = not ln.mute
        elif a == 'ADD':
            light_add(context, transport.bar_position(sc), line=u)
            return {'FINISHED'}
        elif a == 'SELECT':
            us = [it.uid for it in LB.line_blocks(sc, u)]
            LB.set_selection(sc, us, us[-1] if us else -1)
            LB.focus(sc)
        elif a in ('UP', 'DOWN'):
            n = len(sc.mixxer_lights.lines)
            LB.move_line(sc, u, max(0, min(n - 1, i + (-1 if a == 'UP' else 1))))
        elif a == 'UNGROUP':
            LB.set_line_group(sc, u, 0)
        else:
            LB.remove_line(sc, u)
            LB.set_line_selection(sc, [x for x in LB.line_selection(sc) if x != u])
        _redraw(context)
        return {'FINISHED'}


class MIXXER_OT_light_group(bpy.types.Operator):
    """A group of light lines: rename, open or close, mute, a new line in it, ungroup, select its lights, delete it
    with its lights"""
    bl_idname = 'mixxer.light_group'
    bl_label = 'Light Group'
    bl_options = {'REGISTER', 'UNDO'}
    action: bpy.props.EnumProperty(items=[('RENAME', 'Rename', ''), ('TOGGLE', 'Open / Close', ''),
                                          ('MUTE', 'Mute', ''), ('NEW_LINE', 'New Line in It', ''),
                                          ('UNGROUP', 'Ungroup', ''), ('SELECT', 'Select Its Lights', ''),
                                          ('DELETE', 'Delete With Its Lights', '')], options={'SKIP_SAVE'})
    group: bpy.props.IntProperty(default=-1, options={'SKIP_SAVE'})
    name: bpy.props.StringProperty(name='Name', default='', options={'SKIP_SAVE'})

    @classmethod
    def description(cls, context, props):
        return {'RENAME': 'Rename the group', 'TOGGLE': 'Open or close the group (closed: one row with all of its '
                'lights)', 'MUTE': 'Mute the group: its lights are left out', 'NEW_LINE': 'A new light line in the '
                'group', 'UNGROUP': 'Ungroup: the lines stay where they are', 'SELECT': 'Select every light block in '
                'the group', 'DELETE': 'Delete the group, its lines and their lights'}.get(props.action, '')

    def invoke(self, context, event):
        if self.action == 'RENAME':
            g = LB.group_by_uid(context.scene, _group_arg(context, self))[1]
            if g is None:
                return {'CANCELLED'}
            self.group = g.uid
            self.name = g.name
            return context.window_manager.invoke_props_dialog(self, width=260)
        return self.execute(context)

    def draw(self, context):
        self.layout.prop(self, 'name')

    def execute(self, context):
        sc = context.scene
        i, g = LB.group_by_uid(sc, _group_arg(context, self))
        if g is None:
            return {'CANCELLED'}
        gid = g.uid
        a = self.action
        if a == 'RENAME':
            if self.name.strip():
                g.name = self.name.strip()
        elif a == 'TOGGLE':
            g.open = not g.open
        elif a == 'MUTE':
            g.mute = not g.mute
        elif a == 'NEW_LINE':
            gl = [k for k, ln in enumerate(sc.mixxer_lights.lines) if ln.group == gid]
            u = LB.new_line(sc, at=gl[0] if gl else 0, group=gid)
            g = LB.group_by_uid(sc, gid)[1]
            if g is not None:
                g.open = True
            LB.set_line_selection(sc, [u])
        elif a == 'UNGROUP':
            LB.ungroup(sc, gid)
        elif a == 'SELECT':
            mine = {ln.uid for ln in LB.group_lines(sc, gid)}
            us = [it.uid for it in LB.blocks(sc) if it.line in mine]
            LB.set_selection(sc, us, us[-1] if us else -1)
            LB.focus(sc)
        else:
            LB.delete_group(sc, gid)
            LB.set_line_selection(sc, [])
        _redraw(context)
        return {'FINISHED'}


class MIXXER_OT_light_group_lines(bpy.types.Operator):
    """Group the selected light lines (or the lines of the selected lights) into a folder you can open, close and
    mute  ·  Command-G in the Studio"""
    bl_idname = 'mixxer.light_group_lines'
    bl_label = 'Group Light Lines'
    bl_options = {'REGISTER', 'UNDO'}
    name: bpy.props.StringProperty(name='Name', default='', options={'SKIP_SAVE'})

    def execute(self, context):
        sc = context.scene
        ls = LB.line_selection(sc)
        for u in LB.selection(sc):
            it = LB.by_uid(sc, u)[1]
            if it is not None and it.line not in ls:
                ls.append(it.line)
        if not ls:
            self.report({'WARNING'}, 'Select light lines first (click their headers, Command-click for more)')
            return {'CANCELLED'}
        gid = LB.group_of_lines(sc, ls, self.name or None)
        g = LB.group_by_uid(sc, gid)[1]
        _status(sc, '%s: %d light line%s' % (g.name if g else 'Group', len(ls), '' if len(ls) == 1 else 's'))
        _redraw(context)
        return {'FINISHED'}


class MIXXER_OT_light_line_to_group(bpy.types.Operator):
    """Move the light line into this group (or out of its group)"""
    bl_idname = 'mixxer.light_line_to_group'
    bl_label = 'Move Light Line to Group'
    bl_options = {'REGISTER', 'UNDO'}
    line: bpy.props.IntProperty(default=-1, options={'SKIP_SAVE'})
    group: bpy.props.IntProperty(default=0, options={'SKIP_SAVE'})

    def execute(self, context):
        sc = context.scene
        lines_ = [self.line] if self.line > 0 else (LB.line_selection(sc) or [_line_arg(context, self)])
        ok = False
        for u in lines_:
            ok = LB.set_line_group(sc, u, self.group) or ok
        if not ok:
            return {'CANCELLED'}
        _redraw(context)
        return {'FINISHED'}


class MIXXER_OT_light_lane(bpy.types.Operator):
    """How tall the Studio's light tracks are"""
    bl_idname = 'mixxer.light_lane'
    bl_label = 'Light Track Size'
    size: bpy.props.StringProperty(default='', options={'SKIP_SAVE'})

    def execute(self, context):
        lt = context.scene.mixxer_lights
        keys = list(LB.LANE_H)
        lt.lane_size = self.size if self.size in LB.LANE_H else keys[(keys.index(lt.lane_size) + 1) % len(keys)]
        av.tag_scopes()
        return {'FINISHED'}


class MIXXER_OT_lights_clear(bpy.types.Operator):
    """Remove every light block and line (the Lights track's lights go)"""
    bl_idname = 'mixxer.lights_clear'
    bl_label = 'Remove All Lights'
    bl_options = {'REGISTER', 'UNDO'}

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        LB.clear(context.scene)
        _redraw(context)
        return {'FINISHED'}


def _preset_items(layout, uid, group=None):
    from .lights import catalog
    for e in catalog.entries(group or 'ALL'):
        op = layout.operator('mixxer.light_set', text='%s  %s' % (e['id'], e['name']))
        op.uid, op.lid = uid, e['id']


class MIXXER_MT_light_presets(bpy.types.Menu):
    """Presets, templates and kits, by group"""
    bl_label = 'Lights'
    bl_idname = 'MIXXER_MT_light_presets'

    def draw(self, context):
        from .lights import catalog
        L = self.layout
        uid = int(context.scene.get(LB.SEL, -1))
        L.label(text='Drums', icon='PRESET')
        _preset_items(L, uid, 'DRUMS')
        if catalog.engine() is not None:
            L.separator()
            for k, lab, _d in catalog.GROUPS:
                if k in ('DRUMS', 'ALL'):
                    continue
                L.menu('MIXXER_MT_light_group_%s' % k, text=lab)


def _group_menu(key, label):
    def draw(self, context):
        _preset_items(self.layout, int(context.scene.get(LB.SEL, -1)), key)
    return type('MIXXER_MT_light_group_%s' % key, (bpy.types.Menu,),
                {'bl_label': label, 'bl_idname': 'MIXXER_MT_light_group_%s' % key, 'draw': draw})


class MIXXER_MT_light_length(bpy.types.Menu):
    bl_label = 'Length'
    bl_idname = 'MIXXER_MT_light_length'

    def draw(self, context):
        sc = context.scene
        uid = int(sc.get(LB.SEL, -1))
        it = LB.by_uid(sc, uid)[1]
        n = (it.b1 - it.b0) if it is not None else 0.0
        for b in (1, 2, 4, 8, 16, 32):
            op = self.layout.operator('mixxer.light_length', text=SCM.fmt_bars(b),
                                      icon='CHECKMARK' if abs(n - b) < 1e-4 else 'BLANK1')
            op.uid, op.bars = uid, float(b)


class MIXXER_MT_light_block(bpy.types.Menu):
    """Lights on a light line"""
    bl_label = 'Lights'
    bl_idname = 'MIXXER_MT_light_block'

    def draw(self, context):
        from . import logicui as LU
        LU.SEEN['light_block'] = time.time()
        L = self.layout
        sc = context.scene
        i, it = LB.selected(sc)
        if it is None:
            L.label(text='No lights')
            return
        sel = LB.selection(sc)
        L.label(text='%s: %s' % (LB.block_label_bars(it.b0, it.b1), block_label(sc, it)), icon='LIGHT')
        if len(sel) > 1:
            L.label(text='(the %d selected)' % len(sel), icon='RESTRICT_SELECT_OFF')
        L.menu('MIXXER_MT_light_presets', text='Preset / Template', icon='PRESET')
        L.separator()
        for k, lab, _d in LB.PACE_ITEMS:
            op = L.operator('mixxer.light_set', text='Pace: %s' % lab, icon='CHECKMARK' if it.pace == k else 'BLANK1')
            op.uid, op.pace = it.uid, k
        L.separator()
        from .lights import build
        if build.takes_trigger(it.code):
            L.menu('MIXXER_MT_light_trigger', text='Trigger: %s' % dict((k, v) for k, v, _d in LB.TRIGGER_ITEMS).get(
                it.trigger, it.trigger), icon='KEYTYPE_KEYFRAME_VEC')
        L.menu('MIXXER_MT_light_length', text='Length: %s' % SCM.fmt_bars(round((it.b1 - it.b0) * 2) / 2.0),
               icon='ARROW_LEFTRIGHT')
        L.operator('mixxer.light_split', text='Split at the Playhead', icon='SNAP_MIDPOINT').uid = it.uid
        L.operator('mixxer.light_remove', text='Remove', icon='X').uid = it.uid


class MIXXER_MT_light_trigger(bpy.types.Menu):
    bl_label = 'Trigger'
    bl_idname = 'MIXXER_MT_light_trigger'

    def draw(self, context):
        sc = context.scene
        it = LB.selected(sc)[1]
        if it is None:
            return
        for k, lab, _d in LB.TRIGGER_ITEMS:
            op = self.layout.operator('mixxer.light_set', text=lab, icon='CHECKMARK' if it.trigger == k else 'BLANK1')
            op.uid, op.trigger = it.uid, k


class MIXXER_MT_light_line(bpy.types.Menu):
    """A light line (its header, or empty space on it)"""
    bl_label = 'Light Line'
    bl_idname = 'MIXXER_MT_light_line'

    def draw(self, context):
        from . import logicui as LU
        LU.SEEN['light_line'] = time.time()
        L = self.layout
        b = LU.MENU.get('light_bar')
        line = int(LU.MENU.get('light_line') or -1)
        sc = context.scene
        ln = LB.line_by_uid(sc, line)[1] if line > 0 else None
        if ln is not None:
            L.label(text=ln.name, icon='LIGHT')
        if b is not None:
            B, e = LB.add_range(sc, b, line=line if line > 0 else None)
            op = L.operator('mixxer.light_add', text='New Lights Here (%s)' % LB.block_label_bars(B, e), icon='ADD')
            op.bar, op.line = b, line
        op = L.operator('mixxer.light_add', text='New Lights at the Playhead', icon='ADD')
        op.line = line
        if ln is None:
            return
        for act, lab, ic in (('SELECT', 'Select Its Lights', 'RESTRICT_SELECT_OFF'),
                             ('RENAME', 'Rename...', 'GREASEPENCIL'),
                             ('MUTE', 'Unmute' if ln.mute else 'Mute', 'HIDE_ON' if ln.mute else 'HIDE_OFF')):
            op = L.operator('mixxer.light_line', text=lab, icon=ic)
            op.action, op.line = act, line
        L.separator()
        n = len(LB.line_selection(sc))
        L.operator('mixxer.light_group_lines', text='Group the %d Selected Lines (Command-G)' % n if n > 1 else
                   'Group This Line (Command-G)', icon='NEWFOLDER')
        L.menu('MIXXER_MT_light_to_group', text='Move to Group', icon='FILE_FOLDER')
        if ln.group:
            op = L.operator('mixxer.light_line', text='Out of Its Group', icon='X')
            op.action, op.line = 'UNGROUP', line
        for act, lab, ic in (('UP', 'Move Up', 'TRIA_UP'), ('DOWN', 'Move Down', 'TRIA_DOWN')):
            op = L.operator('mixxer.light_line', text=lab, icon=ic)
            op.action, op.line = act, line
        L.separator()
        op = L.operator('mixxer.light_line', text='Delete the Line and Its Lights', icon='TRASH')
        op.action, op.line = 'DELETE', line


class MIXXER_MT_light_to_group(bpy.types.Menu):
    bl_label = 'Move to Group'
    bl_idname = 'MIXXER_MT_light_to_group'

    def draw(self, context):
        from . import logicui as LU
        L = self.layout
        sc = context.scene
        u = int(LU.MENU.get('light_line') or -1)
        ln = LB.line_by_uid(sc, u)[1]
        for g in sc.mixxer_lights.groups:
            op = L.operator('mixxer.light_line_to_group', text=g.name,
                            icon='CHECKMARK' if ln is not None and ln.group == g.uid else 'FILE_FOLDER')
            op.line, op.group = u, g.uid
        if not len(sc.mixxer_lights.groups):
            L.label(text='No groups yet: Group This Line makes one')
        L.separator()
        op = L.operator('mixxer.light_line_to_group', text='No Group', icon='X')
        op.line, op.group = u, 0


class MIXXER_MT_light_group(bpy.types.Menu):
    """A group of light lines (its header)"""
    bl_label = 'Light Group'
    bl_idname = 'MIXXER_MT_light_group'

    def draw(self, context):
        from . import logicui as LU
        LU.SEEN['light_group'] = time.time()
        L = self.layout
        sc = context.scene
        u = int(LU.MENU.get('light_group') or -1)
        g = LB.group_by_uid(sc, u)[1]
        if g is None:
            L.label(text='No group')
            return
        L.label(text='%s  ·  %d lines' % (g.name, len(LB.group_lines(sc, u))), icon='FILE_FOLDER')
        for act, lab, ic in (('TOGGLE', 'Close' if g.open else 'Open', 'DISCLOSURE_TRI_DOWN' if g.open else
                              'DISCLOSURE_TRI_RIGHT'),
                             ('MUTE', 'Unmute' if g.mute else 'Mute', 'HIDE_ON' if g.mute else 'HIDE_OFF'),
                             ('RENAME', 'Rename...', 'GREASEPENCIL'),
                             ('SELECT', 'Select Its Lights', 'RESTRICT_SELECT_OFF'),
                             ('NEW_LINE', 'New Line in It', 'SEQUENCE'),
                             ('UNGROUP', 'Ungroup (the lines stay)', 'X'),
                             ('DELETE', 'Delete With Its Lights', 'TRASH')):
            op = L.operator('mixxer.light_group', text=lab, icon=ic)
            op.action, op.group = act, u


class MIXXER_MT_lights_track(bpy.types.Menu):
    """The Lights track"""
    bl_label = 'Lights'
    bl_idname = 'MIXXER_MT_lights_track'

    def draw(self, context):
        from . import logicui as LU
        LU.SEEN['lights_track'] = time.time()
        L = self.layout
        sc = context.scene
        lt = sc.mixxer_lights
        b = LU.MENU.get('light_bar')
        if b is not None:
            L.operator('mixxer.light_add', text='New Lights Here (a line of their own)', icon='ADD').bar = b
        L.operator('mixxer.light_add', text='New Lights at the Playhead', icon='ADD')
        L.operator('mixxer.light_line', text='New Light Line', icon='SEQUENCE').action = 'NEW'
        L.operator('mixxer.light_group_lines', text='Group Selected Lines (Command-G)', icon='NEWFOLDER')
        L.prop(lt, 'open', text='Show the Light Lines')
        L.separator()
        for k, lab in (('S', 'Small'), ('M', 'Medium'), ('L', 'Large')):
            L.operator('mixxer.light_lane', text=lab, icon='CHECKMARK' if lt.lane_size == k else 'NONE').size = k
        L.separator()
        L.operator('mixxer.lights_clear', text='Remove All Lights', icon='X')


class MIXXER_OT_light_tile(bpy.types.Operator):
    """Lights from the library: at the playhead on a line of their own, or the selected lights get them"""
    bl_idname = 'mixxer.light_tile'
    bl_label = 'Use Lights'
    bl_options = {'REGISTER', 'UNDO'}
    lid: bpy.props.StringProperty(default='', options={'SKIP_SAVE'})
    where: bpy.props.EnumProperty(items=[('NEW', 'At the Playhead', ''), ('SELECTED', 'The Selected Lights', '')],
                                  default='NEW', options={'SKIP_SAVE'})

    def execute(self, context):
        from . import logicui as LU
        lid = self.lid or LU.MENU.get('lib_light', '')
        if not lid:
            return {'CANCELLED'}
        sc = context.scene
        if self.where == 'SELECTED':
            it = LB.selected(sc)[1]
            if it is None:
                self.report({'INFO'}, 'Select lights on the Lights track first')
                return {'CANCELLED'}
            give(context, it.uid, lid)
            return {'FINISHED'}
        return {'FINISHED'} if add_at_playhead(context, lid) >= 0 else {'CANCELLED'}


class MIXXER_MT_light_tile(bpy.types.Menu):
    bl_label = 'Lights'
    bl_idname = 'MIXXER_MT_light_tile'

    def draw(self, context):
        from . import logicui as LU
        from .lights import catalog, presets
        LU.SEEN['light_tile'] = time.time()
        L = self.layout
        lid = LU.MENU.get('lib_light', '')
        p = presets.preset(lid)
        L.label(text=('%s  %s' % (p[0], p[1])) if p else '%s  %s' % (lid, catalog.name_of(lid)), icon='LIGHT')
        op = L.operator('mixxer.light_tile', text='New Lights at the Playhead (a line of their own)', icon='ADD')
        op.lid, op.where = lid, 'NEW'
        row = L.row()
        row.enabled = LB.selected(context.scene)[1] is not None
        op = row.operator('mixxer.light_tile', text='Give Them to the Selected Lights', icon='FILE_REFRESH')
        op.lid, op.where = lid, 'SELECTED'


def _group_menus():
    from .lights import catalog
    return [_group_menu(k, lab) for k, lab, _d in catalog.GROUPS if k not in ('DRUMS', 'ALL')]


GROUP_MENUS = _group_menus()
CLASSES = [MIXXER_OT_light_add, MIXXER_OT_light_remove, MIXXER_OT_light_set, MIXXER_OT_light_split,
           MIXXER_OT_light_length, MIXXER_OT_light_line, MIXXER_OT_light_group, MIXXER_OT_light_group_lines,
           MIXXER_OT_light_line_to_group, MIXXER_OT_light_lane, MIXXER_OT_lights_clear, MIXXER_OT_light_tile,
           MIXXER_MT_light_presets, MIXXER_MT_light_length, MIXXER_MT_light_block, MIXXER_MT_light_trigger,
           MIXXER_MT_light_line, MIXXER_MT_light_to_group, MIXXER_MT_light_group, MIXXER_MT_lights_track,
           MIXXER_MT_light_tile] + GROUP_MENUS


def register():
    LB.register()
    for c in CLASSES:
        bpy.utils.register_class(c)
    from .lights import build
    build.register()


def unregister():
    try:
        from .lights import build
        build.unregister()
    except Exception:
        pass
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
    LB.unregister()
