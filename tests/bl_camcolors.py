"""Background test of v18's camera lines on a real song (Wraith, 174 BPM): New Cameras (how long a new camera is: 1 bar
by default, 2 / 4 / 8 bars), a camera's Length (right-click: 1, 2, 4, 8, 16 bars from where it starts), and the lines'
colours (a new line gets a colour of its own, never its neighbours', blue, green, orange, pink ... in turn; a line
keeps its colour when lines come, go or move; a line from before colours keeps the colour it showed by its place; Auto
Shots' lines all differ from their neighbours; a camera wears its line's colour). The favourites file is a test one
(MX_FAV_FILE), never yours.

Blender -b --factory-startup --python bl_camcolors.py -- <src> <analysis_dir> <out_dir>
"""
import json
import os
import random
import shutil
import sys
import traceback

argv = sys.argv[sys.argv.index('--') + 1:]
SRC, AD0, OUT = argv[0], argv[1], argv[2]
os.makedirs(OUT, exist_ok=True)
FAV = os.path.join(OUT, 'favourite_shots.json')
if os.path.exists(FAV):
    os.remove(FAV)
os.environ['MX_FAV_FILE'] = FAV                 # (never the user's own favourites)
sys.path.insert(0, SRC)
import bpy  # noqa: E402

AD = os.path.join(OUT, 'cache')
if os.path.exists(AD):
    shutil.rmtree(AD)
shutil.copytree(AD0, AD, ignore=shutil.ignore_patterns('fx', '_tmp', 'Audio Files', '_camstrip'))
SHOTCACHE = os.path.join(OUT, 'shotcache')
res = {'errors': [], 'checks': {}}


def log(*a):
    print('MXCOL', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, camlines_ui as CL, sectioncams as SCM, shotlib
    from mixxer.viz import groups, layers, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    sc.mixxer.cache_dir = SHOTCACHE
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    layers.apply_look('RIBBONS')
    st = sc.mixxer_shots
    SCM.sync(sc)
    SCM.fit_subject(sc)
    lo, hi = SCM.song_bars(sc)
    log('song bars', lo, hi)

    def colors():
        return [SCM.color_id(ln, i) for i, ln in enumerate(st.lines)]

    def by_line():
        return {ln.uid: SCM.color_id(ln, i) for i, ln in enumerate(st.lines)}

    def neighbours_differ():
        c = colors()
        return all(a != b for a, b in zip(c[:-1], c[1:]))

    def clear():
        st.blocks.clear()
        st.lines.clear()
        st.groups.clear()

    # ------------------------------------------------------------------ New Cameras: how long a new camera is
    check('New Cameras: 1 bar to start with', st.new_bars == '1' and SCM.new_bars(sc) == 1.0 and
          SCM.new_bars_text(sc) == 'one-bar', st.new_bars)
    B, e, _c = SCM.add_range(sc, 16.3)
    check('a new camera at bar 17.3: bar 17 (from its bar line to the next)', (B, e) == (16.0, 17.0), (B, e))
    st.new_bars = '8'
    B, e, _c = SCM.add_range(sc, 16.3)
    check('New Cameras 8 bars: bars 17-24', (B, e) == (16.0, 24.0) and SCM.new_bars_text(sc) == '8-bar' and
          SCM.new_bars_text(sc, adj=False) == '8 bars', (B, e))
    u = SCM.add_here(sc, 16.3, code='M240-37')
    it = SCM.by_uid(sc, u)[1]
    check('a shot dropped in (or +) with New Cameras 8 bars: an 8-bar camera on a line of its own',
          it is not None and (it.b0, it.b1) == (16.0, 24.0), it and (it.b0, it.b1))
    ln_u = it.line
    u2 = SCM.add_here(sc, 30.0, code='M120-19', line=ln_u)
    B, e, _c = SCM.add_range(sc, 26.0, line=ln_u)
    check('... on a line, it stops where the line\'s next camera starts (bars 27-30, not 27-34)',
          (B, e) == (26.0, 30.0), (B, e))
    tip = CL.HINTS['cam_gap_add'](sc)
    tip2 = shotlib.HINTS['lib_tile'](sc)
    check('the hints say how long a new camera is ("An 8-bar camera")', tip.startswith('An 8-bar camera') and
          'an 8-bar camera' in tip2, tip, tip2)
    st.new_bars = '2'
    B, e, _c = SCM.add_range(sc, lo)
    check('New Cameras 2 bars at the song\'s first moment: to the second bar line', abs(B - lo) < 1e-6 and
          abs(e - (int(lo // 1) + 2)) < 1e-6, (B, e))
    st.new_bars = '1'

    # ------------------------------------------------------------------ Length: right-click a camera
    clear()
    u = SCM.add_here(sc, 16.0, b1=112.0, code='M120-16')           # (the long camera an older build dropped)
    it = SCM.by_uid(sc, u)[1]
    check('a long camera (bars 17-112)', it is not None and (it.b0, it.b1) == (16.0, 112.0))
    n = SCM.set_length(sc, [u], 1)
    it = SCM.by_uid(sc, u)[1]
    check('Length: 1 bar makes it bar 17 (from where it starts)', n == 1 and (it.b0, it.b1) == (16.0, 17.0),
          (it.b0, it.b1))
    ua = SCM.add_here(sc, 40.0, code='M120-18')
    ub = SCM.add_here(sc, 60.0, code='M240-3')
    n = SCM.set_length(sc, [ua, ub], 4)
    its = [SCM.by_uid(sc, x)[1] for x in (ua, ub)]
    check('Length on two selected cameras: both 4 bars', n == 2 and [(i.b0, i.b1) for i in its] ==
          [(40.0, 44.0), (60.0, 64.0)], [(i.b0, i.b1) for i in its])
    uc = SCM.add_here(sc, hi - 2.0, code='M240-4')
    n = SCM.set_length(sc, [uc], 8)
    itc = SCM.by_uid(sc, uc)[1]
    check('Length near the song\'s end: it stops at the end', itc is not None and abs(itc.b1 - hi) < 1e-4,
          itc and (itc.b0, itc.b1), hi)
    same = SCM.set_length(sc, [ua], 4)
    check('Length it already has: nothing changes', same == 0)
    # the operator (as the right-click menu calls it), on the selected cameras
    SCM.set_selection(sc, [ua, ub], ua)
    bpy.ops.mixxer.cam_length(uid=ua, bars=2.0)
    its = [SCM.by_uid(sc, x)[1] for x in (ua, ub)]
    check('mixxer.cam_length (right-click > Length > 2 Bars) on a selected camera: every selected one',
          [(i.b0, i.b1) for i in its] == [(40.0, 42.0), (60.0, 62.0)], [(i.b0, i.b1) for i in its])

    # ------------------------------------------------------------------ the lines' colours
    clear()
    for k in range(4):                                              # four shots dropped on the Cameras track
        SCM.add_here(sc, 8.0 * k, code='M240-37', at=0)
    c = colors()
    check('four new lines on top: blue, green, orange, pink (top to bottom: the newest first)', c == [3, 2, 1, 0], c)
    SCM.add_here(sc, 40.0, code='M120-19', at=len(st.lines))
    c = colors()
    check('a line dropped at the bottom: the next colour (olive), not the one above it', c[-1] == 4 and
          neighbours_differ(), c)
    before = by_line()
    u_top = next(it.uid for it in st.blocks if it.line == st.lines[0].uid)
    SCM.remove_blocks(sc, [u_top])
    after = by_line()
    check('a line goes: every other line keeps its colour', all(after[k] == before[k] for k in after) and
          len(after) == len(before) - 1, before, after)
    mv = st.lines[0].uid
    before = by_line()
    SCM.move_line(sc, mv, len(st.lines) - 1)
    after = by_line()
    check('a line moved: it and the others keep their colours', after == before, before, after)
    rng = random.Random(7)
    ok = True
    for k in range(30):                                             # new lines anywhere: never a neighbour's colour
        at = rng.randint(0, len(st.lines))
        u = SCM.add_here(sc, float(rng.randint(0, int(hi) - 2)), code='M240-3', at=at)
        it = SCM.by_uid(sc, u)[1]
        i = next(j for j, ln in enumerate(st.lines) if ln.uid == it.line)
        me = colors()[i]
        near = [colors()[j] for j in (i - 1, i + 1) if 0 <= j < len(st.lines)]
        ok = ok and me not in near
    use = [colors().count(k) for k in range(len(SCM.LINE_COLORS))]
    check('30 lines dropped anywhere: none wears the colour of a line next to it, the colours used evenly',
          ok and max(use) - min(use) <= 3, use)

    # ------------------------------------------------------------------ a file from before line colours
    for ln in st.lines:
        ln.color_id = -1
    shown = colors()
    check('lines from before colours: by their place, as before (blue, green, orange ...)',
          shown == [i % len(SCM.LINE_COLORS) for i in range(len(st.lines))], shown[:10])
    SCM.sync(sc)
    check('... opened (sync): each keeps the colour it showed, for good',
          [ln.color_id for ln in st.lines] == shown, [ln.color_id for ln in st.lines][:10])
    before = by_line()
    SCM.remove_blocks(sc, [it.uid for it in st.blocks if it.line == st.lines[0].uid])
    after = by_line()
    check('... and when its top line goes, the others keep theirs (no shifting)',
          all(after[k] == before[k] for k in after), list(after.values())[:10])

    # ------------------------------------------------------------------ Auto Shots
    clear()
    SCM.add_here(sc, 20.0, code='M240-37')                          # your own camera, then Auto Shots under it
    SCM.auto_fill(sc, overwrite=True, wait=True)
    c = colors()
    check('Auto Shots: every line a colour of its own next to its neighbours (%d lines)' % len(c),
          len(c) > 8 and neighbours_differ(), c)

    # ------------------------------------------------------------------ a camera wears its line's colour
    class _CC:
        pass
    cc = _CC()
    cc.lcol = {ln.uid: SCM.LINE_COLORS[SCM.color_id(ln, i)] for i, ln in enumerate(st.lines)}
    it = st.blocks[0]
    rgb = SCM.LINE_COLORS[SCM.color_id(*reversed(SCM.line_by_uid(sc, it.line)))]
    body = CL.clip_color(cc, it)
    bar = CL.clip_color(cc, it, CL.BAR_K, 1.0)
    check('a camera\'s body and name bar: its line\'s colour (darker, so its name reads in white)',
          all(abs(body[k] - rgb[k] * CL.FILL_K) < 1e-6 for k in range(3)) and
          all(abs(bar[k] - rgb[k] * CL.BAR_K) < 1e-6 for k in range(3)), body, rgb)
    check('a line\'s colour as the Studio shows it (line_rgb)', SCM.line_rgb(sc, it.line) == rgb)
    SCM.apply(sc, wait=True)
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())

n_ok = sum(1 for v in res['checks'].values() if v)
log('RESULT pass %d fail %d errors %d' % (n_ok, len(res['checks']) - n_ok, len(res['errors'])))
with open(os.path.join(OUT, 'results.json'), 'w') as f:
    json.dump(res, f, indent=1)
