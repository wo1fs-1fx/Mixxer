"""Background test of the Lights track's data on a real song (Wraith, 174 BPM), without the lights themselves: light
blocks on light lines from bar line to bar line (New Lights long: 8 bars to start with, or 1 / 2 / 4 / 16), the drum
presets and the templates they use, blocks on one line never overlapping (a block dropped over another trims it, cuts
it in two or replaces it), lines layering (where they overlap all of them play, the higher line's colour on a shared
rig), moving, copying, splitting, a block's length, its pace, trigger, energy, colour and power, removing (a line left
empty goes), the layers panel (groups of lines: open, closed, muted, renamed, lines and groups moved in and out of them,
where a dragged line or block lands, Command-G, S / M / L), the operators, the library's sections (Lights, BPM
Cameras, Cameras: Cameras to start with), the Lights rows under the camera rows, saving and opening the file, and the
cameras left as they were. The favourites file is a test one (MX_FAV_FILE), never yours.

Blender -b --factory-startup --python bl_lighttrack.py -- <src> <analysis_dir> <out_dir>
"""
import json
import os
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
    print('MXLT', *a, flush=True)


def check(name, ok, *info):
    res['checks'][name] = bool(ok)
    log('CHECK', name, 'ok' if ok else 'FAIL', *info)


try:
    import mixxer
    mixxer.register()
    from mixxer import bake, lightlines_ui as LUI, sectioncams as SCM, shotlib, shots_ui, transport
    from mixxer.lights import blocks as LB, build, catalog, presets, song as SG
    from mixxer.viz import groups, layers, scene as stage
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = bpy.context.scene
    sc.mixxer.cache_dir = SHOTCACHE
    info, ctrl, data = bake.bake(sc, AD)
    groups.ensure_all(force=True)
    stage.build_stage('BLOOD', info['fps'])
    layers.apply_look('RIBBONS')
    SCM.sync(sc)
    SCM.fit_subject(sc)
    lt = sc.mixxer_lights
    st = sc.mixxer_shots
    lo, hi = SCM.song_bars(sc)
    log('song bars', lo, hi, 'engine', catalog.engine())

    def spans(line=None):
        return sorted((round(it.b0, 4), round(it.b1, 4)) for it in lt.blocks if line is None or it.line == line)

    def no_overlap():
        for ln in lt.lines:
            s = spans(ln.uid)
            if any(a[1] > b[0] + 1e-6 for a, b in zip(s[:-1], s[1:])):
                return False
        return True

    def playhead(b):
        sc.frame_set(int(round(transport.start_frame(sc) + transport.time_at_bar(sc, b) * transport.fps(sc))))

    # ------------------------------------------------------------------ the library's sections
    sui = bpy.context.window_manager.mixxer_shot_ui
    check('the library opens on Cameras (as before), with Lights and BPM Cameras beside it',
          sui.section == 'CAMERAS' and [k for k, _l, _d in shots_ui.SECTION_ITEMS] == ['LIGHTS', 'BPMCAMS', 'CAMERAS'],
          sui.section)
    sui.section = 'LIGHTS'
    check('Lights: the drum presets first (Drums), nine of them', sui.light_cat == 'DRUMS' and
          [e['id'] for e in shotlib.light_items(sui)] == ['D%d' % k for k in range(1, 10)],
          sui.light_cat, [e['id'] for e in shotlib.light_items(sui)])
    sui.search = 'kick'
    found = [e['id'] for e in shotlib.light_items(sui)]
    check('the search looks in the lights: "kick" finds Kick Pump, Kick Flash, Kick & Snare and the drum kit',
          {'D1', 'D2', 'D4'} <= set(found), found)
    sui.search = ''
    sui.section = 'BPMCAMS'
    check('BPM Cameras: a section of its own (the 35 of the Music Catalogue: bl_bpmcams.py)',
          sui.section == 'BPMCAMS' and len(shotlib.bpm_items(sui)) == 35)
    sui.section = 'CAMERAS'
    groups_ = [k for k, _l, _d in catalog.GROUPS]
    check('the light groups: Drums, Panels, Tubes, Washes, Bulbs, Accents, Build, Extras, Kits, All',
          groups_ == ['DRUMS', 'A', 'B', 'C', 'D', 'E', 'F', 'G', 'K', 'ALL'], groups_)
    # every preset: a reviewed template or kit, a trigger the block knows
    codes = ['L%d' % k for k in range(1, 24)] + ['K1', 'K2', 'K3']
    trig = [k for k, _l, _d in LB.TRIGGER_ITEMS]
    bad = [p for p in presets.PRESETS if p[2] not in codes or presets.fields_for(p[0])['trigger'] not in trig]
    check('the drum presets: each a reviewed template or kit with a trigger (D2 Kick Flash: L1 on the kicks, D3 Snare '
          'Backlight: L3 on the snares)', not bad and presets.fields_for('D2') == {
              'code': 'L1', 'preset': 'D2', 'trigger': 'KICK'} and presets.fields_for('D3')['trigger'] == 'SNARE',
          bad)

    # ------------------------------------------------------------------ the Lights rows
    lr = LUI.rows(sc)
    check('the Lights track: one row under the cameras with no lights yet', lr == [('lights', 'lights')], lr)
    check('New Lights: 8 bars to start with', lt.new_bars == '8' and LB.new_bars(sc) == 8.0, lt.new_bars)

    # ------------------------------------------------------------------ new lights
    u1 = LB.add_here(sc, 16.4, presets.fields_for('D1'))
    it1 = LB.by_uid(sc, u1)[1]
    check('new lights from the bar line under bar position 16.4, 8 bars long, on a line of their own',
          it1 is not None and (it1.b0, it1.b1) == (16.0, 24.0) and len(lt.lines) == 1 and it1.line == lt.lines[0].uid,
          it1 and (it1.b0, it1.b1))
    check('...with Kick Pump\'s template (L10), white, power 1, energy 1, pace Auto, its own trigger',
          it1.code == 'L10' and it1.preset == 'D1' and it1.trigger == 'OWN' and it1.pace == 'AUTO' and
          abs(it1.energy - 1.0) < 1e-6 and abs(it1.power - 1.0) < 1e-6 and
          all(abs(a - b) < 1e-6 for a, b in zip(it1.color, LB.WHITE)), it1.code, it1.preset)
    check('...selected, the Lights track has the focus', LB.selection(sc) == [u1] and sc.get(LB.FOCUS) == 'light',
          LB.selection(sc), sc.get(LB.FOCUS))
    lr = LUI.rows(sc)
    check('the Lights rows: the track and its line', lr == [('lights', 'lights'), ('lightline', lt.lines[0].uid)], lr)
    pc = build.pace_of(sc, it1)
    check('pace Auto: the music\'s pace there (60, 120 or 240)', pc in (60, 120, 240), pc)
    lab = LUI.block_label(sc, it1)
    check('the block\'s label: preset, name, pace', lab.startswith('D1  Kick Pump  ·  Auto '), lab)
    # a second block on its own line
    lt.new_bars = '2'
    u2 = LB.add_here(sc, 20.0, presets.fields_for('D3'))
    it2 = LB.by_uid(sc, u2)[1]
    c0 = [SCM.color_id(ln, i) for i, ln in enumerate(lt.lines)]
    check('New Lights 2 bars: the next lights two bars long, on a new line on top, in another colour',
          (it2.b0, it2.b1) == (20.0, 22.0) and len(lt.lines) == 2 and lt.lines[0].uid == it2.line and
          c0[0] != c0[1], (it2.b0, it2.b1), c0)
    check('lines layer: blocks on different lines may overlap', no_overlap() and it1.b0 < it2.b0 < it1.b1)
    # on a line, over what is there: it trims, cuts in two, replaces
    l1 = it1.line
    u3 = LB.add_block(sc, 18.0, 20.0, presets.fields_for('D5'), line=l1)
    check('lights dropped inside others on one line cut them in two', spans(l1) == [(16.0, 18.0), (18.0, 20.0),
                                                                                    (20.0, 24.0)] and no_overlap(),
          spans(l1))
    u4 = LB.add_block(sc, 17.0, 21.0, presets.fields_for('D6'), line=l1)
    check('...and over a block\'s end: trimmed, the one in the way replaced', spans(l1) == [
        (16.0, 17.0), (17.0, 21.0), (21.0, 24.0)] and LB.by_uid(sc, u3)[1] is None and no_overlap(), spans(l1))
    # move along the bars and onto another line
    LB.move_blocks(sc, [u4], 4.0)
    check('moved 4 bars on: over the block there (trimmed)', (LB.by_uid(sc, u4)[1].b0, LB.by_uid(sc, u4)[1].b1) == (
        21.0, 25.0) and no_overlap(), spans(l1))
    l2 = it2.line
    LB.move_blocks(sc, [u2], 0.0, line=l1)
    check('a block moved onto another line: its old line, left empty, goes', LB.by_uid(sc, u2)[1].line == l1 and
          LB.line_by_uid(sc, l2)[1] is None and len(lt.lines) == 1 and no_overlap(), spans(l1), len(lt.lines))
    # copy
    n0 = len(lt.blocks)
    a4, e4 = LB.by_uid(sc, u4)[1].b0, LB.by_uid(sc, u4)[1].b1
    cps = LB.copy_blocks(sc, [u4], 8.0)
    cp = LB.by_uid(sc, cps[0])[1] if cps else None
    check('Option-drag: a copy 8 bars on with the same settings', cp is not None and len(lt.blocks) == n0 + 1 and
          (cp.b0, cp.b1) == (a4 + 8.0, e4 + 8.0) and cp.preset == 'D6' and cp.code == 'L13', cp and (cp.b0, cp.b1),
          (a4, e4))
    # split, length
    c0, c1 = cp.b0, cp.b1
    u5 = LB.split_block(sc, cps[0], c0 + 1.0)
    a5, b5 = LB.by_uid(sc, cps[0])[1], LB.by_uid(sc, u5)[1]
    check('split a bar in: two blocks with the same settings', b5 is not None and (a5.b0, a5.b1, b5.b0, b5.b1) == (
        c0, c0 + 1.0, c0 + 1.0, c1) and b5.preset == a5.preset, a5 and (a5.b0, a5.b1))
    LB.set_length(sc, [u5], 1.0)
    check('Length 1 Bar: one bar from where it starts', (LB.by_uid(sc, u5)[1].b0, LB.by_uid(sc, u5)[1].b1) == (
        c0 + 1.0, c0 + 2.0))
    # settings (a grid template: its trigger shows)
    LB.set_fields(sc, [u5], {'code': 'L1', 'preset': '', 'pace': '240', 'trigger': 'SNARE', 'energy': 1.5,
                             'power': 2.0, 'color': (1.0, 0.2, 0.1)})
    i5 = LB.by_uid(sc, u5)[1]
    check('Ring Flash at pace 240, on the snare, energy 1.5, power 2, a red', i5.pace == '240' and
          i5.trigger == 'SNARE' and abs(i5.energy - 1.5) < 1e-6 and abs(i5.power - 2.0) < 1e-6 and
          abs(i5.color[1] - 0.2) < 1e-6 and build.pace_of(sc, i5) == 240 and 'on Snare' in LUI.block_label(sc, i5),
          LUI.block_label(sc, i5))
    LB.set_fields(sc, [u5], {'code': 'L13'})
    check('...a stem template (Bulb Sparkle) shows no trigger: it listens to its own stem (the hats)',
          'on Snare' not in LUI.block_label(sc, i5) and not build.takes_trigger('L13'), LUI.block_label(sc, i5))
    LB.set_fields(sc, [u5], {'code': 'L1'})
    note = build.missing_note(sc, i5)
    log('missing note (snare trigger):', repr(note), 'has snare', SG.has(sc, 'snare'), 'kick', SG.has(sc, 'kick'),
        'vocals', SG.has(sc, 'vocals'), 'guitar', SG.has(sc, 'guitar'))
    check('the Inspector\'s note says when the song lacks the stem (else nothing)',
          (note == '') == SG.has(sc, 'snare'), note)

    # ------------------------------------------------------------------ the operators
    playhead(40.5)
    n0, nl0 = len(lt.blocks), len(lt.lines)
    r = bpy.ops.mixxer.light_add(lid='D9')
    new = max(lt.blocks, key=lambda x: x.uid)
    check('+ at the playhead (bar 41.5): lights from bar 41 on a line of their own (the drum kit, K1)',
          r == {'FINISHED'} and len(lt.blocks) == n0 + 1 and len(lt.lines) == nl0 + 1 and new.code == 'K1' and
          (new.b0, new.b1) == (40.0, 42.0), r, new.code, (new.b0, new.b1))
    r = bpy.ops.mixxer.light_set(uid=new.uid, pace='60')
    check('a pace from the menu', r == {'FINISHED'} and new.pace == '60')
    r = bpy.ops.mixxer.light_set(uid=new.uid, lid='D2')
    check('another preset from the menu: Kick Flash (L1 on the kicks)', new.code == 'L1' and new.preset == 'D2' and
          new.trigger == 'KICK' and new.pace == '60', new.code, new.trigger)
    r = bpy.ops.mixxer.light_length(uid=new.uid, bars=4.0)
    check('Length 4 Bars from the menu', (new.b0, new.b1) == (40.0, 44.0), (new.b0, new.b1))
    playhead(42.0)
    r = bpy.ops.mixxer.light_split(uid=new.uid)
    check('Split at the playhead (bar 43)', r == {'FINISHED'} and (new.b0, new.b1) == (40.0, 42.0) and
          LB.selected(sc)[1].b0 == 42.0, (new.b0, new.b1))
    ln = LB.line_by_uid(sc, new.line)[1]
    r = bpy.ops.mixxer.light_line(action='MUTE', line=ln.uid)
    check('a line muted from its menu', ln.mute)
    r = bpy.ops.mixxer.light_line(action='MUTE', line=ln.uid)
    n0, nl0 = len(lt.blocks), len(lt.lines)
    r = bpy.ops.mixxer.light_line(action='DELETE', line=ln.uid)
    check('a line deleted with its lights', len(lt.lines) == nl0 - 1 and len(lt.blocks) == n0 - 2,
          len(lt.lines), len(lt.blocks))
    r = bpy.ops.mixxer.light_remove(uid=u5)
    check('Remove: the block goes', LB.by_uid(sc, u5)[1] is None)
    r = bpy.ops.mixxer.light_add(lid='L7', bar=60.0)
    nb = max(lt.blocks, key=lambda x: x.uid)
    check('a template from the library (L7): its own trigger, no preset', nb.code == 'L7' and nb.preset == '' and
          nb.trigger == 'OWN' and nb.b0 == 60.0, nb.code)
    # the hints read the length of new lights
    lt.new_bars = '16'
    tip = LUI.HINTS['lt_add_here'](sc)
    check('the hints say how long new lights are (16 bars)', tip.startswith('16 bars'), tip)
    lt.new_bars = '8'

    # ------------------------------------------------------------------ layers and groups: the layers panel
    from mixxer.lights import rigs as RG
    RED, BLUE = (1.0, 0.2, 0.1), (0.2, 0.4, 1.0)
    LB.set_selection(sc, [], -1)
    LB.set_line_selection(sc, [])

    def grp(u):                                    # (fresh lookups: an item of a collection can move when it changes)
        return LB.group_by_uid(sc, u)[1]

    def line(u):
        return LB.line_by_uid(sc, u)[1]

    def now():
        return [ln.uid for ln in lt.lines]

    build.HOLD['on'] = True                        # (many edits: key the lights once afterwards)
    ua, ub, uc = (LB.add_here(sc, 44.0, LUI._fields_for('L1')) for _k in range(3))
    LB.set_fields(sc, [ua, ub, uc], {'pace': '120'})
    LB.set_fields(sc, [ua], {'color': RED})
    LB.set_fields(sc, [uc], {'color': BLUE})
    build.HOLD['on'] = False
    build.apply(sc)
    la, lb2, lc2 = (LB.by_uid(sc, u)[1].line for u in (ua, ub, uc))
    order = now()
    check('Ring Flash three times on bars 45-52: three lines, the newest on top', order[:3] == [lc2, lb2, la] and
          all((LB.by_uid(sc, u)[1].b0, LB.by_uid(sc, u)[1].b1) == (44.0, 52.0) for u in (ua, ub, uc)), order[:4])
    hb = build.hits_by_block(sc)
    check('the lines are layers: where they overlap, all of them play (each one keyed, with its hits)',
          all(hb.get(u) for u in (ua, ub, uc)), {u: len(hb.get(u) or []) for u in (ua, ub, uc)})
    f0, f1 = SG.block_span(sc, 44.0, 52.0)
    fm = transport.start_frame(sc) + (f0 + f1) // 2

    def ring_col():
        out = []
        for o in RG.lights_of('RING')[:1]:
            fcs = bake._fcurves(o.data)
            c = [fcs.find('color', index=k) for k in range(3)]
            out = [round(float(x.evaluate(float(fm))), 3) if x is not None else -1.0 for x in c]
        return tuple(out)
    check('two lines on one rig: the higher line\'s colour (the blue on top)', ring_col() == tuple(
        round(x, 3) for x in BLUE), ring_col())
    LB.move_line(sc, lc2, len(lt.lines) - 1)
    check('...the blue line moved to the bottom: the next line\'s colour (white)', now()[-1] ==
          lc2 and ring_col() == tuple(round(x, 3) for x in LB.WHITE), ring_col())
    LB.move_line(sc, lc2, 0)
    check('...and back on top: blue again', lt.lines[0].uid == lc2 and ring_col() == tuple(round(x, 3) for x in BLUE),
          ring_col())
    # a group (Command-G): its lines together where the first one was, in their order
    gid = LB.group_of_lines(sc, [la, lb2], 'Drums')
    g = grp(gid)
    order = now()
    rws = LUI.rows(sc)
    ig = rws.index(('lightgroup', gid)) if ('lightgroup', gid) in rws else -1
    check('two lines grouped: a group row (open) with its lines under it, in their order', g is not None and
          g.name == 'Drums' and g.open and order[:3] == [lc2, lb2, la] and ig > 0 and
          rws[ig + 1:ig + 3] == [('lightline', lb2), ('lightline', la)], order[:3], rws[:6])
    grp(gid).open = False
    rws = LUI.rows(sc)
    check('closed: one row for the group, its lines inside it', ('lightgroup', gid) in rws and
          ('lightline', la) not in rws and ('lightline', lb2) not in rws and ('lightline', lc2) in rws, rws[:5])
    h_closed = LUI.row_height(sc, 'lightgroup', gid, 60.0, 1.0)
    grp(gid).open = True
    h_open = LUI.row_height(sc, 'lightgroup', gid, 60.0, 1.0)
    h_line = LUI.row_height(sc, 'lightline', la, 60.0, 1.0)
    check('...a closed group\'s row: a thin row a line (taller than the open group\'s header, at most three lines)',
          h_open < h_closed <= 3 * h_line, h_open, h_closed, h_line)
    grp(gid).mute = True                           # (its update keys the lights again: at once in the background)
    hb = build.hits_by_block(sc)
    check('M on the group: its lines\' lights are left out, the line outside it still plays',
          {la, lb2} <= LB.muted_lines(sc) and not hb.get(ua) and not hb.get(ub) and bool(hb.get(uc)) and
          LB.line_muted(sc, line(la)), sorted(LB.muted_lines(sc)))
    grp(gid).mute = False
    hb = build.hits_by_block(sc)
    check('...unmuted: all three play again', all(hb.get(u) for u in (ua, ub, uc)))
    # moving lines: into a group by where they go, out of it, a whole group
    others = [ln.uid for ln in lt.lines if ln.uid != lc2]
    LB.move_line(sc, lc2, others.index(la))
    check('a line moved between a group\'s lines: in the group', line(lc2).group == gid and
          now()[:3] == [lb2, lc2, la], now()[:3])
    LB.move_line(sc, la, len(lt.lines) - 1)
    check('...a line moved to the bottom: out of its group', line(la).group == 0 and now()[-1] == la and
          len(LB.group_lines(sc, gid)) == 2)
    LB.set_line_group(sc, la, gid)
    check('Move to Group: in the group again, at its end', line(la).group == gid and now()[:3] == [lb2, lc2, la],
          now()[:3])
    n_other = len([ln for ln in lt.lines if ln.group != gid])
    LB.move_group(sc, gid, n_other)
    check('a group moved to the bottom: its lines with it, in their order', now()[-3:] == [lb2, lc2, la], now())
    LB.move_group(sc, gid, 0)
    check('...and to the top', now()[:3] == [lb2, lc2, la], now()[:4])
    LB.set_line_group(sc, lc2, 0)
    check('Out of Its Group: the line just under the group', line(lc2).group == 0 and now()[:3] == [lb2, la, lc2],
          now()[:3])
    # a second group: a group moved into it goes past its end
    ud = LB.add_here(sc, 56.0, LUI._fields_for('L3'))
    ue = LB.add_here(sc, 56.0, LUI._fields_for('L4'))
    ld, le = LB.by_uid(sc, ud)[1].line, LB.by_uid(sc, ue)[1].line
    gid2 = LB.group_of_lines(sc, [ld, le])
    check('another group: named Group, the lines together at the top', grp(gid2) is not None and
          grp(gid2).name.startswith('Group') and now()[:2] == [le, ld], now()[:5])
    LB.move_group(sc, gid, 1)                       # (1: between the other group's lines)
    order = now()
    check('a group dropped inside another: past its end (groups never mix)', order[:4] == [le, ld, lb2, la], order[:5])
    LB.ungroup(sc, gid2)
    check('Ungroup: the group goes, its lines stay where they are', grp(gid2) is None and now()[:2] == [le, ld] and
          line(le).group == 0)
    # where a line (or group) dragged to a height lands, where a dragged block lands
    geo, y = [], 2000.0
    for kind, key in [('cams', 'cams')] + LUI.rows(sc):
        geo.append((y - 40.0, y, kind, key))
        y -= 40.0

    def at(kind, key, f=0.5):
        r = next(r_ for r_ in geo if r_[2] == kind and r_[3] == key)
        return r[0] + f * (r[1] - r[0])
    others = [ln.uid for ln in lt.lines if ln.uid != lc2]
    r1 = LUI._insert_at(geo, at('lightline', la, 0.75), sc, moving=lc2)
    r2 = LUI._insert_at(geo, at('lightgroup', gid, 0.25), sc, moving=lc2)
    r3 = LUI._insert_at(geo, at('lights', 'lights'), sc, moving=lc2)
    r4 = LUI._insert_at(geo, min(r_[0] for r_ in geo) - 10.0, sc, moving=lc2)
    r5 = LUI._insert_at(geo, at('lightline', la), sc, group=gid)
    check('a line dragged over the top half of a grouped line: before it, in its group; under an open group\'s '
          'header: at the group\'s top, in it; over the Lights track: the top; under the tracks: the bottom; a '
          'group over its own lines: nowhere', r1 and r1[:2] == (others.index(la), gid) and r2 and
          r2[:2] == (others.index(lb2), gid) and r3 and r3[:2] == (0, 0) and r4 and r4[:2] == (len(others), 0) and
          r5 is None, r1, r2, r3, r4, r5)
    t1 = LUI._drop_line(geo, at('lights', 'lights'), la, sc)
    t2 = LUI._drop_line(geo, at('lightgroup', gid), lc2, sc)
    t3 = LUI._drop_line(geo, at('lightline', lc2), la, sc)
    grp(gid).open = False
    geo_c, y = [], 2000.0
    for kind, key in [('cams', 'cams')] + LUI.rows(sc):
        geo_c.append((y - 40.0, y, kind, key))
        y -= 40.0
    yc = next((r_[0] + r_[1]) / 2 for r_ in geo_c if r_[2] == 'lightgroup' and r_[3] == gid)
    t4 = LUI._drop_line(geo_c, yc, la, sc)
    t5 = LUI._drop_line(geo_c, yc, lc2, sc)
    grp(gid).open = True
    check('a block dragged onto the Lights track: a new line on top; onto a group: a new line in it; onto a line: '
          'that line; within its own closed group: its own line', t1 == 'NEW' and t2 == ('G', gid) and t3 == lc2 and
          t4 == la and t5 == ('G', gid), t1, t2, t3, t4, t5)
    nl = LUI._target_line(sc, ('G', gid))
    LB.move_blocks(sc, [uc], 0.0, line=nl)
    gl = [ln.uid for ln in LB.group_lines(sc, gid)]
    check('...dropped onto the group: on a new line at the top of it (the line it left, empty, goes)',
          LB.by_uid(sc, uc)[1].line == nl and gl[:1] == [nl] and line(lc2) is None, gl)
    # the operators: Command-G, the group's menu, a line's
    LB.set_selection(sc, [], -1)
    LB.set_line_selection(sc, [ld, le])
    ng0 = len(lt.groups)
    r = bpy.ops.mixxer.light_group_lines()
    g3 = max(x.uid for x in lt.groups) if len(lt.groups) else 0
    check('Command-G: the selected line headers grouped', r == {'FINISHED'} and len(lt.groups) == ng0 + 1 and
          {ln.uid for ln in LB.group_lines(sc, g3)} == {ld, le}, r, len(lt.groups))
    LB.set_line_selection(sc, [])
    LB.select(sc, ud)
    r = bpy.ops.mixxer.light_group_lines()
    check('...no line headers selected: the selected lights\' lines (a group of its own: out of the other)',
          r == {'FINISHED'} and line(ld).group not in (0, g3) and line(le).group == g3, r)
    bpy.ops.mixxer.light_group(action='UNGROUP', group=line(ld).group)
    bpy.ops.mixxer.light_group(action='UNGROUP', group=g3)
    check('Ungroup from the menu', line(ld).group == 0 and line(le).group == 0 and
          [x.uid for x in lt.groups] == [gid], [x.uid for x in lt.groups])
    bpy.ops.mixxer.light_group(action='TOGGLE', group=gid)
    check('the group\'s menu: Close', not grp(gid).open)
    bpy.ops.mixxer.light_group(action='NEW_LINE', group=gid)
    gl = [ln.uid for ln in LB.group_lines(sc, gid)]
    check('...New Line in It: an empty line at the group\'s top, the group open, the line selected',
          grp(gid).open and len(gl) == 4 and not LB.line_blocks(sc, gl[0]) and LB.line_selection(sc) == [gl[0]], gl)
    bpy.ops.mixxer.light_group(action='RENAME', group=gid, name='Kit')
    bpy.ops.mixxer.light_group(action='SELECT', group=gid)
    check('...Rename, Select Its Lights', grp(gid).name == 'Kit' and set(LB.selection(sc)) == {ua, ub, uc},
          grp(gid).name, LB.selection(sc))
    bpy.ops.mixxer.light_group(action='MUTE', group=gid)
    hb = build.hits_by_block(sc)
    check('...Mute: its lights left out', grp(gid).mute and not any(hb.get(u) for u in (ua, ub, uc)))
    bpy.ops.mixxer.light_group(action='MUTE', group=gid)
    bpy.ops.mixxer.light_line(action='UNGROUP', line=la)
    check('a line\'s menu: Out of Its Group', line(la).group == 0)
    bpy.ops.mixxer.light_line_to_group(line=la, group=gid)
    check('...Move to Group', line(la).group == gid)
    i0 = LB.line_by_uid(sc, la)[0]
    bpy.ops.mixxer.light_line(action='UP', line=la)
    check('...Move Up (inside its group)', LB.line_by_uid(sc, la)[0] == i0 - 1 and line(la).group == gid, i0,
          LB.line_by_uid(sc, la)[0])
    nl0 = len(lt.lines)
    bpy.ops.mixxer.light_line(action='NEW')
    check('the Lights track\'s menu: New Light Line (empty, on top, selected)', len(lt.lines) == nl0 + 1 and
          not LB.line_blocks(sc, lt.lines[0].uid) and LB.line_selection(sc) == [lt.lines[0].uid] and
          lt.lines[0].group == 0)
    # the light tracks' size: S / M / L
    hs = {}
    for k in ('S', 'M', 'L'):
        bpy.ops.mixxer.light_lane(size=k)
        hs[k] = (LUI.row_height(sc, 'lights', 'lights', 60.0, 1.0), LUI.row_height(sc, 'lightline', la, 60.0, 1.0))
    bpy.ops.mixxer.light_lane()
    check('S / M / L: the light tracks small, medium, large (the button steps round: L -> S)',
          hs['S'][1] < hs['M'][1] < hs['L'][1] and hs['S'][0] < hs['M'][0] < hs['L'][0] and lt.lane_size == 'S', hs,
          lt.lane_size)
    lt.lane_size = 'M'
    # a group deleted with its lights
    gd = LB.group_of_lines(sc, [ld, le], 'Spare')
    n0 = len(lt.blocks)
    bpy.ops.mixxer.light_group(action='DELETE', group=gd)
    check('a group deleted from its menu: its lines and their lights go', grp(gd) is None and
          LB.by_uid(sc, ud)[1] is None and LB.by_uid(sc, ue)[1] is None and len(lt.blocks) == n0 - 2 and
          line(ld) is None, len(lt.blocks))
    grp(gid).open = False                           # (saved closed)

    # ------------------------------------------------------------------ the cameras: as they were
    cams0 = (len(st.blocks), len(st.lines))
    SCM.add_here(sc, 4.0, code='M240-37')
    lsnap0 = [(it.uid, it.b0, it.b1, it.line) for it in lt.blocks]
    SCM.apply(sc, wait=True)
    check('a camera added beside the lights: on the camera lines, the lights untouched', len(st.blocks) == cams0[0] + 1
          and len(st.lines) == cams0[1] + 1 and lsnap0 == [(it.uid, it.b0, it.b1, it.line) for it in lt.blocks],
          len(st.blocks), len(lt.blocks))
    check('the blocks\' lights are made and keyed (MX_Lights), their hits kept for the track',
          RG.collection() is not None and any(o.type == 'LIGHT' for o in RG.objects()) and
          all(build.hits_by_block(sc).get(it.uid) is not None for it in lt.blocks if it.line not in
              LB.muted_lines(sc)), len(RG.objects()), sorted(build.hits_by_block(sc)))

    # ------------------------------------------------------------------ save and open again
    snap = [(it.uid, it.b0, it.b1, it.line, it.code, it.preset, it.pace, it.trigger) for it in lt.blocks]
    lsnap = [(ln.uid, ln.name, ln.color_id, ln.group, ln.mute) for ln in lt.lines]
    gsnap = [(x.uid, x.name, x.open, x.mute) for x in lt.groups]
    p = os.path.join(OUT, 'lighttrack.blend')
    bpy.ops.wm.save_as_mainfile(filepath=p, copy=True)
    bpy.ops.wm.open_mainfile(filepath=p)
    sc = bpy.context.scene
    lt = sc.mixxer_lights
    snap2 = [(it.uid, it.b0, it.b1, it.line, it.code, it.preset, it.pace, it.trigger) for it in lt.blocks]
    lsnap2 = [(ln.uid, ln.name, ln.color_id, ln.group, ln.mute) for ln in lt.lines]
    gsnap2 = [(x.uid, x.name, x.open, x.mute) for x in lt.groups]
    check('saved and opened again: every light block, line and group as it was (the group closed)',
          snap == snap2 and lsnap == lsnap2 and gsnap == gsnap2 and gsnap and not gsnap[0][2], len(snap2),
          len(lsnap2), gsnap2)
    # clear
    r = bpy.ops.mixxer.lights_clear()
    check('Remove All Lights: no blocks, no lines, no groups', r == {'FINISHED'} and not len(lt.blocks) and
          not len(lt.lines) and not len(lt.groups))
except Exception:
    res['errors'].append(traceback.format_exc())
    log('ERROR', traceback.format_exc())

n_ok = sum(1 for v in res['checks'].values() if v)
log('RESULT pass %d fail %d errors %d' % (n_ok, len(res['checks']) - n_ok, len(res['errors'])))
with open(os.path.join(OUT, 'results.json'), 'w') as f:
    json.dump(res, f, indent=1)
