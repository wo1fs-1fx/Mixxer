"""Tempo, time signature, click and display controls (the Track panel and the Studio share them): Steady /
Follow / Tempo Map, the tempo map's segments (start bar, BPM, time signature: edit, x2, /2, delete, split), Beat
This!'s cross-check (which stem it used, how well it agrees, a warning when it moved the bar lines), Import Tempo
Map (MIDI) with its offset nudge."""
import bpy

from . import paths, transport

METERS = [(2, '2/4'), (3, '3/4'), (4, '4/4'), (5, '5/4'), (6, '6/8'), (7, '7/8')]
SEG_SIGS = [(2, 4), (3, 4), (4, 4), (5, 4), (6, 4), (7, 4), (5, 8), (6, 8), (7, 8), (9, 8), (11, 8), (12, 8)]


def _song(scene):
    return transport.song(scene)


def readout(scene):
    """Lines for the Track panel's mini LCD, following the display settings."""
    info = _song(scene)
    b, k = info.get('beats', {}), info.get('key', {})
    tx = scene.mixxer_tx
    bar, beat, div, tick = transport.position(scene)
    t = transport.now_seconds(scene)
    pos = '%d . %d' % (bar, beat) + ((' . %d . %03d' % (div, tick)) if tx.show_division else '')
    tm = transport.fmt_time(t, tx.show_frames, transport.fps(scene))
    tempo = transport.fmt_bpm(scene) + ' BPM'
    if b.get('mode') != 'STEADY':
        tempo += ' (%.0f-%.0f)' % (b.get('bpm_min', 0), b.get('bpm_max', 0))
    key = ('%s%s' % ('~' if k.get('confidence', 1.0) < 0.05 else '', k.get('name', '?')) +
           ('  %s' % k.get('camelot', '') if tx.show_camelot else ''))
    sig = transport.signature(scene)
    mode = tx.lcd_mode
    if mode == 'TIME':
        return [(tm, 'TIME'), ('%s  ·  %s' % (tempo, sig), 'SORTTIME')]
    if mode == 'BEATS_TIME':
        return [('%s     %s' % (pos, tm), 'TIME'), ('%s  ·  %s  ·  %s' % (tempo, sig, key), 'SORTTIME')]
    if mode == 'CUSTOM':
        sec = transport.section_at(scene, t)
        ld = info.get('loudness', {})
        return [('%s     %s' % (pos, tm), 'TIME'), ('%s  ·  %s  ·  %s' % (tempo, sig, key), 'SORTTIME'),
                ('%s  ·  %.1f LUFS  ·  %s' % ((sec['label'] if sec else '-'), ld.get('integrated', 0.0),
                                              transport.fmt_time(info.get('duration', 0.0))), 'SEQ_STRIP_META')]
    return [(pos, 'TIME'), ('%s  ·  %s  ·  %s' % (tempo, sig, key), 'SORTTIME')]


def draw_tempo(layout, context):
    sc = context.scene
    info = _song(sc)
    b = info.get('beats') or {}
    if not b:
        layout.label(text='Drop a song first', icon='INFO')
        return
    tx = sc.mixxer_tx
    bpm = float(b.get('bpm', 0.0) or 0.0)
    exact = b.get('forced_bpm')
    # with a tempo map the tempo buttons change the part under the playhead (like the Studio's LCD); Steady
    # flattens the whole song to one tempo
    tm = b.get('tempo_map') or []
    seg_i = None
    if b.get('mode') == 'MAP' and len(tm) > 1:
        seg = transport.segment_at(sc)
        if seg is not None:
            seg_i = next((i for i, e in enumerate(tm) if abs(float(e['start']) - float(seg['start'])) < 1e-4),
                         None)
    if seg_i is not None:
        bpm = float(tm[seg_i].get('bpm', bpm) or bpm)

    def tempo_op(lay, text, kind, delta=0.0, icon='NONE'):
        """kind: 'SET_BPM' (type a tempo), 'ROUND' or 'NUDGE' (by delta): the song's, or the part's in a map."""
        op = lay.operator('mixxer.reanalyze', text=text, icon=icon)
        if seg_i is None:
            op.action = kind
            if kind == 'NUDGE':
                op.delta = delta
        else:
            op.action, op.seg = 'SEG_BPM', seg_i
            if kind == 'ROUND':
                op.bpm = float(round(bpm))
            elif kind == 'NUDGE':
                op.bpm = round(bpm + delta, 3)
        return op
    col = layout.column(align=True)
    row = col.row(align=True)
    row.scale_y = 1.25
    for d in (-1.0, -0.1):
        tempo_op(row, '%g' % d, 'NUDGE', d)
    big = row.row(align=True)
    big.scale_x = 1.6
    tempo_op(big, '%s BPM' % transport.fmt_bpm(sc), 'SET_BPM', icon='SORTTIME')
    for d in (0.1, 1.0):
        tempo_op(row, '+%g' % d, 'NUDGE', d)
    row = col.row(align=True)
    tempo_op(row, 'Round to %d' % round(bpm) if bpm else 'Round', 'ROUND')
    row.operator('mixxer.reanalyze', text='x2').action = 'DOUBLE'
    row.operator('mixxer.reanalyze', text='/2').action = 'HALF'
    row = col.row(align=True)
    mode = b.get('mode')
    row.operator('mixxer.reanalyze', text='Steady', depress=mode == 'STEADY').action = 'STEADY'
    row.operator('mixxer.reanalyze', text='Follow', depress=mode not in ('STEADY', 'MAP')).action = 'TRACKED'
    row.operator('mixxer.reanalyze', text='Tempo Map', depress=mode == 'MAP').action = 'MAP'
    row.operator('mixxer.reanalyze', text='', icon='LOOP_BACK').action = 'RESET'
    row.operator('mixxer.reanalyze', text='', icon='FILE_REFRESH').action = 'AGAIN'
    row = layout.row(align=True)
    row.scale_y = 1.2
    tap = row.operator('mixxer.tap_tempo', text='Tap' if tx.tap_n < 2 else 'Tap  %.1f  (%d)' %
                       (tx.tap_bpm, tx.tap_n), icon='HAND')
    sub = row.row(align=True)
    sub.enabled = tx.tap_bpm > 20.0
    sub.operator('mixxer.tap_use', text='Use')
    note = []
    if exact:
        note.append('exact tempo you set')
    elif b.get('hint'):
        note.append('hint %g from the %s' % (b['hint'], b.get('hint_source', 'name') or 'name'))
    sc_ = float(b.get('scale') or 1.0)
    if sc_ != 1.0:                       # x2 / /2 on the whole song (v21)
        note.append('%s you set' % ('x%g' % sc_ if sc_ > 1.0 else '/%g' % (1.0 / sc_)))
    note.append({'STEADY': 'steady grid', 'MAP': 'tempo map'}.get(b.get('mode'), 'follows the tempo'))
    if seg_i is not None:
        note.append('the tempo buttons change bar %d\'s part' % int(tm[seg_i].get('bar', 1)))
    sub = layout.row()
    sub.scale_y = 0.8
    sub.label(text='  ·  '.join(note), icon='INFO')
    try:                        # how fast it feels here (songfeel.py): 'tracked 220 BPM, feels like 110, half time'
        from . import songfeel
        line = songfeel.feel_line(sc)
        if line:
            row = layout.row(align=True)
            row.label(text=line, icon='SORTTIME')
            op = row.operator('mixxer.feel_menu', text='', icon='DOWNARROW_HLT')
            sec = transport.section_at(sc, transport.now_seconds(sc))
            secs = (transport.song(sc) or {}).get('sections') or []
            op.index = next((i for i, s_ in enumerate(secs) if sec is not None and
                             abs(float(s_['start']) - float(sec['start'])) < 1e-6), -1)
    except Exception as e:
        print('Mixxer feel line:', e)
    draw_neural(layout, context)
    draw_map(layout, context)


def draw_neural(layout, context):
    """Beat This!'s cross-check: which result was used, how well it agrees, and a warning when it moved things."""
    b = _song(context.scene).get('beats') or {}
    nr = b.get('neural')
    if not paths.beat_this_installed() and not nr:
        row = layout.row(align=True)
        row.label(text='Beat This! (neural cross-check) not installed', icon='INFO')
        row.operator('mixxer.install_beats', text='Install (80 MB)', icon='IMPORT')
        return
    if not nr:
        if b.get('map_source') != 'midi':
            layout.label(text='Beat This!: Re-analyse to cross-check this song', icon='INFO')
        return
    if nr.get('error'):
        r = layout.row()
        r.alert = True
        r.label(text='Beat This! failed: %s' % nr['error'][:80], icon='ERROR')
        return
    src = {'drums': 'drums stem', 'mix': 'mix'}.get(nr.get('source'), nr.get('source') or '?')
    vote = nr.get('vote')
    if vote:
        draw_vote(layout, context, b, nr, vote)
    else:
        conf = nr.get('confidence') == 'high'
        col = layout.column(align=True)
        col.label(text='Beat This! on the %s%s: beats %d %%, bars %d %% agree%s' % (
            src, ' (%s)' % ('Apple GPU' if nr.get('device') == 'mps' else 'CPU') if nr.get('device') else '',
            round(100 * float(nr.get('beats_agree', 0))), round(100 * float(nr.get('bars_agree', 0))),
            '  ·  high confidence' if conf else ''), icon='CHECKMARK' if conf else 'INFO')
    if b.get('warning'):
        box = layout.box()
        box.alert = True
        txt = b['warning']
        while txt:                          # wrap the warning over a few lines
            cut = txt[:62].rfind(' ') if len(txt) > 62 else len(txt)
            cut = cut if cut > 20 else min(62, len(txt))
            box.label(text=txt[:cut], icon='ERROR' if txt is b['warning'] else 'BLANK1')
            txt = txt[cut:].strip()


CONF_ICON = {'high': 'CHECKMARK', 'medium': 'INFO', 'low': 'ERROR'}
RUN_NAME = {'drums': 'drums stem', 'mix': 'mix', 'drums + mix': 'drums stem + mix', 'mix + drums': 'mix + drums stem'}


def vote_lines(b, nr, vote):
    """The confidence display as text: [(text, icon, alert)] (the Track panel and the Studio's Tempo & Grid draw
    them; the GUI test reads them)."""
    out = []
    used = RUN_NAME.get(vote.get('used'), vote.get('used') or '?')
    conf = vote.get('confidence', 'low')
    dev = ' (%s)' % ('Apple GPU' if nr.get('device') == 'mps' else 'CPU') if nr.get('device') else ''
    out.append(('Tempo from Beat This!: the %s%s  ·  %s confidence' % (used, dev, conf), CONF_ICON.get(conf, 'INFO'),
                conf == 'low'))
    pa, pb = vote.get('pair_agree'), vote.get('pair_bars')
    if pa is not None:
        out.append(('Its mix and drums runs agree: %d %% of beats, %d %% of bars' % (round(100 * pa),
                                                                                round(100 * (pb or 0.0))),
                    'BLANK1', False))
    if nr.get('beats_from') == 'mixxer':
        tail = 'its beats kept (the same tempo), Beat This!\'s bar lines' if nr.get('confidence') != 'high' else \
            'its beats kept: the same tempo'
    else:
        tail = 'a cross-check'
    out.append(("Mixxer's own tracker: %d %% of beats, %d %% of bars agree  ·  %s" % (
        round(100 * float(nr.get('beats_agree', 0))), round(100 * float(nr.get('bars_agree', 0))), tail),
        'BLANK1', False))
    if b.get('map_source') == 'midi':
        out.append(('The grid comes from your MIDI tempo map', 'FILE_SOUND', False))
    elif b.get('forced_bpm') or (b.get('hint_source') == 'user'):
        out.append(('Your tempo stands (typed, tapped, a hint): the detectors only place the bar lines', 'LOCKED',
                    False))
    sc_ = float(b.get('scale') or 1.0)
    if sc_ != 1.0 and b.get('map_source') != 'midi':
        out.append(('Your %s stands: %s' % ('x%g' % sc_ if sc_ > 1.0 else '/%g' % (1.0 / sc_),
                                            'the beats found, a beat in the middle of every two' if sc_ > 1.0 else
                                            'every other beat found, bar 1\'s kept'), 'LOCKED', False))
    return out


def span_text(sp, nr=None):
    """A stretch Beat This!'s two runs hear apart: '2:44.62 - 3:15.12  ·  drums 139.5, mix 200.6, Mixxer's own
    181.8 BPM'."""
    bpm = sp.get('bpm') or {}
    parts = ['%s %s' % ({'drums': 'drums', 'mix': 'mix'}.get(k, k), ('%g' % v) if v is not None else '?')
             for k, v in bpm.items() if k != 'own']
    own = bpm.get('own')
    parts.append("Mixxer's own %s" % ('%g' % own if own else 'unsure'))
    return '%s - %s  ·  %s BPM' % (transport.fmt_time(sp['t0']), transport.fmt_time(sp['t1']), ', '.join(parts))


def span_note(sp):
    """Which run is used there: 'using the drums (Mixxer's own agrees)' or 'unsure: using the mix, check it by
    ear'."""
    win = {'drums': 'drums', 'mix': 'mix'}.get(sp.get('winner'), sp.get('winner'))
    return ('using the %s (Mixxer\'s own agrees)' % win) if sp.get('resolved') else \
        ('unsure: using the %s, check it by ear' % win)


def draw_vote(layout, context, b, nr, vote):
    col = layout.column(align=True)
    for txt, icon, alert in vote_lines(b, nr, vote):
        r = col.row()
        r.alert = alert
        r.label(text=txt, icon=icon)
    spans = vote.get('spans') or []
    if spans:
        box = layout.box()
        box.label(text='Beat This!\'s two runs hear different tempos here:', icon='ERROR')
        col = box.column(align=True)
        for sp in spans:
            r = col.row(align=True)
            r.alert = not sp.get('resolved')
            r.label(text=span_text(sp, nr))
            r.operator('mixxer.goto_time', text='', icon='PLAY').t = float(sp['t0'])
            r = col.row()
            r.alert = not sp.get('resolved')
            r.label(text=span_note(sp), icon='BLANK1')


class MIXXER_OT_goto_time(bpy.types.Operator):
    """Go to this moment of the song"""
    bl_idname = 'mixxer.goto_time'
    bl_label = 'Go To'
    t: bpy.props.FloatProperty(options={'SKIP_SAVE'})

    def execute(self, context):
        context.scene.frame_set(transport.frame_at(context.scene, max(0.0, self.t)))
        return {'FINISHED'}


def draw_map(layout, context):
    """The tempo map: one row per segment (bar, BPM, time signature) with edit / x2 / /2 / delete; split at the
    playhead; Import Tempo Map (MIDI) and its offset."""
    sc = context.scene
    b = _song(sc).get('beats') or {}
    tm = b.get('tempo_map') or []
    midi = b.get('midi') if b.get('map_source') == 'midi' else None
    box = layout.box()
    head = box.row(align=True)
    head.label(text='Tempo Map' + (' (%d parts)' % len(tm) if len(tm) > 1 else ''), icon='SORTTIME')
    if midi:
        col = box.column(align=True)
        col.label(text='From %s: %s' % (midi.get('name', 'MIDI'), midi.get('summary', '')), icon='FILE_SOUND')
        col.label(text='Matches %d %% of the song\'s beats  ·  bar 1 at %.3f s' % (
            round(100 * float(midi.get('match', 0.0))), float(midi.get('bar1', 0.0))), icon='BLANK1')
        row = col.row(align=True)
        for d in (-0.010, -0.001):
            op = row.operator('mixxer.reanalyze', text='%+d ms' % round(d * 1000))
            op.action, op.delta = 'MIDI_NUDGE', d
        row.label(text='%+.0f ms' % (1000.0 * float(midi.get('offset', 0.0))))
        for d in (0.001, 0.010):
            op = row.operator('mixxer.reanalyze', text='%+d ms' % round(d * 1000))
            op.action, op.delta = 'MIDI_NUDGE', d
        col.operator('mixxer.reanalyze', text='Remove MIDI Tempo Map', icon='X').action = 'MIDI_CLEAR'
    now = transport.now_seconds(sc)
    cur = transport.segment_at(sc, now)
    editable = b.get('mode') == 'MAP' and not midi
    col = box.column(align=True)
    shown = tm[:24]
    for i, e in enumerate(shown):
        row = col.row(align=True)
        here = cur is e or (cur is not None and cur.get('start') == e.get('start'))
        op = row.operator('mixxer.jump', text='Bar %d' % e['bar'], icon='PLAY' if here else 'BLANK1',
                          depress=here, emboss=True)
        op.seconds = float(e['start'])
        sub = row.row(align=True)
        sub.enabled = editable or b.get('mode') != 'MAP'
        op = sub.operator('mixxer.reanalyze', text=('%s BPM' % transport.fmt_bpm(sc, float(e['bpm']))) +
                          (' ·' if e.get('locked') and not midi else ''))
        op.action, op.seg = 'SEG_BPM', i
        sig = '%d/%d' % (e['num'], e['den'])
        if e.get('group'):
            sig += ' (%s)' % '+'.join(str(x) for x in e['group'])
        op = sub.operator('mixxer.seg_signature', text=sig)
        op.seg = i
        op = sub.operator('mixxer.reanalyze', text='', icon='TRIA_UP')
        op.action, op.seg = 'SEG_X2', i
        op = sub.operator('mixxer.reanalyze', text='', icon='TRIA_DOWN')
        op.action, op.seg = 'SEG_HALF', i
        dl = sub.row(align=True)
        dl.enabled = len(tm) > 1
        op = dl.operator('mixxer.reanalyze', text='', icon='X')
        op.action, op.seg = 'SEG_DELETE', i
    if len(tm) > len(shown):
        col.label(text='... and %d more parts (the Studio\'s Tempo lane shows them all)' % (len(tm) - len(shown)),
                  icon='BLANK1')
    row = box.row(align=True)
    row.operator('mixxer.reanalyze', text='Split at Playhead', icon='ADD').action = 'SEG_SPLIT'
    if (_grid_edits(sc)):
        row.operator('mixxer.reanalyze', text='Undo Edits', icon='LOOP_BACK').action = 'MAP_RESET'
    if b.get('mode') != 'MAP' and len(tm) > 1:
        box.label(text='Editing a part switches to Tempo Map', icon='INFO')
    box.operator('mixxer.import_tempo_map', text='Import Tempo Map (MIDI)...', icon='IMPORT')


def _grid_edits(scene):
    import json
    try:
        return bool((json.loads(scene.get('mixxer_grid', '{}')) or {}).get('map_edits'))
    except Exception:
        return False


class MIXXER_OT_seg_signature(bpy.types.Operator):
    """This tempo map part's time signature (bar lines every that many beats from its first downbeat)"""
    bl_idname = 'mixxer.seg_signature'
    bl_label = 'Time Signature of This Part'
    seg: bpy.props.IntProperty(default=0, min=0)

    def invoke(self, context, event):
        seg = self.seg

        def draw(menu, ctx):
            L = menu.layout
            for n, d in SEG_SIGS:
                op = L.operator('mixxer.reanalyze', text='%d/%d' % (n, d))
                op.action, op.seg, op.num, op.den = 'SEG_SIG', seg, n, d
        context.window_manager.popup_menu(draw, title='Time Signature', icon='SORTTIME')
        return {'FINISHED'}

    def execute(self, context):
        return {'FINISHED'}


def draw_meter(layout, context):
    sc = context.scene
    b = _song(sc).get('beats') or {}
    if not b:
        return
    q = transport.bpb(sc)
    if b.get('mode') == 'MAP':
        tm = b.get('tempo_map') or []
        seg = transport.segment_at(sc)
        if seg is not None and seg in tm:
            row = layout.row(align=True)
            row.label(text='This part (bar %d):' % seg['bar'])
            op = row.operator('mixxer.seg_signature', text='%d/%d' % (seg['num'], seg['den']), icon='SORTTIME')
            op.seg = tm.index(seg)
        layout.label(text='Whole song in one time signature:', icon='BLANK1')
    row = layout.row(align=True)
    for n, lab in METERS:
        op = row.operator('mixxer.reanalyze', text=lab, depress=(n == q and b.get('mode') != 'MAP'))
        op.action, op.beats = 'METER', n
    row = layout.row(align=True)
    row.operator('mixxer.grid_shift', text='Bar 1 earlier', icon='TRIA_LEFT').beats = -1
    row.operator('mixxer.reanalyze', text='Bar 1 here').action = 'DOWNBEAT'
    row.operator('mixxer.grid_shift', text='Later', icon='TRIA_RIGHT').beats = 1


def draw_click_cycle(layout, context):
    """The click (Logic's metronome): on / off, its volume, accents on the bar lines. (The cycle range is gone: the
    Studio's ruler moves the playhead everywhere.)"""
    sc = context.scene
    tx = sc.mixxer_tx
    row = layout.row(align=True)
    row.prop(tx, 'click', text='Click', toggle=True, icon='SOUND' if tx.click else 'MUTE_IPO_OFF')
    sub = row.row(align=True)
    sub.active = tx.click
    sub.prop(tx, 'click_volume', text='Volume', slider=True)
    sub.prop(tx, 'click_accent', text='', icon='KEYTYPE_KEYFRAME_VEC', toggle=True)


def draw_transport(layout, context):
    """A Logic-style transport row: start, back a bar, forward a bar, stop, play, click."""
    sc = context.scene
    playing = context.screen.is_animation_playing if context.screen else False
    row = layout.row(align=True)
    row.scale_y = 1.3
    row.operator('mixxer.goto', text='', icon='REW').where = 'START'
    row.operator('mixxer.goto', text='', icon='TRIA_LEFT').where = 'PREV_BAR'
    row.operator('mixxer.goto', text='', icon='TRIA_RIGHT').where = 'NEXT_BAR'
    row.operator('mixxer.stop', text='', icon='SNAP_FACE')
    row.operator('mixxer.play', text='', icon='PAUSE' if playing else 'PLAY')
    row.prop(sc.mixxer_tx, 'click', text='', icon='SOUND', toggle=True)


CLASSES = [MIXXER_OT_seg_signature, MIXXER_OT_goto_time]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
