"""The Lights track's data: light blocks from bar line to bar line on light lines (like the camera lines), each with a
Beat Lights template, kit or preset, its pace, trigger, energy, colour and power (scene.mixxer_lights).

The lines are layers: where blocks on different lines overlap, all of them play (build.py: the accents first, every
line on one flash cap), unlike the cameras, where the one that started last is on. Blocks on one line never overlap
(a block dropped over another trims it, cuts it in two or replaces it, like a region in Logic). Lines can be grouped
into folders (open or closed, muted together), moved up and down, into and out of groups, like the camera lines.
The blocks stay on their bars when the tempo or bar 1 changes; their keys follow. Every change re-keys the lights a
moment later (build.schedule), so dragging stays smooth.
"""
import math

import bpy
from bpy.props import (BoolProperty, CollectionProperty, EnumProperty, FloatProperty, FloatVectorProperty,
                       IntProperty, PointerProperty, StringProperty)

from .. import sectioncams as SCM

EPS = 1e-4
MIN_BLOCK = 0.25                 # bars: a light block trimmed shorter than this (a beat in 4/4) goes
WHITE = (1.0, 0.98, 0.95)        # the lights' white (the reviewed look)
NEW_BAR_CHOICES = (1, 2, 4, 8, 16)
_GUARD = {'on': False}
SEL, SEL_ALL, FOCUS = 'mx_sel_light', 'mx_sel_lights', 'mx_sel_focus'
SEL_LINES = 'mx_sel_light_lines'          # the selected light lines (their headers)
LANE_H = {'S': 0.6, 'M': 0.8, 'L': 1.25}  # the light tracks' height x the tracks' height
LANE_MIN = {'S': (26.0, 22.0), 'M': (30.0, 28.0), 'L': (46.0, 42.0)}     # (Lights, a line) at least

PACE_ITEMS = [('AUTO', 'Auto', 'From the music there: calm 60, medium 120, fast 240 (its intensity, else its '
                               'section\'s label; felt half / double time a step either way)'),
              ('60', '60', 'Calm: big hits about a second apart'),
              ('120', '120', 'Medium: big hits about half a second apart'),
              ('240', '240', 'Fast: big hits as close as the flash cap allows (0.375 s)')]
TRIGGER_ITEMS = [('OWN', 'Its Own', 'What the template listens to: the beat grid or its stems'),
                 ('CAMERA', 'The Camera\'s Hits', 'The cameras\' cuts and the music shots\' own beats, so lights and '
                                                  'cuts land together'),
                 ('KICK', 'Kick', 'The kick\'s hits'), ('SNARE', 'Snare', 'The snare\'s hits'),
                 ('HATS', 'Hi-hats', 'The hi-hats\' hits'), ('TOMS', 'Toms', 'The toms\' hits (Split Drums)'),
                 ('CYMBALS', 'Cymbals', 'The cymbals\' hits (Split Drums)'), ('BASS', 'Bass', 'The bass\'s notes'),
                 ('GUITAR', 'Guitar', 'The guitar\'s hits'), ('KEYS', 'Keys', 'The keys\' hits'),
                 ('OTHER', 'Other', 'The other stem\'s hits')]
FIELDS = ('code', 'preset', 'pace', 'trigger', 'energy', 'color', 'power')


def _changed(scene):
    """Something about the lights changed: re-key them a moment later."""
    try:
        from . import build
        build.schedule(scene)
    except Exception as e:
        print('Mixxer lights:', e)
    SCM._redraw()


def _upd(self, context):
    if _GUARD['on']:
        return
    sc = self.id_data if isinstance(self.id_data, bpy.types.Scene) else context.scene
    _changed(sc)


def _upd_power(self, context):
    sc = self.id_data if isinstance(self.id_data, bpy.types.Scene) else context.scene
    power_keys(sc)


def _redraw_only(self, context):
    SCM._redraw()


class MixxerLightLine(bpy.types.PropertyGroup):
    """A light line in the Studio (a layer, like a camera line): its blocks never overlap each other; where blocks on
    different lines overlap, all of them play. Its blocks wear its colour on the track (the lights themselves are
    white unless a block says otherwise)."""
    uid: IntProperty(options={'HIDDEN'})
    name: StringProperty(name='Name', default='Lights', update=_redraw_only)
    group: IntProperty(default=0, options={'HIDDEN'}, description='The group it is in (0: none)')
    mute: BoolProperty(name='Mute', default=False, update=_upd, description='Leave this line\'s lights out')
    color_id: IntProperty(default=-1, min=-1, options={'HIDDEN'}, update=_redraw_only,
                          description='Its colour on the track (one of the camera lines\' colours)')


class MixxerLightGroup(bpy.types.PropertyGroup):
    """A group of light lines (a folder in the Studio's track list): open or closed, muted together."""
    uid: IntProperty(options={'HIDDEN'})
    name: StringProperty(name='Name', default='Group', update=_redraw_only)
    open: BoolProperty(name='Open', default=True, update=_redraw_only,
                       description='Show the group\'s lines (closed: one row with all of its lights)')
    mute: BoolProperty(name='Mute', default=False, update=_upd, description='Leave the group\'s lights out')


class MixxerLightBlock(bpy.types.PropertyGroup):
    """Beat Lights from bar line b0 to bar line b1: a template (L1-L23), a kit (K1-K3) or one of Mixxer's presets,
    at a pace, on a trigger, with its energy, colour and power."""
    uid: IntProperty(options={'HIDDEN'})
    b0: FloatProperty(name='Start', options={'HIDDEN'}, description='Where it starts, in bars (0 = bar 1)')
    b1: FloatProperty(name='End', options={'HIDDEN'}, description='Where it ends, in bars (the bar line after it)')
    line: IntProperty(default=0, options={'HIDDEN'}, description='The light line it is on (its uid)')
    code: StringProperty(name='Template', default='L1', update=_upd,
                         description='The Beat Lights template (L1-L23) or kit (K1-K3)')
    preset: StringProperty(name='Preset', default='', update=_redraw_only,
                           description='The preset it came from (its name on the track), or empty')
    pace: EnumProperty(name='Pace', items=PACE_ITEMS, default='AUTO', update=_upd,
                       description='How busy: 60 calm, 120 medium, 240 fast (not the song\'s tempo)')
    trigger: EnumProperty(name='Trigger', items=TRIGGER_ITEMS, default='OWN', update=_upd,
                          description='What makes the lights hit')
    energy: FloatProperty(name='Energy', default=1.0, min=0.0, max=1.5, step=10, update=_upd,
                          description='How busy, not how bright: 0.5 half as busy, 1.5 busier (the flash cap holds)')
    color: FloatVectorProperty(name='Colour', subtype='COLOR', size=3, min=0.0, max=1.0, default=WHITE, update=_upd,
                               description='The lights\' colour (white: the reviewed look)')
    power: FloatProperty(name='Power', default=1.0, min=0.0, max=4.0, soft_max=2.0, update=_upd,
                         description='How bright this block\'s lights are (Light Power is the knob over all of them)')


class MixxerLights(bpy.types.PropertyGroup):
    blocks: CollectionProperty(type=MixxerLightBlock)
    lines: CollectionProperty(type=MixxerLightLine)
    groups: CollectionProperty(type=MixxerLightGroup)
    uid_next: IntProperty(default=1, options={'HIDDEN'})
    line_next: IntProperty(default=1, options={'HIDDEN'})
    group_next: IntProperty(default=1, options={'HIDDEN'})
    open: BoolProperty(name='Light Lines', default=True, update=_redraw_only,
                       description='Show the light lines under the Lights track')
    lane_size: EnumProperty(name='Light Tracks', default='M', update=_redraw_only, items=[
        ('S', 'Small', 'Light tracks: small'), ('M', 'Medium', 'Light tracks: medium'),
        ('L', 'Large', 'Light tracks: large (the hits easier to see)')],
        description='How tall the Studio\'s light tracks are')
    new_bars: EnumProperty(name='New Lights', default='8', update=_redraw_only, items=[
        ('1', '1 Bar', 'New lights are one bar long'), ('2', '2 Bars', 'New lights are two bars long'),
        ('4', '4 Bars', 'New lights are four bars long'), ('8', '8 Bars', 'New lights are eight bars long'),
        ('16', '16 Bars', 'New lights are sixteen bars long')],
        description='How long new lights are: a preset dropped in, + or a double-click (drag an end for more or less)')
    power: FloatProperty(name='Light Power', default=1.0, min=0.0, max=10.0, soft_max=4.0, update=_upd_power,
                         description='All of the Lights track\'s lights at once (live, no re-keying)')
    follow: EnumProperty(name='Follow', items=SCM.FOLLOW_ITEMS, default='NONE', update=_upd,
                         description='Light Power follows a stem or channel: brighter as it plays harder')
    follow_amount: FloatProperty(name='Follow', default=0.75, min=0.0, max=1.0, subtype='FACTOR', update=_upd_power,
                                 description='How much the lights follow it (0: not at all, 1: dark when it is silent)')


def power_keys(scene, redraw=True):
    """Light Power and its follow amount, where the drivers read them (no re-keying)."""
    lt = getattr(scene, 'mixxer_lights', None)
    p = float(lt.power) if lt is not None else 1.0
    a = float(lt.follow_amount) if lt is not None and lt.follow != 'NONE' else 0.0
    if scene.get('mx_lights_power') != p:
        scene['mx_lights_power'] = p
    if scene.get('mx_lights_follow') != a:
        scene['mx_lights_follow'] = a
    if not redraw:
        return
    try:
        from . import rigs
        for o in rigs.objects():
            if o.data is not None:
                o.data.update_tag()
    except Exception:
        pass
    SCM._redraw()


# ====================================================================================== lookups
def blocks(scene):
    lt = getattr(scene, 'mixxer_lights', None)
    return list(lt.blocks) if lt is not None else []


def lines(scene):
    lt = getattr(scene, 'mixxer_lights', None)
    return list(lt.lines) if lt is not None else []


def by_uid(scene, uid):
    """(index, light block) of a uid, or (-1, None)."""
    lt = getattr(scene, 'mixxer_lights', None)
    if lt is not None:
        for i, it in enumerate(lt.blocks):
            if it.uid == uid:
                return i, it
    return -1, None


def line_by_uid(scene, luid):
    lt = getattr(scene, 'mixxer_lights', None)
    if lt is not None:
        for i, ln in enumerate(lt.lines):
            if ln.uid == luid:
                return i, ln
    return -1, None


def line_blocks(scene, luid):
    return [it for it in blocks(scene) if it.line == luid]


def group_by_uid(scene, guid):
    """(index, group) of a group's uid, or (-1, None)."""
    lt = getattr(scene, 'mixxer_lights', None)
    if lt is not None and guid:
        for i, g in enumerate(lt.groups):
            if g.uid == guid:
                return i, g
    return -1, None


def group_lines(scene, guid):
    return [ln for ln in lines(scene) if ln.group == guid]


def line_muted(scene, ln):
    """A line left out: muted itself, or its group is."""
    if ln is None:
        return True
    if ln.mute:
        return True
    g = group_by_uid(scene, ln.group)[1]
    return bool(g is not None and g.mute)


def muted_lines(scene):
    """The uids of the lines left out (muted, or in a muted group)."""
    lt = getattr(scene, 'mixxer_lights', None)
    if lt is None:
        return set()
    gm = {g.uid for g in lt.groups if g.mute}
    return {ln.uid for ln in lt.lines if ln.mute or ln.group in gm}


def on_line_at(scene, luid, b):
    for it in blocks(scene):
        if it.line == luid and it.b0 - EPS <= b < it.b1 - EPS:
            return it
    return None


def line_color(scene, luid):
    i, ln = line_by_uid(scene, luid)
    return SCM.LINE_COLORS[SCM.color_id(ln, i)] if ln is not None else SCM.LINE_COLORS[0]


def fields_of(it):
    d = {k: getattr(it, k) for k in FIELDS}
    d['color'] = tuple(d['color'])
    return d


def _set_fields(it, d):
    for k in FIELDS:
        if k in d:
            try:
                setattr(it, k, tuple(d[k]) if k == 'color' else d[k])
            except Exception:
                pass


# ------------------------------------------------------------------------------------ selection
def _ids(raw):
    out = []
    for x in str(raw or '').split(','):
        x = x.strip()
        if x.lstrip('-').isdigit():
            out.append(int(x))
    return out


def selection(scene):
    """The selected light blocks' uids (the last one picked: the one the Inspector shows)."""
    have = {it.uid for it in blocks(scene)}
    sel = [u for u in _ids(scene.get(SEL_ALL, '')) if u in have]
    a = int(scene.get(SEL, -1))
    if a in have and a not in sel:
        sel.append(a)
    return sel


def set_selection(scene, uids, active=None):
    uids = [int(u) for u in dict.fromkeys(uids)]
    scene[SEL_ALL] = ','.join(str(u) for u in uids)
    scene[SEL] = int(active) if active is not None else (uids[-1] if uids else -1)


def select(scene, uid):
    set_selection(scene, [int(uid)] if int(uid) >= 0 else [], int(uid))
    focus(scene)


def selected(scene):
    return by_uid(scene, int(scene.get(SEL, -1)))


def focus(scene):
    """The Lights track has the focus (Delete, Command-G and the Inspector act on its blocks and lines)."""
    scene[FOCUS] = 'light'
    try:
        scene.mixxer_studio.track = 'lights'
    except Exception:
        pass


def line_selection(scene):
    """The selected light lines' uids (their headers clicked; Command-click: more)."""
    have = {ln.uid for ln in lines(scene)}
    return [u for u in _ids(scene.get(SEL_LINES, '')) if u in have]


def set_line_selection(scene, luids):
    scene[SEL_LINES] = ','.join(str(int(u)) for u in dict.fromkeys(luids))


# ------------------------------------------------------------------------------------ lines and groups
def _new_line(lt, name=None, at=0, group=0):
    """A new light line at index `at` (0: the top), in a colour of its own, in `group` (0: none). -> its uid."""
    SCM._freeze_colors(lt)
    col = SCM.pick_color(lt, at)
    ln = lt.lines.add()
    ln.uid = max(1, lt.line_next)
    lt.line_next = ln.uid + 1
    uid = ln.uid
    ln.name = name or SCM._next_name([x.name for x in lt.lines], 'Lights')
    ln.group = int(group)
    ln.color_id = col
    at = max(0, min(int(at), len(lt.lines) - 1))
    if at != len(lt.lines) - 1:
        lt.lines.move(len(lt.lines) - 1, at)
    return uid


def new_line(scene, name=None, at=0, group=0):
    lt = scene.mixxer_lights
    g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        uid = _new_line(lt, name, at, group)
        _normalize(lt)
        SCM._recolor_clash(lt, uid)
    finally:
        _GUARD['on'] = g0
    return uid


def _new_group(lt, name=None, open_=True):
    g = lt.groups.add()
    g.uid = max(1, lt.group_next)
    lt.group_next = g.uid + 1
    g.name = name or SCM._next_name([x.name for x in lt.groups], 'Group')
    g.open = open_
    return g.uid


def _normalize(lt):
    """Every group's lines together (where its first line is), lines in a group that has gone loose, empty groups
    gone."""
    gids = {g.uid for g in lt.groups}
    for ln in lt.lines:
        if ln.group and ln.group not in gids:
            ln.group = 0
    lst = [(ln.uid, ln.group) for ln in lt.lines]
    order, seen = [], set()
    for u, g in lst:
        if not g:
            order.append(u)
        elif g not in seen:
            seen.add(g)
            order += [u2 for u2, g2 in lst if g2 == g]
    for target, u in enumerate(order):
        cur = next(i for i, ln in enumerate(lt.lines) if ln.uid == u)
        if cur != target:
            lt.lines.move(cur, target)
    used_g = {ln.group for ln in lt.lines if ln.group}
    for i in reversed(range(len(lt.groups))):
        if lt.groups[i].uid not in used_g:
            lt.groups.remove(i)


def _prune_lines(scene, luids):
    """Lines left with no block by an edit go (and a group left with no line)."""
    lt = scene.mixxer_lights
    on = {it.line for it in lt.blocks}
    SCM._freeze_colors(lt)
    gone = False
    for i in reversed(range(len(lt.lines))):
        if lt.lines[i].uid in luids and lt.lines[i].uid not in on:
            lt.lines.remove(i)
            gone = True
    if gone:
        _normalize(lt)


def group_of_lines(scene, luids, name=None):
    """Put these lines in a new group (in their order, where the first of them is). -> its uid, or 0."""
    lt = scene.mixxer_lights
    want = set(int(u) for u in luids)
    if not any(ln.uid in want for ln in lt.lines):
        return 0
    g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        gid = _new_group(lt, name)
        for ln in lt.lines:
            if ln.uid in want:
                ln.group = gid
        _normalize(lt)
    finally:
        _GUARD['on'] = g0
    _changed(scene)                     # (the lines' order: where two light one rig, the higher line's colour)
    return gid


def ungroup(scene, guid):
    """The group goes; its lines stay where they are."""
    lt = scene.mixxer_lights
    i, g = group_by_uid(scene, guid)
    if g is None:
        return False
    was_muted = g.mute
    g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        for ln in lt.lines:
            if ln.group == guid:
                ln.group = 0
        lt.groups.remove(i)
        _normalize(lt)
    finally:
        _GUARD['on'] = g0
    if was_muted:
        _changed(scene)
    SCM._redraw()
    return True


def set_line_group(scene, luid, guid):
    """Move a line into a group (at its end; 0: out of its group, just under it)."""
    lt = scene.mixxer_lights
    i, ln = line_by_uid(scene, luid)
    if ln is None:
        return False
    old = ln.group
    g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        if guid:
            idx = [k for k, x in enumerate(lt.lines) if x.group == guid]
            ln.group = guid
            if idx:
                to = max(idx) if max(idx) > i else max(idx) + 1
                lt.lines.move(i, min(to, len(lt.lines) - 1))
        else:
            ln.group = 0
            idx = [k for k, x in enumerate(lt.lines) if x.group == old and x.uid != luid]
            if idx and old:
                to = max(idx)
                if to >= i:
                    lt.lines.move(i, to)
        _normalize(lt)
    finally:
        _GUARD['on'] = g0
    _changed(scene)                     # (a muted group's lights in or out)
    return True


def move_line(scene, luid, to, guid=None):
    """Move a line to index `to` (in the list as it is without it), into group guid (None: as the place says: inside
    a group's lines it joins that group, else none)."""
    lt = scene.mixxer_lights
    i, ln = line_by_uid(scene, luid)
    if ln is None:
        return False
    g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        others = [x for x in lt.lines if x.uid != luid]
        to = max(0, min(int(to), len(others)))
        if guid is None:
            above = others[to - 1].group if to > 0 else 0
            below = others[to].group if to < len(others) else 0
            guid = above if above and above == below else ln.group if ln.group in (above, below) and ln.group else 0
        ln.group = int(guid)
        lt.lines.move(i, to)
        _normalize(lt)
    finally:
        _GUARD['on'] = g0
    _changed(scene)
    return True


def move_group(scene, guid, to):
    """Move a whole group to line index `to` (in the list as it is without its lines)."""
    lt = scene.mixxer_lights
    mine = [ln.uid for ln in lt.lines if ln.group == guid]
    if not mine:
        return False
    g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        others = [ln.uid for ln in lt.lines if ln.group != guid]
        to = max(0, min(int(to), len(others)))
        while 0 < to < len(others):                 # not inside another group: past its end
            a = line_by_uid(scene, others[to - 1])[1]
            b = line_by_uid(scene, others[to])[1]
            if a.group and a.group == b.group:
                to += 1
            else:
                break
        order = others[:to] + mine + others[to:]
        for target, u in enumerate(order):
            cur = next(k for k, ln in enumerate(lt.lines) if ln.uid == u)
            if cur != target:
                lt.lines.move(cur, target)
        _normalize(lt)
    finally:
        _GUARD['on'] = g0
    _changed(scene)                     # (the lines' order: the colours)
    return True


def remove_line(scene, luid):
    """A line and its blocks go."""
    lt = scene.mixxer_lights
    g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        for i in reversed(range(len(lt.blocks))):
            if lt.blocks[i].line == luid:
                lt.blocks.remove(i)
        i = line_by_uid(scene, luid)[0]
        if i >= 0:
            lt.lines.remove(i)
        _normalize(lt)
    finally:
        _GUARD['on'] = g0
    set_selection(scene, [u for u in selection(scene)], None)
    _changed(scene)


def delete_group(scene, guid):
    """A group, its lines and their lights go."""
    lt = scene.mixxer_lights
    mine = {ln.uid for ln in lt.lines if ln.group == guid}
    g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        for i in reversed(range(len(lt.blocks))):
            if lt.blocks[i].line in mine:
                lt.blocks.remove(i)
        for i in reversed(range(len(lt.lines))):
            if lt.lines[i].uid in mine:
                lt.lines.remove(i)
        i = group_by_uid(scene, guid)[0]
        if i >= 0:
            lt.groups.remove(i)
        _normalize(lt)
    finally:
        _GUARD['on'] = g0
    set_selection(scene, [u for u in selection(scene)], None)
    _changed(scene)
    return True


# ------------------------------------------------------------------------------------ blocks
def new_bars(scene):
    """How long new lights are, in bars (New Lights: 1, 2, 4, 8 or 16)."""
    lt = getattr(scene, 'mixxer_lights', None)
    try:
        return float(lt.new_bars) if lt is not None else 8.0
    except (TypeError, ValueError):
        return 8.0


def add_range(scene, b, length=None, line=None):
    """Where new lights for bar position b go: (start, end). From the bar line at b (the song's first moment when
    that is before it), New Lights long (`length` bars when given); on a line, up to its next block."""
    lo, hi = SCM.song_bars(scene)
    B = float(math.floor(b + EPS))
    B = max(lo, min(B, hi - MIN_BLOCK))
    e = float(math.floor(B + EPS)) + (new_bars(scene) if length is None else float(length))
    if line is not None:
        for it in blocks(scene):
            if it.line == line and it.b0 > B + EPS:
                e = min(e, it.b0)
    return B, min(e, hi)


def _sort(lt):
    for i in range(1, len(lt.blocks)):
        j = i
        while j > 0 and lt.blocks[j - 1].b0 > lt.blocks[j].b0 + EPS:
            lt.blocks.move(j, j - 1)
            j -= 1


def _new(lt, b0, b1, d=None, line=0):
    it = lt.blocks.add()
    it.uid = max(1, lt.uid_next)
    lt.uid_next = it.uid + 1
    it.b0, it.b1 = float(b0), float(b1)
    it.line = int(line)
    if d:
        _set_fields(it, d)
    return it


def carve(lt, b0, b1, keep=None, line=None):
    """Room for a block on bars b0..b1 of a line: the blocks there are trimmed, cut in two or removed (the one you
    move or add wins, like a region in Logic); slivers shorter than MIN_BLOCK go."""
    keep = set() if keep is None else ({keep} if isinstance(keep, int) else set(keep))
    adds = []
    i = 0
    while i < len(lt.blocks):
        it = lt.blocks[i]
        if it.uid in keep or (line is not None and it.line != line) or it.b1 <= b0 + EPS or it.b0 >= b1 - EPS:
            i += 1
            continue
        if it.b0 < b0 - EPS and it.b1 > b1 + EPS:
            adds.append((b1, it.b1, fields_of(it), it.line))
            it.b1 = b0
        elif it.b0 < b0 - EPS:
            it.b1 = b0
        elif it.b1 > b1 + EPS:
            it.b0 = b1
        else:
            lt.blocks.remove(i)
            continue
        i += 1
    for a, e, d, ln in adds:
        _new(lt, a, e, d, ln)
    i = 0
    while i < len(lt.blocks):
        it = lt.blocks[i]
        if it.uid not in keep and it.b1 - it.b0 < MIN_BLOCK - EPS:
            lt.blocks.remove(i)
            continue
        i += 1


def clamp_range(scene, b0, b1, min_len=MIN_BLOCK):
    lo, hi = SCM.song_bars(scene)
    b0 = max(lo, min(float(b0), hi - min_len))
    b1 = min(hi, max(float(b1), b0 + min_len))
    return b0, b1


def add_block(scene, b0, b1, d=None, line=None, at=0, select_it=True, group=0):
    """New lights on bars b0..b1: on a line of their own (at index `at`, in `group`) or on `line` over whatever is
    there. -> the block's uid."""
    lt = scene.mixxer_lights
    b0, b1 = clamp_range(scene, b0, b1)
    g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        if line is None or line_by_uid(scene, line)[1] is None:
            if group and group_by_uid(scene, group)[1] is None:
                group = 0
            line = _new_line(lt, None, at, group)
            _normalize(lt)
            SCM._recolor_clash(lt, line)
        carve(lt, b0, b1, line=line)
        uid = _new(lt, b0, b1, d, line).uid
        _sort(lt)
    finally:
        _GUARD['on'] = g0
    if select_it:
        select(scene, uid)
    _changed(scene)
    return uid


def add_here(scene, b, d, length=None, line=None, at=0, group=0):
    """New lights (fields d) from the bar line at bar position b, New Lights long. -> uid or -1."""
    B, e = add_range(scene, b, length, line=line)
    if e - B < MIN_BLOCK - EPS:
        return -1
    return add_block(scene, B, e, d, line=line, at=at, group=group)


def set_range(scene, uid, b0, b1, line=None):
    lt = scene.mixxer_lights
    it = by_uid(scene, uid)[1]
    if it is None:
        return False
    src = it.line
    b0, b1 = clamp_range(scene, b0, b1)
    g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        if line is not None and line != src and line_by_uid(scene, line)[1] is not None:
            it.line = line
        dst = it.line
        carve(lt, b0, b1, keep=uid, line=dst)
        it = by_uid(scene, uid)[1]
        it.b0, it.b1 = b0, b1
        _sort(lt)
        if dst != src:
            _prune_lines(scene, {src})
    finally:
        _GUARD['on'] = g0
    _changed(scene)
    return True


def move_blocks(scene, uids, db, line=None):
    """Blocks moved together by db bars (and onto `line` when given), over whatever is there on their lines."""
    lt = scene.mixxer_lights
    its = [by_uid(scene, u)[1] for u in uids]
    its = [it for it in its if it is not None]
    if not its:
        return False
    lo, hi = SCM.song_bars(scene)
    db = max(lo - min(it.b0 for it in its), min(float(db), hi - max(it.b1 for it in its)))
    keep = {it.uid for it in its}
    src = {it.line for it in its}
    if line is not None and line_by_uid(scene, line)[1] is None:
        line = None
    g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        rng = []
        for it in its:
            if line is not None:
                it.line = line
            it.b0, it.b1 = float(it.b0) + db, float(it.b1) + db
            rng.append((it.b0, it.b1, it.line))
        for b0, b1, ln in rng:
            carve(lt, b0, b1, keep=keep, line=ln)
        _sort(lt)
        _prune_lines(scene, src - {ln for _a, _e, ln in rng})
    finally:
        _GUARD['on'] = g0
    _changed(scene)
    return True


def copy_blocks(scene, uids, db, line=None):
    """Copies of blocks db bars later (Option-drag), on their lines (or on `line`). -> the copies' uids."""
    lt = scene.mixxer_lights
    its = [by_uid(scene, u)[1] for u in uids]
    its = [it for it in its if it is not None]
    if not its:
        return []
    lo, hi = SCM.song_bars(scene)
    db = max(lo - min(it.b0 for it in its), min(float(db), hi - max(it.b1 for it in its)))
    if line is not None and line_by_uid(scene, line)[1] is None:
        line = None
    todo = [(float(it.b0) + db, float(it.b1) + db, fields_of(it), line if line is not None else it.line)
            for it in its]
    out = []
    g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        for b0, b1, d, ln in todo:
            carve(lt, b0, b1, keep=set(out), line=ln)
            out.append(_new(lt, b0, b1, d, ln).uid)
        _sort(lt)
    finally:
        _GUARD['on'] = g0
    _changed(scene)
    return out


def remove_blocks(scene, uids):
    lt = scene.mixxer_lights
    lns = set()
    n = 0
    g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        for u in list(uids):
            i, it = by_uid(scene, u)
            if it is None:
                continue
            lns.add(it.line)
            lt.blocks.remove(i)
            n += 1
        _prune_lines(scene, lns)
    finally:
        _GUARD['on'] = g0
    if n:
        set_selection(scene, [], -1)
        _changed(scene)
    return n


def split_block(scene, uid, B):
    """Cut a block in two at bar position B. -> the second part's uid, or -1."""
    lt = scene.mixxer_lights
    it = by_uid(scene, uid)[1]
    if it is None or not (it.b0 + MIN_BLOCK - EPS <= B <= it.b1 - MIN_BLOCK + EPS):
        return -1
    d, e, ln = fields_of(it), it.b1, it.line
    g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        it.b1 = B
        uid2 = _new(lt, B, e, d, ln).uid
        _sort(lt)
    finally:
        _GUARD['on'] = g0
    _changed(scene)
    return uid2


def set_length(scene, uids, bars):
    """Blocks made `bars` bars long from where they start. -> how many changed."""
    n = 0
    lo, hi = SCM.song_bars(scene)
    for u in list(uids):
        it = by_uid(scene, u)[1]
        if it is None:
            continue
        b0 = float(it.b0)
        if abs(b0 - lo) < EPS and abs(b0 - round(b0)) > EPS:
            e = float(math.floor(b0 + EPS)) + float(bars)
        else:
            e = b0 + float(bars)
        e = min(e, hi)
        if abs(e - it.b1) < EPS or e - b0 < MIN_BLOCK - EPS:
            continue
        if set_range(scene, u, b0, e):
            n += 1
    return n


def set_fields(scene, uids, d):
    """Settings (a preset, a template, a pace ...) on blocks. -> how many."""
    n = 0
    g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        for u in uids:
            it = by_uid(scene, u)[1]
            if it is not None:
                _set_fields(it, d)
                n += 1
    finally:
        _GUARD['on'] = g0
    if n:
        _changed(scene)
    return n


def clear(scene):
    """Every light block and line goes (the rigs and their keys follow)."""
    lt = getattr(scene, 'mixxer_lights', None)
    if lt is None:
        return
    g0 = _GUARD['on']
    _GUARD['on'] = True
    try:
        lt.blocks.clear()
        lt.lines.clear()
        lt.groups.clear()
    finally:
        _GUARD['on'] = g0
    set_selection(scene, [], -1)
    set_line_selection(scene, [])
    _changed(scene)


def block_label_bars(b0, b1):
    return SCM.block_label_bars(b0, b1)


CLASSES = [MixxerLightLine, MixxerLightGroup, MixxerLightBlock, MixxerLights]


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    bpy.types.Scene.mixxer_lights = PointerProperty(type=MixxerLights)


def unregister():
    try:
        del bpy.types.Scene.mixxer_lights
    except Exception:
        pass
    for c in reversed(CLASSES):
        try:
            bpy.utils.unregister_class(c)
        except Exception:
            pass
