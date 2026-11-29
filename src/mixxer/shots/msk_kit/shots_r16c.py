"""
shots_r16c.py - round 16, the last round: lights on the beat at 120, 240 and 60 bpm, from lights the camera can't see
(data in cuts_spec_r16.py).

No floor lamps and no spot lights (no pools on the floor, no cones). Every beat light is a soft panel: a Blender area
light, which never shows in the render, sitting high above the machine and outside its footprint, aimed in at it. The
camera only ever sees the light landing on the machine and the floor, and the panels' soft streaks in the paint.

Two hidden rigs per machine:
- the ring: soft panels on an oval above and round the machine, aimed in (flash, chase, halo, drums, sides);
- the tubes: long thin strips in four rows above and beside the machine, like a warehouse ceiling of fluorescent tubes.

Several of the light patterns follow the camera: on each beat they pick the panels by where the camera is (the side it
looks at, the side opposite it, the left or right of the frame), so the light is choreographed to the picture.
Every energy is keyed frame by frame (Constant), so each hit lands exactly on its beat frame.
"""
import math
import random
from mathutils import Vector, Matrix
import bpy
from . import shotlab as SL
from . import shots_r5 as R5
from . import shots_r9 as R9
from . import shots_r10 as R10
from . import shots_r11b as R11B
from . import shots_r12 as R12
from . import shots_r13 as R13
from . import shots_r14c as R14C
from . import shots_r15c as R15C
from . import cutcore as CC
from . import beatcore as BC
from . import cuts_spec_r16 as CS

ROUND = 16
SHOTS = {}
WHITE = R13.WARE_WHITE
KIND = R15C.KIND
FLICK = R15C.FLICK
COL = 'BEAT_LIGHTS'

# the hidden ring over each machine: count, oval half length / half width (outside the footprint), height, aim centre
# (machine frame) and aim spread along the length, panel size (along the ring, across), energy per panel at full
HALO = {'K': dict(n=16, a=3.4, b=2.5, h=5.2, aim=(0.0, 0.0, 1.2), spread=0.3, size=(1.0, 0.5), E=225.0),
        'S': dict(n=16, a=2.4, b=1.8, h=3.6, aim=(0.1, 0.0, 0.55), spread=0.2, size=(0.8, 0.4), E=117.0),
        'J': dict(n=16, a=4.6, b=2.9, h=5.0, aim=(0.4, 0.0, 1.0), spread=0.45, size=(1.0, 0.5), E=315.0)}
# the hidden tubes: x extent and count along the length, row offsets across (outer rows outside the footprint), height,
# tube length, energy per tube at full
TUBES = {'K': dict(x=2.7, nx=4, rows=(-2.4, -0.42, 0.42, 2.4), h=5.0, len=1.2, E=250.0, aim_z=1.2),
         'S': dict(x=1.8, nx=3, rows=(-1.6, -0.23, 0.23, 1.6), h=3.4, len=0.9, E=150.0, aim_z=0.55),
         'J': dict(x=3.9, nx=5, rows=(-2.8, -0.6, 0.6, 2.8), h=4.8, len=1.4, E=270.0, aim_z=1.0)}
# how bright each pattern drives the ring (x the panel energy): fewer panels at once burn brighter
GAIN = dict(flash=1.0, chase=2.2, halo=3.2, drums=1.5, sides=1.7)
# every panel stays on this low between the hits, so the machine still reads in the dark (the review stage is dimmed too)
BASE = dict(flash=0.15, chase=0.05, halo=0.08, drums=0.12, sides=0.08, tubes=0.06)
FLOOR = (0.85, 0.12)                                   # stage floor roughness, specular: matte, so the floor doesn't glare


def _shot(sid, title, machine, base, note, family='M', mb_pos='START', kind='iteration', frames=192, batch=None):
    def deco(fn):
        SHOTS[sid] = dict(id=sid, fn=fn, title=title, machine=machine, family=family, res=(1280, 720), group=None,
                          panel=None, props=(), mb_pos=mb_pos, was=base, status=kind, base=base, note=note, frames=frames,
                          batch=batch)
        return fn
    return deco


# ------------------------------------------------------------------------------------------------ the hidden rigs
def orient_along(L, M, q):
    """Aim area light L at q (machine frame), its long side (local X) along the machine's length."""
    P, Q = L.location.copy(), M.to_world(q)
    z = (P - Q).normalized()                        # area lights shine down their local -Z
    x = M.F - z * M.F.dot(z)
    if x.length < 1e-4:
        x = M.Lv - z * M.Lv.dot(z)
    x.normalize()
    y = z.cross(x)
    L.rotation_euler = Matrix((x, y, z)).transposed().to_euler()


def panel(M, name, p, q, size, along=False, color=WHITE):
    L = SL.area_light(name, M.to_world(p), M.to_world(q), 0.0, size[0], color=color, shape='RECTANGLE', col=COL)
    L.data.size_y = size[1]
    if along:
        orient_along(L, M, q)
    return L


def ring(M, kd, tag='Ring'):
    """The hidden ring: returns the lights and each one's angle round the machine (deg, machine frame)."""
    c = HALO[kd]
    out, angs = [], []
    for i in range(c['n']):
        th = math.radians(-90.0 + 360.0 * i / c['n'])
        p = (c['a'] * math.cos(th), c['b'] * math.sin(th), c['h'])
        q = (c['aim'][0] + c['spread'] * p[0], c['aim'][1], c['aim'][2])
        out.append(panel(M, f'L_{tag}{i}', p, q, c['size']))
        angs.append(math.degrees(math.atan2(p[1], p[0])))
    return out, angs


def tubes(M, kd):
    """The hidden tubes, and which of them carry the low light between hits (a diagonal spread over the rows)."""
    c = TUBES[kd]
    out, carriers = [], []
    xs = [-c['x'] + 2.0 * c['x'] * i / (c['nx'] - 1) for i in range(c['nx'])]
    for r, y in enumerate(c['rows']):
        outer = abs(y) > M.width / 2.0
        for j, x in enumerate(xs):
            q = (0.9 * x, 0.0, c['aim_z']) if outer else (x, 0.5 * y, 0.0)
            if (r + j) % 4 == 0:
                carriers.append(len(out))
            out.append(panel(M, f'L_Tube{r}{j}', (x, y, c['h']), q, (c['len'], 0.06), along=True))
    return out, carriers


# ------------------------------------------------------------------------------------------------ levels on the beat
def angdist(a, b):
    return abs(((a - b) + 180.0) % 360.0 - 180.0)


def nearest(angs, a):
    return min(range(len(angs)), key=lambda j: angdist(angs[j], a))


def around(angs, a, half):
    out = [j for j in range(len(angs)) if angdist(angs[j], a) <= half]
    return out or [nearest(angs, a)]


def env_flash(tau):
    return lambda i: 0.0 if i < 0 else math.exp(-i / tau)


def env_flick(hold, fade):
    def e(i):
        i = int(round(i))
        if i < 0:
            return 0.0
        if i < len(FLICK):
            return FLICK[i]
        t = i - len(FLICK) - hold
        return 1.0 if t < 0 else math.exp(-t / fade)
    return e


# Lights cost render time even when they are dim (every one is shaded and casts soft shadows on every pixel), but a
# light at exactly zero is skipped. So a light is switched right off when its own level falls below CULL, and the low
# light between hits is carried by every BASE_EVERY-th light (at that many times the level), not by all of them.
CULL = 0.03
BASE_EVERY = 4


def level_keys(lights, levels, n, E, base=0.0, carriers=None):
    """levels[i](f) -> 0..1 for light i; keyed frame by frame (Constant) with the cull and the base carriers (every
    BASE_EVERY-th light unless given)."""
    if base <= 0:
        carriers = set()
    elif carriers is None or BASE_EVERY == 1:
        carriers = set(range(0, len(lights), BASE_EVERY))
    carriers = set(carriers)
    b_on = base * len(lights) / max(1, len(carriers))
    peaks = []
    for i, L in enumerate(lights):
        lev = []
        for f in range(1, n + 2):
            v = levels[i](f)
            if v < CULL:
                v = 0.0
            if i in carriers:
                v = max(v, b_on)
            lev.append((f, v))
        R15C.key_levels(L.data, lev, E)
        peaks.append(max(v for _, v in lev))
    return peaks


def key_events(lights, events, n, E, wrap, base=0.0, carriers=None):
    """events[i] = [(beat frame, weight, envelope)] for light i; each light keyed to the brightest of its events, with
    the low `base` between hits carried by every BASE_EVERY-th light. wrap: the shot loops, so the events near the end
    also light the first frames."""
    fns = []
    for i in range(len(lights)):
        ev = list(events.get(i, []))
        if wrap:
            ev += [(b - n, w, e) for b, w, e in ev if b > n - 48]
        fns.append(lambda f, ev=ev: max([0.0] + [w * e(f - b) for b, w, e in ev]))
    return level_keys(lights, fns, n, E, base, carriers)


def cam_at(az, b, bl, n):
    return az(min(float(n), b + 0.25 * bl))


def light_ring(M, spec, n, az, wrap):
    kd = KIND[spec['machine']]
    kind = spec['lights']['kind']
    bpm = spec['bpm']
    bl, bs = R15C.beats_of(bpm, n)
    L, angs = ring(M, kd)
    ev, hits = {}, []
    add = lambda i, b, w, e: ev.setdefault(i, []).append((b, w, e))
    if kind == 'flash':
        lev = dict(R15C.flash_levels(n, bpm, idle=0.0))
        level_keys(L, [lambda f: lev[f]] * len(L), n, HALO[kd]['E'] * GAIN['flash'] * spec.get('egain', 1.0),
                   base=spec['lights'].get('idle', BASE['flash']))
        return [[b, 'light'] for k, b in bs], len(L)
    if kind == 'chase':
        # one panel a beat stepping round the ring against the camera's travel, starting on the camera's side, so the
        # light (and the machine's shadow) swings round it on every beat: one lap in the shot (two at 240), so it loops
        e = env_flick(max(0, int(round(0.3 * bl)) - 1), 0.75 * bl)
        nb = len(bs)
        laps = max(1, nb // len(L))
        step = len(L) * laps / float(nb)
        i0 = nearest(angs, az(1.0))
        for k, b in bs:
            add(int(round(i0 - step * k)) % len(L), b, 1.0, e)
            hits.append([b, 'light'])
    elif kind == 'halo':
        e = env_flash(0.4 * bl)
        for k, b in bs:
            i = nearest(angs, cam_at(az, b, bl, n) + 180.0)
            add(i, b, 1.0, e)
            for j in (i - 1, i + 1):
                add(j % len(L), b, 0.35, e)
            hits.append([b, 'light'])
    elif kind == 'drums':
        kick, snare = env_flash(0.4 * bl), env_flash(0.3 * bl)
        for k, b in bs:
            a = cam_at(az, b, bl, n)
            if k % 2 == 0:
                for i in around(angs, a, 62.0):
                    add(i, b, 1.0, kick)
                hits.append([b, 'kick'])
            else:
                for i in around(angs, a + 180.0, 50.0):
                    add(i, b, 1.25, snare)
                hits.append([b, 'snare'])
            if spec['lights'].get('hats'):
                hb = b + 0.5 * bl
                for i in range(len(L)):
                    add(i, hb, 0.25, env_flash(0.15 * bl))
                hits.append([hb, 'hat'])
    elif kind == 'sides':
        e = env_flash(0.45 * bl)
        for k, b in bs:
            a = cam_at(az, b, bl, n)
            side = -90.0 if k % 2 == 0 else 90.0         # the camera's right is at its azimuth + 90 deg
            for i in around(angs, a + side, 46.0):
                add(i, b, 1.0, e)
            hits.append([b, 'left' if k % 2 == 0 else 'right'])
    key_events(L, ev, n, HALO[kd]['E'] * GAIN[kind] * spec.get('egain', 1.0), wrap, base=BASE[kind] / GAIN[kind])
    return hits, len(L)


def light_tubes(M, spec, n, wrap):
    kd = KIND[spec['machine']]
    T, carriers = tubes(M, kd)
    bl, bs = R15C.beats_of(spec['bpm'], n)
    e = env_flick(0, 0.45 * bl)
    ev = {}
    for i in range(len(T)):
        ev[i] = [(b, 1.0, e) for k, b in bs if k % 4 == 0 or random.Random(131 * k + 17 * i + 7).random() < 0.34]
    key_events(T, ev, n, TUBES[kd]['E'] * spec.get('egain', 1.0), wrap, base=BASE['tubes'], carriers=carriers)
    return [[b, 'light'] for k, b in bs], len(T)


def rig_rec(spec, M):
    kd = KIND[spec['machine']]
    if spec['lights']['kind'] == 'tubes':
        c = TUBES[kd]
        return (f'Hidden tubes: {c["nx"] * len(c["rows"])} soft strips {c["len"]:g} m x 6 cm in four rows {c["h"]:g} m up, two rows over the '
                f'machine and two outside it, angled in; area lights never show in the render, only their light and their streaks in the paint')
    c = HALO[kd]
    return (f'Hidden lights: {c["n"]} soft panels {c["size"][0]:g} x {c["size"][1]:g} m, {c["h"]:g} m up on an oval round the machine '
            f'(outside its footprint), aimed in at it; area lights never show in the render, so the camera only sees what they light')


FOLLOW_REC = {
    'chase': 'The chase starts on the camera\'s side and steps round the ring the other way from the camera, one place a beat (two at 60 bpm): one lap in the shot (two at 240), so it loops with the camera',
    'halo': 'Each beat picks the panel behind the machine, opposite the camera, plus a little of its two neighbours',
    'drums': 'The kick picks the panels on the camera\'s side (within 62 deg of it), the snare the ones behind the machine (within 50 deg of the far side)',
    'sides': 'Each beat picks the panels within 46 deg of the camera\'s left (beats 1 and 3) or right (2 and 4)',
}


# ------------------------------------------------------------------------------------------------ the camera
def build_loop(M, spec):
    """R14C.build for a seamless C loop (C15-10's camera), also returning the azimuth per frame."""
    T0, h0 = CC.base_frame(M.height)
    d0 = SL.fit_orbit(M, 24.0, range(-90, 91, 10), h0, T0, fill=0.8)
    n = spec['n']
    lp = dict(spec['loop'], n=n, bpm=spec['bpm'])
    state, info = R14C.make_state4(lp, n, d0, T0, h0, M.poi)
    r = R10.free_rig(M, 24.0)

    def st(f):
        pos, look, roll, lens = state(f)
        return Vector(pos), Vector(look), roll, lens
    R11B.key_free_frames(r, n, st, cuts=[])
    R14C.add_markers(spec['bpm'], n)
    az = lambda f: math.degrees(math.atan2(state(f)[0][1], state(f)[0][0]))
    return d0, info, h0, az


def _register(spec):
    @_shot(spec['id'], spec['title'], spec['machine'], spec.get('base'), spec['note'], frames=spec['n'], batch=spec['batch'],
           kind=spec['status'])
    def fn(M):
        R12.keep_stage(spec.get('keep', CS.LIGHT_KEEP))            # dark world, the review stage on dimly
        fr, fs = spec.get('floor', FLOOR)
        R5.floor_finish(roughness=fr, specular=fs)
        n, bpm = spec['n'], spec['bpm']
        loop = 'loop' in spec
        if loop:
            d0, info, h0, az = build_loop(M, spec)
            hits = [[s[0], 'snap'] for s in spec['loop'].get('snaps', [])]
        else:
            d0, info, h0, az = R15C.build_beats(M, spec)
            hits = list(info.get('hits', []))
        wrap = loop or spec.get('kind') in ('orbit', 'snaporbit')
        kind = spec['lights']['kind']
        if kind == 'tubes':
            lh, cnt = light_tubes(M, spec, n, wrap)
        else:
            lh, cnt = light_ring(M, spec, n, az, wrap)
        hits += [list(h) for h in lh]
        bl = BC.beat_len(bpm)
        grid = f'{bpm} bpm at 24 fps: a beat every {bl:g} frames, a 4/4 bar every {4 * bl:g}; {n} frames = {n / (4 * bl):g} bars, starting on the downbeat'
        rec_l = [rig_rec(spec, M)] + ([FOLLOW_REC[kind]] if kind in FOLLOW_REC else []) + [R15C.KEEP_REC]
        if loop:
            tail = (f'Seamless, as C15-10: {info["sweep"]:.0f} deg in all, the last frame steps into frame 1 at whip speed on the downbeat, '
                    'and the light pattern repeats every bar, so it loops with the camera. Timeline markers in the .blend mark every beat (1.1 = bar 1, beat 1).')
            cam_rec = list(spec.get('loop_rec', []))
        elif spec.get('kind') in ('orbit', 'snaporbit'):
            tail = 'It loops, lights and all: frame 1 follows the last frame on the beat. Timeline markers in the .blend mark every beat (1.1 = bar 1, beat 1).'
            cam_rec = []
        else:
            cuts = ', '.join(f'f{c}' for c in info['cuts'])
            dirs = info.get('dirs', [1])
            if all(d > 0 for d in dirs):
                way = 'always forward round the orbit'
            elif dirs == [1 if i % 2 == 0 else -1 for i in range(len(dirs))]:
                way = 'the whip direction flipping at every cut'
            else:
                way = 'the whip direction flipping every second cut'
            tail = (f'Every cut lands on a beat frame ({cuts}), each whip into whip at the C shots\' speed, {way} '
                    f'(about {info["jump"]:.0f} deg on from where the last set-up ended); it starts and ends on O2b-4\'s whip like '
                    'every C shot. Timeline markers in the .blend mark every beat (1.1 = bar 1, beat 1).')
            cam_rec = []
        rec = [grid] + cam_rec + list(spec.get('rec', [])) + rec_l + [CS.PUMP_NOTE, f'O2b-4 distance {d0:.1f} m, {h0:.2f} m up; {n} frames; Shutter Position Start']
        return dict(what=spec['note'] + ' ' + tail, recipe=rec, _names=R9.FPV_NAMES, bpm=bpm,
                    cuts=info.get('cuts', []), hits=sorted(hits, key=lambda h: h[0]), lights_n=cnt)
    return fn


for _s in CS.BEATS:
    _register(_s)

ORDER = [s['id'] for s in CS.BEATS]
assert sorted(ORDER) == sorted(SHOTS), set(ORDER) ^ set(SHOTS)
