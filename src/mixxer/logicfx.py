"""Logic-style effects in the Studio: the channel strips' Audio FX and Visual FX slots, the plug-in windows that
float over the mixer, Logic's categorized plug-in menu (Recent, then Delay, Distortion, Dynamics, EQ ...), the SFX
track in the Tracks view, and the effect sections of the Inspector.

Zones (see logicui): afx_slot / afx_power / afx_menu / afx_empty, vfx_slot / vfx_power / vfx_menu, pw_* (inside a
plug-in window), sfx_ev / sfx_lane. logicui hands every press / drag / release / double / wheel / right-click on
these kinds to this module.
"""
import math
import time

import bpy
import numpy as np
from bpy.props import FloatProperty, IntProperty, StringProperty

from . import audioview as av
from . import bake, fx, logicui as lu, transport, vfx
from .engine import fxdefs, fxdsp

TH = lu.TH
COL = {'afx': (0.23, 0.40, 0.64, 1.0), 'afx_off': (0.25, 0.26, 0.29, 1.0), 'vfx': (0.47, 0.29, 0.63, 1.0),
       'vfx_off': (0.27, 0.25, 0.30, 1.0), 'empty': (0.145, 0.145, 0.152, 1.0),
       'win': (0.155, 0.155, 0.165, 0.985), 'head': (0.225, 0.225, 0.24, 1.0), 'panel': (0.095, 0.10, 0.11, 1.0),
       'grid': (1.0, 1.0, 1.0, 0.07), 'accent': (0.36, 0.74, 1.0, 1.0), 'knob': (0.30, 0.30, 0.315, 1.0),
       'vaccent': (0.80, 0.48, 1.0, 1.0), 'sfx': (0.30, 0.78, 0.82, 1.0)}
BAND_COL = {'lc': (0.95, 0.35, 0.35), 'ls': (0.98, 0.62, 0.25), 'p1': (0.98, 0.88, 0.30), 'p2': (0.45, 0.88, 0.40),
            'p3': (0.30, 0.85, 0.85), 'p4': (0.40, 0.60, 1.0), 'hs': (0.72, 0.48, 1.0), 'hc': (0.98, 0.45, 0.80)}
PW = {}          # the open plug-in window: fid, kind, lane, area, x, y (top-left in region pixels)
MT = {}          # what a menu opened from a zone works on
SEL = {}         # the plug-in selected in the Inspector


def _hz(area_key):
    return lu.HOVER_Z.get(area_key)


def _menu(name):
    r = bpy.ops.wm.call_menu(name=name)
    if av.DEBUG['events'] is not None:
        av.DEBUG['events'].append(('call_menu', name, str(r), '', '', round(time.time(), 3)))


def _undo(msg):
    lu._undo(msg)


def _redraw(context=None):
    lu._redraw(context or bpy.context)


def stem_title(ln):
    return lu.stem_title(ln)


# ====================================================================================== slots
def visual_items(lane):
    """[('layer', index, obj) | ('vfx', item)] for a strip's Visual FX slots."""
    out = [('layer', i, o) for i, o in lu.layers_of(lane)] if lane not in ('song', 'master', 'sfx') else []
    out += [('vfx', it) for it in fx.chain(lane, 'visual')]
    return out


def rows_for(lanes):
    na = max([len(fx.chain(ln, 'audio')) for ln in lanes] + [0]) + 1
    nv = max([len(visual_items(ln)) for ln in lanes] + [0]) + 1
    return max(1, min(na, 6)), max(1, min(nv, 6))


def _power_icon(G, cx, cy, r, c):
    G.arc(cx, cy, r, math.radians(120), math.radians(420), c, 1.3 * G.ui, segs=18)
    G.segs([(cx, cy), (cx, cy + r * 1.15)], c, width=1.3 * G.ui)


def _slot(G, ak, x0, x1, sy0, sy1, label, col, on, kind, fid, lane, index, extra=None):
    ui = G.ui
    hz = _hz(ak)
    hv = hz is not None and hz.d.get('fid') == fid and hz.kind.startswith(kind[:4])
    c = lu.shade(col, 1.18) if hv else col
    G.rrect(x0, sy0, x1, sy1, 2.5 * ui, c)
    tx = x0 + (15 if hv else 5) * ui
    G.text_fit(tx, sy0 + 3.5 * ui, label, 8, TH['text'] if on else TH['dim'], x1 - tx - (12 if hv else 4) * ui)
    d = {'fid': fid, 'lane': lane, 'index': index}
    if extra:
        d.update(extra)
    lu.add(ak, x0, sy0, x1, sy1, kind + '_slot', **d)
    if hv:
        _power_icon(G, x0 + 7.5 * ui, (sy0 + sy1) / 2 - 0.5 * ui, 3.2 * ui, (0.95, 0.95, 0.95, 1) if on else
                    (0.6, 0.6, 0.62, 1))
        lu.add(ak, x0, sy0, x0 + 13 * ui, sy1, kind + '_power', **d)
        ax = x1 - 7 * ui
        ay = (sy0 + sy1) / 2
        G.tri((ax - 3 * ui, ay + 1.5 * ui), (ax + 3 * ui, ay + 1.5 * ui), (ax, ay - 2.5 * ui), (0.95, 0.95, 0.95, 1))
        lu.add(ak, x1 - 13 * ui, sy0, x1, sy1, kind + '_menu', **d)


def draw_audio_slots(G, ak, x0, x1, y, lane, rows, label=True):
    """Logic's Audio FX slots: blue = on, grey = bypassed; hover: power (bypass) and a menu arrow."""
    ui = G.ui
    if label:
        lu._section_label(G, x0, x1, y - 8 * ui, 'AUDIO FX')
        y -= 11 * ui
    items = fx.chain(lane, 'audio')
    xa, xb = x0 + 4 * ui, x1 - 4 * ui
    for k in range(rows):
        sy1, sy0 = y, y - 13 * ui
        if k < len(items):
            it = items[k]
            on = it.get('on', True)
            _slot(G, ak, xa, xb, sy0, sy1, fxdefs.PLUGINS.get(it['type'], {}).get('short', it['type']),
                  COL['afx'] if on else COL['afx_off'], on, 'afx', it['id'], lane, k)
        elif k == len(items):
            hz = _hz(ak)
            hv = hz is not None and hz.kind == 'afx_empty' and hz.d.get('lane') == lane
            G.rrect(xa, sy0, xb, sy1, 2.5 * ui, TH['btn_hi'] if hv else COL['empty'])
            if hv:
                G.text((xa + xb) / 2, sy0 + 3.5 * ui, '+', 9, TH['text'], align='CENTER')
            lu.add(ak, xa, sy0, xb, sy1, 'afx_empty', lane=lane, index=k)
        y -= 15 * ui
    return y - 1 * ui


def draw_visual_slots(G, ak, x0, x1, y, lane, rows, label=True):
    """Visual FX slots: green = a 3D visualizer this stem drives, purple = a screen effect (compositor)."""
    ui = G.ui
    if label:
        lu._section_label(G, x0, x1, y - 8 * ui, 'VISUAL FX')
        y -= 11 * ui
    items = visual_items(lane)
    xa, xb = x0 + 4 * ui, x1 - 4 * ui
    for k in range(rows):
        sy1, sy0 = y, y - 13 * ui
        if k < len(items):
            e = items[k]
            if e[0] == 'layer':
                i, o = e[1], e[2]
                on = not o.hide_viewport
                hv = lu.HOVER.get(ak) == ('fx', int(xa), int(sy0))
                G.rrect(xa, sy0, xb, sy1, 2.5 * ui, TH['slot_on'] if on else (TH['btn_hi'] if hv else TH['slot']))
                G.text_fit(xa + 4 * ui, sy0 + 3.5 * ui, o.name[3:], 8, TH['text'], xb - xa - 8 * ui)
                lu.add(ak, xa, sy0, xb, sy1, 'fx', layer=i, lane=lane)
            else:
                it = e[1]
                on = it.get('on', True)
                _slot(G, ak, xa, xb, sy0, sy1, vfx.VFX.get(it['type'], {}).get('name', it['type']),
                      COL['vfx'] if on else COL['vfx_off'], on, 'vfx', it['id'], lane, k)
        elif k == len(items):
            hv = lu.HOVER.get(ak) == ('fx_add', int(xa), int(sy0))
            G.rrect(xa, sy0, xb, sy1, 2.5 * ui, TH['btn_hi'] if hv else COL['empty'])
            if hv:
                G.text((xa + xb) / 2, sy0 + 3.5 * ui, '+', 9, TH['text'], align='CENTER')
            lu.add(ak, xa, sy0, xb, sy1, 'fx_add', lane=lane)
        y -= 15 * ui
    return y - 1 * ui


def eq_thumb(G, ak, ex0, ey0, ex1, ey1, lane, D, now):
    """The strip's EQ display: the live spectrum, and the Channel EQ curve when the strip has one (click: open)."""
    ui = G.ui
    it = next((i for i in fx.chain(lane, 'audio') if i['type'] == 'channel_eq'), None)
    if it is None:
        return False
    v = fxdefs.resolve('channel_eq', fx.values(it['id'], fxdefs.PLUGINS['channel_eq']['params']))
    f = np.geomspace(20.0, 20000.0, 48)
    db = fxdsp.eq_curve_db(v, f)
    mid = (ey0 + ey1) / 2
    pts = [(ex0 + 2 * ui + (ex1 - ex0 - 4 * ui) * i / 47.0, mid + max(-1, min(1, d / 24.0)) * (ey1 - ey0) * 0.45)
           for i, d in enumerate(db)]
    G.strip(pts, (1.0, 1.0, 1.0, 0.9) if it.get('on', True) else (0.6, 0.6, 0.6, 0.6), width=1.4 * ui)
    return True


# ====================================================================================== the plug-in window
def open_window(area_key, fid, kind, lane):
    PW.clear()
    PW.update(fid=fid, kind=kind, lane=lane, area=area_key, x=None, y=None)


def close_window():
    PW.clear()


def mixer_area_key(context):
    """The Studio's mixer (to open a plug-in window from the Inspector)."""
    best = None
    for w in context.window_manager.windows:
        for a in w.screen.areas:
            t = getattr(a.spaces.active, 'node_tree', None) if a.type == 'NODE_EDITOR' else None
            if t is not None and getattr(t, 'bl_idname', '') == av.TREE:
                if t.mx_mode == 'MIXER':
                    return a.as_pointer(), a
                if t.mx_mode == 'TRACKS' and best is None:
                    best = (a.as_pointer(), a)
    return best or (None, None)


def _win_size(G, kind, it):
    ui = G.ui
    g = _graph_of(kind, it)
    if g == 'eq':
        return min(660 * ui, G.w - 12 * ui), min(350 * ui, G.h - 8 * ui)
    w = 560 * ui
    n = len([p for p in fx.plist(it, kind) if _visible(it, kind, p)])
    rows = max(1, int(math.ceil(n / max(1.0, (w - 20 * ui) / (76 * ui)))))
    h = 62 * ui + (124 * ui if g else 0) + rows * 66 * ui
    return min(w, G.w - 12 * ui), min(h, G.h - 8 * ui)


def _graph_of(kind, it):
    if kind == 'audio':
        return fxdefs.PLUGINS.get(it['type'], {}).get('graph')
    if kind == 'visual':
        return 'drive'
    return 'events'


PENDING_OPEN = {}


def draw_window(G, D, scene, ak, is_mixer=True):
    if not PW and PENDING_OPEN and is_mixer:
        open_window(ak, PENDING_OPEN['fid'], PENDING_OPEN['kind'], PENDING_OPEN['lane'])
        PENDING_OPEN.clear()
    if PW.get('area') != ak:
        return
    kind, lane, idx, it = fx.find(PW['fid'])
    if it is None:
        close_window()
        return
    ui = G.ui
    w, h = _win_size(G, kind, it)
    if PW['x'] is None:
        PW['x'] = max(6 * ui, (G.w - w) / 2)
        PW['y'] = min(G.h - 4 * ui, (G.h + h) / 2)
    PW['x'] = max(0.0, min(PW['x'], G.w - w))
    PW['y'] = max(h, min(PW['y'], G.h))
    x0, y1 = PW['x'], PW['y']
    x1, y0 = x0 + w, y1 - h
    G.rrect(x0 + 3 * ui, y0 - 4 * ui, x1 + 3 * ui, y1 - 4 * ui, 8 * ui, (0, 0, 0, 0.35))
    G.rrect(x0, y0, x1, y1, 7 * ui, COL['win'])
    lu.add(ak, x0, y0, x1, y1, 'pw_bg', fid=it['id'])
    hh, fh = 26 * ui, 18 * ui
    G.rrect(x0, y1 - hh, x1, y1, 7 * ui, COL['head'])
    G.rect(x0, y1 - hh, x1, y1 - hh + 7 * ui, COL['head'])
    G.segs([(x0, y1 - hh), (x1, y1 - hh)], (0, 0, 0, 0.6))
    lu.add(ak, x0, y1 - hh, x1, y1, 'pw_title', fid=it['id'])
    on = it.get('on', True)
    acc = COL['vaccent'] if kind == 'visual' else COL['sfx'] if kind == 'sfx' else COL['accent']
    # power (bypass)
    cx, cy = x0 + 16 * ui, y1 - hh / 2
    G.circle(cx, cy, 9 * ui, acc if on else (0.32, 0.32, 0.34, 1.0))
    _power_icon(G, cx, cy - 0.5 * ui, 4.2 * ui, (0.05, 0.05, 0.06, 1) if on else (0.75, 0.75, 0.77, 1))
    lu.add(ak, cx - 10 * ui, y1 - hh, cx + 10 * ui, y1, 'pw_power', fid=it['id'])
    # preset menu
    px0, px1 = x0 + 32 * ui, x0 + 200 * ui
    G.rrect(px0, y1 - hh + 5 * ui, px1, y1 - 5 * ui, 3 * ui, COL['panel'])
    G.text_fit(px0 + 7 * ui, y1 - hh + 9 * ui, fx.preset_name(it['id']), 9, TH['text'], px1 - px0 - 22 * ui)
    G.tri((px1 - 13 * ui, y1 - hh + 15 * ui), (px1 - 5 * ui, y1 - hh + 15 * ui), (px1 - 9 * ui, y1 - hh + 10 * ui),
          TH['dim'])
    lu.add(ak, px0, y1 - hh + 4 * ui, px1, y1 - 4 * ui, 'pw_preset', fid=it['id'])
    # the track it sits on
    G.text_fit(px1 + 12 * ui, y1 - hh + 9 * ui, stem_title(lane) if kind != 'sfx' else 'SFX track', 9,
               TH['dim'], 150 * ui)
    # visuals follow (audio) / live (visual)
    rx = x1 - 30 * ui
    if kind in ('audio', 'sfx'):
        fol = fx.follow(scene)
        bw = 104 * ui
        G.rrect(rx - bw, y1 - hh + 5 * ui, rx - 4 * ui, y1 - 5 * ui, 3 * ui,
                (0.22, 0.42, 0.30, 1.0) if fol else (0.28, 0.28, 0.30, 1.0))
        G.text((rx - bw + rx - 4 * ui) / 2, y1 - hh + 9 * ui, 'Visuals follow' if fol else 'Visuals fixed', 8.5,
               TH['text'], align='CENTER')
        lu.add(ak, rx - bw, y1 - hh + 4 * ui, rx - 4 * ui, y1 - 4 * ui, 'pw_follow')
    # close
    G.text(x1 - 15 * ui, y1 - hh + 8 * ui, '×', 13, TH['text'], align='CENTER')
    lu.add(ak, x1 - 26 * ui, y1 - hh, x1, y1, 'pw_close')
    # footer: the plug-in's name like Logic, the render status on the right
    G.text((x0 + x1) / 2, y0 + 5 * ui, fx.title(it, kind), 9, (0.82, 0.82, 0.86, 1.0), align='CENTER')
    st = fx.STATUS
    if kind in ('audio', 'sfx') and (st.get('busy') or st.get('error')):
        msg = st['text'] if st.get('busy') else 'FX error: ' + st['text']
        G.text_fit(x1 - 220 * ui, y0 + 5 * ui, msg, 8, (0.98, 0.85, 0.45, 1) if st.get('busy') else
                   (1.0, 0.45, 0.35, 1), 210 * ui)
        if st.get('busy'):
            G.rect(x0 + 8 * ui, y0 + 2 * ui, x0 + 8 * ui + (w - 16 * ui) * max(0.03, st.get('progress', 0)),
                   y0 + 3.5 * ui, acc)
    elif kind == 'visual':
        G.text(x1 - 10 * ui, y0 + 5 * ui, 'live in the 3D view', 8, TH['dim'], align='RIGHT')
    # body
    bx0, bx1 = x0 + 10 * ui, x1 - 10 * ui
    by0, by1 = y0 + fh + 4 * ui, y1 - hh - 8 * ui
    g = _graph_of(kind, it)
    if g:
        gh = (by1 - by0) * (0.60 if g == 'eq' else 0.40)
        gy0 = by1 - gh
        G.rrect(bx0, gy0, bx1, by1, 4 * ui, COL['panel'])
        try:
            GRAPHS[g](G, ak, scene, D, it, kind, lane, bx0, gy0, bx1, by1)
        except Exception as e:
            G.text(bx0 + 8 * ui, gy0 + 8 * ui, 'graph: %s' % e, 8, (1, 0.5, 0.4, 1))
        by1 = gy0 - 6 * ui
    if g == 'eq':
        draw_eq_fields(G, ak, it, bx0, by0, bx1, by1)
    else:
        draw_params(G, ak, scene, it, kind, lane, bx0, by0, bx1, by1)


# knobs ----------------------------------------------------------------------------------------------------
def _visible(it, kind, p):
    w = p.get('when')
    if not w:
        return True
    key, vals = w
    pp = next((q for q in fx.plist(it, kind) if q['key'] == key), None)
    if pp is None:
        return True
    v = fx.get(it['id'], key, pp)
    cur = pp['items'][int(round(v))][0] if pp['kind'] == 'enum' else v
    return cur in vals


def pknob(G, cx, cy, r, t, col, bipolar=False, auto=False):
    ui = G.ui
    G.circle(cx, cy, r, COL['knob'])
    G.circle(cx, cy, r * 0.8, (0.20, 0.20, 0.215, 1.0))
    a_lo, a_hi = math.radians(225), math.radians(-45)
    G.arc(cx, cy, r + 3 * ui, a_hi, a_lo, (0.08, 0.08, 0.09, 1.0), 2.6 * ui, segs=36)
    av_ = a_lo - (a_lo - a_hi) * max(0.0, min(1.0, t))
    if bipolar:
        a_mid = math.radians(90)
        lo, hi = (av_, a_mid) if av_ < a_mid else (a_mid, av_)
        if abs(hi - lo) > 1e-3:
            G.arc(cx, cy, r + 3 * ui, lo, hi, col, 2.8 * ui, segs=36)
    elif t > 0.003:
        G.arc(cx, cy, r + 3 * ui, av_, a_lo, col, 2.8 * ui, segs=36)
    G.segs([(cx + 0.2 * r * math.cos(av_), cy + 0.2 * r * math.sin(av_)),
            (cx + 0.85 * r * math.cos(av_), cy + 0.85 * r * math.sin(av_))], (0.95, 0.95, 0.96, 1), width=2.0 * ui)
    if auto:
        G.circle(cx + r * 0.95, cy + r * 0.95, 2.4 * ui, lu.AUTO_COLOR + (1.0,), segs=10)


def _automated(fid):
    o = fx.fx_obj()
    if o is None:
        return set()
    return set(fx._automated(o, fid).keys())


def draw_params(G, ak, scene, it, kind, lane, x0, y0, x1, y1):
    ui = G.ui
    ps = [p for p in fx.plist(it, kind) if _visible(it, kind, p)]
    if not ps:
        return
    fid = it['id']
    autos = _automated(fid)
    cw = 76 * ui
    cols = max(1, int((x1 - x0) / cw))
    rows = int(math.ceil(len(ps) / float(cols)))
    ch = min(66 * ui, (y1 - y0) / max(rows, 1))
    small = ch < 56 * ui
    r = (11 if small else 15) * ui
    cw = (x1 - x0) / cols
    acc = COL['vaccent'] if kind == 'visual' else COL['sfx'] if kind == 'sfx' else COL['accent']
    for i, p in enumerate(ps):
        cx = x0 + cw * (i % cols + 0.5)
        top = y1 - ch * (i // cols)
        G.text_fit(cx, top - 10 * ui, p['label'], 8, TH['dim'], cw - 6 * ui, align='CENTER')
        v = fx.get(fid, p['key'], p)
        k = p['kind']
        if k in ('float', 'int'):
            cy = top - 10 * ui - r - 8 * ui
            dg = lu.DRAG.get(ak) or {}
            if dg.get('kind') == 'pw_knob' and dg.get('fid') == fid and dg.get('key') == p['key']:
                v = dg.get('value', v)
            pknob(G, cx, cy, r, fxdefs.norm(p, v), acc, bipolar=p['lo'] < 0 < p['hi'], auto=p['key'] in autos)
            if p['key'] == 'pattern':
                txt = '%d steps' % bin(int(v) & 0xFFFF).count('1')
            else:
                txt = fxdefs.fmt(p, v)
            G.text_fit(cx, cy - r - 13 * ui, txt, 8.5, TH['text'], cw - 4 * ui, align='CENTER')
            lu.add(ak, cx - cw / 2 + 2 * ui, cy - r - 14 * ui, cx + cw / 2 - 2 * ui, top - 4 * ui, 'pw_knob', fid=fid,
                   key=p['key'], kind_=kind)
        else:
            bx0, bx1 = cx - cw / 2 + 6 * ui, cx + cw / 2 - 6 * ui
            by1 = top - 16 * ui
            by0 = by1 - 18 * ui
            if k == 'enum':
                G.rrect(bx0, by0, bx1, by1, 3 * ui, COL['panel'])
                G.text_fit(bx0 + 5 * ui, by0 + 5 * ui, fxdefs.fmt(p, v), 8.5, TH['text'], bx1 - bx0 - 16 * ui)
                G.tri((bx1 - 10 * ui, by0 + 11 * ui), (bx1 - 4 * ui, by0 + 11 * ui), (bx1 - 7 * ui, by0 + 6 * ui),
                      TH['dim'])
                lu.add(ak, bx0, by0, bx1, by1, 'pw_enum', fid=fid, key=p['key'], kind_=kind)
            elif k == 'bool':
                onb = float(v) >= 0.5
                G.rrect(bx0, by0, bx1, by1, 3 * ui, acc if onb else (0.27, 0.27, 0.29, 1.0))
                G.text((bx0 + bx1) / 2, by0 + 5 * ui, 'On' if onb else 'Off', 8.5, (0.05, 0.05, 0.06, 1) if onb
                       else TH['text'], align='CENTER')
                lu.add(ak, bx0, by0, bx1, by1, 'pw_bool', fid=fid, key=p['key'], kind_=kind)
            elif k == 'channel':
                G.rrect(bx0, by0, bx1, by1, 3 * ui, COL['panel'])
                G.text_fit(bx0 + 5 * ui, by0 + 5 * ui, str(v) or '-', 8.5, (0.95, 0.85, 1.0, 1), bx1 - bx0 - 16 * ui)
                G.tri((bx1 - 10 * ui, by0 + 11 * ui), (bx1 - 4 * ui, by0 + 11 * ui), (bx1 - 7 * ui, by0 + 6 * ui),
                      TH['dim'])
                lu.add(ak, bx0, by0, bx1, by1, 'pw_ch', fid=fid, key=p['key'], kind_=kind)
                # the live drive level under the channel box
                amt = _vfx_amount(scene, fid)
                G.rect(bx0, by0 - 6 * ui, bx1, by0 - 3 * ui, (0.08, 0.08, 0.09, 1))
                G.rect(bx0, by0 - 6 * ui, bx0 + (bx1 - bx0) * max(0.0, min(1.0, amt / 2.0)), by0 - 3 * ui, acc)
            elif k == 'color':
                c = tuple(v)[:3] if hasattr(v, '__len__') else (1, 1, 1)
                G.rrect(bx0, by0, bx1, by1, 3 * ui, tuple(min(1.0, x ** (1 / 2.2)) for x in c) + (1.0,))
                lu.add(ak, bx0, by0, bx1, by1, 'pw_color', fid=fid, key=p['key'], kind_=kind)


def _vfx_amount(scene, fid):
    nt = vfx.comp_tree(scene)
    n = nt.nodes.get('MXV ' + fid) if nt is not None else None
    try:
        return float(n.inputs['Amount'].default_value) if n is not None else 0.0
    except Exception:
        return 0.0


def draw_eq_fields(G, ak, it, x0, y0, x1, y1):
    """Channel EQ: per band its on / off button and frequency, gain, Q fields (drag up / down, wheel)."""
    ui = G.ui
    fid = it['id']
    ps = {p['key']: p for p in fxdefs.PLUGINS['channel_eq']['params']}
    cols = fxdefs.EQ_BANDS
    cw = (x1 - x0) / (len(cols) + 1)
    autos = _automated(fid)
    for i, (b, kind) in enumerate(cols):
        cx0 = x0 + cw * i
        col = BAND_COL[b]
        on = fx.get(fid, b + '_on', ps[b + '_on']) >= 0.5
        G.rrect(cx0 + 3 * ui, y1 - 16 * ui, cx0 + cw - 3 * ui, y1, 3 * ui, col + (1.0,) if on else
                (0.26, 0.26, 0.28, 1.0))
        lab = {'lc': 'Low Cut', 'ls': 'Low Shelf', 'hs': 'High Shelf', 'hc': 'High Cut'}.get(b, 'Band %s' % b[1])
        G.text_fit(cx0 + cw / 2, y1 - 12 * ui, lab, 8, (0.05, 0.05, 0.06, 1) if on else TH['dim'], cw - 8 * ui,
                   align='CENTER')
        lu.add(ak, cx0 + 3 * ui, y1 - 16 * ui, cx0 + cw - 3 * ui, y1, 'pw_bool', fid=fid, key=b + '_on',
               kind_='audio')
        keys = [b + '_freq'] + ([b + '_slope'] if kind.startswith('cut') else [b + '_gain', b + '_q'])
        fy = y1 - 22 * ui
        for k in keys:
            p = ps[k]
            v = fx.get(fid, k, p)
            fy0 = fy - 17 * ui
            G.rrect(cx0 + 5 * ui, fy0, cx0 + cw - 5 * ui, fy, 2.5 * ui, COL['panel'])
            txt = fxdefs.fmt(p, v)
            G.text_fit(cx0 + cw / 2, fy0 + 5 * ui, txt, 8.5, TH['text'] if on else TH['dim'], cw - 12 * ui,
                       align='CENTER')
            if k in autos:
                G.circle(cx0 + cw - 8 * ui, fy - 3 * ui, 2 * ui, lu.AUTO_COLOR + (1.0,), segs=8)
            lu.add(ak, cx0 + 5 * ui, fy0, cx0 + cw - 5 * ui, fy, 'pw_enum' if p['kind'] == 'enum' else 'pw_knob',
                   fid=fid, key=k, kind_='audio')
            fy = fy0 - 4 * ui
    # output gain
    p = ps['gain']
    cx = x0 + cw * len(cols) + cw / 2
    v = fx.get(fid, 'gain', p)
    G.text(cx, y1 - 12 * ui, 'Gain', 8, TH['dim'], align='CENTER')
    pknob(G, cx, y1 - 42 * ui, 14 * ui, fxdefs.norm(p, v), COL['accent'], bipolar=True, auto='gain' in autos)
    G.text(cx, y1 - 72 * ui, fxdefs.fmt(p, v), 8.5, TH['text'], align='CENTER')
    lu.add(ak, cx - cw / 2, y1 - 76 * ui, cx + cw / 2, y1 - 4 * ui, 'pw_knob', fid=fid, key='gain', kind_='audio')


# graphs --------------------------------------------------------------------------------------------------------
F_LO, F_HI = 20.0, 20000.0


def _fx_x(f, x0, x1):
    return x0 + (math.log(max(f, F_LO) / F_LO) / math.log(F_HI / F_LO)) * (x1 - x0)


def _x_fx(x, x0, x1):
    t = (x - x0) / max(x1 - x0, 1.0)
    return F_LO * (F_HI / F_LO) ** max(0.0, min(1.0, t))


def _freq_grid(G, x0, y0, x1, y1, labels=True):
    ui = G.ui
    for f in (50, 100, 200, 500, 1000, 2000, 5000, 10000):
        x = _fx_x(f, x0, x1)
        G.segs([(x, y0), (x, y1)], COL['grid'])
        if labels:
            G.text(x + 2 * ui, y0 + 3 * ui, ('%dk' % (f // 1000)) if f >= 1000 else str(f), 7, TH['dim'])


def _spectrum_back(G, D, lane, scene, x0, y0, x1, y1):
    """The strip's live spectrum behind a graph (what Logic's analyzer shows)."""
    S = D.specs.get(lane if lane not in ('master', 'song') else 'mix') if D is not None else None
    if S is None or not len(S):
        return
    now = av._now(scene, D)
    f = min(max(int(now * D.fps), 0), len(S) - 1)
    v = S[f]
    nb = len(v)
    cen = np.geomspace(30.0, 16000.0, nb + 2)[1:-1]
    pts = [(_fx_x(c, x0, x1), y0 + float(val) * (y1 - y0) * 0.92) for c, val in zip(cen, v)]
    G.strip(pts, (0.45, 0.80, 0.95, 0.35), width=1.2 * G.ui)


def graph_eq(G, ak, scene, D, it, kind, lane, x0, y0, x1, y1):
    ui = G.ui
    fid = it['id']
    _freq_grid(G, x0, y0, x1, y1)
    mid = (y0 + y1) / 2
    span = (y1 - y0) / 2 * 0.9
    for dbv in (-24, -12, 0, 12, 24):
        y = mid + dbv / 24.0 * span
        G.segs([(x0, y), (x1, y)], (1, 1, 1, 0.14 if dbv == 0 else 0.06))
        if dbv:
            G.text(x1 - 4 * ui, y + 2 * ui, '%+d' % dbv, 7, TH['dim'], align='RIGHT')
    _spectrum_back(G, D, lane, scene, x0, y0, x1, y1)
    ps = fxdefs.PLUGINS['channel_eq']['params']
    vals = fx.values(fid, ps)
    dg = lu.DRAG.get(ak) or {}
    v = fxdefs.resolve('channel_eq', vals)
    f = np.geomspace(F_LO, F_HI, 240)
    db = fxdsp.eq_curve_db(v, f)
    pts = [(_fx_x(ff, x0, x1), mid + max(-1.1, min(1.1, d / 24.0)) * span) for ff, d in zip(f, db)]
    on = it.get('on', True)
    G.strip(pts, (0.98, 0.98, 1.0, 0.95) if on else (0.6, 0.6, 0.6, 0.7), width=2.0 * ui)
    for b, bkind in fxdefs.EQ_BANDS:
        bon = vals[b + '_on'] >= 0.5
        fq = vals[b + '_freq']
        g = vals.get(b + '_gain', 0.0) if not bkind.startswith('cut') else 0.0
        x = _fx_x(fq, x0, x1)
        y = mid + max(-1.0, min(1.0, g / 24.0)) * span
        col = BAND_COL[b]
        hot = dg.get('kind') == 'pw_eqband' and dg.get('band') == b
        if bon:
            G.circle(x, y, (6.5 if hot else 5) * ui, col + (1.0,))
        else:
            G.arc(x, y, 5 * ui, 0, 2 * math.pi, col + (0.8,), 1.4 * ui)
        lu.add(ak, x - 8 * ui, y - 8 * ui, x + 8 * ui, y + 8 * ui, 'pw_eqband', fid=fid, band=b, gx0=x0, gx1=x1,
               gmid=mid, gspan=span)


def graph_filter(G, ak, scene, D, it, kind, lane, x0, y0, x1, y1):
    ui = G.ui
    fid = it['id']
    _freq_grid(G, x0, y0, x1, y1)
    _spectrum_back(G, D, lane, scene, x0, y0, x1, y1)
    ps = fxdefs.PLUGINS['autofilter']['params']
    P = fxdsp.Params('autofilter', fx.values(fid, ps))
    f = np.geomspace(F_LO, F_HI, 200)
    top = y1 - 10 * ui
    rng = top - y0

    def curve(fc, col, w):
        db = fxdsp.filter_curve_db(P['mode'], fc, P['reso'], f)
        pts = [(_fx_x(ff, x0, x1), y0 + max(0.0, min(1.0, (d + 36.0) / 48.0)) * rng) for ff, d in zip(f, db)]
        G.strip(pts, col, width=w)
    base = float(P['cutoff'])
    curve(base, (0.7, 0.7, 0.75, 0.55), 1.2 * ui)
    ctx = light_ctx(scene, D)
    cur = base
    if ctx is not None:
        now = av._now(scene, D)
        try:
            cur = float(fxdsp.autofilter_cutoffs(P, ctx, np.array([now]))[0])
        except Exception:
            cur = base
    on = it.get('on', True)
    curve(cur, COL['accent'] if on else (0.6, 0.6, 0.6, 0.8), 2.2 * ui)
    xc = _fx_x(cur, x0, x1)
    G.segs([(xc, y0), (xc, top)], (0.36, 0.74, 1.0, 0.35))
    G.text(x0 + 6 * ui, top - 2 * ui, '%s  ·  %s' % (fxdefs.fmt(fxdefs.param('autofilter', 'cutoff'), cur),
                                                      {'LFO': 'LFO', 'ENV': 'Envelope', 'BUILD': 'Build sweep',
                                                       'KICK': 'Kick duck', 'OFF': 'Static'}[P['mod']]), 8,
           TH['text'])


def graph_comp(G, ak, scene, D, it, kind, lane, x0, y0, x1, y1):
    ui = G.ui
    P = fxdsp.Params(it['type'], fx.values(it['id'], fx.plist(it, kind)))
    s = min(x1 - x0, y1 - y0) - 12 * ui
    gx0 = x0 + 10 * ui
    gy0 = y0 + 6 * ui
    for d in (-48, -36, -24, -12, 0):
        t = (d + 60) / 60.0
        G.segs([(gx0 + t * s, gy0), (gx0 + t * s, gy0 + s)], COL['grid'])
        G.segs([(gx0, gy0 + t * s), (gx0 + s, gy0 + t * s)], COL['grid'])
    L = np.linspace(-60, 0, 80)
    if it['type'] == 'compressor':
        out = fxdsp.comp_curve(P['threshold'], P['ratio'], P['knee'], L)
        thr = P['threshold']
    elif it['type'] == 'limiter':
        out = np.minimum(L + P['gain'], P['ceiling'])
        thr = P['ceiling']
    else:
        out = np.where(L > P['threshold'], L, L + P['reduction'])
        thr = P['threshold']
    pts = [(gx0 + (a + 60) / 60.0 * s, gy0 + max(0.0, min(1.0, (b + 60) / 60.0)) * s) for a, b in zip(L, out)]
    G.strip(pts, COL['accent'], width=2.0 * ui)
    tt = (thr + 60) / 60.0
    G.segs([(gx0 + tt * s, gy0), (gx0 + tt * s, gy0 + s)], (0.98, 0.8, 0.3, 0.5))
    G.text(gx0 + s + 14 * ui, gy0 + s - 12 * ui, it['type'].replace('_', ' ').title(), 10, TH['text'])
    G.text(gx0 + s + 14 * ui, gy0 + s - 28 * ui, 'threshold %s' % fxdefs.fmt({'kind': 'float', 'unit': 'dB', 'lo': -60,
                                                                               'hi': 0}, thr), 8.5, TH['dim'])
    # the strip's level right now
    if D is not None:
        ln = lane if lane not in ('master', 'song') else 'mix'
        rms, pk = D.level_at(ln, av._now(scene, D))
        dbn = lu.lin_to_db(pk * D.gain(ln))
        if dbn > -60:
            t = (dbn + 60) / 60.0
            G.circle(gx0 + t * s, gy0 + max(0.0, min(1.0, (float(np.interp(dbn, L, out)) + 60) / 60.0)) * s,
                     4 * ui, (1.0, 1.0, 1.0, 0.9))


def graph_delay(G, ak, scene, D, it, kind, lane, x0, y0, x1, y1):
    ui = G.ui
    P = fxdsp.Params(it['type'], fx.values(it['id'], fx.plist(it, kind)))
    ctx = light_ctx(scene, D)
    T = ctx.T if ctx is not None else 0.5
    beats = 4.0
    if it['type'] == 'stereo_delay':
        ms = P['time_mode'] == 'MS'
        tl = P['left_ms'] / 1000.0 if ms else fxdefs.beats_of(P['left']) * T
        tr = P['right_ms'] / 1000.0 if ms else fxdefs.beats_of(P['right']) * T
        fb, cf = P['feedback'], P['crossfeed']
    else:
        tl = tr = fxdefs.beats_of(P['time']) * T
        fb, cf = P['feedback'], 0.0
    span = beats * T
    mid = (y0 + y1) / 2
    for b in range(int(beats) + 1):
        x = x0 + b / beats * (x1 - x0)
        G.segs([(x, y0), (x, y1)], COL['grid'])
        G.text(x + 2 * ui, y0 + 3 * ui, 'beat %d' % (b + 1) if b < beats else '', 7, TH['dim'])
    G.segs([(x0, mid), (x1, mid)], (1, 1, 1, 0.12))
    h = (y1 - y0) / 2 * 0.85
    taps = []
    aL, aR = 1.0, 1.0
    t_l, t_r = tl, tr
    for k in range(24):
        taps.append((t_l, aL, 1))
        taps.append((t_r, aR, -1))
        nL = fb * ((1 - cf) * aL + cf * aR)
        nR = fb * ((1 - cf) * aR + cf * aL)
        aL, aR = nL, nR
        t_l += tl
        t_r += tr
    for t, a, sgn in taps:
        if t > span or a < 0.01:
            continue
        x = x0 + t / span * (x1 - x0)
        G.rect(x - 1.5 * ui, mid, x + 1.5 * ui, mid + sgn * a * h, COL['accent'] if sgn > 0 else
               (0.55, 0.85, 1.0, 0.9))
    G.text(x0 + 6 * ui, y1 - 14 * ui, 'L', 8, TH['dim'])
    G.text(x0 + 6 * ui, y0 + 14 * ui, 'R', 8, TH['dim'])


def graph_reverb(G, ak, scene, D, it, kind, lane, x0, y0, x1, y1):
    ui = G.ui
    P = fxdsp.Params('space', fx.values(it['id'], fx.plist(it, kind)))
    T = max(0.1, P['decay'])
    span = max(T * 1.3, 1.0) + P['predelay'] / 1000.0
    n = 120
    pts_lo, pts_hi = [], []
    for i in range(n + 1):
        t = span * i / n
        tt = max(0.0, t - P['predelay'] / 1000.0)
        build = 1 - math.exp(-tt / 0.03) if t > P['predelay'] / 1000.0 else 0.0
        a_lo = build * 10 ** (-3 * tt / T)
        a_hi = build * 10 ** (-3 * tt / (T / (1 + 4 * P['damping'])))
        x = x0 + (span - t if P['reverse'] else t) / span * (x1 - x0)
        pts_lo.append((x, y0 + 4 * ui + a_lo * (y1 - y0 - 14 * ui)))
        pts_hi.append((x, y0 + 4 * ui + a_hi * (y1 - y0 - 14 * ui)))
    G.strip(pts_lo, COL['accent'], width=2.0 * ui)
    G.strip(pts_hi, (0.75, 0.55, 1.0, 0.8), width=1.4 * ui)
    G.text(x1 - 8 * ui, y1 - 14 * ui, 'lows', 8, COL['accent'], align='RIGHT')
    G.text(x1 - 8 * ui, y1 - 26 * ui, 'highs', 8, (0.75, 0.55, 1.0, 0.9), align='RIGHT')
    G.text(x0 + 6 * ui, y1 - 14 * ui, '%s  ·  %.1f s%s' % (fxdefs.fmt(fxdefs.param('space', 'room'),
                                                                      fx.get(it['id'], 'room')), T,
                                                          '  ·  reverse' if P['reverse'] else ''), 8.5, TH['text'])


def graph_lfo(G, ak, scene, D, it, kind, lane, x0, y0, x1, y1):
    ui = G.ui
    P = fxdsp.Params(it['type'], fx.values(it['id'], fx.plist(it, kind)))
    ctx = light_ctx(scene, D)
    if ctx is None:
        return
    now = av._now(scene, D)
    b0 = math.floor(float(ctx.beat_pos(now)))
    beats = 2.0
    ts = ctx.time_of_beat(np.linspace(b0, b0 + beats, 240))
    if it['type'] == 'tremolo':
        if P['rate_mode'] == 'FREE':
            ph = ts * P['rate_hz']
        else:
            ph = ctx.beat_pos(ts) / fxdefs.beats_of(P['rate'], ctx.bpb)
        g = 1.0 - P['depth'] * (1.0 - fxdsp._lfo01(P['shape'], ph, P['smooth']))
    else:
        trig = fxdsp.trigger_times(P, ctx)
        i = np.searchsorted(trig, ts, side='right') - 1
        ic = np.clip(i, 0, len(trig) - 1)
        tau = ts - trig[ic]
        nxt = np.where(ic + 1 < len(trig), trig[np.minimum(ic + 1, len(trig) - 1)], trig[ic] + ctx.T)
        u = np.clip(tau / (max(P['release'], 0.05) * np.maximum(nxt - trig[ic], 1e-3)), 0, 1)
        g = 1.0 - P['depth'] * (1.0 - u) ** max(P['curve'], 0.05)
    pts = [(x0 + (x1 - x0) * k / 239.0, y0 + 6 * ui + float(v) * (y1 - y0 - 16 * ui)) for k, v in enumerate(g)]
    G.strip(pts, COL['accent'], width=2.0 * ui)
    xn = x0 + (float(ctx.beat_pos(now)) - b0) / beats * (x1 - x0)
    G.segs([(xn, y0), (xn, y1)], (1, 1, 1, 0.5), width=1.2 * ui)
    for b in range(3):
        x = x0 + b / beats * (x1 - x0)
        G.segs([(x, y0), (x, y1)], COL['grid'])


def graph_steps(G, ak, scene, D, it, kind, lane, x0, y0, x1, y1):
    ui = G.ui
    fid = it['id']
    p = fxdefs.param('trance_gate', 'pattern')
    pat = int(fx.get(fid, 'pattern', p)) & 0xFFFF
    ctx = light_ctx(scene, D)
    cur = -1
    if ctx is not None:
        spb = 1.0 / fxdefs.beats_of(fxdefs.enum_id('trance_gate', 'rate', fx.get(fid, 'rate')), ctx.bpb)
        cur = int(math.floor(float(ctx.beat_pos(av._now(scene, D))) * spb)) % 16
    cw = (x1 - x0 - 8 * ui) / 16.0
    for i in range(16):
        on = (pat >> i) & 1
        cx0 = x0 + 4 * ui + i * cw
        col = COL['accent'] if on else (0.20, 0.20, 0.22, 1.0)
        if i == cur:
            col = lu.shade(col, 1.35) if on else (0.32, 0.32, 0.35, 1.0)
        G.rrect(cx0 + 2 * ui, y0 + 8 * ui, cx0 + cw - 2 * ui, y1 - 18 * ui, 3 * ui, col)
        if i % 4 == 0:
            G.text(cx0 + 3 * ui, y1 - 14 * ui, str(i // 4 + 1), 8, TH['dim'])
        lu.add(ak, cx0, y0 + 6 * ui, cx0 + cw, y1 - 16 * ui, 'pw_step', fid=fid, step=i)


def graph_events(G, ak, scene, D, it, kind, lane, x0, y0, x1, y1):
    """Where a tempo-locked effect (or an SFX) happens: the song with its sections and the effect's windows."""
    ui = G.ui
    if D is None:
        return
    dur = max(D.dur, 1e-3)
    for s in D.sections:
        a, e = x0 + s['start'] / dur * (x1 - x0), x0 + s['end'] / dur * (x1 - x0)
        c = av.SECTION_COLORS.get(s['label'], (0.4, 0.4, 0.45))
        G.rect(a + 1, y0 + 4 * ui, e - 1, y0 + 14 * ui, c + (0.7,))
    ctx = light_ctx(scene, D)
    if ctx is None:
        return
    if kind == 'sfx':
        from .engine import fxsynth
        ev = dict(it, params=fx.values(it['id'], fx.plist(it, kind)))
        wins = [(s, e) for s, e, a in fxsynth.placements(ev, ctx)]
        col = tuple(fxdefs.SFX[it['type']]['color'])
    else:
        P = fxdsp.Params(it['type'], fx.values(it['id'], fx.plist(it, kind)))
        wins = fxdsp._windows(ctx, P['where'], P['length'], after=(it['type'] == 'tape_stop' and P['mode'] == 'START'))
        col = COL['accent'][:3]
    for s, e in wins:
        a = x0 + s / dur * (x1 - x0)
        b = max(a + 2 * ui, x0 + e / dur * (x1 - x0))
        G.rect(a, y0 + 18 * ui, b, y1 - 16 * ui, col + (0.85,))
    now = av._now(scene, D)
    xn = x0 + now / dur * (x1 - x0)
    G.segs([(xn, y0), (xn, y1)], (1, 1, 1, 0.6), width=1.2 * ui)
    G.text(x0 + 6 * ui, y1 - 13 * ui, '%d time%s in the song' % (len(wins), '' if len(wins) == 1 else 's'), 8.5,
           TH['text'])


def graph_drive(G, ak, scene, D, it, kind, lane, x0, y0, x1, y1):
    """A Visual FX's driving channel over the last 4 seconds, and the amount it gives now."""
    ui = G.ui
    fid = it['id']
    ch = str(fx.get(fid, 'ch', {'kind': 'channel', 'default': ''}))
    o = fx.fx_obj()
    base = float(o.get(fx.pkey(fid, 'base'), 0.0)) if o else 0.0
    depth = float(o.get(fx.pkey(fid, 'depth'), 1.0)) if o else 1.0
    ac = bpy.data.objects.get('AUDIO_CTRL')
    g = float(ac.get(ch + '_gain', 1.0)) if ac is not None else 1.0
    v = D.chans.get(ch) if D is not None else None
    now = av._now(scene, D) if D is not None else 0.0
    gate = float(o.get(fx.pkey(fid, 'gate'), 0.0)) if o else 0.0     # v26: 'Drops only' (times the drop envelope)
    dv = D.chans.get('drop') if (D is not None and gate > 0.0) else None
    if v is not None and len(v):
        f1 = int(now * D.fps)
        f0 = f1 - int(4 * D.fps)
        xs, ys = [], []
        for f in range(f0, f1 + 1):
            val = float(v[min(max(f, 0), len(v) - 1)]) if f >= 0 else 0.0
            amt = base + depth * min(max(val * g, 0.0), 2.0)
            if dv is not None and len(dv):
                r = float(dv[min(max(f, 0), len(dv) - 1)]) if f >= 0 else 0.0
                amt *= 1.0 - gate + gate * r
            xs.append(x0 + (f - f0) / max(f1 - f0, 1) * (x1 - x0))
            ys.append(y0 + 6 * ui + min(1.0, amt / 2.0) * (y1 - y0 - 20 * ui))
        G.strip(list(zip(xs, ys)), COL['vaccent'], width=2.0 * ui)
    amt = _vfx_amount(scene, fid)
    G.text(x0 + 8 * ui, y1 - 14 * ui, 'driven by %s  ·  amount %.2f' % (ch or '-', amt), 8.5, TH['text'])
    G.text(x1 - 8 * ui, y1 - 14 * ui, vfx.VFX[it['type']]['desc'], 8, TH['dim'], align='RIGHT')


GRAPHS = {'eq': graph_eq, 'filter': graph_filter, 'comp': graph_comp, 'delay': graph_delay, 'reverb': graph_reverb,
          'lfo': graph_lfo, 'steps': graph_steps, 'events': graph_events, 'drive': graph_drive}
_CTX = {'key': None, 'ctx': None}


def light_ctx(scene, D):
    """fxdsp.Ctx for drawing (the song's beat grid and sections; no audio)."""
    if D is None:
        return None
    bts, b0 = transport.beat_times(scene)
    key = (len(bts), float(bts[0]) if len(bts) else 0.0, b0, D.bpb, round(D.dur, 3), len(D.sections))
    if _CTX['key'] != key:
        try:
            _CTX['ctx'] = fxdsp.Ctx(48000, int(D.dur * 48000), fps=D.fps, beat_times=bts, beat0=b0, bpb=D.bpb,
                                    sections=D.sections, chans={k: D.chans[k] for k in ('build', 'kick')
                                                                if k in D.chans}, duration=D.dur)
        except Exception:
            _CTX['ctx'] = None
        _CTX['key'] = key
    return _CTX['ctx']


# ====================================================================================== the SFX track lane
def sfx_places(scene, D):
    """{event id: [(start, end, anchor)]} (computed from the grid, so it shows before the render lands)."""
    ctx = light_ctx(scene, D)
    out = {}
    if ctx is None:
        return out
    from .engine import fxsynth
    for it in fx.view().get('sfx', []):
        try:
            ev = dict(it, params=fx.values(it['id'], fx.plist(it, 'sfx')))
            out[it['id']] = fxsynth.placements(ev, ctx)
        except Exception:
            out[it['id']] = []
    return out


def draw_sfx_lane(G, ak, scene, D, y0, y1, X0, X1, xt, t0, t1, i_num, sel):
    """The SFX track in the arrange window: a header, its events as regions (drag to move, click to edit)."""
    ui = G.ui
    lh = y1 - y0
    col = COL['sfx'][:3]
    G.rect(X0, y0, X1, y1, TH['lane'] if i_num % 2 == 0 else TH['lane_alt'])
    lu.add(ak, X0, y0, X1, y1, 'sfx_lane')
    places = sfx_places(scene, D)
    items = {it['id']: it for it in fx.view().get('sfx', [])}
    wv = D.waves.get('sfx') if D is not None else None
    dg = lu.DRAG.get(ak) or {}
    for fid, pl in places.items():
        it = items.get(fid)
        if it is None:
            continue
        c = tuple(fxdefs.SFX[it['type']]['color'])
        on = it.get('on', True)
        for s, e, a in pl:
            if dg.get('kind') == 'sfx_drag' and dg.get('fid') == fid:
                ctx = light_ctx(scene, D)
                if ctx is not None:
                    db = dg['beats'] - dg['start_beats']
                    s = float(ctx.time_of_beat(ctx.beat_pos(s) + db))
                    e = float(ctx.time_of_beat(ctx.beat_pos(e) + db))
            if e < t0 or s > t1:
                continue
            a_, b_ = xt(max(s, t0)), xt(min(e, t1))
            body = lu.shade(c, 0.55 if on else 0.3)
            G.rrect(a_, y0 + 2 * ui, max(a_ + 3 * ui, b_), y1 - 2 * ui, 3 * ui, body)
            G.rrect(a_, y1 - 15 * ui, max(a_ + 3 * ui, b_), y1 - 2 * ui, 3 * ui, lu.shade(c, 0.9 if on else 0.45))
            G.text_fit(a_ + 4 * ui, y1 - 12 * ui, fxdefs.SFX[it['type']]['name'], 8.5, (0.05, 0.05, 0.06, 1),
                       max(0, b_ - a_ - 8 * ui))
            lu.add(ak, a_, y0, max(a_ + 3 * ui, b_), y1, 'sfx_ev', fid=fid)
    if wv is not None and len(wv):
        ev = av._envelope(D, 'sfx', t0, t1, int(X1 - X0))
        if ev is not None:
            mins, maxs = ev
            mid = (y0 + 2 * ui + y1 - 15 * ui) / 2
            amp = (lh - 19 * ui) / 2 * 0.9
            xs = X0 + np.arange(int(X1 - X0)) + 0.5
            pts = np.empty((len(xs) * 2, 2), np.float32)
            pts[0::2, 0] = xs
            pts[1::2, 0] = xs
            pts[0::2, 1] = mid + np.clip(mins, -1.2, 1.2) * amp
            pts[1::2, 1] = mid + np.clip(maxs, -1.2, 1.2) * amp
            G.segs(pts, (0.04, 0.04, 0.05, 0.55))
    if not places:
        G.text(X0 + 10 * ui, (y0 + y1) / 2 - 4 * ui,
               'SFX: click here or right-click for risers, impacts, downlifters, sub drops ... placed on the drops',
               8.5, TH['dim'])


def draw_sfx_header(G, ak, scene, y0, y1, X0, num, sel):
    ui = G.ui
    col = COL['sfx'][:3]
    G.rect(0, y0 + 1, X0 - 1, y1 - 1, TH['head_sel'] if sel else TH['head'])
    G.rect(0, y0 + 1, 4 * ui, y1 - 1, col + (1.0,))
    lu.add(ak, 0, y0, X0, y1, 'track', lane='sfx')
    G.text(10 * ui, y1 - 17 * ui, '%d' % num, 9, TH['dim'])
    G.text_fit(28 * ui, y1 - 17 * ui, 'SFX', 11, TH['text'], X0 - 90 * ui)
    st = av._strips(scene).get('sfx')
    bx = X0 - 46 * ui
    if st is None:
        if y1 - y0 >= 44 * ui:      # under the title
            lu.button(G, ak, 28 * ui, y0 + 6 * ui, 28 * ui + 70 * ui, y0 + 22 * ui, '+ Add SFX', 'sfx_add', size=8)
        else:                       # a short lane: on the title's row, at the right (where M / S go later)
            lu.button(G, ak, X0 - 78 * ui, y1 - 22 * ui, X0 - 6 * ui, y1 - 6 * ui, '+ Add SFX', 'sfx_add', size=8)
        return
    from . import studio
    lu.button(G, ak, bx, y1 - 22 * ui, bx + 19 * ui, y1 - 6 * ui, 'M', 'mute', on=studio.user_mute(st),
              on_color=TH['mute'], size=8, lane='sfx')
    lu.button(G, ak, bx + 22 * ui, y1 - 22 * ui, bx + 41 * ui, y1 - 6 * ui, 'S', 'solo',
              on=bool(st.get('mx_solo')), on_color=TH['solo'], size=8, lane='sfx')
    lu.button(G, ak, bx - 22 * ui, y1 - 22 * ui, bx - 3 * ui, y1 - 6 * ui, '+', 'sfx_add', size=9)
    if y1 - y0 >= 44 * ui:          # volume + meter like the other track headers
        sx0, sx1 = 28 * ui, X0 - 52 * ui
        sy = y0 + 13 * ui
        G.rect(sx0, sy - 1.5 * ui, sx1, sy + 1.5 * ui, TH['dark'])
        p = lu.db_to_pos(lu.lin_to_db(float(st.volume)))
        dg = lu.DRAG.get(ak) or {}
        if dg.get('lane') == 'sfx' and dg.get('kind') == 'hvol':
            p = dg['pos']
        kx = sx0 + p * (sx1 - sx0)
        G.rect(sx0, sy - 1.5 * ui, kx, sy + 1.5 * ui, lu.shade(col, 0.9))
        G.circle(kx, sy, 5 * ui, TH['text'])
        lu.add(ak, sx0 - 6 * ui, sy - 7 * ui, sx1 + 6 * ui, sy + 7 * ui, 'hvol', lane='sfx', x0=sx0, x1=sx1)
        D = av.song_data(scene)
        if D is not None:
            lv, _, muted = lu.strip_level(D, 'sfx', transport.now_seconds(scene), st)
            lu.meter_h(G, X0 - 46 * ui, sy - 3 * ui, X0 - 6 * ui, sy + 3 * ui, lu.lin_to_db(lv), dim=muted)


# ====================================================================================== interaction
def _spec(fid, key):
    kind, lane, i, it = fx.find(fid)
    if it is None:
        return None, None, None
    p = next((q for q in fx.plist(it, kind) if q['key'] == key), None)
    return kind, it, p


def _after_change(context, kind, fid=None):
    if kind == 'visual':
        vfx.sync(context.scene)
    fx.kick()
    _redraw(context)


def press(context, event, ak, z):
    sc = context.scene
    k = z.kind
    mx, my = event.mouse_region_x, event.mouse_region_y
    fid = z.d.get('fid')
    if k == 'pw_title':
        return {'kind': 'pw_move', 'mx': mx, 'my': my, 'x': PW.get('x', 0), 'y': PW.get('y', 0)}
    if k == 'pw_close':
        close_window()
        _redraw(context)
        return None
    if k in ('pw_power', 'afx_power', 'vfx_power'):
        kind, lane, i, it = fx.find(fid)
        fx.set_on(fid)
        _undo('bypass')
        _after_change(context, kind)
        return None
    if k == 'pw_follow':
        sc.mixxer_studio.vis_follow = not sc.mixxer_studio.vis_follow
        _undo('visuals follow')
        _redraw(context)
        return None
    if k == 'pw_preset':
        MT.clear()
        MT.update(fid=fid)
        _menu('MIXXER_MT_fx_presets')
        return None
    if k == 'pw_knob':
        kind, it, p = _spec(fid, z.d['key'])
        if p is None:
            return None
        v = fx.get(fid, p['key'], p)
        return {'kind': 'pw_knob', 'fid': fid, 'key': p['key'], 'y': my, 'start': fxdefs.norm(p, v), 'value': v,
                'k': kind, 'moved': False}
    if k in ('pw_enum', 'pw_ch'):
        MT.clear()
        MT.update(fid=fid, key=z.d['key'])
        _menu('MIXXER_MT_fx_channels' if k == 'pw_ch' else 'MIXXER_MT_fx_enum')
        return None
    if k == 'pw_bool':
        kind, it, p = _spec(fid, z.d['key'])
        if p is not None:
            fx.set_value(fid, p['key'], 0 if fx.get(fid, p['key'], p) >= 0.5 else 1, p, context)
            _undo('plug-in')
            _after_change(context, kind)
        return None
    if k == 'pw_color':
        bpy.ops.mixxer.fx_color('INVOKE_DEFAULT', fid=fid)
        return None
    if k == 'pw_step':
        p = fxdefs.param('trance_gate', 'pattern')
        pat = int(fx.get(fid, 'pattern', p)) ^ (1 << int(z.d['step']))
        fx.set_value(fid, 'pattern', pat, p, context)
        _undo('gate step')
        _after_change(context, 'audio')
        return None
    if k == 'pw_eqband':
        b = z.d['band']
        ps = {p['key']: p for p in fxdefs.PLUGINS['channel_eq']['params']}
        if fx.get(fid, b + '_on', ps[b + '_on']) < 0.5:
            fx.set_value(fid, b + '_on', 1, ps[b + '_on'], context)
        return {'kind': 'pw_eqband', 'fid': fid, 'band': b, 'gx0': z.d['gx0'], 'gx1': z.d['gx1'],
                'gmid': z.d['gmid'], 'gspan': z.d['gspan'], 'moved': False}
    if k == 'pw_bg':
        return None
    if k in ('afx_slot', 'vfx_slot'):
        kind = 'audio' if k == 'afx_slot' else 'visual'
        if PW.get('fid') == fid and PW.get('area') == ak:
            close_window()
        else:
            open_window(ak, fid, kind, z.d['lane'])
        if z.d['lane'] not in ('master', 'song', 'sfx'):
            lu.select_track(context, z.d['lane'])
        _redraw(context)
        return None
    if k in ('afx_menu', 'vfx_menu'):
        MT.clear()
        MT.update(fid=fid, lane=z.d['lane'], index=z.d['index'])
        _menu('MIXXER_MT_afx_slot' if k == 'afx_menu' else 'MIXXER_MT_vfx_slot')
        return None
    if k == 'afx_empty':
        fx.PENDING.update(lane=z.d['lane'], index=z.d['index'], replace='', kind='audio')
        _menu('MIXXER_MT_afx_add')
        return None
    if k == 'sfx_ev':
        ctx = light_ctx(sc, av.song_data(sc))
        t = lu._time_x(ak, mx)
        b = float(ctx.beat_pos(t)) if (ctx is not None and t is not None) else 0.0
        p = fxdefs.sfx_param(fx.find(fid)[3]['type'], 'offset')
        return {'kind': 'sfx_drag', 'fid': fid, 'x': mx, 'start_beats': b, 'beats': b, 'moved': False,
                'offset0': fx.get(fid, 'offset', p)}
    if k in ('sfx_add', 'sfx_lane'):
        t = lu._time_x(ak, mx) if k == 'sfx_lane' else None
        MT.clear()
        MT.update(at=t if t is not None else transport.now_seconds(sc))
        _menu('MIXXER_MT_sfx_add')
        return None
    return None


def drag(context, event, ak, st):
    mx, my = event.mouse_region_x, event.mouse_region_y
    ui = lu.G_UI(context)
    k = st['kind']
    if k == 'pw_move':
        PW['x'] = st['x'] + (mx - st['mx'])
        PW['y'] = st['y'] + (my - st['my'])
    elif k == 'pw_knob':
        kind, it, p = _spec(st['fid'], st['key'])
        if p is None:
            return
        rng = 0.0015 if event.shift else 0.006
        t = max(0.0, min(1.0, st['start'] + (my - st['y']) * rng / ui))
        v = fxdefs.denorm(p, t)
        st['value'] = v
        st['moved'] = True
        fx.set_value(st['fid'], st['key'], v, p, context)
        if kind == 'visual':
            pass   # drivers follow the property at once
    elif k == 'pw_eqband':
        b = st['band']
        ps = {p['key']: p for p in fxdefs.PLUGINS['channel_eq']['params']}
        f = _x_fx(mx, st['gx0'], st['gx1'])
        fx.set_value(st['fid'], b + '_freq', f, ps[b + '_freq'], context)
        if b + '_gain' in ps:
            g = (my - st['gmid']) / max(st['gspan'], 1.0) * 24.0
            fx.set_value(st['fid'], b + '_gain', round(g * 2) / 2.0, ps[b + '_gain'], context)
        st['moved'] = True
    elif k == 'sfx_drag':
        sc = context.scene
        ctx = light_ctx(sc, av.song_data(sc))
        t = lu._time_x(ak, mx)
        if ctx is not None and t is not None:
            b = float(ctx.beat_pos(t))
            step = 0.25 if event.shift else 1.0
            st['beats'] = st['start_beats'] + round((b - st['start_beats']) / step) * step
            st['moved'] = st['moved'] or abs(mx - st['x']) > 4 * ui
    lu.DRAG[ak] = st
    _redraw(context)


def release(context, event, ak, st, cancel=False):
    lu.DRAG.pop(ak, None)
    k = st['kind']
    if cancel:
        if k == 'pw_knob':
            kind, it, p = _spec(st['fid'], st['key'])
            if p is not None:
                fx.set_value(st['fid'], st['key'], fxdefs.denorm(p, st['start']), p)
        _redraw(context)
        return
    if k == 'pw_knob' or k == 'pw_eqband':
        if st.get('moved'):
            _undo('plug-in')
        fx.kick()
    elif k == 'sfx_drag':
        fid = st['fid']
        kind, lane, i, it = fx.find(fid)
        if it is None:
            return
        if not st['moved']:
            mak, area = mixer_area_key(context)
            open_window(ak, fid, 'sfx', 'sfx')
        else:
            p = fxdefs.sfx_param(it['type'], 'offset')
            fx.set_value(fid, 'offset', st['offset0'] + (st['beats'] - st['start_beats']), p, context)
            _undo('move SFX')
            fx.kick()
    _redraw(context)


def double(context, event, ak, z):
    k = z.kind
    fid = z.d.get('fid')
    if k == 'pw_knob':
        kind, it, p = _spec(fid, z.d['key'])
        if p is not None:
            fx.set_value(fid, p['key'], p['default'], p, context)
            _undo('reset')
            _after_change(context, kind)
        return True
    if k == 'pw_eqband':
        b = z.d['band']
        ps = {p['key']: p for p in fxdefs.PLUGINS['channel_eq']['params']}
        if b + '_gain' in ps:
            fx.set_value(fid, b + '_gain', 0.0, ps[b + '_gain'], context)
        else:
            fx.set_value(fid, b + '_on', 0, ps[b + '_on'], context)
        _undo('EQ band')
        _after_change(context, 'audio')
        return True
    if k in ('pw_title', 'pw_bg', 'pw_close'):
        return True
    return False


def wheel(context, event, ak, z, steps):
    k = z.kind
    fid = z.d.get('fid')
    if k == 'pw_knob':
        kind, it, p = _spec(fid, z.d['key'])
        if p is None:
            return False
        t = fxdefs.norm(p, fx.get(fid, p['key'], p))
        dt = (0.005 if event.shift else 0.02) * steps
        if p['kind'] in ('int', 'enum'):
            v = fx.get(fid, p['key'], p) + steps
        else:
            v = fxdefs.denorm(p, t + dt)
        fx.set_value(fid, p['key'], v, p, context)
        _after_change(context, kind)
        return True
    if k == 'pw_eqband':
        b = z.d['band']
        ps = {p['key']: p for p in fxdefs.PLUGINS['channel_eq']['params']}
        if b + '_q' in ps:
            p = ps[b + '_q']
            fx.set_value(fid, b + '_q', fxdefs.denorm(p, fxdefs.norm(p, fx.get(fid, b + '_q', p)) + 0.03 * steps), p,
                         context)
            _after_change(context, 'audio')
        return True
    return False


def context_menu(context, event, ak, z):
    k = z.kind
    fid = z.d.get('fid')
    if k == 'pw_knob':
        MT.clear()
        MT.update(fid=fid, key=z.d['key'])
        _menu('MIXXER_MT_fx_param')
        return True
    if k in ('afx_slot', 'afx_power', 'afx_menu'):
        MT.clear()
        MT.update(fid=fid, lane=z.d['lane'], index=z.d['index'])
        _menu('MIXXER_MT_afx_slot')
        return True
    if k in ('vfx_slot', 'vfx_power', 'vfx_menu'):
        MT.clear()
        MT.update(fid=fid, lane=z.d['lane'], index=z.d['index'])
        _menu('MIXXER_MT_vfx_slot')
        return True
    if k == 'afx_empty':
        fx.PENDING.update(lane=z.d['lane'], index=z.d['index'], replace='', kind='audio')
        _menu('MIXXER_MT_afx_add')
        return True
    if k == 'sfx_ev':
        MT.clear()
        MT.update(fid=fid)
        _menu('MIXXER_MT_sfx_event')
        return True
    if k in ('sfx_lane', 'sfx_add'):
        MT.clear()
        MT.update(at=lu._time_x(ak, event.mouse_region_x) or transport.now_seconds(context.scene))
        _menu('MIXXER_MT_sfx_add')
        return True
    if k.startswith('pw_'):
        return True
    return False


def key_close(context):
    if PW:
        close_window()
        _redraw(context)
        return True
    return False


# ====================================================================================== operators
def _open_in_studio(context, fid, kind, lane):
    ak, area = mixer_area_key(context)
    if ak is not None:
        open_window(ak, fid, kind, lane)
        if area is not None:
            area.tag_redraw()


class MIXXER_OT_afx_add(bpy.types.Operator):
    """Insert this plug-in on the track (or replace the one in the slot)"""
    bl_idname = 'mixxer.afx_add'
    bl_label = 'Add Audio FX'
    bl_options = {'REGISTER', 'UNDO'}
    ptype: StringProperty()
    lane: StringProperty(default='')
    index: IntProperty(default=-1)
    replace: StringProperty(default='')

    @classmethod
    def description(cls, context, props):
        d = fxdefs.PLUGINS.get(props.ptype)
        return d['desc'] if d else 'Insert an audio plug-in'

    def execute(self, context):
        lane = self.lane or fx.PENDING.get('lane') or lu.selected_track(context.scene) or 'mix'
        rep = self.replace or fx.PENDING.get('replace', '')
        if rep:
            it = fx.replace(rep, self.ptype)
        else:
            idx = self.index if self.index >= 0 else int(fx.PENDING.get('index', -1))
            it = fx.add(lane, self.ptype, 'audio', idx)
        fx.PENDING.update(replace='', index=-1)
        if it is None:
            return {'CANCELLED'}
        SEL['fid'] = it['id']
        _open_in_studio(context, it['id'], 'audio', lane)
        if lane not in ('master', 'song', 'sfx'):
            try:
                lu.select_track(context, lane)
            except Exception:
                pass
            try:
                from . import studio
                st = av._strips(context.scene).get(lane)
                if st is not None and studio.group_of(st) == 'STEMS' and studio.monitor(context.scene) == 'MIX':
                    studio.set_monitor(context.scene, 'STEMS')
                    context.scene.mixxer.status = 'Listening to the stems now (the %s plug-ins play on them)' % \
                        stem_title(lane)
            except Exception:
                pass
        fx.kick()
        _redraw(context)
        return {'FINISHED'}


class MIXXER_OT_vfx_add(bpy.types.Operator):
    """Add this screen effect, driven by the track's channel (change it in the plug-in window)"""
    bl_idname = 'mixxer.vfx_add'
    bl_label = 'Add Visual FX'
    bl_options = {'REGISTER', 'UNDO'}
    vtype: StringProperty()
    lane: StringProperty(default='')

    @classmethod
    def description(cls, context, props):
        d = vfx.VFX.get(props.vtype)
        return d['desc'] if d else 'Add a screen effect'

    def execute(self, context):
        lane = self.lane or fx.PENDING.get('lane') or lu.selected_track(context.scene) or 'mix'
        it = vfx.add(lane, self.vtype)
        SEL['fid'] = it['id']
        _open_in_studio(context, it['id'], 'visual', lane)
        if lane not in ('master', 'song', 'sfx'):
            try:
                lu.select_track(context, lane)
            except Exception:
                pass
        _redraw(context)
        return {'FINISHED'}


class MIXXER_OT_sfx_add(bpy.types.Operator):
    """Add this sound effect to the SFX track"""
    bl_idname = 'mixxer.sfx_add'
    bl_label = 'Add SFX'
    bl_options = {'REGISTER', 'UNDO'}
    stype: StringProperty()
    where: StringProperty(default='DROPS')
    at: FloatProperty(default=-1.0)

    @classmethod
    def description(cls, context, props):
        d = fxdefs.SFX.get(props.stype)
        return d['desc'] if d else 'Add a sound effect'

    def execute(self, context):
        it = fx.add('sfx', self.stype, 'sfx')
        p = fxdefs.sfx_param(self.stype, 'where')
        ids = [i[0] for i in p['items']]
        fx.set_value(it['id'], 'where', ids.index(self.where) if self.where in ids else 0, p)
        if self.where == 'PLAYHEAD':
            d = fx.load()
            for e in d['sfx']:
                if e['id'] == it['id']:
                    e['at'] = float(self.at if self.at >= 0 else MT.get('at') or
                                    transport.now_seconds(context.scene))
            fx.save(d)
        SEL['fid'] = it['id']
        fx.kick()
        _redraw(context)
        n = len(sfx_places(context.scene, av.song_data(context.scene)).get(it['id'], []))
        if n == 0 and self.where != 'PLAYHEAD':
            self.report({'WARNING'}, 'This song has no %s: pick another place in the SFX window' %
                        dict(fxdefs.SFX_ANCHORS).get(self.where, self.where).lower())
        return {'FINISHED'}


class MIXXER_OT_fx_remove(bpy.types.Operator):
    """Remove this effect"""
    bl_idname = 'mixxer.fx_remove'
    bl_label = 'Remove Effect'
    bl_options = {'REGISTER', 'UNDO'}
    fid: StringProperty()

    def execute(self, context):
        kind = fx.find(self.fid)[0]
        if not fx.remove(self.fid):
            return {'CANCELLED'}
        if PW.get('fid') == self.fid:
            close_window()
        _after_change(context, kind)
        return {'FINISHED'}


class MIXXER_OT_fx_bypass(bpy.types.Operator):
    """Bypass (switch off) or switch on this effect"""
    bl_idname = 'mixxer.fx_bypass'
    bl_label = 'Bypass'
    bl_options = {'REGISTER', 'UNDO'}
    fid: StringProperty()

    def execute(self, context):
        kind = fx.find(self.fid)[0]
        if fx.set_on(self.fid) is None:
            return {'CANCELLED'}
        _after_change(context, kind)
        return {'FINISHED'}


class MIXXER_OT_fx_move(bpy.types.Operator):
    """Move this effect up or down the chain (the order changes the sound)"""
    bl_idname = 'mixxer.fx_move'
    bl_label = 'Move Effect'
    bl_options = {'REGISTER', 'UNDO'}
    fid: StringProperty()
    delta: IntProperty(default=1)

    def execute(self, context):
        kind = fx.find(self.fid)[0]
        if not fx.move(self.fid, self.delta):
            return {'CANCELLED'}
        _after_change(context, kind)
        return {'FINISHED'}


class MIXXER_OT_fx_preset(bpy.types.Operator):
    """Load this setting"""
    bl_idname = 'mixxer.fx_preset'
    bl_label = 'Plug-in Setting'
    bl_options = {'REGISTER', 'UNDO'}
    fid: StringProperty()
    name: StringProperty()

    def execute(self, context):
        kind = fx.find(self.fid)[0]
        if self.name == 'Default':
            kd, lane, i, it = fx.find(self.fid)
            for p in fx.plist(it, kd):
                if p['kind'] not in ('channel', 'color'):
                    fx.set_value(self.fid, p['key'], p['default'], p)
            o = fx.fx_obj()
            if o is not None:
                o[self.fid + '_preset'] = 'Default'
        elif not fx.apply_preset(self.fid, self.name):
            return {'CANCELLED'}
        _after_change(context, kind)
        return {'FINISHED'}


class MIXXER_OT_fx_set(bpy.types.Operator):
    """Set this value"""
    bl_idname = 'mixxer.fx_set'
    bl_label = 'Set'
    bl_options = {'REGISTER', 'UNDO'}
    fid: StringProperty()
    key: StringProperty()
    value: FloatProperty()
    text: StringProperty(default='')

    def execute(self, context):
        kind, it, p = _spec(self.fid, self.key)
        if p is None:
            return {'CANCELLED'}
        if p['kind'] == 'channel':
            vfx.set_channel(self.fid, self.text)
        else:
            fx.set_value(self.fid, self.key, self.value, p, context)
        _after_change(context, kind)
        return {'FINISHED'}


class MIXXER_OT_fx_param(bpy.types.Operator):
    """Reset, keyframe or clear the automation of a plug-in control"""
    bl_idname = 'mixxer.fx_param'
    bl_label = 'Plug-in Control'
    bl_options = {'REGISTER', 'UNDO'}
    fid: StringProperty()
    key: StringProperty()
    action: bpy.props.EnumProperty(items=[('RESET', 'Reset', ''), ('KEY', 'Keyframe', ''), ('CLEAR', 'Clear', '')])

    def execute(self, context):
        kind, it, p = _spec(self.fid, self.key)
        if p is None:
            return {'CANCELLED'}
        o = fx.fx_obj()
        path = '["%s"]' % fx.pkey(self.fid, self.key)
        if self.action == 'RESET':
            fx.set_value(self.fid, self.key, p['default'], p)
        elif self.action == 'KEY':
            o.keyframe_insert(data_path=path, frame=context.scene.frame_current)
        else:
            fc = fx._automated(o, self.fid).get(self.key)
            if fc is not None:
                try:
                    from bpy_extras.anim_utils import action_get_channelbag_for_slot
                    cb = action_get_channelbag_for_slot(o.animation_data.action, o.animation_data.action_slot)
                    cb.fcurves.remove(fc)
                except Exception as e:
                    self.report({'WARNING'}, str(e))
        _after_change(context, kind)
        return {'FINISHED'}


class MIXXER_OT_fx_color(bpy.types.Operator):
    """Pick the effect's colour"""
    bl_idname = 'mixxer.fx_color'
    bl_label = 'Colour'
    fid: StringProperty()

    def invoke(self, context, event):
        return context.window_manager.invoke_popup(self, width=240)

    def execute(self, context):
        return {'FINISHED'}

    def draw(self, context):
        o = fx.fx_obj()
        k = fx.pkey(self.fid, 'color')
        if o is not None and k in o.keys():
            self.layout.prop(o, '["%s"]' % k, text='Colour')


class MIXXER_OT_fx_open(bpy.types.Operator):
    """Open this effect's window over the Studio mixer"""
    bl_idname = 'mixxer.fx_open'
    bl_label = 'Open Effect'
    fid: StringProperty()

    def execute(self, context):
        kind, lane, i, it = fx.find(self.fid)
        if it is None:
            return {'CANCELLED'}
        SEL['fid'] = self.fid
        ak, area = mixer_area_key(context)
        if ak is None:
            PENDING_OPEN.clear()
            PENDING_OPEN.update(fid=self.fid, kind=kind, lane=lane)
            try:
                bpy.ops.mixxer.open_studio()
            except Exception as e:
                self.report({'WARNING'}, 'Open the Studio to see the plug-in window (%s)' % e)
                return {'CANCELLED'}
        else:
            open_window(ak, self.fid, kind, lane)
        _redraw(context)
        return {'FINISHED'}


class MIXXER_OT_fx_select(bpy.types.Operator):
    """Show this effect's controls here"""
    bl_idname = 'mixxer.fx_select'
    bl_label = 'Select Effect'
    fid: StringProperty()

    def execute(self, context):
        SEL['fid'] = '' if SEL.get('fid') == self.fid else self.fid
        _redraw(context)
        return {'FINISHED'}


class MIXXER_OT_fx_menu(bpy.types.Operator):
    """Add an effect to this track"""
    bl_idname = 'mixxer.fx_menu'
    bl_label = 'Add Effect'
    lane: StringProperty()
    what: bpy.props.EnumProperty(items=[('AUDIO', 'Audio FX', ''), ('VISUAL', 'Visual FX', ''), ('SFX', 'SFX', '')])

    def execute(self, context):
        fx.PENDING.update(lane=self.lane, index=-1, replace='', kind=self.what.lower())
        MT.clear()
        MT.update(at=transport.now_seconds(context.scene))
        _menu({'AUDIO': 'MIXXER_MT_afx_add', 'VISUAL': 'MIXXER_MT_vfx_add', 'SFX': 'MIXXER_MT_sfx_add'}[self.what])
        return {'FINISHED'}


class MIXXER_OT_fx_enum_menu(bpy.types.Operator):
    """Choose"""
    bl_idname = 'mixxer.fx_enum_menu'
    bl_label = 'Choose'
    fid: StringProperty()
    key: StringProperty()

    def execute(self, context):
        MT.clear()
        MT.update(fid=self.fid, key=self.key)
        _menu('MIXXER_MT_fx_channels' if self.key == 'ch' else 'MIXXER_MT_fx_enum')
        return {'FINISHED'}


class MIXXER_OT_fx_render(bpy.types.Operator):
    """Render the Audio FX again now"""
    bl_idname = 'mixxer.fx_render'
    bl_label = 'Re-render Audio FX'

    def execute(self, context):
        fx.render_now(context.scene)
        fx.kick()
        return {'FINISHED'}


# ====================================================================================== menus
HAS_SEARCH = None


def _search_ok():
    global HAS_SEARCH
    if HAS_SEARCH is None:
        try:
            HAS_SEARCH = 'search_single_menu' in dir(bpy.ops.wm)
        except Exception:
            HAS_SEARCH = False
    return HAS_SEARCH


class MIXXER_MT_afx_add(bpy.types.Menu):
    bl_label = 'Audio FX'
    bl_idname = 'MIXXER_MT_afx_add'

    def draw(self, context):
        lu.SEEN[self.bl_idname] = time.time()
        L = self.layout
        if _search_ok():
            op = L.operator('wm.search_single_menu', text='Search...', icon='VIEWZOOM')
            op.menu_idname = 'MIXXER_MT_afx_add'
            L.separator()
        if fx.RECENT:
            L.label(text='Recent')
            for k in fx.RECENT[:5]:
                L.operator('mixxer.afx_add', text=fxdefs.PLUGINS[k]['name']).ptype = k
            L.separator()
        cats = fxdefs.by_category()
        for c in fxdefs.CATEGORIES:
            if cats.get(c):
                L.menu('MIXXER_MT_afx_cat_%d' % fxdefs.CATEGORIES.index(c), text=c)
        if fx.PENDING.get('replace'):
            L.separator()
            L.operator('mixxer.fx_remove', text='No Plug-in', icon='X').fid = fx.PENDING['replace']


def _afx_cat_menu(i, cat):
    def draw(self, context):
        for k in fxdefs.by_category()[cat]:
            self.layout.operator('mixxer.afx_add', text=fxdefs.PLUGINS[k]['name']).ptype = k
    return type('MIXXER_MT_afx_cat_%d' % i, (bpy.types.Menu,), {'bl_label': cat,
                                                                 'bl_idname': 'MIXXER_MT_afx_cat_%d' % i,
                                                                 'draw': draw})


AFX_CATS = [_afx_cat_menu(i, c) for i, c in enumerate(fxdefs.CATEGORIES)]


class MIXXER_MT_afx_slot(bpy.types.Menu):
    bl_label = 'Plug-in'
    bl_idname = 'MIXXER_MT_afx_slot'

    def draw(self, context):
        L = self.layout
        fid = MT.get('fid', '')
        kind, lane, i, it = fx.find(fid)
        if it is None:
            return
        L.label(text=fx.title(it, kind), icon='SOUND')
        L.operator('mixxer.fx_open', text='Open Plug-in Window', icon='WINDOW').fid = fid
        L.operator('mixxer.fx_bypass', text='Bypass' if it.get('on', True) else 'Switch On',
                   icon='QUIT').fid = fid
        L.menu('MIXXER_MT_fx_presets', text='Settings')
        fx.PENDING.update(lane=lane, index=i, replace=fid, kind='audio')
        L.menu('MIXXER_MT_afx_add', text='Replace With')
        L.separator()
        op = L.operator('mixxer.fx_move', text='Move Up', icon='TRIA_UP')
        op.fid, op.delta = fid, -1
        op = L.operator('mixxer.fx_move', text='Move Down', icon='TRIA_DOWN')
        op.fid, op.delta = fid, 1
        L.separator()
        L.operator('mixxer.fx_remove', text='Remove', icon='X').fid = fid


class MIXXER_MT_vfx_add(bpy.types.Menu):
    bl_label = 'Visual FX'
    bl_idname = 'MIXXER_MT_vfx_add'

    def draw(self, context):
        lu.SEEN[self.bl_idname] = time.time()
        L = self.layout
        if _search_ok():
            op = L.operator('wm.search_single_menu', text='Search...', icon='VIEWZOOM')
            op.menu_idname = 'MIXXER_MT_vfx_add'
            L.separator()
        L.label(text='Screen effects (live in the 3D view)')
        if (fx.PENDING.get('lane') or 'mix') == 'master':
            L.menu('MIXXER_MT_vfx_presets', text='Presets (whole chains)', icon='PRESET')
            L.separator()
        cats = vfx.by_category()
        for i, c in enumerate(vfx.CATS):
            if cats.get(c):
                L.menu('MIXXER_MT_vfx_cat_%d' % i, text=c)
        lane = fx.PENDING.get('lane') or 'mix'
        if lane not in ('song', 'master', 'sfx'):
            L.separator()
            L.menu('MIXXER_MT_vfx_layers', text='3D Visualizer from %s' % stem_title(lane), icon='GEOMETRY_NODES')


def _vfx_cat_menu(i, cat):
    def draw(self, context):
        lane = fx.PENDING.get('lane') or 'mix'
        for k in vfx.by_category()[cat]:
            op = self.layout.operator('mixxer.vfx_add', text=vfx.VFX[k]['name'])
            op.vtype, op.lane = k, lane
    return type('MIXXER_MT_vfx_cat_%d' % i, (bpy.types.Menu,), {'bl_label': cat,
                                                                 'bl_idname': 'MIXXER_MT_vfx_cat_%d' % i,
                                                                 'draw': draw})


VFX_CATS = [_vfx_cat_menu(i, c) for i, c in enumerate(vfx.CATS)]


class MIXXER_MT_vfx_layers(bpy.types.Menu):
    bl_label = '3D Visualizer'
    bl_idname = 'MIXXER_MT_vfx_layers'

    def draw(self, context):
        from .viz import layers
        ln = fx.PENDING.get('lane') or 'mix'
        for k, v in layers.STYLES.items():
            op = self.layout.operator('mixxer.scope_add_fx', text='%s from %s' % (v[1], stem_title(ln)))
            op.style, op.lane = k, ln


class MIXXER_MT_vfx_slot(bpy.types.Menu):
    bl_label = 'Visual FX'
    bl_idname = 'MIXXER_MT_vfx_slot'

    def draw(self, context):
        L = self.layout
        fid = MT.get('fid', '')
        kind, lane, i, it = fx.find(fid)
        if it is None:
            return
        L.label(text=fx.title(it, kind), icon='NODE_COMPOSITING')
        L.operator('mixxer.fx_open', text='Open Effect Window', icon='WINDOW').fid = fid
        L.operator('mixxer.fx_bypass', text='Bypass' if it.get('on', True) else 'Switch On', icon='QUIT').fid = fid
        MT['key'] = 'ch'
        L.menu('MIXXER_MT_fx_channels', text='Driven By')
        L.separator()
        op = L.operator('mixxer.fx_move', text='Move Up', icon='TRIA_UP')
        op.fid, op.delta = fid, -1
        op = L.operator('mixxer.fx_move', text='Move Down', icon='TRIA_DOWN')
        op.fid, op.delta = fid, 1
        L.separator()
        L.operator('mixxer.fx_remove', text='Remove', icon='X').fid = fid


class MIXXER_MT_fx_presets(bpy.types.Menu):
    bl_label = 'Settings'
    bl_idname = 'MIXXER_MT_fx_presets'

    def draw(self, context):
        L = self.layout
        fid = MT.get('fid', '')
        kind, lane, i, it = fx.find(fid)
        if it is None:
            return
        spec = fxdefs.PLUGINS.get(it['type']) if kind == 'audio' else fxdefs.SFX.get(it['type']) if kind == 'sfx' \
            else vfx.VFX.get(it['type'])
        cur = fx.preset_name(fid)
        for nm in ['Default'] + list((spec or {}).get('presets', {}).keys()):
            op = L.operator('mixxer.fx_preset', text=nm, icon='CHECKMARK' if nm == cur else 'BLANK1')
            op.fid, op.name = fid, nm


class MIXXER_MT_fx_enum(bpy.types.Menu):
    bl_label = 'Choose'
    bl_idname = 'MIXXER_MT_fx_enum'

    def draw(self, context):
        L = self.layout
        fid, key = MT.get('fid', ''), MT.get('key', '')
        kind, it, p = _spec(fid, key)
        if p is None or p['kind'] != 'enum':
            return
        cur = int(round(fx.get(fid, key, p)))
        for i, (ident, lab) in enumerate(p['items']):
            op = L.operator('mixxer.fx_set', text=lab, icon='CHECKMARK' if i == cur else 'BLANK1')
            op.fid, op.key, op.value = fid, key, float(i)


class MIXXER_MT_fx_channels(bpy.types.Menu):
    bl_label = 'Driven By'
    bl_idname = 'MIXXER_MT_fx_channels'

    def draw(self, context):
        L = self.layout
        fid = MT.get('fid', '')
        kind, lane, i, it = fx.find(fid)
        if it is None:
            return
        cur = str(fx.get(fid, 'ch', {'kind': 'channel', 'default': ''}))
        ac = bpy.data.objects.get('AUDIO_CTRL')
        have = [c for c in (ac.get('mx_channels', []) if ac is not None else [])]
        mine = lu.channels_of(context.scene, lane) if lane not in ('song', 'master', 'sfx') else []
        song = [c for c in lu.SONG_CHANNELS if c in have]
        rest = sorted(c for c in have if c not in mine and c not in song and c not in ('section', 'beat'))
        col = L.column()
        if mine:
            col.label(text=stem_title(lane))
            for c in mine:
                op = col.operator('mixxer.fx_set', text=c, icon='CHECKMARK' if c == cur else 'BLANK1')
                op.fid, op.key, op.text = fid, 'ch', c
            col.separator()
        col.label(text='Song')
        for c in song:
            op = col.operator('mixxer.fx_set', text=c.replace('_', ' '), icon='CHECKMARK' if c == cur else 'BLANK1')
            op.fid, op.key, op.text = fid, 'ch', c
        col.separator()
        col.label(text='All channels')
        for c in rest:
            op = col.operator('mixxer.fx_set', text=c, icon='CHECKMARK' if c == cur else 'BLANK1')
            op.fid, op.key, op.text = fid, 'ch', c


class MIXXER_MT_fx_param(bpy.types.Menu):
    bl_label = 'Control'
    bl_idname = 'MIXXER_MT_fx_param'

    def draw(self, context):
        L = self.layout
        fid, key = MT.get('fid', ''), MT.get('key', '')
        kind, it, p = _spec(fid, key)
        if p is None:
            return
        L.label(text='%s  ·  %s' % (p['label'], fxdefs.fmt(p, fx.get(fid, key, p))))
        for act, lab, icon in (('RESET', 'Reset to Default', 'LOOP_BACK'),
                               ('KEY', 'Keyframe at Playhead (automation)', 'KEYFRAME_HLT'),
                               ('CLEAR', 'Clear Automation', 'KEYFRAME')):
            op = L.operator('mixxer.fx_param', text=lab, icon=icon)
            op.fid, op.key, op.action = fid, key, act
        L.prop(context.scene.mixxer_tx, 'auto_write', text='Automation Write')


class MIXXER_MT_sfx_add(bpy.types.Menu):
    bl_label = 'Add SFX'
    bl_idname = 'MIXXER_MT_sfx_add'

    def draw(self, context):
        lu.SEEN[self.bl_idname] = time.time()
        L = self.layout
        L.label(text='Sound effects on the SFX track')
        for i, k in enumerate(fxdefs.SFX_ORDER):
            L.menu('MIXXER_MT_sfx_type_%d' % i, text=fxdefs.SFX[k]['name'])


def _sfx_type_menu(i, key):
    def draw(self, context):
        L = self.layout
        info = av.song_data(context.scene)
        ctx = light_ctx(context.scene, info)
        for ident, lab in fxdefs.SFX_ANCHORS:
            n = len(ctx.anchors(ident)) if (ctx is not None and ident != 'PLAYHEAD') else 1
            row = L.row()
            row.enabled = n > 0
            op = row.operator('mixxer.sfx_add', text='%s%s' % (lab, '' if ident == 'PLAYHEAD' else '  (%d)' % n))
            op.stype, op.where = key, ident
            if ident == 'PLAYHEAD':
                op.at = float(MT.get('at') if MT.get('at') is not None else -1.0)
    return type('MIXXER_MT_sfx_type_%d' % i, (bpy.types.Menu,), {'bl_label': fxdefs.SFX[key]['name'],
                                                                  'bl_idname': 'MIXXER_MT_sfx_type_%d' % i,
                                                                  'draw': draw})


SFX_TYPES = [_sfx_type_menu(i, k) for i, k in enumerate(fxdefs.SFX_ORDER)]


class MIXXER_MT_sfx_event(bpy.types.Menu):
    bl_label = 'SFX'
    bl_idname = 'MIXXER_MT_sfx_event'

    def draw(self, context):
        L = self.layout
        fid = MT.get('fid', '')
        kind, lane, i, it = fx.find(fid)
        if it is None:
            return
        L.label(text=fx.title(it, kind), icon='SPEAKER')
        L.operator('mixxer.fx_open', text='Edit', icon='WINDOW').fid = fid
        MT['key'] = 'where'
        L.menu('MIXXER_MT_fx_enum', text='Where')
        L.operator('mixxer.fx_bypass', text='Bypass' if it.get('on', True) else 'Switch On', icon='QUIT').fid = fid
        L.separator()
        L.operator('mixxer.fx_remove', text='Remove', icon='X').fid = fid


# ====================================================================================== the Inspector
def draw_param_row(layout, fid, p):
    o = fx.fx_obj()
    if o is None:
        return
    k = fx.pkey(fid, p['key'])
    if k not in o.keys():
        return
    r = layout.row(align=True)
    if p['kind'] in ('float', 'int'):
        if p['key'] == 'pattern':
            r.label(text='%s: %s' % (p['label'], format(int(o[k]) & 0xFFFF, '016b')[::-1]))
            return
        r.prop(o, '["%s"]' % k, text=p['label'], slider=True)
        r.prop_decorator(o, '["%s"]' % k)
    elif p['kind'] == 'enum':
        r.label(text=p['label'])
        op = r.operator('mixxer.fx_enum_menu', text=fxdefs.fmt(p, o[k]))
        op.fid, op.key = fid, p['key']
    elif p['kind'] == 'bool':
        op = r.operator('mixxer.fx_set', text=p['label'], depress=float(o[k]) >= 0.5)
        op.fid, op.key, op.value = fid, p['key'], 0.0 if float(o[k]) >= 0.5 else 1.0
    elif p['kind'] == 'channel':
        r.label(text='Driven by')
        op = r.operator('mixxer.fx_enum_menu', text=str(o[k]) or '-')
        op.fid, op.key = fid, 'ch'
    elif p['kind'] == 'color':
        r.prop(o, '["%s"]' % k, text=p['label'])


def _fx_list(layout, items, kind, show_sel=True):
    for it in items:
        fid = it['id']
        on = it.get('on', True)
        r = layout.row(align=True)
        r.operator('mixxer.fx_bypass', text='', icon='CHECKBOX_HLT' if on else 'CHECKBOX_DEHLT',
                   emboss=False).fid = fid
        sub = r.row(align=True)
        sub.active = on
        sub.operator('mixxer.fx_select', text=fx.title(it, kind), depress=SEL.get('fid') == fid).fid = fid
        r.operator('mixxer.fx_open', text='', icon='WINDOW').fid = fid
        if kind != 'sfx':
            op = r.operator('mixxer.fx_move', text='', icon='TRIA_UP')
            op.fid, op.delta = fid, -1
            op = r.operator('mixxer.fx_move', text='', icon='TRIA_DOWN')
            op.fid, op.delta = fid, 1
        r.operator('mixxer.fx_remove', text='', icon='X').fid = fid
        if show_sel and SEL.get('fid') == fid:
            box = layout.box()
            row = box.row(align=True)
            MT['fid'] = fid
            row.menu('MIXXER_MT_fx_presets', text='Setting: %s' % fx.preset_name(fid), icon='PRESET')
            col = box.column(align=True)
            for p in fx.plist(it, kind):
                if _visible(it, kind, p):
                    draw_param_row(col, fid, p)


def draw_fx_inspector(layout, context, lane):
    """The Inspector's effect sections for the selected track (and the Stereo Out, the SFX track)."""
    from . import tracks
    sc = context.scene
    box = layout.box()
    row = box.row(align=True)
    row.label(text='Audio FX', icon='SOUND')
    if tracks.is_track_lane(lane):
        box.label(text='Audio tracks play as they are (Audio FX: the song\'s tracks, SFX, Stereo Out)',
                  icon='BLANK1')
    else:
        op = row.operator('mixxer.fx_menu', text='Add', icon='ADD')
        op.lane, op.what = lane, 'AUDIO'
        items = fx.chain(lane, 'audio')
        if items:
            _fx_list(box.column(align=True), items, 'audio')
        else:
            box.label(text='No plug-ins: Add, or click a strip\'s Audio FX slot', icon='BLANK1')
        from . import studio
        if fx.has_pieces(studio.strips(sc)):
            if lane == 'drums':
                box.label(text='Drums folder: these work on each drum piece', icon='INFO')
            elif lane in fx.DRUM_PIECE_LANES and fx.chain('drums', 'audio'):
                box.label(text='Then the Drums folder\'s plug-ins', icon='INFO')
    st = fx.STATUS
    if st.get('busy') or st.get('error'):
        r = box.row()
        r.alert = bool(st.get('error')) and not st.get('busy')
        r.label(text=st['text'][:80], icon='TIME' if st.get('busy') else 'ERROR')
    vis = fx.chain(lane, 'visual')
    box2 = layout.box()
    row = box2.row(align=True)
    row.label(text='Visual FX (screen)', icon='NODE_COMPOSITING')
    op = row.operator('mixxer.fx_menu', text='Add', icon='ADD')
    op.lane, op.what = lane, 'VISUAL'
    if vis:
        _fx_list(box2.column(align=True), vis, 'visual')
    else:
        box2.label(text='None: RGB split, zoom punch, strobe, glitch ...', icon='BLANK1')
    layout.prop(sc.mixxer_studio, 'vis_follow', text='Visuals follow what you hear', icon='HIDE_OFF')


def draw_sfx_inspector(layout, context):
    box = layout.box()
    row = box.row(align=True)
    row.label(text='SFX track', icon='SPEAKER')
    op = row.operator('mixxer.fx_menu', text='Add', icon='ADD')
    op.lane, op.what = 'sfx', 'SFX'
    evs = fx.view().get('sfx', [])
    if evs:
        _fx_list(box.column(align=True), evs, 'sfx')
    else:
        box.label(text='Risers, impacts, sub drops ... on the drops', icon='BLANK1')


def draw_master_inspector(layout, context):
    box = layout.box()
    row = box.row(align=True)
    row.label(text='Stereo Out: Audio FX', icon='SOUND')
    op = row.operator('mixxer.fx_menu', text='Add', icon='ADD')
    op.lane, op.what = 'master', 'AUDIO'
    items = fx.chain('master', 'audio')
    if items:
        _fx_list(box.column(align=True), items, 'audio')
    vis = fx.chain('master', 'visual')
    row = box.row(align=True)
    row.label(text='Stereo Out: Visual FX', icon='NODE_COMPOSITING')
    row.menu('MIXXER_MT_vfx_presets', text='', icon='PRESET')
    op = row.operator('mixxer.fx_menu', text='Add', icon='ADD')
    op.lane, op.what = 'master', 'VISUAL'
    if vis:
        _fx_list(box.column(align=True), vis, 'visual')


def draw_effects_panel(layout, context):
    """The Properties tab's Effects panel (outside the Studio): pick a track, its effects, the SFX track."""
    sc = context.scene
    D = av.song_data(sc)
    sts = av._strips(sc)
    if D is None or not sts:
        layout.label(text='Drop a song to add effects', icon='INFO')
        return
    lanes = [ln for ln in D.lanes if ln in sts] + ['master']
    sel = lu.selected_track(sc)
    ln = sel if sel in lanes else lanes[0]
    g = layout.grid_flow(row_major=True, columns=3, even_columns=True, align=True)
    for key in lanes:
        g.operator('mixxer.select_track', text=stem_title(key), depress=(key == ln)).lane = key
    if ln == 'master':
        draw_master_inspector(layout, context)
    else:
        draw_fx_inspector(layout, context, ln)
    draw_sfx_inspector(layout, context)
    r = layout.row(align=True)
    r.operator('mixxer.open_studio', text='Open the Studio (mixer, plug-in windows)', icon='NLA')
    r.operator('mixxer.fx_render', text='', icon='FILE_REFRESH')


CLASSES = [MIXXER_OT_afx_add, MIXXER_OT_vfx_add, MIXXER_OT_sfx_add, MIXXER_OT_fx_remove, MIXXER_OT_fx_bypass,
           MIXXER_OT_fx_move, MIXXER_OT_fx_preset, MIXXER_OT_fx_set, MIXXER_OT_fx_param, MIXXER_OT_fx_color,
           MIXXER_OT_fx_open, MIXXER_OT_fx_select, MIXXER_OT_fx_menu, MIXXER_OT_fx_enum_menu, MIXXER_OT_fx_render,
           MIXXER_MT_afx_add, MIXXER_MT_afx_slot, MIXXER_MT_vfx_add, MIXXER_MT_vfx_layers, MIXXER_MT_vfx_slot, MIXXER_MT_fx_presets,
           MIXXER_MT_fx_enum, MIXXER_MT_fx_channels, MIXXER_MT_fx_param, MIXXER_MT_sfx_add,
           MIXXER_MT_sfx_event] + AFX_CATS + VFX_CATS + SFX_TYPES


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
