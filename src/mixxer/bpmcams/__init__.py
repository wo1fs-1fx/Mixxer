"""BPM Cameras: the Music Catalogue from the Machine Shot Lab, 35 camera shots built from a song's own beats (version
1.3, approved over review rounds 17 to 20), bundled with Mixxer.

  beatloop.py          the engine, a verbatim copy of the lab's. Never edited here: a change is made and reviewed in
                       the lab first, bumps its VERSION and remakes the golden file (tests/test_bpmcams.py checks the
                       copy against tests/fixtures/beatloop_golden.json)
  music_catalog.json   the 35 shots: code, name, feel (best, beat, calm, crazy, fisheye), what it does, the tempos it
                       was turned down at, what it does at 85, 128 and 174 bpm, loop bars (verbatim)
  previews/            a 16-frame strip per shot (224 x 126 a frame), the format of the Machine Shots' previews

A BPM camera is a camera block on the camera lines (sectioncams.py) with a catalogue code and an energy (0 to 1.5): it
is built from the song's beats for its own bars, so it fits any tempo, follows tempo changes and tempo maps (7/8 and
3/4 bars too), and every change in motion lands on a beat. No retiming, Bars per Lap or loop handle: the beats are the
timing. Mixxer never reads the lab at run time. No Blender imports here, so the plain tests run it too.
"""
import json
import math
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
PREVIEWS = os.path.join(HERE, 'previews')
ENGINE_VERSION = '1.3'                                    # the Music Catalogue as approved (round 20)
ENGINE_MD5 = '9d7e3fe1063eb200b2e466db4e1c9b16'           # beatloop.py
CATALOG_MD5 = '96556a1c796583596c815a9fe38ddb62'          # music_catalog.json
PREFIX = 'BPM:'           # a BPM camera's code where it could be taken for a Machine Shot's (the favourites file, a
                          # tile dragged from the library): the six best-of shots share their codes with Machine Shots
GROUPS = [('ALL', 'All', 'Every BPM camera'),
          ('FAV', 'Favourites', 'Your starred BPM cameras'),
          ('BEST', 'Best', 'Your favourite music shots, rebuilt from the beats'),
          ('BEAT', 'Beat', 'Snaps, whips and cuts on every beat'),
          ('CALM', 'Calm', 'Small moves on the beat, holding between'),
          ('CRAZY', 'Crazy', 'Slingshots, rolls, dives and blasts on the beat'),
          ('FISHEYE', 'Fisheye', 'A full-frame fisheye on the beat (renders in Cycles only)')]
FEEL_OF = {'BEST': 'best', 'BEAT': 'beat', 'CALM': 'calm', 'CRAZY': 'crazy', 'FISHEYE': 'fisheye'}
ENERGY_MAX = 1.5
_CAT = {}
_PLANS = {}               # plan cache: key -> Plan (the last PLANS_MAX)
_ORDER = []
PLANS_MAX = 256
_SUBJ = {}
_LOOP = {}


# ====================================================================================== the engine and the list
def engine():
    """The engine (beatloop.py, the lab's copy)."""
    from . import beatloop
    return beatloop


def catalog():
    """The catalogue: {'version', 'shots': [...], 'by_code': {code: shot}}."""
    if not _CAT:
        try:
            with open(os.path.join(HERE, 'music_catalog.json'), encoding='utf-8') as f:
                d = json.load(f)
        except (OSError, ValueError):
            d = dict(version='', shots=[])
        _CAT.update(d)
        _CAT['by_code'] = {s['code']: s for s in d.get('shots', [])}
    return _CAT


def shots():
    return list(catalog().get('shots', []))


def codes():
    return [s['code'] for s in shots()]


def shot(code):
    """A shot of the catalogue ('MB15' or 'BPM:MB15'), an Eduard camera ('ED6', eduard.py: Auto Shots' Eduard
    timing places them; not in the library), or None."""
    if not code:
        return None
    c = strip(code)
    return catalog()['by_code'].get(c) or _ed().shot(c)


def _ed():
    from . import eduard
    return eduard


def is_eduard(code):
    """An Eduard camera's code ('ED6')."""
    return bool(code) and _ed().is_ed(strip(code))


def strip(code):
    """'BPM:MB15' -> 'MB15' (a plain code stays as it is)."""
    code = str(code or '')
    return code[len(PREFIX):] if code.startswith(PREFIX) else code


def is_bpm(code):
    """A code with the BPM Cameras' prefix ('BPM:MB15'): a tile dragged from the library's BPM Cameras."""
    return bool(code) and str(code).startswith(PREFIX) and shot(code) is not None


def name(code):
    s = shot(code)
    return s['name'] if s else strip(code)


def label(code):
    """'MB15  Slingshot' (a fisheye shot whose name doesn't say so: '... (fisheye)')."""
    s = shot(code)
    if s is None:
        return strip(code)
    fe = s.get('feel') == 'fisheye' and 'fisheye' not in s['name'].lower()
    return '%s  %s%s' % (s['code'], s['name'], ' (fisheye)' if fe else '')


def what(code):
    s = shot(code)
    return s.get('what', '') if s else ''


def is_fisheye(code):
    """True for the MF shots: a panoramic fisheye camera, which Blender renders in Cycles only."""
    s = shot(code)
    if s is None or s.get('feel') == 'eduard':
        return False
    try:
        return bool(engine().needs_cycles(s['code']))
    except Exception:
        return s.get('feel') == 'fisheye'


def group_of(code):
    s = shot(code)
    f = (s or {}).get('feel', '')
    return next((k for k, v in FEEL_OF.items() if v == f), 'ALL')


def entries(group='ALL', favs=()):
    """The shots of a library group, in catalogue order (Favourites: in the order they were starred)."""
    if group == 'FAV':
        return [shot(c) for c in favs if shot(c) is not None]
    feel = FEEL_OF.get(group)
    return [s for s in shots() if feel is None or s.get('feel') == feel]


def search(q):
    """The shots whose code, name, feel or what it does has every word of q."""
    words = str(q or '').lower().split()
    out = []
    for s in shots():
        hay = ' '.join([s['code'], s['name'], s.get('feel', ''), s.get('what', ''), ' '.join(s.get('at', []))]).lower()
        if all(w in hay for w in words):
            out.append(s)
    return out


# ====================================================================================== tempo
def band(bpm):
    """The review's tempo band of a tempo: '085' (up to about 105 bpm), '128' (to about 150), '174' (faster)."""
    bpm = float(bpm or 120.0)
    return '085' if bpm < 105.0 else '128' if bpm < 150.0 else '174'


def dropped(code, bpm):
    """True where the user turned the shot down in review (Auto never picks it there; by hand it still works)."""
    s = shot(code)
    return bool(s) and band(bpm) in [str(x).zfill(3) for x in (s.get('drop') or [])]


def _secs(v):
    return ('%.2f s' % v) if v < 2.5 else ('%.1f s' % v)


def tempo_text(code, bpm, bpb=4):
    """What the shot does at this tempo: its review line for the tempo band (85, 128 or 174 bpm) with the times
    worked out at bpm ('a cut every beat (0.34 s)')."""
    s = shot(code)
    if s is None or not s.get('at'):
        return ''
    b = int(band(bpm))
    line = next((x for x in s['at'] if x.startswith('%d bpm:' % b)), s['at'][0])
    txt = line.split(':', 1)[1].strip() if ':' in line else line
    beat = 60.0 / max(float(bpm), 1.0)

    def sub(m):
        n = int(m.group(1)) if m.group(1) else 1
        unit = m.group(2)
        v = n * beat * (max(1, int(bpb)) if unit.startswith('bar') else 1)
        return 'every %s%s (%s)' % (m.group(1) or '', unit, _secs(v))
    return re.sub(r'every (\d+ )?(beats?|bars?) \(([\d.]+) s\)', sub, txt)


def natural_loop(code, bpm):
    """Bars in one loop of the shot at a steady tempo (most: 4): a camera of whole loops plays round seamlessly."""
    if is_eduard(code):                             # (an Eduard camera is one move: no loop)
        return 2.0
    key = (strip(code), int(round(float(bpm))))
    if key not in _LOOP:
        try:
            _LOOP[key] = float(engine().natural_loop(key[0], bpm=max(30.0, float(bpm))))
        except Exception:
            _LOOP[key] = 4.0
    return _LOOP[key]


# ====================================================================================== the song's beats
def beats_for(bt, downs, bpb, t0, t1, steady=(0.0, 120.0)):
    """The song's beats for a camera from t0 to t1 (seconds on the song's clock): (beat times from its first beat at or
    after t0 to the beat that closes its last one: t1 when that is a beat, else the beat after it; the bar lines among
    them as plain ints counted from its first beat). bt: the song's beat times, downs: its bar lines (indices into
    bt, a tempo map's too); beats before the first or after the last go on at the nearest beat's length, with a bar
    line every bar's beats. Without beats (fewer than two): a steady grid, steady = (bar 1's downbeat time, bpm)."""
    import bisect
    bt = [float(x) for x in bt]
    q = max(1, int(bpb))
    tol = 1e-4
    t0, t1 = float(t0), float(t1)
    if len(bt) < 2:                                   # a steady grid (no beat list): its own beats
        beat0, bpm = float(steady[0]), max(float(steady[1]), 1.0)
        spb = 60.0 / bpm
        k0 = int(math.ceil((t0 - beat0) / spb - tol / spb))
        k1 = max(k0 + 1, int(math.ceil((t1 - beat0) / spb - tol / spb)))
        return [beat0 + k * spb for k in range(k0, k1 + 1)], [k - k0 for k in range(k0, k1) if k % q == 0]
    downs = sorted(set(int(x) for x in downs))
    d0, dn = bt[1] - bt[0], bt[-1] - bt[-2]
    n_pre = int(math.ceil((bt[0] - t0) / d0 + 1e-6)) if t0 < bt[0] - tol else 0
    n_post = int(math.ceil((t1 - bt[-1]) / dn + 1e-6)) + 1 if t1 > bt[-1] - tol else 0
    ext = [bt[0] - k * d0 for k in range(n_pre, 0, -1)] + bt + [bt[-1] + k * dn for k in range(1, n_post + 1)]
    marks = set(i + n_pre for i in downs)
    if downs:
        first, last = downs[0] + n_pre, downs[-1] + n_pre
        k = first - q
        while k >= 0:
            marks.add(k)
            k -= q
        step = max(1, (downs[-1] - downs[-2]) if len(downs) >= 2 else q)
        k = last + step
        while k < len(ext):
            marks.add(k)
            k += step
    else:
        marks |= set(range(0, len(ext), q))
    i0 = bisect.bisect_left(ext, t0 - tol)
    i1 = max(i0 + 1, bisect.bisect_left(ext, t1 - tol))
    i0, i1 = min(i0, len(ext) - 2), min(i1, len(ext) - 1)
    return ext[i0:i1 + 1], [i - i0 for i in sorted(marks) if i0 <= i < i1]


# ====================================================================================== keys
def key_times(cuts, F0b, Fa, Fb):
    """A BPM camera's keys on scene frames Fa..Fb (inside its own frames from F0b, its plan frame 1), as Mixxer's
    retime.section_keys: every half frame from a quarter frame before Fa to half a frame after Fb, plus a key a quarter
    frame after the last one before each cut; the old set-up's last key Constant, so with motion blur (Center or Start)
    no frame shows two set-ups. cuts: the plan's (plan frames). -> [(scene frame, plan frame to take the camera from,
    constant)]: a key between the old set-up's last key and its cut takes the new set-up as it starts (the cut
    frame's): the plan holds the old set-up up to the cut."""
    import bisect
    cs = sorted(int(c) + int(F0b) - 1 for c in cuts)
    cutset = set(cs)
    tau, const = [Fa - 0.25], [False]
    for F in range(int(Fa), int(Fb) + 1):
        tau += [float(F), F + 0.5]
        const += [False, False]
        last = F == Fb
        if last or (F + 1) in cutset:
            const[-1] = True
            if not last:
                tau.append(F + 0.75)
                const.append(False)
    out = []
    for t, c in zip(tau, const):
        pf = t - F0b + 1.0
        j = bisect.bisect_right(cs, t)
        if j < len(cs) and cs[j] - 0.5 < t < cs[j]:
            pf = cs[j] - F0b + 1.0
        out.append((float(t), float(pf), bool(c)))
    return out


def view_quat(look, roll, prev_up=None):
    """A camera looking along `look` with a level horizon, then turned `roll` degrees about its view; looking almost
    straight down it keeps the last key's level up (prev_up), as the lab's beatloop_blender.key_camera.
    -> ((w, x, y, z), its level up) in the frame `look` is given in."""
    def dot(a, b):
        return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]

    def cross(a, b):
        return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])

    def unit(a):
        n = math.sqrt(dot(a, a))
        return (a[0] / n, a[1] / n, a[2] / n) if n > 1e-12 else (0.0, 0.0, 0.0)

    def rej(a, d):                                    # a without its part along d
        k = dot(a, d)
        return (a[0] - d[0] * k, a[1] - d[1] * k, a[2] - d[2] * k)

    d = unit(look)
    if d == (0.0, 0.0, 0.0):
        d = (1.0, 0.0, 0.0)
    up0 = rej((0.0, 0.0, 1.0), d)
    if math.sqrt(dot(up0, up0)) < 0.25 and prev_up is not None:
        up0 = rej(tuple(prev_up), d)
    if math.sqrt(dot(up0, up0)) < 1e-6:               # straight down on the first key: up toward the front
        up0 = rej((1.0, 0.0, 0.0), d)
    up0 = unit(up0)
    right0 = cross(d, up0)
    ph = math.radians(float(roll))
    c, s = math.cos(ph), math.sin(ph)
    up = unit((up0[0] * c + right0[0] * s, up0[1] * c + right0[1] * s, up0[2] * c + right0[2] * s))
    r = unit(cross(d, up))
    b = (-d[0], -d[1], -d[2])                         # the camera looks down its -Z: columns right, up, -view
    m00, m01, m02 = r[0], up[0], b[0]
    m10, m11, m12 = r[1], up[1], b[1]
    m20, m21, m22 = r[2], up[2], b[2]
    tr = m00 + m11 + m22
    if tr > 0.0:
        k = 0.5 / math.sqrt(tr + 1.0)
        q = (0.25 / k, (m21 - m12) * k, (m02 - m20) * k, (m10 - m01) * k)
    elif m00 > m11 and m00 > m22:
        k = 2.0 * math.sqrt(1.0 + m00 - m11 - m22)
        q = ((m21 - m12) / k, 0.25 * k, (m01 + m10) / k, (m02 + m20) / k)
    elif m11 > m22:
        k = 2.0 * math.sqrt(1.0 + m11 - m00 - m22)
        q = ((m02 - m20) / k, (m01 + m10) / k, 0.25 * k, (m12 + m21) / k)
    else:
        k = 2.0 * math.sqrt(1.0 + m22 - m00 - m11)
        q = ((m10 - m01) / k, (m02 + m20) / k, (m12 + m21) / k, 0.25 * k)
    if q[0] < 0.0:
        q = (-q[0], -q[1], -q[2], -q[3])
    return q, up0


# ====================================================================================== building
def bpm_subject(size):
    """The engine's subject for Mixxer's box (length along its front, width, height; m): framed as reviewed (scale 1)
    for a box like the review machines' (half the diagonal 1.6 to 3.6 m), grown from those ends outside it."""
    key = tuple(round(float(v), 4) for v in size)
    s = _SUBJ.get(key)
    if s is None:
        L, W, H = (max(float(v), 0.05) for v in key)
        R = 0.5 * math.sqrt(L * L + W * W + H * H)
        sc = R / 1.6 if R < 1.6 else R / 3.6 if R > 3.6 else 1.0
        s = engine().Subject((L, W, H), scale=sc)
        if len(_SUBJ) > 32:
            _SUBJ.clear()
        _SUBJ[key] = s
    return s


def make_grid(times, downs, bpb=4):
    """The engine's grid for a camera: beat times (s, on the song's clock; times[0] its first beat) and the bar lines
    among them as plain ints counted from its first beat (from_beats reads anything else as a time)."""
    BL = engine()
    return BL.Grid.from_beats([float(t) for t in times], downbeats=[int(d) for d in downs],
                              beats_per_bar=max(1, int(bpb)))


def plan(code, times, downs, bpb, size, fps, energy, origin, frames, ctx=None):
    """A BPM camera's plan (cached): shot `code` built on the beats `times` with bar lines `downs` round a subject of
    `size`, at `energy`, plan frame 1 on the song time `origin`, `frames` frames long. An Eduard camera: his move
    (eduard.plan) on those frames, ctx its section (kind, where it starts in it, the bar's length, its seed)."""
    code = strip(code)
    ed = _ed().is_ed(code)
    key = (code, round(float(energy), 4), tuple(round(float(t), 6) for t in times), tuple(int(d) for d in downs),
           int(bpb), tuple(round(float(v), 4) for v in size), float(fps), round(float(origin), 6), int(frames),
           tuple(sorted((k, round(v, 6) if isinstance(v, float) else v) for k, v in (ctx or {}).items()))
           if ed else None)
    p = _PLANS.get(key)
    if p is not None:
        return p
    if ed:
        p = _ed().plan(code, size, float(fps), int(frames), max(0.0, min(ENERGY_MAX, float(energy))), ctx)
        _PLANS[key] = p
        _ORDER.append(key)
        while len(_ORDER) > PLANS_MAX:
            _PLANS.pop(_ORDER.pop(0), None)
        return p
    BL = engine()
    g = make_grid(times, downs, bpb)
    p = BL.build(code, g, bpm_subject(size), fps=float(fps), energy=max(0.0, min(ENERGY_MAX, float(energy))),
                 origin=float(origin), frames=int(frames))
    _PLANS[key] = p
    _ORDER.append(key)
    while len(_ORDER) > PLANS_MAX:
        _PLANS.pop(_ORDER.pop(0), None)
    return p


def clear_cache():
    _PLANS.clear()
    del _ORDER[:]


def beat_weight(plan, f, kind):
    """How strong a hit is for the lights: cuts, the downbeat's and beat 4's at full, the other beats' 0.6."""
    if kind == 'cut':
        return 1.0
    g = plan.grid
    try:
        b = g.beat(g.clock0 + (float(f) - 1.0) / plan.fps)
        i, u = g.bar_at(round(b))
        pos = int(round(u))
    except Exception:
        return 0.6
    return 1.0 if pos in (0, 3) else 0.6


def hits(plan):
    """[(plan frame, kind)]: the plan's hits on the block (a hit past n + 0.5 is the loop's copy of one at its
    start: taken at h - n), in order."""
    n = plan.n
    out = []
    for h, k in plan.hits:
        f = float(h) - n if float(h) > n + 0.5 else float(h)
        out.append((f, k))
    return sorted(out)


# ====================================================================================== Auto Shots
# by Mixxer's pace (shots.pace_class: 0 calm, 1 medium, 2 fast); the label's own first; with Cycles the fisheye ones join
AUTO_PACE = {
    0: ['MB9', 'MB10', 'MB21', 'M60-2', 'M60-3'],
    1: ['C15-10', 'MB2', 'MB3', 'MB6', 'MB8', 'M240-4'],
    2: ['M240-3', 'M240-9', 'MB8', 'MB15', 'MB16b', 'MB17', 'MB18', 'MB19', 'MB20', 'MB7'],
}
AUTO_FISHEYE = {0: ['MF13'], 1: ['MF1', 'MF4', 'MF5', 'MF9'],
                2: ['MF2', 'MF3', 'MF6', 'MF7b', 'MF8', 'MF10', 'MF11', 'MF12', 'MF14']}
AUTO_LABEL = {'Build': ['MB17', 'MB19'], 'Drop': ['MB15', 'MB16b', 'M240-3']}


def pace_of(code):
    """A BPM camera's pace for Auto Shots and favourites: 0 calm, 1 medium, 2 fast (the first pool it is in)."""
    c = strip(code)
    for k in (0, 1, 2):
        if c in AUTO_PACE[k] or c in AUTO_FISHEYE[k]:
            return k
    return 1


def auto_pool(cls, label='Main', bpm=120.0, cycles=False, favs=(), prefer=True, only=False):
    """The BPM cameras Auto Shots takes turns with on a stretch of pace cls: your starred ones of that pace first
    (Prefer My Favourites; Only Use Favourites: nothing else, the nearest pace when none fits), then the label's own
    (builds MB17, MB19; drops MB15, MB16b, M240-3), then the pace's; never one turned down at this tempo, the
    fisheye ones only in Cycles."""
    ok = lambda c: shot(c) is not None and not dropped(c, bpm) and (cycles or not is_fisheye(c))
    favs = [strip(c) for c in favs if ok(strip(c))]
    mine = [c for c in favs if pace_of(c) == cls]
    if only and favs:
        if mine:
            return mine
        for d in (1, 2):
            near = [c for c in favs if abs(pace_of(c) - cls) == d]
            if near:
                return near
        return favs
    pool = AUTO_LABEL.get((label or 'Main').title(), []) + AUTO_PACE.get(cls, AUTO_PACE[1])
    if cycles:
        pool = pool + AUTO_FISHEYE.get(cls, [])
    pool = [c for c in pool if ok(c)]
    return list(dict.fromkeys((mine if prefer else []) + pool))
