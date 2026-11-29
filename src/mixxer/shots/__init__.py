"""Machine Shots for songs: the Machine Shot Lab camera moves (369 shots, sixteen review rounds), bundled with Mixxer.

  msk_kit/        the Machine Shots kit, as the add-on bundles it (Machine Shot Lab, kit 2026-10-15.1)
  library.json    every shot: code, title, description, category, length, the machine it was made on
  previews/       a 16-frame strip per shot (the moving previews)
  sample_job.py   builds shots in a background Blender and records the camera (never in your open file)
  sampler.py      starts that job from Mixxer and caches what it records
  retime.py       lays a recorded shot on the song's bars: the shot's keys follow the song's tempo
  beatlights.py   the hidden beat lights of round 16, levels per frame from the beat or a stem's hits

This module itself has no Blender imports, so retime / beatlights run in plain Python tests too.
"""
import json
import math
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
PREVIEWS = os.path.join(HERE, 'previews')
KIT_VERSION = '2026-10-15.1'
_LIB = {}


def library():
    if not _LIB:
        try:
            with open(os.path.join(HERE, 'library.json'), encoding='utf-8') as f:
                d = json.load(f)
        except (OSError, ValueError):
            d = dict(shots=[], categories=[], preview=dict(frames=16))
        for s in d['shots']:
            s['bpm'] = tempo_of(s)
        _LIB.update(d)
        _LIB['by_code'] = {s['code']: s for s in d['shots']}
    return _LIB


def shot(code):
    return library()['by_code'].get(code)


def categories():
    return [(c[0], c[1], c[2]) for c in library()['categories']]


def tempo_of(s):
    """The tempo a shot was cut to (music shots: M120-3 is 120 bpm; some cut shots say so in their description),
    else None."""
    if s.get('tempo'):
        return float(s['tempo'])
    m = re.search(r'(\d{2,3}) bpm', s.get('desc', ''))
    return float(m.group(1)) if m else None


def label(code):
    s = shot(code)
    return '%s  %s' % (code, s['title']) if s else code


# shots that suit each kind of section, mostly free moves (Shift-click, the + button's suggestions, the Suggested tab;
# Auto Shots used them where none of your favourites fitted until v21, now SYNC_AUTO below): the first that is in the
# library is used first, the rest in turn
AUTO = {
    'Intro': ['O7', 'A36-1', 'O1', 'A8', 'T1', 'O3'],
    'Verse': ['A36-1', 'O1', 'A36-2', 'O6', 'A8', 'A39-1'],
    'Build': ['O4', 'T4', 'A26-1', 'A40', 'O6', 'A27-2'],
    'Drop': ['M120-16', 'A38-3', 'M240-9', 'A50', 'C15-10', 'A39-4', 'M120-11', 'A24-6'],
    'Main': ['A38-3', 'A39-4', 'C15-10', 'A50', 'M120-5'],
    'Groove': ['A36-2', 'A39-1', 'A46', 'O1'],
    'Break': ['T1', 'P7a', 'O9', 'A21', 'X1'],
    'Bridge': ['O9', 'A21', 'X4', 'T2'],
    'Chorus': ['A38-3', 'A39-4', 'M120-16', 'A50'],
    'Outro': ['P3', 'A35', 'O8', 'T4'],
}
AUTO_ALL = set(c for v in AUTO.values() for c in v)
# how frantic each of those shots is: calm drifts and turntables, chase orbits and helixes, whips, snaps and cuts.
# Feel-based timing picks a section's shot from its label's shots by the section's intensity as well
AUTO_TIER = {
    'O7': 'low', 'O1': 'low', 'A8': 'low', 'T1': 'low', 'O6': 'low', 'T4': 'low', 'P7a': 'low', 'O9': 'low',
    'A21': 'low', 'X1': 'low', 'X4': 'low', 'T2': 'low', 'P3': 'low',
    'A36-1': 'mid', 'O3': 'mid', 'A36-2': 'mid', 'O4': 'mid', 'A39-4': 'mid', 'O8': 'mid',
    'A39-1': 'high', 'A26-1': 'high', 'A40': 'high', 'A27-2': 'high', 'M120-16': 'high', 'A38-3': 'high',
    'M240-9': 'high', 'A50': 'high', 'C15-10': 'high', 'M120-11': 'high', 'A24-6': 'high', 'M120-5': 'high',
    'A46': 'high', 'A35': 'high',
}
_NEXT_TIER = {'low': ('low', 'mid', 'high'), 'mid': ('mid', 'low', 'high'), 'high': ('high', 'mid', 'low')}


def auto_pick(label, tier, k, have=None):
    """Auto Shots by intensity: the k-th shot (taking turns) among the label's shots of this tier ('low', 'mid',
    'high'); a label with none of that tier takes the nearest tier's, then any label's shots of the tier.
    have(code): the shots in the library (default: all)."""
    ok = have or (lambda c: True)
    pool = [c for c in AUTO.get(label, AUTO['Main']) if ok(c)]
    for t in _NEXT_TIER.get(tier, ('mid', 'low', 'high')):
        cand = [c for c in pool if AUTO_TIER.get(c, 'mid') == t]
        if cand:
            if t != tier:               # none of the tier in this label: borrow the tier's shots from the others
                other = []
                for lab in ('Drop', 'Main', 'Chorus', 'Build', 'Groove', 'Verse', 'Intro', 'Break', 'Bridge',
                            'Outro'):
                    other += [c for c in AUTO[lab] if ok(c) and AUTO_TIER.get(c) == tier and c not in other]
                if other:
                    cand = other
            return cand[int(k) % len(cand)]
    return pool[int(k) % len(pool)] if pool else ''


# ====================================================================================== Auto Shots on the beat
# v21: where none of your favourites fits a stretch, Auto Shots takes the music shots of its pace (each cut to a tempo
# and laid On the Beat, so its cuts, snaps and whips land on the song's beats, tempo maps included): the section's own
# first, then the pace's others in turn. The free moves of AUTO above (orbits, cranes, pushes: they start on a bar line
# but don't follow the beat) are left to Shift-click and the + button's suggestions; Auto Shots only places cameras on
# the beat. No hidden-light shots here: the stretch's lights stay as Auto Shots sets them.
SYNC_AUTO = {
    0: {'*': ['M60-6', 'M60-2', 'M60-8', 'M60-9', 'M60-3', 'M60-7', 'M60-5'],
        'Intro': ['M60-6', 'M60-5', 'M60-2'], 'Outro': ['M60-5', 'M60-6', 'M60-2'],
        'Break': ['M60-6', 'M60-2', 'M60-8'], 'Bridge': ['M60-6', 'M60-9', 'M60-5'],
        'Build': ['M60-10', 'M60-9', 'M60-8'], 'Verse': ['M60-6', 'M60-8', 'M60-2']},
    1: {'*': ['M120-11', 'C15-10', 'M120-6', 'M120-3', 'M120-10', 'C15-11', 'M120-5', 'M120-7', 'M120-8'],
        'Build': ['M120-9', 'M120-10', 'M120-3'], 'Drop': ['M120-8', 'C15-11', 'M120-6', 'C15-10'],
        'Main': ['C15-10', 'M120-6', 'M120-10', 'M120-8'], 'Chorus': ['M120-6', 'C15-10', 'M120-8'],
        'Verse': ['M120-3', 'M120-11', 'C15-10'], 'Groove': ['M120-11', 'C15-10', 'M120-3'],
        'Intro': ['M120-11', 'M120-5', 'M120-7'], 'Break': ['M120-5', 'M120-11', 'M120-7'],
        'Bridge': ['M120-5', 'M120-11', 'M120-7'], 'Outro': ['M120-5', 'M120-7', 'M120-11']},
    2: {'*': ['M240-3', 'M240-4', 'M240-7', 'M240-9', 'M240-5', 'M240-6', 'M240-10', 'M240-12'],
        'Build': ['M240-8', 'M240-14', 'M240-5'], 'Drop': ['M240-3', 'M240-9', 'M240-4', 'M240-7'],
        'Main': ['M240-3', 'M240-4', 'M240-7', 'M240-9'], 'Chorus': ['M240-7', 'M240-3', 'M240-4'],
        'Groove': ['M240-4', 'M240-9', 'M240-3'], 'Intro': ['M240-5', 'M240-4'], 'Outro': ['M240-6', 'M240-5']},
}


def sync_pool(label, cls):
    """The music shots Auto Shots takes on a stretch of this section label and pace (0 calm, 1 medium, 2 fast) when
    none of your favourites fits: the label's own first, then the pace's others."""
    t = SYNC_AUTO.get(max(0, min(2, int(cls))), SYNC_AUTO[1])
    first = list(t.get((label or '').title(), []))
    return first + [c for c in t['*'] if c not in first]


def shot_beats(code):
    """How many beats of its own tempo a music shot runs (192 frames at 240 BPM: 32; the ping-pong ones 30 or 45),
    or None for a shot cut to no tempo."""
    db = design_bars(code)
    return 4.0 * db if db else None


# ====================================================================================== favourites
# your favourite shots (a star on every shot in the Shots view and the Shot Library): one list for every song, kept in
# Mixxer's own folder; the seven music shots below to start with (the beat cuts and hidden-light shots you picked)
FAV_DEFAULT = ('M240-37', 'M120-19', 'M120-18', 'M240-3', 'M240-4', 'M60-3', 'M60-2')
_FAV = {}


def fav_path():
    """Where the favourites are kept (MX_FAV_FILE: somewhere else, for tests)."""
    return os.environ.get('MX_FAV_FILE') or os.path.expanduser(
        '~/Library/Application Support/Mixxer/favourite_shots.json')


def favourites():
    """The starred shots in the order they were starred (the seven to start with until you change them)."""
    p = fav_path()
    try:
        mt = os.path.getmtime(p)
    except OSError:
        mt = None
    if _FAV.get('key') == (p, mt):
        return list(_FAV['codes'])
    codes = list(FAV_DEFAULT)
    if mt is not None:
        try:
            with open(p, encoding='utf-8') as f:
                d = json.load(f)
            codes = [str(c) for c in d.get('codes', []) if isinstance(c, str)]
        except (OSError, ValueError, AttributeError):
            codes = list(FAV_DEFAULT)
    _FAV.clear()
    _FAV.update(key=(p, mt), codes=codes)
    return list(codes)


def is_favourite(code):
    return code in favourites()


def set_favourite(code, on=True):
    """Star (on) or unstar a shot. -> the favourites now."""
    codes = favourites()
    if on and code not in codes:
        codes.append(code)
    elif not on and code in codes:
        codes.remove(code)
    else:
        return codes
    p = fav_path()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump({'version': 1, 'codes': codes}, f, indent=1)
    os.replace(tmp, p)
    _FAV.clear()
    return codes


# ====================================================================================== Auto Shots by pace
# the light patterns the hidden-light music shots were made with (round 15 and 16), as Mixxer's Beat Lights
SHOT_LIGHTS = {
    'M120-13': 'CHASE', 'M120-14': 'TUBES', 'M120-16': 'FLASH', 'M120-17': 'CHASE', 'M120-18': 'TUBES',
    'M120-19': 'HALO', 'M120-20': 'DRUMS', 'M120-21': 'SIDES',
    'M240-30': 'FLASH', 'M240-31': 'CHASE', 'M240-32': 'TUBES', 'M240-34': 'FLASH', 'M240-35': 'CHASE',
    'M240-36': 'TUBES', 'M240-37': 'HALO', 'M240-38': 'DRUMS', 'M240-39': 'SIDES',
    'M60-12': 'CHASE', 'M60-13': 'TUBES', 'M60-15': 'FLASH', 'M60-16': 'CHASE', 'M60-17': 'TUBES',
    'M60-18': 'HALO', 'M60-19': 'DRUMS', 'M60-20': 'SIDES'}
FAMILY_TEMPOS = (60.0, 120.0, 240.0)      # calm, medium, fast
PACES = ('calm', 'medium', 'fast')
CALM_LABELS = ('Intro', 'Break', 'Outro', 'Bridge')
FAST_LABELS = ('Drop', 'Build')
CALM_BELOW, FAST_FROM = 0.36, 0.66        # the intensity bands (the same as Compare with your ears)
_TIER_PACE = {'low': 0, 'mid': 1, 'high': 2}


def pace_class(label, intensity=None, factor=1.0):
    """A stretch's pace: 0 calm (the 60 BPM shots), 1 medium (120), 2 fast (240). With its intensity measured, that
    decides (under 0.36 calm, from 0.66 fast; a drop is never calm); without it the section's label does (intros,
    breaks, outros, bridges calm; drops and builds fast; the rest medium). Felt in half time: one step calmer; in
    double time: one step faster."""
    lab = (label or '').title()
    if intensity is None:
        c = 0 if lab in CALM_LABELS else (2 if lab in FAST_LABELS else 1)
    else:
        c = 0 if float(intensity) < CALM_BELOW else (2 if float(intensity) >= FAST_FROM else 1)
        if lab == 'Drop' and c == 0:
            c = 1
    f = float(factor or 1.0)
    if f < 0.75:
        c -= 1
    elif f > 1.5:
        c += 1
    return max(0, min(2, c))


def shot_class(code):
    """A shot's pace: a music shot's from its designed tempo (the nearest of 60, 120 and 240 BPM in octaves), another
    shot's from how frantic Auto Shots rates it (AUTO_TIER; medium when it isn't rated)."""
    s = shot(code)
    if s is None:
        return 1
    t = s.get('bpm')
    if t:
        return min(range(3), key=lambda i: abs(math.log2(float(t) / FAMILY_TEMPOS[i])))
    return _TIER_PACE.get(AUTO_TIER.get(code, 'mid'), 1)


def pace_pool(cls, favs, prefer=True, only=False, fallback=()):
    """The shots Auto Shots takes turns with on a stretch of pace cls: the favourites of that pace. With none of
    that pace: `only` takes the favourites of the nearest pace, `prefer` the fallback (Auto Shots: none, and then the
    music shots of the pace, sync_pool). Neither option: the fallback."""
    favs = [c for c in favs if shot(c) is not None]
    if not (prefer or only) or not favs:
        return list(fallback) if not only or not favs else []
    mine = [c for c in favs if shot_class(c) == cls]
    if mine:
        return mine
    if only:
        for d in (1, 2):
            near = [c for c in favs if abs(shot_class(c) - cls) == d]
            if near:
                return near
        return favs
    return list(fallback)


def take_turn(pool, k, avoid=()):
    """The k-th shot of a pool, taking turns, skipping those in `avoid` (the one before it) when it can."""
    if not pool:
        return ''
    for j in range(len(pool)):
        c = pool[(int(k) + j) % len(pool)]
        if c not in avoid:
            return c
    return pool[int(k) % len(pool)]


def design_bars(code):
    """How many 4/4 bars a music shot was cut to (192 frames at 240 BPM: 8), or None."""
    s = shot(code)
    if s is None or not s.get('bpm'):
        return None
    return float(s.get('frames', 90)) / 24.0 * float(s['bpm']) / 240.0


def tempo_changes(segs, min_bars=4.0, ratio=1.08):
    """Where the tempo really changes: segs [(bar position, bpm)] of a tempo map, in order (each runs to the next).
    A part shorter than min_bars joins the neighbour nearest in tempo; then neighbours within `ratio` of each other
    are one. -> [bar positions] (the first part's start left out)."""
    parts = [[float(b), float(v), 0.0] for b, v in segs if v and v > 0]
    if len(parts) < 2:
        return []
    for i in range(len(parts)):
        parts[i][2] = (parts[i + 1][0] - parts[i][0]) if i + 1 < len(parts) else float('inf')
    oct_ = lambda a, b: abs(math.log2(a / b))
    changed = True
    while changed and len(parts) > 1:
        changed = False
        for i, p in enumerate(parts):
            if p[2] >= min_bars - 1e-6:
                continue
            prv = parts[i - 1] if i > 0 else None
            nxt = parts[i + 1] if i + 1 < len(parts) else None
            if nxt is not None and (prv is None or oct_(p[1], nxt[1]) < oct_(p[1], prv[1])):
                nxt[0] = p[0]
                nxt[2] += p[2]
            else:
                prv[2] += p[2]
            parts.pop(i)
            changed = True
            break
    out = [parts[0]]
    for p in parts[1:]:
        q = out[-1]
        if max(p[1], q[1]) / min(p[1], q[1]) <= ratio:
            # one tempo: the longer part's tempo stands for both
            if p[2] > q[2]:
                q[1] = p[1]
            q[2] += p[2]
        else:
            out.append(p)
    return [p[0] for p in out[1:]]


def split_parts(spans, cuts=(), every=8.0, min_bars=4.0):
    """Auto Shots' stretches: spans [(b0, b1, payload)] (the sections, in bars) cut at the bar positions `cuts` (the
    tempo changes) and every `every` bars of each piece (0: never), counted from its first whole bar line (a song
    that starts in a pickup bar: from bar 1, so the cameras change on the phrases); a piece shorter than min_bars at
    the end joins the one before. -> [(b0, b1, payload)]."""
    out = []
    for b0, b1, pay in spans:
        pts = sorted(c for c in cuts if b0 + min_bars - 1e-6 <= c <= b1 - min_bars + 1e-6)
        edges = [b0] + pts + [b1]
        for a, e in zip(edges[:-1], edges[1:]):
            if every and every > 0:
                k = math.ceil(a - 1e-6) + every
                cur = a
                while k < e - min_bars + 1e-6:
                    out.append((cur, float(k), pay))
                    cur = float(k)
                    k += every
                out.append((cur, e, pay))
            else:
                out.append((a, e, pay))
    return out


def around_yours(parts, spans):
    """Auto Shots' stretches [(b0, b1, ...)] moved so that none starts inside one of your own cameras (spans): the
    latest-starting camera is the one on, so one starting there would hide the rest of yours. Such a start moves to
    the end of your camera and the stretch before runs on under it (still there when you move or delete yours); a
    stretch that is all under yours goes. -> the stretches."""
    out = []
    for p in parts:
        a, e = float(p[0]), float(p[1])
        a2, moved = a, True
        while moved:
            moved = False
            for m0, m1 in spans:
                if m0 + 1e-4 < a2 < m1 - 1e-4:
                    a2, moved = m1, True
        if a2 > a + 1e-4:
            if out:
                q = out[-1]
                out[-1] = (q[0], min(max(a2, float(q[1])), e)) + tuple(q[2:])
            if a2 >= e - 1e-4:
                continue
        out.append((a2, e) + tuple(p[2:]))
    return out
