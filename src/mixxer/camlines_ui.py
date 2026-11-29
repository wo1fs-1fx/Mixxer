"""The camera tracks in the Studio's Tracks view (the data: sectioncams.py).

  Cameras   the top track: what is on (the program) as a filmstrip of what the camera sees, bar by bar (Solid-mode
            previews, camstrip.py), each cut named. + adds a camera at the playhead on a line of its own, the
            triangle shows or hides the lines, S / M / L sizes the camera tracks, ↻ makes the previews again. A shot
            dragged from the Shots view onto it starts a new line where it is dropped.
  groups    a folder of camera lines: the triangle opens it (closed: one row with what its cameras show), M mutes
            it; drag its header to move it, double-click to rename it.
  lines     the cameras, on bars. Drag a camera along the bars or onto another line (Option: a copy, Control: by
            beats), its ends for a longer or shorter camera, its loop handle for longer or shorter laps; ×2 / ½ for
            its speed; Shift-click: another shot; Command-click: in or out of the selection; drag over empty space:
            select the cameras in the box (Shift / Command: add them); + on empty space (or double-click there): a
            new camera there; Delete: the selected cameras go. A line's header: click to select it (Command: more),
            drag it up or down (into or out of a group), M mutes it, + adds a camera at the playhead on it.

Every line has a colour of its own (sectioncams.LINE_COLORS) and its cameras wear it, like regions in Logic: in the
lines, in a closed group's row and in the Cameras track's cuts. A new camera is New Cameras long (1, 2, 4 or 8 bars:
the Shots view's Length buttons). Where cameras on different lines overlap, the one that started last is on; the
parts of a camera that are not on are shaded (and say which camera is on there).
"""
import math
import time

import bpy

from . import audioview as av
from . import bpmcams as BC
from . import sectioncams as SCM
from . import transport

CAM_HI = (0.62, 0.86, 1.0, 1.0)
GROUP_COLOR = (0.55, 0.62, 0.78)
LINE_COLS = SCM.LINE_COLORS       # a line's colour, worn by its cameras
FILL_K, BAR_K = 0.52, 0.66        # a camera's body and its name bar: its line's colour this dark (white names read)
EMPTY_CODE = '__empty__'          # the Shots view's Empty Camera tile
ROW_KINDS = ('cams', 'camgroup', 'camline')
CLIP_ZONES = ('cam_block', 'cam_edge', 'shot_lap', 'cam_speed', 'cam_prog')
ZONES = CLIP_ZONES + ('cam_gap', 'cam_gap_add', 'cam_add_here', 'cam_size', 'cam_refresh', 'cam_prog_lane',
                      'cams_toggle', 'cams_head', 'cam_group_head', 'cam_group_toggle', 'cam_group_mute',
                      'cam_group_lane', 'cam_line_head', 'cam_line_mute', 'cam_line_add')
LIB = {}                          # Tracks area -> the shot being dragged in from the Shots view (drawn as a ghost)

def _nb(sc, cap=False):
    return SCM.a_new_camera(sc, cap)


HINTS = {         # (a function of the scene: the text says how long a new camera is)
    'cam_block': 'Camera: drag along the bars or onto another line (Option: a copy, Control: by beats)  ·  '
                 'Shift-click: another shot  ·  Command-click: select more  ·  double-click: the shot library  ·  '
                 'right-click: its length and more  ·  Delete: remove',
    'cam_edge': 'Drag the camera\'s end: longer or shorter, on the bars (Control: by beats)',
    'cam_speed': '×2: the shot twice as fast (half the bars a lap)  ·  ½: half as fast (twice the bars a lap)',
    'shot_lap': 'Loop handle: drag to make one lap of the shot longer or shorter, in half bars (Shift: whole bars)  ·  '
                'double-click: 1 bar  ·  right-click: bars per lap',
    'cam_gap': lambda sc: 'Drag: select the cameras in the box (Shift: add to them)  ·  click: select the line  ·  '
                          'double-click or +: %s here  ·  right-click: more' % _nb(sc),
    'cam_gap_add': lambda sc: '%s here on this line (drag its end for more or less)' % _nb(sc, True),
    'cam_add_here': lambda sc: '%s at the playhead on a line of its own: it is on there (drag its end for more or '
                               'less)' % _nb(sc, True),
    'cam_size': 'Camera tracks\' size: compact, filmstrip, large filmstrip',
    'cam_refresh': 'Make the camera previews (what the camera sees, Solid mode) again now',
    'cam_prog': 'What is on here (the camera that started last, in its line\'s colour)  ·  click: select it  ·  '
                'Shift-click: another shot  ·  double-click: the shot library',
    'cam_prog_lane': lambda sc: 'The cameras\' program: what the song shows, bar by bar  ·  drop a shot here: a new '
                                'line on top  ·  double-click: %s here' % _nb(sc),
    'cams_toggle': 'Show / hide the camera lines',
    'cams_head': 'Cameras: what the song shows  ·  right-click: camera options',
    'cam_group_head': 'Camera group: click to select its lines  ·  drag to move it  ·  double-click: rename  ·  '
                      'right-click: more',
    'cam_group_toggle': 'Open / close the group (closed: one row with what its cameras show)',
    'cam_group_mute': 'Mute the group: its cameras are left out',
    'cam_group_lane': 'Camera group  ·  double-click: open / close',
    'cam_line_head': 'Camera line: click to select it (Command: more)  ·  drag up / down, into or out of a group  ·  '
                     'double-click: rename  ·  right-click: group, move, delete',
    'cam_line_mute': 'Mute this line: its cameras are left out (the cameras under them show)',
    'cam_line_add': lambda sc: '%s at the playhead on this line' % _nb(sc, True),
}


# ====================================================================================== rows
def rows(scene):
    """The camera rows of the track list, top to bottom: [(kind, key)]: the Cameras track, then (while it is open)
    each group's header and each line (a closed group: its header only)."""
    st = getattr(scene, 'mixxer_shots', None)
    if st is None or not scene.get('mixxer_song') or scene.get('mx_live'):
        return []
    out = [('cams', 'cams')]
    if not st.cams_open:
        return out
    groups = {g.uid: g for g in st.groups}
    seen = set()
    for ln in st.lines:
        g = groups.get(ln.group)
        if g is not None:
            if g.uid not in seen:
                seen.add(g.uid)
                out.append(('camgroup', g.uid))
            if not g.open:
                continue
        out.append(('camline', ln.uid))
    return out


ROW_MIN = {'COMPACT': (26.0, 22.0), 'FILM': (60.0, 40.0), 'LARGE': (84.0, 58.0)}     # (Cameras, a line) at least


def row_height(scene, kind, key, lh, ui):
    """A camera row's height: the tracks' height times the camera tracks' size (S / M / L), the Cameras track a
    little taller (its filmstrip), an open group's header thin."""
    st = scene.mixxer_shots
    size = st.lane_size if st.lane_size in ROW_MIN else 'FILM'
    if kind == 'camgroup':
        g = SCM.group_by_uid(scene, key)[1]
        if g is not None and g.open:
            return 24 * ui
    k = SCM.LANE_H.get(size, 1.0)
    lo_c, lo_l = ROW_MIN[size]
    if kind == 'cams':
        return max(lo_c * ui, lh * k * 1.25)
    return max(lo_l * ui, lh * k)


# ====================================================================================== drawing helpers
class _Cam:
    """What the camera painters share in one redraw."""


def ctx(c):
    cc = getattr(c, 'cam', None)
    if cc is not None:
        return cc
    from . import camstrip
    sc = c.scene
    cc = _Cam()
    cc.st = sc.mixxer_shots
    cc.prog = SCM.resolve(sc)
    cc.vis = {}
    for a, e, u in cc.prog:
        cc.vis.setdefault(u, []).append((a, e))
    cc.items = {it.uid: it for it in cc.st.blocks}
    cc.sel = set(SCM.selection(sc))
    cc.active = int(sc.get('mx_sel_shot', -1))
    cc.lsel = set(SCM.line_selection(sc))
    from . import logicui as LU
    cc.drag = LU.DRAG.get(c.ak) or {}
    cc.hz = LU.HOVER_Z.get(c.ak)
    cc.mxy = LU.HOVER_XY.get(c.ak)
    camstrip.seen(sc)
    cc.d = camstrip.index(sc)
    cc.tex = camstrip.texture(sc) if cc.d else None
    cc.clips = SCM.drum_clips(sc) if any(it.drum for it in cc.st.blocks) else []
    cc.lo, cc.hi = SCM.song_bars(sc)
    cc.lidx = {ln.uid: i for i, ln in enumerate(cc.st.lines)}
    cc.lcol = {ln.uid: LINE_COLS[SCM.color_id(ln, i)] for i, ln in enumerate(cc.st.lines)}
    cc.muted = {ln.uid: SCM.line_muted(sc, ln) for ln in cc.st.lines}
    c.cam = cc
    return cc


def _tb(c, b):
    return transport.time_at_bar(c.scene, b)


def _xs(c, b0, b1):
    """(xa, xe) of bars b0..b1 cut to the view, or None when none of it shows."""
    a, e = max(_tb(c, b0), c.t0), min(_tb(c, b1), c.t1)
    if e <= a:
        return None
    return c.xt(a), c.xt(e)


def clip_kind(it):
    return 'empty' if it.empty else 'drum' if it.drum else 'bpm' if it.bpmcam else 'shot' if it.shot else 'lights'


def _muted_col(col):
    return tuple(0.55 * x + 0.45 * 0.5 for x in col[:3]) + (col[3] if len(col) > 3 else 1.0,)


def line_color(cc, luid):
    """A line's colour (its header's stripe, its cameras)."""
    return cc.lcol.get(luid, LINE_COLS[0])


def clip_color(cc, it, k=FILL_K, a=0.95):
    """A camera in its line's colour, k as bright (its body: FILL_K, its name bar: BAR_K)."""
    r, g, b = line_color(cc, it.line)
    return (r * k, g * k, b * k, a)


def _film(c, cc, xa, xe, fy0, fy1, quads):
    """What the camera sees (the program's bar tiles) along xa..xe."""
    from . import camstrip
    if cc.tex is None or xe - xa <= 4 * c.G.ui:
        return
    th = max(fy1 - fy0, 1.0)
    d = cc.d
    tw = th * float(d['w']) / float(d['h'])
    x = xa
    while x < xe - 1:
        w = min(tw, xe - x)
        tm = c.t0 + (x + 0.5 * w - c.X0) / max(c.X1 - c.X0, 1.0) * c.span
        k = camstrip.bar_tile(d, transport.bar_position(c.scene, tm))
        if k is not None:
            u0, v0, u1, v1 = camstrip.uv(d, k)
            quads.append((x, fy0, x + w, fy1, u0, v0, u0 + (u1 - u0) * w / tw, v1))
        x += tw


def _flush(cc, quads):
    from . import camstrip
    if quads and cc.tex is not None:
        camstrip.draw_quads(quads, cc.tex)
    del quads[:]


def _label(it, scene):
    from .shots import beatlights as BL
    if it is None:
        return 'Orbit camera'
    if it.empty:
        txt = SCM.clip_name(it)
    elif it.drum:
        txt = SCM.clip_name(it)
    elif it.bpmcam:
        txt = SCM.clip_name(it) + ('   ·  energy %g' % round(float(it.energy), 2) if abs(it.energy - 1.0) > 1e-3
                                   else '')
    elif it.shot:
        N = SCM.lap_now(scene, it)
        txt = SCM.clip_name(it) + ('   ·  %s%s' % ('Auto · ' if it.lap_auto else '', SCM.fmt_bars(N) + ' a lap')
                                   if N is not None else '')
    else:
        txt = 'Orbit camera'
    if it.lights != 'OFF':
        names = {k: lab for k, lab, _d in BL.PATTERNS}
        txt += '   ✦ %s · %s' % (names.get(it.lights, it.lights), BL.TRIG.get(it.trigger, ('', ''))[1])
    return txt


# ====================================================================================== lanes
def draw_lane(c, kind, key, y0, y1):
    if kind == 'cams':
        _master_lane(c, y0, y1)
    elif kind == 'camgroup':
        _group_lane(c, key, y0, y1)
    else:
        _line_lane(c, key, y0, y1)


def _bg(c, y0, y1, col=(0.150, 0.154, 0.168, 1.0)):
    c.G.rect(c.X0, y0, c.X1, y1, col)


def _master_lane(c, y0, y1):
    """The program: what the camera sees all along the song, the cuts named."""
    from . import logicui as LU
    G, ui, sc = c.G, c.G.ui, c.scene
    cc = ctx(c)
    h = y1 - y0
    _bg(c, y0, y1, (0.135, 0.138, 0.15, 1.0))
    LU.add(c.ak, c.X0, y0, c.X1, y1, 'cam_prog_lane')
    big = h > 34 * ui
    lab_h = 14 * ui if big else 0.0
    fy0, fy1 = y0 + 3 * ui, y1 - lab_h - 1 * ui
    xs = _xs(c, cc.lo, cc.hi)
    quads = []
    if big and xs is not None:
        _film(c, cc, xs[0] + 1, xs[1] - 1, fy0, fy1, quads)
        _flush(cc, quads)
    ty = y1 - lab_h + 2 * ui if big else y0 + h / 2 - 4 * ui
    cuts = []
    spans, cur = [], cc.lo
    for a, e, u in cc.prog:
        if a > cur + SCM.EPS:
            spans.append((cur, a, None))
        spans.append((a, e, u))
        cur = max(cur, e)
    if cc.hi > cur + SCM.EPS:
        spans.append((cur, cc.hi, None))
    for a, e, u in spans:
        x = _xs(c, a, e)
        if x is None:
            continue
        xa, xe = x
        it = cc.items.get(u) if u is not None else None
        if it is None:
            if big:
                G.rect(xa + 1, fy0, xe - 1, fy1, (0.0, 0.0, 0.0, 0.35))
                G.rect(xa + 1, y1 - lab_h - 1 * ui, xe - 1, y1 - 2 * ui, (0.0, 0.0, 0.0, 0.32))
            else:
                G.rect(xa + 1, y0 + 2 * ui, xe - 1, y1 - 2 * ui, (0.10, 0.10, 0.11, 0.9))
            if xe - xa > 40 * ui:
                G.text_fit(xa + 5 * ui, ty, 'Orbit camera', 8, TH_DIM, xe - xa - 10 * ui)
            continue
        if big:                                       # the cut's name bar in its camera's line colour
            G.rect(xa + 1, y1 - lab_h - 1 * ui, xe - 1, y1 - 2 * ui, clip_color(cc, it, BAR_K, 1.0))
        else:
            G.rrect(xa + 1, y0 + 2 * ui, xe - 1, y1 - 2 * ui, 3 * ui, clip_color(cc, it, BAR_K, 0.95))
        if it.lights != 'OFF':
            c3 = tuple(it.color)
            G.rect(xa + 1, y0 + 2 * ui, xe - 1, y0 + 4 * ui, (c3[0], c3[1], c3[2], 0.95))
        if u in cc.sel:
            G.rrect_line(xa + 1, y0 + 2 * ui, xe - 1, y1 - 2 * ui, 3 * ui, (1, 1, 1, 0.85 if u == cc.active else 0.5),
                         1.4)
        if xe - xa > 26 * ui:
            G.text_fit(xa + 5 * ui, ty, SCM.clip_name(it), 8, (1, 1, 1, 0.95), xe - xa - 10 * ui)
        LU.add(c.ak, xa, y0, xe, y1, 'cam_prog', uid=u, line=it.line)
        if c.t0 < _tb(c, a) < c.t1:
            cuts += [(xa, y0 + 2 * ui), (xa, y1 - 2 * ui)]
    G.segs(cuts, (1.0, 1.0, 1.0, 0.75), width=1.4 * ui)
    _drum_ticks(c, cc, None, y0, y1, prog=True)


TH_DIM = (0.58, 0.58, 0.60, 1.0)


def _group_lane(c, gid, y0, y1):
    """An open group: where its cameras are (thin bars); closed: what its cameras show, as cameras you can click,
    drag and resize (each stays on its own line)."""
    from . import logicui as LU
    G, ui, sc = c.G, c.G.ui, c.scene
    cc = ctx(c)
    g = SCM.group_by_uid(sc, gid)[1]
    if g is None:
        return
    mine = [ln.uid for ln in cc.st.lines if ln.group == gid]
    _bg(c, y0, y1, (0.158, 0.162, 0.178, 1.0))
    LU.add(c.ak, c.X0, y0, c.X1, y1, 'cam_group_lane', group=gid)
    gm = g.mute
    if g.open:                                        # where its cameras are: thin bars in their lines' colours
        for it in cc.st.blocks:
            if it.line not in mine:
                continue
            x = _xs(c, it.b0, it.b1)
            if x is not None:
                G.rect(x[0] + 1, y0 + 9 * ui, x[1] - 1, y0 + 14 * ui, clip_color(cc, it, 1.0, 0.35 if gm else 0.8))
        return
    prog = SCM.resolve(sc, only=set(mine), muted=True)
    h = y1 - y0
    big = h > 34 * ui
    lab_h = 14 * ui if big else 0.0
    ty = y1 - lab_h + 2 * ui if big else y0 + h / 2 - 4 * ui
    for a, e, u in prog:
        it = cc.items.get(u)
        x = _xs(c, a, e)
        if it is None or x is None:
            continue
        _clip_box(c, cc, it, a, e, x[0], x[1], y0, y1, big, lab_h, ty, muted=cc.muted.get(it.line, False),
                  piece=True)


def _line_lane(c, luid, y0, y1):
    from . import logicui as LU
    G, ui, sc = c.G, c.G.ui, c.scene
    cc = ctx(c)
    i, ln = SCM.line_by_uid(sc, luid)
    if ln is None:
        return
    h = y1 - y0
    big = h > 34 * ui
    lab_h = 14 * ui if big else 0.0
    _bg(c, y0, y1, (0.168, 0.170, 0.182, 1.0) if luid not in cc.lsel else (0.19, 0.195, 0.215, 1.0))
    LU.add(c.ak, c.X0, y0, c.X1, y1, 'cam_gap', line=luid)
    ty = y1 - lab_h + 2 * ui if big else y0 + h / 2 - 4 * ui
    muted = cc.muted.get(luid, False)
    mine = [it for it in cc.st.blocks if it.line == luid]
    for it in mine:
        x = _xs(c, it.b0, it.b1)
        if x is None:
            continue
        _clip_box(c, cc, it, it.b0, it.b1, x[0], x[1], y0, y1, big, lab_h, ty, muted=muted)
    _gap_plus(c, cc, luid, y0, y1, big, lab_h, ty)


def _gap_plus(c, cc, luid, y0, y1, big, lab_h, ty):
    """The mouse over empty space on a line: + there (a new camera from that bar)."""
    from . import logicui as LU
    G, ui, sc = c.G, c.G.ui, c.scene
    hz, mxy = cc.hz, cc.mxy
    if hz is None or mxy is None or hz.kind not in ('cam_gap', 'cam_gap_add') or hz.d.get('line') != luid or \
            cc.drag.get('kind') or not (y0 <= mxy[1] <= y1) or mxy[0] < c.X0:
        return
    bm = hz.d.get('bar') if hz.kind == 'cam_gap_add' else LU._bar_x(c.ak, sc, mxy[0])
    if bm is None or SCM.on_line_at(sc, luid, bm) is not None:
        return
    B, e, _cur = SCM.add_range(sc, bm, line=luid)
    x = _xs(c, B, e)
    if x is None or e - B < SCM.MIN_BLOCK:
        return
    gx0, gx1 = x
    lc = line_color(cc, luid)
    G.rrect(gx0 + 1, y0 + 2 * ui, gx1 - 1, y1 - 2 * ui, 3 * ui, lc + (0.16,))
    G.rrect_line(gx0 + 1, y0 + 2 * ui, gx1 - 1, y1 - 2 * ui, 3 * ui, lc + (0.75,), 1.0)
    cx = gx0 + 11 * ui
    cy = (y0 + y1) / 2
    on = hz.kind == 'cam_gap_add'
    G.circle(cx, cy, 7.5 * ui, CAM_HI if on else (0.40, 0.56, 0.68, 1.0))
    G.text(cx, cy, '+', 10, (0.05, 0.08, 0.1, 1.0), align='CENTER', vcenter=True)
    if gx1 - cx > 60 * ui:
        G.text_fit(cx + 11 * ui, cy - 4 * ui, 'New camera  ·  %s' % SCM.block_label_bars(B, e), 8,
                   (1, 1, 1, 0.9), gx1 - cx - 16 * ui)
    LU.add(c.ak, cx - 10 * ui, cy - 10 * ui, cx + 10 * ui, cy + 10 * ui, 'cam_gap_add', line=luid, bar=B)


def _clip_box(c, cc, it, b0, b1, xa, xe, y0, y1, big, lab_h, ty, muted=False, piece=False):
    """A camera (or, piece: the part of it a closed group shows): its colour, what it sees where it is on (shaded
    where another camera is on), its name, laps, cuts, lights, ends, ×2 / ½."""
    from . import logicui as LU
    G, ui, sc = c.G, c.G.ui, c.scene
    uid = it.uid
    drag = cc.drag
    moving = drag.get('kind') in ('cam_move', 'cam_edge') and uid in (drag.get('uids') or [drag.get('uid')]) and \
        drag.get('moved') and not drag.get('copy')
    col = clip_color(cc, it)                          # its line's colour (like a region in Logic)
    bar = clip_color(cc, it, BAR_K, 1.0)
    edge = clip_color(cc, it, 1.0, 0.9)
    if muted:
        col, bar, edge = _muted_col(col), _muted_col(bar), _muted_col(edge)
    G.rrect(xa + 1, y0 + 2 * ui, xe - 1, y1 - 2 * ui, 3 * ui, col)
    fy0, fy1 = y0 + 3 * ui, y1 - lab_h - 1 * ui
    on_air = cc.vis.get(uid, [])
    if big:
        quads = []
        for a, e in on_air:
            a, e = max(a, b0), min(e, b1)
            x = _xs(c, a, e) if e > a else None
            if x is not None:
                _film(c, cc, max(x[0], xa + 2), min(x[1], xe - 2), fy0, fy1, quads)
        _flush(cc, quads)
    # the parts another camera covers: shaded, with the name of what is on there
    if not piece:
        cur = b0
        holes = []
        for a, e in sorted(on_air) + [(b1, b1)]:
            if a > cur + SCM.EPS:
                holes.append((cur, min(a, b1)))
            cur = max(cur, e)
        for a, e in holes:
            x = _xs(c, a, e)
            if x is None:
                continue
            G.rect(max(x[0], xa + 1), y0 + 2 * ui, min(x[1], xe - 1), y1 - 2 * ui, (0.0, 0.0, 0.0, 0.5))
            hatch = []
            step = 7 * ui
            hx = max(x[0], xa + 1) - (max(x[0], xa + 1) % step)
            while hx < min(x[1], xe - 1):
                hatch += [(max(hx, x[0], xa + 1), y1 - 3 * ui), (max(hx, x[0], xa + 1) + 3 * ui, y1 - 6 * ui)]
                hx += step
            G.segs(hatch, (1, 1, 1, 0.12))
            if not muted and x[1] - x[0] > 70 * ui:
                ov = SCM.block_at(sc, 0.5 * (a + e), cc.prog)[1]
                if ov is not None:
                    G.text_fit(max(x[0], xa) + 4 * ui, y0 + 5 * ui, 'under %s' % SCM.clip_name(ov), 7,
                               (1, 1, 1, 0.55), x[1] - x[0] - 8 * ui)
    if big:                                           # the name bar on top, in the line's colour
        G.rect(xa + 2, y1 - lab_h - 1 * ui, xe - 2, y1 - 3 * ui, bar)
    if it.lights != 'OFF':
        c3 = tuple(it.color)
        G.rect(xa + 2, y0 + 2 * ui, xe - 2, y0 + 4 * ui, (c3[0], c3[1], c3[2], 0.95))
    sel = uid in cc.sel
    if sel:
        G.rrect_line(xa + 1, y0 + 2 * ui, xe - 1, y1 - 2 * ui, 3 * ui, (1, 1, 1, 0.9 if uid == cc.active else 0.6),
                     1.6 if uid == cc.active else 1.2)
    elif xe - xa > 6 * ui:                            # its frame in the line's colour
        G.rrect_line(xa + 1, y0 + 2 * ui, xe - 1, y1 - 2 * ui, 3 * ui, edge, 1.0)
    bw2 = 17 * ui
    room = xe - xa - 9 * ui
    real_l, real_r = _tb(c, b0) >= c.t0 - 1e-6, _tb(c, b1) <= c.t1 + 1e-6
    speed = bool(it.shot and not it.drum and not it.empty and not moving and xe - xa > 130 * ui and real_r and
                 abs(b1 - it.b1) < SCM.EPS)
    if speed:
        room -= 2 * bw2 + 6 * ui
    G.text_fit(xa + 5 * ui, ty, _label(it, sc), 8, (1, 1, 1, 0.95) if not muted else (1, 1, 1, 0.55), room)
    LU.add(c.ak, xa, y0, xe, y1, 'cam_block', uid=uid, line=it.line)
    if it.shot and not it.drum and not it.empty and big and not piece:
        _laps(c, cc, it, xa, xe, y0, y1, fy0, fy1)
    if it.drum:
        _drum_ticks(c, cc, it, y0, y1, xa=xa, xe=xe, big=big, fy0=fy0)
    elif SCM.is_bpm(it) and not moving:
        _bpm_ticks(c, cc, it, xa, xe, y0, y1, fy0, fy1)
    if moving:
        G.rrect(xa + 1, y0 + 2 * ui, xe - 1, y1 - 2 * ui, 3 * ui, (0.0, 0.0, 0.0, 0.55))
    hz = cc.hz
    hov = hz is not None and hz.kind in ('cam_block', 'cam_edge', 'shot_lap', 'cam_speed') and hz.d.get('uid') == uid
    for side, x_e, real, at_edge in (('L', xa, real_l, abs(b0 - it.b0) < SCM.EPS),
                                     ('R', xe, real_r, abs(b1 - it.b1) < SCM.EPS)):
        if not real or not at_edge or xe - xa < 14 * ui:
            continue
        ex0, ex1 = (x_e, x_e + 5 * ui) if side == 'L' else (x_e - 5 * ui, x_e)
        if hov or sel:
            hot_e = hz is not None and hz.kind == 'cam_edge' and hz.d.get('uid') == uid and hz.d.get('side') == side
            G.rect(ex0 + (1 * ui if side == 'L' else 2 * ui), y0 + 5 * ui,
                   ex1 - (2 * ui if side == 'L' else 1 * ui), y1 - 5 * ui, (1.0, 1.0, 1.0, 0.95 if hot_e else 0.45))
        LU.add(c.ak, ex0, y0, ex1, y1, 'cam_edge', uid=uid, side=side, line=it.line)
    if speed:
        by0, by1 = (y1 - lab_h + 1.5 * ui, y1 - 3 * ui) if big else (y0 + 3 * ui, y1 - 3 * ui)
        for k3, (lab, f) in enumerate((('½', 0.5), ('×2', 2.0))):
            bx1 = xe - 6 * ui - (1 - k3) * (bw2 + 3 * ui)
            bx0 = bx1 - bw2
            hb = hz is not None and hz.kind == 'cam_speed' and hz.d.get('uid') == uid and hz.d.get('f') == f
            G.rrect(bx0, by0, bx1, by1, 3 * ui, (0.40, 0.56, 0.68, 1.0) if hb else (0.10, 0.18, 0.25, 0.92))
            G.text((bx0 + bx1) / 2, (by0 + by1) / 2, lab, 8, (1.0, 1.0, 1.0, 1.0), align='CENTER', vcenter=True)
            LU.add(c.ak, bx0, by0, bx1, by1, 'cam_speed', uid=uid, f=f, line=it.line)


def _laps(c, cc, it, xa, xe, y0, y1, fy0, fy1):
    """A shot's laps (like a Logic loop's repeats) and the loop handle at the end of its first lap."""
    from . import logicui as LU
    G, ui, sc = c.G, c.G.ui, c.scene
    li = SCM.lap_info(sc, it.uid)
    if li is None:
        return
    B0, N, Be = li
    drag = cc.drag
    live = drag.get('kind') == 'shot_lap' and drag.get('uid') == it.uid
    if live:
        N = drag['N']
    segs = []
    xl0 = c.xt(transport.time_at_bar(sc, B0))
    xl1 = c.xt(transport.time_at_bar(sc, B0 + N))
    k = 1
    while k < 600 and xl1 - xl0 > 6 * ui:          # (zoomed far out the repeats would be a solid block)
        B = B0 + k * N
        if B >= Be - 1e-6:
            break
        x = c.xt(transport.time_at_bar(sc, B))
        if xa + 2 < x < xe - 2:
            segs += [(x, fy0), (x, fy1)]
        k += 1
    G.segs(segs, (1, 1, 1, 0.45))
    if xl1 > xa and xl0 < xe:
        G.rect(max(xl0, xa + 2), y1 - 4 * ui, min(xl1, xe - 2), y1 - 2 * ui, (0.62, 0.86, 1.0, 0.95))
    xh = min(max(xl1, xa + 7 * ui), xe - 3 * ui)
    if not (xa <= xh <= xe) or (not live and xe - xh < 12 * ui):      # (at the camera's end: its edge handle)
        return
    hot_ = LU.hot(c.ak, xh - 6 * ui, y0, 'shot_lap') or live
    hc = (1.0, 1.0, 1.0, 1.0) if hot_ else (0.78, 0.88, 0.98, 0.9)
    G.rrect(xh - 3 * ui, fy0 + 1 * ui, xh + 3 * ui, fy1 - 1 * ui, 1.5 * ui, hc)
    gx = [(xh - 1 * ui, fy0 + 0.3 * (fy1 - fy0)), (xh - 1 * ui, fy0 + 0.7 * (fy1 - fy0)),
          (xh + 1 * ui, fy0 + 0.3 * (fy1 - fy0)), (xh + 1 * ui, fy0 + 0.7 * (fy1 - fy0))]
    G.segs(gx, (0.2, 0.3, 0.4, 1.0))
    LU.add(c.ak, xh - 6 * ui, y0, xh + 6 * ui, y1, 'shot_lap', uid=it.uid, B0=B0, N=N, line=it.line)
    if live:
        lab = '%s a lap' % SCM.fmt_bars(N)
        G.rrect(xh + 6 * ui, fy0 + 2 * ui, xh + 92 * ui, fy0 + 16 * ui, 3 * ui, (0.05, 0.05, 0.06, 0.92))
        G.text(xh + 10 * ui, fy0 + 6 * ui, lab, 8, (1.0, 1.0, 1.0, 1.0))


def _bpm_ticks(c, cc, it, xa, xe, y0, y1, fy0, fy1):
    """A BPM Camera's cuts (a line at each, as Drum Cam's) and its hits on the 4s and downbeats (short ticks at its
    foot), from its plan: where it really cuts and hits at the song's tempo there."""
    G, ui, sc = c.G, c.G.ui, c.scene
    try:
        p, F0, _F1 = SCM.bpm_plan(sc, it)
    except Exception:
        p = None
    if p is None:
        return
    sf, fps = transport.start_frame(sc), transport.fps(sc)
    cuts, hits = [], []
    for f in p.cuts:
        t = (f + F0 - 1 - sf) / fps
        if c.t0 <= t <= c.t1:
            x = c.xt(t)
            if xa + 2 < x < xe - 2:
                cuts += [(x, fy0 + 1 * ui), (x, fy1 - 1 * ui)]
    if (xe - xa) / max(1.0, len(p.hits)) > 3 * ui:     # (zoomed far out the ticks would be a solid block)
        for f, k in BC.hits(p):
            if k == 'cut' or BC.beat_weight(p, f, k) < 1.0:
                continue
            t = (f + F0 - 1 - sf) / fps
            if c.t0 <= t <= c.t1:
                x = c.xt(t)
                if xa + 2 < x < xe - 2:
                    hits += [(x, y0 + 3 * ui), (x, y0 + 8 * ui)]
    G.segs(hits, (0.86, 0.80, 1.0, 0.8), width=1.2)
    G.segs(cuts, (0.86, 0.80, 1.0, 0.95), width=1.6)


def _drum_ticks(c, cc, it, y0, y1, xa=None, xe=None, big=False, fy0=None, prog=False):
    """Drum Cam's cuts: a line at each, its shot named; on the program row only where they are on; Change Every's
    step line along a Drum Cam camera."""
    G, ui = c.G, c.G.ui
    if not cc.clips:
        return
    segs = []
    for cl in cc.clips:
        u = cl.get('index')
        if prog:
            on = cc.vis.get(u, [])
            ba, be = transport.bar_position(c.scene, cl['start']), transport.bar_position(c.scene, cl['end'])
            if not any(a - SCM.EPS <= ba < e for a, e in on):
                continue
            x = c.xt(cl['start'])
            if c.X0 < x < c.X1:
                segs += [(x, y0 + 2 * ui), (x, y1 - 2 * ui)]
            continue
        if u != it.uid:
            continue
        x = c.xt(cl['start'])
        if xa + 2 < x < xe - 1:
            segs += [(x, y0 + 2 * ui), (x, y1 - 2 * ui)]
        x1 = min(c.xt(cl['end']), xe - 2)
        if big and x1 - max(x, xa) > 46 * ui:
            G.text_fit(max(x, xa) + 3 * ui, fy0 + 9 * ui, cl.get('code', ''), 7, (1.0, 0.86, 0.6, 0.95),
                       x1 - max(x, xa) - 6 * ui)
    G.segs(segs, (1.0, 0.72, 0.3, 0.95 if not prog else 0.6), width=2.0 if not prog else 1.2)
    if not prog and it is not None:
        _change_every(c, it, xa, xe, y0)


def _change_every(c, it, xa, xe, y0):
    """Drum Cam's Change Every along the camera (a step line at its foot; its keyframes as diamonds)."""
    from .shots import drumcam as DC
    G, ui, sc = c.G, c.G.ui, c.scene
    at = SCM.every_fn(sc)

    def lvl(n):
        if n >= DC.SONG:
            return 1.0
        if n >= DC.SECTION:
            return 0.85
        return 0.12 + 0.6 * math.log2(max(n, 1)) / 4.0
    yb, hh = y0 + 4 * ui, 7 * ui
    keys = SCM.every_keys(sc)
    sf, fps = transport.start_frame(sc), transport.fps(sc)
    s0, s1 = transport.time_at_bar(sc, it.b0), transport.time_at_bar(sc, it.b1)
    b_lo = int(math.floor(transport.bar_position(sc, max(s0, c.t0))))
    b_hi = int(math.ceil(transport.bar_position(sc, min(s1, c.t1))))
    pts, last = [], None
    for B in range(b_lo, b_hi + 1):
        tb_ = min(max(transport.time_at_bar(sc, B), s0, c.t0), s1, c.t1)
        n = at(tb_)
        x = min(max(c.xt(tb_), xa + 2), xe - 2)
        y = yb + hh * lvl(n)
        if last is not None and last[1] != y:
            pts.append((x, last[1]))
        pts.append((x, y))
        if last is None or last[2] != n:
            G.text(x + 2 * ui, y + 2 * ui, DC.fmt_every(n), 6.5, (1.0, 0.86, 0.6, 0.95))
        last = (x, y, n)
    if len(pts) > 1:
        G.strip(pts, (1.0, 0.72, 0.3, 0.95), width=1.5)
    for f, n in keys:
        tk = (f - sf) / fps
        if s0 - 1e-3 <= tk < s1 and c.t0 <= tk <= c.t1:
            x, y = c.xt(tk), yb + hh * lvl(n)
            G.poly([(x, y - 3 * ui), (x + 3 * ui, y), (x, y + 3 * ui), (x - 3 * ui, y)], (1.0, 0.86, 0.4, 1.0))


# ====================================================================================== headers
def draw_header(c, kind, key, y0, y1):
    if kind == 'cams':
        _master_header(c, y0, y1)
    elif kind == 'camgroup':
        _group_header(c, key, y0, y1)
    else:
        _line_header(c, key, y0, y1)


def _tri(G, tx, ty, s, open_, col):
    if open_:
        G.tri((tx - s, ty + s * 0.55), (tx + s, ty + s * 0.55), (tx, ty - s * 0.85), col)
    else:
        G.tri((tx - s * 0.55, ty + s), (tx - s * 0.55, ty - s), (tx + s * 0.85, ty), col)


def _cam_glyph(G, x, y, s, col):
    """A small film camera."""
    G.rrect(x - s, y - 0.6 * s, x + 0.45 * s, y + 0.6 * s, 0.25 * s, col)
    G.tri((x + 0.45 * s, y), (x + 1.05 * s, y + 0.55 * s), (x + 1.05 * s, y - 0.55 * s), col)


def _small_button(G, ak, x0, y0, x1, y1, label, kind, on=False, on_color=None, **d):
    from . import logicui as LU
    return LU.button(G, ak, x0, y0, x1, y1, label, kind, on=on, on_color=on_color, size=8, **d)


def _master_header(c, y0, y1):
    from . import camstrip
    from . import logicui as LU
    G, ui, ak, X0, sc = c.G, c.G.ui, c.ak, c.X0, c.scene
    cc = ctx(c)
    st = cc.st
    G.rect(0, y0 + 1, X0 - 1, y1 - 1, (0.215, 0.222, 0.245, 1.0))
    G.rect(0, y0 + 1, 4 * ui, y1 - 1, CAM_HI)
    LU.add(ak, 0, y0, X0, y1, 'cams_head')
    ty = y1 - 13 * ui
    tx = 13 * ui
    _tri(G, tx, ty, 4.2 * ui, st.cams_open, LU.TH['text'])
    LU.add(ak, tx - 9 * ui, ty - 9 * ui, tx + 9 * ui, ty + 9 * ui, 'cams_toggle')
    on = any(it.shot or it.drum or it.empty for it in st.blocks)
    _cam_glyph(G, 30 * ui, ty, 5 * ui, CAM_HI if on else LU.TH['dim'])
    nl = len(st.lines)
    G.text_fit(42 * ui, y1 - 17 * ui, 'Cameras', 11, LU.TH['text'], X0 - 42 * ui - 70 * ui)
    if nl and y1 - y0 > 34 * ui:
        G.text_fit(42 * ui, y1 - 29 * ui, '%d line%s' % (nl, '' if nl == 1 else 's'), 7.5, LU.TH['dim'], 70 * ui)
    bx = X0 - 26 * ui
    _small_button(G, ak, bx, y1 - 22 * ui, bx + 19 * ui, y1 - 6 * ui, '+', 'cam_add_here')
    if y1 - y0 > 34 * ui:
        by0, by1 = y0 + 5 * ui, y0 + 18 * ui
        for k2, (zk, lab) in enumerate((('cam_size', {'COMPACT': 'S', 'FILM': 'M', 'LARGE': 'L'}[st.lane_size]),
                                        ('cam_refresh', '↻'))):
            x0_ = X0 - 26 * ui - (1 - k2) * 23 * ui
            _small_button(G, ak, x0_, by0, x0_ + 19 * ui, by1, lab, zk)
        done, total, run = camstrip.progress(sc)
        err = camstrip.error(sc)
        msg, mc = '', LU.TH['dim']
        if run and total:
            msg, mc = 'previews %d / %d' % (done, total), (0.95, 0.8, 0.3, 1.0)
        elif err:
            msg, mc = 'previews: ' + err, (1.0, 0.45, 0.4, 1.0)
        elif not cc.d and on:
            msg = 'previews: soon'
        if SCM.STATUS.get('text'):
            msg, mc = SCM.STATUS['text'], (0.95, 0.8, 0.3, 1.0)
        if msg:
            G.text_fit(10 * ui, y0 + 7 * ui, msg, 7, mc, X0 - 66 * ui)


def _group_header(c, gid, y0, y1):
    from . import logicui as LU
    G, ui, ak, X0, sc = c.G, c.G.ui, c.ak, c.X0, c.scene
    cc = ctx(c)
    g = SCM.group_by_uid(sc, gid)[1]
    if g is None:
        return
    mine = [ln.uid for ln in cc.st.lines if ln.group == gid]
    sel = bool(mine) and all(u in cc.lsel for u in mine)
    G.rect(0, y0 + 1, X0 - 1, y1 - 1, LU.TH['head_sel'] if sel else (0.222, 0.226, 0.244, 1.0))
    G.rect(0, y0 + 1, 3 * ui, y1 - 1, CAM_HI[:3] + (0.6,))
    G.rect(7 * ui, y0 + 1, 10 * ui, y1 - 1, GROUP_COLOR + (1.0,))
    LU.add(ak, 0, y0, X0, y1, 'cam_group_head', group=gid)
    ty = y1 - 12 * ui
    tx = 20 * ui
    _tri(G, tx, ty, 3.8 * ui, g.open, LU.TH['text'])
    LU.add(ak, tx - 8 * ui, ty - 8 * ui, tx + 8 * ui, ty + 8 * ui, 'cam_group_toggle', group=gid)
    fx0 = 30 * ui
    fc = GROUP_COLOR + (0.95,)
    G.rrect(fx0, ty - 4.5 * ui, fx0 + 12 * ui, ty + 3.5 * ui, 1.5 * ui, fc)
    G.rrect(fx0, ty + 1.5 * ui, fx0 + 5 * ui, ty + 5 * ui, 1.0 * ui, fc)
    G.text_fit(fx0 + 17 * ui, ty - 4 * ui, g.name, 10, LU.TH['text'], X0 - fx0 - 17 * ui - 72 * ui)
    G.text(X0 - 50 * ui, ty - 3.5 * ui, '%d' % len(mine), 7.5, LU.TH['dim'], align='RIGHT')
    bx = X0 - 46 * ui
    _small_button(G, ak, bx, ty - 7 * ui, bx + 19 * ui, ty + 7 * ui, 'M', 'cam_group_mute', on=g.mute,
                  on_color=LU.TH['mute'], group=gid)


def _line_header(c, luid, y0, y1):
    from . import logicui as LU
    G, ui, ak, X0, sc = c.G, c.G.ui, c.ak, c.X0, c.scene
    cc = ctx(c)
    i, ln = SCM.line_by_uid(sc, luid)
    if ln is None:
        return
    sel = luid in cc.lsel
    G.rect(0, y0 + 1, X0 - 1, y1 - 1, LU.TH['head_sel'] if sel else LU.TH['head'])
    G.rect(0, y0 + 1, 3 * ui, y1 - 1, CAM_HI[:3] + (0.6,))
    ind = 0.0
    if ln.group:
        G.rect(7 * ui, y0 + 1, 9 * ui, y1 - 1, GROUP_COLOR + (0.75,))
        ind = 7 * ui
    col = line_color(cc, luid)
    G.rect(7 * ui + ind, y0 + 1, 10 * ui + ind, y1 - 1, col + (1.0,))
    LU.add(ak, 0, y0, X0, y1, 'cam_line_head', line=luid)
    ty = y1 - 13 * ui if y1 - y0 > 30 * ui else (y0 + y1) / 2
    _cam_glyph(G, 21 * ui + ind, ty, 4 * ui, shade3(col, 1.1))
    n = sum(1 for it in cc.st.blocks if it.line == luid)
    G.text_fit(31 * ui + ind, ty - 4.5 * ui, ln.name, 10, LU.TH['text'] if not cc.muted.get(luid) else LU.TH['dim'],
               X0 - 31 * ui - ind - 74 * ui)
    if y1 - y0 > 36 * ui:
        G.text_fit(31 * ui + ind, ty - 16 * ui, '%d camera%s' % (n, '' if n == 1 else 's'), 7, LU.TH['dim'], 80 * ui)
    bx = X0 - 46 * ui
    _small_button(G, ak, bx, ty - 7 * ui, bx + 19 * ui, ty + 7 * ui, 'M', 'cam_line_mute', on=ln.mute,
                  on_color=LU.TH['mute'], line=luid)
    _small_button(G, ak, bx + 22 * ui, ty - 7 * ui, bx + 41 * ui, ty + 7 * ui, '+', 'cam_line_add', line=luid)


def shade3(c, f):
    return (min(1.0, c[0] * f), min(1.0, c[1] * f), min(1.0, c[2] * f), 1.0)


# ====================================================================================== overlays
def draw_overlay(c, geo):
    """Over the camera rows: the box being dragged to select, where a dragged camera or line lands, a shot dragged in
    from the Shots view."""
    G, ui, ak, sc = c.G, c.G.ui, c.ak, c.scene
    cc = ctx(c)
    dg = cc.drag
    k = dg.get('kind')
    if k == 'marquee' and dg.get('moved'):
        x0, x1 = sorted((dg['x0'], dg['x1']))
        y0, y1 = sorted((dg['y0'], dg['y1']))
        x0 = max(x0, c.X0)
        G.rect(x0, y0, x1, y1, (0.62, 0.86, 1.0, 0.10))
        G.rrect_line(x0, y0, x1, y1, 1.0, (0.62, 0.86, 1.0, 0.85), 1.0)
    elif k in ('cam_move', 'cam_edge') and dg.get('moved') and 'nb0' in dg:
        _move_ghost(c, cc, dg, geo)
    elif k in ('line_move', 'group_move') and dg.get('moved') and dg.get('ins_y') is not None:
        y = dg['ins_y']
        G.rect(0, y - 1.5 * ui, c.X1, y + 1.5 * ui, CAM_HI)
        G.circle(6 * ui, y, 4 * ui, CAM_HI)
        if dg.get('guid'):
            g = SCM.group_by_uid(sc, dg['guid'])[1]
            if g is not None:
                G.text(14 * ui, y + 4 * ui, 'into %s' % g.name, 8, CAM_HI)
    lib = LIB.get(ak)
    if lib and time.time() - lib.get('t', 0.0) < 2.0:
        _lib_ghost(c, cc, lib, geo)


def _row_y(geo, kind, key):
    for y0, y1, k, kk in geo:
        if k == kind and kk == key:
            return y0, y1
    return None


def _ghost_box(c, xa, xe, y0, y1, lab, rgb=None):
    """Where a camera lands, in the colour it will wear (rgb: its line's; else light blue)."""
    G, ui = c.G, c.G.ui
    rgb = tuple(rgb[:3]) if rgb is not None else CAM_HI[:3]
    G.rrect(xa + 1, y0 + 2 * ui, xe - 1, y1 - 2 * ui, 3 * ui, rgb + (0.30,))
    G.rrect_line(xa + 1, y0 + 2 * ui, xe - 1, y1 - 2 * ui, 3 * ui, rgb + (1.0,), 1.6)
    if lab:
        w = G.width(lab, 8)
        G.rrect(xa + 4 * ui, y0 + 4 * ui, xa + 12 * ui + w, y0 + 18 * ui, 3 * ui, (0.05, 0.05, 0.06, 0.92))
        G.text(xa + 8 * ui, y0 + 8 * ui, lab, 8, (1.0, 1.0, 1.0, 1.0))


def _target_row(geo, cc, tline, src_line):
    """The row a dragged camera lands on: its line's, the Cameras track (a new line) or a group's."""
    if tline == 'NEW':
        return _row_y(geo, 'cams', 'cams')
    if isinstance(tline, tuple):
        return _row_y(geo, 'camgroup', tline[1])
    r = _row_y(geo, 'camline', tline)
    if r is None:                                     # (its line is in a closed group: the group's row)
        ln = next((x for x in cc.st.lines if x.uid == tline), None)
        if ln is not None and ln.group:
            r = _row_y(geo, 'camgroup', ln.group)
    return r


def _new_line_rgb(cc, at):
    """The colour a new line going in at index `at` will get."""
    return LINE_COLS[SCM.pick_color(cc.st, at)]


def _move_ghost(c, cc, dg, geo):
    k = dg['kind']
    if k == 'cam_edge':
        it = cc.items.get(dg['uid'])
        r = _target_row(geo, cc, it.line, it.line) if it is not None else None
        x = _xs(c, dg['nb0'], dg['nb1'])
        if r is not None and x is not None:
            _ghost_box(c, x[0], x[1], r[0], r[1], SCM.block_label_bars(dg['nb0'], dg['nb1']),
                       rgb=line_color(cc, it.line))
        return
    db = dg['nb0'] - dg['b0']
    for u in dg.get('uids') or [dg['uid']]:
        it = cc.items.get(u)
        if it is None:
            continue
        tl = dg.get('tline', it.line) if len(dg.get('uids') or [u]) == 1 or dg.get('one_line') else it.line
        r = _target_row(geo, cc, tl, it.line)
        x = _xs(c, it.b0 + db, it.b1 + db)
        if r is None or x is None:
            continue
        lab = ''
        if u == dg['uid']:
            lab = SCM.block_label_bars(it.b0 + db, it.b1 + db) + ('  ·  copy' if dg.get('copy') else '') + \
                ('  ·  new line' if tl == 'NEW' or isinstance(tl, tuple) else '')
        if tl == 'NEW':
            rgb = _new_line_rgb(cc, 0)
        elif isinstance(tl, tuple):
            gl = [i for i, ln in enumerate(cc.st.lines) if ln.group == tl[1]]
            rgb = _new_line_rgb(cc, gl[0] if gl else 0)
        else:
            rgb = line_color(cc, tl)
        _ghost_box(c, x[0], x[1], r[0], r[1], lab, rgb=rgb)


def _lib_ghost(c, cc, lib, geo):
    """A shot from the Shots view over the Tracks: what dropping it does."""
    from .shots import label as shot_label
    G, ui, sc = c.G, c.G.ui, c.scene
    tgt = lib.get('target') or {}
    code = lib.get('code', '')
    name = 'Empty Camera' if code == EMPTY_CODE else BC.label(code) if BC.is_bpm(code) else shot_label(code)
    k = tgt.get('kind')
    if k == 'clip':
        it = cc.items.get(tgt.get('uid'))
        r = _target_row(geo, cc, it.line, it.line) if it is not None else None
        x = _xs(c, it.b0, it.b1) if it is not None else None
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
    B, e, _cur = SCM.add_range(sc, bar, line=line)
    x = _xs(c, B, e)
    if k == 'line':                                   # (Shift) on this line
        r = _row_y(geo, 'camline', line)
        if r is not None and x is not None:
            _ghost_box(c, x[0], x[1], r[0], r[1], '%s  ·  %s  ·  on this line' % (name, SCM.block_label_bars(B, e)),
                       rgb=line_color(cc, line))
        return
    # a new line where the line shows (in the colour it will get): the camera's bars drawn as a box hanging under it
    y = tgt.get('ins_y')
    if y is None:
        r = _row_y(geo, 'cams', 'cams')
        y = r[0] if r is not None else None
    if y is None or x is None:
        return
    rgb = _new_line_rgb(cc, tgt.get('at', 0))
    G.rect(c.X0, y - 1.5 * ui, c.X1, y + 1.5 * ui, rgb + (1.0,))
    G.circle(c.X0 + 4 * ui, y, 4 * ui, rgb + (1.0,))
    h = 34 * ui
    g = SCM.group_by_uid(sc, tgt.get('group') or 0)[1] if tgt.get('group') else None
    where = '  ·  new line%s  ·  Shift: onto a camera' % (' in %s' % g.name if g is not None else '')
    _ghost_box(c, x[0], x[1], y - h, y - 2 * ui, '%s  ·  %s%s' % (name, SCM.block_label_bars(B, e), where), rgb=rgb)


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


def _focus(sc):
    sc['mx_sel_focus'] = 'camera'
    try:
        sc.mixxer_studio.track = 'camera'          # the Inspector shows the camera
    except Exception:
        pass


def cam_swap(context, uid):
    """Shift-click a camera: another shot (the next of its section's shots), keyed at once."""
    sc = context.scene
    it = SCM.by_uid(sc, uid)[1]
    if it is not None and it.empty:
        _status(sc, 'Empty Camera: place it yourself (or drop a shot from the Shots view on it)')
        _redraw(context)
        return 'Empty Camera'
    new = SCM.swap(sc, uid)
    SCM.apply(sc)
    it = SCM.by_uid(sc, uid)[1]
    if it is not None:
        _status(sc, 'Camera %s: %s  ·  Shift-click again for another' % (SCM.block_label(sc, it), SCM.clip_name(it)))
    _undo('another shot')
    _redraw(context)
    return new


def cam_speed(context, uid, f):
    """×2 / ½ on a camera: its shot twice / half as fast."""
    sc = context.scene
    N = SCM.faster(sc, uid, f)
    if N is None:
        return None
    SCM.apply(sc)
    it = SCM.by_uid(sc, uid)[1]
    _status(sc, 'Camera %s: %s a lap (%s)' % (SCM.block_label(sc, it), SCM.fmt_bars(N), '×2' if f > 1.0 else '½'))
    _undo('camera speed')
    _redraw(context)
    return N


def cam_add(context, b, b1=None, line=None, code=None, empty=False, at=0, group=0):
    """+: a new one-bar camera on bar position b (to b1 when given; else SCM.add_range) on a line of its own (at
    index `at`, in group `group`) or on `line`; one lap a bar (a music shot: beat-matched) or an Empty Camera.
    -> its uid or -1."""
    sc = context.scene
    _focus(sc)
    if empty:
        uid = SCM.add_empty(sc, b, b1=b1, line=line, at=at, group=group)
    else:
        uid = SCM.add_here(sc, b, b1=b1, line=line, code=code, at=at, group=group)
    if uid < 0:
        _status(sc, '%s is a fisheye: it renders in Cycles only' % BC.label(code) if code and BC.is_bpm(code) and
                not SCM.bpm_usable(sc, code) else 'No room for a camera there')
        return -1
    if not sc.mixxer_shots.cams_open:                 # (the new camera's line shows)
        sc.mixxer_shots.cams_open = True
    SCM.apply(sc)
    it = SCM.by_uid(sc, uid)[1]
    ln = SCM.line_by_uid(sc, it.line)[1] if it is not None else None
    if empty:
        how = '  ·  move it in the 3D view'
    elif SCM.is_bpm(it):
        how = ', built from the song\'s beats there  ·  drag its end for more or less, Shift-click it for another ' \
              'BPM Camera, Energy in the Inspector'
    elif it is not None and it.lap_auto:
        how = ', its cuts on the song\'s beats  ·  drag its end for more or less, Shift-click it for another shot'
    else:
        how = ', one lap a bar  ·  drag its end for more or less, Shift-click it for another shot, ×2 / ½ for its ' \
              'speed'
    _status(sc, 'New camera %s on %s: %s%s' % (
        SCM.block_label(sc, it), ln.name if ln is not None else 'a new line', SCM.clip_name(it), how))
    _undo('new camera')
    _redraw(context)
    return uid


def cam_remove(context, uids):
    """The cameras go (their lines too when that leaves them empty)."""
    sc = context.scene
    uids = [u for u in uids if SCM.by_uid(sc, u)[1] is not None]
    if not uids:
        return False
    one = SCM.by_uid(sc, uids[0])[1]
    lab = SCM.block_label(sc, one)
    SCM.remove_blocks(sc, uids)
    SCM.set_selection(sc, [], -1, lines=False)
    SCM.apply(sc)
    _status(sc, ('Camera %s removed' % lab) if len(uids) == 1 else '%d cameras removed' % len(uids))
    _undo('remove camera' if len(uids) == 1 else 'remove cameras')
    _redraw(context)
    return True


def _bar_x(ak, sc, x):
    from . import logicui as LU
    return LU._bar_x(ak, sc, x)


def _drop_line(geo, my, src_line, sc):
    """The line a camera dragged to height my lands on: a line's uid, 'NEW' (the Cameras track: a new line on top),
    ('G', gid) (a group's header: a new line in it), or its own line (anywhere else)."""
    for y0, y1, kind, key in geo:
        if not (y0 <= my <= y1):
            continue
        if kind == 'camline':
            return key
        if kind == 'cams':
            return 'NEW'
        if kind == 'camgroup':
            g = SCM.group_by_uid(sc, key)[1]
            if g is not None and not g.open:
                ln = SCM.line_by_uid(sc, src_line)[1]
                if ln is not None and ln.group == key:
                    return src_line
            return ('G', key)
        return src_line
    return src_line


def _insert_at(geo, my, sc, moving=None, group=None):
    """Where a line (or a whole group) dragged to height my goes: (index among the other lines, group uid or 0, y of
    the insertion line)."""
    st = sc.mixxer_shots
    skip = {moving} if moving else set()
    if group:
        skip |= {ln.uid for ln in st.lines if ln.group == group}
    others = [ln for ln in st.lines if ln.uid not in skip]
    idx = {ln.uid: i for i, ln in enumerate(others)}
    cam_rows = [r for r in geo if r[2] in ('cams', 'camgroup', 'camline')]
    if not cam_rows:
        return None
    for y0, y1, kind, key in cam_rows:
        if not (y0 <= my <= y1):
            continue
        upper = my > 0.5 * (y0 + y1)
        if kind == 'cams':
            return 0, 0, y0
        if kind == 'camline':
            if key in skip:
                return None
            i = idx.get(key, 0)
            ln = others[i] if i < len(others) else None
            g = ln.group if ln is not None and not group else 0
            return (i, g, y1) if upper else (i + 1, g, y0)
        if kind == 'camgroup':
            mine = [i for i, ln in enumerate(others) if ln.group == key]
            g = SCM.group_by_uid(sc, key)[1]
            if not mine or g is None:
                return None
            if upper:
                return mine[0], 0, y1
            if g.open and not group:
                return mine[0], key, y0
            return mine[-1] + 1, 0, y0
    if my < min(r[0] for r in cam_rows):           # under the camera rows: the bottom
        return len(others), 0, min(r[0] for r in cam_rows)
    return None


def press(context, event, ak, z):
    """A press on a camera zone. -> a drag state or None."""
    sc = context.scene
    k = z.kind
    mx, my = event.mouse_region_x, event.mouse_region_y
    st = sc.mixxer_shots
    if k in ('cam_block', 'cam_edge', 'shot_lap', 'cam_speed', 'cam_prog'):
        uid = z.d['uid']
        it = SCM.by_uid(sc, uid)[1]
        if it is None:
            return None
        _focus(sc)
        before = SCM.selection(sc)
        if k in ('cam_block', 'cam_prog') and event.shift:          # Shift-click: another shot
            SCM.select(sc, uid)
            cam_swap(context, uid)
            return None
        if k == 'cam_block' and event.oskey:                        # Command-click: in or out of the selection
            if uid in before:
                rest = [u for u in before if u != uid]
                SCM.set_selection(sc, rest, rest[-1] if rest else -1)
            else:
                SCM.set_selection(sc, before + [uid], uid)
            _redraw(context)
            return None
        if k == 'cam_prog':
            SCM.select(sc, uid)
            _redraw(context)
            return None
        if uid not in before or k != 'cam_block':
            SCM.select(sc, uid)
            sel = [uid]
        else:
            SCM.set_selection(sc, before, uid)
            sel = before
        if k == 'cam_speed':
            cam_speed(context, uid, z.d['f'])
            return None
        if k == 'shot_lap':
            return {'kind': 'shot_lap', 'uid': uid, 'B0': z.d['B0'], 'N0': z.d['N'], 'N': z.d['N'], 'x': mx,
                    'moved': False}
        bm = _bar_x(ak, sc, mx)
        if bm is None:
            return None
        st_ = {'uid': uid, 'b0': it.b0, 'b1': it.b1, 'nb0': it.b0, 'nb1': it.b1, 'bar': bm, 'x': mx, 'y': my,
               'moved': False, 'line': it.line, 'tline': it.line, 'was_sel': uid in before and len(before) > 1}
        _redraw(context)
        if k == 'cam_edge':
            return dict(st_, kind='cam_edge', side=z.d['side'], uids=[uid])
        lines_ = {SCM.by_uid(sc, u)[1].line for u in sel if SCM.by_uid(sc, u)[1] is not None}
        return dict(st_, kind='cam_move', copy=bool(event.alt), uids=list(sel), one_line=len(lines_) == 1)
    if k == 'cam_gap':
        _focus(sc)
        add_ = event.shift or event.oskey
        return {'kind': 'marquee', 'x0': mx, 'y0': my, 'x1': mx, 'y1': my, 'add': add_, 'line': z.d.get('line'),
                'base': SCM.selection(sc) if add_ else [], 'moved': False}
    if k == 'cam_gap_add':
        cam_add(context, z.d['bar'], line=z.d['line'])
        return None
    if k == 'cam_add_here':
        cam_add(context, transport.bar_position(sc))
        return None
    if k == 'cam_size':
        bpy.ops.mixxer.cam_lane()
        _redraw(context)
        return None
    if k == 'cam_refresh':
        bpy.ops.mixxer.strip_refresh()
        _redraw(context)
        return None
    if k == 'cams_toggle':
        st.cams_open = not st.cams_open
        _undo('camera lines')
        _redraw(context)
        return None
    if k in ('cams_head', 'cam_prog_lane'):
        _focus(sc)
        SCM.set_selection(sc, [], -1, lines=False)
        SCM.set_line_selection(sc, [])
        _redraw(context)
        return None
    if k == 'cam_group_toggle':
        g = SCM.group_by_uid(sc, z.d['group'])[1]
        if g is not None:
            g.open = not g.open
            _undo('open group' if g.open else 'close group')
        _redraw(context)
        return None
    if k == 'cam_group_mute':
        g = SCM.group_by_uid(sc, z.d['group'])[1]
        if g is not None:
            g.mute = not g.mute                       # (its update keys the cameras again)
            _status(sc, '%s %s' % (g.name, 'muted: its cameras are left out' if g.mute else 'on again'))
            _undo('mute group')
        _redraw(context)
        return None
    if k == 'cam_line_mute':
        ln = SCM.line_by_uid(sc, z.d['line'])[1]
        if ln is not None:
            ln.mute = not ln.mute
            _status(sc, '%s %s' % (ln.name, 'muted: its cameras are left out' if ln.mute else 'on again'))
            _undo('mute camera line')
        _redraw(context)
        return None
    if k == 'cam_line_add':
        cam_add(context, transport.bar_position(sc), line=z.d['line'])
        return None
    if k in ('cam_group_head', 'cam_group_lane'):
        gid = z.d['group']
        mine = [ln.uid for ln in st.lines if ln.group == gid]
        _focus(sc)
        cur = SCM.line_selection(sc) if event.oskey or event.shift else []
        SCM.set_line_selection(sc, cur + mine)
        if not (event.oskey or event.shift):
            SCM.set_selection(sc, [], -1, lines=False)
        _redraw(context)
        if k == 'cam_group_head':
            return {'kind': 'group_move', 'group': gid, 'y': my, 'moved': False}
        return None
    if k == 'cam_line_head':
        luid = z.d['line']
        _focus(sc)
        cur = SCM.line_selection(sc)
        if event.oskey or event.shift:
            SCM.set_line_selection(sc, [u for u in cur if u != luid] if luid in cur else cur + [luid])
        else:
            SCM.set_line_selection(sc, [luid])
            SCM.set_selection(sc, [], -1, lines=False)
        _redraw(context)
        return {'kind': 'line_move', 'line': luid, 'y': my, 'moved': False}
    return None


def drag(context, event, ak, st):
    """A camera drag going on."""
    from . import logicui as LU
    sc = context.scene
    mx, my = event.mouse_region_x, event.mouse_region_y
    ui = av._ui_scale(context)
    k = st['kind']
    geo = LU.ROWS.get(ak, [])
    if k in ('cam_move', 'cam_edge'):
        _move_drag(sc, ak, st, mx, my, event.ctrl, ui, geo)
    elif k == 'marquee':
        st['x1'], st['y1'] = mx, my
        st['moved'] = st['moved'] or abs(mx - st['x0']) > 4 * ui or abs(my - st['y0']) > 4 * ui
        if st['moved']:
            hits = marquee_hits(sc, ak, geo, st['x0'], st['y0'], mx, my)
            SCM.set_selection(sc, st['base'] + [u for u in hits if u not in st['base']], lines=True)
    elif k in ('line_move', 'group_move'):
        st['moved'] = st['moved'] or abs(my - st['y']) > 5 * ui
        if st['moved']:
            r = _insert_at(geo, my, sc, moving=st.get('line'), group=st.get('group'))
            if r is None:
                st['to'] = st['ins_y'] = None
            else:
                st['to'], st['guid'], st['ins_y'] = r
                if k == 'group_move':
                    st['guid'] = 0
    LU.DRAG[ak] = st


def _move_drag(sc, ak, st, mx, my, fine, ui, geo):
    """A camera being moved (cam_move: along the bars and onto another line) or made longer or shorter (cam_edge):
    its new bars, snapped to the bar lines (fine: the beats), the song's ends and the other cameras' ends."""
    bm = _bar_x(ak, sc, mx)
    if bm is None:
        return
    st['moved'] = st['moved'] or abs(mx - st['x']) > 3 * ui or abs(my - st['y']) > 6 * ui
    if not st['moved']:
        return
    step = 1.0 / max(1, transport.bpb(sc)) if fine else 1.0
    lo, hi = SCM.song_bars(sc)
    if st['kind'] == 'cam_move':
        n = st['b1'] - st['b0']
        raw = st['b0'] + (bm - st['bar'])
        keep = None if st.get('copy') else st['uid']
        a = SCM.snap(sc, raw, step, uid=keep)
        e = SCM.snap(sc, raw + n, step, uid=keep)
        nb0 = a if abs(a - raw) <= abs(e - (raw + n)) else e - n      # whichever end is nearer a bar line
        its = [SCM.by_uid(sc, u)[1] for u in st.get('uids') or [st['uid']]]
        its = [it for it in its if it is not None]
        a_all = min(it.b0 for it in its) if its else st['b0']
        e_all = max(it.b1 for it in its) if its else st['b1']
        db = max(lo - a_all, min(nb0 - st['b0'], hi - e_all))
        st['nb0'], st['nb1'] = st['b0'] + db, st['b1'] + db
        st['tline'] = _drop_line(geo, my, st['line'], sc) if st.get('one_line', True) else st['line']
    else:
        v = SCM.snap(sc, bm, step, uid=st['uid'])
        if st['side'] == 'L':
            st['nb0'], st['nb1'] = max(lo, min(v, st['b1'] - step)), st['b1']
        else:
            st['nb0'], st['nb1'] = st['b0'], min(hi, max(v, st['b0'] + step))


def marquee_hits(sc, ak, geo, x0, y0, x1, y1):
    """The cameras a box (region pixels) touches: on the lines (and closed groups) it spans, over the bars it
    spans."""
    ya, yb = sorted((y0, y1))
    ba, bb = sorted((_bar_x(ak, sc, x0) or 0.0, _bar_x(ak, sc, x1) or 0.0))
    lns = set()
    st = sc.mixxer_shots
    for r0, r1, kind, key in geo:
        if r1 < ya or r0 > yb:
            continue
        if kind == 'camline':
            lns.add(key)
        elif kind == 'camgroup':
            g = SCM.group_by_uid(sc, key)[1]
            if g is not None and not g.open:
                lns |= {ln.uid for ln in st.lines if ln.group == key}
    return [it.uid for it in st.blocks if it.line in lns and it.b0 < bb - SCM.EPS and it.b1 > ba + SCM.EPS]


def release(context, event, ak, st, cancel=False):
    from . import logicui as LU
    sc = context.scene
    LU.DRAG.pop(ak, None)
    k = st['kind']
    if cancel:
        if k == 'marquee':
            SCM.set_selection(sc, st['base'])
        _redraw(context)
        return
    if k == 'shot_lap':
        if st['moved'] and abs(st['N'] - st['N0']) > 1e-6:
            it = SCM.by_uid(sc, st['uid'])[1]
            if it is not None:
                g0 = SCM._GUARD['on']
                SCM._GUARD['on'] = True
                try:
                    it.lap_auto = False
                    it.lap = st['N']
                finally:
                    SCM._GUARD['on'] = g0
                SCM.apply(sc)
                _status(sc, 'Camera %s: %s a lap' % (SCM.block_label(sc, it), SCM.fmt_bars(st['N'])))
                _undo('lap length')
        _redraw(context)
        return
    if k == 'marquee':
        if not st['moved']:                     # a click on empty space: nothing selected but the line
            if not st['add']:
                SCM.set_selection(sc, [], -1, lines=False)
                if st.get('line'):
                    SCM.set_line_selection(sc, [st['line']])
        else:
            n = len(SCM.selection(sc))
            _status(sc, '%d camera%s selected' % (n, '' if n == 1 else 's'))
        _redraw(context)
        return
    if k in ('line_move', 'group_move'):
        if st['moved'] and st.get('to') is not None:
            if k == 'line_move':
                SCM.move_line(sc, st['line'], st['to'], st.get('guid', 0))
                _undo('move camera line')
            else:
                SCM.move_group(sc, st['group'], st['to'])
                _undo('move camera group')
            SCM.apply(sc)
        _redraw(context)
        return
    if k in ('cam_move', 'cam_edge'):
        _move_release(context, st)
        return
    _redraw(context)


def _target_line(sc, tline, src):
    """A drag's target as a line uid: a new line on top ('NEW'), a new line at the top of a group (('G', gid))."""
    if tline == 'NEW':
        return SCM.new_line(sc, at=0)
    if isinstance(tline, tuple):
        gl = [i for i, ln in enumerate(sc.mixxer_shots.lines) if ln.group == tline[1]]
        return SCM.new_line(sc, group=tline[1], at=gl[0] if gl else 0)
    return tline


def _move_release(context, st):
    sc = context.scene
    k = st['kind']
    if not st['moved']:                          # a click: this camera alone is selected (the Inspector shows it)
        if st.get('was_sel'):
            SCM.select(sc, st['uid'])
        _redraw(context)
        return
    db = st['nb0'] - st['b0']
    same_line = st.get('tline', st['line']) == st['line']
    changed = abs(db) > 1e-6 or abs(st['nb1'] - st['b1']) > 1e-6 or not same_line or st.get('copy')
    if not changed:
        _redraw(context)
        return
    uids = st.get('uids') or [st['uid']]
    if k == 'cam_edge':
        SCM.set_range(sc, st['uid'], st['nb0'], st['nb1'])
        what = 'camera length'
        new = [st['uid']]
    else:
        tl = None if same_line or not st.get('one_line', True) else _target_line(sc, st['tline'], st['line'])
        if st.get('copy'):
            new = SCM.copy_blocks(sc, uids, db, line=tl)
            what = 'copy camera' if len(uids) == 1 else 'copy cameras'
        else:
            SCM.move_blocks(sc, uids, db, line=tl)
            new = uids
            what = 'move camera' if len(uids) == 1 else 'move cameras'
    act = new[uids.index(st['uid'])] if st['uid'] in uids and len(new) == len(uids) else (new[-1] if new else -1)
    SCM.set_selection(sc, new, act)
    SCM.apply(sc)
    it = SCM.by_uid(sc, act)[1]
    if it is not None:
        ln = SCM.line_by_uid(sc, it.line)[1]
        _status(sc, 'Camera %s on %s%s' % (SCM.block_label(sc, it), ln.name if ln is not None else '?',
                                         '  (a copy)' if 'copy' in what else '') if len(new) == 1 else
                '%d cameras %s' % (len(new), 'copied' if 'copy' in what else 'moved'))
    _undo(what)
    _redraw(context)


def double(context, event, ak, z):
    """Double-clicks on the camera rows. -> True when handled."""
    sc = context.scene
    k = z.kind
    st = sc.mixxer_shots
    if k in ('cam_block', 'cam_edge', 'cam_prog'):    # the shot library for it
        SCM.select(sc, z.d['uid'])
        it = SCM.by_uid(sc, z.d['uid'])[1]
        if it is not None and it.empty and it.cam is not None:
            bpy.ops.mixxer.cam_empty(action='SELECT', uid=it.uid)
            return True
        bpy.ops.mixxer.shot_browse('INVOKE_DEFAULT', uid=z.d['uid'])
        return True
    if k == 'shot_lap':                               # back to 1 bar a lap
        bpy.ops.mixxer.shot_bars(uid=z.d['uid'], bars='1')
        return True
    if k == 'cam_gap':
        bm = _bar_x(ak, sc, event.mouse_region_x)
        if bm is not None and SCM.on_line_at(sc, z.d['line'], bm) is None:
            cam_add(context, bm, line=z.d['line'])
        return True
    if k == 'cam_prog_lane':
        bm = _bar_x(ak, sc, event.mouse_region_x)
        if bm is not None:
            cam_add(context, bm)
        return True
    if k in ('cams_head',):
        st.cams_open = not st.cams_open
        _redraw(context)
        return True
    if k == 'cam_group_lane':
        g = SCM.group_by_uid(sc, z.d['group'])[1]
        if g is not None:
            g.open = not g.open
        _redraw(context)
        return True
    if k == 'cam_group_head':
        bpy.ops.mixxer.cam_group_edit('INVOKE_DEFAULT', action='RENAME', group=z.d['group'])
        return True
    if k == 'cam_line_head':
        bpy.ops.mixxer.cam_line_edit('INVOKE_DEFAULT', action='RENAME', line=z.d['line'])
        return True
    if k in ('cam_speed', 'cam_gap_add', 'cam_add_here', 'cam_line_add', 'cam_size', 'cam_refresh', 'cams_toggle',
             'cam_group_toggle', 'cam_group_mute', 'cam_line_mute'):
        return True                                   # (the first click did it)
    return False


def context_menu(context, event, ak, z):
    """Right-click on the camera rows: the menu for what is under the mouse."""
    from . import logicui as LU
    sc = context.scene
    k = z.kind
    if k in CLIP_ZONES:
        uid = z.d['uid']
        if uid not in SCM.selection(sc):
            SCM.select(sc, uid)
        else:
            SCM.set_selection(sc, SCM.selection(sc), uid)
        _focus(sc)
        name = 'MIXXER_MT_shot_bars' if k in ('cam_speed', 'shot_lap') else 'MIXXER_MT_shot_section'
    elif k in ('cam_gap', 'cam_gap_add'):
        LU.MENU['cam_bar'] = _bar_x(ak, sc, event.mouse_region_x)
        LU.MENU['cam_line'] = z.d.get('line')
        name = 'MIXXER_MT_cam_gap'
    elif k in ('cam_line_head', 'cam_line_mute', 'cam_line_add'):
        luid = z.d['line']
        if luid not in SCM.line_selection(sc):
            SCM.set_line_selection(sc, [luid])
        LU.MENU['cam_line'] = luid
        name = 'MIXXER_MT_cam_line'
    elif k in ('cam_group_head', 'cam_group_toggle', 'cam_group_mute', 'cam_group_lane'):
        LU.MENU['cam_group'] = z.d['group']
        name = 'MIXXER_MT_cam_group'
    elif k == 'cam_prog_lane':
        LU.MENU['cam_bar'] = _bar_x(ak, sc, event.mouse_region_x)
        LU.MENU['cam_line'] = None
        name = 'MIXXER_MT_cam_track'
    else:
        LU.MENU['cam_bar'] = None
        LU.MENU['cam_line'] = None
        name = 'MIXXER_MT_cam_track'
    bpy.ops.wm.call_menu(name=name)
    return True


# ====================================================================================== the Shots view's drops
def drop_target(context, ak, rx, ry, shift=False):
    """What dropping a shot at region (rx, ry) of a Tracks view does: dict(kind = 'new' (a one-bar camera on a new
    line inserted there: at, group, ins_y) | 'clip' (Shift over a camera: it gets the shot) | 'line' (Shift over
    empty space on a line: a camera there on that line), uid, line, bar), or None (not over the time area)."""
    from . import logicui as LU
    sc = context.scene
    lay = av.LAYOUT.get(ak)
    if not lay or lay[0] != 'TIME':
        return None
    bm = LU._bar_x(ak, sc, max(rx, lay[1] + 1)) if rx >= lay[1] else transport.bar_position(sc)
    if bm is None:
        return None
    row = LU.row_at(ak, ry)
    if shift:
        z = LU.hit(ak, rx, ry)
        if z is not None and z.kind in ('cam_block', 'cam_edge', 'shot_lap', 'cam_speed') and rx >= lay[1]:
            return dict(kind='clip', uid=z.d['uid'], bar=bm)
        if row is not None and row[2] == 'camline':
            cur = SCM.on_line_at(sc, row[3], bm)
            if cur is not None:
                return dict(kind='clip', uid=cur.uid, bar=bm)
            return dict(kind='line', line=row[3], bar=bm)
    geo = LU.ROWS.get(ak, [])
    r = _insert_at(geo, ry, sc)
    if r is None:                                     # above the camera rows (the ruler, the global tracks): on top
        top = _row_y(geo, 'cams', 'cams')
        return dict(kind='new', bar=bm, at=0, group=0, ins_y=top[0] if top else None)
    at, gid, y = r
    return dict(kind='new', bar=bm, at=int(at), group=int(gid or 0), ins_y=y)


def drop(context, info, code):
    """Drop a shot (or the Empty Camera) from the Shots view where drop_target says. -> the camera's uid or -1."""
    from .shots import shot as shot_info
    sc = context.scene
    if not sc.get('mixxer_song') or not info:
        return -1
    empty = code == EMPTY_CODE
    bpm = BC.is_bpm(code)
    if not empty and not bpm and shot_info(code) is None:
        return -1
    if bpm and not SCM.bpm_usable(sc, code):
        _status(sc, '%s is a fisheye: it renders in Cycles only' % BC.label(code))
        return -1
    SCM.sync(sc)
    k = info.get('kind')
    _focus(sc)
    if k == 'clip':
        uid = info['uid']
        it = SCM.by_uid(sc, uid)[1]
        if it is None:
            return -1
        if empty:
            SCM.make_empty(sc, uid)
        elif bpm:
            SCM.make_bpm(sc, uid, code)
        else:
            # laps: a music shot comes in beat-matched (Auto); another shot on a camera that had none (Drum Cam, an
            # Empty Camera, lights only) or had a music shot: one lap a bar; else its laps stay
            reset = it.drum or it.empty or not it.shot or SCM.is_music(code) or SCM.is_music(it.shot)
            SCM.swap(sc, uid, code)
            it = SCM.by_uid(sc, uid)[1]
            if reset and it is not None:
                g0 = SCM._GUARD['on']
                SCM._GUARD['on'] = True
                try:
                    it.lap_auto, it.lap = SCM.is_music(code), 1.0
                    it.beat_lock = SCM.is_music(code)
                finally:
                    SCM._GUARD['on'] = g0
        SCM.select(sc, uid)
        SCM.apply(sc)
        it = SCM.by_uid(sc, uid)[1]
        _status(sc, 'Camera %s: %s' % (SCM.block_label(sc, it), SCM.clip_name(it)))
        _undo('swap the shot')
        _redraw(context)
        return uid
    if k == 'line':
        return cam_add(context, info['bar'], line=info['line'], code=None if empty else code, empty=empty)
    return cam_add(context, info['bar'], code=None if empty else code, empty=empty, at=info.get('at', 0),
                   group=info.get('group', 0))
